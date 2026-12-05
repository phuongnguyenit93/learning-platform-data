# Tác động của thêm nút, bớt nút và tái cân bằng

> **Chương:** Cache phân tán  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Hiểu những gì xảy ra khi topology cache thay đổi, từ ánh xạ key, di chuyển dữ liệu, lưu lượng mạng, hit rate, bộ nhớ đến tính sẵn sàng và độ mới; thiết kế cách mở rộng/thu hẹp an toàn với Redis Cluster, cache phân mảnh và Caffeine L1.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **thêm nút**, **bớt nút**, **failover**, **resharding** và **rebalancing** trong một hệ thống cache phân tán.
2. Giải thích vì sao cách phân phối key bằng phép chia dư dễ thay đổi hàng loạt khi số nút thay đổi, và consistent hashing/rendezvous hashing có thể giảm số key phải đổi chủ.
3. Phân biệt **chuyển dữ liệu vật lý** trong Redis Cluster với **đổi định tuyến key** ở ứng dụng tự sharding, vốn có thể tạo cache lạnh.
4. Lập kế hoạch thêm/bớt primary và replica, dự trù lưu lượng di chuyển, capacity headroom, hot key và tác động p95/p99.
5. Xử lý thay đổi slot map, chuyển tiếp `MOVED`/`ASK`, retry có giới hạn và trạng thái không chắc chắn trong lúc tái cân bằng.
6. Bảo vệ các đường đọc/ghi, Caffeine L1, TTL, invalidation và revision/generation để không tạo dữ liệu cũ hoặc làm nguồn bị quá tải.
7. Thiết kế thử nghiệm và runbook có tiêu chí dừng khi thay đổi topology trên hệ thống thật.

## 1. Vì sao cache phân tán phải đổi topology?

Một cache tập trung trên một server thường bị giới hạn bởi RAM, CPU, network, khả năng chịu lỗi và tải xử lý key. Khi working set tăng, hệ thống cần nhiều tài nguyên hơn. Thêm nút là một cách **scale out**; bỏ nút có thể để tiết kiệm chi phí, thay phần cứng hoặc tái cơ cấu cluster.

Trong thực tế, một lần “thêm node” có thể mang nhiều ý nghĩa:

- **Thêm primary/shard:** tăng số nơi nhận trách nhiệm lưu các phân vùng key; thường cần chuyển một phần key hoặc thay ánh xạ.
- **Thêm replica:** tăng số bản sao của một shard hoặc năng lực dự phòng/đọc, nhưng không tự tăng dung lượng dữ liệu logic của shard.
- **Thêm API instance có Caffeine L1:** tăng số bản sao cache cục bộ và số client truy cập Redis; không làm Redis tự chia lại key.
- **Thêm proxy/router:** thay đổi đường request đến cache; chưa chắc đổi nơi dữ liệu được lưu.
- **Thay một node lỗi bằng node khác:** có thể liên quan replication/failover trước khi cân bằng lại.

**Điểm xuất phát:** trước khi hỏi “có bao nhiêu nút?”, hãy hỏi **nút đang là primary, replica, client hay local cache**, và ai sở hữu key nào.

### Sơ đồ topology minh họa

```mermaid
flowchart TD
    U["Nhiều API requests"] --> A["API A + Caffeine L1"]
    U --> B["API B + Caffeine L1"]
    A --> R["Redis Cluster routing"]
    B --> R
    R --> S1["Shard 1 primary"]
    R --> S2["Shard 2 primary"]
    R --> S3["Shard 3 primary"]
    S1 -. "Replication" .-> P1["Replica 1"]
    S2 -. "Replication" .-> P2["Replica 2"]
    S3 -. "Replication" .-> P3["Replica 3"]
    S1 --> D["DB / upstream khi miss"]
    S2 --> D
    S3 --> D
```

Sơ đồ chỉ mô tả các luồng logic; trong Redis Cluster, client phù hợp có thể kết nối trực tiếp các nút và theo dõi slot map, không nhất thiết tồn tại một router vật lý duy nhất.

## 2. Thuật ngữ nền tảng

| Thuật ngữ | Nghĩa | Không nên nhầm với |
| --- | --- | --- |
| **Shard/partition** | Một phần keyspace được phân công cho một nhóm tài nguyên | Replica giữ cùng dữ liệu |
| **Primary** | Nút sở hữu/nhận thao tác ghi cho các partition nhất định theo topology | Node chỉ phục vụ bản sao đọc |
| **Replica** | Bản sao dữ liệu của primary, thường để dự phòng/failover | Tăng số partition logic |
| **Scale out** | Tăng tài nguyên bằng thêm node hoặc shard | Tăng RAM cho một node |
| **Scale in** | Giảm tài nguyên bằng rút node/shard | Tắt node ngay không di chuyển dữ liệu |
| **Resharding** | Thay đổi phân công các partition/key giữa shard | Chỉ thêm một replica |
| **Rebalancing** | Tái phân phối trách nhiệm/dữ liệu/tải để đạt mục tiêu cân bằng | Đảm bảo mọi nút có QPS bằng nhau |
| **Failover** | Đổi vai trò để một replica thay primary bị lỗi | Planned scale out |
| **Hot key** | Một key nhận tỷ lệ truy cập hoặc thao tác rất cao | Một node có nhiều key |
| **Cold cache** | Key cần đọc chưa có dữ liệu ở nơi request đang tìm | Key đã hết hạn về nghiệp vụ |

Một cluster có thể cân bằng **số lượng partition** nhưng vẫn mất cân bằng **số byte, QPS hoặc CPU**. Vì vậy phải định nghĩa mục tiêu của rebalancing theo workload, không chỉ theo số shard.

## 3. Hai mô hình phân phối key cần phân biệt

### 3.1. Client/application tự phân mảnh

Ứng dụng quyết định shard theo một hàm như:

```text
node = nodes[hash(cacheKey) mod nodeCount]
```

Ví dụ `cacheKey=product:t42:p17` được gửi tới Redis node B. Nếu số node thay đổi, ứng dụng tính lại kết quả; key vốn nằm ở B có thể được đọc từ C dù C chưa có dữ liệu.

Đây là **thay đổi ánh xạ key**. Nếu không có cơ chế di chuyển dữ liệu hoặc đọc từ vị trí cũ có kiểm soát, ứng dụng sẽ thấy nhiều cache miss và nạp lại từ DB. Những bản cũ có thể tiếp tục chiếm bộ nhớ trên node cũ đến TTL/cleanup.

### 3.2. Redis Cluster quản lý hash slot

Redis Cluster có **16.384 hash slot**. Key được gán vào một slot; topology chỉ rõ primary nào hiện sở hữu slot đó. Khi resharding, cluster/chương trình điều phối **di chuyển key của các slot được chuyển** sang primary đích, thay đổi trạng thái slot và cập nhật khả năng định tuyến.

Đây không đơn thuần là “đổi phép hash rồi chấp nhận mọi cache miss”. Nếu quá trình chuyển key diễn ra chính xác, dữ liệu cache có thể tiếp tục tồn tại ở shard mới, dù có redirect, latency tăng hoặc một số request phải retry trong quá trình chuyển.

**Kết luận:** thêm node vào một cụm Redis Cluster có resharding **không tự đồng nghĩa 25% dữ liệu bị mất**. Ngược lại, đổi danh sách node trong một sharding client tự viết mà không migrate có thể tạo lượng lớn cold miss.

## 4. Tại sao phép chia dư dễ gây remap diện rộng?

Giả sử có ba node:

```text
A, B, C

owner(key) = hash(key) mod 3
```

Khi thêm node D:

```text
A, B, C, D

owner(key) = hash(key) mod 4
```

Với giá trị hash phân bố đều, nhiều key đổi chủ dù ta chỉ muốn cấp bớt khoảng một phần tư dữ liệu cho D. Trong mô hình modulo đơn giản dùng cùng thứ tự node và hàm hash, tỷ lệ key còn nguyên chủ xấp xỉ một phần tư; khoảng **75% key có thể đổi vị trí** khi tăng từ ba lên bốn node.

Con số 75% là nhận xét cho **mô hình modulo 3 → 4 lý tưởng hóa**; thay đổi thứ tự mảng node, trọng số, hàm hash hoặc key distribution làm kết quả khác. Nó không phải số liệu chính thức cho Redis Cluster.

### Hệ quả nếu không migrate

- Request tra một key ở node mới được tính ra, nhưng value vẫn nằm trên node cũ.
- Cache miss đột ngột tăng và DB/upstream bị dồn tải.
- Các key cũ còn trên node cũ gây lãng phí RAM.
- Có thể tồn tại hai bản cùng key ở hai vị trí với revision khác nhau.
- Việc rollback sang sơ đồ cũ cần được tính trước để không dùng bản đã quá hạn.

Chỉ đổi config `nodes.length` rồi deploy mọi API instance cùng lúc là một kiểu scale out dễ gây sự cố.

## 5. Consistent hashing giảm số key phải đổi chủ

Một kỹ thuật phổ biến là **consistent hashing**: đưa cả node và key lên một không gian hash dạng vòng. Key chọn node thích hợp kế tiếp theo quy tắc của vòng.

```text
                  0
            .-----------.
        A  /             \   B
          |   hash ring   |
        D  \             /   C
            '-----------'
       (hình biểu diễn logic, không theo tỷ lệ)
```

Khi thêm D, về lý tưởng chỉ phần key trong một vùng phụ trách mới phải chuyển sang D. Với `N` node đồng đều, thêm một node thường làm khoảng `1/(N+1)` không gian key đổi chủ **nếu phân phối cân bằng**.

Ví dụ thêm node thứ tư vào ba node: trong mô hình lý tưởng, khoảng **25% key** đổi chủ thay vì 75% của modulo. Điều này giảm chi phí di chuyển hoặc số lần miss khi topology đổi.

### Virtual nodes và trọng số

Không gian hash thực có thể lệch nếu mỗi physical node chỉ chiếm một vị trí. Một số hệ thống dùng nhiều **virtual node** trên mỗi physical node:

- Giúp làm mượt phân bố dữ liệu.
- Cho phép máy mạnh sở hữu nhiều phần không gian hơn.
- Hỗ trợ di chuyển từng phần nhỏ thay vì một vùng rất lớn.

Nhưng virtual node cũng làm tăng metadata, tính toán mapping và công việc điều phối. Cần đo actual bytes/QPS; nhiều virtual node không biến một hot key thành nhiều key.

### Rendezvous hashing

Một lựa chọn khác là **rendezvous hashing (highest-random-weight hashing)**: tính điểm ổn định cho từng cặp (key, node), chọn node có điểm cao nhất. Khi thêm/bớt node, chỉ những key chọn node mới hoặc vốn thuộc node bị xóa mới cần đổi chủ, theo điều kiện của thuật toán và phân bố.

Ưu điểm là không cần quản lý một vòng theo cách cũ, nhưng phải dùng hàm hash **ổn định và đủ phân bố**, thống nhất danh sách node, trọng số, và version của thuật toán giữa mọi client. Không sử dụng `String.hashCode()` hoặc hash có thể khác môi trường như một định nghĩa portable không được kiểm chứng cho phân vùng nhiều ngôn ngữ.

**Ghi nhớ:** Redis Cluster sử dụng *hash slot cố định và ánh xạ slot→primary*, không phải mỗi client chạy một consistent-hash ring tùy ý để tìm owner Redis.

## 6. Ví dụ tính: từ ba shard lên bốn shard

Giả sử một Redis Cluster có ba primary, mỗi primary có một replica. Phân bố slot trước thay đổi:

| Primary | Slot sở hữu (xấp xỉ) | Phần keyspace |
| --- | ---: | ---: |
| A | 5.461 | 33,3% |
| B | 5.461 | 33,3% |
| C | 5.462 | 33,3% |
| **Tổng** | **16.384** | **100%** |

Nếu thêm primary D và cân đều slot cho bốn primary:

\[
16.384 / 4 = 4.096\ \text{slots/primary}
\]

D cần nhận khoảng **4.096 slot**, tương đương 25% tổng số slot. Trên phân bố key gần đều theo slot, số key di chuyển có thể gần 25% tổng tập key; nếu một số slot chứa nhiều value lớn/hot key, số byte và chi phí thực tế có thể lệch xa tỷ lệ đó.

### Ước lượng dữ liệu

Giả sử một tập cache có 12 triệu key, footprint dữ liệu trung bình 1,5 KiB/key:

\[
M_{\text{dataset}} \approx
12.000.000 \times 1{,}5\ \text{KiB}
\approx 17{,}17\ \text{GiB}
\]

Trong phân bố đều lý tưởng, mỗi primary ban đầu chứa khoảng 5,72 GiB dataset; sau mở rộng, mỗi primary khoảng 4,29 GiB, chưa tính replication, fragmentation và memory headroom.

Khoảng 25% dữ liệu logic tương đương:

\[
M_{\text{moved}} \approx 17{,}17 \times 0{,}25
\approx 4{,}29\ \text{GiB}
\]

**Không nên lấy 4,29 GiB chia băng thông card mạng để cam kết thời gian migration.** Còn overhead protocol, lock/event loop, key size, persistence, replication, CPU, tốc độ đọc/ghi hiện hữu, hot-key updates và giới hạn throttling.

Nếu có một replica cho mỗi primary, phải dự trù tác động replication, bổ sung/bắt kịp bản sao của D và bộ nhớ/tài nguyên của các replica; **số key logic không bằng tổng số bản lưu trên toàn fleet**.

## 7. Khi thêm một primary: chuyện gì xảy ra theo trình tự?

Một kế hoạch mở rộng Redis Cluster thường gồm các giai đoạn khái niệm:

1. **Capacity preflight:** đo memory, CPU, network, replication lag, eviction và tỷ lệ hot key trên từng shard.
2. **Chuẩn bị node mới:** đúng cấu hình bảo mật, network, persistence/replication và monitoring; chưa vội chuyển nhiều slot.
3. **Đưa node tham gia cluster:** client/cluster phải nhận diện topology theo khả năng provider.
4. **Chọn các slot chuyển:** lấy từ nhiều primary nguồn sao cho cân bằng dữ liệu và tải, không chỉ cân số slot.
5. **Di chuyển key thuộc slot:** điều phối trạng thái migrating/importing và copy/migrate key theo cơ chế cluster/resharding đang dùng.
6. **Cập nhật ownership:** slot map thay đổi; client cần tìm đúng primary mới.
7. **Bắt kịp replica và quan sát:** kiểm tra backlog replication, memory, P99 và source QPS.
8. **Xác minh và đóng:** không còn slot ở trạng thái chuyển dang dở, không có lỗi redirect lặp, dữ liệu hợp lệ còn truy cập được.

Không nên coi **thêm một process/node vào cluster** là đồng nghĩa dataset đã tự cân bằng. Có hệ thống cần tác vụ reshard riêng; topology mới có thể tồn tại trong khi node mới chưa sở hữu nhiều slot.

### Phân bố không đều dù chia slot bằng nhau

Giả sử một slot có các key lớn của một tenant và nhận 15% read QPS. Chuyển slot đó vào D có thể làm D quá tải dù D chỉ sở hữu 25% slot.

Cần xét ít nhất **số byte, QPS/ops, CPU, key count và loại thao tác** khi chọn slot migration.

## 8. Khi bớt một primary: cần rút dữ liệu trước

Với planned scale-in, không nên tắt ngay primary còn sở hữu slot. Một trình tự an toàn:

1. Xác định node cần loại và **các slot đang sở hữu**.
2. Đánh giá primary còn lại có đủ memory và throughput để tiếp nhận không.
3. Chuyển từng phần slot/key sang những primary đích.
4. Chờ client routing cập nhật, replica bắt kịp và các chỉ số ổn định.
5. Xác minh node rút **không còn slot cần phục vụ**.
6. Tháo node khỏi topology theo quy trình cluster/provider, kiểm tra service discovery và monitoring.
7. Theo dõi workload sau scale-in để bảo đảm không tạo eviction storm.

### Bài toán dung lượng ngược

Nếu bốn primary chứa 17,17 GiB dataset cân đều, rút D khiến ba primary còn lại phải chứa trung bình 5,72 GiB — tăng khoảng **33,3% dataset trên mỗi primary** so với trước scale-in (giả định key count và phân bố giữ nguyên).

Nếu mỗi node đang dùng gần `maxmemory` hoặc có ít headroom, scale-in có thể đẩy Redis vào eviction/noeviction trước khi rebalancing hoàn tất. Cần kiểm tra giới hạn process/container, buffer replication, fragmentation và overhead persistence, không chỉ kích thước payload.

## 9. Planned scale-in khác failover do node chết

**Scale-in có kế hoạch** cho phép di chuyển key và thay đổi owner trước khi tắt node. **Failover** xảy ra khi primary không còn khả dụng và một replica được bầu/được điều phối nhận vai trò primary theo cơ chế cluster.

| Khía cạnh | Planned scale-in | Primary failure/failover |
| --- | --- | --- |
| Mục tiêu | Giảm số shard hoặc thay node | Khôi phục khả dụng khi primary lỗi |
| Thời điểm | Có thể lên lịch và giảm tốc | Thường cần phản ứng theo sự cố |
| Di chuyển dữ liệu | Có thể reshard trước | Có thể promote replica có dữ liệu đã đồng bộ, không phải di chuyển toàn keyspace ngay |
| Client routing | Cập nhật có kiểm soát | Có thể gặp timeout/redirect trong chuyển vai |
| Rủi ro mất bản cập nhật | Phụ thuộc quy trình và hạ tầng | Replication bất đồng bộ có thể không lưu được mọi write vừa ACK trước lỗi |
| Nguồn DB | Có thể ít bị ảnh hưởng nếu migration giữ key | Có thể tăng miss/fallback nếu shard chưa phục hồi |
| Điều kiện kết thúc | Node rút không còn trách nhiệm slot | Cluster khôi phục owner hợp lệ và replication khỏe |

**Cảnh báo:** Redis replication thông dụng là bất đồng bộ; failover có thể dẫn đến mất một số cache write mới nhất. Vì cache là bản sao, ứng dụng cần có nguồn có thẩm quyền và cơ chế rebuild/repair. Không dùng Redis Cluster failover như bằng chứng commit dữ liệu nghiệp vụ được bảo đảm mạnh.

Một planned scale-out cũng có thể gặp node fail giữa migration; runbook phải xử lý **sự cố chồng lên rebalancing**, không giả định cluster luôn hoàn toàn ổn định.

## 10. Redis Cluster: hash slot và định tuyến client

Redis Cluster ánh xạ key vào 16.384 slot. Trong dạng thông thường, slot liên quan tới CRC16 của key và phép chia theo số slot; **hash tag** trong cặp ngoặc nhọn có thể chỉ định phần chuỗi dùng để tính slot.

```text
slot = CRC16(key hoặc hash-tag-hợp-lệ) mod 16384
```

Bạn có thể kiểm tra slot của một key bằng Redis CLI:

```redis
CLUSTER KEYSLOT product:t42:p17
CLUSTER KEYSLOT cart:{t42:cart17}:summary
CLUSTER KEYSLOT cart:{t42:cart17}:items
```

Hai key có cùng hash tag hợp lệ `{t42:cart17}` được đưa tới cùng slot theo quy tắc Redis Cluster. Điều này hữu ích với thao tác multi-key cần cùng slot, nhưng cũng có thể tạo **hot slot** nếu nhóm key quá lớn.

### Quan sát topology

```redis
CLUSTER SHARDS
CLUSTER SLOTS
CLUSTER NODES
CLUSTER INFO
```

Tùy phiên bản/client, một số API trả thông tin shard/slot và node liên quan ở định dạng khác nhau. Ứng dụng nên dùng **cluster-aware client** để quản lý topology thay vì tự parse output rồi hardcode owner trong business logic.

**Không** giả định phân bố slot đều nghĩa là key count, used memory hoặc QPS đều; đây là lớp ánh xạ logical partition.

## 11. Hai loại redirect quan trọng: MOVED và ASK

Trong Redis Cluster, client có thể nhận redirect khi gửi request đến node không phù hợp:

- **`MOVED`:** chỉ ra slot hiện được sở hữu tại node khác. Client cluster-aware nên cập nhật hoặc refresh slot map và gửi thao tác tới owner phù hợp.
- **`ASK`:** redirect tạm thời thường liên quan quá trình chuyển slot/key. Client gửi thao tác tới node đích theo đúng giao thức, thường kèm `ASKING`, nhưng **không được coi ASK là lý do cập nhật vĩnh viễn owner slot**.

```text
Client có slot map cũ
   |
   +-- gửi GET(K) tới node A
               |
               +-- MOVED(slot, B)
               |       -> refresh mapping, retry tại B
               |
               +-- ASK(slot, B)
                       -> ASKING tại B cho lần yêu cầu phù hợp
                       -> retry K tại B, chưa đổi hẳn mapping
```

Sơ đồ là mức logic; thư viện Redis Cluster thực tế sẽ xử lý định dạng redirect và số lần retry tương ứng.

### Những sai lầm khi tự xây client

- Gặp `MOVED` rồi retry mãi về node cũ.
- Gặp `ASK` và cập nhật vĩnh viễn slot map trước khi migration hoàn tất.
- Không giới hạn số redirect/retry, khiến request treo lâu hoặc khuếch đại tải.
- Coi mọi redirect là `CACHE_MISS` rồi gọi DB.
- Gửi pipeline/multi-key không tương thích cross-slot sau khi topology đổi.
- Không cập nhật cluster topology khi DNS/node address thay đổi.

**Hướng phù hợp:** dùng Lettuce/Jedis hoặc driver cluster-aware tương thích stack đang triển khai; đặt timeout, redirect limit và metrics thay vì tự viết socket routing dựa trên vài response mẫu.

## 12. Trong lúc resharding, request GET/SET chịu tác động gì?

Không phải tất cả request đều dừng chờ toàn bộ dữ liệu chuyển xong. Trong quá trình chuyển một slot, Redis Cluster có trạng thái liên quan `MIGRATING` tại nguồn và `IMPORTING` tại đích. Tùy key đã chuyển hay chưa, request có thể được phục vụ tại nguồn hoặc được chuyển hướng tới đích theo giao thức.

Trong thời gian đó:

1. Latency có thể tăng do redirect và thao tác di chuyển key.
2. Một số request gặp timeout hoặc retry nếu node đang chịu tải cao.
3. Client topology cũ có thể gửi nhầm node cho đến khi cập nhật.
4. Di chuyển các key lớn/hot có thể gây spike CPU hoặc network.
5. Expiry, invalidation và write xảy ra đồng thời cần được xử lý theo semantics provider.
6. Nếu migration thất bại, slot có thể ở trạng thái chưa hoàn tất và cần runbook recovery.

**Điều cần phân biệt:** việc di chuyển key trong Redis Cluster **thường nhằm bảo toàn value đang tồn tại**, không phải chủ động làm mọi key thành miss để đọc DB. Tuy nhiên quá tải hoặc lỗi client trong migration vẫn có thể tăng miss/fallback và ảnh hưởng người dùng.

### Không tạo “manual dual write” không cần thiết

Ứng dụng dùng Redis Cluster không nên tự quyết định “đang chuyển slot nên ghi cả node A và B” bằng hai kết nối thông thường. Cách đó dễ phá giao thức ownership, tạo bản trùng/đảo thứ tự và làm phức tạp rollback. Nên để cluster/driver thực hiện routing và quy trình resharding chuẩn.

## 13. Bài toán dữ liệu lạnh khi đổi ánh xạ ở sharding tự quản

Với một hệ thống gồm **nhiều Redis độc lập và router do ứng dụng tự viết**, thêm node có thể khiến key được định tuyến sang nơi chưa có value.

Ví dụ:

```text
Trước:
K -> Redis B -> HIT revision 20

Sau khi client đổi hash:
K -> Redis D -> MISS
                     -> DB LOAD revision 21
                     -> PUT Redis D revision 21

Redis B vẫn có revision 20, nhưng một số client cũ còn đọc B.
```

Đây là **dual mapping window**: mỗi phiên bản ứng dụng có thể cho rằng owner khác nhau. Nó không giống resharding native của Redis Cluster.

### Các cách di chuyển

1. **Cold migration:** đổi router, chấp nhận key miss rồi load nguồn; đơn giản nhưng dễ gây cache avalanche.
2. **Pre-copy/backfill:** nạp key trên owner mới trước khi chuyển lưu lượng; cần xử lý update trong lúc copy.
3. **Dual read có thời hạn:** thử owner mới; nếu miss thì thử owner cũ rồi kiểm tra revision/expiry trước khi populate lại.
4. **Controlled dual write:** chỉ dùng khi có version fencing, rõ thời gian và lỗi từng nơi; tăng chi phí và không nguyên tử.
5. **Generation routing:** gắn version/generation cho sơ đồ mapping; thay đổi con trỏ chuyển pha theo thứ tự có kiểm chứng.
6. **Chuyển sang cache có sharding native:** giảm logic migration tự viết nếu phù hợp chi phí/khả năng vận hành.

Không có phương án nào làm dữ liệu nghiệp vụ tự nhất quán. Khi copy, phải bảo vệ race với nguồn vừa commit revision mới.

## 14. Rủi ro của dual read khi migration

Một mẹo thường thấy:

```text
GET newOwner(K) -> MISS
GET oldOwner(K) -> HIT
PUT newOwner(K, oldValue)
RETURN oldValue
```

Nếu nguồn đã commit revision mới sau lần oldOwner được nạp, oldValue có thể stale. Việc copy nó sang node mới và đặt TTL mới có thể làm bản cũ tồn tại thêm lâu.

**Một dual-read an toàn hơn cần:**

- Xác định generation hiện hành của routing và chỉ fallback sang owner cũ trong cửa sổ được phép.
- Bảo vệ min revision hoặc source snapshot version khi request cần độ mới.
- Mang theo remaining TTL/deadline gốc; **không cấp lại TTL đầy đủ** cho dữ liệu cũ.
- Không dùng payload schema cũ khi projection/version khác.
- Có cơ chế dừng fallback khi old shard được retired.
- Quan sát tỷ lệ `old-owner fallback` và stale-version mismatch.
- Nếu không chứng minh giá trị cũ hợp lệ, **đọc nguồn có thẩm quyền hoặc trả lỗi**, không âm thầm trả cache cũ.

### Ví dụ race cần chống

```mermaid
sequenceDiagram
    participant M as Migration job
    participant DB as Database
    participant W as Writer
    participant New as New shard
    M->>DB: Read revision 10
    W->>DB: COMMIT revision 11
    W->>New: Invalidate/publish revision 11
    DB-->>M: Revision 10 (hoàn tất muộn)
    M->>New: Put revision 10
    Note over New: Nếu put mù, bản mới bị ghi lùi!
```

Cần **version-aware publish** ở tầng nhận và fencing theo generation. Kiểm tra `GET revision rồi SET` bằng hai lệnh rời không tự bảo đảm nguyên tử. Nếu key bị xóa/evict, chỉ so với revision hiện có có thể thiếu thông tin: marker generation/min revision phải sống ngoài entry khi yêu cầu nhất quán chặt.

## 15. TTL, expiry và eviction trong lúc tái cân bằng

Khi chuyển dữ liệu giữa shard, các entry không ngừng hết hạn chỉ vì đang migration. TTL và eviction có thể thay đổi số key thực sự phải chuyển hoặc số key tiếp tục có ích.

Điều cần ghi rõ:

- Một entry đã hết hạn có thể không cần di chuyển như bản còn hiệu lực.
- Trong Redis Cluster, chuyển key đúng cơ chế có thể giữ thông tin expiry; **không được coi migration là một lần refresh dữ liệu nguồn**.
- Nếu ứng dụng tự copy từ old owner sang new owner bằng `GET + SET PX fullTtl`, nó dễ vô tình **gia hạn thời hạn**.
- Replica lag và retry có thể khiến client đọc thấy trạng thái khác nhau khi đọc từ replica.
- Eviction vì `maxmemory` khi node đích thiếu headroom có thể loại key nóng, tăng miss và DB QPS.
- TTL jitter rải thời điểm hết hạn, nhưng không sửa bất nhất mapping hoặc dữ liệu cũ trong dual-read.

### Đo cả logic và vật lý

Trong Redis, `PTTL`/`TTL` biểu diễn thời lượng còn lại của key, còn `MEMORY USAGE`, `INFO memory` cho thông tin footprint. Việc `UNLINK` hay migration xử lý một key không có nghĩa RSS giảm ngay theo số byte payload do allocator và buffer.

Nếu cần chặn độ cũ **tính từ DB commit**, TTL của key không đủ: phải có invalidation hoặc revision/generation với nguồn có thẩm quyền.

## 16. Caffeine L1 và Redis L2 khi shard thay đổi

Giả sử 20 API replica có Caffeine L1 riêng, bên dưới là Redis Cluster L2. Thêm một Redis primary và chuyển các slot sẽ tác động chủ yếu đến việc **client Redis tìm owner** và khả năng phục vụ ở L2.

Những điều **không tự xảy ra**:

- Redis reshard **không tự xóa** mọi Caffeine entry trong JVM.
- Caffeine L1 **không phải** một Redis hash slot và không tự được phân phối lại giữa JVM.
- Thêm API instance mới làm L1 của nó lạnh, nhưng **không nhất thiết** làm Redis L2 lạnh.
- Thay owner Redis không mặc nhiên thay revision nghiệp vụ; cache key vẫn có ý nghĩa như cũ nếu format và source không đổi.

### Ba tình huống khi request tới API

| Tình huống | Đường đọc | Vấn đề cần kiểm tra |
| --- | --- | --- |
| L1 hit hợp lệ | Không gọi Redis | Cache còn fresh theo hợp đồng, không phải chỉ TTL |
| L1 miss, L2 đang reshard | Cluster client theo redirect và nhận HIT/MISS | Redirect/timeout, giới hạn retry, không đổi error thành miss |
| L1 miss, L2 unavailable | Có thể đọc nguồn có giới hạn | Bảo vệ DB khỏi avalanche khi nhiều API instance cùng fallback |

Nếu có event invalidation do DB update, vẫn cần đưa tín hiệu tới tất cả L1 hoặc có đường resync/version check. **Physical resharding** không thay thế cơ chế nhất quán giữa Caffeine và Redis.

### Khi scale API instance

Thêm API instance đồng nghĩa tăng tổng số L1 cache và có thể tăng số load tới Redis/DB trong warm-up. Nếu mỗi JVM giữ 20.000 entry, thêm 10 replica có thể bổ sung tối đa 200.000 entry **được lưu cục bộ**, tùy trùng key và eviction. Cần tính heap và giới hạn load ngay cả khi Redis slot map không đổi.

## 17. Bản sao (replica), read routing và độ mới

Redis Cluster primary–replica có thể hỗ trợ khả năng phục hồi khi node lỗi. Nhưng đọc từ replica mang các ràng buộc:

- Replication có thể trễ so với primary.
- Read sau write có thể thấy bản cũ nếu ứng dụng đọc replica chưa theo kịp.
- Khi failover, các node có thể đang chuyển vai và client cần refresh topology.
- Một số ghi cache vừa được ACK trên primary có thể chưa tới replica trước sự cố; không nên xem cache là kho nghiệp vụ bền vững.
- Nếu cache entry chứa revision, read path có thể từ chối bản thấp hơn min revision; nhưng current/latest revision vẫn cần nguồn đáng tin.

**Không suy ra:** “thêm replica = thêm capacity lưu trữ key”. Replica giữ bản sao, không phân chia tập key logic sang nhiều primary. Nó còn tiêu thụ RAM, băng thông replication và tài nguyên lúc đồng bộ.

Với key nhạy cảm, ưu tiên đọc primary/cache có kiểm chứng hoặc nguồn DB tại điểm quyết định. Đọc replica có thể dùng cho nội dung được phép stale nếu hợp đồng cho phép.

## 18. Multi-key operations và hash tags khi reshard

Redis Cluster thường yêu cầu các key của một số thao tác nhiều key/script nằm cùng hash slot. Ví dụ:

```text
cart:{t42:c17}:summary
cart:{t42:c17}:items
cart:{t42:c17}:price
```

Ba key trên chia sẻ hash tag `{t42:c17}` và cùng slot, thuận lợi cho thao tác cần cùng slot.

Tuy nhiên, việc đưa tất cả key của một tenant vào `{t42}` có thể dồn cả tenant lớn vào một slot/hot shard. Khi keyspace nhiều tenant lệch, một tenant nóng có thể vượt khả năng CPU hoặc network của một primary dù các slot còn lại cân bằng.

### Những giới hạn cần kiểm thử

1. Multi-key Redis API có thể lỗi `CROSSSLOT` nếu các key không cùng slot.
2. Pipeline trong cluster phải được driver phân phối/redirect theo node; không giả định mọi command tới một kết nối.
3. Script chạy trong phạm vi Redis không làm DB và Redis thành transaction nguyên tử.
4. Chuyển một slot nóng có thể làm p99 tăng; thay slot owner chưa phân tán được **một hot key đơn lẻ**.
5. Một hash-tag format đổi ở release mới có thể thay slot toàn bộ key; cần version/rollout plan.

Không dùng hash tag rộng chỉ nhằm “dễ thao tác nhiều key” mà bỏ qua hậu quả phân bố tải.

## 19. Hot key, hot slot và lệch tải sau rebalancing

Cân 4.096 slot cho mỗi primary chưa chắc cân QPS.

Ví dụ một key `homepage:global` nhận 80.000 GET/s, còn phần lớn key khác chỉ nhận vài request/giây. Toàn bộ request của key đó vẫn đi tới **cùng một slot owner** khi dùng mô hình một primary cho key. Việc chuyển slot chứa key chỉ **chuyển hotspot sang node khác**, không làm một key tự được phục vụ bởi bốn primary.

Biện pháp tùy dữ liệu:

- Dùng **Caffeine L1** để giảm QPS Redis cho hot key, đồng thời kiểm soát invalidation trên mọi API instance.
- Dùng **read replicas** nếu chấp nhận lag và client/provider có hỗ trợ read routing phù hợp.
- Cache CDN/HTTP cho dữ liệu công khai với policy nhất quán đúng.
- Chia logical key hoặc tính lại mô hình dữ liệu khi nghiệp vụ cho phép, nhưng tránh làm sai tính nguyên tử và consistency.
- Tách một nhóm tenant/workload sang pool riêng nếu hot tenant làm ảnh hưởng các tenant khác.
- Giới hạn load khi hot key bị evict hoặc invalidation.

### Đo đúng thứ đang cân bằng

| Chỉ số | Phản ánh |
| --- | --- |
| Số slot/node | Phân bổ logical partitions |
| Key count/node | Số entry |
| Used memory/node | Dung lượng dataset và overhead |
| Ops/s hoặc GET/SET/s | Lưu lượng thao tác |
| CPU và event-loop latency | Áp lực xử lý |
| Network throughput | Băng thông dữ liệu/replication |
| p95/p99 command latency | Trải nghiệm thao tác cache |
| Big key/hot key sampling | Dấu hiệu skew trong một partition |
| Eviction/expired per node | Capacity và lifecycle |
| Replication lag | Khả năng bắt kịp bản sao |

Một chiến lược rebalancing tốt không chỉ tối thiểu hóa số key di chuyển; nó còn phải tránh **hot spot và thiếu headroom**.

## 20. Ngân sách băng thông và thời gian di chuyển

Giả sử cần di chuyển 4,29 GiB logic như ví dụ trên. Nếu chỉ dành **20 MiB/s thực tế** cho quá trình di chuyển để không ảnh hưởng traffic đang phục vụ, một chặn dưới lý tưởng của thời gian copy data là:

\[
T_{\text{min}}\approx
\frac{4{,}29\times1024\text{ MiB}}{20\text{ MiB/s}}
\approx 220\text{ s}
\]

Đây **không phải ETA production**: thời gian thực có thể dài hơn do command overhead, key lớn, retry, các lần ghi đang diễn ra, replication, reconfiguration, contention CPU/network và deliberate throttling.

Khi chọn tốc độ:

- Nút nguồn phải còn đủ CPU/network để phục vụ request.
- Nút đích phải đủ memory và bandwidth.
- Replica của shard đích cần bắt kịp trong khi migration diễn ra.
- Kịch bản RDB/AOF/replication buffer phải có headroom.
- DB phải chịu được mức miss/fallback phát sinh mà không bão tải.
- Thời gian migration dài hơn cũng kéo dài giai đoạn redirect và topology chưa ổn định.

### Đơn vị và tính đúng đắn của dự toán

Phân biệt GB/GiB, payload size với Redis resident footprint, và throughput network line-rate với throughput di chuyển key thực tế. Một value 1 KiB không có nghĩa overhead giao thức, allocator và replication cũng chỉ 1 KiB.

## 21. Hai thời điểm cần theo dõi: topology ổn định và cache ổn định

Sau khi thay đổi mapping, có thể tồn tại ít nhất hai loại “hoàn tất”:

1. **Topology converged:** các node/client có slot map hợp lệ, trạng thái migration kết thúc, không còn redirect bất thường.
2. **Cache service stabilized:** hit rate, p99 latency, DB QPS, memory, eviction, replica lag và độ mới trở lại mức chấp nhận được.

Trong Redis Cluster reshard thành công, key đã được di chuyển nên cache có thể khá nóng ngay khi topology ổn định. Với sharding tự viết không migrate, topology có thể ổn định nhưng **cache mới vẫn lạnh** và DB load cao lâu hơn.

Không đánh dấu “done” chỉ vì command reshard hoàn tất hoặc node mới đã xuất hiện trong dashboard. Cần metric end-to-end theo traffic thật.

## 22. Ứng dụng Spring Boot: dùng client cluster-aware

Với Spring Data Redis, nên để client hỗ trợ topology/redirect thay vì tự nối vào một node cố định và suy owner bằng modulo.

Ví dụ cấu hình khái niệm bằng Java:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisNode;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Bean
LettuceConnectionFactory redisConnectionFactory() {
    RedisClusterConfiguration cluster =
        new RedisClusterConfiguration();

    cluster.setClusterNodes(List.of(
        new RedisNode("redis-seed-a", 6379),
        new RedisNode("redis-seed-b", 6379),
        new RedisNode("redis-seed-c", 6379)
    ));

    return new LettuceConnectionFactory(cluster);
}
```

**Lưu ý triển khai:**

- Các hostname chỉ là placeholder minh họa; production cần cấu hình discovery, authentication/TLS, client options và timeout hợp lệ.
- Seed nodes là điểm ban đầu để client khám phá cluster; **không đồng nghĩa chỉ ba node này sở hữu mọi slot** sau scale out.
- Cần kiểm tra cấu hình periodic/adaptive topology refresh và redirect/retry của phiên bản Lettuce/Spring Data Redis đang chạy.
- Các lớp `RedisTemplate`, `RedisCacheManager` và serialization cần được cấu hình riêng; đoạn bean không tự tạo multi-level cache.
- Khi chạy trong container/NAT, node address mà Redis công bố phải có thể truy cập từ client. Discovery nhận địa chỉ không truy cập được có thể gây lỗi dù seed kết nối thành công.

**Không nên** viết business code lấy `CLUSTER NODES`, chọn node dựa trên một cache list rồi giữ mãi trong static map mà không có quy trình cập nhật. Driver cluster-aware được thiết kế để xử lý topology động theo hợp đồng của nó.

## 23. Caffeine L1 không tự đồng bộ với reshard và source update

Một service có:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, VersionedProduct> l1 = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofSeconds(20))
    .recordStats()
    .build();
```

`ProductKey` và `VersionedProduct` là các kiểu giả định. L1 này độc lập trên từng JVM.

Khi Redis reshard:

- L1 hit hợp lệ thường không cần liên hệ Redis, vì owner của Redis không làm đổi chính data identity.
- L1 miss gọi Redis qua cluster-aware driver; driver cập nhật topology khi cần.
- L1 hit stale do DB update **không được sửa chỉ bằng reshard**; cần event invalidation/version.
- Instance mới scale out có L1 lạnh; warm-up phải hạn chế nguồn nếu nhiều instance khởi động cùng lúc.

Nếu có yêu cầu minimum revision cho read-your-writes, lệnh tra L1 phải kiểm tra revision, không chỉ TTL. Không đủ thì đi L2 hoặc nguồn đáng tin.

## 24. Migration controller và điều kiện dừng

Một controller điều phối reshard an toàn cần các trạng thái tường minh:

```mermaid
flowchart TD
    A["PREFLIGHT"] --> B{"Capacity/SLO/headroom đạt?"}
    B -- "Không" --> X["BLOCK / sửa điều kiện"]
    B -- "Có" --> C["CANARY SLOT BATCH"]
    C --> D["OBSERVE"]
    D --> E{"Latency/errors/lag trong ngưỡng?"}
    E -- "Không" --> F["PAUSE / RECOVER"]
    E -- "Có" --> G{"Còn slot cần chuyển?"}
    G -- "Có" --> H["NEXT BATCH"]
    H --> D
    G -- "Không" --> I["VERIFY TOPOLOGY + DATA"]
    I --> J{"Kiểm chứng end-to-end đạt?"}
    J -- "Không" --> F
    J -- "Có" --> K["CLOSE CHANGE"]
```

Các mức giới hạn phải đặt theo dữ liệu thật, ví dụ:

- Redis p99 command latency không vượt SLO nội bộ đã xác định.
- Lỗi redirect/timeout ở mức thấp hơn ngưỡng cảnh báo.
- Replication lag không vượt ngân sách phục hồi.
- Nút đích còn headroom sau khi nhận batch.
- DB refill QPS không vượt ngưỡng an toàn.
- Tốc độ xử lý slot/key không gây eviction hàng loạt.
- Không có sự cố failover đang hoạt động nếu quy trình yêu cầu topology ổn định.

**Nguyên tắc dừng:** khi một ngưỡng bị vượt, ngừng mở rộng batch tiếp theo và xử lý trạng thái hiện có. “Pause” không nhất thiết là rollback tức thì; rollback migration giữa chừng cũng tạo rủi ro và cần runbook riêng.

## 25. Quan sát cluster trong và sau thay đổi

Một số lệnh/phép đo Redis thường hữu ích:

```redis
CLUSTER INFO
CLUSTER SHARDS
CLUSTER NODES
INFO memory
INFO stats
INFO replication
INFO clients
```

Lấy delta counter theo cửa sổ ngắn, kết hợp metrics client và application. Không chạy lệnh quét quá nặng như `KEYS *` trên production chỉ để đo số key cần chuyển.

| Nhóm | Metric/điểm quan sát | Tín hiệu rủi ro |
| --- | --- | --- |
| **Topology** | Slot owner, migrating/importing, node health | Slot chưa có owner hợp lệ, migration kẹt |
| **Routing** | MOVED/ASK redirect rate, retry count | Client dùng slot map lỗi thời quá lâu |
| **Read path** | L1/L2 hit/miss, source fallback | Đột biến miss vì topology hoặc outage |
| **Latency** | Redis p95/p99, API p95/p99 | Command latency tăng khi chuyển key |
| **Capacity** | Used memory/RSS, headroom, eviction | Node đích đầy, key nóng bị loại |
| **Traffic** | Ops/s, CPU, network từng node | Hot node/hot slot sau rebalance |
| **Replication** | Replica lag, link stability | Failover không an toàn hoặc recovery chậm |
| **Consistency** | Revision mismatch, stale served, invalidation lag | Cache bản cũ hoặc entry bị ghi lùi |
| **Source** | DB QPS, connection pool, timeout | Cold-miss avalanche ảnh hưởng nguồn |
| **Change control** | Slots moved, bytes moved, elapsed, failed batches | Job kẹt/retry vô hạn |

**Tách metrics theo node, shard và cache group**, nhưng tránh raw key/user ID làm metric label có cardinality cao. Một số chỉ số như stale age cần instrument ở ứng dụng; Redis không biết DB commit revision mới nhất.

### Kiểm chứng với người dùng

Dù `CLUSTER INFO` cho biết trạng thái cluster tốt, một client Java cấu hình node address sai vẫn có thể timeout. Phải có synthetic reads/writes và request trace qua **đường API thực**, đặc biệt ở các instance mới/địa điểm network khác nhau.

## 26. Kiểm thử kịch bản trước production

| Kịch bản | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Thêm primary với reshard | 3 → 4 primary, chuyển batch slot | Key có thể tra đúng sau migration; p99 trong ngân sách |
| Thêm replica | Replica mới đồng bộ shard hiện có | Không tự chia lại 16.384 slot; resource được theo dõi |
| Scale-in planned | Chuyển slot trước khi bỏ primary | Không mất owner, không vượt memory đích |
| Failover giữa migration | Một primary chết khi slot đang chuyển | Runbook recovery, client retry có giới hạn |
| MOVED redirect | Client có slot map cũ | Refresh mapping và định tuyến đúng |
| ASK redirect | Slot đang import/migrate | Retry tạm theo giao thức, không ghi slot map vĩnh viễn sai |
| Node address không truy cập được | Redis quảng bá host/port sai từ container | Phát hiện sớm, báo lỗi rõ |
| Dữ liệu phân bố lệch | Một slot chứa nhiều big key | Cân slots chưa đủ, phát hiện memory/latency skew |
| Hot key duy nhất | Một key chiếm phần lớn QPS | Rebalance không tự chia nóng; L1/read strategy phù hợp |
| TTL còn ít khi migrate | Key sắp hết hạn | Không cấp lại TTL dài hoặc hồi sinh bản stale |
| Client tự sharding đổi modulo | 3 → 4 node, không migrate | Miss burst được giới hạn và recovery có kiểm soát |
| Client tự sharding dual-read | Old owner giữ rev 12, new owner rev 13 | Không trả/put rev 12 khi min revision 13 |
| Read replica lag | Primary cache mới hơn replica | Read-your-writes không bị lùi |
| Caffeine instance scale out | Thêm 10 API replica L1 lạnh | Redis/DB chịu warm-up trong ngân sách |
| DB update trong migration | Writer commit rev 14, job copy rev 13 hoàn tất muộn | Version fencing bảo vệ cache |
| Redis unavailable | Một shard không phục vụ được | Bounded fallback, circuit breaker, không sập DB |
| Multi-key cross-slot | Hai key khác slot trong transaction/script | Xử lý lỗi hoặc thiết kế lại key, không dự đoán sai |
| Rollback deployment | Client router cũ xuất hiện trở lại | Không quay về owner cũ bị retired không kiểm soát |
| Quá tải node đích | Di chuyển hơn capacity | Job pause, bảo vệ keyspace và người dùng |

Khi thử concurrency, dùng latch/barrier hoặc fault injection để tạo thứ tự event có chủ đích. Đừng dựa vào xác suất race tự xuất hiện trong vài request ngẫu nhiên.

**An toàn:** thử trên staging với workload đại diện và giới hạn slot/QPS trước. Không phá hủy primary trên production chỉ để chứng minh failover.

## 27. Bài tập tính toán: đánh giá kế hoạch mở rộng

Một hệ thống cache có:

- Ba primary Redis Cluster, mỗi primary một replica.
- 16.384 slot, gần đều theo slot.
- 12 triệu key, trung bình 1,5 KiB footprint dataset theo giả định.
- Mỗi primary hiện có giới hạn memory đủ cho 8 GiB dataset, nhưng phải dành headroom riêng cho buffers và peak.
- Muốn thêm primary thứ tư và cân đều slot.
- Ngân sách mạng thực tế dành cho key migration khoảng 20 MiB/s.
- API có Caffeine L1 tại 12 instance.
- DB chỉ chịu an toàn thêm 2.000 lần refill/giây khi cache trở nên lạnh.
- Có một key cực nóng chiếm 12% read QPS.

### Câu hỏi

1. Có bao nhiêu slot mỗi primary sau khi cân đều? Khoảng bao nhiêu slot cần chuyển tới D?
2. Tổng footprint dataset tính theo GiB là bao nhiêu? Bao nhiêu GiB dữ liệu logic có thể được chuyển trong điều kiện phân bố đều?
3. Ước lượng chặn dưới lý tưởng cho thời gian chuyển ở 20 MiB/s; vì sao không được dùng làm ETA?
4. Tại sao thêm primary chưa chắc làm key nóng 12% QPS được chia đều?
5. Nếu ứng dụng tự sharding bằng modulo 3 → 4 và **không migrate**, mức remap có thể gần bao nhiêu trong mô hình hash đều? Hệ quả tới DB là gì?
6. Khi Redis Cluster reshard native, liệu 25% key chuyển owner có bắt buộc trở thành cache miss không?
7. Caffeine L1 ở các API instance có cần xóa toàn bộ chỉ vì Redis đổi slot owner không?
8. Những metric và điều kiện dừng nào cần có trước khi chạy batch thứ hai?
9. Một event invalidation của DB bị trễ trong lúc reshard có thể ảnh hưởng correctness thế nào?
10. Nếu sau đó muốn rút lại một primary, cần thay đổi ngân sách memory như thế nào?

### Gợi ý đáp án

**1. Slot:**

\[
16.384/4=4.096\ \text{slot/primary}
\]

Khoảng 4.096 slot được đưa sang primary D khi chuyển từ ba primary cân đều sang bốn primary cân đều.

**2. Dung lượng:**

\[
12.000.000\times1{,}5\ \text{KiB}
\approx17{,}17\ \text{GiB}
\]

Khoảng 25% tương đương xấp xỉ **4,29 GiB** dataset logic trong mô hình đều. Redis actual memory/byte chuyển có thể khác.

**3. Thời gian tối thiểu lý tưởng:** khoảng `4,29 × 1024 / 20 ≈ 220 giây`. Đây chưa tính giao thức, replication, background work, retry và throttling thực.

**4. Hot key:** một key vẫn gắn vào một slot primary; chuyển slot chỉ chuyển hotspot. Có thể dùng L1 và các chiến lược read/partition phù hợp để giảm tải.

**5. Modulo:** khoảng 75% key đổi owner theo mô hình ideal 3→4, dẫn đến nhiều cold miss nếu data không được chuyển; cần budget DB load và migration.

**6. Redis Cluster:** không. Reshard được thiết kế để di chuyển key, giữ khả năng lookup qua cơ chế slot migration/redirect, dù transient errors hoặc tải tăng có thể xảy ra.

**7. L1:** không cần flush chỉ vì physical owner Redis đổi. Nhưng invalidation do source update vẫn cần lan tới L1, và Redis client phải refresh topology khi L1 miss.

**8. Metric:** MOVED/ASK, API/Redis p99, L1/L2 hit/miss, DB QPS, memory/headroom, eviction, replication lag, failed batches, key/slot migration progress. Pause khi vượt SLO hoặc node đích gần đầy.

**9. Consistency:** reshard không ngăn reader cũ hay loader hoàn tất muộn; cần outbox/event, revision/generation guard và đường đọc đáp ứng min revision.

**10. Scale-in:** dữ liệu sẽ dồn lên ít primary hơn, ví dụ 4→3 làm dataset bình quân mỗi primary tăng khoảng 33,3%; phải có memory/CPU/throughput headroom và di chuyển slot trước khi rút node.

## 28. Runbook thêm/bớt nút và cân bằng lại

### A. Trước thay đổi

1. Định nghĩa loại thao tác: thêm primary, thêm replica, scale-in hay failover/recovery.
2. Kiểm tra topology, owner slot, replication health, memory, hot keys, network và Redis/client versions.
3. Xác định phương pháp: Redis Cluster reshard native hay ứng dụng tự sharding.
4. Dự toán key/slot/byte di chuyển, bandwidth và headroom trên **cả nguồn và đích**.
5. Kiểm tra SLO API, ngưỡng DB QPS và khả năng fallback khi một shard lỗi.
6. Chuẩn bị canary, backup/restore policy, runbook pause và quyền thao tác.
7. Kiểm tra client có xử lý MOVED/ASK và địa chỉ node được quảng bá có truy cập được.

### B. Trong thay đổi

1. Thực hiện một batch slot/key nhỏ đầu tiên.
2. Quan sát latency, redirect, timeout, replication lag và memory.
3. Điều chỉnh rate limit của migration; không mở rộng batch nếu chỉ số chưa ổn định.
4. Theo dõi source QPS và L1/L2 miss, bảo vệ DB bằng load budget.
5. Kiểm tra write/update và invalidation vẫn giữ revision hợp lệ.
6. Không chạy đồng thời các job cleanup/warm-up khổng lồ nếu tạo thêm tải.
7. Nếu xuất hiện failover hoặc thay đổi topology ngoài kế hoạch, tạm dừng và đối chiếu trạng thái migration.

### C. Sau thay đổi

1. Xác minh slot owner, cluster health và không còn migration dở dang.
2. Kiểm tra phân bố memory/bytes/QPS, không chỉ số slot.
3. Quan sát p95/p99, Redis errors, DB QPS, hit rate và stale-served qua cửa sổ đủ dài.
4. Kiểm tra routing của tất cả API instance, kể cả node mới/phiên bản cũ.
5. Với scale-in, xác minh node rút không còn dữ liệu/trách nhiệm cần thiết trước khi gỡ hẳn.
6. Ghi nhận byte đã di chuyển, chi phí, incident, ngưỡng đã dùng và khả năng tối ưu lần sau.

**Không sửa migration đang dang dở bằng thao tác thủ công thiếu runbook**; trạng thái slot/source/destination phải được kiểm chứng trước khi tiếp tục.

## 29. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Cách tiếp cận tốt hơn |
| --- | --- | --- |
| Đổi `hash(key) % N` và rollout ngay không migrate | Remap phần lớn key, DB miss storm | Consistent/rendezvous hashing hoặc kế hoạch migrate |
| Thêm Redis node rồi cho rằng data tự cân đều | Node mới có thể chưa sở hữu slot | Chủ động reshard/verify theo provider |
| Bớt primary trước khi di chuyển slot | Key không còn owner hợp lệ hoặc cluster mất ổn định | Drain slot trước, xác minh rồi rút |
| Cân số slot nhưng bỏ qua big key/hot key | Một shard vẫn quá tải | Cân theo bytes/QPS/CPU và workload |
| Treat MOVED/ASK như miss | Chuyển traffic không cần thiết tới DB | Client cluster-aware và redirect logic phù hợp |
| Retry vô hạn khi topology đổi | Khuếch đại tải và kéo dài timeout | Deadline + retry budget + metrics |
| Dual-read old shard rồi reset full TTL | Kéo dài tuổi dữ liệu cũ | Truyền expiry/revision và giới hạn fallback |
| Tin Redis reshard tự invalidate Caffeine L1 | L1 có thể giữ bản DB đã cũ | Cơ chế consistency L1 độc lập |
| Thêm replica để “chia đôi dataset” | Replica vẫn lưu bản sao cùng shard | Thêm primary/reshard nếu cần dung lượng logic |
| Dồn tất cả tenant vào một hash tag | Hot slot, không chia tải được | Thiết kế slot locality có cân nhắc cardinality |
| Chỉ theo dõi CLUSTER INFO | Có thể bỏ qua API lỗi, DB overload, miss storm | End-to-end metrics theo từng tầng |
| Cho mọi request bypass Redis khi shard lỗi | DB không chịu được lưu lượng nóng | Bulkhead, fallback có giới hạn, load shedding |
| Không kiểm thử rollback khi client cũ còn chạy | Router cũ có thể đọc owner đã retired | Generation-aware rollout và compatibility window |
| Coi cache write ACK là DB durability | Có thể mất cache write khi failover | Nguồn nghiệp vụ có thẩm quyền, repair/rebuild |

## 30. Checklist trước khi chấp nhận một lần tái cân bằng

- [ ] Đã xác định node là primary, replica, API L1 hay router.
- [ ] Đã phân biệt native Redis Cluster reshard với application-level remapping.
- [ ] Có kế hoạch cho key ownership, slot count và client discovery.
- [ ] Client cluster-aware xử lý MOVED/ASK, timeout và retry có giới hạn.
- [ ] Đã đo key count, bytes, QPS, CPU, network và hot keys theo từng shard.
- [ ] Có memory/replication/persistence headroom ở nút nguồn và đích.
- [ ] Đã tính tải nguồn DB nếu một phần cache trở thành lạnh hoặc unavailable.
- [ ] Có canary/batch migration, rate limit và điều kiện tạm dừng.
- [ ] Không tự dual-write ngoài giao thức Redis Cluster khi không có lý do được kiểm chứng.
- [ ] Nếu dùng dual read/migration riêng, có generation, revision và TTL còn lại.
- [ ] Redis replica lag và failover được kiểm thử theo mô hình consistency thực.
- [ ] Caffeine L1 giữ cache riêng; invalidation/source revision có cơ chế độc lập.
- [ ] Không cấp lại TTL đầy đủ cho value cũ khi chuyển địa điểm/tầng.
- [ ] Có bảo vệ loader hoàn tất muộn và event cập nhật sai thứ tự.
- [ ] Có SLO p95/p99, Redis errors, DB QPS và stale-age trong suốt thay đổi.
- [ ] Có test cross-slot, hash-tag hot spot và topology refresh sau failover.
- [ ] Đã thử scale-in và kiểm tra node rút không còn trách nhiệm slot.
- [ ] Đã định nghĩa khi nào topology ổn định và khi nào cache end-to-end ổn định.
- [ ] Có runbook, quyền truy cập, điểm dừng và kế hoạch phục hồi.

## Kết luận

**Thêm nút, bớt nút và tái cân bằng không chỉ là đổi số server.** Chúng làm thay đổi nơi key được lưu, cách client định tuyến, tải CPU/network, memory headroom, độ trễ và rủi ro dồn truy cập xuống nguồn. Tác động cụ thể phụ thuộc cách hệ thống phân mảnh: Redis Cluster có slot và cơ chế di chuyển key/redirect, còn sharding tự viết có thể tạo cold cache diện rộng khi ánh xạ thay đổi.

Một thiết kế DATA_CACHING bền vững cần **chọn phân phối key ổn định, lập kế hoạch di chuyển có giới hạn, theo dõi hot key và capacity, xử lý topology động, bảo vệ đường đọc/ghi bằng version/TTL/invalidation, và đo toàn tuyến từ Caffeine L1 qua Redis L2 tới DB**. Rebalancing chỉ thực sự thành công khi topology đúng, request vẫn có kết quả hợp lệ, p95/p99 không vượt ngân sách và nguồn dữ liệu không bị quá tải.
