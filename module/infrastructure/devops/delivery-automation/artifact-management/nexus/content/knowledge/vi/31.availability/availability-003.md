# Thiết kế cân bằng tải, kiểm tra sẵn sàng và dữ liệu dùng chung

Nexus Repository là một dịch vụ hạ tầng quan trọng trong chuỗi build và phát hành. Maven, npm, Docker và các công cụ CI/CD cần truy cập kho artifact để tải dependency, lấy image hoặc xuất bản phiên bản mới. Khi Nexus không sẵn sàng, pipeline có thể dừng dù mã nguồn và máy build vẫn hoạt động bình thường. Vì vậy, thiết kế tính sẵn sàng phải xem xét đồng thời đường đi của request, trạng thái từng node và khả năng truy cập dữ liệu mà các node cùng sử dụng.

Trong bài này, **tính sẵn sàng** là khả năng cung cấp đúng thao tác mà client cần trong khoảng thời gian cam kết. Một node trả lời được HTTP chưa chắc đã phục vụ được thao tác publish; một cụm có nhiều node cũng chưa chắc còn hoạt động nếu tất cả phụ thuộc vào cùng một PostgreSQL hoặc blob store đang gặp sự cố.

Sau bài học, người học có thể:

- Phân biệt triển khai một node với cụm Nexus Repository High Availability (HA).
- Giải thích vai trò của load balancer, PostgreSQL dùng chung và blob storage dùng chung.
- Chọn endpoint kiểm tra phù hợp cho lưu lượng đọc và ghi.
- Xây dựng quy trình theo dõi, loại node lỗi khỏi pool và kiểm chứng khả năng phục hồi.
- Nhận diện các điểm lỗi chung mà cân bằng tải ở tầng ứng dụng không thể khắc phục.

## 1. Xác định mục tiêu sẵn sàng

Trước khi chọn số node hoặc thuật toán cân bằng tải, hãy xác định các thao tác mà hệ thống phải duy trì:

| Luồng sử dụng | Ví dụ trong Nexus | Điều cần duy trì |
|---|---|---|
| Tải artifact | Maven tải dependency, npm cài package, Docker pull image | Client nhận được artifact đúng và trong thời gian chấp nhận được |
| Xuất bản artifact | Maven deploy, npm publish, Docker push | Request ghi hoàn tất và artifact có thể được đọc lại |
| Truy cập proxy/group | CI lấy dependency qua group repository có thành viên proxy | Artifact đã cache vẫn có thể được phân phối; cache miss cần truy cập được upstream |
| Quản trị | REST API, giao diện quản trị, tác vụ nền | Quản trị viên xem được trạng thái và thực hiện thao tác cần thiết |

Không nên gộp tất cả vào một chỉ số “HTTP 200”. Một hệ thống có thể vẫn phục vụ tải artifact nhưng đang ở chế độ chỉ đọc; cũng có thể trả lời request nhanh với artifact đã cache trong khi không thể lấy package mới từ upstream.

Hãy định nghĩa các chỉ số dịch vụ (SLI) từ góc nhìn client, chẳng hạn tỷ lệ request tải thành công, tỷ lệ publish thành công, độ trễ p95/p99 và tỷ lệ pipeline thất bại do không truy cập được Nexus. Sau đó đặt mục tiêu dịch vụ (SLO) dựa trên yêu cầu thực tế của tổ chức. Cần đo riêng luồng đọc và luồng ghi vì hai luồng có điều kiện sẵn sàng khác nhau.

## 2. Chọn mô hình triển khai

### 2.1. Một node

Triển khai một node phù hợp với môi trường thử nghiệm, nhóm nhỏ hoặc dịch vụ có thể chấp nhận thời gian khôi phục sau sự cố. Cấu hình đơn giản hơn và ít thành phần hạ tầng hơn, nhưng node ứng dụng trở thành điểm lỗi đơn: khi máy chủ, JVM hoặc dịch vụ Nexus dừng, client không còn endpoint khác để sử dụng.

Sao lưu giúp khôi phục dữ liệu sau sự cố, nhưng không tự tạo ra khả năng tiếp tục phục vụ trong lúc node đang hỏng. Nếu yêu cầu nghiệp vụ đòi hỏi thời gian gián đoạn ngắn, cần đánh giá mô hình HA và cả tính sẵn sàng của database, storage, load balancer cùng mạng kết nối.

### 2.2. Cụm High Availability

Nexus Repository HA triển khai nhiều node ứng dụng cùng hoạt động phía sau một application load balancer. Các node cùng truy cập một PostgreSQL bên ngoài và cùng sử dụng blob storage. Khi một node ngừng phục vụ, load balancer có thể chuyển request mới đến node còn khỏe.

HA là tính năng yêu cầu entitlement/license phù hợp của Nexus Repository. Bảng tính năng hiện hành liệt kê HA ở các tier Pro, Pro+ và Enterprise; cần xác nhận edition và quyền sử dụng của môi trường trước khi thiết kế. Không nên mặc định Community Edition có thể chạy cụm HA.

Kiến trúc khái quát:

```mermaid
flowchart TB
    C[Developer và CI/CD clients]
    LB[Application Load Balancer]
    subgraph APP[Cụm Nexus Repository trong cùng data center]
        N1[Nexus node A]
        N2[Nexus node B]
        N3[Nexus node C]
    end
    DB[(External PostgreSQL)]
    BS[(Shared blob storage)]
    C --> LB
    LB --> N1
    LB --> N2
    LB --> N3
    N1 --> DB
    N2 --> DB
    N3 --> DB
    N1 --> BS
    N2 --> BS
    N3 --> BS
```

Các thành phần có trách nhiệm riêng:

- **Load balancer** cung cấp một địa chỉ ổn định cho client, kiểm tra node và phân phối request đến node đủ điều kiện phục vụ.
- **Nexus nodes** xử lý giao thức Maven, npm, Docker và các định dạng repository khác. Các node phải chạy cùng phiên bản và cùng cấu hình Nexus theo yêu cầu triển khai HA.
- **PostgreSQL bên ngoài** lưu metadata và trạng thái quản lý mà các node cần nhìn thấy thống nhất. HA của Nexus yêu cầu database bên ngoài; không dùng embedded H2 làm database cho cụm HA.
- **Blob storage dùng chung** chứa nội dung artifact. Mọi node đang hoạt động phải truy cập được cùng blob store với độ trễ thấp.

Tài liệu Sonatype yêu cầu tối thiểu hai node cho HA và khuyến nghị đặt mỗi node trên máy chủ riêng để một sự cố phần cứng không làm mất nhiều node cùng lúc. Các node HA phải được triển khai trong cùng một data center. Không kéo một cụm HA qua nhiều data center hoặc region vì độ trễ database và tương tác dữ liệu có thể gây vấn đề; nhu cầu phân phối đa vùng nên được thiết kế bằng mô hình federation hoặc disaster recovery phù hợp.

HA chỉ tăng khả năng chịu lỗi ở những thành phần đã được dự phòng. Nếu load balancer, PostgreSQL, blob storage hoặc kết nối mạng chung vẫn là điểm lỗi đơn thì cụm nhiều node vẫn có thể ngừng hoạt động hoàn toàn.

## 3. Thiết kế cân bằng tải

### 3.1. Luồng request

Client nên dùng một hostname ổn định, ví dụ `nexus.example.internal`. DNS trỏ hostname đến load balancer; load balancer chuyển request đến các node Nexus đang ở trạng thái sẵn sàng. Cách này giúp cấu hình Maven, npm, Docker và CI/CD không phải thay đổi khi một node được bảo trì hoặc thay thế.

Có thể dùng HAProxy, NGINX, Apache HTTP Server hoặc dịch vụ load balancer của cloud. Công cụ cụ thể phụ thuộc nền tảng, nhưng cần giải quyết các việc sau:

1. **Phân phối request:** chọn thuật toán như round-robin hoặc least-connections dựa trên đặc điểm tải. Round-robin phù hợp khi các node có năng lực tương đương và request tương đối đồng đều; least-connections có thể hữu ích khi thời gian truyền artifact chênh lệch lớn. Cần đo thực tế thay vì mặc định một thuật toán luôn tốt hơn.
2. **Kiểm tra node:** gửi health probe trực tiếp đến từng node và ngừng gửi request mới đến node không đạt điều kiện.
3. **Giữ nguyên ngữ nghĩa HTTP:** chuyển đúng method, path, header và thông tin HTTPS cần thiết. Nếu kết thúc TLS tại load balancer, cấu hình proxy header và URL công khai sao cho Nexus tạo URL nhất quán.
4. **Cho phép truyền artifact lớn:** đặt timeout, idle timeout và giới hạn kích thước request phù hợp với các gói Maven, npm hoặc Docker layer. Một timeout quá ngắn có thể làm hỏng upload/download dài dù node vẫn khỏe.
5. **Rút node khỏi pool có kiểm soát:** trước khi dừng hoặc nâng cấp node, đánh dấu node ngừng nhận request mới, chờ các request đang chạy hoàn tất trong giới hạn vận hành, rồi mới dừng dịch vụ.
6. **Dự phòng chính load balancer:** nếu chỉ có một load balancer mà không có cơ chế dự phòng, nó trở thành điểm lỗi đơn mới.

Với Docker, cần kiểm tra kỹ cách ánh xạ hostname, port và repository qua reverse proxy. Nhiều Docker repository có thể cần cấu hình reverse proxy bên ngoài theo hướng dẫn triển khai Docker của Nexus; không nên áp dụng một quy tắc rewrite URL chung cho mọi định dạng.

### 3.2. Ví dụ cấu hình health check ở load balancer

Đoạn HAProxy sau chỉ minh họa cách kiểm tra khả năng phục vụ đọc. Địa chỉ node, port, thuật toán, chu kỳ kiểm tra và ngưỡng loại node cần được điều chỉnh theo môi trường:

```haproxy
backend nexus_read_nodes
    balance leastconn
    option httpchk GET /service/rest/v1/status
    http-check expect status 200
    server nexus01 10.20.0.11:8081 check inter 5s fall 3 rise 2
    server nexus02 10.20.0.12:8081 check inter 5s fall 3 rise 2
```

Nếu pool này nhận cả request publish và yêu cầu node phải cho phép ghi, có thể kiểm tra `/service/rest/v1/status/writable` thay cho `/service/rest/v1/status`. Điều kiện kiểm tra phải khớp với mục tiêu của pool: node chỉ đọc có thể vẫn phù hợp cho tải artifact, nhưng không phù hợp để nhận publish.

Không sao chép nguyên cấu hình minh họa vào production mà chưa kiểm tra phiên bản HAProxy, TLS, proxy header, timeout, Docker routing, giới hạn upload và hành vi khi drain node. Health check cần được thử trực tiếp trên từng node trước khi bật chuyển traffic tự động.

## 4. Kiểm tra sẵn sàng và sức khỏe

Ba khái niệm thường bị nhầm lẫn:

- **Liveness** trả lời câu hỏi tiến trình còn hoạt động và có thể tiếp tục chạy hay không. Nếu liveness thất bại liên tục, nền tảng có thể khởi động lại tiến trình. Không nên dùng lỗi tạm thời của database hoặc blob storage làm lý do tự động restart tất cả node.
- **Readiness** trả lời câu hỏi node có nên nhận request mới hay không. Readiness phải phản ánh loại request mà node được giao xử lý, ví dụ chỉ đọc hoặc đọc và ghi.
- **Deep health/diagnostics** cung cấp thông tin chi tiết về các kiểm tra hệ thống để quản trị viên điều tra nguyên nhân. Một cảnh báo chẩn đoán không phải lúc nào cũng đồng nghĩa node cần bị loại khỏi mọi luồng traffic.

Nexus Repository cung cấp các Status API sau cho self-hosted deployment:

| Endpoint | Ý nghĩa | Mã phản hồi được tài liệu mô tả | Cách sử dụng |
|---|---|---|---|
| `GET /service/rest/v1/status` | Kiểm tra instance có thể phục vụ request đọc | `200` nếu phục vụ được đọc; `503` nếu không | Readiness cho luồng tải artifact |
| `GET /service/rest/v1/status/writable` | Kiểm tra instance có thể phục vụ cả đọc và ghi, tức không ở chế độ read-only | `200` nếu phục vụ được đọc/ghi; `503` nếu không | Readiness cho luồng publish artifact |
| `GET /service/rest/v1/status/check` | Trả về kết quả các system status checks | Đọc nội dung JSON để xem từng check | Chẩn đoán và giám sát chi tiết |

Từ Nexus Repository 3.81 trở đi, endpoint kiểm tra hệ thống là `/service/rest/v1/status/check`. Các phiên bản trước 3.81 dùng `/service/metrics/healthcheck`; endpoint cũ đã được thay thế trong tài liệu hiện hành. Luôn đối chiếu API theo đúng phiên bản đang triển khai.

Ví dụ kiểm tra từ máy có thể truy cập Nexus:

```bash
# Kiểm tra khả năng phục vụ đọc
curl -sS -o /dev/null -w '%{http_code}\n' \
  http://nexus01:8081/service/rest/v1/status

# Kiểm tra khả năng phục vụ đọc và ghi
curl -sS -o /dev/null -w '%{http_code}\n' \
  http://nexus01:8081/service/rest/v1/status/writable

# Lấy kết quả các kiểm tra hệ thống để chẩn đoán
curl -sS \
  http://nexus01:8081/service/rest/v1/status/check
```

Hai lệnh đầu phù hợp để kiểm tra mã HTTP của endpoint. Lệnh thứ ba trả về dữ liệu JSON về từng status check; cần đọc trạng thái `healthy`, thông điệp và chi tiết của từng mục thay vì chỉ dựa vào việc request HTTP có kết nối được hay không.

**Giới hạn quan trọng:** Sonatype nêu rõ các Status API chỉ phản ánh trạng thái nội bộ của Nexus. Chúng yêu cầu port truy cập được và Java đang chạy, nhưng không thay thế kiểm tra phần cứng, không xác nhận external database có thể kết nối và không xác nhận ổ đĩa/blob storage có thể truy cập. Vì vậy, hệ thống giám sát cần có probe riêng cho PostgreSQL, blob storage, dung lượng đĩa, filesystem, network, DNS và TLS.

Trong giao diện Nexus, quản trị viên có thể xem Status/Status Checks và trạng thái từng node trong cụm HA. Một số kiểm tra hữu ích gồm Blob Stores Ready, Read-Only Detector, Transactions, File Descriptors và Thread Deadlock Detector. Trạng thái giao diện có thể mất vài phút để cập nhật sau khi sự cố được khắc phục, nên cần kết hợp với log, metric và probe bên ngoài.

Đừng nhầm **System Status Checks** với **Repository Health Check (RHC)**. RHC phân tích rủi ro bảo mật của các thành phần trong proxy repository, chẳng hạn lỗ hổng và cảnh báo license; nó không phải endpoint đo khả năng phục vụ request của node.

## 5. Thiết kế dữ liệu dùng chung

Trong cụm HA, các node phải nhìn thấy cùng một trạng thái artifact. Hai nhóm dữ liệu dùng chung quan trọng nhất là metadata trong PostgreSQL và nội dung artifact trong blob storage.

### 5.1. PostgreSQL dùng chung

PostgreSQL lưu metadata và trạng thái quản lý để các node biết repository, component, asset và cấu hình tương ứng. Tất cả node Nexus trong cụm kết nối đến cùng external PostgreSQL theo cấu hình được Sonatype hỗ trợ.

Database phải có hiệu năng và kết nối độ trễ thấp. Khi tăng số node ứng dụng, số request và kết nối đến database cũng có thể tăng; database, connection pool, IOPS và mạng có thể trở thành nút thắt. Vì vậy, thêm node Nexus không đồng nghĩa năng lực toàn hệ thống tăng tuyến tính.

Thiết kế HA cho PostgreSQL phải tuân theo topology được hỗ trợ. Không giả định Nexus hỗ trợ PostgreSQL active/active multi-primary; tài liệu yêu cầu hệ thống Nexus không chạy trên một cụm PostgreSQL active/active. Có thể sử dụng dịch vụ PostgreSQL được quản lý hoặc kiến trúc primary/standby có failover theo hướng dẫn và ma trận hỗ trợ của Sonatype.

### 5.2. Blob storage dùng chung

Blob store chứa bytes thực tế của artifact, ví dụ JAR, npm package, Docker layer và các file metadata đi kèm. Trong HA, blob storage phải ở vị trí dùng chung mà tất cả node đang hoạt động truy cập được. Tùy nền tảng và phiên bản, lựa chọn có thể là object storage hoặc network storage được hỗ trợ.

Các yêu cầu thiết kế chính:

- Mỗi node phải truy cập cùng blob store và cùng nội dung artifact.
- Đường truyền từ node đến storage cần ổn định, có độ trễ và thông lượng phù hợp với tải.
- Quyền truy cập, credential, encryption và network policy phải nhất quán giữa các node.
- Theo dõi lỗi đọc/ghi, latency, quota, dung lượng và trạng thái sẵn sàng của storage.
- Khi di chuyển blob store hiện hữu sang vị trí dùng chung, thực hiện theo quy trình Sonatype. Tài liệu yêu cầu chuyển instance sang read-only trong bước di chuyển để tránh làm hỏng tính nhất quán database trong quá trình chuyển dữ liệu.

Không tạo một bản blob store độc lập trên từng node rồi kỳ vọng load balancer tự đồng bộ nội dung. Nếu node A ghi artifact vào disk riêng của A, request tiếp theo được chuyển đến node B có thể không tìm thấy bytes tương ứng. Cụm HA cần storage dùng chung theo đúng thiết kế, không phải các bản sao cục bộ không có cơ chế đồng bộ được hỗ trợ.

### 5.3. Dữ liệu cục bộ theo node

Mỗi node vẫn có thư mục dữ liệu cục bộ phục vụ vận hành, chẳng hạn log và file tạm theo cách triển khai. Log của từng node cần được thu thập theo node để điều tra lỗi. Không nên tùy tiện dùng chung toàn bộ thư mục dữ liệu của Nexus giữa nhiều node; chỉ chia sẻ những thành phần mà kiến trúc HA và tài liệu Sonatype yêu cầu chia sẻ.

Có thể phân biệt như sau:

| Thành phần | Phạm vi | Mục đích |
|---|---|---|
| PostgreSQL | Dùng chung | Metadata và trạng thái quản lý |
| Blob storage | Dùng chung | Nội dung artifact |
| Cấu hình Nexus | Đồng nhất trên mọi node | Bảo đảm node có cùng phiên bản và hành vi |
| Log, file tạm và dữ liệu vận hành riêng | Theo từng node | Chẩn đoán và vận hành node |

### 5.4. Tính nhất quán và sao lưu

Database và blob storage có quan hệ với nhau: metadata tham chiếu đến nội dung artifact. Sao lưu riêng database hoặc riêng blob store có thể tạo ra trạng thái không đồng bộ khi khôi phục. Kế hoạch backup/restore phải tuân theo quy trình nhất quán của Sonatype, ghi rõ thứ tự, điểm khôi phục, RPO và RTO, đồng thời lưu bản sao ở vị trí độc lập với hạ tầng production.

HA không thay thế backup. HA giúp tiếp tục phục vụ khi một số thành phần dự phòng bị lỗi; backup giúp khôi phục sau xóa nhầm, hỏng dữ liệu hoặc thảm họa vượt quá phạm vi cụm. Cần diễn tập restore định kỳ và xác minh cả khả năng tìm kiếm metadata lẫn tải được bytes của artifact sau khôi phục.

## 6. Giám sát và xử lý sự cố

Giám sát cần nhìn được cả request đầu cuối và từng dependency. Một dashboard vận hành hữu ích nên kết hợp:

| Lớp | Chỉ số hoặc tín hiệu nên theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| Client và CI/CD | Tỷ lệ tải/publish thành công, lỗi theo định dạng, thời gian hoàn tất pipeline | Nhiều pipeline lỗi cùng lúc hoặc chỉ một định dạng bị ảnh hưởng |
| Load balancer | Số node healthy, request rate, active connections, latency, 4xx/5xx, timeout | Node liên tục bị loại/đưa lại vào pool, request timeout tăng |
| Nexus node | CPU, heap, GC, thread, file descriptors, log lỗi, Status Checks | JVM quá tải, deadlock, transaction retry tăng, node read-only |
| PostgreSQL | Connection usage, query latency, CPU, IOPS, lock, replication/failover state | Tất cả node chậm cùng lúc hoặc lỗi ghi metadata |
| Blob storage | Read/write latency, error rate, quota, capacity, network throughput | Download/upload lỗi dù node vẫn báo sẵn sàng |
| Network | Packet loss, DNS, TLS certificate, băng thông giữa node và dependency | Lỗi chập chờn hoặc chỉ xảy ra ở một subnet/zone |

Nên đặt cảnh báo theo ngưỡng SLO và baseline tải. Ví dụ, cảnh báo khi tỷ lệ publish thất bại vượt mục tiêu trong một cửa sổ thời gian, khi không còn node healthy, khi PostgreSQL gần cạn connection hoặc khi blob store không còn đủ dung lượng. Không dùng một ngưỡng CPU đơn lẻ để kết luận Nexus đã mất sẵn sàng.

### 6.1. Phân tích theo phạm vi lỗi

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| Một node trả `503`, node khác vẫn hoạt động | Probe trực tiếp node lỗi, log Nexus, CPU/heap và kết nối từ node đến DB/blob store | Đưa node lỗi khỏi pool; sửa nguyên nhân, kiểm tra Status Checks rồi mới đưa lại vào pool |
| Tất cả node cùng chậm hoặc lỗi | PostgreSQL, blob storage, network dùng chung và load balancer | Xác định dependency chung bị nghẽn; tăng node ứng dụng không giải quyết được lỗi của dependency |
| Tải artifact được nhưng publish thất bại | `/status/writable`, chế độ read-only, quyền repository và trạng thái PostgreSQL/blob store | Xác minh quyền ghi và dependency trước khi khôi phục luồng publish |
| Proxy repository lỗi khi lấy package mới | Kết nối từ Nexus đến upstream, DNS, TLS, remote rate limit và cache | Artifact đã cache có thể vẫn tải được; cache miss cần upstream hoạt động hoặc phương án nguồn thay thế |
| Docker pull/push lỗi qua proxy | Hostname/port mapping, reverse proxy, TLS, timeout và giới hạn request | Kiểm tra cấu hình Docker riêng cho từng repository và đường truyền layer lớn |
| Node khỏe nhưng artifact không đọc được | Blob Stores Ready, storage permission, object/network storage và metadata liên quan | Điều tra storage và tính nhất quán; không chỉ restart node hoặc chỉnh load balancer |

Khi một node lỗi, thao tác an toàn thường là xác nhận node đó thực sự lỗi, rút node khỏi pool, giữ lại log và thông tin chẩn đoán, sau đó sửa hoặc thay node. Khi node đã khởi động lại, xác minh phiên bản, cấu hình, kết nối PostgreSQL, blob store và Status Checks trước khi nhận traffic. Tránh restart đồng loạt các node khi nguyên nhân có thể nằm ở dependency dùng chung.

## 7. Ví dụ: giữ pipeline hoạt động khi một node dừng

Giả sử tổ chức có hai node Nexus trong cùng một data center, một PostgreSQL ngoài và một blob store dùng chung. CI/CD truy cập `nexus.example.internal` thông qua load balancer. Pipeline đọc dependency từ group repository và publish bản build mới vào hosted repository.

Quy trình vận hành:

1. Load balancer kiểm tra từng node bằng endpoint phù hợp. Vì pipeline vừa tải vừa publish, readiness cho pool cần phản ánh khả năng đọc và ghi.
2. Node A dừng đột ngột. Probe của load balancer thất bại theo ngưỡng đã cấu hình và node A bị loại khỏi pool.
3. Request mới được chuyển đến node B. Vì node B dùng cùng PostgreSQL và blob storage, nó có thể truy cập metadata và artifact chung.
4. Pipeline tiếp tục nếu node B và các dependency dùng chung còn đủ năng lực. Một số request đang truyền qua node A có thể thất bại và cần client retry theo chính sách phù hợp.
5. Quản trị viên kiểm tra log của node A, nguyên nhân dừng và trạng thái database/storage. Sau khi sửa, node A được khởi động lại và kiểm tra trực tiếp trước khi đưa vào pool.

Nếu PostgreSQL hoặc blob storage dùng chung bị lỗi, cả hai node có thể cùng mất khả năng phục vụ. Load balancer không thể tạo metadata hoặc artifact thay cho dependency đó. Đây là lý do kiến trúc HA phải dự phòng và giám sát từng lớp, đồng thời diễn tập kịch bản lỗi database và storage riêng biệt trong môi trường kiểm thử.

## 8. Thực hành kiểm chứng HA

Thực hiện bài tập trong môi trường staging có cấu hình tương tự production. Không mô phỏng lỗi bằng cách dừng database hoặc xóa dữ liệu trong môi trường production.

### Bước 1: Ghi nhận baseline

- Gọi trực tiếp `/service/rest/v1/status` và `/service/rest/v1/status/writable` trên từng node.
- Gọi `/service/rest/v1/status/check` và lưu kết quả JSON.
- Tải một artifact Maven, một package npm và một Docker image đại diện qua hostname của load balancer.
- Publish một artifact kiểm thử vào hosted repository, sau đó tải lại và xác minh checksum.
- Ghi nhận latency, tỷ lệ thành công và trạng thái từng node.

### Bước 2: Kiểm tra failover của node

- Drain node A khỏi pool theo quy trình vận hành.
- Dừng node A trong staging.
- Lặp lại các thao tác tải và publish qua hostname chung.
- Xác minh request mới được xử lý bởi node còn lại và dữ liệu vừa publish vẫn có thể đọc được.
- Khởi động node A, kiểm tra trạng thái và đưa lại vào pool sau khi đạt điều kiện readiness.

### Bước 3: Kiểm tra dependency và khôi phục

- Trong một lần thử riêng, mô phỏng lỗi kết nối PostgreSQL hoặc blob storage theo cách an toàn của môi trường staging.
- Quan sát sự khác biệt giữa probe của Nexus, probe dependency và cảnh báo trên dashboard.
- Xác minh hệ thống không tự động restart hàng loạt node khi dependency dùng chung bị lỗi.
- Thực hiện một bài diễn tập restore từ backup và xác minh artifact có thể tải được sau khôi phục.

### Tiêu chí hoàn thành

- Client dùng một hostname ổn định và không cần đổi cấu hình khi một node được drain.
- Load balancer ngừng gửi request mới đến node không đạt readiness.
- Luồng đọc và luồng ghi được kiểm tra theo điều kiện riêng.
- PostgreSQL và blob storage có health monitoring độc lập.
- Artifact được tải lại và checksum khớp sau khi node failover hoặc sau bài diễn tập restore.
- Nhóm vận hành ghi lại thời gian phát hiện, thời gian khôi phục, dữ liệu có thể mất và hành động cần cải thiện.

## 9. Nguyên tắc thiết kế cần ghi nhớ

- Xác định riêng yêu cầu sẵn sàng cho tải artifact và publish artifact.
- HA của Nexus cần license phù hợp, load balancer, ít nhất hai node, external PostgreSQL và blob storage dùng chung theo tài liệu Sonatype.
- Các node phải đồng nhất phiên bản/cấu hình và có kết nối độ trễ thấp đến database, storage.
- Dùng `/status` cho khả năng đọc, `/status/writable` cho khả năng đọc/ghi; dùng `/status/check` để xem chẩn đoán chi tiết.
- Status API không thay thế monitoring cho PostgreSQL, blob storage, filesystem và network.
- Cân bằng tải chỉ phân phối request; nó không sửa được điểm lỗi chung hoặc dữ liệu không nhất quán.
- HA và backup phục vụ hai mục tiêu khác nhau. Cần cả failover test lẫn restore test.

## Tài liệu tham khảo

- [Sonatype: High Availability Deployment](https://help.sonatype.com/en/high-availability-deployment.html)
- [Sonatype: Requirements for High Availability](https://help.sonatype.com/en/system-requirements-for-high-availability-deployments.html)
- [Sonatype: Status API](https://help.sonatype.com/en/status-api.html)
- [Sonatype: Status Checks](https://help.sonatype.com/en/status-checks.html)
- [Sonatype: Validating Your HA Deployment](https://help.sonatype.com/en/validating-your-ha-deployment.html)
- [Sonatype: Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html)
- [Sonatype: Repository Health Check](https://help.sonatype.com/en/repository-health-check.html)
