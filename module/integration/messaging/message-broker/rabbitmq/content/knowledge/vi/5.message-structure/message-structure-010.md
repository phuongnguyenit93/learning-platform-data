# Kích thước thông điệp, giới hạn broker và chi phí sao chép trong RabbitMQ

## 1. Vì sao kích thước message là quyết định kiến trúc?

Trong hệ thống nhắn tin bất đồng bộ bằng RabbitMQ, một message thường mang sự kiện, lệnh hoặc kết quả xử lý. Với dữ liệu nhỏ như `OrderCreated`, broker có thể chuyển rất nhiều message mỗi giây. Nhưng nếu publisher nhúng cả hóa đơn PDF, ảnh sản phẩm, bảng dữ liệu hàng chục megabyte hoặc nội dung base64 vào message, cùng topology đó có thể tăng độ trễ, tiêu tốn RAM, băng thông, disk I/O và làm backlog lớn nhanh.

Kích thước body còn ảnh hưởng đến **exchange, queue, binding và routing**: một message được route đến nhiều queue có thể làm tổng khối lượng dữ liệu phải lưu và phân phối tăng nhiều lần. Nếu là quorum queue trong một cluster, cơ chế nhân bản còn phát sinh thêm truyền tải và ghi dữ liệu giữa các node. Consumer cũng cần tài nguyên để nhận, giải mã và xử lý message; cơ chế **prefetch** giới hạn số message chưa ack, chứ không trực tiếp giới hạn số byte.

Đây là bài thuộc chương **Cấu trúc thông điệp** của module RabbitMQ. Sau khi học, bạn có thể:

1. Phân biệt **body bytes**, **properties/headers**, **AMQP frame** và tổng dữ liệu hệ thống phải vận chuyển.
2. Hiểu `max_message_size`, `frame_max`, `max-length-bytes`, giới hạn Management HTTP API và memory/disk alarms.
3. Ước tính chi phí khi một message được fanout, lưu xuống đĩa, nhân bản và giao cho nhiều consumer.
4. Tính ngân sách bộ nhớ từ kích thước message, prefetch và concurrency.
5. Đặt giới hạn ở publisher và consumer qua RabbitMQ Java Client hoặc Spring AMQP.
6. Lựa chọn giữa **gửi payload trực tiếp**, **nén**, **micro-batching** và **claim-check** (gửi tham chiếu tới object storage).
7. Thiết kế thử nghiệm tải, quan sát queue và xác định nguyên nhân message lớn gây chậm.

> **Nguyên tắc chính:** Giới hạn tối đa mà broker chấp nhận **không phải** kích thước message nên dùng cho mọi nghiệp vụ. Hãy xác định mức phù hợp dựa trên thông lượng, độ trễ, số bản phân phối và tài nguyên thực tế.

## 2. “Kích thước message” thực sự gồm những gì?

Ở AMQP 0-9-1, producer gửi:

~~~text
basic.publish(exchange, routingKey, mandatory)
    + content properties (content_type, headers, message_id, ...)
    + body (mảng byte)
~~~

Khi broker giao message cho consumer, nó còn cung cấp metadata như exchange gốc, routing key, delivery tag và cờ redelivered.

~~~mermaid
flowchart LR
  A["Ứng dụng publisher<br/>Object/JSON"] -->|"serialize"| B["Body byte[]<br/>kích thước S"]
  B --> P["AMQP publish<br/>properties + headers"]
  P --> F["Nhiều AMQP frames<br/>nếu body vượt kích thước frame"]
  F --> X["Exchange & binding"]
  X --> Q1["Queue A"]
  X --> Q2["Queue B"]
  Q1 --> C1["Consumer A<br/>buffer + decode"]
  Q2 --> C2["Consumer B<br/>buffer + decode"]
~~~

| Khái niệm | Đơn vị / cách tính | Điều cần nhớ |
| --- | --- | --- |
| **Body size** | `byte[].length` sau serialization | Số byte thực sự publisher gửi trong payload |
| **Properties/headers size** | Byte metadata theo mã hóa AMQP | Có thể lớn dù body nhỏ; vẫn tiêu tốn tài nguyên |
| **AMQP frame size** | Giới hạn từng frame giao thức | Message lớn có thể đi qua **nhiều body frames**, không tự thành nhiều message nghiệp vụ |
| **Queue byte length** | Thường tính **tổng độ dài body** của những message được tính vào giới hạn queue | Không tương đương tổng RAM/disk thực tế |
| **Serialized object size** | Kích thước JSON, protobuf, Avro, nén... | Không thể lấy kích thước Java object trong heap làm kích thước AMQP |
| **End-to-end footprint** | Body + metadata + buffers + queue state + fanout/replication + consumer | Phụ thuộc topology và runtime, thường lớn hơn body đơn lẻ |

Ví dụ:

~~~java
String json = "{\"orderId\":\"O-102\",\"message\":\"Xin chào\"}";
byte[] payload = json.getBytes(java.nio.charset.StandardCharsets.UTF_8);
System.out.println("Body bytes = " + payload.length);
~~~

Ký tự Unicode có thể được mã hóa thành **nhiều byte UTF-8**; `json.length()` đếm đơn vị ký tự UTF-16 của Java, **không** phải số byte truyền qua RabbitMQ. Để đặt ngưỡng, luôn kiểm tra mảng byte **sau khi serialize**.

### 2.1. Đừng đo kích thước trước khi thêm metadata

Trong Spring AMQP, message converter có thể thêm content type hoặc các headers phục vụ chuyển đổi; logging/tracing có thể thêm trace headers. Broker còn phải lưu metadata định tuyến và queue. Bởi vậy:

- Kiểm tra **body byte[]** để bảo vệ ngưỡng payload của ứng dụng.
- Giữ properties/headers ngắn và kiểm soát loại dữ liệu.
- Đo RAM/disk/network của toàn tuyến bằng metrics thực tế; không coi `body.length` là tổng chi phí.

### 2.2. Hệ nhị phân và hệ thập phân

| Giá trị | Số byte |
| --- | ---: |
| 1 KiB | 1.024 |
| 1 MiB | 1.048.576 |
| 1 MB | 1.000.000 |
| 16 MiB | 16.777.216 |
| 128 KiB | 131.072 |

Khi đọc cấu hình RabbitMQ, cần để ý ngưỡng tính theo **byte**. Đừng nhầm 16 MB thập phân với 16 MiB.

## 3. Giới hạn broker: một message lớn nhất được phép bao nhiêu?

### 3.1. `max_message_size` là giới hạn payload của từng message

RabbitMQ 4.x có cấu hình broker `max_message_size` để giới hạn **payload của một message được publish**.

Theo tài liệu RabbitMQ hiện hành:

| Thuộc tính | Giá trị / ý nghĩa |
| --- | --- |
| `max_message_size` | Ngưỡng tối đa body message publisher được phép gửi |
| Mặc định trong tài liệu RabbitMQ 4.x hiện hành | `16777216` byte = **16 MiB** |
| Giá trị cấu hình tối đa được hỗ trợ | `536870912` byte = **512 MiB** |
| Nếu message vượt ngưỡng | Broker từ chối bằng lỗi giao thức/channel phù hợp; publisher phải xử lý lỗi |
| Phạm vi | Giới hạn ở cấp broker, khác với giới hạn tích lũy của từng queue |

Nguồn: [RabbitMQ Configuration](https://www.rabbitmq.com/docs/configure) và [Limits and Timeouts](https://www.rabbitmq.com/docs/limits).

**Không mặc định suy ra mọi cụm đều có cùng ngưỡng.** Giá trị có thể đã được administrator thay đổi; một hệ thống nhiều node phải thống nhất cấu hình. Phiên bản RabbitMQ cũ cũng có thể sử dụng default khác. Kiểm tra phiên bản và **effective configuration trên node đang chạy** trước khi viết kiểm thử dựa trên giới hạn.

Ví dụ trong `rabbitmq.conf`:

~~~ini
# Giới hạn tối đa mỗi message là 16 MiB (giá trị minh họa).
max_message_size = 16777216
~~~

Bạn có thể dùng một giá trị **thấp hơn** mức mặc định để làm chính sách phòng vệ; đừng tăng lên 512 MiB chỉ để cho phép gửi file lớn. Giới hạn tối đa **không phải** con số khuyến nghị cho thông điệp nghiệp vụ.

Xem cấu hình/runtime từ container lab đã chạy:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status
docker compose exec rabbitmq rabbitmq-diagnostics environment
~~~

`environment` có thể in nhiều tham số; trong ứng dụng thực tế, lưu kết quả vào công cụ quan sát theo chính sách quản trị. Nếu container không chạy bằng Compose service tên `rabbitmq`, thay phần lệnh Docker theo đúng tên container/service của bạn.

### 3.2. `frame_max` không phải `max_message_size`

AMQP 0-9-1 truyền dữ liệu qua các **frame**. Broker và client thương lượng kích thước frame tối đa trên connection. Tài liệu RabbitMQ hiện hành ghi:

~~~text
frame_max = 131072 bytes (128 KiB)   # default
~~~

Một message có body **1 MiB** vẫn có thể được publish dù lớn hơn 128 KiB, vì client chia phần body thành **nhiều AMQP body frames**. Khi nhận, thư viện AMQP ghép các frame lại thành message logic theo giao thức.

| Tình huống | Kết luận |
| --- | --- |
| Body 256 KiB, frame_max 128 KiB, max_message_size 16 MiB | Có thể gửi một AMQP message qua nhiều frame |
| Body 20 MiB, frame_max 128 KiB, max_message_size 16 MiB | **Vượt giới hạn message**, đổi frame_max không giải quyết |
| Body 1 KiB, headers rất dài | Body nhỏ nhưng metadata vẫn có chi phí và ràng buộc giao thức |
| 500 body frames của một message | Vẫn là **một** message nghiệp vụ, không phải 500 message trong queue |

**Không tự chỉnh `frame_max` để “tối ưu” message lớn** nếu không có bằng chứng đo tải. RabbitMQ khuyến nghị giữ mặc định của broker và thư viện trừ khi có yêu cầu kỹ thuật cụ thể.

### 3.3. Management HTTP API có ngưỡng riêng

Ngoài AMQP listener trên cổng `5672`, Management HTTP API/UI thường dùng cổng `15672`. Tài liệu giới hạn RabbitMQ nêu cấu hình `management.http.max_body_size` với default **20 MiB** cho HTTP request body trong các phiên bản hiện hành.

Đây là **ngưỡng HTTP request**; nó **không thay thế** `max_message_size` và cũng không chứng minh publisher AMQP sẽ nhận được message 20 MiB. Khi thử bằng Management UI hoặc HTTP API, phải phân biệt lỗi HTTP body size với lỗi giới hạn message AMQP.

### 3.4. Các hạn mức khác ảnh hưởng kích thước theo cách gián tiếp

| Giới hạn | Phạm vi | Có giới hạn kích thước từng message không? |
| --- | --- | --- |
| `max_message_size` | Mỗi payload được publish | **Có** |
| `frame_max` | Mỗi AMQP frame trên kết nối | **Không**; payload có thể trải qua nhiều frame |
| `management.http.max_body_size` | Một HTTP request vào Management API | **Không trực tiếp** cho client AMQP |
| `max-length-bytes` / `x-max-length-bytes` | Tổng byte body được tính cho **một queue** | **Không phải** giới hạn kích thước message trên toàn broker |
| `max-length` / `x-max-length` | Số message được tính trong queue | Không |
| `vm_memory_high_watermark` | Ngưỡng cảnh báo bộ nhớ broker | Không trực tiếp; kích hoạt backpressure |
| `disk_free_limit` | Ngưỡng dung lượng đĩa còn trống | Không trực tiếp; có thể chặn publisher |
| `basic.qos` / prefetch | Số delivery chưa ack được phép ở consumer | Không trực tiếp theo byte |

Các giới hạn nằm ở **những tầng khác nhau**. Điều chỉnh một tầng không loại bỏ rủi ro ở tầng khác.

## 4. Giới hạn tổng dung lượng queue: `max-length-bytes`

### 4.1. Vì sao cần giới hạn queue?

Một consumer chậm hoặc ngừng hoạt động khiến message tích tụ. Với message 1 MiB, chỉ 10.000 message chờ đã tương ứng khoảng **9,77 GiB body** (chưa tính metadata, index và bản sao).

RabbitMQ cho phép đặt giới hạn queue theo:

- `max-length`: số message.
- `max-length-bytes`: tổng **độ dài body** của message được tính vào giới hạn.
- `overflow`: cách xử lý khi đạt ngưỡng.

Các giá trị có thể khai báo bằng policy (thường nên ưu tiên để dễ vận hành) hoặc queue arguments như `x-max-length`, `x-max-length-bytes`. Policy và declaration arguments có quy tắc ưu tiên; khi cùng đặt mức trần, giới hạn chặt hơn được áp dụng theo tài liệu RabbitMQ.

**Quan trọng:** Giới hạn byte của queue tính độ dài **body**; không tính toàn bộ headers, metadata, RAM/disk overhead. Với classic queue, các giới hạn độ dài chủ yếu xét message ở trạng thái **ready**; quorum queue còn có thể tính message delayed retry và message chờ at-least-once dead-lettering theo chính sách hiện hành. Message **đang unacknowledged** không được tính vào queue length limit theo hướng dẫn hiện hành.

### 4.2. Cấu hình bằng policy (một queue lab)

Ví dụ policy giới hạn body của queue `lab.large.messages` ở **10 MiB**, với hành vi từ chối publish mới khi đầy:

~~~bash
rabbitmqctl set_policy size-guard "^lab\.large\.messages$" \
  '{"max-length-bytes":10485760,"overflow":"reject-publish"}' \
  --apply-to queues
~~~

Đoạn lệnh trên dùng cách xuống dòng của **Bash**. Trên Windows PowerShell, bạn có thể nhập lệnh thành **một dòng** và chú ý quy tắc escape dấu nháy kép cho shell, hoặc cấu hình qua Management UI trong phần **Policies**. Khi broker chạy trong Docker, thực thi `rabbitmqctl` trong container nếu có quyền quản trị. Không áp dụng policy này cho production queue đang hoạt động nếu chưa đánh giá tác động.

Nếu dùng queue arguments trong Java Client:

~~~java
Map<String, Object> queueArgs = new HashMap<>();
queueArgs.put("x-max-length-bytes", 10L * 1024 * 1024);
queueArgs.put("x-overflow", "reject-publish");

channel.queueDeclare(
    "lab.large.messages", true, false, false, queueArgs
);
~~~

Khi sử dụng Java Client, cần import `java.util.Map` và `java.util.HashMap`. Nếu queue đã tồn tại với arguments khác, declare lại có thể phát sinh `PRECONDITION_FAILED`; nên khai báo topology có kiểm soát và ưu tiên policy khi mục tiêu là vận hành.

### 4.3. Overflow không nhất thiết báo lỗi giống nhau

| Chế độ `overflow` | Hành vi chính |
| --- | --- |
| `drop-head` (mặc định khi có giới hạn) | Bỏ/dead-letter message cũ phía đầu queue để nhường chỗ cho message mới |
| `reject-publish` | Từ chối publish mới vào queue khi không còn chỗ; khi bật confirms, publisher có thể nhận `basic.nack` |
| `reject-publish-dlx` | Tương tự từ chối, đồng thời dead-letter message bị từ chối theo cấu hình hỗ trợ |

Khi một message được route đến **nhiều queue**, có thể chỉ một queue từ chối vì đầy, trong khi queue khác đã chấp nhận. Theo RabbitMQ, nếu ít nhất một queue từ chối trong điều kiện trên, publisher có thể nhận `basic.nack` nhưng message vẫn có thể đã đi vào queue khác. **Không được coi kết quả nack là bằng chứng toàn bộ fanout đều thất bại**; hệ thống cần xử lý trạng thái không hoàn toàn đồng nhất và retry an toàn.

**Phân biệt:** Message vượt `max_message_size` bị từ chối vì quá lớn ở cấp broker; còn queue đầy theo `max-length-bytes` là vấn đề **sức chứa queue và overflow policy**.

## 5. Chi phí sao chép: một lần publish có thể thành nhiều đường truyền

### 5.1. Đường đi của payload

~~~mermaid
flowchart LR
    P["Publisher<br/>serialize + send"] --> B["RabbitMQ node<br/>receive + route"]
    B --> QA["Queue A"]
    B --> QB["Queue B"]
    B --> QC["Queue C"]
    QA --> CA["Consumer A<br/>decode"]
    QB --> CB["Consumer B<br/>decode"]
    QC --> CC["Consumer C<br/>decode"]
    QB -.->|"quorum replication"| F["Follower nodes<br/>disk / network"]
~~~

Một message publish vào exchange có thể tạo **nhiều lần phân phối logic** nếu nhiều queue cùng khớp routing key/binding. Mỗi queue lại có trạng thái lưu trữ và consumer độc lập. Nếu queue là quorum queue, dữ liệu được nhân bản theo cơ chế replication tới các replica tương ứng.

Từ “sao chép” ở đây cần hiểu theo nhiều lớp:

| Lớp | Chi phí có thể xuất hiện |
| --- | --- |
| Publisher | Object → JSON/Protobuf bytes; tạo byte array hoặc buffer trung gian |
| Network tới broker | Gửi body, properties/headers và framing |
| Exchange/routing | Xác định queue đích, cập nhật định tuyến và metadata |
| Queue lưu trữ | Giữ state, index và body trên RAM/disk theo loại queue |
| Fanout nhiều queue | Phát sinh nhiều bản phân phối/stored message logic |
| Quorum replication | Truyền/ghi dữ liệu trên các replica của queue |
| Consumer | Network delivery, receive buffer, deserialize, tạo object nghiệp vụ |
| DLX/retry | Có thể phát sinh thêm lượt routing/lưu/giao và metadata |

RabbitMQ có thể tái sử dụng hoặc tối ưu vùng nhớ/binary trong từng phiên bản, nên **không thể khẳng định cứ fanout 3 queue là broker lập tức copy 3 mảng byte độc lập trong RAM**. Cách đúng là ước tính lượng dữ liệu *cần luân chuyển và lưu* rồi đo memory, disk, throughput trong topology thực.

### 5.2. Ví dụ định lượng đơn giản

Giả sử:

- Body mỗi event: **2 MiB**.
- Publisher gửi **100 event/giây**.
- Một topic exchange route mỗi event tới **3 queue độc lập**.

Khi đó, chỉ xét dung lượng body:

\[
\text{Ingress body} = 2 \times 100 = 200\ \text{MiB/s}
\]

\[
\text{Queue delivery body} \approx 2 \times 100 \times 3
= 600\ \text{MiB/s}
\]

Hai phép tính là **lượng dữ liệu logic**, chưa bao gồm protocol overhead, header, retry, ghi ổ đĩa hoặc replication. Chúng cũng không phải số đo băng thông vật lý chính xác: cùng node, routing và buffer có thể được tối ưu; các consumer qua mạng khác nhau mới phát sinh lưu lượng thực tương ứng.

Nếu **mỗi queue** được cấu hình thành quorum queue với replication factor 3, tổng số replica state là 9 (3 queue × 3 replica). Dữ liệu còn phải được ghi/truyền theo giao thức replication. Không nên nhân một cách máy móc thành “9 × RAM và 9 × network” vì các đường truyền, dữ liệu chung và cách triển khai có thể khác; nhưng **số bản cần duy trì rõ ràng làm tăng nhu cầu tài nguyên**.

### 5.3. Nhiều consumer cùng queue khác fanout

~~~text
Một queue:
    exchange -> Queue A -> Consumer A1
                       \-> Consumer A2
    (A1/A2 cạnh tranh nhận mỗi delivery)

Hai queue:
    exchange -> Queue A -> Consumer A
             -> Queue B -> Consumer B
    (A và B đều có một bản phân phối độc lập)
~~~

Nếu bạn chạy nhiều instance của **một** worker cùng đọc **một queue**, RabbitMQ phân công delivery theo cơ chế cạnh tranh; đó không phải là broadcast mọi message cho từng instance. Nhưng nếu dùng topic/fanout exchange bind nhiều queue của **nhiều dịch vụ**, số bản phân phối tăng theo số queue nhận được.

## 6. Memory, prefetch và message đang xử lý

### 6.1. Prefetch giới hạn số message, không giới hạn byte

Khi consumer dùng manual acknowledgement, RabbitMQ có thể gửi trước nhiều delivery mà consumer chưa ack. `basic.qos(prefetchCount)` giới hạn **số lượng delivery chưa ack** theo phạm vi được RabbitMQ áp dụng, thường tính cho từng consumer.

Ví dụ:

- Body message trung bình: **2 MiB**.
- Prefetch: **20**.
- Có **4 consumer** đang hoạt động.

Một giới hạn trực giác cho **body đang in-flight ở phía consumer** là:

\[
2\ \text{MiB/message} \times 20\ \text{message/consumer}
\times 4\ \text{consumer} = 160\ \text{MiB}
\]

Đây là **ước tính dữ liệu body**, không phải dung lượng heap chính xác. JVM có thể giữ nhiều mảng byte, object đã deserialize, buffer, payload giải nén và trạng thái xử lý cùng lúc; broker cũng có buffer và metadata riêng.

Nếu payload lớn nhất là **8 MiB**, cùng prefetch và concurrency, riêng phần body theo worst case có thể tới:

\[
8 \times 20 \times 4 = 640\ \text{MiB}
\]

Hệ quả: chọn prefetch chỉ dựa trên số lượng message mà không xét **phân bố kích thước message** có thể làm consumer hết bộ nhớ.

### 6.2. Chọn prefetch theo ngân sách bộ nhớ

Một công thức sơ bộ:

\[
\text{prefetch phù hợp}
\ \lesssim\ 
\frac{\text{ngân sách RAM dành cho in-flight bodies}}
{\text{số consumer song song} \times \text{kích thước body giả định}}
\]

Đây là **heuristic để bắt đầu đo tải**, không phải thuật toán đảm bảo giới hạn heap. Ví dụ ngân sách body 128 MiB, 4 consumer, kích thước đại diện 2 MiB:

\[
\frac{128}{4 \times 2}=16\ \text{message/consumer}
\]

Sau đó đo lại với các message lớn ở percentile 95/99, payload giải nén, GC, CPU và số lượng handler đồng thời thực sự. Nếu ứng dụng có batch processing hoặc giữ object sau khi ack, cần tính thêm phần đó.

Ví dụ Java Client:

~~~java
channel.basicQos(8);
channel.basicConsume("lab.work", false, deliverCallback, cancelCallback);
~~~

Ví dụ Spring Boot dùng SimpleRabbitListenerContainerFactory:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 8
        concurrency: 2
        max-concurrency: 4
~~~

Với payload lớn, bắt đầu từ prefetch nhỏ và tăng dần dựa trên đo lường. `acknowledge-mode: auto` của **Spring listener container** là framework ack sau khi xử lý thành công theo cấu hình, khác với AMQP `autoAck=true` (không đợi manual ack).

### 6.3. Queue có thể ghi disk nhưng ứng dụng vẫn OOM

Message được broker đưa xuống disk **không** đồng nghĩa heap consumer an toàn. Khi broker giao 8 message lớn, consumer có thể đồng thời giữ:

- Buffer nhận từ socket.
- Mảng byte body.
- Chuỗi UTF-8 hoặc JSON object sau deserialize.
- Object dùng cho nghiệp vụ, cache và kết quả tạm.
- Dữ liệu nén được giải nén (có thể lớn hơn đáng kể).

Đặc biệt khi convert JSON sang object lớn, một payload vài MiB có thể tạo footprint heap lớn hơn nhiều lần; tỷ lệ cụ thể phụ thuộc cách serialize, converter, runtime và cấu trúc dữ liệu. Hãy đo bằng JFR/heap profiler nếu vấn đề xuất hiện trong Java.

## 7. Overhead: metadata của message nhỏ cũng tốn tài nguyên

Với message nhỏ vài trăm byte, chi phí metadata, channel, queue index và thống kê có thể chiếm tỷ trọng lớn. Với message lớn, body, ghi đĩa và network thường trở thành yếu tố nổi bật.

Tài liệu [RabbitMQ Memory Use](https://www.rabbitmq.com/docs/memory-use) giải thích rằng memory footprint của một message có thể bao gồm payload, protocol attributes, RabbitMQ metadata và cấu trúc thứ tự trong queue; đây là các lớp chi phí **khác nhau**, không nên chỉ nhân `body.length` với số message rồi coi đó là RAM cần thiết.

### 7.1. Tính toán ví dụ cho hai kiểu workload

| Workload | Body mỗi message | Số message chờ | Tổng body chưa tính overhead |
| --- | ---: | ---: | ---: |
| Event nhỏ | 1 KiB | 100.000 | ~97,7 MiB |
| Payload trung bình | 128 KiB | 100.000 | ~12,2 GiB |
| File lớn | 8 MiB | 10.000 | ~78,1 GiB |

Cột cuối phản ánh **body chưa kể replication/fanout**. Trong workload event nhỏ, metadata và queue bookkeeping đáng kể. Với 8 MiB, backlog 10.000 message có thể tiêu tốn hàng chục GiB cho một queue ngay cả khi chưa tính nhân bản.

### 7.2. Headers dài gây chi phí vô hình

Một message chỉ có body 100 byte nhưng mang header chứa 50 KiB JSON, stack trace hoặc token dài sẽ tốn băng thông và bộ nhớ nhiều hơn body gợi ý. Header table phải mã hóa/giải mã và có thể được ghi cùng message hoặc dùng trong routing.

Các nguyên tắc:

1. Đặt metadata cần cho routing/tracing vào properties/headers, nhưng **giữ nhỏ**.
2. Không đưa body thành nhiều header rời.
3. Không nhúng file nhị phân hoặc stack trace dài vào header.
4. Không đưa password, bearer token, secret hay dữ liệu nhạy cảm không cần thiết vào message.
5. Nếu áp dụng size budget chỉ trên body, vẫn theo dõi **message/frame overhead** và giới hạn metadata của giao thức, converter hoặc gateway.

## 8. Nén, base64 và binary serialization: giảm hay tăng kích thước?

### 8.1. Base64 làm payload lớn hơn

Nếu lấy file JPEG 3 MiB và encode base64 để nhét vào JSON, phần base64 thường dài khoảng:

\[
4 \times \left\lceil \frac{\text{số byte gốc}}{3} \right\rceil
\]

Tức khoảng **4 MiB** cho phần base64 của file 3 MiB, **chưa tính JSON**. Đây là lý do chuyển một file thành chuỗi base64 không phải giải pháp cho giới hạn message.

Nếu truyền binary trực tiếp làm body, RabbitMQ nhận mảng byte mà không bắt buộc base64. Tuy nhiên binary 3 MiB vẫn chịu chi phí luân chuyển và phân phối của một message lớn; đổi định dạng không tự giải quyết bài toán kiến trúc.

### 8.2. Nén có trade-off

Nén JSON/text trước publish có thể giảm byte truyền, nhưng:

- Publisher tốn CPU và bộ nhớ để nén.
- Consumer tốn CPU/bộ nhớ để giải nén.
- File JPEG/PNG/ZIP thường đã nén nên có thể không giảm đáng kể.
- Message nén có thể dễ vượt giới hạn bộ nhớ consumer **sau khi giải nén**.
- `content_encoding` nên có quy ước rõ như `gzip`, và consumer phải biết cách giải nén.

**An toàn:** đặt giới hạn cho cả **compressed size** và **decompressed size** khi nhận dữ liệu từ nguồn không tin cậy, tránh các trường hợp nén nhỏ nhưng bung ra rất lớn. Không tự động giải nén/deserialize bất kỳ nội dung nào chỉ vì header tự khai báo kiểu.

### 8.3. JSON, Protobuf, Avro và schema

Các format nhị phân có thể tiết kiệm dung lượng so với JSON trong nhiều trường hợp, đặc biệt với schema ổn định. Nhưng hiệu quả phụ thuộc dữ liệu thực và cách triển khai.

Hãy so sánh bằng **cùng dataset**:

| Tiêu chí | JSON | Protobuf/Avro |
| --- | --- | --- |
| Dễ đọc/log/debug | Cao | Cần schema/tool |
| Metadata trường lặp lại | Có thể lớn | Thường gọn hơn |
| Hỗ trợ đa ngôn ngữ | Rộng | Rộng nếu quản lý schema |
| Chi phí encode/decode | Tùy thư viện | Tùy thư viện |
| Phù hợp khi | Event nhỏ, hợp đồng dễ tích hợp | Lưu lượng cao, schema chặt và có tooling |

Chuyển từ JSON sang Protobuf có thể cải thiện payload, nhưng **không** làm biến mất chi phí fanout, retention, backlog hay replication.

## 9. Micro-batching: nhiều message nhỏ hay một message lớn?

Hai cực đoan đều có nhược điểm:

- **Quá nhiều message cực nhỏ:** metadata và overhead publish/confirm/ack cao, nhiều operation.
- **Một message khổng lồ:** dễ đụng `max_message_size`, gây spike bộ nhớ và latency; khi retry phải gửi/xử lý lại cả batch.

**Micro-batching** gom một số record thành message có giới hạn số record và số byte, ví dụ tối đa **100 record hoặc 256 KiB**, tùy điều kiện nào đến trước. Các ngưỡng chỉ là **ví dụ thiết kế ban đầu**, không phải khuyến cáo chung cho mọi hệ thống.

~~~text
1000 bản ghi
   -> chia batch theo cả count và serialized bytes
   -> message #1 (<=256 KiB)
   -> message #2 (<=256 KiB)
   -> ...
~~~

Khi dùng batch, cần xác định:

- **Atomicity:** cả batch thành công hay có thể có record lỗi riêng?
- **Retry:** retry toàn batch có làm xử lý trùng những record đã thành công không?
- **Ordering:** cần bảo đảm thứ tự trong từng batch hoặc giữa các batch không?
- **Latency:** có được phép đợi batch đủ số lượng hoặc timeout gom batch không?
- **Idempotency:** dùng record ID/batch ID rõ ràng khi có retry.

**Đừng chọn batch size chỉ theo count.** Một record chứa chuỗi rất dài có thể làm batch vượt giới hạn byte dù số record nhỏ.

## 10. Claim-check: gửi tham chiếu thay cho file lớn

Với file ảnh, PDF, báo cáo CSV lớn, archive hoặc dữ liệu machine learning, mô hình **claim-check** thường phù hợp hơn: lưu payload ở object storage hoặc một hệ lưu trữ chuyên dụng, rồi publish **metadata + URI/key + checksum**.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant S as Object Storage
    participant R as RabbitMQ
    participant C as Consumer
    P->>S: Upload file lớn (objectKey, checksum)
    S-->>P: Xác nhận object đã lưu
    P->>R: Publish event nhỏ (objectKey, size, checksum, type)
    R-->>C: Delivery event
    C->>S: Tải object theo quyền truy cập
    S-->>C: Stream bytes
    C->>C: Kiểm tra size/checksum và xử lý
    C->>R: Ack khi xử lý hoàn tất
~~~

Ví dụ body event gọn:

~~~json
{
  "messageId": "evt-9b12",
  "type": "ReportReady",
  "reportId": "R-218",
  "objectKey": "reports/2026/R-218.pdf",
  "contentType": "application/pdf",
  "sizeBytes": 94371840,
  "sha256": "PUT_ACTUAL_CHECKSUM_HERE"
}
~~~

Đây chỉ là **shape hợp đồng**: giá trị checksum là placeholder và phải được thay bằng checksum thực tế nếu triển khai. Không nhúng access token hay secret dài hạn trong message. Consumer được cấp quyền đọc qua identity riêng; nếu dùng presigned URL, TTL của URL phải phù hợp với retry và thời gian lưu event.

### 10.1. Ưu điểm

- Message RabbitMQ nhỏ, ổn định và ít nguy cơ vượt broker limit.
- Broker chỉ truyền metadata; file có thể được stream theo chunk từ object storage.
- Consumer có thể xác minh checksum và kiểm soát kích thước file trước khi tải/giải nén.
- Hỗ trợ nhiều consumer truy cập cùng object mà không cần đẩy toàn bộ file qua RabbitMQ cho từng queue.

### 10.2. Đổi lại phải quản lý vòng đời object

Claim-check **thêm một hệ thống và giao thức nhất quán**. Cần có phương án:

1. **Thứ tự:** lưu object thành công rồi mới phát event; không gửi reference đến object chưa tồn tại.
2. **Sự cố publish:** nếu object đã lưu nhưng publish thất bại, có thể còn object mồ côi. Dùng outbox/reconciliation/lifecycle cleanup phù hợp.
3. **Idempotency:** consumer có thể nhận event nhiều lần; dùng `messageId` hoặc `reportId` để xử lý lặp an toàn.
4. **Retention:** không xóa object khi consumer chậm hoặc DLQ chưa được xử lý.
5. **Quyền truy cập:** consumer chỉ đọc prefix/bucket cần thiết; không tin `objectKey` lấy từ nguồn lạ nếu chưa kiểm tra.
6. **Integrity:** kiểm tra byte count và checksum; xử lý object đã bị thay đổi/xóa.
7. **Backpressure:** giới hạn tải song song, số stream đang mở, memory buffer và băng thông khi tải file.

Claim-check là **đánh đổi cần đánh giá**, không phải mặc định tốt hơn khi chỉ có event nhỏ vài KiB.

## 11. Java Client: giới hạn body trước khi publish

Một cách bảo vệ ứng dụng là kiểm tra **byte[] sau serialization** trước khi gọi `basicPublish`. Ví dụ dùng RabbitMQ Java Client, AMQP 0-9-1.

### 11.1. Mã Java tối giản

~~~java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;

public class BoundedPublisher {
    // Budget do ung dung chon, KHONG phai broker default.
    private static final int MAX_BODY_BYTES = 256 * 1024;

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setUsername("labuser");
        factory.setPassword("labpass-change-me");

        try (Connection connection = factory.newConnection("size-lab");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                "demo.events", BuiltinExchangeType.DIRECT, true);
            channel.queueDeclare(
                "demo.size.events", true, false, false, null);
            channel.queueBind(
                "demo.size.events", "demo.events", "demo.size");

            channel.confirmSelect();
            String json = "{\"eventId\":\"evt-42\",\"value\":\"ok\"}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            if (body.length > MAX_BODY_BYTES) {
                throw new IllegalArgumentException(
                    "Message body vuot " + MAX_BODY_BYTES + " bytes");
            }

            AMQP.BasicProperties props =
                new AMQP.BasicProperties.Builder()
                    .contentType("application/json")
                    .contentEncoding("utf-8")
                    .deliveryMode(2)
                    .messageId(UUID.randomUUID().toString())
                    .headers(Map.of("schemaVersion", 1))
                    .build();

            channel.basicPublish(
                "demo.events", "demo.size", props, body);
            channel.waitForConfirmsOrDie(5_000);
            System.out.println("Published body bytes = " + body.length);
        }
    }
}
~~~

**Điểm cần hiểu:**

- `MAX_BODY_BYTES` là **ngưỡng an toàn của ứng dụng** (ví dụ 256 KiB), thấp hơn `max_message_size` broker; hãy lựa chọn theo thực tế.
- Kiểm tra sau `json.getBytes(UTF_8)` để đo đúng số byte body.
- Tạo connection/channel ngoài vòng xử lý message; ví dụ command-line dùng `try-with-resources`, còn service chạy dài nên tái sử dụng connection và quản lý channel phù hợp.
- `confirmSelect` và `waitForConfirmsOrDie` giúp biết broker có xác nhận publish trên channel; **không xác nhận consumer đã xử lý**.
- Nếu publish bị từ chối vì oversize hoặc có lỗi channel, không tiếp tục tái sử dụng channel đã đóng; log nguyên nhân và xử lý upstream.
- Mã ví dụ không triển khai mandatory returns; một publish được confirm chưa bảo đảm exchange đã route tới queue nếu topology sai. Trong ví dụ, queue/binding được khai báo trước.

**Lưu ý về UUID:** Tạo `messageId` mới ở mỗi lần chạy phù hợp minh họa. Khi retry cùng một **logical message** trong production, nên giữ stable ID/idempotency key để consumer nhận diện bản gửi lặp.

### 11.2. Với stream hoặc file lớn, tránh đọc toàn bộ chỉ để kiểm tra

Nếu payload là file 200 MiB, đừng dùng `Files.readAllBytes(...)` chỉ để rồi từ chối hoặc cố publish toàn bộ. Hãy:

1. Kiểm tra kích thước từ file metadata hoặc HTTP request headers khi đáng tin cậy.
2. Áp dụng **giới hạn đọc thực tế** trong khi stream để chống trường hợp kích thước khai báo sai.
3. Stream file đến object storage và publish reference.
4. Nếu cần nén/biến đổi, giới hạn cả input, output và memory.

AMQP Java Client `basicPublish` nhận `byte[] body`; không phải một API streaming file vô hạn mặc định. **Đừng tự giả định** nó truyền một `InputStream` không cần giữ payload.

## 12. Spring AMQP: bảo vệ tại publisher và consumer

### 12.1. Publisher kiểm tra mảng byte trước khi `RabbitTemplate.send`

~~~java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;

@Service
public class SizeCheckedSender {
    private static final int MAX_BODY_BYTES = 256 * 1024;

    private final RabbitTemplate rabbit;

    public SizeCheckedSender(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public void publishJson(String json) {
        byte[] body = json.getBytes(StandardCharsets.UTF_8);

        if (body.length > MAX_BODY_BYTES) {
            throw new IllegalArgumentException(
                "Message too large: " + body.length + " bytes");
        }

        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setContentEncoding("utf-8");
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        rabbit.send(
            "demo.events", "demo.size", new Message(body, props)
        );
    }
}
~~~

`RabbitTemplate.send` nhận một `Message` có body và properties sẵn. Khi dùng `convertAndSend`, converter có thể thay đổi serialized bytes, nên nếu muốn size budget chính xác, cần kiểm tra **sau conversion** (ví dụ thông qua `MessagePostProcessor` hoặc tự serialize rồi gọi `send`).

**Quan trọng:** Việc `rabbit.send(...)` trả về không đồng nghĩa message đã được consumer xử lý hoặc queue đã bền vững; cấu hình publisher confirms/returns, durable queue và consumer ack vẫn là các bài toán riêng.

### 12.2. Consumer phòng vệ với message quá lớn

Ngay cả khi publisher của bạn giới hạn 256 KiB, một publisher khác cùng broker vẫn có thể gửi payload lớn hơn ngưỡng nghiệp vụ. Consumer nên kiểm tra kích thước trước khi parse JSON, giải nén hoặc cấp phát thêm object.

~~~java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class CheckedConsumer {
    private static final int MAX_BODY_BYTES = 256 * 1024;

    @RabbitListener(queues = "demo.size.events")
    public void handle(Message message) {
        int size = message.getBody().length;

        if (size > MAX_BODY_BYTES) {
            throw new AmqpRejectAndDontRequeueException(
                "Oversized message: " + size + " bytes");
        }

        // TODO: Parse/validate schema and process idempotently.
        System.out.println("Received body bytes = " + size);
    }
}
~~~

Trong chế độ acknowledgement `AUTO` của listener container Spring, exception `AmqpRejectAndDontRequeueException` chỉ dẫn container **không requeue** delivery lỗi theo cách xử lý thông thường. Message có thể vào DLQ **nếu queue có DLX thích hợp**; nếu không có DLX, nó có thể bị loại bỏ.

Hạn chế quan trọng: khi listener nhận được `Message`, **body đã được chuyển tới JVM**. Kiểm tra tại listener tránh deserialize/giải nén tốn thêm tài nguyên nhưng **không phòng được hoàn toàn** áp lực network và bộ nhớ khi đọc payload. Giới hạn từ publisher, gateway, broker và resource budgets vẫn cần thiết.

### 12.3. Bảo vệ chuỗi xử lý

Một hệ thống khỏe nên kết hợp nhiều lớp:

| Lớp | Bảo vệ |
| --- | --- |
| API/gateway | Giới hạn HTTP request body, file upload và content type |
| Publisher | Kiểm tra serialized bytes, ưu tiên event gọn hoặc claim-check |
| Broker | `max_message_size`, queue length policies, resource alarms |
| Consumer | Prefetch/concurrency thấp phù hợp size, kiểm tra body/decompressed size |
| DLQ / retry | Lưu lỗi có kiểm soát, tránh retry vô hạn payload lớn |
| Quan sát | Message bytes, backlog, memory/disk, publisher latency, consumer lag |

## 13. Tác động đến publisher confirms, acknowledgement và retry

### 13.1. Publisher confirm chậm hơn khi payload lớn

Publisher confirm phản ánh broker đã xử lý việc publish theo cơ chế xác nhận của queue. Với payload lớn, các bước nhận body, định tuyến, ghi/replicate và backlog có thể kéo dài thời gian nhận confirm.

Đừng tự tăng timeout vô hạn khi thấy confirm chậm. Hãy đo:

- Payload size percentiles.
- Số queue nhận message.
- Confirm latency `p50/p95/p99`.
- Queue depth, ingress/egress rate.
- Disk I/O, memory/disk alarms, trạng thái flow.
- Số publisher đang có confirms in flight.

Nếu thời gian chờ confirm hết, trạng thái publish có thể **chưa xác định**; retry có thể tạo message trùng. Thiết kế publisher idempotency/outbox và consumer deduplication như đối với message nhỏ.

### 13.2. Acknowledgement và xử lý message lớn

Khi consumer nhận một message 10 MiB rồi xử lý lâu:

- Message ở trạng thái **unacknowledged** cho tới khi consumer ack.
- Nếu channel/connection mất trước ack, message có thể được RabbitMQ giao lại.
- Nếu consumer ghi database thành công nhưng ack thất bại, lần giao lại có thể xử lý trùng.
- Retry của một message lớn gây thêm lưu lượng network, disk và deserialize.

Do đó:

- Ack **sau khi** nghiệp vụ được xử lý thành công theo hợp đồng.
- Chọn prefetch phù hợp với peak size và thời gian xử lý.
- Dùng stable business ID/idempotency key.
- Phân biệt lỗi tạm thời với lỗi dữ liệu không hợp lệ; đưa payload vượt policy vào DLQ/luồng lỗi có kiểm soát.
- Khi DLX/retry, theo dõi kích thước và retention; đừng tạo vòng lặp requeue vô hạn.

### 13.3. Quorum queue và cluster làm tăng chi phí replication

Quorum queues dùng replication để tăng khả năng chịu lỗi. Với payload lớn, replication thêm băng thông, disk I/O và có thể tăng confirm latency. Số replica và tốc độ disk trở thành yếu tố quan trọng.

**Không thể sửa bằng cách tăng `max_message_size`.** Cần đánh giá kích thước message, số queue, loại queue và độ bền mong muốn đồng thời. Quorum không biến message lớn thành dữ liệu “miễn phí” hoặc thay thế sizing của consumer.

## 14. Broker backpressure: khi tài nguyên có giới hạn

### 14.1. Memory/disk alarms không phải lỗi oversize

RabbitMQ có cơ chế hạn chế publisher khi:

- Node vượt ngưỡng memory high watermark.
- Dung lượng disk khả dụng xuống dưới disk-free watermark.
- Hàng đợi/đường xử lý không theo kịp publisher, gây **flow control**.

Trong tình huống resource alarm, RabbitMQ có thể **block publishing connections** để bảo vệ broker. Consumer-only connections thường không bị block theo cơ chế tương tự, nhằm giúp hệ thống tiếp tục tiêu thụ backlog.

Theo dõi:

~~~bash
docker compose exec rabbitmq rabbitmq-diagnostics status
docker compose exec rabbitmq rabbitmq-diagnostics memory_breakdown
docker compose exec rabbitmq rabbitmqctl list_connections name state channels
~~~

Khi broker đang `blocked` hoặc `flow`, đó có thể là dấu hiệu đẩy tải vào hệ thống nhanh hơn tốc độ tiêu thụ/replicate. Một lỗi `max_message_size` lại xảy ra vì **một message riêng lẻ vượt ngưỡng**, kể cả broker đang rảnh.

### 14.2. Giới hạn người gửi ở mức ứng dụng

Đừng chỉ trông chờ broker tự chặn. Publisher nên có:

- **Bounded concurrency**: giới hạn số tác vụ publish đồng thời.
- **Bounded pending confirms**: giới hạn số message/chunk chưa được broker xác nhận.
- **Batch size và payload size budget**: kiểm soát số byte trên mỗi message.
- **Circuit breaker/throttle** khi broker có blocked notification hoặc latency tăng.
- **Timeout và retry có backoff/jitter**, giữ idempotency key ổn định.
- **Outbox** nếu cần phối hợp database transaction với publish đáng tin cậy.

Một publisher tạo quá nhiều byte[] 8 MiB rồi xếp chờ trong heap **có thể OOM trước cả khi broker kích hoạt alarm**.

## 15. Quan sát message size, backlog và chi phí thực

### 15.1. Số liệu nên đo

| Metrics | Câu hỏi cần trả lời |
| --- | --- |
| Body bytes `p50/p95/p99/max` ở publisher | Payload thường bao lớn, đuôi phân bố ra sao? |
| Publish rate (message/s) và ingress byte/s | Broker nhận bao nhiêu message/byte mỗi giây? |
| Confirm latency `p50/p95/p99` | Broker xác nhận chậm khi nào? |
| `messages_ready`, `messages_unacknowledged` | Backlog và in-flight có tăng không? |
| `message_bytes_ready`, `message_bytes_unacknowledged` | Ước lượng body bytes ở ready/unacked trạng thái |
| Consumer throughput + processing time | Downstream có theo kịp không? |
| Consumer heap/GC, OOM | Deserialization có tạo áp lực bộ nhớ không? |
| Node memory, memory breakdown, disk free, alarms | Broker bị chặn do tài nguyên ở đâu? |
| Network I/O của node | Fanout/replication làm traffic tăng bao nhiêu? |
| DLQ message bytes/age | Retry/poison messages có giữ payload lớn vô hạn không? |

RabbitMQ có Management UI, HTTP API, CLI và Prometheus metrics; tên trường có thể thay đổi theo phiên bản và nguồn metrics. Đo thật từ **phiên bản đang triển khai** thay vì giả định mọi dashboard hiển thị cùng một số liệu.

### 15.2. Lệnh quan sát trên RabbitMQ container

~~~bash
docker compose exec rabbitmq rabbitmqctl list_queues name messages_ready messages_unacknowledged message_bytes_ready message_bytes_unacknowledged
docker compose exec rabbitmq rabbitmq-diagnostics memory_breakdown
docker compose exec rabbitmq rabbitmq-diagnostics status
~~~

Trong RabbitMQ, chỉ số `message_bytes_ready` hữu ích để nhìn dung lượng body còn chờ; vẫn cần kết hợp memory breakdown vì queue còn tiêu tốn metadata, index, buffer và replication. Nếu phiên bản CLI khác nhau không nhận một cột, xem `rabbitmqctl list_queues --help` hoặc HTTP API của broker.

### 15.3. Giám sát theo ngưỡng byte, không chỉ số message

Một queue còn 100 message nghe có vẻ nhỏ, nhưng nếu mỗi body 8 MiB thì có khoảng 800 MiB dữ liệu chưa xử lý. Ngược lại, 100.000 message nhỏ có thể tạo nhiều overhead metadata nhưng ít body bytes hơn.

Khi đặt alert, cân nhắc đồng thời:

- Số message ready/unacked.
- Tổng byte ready/unacked.
- Độ tuổi message lâu nhất hoặc consumer lag theo mục tiêu nghiệp vụ.
- Xu hướng tăng/giảm tốc độ publish so với consume.
- Memory/disk alarms và trạng thái blocked/flow.

## 16. Bài thực hành có kiểm soát

Mục tiêu là **nhìn sự khác biệt giữa giới hạn mỗi message và giới hạn queue**, không cần gửi file hàng trăm megabyte hoặc gây áp lực lên môi trường dùng chung.

### 16.1. Chuẩn bị

Dùng RabbitMQ lab cục bộ từ Docker/Compose, user có quyền tạo exchange/queue/policy, ứng dụng Java hoặc Spring AMQP. Chỉ sử dụng **queue lab riêng**; không thử quá tải trên broker production.

Tạo:

- Direct exchange `demo.events`.
- Queue durable `lab.size.study`.
- Binding key `demo.size`.

Đặt giới hạn ứng dụng `MAX_BODY_BYTES=256 KiB` trong publisher để chắc chắn mọi message lab đều thấp hơn giới hạn broker.

### 16.2. Thử nhiều kích thước

Publish các body JSON hoặc text có kích thước lần lượt:

| Trường hợp | Body byte | Mục đích |
| --- | ---: | --- |
| Nhỏ | 1 KiB | Xem metadata overhead tương đối |
| Trung bình | 64 KiB | Xem thời gian publish/consume |
| Gần budget app | 240 KiB | Kiểm tra giới hạn ứng dụng |
| Vượt budget app | 260 KiB | Publisher phải từ chối **trước** `basicPublish` |

Không cần vượt `max_message_size` broker để hiểu cơ chế. Nếu muốn thử broker reject riêng, hãy tạo **broker lab tách biệt** và thay đổi `max_message_size` ở mức nhỏ phù hợp, rồi khởi động lại theo quy trình cấu hình; không làm việc này trên hệ thống đang phục vụ người khác.

### 16.3. Thử prefetch và fanout

1. Cấu hình 1 consumer với prefetch 1, quan sát unacknowledged khi handler cố ý xử lý chậm.
2. Đổi prefetch thành 8 và so sánh số in-flight, heap và thời gian drain backlog.
3. Tạo thêm một queue riêng bind vào cùng exchange và routing key, gửi cùng số message.
4. So sánh `message_bytes_ready` và tổng delivery ở hai queue.
5. Chuyển sang phiên bản có quorum queue trong **lab phù hợp** để quan sát network/disk, không đồng nhất kết quả single-node với cluster có replica thực.

### 16.4. Thử giới hạn queue

Thiết lập policy `max-length-bytes=1048576` (1 MiB) cho `lab.size.study` và chọn `reject-publish`. Publish các message 240 KiB cho đến khi queue gần đầy, quan sát publisher confirms và số message còn chờ. Tránh consumer đọc để quá trình quan sát đơn giản hơn.

**Lưu ý:** Nếu message được gửi tới nhiều queue, một queue có thể nhận và queue khác có thể từ chối; cần kiểm tra **từng queue**. Nếu dự kiến message tiếp tục đến sau khi queue đầy, hãy xác định trước policy `overflow` để không vô tình loại bỏ message cũ quan trọng.

### 16.5. Báo cáo kết quả

Ghi một bảng nhỏ như sau (số liệu thực tế do bạn tự đo, không điền giả định):

| Body bytes | Queue đích | Prefetch | Publish/confirm latency | Heap consumer | Ready bytes |
| ---: | --- | ---: | --- | --- | --- |
| … | … | … | … | … | … |

Đặt câu hỏi: điều gì tăng chủ yếu do **body size**, điều gì tăng do **số queue**, điều gì tăng do **prefetch**? Từ đó chọn ngưỡng app, queue policy và cách chuyển file lớn phù hợp.

## 17. Tình huống thực tế và lựa chọn kiến trúc

| Bài toán | Phương án thường hợp lý | Vì sao? |
| --- | --- | --- |
| `OrderCreated` JSON 2 KiB đến 3 service | Publish trực tiếp qua topic exchange | Payload nhỏ, fanout hợp lý |
| Event 200 KiB với throughput thấp | Publish trực tiếp nếu đáp ứng size budget và đã đo tải | Tránh thêm object store khi không cần |
| Mỗi request gửi ảnh 12 MiB qua 5 queue | Claim-check hoặc tách trách nhiệm lưu file | Giảm fanout byte và tải lên broker |
| Báo cáo CSV 100 MiB cần xử lý nền | Upload object storage, publish key/checksum | Tránh vượt ngưỡng, hỗ trợ streaming và retry |
| 100.000 record nhỏ cần nạp theo đợt | Micro-batching có ngưỡng count/byte | Cân bằng overhead và rủi ro message quá lớn |
| Dữ liệu JSON rất lặp lại | Đánh giá nén hoặc binary format qua benchmark | Có thể giảm bytes nhưng tăng CPU/complexity |
| Consumer OOM khi backlog tăng | Giảm prefetch/concurrency và kích thước payload | Bảo vệ in-flight heap |
| Publisher bị broker block do disk alarm | Xem disk/backlog; hạn chế tốc độ và tăng capacity | Tăng `max_message_size` không xử lý nguyên nhân |

Mọi lựa chọn nên dựa vào **đo tải thực tế, khả năng xử lý lỗi và yêu cầu retention**, không dựa riêng vào kích thước tối đa RabbitMQ cho phép.

## 18. Sai lầm thường gặp

1. **“`frame_max=128 KiB` nghĩa là RabbitMQ không nhận message 1 MiB.”** Sai: một message có thể truyền qua nhiều frames.
2. **“RabbitMQ cho phép tối đa 16 MiB nên cứ gửi 15 MiB là tối ưu.”** Sai: giới hạn nhận không phải budget hợp lý cho độ trễ, RAM hay disk.
3. **“`max-length-bytes` giới hạn RAM mà queue dùng.”** Sai: đó là độ dài body của các message được tính trong queue; metadata, bản sao và runtime overhead không được tính theo cùng cách.
4. **“Publish vào 3 queue không tốn thêm tài nguyên.”** Sai: số bản phân phối logic tăng; storage/delivery và replication có chi phí.
5. **“Prefetch 20 nghĩa consumer chỉ giữ tối đa 20 MiB.”** Sai: prefetch giới hạn **số delivery**, không phải byte; body 8 MiB × 20 có thể lớn hơn nhiều.
6. **“Bọc file vào JSON base64 sẽ giảm payload.”** Sai: base64 thường làm kích thước tăng khoảng một phần ba.
7. **“Nén càng mạnh càng tốt.”** Không nhất thiết: CPU, latency, bộ nhớ giải nén và rủi ro payload giải nén lớn phải được kiểm soát.
8. **“Publisher confirm nghĩa consumer đã xử lý xong.”** Sai: đó là xác nhận ở phía broker cho publish.
9. **“Quorum queue giúp message lớn không còn tốn disk/network.”** Sai: replication còn tăng khối lượng truyền và ghi.
10. **“Chỉ cần kiểm tra kích thước ở listener là đủ.”** Sai: khi listener được gọi, body thường đã đi qua network/buffer và vào JVM.
11. **“Broker báo nack thì chắc chắn mọi queue đều chưa nhận message.”** Không luôn đúng khi một publish fanout đến nhiều queue và một queue bị reject vì đầy.
12. **“Tăng memory/disk watermark giải quyết message quá lớn.”** Sai: đó là ngưỡng resource alarms, còn payload limit và thiết kế luồng là vấn đề riêng.

## 19. Tự kiểm tra và checklist vận hành

### Câu hỏi

1. `max_message_size` và `frame_max` khác nhau thế nào? Hãy lấy ví dụ body 1 MiB.
2. Tại sao `String.length()` không phù hợp để áp giới hạn body UTF-8?
3. Queue có `max-length-bytes=10 MiB` có đồng nghĩa broker chỉ dùng 10 MiB RAM cho queue đó không?
4. Một event 4 MiB được route tới 4 queue. Những lớp chi phí nào có thể tăng?
5. Với 5 consumer, prefetch 16 và message tối đa 2 MiB, riêng body in-flight có thể đạt mức xấp xỉ bao nhiêu?
6. Tại sao một message base64 trong JSON có thể lớn hơn file gốc?
7. Khi publisher confirm timeout, có thể kết luận message chưa vào queue không?
8. Khi nào cần claim-check và phải xử lý object mồ côi ra sao?
9. Nếu consumer OOM khi payload tăng, giảm prefetch giúp phần nào và không giúp phần nào?
10. Bạn sẽ đặt các ngưỡng nào ở API, publisher, broker, queue và consumer?

### Checklist triển khai

- [ ] Có **ứng dụng-level size budget** dựa trên serialized body bytes.
- [ ] Biết effective `max_message_size` của broker và không dựa vào giá trị truyền miệng.
- [ ] Phân biệt `frame_max`, queue bytes limit và HTTP API limit.
- [ ] Có chính sách queue length/overflow phù hợp với tác động mất message.
- [ ] Đã ước tính fanout, retry, quorum replication và retention.
- [ ] Đã chọn prefetch/concurrency theo khả năng xử lý kích thước payload lớn.
- [ ] Đã kiểm tra memory/GC ở consumer và memory/disk alarms ở broker.
- [ ] Có publisher confirms, consumer ack và idempotency theo yêu cầu độ tin cậy.
- [ ] Có DLQ/retry có giới hạn; không lưu vô hạn các payload độc hại hoặc quá lớn.
- [ ] Với file lớn, đã đánh giá claim-check, checksum, quyền truy cập và vòng đời object.
- [ ] Có metrics kích thước body percentile, queue bytes, backlog và confirm latency.
- [ ] Không ghi payload/secret nhạy cảm vào log khi theo dõi kích thước.

## 20. Kết luận

**Kích thước message** tác động đến nhiều lớp: serialization tại publisher, AMQP frames trên đường truyền, routing/fanout tại exchange, lưu trữ tại queue, replication trong quorum queue và bộ nhớ consumer khi message đang unacknowledged.

RabbitMQ có **`max_message_size`** để chặn message body vượt ngưỡng, nhưng còn các giới hạn riêng như **`frame_max`**, **`max-length-bytes`**, HTTP request limits và resource alarms. Những cơ chế này không thay cho việc đặt **size budget** trong ứng dụng, tối ưu prefetch, giới hạn backlog, áp dụng publisher confirm/consumer acknowledgement và thiết kế retry/idempotency.

Với message nghiệp vụ nhỏ, gửi trực tiếp là lựa chọn đơn giản. Với payload lớn, hãy cân nhắc micro-batching, nén có kiểm soát hoặc **claim-check** để RabbitMQ chuyển một reference gọn, còn file được lưu/truyền bởi hệ thống chuyên dụng. Đo thực tế luôn quan trọng hơn giả định rằng broker cho phép kích thước càng lớn thì ứng dụng càng tốt.

### Tài liệu tham khảo

- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits)
- [RabbitMQ — Configuration](https://www.rabbitmq.com/docs/configure)
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength)
- [RabbitMQ — Reasoning About Memory Use](https://www.rabbitmq.com/docs/memory-use)
- [RabbitMQ — Memory and Disk Alarms](https://www.rabbitmq.com/docs/alarms)
- [RabbitMQ — Publisher Flow Control](https://www.rabbitmq.com/docs/flow-control)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
