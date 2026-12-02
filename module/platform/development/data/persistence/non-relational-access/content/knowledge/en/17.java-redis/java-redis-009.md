# Đọc nhiều khóa, duyệt bằng SCAN và tránh lệnh quét gây gián đoạn

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — tìm hiểu cách ứng dụng Java đọc/ghi các hệ NoSQL dạng document, key-value, wide-column và graph, từ MongoDB, Redis tới Cassandra và Neo4j; xem xét driver, tính nhất quán, khả năng mở rộng và xử lý lỗi.  
> **Chương:** Java và Redis. Bài này tập trung vào **đọc dữ liệu của nhiều Redis key**, lựa chọn `GET`/`MGET`/pipeline, **duyệt keyspace bằng cursor `SCAN`** và bảo vệ latency của Redis bằng cách tránh `KEYS` hoặc các lệnh quét khối lượng lớn trên đường nóng.

Một màn hình quản trị yêu cầu “liệt kê toàn bộ session còn hoạt động của tenant A”. Cách làm tưởng nhanh là Java gọi `KEYS session:tenant-a:*` rồi `GET` từng key. Trên môi trường kiểm thử có vài trăm key, API hoạt động tốt. Khi Redis có vài chục triệu key, `KEYS` có thể chiếm tài nguyên thực thi server trong thời gian dài, làm tăng độ trễ các request khác. Nếu mỗi key còn được `GET` bằng một round trip riêng, độ trễ tổng tiếp tục tăng.

Giải pháp **không chỉ** thay `KEYS` bằng `SCAN`: cần phân biệt **đã biết danh sách key** với **phải khám phá key**, cách đọc giá trị theo batch, ý nghĩa cursor, dữ liệu hết hạn hoặc đổi trong lúc duyệt, topology Redis Cluster, giới hạn bộ nhớ, deadline và tiêu chí kết thúc công việc. Đôi khi đáp án tốt hơn cả `SCAN` là **không quét Redis trong request API**, mà duy trì một chỉ mục nghiệp vụ riêng.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Phân biệt `GET`, `MGET`, pipelining và `SCAN`: **đọc các key đã biết** khác với **liệt kê các key chưa biết**.
2. Giải thích vì sao `KEYS pattern`, `HGETALL`, `SMEMBERS`, trả về tập cực lớn hoặc `SCAN COUNT` quá cao có thể gây gián đoạn.
3. Viết Java bằng Lettuce hoặc Spring Data Redis để đọc nhiều value, phân lô và duyệt `SCAN` với cursor đến đúng điều kiện kết thúc.
4. Hiểu `MATCH`, `COUNT`, `TYPE`; vì sao một lần `SCAN` có thể trả **0 key** nhưng cursor vẫn chưa kết thúc, hoặc trả key trùng.
5. Xử lý key hết hạn, bị đổi/xóa/tạo trong lúc quét, dữ liệu không tạo snapshot nhất quán, retry và nguy cơ lặp thao tác.
6. Phân biệt `SCAN` trên một Redis server với việc **phủ hết các primary/shard** trong Redis Cluster.
7. Thiết kế giới hạn tốc độ, concurrency, timeout, backpressure, metrics và phương án dừng/resume có trạng thái rõ.
8. Chọn truy vấn theo danh sách ID, chỉ mục Set/Sorted Set, hệ lưu trữ nguồn sự thật hoặc job nền khi `SCAN` không phù hợp với hợp đồng API.

## 2. Tư duy đúng: “đọc nhiều khóa” có hai bài toán

### 2.1. Trường hợp A: đã biết các key cần đọc

Ví dụ API nhận ba ID giỏ hàng đã được phân quyền:

```text
cart:tenant-a:41
cart:tenant-a:42
cart:tenant-a:43
```

Ứng dụng chỉ cần đọc giá trị tương ứng. Đây là bài toán **multi-key read**, nên cân nhắc:

- `GET` từng key nếu số lượng ít và không quan trọng độ trễ.
- `MGET` khi tất cả key là Redis String và topology hỗ trợ thao tác nhiều key.
- Pipeline/async batching khi cần gửi nhiều lệnh độc lập, xử lý nhiều kiểu dữ liệu, hoặc backend driver hỗ trợ chia theo slot.

**Không gọi `SCAN` chỉ để tìm ba key đã biết.** Khám phá keyspace là công việc khác, có tổng chi phí phụ thuộc số key trong Redis.

### 2.2. Trường hợp B: chưa biết các key phù hợp

Ví dụ “liệt kê mọi key có tên bắt đầu bằng `session:tenant-a:`”. Nếu không có danh mục session tại nguồn sự thật, ứng dụng phải khám phá keyspace. `SCAN` là công cụ duyệt tăng dần, nhưng:

- Vẫn cần xem xét toàn bộ hoặc phần đáng kể keyspace của node trong một vòng duyệt.
- `MATCH` là lọc mẫu trên các khóa được duyệt, **không phải** một index truy cập trực tiếp tới các key mang prefix đó.
- Không có snapshot: key mới tạo, hết hạn và xóa giữa lúc quét có semantics giới hạn.
- Không tự phân trang nghiệp vụ ổn định theo `createdAt` hoặc theo user.

Vì vậy `SCAN` thường hợp lý cho **vận hành, migration, thống kê gần đúng, dọn dẹp theo batch có kiểm soát**, không mặc nhiên phù hợp API “tìm session mới nhất trong 50 ms”.

### 2.3. Ma trận nhanh

| Nhu cầu | Công cụ ứng viên | Vì sao |
| --- | --- | --- |
| Đọc một key String | `GET` | Một truy cập xác định |
| Đọc 20 String keys đã biết | `MGET` hoặc async batch | Giảm round trip, kiểm tra slot/size |
| Đọc 20 Hash keys đã biết | Pipeline nhiều `HGET`/`HMGET` | `MGET` không đọc Hash |
| Tìm mọi key theo namespace | `SCAN MATCH` trên node/shards cần thiết | Tránh một lệnh quét toàn keyspace kiểu `KEYS` |
| Duyệt các field trong một Hash rất lớn | `HSCAN` | Không lấy toàn bộ Hash một lần |
| Duyệt phần tử của một Set lớn | `SSCAN` | Duyệt incremental |
| Duyệt member-score của Sorted Set lớn | `ZSCAN` | Duyệt incremental, không bảo đảm sort theo score |
| Liệt kê 20 session mới nhất theo thời gian | Sorted Set hoặc nguồn sự thật có index | `SCAN` không sắp xếp business time |
| Xóa key theo namespace | Job `SCAN` + thao tác xóa có giới hạn, tốt hơn là thiết kế TTL | Có kiểm soát phạm vi và tải |
| Duyệt dữ liệu Redis Cluster | Kế hoạch trên từng primary/shard | Không có một global cursor mặc định |

## 3. Đặc điểm thực thi Redis: một lệnh lớn có thể làm chậm lệnh nhỏ

Redis xử lý mỗi command trên server theo cơ chế thực thi chủ yếu tuần tự trên event loop cho thao tác keyspace; các phiên bản có thể dùng I/O threads hoặc công việc nền cho một số chức năng. Điều này không biến `KEYS *` thành truy vấn không ảnh hưởng đến latency.

Xét:

```redis
KEYS session:tenant-a:*
```

`KEYS` kiểm tra keyspace và tạo kết quả chứa toàn bộ key khớp. Trên dữ liệu lớn, một lệnh có thể:

- Chiếm thời gian xử lý server và trì hoãn command khác.
- Tạo output rất lớn cần truyền qua mạng và cấp phát bộ nhớ ở client.
- Làm tăng p95/p99 của request khác cùng instance/shard.
- Kích hoạt áp lực heap Java khi tạo `List<String>` khổng lồ.
- Bị lỗi do client timeout, dù server đã làm đáng kể công việc.

**Độ phức tạp tham khảo:** `KEYS` là O(N) cho một lần gọi xét N key. `SCAN` phân chi phí thành nhiều lần gọi, thường O(1) trung bình mỗi lời gọi với COUNT nhỏ, nhưng **một vòng duyệt hoàn chỉnh vẫn cần O(N)**. `SCAN` không phải truy vấn có index trên prefix; nó chỉ giúp giảm mức độ chặn do một lần quét dài.

### 3.1. Chọn biện pháp theo mô hình dữ liệu, không chỉ theo API

Nếu API thường xuyên cần “toàn bộ session của tenant”:

- Lưu danh sách ID theo một **Set** hoặc **Sorted Set** được quản lý đồng bộ với session.
- Dùng MongoDB/Cassandra với access pattern phù hợp nếu dữ liệu có cấu trúc và cần query/pagination.
- Với cache có TTL, có thể chấp nhận danh sách gần đúng rồi kiểm tra `EXISTS`/`GET` lại; phải dọn stale entries.
- Nếu chỉ cần thống kê gần đúng, đo `DBSIZE`/`INFO`/metrics theo phạm vi cho phép thay vì quét toàn bộ để đếm.

Redis keyspace không tự là hệ thống truy vấn thứ cấp có chỉ mục theo mọi thuộc tính nghiệp vụ.

## 4. Thiết kế namespace key trước khi đọc nhiều khóa

Ví dụ:

```text
app:session:tenant-a:session-001
app:session:tenant-a:session-002
app:cart:tenant-a:cart-041
app:cache:tenant-b:product-019
```

Một namespace nên diễn đạt:

1. Loại dữ liệu và vai trò: `session`, `cache`, `cart`.
2. Ranh giới tenant hoặc miền quyền: `tenant-a`.
3. ID nghiệp vụ ổn định, không dựa vào thứ tự ngầm.
4. Chính sách TTL và phiên bản schema khi cần.
5. Quy ước encoding/escaping để ký tự đặc biệt không gây va chạm tên key.
6. Đặc điểm Redis Cluster nếu có thao tác multi-key cần same slot.

**Lưu ý bảo mật:** `MATCH app:session:tenant-a:*` chỉ là phép lọc theo tên key, **không tự thực thi authorization**. Backend phải lấy tenant từ danh tính đã xác thực; người dùng không được tự đưa pattern `*` hoặc `tenant-b` vào lệnh quản trị. Redis ACL cũng nên hạn chế quyền và key pattern ở mức dịch vụ.

### 4.1. Glob pattern không phải SQL LIKE

`SCAN MATCH pattern` dùng cú pháp glob Redis, gồm `*`, `?`, `[...]`; không phải regex và không có escape SQL giống hệt. Nếu gắn input người dùng trực tiếp vào pattern, một tenant ID chứa ký tự đặc biệt có thể mở rộng phạm vi quét ngoài dự định.

Ứng dụng nên validate identifier theo tập ký tự cho phép hoặc encode thành chuỗi an toàn; đồng thời kiểm tra prefix chính xác sau khi nhận key, nhưng **kiểm tra ở client chỉ là lớp bổ sung**, không thay quyền ở server.

## 5. Đọc những key đã biết: GET, MGET và null

### 5.1. GET từng key

```redis
GET app:cart:tenant-a:cart-041
GET app:cart:tenant-a:cart-042
GET app:cart:tenant-a:cart-043
```

Với String key/value, mỗi `GET` có chi phí xử lý nhẹ, nhưng ba lần gọi đồng bộ tuần tự có thể có **ba round trip**. Khi số lượng tăng lên hàng nghìn, chi phí mạng và thread đợi có thể áp đảo thời gian xử lý lệnh.

### 5.2. MGET trả giá trị theo đúng thứ tự key đầu vào

```redis
MGET app:cart:tenant-a:cart-041 app:cart:tenant-a:cart-042 app:cart:tenant-a:cart-043
```

Kết quả có **một vị trí ứng với mỗi key đầu vào**. Nếu key không tồn tại, vị trí tương ứng là nil/null. `MGET` dành cho các **Redis String values**; key thuộc kiểu dữ liệu khác có thể được biểu diễn như nil trong kết quả theo semantics lệnh, vì vậy **null không tự chứng minh key chưa từng tồn tại**.

Ví dụ Java Lettuce:

```java
import io.lettuce.core.KeyValue;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

RedisCommands<String, String> redis = connection.sync();

String[] keys = {
    "app:cart:tenant-a:cart-041",
    "app:cart:tenant-a:cart-042",
    "app:cart:tenant-a:cart-043"
};

List<KeyValue<String, String>> result = redis.mget(keys);

for (KeyValue<String, String> item : result) {
    if (item.hasValue()) {
        handleCartJson(item.getKey(), item.getValue());
    } else {
        recordCacheMiss(item.getKey());
    }
}
```

`connection` là `StatefulRedisConnection<String,String>` có vòng đời được quản lý. `handleCartJson` và `recordCacheMiss` là helper của ứng dụng, không phải API Lettuce. Nếu dữ liệu được ghi thành Redis Hash, dùng `HGET`/`HMGET` thay vì `MGET`.

### 5.3. MGET giảm round trip nhưng không thay đổi quy tắc nhất quán

Một lệnh `MGET` là một command trên server phù hợp và được thực thi như một lệnh Redis, nhưng:

- Không bảo đảm dữ liệu sống sót qua mọi failover khi Redis chưa có persistence/replication phù hợp.
- Nếu Java phải gửi **nhiều MGET batches**, dữ liệu có thể thay đổi giữa các batch.
- Nếu dùng client cluster chia MGET thành các lệnh tới **nhiều node**, không có một snapshot nguyên tử trên các shard.
- Không nên gom 100.000 key lớn vào một MGET: response, server command time và heap Java vẫn có thể tăng rất mạnh.
- Không dùng MGET cho dữ liệu mà caller chưa được phân quyền, dù key cùng prefix.

### 5.4. Redis Cluster và MGET

Redis Cluster bản chất phân bố key theo **hash slot**. Một lệnh multi-key được server Cluster xử lý trực tiếp thường yêu cầu các key cùng slot; nếu khác slot có thể gặp `CROSSSLOT`. Một số Redis clients, gồm những API cluster-aware của thư viện tương ứng, có thể **chia MGET theo slot và ghép kết quả**, nhưng đây là nhiều command, không phải một thao tác nguyên tử xuyên node.

Không làm một giả định duy nhất cho mọi driver. Khi triển khai Java cần kiểm tra phiên bản Lettuce, loại connection `standalone` hay `cluster` và semantics multi-key thật.

```text
cart:{tenant-a}:041
cart:{tenant-a}:042
cart:{tenant-a}:043
```

Hash tag `{tenant-a}` ép các key cùng slot trong Redis Cluster, có thể hữu ích cho multi-key atomic command, nhưng **không nên dồn toàn bộ tenant lớn vào một slot** nếu điều đó gây hotspot và phân phối tải lệch. Với bài toán chỉ cần đọc nhiều giá trị không cần atomicity, cluster-aware batch phân slot có thể tốt hơn ép chung một slot.

## 6. Đọc nhiều key khác kiểu bằng pipeline hoặc async batching

Nếu Redis lưu Hash:

```redis
HGET app:user:tenant-a:u-01 displayName
HGET app:user:tenant-a:u-02 displayName
HGET app:user:tenant-a:u-03 displayName
```

`MGET` không phù hợp vì các key là Hash. Java có thể **gửi nhiều request bất đồng bộ trước khi đợi kết quả**, giảm số lượt đợi tuần tự.

```java
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

RedisAsyncCommands<String, String> async = connection.async();

List<String> keys = List.of(
    "app:user:tenant-a:u-01",
    "app:user:tenant-a:u-02",
    "app:user:tenant-a:u-03"
);

List<RedisFuture<String>> futures = new ArrayList<>();

// Gửi các lệnh trước, không await sau mỗi lần gọi.
for (String key : keys) {
    futures.add(async.hget(key, "displayName"));
}

// Sau đó lấy kết quả theo key tương ứng.
for (int i = 0; i < futures.size(); i++) {
    String value = futures.get(i).get(2, TimeUnit.SECONDS);
    processDisplayName(keys.get(i), value);
}
```

Ví dụ giả định `connection` đang hoạt động, `processDisplayName` là helper và giá trị không quá lớn. Đây là **mẫu async batching/pipelining logic**: các lệnh được gửi trước khi đợi kết quả, nhưng vẫn thực thi như những command riêng lẻ ở Redis.

**Pipelining không phải transaction:**

- Không có bảo đảm tất cả lệnh thành công hoặc thất bại cùng nhau.
- Lệnh khác của các client khác có thể xen vào giữa các command.
- Một số result có thể thành công, số khác lỗi/timeout.
- Connection và buffer có thể quá tải nếu đồng loạt enqueue hàng triệu command không có giới hạn.
- Các key trong Redis Cluster có thể route tới các node khác nhau; không có global ordering trên các node.

Nếu dùng `MULTI/EXEC`, `WATCH` hoặc Lua để cần cập nhật nguyên tử trên một server/slot, đó là **một bài toán giao dịch riêng**; không đánh đồng với tối ưu hóa round trip.

### 6.1. Giới hạn batch và in-flight requests

Một bộ giới hạn giả định:

```text
keysPerBatch        = 100
maxInFlightBatches  = 4
maxPerKeyValueBytes = theo contract dữ liệu
requestDeadline     = 1_500 ms
retryBudget         = có giới hạn + jitter
```

Những số này **chỉ để minh họa**. Benchmark theo p95/p99, MTU/network, CPU Redis, key/value size, connection-pool wait, GC Java và topology. `MGET` 100 key rất nhỏ có thể tốt, nhưng `MGET` 100 key chứa mỗi value vài MB có thể không phù hợp.

## 7. KEYS và SCAN: khác nhau ở cách phân bổ chi phí

`KEYS` trả toàn bộ danh sách key phù hợp trong **một command**, còn `SCAN` dùng cursor để duyệt dần.

```redis
# Chỉ nên dùng để kiểm tra có kiểm soát trên dataset nhỏ.
KEYS app:session:tenant-a:*

# Ưu tiên để duyệt tăng dần khi thật sự cần khám phá keyspace.
SCAN 0 MATCH app:session:tenant-a:* COUNT 100
```

Bảng so sánh:

| Tiêu chí | KEYS | SCAN |
| --- | --- | --- |
| Trả kết quả | Một response chứa toàn bộ key match | Nhiều response qua cursor |
| Tổng chi phí khi duyệt hết | O(N) theo keyspace | O(N) theo một vòng duyệt hoàn chỉnh |
| Chi phí một lời gọi | Có thể lớn trên keyspace lớn | Thường nhỏ hơn với COUNT vừa phải, nhưng không giới hạn cứng |
| Tính ổn định | Nhìn keyspace tại thời điểm lệnh chạy trên node | **Không** phải snapshot qua nhiều lời gọi |
| Key bị trùng giữa các lần trả | Một kết quả KEYS không lặp do cùng key xuất hiện nhiều lần trong keyspace | Có thể gặp duplicate khi duyệt |
| Key thay đổi trong khi duyệt | Một command chạy trong thời điểm của nó | Key thêm/xóa/hết hạn trong lượt duyệt có bảo đảm hạn chế |
| Phù hợp production hot path | Thường không | Vẫn cần cân nhắc; có thể gây tải nếu gọi dồn dập |
| Phù hợp công tác quản trị có giới hạn | Chỉ khi dataset được chứng minh nhỏ | Có, với rate limit, observability và recovery |

Đừng mô tả `SCAN` là “O(1) tổng thể” hoặc “không ảnh hưởng Redis”. Nó vẫn tiêu tốn CPU, truy cập cấu trúc keyspace, serialization/network và thời gian xử lý, đặc biệt khi nhiều client cùng quét.

### 7.1. Cursor SCAN được dùng thế nào?

```redis
SCAN 0 MATCH app:session:tenant-a:* COUNT 100
```

Redis trả hai phần: **cursor mới** và **mảng key**.

Ví dụ giả lập:

```text
Request: SCAN 0 MATCH app:session:tenant-a:* COUNT 100
Reply:   cursor="73", keys=["app:session:tenant-a:s01", "..."]

Request: SCAN 73 MATCH app:session:tenant-a:* COUNT 100
Reply:   cursor="14", keys=[]

Request: SCAN 14 MATCH app:session:tenant-a:* COUNT 100
Reply:   cursor="0", keys=["app:session:tenant-a:s19"]
```

**Chỉ khi server trả cursor `"0"`, lượt duyệt mới kết thúc.** Reply có mảng `keys=[]` **không phải** điều kiện dừng. `COUNT 100` không bảo đảm trả đúng 100 key; nó là *hint* về lượng công việc, và `MATCH` có thể lọc hết key trong một lần gọi.

### 7.2. SCAN không phải OFFSET/LIMIT theo nghĩa database

Cursor `73` không phải “trang 73” và không thể tạo ngẫu nhiên từ số trang. Không được xử lý:

```text
page=1 -> SCAN 0
page=2 -> SCAN 100
page=3 -> SCAN 200
```

Đó là diễn giải sai. Cursor phải lấy từ **response của lần SCAN trước** và được chuyển nguyên trạng cho lần tiếp theo. Nó là trạng thái nội bộ của quá trình duyệt keyspace, không phải ID nghiệp vụ, index sort hoặc token truy vấn có snapshot.

## 8. COUNT, MATCH và TYPE: ba tùy chọn thường dùng

### 8.1. COUNT là gợi ý mức làm việc

```redis
SCAN 0 COUNT 20
SCAN 0 COUNT 200
SCAN 0 COUNT 2000
```

COUNT lớn giúp giảm số round trip tổng thể trong một số workload, nhưng có thể tăng công việc/response của từng call và ảnh hưởng latency. COUNT nhỏ giảm rủi ro spike từ một call nhưng khiến tổng số call và network overhead tăng. Chọn bằng **benchmark trong tải thực tế**, không có một giá trị áp dụng cho mọi cluster.

Một số encoding của Set/Hash/ZSet nhỏ có thể khiến lệnh `SSCAN`/`HSCAN`/`ZSCAN` trả nhiều phần tử trong một lần, bất chấp kỳ vọng COUNT. Do đó COUNT **không phải giới hạn cứng của số phần tử trả về hoặc CPU**.

### 8.2. MATCH lọc pattern, không giới hạn tổng chi phí ở prefix

```redis
SCAN 0 MATCH app:session:tenant-a:* COUNT 200
```

MATCH có tác dụng trả những key có tên khớp glob pattern. Redis vẫn phải làm việc với cấu trúc keyspace để tìm ứng viên. Nếu namespace chỉ có 0,01% tổng số key, một vòng quét vẫn có thể rất đắt và trả nhiều batch rỗng.

Không nên giải quyết yêu cầu API “tìm 20 đơn theo status” bằng cách encode status vào tên key rồi `SCAN MATCH` trên một database hàng triệu key nếu có thể dùng tập chỉ mục hoặc nguồn dữ liệu có truy vấn thích hợp.

### 8.3. TYPE lọc kiểu dữ liệu Redis

Một số phiên bản Redis (từ Redis 6 trở lên) hỗ trợ:

```redis
SCAN 0 MATCH app:cache:* TYPE string COUNT 100
```

`TYPE` giúp chỉ trả key có top-level type phù hợp, ví dụ `string`, `hash`, `set`, `zset`, `stream` (tùy phiên bản/cấu hình). Nó **không** làm SCAN trở thành một index truy cập trực tiếp tới mọi key có kiểu đó. Giá trị có thể hết hạn hoặc type bị thay giữa lúc SCAN và GET.

Nếu driver/version không hỗ trợ `SCAN TYPE` trực tiếp, phải xem API tương ứng hoặc kiểm tra `TYPE key` trong một batch giới hạn; không gọi TYPE hàng triệu lần theo cách đồng bộ tuần tự.

## 9. Bảo đảm và giới hạn khi một vòng SCAN đang diễn ra

Redis mô tả bảo đảm của một **full iteration** với những key tồn tại ổn định suốt vòng duyệt. Tóm lược thực hành:

- Một key **tồn tại từ đầu đến cuối** một full iteration thường thuộc tập Redis cam kết sẽ được trả ít nhất một lần theo semantics SCAN.
- Một key **không hề tồn tại trong toàn bộ** vòng duyệt sẽ không được trả như thành viên ổn định của tập đó.
- Key **được thêm, xóa, expire hoặc đổi trong lúc duyệt** có thể được trả hoặc không theo các giới hạn được tài liệu hóa.
- **Duplicate là có thể xảy ra**, kể cả khi người gọi đi theo cursor đúng.
- Một vòng quét chỉ có ý nghĩa hoàn tất khi không phát sinh tình huống tăng trưởng/biến động dữ liệu liên tục làm giả định kết thúc không còn đơn giản; cần deadline/budget và khả năng dừng có kiểm soát.

### 9.1. Không được coi kết quả là snapshot

```mermaid
sequenceDiagram
    participant A as Java worker
    participant R as Redis
    participant B as Writer khác
    A->>R: SCAN 0 MATCH session:*
    R-->>A: cursor=22, key session:A
    B->>R: DEL session:A; SET session:B ...
    A->>R: SCAN 22 MATCH session:*
    R-->>A: cursor=0, key session:C
    Note over A: Không có snapshot: A đã mất, B có thể không xuất hiện
```

Nếu nghiệp vụ cần “chính xác tất cả session còn tồn tại ở **một thời điểm cố định**”, `SCAN` không tự cung cấp định nghĩa thời điểm đó. Phải chọn mô hình trạng thái, snapshot/transaction hoặc nguồn dữ liệu phù hợp.

### 9.2. SCAN có thể trả key trùng

Với job chỉ **thống kê gần đúng**, đếm key xuất hiện có thể đếm trùng. Với job **gửi email/xóa dữ liệu**, duplicate có thể nguy hiểm. Cách xử lý:

1. Thiết kế effect **idempotent theo key/ID nghiệp vụ**.
2. Có thể dùng Set `seen` trong client để dedupe với tập nhỏ, nhưng **giữ toàn bộ key trong JVM** làm mất lợi ích streaming và có nguy cơ OOM.
3. Với tập lớn cần dedupe bền, cân nhắc operation ledger/batch checkpoint theo business identity ở storage phù hợp.
4. Không suy từ “mỗi key chỉ thấy một lần trong test dev” thành bảo đảm production.

### 9.3. SCAN và GET không nguyên tử cùng nhau

```text
T1: SCAN trả key session:123
T2: Session hết TTL hoặc bị DEL
T3: GET session:123 -> nil
```

Điều đó **không phải lỗi SCAN**. Cần xử lý cache miss hoặc key biến mất; một key cũng có thể bị đổi từ `string` sang `hash` làm `GET` trả lỗi kiểu. Nếu read-back có yêu cầu nghiệp vụ quan trọng, nguồn sự thật và điều kiện nhất quán phải được xác định ngoài hai command rời.

## 10. Java Lettuce: duyệt SCAN đúng cursor và đọc value theo batch

### 10.1. Kết nối và vòng đời client

Lettuce thường dùng `RedisClient` (standalone) hoặc `RedisClusterClient` (cluster); connection có thể chia sẻ theo hướng dẫn thư viện đối với nhiều command, nhưng blocking operations và các workload quét lớn nên dùng **connection phù hợp riêng** để không làm nghẽn đường nóng. Không tạo/đóng client trong từng request.

Ví dụ dưới đây giả định `connection` là `StatefulRedisConnection<String,String>` đã cấu hình TLS/auth/timeout an toàn từ ứng dụng. Redis key/value dùng codec UTF-8, và dữ liệu value là String/JSON.

### 10.2. Vòng SCAN kết thúc theo cursor, không theo batch rỗng

```java
import io.lettuce.core.KeyScanCursor;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

RedisCommands<String, String> redis = connection.sync();
ScanArgs args = ScanArgs.Builder
    .matches("app:session:tenant-a:*")
    .limit(100);

ScanCursor cursor = ScanCursor.INITIAL;

do {
    KeyScanCursor<String> page = redis.scan(cursor, args);

    List<String> keys = page.getKeys();
    for (String key : keys) {
        processDiscoveredKey(key); // Chỉ xử lý key, chưa giả định value.
    }

    cursor = page; // Bắt buộc dùng cursor thực sự do Redis trả.
} while (!cursor.isFinished());
```

`processDiscoveredKey` là helper ứng dụng; có thể gọi nhiều lần cho cùng key và phải xử lý được duplicate. Mẫu trên là **full scan** với COUNT hint; không có deadline/rate limit nên **không đem chạy vô hạn trong HTTP request**. Nó thích hợp làm cơ sở cho worker có giới hạn được trình bày tiếp.

### 10.3. Từ SCAN đến MGET: chia batch, không gom toàn bộ key

Nếu **tất cả key đã khám phá là Redis String**, một batch có thể đọc giá trị bằng `MGET`:

```java
import io.lettuce.core.KeyValue;
import io.lettuce.core.KeyScanCursor;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

RedisCommands<String, String> redis = connection.sync();

ScanCursor cursor = ScanCursor.INITIAL;
ScanArgs args = ScanArgs.Builder
    .matches("app:cache:tenant-a:*")
    .limit(100);

do {
    KeyScanCursor<String> page = redis.scan(cursor, args);
    List<String> keys = page.getKeys();

    if (!keys.isEmpty()) {
        // Các key trong page được MGET theo lô hữu hạn.
        List<KeyValue<String, String>> values =
            redis.mget(keys.toArray(String[]::new));

        for (KeyValue<String, String> kv : values) {
            if (!kv.hasValue()) {
                // Hết hạn/xóa giữa SCAN và MGET, hoặc kiểu khác String.
                recordMissingOrNonString(kv.getKey());
                continue;
            }
            consumeCacheEntry(kv.getKey(), kv.getValue());
        }
    }

    cursor = page;
} while (!cursor.isFinished());
```

Hàm `consumeCacheEntry` phải **idempotent nếu cần**, vì SCAN có thể trả key trùng. Nếu một lần SCAN trả nhiều key hơn COUNT hint, đừng truyền mảng cực lớn thẳng vào MGET; **chia `keys` thành các sub-batch tối đa theo ngân sách payload**. Với Redis Cluster, dùng chiến lược multi-key tương ứng client/slot; một server không bảo đảm MGET cross-slot.

### 10.4. Worker thực tế cần deadline và kết quả “partial”

Một cách thiết kế worker:

```text
scanJob:
  scope = "app:cache:tenant-a:*"
  owner = "maintenance-service"
  startedAt = ...
  deadline = ...
  maxScansPerSecond = ...
  maxKeysPerBatch = ...
  maxConcurrentFetches = ...
  cursor = "0"
  status = RUNNING / PARTIAL / COMPLETED / FAILED
```

Thuật toán:

```text
while cursor != "0" OR firstRequest:
    kiểm tra cancel/deadline/resource budget trước khi scan tiếp
    page = SCAN cursor MATCH scope COUNT hint
    lưu cursor mới
    lọc/validate namespace + loại key
    chia page keys thành các lô nhỏ, đọc và xử lý idempotent
    cập nhật metrics + checkpoint nếu job cho phép
    backoff nếu Redis p99/CPU/pool wait vượt ngưỡng
    nếu page cursor == "0": status=COMPLETED
nếu hết budget trước cursor=0: status=PARTIAL, không báo completed
```

**Không checkpoint mỗi key rồi giả định resume cho kết quả snapshot.** Cursor có thể được lưu để cố gắng tiếp tục một job, nhưng khi keyspace thay đổi, Redis restart/failover, slot migration hoặc worker có hai instance cùng quét, cần chấp nhận duplicate/missing theo contract, hoặc chạy lại toàn bộ rồi reconcile bằng nguồn sự thật.

### 10.5. Không biến SCAN thành API phân trang business

Trả cursor SCAN ra frontend dưới dạng “trang tiếp theo của danh sách khách hàng” có các hạn chế:

- Không có thứ tự business ổn định.
- Key có thể lặp hoặc thiếu nếu dataset biến động.
- Cursor phụ thuộc phạm vi quét và topology; không phải số trang.
- SCAN toàn keyspace có thể tạo tải ngoài ngân sách API.
- Pattern/key names có thể rò rỉ tenant hoặc dữ liệu nhạy cảm.

Muốn API phân trang theo cập nhật gần nhất, dùng index domain (Sorted Set) hoặc database nguồn có filter/sort/cursor semantics phù hợp.

## 11. HSCAN, SSCAN, ZSCAN: duyệt bên trong cấu trúc lớn

`SCAN` duyệt **keyspace của Redis database**. Nếu biết một key Hash hoặc Set lớn, không dùng `SCAN` để lấy field/member bên trong; cần lệnh theo type.

### 11.1. HSCAN: duyệt field-value trong Hash

```redis
HSCAN app:profile:tenant-a:u-42 0 MATCH preference:* COUNT 100
```

`HSCAN` trả cursor và các cặp field-value của Hash. Giống SCAN, COUNT là hint và kết quả có thể bị trùng hoặc thay đổi giữa các vòng khi Hash đang được ghi. `HGETALL` trả toàn bộ field-value trong một lệnh, có thể tốn nhiều CPU/network/heap nếu Hash cực lớn.

Ví dụ Lettuce:

```java
import io.lettuce.core.MapScanCursor;
import io.lettuce.core.ScanArgs;
import io.lettuce.core.ScanCursor;
import java.util.Map;

ScanCursor cursor = ScanCursor.INITIAL;
ScanArgs args = ScanArgs.Builder.matches("preference:*").limit(100);

do {
    MapScanCursor<String, String> page =
        redis.hscan("app:profile:tenant-a:u-42", cursor, args);

    for (Map.Entry<String, String> entry :
            page.getMap().entrySet()) {
        processProfileField(entry.getKey(), entry.getValue());
    }
    cursor = page;
} while (!cursor.isFinished());
```

Mẫu code giả định `redis` là `RedisCommands<String,String>` và `processProfileField` là helper. Hash nhỏ có thể trả hết field trong một lần do cách encoding; COUNT không bảo đảm kích thước cứng.

### 11.2. SSCAN: duyệt member của một Set

```redis
SSCAN app:active-sessions:tenant-a 0 COUNT 100
```

Phù hợp khi cần duyệt một Set lớn, nhưng một consumer duyệt hết Set không có snapshot của thành viên trong lúc các worker khác `SADD`/`SREM`. Nếu chỉ kiểm tra một member tồn tại, dùng `SISMEMBER`; nếu cần số lượng dùng `SCARD`; nếu cần lấy một tập mẫu nhỏ, cân nhắc lệnh thích hợp theo use case thay vì full scan.

### 11.3. ZSCAN: duyệt member-score, không phải sort theo score

```redis
ZSCAN app:active-users-by-score:tenant-a 0 COUNT 100
```

`ZSCAN` trả cặp member-score theo cơ chế iteration của Redis, **không bảo đảm thứ tự tăng/giảm theo score trong các batch**. Muốn “20 người dùng có score cao nhất”, dùng `ZREVRANGE` hoặc API Sorted Set phù hợp với phiên bản và range limit, **không phải ZSCAN rồi sort toàn bộ ở Java**.

### 11.4. Bảng chọn lệnh theo cấu trúc

| Cấu trúc cần duyệt | Đọc toàn bộ (cẩn trọng) | Duyệt incremental | Khi biết chính xác phần tử |
| --- | --- | --- | --- |
| Keyspace | `KEYS` | `SCAN` | `EXISTS`, `GET`, `TYPE` |
| Hash | `HGETALL` | `HSCAN` | `HGET`, `HMGET` |
| Set | `SMEMBERS` | `SSCAN` | `SISMEMBER`, `SCARD` |
| Sorted Set | `ZRANGE` phạm vi lớn | `ZSCAN` | `ZSCORE`, `ZRANGE`/`ZREVRANGE` có giới hạn |
| List | `LRANGE 0 -1` | `LRANGE` theo cửa sổ chỉ mục (cẩn trọng khi list đổi) | `LINDEX`/pop/push theo nghiệp vụ |
| Stream | `XRANGE` toàn lịch sử | `XREAD`, `XRANGE COUNT` | Entry ID, consumer group theo hợp đồng |

Không có một `SCAN` duy nhất thay thế việc thiết kế đúng cấu trúc dữ liệu. Một container lớn là một key nhưng `GET` không áp dụng cho Hash, Set, Sorted Set hoặc Stream.

## 12. Redis Cluster: SCAN chỉ bao phủ nơi command được gửi

Redis Cluster phân chia keys vào nhiều hash slots và primary nodes. Khi gửi lệnh `SCAN` tới **một node cụ thể**, bạn duyệt keyspace của node đó, **không mặc nhiên duyệt mọi primary** trong cluster.

```mermaid
flowchart LR
    A["Java maintenance worker"] --> B["Primary A / slots subset"]
    A --> C["Primary B / slots subset"]
    A --> D["Primary C / slots subset"]
    B --> E["SCAN cursor-A"]
    C --> F["SCAN cursor-B"]
    D --> G["SCAN cursor-C"]
    E --> H["Dedup + xử lý có giới hạn"]
    F --> H
    G --> H
```

### 12.1. Một cursor trên mỗi phạm vi scan

Nếu cần duyệt tất cả key trong cluster:

1. Lấy danh sách primary/shard từ **cluster topology đã được xác minh** qua driver/provider.
2. Dùng kết nối/lệnh SCAN tới mỗi primary theo semantics của client.
3. Theo dõi **cursor riêng cho từng node**; không tái sử dụng một cursor giữa node khác nhau.
4. Giới hạn concurrency để không quét mọi primary với COUNT quá cao cùng lúc.
5. Ghi nhận topology version, shard/slot migration và kế hoạch đối soát khi cấu hình thay đổi.

Một số Redis clients/proxies cung cấp API `scan` cluster-aware hoặc hợp nhất kết quả; cần kiểm chứng **nó quét node nào, có dừng đủ tất cả nodes không, và cách xử lý resharding** thay vì giả định cùng semantics với Redis server SCAN.

### 12.2. Resharding và failover làm phức tạp resume

Khi slot di chuyển từ Primary A sang B trong lúc hai cursors đang chạy, một key có thể được nhìn thấy hai lần hoặc bị bỏ lỡ trong lịch quét. Khi failover, một cursor lấy từ node cũ không nhất thiết có ý nghĩa như cũ trên node mới; hành vi resumption phụ thuộc client/topology/Redis state.

**Không dùng SCAN cross-cluster như một snapshot phục vụ audit tài chính.** Nếu cần thống kê chính xác hay chuyển dữ liệu không mất bản ghi, dùng nguồn sự thật, nhật ký thay đổi, khóa định danh, reconciliation và quy trình cutover rõ ràng.

### 12.3. Khi pattern được giới hạn theo hash tag

Một số phiên bản Redis có tối ưu hóa khi `MATCH` trong `SCAN` đủ ràng buộc hash slot bởi một hash tag cố định. Đây là tối ưu có điều kiện theo phiên bản/pattern, **không phải** lời hứa rằng mọi pattern có prefix đều là indexed lookup hoặc SCAN tự phủ cluster. Không dựa vào tối ưu không được đo ở phiên bản triển khai.

## 13. Dùng Set/Sorted Set làm chỉ mục nghiệp vụ thay vì SCAN

Ví dụ muốn liệt kê các session đang có của tenant:

```text
session:tenant-a:s01 = "{...}"
session:tenant-a:s02 = "{...}"

idx:tenant-a:active-sessions = Set("s01", "s02")
```

Các lựa chọn:

- Nếu cần tra danh sách ID không có thứ tự, duy trì **Set** rồi dùng `SSCAN`/`SMEMBERS` theo size.
- Nếu cần “session mới nhất”, dùng **Sorted Set** với score là thời điểm phù hợp rồi `ZREVRANGE` theo trang.
- Nếu session có TTL, index có thể chứa ID **stale**; khi đọc từng session phải xử lý key đã hết hạn và dọn phần tử chỉ mục.
- Nếu cần uniqueness/consistency giữa session key và index, có thể dùng Lua/MULTI cùng slot theo mô hình Redis phù hợp; trong Redis Cluster phải xem hash slots.
- Nếu không được phép mất danh mục, giữ source of truth ở database bền và Redis chỉ làm projection/cache.

Ví dụ cập nhật khi tạo session bằng lệnh Redis:

```redis
SET session:{tenant-a}:s01 "{...}" EX 1800
SADD idx:{tenant-a}:sessions s01
```

Hai command trên **không tự commit cùng nhau**. Một crash giữa hai lệnh có thể khiến index thiếu hoặc chứa ID sai. Có thể dùng Lua để phối hợp trên cùng slot, nhưng không có rollback tổng quát khi script lỗi runtime giữa các ghi và vẫn cần persistence/failover policy.

### 13.1. Chỉ mục có thể giúp tránh quét toàn Redis

Nếu API cần “trả 20 session gần nhất” trong 100 ms, sử dụng `ZRANGE`/`ZREVRANGE` giới hạn với sorted index thường có cơ sở tốt hơn quét `SCAN MATCH` rồi sort trên Java. Khi chọn score theo timestamp cần xử lý duplicate score, clock skew, cleanup và khóa định danh; sorted set trả member theo quy tắc của Redis, không tự là snapshot khi nhiều request ghi đồng thời.

### 13.2. Khi vẫn cần SCAN

SCAN vẫn hữu dụng cho:

- Phát hiện key orphan nằm ngoài index.
- Đối soát keyspace với index định kỳ.
- Migration namespace hoặc schema Redis.
- Dọn key cũ có kiểm soát, khi TTL/đường xóa chủ động không đủ.
- Sampling/stats vận hành gần đúng trên dataset lớn.

Những job đó nên có **ngân sách thời gian, quyền tối thiểu, rate limiting và kế hoạch restart**, không bị đẩy vào request path người dùng.

## 14. Xóa hàng loạt: SCAN + UNLINK không phải “xóa an toàn tuyệt đối”

Một anti-pattern thường gặp:

```redis
KEYS session:tenant-a:*
DEL session:tenant-a:s01 session:tenant-a:s02 ...
```

Rủi ro gồm thao tác quét blocking, dùng quá nhiều RAM ở client, xóa sai tenant, tạo batch cực lớn và làm khó khôi phục. Với job dọn dữ liệu được phê duyệt, có thể duyệt `SCAN MATCH` theo từng batch, validate mỗi key, rồi gọi `UNLINK`/`DEL` có giới hạn.

### 14.1. DEL khác UNLINK

- `DEL` xóa key và giải phóng dữ liệu theo cơ chế tương ứng; với các value/container lớn, chi phí giải phóng có thể gây latency.
- `UNLINK` tách key khỏi keyspace và giải phóng bộ nhớ của value theo cơ chế bất đồng bộ khi thích hợp, giúp giảm blocking trên event loop trong nhiều tình huống. Nó **không** đồng nghĩa có kết quả bền ngay trên mọi replica/backup.
- Cả hai đều là hành động xóa; áp dụng trên key nhầm có thể mất dữ liệu thật. Chỉ dùng khi có quyền và bảo vệ phạm vi.

### 14.2. Checklist cho một maintenance delete job

1. Ghi rõ ownership, tenant, namespace, retention và danh sách điều kiện xóa được phê duyệt.
2. Dry run ghi thống kê số key và sample tên đã khử dữ liệu nhạy cảm.
3. Không để API caller tự cung cấp glob pattern không kiểm soát.
4. Lặp `SCAN` tới cursor 0, không dừng ở batch rỗng.
5. Chia key thành những batch nhỏ, validate prefix/type/TTL trước khi xóa nếu cần.
6. Throttle theo CPU Redis, p99, network bandwidth và tình trạng replica.
7. Xử lý key biến mất, key trùng và lỗi giữa batch; `UNLINK` cho phép retry theo ID khi policy chấp nhận.
8. Với cluster, bao phủ đúng các primary và theo dõi topology thay đổi.
9. Lưu audit log `jobId`, số key phát hiện/đã xóa/lỗi; **không** hứa đây là bản ghi chính xác mọi key tồn tại tại một thời điểm.
10. Dừng và kiểm tra khi metrics/SLO vượt ngưỡng; sẵn sàng restore nếu thao tác xóa sai.

Không tự động dọn mọi key “không thấy ở nguồn sự thật” chỉ từ một lần đọc/SCAN nếu source còn replication lag, đang migrate hoặc có request chưa commit.

## 15. Timeout, retry, consistency và tính đúng đắn khi đọc

### 15.1. Retry SCAN có thể lặp key

Nếu lần `SCAN cursor=73` trả về keys và Java đã xử lý một số, sau đó mất connection trước checkpoint, retry có thể xử lý lại những key ấy. Với hiệu ứng idempotent (ví dụ kiểm tra TTL, tạo số liệu có dedupe), điều đó có thể chấp nhận. Với “trừ tiền trên mỗi key” hay “gửi email cho mỗi session”, **không** dùng raw scan như danh sách công việc exactly-once.

### 15.2. Timeout MGET/pipeline không phải transactional abort

`MGET` đọc dữ liệu nên thường retry dễ hơn thao tác ghi, nhưng kết quả lần sau **có thể khác** do dữ liệu hết TTL hoặc được cập nhật. Với pipeline có cả ghi, một phần command có thể đã chạy trước timeout. Không tự gửi lại `INCRBY`/`LPUSH`/`XADD` không idempotent chỉ vì Java không nhận response.

### 15.3. TTL, eviction và giá trị biến mất

`SCAN` có thể trả key vừa hết hạn, sau đó `MGET` nhận null. Redis cũng có thể evict key tùy policy. Một cache miss không phải bằng chứng ứng dụng bị lỗi dữ liệu; phân loại theo hợp đồng cache, TTL và nguồn sự thật.

Nếu Redis là **nguồn sự thật** của dữ liệu quan trọng, phải cân nhắc persistence (AOF/RDB), replication/failover, backup và RPO/RTO; `SCAN` hay `MGET` không tự tạo durability.

### 15.4. Cần snapshot đúng thời điểm thì làm sao?

Không có cách dùng `SCAN` nhiều lần để tự tạo một snapshot nhất quán của cả keyspace đang ghi. Tùy yêu cầu, có thể:

- Chọn nguồn dữ liệu với transaction/snapshot đọc phù hợp, ví dụ MongoDB cho document data.
- Dùng ID của một tập bất biến đã được materialize theo phiên bản và đọc chính xác tập đó.
- Dùng log/CDC/snapshot + event replay và đối soát.
- Chấp nhận dữ liệu **eventually consistent** nhưng nói rõ khả năng missing/duplicate và cửa sổ trễ.

Không dừng ghi của cả hệ chỉ để chạy `KEYS` trong production trừ một quy trình bảo trì đã được thiết kế và được phép rõ ràng.

## 16. Spring Data Redis: đọc nhiều key và dùng Cursor

Lettuce có thể được dùng trực tiếp hoặc qua Spring Data Redis. Với Spring, `StringRedisTemplate` hữu ích cho String keys/values, `RedisTemplate<K,V>` cho codec/serializer khác.

### 16.1. multiGet cho key đã biết

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;

List<String> keys = List.of(
    "app:cart:tenant-a:cart-041",
    "app:cart:tenant-a:cart-042"
);

List<String> values = stringRedisTemplate
    .opsForValue()
    .multiGet(keys);

if (values != null) {
    for (int i = 0; i < keys.size(); i++) {
        String value = values.get(i);
        if (value != null) {
            consumeCart(keys.get(i), value);
        }
    }
}
```

Giá trị null ứng với key missing theo semantics của operation hoặc kết quả cần xem xét theo provider; không coi đó là record giá trị null của business domain. Tùy client/cluster, multi-key routing có thể có hạn chế về slot. Nếu cần phân quyền, phải validate tất cả key và không tin input trực tiếp.

### 16.2. scan với connection callback và đóng cursor

```java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.RedisCallback;

String prefix = "app:cache:tenant-a:";

stringRedisTemplate.execute((RedisCallback<Void>) connection -> {
    ScanOptions options = ScanOptions.scanOptions()
        .match(prefix + "*")
        .count(100)
        .build();

    try (Cursor<byte[]> cursor = connection.scan(options)) {
        while (cursor.hasNext()) {
            String key = new String(
                cursor.next(), StandardCharsets.UTF_8
            );
            if (!key.startsWith(prefix)) {
                continue;
            }
            inspectCacheKey(key);
        }
    }
    return null;
});
```

`inspectCacheKey` là helper; code vẫn có tính chất **full scan** và cần giới hạn cho production. `Cursor` được đóng đúng vòng đời; không trả đối tượng cursor ra khỏi callback/transaction context rồi dùng sau. Redis key serializer phải phù hợp cách decode; code UTF-8 trên là giả định của `StringRedisTemplate`.

**Quan trọng về Cluster:** `connection.scan(options)` trên connection/proxy cụ thể có thể khác semantics scan all primary nodes. Kiểm chứng kết quả với `RedisClusterConnection`, provider và version đang dùng; không mặc nhiên coi callback quét toàn cluster.

### 16.3. Không dùng `keys(pattern)` như shortcut cho SCAN

Trong Spring Data Redis, các thao tác kiểu `keys(pattern)` thường ánh xạ tới Redis `KEYS`. Đừng dùng chúng cho request production chỉ vì API trông như một phương thức collection thông thường.

Khi cần quét bên trong Hash/Set/Sorted Set, `opsForHash().scan`, `opsForSet().scan`, `opsForZSet().scan` có thể hữu ích theo version; luôn đóng cursor và hiểu rằng semantics vẫn là iterative scan, không phải snapshot.

## 17. Giám sát và tối ưu hiệu năng SCAN/MGET/pipeline

### 17.1. Các thước đo cần thu

| Metric | Câu hỏi | Cảnh báo |
| --- | --- | --- |
| `redis_scan_calls_total` | Một job quét bao nhiêu vòng? | Vòng quét tăng mạnh khi MATCH hiếm |
| `redis_scan_keys_returned` | Redis trả bao nhiêu key? | Không tương đương unique keys |
| `redis_scan_duplicate_keys` | Dedupe phát hiện bao nhiêu key lặp? | Không thể đếm chính xác nếu không lưu identity |
| `redis_scan_empty_pages` | Bao nhiêu lần trả rỗng nhưng cursor chưa hết? | Không được dừng sớm |
| `redis_scan_duration_p95/p99` | Quá trình scan có vượt SLO? | COUNT quá cao hoặc nhiều concurrent scanners |
| `redis_fetch_bytes` | Bao nhiêu bytes MGET/pipeline trả về? | Heap/GC/network pressure |
| `redis_mget_nulls` | Có bao nhiêu key biến mất/sai type? | TTL/eviction/race hoặc schema drift |
| `redis_connection_wait` | Client có chờ pool lâu? | Scan cạnh tranh tài nguyên với traffic chính |
| `redis_command_latency_p95/p99` | Lệnh của user có bị ảnh hưởng? | Throttle/giảm COUNT/đổi kiến trúc |
| `redis_cpu_used`, `blocked_clients` | Redis đang chịu áp lực gì? | Blocking command, slow consumer, overload |
| `redis_slowlog` / latency events | Có command gây spike? | `KEYS`, lệnh value lớn hoặc scan quá dồn dập |
| `cluster_coverage` | Đã quét đúng những primary nào? | Rebalance/mất node/quên shard |

Không đưa raw key hay tenant ID có cardinality cao vào metric labels. Nếu cần truy vết job, dùng `jobId` ổn định trong log có kiểm soát, tránh ghi payload/PII/credentials.

### 17.2. Phương pháp benchmark

1. Dựng dataset đại diện: 100 nghìn, 1 triệu, 10 triệu key hoặc quy mô thật trong staging được phép.
2. Đo tỷ lệ key khớp pattern (ví dụ 0,01%, 10%, 90%), số lượng key hết TTL, kích thước value và phân bố type.
3. So sánh COUNT 20/100/500/1000 bằng tốc độ quét, mỗi-call latency và p95/p99 của traffic khác.
4. Đo GET tuần tự, MGET batch 20/100/500 và pipelined HGET với số in-flight giới hạn.
5. Với Cluster, đo theo primary và khi resharding/failover trên môi trường test; ghi rõ topology.
6. Thử cancellation/job deadline, duplicate, missing key và keyspace thay đổi nhanh.
7. Ghi throughput, số keys/s, bytes/s, CPU Redis, network, memory, connection wait, timeout và lỗi.
8. Chọn batch sizes theo **hiệu năng tổng hệ thống**, không chỉ theo thời gian hoàn tất một job nền.

### 17.3. Một bảng theo dõi trước/sau (số minh họa)

| Phương án | Tác động dự kiến | Cần đo để quyết định |
| --- | --- | --- |
| `KEYS` rồi GET từng key | Dễ tạo spike server + nhiều RTT | p99 traffic, output bytes, timeout |
| `SCAN COUNT 100` + GET tuần tự | Server chia nhỏ quét, nhưng vẫn nhiều RTT | scan calls, RTT, tổng duration |
| `SCAN COUNT 100` + MGET batch 100 | Giảm RTT đọc value, song vẫn quét keyspace | MGET payload size, memory, race |
| `SCAN` + async pipeline HGET | Phù hợp nhiều Hash keys, giới hạn in-flight | p95/p99, callbacks, partial errors |
| Domain Sorted Set + range read | Không duyệt toàn keyspace khi query theo thứ tự | Chi phí cập nhật index và stale entries |
| Query database nguồn có index | Hợp đồng query/filter/paging rõ hơn | Độ trễ DB, đồng bộ projection và tải |

## 18. Kiểm thử ngữ nghĩa và tình huống lỗi

| Kịch bản | Cách thử | Kết quả phải chứng minh |
| --- | --- | --- |
| KEYS trên nhiều key | Chỉ trên staging, đo dưới tải nền | Lệnh một lần có thể làm tăng độ trễ; không dùng trên hot path |
| SCAN hoàn chỉnh | Quét keyspace ít thay đổi đến cursor 0 | Không bỏ dở khi batch rỗng; đầy đủ trong giới hạn contract |
| SCAN trả batch rỗng | Pattern cực hiếm | Java vẫn tiếp tục theo cursor |
| SCAN có duplicate | Fixture/inject scenario hoặc xử lý giả lập | Handler không tạo side effect lặp |
| Key hết TTL giữa SCAN/MGET | Gắn TTL ngắn rồi delay fetch | Ứng dụng xử lý null/missing |
| Key đổi String thành Hash | Quét key rồi chuyển type | Không crash toàn job vì WRONGTYPE/null |
| COUNT cao | So COUNT 20 vs 2000 | Không chỉ đo throughput, còn p99 traffic khác |
| MGET với key missing | Trộn key có và không có | Mapping theo thứ tự, không gán sai value |
| MGET với key non-String | Trộn String/Hash | Hiểu nil hoặc type semantics, không nhầm business null |
| Pipeline có timeout | Chặn response sau vài command | Không coi batch là atomic, phân loại partial errors |
| Nhiều clients quét cùng lúc | Tăng worker concurrency | Có backpressure, không tạo retry storm |
| Redis Cluster | Ba primary khác slot | SCAN bao phủ đúng nodes, phát hiện thiếu shard |
| Resharding giữa quét | Di chuyển slot trong staging | Chấp nhận duplicate/missing và đối soát |
| Restart/failover | Đổi primary khi cursor đang chạy | Không coi cursor cũ là snapshot chính xác |
| HSCAN mảng field lớn | Thêm/xóa field trong lúc scan | Không tin vào snapshot Hash; handler idempotent |
| ZSCAN và sort | Quét Sorted Set có score | Không coi ZSCAN trả thứ tự score |
| Scan + xóa dữ liệu | Dry run và rate-limit | Không xóa sai tenant, có audit/procedure |
| API phân trang | Tạo/xóa key giữa các “trang” | Biết SCAN không có ordering/page contract |
| Data integrity | Đối soát với source of truth | Không dựa toàn bộ vào một vòng SCAN để quyết định tiền/giao dịch |

### 18.1. Kịch bản test bắt buộc: key được xóa sau SCAN

```text
Given:
  session:tenant-a:s1 tồn tại
  scan pattern = session:tenant-a:*
When:
  SCAN trả key session:tenant-a:s1
  luồng khác DEL session:tenant-a:s1
  Java thực hiện GET / MGET
Then:
  Java nhận null/miss và xử lý an toàn
  không tự tái tạo session đã xóa từ giá trị suy đoán
  job không crash hoặc lặp vô hạn
```

### 18.2. Kịch bản test bắt buộc: cursor chưa hết dù batch rỗng

```text
Given:
  Redis có nhiều key không thuộc namespace tenant-a
When:
  SCAN cursor=X MATCH session:tenant-a:* COUNT 10
  response keys=[], nextCursor=Y (Y != 0)
Then:
  Java gọi tiếp SCAN Y
  không đánh dấu job COMPLETED
  chỉ COMPLETED khi cursor thực tế trở về 0
```

### 18.3. Kiểm thử giới hạn SLA

Tải nền giả lập 2.000 lệnh GET/s (số **minh họa**) trong khi chạy SCAN job trên staging. Tăng COUNT và số concurrent scanners để xem p99 GET tăng ra sao. Nếu một cấu hình giúp maintenance job nhanh gấp đôi nhưng khiến p99 người dùng vượt SLO, không thể coi là tối ưu hợp lệ. Có thể throttle hoặc chạy ở khung giờ riêng, thay thiết kế query/domain index, hoặc tách workload Redis nếu kiến trúc hỗ trợ.

## 19. Bài tập thực hành

**Bối cảnh:** Một dịch vụ Java lưu các session của tenant vào Redis String keys với TTL 30 phút, hồ sơ người dùng là Redis Hash, ranking là Sorted Set. Production dùng Redis Cluster; MongoDB giữ nguồn sự thật của đơn hàng và Cassandra/Neo4j là các projection khác.

### Bài tập A — Chọn lệnh theo nhu cầu

Với từng yêu cầu, chọn GET, MGET, pipeline, SCAN, HSCAN, SSCAN, ZSCAN, Sorted Set range hoặc query database nguồn; giải thích trade-off:

1. Đọc ba session có ID đã biết.
2. Duyệt 2 triệu session khi chạy migration namespace.
3. Lấy 20 user có score cao nhất.
4. Chỉ đọc `email` từ 50 Hash user đã biết.
5. Duyệt các field `preference:*` của một Hash rất lớn.
6. Đếm chính xác số order theo status ở MongoDB.
7. Xóa session đã hết hạn mà Redis đã có TTL.

### Bài tập B — Java Lettuce

Viết worker dùng `SCAN MATCH` với COUNT 100, đọc Redis String values theo MGET batch tối đa 100 key, xử lý key biến mất, duplicate, timeout và deadline. Ghi state `PARTIAL/COMPLETED` và đảm bảo chỉ COMPLETED khi cursor kết thúc. Đề xuất cách áp dụng backpressure nếu Redis p99 vượt ngưỡng.

### Bài tập C — Cluster coverage

Cho Cluster có ba primary A/B/C, mỗi primary sở hữu tập slot khác. Một chương trình Java chỉ gọi `SCAN` trên A và báo đã xử lý tất cả session.

- Vì sao kết luận sai?
- Thiết kế cursor riêng theo primary và giới hạn concurrency.
- Nếu resharding xảy ra giữa lần scan A và B, kết quả có thể sai thế nào?
- Đề xuất reconciliation/idempotency để giảm nguy cơ thiếu/trùng.

### Bài tập D — Duyệt rồi xóa

Thiết kế maintenance job xóa cache `app:cache:tenant-a:*` có dry run, ACL, batching, `UNLINK`, kill switch, chỉ số số key đã xử lý và quy trình phục hồi. Nêu vì sao **không dùng `KEYS *` rồi `DEL` toàn bộ** và vì sao kiểm tra prefix phía Java chưa thay thế permission của Redis.

### Bài tập E — Benchmark

So sánh GET tuần tự, MGET theo batch 50/100/500 và SCAN COUNT 50/100/500 trên một dataset đại diện, khi có traffic nền. Báo cáo:

```text
totalKeys
matchingKeys
scanCalls
emptyPages
keysReturned (có thể trùng)
uniqueKeysObserved (nếu có bộ dedupe, nêu chi phí)
elapsedTime
redisCommandP95/P99
backgroundTrafficP99
heapUsed / GC
clusterNodesCovered
timeouts / retries
```

**Tiêu chí chấm:** Người học phải phân biệt **khám phá key với đọc value**, hiểu cursor SCAN và dữ liệu biến động, biết các lệnh duyệt theo cấu trúc Redis, đồng thời đánh giá **tác động latency toàn hệ thống** trước khi chọn batch size hoặc mô hình truy vấn.

## 20. Checklist trước khi chạy quét Redis trong production

- [ ] Đã xác định bài toán là known-keys read hay keyspace discovery; không SCAN khi đã biết ID.
- [ ] `MGET` chỉ dùng cho String keys phù hợp và batch có giới hạn, có xử lý null/type/TTL.
- [ ] Pipeline được dùng để tối ưu round trip, **không** bị coi là transaction atomic.
- [ ] Không dùng `KEYS`/`keys(pattern)` trên request hot path với keyspace lớn hoặc không biết kích thước.
- [ ] SCAN có MATCH/COUNT phù hợp, cursor được lấy từ response và chỉ dừng ở 0.
- [ ] Không dừng khi batch rỗng; COUNT chỉ là hint, không phải page size cứng.
- [ ] Không coi SCAN là snapshot, query index theo prefix, hay pagination business có thứ tự.
- [ ] Handler chịu được key trùng, key hết hạn, thay type và dữ liệu được thêm/xóa giữa các vòng.
- [ ] Có giới hạn concurrent scans, số key/batch, bytes, deadline và cơ chế hủy/throttle.
- [ ] Khi scan nhiều keyspace types, dùng HSCAN/SSCAN/ZSCAN đúng cấu trúc.
- [ ] Nếu cần top-N hoặc phân trang có sort, ưu tiên Sorted Set/domain index hay nguồn sự thật.
- [ ] Redis Cluster đã xác minh coverage từng primary/shard và giới hạn cross-slot MGET/Lua.
- [ ] Resharding/failover được xử lý qua status PARTIAL và đối soát, không tuyên bố full snapshot.
- [ ] Bảo mật: tenant từ authentication, Redis ACL, pattern được validate; log không rò key/PII.
- [ ] Xóa hàng loạt có dry run, giới hạn batch, `UNLINK`/TTL phù hợp, audit và kill switch.
- [ ] SCAN không chạy trong HTTP request cần latency thấp nếu không có lý do và số liệu thuyết phục.
- [ ] Theo dõi GET/MGET/SCAN p95/p99, key throughput, memory, empty pages, error, Redis CPU và slowlog.
- [ ] Benchmark với dataset/traffic thực tế, kể cả cluster failover và keyspace thay đổi.
- [ ] Phân biệt cache miss/dữ liệu đã expire với lỗi durability hay consistency của nguồn sự thật.
- [ ] Công việc được coi là COMPLETED chỉ khi thỏa điều kiện end-of-scan hoặc hợp đồng business đã định nghĩa, không dựa vào số lượng key trả về ở một batch.

**Tiêu chí hoàn thành:** Với một yêu cầu đọc Redis từ Java, bạn phải trả lời được **(1)** đã biết những key nào hay phải tìm chúng, **(2)** lệnh đọc dữ liệu phù hợp kiểu Redis nào, **(3)** vì sao `SCAN` cursor không phải snapshot/pagination có thứ tự, **(4)** cách giữ p95/p99 của các request khác khi quét số lượng lớn, và **(5)** có thể thiếu/trùng dữ liệu ra sao khi key hết TTL, Redis Cluster resharding hoặc client retry. Khi năm điểm này có bằng chứng kiểm thử, ứng dụng mới tránh được lệnh quét gây gián đoạn mà vẫn xử lý dữ liệu chính xác trong phạm vi đã cam kết.

