# Mạng và lưu lượng

## Phát hiện dịch vụ và cập nhật danh sách bản sao

Trong một hệ thống có nhiều instance, ứng dụng cần biết địa chỉ nào đang có thể nhận request. Địa chỉ của một instance có thể thay đổi khi container được tạo lại, máy chủ được thay thế, workload mở rộng hoặc một vùng triển khai gặp sự cố. Nếu client giữ cố định một danh sách địa chỉ cũ, request có thể đi đến instance đã dừng hoặc bỏ qua instance mới.

**Service discovery** (phát hiện dịch vụ) giải quyết vấn đề này bằng cách tìm các endpoint hiện có của một dịch vụ theo tên hoặc định danh logic. Hệ thống cập nhật danh sách bản sao khi instance được thêm, trở nên sẵn sàng, mất khả năng phục vụ hoặc bị gỡ bỏ. Client, proxy hoặc load balancer sử dụng danh sách đó để định tuyến request đến endpoint phù hợp.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, service discovery là một phần của quản lý mạng và lưu lượng trong quá trình triển khai. Rollout chỉ an toàn khi các bản sao mới được đưa vào danh sách nhận traffic sau khi sẵn sàng và các bản sao cũ được loại khỏi danh sách theo trình tự cho phép hoàn tất request đang chạy.

### 1. Service, instance và endpoint

Ba khái niệm cần được phân biệt:

- **Service:** chức năng logic mà client muốn sử dụng, ví dụ `orders-api`, `payment-service` hoặc `inventory`. Client gọi service theo tên ổn định thay vì phải biết từng máy chủ.
- **Instance/replica:** một bản chạy cụ thể của service. Một service có thể có một hoặc nhiều instance cùng lúc.
- **Endpoint:** thông tin định tuyến đến một instance, thường gồm địa chỉ IP hoặc hostname, port và giao thức; có thể kèm zone, phiên bản, trọng số hoặc metadata khác.

Ví dụ, service `orders-api` có thể có ba replica:

| Service | Replica | Endpoint ví dụ | Trạng thái |
|---|---|---|---|
| `orders-api` | `orders-7f9a` | `10.20.1.14:8080` | Ready |
| `orders-api` | `orders-82bd` | `10.20.2.19:8080` | Ready |
| `orders-api` | `orders-a31c` | `10.20.3.11:8080` | Starting |

Trong ví dụ, client chỉ nên nhận hai endpoint Ready. Replica đang Starting có thể đã có địa chỉ mạng nhưng chưa hoàn tất khởi tạo và chưa nên nhận request nghiệp vụ.

Endpoint không nhất thiết là IP cố định. Nó có thể là hostname DNS, địa chỉ ảo của service, socket nội bộ hoặc một định danh do proxy quản lý. Điều quan trọng là client có một cách tra cứu nhất quán và nhận được tập endpoint phù hợp với trạng thái hiện tại.

### 2. Service discovery giải quyết những vấn đề nào?

Service discovery giúp hệ thống thích ứng với môi trường có instance thay đổi thường xuyên:

- **Địa chỉ động:** container hoặc máy ảo có thể nhận IP mới sau khi khởi động lại.
- **Mở rộng và thu hẹp:** khi autoscaler thêm hoặc xóa replica, danh sách endpoint cần được cập nhật.
- **Triển khai phiên bản mới:** replica mới được thêm vào sau khi readiness đạt; replica cũ được gỡ khi đã drain traffic.
- **Khả năng phục hồi:** instance lỗi hoặc không còn khỏe được loại khỏi tập endpoint để client không tiếp tục gửi request đến đó.
- **Phân phối tải:** client hoặc load balancer chọn một endpoint trong tập bản sao theo thuật toán phù hợp.
- **Định tuyến theo vùng hoặc phiên bản:** hệ thống có thể ưu tiên endpoint gần client, cùng zone hoặc thuộc nhóm phiên bản được phép nhận traffic.

Nếu không có discovery hoặc cơ chế cập nhật endpoint tương đương, nhóm vận hành phải sửa địa chỉ thủ công ở nhiều client. Cách làm này dễ tạo cấu hình không nhất quán, làm chậm rollout và khiến một endpoint cũ tiếp tục nhận request sau khi instance đã bị xóa.

### 3. Các thành phần trong kiến trúc service discovery

Một kiến trúc discovery thường có các thành phần sau:

1. **Service instance:** tiến trình hoặc workload cung cấp chức năng.
2. **Registration mechanism:** cơ chế đăng ký instance với hệ thống discovery, có thể do instance tự đăng ký hoặc do nền tảng quan sát workload.
3. **Service registry/control plane:** lưu thông tin service và các endpoint cùng trạng thái, metadata, lease hoặc thời hạn đăng ký.
4. **Health/readiness signal:** nguồn thông tin cho biết instance đã sẵn sàng nhận traffic hay không.
5. **Discovery interface:** API, DNS hoặc watch/stream để client hay proxy lấy danh sách endpoint.
6. **Load balancer/client:** chọn endpoint và gửi request theo chính sách định tuyến.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Instance khởi động"] --> B["Đăng ký hoặc được nền tảng phát hiện"]
    B --> C["Registry lưu endpoint và metadata"]
    C --> D["Health/readiness được cập nhật"]
    D --> E["Discovery API hoặc DNS cung cấp endpoint"]
    E --> F["Client / proxy / load balancer"]
    F --> G["Chọn replica và gửi request"]
    H["Instance lỗi, shutdown hoặc bị xóa"] --> I["Deregister hoặc hết lease"]
    I --> C
~~~

Registry là nguồn thông tin về các endpoint đã biết; readiness và health signal quyết định endpoint nào được xem là có thể phục vụ. Hai khái niệm liên quan nhưng không giống nhau: một instance có thể đã đăng ký nhưng vẫn đang khởi động, và một record còn tồn tại không bảo đảm instance vẫn khỏe.

### 4. Hai mô hình tìm kiếm endpoint

Có hai mô hình phổ biến. Chúng khác nhau ở nơi thực hiện việc chọn replica.

**Client-side discovery:** client truy vấn registry hoặc DNS để lấy danh sách endpoint, sau đó tự chọn một replica và gửi request trực tiếp.

Ưu điểm:

- Client có thể áp dụng chính sách chọn endpoint như round-robin, weighted routing hoặc ưu tiên zone gần.
- Không cần một load balancer trung tâm cho mọi request.
- Client có thể tận dụng connection pool và giữ kết nối đến các endpoint đã chọn.

Điểm cần kiểm soát:

- Mỗi client cần thư viện hoặc logic discovery và load balancing phù hợp.
- Cache endpoint có thể cũ; client phải xử lý connection failure và cập nhật danh sách.
- Các ngôn ngữ hoặc phiên bản client khác nhau có thể hành xử không nhất quán.

**Server-side discovery:** client gửi request đến một địa chỉ ổn định như load balancer, gateway hoặc proxy. Thành phần trung gian tra cứu danh sách replica và chọn endpoint đích.

Ưu điểm:

- Client đơn giản hơn vì chỉ cần biết địa chỉ của load balancer hoặc gateway.
- Chính sách routing, health filtering và phân phối tải có thể tập trung.
- Có thể thay đổi tập backend mà không yêu cầu cập nhật từng client.

Điểm cần kiểm soát:

- Load balancer hoặc proxy trở thành thành phần quan trọng cần có khả năng mở rộng và dự phòng.
- Cần bảo đảm control plane cập nhật backend kịp thời.
- Đường đi qua proxy có thể thêm một bước mạng và một điểm cần quan sát.

| Tiêu chí | Client-side discovery | Server-side discovery |
|---|---|---|
| Nơi chọn replica | Trong client | Load balancer, gateway hoặc proxy |
| Địa chỉ client sử dụng | Tên service hoặc registry | Địa chỉ ổn định của LB/gateway |
| Logic discovery | Phân tán ở client | Tập trung ở tầng định tuyến |
| Cập nhật endpoint | Client refresh danh sách hoặc nhận sự kiện | Proxy/LB cập nhật backend |
| Phù hợp | Hệ thống có client được kiểm soát và thư viện discovery thống nhất | Hệ thống cần client đơn giản hoặc chính sách routing tập trung |

Hai mô hình có thể cùng xuất hiện. Ví dụ, client tìm gateway bằng DNS, sau đó gateway dùng registry để tìm replica của service đích.

### 5. Registry và các cách đăng ký instance

Registry lưu tập endpoint của từng service cùng metadata cần thiết để định tuyến. Một record có thể chứa:

- Tên service và định danh instance.
- IP/hostname, port và giao thức.
- Trạng thái đăng ký, readiness hoặc health.
- Zone, region, cluster hoặc network locality.
- Phiên bản ứng dụng, release hoặc nhóm canary.
- Trọng số hoặc giới hạn kết nối nếu load balancer sử dụng.
- Thời điểm đăng ký, heartbeat gần nhất và thời hạn lease.

Có hai cách phổ biến để đăng ký:

**Self-registration:** instance tự gọi API registry khi khởi động, cập nhật heartbeat và deregister khi dừng. Cách này cần cấp credential và quyền registry cho ứng dụng; instance phải xử lý lỗi đăng ký, retry và thu hồi record.

**Platform-managed registration:** nền tảng hoặc controller quan sát trạng thái workload rồi cập nhật endpoint. Instance không cần biết registry cụ thể; control plane quản lý vòng đời record. Ví dụ, Kubernetes Service và EndpointSlice được controller cập nhật dựa trên Pod và điều kiện readiness.

Việc lựa chọn phụ thuộc vào nền tảng. Trong môi trường có orchestrator, platform-managed registration thường giảm logic phải nhúng vào ứng dụng. Với hệ thống máy ảo hoặc dịch vụ độc lập, self-registration hoặc agent có thể phù hợp.

Không nên cho phép mọi instance tùy ý đăng ký endpoint vào service bất kỳ. Registry cần xác thực danh tính, giới hạn quyền theo service/namespace và kiểm tra metadata để tránh endpoint giả mạo hoặc ghi đè record của dịch vụ khác.

### 6. DNS-based service discovery

DNS là một cách phổ biến để ánh xạ tên service sang địa chỉ mạng. Client gọi hostname ổn định, resolver trả về một hoặc nhiều địa chỉ dựa trên record DNS.

Ví dụ:

~~~text
orders-api.internal.example
    -> 10.20.1.14
    -> 10.20.2.19
    -> 10.20.3.11
~~~

DNS-based discovery có ưu điểm là dễ tích hợp với nhiều ngôn ngữ và công cụ mạng. Client không cần biết registry API riêng. DNS cũng có thể cung cấp record SRV để mô tả tên đích, port và priority/weight trong các môi trường hỗ trợ.

Tuy nhiên, DNS có cache ở nhiều lớp: resolver, hệ điều hành, runtime và thư viện client. TTL cho biết thời gian cache được khuyến nghị, nhưng không bảo đảm mọi client sẽ bỏ cache đúng thời điểm. Một client có thể giữ connection pool lâu hơn TTL DNS và tiếp tục gửi request qua kết nối cũ.

Khi dùng DNS discovery, cần:

- Chọn TTL phù hợp với tốc độ thay đổi endpoint và tải của DNS.
- Kiểm tra cách runtime xử lý DNS cache và connection pool.
- Có timeout và retry hợp lý khi địa chỉ cũ không còn hoạt động.
- Tránh TTL quá thấp gây tải truy vấn lớn hoặc TTL quá cao làm endpoint cũ tồn tại lâu.
- Xác minh record A/AAAA/SRV phản ánh đúng service và port.
- Hiểu rõ hành vi khi DNS trả về nhiều địa chỉ và cách client chọn địa chỉ.

DNS thường phù hợp để công bố địa chỉ service ổn định hoặc tập endpoint tương đối đơn giản. Khi cần lọc readiness, metadata phong phú, watch thay đổi theo thời gian thực hoặc routing theo phiên bản, registry/API hay service mesh có thể phù hợp hơn.

### 7. Cập nhật endpoint khi instance thay đổi trạng thái

Danh sách replica phải phản ánh vòng đời thực tế của instance. Một quy trình cơ bản gồm:

1. **Tạo instance:** orchestrator hoặc automation tạo workload mới.
2. **Khởi tạo:** instance nạp cấu hình, khởi động listener và chuẩn bị dependency.
3. **Đăng ký:** instance hoặc controller tạo record endpoint.
4. **Kiểm tra readiness:** health signal xác nhận instance có thể nhận request.
5. **Đưa vào tập phục vụ:** discovery hoặc load balancer công bố endpoint cho client.
6. **Theo dõi:** heartbeat và health check cập nhật trạng thái.
7. **Dừng phục vụ:** khi shutdown, instance chuyển sang not-ready hoặc draining để ngừng nhận request mới.
8. **Deregister:** endpoint bị loại khỏi tập phục vụ; record được xóa hoặc hết lease.
9. **Kết thúc:** instance hoàn tất request đang xử lý, đóng kết nối và dừng.

Trình tự deregister và drain cần được thiết kế theo hành vi của nền tảng. Thông thường, instance phải ngừng nhận request mới trước khi tiến trình kết thúc. Nếu xóa record quá muộn, client có thể tiếp tục chọn endpoint đã chết; nếu xóa quá sớm mà không có thời gian drain, request đang xử lý có thể bị ngắt.

Một trạng thái đăng ký có thể được biểu diễn như sau:

| Trạng thái | Có trong registry? | Được nhận traffic mới? | Hành động |
|---|---|---|---|
| Starting | Có thể có record | Không | Chờ readiness |
| Ready | Có | Có | Phục vụ request |
| Unready | Có thể giữ record để quan sát | Không | Kiểm tra nguyên nhân và chờ phục hồi |
| Draining | Có thể giữ record với trạng thái loại khỏi routing | Không | Hoàn tất request đang chạy |
| Deregistered | Không còn trong tập endpoint phục vụ | Không | Kết thúc vòng đời instance |

### 8. Heartbeat, lease và phát hiện instance mất kết nối

Với self-registration, registry cần biết record còn hiệu lực hay không. Một instance có thể crash, mất mạng hoặc bị kill mà không kịp gửi lệnh deregister. Heartbeat hoặc lease giúp phát hiện các trường hợp này.

**Heartbeat** là tín hiệu định kỳ cho biết instance vẫn hoạt động. Registry ghi nhận thời điểm heartbeat gần nhất; nếu không nhận tín hiệu trong một khoảng thời gian, record có thể bị đánh dấu unhealthy hoặc hết hạn.

**Lease/TTL** là thời hạn mà record được xem là còn hiệu lực. Instance phải gia hạn lease trước khi hết hạn. Nếu không gia hạn, registry tự động loại record hoặc chuyển nó sang trạng thái expired theo chính sách.

Ví dụ, một service có lease 30 giây và heartbeat mỗi 10 giây. Nếu instance bị mất kết nối, registry có thể loại record sau khi lease hết hạn. Các con số chỉ minh họa; cần chọn theo độ trễ mạng, tần suất cập nhật và mục tiêu phát hiện lỗi.

Heartbeat không đồng nghĩa với health check. Một tiến trình có thể gửi heartbeat đều đặn nhưng không xử lý request được vì thread pool bị treo hoặc database không truy cập được. Nên kết hợp:

- **Liveness:** tiến trình còn tiến triển hay không.
- **Readiness:** instance có thể nhận request mới hay không.
- **Heartbeat/lease:** record có còn được instance hoặc agent duy trì hay không.
- **Active health check:** probe từ registry, proxy hoặc load balancer kiểm tra endpoint.
- **Passive health check:** quan sát lỗi thực tế, timeout và response từ traffic đang chạy.

Khi mất liên lạc tạm thời, không nên loại endpoint chỉ sau một heartbeat bị trễ nếu điều đó gây dao động. Có thể dùng ngưỡng nhiều lần thất bại, thời gian grace và cơ chế phục hồi. Tuy nhiên, thời gian chờ quá dài làm endpoint chết tồn tại lâu trong danh sách.

### 9. Readiness và health filtering

Một endpoint chỉ nên nhận traffic khi instance đáp ứng điều kiện phục vụ. Registry hoặc load balancer cần biết trạng thái readiness, không chỉ biết instance đã được tạo.

Các tín hiệu thường được dùng:

- Startup đã hoàn tất.
- Readiness probe thành công.
- Instance không trong quá trình shutdown hoặc bảo trì.
- Endpoint có port và giao thức hợp lệ.
- Instance thuộc đúng service, môi trường và nhóm routing.
- Không vượt giới hạn kết nối hoặc trạng thái circuit breaker ở tầng proxy.

Readiness thường mang ý nghĩa theo thời điểm. Một instance đang ready có thể trở thành unready nếu dependency bắt buộc mất kết nối, bộ nhớ cạn hoặc ứng dụng bước vào giai đoạn drain. Hệ thống discovery cần cập nhật trạng thái đủ nhanh để client không tiếp tục gửi request mới đến endpoint đó.

Không nên đưa mọi lỗi dependency vào readiness. Nếu một dịch vụ tùy chọn bị lỗi nhưng ứng dụng vẫn phục vụ chức năng cốt lõi, có thể giữ endpoint ready và phát trạng thái degraded riêng. Quy tắc lọc endpoint phải dựa trên hợp đồng phục vụ của service.

### 10. Kubernetes Service và EndpointSlice

Trong Kubernetes, Service cung cấp một địa chỉ ổn định cho một nhóm Pod được chọn bằng label selector. Client gọi Service thay vì lưu IP từng Pod. Control plane duy trì danh sách endpoint tương ứng và cập nhật khi Pod được tạo, xóa hoặc thay đổi điều kiện.

Các khái niệm chính:

- **Service:** định nghĩa cách truy cập một nhóm Pod và cung cấp địa chỉ/virtual IP ổn định trong cluster (tùy loại Service).
- **Selector:** xác định Pod thuộc service dựa trên label.
- **EndpointSlice:** lưu các endpoint backend theo từng lát, giúp quản lý tập endpoint có quy mô lớn hiệu quả hơn.
- **Readiness condition:** ảnh hưởng đến việc endpoint có được xem là sẵn sàng để nhận traffic hay không.
- **kube-proxy hoặc data plane tương đương:** lập trình đường đi để traffic đến Service được chuyển tới endpoint phù hợp.

Ví dụ manifest khái niệm:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Service này chọn các Pod có label `app: orders-api` và chuyển traffic từ port 80 đến port 8080 của Pod. EndpointSlice controller theo dõi các Pod phù hợp và cập nhật danh sách endpoint. Trong tình huống thông thường, nhóm không cần tự sửa EndpointSlice để thêm hoặc xóa Pod.

Một số điểm cần nhớ:

- Pod IP có thể thay đổi khi Pod được tạo lại; client nên dùng Service DNS hoặc cơ chế discovery được thiết kế.
- Pod chưa Ready thường không được đưa vào tập endpoint phục vụ thông thường.
- `publishNotReadyAddresses` thay đổi hành vi công bố endpoint chưa ready và chỉ nên bật khi workload thực sự cần, ví dụ một số hệ thống peer discovery.
- Headless Service không cấp ClusterIP; DNS có thể trả về địa chỉ Pod để client tự chọn endpoint.
- Readiness probe và điều kiện Pod Ready cần phản ánh đúng khả năng nhận traffic.
- EndpointSlice là API do control plane quản lý; chỉnh sửa trực tiếp có thể bị controller ghi đè hoặc tạo trạng thái khó hiểu.

### 11. Cập nhật danh sách endpoint trong quá trình rollout

Trong rolling deployment, phiên bản cũ và mới có thể chạy đồng thời. Discovery cần đưa từng replica mới vào tập phục vụ khi nó ready và loại replica cũ khi chúng bắt đầu drain.

Ví dụ một service có ba replica phiên bản 1.8.0. Khi rollout 1.9.0:

1. Tạo replica mới với phiên bản 1.9.0.
2. Chờ startup và readiness đạt.
3. Thêm endpoint mới vào tập phục vụ.
4. Giữ replica 1.8.0 trong tập phục vụ trong khi replica mới được xác minh.
5. Khi đủ điều kiện, chuyển replica cũ sang unready/draining.
6. Ngừng gửi request mới đến endpoint cũ và chờ request đang chạy hoàn tất.
7. Deregister endpoint cũ rồi kết thúc instance.
8. Lặp lại cho đến khi toàn bộ replica đạt phiên bản mục tiêu.

Luồng:

~~~mermaid
sequenceDiagram
    participant Orchestrator
    participant Registry as Registry / Endpoint Controller
    participant LB as Load Balancer
    participant Old as Replica phiên bản cũ
    participant New as Replica phiên bản mới
    Orchestrator->>New: Tạo instance
    New->>Registry: Đăng ký / được phát hiện
    New->>Registry: Readiness = Ready
    Registry-->>LB: Công bố endpoint mới
    LB->>New: Gửi traffic mới
    Orchestrator->>Old: Bắt đầu drain
    Old->>Registry: Readiness = NotReady
    Registry-->>LB: Loại endpoint cũ khỏi routing
    LB->>Old: Không gửi request mới
    Old->>Old: Hoàn tất request đang chạy
    Orchestrator->>Registry: Deregister endpoint cũ
    Orchestrator->>Old: Dừng instance
~~~

Tùy nền tảng, thao tác readiness, cập nhật registry và load balancer có thể diễn ra bất đồng bộ. Cần tính đến độ trễ lan truyền để không dừng instance trước khi các thành phần định tuyến ngừng chọn endpoint đó.

### 12. Cache danh sách endpoint và độ trễ cập nhật

Client và proxy thường cache danh sách endpoint để giảm số lần gọi registry hoặc DNS. Cache giúp giảm tải và tăng tốc chọn replica, nhưng tạo ra một khoảng thời gian mà các thành phần có thể nhìn thấy danh sách khác nhau.

Các yếu tố ảnh hưởng:

- TTL của DNS hoặc cache endpoint trong client.
- Chu kỳ polling registry.
- Độ trễ event/watch từ control plane đến client hoặc proxy.
- Thời gian cập nhật cấu hình load balancer/data plane.
- Connection pool và keep-alive đến endpoint cũ.
- Retry hoặc failover khi một kết nối đến endpoint cũ thất bại.

Nếu cache quá lâu, endpoint đã bị gỡ vẫn có thể được client chọn. Nếu cache quá ngắn, registry và DNS chịu nhiều truy vấn hơn, client có thể dao động khi endpoint liên tục thay đổi.

Một số registry cung cấp watch/stream để client nhận thay đổi gần thời gian thực. Client có thể nhận snapshot ban đầu rồi nhận event thêm, sửa hoặc xóa endpoint. Khi kết nối watch bị ngắt, client cần lấy snapshot mới để đồng bộ, thay vì giả định đã nhận đủ mọi event.

Với DNS, TTL là một hướng dẫn cho cache nhưng không thay thế cơ chế xử lý connection failure. Client cần có timeout và refresh phù hợp khi địa chỉ không còn hoạt động.

### 13. Nhất quán và xử lý sự kiện cập nhật

Danh sách endpoint thường được cập nhật bất đồng bộ. Trong một khoảng ngắn, registry, DNS, proxy và client có thể nhìn thấy các trạng thái khác nhau. Đây là đặc tính cần tính đến trong thiết kế.

Ví dụ, orchestrator đánh dấu replica cũ unready nhưng proxy chưa nhận event cập nhật. Trong khoảng lan truyền đó, proxy có thể tiếp tục gửi một số request đến replica cũ. Nếu instance dừng ngay, các request này có thể lỗi.

Các biện pháp giảm rủi ro:

- Chuyển readiness về false trước khi dừng instance.
- Cho phép khoảng thời gian propagation để proxy/client cập nhật.
- Drain connection và request đang chạy trước khi kết thúc process.
- Giữ thời gian shutdown đủ dài theo giới hạn request và nền tảng.
- Client cần xử lý connection reset, timeout và endpoint stale bằng retry có giới hạn.
- Sự kiện discovery nên có version/revision hoặc cơ chế snapshot để client phát hiện mất event.
- Khi reconnect watch, tải lại trạng thái đầy đủ rồi mới tiếp tục xử lý delta.

Không nên dựa vào giả định mọi client cập nhật endpoint cùng một thời điểm. Mục tiêu là hệ thống vẫn xử lý an toàn trong giai đoạn các thành phần chưa đồng bộ hoàn toàn.

### 14. Chọn endpoint và phân phối traffic

Sau khi lấy được danh sách endpoint, client hoặc load balancer cần chọn một replica. Một số chính sách thường dùng:

- **Round-robin:** luân phiên qua các endpoint.
- **Weighted round-robin:** phân phối theo trọng số; endpoint có năng lực lớn có thể nhận tỷ lệ cao hơn.
- **Least connections:** ưu tiên endpoint có ít kết nối đang hoạt động.
- **Random hoặc power of two choices:** chọn ngẫu nhiên hoặc so sánh một số ứng viên để giảm tập trung tải.
- **Locality-aware:** ưu tiên endpoint trong cùng zone hoặc region để giảm latency và chi phí mạng.
- **Consistent hashing:** ánh xạ key hoặc session đến endpoint tương đối ổn định, hữu ích khi cần affinity.

Service discovery cung cấp tập endpoint và metadata; load balancing quyết định cách chọn endpoint từ tập đó. Hai chức năng phối hợp nhưng không đồng nghĩa. Một danh sách endpoint đúng vẫn có thể bị phân phối tải kém nếu thuật toán không phù hợp.

Khi dùng session affinity hoặc consistent hashing, cần xem xét hành vi khi replica bị thêm/xóa. Client có thể phải chuyển key sang endpoint khác, và ứng dụng cần lưu trạng thái session ở nơi dùng chung nếu không muốn mất trạng thái khi instance thay đổi.

### 15. Định tuyến theo phiên bản, zone và nhóm canary

Metadata endpoint có thể hỗ trợ các chính sách routing nâng cao:

- **Version:** chỉ định endpoint thuộc phiên bản ứng dụng nào.
- **Zone/region:** cho phép ưu tiên instance gần client hoặc trong vùng có chi phí mạng thấp hơn.
- **Weight:** kiểm soát tỷ lệ traffic giữa các nhóm endpoint.
- **Capability:** mô tả loại request hoặc tính năng instance có thể xử lý.
- **Release group:** phân biệt stable, canary hoặc nhóm thử nghiệm.

Ví dụ, một canary rollout có thể đưa 5% traffic đến nhóm endpoint phiên bản 2.0 và 95% đến phiên bản 1.9. Cần bảo đảm metadata và chính sách routing nhất quán giữa client/proxy. Nếu client cache một tập endpoint nhưng không cập nhật trọng số, tỷ lệ traffic thực tế có thể khác cấu hình mong muốn.

Không nên dùng metadata do instance tự khai báo mà không xác minh. Nếu endpoint có thể tự gắn nhãn `stable` hoặc `production`, một instance không đáng tin cậy có thể tham gia nhóm routing nhạy cảm. Metadata quan trọng cần được cấp từ control plane hoặc kiểm tra theo policy.

### 16. Bảo mật hệ thống service discovery

Registry và DNS nội bộ là thành phần điều khiển đường đi của traffic. Nếu kẻ tấn công có thể giả mạo endpoint hoặc sửa record, request có thể bị chuyển đến dịch vụ không đáng tin cậy.

Các biện pháp cần áp dụng:

- Xác thực instance hoặc controller trước khi đăng ký endpoint.
- Giới hạn quyền đăng ký, sửa và xóa theo service, namespace và môi trường.
- Bảo vệ API registry bằng TLS và kiểm soát danh tính.
- Xác minh endpoint thuộc network range hoặc workload được phép.
- Kiểm soát ai được thay đổi metadata ảnh hưởng routing.
- Dùng mTLS hoặc xác thực service-to-service khi phù hợp.
- Ghi audit cho thao tác đăng ký, cập nhật và deregister.
- Không công bố endpoint nội bộ nhạy cảm qua DNS công khai.
- Giới hạn thông tin discovery mà client không có quyền được xem.

Health check cũng có thể bị lạm dụng nếu endpoint công khai tiết lộ trạng thái hoặc chi tiết nội bộ. Chỉ cung cấp metadata cần thiết cho routing; log và audit cần tránh chứa token hoặc secret.

### 17. Quan sát hoạt động discovery và endpoint

Service discovery cần được theo dõi như một thành phần của đường phục vụ request. Các chỉ số hữu ích gồm:

- Số endpoint đăng ký, ready, unready và expired theo service.
- Thời gian từ khi instance khởi động đến khi được công bố.
- Độ trễ từ khi readiness thay đổi đến khi proxy/client nhận cập nhật.
- Số lần heartbeat trễ, lease hết hạn và đăng ký thất bại.
- Tỷ lệ request đến endpoint đã stale hoặc không còn tồn tại.
- Số lần retry do connection refused, timeout hoặc reset.
- Phân bố traffic theo replica, zone, region và phiên bản.
- Số lượng kết nối đang drain và thời gian drain.
- Số event watch bị mất hoặc client phải tải lại snapshot.

Log nên gắn service name, instance ID, endpoint revision, release version và correlation ID khi phù hợp. Không cần ghi toàn bộ địa chỉ hoặc metadata nhạy cảm vào log công khai; cần tuân theo chính sách dữ liệu của môi trường.

Một cảnh báo hữu ích có thể phát hiện service không còn endpoint Ready, tỷ lệ endpoint stale tăng cao, thời gian propagation vượt ngưỡng hoặc một zone mất toàn bộ replica. Các cảnh báo cần phân biệt sự cố thật với thay đổi dự kiến trong rollout.

### 18. Ví dụ: cập nhật replica của orders-api

Giả sử `orders-api` chạy ba replica trong một cluster. Client gọi service qua DNS ổn định `orders-api.internal`, còn proxy sử dụng EndpointSlice để chọn Pod Ready.

Khi triển khai phiên bản 2.3.0:

1. Deployment controller tạo Pod mới với label `app: orders-api`.
2. Pod khởi động và chạy startup probe; trong giai đoạn này nó chưa nhận traffic.
3. Khi readiness probe thành công, Pod chuyển sang Ready và EndpointSlice controller thêm endpoint tương ứng.
4. Proxy cập nhật backend và bắt đầu gửi traffic đến replica mới.
5. Một Pod phiên bản cũ chuyển sang trạng thái terminating; readiness ngừng nhận traffic mới.
6. Proxy cập nhật danh sách endpoint. Pod cũ drain các request còn lại trong thời hạn grace.
7. Pod cũ kết thúc và endpoint được loại khỏi danh sách.
8. Quy trình lặp lại cho các replica còn lại; nhóm theo dõi lỗi, latency và tỷ lệ tạo đơn thành công trong suốt rollout.

Nếu Pod mới không đạt readiness, nó không được đưa vào tập endpoint phục vụ. Nếu Pod cũ bị dừng trước khi proxy cập nhật, một số request có thể gặp lỗi; do đó cần cấu hình termination grace period, readiness và drain phù hợp với độ trễ cập nhật của data plane.

### 19. Những sai lầm thường gặp

**Dùng IP instance cố định trong cấu hình client.** Khi replica được tạo lại, IP thay đổi và client tiếp tục gọi địa chỉ cũ. Dùng service name hoặc discovery mechanism ổn định.

**Đăng ký endpoint ngay khi process vừa chạy.** Instance có thể chưa hoàn tất startup hoặc chưa có dependency cần thiết. Chỉ công bố endpoint nhận traffic khi readiness đạt.

**Dùng heartbeat thay cho readiness.** Heartbeat cho biết instance hoặc agent còn liên lạc, nhưng không chứng minh ứng dụng có thể phục vụ request. Kết hợp heartbeat với health/readiness.

**Không xóa record khi instance chết.** Endpoint stale khiến client nhận connection refused hoặc timeout. Dùng deregistration, lease/TTL và active/passive health check.

**Deregister quá sớm mà không drain.** Request đang xử lý bị ngắt khi instance kết thúc. Ngừng nhận request mới, chờ drain và chỉ sau đó dừng process.

**Cache endpoint vô thời hạn.** Client có thể tiếp tục dùng địa chỉ cũ sau rollout hoặc sự cố. Đặt TTL, refresh và xử lý lỗi kết nối có giới hạn.

**Giả định mọi client cập nhật đồng thời.** DNS, registry, proxy và connection pool có độ trễ lan truyền khác nhau. Thiết kế thời gian chuyển tiếp và graceful shutdown.

**Để nhiều hệ thống cùng sở hữu danh sách endpoint.** Controller, script và thao tác thủ công có thể ghi đè lẫn nhau. Xác định nguồn có thẩm quyền và cơ chế cập nhật duy nhất cho mỗi loại endpoint.

**Công bố endpoint chưa được xác thực.** Record giả mạo có thể chuyển traffic đến nơi không đáng tin cậy. Bảo vệ registration API và giới hạn quyền theo workload.

### 20. Danh sách kiểm tra service discovery trước rollout

Trước khi đưa phiên bản mới vào phục vụ, nhóm nên xác nhận:

- [ ] Client dùng service name hoặc discovery interface ổn định thay vì IP replica cố định.
- [ ] Mỗi endpoint có service name, instance ID, địa chỉ, port và protocol hợp lệ.
- [ ] Có một nguồn có thẩm quyền quản lý registration và endpoint lifecycle.
- [ ] Endpoint mới chỉ được công bố nhận traffic sau khi readiness đạt.
- [ ] Heartbeat/lease hoặc health check có thể phát hiện instance mất kết nối.
- [ ] Client, proxy hoặc load balancer cập nhật danh sách endpoint đúng cách.
- [ ] TTL/cache/watch có giới hạn và có cơ chế đồng bộ lại sau khi mất event.
- [ ] Endpoint cũ được đánh dấu unready, drain và deregister theo đúng trình tự.
- [ ] Thời gian propagation và termination grace period đủ để tránh request đến instance đã dừng.
- [ ] Chính sách load balancing, locality và version routing phù hợp với rollout.
- [ ] Registry API, DNS và metadata routing được bảo vệ bằng xác thực, phân quyền và audit.
- [ ] Có metric cho endpoint stale, readiness, registration, propagation và drain.
- [ ] Smoke test và metric nghiệp vụ xác nhận phiên bản mới phục vụ đúng sau khi nhận traffic.

### Kết luận

Service discovery cung cấp cách tìm endpoint của một service khi các replica liên tục được tạo, thay thế và mở rộng. Registry, DNS hoặc controller của nền tảng duy trì danh sách endpoint; readiness, heartbeat, lease và health check giúp xác định bản sao nào còn có thể phục vụ. Trong rollout, endpoint mới chỉ nên nhận traffic sau khi sẵn sàng, còn endpoint cũ cần ngừng nhận request mới, drain và deregister trước khi instance kết thúc. Khi kiểm soát cache, độ trễ lan truyền, load balancing và quyền cập nhật registry, hệ thống có thể định tuyến đến đúng replica ngay cả khi topology thay đổi.
