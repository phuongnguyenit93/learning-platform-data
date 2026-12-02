# Khai báo exchange, queue và binding đầu tiên bằng giao diện RabbitMQ

## 1. Mục tiêu của bài thực hành

Trong kiến trúc nhắn tin bất đồng bộ, ứng dụng thường **publish message vào exchange**, RabbitMQ **dựa trên binding để định tuyến vào queue**, rồi consumer mới lấy message để xử lý. Bài thực hành này xây dựng đường đi đó ngay trên **RabbitMQ Management UI**, giúp người học nhìn thấy topology trước khi viết publisher/consumer bằng Java hoặc Spring AMQP.

Sau khi hoàn thành, bạn có thể:

1. Đăng nhập giao diện quản trị RabbitMQ và chọn đúng **virtual host (vhost)**.
2. Tạo một **direct exchange** có tên rõ ràng.
3. Tạo một **queue** và hiểu các lựa chọn durable, auto-delete, type.
4. Tạo **binding** từ exchange đến queue với binding key.
5. Publish JSON test vào exchange, đối chiếu routing key và kiểm chứng message xuất hiện trong queue.
6. Phân biệt lỗi do thiếu exchange/queue/binding, quyền truy cập hoặc thao tác lấy message trong giao diện.

**Phạm vi:** Đây là lab khám phá topology bằng giao diện. Các tính năng như publisher confirm, manual consumer acknowledgement, retry, dead-letter, quorum queue và vận hành cluster sẽ được triển khai sâu hơn ở các bài thực hành tương ứng. Khi cần đưa vào sản xuất, phải cấu hình các bảo đảm đó theo yêu cầu nghiệp vụ.

## 2. Kết quả mong đợi: một đường đi thông điệp hoàn chỉnh

Ta mô phỏng dịch vụ đơn hàng phát sự kiện khi tạo đơn. Hãy dùng **cùng một bộ tên** trong toàn bộ bài:

| Thành phần | Giá trị trong lab | Vai trò |
|---|---|---|
| Vhost | `/` (hoặc vhost lab mà giảng viên cung cấp) | Không gian tên chứa exchange, queue, binding và quyền. |
| Exchange | `lab.orders.x` | Điểm publisher gửi vào. |
| Exchange type | `direct` | So khớp routing key với binding key **chính xác**. |
| Queue | `lab.orders.created.q` | Nơi giữ message chờ consumer xử lý. |
| Binding key | `orders.created` | Quy tắc nối exchange với queue. |
| Routing key khi publish | `orders.created` | Giá trị gửi kèm **lần publish** để broker định tuyến. |
| Ví dụ payload | JSON chứa `eventId`, `orderId`, `eventType` | Nội dung nghiệp vụ được lưu trong queue. |

```mermaid
flowchart LR
    P["Management UI<br/>Publish message"] -->|"exchange=lab.orders.x<br/>routing key=orders.created"| X{"Direct exchange<br/>lab.orders.x"}
    X -->|"Binding key:<br/>orders.created"| Q[("Queue<br/>lab.orders.created.q")]
    Q -->|"Get messages<br/>hoặc consumer Java"| C["Đọc / xử lý"]
```

Tại thời điểm đầu tiên, lab **chưa có consumer Java đang chạy**. Vì thế message được publish thành công và route đúng thường nằm ở trạng thái **Ready** trong queue. Dùng chức năng *Get messages* trên Management UI để xem payload là bước kiểm chứng trực quan.

> **Quy tắc cốt lõi:** Với direct exchange, message có `routing key = orders.created` sẽ vào queue được bind bởi `binding key = orders.created`. Khai báo queue mà chưa có binding đến exchange **không tự tạo đường đi** cho message.

## 3. Chuẩn bị môi trường quản trị

### 3.1. Điều kiện cần có

- RabbitMQ đã chạy và **management plugin/UI** được bật.
- Trình duyệt có thể truy cập địa chỉ Management UI, thường là `http://localhost:15672` trong môi trường local. **Port 15672** phục vụ giao diện/API quản trị; **port 5672** thường phục vụ kết nối AMQP của ứng dụng.
- Tài khoản RabbitMQ có quyền truy cập giao diện và đủ quyền **configure**, **write**, **read** trên vhost dùng trong lab.
- Không có tài nguyên trùng tên với định nghĩa khác được tạo từ trước. Nếu đã có, kiểm tra chi tiết trước khi chỉnh sửa.

Nếu đã có RabbitMQ do lớp học hoặc tổ chức cung cấp, dùng URL, tài khoản và vhost được cấp. Không cần tự khởi chạy thêm broker.

### 3.2. Tùy chọn: chạy RabbitMQ Management bằng Docker trên máy cá nhân

Nếu máy đã cài Docker và chưa có RabbitMQ, có thể chạy một container phục vụ **lab cục bộ**:

```powershell
docker run -d --name rabbitmq-ui-lab `
  -p 127.0.0.1:5672:5672 `
  -p 127.0.0.1:15672:15672 `
  -e RABBITMQ_DEFAULT_USER=labadmin `
  -e RABBITMQ_DEFAULT_PASS=lab-local-password `
  rabbitmq:4-management
```

Lệnh trên dùng cú pháp xuống dòng PowerShell bằng ký tự **backtick** ở cuối dòng và đặt mật khẩu minh họa **chỉ cho môi trường local**. Với Linux/macOS, có thể viết lệnh trên một dòng hoặc dùng ký tự nối dòng phù hợp shell. Mapping `127.0.0.1` hạn chế truy cập từ bên ngoài máy. Trong môi trường được chia sẻ, phải dùng secret riêng, TLS và phân quyền cụ thể; không sao chép mật khẩu minh họa vào hệ thống thực.

Mở `http://localhost:15672` và đăng nhập bằng `labadmin` / `lab-local-password`. Nếu container chưa sẵn sàng, xem log bằng `docker logs rabbitmq-ui-lab` và thử truy cập lại sau khi broker khởi động hoàn toàn.

**Lưu ý về dữ liệu:** Nếu không gắn volume lưu trữ, xóa container có thể làm mất topology và message của lab. Việc tắt/mở container không đồng nghĩa với xóa container; các hành động xóa cần được thực hiện có chủ đích.

### 3.3. Định vị trên Management UI

Các phiên bản RabbitMQ có thể đặt nhãn hơi khác nhau, nhưng thường có các khu vực:

| Khu vực giao diện | Tìm gì? | Dùng trong bước nào? |
|---|---|---|
| **Overview** | Trạng thái broker, tổng số queue, connection và message. | Xác nhận broker hoạt động. |
| **Exchanges** | Danh sách exchange, phần tạo exchange mới. | Bước 1 và publish test. |
| **Queues and Streams** (hoặc **Queues**) | Danh sách queue, phần tạo queue mới, số message. | Bước 2 và kiểm chứng kết quả. |
| **Admin** | Users, virtual hosts, permissions, policies khi tài khoản có quyền quản trị. | Xử lý vhost/quyền khi cần. |

Tài nguyên trong các bước sau phải ở **cùng một vhost**. Vhost `/` trong lab là tên vhost mặc định, **không phải dấu phân cách của đường dẫn URL**.

## 4. Bước 1 — Tạo exchange bằng giao diện

1. Chọn tab **Exchanges**.
2. Tìm khu vực **Add a new exchange** hoặc nút tạo exchange mới.
3. Chọn vhost `/` nếu giao diện hiển thị ô chọn vhost.
4. Nhập các giá trị sau, giữ arguments mặc định trống và xác nhận bằng nút **Add exchange** / **Create**.

| Trường trong UI | Giá trị | Giải thích |
|---|---|---|
| **Name** | `lab.orders.x` | Tên exchange trong vhost đang chọn. |
| **Type** | `direct` | So khớp routing key với binding key theo quy tắc bằng nhau. |
| **Durability** / **Durable** | **Durable** / bật | Giữ định nghĩa exchange qua lần khởi động lại broker. |
| **Auto delete** | Tắt | Không để exchange tự xóa do điều kiện auto-delete. |
| **Internal** (nếu có) | Tắt | Cho phép publisher trực tiếp gửi đến exchange. |
| **Arguments** | Trống | Lab chưa cần alternate exchange hay argument mở rộng. |

**Kiểm chứng:** exchange `lab.orders.x` xuất hiện trong danh sách với **Type = direct** và **Durable** tương ứng. Bấm vào tên exchange để mở trang chi tiết. Lúc này phần **Bindings** chưa cần có binding tới queue của lab.

### Vì sao chọn direct?

Vì `orders.created` là một khóa xác định, direct exchange giúp quan sát quan hệ **một khóa publish khớp một binding key** mà không cần hiểu wildcard. Sau này có thể dùng `topic` cho các mẫu như `orders.*` hoặc `orders.#`, và dùng `fanout` khi muốn phát đến nhiều queue không xét routing key.

Exchange **không phải queue**: message được publish vào exchange, rồi broker quyết định queue đích. Tạo exchange thành công không có nghĩa đã có nơi lưu message.

## 5. Bước 2 — Tạo queue bằng giao diện

1. Chọn **Queues and Streams** hoặc **Queues**.
2. Tìm **Add a new queue** hoặc nút tạo queue mới.
3. Chọn cùng vhost `/` đã dùng cho exchange.
4. Khai báo queue theo bảng rồi chọn **Add queue** / **Create**.

| Trường trong UI | Giá trị lab | Giải thích |
|---|---|---|
| **Name** | `lab.orders.created.q` | Queue chứa thông điệp đơn hàng mới. |
| **Type** | **Classic**, nếu UI cho phép chọn | Dùng loại queue cơ bản để học routing; một số phiên bản dùng loại mặc định theo vhost. |
| **Durability** / **Durable** | **Durable** / bật | Giữ định nghĩa queue khi broker restart. |
| **Auto delete** | Tắt | Queue không tự xóa khi không còn consumer theo điều kiện auto-delete. |
| **Exclusive** (nếu có) | Tắt | Không ràng buộc queue với một connection cụ thể. |
| **Arguments** | Trống | Chưa thiết lập TTL, dead-letter hoặc độ dài tối đa. |

Nếu UI cho chọn queue type và máy đang cấu hình vhost mặc định là loại khác, hãy **chọn Classic rõ ràng** để kết quả nhất quán. Nếu hệ thống quản trị không cho thay đổi loại hoặc cấm classic queue, dùng loại được giảng viên cung cấp và ghi nhận khác biệt. Không sửa queue đang hoạt động để ép đổi từ classic sang quorum: đây là thay đổi cần kế hoạch di chuyển riêng.

**Kiểm chứng:** `lab.orders.created.q` xuất hiện trong danh sách. Mở trang chi tiết để kiểm tra tên, vhost, độ bền và loại queue. Ở thời điểm chưa publish, số **Ready** thường bằng 0.

### Durable queue có đồng nghĩa message không mất?

Không. `durable=true` chủ yếu yêu cầu **định nghĩa queue** tồn tại sau restart. Tính bền vững của các **message** còn liên quan đến message persistence (`delivery_mode=2` cho đường phát phù hợp), publisher confirms, cơ chế lưu trữ của loại queue và loại sự cố cần chịu được. Bài này tập trung việc dựng topology; không dùng một lần nhấn Publish trong UI để kết luận đã có bảo đảm end-to-end.

## 6. Bước 3 — Tạo binding từ exchange sang queue

Đây là bước quan trọng nhất để hoàn chỉnh đường đi.

1. Quay lại tab **Exchanges** và mở **`lab.orders.x`**.
2. Tìm phần **Bindings** trên trang chi tiết exchange.
3. Trong khu vực thêm binding (thường là **Add binding from this exchange**), chọn đích **To queue**.
4. Điền thông tin sau rồi xác nhận **Bind**.

| Trường trong UI | Giá trị |
|---|---|
| **Destination type** | `Queue` |
| **Destination** / **To queue** | `lab.orders.created.q` |
| **Routing key** / **Binding key** | `orders.created` |
| **Arguments** | Để trống |

Tùy phiên bản, cũng có thể mở trang chi tiết **queue** và tạo binding **from exchange** với cùng thông số. Hai cách biểu diễn cùng một quan hệ:

```text
exchange: lab.orders.x
    -- binding key: orders.created -->
queue:    lab.orders.created.q
```

**Kiểm chứng:** trong danh sách bindings của exchange hoặc queue xuất hiện liên kết từ `lab.orders.x` tới `lab.orders.created.q` với key `orders.created`. Đọc lại cả ba thành phần; chỉ giống tên queue nhưng khác vhost hoặc khác binding key vẫn làm kết quả sai.

### Binding key không phải routing key của một message

`orders.created` trên binding là **quy tắc đã lưu trong topology**. Khi publish, ta sẽ nhập `orders.created` vào ô **Routing key** của **message cụ thể**. RabbitMQ so khớp hai giá trị khi định tuyến; hai ô này không tự đồng bộ và có thể khác nhau. Với direct exchange, nếu publisher gửi `orders.cancelled` và không có binding key tương ứng thì message sẽ **không đến** queue lab.

## 7. Bước 4 — Publish một message JSON ngay trên UI

Sau khi đã thấy binding đúng, gửi một sự kiện giả lập:

1. Mở **Exchanges → `lab.orders.x`**.
2. Cuộn đến phần **Publish message**.
3. Đặt ô **Routing key** là `orders.created`.
4. Dán payload JSON bên dưới vào ô **Payload**.
5. Nếu giao diện cho khai báo **Properties**, có thể đặt `content_type` tương ứng `application/json`. Có thể để phần này mặc định trong lần thử đầu để tập trung vào routing; JSON vẫn là chuỗi byte ứng dụng gửi.
6. Nhấn **Publish message** một lần.

```json
{
  "eventId": "evt-lab-001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "ORD-LAB-001",
  "customerId": "CUS-LAB-01",
  "totalAmount": 250000,
  "currency": "VND"
}
```

**Kết quả mong đợi:** UI thông báo publish được thực hiện. Quay lại queue `lab.orders.created.q`, làm mới thông tin nếu cần; khi chưa có consumer khác, số lượng message **Ready** thường tăng thêm 1.

> **Giới hạn của nút Publish:** Phản hồi thao tác giao diện không phải bằng chứng consumer đã xử lý message. Nếu binding không khớp, việc gửi đến một exchange đang tồn tại chưa chắc đồng nghĩa có message trong queue đích. Luôn kiểm tra queue và binding thực tế.

### Thuộc tính message có thể bổ sung sau

Sau khi publish cơ bản thành công, bạn có thể thử các properties như `message_id`, `content_type`, `delivery_mode=2` theo định dạng form của phiên bản UI. Các giá trị này thuộc **từng message**, khác với `durable` của exchange/queue. Nếu phiên bản UI yêu cầu JSON object cho properties, nhập theo hướng dẫn ngay trên form; không sửa phần **Arguments** của exchange/queue để mô phỏng properties của message.

## 8. Bước 5 — Kiểm tra message trong queue

1. Mở tab **Queues and Streams/Queues**.
2. Chọn **`lab.orders.created.q`**.
3. Quan sát các số liệu **Ready**, **Unacked** và **Total** (tên hiển thị có thể khác).
4. Tìm khu vực **Get messages**. Chỉ lấy **1 message** ở lần kiểm chứng đầu.
5. Đọc kỹ lựa chọn **Ack mode** hoặc **Requeue** trước khi bấm **Get Message(s)**.

| Cách lấy/xác nhận trong UI | Tác động cần hiểu |
|---|---|
| **Requeue** / chế độ yêu cầu đưa message trở lại queue | Thích hợp khi muốn xem payload rồi giữ lại message để consumer xử lý sau; có thể ảnh hưởng thứ tự phân phối và metadata redelivery. |
| **Ack, không requeue** | Broker coi message được lấy là đã xác nhận và loại khỏi queue. Dùng khi muốn tiêu thụ message test. |
| **Reject/Nack, không requeue** | Broker từ chối delivery; nếu có dead-letter topology phù hợp, message có thể được chuyển sang đó, nếu không có thể bị loại. |

Tên và tập hợp lựa chọn khác nhau theo phiên bản RabbitMQ Management UI. **Không chọn bừa một Ack mode**: nếu lab chỉ cần đọc nội dung, hãy chọn chế độ đưa lại queue nếu giao diện cung cấp, hoặc chấp nhận rằng lần đọc sẽ tiêu thụ message và publish lại khi cần.

Một lần lấy thành công sẽ cho thấy payload JSON, cùng các thông tin như routing key, exchange, headers/properties khi có. Có thể gặp:

```text
Payload:
{"eventId":"evt-lab-001","eventType":"OrderCreated",...}

Exchange:    lab.orders.x
Routing key: orders.created
Queue:       lab.orders.created.q
```

**Quan sát quan trọng:** `Ready = 1` trước khi bấm Get và `Ready = 0` sau khi lấy với ack không requeue là hành vi đúng. Nếu chọn requeue, message có thể lại ở `Ready` sau thao tác. Đừng kết luận queue mất message chỉ dựa vào một ảnh chụp số liệu khi chưa biết chế độ Get đã dùng.

### Ready và Unacked nói lên điều gì?

- **Ready:** số message đang ở queue và sẵn sàng được giao. Nếu có binding đúng nhưng không có consumer, message test thường nằm tại đây.
- **Unacked:** số message đã giao cho consumer dùng manual acknowledgement nhưng chưa được xác nhận. Giá trị này thường tăng khi consumer đang xử lý, không nhất thiết tăng khi chỉ mở trang queue.
- **Total:** thường phản ánh tổng số message trong hai nhóm trên, tùy cách UI hiển thị/thời điểm lấy mẫu.

Management UI cập nhật các chỉ số theo chu kỳ; dùng **Refresh** hoặc chức năng làm mới thích hợp và kiểm tra lại trước khi kết luận. Nếu một consumer Java/Spring AMQP đã chạy trên queue, nó có thể lấy và ack message nhanh khiến Ready về 0 ngay sau publish.

## 9. Bài thử nhỏ: thay đổi routing key để thấy binding hoạt động

Khi đường đi chuẩn đã thành công, thử thêm **một lần publish khác**, giữ nguyên exchange `lab.orders.x` nhưng thay routing key:

```text
Routing key: orders.cancelled
Payload:     {"eventId":"evt-lab-002","eventType":"OrderCancelled","orderId":"ORD-LAB-001"}
```

Vì exchange là **direct** và chỉ có binding key `orders.created`, message `orders.cancelled` **không được định tuyến** vào `lab.orders.created.q`. Không nhất thiết có thông báo lỗi rõ ràng từ thao tác publish: kết quả phụ thuộc cờ mandatory/returned message và giao diện.

Sau đó có thể chọn một trong hai cách để kiểm chứng quy tắc:

1. **Đổi routing key của lần publish tiếp theo về `orders.created`**: message mới lại vào queue mà không cần sửa topology.
2. **Thêm binding mới** từ exchange tới queue với binding key `orders.cancelled`, rồi publish thử lại message cancelled: lúc này queue cũng nhận được message cancelled.

Đây là thí nghiệm trực tiếp cho thấy **routing key nằm trong một lần publish**, còn **binding key là cấu hình định tuyến tồn tại trên broker**.

| Lần thử | Routing key | Binding hiện có | Dự kiến vào `lab.orders.created.q`? |
|---|---|---|---|
| A | `orders.created` | `orders.created` | Có. |
| B | `orders.cancelled` | Chỉ `orders.created` | Không. |
| C | `orders.cancelled` | Thêm `orders.cancelled` | Có. |

Nếu muốn giữ lab ở trạng thái ban đầu, hãy xóa **binding bổ sung** `orders.cancelled` sau bài thử, nhưng giữ nguyên binding `orders.created`.

## 10. Lỗi thường gặp và cách xác định nguyên nhân

| Hiện tượng | Nguyên nhân cần kiểm tra | Hành động trên UI |
|---|---|---|
| Không truy cập được `localhost:15672` | Broker/container chưa chạy, plugin chưa bật, map port sai, port bận hoặc URL khác. | Kiểm tra trạng thái RabbitMQ/Docker, URL và port được cấp; không nhầm 5672 với 15672. |
| Đăng nhập được nhưng không thấy queue/exchange | Chọn sai vhost hoặc danh sách đã lọc; quyền không đủ. | Xem vhost trong danh sách/chi tiết, lọc theo tên và kiểm tra quyền tài khoản. |
| Không tạo được exchange hoặc queue | Thiếu quyền configure, tên trùng với định nghĩa không tương đương, tham số không hợp lệ. | Kiểm tra thông báo lỗi; đối chiếu Type, Durable và Arguments của tài nguyên đã tồn tại. |
| Không tạo binding | Nhập sai tên queue, exchange khác vhost hoặc thiếu quyền liên quan. | Chọn đúng destination, xem lại cả hai tài nguyên trong cùng vhost. |
| Publish báo thành công nhưng Ready vẫn 0 | Routing key không khớp; không có binding; consumer khác đã lấy; TTL/limit hoặc UI chưa cập nhật. | Xem Bindings, routing key của lần gửi, consumer và số liệu queue; publish lại một message có ID mới nếu cần. |
| Có message nhưng Get không thấy | Get được thực hiện sai queue/vhost, message đã bị consumer khác lấy hoặc xử lý, hoặc chế độ get làm nó biến mất. | Mở đúng queue và đọc trạng thái trước/sau Get; xem consumer connections. |
| Exchange/queue biến mất sau restart | Khai báo transient/auto-delete hoặc xóa tài nguyên/container. | Kiểm tra Durable, Auto delete, lifecycle của container và vhost. |
| `PRECONDITION_FAILED` / lỗi 406 | Khai báo lại tài nguyên có thuộc tính không tương đương. | Đọc định nghĩa hiện có; xử lý thay đổi topology có kế hoạch, tránh xóa queue đang chứa dữ liệu thật. |
| `ACCESS_REFUSED` / không có quyền | User thiếu configure/write/read hoặc quyền vhost. | Dùng tài khoản lab phù hợp; người quản trị kiểm tra permission chính xác. |

**Trình tự chẩn đoán nhanh:** cùng vhost → exchange có tồn tại → queue có tồn tại → binding đúng → routing key lúc publish đúng → Ready/Unacked và consumer → chế độ Get/Ack. Cách kiểm tra này hữu ích hơn việc lập tức xóa và tạo lại queue.

### Một số hiểu nhầm cần tránh

- **“Tạo queue là đủ để nhận message.”** Chưa đủ nếu publisher gửi vào một exchange riêng và chưa có binding phù hợp.
- **“Exchange lưu message chờ xử lý.”** Exchange định tuyến; queue là nơi message được lưu và phân phối cho consumer theo semantics của RabbitMQ.
- **“Binding key phải là một trường trong JSON body.”** Broker direct exchange so khớp routing key của lệnh publish với key của binding, không đọc trường tùy ý trong JSON để route.
- **“Durable queue luôn làm message bất tử.”** Còn phụ thuộc persistence, confirms, policy, loại queue và cách xử lý của ứng dụng.
- **“Get messages chỉ xem, không thay đổi trạng thái.”** Tùy Ack mode/Requeue, thao tác này có thể tiêu thụ hoặc từ chối message.
- **“Publish trong UI tương đương một publisher production.”** UI thích hợp để học và kiểm thử thủ công; ứng dụng thực cần xử lý lỗi, confirm, retry, idempotency và quan sát.

## 11. Vận hành an toàn và dọn tài nguyên sau lab

### Bảo mật và quản trị

Trong lớp học, tài khoản lab có thể được cấp quyền rộng để khám phá UI; khi triển khai thực tế nên phân quyền theo vhost, tách quyền cấu hình topology với quyền publish/consume khi phù hợp, bật TLS và không dùng mật khẩu minh họa. UI quản trị có thể hiển thị payload và metadata chứa dữ liệu nghiệp vụ: chỉ dùng message giả lập không có thông tin khách hàng thật.

Nếu dùng RabbitMQ theo cụm, Management UI có thể được truy cập qua một node trong cluster; cần quan tâm trạng thái node/queue, cơ chế sao chép của **quorum queue**, việc giám sát memory/disk và các quyền tương ứng. Không lấy kết quả một lần publish thủ công làm phép kiểm thử khả năng chịu lỗi cluster.

### Dọn tài nguyên có chủ đích

Sau khi kiểm tra xong, bạn có thể giữ lại topology để dùng cho bài Java/Spring AMQP tiếp theo. Nếu giảng viên yêu cầu dọn lab, chỉ xóa các tài nguyên **đã tạo riêng cho lab** và chắc chắn không có dịch vụ khác đang dùng:

1. Trong **Exchanges** hoặc **Queues**, gỡ binding thử nghiệm nếu có.
2. Kiểm tra queue `lab.orders.created.q` còn message hay consumer nào không. Xóa queue sẽ xóa những message còn trong nó.
3. Xóa queue `lab.orders.created.q`, rồi xóa exchange `lab.orders.x` nếu không còn dùng.
4. Nếu đã tự tạo container `rabbitmq-ui-lab`, chỉ xóa container khi đã xác nhận không cần giữ nội dung lab.

Không xóa exchange mặc định của RabbitMQ hoặc tài nguyên dùng chung vì chúng không thuộc phạm vi của bài tập này. Nếu học trên một broker do tổ chức cung cấp, tuân thủ quy định của môi trường đó trước khi xóa.

## 12. Tự kiểm tra kết quả

Đến cuối lab, bạn có thể trả lời và chứng minh bằng màn hình Management UI:

| Kiểm tra | Tiêu chí đạt |
|---|---|
| Exchange | `lab.orders.x` tồn tại trong đúng vhost, type `direct`, durable. |
| Queue | `lab.orders.created.q` tồn tại trong cùng vhost, durable; type phù hợp lab. |
| Binding | Có liên kết từ `lab.orders.x` tới `lab.orders.created.q` với key `orders.created`. |
| Publish | Gửi message JSON vào exchange với routing key `orders.created`. |
| Route | Queue nhận được message khi chưa có consumer khác lấy; có thể xem bằng Get messages. |
| Kiểm chứng | Nhận diện được payload, message properties (nếu khai báo) và hậu quả của Ack/Requeue. |
| Thử sai key | Hiểu vì sao `orders.cancelled` không đi vào queue khi chưa có binding tương ứng. |

**Kết luận thực hành:** Bạn đã tự tạo đường định tuyến **publisher → direct exchange → binding → queue** bằng giao diện RabbitMQ và gửi message thử qua đường đó. Khi chuyển sang Java hoặc Spring AMQP, ứng dụng sẽ sử dụng cùng các tên exchange/queue/routing key; công việc tiếp theo là xử lý consumer acknowledgement, publisher confirms, retry/dead-letter và các yêu cầu độ tin cậy của hệ thống thật.
