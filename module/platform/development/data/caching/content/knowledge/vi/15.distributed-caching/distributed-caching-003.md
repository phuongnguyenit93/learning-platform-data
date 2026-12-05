# Phân phối khóa bằng hàm băm và băm nhất quán

> **Học phần:** DATA_CACHING · **Chương:** Cache phân tán

Khi một Redis đơn lẻ hoặc một tiến trình cache không đủ bộ nhớ và thông lượng, hệ thống có thể **chia khóa cache cho nhiều node**. Nhưng câu hỏi ngay lập tức xuất hiện: một request đọc `course:735` cần tới node nào? Nếu số node thay đổi do mở rộng, bảo trì hoặc sự cố, làm sao tránh việc phần lớn khóa phải chuyển vị trí và mọi request đồng loạt cache miss?

Hai ý tưởng thường gặp là **phân phối bằng hàm băm** (*hash-based partitioning*) và **băm nhất quán** (*consistent hashing*). Cả hai dùng hàm băm để biến một khóa thành giá trị có thể phân vùng; khác biệt quan trọng nằm ở **cách ánh xạ từ giá trị băm sang node** và **bao nhiêu khóa phải đổi chủ khi tập node thay đổi**.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Chia cache thành nhiều shard giúp mở rộng, nhưng còn kéo theo vấn đề cache key, TTL, eviction, invalidation, replica, node failure, cache stampede và quan sát vận hành. Bài này xây dựng mô hình từ đầu, minh họa bằng vòng băm và mã Java, rồi liên hệ Redis Cluster, Caffeine L1 và Spring Cache.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích việc băm một **cache key chuẩn hóa** để định tuyến tới shard.
2. Tính và so sánh mức dịch chuyển key của `hash(key) mod N` và consistent hashing khi thêm/bớt node.
3. Mô tả vòng băm, vị trí token, node kế tiếp theo chiều kim đồng hồ và **virtual node**.
4. Phân biệt **phân phối key**, **replication**, **failover**, **quorum** và **invalidation**.
5. Nhận diện hot key, skew, node không đồng đều sức chứa, thay đổi topology và rủi ro khi resharding.
6. Hiểu Redis Cluster dùng **16.384 hash slot**, không phải một vòng consistent hashing cổ điển do client tự tính.
7. Thiết kế metric và bài thử để kiểm chứng key movement, load balance, correctness và hiệu năng.

## 2. Tại sao phải phân phối cache?

Một ứng dụng có 20 triệu khóa cache, mỗi value trung bình 1 KiB, đã cần khoảng **19,1 GiB dữ liệu value thô**, chưa gồm key, index, metadata TTL, allocator, replication và fragmentation. Nếu mọi khóa cùng nằm ở một node, node đó có thể không đủ RAM hoặc network bandwidth. Đưa nhiều shard vào kiến trúc cho phép chia tải:

~~~mermaid
flowchart LR
    C["API requests"] --> Router["Shard router"]
    Router -->|"Một số key"| A["Cache node A"]
    Router -->|"Một số key"| B["Cache node B"]
    Router -->|"Một số key"| D["Cache node C"]
    A --> Source["Nguồn dữ liệu"]
    B --> Source
    D --> Source
~~~

Ví dụ `course-public:v3:t17:id735:vi` được định tuyến tới node B; mọi request cùng cache key phải tính ra **cùng node B** khi topology không đổi. Khi B hit, không cần truy vấn nguồn. Khi B miss, loader đọc nguồn rồi put vào **đúng shard**.

### 2.1. Điều cần bảo đảm

- **Tính quyết định:** cùng key và cùng cấu hình shard cho ra cùng lựa chọn node.
- **Phân bố đủ đều:** key và lưu lượng không dồn quá nhiều vào một node.
- **Ổn định khi topology đổi:** thêm/bớt node không làm toàn bộ key phải đổi vị trí.
- **Tính đúng đắn:** cache hit không được trộn tenant, quyền, schema hoặc dữ liệu thuộc phiên bản cũ.
- **Khả năng phục hồi:** node lỗi có đường đọc/fallback và cách khôi phục được định nghĩa.
- **Chi phí vận hành:** biết bao nhiêu key cần di chuyển, điều gì xảy ra trong lúc chuyển và tải nguồn tăng bao nhiêu.

Không có hàm băm nào tự bảo đảm tất cả những điều trên. Đặc biệt, **hash chỉ chọn nơi đặt key**, không tự quyết định value có đúng, còn TTL hay được phép chia sẻ không.

### 2.2. Ba khái niệm khác nhau

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Partitioning / sharding** | Key thuộc shard nào? | `course:735` thuộc shard B |
| **Replication** | Có bao nhiêu bản sao của shard/value? | B có bản sao dự phòng ở C |
| **Cache hierarchy** | Request kiểm tra L1/L2 theo thứ tự nào? | Caffeine local trước Redis shard B |

Một cụm có nhiều node **không mặc nhiên có replica**. Một hệ có Redis primary và replica có thể có bản sao dự phòng nhưng **không chia key** thành nhiều shard. Một hệ L1/L2 còn có thể dùng cả sharding và replication ở L2.

## 3. Chuẩn hóa khóa trước khi băm

Nếu hai request dùng hai cách biểu diễn khác nhau cho cùng một đối tượng, hash sẽ cho vị trí khác nhau. Vì thế việc **canonicalize cache key** là bước đầu tiên.

Ví dụ:

~~~text
course-public:v3:tenant=17:locale=vi:id=735
~~~

Key trên có:

1. **Namespace/projection:** `course-public`, phân biệt DTO công khai với quyền đăng ký.
2. **Contract version:** `v3`, tách format và ngữ nghĩa cache value.
3. **Tenant:** `tenant=17`, tránh lẫn dữ liệu giữa tổ chức.
4. **Locale:** `locale=vi`, tách nội dung theo ngôn ngữ.
5. **Định danh:** `id=735`.

Với cache query/filter, cần sắp xếp tên trường và chuẩn hóa giá trị theo cách thống nhất. Ví dụ:

~~~text
?category=42&sort=latest&page=0
?page=0&sort=latest&category=42
~~~

Hai URL có thể đại diện cùng query nhưng không nên sinh **hai key khác nhau** nếu không có lý do. Có thể serialize tham số theo thứ tự cố định và băm phần filter dài trước khi ghép vào key.

### 3.1. Hash cho định tuyến không thay thế bảo mật

Hàm băm không phải cơ chế kiểm tra quyền và **không biến dữ liệu nhạy cảm thành an toàn**. Các request cùng `courseId` nhưng khác tenant, group giá hoặc authorization scope có thể cần key khác nhau. Không chứa raw access token trong key/metric/log. Không dùng hash value như bằng chứng người dùng có quyền đọc cache.

### 3.2. Những điều phải nhất quán giữa client

- Quy tắc encode UTF-8, phân biệt hoa/thường và normalization nếu cần.
- Định dạng số, ngày, locale, ký tự phân cách và escape.
- Tên và phiên bản thuật toán hash.
- Danh sách node/tokens và phiên bản topology.
- Cách xử lý collision, wrap-around và các tình huống key không thuộc partition hợp lệ.

Hai ứng dụng cùng đọc một cache phân tán nhưng dùng thuật toán hoặc key encoding khác nhau có thể liên tục miss hoặc ghi vào shard không như mong đợi.

## 4. Cách đơn giản: hash(key) mod N

Giả sử có `N` node được đánh số từ `0` đến `N-1`:

~~~text
hashValue = H(canonicalKey)
shardId = hashValue mod N
~~~

Nếu dùng bốn shard và giá trị băm có kết quả `H(key)=18`:

~~~text
18 mod 4 = 2  => đưa key tới shard 2
~~~

Đây là phương án dễ triển khai khi số shard **cố định** và tất cả client dùng cùng thứ tự node. Nhưng khi tăng `N`, kết quả modulo thay đổi ngay cả với rất nhiều key không liên quan tới node mới.

### 4.1. Ví dụ bốn shard thành năm shard

| Giá trị H(key) | Với 4 shard: `H mod 4` | Với 5 shard: `H mod 5` | Đổi shard? |
| ---: | ---: | ---: | --- |
| 5 | 1 | 0 | Có |
| 6 | 2 | 1 | Có |
| 7 | 3 | 2 | Có |
| 8 | 0 | 3 | Có |
| 9 | 1 | 4 | Có |
| 10 | 2 | 0 | Có |
| 11 | 3 | 1 | Có |
| 12 | 0 | 2 | Có |

Bảng cố tình chọn một nhóm hash liên tiếp để thấy tác động. Với hash phân bố đều và đổi từ `N` sang `N+1`, **xấp xỉ `N/(N+1)` key đổi shard ID** khi sử dụng phép modulo theo danh sách node được giữ nguyên. Ví dụ từ 4 lên 5 shard, khoảng **80%** key có thể đổi vị trí. Tỉ lệ này phụ thuộc phương pháp định danh node và giả định phân bố; nó không phải con số thực tế bắt buộc với mọi dữ liệu.

### 4.2. Hệ quả với cache-aside

Nếu hệ có sẵn 10 triệu entry và vừa đổi modulo từ 4 sang 5:

~~~text
Trước: key K nằm ở shard A
Sau:   key K được định tuyến sang shard B
~~~

Nếu không **di chuyển dữ liệu** hoặc duy trì cơ chế đọc dữ liệu ở vị trí cũ trong giai đoạn chuyển tiếp, B sẽ miss dù A vẫn giữ bytes của K. Hàng loạt miss có thể tạo **cache cold-start storm** tới database. Đồng thời, các key cũ còn chiếm RAM ở shard cũ cho tới TTL/eviction.

### 4.3. Khi nào modulo vẫn phù hợp?

- Số partition **logic cố định** và danh sách node vật lý có thể đổi độc lập.
- Keyspace nhỏ hoặc được phép tái nạp cache với chi phí thấp.
- Hệ thống dùng tầng ánh xạ `logicalPartition → physicalNode`, nên thay node không buộc đổi `N`.
- Không có nhu cầu co giãn số shard thường xuyên.

Ví dụ đặt cố định 1.024 logical buckets rồi chuyển bucket giữa node khi scale sẽ ổn định hơn so với đổi trực tiếp `hash(key) mod số node vật lý`. Đây là một bước gần với cách dùng **hash slot**.

## 5. Băm nhất quán: thay đổi ít key khi đổi node

**Consistent hashing** đặt cả **node** và **cache key** vào một không gian băm hình vòng tròn. Mỗi node có một hay nhiều vị trí token. Một key được gán cho **node đầu tiên có token ở phía sau key theo chiều kim đồng hồ**; nếu đã qua token cuối, vòng quay về token đầu tiên.

Giả sử không gian băm minh họa có giá trị từ 0 đến 99:

~~~text
                 0 / 100
                  |
           A@10   |                  B@35
                 ( vòng token )
           D@90                      C@70

Quy tắc: di chuyển theo chiều tăng: 0 -> 10 -> 35 -> 70 -> 90 -> 0.
Key tại H=20  -> B@35.
Key tại H=55  -> C@70.
Key tại H=95  -> A@10 (quay vòng).
~~~

Đây là ví dụ đơn giản hóa để dễ tính bằng tay. Hệ thực dùng không gian hash lớn (chẳng hạn 64/128 bit hoặc hơn tùy thuật toán), không phải chỉ 100 vị trí.

### 5.1. Bảng ánh xạ cụ thể

| Key | H(key), minh họa | Đi theo chiều tăng đến | Node sở hữu |
| --- | ---: | --- | --- |
| K1 | 5 | 10 | A |
| K2 | 20 | 35 | B |
| K3 | 55 | 70 | C |
| K4 | 80 | 90 | D |
| K5 | 95 | Qua 99 rồi tới 10 | A |

Mỗi node sở hữu **khoảng key ngay trước token của nó** trên vòng. Ví dụ B@35 sở hữu các hash trong khoảng **(10,35]**, còn C@70 sở hữu **(35,70]**.

### 5.2. Thêm node E vào vị trí 50

~~~text
Trước: A@10 -> B@35 -> C@70 -> D@90 -> (quay A)
Sau:   A@10 -> B@35 -> E@50 -> C@70 -> D@90 -> (quay A)
~~~

Trước khi thêm E, khoảng **(35,70]** do C sở hữu. Sau khi thêm E:

- Khoảng **(35,50]** chuyển từ C sang E.
- Khoảng **(50,70]** vẫn thuộc C.
- Các khoảng của A, B, D không đổi.

K1 (H=5), K2 (20), K3 (55), K4 (80), K5 (95) trong bảng trên đều giữ chủ cũ; một key K6 có H=45 mới chuyển từ C sang E. Tính chất quan trọng là **chỉ một phần không gian băm bị ảnh hưởng**, thay vì hầu hết key đều đổi shard ID.

### 5.3. Bớt node C khỏi vòng

Nếu C@70 mất khỏi vòng:

~~~text
... B@35 -> E@50 -> C@70 -> D@90 -> ...
~~~

Khoảng **(50,70]** từng thuộc C sẽ được gán cho node kế tiếp là D@90. Các khoảng khác không phải thay đổi chủ. Nhưng cần nhớ: **đổi chủ logic không có nghĩa dữ liệu đã tự chuyển**. Nếu C hỏng hoàn toàn và không có replica, dữ liệu cache của C không thể được đọc từ D chỉ vì thuật toán trỏ tới D; D phải nạp lại từ nguồn hoặc được khôi phục từ bản sao.

## 6. Bao nhiêu key thực sự bị chuyển?

Với các node có cùng năng lực, vị trí hash đủ phân bố đều và nhiều virtual node, khi tăng từ `N` node lên `N+1` node, tỉ lệ key chuyển sang node mới **kỳ vọng khoảng `1/(N+1)`**. Khi xóa một trong `N` node, phần key cần tái phân phối xấp xỉ `1/N`.

| Thay đổi | Modulo theo số node vật lý | Consistent hashing đủ cân bằng |
| --- | --- | --- |
| 4 → 5 node | Khoảng 80% key đổi shard ID | Khoảng 20% key đổi chủ |
| 9 → 10 node | Khoảng 90% key đổi shard ID | Khoảng 10% key đổi chủ |
| 10 → 9 node | Phần lớn key có thể đổi shard ID | Khoảng 10% key trước đó ở node bị bỏ |

Các tỉ lệ là **kỳ vọng lý tưởng**, không phải bảo đảm cho mọi vòng. Vòng ít token có thể phân bố lệch mạnh và khiến một node mới nhận nhiều hoặc ít hơn dự tính.

### 6.1. Vì sao consistent hashing hữu ích cho cache?

Khi thêm một node, đa phần cache key vẫn được đọc tại node cũ nên **giữ được hit rate**. Những key chuyển chủ có thể bị miss và nạp lại từ nguồn (hoặc được chuyển bytes trước khi cutover). So với modulo đổi `N`, số miss do thay topology thường thấp hơn đáng kể nếu thuật toán và quy trình migration đúng.

### 6.2. Phải tách “key movement” khỏi “data movement”

- **Key movement:** quyết định tuyến của key K đổi từ A sang B.
- **Data movement:** value/TTL/version của K thật sự được sao chép hoặc nạp lại ở B.
- **Ownership cutover:** client bắt đầu gửi GET/SET của K sang B.

Nếu chỉ cập nhật membership ring rồi cho request vào B, phần key chuyển chủ sẽ bị miss. Với cache thuần tái tạo được, **chấp nhận miss** có thể là chiến lược hợp lý. Với working set lớn và nguồn đắt, cần **warm migration/rebalance** có kiểm soát.

## 7. Virtual node: làm vòng băm cân bằng hơn

Nếu mỗi physical node chỉ có **một token**, kích thước khoảng do node sở hữu có thể chênh lệch lớn. Ví dụ A giữ 5% không gian, B giữ 45%; số key và memory mất cân bằng ngay cả với hàm băm tốt.

**Virtual node** (*vnode*) giải quyết bằng cách tạo nhiều token cho mỗi physical node:

~~~text
node A -> H("A#0"), H("A#1"), H("A#2"), ...
node B -> H("B#0"), H("B#1"), H("B#2"), ...
node C -> H("C#0"), H("C#1"), H("C#2"), ...
~~~

Khi route một key, tìm token kế tiếp theo chiều kim đồng hồ, rồi trả về **physical node** sở hữu token đó. Nhiều token trải trên vòng giúp mỗi node sở hữu nhiều khoảng nhỏ thay vì một khoảng rất lớn.

~~~mermaid
flowchart LR
    K["Hash cache key"] --> T["Tìm token >= H(key)"]
    T --> V["Virtual token B#17"]
    V --> P["Physical cache node B"]
    P --> R["GET/SET theo TTL và sourceVersion"]
~~~

### 7.1. Số vnode không có một “mặc định đúng”

Ví dụ 16, 64 hoặc 128 vnode/node chỉ là giá trị minh họa. Nhiều token thường làm phân bố đều hơn, nhưng tăng số entry trong bảng ring, chi phí quản lý token và phức tạp lúc rebalancing. Nên kiểm thử **dữ liệu thật và key popularity** thay vì chọn một con số chỉ vì phổ biến.

### 7.2. Node có năng lực khác nhau

Nếu A có RAM gấp đôi B, bạn có thể muốn A nhận nhiều key hơn. Một cách là **weighted vnode allocation**: số token của A lớn hơn B theo trọng số năng lực. Tuy nhiên, hash ring cân bằng **số key và không gian hash** không tự cân bằng CPU, memory bytes hay QPS. Một vài key có payload lớn hoặc traffic rất nóng vẫn có thể gây lệch.

### 7.3. Token phải ổn định

Đặt token theo **node identity bền vững** hoặc lưu token trong topology metadata. Không dùng cổng ephemeral, địa chỉ IP dễ thay đổi hay thứ tự node theo danh sách không ổn định làm seed mà không có kế hoạch migration. Nếu instance restart với danh tính token khác, hệ thống có thể vô tình coi đó là node mới và chuyển hàng loạt key.

## 8. Pseudocode định tuyến bằng vòng băm

~~~text
buildRing(physicalNodes, vnodesPerNode):
    ring = sortedMap()  # token -> physicalNode
    for each node in physicalNodes:
        for i from 0 to vnodesPerNode - 1:
            token = H("node:" + stableNodeId(node) + ":" + i)
            ring.insertUnique(token, node)
    return ring

owner(cacheKey, ring):
    if ring is empty:
        return NO_AVAILABLE_SHARDS
    keyHash = H("key:" + canonicalCacheKey(cacheKey))
    token = ring.ceilingKey(keyHash)
    if token does not exist:
        token = ring.firstKey()   # wrap-around
    return ring[token]
~~~

Trong một hệ thống thật, router còn cần topology version, health, retry/failover policy và phân biệt *owner mapping* với *available replica mapping*. Tránh việc mỗi client dùng một ring khác nhau không được kiểm soát.

### 8.1. Java minh họa thuật toán

Đoạn code dưới đây thể hiện **định tuyến ổn định**, không phải một distributed cache production-ready. Nó dùng SHA-256 rút còn 128 bit để tạo vị trí token và `TreeMap` để tìm token kế tiếp:

~~~java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Map;
import java.util.NavigableMap;
import java.util.TreeMap;

public final class ConsistentHashRing {
    private final NavigableMap<BigInteger, String> tokens = new TreeMap<>();

    public void addNode(String stableNodeId, int virtualNodes) {
        if (virtualNodes <= 0) {
            throw new IllegalArgumentException("virtualNodes must be positive");
        }
        for (int i = 0; i < virtualNodes; i++) {
            BigInteger position = hash128("node:" + stableNodeId + ":" + i);
            String old = tokens.putIfAbsent(position, stableNodeId);
            if (old != null) {
                throw new IllegalStateException("Token collision or duplicate node");
            }
        }
    }

    public String owner(String canonicalKey) {
        if (tokens.isEmpty()) {
            throw new IllegalStateException("No cache nodes configured");
        }
        BigInteger position = hash128("key:" + canonicalKey);
        Map.Entry<BigInteger, String> next = tokens.ceilingEntry(position);
        return (next != null ? next : tokens.firstEntry()).getValue();
    }

    private static BigInteger hash128(String input) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(input.getBytes(StandardCharsets.UTF_8));
            return new BigInteger(1, Arrays.copyOf(digest, 16));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
~~~

Ví dụ sử dụng:

~~~java
ConsistentHashRing ring = new ConsistentHashRing();
ring.addNode("redis-a", 64);
ring.addNode("redis-b", 64);
ring.addNode("redis-c", 64);

String key = "course-public:v3:tenant=17:locale=vi:id=735";
String nodeId = ring.owner(key);
// Chuyển GET/SET tới client/connection của physical nodeId.
~~~

**Giới hạn quan trọng của ví dụ:**

- `addNode` không được gọi đồng thời với `owner` trên cùng `TreeMap` nếu không có cơ chế publish snapshot bất biến hoặc đồng bộ phù hợp. Nên xây ring hoàn chỉnh rồi **atomic swap topology snapshot**.
- Hash collision 128-bit rất khó xảy ra nhưng không thể giả định là bất khả thi; ví dụ chủ động báo lỗi thay vì âm thầm ghi đè token.
- Các client phải dùng **cùng danh sách token và stableNodeId**; nếu mỗi client tạo ring khác nhau, GET và SET có thể đi khác node.
- `owner` chỉ chọn node logic; phần connect/retry, node down, timeouts, replication, TTL, CAS/invalidation, migration và metrics chưa được hiện thực.
- Trong thực tế có thể dùng hàm băm phi mật mã nhanh với chất lượng phân bố đã được kiểm chứng; SHA-256 ở đây dễ mô tả nhưng không nhất thiết tối ưu CPU.

### 8.2. Vì sao không dùng hash có seed khác nhau?

Một số runtime có hàm băm dùng seed ngẫu nhiên hoặc cách mã hóa phụ thuộc phiên bản/ngôn ngữ. Nếu ứng dụng A và B khác nhau ở `H`, cùng key sẽ được định tuyến tới **hai shard khác nhau**. Cần chốt thuật toán/seed/encoding và đưa thay đổi hashing vào quy trình migration có version; không coi việc đổi hash là refactor nội bộ không ảnh hưởng dữ liệu.

## 9. Hash ring không giải quyết replication và failover

Vòng băm gán **owner** cho key; để chịu lỗi một node cần quyết định **replica** hoặc chiến lược tái nạp từ nguồn.

### 9.1. Lựa chọn khi node chủ lỗi

| Thiết kế | Khi shard owner chết | Trade-off |
| --- | --- | --- |
| **Không replica, cache tái tạo được** | Key trên shard đó miss; router/tầng điều phối chọn nơi nạp lại theo topology mới | Dễ hơn nhưng có cold miss và tăng tải nguồn |
| **Có replica được duy trì** | Có thể đọc/định tuyến tới replica nếu consistency policy cho phép | Tốn RAM/băng thông, phải xử lý replication lag và failover |
| **Shared durable source làm fallback** | Khi cache không sẵn sàng, đọc database/service | Nguy cơ DB quá tải nếu nhiều shard mất cùng lúc |
| **Stale fallback có thời hạn** | Dùng bản sao cũ nếu nghiệp vụ chấp nhận và còn hard cutoff | Không dùng cho quyền/trạng thái nhạy cảm |

Không nên viết “node A chết thì cứ đọc node kế tiếp trên vòng” như một bảo đảm dữ liệu còn nguyên. Node kế tiếp chỉ **nhận quyền sở hữu logic**; nó có value hay không phụ thuộc trước đó đã replication/migration thành công.

### 9.2. Replication factor khác số virtual node

`128 vnode/node` không có nghĩa một key có 128 replica. Các vnode là **vị trí định tuyến** của một physical node. Replication factor `RF=2` nghĩa là mỗi key có **hai bản sao vật lý** theo chính sách đã chọn. Nếu chọn successor token để đặt bản sao, cần **bỏ qua token khác của cùng physical node**; không lưu hai replica của một key trên cùng máy rồi coi là chịu được lỗi node.

### 9.3. Quorum/consistency không đi ra từ hash

Một số datastore dùng read/write quorum, version vector, leader election hoặc các giao thức nhất quán khác. Chúng là **chính sách replication và điều phối ghi/đọc**, không phải thuộc tính mặc định của consistent hashing. Với Redis dùng làm cache-aside, cần xác định rõ topology master/replica, read preference và cơ chế invalidation; không suy chỉ từ vòng băm rằng đọc sẽ luôn trả bản mới nhất.

## 10. Khi thêm node: rebalancing và cutover

Ví dụ cụm đang có A/B/C/D, sắp thêm E. Phần key được ring mới gán cho E trước đó nằm trên các node cũ. Một quy trình tương đối an toàn cho cache tái tạo được:

1. **Đóng băng topology hiện hành:** mọi router biết ring version `g19`.
2. **Tính topology mục tiêu:** bổ sung token của E để có ring `g20`, ước lượng phạm vi key chuyển chủ.
3. **Chọn cách chuyển:** để key chuyển chủ miss rồi reload, hoặc prewarm/migrate bytes theo key/version còn hợp lệ.
4. **Bảo vệ ghi đồng thời:** có generation/epoch hoặc quy tắc dual-write/conditional put nếu sử dụng giai đoạn chuyển.
5. **Cutover có kiểm soát:** các router nhận topology mới; giám sát lượng client còn ở g19.
6. **Theo dõi và dọn:** kiểm tra hit/miss, nguồn, Redis memory và dữ liệu cũ; dọn key thế hệ cũ theo TTL/kế hoạch.
7. **Rollback có hợp đồng:** nếu E lỗi khi đang cutover, biết quay về ring cũ hay tiếp tục với g20 và nạp lại ở node thay thế.

### 10.1. Hai chiến lược chuyển

| Chiến lược | Cách hoạt động | Phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Lazy refill** | Đổi route; key mới tới E sẽ miss rồi load | Cache có thể tái tạo và source đủ mạnh | Cold-miss burst, tăng DB QPS |
| **Eager migration/prewarm** | Chuyển value/TTL/version từ owner cũ sang E trước cutover | Working set nóng, source đắt | Chi phí copy, race với update, khả năng copy entry stale |

Migrate value không được **reset freshness**. Nếu một entry chỉ còn 10 giây tới hard cutoff, đưa nó từ A sang E không được làm nó thành “fresh 5 phút” chỉ vì E vừa SET key.

### 10.2. Topology version giúp tránh hai ring cùng ghi loạn

Nếu API A dùng ring `g19` còn API B dùng `g20`, cùng `course:735` có thể được ghi tại hai nơi trong thời gian chuyển. Đối với cache tái tạo được, có thể chấp nhận một khoảng miss ngắn nhưng phải tránh **đọc lại entry rất cũ** hoặc ghi đè ở namespace mới.

Có thể dùng `topologyGeneration` gắn với routing/session hoặc key namespace, cùng TTL dọn dữ liệu cũ. Tuy nhiên generation riêng của topology không chứng minh bản ghi nguồn đã mới; nếu loader đọc replica chậm, nó vẫn có thể đặt value cũ vào shard mới. Cần kiểm soát `sourceVersion`/commit watermark độc lập.

### 10.3. Thêm node không nên khiến cả cụm cache stampede

Ngay cả khi chỉ 20% key chuyển chủ, 20% của 10 triệu key vẫn là **2 triệu key** có nguy cơ cold miss. Phải giới hạn source concurrency, ưu tiên prewarm hot keys, ramp traffic, theo dõi nguồn và bảo đảm circuit breaker/fallback. Một thuật toán ít chuyển key **giảm rủi ro**, không xóa rủi ro.

## 11. Khi node mất: membership và tình trạng mạng

Nếu cache node B đột ngột không trả lời, router phải quyết định:

- Có đánh dấu B **unavailable** ngay và dùng mapping dự phòng không?
- Có replica nào đủ mới để trả kết quả?
- Nếu không có replica, request sẽ đọc nguồn hay trả lỗi?
- Bao lâu mới khẳng định B đã hỏng thay vì chỉ tắc mạng tạm thời?
- Khi B trở lại, bytes cũ trên B có được phép phục vụ không?

### 11.1. Không chuyển ownership qua lại liên tục

Một node chập chờn giữa healthy/unhealthy có thể khiến topology liên tục thay đổi, key bị chuyển tới lui và hit rate sụp. Cần failure detector, hysteresis/debounce, timeout và quy trình rejoin/resync. Node quay lại không nên tự trở thành owner với **value cũ chưa đối chiếu** sau khi người khác đã ghi value mới.

### 11.2. Network partition và split brain

Nếu hai nhóm client mỗi nhóm tin một topology khác nhau, cùng key có thể xuất hiện ở hai shard. Consistent hashing không tự hợp nhất chúng. Với dữ liệu cache có thể tái tạo, có thể chọn fail-closed/bypass tới nguồn hoặc dùng fencing/version để tránh phục vụ bản sai. Với dữ liệu nguồn quan trọng, consistency phải được quyết định ở datastore thực, không dựa vào hash ring.

## 12. Hot key và skew: phân phối đều key chưa chắc đều tải

Hàm băm tốt giúp **số key** phân bố tương đối đều. Nhưng traffic thường không đều:

~~~text
Shard A: 25% key, 65% QPS vì chứa một hot key
Shard B: 25% key, 12% QPS
Shard C: 25% key, 11% QPS
Shard D: 25% key, 12% QPS
~~~

Một key `course:735` nhận 20.000 request/giây vẫn có **một owner trên ring**, dù có bao nhiêu virtual node. Tăng vnode không tự chia request của **một key** ra nhiều node.

### 12.1. Giải pháp cho hot key

- Dùng **Caffeine L1** trên các API instance để phần lớn request hit local, giảm QPS tới shard chủ.
- Với dữ liệu được phép, có replica/near-cache và chính sách đọc hợp lệ để phân tán read traffic.
- Tách cache key/value cho những workload thực sự khác nhau, nhưng không tùy ý nhân bản một key để đọc ngẫu nhiên nếu không có invalidation phù hợp.
- Refresh-ahead/SWR có hard cutoff giúp giảm miss đột ngột cho dữ liệu công khai.
- Gộp loader theo key để tránh stampede khi shard miss.
- Khi một node quá tải, cân nhắc thay đổi trọng số/tokens hoặc cô lập hot key với routing riêng có version và migration có kiểm soát.

**Không dùng replication như phép màu:** nếu mọi replica vẫn phải đồng bộ ghi, hoặc đọc stale không được phép, tăng replica có thể làm chi phí consistency tăng. Cần đo p95/p99, QPS, network, memory và độ mới.

### 12.2. Skew theo dung lượng value

1 triệu key có payload nhỏ khác xa 1 triệu key có blob 1 MiB. Cân bằng bằng key count chỉ là chỉ báo đầu tiên; phải nhìn **bytes sử dụng, eviction rate, CPU, network và read/write QPS** theo node. Một node có ít key nhưng nhiều blob lớn có thể hết RAM trước các node khác.

## 13. Redis Cluster: hash slot, không phải vòng băm tự quản

Redis Cluster chia không gian khóa thành **16.384 hash slot**, số thứ tự từ 0 đến 16.383. Về mặt khái niệm:

~~~text
slot = CRC16(key) mod 16384
      = CRC16(key) & 16383
~~~

Sau đó mỗi slot được gán cho một Redis primary trong cluster. Khi thêm node, Redis có thể **reshard bằng cách chuyển một tập slot** giữa các primary, không cần thay công thức `CRC16(key) mod 16384`. Đây là **sharding qua tập slot logic cố định**, không phải kiểu classic consistent-hash ring mà ứng dụng Java tự dựng ở phần 8.

~~~mermaid
flowchart LR
    K["Cache key"] --> H["CRC16 / hash tag -> slot 0..16383"]
    H --> M["Cluster slot map"]
    M --> A["Primary Redis A"]
    M --> B["Primary Redis B"]
    M --> C["Primary Redis C"]
~~~

### 13.1. Ví dụ slot và việc mở rộng

~~~text
Các slot 0..5000        -> Redis A
Các slot 5001..10000    -> Redis B
Các slot 10001..16383   -> Redis C
~~~

Khi thêm Redis D, người vận hành/cluster manager chuyển một số slot từ A/B/C sang D. **Key không đổi slot**, nhưng **slot có owner mới**. Client Redis Cluster cần hiểu slot map mới để route đúng node, thay vì tự áp `hash(key) mod số Redis node`.

### 13.2. Hash tag đặt nhiều key vào cùng slot

Redis Cluster hỗ trợ hash tag bằng phần nội dung trong cặp ngoặc nhọn hợp lệ. Ví dụ:

~~~text
cart:{user-991}:summary
cart:{user-991}:items
~~~

Hai key có cùng tag `user-991` sẽ được đưa vào cùng hash slot. Điều này hữu ích khi cần một số thao tác multi-key phải chạy trong **cùng slot**.

**Cẩn trọng:** Hash tag không có nghĩa các key có cùng TTL, transaction toàn hệ hoặc được tự invalidation cùng nhau. Đừng gắn mọi key vào một tag phổ biến như `{all}`: khi đó chúng dồn vào một slot và gây **hot slot**, đánh mất khả năng phân tán.

### 13.3. MOVED, ASK và thao tác multi-key

- Client cluster-aware sử dụng slot map, có thể nhận redirect `MOVED` khi slot owner thay đổi.
- Trong quá trình resharding/migration, có thể gặp `ASK` theo cơ chế chuyển slot.
- Một số thao tác đa key hoặc transaction/script bị giới hạn trong cùng hash slot; không mặc định có thể thao tác atomic trên các key rải ở nhiều slot.
- Không hardcode mapping `slot → server` vĩnh viễn; client/driver phải cập nhật topology và có timeout/retry có giới hạn.

Với Spring Data Redis và Redis Cluster, hãy cấu hình client hỗ trợ cluster đúng cách. Khi triển khai cache-aside, ứng dụng thường để client Redis quản lý slot routing thay vì tự duy trì vòng băm của riêng mình trên các Redis primary.

### 13.4. Sentinel và Cluster khác nhau

| Thành phần | Trọng tâm | Có chia key sang nhiều shard không? |
| --- | --- | --- |
| **Redis standalone** | Một server hoặc endpoint cache | Không |
| **Redis Sentinel + primary/replica** | Giám sát, phát hiện lỗi và failover cho deployment tương ứng | Không tự chia key thành nhiều shard |
| **Redis Cluster** | Sharding qua 16.384 slot, có topology/failover cluster | Có |
| **Client-side consistent hash trên nhiều Redis độc lập** | Ứng dụng/proxy tự chọn shard | Có, nhưng tự chịu trách nhiệm topology/migration/failover |

Không được nhầm “Redis có replica” với “Redis Cluster đã sharding”. Và không nên cài một consistent-hash router ngoài client Cluster khi chưa có lý do rõ: hai tầng định tuyến có thể làm vận hành khó hiểu mà không mang thêm lợi ích.

## 14. Caffeine L1, Redis L2 và nguồn dữ liệu

Một kiến trúc thực tế:

~~~text
API instance A -> Caffeine L1 A -+
                                 +-> Redis Cluster (hash slot) -> Source DB
API instance B -> Caffeine L1 B -+
~~~

Ở đây:

- **Caffeine L1** không chọn Redis shard; nó chỉ kiểm tra key trong heap của chính JVM.
- **Redis Cluster client** chịu trách nhiệm tính slot và tìm node owner khi L1 miss.
- **Database/source** chỉ được đọc khi L1 và L2 miss hoặc request cần xác minh freshness.
- Một update ở source có thể yêu cầu invalidate Redis slot key và các Caffeine L1 liên quan.

### 14.1. Vòng băm dùng ở đâu?

Nếu dự án dùng **nhiều Redis standalone độc lập** (không phải Redis Cluster), có thể dùng consistent hashing trong ứng dụng hoặc proxy để chọn shard. Nếu dùng **Redis Cluster**, ưu tiên slot routing của client. Nếu dùng một cache service chuyên biệt, cơ chế phân vùng có thể khác hoàn toàn; phải đọc đúng hợp đồng của hệ thống đang dùng.

### 14.2. Spring Cache không tự bảo đảm phân tầng

`@Cacheable` gọi một `Cache` do `CacheManager` cấp. Nếu manager cấp Redis Cache, nó sử dụng Redis cache; nếu cấp Caffeine Cache, nó sử dụng local cache. **`CompositeCacheManager` thường tìm manager đầu tiên có cache cùng tên**, không mặc định thực hiện `L1 miss → L2 hit → fill L1`.

Để dùng L1/L2 thực sự, cần một decorator/custom Cache hoặc service có quy tắc rõ về:

- `get` L1 rồi L2, sau đó source.
- `put` trả về cả hai tầng khi phù hợp, có version/deadline.
- `evict` và fan-out invalidation.
- TTL/freshness không bị reset khi copy L2 → L1.
- Lỗi Redis, cache miss storm và multi-instance concurrency.

## 15. TTL, invalidation và topology cùng thay đổi

Một entry thuộc Redis shard C có thể có:

~~~json
{
  "cacheContractVersion": 3,
  "tenantId": 17,
  "courseId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T09:00:00Z",
  "hardExpiresAt": "2026-01-12T09:03:00Z",
  "value": {
    "title": "Thiết kế cache"
  }
}
~~~

### 15.1. Không reset TTL khi di chuyển shard

Giả sử key được nạp lúc 09:00 và hard cutoff lúc 09:03. Nếu reshard lúc 09:02:50, value tại node mới **chỉ còn 10 giây được phép phục vụ**, không trở thành fresh thêm ba phút vì một lần copy mới.

Ở Redis Cluster, lệnh reshard/migration dùng cơ chế Redis để chuyển key, còn ứng dụng có thể lưu deadline logic riêng. Với tự triển khai client-side ring, phải bảo tồn hoặc tính lại **remaining TTL**, không dùng TTL mặc định như một lần load nguồn thành công.

### 15.2. Invalidation khi có nhiều bản sao

Nếu source commit version 43:

~~~text
Primary DB commit v43
  -> Invalidate Redis cache entry thuộc slot/shard hiện hành
  -> Fan-out invalidation đến Caffeine L1 A/B/...
  -> Chặn loader cũ ghi v42 lại vào owner mới
~~~

Nếu một mutation ảnh hưởng query/page/count, phải invalidation đúng **các dependency**, không chỉ key object. Nếu một instance bỏ lỡ pub/sub, TTL local/generation check/resync cần bảo vệ theo hợp đồng. Distributed hash **không tự phát invalidation**.

### 15.3. Stale fill khi resharding

~~~text
Loader R bắt đầu đọc source version 42 theo ring g19.
Writer commit version 43, invalidate key và bump group generation.
Router chuyển một số key sang ring g20.
Loader R hoàn thành muộn và cố SET version 42 tại node mới.
~~~

Nếu không có conditional put/fencing, version 42 có thể tồn tại ở shard mới với TTL mới. Giải pháp phải xác minh **topology generation, sourceVersion và phạm vi key** theo đúng thời điểm publish. Một CAS chỉ so với value đang có **không đủ** để phát hiện version cũ khi shard đích đang trống.

### 15.4. Redis outage và database source

Khi một Redis shard lỗi, các key thuộc shard đó có thể đồng loạt miss. Nếu API nào cũng bypass thẳng tới database, nguồn có thể bị dồn tải. Cần timeout Redis ngắn có giới hạn, circuit breaker, per-key single-flight, bulkhead/source concurrency limit và có thể prewarm sau phục hồi. Không biến cache unavailable thành `NOT_FOUND`.

## 16. So sánh với rendezvous hashing

Ngoài consistent-hash ring, còn có **rendezvous hashing** (*highest-random-weight hashing, HRW*). Với mỗi key, nó tính một điểm cho **từng node**, rồi chọn node có điểm cao nhất:

~~~text
owner(key, nodes):
    return argmax_node H(key, stableNodeId(node))
~~~

Khi thêm node E, chỉ những key mà E thắng điểm so với các node cũ mới đổi owner; thuộc tính ít dịch chuyển key tương tự consistent hashing. Rendezvous không cần tìm successor trên vòng nhưng router cơ bản phải tính điểm cho nhiều node mỗi lần định tuyến (có các biến thể tối ưu).

| Tiêu chí | Consistent hash ring | Rendezvous hashing |
| --- | --- | --- |
| Nguyên tắc | Hash key tìm token kế tiếp trên vòng | Chọn node có điểm hash cao nhất cho key |
| Cân bằng | Dùng nhiều vnode/weighted tokens | Có thể dùng weighted HRW với công thức phù hợp |
| Chi phí route | Tìm token trong bảng đã sắp xếp | Tính điểm cho danh sách node ở bản cơ bản |
| Thay node | Chuyển key thuộc khoảng token bị ảnh hưởng | Chuyển key mà node mới/đã mất thay đổi kết quả thắng |
| Hợp nhất cùng Redis Cluster | Không tự thay thế slot routing | Cũng không tự thay thế slot routing |

Bài học tập trung consistent hashing, nhưng việc biết HRW tồn tại giúp chọn đúng thuật toán khi tự xây router. Không cần tự triển khai cả hai nếu Redis Cluster/managed cache đã cung cấp phân vùng và migration ổn định.

## 17. Quan sát cân bằng tải và độ ổn định định tuyến

Để đánh giá hash có hiệu quả hay không, không chỉ đếm số key.

| Metric logic | Đơn vị/phân loại | Câu hỏi |
| --- | --- | --- |
| `cache_keys_per_shard` | Số key / physical node | Phân bố key có lệch quá lớn? |
| `cache_bytes_per_shard` | Bytes / node | Có node gần đầy RAM dù ít key? |
| `cache_requests_per_shard` | GET/SET QPS | Có hot shard? |
| `cache_latency_per_shard` | p50/p95/p99 | Node nào bị chậm do network/CPU? |
| `cache_hit_ratio_per_shard` | Hit/miss | Thay topology có gây cold misses? |
| `evictions_per_shard` | Count / reason | Shard nào thiếu RAM? |
| `topology_version_distribution` | Số router theo ring/slot map version | Client nào còn dùng topology cũ? |
| `reshard_keys_moved_total` | Số key/bytes di chuyển | Rebalance có nằm trong ngân sách? |
| `slot_migration_duration_seconds` | Thời gian chuyển slot | Có migration kẹt? |
| `route_redirects_total` | MOVED/ASK hoặc redirect phù hợp | Client slot map có lỗi thời? |
| `source_reads_after_rebalance` | DB read/s | Reshard có gây miss storm? |
| `stale_fill_rejected_total` | Số put bị chặn | Loader cũ có cố ghi vào owner mới? |
| `invalidation_lag_seconds` | Commit → cache invalidation | Bản sao nào stale quá lâu? |
| `hot_key_topk_requests` | Top key theo sampling an toàn | Tải lệch do key popularity hay hash? |

Đây là tên metric gợi ý; có thể ánh xạ sang Micrometer, OpenTelemetry, Prometheus và thông số Redis Cluster đang dùng. Không đưa full key, user ID hoặc token vào **metric label** có cardinality cao; điều tra hot key qua tracing/log lấy mẫu, masking và kiểm soát quyền phù hợp.

### 17.1. Đánh giá key movement khi thay topology

Với một mẫu đủ đại diện gồm 100.000 canonical key, có thể đo:

~~~text
before[k] = owner(k, ringOld)
after[k]  = owner(k, ringNew)

movedKeys = count(k where before[k] != after[k])
movementRatio = movedKeys / totalSampledKeys
~~~

Kiểm tra **phân bố từng shard** trước/sau và số bytes/QPS dự kiến chuyển, không chỉ movementRatio. Một mẫu key có thể đều theo hash nhưng quá tập trung về request rate. Dùng cả lưu lượng thật hoặc mô phỏng workload theo hot-key distribution.

## 18. Kiểm thử thuật toán và migration

### 18.1. Thuộc tính cần kiểm tra bằng test

1. **Determinism:** cùng key và topology luôn chọn cùng owner.
2. **Wrap-around:** key có hash lớn hơn token cuối quay về token đầu.
3. **Keyspace balance:** với phân bố key đủ rộng, các node có trọng số tương đương nhận tỉ lệ hợp lý.
4. **Minimal movement:** thêm/bớt node chỉ chuyển những key bị ảnh hưởng theo thuật toán.
5. **Virtual-node ownership:** nhiều token cùng physical node vẫn là cùng một owner vật lý.
6. **Capacity weight:** node trọng số cao nhận lượng key gần mục tiêu khi dùng weighted vnodes.
7. **Stable topology:** các client dùng cùng thuật toán, seed và membership version.
8. **Collision handling:** không âm thầm mất token do trùng hash.

### 18.2. Ma trận failure mode

| Ca | Dàn dựng | Điều cần chứng minh |
| --- | --- | --- |
| Modulo 4 → 5 | Dùng sample key cố định | Phần lớn key đổi shard như dự đoán |
| Ring 4 → 5 | Thêm node với stable tokens | Movement thấp hơn rõ; cân bằng đủ tốt |
| Remove node | Xóa một owner | Chỉ key thuộc owner đó được remap logic |
| Ring wrap-around | Key hash lớn hơn token cuối | Chọn token đầu đúng |
| Physical node có nhiều vnode | Ring có 64 token/node | Tính owner vật lý và tránh nhầm số replica |
| Weighted nodes | A gấp đôi sức chứa B | Phân bố key/bytes gần trọng số trong điều kiện thử |
| Router topology lệch | API A g19, API B g20 | Có policy cutover, không đọc/ghi nhầm dữ liệu cũ |
| Node chết khi đang migrate | E mất kết nối | Fallback/retry không tạo vòng lặp hoặc source storm |
| Old loader đến muộn | R v42, writer commit v43, chuyển owner | Không ghi lùi cache v43 |
| Redis Cluster reshard | Slot chuyển từ A sang D | Client cập nhật slot map và xử lý redirect |
| Multi-key cross-slot | Hai key ở slot khác nhau | API báo lỗi/định tuyến phù hợp, không giả định atomic |
| Hash tag hot | Nhiều key dùng cùng tag | Cảnh báo hot slot/QPS skew |
| Caffeine stale L1 | Redis L2 đã evict | Authorization/freshness không bị vượt |
| Source replica lag | Primary v43, replica v42 | Không publish v42 cho request cần v43 |
| Cache outage | Nhiều key cùng miss | DB nằm trong source concurrency budget |
| Tenant isolation | Hai tenant cùng ID | Không lẫn dữ liệu và không gộp loader sai |
| Negative cache after create | Sentinel tồn tại trước CREATE | Không trả 404 giả quá SLO |

### 18.3. Thử nghiệm thay node có kiểm soát

~~~text
T0: Sinh 100.000 canonical key cố định; tính owner theo ring g19.
T1: Thêm node E vào metadata, xây ring g20.
T2: Tính owner lại cho 100.000 key, đo movementRatio.
T3: Ước lượng key bytes/QPS được chuyển sang E.
T4: Prewarm một tập hot keys hoặc bật lazy refill có rate limit.
T5: Cutover router sang g20 có kiểm soát, đo redirect/miss/DB QPS.
T6: Dùng barrier để loader g19 hoàn tất muộn sau cutover.
ASSERT:
  - Không ghi dữ liệu phiên bản cũ vào namespace mới trái SLO.
  - Không để request treo vô hạn khi shard unavailable.
  - Hit ratio, p95/p99, RAM và nguồn không vượt budget.
  - Hệ có hướng rollback/reconciliation nếu cutover thất bại.
~~~

Với Redis Cluster thật, kiểm thử migration bằng môi trường tích hợp/cluster thử nghiệm; không áp giả định về vòng token custom vào slot management của Redis. Không cố tình làm hỏng production để chứng minh thuật toán.

## 19. Bài tập tình huống

Một nền tảng học trực tuyến có 12 triệu cache key của khóa học và kết quả truy vấn, chạy 8 instance Spring Boot. Redis L2 hiện gồm **4 shard độc lập**, do một gateway tự route theo `hash(key) mod 4`; mỗi JVM có Caffeine L1 với TTL 15 giây. PostgreSQL primary nhận ghi, read replica phục vụ các cache miss. Tháng tới cần thêm shard thứ 5, đồng thời tính năng “xem lớp đang học” có vài hot key nhận tới 15.000 GET/s.

Đội kỹ thuật đề xuất:

- Đổi ngay cấu hình `hash(key) mod 4` thành `mod 5` trên mọi API.
- Không chuyển dữ liệu cũ vì cache có thể nạp lại từ DB.
- Thêm 64 vnode/shard nhưng vẫn giữ modulo để “giảm movement”.
- Khi shard lỗi, chuyển GET sang node có số thứ tự kế tiếp và coi đó là replica.
- Chỉ kiểm tra Redis hit/miss, không đo per-shard QPS hoặc source version.

**Câu hỏi:**

1. Vì sao đổi `mod 4` sang `mod 5` có thể làm phần lớn key cache miss?
2. Với 12 triệu key, ước lượng bao nhiêu key đổi owner theo modulo và consistent hashing cân bằng? Đây có phải số key bytes bắt buộc phải copy không?
3. Virtual node có ích nếu vẫn route bằng `hash(key) mod 5` thay vì thật sự tìm successor trên vòng token không?
4. Vì sao shard “kế tiếp” không tự có bản sao khi owner lỗi?
5. Đề xuất cách xây stable key, ring/token metadata và lựa chọn virtual nodes cho cụm.
6. Làm sao prewarm một tập hot keys mà không làm database stampede?
7. Hot key 15.000 GET/s có tự được chia đều khi tăng virtual nodes không?
8. Nếu một loader đọc replica cũ sau DB commit rồi ghi vào shard mới, cần ngăn bằng gì?
9. Nếu chuyển từ 4 Redis standalone sang Redis Cluster, cơ chế định tuyến khác ở đâu?
10. Chọn ít nhất sáu metric và năm ca test chứng minh movement, tải, freshness và khả năng hồi phục.

### 19.1. Gợi ý lời giải

**1.** Đổi mẫu số modulo khiến vị trí shard của đa số hash thay đổi; key cũ vẫn ở node cũ nên GET tới owner mới miss nếu chưa migrate.

**2.** Với các giả định phân bố đều: modulo 4 → 5 đổi khoảng **80%**, tương đương 9,6 triệu key. Consistent hashing cân bằng chuyển khoảng **20%**, tương đương 2,4 triệu key. Đây là ước lượng **key đổi tuyến**, không bắt buộc phải copy 9,6 hay 2,4 triệu value: với cache tái tạo được có thể lazy refill, prewarm hoặc migrate tùy ngân sách nguồn.

**3.** Không. Nếu đường route vẫn là `hash(key) mod 5`, việc tạo một bảng token/vnode không được sử dụng **không** thay đổi movement. Virtual nodes chỉ có tác dụng khi thuật toán route thật sự dùng vòng token.

**4.** Thay owner logic không tạo dữ liệu trên node kế tiếp. Muốn đọc sau lỗi cần replica được duy trì, hoặc source fallback/reload với giới hạn tải và chính sách nhất quán.

**5.** Canonical key có tenant/locale/projection/schema; stableNodeId và thuật toán/seed hash cố định; xây vòng với nhiều token được phân tán và metadata versioned, thử cân bằng thực tế trước khi cutover.

**6.** Chọn top hot keys theo traffic, chạy prewarm theo batch với rate limit/bulkhead, ưu tiên nguồn đủ mới và preserve TTL/sourceVersion; gộp load trùng xuyên các instance khi cần.

**7.** Không. Một key cụ thể vẫn có owner logic riêng; dùng Caffeine L1, read replica cache phù hợp hoặc kiến trúc hot-key đặc biệt nếu cần, không coi nhiều vnode tự rải QPS.

**8.** Dùng sourceVersion/commit watermark hoặc primary cho đường yêu cầu mới, topology generation, conditional put/fencing; không nạp snapshot cũ vào key mới chỉ vì cache miss.

**9.** Redis Cluster dùng `CRC16 → 16.384 slots → slot owner` và reassign slot khi scale; không tự áp vòng consistent hashing custom lên danh sách Redis primary. Client cluster-aware cần xử lý `MOVED/ASK`.

**10.** Đo keys/bytes/QPS/hit/eviction per shard, movement ratio, topology version, redirects, DB QPS sau reshard, sourceVersion mismatch, stale-fill rejects, API p95/p99, Redis latency và invalidation lag. Thử add/remove node, wrap-around, owner crash, client g19/g20, stale loader, hot-key, negative cache và Redis Cluster slot migration.

## 20. Checklist thiết kế phân phối khóa

~~~text
Cache key đã canonical (tenant, locale, filter, schema/permission scope)?
Thuật toán hash, seed, encoding và version có thống nhất giữa client?
Đang dùng modulo trực tiếp, logical buckets, consistent ring hay Redis slots?
Nếu đổi số node, tỉ lệ key movement thực tế là bao nhiêu?
Virtual nodes có thực sự tham gia route hay chỉ có trong metadata?
Token/node ID có ổn định qua restart, failover và IP change không?
Ring/slot map được publish/version/cutover nhất quán thế nào?
Node khác sức chứa có cần weighted tokens/weighted routing không?
Đã đo phân bố key, bytes, QPS, hot keys chứ không chỉ key count?
Chỗ đặt replica vật lý có tránh cùng failure domain không?
Node chết có thật sự có replica hay chỉ đổi owner logic?
Router có xử lý unavailable node, timeout, retry, hysteresis không?
Migrate có preserve loadedAt, hard cutoff, sourceVersion và TTL?
Loader cũ có thể SET sau DB commit/reshard không?
Fencing/CAS có xử lý cả key trống sau invalidation không?
Source là primary hay replica có độ trễ? MinVersion kiểm tra ra sao?
Query/page/count có dependency invalidation đúng shard chưa?
L1 Caffeine có giữ value stale khi Redis shard đã evict không?
Spring Cache có custom multilevel Cache hay chỉ CompositeCacheManager?
Redis Cluster client có hỗ trợ 16.384 slots, MOVED/ASK không?
Hash tag có vô tình gom tất cả key vào một hot slot không?
Multi-key operations có nằm cùng slot khi cần không?
Reshard có gây cold miss storm vượt khả năng nguồn không?
Đã lên kế hoạch prewarm/bulkhead/ramp và rollback topology chưa?
Dashboard có tách per-shard QPS, bytes, hit ratio và source QPS chưa?
Đã test add/remove node, crash, network partition, hot key, tenant scope?
Freshness SLO và chính sách authorization có độc lập với hash route không?
~~~

**Ghi nhớ:** **Hash partitioning** chọn nơi đặt cache key; **consistent hashing** giúp thay đổi số node mà chỉ phải đổi chủ một phần tương đối nhỏ của keyspace. **Virtual nodes** làm phân bố trên vòng đều hơn nhưng không tự xử lý hot key, replication hay quyền truy cập. Với **Redis Cluster**, định tuyến thực tế dựa trên **16.384 hash slot** và cơ chế reshard slot — không phải một vòng băm do ứng dụng tự dựng. Khi thiết kế cache phân tán, phải quản lý đồng thời **key placement, source freshness, invalidation, topology change, cache stampede, dung lượng và hiệu năng** để tăng quy mô mà không đánh đổi tính đúng đắn.
