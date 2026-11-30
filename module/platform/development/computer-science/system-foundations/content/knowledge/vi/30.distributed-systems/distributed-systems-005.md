# Khám phá dịch vụ, định danh nút và thay đổi thành viên

Trong một hệ thống phân tán, một dịch vụ có thể chạy trên nhiều máy hoặc nhiều container. Các instance có thể được tạo mới, khởi động lại, chuyển máy, mở rộng theo tải hoặc bị loại bỏ khi triển khai phiên bản mới. Client cần biết nên gửi yêu cầu đến địa chỉ nào; các node trong cụm cũng cần biết ai đang tham gia, ai có quyền giữ dữ liệu hoặc bỏ phiếu, và cách cập nhật danh sách thành viên khi cụm thay đổi.

Hai cơ chế thường xuất hiện cùng nhau:

- **Service discovery (khám phá dịch vụ):** tìm các endpoint hiện có của một dịch vụ logic để client hoặc proxy có thể định tuyến yêu cầu.
- **Membership (thành viên cụm):** quản lý tập node tham gia một cụm, vai trò của chúng và các thay đổi đối với tập node đó.

Chúng có quan hệ nhưng không đồng nhất. Một endpoint xuất hiện trong service registry chưa chắc là thành viên có quyền bỏ phiếu trong cụm consensus. Ngược lại, một node có thể là thành viên của cụm lưu trữ nhưng không trực tiếp nhận lưu lượng HTTP từ client. Phân biệt hai lớp này giúp hệ thống mở rộng, thay thế node và phục hồi sau lỗi an toàn.

## 1. Dịch vụ, instance và node

Trước khi khám phá một dịch vụ, cần phân biệt tên logic với nơi chương trình thực sự chạy.

- **Service (dịch vụ):** chức năng logic mà hệ thống cung cấp, ví dụ `payment-service` hoặc `inventory-service`.
- **Service instance:** một tiến trình hoặc workload cụ thể đang cung cấp dịch vụ đó.
- **Endpoint:** địa chỉ và cổng mà client có thể kết nối, thường gồm IP/hostname, port và đôi khi cả protocol hoặc metadata.
- **Node:** máy ảo, máy vật lý, container host hoặc đơn vị hạ tầng tham gia một cụm.
- **Cluster:** tập node phối hợp để cung cấp một chức năng như lưu trữ, xử lý hoặc điều phối.

Một service có thể có nhiều instance:

~~~text
                  payment-service
                         |
          +--------------+--------------+
          |              |              |
       instance A     instance B     instance C
       10.0.1.12      10.0.2.18      10.0.3.21
       port 8080      port 8080      port 8080
~~~

Client thường muốn gọi tên ổn định `payment-service` thay vì phải biết trước từng địa chỉ IP. Service discovery chuyển tên logic thành danh sách endpoint có thể sử dụng.

### Vì sao địa chỉ không nên được nhúng cố định vào client?

Địa chỉ của instance có thể thay đổi vì:

- Container hoặc máy ảo được tạo lại và nhận IP mới.
- Instance bị lỗi hoặc bị dừng để bảo trì.
- Hệ thống tăng/giảm số instance theo tải.
- Một phiên bản mới được triển khai song song với phiên bản cũ.
- Workload được chuyển sang node hoặc vùng mạng khác.
- Cấu hình định tuyến thay đổi theo vùng, tenant hoặc chính sách.

Nếu client lưu cứng địa chỉ của một instance, cấu hình sẽ nhanh chóng lỗi thời. Mỗi thay đổi hạ tầng buộc phải cập nhật và triển khai lại nhiều client. Discovery tách tên dịch vụ khỏi địa chỉ thực tế.

## 2. Service discovery hoạt động thế nào?

Service discovery trả lời câu hỏi: **hiện có endpoint nào cung cấp dịch vụ mà tôi cần gọi?**

Một luồng tổng quát:

1. Service instance khởi động.
2. Instance đăng ký tên dịch vụ, endpoint và metadata vào một registry, hoặc hệ thống hạ tầng tự quan sát workload.
3. Registry hoặc control plane kiểm tra trạng thái instance.
4. Client, load balancer hoặc proxy truy vấn danh sách endpoint.
5. Request được định tuyến đến một endpoint phù hợp.
6. Khi instance dừng hoặc không còn sẵn sàng, endpoint được loại khỏi danh sách có thể nhận traffic.

~~~mermaid
sequenceDiagram
    participant I as Service instance
    participant R as Service registry
    participant C as Client / proxy
    I->>R: Đăng ký service, endpoint, metadata
    loop Kiểm tra trạng thái
        I->>R: Heartbeat / gia hạn lease
        R->>I: Trạng thái lease hoặc health check
    end
    C->>R: Tìm endpoint của service
    R-->>C: Danh sách endpoint hợp lệ
    C->>I: Gửi request
    I-->>C: Response
~~~

Registry có thể là một thành phần riêng, một phần của nền tảng điều phối hoặc được triển khai bằng DNS. Không có một cách duy nhất phù hợp với mọi hệ thống.

### Service registry lưu gì?

Một bản ghi registry thường có các thông tin:

| Thuộc tính | Ý nghĩa |
|---|---|
| Service name | Tên logic, ví dụ `payment-service`. |
| Instance ID | Định danh một lần chạy cụ thể. |
| Host/IP và port | Địa chỉ kết nối đến instance. |
| Protocol | HTTP, gRPC, TCP hoặc giao thức khác. |
| Health/readiness | Instance có đủ điều kiện nhận request không. |
| Zone/region | Vị trí triển khai để định tuyến gần hoặc tuân thủ chính sách. |
| Version | Phiên bản phần mềm hoặc API. |
| Tags/metadata | Vai trò, năng lực, nhóm triển khai hoặc thuộc tính lọc. |
| Lease/expiry | Thời điểm đăng ký cần được gia hạn hoặc hết hiệu lực. |

Metadata nên được giới hạn ở thông tin định tuyến và lựa chọn endpoint. Không nên biến registry thành kho cấu hình tùy ý hoặc nơi chứa bí mật.

## 3. Các mô hình service discovery

### Cấu hình tĩnh

Danh sách địa chỉ được khai báo trong cấu hình:

~~~yaml
services:
  payment-service:
    endpoints:
      - host: 10.0.1.12
        port: 8080
      - host: 10.0.2.18
        port: 8080
~~~

Ưu điểm là đơn giản, dễ hiểu và không cần registry động. Nhược điểm là danh sách phải được cập nhật khi instance thay đổi; cấu hình có thể lỗi thời hoặc khác nhau giữa các client.

Mô hình này phù hợp với hệ thống nhỏ, môi trường thử nghiệm hoặc tập node ít thay đổi. Khi số lượng instance và tần suất thay đổi tăng, việc duy trì thủ công trở nên khó khăn.

### DNS-based discovery

DNS có thể ánh xạ tên dịch vụ sang địa chỉ IP. Client truy vấn tên như `payment.internal.example` và nhận một hoặc nhiều bản ghi A/AAAA. Bản ghi SRV có thể cung cấp thêm port và thông tin dịch vụ.

Ví dụ truy vấn khái niệm:

~~~text
payment.internal.example.  30  IN  A  10.0.1.12
payment.internal.example.  30  IN  A  10.0.2.18
~~~

TTL cho biết thời gian cache được khuyến nghị của bản ghi. TTL ngắn giúp thay đổi endpoint lan truyền nhanh hơn nhưng làm tăng số truy vấn DNS. TTL dài giảm tải DNS nhưng client có thể tiếp tục dùng địa chỉ cũ lâu hơn.

DNS discovery đơn giản và tích hợp rộng, nhưng cần hiểu hành vi cache của resolver, runtime và ứng dụng. Một số client chỉ phân giải DNS một lần khi khởi động; thay đổi TTL không tự buộc các client đó phân giải lại.

### Registry trung tâm

Instance đăng ký vào một kho dùng chung. Client truy vấn registry trực tiếp hoặc nhận danh sách cập nhật từ một agent.

Registry có thể hỗ trợ:

- Đăng ký và hủy đăng ký instance.
- Heartbeat hoặc lease.
- Health status.
- Lọc endpoint theo tag, version, zone hoặc protocol.
- Watch/subscribe để nhận thay đổi.
- Phân quyền ai được đăng ký dịch vụ nào.

Registry trở thành thành phần quan trọng của control plane. Nó cần được triển khai có khả năng chịu lỗi, sao lưu trạng thái cần thiết và giới hạn quyền ghi để tránh một instance giả mạo làm sai danh sách endpoint.

### Client-side discovery

Client truy vấn registry, nhận danh sách endpoint và tự chọn nơi gửi request:

~~~mermaid
flowchart TD
    A["Client cần gọi service"] --> B["Truy vấn registry"]
    B --> C["Nhận danh sách endpoint"]
    C --> D["Chọn endpoint theo policy"]
    D --> E["Gửi request trực tiếp"]
    E --> F{"Request thành công?"}
    F -->|Có| G["Xử lý response"]
    F -->|Không| H["Đánh dấu lỗi tạm thời / chọn endpoint khác"]
    H --> D
~~~

Ưu điểm:

- Client có thể áp dụng load balancing theo latency, vùng hoặc năng lực.
- Không cần một proxy trung gian cho mọi request.
- Client có thể giữ cache endpoint để giảm truy vấn registry.

Hạn chế:

- Mỗi loại client cần thư viện hoặc logic discovery.
- Cache cũ có thể giữ endpoint đã dừng.
- Retry, circuit breaker, timeout và load balancing cần được triển khai nhất quán ở nhiều client.

### Server-side discovery

Client gửi request đến một load balancer hoặc proxy có địa chỉ ổn định. Thành phần này tra cứu endpoint và chuyển tiếp request:

~~~mermaid
flowchart LR
    C["Client"] --> L["Load balancer / proxy"]
    L --> R["Registry / control plane"]
    R --> L
    L --> A["Instance A"]
    L --> B["Instance B"]
    L --> D["Instance C"]
~~~

Ưu điểm là client đơn giản hơn và chính sách định tuyến tập trung. Hạn chế là proxy/load balancer cần được mở rộng và chịu lỗi; nó cũng thêm một bước mạng và có thể trở thành điểm nghẽn nếu thiết kế không phù hợp.

### Service mesh và sidecar

Trong một số kiến trúc, sidecar proxy nằm cạnh workload. Proxy nhận cấu hình endpoint và chính sách định tuyến từ control plane, sau đó xử lý kết nối, cân bằng tải, retry, timeout và telemetry.

Service mesh có thể chuẩn hóa giao tiếp giữa nhiều dịch vụ, nhưng tăng số thành phần vận hành và độ phức tạp. Discovery vẫn cần nguồn dữ liệu đáng tin cậy; proxy không thể tự làm endpoint lỗi thời trở nên khỏe mạnh.

## 4. Đăng ký, heartbeat, health check và lease

Registry cần xác định instance còn hoạt động và có thể nhận traffic hay không. Chỉ nhìn thấy một bản ghi đăng ký chưa đủ để kết luận instance khỏe.

### Đăng ký và hủy đăng ký

Một instance có thể đăng ký khi khởi động và hủy đăng ký trước khi dừng:

1. Khởi tạo cấu hình và kết nối phụ thuộc.
2. Khởi động listener.
3. Hoàn thành startup checks.
4. Đăng ký hoặc chuyển readiness thành sẵn sàng.
5. Nhận request trong thời gian hoạt động.
6. Khi shutdown, chuyển sang không nhận request mới.
7. Hủy đăng ký hoặc chờ lease hết hạn.
8. Hoàn tất request đang xử lý và đóng listener.

Hủy đăng ký trước khi dừng giúp giảm request mới đến instance đang kết thúc. Tuy nhiên, deregistration không thể xóa ngay mọi bản cache ở client hoặc proxy; quá trình drain vẫn cần xử lý request đang bay và endpoint stale.

### Heartbeat

Instance có thể gửi heartbeat định kỳ để chứng minh nó vẫn có thể liên lạc với registry. Nếu registry không nhận heartbeat trong thời hạn, nó có thể đánh dấu instance là nghi ngờ hoặc hết lease.

Heartbeat không chứng minh toàn bộ chức năng ứng dụng hoạt động đúng. Một tiến trình vẫn có thể gửi heartbeat trong khi database phụ thuộc bị lỗi, thread pool cạn hoặc endpoint không xử lý request.

### Liveness, readiness và startup

Ba khái niệm health thường có mục tiêu khác nhau:

- **Liveness:** tiến trình có còn sống và có khả năng tự phục hồi không? Nếu thất bại liên tục, nền tảng có thể khởi động lại instance.
- **Readiness:** instance đã sẵn sàng nhận request chưa? Nếu không, cần loại nó khỏi traffic nhưng chưa chắc phải khởi động lại.
- **Startup:** ứng dụng đã hoàn tất khởi tạo chưa? Kiểm tra này tránh áp dụng liveness quá sớm trong lúc khởi động chậm.

Ví dụ: service vừa khởi động nhưng đang nạp cache có thể chưa readiness, dù tiến trình vẫn sống. Nếu dùng readiness thất bại để liên tục restart, hệ thống có thể không bao giờ hoàn tất khởi động.

Health check nên phản ánh đúng mục tiêu. Không nên để một dependency tạm thời làm liveness fail nếu restart tiến trình không thể sửa dependency đó; điều này có thể tạo vòng lặp restart.

### Lease và TTL

**Lease** là quyền hoặc đăng ký có hiệu lực trong một khoảng thời gian. Instance phải gia hạn trước khi lease hết hạn. Nếu instance chết hoặc mất kết nối, lease cuối cùng sẽ hết hạn và registry có thể loại bản ghi.

Lease giúp tránh bản ghi tồn tại vĩnh viễn sau khi instance chết, nhưng có một giới hạn: một instance chậm hoặc bị cô lập mạng có thể vẫn đang chạy khi registry đã hết lease. Vì vậy, hết lease không chứng minh tiến trình đã dừng; nó chỉ nói rằng registry không còn bằng chứng hợp lệ về quyền tham gia theo thời hạn.

Với tác vụ có thể gây ghi dữ liệu hoặc giữ quyền lãnh đạo, lease nên đi cùng epoch/fencing token ở tài nguyên đích để một instance cũ không tiếp tục ghi sau khi quyền đã chuyển.

### Chu kỳ heartbeat và timeout

Nếu heartbeat quá thường xuyên, hệ thống tạo thêm tải mạng và tải registry. Nếu quá thưa, phát hiện lỗi chậm. Timeout quá ngắn dễ tạo false positive khi mạng chậm; timeout quá dài làm endpoint lỗi tồn tại lâu.

Chọn chu kỳ và timeout dựa trên latency thực tế, mức biến động mạng, thời gian khởi động, quy mô cụm và mục tiêu phục hồi. Có thể dùng backoff hoặc jitter để tránh mọi instance heartbeat cùng lúc.

## 5. Định danh dịch vụ và định danh node

Service discovery cần tên dịch vụ ổn định, còn membership cần định danh chính xác từng thành viên. Hai loại định danh phục vụ hai mục đích.

### Service name

Service name mô tả chức năng logic, ví dụ `catalog-service`. Tên này tồn tại lâu hơn một instance và có thể trỏ đến nhiều endpoint. Client thường phụ thuộc vào tên dịch vụ, không phụ thuộc vào ID của từng instance.

### Instance ID

Instance ID định danh một lần chạy cụ thể. Khi một container bị xóa và tạo lại, instance mới nên có ID mới dù nó cung cấp cùng service name. ID có thể là UUID hoặc mã được nền tảng cấp.

### Node ID

Node ID định danh một thành viên của cụm. Trong cụm lưu trữ hoặc consensus, ID này có thể xuất hiện trong log, cấu hình replication, metadata phân vùng hoặc danh sách bỏ phiếu. Node ID cần có quy tắc duy nhất trong phạm vi cụm.

### Phân biệt định danh

| Định danh | Phạm vi | Ví dụ | Vòng đời |
|---|---|---|---|
| Service name | Chức năng logic | `payment-service` | Thường ổn định lâu dài. |
| Instance ID | Một lần chạy | UUID của container | Thường thay đổi khi instance được tạo lại. |
| Node ID | Thành viên cụm | `storage-node-07` | Có thể ổn định qua restart nếu node được tái gia nhập đúng danh tính. |
| Incarnation/epoch | Thế hệ của node hoặc quyền sở hữu | `epoch=18` | Tăng khi node khởi động lại hoặc quyền được cấp lại theo giao thức. |
| Network address | Địa chỉ liên lạc | `10.0.2.18:8080` | Có thể thay đổi bất cứ lúc nào. |

Không nên dùng IP làm node ID nếu IP có thể được cấp lại. Cũng không nên coi hostname là định danh an toàn nếu hostname có thể trùng hoặc thay đổi. Định danh cần có quy tắc cấp phát và lưu giữ rõ ràng.

### Danh tính ổn định và thế hệ khởi động

Một node có thể giữ Node ID qua lần khởi động lại nhưng phải có incarnation/epoch mới. Điều này giúp các thành viên khác phân biệt thông điệp cũ từ thế hệ trước với thông điệp mới.

Ví dụ:

1. Node `N7` đang chạy với incarnation 12.
2. Node bị mất điện và khởi động lại.
3. Nó tái gia nhập với cùng Node ID `N7` nhưng incarnation 13.
4. Thành viên nhận được incarnation 13 sẽ không để thông điệp trạng thái cũ của incarnation 12 ghi đè trạng thái mới.

Một số giao thức tăng incarnation counter trên node; hệ thống khác dùng term, generation hoặc epoch do control plane cấp. Cơ chế cụ thể tùy giao thức.

### ID tái sử dụng và fencing

Nếu một Node ID được gán cho máy mới trong khi máy cũ vẫn còn chạy do network partition, hai tiến trình có thể cùng tin rằng chúng là node đó. Điều này nguy hiểm với quyền ghi hoặc bỏ phiếu.

Fencing token là một số thế hệ tăng đơn điệu. Tài nguyên đích chỉ chấp nhận thao tác từ token hiện hành hoặc token mới hơn. Khi quyền chuyển từ node cũ sang node mới, thao tác từ token cũ bị từ chối.

Fencing chỉ hiệu quả nếu storage hoặc dịch vụ đích kiểm tra token. Chỉ phát một epoch trong metadata mà không kiểm tra tại nơi ghi không ngăn được node cũ tiếp tục tác động.

## 6. Phát hiện lỗi không giống chứng minh node đã chết

Trong hệ thống phân tán, một node không phản hồi có thể:

- Đã crash hoặc mất điện.
- Bị treo hoặc quá tải.
- Bị pause dài do garbage collection hoặc scheduler.
- Mất đường mạng đến một số node nhưng vẫn hoạt động với node khác.
- Bị firewall hoặc routing chặn.
- Đang xử lý chậm hơn timeout.

Một node khác không thể chỉ dựa vào timeout để biết chắc nguyên nhân. Trong mô hình mạng bất đồng bộ, độ trễ không có giới hạn đã biết; một node chậm có thể trông giống node đã chết.

### Failure detector

Failure detector sử dụng heartbeat, timeout, probe hoặc thống kê thời gian phản hồi để đưa ra phán đoán. Kết quả thường là **suspect (nghi ngờ)** hoặc **unreachable (không liên lạc được)**, không nhất thiết là bằng chứng vật lý rằng node đã dừng.

Một số hệ thống dùng phi accrual failure detector: thay vì chỉ đưa ra alive/dead, nó tính điểm nghi ngờ dựa trên phân phối độ trễ heartbeat. Ứng dụng chọn ngưỡng tùy mức nhạy với false positive và false negative.

### False positive và false negative

- **False positive:** node còn hoạt động nhưng bị đánh dấu lỗi. Hệ thống có thể loại node khỏi traffic, chuyển quyền hoặc tạo bản sao thừa.
- **False negative:** node đã lỗi nhưng hệ thống vẫn coi là khỏe. Request tiếp tục được gửi đến endpoint không hoạt động hoặc cụm chờ quá lâu.

Timeout ngắn giảm thời gian phát hiện nhưng tăng nguy cơ false positive. Timeout dài giảm báo lỗi nhầm nhưng làm phục hồi chậm. Đây là trade-off cần đo bằng dữ liệu vận hành.

### Suspect trước khi loại bỏ

Giao thức membership có thể chuyển node qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> JOINING
    JOINING --> ALIVE: xác minh gia nhập
    ALIVE --> SUSPECT: probe / heartbeat timeout
    SUSPECT --> ALIVE: node phản hồi, tăng incarnation
    SUSPECT --> DEAD: hết thời hạn nghi ngờ
    DEAD --> LEFT: xác nhận rời cụm / loại bỏ
    ALIVE --> LEFT: rời cụm có phối hợp
    LEFT --> [*]
~~~

Trạng thái `SUSPECT` cho phép các node thu thập thêm bằng chứng trước khi thay đổi membership. Node bị nghi ngờ có thể gửi thông điệp refutation với incarnation cao hơn để khẳng định trạng thái mới.

Không phải giao thức nào cũng dùng đúng các tên trạng thái này. Đây là mô hình khái niệm để phân biệt node đang hoạt động, bị nghi ngờ, được xác định không còn tham gia và rời cụm có phối hợp.

## 7. Gossip và membership phân tán

Một registry trung tâm dễ truy vấn nhưng có thể trở thành phụ thuộc quan trọng. Trong cụm lớn, các node có thể trao đổi membership trực tiếp qua gossip.

### Gossip dissemination

Mỗi node định kỳ chọn một số peer và gửi thông tin trạng thái. Peer nhận thông tin mới rồi lan truyền tiếp. Qua nhiều vòng, các node hội tụ về một membership view gần giống nhau.

~~~mermaid
flowchart LR
    A["Node A"] --> B["Node B"]
    A --> C["Node C"]
    B --> D["Node D"]
    C --> D
    D --> E["Node E"]
    E --> A
~~~

Gossip có các đặc điểm:

- Không cần một node duy nhất gửi mọi cập nhật đến toàn cụm.
- Thông tin lan truyền dần, không nhất thiết đồng thời ở mọi node.
- Có thể chịu được một số node hoặc liên kết bị lỗi.
- Chi phí lan truyền thường tăng theo số vòng và kích thước metadata thay vì phải broadcast đầy đủ mọi thay đổi đến tất cả node ngay lập tức.

Đổi lại, các node có thể tạm thời có membership view khác nhau. Ứng dụng không được giả định mọi node đã nhìn thấy cùng một thay đổi tại cùng một thời điểm.

### SWIM ở mức khái niệm

SWIM (Scalable Weakly-consistent Infection-style Process Group Membership Protocol) là một họ giao thức membership dùng probe và gossip:

1. Node chọn một peer để ping trực tiếp.
2. Nếu không nhận phản hồi, nó có thể nhờ một số peer khác ping hộ (indirect probe).
3. Nếu vẫn không liên lạc được, node chuyển peer sang trạng thái suspect.
4. Sau thời gian nghi ngờ, peer có thể bị đánh dấu failed/dead.
5. Membership update được lan truyền bằng gossip.
6. Node bị nghi ngờ có thể refute bằng incarnation number cao hơn.

Mục tiêu là mở rộng phát hiện lỗi và phân phối membership mà không yêu cầu mọi node ping mọi node khác trong mỗi chu kỳ.

SWIM không tự cung cấp consensus cho mọi quyết định dữ liệu. Một membership view được lan truyền bằng gossip có thể đủ cho định tuyến hoặc quan sát, nhưng không tự đủ để quyết định ai có quyền commit một cấu hình consensus mới.

### Incarnation number và cập nhật trạng thái

Giả sử node A nhận thông điệp rằng node B ở trạng thái suspect với incarnation 8. Nếu B đang hoạt động, nó có thể phát thông điệp refutation với incarnation 9. Các node nhận incarnation cao hơn sẽ ưu tiên trạng thái mới theo quy tắc giao thức.

Số thế hệ giúp xử lý thông điệp đến trễ hoặc bị phát lại. Nếu chỉ dùng timestamp từ các máy có đồng hồ không đồng bộ, việc so sánh trạng thái có thể sai do clock skew. Sequence number hoặc epoch do giao thức kiểm soát thường đáng tin cậy hơn.

### Tombstone và xóa thành viên

Khi một thành viên bị loại, hệ thống có thể giữ một tombstone hoặc record trạng thái `LEFT/DEAD` trong một khoảng thời gian để ngăn gossip cũ làm node xuất hiện trở lại. Nếu xóa ngay toàn bộ thông tin, một thông điệp cũ có thể khiến thành viên khác phục hồi bản ghi đã lỗi thời.

Thời gian giữ tombstone cần đủ cho cửa sổ lan truyền và đồng bộ. Sau đó có thể compact hoặc loại bỏ theo quy tắc của giao thức.

## 8. Membership view và consensus configuration

Một membership view là danh sách node mà một thành phần hiện biết. Trong khi đó, **consensus configuration** là tập node được giao thức consensus công nhận để bỏ phiếu và quyết định thứ tự log.

Hai danh sách có thể khác nhau:

- Registry có thể chứa mọi instance HTTP đang phục vụ.
- Gossip membership có thể chứa các peer đang trao đổi trạng thái.
- Consensus configuration chỉ chứa node có quyền tham gia quorum.
- Storage topology có thể chứa node lưu replica hoặc shard với vai trò cụ thể.

Không được tự động thêm mọi endpoint trong registry vào quorum. Việc thay đổi thành viên consensus phải tuân theo giao thức reconfiguration của cụm.

### Quorum và đa số

Trong một cụm consensus kiểu majority quorum, quyết định cần đủ phiếu từ một đa số thành viên theo cấu hình hiện hành. Với N thành viên, đa số là:

\[
quorum = \lfloor N/2 \rfloor + 1
\]

Ví dụ:

| Số thành viên | Số phiếu tối thiểu |
|---:|---:|
| 1 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 6 | 4 |

Một cụm 3 node thường chịu được 1 node lỗi mà vẫn có đa số; cụm 5 node thường chịu được 2 node lỗi. Đây là tính toán cho quorum majority của một cấu hình ổn định; không thay thế phân tích lỗi mạng, cấu hình chuyển tiếp hoặc hỏng đồng thời theo miền lỗi.

### Vì sao thêm hoặc xóa node phải có phối hợp?

Giả sử cụm cũ có các node A, B, C và cụm mới có B, C, D. Nếu một số node dùng quorum cũ còn số khác dùng quorum mới, có thể xuất hiện hai nhóm tin rằng chúng có đủ quyền quyết định. Reconfiguration cần bảo đảm các cấu hình chuyển tiếp có giao nhau theo quy tắc consensus.

### Joint consensus trong Raft

Một cách reconfiguration phổ biến trong Raft là **joint consensus**:

1. Cụm bắt đầu từ cấu hình cũ `C_old`.
2. Ghi cấu hình chuyển tiếp chứa cả `C_old` và `C_new`.
3. Trong giai đoạn joint, quyết định cần đa số của cả cấu hình cũ và cấu hình mới theo quy tắc giao thức.
4. Sau khi cấu hình chuyển tiếp được commit, ghi cấu hình mới `C_new`.
5. Khi cấu hình mới được commit, cụm vận hành theo thành viên mới.

~~~mermaid
flowchart TD
    A["Cấu hình cũ C_old"] --> B["Commit joint configuration"]
    B --> C["Joint: cần quorum của C_old và C_new"]
    C --> D["Commit cấu hình mới C_new"]
    D --> E["Hoạt động theo C_new"]
~~~

Chi tiết reconfiguration phụ thuộc triển khai Raft và giao thức consensus. Không nên tự thay danh sách node trong file cấu hình hoặc registry rồi giả định mọi node tự đồng bộ an toàn.

## 9. Thay đổi thành viên trong một cụm

Thay đổi thành viên có thể là:

- **Scale out:** thêm node để tăng năng lực hoặc khả năng chịu lỗi.
- **Scale in:** loại node để giảm tài nguyên.
- **Replacement:** thay node hỏng bằng node mới.
- **Rolling upgrade:** thay phiên bản từng node theo đợt.
- **Rebalance:** chuyển dữ liệu hoặc shard giữa các node.
- **Role change:** chuyển vai trò leader, follower, voter, learner hoặc replica.

### Thêm node mới

Một quy trình tổng quát:

1. Cấp hạ tầng và danh tính node mới.
2. Xác thực node với control plane hoặc cluster bootstrap.
3. Gán vai trò ban đầu, có thể là learner/non-voting member.
4. Đồng bộ cấu hình và dữ liệu cần thiết.
5. Kiểm tra node đã catch up và đủ khỏe.
6. Thực hiện reconfiguration để node trở thành thành viên chính thức nếu giao thức yêu cầu.
7. Cập nhật service discovery và cho phép traffic phù hợp.

Không nên đưa node vào quorum bỏ phiếu trước khi nó đồng bộ đủ trạng thái. Một node mới chưa có log hoặc dữ liệu cần thiết có thể làm thay đổi quorum mà không tăng khả năng phục vụ thực tế.

### Loại node

1. Đánh dấu node không nhận công việc mới.
2. Chuyển dữ liệu, shard hoặc replica sang node khác nếu cần.
3. Đợi request, job và replication đang chạy hoàn tất hoặc được chuyển giao.
4. Thực hiện thay đổi consensus configuration nếu node là voter.
5. Xác nhận quorum mới vẫn hoạt động.
6. Hủy đăng ký endpoint và thu hồi quyền/danh tính của node.
7. Tắt hạ tầng sau khi không còn vai trò cần thiết.

Nếu node là leader, cần chuyển leadership hoặc để giao thức bầu leader mới theo cách an toàn. Không nên tắt leader trước khi hiểu tác động đến quorum và tiến trình reconfiguration.

### Learner và voter

Một số giao thức cho phép thêm node ở vai trò learner hoặc non-voting member. Node này nhận log hoặc dữ liệu để bắt kịp nhưng chưa tham gia bỏ phiếu. Khi đạt điều kiện catch-up, control plane có thể promote thành voter.

Phân tách hai bước giúp giảm nguy cơ một node mới chưa đồng bộ làm ảnh hưởng quorum. Tên vai trò và điều kiện promote tùy hệ thống.

### Rebalancing dữ liệu

Thêm hoặc xóa node lưu trữ có thể yêu cầu di chuyển partition, shard hoặc replica. Quá trình này tiêu thụ băng thông, CPU và I/O; nếu diễn ra quá nhanh có thể ảnh hưởng traffic đang chạy.

Một chiến lược rebalance cần:

- Giới hạn tốc độ chuyển dữ liệu.
- Duy trì replication factor hoặc số bản sao tối thiểu trong quá trình chuyển.
- Theo dõi tiến độ và lỗi của từng partition.
- Có thể tiếp tục hoặc rollback bước chuyển khi node lỗi.
- Chỉ xóa bản sao cũ sau khi bản sao mới được xác minh.
- Tránh chuyển đồng loạt quá nhiều shard làm quá tải mạng và ổ đĩa.

Membership thay đổi và data placement có liên quan nhưng là hai bước khác nhau. Thêm node vào cụm không tự động có nghĩa dữ liệu đã được phân phối cân bằng sang node đó.

## 10. Cập nhật service discovery khi triển khai và shutdown

Một triển khai rolling update có thể chạy phiên bản cũ và mới cùng lúc. Discovery và routing cần xử lý giai đoạn chuyển tiếp:

1. Khởi chạy instance mới.
2. Chờ startup hoàn tất.
3. Chạy readiness check.
4. Đưa endpoint mới vào registry hoặc cập nhật routing.
5. Chuyển dần traffic theo chính sách.
6. Đánh dấu instance cũ không còn nhận request mới.
7. Drain request đang chạy và kết thúc background job an toàn.
8. Hủy đăng ký instance cũ.
9. Dừng tiến trình cũ.

### Connection draining

Loại endpoint khỏi danh sách không làm các kết nối đang mở biến mất ngay. Proxy có thể giữ connection pool, HTTP keep-alive hoặc stream đang hoạt động. Instance cần có thời gian drain và giới hạn shutdown hợp lý.

Nếu dừng ngay listener, request đang xử lý có thể bị ngắt. Nếu chờ vô hạn, triển khai có thể bị treo bởi một request không kết thúc. Cần deadline, timeout và cơ chế hủy công việc có kiểm soát.

### Endpoint stale

Client có thể giữ danh sách endpoint cũ trong cache. Khi request đến endpoint đã dừng:

- Dùng timeout hữu hạn.
- Đánh dấu endpoint lỗi tạm thời và làm mới discovery.
- Retry sang endpoint khác nếu thao tác có thể retry an toàn.
- Áp dụng circuit breaker để tránh liên tục gọi endpoint lỗi.
- Không retry vô hạn hoặc retry đồng loạt không có backoff.

Đối với thao tác ghi, retry có thể tạo tác dụng phụ trùng nếu server đã xử lý nhưng response mất. Cần idempotency key hoặc hợp đồng retry rõ ràng; discovery không tự giải quyết vấn đề này.

## 11. Ví dụ: đăng ký service và định tuyến

Một bản ghi service có thể được biểu diễn khái niệm như sau:

~~~json
{
  "service": "catalog-service",
  "instance_id": "inst-7f2a",
  "node_id": "node-12",
  "endpoint": {
    "scheme": "https",
    "host": "10.0.4.12",
    "port": 8443
  },
  "zone": "zone-b",
  "version": "v3",
  "readiness": "READY",
  "incarnation": 9,
  "lease_seconds": 30
}
~~~

Đây là ví dụ dữ liệu minh họa, không phải schema bắt buộc của một registry cụ thể.

Client muốn gọi catalog có thể:

1. Tra cứu `catalog-service`.
2. Lọc endpoint có readiness phù hợp.
3. Ưu tiên endpoint cùng zone nếu chính sách cho phép.
4. Chọn một endpoint theo round-robin, weighted round-robin, least-connections hoặc latency-aware policy.
5. Gửi request với timeout.
6. Nếu lỗi kết nối, làm mới endpoint và thử endpoint khác theo chính sách retry.

### Lựa chọn endpoint

| Chính sách | Cách hoạt động | Điểm cần cân nhắc |
|---|---|---|
| Round robin | Chọn lần lượt các endpoint. | Đơn giản; không xét năng lực hoặc latency. |
| Weighted round robin | Endpoint có trọng số cao nhận nhiều request hơn. | Cần cập nhật trọng số khi năng lực thay đổi. |
| Least connections | Ưu tiên endpoint có ít kết nối đang mở. | Cần số liệu kết nối đủ chính xác. |
| Latency-aware | Ưu tiên endpoint có độ trễ thấp. | Dễ dao động nếu đo ngắn hạn và phản ứng quá nhanh. |
| Locality-aware | Ưu tiên zone/region gần client hoặc dữ liệu. | Cần fallback khi zone cục bộ không còn endpoint khỏe. |

Không có thuật toán cân bằng tải tốt nhất cho mọi workload. Ví dụ, request ngắn và đồng đều có thể dùng round robin; request dài hoặc chi phí không đồng đều có thể cần least-connections hoặc thông tin tải.

## 12. Bảo mật danh tính và registry

Service discovery là một phần của control plane và có thể ảnh hưởng đến nơi dữ liệu nhạy cảm được gửi. Nếu kẻ tấn công có thể đăng ký endpoint giả hoặc sửa metadata, client có thể bị chuyển hướng đến dịch vụ độc hại.

Các nguyên tắc bảo vệ:

- Chỉ workload hoặc node đã xác thực mới được đăng ký.
- Phân quyền theo service name, tenant và vai trò.
- Dùng TLS để bảo vệ kết nối registry và các kênh điều khiển.
- Dùng mTLS hoặc workload identity để xác thực service-to-service khi phù hợp.
- Không dùng IP hoặc hostname làm bằng chứng duy nhất về danh tính.
- Bảo vệ khóa/certificate và có quy trình cấp mới, thu hồi, xoay vòng.
- Ghi audit cho thao tác thêm/xóa node, thay đổi role và sửa endpoint.
- Giới hạn ai có thể thay đổi consensus configuration.
- Kiểm tra metadata đầu vào; không cho phép endpoint tùy ý trỏ vào mạng nội bộ nhạy cảm.

Danh tính của node cần tách khỏi địa chỉ mạng. Một node có thể đổi IP nhưng vẫn là cùng thành viên; một địa chỉ IP có thể được tái sử dụng bởi workload khác. Certificate hoặc credential gắn với danh tính workload có thể giúp xác thực chủ thể, nhưng vẫn cần kiểm tra quyền tham gia cụm.

### Bootstrap trust

Khi node mới chưa có credential, hệ thống cần một quy trình bootstrap an toàn để cấp danh tính ban đầu. Ví dụ, control plane cấp token dùng một lần hoặc xác minh thông qua hạ tầng tin cậy, sau đó cấp certificate ngắn hạn. Không nên dùng một secret dùng chung lâu dài cho mọi node nếu có thể cấp danh tính riêng.

Khi loại node, cần thu hồi hoặc làm hết hiệu lực credential theo chính sách. Chỉ xóa bản ghi khỏi registry không ngăn node cũ tiếp tục gọi các dịch vụ khác nếu credential của nó vẫn hợp lệ.

## 13. Các tình huống lỗi thường gặp

### Registry không truy cập được

Client có thể tiếp tục dùng cache endpoint trong một khoảng thời gian nếu chính sách cho phép. Nhưng endpoint mới sẽ không được phát hiện và endpoint cũ có thể không còn hợp lệ. Registry cần được triển khai có khả năng chịu lỗi; client cần timeout, cache có giới hạn và cơ chế fallback rõ ràng.

### Instance chết nhưng chưa hết TTL

Endpoint lỗi vẫn có thể nằm trong registry cho đến khi health check hoặc lease phát hiện. Client có thể gặp lỗi kết nối. TTL quá dài làm phát hiện chậm; quá ngắn dễ loại nhầm instance khi mạng chậm.

### Network partition

Hai nhóm node có thể không liên lạc được với nhau và hình thành membership view khác nhau. Gossip có thể hội tụ khi mạng phục hồi, nhưng không nên dùng membership view tạm thời làm quyền ghi độc quyền nếu chưa có consensus hoặc fencing.

### Node cũ quay lại sau khi bị loại

Node có thể giữ trạng thái hoặc log cũ. Khi tái gia nhập, nó phải xác minh incarnation/epoch, đồng bộ dữ liệu và tuân theo quy trình catch-up. Không nên tự động cho node cũ trở lại làm voter hoặc leader chỉ vì hostname và Node ID khớp.

### Hai node dùng cùng Node ID

Trùng định danh có thể làm log, membership và quyền sở hữu dữ liệu bị nhầm lẫn. Registry hoặc control plane cần ràng buộc duy nhất, xác thực credential và từ chối node mới nếu danh tính đã được cấp cho một chủ thể khác mà chưa có quy trình thay thế.

### Thay đổi quorum quá sớm

Thêm node chưa catch up hoặc xóa nhiều voter cùng lúc có thể khiến cụm không còn đa số. Cần thay đổi từng bước theo giao thức, xác minh trạng thái và giữ đủ quorum trong suốt quá trình.

### DNS cache hoặc client cache lỗi thời

Client có thể tiếp tục gọi IP cũ sau khi DNS hoặc registry đã cập nhật. Cần giới hạn cache, hỗ trợ refresh và xử lý lỗi kết nối. TTL chỉ là một phần của chính sách; runtime và thư viện client có thể có cache riêng.

## 14. Quan sát và vận hành membership

Để vận hành discovery và membership, cần theo dõi cả trạng thái dịch vụ lẫn trạng thái cụm.

Metric và sự kiện hữu ích:

- Số endpoint đăng ký theo service, zone và version.
- Số instance `READY`, `NOT_READY`, `SUSPECT` và `DEAD`.
- Tuổi heartbeat gần nhất và số lần lease gia hạn thất bại.
- Thời gian từ khi instance khởi động đến khi readiness thành công.
- Số request đến endpoint đã stale và tỷ lệ lỗi kết nối.
- Tỷ lệ cache hit/miss của discovery.
- Độ trễ lan truyền membership update.
- Số lần node bị nghi ngờ rồi phục hồi (false suspicion).
- Số lần leader election, quorum loss và reconfiguration.
- Tiến độ catch-up và rebalance của từng node.
- Tuổi tombstone và số bản ghi membership chưa hội tụ.

Log nên có service name, instance ID, node ID, incarnation/epoch, zone, phiên bản và correlation ID. Không ghi credential, token bootstrap hoặc private key vào log.

Các cảnh báo cần chú ý:

- Nhiều endpoint của cùng dịch vụ đồng thời mất readiness.
- Registry có số endpoint giảm đột ngột.
- Heartbeat timeout tăng trên một zone.
- Node liên tục chuyển giữa `ALIVE` và `SUSPECT`.
- Membership view không hội tụ sau thời gian dự kiến.
- Quorum tiến sát ngưỡng tối thiểu.
- Rebalance kéo dài hoặc replication lag tăng.
- Node cũ vẫn gửi request sau khi đã bị loại.

## 15. Quy trình xử lý một thay đổi thành viên

Khi cần thay một node trong cụm lưu trữ, có thể dùng checklist sau:

1. **Xác định vai trò:** node là service endpoint, replica, learner, voter hay leader?
2. **Kiểm tra sức khỏe cụm:** quorum hiện tại có đủ không? Có node nào đang lỗi hoặc catch-up không?
3. **Cấp danh tính mới:** tạo Node ID/Instance ID phù hợp và credential riêng.
4. **Gia nhập:** xác thực node, thêm vào membership theo giao thức và cấp vai trò ban đầu.
5. **Đồng bộ:** để node mới nhận cấu hình, log, dữ liệu hoặc shard cần thiết.
6. **Xác minh:** kiểm tra readiness, replication lag, catch-up và khả năng phục vụ.
7. **Promote:** chỉ chuyển thành voter hoặc nhận vai trò chính thức khi đủ điều kiện.
8. **Drain node cũ:** dừng nhận công việc mới, chuyển request và dữ liệu đang xử lý.
9. **Reconfigure:** loại node cũ khỏi consensus configuration theo đúng thủ tục.
10. **Thu hồi:** hủy đăng ký, thu hồi credential và giải phóng hạ tầng sau khi xác minh.
11. **Theo dõi:** kiểm tra quorum, error rate, latency và replication sau thay đổi.

Không phải mọi service stateless cần quy trình consensus membership. Với một nhóm HTTP instance không giữ trạng thái, có thể chỉ cần readiness, registry và load balancing. Với cụm lưu trữ hoặc consensus, thay đổi membership ảnh hưởng quorum và dữ liệu nên cần quy trình chặt chẽ hơn.

## 16. Tự kiểm tra mức độ hiểu

1. Service name khác instance ID và Node ID ở điểm nào?
2. Vì sao địa chỉ IP không phải lúc nào cũng là định danh node phù hợp?
3. Service discovery trả lời câu hỏi gì? Membership trả lời câu hỏi gì?
4. Client-side discovery khác server-side discovery ra sao?
5. DNS TTL ngắn và dài có những trade-off nào?
6. Heartbeat có chứng minh instance sẵn sàng nhận request không?
7. Phân biệt liveness, readiness và startup check.
8. Vì sao timeout không chứng minh node đã chết?
9. False positive có thể gây hậu quả gì khi node bị đánh dấu lỗi nhầm?
10. Gossip giúp membership lan truyền như thế nào? Vì sao các node có thể tạm thời có view khác nhau?
11. Incarnation number giúp xử lý thông điệp cũ ra sao?
12. Vì sao membership view không tự động là consensus configuration?
13. Quorum majority của cụm 5 node cần bao nhiêu phiếu?
14. Joint consensus giúp thay đổi cấu hình Raft an toàn như thế nào?
15. Vì sao node mới thường cần catch up trước khi trở thành voter?
16. Connection draining giải quyết vấn đề gì khi scale in hoặc rolling update?
17. Vì sao cần fencing token khi node cũ có thể tiếp tục chạy sau network partition?
18. Khi registry không truy cập được, client có thể sử dụng cache trong điều kiện nào?

Nếu có thể giải thích cách tên dịch vụ ánh xạ tới endpoint, cách định danh node qua nhiều lần khởi động, cách phát hiện lỗi trong mạng không đáng tin cậy và cách thay đổi quorum theo giao thức, bạn đã nắm được nền tảng để vận hành membership và service discovery trong hệ thống phân tán.

## Kết luận

Service discovery tách tên dịch vụ logic khỏi endpoint động, giúp client và proxy tìm instance phù hợp khi hệ thống mở rộng, triển khai hoặc phục hồi. Registry, DNS, client-side discovery, server-side discovery và service mesh là những cách triển khai khác nhau; mỗi cách có trade-off về cache, độ trễ, khả năng chịu lỗi và độ phức tạp.

Membership quản lý node tham gia một cụm và vai trò của chúng. Định danh node cần phân biệt với instance ID và địa chỉ mạng; incarnation, epoch và fencing giúp phân biệt thế hệ cũ với quyền sở hữu mới. Heartbeat và timeout chỉ tạo ra phán đoán về lỗi, còn gossip giúp membership hội tụ dần. Với cụm consensus, thay đổi voter phải theo quy trình reconfiguration có phối hợp, bảo vệ quorum và đồng bộ dữ liệu. Khi vận hành, cần kết hợp readiness, draining, catch-up, bảo mật danh tính và quan sát để thay đổi thành viên mà không làm gián đoạn hoặc chia tách cụm.
