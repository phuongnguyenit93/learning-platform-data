# Đánh giá thành phần dùng chung có thể gây ảnh hưởng nhiều dịch vụ

Một dịch vụ có thể được kiểm thử độc lập và vẫn gặp sự cố diện rộng khi đưa vào production vì nó phụ thuộc vào một thành phần dùng chung. Một identity provider ngừng hoạt động có thể khiến nhiều ứng dụng không đăng nhập được. Một cụm database quá tải có thể làm nhiều API cùng timeout. Một thay đổi DNS, thư viện nền tảng hoặc hệ thống secrets có thể ảnh hưởng tới hàng chục nhóm dù mã nguồn của các dịch vụ đó không thay đổi.

Khi đánh giá Operational Readiness, cần nhìn vượt ra ngoài ranh giới của một ứng dụng để hiểu những thành phần mà ứng dụng chia sẻ với các dịch vụ khác. **Thành phần dùng chung** là hạ tầng, nền tảng, dữ liệu, dịch vụ kỹ thuật hoặc năng lực vận hành được nhiều workload cùng sử dụng. Thành phần đó có thể tạo hiệu quả về chi phí và quản trị, nhưng cũng có thể trở thành điểm lỗi chung, điểm nghẽn năng lực hoặc đường lan truyền sự cố.

Mục tiêu của bài học là giúp nhóm nhận diện dependency trực tiếp và gián tiếp, đánh giá phạm vi ảnh hưởng khi thành phần dùng chung gặp lỗi, xác định biện pháp giới hạn tác động và chuẩn bị bằng chứng để đưa vào Operational Readiness Review (ORR).

## 1. Thành phần dùng chung và rủi ro liên dịch vụ

Một thành phần được xem là dùng chung khi nhiều dịch vụ phụ thuộc vào cùng một tài nguyên, control plane, endpoint, cụm triển khai, cấu hình, tài khoản, pipeline hoặc nhóm vận hành. Thành phần đó có thể nằm trong cùng tổ chức hoặc do nhà cung cấp bên ngoài quản lý.

Các nhóm thường gặp:

| Nhóm thành phần | Ví dụ | Rủi ro có thể lan sang nhiều dịch vụ |
|---|---|---|
| Danh tính và truy cập | Identity provider, SSO, LDAP, IAM, token service | Người dùng hoặc workload không xác thực được; token không thể làm mới |
| Dữ liệu | Database cluster, cache, object storage, data warehouse | Nhiều ứng dụng lỗi đọc/ghi, chậm hoặc mất khả năng truy cập dữ liệu |
| Giao tiếp | Message broker, event bus, API gateway, service mesh | Message tồn đọng, request bị chặn hoặc lỗi định tuyến |
| Mạng và tên miền | DNS, load balancer, firewall, NAT, private network | Nhiều dịch vụ không phân giải được tên hoặc không kết nối được dependency |
| Nền tảng chạy ứng dụng | Kubernetes cluster, node pool, runtime, container registry | Nhiều workload không thể schedule, khởi động hoặc lấy image |
| Cấu hình và bí mật | Configuration service, secret manager, certificate authority | Dịch vụ không lấy được cấu hình, token hoặc chứng chỉ cần thiết |
| Quan sát và cảnh báo | Logging pipeline, metrics backend, tracing collector, paging | Nhóm mất khả năng phát hiện, chẩn đoán hoặc nhận cảnh báo |
| Phát hành và xây dựng | CI/CD platform, artifact repository, package registry | Nhiều nhóm không thể build, deploy hoặc rollback theo quy trình |
| Năng lực vận hành | Nhóm trực nền tảng, quy trình phê duyệt, hệ thống ticket | Nhiều dịch vụ cùng bị chậm xử lý khi cần hỗ trợ |

Không phải mọi thành phần dùng chung đều có mức rủi ro như nhau. Một hệ thống tài liệu nội bộ có thể ảnh hưởng ít hơn identity provider của các giao dịch production. Cần đánh giá dựa trên chức năng phụ thuộc, số dịch vụ sử dụng, mức độ quan trọng nghiệp vụ, khả năng thay thế và thời gian phục hồi.

## 2. Phân biệt dependency trực tiếp, gián tiếp và dùng chung

**Dependency trực tiếp** là thành phần mà dịch vụ gọi hoặc sử dụng trực tiếp. Ví dụ, Order API gọi Payment API và truy vấn Order Database.

**Dependency gián tiếp** là thành phần nằm phía sau một dependency trực tiếp. Ví dụ, Order API gọi Payment API; Payment API lại phụ thuộc vào identity provider, message broker và nhà cung cấp thanh toán. Order API không gọi trực tiếp các thành phần này nhưng vẫn chịu tác động khi chúng làm Payment API không thể hoàn thành giao dịch.

**Dependency dùng chung** là thành phần được nhiều dịch vụ hoặc nhiều luồng nghiệp vụ sử dụng. Nó có thể là dependency trực tiếp của nhiều ứng dụng, hoặc nằm ở phía sau một nền tảng trung gian.

Một sơ đồ dependency cần thể hiện cả quan hệ gọi và quan hệ vận hành. Chỉ vẽ các mũi tên API có thể bỏ sót việc nhiều dịch vụ cùng dùng một cluster, cùng vùng mạng, cùng tài khoản cloud, cùng control plane hoặc cùng pipeline triển khai.

Ví dụ:

~~~mermaid
flowchart TD
    U[Người dùng] --> W[Web Store]
    U --> M[Mobile App]
    W --> O[Order API]
    M --> O
    O --> P[Payment API]
    O --> D[(Order Database)]
    P --> I[Shared Identity Provider]
    P --> B[Shared Message Broker]
    C[Customer Portal] --> I
    A[Admin Console] --> I
    R[Reporting Service] --> B
    N[Notification Service] --> B
~~~

Trong sơ đồ này, Identity Provider được nhiều luồng sử dụng trực tiếp hoặc gián tiếp. Message Broker được Payment API, Reporting Service và Notification Service chia sẻ. Một sự cố ở một trong hai thành phần có thể ảnh hưởng nhiều dịch vụ với biểu hiện khác nhau.

Khi lập sơ đồ, cần ghi rõ:

- Dịch vụ gọi dependency đồng bộ hay gửi công việc bất đồng bộ.
- Giao thức, endpoint hoặc loại tài nguyên được sử dụng.
- Dependency có bắt buộc để hoàn thành luồng chính hay chỉ phục vụ chức năng phụ.
- Có bao nhiêu dịch vụ, tenant, vùng hoặc môi trường cùng sử dụng.
- Ai sở hữu thành phần và ai chịu trách nhiệm điều phối khi có sự cố liên nhóm.
- Nguồn dữ liệu và ngày cập nhật của sơ đồ.

Sơ đồ phải phản ánh kiến trúc đang triển khai. Một sơ đồ cũ có thể tạo cảm giác an toàn sai lệch nếu đã có thêm consumer, endpoint hoặc đường đi dữ liệu mà không được ghi nhận.

## 3. Xác định phạm vi ảnh hưởng (Blast Radius)

**Blast radius** là phạm vi dịch vụ, người dùng, dữ liệu hoặc chức năng có thể bị ảnh hưởng khi một thành phần gặp lỗi. Đánh giá blast radius giúp nhóm biết một sự cố cục bộ có thể trở thành sự cố liên dịch vụ đến mức nào.

Không nên chỉ đếm số ứng dụng kết nối tới một thành phần. Một dependency có thể chỉ được một dịch vụ gọi nhưng dịch vụ đó lại nằm trên đường đi của nhiều hành trình quan trọng. Ngược lại, một thành phần được nhiều dịch vụ sử dụng có thể chỉ phục vụ chức năng phụ và có fallback tốt.

Để ước lượng phạm vi ảnh hưởng, hãy xem xét:

1. **Số lượng consumer:** bao nhiêu dịch vụ, workload, tenant hoặc nhóm người dùng phụ thuộc?
2. **Mức độ quan trọng:** dependency phục vụ giao dịch chính, xác thực, dữ liệu cốt lõi hay chức năng phụ?
3. **Độ sâu dependency:** có bao nhiêu lớp trung gian giữa thành phần và hành trình người dùng?
4. **Mức độ chia sẻ:** các consumer dùng chung cluster, node, database, quota, credential, vùng mạng hay control plane nào?
5. **Khả năng suy giảm:** khi dependency lỗi, dịch vụ dừng hoàn toàn, chỉ chậm, hay có thể tiếp tục ở chế độ hạn chế?
6. **Thời gian chịu đựng:** hàng đợi, cache, token đã cấp hoặc dữ liệu cục bộ có thể duy trì hoạt động trong bao lâu?
7. **Khả năng phát hiện và phục hồi:** lỗi được nhận biết nhanh không, ai có thể khôi phục và cần bao lâu?

Có thể biểu diễn đường lan truyền theo các lớp:

~~~mermaid
flowchart LR
    S[Shared Component Failure] --> D[Direct Consumers]
    D --> I[Indirect Dependencies]
    I --> F[User-facing Functions]
    F --> B[Business Impact]
~~~

Ví dụ, Shared Identity Provider lỗi có thể làm đăng nhập mới thất bại ở Web Store, Mobile App và Admin Console. Những phiên đã có token còn hiệu lực có thể tiếp tục một số thao tác, nhưng chức năng cần refresh token sẽ suy giảm khi token hết hạn. Nếu Payment API cũng cần xác thực service-to-service cho mỗi giao dịch, lỗi có thể lan tới luồng thanh toán và tạo đơn.

Khi lập bản đồ blast radius, hãy phân biệt:

- **Ảnh hưởng trực tiếp:** consumer không thể gọi hoặc sử dụng thành phần.
- **Ảnh hưởng dây chuyền:** consumer bị lỗi rồi làm dependency khác quá tải hoặc tạo backlog.
- **Ảnh hưởng tiềm ẩn:** dịch vụ vẫn chạy tạm thời nhờ cache, token hoặc queue nhưng sẽ lỗi khi nguồn dự phòng cạn.
- **Ảnh hưởng vận hành:** hệ thống vẫn phục vụ người dùng nhưng đội ngũ mất telemetry, quyền truy cập hoặc khả năng triển khai để xử lý.

## 4. Tìm điểm lỗi chung và failure domain

Hai dịch vụ được triển khai ở hai cụm khác nhau chưa chắc độc lập. Chúng có thể cùng phụ thuộc một DNS resolver, một vùng cloud, một tài khoản IAM, một control plane, một secret manager hoặc một tuyến mạng. Nếu những thành phần đó cùng gặp lỗi, cả hai dịch vụ có thể ngừng hoạt động.

**Failure domain** là phạm vi tài nguyên có thể cùng bị ảnh hưởng bởi một lỗi. Các failure domain thường gặp gồm:

- Process hoặc container.
- Node hoặc máy chủ.
- Rack, availability zone hoặc region.
- Cluster, network segment hoặc control plane.
- Cloud account, subscription hoặc tenant.
- Nhà cung cấp bên ngoài.
- Hệ thống định danh, DNS, certificate authority hoặc secret manager.
- Nhóm vận hành, lịch trực hoặc quy trình phê duyệt dùng chung.

Khi đánh giá khả năng dự phòng, cần kiểm tra các bản sao có thực sự độc lập không. Hai instance ở hai node nhưng cùng một zone có thể cùng mất kết nối khi zone gặp sự cố. Hai cụm ở hai region nhưng dùng chung control plane hoặc credential có thể cùng không thể phục hồi.

Một số câu hỏi hữu ích:

- Các replica có nằm ở failure domain khác nhau không?
- Có dependency chung nào nằm ngoài cụm dự phòng không?
- Đường mạng, DNS, IAM và hệ thống cấp chứng chỉ có độc lập không?
- Control plane bị lỗi có ngăn data plane tiếp tục phục vụ không?
- Quy trình khôi phục có cần chính thành phần đang bị lỗi không?
- Có thể truy cập hệ thống vận hành khi identity provider chính gặp sự cố không?

Đặc biệt, hãy xem xét **recovery dependency**: thành phần nào phải hoạt động để có thể khôi phục thành phần khác. Nếu database cluster hỏng nhưng việc cấp quyền truy cập khẩn cấp lại phụ thuộc vào chính identity provider đang lỗi, kế hoạch phục hồi có thể bị mắc kẹt.

## 5. Đánh giá cách dependency có thể thất bại

Không nên đánh giá dependency chỉ bằng trạng thái “up/down”. Một thành phần có thể vẫn trả lời nhưng chất lượng đã suy giảm theo nhiều cách.

| Failure mode | Biểu hiện ở consumer | Rủi ro lan truyền |
|---|---|---|
| Mất hoàn toàn kết nối | Connection refused, timeout, request thất bại | Retry tăng tải và nhiều dịch vụ cùng lỗi |
| Độ trễ tăng | Request treo, thread hoặc connection bị giữ lâu | Cạn thread pool, connection pool và tăng latency dây chuyền |
| Lỗi một phần | Một số partition, tenant hoặc vùng bị lỗi | Chỉ một nhóm người dùng bị ảnh hưởng, khó phát hiện từ metric tổng |
| Quá tải hoặc hết quota | Rate limit, throttling, từ chối request | Consumer retry hoặc tranh chấp tài nguyên |
| Dữ liệu sai hoặc không nhất quán | Kết quả cũ, thiếu hoặc trùng | Lỗi nghiệp vụ lan sang downstream |
| Mất khả năng xác thực | Token không cấp mới, service account bị từ chối | Nhiều dịch vụ không thể gọi dependency |
| Thay đổi tương thích không đúng | API/schema/config mới không tương thích | Một đợt phát hành ảnh hưởng đồng thời nhiều consumer |
| Hết hạn chứng chỉ hoặc secret | TLS handshake hoặc xác thực thất bại | Nhiều workload cùng mất kết nối tại một thời điểm |
| Control plane lỗi | Không scale, deploy hoặc thay đổi cấu hình được | Dịch vụ có thể tiếp tục chạy nhưng không thể điều hành hoặc phục hồi |
| Telemetry gián đoạn | Dashboard thiếu dữ liệu, alert không kích hoạt | Sự cố kéo dài do không được phát hiện hoặc chẩn đoán |

Với mỗi dependency quan trọng, cần mô tả tối thiểu:

- Triệu chứng mà consumer quan sát được.
- Mã lỗi, timeout hoặc tín hiệu đo có thể nhận biết.
- Tác động tới luồng người dùng.
- Hành vi của consumer khi gặp lỗi.
- Điều kiện khôi phục và cách xác nhận dependency đã ổn định.
- Owner, kênh liên hệ và runbook liên quan.

## 6. Đánh giá mức độ quan trọng của dependency

Không phải dependency nào cũng cần cùng một mức dự phòng và quy trình hỗ trợ. Có thể phân loại theo vai trò trong hành trình:

| Mức độ | Ý nghĩa | Ví dụ | Kỳ vọng khi lỗi |
|---|---|---|---|
| Critical | Không thể hoàn thành luồng nghiệp vụ chính nếu dependency không hoạt động | Database giao dịch, identity cho giao dịch cần xác thực | Cần phát hiện nhanh, phương án phục hồi và escalation rõ |
| Important | Một phần chức năng bị suy giảm nhưng luồng chính có thể tiếp tục hạn chế | Search index, recommendation, reporting | Có thể dùng fallback, cache hoặc giảm tính năng |
| Optional | Chức năng phụ có thể tắt mà không làm dừng nghiệp vụ chính | Analytics phụ, enrichment không bắt buộc | Nên fail open hoặc bỏ qua trong giới hạn an toàn |

Phân loại cần dựa trên từng luồng nghiệp vụ, không gán nhãn chung cho toàn bộ thành phần. Một message broker có thể là critical đối với thanh toán bất đồng bộ nhưng chỉ important đối với pipeline phân tích. Một identity provider có thể critical cho đăng nhập mới nhưng không nhất thiết chặn mọi thao tác của phiên đã xác thực.

Khi dependency là critical, cần có bằng chứng về mức độ sẵn sàng, giới hạn năng lực, cơ chế phục hồi, người trực và phương án khi thành phần không thể phục hồi trong thời gian mục tiêu. Với dependency important hoặc optional, cần xác định rõ chức năng nào được phép suy giảm và dữ liệu nào có thể trì hoãn.

## 7. Phân tích rủi ro theo xác suất và tác động

Để ưu tiên xử lý, có thể đánh giá từng failure mode theo một số chiều:

- **Likelihood:** khả năng xảy ra hoặc tần suất quan sát trong quá khứ.
- **Impact:** mức độ ảnh hưởng tới người dùng, dữ liệu, doanh thu, an toàn hoặc nghĩa vụ vận hành.
- **Scope:** số dịch vụ, tenant, vùng hoặc luồng nghiệp vụ bị ảnh hưởng.
- **Detectability:** khả năng phát hiện sớm bằng telemetry và cảnh báo.
- **Recoverability:** khả năng khôi phục, thời gian cần thiết và mức phụ thuộc vào các hệ thống khác.

Ma trận xác suất và tác động có thể giúp phân nhóm ưu tiên:

| Khả năng xảy ra / Tác động | Thấp | Trung bình | Cao |
|---|---|---|---|
| Thấp | Theo dõi | Chuẩn bị phương án | Đánh giá dự phòng và diễn tập |
| Trung bình | Theo dõi xu hướng | Lập kế hoạch giảm thiểu | Ưu tiên xử lý và kiểm tra phục hồi |
| Cao | Khắc phục theo mức ảnh hưởng | Ưu tiên giảm rủi ro | Xử lý khẩn, xem xét điều kiện phát hành |

Đây là cách sàng lọc định tính, không phải công thức thay thế đánh giá chuyên môn. Một failure mode xác suất thấp nhưng ảnh hưởng đồng thời nhiều dịch vụ critical vẫn có thể cần xử lý trước một lỗi thường xuyên nhưng chỉ ảnh hưởng chức năng phụ.

Khi ghi rủi ro, hãy nêu rõ giả định, bằng chứng và độ không chắc chắn. Nếu chưa có dữ liệu lịch sử, có thể dùng kiến trúc, kết quả thử nghiệm và thông tin từ nhà cung cấp để ước lượng, nhưng phải ghi đây là đánh giá sơ bộ.

## 8. Phát hiện các kiểu lan truyền sự cố

### Retry storm và timeout dây chuyền

Khi dependency chậm, nhiều consumer có thể retry đồng thời. Các lần retry làm tăng request lên dependency đang suy yếu, khiến latency tăng thêm và kéo theo nhiều timeout hơn. Nếu mỗi lớp trong chuỗi đều retry, một thao tác của người dùng có thể tạo ra rất nhiều request nội bộ.

Biện pháp kiểm soát:

- Đặt timeout theo ngân sách thời gian của toàn bộ hành trình, không để từng dependency chờ vô hạn.
- Giới hạn số lần retry, dùng exponential backoff và jitter.
- Chỉ retry lỗi tạm thời và thao tác an toàn hoặc có idempotency.
- Dùng circuit breaker để tạm ngừng gọi dependency đang lỗi.
- Tránh retry ở nhiều tầng nếu chưa tính tổng số lần thử.

### Noisy neighbor và tranh chấp tài nguyên

Nhiều dịch vụ dùng chung cluster, database hoặc broker có thể tranh chấp CPU, memory, I/O, connection và quota. Một consumer tăng tải đột biến có thể làm các consumer khác chậm theo dù chúng không thay đổi.

Biện pháp kiểm soát:

- Đặt quota, resource request/limit hoặc giới hạn connection phù hợp.
- Tách workload theo class, tenant hoặc pool khi mức độ quan trọng khác nhau.
- Theo dõi saturation và mức sử dụng theo consumer, không chỉ tổng cluster.
- Có rate limit, admission control và load shedding.
- Kiểm tra tải cạnh tranh và tình huống một consumer chiếm phần lớn tài nguyên.

### Queue backlog và hiệu ứng dồn tải

Khi broker hoặc worker chậm, message tích tụ. Khi hệ thống phục hồi, nhiều consumer có thể xử lý backlog cùng lúc, tạo tải đột biến lên database hoặc API downstream.

Biện pháp kiểm soát:

- Đặt giới hạn concurrency và tốc độ tiêu thụ.
- Có dead-letter queue và quy tắc xử lý message lỗi lặp.
- Theo dõi queue depth, tuổi message lâu nhất và tốc độ drain.
- Dùng backpressure để điều tiết producer.
- Xác định thứ tự ưu tiên và thời hạn xử lý backlog.

### Lỗi cấu hình hoặc phát hành dùng chung

Một cấu hình sai, schema không tương thích, chứng chỉ hết hạn hoặc phiên bản thư viện lỗi có thể được phân phối tới nhiều dịch vụ cùng lúc.

Biện pháp kiểm soát:

- Quản lý version và tương thích ngược cho API, event schema và cấu hình.
- Phát hành theo từng nhóm consumer hoặc canary.
- Có kiểm tra trước rollout, khả năng dừng và rollback.
- Theo dõi consumer đang dùng phiên bản nào.
- Tránh thay đổi phá vỡ hợp đồng mà không có thời gian chuyển đổi.

## 9. Thiết kế giới hạn ảnh hưởng và khả năng suy giảm có kiểm soát

Mục tiêu không phải loại bỏ mọi dependency. Mục tiêu là đảm bảo một dependency lỗi không gây ra phạm vi ảnh hưởng lớn hơn mức cần thiết và dịch vụ có hành vi an toàn khi không thể hoàn thành mọi chức năng.

### Isolation và Bulkhead

Bulkhead chia tài nguyên thành các vùng độc lập để một consumer hoặc nhóm request không chiếm hết tài nguyên của nhóm khác. Có thể dùng pool kết nối riêng, thread pool riêng, queue riêng, quota theo tenant hoặc cluster riêng cho workload quan trọng.

Việc tách riêng làm tăng chi phí và độ phức tạp, nên ưu tiên cho các luồng có mức độ quan trọng cao hoặc có profile tải khác biệt. Nếu vẫn dùng chung tài nguyên, cần có giới hạn và quan sát theo consumer.

### Timeout, Circuit Breaker và Rate Limiting

Timeout giới hạn thời gian một thao tác được phép chờ. Circuit breaker ngăn tiếp tục gọi dependency khi tỷ lệ lỗi hoặc timeout vượt ngưỡng. Rate limiting kiểm soát tốc độ request để bảo vệ thành phần dùng chung.

Các cơ chế này cần được cấu hình theo hành vi thực tế. Timeout quá ngắn có thể tạo lỗi giả; timeout quá dài giữ tài nguyên và kéo dài sự cố. Circuit breaker cần quy tắc half-open và phục hồi để tránh mở/đóng liên tục. Rate limit cần có cách phản hồi rõ ràng cho consumer.

### Fallback và Graceful Degradation

Fallback cho phép dịch vụ cung cấp kết quả thay thế khi dependency không khả dụng. Graceful degradation là khả năng tiếp tục phục vụ phần chức năng cốt lõi trong khi tạm tắt hoặc giảm chất lượng chức năng phụ.

Ví dụ:

- Trang sản phẩm vẫn hiển thị thông tin cơ bản khi recommendation engine lỗi.
- Báo cáo có thể hiển thị dữ liệu gần nhất kèm thời điểm cập nhật khi pipeline mới bị trễ.
- Hệ thống đặt hàng có thể tiếp nhận yêu cầu và đưa vào queue nếu nghiệp vụ cho phép, nhưng phải có cơ chế xác nhận trạng thái rõ ràng.
- Dịch vụ có thể giữ phiên đăng nhập hiện tại trong thời hạn token hợp lệ khi identity provider tạm thời không cấp token mới, nếu chính sách bảo mật cho phép.

Không phải luồng nào cũng nên fail open. Xác thực, thanh toán, kiểm tra quyền và thao tác có nguy cơ gây mất dữ liệu thường cần fail closed hoặc chuyển sang quy trình đã được phê duyệt. Fallback phải không làm lộ dữ liệu, bỏ qua kiểm soát bảo mật hoặc tạo giao dịch trùng.

### Redundancy và failover

Replica hoặc vùng dự phòng giúp giảm phụ thuộc vào một instance hay failure domain. Tuy nhiên, dự phòng chỉ có ý nghĩa khi bản sao có đủ năng lực, dữ liệu nhất quán và quá trình chuyển đổi đã được thử.

Cần xác minh:

- Replica nằm ở failure domain độc lập.
- Dữ liệu được đồng bộ theo RPO đã thống nhất.
- Failover có thể tự động hay cần người quyết định.
- DNS, route, credential và control plane cần thiết vẫn hoạt động khi failover.
- Hệ thống tránh split-brain hoặc ghi đồng thời không kiểm soát.
- Failback có quy trình và điều kiện an toàn.

## 10. Đánh giá capacity của thành phần dùng chung

Một thành phần dùng chung phải được đánh giá theo tổng tải của tất cả consumer và khả năng tăng trưởng, không chỉ theo tải của một dịch vụ mới.

Những nội dung cần thu thập:

- Danh sách consumer hiện tại và dự kiến.
- Tải trung bình, đỉnh, burst và mức tăng trưởng theo mùa.
- Mức sử dụng CPU, memory, I/O, network, connection, partition, queue và quota.
- Giới hạn được đặt ở hệ thống, nhà cung cấp hoặc hợp đồng.
- Mức headroom cần giữ để chịu lỗi một node, zone hoặc consumer tăng tải.
- Tác động của backup, batch job, reindex, migration và tác vụ bảo trì.
- Quy trình dự báo khi có dịch vụ mới tham gia hoặc workload thay đổi.

Ví dụ, database có thể đủ năng lực cho mỗi dịch vụ khi kiểm thử riêng, nhưng tổng connection pool của mười consumer vượt giới hạn connection. Tương tự, message broker có thể xử lý throughput trung bình nhưng không đủ partition hoặc disk khi nhiều producer cùng tăng burst.

Nên kiểm tra cả tình huống một consumer bất thường. Hệ thống có thể vẫn đủ năng lực ở tải tổng nhưng một dịch vụ gửi request lỗi hoặc message lặp có thể chiếm tài nguyên và gây noisy neighbor.

## 11. Quản lý hợp đồng và thay đổi dependency

Thành phần dùng chung thường được cập nhật độc lập với consumer. Vì vậy, cần quản lý hợp đồng kỹ thuật và quy trình thay đổi để tránh việc một nâng cấp làm hỏng nhiều dịch vụ.

Với API và event schema:

- Duy trì version và quy tắc tương thích ngược.
- Công bố thay đổi, thời gian chuyển đổi và ngày ngừng hỗ trợ.
- Theo dõi consumer nào còn dùng phiên bản cũ.
- Kiểm thử contract với consumer đại diện hoặc toàn bộ consumer quan trọng.
- Có quy trình deprecation và cách rollback.

Với nền tảng, cluster và hạ tầng:

- Thông báo phạm vi, thời gian và tác động của bảo trì.
- Xác định consumer bị ảnh hưởng và owner liên quan.
- Thử thay đổi trên môi trường hoặc nhóm workload đại diện.
- Dùng canary hoặc rollout theo từng nhóm.
- Có tiêu chí dừng khi SLI của consumer suy giảm.

Với cấu hình, secret và chứng chỉ:

- Theo dõi ngày hết hạn và lịch luân chuyển.
- Thử khả năng cập nhật mà không gây gián đoạn.
- Tránh phân phối cấu hình sai tới toàn bộ consumer cùng lúc.
- Có audit trail và khả năng xác định workload đã nhận cấu hình nào.

Không nên để một nhóm nền tảng thay đổi dependency quan trọng mà không có danh sách consumer và cách thông báo. Ngược lại, nhóm consumer cần theo dõi thông báo thay đổi, xác nhận khả năng tương thích và chủ động nâng cấp trước thời hạn ngừng hỗ trợ.

## 12. Quan sát dependency và kiểm tra khả năng phục hồi

Mỗi dependency quan trọng cần có tín hiệu đủ để phát hiện lỗi và xác định consumer bị ảnh hưởng. Có thể theo dõi:

- Request rate, success/error rate, latency và timeout.
- Saturation: CPU, memory, disk, connection, thread, queue và quota.
- Số consumer đang kết nối và mức sử dụng theo từng consumer.
- Queue depth, age, retry, dead-letter và tốc độ drain.
- Trạng thái replica, replication lag, failover và backup.
- Token issuance, certificate expiry, secret rotation và lỗi xác thực.
- SLI của các dịch vụ downstream bị ảnh hưởng.

Dashboard của shared component nên có góc nhìn tổng thể và góc nhìn theo consumer hoặc tenant. Nếu chỉ xem tổng metric, một consumer bị lỗi riêng có thể bị che bởi lưu lượng tốt của các consumer còn lại.

Kiểm thử phục hồi cần bao gồm nhiều hơn việc dừng một process. Tùy rủi ro, có thể thử:

- Mất kết nối tới một instance hoặc node.
- Tăng latency hoặc trả lỗi có kiểm soát từ dependency.
- Mất một zone hoặc đường mạng trong môi trường diễn tập phù hợp.
- Cạn quota hoặc giới hạn connection trong môi trường thử nghiệm.
- Luân chuyển chứng chỉ hoặc secret.
- Tạm dừng consumer, tạo backlog rồi khôi phục.
- Mất telemetry hoặc paging để kiểm tra phương án giám sát thay thế.

Mỗi thử nghiệm cần có phạm vi, điều kiện dừng, người điều phối, cách khôi phục và tiêu chí thành công. Không thử gây lỗi trên production diện rộng nếu chưa có phê duyệt và cơ chế giới hạn tác động phù hợp.

## 13. Ví dụ: Identity Provider dùng chung gặp sự cố

Giả sử một tổ chức có Web Store, Mobile App, Admin Console và Payment API cùng phụ thuộc vào Shared Identity Provider. Các dịch vụ đã được kiểm thử riêng và có health check xanh. Khi Identity Provider không cấp token mới, người dùng mới không đăng nhập được, phiên cũ tiếp tục hoạt động trong một khoảng thời gian, còn Payment API bắt đầu gặp lỗi xác thực service-to-service khi credential cần làm mới.

Nếu chỉ nhìn từng dịch vụ, biểu hiện có thể khác nhau:

- Web Store báo lỗi đăng nhập.
- Mobile App vẫn dùng được với phiên cũ nhưng không thể refresh session.
- Admin Console mất khả năng cấp quyền hoặc thao tác quản trị.
- Payment API trả lỗi cho một phần giao dịch sau khi token hết hạn.
- Support Contact nhận ticket từ nhiều kênh nhưng ban đầu có thể nghĩ đây là các lỗi độc lập.

Đánh giá dependency trước production nên xác định trước:

1. Danh sách consumer và luồng nghiệp vụ phụ thuộc vào Identity Provider.
2. Token hiện tại có thể được dùng trong bao lâu và hành vi khi refresh thất bại.
3. Service-to-service authentication có cơ chế dự phòng hoặc credential rotation an toàn không.
4. Có cache hoặc session continuation được phép theo chính sách bảo mật không.
5. Dashboard có thể liên kết lỗi xác thực ở nhiều dịch vụ về cùng dependency không.
6. Ai sở hữu Identity Provider, ai trực, ai điều phối sự cố và ai thông báo tới người dùng.
7. Cách khôi phục, xác nhận token issuance hoạt động lại và theo dõi các consumer phục hồi.

Nếu không có phương án xử lý, một lỗi ở Identity Provider có thể ảnh hưởng nhiều luồng quan trọng cùng lúc. ORR cần ghi nhận phạm vi đó, yêu cầu bằng chứng về kiểm thử, cảnh báo, owner và phương án phục hồi trước khi chấp nhận mức rủi ro.

## 14. Ví dụ: Database dùng chung gây tranh chấp tài nguyên

Một cụm database phục vụ Order API, Inventory API và Reporting Service. Mỗi dịch vụ đều vượt qua load test riêng. Khi chạy đồng thời, báo cáo tổng hợp vào đầu giờ làm việc tạo nhiều truy vấn đọc lớn, chiếm I/O và connection. Order API bắt đầu tăng latency, Inventory API timeout khi cập nhật tồn kho.

Nếu dashboard chỉ hiển thị CPU trung bình của database, nhóm có thể không thấy consumer nào đang chiếm connection hoặc I/O. Cần quan sát theo workload, query class, pool, tenant và thời gian truy vấn.

Biện pháp có thể gồm:

- Tách workload báo cáo sang replica hoặc nền tảng phân tích nếu phù hợp.
- Giới hạn concurrency và timeout cho truy vấn dài.
- Đặt quota hoặc connection pool riêng theo consumer.
- Dùng cache cho dữ liệu đọc phù hợp với yêu cầu freshness.
- Kiểm thử tải đồng thời và workload cạnh tranh.
- Xác định ưu tiên khi database quá tải và cách giảm tải an toàn.

Nếu không thể bảo đảm cách ly đủ tốt, nhóm cần xem xét tách database hoặc phân vùng tài nguyên cho các dịch vụ có mức độ quan trọng khác nhau. Quyết định cần cân nhắc chi phí, độ phức tạp và rủi ro vận hành.

## 15. Đưa đánh giá shared dependency vào Operational Readiness Review

ORR cần xem dependency như một phần của dịch vụ được bàn giao. Người review nên kiểm tra cả kiến trúc, owner, hành vi lỗi và bằng chứng vận hành.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Inventory | Đã nhận diện dependency trực tiếp, gián tiếp và dùng chung chưa? | Sơ đồ kiến trúc, dependency catalog, consumer list |
| Ownership | Ai sở hữu shared component và ai điều phối khi lỗi liên dịch vụ? | Service profile, lịch trực, escalation policy |
| Blast radius | Có biết dịch vụ, tenant và luồng nghiệp vụ nào bị ảnh hưởng không? | Dependency graph, impact assessment, failure scenario |
| Failure domain | Replica và vùng dự phòng có độc lập không? | Deployment topology, network/control-plane map |
| Failure modes | Đã đánh giá timeout, partial failure, overload và lỗi dữ liệu chưa? | FMEA hoặc failure-mode table, test results |
| Capacity | Tổng tải consumer và headroom có đủ không? | Capacity model, load test đồng thời, quota |
| Isolation | Có giới hạn được noisy neighbor và lỗi dây chuyền không? | Quota, bulkhead, rate limit, circuit breaker config |
| Recovery | Có thể phục hồi dependency và consumer trong mục tiêu không? | Restore/failover test, RTO/RPO, runbook |
| Change management | Consumer được thông báo và kiểm tra tương thích ra sao? | Version policy, contract test, rollout plan |
| Observability | Có phát hiện lỗi theo consumer và nhận cảnh báo không? | Dashboard, alert rule, notification test |

Trước buổi review, Technical Owner nên chuẩn bị sơ đồ dependency, danh sách shared component, đánh giá blast radius, failure modes và kết quả kiểm thử. Owner của nền tảng cần xác nhận mức hỗ trợ, giới hạn năng lực, lịch bảo trì và cách chuyển cấp.

Khi có rủi ro chưa xử lý, hãy ghi:

- Thành phần và failure mode liên quan.
- Dịch vụ hoặc luồng nghiệp vụ có thể bị ảnh hưởng.
- Mức độ và căn cứ đánh giá.
- Biện pháp giảm thiểu tạm thời.
- Người chịu trách nhiệm và hạn hoàn thành.
- Người có thẩm quyền chấp nhận rủi ro.
- Điều kiện cần đạt để đóng vấn đề.

Kết quả ORR có thể là Go, Conditional Go hoặc No-Go tùy mức độ rủi ro và bằng chứng. Một shared dependency critical không có owner, không có cảnh báo hoặc không có phương án phục hồi có thể là lý do No-Go. Một dependency optional có fallback đã thử nghiệm có thể được chấp nhận với điều kiện theo dõi phù hợp.

## 16. Checklist đánh giá thành phần dùng chung

Trước khi đưa dịch vụ vào production hoặc mở rộng phạm vi sử dụng một shared component, hãy kiểm tra:

1. Đã lập danh sách dependency trực tiếp, gián tiếp và các thành phần dùng chung.
2. Sơ đồ có consumer, luồng dữ liệu, giao thức, vùng triển khai và owner.
3. Đã xác định blast radius theo dịch vụ, tenant, người dùng và chức năng.
4. Đã nhận diện failure domain và điểm lỗi chung giữa các bản sao dự phòng.
5. Đã mô tả failure modes: mất kết nối, latency, partial failure, overload, dữ liệu sai và lỗi control plane.
6. Mức độ critical/important/optional được xác định theo từng luồng nghiệp vụ.
7. Capacity được tính theo tổng consumer, burst, tăng trưởng và headroom.
8. Có cơ chế timeout, retry giới hạn, backoff, rate limit, bulkhead hoặc circuit breaker phù hợp.
9. Fallback và graceful degradation không bỏ qua kiểm soát bảo mật hoặc tạo dữ liệu sai.
10. Failover, backup/restore và recovery dependency đã được kiểm tra.
11. Có dashboard và cảnh báo theo shared component lẫn từng consumer.
12. Có owner, lịch trực, escalation và quy trình phối hợp liên dịch vụ.
13. Thay đổi API, schema, cấu hình, secret và nền tảng có version, thông báo và rollout an toàn.
14. Kết quả thử nghiệm, rủi ro còn mở và quyết định ORR được lưu cùng bằng chứng.

Một kiến trúc chỉ thực sự sẵn sàng khi nhóm hiểu được dịch vụ của mình phụ thuộc vào đâu, sự cố có thể lan tới đâu và cách giới hạn tác động đã được kiểm chứng. Việc đánh giá thành phần dùng chung giúp phát hiện những điểm lỗi chung trước production, chuẩn bị trách nhiệm phối hợp và đưa quyết định bàn giao dựa trên rủi ro có thể giải thích được.
