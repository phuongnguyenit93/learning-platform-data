# Phân biệt phân mảnh dữ liệu với nhân bản dữ liệu

> **Chương:** Cache phân tán  
> **Module:** `DATA_CACHING`

## 1. Một cụm Redis nhiều node có tự động vừa chứa nhiều dữ liệu, vừa không mất dữ liệu?

Một ứng dụng thương mại điện tử sử dụng Redis để giảm độ trễ đọc thông tin sản phẩm. Khi lượng sản phẩm tăng, Redis hiện tại không đủ bộ nhớ. Nhóm vận hành đề xuất thêm ba máy và đặt mỗi máy một bản Redis giống hệt nhau. Có người kỳ vọng tổng dung lượng cache tăng gấp ba; người khác kỳ vọng mọi bản đều có thể phục vụ đọc thay nhau khi một máy lỗi.

**Hai kỳ vọng này tương ứng với hai cơ chế khác nhau:**

- **Phân mảnh dữ liệu (sharding/partitioning):** chia tập key thành nhiều phần; mỗi shard chịu trách nhiệm một phần dữ liệu. Mục tiêu chính là **mở rộng dung lượng và phân tán tải**.
- **Nhân bản dữ liệu (replication):** giữ nhiều bản sao của một tập dữ liệu/shard. Mục tiêu chính là **tăng khả năng phục hồi và khả dụng**, đôi khi tăng năng lực đọc nếu kiến trúc cho phép dùng replica đọc.

Nếu ba máy đều giữ **toàn bộ** cache, dung lượng key *duy nhất* không tự tăng gấp ba. Nếu ba máy giữ ba phần khác nhau mà không có replica, dung lượng tổng tăng, nhưng mất một máy sẽ làm mất khả năng truy cập phần dữ liệu trên máy đó cho đến khi phục hồi hoặc nạp lại.

Một cụm có thể dùng **cả phân mảnh lẫn nhân bản**: chia key thành các shard, sau đó nhân bản từng shard. Đây là nền tảng để hiểu Redis Cluster, các lớp cache phân tán và cách chúng tương tác với Caffeine, Spring Cache, cache key, TTL, eviction, invalidation và chống cache stampede.

Trong module **DATA_CACHING**, bài toán không chỉ là nhanh hơn. Thiết kế còn phải kiểm soát **tính đúng đắn, độ mới, tải nguồn và ngân sách bộ nhớ** khi một shard quá tải, một replica chậm hoặc quá trình failover diễn ra.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt sharding và replication theo **vị trí key, dung lượng, thông lượng, chịu lỗi và tính nhất quán**.
2. Vẽ sơ đồ một cụm dùng chỉ sharding, chỉ replication và kết hợp cả hai.
3. Ước lượng dung lượng dữ liệu duy nhất, dung lượng RAM vật lý và chi phí theo số shard/replica.
4. Giải thích phân phối key, hash slot, chuyển shard, hot key, hot shard và dữ liệu lệch tải.
5. Nhận biết Redis Cluster khác mô hình Redis primary–replica/Sentinel, và các giới hạn của replica bất đồng bộ.
6. Thiết kế đường đọc/ghi có TTL, invalidation, version guard và kiểm soát miss khi có L1 Caffeine, L2 Redis.
7. Kiểm thử lỗi shard, replica, failover, rebalance và độ trễ bằng các chỉ số phù hợp.

## 2. Một số thuật ngữ cần phân biệt

| Thuật ngữ | Nghĩa trong hệ thống cache | Không nên nhầm với |
| --- | --- | --- |
| **Key** | Định danh bản cache, ví dụ `catalog:product:P42` | ID database chưa chắc là cache key đầy đủ |
| **Shard/partition** | Phần tập key được gán cho một nhóm node quản lý | Bản sao đầy đủ của toàn bộ tập key |
| **Primary/leader** | Node nhận vai trò chính trong việc ghi của một shard theo giao thức cụ thể | Nguồn dữ liệu nghiệp vụ có thẩm quyền là database |
| **Replica/follower** | Node giữ bản sao dữ liệu của primary/shard tương ứng | Shard khác chứa key khác |
| **Replication factor** | Số bản dữ liệu mong muốn của **mỗi shard**, thường tính cả primary | Số shard |
| **Routing/placement** | Quy tắc xác định key thuộc shard nào | Chọn replica nào để đọc |
| **Rebalance/resharding** | Chuyển quyền sở hữu hoặc key giữa các shard/node | Sao chép bản dữ liệu thành replica theo nghĩa thông thường |
| **Failover** | Chuyển vai trò phục vụ khi primary lỗi | Bảo đảm không mất ghi hay không có thời gian gián đoạn |

**Phân mảnh và nhân bản là hai trục độc lập của kiến trúc.** Có thể tăng một trục mà không tăng trục kia, nhưng lợi ích và chi phí sẽ khác nhau.

## 3. Sharding: mỗi shard giữ một phần key

Giả sử có chín key sản phẩm và ba shard:

```text
Toàn bộ tập key:
P01 P02 P03 P04 P05 P06 P07 P08 P09

Shard A: P01 P04 P07
Shard B: P02 P05 P08
Shard C: P03 P06 P09
```

Đây là **phân phối minh họa**, không phải thứ tự Redis sẽ tự dùng. Cùng một key theo quy tắc phân phối xác định phải tới đúng shard đang sở hữu nó. Khi người dùng yêu cầu `P05`, client/gateway phải tìm shard B thay vì hỏi ngẫu nhiên một trong ba node.

```mermaid
flowchart TD
    R[Request theo cache key] --> M[Hàm định tuyến / bảng slot]
    M --> A[Shard A: P01, P04, P07]
    M --> B[Shard B: P02, P05, P08]
    M --> C[Shard C: P03, P06, P09]
    A --> SA[(Bộ nhớ A)]
    B --> SB[(Bộ nhớ B)]
    C --> SC[(Bộ nhớ C)]
```

### 3.1. Lợi ích của sharding

- **Tăng dung lượng tập key duy nhất:** ba shard có thể giữ các key khác nhau thay vì mỗi node phải giữ toàn bộ dataset.
- **Phân tán request:** nếu key và traffic tương đối cân bằng, mỗi shard xử lý một phần thao tác.
- **Mở rộng ngang:** thêm shard có thể tăng capacity và throughput, trong phạm vi network, routing và sự cân bằng tải.
- **Cô lập một phần tài nguyên:** nếu shard A bị áp lực bộ nhớ, các key trên B và C có thể tiếp tục phục vụ; tuy nhiên một ứng dụng còn phụ thuộc vào A vẫn bị ảnh hưởng.

### 3.2. Đổi lại sharding làm tăng điều gì?

- Cần **định tuyến** theo key và quản lý thông tin shard sở hữu key.
- Rebalance khi thêm/bớt shard có thể gây miss, chuyển key và tăng tải mạng.
- Một request cần nhiều key thuộc nhiều shard phải thực hiện nhiều thao tác/round trip hoặc xử lý ràng buộc multi-key.
- **Hot key** hoặc **hot shard** có thể bị quá tải dù tổng cụm vẫn còn CPU/RAM.
- Nếu shard chưa có replica, mất node có thể làm mất cache của cả phần key đó, gây tăng tải database khi cần tái nạp.

**Sharding không có nghĩa dữ liệu được nhân bản.** Ba shard chỉ giữ ba phần khác nhau vẫn là ba điểm rủi ro riêng nếu không có cơ chế dự phòng hoặc khả năng tái nạp phù hợp.

## 4. Replication: một shard có nhiều bản sao

Giả sử dataset chỉ có một phần dữ liệu `P01...P09`; với một primary và hai replicas:

```text
Primary:   P01 P02 P03 P04 P05 P06 P07 P08 P09
Replica 1: P01 P02 P03 P04 P05 P06 P07 P08 P09
Replica 2: P01 P02 P03 P04 P05 P06 P07 P08 P09
```

Ba node giữ **ba bản của cùng tập key**. Tổng RAM dành cho bản sao có thể tăng gần ba lần (chưa tính overhead khác), nhưng số **key duy nhất** có thể chứa không tăng tương ứng.

```mermaid
flowchart LR
    W[Ứng dụng ghi] --> P[(Primary: dataset X)]
    P -->|Truyền thay đổi| R1[(Replica 1: bản sao X)]
    P -->|Truyền thay đổi| R2[(Replica 2: bản sao X)]
    C[Ứng dụng đọc] --> P
```

Sơ đồ thể hiện **đường đọc qua primary** cho đơn giản. Một số hệ thống cho phép đọc replica để phân tán đọc, nhưng phải chấp nhận/phòng tránh độ trễ đồng bộ theo hợp đồng.

### 4.1. Replication đem lại gì?

- **Dự phòng:** một replica phù hợp có thể được thăng cấp nếu primary gặp lỗi, theo chính sách failover của hệ thống.
- **Khả năng tiếp tục phục vụ:** tránh phải nạp lại toàn bộ shard từ đầu khi còn bản sao đủ điều kiện.
- **Tiềm năng mở rộng đọc:** nếu kiến trúc định tuyến đọc tới replica và hợp đồng cho phép, có thể chia tải đọc.
- **Cơ sở sao lưu/khôi phục nhất định:** replication cung cấp bản sao đang vận hành; nhưng **không thay thế backup độc lập hoặc nguồn dữ liệu bền vững**.

### 4.2. Replication không tự bảo đảm điều gì?

- Không làm dung lượng **key duy nhất** tăng nếu mọi node giữ cùng tập.
- Không tự khiến mọi replica lập tức thấy ghi vừa được primary xác nhận.
- Không bảo đảm mọi ghi vừa ACK trên primary đã tới replica trước khi primary lỗi.
- Không chống việc xóa nhầm key: thao tác xóa hợp lệ hoặc lỗi có thể được nhân bản theo giao thức.
- Không bảo đảm không có gián đoạn khi failover; client cần phát hiện topology mới và retry trong deadline.

Với cache, mất một số key có thể chấp nhận được nếu database còn giữ dữ liệu gốc. Tuy nhiên **khả năng nạp lại không đồng nghĩa chi phí nạp lại là nhỏ**: cold misses có thể gây cache stampede và làm nguồn quá tải.

## 5. Bảng so sánh: khi nào cần sharding, khi nào cần replication?

| Tiêu chí | Sharding | Replication |
| --- | --- | --- |
| Quy tắc lưu | Key khác nhau được chia qua các shard | Cùng key/dataset được giữ ở nhiều bản sao |
| Mục tiêu chính | Mở rộng tập key duy nhất, chia tải | Khả dụng, phục hồi, có thể chia tải đọc |
| Tăng dung lượng dữ liệu duy nhất? | **Có thể**, khi thêm shard và tải cân bằng | **Không tự tăng**, nếu chỉ sao chép cùng dataset |
| RAM vật lý | Chia dữ liệu lên nhiều node | Tốn thêm RAM cho mỗi bản sao |
| Read routing | Chọn shard sở hữu key | Chọn primary/replica của shard theo freshness policy |
| Write routing | Đến shard sở hữu key | Ghi vào primary/theo giao thức, lan sang replica |
| Hot key | Vẫn tập trung trên shard của key | Có thể san tải đọc nếu replica-read được phép; vẫn có giới hạn |
| Node lỗi | Mất quyền truy cập phần key trên shard lỗi nếu không có dự phòng | Có thể failover sang replica hợp lệ |
| Rủi ro consistency | Di chuyển shard, stale route, nhiều tầng cache | Replication lag, failover, ghi chưa được nhân bản |
| Complexity | Routing, resharding, cân bằng key/traffic | Đồng bộ bản sao, election/failover, replica-read policy |

Không có lựa chọn nào “tốt hơn” trong mọi tình huống. Hệ thống lớn thường cần **sharding để đủ capacity** và **replication cho mỗi shard để có dự phòng**.

## 6. Kết hợp cả hai: shard nào cũng có replica

Giả sử hệ thống có ba shard A, B, C. Mỗi shard có một primary và một replica:

```mermaid
flowchart TB
    APP[Cache client có routing] --> PA[(Primary A: keys nhóm A)]
    APP --> PB[(Primary B: keys nhóm B)]
    APP --> PC[(Primary C: keys nhóm C)]
    PA -->|Replication| RA[(Replica A)]
    PB -->|Replication| RB[(Replica B)]
    PC -->|Replication| RC[(Replica C)]
```

**Tổng cộng: ba phần dữ liệu khác nhau, mỗi phần có hai bản sao, sáu node lưu dữ liệu.**

Không có một replica duy nhất nào cần giữ **cả ba shard** trong sơ đồ này. Replica A sao chép shard A, replica B sao chép shard B, tương tự với C. Khi primary B lỗi, replica B có thể được chọn làm primary mới theo cơ chế failover; các shard A và C vẫn là các phân vùng riêng.

### 6.1. Công thức dung lượng cơ bản

Gọi:

- `D`: tổng dung lượng logic của **tập dữ liệu duy nhất** cần cache.
- `S`: số shard primary có dữ liệu khác nhau.
- `R`: số bản sao trên mỗi shard, **bao gồm primary**; ví dụ một primary + một replica thì `R = 2`.
- `H`: hệ số overhead ngoài payload (key metadata, allocator, encoding, v.v.).
- `u`: tỷ lệ sử dụng ngân sách bộ nhớ cho dữ liệu theo thiết kế, dành phần `1-u` làm headroom.

Nếu chia tải gần cân bằng:

```text
Dữ liệu duy nhất trung bình trên mỗi shard ≈ D / S

Số node lưu dữ liệu, khi mỗi bản sao ở một node ≈ S × R

Dung lượng payload sao chép toàn cụm ≈ D × R

RAM ngân sách trung bình cho mỗi node chứa một shard copy
    ≈ (D / S) × H / u
```

Đây là **mô hình sizing ban đầu**, không phải công thức phân bố chính xác của Redis Cluster. Nó chưa xét key skew, replication buffers, snapshot/AOF, client buffers, failover headroom, OS và cách bố trí nhiều shard trên một node.

### 6.2. Ví dụ tính bộ nhớ: 240 GiB dữ liệu duy nhất

Giả sử:

1. Có **240 GiB** payload và cấu trúc key cần lưu theo ước lượng ban đầu.
2. Chia đều thành **3 shard primary** ⇒ 80 GiB tập dữ liệu duy nhất trên mỗi shard.
3. Mỗi shard có **1 replica** ⇒ replication factor `R = 2`, tổng 6 node.
4. Ước tính overhead nhân **1,30** so với payload đã chọn làm cơ sở.
5. Chỉ sử dụng **80%** ngân sách RAM mục tiêu của mỗi node, dành 20% headroom trong mô hình.

```text
Dung lượng logic mỗi shard = 240 / 3 = 80 GiB

Nhu cầu tính cả overhead của mỗi shard copy
    = 80 × 1,30 = 104 GiB

Ngân sách trung bình mỗi node
    = 104 / 0,80 = 130 GiB

6 node × 130 GiB = 780 GiB ngân sách bộ nhớ toàn cụm

Payload duy nhất:            240 GiB
Payload tính cả 1 replica:   480 GiB
Ngân sách sau overhead/headroom: khoảng 780 GiB
```

Ví dụ này **không có nghĩa Redis cần đúng 780 GiB** trong mọi triển khai. Các hệ số là giả định; bộ nhớ dành cho OS, persistence, allocator, Redis replication buffers, client connections, workload và replica failover phải đo/định mức cụ thể. Điểm cần nhớ: **tăng replica từ 1 lên 2 bản sao làm tăng chi phí lưu trữ bản sao, nhưng không gấp đôi số key duy nhất có thể cache**.

### 6.3. Khi có hai replica cho mỗi shard

Nếu giữ nguyên `D=240 GiB` và `S=3` nhưng đặt một primary + hai replicas trên mỗi shard, `R=3`. Về mặt lý thuyết, dữ liệu payload toàn cụm thành `240 × 3 = 720 GiB`, chưa tính overhead. Số bản sao tăng khả năng dự phòng theo placement/failure domain, **không biến dataset duy nhất thành 720 GiB**.

## 7. Phân phối key vào shard: routing quan trọng hơn số máy

Một cơ chế phổ biến là băm cache key để gán nó tới vị trí/shard:

```text
shard = hash(canonicalCacheKey) % shardCount
```

Công thức modulo chỉ là **ví dụ đơn giản**, không phải cách Redis Cluster định tuyến. Nó có vấn đề khi tăng từ 3 lên 4 shard: nhiều key đổi vị trí, có thể gây miss hàng loạt hoặc cần di chuyển dữ liệu lớn.

### 7.1. Consistent hashing và virtual nodes

**Consistent hashing** gán key và node lên một vòng băm. Khi thêm/bớt node, thường chỉ một phần key cần đổi chủ sở hữu thay vì đa số key như modulo đơn giản. Dùng **virtual nodes** có thể giúp phân bố đều hơn khi kích thước/tải node khác nhau.

Các hệ thống còn có **rendezvous hashing**, bảng phân vùng cố định hoặc chiến lược theo vùng/tenant. Không thuật toán băm nào tự bảo đảm cân bằng **QPS**: phân bố key đồng đều chưa chắc phân bố số lần đọc đồng đều.

### 7.2. Redis Cluster và hash slots

Redis Cluster dùng **16.384 hash slots**, mỗi key được gán một slot rồi slot được sở hữu bởi một shard primary. Việc thêm/bớt primary thường bao gồm **di chuyển slot và dữ liệu liên quan** giữa các node.

```text
cache key → hash slot (0..16383) → primary sở hữu slot
                                        └→ replica của primary
```

Trong môi trường Redis Cluster test, có thể quan sát:

```redis
CLUSTER KEYSLOT catalog:product:P42
CLUSTER KEYSLOT catalog:product:P99
CLUSTER SLOTS
```

`CLUSTER KEYSLOT` cho biết slot của key; `CLUSTER SLOTS` phản ánh ánh xạ slot theo thông tin node được hỏi. Để quan sát trạng thái thật, client còn phải xử lý thay đổi topology; kết quả từ một node tại một thời điểm không phải bảng bất biến.

### 7.3. Client phải định tuyến theo slot

Khi request gửi tới node không sở hữu slot, Redis Cluster có thể phản hồi **`MOVED`**; trong quá trình chuyển slot còn có trường hợp **`ASK`**. Client hỗ trợ cluster thường cập nhật/điều chỉnh routing và gửi lại theo giao thức.

Một client chỉ biết “Redis host:6379” nhưng **không hiểu cluster**, hoặc một proxy không hỗ trợ các chuyển hướng này, có thể gặp lỗi khi shard thay đổi. Kiểm tra cluster-aware client/connection factory, retry có deadline và topo refresh trong kiến trúc thực tế.

### 7.4. Hash tags: nhiều key thuộc cùng slot

Redis Cluster cho phép dùng phần trong dấu ngoặc nhọn `{...}` làm hash tag. Các key có **cùng phần tag hợp lệ** sẽ cùng hash slot:

```redis
CLUSTER KEYSLOT cart:{tenantA:cart77}:items
CLUSTER KEYSLOT cart:{tenantA:cart77}:total
```

Điều này hữu ích cho một số thao tác multi-key cần cùng slot, nhưng **không nên dùng một hashtag chung cho mọi sản phẩm hoặc toàn tenant lớn**, vì có thể dồn tất cả key đó vào một slot và tạo hot shard. Không cho rằng hash tag tự làm multi-key operations giữa các slot trở nên nguyên tử; hãy xác minh các lệnh/script/transaction cụ thể có yêu cầu cùng slot.

## 8. Redis primary–replica, Sentinel và Cluster khác nhau thế nào?

| Kiến trúc | Cách lưu dữ liệu | Mục đích chính | Có tự phân mảnh tập key? |
| --- | --- | --- | --- |
| Một Redis đơn lẻ | Một node giữ toàn tập key | Đơn giản, cache nhỏ | Không |
| Redis primary + replicas | Replica giữ bản sao dataset của primary | Dự phòng, có thể replica-read | **Không** |
| Redis cùng Sentinel | Sentinel giám sát/điều phối phát hiện lỗi và failover cho topology primary–replica | Giúp tự động failover và discovery | **Không** |
| Redis Cluster | Nhiều primary sở hữu các hash slots, thường mỗi primary có replicas | Sharding + failover tùy cấu hình | **Có** |

Sentinel không phải một hình thức sharding. Nó hỗ trợ theo dõi, bầu/chuyển primary và hướng dẫn client tìm primary mới; các instance trong **một nhóm primary–replica** vẫn là các bản của cùng dataset.

Redis Cluster vừa phân phối slots qua nhiều primary, vừa có thể dùng replica cho mỗi primary để phục hồi sau lỗi. Tuy vậy, **không có replica cho một shard** thì shard đó không có bản sao để được promote khi primary mất.

### 8.1. Redis replication thông thường là bất đồng bộ

Trong mô hình Redis primary–replica, thay đổi từ primary được truyền tới replica **không mặc định là giao dịch commit đồng bộ trên cả hai**. Ví dụ:

```text
T0  Client SET cache:P42=v8 trên primary
T1  Primary ACK cho client
T2  Primary gặp lỗi trước khi replica nhận v8
T3  Replica chỉ có v7 được chọn làm primary
T4  Client đọc lại và có thể thấy v7 hoặc miss
```

Đối với cache, hệ thống có thể **nạp lại từ database có thẩm quyền** khi phát hiện sự không khớp. Nhưng không được giả định “đã nhận ACK Redis ghi” nghĩa là dữ liệu được lưu bền vững trên mọi replica hoặc đáp ứng linearizability.

Nếu cấu hình cho phép đọc từ replica, cần xem xét **replica lag**, source version và giới hạn độ mới. Những chính sách chờ replica xác nhận hoặc persistence có thể cải thiện một số trường hợp nhưng không nên được diễn giải là “zero data loss” nếu chưa chứng minh toàn bộ fault model.

### 8.2. Replication không phải backup

Nếu ứng dụng vô tình chạy invalidation diện rộng hoặc xóa namespace, thao tác đó có thể được sao chép sang replicas. Nếu lỗi dữ liệu bắt nguồn từ writer, nhiều bản sao có thể chứa **cùng giá trị sai**.

Database gốc, snapshot/backup phù hợp và quy trình khôi phục vẫn cần được thiết kế theo mức quan trọng dữ liệu. Cache thường là lớp có thể tái tạo, nhưng nguồn tái tạo có thể không chịu được toàn bộ cold misses cùng lúc.

## 9. Dung lượng, eviction và TTL trên các shard

### 9.1. Shard nào đầy thì shard đó bị ảnh hưởng

Trong Redis Cluster, các giới hạn `maxmemory` và chính sách eviction liên quan vận hành ở phạm vi **Redis instance/node**, không tự phân chia một ngân sách toàn cụm hoàn hảo. Nếu shard A bị hot key hoặc big key làm đầy, A có thể eviction nhiều trong khi B và C vẫn dư RAM.

```text
Shard A: 95% ngân sách → eviction tăng → hit rate A giảm
Shard B: 55% ngân sách → còn headroom
Shard C: 40% ngân sách → còn headroom
```

Tổng RAM toàn cụm còn dư **không có nghĩa key trên A có thể tự dùng RAM của B**. Cần điều chỉnh slot placement, thiết kế key, quota/admission hoặc tăng capacity đúng nơi, đồng thời kiểm tra hệ quả của rebalance.

### 9.2. TTL không phải quota theo shard

TTL có thể giới hạn thời gian sống của entry và giảm tích tụ dữ liệu cũ, nhưng không bảo đảm cân bằng phân bố. Nếu một shard tạo 100.000 key mới trong một phút, nó vẫn có thể đầy trước khi TTL đến hạn.

Một key có TTL một giờ vẫn có thể bị eviction sớm; key không có TTL có thể bị eviction theo policy cho phép. Nếu dùng policy Redis loại `volatile-*`, các key không có expiry có thể không nằm trong tập ứng viên eviction; phải kiểm tra `maxmemory-policy` cùng phân bố TTL.

### 9.3. Replicas cũng tiêu thụ bộ nhớ

Nhân bản một shard giữ thêm một tập dữ liệu tương ứng. Replica không phải nơi lưu các key khác với primary để “mở rộng” dung lượng; nó cần đủ nguồn lực để giữ và đồng bộ **bản sao của shard đó**, xử lý catch-up hoặc được thăng cấp.

Đừng chỉ lấy `used_memory` của primary rồi báo đây là toàn bộ chi phí cụm. Cần theo dõi memory/RSS, fragmentation, buffer, persistence, network và tài nguyên trên cả replica, đặc biệt khi rebuild hoặc failover.

## 10. Hot key và hot shard: thêm shard chưa chắc giảm tải

Một **hot key** có thể nhận quá nhiều lượt đọc:

```text
Tổng traffic: 900 RPS
P42 một mình: 600 RPS
300 RPS còn lại chia đều trên ba shard

Shard sở hữu P42 ≈ 600 + 100 = 700 RPS
Hai shard còn lại ≈ 100 RPS mỗi shard
```

Ba shard nhưng **không chia tải thành 300/300/300 RPS**. Hash key phân phối **định danh**, không chia từng request của một key ra nhiều shard. Nếu tiếp tục thêm shard, hot key vẫn tập trung tại một shard theo routing thường gặp.

### 10.1. Giải pháp cho hot key

- **Caffeine L1** ở từng JVM có thể giảm lượt đi Redis cho hot key, nhưng tăng bộ nhớ sao chép local và cần kiểm soát invalidation.
- **Read replicas**, nếu được bật và hợp đồng độ mới cho phép, có thể san một số lượt đọc; replication lag phải được chấp nhận hoặc kiểm soát.
- **Prewarm và refresh có kiểm soát**, tránh đồng loạt miss khi TTL hết.
- **Per-key single-flight** giảm duplicate source loads khi hot key miss; ở nhiều JVM có thể cần điều phối phù hợp nếu nguồn chịu tải kém.
- **Rate limit/bulkhead** ngăn một key hoặc nhóm khách hàng chiếm hết connection pool.
- Xem lại payload size, cache key cardinality, request pattern và độ nóng trên mỗi node trước khi quyết định reshard.

### 10.2. Hot shard do placement kém

Không phải mọi lệch tải đều đến từ một key đơn. Nhiều key nóng có thể tình cờ cùng shard, một tenant lớn có thể bị gắn chung hashtag, hoặc value của một nhóm có kích thước lớn.

Cách điều tra:

1. Quan sát QPS, latency, CPU và memory **theo shard**.
2. Tách read/write rate, key cardinality và phân bố kích thước key.
3. Kiểm tra slot sở hữu, hash tags và các top keys theo cách sampling an toàn.
4. Phân loại hot key, hot slot và lệch memory; mỗi trường hợp có hướng xử lý khác nhau.
5. Nếu cần rebalance, kiểm tra tác động đến network, cache misses và Redis client routing.

## 11. Invalidation và tính nhất quán khi có sharding + replication

Đường ghi ứng dụng thường là:

```text
Write API → Database COMMIT → invalidation key ở cache
                                  ↓
                      Primary của shard sở hữu key
                                  ↓
                        Replicas của shard đó
                                  ↓
                     Các Caffeine L1 per JVM (nếu có)
```

Hình minh họa không có nghĩa invalidation từ primary Redis **tự truyền tới Caffeine L1**. Phân phối invalidation đến L1 là trách nhiệm của ứng dụng hoặc hạ tầng riêng.

### 11.1. Hai loại trễ khác nhau

- **Trễ invalidation từ nguồn:** DB commit trước, sự kiện/`DEL` có thể tới Redis sau.
- **Trễ replication:** Redis primary đã nhận `DEL`/`SET`, replica có thể chưa áp dụng ngay.

Nếu client đọc từ replica đang lag, vẫn có thể thấy bản cũ dù primary đã invalidation. Nếu client hit Caffeine L1 cũ, nó **không hỏi Redis**, nên dù Redis replica đã đồng bộ đầy đủ vẫn có thể trả bản stale.

### 11.2. Race giữa loader và invalidation

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant W as Write service
    participant P as Primary shard
    participant R as Replica
    A->>DB: Load P42 v7 (chậm)
    W->>DB: Update P42 v8, COMMIT
    W->>P: DEL cache:P42
    P-->>W: Đã xóa ở primary
    P-->>R: Replicate thay đổi (có thể trễ)
    A->>P: SET cache:P42=v7 đến muộn
    Note over P: Bản v7 có thể xuất hiện lại nếu thiếu version guard
```

Sharding/replication **không giải quyết** race này. Cần thiết kế invalidation, version/generation, tombstone khi delete, hoặc đường đọc nguồn có thẩm quyền cho dữ liệu nhạy cảm.

### 11.3. Sau failover vẫn có thể đọc phiên bản cũ

Nếu replica được promote nhưng chưa nhận bản cập nhật mới nhất, cache có thể chứa value cũ hoặc thiếu key. Với dữ liệu mô tả cho phép eventual consistency có thể chấp nhận tạm thời; với giá chốt đơn, tồn kho và quyền nhạy cảm, **không được dựa vào Redis cache** để quyết định nếu hợp đồng đòi độ mới/chính xác mạnh.

**Lưu version trong cached value giúp so sánh**, nhưng nếu source version được lấy từ một tầng cache cũng stale, việc có thêm field version không tạo ra strong consistency. Điều kiện đọc có thẩm quyền phải được định nghĩa rõ.

## 12. Cache-aside, read-through và cache nhiều tầng

### 12.1. Shard routing nằm ở tầng dữ liệu, không phải loader

Trong cache-aside:

```text
Client request
  → cacheClient.get(key)
      → route tới shard owner
      → hit: trả cache
      → miss: application load database
                rồi cacheClient.put(key, value, TTL)
```

Trong read-through/loader abstraction, bước load nguồn được đóng gói khác, nhưng **vẫn phải route đúng key tới shard** và xử lý miss/trạng thái lỗi. Tên “read-through” không có nghĩa Redis tự biết cách gọi repository nếu ứng dụng chỉ dùng Redis GET/SET.

### 12.2. L1 Caffeine không tự trở thành Redis replica

Giả sử có bốn JVM, mỗi JVM giữ cache local:

```text
Request
   ↓
L1: Caffeine trên JVM đang phục vụ
   ↓ miss
L2: Redis Cluster (routing theo hash slot)
   ↓ miss
Nguồn dữ liệu có thẩm quyền
```

Các Caffeine L1 có thể **tình cờ cùng lưu một hot key**, nhưng đây là **các cache riêng được nạp theo request**, không phải các managed replicas có replication log, thứ tự áp dụng, failover và cam kết đồng bộ như Redis replication.

Sự khác biệt:

| Thuộc tính | Caffeine L1 ở mỗi JVM | Redis replica của một shard |
| --- | --- | --- |
| Tập key | Phụ thuộc traffic vào từng JVM | Bản sao tập key của shard primary theo cơ chế replication |
| Cập nhật | Loader/invalidation của ứng dụng | Theo dòng đồng bộ từ primary Redis |
| Restart | Mất local cache và phải làm ấm lại | Có cơ chế reconnect/resync/khôi phục theo cấu hình |
| Giúp failover Redis? | Có thể phục vụ một số hit local nếu phù hợp hợp đồng | Có thể được promote thay primary theo topology |
| Bảo đảm freshness | Phụ thuộc TTL, version và event L1 | Phụ thuộc replication lag và chính sách đọc |

Không gọi “bốn JVM Caffeine nhân bản Redis bốn lần” theo nghĩa replica chính thức. Và không lấy tổng RAM L1 để tính capacity của Redis Cluster.

### 12.3. Số lần đọc nguồn trong mô hình hai tầng

Giả sử có 1.000 request:

```text
L1 hit 70% số request          → 700 request trả tại JVM
L1 miss                      → 300 request xuống Redis Cluster
L2 hit 80% trong 300 request → 240 request trả từ Redis
L2 miss                      → 60 request đọc nguồn

Tỷ lệ miss nguồn = 60 / 1.000 = 6%
```

80% L2 hit có mẫu số **300 lần truy cập L2**, không phải 1.000 request đầu cuối. Khi Redis Cluster lỗi, nguồn có thể đột ngột chịu nhiều hơn 60 request nếu những cache L1 chưa có key tương ứng. Cần tính kế hoạch fallback, timeout và rate limit dựa trên **đường request thực**, không chỉ một tỷ lệ hit toàn cụm.

## 13. Spring Cache trong một cụm Redis phân tán

`@Cacheable` của Spring mô tả **ngữ nghĩa sử dụng cache tại mức ứng dụng**. Nó không tự quyết định cần bao nhiêu shard/replica hay biến cache local thành bản sao Redis có điều phối.

Ví dụ:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#productId")
    public ProductView find(String productId) {
        return repository.loadView(productId);
    }
}
```

Trong ví dụ, `ProductView` và `ProductRepository` là kiểu của ứng dụng. Spring cần `@EnableCaching` và `CacheManager` được cấu hình đúng. Nếu sử dụng Redis Cluster, connection factory/client phải hiểu topology và slot routing; nếu dùng Caffeine, dữ liệu nằm tại JVM.

### 13.1. Phác thảo cấu hình Redis Cluster với Spring Data Redis

```java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisClusterConfiguration cluster =
            new RedisClusterConfiguration(List.of(
                "redis-node-a:6379",
                "redis-node-b:6379",
                "redis-node-c:6379"
            ));
        return new LettuceConnectionFactory(cluster);
    }

    @Bean
    RedisCacheManager cacheManager(RedisConnectionFactory factory) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5));
        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

Đây là **mẫu minh họa**, cần imports, dependencies, cấu hình xác thực/TLS, topology và phiên bản Spring Data Redis phù hợp. Danh sách node là **điểm kết nối ban đầu** để khám phá cluster, không có nghĩa chỉ ba địa chỉ trong code sẽ luôn là ba shard đúng; topology và replicas có thể thay đổi. TTL 5 phút cũng chỉ là giả định nghiệp vụ, không phải cấu hình chuẩn cho mọi cache.

Điểm quan trọng: `@Cacheable` và `RedisCacheManager` cung cấp abstraction ghi/đọc cache. **Khả năng sharding/replication nằm ở Redis topology và cluster-aware client**. Không suy từ tên cache `products` rằng Spring sẽ tạo một shard riêng hoặc một replication factor riêng.

### 13.2. Những giới hạn cần kiểm tra

- `@Cacheable(sync = true)` yêu cầu provider gộp computation nếu hỗ trợ, **không bảo đảm một loader duy nhất trên mọi JVM**.
- Gọi một phương thức `@Cacheable` từ chính bean trong chế độ Spring proxy thường có thể bỏ qua caching interception.
- `@CacheEvict` xóa entry trong CacheManager được gọi, không mặc định phát invalidation đến mọi Caffeine L1 ở các JVM khác.
- Cache manager default TTL/serialization không bảo đảm value có version phù hợp với read-after-write.
- Những multi-key operations, batch hoặc Lua scripts trên Redis Cluster cần kiểm tra ràng buộc **cùng slot** và semantics của client/provider.

## 14. Rebalancing: khi shard thay đổi chủ sở hữu

Khi thêm Redis primary, cluster cần phân phối lại một số hash slots sang node mới. Đó là **thay đổi nơi đặt key**, khác với việc tạo thêm replica của shard hiện tại.

```mermaid
flowchart LR
    A[Trước: Slots chia cho Primary A, B] --> M[Di chuyển một phần slots và key]
    M --> C[Sau: Slots chia cho Primary A, B, C]
    C --> D[Client cập nhật định tuyến]
    D --> E[Theo dõi miss, latency, source load]
```

### 14.1. Rủi ro trong quá trình reshard

- **Chuyển hướng client:** topo cũ khiến `MOVED`/`ASK`, tăng độ trễ nếu client xử lý kém.
- **Network và CPU:** di chuyển nhiều key/slot dùng tài nguyên của node cũ và mới.
- **Hot slot:** không nên chuyển tất cả slot nặng sang cùng một node chỉ để cân số lượng slot.
- **Eviction:** node đích không đủ headroom có thể làm mất cache entry trong quá trình cân bằng.
- **Cache miss:** ứng dụng có thể trải qua transient miss/lỗi, dẫn tới loader đồng loạt truy vấn DB.
- **Thứ tự ghi:** client, worker và hệ thống invalidation phải thích ứng khi owner thay đổi; không tự ghi vào node cũ bằng đường bypass.

### 14.2. Reshard không tự nhân đôi dữ liệu về mặt logic

Trong quá trình migration có thể tồn tại trạng thái trung gian/copy phục vụ chuyển dữ liệu, nhưng mục tiêu cuối của sharding là **mỗi key thuộc shard sở hữu slot của nó** cùng các replicas được cấu hình. Không được tính dữ liệu tạm chuyển shard thành “dataset logic mới” hoặc coi nó là phương án backup.

### 14.3. Runbook triển khai an toàn

1. Kiểm tra memory, slot distribution, hot keys, replica health và nguồn DB trước khi thay topology.
2. Đảm bảo cluster client xử lý redirect, topology refresh và timeout trong giới hạn.
3. Thực hiện trên tập slot nhỏ trước, đo latency, Redis CPU/network, replication lag và cache miss.
4. Giới hạn tốc độ migration để tránh cạnh tranh tài nguyên với request thật.
5. Theo dõi origin QPS, p95/p99 và mức tăng loader đồng thời.
6. Có phương án dừng/rollback tùy giai đoạn mà công cụ hỗ trợ; không tự giả định mọi thao tác chuyển slot đều đảo ngược tức thì.
7. Sau khi ổn định, kiểm tra ownership/replica placement và loại bỏ cấu hình route tĩnh đã lỗi thời.

## 15. Thử nghiệm lỗi: primary, replica và cache client

Một thiết kế có replica chỉ hữu ích nếu **failover thật sự vận hành được** và các request xử lý trạng thái chuyển tiếp đúng hợp đồng.

### 15.1. Một shard primary lỗi

Kịch bản: shard B có primary B1 và replica B2. B1 mất kết nối. Cluster có thể promote B2 nếu đạt điều kiện và đủ thành phần theo thuật toán failover.

Ứng dụng cần:

- Nhận diện lỗi và làm mới routing theo topology.
- Retry có giới hạn, tránh retry storm trên các request cùng key.
- Xử lý key bị thiếu hoặc stale sau failover; không giả định replica đồng bộ tuyệt đối.
- Bảo vệ database trước đợt miss nếu nhiều key không được giữ.
- Báo lỗi phù hợp nếu không còn đường đọc đảm bảo đúng đắn cho endpoint nhạy cảm.

### 15.2. Replica lỗi nhưng primary còn

Khi B2 lỗi, B1 vẫn có thể phục vụ nếu cấu hình và trạng thái cụm cho phép. Tuy nhiên **khả năng chịu lỗi giảm** vì shard B không còn bản sao dự phòng cho một sự cố tiếp theo. Dashboard phải cảnh báo replica lag/replication link/down và số bản sao còn khỏe, không chỉ xem API vẫn trả 200.

### 15.3. Cụm mất nhiều node cùng vùng lỗi

Nếu primary và replica của shard B nằm trên cùng failure domain, một lỗi nguồn điện/rack/zone có thể làm mất **cả hai**. Replication factor 2 chỉ có ích về availability nếu placement thực sự phân tán rủi ro và quorum/failover đủ điều kiện.

Không nói “hai replicas nghĩa chịu được mọi lỗi hai node” mà không xét **node thuộc shard nào, fault domain và điều kiện bầu primary**.

## 16. Bảng lựa chọn kiến trúc theo nhu cầu

| Nhu cầu | Kiến trúc có thể phù hợp | Lý do | Rủi ro cần đo |
| --- | --- | --- | --- |
| Cache nhỏ, có thể tái nạp, downtime ngắn chấp nhận được | Một Redis hoặc Caffeine local | Ít thành phần, đơn giản | Cold start, một điểm lỗi, dung lượng giới hạn |
| Một dataset vừa, cần tự failover | Redis primary–replica với Sentinel hoặc cơ chế tương đương | Có bản sao và quản lý chuyển primary | Replication lag, thời gian failover |
| Tập key vượt RAM một node | Redis Cluster nhiều primary | Chia key/slots để mở rộng capacity | Routing, hot shard, rebalance |
| Tập key lớn và cần dự phòng mỗi phần | Redis Cluster + replica cho mỗi primary | Kết hợp capacity và failover | Chi phí RAM/network, replica lag |
| Read rất nóng trên nhiều JVM | Caffeine L1 + Redis L2 phù hợp | Giảm network hits lên Redis | Invalidation L1, footprint per JVM |
| Phần lớn request vào một hot key | L1/read replica/refresh/coalescing theo policy | Sharding không tự chia một key | Độ mới, nguồn burst khi miss |
| Bảo đảm ngay sau ghi với quyết định nghiệp vụ quan trọng | Đọc/ghi tại nguồn có thẩm quyền, cache có version guard hoặc bypass | Replica eventual chưa đủ để quyết định | Tải nguồn, timeout, latency |

Hãy chọn theo **đầu ra cần đạt** (capacity, khả dụng, độ trễ, độ mới) thay vì bắt đầu bằng “cần nhiều node hơn” rồi tự gán lợi ích cho topology.

## 17. Checklist kiểm thử và đo lường

### 17.1. Ma trận kiểm thử

| Test | Cách tạo tình huống | Kết quả cần kiểm chứng |
| --- | --- | --- |
| Phân phối key | Nạp nhiều key đại diện vào cụm | Key đến đúng shard/slot, phân bố không lệch bất thường |
| Nhân bản theo shard | Ghi dữ liệu trên primary A | Replica A nhận bản tương ứng; replica B không được coi là bản của shard A |
| Scaling dung lượng | Tăng shard và rebalance | Dung lượng key duy nhất tăng theo topology, không nhầm với bản sao |
| Scaling replica | Thêm replica cho một shard | Dự phòng tăng, **không** tự tăng dung lượng dataset duy nhất |
| Hot key | 70% traffic tới một key | Phát hiện skew; không giả định thêm shard giải quyết hoàn toàn |
| Hot shard / big keys | Nạp key có weight lớn vào một phần slot | Memory/eviction được đo theo shard |
| Primary down | Ngắt primary một shard trong môi trường test | Failover và client refresh đúng; request timeout có giới hạn |
| Replica lag | Làm chậm đồng bộ hoặc đọc bản trễ | Không trả stale ở endpoint có freshness yêu cầu |
| Replica down | Mất một bản sao | Shard vẫn hoạt động nếu đủ điều kiện, nhưng cảnh báo mất dự phòng |
| Rebalance | Di chuyển slot/key có tải thực nghiệm | Client xử lý `MOVED`/`ASK` và p99 không vượt ngưỡng đã định |
| Cross-slot multi-key | Thử thao tác trên nhiều key khác slot | Ứng dụng xử lý đúng giới hạn hoặc điều chỉnh hash tags |
| L1 invalidation | DB đổi giá khi nhiều Caffeine JVM đang giữ value | Không giả định Redis đã xóa thì mọi JVM đã cập nhật |
| Cache cold start | Khởi động nhiều node cùng lúc | Origin QPS/concurrency nằm trong ngân sách |
| Eviction và TTL | Đặt giới hạn nhỏ ở một shard | Hiểu rõ expired vs evicted, không suy TTL là quota |
| Failover mất cập nhật gần nhất | Ngắt primary ngay sau ACK trước khi replica catch-up | Đường đọc đáp ứng hợp đồng, khôi phục từ nguồn nếu cần |

**Không thực hiện** shutdown node, `FLUSHALL`, `CONFIG SET` hoặc failover chủ động trên production chỉ để làm bài thử. Dùng môi trường test có topology/traffic đại diện, namespace riêng và phương án phục hồi rõ ràng.

### 17.2. Các metric tối thiểu

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Capacity | `used_memory`/RSS, entry count, big-key distribution **theo node/shard** | Có shard đầy dù cụm còn RAM? |
| Key distribution | Slots/key count, key bytes, partition skew | Phân phối key có cân bằng? |
| Traffic | Ops/sec, read/write mix, bytes/sec **theo shard** | Có hot key/hot shard? |
| Cache efficiency | Hits/misses, eviction, expired keys, warm-up utilization | Đang giữ đúng working set không? |
| Replication | Replica link, sync lag, offset/delay, backlog | Bản sao có bắt kịp primary? |
| Availability | Failover count/duration, timeout/errors, routing redirects | Cụm có phục vụ ổn định khi lỗi? |
| Consistency | Source vs served version, invalidation delay, stale response rate | Đã trả bản cũ vượt hợp đồng chưa? |
| Client | `MOVED`/`ASK` retry, connection errors, topology refresh | Client có hiểu thay đổi placement? |
| Origin | DB/API source QPS, p95/p99, active connections | Cache miss có làm nguồn quá tải? |
| Local L1 | Caffeine hit/miss/eviction, JVM heap/GC **mỗi instance** | L1 có thực sự giảm tải Redis? |

Không chỉ xem **tổng** memory và tổng hit rate. Một shard với 90% timeout có thể bị che bởi các shard khác đang hit nhanh. Nên hiển thị phân bố theo shard và theo nhóm dữ liệu, đồng thời giới hạn label cardinality: không đưa mọi key/user ID vào Prometheus labels.

### 17.3. SLO minh họa

Đặt mục tiêu có thể đo và phù hợp nghiệp vụ:

```text
API danh mục:
  p99 đọc <ngưỡng được thống nhất> trong giờ cao điểm
  origin QPS <ngưỡng DB có thể chịu> khi mất một shard
  thời gian dữ liệu stale <ngân sách cho phép>

Cụm Redis:
  không shard nào vượt ngưỡng memory/CPU đặt trước
  không có replica lag kéo dài ngoài cảnh báo
  failover được xử lý trong deadline của client
```

Chỉ báo ngưỡng chưa có con số trong ví dụ vì phải chọn từ đo lường hiện trạng và SLO ứng dụng, không có ngưỡng phổ quát.

## 18. Bài thực hành: ba topology, cùng tập key

### 18.1. Chuẩn bị

Dùng môi trường Redis test có thể tạo ba cấu hình logic:

**A. Một primary, không replica.** Cả tập key ở một nơi; đơn giản nhưng giới hạn dung lượng và khả dụng.

**B. Một primary với hai replicas.** Vẫn một tập key logic; tài nguyên lưu trữ bản sao tăng nhưng không có sharding.

**C. Ba shard primary, mỗi shard một replica.** Key được phân qua ba shard và mỗi shard có bản sao.

Dùng cùng **100.000 cache keys** và payload cố định theo seed, có một tập hot keys để mô phỏng access skew. Chọn TTL đủ phục vụ thời gian thử nhưng không vượt hợp đồng độ mới; không nạp bí mật/PII thật vào môi trường học tập.

### 18.2. Câu hỏi thực nghiệm

1. Với topology A, tổng key duy nhất và memory trên primary là bao nhiêu?
2. Với topology B, tổng **key duy nhất** có tăng không? Tổng memory trên cả ba node thay đổi thế nào?
3. Với topology C, mỗi shard giữ bao nhiêu key? Replica có giữ đúng key của shard mình không?
4. Khi 60% traffic vào một hot key, shard nào nóng nhất? Việc thêm shard có giảm được hot key QPS không?
5. Thử ngắt replica của một shard trong topology C: API thay đổi thế nào? Dự phòng còn bao nhiêu?
6. Thử ngắt primary, đo failover, lỗi, retry và độ trễ. Có request nào trả version cũ sau failover không?
7. Chuyển một số slots sang shard mới và theo dõi redirect của client; có đợt tăng miss/origin QPS không?
8. Khi làm lạnh Redis và nhiều Caffeine L1 cùng lúc, DB có bị stampede không?
9. Đo p95/p99 và hit ratio **theo shard** thay vì chỉ tổng; nhận diện lệch tải.
10. Nếu dữ liệu nguồn đã thay đổi, thử đọc replica và L1 để kiểm chứng mức freshness theo hợp đồng.

### 18.3. Tiêu chí nghiệm thu

- Giải thích được **vì sao tăng replica không tăng dung lượng dữ liệu duy nhất**.
- Giải thích được **vì sao tăng shard không tự tạo bản sao dự phòng cho từng shard**.
- Cache client route đúng key khi topology thay đổi và xử lý transient redirect trong deadline.
- Không nhầm read replica với nguồn mạnh; có cơ chế kiểm tra version/bypass cho dữ liệu quan trọng.
- Không vượt ngân sách memory, origin QPS và p99 khi cold start, reshard, failover.
- Có dashboard theo shard/replica/L1, thông báo mất dự phòng và quy trình khôi phục.

## 19. Những sai lầm thường gặp

**Sai lầm 1: “Ba replica nghĩa là chứa được ba lần số key duy nhất.”** Replica sao chép cùng dataset; muốn mở rộng capacity logic thường cần sharding.

**Sai lầm 2: “Chia thành ba shard là chịu được một shard lỗi mà không mất dữ liệu.”** Nếu shard lỗi không có replica, phần dữ liệu đó có thể không truy cập được đến khi phục hồi/nạp lại.

**Sai lầm 3: “Redis Sentinel cũng là cơ chế sharding.”** Sentinel tập trung vào giám sát và failover primary–replica, không tự chia key.

**Sai lầm 4: “Redis Cluster có replicas nên mọi bản sao luôn đồng bộ ngay.”** Replication có thể bất đồng bộ; đọc replica và failover có nguy cơ stale/mất cập nhật mới nhất.

**Sai lầm 5: “Tăng shard luôn giải quyết hot key.”** Một key vẫn thuộc một shard owner, có thể khiến shard đó nóng hơn tất cả shard còn lại.

**Sai lầm 6: “Tổng memory còn nhiều nghĩa không shard nào bị eviction.”** Một node có thể đầy trong khi node khác còn dư.

**Sai lầm 7: “Dùng hash(key) % N là cách Redis Cluster hoạt động.”** Redis Cluster dùng hash slots và ánh xạ slot; modulo chỉ là ví dụ đơn giản.

**Sai lầm 8: “Tất cả key có cùng hash tag sẽ luôn tốt hơn.”** Co-location hỗ trợ một số thao tác cùng slot nhưng có thể gây lệch tải/hot shard.

**Sai lầm 9: “Đã `DEL` ở Redis primary thì mọi Caffeine L1 đã được invalidation.”** L1 mỗi JVM có cơ chế riêng, cần event/TTL/version guard phù hợp.

**Sai lầm 10: “Có backup replica nên cache không bao giờ bị mất key.”** Failover, replication lag, operator error, TTL/eviction và mất nhiều failure domains vẫn có thể làm mất bản cache.

**Sai lầm 11: “Sharding làm eventual consistency trở thành strong consistency.”** Placement và replication không tự bảo đảm đọc mới nhất xuyên DB–cache–client.

**Sai lầm 12: “Chỉ cần đo hit rate tổng để kết luận cụm khỏe.”** Cần metric theo shard, replica lag, lỗi redirect, latency đuôi và tải nguồn.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Có 3 Redis node, cả ba lưu cùng bộ 10 triệu key. Đây chủ yếu là sharding hay replication? Dung lượng key duy nhất tăng gấp ba không?

*Gợi ý:* Replication. Nếu cả ba giữ cùng tập, dung lượng key duy nhất không tăng gấp ba.

**Câu 2.** 12 triệu key được chia cho 4 shard, mỗi shard không có replica. Điều gì xảy ra nếu một shard mất và không thể phục hồi nhanh?

*Gợi ý:* Khoảng một phần tập key (giả định phân đều) không còn được cache phục vụ; nguồn có thể bị dồn tải khi nạp lại.

**Câu 3.** Một cụm 3 shard primary, mỗi shard có 2 replica. Có bao nhiêu bản sao dữ liệu của mỗi shard và bao nhiêu node nếu mỗi bản nằm trên một node riêng?

*Gợi ý:* Mỗi shard có 1 primary + 2 replicas = 3 copies; toàn cụm có 3 × 3 = 9 node.

**Câu 4.** Với dữ liệu logic 240 GiB chia đều ba shard, một replica mỗi shard, chỉ tính payload thì tổng payload vật lý được nhân bản là bao nhiêu?

*Gợi ý:* 240 GiB × 2 = 480 GiB, chưa tính overhead và headroom.

**Câu 5.** Redis Cluster chuyển slot và client nhận `MOVED`. Đây là dấu hiệu của sharding hay replication?

*Gợi ý:* Sharding/routing theo slot; client cần làm mới địa chỉ shard owner.

**Câu 6.** Redis Sentinel giúp tự failover một nhóm primary–replica. Có thể dùng Sentinel một mình để phân key thành 5 shard không?

*Gợi ý:* Không. Sentinel không tự tạo sharding.

**Câu 7.** Sau khi Redis primary ACK một `SET`, primary hỏng trước khi replica cập nhật. Replica được promote có chắc chứa value mới nhất không?

*Gợi ý:* Không. Cần xét cơ chế replication và nguồn có thẩm quyền; không tự giả định đồng bộ tức thời.

**Câu 8.** 70% traffic toàn cụm dồn vào một hot key. Thêm ba shard có chắc giải quyết nút thắt không?

*Gợi ý:* Không. Một key thường route đến một shard; cân nhắc L1, replica-read có điều kiện, coalescing hoặc tối ưu key.

**Câu 9.** Redis L2 đã invalidation bản v7 nhưng một Caffeine L1 còn giữ v7. Vì sao request vẫn trả v7?

*Gợi ý:* Hit L1 không hỏi Redis. L1 không tự là replica được đồng bộ theo Redis replication.

**Câu 10.** Một Redis Cluster có slot/key phân bố đều nhưng shard A nhận nhiều QPS hơn. Có mâu thuẫn không?

*Gợi ý:* Không. Hash cân bằng số key chưa chắc cân bằng phân bố lượt đọc; hot keys quyết định QPS.

**Câu 11.** Một lệnh multi-key trên Redis Cluster liên quan hai key nằm khác slot có thể có vấn đề gì?

*Gợi ý:* Một số lệnh/script cần các key cùng slot. Xem xét hash tags và thiết kế transaction, không giả định multi-key cross-slot được hỗ trợ nguyên tử.

**Câu 12.** Cụm có tổng RAM còn dư nhưng shard B liên tục eviction. Nên kiểm tra những gì?

*Gợi ý:* Memory từng node, hot/big keys, slot placement, maxmemory-policy, TTL và khả năng rebalance.

## Ghi nhớ

**Phân mảnh (sharding)** chia **các key khác nhau** ra nhiều shard để mở rộng dung lượng dữ liệu duy nhất và phân tán tải; **nhân bản (replication)** giữ **nhiều bản của cùng một shard** để tăng dự phòng, hỗ trợ failover và đôi khi san đọc. Tăng shard không tự thêm bản sao; tăng replica không tự làm dataset logic lớn hơn. Redis Cluster có thể kết hợp hai cơ chế qua **hash slots + primary/replica**; Redis primary–replica/Sentinel không tự thực hiện sharding.

Trong **DATA_CACHING**, quyết định số shard và replica phải đi kèm kiểm soát **memory theo node, hot key/hot shard, routing, rebalance, replication lag, failover, TTL, eviction, invalidation và tải nguồn khi cache miss**. Caffeine L1 là cache riêng trên từng JVM, không phải replica Redis được quản lý; Spring Cache là abstraction và cần provider/client cluster-aware phù hợp. Chỉ khi đo được **p95/p99, origin QPS, stale response rate, memory và khả dụng theo shard/replica**, kiến trúc cache phân tán mới thực sự vừa nhanh, vừa đáp ứng yêu cầu đúng đắn và vận hành.
