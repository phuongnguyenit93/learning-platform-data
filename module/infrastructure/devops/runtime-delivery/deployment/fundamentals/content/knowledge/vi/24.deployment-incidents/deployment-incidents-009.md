# Ổn định dịch vụ, thu thập bằng chứng và giới hạn thay đổi bổ sung

Khi một lần triển khai gây suy giảm dịch vụ, đội vận hành thường chịu áp lực khôi phục nhanh. Tuy nhiên, nếu nhiều người đồng thời thay đổi cấu hình, restart workload, xóa Pod, chạy migration hoặc triển khai thêm bản sửa mà không phối hợp, phạm vi sự cố có thể mở rộng và bằng chứng quan trọng có thể biến mất. Phản ứng sự cố cần ưu tiên bảo vệ người dùng, giới hạn tác động, giữ trạng thái hệ thống đủ ổn định để điều tra và ghi lại mọi quyết định.

Ổn định dịch vụ không có nghĩa là lập tức tìm ra nguyên nhân gốc. Trong giai đoạn đầu, mục tiêu là ngăn tình hình xấu thêm, đưa dịch vụ về trạng thái có thể phục vụ chấp nhận được và tạo điều kiện để nhóm điều tra dựa trên dữ liệu đáng tin cậy. Thu thập bằng chứng cũng không có nghĩa trì hoãn mọi hành động phục hồi; cần chọn thứ tự phù hợp để vừa giảm tác động vừa bảo toàn thông tin dễ mất.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này mô tả cách điều phối incident sau triển khai: thiết lập người chỉ huy, giới hạn thay đổi bổ sung, thu thập dữ liệu có giá trị, duy trì timeline và chỉ kết thúc sự cố khi dịch vụ cùng các tác động liên quan đã được xác minh.

## 1. Mục tiêu trong giai đoạn ứng phó ban đầu

Khi nhận tín hiệu sự cố liên quan đến deployment, nhóm cần đạt các mục tiêu theo thứ tự ưu tiên:

1. Bảo vệ người dùng, dữ liệu và các hệ thống phụ thuộc.
2. Xác nhận phạm vi ảnh hưởng và mức độ nghiêm trọng.
3. Dừng hoặc giới hạn những thay đổi có thể làm sự cố nặng hơn.
4. Ổn định dịch vụ bằng hành động ít rủi ro và có thể kiểm chứng.
5. Thu thập bằng chứng quan trọng trước khi chúng bị ghi đè hoặc biến mất.
6. Duy trì một nguồn thông tin thống nhất cho người tham gia và bên liên quan.
7. Xác minh phục hồi và theo dõi đủ lâu trước khi đóng incident.

Không phải mọi sự cố đều cần cùng một thứ tự thao tác. Nếu đang có mất dữ liệu, giao dịch sai hoặc rủi ro bảo mật đang tiếp diễn, containment có thể cần thực hiện ngay. Nếu Pod đang crash và log chỉ tồn tại trong container, cần lưu log trước khi workload bị thay thế nếu việc đó không làm chậm hành động bảo vệ người dùng.

## 2. Kích hoạt incident và xác định mức độ

Một incident nên được mở khi có bằng chứng dịch vụ suy giảm đáng kể, rủi ro dữ liệu/bảo mật hoặc một thay đổi làm gián đoạn luồng nghiệp vụ. Không cần đợi xác định root cause mới khai báo sự cố.

Thông tin ban đầu nên có:

- Dịch vụ, môi trường, region và endpoint bị ảnh hưởng.
- Thời điểm phát hiện và thời điểm bắt đầu ước lượng.
- Triệu chứng quan sát được: 5xx, timeout, latency, lỗi nghiệp vụ hoặc dữ liệu sai.
- Số người dùng, tenant hoặc giao dịch có thể bị ảnh hưởng.
- Release ID, artifact digest, config revision và thay đổi gần nhất.
- Các hành động đã thực hiện và người thực hiện.
- Người chỉ huy incident và kênh cập nhật trạng thái.

Mức độ nghiêm trọng cần dựa trên tác động thực tế, phạm vi, thời gian kéo dài và khả năng lan rộng. Ví dụ, lỗi ở một endpoint nội bộ có workaround khác với lỗi thanh toán trên toàn production hoặc dấu hiệu rò rỉ dữ liệu.

### Không nhầm cảnh báo với kết luận

Một alert cho biết điều kiện đo đã vượt ngưỡng; nó chưa chứng minh nguyên nhân. Ví dụ, latency tăng có thể do ứng dụng mới, database, DNS, network, queue hoặc traffic bất thường. Ghi nhận alert như một sự kiện với nguồn và thời điểm, sau đó xác minh bằng các tín hiệu độc lập.

## 3. Thiết lập chỉ huy và phân vai

Khi có nhiều người cùng xử lý, cần một người điều phối quyết định thứ tự công việc và duy trì bức tranh chung. Các vai trò có thể kiêm nhiệm trong incident nhỏ, nhưng trách nhiệm phải rõ.

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối, xác định ưu tiên, phân công và quyết định chuyển giai đoạn |
| Operations lead | Thực hiện containment, rollback/roll-forward hoặc thao tác hạ tầng đã thống nhất |
| Investigation lead | Thu thập bằng chứng, xây dựng giả thuyết và kiểm tra nguyên nhân |
| Communications lead | Cập nhật trạng thái cho người dùng, quản lý và nhóm phụ thuộc |
| Scribe | Ghi timeline, quyết định, command, actor và kết quả |
| Service/domain owner | Xác nhận hành vi nghiệp vụ, dữ liệu và điều kiện phục hồi |

Người chỉ huy không nhất thiết là người có kiến thức sâu nhất về mọi thành phần. Vai trò chính là giữ cho hành động có thứ tự, tránh hai nhóm thực hiện các thay đổi xung đột và bảo đảm các quyết định quan trọng được ghi lại.

### Một người điều phối, nhiều luồng công việc

Có thể chia việc thành các luồng song song:

- Ổn định traffic và workload.
- Điều tra application/configuration.
- Kiểm tra database, queue và dependency.
- Thu thập bằng chứng cùng timeline.
- Cập nhật stakeholder.

Mỗi luồng cần owner và báo cáo lại phát hiện trước khi thực hiện thay đổi ảnh hưởng diện rộng.

## 4. Giới hạn thay đổi bổ sung trong incident

Khi sự cố đang diễn ra, thay đổi không liên quan có thể làm khó xác định nguyên nhân và tăng phạm vi tác động. Incident commander nên thiết lập **change freeze** hoặc phạm vi hạn chế thay đổi.

Change freeze có thể bao gồm:

- Tạm dừng release và rollout không liên quan.
- Tạm dừng thay đổi cấu hình, secret, routing và autoscaling ngoài kế hoạch incident.
- Không chạy migration hoặc backfill không cần thiết.
- Không thay đổi policy, firewall hoặc quyền truy cập nếu chưa có owner và lý do.
- Không restart hàng loạt workload chỉ để thử vận may.
- Không xóa Pod, volume, log hoặc resource có thể chứa bằng chứng trước khi đánh giá.

Change freeze không cấm mọi hành động. Thay đổi phục hồi được chỉ định rõ vẫn có thể thực hiện, nhưng cần ghi người phê duyệt, mục tiêu, phạm vi, điều kiện dừng và cách xác minh.

### Quy trình ngoại lệ khẩn cấp

Nếu cần thực hiện thay đổi trong thời gian freeze:

1. Nêu vấn đề cụ thể cần giải quyết.
2. Xác định tài nguyên và người dùng có thể bị ảnh hưởng.
3. Nêu bằng chứng hỗ trợ hành động.
4. Chọn phạm vi nhỏ nhất có thể.
5. Ghi trạng thái trước thay đổi.
6. Chỉ định người thực hiện và người quan sát độc lập nếu phù hợp.
7. Đặt điều kiện dừng và cách khôi phục.
8. Ghi kết quả ngay sau khi thao tác.

Không dùng change freeze để trì hoãn containment cần thiết, nhưng cũng không để incident trở thành lý do cho các thay đổi không có kiểm soát.

## 5. Ổn định dịch vụ trước khi điều tra sâu

Containment là các hành động nhằm giới hạn tác động hoặc ngăn sự cố tiếp tục lan rộng. Tùy loại lỗi, có thể:

- Dừng rollout hoặc giữ traffic ở tỷ lệ hiện tại.
- Đưa traffic về phiên bản ổn định.
- Tắt feature flag gây lỗi.
- Giảm hoặc chặn một luồng request đang gây quá tải.
- Cô lập một region, tenant hoặc integration bị ảnh hưởng.
- Tăng capacity tạm thời nếu thiếu tài nguyên là nguyên nhân đã có bằng chứng.
- Tắt một chức năng không thiết yếu để giữ luồng cốt lõi.
- Ngăn job hoặc consumer tiếp tục tạo dữ liệu sai.

Chọn hành động dựa trên tác động và khả năng đảo ngược. Không tăng replica một cách máy móc nếu bottleneck nằm ở database hoặc dependency; việc đó có thể làm tải tăng thêm. Không tắt retry nếu retry đang là cơ chế cần thiết để phục hồi một lỗi transient mà chưa hiểu tác động của thay đổi.

### Giảm phạm vi thay vì thay đổi toàn hệ thống

Nếu chỉ một cohort, region hoặc endpoint bị ảnh hưởng, cân nhắc giới hạn đúng phạm vi đó. Ví dụ:

- Dừng canary ở 5% và giữ 95% traffic trên phiên bản ổn định.
- Tắt tính năng mới cho một tenant bị lỗi.
- Cô lập một consumer group đang phát message sai.
- Chặn một integration đang tạo request bất thường.

Giới hạn blast radius giúp duy trì phần dịch vụ còn hoạt động và cung cấp nhóm đối chứng để so sánh.

## 6. Thứ tự hành động: bảo vệ trước, bảo toàn bằng chứng phù hợp

Không có một trình tự cứng áp dụng cho mọi incident. Có thể dùng quy tắc:

1. Nếu có nguy cơ đang gây hại cho người dùng, dữ liệu hoặc bảo mật, containment ưu tiên trước.
2. Nếu bằng chứng dễ mất và có thể thu thập nhanh, lưu trước khi restart, scale down, reschedule hoặc xóa resource.
3. Trước mỗi thao tác có side effect, ghi trạng thái hiện tại và xác định cách xác minh.
4. Không trì hoãn hành động bảo vệ chỉ để thu thập mọi loại log.
5. Sau containment, tiếp tục thu thập bằng chứng trước/sau thay đổi để đánh giá hiệu quả.

Ví dụ, khi Pod đang crash liên tục:

- Ghi Pod name, UID, node, restart count và thời điểm.
- Thu thập current/previous container logs nếu còn.
- Lưu events và trạng thái Deployment/ReplicaSet.
- Sau đó mới cân nhắc restart, rollout undo hoặc thay đổi cấu hình.

Nếu đang có credential bị lộ, thu hồi credential có thể quan trọng hơn giữ nguyên process để điều tra. Cần ghi lại thời điểm thu hồi và lưu các audit log liên quan.

## 7. Thu thập bằng chứng theo mức độ dễ mất

Bằng chứng cần được ưu tiên theo tính dễ mất và giá trị điều tra:

| Loại bằng chứng | Vì sao dễ mất | Cách bảo toàn |
| --- | --- | --- |
| Container stdout/stderr | Pod bị xóa hoặc log rotation | Export current/previous logs, kèm Pod UID |
| Kubernetes events | Có retention ngắn và bị thay thế | Lưu event list cùng timestamp và object reference |
| Process state | Restart làm mất trạng thái bộ nhớ | Thu thập thread/process info khi cần và được phép |
| Network connection state | Kết nối thay đổi nhanh | Lưu connection/flow telemetry có timestamp |
| Temporary files | Container hoặc node bị thay thế | Snapshot hoặc copy có kiểm soát nếu cần |
| Metrics | Aggregation và retention có giới hạn | Lưu truy vấn, time range và export dữ liệu |
| Trace spans | Sampling hoặc retention | Lưu trace ID và export trace liên quan |
| Deployment metadata | Revision/config có thể bị ghi đè | Lưu manifest, digest, rollout history và config revision |
| Audit log | Có thể nằm ở hệ thống khác | Ghi rõ nguồn, query và khoảng thời gian |

Không phải incident nào cũng cần thu thập mọi loại. Chọn bằng chứng gắn với giả thuyết và quyết định tiếp theo; tránh tạo ra một kho dữ liệu khổng lồ khó sử dụng.

## 8. Thu thập log và trạng thái Kubernetes

Trong Kubernetes, một số lệnh đọc thường dùng để ghi nhận trạng thái hiện tại:

~~~bash
kubectl get pods -n orders -o wide
kubectl describe pod orders-api-7d9f6c8b7d-x2abc -n orders
kubectl logs orders-api-7d9f6c8b7d-x2abc -n orders --timestamps
kubectl logs orders-api-7d9f6c8b7d-x2abc -n orders --previous --timestamps
kubectl get events -n orders --sort-by=.metadata.creationTimestamp
kubectl rollout history deployment/orders-api -n orders
kubectl get deployment orders-api -n orders -o yaml
~~~

Các lệnh là ví dụ read-only; cần thay namespace và resource bằng đối tượng thực tế. Tham số previous hữu ích khi container đã restart và runtime còn giữ log của lần chạy trước. Không phải cluster nào cũng giữ đủ log hoặc events; nên export sang hệ thống lưu trữ tập trung.

Khi lưu output, giữ kèm:

- Thời điểm thu thập và timezone.
- Cluster, namespace, resource name và UID.
- Người hoặc service identity thực hiện.
- Command hoặc query đã dùng.
- Phạm vi thời gian và bộ lọc.
- Nguồn lưu trữ và checksum nếu cần bảo đảm toàn vẹn.

Không đính kèm secret, token hoặc payload chứa dữ liệu cá nhân vào incident channel. Redact dữ liệu nhạy cảm trước khi chia sẻ rộng.

## 9. Bảo toàn metadata của lần triển khai

Để liên kết triệu chứng với thay đổi, lưu các metadata sau:

- Release ID và deployment run ID.
- Source commit và build run ID.
- Artifact image digest hoặc package checksum.
- Config revision và secret version reference.
- Deployment/ReplicaSet revision.
- Thời điểm bắt đầu và kết thúc rollout.
- Tỷ lệ traffic theo phiên bản.
- Feature flag state và targeting revision.
- Người hoặc pipeline thực hiện thay đổi.
- Approval/change record.

Tag image có thể bị di chuyển; do đó cần lưu digest thực tế. Config có thể thay đổi độc lập với image; cần ghi config revision để không quy mọi lỗi cho code.

Nếu hệ thống dùng GitOps, lưu commit/revision desired state và trạng thái sync của controller. Commit đã merge không chứng minh cluster đã hội tụ; cần lưu live state hoặc sync evidence tương ứng.

## 10. Ghi timeline và correlation

Timeline là chuỗi sự kiện có thời điểm, giúp dựng lại điều gì xảy ra trước và sau thay đổi.

Một timeline nên ghi:

| Thời điểm | Sự kiện | Nguồn | Người/ hệ thống | Tác động hoặc quyết định |
| --- | --- | --- | --- | --- |
| 09:02:10Z | Bắt đầu rollout release R | Deployment system | release pipeline | 10% traffic |
| 09:04:35Z | Error rate vượt ngưỡng | Metrics | alerting | Mở incident |
| 09:06:00Z | Dừng mở rộng canary | Rollout controller | operations lead | Giữ traffic |
| 09:08:20Z | Lưu logs và events | Log/Kubernetes | investigation lead | Evidence set E1 |
| 09:12:40Z | Revert config revision C2 | GitOps | approved operator | Bắt đầu phục hồi |
| 09:16:15Z | Error rate trở về ngưỡng | Metrics | monitoring | Xác minh bước đầu |

Ví dụ thời gian chỉ minh họa. Dùng UTC hoặc ghi rõ timezone để tránh nhầm lẫn giữa hệ thống ở nhiều region. Đồng bộ clock (NTP hoặc cơ chế tương đương) giúp so sánh log từ nhiều thành phần.

### Correlation ID và trace ID

Ghi trace ID, request ID, transaction ID hoặc correlation ID để liên kết:

- Request từ gateway đến service.
- Service đến database hoặc dependency.
- Event được publish và consumer xử lý.
- Synthetic test và release metadata.
- Thao tác operator với thay đổi live state.

Không dùng một ID thay cho mọi loại định danh nếu semantics khác nhau. Ví dụ, trace ID liên kết một request trace; saga ID liên kết một quy trình nghiệp vụ dài hơn.

## 11. Phân biệt triệu chứng, giả thuyết và nguyên nhân đã xác minh

Trong incident, ngôn ngữ chính xác giúp tránh hành động dựa trên kết luận chưa có bằng chứng.

- **Triệu chứng:** điều quan sát được, ví dụ tỷ lệ 502 tăng sau rollout.
- **Tương quan:** hai sự kiện xảy ra gần nhau, ví dụ config revision thay đổi trước khi latency tăng.
- **Giả thuyết:** giải thích có thể đúng, ví dụ readiness probe dùng sai path khiến Pod không nhận traffic.
- **Bằng chứng hỗ trợ:** log, event, trace hoặc thử nghiệm tái hiện phù hợp với giả thuyết.
- **Nguyên nhân đã xác minh:** được chứng minh bằng dữ liệu và kiểm tra đủ mạnh, có thể giải thích hiện tượng.

Không kết luận “deployment gây ra lỗi” chỉ vì lỗi xuất hiện sau deployment. Cần so sánh release ID, cohort, dependency và các thay đổi đồng thời. Tuy nhiên, nếu rollback có thể giảm tác động nhanh và rủi ro thấp, không cần đợi root cause hoàn chỉnh mới thực hiện phục hồi đã được phê duyệt.

### Dùng giả thuyết có thể kiểm tra

Mỗi giả thuyết nên có:

- Quan sát nào khiến nhóm đặt giả thuyết?
- Dữ liệu nào sẽ ủng hộ hoặc bác bỏ?
- Phép kiểm tra có side effect không?
- Ai thực hiện và kết quả mong đợi là gì?
- Nếu giả thuyết sai, bước tiếp theo là gì?

Ưu tiên kiểm tra read-only trước. Nếu cần thay đổi để kiểm chứng, dùng môi trường hoặc phạm vi nhỏ, ghi trạng thái trước/sau và xin phê duyệt theo incident process.

## 12. Tránh làm mất bằng chứng khi ổn định workload

Một số thao tác phục hồi có thể làm mất thông tin:

- Xóa Pod làm mất container filesystem và trạng thái process.
- Restart có thể xóa memory dump hoặc connection state.
- Scale down có thể kết thúc Pod chứa dữ liệu tạm.
- Rollout mới có thể thay thế ReplicaSet và metadata trước đó.
- Xóa resource có thể làm mất event liên quan.
- Chạy migration có thể thay đổi dữ liệu và schema.

Trước thao tác, cân nhắc lưu logs, events, manifests, resource UID, metrics, traces và snapshot cần thiết. Nếu phải hành động ngay để bảo vệ dữ liệu hoặc người dùng, thực hiện containment trước và ghi rõ bằng chứng nào không thể thu thập cùng lý do.

Không tạo memory dump hoặc copy dữ liệu nhạy cảm nếu chưa có quyền và quy trình phù hợp. Evidence collection cũng phải tuân thủ chính sách bảo mật, quyền riêng tư và retention.

## 13. Giới hạn thay đổi ở database, queue và dependency

Trong incident sau deployment, không chỉ workload ứng dụng có thể cần đóng băng. Cần đánh giá các thành phần có thể khuếch đại tác động:

- **Database:** tạm dừng migration/backfill không cần thiết; tránh chạy truy vấn nặng; bảo toàn transaction/audit log theo chính sách.
- **Queue:** không purge queue để làm backlog biến mất; xác định consumer, retry và DLQ trước khi thay đổi.
- **Cache:** tránh flush toàn bộ cache nếu chưa đánh giá tải dồn về database.
- **Dependency:** không nâng version hoặc thay endpoint đồng thời với việc khắc phục lỗi chính.
- **Secrets/certificates:** không rotate đồng loạt trừ khi có rủi ro bảo mật hoặc kế hoạch đã xác định.
- **Autoscaling:** tránh thay threshold khi chưa hiểu nguyên nhân tải và giới hạn downstream.

Nếu một thành phần cần thay đổi để containment, ghi phạm vi và cách khôi phục. Ví dụ, pause một consumer group có thể ngăn message sai tiếp tục được xử lý, nhưng cũng làm backlog tăng; cần theo dõi dung lượng và kế hoạch resume.

## 14. Giao tiếp trong incident

Thông tin sự cố cần ngắn gọn, có thời điểm cập nhật và phân biệt điều đã biết với điều đang điều tra.

Một bản cập nhật nội bộ nên nêu:

- Dịch vụ và phạm vi ảnh hưởng.
- Triệu chứng cùng thời điểm bắt đầu.
- Tác động đến người dùng hoặc nghiệp vụ.
- Hành động containment đã thực hiện.
- Trạng thái hiện tại và metric phục hồi.
- Điều chưa biết và giả thuyết đang kiểm tra.
- Người phụ trách và thời điểm cập nhật tiếp theo.

Không đưa thông tin nhạy cảm, secret, dữ liệu cá nhân hoặc suy đoán chưa xác minh vào thông báo rộng. Nếu cần thông báo khách hàng, dùng nội dung đã được người phụ trách giao tiếp phê duyệt và tránh hứa thời gian khôi phục chưa có cơ sở.

### Một nguồn thông tin thống nhất

Incident channel hoặc incident record cần là nơi tập hợp:

- Timeline.
- Quyết định và approval.
- Evidence reference.
- Owner của từng luồng công việc.
- Trạng thái dịch vụ và cập nhật stakeholder.
- Hành động tiếp theo.

Tránh để quyết định quan trọng chỉ nằm trong tin nhắn riêng hoặc lời nói không được ghi lại.

## 15. Xác minh dịch vụ đã ổn định

Một metric trở lại bình thường trong vài phút chưa đủ để kết luận incident đã kết thúc. Cần xác minh nhiều lớp:

1. Workload đang chạy đúng artifact digest và config revision dự kiến.
2. Rollout đã hoàn tất hoặc trạng thái phiên bản đã được kiểm soát.
3. Readiness và health check đạt.
4. Request qua domain/gateway thực hoạt động.
5. Error rate, latency và saturation trở về ngưỡng chấp nhận.
6. User journey hoặc synthetic test an toàn đạt.
7. Queue backlog, retry và DLQ không tiếp tục tăng bất thường.
8. Database và dữ liệu nghiệp vụ nhất quán.
9. Dependency không còn bị quá tải do traffic dồn.
10. Không còn tác động phụ đang chờ xử lý.

Nếu incident liên quan đến dữ liệu, payment hoặc side effect ngoài ứng dụng, cần xác minh ở hệ thống sở hữu trạng thái, không chỉ dựa trên response của ứng dụng. Một order có thể hiển thị Cancelled trong UI nhưng payment provider vẫn giữ authorization.

### Thời gian quan sát sau phục hồi

Chọn cửa sổ theo loại dịch vụ và chu kỳ tải. Có thể cần bao phủ peak traffic, batch hoặc job định kỳ. Ghi rõ thời điểm bắt đầu hậu kiểm và điều kiện để đóng incident.

## 16. Điều kiện kết thúc incident và chuyển sang follow-up

Chỉ đóng incident khi:

- Tác động đến người dùng đã được dừng hoặc giảm về mức chấp nhận.
- Các SLI/guardrail quan trọng ổn định trong cửa sổ đã định.
- Workload, routing và dependency đã được xác minh.
- Dữ liệu và side effect quan trọng đã được đối chiếu hoặc có owner xử lý tiếp.
- Không còn hành động containment khẩn cấp chưa có người phụ trách.
- Stakeholder đã nhận cập nhật phù hợp.
- Timeline, quyết định và evidence đã được lưu.
- Các việc còn lại được chuyển thành follow-up có owner và hạn xử lý.

Đóng incident không có nghĩa mọi điều tra hoặc remediation đã hoàn tất. Root cause analysis, bug fix, test bổ sung, cải thiện alert và cập nhật runbook có thể tiếp tục sau đó. Cần phân biệt incident đã ổn định với post-incident work còn mở.

## 17. Ví dụ: API lỗi sau khi thay cấu hình production

Sau khi cập nhật cấu hình orders API, tỷ lệ 5xx tăng và một số request bị timeout.

Nhóm ứng phó:

1. Incident commander mở incident, chỉ định operations lead, investigation lead và scribe.
2. Tạm dừng các rollout và config change không liên quan.
3. Giữ canary ở tỷ lệ hiện tại, không mở rộng traffic.
4. Lưu release ID, config revision, Pod UID, restart count, events, current/previous logs và metrics theo thời gian.
5. Kiểm tra trace để xác định request lỗi tập trung ở endpoint nào và dependency nào.
6. Đối chiếu config revision với thời điểm lỗi; xác định một endpoint dependency bị đổi sai.
7. Phê duyệt revert riêng config revision, giữ nguyên các thành phần không liên quan.
8. Theo dõi rollout và kiểm tra request qua domain thực.
9. Xác minh 5xx, latency, queue và nghiệp vụ đơn hàng trở về ngưỡng.
10. Ghi timeline, bằng chứng, quyết định và follow-up để thêm validation cho cấu hình.

Nhóm không restart toàn bộ cluster hoặc chạy migration trong lúc điều tra vì chưa có bằng chứng các hành động đó cần thiết. Nếu log của Pod sắp bị mất, nhóm lưu trước những dữ liệu dễ mất trong khi vẫn giữ traffic ở mức an toàn.

## 18. Mẫu incident record

~~~yaml
incident:
  id: INC-2026-041
  service: orders-api
  environment: production
  severity: high
  detectedAt: "2026-12-02T09:04:35Z"
  commander: incident-commander
  impact:
    symptoms:
      - elevated-5xx
      - request-timeout
    affectedScope:
      - ap-southeast-1
      - checkout-read
  changeContext:
    releaseId: orders-api-prod-021
    artifactDigest: sha256:4d3f...full-digest
    configRevision: 8f31a2c
  controls:
    changeFreeze: true
    rolloutPaused: true
  evidence:
    - ref: evidence/pod-events.json
      collectedAt: "2026-12-02T09:08:20Z"
    - ref: evidence/previous-container.log
      collectedAt: "2026-12-02T09:08:32Z"
  actions:
    - id: revert-config
      owner: operations-lead
      approval: CHG-9032
      status: completed
  nextUpdateAt: "2026-12-02T09:20:00Z"
~~~

Đây là cấu trúc minh họa. Evidence reference cần trỏ đến nơi lưu có quyền truy cập và retention phù hợp. Không ghi secret, token hoặc payload người dùng vào incident record.

## 19. Những sai lầm thường gặp

**Đợi root cause rồi mới containment:** tác động có thể tiếp tục lan rộng. Giới hạn blast radius bằng hành động ít rủi ro dựa trên tín hiệu hiện có.

**Nhiều người thay đổi production cùng lúc:** trạng thái khó theo dõi và các thay đổi có thể xung đột. Thiết lập incident commander và change freeze có ngoại lệ được kiểm soát.

**Restart hoặc xóa Pod trước khi lưu log:** bằng chứng có thể biến mất. Thu thập dữ liệu dễ mất khi có thể làm nhanh và an toàn.

**Coi alert là root cause:** alert chỉ là tín hiệu. Phân biệt triệu chứng, tương quan, giả thuyết và nguyên nhân đã xác minh.

**Chỉ nhìn log ứng dụng:** có thể bỏ qua routing, DNS, dependency, queue, database hoặc thay đổi cấu hình.

**Rollback toàn bộ hệ thống khi chỉ một thành phần lỗi:** phạm vi thay đổi lớn có thể tạo thêm lỗi. Chọn phạm vi containment nhỏ nhất có hiệu quả.

**Tăng replica mà không kiểm tra downstream:** có thể làm database hoặc dependency quá tải hơn.

**Purge queue hoặc flush cache để làm dashboard đẹp:** có thể làm mất dữ liệu hoặc dồn tải sang hệ thống khác. Xác định nguyên nhân và tác động trước.

**Đóng incident ngay khi một metric hồi phục:** lỗi có thể tái xuất hiện ở peak traffic hoặc batch. Xác minh nhiều lớp và theo dõi đủ cửa sổ.

**Không ghi quyết định và actor:** khó audit và dựng timeline. Ghi thời điểm, người thực hiện, lý do, phạm vi và kết quả.

## 20. Checklist ổn định dịch vụ và bảo toàn bằng chứng

- [ ] Incident có ID, mức độ, service, môi trường và phạm vi ảnh hưởng.
- [ ] Có incident commander và owner cho từng luồng công việc.
- [ ] Triệu chứng được ghi với nguồn và thời điểm.
- [ ] Release ID, digest, config revision và thay đổi gần nhất được lưu.
- [ ] Change freeze hoặc phạm vi hạn chế thay đổi đã được công bố.
- [ ] Ngoại lệ khẩn cấp có lý do, owner, phạm vi và điều kiện dừng.
- [ ] Rollout/traffic được giữ hoặc giới hạn để ngăn tác động lan rộng.
- [ ] Evidence dễ mất như logs, events, Pod UID và trace đã được lưu khi phù hợp.
- [ ] Command/query, actor, timestamp và timezone được ghi lại.
- [ ] Secret và dữ liệu cá nhân được bảo vệ/redact.
- [ ] Database, queue, cache và dependency được kiểm tra trước khi thay đổi.
- [ ] Timeline và correlation ID liên kết được các hệ thống.
- [ ] Giả thuyết được phân biệt với nguyên nhân đã xác minh.
- [ ] Hành động phục hồi có approval, trạng thái trước/sau và bằng chứng kết quả.
- [ ] Workload, routing, SLI và luồng nghiệp vụ được xác minh sau phục hồi.
- [ ] Side effect ngoài ứng dụng được đối chiếu với hệ thống sở hữu trạng thái.
- [ ] Incident chỉ đóng khi có cửa sổ ổn định và follow-up có owner.

## Kết luận

Ứng phó sự cố sau triển khai cần phối hợp giữa ổn định dịch vụ, giới hạn thay đổi và bảo toàn bằng chứng. Một incident commander cùng change freeze có ngoại lệ rõ ràng giúp tránh các thao tác xung đột; containment theo phạm vi nhỏ giúp bảo vệ phần dịch vụ còn hoạt động; timeline, release metadata, logs, events và trace giúp nhóm điều tra dựa trên dữ liệu. Chỉ đóng incident sau khi workload, traffic, SLI, dữ liệu và side effect quan trọng đã được xác minh ổn định, đồng thời chuyển các việc còn lại thành follow-up có owner.
