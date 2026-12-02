# Plugin trong kiến trúc RabbitMQ và giới hạn tương thích

RabbitMQ là một **message broker** hỗ trợ giao tiếp bất đồng bộ. Ứng dụng gửi message đến **exchange**, broker dùng **binding** và **routing key** để định tuyến sang **queue**, rồi phân phối cho consumer. Trong Java hoặc Spring AMQP, nhiều tác vụ như publish, xác nhận publisher (*publisher confirm*), xác nhận consumer (*consumer acknowledgement*), dead-letter và sử dụng quorum queue được thực hiện qua khả năng vốn có của broker. Khi cần thêm giao thức, giám sát, xác thực hoặc chức năng đặc biệt, RabbitMQ sử dụng hệ thống **plugin**.

Trong chương **Kiến trúc và giao thức**, bài này giúp trả lời ba câu hỏi kiến trúc: plugin nằm ở đâu trong RabbitMQ, plugin có thể thay đổi hành vi nào và giới hạn tương thích nào cần kiểm tra trước khi triển khai. Mục tiêu là có thể chọn plugin dựa trên nhu cầu thực tế, cấu hình nhất quán trên các node và tránh để một tiện ích bổ sung trở thành điểm lỗi của hệ thống nhắn tin.

## 1. Plugin RabbitMQ thực chất là gì?

RabbitMQ chạy trên **Erlang/OTP và BEAM**. Plugin RabbitMQ thường được đóng gói dưới dạng một hay nhiều ứng dụng Erlang/OTP, được RabbitMQ nhận diện từ các thư mục plugin. Một bản phân phối có thể chứa sẵn nhiều plugin nhưng chúng **không nhất thiết đã được bật**. Plugin bên ngoài có thể được cài thêm theo cách đóng gói mà nhà phát hành hỗ trợ, thường sử dụng tệp `.ez`.

Khi được kích hoạt, plugin tham gia vào runtime và có thể mở rộng RabbitMQ ở các điểm như:

- Cung cấp **HTTP API, giao diện web hoặc endpoint metrics** để quản trị và giám sát.
- Tiếp nhận **giao thức kết nối bổ sung** bên cạnh AMQP 0-9-1, chẳng hạn MQTT, STOMP hoặc RabbitMQ Stream protocol khi bản triển khai hỗ trợ.
- Thêm **authentication backend**, cơ chế khám phá node hoặc khả năng liên thông giữa các broker.
- Đăng ký **kiểu exchange hoặc hành vi mở rộng** đặc thù nếu plugin hỗ trợ loại mở rộng đó.

Plugin không phải ứng dụng Java của publisher hoặc consumer; nó chạy ở phía broker. Nhiều plugin chạy chung môi trường Erlang với RabbitMQ nên có thể chia sẻ CPU, bộ nhớ và tài nguyên mạng của node. Bật plugin không tự tạo thêm tài nguyên vật lý và cũng không bảo đảm plugin được cô lập khỏi ảnh hưởng hiệu năng hay lỗi của broker.

```mermaid
flowchart TB
    JP["Java / Spring AMQP"] -->|"AMQP 0-9-1: publish, consume, ack"| AMQP
    DASH["Quản trị viên / công cụ theo dõi"] -->|"HTTP / metrics"| OBS
    DEV["Ứng dụng MQTT hoặc STOMP"] -->|"Giao thức tương ứng"| PROTO
    subgraph NODE["RabbitMQ node chạy trên Erlang/OTP"]
        AMQP["AMQP listener và channel handlers"]
        CORE["RabbitMQ core: exchange, binding, queue, routing, delivery, persistence"]
        OBS["Plugin: Management / Prometheus"]
        PROTO["Plugin: giao thức bổ sung"]
        EXT["Plugin: auth / federation / exchange mở rộng"]
        AMQP --> CORE
        PROTO --> CORE
        EXT <--> CORE
        OBS -.->|"Quan sát, quản trị"| CORE
    end
```

Sơ đồ thể hiện **vai trò logic**. Không nên suy ra mỗi khối tương đương một Erlang process, một thread hay một service độc lập. Các plugin có điểm tích hợp và mức phụ thuộc vào lõi RabbitMQ khác nhau.

### Những tính năng nào không cần plugin riêng?

Với một ứng dụng RabbitMQ thông thường dùng AMQP 0-9-1, các khái niệm cốt lõi như **direct/topic/fanout exchange, queue, binding, routing, consumer prefetch, publisher confirm, consumer ack/nack, TTL, dead-letter exchange và quorum queue** thuộc phạm vi tính năng broker, không phụ thuộc vào việc có bật giao diện Management hay không. Một số kiểu queue và giao thức đặc biệt có yêu cầu riêng theo phiên bản; cần kiểm tra tài liệu phát hành khi sử dụng.

Ví dụ, bật `rabbitmq_management` để xem queue trên giao diện web **không phải** thao tác bật publisher confirm. Publisher vẫn cần cấu hình confirm trong AMQP client hoặc Spring AMQP; consumer vẫn cần thực hiện acknowledgement theo chế độ đã chọn.

## 2. Các nhóm plugin thường gặp

| Nhóm | Ví dụ tên plugin | Chức năng bổ sung | Điều cần kiểm tra |
| --- | --- | --- | --- |
| Quản trị | `rabbitmq_management` | HTTP API, giao diện quản lý exchange, queue, connection, user và số liệu | Quyền Management, cổng HTTP/HTTPS, chính sách giới hạn truy cập |
| Quan sát | `rabbitmq_prometheus` | Xuất metrics để Prometheus thu thập | Endpoint metrics, mức độ chi tiết, phạm vi mạng truy cập và chi phí thu thập |
| Giao thức | `rabbitmq_mqtt`, `rabbitmq_stomp` | Cho phép client dùng MQTT/STOMP vào các khả năng broker hỗ trợ | Phiên bản giao thức, mô hình destination, QoS/ack và khả năng ánh xạ sang queue |
| Giao thức stream | `rabbitmq_stream` | Kết nối và thao tác qua giao thức riêng cho luồng dữ liệu (*streams*) | Client stream tương thích, listener, loại dữ liệu và ngữ nghĩa tiêu thụ |
| Liên thông broker | `rabbitmq_federation`, `rabbitmq_shovel` | Liên kết hoặc chuyển message giữa các broker | Kết nối upstream/downstream, độ tin cậy, trùng lặp và quyền truy cập |
| Xác thực | `rabbitmq_auth_backend_ldap`, `rabbitmq_auth_backend_oauth2` | Tích hợp backend xác thực/ủy quyền phù hợp | Cấu hình identity provider, TLS, mapping quyền và phiên bản hỗ trợ |
| Mở rộng bên thứ ba | Ví dụ `rabbitmq_delayed_message_exchange` | Thêm exchange type `x-delayed-message` nếu đúng plugin và phiên bản | Mức tương thích từng phiên bản RabbitMQ, semantics, cách cài và phương án thay thế |

Tên và tính sẵn có của plugin có thể thay đổi theo **phiên bản RabbitMQ hoặc bản phân phối**. Bảng chỉ nêu các ví dụ nhận diện phổ biến; không bảo đảm mọi plugin trên đều xuất hiện, hoạt động hoặc có cùng tính năng trong mọi bản cài đặt.

### 2.1. Management và Prometheus: mở rộng khả năng quan sát

`rabbitmq_management` cung cấp giao diện web và HTTP API. `rabbitmq_prometheus` giúp xuất các metrics cho hệ thống giám sát. Chúng thường hữu ích khi theo dõi số message **ready**, **unacknowledged**, publish/deliver rate, connection, channel, resource alarms và hoạt động của node.

Khi các plugin này không được bật, broker vẫn có thể phục vụ AMQP theo cấu hình lõi. Khi bật, node có thể phải mở thêm listener và tiêu thụ thêm tài nguyên. Trên triển khai thường gặp, Management dùng cổng **15672** và Prometheus dùng **15692** theo cấu hình mặc định tương ứng; đây là ví dụ phổ biến, không phải cổng bắt buộc và cũng không có nghĩa cổng sẽ tự được công khai ra Internet.

Không nên xem Management HTTP API là giao thức thay thế cho AMQP publish/consume. Công cụ quản trị có thể hỗ trợ tác vụ thử nghiệm message nhưng nghiệp vụ runtime vẫn cần client và cơ chế delivery phù hợp.

### 2.2. Plugin giao thức: thêm cách kết nối, không đồng nhất semantics

Một application gửi `basic.publish` bằng **AMQP 0-9-1** có thể cần publisher confirm và `basic.return` để phát hiện message không route được. MQTT dùng khái niệm **topic** và **QoS**; STOMP dùng frame và cơ chế xác nhận của riêng nó. Vì thế, bật plugin MQTT hoặc STOMP **không biến QoS/ack của giao thức đó thành AMQP publisher confirm hay consumer ack theo ánh xạ 1:1**.

Ví dụ: hệ thống có thiết bị IoT publish qua MQTT và dịch vụ Java consume qua AMQP 0-9-1. Ngoài việc bật plugin, nhóm triển khai phải thiết kế topic mapping, vhost, quyền, giới hạn payload, độ bền, xử lý mất kết nối và kiểm thử QoS. Không nên mặc định rằng một message đi qua ranh giới giao thức sẽ giữ nguyên mọi thuộc tính hay bảo đảm thứ tự trong mọi tình huống.

### 2.3. Federation và Shovel: liên thông khác replication nội bộ

`rabbitmq_federation` và `rabbitmq_shovel` giải quyết nhu cầu kết nối hoặc chuyển message qua ranh giới broker. Chúng **khác với việc thêm node vào cùng cluster** và khác cơ chế đồng thuận của **quorum queue**. Liên thông qua mạng WAN phải tính đến độ trễ, thời gian ngắt kết nối, xử lý trùng lặp, xác thực và việc message có được tiếp tục gửi trong thời gian đường truyền lỗi hay không.

### 2.4. Exchange type bên thứ ba: phụ thuộc trực tiếp vào topology

Một plugin như `rabbitmq_delayed_message_exchange` có thể bổ sung exchange type `x-delayed-message`, cho phép publisher đặt thời gian trì hoãn theo cách plugin định nghĩa. Đây là **mở rộng không thuộc tập direct/topic/fanout exchange cơ bản**. Khi plugin không có hoặc không tương thích, khai báo exchange của loại này có thể thất bại; nếu disable plugin khi hệ thống đang sử dụng nó, luồng xử lý có thể ngừng hoạt động.

Trong một hệ thống retry, cần cân nhắc liệu **TTL + dead-letter exchange**, scheduler ngoài broker, hoặc một cơ chế trì hoãn được chính phiên bản broker hỗ trợ đã đủ đáp ứng yêu cầu chưa. Những phương án này có khác biệt về thứ tự, kiểm soát lỗi và độ chính xác thời gian; không thay thế nhau một cách máy móc.

## 3. Plugin được phát hiện và kích hoạt như thế nào?

Plugin có **ba trạng thái vận hành cần phân biệt**:

1. **Có trong thư mục plugin:** tệp plugin đã được phân phối/cài lên node; nó chưa chắc được bật.
2. **Được đánh dấu enabled:** plugin nằm trong tập plugin được kích hoạt của node, có thể cùng các dependency được kích hoạt gián tiếp.
3. **Đang chạy thành công:** Erlang/OTP application tương ứng và các thành phần cần thiết đã khởi động trên node, listener/endpoint hoặc tính năng bổ sung có thể được kiểm tra.

Chỉ nhìn thấy tệp `.ez` không chứng minh plugin đang hoạt động; ngược lại, danh sách enabled chưa thay thế được việc xác minh plugin khởi động thành công và dịch vụ thực sự đáp ứng.

Ví dụ thao tác tại máy hoặc container có RabbitMQ CLI, đúng quyền và môi trường kết nối đến node cần cấu hình:

```bash
# Xem các plugin có sẵn và trạng thái của chúng.
rabbitmq-plugins list

# Chỉ xem những plugin được bật.
rabbitmq-plugins list -e

# Bật hai plugin được cung cấp cùng bản RabbitMQ phù hợp.
rabbitmq-plugins enable rabbitmq_management rabbitmq_prometheus

# Xác minh plugin và các cổng broker đang lắng nghe.
rabbitmq-plugins list -e
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
```

Trong triển khai thực tế, lệnh `rabbitmq-plugins enable` có thể kích hoạt những **plugin phụ thuộc** và có thể thực hiện thay đổi khi node đang chạy nếu plugin hỗ trợ. Một số thay đổi yêu cầu restart hoặc cần thêm cấu hình. Không nên giả định mọi plugin đều hot-load được hoặc rằng bật plugin tự cấp quyền truy cập cho mọi client.

Nếu chuẩn bị cấu hình **khi node chưa chạy**, RabbitMQ hỗ trợ chế độ offline để sửa tập plugin được bật trước khi node khởi động:

```bash
# Áp dụng khi node không chạy; plugin chỉ thực sự chạy sau khi node khởi động.
rabbitmq-plugins enable --offline rabbitmq_management rabbitmq_prometheus
```

Trạng thái enabled thường được duy trì qua **tệp cấu hình enabled plugins** của node; thư mục chứa các gói plugin và đường dẫn cấu hình phụ thuộc môi trường cài đặt. Với container hoặc hệ thống quản lý cấu hình, phải bảo đảm **tệp plugin, cấu hình và tập enabled** được đưa vào image/config thích hợp để không mất sau khi tạo lại container.

### 3.1. Dependency và thứ tự khởi động

Plugin có thể phụ thuộc vào các ứng dụng/plugin khác và vào API của RabbitMQ core. Nếu dependency bị thiếu hoặc phiên bản không hợp lệ, node có thể báo lỗi kích hoạt plugin, không mở được listener hoặc không khởi động ổn định. Kiểm tra **log startup**, danh sách plugin đã bật và trạng thái listener quan trọng hơn việc suy từ thông báo “đã sao chép file”.

Đối với plugin bên thứ ba, không nên sao chép `.ez` giữa các bản RabbitMQ mà chưa kiểm tra hướng dẫn của tác giả. Hai tên file giống nhau hoặc cùng tên plugin **không bảo đảm** chúng có thể dùng cho cùng release.

## 4. Những giới hạn tương thích phải kiểm tra

“Tương thích” không chỉ có nghĩa broker khởi động được. Plugin phải tương thích cả với **runtime**, **cách triển khai**, **client** và **ngữ nghĩa nghiệp vụ**.

| Trục tương thích | Câu hỏi kiểm tra | Hỏng thường biểu hiện ra sao? |
| --- | --- | --- |
| **RabbitMQ server version** | Tác giả plugin công bố hỗ trợ chính xác phiên bản/nhánh broker nào? | Không load được plugin, thiếu API, lỗi khai báo tài nguyên hoặc hành vi thay đổi khi nâng cấp |
| **Erlang/OTP runtime** | Runtime của RabbitMQ có nằm trong dải được bản server và plugin hỗ trợ không? | Ứng dụng OTP không khởi động hoặc lỗi tương thích phụ thuộc |
| **Plugin dependencies** | Đã có mọi plugin/ứng dụng mà plugin này yêu cầu chưa? | Bật plugin thất bại, thiếu endpoint hoặc chức năng |
| **Bản phân phối và nền tảng** | Bản cài/container/OS có plugin, thư viện và đường dẫn cấu hình cần thiết không? | Chạy ở môi trường thử nghiệm nhưng lỗi khi tạo lại container hoặc đưa lên production |
| **Cluster node compatibility** | Mọi node liên quan có phiên bản/khả năng plugin phù hợp với chiến lược nâng cấp không? | Routing hoặc kết nối lỗi khi chuyển node; tính năng không nhất quán trong cluster |
| **Wire protocol và client** | Client dùng AMQP 0-9-1, MQTT, STOMP hay Stream protocol; phiên bản nào? | Bắt tay protocol thất bại, khác biệt về ack, delivery, QoS hoặc kiểu dữ liệu |
| **Topology và dữ liệu** | Có exchange/queue type, policy hoặc trạng thái lưu trữ phụ thuộc plugin không? | Disable/rollback khiến tài nguyên đang dùng không thể được phục vụ như cũ |
| **Security và vận hành** | Listener, TLS, quyền, authentication backend, tài nguyên có đáp ứng yêu cầu không? | Từ chối truy cập, lộ endpoint hoặc mất khả năng quản trị/giám sát |

### 4.1. Server, OTP và API plugin là bộ ba phải xét cùng nhau

Một plugin có thể chạy tốt với một release RabbitMQ nhưng không tương thích với release khác vì thay đổi API nội bộ hoặc dependency. Với plugin bên ngoài, cần lấy bản phát hành và tài liệu hỗ trợ từ nguồn chính thức của plugin, đối chiếu **đúng phiên bản server**, rồi xem dải **Erlang/OTP** được RabbitMQ hỗ trợ. Không thể kết luận tương thích chỉ từ tên `rabbitmq_*` hoặc số phiên bản gần nhau.

Phụ thuộc vào **API nội bộ** có thể tạo rủi ro khi nâng cấp; một plugin chưa có bản phát hành mới đôi khi là yếu tố chặn toàn bộ kế hoạch nâng cấp broker. Không nên tự đổi số version metadata của `.ez` để vượt qua kiểm tra tương thích.

### 4.2. Tương thích cluster không có nghĩa plugin tự xuất hiện ở mọi node

Trong RabbitMQ cluster, việc khai báo một exchange hoặc queue được biết đến ở tầng broker **không đồng nghĩa tệp plugin bên thứ ba đã được tự động phân phối tới từng node**. Mỗi node có môi trường chạy và tập plugin riêng. Nếu application hoặc load balancer có thể kết nối tới nhiều node, các node liên quan cần hỗ trợ nhất quán tính năng mà client phụ thuộc.

Ví dụ: publisher khai báo exchange type do plugin cung cấp khi kết nối node A. Sau khi failover sang node B chưa có plugin, lệnh khai báo hoặc publish có thể lỗi. Với nhóm plugin cung cấp protocol listener, chỉ những node đã bật và cấu hình listener đó mới nhận được kết nối tương ứng.

Một cụm có **3 node** cũng không tự động sao chép mọi message lên 3 node. Classic queue và quorum queue có cơ chế dữ liệu/khả năng chịu lỗi khác nhau. **Quorum queue không phải plugin thay thế cho cluster membership**: nó dựa trên các thành viên queue, leader và cơ chế đồng thuận; plugin bổ sung không biến một classic queue thành quorum queue.

Trong rolling upgrade, phải tuân theo **các đường nâng cấp RabbitMQ được hỗ trợ** và kế hoạch riêng của plugin. Không được giả định có thể trộn tùy ý mọi phiên bản RabbitMQ, Erlang/OTP và plugin trong cùng cluster.

### 4.3. “Kết nối được” chưa đồng nghĩa “hành vi tương đương”

Ngay cả khi một MQTT client và một AMQP consumer trao đổi được dữ liệu qua RabbitMQ, cần test thêm:

- Message có được route vào đúng queue và đúng vhost không?
- Message properties, headers, routing key, topic và payload có được ánh xạ như mong đợi không?
- Delivery, retry, ack/nack và phản ứng khi client ngắt kết nối có đúng yêu cầu không?
- Có trường hợp message **đến lặp lại** hoặc **không bảo đảm thứ tự** mà consumer phải xử lý không?
- Giới hạn về kích thước, số lượng connection, tốc độ publish và mức sử dụng bộ nhớ có chấp nhận được không?

Không thể lấy một bảo đảm của giao thức (chẳng hạn MQTT QoS) rồi mặc định áp dụng nó nguyên vẹn cho mọi chặng AMQP và logic ghi database của ứng dụng.

## 5. Ví dụ ứng dụng Spring AMQP: Management là plugin quan sát

Giả sử hệ thống xử lý đơn hàng có `Order Service` publish sự kiện vào `topic exchange` tên `orders.events`, queue `billing.orders` được binding bằng key `orders.created`, và `Billing Service` nhận qua `@RabbitListener`.

```mermaid
flowchart LR
    ORD["Order Service / RabbitTemplate"] -->|"AMQP 0-9-1"| EX["orders.events / topic exchange"]
    EX -->|"binding: orders.created"| Q["billing.orders / queue"]
    Q --> BILL["Billing Service / @RabbitListener"]
    OBS["Management UI / Prometheus"] -.->|"Đọc số liệu"| Q
```

Hệ thống này dùng RabbitMQ core cho publish, routing và consume. Bật `rabbitmq_management` hoặc `rabbitmq_prometheus` giúp đội vận hành xem trạng thái queue, tốc độ phát/nhận, số delivery chưa ack và các cảnh báo broker. Nó **không thay đổi logic xác nhận** trong `RabbitTemplate` và listener:

```yaml
# Ví dụ cấu hình ở ứng dụng Spring Boot (application.yml).
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    publisher-confirm-type: correlated
    publisher-returns: true
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

Ở đây, `publisher-confirm-type: correlated` cấu hình chế độ confirm ở phía Spring client; `publisher-returns` phục vụ xử lý message không route được khi ứng dụng còn cấu hình `mandatory` phù hợp và callback nhận return. Chế độ `acknowledge-mode: auto` của listener container là cơ chế container ack khi listener xử lý thành công; nó **khác với AMQP `autoAck=true`**, vốn là chế độ broker xem delivery được xác nhận ngay khi gửi. `prefetch` giới hạn số delivery chưa xác nhận cho consumer theo cách Spring/container áp dụng.

Các giá trị hostname, prefetch và phương án xử lý lỗi phải được chỉnh theo môi trường. Để tránh mất hoặc xử lý lặp nghiệp vụ, ứng dụng vẫn phải kiểm tra **publisher confirms, consumer acknowledgements, idempotency, retry và dead-letter**. Plugin quan sát chỉ giúp nhìn thấy tình trạng hệ thống, không tự tạo bảo đảm exactly-once ở cấp giao dịch.

### Khi có plugin giao thức khác

Nếu bổ sung MQTT cho thiết bị IoT, producer MQTT cần dùng listener và client phù hợp của MQTT. Java consumer vẫn có thể dùng Spring AMQP nếu topology và ánh xạ message hỗ trợ. Cần thiết kế và kiểm thử việc chuyển từ topic/QoS phía MQTT sang queue/ack ở phía AMQP; chỉ thêm `rabbitmq_mqtt` vào server rồi giữ nguyên mọi giả định delivery là không đủ.

## 6. Bảo mật: mỗi plugin có thể mở thêm bề mặt tấn công

Bất kỳ plugin nào cung cấp cổng kết nối hoặc cơ chế xác thực mới đều làm tăng phần cấu hình phải bảo vệ:

1. **Chỉ bật plugin thực sự cần:** giảm listener, tài nguyên và số thành phần cần cập nhật.
2. **Giới hạn cổng bằng mạng và tường lửa:** Management API, metrics và protocol listener nên chỉ được truy cập từ mạng hoặc dịch vụ cần thiết.
3. **Dùng TLS và quản lý tài khoản đúng cách:** cấu hình quyền quản trị, monitoring, vhost và user độc lập với nhu cầu ứng dụng. Tránh cấp quyền administrator cho tài khoản publisher/consumer thông thường.
4. **Xem xét authentication backend:** nếu tích hợp LDAP/OAuth2, phải xác minh trust, token/certificate, mapping quyền, tình huống identity provider lỗi và cách phục hồi quyền truy cập.
5. **Đánh giá nguồn plugin bên thứ ba:** kiểm tra nhà phát hành, checksum/chữ ký nếu có, cập nhật bảo mật, dependency và quyền truy cập runtime. Plugin được tải vào broker có mức ảnh hưởng cao hơn một công cụ chỉ đọc metrics bên ngoài.
6. **Theo dõi tác động tài nguyên:** một plugin tạo metrics nhiều chiều, giữ state hoặc phục vụ protocol traffic có thể tiêu thụ bộ nhớ, CPU, file descriptor và network bandwidth.

Không nên để Prometheus endpoint hoặc Management API công khai chỉ vì cổng mặc định đã mở. Các chính sách authentication, authorization, TLS và rate limiting cần được kiểm chứng trên môi trường chạy thực tế.

## 7. Quy trình đánh giá và triển khai plugin an toàn

### Bước 1 — Xác định nhu cầu cụ thể

Viết ra tính năng cần giải quyết: giám sát (`rabbitmq_prometheus`), web management (`rabbitmq_management`), giao thức thiết bị (`rabbitmq_mqtt`), liên thông broker (`rabbitmq_shovel`) hay trì hoãn message (plugin bên thứ ba). Kiểm tra xem chức năng RabbitMQ core đã giải quyết được chưa. Ví dụ retry có giới hạn và dead-letter là các thiết kế có thể làm trên cơ chế queue/exchange sẵn có; không mặc nhiên phải thêm delayed exchange plugin.

### Bước 2 — Chốt phiên bản và phạm vi tương thích

Ghi rõ release RabbitMQ đang chạy, runtime Erlang/OTP, phiên bản plugin, nguồn phát hành, dependency và nhóm client. Xem tài liệu tương thích **cho đúng release** của RabbitMQ và plugin, đặc biệt trước nâng cấp major/minor hoặc chuyển image/container.

### Bước 3 — Thử nghiệm độc lập rồi kiểm thử luồng nghiệp vụ

Ở môi trường staging phản ánh cluster thực tế, cài cùng plugin trên các node liên quan; kiểm tra listener, topology và publish/consume. Với plugin có ảnh hưởng trực tiếp đến đường dữ liệu, thử thêm các tình huống **message không route được, publisher confirm, consumer crash trước ack, retry/dead-letter, node mất kết nối, backlog tăng và failover**.

### Bước 4 — Triển khai có khả năng lặp lại

Đưa tệp plugin và cấu hình enabled/config vào image hoặc công cụ quản lý cấu hình. Triển khai theo từng node phù hợp với đường nâng cấp/khả năng chịu lỗi của cluster. Đảm bảo hệ thống giám sát xác nhận cả plugin và luồng AMQP vẫn hoạt động. Trong quá trình thay đổi, theo dõi lỗi startup, latency, queue depth, connection/channel count, memory alarm và disk alarm.

### Bước 5 — Chuẩn bị rollback và tránh phụ thuộc không thể gỡ

Xác định trước plugin đã tạo **exchange type, metadata, resource, cấu hình xác thực hay luồng giao thức** nào. Không nên disable plugin khi resource hoặc client còn phụ thuộc. Nếu cần rollback, phải có phương án chuyển topology/traffic và dữ liệu sang cơ chế thay thế, sau đó mới bỏ cấu hình plugin. Khôi phục bản plugin trước cũng chỉ an toàn nếu RabbitMQ và dữ liệu hiện tại vẫn được bản đó hỗ trợ.

## 8. Checklist tương thích theo môi trường

Bảng sau là một khung thử nghiệm mẫu để đội phát triển và vận hành xác nhận trước khi đưa plugin vào production:

| Bài kiểm tra | Kết quả mong đợi | Nếu không đạt, kiểm tra tiếp |
| --- | --- | --- |
| Khởi động node có plugin | Node lên và plugin ở trạng thái hoạt động | Log RabbitMQ, dependency, version server/OTP, cấu hình plugin |
| Xem plugin trên từng node | Các node liên quan có cùng khả năng cần thiết | Image, thư mục `.ez`, enabled plugins, cấu hình node |
| Kết nối giao thức | Client kết nối đúng cổng, TLS, vhost, quyền | Listener, firewall, authentication backend, phiên bản client |
| Khai báo exchange/queue phụ thuộc plugin | Resource khai báo thành công ở node dự kiến | Plugin exchange/queue type, version support, topology đang tồn tại |
| Publish và confirm | Broker phản hồi theo semantics đã xác định | Publisher confirms, unroutable returns, route/binding |
| Consume và ack/retry | Consumer xử lý và ack/nack theo kịch bản | Prefetch, dead-letter, poison messages, idempotency |
| Chuyển traffic qua node khác | Client và resource vẫn hoạt động trong khả năng thiết kế | Plugin trên từng node, cluster health, queue leader/quorum |
| Giám sát tải | Metrics và listener phản hồi trong mức chấp nhận được | Độ chi tiết metrics, CPU, bộ nhớ, disk, backlog |
| Disable/rollback ở staging | Không mất khả năng phục vụ ngoài phạm vi được dự kiến | Resource phụ thuộc plugin, migration dữ liệu và cấu hình |

**Lưu ý:** không phải mọi bài kiểm tra đều áp dụng cho mọi plugin. Chẳng hạn, plugin chỉ xuất metrics không cần chứng minh nó tạo exchange type; plugin trực tiếp thay đổi routing hoặc delivery phải được kiểm thử end-to-end chặt chẽ hơn.

## 9. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân đáng kiểm tra | Cách xử lý có căn cứ |
| --- | --- | --- |
| `rabbitmq-plugins enable` báo lỗi | Plugin không tồn tại, sai đường dẫn, thiếu dependency hoặc không tương thích | Kiểm tra danh sách plugin, phiên bản và log; cài đúng bản phát hành |
| Plugin enabled nhưng không có cổng dịch vụ | Listener chưa cấu hình, plugin chưa chạy hoặc cổng bị chiếm/chặn | Kiểm tra `rabbitmq-diagnostics listeners`, cấu hình và log node |
| Spring AMQP kết nối tốt nhưng Management UI không vào được | Cổng/quyền/HTTP listener của Management tách biệt AMQP | Kiểm tra plugin Management, network, user tags và HTTP/TLS |
| Plugin hoạt động trên node A nhưng failover sang B lỗi | B thiếu plugin hoặc cấu hình/phiên bản khác | Đồng bộ khả năng plugin trên các node mà traffic có thể tới |
| `PRECONDITION_FAILED` khi khai báo exchange | Khai báo thuộc tính/type không khớp resource đã tồn tại; có thể liên quan plugin exchange type | So sánh exchange hiện có và yêu cầu plugin; lên kế hoạch migration, tránh đổi type tại chỗ |
| Sau nâng cấp không load được plugin ngoài | Plugin chưa hỗ trợ RabbitMQ/OTP mới hoặc API nội bộ đổi | Tìm bản plugin tương thích, test staging hoặc thay thiết kế phụ thuộc plugin |
| Backlog hoặc latency tăng sau khi bật plugin | Tải giám sát/giao thức mới, CPU/RAM/đĩa hoặc giới hạn upstream | So sánh metrics trước/sau, log, connection và thông lượng thực tế |

Để chẩn đoán, có thể bắt đầu với:

```bash
rabbitmq-plugins list -e
rabbitmq-diagnostics status
rabbitmq-diagnostics listeners
rabbitmqctl cluster_status
```

Các lệnh này cần chạy đúng môi trường và quyền để truy cập RabbitMQ node. Kết quả ở một node **không thay thế** kiểm tra tất cả node liên quan. Khi lỗi liên quan exchange, cần phân biệt plugin thiếu với lỗi topology đã tồn tại hoặc binding/routing key không đúng.

## 10. Các tình huống thiết kế cần tự giải thích

**Tình huống 1 — Nhầm plugin quản trị với cơ chế xác nhận message:** Nhóm dự án bật Management rồi kết luận publisher sẽ biết chắc consumer đã ghi DB. Kết luận sai: publisher confirm là xác nhận ở đường publish; consumer ack là xác nhận delivery, còn giao dịch DB và idempotency là trách nhiệm ứng dụng. Management chỉ cung cấp cách quan sát và quản trị.

**Tình huống 2 — Plugin delayed exchange thiếu trên node dự phòng:** Ứng dụng publish bình thường qua node A nhưng lỗi khi chuyển sang B. Cần kiểm tra sự hiện diện, trạng thái enabled và mức tương thích của plugin trên B, cùng loại exchange đang dùng. Đổi load balancer không xử lý tận gốc vấn đề.

**Tình huống 3 — Đưa MQTT vào hệ thống có Spring AMQP:** Cả thiết bị MQTT và dịch vụ Java đều có thể nói chuyện với RabbitMQ qua các giao thức riêng nhưng phải kiểm tra mapping, QoS, bảo mật, persistence và khả năng nhận message trùng lặp. Không nên mặc định các semantics của hai giao thức giống nhau.

**Tình huống 4 — Nâng cấp RabbitMQ có plugin bên thứ ba:** Trước khi thay image production, cần xác định phiên bản plugin hỗ trợ đúng release RabbitMQ và OTP, xem hướng dẫn nâng cấp, kiểm tra khả năng chuyển resource và thực hiện test failover/rollback. Nếu không có bản tương thích, phải tính đến việc giữ release được hỗ trợ hoặc loại bỏ phụ thuộc plugin bằng migration có kế hoạch.

**Tình huống 5 — Metrics plugin làm tăng tải:** Số liệu chi tiết hơn có thể cải thiện vận hành nhưng cũng thêm chi phí. Cần đo tốc độ scrape, số chiều metrics, CPU/bộ nhớ, và giới hạn quyền truy cập; không phải cứ thu thập nhiều metrics hơn thì broker sẽ nhanh hơn.

## 11. Câu hỏi tự kiểm tra

1. Plugin RabbitMQ chạy phía nào: Spring JVM, Erlang/OTP broker hay bên ngoài cả hai? Nó có luôn chạy trong process hệ điều hành riêng không?
2. Khác nhau thế nào giữa plugin **đã cài**, **được bật** và **đang chạy**?
3. Vì sao publisher confirm, consumer ack, dead-letter và quorum queue không trở thành chức năng của `rabbitmq_management`?
4. Khi dùng plugin exchange type bên ngoài, những yếu tố nào có thể khiến việc nâng cấp RabbitMQ thất bại dù AMQP 0-9-1 client không thay đổi?
5. Vì sao một plugin đã bật trên node A không đủ bảo đảm hệ thống vẫn hoạt động khi client kết nối sang node B?
6. Khi kết nối MQTT producer với AMQP consumer, cần kiểm chứng những khác biệt nào về routing, QoS, ack và xử lý lỗi?
7. Nếu phải loại bỏ một plugin đã tham gia vào topology production, cần kiểm kê những resource và cách di chuyển dữ liệu nào trước khi disable?

## 12. Ghi nhớ kiến trúc

**RabbitMQ core** xử lý message theo exchange, binding, routing và queue; **plugin** bổ sung các khả năng chuyên biệt như quản trị, metrics, giao thức, liên thông hoặc một kiểu xử lý riêng. Vì plugin chạy gắn với RabbitMQ node nên lựa chọn plugin ảnh hưởng đến **khả năng nâng cấp server/Erlang, tính nhất quán của cluster, bảo mật, chi phí vận hành và cách client tương tác**. Chọn plugin theo nhu cầu, đối chiếu ma trận tương thích của đúng phiên bản, kiểm thử end-to-end và xây dựng quy trình triển khai/rollback có thể lặp lại là cách giữ hệ thống nhắn tin bất đồng bộ ổn định.
