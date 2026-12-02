# Virtual host và phạm vi cô lập tài nguyên

Trong RabbitMQ, **virtual host (vhost)** là một không gian tên logic dành cho tài nguyên nhắn tin. Các ứng dụng kết nối tới cùng một RabbitMQ broker hoặc cluster có thể sử dụng những vhost khác nhau, từ đó tách riêng exchange, queue, binding và quyền truy cập. Đây là một cơ chế quan trọng khi xây dựng hệ thống nhắn tin bất đồng bộ bằng Java hoặc Spring AMQP, nhất là khi nhiều ứng dụng, môi trường hoặc nhóm vận hành cùng dùng một cụm RabbitMQ.

Tuy nhiên, **cô lập logic không đồng nghĩa cô lập tài nguyên máy chủ**: các vhost cùng cụm vẫn dùng chung CPU, RAM, đĩa, mạng, tiến trình broker và nhiều giới hạn vận hành. Nắm rõ ranh giới này giúp thiết kế quyền truy cập đúng, tránh gửi nhầm thông điệp và lựa chọn kiến trúc phù hợp với yêu cầu bảo mật, tải và độ sẵn sàng.

## 1. Bài toán: nhiều ứng dụng cùng dùng RabbitMQ

Giả sử tổ chức có hệ thống đơn hàng với hai môi trường:

- **Development**: các lập trình viên thử nghiệm publisher, consumer, retry và dead-letter queue.
- **Production**: xử lý sự kiện đơn hàng thật, gửi thông báo thật và cần bảo đảm độ ổn định.

Cả hai môi trường đều có exchange tên **orders.events**, queue tên **orders.notification** và routing key **order.created**. Nếu các ứng dụng cùng thao tác trên một không gian tài nguyên, lập trình viên có thể vô tình tiêu thụ thông điệp production, sửa binding hoặc xóa queue đang được hệ thống thật sử dụng.

RabbitMQ cho phép tạo hai virtual host:

- **orders-dev**: các exchange và queue phục vụ thử nghiệm.
- **orders-prod**: các exchange và queue phục vụ vận hành thật.

Hai vhost có thể chứa tài nguyên **trùng tên** mà vẫn là hai tài nguyên khác nhau. Publisher ở **orders-dev** không tự động đưa thông điệp vào queue ở **orders-prod**.

~~~mermaid
flowchart TB
    subgraph C["RabbitMQ cluster: tài nguyên vật lý dùng chung"]
        subgraph DEV["Virtual host: orders-dev"]
            ED["Exchange: orders.events"]
            QD[("Queue: orders.notification")]
            ED -->|"binding order.created"| QD
        end
        subgraph PROD["Virtual host: orders-prod"]
            EP["Exchange: orders.events"]
            QP[("Queue: orders.notification")]
            EP -->|"binding order.created"| QP
        end
    end
    PD["Publisher DEV"] --> ED
    PP["Publisher PROD"] --> EP
    QD --> CD["Consumer DEV"]
    QP --> CP["Consumer PROD"]
~~~

Sơ đồ minh họa **ranh giới định tuyến theo vhost**. Nó không thể hiện hai hệ thống RabbitMQ độc lập: cả hai đang sử dụng cùng một cụm.

## 2. Virtual host là gì trong kiến trúc RabbitMQ?

Một **vhost** là phạm vi mà RabbitMQ dùng để tổ chức, tìm kiếm và kiểm soát quyền truy cập tài nguyên. Có thể hình dung tương tự một namespace có kiểm soát quyền, nhưng không nên coi đó là một máy chủ ảo với tài nguyên phần cứng riêng.

| Thành phần | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| **Virtual host** | Trong một RabbitMQ cluster | Không gian tên logic cho tài nguyên nhắn tin |
| **Exchange** | Thuộc một vhost | Định tuyến thông điệp đến queue cùng vhost |
| **Queue** | Thuộc một vhost | Lưu và phân phối thông điệp cho consumer được phép |
| **Binding** | Trong một vhost | Nối exchange với queue hoặc exchange khác thuộc cùng vhost |
| **Policy** | Gắn với một vhost | Áp dụng cấu hình theo mẫu tên tài nguyên trong vhost đó |
| **Quyền configure/write/read** | Theo cặp user và vhost | Quy định thao tác được phép trên tài nguyên của vhost |
| **User và mật khẩu** | Cấp cluster | Một user có thể được cấp quyền trên không, một hoặc nhiều vhost |
| **Node, CPU, RAM, đĩa, mạng** | Cấp hạ tầng/cluster | Không được tách cứng chỉ nhờ tạo vhost |

RabbitMQ thường có vhost mặc định tên **/**. Đây là *tên vhost*, không phải đường dẫn thư mục. Khi dùng URI kết nối AMQP, ký tự dấu gạch chéo của tên vhost mặc định thường xuất hiện ở dạng URL-encoded **%2F**.

Trong mô hình AMQP 0-9-1, client chọn vhost lúc mở **connection**, thông qua bước mở kết nối ở cấp giao thức. Các **channel** tạo trong connection đó hoạt động trong phạm vi vhost đã chọn. Muốn làm việc ở vhost khác, ứng dụng cần một connection khác với cấu hình vhost tương ứng; không thể thay vhost của một channel đang mở.

### Những gì cùng tên nhưng không cùng tài nguyên

Ví dụ:

| Vhost | Loại | Tên | Tài nguyên thực tế |
| --- | --- | --- | --- |
| orders-dev | Exchange | orders.events | Exchange dành cho dev |
| orders-prod | Exchange | orders.events | Exchange riêng dành cho prod |
| orders-dev | Queue | orders.notification | Queue dành cho dev |
| orders-prod | Queue | orders.notification | Queue riêng dành cho prod |

Tên **orders.notification** không đủ để xác định duy nhất một queue trong toàn cluster. Khi kiểm tra log hoặc bảng giám sát, cần xem **cả tên vhost và tên queue/exchange**.

## 3. Ranh giới cô lập: vhost bảo vệ được điều gì?

### 3.1. Cô lập namespace và định tuyến

Publisher đang kết nối tới vhost **orders-dev** chỉ publish vào exchange thuộc **orders-dev**. Binding ở đây chỉ có thể nối các tài nguyên trong vhost tương ứng; nó không tự nối đến queue **orders-prod**. Ngay cả khi hai vhost có exchange, queue và routing key cùng tên, chúng vẫn hoạt động độc lập về mặt định tuyến.

Một **topic exchange** tên **orders.events** tại **orders-dev** có thể dùng routing key **order.created** và binding **order.\***. Cùng tên exchange và routing key đó tại **orders-prod** vẫn là luồng khác.

**Dead-letter exchange (DLX)** được cấu hình cho queue cũng được tra cứu trong vhost của queue đó. Chỉ khai báo tên DLX giống ở vhost khác sẽ không khiến thông điệp lỗi đi xuyên vhost.

### 3.2. Cô lập quyền truy cập

Một tài khoản có thể được cấp quyền đọc queue ở **orders-dev** nhưng không có quyền nào ở **orders-prod**. Nếu tài khoản đăng nhập thành công ở cấp cluster nhưng không được phép truy cập vhost đã chọn, kết nối vẫn bị từ chối.

Điều này giúp giảm nguy cơ ứng dụng thử nghiệm truy cập nhầm thông điệp production. Việc cấp quyền cần thực hiện tường minh và tuân theo nguyên tắc **ít quyền nhất (least privilege)**.

### 3.3. Cô lập cấu hình ở mức tài nguyên

Các queue, exchange, binding và nhiều policy liên quan tài nguyên được định nghĩa theo vhost. Nhờ vậy, môi trường dev có thể dùng queue ngắn hạn, còn production dùng quorum queue hoặc cấu hình DLX và giới hạn hàng đợi riêng.

Ví dụ: policy giới hạn chiều dài queue trong **orders-dev** không mặc nhiên áp dụng cho queue cùng tên ở **orders-prod**. Cần thiết lập chính sách theo đúng vhost và xác nhận kết quả thực tế.

### 3.4. Những gì virtual host **không** cô lập

Tạo hai vhost **không** tạo thêm hai RabbitMQ broker độc lập, không cấp CPU/RAM/đĩa riêng cho mỗi vhost và không loại bỏ cạnh tranh tài nguyên.

Ví dụ: consumer ngừng hoạt động khiến queue ở **orders-dev** phình lớn, làm tăng sử dụng đĩa trên một node. Broker có thể kích hoạt cảnh báo dung lượng đĩa hoặc flow control, ảnh hưởng tới publisher ở **orders-prod** dù chúng nằm trong vhost khác.

Tương tự, lỗi ở node, sự cố mạng, khởi động lại broker, áp lực bộ nhớ hoặc cấu hình cluster có thể tác động nhiều vhost. **Quorum queue** có thể sao chép dữ liệu giữa các node theo cấu hình, nhưng bản thân việc queue thuộc vhost nào không tạo thêm một miền chịu lỗi độc lập.

> **Nguyên tắc thiết kế:** dùng vhost để phân tách không gian tên và kiểm soát truy cập. Nếu cần ranh giới bảo mật, năng lực vận hành hoặc độ sẵn sàng mạnh hơn, hãy đánh giá việc dùng cluster/hạ tầng riêng.

## 4. Xác thực và phân quyền trong từng vhost

RabbitMQ phân biệt **authentication** (xác định client là ai) và **authorization** (client được thao tác ở đâu, với tài nguyên nào).

Quyền truy cập tài nguyên AMQP thường gồm ba nhóm:

| Quyền | Mục đích phổ biến | Ví dụ |
| --- | --- | --- |
| **configure** | Khai báo hoặc xóa queue/exchange và một số thao tác cấu hình liên quan | Tạo queue orders.notification |
| **write** | Publish vào exchange; tham gia một số thao tác liên quan binding | Gửi sự kiện vào orders.events |
| **read** | Tiêu thụ hoặc đọc thông điệp từ queue; tham gia một số thao tác liên quan binding | Đọc orders.notification |

Mỗi nhóm quyền được biểu diễn bằng **biểu thức chính quy (regular expression)** áp lên tên tài nguyên thích hợp. Không nên hiểu ba quyền chỉ tương ứng với ba lệnh duy nhất: các thao tác như **queue.bind** có thể cần kết hợp quyền trên queue và exchange. Chi tiết phải theo thao tác AMQP cụ thể.

Giả sử tài nguyên đã được người vận hành hoặc tài khoản bootstrap tạo sẵn:

| Tài khoản | Vhost | configure | write | read |
| --- | --- | --- | --- | --- |
| orders-publisher | orders-prod | Không cần tạo tài nguyên | Exchange orders.events | Không cần tiêu thụ queue |
| notification-consumer | orders-prod | Không cần tạo tài nguyên | Không cần publish | Queue orders.notification |
| dev-worker | orders-dev | Theo nhu cầu thử nghiệm | Theo nhu cầu thử nghiệm | Theo nhu cầu thử nghiệm |

Trên môi trường thật, tách tài khoản **khai báo topology** khỏi tài khoản **chạy nghiệp vụ** sẽ giúp hạn chế ứng dụng tự sửa queue và exchange ngoài ý muốn.

### Ví dụ quản trị bằng rabbitmqctl

Các lệnh sau minh họa trên máy hoặc môi trường có công cụ **rabbitmqctl** cùng quyền quản trị cần thiết:

~~~bash
# Tạo hai vhost độc lập về namespace.
rabbitmqctl add_vhost orders-dev
rabbitmqctl add_vhost orders-prod

# Kiểm tra danh sách vhost.
rabbitmqctl list_vhosts name

# Cấp quyền cho các user đã được tạo trước qua quy trình an toàn.
# Biểu thức ^$ được dùng để không khớp tên tài nguyên thông thường.
rabbitmqctl set_permissions -p orders-prod orders-publisher \
  "^$" "^orders\.events$" "^$"

rabbitmqctl set_permissions -p orders-prod notification-consumer \
  "^$" "^$" "^orders\.notification$"

# Đọc lại quyền trên vhost.
rabbitmqctl list_permissions -p orders-prod
rabbitmqctl list_user_permissions orders-publisher
~~~

**Lưu ý cho ví dụ:** hai tài khoản phải tồn tại trước khi cấp quyền; thông tin đăng nhập cần được cấp phát và lưu trong hệ thống quản lý secret, tránh để mật khẩu thật trong tài liệu hoặc lịch sử shell. Các mẫu quyền trên chỉ minh họa **publisher/consumer sử dụng topology đã được tạo sẵn**. Nếu ứng dụng hoặc **RabbitAdmin** của Spring AMQP tự declare exchange, queue hoặc binding khi khởi động, nó cần các quyền bổ sung thích hợp; nếu không, bước declare sẽ bị từ chối.

Exchange mặc định của AMQP có tên rỗng và RabbitMQ áp dụng một số quy tắc quyền đặc thù cho thao tác với nó. Vì thế, không nên dùng **^$** như một khẳng định tuyệt đối rằng tài khoản không bao giờ có thao tác nào liên quan exchange mặc định. Với hệ thống cần cô lập chặt, hãy kiểm tra quyền thực tế trên cả đường publish thông thường và đường publish qua default exchange, đồng thời ưu tiên exchange được đặt tên rõ ràng.

**User được quản lý ở cấp cluster**, còn quyền được cấp theo từng vhost. Do đó, một user có thể được cấp quyền lên nhiều vhost, hoặc bị từ chối tất cả vhost. Các **user tag** như quyền truy cập giao diện quản trị không thay thế quyền configure/write/read trên dữ liệu AMQP; cũng không nên phát tài khoản quản trị cho ứng dụng nghiệp vụ.

Với **topic exchange**, RabbitMQ còn có cơ chế **topic permissions** để giới hạn các routing key được phép publish hoặc consume trong những trường hợp áp dụng. Đây là lớp kiểm soát bổ sung, không phải cách thay thế việc cấp quyền vhost và tài nguyên.

## 5. Client chọn vhost khi kết nối như thế nào?

### 5.1. RabbitMQ Java Client

Ví dụ dưới đây cho thấy vhost được chọn tại thời điểm mở connection:

~~~java
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ConnectToRabbitMq {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbitmq.internal");
        factory.setPort(5672);
        factory.setVirtualHost("orders-prod");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection()) {
            System.out.println("Connected to orders-prod");
        }
    }
}
~~~

Trong ví dụ, **orders-prod** là giá trị vhost. Đặt sai vhost có thể khiến kết nối bị từ chối hoặc, nguy hiểm hơn, kết nối thành công vào một vhost khác mà tài khoản cũng được cấp quyền. Vì vậy, nên cấu hình vhost theo từng môi trường và ghi nhận tên vhost trong log cấu hình kết nối (không ghi mật khẩu).

Khi yêu cầu bảo mật đường truyền, cần bật **TLS** và cấu hình chứng chỉ, xác thực máy chủ phù hợp. Port **5672** trong ví dụ thường dành cho AMQP không mã hóa; triển khai TLS thường dùng listener như **5671**, tùy cấu hình broker. Vhost **không** tự mã hóa kết nối.

### 5.2. Spring Boot và Spring AMQP

Trong ứng dụng Spring Boot, vhost được chỉ định trong cấu hình RabbitMQ:

~~~yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: orders-prod
    # Nạp tên đăng nhập và mật khẩu từ secret/environment.
    # Ví dụ: SPRING_RABBITMQ_USERNAME và SPRING_RABBITMQ_PASSWORD.
~~~

Với một **ConnectionFactory** thông thường, các RabbitTemplate và listener container sử dụng connection factory đó đều làm việc trong cùng vhost.

Ví dụ publisher và consumer dùng topology đã được khai báo:

~~~java
@Service
public class OrderEventPublisher {
    private final RabbitTemplate rabbitTemplate;

    public OrderEventPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String orderId) {
        rabbitTemplate.convertAndSend(
            "orders.events", "order.created", orderId
        );
    }
}

@Component
public class NotificationConsumer {
    @RabbitListener(queues = "orders.notification")
    public void handle(String orderId) {
        System.out.println("Process order notification: " + orderId);
    }
}
~~~

Đây là mã minh họa cách sử dụng tài nguyên trong vhost đã cấu hình, chưa phải một ví dụ production đầy đủ. Trong ứng dụng thực tế cần xử lý lỗi, xác nhận, idempotency, kết nối lại và bảo mật dữ liệu. **Publisher confirm** xác nhận broker tiếp nhận trách nhiệm với thông điệp theo cơ chế confirm; **consumer acknowledgement** xác nhận việc tiêu thụ ở phía consumer. Hai cơ chế không tạo ra đường truyền xuyên vhost và không thể thay thế việc chọn đúng vhost hoặc đúng binding.

Nếu một ứng dụng phải giao tiếp với **orders-dev** và **orders-prod** đồng thời, cần thiết kế **ConnectionFactory riêng** cho mỗi vhost và liên kết từng RabbitTemplate/listener với connection factory thích hợp. Không nên dùng một kết nối rồi giả định có thể chuyển vhost cho từng lệnh publish.

## 6. Vhost và vòng đời của exchange, queue, binding

Các tài nguyên được tạo và sử dụng trong ngữ cảnh vhost hiện tại. Với một exchange tên **orders.events**:

1. Publisher kết nối tới **orders-prod**.
2. Publisher publish vào **orders.events** với routing key **order.created**.
3. RabbitMQ tra cứu exchange tên **orders.events** trong **orders-prod**.
4. Exchange áp dụng binding trong **orders-prod** và định tuyến tới queue tương ứng.
5. Consumer kết nối tới **orders-prod** mới có thể tiêu thụ queue ấy, nếu được cấp quyền.

Nếu exchange chỉ tồn tại ở **orders-dev**, publisher ở **orders-prod** không thể dùng exchange đó chỉ bằng cách nêu cùng tên. Lỗi có thể thể hiện dưới dạng **NOT_FOUND** khi tham chiếu tài nguyên chưa tồn tại hoặc **ACCESS_REFUSED** khi không đủ quyền, tùy thao tác và trạng thái thực tế.

**Mỗi vhost có các exchange dựng sẵn theo cơ chế RabbitMQ**, bao gồm default exchange và các exchange hệ thống phù hợp. Điều này không làm chúng trở thành một exchange dùng chung giữa các vhost.

Một lưu ý quan trọng trong triển khai:

- **Durable exchange/queue** quyết định đặc tính tồn tại của định nghĩa tài nguyên qua lần khởi động lại broker theo quy tắc của RabbitMQ.
- **Persistent message**, publisher confirm và queue phù hợp mới góp phần xác định mức bảo đảm lưu thông điệp.
- **Vhost** quyết định phạm vi namespace và quyền, không tự biến queue thành durable hoặc bảo đảm publisher sẽ không mất sự kiện.
- **Quorum queue** vẫn thuộc một vhost cụ thể nhưng replica của nó được bố trí trên các node của cluster theo cấu hình; không có cơ chế quorum riêng chỉ vì một vhost mới được tạo.

## 7. Thiết kế vhost theo môi trường, ứng dụng và tenant

Không có một quy tắc đặt vhost tối ưu cho mọi tổ chức. Quyết định phụ thuộc mức độ chia sẻ tài nguyên, yêu cầu bảo mật và chi phí vận hành.

| Phương án | Lợi ích | Giới hạn hoặc điểm cần chú ý |
| --- | --- | --- |
| Một vhost cho môi trường dev, một vhost cho test | Cách ly tên và quyền, phù hợp thử nghiệm hoặc hạ tầng dùng chung | Nếu cùng cluster, tải dev có thể ảnh hưởng test |
| Một vhost cho từng sản phẩm hoặc bounded context | Dễ gán chủ sở hữu, policy và tài khoản theo miền nghiệp vụ | Tích hợp giữa các miền cần thiết kế bridge hoặc publish lại |
| Một vhost cho từng tenant | Tách namespace và quyền theo tenant | Nhiều vhost làm tăng chi phí cấu hình, giám sát và quản trị; không tách tài nguyên vật lý |
| Cluster riêng cho workload quan trọng | Phân tách vận hành, nâng cấp, tài nguyên và miền lỗi mạnh hơn | Tốn hạ tầng và công sức quản trị hơn |

Trong nhiều hệ thống, vhost được đặt theo mẫu **tên-sản-phẩm-môi-trường**, ví dụ **billing-dev**, **billing-staging**, **billing-prod**. Đây là một quy ước quản trị, không phải yêu cầu bắt buộc của RabbitMQ.

**Production và development trên cùng cluster** chỉ phù hợp khi tổ chức chấp nhận khả năng cạnh tranh tài nguyên và ảnh hưởng vận hành. Với hệ thống quan trọng hoặc dữ liệu nhạy cảm, nên đánh giá việc tách cluster/hạ tầng riêng, phân quyền mạng, quản lý secret và giám sát độc lập.

**Một vhost cho mỗi người dùng cuối** thường tạo gánh nặng không cần thiết. Khi số tenant lớn, việc áp dụng kiểm soát truy cập ở tầng ứng dụng và tách môi trường/hạ tầng theo mức yêu cầu bảo vệ có thể hợp lý hơn. Không nên cho rằng tạo hàng nghìn vhost tự giải quyết bài toán an toàn dữ liệu đa tenant.

## 8. Giới hạn tải và vận hành: vhost không phải hạn mức tài nguyên vật lý

RabbitMQ có các công cụ giám sát và hạn chế việc tạo/quản lý tài nguyên. Tùy phiên bản và cấu hình, có thể đặt **vhost limits** như số kết nối hoặc số queue tối đa cho một vhost. Đây là biện pháp giảm nguy cơ bùng nổ số lượng đối tượng, **không phải bảo đảm mỗi vhost có một phần CPU, RAM hay băng thông cố định**.

Ví dụ một môi trường thử nghiệm liên tục sinh queue mới hoặc consumer bị ngừng trong thời gian dài:

| Hiện tượng | Điều cần giám sát hoặc giới hạn |
| --- | --- |
| Số queue tăng không kiểm soát | Đếm queue theo vhost, quy trình dọn dẹp, giới hạn số queue khi phù hợp |
| Backlog tăng nhanh | messages_ready, tốc độ publish/ack, tuổi thông điệp, dung lượng queue |
| Consumer giữ nhiều thông điệp chưa ack | messages_unacknowledged, prefetch, thời gian xử lý |
| Đĩa hoặc RAM của broker cạn | Cảnh báo disk/memory cấp node, giới hạn tải publisher, kiểm soát nguồn phát |
| Nhiều kết nối từ client | Số connection theo vhost/user, connection pool, giới hạn kết nối |

Ví dụ cách kiểm tra tài nguyên theo vhost bằng CLI:

~~~bash
rabbitmqctl list_vhosts name
rabbitmqctl list_queues -p orders-dev name messages_ready messages_unacknowledged consumers
rabbitmqctl list_queues -p orders-prod name messages_ready messages_unacknowledged consumers
rabbitmqctl list_exchanges -p orders-prod name type durable
rabbitmqctl list_permissions -p orders-prod
~~~

Khi quan sát dashboard, cần hiển thị **vhost + tên queue + node + mức backlog** để phát hiện trường hợp queue cùng tên thuộc các môi trường khác nhau. Các cảnh báo quan trọng như disk alarm hoặc memory alarm có thể ảnh hưởng publisher trên toàn node, không chỉ vhost tạo ra áp lực tải.

Các chính sách **retry, dead-letter, TTL, max-length** và lựa chọn **classic/quorum queue** vẫn cần được thiết kế cụ thể cho workload. Vhost không tự đặt retry và không bảo đảm consumer acknowledgement đúng thời điểm.

## 9. Truyền thông điệp giữa hai vhost

**Không thể tạo binding AMQP thông thường trực tiếp từ exchange của vhost A sang queue của vhost B.** Nếu thật sự cần gửi dữ liệu giữa hai vhost, phải có một thành phần sử dụng kết nối thích hợp ở cả hai phía.

Những cách thường gặp:

1. **Ứng dụng trung gian:** consumer đọc queue thuộc vhost nguồn, sau đó publisher gửi một thông điệp mới vào exchange thuộc vhost đích.
2. **RabbitMQ Shovel:** nếu plugin và cấu hình môi trường hỗ trợ, có thể thiết lập chuyển thông điệp giữa các endpoint RabbitMQ bằng các kết nối riêng.
3. **RabbitMQ Federation:** có thể dùng khi yêu cầu liên kết trao đổi thông điệp giữa các broker hoặc vhost phù hợp với mô hình và khả năng của plugin.

~~~mermaid
flowchart LR
    QA[("orders-dev / export.q")] --> BR["Relay / Shovel"]
    BR --> EX["orders-prod / import.events"]
    EX --> QB[("orders-prod / import.q")]
~~~

Việc chuyển thông điệp xuyên vhost cần thiết kế **định danh sự kiện, định dạng dữ liệu, quyền publish/consume, xác nhận, retry, trùng lặp và kiểm toán**. Đặc biệt, không nên thiết lập bridge từ dev sang prod chỉ vì hai queue có tên giống nhau: bridge là một kênh cấp quyền truyền dữ liệu có chủ đích.

## 10. Những sai sót thường gặp

### Chọn nhầm vhost lúc khởi động

Ứng dụng kết nối thành công nhưng không nhận được thông điệp vì đang ở **/** thay vì **orders-prod**. Nếu tài nguyên cùng tên tồn tại ở cả hai nơi, lỗi càng khó thấy.

**Cách kiểm tra:** so sánh cấu hình vhost của ConnectionFactory với vhost được hiển thị tại management UI hoặc CLI; kiểm tra queue, exchange, binding và user permissions trong **chính vhost đó**.

### Đăng nhập được nhưng bị từ chối thao tác

Tài khoản đã có mật khẩu hợp lệ nhưng thiếu quyền trong vhost, thiếu quyền trên resource hoặc thiếu quyền cần thiết để tạo binding.

**Cách kiểm tra:** đối chiếu user, vhost, ba regex configure/write/read, thao tác AMQP đang chạy và phần tự động khai báo topology của Spring AMQP. Không giải quyết bằng cách cấp bừa quyền **.\*** trên mọi vhost.

### Nhầm quyền sử dụng với quyền quản trị

Một tài khoản chỉ cần consume queue lại được cấp quyền xóa/declare toàn bộ tài nguyên. Hoặc tài khoản có tag management được tưởng là mặc nhiên có quyền đọc tất cả queue.

**Cách phòng tránh:** tách tài khoản runtime và tài khoản quản trị/topology, cấp quyền trên vhost và tên tài nguyên cụ thể, định kỳ rà soát quyền và thu hồi tài khoản không còn dùng.

### Xem vhost như một hàng rào tài nguyên vật lý

Một đội dùng vhost riêng nhưng tạo tải đủ lớn để broker gặp disk alarm, khiến đội khác bị ảnh hưởng.

**Cách phòng tránh:** giám sát và giới hạn tải, đặt ngưỡng cảnh báo, cấu hình queue phù hợp, thử nghiệm tình huống broker quá tải; dùng cluster riêng khi yêu cầu cô lập mạnh.

### Xóa vhost để “dọn môi trường”

**Xóa vhost là thao tác phá hủy**: các queue, exchange, binding và thông điệp đang lưu trong vhost đó có thể bị xóa cùng tài nguyên. Backup định nghĩa topology không đồng nghĩa backup nội dung thông điệp. Không nên xóa vhost production khi chưa có kế hoạch dữ liệu và khôi phục được kiểm chứng.

Nếu cần di chuyển từ vhost cũ sang vhost mới, không thể chỉ “đổi tên” vhost trong cấu hình client rồi kỳ vọng toàn bộ hàng đợi và thông điệp đi theo. Cần thiết kế lại topology đích, quyền, cách chuyển hoặc xử lý backlog, thời điểm chuyển publisher/consumer và phương án rollback phù hợp.

## 11. Thực hành kiểm chứng phạm vi cô lập

**Mục tiêu:** quan sát hai vhost có queue/exchange trùng tên nhưng không nhận lẫn thông điệp.

**Chuẩn bị:** RabbitMQ thử nghiệm có quyền tạo vhost, một công cụ quản trị như management UI hoặc rabbitmqctl, và một publisher/consumer AMQP đơn giản. Không thực hiện trên cluster production.

1. Tạo hai vhost **orders-dev** và **orders-prod**. Cấp cho hai tài khoản thử nghiệm quyền tương ứng với từng vhost.
2. Trong **mỗi vhost**, khai báo topic exchange **orders.events**, queue **orders.notification**, binding bằng routing key **order.created**. Có thể dùng management UI hoặc chương trình khởi tạo topology với tài khoản phù hợp.
3. Kết nối publisher tới **orders-dev** và gửi thông điệp chứa mã **DEV-001** vào exchange **orders.events**, routing key **order.created**.
4. Kiểm tra **orders.notification** tại **orders-dev** có thông điệp. Xác nhận queue cùng tên tại **orders-prod** không tăng chỉ bởi lần publish này.
5. Kết nối publisher tới **orders-prod** và gửi **PROD-001**. Xác nhận thông điệp chỉ đến queue ở vhost production.
6. Thử dùng tài khoản chỉ có quyền ở **orders-dev** để mở connection vào **orders-prod**; quan sát lỗi bị từ chối truy cập. Không dùng tài khoản quản trị cho bước thử này.
7. Đọc lại số message và quyền của hai vhost qua CLI hoặc dashboard. Sau bài lab, dọn **các tài nguyên thử nghiệm** theo đúng phạm vi và quy trình của môi trường đó.

Kết quả mong đợi:

| Thao tác | orders-dev / orders.notification | orders-prod / orders.notification |
| --- | --- | --- |
| Publish DEV-001 vào orders-dev | Nhận DEV-001 | Không nhận DEV-001 |
| Publish PROD-001 vào orders-prod | Không nhận PROD-001 | Nhận PROD-001 |
| User chỉ được cấp quyền dev mở connection vào prod | Không liên quan | Bị từ chối truy cập |

Nếu có consumer đang hoạt động, thông điệp có thể được nhận và ack nhanh nên không còn nằm trong **messages_ready**. Khi kiểm chứng, có thể tạm dừng consumer hoặc quan sát log tiêu thụ cùng với số liệu queue để không kết luận sai rằng thông điệp chưa từng đến.

## 12. Câu hỏi tự đánh giá

1. Nếu exchange và queue cùng tên xuất hiện ở hai vhost khác nhau, một publisher ở vhost thứ nhất có thể tự định tuyến tới queue ở vhost thứ hai không? Vì sao?
2. Tại sao một user đăng nhập thành công vào RabbitMQ vẫn có thể bị từ chối mở connection tới một vhost cụ thể?
3. Spring AMQP dùng vhost nào khi RabbitTemplate và @RabbitListener cùng được cấu hình với một ConnectionFactory? Cần làm gì nếu ứng dụng phải dùng hai vhost?
4. Khi queue thuộc **orders-dev** sử dụng gần hết đĩa của node, vhost **orders-prod** có chắc chắn không bị ảnh hưởng không? Hãy giải thích.
5. Tại sao nên tách tài khoản khai báo topology khỏi tài khoản publisher/consumer chạy nghiệp vụ?
6. Vì sao không nên xóa một vhost chỉ để thử nghiệm lại một ứng dụng production? Khi cần chuyển vhost, phải lên kế hoạch cho những gì?

### Ghi nhớ

**Virtual host là ranh giới logic cho namespace, routing, định nghĩa tài nguyên và phân quyền**, giúp nhiều ứng dụng hoặc môi trường dùng RabbitMQ có tổ chức và giảm thao tác nhầm. Vhost được chọn ngay khi thiết lập connection; mọi exchange, queue, binding và thao tác AMQP trên connection đó nằm trong vhost tương ứng. Các vhost vẫn **chia sẻ tài nguyên và miền lỗi của cluster**, vì vậy thiết kế production phải kết hợp phân quyền ít nhất, giới hạn tải, giám sát, bảo mật kết nối, chính sách queue và lựa chọn hạ tầng phù hợp. Hiểu đúng vhost là nền tảng để tiếp tục triển khai exchange, queue, binding, routing, publisher confirm, consumer acknowledgement, retry, dead-letter và quorum queue an toàn trong Java hoặc Spring AMQP.
