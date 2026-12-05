# Giới hạn của Pub/Sub và thông báo sự kiện khóa

> **Chương:** Redis phân tán  
> **Module:** DATA_CACHING

Một hệ thống Spring Boot triển khai 20 instance, mỗi instance có **Caffeine L1** và dùng chung **Redis L2**. Khi sản phẩm thay đổi, instance xử lý ghi xóa key Redis rồi `PUBLISH` thông báo để những JVM còn lại xóa bản Caffeine. Trong điều kiện bình thường, giải pháp rất nhanh: chỉ vài mili giây sau, các node nhận thông báo và invalidation. Nhưng nếu một instance ngắt kết nối Redis đúng lúc có cập nhật, nó có thể **bỏ lỡ thông báo** và tiếp tục trả bản cũ từ L1 cho tới khi TTL hoặc một cơ chế kiểm tra khác can thiệp.

Nhóm có thể bật **keyspace notifications** để Redis tự phát sự kiện khi key bị `DEL`, hết hạn hoặc eviction. Điều đó tiết kiệm một số code phát event, nhưng **không biến Pub/Sub thành hàng đợi bền vững**, không chứng minh một giao dịch database đã commit và không ngăn loader cũ ghi dữ liệu stale ngay sau khi xóa key.

Bài này thuộc module **DATA_CACHING**: học thiết kế cache giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, ứng dụng **Caffeine, Redis và Spring Cache** rồi đo hiệu quả vận hành. Trong chương **Redis phân tán**, ta phân tích **Pub/Sub và thông báo sự kiện khóa (keyspace/keyevent notifications)**, nơi chúng hữu ích, những giới hạn không được ngộ nhận và cơ chế bổ sung để cache không phục vụ dữ liệu sai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả `PUBLISH`/`SUBSCRIBE`/`PSUBSCRIBE` và **at-most-once delivery** của Redis Pub/Sub.
2. Phân biệt **Pub/Sub do ứng dụng phát** với **keyspace/keyevent notifications do Redis phát** khi thao tác trên key.
3. Đọc đúng channel/payload `__keyspace@...__` và `__keyevent@...__`, bật loại thông báo cần thiết bằng `notify-keyspace-events`.
4. Phát hiện nguy cơ **mất sự kiện** khi subscriber offline, reconnect, failover, quá tải hoặc network partition.
5. Giải thích vì sao `expired`/`evicted` không xác nhận database đổi, `DEL` không tự xóa Caffeine tại mọi JVM.
6. Thiết kế invalidation dựa trên **after-commit event, version/generation, TTL backstop và reconciliation**.
7. So sánh Pub/Sub với **Redis Streams**, transactional outbox/CDC và **CLIENT TRACKING**.
8. Tích hợp listener bằng Spring Data Redis với lifecycle, reconnect và đo lường.
9. Kiểm thử mất thông báo, event trùng/lệch thứ tự, Redis Cluster, replica lag và restart/failover.

## 2. Vì sao cache phân tán cần thông báo?

~~~mermaid
flowchart TD
    U[Client cập nhật sản phẩm] --> W[Writer tại App A]
    W --> DB[(Database nguồn)]
    DB -->|Commit thành công| E[Thông báo thay đổi]
    E --> R[(Redis Pub/Sub)]
    R --> L1A[Caffeine L1 App A]
    R --> L1B[Caffeine L1 App B]
    R --> L1C[Caffeine L1 App C]
    W --> I[Invalidate Redis L2]
    I --> L2[(Redis L2 key/value)]
~~~

Redis L2 lưu value dùng chung, nhưng Caffeine L1 nằm **trong RAM của từng JVM**. `DEL product:42` tại Redis không tự xóa `product:42` đã copy vào RAM App B. Do đó cần thông báo: “đã có commit ảnh hưởng product 42; bỏ bản local tương ứng”.

| Mục tiêu | Phương án có thể dùng | Câu hỏi về bảo đảm |
| --- | --- | --- |
| **Giảm stale window thông thường** | Pub/Sub invalidation nhanh | Có chấp nhận bỏ lỡ event và chờ TTL không? |
| **Read-your-writes sau commit** | Version barrier/primary hoặc replica đủ watermark | Pub/Sub một mình **không đủ** |
| **Consumer offline vẫn xử lý đầy đủ** | Durable log/stream + retry/reconciliation | Có persistence, retention và replay/ACK chưa? |

**Publisher gửi lệnh thành công khác với mọi consumer đã invalidate xong.** Giữa hai việc có network, scheduler, callback, quyền và race.

## 3. Redis Pub/Sub thực sự hoạt động thế nào?

Redis Pub/Sub chuyển thông điệp từ publisher tới các client **đang subscribe** channel phù hợp:

~~~redis
# Terminal client 1
SUBSCRIBE cache:invalidate

# Terminal client 2
PUBLISH cache:invalidate '{"tenant":"acme","entity":"product","id":42,"version":19}'
~~~

Subscribe pattern:

~~~redis
PSUBSCRIBE cache:invalidate:*
PUBLISH cache:invalidate:product '{"tenant":"acme","id":42,"version":19}'
~~~

Redis không giữ backlog cho subscriber đến muộn. `SUBSCRIBE` sau khi thông điệp đã phát **không thể đọc lại quá khứ**.

### Ngữ nghĩa at-most-once

Pub/Sub có **at-most-once delivery**: không có đường retry/replay để đảm bảo subscriber nhận được thông điệp đã mất. **Không diễn giải thành “tất cả subscriber nhận đúng một lần”.** Một pod restart ngay lúc `PUBLISH` có thể mất toàn bộ message dù publisher báo lệnh thành công.

### `PUBLISH` trả số người nhận là ACK xử lý?

Không. Giá trị trả về phản ánh số client nhận message theo ngữ nghĩa Redis/topology đang dùng, **không phải** số JVM đã thực thi `caffeine.invalidate` thành công. Redis Pub/Sub không có ACK từ business handler hay durable consumer offset.

## 4. Timeline: instance bỏ lỡ invalidation

~~~mermaid
sequenceDiagram
    participant W as Writer App A
    participant DB as Database
    participant R as Redis Pub/Sub
    participant B as App B / Caffeine
    Note over B: L1 giữ product v18
    B-xR: Kết nối subscribe đứt
    W->>DB: COMMIT product v19
    DB-->>W: OK
    W->>R: PUBLISH invalidate v19
    R-->>W: Lệnh thành công
    Note over R,B: Không có backlog cho B
    B->>R: Reconnect + SUBSCRIBE
    B-->>B: L1 HIT có thể vẫn là v18
~~~

Kịch bản không đòi Redis down toàn cụm: network hiccup, rolling restart hoặc subscriber chưa kịp đăng ký cũng tạo **khoảng hở phân phối sự kiện**.

Những kết luận:

1. **Reconnect không phát lại Pub/Sub message đã mất.**
2. L1 TTL là một **giới hạn tuổi tính từ lần fill** nếu expire policy đúng, không bảo đảm mọi user thấy commit ngay.
3. Node reconnect có thể cần **clear/reconcile L1**, hoặc xác minh generation/version trước khi chấp nhận local cache hit.
4. Nếu nguồn là replica trễ, clear L1 rồi nạp lại vẫn có thể nhận bản cũ. Cần source watermark/primary fallback khi contract yêu cầu.

## 5. Những khả năng Pub/Sub không cung cấp

| Khả năng | Redis Pub/Sub truyền thống |
| --- | --- |
| Gửi tới subscriber đang online | Có |
| Lưu message cho subscriber offline | **Không** |
| Consumer offset/cursor bền vững | **Không** |
| ACK, retry, pending entries/claim | **Không** |
| Replay lịch sử sau reconnect | **Không** |
| Chứng minh JVM đã xử lý message thành công | **Không** |
| Atomicity với transaction tại database khác | **Không** |
| Tự tạo business event từ thay đổi DB | **Không** |
| Bảo đảm source version, tenant và derived dependencies | Phải do ứng dụng thiết kế |

Pub/Sub không “hỏng” vì thiếu những điều đó; nó được thiết kế cho **tín hiệu thời gian thực giữa client đang kết nối**. Nếu mục tiêu chỉ là tăng tốc eventual consistency và TTL backstop phù hợp, đây có thể là giải pháp đơn giản.

## 6. Keyspace notifications là gì?

Redis có thể phát **keyspace notifications** qua Pub/Sub khi thao tác trên key:

- `SET`, `DEL`, hoặc những thao tác với kiểu dữ liệu khác nhau tùy nhóm event bật.
- **Expiration:** Redis xác định key đã hết hạn và loại khỏi keyspace.
- **Eviction:** Redis loại key vì thiếu RAM theo `maxmemory-policy`.
- Những sự kiện khác theo version/cấu hình Redis.

Đây là **sự kiện của Redis**, không phải CDC của database. Redis biết key bị `DEL` nhưng không biết transaction DB đã commit, query result nào phụ thuộc nó hoặc dữ liệu có đáp ứng read-your-writes không.

Thông thường keyspace notifications **tắt theo mặc định** trong Redis OSS. Bật nhiều nhóm làm tăng công việc tạo/fan-out message, tốn CPU/network khi có nhiều lệnh và expiration.

### Hai kiểu channel

| Kiểu | Channel | Payload | Ý nghĩa |
| --- | --- | --- | --- |
| Keyspace | `__keyspace@0__:product:42` | `del`, `expired` ... | “Có gì xảy ra với key này?” |
| Keyevent | `__keyevent@0__:del` | `product:42` | “Những key nào gặp sự kiện này?” |

Số `0` là logical DB trong ví dụ. Redis Cluster phổ thông dùng database 0, không suy khả năng multi-DB giống Redis standalone.

## 7. Bật notify-keyspace-events một cách có mục tiêu

Trong **Redis test** có quyền quản trị:

~~~redis
CONFIG GET notify-keyspace-events

# E = keyevent channels, x = expired, e = evicted
CONFIG SET notify-keyspace-events Exe

PSUBSCRIBE __keyevent@0__:expired __keyevent@0__:evicted
~~~

Tại terminal khác:

~~~redis
SET demo:product:42 'value' EX 3
TTL demo:product:42
~~~

Khi Redis thực sự phát hiện key hết hạn, subscriber có thể nhận `expired` với payload `demo:product:42`. **Không kỳ vọng callback xảy ra chính xác giây thứ ba**: Redis có cơ chế expire khi truy cập và quét nền.

Các ký hiệu phổ biến:

- `K`: bật keyspace channel `__keyspace@<db>__:<key>`.
- `E`: bật keyevent channel `__keyevent@<db>__:<event>`.
- `x`: expired; `e`: evicted; `g`: các event generic.
- `$`, `h`, `s`, `z` ...: các nhóm sự kiện theo kiểu dữ liệu, tùy Redis version.
- `A`: bí danh phần lớn các nhóm phổ biến; vẫn cần `K` hoặc `E` để chọn kiểu channel.

Không bật mọi nhóm `KEA` chỉ để theo dõi vài sự kiện: CPU/network và lộ tên key tăng không cần thiết. Kiểm tra tài liệu của **đúng Redis version**, vì tập event flags có thể bổ sung theo thời gian. `CONFIG SET` là runtime change, không mặc định bền vững qua restart; dịch vụ managed có thể yêu cầu parameter group.

## 8. Phân biệt expired, evicted và del

~~~text
SET k value EX 300
  -> key có thời hạn logic.

Hết TTL, Redis phát hiện và xóa key:
  -> event expired nếu x được bật.

Trước hạn, Redis thiếu RAM và policy chọn k:
  -> event evicted nếu e được bật.

Ứng dụng chủ động DEL k:
  -> event del nếu nhóm thông báo tương ứng được bật.
~~~

| Sự kiện | Tại sao key bị xóa? | Có chứng minh DB thay đổi? |
| --- | --- | --- |
| `expired` | Hết TTL, Redis thực hiện expiration | **Không** |
| `evicted` | Memory pressure theo policy | **Không** |
| `del` | Một lệnh xóa key được áp dụng | **Không**, có thể do admin/cleanup |
| `ProductChanged` sau commit | Nguồn nghiệp vụ đã ghi thay đổi | **Có thể**, nếu event lấy từ commit/outbox đáng tin |

Không gọi mọi `expired`/`evicted` là **business invalidation**. Chúng mô tả **vòng đời key Redis**, không xác định source version, quyền tenant hay kết quả dẫn xuất.

Redis L2 hết TTL sau 1 phút nhưng Caffeine L1 được phép giữ snapshot trong một hard deadline riêng: việc nhận `expired` và xóa L1 sớm có thể **giảm hit rate**, không mặc nhiên giúp correctness. Ngược lại, DB đổi và Redis `DEL` là lý do mạnh để invalidation L1 nếu contract đòi version mới.

## 9. Keyspace notifications không phải hàng đợi sự kiện

Keyspace/keyevent notifications được vận chuyển bằng Redis Pub/Sub và **kế thừa giới hạn**:

1. Không có lịch sử bền vững cho subscriber offline.
2. Không ACK/offset để chứng minh listener đã xử lý.
3. Không replay tự động sau crash/reconnect.
4. Redis không biết callback ứng dụng có ném exception không.
5. Không atomic với commit ở database khác.
6. Trong failover/network partition có thể mất đoạn sự kiện.
7. Sự kiện `expired`/`evicted` không có business version.

### Vì sao keyevent del không phải bằng chứng DB đã commit?

~~~text
T1 Writer bắt đầu DB transaction.
T2 Writer DEL Redis key trước commit.
T3 Redis phát keyevent del -> App B xóa Caffeine.
T4 Reader B miss, đọc DB version 8 và nạp lại L1.
T5 Writer commit version 9 hoặc rollback.
T6 Reader B có thể còn giữ bản không phù hợp hợp đồng.
~~~

Redis `DEL` độc lập transaction DB, không có rollback tương ứng. Phải cân nhắc phát business event **sau commit**, xử lý race giữa loader/invalidation và đọc từ nguồn đủ mới.

## 10. Expired notification không phải bộ hẹn giờ chính xác

Redis có **passive expiration** khi key được truy cập và **active expiration** khi server quét key hết hạn. TTL deadline có thể đến trước thời điểm event phát:

~~~text
10:00:00 SET session:42 EX 60.
10:01:00 TTL deadline đạt.
10:01:02 Redis phát hiện/xóa key -> event expired.
~~~

Hai giây là ví dụ, không phải độ trễ cố định. Nếu key bị `DEL` hoặc eviction trước deadline, có thể hoàn toàn không có `expired` cho vòng đời ấy.

**Không dùng keyevent expired làm bộ hẹn giờ duy nhất** cho thanh toán, khóa tài khoản, OTP hay việc phải chắc chắn chạy một lần. Business logic tự kiểm tra deadline/nguồn; những công việc cần độ bền dùng scheduler/queue có persistence/retry phù hợp.

## 11. Một keyevent không mô tả dependency giữa các cache dẫn xuất

Redis chứa:

~~~text
product:v3:tenant:acme:id:42
category:v2:tenant:acme:id:7:page:1
search:v2:tenant:acme:q:keyboard:sort:price:page:1
homepage:v4:tenant:acme
~~~

Khi thay giá product 42, `DEL product:...:42` chỉ phát về chính key ấy. Redis không biết:

- Category page nào có sản phẩm 42?
- INSERT/UPDATE sản phẩm có làm đổi tập kết quả query nào?
- Search page nào bị đổi sort/pagination?
- Homepage hay report nào phụ thuộc product 42?

Ngay cả khi message không mất, sự kiện Redis key **không đủ** để vô hiệu hóa mọi kết quả dẫn xuất. Cần dependency tracking/reverse index, group generation, business event với affected groups hoặc TTL fallback. Version của các row trong kết quả không chứng minh đã phản ánh một INSERT/DELETE làm đổi membership.

## 12. Cấu trúc event invalidation nghiệp vụ

~~~json
{
  "eventId": "evt-018a",
  "eventType": "ProductChanged",
  "schemaVersion": 2,
  "tenantId": "acme",
  "aggregateType": "product",
  "aggregateId": "42",
  "committedVersion": 19,
  "changedFields": ["price"],
  "affectedGroups": ["product-detail", "category", "pricing"],
  "committedAt": "2026-12-05T10:00:00Z"
}
~~~

Format do **ứng dụng thiết kế**, không phải Redis tự cấp. Không gửi toàn bộ DTO/PII nếu message chỉ cần invalidation.

| Trường | Mục đích |
| --- | --- |
| `eventId` | Correlation/dedup trong hệ có trạng thái, Pub/Sub vẫn không có replay |
| `tenantId` | Tránh nhầm phạm vi/key giữa tenant |
| `aggregateId` | Nguồn dữ liệu thay đổi |
| `committedVersion` | Mốc version đáng tin để bỏ qua event quá cũ |
| `affectedGroups` | Những cache dẫn xuất/namespace cần làm mới |
| `committedAt` | Đo độ trễ, lưu ý clock skew và semantics |
| `schemaVersion` | Chống consumer hiểu nhầm format sau rolling deploy |

Version phải từ nguồn có thẩm quyền **sau commit**, không lấy một con số tùy ý từ client. Chỉ so version trong cùng miền dữ liệu hoặc watermark có ý nghĩa; không coi version product là watermark của search index.

## 13. After-commit publish vẫn có khoảng hở

Một luồng thường gặp:

~~~text
1. Begin DB transaction.
2. UPDATE product 42.
3. COMMIT -> version 19.
4. DEL Redis L2.
5. PUBLISH ProductChanged v19.
~~~

Tốt hơn invalidation trước commit, nhưng vẫn có **dual-write gap**:

~~~text
T1 DB COMMIT version 19 thành công.
T2 Process crash hoặc mất Redis network trước PUBLISH.
T3 Redis L2 và các JVM L1 chưa nhận event.
~~~

Không thể rollback DB đã commit chỉ vì `PUBLISH` thất bại. Nếu publish trước commit và transaction rollback, consumer có thể xóa không cần thiết hoặc cache lại bản nguồn cũ.

### Transactional outbox

Khi không được mất sự kiện:

~~~text
Trong CÙNG DB transaction:
  UPDATE product version 19.
  INSERT outbox(ProductChanged v19, eventId).
  COMMIT.

Sau commit:
  Outbox relay / CDC đọc event.
  Gửi vào durable log/stream hoặc kênh được thiết kế.
  Consumer xử lý, retry và cập nhật tiến độ.
~~~

Outbox bảo đảm thay đổi bản ghi và record sự kiện commit cùng nhau **nếu thực sự dùng một DB transaction**. Nó không tự bảo đảm exactly-once delivery ở phía consumer: relay có thể gửi lặp, consumer cần idempotent, log cần retention và ACK/replay.

**Quan trọng:** outbox relay chỉ `PUBLISH` lên Pub/Sub thì một listener offline vẫn **không nhận được message quá khứ**. Muốn phục hồi đầy đủ phải có durable consumer path/cursor hoặc reconciliation. Có outbox ở producer chưa đủ chứng minh mọi Caffeine L1 đều nhận thông báo.

## 14. So sánh Pub/Sub và Redis Streams

| Tiêu chí | Redis Pub/Sub | Redis Streams |
| --- | --- | --- |
| Tác dụng chính | Live fan-out tới subscriber online | Lưu entries để đọc/replay nếu còn retention |
| Subscriber offline | Bỏ lỡ | Có thể đọc lại entry còn trong stream |
| Cursor/offset | Không | Stream ID |
| Consumer group/ACK | Không | `XREADGROUP`/`XACK` |
| Pending xử lý lại | Không | PEL/`XPENDING`/`XAUTOCLAIM` theo version |
| Duplicate processing | Không có retry nội tại | Có thể xử lý lại pending; handler cần idempotent |
| Retention | Không lưu message | Phải quản lý trimming, persistence, disk/memory |
| Atomicity với DB ngoài Redis | Không | **Không tự động** |
| Độ phức tạp | Ít state | Phải quản lý ACK, reclaim, dead-letter, lag |

Lệnh minh họa trên Redis được dành riêng cho thử nghiệm:

~~~redis
# Producer append event.
XADD cache:events * type ProductChanged tenant acme product 42 version 19

# Tạo group đọc các event mới sau thời điểm tạo group.
XGROUP CREATE cache:events cache-workers $ MKSTREAM

# Consumer nhận entries mới trong group.
XREADGROUP GROUP cache-workers worker-a COUNT 10 BLOCK 1000 STREAMS cache:events >

# ACK bằng ID thực tế lấy từ XREADGROUP.
XACK cache:events cache-workers 1733392800000-0
~~~

ID trong `XACK` là **ví dụ về định dạng**, không giả định đó là event ID đã được Redis trả trong lượt đọc. Khi triển khai, consumer dùng ID thật, chỉ ACK sau khi áp dụng logic có thể retry/idempotent.

### Bẫy: một consumer group không fan-out tới tất cả JVM

Nếu **mọi JVM có Caffeine L1 riêng** đều cần nhận cùng một invalidate event, thì một consumer group duy nhất có 20 consumers thường **chia các message giữa consumers**, không broadcast mỗi message tới cả 20 JVM. Cần thiết kế **fan-out khác**, mỗi nhóm theo phạm vi độc lập, hoặc để mỗi JVM xác minh version/generation và dùng Pub/Sub làm fast path. Đừng đổi `SUBSCRIBE` sang `XREADGROUP` rồi kết luận broadcast đã bền vững.

### Streams bền đến mức nào?

Stream lưu entries trong Redis, nhưng **khả năng sống sót sau restart/failover** phụ thuộc Redis persistence/replication và chính sách trimming/retention. Nó không tự tạo transaction nguyên tử giữa MySQL/PostgreSQL với Redis. Dùng outbox/CDC khi nguồn nằm ngoài Redis và không được mất sự kiện.

## 15. Chọn Pub/Sub hay durable event path?

~~~mermaid
flowchart TD
    A{Mất invalidation có thể chấp nhận tới TTL có giới hạn?} -->|Có| B[Pub/Sub nhanh + TTL backstop]
    A -->|Không| C{Event phải gắn với DB commit?}
    C -->|Có| D[Outbox hoặc CDC]
    C -->|Không| E[Durable stream/log phù hợp]
    D --> F[Retry/replay, retention, idempotency]
    E --> F
    B --> G[Reconnection clear/reconcile]
    F --> H[Phân phối tới mọi region/instance liên quan]
    G --> H
    H --> I[Version barrier + nguồn đủ mới khi cần]
~~~

Không nhất thiết dùng Streams/Kafka cho **mọi** invalidation: catalog public cho stale tối đa 30 giây có thể dùng Pub/Sub + L1 TTL 30 giây và clear on reconnect. Nhưng quyền truy cập, read-your-writes hay bước chốt giá/tồn kho cần **hợp đồng nhất quán mạnh hơn**, không suy từ message bus nhanh.

## 16. CLIENT TRACKING khác Pub/Sub nghiệp vụ và keyevent

Redis còn có **server-assisted client-side caching** qua `CLIENT TRACKING` ở những phiên bản hỗ trợ. Redis có thể theo dõi key client đọc và gửi **invalidation push** khi key thay đổi, để client cập nhật bản cache local.

Ba cơ chế:

| Cơ chế | Ai xác định đối tượng cần báo? | Điều kiện |
| --- | --- | --- |
| Application `PUBLISH` | Ứng dụng xác định business event | App phải phát đúng sau commit/đủ version |
| Keyspace notifications | Redis xác định Redis key event | Bật đúng notify flags; Pub/Sub vẫn ephemeral |
| `CLIENT TRACKING` | Redis theo dõi những key client đã đọc hoặc tracking theo mode | Client library xử lý push, reconnect và lifecycle |

Client-side tracking có lựa chọn RESP2/RESP3, redirect, broadcast và tracking mode phụ thuộc Redis/client version. **Nó không phải durable log** và không tự biết DB vừa commit nếu Redis key chưa được cập nhật/invalidate. Không có chuyện bật một dòng `CLIENT TRACKING ON` là mọi Caffeine trong mọi JVM tự đồng bộ; client phải nhận push và áp dụng invalidation đúng cách.

Nếu dùng Redis L2 trước Caffeine, tracking có thể là một lựa chọn kỹ thuật với library thích hợp. Vẫn phải thử mất kết nối, thay đổi source ở ngoài Redis, failover và version barrier.

## 17. Redis Cluster và Pub/Sub: phạm vi phát thông điệp

Trong Redis Cluster, cần phân biệt **Pub/Sub truyền thống**, **Sharded Pub/Sub** và **keyspace notifications**:

| Cơ chế | Phạm vi đặc trưng | Vấn đề cần kiểm tra |
| --- | --- | --- |
| `PUBLISH`/`SUBSCRIBE` thường | Redis Cluster hỗ trợ phổ biến thông điệp trên cluster theo semantics Pub/Sub truyền thống | Có overhead liên node; không cung cấp durability |
| `SPUBLISH`/`SSUBSCRIBE` (sharded) | Channel thuộc một hash slot/shard trong Redis 7+ | Publisher/subscriber cần chọn đúng shard/channel, vẫn không replay |
| Keyspace/keyevent notifications | Gắn với những key/events mà **node Redis** đang xử lý | Không mặc nhiên broadcast đầy đủ từ mọi shard tới một subscriber nối một node |
| CLIENT TRACKING | Theo các client connection/key đã đọc theo tracking mode | Redis client library và reconnect/failover phải được xử lý đúng |

Trong sharded Pub/Sub (được giới thiệu từ Redis 7), các lệnh liên quan có thể là:

~~~redis
# Ví dụ sharded Pub/Sub trong cluster hỗ trợ.
SSUBSCRIBE cache:invalidate:{acme}:product
SPUBLISH cache:invalidate:{acme}:product '{"productId":42,"version":19}'
~~~

Hash tag trong tên channel minh họa cách ràng buộc shard/slot. **Sharded Pub/Sub là tối ưu đường phân phối theo shard, không phải durable stream.** Nếu subscriber không kết nối đúng lúc, vẫn có thể bỏ lỡ message.

### Bẫy đặc biệt với keyspace notification trong cluster

~~~text
Redis Cluster có nhiều primary shards.
Key product:42 nằm trên primary shard B.
Ứng dụng PSUBSCRIBE keyevent chỉ qua kết nối tới shard A.
Shard B thực thi DEL/expire/eviction product:42.

Subscriber của shard A không được mặc định nhận event của shard B.
~~~

Cần xem khả năng Redis client kết nối/subscribe tới **mọi node liên quan**, theo dõi resharding, replica promotion và reconnect; hoặc chọn **business event bus độc lập vị trí key**. Không suy rằng một `PSUBSCRIBE __keyevent@0__:*` trên một endpoint bất kỳ đã bao phủ toàn bộ cluster.

### Pub/Sub không tạo thứ tự toàn cục giữa mọi producer

Một kết nối xử lý lệnh theo thứ tự của nó, nhưng **nhiều producer/nhiều shard/nhiều region** không mặc nhiên có một thứ tự business toàn cục phù hợp với commit của DB. Nếu event v20 đến trước v19, consumer phải biết cách không làm ghi lùi hoặc làm hỏng generation.

## 18. Spring Data Redis: lắng nghe invalidation chủ động

Spring Data Redis có `RedisMessageListenerContainer` để đăng ký `MessageListener`. Một service có thể nhận event ứng dụng trên channel cụ thể rồi invalidation local Caffeine:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.Message;
import org.springframework.data.redis.connection.MessageListener;
import org.springframework.data.redis.listener.ChannelTopic;
import org.springframework.data.redis.listener.RedisMessageListenerContainer;

record ProductKey(String tenantId, long productId) {}
record CacheEnvelope<T>(T value, long sourceVersion) {}
record ProductChangedEvent(String tenantId, long productId,
                           long committedVersion) {}

@Configuration
class CacheNotificationConfig {
    @Bean
    RedisMessageListenerContainer cacheListenerContainer(
            RedisConnectionFactory connectionFactory,
            MessageListener productChangedListener) {
        var container = new RedisMessageListenerContainer();
        container.setConnectionFactory(connectionFactory);
        container.addMessageListener(
            productChangedListener,
            new ChannelTopic("cache:invalidate:product"));
        return container;
    }
}
~~~

Listener xử lý payload:

~~~java
final class ProductChangedListener implements MessageListener {
    private final Cache<ProductKey, CacheEnvelope<ProductDto>> l1;
    private final ObjectMapper mapper;

    ProductChangedListener(
            Cache<ProductKey, CacheEnvelope<ProductDto>> l1,
            ObjectMapper mapper) {
        this.l1 = l1;
        this.mapper = mapper;
    }

    @Override
    public void onMessage(Message message, byte[] pattern) {
        try {
            var event = mapper.readValue(
                message.getBody(), ProductChangedEvent.class);
            validateEvent(event);
            l1.invalidate(new ProductKey(
                event.tenantId(), event.productId()));
        } catch (Exception failure) {
            // Không im lặng nuốt lỗi: alert, ghi trạng thái unsafe,
            // thực hiện clear/reconcile theo chính sách của ứng dụng.
            reportInvalidationFailure(failure);
        }
    }
}
~~~

Đoạn Java trên **minh họa kiến trúc**, không phải file độc lập biên dịch: `ProductDto`, `ObjectMapper`, `validateEvent`, `reportInvalidationFailure`, bean registration, các import/lifecycle và policy error do ứng dụng cung cấp. **Không nên để catch-and-log là bước cuối** nếu cache L1 đang phục vụ dữ liệu có yêu cầu consistency; phải đánh dấu cache state không an toàn hoặc có đường reconcile/fallback rõ.

### Các giới hạn triển khai Spring

1. Listener container giúp quản lý subscription/connection lifecycle, **không lưu bền message đã bỏ lỡ**.
2. Subscriber phải sẵn sàng trước khi service nhận traffic nếu correctness phụ thuộc event; vẫn cần xử lý gap lúc reconnect.
3. Callback có thể chạy trong executor/thread do container quản lý; không làm blocking DB call vô hạn ngay trong listener.
4. Deserialize JSON, xác minh tenant/namespace/schema và giới hạn kích thước payload trước xử lý.
5. Nếu container reconnect, cần chính sách **clear/reconcile Caffeine** thay vì chỉ tiếp tục subscribe.
6. Với Redis Cluster, phải xác nhận client/container hỗ trợ đúng topology/subscription mode; không mặc định một connection theo dõi keyspace của mọi node.

## 19. Phát sự kiện từ Spring: sau commit chưa đồng nghĩa bền vững

Một hướng thường dùng:

~~~java
@Service
class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher events;

    @Transactional
    public void changePrice(long productId, long newPrice) {
        long version = repository.updatePrice(productId, newPrice);
        events.publishEvent(
            new ProductChangedEvent("acme", productId, version));
    }
}

@Component
class ProductNotificationPublisher {
    private final StringRedisTemplate redis;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChangedEvent event) {
        redis.convertAndSend(
            "cache:invalidate:product", serialize(event));
    }
}
~~~

Các dependencies/import/method `serialize` được rút gọn để minh họa. Tùy Spring configuration, `@TransactionalEventListener` thường chỉ chạy khi có transaction thích hợp; không dựa vào event khi không có transaction mà chưa kiểm tra `fallbackExecution`. Ngoài ra, `convertAndSend` **không bảo đảm message tới mọi subscriber**, và listener có thể thất bại sau khi DB đã commit.

### Nếu quy trình cần bảo đảm dữ liệu và event cùng tồn tại

Sử dụng outbox trong cùng transaction:

~~~sql
BEGIN;
UPDATE product
  SET price = 149000, version = version + 1
  WHERE tenant_id = 'acme' AND id = 42;
INSERT INTO outbox_events(event_id, kind, aggregate_id, payload)
  VALUES ('evt-018a', 'ProductChanged', 42, '{...}');
COMMIT;
~~~

Đây là SQL minh họa; production phải kiểm soát ID uniqueness, version/readback, tenant và serialize. Relay/CDC tiêu thụ outbox rồi gửi vào cơ chế phân phối **có replay/retry** nếu đó là yêu cầu, không chỉ dựa vào Pub/Sub ephemeral. Những subscriber bị ngắt vẫn cần cách bắt kịp tiến độ sau khi khôi phục.

## 20. Phục hồi subscriber: reconnect không đồng nghĩa state đã đồng bộ

Lựa chọn khi listener rớt kết nối:

| Chính sách | Ưu điểm | Hạn chế |
| --- | --- | --- |
| **Reconnect rồi tiếp tục bình thường** | Đơn giản | Cache L1 có thể giữ bản stale do mất event |
| **Clear toàn bộ L1 sau reconnect** | Chặn phần lớn bản local trước gap | Tạo miss storm; có thể nạp stale từ replica hoặc từ L2 |
| **Epoch/generation check** | Bỏ qua key local thuộc generation cũ | Generation phải đáng tin và kiểm tra tại nơi cho kết quả đủ mới |
| **Durable cursor + replay** | Khôi phục event đã lưu | Cần stream/log retention và fan-out đúng scope |
| **Periodic reconciliation** | Phát hiện divergence khi event mất | Có độ trễ/quét nguồn, phải bounded |
| **TTL L1 ngắn/hard deadline** | Giới hạn tuổi bản copy trong điều kiện đã định | Không bảo đảm ngay sau commit |

### Một reconnection protocol an toàn hơn cho L1

~~~text
1. Đánh dấu local invalidation state là UNSAFE.
2. Trong trạng thái UNSAFE, không dùng L1 hit cho các dữ liệu
   cần version mới; chọn đường đọc đủ mới.
3. Thiết lập subscription lại, bảo đảm handler hoạt động.
4. Clear/reconcile L1 hoặc so sánh generation với nguồn đáng tin.
5. Chỉ sau khi trạng thái đã nhất quán theo contract
   mới đánh dấu SAFE và cho phép L1 hit trở lại.
~~~

**Cẩn trọng race:** vừa clear xong có thể có loader từ trước gap hoàn tất và publish snapshot cũ. Reconnection protocol phải kết hợp **generation/fencing**, không chỉ `invalidateAll()`. Nếu Redis L2 chứa snapshot cũ, L1 có thể nạp lại từ L2, nên cần xem cả L2/source watermark.

## 21. Idempotency và sự kiện đến sai thứ tự

Với thông báo chỉ để **xóa key**, nhận nhiều lần thường an toàn về correctness:

~~~text
invalidate(K) lần 1 -> entry biến mất.
invalidate(K) lần 2 -> vẫn không có entry.
~~~

Nhưng nhận quá nhiều invalidate có thể tăng miss, source load và chi phí. Với **event chứa value** hoặc **group generation**, thứ tự cực kỳ quan trọng:

~~~text
DB commit product version 19, rồi version 20.
Event v20 tới consumer trước v19.
Consumer SET cache v20.
Consumer SET cache v19 muộn -> ghi lùi.
~~~

Để tránh:

- Event có source version thuộc **một miền so sánh được**.
- Store từ chối version thấp hơn hoặc generation cũ bằng check-and-write **nguyên tử** khi cần.
- Consumer xử lý event idempotent, có thể gặp duplicate khi dùng durable retry.
- Nếu event chỉ invalidation, **skip event cũ** sau khi đã thấy mốc mới; không để event trễ liên tục xóa cache mới và tạo thundering herd.
- Nếu đổi group generation, không vô điều kiện `INCR` theo số lần event được giao; duplicate có thể làm churn namespace. Có thể dùng generation xác định từ nguồn/dedup event ID.

Một `GET version` rồi `SET value` tại client không đủ nguyên tử trước writer khác; với Redis có thể dùng script/transaction có điều kiện thích hợp hoặc key generation.

## 22. Stale repopulation: invalidation đúng vẫn có thể cho kết quả sai

~~~mermaid
sequenceDiagram
    participant A as Loader App A
    participant DB as Database
    participant W as Writer
    participant R as Redis L2
    participant B as App B / Caffeine
    A->>DB: Đọc product v18
    W->>DB: COMMIT product v19
    W->>R: DEL product key
    W->>R: PUBLISH invalidate v19
    R->>B: invalidate v19
    DB-->>A: v18 từ snapshot cũ
    A->>R: SET product v18 EX 300
    B->>R: GET product
    R-->>B: v18 (stale)
~~~

Điều gì đã xảy ra? Event **không mất**, L1 B đã xóa thành công. Nhưng loader A bắt đầu trước commit và hoàn thành sau invalidation, **ghi lại bản cũ vào Redis**. B nạp v18 và vẫn vi phạm yêu cầu dữ liệu mới.

Giải pháp cần kết hợp:

1. **Source version / generation:** loader mang mốc khi bắt đầu và chỉ publish nếu không vượt qua ranh giới invalidation.
2. **Version-aware publication:** không ghi đè Redis v19 bằng v18.
3. **Read-your-writes barrier:** user vừa commit v19 sẽ không nhận cached v18.
4. **Primary/replica watermark:** nếu loader đọc replica chưa theo kịp, phải chờ giới hạn hoặc route nguồn đủ mới.
5. **After-commit events:** tránh phát thông báo từ transaction chưa commit.

Đồng bộ loader theo key trong Caffeine hoặc Redis lock chỉ giảm số lượng load trùng, **không tự giải quyết cuộc đua thời gian này**.

## 23. TTL như lớp bảo vệ cuối: phải hiểu đúng giới hạn

Một chiến lược eventual consistency thường là:

~~~text
On commit:
    DEL Redis L2 + PUBLISH invalidation.

On each JVM:
    Caffeine L1 expireAfterWrite(30s).

On reconnect:
    Đánh dấu unsafe, clear/reconcile local state.
~~~

Nếu event bị bỏ lỡ, một L1 entry có TTL **30 giây tính từ lần ghi vào L1** thường sẽ không được phục vụ quá 30 giây sau lần fill ấy, giả sử cache không bị tái điền cùng snapshot cũ và không dùng sliding TTL. Nhưng điều đó **không tự đảm bảo dữ liệu không stale quá 30 giây từ DB commit**:

1. Nếu L1 hết hạn rồi nạp lại từ Redis L2 vẫn chứa version cũ, stale window tiếp tục.
2. Nếu source loader đọc replica đang trễ, một cache miss có thể nạp lại data stale.
3. Nếu TTL đặt lại khi promote L2→L1, bản sao có thể sống **quá hard freshness deadline**.
4. Nếu dùng `expireAfterAccess`/`GETEX`, một hot key có thể liên tục gia hạn idle TTL.
5. Nếu Pub/Sub mất event cập nhật quyền, bất kỳ stale window nào cũng có thể không chấp nhận được.

### Hard deadline và version

Envelope cache có thể mang:

~~~json
{
  "sourceVersion": 19,
  "validatedAt": "2026-12-05T10:00:00Z",
  "hardDeadline": "2026-12-05T10:05:00Z",
  "payload": {"id":42,"price":149000}
}
~~~

Khi L2 chuyển sang L1, **giữ nguyên hardDeadline** và giới hạn TTL mới bằng thời gian hợp lệ còn lại. `validatedAt` là thời điểm dữ liệu được xác minh trên nguồn/snapshot theo contract, không được tự đặt lại khi cache hit. Với nguồn replica trễ, chỉ timestamp không chứng minh dữ liệu đã mới nhất; cần commit position hoặc version/watermark phù hợp.

### Công thức giới hạn TTL theo deadline chung

\[
T_{\mathrm{L1,eff}} =
\max(0,\min(T_{\mathrm{L1,config}},
\mathrm{hardDeadline}-\mathrm{now}-\delta))
\]

`δ` là safety margin cho clock skew/latency. Nếu không còn deadline, **không cache snapshot như fresh**, ngay cả khi Redis key còn.

## 24. Read-your-writes không thể chỉ trông vào event

User gửi PUT:

~~~text
PUT product 42, DB commit version 19.
Response PUT trả committedVersion=19.

GET kế tiếp đi sang App B:
  B L1 có version 18 vì Pub/Sub event chưa tới.
  Nếu không có version check, B có thể trả version 18.
~~~

Với read-your-writes (RYW), một yêu cầu của cùng session/đối tượng phải đọc thấy ít nhất version vừa commit:

~~~java
boolean canServe(
        CacheEnvelope<ProductDto> cached,
        long requiredVersion,
        Instant now) {
    return cached != null
        && cached.sourceVersion() >= requiredVersion
        && now.isBefore(cached.hardDeadline());
}
~~~

Đoạn code cần được áp dụng trên **cả L1 lẫn L2**, không chỉ một tầng. Nếu cache thấp version, load từ primary hoặc read replica đã áp dụng tới mốc yêu cầu, hoặc trả lỗi tạm thời theo contract nếu không có nguồn đủ mới.

### Những điều version barrier không tự bảo vệ

- Client cần token/version đáng tin, gắn đúng aggregate/tenant; không nhận version giả.
- Với query tổng hợp, version của product 42 không đủ chứng minh membership của một query phân trang; cần query/snapshot generation.
- Một request không mang version có thể theo eventual consistency contract riêng; đừng tuyên bố toàn hệ thống linearizable chỉ vì có RYW cho một số request.
- Version của hai aggregate khác nhau không mặc nhiên so sánh được.

Pub/Sub làm stale window **thường ngắn hơn**, còn version barrier tạo bảo đảm **trong request yêu cầu nhất quán**.

## 25. Bảo mật: channel và tên key cũng có thể nhạy cảm

Redis Pub/Sub không phải một kênh công khai mặc định, nhưng message có thể bị đọc bởi client có quyền subscribe thích hợp. Keyspace notifications còn có thể phát **tên key**:

~~~text
__keyevent@0__:del
  payload = user:email:somebody@example.com:permissions
~~~

Ngay cả khi value không được gửi, **tên key có thể chứa PII hoặc thông tin nghiệp vụ**. Cần:

1. Key namespace không chứa secret/token, tránh đưa email/số giấy tờ thô vào key.
2. Redis ACL/permission phù hợp cho subscribe/publish; giới hạn channel pattern.
3. TLS và kết nối không bị lộ mạng công cộng.
4. Event payload tối giản: tenant, aggregate ID, version, group — không gửi DTO nhạy cảm.
5. Schema validation, giới hạn kích thước message, chống payload không hợp lệ.
6. Tránh dùng listener để chạy thao tác privileged từ những trường do publisher không tin cậy cung cấp.
7. Phân tách tenant/region đúng khi invalidate, nhất là trong hệ thống multi-tenant.
8. Không log nguyên message chứa thông tin nhạy cảm hoặc dùng raw key làm metric label.

### Đừng dùng Pub/Sub như lệnh xóa tùy ý không xác thực

Nếu subscriber nhận:

~~~json
{"key":"*"}
~~~

rồi diễn giải ký tự `*` thành pattern để quét/xóa toàn bộ namespace, một publisher sai hoặc bị chiếm quyền có thể gây **mass invalidation** và stampede. Event schema nên chỉ cho phép định danh đã xác thực, whitelist group được xóa và giới hạn số thao tác; không dùng input message để thực thi script Redis tùy ý.

## 26. Tải hệ thống: event storm có thể làm cache tệ hơn

Giả sử mỗi giây có 2.000 ghi sản phẩm, mỗi commit phát một invalidate event. Với 30 app instances:

~~~text
2.000 events/s × 30 listeners
= 60.000 event deliveries/s tới các JVM (mô hình đơn giản).
~~~

Những event này còn có deserialize, channel routing, kiểm tra key và invalidation Caffeine. Nếu mỗi invalidation làm key nóng miss rồi nạp lại nguồn, DB QPS có thể tăng **dù Redis Pub/Sub rất nhanh**.

### Những cách giảm chi phí

- **Coalesce/batch** nhiều thay đổi cùng aggregate trong cửa sổ ngắn nếu freshness contract cho phép.
- **Version-aware ignore**: event version thấp hơn mốc đã xử lý không cần làm mất value mới.
- **Group generation** cho tập key phụ thuộc rộng, tránh quét hàng triệu cache keys từng lần update; kiểm soát duplicate generation.
- **Selective invalidation**: chỉ xóa key/nhóm thực sự phụ thuộc, không `invalidateAll` mỗi khi có một update.
- **Backpressure ở consumer**: không chạy blocking DB load trong callback nhận Pub/Sub.
- **Rate limit refresh/warm-up** sau những thay đổi hàng loạt.
- **Deduplication và idempotency** cho đường event bền vững có khả năng replay.

Một thông báo rất nhỏ có thể khiến hàng nghìn cache misses. Chi phí cần đo là **fan-out và downstream work**, không chỉ byte payload message.

## 27. Metrics và cảnh báo cho invalidation pipeline

| Chỉ số | Định nghĩa hữu ích | Lưu ý |
| --- | --- | --- |
| `pubsub_publish_attempts_total` | Producer cố gửi bao nhiêu lần | Không đồng nghĩa consumer nhận |
| `pubsub_publish_errors_total` | Producer gặp lỗi Redis/network | Không chứng minh không có gap sau crash |
| `subscriber_connection_state` | CONNECTED/DISCONNECTED/RESUBSCRIBING | Phát hiện cửa sổ mất sự kiện |
| `subscriber_disconnect_seconds` | Tổng thời gian listener không nhận message | Không đo được message mất nếu không có log nguồn |
| `invalidation_events_received_total` | Consumer thấy bao nhiêu event | Không được suy nhận đủ nếu thiếu expected count |
| `invalidation_events_applied_total` | Listener xóa/cập nhật local key | Đếm riêng event nhận và event áp dụng |
| `invalidation_parse_errors_total` | Message sai schema/payload | Cần policy fail-safe/reconcile |
| `commit_to_invalidation_lag_seconds` | Khoảng từ source commit tới xử lý tại node | Cần event timestamp đáng tin hoặc version correlation |
| `cache_version_rejected_total` | L1/L2 hit thấp hơn minVersion | Thể hiện đường đọc không tin mù quáng cache |
| `reconnect_cache_reconciliation_total` | Số lần clear/reconcile sau gap | Thấy chi phí phục hồi |
| `stale_read_detected_total` | Request phát hiện stale dựa trên nguồn/version | Cần tiêu chí xác minh thực, không tự suy từ TTL |
| `origin_load_qps` | Load nguồn sau invalidate/miss | Bắt event storm hoặc miss amplification |
| `l1_hit_rate`, `l2_conditional_hit_rate` | Hit theo từng tầng | L2 denominator là số L1 miss |
| `consumer_backlog/lag` | Với Streams/log có cursor | Pub/Sub không có backlog để đo |

**Không thể đo “đã mất đúng N Pub/Sub events” chỉ bằng cách lấy consumer received count**, vì subscriber offline không có lịch sử để biết chắc bao nhiêu event đã được phát. Nếu cần phát hiện gap, dùng source sequence/version hoặc durable log/outbox và reconciliation.

### Gợi ý alert

- Listener mất kết nối lâu hơn TTL/freshness budget được công bố.
- Có parsing/error trong handler nhưng cache vẫn đánh dấu SAFE.
- `commit-to-invalidation lag` p99 vượt ngưỡng.
- Reconnect liên tục kèm `invalidateAll` dẫn tới origin QPS tăng.
- Durable stream pending/retention sắp mất event cần replay.
- Source version barrier reject tăng đột biến trong một region.
- Redis CPU/network tăng sau khi bật quá nhiều nhóm keyspace notifications.

Đặt label ở mức service, cache group, region, loại event/error, không gắn raw user/key.

## 28. Kiểm thử mất kết nối Pub/Sub đúng bản chất

Một bài integration test có thể dùng Redis test instance và hai application/cache instances:

~~~text
Given:
  App A, App B kết nối Redis Pub/Sub.
  Caffeine-B đang có product:42 version 18.
When:
  Ngắt kết nối subscriber của B mà không xóa Caffeine-B.
  Writer A commit product:42 version 19.
  A phát Pub/Sub invalidation version 19.
  Kết nối B trở lại.
Then:
  Không giả định B nhận lại message đã mất.
  B phải thực hiện chính sách reconnect/TTL/version check.
  GET với minVersion=19 không được trả version 18.
~~~

Test này quan trọng vì một test chỉ phát message khi tất cả listener đang online sẽ cho **ảo giác Pub/Sub hoàn toàn đáng tin**.

### Test keyspace notifications

~~~text
Given:
  notify-keyspace-events được bật đúng E + x + e.
  Client đã subscribe __keyevent@0__:expired và :evicted.
When:
  Key X SET EX 1; chờ điều kiện expiry trong test.
  Key Y bị eviction do memory pressure trong Redis test riêng.
Then:
  Quan sát payload tên key khi event được phát.
  Không assert event expired xảy ra chính xác ở t=1.000 ms.
  Không nhận định DEL, expired và evicted là cùng business event.
~~~

Nếu một key bị xóa trước TTL, test **không được đòi** `expired` cũng phải xuất hiện. Test với Redis Cluster cần xem event của shard chứa key; một subscriber tới sai shard không phải bằng chứng feature hỏng.

### Test durable replay

~~~text
Given:
  Stream cache:events chứa event v19; consumer B offline.
When:
  B online trở lại trước khi entry bị trim và storage còn dữ liệu.
Then:
  B có thể đọc ID chưa xử lý theo cursor/group đã thiết kế.
  B xử lý idempotent rồi ACK.
  Nếu event được giao lại, không làm cache ghi lùi version.
~~~

Đừng chỉ test happy-path ACK. Cần crash sau apply nhưng trước ACK, backlog dài, consumer đổi owner, trim retention và snapshot source diverged.

## 29. Ma trận lỗi và chaos drill trong Redis phân tán

| Tình huống | Kỳ vọng và giới hạn cần kiểm chứng |
| --- | --- |
| Subscriber offline lúc publish | Không có replay Pub/Sub; TTL/reconcile/version bảo vệ |
| Subscriber online nhưng handler ném exception | Không báo đã xử lý thành công; alert và fail-safe local cache |
| Publisher crash sau DB commit, trước publish | Outbox/CDC phát hiện event chưa giao nếu contract cần |
| Publisher publish trước DB commit rồi rollback | Không để cache giữ trạng thái transaction chưa commit |
| Reconnect rồi clear Caffeine | Chặn loader cũ publish stale bằng generation |
| Redis L2 đã bị `DEL`, L1 vẫn giữ value | Không tuyên bố mọi JVM đã đồng bộ chỉ vì DEL thành công |
| Read replica trễ sau invalidation | Không cache lại snapshot thấp hơn required version |
| Event v20 đến trước v19 | Không SET value v19 ghi lùi v20 |
| Event duplicate sau retry Streams | Consumer idempotent; không tăng generation vô hạn |
| Một shard Redis Cluster đổi primary | Subscription/keyevent coverage được thiết lập lại phù hợp |
| Sharded Pub/Sub subscribe nhầm channel/slot | Không tự giả định broadcast tới toàn cluster |
| Key `SET EX 1` nhưng không phát expired đúng một giây | Không dùng notification làm scheduler chính xác |
| Key bị eviction trước TTL | Chỉ event evicted phù hợp, không bắt buộc expired |
| Cache key bị `DEL` nhưng không có DB update | Event Redis không được suy thành ProductChanged |
| Keyspace notify config khác giữa các node | Không lấy một node làm bằng chứng cả cluster |
| Event burst 10.000 thay đổi/s | Consumer CPU, Redis network và DB miss budget nằm trong giới hạn |
| Subscriber nhận payload quá lớn/schema lạ | Validate, đo lỗi, không thực thi lệnh xóa tùy ý |
| Cross-tenant event sai key | Không xóa/cache nhầm tenant hoặc tiết lộ thông tin |
| Reconnect sau outage dài hơn TTL | Không dùng snapshot stale chỉ vì có object L1 chưa được dọn |
| Stream entry bị trim trước khi replay | Có cơ chế phát hiện khoảng hở và full reconciliation |

### Chaos drill có giới hạn

1. Chỉ thực hiện trên môi trường thử nghiệm/canary có quyền vận hành.
2. Ngắt riêng **connection subscriber** thay vì tắt Redis shared của toàn nhóm.
3. Phát một update có event ID và version xác định; khẳng định Pub/Sub **không replay** tới client đến muộn.
4. Thử reconnect protocol: trạng thái UNSAFE → resubscribe → reconcile → SAFE.
5. Giữ source loader v18, commit v19 và thả loader v18 sau event; kiểm tra stale repopulation guard.
6. Với durable log, crash consumer sau apply nhưng trước ACK; xác minh idempotency.
7. Mô phỏng event storm trong ngân sách tải có kiểm soát; đo Redis CPU, Caffeine hit và origin QPS.
8. Kiểm tra hoạt động đúng sau khi scale up/down hoặc replica promotion.

Không dùng `FLUSHALL`, `FLUSHDB`, tải hàng triệu key hoặc cắt mạng production một cách tùy tiện để kiểm thử. Kết quả test cần có trace/event ID, version, thời điểm và scope để đối chiếu.

## 30. Case study: một thông báo bị mất làm giá cũ tồn tại lâu

**Bối cảnh giả định:**

~~~text
Ứng dụng 12 pods:
  Caffeine L1 mỗi pod, expireAfterAccess(10 phút).
  Redis L2 chung, SET EX 5 phút.
  Mỗi DB commit: DEL Redis + PUBLISH invalidation.
  Read path: L1 hit thì trả ngay, không kiểm tra source version.
~~~

### Sự cố

~~~text
10:00 App B nạp sản phẩm version 18 vào Caffeine.
10:01 B mất kết nối Pub/Sub nhưng vẫn phục vụ HTTP.
10:02 DB commit version 19; A DEL Redis + PUBLISH.
10:02 B không nhận sự kiện, vẫn giữ v18.
10:03 B reconnect, chỉ SUBSCRIBE lại.
10:09 B vẫn có thể hit v18 do expireAfterAccess,
      vì mỗi lượt đọc hot key gia hạn idle TTL.
~~~

**Vì sao Redis L2 TTL 5 phút không cứu được?** B đang hit Caffeine L1 và không gọi Redis. Caffeine `expireAfterAccess` chỉ hết hạn khi idle đủ lâu, nên key nóng có thể tồn tại rất lâu mà không được kiểm tra nguồn.

### Phân tích nguyên nhân gốc

1. Xem Pub/Sub message là **delivery guarantee**, dù chỉ live.
2. Reconnect không clear/reconcile local cache.
3. Không có hard source freshness deadline hoặc version barrier trên L1.
4. L1 dùng sliding TTL cho dữ liệu cần tái xác minh.
5. Không đo disconnect gap và commit-to-invalidation lag theo pod.

### Hướng cải tiến theo mức bảo đảm

**Mức 1 — chấp nhận eventual consistency có giới hạn:** dùng `expireAfterWrite` hoặc hard deadline đáng tin, event fast path, clear/reconcile sau disconnect. Đo stale window và giới hạn origin load khi cache đồng loạt cold.

**Mức 2 — bảo đảm read-your-writes:** PUT trả committed version; GET session dùng `minimumVersion` và bỏ qua L1/L2 thấp hơn, route primary/replica đủ watermark nếu cần.

**Mức 3 — event không được bỏ sót:** outbox/CDC + durable stream/log, replay và idempotent consumers; đảm bảo **fan-out tới mọi cache holder** hoặc thiết kế generation check. Tuy vậy vẫn cần chống loader cũ, transaction boundary và source replica lag.

### Đánh giá thành công

Không chỉ kiểm tra “tất cả pods nhận event trong ca bình thường”. Cần chứng minh:

- Khi pod offline rồi reconnect, nó không dùng L1 v18 sai contract.
- Không có v18 được publish lại sau khi v19 commit.
- Origin QPS sau clear/reconciliation không vượt budget.
- Redis/event-bus CPU và callback latency nằm trong giới hạn.
- p95/p99 request, stale/version reject và bộ nhớ mỗi pod đạt SLO.

## 31. Bài tập tình huống có hướng giải

### Bài A — Pub/Sub có thể replay không?

Một subscriber offline lúc 10:00, publisher gửi năm thông điệp lúc 10:01, subscriber reconnect lúc 10:02. Nó `SUBSCRIBE` lại cùng channel. Nó có lấy được năm message cũ không?

**Gợi ý:** không. Redis Pub/Sub không lưu backlog. Dùng durable stream/log với retention hoặc reconcile từ nguồn, tùy contract.

### Bài B — Keyevent expired và tác vụ đúng giờ

Ứng dụng muốn gửi email **chắc chắn** đúng lúc một Redis key hết TTL. Có nên chỉ nghe `__keyevent@0__:expired`?

**Gợi ý:** không. Expiration có thể được phát trễ hoặc mất lúc subscriber offline; key có thể bị xóa bởi cách khác. Dùng durable scheduler/workflow và nguồn trạng thái có thẩm quyền.

### Bài C — DEL đã xong mà node vẫn trả stale

Writer đã `DEL` Redis thành công. App B đọc Caffeine L1 version 7 dù DB có version 8. Điều này có mâu thuẫn với Redis không?

**Gợi ý:** không. Caffeine L1 ở JVM khác là bản sao riêng; cần invalidation event, version barrier/TTL/reconcile.

### Bài D — Outbox rồi Pub/Sub đã đủ?

Một DB transaction ghi row và outbox. Relay lấy outbox rồi `PUBLISH` Redis. App B offline đúng lúc publish. Có thể khẳng định B chắc chắn đã xử lý event vì outbox bền vững không?

**Gợi ý:** không. Outbox giữ sự kiện ở phía producer, nhưng Pub/Sub không replay tới B. Cần durable consumer cursor/fan-out hoặc reconciliation.

### Bài E — Một Streams group cho 20 JVM

20 JVM đều có local Caffeine. Mọi JVM là một consumer trong **cùng Redis Streams consumer group**. Một sự kiện v19 có được giao đến cả 20 JVM không?

**Gợi ý:** thường không. Group chia các entries giữa consumers; phải thiết kế fan-out hoặc version/generation validation để mọi local cache được đồng bộ.

### Bài F — Event sau commit và stale loader

Loader A đọc v18. Writer commit v19, invalidate Redis và Pub/Sub tới mọi JVM. A sau đó ghi v18 vào Redis. Pub/Sub có mất message không?

**Gợi ý:** không cần mất event vẫn có lỗi **stale repopulation**. Cần generation/fencing, version-aware write và nguồn đủ mới.

### Bài G — Tại sao một PSUBSCRIBE không đủ với Redis Cluster?

Redis Cluster có ba primary shards. Bạn chỉ subscribe `__keyevent@0__:*` qua node A, nhưng key nằm ở B. Có thể khẳng định nhận mọi Redis keyevent toàn cluster không?

**Gợi ý:** không. Keyspace notifications gắn với node phát sự kiện; kiểm tra topology, subscribe các node thích hợp hoặc phát event nghiệp vụ trên kênh độc lập.

### Bài H — Đọc thấy ghi vừa thực hiện

User commit product version 19 tại A, GET tại B vẫn thấy cache version 18. L1 TTL 30 giây và event bình thường rất nhanh. Có bảo đảm read-your-writes không?

**Gợi ý:** không. Dùng session minimumVersion=19, từ chối cache 18 và đọc nguồn đạt mốc khi cần.

### Bài I — Session nhiều tenant

Channel `cache:invalidate:*` chứa raw email trong Redis key, listener có quyền subscribe quá rộng. Những rủi ro nào?

**Gợi ý:** keyspace notification có thể lộ PII, sự kiện giả có thể kích hoạt mass invalidation và tenant data leak. Dùng ACL/channel scope, key không chứa PII, event schema validation, tenant isolation.

### Bài J — Tính fan-out

5.000 business events/giây, mỗi event được 16 JVM subscribers xử lý. Trong mô hình bỏ qua retry, khoảng bao nhiêu event deliveries trên tất cả JVM mỗi giây? Điều gì cần đo?

**Gợi ý:** khoảng **80.000 deliveries/giây**. Đo consumer CPU, deserialize errors, local invalidation rate, origin QPS, Redis network, event gap và p99.

### Bài K — Chọn Pub/Sub hay Streams

Catalog public chấp nhận stale 20 giây, còn quyền truy cập cần hiệu lực ngay sau commit. Có nên dùng cùng một Pub/Sub-only policy?

**Gợi ý:** không. Catalog có thể dùng fast-path Pub/Sub + TTL/reconcile; quyền cần cơ chế nhất quán có thẩm quyền/version barrier hoặc fail closed, và đường delivery đáng tin khi thực sự phụ thuộc event.

### Bài L — Snapshot query tổng hợp

Một query search trả danh sách 10 sản phẩm; tất cả có sourceVersion ≥19. Product mới vừa được insert nhưng chưa nằm trong danh sách. Có thể khẳng định query đã đạt watermark 19 không?

**Gợi ý:** không. Version của các item hiện diện không chứng minh membership/sort/page đã phản ánh INSERT. Cần index/snapshot/group watermark và invalidation theo dependency.

## 32. Checklist thiết kế và triển khai production

- [ ] Xác định **Pub/Sub là at-most-once**, không có ACK/replay; ghi điều này vào consistency contract.
- [ ] Phân biệt `PUBLISH` nghiệp vụ với keyspace/keyevent notifications tự động của Redis.
- [ ] Không dùng `expired` làm scheduler chính xác hay `evicted` làm bằng chứng DB thay đổi.
- [ ] Bật đúng `notify-keyspace-events` flags nếu cần; đo CPU/network và xác minh trên đúng node/version.
- [ ] Không giả định subscribe một node nhận mọi keyspace event của Redis Cluster.
- [ ] Phân biệt Pub/Sub thường và sharded Pub/Sub (Redis 7+) nhưng đều không durable.
- [ ] Không dùng `PUBLISH` reply count làm ACK ứng dụng đã invalidate.
- [ ] Thiết kế event ID, schema, tenant/aggregate ID, committedVersion và affected groups.
- [ ] Event nghiệp vụ phát sau commit; outbox/CDC nếu không được mất event khi producer crash.
- [ ] Nếu dùng Streams, có retention, consumer cursor/ACK/retry, idempotency và đúng **fan-out scope**.
- [ ] Không giả định một consumer group chia việc sẽ gửi mọi event cho mọi JVM.
- [ ] Xác minh spring listener container reconnect, executor, schema validation, health/readiness.
- [ ] Khi subscriber disconnect, cache L1 có trạng thái UNSAFE, clear/reconcile theo contract.
- [ ] Không bật lại local HIT khi chưa kiểm tra loader cũ/republication từ source replica trễ.
- [ ] TTL L1 và Redis L2 có hạn cứng; không reset source age khi copy qua tầng.
- [ ] Không dùng `expireAfterAccess`/`GETEX` làm freshness deadline duy nhất.
- [ ] Read-your-writes yêu cầu version barrier/nguồn đủ watermark, không chỉ dựa vào Pub/Sub.
- [ ] Source version/generation và atomic conditional publication chống stale repopulation.
- [ ] Derived caches có dependency tracking hoặc group generation, không suy toàn bộ từ một Redis keyevent.
- [ ] Negative cache/ABSENT được invalidate khi INSERT, không biến timeout thành ABSENT.
- [ ] Listener handler idempotent, xử lý duplicate/out-of-order trong durable path.
- [ ] Pub/Sub channel và Redis keys không chứa PII/token; dùng ACL, TLS, tenant isolation.
- [ ] Không cho payload message điều khiển wildcard mass delete tùy ý.
- [ ] Giới hạn fan-out, event storm, callback concurrency và source load sau invalidation.
- [ ] Theo dõi disconnected duration, publish/receive/apply events, version reject, reconciliation và origin QPS.
- [ ] Không suy số message mất từ Redis subscriber counters nếu không có expected sequence/log nguồn.
- [ ] Test offline/reconnect, event gap, Redis failover, cluster resharding, TTL expiry, eviction và stale loader.
- [ ] Redis/Java/Spring version cụ thể được xác minh trước khi áp dụng feature/config.
- [ ] Có runbook, rollback, chaos drill ở môi trường được phép, không xóa toàn bộ production cache để kiểm thử.

## Tổng kết

**Redis Pub/Sub rất hữu ích để phân phối invalidation nhanh**, đặc biệt khi nhiều JVM có Caffeine L1 và cùng dùng Redis L2. Nhưng Pub/Sub có **at-most-once delivery, không lưu message cho subscriber offline, không ACK hoặc replay**, nên `PUBLISH` thành công **không chứng minh** mọi node đã xóa bản local. **Keyspace/keyevent notifications** giúp quan sát `SET`, `DEL`, `expired`, `evicted` nhưng vẫn chạy qua Pub/Sub; chúng mô tả **Redis key lifecycle**, không phải commit của database, không có version nghiệp vụ và không phải scheduler đúng giờ.

Muốn dùng đúng, hãy xem Pub/Sub là **fast path** bên cạnh TTL/hardDeadline, reconnection clear/reconciliation và version barrier. Nếu yêu cầu không được mất event, cần **transactional outbox/CDC và durable stream/log với replay, idempotency và fan-out đúng phạm vi**, thay vì chỉ đổi channel. Ngay cả khi event tới đủ, vẫn phải chống **stale repopulation, read replica lag, transaction chưa commit và query dependency**. Hãy đánh giá bằng **độ trễ từ commit đến cache hết bản cũ, source version thực tế, subscriber gap, origin QPS, CPU/network và API p95/p99**, không chỉ tốc độ nhận message.
