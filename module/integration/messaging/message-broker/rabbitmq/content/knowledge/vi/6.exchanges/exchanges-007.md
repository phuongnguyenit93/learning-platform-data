# Headers exchange và điều kiện x-match all, any

Trong RabbitMQ, **exchange** nhận thông điệp từ publisher và quyết định đưa thông điệp đến queue nào theo các binding. Với `direct exchange` hoặc `topic exchange`, quyết định thường dựa vào **routing key**. Nhưng có những bài toán cần định tuyến theo *nhiều thuộc tính của thông điệp*, chẳng hạn `format=pdf`, `tier=vip` hoặc `region=apac`. **Headers exchange** được thiết kế cho kiểu định tuyến này: so khớp các cặp tên–giá trị trong **application headers** của message với các điều kiện khai báo trong **binding arguments**.

Bài thuộc chương **Exchange** của module **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ**. Trọng tâm là hai chế độ **`x-match=all`** và **`x-match=any`**, cách khai báo chúng, các tình huống nên sử dụng, cùng ví dụ gửi và nhận qua **RabbitMQ Java Client** và **Spring AMQP**. Các phần về publisher confirm, consumer acknowledgement, retry/dead-letter, quorum queue, giới hạn tải và bảo mật được liên hệ ở những chỗ cần thiết để tránh hiểu nhầm rằng định tuyến đúng đồng nghĩa xử lý đã thành công.

## 1. Tại sao cần headers exchange?

Giả sử một dịch vụ tài liệu phát thông điệp mỗi khi có tệp mới. Thông điệp có các thuộc tính:

~~~text
documentId = DOC-1001
format     = pdf
tier       = vip
region     = apac
~~~

Một nhóm xử lý chỉ muốn nhận **tài liệu PDF của khách hàng VIP**. Nhóm khác muốn nhận **mọi tài liệu PDF hoặc tài liệu của khách VIP**. Nếu đặt toàn bộ điều kiện vào routing key, producer có thể phải tự tạo nhiều biến thể như `pdf.vip.apac` và xây dựng quy ước khớp mẫu ngày càng phức tạp. Headers exchange cho phép mô tả trực tiếp các điều kiện trong binding:

- Queue `docs.pdf-vip.q` đăng ký: `format=pdf` **VÀ** `tier=vip`.
- Queue `docs.pdf-or-vip.q` đăng ký: `format=pdf` **HOẶC** `tier=vip`.

Producer chỉ cần phát thông điệp với các headers thể hiện dữ liệu cần định tuyến. Nó không phải biết tên queue hoặc tự quyết định mỗi nhóm có cần nhận hay không.

~~~mermaid
flowchart LR
    P["Document Service<br/>headers: format=pdf, tier=vip"] --> H{"Headers exchange<br/>documents.headers"}
    H -->|"x-match=all<br/>format=pdf AND tier=vip"| Q1[("docs.pdf-vip.q")]
    H -->|"x-match=any<br/>format=pdf OR tier=vip"| Q2[("docs.pdf-or-vip.q")]
    Q1 --> C1["PDF VIP Consumer"]
    Q2 --> C2["PDF or VIP Consumer"]
~~~

**Hai queue là hai đích độc lập**: khi message khớp cả hai binding, mỗi queue nhận một bản sao phù hợp với mình. Nếu nhiều consumer cùng đọc **một queue**, chúng lại chia nhau công việc trong queue đó; chúng không mặc nhiên nhận mỗi người một bản sao.

## 2. Headers exchange định tuyến như thế nào?

Publisher gọi `basic.publish` với tên exchange, routing key, message properties và payload. Với **headers exchange loại chuẩn của RabbitMQ**, các **application headers** trong message properties mới là dữ liệu được đối chiếu với binding. **Routing key không được dùng để lựa chọn queue** trong cách định tuyến này.

Quy trình:

1. Publisher gửi thông điệp đến `documents.headers`, kèm headers như `format=pdf`, `tier=vip`.
2. Broker kiểm tra từng binding của exchange này với queue hoặc exchange đích.
3. Ở mỗi binding, broker đọc argument `x-match` để xác định cách phối hợp điều kiện.
4. Nếu binding khớp, broker định tuyến message đến đích của binding.
5. Consumer nhận message từ **queue**, không nhận trực tiếp từ exchange.

| Thành phần | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| **Exchange type = headers** | Khai báo exchange | Chọn thuật toán so khớp theo headers |
| **Message headers** | `BasicProperties.headers` của message AMQP | Dữ liệu mà publisher cung cấp, ví dụ `format=pdf` |
| **Binding arguments** | Khai báo binding giữa exchange và queue | Định nghĩa điều kiện, ví dụ `format=pdf`, `tier=vip` |
| **`x-match`** | **Binding arguments**, không phải routing key | Chọn chế độ `all` hoặc `any` |
| **Routing key** | Tham số của lệnh publish | Vẫn tồn tại trong API nhưng không điều khiển so khớp của headers exchange chuẩn |
| **Queue** | Đích được binding trỏ tới | Giữ và giao message đến consumer |

Ví dụ payload JSON bên dưới **không tự động trở thành headers**:

~~~json
{
  "documentId": "DOC-1001",
  "format": "pdf",
  "tier": "vip"
}
~~~

Nếu publisher chỉ gửi JSON trong body mà **không đặt** `format` và `tier` trong **application headers**, các binding đòi hỏi hai header đó sẽ không khớp. RabbitMQ không tự phân tích JSON để lấy điều kiện định tuyến.

## 3. x-match=all: tất cả điều kiện phải khớp

Một binding trên headers exchange có arguments:

~~~json
{
  "x-match": "all",
  "format": "pdf",
  "tier": "vip"
}
~~~

Với cách hiểu thông thường, **`x-match=all` tương đương phép AND**: message phải có *tất cả* những header được yêu cầu với giá trị phù hợp. Header bổ sung ngoài điều kiện không khiến message bị từ chối.

| Headers của message | `format=pdf`? | `tier=vip`? | Khớp `all`? |
| --- | :---: | :---: | :---: |
| `format=pdf, tier=vip` | Có | Có | **Có** |
| `format=pdf, tier=regular` | Có | Không | Không |
| `format=csv, tier=vip` | Không | Có | Không |
| `format=csv, tier=regular` | Không | Không | Không |
| `format=pdf` (thiếu `tier`) | Có | Không | Không |
| `format=pdf, tier=vip, region=apac` | Có | Có | **Có** |

Mô tả bằng logic:

\[
\text{match}_{all}(m,b)=
 \bigwedge_{(k,v)\in C(b)}\big(\text{header}_m[k]=v\big)
\]

Trong đó `C(b)` là tập các điều kiện header thực sự của binding, không gồm khóa điều khiển `x-match`. Nếu một header yêu cầu vắng mặt hoặc giá trị không tương đương, điều kiện tương ứng không được thỏa mãn.

**Tình huống nên dùng:** một consumer chỉ chấp nhận message khi **đủ mọi tiêu chí**: bản PDF **và** thuộc gói VIP, tệp ảnh **và** được đánh dấu kiểm duyệt, hoặc dữ liệu thuộc một khu vực **và** một loại hợp đồng xác định.

## 4. x-match=any: chỉ cần một điều kiện khớp

Đổi `x-match` trong binding thành `any`:

~~~json
{
  "x-match": "any",
  "format": "pdf",
  "tier": "vip"
}
~~~

**`x-match=any` tương đương phép OR**: chỉ cần *ít nhất một* điều kiện header của binding khớp. Điều này mở rộng tập message được nhận đáng kể.

| Headers của message | `format=pdf`? | `tier=vip`? | Khớp `any`? |
| --- | :---: | :---: | :---: |
| `format=pdf, tier=vip` | Có | Có | **Có** |
| `format=pdf, tier=regular` | Có | Không | **Có** |
| `format=csv, tier=vip` | Không | Có | **Có** |
| `format=csv, tier=regular` | Không | Không | Không |
| `format=pdf` (thiếu `tier`) | Có | Không | **Có** |
| `format=csv` (thiếu `tier`) | Không | Không | Không |

Mô tả:

\[
\text{match}_{any}(m,b)=
 \bigvee_{(k,v)\in C(b)}\big(\text{header}_m[k]=v\big)
\]

Với `x-match=any`, một message chỉ khớp `tier=vip` **vẫn được gửi đến queue** ngay cả khi `format=csv`. Consumer **phải chấp nhận chính sách này**; đừng dùng `any` khi yêu cầu nghiệp vụ thực tế đòi hỏi tất cả điều kiện.

**Tình huống nên dùng:** một đội vận hành cần theo dõi tài liệu quan trọng nếu **là PDF hoặc thuộc khách hàng VIP**, hoặc một dịch vụ cần xử lý bất kỳ thông điệp nào thuộc **một trong một số nhóm metadata**.

## 5. So sánh all và any trên cùng một exchange

Để nhìn rõ tác dụng, tạo hai binding từ exchange `documents.headers`:

| Queue | Binding arguments | Ý nghĩa |
| --- | --- | --- |
| `docs.pdf-vip.q` | `x-match=all, format=pdf, tier=vip` | Chỉ PDF **và** VIP |
| `docs.pdf-or-vip.q` | `x-match=any, format=pdf, tier=vip` | PDF **hoặc** VIP |

Sau đó gửi năm message:

| Message | Headers | `docs.pdf-vip.q` | `docs.pdf-or-vip.q` |
| --- | --- | :---: | :---: |
| **A** | `format=pdf, tier=vip` | Nhận | Nhận |
| **B** | `format=pdf, tier=regular` | — | Nhận |
| **C** | `format=csv, tier=vip` | — | Nhận |
| **D** | `format=csv, tier=regular` | — | — |
| **E** | `format=pdf` | — | Nhận |

Nếu chưa có consumer và không có message cũ, **kỳ vọng** là:

- `docs.pdf-vip.q`: **1** message (A).
- `docs.pdf-or-vip.q`: **4** message (A, B, C, E).
- Message D không khớp binding nào trong topology giả định và có thể trở thành **unroutable**.

Số lượng thực tế thay đổi nếu đang có consumer, binding khác, alternate exchange hoặc dữ liệu còn tồn trong queue. Bảng chỉ chứng minh kết quả cho hai binding đã mô tả.

### Một số trường hợp biên

- **Header ngoài điều kiện:** `region=apac` trong message không ảnh hưởng đến binding chỉ xét `format` và `tier`.
- **Thiếu header:** với tiêu chí so sánh một giá trị cụ thể, header vắng mặt không khớp điều kiện ấy. `all` có thể trượt toàn bộ; `any` vẫn có thể khớp nhờ header khác.
- **Trùng tên header nhưng khác kiểu dữ liệu:** giá trị số nguyên `2` và chuỗi `"2"` không nên coi là tương đương. Cần chuẩn hóa kiểu trên cả publisher và binding.
- **Khác chữ hoa/chữ thường:** tránh phụ thuộc vào biến thể `PDF`/`pdf` hoặc `Tier`/`tier`; hợp đồng hệ thống nên quy định chính xác tên và giá trị.
- **Không khai báo tiêu chí:** tránh dùng binding chỉ có `x-match` mà không có điều kiện dữ liệu; hành vi và ý nghĩa nghiệp vụ dễ gây nhầm. Nếu muốn nhận toàn bộ message, **fanout exchange** hoặc một binding rõ ràng hơn thường phù hợp hơn.

## 6. Điều kiện nào được so sánh và kiểu giá trị quan trọng ra sao?

Trong AMQP 0-9-1, `headers` là một **field table**: map từ tên trường sang giá trị có kiểu như string, integer, boolean hoặc giá trị được giao thức cho phép. RabbitMQ không parse JSON body để tạo điều kiện định tuyến và cũng không tự áp dụng các phép lọc phức tạp như `price > 100`.

Với headers exchange chuẩn, điều kiện binding chủ yếu là **khớp tên header và giá trị**. Chế độ `all`/`any` điều khiển cách phối hợp các điều kiện đó.

Ví dụ về kiểu dữ liệu:

~~~text
Binding:
  x-match = all
  region  = "apac"       (string)
  level   = 2            (integer)

Message 1:
  region  = "apac"
  level   = 2            => Khớp

Message 2:
  region  = "apac"
  level   = "2"          => Không nên xem là cùng kiểu với integer 2
~~~

Để tránh kết quả bất ngờ khi có nhiều ngôn ngữ client:

1. Định nghĩa một **schema rõ ràng cho header**: tên khóa, kiểu, các giá trị hợp lệ.
2. Sử dụng kiểu thống nhất trong publisher Java, Spring AMQP và khi tạo binding qua Management UI.
3. Giữ header routing đơn giản; dữ liệu chi tiết, lớn hoặc nhạy cảm nên nằm trong payload đã được bảo vệ theo chính sách.
4. Kiểm chứng bằng message thực tế trước khi triển khai; công cụ quản trị có thể biểu diễn kiểu dữ liệu khác mã client nếu người dùng nhập không đúng định dạng.

**`x-match` là khóa điều khiển ở binding**, không phải điều kiện nghiệp vụ để publisher điền vào headers. Đặc biệt, các tên bắt đầu bằng `x-` có thể được RabbitMQ hoặc plugin sử dụng cho metadata và cơ chế đặc biệt. Nên đặt các khóa nghiệp vụ như `format`, `tier`, `region`, `schemaVersion`; không tự đặt chính sách routing phụ thuộc vào một khóa hệ thống nếu chưa hiểu ngữ nghĩa cụ thể.

### Message properties khác application headers

Một message có thể có property **`contentType=application/json`** và application header **`format=pdf`**. Chúng **không phải cùng một trường**:

~~~text
BasicProperties.contentType = "application/json"
BasicProperties.headers["format"] = "pdf"
BasicProperties.headers["tier"]   = "vip"
~~~

Binding `format=pdf` kiểm tra **application header `format`**. Nó không tự kiểm tra `contentType` hoặc một field `format` bên trong JSON body.

## 7. So sánh headers với direct, topic và fanout

| Loại exchange | Trường dùng để route | Dạng điều kiện | Khi nào thường hợp lý? |
| --- | --- | --- | --- |
| **Direct** | Routing key | Khớp chính xác chuỗi | Loại sự kiện hoặc tác vụ đơn giản |
| **Topic** | Routing key | Mẫu phân cấp với `*`, `#` | Phân loại `order.created`, `payment.failed`, ... |
| **Fanout** | Không xét routing key | Phát tới các queue đã bind | Broadcast cùng một sự kiện |
| **Headers** | Application headers | Tên–giá trị và `x-match=all/any` | Cần phối hợp nhiều thuộc tính độc lập |

Ví dụ, nếu chỉ có loại sự kiện `order.created`, topic/direct exchange thường dễ hiểu. Nếu phải lọc đồng thời `format=pdf` và `tier=vip`, headers exchange có thể diễn đạt điều kiện trực tiếp mà không cần mã hóa tất cả thông tin vào routing key.

**Không có lựa chọn mặc định luôn tốt hơn.** Headers exchange linh hoạt với thuộc tính nhưng thêm chi phí định nghĩa, so khớp và quản trị metadata. Trong nhiều hệ thống, việc chuẩn hóa một routing key ngắn và dùng topic/direct exchange giúp topology dễ theo dõi hơn. Không nên thay toàn bộ cơ chế routing đang ổn định bằng headers exchange chỉ vì có nhiều trường trong payload.

## 8. Khai báo topology bằng RabbitMQ Java Client

Ví dụ hoàn chỉnh sử dụng **RabbitMQ Java Client** (artifact `com.rabbitmq:amqp-client`) và Java có hỗ trợ `Map.of`. Giả sử RabbitMQ đang chạy ở `localhost:5672`, virtual host `orders-dev` đã tồn tại và user có quyền khai báo exchange, queue, binding tại vhost đó.

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public class HeadersExchangeDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setPort(5672);
        factory.setVirtualHost("orders-dev");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            String exchange = "documents.headers";
            String strictQueue = "docs.pdf-vip.q";
            String broadQueue = "docs.pdf-or-vip.q";

            channel.exchangeDeclare(
                exchange, BuiltinExchangeType.HEADERS, true);
            channel.queueDeclare(strictQueue, true, false, false, null);
            channel.queueDeclare(broadQueue, true, false, false, null);

            // Cùng hai điều kiện, khác cách kết hợp.
            channel.queueBind(
                strictQueue, exchange, "",
                Map.of("x-match", "all", "format", "pdf", "tier", "vip")
            );
            channel.queueBind(
                broadQueue, exchange, "",
                Map.of("x-match", "any", "format", "pdf", "tier", "vip")
            );

            String json = "{\"documentId\":\"DOC-1001\"}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);
            AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
                .messageId(UUID.randomUUID().toString())
                .contentType("application/json")
                .deliveryMode(2)
                .headers(Map.of(
                    "format", "pdf",
                    "tier", "vip",
                    "region", "apac"
                ))
                .build();

            // Exchange loại headers bỏ qua routing key khi chọn queue.
            channel.basicPublish(exchange, "", props, body);
            System.out.println("Published DOC-1001");
        }
    }
}
~~~

Những chỗ cần hiểu trong mã:

- `BuiltinExchangeType.HEADERS` tạo headers exchange. Tham số `true` khai báo exchange là **durable**; điều đó chủ yếu liên quan đến sự tồn tại của định nghĩa exchange.
- `queueDeclare(..., true, ...)` tạo các queue durable. Mỗi queue tồn tại trong **vhost** của connection.
- `queueBind(queue, exchange, "", arguments)` dùng **binding arguments** để mô tả `x-match` và các điều kiện header. Chuỗi routing key rỗng ở đây chỉ là tham số giao thức, không tham gia phép so khớp của headers exchange.
- `headers(...)` trong `BasicProperties` chứa **headers của message**, khác với arguments của binding.
- `deliveryMode(2)` đề nghị lưu message ở chế độ persistent, nhưng chỉ thuộc tính này không bảo đảm toàn bộ luồng phát/nhận an toàn.

Khi chạy ví dụ với queue chưa có message cũ và chưa có consumer, cả hai queue sẽ có **một message đang chờ** vì `format=pdf` và `tier=vip` thỏa cả `all` lẫn `any`.

### Thay đổi header để thử nghiệm

Thử thay `headers(Map.of(...))` bằng:

~~~java
// Chỉ PDF, không phải VIP:
.headers(Map.of("format", "pdf", "tier", "regular"))
~~~

Message mới **chỉ khớp queue `docs.pdf-or-vip.q`**. Tiếp đó thử `format=csv, tier=vip` rồi `format=csv, tier=regular` để đối chiếu bảng ở mục 5.

**Giới hạn của ví dụ:** mã tạo topology và publish, chưa dùng publisher confirms, xử lý unroutable, retry hoặc consumer. Khi đưa vào production, nên quản lý topology ổn định, cấu hình quyền theo vai trò và chỉ ack delivery sau khi xử lý thành công.

## 9. Cấu hình HeadersExchange và Binding trong Spring AMQP

Với Spring Boot có dependency `spring-boot-starter-amqp`, có thể khai báo exchange, queue và binding bằng các bean. Ví dụ dùng constructor của `Binding` để thấy rõ **`x-match` nằm ở binding arguments**:

~~~java
import java.util.Map;
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.HeadersExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DocumentsHeadersConfig {
    public static final String EXCHANGE = "documents.headers";
    public static final String STRICT_QUEUE = "docs.pdf-vip.q";
    public static final String BROAD_QUEUE = "docs.pdf-or-vip.q";

    @Bean
    HeadersExchange documentsHeadersExchange() {
        return new HeadersExchange(EXCHANGE, true, false);
    }

    @Bean
    Queue pdfVipQueue() {
        return QueueBuilder.durable(STRICT_QUEUE).build();
    }

    @Bean
    Queue pdfOrVipQueue() {
        return QueueBuilder.durable(BROAD_QUEUE).build();
    }

    @Bean
    Binding strictHeaderBinding() {
        return new Binding(
            STRICT_QUEUE, Binding.DestinationType.QUEUE,
            EXCHANGE, "",
            Map.of("x-match", "all", "format", "pdf", "tier", "vip")
        );
    }

    @Bean
    Binding broadHeaderBinding() {
        return new Binding(
            BROAD_QUEUE, Binding.DestinationType.QUEUE,
            EXCHANGE, "",
            Map.of("x-match", "any", "format", "pdf", "tier", "vip")
        );
    }
}
~~~

Với cấu hình `RabbitAdmin` thích hợp, Spring AMQP có thể khai báo các bean topology trên broker khi khởi tạo connection. User dùng để khai báo cần quyền phù hợp; ở production có thể khai báo topology trước trong quy trình triển khai và cấp quyền hẹp hơn cho ứng dụng chạy nghiệp vụ.

Publisher dùng `RabbitTemplate` và `MessagePostProcessor` để đặt application headers:

~~~java
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class DocumentPublisher {
    private final RabbitTemplate rabbitTemplate;

    public DocumentPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publish(String documentId, String format, String tier) {
        rabbitTemplate.convertAndSend(
            DocumentsHeadersConfig.EXCHANGE,
            "ignored.by.headers.exchange",
            documentId,
            message -> {
                var p = message.getMessageProperties();
                p.setHeader("format", format);
                p.setHeader("tier", tier);
                return message;
            }
        );
    }
}
~~~

Ví dụ gọi:

~~~java
publisher.publish("DOC-1001", "pdf", "vip");     // Cả hai queue
publisher.publish("DOC-1002", "pdf", "regular"); // Chỉ queue any
publisher.publish("DOC-1003", "csv", "vip");     // Chỉ queue any
publisher.publish("DOC-1004", "csv", "regular"); // Không khớp
~~~

**Routing key `ignored.by.headers.exchange` không làm thay đổi kết quả** trong ví dụ vì exchange là headers. Nếu đổi loại exchange thành direct/topic thì cùng một lệnh publish có thể tạo kết quả rất khác.

Một consumer đọc queue `docs.pdf-vip.q` và nhận cả headers lẫn body:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PdfVipConsumer {
    @RabbitListener(queues = DocumentsHeadersConfig.STRICT_QUEUE)
    public void handle(Message message) {
        var headers = message.getMessageProperties().getHeaders();
        String documentId = new String(
            message.getBody(), StandardCharsets.UTF_8);

        System.out.printf(
            "documentId=%s format=%s tier=%s%n",
            documentId, headers.get("format"), headers.get("tier")
        );
        // Thực hiện công việc nghiệp vụ tại đây.
        // Ném exception khi thất bại để container xử lý theo chính sách.
    }
}
~~~

Với chế độ acknowledgement `AUTO` thường dùng của Spring AMQP listener container, framework ack khi phương thức xử lý thành công; khi ném exception, retry/requeue/reject phụ thuộc cấu hình. **Headers exchange chỉ chọn đích, không quyết định lúc nào consumer được ack.**

Ví dụ Java và Spring là **hai cách thay thế nhau** để minh họa cùng một topology; không cần chạy đồng thời cả hai đoạn khai báo topology trên broker. Khi ghép vào dự án, đặt mỗi lớp `public` trong tệp Java phù hợp và đảm bảo cấu hình connection trỏ đến cùng vhost.

## 10. Thực hành trên RabbitMQ Management UI

Nếu có broker thử nghiệm đã bật plugin Management và một vhost lab riêng, có thể kiểm chứng `all` và `any` **không cần viết Java**.

### 10.1. Tạo exchange và hai queue

1. Chọn đúng **virtual host** của môi trường thực hành.
2. Tạo exchange `documents.headers` với **Type = headers**, **Durable = true**.
3. Tạo queue durable `docs.pdf-vip.q`.
4. Tạo queue durable `docs.pdf-or-vip.q`.
5. Kiểm tra cả ba tài nguyên tồn tại trong **cùng vhost**.

### 10.2. Tạo binding với `x-match=all`

Tại trang chi tiết exchange hoặc queue, tạo binding:

~~~text
From exchange: documents.headers
To queue:      docs.pdf-vip.q
Routing key:   (để trống)
Arguments:
  x-match = all     (string)
  format  = pdf     (string)
  tier    = vip     (string)
~~~

### 10.3. Tạo binding với `x-match=any`

~~~text
From exchange: documents.headers
To queue:      docs.pdf-or-vip.q
Routing key:   (để trống)
Arguments:
  x-match = any     (string)
  format  = pdf     (string)
  tier    = vip     (string)
~~~

**Chú ý:** `x-match`, `format` và `tier` ở hai bước này là **binding arguments**. Chúng không tự được gán vào message khi publisher gửi.

### 10.4. Publish và quan sát

Mở exchange `documents.headers`, dùng phần **Publish message**:

~~~text
Routing key: ignored.by.headers
Headers:
  format = pdf (string)
  tier   = vip (string)
Payload: {"documentId":"DOC-1001"}
~~~

Ở đây `ignored.by.headers` chỉ là chuỗi bất kỳ để chứng minh routing key không được dùng; có thể để trống. Trước khi thử, bảo đảm hai queue đang trống và chưa có consumer.

Kỳ vọng: **mỗi queue tăng một message**. Thử lại lần lượt:

| Lần thử | Header `format` | Header `tier` | Queue all | Queue any |
| --- | --- | --- | :---: | :---: |
| 1 | pdf | vip | +1 | +1 |
| 2 | pdf | regular | +0 | +1 |
| 3 | csv | vip | +0 | +1 |
| 4 | csv | regular | +0 | +0 |

Nếu không có consumer hay message cũ và không xóa message giữa các lần thử, kết quả tổng là **1 message ở queue all** và **3 message ở queue any**. Nếu bạn thêm thử nghiệm message chỉ có `format=pdf`, queue any tăng thêm 1 như mục 5.

Nếu ứng dụng đang consume, `messages_ready = 0` **không có nghĩa** exchange không route thành công; consumer có thể đã nhận rồi ack. Kiểm tra thêm log consumer hoặc ngừng consumer trong lúc quan sát.

### 10.5. Đọc topology bằng CLI

Trong môi trường có `rabbitmqctl` và quyền phù hợp:

~~~bash
rabbitmqctl list_exchanges -p orders-dev name type durable
rabbitmqctl list_queues -p orders-dev name messages_ready consumers
rabbitmqctl list_bindings -p orders-dev
~~~

Thay `orders-dev` bằng tên vhost thực tế nếu lab của bạn dùng tên khác. Dữ liệu binding và arguments cũng có thể kiểm tra trong Management UI. Các lệnh CLI ở trên chỉ đọc, không sửa topology.

## 11. Vì sao publish “thành công” nhưng queue không nhận?

Với message `format=csv, tier=regular`, hai binding trong lab đều không khớp. Đây không nhất thiết là lỗi mạng hoặc lỗi của consumer; exchange đơn giản không có queue đích phù hợp.

Các tình huống cần phân biệt:

| Tình huống | Hệ quả cần chú ý |
| --- | --- |
| Exchange không tồn tại ở vhost hiện tại | Publish có thể gây lỗi giao thức như `NOT_FOUND` và channel đóng |
| Exchange tồn tại nhưng không có binding khớp | Message có thể **không tới queue nào** |
| Binding khớp, queue nhận nhưng consumer đang tắt | Message có thể chờ trong queue, tùy cấu hình tài nguyên và giới hạn |
| Consumer nhận và xử lý rồi ack | Queue có thể trống dù routing hoàn toàn đúng |

Để biết message có được **route tới queue hay không**, producer có thể bật cờ `mandatory` và xử lý **publisher return**. Một **alternate exchange** phù hợp cũng có thể được cấu hình để thử định tuyến các message không có queue đích theo cơ chế bình thường.

**Publisher confirms là vấn đề khác.** Confirm báo rằng broker đã xử lý publish theo cơ chế xác nhận của RabbitMQ; không tự khẳng định message có queue nhận hoặc consumer đã xử lý thành công. Muốn bảo đảm luồng quan trọng, thường cần cả:

- Publisher confirm, theo dõi nack hoặc trạng thái chưa chắc chắn khi mất kết nối.
- Publisher returns hoặc cơ chế alternate exchange cho message không định tuyến được.
- Queue bền và lưu message phù hợp; quorum queue nếu có yêu cầu chịu lỗi của node theo điều kiện quorum.
- Consumer acknowledgement, idempotency, retry giới hạn và dead-letter queue.
- Giám sát backlog, số message return/nack, kết nối và tài nguyên broker.

## 12. Những giới hạn và sai lầm thường gặp

### 12.1. Gán `x-match` vào message thay vì binding

Nếu publisher gửi header `x-match=all` nhưng binding không có các điều kiện cần thiết, đây không phải cách yêu cầu broker tự dùng `all`. `x-match` là thiết lập của **binding**, do người khai báo topology chọn.

### 12.2. Cho rằng `any` nghĩa là khớp mọi thông điệp

`any` yêu cầu **ít nhất một điều kiện của binding khớp**. Message không có `format=pdf` và cũng không có `tier=vip` sẽ không đi vào queue any trong ví dụ.

### 12.3. Cho rằng `all` không cho phép header thừa

`all` chỉ yêu cầu các điều kiện đã khai báo phải khớp. Message có thêm `region=apac` vẫn có thể khớp binding `format=pdf, tier=vip`.

### 12.4. Nhầm dữ liệu trong body với application headers

Body JSON chứa `"format":"pdf"` không tự sinh header `format=pdf`. Hãy gán header tường minh trong `BasicProperties.headers` hoặc `MessageProperties.setHeader`.

### 12.5. Không thống nhất kiểu của header và binding

Khi điều kiện khai báo `level=2` kiểu số nguyên, publisher gửi `level="2"` kiểu chuỗi có thể không được so khớp như mong muốn. Cần hợp đồng kiểu dữ liệu, test liên ngôn ngữ và so sánh raw metadata khi gặp lỗi.

### 12.6. Nhầm `x-match=any` với ưu tiên hoặc fallback

`all` và `any` **không tạo thứ tự ưu tiên**. Nếu cùng một message khớp nhiều binding đến các queue khác nhau, broker có thể gửi đến tất cả queue đó. Đừng coi `any` là queue dự phòng chỉ nhận khi queue `all` không khớp.

### 12.7. Đưa dữ liệu nhạy cảm vào headers

Headers có thể xuất hiện trong Management UI, log hoặc DLQ. Không sử dụng mật khẩu, access token, số điện thoại hoặc dữ liệu cá nhân làm điều kiện routing nếu không thật sự cần. Dùng ID opaque và quản lý quyền truy cập theo nguyên tắc ít quyền nhất.

### 12.8. Lạm dụng headers exchange cho mọi luồng

Mỗi tổ hợp header có thể làm topology khó quan sát và kiểm thử. Nếu một routing key có cấu trúc như `order.created` đã diễn đạt tốt yêu cầu, direct/topic exchange có thể dễ bảo trì hơn. Headers exchange thích hợp khi các tiêu chí metadata **độc lập** và phối hợp `all`/`any` mang lại giá trị rõ ràng.

## 13. Vận hành và kiểm soát tải

Exchange thực hiện routing, còn **queue giữ message chờ consumer**. Khi một queue nhận lượng message lớn do binding `any` rộng hơn dự tính, backlog có thể tăng nhanh dù publisher và exchange vẫn hoạt động bình thường.

| Vấn đề | Điều nên theo dõi |
| --- | --- |
| Binding `any` quá rộng | Số message đến từng queue, routing key/header và tỷ lệ message được nhận |
| Consumer xử lý chậm | `messages_ready`, `messages_unacknowledged`, số consumer, tốc độ ack |
| Broker chịu tải | CPU, memory/disk alarm, kết nối, channel, flow control |
| Message không định tuyến được | Publisher return, alternate-exchange queue, log publisher |
| Consumer lỗi lặp | Retry count, redelivery, DLQ, thời gian xử lý |
| Cần chịu lỗi của node | Kiểu queue, replica/quorum, publisher confirm và quy trình vận hành cluster |

Không có cơ chế `x-match` nào tự giới hạn số lượng message vào queue. Khi lượng message tăng, cần kết hợp **prefetch**, concurrency, queue limit, backpressure, giám sát và kiến trúc xử lý phù hợp. Exchange và binding thuộc một **vhost** cụ thể; chúng không dùng binding của vhost khác dù trùng tên. Các vhost trong cùng cluster vẫn chia sẻ nhiều tài nguyên vật lý.

## 14. Bài tập củng cố

1. Một message có headers `format=pdf`, `tier=regular`, `region=apac`. Với binding `x-match=all, format=pdf, tier=vip`, nó có vào queue không? Nếu đổi thành `any` thì sao?
2. Với binding `x-match=all, format=pdf, tier=vip`, một message có thêm `region=eu` có bị loại chỉ vì header ngoài điều kiện không?
3. Vì sao truyền chuỗi `order.created` làm routing key không quyết định đích của headers exchange chuẩn?
4. Vì sao body `{"format":"pdf"}` không đủ để match binding `format=pdf` nếu không có application header?
5. Nếu message có `level="2"` dạng chuỗi nhưng binding khai báo số nguyên `2`, bạn sẽ kiểm tra vấn đề nào?
6. Hai queue cùng khớp một message qua `x-match=all` và `x-match=any`. Đây có phải kiểu queue dự phòng ưu tiên không? Hệ quả của việc hai consumer cùng thực hiện một tác dụng nghiệp vụ là gì?
7. Publisher nhận confirm nhưng queue không tăng. Những khả năng nào phải kiểm tra trước khi kết luận RabbitMQ làm mất message?
8. Khi nào nên chọn direct/topic exchange thay vì headers exchange cho hệ thống nhiều dịch vụ?

## 15. Tài liệu tham khảo

- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): các loại exchange, binding và routing.
- [RabbitMQ — AMQP 0-9-1 concepts](https://www.rabbitmq.com/tutorials/amqp-concepts): exchange, queue, binding và metadata.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish, mandatory và message không định tuyến.
- [RabbitMQ — Publisher confirms](https://www.rabbitmq.com/docs/confirms): xác nhận publish và acknowledgement của consumer.
- [RabbitMQ Java Client API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/): khai báo exchange, binding và BasicProperties.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): HeadersExchange, Binding và RabbitTemplate.

### Ghi nhớ

**Headers exchange định tuyến theo các cặp tên–giá trị trong application headers của message**, được so khớp với điều kiện khai báo ở **binding arguments**. Với **`x-match=all`**, mọi điều kiện đều phải đúng; với **`x-match=any`**, chỉ cần ít nhất một điều kiện đúng. Routing key không điều khiển kết quả của headers exchange chuẩn, và `x-match` được đặt ở binding chứ không phải body hoặc message headers. Định tuyến đúng mới là bước đầu: hệ thống RabbitMQ tin cậy còn cần publisher confirms/returns, consumer acknowledgements, retry/DLQ, queue phù hợp, giới hạn tải, bảo mật và giám sát broker/cluster.
