# Điều kiện tiếp tục, tạm dừng hoặc kích hoạt phương án phục hồi

Sau khi một phiên bản bắt đầu nhận traffic, nhóm phát hành cần quyết định có tiếp tục rollout, giữ nguyên tỷ lệ hiện tại để quan sát, tạm dừng hay kích hoạt phương án phục hồi. Quyết định này phải dựa trên tín hiệu runtime và nghiệp vụ, phạm vi người dùng bị ảnh hưởng, chất lượng dữ liệu và khả năng quay lại trạng thái an toàn.

Một dashboard có nhiều biểu đồ chưa đủ để đưa ra quyết định nhất quán. Trước rollout, nhóm cần xác định tín hiệu nào là release gate, baseline nào được dùng để so sánh, ngưỡng nào yêu cầu dừng, thời gian quan sát tối thiểu và ai có quyền quyết định. Khi các điều kiện đã rõ, người vận hành có thể xử lý nhanh mà không phải tự diễn giải lại tiêu chí giữa lúc sự cố đang diễn ra.

## 1. Ba quyết định chính trong một rollout

Trong mỗi phase của rollout, trạng thái vận hành thường rơi vào một trong ba hướng:

- **Tiếp tục (continue):** các gate bắt buộc đạt, tín hiệu ổn định trong cửa sổ quan sát và không có điều kiện dừng. Có thể tăng traffic hoặc chuyển sang phase tiếp theo.
- **Tạm dừng (pause):** dữ liệu chưa đủ, có tín hiệu bất thường cần xác minh hoặc một điều kiện phụ thuộc chưa hoàn tất. Giữ tỷ lệ hiện tại, không mở rộng phạm vi ảnh hưởng trong khi điều tra.
- **Phục hồi (recover):** đã chạm ngưỡng nghiêm trọng hoặc có bằng chứng lỗi ảnh hưởng tới người dùng/dữ liệu. Kích hoạt hành động đã chuẩn bị như chuyển traffic về phiên bản trước, tắt feature flag, roll-forward, compensation hoặc quy trình phục hồi dữ liệu.

Pause là một quyết định có chủ đích, không phải trạng thái thất bại. Nó tạo thời gian để xác minh một tín hiệu chưa rõ mà không làm tăng thêm số người dùng chịu ảnh hưởng. Ngược lại, khi có điều kiện phục hồi bắt buộc, tiếp tục quan sát mà không hành động có thể làm phạm vi sự cố tăng lên.

## 2. Xác định release gate trước khi bắt đầu

Release gate là điều kiện phải đạt trước khi cho phép rollout chuyển sang bước tiếp theo. Gate nên được xác định từ rủi ro của thay đổi và mục tiêu dịch vụ.

Các nhóm gate phổ biến:

1. **Artifact và cấu hình:** đúng digest, source revision, config revision, signer và policy.
2. **Runtime health:** replica sẵn sàng, startup hoàn tất, không có restart bất thường và dependency kết nối được.
3. **Reliability:** error rate, timeout, availability và tỷ lệ request thành công nằm trong ngưỡng.
4. **Performance:** latency p50/p95/p99, throughput, queue lag và saturation không suy giảm ngoài mức cho phép.
5. **Business correctness:** giao dịch, thanh toán, đơn hàng, tác vụ hoặc kết quả nghiệp vụ không vi phạm invariant.
6. **Data integrity:** không có sai lệch dữ liệu nghiêm trọng, migration và consumer tương thích.
7. **Security:** không phát hiện vấn đề bảo mật nghiêm trọng hoặc vi phạm policy mới.
8. **Observability:** metric, log, trace, deployment marker và alert hoạt động đủ để đánh giá phase.
9. **Recovery readiness:** phương án rollback/roll-forward có thể thực hiện và người chịu trách nhiệm đã sẵn sàng.

Không phải mọi gate đều cần cùng ngưỡng cho mọi service. API đọc dữ liệu, hệ thống thanh toán và worker xử lý batch có đặc tính rủi ro khác nhau. Service owner cần xác định gate gắn với SLO, dữ liệu và tác động nghiệp vụ của service đó.

## 3. Chọn tín hiệu phản ánh đúng trải nghiệm người dùng

Không nên đánh giá rollout chỉ bằng CPU, memory hoặc trạng thái Pod. Các chỉ số hạ tầng có thể bình thường trong khi request thất bại do lỗi logic, hoặc tăng tạm thời trong lúc warm-up nhưng người dùng vẫn được phục vụ tốt.

Nên kết hợp các tín hiệu:

- **Availability:** tỷ lệ request hoặc giao dịch thành công theo định nghĩa dịch vụ.
- **Error rate:** lỗi 5xx, lỗi ứng dụng, timeout và lỗi nghiệp vụ được phân loại.
- **Latency:** phân vị p50/p95/p99, thời gian xử lý dependency và thời gian hoàn tất giao dịch.
- **Traffic:** request rate, số người dùng/tenant, số message hoặc batch được xử lý.
- **Saturation:** CPU, memory, thread/worker pool, connection pool, file descriptor và queue capacity.
- **Dependency health:** database, cache, broker, identity provider và API đối tác.
- **Business outcome:** tỷ lệ thanh toán thành công, đơn hàng hợp lệ, tỷ lệ hoàn tất workflow hoặc dữ liệu được ghi đúng.
- **Data correctness:** duplicate, missing record, invariant violation, reconciliation mismatch và dead-letter.

Chọn một tập tín hiệu nhỏ nhưng có ý nghĩa hơn là theo dõi quá nhiều biểu đồ không gắn với quyết định. Mỗi tín hiệu dùng làm gate cần có định nghĩa, nguồn dữ liệu, độ trễ, owner và hành động khi vượt ngưỡng.

## 4. Thiết lập baseline trước rollout

Baseline là trạng thái tham chiếu để đánh giá thay đổi sau khi phiên bản mới nhận traffic. Nếu không có baseline phù hợp, nhóm khó phân biệt ảnh hưởng của release với dao động vốn có của hệ thống.

Baseline nên được lấy từ:

- Khoảng thời gian gần đây khi service hoạt động bình thường.
- Cùng khung giờ/ngày nếu traffic có tính mùa vụ hoặc chu kỳ.
- Nhóm control không nhận phiên bản mới trong canary.
- SLO và error budget đã được thống nhất.
- Phân bố metric theo region, tenant, endpoint hoặc loại giao dịch.

Ghi nhận cả giá trị trung bình và phân bố. Latency trung bình có thể ổn định trong khi p99 tăng mạnh; error rate tổng thể có thể thấp nhưng một endpoint quan trọng bị lỗi nhiều. Baseline cần được phân đoạn theo nhóm có ý nghĩa và đủ lượng mẫu.

Nếu service đang có incident hoặc tải bất thường trước rollout, cần xử lý hoặc ghi rõ điều kiện nền. Không nên dùng một baseline đã suy giảm để hợp thức hóa chất lượng kém của phiên bản mới.

## 5. Xác định ngưỡng cảnh báo, ngưỡng pause và ngưỡng phục hồi

Không phải mọi cảnh báo đều yêu cầu rollback. Có thể phân cấp ngưỡng để phản ứng theo mức độ nghiêm trọng:

| Mức | Ý nghĩa | Hành động điển hình |
|---|---|---|
| Bình thường | Metric nằm trong dải baseline/SLO | Tiếp tục quan sát theo lịch |
| Cảnh báo | Có suy giảm nhẹ hoặc tín hiệu mới cần xác minh | Tăng quan sát, kiểm tra phân đoạn và dependency |
| Pause threshold | Tín hiệu vượt mức cho phép để mở rộng rollout | Giữ traffic weight, dừng phase tiếp theo, điều tra |
| Recovery threshold | Lỗi nghiêm trọng, vi phạm dữ liệu hoặc SLO burn quá nhanh | Kích hoạt phương án phục hồi đã phê duyệt |
| Critical stop | Rủi ro an toàn, bảo mật hoặc mất dữ liệu đang diễn ra | Dừng tác động ngay, containment và gọi incident owner |

Ngưỡng có thể dựa trên giá trị tuyệt đối, mức thay đổi so với baseline, tỷ lệ tăng hoặc kết hợp nhiều điều kiện. Ví dụ, p95 vượt SLO trong 5 phút và error rate tăng đáng kể so với control có thể yêu cầu pause. Một lỗi ghi sai dữ liệu thanh toán có thể cần phục hồi ngay dù số lượng request lỗi còn thấp.

Ngưỡng phải gắn với cửa sổ thời gian và số lượng mẫu tối thiểu. Một spike đơn lẻ có thể là nhiễu; một lỗi hiếm nhưng có tác động nghiêm trọng có thể không được phép chờ đủ mẫu. Hãy phân biệt điều kiện thống kê với điều kiện an toàn bắt buộc.

## 6. SLO và error budget trong quyết định rollout

Service Level Objective (SLO) mô tả mục tiêu độ tin cậy trong một cửa sổ thời gian, ví dụ tỷ lệ request thành công hoặc latency dưới ngưỡng. Error budget là phần lỗi có thể chấp nhận tương ứng với SLO trong cửa sổ đó.

Trong rollout, SLO giúp đánh giá tác động lên trải nghiệm thực tế thay vì chỉ nhìn trạng thái triển khai. Nếu phiên bản mới làm error budget burn nhanh bất thường, nhóm có thể pause rollout hoặc phục hồi trước khi vi phạm SLO kéo dài.

Một số nguyên tắc:

- Dùng SLI/SLO phù hợp với hành trình người dùng quan trọng.
- Theo dõi error budget burn rate theo cửa sổ ngắn và dài.
- Không để một metric tổng hợp che giấu lỗi ở endpoint hoặc cohort quan trọng.
- Đặt ngưỡng rollout dựa trên mức rủi ro của release và chính sách reliability.
- Nếu error budget đã cạn hoặc đang burn nhanh, cần hạn chế thay đổi rủi ro cao theo chính sách service.

SLO không thay thế các gate về data integrity, security hoặc compliance. Một hệ thống có thể đáp ứng availability nhưng vẫn ghi sai dữ liệu; các điều kiện này cần được đánh giá riêng.

## 7. Cửa sổ quan sát và thời gian warm-up

Sau khi chuyển một phần traffic, cần chờ đủ thời gian để thu thập tín hiệu có ý nghĩa. Cửa sổ quá ngắn dễ tạo quyết định từ mẫu nhỏ; cửa sổ quá dài làm chậm phát hiện lỗi.

Khi xác định thời gian quan sát, cân nhắc:

- Thời gian metric được scrape, aggregate và ingest.
- Request rate và số mẫu cần thiết để so sánh.
- Warm-up của JVM, cache, connection pool hoặc JIT.
- Thời gian autoscaler bổ sung capacity.
- Chu kỳ job, batch, queue và tác vụ định kỳ.
- Độ trễ của dependency hoặc callback bên ngoài.
- Thời gian đủ để quan sát một luồng nghiệp vụ đầu-cuối.

Không nên dùng sleep cố định làm bằng chứng hệ thống đã ổn định. Tốt hơn là dùng điều kiện metric có deadline: chỉ chuyển phase khi đủ số mẫu, metric nằm trong ngưỡng liên tục trong một khoảng thời gian và các gate bắt buộc đạt. Nếu traffic quá thấp để đánh giá, có thể cần synthetic check hoặc kéo dài cửa sổ quan sát.

## 8. Phân đoạn tín hiệu theo phiên bản và phạm vi ảnh hưởng

Metric tổng hợp của service có thể che giấu lỗi chỉ xuất hiện ở phiên bản mới hoặc một nhóm người dùng. Vì vậy, cần phân đoạn tín hiệu theo các chiều phù hợp:

- Service version hoặc artifact digest.
- Region, cluster, availability zone và cell.
- Canary cohort, tenant hoặc nhóm người dùng.
- Endpoint, RPC method hoặc loại giao dịch.
- Client version hoặc API version.
- Dependency, database shard hoặc queue partition.

Ví dụ, error rate toàn service là 0,3% nhưng riêng canary 10% traffic có error rate 3%. Nếu chỉ nhìn metric tổng, nhóm có thể bỏ qua một lỗi nghiêm trọng. Ngược lại, một lỗi ở dependency dùng chung có thể tác động đồng đều lên cả control và canary; so sánh hai nhóm giúp tránh quy kết sai cho artifact mới.

Không đưa mọi ID duy nhất như deployment ID hoặc user ID vào metric label nếu làm cardinality tăng cao. Dùng dimension có tập giá trị kiểm soát; các ID chi tiết nên nằm trong log, trace hoặc change event.

## 9. So sánh canary với control

Khi có thể giữ một nhóm control chạy phiên bản cũ, so sánh canary/control giúp tách ảnh hưởng của release khỏi thay đổi chung của hệ thống.

Quy trình đánh giá:

1. Chọn nhóm canary và control có đặc điểm traffic tương đương.
2. Ghi nhận baseline của hai nhóm trước khi chuyển traffic.
3. Chuyển tỷ lệ nhỏ sang phiên bản mới.
4. So sánh error rate, latency, throughput và business outcome theo cùng cửa sổ.
5. Kiểm tra traffic mix, region, tenant và dependency có cân bằng không.
6. Tăng tỷ lệ khi chênh lệch nằm trong ngưỡng và các gate khác đạt.

Nếu canary nhận toàn bộ request phức tạp còn control nhận request đơn giản, so sánh trực tiếp có thể gây kết luận sai. Cần phân tầng theo endpoint, tenant hoặc loại giao dịch. Canary/control cũng không độc lập nếu cả hai cùng ghi một database hoặc cùng phụ thuộc một dịch vụ đang lỗi; phải đánh giá shared dependency và shared state.

## 10. Điều kiện tiếp tục rollout

Có thể tiếp tục sang phase tiếp theo khi các điều kiện sau đều được đáp ứng:

- Artifact digest và config revision đúng với release được duyệt.
- Readiness và health check đạt ở phạm vi target hiện tại.
- Error rate, latency và availability nằm trong ngưỡng đã định.
- Không có dấu hiệu saturation hoặc capacity headroom không đủ cho phase kế tiếp.
- Business metric và data invariant đạt; không có duplicate/missing record nghiêm trọng.
- Dependency và queue không có backlog bất thường.
- Không có security/policy finding mới vượt ngưỡng.
- Cửa sổ quan sát đã đủ dữ liệu và không có alert chưa được giải thích.
- Phương án phục hồi vẫn khả dụng cho phạm vi traffic sắp tăng.

Quyết định continue nên ghi rõ phase hiện tại, phase tiếp theo, metric đã kiểm tra, thời gian quan sát và người/automation đưa ra quyết định. Với rollout tự động, cần lưu policy version và giá trị thực tế để người vận hành hiểu vì sao pipeline tiếp tục.

## 11. Điều kiện tạm dừng rollout

Pause phù hợp khi chưa đủ bằng chứng để tiếp tục nhưng chưa có lý do bắt buộc phải phục hồi ngay.

Ví dụ:

- Metric có xu hướng xấu nhưng số mẫu còn quá ít.
- p95 tăng nhẹ nhưng error rate chưa tăng và cần kiểm tra warm-up/cache.
- Một region chưa hoàn tất readiness trong khi region khác ổn định.
- Dependency có latency bất thường và chưa rõ có liên quan tới release.
- Dashboard hoặc telemetry bị thiếu, khiến không thể đánh giá đúng.
- Một migration batch chậm hơn dự kiến nhưng dữ liệu vẫn nhất quán.
- Approval hoặc điều kiện change window chưa hoàn tất.

Khi pause:

1. Giữ nguyên hoặc giảm tỷ lệ traffic theo quy trình đã định.
2. Không mở rộng thêm target/region/cohort.
3. Ghi change marker `rollout.paused` kèm lý do và thời điểm.
4. Bảo toàn log, trace, metric và trạng thái hệ thống.
5. Chỉ định owner điều tra và deadline đánh giá lại.
6. Đưa ra quyết định tiếp tục, hủy phase hoặc phục hồi sau khi có bằng chứng.

Pause không nên kéo dài vô thời hạn. Cần có timeout hoặc thời điểm review lại; nếu không thể khôi phục observability hoặc đáp ứng gate trong thời gian cho phép, phải chuyển sang phương án an toàn đã định.

## 12. Điều kiện kích hoạt phương án phục hồi

Phục hồi cần được kích hoạt khi có bằng chứng vượt ngưỡng đã định hoặc có điều kiện an toàn bắt buộc. Ví dụ:

- Error rate hoặc timeout vượt recovery threshold trong cửa sổ quy định.
- SLO burn rate tăng nhanh và tiếp tục xấu đi.
- Giao dịch trọng yếu thất bại hoặc kết quả nghiệp vụ sai.
- Data invariant bị vi phạm, dữ liệu bị ghi trùng/mất hoặc migration gây hỏng dữ liệu.
- Phiên bản mới gây saturation làm ảnh hưởng các service khác.
- Lỗi bảo mật hoặc quyền truy cập ngoài dự kiến.
- Health check thất bại trên diện rộng và không có khả năng phục hồi trong thời gian cho phép.
- Không thể xác định trạng thái an toàn của rollout sau một thao tác có tác động.

Phương án phục hồi có thể là rollback traffic/code, tắt feature flag, pause consumer, roll-forward, compensation hoặc restore dữ liệu. Không phải mọi lỗi đều nên rollback artifact; cần chọn hành động giải quyết đúng nguồn lỗi và không làm mất dữ liệu hợp lệ.

## 13. Chọn hành động phục hồi phù hợp

| Tình huống | Hành động ban đầu | Điều cần xác minh |
|---|---|---|
| Lỗi chỉ xuất hiện ở canary và phiên bản cũ tương thích dữ liệu | Dừng tăng traffic, chuyển traffic về phiên bản cũ | Schema/data compatibility, capacity của phiên bản cũ |
| Feature mới gây lỗi nhưng code nền vẫn ổn | Tắt feature flag hoặc giảm cohort | Flag có thực sự chặn mọi đường side effect không |
| Migration đã chạy và dữ liệu mới không tương thích code cũ | Giữ schema, cân nhắc roll-forward | Code sửa có thể đọc dữ liệu hiện tại không |
| Dependency bên ngoài đang lỗi trên cả hai phiên bản | Pause rollout, xử lý dependency | Có bằng chứng release không làm tăng tác động không |
| Queue consumer mới tạo side effect sai | Pause consumer/producer theo kế hoạch, đối soát message | Message đã xử lý, idempotency và compensation |
| Cấu hình sai ở một region | Khôi phục config revision hoặc cô lập region | Artifact có đúng không, config propagation đã hoàn tất chưa |
| Dữ liệu bị mất hoặc biến đổi sai diện rộng | Dừng writer, bảo toàn evidence, kích hoạt data recovery plan | RPO/RTO, backup/PITR và dữ liệu hợp lệ phát sinh sau backup |
| Không đủ telemetry để đánh giá | Pause rollout và khôi phục khả năng quan sát | Tín hiệu nào thiếu, có thể dùng nguồn độc lập nào |

Rollback chỉ an toàn khi phiên bản cũ tương thích với dữ liệu và dependency hiện tại. Nếu điều kiện này không đạt, roll-forward hoặc compensation có thể là lựa chọn ít rủi ro hơn.

## 14. Điều kiện trước khi rollback traffic hoặc code

Trước khi chuyển traffic về phiên bản cũ, xác minh:

- Phiên bản cũ còn sẵn sàng và đủ capacity để nhận tải.
- Schema và dữ liệu mới vẫn được phiên bản cũ hiểu đúng.
- Writer/worker mới đã được dừng hoặc kiểm soát để không tiếp tục tạo dữ liệu không tương thích.
- Message backlog, session, cache và connection dài hạn đã được đánh giá.
- Không có migration phá hủy hoặc thay đổi không thể đảo ngược chưa xử lý.
- Config/secret reference của phiên bản cũ còn hợp lệ.
- Routing và connection draining có thể thực hiện an toàn.
- Có owner điều phối, người thực hiện và tiêu chí xác minh sau rollback.

Không nên xóa môi trường mới ngay khi chuyển traffic về phiên bản cũ. Giữ log, metric và artifact liên quan để điều tra; cô lập workload lỗi khỏi traffic nếu cần.

## 15. Phục hồi dữ liệu và side effect

Nếu release đã ghi dữ liệu hoặc gọi hệ thống bên ngoài, đổi phiên bản không hoàn tác được những tác động đó. Cần phân biệt rollback code với phục hồi dữ liệu.

Trước khi chạy migration ngược hoặc restore snapshot, hãy xác định:

- Dữ liệu nào bị ảnh hưởng và khoảng thời gian phát sinh.
- Có thể sửa có chọn lọc hay cần restore toàn bộ.
- Có backup/PITR và đã thử restore chưa.
- Các giao dịch hợp lệ sau thời điểm backup có thể được giữ lại bằng cách nào.
- Event/message nào đã phát hoặc đã xử lý.
- Side effect như thanh toán, email, webhook cần compensation hay không.
- Ai phê duyệt thay đổi dữ liệu và ai xác nhận tính toàn vẹn sau phục hồi.

Nếu dữ liệu mới không tương thích với code cũ, có thể giữ schema và triển khai bản sửa roll-forward. Nếu đã có tác động bên ngoài, cần dùng idempotency key, audit record và quy trình compensation. Không chạy migration phá hủy chỉ để làm cho pipeline có trạng thái xanh.

## 16. Tự động hóa quyết định nhưng giữ quyền kiểm soát

Automation có thể đánh giá metric và chuyển phase, nhưng cần giới hạn hành động theo policy. Tự động hóa tốt phải giải thích được tín hiệu nào kích hoạt quyết định, giá trị nào được đo và thao tác nào đã thực hiện.

Một mô hình điều khiển có thể gồm:

1. Thu thập metric theo service/version/region/cohort.
2. Đợi đủ cửa sổ và số mẫu.
3. Kiểm tra các hard gate như data integrity và security.
4. Đánh giá ngưỡng continue, pause hoặc recover.
5. Thực hiện hành động được policy cho phép.
6. Phát change marker và lưu decision record.
7. Xác minh trạng thái thực tế sau hành động.

Automation nên có giới hạn số lần tăng traffic, timeout cho trạng thái pause và circuit breaker cho các tín hiệu nghiêm trọng. Các hành động phá hủy hoặc phục hồi dữ liệu có thể yêu cầu approval của người có trách nhiệm. Cần có cách dừng automation nếu telemetry sai hoặc hệ thống điều khiển mất kết nối.

## 17. Decision record cho mỗi phase

Mỗi quyết định quan trọng nên để lại record đủ để người khác hiểu tại sao rollout tiếp tục, tạm dừng hoặc phục hồi.

Record nên có:

- Release ID, deployment ID, artifact digest và config revision.
- Service, environment, region, cohort và rollout phase.
- Khoảng thời gian được đánh giá và baseline dùng để so sánh.
- Metric/gate được kiểm tra, giá trị quan sát và ngưỡng.
- Kết quả: `continue`, `pause`, `recover` hoặc `unknown`.
- Lý do, bằng chứng và alert liên quan.
- Actor hoặc policy/automation version đưa ra quyết định.
- Người phê duyệt nếu có.
- Hành động tiếp theo, owner và thời điểm review.
- Kết quả xác minh sau hành động.

Không chỉ lưu trạng thái cuối cùng. Nếu một phase pause rồi tiếp tục, cần giữ cả hai quyết định cùng bằng chứng tương ứng. Record nên bất biến; sửa sai bằng correction event có liên kết thay vì ghi đè lịch sử.

## 18. Ví dụ: canary có latency tăng nhưng chưa vượt ngưỡng phục hồi

Giả sử `catalog-api` bắt đầu canary 5% traffic. Sau 3 phút, p95 latency tăng từ 140 ms lên 210 ms; error rate vẫn gần baseline, CPU tăng nhẹ và cache hit rate thấp do warm-up.

Nhóm có thể:

1. So sánh canary với control trong cùng region và cùng loại request.
2. Kiểm tra số mẫu, cache warm-up và thời gian metric ingestion.
3. Giữ traffic ở 5%, không tăng lên 25% khi chưa đủ dữ liệu.
4. Kiểm tra database query latency và connection pool để xác định nguồn tăng latency.
5. Nếu p95 trở lại ngưỡng và business outcome ổn định trong cửa sổ đã định, ghi decision `continue` và tăng traffic theo phase.
6. Nếu latency tiếp tục tăng hoặc error rate chạm pause threshold, giữ phase và điều tra thêm.
7. Nếu chạm recovery threshold hoặc có lỗi nghiệp vụ nghiêm trọng, chuyển traffic về phiên bản cũ theo kế hoạch.

Trong ví dụ này, pause là quyết định phù hợp khi chưa đủ bằng chứng. Tăng traffic chỉ vì error rate chưa tăng có thể làm lỗi hiệu năng lan rộng; rollback ngay khi p95 tăng nhẹ cũng có thể phản ứng quá mức nếu nguyên nhân chỉ là warm-up đã được dự kiến.

## 19. Ví dụ: lỗi dữ liệu buộc phải phục hồi ngay

Giả sử phiên bản mới của `billing-api` ghi số tiền theo đơn vị xu, trong khi một nhánh code cũ vẫn hiểu trường đó là đơn vị đồng. Sau khi canary 2%, nhóm phát hiện một số hóa đơn có tổng tiền sai dù availability và latency vẫn bình thường.

Các bước cần thực hiện:

1. Kích hoạt hard stop vì data correctness là gate bắt buộc.
2. Dừng tăng traffic và tắt feature flag/đường ghi gây lỗi nếu có thể.
3. Xác định phạm vi hóa đơn bị ảnh hưởng bằng release marker, audit log và operation ID.
4. Kiểm tra phiên bản cũ có hiểu dữ liệu đã ghi hay không trước khi rollback code.
5. Nếu tương thích, chuyển traffic về phiên bản cũ nhưng giữ schema cần thiết.
6. Nếu không tương thích, giữ trạng thái an toàn và triển khai hotfix/roll-forward.
7. Đối soát hóa đơn và thực hiện compensation theo quy trình tài chính nếu cần.
8. Lưu decision record, bằng chứng và kết quả phục hồi.

Ví dụ cho thấy metric hạ tầng tốt không thể thay thế kiểm tra tính đúng đắn dữ liệu. Một số gate cần được xem là điều kiện dừng tuyệt đối dù tỷ lệ request lỗi thấp.

## 20. Checklist trước và trong rollout

**Trước rollout**

- [ ] Release gate và owner của từng gate đã được xác định.
- [ ] Baseline, SLO, error budget và cửa sổ quan sát đã được ghi nhận.
- [ ] Ngưỡng warning, pause, recovery và critical stop có giá trị cụ thể.
- [ ] Metric được phân đoạn theo version, region/cohort và endpoint cần thiết.
- [ ] Business invariant và data integrity check đã sẵn sàng.
- [ ] Rollback, roll-forward, feature flag và compensation đã được đánh giá.
- [ ] Capacity của phiên bản cũ đủ để nhận traffic nếu cần quay lại.
- [ ] Dashboard, alert, log, trace và change marker hoạt động.
- [ ] Người có quyền pause, recover và approve đã được xác định.

**Trong từng phase**

- [ ] Đã chờ đủ mẫu và cửa sổ quan sát.
- [ ] Error rate, latency, availability và saturation trong ngưỡng.
- [ ] Business outcome và data invariant đạt.
- [ ] Dependency, queue và background job không có bất thường chưa giải thích.
- [ ] Traffic weight và phạm vi target phản ánh đúng trạng thái thực tế.
- [ ] Decision record ghi rõ continue/pause/recover và bằng chứng.
- [ ] Có deadline review nếu phase bị pause.

**Sau quyết định phục hồi**

- [ ] Rollout đã dừng và phạm vi ảnh hưởng được xác định.
- [ ] Hành động phục hồi phù hợp với schema/data compatibility.
- [ ] Traffic, workload và dependency đã đạt trạng thái mong muốn.
- [ ] Metric và business verification sau phục hồi đạt.
- [ ] Dữ liệu, queue và side effect đã được đối soát.
- [ ] Marker và decision record liên kết với deployment gốc.

## 21. Những sai lầm thường gặp

- **Chỉ dùng CPU/memory để quyết định:** bỏ sót lỗi nghiệp vụ, dữ liệu hoặc dependency.
- **Không có baseline:** dễ quy kết sai dao động vốn có thành tác động của release.
- **Dùng ngưỡng mà không có cửa sổ thời gian:** phản ứng với spike ngắn hoặc chậm phát hiện lỗi kéo dài.
- **Chỉ nhìn metric tổng:** lỗi ở canary, region hoặc endpoint có thể bị che khuất.
- **Tăng traffic khi chưa đủ mẫu:** mở rộng ảnh hưởng trước khi có bằng chứng.
- **Rollback tự động theo mọi alert:** có thể làm tình hình xấu hơn khi dependency chung đang lỗi.
- **Pause không có thời hạn:** rollout mắc kẹt mà không có owner hoặc quyết định tiếp theo.
- **Coi availability là đủ:** dịch vụ vẫn trả 200 nhưng dữ liệu hoặc kết quả nghiệp vụ sai.
- **Rollback code mà không kiểm tra dữ liệu:** phiên bản cũ có thể không đọc được trạng thái mới.
- **Không lưu lý do quyết định:** khó kiểm tra và cải thiện policy sau incident.
- **Để automation tự thực hiện thao tác phá hủy:** vượt quá phạm vi kiểm soát hoặc approval đã định.

Quyết định tiếp tục, tạm dừng hay phục hồi cần được chuẩn bị trước rollout bằng release gate, baseline, ngưỡng và trách nhiệm rõ ràng. Trong từng phase, hãy đánh giá tín hiệu runtime cùng kết quả nghiệp vụ và tính toàn vẹn dữ liệu; chỉ mở rộng khi đủ bằng chứng, pause khi cần xác minh và phục hồi khi chạm điều kiện dừng. Ghi lại decision record cùng change marker giúp nhóm giải thích được hành động đã thực hiện và cải thiện chính sách phát hành ở những lần tiếp theo.
