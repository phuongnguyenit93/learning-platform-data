# Cung cấp dashboard phù hợp với nhu cầu nhóm phát triển

Dashboard là giao diện giúp nhóm phát triển hiểu trạng thái của dịch vụ và quyết định cần làm gì tiếp theo. Một dashboard tốt giúp trả lời những câu hỏi thực tế: phiên bản vừa triển khai có làm tăng lỗi không, API có đáp ứng SLO không, dependency nào đang chậm, tài nguyên có gần chạm giới hạn không và người trực cần xem log hoặc trace ở đâu.

Trong Internal Developer Platform (IDP), dashboard là một phần của trải nghiệm vận hành mà nền tảng cung cấp cho từng dịch vụ. Khi nhóm tạo ứng dụng theo golden path, IDP có thể tạo sẵn dashboard theo loại workload, liên kết dashboard với service catalog, thêm thông tin môi trường và phiên bản triển khai, đồng thời cung cấp cách tùy chỉnh theo nhu cầu của nhóm.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, mục tiêu không phải là tạo thật nhiều biểu đồ. Nền tảng cần giúp mỗi nhóm có đúng thông tin cho công việc phát triển, phát hành và xử lý sự cố. Dashboard phải có người sở hữu, định nghĩa metric rõ ràng, liên kết tới nguồn dữ liệu và được duy trì cùng vòng đời dịch vụ.

## 1. Dashboard phục vụ quyết định nào?

Dashboard nên bắt đầu từ câu hỏi mà người xem cần trả lời, sau đó mới chọn metric, biểu đồ và nguồn dữ liệu. Nếu bắt đầu bằng danh sách metric sẵn có, dashboard thường trở thành một tập hợp biểu đồ khó sử dụng.

Ví dụ, khi developer vừa triển khai phiên bản mới, họ cần biết:

- Phiên bản mới đã được triển khai tới môi trường nào?
- Tỷ lệ request lỗi và latency có thay đổi sau deployment không?
- Có pod hoặc instance nào không khỏe, restart liên tục hoặc thiếu tài nguyên không?
- Database, queue hoặc API phụ thuộc có đang gây chậm không?
- Có trace mẫu và log liên quan để điều tra tiếp không?
- SLO hoặc error budget có bị ảnh hưởng không?

Khi người trực tiếp nhận cảnh báo, câu hỏi khác đi: phạm vi ảnh hưởng là gì, có sự cố đang diễn ra không, thay đổi gần nhất là gì, ai là owner và runbook nào cần làm theo. Một dashboard phục vụ quyết định vận hành cần ưu tiên trạng thái hiện tại, xu hướng, ngưỡng và liên kết điều tra.

Dashboard vì vậy cần có mục đích và đối tượng rõ ràng. Một dashboard tổng quan cho lãnh đạo kỹ thuật không cần cùng mức chi tiết với dashboard debug của developer. Một dashboard cho dịch vụ production không nên mặc định dùng cùng ngưỡng và cách hiển thị với môi trường development.

## 2. Xác định người xem và nhu cầu

Các vai trò khác nhau quan tâm tới những lớp thông tin khác nhau. Có thể dùng một dashboard tổng quan làm điểm vào, sau đó liên kết tới các dashboard chuyên sâu.

| Người xem | Câu hỏi chính | Thông tin cần có |
|---|---|---|
| Developer | Thay đổi của tôi có hoạt động đúng không? | Request rate, error rate, latency, log, trace, build và deployment mới nhất |
| Tech lead | Dịch vụ có đáp ứng yêu cầu chất lượng và SLO không? | Xu hướng golden signals, SLI/SLO, dependency, capacity và release history |
| On-call / SRE | Sự cố ảnh hưởng ở đâu và cần hành động gì? | Health hiện tại, alert, error budget burn, thay đổi gần nhất, dependency và runbook |
| Product owner | Người dùng có gặp vấn đề hoặc trải nghiệm xấu không? | Availability theo hành trình nghiệp vụ, tỷ lệ giao dịch thành công và tác động theo phân khúc |
| Platform team | Năng lực nền tảng có đang phục vụ các nhóm tốt không? | Worker, cluster, registry, provisioning, shared service availability và mức sử dụng |

Không phải mọi vai trò đều cần truy cập mọi dữ liệu. Dashboard cần tuân theo quyền xem của nguồn dữ liệu, đặc biệt với thông tin người dùng, payload, định danh cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm.

### 2.1. Phỏng vấn theo tác vụ

Khi thiết kế dashboard cho một nhóm, hãy hỏi họ thường kiểm tra điều gì trước khi phát hành, khi nhận cảnh báo và khi một người dùng báo lỗi. Hỏi họ cần quyết định gì dựa trên mỗi biểu đồ và hành động tiếp theo là gì.

Nếu một panel không hỗ trợ quyết định, không giúp phát hiện vấn đề hoặc không dẫn tới điều tra hữu ích, cần cân nhắc bỏ hoặc chuyển nó sang dashboard chuyên sâu.

## 3. Cấu trúc dashboard theo nhiều lớp

Một cấu trúc phổ biến gồm dashboard tổng quan dịch vụ, dashboard sức khỏe runtime, dashboard phát hành, dashboard dependency và dashboard tài nguyên/chi phí. Các dashboard có thể được liên kết với nhau qua service ID, environment và time range.

```mermaid
flowchart TD
    A[Service overview] --> B[Runtime health]
    A --> C[Release and deployment]
    A --> D[Dependencies and topology]
    A --> E[Capacity and cost]
    B --> F[Logs and traces]
    C --> F
    D --> F
    A --> G[SLO and error budget]
```

Dashboard tổng quan là điểm bắt đầu. Nó nên cho biết trạng thái quan trọng, các thay đổi gần nhất và đường dẫn tới nơi có chi tiết. Không nên cố nhồi mọi metric, log và trace vào một trang.

### 3.1. Service overview

Trang tổng quan dịch vụ nên hiển thị:

- Tên dịch vụ, service ID, owner và kênh hỗ trợ.
- Môi trường đang xem và trạng thái triển khai.
- Phiên bản hoặc artifact digest đang chạy.
- Request rate, error rate và latency chính.
- SLO và error budget nếu dịch vụ có cam kết.
- Trạng thái dependency quan trọng.
- Cảnh báo đang mở và thay đổi gần nhất.
- Liên kết log, trace, runbook, repository và deployment.

Những thông tin định danh như owner, môi trường và phiên bản cần lấy từ service catalog hoặc deployment platform để tránh người dùng phải nhập thủ công và gây sai lệch.

### 3.2. Runtime health

Dashboard runtime tập trung vào workload và tài nguyên đang chạy: số replica mong muốn/thực tế, pod restart, readiness, CPU, memory, network, storage, queue depth và saturation. Những metric này giúp phân biệt lỗi ứng dụng với lỗi môi trường chạy.

### 3.3. Release và deployment

Dashboard phát hành nên cho biết thời điểm triển khai, phiên bản trước/sau, commit, artifact digest, môi trường, trạng thái rollout và kết quả health check. Cần đánh dấu deployment trên biểu đồ latency/error để người xem so sánh trước và sau thay đổi.

### 3.4. Dependencies và topology

Dashboard dependency hiển thị các dịch vụ mà ứng dụng gọi hoặc sử dụng, độ trễ và lỗi theo từng dependency. Nó nên liên kết với service catalog để người xem biết owner của provider và cách liên hệ khi sự cố nằm ngoài phạm vi nhóm.

### 3.5. Capacity và cost

Dashboard capacity cho biết mức sử dụng CPU, memory, storage, connection pool, worker và queue so với giới hạn. Dashboard cost có thể thể hiện xu hướng chi phí theo service, environment hoặc nhóm sở hữu. Chỉ hiển thị chi phí nếu dữ liệu có nguồn, chu kỳ và cách phân bổ rõ ràng.

## 4. Golden signals cho dịch vụ

Với dịch vụ request-response, bốn golden signals thường là latency, traffic, errors và saturation. Chúng cung cấp một cái nhìn cân bằng về trải nghiệm người dùng và khả năng chịu tải.

| Signal | Câu hỏi | Ví dụ metric |
|---|---|---|
| Latency | Request mất bao lâu? | p50/p95/p99 request duration |
| Traffic | Dịch vụ đang xử lý bao nhiêu công việc? | Requests per second, active requests |
| Errors | Bao nhiêu request thất bại? | 5xx rate, failed transaction rate |
| Saturation | Tài nguyên hoặc hàng đợi đã gần đầy chưa? | CPU/memory pressure, queue depth, connection pool utilization |

### 4.1. Latency

Không nên chỉ hiển thị latency trung bình. Trung bình có thể che khuất một nhóm request rất chậm. Các phân vị p50, p95 và p99 giúp thấy phần lớn người dùng và nhóm request ở đuôi phân phối đang trải nghiệm như thế nào.

Hãy định nghĩa điểm đo: từ lúc server nhận request tới lúc gửi response, hay toàn bộ thời gian từ client? Hai cách đo trả lời câu hỏi khác nhau. Nếu dashboard trộn lẫn chúng, người xem có thể kết luận sai về hiệu năng.

### 4.2. Traffic

Traffic có thể là request/second, giao dịch/second, message/second hoặc job được xử lý. Với worker bất đồng bộ, số message được consume và thời gian chờ trong queue có thể quan trọng hơn HTTP request rate.

Traffic giúp đặt các signal khác vào ngữ cảnh. Error count tăng khi traffic tăng gấp mười lần cần được diễn giải khác với error count tăng trong khi traffic ổn định.

### 4.3. Errors

Định nghĩa lỗi cần nhất quán. Có thể tính lỗi theo HTTP status, exception, transaction thất bại hoặc kết quả nghiệp vụ. Không nên coi mọi mã 4xx là lỗi hệ thống; request bị từ chối do dữ liệu đầu vào không hợp lệ có thể phản ánh hành vi client, còn 5xx thường liên quan server hoặc dependency.

Hiển thị cả số lượng và tỷ lệ khi cần. Tỷ lệ giúp so sánh giữa các mức traffic; số lượng giúp đánh giá khối lượng tác động.

### 4.4. Saturation

Saturation cho biết tài nguyên nào đang gần giới hạn. CPU cao không nhất thiết là xấu nếu throughput tăng tương ứng và latency vẫn ổn định. Ngược lại, queue depth tăng liên tục hoặc connection pool thường xuyên đầy có thể là dấu hiệu hệ thống không theo kịp tải.

Nên hiển thị mức sử dụng cùng giới hạn hoặc capacity đã cấp. Một con số CPU 70% thiếu ngữ cảnh nếu người xem không biết request/limit, số replica và autoscaling policy.

## 5. RED và USE cho các thành phần khác nhau

RED (Rate, Errors, Duration) hữu ích cho dịch vụ xử lý request. USE (Utilization, Saturation, Errors) hữu ích cho tài nguyên và hạ tầng.

| Phương pháp | Thành phần phù hợp | Câu hỏi |
|---|---|---|
| RED | API, service, worker xử lý request | Tốc độ xử lý, tỷ lệ lỗi và thời gian xử lý là bao nhiêu? |
| USE | CPU, memory, disk, network, connection pool | Tài nguyên được sử dụng bao nhiêu, có hàng đợi và lỗi nào không? |

Không cần ép mọi loại workload vào cùng một bộ panel. Một consumer xử lý message nên có throughput, consumer lag, processing duration, retry và dead-letter count. Một database nên có query latency, connection utilization, storage growth, replication lag và backup status.

## 6. Dashboard gắn với SLI, SLO và error budget

Service Level Indicator (SLI) là phép đo phản ánh một thuộc tính dịch vụ mà người dùng quan tâm. Service Level Objective (SLO) là mục tiêu được đặt cho SLI trong một cửa sổ thời gian. Error budget là phần sai lệch được phép trước khi dịch vụ không còn đáp ứng mục tiêu.

Ví dụ, một SLO có thể yêu cầu 99,9% request hợp lệ hoàn tất thành công trong cửa sổ 30 ngày. Dashboard cần thể hiện:

- Giá trị SLI hiện tại và xu hướng.
- Mục tiêu SLO và cửa sổ đánh giá.
- Error budget còn lại.
- Tốc độ tiêu thụ error budget (burn rate).
- Những khoảng thời gian hoặc thay đổi gây tiêu thụ nhanh.

Không nên hiển thị một badge “SLO healthy” mà không cho biết SLI, cửa sổ thời gian và nguồn tính. Người xem cần hiểu vì sao trạng thái được xác định như vậy.

### 6.1. Error budget burn

Burn rate giúp nhận biết dịch vụ đang tiêu thụ error budget nhanh hơn mức bình thường. Có thể hiển thị các cửa sổ ngắn và dài để phân biệt sự cố đột ngột với xu hướng suy giảm kéo dài.

Dashboard nên liên kết burn rate với release và alert. Nếu error budget giảm mạnh ngay sau một deployment, nhóm có thể điều tra thay đổi đó trước.

### 6.2. Không dùng dashboard thay cho định nghĩa SLO

Dashboard trình bày kết quả nhưng không tự xác định ý nghĩa của SLI. Nhóm cần định nghĩa request nào được tính, request nào loại trừ, cách xử lý timeout và nguồn dữ liệu. Nếu các nhóm định nghĩa khác nhau, so sánh SLO sẽ không có ý nghĩa.

## 7. Hiển thị deployment và thay đổi trên dashboard

Thay đổi phần mềm thường là một yếu tố quan trọng khi điều tra sự cố. Dashboard cần có annotation hoặc event marker cho deployment, config change, feature flag, migration và thay đổi hạ tầng.

Một deployment event nên có:

- Service ID và environment.
- Thời điểm bắt đầu/kết thúc rollout.
- Version, commit SHA và artifact digest.
- Pipeline run và người hoặc automation khởi tạo.
- Kết quả rollout và health check.
- Liên kết tới release record và change request nếu có.

Khi xem biểu đồ error rate, người dùng có thể nhận ra lỗi bắt đầu ngay sau khi phiên bản mới được triển khai. Đây là tín hiệu điều tra, không phải bằng chứng duy nhất rằng deployment gây ra lỗi.

### 7.1. So sánh trước và sau

Dashboard có thể hỗ trợ chọn khoảng thời gian trước và sau deployment, so sánh latency, error rate, throughput và saturation. Cần bảo đảm so sánh có cùng traffic mix hoặc ít nhất hiển thị traffic để tránh kết luận sai khi tải thay đổi đáng kể.

### 7.2. Canary và progressive delivery

Với rollout theo từng phần, dashboard nên phân biệt phiên bản canary và stable, tỷ lệ traffic, số replica và signal theo version. Nếu gộp toàn bộ traffic, lỗi ở canary có thể bị che khuất bởi phần lớn traffic vẫn chạy phiên bản cũ.

## 8. Dashboard dependency và service topology

Một dịch vụ thường phụ thuộc vào database, queue, API, cache, identity provider hoặc dịch vụ nền tảng. Khi dependency suy giảm, biểu đồ tổng quan có thể cho thấy latency tăng nhưng chưa chỉ ra nguyên nhân.

Dashboard dependency nên hiển thị:

- Tên provider, service ID và owner.
- Loại quan hệ: HTTP call, database connection, publish/consume hoặc storage access.
- Request rate, error rate và latency theo dependency.
- Timeout, retry và circuit breaker state nếu có.
- Queue lag hoặc backlog với luồng bất đồng bộ.
- Thời điểm thay đổi endpoint hoặc policy.
- Liên kết tới dashboard của provider nếu người xem có quyền.

Topology nên lấy từ service catalog, tracing hoặc hệ thống discovery có thẩm quyền. Cần phân biệt dependency được khai báo với dependency quan sát được. Một kết nối xuất hiện trong trace có thể chỉ là tương tác tạm thời; quan hệ khai báo có thể đã lỗi thời nếu không được cập nhật.

### 8.1. Correlation và drill-down

Khi người xem chọn một điểm lỗi hoặc latency cao, dashboard nên cho phép mở log và trace tương ứng với cùng service, environment và time range. Nếu có trace ID hoặc exemplar, liên kết giúp chuyển từ biểu đồ tổng hợp tới một request cụ thể.

Không đưa toàn bộ payload hoặc dữ liệu nhạy cảm vào panel. Dashboard nên hiển thị metadata an toàn và chuyển người có quyền tới hệ thống log/trace với access control tương ứng.

## 9. Dashboard theo loại workload

Không phải mọi dịch vụ đều xử lý HTTP request. Template dashboard cần phản ánh cách workload hoạt động.

| Loại workload | Panel quan trọng |
|---|---|
| HTTP API | Request rate, p95/p99 latency, 4xx/5xx, saturation, dependency latency |
| Worker / consumer | Queue depth, consumer lag, message throughput, processing duration, retry, dead-letter count |
| Scheduled job | Lần chạy gần nhất, thời gian chạy, success/failure, độ trễ lịch, số lần retry |
| Database-backed service | Query latency, connection pool, slow query, lock/wait, storage growth, replication lag |
| Event producer | Publish rate, publish errors, broker availability, message size, delivery confirmation |
| Frontend application | Page load, web vitals, JavaScript error, client-side request failure, browser/device segment |
| Batch processing | Job throughput, duration, backlog, checkpoint, failed record và resource usage |

Golden path có thể chọn dashboard template dựa trên service type hoặc component kind trong catalog. Nếu một dịch vụ có API và worker, có thể tạo một dashboard tổng quan liên kết tới hai dashboard chuyên biệt.

## 10. Dashboard theo môi trường

Nhóm phát triển thường cần so sánh development, staging và production. Tuy nhiên, dữ liệu và mức độ quan trọng khác nhau giữa các môi trường.

- Development: tập trung vào lỗi test, build, debug, tài nguyên và thay đổi nhanh.
- Staging: tập trung vào kiểm thử tích hợp, hiệu năng, parity với production và readiness trước phát hành.
- Production: tập trung vào SLO, trải nghiệm người dùng, độ tin cậy, dependency, capacity và incident.

Dashboard nên có biến môi trường rõ ràng và hiển thị môi trường đang xem ở vị trí dễ nhận biết. Không nên để một người xem nhầm dữ liệu staging thành production hoặc ngược lại.

Nếu staging có traffic thấp, tỷ lệ lỗi có thể dao động mạnh chỉ vì một vài request. Cần hiển thị số lượng mẫu hoặc traffic cùng tỷ lệ để tránh diễn giải sai. Với production, ngưỡng và alert có thể chặt hơn do ảnh hưởng trực tiếp tới người dùng.

## 11. Kết hợp metric kỹ thuật và chỉ số nghiệp vụ

Metric kỹ thuật cho biết hệ thống đang hoạt động ra sao; chỉ số nghiệp vụ giúp hiểu tác động tới kết quả mà người dùng hoặc tổ chức quan tâm.

Ví dụ với `invoice-api`:

- Metric kỹ thuật: request rate, p95 latency, 5xx rate, database connection pool.
- Chỉ số nghiệp vụ: số hóa đơn được tạo thành công, tỷ lệ giao dịch bị từ chối do lỗi hệ thống, thời gian hoàn tất một quy trình lập hóa đơn.

Kết hợp hai loại dữ liệu giúp nhóm phân biệt lỗi kỹ thuật với hành vi nghiệp vụ hợp lệ. Ví dụ, tỷ lệ giao dịch thất bại tăng có thể do lỗi database, nhưng cũng có thể do đầu vào không hợp lệ tăng. Dashboard cần định nghĩa rõ cách phân loại.

Không đưa dữ liệu cá nhân, nội dung hóa đơn, email, token hoặc thông tin nhạy cảm vào label metric. Chỉ dùng dimension đã được kiểm soát như environment, service, region hoặc loại kết quả tổng hợp. Nếu cần drill-down vào dữ liệu nghiệp vụ chi tiết, phải chuyển sang hệ thống có quyền truy cập và audit phù hợp.

## 12. Thiết kế panel dễ đọc và có ngữ cảnh

Một dashboard tốt cần giúp người xem hiểu nhanh, kể cả khi họ chưa quen với hệ thống.

### 12.1. Thứ tự thông tin

Đặt trạng thái quan trọng và các chỉ số người dùng cần quyết định ở phần đầu. Chi tiết hạ tầng, bảng dữ liệu thô và metric ít thường xuyên sử dụng có thể nằm ở phần dưới hoặc dashboard khác.

### 12.2. Đơn vị và định nghĩa

Mỗi panel cần có tên, mô tả ngắn, đơn vị, phạm vi và ý nghĩa. Ví dụ `p95 request latency` cần ghi rõ đơn vị milliseconds và khoảng thời gian tính. Một panel có tên `Errors` nhưng không nói rõ 4xx, 5xx hay exception sẽ dễ bị hiểu sai.

### 12.3. Time range và refresh

Chọn time range mặc định phù hợp với tác vụ. Dashboard incident có thể mặc định 1-6 giờ; dashboard xu hướng có thể cần 7-30 ngày. Auto-refresh quá nhanh có thể gây tải lên hệ thống metrics và làm biểu đồ nhiễu. Nên chọn chu kỳ refresh theo nhu cầu và độ mới của dữ liệu.

### 12.4. Ngưỡng và màu sắc

Ngưỡng cần dựa trên SLO, capacity hoặc policy. Không đặt màu đỏ chỉ vì CPU vượt một con số tùy ý nếu điều đó không có ý nghĩa vận hành. Màu sắc nên hỗ trợ trạng thái và cần có nhãn hoặc giá trị để không phụ thuộc hoàn toàn vào màu.

### 12.5. Biến và bộ lọc

Các biến hữu ích gồm service, environment, region, version, cluster và dependency. Giá trị mặc định phải an toàn và hiển thị rõ. Tránh tạo quá nhiều biến khiến người dùng không biết nên chọn gì.

### 12.6. Liên kết hành động

Panel có thể liên kết tới log, trace, runbook, deployment record, repository hoặc dashboard provider. Liên kết nên giữ context như service ID, environment, time range và trace ID khi hệ thống đích hỗ trợ.

## 13. Metric naming, label và cardinality

Dashboard phụ thuộc vào chất lượng dữ liệu quan sát. Metric cần có tên và đơn vị nhất quán; label cần ổn định và có cardinality được kiểm soát.

### 13.1. Label hữu ích

Các label thường hữu ích gồm service, environment, region, route template, status class, workload và dependency. Dùng label có thể lọc và tổng hợp mà không tạo quá nhiều chuỗi thời gian.

### 13.2. Tránh cardinality cao

Không dùng user ID, email, request ID, session ID hoặc URL đầy đủ có path parameter làm label metric. Mỗi giá trị mới có thể tạo một time series mới; số lượng tăng quá cao làm tăng chi phí lưu trữ, query latency và tải lên metrics backend.

Request ID và trace ID phù hợp với log hoặc trace, không phù hợp làm label metric tổng hợp. Nếu cần liên kết metric với trace, dùng exemplar hoặc cơ chế tương quan được backend hỗ trợ.

### 13.3. Định nghĩa metric nhất quán

Hai dịch vụ có thể dùng cùng tên metric nhưng khác cách đo. Ví dụ, `request_duration` có thể tính từ lúc nhận request hoặc từ lúc bắt đầu xử lý handler. Nên có convention, instrumentation library hoặc dashboard template dùng chung để giảm sai lệch.

## 14. Dashboard-as-code và template trong IDP

Dashboard nên được quản lý như một phần của sản phẩm nền tảng, có version, owner, review và kiểm thử. Dashboard-as-code lưu cấu hình panel, query, variable, threshold và link trong repository hoặc hệ thống quản lý cấu hình.

### 14.1. Template dashboard

Đội nền tảng có thể cung cấp template theo loại workload: API, worker, scheduled job, database-backed service hoặc frontend. Khi tạo dịch vụ từ golden path, workflow tạo dashboard từ template và điền service ID, environment, datasource và owner.

Template nên cung cấp panel mặc định có ý nghĩa, không bắt mọi nhóm dùng chung một dashboard khổng lồ. Nhóm có thể mở rộng panel riêng mà không làm mất những panel nền tảng cần thiết.

### 14.2. Version và migration

Khi template thay đổi, cần có version và ghi chú migration. Thay đổi có thể bao gồm metric name mới, query tối ưu, panel bổ sung hoặc SLO definition. Không nên âm thầm ghi đè dashboard của mọi nhóm nếu thay đổi làm mất panel tùy chỉnh hoặc đổi ý nghĩa metric.

### 14.3. Review và kiểm thử

Pull request dashboard-as-code có thể kiểm tra schema, datasource, query, biến và liên kết. Có thể dùng test hoặc rule lint để phát hiện query sai, panel thiếu title hoặc tham chiếu datasource không tồn tại. Trước khi phát hành template, hãy thử trên một dịch vụ đại diện.

### 14.4. Owner và hỗ trợ

Mỗi dashboard cần owner: đội nền tảng sở hữu template chung; nhóm phát triển sở hữu dashboard và panel riêng của dịch vụ. Người xem cần biết nơi báo lỗi nếu metric sai hoặc dashboard không cập nhật.

## 15. Quyền truy cập và bảo vệ dữ liệu

Dashboard có thể tổng hợp thông tin về topology, traffic, lỗi, hoạt động người dùng và trạng thái hệ thống. Quyền xem cần tuân theo phân loại dữ liệu.

- Developer chỉ xem dashboard của dịch vụ hoặc môi trường được phép.
- On-call có quyền xem dữ liệu cần thiết để xử lý sự cố theo vai trò.
- Product owner chỉ xem chỉ số nghiệp vụ đã được tổng hợp và được phép.
- Dashboard dùng chung nhiều tenant không được lộ label hoặc dữ liệu của tenant khác.
- Query proxy hoặc datasource cần áp dụng authorization ở phía server.
- Không nhúng token hoặc credential trong dashboard URL hoặc query.
- Log/trace drill-down phải tiếp tục áp dụng quyền của hệ thống nguồn.
- Thay đổi dashboard production hoặc datasource nhạy cảm cần được review theo policy.

Ẩn panel trên giao diện không phải là kiểm soát bảo mật nếu người dùng vẫn có thể gọi trực tiếp datasource. Quyền cần được thực thi ở backend, datasource hoặc query layer.

## 16. Ví dụ: dashboard cho `invoice-api`

Giả sử `team-finance` vận hành `invoice-api` trong staging và production. Dashboard tổng quan có thể chia thành các hàng thông tin.

**Hàng 1 — Service context:** service name, owner, environment, version/digest đang chạy, trạng thái deployment và liên kết runbook.

**Hàng 2 — User-facing health:** request rate, p95/p99 latency, 5xx rate và tỷ lệ tạo hóa đơn thành công. Hiển thị cùng traffic để người xem hiểu quy mô tác động.

**Hàng 3 — SLO:** availability SLI, mục tiêu SLO, error budget còn lại và burn rate trong cửa sổ ngắn/dài.

**Hàng 4 — Dependencies:** database latency/error, connection pool, `customer-api` latency/error và queue lag của `invoice-events`.

**Hàng 5 — Runtime:** replica desired/ready, restart count, CPU/memory usage so với request/limit, autoscaling và saturation.

**Hàng 6 — Recent changes:** deployment marker, version, commit, pipeline run, config change và feature flag.

**Hàng 7 — Investigation links:** log theo service/environment/time range, trace exemplar, deployment detail, repository và runbook.

Một số query PromQL minh họa dưới đây sử dụng tên metric và label giả định. Tổ chức cần ánh xạ theo instrumentation thực tế.

```promql
# Request rate theo status class
sum by (status_class) (
  rate(http_server_requests_total{service="invoice-api", environment="$environment"}[5m])
)

# Tỷ lệ request 5xx
sum(rate(http_server_requests_total{service="invoice-api", environment="$environment", status_class="5xx"}[5m]))
/
sum(rate(http_server_requests_total{service="invoice-api", environment="$environment"}[5m]))

# p95 request duration
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{service="invoice-api", environment="$environment"}[5m])
  )
)
```

Query chỉ hữu ích khi metric có instrumentation đúng, label ổn định và đơn vị được hiểu rõ. Nếu tên metric khác, không nên đổi tên metric trong dashboard để che giấu sự không nhất quán; hãy thống nhất convention hoặc ánh xạ rõ ràng.

## 17. Đo lường chất lượng dashboard

Dashboard cũng là một sản phẩm nội bộ và cần được đánh giá bằng mức độ hỗ trợ công việc, không chỉ số lượt truy cập.

| Chỉ số | Ý nghĩa |
|---|---|
| Dashboard adoption | Tỷ lệ dịch vụ thuộc phạm vi có dashboard được duy trì |
| Time to first useful dashboard | Thời gian từ khi tạo dịch vụ đến khi nhóm có dashboard đủ dùng |
| Dashboard freshness | Tỷ lệ panel có dữ liệu cập nhật trong giới hạn mong đợi |
| Panel query error rate | Tỷ lệ query lỗi hoặc datasource không khả dụng |
| Time to diagnosis | Thời gian từ khi phát hiện vấn đề đến khi xác định được phạm vi/nguyên nhân khả dĩ |
| Drill-down success | Tỷ lệ liên kết log/trace/deployment mở được đúng context |
| SLO visibility coverage | Tỷ lệ dịch vụ quan trọng có SLI/SLO và error budget được hiển thị |
| Template reuse | Mức độ sử dụng và tái sử dụng dashboard template |
| Dashboard maintenance effort | Công sức cập nhật query, datasource và panel |
| Developer feedback | Đánh giá của nhóm về mức dễ hiểu và hữu ích |

Không nên dùng page view làm thước đo duy nhất. Dashboard có thể được mở ít trong ngày bình thường nhưng rất hữu ích khi xảy ra incident. Kết hợp usage telemetry, phản hồi người dùng và kết quả diễn tập sự cố để đánh giá.

## 18. Những sai lầm thường gặp

**Một dashboard cho mọi đối tượng.** Developer, on-call và product owner cần thông tin khác nhau. Hãy tổ chức dashboard theo persona và quyết định.

**Quá nhiều panel.** Người xem không biết đâu là tín hiệu quan trọng. Hãy ưu tiên trạng thái, golden signals và liên kết tới chi tiết.

**Chỉ hiển thị CPU và memory.** Tài nguyên khỏe không đồng nghĩa người dùng có trải nghiệm tốt. Hãy kết hợp latency, traffic, errors và SLO.

**Dùng trung bình để mô tả latency.** Tail latency có thể bị che khuất. Hãy hiển thị percentile phù hợp và định nghĩa điểm đo.

**Không có deployment annotation.** Khó liên hệ thay đổi với sự cố. Hãy liên kết dashboard với release/deployment event.

**Không có ngữ cảnh môi trường và phiên bản.** Người xem có thể diễn giải nhầm dữ liệu. Hãy hiển thị service, environment và version rõ ràng.

**Dùng label cardinality cao.** User ID hoặc request ID làm metrics backend tăng mạnh. Hãy dùng log/trace cho định danh chi tiết.

**Dashboard hiển thị dữ liệu nhưng không dẫn tới hành động.** Người xem biết có lỗi nhưng không biết xem log, trace hoặc runbook ở đâu. Hãy cung cấp drill-down và owner.

**Coi dashboard là alerting.** Dashboard hỗ trợ quan sát khi người dùng mở nó; alert cần được định nghĩa riêng theo triệu chứng và mức độ cần phản ứng.

**Không có owner và version.** Query lỗi hoặc metric đổi tên làm dashboard cũ mất tác dụng. Hãy quản lý dashboard-as-code và vòng đời template.

**Lộ dữ liệu nhạy cảm.** Dashboard có thể làm lộ thông tin tenant hoặc người dùng. Hãy áp dụng quyền ở datasource/query backend và giới hạn label.

## 19. Danh sách kiểm tra thiết kế

- [ ] Mỗi dashboard có persona, mục đích và quyết định cần hỗ trợ.
- [ ] Service overview hiển thị owner, environment, version và trạng thái deployment.
- [ ] Dashboard API có latency, traffic, errors và saturation phù hợp.
- [ ] Dashboard worker/batch có throughput, queue lag, duration và retry.
- [ ] SLI/SLO có định nghĩa, cửa sổ và error budget rõ ràng.
- [ ] Deployment và config change được đánh dấu trên timeline.
- [ ] Dependency có owner, trạng thái và liên kết điều tra.
- [ ] Panel có tên, mô tả, đơn vị và time range phù hợp.
- [ ] Biến service/environment/version có giá trị mặc định an toàn.
- [ ] Metric label có cardinality được kiểm soát.
- [ ] Log và trace drill-down giữ đúng context và access control.
- [ ] Dashboard template được quản lý version và owner.
- [ ] Thay đổi dashboard-as-code được review và kiểm thử.
- [ ] Quyền xem được thực thi ở datasource hoặc query backend.
- [ ] Dashboard không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Có chỉ số freshness, query error, adoption và feedback.

## 20. Bài tập áp dụng

Chọn một dịch vụ trong module, ví dụ `invoice-api`, và xác định dashboard cho developer, tech lead và on-call. Với mỗi vai trò, viết ra ba câu hỏi họ cần trả lời và chọn panel tương ứng. Phân biệt panel tổng quan với dashboard chuyên sâu và giải thích cách người xem chuyển từ metric sang log, trace hoặc runbook.

Sau đó thiết kế một dashboard template cho API và một template cho worker. Xác định golden signals hoặc RED/USE phù hợp, metric naming, label, biến môi trường và deployment annotation. Cuối cùng, chọn ba chỉ số để đánh giá dashboard có giúp nhóm chẩn đoán nhanh và vận hành dịch vụ tốt hơn hay không.

## Kết luận

Dashboard phù hợp bắt đầu từ nhu cầu và quyết định của nhóm phát triển. IDP nên cung cấp dashboard tổng quan gắn với service catalog, template chuyên biệt theo workload, SLI/SLO, thông tin release, dependency và đường dẫn điều tra. Khi metric có định nghĩa rõ, ngữ cảnh môi trường và phiên bản chính xác, quyền xem được bảo vệ và cấu hình được quản lý như mã nguồn, dashboard trở thành một phần hữu ích của golden path và giúp nhóm phát triển tự tin xây dựng, phát hành và vận hành dịch vụ.
