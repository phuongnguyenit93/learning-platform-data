# Đối chiếu mục tiêu dịch vụ trước, trong và sau triển khai

Triển khai phần mềm có thể làm thay đổi hành vi phục vụ ngay cả khi không có lỗi khởi động. Một phiên bản mới có thể tăng độ trễ, làm tỷ lệ lỗi cao hơn, thay đổi thời gian xử lý tác vụ nền hoặc khiến một phụ thuộc bị quá tải. Vì vậy, kiểm thử độ tin cậy cần đối chiếu mục tiêu dịch vụ ở ba giai đoạn: **trước triển khai** để xác lập baseline và điều kiện cho phép thay đổi, **trong triển khai** để phát hiện sớm tác động của rollout, và **sau triển khai** để xác nhận dịch vụ đã ổn định trong điều kiện tải thực tế.

Một lần deploy được xem là hoàn tất về mặt kỹ thuật khi artifact đã được đưa lên môi trường. Điều đó chưa chứng minh dịch vụ vẫn đáp ứng SLI/SLO. Cần theo dõi hành vi đầu cuối, error budget, dữ liệu, phụ thuộc và các tác vụ nền trong toàn bộ cửa sổ triển khai. Nếu mục tiêu bị vi phạm, nhóm phải biết dừng rollout, giảm lưu lượng hoặc rollback theo tiêu chí đã định trước.

## 1. Mục tiêu dịch vụ và các chỉ số cần đối chiếu

Mục tiêu dịch vụ mô tả mức chất lượng mà người dùng hoặc hệ thống phụ thuộc kỳ vọng. Trong kiểm thử độ tin cậy, cần chuyển mục tiêu thành chỉ số có thể đo:

- **Availability / success rate:** tỷ lệ thao tác hợp lệ hoàn tất thành công.
- **Latency:** thời gian phản hồi, thường theo p50, p95 và p99 thay vì chỉ trung bình.
- **Correctness:** kết quả nghiệp vụ đúng, dữ liệu nhất quán và không mất hoặc nhân đôi giao dịch.
- **Freshness:** độ trễ cập nhật dữ liệu, cache hoặc replica.
- **Throughput:** số thao tác hoàn tất trong một đơn vị thời gian.
- **Queue health:** backlog, tuổi message, tốc độ xử lý và dead-letter.
- **Dependency health:** lỗi kết nối, timeout, retry, circuit breaker và connection pool.
- **Recovery:** thời gian phục hồi sau lỗi, failover, restart hoặc rollback.

SLI là cách đo một thuộc tính dịch vụ. SLO là mục tiêu đặt cho SLI trong một cửa sổ xác định. Ví dụ, SLI có thể là tỷ lệ request hợp lệ hoàn tất trong 500 ms; SLO có thể yêu cầu ít nhất 99,9% trong cửa sổ 30 ngày. Con số và cửa sổ phải lấy từ cam kết hoặc tiêu chí đã được nhóm thống nhất, không tự chọn sau khi xem kết quả deploy.

Mỗi chỉ số cần ghi rõ:

1. Đối tượng đo: dịch vụ, endpoint, luồng nghiệp vụ, tenant hay nhóm request.
2. Tử số và mẫu số: thao tác nào được tính thành công, thao tác nào bị loại trừ hợp lệ.
3. Cửa sổ đo: thời gian, số mẫu và cách xử lý dữ liệu đến muộn.
4. Nguồn đo: client, gateway, ứng dụng, database hoặc pipeline telemetry.
5. Ngưỡng mục tiêu và ngưỡng cảnh báo trong rollout.
6. Phân nhóm: phiên bản, vùng, instance pool hoặc nhóm canary để phát hiện tác động cục bộ.

Không nên dùng riêng CPU, memory hoặc process health làm bằng chứng SLO. Những chỉ số đó giúp giải thích nguyên nhân, nhưng người dùng quan tâm đến việc thao tác của họ có hoàn tất đúng và đúng hạn hay không.

## 2. Trước triển khai: xác lập baseline đáng tin cậy

Baseline là trạng thái tham chiếu của dịch vụ trước khi thay đổi. Nó giúp nhóm biết độ trễ, tỷ lệ lỗi và tải bình thường dao động ra sao để phân biệt tác động của bản phát hành với biến động vốn có.

Trước deploy, cần:

- Ghi phiên bản ứng dụng, image digest, cấu hình và feature flag hiện hành.
- Chọn cửa sổ baseline đại diện cho chu kỳ tải, bao gồm giờ cao điểm nếu liên quan.
- Đo SLI theo cùng định nghĩa sẽ dùng trong và sau deploy.
- Ghi throughput, concurrency, p95/p99, tỷ lệ lỗi và các lỗi phụ thuộc.
- Ghi trạng thái queue, replication lag, cache hit/miss và tài nguyên pool.
- Xác nhận pipeline metric, log, trace và client probe đang thu thập đầy đủ.
- Kiểm tra đồng hồ, timezone, sampling và nhãn phiên bản để so sánh đúng.
- Ghi các sự kiện ngoài kế hoạch như batch job, bảo trì phụ thuộc hoặc chiến dịch tăng tải.

Baseline không nên chỉ là một con số trung bình. Ví dụ, p95 có thể ổn định trong phần lớn ngày nhưng tăng mạnh mỗi khi batch job chạy. Nếu deploy diễn ra đúng thời điểm batch job, không ghi nhận chu kỳ này sẽ khiến nhóm quy kết nhầm nguyên nhân.

### Xác định điều kiện đủ để bắt đầu

Không nên triển khai khi dịch vụ vốn đang ở trạng thái không ổn định, trừ khi bản phát hành chính là biện pháp khắc phục đã được đánh giá. Các điều kiện bắt đầu có thể gồm:

- SLI chính đang trong ngưỡng cho phép và không có xu hướng xấu kéo dài.
- Error budget còn đủ theo chính sách phát hành.
- Không có incident nghiêm trọng hoặc thay đổi hạ tầng xung đột.
- Phụ thuộc thiết yếu khỏe và còn đủ capacity.
- Backup, rollback artifact và cấu hình trước đó có thể truy cập.
- Dashboard, alert và người trực theo dõi đã sẵn sàng.
- Smoke test và health check cho phiên bản mới đã được định nghĩa.

Nếu baseline không đủ dữ liệu hoặc telemetry có khoảng trống, hãy sửa khả năng đo trước khi dùng số liệu đó làm tiêu chí rollout. Không có baseline đáng tin cậy thì việc khẳng định deploy không làm suy giảm dịch vụ sẽ yếu.

## 3. Liên hệ error budget với quyết định triển khai

Error budget là phần sai lệch cho phép suy ra từ SLO trong một cửa sổ. Nó giúp cân bằng tốc độ thay đổi với độ tin cậy. Khi error budget còn nhiều và SLI ổn định, tổ chức có thể cho phép rollout theo chính sách. Khi budget gần cạn hoặc tốc độ tiêu thụ tăng, cần tăng mức thận trọng.

Trước deploy, ghi:

- Error budget còn lại trong cửa sổ SLO.
- Tốc độ tiêu thụ gần đây (burn rate).
- Ngưỡng burn rate cần dừng rollout hoặc yêu cầu đánh giá.
- Các loại lỗi được tính vào budget và cách loại trừ sự kiện không thuộc dịch vụ.

Trong deploy, theo dõi mức thay đổi của burn rate theo phiên bản. Một lỗi tăng nhẹ nhưng kéo dài có thể tiêu thụ budget nhanh hơn một đợt lỗi ngắn. Không nên chờ hết toàn bộ error budget mới dừng rollout; cần dùng ngưỡng cảnh báo sớm và quy tắc dừng đã định.

Error budget không thay thế các tiêu chí bảo vệ dữ liệu. Một lỗi mất giao dịch hoặc vi phạm quyền có thể không được phản ánh đầy đủ trong availability SLI. Vì vậy, rollout vẫn cần hard gate cho correctness, integrity và security.

## 4. Trong triển khai: đo tác động theo từng giai đoạn rollout

Rollout có thể diễn ra theo nhiều cách: rolling update, canary, blue-green hoặc chuyển traffic theo tỷ lệ. Dù chiến lược nào được dùng, cần liên kết sự kiện triển khai với số liệu dịch vụ để xác định khi nào phiên bản mới bắt đầu ảnh hưởng.

Một trình tự phổ biến:

1. Đưa phiên bản mới lên một nhóm nhỏ instance hoặc một tỷ lệ traffic giới hạn.
2. Xác minh readiness, startup, kết nối phụ thuộc và smoke test.
3. So sánh SLI của nhóm mới với nhóm đang chạy phiên bản cũ.
4. Giữ canary đủ lâu và đủ số mẫu để quan sát request ngắn, request dài và tác vụ nền.
5. Chỉ tăng tỷ lệ khi các tiêu chí bắt buộc đạt.
6. Lặp lại tại mỗi bước mở rộng.
7. Dừng rollout hoặc rollback nếu một ngưỡng vi phạm.

Không nên chỉ so sánh tổng metric của toàn hệ thống. Nếu canary chiếm 5% traffic, lỗi tăng gấp đôi trên canary có thể bị che bởi 95% traffic cũ. Cần phân nhóm theo release, instance pool, region hoặc traffic cohort.

### So sánh canary với baseline cùng thời điểm

Đối chiếu phiên bản mới với baseline lịch sử hữu ích nhưng có thể bị ảnh hưởng bởi biến động thời gian. Khi có thể, so sánh canary và control chạy đồng thời dưới tải và điều kiện tương đương. Nếu hai nhóm có phân bố traffic khác nhau, hãy phân tầng theo endpoint, loại request, tenant hoặc kích thước payload.

Các yếu tố cần kiểm soát:

- Cùng loại request và tỷ lệ đọc/ghi.
- Cùng vùng địa lý và đường mạng nếu có thể.
- Cùng giới hạn tài nguyên hoặc ghi rõ khác biệt.
- Cùng phiên bản phụ thuộc và cấu hình ngoài phạm vi thay đổi.
- Cùng cách đo, cửa sổ và quy tắc loại trừ.

Nếu bản phát hành bắt buộc thay đổi schema hoặc cấu hình, ghi đó là một phần của release unit. Không kết luận riêng code gây ra cải thiện nếu nhiều yếu tố cùng thay đổi.

## 5. Ngưỡng tiếp tục, tạm dừng và rollback

Trước khi bắt đầu, định nghĩa ba loại ngưỡng:

| Quyết định | Ví dụ điều kiện | Hành động |
| --- | --- | --- |
| Tiếp tục | SLI trong mục tiêu, không có hard gate vi phạm, canary đủ mẫu | Tăng tỷ lệ rollout theo bước |
| Tạm dừng | SLI dao động, mẫu chưa đủ, telemetry thiếu hoặc phụ thuộc có dấu hiệu quá tải | Giữ nguyên tỷ lệ, thu thập thêm bằng chứng và điều tra |
| Rollback | Vi phạm hard gate, burn rate vượt ngưỡng hoặc lỗi nghiêm trọng liên quan release | Ngừng mở rộng, chuyển về phiên bản an toàn theo runbook |

Ví dụ hard gate có thể là mất dữ liệu đã xác nhận, giao dịch trùng, vi phạm quyền truy cập hoặc lỗi schema không tương thích. Các lỗi này không nên được bù trừ bởi latency tốt hơn.

Rollback cũng là một thay đổi có rủi ro. Cần xác minh:

- Artifact và cấu hình phiên bản trước còn khả dụng.
- Database migration có tương thích ngược hoặc có quy trình khôi phục dữ liệu.
- Message và tác vụ đã phát ra từ phiên bản mới có thể được phiên bản cũ xử lý an toàn.
- Traffic được chuyển về đúng nhóm instance.
- SLI và tính toàn vẹn dữ liệu được kiểm tra sau rollback.

Không phải mọi migration đều có thể rollback bằng cách hạ binary. Với thay đổi schema không tương thích, có thể cần forward-fix hoặc một kế hoạch khôi phục riêng. Quyết định phải dựa trên khả năng tương thích đã được kiểm tra.

## 6. Theo dõi những gì trong lúc triển khai

Ngoài SLI chính, cần theo dõi các tín hiệu có thể giải thích hoặc dự báo suy giảm:

- Tỷ lệ request thành công, timeout và lỗi theo endpoint/release.
- p50, p95, p99 latency và throughput.
- CPU, memory, garbage collection, thread pool và connection pool.
- Database connection, lock wait, query latency, replication lag.
- Queue depth, queue age, consumer lag, retry và dead-letter.
- Cache hit/miss, eviction, stale entry và tải refill.
- Circuit breaker state, retry rate và lỗi kết nối phụ thuộc.
- Startup/readiness failures, restart count và crash loop.
- Tỷ lệ request đang chạy trên phiên bản mới và phiên bản cũ.

Metric cần có nhãn release hoặc cohort có tập giá trị giới hạn. Tránh đưa request ID, user ID hoặc key có độ đa dạng cao vào nhãn metric. Log và trace có thể giữ ID tương quan để điều tra từng request.

### Kiểm tra request dài và tác vụ nền

Một canary có thể qua smoke test nhưng vẫn lỗi ở các công việc kéo dài. Cần theo dõi request có thời gian xử lý dài, streaming, batch, worker, message consumer và lịch tác vụ. Kiểm tra shutdown/drain của phiên bản cũ, xử lý message trong lúc rollout và khả năng tiếp tục tác vụ sau khi instance bị thay.

Nếu worker mới và cũ cùng chạy trong một thời gian, cần xác minh hợp đồng message, idempotency và quyền sở hữu partition/lease để tránh xử lý trùng.

## 7. Sau triển khai: xác nhận ổn định thay vì chỉ xác nhận deploy thành công

Sau khi toàn bộ instance đã cập nhật, dịch vụ vẫn cần một cửa sổ quan sát. Một số vấn đề chỉ xuất hiện khi cache nguội, connection pool được sử dụng đầy đủ, batch job chạy hoặc queue backlog tích lũy.

Sau deploy, cần:

- Xác minh toàn bộ instance chạy đúng artifact và config revision.
- Kiểm tra SLI đầu cuối theo cùng định nghĩa và cửa sổ baseline.
- Theo dõi error budget/burn rate và cảnh báo.
- Kiểm tra dữ liệu, transaction, message và bất biến nghiệp vụ.
- Xác minh queue backlog và replication lag trở về vùng chấp nhận.
- Kiểm tra cache warm-up, invalidation và tỷ lệ stale data.
- Theo dõi các chu kỳ tác vụ nền liên quan.
- Xác nhận dashboard, alert và log không có khoảng trống.
- Ghi lại sự cố, rollback hoặc can thiệp thủ công đã xảy ra.

Một release không nên được tuyên bố ổn định chỉ vì deployment controller báo 100% replicas available. Trạng thái đó xác nhận orchestration, không xác nhận trải nghiệm người dùng hoặc tính đúng của dữ liệu.

## 8. Chọn cửa sổ quan sát sau deploy

Cửa sổ quan sát phải bao phủ những hành vi có khả năng bị ảnh hưởng. Với API request ngắn, có thể cần một số lượng mẫu đủ lớn trong các mức tải khác nhau. Với tác vụ theo giờ, cần quan sát ít nhất một chu kỳ liên quan. Với hệ thống có batch theo ngày hoặc kỳ đối soát, cần đánh giá thời điểm phù hợp trước khi kết luận hoàn tất.

Không chọn cửa sổ chỉ vì nó kết thúc nhanh. Cũng không cần kéo dài vô hạn nếu các tiêu chí đã đạt và rủi ro đã được bao phủ. Hãy căn cứ vào:

- Chu kỳ tải và lịch tác vụ nền.
- Tần suất lỗi hiếm hoặc điều kiện kích hoạt.
- Thời gian cache, token, lease và connection hết hạn.
- Thời gian xử lý backlog và eventual consistency.
- Mức rủi ro của thay đổi và phạm vi người dùng bị ảnh hưởng.

Nếu chưa thể bao phủ một chu kỳ quan trọng, báo cáo phải ghi rõ giới hạn và tiếp tục theo dõi chỉ số liên quan.

## 9. Đối chiếu dữ liệu và tính nhất quán sau release

Một bản phát hành có thể giữ availability tốt nhưng làm thay đổi sai dữ liệu. Ví dụ, thay đổi logic retry có thể tạo giao dịch trùng; thay đổi consumer có thể làm mất message; migration có thể chuyển đổi sai giá trị; cache có thể tiếp tục phục vụ dữ liệu cũ.

Kiểm tra sau deploy nên gồm:

- Đối chiếu số lượng bản ghi hoặc giao dịch theo khoảng thời gian phát hành.
- Kiểm tra bất biến nghiệp vụ như tổng tiền, trạng thái đơn và quan hệ khóa.
- Kiểm tra duplicate, missing event, dead-letter và message chưa xác nhận.
- Xác minh idempotency và trạng thái giao dịch có kết quả chưa xác định.
- So sánh dữ liệu trước/sau migration bằng truy vấn hoặc checksum phù hợp.
- Kiểm tra quyền truy cập và cách phân tách tenant.

Nếu có thay đổi schema, cần xác minh cả ứng dụng phiên bản cũ và mới trong giai đoạn rollout hỗn hợp. Một migration chỉ an toàn khi các phiên bản cùng tồn tại có thể đọc/ghi theo hợp đồng tương thích đã định.

## 10. Ví dụ: canary làm tăng latency database

Giả sử một release thay đổi cách truy vấn danh sách đơn hàng. Baseline trước deploy cho thấy p95 API là 220 ms, database query p95 là 70 ms và tỷ lệ lỗi trong mục tiêu. Khi mở 5% traffic cho canary, p95 API tăng lên 480 ms và query p95 tăng lên 260 ms, trong khi control vẫn gần baseline.

Quy trình đánh giá:

1. Xác minh canary và control nhận loại request, payload và tải tương đương.
2. Kiểm tra release/config revision để chắc chắn khác biệt chính là bản thay đổi.
3. Xem query plan, số truy vấn, lock wait, connection pool và cache behavior.
4. Giữ rollout ở 5% để tránh mở rộng tác động.
5. Nếu ngưỡng latency hoặc burn rate đã định bị vi phạm, dừng rollout và rollback hoặc chuyển sang bản sửa.
6. Sau rollback, xác minh p95, throughput, dữ liệu và SLI trở về vùng baseline.

Không nên tiếp tục mở 25%, 50% chỉ vì tỷ lệ lỗi HTTP chưa tăng. Latency có thể là tín hiệu sớm của quá tải; khi tăng traffic, queue và connection pool có thể nhanh chóng cạn.

## 11. Ví dụ: release thay đổi worker và backlog

Một release thay đổi consumer để xử lý message nhanh hơn. Trong giai đoạn deploy, worker cũ và mới cùng tồn tại. API vẫn trả response bình thường, nhưng queue age tăng và số message retry tăng.

Để đánh giá:

- So sánh throughput xử lý, lỗi, retry và dead-letter theo phiên bản worker.
- Xác minh partition/lease không bị hai worker cùng sở hữu ngoài thiết kế.
- Kiểm tra ack chỉ xảy ra sau khi hiệu ứng nghiệp vụ được commit.
- Đối soát message đã nhận, đã xử lý và còn tồn đọng.
- Theo dõi tải lên database và downstream khi worker tăng concurrency.
- Chỉ kết thúc cửa sổ rollout khi backlog và queue age trở về mục tiêu.

Nếu API availability đạt nhưng backlog tiếp tục tăng, dịch vụ chưa ổn định ở cấp nghiệp vụ. Có thể cần dừng mở rộng worker, giảm concurrency hoặc rollback theo tiêu chí.

## 12. Ma trận đối chiếu trước, trong và sau triển khai

| Nhóm | Trước triển khai | Trong triển khai | Sau triển khai |
| --- | --- | --- | --- |
| SLI/SLO | Ghi baseline, ngưỡng và cửa sổ | So sánh theo release/cohort | Xác nhận duy trì mục tiêu qua cửa sổ đủ dài |
| Error budget | Ghi budget và burn rate | Theo dõi tốc độ tiêu thụ | Xác nhận budget không bị tiêu thụ bất thường |
| Latency/throughput | Đo phân vị và tải nền | So sánh canary/control | Kiểm tra tải cao và chu kỳ tác vụ |
| Dependencies | Xác nhận trạng thái, capacity | Theo dõi timeout, retry, breaker và pool | Kiểm tra phục hồi và backlog |
| Data integrity | Snapshot/đối soát ban đầu | Theo dõi transaction, migration, message | Đối chiếu dữ liệu và bất biến nghiệp vụ |
| Rollback | Chuẩn bị artifact, config và runbook | Sẵn sàng dừng hoặc rollback | Xác minh đường lui vẫn dùng được cho release tiếp theo |
| Observability | Kiểm tra pipeline và dashboard | Gắn release ID, ghi timeline | Lưu bằng chứng và xử lý khoảng trống |
| Quyết định | Đủ điều kiện bắt đầu? | Tiếp tục, tạm dừng hay rollback? | Ổn định, cần theo dõi thêm hay mở incident? |

## 13. Quy trình triển khai có cổng kiểm soát

Một quy trình thực tế có thể chia thành các cổng:

**Gate 1 — Ready to deploy**

- Baseline đủ tin cậy.
- SLI/SLO, error budget và hard gates được thống nhất.
- Artifact, config, migration và rollback plan đã được kiểm tra.
- Người theo dõi và cảnh báo sẵn sàng.

**Gate 2 — Canary accepted**

- Smoke test và readiness đạt.
- Canary có đủ mẫu và được so sánh với control.
- Không vi phạm correctness, security hoặc integrity gate.
- SLI, latency, error rate và capacity nằm trong ngưỡng.

**Gate 3 — Rollout expansion**

- Mỗi bước mở rộng đều có cửa sổ quan sát và điều kiện dừng.
- Không có tín hiệu burn rate hoặc dependency degradation vượt ngưỡng.
- Tác vụ nền và queue tiếp tục hoạt động đúng.

**Gate 4 — Post-deploy stable**

- Toàn bộ instance chạy đúng release/config.
- SLI và dữ liệu đạt tiêu chí trong cửa sổ đã định.
- Queue, cache, replica và tác vụ nền ổn định.
- Bằng chứng được lưu và giới hạn chưa bao phủ được ghi rõ.

Nếu một gate không đạt, không chuyển sang gate tiếp theo chỉ vì lịch phát hành. Ghi rõ tiêu chí chưa đạt và quyết định xử lý.

## 14. Báo cáo kết quả triển khai

Một báo cáo nên đủ thông tin để người khác đánh giá release:

1. Release ID, commit/build/image digest và config revision.
2. Phạm vi dịch vụ, endpoint, vùng, tenant hoặc nhóm người dùng bị ảnh hưởng.
3. Baseline và mục tiêu SLI/SLO trước deploy.
4. Timeline rollout, tỷ lệ traffic và sự kiện quan trọng.
5. SLI/SLI guardrail theo từng cohort và cửa sổ.
6. Error budget/burn rate trước, trong và sau.
7. Kết quả kiểm tra dữ liệu, queue, migration và phụ thuộc.
8. Các cảnh báo, can thiệp, tạm dừng hoặc rollback.
9. Cửa sổ sau deploy đã quan sát và các chu kỳ chưa được bao phủ.
10. Kết luận, rủi ro còn lại và hành động tiếp theo có chủ sở hữu.

Không ghi “deploy thành công” như kết luận duy nhất. Có thể báo riêng trạng thái deployment controller, trạng thái SLI, trạng thái dữ liệu và mức độ hoàn tất quan sát sau release.

## 15. Những lỗi thường gặp

- Chỉ đo SLI sau deploy mà không có baseline trước đó.
- So sánh tổng hệ thống, để lỗi canary bị che bởi phần lớn traffic cũ.
- Dùng trung bình latency và bỏ qua p95/p99.
- Dừng theo dõi ngay khi replicas available.
- Không gắn metric với release/config revision.
- Bỏ qua batch job, worker và queue vì API vẫn trả thành công.
- Không kiểm tra dữ liệu hoặc migration sau release.
- Đặt ngưỡng rollback sau khi xem kết quả.
- Rollback binary mà không xem xét schema và message đã phát.
- Coi error budget còn lại là lý do bỏ qua lỗi correctness hoặc security.
- Không ghi giới hạn của cửa sổ quan sát.

## 16. Checklist đối chiếu mục tiêu dịch vụ

- [ ] SLI, SLO, mẫu số, cửa sổ và nguồn đo được định nghĩa trước.
- [ ] Baseline bao phủ tải và chu kỳ hoạt động đại diện.
- [ ] Error budget và burn-rate threshold được ghi nhận.
- [ ] Artifact, config, migration và rollback plan được kiểm tra.
- [ ] Canary/control được phân nhóm và so sánh dưới điều kiện tương đương.
- [ ] Mỗi bước rollout có ngưỡng tiếp tục, tạm dừng và rollback.
- [ ] Theo dõi p95/p99, error rate, throughput, dependencies và tài nguyên.
- [ ] Request dài, worker, queue và tác vụ nền được bao phủ.
- [ ] Correctness, transaction, migration và dữ liệu được đối soát.
- [ ] Sau deploy, tất cả instance chạy đúng release/config revision.
- [ ] Cửa sổ quan sát bao phủ chu kỳ và rủi ro liên quan.
- [ ] Bằng chứng, timeline, quyết định và giới hạn còn lại được lưu.

Đối chiếu mục tiêu dịch vụ xuyên suốt trước, trong và sau triển khai giúp nhóm nhận ra tác động của thay đổi ở đúng thời điểm, dừng rollout trước khi ảnh hưởng lan rộng và chỉ tuyên bố ổn định khi SLI/SLO, dữ liệu và các luồng nghiệp vụ đều đạt tiêu chí. Deployment hoàn tất là một mốc kỹ thuật; độ tin cậy chỉ được xác nhận bằng hành vi dịch vụ đã đo và bằng chứng có thể kiểm tra lại.
