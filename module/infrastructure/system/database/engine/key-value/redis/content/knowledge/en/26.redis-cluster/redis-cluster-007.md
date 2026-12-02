# Thêm nút, phân phối lại slot và di chuyển dữ liệu trong Redis Cluster

Khi một Redis Cluster sắp hết RAM hoặc một nhóm primary xử lý quá nhiều request, việc **thêm một Redis instance** chưa tự làm dữ liệu được trải đều. Redis Cluster định tuyến key bằng **hash slot**; một primary mới gia nhập thường **chưa sở hữu slot nào**, vì vậy nó chưa gánh tải dữ liệu cho tới khi có thao tác **resharding** hoặc **rebalancing**. Trong quá trình di chuyển, application vẫn có thể đọc/ghi, nhưng phải xử lý đúng những trạng thái tạm thời như `ASK`, `MOVED` và một số lỗi cần thử lại.

Bài này giải thích toàn bộ chuỗi công việc:

1. **Add node:** đưa một Redis node mới vào topology Cluster, xác thực kết nối cluster bus và membership.
2. **Reshard/rebalance:** chuyển quyền sở hữu một số trong **16.384 hash slot** từ primary hiện tại sang primary mới.
3. **Key migration:** chuyển những key thuộc slot đang di chuyển, phối hợp trạng thái `MIGRATING` / `IMPORTING`, sau đó hoàn tất ownership và cập nhật client routing.
4. **Post-change validation:** kiểm tra slot coverage, dữ liệu, replica, latency, tài nguyên và khả năng phục hồi nếu thao tác bị gián đoạn.

Chủ đề thuộc chương **Redis Cluster** của mô-đun Redis dành cho phát triển và vận hành hệ thống: thiết kế key/hash tag, String/Hash/Set/Sorted Set/Streams, TTL, replication, giao dịch, Lua, Java client và chẩn đoán hiệu năng. Đây là bài hướng dẫn hiểu cơ chế và vận hành có kiểm soát, không phải runbook cho phép thực hiện thay đổi trực tiếp trên production khi chưa có phê duyệt.

> **Phạm vi phiên bản:** Quy trình dùng `redis-cli --cluster add-node/reshard/rebalance` và trạng thái `CLUSTER SETSLOT` áp dụng cho nhiều bản Redis Cluster, bao gồm Redis 7.x dùng trong lab. Redis Open Source 8.4 bổ sung cơ chế **atomic slot migration** bằng `CLUSTER MIGRATION`; đó là chức năng riêng, không được giả định có trên Redis 7.x. Trước khi vận hành, kiểm tra phiên bản của Redis server, `redis-cli` và Java driver.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ giữa **key, hash tag, hash slot, primary và replica**.
2. Nêu được vì sao thêm primary mới với **0 slot** chưa tạo phân phối dữ liệu tự động.
3. Phân biệt `CLUSTER MEET`, `redis-cli --cluster add-node`, `reshard`, `rebalance` và `CLUSTER REPLICATE`.
4. Mô tả các pha di chuyển slot với `IMPORTING`, `MIGRATING`, `MIGRATE` và `CLUSTER SETSLOT ... NODE`.
5. Giải thích lúc nào client gặp `ASK` thay vì `MOVED`, và nguyên nhân `TRYAGAIN` khi nhiều key cùng slot đang chuyển.
6. Đánh giá ảnh hưởng tới TTL, multi-key command, transaction, Lua script và Redis Cluster client trong thời gian resharding.
7. Chọn lượng slot cần chuyển và hiểu vì sao **cân slot đều không chắc cân RAM/QPS đều**.
8. Chuẩn bị checklist nguồn lực và giám sát để tránh migration gây quá tải primary/replica.
9. Sử dụng các lệnh `CLUSTER INFO`, `CLUSTER NODES`, `CLUSTER SHARDS`, `CLUSTER KEYSLOT`, `CLUSTER COUNTKEYSINSLOT` và Cluster Manager để kiểm tra.
10. Thực hành Docker lab gồm 3 primary, 3 replica và 1 primary mới; tạo dữ liệu, chuyển slot, đọc lại và xem topology.
11. Dùng Java Lettuce cluster-aware client với topology refresh, tránh hard-code slot-to-node.
12. Xây phương án khắc phục khi migration bị ngắt, có key lớn, thiếu RAM hoặc client báo lỗi liên tục.

## 2. Nền tảng: 16.384 hash slot

Redis Cluster chia keyspace thành **16.384 slot**, được đánh số từ **0 tới 16383**. Trong cách định tuyến thông thường:

\[
\operatorname{slot}(\text{key})
=\operatorname{CRC16}(\text{key})\bmod 16384
\]

Mỗi slot có một **primary chủ sở hữu** tại một thời điểm theo cấu hình Cluster. Các replica không độc lập sở hữu những slot mới; chúng nhân bản dữ liệu từ primary và có thể được promote nếu primary lỗi.

Ví dụ:

```text
Primary A: slots    0–5460        (5461 slots)
Primary B: slots 5461–10922       (5462 slots)
Primary C: slots 10923–16383      (5461 slots)

Total: 5461 + 5462 + 5461 = 16384 slots
```

Các dải trên là mô hình minh họa, không phải một trạng thái được bảo đảm ở mọi lần `--cluster create`. Redis thực tế có thể phân bổ những dải khác.

### 2.1. Slot không phải shard vật lý riêng

Một slot có thể chứa **0, 1 hoặc rất nhiều key**. Redis không tạo 16.384 database độc lập; slot là đơn vị định tuyến **tập hợp các key** để có thể chuyển quyền quản lý sang primary khác.

Ví dụ:

```bash
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT user:42:profile
redis-cli -c -h 127.0.0.1 -p 7000 CLUSTER KEYSLOT user:42:settings
```

Hai key có thể rơi vào các slot khác nhau dù cùng prefix `user:42:`.

### 2.2. Hash tag: đặt nhiều key vào cùng slot có chủ đích

Nếu tên key có cặp ngoặc nhọn hợp lệ với nội dung không rỗng, Redis tính slot theo phần bên trong hash tag:

```text
order:{1001}:state
order:{1001}:events
order:{1001}:lock
```

Ba key này có cùng slot vì cùng tag `{1001}`. Nhờ đó một số lệnh nhiều key như `MGET`, `RENAME` hay transaction có thể dùng chúng trong cùng phạm vi Cluster nếu các ràng buộc khác được đáp ứng.

**Đánh đổi:** ép mọi key hệ thống vào một tag như `{global}` có thể tạo **hot slot**, khiến thêm nhiều primary cũng không phân bố được tải của tag đó. Không thiết kế hash tag chỉ để né `CROSSSLOT` mà bỏ qua khả năng scale.

### 2.3. Node ID và config epoch

- **Node ID:** định danh Redis Cluster node, thường được hiển thị trong `CLUSTER NODES` hoặc `CLUSTER MYID`. Không phải IP hay hostname.
- **Config epoch:** thông tin về thế hệ cấu hình giúp Cluster giải quyết và lan truyền quyền sở hữu slot.
- **Node address:** endpoint dùng kết nối và gossip, có thể thay đổi khi chạy trong container/VM.
- **Slot owner:** primary được Cluster gán slot, không phải replica đang chứa bản sao key.

Khi reshard, phải chuyển ownership bằng **node ID đích**, không đơn giản là sao chép key tới một IP rồi đổi cấu hình client.

## 3. Bốn thao tác hay bị nhầm

| Thao tác | Mục tiêu | Có chuyển key ngay? | Lưu ý |
| --- | --- | --- | --- |
| `CLUSTER MEET ip port` | Giới thiệu node vào membership/gossip | **Không** | Chưa cấp slot, chưa bảo đảm node có vai trò mong muốn |
| `redis-cli --cluster add-node` | Thêm node mới bằng Cluster Manager | **Không tự cân dữ liệu** | Node primary mới thường có 0 slot |
| `redis-cli --cluster reshard` | Di chuyển **slot cụ thể** từ nguồn tới đích | **Có**, với key nằm trong slot | Hỗ trợ tương tác hoặc tham số hóa |
| `redis-cli --cluster rebalance` | Phân bố lại lượng slot theo mục tiêu | **Có** | Cân số slot, không tự hiểu RAM/QPS thật |
| `CLUSTER REPLICATE node-id` | Biến/đặt node thành replica của primary | Nhận dữ liệu qua replication, không sở hữu slot riêng | Không giống reshard |
| `CLUSTER SETSLOT` | Điều khiển state/ownership từng slot | Chỉ lệnh này **không tự chuyển hết key** | Phải phối hợp migration đúng thứ tự |

Hai bài toán mở rộng thường gặp:

**Mở rộng dung lượng dữ liệu:** thêm **primary có slot** rồi chuyển một phần slot/key sang đó.

**Tăng redundancy:** thêm **replica** cho primary đang có. Replica tăng khả năng phục hồi và có thể phục vụ read theo chính sách, nhưng không tự nâng năng lực ghi của shard primary.

Một node mới làm replica thay vì primary thường không cần `reshard`; ngược lại, primary mới có 0 slot không tự nhận write load của dữ liệu đang tồn tại.

## 4. Từ ba primary lên bốn primary: hình dung trước và sau

Giả sử Redis Cluster có 3 primary A/B/C, mỗi primary có một replica và tổng số slot đầy đủ.

```mermaid
flowchart LR
    subgraph Before["Trước khi mở rộng"]
      A["Primary A<br/>~5461 slots"]
      B["Primary B<br/>~5462 slots"]
      C["Primary C<br/>~5461 slots"]
    end
    D["Primary D mới<br/>0 slots"]
    A -->|"Reshard một phần slots"| D
    B -->|"Reshard một phần slots"| D
    C -->|"Reshard một phần slots"| D
    D --> After["Sau khi hoàn tất<br/>D có slot và key"]
```

Nếu mục tiêu là chia **đều số slot** cho bốn primary:

\[
16384 / 4 = 4096\ \text{slot/primary}
\]

Ta có thể chuyển tổng cộng khoảng 4096 slot vào primary D. Tuy nhiên:

- **Không đồng nghĩa chia RAM thành bốn phần bằng nhau**.
- Một slot có thể chứa hàng triệu key hoặc rất ít key.
- Một hash tag “nóng” có thể khiến một primary bị quá tải dù nó giữ ít slot hơn.
- Khi bổ sung replica cho D, còn cần RAM/network cho bản sao thứ hai của dữ liệu.

**Bước thêm node và bước phân phối lại slot là hai giai đoạn khác nhau.** Đây là điểm then chốt trong kế hoạch mở rộng.

## 5. Preflight trước khi thêm node

Trước bất kỳ thay đổi nào trên cluster thật, kiểm tra:

1. **Cluster health:** `cluster_state:ok`, tất cả 16.384 slot được gán; không có slot stuck `MIGRATING`/`IMPORTING` từ đợt trước.
2. **Primary/replica:** vai trò, số replica của mỗi primary, replication lag, failover readiness.
3. **Capacity:** RAM headroom, CPU, disk (nếu có persistence), network và buffer cho giai đoạn migration.
4. **Topology:** node mới chạy đúng Redis version tương thích, có cluster mode và địa chỉ announce đúng.
5. **Connectivity:** client port và **cluster bus port** thông suốt giữa các node.
6. **Security:** ACL/TLS, firewall, credentials và quyền truy cập Cluster Manager.
7. **Workload:** peak QPS, command latency, hot keys, big keys, write/expire rate.
8. **Client:** ứng dụng dùng client hỗ trợ `MOVED`/`ASK` và topology refresh.
9. **Change window:** biết ai theo dõi, stop condition, phương án quay lại và số slot dự kiến.
10. **Durability:** backup/restore đã kiểm chứng; replication và resharding không thay backup.

### 5.1. Cluster bus không phải cổng cho client

Một Redis Cluster node thường cần:

- **Client port**, ví dụ 6379.
- **Cluster bus port**, mặc định thường là client port + 10000, ví dụ 16379.

Những port này phải có thể kết nối **giữa các Redis node**. Trên Kubernetes, Docker, NAT hoặc cloud firewall, chỉ mở 6379 mà quên bus port có thể khiến node không join/gossip ổn định.

Địa chỉ mà Redis thông báo cũng phải có ý nghĩa với **Java client**. Một node công bố IP chỉ truy cập được từ mạng container nội bộ có thể khiến cluster client bên ngoài nhận `MOVED` tới endpoint không thể kết nối.

### 5.2. Node mới phải sạch và không mang config cluster cũ

Một node chuẩn bị gia nhập nên là Redis instance Cluster **mới/không có data**, không đang sở hữu slot ở cluster khác. Redis lưu state cluster trong file được cấu hình bằng `cluster-config-file` (thường là `nodes.conf`). Đây là file **do Redis quản lý**, không phải nơi copy thủ công danh sách node.

Không tái sử dụng file `nodes.conf` hoặc volume dữ liệu của một node cũ chưa được làm sạch đúng quy trình: nó có thể mang node ID, owner/slot metadata và dữ liệu không phù hợp với cluster đích.

## 6. Thu thập baseline trước khi thay đổi

Trên một seed node có quyền quản trị:

```bash
redis-cli -h 127.0.0.1 -p 7000 CLUSTER INFO
redis-cli -h 127.0.0.1 -p 7000 CLUSTER NODES
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SLOTS
redis-cli -h 127.0.0.1 -p 7000 CLUSTER SHARDS
redis-cli --cluster check 127.0.0.1:7000
```

`CLUSTER SHARDS` có trên Redis 7.0 trở lên, cung cấp topology shard/replica hữu ích cho client và người vận hành. Với phiên bản cũ, `CLUSTER SLOTS`/`CLUSTER NODES` vẫn là các lựa chọn thường dùng.

Lưu lại:

```text
cluster_state
cluster_slots_assigned
cluster_slots_ok
cluster_slots_pfail
cluster_slots_fail
cluster_known_nodes
cluster_size
node-id + role + address + slot ranges
replication link/offset
per-node used_memory / used_memory_rss
per-node instantaneous_ops_per_sec
p95/p99 request latency và timeout count ở Java
```

Không hiểu `cluster_size` là tổng số container; field này phản ánh số primary thực sự tham gia cung cấp các slot theo định nghĩa Redis Cluster.

**Lưu ý quan sát:** `DBSIZE` hoặc một lượt `SCAN` trên một Redis node chỉ phản ánh keyspace của **node đó**. Trong Redis Cluster không có một `DBSIZE` mặc định gộp toàn bộ 16.384 slot từ mọi primary.

## 7. Thêm một primary trống bằng Cluster Manager

Một Redis node mới đã chạy Cluster mode, ví dụ `10.20.0.17:6379`, có thể được thêm bằng:

```bash
redis-cli --cluster add-node 10.20.0.17:6379 10.20.0.11:6379
```

Ở đây:

- `10.20.0.17:6379` là **node mới**, phải trống và kết nối được.
- `10.20.0.11:6379` là **một node đang ở cluster hiện tại** để dùng làm điểm khám phá.
- `--cluster add-node` giúp thực hiện thủ tục thêm node/gossip qua Cluster Manager.
- Sau khi gia nhập, node mới mặc định là primary nhưng **chưa sở hữu slot nào** nếu chưa cấp/reshard.

Các địa chỉ trên chỉ minh họa, không được sao chép trực tiếp sang production.

### 7.1. Xác minh sau add-node

```bash
redis-cli -h 10.20.0.11 -p 6379 CLUSTER NODES
redis-cli -h 10.20.0.17 -p 6379 CLUSTER MYID
redis-cli --cluster check 10.20.0.11:6379
```

Kiểm tra node mới xuất hiện trong membership, connected, role hợp lệ, có 0 slot và không bị `fail`/`pfail`. Các node khác có thể cần một khoảng để gossip hội tụ.

**Đừng kết luận đã mở rộng dung lượng ghi chỉ vì `cluster_known_nodes` tăng thêm 1.** Nếu node D vẫn 0 slot, phần lớn traffic của key hiện có vẫn tới A/B/C.

### 7.2. CLUSTER MEET khác add-node

Có thể thao tác membership ở mức thấp bằng:

```redis
CLUSTER MEET 10.20.0.17 6379
```

Nhưng `CLUSTER MEET` chỉ giới thiệu node để gossip/nhận diện, **không tự di chuyển slot hay dữ liệu**, không thiết kế replica topology, không làm cả quy trình an toàn như Cluster Manager.

Với vận hành thông thường, ưu tiên `redis-cli --cluster add-node` để giảm thao tác thủ công.

## 8. Reshard: chuyển một số slot tới primary mới

**Resharding** nghĩa là **chọn slot nào đổi owner**, và di chuyển những key thuộc các slot đó tới primary đích.

Một cách khởi động tương tác:

```bash
redis-cli --cluster reshard 10.20.0.11:6379
```

Cluster Manager có thể hỏi:

1. **Số slot cần chuyển**, ví dụ 1000.
2. **Node ID đích**, ví dụ node ID của primary D mới.
3. **Node ID nguồn** (một node hoặc nhiều nguồn), có tùy chọn lấy từ nhiều primary.
4. Xác nhận kế hoạch và bắt đầu migration.

Quá trình này có thể chạy trong lúc client vẫn đọc/ghi, nhưng không có nghĩa mọi command đều không bị ảnh hưởng. Cần quan sát `ASK`, `TRYAGAIN`, routing retries, network và latency.

### 8.1. Reshard không tương đương copy file RDB

Redis không phải copy cả file `dump.rdb` từ A sang D rồi thay owner. Với cơ chế resharding truyền thống, công cụ:

- Đặt slot cụ thể ở trạng thái **MIGRATING** trên nguồn.
- Đặt slot đó ở trạng thái **IMPORTING** trên đích.
- Chuyển từng **key thuộc slot** sang đích.
- Khi chuyển xong, đổi slot ownership và để metadata lan truyền.

Do đó chuyển 100 slot không nói được chính xác có bao nhiêu byte dữ liệu: có thể 100 slot rỗng, hoặc chứa những key rất lớn.

### 8.2. Reshard không tương đương “thêm một primary đích xong tự chạy”

Một node mới có thể tiếp tục giữ 0 slot bao lâu tùy yêu cầu. Redis Cluster không bắt buộc tự phân phối lại toàn bộ slot chỉ khi thấy primary mới gia nhập.

Đây là thiết kế giúp administrator **kiểm soát phạm vi và chi phí** chuyển dữ liệu, thay vì âm thầm kéo hàng GB qua mạng lúc hệ thống có tải cao.

### 8.3. Reshard không tương đương rebalancing

`reshard` tập trung vào **kế hoạch chuyển slot cụ thể** tới một node. `rebalance` nhằm đưa **số lượng slot** trên các primary về phân bố mục tiêu theo khả năng công cụ và trọng số nếu có.

Hai lệnh đều có thể dẫn tới các bước key migration bên dưới, nhưng mức độ kiểm soát của operator khác nhau.

## 9. Reshard không tương tác: nêu rõ nguồn, đích và số slot

Khi đã kiểm tra cấu trúc và có node ID đúng:

```bash
redis-cli --cluster reshard 10.20.0.11:6379 \
  --cluster-from <SOURCE_NODE_ID> \
  --cluster-to <DEST_NODE_ID> \
  --cluster-slots 500 \
  --cluster-yes
```

Các token `<SOURCE_NODE_ID>` và `<DEST_NODE_ID>` là **placeholder**, không phải command thực thi trực tiếp.

`--cluster-yes` bỏ qua bước xác nhận thủ công. Vì thế, trong production chỉ dùng sau khi đã:

- Kiểm tra ID nguồn/đích thực tế bằng `CLUSTER NODES`.
- Xác minh lượng slot dự kiến cùng các key/rủi ro liên quan.
- Có cửa sổ bảo trì hoặc kế hoạch thao tác dưới tải.
- Kiểm tra toàn bộ command và dự tính tài nguyên.
- Có metric/stop condition cùng người trực.

Nếu chưa chắc, dùng **chế độ tương tác** hoặc mô phỏng kế hoạch với tùy chọn mà `redis-cli --cluster help` của phiên bản hiện dùng hỗ trợ. Không tự giả định lệnh `--cluster-yes` an toàn vì “Redis sẽ tự biết làm”.

### 9.1. Lấy slot từ nhiều nguồn

Một số phiên bản Cluster Manager hỗ trợ chỉ định `--cluster-from all`, lựa chọn slot từ các primary phù hợp để chuyển sang đích. Điều này giúp tránh dồn mọi slot di chuyển chỉ từ A.

Tuy nhiên, số slot bị chuyển từ mỗi nguồn vẫn phải kiểm tra trong output kế hoạch. Không nên xem “all” là bảo đảm cuối cùng RAM và QPS sẽ đều.

### 9.2. Khi nào chọn từng đợt nhỏ?

Thay vì chuyển ngay 4096 slot, có thể chuyển thành các đợt vài trăm slot tùy mức độ lớn của dữ liệu:

```text
Batch 1: 300 slots
  -> check cluster, error rate, p99, memory
Batch 2: 300 slots
  -> check again
...
```

Con số 300 chỉ là ví dụ; slot có thể rất không đều về byte, nên phải khảo sát big key/hot key trước. Nếu một batch gây p99 tăng hoặc output buffer vượt ngưỡng, giảm quy mô hoặc tạm dừng theo runbook.

## 10. Rebalance: chia lại số slot giữa các primary

Cluster Manager có hỗ trợ:

```bash
redis-cli --cluster rebalance 10.20.0.11:6379
```

Khi muốn tính cả primary trống, tùy Redis CLI có thể dùng:

```bash
redis-cli --cluster rebalance 10.20.0.11:6379 \
  --cluster-use-empty-masters
```

Kiểm tra `redis-cli --cluster help` trên **bản CLI thực tế** vì tên và khả năng của các tùy chọn có thể thay đổi giữa phiên bản.

### 10.1. Rebalance tối ưu cái gì?

Thông thường công cụ hướng tới phân bố **số slot** theo chủ sở hữu, có thể hỗ trợ **weights** cho primary. Nó **không tự hiểu một key Hash 2 GiB nặng hơn một String 16 byte**, cũng không biết một hot key đang nhận 100.000 req/s.

Ví dụ 4 primary đều giữ 4096 slot, nhưng memory có thể:

| Primary | Slot count | Used memory | Đặc điểm |
| --- | ---: | ---: | --- |
| A | 4096 | 18 GiB | Nhiều Hash lớn |
| B | 4096 | 9 GiB | Phần lớn String nhỏ |
| C | 4096 | 12 GiB | Nhiều Set và Stream |
| D | 4096 | 5 GiB | Vừa mở rộng |

**Đây không phải số đo Redis thật.** Nó minh họa rằng phân slot bằng nhau chỉ là **một điểm bắt đầu**, không đủ chứng minh cân tải.

### 10.2. Trường hợp rebalance không giải quyết được hot key

Nếu một key `cart:{tenant42}:events` nóng và phần lớn QPS chỉ vào slot của nó, di chuyển slot đó sang D chỉ **dời điểm nóng**, không tự chia tải của một key ra nhiều primary.

Muốn scale một hot key có thể phải:

- Đổi data model/partition key theo nghiệp vụ.
- Phân phối dữ liệu ở nhiều key/tag nếu tính nhất quán cho phép.
- Giảm tần suất read bằng cache client hoặc cơ chế read phù hợp.
- Tách write aggregation/rate limit theo phạm vi nhỏ hơn.
- Đo cả tác động từ replica và persistence.

**Đừng chọn rebalancing chỉ dựa trên slot count nếu nguyên nhân là hot key.**

## 11. Bên trong một slot migration: MIGRATING và IMPORTING

Lấy slot `8391` đang thuộc primary A và muốn chuyển sang primary D.

```mermaid
sequenceDiagram
    participant CLI as Cluster Manager
    participant D as Destination D
    participant A as Source A
    participant App as Cluster-aware client
    CLI->>D: CLUSTER SETSLOT 8391 IMPORTING A_ID
    CLI->>A: CLUSTER SETSLOT 8391 MIGRATING D_ID
    App->>A: GET key trong slot 8391
    alt Key còn ở A
      A-->>App: Trả kết quả bình thường
    else Key không còn ở A
      A-->>App: ASK 8391 D
      App->>D: ASKING rồi GET key
      D-->>App: Trả kết quả
    end
    CLI->>A: CLUSTER GETKEYSINSLOT 8391 ...
    CLI->>A: MIGRATE key sang D
    CLI->>D: CLUSTER SETSLOT 8391 NODE D_ID
    CLI->>A: CLUSTER SETSLOT 8391 NODE D_ID
    Note over A,D: Metadata owner mới lan truyền
```

### 11.1. Tại sao phải đặt IMPORTING ở đích trước?

Đích cần sẵn sàng nhận các request tạm chuyển hướng trước khi nguồn bắt đầu trả `ASK`. Nếu nguồn chuyển sang MIGRATING quá sớm, client có thể được yêu cầu tới D trong khi D chưa chấp nhận request `ASKING`.

Tài liệu `CLUSTER SETSLOT` mô tả **đặt đích IMPORTING trước, nguồn MIGRATING sau**; ở pha hoàn tất cũng có thứ tự cần tôn trọng giữa đích và nguồn.

### 11.2. MIGRATING trên source

Khi A đang là owner và slot ở trạng thái MIGRATING:

- Command truy cập **key còn ở A** có thể được xử lý trên A.
- Nếu key **không có ở A**, A thường trả `ASK` để client chuyển một request tới D.
- Với command nhiều key cùng slot, nếu **chỉ một số key còn ở A**, Redis có thể trả `TRYAGAIN`; client cần đợi các key liên quan được di chuyển xong rồi retry theo chính sách.

### 11.3. IMPORTING trên destination

D chưa chính thức sở hữu slot nên thường **không xử lý request bình thường** cho slot đó. Đối với command được chuyển hướng bằng `ASK`, client gửi `ASKING` trước command để D chấp nhận thao tác trong trạng thái IMPORTING.

Tính chất này tránh trường hợp client có mapping sai ghi vào D trước thời điểm phù hợp, tạo hai bản key không nhất quán trên hai node.

## 12. ASK, MOVED và TRYAGAIN khác nhau thế nào?

| Phản hồi | Khi nào thường gặp? | Client phải làm gì? |
| --- | --- | --- |
| `MOVED slot address` | Slot đã có owner khác so với node client hỏi | Retry tới owner mới, cập nhật/refresh slot routing |
| `ASK slot address` | Slot đang di chuyển, request đó cần tới đích tạm thời | Gửi `ASKING` rồi command tới đích; **không đổi mapping slot vĩnh viễn vì ASK** |
| `TRYAGAIN` | Trạng thái key phân tán trong lúc migration khiến thao tác nhất thời chưa thể chạy | Retry có backoff/giới hạn, cảnh báo nếu kéo dài |
| `CROSSSLOT` | Một command nhiều key có key ở **slot khác nhau** | Sửa thiết kế key/hash tag, không giải bằng retry mù |
| `CLUSTERDOWN` | Trạng thái Cluster không đáp ứng điều kiện phục vụ | Kiểm tra coverage/primary/failover, không spam retry vô hạn |

### 12.1. Ví dụ một lần ASK

```text
Client slot map: 8391 -> A

GET order:{1001}:state trên A
A -> -ASK 8391 D:6379

Client tạo request tạm tới D:
  ASKING
  GET order:{1001}:state

Client vẫn giữ slot map 8391 -> A
cho đến khi có MOVED hoặc topology refresh đáng tin cậy.
```

Điều này **khác `MOVED`**: `MOVED` nói slot nên được định tuyến tới owner mới theo cấu hình; `ASK` là chuyển hướng **cho command hiện tại** trong quá trình di chuyển.

### 12.2. Cluster-aware client là yêu cầu thực tế

`redis-cli -c` hỗ trợ theo redirection; Java client như Lettuce Cluster cũng nên xử lý điều này. Nếu dùng một client Redis standalone gửi mọi command đến một IP cố định, quá trình resharding có thể khiến ứng dụng gặp `MOVED` liên tục hoặc thất bại.

**Không** chỉ bắt lỗi redirection bằng chuỗi rồi tự nối host/port với độ tin cậy thấp; dùng thư viện Cluster-aware đã được kiểm thử.

### 12.3. Retry phải tôn trọng tính idempotent

Nếu command `GET` bị redirection, retry thường không gây tác động ghi. Nhưng với `INCR`, `LPUSH`, `ZINCRBY` hoặc script có side effect, sau timeout chưa biết command đã chạy hay chưa, retry mù có thể trùng tác động.

Phân biệt rõ:

- **Server trả `ASK`/`MOVED` trước khi xử lý command:** thư viện có thể thực hiện bước định tuyến lại theo giao thức.
- **Network timeout sau khi đã gửi write:** không thể kết luận write chưa chạy; cần idempotency và đối soát nghiệp vụ.

## 13. Key migration: dữ liệu được chuyển như thế nào?

Với cơ chế truyền thống, công cụ quản trị thường dùng các bước:

1. Chọn slot đang cần chuyển.
2. `CLUSTER GETKEYSINSLOT slot count` trên source để lấy một batch key thuộc slot.
3. `MIGRATE` những key được chọn sang destination.
4. Lặp tới khi source không còn key của slot.
5. Hoàn tất quyền sở hữu slot bằng `CLUSTER SETSLOT ... NODE`.

### 13.1. Các lệnh cấp thấp minh họa

**Không chạy block dưới đây trực tiếp.** Phải thay slot, node IDs, địa chỉ và kiểm tra trạng thái thật; Cluster Manager thường an toàn hơn.

```text
# Trên destination D: cho phép nhận slot 8391 từ A
CLUSTER SETSLOT 8391 IMPORTING <A_NODE_ID>

# Trên source A: chuẩn bị chuyển slot 8391 tới D
CLUSTER SETSLOT 8391 MIGRATING <D_NODE_ID>

# Trên source A: chọn một số key của slot
CLUSTER GETKEYSINSLOT 8391 10

# Trên source A: chuyển key đã lấy (thay bằng key thật)
MIGRATE <DEST_IP> 6379 "" 0 5000 KEYS <KEY_1> <KEY_2>

# Sau khi đã chuyển hết key:
# CẬP NHẬT OWNER TRÊN DESTINATION TRƯỚC
CLUSTER SETSLOT 8391 NODE <D_NODE_ID>
# Rồi cập nhật source và các node khác phù hợp
CLUSTER SETSLOT 8391 NODE <D_NODE_ID>
```

**Vì sao thứ tự owner quan trọng?** Phía destination phải nhận ownership trước khi source nhường slot để tránh một khoảng cấu hình có thể không có owner khi destination gặp sự cố. Đây là lý do không nên tự viết script reshard vài dòng chỉ gồm SETSLOT + MIGRATE mà không hiểu state machine.

### 13.2. MIGRATE làm gì?

`MIGRATE` truyền giá trị key từ Redis source sang Redis destination; về cơ chế thường có các bước serialize bằng `DUMP`, khôi phục bằng `RESTORE` ở đích, rồi xóa key ở nguồn khi transfer thành công.

Ví dụ cú pháp:

```text
MIGRATE destination-host 6379 "" 0 5000 KEYS some-key another-key
```

Ý nghĩa:

- Chuỗi rỗng `""` ở vị trí key dùng với `KEYS` cho nhiều key.
- `0` là DB index đích; Redis Cluster dùng **database 0**.
- `5000` là timeout truyền theo **mili giây**, không có nghĩa cả batch chắc chắn xong trong 5 giây.
- Không có `COPY` tức là key được **chuyển** chứ không chủ động giữ bản ở nguồn.
- `REPLACE` nếu dùng sẽ ghi đè key đích, nên đặc biệt nguy hiểm khi chưa chẩn đoán đúng.

### 13.3. TTL và kiểu dữ liệu

`MIGRATE` chuyển **nội dung key** qua cơ chế serialization của Redis, không phải chỉ copy String text. String, Hash, Set, Sorted Set, List, Stream và các cấu trúc được hỗ trợ có thể được chuyển cùng metadata phù hợp.

Một key đang có expiry không được coi như key mới không TTL chỉ vì đổi primary. Tuy nhiên, **TTL tiếp tục trôi theo thời gian**; trong lúc migration hoặc sau khi chuyển, key có thể hết hạn bình thường. Không viết test “PTTL trước bằng đúng PTTL sau” vì thời gian đã trôi.

### 13.4. Mất kết nối khi MIGRATE

`MIGRATE` có thể trả `IOERR` khi đường truyền hoặc phản hồi bị lỗi. Theo tài liệu lệnh, khi lỗi I/O/timeout, key **có thể tồn tại trên cả source và destination**, hoặc chỉ ở source. Vì vậy:

- Không giả định “MIGRATE báo lỗi thì chắc chắn không chuyển được key nào”.
- Không tự chạy `REPLACE` hàng loạt để che dấu lỗi.
- Kiểm tra cả node nguồn và đích, slot state, quyền owner và dữ liệu thật.
- Chỉ tiếp tục theo runbook cho phiên bản/tooling tương ứng.

Thông thường `redis-cli --cluster reshard` thực hiện các bước thấp và xử lý sự cố tốt hơn tự viết lại bằng lệnh rời, nhưng **không có công cụ nào thay thế backup và giám sát**.

## 14. Chuyển slot với nhiều key: ràng buộc nghiệp vụ

Resharding tác động tới **đơn vị slot**, không nhất thiết là một key đơn.

### 14.1. Các key dùng chung hash tag được chuyển cùng slot

```text
cart:{u42}:items
cart:{u42}:total
cart:{u42}:lock
```

Ba key có cùng slot. Nếu chuyển slot đó, Cluster phải di chuyển mọi key thuộc slot, không thể chỉ chuyển `cart:{u42}:items` rồi coi hai key kia vẫn thuộc một primary khác theo cùng slot owner cuối cùng.

### 14.2. Multi-key command lúc slot đang di chuyển

Một lệnh như:

```redis
MGET cart:{u42}:total cart:{u42}:lock
```

chỉ hợp lệ theo quy tắc **cùng slot**. Nhưng trong cửa sổ resharding, có thể một key đã ở destination trong khi key còn lại ở source. Redis có thể phản hồi `TRYAGAIN` để client đợi trạng thái ổn định, thay vì chạy sai trên hai node.

Ứng dụng cần:

- Retry `TRYAGAIN` có **giới hạn và backoff**.
- Theo dõi tỷ lệ lỗi theo slot/batch.
- Định nghĩa timeout phù hợp nhu cầu request.
- Nếu transaction có side effect quan trọng, kiểm tra khả năng replay an toàn.

### 14.3. MULTI/EXEC, WATCH và Lua script

Với Redis Cluster, transaction/script nhiều key thường cần các key được khai báo và nằm **trong cùng slot**. Khi chính slot đó đang chuyển, hãy dự kiến tình huống:

- ASK/MOVED làm thay đổi nơi gửi command.
- Một số thao tác nhiều key tạm cần retry.
- Connection/transaction state như `WATCH`/`MULTI` thuộc node/connection đang thao tác; không thể “mang nguyên một transaction đã queue” sang primary khác.
- Lua script gọi nhiều key theo yêu cầu Cluster phải khai báo key hợp lệ qua `KEYS`, không tạo key động tùy tiện từ `ARGV`.

**Không tự tin rằng cùng hash tag có nghĩa mọi transaction sẽ không bao giờ lỗi khi reshard.** Cùng slot là điều kiện quan trọng nhưng migration tạm thời vẫn cần xử lý.

### 14.4. Không tạo transaction phân tán từ resharding

Việc chuyển dữ liệu tới primary mới không biến Redis Cluster thành cơ sở dữ liệu có transaction xuyên nhiều slot. Nếu key X và Y thuộc slot khác nhau, `MULTI/EXEC` hoặc một Lua script thông thường không tự làm chúng cùng một transaction nguyên tử.

Cần mô hình dữ liệu/cross-shard workflow riêng nếu nghiệp vụ thật sự yêu cầu.

## 15. Thêm node làm replica thay vì primary

Nếu mục tiêu là redundancy, không cần chuyển slot tới replica mới.

Ví dụ:

```bash
redis-cli --cluster add-node 10.20.0.18:6379 10.20.0.11:6379 \
  --cluster-slave \
  --cluster-master-id <EXISTING_PRIMARY_NODE_ID>
```

`--cluster-slave` là tên tùy chọn lịch sử trong một số bản CLI, dù vai trò hiện được gọi là **replica**. Nếu không chỉ định `--cluster-master-id`, Cluster Manager có thể chọn primary phù hợp theo logic của nó; không dựa vào kết quả đó nếu topology yêu cầu replica phục vụ một shard cụ thể.

Cũng có lệnh Redis cấp thấp:

```redis
CLUSTER REPLICATE <PRIMARY_NODE_ID>
```

Chỉ dùng sau khi kiểm tra node phải đủ điều kiện, và hiểu replication có thể cần full sync của dữ liệu primary tương ứng.

### 15.1. Mở rộng primary cần lập kế hoạch replica mới

Một primary mới có slot nhưng **chưa có replica** có thể là điểm lỗi đơn lẻ của những slot nó sở hữu. Nếu primary đó chết và không có replica đủ điều kiện promote, tập slot của nó có nguy cơ không khả dụng.

Vì vậy kế hoạch mở rộng production nên bao gồm:

1. Add primary.
2. Cấp/chuyển slot.
3. Thêm hoặc chuyển replica hợp lý cho primary mới (theo thứ tự phù hợp SLA).
4. Chờ replication link/offset bắt kịp.
5. Xác minh khả năng chịu lỗi topology và phân bố failure domain.

Thứ tự thực tế có thể ưu tiên thêm replica **trước khi** chuyển nhiều dữ liệu sang primary mới để hạn chế cửa sổ thiếu redundancy; cần điều phối theo tài nguyên và trạng thái dữ liệu.

## 16. Tác động hiệu năng và tài nguyên của resharding

Resharding truyền dữ liệu qua network và tiêu thụ CPU/RAM trên cả source/destination. Một slot nhỏ theo **key count** vẫn có thể chứa một key Hash/Stream rất lớn.

### 16.1. Tải thường gặp

| Nguồn tải | Tác động | Điều phải theo dõi |
| --- | --- | --- |
| Serialize/restore key lớn | Độ trễ thao tác migration, CPU | p95/p99, SLOWLOG, big key size |
| Network source → dest | Băng thông liên node tăng | Throughput, saturation, RTT |
| RAM trên destination | Dataset + buffers mới | used_memory, maxmemory, eviction |
| RAM source sau chuyển | Có thể giảm không tức thì theo RSS allocator | used_memory, used_memory_rss, fragmentation |
| RDB/AOF của các node | Disk/IO, COW nếu đồng thời snapshot | AOF/RDB status, fork time |
| Replication của source/dest | Thêm tải stream tới replica | Link/offset/lag |
| Client ASK/MOVED retries | Thêm round trips | Retry count, request latency |
| Hot slot | Workload bị chuyển sang primary mới | ops/s, CPU, hot key |
| Batch quá lớn | Command/migration giữ tài nguyên lâu | Request timeouts, output buffers |

**Không** kỳ vọng primary source giảm RSS ngay đúng bằng bytes của key đã chuyển; allocator và memory fragmentation có thể giữ vùng nhớ.

### 16.2. Đo bytes, không chỉ số slot

Một ước lượng lập kế hoạch cơ bản:

\[
\text{data bytes dự kiến di chuyển}
\approx
\sum_{\text{slot }s\ \text{được chọn}}
\sum_{\text{key }k\in s}
\operatorname{size}(k)
\]

Tuy nhiên `MEMORY USAGE` là số đo bộ nhớ Redis cho một key, **không trùng hoàn toàn** với số byte trên network khi serialization/migration. Những dữ liệu này hữu ích để sắp xếp thứ tự lô, nhưng vẫn phải đo thực tế.

### 16.3. Cẩn trọng với key lớn và module data types

Key rất lớn có thể giữ đường xử lý Redis bận trong quá trình chuyển. Với module types (RedisJSON, RediSearch/vector ở Redis Stack), cần kiểm tra module/phiên bản và hỗ trợ serialization/Cluster migration ở cả nguồn/đích.

**Không** giả định mọi loại module key đều migrate đúng chỉ vì String lab đã thành công. Thử nghiệm tương thích module và metadata/index trước khi tiến hành production.

## 17. Quan sát trước, trong và sau migration

### 17.1. Cluster topology và slot coverage

```bash
redis-cli -h 10.20.0.11 -p 6379 CLUSTER INFO
redis-cli -h 10.20.0.11 -p 6379 CLUSTER NODES
redis-cli -h 10.20.0.11 -p 6379 CLUSTER SHARDS
redis-cli --cluster check 10.20.0.11:6379
```

Các kiểm tra quan trọng:

- `cluster_state:ok` khi topology đủ điều kiện phục vụ.
- `cluster_slots_assigned:16384` và `cluster_slots_ok` phù hợp.
- Không có slot bất ngờ bị bỏ chủ hoặc có nhiều owner mâu thuẫn.
- Không còn trạng thái migrating/importing treo sau khi migration hoàn tất.
- Primary mới đã nhận đúng số slot dự kiến.
- Replica assignment và link/offset ổn định.

### 17.2. Xem key theo slot

```bash
redis-cli -h 10.20.0.11 -p 6379 CLUSTER KEYSLOT 'cart:{u42}:items'
redis-cli -h 10.20.0.11 -p 6379 CLUSTER COUNTKEYSINSLOT 8391
redis-cli -h 10.20.0.11 -p 6379 CLUSTER GETKEYSINSLOT 8391 10
```

Hai lệnh sau có ý nghĩa **trên node đang giữ các key/slot tương ứng**; không xem output của một node bất kỳ là số key của slot toàn Cluster. Trong resharding, nguồn và đích có thể mỗi bên chứa một phần key tạm thời.

Không chạy `KEYS *` trên production để kiểm đếm toàn Cluster. Với nhu cầu inventory, dùng `SCAN` theo từng node hoặc công cụ đo phân bố slot có giới hạn; nhớ rằng SCAN từ một node không quét được tất cả primary.

### 17.3. Hiệu năng Redis và Java

```bash
redis-cli -h 10.20.0.11 -p 6379 INFO memory
redis-cli -h 10.20.0.11 -p 6379 INFO cpu
redis-cli -h 10.20.0.11 -p 6379 INFO stats
redis-cli -h 10.20.0.11 -p 6379 INFO replication
redis-cli -h 10.20.0.11 -p 6379 SLOWLOG GET 10
redis-cli -h 10.20.0.11 -p 6379 LATENCY LATEST
```

Đo **trên mọi primary/replica liên quan**, không chỉ seed node. Theo dõi thêm ở ứng dụng:

- p50/p95/p99 latency và lỗi HTTP.
- `MOVED`/`ASK`/`TRYAGAIN`/`CROSSSLOT` count.
- Timeout, connection errors, reconnect.
- Bytes/s giữa nodes.
- Replica lag, full/partial resync.
- Used memory, eviction và CPU từng shard.
- Kết quả giao dịch nghiệp vụ sau retry.

`SLOWLOG` không đo toàn bộ network time; p99 của Java phải được lấy tại client/endpoint thật.

## 18. Java Lettuce: routing khi slot đổi owner

Ứng dụng Java cần kết nối bằng **Redis Cluster client**, không dùng `RedisClient` standalone rồi hard-code một primary.

Ví dụ Java 17/Lettuce (seed URI phải có thể truy cập từ máy chạy Java):

```java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.api.sync.RedisAdvancedClusterCommands;

import java.time.Duration;

public final class ClusterReshardReadDemo {
    public static void main(String[] args) {
        RedisURI seed = RedisURI.create(
                "redis://redis-cluster-seed.internal:6379");

        RedisClusterClient client = RedisClusterClient.create(seed);

        ClusterTopologyRefreshOptions refresh =
                ClusterTopologyRefreshOptions.builder()
                        .enableAllAdaptiveRefreshTriggers()
                        .enablePeriodicRefresh(Duration.ofSeconds(30))
                        .build();

        client.setOptions(ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build());

        try (StatefulRedisClusterConnection<String, String> connection =
                     client.connect()) {
            RedisAdvancedClusterCommands<String, String> redis =
                    connection.sync();

            String key = "demo:cluster:java:profile:{user42}";
            redis.set(key, "version-1");
            System.out.println("Before/after reshard: " + redis.get(key));

            // Reshard ở lab chạy từ terminal quản trị khác.
            // Cùng client/connection Cluster-aware tiếp tục định tuyến key
            // khi topology được cập nhật và các redirection hợp lệ.
        } finally {
            client.shutdown();
        }
    }
}
```

**Các điểm quan trọng:**

1. `redis-cluster-seed.internal` là placeholder; **phải thay bằng endpoint thực** trong mạng Java có thể truy cập.
2. Client cần biết địa chỉ các node được Cluster **announce**; chỉ seed reachable chưa đủ nếu `MOVED` tới địa chỉ private không truy cập được.
3. Adaptive/periodic topology refresh giúp cập nhật slot map khi reshard hoặc failover, nhưng không loại bỏ mọi error/timeout.
4. Một `redis.set` có thể thành công nhưng response bị mất; không tự retry mọi thao tác không idempotent sau network timeout.
5. Với command nhiều key, vẫn phải tuân thủ slot; Cluster client không biến `MGET` khác slot thành **một thao tác nguyên tử xuyên node**.
6. Reuse client/connection theo vòng đời ứng dụng, không tạo một cluster client mới cho mỗi request.
7. Kiểm tra API builder và options theo **phiên bản Lettuce được dùng**, vì hỗ trợ auto-routing/retry và tên option có thể khác.

### 18.1. Kiểm thử concurrency trong thời gian resharding

Một test tích hợp tốt:

- Có một tập key cố định phân bố qua nhiều slot.
- Worker ghi/đọc với operation ID và version, ghi lại error code.
- Admin chuyển slot theo batch nhỏ.
- Worker xác minh tất cả key còn đọc được và version không bị tụt do retry sai.
- Đo tail latency/timeout trong và sau khi chuyển.
- Chạy thêm trường hợp một transaction/script cùng slot gặp migration.
- Sau khi Cluster hội tụ, quét lại các key mẫu, phân biệt lỗi routing với mất dữ liệu.

Đừng chỉ đo QPS rồi kết luận correctness được giữ; với `INCR`/`LPUSH` cần đối soát tác động trùng khi timeout.

## 19. Docker lab: tạo Cluster 3 primary + 3 replica

Lab dùng Docker bridge network và Redis `7.4`, **không publish client port ra host**. Tất cả command Cluster chạy bên trong container, để node thông báo IP có thể được các container cùng mạng truy cập.

**Cảnh báo:** ví dụ tắt protected mode và persistence để thuận tiện học trên **Docker network riêng, cô lập**. Không dùng cấu hình này cho Redis kết nối Internet hoặc chứa dữ liệu thật. Cần Docker CLI và khả năng kéo image.

### 19.1. Khởi tạo mạng riêng

```bash
docker network create redis-reshard-lab
```

### 19.2. Tạo sáu node Redis Cluster

Trong shell Bash:

```bash
for n in 0 1 2 3 4 5; do
  docker run -d \
    --name "redis-c$n" \
    --network redis-reshard-lab \
    redis:7.4 redis-server \
    --port 6379 \
    --cluster-enabled yes \
    --cluster-config-file nodes.conf \
    --cluster-node-timeout 5000 \
    --appendonly no \
    --save "" \
    --protected-mode no
done
```

Vì mỗi container có IP riêng trên Docker network, chúng có thể cùng dùng port `6379` bên trong; cluster bus dùng port mặc định theo node (thường là `16379`).

### 19.3. Tạo Cluster 3 primary + 3 replica

```bash
docker exec redis-c0 redis-cli --cluster create \
  redis-c0:6379 redis-c1:6379 redis-c2:6379 \
  redis-c3:6379 redis-c4:6379 redis-c5:6379 \
  --cluster-replicas 1 --cluster-yes
```

Kiểm tra:

```bash
docker exec redis-c0 redis-cli CLUSTER INFO
docker exec redis-c0 redis-cli CLUSTER NODES
docker exec redis-c0 redis-cli --cluster check redis-c0:6379
```

Kỳ vọng: 16.384 slot được gán, có 3 primary sở hữu slot và 3 replica, các node kết nối được. Các node replica thực tế sẽ được công cụ phân bổ; **không suy ra tên `redis-c3` chắc chắn follow `redis-c0`** mà không kiểm tra `CLUSTER NODES`.

Nếu cluster create fail do mạng/announce, không chạy lại mù với các node đã hình thành trạng thái. Kiểm tra Docker network, log, Redis role và file cluster metadata.

### 19.4. Ghi thử dữ liệu qua cluster-aware CLI

```bash
docker exec redis-c0 redis-cli -c SET 'demo:cluster:user:{42}:name' Linh
docker exec redis-c0 redis-cli -c HSET 'demo:cluster:user:{42}:profile' tier gold
docker exec redis-c0 redis-cli -c SET 'demo:cluster:user:100' first
docker exec redis-c0 redis-cli -c GET 'demo:cluster:user:{42}:name'
docker exec redis-c0 redis-cli -c CLUSTER KEYSLOT 'demo:cluster:user:{42}:name'
docker exec redis-c0 redis-cli -c CLUSTER KEYSLOT 'demo:cluster:user:{42}:profile'
```

Hai key với tag `{42}` có slot giống nhau. `redis-cli -c` theo `MOVED`/`ASK` để tới node phù hợp.

Có thể tạo thêm vài trăm String key mẫu để nhiều slot có dữ liệu:

```bash
for n in $(seq 1 300); do
  docker exec redis-c0 redis-cli -c SET \
    "demo:cluster:sample:$n" "value-$n" >/dev/null
done
```

Đây là script shell chạy ở máy người học, không phải thao tác mà bài học tự thực thi. Với 300 key phân bố ngẫu nhiên, không bảo đảm mọi slot được chọn di chuyển đều có key.

## 20. Docker lab: thêm primary thứ bảy và chuyển slot

### 20.1. Tạo node mới, chưa tham gia Cluster

```bash
docker run -d \
  --name redis-c6 \
  --network redis-reshard-lab \
  redis:7.4 redis-server \
  --port 6379 \
  --cluster-enabled yes \
  --cluster-config-file nodes.conf \
  --cluster-node-timeout 5000 \
  --appendonly no \
  --save "" \
  --protected-mode no
```

### 20.2. Add node với Cluster Manager

```bash
docker exec redis-c0 redis-cli --cluster add-node \
  redis-c6:6379 redis-c0:6379
```

Xác minh trên n0 và node mới:

```bash
docker exec redis-c0 redis-cli CLUSTER NODES
docker exec redis-c6 redis-cli CLUSTER MYID
docker exec redis-c6 redis-cli CLUSTER INFO
docker exec redis-c0 redis-cli --cluster check redis-c0:6379
```

Sau khi thêm, `redis-c6` có thể là primary với **0 slot**. `cluster_state:ok` chưa chứng minh node mới đã nhận dữ liệu.

### 20.3. Chuyển thử 1000 slot sang primary mới

Lấy node ID **thực tế** trong Bash:

```bash
DEST_ID=$(docker exec redis-c6 redis-cli CLUSTER MYID)
echo "$DEST_ID"
```

Trên Cluster lab (sau khi đã kiểm tra metadata):

```bash
docker exec redis-c0 redis-cli --cluster reshard \
  redis-c0:6379 \
  --cluster-from all \
  --cluster-to "$DEST_ID" \
  --cluster-slots 1000 \
  --cluster-yes
```

Lệnh chọn các source primary phù hợp và chuyển 1000 slot sang D. Đây là **lab có mục tiêu**; trong production không dùng `--cluster-yes` để bỏ qua review.

**Giải thích kết quả:** node mới có slot và có thể nhận một phần key. Redis vẫn có tổng **16.384 slot**, không tăng thành 17.384. Việc đổi owner **không đổi thuật toán tính slot của từng key**.

### 20.4. Kiểm tra dữ liệu và slot ownership sau reshard

```bash
docker exec redis-c0 redis-cli --cluster check redis-c0:6379
docker exec redis-c0 redis-cli CLUSTER INFO
docker exec redis-c0 redis-cli CLUSTER NODES
docker exec redis-c6 redis-cli CLUSTER NODES

docker exec redis-c0 redis-cli -c GET 'demo:cluster:user:{42}:name'
docker exec redis-c0 redis-cli -c HGET 'demo:cluster:user:{42}:profile' tier
docker exec redis-c0 redis-cli -c GET 'demo:cluster:user:100'
```

Key mẫu có thể nằm trong slot đã chuyển hoặc chưa chuyển; nhưng sau reshard thành công, đường truy cập cluster-aware phải hoạt động và data không được “mất” chỉ vì đổi primary.

### 20.5. Rebalance tùy chọn để chia slot đều hơn

Nếu muốn thay vì 1000 slot mục tiêu thử chia gần đều cho 4 primary:

```bash
docker exec redis-c0 redis-cli --cluster rebalance \
  redis-c0:6379 --cluster-use-empty-masters
```

**Đây là thay đổi thứ hai**, không phải bước bắt buộc để chứng minh reshard. Hãy chạy chỉ khi lab còn sức chứa và sẵn sàng di chuyển thêm nhiều slot.

Kỳ vọng gần **4096 slot mỗi primary** nếu thuật toán/bản Redis CLI không có weights khác và Cluster đủ điều kiện. Cân số slot không bảo đảm RAM/QPS đều.

### 20.6. Dọn môi trường lab

Chỉ xóa **những container/network lab thuộc quyền sở hữu của bạn**:

```bash
docker rm -f redis-c0 redis-c1 redis-c2 redis-c3 redis-c4 redis-c5 redis-c6
docker network rm redis-reshard-lab
```

Không chạy `FLUSHALL`/`CLUSTER RESET HARD` trên production hoặc một Cluster dùng chung.

## 21. Migration bị gián đoạn: xử lý đúng thay vì “fix” mù

Ví dụ Cluster Manager dừng giữa lúc chuyển slot 8391, nguồn đang MIGRATING và đích đang IMPORTING. Client có thể báo ASK/TRYAGAIN tăng, và output `CLUSTER NODES` có trạng thái kiểu:

```text
[8391->-<destination-node-id>]   trên source
[8391-<-<source-node-id>]        trên destination
```

Các dấu này biểu thị migration chưa hoàn tất, không nên tùy tiện coi slot đã về owner đích.

### 21.1. Nguyên tắc ứng cứu

1. **Dừng các thay đổi topology chồng lấn.** Không khởi động một đợt rebalance khác trong khi chưa hiểu đợt cũ.
2. Ghi lại state của các primary, node IDs, owner hiện tại, epoch và slot đang IMPORTING/MIGRATING.
3. Xác định source còn key nào trong slot, destination có key nào và trạng thái routing thực.
4. Kiểm tra lỗi I/O, auth, network, disk/RAM, Redis logs và version/tooling.
5. Chọn **hoàn tất migration** hoặc **khôi phục về owner trước đó** theo runbook có điều kiện, không đổi nhầm slot thành NODE khi key còn ở nguồn.
6. Sau sửa, chạy Cluster Manager check, xác minh slot coverage và đọc các key mẫu qua Cluster-aware client.
7. Kiểm tra application errors và replica replication catch-up.

### 21.2. Vì sao `CLUSTER SETSLOT STABLE` không phải nút sửa mọi lỗi?

`STABLE` xóa trạng thái MIGRATING/IMPORTING của slot trên một node. Nó **không tự di chuyển key còn sót**, không kiểm tra hai bản dữ liệu có trùng/khác nhau và không thay thế quyết định slot owner.

Tương tự, `redis-cli --cluster fix` có thể **thay đổi cluster metadata**, không phải lệnh kiểm tra vô hại. Chỉ chạy khi biết loại lỗi cần sửa, đã chụp baseline, có backup và đã xem thông báo lệnh.

### 21.3. Nếu chỉ muốn rollback phân phối slot

Sau khi một reshard **đã hoàn tất**, rollback về vị trí cũ thường không phải undo tức thì. Thực tế có thể cần **reshard ngược**, đưa slot và key từ D về A/B/C theo kế hoạch mới.

Đừng hiểu `CLUSTER FORGET` hoặc xóa container đích là cách rollback. Nếu D đang sở hữu slot mà bị xóa, dữ liệu/slot availability sẽ bị ảnh hưởng. Muốn bỏ một primary, thường phải **di chuyển hết slot ra khỏi nó trước** rồi mới remove node.

## 22. Tình huống nhiều primary: thêm node có giúp giảm tải không?

Giả sử Cluster có ba primary:

| Node | Slot | Used memory | QPS | Vấn đề |
| --- | ---: | ---: | ---: | --- |
| A | 5461 | 26 GiB | 60.000 | Gần maxmemory, nhiều hot keys |
| B | 5462 | 10 GiB | 20.000 | Còn nhiều headroom |
| C | 5461 | 12 GiB | 15.000 | Khá ổn định |

Nếu thêm D rồi rebalance đều số slot:

- D có thể nhận nhiều slot từ A/B/C.
- D có thể nhận nhiều **slot rỗng hoặc nhẹ**, chưa chắc giảm RAM của A đủ.
- Nếu hot key của A vẫn ở A, QPS ở A có thể không giảm nhiều.

### 22.1. Phương án tốt hơn là gì?

1. **Đo hot key và size:** key nào khiến A nóng/RAM cao?
2. Xác định những slot tương ứng, và chúng có chứa các key liên quan/cùng hash tag phải đi chung không.
3. Nếu phù hợp, chuyển có chọn lọc một số slot lớn/nóng sang D.
4. Theo dõi **memory, CPU, p99 và network** của cả A và D.
5. Nếu một key đơn quá nóng, thay đổi data model/sharding ở tầng ứng dụng thay vì chỉ chuyển slot.

**Kết luận:** slot là đơn vị vận hành di chuyển, nhưng **đơn vị gây tải** có thể là một tập key hoặc một key rất lớn.

## 23. Bài tập tự kiểm tra có đáp án

**Câu 1.** Cluster có 16.384 slot và ba primary. Thêm một primary mới có làm số slot thành 21.845 không?

**Đáp án:** Không. Tổng số slot luôn **16.384**. Khi thêm primary, ta **phân phối lại quyền sở hữu** các slot hiện có; một node mới có thể bắt đầu từ 0 slot.

**Câu 2.** `CLUSTER MEET` và `redis-cli --cluster reshard` có cùng nhiệm vụ không?

**Đáp án:** Không. `MEET` dùng để giới thiệu node vào membership, còn `reshard` chuyển slot và những key trong slot tới owner mới.

**Câu 3.** Vì sao một primary mới có 0 slot không tự giảm QPS của ba primary cũ?

**Đáp án:** Các key hiện có vẫn được hash vào những slot đang do ba primary cũ sở hữu. Chưa chuyển owner thì request dữ liệu vẫn định tuyến như trước.

**Câu 4.** Dưới Redis Cluster truyền thống, một slot đang MIGRATING tại A. Key không tồn tại tại A. Client có thể nhận phản hồi gì?

**Đáp án:** Thường là `ASK` tới destination; client gửi `ASKING` rồi command đến D, không cập nhật slot map vĩnh viễn từ một ASK.

**Câu 5.** `MOVED` khác `ASK` như thế nào?

**Đáp án:** `MOVED` là thông tin về owner mới theo topology để refresh slot routing; `ASK` là redirection tạm cho request trong migration.

**Câu 6.** Hai key cùng slot nhưng một key ở source và một ở destination trong cửa sổ migration. Một lệnh nhiều key có thể nhận gì?

**Đáp án:** Có thể nhận `TRYAGAIN` vì các key chưa cùng nằm ở trạng thái xử lý thuận tiện. Dùng retry có giới hạn/backoff và xác minh idempotency.

**Câu 7.** Key có TTL 60 giây. Sau migration cần đợi 60 giây từ đầu để hết hạn không?

**Đáp án:** Không nên giả định TTL được reset khi chuyển slot. Key expiration tiếp tục có ý nghĩa; kiểm thử `PTTL` có sai khác theo thời gian, có thể key hết hạn trong lúc thao tác.

**Câu 8.** Cân 4096 slot cho bốn primary có làm RAM và QPS mỗi primary bằng nhau không?

**Đáp án:** Không. Số lượng/kích thước key và độ nóng phân bố không đều giữa các slot.

**Câu 9.** `MIGRATE` gặp `IOERR`, có được kết luận key chắc chắn chỉ còn ở source không?

**Đáp án:** Không. Theo ngữ nghĩa lệnh, khi lỗi I/O/timeout có thể có key cả ở nguồn và đích hoặc chỉ ở nguồn; cần kiểm tra và đối soát trước khi chạy lại.

**Câu 10.** Thêm một replica cho primary hiện có thì cần reshard slot sang replica đó không?

**Đáp án:** Không. Replica nhận bản sao từ primary, không trở thành owner độc lập của slot khi còn ở role replica.

**Câu 11.** `redis-cli --cluster fix` có thể chạy tự động bất cứ khi nào app lỗi MOVED không?

**Đáp án:** Không. MOVED có thể là hành vi bình thường khi topology thay đổi; fix có thể sửa metadata, cần xác định nguyên nhân, chụp baseline và tuân thủ runbook.

**Câu 12.** Sau khi reshard thành công, xóa ngay primary mới có slot có phải rollback không?

**Đáp án:** Không. Cần chuyển slot/key ra khỏi node trước khi loại bỏ, hoặc có phương án failover/khôi phục phù hợp. Xóa node còn slot có thể gây mất khả dụng.

**Câu 13.** Nếu Java không kết nối được tới các IP mà `CLUSTER SLOTS` trả về, chỉ cấu hình seed reachable đã đủ chưa?

**Đáp án:** Chưa. Cluster-aware client cần kết nối được tới node được announce, vì request có thể được redirect tới primary khác sau migration.

**Câu 14.** Có thể dùng `MGET` trên hai key khác slot bằng retry tới cùng một node không?

**Đáp án:** Không. `CROSSSLOT` là ràng buộc theo hash slot, không phải lỗi mạng tạm thời. Thiết kế lại key/hash tag hoặc đọc tách lệnh, chấp nhận tính nhất quán khác.

**Câu 15.** Redis 8.4 có cơ chế atomic slot migration mới. Có thể dùng lệnh đó trên lab Redis 7.4 không?

**Đáp án:** Không. `CLUSTER MIGRATION` là chức năng phiên bản mới; lab 7.4 dùng quy trình `redis-cli --cluster reshard` truyền thống.

## 24. Một lưu ý về Redis 8.4: atomic slot migration

Các phiên bản Redis Cluster truyền thống (bao gồm Redis 7.x) dùng quá trình chuyển key có trạng thái MIGRATING/IMPORTING mà bài đã phân tích. Redis Open Source **8.4** bổ sung lệnh **`CLUSTER MIGRATION`** nhằm hỗ trợ atomic slot migration theo cơ chế mới.

Ý tưởng triển khai mới có thể khác đáng kể về orchestration, khả năng giám sát task và thời điểm handoff slot, do đó:

- Không áp dụng máy móc các bước SETSLOT/MIGRATE thủ công cho một workflow sử dụng `CLUSTER MIGRATION` mới.
- Phải kiểm tra feature availability theo Redis server/CLI/managed service thật.
- Xem hướng dẫn version riêng cho việc cancel/status và trường hợp lỗi.
- Không xem “atomic slot migration” đồng nghĩa transaction phân tán cho nhiều slot hoặc RPO bằng 0 khi failover.

Bài tập Docker cố ý dùng Redis 7.4 để minh họa **lịch sử các cơ chế ASK/MOVED và chuyển key truyền thống**, là nền tảng quan trọng khi đọc log/metric của nhiều Redis Cluster hiện hữu.

## 25. Checklist triển khai production

Trước khi thêm primary hoặc chạy reshard trong hệ thống Java/Redis:

1. **Hiểu mục tiêu:** thiếu RAM, CPU, network hay chỉ thiếu replica? Đừng add primary nếu vấn đề là một hot key đơn.
2. **Baseline:** ghi lại topology, owner, 16.384 slot coverage, replica lag và error rate.
3. **Compatibility:** server/CLI/driver/module cùng khả năng hỗ trợ migration cần thiết.
4. **Connectivity:** node mới thông suốt client port và cluster bus port, announce address đúng mạng Java.
5. **Security:** ACL/TLS/credentials và quyền dùng Cluster Manager đã chuẩn bị.
6. **Node hygiene:** node mới trống, không mang `nodes.conf`/data của cluster cũ.
7. **Backup:** có bản khôi phục đã thử, không xem replica là backup duy nhất.
8. **Capacity:** đích đủ RAM/CPU/disk/network cho dữ liệu và replica.
9. **Reshard plan:** nguồn, đích, node IDs và số slot được duyệt rõ ràng.
10. **Batching:** chia số slot/keys theo kích thước thật, tránh batch khổng lồ.
11. **Client routing:** Cluster-aware, xử lý ASK/MOVED/TRYAGAIN, topology refresh.
12. **Consistency:** multi-key/Lua/transaction cùng slot có retry và test concurrency.
13. **Idempotency:** write không idempotent không được retry mù sau timeout.
14. **Monitoring:** p95/p99, Redis CPU/memory, output buffers, replica lag, network.
15. **Replica:** primary mới có redundancy ở failure domain khác theo SLA.
16. **Stop conditions:** biết khi nào dừng vì timeout/latency/memory/errors.
17. **Interrupted migration:** có runbook cho slot state, key ở cả hai node, `IOERR`.
18. **Post-change:** `--cluster check`, CLUSTER INFO/NODES/SHARDS, key sampling, replica health.
19. **Rollback:** có kế hoạch reshard ngược và không xóa node còn sở hữu slot.
20. **Documentation:** lưu node IDs, slot ranges, thời gian, metric trước/sau, version, người thực hiện.
21. **Test:** mô phỏng tải concurrent với GET/SET, multi-key command, Lua và transaction.
22. **Managed services:** kiểm tra dịch vụ có cho phép thao tác Cluster Manager trực tiếp không; một số nền tảng có API mở rộng riêng.

## 26. Ghi nhớ

- **Redis Cluster luôn có 16.384 hash slot.** Thêm primary mới không tạo thêm slot, mà tạo nơi có thể nhận quyền sở hữu một số slot hiện có.
- **`add-node` không tự cân dữ liệu.** Primary mới có thể giữ 0 slot cho tới khi reshard hoặc rebalance.
- **`reshard` chuyển slot có chọn lọc; `rebalance` hướng tới phân bố lại số slot.** Cả hai có thể phải chuyển key, tiêu tốn CPU/RAM/network.
- **MIGRATING ở source và IMPORTING ở destination** cho phép live resharding với client redirection trong quá trình chuyển.
- **`ASK` là chuyển hướng tạm cho một request; `MOVED` báo slot owner mới.** Client không được coi hai loại này giống nhau.
- **`MIGRATE` chuyển giá trị key và metadata cần thiết**, nhưng lỗi I/O có thể khiến key còn ở source và/hoặc destination; phải đối soát.
- **Cùng slot là điều kiện quan trọng cho multi-key**, nhưng lúc di chuyển có thể gặp `TRYAGAIN`; `CROSSSLOT` không được sửa bằng retry.
- **Cân số slot không đồng nghĩa cân tải.** Hot key, big key, hash tag, memory và QPS quyết định kết quả thực.
- **Redis Cluster client phải nhận diện topology thay đổi**, xử lý redirection và dùng endpoint announce truy cập được.
- **Primary mới cần replica nếu muốn HA.** Một primary mới 0 replica có thể làm giảm khả năng chịu lỗi cho các slot chuyển tới.
- **Resharding không thay backup, failover strategy hoặc idempotency.** Timeout sau write vẫn có thể tạo kết quả không xác định.
- **Quy trình Redis 8.4 atomic slot migration khác cơ chế truyền thống**, nên phải đọc đúng tài liệu version đang vận hành.

Thêm node thành công không đo bằng “thêm được một container”, mà bằng việc **slot và dữ liệu di chuyển đúng tới owner mới, ứng dụng tiếp tục định tuyến và xử lý đúng, hệ thống vẫn đủ replica, không vượt ngân sách tài nguyên, và mọi key cần thiết vẫn truy cập được sau khi topology hội tụ**.

### Tài liệu Redis tham khảo

- [Scale with Redis Cluster](https://redis.io/docs/latest/operate/oss_and_stack/management/scaling/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [CLUSTER SETSLOT command](https://redis.io/docs/latest/commands/cluster-setslot/)
- [CLUSTER NODES command](https://redis.io/docs/latest/commands/cluster-nodes/)
- [MIGRATE command](https://redis.io/docs/latest/commands/migrate/)
- [Redis CLI](https://redis.io/docs/latest/develop/tools/cli/)
- [CLUSTER MIGRATION, Redis 8.4](https://redis.io/docs/latest/commands/cluster-migration/)

