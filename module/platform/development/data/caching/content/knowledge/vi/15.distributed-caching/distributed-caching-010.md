# Thiết kế đọc hàng loạt khi khóa nằm ở nhiều nút

> **Module:** DATA_CACHING · **Chương:** Cache phân tán
>
> Khi API cần đọc cùng lúc hàng chục hoặc hàng trăm đối tượng, gửi tuần tự từng lệnh `GET` tới Redis làm tăng độ trễ mạng. Chuyển sang `MGET` có vẻ đơn giản, nhưng trong **Redis Cluster**, các key có thể thuộc những **hash slot** và các nút khác nhau: một lệnh `MGET` yêu cầu các key cùng slot, trừ khi client thực hiện *scatter–gather* thay mặt ứng dụng. Bài học hướng dẫn thiết kế đường đọc hàng loạt an toàn: chuẩn hóa và khử trùng key, chọn nhóm theo slot/nút, gửi lệnh có giới hạn song song, ghép kết quả đúng thứ tự, tải các cache miss từ nguồn theo batch và xử lý lỗi một phần. Mục tiêu vẫn là giảm độ trễ và tải nguồn **mà không làm sai dữ liệu, bỏ quên TTL hoặc gây dồn tải**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích dữ liệu được phân bố theo **hash slot** trong Redis Cluster và vì sao `MGET` xuyên nhiều slot có thể gặp `CROSSSLOT`.
2. Phân biệt `GET` tuần tự, `MGET` cùng slot, pipeline `GET`, **scatter–gather** ở client và batch load từ DB/API nguồn.
3. Thiết kế cache key với **hash tag** có chủ đích để gom một số key liên quan mà không tạo hot slot/hot node.
4. Tổ chức đường đọc qua Caffeine L1, Redis L2 nhiều nút và nguồn có thẩm quyền: dedup, map đúng key, chunks, bounded concurrency, deadline và kết quả một phần.
5. Xử lý chuyển slot (`MOVED`, `ASK`), resharding, failover, replica lag, timeout, cache miss, cache error và kết quả không tìm thấy.
6. Áp dụng Java/Spring Data Redis và đánh giá cách client hỗ trợ cluster; biết lúc nào phải tự nhóm theo slot thay vì tin rằng một lời gọi `multiGet` tự làm tất cả.
7. Đo hiệu quả bằng p95/p99, round trips, network bytes, miss amplification, Redis/DB QPS, thông lượng, độ mới và kiểm thử tải nhiều nút.

## 2. Ví dụ nghiệp vụ: một yêu cầu đọc 120 thẻ sản phẩm

Giả sử trang danh mục cần lấy **120 ProductCard** trong một request. Mỗi card có thể được cache theo `tenantId + productId + locale`. Hệ thống gồm Caffeine L1 trên mỗi pod, Redis Cluster L2 và database nguồn:

~~~text
                   GET /catalog/cards?ids=...
                             |
                          API Pod
                   Caffeine L1 (local)
                             |
               Redis Cluster (L2 phân tán)
                 /          |           \\
             Node A       Node B        Node C
                 \\          |           /
                    DB/API nguồn khi miss
~~~

Nếu gửi 120 `GET` tuần tự và mỗi vòng gọi mạng mất trung bình 1 ms, riêng phần round trip có thể đã gần 120 ms (ước lượng minh họa, **không phải** benchmark). Nếu gom đúng cách và chạy song song có giới hạn theo slot/nút, nhiều lượt mạng có thể chồng lấp và latency giảm; đồng thời tổng số request/bytes, tải Redis và DB vẫn cần đo.

Vấn đề không chỉ là “làm sao gửi ít lệnh”:

- Một số ID trùng trong request: không nên tải/cache lại nhiều lần.
- Caffeine L1 có thể hit một phần; không nên hỏi Redis cho những key đã hit hợp lệ.
- Redis L2 có key trên **nhiều slot**: gọi một `MGET` trực tiếp cho tất cả có thể lỗi.
- Redis có thể chỉ trả một số key tồn tại; **nil** là miss, không phải lỗi kết nối.
- Một node lỗi trong khi node khác khỏe: cần kết quả **theo từng key** và chính sách partial failure.
- Nguồn DB có thể trả bản ghi theo **thứ tự khác** với danh sách đầu vào.
- Một số key khác tenant/quyền: không được trộn để giảm truy vấn cho tiện.
- Sau DB commit, bản trong L1/L2 có thể stale; batch read không tự là ảnh chụp nhất quán.

**Hợp đồng trả kết quả** phải được thiết kế trước: API trả đủ dữ liệu hay cho partial? Có giữ thứ tự ID của caller không? ID trùng được giữ trong output không? Không tồn tại là 404 riêng item hay bỏ qua? Redis timeout có được fallback nguồn không? Chỉ khi có câu trả lời mới chọn cách batch phù hợp.

## 3. Redis Cluster phân phối key theo hash slot

Trong chế độ Redis Cluster thông dụng, không gian khóa được chia thành **16.384 hash slot**. Slot của một key được tính gần như:

~~~text
slot(key) = CRC16(key bytes hoặc hash-tag bytes) mod 16384
~~~

Cluster gán các slot cho các primary node; slot có thể được chuyển khi mở rộng/thu hẹp cụm. Vị trí **node vật lý** của một slot có thể thay đổi nhưng slot của một key vẫn được tính từ chính key theo thuật toán xác định.

~~~text
product:v2:tenant:42:id:982  -> slot S1 -> primary A
product:v2:tenant:42:id:983  -> slot S2 -> primary C
product:v2:tenant:42:id:984  -> slot S3 -> primary B
~~~

Giá trị `S1/S2/S3` chỉ là tên minh họa: muốn biết slot thực, phải tính CRC16 hoặc dùng khả năng cluster client/`CLUSTER KEYSLOT`. **Hai key trên cùng node nhưng thuộc hai slot khác nhau vẫn không hợp lệ để gửi như một lệnh MGET đa key thông thường cho Redis Cluster.**

### 3.1. CROSSSLOT có ý nghĩa gì?

Trong Redis Cluster, nhiều lệnh thao tác **nhiều key như một lệnh duy nhất** chỉ hợp lệ khi các key thuộc **cùng một hash slot**. Ví dụ:

~~~redis
MGET product:v2:tenant:42:id:982 product:v2:tenant:42:id:983
~~~

Nếu hai key thuộc hai slot khác nhau, server có thể trả lỗi dạng:

~~~text
CROSSSLOT Keys in request don't hash to the same slot
~~~

**Không phải** Redis Cluster không hỗ trợ đọc nhiều key. Nó không thực thi một `MGET` server-side xuyên slot như một thao tác đơn lẻ. Một số thư viện cluster-aware có thể **tự tách `MGET` thành nhiều lệnh**, gửi tới các node/slot khác nhau rồi ghép kết quả. Đó là tính năng của **client**, không phải bảo đảm chung cho mọi `MGET` và mọi phiên bản thư viện.

### 3.2. Hash tag: gom một số key vào cùng slot

Redis Cluster có quy tắc **hash tag**: nếu key có cặp ngoặc nhọn hợp lệ với nội dung **không rỗng**, phần ở giữa cặp được dùng để tính slot.

~~~text
product:v2:{tenant:42:bucket:03}:id:982
product:v2:{tenant:42:bucket:03}:id:1099
                        ^ cùng hash tag ^

=> cùng slot, dù phần id phía ngoài khác nhau.
~~~

Điều quan trọng là **phần trong ngoặc nhọn giống hệt nhau**. Hai key chỉ có cùng tiền tố bên ngoài chưa chắc cùng slot. Cũng không nên đặt tất cả key của một tenant lớn vào `{tenant:42}` chỉ để `MGET` tiện: bạn có thể dồn toàn bộ cache tenant đó lên **một slot**, gây hot node, hạn chế scale và khiến thao tác reshard nóng.

### 3.3. Hash tag không phải cách phân shard duy nhất

Ở các hệ cache phân tán khác, key có thể được chia bằng consistent hashing, rendezvous hashing hoặc quy tắc partition của client/proxy. Bài này dùng Redis Cluster để minh họa cụ thể vì ràng buộc **same-slot multi-key commands**, nhưng tư duy tổng quát là **xác định đúng nơi giữ key, nhóm yêu cầu theo nơi xử lý, giới hạn tải và ghép kết quả không sai nghĩa**.

## 4. Năm lựa chọn để đọc một batch

| Phương án | Cách thực thi | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| **GET tuần tự** | 120 lệnh `GET`, chờ từng kết quả | Đơn giản, dễ trả lỗi từng key | Nhiều round trip nối tiếp, p99 xấu với batch lớn |
| **MGET cùng slot** | Gom key một slot và gửi một `MGET` | Ít lệnh/network round trips cho nhóm | Trong Redis Cluster, không gom các slot khác nhau vào cùng một lệnh |
| **Pipeline GET** | Gửi nhiều `GET` mà không chờ từng response | Giảm độ trễ chờ, có thể giữ routing theo node | Không tự tạo transaction/snapshot; phải xử lý thứ tự reply và partial error |
| **Client scatter–gather** | Tách batch theo slot/nút, gửi song song, gom kết quả | Thuận tiện khi driver hỗ trợ và được kiểm chứng | Hành vi khác nhau theo thư viện/phiên bản, topology refresh, retry và chi phí fan-out |
| **Đọc từ DB/API nguồn theo batch sau cache miss** | `SELECT ... WHERE id IN (...)` hoặc API bulk | Tránh N+1 reads ở nguồn; phù hợp khi nhiều key cold | Không thay thế cache read; phải kiểm soát kích thước batch, quyền, thứ tự và tải DB |

**Lưu ý về pipeline:** Pipeline `GET` khác `MGET`. Mỗi `GET` là một lệnh một key có thể được router gửi tới slot phù hợp; một `MGET` vẫn chịu giới hạn same-slot. Một số driver quản lý pipeline qua các node, một số chỉ hỗ trợ trong phạm vi kết nối/node hoặc có hạn chế Redis Cluster. Không giả định pipeline tùy ý tự hoạt động với mọi `RedisTemplate` hoặc client raw connection.

### 4.1. Khi nào MGET tốt hơn pipeline?

Nếu một nhóm có 20 key cùng slot, `MGET` thường giúp giảm số command so với 20 `GET`. Nhưng với 20 key nằm trên 20 slot, không thể gửi **một** `MGET` trực tiếp. Có thể nhóm 20 slot, chạy 20 `GET` song song/được pipeline đúng routing. Nếu các slot ấy thuộc cùng một node vật lý, driver có thể pipeline nhiều `GET` đến node đó; chúng **vẫn không trở thành một MGET xuyên slot**.

**Không cần cưỡng ép mọi key về cùng slot.** Với workload rộng và phân tán tự nhiên, điều phối scatter–gather thường tốt hơn phá cân bằng dữ liệu chỉ để tối ưu một loại lệnh.

## 5. Kiến trúc đọc hàng loạt: từ request đến kết quả

~~~mermaid
flowchart TD
    A["Batch request: ID theo thứ tự caller"] --> B["Validate size/tenant/auth/scope"]
    B --> C["Deduplicate theo key chuẩn; giữ vị trí gốc"]
    C --> D["Caffeine L1 bulk lookup"]
    D --> E["Các key L1 miss"]
    E --> F["Nhóm Redis L2 theo hash slot/nút"]
    F --> G["Chia chunk + bounded parallelism"]
    G --> H["MGET cùng slot hoặc GET pipeline đúng routing"]
    H --> I{"Theo từng key: hit / miss / error"}
    I -->|Hit hợp lệ| J["Ghi L1 nếu đạt freshness"]
    I -->|Miss| K["Batch load nguồn có thẩm quyền"]
    I -->|Error| L["Fallback có ngân sách hoặc trả lỗi rõ"]
    K --> M["Map source result theo ID, không theo thứ tự hàng"]
    M --> N["Ghi cache có TTL/version guard, có giới hạn"]
    J --> O["Ghép kết quả vào vị trí ban đầu"]
    N --> O
    L --> O
    O --> P["Trả hợp đồng batch: success / partial / failed"]
~~~

### 5.1. Tám bước cần rõ ràng

1. **Validate trước:** giới hạn số ID (ví dụ tối đa 200/request), độ dài key, loại ID, tenant, auth, projection, locale; tránh một batch không kiểm soát chiếm connection pool.
2. **Giữ danh sách gốc và deduplicate:** `[982, 983, 982]` có ba vị trí đầu ra nhưng chỉ **hai key duy nhất** cần tra.
3. **Tra L1:** giữ các hit hợp lệ theo revision/TTL; không gọi L2 cho chúng. Nếu có L1 stale, xử lý invalidation theo freshness policy.
4. **Nhóm L2 theo slot:** với các key còn thiếu, dùng slot mapping của Redis Cluster; mỗi `MGET` chỉ chứa key cùng slot. Nếu chọn `GET` pipeline, nhóm theo kết nối/nút và tuân thủ API driver.
5. **Chia chunk và giới hạn concurrency:** không tạo một Future/connection cho mỗi ID vô hạn; có max chunk size, max requests đồng thời, deadline toàn batch và bulkhead.
6. **Phân loại kết quả:** `value != null` là cache hit cần deserialize/validate; `nil` là cache miss; timeout, `MOVED` xử lý thất bại hoặc lỗi decode là **error**, không phải NotFound.
7. **Nạp miss theo batch:** nguồn có thể trả thiếu ID, sai thứ tự hoặc một phần lỗi. Ghép bằng key ID/scope chứ không ghép index mù quáng; không cache 500/403 thành NotFound.
8. **Khôi phục thứ tự/output:** map các kết quả về vị trí gốc và định nghĩa có giữ duplicate, partial, error hay abort toàn request.

**Nguyên tắc quan trọng:** Số lượng request tới Redis, số key phải đọc và số record nguồn trả về là ba con số khác nhau. Mọi metrics, giới hạn và phép tính hit rate phải dùng đúng mẫu số.

## 6. Thiết kế cache key: cân bằng vị trí dữ liệu và tải

Có hai lựa chọn phổ biến đối với key dùng để đọc hàng loạt:

**Phân tán tự nhiên theo từng key**:

~~~text
card:v3:tenant:42:id:982:locale:vi
card:v3:tenant:42:id:983:locale:vi
card:v3:tenant:42:id:984:locale:vi
~~~

Các key thường rơi vào nhiều slot, giúp phân bổ khả năng chứa và thông lượng. Đổi lại, một batch có thể phải thực hiện nhiều thao tác fan-out.

**Co-locate theo bucket cố định bằng hash tag**:

~~~text
card:v3:{tenant:42:bucket:03}:id:982:locale:vi
card:v3:{tenant:42:bucket:03}:id:1099:locale:vi
card:v3:{tenant:42:bucket:07}:id:983:locale:vi
~~~

Hai key trong `{tenant:42:bucket:03}` cùng slot; key trong `{tenant:42:bucket:07}` có thể ở slot khác. Ở ví dụ này, ID 982 và 1099 **được giả định** ánh xạ về cùng bucket theo chiến lược đã chọn. Khi triển khai, bucket phải được tính **ổn định từ ID và scope**, không gán bằng tay tùy request.

### 6.1. Chia tenant thành nhiều bucket

Với workload có nhiều lần batch GET sản phẩm cùng tenant, một chiến lược có thể là:

~~~text
bucket = stableHash(productId) mod 32
hashTag = "tenant:" + tenantId + ":bucket:" + bucket
cacheKey = "card:v3:{" + hashTag + "}:id:" + productId + ":locale:" + locale
~~~

Ưu điểm: key được phân bố qua một số slot thay vì đổ hết về một slot cho tenant, nhưng vẫn tạo những nhóm key có thể `MGET` cùng slot. **Không có một số bucket mặc định phù hợp mọi hệ thống**; chọn dựa trên số key/tenant, phân bố truy cập, memory, hotspot và số round trips.

Các đánh đổi:

| Thiết kế | Lợi ích | Rủi ro |
| --- | --- | --- |
| Không dùng hash tag | Phân phối nhiều slot tự nhiên | Ít cặp key bất kỳ cùng slot; cần scatter–gather |
| `{tenant:42}` cho tất cả card | Có thể `MGET` nhiều card cùng tenant | Tenant nóng dồn một slot/primary, khó scale |
| `{tenant:42:bucket:03}` theo stable bucket | Nhiều nhóm co-locate nhỏ, giảm fan-out khi nhóm có nhiều key | Phải quản lý thuật toán bucket, hotspot từng bucket |
| `{product:982}` cho mọi projection của sản phẩm | Đọc/ghi nhiều view của một product cùng slot | Không nhất thiết giúp batch nhiều sản phẩm; dễ tăng coupling |
| Một tag cho toàn hệ thống | MGET tiện về cú pháp | Phá mục tiêu phân tán, rất nguy hiểm khi tải lớn |

Số bucket `32` không tạo **chính xác 32 node**: Redis có 16.384 slot và mỗi node giữ nhiều slot. Các hash tag bucket cũng có thể trùng slot do hash collision, nên muốn nhóm thao tác theo Redis Cluster thì **tính slot thực** hoặc dùng cluster-aware client.

### 6.2. Đổi số bucket là đổi định danh cache

Nếu thay từ 32 sang 64 bucket, cùng product có thể chuyển hash tag và key khác. Phải lên kế hoạch version key/namespace (ví dụ `card:v4`), warmup hoặc chấp nhận cache cold, không để reader cũ/reader mới nhầm dữ liệu. Việc đổi bucket **không di chuyển dữ liệu nguồn**; nhưng có thể làm miss hàng loạt, tăng Redis/DB QPS và gây cache stampede.

Không dùng đầu vào thay đổi theo request như timestamp hiện tại, request ID hoặc token tùy ý trong hash tag; chúng làm nổ cardinality. Key phải encode tenant/scope/locale/projection thật sự ảnh hưởng value; nếu giá phụ thuộc currency/permission, không được bỏ các chiều đó để tiện `MGET`.

### 6.3. Khi nào cần giữ key không co-locate?

Nếu API gần như luôn đọc **một** sản phẩm hoặc mỗi batch lấy ID rải rộng, việc gom bucket có thể chỉ chuyển gánh nặng sang các hot slot. Redis Cluster được thiết kế để phân bố tải, nên ưu tiên đo mẫu truy cập thực. Đừng hy sinh cân bằng cụm để giảm vài lệnh trong một API hiếm gặp.

## 7. Tính hash slot đúng cách trong Java

Redis Cluster dùng CRC16/XMODEM trên các byte khóa (hoặc phần hash tag hợp lệ) rồi lấy modulo 16.384. Ví dụ Java 17 sau đủ để minh họa cơ chế phân nhóm; production có thể ưu tiên hàm slot đã được thư viện Redis client cung cấp và kiểm chứng tương thích:

~~~java
// RedisSlot.java
import java.nio.charset.StandardCharsets;

public final class RedisSlot {
    private RedisSlot() {}

    public static int of(String key) {
        int open = key.indexOf('{');
        if (open >= 0) {
            int close = key.indexOf('}', open + 1);
            if (close > open + 1) {
                // Hash tag hợp lệ: phần giữa cặp ngoặc đầu tiên phù hợp.
                key = key.substring(open + 1, close);
            }
        }

        byte[] bytes = key.getBytes(StandardCharsets.UTF_8);
        int crc = 0; // CRC16/XMODEM: init=0, poly=0x1021
        for (byte raw : bytes) {
            crc ^= (raw & 0xff) << 8;
            for (int bit = 0; bit < 8; bit++) {
                crc = ((crc & 0x8000) != 0)
                        ? ((crc << 1) ^ 0x1021) & 0xffff
                        : (crc << 1) & 0xffff;
            }
        }
        return crc % 16384;
    }
}
~~~

Thử nghiệm nguyên lý:

~~~java
String a = "card:v3:{tenant:42:bucket:03}:id:982";
String b = "card:v3:{tenant:42:bucket:03}:id:1099";
String c = "card:v3:{tenant:42:bucket:07}:id:983";

assert RedisSlot.of(a) == RedisSlot.of(b);
// a và c có thể khác slot; đừng suy diễn từ tên bucket mà
// không tính CRC. Hai hash tag khác vẫn có thể tình cờ trùng slot.
~~~

**Lưu ý Unicode:** Redis tính slot theo **byte key thực gửi lên server**. Nếu serializer/key codec không dùng UTF-8 hoặc thêm prefix/encode khác, tính slot bằng chuỗi Java gốc có thể sai. Hàm trên giả định key Redis là UTF-8 đúng như chuỗi đã xây; trong ứng dụng Spring dùng serializer, phải xác minh nó gửi byte nào và lựa chọn utility slot của driver nếu có.

### 7.1. Kiểm tra slot trên Redis

Trong môi trường thử có quyền truy cập cluster, có thể so sánh với:

~~~redis
CLUSTER KEYSLOT card:v3:{tenant:42:bucket:03}:id:982
CLUSTER KEYSLOT card:v3:{tenant:42:bucket:03}:id:1099
CLUSTER KEYSLOT card:v3:{tenant:42:bucket:07}:id:983
~~~

Hai kết quả đầu phải khớp; kết quả thứ ba cần quan sát thực tế. Lệnh `CLUSTER KEYSLOT` tính slot, không chứng minh key đang tồn tại; slot→node mapping cần cluster topology.

## 8. Java/Spring Data Redis: nhóm MGET theo slot

Với Spring Data Redis, `StringRedisTemplate.opsForValue().multiGet(keys)` cung cấp một cách đọc nhiều key. Tuy nhiên, trong Redis Cluster **đừng gọi nó với key tùy ý rải nhiều slot rồi mặc định provider sẽ scatter–gather**. Hành vi của phiên bản Spring Data Redis, Lettuce/Jedis và adapter cụ thể cần được kiểm thử. Một chiến lược có tính tường minh là **nhóm theo slot trước khi gọi multiGet**.

### 8.1. Kết quả phân biệt hit, miss và lỗi

~~~java
// SlotBatchResult.java
import java.util.Map;
import java.util.Set;

public record SlotBatchResult(
        Map<String, String> hits,
        Set<String> misses,
        Map<String, String> errors
) {}
~~~

`hits` chỉ chứa value Redis đọc được và chưa kiểm tra freshness/serializer; `misses` là các key Redis trả nil; `errors` là các key có thao tác Redis lỗi, **không bị quy thành NotFound**. API thực tế cần phân biệt thêm parse error, stale version và lỗi nguồn ở những bước sau.

### 8.2. Service nhóm theo slot và đọc từng chunk

~~~java
// RedisSlotBatchReader.java
import java.util.*;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisSlotBatchReader {
    private static final int MAX_MGET_KEYS = 50; // Ngưỡng ví dụ.
    private final StringRedisTemplate redis;

    public RedisSlotBatchReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public SlotBatchResult read(List<String> inputKeys) {
        Map<String, String> hits = new LinkedHashMap<>();
        Set<String> misses = new LinkedHashSet<>();
        Map<String, String> errors = new LinkedHashMap<>();

        // Dedup: giữ thứ tự lần xuất hiện đầu, không tự tạo key mới.
        List<String> unique = new ArrayList<>(
                new LinkedHashSet<>(inputKeys));
        Map<Integer, List<String>> bySlot = new LinkedHashMap<>();
        for (String key : unique) {
            bySlot.computeIfAbsent(
                    RedisSlot.of(key), slot -> new ArrayList<>()).add(key);
        }

        for (List<String> keysInSlot : bySlot.values()) {
            for (int from = 0; from < keysInSlot.size();
                    from += MAX_MGET_KEYS) {
                List<String> chunk = keysInSlot.subList(
                        from,
                        Math.min(from + MAX_MGET_KEYS, keysInSlot.size()));
                try {
                    List<String> values =
                            redis.opsForValue().multiGet(chunk);
                    if (values == null || values.size() != chunk.size()) {
                        throw new IllegalStateException("MGET shape mismatch");
                    }
                    for (int i = 0; i < chunk.size(); i++) {
                        String key = chunk.get(i);
                        String value = values.get(i);
                        if (value == null) misses.add(key);
                        else hits.put(key, value);
                    }
                } catch (RuntimeException failure) {
                    // Lỗi Redis != cache miss. Không tự trả NotFound.
                    for (String key : chunk) {
                        errors.put(key, failure.getClass().getSimpleName());
                    }
                }
            }
        }
        return new SlotBatchResult(hits, misses, errors);
    }
}
~~~

Ví dụ trên cố ý dùng **đọc tuần tự theo chunk** để dễ kiểm soát và minh họa khả năng cô lập lỗi từng chunk; không tuyên bố đã tối ưu p99. Trong production nên:

- Giới hạn `inputKeys` **trước** khi vào hàm, xử lý null/empty/duplicate và nguồn key chỉ từ encoder đáng tin.
- Chọn concurrency/pipeline phù hợp theo node và giới hạn connection pool. Đừng tạo vô hạn thread cho mỗi slot.
- Kiểm tra cache value **deserialize + schema + tenant/scope + revision** trước khi coi là hit hợp lệ.
- Phân biệt lỗi Redis kết nối, timeout, chuyển slot và decode; log/metric theo **loại lỗi**, không đưa raw key vào log.
- Đừng retry liên tục một chunk trong request. Nếu driver đang xử lý topology redirect, đặt retry budget và deadline rõ.
- Tránh dùng `StringRedisTemplate` để đọc dữ liệu serialize bằng codec nhị phân/JSON có cấu trúc khác; phải dùng serializer tương thích với hệ thống thật.

Nếu cụm có 100 slot khác nhau cho 100 key, kết quả có thể là 100 nhóm chỉ một key; khi ấy chiến lược `MGET` theo slot không tự giảm số lệnh. Bạn có thể dùng **pipeline GET theo node** hoặc cluster client có scatter–gather hiệu quả hơn sau khi xác minh hành vi và đo.

## 9. Scatter–gather song song có giới hạn

Việc nhóm theo slot mới giải quyết **lệnh gửi tới đâu**. Để giảm latency, có thể đọc các nhóm độc lập song song, nhưng phải giới hạn số công việc cùng chạy và tổng thời gian phục vụ request.

~~~text
Batch có 120 key unique
  -> 5 key L1 hit, còn 115
  -> Nhóm theo 68 slot
  -> Chia thành 68 chunks (đa số một key)
  -> Worker pool tối đa 8 Redis tasks chạy cùng lúc
  -> Collect hits/misses/errors, không chờ vô hạn
  -> Batch DB load có giới hạn cho các misses
  -> Assemble 120 vị trí output theo input
~~~

**Đừng tạo 68 thread mới** chỉ vì batch có 68 slot. Dùng bounded executor và connection pool được chia sẻ, tránh cả hai tình huống: tất cả lệnh chạy tuần tự và hàng nghìn lệnh đồng thời làm Redis/DB nghẽn.

### 9.1. Mẫu điều phối CompletableFuture

~~~java
// Illustrative orchestration for slot-specific chunks.
import java.time.Duration;
import java.util.*;
import java.util.concurrent.*;

public final class ParallelSlotReader {
    private final RedisSlotBatchReader slotReader;
    private final Executor ioExecutor; // Bounded queue + thread pool.

    public ParallelSlotReader(
            RedisSlotBatchReader slotReader, Executor ioExecutor) {
        this.slotReader = slotReader;
        this.ioExecutor = ioExecutor;
    }

    public SlotBatchResult readChunks(
            List<List<String>> chunks, Duration timeout) {
        long deadline = System.nanoTime() + timeout.toNanos();
        List<CompletableFuture<SlotBatchResult>> futures =
                new ArrayList<>();
        Map<String, String> errors = new LinkedHashMap<>();

        for (List<String> chunk : chunks) {
            try {
                futures.add(CompletableFuture.supplyAsync(
                        () -> slotReader.read(chunk), ioExecutor));
            } catch (RejectedExecutionException overloaded) {
                for (String key : chunk) {
                    errors.put(key, "BATCH_OVERLOADED");
                }
            }
        }

        Map<String, String> hits = new LinkedHashMap<>();
        Set<String> misses = new LinkedHashSet<>();
        for (CompletableFuture<SlotBatchResult> future : futures) {
            long leftNanos = deadline - System.nanoTime();
            if (leftNanos <= 0) {
                // Minh họa: trong production phải biết key của future
                // để đánh dấu lỗi và quản lý task còn chạy.
                throw new IllegalStateException("Batch deadline exceeded");
            }
            try {
                SlotBatchResult part =
                        future.get(leftNanos, TimeUnit.NANOSECONDS);
                hits.putAll(part.hits());
                misses.addAll(part.misses());
                errors.putAll(part.errors());
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", interrupted);
            } catch (ExecutionException | TimeoutException failure) {
                // Ví dụ không cố suy lỗi là miss.
                throw new IllegalStateException("Batch read failed", failure);
            }
        }
        return new SlotBatchResult(hits, misses, errors);
    }
}
~~~

Đây là **khung minh họa concurrency**, chưa phải bản xử lý partial failure hoàn chỉnh: ví dụ chưa giữ `chunk→future` để ghi lỗi cho đúng key khi timeout, chưa cancel task đang chạy và chưa giới hạn tổng số chunk được gửi vào queue trước khi chờ. Trong triển khai thật, cần:

1. **Giới hạn đầu vào từ API**, tổng unique keys và số chunks; có thể giới hạn đồng thời nhiều batch của nhiều user bằng semaphore theo service.
2. **Bounded executor** với queue hạn chế và rejection policy rõ, ví dụ 8 worker với queue 32. Khi overload phải trả lỗi có kiểm soát; `CallerRunsPolicy` có thể chuyển I/O sang request thread và làm p99 tăng, nên không chọn máy móc.
3. **Theo dõi `chunk→future`**, gắn lỗi timeout/rejection đúng nhóm key. Tránh `throw` khiến mất toàn bộ hit của nhóm đã xong nếu API hỗ trợ partial.
4. **Deadline từ đầu request**, không cấp timeout mới cho mỗi chunk khi xử lý kết quả. Nếu mỗi chunk chờ 1 giây nối tiếp, toàn batch có thể mất hàng chục giây.
5. **Timeout socket/command ở Redis client**; `CompletableFuture.cancel(true)` hoặc `orTimeout` không bảo đảm I/O đã dừng phía server. Có thể có lệnh tiếp tục chạy sau khi caller timeout.
6. **Topological routing đúng**: cùng-slot `MGET` qua Redis Cluster-aware client; nếu có pipeline GET per node, giữ mapping node–slot và làm mới khi redirect.

Chỉ chuyển sang thực thi song song khi số đo cho thấy phần chờ mạng đáng kể. Với 20 key cùng slot, một `MGET` thường đơn giản hơn 20 Future riêng lẻ.

### 9.2. Vì sao fan-out làm p99 nhạy với node chậm?

Nếu batch phụ thuộc kết quả của **mọi** nhóm, thời gian trả đủ dữ liệu thường bị chi phối bởi nhóm chậm nhất:

~~~text
batch_latency ≈ max(latency_of_shard_groups)
                + decode/merge/serialization_overhead
~~~

Giả định độc lập đơn giản: nếu mỗi trong 20 nhóm có 95% xác suất hoàn thành dưới 10 ms, xác suất cả 20 nhóm đều dưới 10 ms chỉ khoảng:

\[
0.95^{20}\approx 0.358
\]

Mô hình minh họa này không phản ánh sự phụ thuộc thực tế giữa các nhóm, nhưng chỉ ra rằng **fan-out lớn làm tail latency của batch dễ xấu hơn** dù trung bình từng node tốt. Các biện pháp là giảm số nhóm cần fan-out (L1, key locality phù hợp), bounded parallelism, deadline toàn batch và partial result nếu hợp đồng cho phép.

## 10. Resharding, MOVED, ASK và topology thay đổi

Redis Cluster có thể chuyển slot giữa các node, failover primary hoặc thay đổi mapping. Client tính slot đúng nhưng dùng **thông tin slot→node đã cũ** vẫn có thể gửi request tới sai node.

| Tình huống | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `MOVED` | Slot hiện được phục vụ tại địa chỉ khác; routing cũ không còn phù hợp | Cluster client refresh mapping, redirect có giới hạn rồi retry lệnh hợp lệ |
| `ASK` | Trạng thái chuyển slot tạm thời khi migration; lệnh được hướng tới node đích cho lần này | Client tuân thủ redirect/`ASKING` theo Redis Cluster protocol, không coi là mapping vĩnh viễn |
| `TRYAGAIN` / lỗi tạm trong migration | Các key của một multi-key operation có thể đang ở trạng thái chuyển tiếp chưa thuận lợi | Retry có backoff và deadline; đừng tạo vòng lặp vô hạn |
| Primary failover | Node phục vụ slot thay đổi; connection có thể đứt | Refresh topology, giảm tải retry, cache errors riêng với misses |
| Cluster bị chia mạng | Một hoặc nhiều slot không sẵn sàng | Partial error hoặc fallback được phép, không mặc định key không tồn tại |
| Replica chậm | Read preference đi replica chưa có dữ liệu mới | Chọn source/primary theo freshness SLO; không cache một bản quá cũ với TTL mới |

**MOVED và ASK không chứng minh key đã miss.** Chúng là tín hiệu routing/di chuyển slot. Với các lệnh chỉ đọc, một lần retry đã giới hạn thường dễ xử lý hơn các lệnh ghi có side effect; đối với `SET`, `DEL` hoặc lệnh có điều kiện, cần quan tâm kết quả không chắc chắn khi timeout và thiết kế idempotency/revision fencing.

### 10.1. Đừng tự pin slot→node mãi mãi

Trong ví dụ Java phía trên, hàm `RedisSlot.of(key)` cho ra **slot ổn định**; nhưng slot đó được gán tới node nào là **thông tin động**. Không lưu `slot 1200 → Redis A` trong code/config bất biến. Nếu dùng cluster-aware Redis client, để driver quản lý topology, redirect và connection pool. Nếu tự viết router nâng cao, cần cập nhật topology khi `MOVED`, failover/resharding và không để metadata quá cũ.

### 10.2. Partial results trong lúc resharding

Một batch có 12 chunks; 11 chunks thành công, một chunk lỗi sau khi hết retry budget. Không được:

- Biến các key của chunk lỗi thành `NotFound` hoặc cache negative.
- Coi lệnh `MGET` lỗi là trả một danh sách toàn null.
- Ghi cache value mặc định trống cho những key chưa được đọc.
- Retry vô hạn cả batch đã thành công, làm tăng tải trên các node khỏe.

Phải ghi **lỗi theo chunk/key** và sau đó quyết định fallback nguồn hoặc trả partial/503 theo hợp đồng API. Nếu caller yêu cầu tính toàn vẹn, chọn fail toàn batch nhưng vẫn có thể dùng metrics hit/miss từng shard để điều tra.

### 10.3. Replica read và khái niệm “đọc nhanh nhưng cũ”

Một số Redis Cluster client hỗ trợ chọn replica để giảm tải primary; đây không phải lúc nào cũng là đường đọc mới nhất. Replication Redis thường bất đồng bộ theo cấu hình, nên ngay sau `SET` trên primary, replica có thể chưa thấy value. Một pipeline fan-out tới các replica ở các shard khác nhau có thể nhận các revision khác nhau.

Với dữ liệu hiển thị chấp nhận eventual consistency, có thể cân nhắc replica read và đo lag. Với read-your-writes hoặc quyết định giao dịch, phải có chính sách nguồn/revision phù hợp; **đọc primary Redis** cũng không tự chứng minh DB đã commit thay đổi mới nhất nếu việc cập nhật cache chưa được lan truyền.

## 11. Batch load cache miss từ nguồn, không để N+1 tái xuất hiện

Tối ưu Redis nhưng sau đó thực hiện `repository.findById(id)` **một lần cho mỗi miss** sẽ chuyển vấn đề N+1 từ cache sang DB. Với 100 miss có chung tenant/projection, ưu tiên một hoặc vài truy vấn nguồn theo batch:

~~~sql
-- Ví dụ SQL, tham số được bind an toàn.
SELECT tenant_id, product_id, revision, title
FROM product
WHERE tenant_id = :tenant_id
  AND product_id IN (:requested_ids);
~~~

Nguồn thật còn phải áp dụng authorization/visibility, projection, trạng thái publish và transaction isolation. Một row vắng không tự động nghĩa là “không tồn tại” nếu câu truy vấn có bộ lọc quyền mà API cần phân biệt từ chối truy cập.

### 11.1. Chọn chunk cho DB độc lập với chunk Redis

Ngưỡng `MGET` là vấn đề cache; kích thước SQL `IN` là vấn đề khác. Chọn batch source dựa trên giới hạn số tham số của driver/DB, độ dài SQL, query planner, index, độ lớn response, thời gian giữ connection và khả năng bulk API upstream. Không mặc nhiên dùng `MAX_MGET_KEYS=50` cho SQL.

Nếu nguồn có bulk endpoint, nên dùng để tránh N+1. Nếu chỉ có API từng ID, cần bounded concurrency, source-specific timeout và backpressure riêng với Redis fan-out. Không trộn các ID thuộc tenant/permission scope không tương thích chỉ để tăng kích thước batch.

### 11.2. Map kết quả theo ID, không theo thứ tự row

~~~text
Input IDs:           [982, 983, 984, 982]
L1 hit:              {983 -> value983}
Redis L2 hit:        {984 -> value984}
DB request IDs:      [982]
DB result rows:      [row982]

Output phải là:      [value982, value983, value984, value982]
~~~

SQL không mặc nhiên trả row theo thứ tự `IN`. Tạo `Map<ProductKey, ProductCard>` sau khi kiểm tra tenant/ID/revision; lắp lại danh sách theo input gốc. **Dedup chỉ để tiết kiệm I/O**, không làm mất vị trí hoặc số lần lặp theo hợp đồng output.

### 11.3. Cache-fill sau DB batch

Nếu DB trả 70 trong 80 ID:

1. Xác minh 70 row đúng tenant/scope và revision; ghi cache positive theo TTL, serializer và version guard.
2. Với 10 ID không có row, **chỉ ghi NotFound** khi nguồn có thẩm quyền thật sự xác nhận vắng mặt và hợp đồng cho phép negative caching.
3. Dùng TTL âm ngắn hơn khi CREATE có thể xảy ra, và invalidation sau CREATE.
4. Nếu nguồn timeout/500, không biến 80 key thành NotFound. Trả lỗi theo từng item hoặc toàn batch theo hợp đồng.
5. Nếu cache SET lỗi nhưng đã lấy được dữ liệu nguồn đúng, có thể trả dữ liệu theo chính sách; cache chỉ là tối ưu hóa.
6. Bảo vệ stale-write race khi reader ghi revision cũ sau writer commit/invalidate.

### 11.4. Chặn dồn tải nguồn khi một shard Redis lỗi

Chiến lược ngây thơ “Redis lỗi thì đọc DB cho mọi key” có thể làm DB quá tải khi hàng nghìn batch cùng gặp lỗi một node. Cần:

~~~text
max fallback keys/request
max concurrent DB loads/service
DB batch timeout và retry budget
single-flight cho những key nóng nếu phù hợp
source bulkhead/circuit breaker/rate limit
load shedding khi nguồn gần hết capacity
~~~

Nếu không còn ngân sách nguồn, trả `UNAVAILABLE` hoặc fail batch rõ ràng; **không tự trả dữ liệu cũ** khi nghiệp vụ yêu cầu trạng thái hiện hành.

## 12. Hợp đồng kết quả khi chỉ một phần batch thành công

Không phải mọi API đều được phép trả partial. UI danh mục có thể chấp nhận một số item không tải được, nhưng một bước tính tổng hoặc chốt đơn thường cần **tập dữ liệu đầy đủ và quy tắc nhất quán tại nguồn**.

| Chế độ | Hành vi | Phù hợp khi |
| --- | --- | --- |
| **All-or-nothing** | Nếu thiếu item bắt buộc hoặc không xác minh được dữ liệu, fail toàn request | Tính toán/chuyển trạng thái đòi hỏi đầy đủ |
| **Per-item partial** | Trả FOUND/NOT_FOUND/UNAVAILABLE cho từng ID; giữ thứ tự và duplicate | Thẻ sản phẩm, đề xuất, thông tin độc lập |

### 12.1. Mẫu response có thể kiểm chứng

~~~json
{
  "items": [
    { "requestedId": 982, "status": "FOUND", "title": "Sổ tay" },
    { "requestedId": 983, "status": "NOT_FOUND" },
    { "requestedId": 984, "status": "UNAVAILABLE", "error": "CACHE_TIMEOUT" },
    { "requestedId": 982, "status": "FOUND", "title": "Sổ tay" }
  ],
  "partial": true
}
~~~

Mã HTTP (ví dụ 200 kèm trạng thái từng item hoặc mã lỗi toàn request) phải được quy định theo API. Không mặc định dùng HTTP 207 chỉ vì có partial. Với dữ liệu nhạy cảm, không lộ chi tiết “ID tồn tại nhưng bị deny”; cần kiểm tra auth và policy che giấu trạng thái trước khi tạo response.

### 12.2. Java: giữ thứ tự và phân biệt ba trạng thái

~~~java
// BatchItem.java
public record BatchItem<T>(
        long requestedId,
        State state,
        T value,
        String errorCode
) {
    public enum State { FOUND, NOT_FOUND, UNAVAILABLE }

    public static <T> BatchItem<T> found(long id, T value) {
        return new BatchItem<>(id, State.FOUND, value, null);
    }

    public static <T> BatchItem<T> missing(long id) {
        return new BatchItem<>(id, State.NOT_FOUND, null, null);
    }

    public static <T> BatchItem<T> unavailable(long id, String reason) {
        return new BatchItem<>(id, State.UNAVAILABLE, null, reason);
    }
}
~~~

~~~java
// BatchResultAssembler.java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class BatchResultAssembler {
    private BatchResultAssembler() {}

    public static <T> List<BatchItem<T>> assemble(
            List<Long> requestedIds,
            Map<Long, BatchItem<T>> resolvedById) {
        List<BatchItem<T>> ordered = new ArrayList<>();
        for (Long id : requestedIds) {
            BatchItem<T> item = resolvedById.get(id);
            if (item == null) {
                // Thiếu outcome là lỗi pipeline, không phải NotFound.
                item = BatchItem.unavailable(id, "UNRESOLVED");
            }
            ordered.add(item);
        }
        return List.copyOf(ordered);
    }
}
~~~

Ví dụ Java 17+ chỉ minh họa **bước lắp ráp**. Các kiểu public cần ở file riêng; `resolvedById` giả định đã được tạo sau khi xác thực, kiểm tra quyền và nạp giá trị từ L1/L2/nguồn. Nếu cùng ID có thể khác theo tenant, locale hoặc projection, map phải dùng **ProductKey đầy đủ**, không chỉ `Long`.

### 12.3. Ba ý nghĩa của null không được trộn

~~~text
Redis MGET nil     -> Cache Miss   (không biết dữ liệu tồn tại ở DB?)
DB xác nhận không có row -> Source NotFound
Redis/DB timeout   -> Error / Unavailable
~~~

Đừng thiết kế `Map<Key, Value?>` rồi mặc định mọi null là 404. Nên dùng các trạng thái:

~~~text
CacheResult  = Hit(value) | Miss | Error(reason)
SourceResult = Found(value) | NotFound | Error(reason)
APIResult    = Found(value) | NotFound | Unavailable(reason)
~~~

Chỉ khi nguồn xác nhận mới đi từ `Cache Miss` sang `Source NotFound`. Nếu một item có Redis error nhưng fallback DB thành công, item có thể trở thành FOUND; nếu DB cũng lỗi, đó là UNAVAILABLE. Sai schema/serializer hoặc value sai tenant không được coi là hit hợp lệ.

## 13. Một batch nhiều shard không phải snapshot nguyên tử

Giả sử API đọc hai sản phẩm từ hai node Redis, trong khi writer cập nhật nguồn:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Batch service
    participant A as Redis node A
    participant B as Redis node B
    participant D as DB primary
    U->>S: Read product 982 + 983
    S->>A: GET product 982
    A-->>S: Revision 41
    D-->>D: COMMIT update revision 42
    S->>B: GET product 983
    B-->>S: Revision 42
    S-->>U: Batch có các revision khác nhau
~~~

Một batch từ nhiều nút **không có bảo đảm ảnh chụp giao dịch chung** chỉ vì các GET chạy gần đồng thời. Ngay cả một `MGET` cùng slot được xử lý trong một lệnh trên Redis cũng không có nghĩa các value được nạp từ cùng DB transaction hoặc cùng timestamp.

### 13.1. Chọn mức nhất quán theo nghiệp vụ

- **Danh mục hiển thị:** có thể chấp nhận các card có revision khác nhau trong ngân sách stale đã công bố.
- **Danh sách theo snapshot đã publish:** có thể gắn `catalogEpoch`/snapshot ID vào key/value; chỉ trả các item cùng kỳ khi hợp đồng yêu cầu.
- **Read-your-writes:** user vừa ghi có thể cần minimum revision/commit token để không thấy bản cũ trên pod/shard khác.
- **Quyết định thanh toán, giữ kho, cấp/thu hồi quyền:** không ra quyết định từ snapshot cache xuyên shard nếu yêu cầu nhất quán mạnh; phải kiểm tra điều kiện tại nguồn có thẩm quyền và transaction phù hợp.

Nếu muốn cùng `catalogEpoch`, có thể lấy epoch tham chiếu đáng tin, chỉ dùng value thuộc epoch đó, nạp lại item mismatch và kiểm tra epoch một lần nữa. **Double-check epoch chỉ phát hiện một số race**, không tự biến đọc nhiều shard thành linearizable transaction.

### 13.2. Reader cũ có thể ghi lại value sau khi writer invalidation

~~~text
t0 Reader A miss và đọc DB revision 7
t1 Writer B COMMIT revision 8
t2 Writer B invalidate key tại Redis L2 và Caffeine L1
t3 Reader A SET revision 7 vào một Redis slot
t4 Batch GET mới trả revision 7
~~~

Đây là stale-write race, không liên quan tính đúng của hàm tính slot. Cần revision/source timestamp có ngữ nghĩa rõ trong value, invalidation sau commit với retry/outbox nếu cần, versioned key/epoch hoặc fencing, cùng TTL/hard age theo yêu cầu.

**Bẫy:** Redis `DEL` trước khi reader `SET` không ngăn stale write. Một script “chỉ SET nếu lớn hơn revision trong data key hiện có” cũng có thể thất bại khi DEL làm key trống; nếu cần bảo đảm mạnh hơn phải so với **revision fence/metadata đáng tin và không bị xóa cùng data key**.

### 13.3. L1, L2 và replica có thể lệch version

Caffeine L1 trên pod A có thể giữ revision 7 trong khi Redis L2 đã có revision 8, vì L1 hit **bỏ qua L2**. Ngược lại, L2 miss rồi loader lấy từ read replica trễ có thể lưu lại revision 7 sau khi primary đã commit 8.

Do đó với dữ liệu nhạy về độ mới, cần:

1. Định nghĩa stale window tính từ commit đến lúc các đường đọc thuộc phạm vi không còn trả bản cũ.
2. Bảo vệ L1 bằng hard TTL, invalidation đa pod hoặc revision check phù hợp.
3. Xác định Redis primary/replica read preference, lag và nguồn loader.
4. Không coi TTL mới bắt đầu sau một lần fetch từ replica là bằng chứng snapshot đã mới.
5. Đo revision gap/commit-to-visible và thực hiện fault test trên nhiều pod, không chỉ Redis hit rate.

### 13.4. Negative cache trong batch cũng có stale window

Batch DB trả thiếu ID 982, service cache NotFound TTL 60 giây. Hai giây sau đối tượng được tạo và COMMIT; reader có thể tiếp tục nhận NotFound. Với nghiệp vụ read-after-create, phải invalidation negative entry, route nguồn phù hợp hoặc dùng revision token. Nếu negative cache xuất phát từ replica chưa bắt kịp, trạng thái NotFound thậm chí **sai ngay lúc được ghi**.

Không dùng 403/deny của một caller thành NotFound chung. Key/result âm phải đúng tenant và visibility scope; không trả nhầm lỗi Redis timeout thành negative cache chỉ vì batch thiếu một phần.

## 14. Chống cache stampede khi nhiều nút cùng miss

Batch GET có thể giảm số network round trips nhưng **không tự giảm nạp trùng từ DB**. Khi Redis Cluster vừa restart hoặc key hot hết TTL đồng loạt, 100 pod có thể cùng tạo batch load cho cùng nhóm ID.

~~~mermaid
flowchart LR
    A["N pod cùng miss hot keys"] --> B["Redis scatter-gather miss"]
    B --> C["N batch DB queries trùng dữ liệu"]
    C --> D["DB pool/CPU tăng đỉnh"]
    D --> E["Source chậm -> thêm request cùng miss"]
~~~

Các cơ chế bổ sung:

- **Local single-flight theo key:** Caffeine `Cache.get(key, loader)` hoặc registry `CompletableFuture` giúp gộp một key trong cùng JVM. Không mặc định một source batch chứa nhiều ID đã được coalesce khi mỗi pod tạo danh sách khác nhau.
- **Điều phối toàn cụm có chọn lọc:** Redis lease/lock cho hot key nếu thực sự cần, kèm token-safe unlock, lease expiry, retry và revision fence; không hứa exactly-once.
- **DB bulk query + chunk** tránh N+1 ngay trong mỗi pod.
- **Rate limit và bounded concurrency** cho tổng số source batches khi nhiều key khác nhau cùng miss.
- **TTL jitter** tránh nhiều key hết hạn cùng giây; không ngăn nhiều request cùng một key miss.
- **Warmup chọn lọc** sau cold start/resharding, đặt ngân sách nguồn trước khi nạp.
- **Refresh ahead** cho hot keys nếu dữ liệu được phép và nguồn đủ tải; không làm mới nền vô hạn.

### 14.1. Batch coalescing khó hơn per-key coalescing

Giả sử request A cần `[1,2,3]` và B cần `[2,3,4]`. Nếu registry single-flight dùng **toàn danh sách làm key**, hai flight khác nhau vẫn cùng nạp 2 và 3. Muốn tránh trùng hiệu quả cần coalescing theo **từng key**, hoặc một tầng thu gom miss trong khoảng thời gian ngắn rồi gửi bulk source call.

Điều này tạo trade-off:

- Gom theo key giảm duplicate nhưng có thể phát sinh nhiều loader nhỏ.
- Gom thành micro-batch giảm số call nguồn nhưng tăng thời gian chờ và độ phức tạp routing.
- Giới hạn tổng work bằng semaphore/bulkhead và deadline để không giữ vô hạn request.

Không tự thực hiện micro-batching với một hàng đợi không giới hạn; nếu client hủy request, không được hủy shared load của các requester khác mà không có chính sách sở hữu rõ.

### 14.2. Cache admission và dung lượng ảnh hưởng batch hit

Một request 120 ID có thể tải 120 value lớn vào cache dù phần lớn ID chỉ được hỏi một lần. Điều này gây **cache pollution** và capacity eviction các key nóng. Thiết kế cần đo:

- Số unique keys/batch và tỷ lệ reuse của từng loại key.
- Kích thước value p50/p95/p99 và tổng bytes của một batch.
- Caffeine `maximumSize`/`maximumWeight`, Redis `maxmemory` và eviction policy.
- TTL dương/âm, version namespace và số entry old epoch chưa dọn.

Không tăng TTL hoặc ép tất cả key cùng slot chỉ để cải thiện một batch hit rate mà làm memory/hotspot mất cân bằng.

## 15. Spring Cache và Caffeine L1 trong API batch

Spring Cache giúp khai báo hoặc điều khiển cache qua `CacheManager`, nhưng không tự thiết kế chiến lược scatter–gather nhiều hash slot. Hai cách sau dễ bị nhầm:

### 15.1. Nhiều lời gọi @Cacheable riêng lẻ không phải Redis bulk read

~~~java
// ProductCardService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class ProductCardService {
    private final ProductRepository repository;

    public ProductCardService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogCards",
        key = "#p0 + ':' + #p1",
        sync = true
    )
    public ProductCard findOne(long tenantId, long productId) {
        return repository.loadCard(tenantId, productId);
    }
}
~~~

Nếu một controller chạy vòng lặp 120 lần gọi `productCardService.findOne(...)` qua proxy, đó là **120 cache lookups đơn lẻ** (có thể hit hoặc miss), không tự thành một lệnh `MGET` hay một bulk SQL query. `sync=true` có thể giảm loader trùng **trong phạm vi provider hỗ trợ**, không tự giải quyết Redis Cluster multi-slot hoặc snapshot consistency.

Không tối ưu batch bằng cách chỉ bọc method nhận `List<Long>` trong một `@Cacheable` rồi dùng toàn danh sách làm key:

~~~text
cacheKey([982,983]) khác cacheKey([983,982])
cacheKey([982,983,984]) khác cacheKey([982,983])
~~~

Một cache của **toàn response list** có thể phù hợp khi danh sách là thực thể nghiệp vụ ổn định, có version rõ và được tái sử dụng; nhưng với danh sách ID tùy ý do caller gửi, nó thường gây nổ số tổ hợp, cache pollution và invalidation khó. Nên ưu tiên cache theo item/nhóm có identity ổn định, còn batch API thực hiện dedup + scatter–gather.

### 15.2. Dùng CacheManager để tra L1 trước khi phân nhóm L2

~~~java
// L1CardLookup.java - đoạn tích hợp với Spring Cache.
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

public final class L1CardLookup {
    private final Cache l1;

    public L1CardLookup(CacheManager cacheManager) {
        this.l1 = cacheManager.getCache("localCatalogCards");
        if (l1 == null) {
            throw new IllegalStateException("Missing local cache");
        }
    }

    public ProductCard getIfPresent(String key) {
        return l1.get(key, ProductCard.class);
    }

    public void put(String key, ProductCard card) {
        l1.put(key, card);
    }

    public void invalidate(String key) {
        l1.evict(key);
    }
}
~~~

Ở ví dụ này `localCatalogCards` phải được cấu hình là **Caffeine cache của JVM**, không mặc nhiên là Redis cache chỉ vì tên. Cấu hình TTL, maximum size/weight, `recordStats()` và serializer (nếu có) ở provider tương ứng.

**Đừng dùng `getIfPresent` như bằng chứng value còn đủ mới**: Caffeine có thể giữ revision cũ khi Redis L2 đã cập nhật. Nếu cần, value phải chứa revision/observedAt, L1 áp hard TTL hoặc nhận invalidation/version check đúng phạm vi.

### 15.3. Kết hợp rõ ràng giữa Caffeine và Redis Cluster

Một service batch thường cần các thành phần:

~~~text
CatalogBatchService
  ├── Auth/KeyBuilder/KeySchema
  ├── Caffeine L1 cache, TTL, revision check
  ├── RedisSlotBatchReader (MGET per same slot)
  ├── RedisClusterClient (topology/redirect/command timeout)
  ├── ProductRepository.bulkLoad(tenant, ids)
  ├── CacheFillWriter (TTL, serializer, fence, negative policy)
  └── Metrics/Deadline/RateLimit/ResultAssembler
~~~

Không nên đưa toàn bộ logic vào `@Cacheable` rồi mong Spring tự route, tách slot, xử lý partial error và merge danh sách theo input. Spring Cache abstraction vẫn hữu ích ở L1 và các đơn vị cache ổn định; orchestration batch thường cần **code tường minh** ở application service.

**Cẩn thận self-invocation:** Trong chế độ Spring proxy caching, method trong cùng bean gọi một method có `@Cacheable` của chính bean thường không đi qua proxy. Nếu muốn dùng per-item annotation, lời gọi phải qua proxy/bean phù hợp và được kiểm thử. Tuy nhiên lựa chọn này vẫn không tự biến N lần gọi thành MGET.

### 15.4. Cấu hình hai tầng cần phân tách trách nhiệm

| Chính sách | Caffeine L1 | Redis L2 |
| --- | --- | --- |
| Vòng đời | Expire-after-write/access, maximum size/weight | TTL theo key/cache name, maxmemory policy |
| Cấp phát | Heap/RAM của từng JVM | Bộ nhớ Redis Cluster, key phân bố theo slot |
| Invalidation | Mỗi pod riêng, cần event/epoch | Redis DEL/SET ở slot của key |
| Thống kê | Caffeine stats/removal cause | Redis INFO stats/memory, command latency |
| Consistency | Có thể stale dù L2 mới | Có thể stale so với DB, nhất là outbox/replica |
| Bulk API | Có thể lặp local `getIfPresent` nhanh cho unique keys | MGET cùng slot, GET pipeline hoặc client scatter–gather |

L1 quá lớn làm RAM nhân theo số pod; Redis quá nhỏ dẫn đến eviction và source load. L1 TTL quá dài có thể làm invalidation L2 không có tác dụng đối với người dùng. Cần đo hai tầng riêng, không cộng hit rate phần trăm của chúng vì mẫu số khác nhau.

## 16. Đo hiệu quả batch read theo nút và theo giai đoạn

Dashboard cần trả lời: **batch có thực sự giảm số lần đọc Redis/DB và latency**, hay chỉ làm fan-out lớn hơn, tải node mất cân bằng và tăng p99?

| Nhóm | Metrics cần đo | Câu hỏi |
| --- | --- | --- |
| Input | Requested IDs, unique IDs, duplicate ratio, batch size p50/p95/p99 | Có nhiều duplicate hay batch quá lớn không? |
| Key distribution | Unique slots/batch, unique nodes/batch, keys/slot, hot buckets | Key locality có ích không, có tạo hot slot không? |
| Redis commands | GET vs MGET count, keys/MGET, pipeline depth, network bytes | Có giảm round trips nhưng tăng payload bất thường không? |
| Router | MOVED/ASK, topology refresh, redirect retry, TRYAGAIN, per-node errors | Resharding/failover đang làm batch thất bại ra sao? |
| Latency | L1 read, Redis scatter–gather, DB bulk, merge/serialize, API p95/p99 | Bước nào chiếm tail latency? |
| Hit/miss | L1 hit keys, L2 hit keys, L2 miss keys, negative hit keys | Phần yêu cầu nào thực sự không đi nguồn? |
| Source | DB batch calls, rows/request, source QPS/CPU/pool, timeouts | Batch fallback có xóa N+1 thực sự không? |
| Partial failure | Unavailable items, fallback source count, rejected chunks | Một node chậm gây lỗi toàn API hay có degraded mode? |
| Memory | Used bytes/entry count, value size p99, expired/evicted keys | Cache có bị pollution/capacity churn không? |
| Correctness | Cross-tenant errors, stale revision gap, invalidation lag | Bản được trả có đúng scope và đủ mới không? |
| Đồng thời | DB concurrent batch loads, duplicate loaders, queue time, rejected tasks | Retry/cold start có làm source quá tải không? |

### 16.1. Công thức mẫu với mẫu số rõ

~~~text
unique_ratio      = unique_keys / requested_items
L1_hit_ratio      = L1_hit_keys / unique_keys
L2_hit_ratio      = L2_hit_keys / keys_sent_to_L2
source_key_ratio  = keys_loaded_from_source / unique_keys
partial_error_rate= batches_with_unavailable_items / total_batches
~~~

Ví dụ một batch 120 ID chứa 20 lượt trùng → có 100 key unique. Trong 100 key đó, 40 hit L1; 60 key hỏi Redis L2. Nếu 30 hit L2 và 30 miss L2 thì có 30 key cần nguồn:

~~~text
L1 hit ratio theo unique key   = 40 / 100 = 40%
L2 hit ratio theo lượt hỏi L2 = 30 / 60  = 50%
Tỷ lệ tránh đọc nguồn         = 70 / 100 = 70%
Số key nguồn cần xử lý         = 30 (có thể gộp 1-vài bulk query)
Số item đầu ra                 = 120 (giữ duplicate)
~~~

Trong thực tế, cache error, negative hit, refresh nền, source coalescing và bypass làm mẫu số phức tạp hơn. Không cộng `40% + 50% = 90%` để báo hit rate toàn tuyến.

### 16.2. Round trips không đồng nhất với số key

Nếu 60 key L2 thuộc 20 slot, số `MGET` theo slot có thể khoảng 20 (trước khi chunk) thay vì 60 `GET` đơn lẻ. Nhưng nếu 60 key thuộc 60 slot, MGET theo slot vẫn là 60 lệnh. Khi ấy **pipeline GET theo node** hoặc cluster-aware fan-out có thể giảm latency mạng dù không giảm số lệnh.

Thống kê **số command**, **số network round trip**, **bytes**, **số node** và **độ trễ** riêng. Một số client có thể dùng nhiều kết nối/retry ẩn, nên cần tracing hoặc metrics ở client để đo đúng thay vì chỉ nhìn API-level method call count.

### 16.3. Chi phí p99 của scatter–gather

Khi batch phải đợi tất cả nhóm, shard chậm nhất chi phối tail latency. Nếu một slot/node thường chậm vì hot key hoặc GC/Redis failover, p99 của toàn batch có thể xấu dù phần lớn nhóm rất nhanh. Dùng waterfall tracing theo stage và shard group có nhãn hữu hạn, chứ không gắn raw key/tenant ID lên metric label.

### 16.4. Tránh metric cardinality và lộ thông tin

Không đưa danh sách ID, nội dung key, PII hoặc token vào nhãn Prometheus/Micrometer. Nên dùng `cache_name`, `stage=L1/L2/source`, `command=GET/MGET`, `outcome=hit/miss/error`, `bucket_size_band` và tên nhóm lỗi. Với điều tra một key nóng, dùng tracing có sampling, hash/ẩn danh và quyền truy cập kiểm soát.

## 17. Kiểm thử từ đơn vị slot tới failover cả cụm

Một test với Redis standalone không thể chứng minh code batch chạy đúng trên Redis Cluster nhiều node. Ít nhất nên có môi trường thử **thật sự có nhiều hash slot trên nhiều primary**, cùng cấu hình Redis client tương tự production.

| Bài test | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **Cùng hash tag** | Hai key `{tenant:42:bucket:03}` với ID khác nhau | Hàm tính slot/`CLUSTER KEYSLOT` giống nhau; MGET cùng slot hợp lệ |
| **Khác hash tag** | Hai key thuộc slot thực khác nhau | Không gửi một MGET server-side xuyên slot; router tách đúng |
| **Khác slot trên cùng node** | Chọn hai slot hiện cùng primary | Vẫn không ghép thành MGET nếu slot khác |
| **Trùng ID trong input** | Input `[982, 983, 982]` | Chỉ 2 key unique tra; trả 3 vị trí đúng thứ tự |
| **Input rỗng** | Batch 0 item | Không gọi Redis/DB; trả kết quả hợp đồng cho danh sách rỗng |
| **Batch vượt max size** | 20.000 ID khi giới hạn API 200 | Từ chối/split theo chính sách trước khi tạo hàng nghìn task |
| **Nhiều locale/tenant** | Cùng ID nhưng scope khác | Không trộn key/value/permission khi dedup hoặc nhóm slot |
| **Redis nil xen kẽ value** | MGET trả `[v1,null,v3]` | Chỉ vị trí giữa là miss, không làm lệch mapping |
| **Key chứa payload lỗi schema** | Redis trả chuỗi/bytes không deserialize được | Không trả value sai; phân loại lỗi và sửa cache phù hợp |
| **DB trả row sai thứ tự** | Input `[3,1,2]`, source trả `[1,2,3]` | Ghép bằng key và giữ thứ tự caller |
| **DB thiếu một row** | Nguồn trả 9 trong 10 ID | NotFound chỉ khi nguồn xác nhận, không nhầm Redis error |
| **MGET của một chunk timeout** | Cho một nhóm lỗi, nhóm còn lại thành công | Lỗi gắn đúng key; partial hoặc fail toàn batch đúng API |
| **Source fallback quá tải** | Redis node lỗi, nhiều concurrent batches | Bulkhead/source budget hoạt động, không dội 100% traffic vào DB |
| **Bounded executor bị đầy** | Tạo nhiều batch và queue max | Rejection có kiểm soát, không giữ thread/memory vô hạn |
| **Một node chậm** | Tăng latency node A, B/C bình thường | Deadline toàn batch và p99 đúng, không treo theo node chậm |
| **MOVED khi topology đổi** | Di chuyển slot trong lúc đọc | Client cập nhật topology/retry trong ngân sách |
| **ASK khi migrate** | Migration đang diễn ra | Redirect tạm và ASKING đúng; không pin mapping sai |
| **Failover primary** | Node chịu trách nhiệm slot đổi | Không trộn error với miss; có degraded mode/khôi phục |
| **Đọc replica lag** | Primary đã cập nhật, replica chậm | Đường cần freshness mạnh không lấy bản cũ làm mới |
| **Reader SET sau writer DEL** | Barrier tạo stale-write race | Version/fence hoặc stale budget đúng hợp đồng |
| **L1 A stale, L2 fresh** | Pod A L1 rev 7, Redis rev 8 | Invalidation/version check/hard TTL xử lý đúng |
| **Batch hot keys hết TTL cùng lúc** | Gửi nhiều batch đồng thời | Single-flight/source concurrency ngăn stampede |
| **Hot bucket** | Nhiều request cùng hash tag cố định | Phát hiện skew và không làm một Redis primary quá tải |
| **Cold start nhiều pod** | Restart nhiều L1 hoặc L2 cache trong test | Warmup và source load không vượt ngân sách |
| **Redis maxmemory eviction** | Key bị eviction trước TTL | Xử lý miss đúng, không giả lỗi hay stale cache |
| **Negative cache sau CREATE** | Cache NotFound rồi DB COMMIT CREATE | Không giấu đối tượng mới vượt hợp đồng độ mới |
| **Client hủy request** | Hủy batch trong lúc các node vẫn xử lý | Release local resources, không tạo retry storm hoặc phá shared flight |

### 17.1. Bài kiểm chứng CROSSSLOT

Một kiểm thử tích hợp nên tính slot trên byte key thực:

~~~text
keyA = "card:v3:{tenant:42:bucket:03}:id:982"
keyB = "card:v3:{tenant:42:bucket:03}:id:1099"
keyC = "card:v3:{tenant:42:bucket:07}:id:983"

assert slot(keyA) == slot(keyB)
// Nếu slot(keyA) != slot(keyC):
//     không đưa keyA và keyC vào MGET đơn của cluster server.
//     kiểm tra router trả đúng hai nhóm.
~~~

Vì có thể xảy ra hash collision giữa hai tag khác nhau, test **không nên mặc định** slot A và C luôn khác chỉ vì tag khác; chọn key đã được xác minh slot khác hoặc tính slot để đưa ra nhánh test.

### 17.2. Barrier test cho race sau cache-fill

~~~text
Reader R:
  Redis miss
  DB SELECT -> revision 41
  [tạm chặn trước Redis SET]

Writer W:
  DB COMMIT revision 42
  invalidate Redis + thông báo các L1

Reader R:
  tiếp tục SET revision 41

Reader C:
  GET qua L1/L2
  xác minh contract về version/staleness
~~~

Nếu chỉ kiểm thử tuần tự, race có thể không xuất hiện. Test có barrier giúp điều tra giao thức revision guard/tombstone hoặc kiểm tra rằng TTL giới hạn stale theo hợp đồng. Nếu nghiệp vụ yêu cầu dữ liệu mới tuyệt đối tại điểm quyết định, phải test transaction/conditional update ở nguồn, không chỉ cache.

### 17.3. Đánh giá hiệu năng với workload đại diện

Chạy ít nhất ba dạng tải:

1. **Batch nhiều key cùng slot:** có lợi cho MGET; đo giảm round trips và hotspot.
2. **Batch nhiều key rải nhiều slot/nút:** kiểm tra scatter–gather/pipeline, tail latency và connection pool.
3. **Cache cold + key hot lặp lại:** kiểm tra DB bulk load, duplicate loader, TTL, retries, negative cache và giới hạn source.

So sánh baseline (`GET` tuần tự) với các lựa chọn trên **cùng tập key, số pod, tỷ lệ hit/miss và phân bố value size**. Đo latency p95/p99, network bytes, Redis/DB QPS, peak memory, tỷ lệ lỗi và stale violations. Không dùng traffic flood thật trên production hay dữ liệu người dùng để tạo lỗi thử nghiệm.

## 18. Tình huống thực hành và gợi ý giải

### A. 120 key phân trên 75 slot, một lệnh MGET bị CROSSSLOT

Một developer gom 120 key sản phẩm vào `StringRedisTemplate.opsForValue().multiGet(keys)`. Trên Redis standalone, bài test qua; trên Redis Cluster, code bị lỗi `CROSSSLOT`.

**Phân tích:** Các key thuộc nhiều hash slot. Test standalone không kiểm tra ràng buộc Redis Cluster. Trước hết xác minh thư viện/client có hỗ trợ scatter–gather cho cluster không. Nếu không, nhóm theo slot và gửi `MGET` mỗi slot, hoặc dùng cluster-aware pipeline GET/routing theo node. Không gom tất cả key vào một hash tag toàn hệ thống chỉ để né lỗi vì có thể tạo hot slot.

### B. Tất cả sản phẩm của tenant lớn dùng chung một hash tag

Để tối ưu MGET, nhóm đặt mọi key thành:

~~~text
card:{tenant:42}:product:982
card:{tenant:42}:product:983
card:{tenant:42}:product:984
~~~

API nhanh hơn trong thử nghiệm ít tải, nhưng production có một tenant chiếm phần lớn QPS và một Redis primary nóng liên tục.

**Phân tích:** Mọi key cùng tag rơi vào **một slot**, nên không phân tán tải theo product. Cân nhắc chia nhiều bucket ổn định cho tenant hoặc không co-locate toàn bộ. Đánh giá số key/slot, latency/node, kích thước batch, chunk và chi phí scatter–gather trên workload thực.

### C. MGET trả ba phần tử nhưng ứng dụng gán sai ID

Input là `[982, 983, 982]`; service dedup thành `[982,983]`, Redis trả value theo thứ tự hai key. Sau đó service gán trực tiếp danh sách hai value vào ba vị trí của caller.

**Phân tích:** Dedup để tránh I/O không được làm mất mapping tới vị trí gốc. Dựng `Map<FullCacheKey, TypedResult>` cho từng key unique, rồi lặp input gốc để ghép output, giữ duplicate nếu hợp đồng yêu cầu. Không dựa vào thứ tự row của DB hay thứ tự Map không được bảo đảm.

### D. Một Redis node timeout, API báo 404 cho 30 sản phẩm

Batch có 100 item, 70 item thành công ở hai node; node thứ ba timeout cho 30 key. Service biến `null`/exception thành NotFound rồi ghi negative cache.

**Phân tích:** Timeout là **không xác định**, không phải nguồn xác nhận thiếu dữ liệu. Giữ 70 item hợp lệ; 30 item cần fallback nguồn với ngân sách hoặc trả UNAVAILABLE/fail toàn request theo hợp đồng. Không negative-cache lỗi kết nối. Đo lỗi theo node, shard/chunk và hoạt động retry.

### E. Redis resharding làm p99 tăng đột ngột

Trong lúc chuyển slot giữa primary, số `MOVED`/`ASK` và retry tăng. Một số request xử lý chậm, trong khi API log chỉ ghi “cache miss”.

**Phân tích:** Redirect là sự kiện routing, không phải miss. Cần cluster-aware driver có topology refresh, xử lý ASK, retry budget và deadline. Gắn metrics riêng cho redirect, topology refresh, command timeout, per-node latency; xem pipeline có đang gửi lệnh qua kết nối/node cũ không.

### F. Nhóm Redis xong nhưng DB vẫn nhận 100 SELECT cho 100 miss

Ứng dụng dùng một MGET cùng slot, nhận 100 nil, sau đó gọi repository `findById` 100 lần tuần tự.

**Phân tích:** Đã tối ưu bước cache nhưng chưa giải quyết N+1 nguồn. Dùng source bulk query/chunk, map theo key, giữ authorization và phân biệt NotFound với lỗi nguồn. Giới hạn concurrency khi cache lạnh; với nhiều request cùng key, dùng single-flight theo key hoặc micro-batch.

### G. Batch đọc giá trên hai shard trong lúc chốt đơn

API lấy giá product A và product B từ hai Redis node, giữa hai GET có một giao dịch DB cập nhật bảng giá. API dùng kết quả vừa ghép để chốt tiền.

**Phân tích:** Hai GET không tạo một snapshot transaction chung. Nếu chốt giá cần nhất quán, dùng snapshot/version nguồn hoặc tính/kiểm tra số tiền tại nguồn ở bước commit với transaction/conditional update phù hợp. Có thể vẫn dùng Redis batch để **hiển thị trước**, không dùng làm bằng chứng giao dịch.

### H. Cache cold start làm DB quá tải dù đã pipeline Redis

Sau deploy, L1 Caffeine của 30 pod đều rỗng; Redis L2 cũng bị xóa. Nhiều request cần cùng nhóm ID, mỗi pod bulk load DB hàng loạt.

**Phân tích:** Pipeline/`MGET` không giúp khi mọi key đều miss. Cần warmup chọn lọc, TTL jitter, single-flight, giới hạn số DB batch đồng thời, fallback có deadline và chống retry storm. Đo source QPS/connection pool, cache fill speed và p99 trong giai đoạn phục hồi.

### I. Đọc Redis replica trả giá trị cũ rồi cache lại L1

Primary Redis đã nhận revision 42, replica còn revision 41. L2 bulk read được route tới replica, sau đó Caffeine L1 lưu revision 41 với TTL mới 10 phút.

**Phân tích:** Read preference có thể làm tăng stale age; TTL mới không chứng minh nguồn vừa đọc đủ mới. Gắn revision và sourceObservedAt có ngữ nghĩa đúng, kiểm tra freshness requirement, route primary/DB khi cần, invalidation L1 và giới hạn stale theo hợp đồng.

### J. Thêm nhiều bucket làm Redis QPS tăng, không giảm p99

Đội thay một hash tag/tenant thành 128 bucket. Batch 120 sản phẩm trước đó thường rơi vào vài nhóm, nay rải tới nhiều slot; throughput cụm cân bằng hơn nhưng mỗi batch cần nhiều lệnh và latency đuôi tăng.

**Phân tích:** Đây là trade-off thật giữa **locality và load balancing**. Không có số bucket thần kỳ. Đo slot fan-out, per-node QPS, hot slots, p99 batch và network bytes. Có thể giảm số bucket, co-locate theo thao tác phổ biến hoặc dùng pipeline GET theo node; kiểm tra không tạo lại hotspot.

## 19. Checklist thiết kế đọc hàng loạt phân tán

- [ ] Đã xác định batch API là **all-or-nothing** hay **per-item partial**, giữ thứ tự ID và duplicate theo hợp đồng.
- [ ] Validate giới hạn số ID, độ dài tham số, tenant/locale/projection và authorization **trước** khi truy cập cache.
- [ ] Deduplicate theo key đầy đủ, giữ mapping trở lại vị trí caller và không cache dữ liệu chéo tenant.
- [ ] Đã phân biệt Redis **hash slot** với **node vật lý**; key cùng node nhưng khác slot không tự được phép MGET cùng lệnh.
- [ ] `MGET` chỉ dùng cho key cùng slot hoặc dựa trên **khả năng scatter–gather của client đã được kiểm chứng**.
- [ ] Nếu dùng hash tag, đã đánh giá hot slot, số bucket, định dạng key và kế hoạch migration khi đổi bucket/key version.
- [ ] Có bounded chunk size, bounded parallelism, deadline toàn batch và connection/queue budget.
- [ ] Có xử lý đúng `MOVED`/`ASK`/failover/resharding, retry hữu hạn và làm mới topology; không coi redirect là miss.
- [ ] Xử lý Redis nil là **cache miss**, Redis timeout/error là **unknown/error**, nguồn xác nhận không có mới là NotFound.
- [ ] Cache value được kiểm tra serializer/schema, scope, tenant và revision/TTL trước khi trả hit.
- [ ] Đọc L1 trước, chỉ gửi key còn thiếu đến Redis L2 và không nhầm hit rate của hai tầng.
- [ ] Dùng bulk source query hoặc batch API cho các miss; DB result được map theo ID, không theo thứ tự row.
- [ ] Không biến source 500/timeout, deny 403 hoặc replica lag thành negative cache.
- [ ] Có giới hạn fallback nguồn để một shard Redis lỗi không gây cache stampede hay làm cạn DB pool.
- [ ] Đã xác định hợp đồng độ mới: cache nhiều shard không tự là snapshot nguyên tử, L1 có thể stale dù L2 mới.
- [ ] Đã tính invalidation sau commit, stale-write race, versioned key/fence và read-your-writes ở đường yêu cầu.
- [ ] Có cơ chế cho hot-key miss đồng thời: single-flight, TTL jitter, refresh/warmup và bulkhead phù hợp.
- [ ] Đã đo unique keys/batch, slot/node fan-out, keys/MGET, round trips, Redis metadata QPS, DB QPS, p95/p99 và errors.
- [ ] Đã thử nghiệm trên Redis Cluster nhiều primary, không chỉ Redis standalone; bao gồm CROSSSLOT, MOVED, ASK, timeout và partial.
- [ ] Đã chạy canary/benchmark tải đại diện và có rollback khi hotspot, p99, lỗi hoặc độ cũ vượt ngân sách.

**Ghi nhớ:** **Đọc nhiều key ở Redis Cluster không đồng nghĩa một MGET xuyên toàn cụm**. Cần hiểu slot, nhóm đúng nơi chứa key, chọn MGET/pipeline/scatter–gather theo khả năng thực của client, giới hạn fan-out và lắp kết quả theo key gốc. Khi cache miss, batch load tại nguồn; khi một node lỗi, giữ nguyên sự khác nhau giữa “không có dữ liệu” và “chưa lấy được dữ liệu”. Thiết kế tốt vừa giảm round trip và DB QPS, vừa tránh hot slot, cache stampede và dữ liệu sai trong một hệ thống nhiều tầng, nhiều nút.
