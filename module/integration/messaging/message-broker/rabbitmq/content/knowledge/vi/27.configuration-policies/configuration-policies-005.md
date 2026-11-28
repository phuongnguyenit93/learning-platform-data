# Độ ưu tiên và quy tắc áp dụng policy cho tập tài nguyên

## Mục tiêu bài học

Sau bài học, bạn có thể:

1. Giải thích **RabbitMQ policy** là gì và cách chọn tài nguyên bằng `vhost`, biểu thức chính quy (`pattern`) và `apply-to`.
2. Dự đoán chính xác **policy có hiệu lực** khi nhiều user policies cùng khớp một queue/exchange; phân biệt độ ưu tiên cao nhất với quy tắc **không cộng dồn** các user policies.
3. Phân biệt **user policy**, **operator policy** và `x-arguments` được khai báo trực tiếp từ ứng dụng Java/Spring AMQP.
4. Áp dụng policy để kiểm soát TTL, giới hạn chiều dài queue, dead-lettering và một số tham số vận hành mà không phải thay đổi code publisher/consumer.
5. Dùng RabbitMQ CLI hoặc Management UI để khai báo, cập nhật, xác minh policy đang áp dụng và rollback trong một **virtual host thử nghiệm**.
6. Nhận biết các trường **không thể thiết lập bằng policy** như queue type hay số mức ưu tiên message của classic queue, tránh nhầm *policy priority* với *message priority*.

Đây là bài thuộc chương **Cấu hình và chính sách** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`. Module hướng đến hệ thống messaging bất đồng bộ với RabbitMQ — exchange, queue, binding, routing, Java/Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, quorum queue, giới hạn tải, bảo mật và vận hành cluster. Khi số lượng tài nguyên tăng, một lệnh `queueDeclare` trong code không còn là nơi hợp lý để điều chỉnh mọi giới hạn vận hành; policy giúp quản trị **cả một tập queue/exchange** theo quy tắc thống nhất.

## 1. Policy là gì và tác động ở đâu?

Policy là cấu hình **theo virtual host**, do RabbitMQ lưu dưới dạng runtime parameter. Một policy gồm:

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `name` | Tên policy để quản trị, không phải tên queue | `orders-defaults` |
| `pattern` | Regular expression chọn **tên** queue hoặc exchange | `^lab\.orders\.` |
| `definition` | JSON object chứa các tham số có thể áp dụng | `{"message-ttl":120000,"max-length":5000}` |
| `priority` | Số nguyên dùng để chọn policy thắng khi **cùng loại policy** có nhiều match | `0`, `10`, `20` |
| `apply-to` | Giới hạn loại tài nguyên được áp dụng | `queues`, `quorum_queues`, `exchanges` |
| `vhost` | Phạm vi cấu hình; cùng tên tài nguyên ở vhost khác không tự chịu policy này | `policy-lab` |

Ví dụ policy `orders-defaults` áp dụng cho các queue có tên bắt đầu bằng `lab.orders.` trong vhost `policy-lab`:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  orders-defaults '^lab\.orders\.' \
  '{"message-ttl":120000,"max-length":5000}' \
  --priority 0 --apply-to queues
~~~

Ở đây `message-ttl` tính bằng **mili-giây**, nghĩa là 120.000 ms = 2 phút; `max-length` là giới hạn số message của queue, không phải số consumer hay giới hạn RAM bằng bytes.

**Policy không phải queue hoặc exchange mới.** Nó không tạo tài nguyên, cũng không tự tạo binding. RabbitMQ chọn policy phù hợp lúc tài nguyên được khai báo và đánh giá lại khi policy thay đổi. Các queue/exchange đang tồn tại cũng có thể nhận policy mới; một số thay đổi trên hệ thống tải cao cần vài giây để có hiệu lực.

~~~mermaid
flowchart LR
    A["Vhost: policy-lab"] --> P["Danh sách user policies<br/>pattern + priority + apply-to"]
    A --> O["Danh sách operator policies<br/>guardrails"]
    Q["Tên + loại queue/exchange"] --> M["Lọc policy theo vhost, regex và loại"]
    P --> M
    M --> W["Chọn MỘT user policy<br/>priority lớn nhất"]
    O --> OP["Chọn operator policy<br/>matching riêng"]
    W --> E["Giải quyết tham số với x-arguments"]
    OP --> E
    E --> F["Cấu hình có hiệu lực<br/>trên tài nguyên"]
~~~

### Khi nào dùng policy?

- Thay đổi **TTL**, độ dài queue, dead-letter exchange hoặc cấu hình được hỗ trợ mà không cần sửa/redeploy tất cả service.
- Áp dụng một nhóm quy tắc cho hàng chục queue do nhiều ứng dụng sở hữu.
- Đặt **giới hạn vận hành** chung, giúp tránh backlog chiếm quá nhiều tài nguyên.
- Cấu hình một số tính năng exchange hoặc plugin như **alternate exchange**, **federation** khi tính năng đó hỗ trợ policy.
- Thiết lập guardrails qua **operator policy** để ứng dụng không vô tình vượt ngưỡng.

**Không phải mọi queue argument đều áp dụng bằng policy.** Một số tham số chỉ được quyết định lúc tạo queue; phải đối chiếu tài liệu của đúng RabbitMQ version và queue type.

## 2. Cơ chế matching: vhost + pattern + apply-to

RabbitMQ không duyệt ngẫu nhiên theo tên policy. Với mỗi tài nguyên, RabbitMQ tìm các policy:

1. Nằm trong **cùng vhost**.
2. Có regular expression `pattern` khớp **tên tài nguyên**.
3. Có `apply-to` tương thích **loại tài nguyên**.

Sau đó mới dùng `priority` để chọn policy thắng.

### 2.1. Regex chọn **tên**, không chọn routing key

Giả sử có các tên:

~~~text
lab.orders.created.q
lab.orders.retry.q
lab.orders.critical.q
lab.payments.events.q
lab.orders.events.x
prelab.orders.retry.q
~~~

Regex `^lab\.orders\.` có ý nghĩa:

- `^`: bắt đầu tên.
- `lab`: chuỗi `lab`.
- `\.`: dấu chấm **đúng nghĩa**, không phải bất kỳ ký tự nào.
- `orders\.`: phần tiền tố `orders.`.

Kết quả regex này khớp bốn tên bắt đầu bằng `lab.orders.` (bao gồm `lab.orders.events.x`). Nhưng nếu khai báo `--apply-to queues`, policy **chỉ áp dụng cho queue**; exchange `lab.orders.events.x` không chịu ảnh hưởng.

| Tài nguyên | Khớp `^lab\.orders\.`? | Có được chọn khi `apply-to=queues`? |
| --- | --- | --- |
| `lab.orders.created.q` (queue) | Có | **Có** |
| `lab.orders.retry.q` (queue) | Có | **Có** |
| `lab.orders.critical.q` (queue) | Có | **Có** |
| `lab.payments.events.q` (queue) | Không | Không |
| `lab.orders.events.x` (exchange) | Có | **Không** |
| `prelab.orders.retry.q` (queue) | Không vì `^` | Không |

**Bẫy regex:** `^lab.orders.` không giống `^lab\.orders\.`. Dấu chấm không escape sẽ khớp **bất kỳ ký tự** nào. Pattern quá rộng như `.*` có thể tác động tới cả queue mới được ứng dụng khác tạo ra. Mọi regex nên được kiểm tra trên một tập tên mẫu trước khi đưa vào production.

### 2.2. Các giá trị apply-to

| `--apply-to` | Đối tượng |
| --- | --- |
| `queues` | **Mọi loại queue**, bao gồm classic, quorum và streams |
| `classic_queues` | Chỉ classic queues |
| `quorum_queues` | Chỉ quorum queues |
| `streams` | Chỉ RabbitMQ streams |
| `exchanges` | Chỉ exchanges |
| `all` | Tất cả exchanges và mọi loại queues |

Nếu bỏ `--apply-to`, giá trị mặc định là `all`. Nếu bỏ `--priority`, giá trị mặc định là `0`.

Đừng nhầm **policy apply-to streams** với AMQP 0-9-1 classic queue. Một tham số có thể hỗ trợ trên classic/quorum nhưng không hỗ trợ trên stream, hoặc có quy tắc ưu tiên khác. Chọn loại tài nguyên cụ thể và key tương thích thay vì áp dụng `all` cho mọi thứ.

### 2.3. Vhost là ranh giới riêng

Một policy định nghĩa trong `policy-lab` không tự áp dụng cho queue có cùng tên trong `orders-prod`. Ngược lại, policy đặt ở vhost `/` cũng không áp dụng cho vhost mới tạo.

Tài nguyên và policy nằm trong **cùng cụm** nhưng không vì vậy trở thành cấu hình toàn cluster độc lập với vhost. Khi áp dụng một tiêu chuẩn cho nhiều vhost, cần quản trị policy tương ứng từng vhost thông qua automation hoặc quy trình triển khai cấu hình.

## 3. Quy tắc ưu tiên: cao nhất thắng, KHÔNG cộng dồn

Giả sử cùng một vhost có ba **user policies**:

| Policy | Regex | Priority | Definition |
| --- | --- | ---: | --- |
| `orders-defaults` | `^lab\.orders\.` | 0 | `{"message-ttl":120000,"max-length":5000}` |
| `orders-retry` | `^lab\.orders\.retry\.` | 10 | `{"message-ttl":30000}` |
| `orders-critical` | `^lab\.orders\.critical\.` | 20 | `{"max-length":300}` |

Cả ba đều có `apply-to=queues`.

Đối với `lab.orders.retry.q`, hai policy `orders-defaults` và `orders-retry` cùng match. **`orders-retry` thắng vì priority 10 lớn hơn 0.**

Điểm dễ hiểu sai: queue đó **không** nhận `message-ttl=30000` từ `orders-retry` **cộng thêm** `max-length=5000` từ `orders-defaults`. RabbitMQ chọn **một user policy** cho mỗi queue, không gộp hai user policy definitions cùng match.

| Queue | Các user policies match | User policy được chọn | Các key do user policy cung cấp |
| --- | --- | --- | --- |
| `lab.orders.created.q` | `orders-defaults` | `orders-defaults` (0) | `message-ttl=120000`, `max-length=5000` |
| `lab.orders.retry.q` | `orders-defaults`, `orders-retry` | **`orders-retry` (10)** | `message-ttl=30000`; **không** có `max-length=5000` kế thừa từ defaults |
| `lab.orders.critical.q` | `orders-defaults`, `orders-critical` | **`orders-critical` (20)** | `max-length=300`; **không** kế thừa TTL 120000 |
| `lab.payments.events.q` | Không | Không có | Không có key từ ba policy |

~~~mermaid
flowchart TD
    Q["Queue: lab.orders.retry.q"] --> A{"Khớp user policy?"}
    A --> P1["orders-defaults<br/>priority 0"]
    A --> P2["orders-retry<br/>priority 10"]
    P1 --> D{"So priority"}
    P2 --> D
    D --> W["Chọn orders-retry (10)"]
    W --> F["message-ttl=30000"]
    W -.-> N["KHÔNG lấy max-length=5000<br/>từ policy bị thua"]
~~~

### 3.1. Cách gộp thuộc tính đúng

Nếu queue retry **cũng** cần giới hạn số message, thêm key vào **chính policy thắng**:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  orders-retry '^lab\.orders\.retry\.' \
  '{"message-ttl":30000,"max-length":5000}' \
  --priority 10 --apply-to queues
~~~

Đây là **cập nhật** policy cũ cùng tên; RabbitMQ sẽ đánh giá lại. Không phải thêm policy thứ tư để “ghép” riêng `max-length`, vì RabbitMQ vẫn chỉ chọn một user policy.

### 3.2. Nếu hai policy cùng mức ưu tiên?

Khi **hai user policies cùng khớp một tài nguyên và có priority bằng nhau**, kết quả được chọn **không xác định**; không dựa vào tên policy theo alphabet, thứ tự CLI chạy, thời gian tạo hoặc độ dài regex để dự đoán.

Ví dụ không nên có đồng thời:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  bad-a '^lab\.orders\.' \
  '{"message-ttl":120000}' \
  --priority 10 --apply-to queues

rabbitmqctl set_policy -p policy-lab \
  bad-b '^lab\.orders\.retry\.' \
  '{"max-length":500}' \
  --priority 10 --apply-to queues
~~~

Với `lab.orders.retry.q`, cả `bad-a` và `bad-b` đều match priority 10. **Không có cam kết winner ổn định.** Hãy xóa hai policy test `bad-a` và `bad-b` sau khi quan sát, trước khi tiếp tục lab.

**Khuyến nghị:** xây thang priority có chủ đích (ví dụ mặc định 0, chức năng 10, ngoại lệ 20), đảm bảo không có tie trên cùng loại tài nguyên và vhost. Thêm validation CI cho pattern/priority dự kiến.

### 3.3. Priority âm và blanket policy

Một blanket policy thường dùng `.*` để match mọi queue trong vhost; đặt priority **âm** giúp các policy cụ thể có priority không âm được ưu tiên:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  lab-safety-net '.*' \
  '{"max-length":20000}' \
  --priority -10 --apply-to queues
~~~

**Lưu ý:** đây là blanket user policy, không phải operator policy. Nó vẫn có thể bị một policy cụ thể (priority 0/10/20) thay thế **toàn bộ**; vì vậy nó không đảm bảo một giới hạn luôn được thực thi. Với mục đích áp đặt trần chống quá tải dù ứng dụng dùng user policy khác, dùng **operator policy**.

## 4. Thứ tự ưu tiên user policy, x-arguments và operator policy

Không thể suy luận cấu hình hiệu lực chỉ từ priority. Sau khi RabbitMQ chọn user policy, còn phải xét:

1. **Client-provided optional arguments**: tham số `x-*` lúc ứng dụng `queueDeclare` (Java Client) hoặc `QueueBuilder` (Spring AMQP).
2. **User policy**: một policy thắng theo priority, pattern và apply-to.
3. **Operator policy**: chính sách quản trị tài nguyên, xét khớp và priority riêng, có quyền áp đặt giới hạn.

### 4.1. User policy và x-arguments

Với **đa số queue arguments**, nếu cùng một key được khai báo trong cả user policy và `x-arguments` từ ứng dụng, **x-arguments thắng**. Ví dụ:

~~~java
// RabbitMQ Java Client: khai báo classic queue với TTL cứng trong code.
import java.util.Map;

Map<String, Object> args = Map.of("x-message-ttl", 15000);
channel.queueDeclare(
    "lab.orders.created.q", true, false, false, args
);
~~~

Nếu queue này match `orders-defaults` với `message-ttl=120000`, TTL có hiệu lực của queue thường là **15.000 ms do ứng dụng khai báo**, không phải 120.000 ms trong user policy.

**Ngoại lệ theo loại queue/argument:** cấu hình streams và `overflow` của quorum queue có những quy tắc ưu tiên riêng, trong đó policy có thể thắng client argument. Không áp dụng máy móc “x-arguments luôn thắng” cho mọi RabbitMQ version/type; đọc tài liệu của tham số cụ thể.

**Riêng `max-length`/`max-length-bytes`**, tài liệu Queue Length Limit của RabbitMQ mô tả rằng nếu cùng khai báo cả bằng policy lẫn client arguments thì giới hạn **nhỏ hơn** được áp dụng. Vì thế các giới hạn tải nên được kiểm chứng theo **key cụ thể**, không lấy quy tắc x-arguments thắng của TTL để suy ra thứ tự chung cho mọi loại giới hạn.

Vì thế với các tham số muốn thay đổi linh hoạt trong vận hành (TTL, DLX, length limit), nên **tránh hardcode `x-arguments` nếu đang dự định điều khiển chúng bằng user policy**. Ngược lại, các tham số cố định lúc khai báo (như queue type) vẫn phải được quyết định theo cơ chế phù hợp.

### 4.2. Operator policy là lớp giới hạn riêng

Operator policy có vòng matching và priority **riêng**, sau đó được kết hợp với user policy và client arguments theo quy tắc bảo vệ tài nguyên. Nó **không phải user policy với priority lớn hơn**.

Giả sử operator khai báo:

~~~bash
rabbitmqctl set_operator_policy -p policy-lab \
  orders-guard '^lab\.orders\.' \
  '{"max-length":1000,"message-ttl":60000}' \
  --priority 50 --apply-to queues
~~~

Đối với các key giới hạn số học này, RabbitMQ dùng giá trị **nghiêm ngặt hơn** (nhỏ hơn) giữa cấu hình ứng dụng/user policy và operator policy:

| Queue / tình huống | User policy / client args | Operator guard | Giá trị hiệu lực mong đợi |
| --- | --- | --- | --- |
| `lab.orders.created.q` | `max-length=5000`, `message-ttl=120000` | 1000, 60000 | `max-length=1000`, `message-ttl=60000` |
| `lab.orders.retry.q` | `message-ttl=30000` (policy retry) | 1000, 60000 | `max-length=1000`, `message-ttl=30000` |
| `lab.orders.critical.q` | `max-length=300` | 1000, 60000 | `max-length=300`, `message-ttl=60000` |
| Ứng dụng hardcode `x-max-length=200` | 200 | 1000 | `max-length=200`, tức giới hạn **chặt hơn** được giữ |
| Ứng dụng hardcode `x-max-length=2000` | 2000 | 1000 | `max-length=1000`, operator không cho vượt trần |

**Lưu ý:** ví dụ chỉ dùng `max-length` và `message-ttl`, là các loại giới hạn được operator policy hỗ trợ trên classic/quorum queues. Các tham số khác có quy tắc riêng: `overflow` chẳng hạn được giải quyết bằng giá trị operator policy, không đơn giản lấy số nhỏ nhất; không phải mọi optional argument đều được operator policy cho phép.

~~~mermaid
flowchart TD
    C["Ứng dụng: x-max-length=2000"] --> M{"Resolution"}
    U["User policy: max-length=5000"] --> M
    O["Operator policy: max-length=1000"] --> M
    M --> R["Giới hạn hiệu lực: 1000"]
    R --> E["Queue không được vượt trần operator"]
~~~

### 4.3. Không dùng operator policy cho mọi thứ

Operator policy chủ yếu hỗ trợ một **tập key giới hạn** như TTL, expires, max-length, max-length-bytes và một số tham số kiểm soát quorum/stream tùy phiên bản. Nó không phải nơi đặt mọi cấu hình DLX/alternate exchange/federation. Đối với các chức năng routing như DLX thường dùng **user policy** hoặc cách cấu hình chính thức khác.

Hơn nữa, operator policy có thể làm thay đổi ngữ nghĩa nghiệp vụ (ví dụ hạ TTL từ 2 phút xuống 30 giây khiến message hết hạn sớm). Trước khi áp dụng guardrail diện rộng phải đánh giá queue nào đang giữ message quan trọng, SLA xử lý, khả năng dead-letter và quyền truy cập.

## 5. Những thứ không thể thay đổi bằng policy

Không phải mọi tham số đặt trong `queueDeclare` đều là policy keys.

| Tham số | Có thể set bằng policy không? | Lý do / cách xử lý |
| --- | --- | --- |
| `x-queue-type=classic/quorum/stream` | **Không** | Loại queue quyết định khi khai báo; muốn đổi cần tên mới/migration, không redeclare khác type. |
| `x-max-priority` của classic queue | **Không** | Số mức priority của classic queue được quyết định tại lúc tạo, không thể thay động bằng policy. |
| `durable`, `exclusive`, `autoDelete` | **Không** | Thuộc tính của khai báo queue, không phải runtime policy. |
| `message-ttl` | **Có** cho queue types hỗ trợ | Có thể thay đổi policy, nhưng phải xem precedence với `x-message-ttl` và operator limits. |
| `max-length`/`max-length-bytes` | **Có** ở loại queue hỗ trợ | Khi siết giảm giới hạn, message cũ có thể bị ảnh hưởng; cần kiểm tra `overflow` và DLX. |
| `dead-letter-exchange`, `dead-letter-routing-key` | **Có** trên queues hỗ trợ | Chỉ hướng đến DLX; DLX, binding và target queue phải có thật. |
| `alternate-exchange` | **Có** trên exchange hỗ trợ | Chuyển hướng message không route được, khác với queue DLX. |
| `routing key` của một binding cụ thể | **Không** | Tạo/xóa binding, không đặt binding key bằng policy regex. |

**Đừng nhầm policy priority với message priority:** policy priority chọn **bộ cấu hình nào được áp dụng**; message priority là thuộc tính của từng message để ưu tiên delivery trên queue có hỗ trợ. Quorum queues từ RabbitMQ 4.3 có 32 mức message priority cố định, còn classic queue sử dụng `x-max-priority` khi khai báo. Không thể dùng `--priority 50` của policy để tăng ưu tiên giao một message đơn hàng.

## 6. Lab từ đầu: đặt priority và dự đoán effective policy

> **Chỉ thực hành trong broker/vhost lab.** Lệnh policy có thể ảnh hưởng **ngay đến queue đang chạy**, kể cả message sẵn có. Không thử với vhost production hoặc queue của người khác.

### 6.1. Tạo vhost riêng

Một operator quản trị môi trường lab:

~~~bash
rabbitmqctl add_vhost policy-lab
~~~

Tài khoản kết nối để khai báo queue phải có quyền `configure`, `write`, `read` phù hợp trên `policy-lab`. Nếu dùng giao diện quản trị, cấp quyền theo nguyên tắc tối thiểu. Các lệnh `rabbitmqctl` ở đây là thao tác của người có quyền quản trị node; chúng không mặc định chạy được từ container ứng dụng.

### 6.2. Khai báo ba user policies

~~~bash
# Mặc định cho mọi queue lab.orders.*
rabbitmqctl set_policy -p policy-lab \
  orders-defaults '^lab\.orders\.' \
  '{"message-ttl":120000,"max-length":5000}' \
  --priority 0 --apply-to queues

# Ngoại lệ cho queue retry (priority cao hơn 0)
rabbitmqctl set_policy -p policy-lab \
  orders-retry '^lab\.orders\.retry\.' \
  '{"message-ttl":30000}' \
  --priority 10 --apply-to queues

# Ngoại lệ cho queue critical
rabbitmqctl set_policy -p policy-lab \
  orders-critical '^lab\.orders\.critical\.' \
  '{"max-length":300}' \
  --priority 20 --apply-to queues

rabbitmqctl list_policies -p policy-lab
~~~

**Kết quả dự đoán:** `lab.orders.retry.q` sẽ có user policy `orders-retry` dù `orders-defaults` cũng match; `lab.orders.critical.q` có `orders-critical`; `lab.orders.created.q` có `orders-defaults`.

### 6.3. Tạo queue bằng Java Client

Đây là lớp Java minh họa chạy được khi có dependency `com.rabbitmq:amqp-client` tương thích và broker lab sẵn sàng:

~~~java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class PolicyLabQueues {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost");
        factory.setVirtualHost("policy-lab");
        factory.setUsername("policy_lab_user");
        factory.setPassword(
            System.getenv("RABBITMQ_POLICY_LAB_PASSWORD"));

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {

            for (String name : new String[]{
                    "lab.orders.created.q",
                    "lab.orders.retry.q",
                    "lab.orders.critical.q",
                    "lab.payments.events.q"}) {
                // null arguments: không hardcode TTL/max-length.
                channel.queueDeclare(name, true, false, false, null);
                System.out.println("Declared " + name);
            }
        }
    }
}
~~~

**Trước khi chạy**, tạo user `policy_lab_user` (hoặc thay bằng tài khoản lab đã có), đặt secret trong biến môi trường và cấp quyền trên `policy-lab`. Đừng commit mật khẩu vào source. Các queue trong ví dụ là durable classic queue theo cấu hình vhost phù hợp; nếu broker/vhost có default queue type khác classic, cần khai báo rõ loại hoặc chọn queue type thống nhất trong kế hoạch lab.

Không khai báo `x-message-ttl` hoặc `x-max-length` trong code tại bước này, để xem **user policy có hiệu lực** mà không bị client arguments che lấp.

### 6.4. Đọc policy và cấu hình hiệu lực

~~~bash
# Xem user policies trong vhost
rabbitmqctl list_policies -p policy-lab

# Xem policy được chọn và operator policy của từng queue
rabbitmqctl list_queues -p policy-lab \
  name type policy operator_policy arguments effective_policy_definition

# Nếu có policy cho exchanges, xem match và loại exchange
rabbitmqctl list_exchanges -p policy-lab name type policy
~~~

Các cột có ý nghĩa:

| Cột | Ý nghĩa |
| --- | --- |
| `policy` | **Tên user policy thắng**, không phải danh sách tất cả policies match |
| `operator_policy` | Tên operator policy có hiệu lực, nếu có |
| `arguments` | Optional arguments **do client khai báo** với queue |
| `effective_policy_definition` | Các key được chọn/giải quyết từ user + operator policy theo CLI; nên đọc cùng `arguments` để phân tích trường hợp client x-arguments override |
| `type` | Loại queue thực tế: classic, quorum hoặc stream |

**Cách xác minh đúng:** đừng chỉ nhìn `list_policies` vì nó cho biết các policy đã khai báo, **không** cho biết policy nào thắng trên từng queue. Dùng `list_queues ... policy operator_policy effective_policy_definition` hoặc mở chi tiết queue trong Management UI, quan sát policy và các arguments thực tế.

### 6.5. Thêm operator policy và dự đoán giới hạn

~~~bash
rabbitmqctl set_operator_policy -p policy-lab \
  orders-guard '^lab\.orders\.' \
  '{"max-length":1000,"message-ttl":60000}' \
  --priority 50 --apply-to queues

rabbitmqctl list_operator_policies -p policy-lab
rabbitmqctl list_queues -p policy-lab \
  name policy operator_policy effective_policy_definition
~~~

Kết quả chính cần giải thích:

- `lab.orders.created.q`: TTL giảm từ 120.000 xuống 60.000; max-length giảm từ 5.000 xuống 1.000.
- `lab.orders.retry.q`: giữ TTL 30.000 (đã nghiêm ngặt hơn operator 60.000), thêm giới hạn max-length 1.000 từ operator.
- `lab.orders.critical.q`: giữ max-length 300 (chặt hơn operator 1.000), nhận giới hạn TTL 60.000 từ operator.
- `lab.payments.events.q`: không match `^lab\.orders\.` nên không bị guard tác động.

Đây không phải “operator policy 50 thắng user policy 20 vì 50 lớn hơn”. Mỗi loại policy có quy trình lựa chọn **riêng**, sau đó hiệu lực các keys được giải quyết theo quy tắc tham số.

### 6.6. Cập nhật và rollback

Để sửa policy, khai báo lại **cùng tên** với full definition phù hợp:

~~~bash
rabbitmqctl set_policy -p policy-lab \
  orders-retry '^lab\.orders\.retry\.' \
  '{"message-ttl":30000,"max-length":5000}' \
  --priority 10 --apply-to queues
~~~

Policy cập nhật có thể được áp dụng lên các queue hiện có sau một khoảng ngắn; đừng cho rằng phải restart toàn cluster, cũng đừng mặc định cập nhật là tức thời tại mọi node trong cùng một mili-giây.

Kết thúc lab, có thể xóa chính sách bằng đúng lệnh quản trị:

~~~bash
rabbitmqctl clear_operator_policy -p policy-lab orders-guard
rabbitmqctl clear_policy -p policy-lab orders-critical
rabbitmqctl clear_policy -p policy-lab orders-retry
rabbitmqctl clear_policy -p policy-lab orders-defaults
~~~

**Không xóa user/operator policy ngoài lab.** Nếu muốn xóa vhost lab sau khi hoàn tất, phải xác nhận **không còn dữ liệu cần giữ**, vì việc xóa vhost xóa toàn bộ queue/exchange/message bên trong. Các lệnh rollback ở trên chỉ xóa policy, không xóa queue.

## 7. Policy ảnh hưởng các luồng nhắn tin như thế nào?

Policy là **cấu hình vận hành**, nhưng thay đổi policy có thể tạo hiệu ứng nghiệp vụ rất thực:

### 7.1. TTL và dead-letter

Một queue đang chứa message mà TTL bị giảm có thể có nhiều message đủ điều kiện hết hạn. Nếu queue có DLX, broker có thể dead-letter các message expired theo semantics thực tế của queue; nếu không có đích hợp lệ, message có thể bị loại.

Ví dụ user policy gắn DLX cho các queue lỗi; dùng JSON **một dòng** để giữ đúng cú pháp trong Bash:

~~~bash
rabbitmqctl set_policy -p policy-lab orders-errors \
  '^lab\.orders\.errors\.' \
  '{"dead-letter-exchange":"lab.orders.dlx","dead-letter-routing-key":"order.failed"}' \
  --priority 30 --apply-to queues
~~~

Nếu `orders-errors` thắng một policy khác trên queue `lab.orders.errors.q`, các keys `message-ttl`, `max-length` của policy thua **không được kế thừa**. Nếu cần TTL và DLX cùng tồn tại, phải đưa các keys vào **chính policy thắng** hoặc áp dụng lớp operator limits nơi được hỗ trợ.

### 7.2. Queue length và overflow

Giảm `max-length` không tự “tăng capacity” khi queue backlog lớn. Tùy `overflow`, RabbitMQ có thể loại message cũ (`drop-head`) hoặc từ chối publish mới (`reject-publish`); nếu có DLX, một số trường hợp bị loại có thể được dead-letter theo điều kiện broker.

Trong thiết kế Java/Spring AMQP có publisher confirms, **broker có thể phát NACK cho publish bị từ chối** theo overflow semantics. Vì vậy phải kiểm thử publisher confirms, mandatory returns, queue depth, DLX và error metrics sau khi điều chỉnh limit.

### 7.3. Retry và dead-letter queue

Policy có thể thiết lập TTL/DLX cho nhóm retry queue, giúp thay đổi delay mà không redeploy consumer. Tuy nhiên:

- Queue retry phải có **đúng binding đến retry exchange**, và DLX quay về work exchange phải tồn tại.
- TTL của message không phải bộ hẹn giờ chính xác; không assert thời gian expiry tuyệt đối trong integration tests.
- Một blanket policy TTL không chủ đích có thể áp vào **parking/DLQ** và xóa message cần điều tra sớm hơn dự kiến.
- Nếu có nhiều user policies cùng match retry queue, chỉ policy thắng có hiệu lực; không tự cộng dồn key từ “base TTL” và “DLX policy”.

### 7.4. Không thay thế publisher confirms/consumer ACK

Việc queue đã match policy không chứng minh publisher gửi thành công hoặc consumer xử lý xong. Vẫn cần:

- Publisher confirms (ACK/NACK từ broker) và mandatory returns cho message không route được.
- Consumer acknowledgement (`AUTO` hoặc `MANUAL` trong Spring) sau khi nghiệp vụ xử lý thành công.
- Retry hữu hạn, DLQ/parking và idempotency để xử lý redelivery.
- Giám sát queue depth, số message hết hạn/rejected, DLX routing và trạng thái kết nối.

## 8. Đặt policy cho classic, quorum và stream khác nhau thế nào?

| Vấn đề | Classic queue | Quorum queue | Stream |
| --- | --- | --- | --- |
| Chọn đúng loại bằng `apply-to` | `classic_queues` | `quorum_queues` | `streams` |
| `x-queue-type` qua policy? | Không | Không | Không |
| `message-ttl` | Hỗ trợ ở loại/cấu hình thích hợp | Hỗ trợ với semantics tương ứng | Không giả định giống classic/quorum; dùng stream retention keys phù hợp |
| Giới hạn số message | `max-length`/bytes tùy tính năng | `max-length`/bytes tùy tính năng | Chủ yếu dùng giới hạn dung lượng/retention dành cho stream |
| Lưu trữ và xử lý lỗi | FIFO/priority, ACK, DLX | Replication/quorum, delivery limit, DLX | Offset/retention; không áp dụng mọi cơ chế consumer ACK của queue thông thường |
| Message priority | `x-max-priority` đặt lúc declare | 32 mức cố định từ RabbitMQ 4.3, không cần `x-max-priority` | Không dùng giống priority queue |

Chọn `queues` có thể vô tình match stream nếu regex rộng. Với tính năng chỉ hỗ trợ classic hoặc quorum, nên chọn đúng `apply-to`; dùng keys không được hỗ trợ có thể bị reject/không có ý nghĩa hoặc hành vi phụ thuộc phiên bản.

**Không diễn giải cột `priority` của policy thành mức ưu tiên message.** Đây là hai khái niệm độc lập:

~~~text
Policy priority 20     -> cấu hình nào thắng trên lab.orders.critical.q?
Message priority 20    -> message nào được consumer nhận trước trên queue hỗ trợ?
Consumer priority 20   -> consumer nào được ưu tiên trong dispatch?
~~~

Ba hệ thống priority này không thay thế nhau.

## 9. Quy trình triển khai policy an toàn

### Bước 1: Khảo sát

Liệt kê queue/exchange thực tế trong vhost, loại queue, x-arguments và policy hiện tại. Kiểm tra tên match pattern trước khi áp dụng:

~~~bash
rabbitmqctl list_queues -p policy-lab \
  name type arguments policy operator_policy
rabbitmqctl list_exchanges -p policy-lab name type policy
rabbitmqctl list_policies -p policy-lab
rabbitmqctl list_operator_policies -p policy-lab
~~~

Với production, lưu **snapshot** cấu hình và danh sách resources (ví dụ export definitions đã được kiểm duyệt), tránh xuất credentials nhạy cảm vào log CI.

### Bước 2: Thiết kế priority và trách nhiệm

- Quy định ai sở hữu user policies của từng domain và ai chịu trách nhiệm operator guardrails.
- Dùng regex có `^`, dấu chấm được escape, `apply-to` hẹp và priority không trùng trên tài nguyên chung.
- Xác định **một policy thắng** cho từng queue quan trọng; lập bảng tài nguyên → policy dự kiến.
- Đưa tất cả keys cần dùng vào **definition của policy thắng**, không mong các policy khác tự merge.

### Bước 3: Đánh giá tác động

Hỏi trước khi hạ TTL/max-length: message tồn đọng sẽ ra sao? DLX có đúng không? Parking có bị match? SLA xử lý có thay đổi? Điều chỉnh operator policy có làm thay đổi hành vi của ứng dụng dù app khai báo `x-arguments` khác không?

### Bước 4: Thử trên vhost lab/staging

Áp dụng policy, tạo queue đại diện và dùng `list_queues ... effective_policy_definition` để xác minh. Gửi message thử với publisher confirm/mandatory, nhận từ consumer và kiểm tra DLX, TTL, overflow nếu được cấu hình.

### Bước 5: Triển khai dần và theo dõi

Đối với production, ưu tiên thay đổi nhóm queue nhỏ/canary, theo dõi:

- `messages_ready`, `messages_unacknowledged` và tuổi message.
- Publisher confirm latency/NACK, mandatory returns.
- Số message expired, rejected, dead-letter, DLQ backlog.
- Memory/disk pressure, queue leaders, throughput và connection health.
- Việc policy có thực sự áp dụng trên các queue đang chạy sau cập nhật.

Nếu kết quả khác dự kiến, **rollback theo bản policy đã lưu** thay vì xóa bừa. Việc hoàn nguyên policy không phục hồi message đã hết TTL hoặc bị loại do giới hạn trước đó.

## 10. Chẩn đoán các vấn đề thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Policy đã tạo nhưng queue không chịu tác động | Sai vhost, regex không match, `apply-to` khác loại queue/exchange | Kiểm tra `list_policies -p ...`, tên queue, type và cột `policy`. |
| TTL có hiệu lực nhưng không phải giá trị trong user policy | Ứng dụng đã khai báo `x-message-ttl` hoặc operator policy siết giới hạn | Đọc `arguments`, `policy`, `operator_policy`, effective definition. |
| `orders-defaults` có max-length nhưng retry queue không có | `orders-retry` priority cao hơn, không kế thừa keys từ policy thua | Thêm max-length vào `orders-retry` hoặc dùng operator guard phù hợp. |
| Kết quả đổi thất thường dù policy không thay | Hai policy cùng match **cùng priority** | Sửa pattern hoặc priority; tránh tie. |
| Operator limit không thể vượt dù user policy priority rất cao | Operator policy có quy tắc riêng, không thua user policy vì số priority nhỏ hơn | Kiểm tra operator policies; không so sánh priority giữa hai loại. |
| Queue classic không chuyển thành quorum sau khi đổi policy | `x-queue-type` không hỗ trợ động | Lập kế hoạch tạo queue mới và migration, không redeclare type khác. |
| Đặt `x-max-priority` bằng policy nhưng không thành priority queue | Số mức priority classic chỉ đặt lúc queue declaration | Tạo queue mới bằng client args phù hợp. |
| DLQ không có message dù đã cấu hình policy | Exchange/binding DLX sai, key không route, chính sách thua hoặc x-arguments override | Xác minh nguồn queue, DLX và queue đích, mandatory/confirm và `x-death`. |
| Thay policy rồi backlog bị loại | Hạ TTL/max-length, chọn overflow có tác động mất message | Kiểm tra message loss/DLX, rollback và đổi quy trình rollout. |
| Regex ảnh hưởng cả queue ngoài dự kiến | Dấu chấm chưa escape, pattern `.*` hoặc apply-to `all` quá rộng | Anchoring `^`/`$`, test tập tên, giới hạn apply-to/vhost. |
| Queue mới chịu policy mà queue cũ có vẻ chưa thay | Đang trong thời gian reapply, queue bận hoặc app hardcode args | Kiểm tra effective policy, đợi propagation ngắn và xét precedence. |
| Policy có DLX nhưng route không hoạt động | Policy không tạo binding/exchange thay ứng dụng | Khai báo topology đầy đủ bằng Java/Spring/RabbitAdmin hoặc quản trị broker. |
| User policy muốn thêm riêng TTL vào một policy đang thắng | RabbitMQ không gộp hai user policies | Cập nhật full definition của policy thắng. |

## 11. Bài thực hành và câu hỏi tự đánh giá

### Bài thực hành

1. Tạo vhost `policy-lab`, cấp quyền tài khoản lab và khai báo bốn queue như phần 6; không đặt TTL/max-length trong client args.
2. Tạo `orders-defaults` priority 0 và `orders-retry` priority 10; dự đoán policy được chọn trên `lab.orders.retry.q` và giải thích vì sao không có `max-length=5000` từ defaults.
3. Tạo `orders-critical` priority 20 và kiểm tra bằng `list_queues name policy effective_policy_definition`.
4. Thêm một operator policy giới hạn `max-length=1000` và `message-ttl=60000`; giải thích vì sao retry queue vẫn giữ TTL 30000.
5. Dùng một Java queue declare riêng với `x-message-ttl=15000`; kiểm chứng precedence với user policy và operator limit.
6. Tạo hai user policies có cùng priority match cùng queue trong **môi trường test**, quan sát winner có thể không xác định rồi xóa hai policy đó ngay.
7. Tạo policy `--apply-to exchanges` cho một tham số exchange được hỗ trợ; chứng minh queue cùng tiền tố **không** bị ảnh hưởng.
8. Cập nhật `orders-retry` để thêm `max-length`, xác minh cấu hình sau reapply; rollback policy và xác minh queue vẫn tồn tại.
9. Viết một script/contract test đơn giản cho danh sách policy regex + priority + resources, fail nếu có tie hoặc queue quan trọng không match đúng policy mong đợi.
10. Thử thay queue type bằng policy và giải thích vì sao không được hỗ trợ; **không xóa queue production** để kiểm thử.

### Câu hỏi

1. Nếu hai user policies cùng match một queue, một policy có priority 5 và một policy có priority 20, policy nào có hiệu lực?
2. Nếu user policy priority 20 chỉ có `message-ttl`, có tự kế thừa `max-length` từ user policy priority 5 không?
3. Vì sao cùng pattern nhưng `--apply-to queues` không tác động tới exchange?
4. Khi hai policies cùng match, cùng priority, có thể dựa vào thứ tự tạo để xác định winner không?
5. Tại sao application `x-message-ttl` có thể che user policy TTL, còn operator policy vẫn giới hạn được?
6. Operator policy có phải là “user policy priority vô cực” không?
7. Tại sao không thể chuyển classic queue sang quorum bằng `set_policy`?
8. Policy priority có điều khiển thứ tự message được giao cho consumer không?

**Tiêu chí hoàn thành:** từ danh sách queue/exchange, vhost, regex, apply-to và priority, bạn dự đoán được **một user policy thắng**, phân biệt operator guard, tính được giá trị giới hạn có hiệu lực và xác minh bằng CLI/Management UI trước khi triển khai vào môi trường thật.

## 12. Tài liệu tham khảo

- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): regex, `apply-to`, policy priority, operator policies, precedence và các tham số không hỗ trợ.
- [RabbitMQ — rabbitmqctl Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): `set_policy`, `list_policies`, `set_operator_policy`, `clear_policy`, `list_queues`.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/policies/{vhost}`, `/api/operator-policies/{vhost}` và các HTTP methods.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): client optional arguments, policy precedence, queue types và declaration equivalence.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): định nghĩa `dead-letter-exchange` bằng policy, sự kiện dead-letter và đường routing.
- [RabbitMQ — Time-to-Live and Expiration](https://www.rabbitmq.com/docs/ttl): `message-ttl`, queue expiration, tác động đến message và broker.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): `max-length`, `max-length-bytes` và overflow.
- [RabbitMQ — Priority Support in Queues](https://www.rabbitmq.com/docs/priority): phân biệt message priority với policy priority và giới hạn theo queue type.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): delivery limit, replication, TTL và các tính năng queue type.

> **Ghi nhớ:** RabbitMQ chọn **một user policy có priority cao nhất** trong số các policy match **cùng vhost, regex và apply-to**. Các user policy definitions **không cộng dồn**; trường hợp cùng priority có thể được chọn không xác định. **Operator policy** là lớp guardrail riêng, còn client `x-arguments` có quy tắc precedence cần kiểm tra. Hãy xem cấu hình **hiệu lực trên queue cụ thể**, không chỉ danh sách policy đã khai báo.
