# Quan sát đủ lâu để phát hiện lỗi xuất hiện trễ

Một lần triển khai có thể vượt qua readiness probe, smoke test và vài phút đầu theo dõi nhưng vẫn phát sinh lỗi sau đó. Cache chỉ bộc lộ vấn đề khi hết hạn; token hoặc certificate chỉ lỗi khi đến chu kỳ làm mới; queue có thể tích tụ chậm; job định kỳ có thể chạy sai ở lần tiếp theo; dữ liệu mới chỉ sai khi đi qua một quy trình nghiệp vụ hoàn chỉnh. Nếu kết thúc xác minh ngay khi rollout hoàn tất, đội ngũ có thể bỏ lỡ những lỗi chỉ xuất hiện sau một khoảng thời gian hoặc sau một sự kiện nhất định.

Quan sát sau triển khai cần đủ lâu để bao phủ các hành vi có khả năng bị ảnh hưởng, nhưng thời lượng phải dựa trên đặc tính dịch vụ và rủi ro của thay đổi. Không có một khoảng chờ cố định phù hợp cho mọi hệ thống. Một API có traffic liên tục có thể cần lượng request đại diện; một batch chạy mỗi đêm cần quan sát ít nhất chu kỳ batch; một luồng thanh toán có thể cần theo dõi đến khi giao dịch được đối soát.

Mục tiêu là xác định được **cửa sổ quan sát có căn cứ, các tín hiệu cần theo dõi, lượng dữ liệu đủ để đánh giá và điều kiện kết thúc hoặc kéo dài xác minh**. Khi có lỗi nghiêm trọng, cần dừng hoặc giới hạn tác động ngay; không chờ hết cửa sổ chỉ để hoàn thành kế hoạch.

## 1. Vì sao lỗi có thể xuất hiện trễ?

Không phải mọi lỗi đều xảy ra ngay khi process khởi động. Một phiên bản mới có thể hoạt động bình thường với dữ liệu và tải ban đầu, nhưng thất bại khi gặp điều kiện chưa xuất hiện trong smoke test.

Các nguyên nhân phổ biến:

- **Cache và dữ liệu tạm:** cache lạnh làm tăng latency; cache cũ chưa bị loại bỏ; lỗi chỉ xuất hiện khi TTL hết hạn hoặc khi cache được refresh.
- **Queue và xử lý nền:** producer vẫn publish được nhưng consumer xử lý chậm; retry tăng dần; dead-letter chỉ xuất hiện sau nhiều lần giao lại.
- **Job định kỳ:** scheduler chạy theo giờ, ngày, tuần hoặc tháng; lỗi chỉ xuất hiện khi job kế tiếp bắt đầu.
- **Token và certificate:** credential còn hợp lệ trong thời gian grace period, sau đó refresh hoặc rotation thất bại.
- **Session và kết nối dài:** WebSocket, streaming hoặc session cũ giữ trạng thái trước triển khai và chỉ lỗi khi reconnect hoặc hết hạn.
- **Replication và đồng bộ:** dữ liệu ghi thành công ở primary nhưng replica hoặc downstream projection cập nhật chậm.
- **Autoscaling và tải:** hệ thống chạy tốt ở tải thấp nhưng thiếu capacity khi tăng traffic hoặc scale-out.
- **Dữ liệu biên:** dữ liệu cũ, giá trị null, tenant cấu hình riêng hoặc loại giao dịch hiếm chỉ xuất hiện sau nhiều request.
- **Tác dụng phụ ngoài hệ thống:** webhook, email, thanh toán hoặc tác vụ bên thứ ba có thời gian phản hồi và đối soát riêng.
- **Rò rỉ tài nguyên:** memory, file descriptor, connection hoặc thread tăng dần theo thời gian.
- **Chu kỳ nghiệp vụ:** lỗi chỉ lộ ra khi đóng sổ, tính phí, gia hạn, tổng hợp hoặc đối soát theo chu kỳ.

Do đó, “ứng dụng đang chạy” và “thay đổi đã ổn định” là hai kết luận khác nhau. Xác minh cần bao phủ các đường thực thi có độ trễ tương ứng với thay đổi.

## 2. Phân biệt rollout completion và post-deployment observation

Rollout completion cho biết nền tảng đã thay thế workload theo điều kiện triển khai. Post-deployment observation đánh giá hành vi của dịch vụ sau khi traffic và công việc thực tế đi qua phiên bản mới.

| Giai đoạn | Câu hỏi chính | Bằng chứng |
|---|---|---|
| Startup | Process có khởi động được không? | Startup probe, process state |
| Readiness | Instance có thể nhận traffic không? | Readiness, endpoint membership |
| Rollout | Các replica mục tiêu đã được cập nhật chưa? | Revision, updated/available replicas |
| Smoke test | Đường đi cơ bản có hoạt động không? | Synthetic request, test journey |
| Initial observation | Lỗi tức thời hoặc regression lớn có xuất hiện không? | Error rate, latency, saturation |
| Extended observation | Lỗi trễ, chu kỳ nền và sai lệch nghiệp vụ có xuất hiện không? | Queue, scheduled job, business outcome, trend |
| Release acceptance | Có đủ bằng chứng để kết thúc theo dõi phát hành không? | Gate, owner sign-off và recovery status |

Một rollout có thể hoàn tất nhưng release vẫn ở trạng thái observing. Đây là trạng thái vận hành có chủ đích. Pipeline có thể kết thúc phần deploy trong khi hệ thống giám sát tiếp tục theo dõi theo release ID và thông báo khi guardrail bị vi phạm.

Không nên dùng một health endpoint đơn lẻ để thay thế các giai đoạn này. Health endpoint thường chỉ kiểm tra một tập điều kiện hẹp; nó không nhất thiết kiểm tra thanh toán, dữ liệu, queue backlog hoặc job định kỳ.

## 3. Xây dựng cửa sổ quan sát từ rủi ro của thay đổi

Cửa sổ quan sát (observation window) là khoảng thời gian dùng để thu thập bằng chứng sau triển khai. Cần xác định nó trước khi rollout dựa trên loại thay đổi, độ trễ có thể có và mức độ ảnh hưởng nếu lỗi bị phát hiện muộn.

Hãy bắt đầu bằng các câu hỏi:

1. Thay đổi tác động đến request đồng bộ, dữ liệu, queue, scheduler hay dependency nào?
2. Sự kiện đầu tiên có thể kích hoạt lỗi xuất hiện sau bao lâu?
3. Một chu kỳ hoàn chỉnh của hành vi đó kéo dài bao lâu?
4. Bao nhiêu request, giao dịch hoặc job cần được quan sát để có bằng chứng?
5. Metric và log có độ trễ ingest bao lâu?
6. Có loại lỗi nào cần chờ đến khi token, cache, lease hoặc certificate hết hạn không?
7. Rollback còn khả thi trong khoảng thời gian nào?
8. Có thể phát hiện và giới hạn tác động trước khi cửa sổ kết thúc không?

Một cửa sổ có thể được chia thành nhiều giai đoạn:

- **Ngay sau rollout:** kiểm tra startup, readiness, smoke test, error spike và các dependency quan trọng.
- **Sau khi traffic ổn định:** đánh giá latency, error rate, saturation và kết quả của nhóm request thực.
- **Qua chu kỳ xử lý nền:** quan sát scheduler, queue, batch, retry và đồng bộ dữ liệu.
- **Qua thời điểm hết hạn hoặc làm mới:** kiểm tra cache TTL, token refresh, certificate rotation, session expiry hoặc lease renewal khi thay đổi có liên quan.
- **Sau đối soát nghiệp vụ:** xác nhận kết quả cuối của giao dịch, báo cáo hoặc quy trình có độ trễ.

Không phải release nào cũng cần tất cả các giai đoạn. Chọn các giai đoạn gắn trực tiếp với rủi ro của thay đổi và ghi rõ lý do kết thúc.

## 4. Dùng thời gian và lượng mẫu cùng nhau

Thời gian quan sát đủ dài chưa chắc đã có đủ dữ liệu. Một dịch vụ ít traffic có thể chỉ nhận vài request trong nhiều giờ; một lỗi hiếm có thể không xuất hiện dù hệ thống đã chạy qua một khoảng thời gian.

Ngược lại, một hệ thống có traffic lớn có thể thu thập hàng triệu request trong vài phút, nhưng chưa chắc đã trải qua chu kỳ batch hoặc sự kiện hết hạn.

Cần xác định đồng thời:

- **Minimum duration:** thời gian tối thiểu để bao phủ các điều kiện có độ trễ.
- **Minimum sample size:** số request, session, giao dịch hoặc job cần có.
- **Coverage:** tỷ lệ các nhóm quan trọng đã được quan sát.
- **Event coverage:** các sự kiện đặc biệt cần xảy ra ít nhất một lần hoặc đủ số lần.
- **Telemetry delay:** thời gian dữ liệu cần để xuất hiện đầy đủ trong hệ thống giám sát.

Ví dụ, một thay đổi API có thể cần ít nhất 30 phút và một số lượng request tối thiểu; một thay đổi scheduler có thể cần quan sát qua lần chạy kế tiếp; một thay đổi settlement cần theo dõi đến khi đủ giao dịch đi qua bước đối soát. Các con số cụ thể phải dựa trên baseline và mức rủi ro, không dùng như mặc định chung.

Nếu chưa đủ mẫu, trạng thái phù hợp là hold hoặc observing. Không nên kết luận pass chỉ vì hết thời gian dự kiến.

## 5. Bao phủ chu kỳ nghiệp vụ và sự kiện có độ trễ

Một trong những cách xác định cửa sổ quan sát tốt nhất là lập danh sách các chu kỳ mà thay đổi có thể ảnh hưởng.

| Chu kỳ hoặc sự kiện | Ví dụ lỗi trễ | Bằng chứng cần theo dõi |
|---|---|---|
| Cache TTL | Dữ liệu cũ quay lại hoặc refresh lỗi | Cache hit/miss, freshness, origin load |
| Token refresh | Client mất xác thực sau khi access token hết hạn | Refresh success, 401/403, session renewal |
| Certificate rotation | Kết nối TLS thất bại khi peer đổi certificate | Handshake errors, certificate expiry |
| Queue redelivery | Side effect lặp sau visibility timeout | Redelivery, duplicate detection, DLQ |
| Scheduled job | Job định kỳ lỗi ở lần chạy kế tiếp | Job completion, duration, missed schedule |
| Replication | Replica hoặc projection tụt lại | Replication lag, consistency check |
| Billing/settlement | Tổng tiền hoặc trạng thái không khớp | Reconciliation result, unmatched records |
| Autoscaling | Thiếu capacity khi traffic tăng | Pending replicas, saturation, scale events |
| Session expiry | User bị đăng xuất hoặc workflow mất trạng thái | Session renewal, auth failures, completion rate |
| Backup/retention | Snapshot hoặc cleanup job xử lý sai | Backup result, restore verification, retention audit |

Nếu thay đổi không liên quan đến một chu kỳ, không cần chờ toàn bộ chu kỳ đó. Ví dụ, sửa CSS tĩnh không nhất thiết phải chờ một kỳ settlement. Nhưng thay đổi logic tính phí cần quan sát giao dịch và đối soát liên quan, kể cả khi API trả 200 ngay.

## 6. Theo dõi metric dẫn dắt và metric kết quả

Metric dẫn dắt (leading indicators) thường cảnh báo sớm rằng hệ thống đang đi theo hướng xấu. Metric kết quả (lagging indicators) cho biết tác động cuối đã xảy ra.

Ví dụ:

- Queue lag tăng là dấu hiệu consumer không theo kịp; đơn hàng xử lý trễ có thể xuất hiện sau đó.
- Retry count tăng là dấu hiệu dependency hoặc logic đang gặp vấn đề; duplicate side effect có thể chỉ lộ ra sau nhiều lần retry.
- Memory tăng đều là dấu hiệu có thể rò rỉ; process crash có thể xảy ra sau nhiều giờ.
- Replication lag tăng là dấu hiệu dữ liệu đọc có thể cũ; lỗi nghiệp vụ chỉ xuất hiện khi client đọc replica.
- Payment authorization thành công nhưng settlement mismatch tăng là tín hiệu kết quả nghiệp vụ trễ.

Nên theo dõi cả hai loại metric:

| Nhóm | Leading indicator | Lagging indicator |
|---|---|---|
| API | Connection pool, queue depth, retry, saturation | Request failure, user journey failure |
| Database | Lock wait, replication lag, slow query | Dữ liệu thiếu, sai lệch hoặc transaction thất bại |
| Worker | Consumer lag, processing duration, retry | Job thất bại, DLQ, duplicate effect |
| Payment | Provider timeout, pending attempt | Capture/refund mismatch, settlement discrepancy |
| Authentication | Refresh error, key cache age | User login/session failure |
| Resource | Memory slope, thread count, FD usage | OOM kill, restart hoặc mất khả năng phục vụ |

Một dashboard chỉ có CPU, memory và HTTP status thường chưa đủ để xác minh thay đổi nghiệp vụ. Hãy chọn metric theo giả thuyết release và đường tác động thực tế.

## 7. Phân tích metric theo phiên bản và cohort

Metric toàn dịch vụ có thể che khuất lỗi chỉ xuất hiện ở phiên bản mới hoặc một nhóm người dùng cụ thể. Khi có thể, phân tách theo:

- Release ID, image digest hoặc application version.
- Canary/stable cohort.
- Endpoint, operation type và loại giao dịch.
- Tenant, region hoặc client version.
- Worker version và message schema version.
- Dependency/provider hoặc phương thức thanh toán.

So sánh candidate với baseline trong cùng khoảng thời gian và cùng loại traffic. Nếu nhóm candidate nhận nhiều request phức tạp hơn, latency trung bình có thể cao hơn do cơ cấu tải chứ không phải regression. Phân tầng theo loại request giúp giảm kết luận sai.

Cần theo dõi tỷ lệ traffic thực tế đến mỗi version. Một canary cấu hình 5% không đảm bảo đúng 5% request đã đi qua candidate; sticky routing, retry, session và kết nối dài có thể làm phân bố khác đi.

Với workflow nhiều bước, ghi correlation ID hoặc trace ID xuyên các service để biết bước đầu được xử lý bởi version nào và bước sau bởi version nào. Điều này đặc biệt quan trọng khi version overlap có thể tạo lỗi chỉ xuất hiện khi hai phiên bản cùng xử lý một giao dịch.

## 8. Event time, processing time và độ trễ telemetry

Hệ thống giám sát có thể ghi nhận thời điểm sự kiện xảy ra và thời điểm dữ liệu được xử lý hoặc hiển thị. Hai thời điểm này khác nhau.

- **Event time:** thời điểm request, transaction hoặc job thực sự xảy ra.
- **Processing/ingestion time:** thời điểm telemetry pipeline nhận hoặc xử lý bản ghi.
- **Window close delay:** khoảng chờ thêm để các sự kiện đến trễ được đưa vào phép tổng hợp.

Ví dụ, payment provider gửi webhook sau 10 phút. Giao dịch có event time trước đó nhưng telemetry chỉ nhận sau. Nếu dashboard đóng cửa sổ ngay, số liệu settlement có thể thiếu và tạo kết luận sai.

Cần biết độ trễ của từng nguồn:

- Application metrics thường cập nhật nhanh nhưng có thể được scrape theo chu kỳ.
- Logs và traces có thể đến trễ do buffering, batching hoặc network.
- Queue consumer metrics có thể cập nhật theo chu kỳ hoặc bị chậm khi broker quá tải.
- Business data có thể chỉ hoàn chỉnh sau batch hoặc reconciliation.
- Provider webhook có thể được gửi lại hoặc đến sai thứ tự.

Đừng kết luận không có lỗi chỉ vì dashboard chưa hiển thị sự kiện. Khi dữ liệu quan trọng có độ trễ, cần watermark hoặc grace period phù hợp, đồng thời kiểm tra trạng thái nguồn có thẩm quyền.

## 9. Theo dõi lỗi hiếm và rủi ro thống kê

Một lỗi có tần suất thấp có thể không xuất hiện trong một cửa sổ ngắn. Nếu xác suất lỗi là 1 trên 10.000 request, việc quan sát vài trăm request mà không thấy lỗi không chứng minh candidate an toàn.

Khi đánh giá tỷ lệ lỗi, cần chú ý:

- Số mẫu thực tế trong candidate và baseline.
- Mức thay đổi nhỏ nhất cần phát hiện.
- Độ biến động tự nhiên của metric.
- Tỷ lệ sự kiện hiếm và cách lấy mẫu.
- Sự khác biệt giữa các cohort.
- Mức tin cậy cần thiết trước khi mở rộng.

Với metric tỷ lệ, nên xem số lượng lỗi cùng mẫu số thay vì chỉ xem phần trăm. Một lỗi trong 10 request là 10%; một lỗi trong 100.000 request là 0,001%, nhưng mức độ nghiêm trọng nghiệp vụ có thể không tương ứng với tỷ lệ.

Đối với lỗi hiếm nhưng nghiêm trọng như charge trùng, truy cập trái phép hoặc mất dữ liệu, không dùng tỷ lệ thấp để bỏ qua. Một trường hợp được xác nhận có thể đủ để dừng rollout. Đối với metric hiệu năng ít nghiêm trọng hơn, có thể cần lượng mẫu và cửa sổ thống kê lớn hơn trước khi kết luận.

Nếu không thể tạo đủ traffic thật, dùng test có kiểm soát, replay dữ liệu đã được bảo vệ hoặc synthetic transaction để kiểm tra nhánh hiếm. Không tạo side effect thật chỉ để tăng sample size.

## 10. Quan sát các thành phần có trạng thái và tác vụ nền

Lỗi trễ thường nằm ngoài request path đồng bộ. Sau deploy, cần theo dõi các thành phần sau nếu thay đổi có liên quan:

**Queue và consumer**

- Consumer lag và tốc độ xử lý.
- Retry, redelivery và số message trong dead-letter queue.
- Thời gian xử lý p95/p99.
- Duplicate detection và idempotency conflict.
- Message schema version và lỗi parse.

**Scheduler và batch**

- Job có chạy đúng lịch không.
- Thời gian bắt đầu, duration và trạng thái cuối.
- Số bản ghi đọc/ghi và checkpoint.
- Job có bị chạy trùng hoặc bỏ lỡ không.
- Kết quả có được đối soát với đầu vào không.

**Cache và session**

- Cache freshness, hit/miss và refresh failure.
- TTL expiry và invalidation.
- Session renewal, token refresh và authentication error.
- Kết nối dài và reconnect sau drain.

**Database và replication**

- Lock wait, slow query, connection pool và replication lag.
- Constraint violation và transaction rollback.
- Dữ liệu mới/old format cùng tồn tại.
- Backfill progress và số bản ghi chưa chuyển.

Chỉ thêm những kiểm tra liên quan đến thay đổi. Quan sát quá nhiều metric không có mục tiêu làm dashboard khó đọc và tăng nguy cơ bỏ lỡ tín hiệu quan trọng.

## 11. Memory leak, resource drift và suy giảm theo thời gian

Một số lỗi không tạo spike tức thời. Process có thể tăng memory chậm, mở thêm connection mà không đóng hoặc tích lũy queue nội bộ. Sau vài giờ hoặc vài ngày, hệ thống mới chạm giới hạn.

Các tín hiệu cần xem theo trend:

- Memory usage và heap growth theo thời gian.
- Garbage collection duration và frequency.
- Thread count, goroutine count hoặc worker pool size.
- Open file descriptors và socket count.
- Connection pool active/idle/waiting.
- Queue depth và backlog age.
- CPU throttling và restart count.
- Temporary storage và log volume.

So sánh slope của candidate với baseline ở mức tải tương đương. Một memory value cao ngay sau warm-up chưa chắc là leak; xu hướng tăng liên tục qua nhiều chu kỳ tải có ý nghĩa hơn.

Với thay đổi có nguy cơ resource leak, cửa sổ quan sát cần dài hơn chu kỳ sử dụng tài nguyên thông thường. Có thể cần theo dõi qua tải cao và tải thấp, vì một số pool chỉ giải phóng hoặc tái sử dụng tài nguyên khi traffic giảm.

## 12. Đặt guardrail, alert và hành động theo mức độ

Guardrail cần phân biệt tín hiệu phải dừng ngay với tín hiệu cần thêm thời gian đánh giá.

| Mức | Ví dụ | Hành động |
|---|---|---|
| Hard stop | Mất dữ liệu, truy cập trái phép, charge trùng được xác nhận | Dừng rollout, giới hạn tác động và kích hoạt incident |
| Critical threshold | 5xx tăng mạnh, queue backlog vượt giới hạn an toàn | Dừng mở rộng, xem xét chuyển traffic |
| Warning/trend | Memory slope tăng, retry tăng nhẹ | Giữ tỷ lệ và điều tra |
| Insufficient data | Chưa đủ request hoặc chưa qua chu kỳ job | Tiếp tục observing |
| Telemetry degraded | Nguồn metric quan trọng mất hoặc đến trễ | Hold; khôi phục quan sát trước khi kết luận |
| Stable | Guardrail đạt và đủ coverage | Có thể kết thúc cửa sổ theo kế hoạch |

Mỗi guardrail nên định nghĩa metric, phạm vi version/cohort, baseline, ngưỡng, cửa sổ đánh giá, số mẫu tối thiểu, owner và hành động. Với lỗi nghiêm trọng, không chờ cửa sổ dài hoặc đủ mẫu.

Có thể dùng SLO error budget hoặc burn rate để phát hiện tốc độ tiêu thụ ngân sách lỗi bất thường. Nhưng cần chọn cửa sổ ngắn và dài phù hợp; một spike ngắn và một suy giảm kéo dài có ý nghĩa khác nhau. Metric nghiệp vụ có thể cần ngưỡng riêng ngoài SLO kỹ thuật.

Alert nên gửi đến người có thể hành động. Một cảnh báo không có owner hoặc runbook chỉ làm tăng nhiễu trong quá trình release.

## 13. Quyết định tiếp tục, kéo dài, dừng hoặc kết thúc quan sát

Sau mỗi checkpoint, trạng thái release có thể là:

- **Continue:** metric và guardrail đạt; tiếp tục theo lịch quan sát.
- **Promote:** đủ bằng chứng để mở rộng traffic hoặc cohort.
- **Hold:** chưa đủ mẫu, còn sự kiện chưa hoàn tất hoặc telemetry đang trễ.
- **Extend observation:** cần thêm thời gian để bao phủ chu kỳ hoặc xu hướng.
- **Stop/rollback:** guardrail bị vi phạm hoặc có lỗi được xác nhận.
- **Needs reconciliation:** trạng thái dữ liệu hoặc side effect chưa rõ.
- **Accepted:** mọi tiêu chí đã đạt và owner xác nhận hoàn tất.

Không tự động chuyển từ Hold sang Accepted chỉ vì hết thời gian. Nếu một nguồn telemetry bị gián đoạn, trạng thái đúng có thể là needs reconciliation hoặc hold cho đến khi có dữ liệu thay thế.

Khi cần kéo dài, ghi rõ lý do và điều kiện kết thúc mới. Ví dụ: “chờ lần chạy settlement tiếp theo và đối chiếu đủ giao dịch của candidate” cụ thể hơn “theo dõi thêm một ngày”.

Nếu lỗi xuất hiện sau khi đã promote, vẫn cần liên kết incident với release ID để xác định phiên bản, cohort và cửa sổ ảnh hưởng. Kết thúc canary không đồng nghĩa ngừng quan sát hoàn toàn.

## 14. Liên hệ cửa sổ quan sát với rollback và phục hồi

Thời gian quan sát cũng liên quan đến khả năng phục hồi. Một số release dễ rollback ở lớp binary nhưng khó rollback sau khi dữ liệu hoặc side effect đã thay đổi.

Trước khi triển khai, xác định:

- Artifact cũ còn khả dụng và đã được xác minh không?
- Schema và dữ liệu mới có tương thích với binary cũ không?
- Message mới có thể được consumer cũ xử lý không?
- Có side effect nào cần compensation hoặc reconciliation không?
- Traffic có thể chuyển về trong thời gian mục tiêu không?
- Có feature flag hoặc route control để giảm tác động không?
- Khi nào rollback không còn an toàn và cần forward-fix?

Với migration additive, có thể giữ schema mới và rollback code nếu phiên bản cũ tương thích. Với migration phá vỡ hoặc dữ liệu không thể đảo ngược, cần forward-fix hoặc compensation. Cửa sổ quan sát không thể làm cho rollback trở nên an toàn nếu thiết kế dữ liệu không hỗ trợ.

Nên xác định thời điểm quyết định rollback trước khi mở rộng traffic. Khi vượt ngưỡng, đội ngũ cần biết ai quyết định, cơ chế nào được dùng và bằng chứng nào cần thu thập trước khi hành động.

## 15. Quy trình quan sát sau triển khai

Một quy trình thực tế có thể chia thành các bước:

1. **Gắn định danh release:** ghi service, environment, version, digest, config revision và thời điểm bắt đầu.
2. **Xác minh rollout:** kiểm tra đúng revision, replica và trạng thái nền tảng.
3. **Chạy kiểm tra tức thời:** readiness, smoke test, synthetic journey và dependency check.
4. **Mở cửa sổ quan sát:** theo dõi metric kỹ thuật và nghiệp vụ theo version/cohort.
5. **Kiểm tra sự kiện trễ:** queue, scheduler, cache expiry, token refresh, replication hoặc settlement nếu có liên quan.
6. **Đánh giá coverage:** xác nhận đủ thời gian, số mẫu, cohort và chu kỳ cần thiết.
7. **Ra quyết định checkpoint:** continue, promote, hold, extend hoặc stop.
8. **Đối soát kết quả:** xác minh dữ liệu, giao dịch và side effect.
9. **Kết thúc có bằng chứng:** lưu metric, test result, quyết định và owner.
10. **Duy trì hậu kiểm:** liên kết alert hoặc incident phát sinh muộn với release đã triển khai.

Một release record có thể lưu:

~~~yaml
release_id: orders-api-4.8.0
artifact_digest: sha256:...
environment: production
observation:
  started_at: "2026-12-02T09:00:00Z"
  minimum_duration_minutes: 60
  required_events:
    - queue_consumer_cycle
    - payment_reconciliation
  minimum_sample_count: 5000
  state: observing
  owner: orders-oncall
~~~

Đây là ví dụ minh họa. Thời lượng, số mẫu và sự kiện cần quan sát phải lấy từ rủi ro thực tế của release. Không đưa secret hoặc dữ liệu cá nhân vào release record.

## 16. Ví dụ: thay đổi luồng thanh toán có kết quả đối soát trễ

Giả sử phiên bản mới thay đổi cách tạo payment intent. API trả về nhanh và smoke test thành công, nhưng trạng thái capture cuối cùng chỉ được cập nhật qua webhook và batch reconciliation.

**Rủi ro cần kiểm chứng:**

- Request timeout có thể khiến client retry.
- Webhook có thể đến trễ hoặc trùng.
- Consumer có thể cập nhật order trước khi ledger nhận trạng thái.
- Batch reconciliation chạy theo lịch.
- Một số giao dịch có thể ở trạng thái pending trong thời gian dài.

**Thiết kế quan sát:**

1. Bắt đầu bằng cohort nhỏ và ghi release ID, payment attempt ID, provider reference.
2. Theo dõi API error, latency, timeout và idempotency conflict ngay sau rollout.
3. Theo dõi webhook delivery, duplicate event, consumer lag và retry.
4. Chờ các giao dịch trong cohort đi qua trạng thái cuối theo SLA của provider.
5. Đối chiếu order, payment provider và ledger sau batch reconciliation.
6. Phân tích theo phương thức thanh toán, tenant và loại giao dịch.
7. Chỉ tăng cohort khi đủ số giao dịch, không có duplicate charge và reconciliation mismatch nằm trong guardrail.

Nếu API trả 2xx nhưng payment provider chưa xác nhận capture, không xem giao dịch là hoàn tất. Nếu webhook bị trễ, có thể giữ release ở trạng thái observing. Nếu phát hiện charge trùng đã xác nhận, dừng mở rộng ngay và kích hoạt đối soát/compensation; không chờ batch kế tiếp mới hành động.

Ví dụ này cho thấy cửa sổ quan sát phải theo thời gian của quy trình nghiệp vụ, không chỉ theo thời gian khởi động ứng dụng.

## 17. Lỗi thường gặp khi kết thúc quan sát quá sớm

| Triệu chứng | Vì sao bị bỏ lỡ | Cách cải thiện |
|---|---|---|
| Readiness đạt nhưng job đêm thất bại | Chưa qua chu kỳ scheduler | Gắn observation gate với lần chạy job |
| API thành công nhưng settlement sai | Chưa có kết quả cuối từ provider | Theo dõi đến reconciliation |
| Không thấy lỗi cache sau deploy | Cache chưa hết TTL | Bao phủ refresh/expiry hoặc kiểm thử có kiểm soát |
| Token lỗi sau vài giờ | Chưa xảy ra refresh/renewal | Theo dõi auth refresh và session expiry |
| Queue lag tăng từ từ | Chỉ quan sát vài phút đầu | Theo dõi backlog age và processing rate |
| Memory tăng đến OOM sau nhiều giờ | Chỉ nhìn snapshot ban đầu | Theo dõi trend và resource slope |
| Một tenant gặp lỗi nhưng tổng thể ổn | Metric không phân tầng | Phân tích theo tenant/cohort |
| Dashboard chưa có lỗi | Telemetry đến trễ hoặc thiếu | Dùng watermark, kiểm tra nguồn và hold |
| Rollback gây lỗi dữ liệu | Không kiểm tra schema/data compatibility | Đánh giá phục hồi trước rollout |
| Không ai nhận cảnh báo | Alert thiếu owner hoặc runbook | Gắn owner và hành động rõ ràng |

## 18. Checklist xác định đủ thời gian quan sát

Trước khi kết thúc xác minh sau triển khai, hãy xác nhận:

- [ ] Đã xác định các lỗi có thể xuất hiện trễ theo thay đổi.
- [ ] Cửa sổ quan sát bao phủ thời gian kích hoạt hoặc chu kỳ nghiệp vụ liên quan.
- [ ] Có minimum duration và minimum sample size phù hợp.
- [ ] Đã tính đến độ trễ ingest của metrics, logs, traces và webhook.
- [ ] Metric được phân tách theo release, version, cohort và loại giao dịch.
- [ ] Có cả leading indicator và lagging/business outcome.
- [ ] Queue, scheduler, cache, token, replication và tác vụ nền được theo dõi khi liên quan.
- [ ] Đã đánh giá trend tài nguyên, không chỉ snapshot tại một thời điểm.
- [ ] Guardrail có hard stop, warning, insufficient-data và telemetry-degraded state.
- [ ] Lỗi nghiêm trọng được xử lý ngay, không chờ hết observation window.
- [ ] Trạng thái Hold/Extend có lý do và điều kiện kết thúc rõ ràng.
- [ ] Rollback hoặc forward-fix đã được đánh giá cùng dữ liệu và side effect.
- [ ] Kết quả nghiệp vụ và reconciliation đã hoàn tất nếu thay đổi yêu cầu.
- [ ] Release record lưu bằng chứng, quyết định và owner.
- [ ] Có cơ chế liên kết alert phát sinh muộn với release tương ứng.

Quan sát đủ lâu không có nghĩa là chờ một khoảng thời gian tùy ý. Cửa sổ phải bao phủ các điều kiện có thể kích hoạt lỗi, có đủ mẫu và dữ liệu đã hoàn chỉnh để đánh giá. Readiness và smoke test xác nhận những điều kiện ban đầu; metric theo version, tác vụ nền, chu kỳ nghiệp vụ và đối soát phát hiện các vấn đề xuất hiện trễ. Khi chưa đủ bằng chứng, giữ trạng thái observing; khi có lỗi nghiêm trọng, giới hạn tác động ngay; chỉ kết thúc xác minh khi các tiêu chí đã định được đáp ứng và kết quả được lưu lại.

