# Phân mảnh bằng Redis Cluster và ánh xạ hash slot

Khi Redis trở thành tầng cache chung cho nhiều API instance, một node đơn lẻ có thể không còn đáp ứng đủ **dung lượng RAM, lưu lượng GET/SET, băng thông hoặc khả năng phục hồi**. Redis Cluster giải quyết một phần bài toán bằng cách **phân mảnh keyspace (sharding)** ra nhiều primary và cho phép di chuyển phần dữ liệu giữa các node. Khái niệm trung tâm của cơ chế này là **hash slot**.

Một ứng dụng catalog có thể lưu hàng triệu giá trị sản phẩm. Không nhất thiết mọi key ở cùng một Redis primary: Redis Cluster ánh xạ mỗi key vào **một trong 16.384 slot**, sau đó ánh xạ slot đến primary đang sở hữu slot. Vì vậy, khi thêm Redis node, ta có thể **di chuyển slot** mà không phải thay đổi công thức băm theo số node trong ứng dụng. Đổi lại, các lệnh dùng **nhiều key**, thao tác nguyên tử, routing, topology refresh, failover và hot key cần được hiểu đúng.

Bài **“Phân mảnh bằng Redis Cluster và ánh xạ hash slot”** thuộc chương **Redis phân tán** của module **DATA_CACHING**. Mục tiêu là nắm nguyên lý để thiết kế key, chọn Redis Cluster client, giữ cache key/TTL/invalidation đúng và đo được tác động lên **độ trễ, tải nguồn và dung lượng**. Nội dung kết nối Redis Cluster với **Caffeine L1, Redis L2, Spring Cache, chống cache stampede, version guard** và những phép kiểm thử vận hành cần thiết.

## 1. Tại sao Redis cần sharding?

Giả sử một dịch vụ chạy trên 24 JVM có Redis dùng chung:

```text
24 API instances
    \   |   /
   [Redis đơn node]
          |
      PostgreSQL
```

Redis giúp tránh đọc PostgreSQL lặp lại, nhưng một Redis primary duy nhất vẫn có giới hạn:

- **RAM:** working set không còn vừa bộ nhớ của node.
- **CPU:** throughput lệnh tăng, chi phí xử lý key/value và các tác vụ nội bộ tạo nút thắt.
- **Network:** hot key và value lớn có thể tiêu thụ nhiều băng thông.
- **Khả dụng:** một primary lỗi cần failover hoặc ứng dụng phải fallback có giới hạn.
- **Vận hành:** một node lớn có thể khó nâng cấp và thay đổi dung lượng linh hoạt.

**Sharding** phân chia các key trên nhiều primary để chia tải và dung lượng. Không cần mỗi primary lưu toàn bộ working set; mỗi primary lưu **tập key do các slot của nó quản lý**. Có thể có replica để phục vụ mục tiêu khả dụng, nhưng replica không thay đổi thực tế rằng key có một primary owner theo slot tại một thời điểm.

Sharding **không có nghĩa** toàn bộ lệnh Redis tự chạy song song trên nhiều primary hoặc một key nóng được tự động tách thành nhiều key nhỏ. Phải biết loại tải nào được phân tán và loại tải nào vẫn tập trung.

## 2. Redis Cluster có 16.384 hash slot

Trong Redis Cluster, tập slot có các chỉ số:

\[
\mathcal{S}=\{0,1,\ldots,16383\}
\]

Tổng số:

\[
|\mathcal{S}|=16.384
\]

Mỗi key Redis Cluster được xác định **một slot**. Mỗi slot được gán cho **một primary owner** trong trạng thái phân vùng ổn định. Một primary có thể sở hữu nhiều slot và các slot đó không nhất thiết là một dải liên tục.

```mermaid
flowchart TD
    K[Redis key] --> HASH[Tính CRC16 trên key hoặc hash tag]
    HASH --> MOD[slot = CRC16 mod 16384]
    MOD --> MAP[Slot ownership map]
    MAP --> A[Primary A]
    MAP --> B[Primary B]
    MAP --> C[Primary C]
    A --> RA[Replica A]
    B --> RB[Replica B]
    C --> RC[Replica C]
```

Ví dụ **phân vùng minh họa** khi có ba primary:

| Primary | Dải slot minh họa | Số slot |
| --- | --- | ---: |
| A | `0–5460` | 5.461 |
| B | `5461–10922` | 5.462 |
| C | `10923–16383` | 5.461 |
| **Tổng** | `0–16383` | **16.384** |

Đây là **một cách gán slot giả định**, không phải quy tắc Redis buộc mỗi cụm ba primary phải chia đúng ba dải như vậy. Cụm thật có thể phân chia nhiều dải rời rạc và điều chỉnh khi rebalancing.

### Slot khác primary và khác key

- **Key:** định danh dữ liệu cụ thể, ví dụ `catalog:product:v3:t:A:id:p-42`.
- **Slot:** một trong 16.384 nhóm định tuyến mà hàm băm chọn cho key.
- **Primary:** Redis node đang có quyền sở hữu slot trong topology hiện hành.
- **Replica:** node theo dõi primary để phục vụ khả dụng/đọc theo cấu hình, không phải slot độc lập tự chứa dữ liệu mới.

Mười nghìn key có thể cùng một slot. Một primary có thể sở hữu hàng nghìn slot. **Slot không phải một node vật lý**, nên tăng số node không làm tăng số lượng slot.

## 3. Công thức ánh xạ key sang hash slot

Redis Cluster dùng CRC16 trên một dãy byte được chọn từ key, sau đó lấy số dư cho 16.384:

\[
\operatorname{slot}(key)=\operatorname{CRC16}(\operatorname{hashInput}(key))\bmod16384
\]

Cụ thể, Redis Cluster dùng biến thể **CRC16/XMODEM** theo quy tắc đã định trong giao thức Cluster. Công thức tính từ **byte của key**, không phải từ `String.hashCode()` của Java hay một hàm băm ngẫu nhiên do ứng dụng tạo.

Nếu không có **hash tag hợp lệ**, `hashInput` chính là **toàn bộ key**. Ví dụ:

```text
catalog:prod:product:v3:t:A:id:p-42
catalog:prod:product:v3:t:A:id:p-43
catalog:prod:product:v3:t:B:id:p-42
```

Các key có tên gần giống vẫn **có thể vào các slot khác nhau**, vì toàn bộ chuỗi byte là đầu vào băm. Tiền tố cùng service/tenant **không tự đảm bảo** chúng ở cùng slot.

### Kiểm tra slot bằng Redis

```bash
redis-cli -c -h redis-a.internal -p 6379 \
  CLUSTER KEYSLOT "catalog:prod:product:v3:t:A:id:p-42"

redis-cli -c -h redis-a.internal -p 6379 \
  CLUSTER KEYSLOT "catalog:prod:product:v3:t:A:id:p-43"
```

`CLUSTER KEYSLOT` cho biết chỉ số slot theo thuật toán Redis Cluster, giúp xác nhận cách viết key và hash tag. Các endpoint trên chỉ là tên giả định; **không chạy lệnh tới production nếu chưa xác định hạ tầng/kết nối và quyền**.

Ứng dụng thông thường không nên tự cài đặt CRC16 để route. **Cluster-aware Redis client** đã làm việc đó và còn xử lý việc slot đổi owner. Viết lại thuật toán băm ở business service chỉ làm tăng nguy cơ sai encoding hoặc xử lý hash tag.

## 4. Hash tag: chủ động đưa một nhóm key vào cùng slot

Redis Cluster có quy tắc **hash tag**: nếu key chứa một cặp dấu ngoặc nhọn hợp lệ với nội dung không rỗng, Redis băm phần nội dung bên trong thay vì băm toàn bộ key.

Ví dụ:

```text
product:{t-A:p-42}:value
product:{t-A:p-42}:revision
product:{t-A:p-42}:refresh-lock
```

Cả ba key dùng chung đoạn `t-A:p-42` làm hash input. Do đó:

\[
\operatorname{slot}(\text{product:\{t-A:p-42\}:value})
=
\operatorname{slot}(\text{product:\{t-A:p-42\}:revision})
\]

và bằng slot của key `product:{t-A:p-42}:refresh-lock`.

Dùng Redis xác minh:

```bash
redis-cli -c -h redis-a.internal -p 6379 \
  CLUSTER KEYSLOT "product:{t-A:p-42}:value"

redis-cli -c -h redis-a.internal -p 6379 \
  CLUSTER KEYSLOT "product:{t-A:p-42}:revision"
```

Hai lệnh nên trả **cùng một số slot** nếu tên key được gửi đúng như minh họa.

### Những quy tắc cần nhớ

1. Hash tag được xác định bởi **phần nằm giữa cặp `{...}` hợp lệ đầu tiên theo quy tắc Redis**.
2. Nếu không có tag hợp lệ, Redis băm **toàn bộ key**.
3. Với `product:{}:value`, cặp ngoặc rỗng **không ép slot chung theo một tag rỗng**.
4. Hai key cùng tag sẽ cùng slot, dù tiền tố hoặc hậu tố khác nhau.
5. Hash tag **không tạo khóa phân tán, transaction hay tính nhất quán**; nó chỉ định vị key.
6. Không đưa token, bí mật hoặc PII thô vào tag/key nếu không thật sự cần.

### Trường hợp hay sai: tag ở cấp tenant quá rộng

```text
product:{tenant-A}:p-1
product:{tenant-A}:p-2
product:{tenant-A}:p-3
...
product:{tenant-A}:p-1_000_000
```

Tất cả key `tenant-A` bị đặt cùng **một slot**. Một tenant có lưu lượng cao sẽ trở thành **hot slot/hot primary**, khiến việc thêm nhiều Redis node không chia được tải tenant ấy theo key.

**Nên đặt tag theo đơn vị cần thao tác nguyên tử**, chẳng hạn một sản phẩm `{tenant-A:p-42}`, thay vì gom cả tenant vào một slot chỉ vì dễ nhóm tên.

## 5. Quy trình định tuyến của Redis Cluster client

Một Cluster-aware client thường thực hiện các bước:

```text
1. Kết nối một hoặc nhiều bootstrap node.
2. Nhận topology, biết slot nào thuộc primary nào.
3. Với một key K:
       slot = CRC16(hashInput(K)) mod 16384
       owner = currentSlotMap[slot]
       gửi GET/SET tới owner.
4. Nếu owner đổi:
       xử lý redirect / refresh topology trong budget.
5. Trả value/nil hoặc lỗi có phân loại.
```

Sơ đồ:

```mermaid
sequenceDiagram
    participant API as API
    participant C as Cluster-aware client
    participant A as Redis Primary A
    participant B as Redis Primary B
    API->>C: GET product:{t-A:p-42}:value
    Note over C: Hash key -> slot S
    Note over C: Slot map hiện tại: S -> A
    C->>A: GET key
    A-->>C: Giá trị hoặc nil
    C-->>API: Cache result
    Note over C,B: Topology có thể đổi trong tương lai
```

**Bootstrap endpoint không phải một proxy cho mọi slot**: sau khi nhận topology, client có thể phải mở kết nối tới nhiều node được cụm quảng bá. Trong Kubernetes/NAT, địa chỉ quảng bá phải **reachable từ ứng dụng**, nếu không client có thể bootstrap thành công nhưng không truy cập được slot owner thực tế.

### Tại sao không route bằng `hash(key) % số node`?

Một cách làm sai trong ứng dụng:

```java
int selected = Math.floorMod(key.hashCode(), redisNodes.size());
sendTo(redisNodes.get(selected), key);
```

Khi số node tăng từ ba lên bốn, rất nhiều key có thể bị chuyển đến node khác theo phép modulo đó, và nó **không phù hợp routing Redis Cluster**. Redis Cluster giữ cố định **16.384 slot** và thay đổi **slot ownership**, cho phép di chuyển có kiểm soát theo slot.

Nếu dùng Redis Cluster, hãy để **driver Cluster-aware** thực hiện mapping, thay vì business code tự duy trì danh sách primary và chọn node.

## 6. Quan sát slot và topology thực tế

Một số lệnh Redis giúp kiểm tra trạng thái Cluster:

```bash
redis-cli -c -h redis-a.internal -p 6379 CLUSTER INFO

redis-cli -c -h redis-a.internal -p 6379 CLUSTER NODES

redis-cli -c -h redis-a.internal -p 6379 CLUSTER SLOTS

redis-cli -c -h redis-a.internal -p 6379 CLUSTER SHARDS
```

Ý nghĩa khái quát:

| Lệnh | Thông tin |
| --- | --- |
| `CLUSTER INFO` | Tình trạng cluster, tổng slot được gán/đang sẵn sàng và một số chỉ số thông điệp |
| `CLUSTER NODES` | Node ID, vai trò, flags, quan hệ primary/replica và thông tin slot |
| `CLUSTER SLOTS` | Ánh xạ các dải slot tới node phục vụ, dùng được trong nhiều client |
| `CLUSTER SHARDS` | Cấu trúc shard/slot và node theo giao diện được các phiên bản Redis hỗ trợ |
| `CLUSTER KEYSLOT key` | Slot được tính cho một key cụ thể |

**Không phải mọi phiên bản và dịch vụ Redis managed đều cấp quyền cho mọi lệnh.** `CLUSTER SHARDS` cũng phụ thuộc phiên bản. Trong môi trường managed/proxy, dùng API hoặc telemetry được nhà cung cấp hỗ trợ.

### Kết quả nào đáng quan tâm?

```text
cluster_state:ok
cluster_slots_assigned:16384
cluster_slots_ok:16384
cluster_slots_pfail:0
cluster_slots_fail:0
```

Dòng trên chỉ là **minh họa một trạng thái thuận lợi**, không khẳng định tình trạng cụm thực tế. `cluster_state:ok` không chứng minh mọi cache key đúng revision, DB đã được invalidation hoặc mọi API có thể kết nối tới các địa chỉ node. Nó chủ yếu phản ánh trạng thái vận hành Cluster.

## 7. Thêm primary không thay số hash slot

Giả sử ban đầu có ba primary A/B/C. Sau đó bổ sung D:

```text
Trước:
    16.384 slot -> A, B, C

Sau:
    Vẫn 16.384 slot -> A, B, C, D
```

Để D bắt đầu chứa dữ liệu, cụm cần **chuyển một phần slot** và các key tương ứng từ primary cũ sang D. Khi chuyển xong, một slot có owner mới. Công thức tính slot cho từng key **không thay đổi**.

```mermaid
flowchart LR
    S[Slot S] -->|Trước reshard| A[Primary A]
    S -->|Sau reshard| D[Primary D]
    K1[Key K1 thuộc S] --> S
    K2[Key K2 thuộc S] --> S
```

Điều này có ba lợi ích về tư duy:

- **Key identity ổn định:** cùng key vẫn có cùng slot nếu key bytes/hash tag không đổi.
- **Topology thay đổi độc lập:** người vận hành đổi slot owner mà API không cần đổi cách đặt key.
- **Có thể scale theo slot:** thêm primary và phân bố lại nhiều slot để cải thiện dung lượng/tải.

Nhưng **một slot không bị tách thành hai slot** chỉ vì thêm node. Một key đơn lẻ vẫn được route đến một primary owner, vì vậy scale-out không tự phân phối GET của chính một hot key cho nhiều primary.

## 8. Resharding: thời gian chuyển một slot có trạng thái trung gian

**Resharding** là việc thay đổi slot ownership. Trong giai đoạn di chuyển, key của slot đang chuyển có thể chưa ở cùng một nơi như lúc kết thúc.

Các trạng thái nội bộ liên quan thường gồm:

- Node nguồn được đặt ở trạng thái **MIGRATING** cho slot.
- Node đích được đặt ở trạng thái **IMPORTING**.
- Key thuộc slot được chuyển bằng cơ chế do Redis/tool quản lý.
- Client có thể nhận **ASK** trong quá trình chuyển.
- Khi hoàn tất ownership, client có thể nhận **MOVED** nếu vẫn gửi tới owner cũ.

```mermaid
sequenceDiagram
    participant C as Cluster-aware client
    participant A as Source A
    participant D as Destination D
    Note over A,D: Slot S đang được migrate A -> D
    C->>A: GET key thuộc slot S
    A-->>C: ASK slot S -> D khi phù hợp
    C->>D: ASKING; GET key trên cùng kết nối
    D-->>C: Value hoặc nil
    Note over A,D: Slot S chính thức thuộc D
    C->>A: GET key theo map cũ
    A-->>C: MOVED slot S -> D
    C->>D: GET key
    D-->>C: Value
```

Các thông điệp trên là **ví dụ đường đi có thể xảy ra**, không phải mọi lần GET đều phải gặp ASK trước MOVED. Một key có thể còn ở source trong lúc slot đang migrate; kết quả phụ thuộc trạng thái của key và quá trình chuyển.

### App có cần tự chạy lệnh reshard không?

**Thông thường không.** Reshard là trách nhiệm của công cụ/đơn vị vận hành Redis Cluster. Business service cần:

- Dùng client hỗ trợ Redis Cluster.
- Đặt timeout/redirect budget đúng.
- Chịu được lệnh tạm chậm hoặc lỗi có thể retry.
- Không biến redirect thành kết quả `NOT_FOUND`.
- Có backpressure khi cache tạm không đáp ứng.

Không tự động chạy `redis-cli --cluster reshard` từ API khi thấy một key miss. Thao tác thay đổi topology phải thuộc quy trình vận hành có kiểm soát, quan sát và phương án rollback.

## 9. `MOVED` khác `ASK` ở điểm nào?

Hai phản hồi redirect mang ý nghĩa khác nhau:

| Redis response | Ý nghĩa | Hành vi client |
| --- | --- | --- |
| `MOVED slot host:port` | Slot hiện có owner ở node khác | Route tới owner mới, cập nhật/refresh slot map |
| `ASK slot host:port` | Trong giai đoạn chuyển, lệnh này nên gửi tạm đến node đích | Gửi `ASKING` và lệnh trên **cùng kết nối** tới đích, không tự coi đó là ownership vĩnh viễn |

Ví dụ RESP error line:

```text
-MOVED 12345 10.0.0.24:6379
-ASK 12345 10.0.0.24:6379
```

Slot `12345` và endpoint là giá trị **minh họa**, không có liên hệ với key cụ thể trong bài.

### Không phân loại redirect là cache miss

Sai:

```java
try {
    return redisGet(key);
} catch (Exception ex) {
    return null; // Sau đó business coi là product không tồn tại
}
```

Một `MOVED` xảy ra vì client có slot map cũ; nó **không nói key thiếu**. Nếu ứng dụng chuyển tất cả exception thành `null`, nó sẽ trộn:

- Redis nil thật vì key không tồn tại.
- Redirect mà client chưa xử lý.
- Connection timeout.
- `CLUSTERDOWN`.
- Serializer error.
- Source business `NOT_FOUND`.

Đúng hơn, adapter phân biệt **CACHE_HIT**, **CACHE_MISS** và **CACHE_UNAVAILABLE/PROTOCOL_ERROR**, rồi business áp chính sách fallback độc lập.

### Vì sao cần giới hạn redirect?

Một request có thể liên tiếp nhận redirect nếu topology thay đổi nhanh hoặc client giữ map rất cũ. Không thể cho vòng lặp vô hạn.

Cần **max redirects/retries và deadline tổng**. Một client có thể theo redirect hoàn toàn tự động, nhưng vẫn phải biết khi nào dừng và báo cache unavailable. Một request HTTP 100 ms không nên đợi Redis thử mười lần, mỗi lần timeout 200 ms.

## 10. `TRYAGAIN`, `CLUSTERDOWN` và các lỗi khác

Trong lúc slot migration hoặc failover, ngoài `ASK/MOVED` có thể gặp những lỗi:

| Trạng thái | Ý nghĩa thường gặp | Phản ứng phù hợp |
| --- | --- | --- |
| `TRYAGAIN` | Một thao tác hiện chưa xử lý được do trạng thái chuyển hoặc điều kiện tạm | Retry **có giới hạn**, backoff/jitter |
| `CLUSTERDOWN` | Cluster không sẵn sàng phục vụ theo trạng thái/ràng buộc cụm | Degrade/cache unavailable; không busy-loop |
| `READONLY` | Client cố ghi tới node không còn primary/write-capable | Refresh topology, xác minh role |
| `CROSSSLOT` | Lệnh nhiều key vi phạm ràng buộc cùng hash slot | **Sửa key/lệnh**, không kỳ vọng retry chữa |
| `WRONGTYPE` | Dùng lệnh không phù hợp kiểu dữ liệu của key | Sửa hợp đồng dữ liệu/serializer |
| Connection reset/timeout | Mạng, restart, failover hoặc node quá tải | Kết quả lệnh ghi có thể **không chắc đã thực thi** |
| Redis nil (GET) | Không có key tại thời điểm lệnh hoàn tất hợp lệ | Cache miss thật |

**Chỉ Redis nil hợp lệ mới là cache miss thông thường**. Những trạng thái còn lại thuộc routing, availability hoặc lỗi hợp đồng, và không được bị ghi vào negative cache như `NOT_FOUND`.

Với Redis Cluster đang lỗi, nhiều instance cùng fallback xuống PostgreSQL có thể tạo **cache-outage → database-outage**. Cần phân loại đúng lỗi để kích hoạt bulkhead, rate limit, timeout và response degraded phù hợp.

## 11. Multi-key: những thao tác nào bị giới hạn bởi slot?

Một Redis command chỉ tác động tới **một key** thường dễ route: client tính slot và gửi đến owner. Nhưng một số command/transaction/script tác động **nhiều key**.

Ví dụ:

```redis
MGET product:42 product:43
MSET product:42 "A" product:43 "B"
RENAME product:42 product:42:old
```

Trong Redis Cluster, **các thao tác nhiều key có yêu cầu cùng slot** thường không thể chạy trực tiếp khi các key thuộc những slot khác nhau. Một số driver có thể hỗ trợ **chia nhỏ yêu cầu** theo slot cho một số API batch, nhưng kết quả của nhiều lệnh riêng **không có atomicity toàn cụm**.

Ví dụ:

```text
product:42 -> slot S
product:43 -> slot T
S != T

MGET product:42 product:43
    -> có thể CROSSSLOT nếu gửi như một lệnh trực tiếp
```

Không coi hai key có chung tiền tố `product:` là cùng slot.

### Có thể xử lý bằng những cách nào?

1. **GET song song có giới hạn** cho các key độc lập.
2. **Batch theo slot** nếu client hỗ trợ với semantics rõ.
3. **Đặt cùng hash tag** nếu các key thực sự là một đơn vị cần thao tác nguyên tử.
4. **Gói dữ liệu liên quan vào một key** (envelope/hash) nếu phù hợp update/read pattern.
5. Dùng **database transaction hoặc cơ chế phân tán ở tầng nghiệp vụ** nếu cần atomicity xuyên nhiều đối tượng/shard.

**Không cố gom mọi key vào một slot chỉ để `MGET` thuận tiện**. Hot slot và mất phân tán có thể đắt hơn lợi ích giảm một vài round-trip.

## 12. Hash tag giúp gì cho Lua và giao dịch theo một đối tượng?

Ví dụ một product cần ba trạng thái:

```text
catalog:prod:product:{t-A:p-42}:data
catalog:prod:product:{t-A:p-42}:revision-floor
catalog:prod:product:{t-A:p-42}:refresh-lock
```

Các key cùng tag `t-A:p-42`. Do đó có thể thực hiện một Lua script trên những key liên quan **theo ràng buộc cùng slot của Cluster**.

Ví dụ mô hình:

```text
onCacheFill(candidate):
    atomic trong một slot:
        xem revision floor
        xem revision hiện có
        nếu candidate cũ hơn -> reject
        nếu đủ mới -> ghi value với TTL
```

Đây là **một bước bảo vệ chống stale overwrite** sau khi nhiều loader có thể về sai thứ tự. Nhưng hash tag chỉ giúp script đi đến **một primary**; nó không tự chứng minh revision đúng với PostgreSQL.

### Ví dụ Lua đơn giản với cùng-slot keys

```lua
-- KEYS[1]: product:{...}:data
-- KEYS[2]: product:{...}:floor
-- ARGV[1]: candidate revision (số nguyên trong miền an toàn của Lua)
-- ARGV[2]: serialized candidate payload
-- ARGV[3]: TTL milliseconds > 0

local rev = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
local floorText = redis.call('GET', KEYS[2])
local floor = floorText and tonumber(floorText) or -1

if not rev or not ttl or ttl <= 0 or not floor then
    return redis.error_reply('INVALID_ARGUMENT')
end

if rev < floor then
    return 0  -- phiên bản đến muộn không được ghi
end

-- Ví dụ chỉ minh họa một tầng floor. Ghi floor và value trong một script.
redis.call('SET', KEYS[2], ARGV[1])
redis.call('SET', KEYS[1], ARGV[2], 'PX', ttl)
return 1
```

**Giới hạn của ví dụ:**

- Revision phải **tăng đơn điệu** và không được lẫn revision giữa object khác nhau.
- Nguồn hoặc pipeline invalidation phải **nâng floor khi commit mới xuất hiện**; nếu không script không thể biết commit chưa nhận.
- `floor` không có TTL sẽ tốn RAM lâu dài; xóa/evict floor quá sớm có thể cho phép stale fill.
- `tonumber` của Lua có giới hạn biểu diễn số nguyên chính xác; với revision 64-bit lớn cần so sánh/encoding an toàn khác.
- Redis failover có thể làm mất write/floor chưa replication đủ; **cache không thành sổ cái giao dịch bền vững**.
- Nếu muốn hạn chế **cùng revision nhưng payload khác**, schema cần quy định logic bổ sung.
- Bài toán DELETE, recreate/incarnation và cache dẫn xuất cần thiết kế riêng.

**Quan trọng:** đây là mẫu *local atomicity trong một slot*, không phải giải pháp thay transaction DB hay bảo đảm exactly-once của hệ thống phân tán.

## 13. Không có transaction Redis nguyên tử xuyên shard

Giả sử một API cần cập nhật đồng thời:

```text
stock:{t-A:p-42}:view       -> slot S
order:{t-A:o-99}:summary    -> slot T
S != T
```

Một transaction Redis ở node sở hữu S không thể tự cập nhật nguyên tử cả node sở hữu T. Tương tự, Lua được thực thi tại một node và không thể tùy tiện thao tác key ở primary khác.

Cần phân biệt:

- **Atomic trên một node/cùng slot:** Redis thực thi command/script theo semantics của nó.
- **Atomic giữa các shard:** cần một cơ chế khác, thường phức tạp hơn.
- **Atomic với PostgreSQL:** Redis và PostgreSQL không tự tham gia chung một DB transaction chỉ vì service gọi cả hai.
- **Nhất quán giữa nhiều Caffeine L1:** không được đảm bảo từ Redis script.

Trong nghiệp vụ giao dịch như **giữ hàng, thanh toán, trừ số dư**, nên để **nguồn có thẩm quyền** thực thi điều kiện/transaction và dùng cache cho đọc tham khảo hoặc hint. Không cố biến Redis Cluster cross-slot into transaction engine bằng một chuỗi `MULTI`/`EXEC` trên những node khác nhau.

## 14. Redis Cluster replication và failover khác sharding

**Sharding** chia key theo slot cho nhiều primary. **Replication** giữ bản sao dữ liệu của primary trên replica để tăng khả năng phục hồi/đọc theo cấu hình.

```mermaid
flowchart TD
    C[Client] --> MAP[Slot routing]
    MAP --> PA[(Primary A: slots A)]
    MAP --> PB[(Primary B: slots B)]
    MAP --> PC[(Primary C: slots C)]
    PA --> RA[(Replica A)]
    PB --> RB[(Replica B)]
    PC --> RC[(Replica C)]
```

Trong một cấu hình thường gặp:

- Client mặc định đọc/ghi tới primary owner khi không có read-from-replica policy đặc biệt.
- Replica đồng bộ từ primary **bất đồng bộ**, nên có thể chưa nhận mọi write.
- Khi primary lỗi, một replica có thể được promote theo điều kiện/quorum và quy trình failover.
- Slot vẫn là những slot cũ nhưng **owner/role node thay đổi**.
- Client cần refresh routing và kết nối lại.

### Failover có thể làm quan sát cache đổi trạng thái

```text
T0 Primary A nhận SET product rev=18
T1 Kết nối hoặc primary A mất
T2 Replica A' được promote
T3 A' có thể thiếu một số write gần T0 (tùy replication/timing)
```

Redis cache có thể:

- Trả miss cho key từng được ghi.
- Có bản cũ hơn nếu một update/invalidation chưa tới replica.
- Gián đoạn tạm thời trong lúc client refresh topology.
- Gây load nguồn tăng nếu nhiều key mất.

**Đừng giả định một write Redis đã được ACK là luôn bền qua mọi kiểu failover**. Redis cache không thay nguồn dữ liệu có thẩm quyền. Điều này đặc biệt quan trọng với **invalidation markers, version floor, distributed locks** nếu ứng dụng dựa vào chúng để đưa ra cam kết consistency.

## 15. Redis Cluster khác Redis Sentinel và Redis đơn node

| Mô hình | Điều phối chính | Có sharding bằng 16.384 slot không? |
| --- | --- | --- |
| Redis standalone | Một endpoint; không có phân mảnh Cluster | **Không** |
| Redis primary + replica qua Sentinel | Theo dõi/khám phá role primary, hỗ trợ failover | **Không**, trừ kiến trúc khác xây bổ sung |
| Redis Cluster | Key → hash slot → owner, resharding, failover theo Cluster | **Có** |
| Proxy/sharding layer bên ngoài | Theo cách proxy định tuyến | **Phụ thuộc hệ thống**, không tự đồng nghĩa Redis Cluster |

Một Redis đơn node có thể là **cache từ xa dùng chung** cho 50 JVM, nhưng đó chưa phải Redis Cluster có sharding.

Một deployment có Sentinel có thể tự chuyển primary sau sự cố, nhưng **không có thuật toán hash-slot Redis Cluster** cho các key của nó.

Trong dịch vụ managed, người dùng có thể chỉ thấy một endpoint/proxy. Phải xác nhận tài liệu/hợp đồng triển khai: client có cần biết Cluster topology hay proxy đã che giấu hoàn toàn? Không chọn Cluster client hoặc standalone client chỉ dựa vào tên thương mại.

## 16. Spring Boot và Lettuce: sử dụng client nhận biết Cluster

Một ứng dụng Java có thể dùng **Spring Data Redis** với **Lettuce** hoặc driver khác hỗ trợ Redis Cluster. Cần cấu hình bootstrap node, credentials, TLS, timeout, max redirects và topology refresh.

Ví dụ khái niệm trong Spring Boot:

```yaml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
        max-redirects: 5
      timeout: 300ms
```

Đây là **ví dụ cấu hình**, không phải mẫu mang đi chạy thẳng trong mọi môi trường. Prefix property, TLS, username/password và các tùy chọn driver phụ thuộc phiên bản Spring Boot/Spring Data Redis, hạ tầng managed và secret management. Bootstrap endpoints là **địa chỉ thực sự reachable từ API**, không phải tên Redis tự suy ra từ số thứ tự node.

### Cấu hình topology refresh cho Lettuce

```java
import java.time.Duration;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

RedisClusterConfiguration cluster =
    new RedisClusterConfiguration(
        java.util.List.of("redis-a.internal:6379",
                          "redis-b.internal:6379",
                          "redis-c.internal:6379"));
cluster.setMaxRedirects(5);

ClusterTopologyRefreshOptions refresh =
    ClusterTopologyRefreshOptions.builder()
        .enablePeriodicRefresh(Duration.ofSeconds(30))
        .enableAllAdaptiveRefreshTriggers()
        .build();

ClusterClientOptions options = ClusterClientOptions.builder()
    .topologyRefreshOptions(refresh)
    .maxRedirects(5)
    .build();

LettuceClientConfiguration lettuce =
    LettuceClientConfiguration.builder()
        .clientOptions(options)
        .commandTimeout(Duration.ofMillis(300))
        .build();

RedisConnectionFactory factory =
    new LettuceConnectionFactory(cluster, lettuce);
```

Đây là khung cho **các khái niệm cần cấu hình**, không phải bean hoàn chỉnh đã xử lý lifecycle, TLS, authentication, pooling, metrics và tương thích phiên bản. Những phiên bản thư viện khác nhau có thể thay đổi API/option; không copy mã vào production mà bỏ qua integration test.

### Vì sao cần hai kiểu refresh?

- **Periodic topology refresh:** học lại tình trạng slot/role theo chu kỳ.
- **Adaptive refresh:** cập nhật khi có tín hiệu redirect/role change/connection issue được driver hỗ trợ.

Cần hạn chế tốc độ refresh để không tạo storm control-plane khi cụm chập chờn. **Không yêu cầu mọi GET gọi `CLUSTER SLOTS`**: slot map local là cơ chế tối ưu quan trọng của Cluster client.

## 17. Spring Cache abstraction không tự hiểu mọi hệ quả sharding

Với `RedisCacheManager` và `@Cacheable`, ứng dụng có thể cache dữ liệu lên Redis mà không phải tự gọi `CLUSTER KEYSLOT`. Nếu connection factory dùng Cluster client, routing một key thường được xử lý ở driver.

Ví dụ:

```java
@Cacheable(
    cacheManager = "redisCacheManager",
    cacheNames = "productCardV3",
    key = "#tenantId.toString() + ':' + #productId.toString()",
    unless = "#result == null"
)
public ProductCard read(UUID tenantId, UUID productId) {
    return repository.loadCard(tenantId, productId);
}
```

**Không nên hiểu**:

- Spring `@Cacheable` tự tạo transaction xuyên shard.
- Spring tự quản lý version floor sau DB commit.
- Mọi `@CacheEvict` được gửi tới tất cả Caffeine JVM.
- Hai `CacheManager` Caffeine và Redis tự thành một hệ thống L1→L2.
- `sync=true` tự tạo distributed single-flight khi các JVM cùng miss.
- `@Cacheable` tự kiểm tra quyền khi method bị bỏ qua bởi cache hit.

### Cẩn thận với prefix key

Spring Redis Cache thường áp prefix cache name/namespace lên key theo cấu hình. Nếu cần **hash tag** để đồng slot giữa hai cache key, phải kiểm tra **key bytes cuối cùng được serialize**, không chỉ nhìn SpEL key trong annotation.

Ví dụ ý tưởng:

```text
regionA::product:{t-A:p-42}:data
regionB::product:{t-A:p-42}:floor
```

Chúng cùng tag nếu serializer và prefix vẫn giữ nguyên cặp `{t-A:p-42}`. Nhưng nếu prefix vô tình có một hash tag hợp lệ sớm hơn, hoặc serializer mã hóa key khác dự kiến, slot có thể khác.

**Thiết kế key/serializer tập trung và kiểm bằng `CLUSTER KEYSLOT`** giúp tránh giả định sai khi nâng cấp Spring.

## 18. Chọn cache key vừa phân tán tốt vừa đúng nghiệp vụ

Một key cache sản phẩm cần các chiều ảnh hưởng value:

```text
catalog:prod:productView:v3:t:tenant-A:id:p-42:lang:vi
```

Các thành phần:

- **Service/domain** giảm va chạm với hệ thống khác.
- **Environment** tránh dev/staging/prod dùng chung dữ liệu.
- **Schema/view version** hỗ trợ rolling deployment.
- **Tenant** phân biệt dữ liệu người thuê.
- **ID, locale, filter, pagination** khi ảnh hưởng kết quả.

Nếu cần nguyên tử giữa view và revision metadata, có thể thiết kế:

```text
catalog:prod:product:{tenant-A:p-42}:value:v3
catalog:prod:product:{tenant-A:p-42}:floor
```

Nhưng lưu ý một tag `{tenant-A:p-42}` làm **cả value và floor của cùng sản phẩm** đi chung slot; đó là mục đích đúng khi cần CAS. Không cần tag như vậy cho mọi key nếu các thao tác chỉ đọc đơn lẻ, vì tag có thể làm phân bố xấu trong một số mô hình.

### Key phân trang và query

```text
catalog:prod:categoryPage:v2:t:A:c:c9:page:1:sort:popular:filterHash:xyz
```

Các trang kết quả có thể được cache độc lập. Nếu muốn invalidation đồng bộ cả danh sách 100 trang trên nhiều slot, Redis Cluster **không tự cho một transaction xóa toàn bộ cùng lúc**. Có thể dùng generation/namespace, event invalidation và tính toán mức stale chấp nhận, thay vì gom mọi query vào một hash tag gây hot slot.

**Không dùng raw bearer token/email/PII làm phần key** nếu có thể dùng identity nội bộ, hash có kiểm soát hoặc metadata phù hợp. Cache key có thể xuất hiện trong log/tracing; bảo vệ dữ liệu là yêu cầu từ đầu, không phải bước cuối.

## 19. Hash slot và vấn đề “hot key”

Giả sử một product `p-42` được đọc **12.000 lần/giây** trên 24 API instances. Redis Cluster có 6 primary, nhưng key `p-42` vẫn thuộc **một slot, một primary owner**.

```text
Key p-42 -> Slot S -> Primary C
              |
         12.000 GET/s
```

Thêm primary thứ 7 có thể giảm tải từ nhiều key khác nếu chuyển slot hợp lý, nhưng **không tự chia 12.000 GET/s của p-42 thành 6 phần**. Nếu primary C là nút thắt CPU/network do chính key đó, cần giải pháp khác:

1. **Caffeine L1** tại các JVM để phần lớn request hit local.
2. **Giảm kích thước payload** bằng projection hoặc tách read model.
3. **CDN/edge** cho nội dung phù hợp và có hợp đồng quyền/freshness rõ.
4. Đọc replica chỉ khi **consistency cho phép**, hiểu replication lag và driver routing.
5. Điều chỉnh dữ liệu/partition model có chủ đích, không sao chép ngẫu nhiên rồi mất kiểm soát invalidation.

### Phân biệt hot key và hot slot

- **Hot key:** một key được truy cập nhiều bất thường.
- **Hot slot:** một slot chứa một hoặc nhiều key tạo lượng tải lớn.
- **Hot primary:** primary quá tải vì một/nhiều slot hoặc vì memory/network/CPU.

Một primary có thể nóng vì **ít key lớn** dù QPS không quá cao; hoặc nóng vì **một key nhỏ** bị đọc vô cùng nhiều. Cần đo cả **GET/s, bytes/s, latency và memory per node/slot**.

## 20. Định cỡ bộ nhớ theo primary, không theo trung bình Cluster

Giả sử Redis L2 cần giữ một working set hợp lệ **12 GiB** sau khi tính payload + overhead key, và có 4 primary.

Nếu phân bố đều tuyệt đối:

\[
B_{\text{average primary}}=12/4=3\text{ GiB}
\]

Nhưng nếu primary lớn nhất chứa **1,5 lần trung bình**:

\[
B_{\text{hottest primary}}=3\times1{,}5=4{,}5\text{ GiB}
\]

Với mục tiêu phần working set chiếm tối đa 80% budget cache của primary nóng nhất:

\[
B_{\text{cache budget}}\gtrsim4{,}5/0{,}8=5{,}625\text{ GiB}
\]

**Đây là phép tính ví dụ**, không phải khuyến nghị hardcode mỗi Redis node 5,625 GiB. Nó minh họa vì sao không đặt mỗi primary `maxmemory=3GiB` chỉ vì 12/4 bằng 3.

Còn phải cộng các khoản nằm **ngoài budget cache logic**:

- Redis allocator/fragmentation và RSS.
- Client, replication và AOF buffers.
- Persistence/fork/copy-on-write nếu cấu hình dùng.
- Memory transient khi migrate/reshard, nạp warm, phiên bản key cùng tồn tại.
- Dự phòng failover và vai trò replica khi được promote.
- OS/container/sidecar memory.

Một replica thường lưu thêm **bản sao dữ liệu** của primary; số RAM vật lý toàn cụm vì vậy lớn hơn tổng working set logic.

### Slot không bảo đảm cân bằng memory

Redis phân key theo hash slot, **không phân theo số byte**. Ví dụ slot chứa 100 value lớn có thể tốn hơn slot chứa 100.000 value nhỏ. Muốn rebalancing hiệu quả, cần đo **bytes/QPS theo node**, không chỉ số slot mỗi node.

## 21. TTL và eviction hoạt động theo node/shard

Redis key có TTL theo lệnh `EX`/`PX` hoặc chính sách ứng dụng:

```redis
SET "catalog:prod:product:{t-A:p-42}:value:v3" \
    "{\"revision\":18,\"name\":\"Balo\"}" EX 60

PTTL "catalog:prod:product:{t-A:p-42}:value:v3"

TTL "catalog:prod:product:{t-A:p-42}:value:v3"
```

Trong Redis Cluster, client route `SET`/`PTTL`/`TTL` tới owner của slot. Khi slot được migrate bằng cơ chế phù hợp, mục tiêu là di chuyển trạng thái key bao gồm hạn còn lại; **không nên coi reshard là một lần xác nhận lại nguồn** hoặc tự gia hạn hard deadline của dữ liệu.

### Hai nguồn dẫn tới mất entry

1. **Expiration:** key đến hạn TTL.
2. **Eviction:** node thiếu ngân sách theo memory policy và loại key trước TTL.

`maxmemory` và eviction policy là các quyết định **theo node Redis**, không phải một bể RAM toàn cụm tự cân bằng. Một primary có thể eviction dữ dội dù primary khác còn RAM.

**`TTL=-1`** nghĩa key đang tồn tại nhưng không có expire; **`TTL=-2`** nghĩa key không tồn tại tại thời điểm lệnh trả. Một đường `SET` không kèm expire có thể vô tình làm mất TTL và giữ dữ liệu lâu hơn hợp đồng.

### Bảo vệ hard freshness

Một key mới được đọc từ Redis sau reshard **không đồng nghĩa dữ liệu vừa được xác minh ở PostgreSQL**. Nếu có Caffeine L1, đừng reset thời hạn nguồn khi copy:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 18,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": { "productId": "p-42", "name": "Balo" }
}
```

L1/L2 cần giữ `hardExpiresAt` và kiểm tra freshness SLO. Physical TTL bảo vệ residency, nhưng **TTL không tự đảm bảo nguồn chưa thay đổi giữa hai lần kiểm tra**.

## 22. Invalidation sau commit trong một cụm có sharding

Một writer đổi giá `p-42`:

```text
T0 PostgreSQL UPDATE product rev=18
T1 PostgreSQL COMMIT
T2 Consumer invalidate Redis key
T3 Reader cache miss -> đọc bản nguồn phù hợp
```

Nếu Redis key thuộc slot S trên primary C, Cluster client biết gửi `DEL` tới primary owner, kể cả khi slot đã đổi owner.

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant E as Invalidation consumer
    participant R as Redis Cluster
    participant API as Reader
    W->>DB: UPDATE rev17 -> rev18; COMMIT
    W->>E: Event ProductChanged rev18
    E->>R: DEL product key qua Cluster client
    R-->>E: Xác nhận xóa hoặc key đã vắng
    API->>R: GET product key
    R-->>API: MISS
    API->>DB: Nạp bản nguồn phù hợp
```

### Các yêu cầu ngoài việc route đúng

- **Event sau commit:** invalidate trước commit có thể tạo stale fill.
- **Retry/ack đúng:** consumer nhận `MOVED`/`ASK`/temporary failure không được bỏ qua event rồi báo thành công.
- **Caffeine L1:** xóa Redis không tự xóa các bản Caffeine trên mọi JVM.
- **Derived keys:** product view, category list và search page có thể là nhiều key ở nhiều slot.
- **Race:** một reader cũ có thể điền rev17 sau khi consumer đã xóa key vì rev18.
- **Replica lag:** nguồn đọc từ DB replica có thể chưa tới rev18, dù Redis đã miss.
- **Freshness:** đo commit-to-visible; routing đúng chưa chứng minh độ mới.

Nếu consistency đòi chặn stale fill, cần revision floor/generation và atomic write guard phù hợp. Nếu yêu cầu transactional invariant, xác minh ở nguồn có thẩm quyền thay vì phụ thuộc cache.

## 23. Caffeine L1 + Redis Cluster L2: hai bài toán khác nhau

Một kiến trúc nhiều tầng:

```mermaid
flowchart LR
    APP1[API A] --> L1A[Caffeine A]
    APP2[API B] --> L1B[Caffeine B]
    APP3[API C] --> L1C[Caffeine C]
    L1A -->|miss| RC[(Redis Cluster L2)]
    L1B -->|miss| RC
    L1C -->|miss| RC
    RC -->|miss do app xử lý| DB[(PostgreSQL)]
```

Redis Cluster giúp **phân bố các key của L2 trên nhiều primary**. Caffeine giúp **tránh round-trip Redis** cho key nóng tại mỗi JVM. Nhưng:

- Redis Cluster **không tự quản lý** cache L1 trên các JVM.
- Một `DEL` tại Redis **không broadcast** invalidation vào Caffeine.
- Một Caffeine miss và Redis L2 miss có thể dẫn tới **nhiều JVM cùng truy vấn DB**.
- Redis Cluster reshard **không tự yêu cầu flush toàn bộ L1**, vì slot owner thay đổi không đồng nghĩa dữ liệu nghiệp vụ đổi.
- Nếu Redis outage, L1 hit còn hợp lệ có thể tiếp tục phục vụ; L1 miss cần fallback có giới hạn.

### Spring Cache không tự ghép hai tầng

Cấu hình cả `CaffeineCacheManager` và `RedisCacheManager` không mặc nhiên tạo luồng “thử Caffeine, nếu miss thử Redis, rồi promote”. Một adapter nhiều tầng phải quy định rõ:

```text
read:
    L1 hit còn hạn? -> return
    L2 hit còn hạn? -> maybe promote L1 -> return
    source load -> put L2 nếu đủ điều kiện -> maybe put L1

invalidate:
    sau DB commit -> L2 invalidation
    -> xử lý bản sao L1 theo cơ chế đã thiết kế
```

Các bước này cần **sourceRevision, hard deadline, tenant scope, admission và tải nguồn** phù hợp. Redis Cluster chỉ giải quyết **sharding/routing của L2**, không thay toàn bộ cache strategy.

## 24. Cache stampede khi một slot hoặc nhiều key cùng miss

Một key nóng trong Redis Cluster nếu hết TTL vẫn có thể tạo stampede:

```text
24 JVM đồng thời:
    Caffeine L1 miss
    Redis L2 miss
    -> 24 DB queries cùng product nếu mỗi JVM local single-flight
```

Redis L2 là **shared cache**, nhưng khi miss nó **không tự biến 24 loader thành một**.

Có thể cân nhắc:

1. `Caffeine.get(key, loader)` hoặc `LoadingCache` để gộp theo key **trong một JVM**.
2. **Redis distributed lock** hoặc coordinator nếu nguồn rất đắt và số JVM cùng miss vượt ngân sách.
3. **Version guard/fencing** để leader cũ không ghi cache phiên bản thấp sau leader mới.
4. **Refresh trước hạn** cho hot key, giữ hard deadline.
5. **TTL jitter** để nhiều key không hết hạn cùng thời điểm.
6. **Bulkhead/rate limit** khi Redis Cluster không sẵn sàng và request phải đọc nguồn.

### Lock và payload nên đặt cùng slot khi cần

```text
catalog:product:{t-A:p-42}:data
catalog:product:{t-A:p-42}:load-lock
```

Cùng hash tag giúp thao tác Lua/transaction theo key nếu cần. Tuy nhiên, **lock trên Redis Cluster không tự bảo đảm exactly-once**. Lease có thể hết hạn, client có thể mất ACK hoặc primary failover. Không dùng lock này thay giao dịch tài chính/tồn kho ở DB.

### Distributed coordination không chữa hot cache hit

Nếu Redis primary bị nghẽn do **12.000 hit/giây** của một key, distributed lock trên đường miss không giảm số GET. Trường hợp đó ưu tiên **Caffeine L1, giảm payload hoặc phân phối đọc hợp lệ**.

## 25. Khi topology đổi, ứng dụng cần biết điều gì?

Ba sự kiện cần phân biệt:

| Sự kiện | Redis Cluster thay đổi | Điều app cần |
| --- | --- | --- |
| **Reshard** | Một số slot từ primary A sang D | Theo `ASK/MOVED`, refresh slot map |
| **Failover** | Replica được promote, owner/role đổi | Reconnect, refresh topology, xử lý write/TTL không chắc chắn |
| **Node/network unavailable** | Không truy cập được một số slot hoặc cả cluster | Timeout, retry budget, fallback giới hạn, không tạo NOT_FOUND giả |

Một quy trình xử lý đường đọc:

```mermaid
flowchart TD
    A[GET Redis key qua Cluster-aware client] --> B{Kết quả}
    B -->|Value| C[Kiểm tra schema, revision, deadline]
    B -->|Nil| D[Cache MISS]
    B -->|Redirect/temporary| E[Driver route/refresh/retry trong budget]
    E --> F{Có kết quả hợp lệ?}
    F -->|Có| B
    F -->|Hết budget| G[CACHE_UNAVAILABLE]
    C -->|Hợp lệ| R[Trả value]
    C -->|Không đủ mới| H[Load nguồn đạt consistency]
    D --> H
    G --> I{Cho phép fallback?}
    I -->|Có, còn source budget| H
    I -->|Không| J[Degraded response hoặc lỗi]
    H --> K[Version-aware cache fill nếu an toàn]
    K --> R
```

**Một Redis timeout không phải Redis nil.** Nếu cache unavailable, ứng dụng không nên ghi negative cache hoặc trả 404 chỉ để che lỗi. Với dữ liệu cần xác minh giao dịch, nếu nguồn cũng lỗi phải fail-closed theo contract.

## 26. Định lượng khả năng phân tán tải

Giả sử API nhận **60.000 request/giây**, Caffeine L1 hit 90%:

\[
Q_{\text{L2}}=60.000\times(1-0{,}90)=6.000\ \text{GET/s}
\]

Nếu Redis Cluster có 3 primary và key traffic phân bố đều, trung bình mỗi primary khoảng:

\[
Q_{\text{average primary}}\approx6.000/3=2.000\ \text{GET/s}
\]

Nhưng đây chỉ là mức trung bình. Nếu 60% GET L2 thuộc một key, primary chứa slot key đó nhận riêng:

\[
Q_{\text{hot-key}}=6.000\times0{,}60=3.600\ \text{GET/s}
\]

chưa kể các key khác thuộc các slot của nó. Không thể khẳng định mỗi primary nhận đúng 2.000 GET/s.

Giả sử L2 hit rate **trên request L1 miss** là 97%, tải nguồn đơn giản hóa:

\[
Q_{\text{DB}}\approx6.000\times(1-0{,}97)=180\ \text{loads/s}
\]

Mô hình bỏ qua refresh, retry, coalescing, một request gọi nhiều key, failover và eviction. **Không cộng 90% + 97%**: hai hit rate có mẫu số khác nhau.

### Chênh lệch tải sau Redis outage

Nếu Redis L2 unavailable mà L1 hit vẫn 90%, khoảng **6.000 req/s** có thể cần fallback. Nếu DB chỉ chịu **500 source loads/s**, ứng dụng phải có **bulkhead, single-flight, timeout và degrade**; không được để mọi request tràn xuống DB.

Sharding giúp Redis khi hoạt động bình thường; nó **không tự bảo vệ nguồn trong một sự cố toàn cụm**.

## 27. Quan sát: đo slot, node, client và nghiệp vụ

| Tầng | Metric/tín hiệu | Câu hỏi |
| --- | --- | --- |
| **Cluster** | `cluster_state`, slots assigned/ok/fail | Cluster có sẵn sàng theo trạng thái của nó không? |
| **Cluster** | Slot ownership, migrating/importing | Slot đang ở primary nào, có đang reshard không? |
| **Node** | GET/SET QPS, network in/out | Node/slot nào đang bị nóng? |
| **Node** | `used_memory`, RSS, `evicted_keys` | Working set có vừa từng primary không? |
| **Node** | CPU, latency, blocked clients | Có bottleneck ngoài RAM không? |
| **Replication** | Replica lag, backlog, sync events | Failover có rủi ro mất/đọc cũ không? |
| **Client** | `MOVED`/`ASK` rate | Topology thay đổi hoặc slot map cũ? |
| **Client** | Topology refresh success/failure | Client có học được owner mới không? |
| **Client** | `TRYAGAIN`/`CLUSTERDOWN`/timeout | Có lỗi tạm/thời điểm không khả dụng? |
| **Client** | Retry/redirect count, deadline exhausted | Có loop hoặc budget quá lớn không? |
| **Cache** | L1 hit, L2 hit, miss, unavailable | Sharding và L1 có giảm tải nguồn? |
| **Nguồn** | DB QPS, p99 query, pool usage | Có miss storm sau topology change không? |
| **Độ mới** | Source revision gap, commit-to-visible | Có trả dữ liệu cũ dù Redis route đúng không? |
| **Bảo mật** | Cross-tenant validation failures | Cache key có đang chia scope sai không? |

Đừng tạo metric label theo mọi raw key hoặc tenant ID vì cardinality có thể rất lớn. Dùng cache region, node/slot summary và top-K sampling có giới hạn, kèm cơ chế bảo vệ thông tin nhạy cảm.

### Đo cả request latency

Một Redis `MOVED` có thể thêm round-trip. Khi reshard, client topology refresh và key migration có thể tăng **p95/p99**. Đo **API end-to-end latency**, không chỉ Redis node `PING`, vì p99 người dùng còn phụ thuộc queue, fallback nguồn và serialization.

## 28. Runbook khi thiết kế hoặc mở rộng Redis Cluster

### Trước khi triển khai

1. **Phân nhóm key/region:** single-key, multi-key, nhu cầu atomicity.
2. **Thiết kế hash tag tối thiểu:** chỉ những key thực sự cần cùng-slot.
3. **Đo working set:** bytes/key, hot keys, expected QPS, TTL/eviction.
4. **Dự toán per-primary/replica:** tính skew, headroom, failover và reshard peak.
5. **Xác nhận driver Cluster-aware:** bootstrap, `MOVED/ASK`, topology refresh, TLS/ACL.
6. **Kiểm tra network:** mọi advertised node address reachable từ ứng dụng.
7. **Kiểm tra nguồn:** DB bulkhead, single-flight và fallback budget khi Redis outage.
8. **Chuẩn bị canary/test:** scale-out, failover, restart, key version rollout.

### Trong lúc reshard hoặc thay topology

- Theo dõi redirect, `TRYAGAIN`, timeout và p99.
- Không xóa tất cả cache key chỉ vì một số slot đổi owner.
- Không coi `MOVED/ASK` là miss nghiệp vụ.
- Nếu multi-key command lỗi `CROSSSLOT`, sửa thiết kế; không retry vô tận.
- Không tự mở nhiều source loads khi Redis lỗi.
- Theo dõi node đích: memory/network/CPU có thể tăng khi nhận slot.
- Với consumer invalidation, giữ event chưa hoàn thành cho tới khi xử lý đủ theo hợp đồng.
- Nếu cần rollback, phối hợp đơn vị vận hành Cluster; **không tự chuyển slot từ business service**.

### Sau khi hoàn tất

- Xác nhận 16.384 slot được gán/phục vụ như mong đợi.
- Xác nhận client slot map đã cập nhật và redirect trở về baseline.
- Đo per-primary memory/QPS, hotspot, TTL và eviction.
- Đo tổng DB QPS và cache hit sau khi những key/cụm lạnh dần warm lên.
- Kiểm tra dữ liệu không bị stale vượt SLO; invalidation/revision guard còn hoạt động.
- Đo lại autoscale/cold start, cập nhật runbook theo phát hiện thực tế.

## 29. Ma trận kiểm thử kỹ thuật và fault injection

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hai key thường có tên giống nhau | Không giả định cùng slot; kiểm `CLUSTER KEYSLOT` |
| Ba key chung `{t-A:p-42}` | Cùng một slot |
| Key dùng `{}` rỗng | Không giả định tag rỗng được áp dụng |
| Key chứa tenant khác nhau | Dữ liệu/negative cache không trộn tenant |
| 100.000 key cùng tag tenant | Phát hiện hot slot và thiết kế lại phạm vi |
| Thêm một primary D | Tổng slot vẫn 16.384, slot ownership đổi |
| Slot S migrate từ A sang D | Client xử lý `ASK` đúng trong giai đoạn chuyển |
| Client giữ map cũ sau migrate | `MOVED` dẫn tới owner mới/topology refresh |
| `TRYAGAIN` khi migration | Retry bounded, có backoff |
| Redis trả `CLUSTERDOWN` | Cache unavailable, không phải `NOT_FOUND` |
| Node mới quảng bá IP không reachable | Lỗi network rõ ràng, có alert |
| Standalone client nối vào một Cluster node | Test phát hiện không xử lý redirect đầy đủ |
| Multi-key MGET cross-slot | Từ chối hoặc split theo client, không giả atomic cross-slot |
| Lua value + floor khác slot | `CROSSSLOT`/lỗi phù hợp; sửa key/tag |
| Lua value + floor cùng slot | Atomicity một slot được kiểm chứng |
| Redis failover sau cache put ACK | Không mặc định write/floor bền tuyệt đối |
| Redis replica đọc trễ | Không dùng bản cũ cho request đòi `minRevision` |
| Cache key hết TTL ngay sau reshard | Miss hợp lệ, tải nguồn vẫn được kiểm soát |
| Redis key bị eviction trên một primary | Không giả DB đã mất dữ liệu; load có giới hạn |
| Caffeine L1 còn rev17 khi L2 đã DEL | Freshness policy phát hiện/giới hạn stale |
| Loader rev17 về sau invalidation rev18 | Version guard/floor chặn khi yêu cầu |
| 24 JVM cùng miss key nóng | Có local coalescing và source bulkhead |
| Redis outage toàn cụm | DB không bị tràn, degraded response đúng |
| Value nhiều MiB trên hot shard | Thử projection/L1/CDN theo quyền |
| Rolling deploy đổi schema key | Versioned key/serializer tương thích |
| `@Cacheable` chạy trên một JVM | Không giả tự fan-out invalidation đến JVM khác |
| Metrics có raw key làm label | Cardinality bảo đảm có giới hạn |

Các case về routing/failover nên chạy trên **Redis Cluster thử nghiệm thật hoặc môi trường đại diện**. Mock Redis String trong một JVM không thể tái hiện `ASK/MOVED`, hash slot migration, node failover hoặc các địa chỉ quảng bá từ Cluster.

## 30. Bài tập thực hành: từ ba lên bốn primary

Một nền tảng thương mại có:

```text
Spring Boot API: 24 JVM
Caffeine L1: TTL 10 giây
Redis Cluster L2: 3 primary + mỗi primary 1 replica
PostgreSQL: nguồn có thẩm quyền

Traffic:
  Tổng 60.000 GET/s
  L1 hit = 90%
  L2 hit có điều kiện trên L1 miss = 97%
  Một product p-42 chiếm 60% GET vào L2

Memory:
  Working set Redis L2 toàn cụm = 12 GiB
  Hiện có ba primary với memory lệch theo key/slot

Kế hoạch:
  Thêm primary D
  Chuyển một phần slot từ A/B/C sang D
  Invalidation event tới đúng lúc slot của p-42 đang migrate

Ràng buộc:
  Product view hiển thị phải đạt freshness SLO
  Thanh toán/trừ tồn kho phải xác minh tại nguồn
  Redis unavailable không được dồn quá 500 load/s xuống DB
```

### Câu hỏi

1. Redis Cluster dùng bao nhiêu slot trước và sau khi thêm D?
2. Công thức tính slot của một key thông thường là gì? Hash tag thay đầu vào băm thế nào?
3. Nếu A/B/C ban đầu sở hữu các dải minh họa 0–5460, 5461–10922, 10923–16383, tổng số slot là bao nhiêu?
4. Sau khi thêm D, hash slot của `product:p-42` có đổi không nếu **key bytes giữ nguyên**?
5. Nếu slot của p-42 được chuyển A → D, cache client có thể thấy `ASK` và `MOVED` ở những thời điểm nào?
6. Khi gặp `ASK`, vì sao client cần `ASKING` và không được ngay lập tức đổi ownership vĩnh viễn?
7. Hai key `product:{t-A:p-42}:value` và `product:{t-A:p-42}:floor` có cùng slot không? Vì sao?
8. Nếu tag mọi key là `{tenant-A}`, hệ quả với tenant có 2 triệu key và QPS rất cao là gì?
9. Với 60.000 GET/s và L1 hit 90%, Redis L2 nhận khoảng bao nhiêu GET/s?
10. Nếu 60% L2 GET dồn vào p-42, có bao nhiêu GET/s chỉ cho key đó? Thêm primary có tự chia key này không?
11. Với L2 hit 97% trên số L1 miss, tải nguồn đơn giản hóa là bao nhiêu load/s?
12. Nếu Redis unavailable nhưng L1 hit vẫn 90%, làm thế nào tránh 6.000 req/s chảy xuống DB chỉ chịu 500 load/s?
13. Writer commit rev18 rồi consumer `DEL` gặp `MOVED`. Có được ack event và bỏ qua invalidation không?
14. Reader rev17 đã đọc trước commit, tới chậm sau `DEL`, rủi ro gì? Hash slot routing đúng có đủ ngăn không?
15. Nếu primary A failover, tại sao một replica mới được promote có thể chưa có mọi write/DEL gần đây?
16. Những chỉ số nào giúp biết việc thêm D cải thiện memory/QPS nhưng không làm xấu p99 hoặc độ mới?

### Gợi ý tính toán

**Hash slot:** luôn có **16.384 slot**. Thêm primary đổi **owner**, không đổi hàm tính slot. Ba dải trong ví dụ có \(5.461+5.462+5.461=16.384\) slot.

**Tải Redis:**

\[
Q_{L2}=60.000(1-0{,}90)=6.000\text{ GET/s}
\]

**Hot key p-42:**

\[
Q_{\text{p-42}}=6.000\times0{,}60=3.600\text{ GET/s}
\]

**Nguồn dữ liệu:**

\[
Q_{\text{DB}}\approx6.000(1-0{,}97)=180\text{ loads/s}
\]

Các phép tính giả định một lookup/load tương ứng và bỏ qua retry, refresh, multi-key, batch hoặc lỗi.

**Sự cố:** nếu Redis outage, 6.000 L2 lookup có thể trở thành 6.000 lượt cần fallback. Phải dùng single-flight, giới hạn tải DB, timeout/backoff, ưu tiên nghiệp vụ và degraded/error response khi không còn ngân sách; **không mở vô hạn truy vấn nguồn**.

**Nhất quán:** `ASK/MOVED` chỉ là routing. `DEL` đúng node vẫn cần invalidation sau commit, revision/floor khi có stale fill và quản lý Caffeine L1 trên các JVM. Giao dịch thanh toán/tồn kho dùng nguồn có thẩm quyền.

### Checklist thiết kế Redis Cluster

- [ ] Hiểu 16.384 slot cố định và mapping key → slot → primary.
- [ ] Biết CRC16/XMODEM với toàn key hoặc hash tag.
- [ ] Dùng `CLUSTER KEYSLOT` kiểm tra key/tag thực tế.
- [ ] Không gom toàn bộ tenant vào một hash tag chỉ để dễ MGET.
- [ ] Những key phải atomic cùng nhau mới được chủ động co-locate theo tag.
- [ ] Multi-key command/Lua/transaction tuân thủ ràng buộc slot.
- [ ] Redis client Cluster-aware, có redirect/timeout/topology refresh phù hợp.
- [ ] Endpoint node được quảng bá reachable, TLS/ACL cấu hình đầy đủ.
- [ ] Phân biệt `MOVED`, `ASK`, `TRYAGAIN`, `CROSSSLOT`, nil và unavailable.
- [ ] Có kế hoạch reshard/failover và test trên cụm thật.
- [ ] Size memory/QPS theo primary nóng nhất, không chỉ trung bình.
- [ ] Replica và failover không bị coi là nhất quán mạnh với database.
- [ ] TTL, eviction, invalidation và version guard được thiết kế cùng cache key.
- [ ] Caffeine L1 không bị coi là tự đồng bộ khi Redis L2 thay đổi.
- [ ] Có single-flight/backpressure và Redis outage fallback budget.
- [ ] Đo p95/p99, Redis/DB QPS, node memory, redirect và commit-to-visible.
- [ ] Không dùng Redis cache làm nguồn quyết định giao dịch cuối cùng.

## Kết luận

**Redis Cluster phân mảnh cache bằng cách ánh xạ mỗi key vào một trong 16.384 hash slot, rồi ánh xạ slot đó tới primary đang sở hữu.** Công thức CRC16 và quy tắc hash tag giúp định vị key ổn định khi số node thay đổi. Muốn mở rộng, hệ thống **chuyển slot giữa các primary**, không thay đổi số slot; client cần hiểu topology và xử lý **`ASK`/`MOVED`** đúng.

Hash tag là công cụ mạnh để đặt các key liên quan vào **cùng slot** cho thao tác nhiều key hoặc CAS, nhưng **gom tag quá rộng** có thể tạo hot slot và phá lợi ích sharding. Một lệnh atomic tại một Redis primary không đồng nghĩa transaction xuyên shard hoặc nhất quán mạnh với PostgreSQL. Vì vậy, muốn cache phân tán thực sự hữu ích, phải phối hợp **Cluster-aware client, key design, TTL/eviction, invalidation sau commit, source revision, Caffeine L1, chống stampede và giới hạn fallback**, rồi đo **memory/QPS theo primary, p95/p99 và độ mới dữ liệu**.
