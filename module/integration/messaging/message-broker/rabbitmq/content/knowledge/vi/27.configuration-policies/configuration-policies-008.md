# Giới hạn connection, channel, queue theo tài khoản hoặc virtual host trong RabbitMQ

Một cụm RabbitMQ có thể phục vụ nhiều ứng dụng, mỗi ứng dụng sử dụng nhiều kết nối AMQP, channel và queue. Nếu một service mở connection mới cho mỗi HTTP request hoặc tạo queue tạm nhưng không dọn dẹp, tài nguyên của broker có thể bị chiếm hết và ảnh hưởng những ứng dụng khác. **Resource limits** giúp quản trị viên đặt giới hạn nhằm ngăn sai sót của một tenant lan rộng.

Bài học thuộc chương **Cấu hình và chính sách** của module RabbitMQ, tập trung vào **giới hạn số lượng** connection, channel, queue theo **tài khoản (user)**, **virtual host (vhost)** và những mức trần khác có liên quan. Ta sẽ phân biệt chúng với policy giới hạn **độ dài queue**, kiểm tra bằng lệnh `rabbitmqctl`/HTTP API và thực hành bằng Java Client hoặc Spring AMQP. Nội dung chính áp dụng cho RabbitMQ AMQP 0-9-1; các giao thức khác có thể có giới hạn kết nối/phiên riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích mối quan hệ giữa RabbitMQ user, vhost, connection, channel và queue.
- Phân biệt chính xác quota `max-connections`, `max-channels` và `max-queues` theo phạm vi.
- Cấu hình, đọc lại và gỡ giới hạn bằng `rabbitmqctl` hoặc HTTP Management API.
- Phân biệt per-user limits với per-vhost limits, per-connection channel cap và per-node/cluster caps.
- Tính nhu cầu quota dựa trên số replica, listener concurrency, channel pool và số queue dự kiến.
- Tạo bài lab chứng minh kết nối, channel mới và queue declaration bị từ chối khi vượt ngưỡng.
- Xử lý lỗi vượt quota mà không retry vô hạn hoặc xóa queue chứa dữ liệu.
- Biết vì sao quota chỉ tạo **soft isolation**, không thay thế quyền truy cập, monitoring và bảo vệ tài nguyên hệ thống.

## 2. Nhìn tổng thể: cái gì thuộc user, cái gì thuộc vhost?

RabbitMQ là hệ thống multi-tenant. **Vhost** là không gian tên logic của exchange, queue, binding và quyền truy cập. Khi tạo AMQP 0-9-1 connection, client chọn **một vhost**; connection đó không thể trực tiếp khai báo queue trong vhost khác. **User** là danh tính xác thực, có thể được cấp quyền vào nhiều vhost.

Trên mỗi AMQP 0-9-1 connection, ứng dụng có thể mở nhiều **channel**. Channel là phiên logic để publish, consume hoặc khai báo topology. Queue nằm trong một vhost, không phải thuộc riêng một user theo nghĩa quota số lượng.

```mermaid
flowchart TB
    U1["User: orders_app<br/>user limits: connections, channels"]
    U2["User: billing_app<br/>user limits: connections, channels"]
    V1["Vhost: /orders<br/>vhost limits: connections, queues"]
    V2["Vhost: /billing<br/>vhost limits: connections, queues"]
    U1 -->|"connection A"| V1
    U1 -->|"connection B"| V2
    U2 -->|"connection C"| V2
    V1 --> Q1["Queue orders.created"]
    V2 --> Q2["Queue billing.inbox"]
    V2 --> Q3["Queue billing.dlq"]
    N["Node limits + channel-per-connection limit"] -.-> V1
    N -.-> V2
```

**Điểm mấu chốt:** Một connection của `orders_app` vào `/billing` được tính vào quota connection của **user orders_app**, đồng thời vào quota connection của **vhost /billing**. Nhiều channel trong connection đó dùng quota channel của user và chịu trần channel **trên connection**. Queue được tạo tại `/billing` dùng quota queue của vhost bất kể user nào tạo nó.

### Bảng phạm vi giới hạn

| Giới hạn | Phạm vi tính | Tên cấu hình | Có phải quota số lượng queue/user? |
| --- | --- | --- | --- |
| Connection của **user** | Các connection mà user mở, kể cả trên các vhost được cấp quyền | `rabbitmqctl set_user_limits ... max-connections` | Không |
| Channel của **user** | Tổng channel đang mở trên **mọi connection của user** theo tài liệu RabbitMQ hiện hành | `rabbitmqctl set_user_limits ... max-channels` | Không |
| Connection của **vhost** | Tổng client connection vào vhost, từ **mọi user** | `rabbitmqctl set_vhost_limits ... max-connections` | Không |
| Queue của **vhost** | Tổng queue được tạo trong vhost, không phân biệt người tạo | `rabbitmqctl set_vhost_limits ... max-queues` | **Có, nhưng là theo vhost, không phải từng user** |
| Channel **trên một connection** | Số AMQP channel multiplex trên connection đó | `max_channels_per_connection` (alias cũ: `channel_max`) | Không |
| Connection **trên node** | Số client connection đến một RabbitMQ node | `max_connections` (alias cũ: `connection_max`) | Không |
| Channel **trên node** | Tổng channel trên mọi connection ở node | `channel_max_per_node` | Không |
| Queue **trên cluster** | Tổng số queue toàn cụm | `cluster_queue_limit` | Không |

**Lưu ý theo phiên bản:** Tài liệu *Per-user Resource Limits* của RabbitMQ 4.4 nêu rõ `max-channels` tính **tổng channel qua tất cả connection của user**. Một số đoạn ví dụ trong trang manpage dùng cách diễn đạt ngắn \"on a connection\" dễ gây nhầm. Khi vận hành, ưu tiên trang hướng dẫn per-user của **version RabbitMQ đang triển khai** và kiểm thử trên chính phiên bản đó. Không đồng nhất giới hạn per-user channel với `max_channels_per_connection`. 

## 3. Giới hạn có ích trong trường hợp nào?

| Vấn đề | Giới hạn phù hợp | Tại sao |
| --- | --- | --- |
| Một service quên đóng TCP connection | User `max-connections` | Ngăn user đó mở connection mới không giới hạn |
| Nhiều service trên cùng vhost mở quá nhiều connection | Vhost `max-connections` | Bảo vệ vhost bất kể user nào gây tải |
| Một user mở nhiều channel trên nhiều connection | User `max-channels` | Giảm nguy cơ channel leak và tăng RAM/CPU |
| Một connection mở quá nhiều channel | `max_channels_per_connection` | Giới hạn mức multiplex của từng connection |
| Một tenant tạo hàng nghìn queue tạm | Vhost `max-queues` | Chặn số queue mới vượt ngân sách vhost |
| Nhiều tenant cộng dồn làm quá tải một node | Node `max_connections` / `channel_max_per_node` | Bảo vệ tài nguyên toàn node |
| Tổng queue toàn cụm tăng ngoài kế hoạch | `cluster_queue_limit` | Guardrail ở cấp cluster |
| Một queue tích lũy quá nhiều message | Policy `max-length` hoặc `max-length-bytes` | Đây là **giới hạn độ dài queue**, không phải số queue |

Không có một quota mặc định tên `max-queues-per-user` tương đương `max-queues` trên vhost trong nhóm lệnh chuẩn đang xét. Nếu muốn chia ngân sách queue theo từng team, nên cấp **vhost riêng cho team**, áp dụng vhost quota và quyền riêng. Regex `configure` trong permissions có thể giới hạn tên tài nguyên mà user được tạo, nhưng **không thay thế quota đếm số lượng**.

## 4. Ví dụ tổng hợp: hai ngưỡng cùng áp dụng lên một kết nối

Giả sử:

- User `orders_app`: tối đa **3 connection** trên các vhost có quyền, tối đa **8 channel tổng**.
- Vhost `limits_lab`: tối đa **2 connection của mọi user**, tối đa **2 queue**.
- Broker đặt `max_channels_per_connection=6`.

| Hành động | Kết quả dự kiến | Nguyên nhân |
| --- | --- | --- |
| `orders_app` mở connection 1 và 2 vào `limits_lab` | Cho phép nếu còn quota node | User 2/3, vhost 2/2 |
| User khác thử mở connection 3 vào `limits_lab` | Bị từ chối | Vhost đã đủ 2 connection |
| `orders_app` mở connection vào **vhost khác** còn quyền | Có thể cho phép | Vhost khác có ngân sách riêng, user chưa quá 3 |
| `orders_app` đã mở tổng 8 channel qua các connection | Không mở thêm channel thứ 9 | Chạm quota channel theo user |
| Một connection muốn mở channel thứ 7 | Không được nếu trần negotiated là 6 | Chạm trần channel **của connection** |
| Trong `limits_lab` đã có 2 queue, bất kỳ user nào khai báo queue mới | Bị từ chối | Vhost đã đủ `max-queues=2` |
| Publish vào queue đã tồn tại, khi quota queue đã đầy | Không bị chặn **chỉ vì max-queues** | Giới hạn này chặn **tạo queue mới**, không phải số message |

Đây là ví dụ lý thuyết; hành vi lỗi, exception và thời điểm client phát hiện phụ thuộc protocol/client và phiên bản broker. Việc đặt quota thấp **không phải thao tác tự động xóa queue** hay phục hồi broker. Đừng coi hai lớp quota đơn giản là một phép `min(...)` duy nhất cho mọi tình huống: user quota trải qua nhiều vhost; vhost quota cộng mọi user.

## 5. Chuẩn bị vhost và tài khoản kiểm thử

Những ví dụ bên dưới giả định admin đang dùng `rabbitmqctl` trên máy có quyền quản trị RabbitMQ. Chỉ thực hiện trên **broker/vhost lab**, không áp thẳng quota 2 connection/2 queue lên production.

### 5.1. Tạo tài nguyên lab

```bash
# Thực hiện bằng tài khoản quản trị RabbitMQ trên node lab.
rabbitmqctl add_vhost limits_lab

# Thay mật khẩu mẫu bằng secret thử nghiệm riêng; tránh dùng mật khẩu thật
# trên terminal history, log CI hoặc repository.
rabbitmqctl add_user quota_lab_user 'LAB_PASSWORD_CHANGE_ME'

# Quyền rộng chỉ dành cho vhost cách ly trong lab.
# Ba biểu thức lần lượt là configure, write và read regex.
rabbitmqctl set_permissions -p limits_lab quota_lab_user '.*' '.*' '.*'
```

Trên Windows khi dùng `rabbitmqctl.bat`, cú pháp quote chuỗi JSON và password khác Bash/PowerShell; các phần tiếp theo sẽ trình bày lệnh dưới dạng Bash/Linux rồi đưa thêm ví dụ Windows.

**Không tạo thêm admin tag** cho `quota_lab_user`: đây là user thử nghiệm chỉ cần quyền khai báo queue và publish/consume trong `limits_lab`. Quản trị giới hạn là thao tác riêng của admin, không trao cho user ứng dụng.

### 5.2. Phân biệt quyền với quota

Một user có thể đăng nhập thành công nhưng không có quyền trên vhost, dẫn đến `ACCESS_REFUSED` hoặc lỗi authorization. Ngược lại, một user **đủ quyền** có thể bị từ chối tạo connection/queue vì quota.

| Khía cạnh | Quyền truy cập | Resource limits |
| --- | --- | --- |
| Mục tiêu | Ai được thao tác trên tài nguyên nào? | Tối đa bao nhiêu tài nguyên được sử dụng? |
| Cấu hình | `set_permissions -p ...`, topic permissions | `set_user_limits` / `set_vhost_limits` |
| Có thể cùng xảy ra? | Có | Có |
| Cách kiểm tra | `list_permissions -p limits_lab` | `list_user_limits`, `list_vhost_limits` |
| Khi có lỗi | Đối chiếu regex/name/vhost | Đếm connection/channel/queue và quota |

Vhost cung cấp **cách ly logic**, không cách ly tài nguyên vật lý tuyệt đối: CPU, RAM, disk, file descriptors và broker nodes vẫn được chia sẻ. Nếu tenant không tin cậy nhau, quota và permission không thay thế cluster riêng.

## 6. Đặt quota theo tài khoản bằng `set_user_limits`

RabbitMQ hỗ trợ hai giới hạn chính cho user:

1. `max-connections`: số connection mà user có thể mở.
2. `max-channels`: số channel user có thể mở **tổng cộng** trên các connection của user (theo tài liệu hiện hành).

Lệnh minh họa:

```bash
# User tối đa 3 connection và 8 channel tổng.
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 3, "max-channels": 8}'

# Kiểm tra cấu hình được broker lưu.
rabbitmqctl list_user_limits quota_lab_user
```

Khi chọn `max-channels`, cần tính tổng channel do listener, publisher, publisher confirms, RPC, administration và các tác vụ AMQP khác sử dụng. Với Spring AMQP, connection factory và listener container có thể tự tạo/giữ nhiều channel; đặt `max-channels=1` cho một service nhiều consumer thường là quá thấp.

### 6.1. Một số tính chất không được nhầm lẫn

- Nếu user được cấp quyền nhiều vhost, **cùng user** chia sẻ quota của user. Mở connection vào vhost B có thể bị chặn vì user đã đạt giới hạn từ vhost A.
- `max-channels` của user không phải giới hạn số **consumer**. Một channel có thể có consumer, publisher hoặc thao tác topology; con số cần quan sát là **channel đang mở**.
- RabbitMQ còn trần channel do connection negotiate, vì vậy user còn quota 8 channel chưa chắc một connection được mở đủ 8 nếu `max_channels_per_connection=6`.
- Per-user quota không tạo ra giới hạn số queue riêng cho user. Queue count là chuyện của vhost quota.
- Lệnh thay đổi quota **không tự tăng capacity của node** và không sửa lỗi leak trong ứng dụng.

### 6.2. Kiểm tra và gỡ giới hạn của user

```bash
# Xem cấu hình:
rabbitmqctl list_user_limits quota_lab_user

# Gỡ lần lượt những giới hạn đã áp dụng trong lab.
rabbitmqctl clear_user_limits quota_lab_user max-connections
rabbitmqctl clear_user_limits quota_lab_user max-channels

# Hoặc gỡ tất cả giới hạn của user lab:
rabbitmqctl clear_user_limits quota_lab_user all
```

**Không lạm dụng giá trị `0` để \"tắt\" mọi quota:** tài liệu CLI và hướng dẫn hiện hành có những cách diễn đạt dễ gây hiểu lầm về giá trị đặc biệt của user limit. Khi mục đích là **gỡ** user limit, sử dụng `clear_user_limits` hoặc HTTP `DELETE` rõ nghĩa. Với vhost, tài liệu chính thức nêu rõ `max-connections=0` **chặn kết nối mới** và `-1` biểu thị không giới hạn.

## 7. Đặt quota theo virtual host bằng `set_vhost_limits`

Per-vhost hỗ trợ:

- `max-connections`: **tổng** AMQP client connection vào vhost từ nhiều user.
- `max-queues`: **tổng** queue được khai báo trong vhost, bất kể user khai báo. Không phải số message, số binding hay số consumer.

```bash
# 2 connection và 2 queue tối đa trong vhost test.
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 2, "max-queues": 2}'

# Đọc lại giới hạn đang áp dụng.
rabbitmqctl list_vhost_limits -p limits_lab
```

Ví dụ: một queue `orders.inbox` và một queue `orders.dlq` đã sử dụng đủ ngân sách 2 queue. Khi một ứng dụng cố khai báo `orders.retry` mới, broker có thể từ chối khai báo. **Không nên xóa DLQ đang giữ message lỗi** để tạo chỗ cho queue mới: hãy đánh giá quota/kiến trúc và thay đổi có kiểm soát.

### 7.1. Gỡ hoặc thay đổi giới hạn vhost

```bash
# -1 biểu thị không giới hạn đối với từng thuộc tính.
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": -1, "max-queues": -1}'

rabbitmqctl list_vhost_limits -p limits_lab
```

Với RabbitMQ Management HTTP API, có thể dùng `DELETE /api/vhost-limits/{vhost}/{name}` để **xóa định nghĩa giới hạn**, rõ ràng hơn là gán giá trị không giới hạn. Khi thay đổi quota thật, ghi lại giá trị trước/sau, người phê duyệt và đường khôi phục.

### 7.2. Điều gì xảy ra khi vhost có nhiều loại queue?

Trong RabbitMQ hiện đại, classic queue, quorum queue và stream đều xuất hiện dưới dạng tài nguyên queue trong vhost, có những yêu cầu broker/replication khác nhau. `max-queues` là **giới hạn số lượng queue của vhost**, không phải giới hạn memory/disk/retention của một queue. Một quorum queue có nhiều replica vẫn là **một logical queue** trong namespace, dù dùng tài nguyên trên nhiều node.

Đừng coi queue tự đặt tên hoặc temporary queue là miễn quota. Những ứng dụng RPC tạo một exclusive callback queue cho **mỗi request** có thể gặp hạn mức queue rất nhanh; cần đo số queue thực tế và dọn lifecycle phù hợp hoặc cân nhắc Direct Reply-To khi phù hợp yêu cầu tin cậy.

## 8. Giới hạn theo connection, node và cluster — không nhầm với user/vhost

Ngoài quota gắn vào danh tính/vhost, RabbitMQ có cấu hình bảo vệ ở phạm vi rộng hơn trong `rabbitmq.conf`. Theo tài liệu RabbitMQ hiện hành, các tên mới rõ nghĩa hơn:

```ini
# rabbitmq.conf trên broker lab (một số thay đổi cần restart node).

# Không quá 32 AMQP 0-9-1 channel trên một connection.
max_channels_per_connection = 32

# Không quá 1000 client connection đến node.
max_connections = 1000

# Không quá 8000 channel trên node.
channel_max_per_node = 8000

# Không quá 10000 queue trong toàn cluster.
cluster_queue_limit = 10000
```

Đây là **giá trị minh họa**, không phải khuyến nghị áp dụng đồng loạt. Chọn ngưỡng theo số replica, số consumer, queue topology, memory, file descriptors, CPU, disk và benchmark thực tế.

| Key | Phạm vi | Điều cần nhớ |
| --- | --- | --- |
| `max_channels_per_connection` | Một connection AMQP 0-9-1 | Client/server thương lượng channel max khi kết nối; alias cũ `channel_max` |
| `max_connections` | RabbitMQ node | Alias cũ `connection_max`; tính tổng client connections node đó nhận |
| `channel_max_per_node` | RabbitMQ node | Cộng các channel của nhiều connection |
| `cluster_queue_limit` | RabbitMQ cluster | Giới hạn tổng số queue, cần cấu hình nhất quán trên các node |
| `vhost_max` | RabbitMQ cluster | Giới hạn số lượng vhost, không phải queue/vhost |
| `max-length` trong policy | **Một queue** | Giới hạn message count; không đếm số queue trong vhost |
| `max-length-bytes` trong policy | **Một queue** | Giới hạn dung lượng message của queue; không giới hạn số queue |

Các giới hạn theo cluster tuy cấu hình trong `rabbitmq.conf` của từng node nhưng phải đồng nhất theo hướng dẫn vận hành. Thay đổi một số giới hạn broker đòi quy trình cập nhật cấu hình/restart và theo dõi cluster; lệnh `set_user_limits`/`set_vhost_limits` là công cụ khác, không nên coi là sửa `rabbitmq.conf`.

### 8.1. Channel max được thương lượng như thế nào?

Nếu broker đặt `max_channels_per_connection=32` và Java Client yêu cầu tối đa 16 channel thì connection sẽ sử dụng trần phù hợp với **mức thấp hơn**. Phía Java Client:

```java
import com.rabbitmq.client.ConnectionFactory;

ConnectionFactory factory = new ConnectionFactory();
factory.setHost("localhost");
factory.setPort(5672);
factory.setRequestedChannelMax(16); // Theo yêu cầu của Java Client.
```

Client không thể yêu cầu 500 channel để vượt qua trần 32 mà broker đặt. Trần thương lượng per-connection và quota `max-channels` per-user là **hai lớp độc lập**. Nếu vượt trần connection đã thương lượng, lỗi có thể dẫn đến **đóng connection**; nếu vượt quota user, broker có thể từ chối/đóng channel theo hành vi của phiên bản/protocol.

**Không đặt `max_channels_per_connection=0` chỉ để \"thoải mái\"**: trong AMQP nó biểu thị không giới hạn; channel leak có thể tăng đến mức broker kiệt tài nguyên.

### 8.2. Quota số queue khác policy của từng queue

Ví dụ:

```bash
# Giới hạn tổng queue được tạo trong vhost:
rabbitmqctl set_vhost_limits -p limits_lab '{"max-queues": 100}'

# Một policy riêng có thể giới hạn số message giữ trong MỖI queue:
rabbitmqctl set_policy -p limits_lab bounded \
  '^task\.' '{"max-length": 10000, "overflow": "reject-publish"}' \
  --apply-to queues
```

Hai cấu hình có mục đích khác nhau:

- `max-queues=100` không cấm một queue nhận nhiều message.
- `max-length=10000` không giới hạn vhost chỉ có 10.000 queue.
- Queue TTL, message TTL, dead-lettering, quorum delivery limit cũng là những cấu hình **theo queue/message**, không phải quota số queue của user/vhost.

Không dùng `overflow=drop-head` bừa bãi với sự kiện nghiệp vụ quan trọng. Thay đổi policy cần hiểu loại queue và tác động của việc vượt giới hạn.

## 9. Cấu hình bằng RabbitMQ Management HTTP API

Khi quản lý RabbitMQ bằng automation, có thể dùng Management HTTP API. API cần `rabbitmq_management` và quyền phù hợp. Các ví dụ dùng biến môi trường cho admin credentials:

```bash
# Thay bằng URL HTTPS của Management API thực tế và tài khoản admin.
# Không đưa password vào Git, lịch sử shell hoặc log CI.
export RABBITMQ_API='https://rabbitmq.example.internal:15671'
# RABBITMQ_ADMIN_USER và RABBITMQ_ADMIN_PASS được cung cấp từ secret store.

# Đặt user connection limit.
curl --fail-with-body -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -H 'content-type: application/json' \
  -X PUT "$RABBITMQ_API/api/user-limits/quota_lab_user/max-connections" \
  -d '{"value":3}'

# Đặt user channel limit.
curl --fail-with-body -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -H 'content-type: application/json' \
  -X PUT "$RABBITMQ_API/api/user-limits/quota_lab_user/max-channels" \
  -d '{"value":8}'

# Đặt vhost queue limit.
curl --fail-with-body -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -H 'content-type: application/json' \
  -X PUT "$RABBITMQ_API/api/vhost-limits/limits_lab/max-queues" \
  -d '{"value":2}'
```

### Đọc và gỡ cấu hình qua HTTP API

```bash
# Đọc tất cả limit của user/vhost:
curl --fail -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  "$RABBITMQ_API/api/user-limits/quota_lab_user"

curl --fail -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  "$RABBITMQ_API/api/vhost-limits/limits_lab"

# Gỡ hai limit đã thử:
curl --fail -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -X DELETE "$RABBITMQ_API/api/user-limits/quota_lab_user/max-channels"

curl --fail -u "$RABBITMQ_ADMIN_USER:$RABBITMQ_ADMIN_PASS" \
  -X DELETE "$RABBITMQ_API/api/vhost-limits/limits_lab/max-queues"
```

Nếu vhost là tên đặc biệt như `/`, trong HTTP API phải **URL-encode** thành `%2F`, ví dụ `GET /api/vhost-limits/%2F`. Mặt khác, lệnh `rabbitmqctl -p /` dùng vhost name trực tiếp trong shell.

**Tránh lưu admin password trong shell history:** Ví dụ `curl -u` với chuỗi user/password mở rộng có thể lộ thông tin qua danh sách tiến trình trên một số môi trường. Trên production, dùng secret file/config được cấp quyền chặt, short-lived credentials hoặc cơ chế xác thực an toàn phù hợp, hạn chế `-v`/debug output. Chỉ gọi API qua TLS tin cậy.

### 9.1. Linux/Bash và Windows quoting

Khi chạy `rabbitmqctl` trực tiếp, JSON cần đi qua shell mà không bị hỏng dấu nháy. Ví dụ trên **Bash**:

```bash
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 3, "max-channels": 8}'
```

Với `rabbitmqctl.bat` được gọi từ **Windows PowerShell**, tài liệu RabbitMQ minh họa cách escape JSON theo cú pháp Windows:

```powershell
rabbitmqctl.bat set_user_limits quota_lab_user "{""max-connections"": 3, ""max-channels"": 8}"
rabbitmqctl.bat set_vhost_limits -p limits_lab "{""max-connections"": 2, ""max-queues"": 2}"
```

Việc truyền JSON từ PowerShell qua chương trình `.bat` có thể khác khi đi qua `cmd.exe` hoặc các phiên bản PowerShell; nếu lỗi parse JSON, dùng công cụ `rabbitmqadmin` hay HTTP API để tách khỏi quoting của shell. **Luôn đọc lại limit sau mỗi thao tác.**

## 10. Kiểm tra quota bằng lệnh quan sát broker

Trước khi viết test Java, lấy ảnh chụp trạng thái hiện có trên broker lab:

```bash
# Cấu hình giới hạn:
rabbitmqctl list_user_limits quota_lab_user
rabbitmqctl list_vhost_limits -p limits_lab

# Các connection đang mở và số channel trên mỗi connection:
rabbitmqctl list_connections name user vhost channels channel_max

# Channel đang mở: chủ sở hữu, vhost và connection:
rabbitmqctl list_channels name user vhost connection

# Các queue của vhost test:
rabbitmqctl list_queues -p limits_lab name durable

# Quyền cho vhost test:
rabbitmqctl list_permissions -p limits_lab
```

Quan sát trên **RabbitMQ Management UI**:

- **Connections**: xem user, vhost, client name, state và channel count; tìm connection churn/leak.
- **Channels**: xem số channel, user và consumer/publisher liên quan; phát hiện channel mở liên tục.
- **Queues and Streams**: xem số queue, queue type và những queue bị quên dọn.
- **Overview/metrics**: tổng connections/channels/queues, áp lực tài nguyên, file descriptors và resource alarms.

**Không dựa vào phép đếm một node khi quota tổng cần đánh giá trên cluster.** Có thể ứng dụng mở connection vào nhiều node. Kết hợp management metrics và CLI theo phạm vi đúng; kiểm tra version broker và sự khác nhau giữa global/per-node columns.

### 10.1. Vì sao không có một chỉ số duy nhất báo \"quota sắp đầy\"?

Ví dụ user còn 2/3 connection, nhưng vhost đã 2/2 connection; user vẫn bị từ chối mở connection vào vhost đó. Ngược lại, số connection trên vhost còn rất ít nhưng node đã chạm `max_connections`. Do đó, dashboard cần so **current usage với limit ở từng phạm vi**.

Một số giới hạn chỉ chi phối hành động mở mới; giảm quota trên hệ thống đang hoạt động không nên bị coi là lệnh tự động thu hồi connection/queue đã tồn tại. Khi cần giảm tải hiện có, thực hiện quy trình riêng và xác nhận tác động trước khi đóng client hoặc xóa tài nguyên.

## 11. Sizing quota theo cấu hình ứng dụng

Giả sử một Spring Boot service chạy **4 replica** và mỗi replica:

- Có một connection chính phục vụ listener và publisher.
- Có thể mở thêm một publisher connection riêng nếu bật tính năng tách producer khỏi consumer.
- Có 6 consumer đồng thời ở peak.
- Có thêm các channel publish, publisher confirm, RPC hoặc topology operations.

Ước lượng ban đầu:

```text
connection_budget ≈ replicas × connections_per_replica + headroom

channel_budget ≈ replicas ×
  (consumer_channels + peak_publisher_channels + other_channels)
  + headroom

queue_budget(vhost) =
  business_queues + DLQs + retry_queues + temporary_queues + headroom
```

Các công thức chỉ là **cách lập ngân sách**, không phải cam kết đúng số connection/channel do framework mở. Ví dụ minh họa:

| Thành phần | Ước lượng |
| --- | ---: |
| Replica | 4 |
| Connection/replica | 2 |
| Tổng connection cơ bản | 8 |
| Consumer channels/replica | 6 |
| Publisher/other channels/replica | 5 |
| Tổng channel cơ bản | 44 |
| Headroom channel ví dụ | 30% |
| Ngân sách channel sơ bộ | Khoảng 58 |

Nếu có nhiều service **dùng chung user**, `max-channels` của user phải tính cả các service khác. Nếu nhiều user **dùng chung vhost**, `max-connections`/`max-queues` của vhost phải tính cả chúng. Đặt quota vừa đủ cho peak hợp lý, lưu headroom cho rolling deployment, scale-out, reconnect storms và thao tác bảo trì.

### 11.1. Spring AMQP `CachingConnectionFactory` ảnh hưởng quota thế nào?

Khi dùng Spring Boot starter AMQP, `CachingConnectionFactory` tái sử dụng connection và channel:

```yaml
spring:
  rabbitmq:
    host: rabbitmq.internal
    port: 5672
    virtual-host: limits_lab
    # username/password đưa qua secret/env, không hard-code trong Git.
    cache:
      connection:
        mode: channel
      channel:
        size: 16
        checkout-timeout: 3s
    listener:
      simple:
        concurrency: 3
        max-concurrency: 6
        prefetch: 20
```

Hai điểm quan trọng:

1. Với `channelCheckoutTimeout=0` (mặc định phổ biến), `channelCacheSize` **chỉ giới hạn số channel rảnh được cache**, không phải giới hạn cứng số channel đang hoạt động. Nếu tải tăng, Spring có thể mở nhiều channel hơn cache size trước khi broker chặn.
2. Khi `channelCheckoutTimeout > 0`, `channelCacheSize` trở thành giới hạn số channel được cấp **trên một connection**; khi hết channel, thread có thể chờ rồi gặp `AmqpTimeoutException`. Đây là giới hạn ở phía application, **không thay quota broker**.

Tùy cấu hình, `RabbitTemplate` có thể dùng publisher connection riêng và `@RabbitListener` giữ channel trong thời gian dài. Nếu user `max-channels=8` nhưng có 6 listener consumer và nhiều publisher đồng thời, rất dễ chạm quota; cần đo trực tiếp channel count. Quota broker thấp không sửa channel leak, và cache size cao không có quyền vượt quota broker.

### 11.2. Quy hoạch số queue theo topology

Đừng chỉ đếm queue nghiệp vụ chính:

- Mỗi consumer group nhận bản sự kiện độc lập thường cần queue riêng.
- Retry queue, delayed queue và DLQ cũng chiếm ngân sách queue của vhost.
- RPC callback queue tạo động có thể làm tăng queue count nhanh.
- Quorum queue có replicated data và yêu cầu CPU/disk lớn hơn một queue classic đơn giản; **đếm số queue thôi chưa đủ để tính tài nguyên node**.
- Đừng tạo queue mới cho mỗi customer/request nếu có thể dùng routing key/headers và queue ổn định.

Nếu ứng dụng cần 50 queue nghiệp vụ, 50 DLQ, 50 retry queue và 10 queue phụ trợ, vhost `max-queues=100` sẽ không đủ dù số queue nghiệp vụ chính chỉ là 50.

## 12. Khi vượt quota, client và broker phản ứng thế nào?

Không phải mọi quota phát sinh cùng một kiểu exception. Một số lỗi xảy ra trong quá trình **thiết lập connection**, một số lỗi khi **mở channel**, một số lỗi khi **declare queue**. Một thao tác có thể gây lỗi AMQP bất đồng bộ và channel/connection chỉ báo đóng sau đó.

| Hành động vượt ngưỡng | Mức giới hạn | Biểu hiện thường gặp | Điều cần làm |
| --- | --- | --- | --- |
| Mở connection thứ 4 của user giới hạn 3 | User `max-connections` | Connection setup thất bại hoặc bị broker từ chối | Kiểm tra user, vhost, quota, số connection thật |
| Mở connection thứ 3 vào vhost giới hạn 2 | Vhost `max-connections` | Connection bị từ chối dù user vẫn còn quota | Đếm connection của **tất cả user** trong vhost |
| Mở thêm channel khi user đã đủ `max-channels` | User `max-channels` | Broker từ chối channel mới/đóng connection hoặc channel theo semantics/version | Kiểm tra channel count qua tất cả connection user |
| Mở channel vượt trần negotiated `channel_max` | Per-connection | Protocol-level exception, có thể đóng connection | Giảm channel pool/concurrency hoặc điều chỉnh trần có kiểm soát |
| Khai báo queue thứ 3 khi vhost `max-queues=2` | Vhost `max-queues` | Queue declaration bị từ chối, có thể gây đóng channel | Không retry vô hạn; điều tra queue đang có và quota |
| Node chạm số connection/channel toàn node | Node limit | Client thất bại dù quota user/vhost còn | Xem tình trạng toàn node/cluster, tránh tăng quota chỉ của user |

**Không cố định một mã lỗi AMQP/Java exception duy nhất cho mọi giới hạn và mọi bản RabbitMQ.** Ví dụ Java Client có thể nhận `IOException`, `ShutdownSignalException` hoặc callback shutdown sau khi broker gửi lỗi; Spring AMQP có thể bọc lỗi trong `AmqpIOException`/`AmqpConnectException`. Dựa vào **broker log**, shutdown reason và loại thao tác vừa thực hiện để xác định chính xác.

### 12.1. Connection quota và reconnect storm

Khi nhiều replica mất connection cùng lúc, ứng dụng thường cố reconnect. Nếu quota user/vhost thấp hơn số connection mà các replica cần sau khi recover, một số replica có thể thất bại liên tục. Dùng **retry có giới hạn/backoff + jitter**, giữ connection lâu dài, giảm connection churn; đừng chỉ giảm thời gian reconnect xuống vài mili-giây.

Quotas giúp chặn bùng nổ tài nguyên, nhưng đặt thấp quá có thể tạo lỗi tự gây ra khi rolling deployment hoặc failover. Cần quan sát số replica cũ và mới cùng tồn tại trong giai đoạn rollout.

### 12.2. Channel quota và channel lifecycle

Nếu ứng dụng mở channel mỗi khi publish rồi quên đóng, chỉ tăng `max-channels` sẽ **trì hoãn** lỗi chứ không khắc phục leak. Nên:

- Tái sử dụng một connection lâu dài thay vì tạo connection trên mỗi message.
- Dùng channel có vòng đời rõ ràng, mỗi thread hoặc công việc đồng thời không chia sẻ native `Channel` bừa bãi.
- Với Spring AMQP, để `RabbitTemplate` và listener container quản lý channel; không tự đóng channel do container sở hữu.
- Theo dõi **channel open/close rate**, số channel rảnh/bận và shutdown logs.

### 12.3. Queue quota và topology declaration

`RabbitAdmin` của Spring Boot có thể tự declare exchange, queue và binding lúc kết nối. Nếu vhost quota đã đủ, quá trình declare có thể thất bại khiến application không hoạt động như kỳ vọng dù connection đã được thiết lập.

Kiểm tra tên queue, queue type, số queue hiện có, quyền configure và trạng thái vhost. Đừng tạo vòng lặp bootstrap liên tục, đừng xóa queue production chứa dữ liệu để vượt qua quota. Nếu cần tăng `max-queues`, phải kiểm tra memory/disk/cluster capacity và lý do xuất hiện số queue bất thường.

## 13. Java Client: kiểm chứng quota với hai connection

Đoạn code sau chỉ dùng RabbitMQ Java Client, không yêu cầu Spring. Nó chứng minh rằng cùng một user có thể mở nhiều channel trên các connection khác nhau, và lỗi có thể xảy ra khi yêu cầu vượt giới hạn.

**Điều kiện:** Tạo sẵn vhost/user lab; user có `max-connections=3`, `max-channels=8`; vhost có `max-connections=2` và broker cho phép ít nhất 4 channel/connection. Các test queue ở phần sau là kịch bản độc lập.

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.util.ArrayList;
import java.util.List;

public final class QuotaChannelProbe {

    public static void main(String[] args) throws Exception {
        // Ví dụ URI: amqp://quota_lab_user:<password>@localhost:5672/limits_lab
        // Đặt LAB_AMQP_URI trong môi trường test/secret store;
        // không đưa credential thực vào source.
        String uri = System.getenv("LAB_AMQP_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("LAB_AMQP_URI is required");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection1 = factory.newConnection("quota-probe-1");
             Connection connection2 = factory.newConnection("quota-probe-2")) {

            List<Channel> opened = new ArrayList<>();
            connection1.addShutdownListener(
                    reason -> System.err.println("conn1 shutdown: " + reason));
            connection2.addShutdownListener(
                    reason -> System.err.println("conn2 shutdown: " + reason));

            // 4 channel trên connection thứ nhất.
            for (int i = 0; i < 4; i++) {
                Channel ch = connection1.createChannel();
                if (ch == null) {
                    throw new IllegalStateException("No channel ID available");
                }
                opened.add(ch);
            }

            // 4 channel trên connection thứ hai -> tổng 8 channel user.
            for (int i = 0; i < 4; i++) {
                Channel ch = connection2.createChannel();
                if (ch == null) {
                    throw new IllegalStateException("No channel ID available");
                }
                opened.add(ch);
            }

            System.out.println("Requested 8 channels across 2 connections");

            // Vượt quota user; kết quả lỗi có thể bất đồng bộ.
            try {
                Channel extra = connection2.createChannel();
                if (extra == null) {
                    System.out.println("Ninth channel unavailable");
                } else {
                    extra.addShutdownListener(reason ->
                            System.err.println("extra shutdown: " + reason));
                    System.out.println("Ninth open attempted; inspect broker logs");
                }
            } catch (Exception expectedInQuotaLab) {
                System.out.println("Over-limit attempt: " +
                        expectedInQuotaLab.getClass().getSimpleName());
            }

            // Giữ tài nguyên đang mở khi quan sát trong debugger/log.
            // Không dựa vào việc catch exception là assertion duy nhất.
        }
    }
}
```

**Lưu ý:** `createChannel()` có thể trở về trong khi broker chưa gửi lỗi bất đồng bộ; đừng test bằng một `assertThrows(...)` duy nhất. Hãy kiểm tra channel có được broker chấp nhận, callback shutdown, logs, `rabbitmqctl list_channels` và số connection trước/sau. Nếu lỗi broker khiến connection bị đóng, `try-with-resources` vẫn giúp release tài nguyên.

Không dùng cùng `Channel` từ nhiều worker thread để cố tạo race; mục tiêu lab là đếm quota, không kiểm thử thread safety.

### 13.1. Kiểm thử vhost connection quota riêng

Khi đã mở **hai connection** `connection1` và `connection2` vào `limits_lab`, mở connection thứ ba vào cùng vhost bằng cùng user hoặc một user khác được phép:

```java
// Thêm vào khi hai connection trước vẫn đang mở.
try (Connection third = factory.newConnection("quota-probe-3")) {
    System.out.println("Third connection open attempt; inspect status");
} catch (Exception expectedInQuotaLab) {
    System.out.println("Third connection rejected: " +
            expectedInQuotaLab.getClass().getSimpleName());
}
```

Do vhost đã đủ `max-connections=2`, lần kết nối thứ ba **không được phép hoạt động như một connection bình thường** theo quota đã cấu hình. Nếu test không thấy lỗi, kiểm tra vhost trong URI, trạng thái hiện tại của hai connection, connection có bị broker đóng trước đó không, và liệu quota đã được áp dụng đúng chưa.

Trong các bài lab, nên dùng một trường hợp **mỗi lần chỉ đổi một giới hạn**, để tránh kết luận sai rằng user quota chặn khi thực ra vhost quota đã đạt.

## 14. Thực hành: kiểm chứng từng quota một cách có kiểm soát

### Chuẩn bị

1. Dùng broker test có `rabbitmq_management` hoặc chạy RabbitMQ container riêng; không thao tác cluster production.
2. Tạo `limits_lab` và user `quota_lab_user`, cấp quyền đúng vhost.
3. Đọc tất cả limit đang có bằng `list_user_limits`/`list_vhost_limits`.
4. Bảo đảm vhost test **chưa chứa queue dữ liệu quan trọng**. Không đặt limit thấp trong vhost chia sẻ.
5. Giữ một phiên CLI admin sẵn sàng gỡ quota, để không bị khóa đường ứng dụng test.

### Lab A — giới hạn connection của user

```bash
# Trên broker test:
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 2, "max-channels": 16}'
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 10, "max-queues": 20}'
```

Mở connection 1, 2, 3 bằng user lab tới `limits_lab`. **Kỳ vọng:** Hai connection đầu được chấp nhận nếu không có limit khác cản trở; connection thứ ba bị từ chối. Đóng connection thứ nhất rồi thử lại: một slot có thể được dùng lại. Nếu vẫn lỗi, xem broker log, thời gian giải phóng connection và limit khác.

### Lab B — giới hạn connection của vhost

```bash
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 10, "max-channels": 32}'
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 2, "max-queues": 20}'
```

Mở hai connection vào `limits_lab`. Dùng user **khác** có quyền trên cùng vhost thử connection thứ ba: **vẫn bị chặn**, chứng minh quota **cộng tất cả user của vhost**. Nếu không có user thứ hai, có thể dùng cùng user để kiểm tra ngưỡng, nhưng sẽ kém rõ việc quota là per-vhost.

### Lab C — giới hạn channel của user

```bash
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 3, "max-channels": 8}'
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 2, "max-queues": 20}'
```

Chạy `QuotaChannelProbe`: hai connection, bốn channel mỗi connection; thử mở channel thứ chín. Quan sát từ Management UI hoặc `rabbitmqctl list_channels name user vhost connection`. Để kiểm tra riêng trần per-connection, đặt thêm `max_channels_per_connection` nhỏ trong broker lab **sau khi cân nhắc restart**, rồi kiểm tra lỗi khác về negotiated channel max.

### Lab D — giới hạn số queue của vhost

```bash
# Đóng các connection/channel của lab A-C trước khi kiểm thử queue.
rabbitmqctl set_user_limits quota_lab_user \
  '{"max-connections": 5, "max-channels": 32}'
rabbitmqctl set_vhost_limits -p limits_lab \
  '{"max-connections": 5, "max-queues": 2}'

# Đảm bảo vhost hiện có ít hơn 2 queue.
rabbitmqctl list_queues -p limits_lab name durable
```

Với một Java `Channel` trên **connection lab**, thử lần lượt:

```java
channel.queueDeclare("lab.quota.q1", false, false, false, null);
channel.queueDeclare("lab.quota.q2", false, false, false, null);

// Kỳ vọng từ chối khi đã có đủ hai queue:
channel.queueDeclare("lab.quota.q3", false, false, false, null);
```

Nếu queue thứ ba bị từ chối và broker đóng channel, **không tiếp tục dùng channel đã đóng** để xóa queue. Tạo channel mới sau khi xác nhận connection còn hợp lệ, hoặc sử dụng Management UI/CLI có quyền để dọn **chính hai queue lab**. Đừng xóa queue thật của ứng dụng khác.

**Kỳ vọng:** `max-queues=2` chặn việc **tạo queue mới**, không chặn publish tới `lab.quota.q1` đã tồn tại. Lệnh declare cùng tên queue đã tồn tại, với thuộc tính trùng khớp, là trường hợp **không tạo queue mới**; nhưng nếu thuộc tính khác, sẽ có lỗi `PRECONDITION_FAILED` độc lập với quota.

### Lab E — gỡ quota, phục hồi

```bash
# User lab:
rabbitmqctl clear_user_limits quota_lab_user all

# Bỏ các giới hạn vhost lab:
rabbitmqctl clear_vhost_limits -p limits_lab

# Kiểm tra đã gỡ giới hạn:
rabbitmqctl list_user_limits quota_lab_user
rabbitmqctl list_vhost_limits -p limits_lab
```

Lệnh `clear_vhost_limits -p limits_lab` theo tài liệu CLI RabbitMQ hiện hành gỡ cấu hình giới hạn của vhost đó. Việc dọn user/vhost lab là thao tác khác và có thể làm mất tài nguyên thử nghiệm; **chỉ xóa khi chắc chắn không chứa dữ liệu cần giữ**.

### Tiêu chí hoàn thành

- Có ảnh/chứng cứ thực tế về user quota connection và channel.
- Có bằng chứng vhost quota connection áp dụng cho **mọi user**.
- Có bằng chứng vhost `max-queues` chặn queue mới, không đồng nghĩa chặn message mới vào queue cũ.
- Đã đọc lại quota và ghi nhận hướng khôi phục; lab không để lại resource leak.
- Giải thích được lỗi nào đến từ quyền, lỗi nào đến từ quota, và lỗi nào đến từ negotiated channel max.

## 15. Troubleshooting: phân biệt quota, permissions và sự cố khác

Khi ứng dụng báo lỗi kết nối hoặc channel, không nên ngay lập tức nới tất cả quota. Các trường hợp dưới đây có nguyên nhân khác nhau:

| Triệu chứng | Có thể do | Nên kiểm tra |
| --- | --- | --- |
| `ACCESS_REFUSED` khi mở vhost/queue | User không đủ quyền, vhost sai, credentials sai | `list_permissions -p ...`, auth logs, vhost trong URI |
| Mở connection mới thất bại nhưng connection cũ vẫn chạy | User/vhost/node connection limit hoặc network | `list_user_limits`, `list_vhost_limits`, `list_connections`, broker logs |
| User A không mở được connection vào vhost X, vhost Y vẫn vào được | Vhost X đã chạm connection quota | Tổng connection **tất cả user** vào X |
| Mở channel mới thất bại trên một connection | Negotiated channel max hoặc quota user/node | `list_connections ... channels channel_max` và `list_channels` |
| Kết nối bị đóng sau lỗi channel max | Trần channel per-connection bị vượt | Negotiated `channel_max`, cách mở channel, broker logs |
| `queueDeclare` thứ N bị từ chối | Vhost `max-queues` hoặc quyền configure | `list_vhost_limits`, danh sách queue, shutdown reason |
| `queueDeclare` bị `406 PRECONDITION_FAILED` | Queue đã tồn tại nhưng arguments/durable/type không tương thích | Thuộc tính queue thực tế; không đổ lỗi cho quota |
| Có nhiều queue `amq.gen-...` | Ứng dụng tạo queue tạm; RPC callback hoặc subscriber lifecycle | Ai sở hữu connection, exclusive/auto-delete, cần Direct Reply-To không |
| Channel count tăng khi Spring listener scale | Consumer concurrency/publisher parallelism tăng | `@RabbitListener` config, `CachingConnectionFactory` metrics |
| Quorum queue tốn tài nguyên dù queue count thấp | Replication, disk I/O, backlog, leader/follower | Metrics theo queue/node, chứ không chỉ `max-queues` |
| Consumer chậm và `messages_ready` tăng | Handler, prefetch, downstream chậm hoặc resource alarms | Rate, unacked, disk/memory alarms, retry; không tự động tăng quota |

### Các bước chẩn đoán theo thứ tự

1. **Xác minh nguồn lỗi:** connection handshake, channel open, queue declaration, publish hay consume?
2. **Xác nhận danh tính:** user, vhost, RabbitMQ node, protocol và thời điểm lỗi.
3. **Đọc quota thực tế:** `list_user_limits`, `list_vhost_limits`; khi cần, cấu hình node `rabbitmq.conf`.
4. **Đếm tài nguyên:** connections theo user/vhost, channels theo user/connection, queues theo vhost.
5. **Đọc logs:** xác định authorization failure, resource limit, protocol exception, resource alarm hoặc network failure.
6. **Sửa đúng nguyên nhân:** đóng leak, giảm cấu hình tạo động, điều chỉnh application pooling hoặc tăng quota có kiểm soát.
7. **Kiểm tra lại:** kết nối mới hoạt động, queue có đủ chỗ cho DLQ/retry, channel churn giảm, các service còn lại không bị ảnh hưởng.

**Lưu ý:** Một lỗi permission hay topology không thể chữa bằng tăng quota. Tương tự, tăng quota không tạo thêm file descriptors, disk hay CPU cho node đã quá tải.

## 16. Checklist vận hành và bảo mật

### Trước khi đặt quota

- Đã xác định những service/user/vhost dùng chung RabbitMQ cluster.
- Đã thống kê **peak concurrent connections**, **channels**, **queue count** và độ dài queue, có headroom cho deployment/failover.
- Đã tách test, staging và production thành vhost phù hợp; không mặc định vhost là ranh giới cô lập vật lý tuyệt đối.
- Đã đánh giá nhu cầu DLQ, retry queue, callback queue và queue động do framework tạo.
- Đã ghi rõ ai quản trị quota, ai có quyền configure topology, và giới hạn có thể tác động service nào.

### Khi triển khai

- Áp dụng quota trong giai đoạn ít tải, có đường rollback.
- Đối chiếu lệnh với version RabbitMQ đang triển khai và xác minh JSON/shell quoting.
- Đọc lại limit sau mỗi thay đổi, ghi dấu thời gian và bản cấu hình trước đó.
- Không lưu mật khẩu admin trong source, shell history, CI log hoặc message.
- Không thay đổi `max-queues` quá thấp khi broker đang có nhiều queue cần bootstrap/redeclare.
- Cảnh báo sớm trước khi sử dụng đạt ngưỡng; theo dõi connection/channel churn, resource alarms và queue growth.

### Khi sự cố xảy ra

- Đừng xóa queue chứa message để giảm quota nếu chưa có kế hoạch backup/migration.
- Đừng tăng `max-connections` không giới hạn khi thực sự có connection leak.
- Đừng bật retry reconnect/queue declaration không backoff khiến broker thêm quá tải.
- Đừng kết luận broker đã mất message chỉ vì listener không kết nối được; cần kiểm tra queue, delivery, acknowledgements và DLQ.
- Không đồng nhất quota số lượng queue với policy TTL hoặc max-length; hai lớp hạn chế bảo vệ các mục tiêu khác nhau.

### 16.1. Provisioning vhost theo nhóm bằng cấu hình mặc định

Khi vận hành nhiều vhost được tạo động, RabbitMQ hỗ trợ mẫu giới hạn mặc định theo tên vhost trong `rabbitmq.conf`:

```ini
# Minh họa, chỉ dùng khi đã đọc tài liệu đúng phiên bản broker.
default_limits.vhosts.1.pattern = ^tenant_
default_limits.vhosts.1.max_connections = 20
default_limits.vhosts.1.max_queues = 200

# Mẫu fallback cho những vhost còn lại:
default_limits.vhosts.2.pattern = .*
default_limits.vhosts.2.max_connections = 50
default_limits.vhosts.2.max_queues = 500
```

Đây là cơ chế **mặc định khi pre-provision theo pattern**, không thay việc kiểm tra limit cụ thể của vhost đã tồn tại. Nếu có nhiều pattern overlap, cần xem quy tắc precedence theo version RabbitMQ; tránh dựa vào giả định \"dòng trên luôn thắng\" khi chưa xác minh. Trong quản trị production, lưu mẫu cấu hình dưới kiểm soát phiên bản và có thay đổi được phê duyệt.

### 16.2. Hạn mức là guardrail, không phải bằng chứng an toàn tuyệt đối

Một vhost chỉ có 20 queue vẫn có thể chiếm nhiều disk nếu queue chứa rất nhiều message. Một user chỉ có vài connection vẫn có thể publish lượng dữ liệu lớn. Vì vậy cần kết hợp:

| Nhóm kiểm soát | Mục tiêu |
| --- | --- |
| User/vhost quotas | Chặn tạo quá nhiều connection/channel/queue |
| Permissions/TLS | Hạn chế ai được kết nối và thao tác tài nguyên nào |
| Queue policies/TTL/DLX | Điều khiển retention, backlog và đường lỗi |
| Resource alarms/flow control | Bảo vệ node khi RAM/disk bị áp lực |
| Metrics và alerting | Phát hiện lỗi cấu hình, leaks, capacity và tăng trưởng bất thường |
| Cluster isolation thực sự | Phục vụ tenant không tin cậy nhau khi yêu cầu cách ly mạnh |

## 17. Câu hỏi tự kiểm tra

1. Một user kết nối tới hai vhost: `max-connections` của user có được áp dụng riêng cho mỗi vhost không?
2. Vhost `max-connections=10` có nghĩa mỗi user được mở tối đa 10 connection trong vhost đó không?
3. `max-channels` của user khác `max_channels_per_connection` ở phạm vi nào?
4. Vì sao user còn quota channel nhưng một connection vẫn có thể bị từ chối mở channel mới?
5. Muốn giới hạn **số queue tạo ra trong vhost**, dùng key nào?
6. Có lệnh quota queue **theo user** tương đương `set_user_limits ... max-queues` trong nhóm giới hạn được trình bày không?
7. Một queue có DLQ và hai retry queue riêng sẽ tiêu tốn bao nhiêu vị trí trong `max-queues`?
8. Vì sao đặt `max-queues=2` không có nghĩa một queue chỉ nhận tối đa hai message?
9. `max-length=10000` của queue policy khác `max-queues=10000` của vhost như thế nào?
10. Lệnh nào dùng để đọc giới hạn user? Lệnh nào đọc giới hạn của vhost?
11. Khi cần **gỡ** giới hạn của user, vì sao `clear_user_limits` rõ nghĩa hơn việc tự chọn `0`?
12. `max-connections=0` ở vhost có tác dụng gì với việc mở connection mới?
13. Spring `channelCacheSize=16` có luôn là hard limit 16 channel không?
14. Vì sao một RPC service tạo callback queue cho mỗi request có thể đụng `max-queues`?
15. Một application báo `406 PRECONDITION_FAILED` khi declare queue: có chắc đang chạm queue quota không?
16. Vì sao cần đo connection/channel trên cả cluster, thay vì chỉ đọc một connection đang có?
17. Nếu broker node bị memory alarm, tăng user max-channels có khắc phục vấn đề không?
18. Hãy đề xuất quota sơ bộ cho một service 4 replica, mỗi replica có 2 connection và 6 consumer, có headroom khi rolling update.

## Tài liệu tham khảo

- [RabbitMQ — Per-user Resource Limits](https://www.rabbitmq.com/docs/user-limits): `max-connections`, `max-channels`, tổng channel theo user, lệnh set/list/clear và HTTP API.
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts): không gian tên vhost, giới hạn `max-connections`/`max-queues`, soft isolation, cấu hình mặc định theo pattern.
- [RabbitMQ — Limits and Timeouts](https://www.rabbitmq.com/docs/limits): giới hạn per-connection, per-node, per-cluster, queue policy và các cấu hình alias.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): channel max negotiation, tài nguyên channel, channel churn và quan sát.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): connection lifecycle, multiplex AMQP channel, resource usage và best practices.
- [RabbitMQ — rabbitmqctl manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8): cú pháp `set_user_limits`, `list_user_limits`, `set_vhost_limits`, `list_vhost_limits`, `clear_vhost_limits`.
- [RabbitMQ — HTTP API Reference](https://www.rabbitmq.com/docs/http-api-reference): `/api/user-limits`, `/api/vhost-limits` và thao tác GET/PUT/DELETE.
- [RabbitMQ — Queue Length Limit](https://www.rabbitmq.com/docs/maxlength): phân biệt queue length/overflow policy với quota số queue.
- [Spring AMQP — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel cache và checkout timeout.
- [Spring Boot — AMQP](https://docs.spring.io/spring-boot/reference/messaging/amqp.html): cấu hình client, listener và connection factory.

**Ghi nhớ:** Quota `max-connections` theo user và vhost có **phạm vi khác nhau**, `max-channels` của user không phải trần channel **trên từng connection**, và `max-queues` là quota **tổng số queue trong vhost** chứ không phải giới hạn số message. Hãy kiểm soát từng lớp riêng, đọc lại cấu hình sau thay đổi, quan sát usage thực tế và bảo đảm phương án gỡ quota trước khi triển khai production.
