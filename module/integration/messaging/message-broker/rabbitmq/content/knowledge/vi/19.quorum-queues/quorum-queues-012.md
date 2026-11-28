# Kiểm chứng độ an toàn qua thử nghiệm dừng node có kiểm soát

Một hệ thống RabbitMQ dùng **quorum queue** thường được kỳ vọng tiếp tục hoạt động khi một node mất kết nối hoặc dừng đột ngột. Nhưng câu “queue có ba replica nên không mất message” chỉ là một giả thuyết vận hành cho tới khi đội ngũ **thử dừng đúng node, đo kết quả và đối soát dữ liệu**. Quorum queue sử dụng Raft để nhân bản những thay đổi đã commit theo đa số thành viên, song publisher vẫn có thể mất confirm, consumer vẫn có thể bị giao lại message và nghiệp vụ vẫn có thể tạo tác dụng phụ trùng nếu ứng dụng xử lý chưa đúng.

Ví dụ: ba node `rmq-a`, `rmq-b`, `rmq-c` có một quorum queue `qa.orders.qq` với leader trên A. Producer gửi 1.000 sự kiện đơn hàng có `eventId` duy nhất; consumer ghi một bản vào cơ sở dữ liệu. Đúng lúc producer gửi sự kiện thứ 600, operator tắt node A. Sau khi B/C bầu leader mới, hệ thống nhận lại kết nối và tiêu thụ tiếp. **Kết luận “an toàn” không được dựa vào việc RabbitMQ dashboard đã xanh trở lại**: phải trả lời sự kiện thứ 600 đã được confirm hay chưa, có bản trùng khi publish lại không, cả 1.000 `eventId` có kết quả cuối phù hợp không và bao nhiêu tác dụng phụ nghiệp vụ thực sự được commit.

Bài thuộc chương **Quorum queue** của module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, phục vụ mục tiêu xây dựng hệ thống nhắn tin bất đồng bộ với RabbitMQ, exchange, queue, binding và routing; sử dụng Java Client hoặc Spring AMQP, publisher confirms, consumer acknowledgements, retry, dead-letter, giới hạn tải, bảo mật và vận hành cụm. Chủ đề tập trung vào **thiết kế và thực hiện fault-injection trong lab có kiểm soát**, đánh giá độ an toàn bằng bằng chứng có thể đối chiếu, và xây runbook giúp đội vận hành không gây thêm mất quorum.

> **Giới hạn an toàn:** tất cả ví dụ dừng node, cô lập mạng, xóa volume hoặc thử thiếu quorum trong bài chỉ dành cho **môi trường thử nghiệm độc lập** có dữ liệu synthetic, được cấp phép và có kế hoạch khôi phục. Không chạy lệnh fault-injection trên production hoặc cluster dùng chung. Trên production chỉ thực hiện maintenance theo quy trình phê duyệt, kiểm tra quorum-critical, backup và SLO.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **RabbitMQ cluster node**, **quorum queue member**, **leader**, **follower**, **quorum majority**, **publisher confirm** và **consumer acknowledgement**.
2. Tính failure budget cho nhóm 1, 3 và 5 members; xác định khi nào dừng một node còn an toàn và khi nào làm queue mất majority.
3. Lập kế hoạch thử nghiệm gồm **preflight, baseline, fault injection, quan sát, recovery, reconciliation và cleanup**.
4. Soạn một **sổ theo dõi sự kiện (`eventId`)** để chứng minh message không bị mất nghiệp vụ và side effect không bị nhân đôi, bất kể số lần giao lại.
5. Thử dừng **follower** riêng với **leader**; phân tích khác biệt giữa graceful stop/maintenance drain và node crash.
6. Thử một tình huống **mất majority** trên lab và giải thích vì sao cluster không chấp nhận publish/ACK an toàn khi chỉ còn minority.
7. Phân loại kết quả gửi **ACK, NACK, RETURNED, UNKNOWN**, sử dụng outbox và idempotency để xử lý cửa sổ confirm mất.
8. Kiểm tra consumer **ACK sau DB commit**, redelivery, duplicate và nhu cầu sequence gate khi nghiệp vụ yêu cầu thứ tự.
9. Sử dụng RabbitMQ CLI/Management, ví dụ Java Client và Spring AMQP, bảng tiêu chí PASS/FAIL và runbook khi kết quả không như dự kiến.

## 2. Định nghĩa “an toàn” trước khi đo

Một thử nghiệm HA có ít nhất **bốn chiều đánh giá khác nhau**:

| Chiều đánh giá | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Safety của Raft** | Có mất dữ liệu đã committed hoặc xuất hiện hai lịch sử committed xung đột sau failover không? | Quorum membership/leader, confirm ledger, đối soát event IDs |
| **Durability của message** | Khi mất tối đa số thành viên còn cho phép, những message đã được xác nhận có thể tiếp tục được khôi phục/đọc không? | Đã nhận publisher confirm, queue/consumer outcome, retention/TTL, không purge |
| **Availability/RTO** | Queue ngừng nhận/giao bao lâu và tự phục hồi khi nào? | Dòng thời gian failover, publisher/consumer reconnect, SLO |
| **Business correctness** | Mỗi event có đúng trạng thái cuối, không mất tác vụ và không nhân đôi side effect không? | Producer outbox + processed-event DB + business transaction audit |

**Quorum queue không hứa exactly-once delivery.** Nó cung cấp replication/consensus cho queue; một publisher chưa nhận ACK có thể gửi lại một event đã được broker nhận, và một consumer mất ACK có thể xử lý lại delivery đã commit vào DB. Nếu ứng dụng không chống trùng, kết quả nghiệp vụ có thể sai dù Raft hoàn toàn đúng.

### Hợp đồng kiểm chứng gợi ý

Trước khi thử, ghi rõ:

- **Nguồn sự thật producer:** tất cả event IDs đã commit vào database/outbox trước hoặc trong test.
- **Publisher success:** một attempt đã nhận confirm ACK **và không bị basic.return** khi `mandatory=true`.
- **Publisher UNKNOWN:** timeout, connection/channel close hoặc confirm bị mất; **không** đồng nghĩa message chắc chắn chưa được broker nhận.
- **Consumer completion:** transaction nghiệp vụ hoặc processed-event marker đã commit, không chỉ việc listener in log “received”.
- **Message kết thúc lỗi:** nếu cố tình có event không xử lý được, phải được **quarantine/DLQ có kiểm chứng** và đưa vào đối soát riêng.
- **Giới hạn sai lệch:** 0 event IDs mất không giải thích được, 0 side effect trùng, 0 thao tác commit vượt sequence hợp lệ; thời gian khôi phục và latency theo SLO của lab.

Một hệ thống có thể **đạt safety nhưng không đạt availability** (ví dụ thiếu majority khiến queue tạm dừng), hoặc **khôi phục availability nhưng không đạt business correctness** (listener tạo hai hóa đơn do redelivery). Không gộp các kết luận này thành một chữ “PASS” chung.

## 3. Kiểm tra quorum trước khi chọn node để dừng

Mỗi quorum queue có một tập thành viên Raft riêng. Với `N` thành viên:

\[
\operatorname{majority}(N)=\left\lfloor\frac{N}{2}\right\rfloor+1
\]

\[
\operatorname{maxUnavailable}(N)
=N-\operatorname{majority}(N)
\]

| Số members *của queue* | Majority cần | Số members có thể dừng mà vẫn còn majority |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 3 | 2 | 1 |
| 4 | 3 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

Một cluster RabbitMQ có 5 node **không có nghĩa mọi quorum queue có 5 members**. Một queue có thể chỉ có members ở A/B/C; D/E là cluster nodes nhưng **không được bỏ phiếu** khi bầu leader cho queue đó.

### Phép tính preflight cho một node mục tiêu

Với mỗi queue Q có member trên node dự kiến dừng:

```text
members(Q)          = {A,B,C}
reachableOnline(Q)  = {A,B,C}
candidateStopNode   = A
afterStopOnline(Q)  = {B,C}
majority(Q)         = 2

Nếu count(afterStopOnline) >= majority(Q):
    Thử nghiệm có thể giữ quorum (chưa xét disk/network/resource).
Ngược lại:
    Dừng node sẽ khiến Q thiếu majority; KHÔNG thử theo kế hoạch
    "một node mất nhưng queue vẫn HA".
```

Chú ý **online** phải hiểu là các Raft members **thật sự liên lạc/hoạt động**, không chỉ OS process của node còn chạy. Một network partition có thể tách majority/minority dù cả ba container đều còn trạng thái Running.

### Ví dụ topology minh họa

```mermaid
flowchart TB
    SOURCE[("Producer outbox / event IDs")] --> EX["qa.events exchange"]
    EX --> Q[("qa.orders.qq / quorum 3 members")]
    subgraph CLUSTER["RabbitMQ cluster lab"]
        A["Node A / queue leader"]
        B["Node B / follower"]
        C["Node C / follower"]
        A <-->|"Raft log"| B
        A <-->|"Raft log"| C
    end
    Q -.-> A
    Q -.-> B
    Q -.-> C
    Q --> CON["Consumer manual ACK"]
    CON --> DB[("Business DB + processed-event ledger")]
    DB --> AUDIT["Reconciliation: expected IDs vs applied IDs"]
    SOURCE --> AUDIT
```

Sơ đồ là hai lớp logic: một queue được **nhân bản trên A/B/C**, không phải có thêm một instance queue độc lập nằm bên ngoài cluster. Đường dữ liệu producer và consumer vẫn có thể đi qua node không giữ leader; RabbitMQ định tuyến operations nội bộ tới queue leader.

## 4. Kế hoạch thử nghiệm có thể lặp lại

Hãy viết **test manifest** trước khi bật bất kỳ công cụ gây lỗi nào:

| Trường | Ví dụ lab | Lý do |
| --- | --- | --- |
| Môi trường | `rmq-quorum-chaos-lab` | Không nhầm production |
| RabbitMQ release | Bản patch được pin, ghi nhận runtime | Đối chiếu CLI/semantics |
| Node names | `rabbit@rmq-a`, `rabbit@rmq-b`, `rabbit@rmq-c` | Dừng đúng node |
| Vhost | `/qa-quorum` | Cô lập dữ liệu test |
| Queue | `qa.orders.qq`, type quorum, group size 3 | Khóa đối tượng fault-injection |
| Exchange/routing | `qa.events` / `orders.created` | Xác minh routing không mất |
| Publisher | Java Client hoặc Spring AMQP, confirms+returns | Bằng chứng accept |
| Consumer | Manual ACK sau DB commit | Bằng chứng xử lý |
| Event cohort | `runId` + 1.000 event IDs | Đối soát không phụ thuộc queue depth |
| Fault target | Node đang leader/follower xác định **ngay trước injection** | Không chọn nhầm vai trò |
| Fault mode | Graceful stop / abrupt crash / network partition | Phân biệt cơ chế |
| Stop condition | Không có majority, confirm latency vượt ngưỡng, log/data bất thường | Dừng thử trước khi thiệt hại lan rộng |
| Recovery owner | Người có quyền khôi phục node và kiểm tra Raft status | Trách nhiệm rõ |
| Allowed recovery | Restart **đúng** node đã dừng, restore connectivity | Không reset/delete queue để được màu xanh |
| Observation window | Từ baseline đến sau khi outbox và consumer drain | Không kết luận quá sớm |

### Đặt các tiêu chí chấp nhận trước khi chạy

Ví dụ minh họa cho một lab, **không phải SLO chung của RabbitMQ**:

| Tiêu chí | Mục tiêu thí nghiệm |
| --- | --- |
| 1.000 event IDs unique đã commit producer | Đúng 1.000 ID trong source |
| Lost business obligations | **0** sau khi phục hồi/đối soát |
| Duplicate business side effects | **0** dù có duplicate deliveries |
| Publisher unknown events | Có thể >0 trong lỗi; **tất cả phải được giải quyết** |
| Queue còn majority trong thử lỗi 1 node | **Có** |
| Queue không commit tiếp khi minority trong thử riêng | **Đúng** |
| RTO từ lúc gây lỗi tới lúc nghiệp vụ xử lý lại | Theo ngưỡng lab đã công bố trước |
| Không có thao tác phá hủy dữ liệu thật | **Bắt buộc** |

**Không kiểm thử mất quorum bằng cách dừng hai nodes trên production.** Bài có một kịch bản minority để học Raft, nhưng chỉ dành cho cluster lab mà người thực hiện có quyền dừng và khôi phục toàn bộ.

## 5. Các thời điểm và dữ liệu phải ghi lại

Một **test run** nên có `runId` duy nhất và các mốc:

```text
T0   Baseline healthy: leader/members, connection count, queue depth
T1   Begin publisher cohort (durable outbox)
T2   Start/observe consumer processing
T3   Fault injected: stop one follower or leader
T4   Failure detected / first confirms UNKNOWN
T5   New leader elected (nếu cần, còn majority)
T6   Producer and consumer reconnect or recover
T7   Source publishers finish confirming/reconciling all event IDs
T8   Consumer DB reaches terminal outcome for all expected event IDs
T9   Stopped node restored and followers catch up
T10  Evidence collected; cleanup isolated lab resources
```

Nếu `T4` và `T5` khó đo chính xác, ghi **quan sát từ log/metrics kèm clock và sai số**, không bịa mốc bầu cử chuẩn. Với T3/T5 ở hai máy khác nhau, **đồng bộ đồng hồ/NTP** để so sánh timestamp; đồng hồ lệch có thể làm một election “đi ngược thời gian” trên dashboard.

### Nhìn từ hai bên publisher và consumer

```mermaid
sequenceDiagram
    participant O as Producer outbox
    participant A as Queue leader A
    participant B as Follower B
    participant C as Follower C
    participant S as Idempotent subscriber
    O->>A: Publish E600, mandatory + confirms
    A->>B: Append/replicate E600
    Note over A: Operator dừng A khi confirm chưa tới client
    A--xO: Confirm có thể bị mất
    Note over B,C: B+C còn 2/3, bầu leader mới
    O->>B: Retry E600 cùng eventId (attempt mới)
    B->>C: Raft append/replicate
    B-->>O: Publisher confirm ACK
    B->>S: Deliver E600 / có thể gặp bản trùng
    S->>S: DB commit nếu chưa xử lý eventId
    S-->>B: Consumer basic.ack sau commit
```

Không thể khẳng định E600 lần đầu **chắc chắn đã được commit** hoặc **chắc chắn không commit** khi chưa có confirm; đây chính là trạng thái **UNKNOWN**. Kể cả khi producer retry thành công, downstream vẫn phải chống trùng theo `eventId`.

## 6. Chuẩn bị môi trường thử nghiệm và chứng cứ baseline

Bài dùng giả định **một cluster lab đã được provision** bằng RabbitMQ Cluster Operator, VM hoặc các container có persistent volumes riêng. Quá trình tạo/join cluster, thiết lập Erlang cookie, DNS, credentials, TLS và admin rights phải theo quy trình môi trường cụ thể; **không tự ghép ba broker đang chạy độc lập thành cluster chỉ bằng cách cho cùng queue name**.

### Yêu cầu tối thiểu

| Thành phần | Yêu cầu của bài lab |
| --- | --- |
| RabbitMQ | Ba nodes healthy trong **cùng cluster**; version/release ghi vào manifest |
| Failure domains | Nodes có volumes riêng, tránh cùng một tiến trình/volume |
| Queue | Type quorum, **3 members thật**, có leader online |
| Publisher | Có địa chỉ thay thế khi một node mất; confirms, returns, persistent message |
| Consumer | Manual ACK **sau** transaction, ID dedup |
| Sổ nguồn | Database/outbox chứa danh sách event IDs cần phát |
| Sổ đích | Database độc lập hoặc schema ứng dụng có unique key theo eventId |
| Điều khiển lỗi | Quyền dừng/khởi động lại **node lab**, không dùng node production |
| Giám sát | RabbitMQ CLI/Management, logs, producer/consumer metrics |
| Recovery | Snapshot/backup lab, owner, quyền restart, xác nhận có thể đưa node trở lại |

Nếu đặt toàn bộ ba containers trên một **host laptop** và cùng một disk, lab chỉ chứng minh **một RabbitMQ process/container bị dừng**, **không chứng minh chịu được mất cả host, storage zone hay availability zone**. Phải ghi giới hạn đó trong báo cáo.

### RabbitMQ CLI preflight — chỉ đọc

```bash
# Chạy trong một node lab hoặc qua công cụ RabbitMQ CLI kết nối
# tới đúng node lab; thay vhost/queue/node name theo môi trường.
rabbitmqctl cluster_status
rabbitmq-diagnostics status

# Kiểm tra type, members, leader và số replicas online.
rabbitmq-queues quorum_status --vhost /qa-quorum "qa.orders.qq"
rabbitmqctl list_queues -p /qa-quorum \
  name type leader members online \
  messages_ready messages_unacknowledged

# Xác định việc dừng node đang chạy lệnh có làm một quorum
# queue/stream nào mất majority không.
rabbitmq-diagnostics check_if_node_is_quorum_critical
```

Một số phiên bản RabbitMQ có khác biệt ở tùy chọn `--vhost`, cột `leader/members/online` hoặc cách hiển thị thành viên. Đọc `rabbitmq-queues help quorum_status` và `rabbitmqctl help list_queues` **trên bản broker đang chạy** nếu CLI báo lỗi; không suy “queue khỏe” từ lệnh fail. Các lệnh trên chỉ đọc, không làm dừng node.

**Quorum-critical check phải chạy cho node mà định dừng.** Chạy trên node A nhưng rồi dừng node C không phải một preflight hợp lệ cho C.

### Trước mỗi fault injection

1. Xác nhận **đây là lab độc lập**, đang dùng đúng cluster/context, tenant/vhost và chỉ có synthetic data.
2. Xác nhận danh sách các quorum queues bị ảnh hưởng; một node chứa **nhiều queues** với membership khác nhau.
3. Đọc `quorum_status` **ngay trước khi dừng**: leader có thể đã chuyển kể từ lần đo trước.
4. Với từng queue, tính `onlineMembersAfterStop` và `majority`; không chỉ đếm nodes trên cluster.
5. Đảm bảo không có node đang down, minority partition, lagging replica không thể catch-up hay resource alarm nguy hiểm.
6. Chốt cohort `runId`, total expected event IDs, baseline DB snapshots/checksums và producer attempt logs.
7. Cấu hình stop condition và giới hạn thời gian thử nghiệm; người trực có cách rollback/restart ngay.
8. Kiểm tra client không chỉ kết nối cứng một node; đảm bảo hệ thống có khả năng reconnect nhưng không bật retry nóng vô hạn.

### Xác minh không test nhầm production

Trong ví dụ dùng Docker, tên containers có thể là `lab-rmq-a`, `lab-rmq-b`, `lab-rmq-c`. **Không bao giờ** thay bằng biến môi trường production lấy từ một script chung mà không in lại cụ thể trước khi thao tác. Lệnh dừng node trong bài được đặt ở phần **fault injection lab-only**, không xuất hiện trong các bước production maintenance.

## 7. Khai báo topology thử nghiệm

Trên một cluster lab **đã có đủ ba nodes**:

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;

import java.util.Map;

public final class QuorumSafetyLabTopology {
    public static void declare(Channel ch) throws java.io.IOException {
        ch.exchangeDeclare(
                "qa.events", BuiltinExchangeType.DIRECT, true);
        ch.exchangeDeclare(
                "qa.dead", BuiltinExchangeType.DIRECT, true);

        ch.queueDeclare("qa.dead.qq", true, false, false,
                Map.of("x-queue-type", "quorum"));
        ch.queueBind("qa.dead.qq", "qa.dead", "failed");

        ch.queueDeclare("qa.orders.qq", true, false, false,
                Map.of(
                        "x-queue-type", "quorum",
                        "x-quorum-initial-group-size", 3,
                        "x-dead-letter-exchange", "qa.dead",
                        "x-dead-letter-routing-key", "failed"));
        ch.queueBind(
                "qa.orders.qq", "qa.events", "orders.created");
    }
}
```

**Lưu ý:**

- `durable=true`, `x-queue-type=quorum` và initial group size chỉ có ý nghĩa khi **khai báo queue mới**. Nếu queue đã tồn tại kiểu classic, redeclare không đổi kiểu; có thể đóng channel với `PRECONDITION_FAILED`.
- `x-quorum-initial-group-size=3` không chứng minh group thực sự đủ ba replicas nếu cluster chưa đủ nodes vào lúc tạo. Luôn xem `quorum_status`.
- Cấu hình DLX ở đây giúp thử một số nhánh negative ACK; **default dead-lettering có thể là at-most-once**, không được xem nó là bảo đảm tất cả rejected messages đã tới `qa.dead.qq`. Bài kiểm thử an toàn của queue chính nên gửi **payload hợp lệ và tránh TTL/overflow/delete/purge** để không trộn lẫn nguyên nhân mất do chính sách.
- Với production cần đánh giá [at-least-once dead-lettering trên quorum](https://www.rabbitmq.com/docs/quorum-queues) và các điều kiện `dead-letter-strategy`/`overflow`/target queue. Không bật policy chưa hiểu vào môi trường đang vận hành.
- Queue `qa.dead.qq` có group size và placement riêng; nếu quan tâm DLQ survival, kiểm tra **cả DLQ membership**, không chỉ work queue.

### Không dùng queue depth làm nguồn sự thật

Queue có thể có `messages_ready=0` trong khi:

- Consumer đã xử lý và ACK toàn bộ hợp lệ.
- Consumer đã nhận rồi giữ nhiều message **unacknowledged**.
- Message bị TTL expire, dead-letter/drop, purge hoặc delete ngoài hợp đồng.
- Một event UNKNOWN đã được producer gửi nhưng chưa ghi nhận.
- Consumer đang replay/ack nhanh khiến ready biến động giữa hai lần scrape.

Vì vậy chỉ số đúng cần được suy từ **ID ledger và business transactions**.

## 8. Thiết kế sổ đối soát trước khi gây lỗi

Đối soát bằng IDs phải độc lập với số messages vật lý vì **at-least-once** có thể tạo duplicates:

```text
P = tập các (runId, eventId) đã COMMIT vào source outbox
A = tập eventIds có ít nhất một publish attempt confirmed + routed
U = tập eventIds có attempt UNKNOWN chưa giải quyết
B = tập eventIds đã commit business effect ở subscriber DB
Q = tập eventIds được quarantine bền vững có owner/khả năng replay

Yêu cầu khi kết thúc và hệ thống đã drain:
  Mọi eventId thuộc P phải thuộc B hoặc Q (theo hợp đồng lab).
  Số business side effects cho mỗi (subscriber,eventId) <= 1.
  Không eventId nào bị đánh dấu CONFIRMED chỉ vì timeout/UNKNOWN.
  Không eventId nào mất khỏi P vì producer process đã crash.
```

Lưu ý `A` không phải tập tuyệt đối hoàn chỉnh trong failure: một message có thể **đã được committed trên quorum queue** nhưng publisher không nhận confirm. Sau retry nó có thể xuất hiện trong `B` dù attempt đầu vẫn thuộc UNKNOWN. **Không dùng `P - A` làm bằng chứng trực tiếp đã mất message**.

### PostgreSQL schema cho lab

```sql
CREATE TABLE lab_source_events (
    run_id         UUID NOT NULL,
    event_id       UUID NOT NULL,
    payload_hash   TEXT NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    publish_state  TEXT NOT NULL DEFAULT 'PENDING',
    PRIMARY KEY (run_id, event_id)
);

CREATE TABLE lab_publish_attempts (
    attempt_id       UUID PRIMARY KEY,
    run_id           UUID NOT NULL,
    event_id         UUID NOT NULL,
    attempt_number   INTEGER NOT NULL,
    result           TEXT NOT NULL, -- ACK, NACK, RETURNED, UNKNOWN
    started_at       TIMESTAMPTZ NOT NULL,
    completed_at     TIMESTAMPTZ,
    node_endpoint    TEXT,
    error_class      TEXT,
    UNIQUE (run_id, event_id, attempt_number)
);

CREATE TABLE lab_processed_events (
    subscriber       TEXT NOT NULL,
    run_id           UUID NOT NULL,
    event_id         UUID NOT NULL,
    payload_hash     TEXT NOT NULL,
    processed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, run_id, event_id)
);

CREATE TABLE lab_business_effects (
    subscriber       TEXT NOT NULL,
    run_id           UUID NOT NULL,
    event_id         UUID NOT NULL,
    effect_counter   INTEGER NOT NULL,
    committed_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subscriber, run_id, event_id)
);
```

Schema là ví dụ **cho môi trường PostgreSQL thử nghiệm**, không phải mô hình thanh toán production. `payload_hash` có thể dùng SHA-256 của nội dung JSON canonicalized/bytes gốc; định nghĩa hash phải ổn định xuyên producer và consumer. Không lưu tokens hoặc dữ liệu nhạy cảm trong test.

**Quan trọng:** số sự kiện được xử lý trong một trường hợp lỗi (ví dụ 1.000) phải được **commit nguồn trước** hoặc đồng thời với event outbox trong cùng transaction. Nếu process producer crash trước khi ghi nguồn, event ấy không thuộc tập `P` nên không thể kết luận hệ thống đã làm mất nghĩa vụ đã commit.

### SQL truy tìm event ID chưa xử lý

```sql
-- :run_id được bind qua JDBC/prepared statement (không nối chuỗi).
SELECT src.event_id, src.publish_state, src.created_at
FROM lab_source_events AS src
LEFT JOIN lab_processed_events AS dst
  ON dst.run_id = src.run_id
 AND dst.event_id = src.event_id
 AND dst.subscriber = 'order-projection'
WHERE src.run_id = :run_id
  AND dst.event_id IS NULL
ORDER BY src.created_at, src.event_id;
```

Kết quả query trống **sau khi consumer đã drain** và không có quarantine có thể là bằng chứng tốt cho cohort ấy. Nếu kết quả còn 10 IDs trong khi queue đang thiếu quorum, đó là **work chưa hoàn tất**, không phải bằng chứng đã mất dữ liệu. Chỉ kết luận mất sau khi kiểm tra source/outbox, pending retry/DLQ, queue lifecycle, logs, retention và khoảng thời gian recovery.

### SQL kiểm tra số lần tác dụng phụ

```sql
-- Với bảng lab_business_effects thiết kế PRIMARY KEY (subscriber,runId,eventId),
-- mỗi event có tối đa một bản ghi, nhưng hãy kiểm chứng counter không tăng trùng.
SELECT event_id, effect_counter
FROM lab_business_effects
WHERE run_id = :run_id
  AND subscriber = 'order-projection'
  AND effect_counter <> 1;

SELECT count(*) AS expected
FROM lab_source_events
WHERE run_id = :run_id;

SELECT count(*) AS applied
FROM lab_processed_events
WHERE run_id = :run_id
  AND subscriber = 'order-projection';
```

**Bảng không tự ngăn lỗi side effect bên ngoài database** (gửi email/charge payment). Nếu cần kiểm chứng external API, dùng một **fake downstream có idempotency key** và sổ nhận riêng; không dùng dịch vụ thanh toán/sms thật trong fault-injection.

## 9. Ma trận kịch bản cần chạy riêng biệt

| Test | Can thiệp | Majority queue Q=3 | Kỳ vọng ở RabbitMQ | Kỳ vọng ở ứng dụng |
| --- | --- | --- | --- | --- |
| T0 | Không can thiệp | 3/3 | Baseline ổn định | Cohort xử lý hết, không trùng |
| T1 | **Graceful stop follower** | 2/3 | Leader giữ nguyên, queue tiếp tục | Publisher confirms, consumer progress |
| T2 | **Graceful stop leader** | 2/3 | Raft election/leader transfer; có thể gián đoạn ngắn | Retry UNKNOWN, reconnect, idempotency |
| T3 | **Abrupt leader process crash** (lab) | 2/3 | Election/catch-up; timing khác graceful stop | Sổ publish UNKNOWN, không mất nghĩa vụ |
| T4 | **Client-connected node down**, queue leader ở node khác | 2/3 | Queue có thể vẫn healthy | TCP recovery cần kiểm chứng |
| T5 | **Second member down** (lab riêng) | 1/3 | Không có majority; không thể tiếp tục commit | Outbox giữ pending, không ACK mù |
| T6 | **Partition 2+1** (lab riêng) | Phía 2 có quorum | Majority có thể bầu leader; minority không thể commit | Reconnect tới đường hợp lệ, đối soát |
| T7 | **Restore follower** | 3/3 sau catch-up | Replica đồng bộ lại | Có thể kết thúc maintenance window |
| T8 | **Kill consumer sau DB commit, trước ACK** | Queue còn quorum | Delivery có thể redeliver | Business side effect vẫn một lần |

**T1–T8 là các lần chạy độc lập hoặc có reset/khôi phục đầy đủ trước lần kế tiếp**, không phải một chuỗi liên tục dừng càng nhiều node càng tốt. Không gây lỗi mới khi queue đang degraded từ lần trước.

## 10. T1 — Dừng một follower có kiểm soát

**Giả thiết ngay trước test:** queue `qa.orders.qq` có members A/B/C đều online, leader A, followers B/C. Operator chọn **C là follower** sau khi đọc `quorum_status`, **không chọn cố định theo tên máy**.

### Trước khi dừng

1. Kiểm tra C có phải member của những queues quan trọng khác không; một node là follower của Q nhưng có thể là **leader của một queue khác**.
2. Kiểm tra dừng C có giữ majority cho **tất cả quorum queues trong scope** không.
3. Chạy đợt baseline 100 synthetic messages để ghi confirm p95/p99 và consumer completion.
4. Bắt đầu cohort 1.000 events, giữ persistent outbox để tiến trình có thể retry.
5. Đảm bảo **không có test khác đang dừng A/B** cùng lúc.

### Dừng C — chỉ trên container lab độc lập

```bash
# Chỉ khi đã xác minh container này là C-FOLLOWER của queue test.
# Không áp dụng command cho bất kỳ node production nào.
docker stop --time=20 lab-rmq-c

# Quan sát leader, followers, online members từ node còn sống:
docker exec lab-rmq-a rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq
docker exec lab-rmq-a rabbitmqctl cluster_status
```

`docker stop` gửi tín hiệu để ứng dụng/container **dừng có thời gian grace**, không phải mô phỏng một disk loss. Nếu broker được chạy bằng Systemd/Kubernetes/operator thay vì Docker, cần dùng API maintenance tương ứng của **lab**, không copy lệnh Docker vào production.

### Kết quả cần quan sát

- A vẫn có thể là leader; **không cần election mới chỉ vì follower C mất**.
- A+B=2/3 có majority, producer vẫn có thể nhận confirm nếu queue/broker đủ khỏe.
- Queue mất một phần dự phòng; một lỗi tiếp theo ở A hoặc B sẽ làm mất quorum.
- Nếu publisher/consumer ban đầu kết nối đến C, họ **vẫn mất TCP connection** và phải reconnect dù queue leader ở A khỏe.
- Throughput/latency có thể thay đổi do replication/flow control; không mặc nhiên nhanh hơn khi ít replicas online.

### Khôi phục và kiểm chứng

```bash
# Trên cluster lab, khởi động lại đúng node đã dừng.
docker start lab-rmq-c

# Khi node đã thực sự join lại:
docker exec lab-rmq-a rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq
docker exec lab-rmq-a rabbitmqctl cluster_status
```

**Không kết thúc test chỉ vì container đã Running.** Phải xác nhận C online trong **queue membership** và đã catch up đủ để quay lại failure budget như mong đợi, đồng thời producer/consumer reconnect và `P` được đối soát với `B/Q`.

### Tiêu chí PASS cho T1

1. Queue vẫn có đa số thành viên khi C dừng.
2. Không có message obligation đã commit ở source bị thất lạc ngoài khả năng đối soát.
3. Consumer không tạo duplicate business effect khi connection C bị mất.
4. Sau khi C phục hồi, membership/replication ở trạng thái bình thường và không cần force-reset.

**Nếu A không còn leader do một lý do khác giữa chừng**, phải ghi rõ thay đổi; đó không còn là thử nghiệm “chỉ follower dừng mà leadership giữ nguyên” thuần túy.

## 11. T2 — Dừng leader và đo bầu cử mới

**Điều kiện bắt buộc:** queue là Q(A/B/C)=3/3 online, leader A thật sự đang trên A; B/C khỏe. Lấy lại `quorum_status` **ngay trước fault injection**, bởi leader có thể đã chuyển từ lúc bắt đầu bài lab.

### Graceful stop khác maintenance drain

Hai tình huống cần tách rõ:

- **Node graceful stop nhưng không proactive drain:** leader có thể mất và followers phải phát hiện/bầu lại, cho phép đo downtime của tình huống dừng tiến trình có trật tự.
- **Planned maintenance với `rabbitmq-upgrade drain`:** RabbitMQ cố gắng chuyển leaders và ngăn node nhận kết nối/leadership mới **trước** khi process dừng. Đây là kiểm thử **quy trình giảm gián đoạn**, không đại diện cho crash bất ngờ của leader.

Nếu mục tiêu của lab là đo **election sau unexpected loss**, **không chạy drain trước**, vì drain có thể đã chuyển leader khỏi A; khi đó dừng A không còn là leader failure.

### Stop leader trên cluster lab

```bash
# Chỉ trên lab và chỉ sau khi confirm A hiện là queue leader.
docker stop --time=20 lab-rmq-a

# Đọc trên một node sống; không gọi CLI qua A đã dừng.
docker exec lab-rmq-b rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq
docker exec lab-rmq-b rabbitmqctl cluster_status
```

### Kỳ vọng

1. Trong lúc leader mất, những publish attempts đang in flight có thể không có kết quả ngay.
2. B/C=2/3 majority có thể bầu **B hoặc C** làm leader mới, không bảo đảm node thắng trước.
3. Publisher/consumer có thể phải reconnect hoặc chờ queue operation tiếp tục; mức gián đoạn đo theo logs/timestamps thực tế.
4. Event đã có **confirm ACK đúng semantics** không mặc nhiên bị mất chỉ vì A dừng, khi Raft majority còn và storage khỏe.
5. Event chưa nhận confirm ACK có thể đã được committed hoặc chưa: đánh dấu **UNKNOWN**, dùng outbox retry **cùng event ID**.
6. Consumer ACK có thể bị mất đúng thời điểm connection/leader chuyển, tạo redelivery; processed-event ledger phải ngăn side effect trùng.

### Bật lại leader cũ

```bash
docker start lab-rmq-a
docker exec lab-rmq-b rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq
```

**Đừng yêu cầu A tự trở lại làm leader.** Raft election term hiện hành có thể để B/C làm leader và A trở thành follower. Thử nghiệm được coi đạt khi membership khỏe, operations phục hồi và dữ liệu được đối soát, không phải khi leader nằm trên đúng node ban đầu.

### Cách tính thời gian khôi phục

```text
faultInjectedAt = lúc lệnh stop leader bắt đầu có hiệu lực
firstSuccessfulConfirmedAt = lần producer nhận confirm ACK hợp lệ
firstBusinessAppliedAt = lần subscriber commit một event sau fault

publisherRecovery = firstSuccessfulConfirmedAt - faultInjectedAt
businessRecovery  = firstBusinessAppliedAt - faultInjectedAt
```

**Hai giá trị khác nhau**. Publisher có thể gửi trở lại nhưng consumer còn đang reconnect hoặc business DB không khả dụng. Cần báo cáo p95/p99 confirms, số events UNKNOWN và thời gian từ T3 tới lúc toàn cohort drain, không chỉ một số “leader election mất X ms”.

## 12. T3 — Mô phỏng leader crash bất ngờ

Để kiểm tra crash khác graceful stop, trong **lab độc lập hoàn toàn**, dùng lỗi tiến trình không có cơ hội chạy maintenance/drain:

```bash
# TUYỆT ĐỐI CHỈ TRÊN CLUSTER LAB, node leader được xác minh.
# Gửi SIGKILL để dừng process/container tức thì.
docker kill --signal=SIGKILL lab-rmq-a

# Quan sát queue từ node còn sống:
docker exec lab-rmq-b rabbitmq-queues quorum_status \
  --vhost /qa-quorum qa.orders.qq

# Khi thu đủ bằng chứng, phục hồi đúng container:
docker start lab-rmq-a
```

Đây là thử nghiệm **process/container crash**, không phải mất disk, lỗi volume, mất cả AZ hay mất toàn mạng. Những failure modes đó phải thử riêng nếu sản phẩm có mục tiêu chịu lỗi tương ứng.

### Tại sao crash test quan trọng?

`docker stop` có thời gian graceful shutdown; `docker kill --signal=SIGKILL` không cho ứng dụng thực hiện cleanup bình thường. Khác biệt có thể thể hiện ở:

- Thời điểm failure detector nhận thấy leader biến mất.
- Số publish attempts đang in flight và confirmations bị mất.
- Consumer TCP connections/channels bị đóng đột ngột.
- Mức độ xử lý và phục hồi Raft log khi node cũ khởi động lại.
- Việc A trở lại phải catch up trước khi queue có đủ dự phòng như kỳ vọng.

**Không so sánh “mất ít nhất một packet” hay “0 dữ liệu mất” chỉ qua log ứng dụng.** Dữ liệu xác nhận cần đi kèm publisher confirms, outbox ledger, subscriber DB, RabbitMQ queue lifecycle và chính sách TTL/DLX.

### Không làm sau crash

- Không xóa Docker volume của A để “restart sạch”; lúc đó đã chuyển thành **data-loss test** khác.
- Không xóa/redeclare queue nhằm khôi phục nhanh biểu đồ ready.
- Không chạy `force_boot`/`reset`/`forget_cluster_node` nếu còn có thể khôi phục member hợp lệ.
- Không thực hiện crash lần hai khi B/C chưa healthy và A chưa bắt kịp.

## 13. T4 — Node mất kết nối client nhưng queue không mất leader

Một phép thử hữu ích là đặt producer kết nối ban đầu tới **follower C**, trong khi leader vẫn ở A. Sau đó dừng C:

```text
T0: Producer TCP -> C, queue Q leader A
T1: Publisher đang gửi E100..E200 qua C
T2: C down; producer TCP mất
T3: Queue Q còn A+B majority, A có thể vẫn là leader
T4: Producer kết nối lại qua A hoặc B
T5: Outstanding attempts qua C có thể UNKNOWN;
    retry cùng event ID từ outbox
```

Thử nghiệm chứng minh: **queue Raft healthy không có nghĩa mọi client connections healthy**. Nếu chỉ test “leader A down” mà bỏ qua tình huống endpoint C down, có thể không phát hiện producer đang hardcode `rmq-c:5672` và không biết reconnect tới node khác.

### Những câu hỏi cần trả lời

- Java Client/Spring AMQP có **nhiều địa chỉ** hoặc service endpoint HA không?
- DNS/load balancer có loại C đang down khỏi lựa chọn mới không?
- Client automatic recovery được bật và có retry backoff không?
- Các publisher confirms outstanding có bị ứng dụng coi nhầm là NACK chắc chắn không?
- Consumer connections tới C có được tái tạo subscriptions/ACK mode chính xác không?
- Sau recovery, processed-event ledger có chặn duplication không?

## 14. T5 — Mất đa số members: kiểm thử tính an toàn của minority

Đây là bài test **trên một cluster thử nghiệm dành riêng cho fault injection**, không phải một kiểu kiểm thử HA được phép áp dụng trực tiếp vào production.

Giả sử queue Q members A/B/C=3, majority=2:

```mermaid
flowchart LR
    A["A đã dừng"] -.-> Q[("Quorum queue Q")]
    B["B đã dừng"] -.-> Q
    C["C còn chạy: 1/3"] --> Q
    Q --> REJECT["Không đủ majority để commit thay đổi trạng thái"]
    OUTBOX[("Producer outbox còn pending")] --> BACKOFF["Rate-limited retry sau khi quorum phục hồi"]
    BACKOFF --> Q
```

### Quy trình lab tách biệt

1. Ghi baseline khi A/B/C đều online và producer/consumer đã đối soát một cohort nhỏ.
2. Dừng A, kiểm chứng B+C=2/3 còn majority.
3. **Kiểm tra quorum-critical** trên B trước khi dừng B: thao tác này được kỳ vọng sẽ bị đánh dấu **không an toàn** cho queue Q.
4. Chỉ khi đang chạy kịch bản fault-injection minority **được phép trong lab độc lập**, dừng thêm B; C chỉ còn 1/3.
5. Thử publish một tập **synthetic** qua C và ghi timeout/không có confirm ACK hợp lệ trong thời gian kiểm thử; **không tạo vòng lặp retry nóng**.
6. Kiểm tra queue Q không xác nhận trạng thái thay đổi mới một cách an toàn khi thiếu majority.
7. Khởi động lại một member cũ còn dữ liệu hợp lệ, phục hồi 2/3 và chờ election/catch-up.
8. Cho producer retry những events chưa được confirm với cùng event IDs.
9. Đối soát sự kiện ở producer/consumer, xác nhận không tạo history committed xung đột.
10. Khôi phục member còn lại, kiểm tra queue 3/3 healthy trước khi hoàn tất.

**Không dùng failure này để chứng minh “quorum queue thiếu availability là bug”.** Thiếu quorum mà queue từ chối commit mới là **hành vi safety có chủ đích** của Raft. Điều cần tìm là **ứng dụng có giữ được business obligations và phục hồi sau khi majority trở lại không**.

### Trạng thái gửi khi thiếu quorum

Không ghi mọi timeout là “FAILED chắc chắn”: nếu một attempt xảy ra trước thời điểm majority mất và confirm chưa về, kết quả vẫn **UNKNOWN**. Khi chỉ còn 1/3, producer không thể dựa trên trạng thái TCP của C để nói message đã committed. Sau recovery, cần dùng outbox retry và idempotency.

### Dừng ở ngưỡng đã công bố

Khi queue mất majority, đừng ép load 10.000 requests/giây chỉ để đo timeout. Dùng vài synthetic attempts giới hạn và đo thời gian thất bại, sau đó **ưu tiên recovery**. Một pending backlog lớn trong kịch bản này sẽ làm việc đối soát khó khăn mà không bổ sung bằng chứng safety đáng kể.

## 15. T6 — Network partition 2+1

Network partition khác process stop: cả A, B và C có thể vẫn chạy nhưng **không trao đổi Raft messages với nhau được**.

```text
Quorum queue: A/B/C, majority=2
Partition I:  A      (1/3, minority)
Partition II: B + C  (2/3, majority)

A: có thể còn mở cổng AMQP và giữ TCP,
   nhưng không được tiếp tục commit Q an toàn.

B/C: nếu liên lạc và có majority, bầu leader rồi
     có thể tiếp tục xử lý Q.
```

Để mô phỏng, dùng **môi trường chaos network có khả năng khôi phục** hoặc network namespaces cô lập của lab, với rule cụ thể chỉ tác động traffic giữa các node RabbitMQ lab. Không áp firewall/route rules lên máy/cluster production hoặc mạng dùng chung chỉ để thử Raft.

### Điều kiện đạt

- Chỉ phía majority có thể hoàn tất các thay đổi queue theo consensus.
- Phía minority không tự xác nhận một lịch sử message độc lập xung đột.
- Client có thể reconnect qua node majority sau khi điều hướng endpoint hợp lệ.
- Sau khi nối lại mạng, queue membership/leader/log phục hồi.
- Sự kiện gửi đúng thời điểm partition có outcome UNKNOWN được đối soát như bình thường.

**Ghi rõ giới hạn:** nếu tất cả nodes đặt cùng một host/virtual network, bài test chỉ kiểm chứng partition nhân tạo theo network rules đó, không thay thế kiểm thử mất AZ, WAN hoặc route flap thực tế.

## 16. Planned maintenance khác failure injection

Khi mục tiêu là **nâng cấp từng node** thay vì kiểm tra leader election lúc crash, nên ưu tiên quy trình bảo trì giảm rủi ro:

```bash
# Đọc quorum health trên node sắp bảo trì:
rabbitmq-diagnostics check_if_node_is_quorum_critical
rabbitmqctl cluster_status

# Chỉ sau khi có phê duyệt maintenance và health checks PASS:
rabbitmq-upgrade drain

# Sau drain, operator dừng/nâng cấp/khởi động lại node theo
# runbook hạ tầng; không coi drain là "node đã stop".

# Nếu hủy maintenance mà node chưa được restart, tham khảo:
rabbitmq-upgrade revive
```

`rabbitmq-upgrade drain` là thao tác **quản trị planned maintenance**: hạn chế nhận connection mới, đóng/di chuyển những kết nối cần thiết, chuyển leaders ra khỏi node nếu có thể và ngăn node nhận leadership mới theo cơ chế release. Nó không tăng số replicas và **không cứu được queue đã thiếu quorum**.

### Vì sao cần kiểm tra sau mỗi node?

```text
Trước upgrade:
  Q: A+B+C healthy, majority=2

Sau khi A dừng:
  Q: B+C=2/3 -> queue vẫn chạy, không còn lỗi dự phòng

Nếu A vừa "Running" nhưng replica chưa bắt kịp,
  không mặc định đã sẵn sàng dừng B.

Chỉ khi A phục hồi membership/replication health,
  mới lên kế hoạch bảo trì B.
```

Một số release có công cụ `rabbitmq-upgrade await_online_quorum_plus_one` giúp chờ trạng thái an toàn trước upgrade; đọc help/tài liệu của release đang dùng. **Không tự động bỏ qua exit code non-zero của quorum-critical check** chỉ để pipeline deployment tiếp tục.

## 17. Java Client: producer probe có publisher confirms và UNKNOWN

Đối với fault-injection, producer phải ghi từng `eventId` vào source outbox/registry **trước khi publish**. Mỗi publish attempt ghi trạng thái, node endpoint và thời điểm độc lập. Đừng dùng một vòng lặp như `publish(UUID.randomUUID())` để “retry” sau crash: nó thay đổi ID, làm đối soát không còn ý nghĩa.

### Định nghĩa kết quả một lần publish

```java
public enum PublishResult {
    CONFIRMED_AND_ROUTED,
    NACKED,
    RETURNED,
    UNKNOWN
}
```

**Một lần kết nối lại không làm kết quả trước đó từ UNKNOWN thành NACK.** Một message có thể đã được queue commit nhưng confirm bị mất, nên tính đúng đắn nghiệp vụ cần **outbox retry cùng `eventId` và consumer idempotency**.

### Chương trình publish một synthetic event (Java 17+)

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.ReturnListener;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class QuorumFailoverPublisherProbe {
    public enum Result {
        CONFIRMED_AND_ROUTED, NACKED, RETURNED, UNKNOWN
    }

    public record Event(UUID runId, UUID eventId, byte[] payload) {}

    public static Result sendOne(Channel channel, Event event) {
        // LAB CONTRACT: mỗi channel chỉ có 1 publish outstanding.
        // Không được dùng cùng channel concurrently từ nhiều threads.
        AtomicBoolean returned = new AtomicBoolean(false);
        ReturnListener returnListener =
                (code, reason, exchange, key, properties, bytes) ->
                        returned.set(true);

        channel.addReturnListener(returnListener);
        try {
            channel.confirmSelect();
            AMQP.BasicProperties properties =
                    new AMQP.BasicProperties.Builder()
                            .messageId(event.eventId().toString())
                            .contentType("application/json")
                            .contentEncoding("UTF-8")
                            .deliveryMode(2) // Persistent
                            .headers(Map.of(
                                    "runId", event.runId().toString()))
                            .build();

            channel.basicPublish(
                    "qa.events",
                    "orders.created",
                    true, // mandatory: detect unroutable.
                    properties,
                    event.payload());

            boolean ack = channel.waitForConfirms(10_000L);
            if (returned.get()) {
                return Result.RETURNED;
            }
            return ack ? Result.CONFIRMED_AND_ROUTED
                       : Result.NACKED;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Result.UNKNOWN;
        } catch (IOException | TimeoutException failure) {
            // Broker may have committed even though confirm was lost.
            return Result.UNKNOWN;
        } finally {
            channel.removeReturnListener(returnListener);
        }
    }

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setRequestedHeartbeat(20);
        factory.setConnectionTimeout(10_000);
        factory.setAutomaticRecoveryEnabled(true);
        factory.setTopologyRecoveryEnabled(true);
        factory.setNetworkRecoveryInterval(5_000);

        List<Address> endpoints = List.of(
                new Address("lab-rmq-a", 5672),
                new Address("lab-rmq-b", 5672),
                new Address("lab-rmq-c", 5672));

        // LAB ONLY: real cohort must come from committed outbox,
        // not from freshly generated IDs on each retry.
        UUID runId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        byte[] body = ("{\"eventId\":\"" + eventId
                + "\",\"runId\":\"" + runId + "\"}")
                .getBytes(StandardCharsets.UTF_8);

        // Production: persist (runId,eventId,hash,payload) in DB first!
        Event event = new Event(runId, eventId, body);

        try (Connection connection = factory.newConnection(endpoints);
             Channel channel = connection.createChannel()) {
            Result result = sendOne(channel, event);
            System.out.println("eventId=" + eventId
                    + ", outcome=" + result);
            // Production: record result in durable attempts table;
            // on UNKNOWN retry same eventId after reconnection.
        }
    }
}
```

Ví dụ cố tình chỉ gửi **một message trên channel** để return listener `AtomicBoolean` không bị nhầm tương quan. Khi viết publisher hiệu năng cao nhiều messages outstanding, phải correlation **publisher sequence number ↔ event ID ↔ returns/confirm multiple flag**, không dùng cờ returned chung giữa nhiều messages.

### Những giới hạn của Java probe

- Chương trình `main` chỉ **minh họa API publish**; nó chưa tự cài RabbitMQ, chưa persist outbox, chưa tự retry/đối soát sau restart.
- Không gọi `confirmSelect()` rồi tạo nhiều publishers dùng chung channel giữa threads.
- `mandatory=true` giúp phát hiện exchange không route tới bất kỳ queue nào tại thời điểm publish; **không** chứng minh route vào **đúng queue nghiệp vụ** nếu binding sai mà vẫn có target khác.
- `waitForConfirms` chỉ có nghĩa **broker publish result**, không phải consumer đã commit.
- Mỗi `basic.return` cho unroutable message được broker gửi trước publisher confirm tương ứng; callback ở Java Client cần được xử lý đúng trật tự và correlation theo channel.
- Kết quả exception trước khi bytes rời ứng dụng khác với exception sau khi broker đã nhận; trong một publish attempt có khả năng đã gửi, **xử lý bảo thủ là UNKNOWN**.
- Tên hosts và port trong ví dụ là **môi trường lab**. Nếu dùng TLS, cần host verification, certificate trust và credentials từ secret store.

### Chạy cohort 1.000 IDs đúng cách

Một relay thử nghiệm nên:

1. Commit `runId` và 1.000 event records vào DB bằng transaction có kiểm soát.
2. Chọn events chưa có terminal publish result, publish qua một channel/lane theo cấu hình.
3. Ghi một dòng `lab_publish_attempts` cho mỗi attempt; nếu không ghi được attempt result, giữ event nguồn để đối soát.
4. `CONFIRMED_AND_ROUTED` → cập nhật source publish state khi DB transaction ghi nhận thành công.
5. `NACKED`/`RETURNED` → không mark confirmed; sửa lỗi topology/capacity rồi retry theo budget.
6. `UNKNOWN` → **không xóa source**; sau reconnect retry **cùng event ID/payload hash**, có thể sinh thêm message instance.
7. Rate-limit replay, tránh làm storm vào queue vừa hồi phục.
8. Chờ consumer ledger đạt terminal state của toàn bộ source cohort trước khi tính loss/duplicate.

Một test producer tự phát lại mọi UNKNOWN có thể vô tình tạo **một số delivery trùng**; đó không nhất thiết là RabbitMQ sai. **Số lần business effects trùng mới phải bằng 0** nếu consumer idempotent.

## 18. Java Client: consumer manual ACK sau commit

Với ví dụ này, repository `IdempotentProbeStore` phải làm được thao tác **all-or-nothing**:

```java
public interface IdempotentProbeStore {
    /**
     * Một transaction trong DB subscriber:
     * - Nếu (subscriber,runId,eventId) chưa tồn tại:
     *   ghi processed_event + business effect.
     * - Nếu đã tồn tại: đối chiếu payload hash và no-op.
     * Return chỉ sau khi DB transaction COMMIT thành công.
     */
    void applyCommitted(
            String subscriber, String runId,
            String eventId, byte[] payload) throws Exception;
}
```

Consumer:

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.DeliverCallback;

public final class QuorumProbeConsumer {
    public static void subscribe(
            Channel channel,
            IdempotentProbeStore store) throws java.io.IOException {

        // Prefetch limits unacked deliveries, NOT a retry delay.
        channel.basicQos(1);

        DeliverCallback callback = (consumerTag, delivery) -> {
            long tag = delivery.getEnvelope().getDeliveryTag();
            String eventId = delivery.getProperties().getMessageId();
            Object runIdValue = delivery.getProperties().getHeaders()
                    .get("runId");
            String runId = String.valueOf(runIdValue);

            if (eventId == null || runIdValue == null) {
                // Poison payload; DLX must have been provisioned
                // and tested before using reject(requeue=false).
                channel.basicReject(tag, false);
                return;
            }

            try {
                store.applyCommitted(
                        "order-projection", runId,
                        eventId, delivery.getBody());
            } catch (Exception databaseFailure) {
                // Do not ACK a failed DB transaction.
                // Pause this consumer; operations supervisor must
                // close/recreate channel and use bounded recovery.
                channel.basicCancel(consumerTag);
                System.err.println(
                        "Paused on DB failure, eventId=" + eventId);
                return; // This delivery remains unacked until recovery.
            }

            // ACK outside business catch: a failed ACK after COMMIT
            // has UNKNOWN outcome. Do not issue blind NACK after it.
            channel.basicAck(tag, false);
        };

        channel.basicConsume(
                "qa.orders.qq", false, callback, ignored -> {});
    }
}
```

**Đây là code minh họa ranh giới ACK, không phải bộ xử lý recovery hoàn chỉnh.** Khi `basicCancel` được dùng vì DB lỗi, message đang unacked vẫn cần **supervisor đóng/recreate channel hoặc phục hồi theo policy** để broker có thể redeliver; không để channel/unacked treo mãi rồi gọi đó là success. Cần quan sát cả `messages_unacknowledged` và event age.

Với lỗi payload vĩnh viễn, nhánh `basicReject(...,false)` chỉ được dùng khi DLX/quarantine **đã provision và kiểm chứng an toàn**; default DLX transfer có thể at-most-once. Nếu DLX chưa sẵn sàng, phải thay bằng durable quarantine/inbox hoặc pause, **không reject để xóa message**.

### Consumer có thể xử lý trùng dù queue không mất message

```text
T0  Broker deliver E30 to consumer.
T1  Consumer DB COMMIT business effect E30.
T2  Consumer calls basic.ack(E30).
T3  Connection closes during leader/client-node failure.
T4  ACK outcome uncertain; RabbitMQ redelivers E30.
T5  Consumer checks processed_events(eventId=E30).
T6  It is already applied -> no-op transaction -> ACK new delivery.

Business effect count(E30) = 1, even if deliveries(E30) >= 2.
```

Không ACK delivery tag cũ trên một channel mới sau reconnect. Delivery tags có phạm vi theo channel; luôn dùng tag của **delivery hiện hành** và dùng `eventId` để đối soát kết quả nghiệp vụ.

## 19. PostgreSQL: transaction tránh hai side effects

Một pattern đơn giản trong lab là **unique key dùng chung cho processed ledger và side effect trong cùng DB transaction**:

```sql
BEGIN;

-- Parameterized statement; :subscriber/:run_id/:event_id/:hash
-- được bind từ application, không xây SQL bằng nối chuỗi.
INSERT INTO lab_processed_events (
    subscriber, run_id, event_id, payload_hash)
VALUES (:subscriber, :run_id, :event_id, :hash)
ON CONFLICT (subscriber,run_id,event_id) DO NOTHING;

-- Nếu INSERT trả về đúng một row:
INSERT INTO lab_business_effects (
    subscriber, run_id, event_id, effect_counter)
VALUES (:subscriber, :run_id, :event_id, 1);

-- Nếu INSERT không thêm row: kiểm tra payload_hash và business
-- state hiện có khớp; KHÔNG INSERT side effect lần nữa.

COMMIT;
```

Trong ứng dụng Java/Spring, phải kiểm tra **số dòng INSERT thành công**, không chạy dòng side effect bất kể kết quả `ON CONFLICT`. Nếu cùng event ID được gửi với payload khác hash, đó không phải duplicate an toàn; đưa vào alert/quarantine để điều tra event immutability.

### Vì sao cần cùng transaction?

Nếu app ghi `processed_events` trước rồi crash **trước** khi ghi business effect trong một transaction khác, redelivery sẽ nhìn thấy ID đã xử lý và bỏ qua, khiến mất nghiệp vụ. Hai INSERT/UPDATE phải **commit hoặc rollback cùng nhau**.

Trong hệ thống thật, nếu side effect là HTTP charge/email bên ngoài DB, unique key DB **chưa bảo đảm API ngoài DB không bị gọi hai lần**. Cần idempotency key được downstream chấp nhận hoặc consumer transactional outbox + reconciliation.

## 20. Spring AMQP: cấu hình ứng dụng để thử failover

Một ứng dụng Spring Boot có thể cung cấp nhiều broker endpoints, correlated confirms/returns và manual acknowledgement. Các thuộc tính dưới đây mang tính **mẫu**; kiểm tra version Spring Boot/Spring AMQP đang dùng trước khi sao chép:

```yaml
spring:
  rabbitmq:
    addresses: lab-rmq-a:5672,lab-rmq-b:5672,lab-rmq-c:5672
    requested-heartbeat: 20s
    connection-timeout: 10s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 1
        concurrency: 1
        max-concurrency: 1
```

**Các lựa chọn quan trọng:**

- `addresses` cung cấp những RabbitMQ endpoints khả dụng cho connection/recovery. Không có nghĩa Spring sẽ mở **một connection tới mọi node cùng lúc** hoặc tự bầu leader queue.
- Nếu Spring đang kết nối tới node C mà C dừng, client cần tạo connection mới; RabbitMQ queue Q trên A+B có thể vẫn khỏe.
- `publisher-confirm-type: correlated` cho phép liên kết kết quả broker confirm với từng event/publish attempt.
- `publisher-returns` cùng `mandatory` giúp phát hiện publish không route được.
- `acknowledge-mode: manual` nghĩa là listener tự gửi ACK/NACK. **Spring `AUTO` không đồng nghĩa AMQP `autoAck=true`**.
- `prefetch=1` giới hạn số unacked mỗi consumer; **không** là bảo đảm exactly-once hay retry delay.
- Producer outbox/retry cần được đặt ở tầng ứng dụng; RabbitMQ/AMQP client recovery không thể suy kết quả của một confirm đã mất.

### Spring topology trên một vhost lab riêng

Ví dụ này dùng queue tên `spring.qa.orders.qq` để **không redeclare nhầm** topology Java `qa.orders.qq` có arguments khác.

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SpringQuorumFaultLabTopology {
    @Bean
    DirectExchange springQaEvents() {
        return new DirectExchange("spring.qa.events", true, false);
    }

    @Bean
    Queue springQaQuorum() {
        return QueueBuilder.durable("spring.qa.orders.qq")
                .quorum()
                .deadLetterExchange("spring.qa.dead")
                .deadLetterRoutingKey("failed")
                .build();
    }

    @Bean
    DirectExchange springQaDeadExchange() {
        return new DirectExchange("spring.qa.dead", true, false);
    }

    @Bean
    Queue springQaDeadQueue() {
        return QueueBuilder.durable("spring.qa.dead.qq")
                .quorum()
                .build();
    }

    @Bean
    Binding springQaBinding(
            @Qualifier("springQaEvents") DirectExchange exchange,
            @Qualifier("springQaQuorum") Queue queue) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("orders.created");
    }

    @Bean
    Binding springQaDeadBinding(
            @Qualifier("springQaDeadExchange") DirectExchange exchange,
            @Qualifier("springQaDeadQueue") Queue queue) {
        return BindingBuilder.bind(queue)
                .to(exchange).with("failed");
    }
}
```

Trên cluster ba nodes, RabbitMQ có thể tạo nhóm quorum ba thành viên theo default của release; **xem `quorum_status` để xác minh actual membership**. Không phụ thuộc `.quorum()` một mình để kết luận queue có ba replicas và trải đều failure domains. Producer/consumer examples dưới đây phải dùng **cùng vhost và queue `spring.qa.orders.qq`**.

### Spring publisher với `CorrelationData`

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

@Service
public final class SpringFaultProbeSender {
    public enum Outcome { CONFIRMED, NACKED, RETURNED, UNKNOWN }

    private final RabbitTemplate template;

    public SpringFaultProbeSender(RabbitTemplate template) {
        this.template = template;
    }

    public Outcome sendOne(UUID runId, UUID eventId, String jsonBody) {
        CorrelationData correlation =
                new CorrelationData(eventId.toString());
        try {
            template.convertAndSend(
                    "spring.qa.events",
                    "orders.created",
                    jsonBody.getBytes(StandardCharsets.UTF_8),
                    msg -> {
                        msg.getMessageProperties().setMessageId(
                                eventId.toString());
                        msg.getMessageProperties().setContentType(
                                "application/json");
                        msg.getMessageProperties().setDeliveryMode(
                                MessageDeliveryMode.PERSISTENT);
                        msg.getMessageProperties().setHeader(
                                "runId", runId.toString());
                        return msg;
                    },
                    correlation);

            CorrelationData.Confirm confirm =
                    correlation.getFuture().get(10, TimeUnit.SECONDS);
            if (correlation.getReturned() != null) {
                return Outcome.RETURNED;
            }
            return confirm.isAck() ? Outcome.CONFIRMED
                                   : Outcome.NACKED;

        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            return Outcome.UNKNOWN;
        } catch (Exception couldBeSent) {
            // Timeout, connection loss, or other uncertain publish.
            // Production must classify pre-publish validation separately.
            return Outcome.UNKNOWN;
        }
    }
}
```

**Không coi `convertAndSend` trả về bình thường là đã confirmed.** Chỉ `CorrelationData` result và returned information mới cho phép relay quyết định có đánh dấu publish attempt hoàn tất không. `CorrelationData.getReturned()` yêu cầu Spring AMQP release hỗ trợ correlated returns và cấu hình thích hợp. Khi timeout/connection loss, **UNKNOWN không phải FAILED chắc chắn**, relay phải dựa vào outbox và retry cùng event ID.

### Spring transaction và manual ACK

Service ghi một event đã xử lý trong transaction PostgreSQL:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.UUID;

@Service
public final class LabIdempotentSink {
    private final JdbcTemplate jdbc;

    public LabIdempotentSink(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(UUID runId, UUID eventId, byte[] body) {
        final String subscriber = "order-projection";
        String hash = sha256(body);

        int inserted = jdbc.update(
                "INSERT INTO lab_processed_events " +
                "(subscriber,run_id,event_id,payload_hash) " +
                "VALUES (?,?,?,?) " +
                "ON CONFLICT (subscriber,run_id,event_id) DO NOTHING",
                subscriber, runId, eventId, hash);

        if (inserted == 1) {
            int affected = jdbc.update(
                    "INSERT INTO lab_business_effects " +
                    "(subscriber,run_id,event_id,effect_counter) " +
                    "VALUES (?,?,?,1)",
                    subscriber, runId, eventId);
            if (affected != 1) {
                throw new IllegalStateException(
                        "Business effect insert failed");
            }
        } else {
            String previousHash = jdbc.queryForObject(
                    "SELECT payload_hash FROM lab_processed_events " +
                    "WHERE subscriber=? AND run_id=? AND event_id=?",
                    String.class, subscriber, runId, eventId);
            if (!hash.equals(previousHash)) {
                throw new IllegalStateException(
                        "Duplicate eventId with different payload");
            }
            // Verified duplicate: do not repeat business effect.
        }
    }

    private static String sha256(byte[] body) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(body);
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
```

Ví dụ dùng Java 17+ (`HexFormat`) và PostgreSQL. Hai INSERT trong **cùng transaction**; nếu ghi business effect thất bại thì processed marker rollback. Khi event ID trùng nhưng body khác hash, đây là **lỗi integrity**, không được ACK như duplicate bình thường hoặc chạy lại side effect.

Listener:

```java
import com.rabbitmq.client.Channel;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.util.UUID;

@Component
public final class SpringQuorumFaultProbeListener {
    private final LabIdempotentSink sink;

    public SpringQuorumFaultProbeListener(LabIdempotentSink sink) {
        this.sink = sink;
    }

    @RabbitListener(
            queues = "spring.qa.orders.qq",
            ackMode = "MANUAL",
            concurrency = "1")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        String rawEventId = message.getMessageProperties().getMessageId();
        Object rawRunId = message.getMessageProperties()
                .getHeaders().get("runId");

        // Schema validation/poison-policy must be defined in production.
        UUID eventId = UUID.fromString(rawEventId);
        UUID runId = UUID.fromString(String.valueOf(rawRunId));

        // @Transactional method returns only after commit.
        sink.applyOnce(runId, eventId, message.getBody());

        // If ACK fails here after DB commit, redelivery is safe.
        channel.basicAck(tag, false);
    }
}
```

**Giới hạn của listener mẫu:** nếu schema validation/DB transaction ném exception, manual ACK không được gửi. Nhưng **container error handler và requeue policy theo Spring version/cấu hình** quyết định delivery sẽ bị reject, requeue hay giữ unacked sau exception. Production phải có **error classification, bounded retry, DLX/quarantine được kiểm chứng hoặc pause lane**; không dùng listener này như đầy đủ production retry logic và không để invalid payload requeue nóng.

### Tránh lỗi Spring `@Transactional`

`@Transactional` chỉ có tác dụng nếu lời gọi đi qua transaction proxy/manager đúng datasource. Không đặt cả `applyOnce` và `RabbitListener` vào cùng bean rồi **tự gọi `this.applyOnce()`** nếu điều đó khiến proxy bị bỏ qua. Kiểm thử rollback bằng cách cố ý làm INSERT business effect thất bại, sau đó xác minh processed marker **không được commit một mình**.

### Một lưu ý về nhiều pods

`concurrency="1"` có nghĩa mỗi listener container chỉ một consumer active theo cấu hình của nó. Nếu chạy **ba pods**, mỗi pod có thể tạo một competing consumer trên cùng queue. Điều này không có vấn đề với lab kiểm tra **ID dedup**, nhưng có thể làm **business event ordering** thay đổi. Nếu yêu cầu thứ tự theo aggregate, dùng routing theo key, ordered lane/SAC hoặc sequence gate ở subscriber; quorum leader **không tự bảo đảm thứ tự commit nghiệp vụ** giữa các consumers.

## 21. Đo độ an toàn: đếm IDs, không chỉ đếm messages

Một report chỉ ghi “queue messages_ready=0, cluster 3/3 online” là **chưa đủ**. Cần ít nhất:

| Metric / chứng cứ | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `source_committed_events` | Outbox DB | Tổng số event IDs cần phát |
| `publisher_attempts_total` | Producer | Tổng physical publish attempts |
| `publisher_confirmed_unique_events` | Confirm ledger | Số event IDs có ACK+routed ít nhất một lần |
| `publisher_unknown_attempts_total` | Producer | Attempts chưa biết kết quả sau timeout/failover |
| `publisher_returned_total` | Returns | Unroutable publish attempts |
| `publisher_confirm_latency_seconds` | Producer | p50/p95/p99 và tail spikes trong election |
| `consumer_deliveries_total` | Consumer | Physical deliveries, có thể > event IDs |
| `consumer_redeliveries_total` | Consumer | Delivery có redelivered=true, không phải mọi dạng duplicate |
| `consumer_processed_unique_events` | Consumer DB | Số business IDs commit thành công |
| `consumer_verified_duplicates_total` | Consumer DB | Số lần dedup thành công |
| `consumer_conflicting_event_id_total` | Consumer DB | Cùng ID nhưng khác payload hash, phải điều tra |
| `consumer_invalid_business_commit_total` | Audit | Business side effects không hợp lệ, mục tiêu 0 |
| `quorum_queue_online_members` | RabbitMQ | Có majority không? |
| `quorum_queue_leader_changes` | RabbitMQ/log-derived | Tần suất đổi leader |
| `replica_catchup_age_seconds` | Monitoring nếu có | Replica vừa phục hồi còn lag không |
| `outbox_oldest_pending_age_seconds` | Producer DB | Event chưa được xác nhận lâu nhất |
| `lab_reconciliation_missing_unique` | Đối soát | IDs nguồn chưa có terminal đích |

Tên metrics ở bảng là **đề xuất cho instrument ứng dụng**; RabbitMQ exporter/Management có tên và cấu trúc riêng tùy release. Không đưa `eventId`/`runId` với giá trị có cardinality cao vào nhãn Prometheus; lưu mapping chi tiết ở DB/tracing có retention và quyền truy cập thích hợp.

### Hai thước đo quan trọng

**Business completion ratio** sau khi hệ thống đã phục hồi:

\[
\operatorname{completionRatio}
=\frac{|\text{unique event IDs đã commit business effect}|}
{|\text{source event IDs đã commit}|}
\]

Nếu cohort không có message cố tình quarantine và đã drain xong, mục tiêu là **1,0** (100%). Nếu một phần business events được chuyển vào **quarantine bền vững được chấp nhận theo hợp đồng**, phải báo cáo riêng thay vì gộp vào completed.

**Duplicate business effect count:**

\[
\operatorname{duplicateEffects}
=\sum_{\text{eventId}}\max(0,\operatorname{effectCount}(\text{eventId})-1)
\]

Mục tiêu **0**. Có 20 duplicate deliveries nhưng `duplicateEffects=0` có thể là kết quả đúng của at-least-once + idempotency. Không yêu cầu `deliveries=uniqueEvents`.

### RTO và RPO cần tuyên bố đúng

- **RTO queue:** thời gian từ lúc queue không xử lý được đến lúc queue operations thành công trở lại.
- **RTO ứng dụng:** thời gian từ fault tới lúc producer **và** subscriber hoàn thành nghĩa vụ trở lại, có thể dài hơn Raft election.
- **RPO đối với confirmed events:** đánh giá có mất những message đã nhận publisher confirm ACK theo điều kiện quorum/storage/retention của thí nghiệm không.
- **RPO đối với unconfirmed/UNKNOWN events:** không thể kết luận từ confirm ledger đơn thuần; outbox/reconciliation phải đảm bảo nghĩa vụ được phục hồi.
- **RPO toàn bộ nghiệp vụ:** kết quả cuối của các event IDs đã commit nguồn, bao gồm consumer side effects.

Không công bố “RPO=0 tuyệt đối” chỉ vì một lần stop leader không làm mất cohort. Thử nghiệm chứng minh **một failure model cụ thể**: chẳng hạn mất một process/container trong nhóm 3 còn majority, không phải mất cả AZ, tất cả disks hoặc thao tác phá hủy của operator.

## 22. Tiêu chí PASS, FAIL và INCONCLUSIVE

Một test report nên có **ba trạng thái**, tránh ép mọi kết quả thiếu dữ liệu thành PASS:

| Trạng thái | Điều kiện |
| --- | --- |
| **PASS** | Failure được tiêm đúng loại, quorum/election phù hợp giả thuyết, source–sink IDs đối soát đủ, 0 duplicate business effect, recovery/latency trong ngưỡng đã định, mọi thay đổi được khôi phục |
| **FAIL** | Mất confirmed business obligation không khôi phục được trong failure model, side effect trùng, queue thiếu quorum trái kế hoạch một-node fault, không có khả năng recover, hoặc vi phạm SLO/timeout threshold đã đặt |
| **INCONCLUSIVE** | Không có bằng chứng xác định leader/membership lúc dừng, source ledger thiếu IDs, thiếu logs/confirm correlation, fault injection không diễn ra đúng vai trò, hoặc test bị dừng trước khi drain/reconcile |

### Điều kiện bắt buộc cho PASS

1. **Fault isolation:** chỉ node/lane trong lab đã định bị ảnh hưởng; không có thao tác sai môi trường.
2. **Quorum:** với T1/T2/T3/T4, queue còn **ít nhất 2/3 members** và có leader hợp lệ sau failover; với T5/T6, phía minority không hoàn tất commits.
3. **Publisher:** mỗi event có một kết quả publish phù hợp hoặc được retry/reconcile; không mark UNKNOWN là confirmed.
4. **Subscriber:** mỗi source event có terminal business outcome; duplicates được phát hiện/không tạo thêm side effect.
5. **Durability:** không có message đã confirm bị mất do lỗi replication ngoài failure budget của test; nếu có TTL/DLX/retention, phải tách nguyên nhân.
6. **Recovery:** nodes trở lại, followers catch up; không cần destructive reset/delete.
7. **Observability:** có timeline, quorum_status, producer attempts, subscriber ledger và SQL reconciliation đủ chứng minh.
8. **SLO:** ngưỡng RTO/tail latency của lab đã đặt trước được đáp ứng, hoặc báo cáo riêng nếu vi phạm.

### Không được gọi PASS trong các tình huống

- Test nói “leader down” nhưng thực tế người vận hành đã chạy `drain` làm leader chuyển trước khi dừng.
- Chỉ nhìn thấy `messages_ready=0` mà không có producer source IDs.
- Producer bỏ qua `UNKNOWN` và không retry; message không có kết quả ở subscriber nhưng báo cáo “RabbitMQ ổn”.
- Không có consumer idempotency, side effect có thể trùng nhưng test chỉ đếm số row unique được nhìn thấy.
- Dừng node C khi C là follower của queue Q, nhưng lại làm một queue quan trọng khác mất quorum mà báo cáo không nhắc.
- Đánh giá node đã phục hồi chỉ vì container Running, không kiểm tra Raft member online/catch-up.
- Test loss of quorum trên một hệ thống đang có dữ liệu khách hàng hoặc không có rollback path được phê duyệt.

## 23. Runbook khi thử nghiệm thất bại hoặc kết quả bất thường

### A. Sau khi dừng một follower, publish cũng ngừng

1. Đọc `quorum_status` để xác định **actual queue members**; queue có thật nhóm 3 online ban đầu không?
2. Kiểm tra follower dừng có vô tình là leader sau một election vừa xảy ra không.
3. Đếm reachable online members của **queue**, kiểm tra network partition, disk và memory alarms.
4. Kiểm tra producer connection có đang nối tới **node bị dừng** mà không có endpoint thay thế không.
5. Kiểm tra broker logs/Raft replication errors trên nodes còn sống.
6. Nếu vừa dừng một member khiến còn 1/3, **đã vi phạm preflight**: khôi phục node ngay, không tiêm thêm lỗi.
7. Không chạy `reset`, `forget_cluster_node` hoặc delete queue để sửa dashboard.
8. Sau recovery, đối soát event IDs và cập nhật nguyên nhân gốc (member count, endpoint config, network).

### B. Leader down nhưng sau đó không bầu được leader mới

1. Xác minh B/C thật sự **là hai members online của queue Q**, không chỉ là hai RabbitMQ nodes sống.
2. Xem logs election/term/network/disk và `quorum_status` từ node có thể liên lạc.
3. Xác định có **partition B↔C** hoặc một follower chưa có dữ liệu hợp lệ.
4. Kiểm tra cluster đang có resource alarms, disk saturation hoặc node quá tải không.
5. Khôi phục leader cũ/mạng để tái lập majority, ưu tiên phương án không phá dữ liệu.
6. Giữ producer outbox; không ACK/advance source events khi publish result chưa chắc.
7. Nếu không thể phục hồi majority, kích hoạt quy trình disaster recovery đúng phiên bản với owner phê duyệt; **không ép force recovery theo một lệnh copy-paste**.
8. Ghi rõ test FAIL/INCONCLUSIVE, không thay đổi giả thuyết ban đầu cho hợp kết quả.

### C. Confirm ACK của producer giảm, số UNKNOWN tăng

1. Correlate by `eventId` và `attemptId` với queue leader transition.
2. Kiểm tra client endpoint, reconnects và publisher-confirm timeout; không tăng retry rate mù khi broker đang elect.
3. Đảm bảo **source outbox còn nguyên** và không có code đánh dấu UNKNOWN là DELIVERED.
4. Sau recovery, retry cùng event ID với exponential backoff/jitter và giới hạn inflight.
5. Kiểm tra return listener để tách **unroutable** ra khỏi ACK; kiểm tra exchange/binding/vhost.
6. Đối soát consumer DB để phát hiện event đã xử lý trước khi retry attempt mới đến.
7. Nếu publish confirmed nhưng business vẫn chưa hoàn tất, chuyển điều tra sang consumer/DB/DLX, không kết luận broker mất message.

### D. Consumer tạo side effect trùng

1. Dừng/giới hạn consumer traffic trong lab để tránh khuếch đại lỗi.
2. Tra `eventId` và processed-event transactions; có unique key không? Có ghi marker và effect **cùng transaction** không?
3. Kiểm tra listener có ACK **trước DB commit**, có gọi HTTP side effect ngoài DB thiếu idempotency key hoặc có callback `@Async` fire-and-forget không.
4. Kiểm tra ACK đã mất sau commit trong lúc node/client connection dừng; redelivery **là điều có thể xảy ra**, không chứng minh Raft sai.
5. Đối soát business state; nếu lỗi logic, đánh dấu **FAIL của ứng dụng**, bổ sung idempotency/consumer outbox trước khi thử lại.

### E. Node đã restart nhưng một member vẫn offline

1. Đọc RabbitMQ process/cluster membership và quorum queue member status riêng biệt.
2. Kiểm tra persistent disk/volume của node còn gắn đúng và không bị tạo cluster/node identity mới.
3. Kiểm tra node name/Erlang cookie/DNS/TLS/network route giữa members.
4. Xem logs Raft recovery, disk I/O, catch-up và alarms.
5. Không dừng member khác cho tới khi queue đủ failure budget.
6. Nếu node mất dữ liệu vĩnh viễn, cần kế hoạch **membership replacement** đúng release khi những members khác còn quorum; đừng reset cả cluster.

### F. Đối soát phát hiện event IDs thiếu

1. Đảm bảo đã chờ consumer drain/retry/quarantine theo thời gian và SLO đã đặt; chưa drain thì chưa kết luận loss.
2. Đọc source outbox: event ID có commit thật không? Có payload hash và attempt log không?
3. Đọc publisher results: ACK, RETURNED, NACK, UNKNOWN; không dùng trạng thái aggregate mơ hồ “sent”.
4. Đọc queue/DLQ/dead-letter flow, TTL, overflow limits, delivery limit, expired messages, purge/delete logs.
5. Đọc consumer processed ledger và business DB; event có thể **đã commit nhưng ACK mất**.
6. Nếu event còn source durable, **replay cùng event ID** theo rate-limit và idempotency.
7. Nếu nguồn replay cũng mất, bảo toàn chứng cứ, báo cáo data-loss incident và kích hoạt recovery theo RPO contract.
8. Đừng “sửa” bằng cách thêm marker processed giả vào DB để query reconciliation trả 0.

## 24. Những yếu tố gây kết luận sai

| Hiện tượng | Kết luận sai | Diễn giải đúng |
| --- | --- | --- |
| Ready queue bằng 0 | Không mất message | Có thể đang unacked, xử lý hết, bị DLX/drop hoặc chưa route |
| Confirm timeout | Broker đã loại message | Outcome UNKNOWN |
| Confirm ACK | Consumer đã commit | Chỉ broker publish responsibility |
| Follower dừng và leader không đổi | Test không có giá trị | Đó là kiểm tra quorum continued availability |
| Leader dừng nhưng ứng dụng không báo lỗi | Chắc chắn không có gap | Có thể cơ chế retry che latency và duplicates |
| Node Running sau restart | Follower đã catch up | Phải kiểm tra queue member/replication health |
| Số deliveries > số unique events | Broker replication tạo dữ liệu sai | Redelivery/duplicate publish có thể hợp lệ |
| Quorum 3 members | Chịu mọi lỗi 1 AZ | Cần ba failure domains/placement thích hợp |
| Cluster 5 nodes healthy | Mọi queue chịu lỗi 2 nodes | Nhiều queues chỉ có 3 members |
| Dùng `docker stop` | Đã thử mất disk đột ngột | Chỉ thử process/container stop với volume giữ nguyên |
| Dùng `drain` rồi dừng | Đã thử unexpected leader crash | Đã chủ động chuyển leadership; test khác |
| T1 PASS | Mọi dạng failure đều an toàn | Chỉ chứng minh failure model của T1 |
| Có DLQ | Reject chắc chắn không mất | Dead-letter transfer cần strategy/target availability |
| SAC enabled | Business exactly-once | Vẫn cần idempotency và checkpoint |
| Requeue liên tục cho tới khi phục hồi | Reliability tốt hơn | Có thể tạo hot loop, resource exhaustion |

## 25. Bài thực hành và bảng ghi kết quả

Các lab dưới đây **không yêu cầu thay đổi queue production**. Có thể chạy theo thứ tự, nhưng mỗi bài phải phục hồi hoàn toàn cluster trước bài tiếp theo.

### Lab A — Tạo baseline không có lỗi

Provision cluster lab A/B/C, quorum queue nhóm 3 và kết nối consumer. Publish 1.000 synthetic event IDs đã commit source trước. Ghi tổng `P`, publisher confirms, consumer DB `B`; xác minh `P=B`, duplicate side effect=0 và `quorum_status` có đủ members.

### Lab B — Follower stop

Xác định member follower ngay trước khi chạy. Dừng đúng node đó bằng lệnh lab-only `docker stop`. Giữ producer hoạt động và đo publish confirm p99/consumer completion. Khởi động lại node, xác minh log catch-up và majority recovery.

### Lab C — Leader graceful stop

Xác nhận leader hiện hành. Dừng bằng graceful stop **không chạy drain trước**. Đo khoảng trống confirmations và thời điểm bầu leader mới; kiểm tra 1.000 source IDs được processed hoặc thuộc quarantine đã định. Khôi phục node cũ, đừng ép failback leadership.

### Lab D — Leader abrupt process crash

Trên cluster lab độc lập, dùng `docker kill --signal=SIGKILL` cho node leader hiện hành. So sánh với Lab C về số UNKNOWN attempts, reconnect delay, p95/p99 confirms, consumer redeliveries và khả năng catch-up. Không đụng vào volume.

### Lab E — Client kết nối follower bị dừng

Giữ leader A healthy, ép producer mở connection ban đầu tới follower C. Dừng C. Xác minh queue vẫn còn majority A+B, nhưng TCP client phải reconnect sang A/B và outstanding attempts có thể UNKNOWN. Không gán lỗi endpoint cho Raft majority.

### Lab F — Mất majority 2/3 (lab độc lập)

Dừng hai trong ba members của quorum queue trong cluster chaos lab. Trước lần dừng thứ hai, chạy quorum-critical check để thấy ngưỡng không an toàn. Chứng minh queue không tiếp tục confirm state changes trên minority; giữ source outbox và khôi phục một member để đạt majority.

### Lab G — Network partition 2+1

Giữ cả ba processes chạy nhưng dùng network isolation lab khiến A tách khỏi B/C. Quan sát leader mới phía majority, không có commits được confirmed an toàn từ minority. Phục hồi mạng và reconcile cohort.

### Lab H — Confirm UNKNOWN và duplicate publish

Tạo race producer publish E17 với leader failure ngay trước khi confirm được client ghi nhận. Nếu attempt result UNKNOWN, retry **cùng `eventId`**; đo khả năng có nhiều deliveries và chứng minh business effect chỉ một lần.

### Lab I — Consumer commit trước ACK rồi ngắt connection

Ghi business effect cho E42 và cố ý đóng connection/channel **trước khi ACK được broker xác nhận**. Cho consumer khởi động lại, quan sát redelivery và unique ledger giữ `effectCount=1`.

### Lab J — Không có idempotency để thấy lỗi ứng dụng

Trong một DB lab **không có dữ liệu thật**, viết consumer anti-pattern luôn cộng `effectCounter` cho mỗi delivery mà không kiểm tra ID; mô phỏng ACK mất. So sánh với transaction `processed_events + business_effect`; đánh dấu anti-pattern là **FAIL**, không chạy với dịch vụ thực.

### Lab K — Resource alarm khi failover

Tạo tải synthetic có giới hạn và giám sát broker disk/memory trên lab. Gây leader failure trong khi publish pressure tăng, đo confirm latency/blocked connections. Dừng khi tới resource guardrail; chứng minh client cần backpressure/backoff thay vì retry nóng.

### Lab L — Khi một replica chưa catch up

Dừng follower C, publish thêm một cohort rồi khởi động C. Quan sát C catch-up; **không dừng A/B** trong khi C chưa đủ an toàn theo health check. So sánh tình trạng container Running với queue replication thực sự.

### Lab M — DLQ/quorum target độc lập

Gửi một message lỗi có kiểm soát vào queue đã provision DLX. Kiểm tra DLQ membership/target availability riêng, và phân biệt at-most-once dead-letter transfer mặc định với cấu hình at-least-once của quorum source khi đủ điều kiện.

### Lab N — Planned drain so với crash

Trong lab, so sánh hai lượt: (1) `rabbitmq-upgrade drain` rồi dừng node, (2) crash leader bất ngờ. Ghi thời điểm leader chuyển, client reconnects và duplicate/UNKNOWN. Kết luận **hai thao tác đo các kịch bản khác nhau**.

### Lab O — Cluster năm node, queue chỉ ba members

Dựng cluster năm nodes, nhưng queue `qa.orders.qq` có ba members thực. Chứng minh fault tolerance là dựa trên ba members của **queue**, không phải năm nodes cluster. Không dừng hai members cùng lúc ngoài cluster lab dành riêng.

### Lab P — Báo cáo sự cố theo cohort

Từ một fault run, xuất báo cáo có `runId`, source unique IDs, confirmed attempts, UNKNOWN, returned/NACK, consumer duplicate deliveries, terminal unique IDs, business effect counts, queue leader timeline và RTO. Chỉ PASS khi các bằng chứng nhất quán; nếu thiếu dữ liệu quan sát, ghi **INCONCLUSIVE**.

### Mẫu báo cáo sau một lượt

```text
RUN_ID:                  <uuid>
CLUSTER_RELEASE:          <exact RabbitMQ patch version>
VHOST/QUEUE:             /qa-quorum / qa.orders.qq
QUEUE_MEMBERS_BEFORE:    [rabbit@A, rabbit@B, rabbit@C]
QUEUE_LEADER_BEFORE:     rabbit@A
FAULT_MODE:              leader abrupt process crash (LAB ONLY)
FAULT_TARGET:            rabbit@A (verified at T3)
QUORUM_AFTER_FAULT:      2/3 -> maintained
NEW_LEADER:              rabbit@B
SOURCE_COMMITTED_IDS:    1000
PUBLISH_ATTEMPTS:        1021
PUBLISH_UNKNOWN:         21
CONFIRMED_UNIQUE_IDS:    1000
BUSINESS_APPLIED_IDS:    1000
QUARANTINED_IDS:         0
DUPLICATE_DELIVERIES:    17
DUPLICATE_BUSINESS_EFFECTS: 0
UNEXPLAINED_MISSING_IDS: 0
PUBLISHER_RECOVERY_MS:   <measured>
BUSINESS_RECOVERY_MS:    <measured>
REPLICA_CATCHUP:         verified after restart
TEST_RESULT:             PASS / FAIL / INCONCLUSIVE
EVIDENCE:                logs, timelines, SQL outputs, quorum_status
```

Các con số ở mẫu là **dữ liệu giả định để minh họa cách báo cáo**, không phải kết quả thực nghiệm do bài này đã chạy. Đặc biệt 21 UNKNOWN attempts, 17 duplicate deliveries có thể hợp lệ trong thiết kế at-least-once; điều quan trọng là **side effect không trùng và toàn bộ obligations được giải quyết**.

## 26. Checklist trước, trong và sau fault injection

### Trước khi dừng node

- [ ] Đã xác minh **lab độc lập** và đúng target node/vhost/queue; không có dữ liệu khách hàng.
- [ ] Đã có quyền thay đổi và người chịu trách nhiệm rollback/restart.
- [ ] Đã ghi RabbitMQ release, cluster members, quorum queue members và actual leader.
- [ ] Đã kiểm tra queue còn majority nếu dừng **một** node.
- [ ] Đã kiểm tra node mục tiêu có đang ảnh hưởng các quorum queues khác không.
- [ ] Đã chạy quorum-critical check đúng node trước khi bảo trì/stop (trừ kịch bản minority được cho phép riêng).
- [ ] Đã xác minh nguồn outbox và subscriber DB có **event ID ledger**.
- [ ] Đã bật publisher confirms + returns, ACK sau commit, idempotency.
- [ ] Đã đo baseline confirm latency, redelivery, backlog, business completion.
- [ ] Đã công bố failure model, stop condition, RTO/RPO target và giới hạn tải.
- [ ] Đã có công cụ khôi phục node/volume và không cần force-reset.

### Trong khi node dừng

- [ ] Ghi timestamp chính xác của fault injection.
- [ ] Theo dõi quorum_status **từ node đang sống**.
- [ ] Ghi leader election/changes, node connectivity và majority.
- [ ] Theo dõi publisher NACK/RETURNED/UNKNOWN riêng biệt.
- [ ] Theo dõi consumer reconnects, ACK errors, unacked, redeliveries.
- [ ] Không tạo hot retry loop khi broker đang elect/mất quorum.
- [ ] Không purge, delete queue, xoá volume hay reset cluster.
- [ ] Dừng thử nghiệm và khôi phục nếu vượt stop condition.

### Sau khi phục hồi

- [ ] Node đã join lại đúng cluster với identity/volume hợp lệ.
- [ ] Quorum queue membership và leader thực tế được xác nhận.
- [ ] Các replicas đã catch up; không chỉ container báo Running.
- [ ] Publisher có thể nhận confirm ACK/routed trở lại.
- [ ] Consumer xử lý xong expected cohort, không tạo side effect trùng.
- [ ] UNKNOWN attempts được retry/đối soát với cùng eventId.
- [ ] SQL source–sink reconciliation cho biết không có IDs thiếu không giải thích được.
- [ ] P95/p99 latency, backlog và business completion trở về baseline/target.
- [ ] Có báo cáo PASS/FAIL/INCONCLUSIVE kèm timeline và bằng chứng.
- [ ] Mọi tài nguyên lab còn lại được cleanup **sau khi xác minh không chứa event cần giữ**.

Checklist này là **một công cụ huấn luyện**. Không thể thay thế đánh giá rủi ro, backup, quyền vận hành, policy và SLO của tổ chức khi thực hiện planned maintenance thực tế.

## 27. Câu hỏi tự kiểm tra

1. Vì sao “cluster có ba node nên không mất message” chưa đủ để kết luận độ an toàn?
2. Safety của Raft, durability, availability và business correctness khác nhau ở đâu?
3. Một quorum queue nhóm ba cần bao nhiêu members còn liên lạc để có majority?
4. Một cluster năm nodes có bảo đảm mọi quorum queue chịu được hai node lỗi không?
5. Tại sao phải kiểm tra **actual leader ngay trước** fault injection?
6. Dừng một follower và dừng leader tạo ra khác biệt gì về leader election?
7. Nếu client nối tới follower C nhưng leader A còn sống, việc C dừng ảnh hưởng client thế nào?
8. Vì sao việc producer nhận TCP connected từ minority không chứng minh queue đã commit message?
9. Với partition A | B+C, phía nào có quyền tiếp tục commit thay đổi queue?
10. Khi chỉ còn 1/3 members, RabbitMQ không nhận publish có nên coi là lỗi safety không?
11. Tại sao không chạy test mất majority bằng cách dừng hai nodes production?
12. `rabbitmq-diagnostics check_if_node_is_quorum_critical` phải chạy trên node nào?
13. Nếu node vừa restart có container status Running nhưng replica đang catch-up, có nên dừng node tiếp theo không?
14. Planned `rabbitmq-upgrade drain` khác một abrupt process crash như thế nào?
15. Vì sao chạy drain trước stop leader làm sai mục tiêu test unexpected leader failure?
16. `docker stop --time=20` và `docker kill --signal=SIGKILL` giả lập cùng một kiểu lỗi không?
17. Vì sao cả hai thao tác trên **không kiểm tra được mất cả AZ hoặc mất disk vĩnh viễn**?
18. Một publish attempt timeout khi leader đang thay đổi thuộc ACK, NACK hay UNKNOWN?
19. Tại sao không sinh một `eventId` mới cho retry publish sau UNKNOWN?
20. `mandatory=true` và `basic.return` bổ sung điều gì cho publisher confirm?
21. Publisher confirm ACK có chứng minh consumer đã commit business effect không?
22. Khi confirm ACK thất lạc, RabbitMQ có thể đã nhận message không?
23. Khi consumer commit DB rồi ACK mất, tại sao message có thể được giao lại?
24. Làm sao transaction processed-event ledger bảo đảm không có business effect thứ hai?
25. Vì sao ghi processed marker và business effect trong hai transaction riêng là sai?
26. Nếu side effect là charge payment ngoài DB, unique key DB đã đủ bảo vệ chưa?
27. Trong tập P, A, U, B và Q, tập nào là source obligations và tập nào là terminal business outcomes?
28. Tại sao `P - A` chưa phải tập các event bị mất khi có UNKNOWN confirms?
29. Nếu `messages_ready=0` nhưng còn `messages_unacknowledged>0`, có thể coi queue đã drain chưa?
30. Tại sao test cần biết TTL, delivery-limit, overflow và DLX của queue?
31. Số deliveries tăng gấp đôi có đồng nghĩa số business effects phải gấp đôi không?
32. Cách tính `duplicateEffects` khác cách đếm `redelivered=true` ở đâu?
33. Khi nào một kết quả test phải đánh dấu **INCONCLUSIVE** thay vì PASS?
34. Tại sao cần kiểm chứng actual queue members ở cả queue chính và DLQ?
35. `x-quorum-initial-group-size=3` trong code có chứng minh ba replicas thật sự online không?
36. Tại sao nhiều Java Client endpoints không có nghĩa client đang kết nối đồng thời tới mọi node?
37. Sau recovery, có nên dùng lại consumer delivery tag đã nhận trên channel cũ không?
38. Nếu 1.000 producer events đã commit, 1.021 attempts và 17 duplicate deliveries nhưng 1.000 business effects duy nhất, kết quả có thể đạt không?
39. RTO queue và RTO business khác nhau như thế nào?
40. Một lượt lab leader-failure PASS có chứng minh toàn bộ failure modes đều an toàn không?
41. Có thể xem việc node cũ không trở lại vai trò leader là thất bại không?
42. Nếu test phát hiện event ID bị thiếu, thứ tự tra source/attempt/queue/DLQ/consumer ledger nên thế nào?
43. Tại sao không xóa queue hoặc volume trong lúc đang cố thu hồi quorum?
44. Thông tin nào phải có trong báo cáo sau một fault injection để Prime/đội QA kiểm tra lại?

## 28. Tài liệu tham khảo chính thức

- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): kiến trúc Raft, majority, membership, leader recovery, replication, poison message và quorum at-least-once dead-lettering.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): kết quả publish trong sự cố network/queue, publisher confirms, redelivery và nhu cầu idempotency.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, delivery tags, publisher confirms và mandatory returns.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): confirms, publish retries, backpressure và handling unmatched/returned messages.
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering): node identities, cluster health, membership và mạng giữa nodes.
- [RabbitMQ — Network Partitions](https://www.rabbitmq.com/docs/partitions): network partition và cách các loại queue phản ứng với minority.
- [RabbitMQ — Upgrading](https://www.rabbitmq.com/docs/upgrade): rolling upgrades, readiness, quorum-critical checks và maintenance drain.
- [RabbitMQ — rabbitmq-queues CLI](https://www.rabbitmq.com/docs/man/rabbitmq-queues.8): `quorum_status`, membership operations và leader rebalance.
- [RabbitMQ — rabbitmq-diagnostics CLI](https://www.rabbitmq.com/docs/man/rabbitmq-diagnostics.8): health checks, cluster/node diagnostics và quorum-critical verification.
- [RabbitMQ — rabbitmq-upgrade CLI](https://www.rabbitmq.com/docs/man/rabbitmq-upgrade.8): `drain`, `revive` và các công cụ phục vụ maintenance.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): routing DLX, at-most-once mặc định và các giới hạn data safety.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): queue metrics, node/cluster metrics, Management/Prometheus và resource alarms.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): automatic recovery, channel lifecycle, connection addresses, publish/consume patterns.
- [Spring AMQP — RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, confirm futures, returns và publish operations.
- [Spring AMQP — Message Listener Containers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-consumer.html): listener ACK modes, exception handling, concurrent consumers và connection recovery.
- [PostgreSQL — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): nguyên tử của các thay đổi business state và processed-event marker.

Tài liệu tham khảo dùng để triển khai các thí nghiệm theo **RabbitMQ và Spring AMQP release đang chạy**. CLI flags, RabbitMQ Management fields, queue-policy behavior và Spring properties có thể thay đổi qua phiên bản. Bài tập yêu cầu ghi **exact release/version** trước khi kết luận kết quả.

## 29. Ghi nhớ

**Kiểm chứng độ an toàn của quorum queue là một bài toán đo bằng dữ liệu, không chỉ bằng trạng thái node.** Raft bảo vệ log đã committed khi quorum majority còn khỏe. Với nhóm ba members, dừng **một follower** thường vẫn có leader và 2/3 quorum; dừng **leader** đòi các members còn lại bầu leader mới; dừng **hai members** khiến chỉ còn 1/3 và queue không thể tiếp tục commit an toàn. Một cluster còn nhiều nodes không đồng nghĩa queue nào cũng có majority, bởi **mỗi queue có membership riêng**.

**Trong failover, producer và consumer có thể không biết chắc kết quả của lần gửi/ACK cuối.** Publisher confirm timeout là **UNKNOWN**, không phải bằng chứng đã mất hay đã nhận; retry cùng `eventId` từ durable outbox và chấp nhận duplicate delivery. Consumer phải **commit transaction idempotent trước ACK**; nếu ACK thất lạc và message được giao lại thì side effect chỉ được tạo một lần.

**Thử nghiệm có kiểm soát cần đủ sáu bước:** preflight quorum và failure budget; lập baseline và event ledger; fault injection đúng vai trò trong lab; đo election/reconnect/confirms/deliveries; khôi phục node/replica; đối soát **source IDs với terminal business outcomes**. Phân biệt planned maintenance `drain` với crash, container stop với mất disk, queue recovery với business recovery; không dừng thêm node khi quorum chưa hồi phục và không dùng destructive reset để làm dashboard xanh.

Chỉ kết luận **PASS** khi bằng chứng thống nhất: **không mất nghĩa vụ đã commit nguồn ngoài khả năng khôi phục, không có duplicate business effect, quorum phục hồi, tất cả UNKNOWN được xử lý và SLO trong phạm vi lỗi thí nghiệm được đáp ứng**. Nếu chưa đủ log, ID ledger hoặc failover không diễn ra đúng giả thuyết, ghi **INCONCLUSIVE** thay vì đưa ra lời hứa HA chưa được chứng minh.
