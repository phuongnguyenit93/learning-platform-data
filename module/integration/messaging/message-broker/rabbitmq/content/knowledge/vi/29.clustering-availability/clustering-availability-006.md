# Đặt bản sao theo miền sự cố và tránh mất nhiều bản sao cùng lúc trong RabbitMQ

Một cụm RabbitMQ có **5 node** không đồng nghĩa một quorum queue bất kỳ có thể chịu được sự cố của cả một tủ rack hoặc availability zone (AZ). Nếu ba bản sao của một queue lại nằm trên ba node **cùng chung nguồn điện, switch, storage hoặc AZ**, một sự cố chung có thể khiến cả ba biến mất khỏi mạng cùng lúc. Ngược lại, ba thành viên nằm ở ba AZ độc lập có thể tiếp tục phục vụ khi mất **một** AZ, nếu hai thành viên còn lại đủ điều kiện hình thành quorum.

Vì thế, thiết kế tính sẵn sàng không chỉ hỏi **“có bao nhiêu bản sao?”** mà còn phải hỏi **“chúng nằm ở những miền sự cố độc lập nào, và mất một miền sẽ làm mất bao nhiêu phiếu Raft?”**.

Bài này thuộc chương **Cụm và tính sẵn sàng** của module RabbitMQ. Nội dung tập trung vào quorum queues (Raft), bố trí thành viên giữa node/rack/AZ, cách kiểm tra phân bố thực tế và diễn tập mất một failure domain. Các ví dụ dùng RabbitMQ **AMQP 0-9-1**, `rabbitmq-queues`/`rabbitmqctl`, `rabbitmq.conf` và Java hoặc Spring AMQP. **RabbitMQ 4.4** có tính năng **availability-zone-aware member placement**; các phiên bản trước đó cần quản trị phân bố replica theo cách khác. Không tự áp dụng cấu hình mới lên broker cũ khi chưa xác nhận hỗ trợ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Định nghĩa **failure domain** ở mức process, node, VM/host, rack, nguồn điện, mạng, AZ và region.
- Tính **quorum đa số** cho queue 3/5/7 thành viên; phân biệt mất node đơn lẻ và mất nhiều node có liên quan.
- Kiểm tra queue leader, follower và **danh sách thành viên thực tế**; không suy đoán từ số node của cluster.
- Chỉ ra bố trí **3 replica cùng AZ** hoặc **3 replica qua chỉ 2 AZ** vì sao chưa đủ chống mất AZ trong mọi trường hợp.
- Sử dụng node tags cùng `member-placement-tag` ở RabbitMQ 4.4 để ưu tiên chia bản sao giữa AZ.
- Phân biệt **leader rebalance** với **thay đổi member placement**, và thao tác add/remove/grow/shrink an toàn.
- Thiết kế Kubernetes/cloud scheduling và storage theo fault domain, không chỉ chống trùng node.
- Thực hiện fault injection có kiểm soát, kiểm tra publisher confirms/consumer ack và đo thời gian phục hồi.
- Nhận biết giới hạn quorum queues: quorum không bảo đảm tránh mất message chưa confirm, không thay thế backup hoặc cross-region DR.

## 2. “Miền sự cố” (failure domain) là gì?

**Failure domain** là nhóm tài nguyên có thể cùng lỗi vì **một nguyên nhân chung**. Hai RabbitMQ process khác nhau không phải hai miền độc lập nếu chúng chia sẻ máy chủ, ổ đĩa, switch hoặc nguồn điện.

| Tầng | Ví dụ sự cố chung | Phân bố thích hợp |
| --- | --- | --- |
| Process / container | Crash ứng dụng, OOM, restart Erlang VM | Nhiều node RabbitMQ độc lập |
| VM hoặc physical host | Host kernel panic, mất NIC/ổ đĩa | Không đặt hai RabbitMQ node trên cùng host nếu cần chống mất host |
| Rack / power domain | Mất PDU, ToR switch, cáp mạng | Trải node trên rack và nguồn điện khác nhau |
| Availability Zone | AZ mất điện/mạng/storage service | Trải **quorum queue members** qua các AZ |
| Region | Mất vùng địa lý hoặc control plane quy mô lớn | Kế hoạch cross-region DR/backup/federation/shovel phù hợp, không coi một cluster kéo xa là lựa chọn mặc định |
| Control plane chung | DNS, LB, IAM/PKI, image registry, secrets | Thiết kế đường phục hồi và các phụ thuộc chung |
| Thao tác vận hành | Upgrade tất cả pod cùng lúc, xóa PV nhầm, cluster-wide misconfiguration | Rolling change, PDB, approval và rollback |

Một **miền sự cố rộng** có thể chứa nhiều miền hẹp. Ba VM trên ba host nhưng đều thuộc `az-a` độc lập ở mức host, **không** độc lập ở mức AZ.

### 2.1. Sơ đồ: ba bản sao nhưng cùng một AZ

```mermaid
flowchart LR
    P["Producer"] --> LB["Client endpoint"]
    subgraph AZA["AZ-A — chung failure domain"]
      A["rabbit@a1<br/>Queue Q leader"]
      B["rabbit@a2<br/>Q follower"]
      C["rabbit@a3<br/>Q follower"]
    end
    LB --> A
    A <--> B
    A <--> C
    FAIL["AZ-A mất điện/mạng"] -. "cùng lúc" .-> A
    FAIL -.-> B
    FAIL -.-> C
```

Nếu AZ-A hỏng, Q mất 3/3 thành viên: không có quorum. **Số lượng bản sao lớn hơn 1 chưa đủ** để bảo đảm khả dụng khi có sự cố có tương quan.

### 2.2. Sơ đồ: ba bản sao ở ba AZ

```mermaid
flowchart LR
    P["Producer/Consumer"] --> LB["Client endpoint / LB"]
    subgraph AZ1["AZ-A"]
      A["rabbit@a1<br/>Q leader"]
    end
    subgraph AZ2["AZ-B"]
      B["rabbit@b1<br/>Q follower"]
    end
    subgraph AZ3["AZ-C"]
      C["rabbit@c1<br/>Q follower"]
    end
    LB --> A
    A <--> B
    A <--> C
    B <-.-> C
```

Nếu chỉ AZ-A mất, hai follower ở AZ-B và AZ-C còn **2/3 phiếu**, có thể bầu leader mới và phục vụ tiếp sau giai đoạn bầu chọn/reconnect. Nếu AZ-A và AZ-B cùng mất, chỉ còn 1/3: queue không thể tiếp tục ghi/đọc bình thường theo quorum.

**Bảo vệ trước mất một AZ** không có nghĩa tự bảo đảm RPO/RTO bằng 0, không đảm bảo không có gián đoạn kết nối, và cũng không có nghĩa message chưa nhận publisher confirm đều an toàn.

## 3. Quorum queue dùng Raft — đa số phiếu tính theo từng queue

Mỗi quorum queue là một nhóm thành viên (Raft group) gồm một **leader** và các **followers**. Leader nhận các thao tác trạng thái; dữ liệu/nhật ký Raft được nhân bản để đạt consensus. Khi leader mất, các thành viên còn lại cần **đa số** để bầu leader tiếp theo và tiếp tục hoạt động.

Với `N` thành viên được cấu hình:

```text
quorum(N) = floor(N / 2) + 1
Số member có thể mất trước khi mất quorum = N - quorum(N)
                                      = floor((N - 1) / 2)
```

| Số member N | Cần còn online | Số member có thể mất | Chú ý |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | Không có HA theo node |
| 2 | 2 | 0 | Hai thành viên **không chịu được** mất một thành viên |
| 3 | 2 | 1 | Lựa chọn thực tế phổ biến |
| 4 | 3 | 1 | Không tốt hơn 3 về số lỗi chịu được |
| 5 | 3 | 2 | Phù hợp khi muốn chịu 2 member failure, có thêm chi phí |
| 6 | 4 | 2 | Không tốt hơn 5 về số lỗi chịu được |
| 7 | 4 | 3 | Chi phí replication/consensus đáng kể; không mặc định dùng |

**Không lẫn lộn “cluster 7 node” với “queue 7 member”.** Nếu Q chỉ có ba member `rabbit@a1`, `rabbit@b1` và `rabbit@c1`, nó vẫn cần **2/3**. Bốn node khác trong cluster không tự động bỏ phiếu thay cho Q. RabbitMQ quorum queue mặc định có **tối đa ba member ban đầu** nếu có đủ node phù hợp; điều này không tự tăng lên thành năm khi cluster tăng node.

**Không lẫn lộn “node còn online” với “replica đã đồng bộ, tham gia Raft hiệu quả”.** Một node còn process nhưng mất network với đa số cũng không tạo ra phiếu hữu ích. Cần quan sát queue status và Raft leader, không chỉ xem endpoint TCP có mở.

## 4. Kiểm tra failure domain bằng bài toán đếm phiếu

Để đánh giá một queue có chịu được **mất toàn bộ AZ-X** không:

1. Lấy danh sách member thực tế của queue.
2. Gán mỗi member vào **AZ/rack/host thật** đang chạy.
3. Đếm số member nằm trong AZ-X: `lost(X)`.
4. Tính số member còn: `remain(X) = N - lost(X)`.
5. Queue còn quorum nếu `remain(X) >= floor(N/2)+1`, **giả sử các thành viên còn lại liên lạc được**.

### 4.1. So sánh bố trí ba member

| Bố trí member | Sự cố | Còn lại | Quorum? |
| --- | --- | ---: | :---: |
| Q: 3 member ở AZ-A | Mất AZ-A | 0/3 | Không |
| Q: 2 ở AZ-A, 1 ở AZ-B | Mất AZ-A | 1/3 | Không |
| Q: 2 ở AZ-A, 1 ở AZ-B | Mất AZ-B | 2/3 | Có |
| Q: 1 ở AZ-A, 1 ở AZ-B, 1 ở AZ-C | Mất **một** AZ bất kỳ | 2/3 | **Có** |
| Q: 1 mỗi AZ-A/B/C | Mất **hai** AZ | 1/3 | Không |

Kết luận: **3 member trên 2 AZ không chống được mất bất kỳ một AZ nào** nếu một AZ chứa hai member. Để ba-member queue chịu được **bất cứ một AZ** hỏng, cần trải **1 member trên mỗi AZ trong ít nhất 3 AZ thực sự độc lập**.

### 4.2. Bố trí năm member

| Bố trí trên các AZ | Mất AZ có nhiều member nhất | Còn | Cần | Quorum? |
| --- | ---: | ---: | ---: | :---: |
| 5 / 0 / 0 | 5 | 0 | 3 | Không |
| 3 / 2 / 0 | 3 | 2 | 3 | Không |
| 2 / 2 / 1 | 2 | 3 | 3 | **Có** |
| 1 / 1 / 1 / 1 / 1 | 1 | 4 | 3 | **Có** |

**Công thức theo miền sự cố:** Nếu muốn sống sót khi mất **một domain bất kỳ**, số member lớn nhất nằm trong bất kỳ domain đơn lẻ phải không vượt quá `N - quorum(N)`. Với N=3, mỗi AZ tối đa **1 member**; với N=5, mỗi AZ tối đa **2**. Đó là điều kiện cần cho một lỗi domain đơn lẻ, không bảo đảm trước sự cố lan sang nhiều AZ hoặc phụ thuộc chung khác.

### 4.3. Bài tập phân tích nhanh

Một cụm có 6 RabbitMQ node trên 3 AZ, mỗi AZ có 2 node. Quorum queue Q ba thành viên ban đầu có member ở `a1`, `a2`, `b1`. Mặc dù cluster có node `c1/c2`, Q **chưa có** member ở AZ-C. Mất AZ-A khiến Q còn **1/3**, không có quorum. Cần kiểm tra và thay đổi membership của **Q**, không chỉ thêm node C vào cluster.

## 5. Loại queue quyết định khả năng nhân bản

| Loại queue | Phân bố thông thường | Chống mất node/AZ? |
| --- | --- | --- |
| **Classic queue RabbitMQ 4.x** | Một replica queue chính trên một node | **Không** tự nhân bản qua cluster; RabbitMQ 4.x đã bỏ classic mirrored queues |
| **Quorum queue** | Các member Raft trên nhiều RabbitMQ node | Có thể, nếu còn đa số **member đúng domain** |
| **RabbitMQ stream** | Leader/followers với topology replication riêng | Có cơ chế riêng; cần kiểm tra placement/replication semantics theo tài liệu streams |
| **Exclusive/temporary queue** | Gắn lifecycle connection và node thích hợp | Không phù hợp làm queue bền vững HA |

**Cluster RabbitMQ không tự biến mọi classic queue thành replicated queue.** Exchange, queue metadata và các definitions có thể tồn tại ở mức cluster, nhưng **nội dung message** của classic queue đơn bản sao không được bảo đảm còn khi node lưu queue đó bị mất vĩnh viễn. Cần chọn kiểu queue đúng theo yêu cầu durability/HA.

Không nên coi việc tăng quorum factor lên 7 là cách chữa một topology kém. Nhiều member hơn tiêu thụ thêm storage, network và consensus resources; phân bố **đúng miền sự cố** quan trọng hơn chỉ tăng số lượng.

## 6. Khai báo quorum queue và quan sát danh sách member

Để phân tích queue, trước hết tạo một queue **chỉ trên cluster lab** đã có ít nhất ba RabbitMQ node. Ví dụ Java Client dùng AMQP 0-9-1, durable queue và các argument:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public final class QuorumPlacementLab {
    public static void main(String[] args) throws Exception {
        // Không hard-code credential production.
        String uri = System.getenv("LAB_AMQP_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("LAB_AMQP_URI required");
        }

        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection c = factory.newConnection("placement-lab");
             Channel ch = c.createChannel()) {
            ch.queueDeclare(
                    "lab.orders.ha",
                    true,  // durable
                    false, // non-exclusive
                    false, // non-auto-delete
                    Map.of(
                            "x-queue-type", "quorum",
                            "x-quorum-initial-group-size", 3));
            System.out.println("Declared lab.orders.ha");
        }
    }
}
```

Queue argument `x-quorum-initial-group-size=3` yêu cầu **nhóm ban đầu** ba thành viên nếu cluster đang đủ node phù hợp; nó **không chỉ định AZ**, **không tự di chuyển member** về AZ khác khi node mới vào cluster. Trong một cluster đã có đúng 3 node phân bố 3 AZ, mỗi node sẽ host một member. Trong cluster 6–7 node, phải kiểm tra những node được chọn và chính sách placement.

### 6.1. Kiểm tra cluster và quorum members

```bash
# Trên RabbitMQ node lab với quyền vận hành.
rabbitmqctl cluster_status

# Danh sách queue và trạng thái, kiểm tra theo vhost lab.
rabbitmqctl list_queues -p / name type state

# Danh sách queue members và leader qua công cụ chuyên dụng:
rabbitmq-queues quorum_status --vhost / lab.orders.ha
```

`quorum_status` thường hiển thị member, leader, follower và tình trạng vận hành. Ở RabbitMQ **4.4** khi AZ-aware member placement được bật, bảng member còn có **cột AZ** giúp kiểm chứng topology. Không suy luận AZ từ tên `rabbit@host` nếu tên host không mang thông tin hạ tầng đáng tin; cần đối chiếu node tags và inventory thực.

### 6.2. Publisher confirm và consumer ack khi thử failover

Khi cần bằng chứng một message đã được broker chấp nhận theo tính bền vững của quorum queue, bật **publisher confirms** và kiểm tra kết quả cho từng batch/message. Consumer dùng **manual ack hoặc container ack sau xử lý**, không bật auto-ack rồi kết luận message an toàn.

```java
// Trong một Channel của kết nối Java Client tới broker lab.
channel.confirmSelect();
channel.basicPublish(
        "", "lab.orders.ha",
        new com.rabbitmq.client.AMQP.BasicProperties.Builder()
                .deliveryMode(2) // persistent
                .messageId("lab-event-001")
                .build(),
        "hello".getBytes(java.nio.charset.StandardCharsets.UTF_8));
channel.waitForConfirmsOrDie(5_000);
```

Publisher confirm **không** là xác nhận nghiệp vụ của consumer; và nếu confirm bị mất do network, producer có thể không biết publish đã thành công, nên retry với **cùng event ID** có thể tạo duplicate. Thiết kế idempotent consumer vẫn cần thiết khi thử failover.

## 7. Đặt member theo AZ trong RabbitMQ 4.4

**Đây là khác biệt theo phiên bản quan trọng nhất của bài.** Trong RabbitMQ **trước 4.4**, cách chọn member ban đầu của quorum queue **không hiểu hạ tầng AZ/rack**. Khi cluster nhiều node hơn replication factor, một member nằm trên node mà declaring client kết nối đến; các member còn lại được chọn từ những node khác, ưu tiên node đang hoạt động. Vì vậy những member đó **có thể cùng AZ**.

Từ **RabbitMQ 4.4**, RabbitMQ hỗ trợ **availability-zone-aware member placement**: operator gắn **node tag** xác định AZ cho từng RabbitMQ node, rồi cấu hình **placement tag key** để nhóm member của quorum queue được trải tương đối đều giữa những AZ khác nhau. Tính năng này đặc biệt hữu ích với cluster có nhiều node trong mỗi AZ.

### 7.1. Bước 1 — gắn tag zone vào **từng node**

Trong `rabbitmq.conf` **của node thuộc AZ-A**:

```ini
# rabbitmq.conf trên node rabbit@a1, rabbit@a2, ...
node_tags.az = az-a
```

Trên node AZ-B:

```ini
node_tags.az = az-b
```

Trên node AZ-C:

```ini
node_tags.az = az-c
```

**Mỗi node phải có tag phản ánh nơi chạy thật**, không phải một giá trị chung cho cả cluster. Nếu tạo ba container trên cùng một host nhưng cố ý gắn ba tag `az-a`/`az-b`/`az-c`, RabbitMQ có thể phân bố đúng theo tag **nhưng không tạo ra ba miền sự cố vật lý**.

Kiểm tra node thật sự ở rack/AZ nào bằng inventory/cloud metadata và giám sát; không giả định tag tự sửa theo lịch di chuyển VM/pod. Thay đổi tag hoặc file cấu hình phải được triển khai theo quy trình broker version đang vận hành và xác minh effective configuration.

### 7.2. Bước 2 — bật member placement theo key `az`

Có **ba cách** theo tài liệu 4.4:

**Cách A: `rabbitmq.conf`**, cấu hình mặc định:

```ini
# Đặt trên các node phù hợp trong cluster RabbitMQ 4.4.
quorum_queue.member_placement_tag = az
```

**Cách B: queue policy** (khuyến nghị khi muốn áp cho nhóm queue):

```bash
# Chỉ thử trên vhost lab; regex áp dụng queue bắt đầu bằng "lab.orders."
rabbitmqctl set_policy -p / qq-az-aware '^lab\.orders\.' \
  '{"member-placement-tag":"az"}' \
  --apply-to queues
```

**Cách C: optional argument khi declare queue**:

```java
ch.queueDeclare(
        "lab.orders.az",
        true, false, false,
        Map.of(
                "x-queue-type", "quorum",
                "x-quorum-initial-group-size", 3,
                "x-member-placement-tag", "az"));
```

`x-member-placement-tag` là **tên key của node tag**, `az`, **không phải** tên zone cụ thể `az-a`. RabbitMQ sẽ lấy giá trị tag `az` tại từng node để phân nhóm.

### 7.3. Thứ tự ưu tiên và các tình huống fallback

Theo tài liệu RabbitMQ 4.4, khi nhiều nguồn cùng thiết lập:

1. **Operator policy** ưu tiên hơn user policy.
2. **Policy** ưu tiên hơn optional queue argument `x-member-placement-tag`.
3. **Optional queue argument** ưu tiên hơn `rabbitmq.conf` `quorum_queue.member_placement_tag`.

Để vận hành ổn định, nên thống nhất một cơ chế có owner rõ ràng, tránh policy, operator policy và queue argument vô tình tranh nhau.

Những trường hợp đặc biệt:

- Nếu **không node nào** có tag key yêu cầu, broker có thể ghi cảnh báo và quay về placement mặc định **không AZ-aware**.
- Node **thiếu tag** có thể được coi là một nhóm riêng, không nên coi là một AZ đã được xác minh.
- Node đang chạy được ưu tiên khi chọn member; nhóm member mới được chọn trên những node đủ điều kiện hiện hữu.
- Với AZ-aware placement, **node declaring client đang kết nối không nhất thiết** là member của queue mới.
- `queue-leader-locator` vẫn quyết định **leader ban đầu trong số member đã chọn**; nếu tùy chọn `client-local` trỏ tới node không có member thì broker có thể chọn leader theo cách cân bằng.
- Bật policy **không có nghĩa mọi queue đã có lập tức đổi membership**. Phải kiểm tra và sửa queue hiện hữu theo quy trình member management.

### 7.4. Ví dụ 7 node, 3 AZ và group size 3

Giả sử cluster:

| AZ | RabbitMQ nodes | Số node |
| --- | --- | ---: |
| AZ-A | `rabbit@a1`, `rabbit@a2`, `rabbit@a3` | 3 |
| AZ-B | `rabbit@b1`, `rabbit@b2` | 2 |
| AZ-C | `rabbit@c1`, `rabbit@c2` | 2 |

Với `member-placement-tag=az` và quorum queue 3 members, placement **1 member/AZ** là mục tiêu thực tế. Nhiều queue khác nhau có thể được trải lên các node khác nhau **trong từng AZ** để tránh tập trung quá nhiều member trên một node.

```mermaid
flowchart TB
  subgraph AZA["AZ-A — 3 RabbitMQ nodes"]
    A1["rabbit@a1<br/>Q1 member"]
    A2["rabbit@a2<br/>Q2 member"]
    A3["rabbit@a3"]
  end
  subgraph AZB["AZ-B — 2 nodes"]
    B1["rabbit@b1<br/>Q1 member"]
    B2["rabbit@b2<br/>Q2 member"]
  end
  subgraph AZC["AZ-C — 2 nodes"]
    C1["rabbit@c1<br/>Q1 member"]
    C2["rabbit@c2<br/>Q2 member"]
  end
  A1 <--> B1
  B1 <--> C1
  A2 <--> B2
  B2 <--> C2
```

Sơ đồ biểu diễn **hai queue độc lập** (`Q1`, `Q2`), không phải một queue có 6 member. Mỗi queue có 3 member trải qua 3 AZ, nhưng tổng tải vẫn cần cân bằng giữa các RabbitMQ node và disk/network domains.

### 7.5. RabbitMQ 4.3 trở xuống thì làm gì?

Trên broker **không hỗ trợ `member-placement-tag`**:

- Tạo cluster với topology rack/AZ phù hợp và **đo phân bố member thật** sau queue declaration.
- Nếu có queue có đa số member trong một AZ, dùng **explicit member management** như `add_member`/`delete_member` với kế hoạch quorum-safe để bố trí lại.
- Có thể thiết kế cluster ba node trên ba AZ cho các workload cần replication factor 3; khi đó mỗi queue đủ ba member có một member/node (miễn các điều kiện khai báo/thành viên đầy đủ).
- Dùng automation/inventory từ orchestration để phát hiện sai placement; **đừng giả định** Kubernetes pod anti-affinity tự điều khiển thuật toán chọn member của RabbitMQ.
- Khi nâng cấp lên RabbitMQ 4.4, kiểm tra policy mới trên cluster lab và migration của những queue đã tồn tại; không tự thêm key chưa được version đó hỗ trợ.

## 8. Leader placement khác member placement

Một quorum queue có một **leader** xử lý nhiều thao tác ghi/đọc trạng thái. Nếu tất cả queue leader tập trung vào một node, node đó có thể nóng CPU/disk/network, dù follower members đã trải ra nhiều node.

RabbitMQ có cấu hình **queue leader locator**:

- `client-local`: ưu tiên node mà client khai báo queue kết nối đến, nếu node đó là member phù hợp.
- `balanced`: chọn leader để giảm tập trung số leader trên một node (hành vi thực tế tùy tổng queue count và version).

Ví dụ cấu hình mặc định:

```ini
# rabbitmq.conf — lựa chọn leader, KHÔNG trực tiếp chọn ba AZ cho members.
queue_leader_locator = balanced
```

Nếu **đã có policy AZ placement** như phần 7, hãy **cập nhật chính policy đó** để dùng đồng thời hai key, tránh tạo hai policy trùng regex có cùng priority. RabbitMQ chỉ áp dụng một user policy thắng theo priority cho mỗi queue, không tự gộp mọi user policy cùng match:

```bash
rabbitmqctl set_policy -p / qq-az-aware '^lab\.orders\.' \
  '{"member-placement-tag":"az","queue-leader-locator":"balanced"}' \
  --apply-to quorum_queues
```

**Tuyệt đối không nhầm** `rabbitmq-queues rebalance quorum` với chuyển member giữa AZ:

```bash
# Di chuyển/cân bằng vai trò LEADER giữa các member đã tồn tại.
rabbitmq-queues rebalance quorum --queue-pattern '^lab\.'
```

Lệnh `rebalance` **không thay đổi danh sách node host members** của queue. Nếu ba member hiện nằm cùng AZ-A, leader rebalance có thể chuyển leader sang một node khác **trong AZ-A** nhưng không làm queue chống được mất AZ-A. Để sửa trường hợp đó phải thay **membership**, không chỉ leader location.

## 9. Quản lý thành viên khi mở rộng hoặc thay thế node

Khi thêm node mới vào RabbitMQ cluster, quorum queues **không tự động chuyển toàn bộ replica tới node đó**. Với những queue đã có, cần quản trị membership, trừ khi một tính năng reconciliation được chủ động bật và đáp ứng điều kiện.

Các lệnh `rabbitmq-queues` (RabbitMQ 4.x; kiểm tra `--help` của phiên bản đang dùng):

```bash
# Đọc trạng thái queue và các member:
rabbitmq-queues quorum_status --vhost / lab.orders.ha

# Thêm member trên một node mới:
rabbitmq-queues add_member --vhost / lab.orders.ha rabbit@c1

# Xóa một member được chọn sau khi đã bảo đảm quorum:
rabbitmq-queues delete_member --vhost / lab.orders.ha rabbit@a2

# Thêm member cho các quorum queue phù hợp lên node mới:
rabbitmq-queues grow rabbit@c1 all \
  --vhost-pattern '^/$' \
  --queue-pattern '^lab\.'

# Chuẩn bị loại bỏ node cũ khỏi membership các queue (lab):
rabbitmq-queues shrink rabbit@a2
```

**Cảnh báo:** `add_member`/`delete_member`/`grow`/`shrink` là **thay đổi trạng thái consensus**. Chúng cần queue đang có quorum và phải được thực hiện theo thứ tự có thể tiếp tục phục vụ. Không xóa member chỉ vì node đó trông “không cần thiết”; một thao tác xóa nhầm có thể làm queue mất khả năng đạt đa số.

### 9.1. Ví dụ sửa bố trí 2–1 thành 1–1–1

Quorum queue Q có ba member:

```text
AZ-A: rabbit@a1, rabbit@a2
AZ-B: rabbit@b1
AZ-C: (chưa có member)
```

**Quy trình lab minh họa** (thực hiện khi tất cả node/member đều khỏe và không có sự cố đang diễn ra):

1. Kiểm tra `rabbitmq-queues quorum_status ...`: Q có leader, tất cả 3 member khỏe; đánh dấu Q **chưa** chống mất AZ-A.
2. `add_member` vào `rabbit@c1` và chờ member mới đồng bộ, kiểm tra tình trạng thực tế. Trong thời gian có 4 thành viên, quorum cần **3/4**, nên **không thực hiện maintenance AZ khác lúc này**.
3. Khi cả bốn member đã bắt kịp, `delete_member` của `rabbit@a2`, không xóa `rabbit@a1` còn lại trong AZ-A.
4. Kiểm tra lại Q còn đúng 3 member: `a1`/`b1`/`c1`; kiểm tra leader/health/replication; publish confirm và consume thử.
5. Chạy bài tính quorum mất mỗi AZ: còn 2/3 nếu bất kỳ một AZ nào lỗi.

Đây là **một chiến lược minh họa**, không phải kịch bản script “chạy một mạch” cho production. Trước khi thực hiện, cần backup dữ liệu/cấu hình phù hợp, đánh giá tải replication, free disk, và dừng kế hoạch ngay nếu queue không khỏe hoặc các member còn lại bị lag/lỗi.

### 9.2. Node replacement: thêm trước, loại bỏ sau

Nếu thay một node chạy ổn định bằng node khác:

- Tạo node mới ở **failure domain đích** và xác nhận cluster membership/network/disk.
- Thêm member quorum queue lên node mới trong phạm vi quorum-safe.
- Đợi node mới đồng bộ và xác nhận health.
- Xóa các member trên node cũ theo kế hoạch; rồi mới decommission node cũ.
- Cân nhắc lead balancing sau khi đã ổn định membership.

Không xóa VM/PV/node cũ trước rồi mong RabbitMQ tự tạo bản sao ở nơi khác ngay lập tức. Trong thời gian queue thiếu member hoặc còn dưới ngưỡng bền vững mong muốn, việc mất thêm một node/AZ có thể khiến queue không còn quorum.

## 10. Continuous Membership Reconciliation không thay thế kiểm tra AZ

RabbitMQ có **Continuous Membership Reconciliation (CMR)** để tự thử tăng số member của quorum queue tới một **target group size** khi điều kiện cho phép. Theo tài liệu hiện hành, CMR **mặc định tắt** và có thể bật:

```ini
# rabbitmq.conf — chỉ triển khai sau khi cân nhắc version/capacity.
quorum_queue.continuous_membership_reconciliation.enabled = true
quorum_queue.continuous_membership_reconciliation.target_group_size = 3
```

Ngoài cấu hình node, RabbitMQ hỗ trợ `target-group-size` qua policy và `x-quorum-target-group-size` qua queue argument cho việc điều chỉnh mục tiêu. Điều này **khác** `x-quorum-initial-group-size`: một cái mô tả **mục tiêu reconciliation**, một cái thiết lập **nhóm ban đầu khi khai báo**.

Những giới hạn cần hiểu:

- CMR bổ sung cho member management, **không thay thế hoàn toàn** các thao tác operator.
- Việc một node/member bị lỗi **không mặc định kích hoạt** thay member ngay, vì node có thể sẽ trở lại.
- Nếu node hỏng vĩnh viễn, cần quy trình remove node/membership hoặc cấu hình tự loại bỏ có kiểm soát; không coi target size là cam kết tự hồi phục mọi tình huống.
- **Mục tiêu số lượng** `target-group-size=3` không tự chứng minh **vị trí AZ** của ba member. Phải kết hợp chính sách placement/quan sát thực tế.
- CMR có chu kỳ thực thi và tác động tài nguyên; không coi đó là hot standby chuyển ngay tức thì.

CMR nên được đánh giá bằng bài lab node-add/remove và outage recovery. Nếu cluster có quy trình cấp phát node qua Kubernetes Operator, phải làm rõ operator nào quản lý membership/CMR để tránh hai cơ chế thay đổi cùng queue ngoài kiểm soát.

## 11. Hạ tầng phải độc lập thật: Kubernetes, cloud và storage

RabbitMQ có thể áp dụng AZ-aware placement rất tốt theo node tags, nhưng nếu các node được scheduler đặt lên các host chia sẻ cùng failure domain vật lý thì **tag không tạo tính sẵn sàng**. Cần phối hợp RabbitMQ queue membership với hạ tầng.

### 11.1. Kubernetes pod scheduling

Khi triển khai RabbitMQ trên Kubernetes:

- Dùng RabbitMQ Cluster Operator/StatefulSet được quản trị phù hợp; bảo đảm mỗi pod RabbitMQ có danh tính ổn định.
- Dùng **pod anti-affinity** để tránh nhiều RabbitMQ pod trên cùng `kubernetes.io/hostname`.
- Dùng **topology spread constraints** theo `topology.kubernetes.io/zone` để trải pod qua những AZ khả dụng.
- Kiểm tra PodDisruptionBudget (PDB) để hạn chế quá nhiều pod bị evict tự nguyện cùng lúc.
- Cân nhắc `requiredDuringSchedulingIgnoredDuringExecution` nếu yêu cầu hard placement và sẵn sàng chấp nhận pod Pending khi không còn host/AZ phù hợp.
- Xác minh **storage class, PV binding và AZ**: một PV gắn với một AZ không tự xuất hiện trong AZ khác khi pod reschedule.
- Đặt node tags RabbitMQ tương ứng **AZ thực tế của pod/node đang chạy**, không hard-code sai khác khi môi trường thay đổi.

Ví dụ **ý tưởng cấu hình scheduling** cho một workload RabbitMQ được quản trị, **không phải manifest StatefulSet/Operator hoàn chỉnh**:

```yaml
spec:
  template:
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: rabbitmq
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
            - labelSelector:
                matchLabels:
                  app: rabbitmq
              topologyKey: kubernetes.io/hostname
```

Đoạn YAML chỉ là **phần `PodSpec`/`spec.template.spec` minh họa**. Thực tế CRD RabbitMQ Cluster Operator có schema và điểm chèn cấu hình khác tùy phiên bản; cần lồng đúng vị trí theo tài liệu Operator. Nếu các label `app: rabbitmq` không có trên pod thật, topology spread/anti-affinity **không có hiệu lực mong muốn**. Kiểm tra bằng `kubectl get pods -o wide` và thông tin `zone` của các node.

**Quan trọng:** Pod spread theo zone không đồng nghĩa queue member spread theo zone. Kubernetes chọn nơi đặt **RabbitMQ process**, RabbitMQ chọn node nào chứa **một thành viên queue**. Hai bài toán đều phải được kiểm tra. Ví dụ 6 pod trải đều trên 3 AZ nhưng quorum queue ba member vẫn có thể được tạo với 2 member AZ-A, 1 member AZ-B nếu dùng placement mặc định không AZ-aware.

### 11.2. PV/disk phải được tính vào failure domain

RabbitMQ node cần thư mục dữ liệu riêng. **Không cho nhiều RabbitMQ nodes dùng chung một data directory**. Shared volume không phải “đường tắt” thay Raft replication; vừa tạo phụ thuộc chung, vừa có nguy cơ hỏng dữ liệu khi nhiều node ghi cùng filesystem.

Trong cloud, block volume thường bị giới hạn vào một AZ. Nếu AZ-A mất, bản sao nằm ở AZ-A có thể không được mount lại nhanh ở AZ-B. Thiết kế chống mất AZ phải **có member khác đã ở AZ-B/C**, chứ không trông chờ volume đơn bản sao được dịch chuyển ngay.

Đánh giá cả disk throughput, fsync latency, backlog, free disk và network giữa AZ. Quorum replication không miễn phí: nhân bản qua các AZ có thể tăng network traffic và độ trễ publisher confirm. Sử dụng benchmark tải thật với failure injection và capacity headroom.

### 11.3. Tránh những miền sự cố chung vô hình

| Phụ thuộc chung | Tại sao đáng lo? | Phòng vệ |
| --- | --- | --- |
| Một load balancer duy nhất | Các broker khỏe nhưng client không kết nối được | LB HA, multi-address clients/DNS phù hợp, kiểm thử reconnect |
| DNS/service discovery | Một control plane lỗi khiến nhiều app không tìm được broker | Cấu hình TTL/retry hợp lý, giám sát DNS |
| Một CA/secret bị thu hồi nhầm | Tất cả client không còn xác thực được | Quy trình rotation + rollback/cert overlap |
| Storage backend chung | Nhiều node không thể fsync hoặc mount | Tách miền storage thật, quan sát I/O |
| Một PDB hoặc node upgrade sai | Nhiều pod rời cluster cùng lúc | Upgrade tuần tự, stop khi mất quorum, audit PDB |
| Network fabric chung giữa AZ | Partition không nằm gọn trong một AZ | Giám sát connectivity đa hướng và diễn tập partition |
| Registry/automation chung | Đồng loạt triển khai config lỗi cho mọi node | Canary, version pin, approval |

Phân bố replica theo AZ xử lý được **một lớp** rủi ro, không thay thế game day, runbook, monitoring và disaster recovery.

## 12. Mất quorum và network partition sẽ thấy gì?

RabbitMQ quorum queues dùng Raft để ưu tiên tính nhất quán. Khi leader mất hoặc network phân tách, phe **có đa số thành viên của queue** có thể bầu leader mới; phe thiếu đa số **không được** tự tiếp tục xử lý ghi như một leader độc lập.

```mermaid
flowchart TD
    N["Quorum queue Q: 3 members"] --> SPLIT["Network partition 2 : 1"]
    SPLIT --> MAJ["Phe 2 members<br/>có quorum"]
    SPLIT --> MIN["Phe 1 member<br/>không quorum"]
    MAJ --> E["Bầu leader mới<br/>sau thời gian gián đoạn"]
    E --> RW["Tiếp tục ghi/đọc theo quorum"]
    MIN --> STOP["Không thể xác nhận thao tác mới<br/>đòi majority"]
```

Trong lúc election, publish có thể bị timeout/nack và consumer có thể mất connection hoặc chậm. Client nên có **reconnect + retry giới hạn với backoff**, publisher confirms, idempotent message IDs và consumer acknowledgements phù hợp.

### 12.1. Mất một node khác với mất toàn bộ AZ

| Bố trí queue | Mất một node bất kỳ | Mất toàn bộ AZ chứa hai member |
| --- | --- | --- |
| 3 member: 1/1/1 AZ | Còn 2/3, thường tiếp tục sau failover | Không có AZ chứa hai member |
| 3 member: 2/1/0 AZ | Còn 2/3 | Còn 1/3, mất quorum |
| 5 member: 2/2/1 AZ | Còn 4/5 | Còn 3/5, vẫn quorum |
| 5 member: 3/2/0 AZ | Còn 4/5 | Còn 2/5, mất quorum |

SLA “chống mất một node” **không tương đương** SLA “chống mất một AZ bất kỳ”. Khi trao đổi với vận hành, cần ghi rõ **failure model** trước khi chọn replication factor và spread constraints.

### 12.2. Khi mất đa số vĩnh viễn

Nếu không thể khôi phục đa số thành viên của một quorum queue, queue có thể mất khả năng hoạt động lâu dài. Không có thao tác đơn giản nào “tạo quorum mới” mà vẫn giữ nguyên mọi bảo đảm an toàn dữ liệu khi không còn dữ liệu đa số. Tùy tình trạng, cần khôi phục các node/PV gốc, dữ liệu từ backup hoặc thực hiện quy trình khôi phục phá hủy (force delete/recreate) **có đánh giá mất dữ liệu**.

**Không dùng `force_reset`, xóa PVC, `forget_cluster_node` hoặc delete queue một cách vội vàng** khi các node còn có khả năng quay lại. Những thao tác này có thể thay đổi membership/metadata không thể hoàn nguyên hoặc làm mất dữ liệu. Escalate cho đội vận hành, xác định node cuối cùng chứa committed log, làm backup/snapshot theo khuyến nghị phù hợp và thực hiện runbook được phê duyệt.

### 12.3. Quorum queues không phải DR liên vùng mặc định

Cluster RabbitMQ được thiết kế cho liên lạc ổn định, độ trễ thấp giữa các node. Kéo **một Raft group xuyên region** với độ trễ cao/partition thường xuyên có thể ảnh hưởng latency, throughput, leader elections và vận hành. Với mục tiêu **region-wide disaster recovery**, cân nhắc nhiều cluster độc lập, Shovel/Federation hoặc cơ chế tái tạo từ dữ liệu nguồn/outbox phù hợp yêu cầu RPO/RTO; đây là kiến trúc khác, không mặc nhiên thay thế replication nội cụm.

## 13. Kiểm thử mất AZ: chuẩn bị, hành động, xác minh, khôi phục

**Không thử tắt cả AZ hoặc xóa node production chỉ để kiểm tra bài học.** Thực hành trên cluster lab có 3 node ở ba miền độc lập giả lập/real AZ. Nếu dùng ba container trên một laptop, chỉ có thể mô phỏng **mất node hoặc nhóm process**, không chứng minh sự cố nguồn điện/rack/AZ vật lý.

### 13.1. Chuẩn bị trước khi đưa lỗi vào

1. Tạo cluster lab 3 node `rabbit@a1`, `rabbit@b1`, `rabbit@c1` thuộc ba miền sự cố được ghi nhãn; xác nhận `cluster_status`.
2. Tạo quorum queue `lab.orders.ha` có 3 member và kiểm tra `quorum_status` cho thấy đúng **mỗi AZ một member**.
3. Bật publisher confirm; gửi vài message có `messageId` cố định, lưu danh sách ID **đã confirm**. Có thể để consumer tạm dừng để kiểm tra backlog.
4. Đảm bảo consumer có manual ack/idempotency và client có nhiều endpoint/LB HA để reconnect được khi node đầu tiên biến mất.
5. Đặt chỉ số thời gian từ khi lỗi được đưa vào đến khi queue phục vụ ổn định, số publish timeout/nack, message IDs đã confirm còn đọc được và số lần redelivery.
6. Kiểm tra disk/memory/network health và **dừng lab nếu queue vốn đã thiếu quorum**.

### 13.2. Kịch bản A — mất một follower ở AZ-B

1. Ghi nhận member/leader của queue, xác nhận `rabbit@b1` đang là follower.
2. Trong lab, dùng cơ chế stop process/pod của một node test; không xóa PV/data.
3. Chờ hệ thống phát hiện member không sẵn sàng, xác nhận hai member còn lại có quorum.
4. Publish message mới có confirm, đọc message tồn từ trước đã confirm, kiểm tra xử lý không nhân đôi.
5. Khởi động lại member, kiểm tra nó catch up, quorum_status trở về trạng thái khỏe.

Kỳ vọng: Q có thể tiếp tục với **2/3** sau khi hệ thống ổn định; publisher/consumer có thể thấy một số lỗi kết nối nếu đang kết nối trực tiếp node bị stop.

### 13.3. Kịch bản B — mất leader ở AZ-A

1. Xác nhận leader hiện là `rabbit@a1` (không đoán theo tên node).
2. Dừng leader node trong lab, giữ lại AZ-B và AZ-C có đường liên lạc.
3. Quan sát leader election mới và các lần publisher confirm bị chậm/timeout trong cửa sổ chuyển đổi.
4. Khởi tạo lại client connection/channel nếu cần, publish lại các sự kiện **chưa nhận confirm** bằng cùng event ID/idempotency key.
5. Đọc các message đã nhận confirm trước failure, xác nhận không mất message trong phạm vi bảo đảm của quorum queue; sau đó restart node A và kiểm tra replication catch-up.

Kỳ vọng: Có **gián đoạn ngắn có thể đo được**, không phải chuyển đổi vô hình. Quorum 2/3 có thể tiếp tục hoạt động sau leader election. Không được kết luận message không mất nếu chưa kiểm danh sách ID đã confirm.

### 13.4. Kịch bản C — mất hai AZ hoặc chia mạng 1 : 2

Chỉ thực hiện trên cluster lab và có quyền khôi phục cả hai node:

1. Bắt đầu khi 3 member hoàn toàn khỏe.
2. Cô lập hai member khỏi thành viên còn lại hoặc dừng hai member. Nếu còn một member đơn lẻ, nó **không có đa số**.
3. Kiểm tra rằng publish mới **không được xác nhận thành công** trên phe không quorum theo consensus semantics; client có thể timeout, nack hoặc bị từ chối.
4. Khôi phục communication/nodes, đợi quorum và leader phục hồi, kiểm tra lại committed messages.
5. **Không force delete/recreate** Q để làm test pass; đây là kịch bản mô phỏng sự cố tạm thời, cần khôi phục node cũ.

Kỳ vọng: Q thiếu đa số phải ưu tiên tính nhất quán, **không chấp nhận ghi bình thường** như khi còn quorum. Nếu có ứng dụng báo “publish thành công” chỉ vì `basicPublish` không ném exception, test đó chưa đủ — phải kiểm publisher confirms.

### 13.5. Mẫu bảng kết quả game day

| Trường hợp | Members còn liên lạc | Quorum? | Confirm publish? | Việc cần xác minh |
| --- | --- | :---: | --- | --- |
| Bình thường | 3/3 | Có | Thành công sau xử lý | Baseline latency, backlog, leader |
| Một follower down | 2/3 | Có | Có thể thành công | No loss of confirmed IDs, healthy majority |
| Leader down | 2/3 | Có | Chậm trong election, rồi phục hồi | New leader, client recovery, idempotency |
| Hai member down | 1/3 | Không | Không được kỳ vọng confirm ghi mới | Không split-brain, không ack giả |
| Member trở lại | 3/3 | Có | Khôi phục | Catch-up, leader/member placement vẫn đúng |

### 13.6. Định nghĩa RTO/RPO cho bài kiểm thử

- **RTO (Recovery Time Objective):** thời gian mục tiêu để queue/ứng dụng trở lại phục vụ sau sự cố. Đo ở phía client, không chỉ từ log broker bắt đầu leader election.
- **RPO (Recovery Point Objective):** lượng dữ liệu có thể mất theo cam kết. Với quorum queues, message đã **được confirm** được bảo vệ khi đa số member giữ được dữ liệu; những message chưa confirm hoặc đã ack rồi nhưng side effect chưa commit cần phân tích riêng.
- **Client-visible errors:** số lần timeout/connection reset/nack trong chuyển đổi, và tổng thời gian consumer không tiến triển.

Đừng chỉ báo “3/3 node Running” sau khi restart; phải kiểm tra **queue membership, quorum, confirmed message integrity, replay/idempotency và end-to-end latency**.

## 14. Monitoring: phát hiện sớm một queue có placement yếu

Vận hành nên giám sát **trạng thái mỗi quorum queue**, không chỉ tổng số RabbitMQ node. Một cluster 7 node “green” vẫn có thể chứa queue chỉ có 2 member hoạt động hoặc phân bố 2/1/0 theo AZ.

| Chỉ số/quan sát | Vì sao quan trọng | Cảnh báo gợi ý |
| --- | --- | --- |
| Số member cấu hình mỗi queue | Quorum size khác cluster size | Bất kỳ queue production nào có N thấp hơn chính sách |
| Member status online/healthy | Quorum có đủ phiếu thật? | Mất member hoặc member không bắt kịp |
| Leader node và leader changes | Leader churn có thể tăng latency | Election liên tục, tập trung leader |
| Phân bố member theo AZ/rack | Chống lỗi có tương quan | Có một AZ chứa quá nhiều member so với budget |
| Quorum availability per queue | Điều kiện phục vụ của Raft | Quorum bị mất hoặc nguy cơ mất thêm một member |
| Publisher confirm latency/nack/timeouts | Thấy suy giảm từ phía client | Latency tăng sau node failure |
| Consumer lag/backlog/ack rate | Queue còn phục vụ thực tế? | Messages ready tăng, ack rate giảm |
| Disk free, fsync I/O latency | Raft log và quorum require disk | Disk alarm, latency spike, follower lag |
| Inter-node network RTT/partition | Raft cần liên lạc giữa member | Packet loss hoặc partition theo AZ |
| Reconciliation/grow errors | Membership không đạt target | Queue vẫn dưới target size sau khi mở rộng |

**Không khẳng định mọi tên chỉ số ở trên có sẵn dưới dạng một Prometheus metric duy nhất.** Một phần phải được tính bằng cách kết hợp `rabbitmq-queues quorum_status`, RabbitMQ HTTP API/Prometheus plugin và **inventory** ánh xạ node → AZ. Ví dụ “AZ placement compliant” là chỉ số do automation tự tính.

### 14.1. Kiểm tra theo quy tắc tự động

Với mỗi queue Q:

```text
members(Q)         = tập RabbitMQ nodes host members
failure_domain(n)  = AZ/rack thực tế của node n
N                  = |members(Q)|
majority           = floor(N/2) + 1

for each domain D:
    lost_D   = count(n in members(Q) where failure_domain(n) = D)
    remain_D = N - lost_D
    assert remain_D >= majority    # Yêu cầu: chịu mất một domain
```

**Về mặt logic**, một test placement không chỉ nên kiểm “ba tag khác nhau” mà cần kiểm **mất bất kỳ một domain vẫn đạt quorum**. Nếu cần chống mất hai domain đồng thời, phải tính các **tổ hợp** domain bị mất, không chỉ từng domain một; khả năng và chi phí sẽ khác nhiều.

Đặt kiểm tra này trong pipeline provisioning/định kỳ, đặc biệt sau:

- Tạo queue mới hoặc thay đổi replication factor.
- Add/remove/replace RabbitMQ node.
- Restart/redeploy/scale cluster qua AZ.
- Thay `member-placement-tag`, CMR target, node tags hoặc chính sách placement.
- Maintenance/leader rebalance và khôi phục từ sự cố.

## 15. Những sai lầm dễ khiến mất nhiều bản sao cùng lúc

### 15.1. Chỉ đếm số node của cluster

**Sai:** “Cluster có 5 node nên quorum queue ba member chịu được mất hai node.”

**Đúng:** Queue có **ba member**, nên chỉ chịu được **một member** bị mất; hai node không host Q có thể lỗi mà Q không ảnh hưởng, còn hai node cùng host Q bị mất sẽ khiến Q thiếu quorum.

### 15.2. Ba replica ở ba VM nhưng cùng AZ

**Sai:** “Có ba VM độc lập thì đã chống mất một AZ.”

**Đúng:** Cả ba có thể mất cùng lúc khi AZ hoặc rack chứa chúng bị lỗi. Nếu cần chống mất một AZ cho N=3, phải có **một member tại mỗi AZ trong ba AZ độc lập**, và network giữa hai AZ còn lại phải khỏe.

### 15.3. Hai AZ với ba member là “đều” nên an toàn

**Sai:** “Đặt hai member AZ-A, một member AZ-B là cân bằng đủ dùng.”

**Đúng:** Mất AZ-A để lại 1/3. Không thể bảo đảm sống sót sau mất **bất kỳ AZ** nào với ba member chỉ trải qua hai AZ. Muốn đạt SLA chống một AZ bất kỳ, cần thay failure-domain architecture, không chỉ đổi leader.

### 15.4. Leader rebalance được hiểu thành rebalance member

**Sai:** “Đã chạy `rabbitmq-queues rebalance quorum`, Q chắc chắn trải qua ba AZ.”

**Đúng:** Lệnh đó cân bằng **vai trò leader** giữa các member đã có. Nó **không tự di chuyển quorum queue members** sang AZ khác. Kiểm tra `quorum_status` để biết membership thật, và dùng member management khi cần sửa.

### 15.5. Bật AZ-aware policy nhưng không xem cluster version

**Sai:** “`member-placement-tag` sẽ hoạt động trên mọi RabbitMQ 4.x.”

**Đúng:** AZ-aware member placement xuất hiện **từ RabbitMQ 4.4**. Với 4.3 hoặc cũ hơn, cần chọn phương án tương thích và kiểm tra members bằng tooling thực tế.

**Sai tiếp theo:** “Bật policy mới là tất cả queue cũ lập tức chuyển sang ba AZ.”

**Đúng:** Thay đổi policy không được coi là migration tự động của mọi queue hiện hữu; hãy kiểm tra và xử lý danh sách member trên từng queue.

### 15.6. Gán nhãn AZ trên pod mà không bảo đảm scheduling

**Sai:** “Pod có label `az-c` thì chắc chắn chạy ở AZ-C.”

**Đúng:** Label tự đặt có thể không phản ánh topology thực. Đối chiếu Kubernetes Node topology labels, pod placement, PV zone affinity và cloud inventory. Node tags RabbitMQ chỉ có ý nghĩa nếu ánh xạ đúng failure domain thật.

### 15.7. Scale cluster nhưng quên replication factor

**Sai:** “Thêm ba RabbitMQ node thì tất cả quorum queue sẽ tự có thêm ba member.”

**Đúng:** Thêm cluster node không mặc định thay đổi membership những queue đã tồn tại. Quản lý thủ công hoặc CMR (nếu bật) theo target, rồi kiểm chứng cả group size lẫn AZ spread.

### 15.8. Xóa member khi chưa đồng bộ xong

**Sai:** “`add_member` return không lỗi thì xóa ngay member cũ.”

**Đúng:** Kiểm tra thành viên mới đã bắt kịp, còn quorum, disk/network khỏe, không có election bất thường. Thực hiện chuyển đổi từng queue/nhóm nhỏ và dừng nếu health giảm.

### 15.9. Dùng publisher confirm sai ý nghĩa

**Sai:** “`basicPublish` trả về không ném exception là message đã được quorum lưu.”

**Đúng:** Cần publisher confirms; khi confirm mất do partition, kết quả publish có thể **không rõ**, producer phải retry/idempotent, không tự kết luận message đã được lưu hoặc mất. Khi dùng exchange routing, nếu cần chắc chắn message vào queue, còn phải xử lý mandatory returns/topology.

### 15.10. Dùng chung data directory hoặc một storage backend lỗi chung

**Sai:** “Nhân bản Raft rồi có thể cho các RabbitMQ nodes cùng ghi một PV để tiết kiệm.”

**Đúng:** Mỗi RabbitMQ node cần data directory **riêng**; shared data directory có thể gây corruption. Một storage system chung bị lỗi cũng có thể hạ nhiều node cùng lúc, làm “đa bản sao” không còn độc lập.

## 16. Runbook triển khai và thay đổi an toàn

### Trước khi triển khai cluster mới

| Kiểm tra | Tiêu chí |
| --- | --- |
| Failure model | Đã thống nhất cần chịu mất **node, rack hay AZ** nào |
| RabbitMQ version | Tính năng AZ-aware placement có hỗ trợ trên broker đang dùng không |
| Cluster topology | Có đủ node, đủ AZ/rack độc lập và network ổn định giữa chúng |
| Group size | Quorum queue dùng N=3 hoặc N=5 theo mục tiêu; biết rõ majority |
| Node tags | Phản ánh chính xác AZ hiện tại và đồng nhất naming |
| Placement policy | Đã áp dụng trên đúng vhost/queue, không có policy chồng nhau bất ngờ |
| Storage | PV/disk riêng từng node, có dung lượng/I/O headroom, hiểu zone affinity |
| Application | Multi-endpoint/LB, reconnect, confirms, ack, retry hữu hạn, idempotency |
| Monitoring | Có bảng member → node → AZ, cảnh báo quorum và disk/network |
| Recovery | Có runbook stop/restart, rollback config, backup/DR khi mất đa số |

### Trước khi maintenance một node

1. Chụp trạng thái `rabbitmqctl cluster_status` và `rabbitmq-queues quorum_status` cho các queue bị ảnh hưởng.
2. Xem **có member khác của queue đã unavailable/lagging không**. Với ba-member queue chỉ được phép mất một member; nếu đã mất một, không maintenance tiếp member khác.
3. Kiểm tra queue leader, app traffic, publisher confirm latency và disk free.
4. Xác minh node khác đủ capacity khi node mục tiêu dừng.
5. Dùng rolling upgrade/drain ở mức **một failure domain/lần**, có khoảng quan sát ổn định trước bước kế tiếp.
6. Khi node trở lại, chờ member health/replication phục hồi rồi mới maintenance node sau.

**Điểm dừng bắt buộc:** Nếu bất kỳ queue quan trọng nào thiếu quorum, mất thêm một member sẽ vượt fault budget, hoặc publisher confirms tăng lỗi, **dừng rollout** và khôi phục trạng thái khỏe trước khi tiếp tục. Không bỏ qua chỉ vì đa số RabbitMQ pods vẫn “Running”.

### Sau khi thêm/thay node

- Xác minh node mới join đúng cluster và thuộc **failure domain mong muốn**.
- Bổ sung/move quorum members nếu cần; xác minh bản sao mới đồng bộ trước khi loại member cũ.
- Kiểm tra **AZ spread lại**, vì bố trí hợp lệ trước maintenance có thể không còn hợp lệ sau migration.
- Cân bằng leader **sau khi** member placement đã đạt yêu cầu; đừng nhầm thứ tự hai thao tác.
- Thử publish+confirm và consume/ack end-to-end, kiểm tra tồn kho message cũ vẫn còn.
- Đánh giá DR/backups và cập nhật inventory/documentation.

### Mẫu phiếu thay đổi vận hành

```text
Change: Replace rabbit@a2 with rabbit@c2
Target queue: /lab.orders.ha
Current group: a1 (AZ-A), a2 (AZ-A), b1 (AZ-B)
Target group:  a1 (AZ-A), b1 (AZ-B), c2 (AZ-C)
Current quorum: 2/3
Temporary 4-member quorum: 3/4
Abort if: any member unhealthy, disk alarm, replication failure,
          confirm latency/error above runbook threshold
Actions: validate -> add_member -> wait healthy -> delete_member
         -> validate placement -> publish/consume test
Rollback: stop mutation; evaluate membership/health at checkpoint,
          restore known-good state with operator review
```

Ngưỡng latency/error trong mẫu phải được điền bằng số liệu baseline/SLO của **chính hệ thống**, không chép một con số cố định không có căn cứ.

## 17. Bài thực hành tự kiểm chứng

### A. Đếm phiếu theo failure domain

1. Với N=3 member, lập bảng cho `3/0/0`, `2/1/0` và `1/1/1` qua AZ-A/B/C.
2. Tính majority và số member còn sau khi mất **mỗi AZ**.
3. Đánh dấu layout nào đạt yêu cầu “sống sót sau mất bất kỳ một AZ”.
4. Làm lại với N=5 và các layout `3/2/0`, `2/2/1`.
5. Giải thích vì sao queue 5 member trên 3 AZ có thể chịu mất một AZ nếu phân bố 2/2/1, nhưng có chi phí replication cao hơn queue ba member.

### B. Kiểm tra placement queue thực tế

1. Tạo cluster lab nhiều hơn ba RabbitMQ node, phân bổ nhiều node trong một AZ.
2. Chạy ví dụ Java `QuorumPlacementLab` với `x-quorum-initial-group-size=3`.
3. Ghi lại `rabbitmq-queues quorum_status`, ánh xạ từng member tới AZ inventory.
4. Chứng minh **không phải queue nào cũng tự 1/1/1** nếu cluster dùng placement mặc định và topology nhiều node/AZ.
5. Tính lại fault budget theo domain được quan sát, không dùng giả định.

### C. Kiểm chứng RabbitMQ 4.4 AZ-aware member placement

1. Dùng lab RabbitMQ **4.4 trở lên**, cấu hình `node_tags.az` khác nhau trên node AZ-A/B/C.
2. Áp policy `member-placement-tag=az` cho prefix queue lab hoặc `quorum_queue.member_placement_tag=az`.
3. Declare **queue mới** ba member; đọc `quorum_status`, kiểm tra cột AZ và số member mỗi zone.
4. Tạo thêm nhiều queue để kiểm tra việc trải member **trong mỗi AZ**.
5. Xóa tag của một node **chỉ trên cluster thử nghiệm** theo quy trình thay đổi cấu hình, tái tạo queue test mới và quan sát fallback/warnings nếu không đủ tag. Đừng làm điều này giữa giờ production.

### D. Điều chỉnh membership có kiểm soát

1. Tạo Q ba member bố trí 2/1/0 qua AZ-A/B/C trong lab (có thể dùng placement thủ công khi version cho phép).
2. Đọc `quorum_status` và giải thích vì sao mất AZ-A sẽ làm Q unavailable.
3. Thêm member trên node AZ-C, **chờ member bắt kịp**, kiểm tra tạm thời có bốn member.
4. Xóa một member dư ở AZ-A, xác minh Q còn 1/1/1.
5. Chạy `rabbitmq-queues rebalance quorum` và kiểm tra **chỉ leader** có thể thay đổi, membership đã được giữ nguyên.

### E. Fault injection một node và hai node

1. Publish một batch message có `messageId` và ghi nhận publisher confirms.
2. Dừng follower, chờ queue hoạt động, publish thêm và xác nhận các ID đã confirm còn đọc được.
3. Khôi phục follower; sau khi healthy, dừng leader, quan sát election và thời gian hồi phục ở phía publisher.
4. Khôi phục tất cả, sau đó trên lab cô lập dừng hai member; xác nhận chỉ còn 1/3 không có quorum.
5. Khôi phục node, so sánh trước/sau: leader, member health, confirmed messages, duplicate/redelivery và latency.

**Tiêu chí đạt:** Có bảng placement của từng queue, biết chính xác member nào ở AZ nào, chứng minh mất một AZ vẫn còn quorum với layout phù hợp và hiểu rõ giới hạn khi mất đa số. Các kết quả đo phải dựa trên publisher confirms/consumer assertions, không chỉ “broker process Running”.

## 18. Câu hỏi tự kiểm tra

1. Failure domain khác RabbitMQ node ở điểm nào? Ba node trên cùng host có phải ba domain độc lập không?
2. Quorum queue ba member cần bao nhiêu member online để hoạt động?
3. Cluster có bảy node nhưng queue chỉ có ba member thì queue chịu được mất tối đa bao nhiêu member?
4. Vì sao bố trí `2/1` trên hai AZ không chịu được mất bất kỳ một AZ?
5. Bố trí năm member `2/2/1` có thể chịu mất toàn bộ một AZ không? Vì sao?
6. Thêm node mới vào cluster có khiến member của queue cũ tự động chuyển sang node đó không?
7. RabbitMQ trước 4.4 có tự nhận biết AZ khi chọn member ban đầu không?
8. Với RabbitMQ 4.4, `node_tags.az` và `member-placement-tag` có vai trò gì khác nhau?
9. `x-member-placement-tag="az"` là **tên AZ** hay **tên node tag key**?
10. Điều gì xảy ra nếu không có node nào mang tag key cần thiết?
11. Vì sao `queue-leader-locator=balanced` không bảo đảm mỗi AZ có một member?
12. `rabbitmq-queues rebalance quorum` có chuyển các member sang node/AZ khác không?
13. Khi sửa layout 2/1/0 thành 1/1/1, vì sao thường cần add member mới trước khi delete member cũ?
14. Trong giai đoạn 4 member tạm thời, cần bao nhiêu phiếu để hoạt động?
15. CMR có tự thay mọi member bị lỗi sau vài giây không?
16. Vì sao pod anti-affinity và RabbitMQ AZ-aware member placement cần được kiểm tra **cả hai**?
17. Tại sao dùng chung data directory giữa hai RabbitMQ node là sai?
18. Khi mất leader nhưng còn 2/3, producer/consumer có thể thấy hiện tượng gì?
19. Publisher confirm chứng minh điều gì và không chứng minh điều gì?
20. Khi mất vĩnh viễn 2/3 member, vì sao không nên force recreate queue khi chưa điều tra dữ liệu?
21. Muốn bảo vệ trước **mất hai AZ đồng thời**, công thức đếm quorum cần kiểm tra điều gì khác?
22. Vì sao một cluster chạy xuyên nhiều region không tự trở thành phương án DR tối ưu?

## Tài liệu tham khảo

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): Raft, member placement, group size, AZ-aware placement từ RabbitMQ 4.4, CMR, availability và data safety.
- [RabbitMQ — rabbitmq-queues Manual](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, `add_member`, `delete_member`, `grow`, `shrink`, `rebalance`.
- [RabbitMQ — Clustering and Network Partitions](https://www.rabbitmq.com/docs/partitions): majority side, leader election, partition handling.
- [RabbitMQ — Production Deployment Guidelines](https://www.rabbitmq.com/docs/production-checklist): cluster sizing, node count, disk/network/placement, data directory isolation.
- [RabbitMQ — Cluster Formation and Peer Discovery](https://www.rabbitmq.com/docs/cluster-formation): cluster join, node startup, Kubernetes peer discovery.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): replica hosting semantics, classic vs quorum queue và stream differences.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher confirms, message persistence, consumer ack/redelivery.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirms, reconnection và tránh mất sự kiện khi retry.
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/): trải pod theo zone/hostname.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): pod affinity/anti-affinity.
- [Kubernetes — Pod Disruption Budgets](https://kubernetes.io/docs/tasks/run-application/configure-pdb/): hạn chế voluntary disruptions.

**Ghi nhớ:** Độ sẵn sàng của quorum queue được quyết định bởi **đa số member của từng queue vẫn hoạt động và liên lạc được**, không phải số node toàn cluster. Đặt replica ở những **miền sự cố thực sự độc lập**, kiểm tra bằng AZ-aware placement từ RabbitMQ 4.4 hoặc quản trị member tường minh, và đo đúng hành vi publisher/consumer trong lúc sự cố. **Leader balancing, cluster expansion và Kubernetes pod spreading không tự thay thế việc xác minh quorum member placement**.
