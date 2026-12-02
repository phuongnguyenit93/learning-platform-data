# HKEYS, HVALS và HSCAN: duyệt các field trong Redis Hash

Redis Hash là một cấu trúc dữ liệu lưu **nhiều cặp field–value trong cùng một key**. Nó phù hợp để lưu thuộc tính người dùng, cấu hình của một đối tượng, số liệu theo từng nhãn hoặc trạng thái nhỏ cần đọc và cập nhật theo field. Ba lệnh thường gặp khi cần khám phá nội dung Hash là **`HKEYS`**, **`HVALS`** và **`HSCAN`**.

Trong chương **Hash** thuộc module `DATABASE_ENGINE_KEY_VALUE_REDIS`, hiểu các lệnh này giúp lựa chọn cách đọc dữ liệu phù hợp, hạn chế lệnh trả kết quả quá lớn, và thiết kế cách duyệt dữ liệu có thể chịu được sự thay đổi đồng thời. Kiến thức này liên quan trực tiếp tới thiết kế key, bộ nhớ Redis, hiệu năng, TTL, Redis Cluster và cách gọi lệnh từ Java client.

**Mục tiêu học tập:** sau bài này, bạn có thể:

1. Phân biệt lấy **tên field**, lấy **giá trị field** và duyệt **field–value theo cursor**.
2. Dùng chính xác `HKEYS`, `HVALS`, `HSCAN` cùng `MATCH`, `COUNT` và `NOVALUES` (khi phiên bản hỗ trợ).
3. Hiểu vì sao `HSCAN` không tạo bản chụp nhất quán và vì sao `COUNT` không phải kích thước trang cố định.
4. Chọn cách duyệt phù hợp với Hash nhỏ, Hash lớn, hệ thống nhiều request và chương trình Java.

## 1. Nhắc lại mô hình Redis Hash

Hash có dạng:

```text
Key: app:user:42
  name        -> "Lan"
  email       -> "lan@example.test"
  plan        -> "pro"
  login_count -> "12"
  pref:theme  -> "dark"
  pref:lang   -> "vi"
```

`app:user:42` là **key Redis**; `name`, `email`, `plan`... là **field** nằm bên trong Hash đó. Giá trị của từng field được biểu diễn như chuỗi byte; field cũng có thể chứa byte không phải văn bản tùy cách client mã hóa.

Tạo dữ liệu thực hành trên một Redis riêng:

```bash
redis-cli DEL app:user:42
redis-cli HSET app:user:42 name Lan email lan@example.test plan pro login_count 12 pref:theme dark pref:lang vi
redis-cli TYPE app:user:42
redis-cli HLEN app:user:42
redis-cli HGET app:user:42 name
redis-cli HMGET app:user:42 name plan
```

Kết quả chính:

- `TYPE` trả `hash`.
- `HLEN` trả **6** vì Hash có sáu field.
- `HGET ... name` trả `Lan`.
- `HMGET ... name plan` trả lần lượt `Lan` và `pro`.

**Không nhầm tên key với tên field:** `SCAN` duyệt các key trong cơ sở dữ liệu Redis; `HSCAN app:user:42 ...` duyệt các field thuộc **một Hash cụ thể**.

## 2. HKEYS: lấy toàn bộ tên field

Cú pháp:

```text
HKEYS key
```

Ví dụ:

```bash
redis-cli HKEYS app:user:42
```

Kết quả minh họa (thứ tự có thể khác):

```text
1) "name"
2) "email"
3) "plan"
4) "login_count"
5) "pref:theme"
6) "pref:lang"
```

`HKEYS` chỉ trả **tên field**, không trả giá trị tương ứng. Điều này hữu ích khi:

- Cần biết một Hash nhỏ có những thuộc tính nào.
- Muốn kiểm tra schema mềm của dữ liệu trong Redis.
- Xây công cụ debug nội bộ hoặc kiểm tra một đối tượng ít field.

**Độ phức tạp:** O(N), với N là số field trong Hash. Redis phải thu thập tất cả tên field và gửi kết quả về client trong một phản hồi; số byte truyền qua mạng còn tùy độ dài tên field.

Với Hash có 20 field nhỏ, `HKEYS` thường đơn giản và phù hợp. Với Hash có hàng trăm nghìn hoặc hàng triệu field, nó tạo **phản hồi lớn** và có thể khiến luồng xử lý lệnh của Redis bận trong lúc xây dựng kết quả. Cần cân nhắc `HSCAN` thay thế.

## 3. HVALS: lấy toàn bộ giá trị của field

Cú pháp:

```text
HVALS key
```

Ví dụ:

```bash
redis-cli HVALS app:user:42
```

Kết quả minh họa (không bảo đảm thứ tự):

```text
1) "Lan"
2) "lan@example.test"
3) "pro"
4) "12"
5) "dark"
6) "vi"
```

`HVALS` trả **giá trị** mà không kèm tên field. Điều đó có hai hệ quả:

1. Giá trị có thể **trùng nhau**. Nếu hai field đều lưu `enabled`, kết quả vẫn có hai phần tử `enabled`. `HVALS` không khử trùng lặp.
2. Vì không có tên field, client **không thể tự biết giá trị nào thuộc field nào** chỉ từ kết quả `HVALS`.

`HVALS` hữu ích khi chỉ cần tập hợp các giá trị của một Hash nhỏ, chẳng hạn thống kê nội bộ không phụ thuộc tên field. Nếu xử lý cần cả field và value, hãy ưu tiên `HGETALL` với Hash nhỏ hoặc `HSCAN` với Hash lớn.

**Độ phức tạp:** O(N) theo số field. Ngoài chi phí duyệt, kích thước từng value quyết định lượng dữ liệu copy/truyền. Một Hash với ít field nhưng value cỡ nhiều MB vẫn có thể tạo phản hồi nặng.

### Không ghép HKEYS với HVALS để tạo Map

Ví dụ **không an toàn về mặt giả định**:

```text
fields = HKEYS app:user:42
values = HVALS app:user:42
for i in 0..n:
    result[fields[i]] = values[i]  # KHÔNG NÊN LÀM
```

Redis không cung cấp cam kết thứ tự field/value giữa **hai lệnh riêng biệt**. Hash cũng có thể bị client khác cập nhật giữa hai lần gọi. Kể cả khi kết quả trông khớp trong một bài test, logic dựa vào việc ghép theo chỉ số là mong manh.

Nếu cần cặp field–value, dùng:

```bash
redis-cli HGETALL app:user:42
```

`HGETALL` trả cả field và value trong **một phản hồi**, nhưng vẫn là O(N) và có nguy cơ phản hồi lớn. Với Hash lớn, `HSCAN` cho phép xử lý từng phần.

## 4. So sánh nhanh HKEYS, HVALS, HGETALL, HLEN và HSCAN

| Lệnh | Nội dung trả về | Độ phức tạp điển hình | Khi nên sử dụng |
| --- | --- | --- | --- |
| `HLEN key` | Số field | O(1) | Kiểm tra kích thước Hash mà không lấy dữ liệu |
| `HGET key field` | Giá trị của một field | O(1) trung bình | Đã biết chính xác field cần đọc |
| `HMGET key f1 f2` | Các value được yêu cầu | O(M) với M field yêu cầu | Cần một nhóm field xác định |
| `HKEYS key` | **Tất cả tên field** | O(N) | Hash nhỏ, chỉ cần danh sách field |
| `HVALS key` | **Tất cả giá trị** | O(N) | Hash nhỏ, chỉ cần values |
| `HGETALL key` | **Tất cả cặp field/value** | O(N) | Hash nhỏ, cần toàn bộ object |
| `HSCAN key cursor ...` | Một phần field/value cùng cursor kế tiếp | Thường O(1) mỗi lần gọi; O(N) toàn vòng duyệt | Hash lớn, xử lý tăng dần |

N là số field trong Hash. Độ phức tạp trên là mô hình thuật toán, **không đại diện đầy đủ cho độ trễ**: còn có kích thước payload, network RTT, CPU mã hóa và RAM ở client.

Quy tắc thực dụng: **biết trước field → `HGET`/`HMGET`; cần Hash nhỏ đầy đủ → `HGETALL`; chỉ cần tên/giá trị của Hash nhỏ → `HKEYS`/`HVALS`; cần duyệt Hash lớn → `HSCAN`.**

## 5. HSCAN: duyệt Hash theo cursor

Cú pháp phổ biến:

```text
HSCAN key cursor [MATCH pattern] [COUNT count] [NOVALUES]
```

Trong đó:

- `key`: tên **Hash** cần duyệt.
- `cursor`: vị trí tiếp tục duyệt do Redis trả về, **không phải chỉ số field**.
- `MATCH pattern`: mẫu lọc **tên field**, dùng các quy tắc glob của Redis.
- `COUNT count`: gợi ý lượng công việc Redis nên thực hiện mỗi lần gọi; **không bảo đảm số cặp trả về**.
- `NOVALUES`: trên phiên bản hỗ trợ, chỉ trả tên field mà không gửi value.

**Tương thích:** `HSCAN` được hỗ trợ từ Redis 2.8; `NOVALUES` được bổ sung từ Redis 7.4. Khi dùng Redis phiên bản cũ hoặc dịch vụ managed, kiểm tra phiên bản server trước khi truyền `NOVALUES`; nếu không hỗ trợ, Redis có thể báo lỗi cú pháp.

### 5.1. Thực hiện vòng duyệt tối thiểu

Bắt đầu bằng cursor `0`:

```bash
redis-cli HSCAN app:user:42 0
```

Một kết quả RESP2 có hai phần chính:

```text
1) "0"
2) 1) "name"
   2) "Lan"
   3) "email"
   4) "lan@example.test"
   5) "plan"
   6) "pro"
   ...
```

Đây là **đầu ra minh họa**, không phải một thứ tự hoặc số phần tử cố định. Phần thứ nhất là **cursor kế tiếp**; phần thứ hai chứa các cặp **field, value**. Nếu cursor kế tiếp khác `0`, client phải tiếp tục gọi:

```text
HSCAN app:user:42 <cursor_vừa_nhận>
```

Khi server trả cursor `0`, một vòng duyệt đã **hoàn tất**. Trong mỗi lần gọi, có thể nhận 0 cặp, một ít cặp hoặc nhiều cặp; không nên dừng chỉ vì một batch rỗng.

### 5.2. Vòng lặp đọc đúng cursor

```mermaid
flowchart TD
    A["Bắt đầu: cursor = 0"] --> B["HSCAN hash cursor [MATCH ...] [COUNT ...]"]
    B --> C["Nhận nextCursor và cặp field/value"]
    C --> D["Xử lý dữ liệu trong batch; cho phép kết quả trống"]
    D --> E{"nextCursor = 0?"}
    E -->|Không| F["cursor = nextCursor"]
    F --> B
    E -->|Có| G["Kết thúc một vòng duyệt"]
```

Pseudocode:

```text
cursor = "0"
do:
    nextCursor, fieldValuePairs = HSCAN(hashKey, cursor)
    for (field, value) in fieldValuePairs:
        process(field, value)
    cursor = nextCursor
while cursor != "0"
```

**Không tự tăng cursor** (như `cursor + 1`), không xem nó là offset của một danh sách, và không dùng làm số trang `page=2`. Redis định nghĩa cursor như **token opaque**; client chỉ lưu và gửi lại giá trị Redis vừa trả.

## 6. MATCH: lọc theo tên field

Giả sử Hash `app:user:42` có hai field `pref:theme` và `pref:lang`. Muốn chỉ lấy các field thuộc nhóm `pref:`:

```bash
redis-cli HSCAN app:user:42 0 MATCH 'pref:*' COUNT 100
```

Kết quả minh họa:

```text
1) "0"
2) 1) "pref:theme"
   2) "dark"
   3) "pref:lang"
   4) "vi"
```

Mẫu `pref:*` khớp **tên field**, không khớp value. Ký tự `*` khớp nhiều ký tự, `?` khớp một ký tự và có thể dùng các biểu thức lớp ký tự được Redis hỗ trợ. Dùng dấu nháy quanh pattern trong shell để không bị shell mở rộng dấu `*`.

Những điểm cần phân biệt:

- `MATCH 'pref:*'` **không** lọc các key Redis có tên bắt đầu `pref:`. Nó chỉ lọc field của Hash `app:user:42`.
- `MATCH` thường lọc **sau khi** phần dữ liệu liên quan đã được duyệt ở mỗi bước nội bộ. Nó không phải index tra cứu field theo prefix và không bảo đảm tiết kiệm CPU tương ứng với số kết quả ít đi.
- Một lần gọi có thể trả **danh sách rỗng** ngay cả khi còn field phù hợp ở những bước sau. Vẫn phải tiếp tục tới cursor `0`.
- Redis không cam kết thứ tự kết quả theo tên field. Nếu cần sắp xếp chữ cái, hãy sắp xếp ở ứng dụng sau khi thu thập đủ dữ liệu; với dữ liệu lớn cần cân nhắc bộ nhớ client.

Ví dụ một Hash chứa cấu hình:

```bash
redis-cli HSET app:config:42 service:timeout 1000 service:retries 3 ui:lang vi ui:theme dark
redis-cli HSCAN app:config:42 0 MATCH 'service:*' COUNT 20
```

Mẫu sẽ tìm những field có prefix `service:` khi chúng được duyệt. Nếu cần truy vấn một field xác định, `HGET app:config:42 service:timeout` đơn giản hơn việc scan toàn Hash.

## 7. COUNT: gợi ý mức duyệt, không phải kích thước trang

`COUNT` thường được dùng để điều chỉnh lượng công việc cho mỗi lệnh:

```bash
redis-cli HSCAN app:user:42 0 COUNT 10
redis-cli HSCAN app:user:42 0 COUNT 100
```

Lưu ý:

1. `COUNT 10` **không bắt buộc** Redis trả đúng 10 cặp field–value.
2. `COUNT 100` không bảo đảm trả 100 cặp, cũng không bảo đảm phản hồi nhỏ nếu mỗi value rất lớn.
3. Hash nhỏ có thể được lưu bằng cách mã hóa gọn; khi duyệt loại encoding này, Redis có thể trả **toàn bộ các field trong một lần HSCAN** bất kể COUNT nhỏ.
4. `MATCH` có thể khiến số kết quả trả ít hơn nhiều so với gợi ý COUNT vì những phần tử được xét không khớp mẫu.
5. COUNT quá lớn có thể tăng CPU, độ trễ từng lệnh và kích thước phản hồi, làm mất lợi thế của duyệt tăng dần.

Về mặt lý thuyết, `HSCAN` thường có độ phức tạp **O(1) cho một lần gọi** và **O(N) cho một vòng duyệt hoàn chỉnh**. Nhưng đó không phải cam kết chặn thời gian cứng; Hash dùng biểu diễn compact có thể khiến một lần gọi phải đọc nhiều phần tử.

### Chọn COUNT thực tế

Không có một giá trị COUNT tối ưu cho mọi hệ thống. Bắt đầu bằng mức vừa phải trong môi trường kiểm thử, chẳng hạn `COUNT 100` hoặc `COUNT 500`, rồi đo:

- p95/p99 thời gian thực thi lệnh Redis và độ trễ ở ứng dụng.
- Kích thước phản hồi, băng thông mạng và số lần round-trip.
- CPU và ảnh hưởng đến các request đọc/ghi khác.
- Khả năng duy trì throughput trong khi Hash tiếp tục được cập nhật.

Nếu tốc độ xử lý downstream thấp, cần giới hạn **số item xử lý song song** và có backpressure; tăng COUNT vô hạn không làm tác vụ nhanh hơn một cách tuyến tính.

## 8. NOVALUES: duyệt field mà không truyền value

Trên Redis **7.4 trở lên** có hỗ trợ tùy chọn `NOVALUES` trong `HSCAN`:

```bash
redis-cli HSCAN app:user:42 0 MATCH 'pref:*' COUNT 100 NOVALUES
```

Khác với `HSCAN` mặc định, kết quả chỉ gồm danh sách **tên field** thay vì cặp `field, value`; cursor vẫn phải được xử lý như trước.

Tình huống phù hợp:

- Duyệt các tên field theo một mẫu, không cần value.
- Giảm dung lượng truyền khi value rất lớn nhưng chỉ cần kiểm tra sự hiện diện hoặc tên thuộc tính.
- Duyệt danh sách field theo nhiều batch thay vì dùng `HKEYS` lấy tất cả một lần.

Đừng coi `NOVALUES` là tương đương `HKEYS` về giao thức: `HKEYS` trả một mảng field **trọn vẹn trong một reply**, còn `HSCAN ... NOVALUES` vẫn dùng **cursor** và có thể trả lại field trùng lặp trong vòng duyệt.

Nếu Redis chưa hỗ trợ `NOVALUES`, có thể dùng `HSCAN` rồi bỏ value ở phía client. Cách đó giữ khả năng duyệt tăng dần nhưng **vẫn truyền value qua mạng**, nên không có lợi thế băng thông tương tự.

## 9. HSCAN không phải snapshot và có thể trả kết quả trùng

`HSCAN` được thiết kế để duyệt gia tăng, **không phải** chụp một ảnh bất biến của Hash. Khi một client khác thực hiện `HSET`, `HDEL` hoặc thay đổi cấu trúc Hash trong lúc duyệt, danh sách field quan sát được có thể không trùng với trạng thái của Hash tại một thời điểm duy nhất.

Điểm quan trọng theo ngữ nghĩa họ lệnh SCAN:

- Một vòng duyệt hoàn chỉnh có thể **trả lại một phần tử nhiều lần**. Consumer phải chịu được dữ liệu trùng.
- Phần tử **tồn tại liên tục từ lúc bắt đầu đến khi kết thúc vòng duyệt** được bảo đảm sẽ được trả ít nhất một lần, theo điều kiện hoạt động của vòng duyệt hoàn chỉnh.
- Phần tử được thêm, xóa hoặc thay đổi trong lúc duyệt có thể được thấy hoặc không; **không có snapshot isolation**.
- Số lần gọi để về cursor `0` không được cố định. Với dữ liệu tăng nhanh, vòng duyệt có thể khó kết thúc trong thời gian hữu hạn.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant R as Redis Hash
    participant W as Writer khác
    C->>R: HSCAN hash 0 COUNT 2
    R-->>C: cursor=17; field A, B
    W->>R: HSET hash C newValue
    W->>R: HDEL hash B
    C->>R: HSCAN hash 17 COUNT 2
    R-->>C: cursor=0; một số field khác
    Note over C,R: Không có bảo đảm đây là snapshot tại cùng thời điểm
```

Sơ đồ chỉ mang tính minh họa, không dự đoán các cursor hay field cụ thể Redis sẽ trả. Vì vậy, nếu consumer đang:

- **Thống kê:** xác định kết quả là xấp xỉ hay cần khóa/ảnh chụp nhất quán.
- **Gửi thông báo:** tránh gửi lặp khi HSCAN trả field trùng.
- **Xóa hàng loạt:** cân nhắc cách thay đổi Hash trong lúc duyệt và mục tiêu bảo đảm; có thể cần tách giai đoạn liệt kê và xử lý.
- **Đối soát tài chính:** không dùng một vòng `HSCAN` làm nguồn sự thật nhất quán cho quyết định nghiệp vụ cần tính chính xác và bền vững cao.

### Thiết kế consumer chống trùng lặp

Một mẫu xử lý:

```text
for each (field, value) in batches:
    if field not processed in this run:
        process(field, value)
        mark field as processed
```

Cách này hữu ích với batch có thể chứa trùng nhưng tốn RAM để lưu `processed`. Trong hệ thống lớn, cần thiết kế tính **idempotent** tại nơi ghi kết quả, marker theo job hoặc xử lý chia đoạn phù hợp. Nếu cần giá trị mới nhất, hãy kiểm tra lại `HGET key field` ngay trước tác vụ quan trọng — nhưng `HGET` riêng lẻ cũng không tạo transaction bao quanh toàn bộ workflow.

## 10. Trường hợp Hash không tồn tại hoặc sai kiểu

Tạo key String và kiểm tra lỗi:

```bash
redis-cli SET app:not-a-hash "text"
redis-cli HKEYS app:not-a-hash
redis-cli HVALS app:not-a-hash
redis-cli HSCAN app:not-a-hash 0
```

Cả ba lệnh đọc Hash đều có thể trả lỗi **`WRONGTYPE`**, vì key tồn tại nhưng kiểu dữ liệu không phải Hash.

Với Hash không tồn tại:

```bash
redis-cli HKEYS app:missing-hash
redis-cli HVALS app:missing-hash
redis-cli HSCAN app:missing-hash 0
```

Thông thường:

- `HKEYS` trả tập kết quả rỗng.
- `HVALS` trả tập kết quả rỗng.
- `HSCAN` trả cursor `0` và một batch rỗng.

Nếu tất cả field bị `HDEL` xóa, Redis có thể xóa luôn key Hash rỗng; các lệnh trên vẫn có thể trả kết quả rỗng theo ngữ nghĩa key không tồn tại.

Để kiểm tra:

```bash
redis-cli TYPE app:user:42
redis-cli EXISTS app:user:42
redis-cli HLEN app:user:42
```

## 11. Java: duyệt Hash theo cursor bằng Spring Data Redis

Khi ứng dụng Java dùng Redis để quản lý hồ sơ, cấu hình hoặc số liệu, thư viện như Lettuce, Jedis và Spring Data Redis thường có API tương ứng với `HSCAN`. Không nên tự parse text từ `redis-cli` hoặc tách byte RESP theo dấu xuống dòng, vì field/value có thể chứa byte đặc biệt.

Ví dụ dùng `StringRedisTemplate` và `ScanOptions`:

```java
import java.util.Map;

import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class HashFieldReader {
    private final StringRedisTemplate redis;

    public HashFieldReader(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void printPreferenceFields() {
        ScanOptions options = ScanOptions.scanOptions()
            .match("pref:*")
            .count(100)
            .build();

        // API scan quản lý cursor HSCAN ở bên trong.
        // Luôn đóng Cursor để giải phóng tài nguyên liên quan.
        try (Cursor<Map.Entry<Object, Object>> cursor =
                 redis.opsForHash().scan("app:user:42", options)) {
            while (cursor.hasNext()) {
                Map.Entry<Object, Object> entry = cursor.next();
                String field = (String) entry.getKey();
                String value = (String) entry.getValue();
                System.out.printf("%s = %s%n", field, value);
            }
        }
    }
}
```

Ý chính:

1. `ScanOptions.match("pref:*")` chỉ áp dụng cho tên field trong Hash đang được scan.
2. `ScanOptions.count(100)` là hint cho từng lần HSCAN, không bảo đảm mỗi lần có 100 field.
3. `Cursor` giúp thư viện gửi tiếp cursor; ứng dụng không cần cộng số cursor.
4. `try-with-resources` đóng cursor ngay cả khi vòng lặp gặp exception hoặc dừng sớm.
5. Ví dụ dùng `StringRedisTemplate` để giải mã field và value dạng String; với `RedisTemplate` dùng serializer khác hoặc dữ liệu nhị phân, cần xử lý kiểu tương ứng, không ép kiểu `String` một cách máy móc.

Đoạn mã phục vụ **minh họa cơ chế duyệt**. Khi triển khai thật, dùng phiên bản Spring Data Redis được hỗ trợ, xử lý lỗi kết nối/retry, giới hạn số phần tử mỗi job, tránh in dữ liệu cá nhân vào log, và cân nhắc tải trên Redis trong lúc scan.

### Vì sao không dùng `keys()` hoặc tải toàn bộ vào Java Collection?

`redis.keys("app:*")`, nơi được hỗ trợ, dùng `KEYS` cho keyspace và khác hoàn toàn `HSCAN` trong một Hash; với cơ sở dữ liệu lớn, có rủi ro chặn Redis.

Tương tự, dùng `redis.opsForHash().entries("app:user:42")` có thể tải toàn bộ Hash vào `Map` của Java, hữu ích khi dữ liệu nhỏ nhưng không phù hợp khi Hash rất lớn. `scan(...)` cho phép tiêu thụ từng phần, dù tổng số phần tử và thời gian xử lý vẫn có thể lớn.

### Trường hợp chỉ cần một số field

```java
String name = (String) redis.opsForHash().get("app:user:42", "name");

// Lấy đúng những field cần dùng, tránh đọc toàn bộ Hash.
java.util.List<Object> values =
    redis.opsForHash().multiGet("app:user:42",
        java.util.List.of("name", "plan"));
```

Ở đây `HGET`/`HMGET` thường là lựa chọn tốt hơn bất kỳ vòng `HSCAN` nào nếu ứng dụng biết trước chính xác field cần đọc. `List.of` cần Java 9 trở lên; nếu dự án dùng Java cũ hơn, chọn cách xây list tương thích.

## 12. Chiến lược hiệu năng và thiết kế dữ liệu

### 12.1. Vì sao HKEYS/HVALS nguy hiểm với Hash lớn?

Giả sử một Hash chứa 500.000 field, mỗi value dài trung bình 400 byte:

- `HKEYS` phải tạo một phản hồi chứa toàn bộ 500.000 tên field.
- `HVALS` phải trả tất cả 500.000 giá trị; riêng payload giá trị đã ở quy mô hàng trăm MB.
- `HGETALL` phải trả cả field và value, tạo payload lớn hơn.
- `HSCAN` có thể phân chia phần việc thành nhiều lệnh, giúp giới hạn phản hồi của phần lớn các batch và cho phép client xử lý dần.

Những con số chỉ nhằm mô tả quy mô; overhead thực tế phụ thuộc serializer, tên field, RESP và đặc điểm dữ liệu. `HSCAN` **không loại bỏ tổng lượng công việc** cần duyệt N field, chỉ thay đổi cách phân bổ công việc theo thời gian.

### 12.2. Không nên biến một Hash thành “database con” vô hạn

Tất cả field của một Hash nằm trong cùng **một key Redis**. Một Hash có hàng triệu field không tự động được chia thành nhiều slot trong Redis Cluster: key được gán vào một hash slot như các key khác.

Vì vậy một Hash cực lớn có thể gây:

- Phân bố dữ liệu không đều giữa các node Cluster.
- Hot key khi nhiều client cùng cập nhật một Hash.
- Khó quản lý dung lượng, TTL ở cấp key, backup và thời gian tác vụ nền.
- Chi phí xử lý lớn cho lệnh duyệt toàn bộ hoặc truyền giá trị nhiều MB.

Giải pháp có thể gồm tách Hash theo người dùng/ngày/nhóm đối tượng, giới hạn số field mỗi key, hoặc dùng các hệ thống lưu trữ có khả năng truy vấn/đánh chỉ mục thích hợp. Tuy nhiên, chia Hash thành nhiều key cũng làm tăng overhead tên key và ảnh hưởng thiết kế transaction; cần benchmark thay vì áp dụng tùy tiện.

### 12.3. TTL và cập nhật field

Thông thường `EXPIRE app:user:42 3600` đặt TTL cho **toàn bộ key Hash**. `HSET` và `HDEL` cập nhật field **không tự làm mới TTL của key**. Nếu Hash hết hạn, tất cả field của nó không còn truy cập được.

Redis mới hơn có các tính năng hạn dùng theo field với tập lệnh riêng, nhưng chúng **không thay thế ngữ nghĩa của `HKEYS`/`HVALS`/`HSCAN`** trong bài này và phải kiểm tra phiên bản. Nếu mục tiêu là giữ từng thuộc tính sống trong thời hạn riêng, hãy đánh giá tính năng/thiết kế phù hợp thay vì giả định `EXPIRE` tự gắn cho từng field.

### 12.4. Cần nhất quán mạnh hay chỉ cần khám phá?

| Mục tiêu | Hướng đi hợp lý |
| --- | --- |
| Hiển thị một hồ sơ Hash nhỏ | `HMGET`/`HGETALL` |
| Xem tên các field trong môi trường debug | `HKEYS` nếu Hash nhỏ |
| Tổng hợp giá trị từ Hash nhỏ | `HVALS` nếu không cần tên field |
| Batch xử lý Hash lớn, chấp nhận kết quả biến động | `HSCAN` và consumer idempotent |
| Liệt kê field bắt đầu bằng prefix | `HSCAN ... MATCH 'prefix:*'`; cân nhắc `NOVALUES` nếu đủ phiên bản |
| Báo cáo yêu cầu snapshot nhất quán/đối soát | Thiết kế snapshot hoặc nguồn dữ liệu khác có transaction, không phụ thuộc `HSCAN` |
| Truy vấn các field xác định | `HGET`/`HMGET`, tránh scan |

## 13. Thực hành theo từng bước trên Redis lab

Các lệnh dưới đây dành cho một Redis **test riêng**, không dùng dữ liệu người dùng thật.

### Bài thực hành A — Phân biệt keys, values và pairs

```bash
redis-cli DEL lab:hash:04
redis-cli HSET lab:hash:04 name Lan region south status active points 10
redis-cli HLEN lab:hash:04
redis-cli HKEYS lab:hash:04
redis-cli HVALS lab:hash:04
redis-cli HGETALL lab:hash:04
```

Hãy ghi lại field/value và giải thích vì sao việc `HKEYS` và `HVALS` cùng trả bốn phần tử **không cho phép** tự ghép từng phần tử theo chỉ số thành một map có bảo đảm.

### Bài thực hành B — Duyệt theo cursor

```bash
redis-cli HSCAN lab:hash:04 0 COUNT 2
```

Ghi lại cursor trong phản hồi. Nếu cursor khác `0`, gửi tiếp:

```text
HSCAN lab:hash:04 <cursor_nhận_được> COUNT 2
```

Tiếp tục cho đến khi Redis trả `0`. Hãy kiểm tra liệu lần đầu có trả hết bốn field dù `COUNT 2` hay không; đó là hành vi có thể xảy ra với Hash nhỏ được lưu dưới dạng compact encoding.

### Bài thực hành C — MATCH và kết quả rỗng

```bash
redis-cli HSET lab:hash:04 pref:lang vi pref:theme dark
redis-cli HSCAN lab:hash:04 0 MATCH 'pref:*' COUNT 2
```

Lặp tiếp từ cursor được trả nếu chưa về `0`. Ghi nhận liệu mỗi lần HSCAN có field khớp mẫu hay không; giải thích vì sao một batch rỗng **không đồng nghĩa** không còn field phù hợp.

### Bài thực hành D — NOVALUES nếu Redis hỗ trợ

```bash
# Chỉ chạy khi Redis >= 7.4 và có hỗ trợ tùy chọn này
redis-cli HSCAN lab:hash:04 0 MATCH 'pref:*' COUNT 100 NOVALUES
```

So sánh phản hồi với `HKEYS` và `HSCAN` thông thường. Điểm khác là `NOVALUES` chỉ lấy field theo cursor, không chuyển value về client.

### Bài thực hành E — Xử lý Hash biến động

Trong lúc một client đang lặp `HSCAN`, client khác thêm/xóa field trong cùng Hash:

```bash
redis-cli HSET lab:hash:04 transient:1 value1
redis-cli HDEL lab:hash:04 region
redis-cli HSET lab:hash:04 status inactive
```

Quan sát rằng vòng duyệt không phải snapshot. Không dựa vào một lần scan để quyết định số lượng phần tử “đúng tuyệt đối” khi writer vẫn thay đổi dữ liệu; muốn biết số field ở một thời điểm cụ thể, `HLEN` trả số lượng tại lúc lệnh đó thực thi, nhưng không khóa Hash chống thay đổi sau khi trả kết quả.

## 14. Những hiểu lầm thường gặp

| Hiểu nhầm | Sự thật |
| --- | --- |
| “HKEYS giống SCAN tất cả key Redis.” | `HKEYS` chỉ lấy tên **field của một Hash**; `SCAN` duyệt keyspace |
| “HVALS luôn trả các giá trị khác nhau.” | Hai field có thể có cùng value; kết quả có thể trùng |
| “Ghép HKEYS[i] với HVALS[i] sẽ đúng.” | Không có giao kèo thứ tự đồng nhất giữa hai phản hồi riêng |
| “HSCAN 0 COUNT 10 chắc chắn trả 10 field.” | `COUNT` là gợi ý, không phải số phần tử cố định |
| “HSCAN trả batch rỗng thì đã hết dữ liệu.” | Chỉ cursor trở về `0` mới báo vòng duyệt hoàn tất |
| “Cursor là vị trí thứ tự, có thể cộng 1.” | Cursor là token opaque; phải chuyển lại đúng giá trị Redis trả |
| “HSCAN chỉ trả mỗi field đúng một lần.” | Có thể xuất hiện field trùng; consumer cần idempotency |
| “MATCH lọc nội dung value.” | `MATCH` áp dụng cho tên field |
| “MATCH dùng index prefix nên chỉ đọc field khớp.” | Không có bảo đảm đó; duyệt và lọc vẫn tiêu thụ công việc |
| “NOVALUES hoạt động trên mọi phiên bản.” | Cần kiểm tra server hỗ trợ, ví dụ Redis 7.4+ |
| “HSCAN cho kết quả snapshot bất biến.” | Không có snapshot isolation khi Hash bị sửa trong lúc duyệt |
| “Cluster tự chia field của một Hash lớn ra nhiều node.” | Redis Cluster phân phối theo **key**/hash slot, không theo field |

## 15. Câu hỏi tự kiểm tra và bài tập vận dụng

1. Một Hash có 30 field. Lệnh nào phù hợp nhất nếu chỉ muốn liệt kê **tên field**? Nếu Hash có 3 triệu field thì lựa chọn thay đổi như thế nào?
2. Vì sao `HVALS` không thể thay thế `HGETALL` khi client cần dựng Map field → value?
3. Giả sử `HSCAN k 0 COUNT 100 MATCH 'pref:*'` trả cursor `27` và batch rỗng. Client nên dừng hay tiếp tục? Vì sao?
4. `HSCAN` trả cùng field hai lần trong một vòng. Bạn thiết kế consumer thế nào để tránh gửi thông báo trùng?
5. Một client xóa field trong lúc client khác đang HSCAN. Điều gì có thể xảy ra với kết quả? Có thể gọi nó là snapshot không?
6. `HSCAN k 0 NOVALUES` khác `HKEYS k` như thế nào về cấu trúc phản hồi và băng thông?
7. Một ứng dụng Java chỉ cần `name` và `plan`. Vì sao `HMGET` phù hợp hơn `HSCAN MATCH`?
8. Tại sao Hash nhiều triệu field có thể tạo hot key hoặc lệch tải Redis Cluster dù cluster có nhiều node?
9. Nếu key Hash có TTL 600 giây và ứng dụng gọi `HSET` cập nhật một field, thời hạn của key có tự trở thành 600 giây mới không?
10. Đề xuất cách triển khai batch migration Hash lớn sao cho chịu được cursor trùng, thay đổi đồng thời, lỗi kết nối, giới hạn memory và nhu cầu retry.

**Ghi nhớ:** `HKEYS` trả **toàn bộ tên field**, `HVALS` trả **toàn bộ value**, còn `HSCAN` duyệt **từng phần bằng cursor** và mặc định trả cặp field/value. Với Hash lớn, ưu tiên `HSCAN` và xử lý đúng cursor, `MATCH`, `COUNT`, dữ liệu trùng và thay đổi đồng thời; khi chỉ cần field và phiên bản Redis hỗ trợ, cân nhắc `NOVALUES`. Hãy chọn lệnh theo quy mô Hash, yêu cầu nhất quán và kiểu dữ liệu cần đọc, thay vì luôn lấy toàn bộ Hash rồi xử lý tại Java.
