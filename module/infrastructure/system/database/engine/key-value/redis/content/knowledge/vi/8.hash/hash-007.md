# Lựa chọn Hash, nhiều khóa String hoặc tài liệu JSON trong Redis

## 1. Bài toán: cùng một thực thể, nhiều cách lưu trữ

Redis hỗ trợ nhiều cấu trúc dữ liệu, nhưng việc lựa chọn không chỉ dựa vào kiểu dữ liệu ban đầu trong Java. Cùng một hồ sơ người dùng có thể được lưu bằng **một Hash**, **nhiều String key**, **một String chứa JSON**, hoặc **một tài liệu RedisJSON** nếu máy chủ đã có chức năng tương ứng. Mỗi phương án ảnh hưởng tới cách đọc từng trường, cập nhật, đặt TTL, xử lý đồng thời, dung lượng bộ nhớ và số lần trao đổi qua mạng.

Giả sử hồ sơ có dữ liệu logic:

~~~json
{
  "userId": "u42",
  "displayName": "Lan",
  "countryCode": "VN",
  "loyaltyPoints": 120,
  "preferences": {
    "theme": "dark",
    "language": "vi"
  }
}
~~~

Ứng dụng có ba tình huống sử dụng: mỗi request hiển thị tên và quốc gia; khi mua hàng, tăng điểm tích lũy; khi mở trang cài đặt, đọc hoặc thay đổi cả `preferences`. Cấu trúc lưu trữ tốt cần tối ưu cho **tần suất và tính chất của các thao tác này**, không chỉ cho việc biến object thành byte.

Sau bài học thuộc chương **Hash**, bạn có thể:

1. Mô tả sự khác biệt giữa Redis Hash, nhiều key String, JSON nằm trong String và RedisJSON.
2. Chọn cấu trúc theo thao tác đọc/ghi, TTL, tính nguyên tử, kích thước dữ liệu và khả năng triển khai.
3. Biết dùng `HSET`, `HGET`, `HMGET`, `HINCRBY`, `GET`, `MGET` và các lệnh JSON khi phù hợp.
4. Giải thích các lỗi thường gặp: `WRONGTYPE`, mất TTL, cập nhật ghi đè, `CROSSSLOT` và big key.
5. Xây dựng quy trình đo đạc, chuyển đổi schema và dùng Java client một cách nhất quán.

## 2. Bốn phương án cần phân biệt

| Phương án | Hình thức lưu | Điểm mạnh chính | Chi phí / giới hạn chính |
|---|---|---|---|
| **Một Redis Hash** | Một key; nhiều field → value | Đọc/cập nhật field riêng; số lệnh thấp; có `HINCRBY` | Chủ yếu là cấu trúc field–value phẳng; TTL thường gắn với cả key; Hash quá lớn có chi phí |
| **Nhiều String key** | Một key cho mỗi thuộc tính | Từng thuộc tính có TTL, quy tắc truy cập hoặc vòng đời riêng | Nhiều key hơn, thêm metadata; phải phối hợp nhiều key khi cần nhất quán |
| **Một String chứa JSON** | Một key; value là chuỗi JSON được mã hóa | Đơn giản, dễ di chuyển giữa dịch vụ; đọc cả object bằng `GET` | Cập nhật một field thường phải đọc–parse–ghi lại toàn bộ JSON |
| **RedisJSON** | Một key có kiểu dữ liệu tài liệu JSON do module/chức năng hỗ trợ | Truy cập đường dẫn JSON, cập nhật một nhánh; mô hình lồng nhau | Cần RedisJSON khả dụng; có chi phí riêng về bộ nhớ, CPU và vận hành |

**Phân biệt quan trọng:** `SET profile '{"name":"Lan"}'` chỉ lưu một **Redis String chứa văn bản JSON**. Nó không tự tạo tài liệu RedisJSON, không cho phép `JSON.GET` trên key String đó và không tự cung cấp chỉ mục tìm kiếm theo trường.

RedisJSON cung cấp các lệnh như `JSON.SET`, `JSON.GET` và `JSON.NUMINCRBY` khi môi trường Redis có hỗ trợ. Trước khi chọn, xác minh phiên bản, gói triển khai, quyền sử dụng các lệnh và khả năng tương thích của client. Redis OSS chỉ với những lệnh cốt lõi không mặc định có RedisJSON.

## 3. Phương án A — Một Hash cho một thực thể

### 3.1. Ví dụ cấu trúc và thao tác

Một Hash có các trường cấp một:

~~~text
Key: app:profile:{u42}:hash
Type: hash
Fields:
  display_name     -> "Lan"
  country_code     -> "VN"
  loyalty_points   -> "120"
  preferences_json -> "{\"theme\":\"dark\",\"language\":\"vi\"}"
~~~

Trong ví dụ này, `preferences_json` là **JSON dạng văn bản nằm trong một Hash field**, không phải object lồng nhau mà Redis tự hiểu. Các field của Hash chứa dữ liệu byte; ứng dụng chịu trách nhiệm diễn giải định dạng.

Thực hành trên Redis dùng để học:

~~~redis
HSET app:lab:profile:{u42}:hash display_name "Lan" country_code "VN" loyalty_points 120 preferences_json "{\"theme\":\"dark\",\"language\":\"vi\"}"
HGET app:lab:profile:{u42}:hash display_name
HMGET app:lab:profile:{u42}:hash display_name country_code
HINCRBY app:lab:profile:{u42}:hash loyalty_points 10
HGET app:lab:profile:{u42}:hash loyalty_points
HLEN app:lab:profile:{u42}:hash
~~~

Kết quả chính: `HGET` trả giá trị của một field, `HMGET` trả giá trị các field theo thứ tự yêu cầu, `HINCRBY` tăng `loyalty_points` thành `130`, còn `HLEN` trả số lượng field.

Lệnh `HSET` có thể đặt **nhiều cặp field/value trong một lần gọi** và được Redis thực thi như một lệnh nguyên tử. Nếu ứng dụng thay `display_name` và `country_code` cùng một lần `HSET`, client khác không quan sát được trạng thái nằm giữa hai cập nhật trong chính lệnh đó.

### 3.2. Lợi thế khi chủ yếu đọc và sửa một vài trường

Giả sử API gọi 10.000 lần/phút để hiển thị tên và quốc gia. Với Hash, có thể dùng một `HMGET`:

~~~redis
HMGET app:lab:profile:{u42}:hash display_name country_code
~~~

Không cần tải `preferences_json` và các field khác chỉ để hiển thị hai chuỗi nhỏ. Một số phép cập nhật số nguyên có thể thực hiện nguyên tử bằng `HINCRBY`; nếu chỉ thay một field, `HSET` không phải ghi lại toàn bộ object JSON.

Điều đó thường hữu ích với hồ sơ, feature flags theo thực thể, bộ đếm thuộc tính, thông tin cache phẳng hoặc trạng thái có nhiều field được đọc độc lập.

### 3.3. Hash không phải “object Java tự động”

Các field/value trong Hash về cơ bản là chuỗi byte. Redis không tự kiểm tra rằng `country_code` chỉ có hai ký tự hay `loyalty_points` luôn dương. `HINCRBY` sẽ báo lỗi nếu value hiện tại không phải số nguyên hợp lệ. Ứng dụng vẫn cần schema, validation, đơn vị đo, quy tắc codec và versioning.

Các thao tác đọc:

~~~redis
HEXISTS app:lab:profile:{u42}:hash display_name
HGET app:lab:profile:{u42}:hash missing_field
HGETALL app:lab:profile:{u42}:hash
HSTRLEN app:lab:profile:{u42}:hash display_name
~~~

`HGET` trả nil/null khi field không tồn tại; một field chứa chuỗi rỗng vẫn là field **có tồn tại**. `HEXISTS` giúp phân biệt hai trường hợp. `HSTRLEN` đo byte của field value, không phải số ký tự Unicode.

**Tránh `HGETALL` trên Hash cực lớn** chỉ để đọc một hai field. `HGETALL` có chi phí tăng theo số field và kích thước phản hồi. Khi cần duyệt một Hash lớn, cân nhắc `HSCAN` theo cursor, xử lý trùng lặp và hiểu rằng việc quét không tạo snapshot nhất quán.

## 4. Phương án B — Nhiều key String cho từng thuộc tính

### 4.1. Ví dụ tách từng key

~~~text
app:profile:{u42}:display_name  -> "Lan"
app:profile:{u42}:country_code  -> "VN"
app:profile:{u42}:points        -> "120"
app:profile:{u42}:prefs         -> JSON hoặc byte tùy quy ước
~~~

Các lệnh thường dùng:

~~~redis
SET app:lab:profile:{u42}:display_name "Lan" EX 3600
SET app:lab:profile:{u42}:country_code "VN" EX 3600
SET app:lab:profile:{u42}:points 120 EX 3600
MGET app:lab:profile:{u42}:display_name app:lab:profile:{u42}:country_code
INCRBY app:lab:profile:{u42}:points 10
TTL app:lab:profile:{u42}:display_name
TTL app:lab:profile:{u42}:points
~~~

Mỗi thuộc tính là một Redis key độc lập. Mô hình này phù hợp khi một số thuộc tính có **TTL riêng**, quyền truy cập riêng, tải ghi rất khác nhau hoặc cần sử dụng lệnh của kiểu dữ liệu khác. Ví dụ, token tạm có TTL rất ngắn trong khi phần cài đặt người dùng lưu lâu hơn.

Ưu điểm khác: nếu `points` phải là bộ đếm String, ứng dụng có thể dùng `INCRBY` mà không cần xử lý các field khác. Tuy nhiên, nếu thuộc tính đều được đọc cùng lúc và có cùng vòng đời, nhiều key có thể chỉ làm tăng số key, overhead bộ nhớ và việc quản lý.

### 4.2. MGET/MSET và ranh giới nguyên tử

`MGET` cho phép đọc nhiều String key trong một round trip, và `MSET` ghi nhiều String key bằng một lệnh. Trong Redis standalone, các lệnh nhiều key đó được xử lý nguyên tử tại server trong phạm vi một lệnh.

Điều cần lưu ý:

- `MGET` chỉ thích hợp cho các key có giá trị kiểu String; key tồn tại với kiểu khác có thể trả nil cho vị trí tương ứng, nên cần theo dõi schema đúng.
- `MSET` ghi đè giá trị của các key đích và có thể **xóa TTL đã gắn với các key bị ghi đè**. Đừng dùng `MSET` rồi mặc định TTL cũ được giữ.
- Nhiều lệnh `SET` riêng biệt, kể cả được gửi qua pipeline, **không trở thành một thao tác nguyên tử** chỉ vì client gửi cùng đợt.
- `MGET`/`MSET` không tự động đảm bảo tính nhất quán với database bên ngoài.

Trong **Redis Cluster**, các lệnh multi-key thông thường như `MGET`/`MSET` yêu cầu các key được xử lý cùng một hash slot. Nếu cần thao tác nhiều thuộc tính của cùng user, quy ước `{u42}` trong tên key giúp chúng cùng slot. Đừng dùng một hash tag chung như `{profiles}` cho mọi user vì sẽ dồn tải lên một slot.

### 4.3. Chi phí thiết kế cần cân nhắc

Mỗi Redis key có metadata, thông tin expiration (nếu có), và overhead cấp phát. Nếu mỗi user có 20 thuộc tính, chuyển một Hash thành 20 key String tạo thêm rất nhiều entry trong keyspace khi số user lớn. Việc xóa toàn bộ một hồ sơ, gia hạn TTL đồng bộ hoặc thống kê số hồ sơ cũng phức tạp hơn.

Tuy vậy, **nhiều String key không luôn chậm hơn Hash**. Nếu một thuộc tính riêng biệt có tần suất đọc rất cao và có cache policy riêng, key độc lập có thể phù hợp. Kết luận cần dựa trên số key, phân bố kích thước, thao tác thực tế và số liệu.

## 5. Phương án C — Một Redis String chứa tài liệu JSON

### 5.1. Ví dụ lưu object như một blob

~~~redis
SET app:lab:profile:{u42}:json "{\"userId\":\"u42\",\"displayName\":\"Lan\",\"countryCode\":\"VN\",\"loyaltyPoints\":120,\"preferences\":{\"theme\":\"dark\",\"language\":\"vi\"}}" EX 3600
GET app:lab:profile:{u42}:json
TYPE app:lab:profile:{u42}:json
STRLEN app:lab:profile:{u42}:json
~~~

`TYPE` trả `string`, kể cả khi nội dung giống JSON hợp lệ. Redis core không kiểm tra schema JSON, không hiểu `preferences.theme` và không có lệnh `HGET` trên key đó.

Cách này có ưu điểm khi ứng dụng thường đọc/ghi **toàn bộ tài liệu**; có một key và một TTL, thao tác cache-aside đơn giản, dễ vận chuyển qua nhiều ngôn ngữ nhờ JSON UTF-8. Có thể dùng JSON trong String để cache kết quả API, cấu hình nhỏ hoặc snapshot.

### 5.2. Cập nhật một trường: vấn đề đọc–sửa–ghi

Giả sử hai request cùng đọc tài liệu tại revision 5. Request A đổi `displayName`, request B tăng `loyaltyPoints`. Cả hai cùng parse JSON, sửa object rồi gọi `SET`:

~~~mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: GET JSON (revision 5)
    R-->>A: profile rev 5
    B->>R: GET JSON (revision 5)
    R-->>B: profile rev 5
    A->>R: SET JSON (đổi displayName)
    R-->>A: OK
    B->>R: SET JSON (đổi loyaltyPoints)
    R-->>B: OK
    Note over R: Có thể mất thay đổi displayName của A
~~~

Đây là lost update. `SET` là nguyên tử **ở thời điểm ghi toàn bộ value**, nhưng chuỗi thao tác `GET → parse → mutate → SET` không nguyên tử.

Các lựa chọn để xử lý:

- Nếu dữ liệu là cache tái dựng được, cập nhật nguồn sự thật và **xóa cache** để lần đọc sau tái tạo.
- Nếu cần đọc–sửa–ghi có điều kiện, dùng `WATCH` + `MULTI`/`EXEC` hoặc cơ chế compare-and-set thích hợp để phát hiện key đã thay đổi rồi thử lại.
- Nếu cập nhật một trường thường xuyên và cần tính nguyên tử tiện lợi, cân nhắc chuyển sang Hash với `HSET`/`HINCRBY` hoặc RedisJSON nếu tính năng sẵn có.
- Nếu object rất lớn, tránh cứ thay đổi một thuộc tính mà phải tải, parse và gửi lại toàn bộ value.

Khi dùng `SET` để ghi JSON mới, cần lưu ý **TTL**: `SET` thông thường thay giá trị đồng thời bỏ expiration hiện có; có thể dùng `EX`/`PX` để đặt TTL mới hoặc `KEEPTTL` khi môi trường hỗ trợ và muốn giữ thời điểm hết hạn cũ.

## 6. Phương án D — Tài liệu RedisJSON

### 6.1. JSON thực sự là kiểu dữ liệu do RedisJSON cung cấp

**RedisJSON** cung cấp các lệnh để lưu, đọc và sửa tài liệu theo đường dẫn JSONPath. Ví dụ trong môi trường **đã có RedisJSON**:

~~~redis
JSON.SET app:lab:profile:{u42}:doc $ '{"userId":"u42","displayName":"Lan","countryCode":"VN","loyaltyPoints":120,"preferences":{"theme":"dark","language":"vi"}}'
JSON.GET app:lab:profile:{u42}:doc $
JSON.GET app:lab:profile:{u42}:doc $.preferences.theme
JSON.SET app:lab:profile:{u42}:doc $.preferences.theme '"light"'
JSON.NUMINCRBY app:lab:profile:{u42}:doc $.loyaltyPoints 10
~~~

Dấu `$` trong ví dụ là đường dẫn gốc theo cú pháp JSONPath của RedisJSON; `$.preferences.theme` định vị trường lồng nhau. Khi gán một JSON string, giá trị phải được biểu diễn như **chuỗi JSON hợp lệ** (ví dụ `'"light"'` bao gồm dấu nháy kép bên trong payload).

RedisJSON cho phép thao tác vào nhánh mà client không cần tự `GET` toàn bộ rồi `SET` toàn bộ như String JSON. Tuy nhiên, các lệnh này vẫn tiêu tốn CPU/bộ nhớ; việc sửa một mảng lớn hoặc truy vấn JSONPath phức tạp có thể đắt. Đặc tính phản hồi của `JSON.GET` có thể phụ thuộc cú pháp path và phiên bản.

RedisJSON **không mặc định nghĩa là đã có chỉ mục tìm kiếm**. Muốn truy vấn tài liệu theo nhiều điều kiện, thường phải thiết kế thêm Redis Search / Query Engine và index phù hợp nếu nền tảng hỗ trợ; lưu JSON đơn thuần không tự tạo index.

### 6.2. Khi nào RedisJSON đáng cân nhắc?

RedisJSON phù hợp khi:

- Dữ liệu có **cấu trúc lồng nhau**, mảng hoặc object mà ứng dụng thường sửa một nhánh.
- Nhiều dịch vụ cần truy cập các đường dẫn cụ thể trong tài liệu.
- Hệ sinh thái và Redis deployment hiện tại hỗ trợ chức năng JSON, client, backup/restore và quan sát phù hợp.
- Chi phí bộ nhớ, độ trễ và complexity đã được đo với dữ liệu thật.

RedisJSON có thể **không phải** lựa chọn tốt nếu payload rất đơn giản (vài cặp field/value), toàn bộ tài liệu luôn được đọc một lần, hoặc môi trường Redis cần dùng chỉ có lệnh core. Trong những trường hợp này Hash hoặc String JSON có thể dễ vận hành hơn.

**Không giả định RedisJSON có cùng giới hạn tài nguyên hay biểu diễn bộ nhớ như Redis String**. Tài liệu có thể tồn tại dưới cấu trúc nội bộ, và hiệu năng phụ thuộc cấu trúc/phiên bản. Hãy kiểm thử `JSON.GET`/`JSON.SET` trên môi trường tương ứng trước khi chọn cho production.

## 7. So sánh theo mẫu truy cập thực tế

| Nhu cầu | Hash | Nhiều String | String JSON | RedisJSON |
|---|---|---|---|---|
| Đọc 1–3 field của một thực thể | `HGET`, `HMGET` rất thuận tiện | `GET`, `MGET` thuận tiện nhưng nhiều key | Thường phải `GET` toàn bộ và parse | `JSON.GET` theo path |
| Đọc toàn bộ dữ liệu nhỏ | `HGETALL` nếu số field ít | `MGET` nếu cùng slot trong Cluster | `GET` một lần, parse JSON | `JSON.GET` toàn tài liệu |
| Tăng một field số nguyên | `HINCRBY` | `INCRBY` trên key riêng | Đọc–sửa–ghi; cần kiểm soát concurrency | `JSON.NUMINCRBY` nếu JSON type/path phù hợp |
| Sửa một thuộc tính đơn giản | `HSET` | `SET` | Thường cần ghi lại cả JSON | `JSON.SET` theo path |
| Dữ liệu lồng nhau, mảng | Serialize phần lồng trong field | Tách key hoặc serialize | Tự nhiên cho JSON nhưng cần parse cả object | Hỗ trợ đường dẫn JSON |
| TTL cho cả hồ sơ | `EXPIRE` trên key Hash | Đặt và đồng bộ TTL cho từng key | `SET EX`/`EXPIRE` trên một key | `EXPIRE` trên key JSON |
| TTL từng thuộc tính | Phụ thuộc hỗ trợ hash-field TTL ở phiên bản Redis; cần xác minh | Mỗi key có TTL riêng | Không có TTL riêng cho trường bên trong chuỗi JSON | TTL key; TTL subpath không được mặc định hỗ trợ |
| Bộ nhớ khi rất nhiều field nhỏ | Có thể tốt nhờ mã hóa nội bộ gọn | Nhiều key làm tăng metadata | Có chi phí tên field trong text JSON | Phụ thuộc cấu trúc tài liệu, cần đo |
| Chạy trên Redis chỉ có core commands | Có | Có | Có | Cần hỗ trợ RedisJSON |
| Mối lo chính | Big Hash, TTL chung, schema phẳng | Số key/TTL/đa key | Whole-document rewrite, lost update | Phụ thuộc module, CPU/RAM và JSONPath |

Bảng này là **hướng dẫn quyết định**, không phải bảng xếp hạng hiệu năng tuyệt đối. Ví dụ Hash có thể rất tiết kiệm bộ nhớ cho nhiều field nhỏ, nhưng một Hash chứa hàng triệu field vẫn là big key, khiến lệnh `HGETALL`, xóa hoặc duyệt toàn bộ có chi phí lớn.

## 8. TTL: khác biệt có thể quyết định thiết kế

TTL trả lời câu hỏi “**cái gì hết hạn cùng nhau?**”.

### 8.1. TTL cấp key

Redis thông thường đặt TTL ở cấp **key**:

~~~redis
HSET app:lab:session:{s42}:hash user_id u42 last_seen 1700000000
EXPIRE app:lab:session:{s42}:hash 1800
TTL app:lab:session:{s42}:hash
~~~

Nếu key Hash hết hạn, toàn bộ field của Hash biến mất. `HSET` trên Hash đã tồn tại **thường giữ TTL của chính key**; khi `HSET` tạo một Hash hoàn toàn mới, key đó chưa có TTL nếu không đặt thêm.

Đây là hai lệnh riêng, vì vậy thao tác `HSET` rồi `EXPIRE` có **khoảng trống** nếu client bị ngắt giữa chừng. Khi yêu cầu “khởi tạo và đặt TTL nguyên tử”, có thể dùng Lua script ngắn hoặc cơ chế transaction phù hợp. Không dựa vào việc pipeline hai lệnh là đủ để có atomicity.

Với String JSON, có thể sử dụng một lệnh để ghi và đặt TTL:

~~~redis
SET app:lab:session:{s42}:json '{"userId":"u42","active":true}' EX 1800
~~~

Với nhiều String key, mỗi key có TTL riêng nên phải quyết định các mốc hết hạn có cần đồng bộ chính xác hay được phép khác nhau.

### 8.2. Hash field expiration trên một số phiên bản

Từ **Redis 7.4**, Redis bổ sung cơ chế hết hạn từng field của Hash (nhóm lệnh `HEXPIRE`, `HPEXPIRE` và các lệnh liên quan, tùy phiên bản/triển khai). Nếu tính năng này có mặt và phù hợp, lựa chọn Hash không nhất thiết đồng nghĩa tất cả field luôn có chung TTL.

Nhưng cần xác minh **phiên bản server, cách cập nhật field ảnh hưởng tới expiration, chính sách mã hóa, quyền lệnh và client support**. TTL của chính key Hash vẫn áp dụng cho cả Hash: khi key hết hạn, không field nào còn tồn tại dù TTL riêng của field từng dài hơn.

Ví dụ với Redis hỗ trợ `HEXPIRE`:

~~~redis
HSET app:lab:profile:{u42}:hash verification_code "123456"
HEXPIRE app:lab:profile:{u42}:hash 300 FIELDS 1 verification_code
~~~

Ví dụ chỉ minh họa cú pháp cấu hình hạn field; không nên đặt mã xác thực thật ở ví dụ dùng chung và không giả định mọi server Redis đều nhận `HEXPIRE`.

### 8.3. Không kéo dài TTL ngoài chủ ý

Khi sửa một String bằng `SET`, expiration cũ thường bị xóa trừ khi có tùy chọn phù hợp. Khi cập nhật nhiều key qua `MSET`, không thể giả định TTL từng key vẫn nguyên. Khi đọc/cập nhật RedisJSON, kiểm tra hành vi expiration của các lệnh JSON trên phiên bản đang dùng.

Với cache hoặc session, xác định rõ **fixed expiration** hay **sliding expiration**. Một phần dữ liệu phiên sống lâu hơn chính phiên đăng nhập có thể gây lỗi nghiệp vụ hoặc bảo mật.

## 9. Atomicity: một lệnh an toàn tới đâu?

### 9.1. Những điều một lệnh Redis có thể đảm bảo

Redis thực thi từng lệnh một cách nguyên tử đối với các lệnh khác trên cùng instance, ví dụ:

- Một lệnh `HSET key fieldA valueA fieldB valueB` cập nhật hai field mà client khác không chen lệnh vào giữa.
- Một `HINCRBY` tăng field số nguyên mà không có khoảng đọc–ghi riêng tại client.
- Một `SET key json EX 600` ghi value và TTL trong cùng lệnh.
- Một `MSET` ghi nhiều String key trong phạm vi một lệnh ở nơi lệnh multi-key được cho phép.
- Một `JSON.SET` thay giá trị tại path theo hành vi của RedisJSON trong một lệnh.

Điều này **không bảo đảm** rằng nhiều lệnh liên tiếp từ ứng dụng Java sẽ tạo ra một transaction nghiệp vụ. Ví dụ, `HSET` rồi `EXPIRE` chưa đủ nguyên tử, và `HGET` rồi `HSET` vẫn có thể làm mất cập nhật nếu nhiều writer cạnh tranh.

### 9.2. WATCH/MULTI/EXEC, Lua và cập nhật có điều kiện

Khi cần kiểm soát revision:

1. Đọc dữ liệu cùng version/revision.
2. Đảm bảo writer khác chưa sửa key trong lúc chuẩn bị cập nhật.
3. Ghi phiên bản mới hoặc retry khi phát hiện conflict.

Có thể dùng `WATCH` + `MULTI`/`EXEC` cho optimistic concurrency, hoặc một Lua script ngắn để kiểm tra điều kiện và cập nhật cùng lúc. Các thao tác đa key trong Redis Cluster phải tôn trọng hash slot; script cũng phải khai báo key đúng qua `KEYS`. Nếu cần transaction với hệ thống bên ngoài Redis, phải thiết kế ranh giới nhất quán riêng.

### 9.3. Idempotency và retry

Khi client Java timeout, không thể luôn biết lệnh đã được Redis xử lý hay chưa. Retry `HINCRBY` hoặc `INCRBY` có thể tăng **hai lần**; đây là vấn đề idempotency, không phải khác biệt giữa Hash và String.

Với thao tác cần áp dụng đúng một lần, cần event ID/idempotency key và điều kiện kiểm tra–ghi nguyên tử. Nếu dữ liệu là cache và có thể tái tạo từ nguồn chính, cách tốt hơn đôi khi là invalidation rồi refresh.

## 10. Redis Cluster, namespace và bố trí key

### 10.1. Đặt tên để cùng entity có thể được thao tác cùng slot

So sánh:

~~~text
Một Hash:
  app:profile:{u42}:hash

Nhiều String:
  app:profile:{u42}:display_name
  app:profile:{u42}:country_code
  app:profile:{u42}:points

String JSON:
  app:profile:{u42}:json

RedisJSON:
  app:profile:{u42}:doc
~~~

Phần `{u42}` là **hash tag**. Trong Redis Cluster, các key có cùng nội dung bên trong ngoặc nhọn đầu tiên hợp lệ có thể được ánh xạ vào cùng hash slot. Nhờ đó, khi cần `MGET`/`MSET` hoặc transaction/script nhiều key của **cùng user**, chúng có thể đáp ứng điều kiện cùng slot.

**Không đưa mọi user về một tag `{profile}`**; điều này có thể dồn toàn bộ hồ sơ lên một hash slot. Dùng tag theo thực thể mà nghiệp vụ cần xử lý cùng nhau.

### 10.2. Khi chỉ cần một Hash hoặc một tài liệu

Một Hash hoặc tài liệu JSON chỉ sử dụng **một Redis key** cho toàn thực thể. Các thao tác một key không gặp vấn đề `CROSSSLOT` giữa nhiều thuộc tính. Tuy nhiên, việc gom quá nhiều dữ liệu nóng vào một key có thể gây mất cân bằng tải: trong Redis Cluster, một key không tự tách ra nhiều shard để xử lý song song.

Nếu một user hoặc tenant cực lớn có hàng triệu field và lưu lượng truy cập dồn lên một key, cần xem lại cách chia dữ liệu theo nhóm, theo cửa sổ thời gian hoặc theo thực thể con.

## 11. Bộ nhớ, kích thước và hiệu năng thực tế

### 11.1. Chênh lệch bộ nhớ không chỉ là kích thước payload

Redis Hash nhỏ với field/value ngắn có thể dùng biểu diễn nội bộ gọn, trong khi nhiều String key có thêm metadata cho mỗi key. Tuy nhiên, khi Hash vượt ngưỡng hoặc dữ liệu thay đổi hình dạng, cách biểu diễn nội bộ có thể khác. RedisJSON cũng có overhead để quản lý cây tài liệu, còn JSON văn bản lặp lại tên field trong payload.

Không thể khẳng định một quy tắc như “Hash luôn tiết kiệm 50% RAM”. Đo trong **đúng phiên bản Redis và phân bố dữ liệu** mà hệ thống dùng.

Ví dụ lệnh quan sát có kiểm soát:

~~~redis
MEMORY USAGE app:lab:profile:{u42}:hash
MEMORY USAGE app:lab:profile:{u42}:json
HLEN app:lab:profile:{u42}:hash
HSTRLEN app:lab:profile:{u42}:hash display_name
STRLEN app:lab:profile:{u42}:json
INFO memory
~~~

`MEMORY USAGE` đo ước lượng bộ nhớ Redis cấp phát cho một key/value, có thể gồm overhead; `STRLEN`/`HSTRLEN` đo độ dài **byte của nội dung String/field**. Chúng không phải đại lượng tương đương. Khi đo RedisJSON, dùng công cụ và khả năng quan sát phù hợp với môi trường có hỗ trợ JSON.

### 11.2. Big key và phản hồi lớn

- Với Hash lớn, `HGETALL` có thể trả quá nhiều field. Dùng `HMGET` cho các field đã biết, hoặc `HSCAN` khi thực sự cần duyệt.
- Với nhiều String key, `MGET` danh sách rất dài có thể tạo response lớn; tách lô nếu cần.
- Với String JSON, `GET` phải chuyển toàn bộ blob qua mạng dù client chỉ quan tâm một trường.
- Với RedisJSON, query path và kích thước mảng/tài liệu vẫn tiêu tốn bộ nhớ và CPU; `JSON.GET key $` trên một tài liệu lớn có thể có phản hồi lớn.

Mục tiêu tối ưu không chỉ là **ít byte lưu nhất**, mà còn là tổng chi phí đọc, ghi, network, CPU, bộ nhớ của client, latency p95/p99, replication và persistence.

### 11.3. Thiết kế thử nghiệm so sánh có ý nghĩa

Để quyết định trên dữ liệu thật, thử cùng số lượng thực thể và cùng tập trường trong môi trường tương đương:

| Chỉ số | Cách đánh giá |
|---|---|
| Tổng RAM | `INFO memory` trước/sau khi nạp cùng tập dữ liệu; đối chiếu `MEMORY USAGE` mẫu |
| Đọc field | Latency và bytes trả về cho `HMGET`, `MGET`, `GET` JSON, `JSON.GET` path |
| Đọc toàn tài liệu | Latency và kích thước phản hồi khi lấy đủ object |
| Cập nhật field | Throughput và p95/p99 khi sửa một thuộc tính có contention |
| TTL/eviction | Số key hết hạn, cache miss, tài nguyên giải phóng, hành vi khi thiếu RAM |
| Tính nhất quán | Lost update, sai revision, retry trùng, xung đột khi rolling deploy |
| Vận hành | Khả năng backup/restore, client support, xử lý schema lỗi, quyền lệnh |

Không đo chỉ một lệnh trên vài key rồi kết luận cho production. Hãy dùng dữ liệu có phân bố kích thước tương tự, tỷ lệ read/write thực tế và theo dõi tài nguyên server lẫn client.

## 12. Ví dụ Java với Jedis: đọc và sửa Hash, String JSON

Đoạn sau minh họa Java cùng Redis core; giả sử đã thêm dependency Jedis tương thích, có Redis dành cho học tập ở `127.0.0.1:6379` và không yêu cầu xác thực. Với môi trường thực tế, sử dụng pool, timeout, ACL/TLS và codec theo cấu hình ứng dụng.

~~~java
import java.util.List;
import java.util.Map;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.SetParams;

public class ProfileStorageExamples {
    public static void main(String[] args) {
        String hashKey = "app:lab:profile:{u42}:hash";
        String jsonKey = "app:lab:profile:{u42}:json";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            // A: Hash phẳng, thao tác theo từng field.
            jedis.hset(hashKey, Map.of(
                "display_name", "Lan",
                "country_code", "VN",
                "loyalty_points", "120"
            ));
            jedis.expire(hashKey, 600);

            List<String> smallView =
                jedis.hmget(hashKey, "display_name", "country_code");
            long newPoints = jedis.hincrBy(hashKey, "loyalty_points", 10);
            System.out.println(smallView + ", points=" + newPoints);

            // C: JSON chỉ là một Redis String; Jedis không tự parse object.
            String json = "{\"userId\":\"u42\",\"displayName\":\"Lan\","
                + "\"countryCode\":\"VN\",\"loyaltyPoints\":120}";
            jedis.set(jsonKey, json, SetParams.setParams().ex(600));

            String storedJson = jedis.get(jsonKey);
            System.out.println(storedJson);

            // Xóa đúng các key lab, không xóa key production.
            jedis.del(hashKey, jsonKey);
        }
    }
}
~~~

**Điểm cần nhìn ra:**

- Hash cho phép `hmget` hai field và `hincrBy` điểm nguyên tử.
- JSON String được ghi và đặt TTL trong **một** lệnh `SET EX`.
- Nếu phải sửa `loyaltyPoints` ở `storedJson`, cần parser JSON, thao tác chuyển đổi rồi ghi JSON mới; phải xử lý concurrent update, schema và TTL.
- Nếu Redis là Cluster, kết nối Jedis standalone ở đây không thay cho Redis Cluster client. Nếu RedisJSON chưa được cài, các lệnh `JSON.*` không chạy được chỉ vì có Jedis.

Không lưu thẳng một object Java bằng Java native serialization mặc định rồi coi đó là JSON. Cần serializer có hợp đồng schema/encoding rõ ràng. Với dữ liệu do nhiều hệ thống cùng xử lý, UTF-8 và versioning giúp giảm lỗi tương thích.

## 13. Tình huống lựa chọn theo nghiệp vụ

### 13.1. Hồ sơ người dùng có 15 field phẳng

Yêu cầu: đa số request chỉ đọc tên, avatar URL và ngôn ngữ; một vài field được cập nhật riêng, tất cả có TTL chung. **Hash** là ứng viên tốt: `HMGET` lấy đúng field, `HSET` sửa field, ít key cho mỗi hồ sơ. Cần theo dõi tổng kích thước Hash và thời điểm hết hạn.

### 13.2. Feature flags có TTL không giống nhau

Yêu cầu: mỗi flag có tuổi thọ, nguồn cập nhật và số lần đọc khác nhau; flag A cần hết hạn sau 30 giây, flag B sau một ngày. **Nhiều String key** có thể dễ quản lý nếu mỗi flag là một đơn vị độc lập. Hash có field-level expiration trong một số Redis mới hơn cũng đáng khảo sát nếu hạ tầng hỗ trợ; nhưng phải so sánh complexity và hành vi update.

### 13.3. Cache kết quả một HTTP API

Yêu cầu: phần lớn request lấy toàn bộ payload JSON 3 KiB, ít sửa từng field, có thể tái dựng từ database. **String JSON** với `SET EX` là phương án đơn giản. Có thể dùng version trong key khi schema thay đổi. Invalidating key khi dữ liệu nguồn cập nhật thường dễ hơn cố đồng bộ nhiều field cache.

### 13.4. Cấu hình lồng nhau thường đổi một nhánh

Yêu cầu: tài liệu JSON có nhiều object và array; API hay đổi `preferences.notification.channels` nhưng ít cần lấy toàn bộ. Nếu môi trường đã có RedisJSON, thử `JSON.SET` theo path và đo latency/bộ nhớ. Nếu không, cân nhắc tách những nhánh truy cập nóng thành Hash/keys, hoặc giữ JSON String và cập nhật theo revision.

### 13.5. Điểm thưởng và dữ liệu tài chính

Điểm thưởng nguyên có thể dùng `HINCRBY` trong Hash hoặc `INCRBY` trên một String, tùy TTL và pattern truy cập. Với tiền, dùng **đơn vị nguyên nhỏ nhất** hoặc kho giao dịch có số thập phân chính xác; chọn Hash/JSON không tự giải quyết yêu cầu số học và kiểm toán.

### 13.6. Giỏ hàng chứa nhiều sản phẩm thay đổi liên tục

Hash với `productId → quantity` có thể thích hợp để tăng/giảm lượng sản phẩm, nếu giá và thuộc tính khác được quản lý riêng. Nếu giỏ hàng có object sâu, tùy truy vấn mà có thể dùng JSON String hoặc RedisJSON. Cần quy tắc TTL cả giỏ và thao tác xóa đồng thời với cập nhật nguồn đơn hàng.

## 14. Quy trình chọn mô hình dữ liệu

~~~mermaid
flowchart TD
    A["Bắt đầu: một thực thể có nhiều thuộc tính"] --> B{"Thường đọc/ghi toàn bộ object?"}
    B -- "Có" --> C{"Cần sửa nhánh JSON thường xuyên?"}
    C -- "Không" --> D["String chứa JSON + TTL/schema"]
    C -- "Có" --> E{"RedisJSON khả dụng và chi phí phù hợp?"}
    E -- "Có" --> F["RedisJSON; kiểm tra path/đồng thời"]
    E -- "Không" --> G["Xem lại cấu trúc hoặc String JSON + CAS"]
    B -- "Không" --> H{"Các field phẳng và có vòng đời gần giống nhau?"}
    H -- "Có" --> I["Hash + HGET/HMGET/HSET/HINCRBY"]
    H -- "Không" --> J{"Thuộc tính cần TTL/quyền/loại riêng?"}
    J -- "Có" --> K["Nhiều String key hoặc mô hình hỗn hợp"]
    J -- "Không" --> L["Thử Hash/RedisJSON với workload thực"]
    D --> M["Đo RAM, p95/p99, concurrency, TTL, failure"]
    F --> M
    G --> M
    I --> M
    K --> M
    L --> M
~~~

Quy trình không bắt buộc chọn **một loại duy nhất cho toàn bộ domain**. Ví dụ hồ sơ có Hash cho field phẳng, String key riêng cho token ngắn hạn, Redis Stream cho sự kiện thay đổi và database làm nguồn dữ liệu chính. Ranh giới chọn dựa trên cách các phần dữ liệu được đọc/ghi cùng nhau.

## 15. Chuyển đổi schema và khả năng tương thích

Khi đã dùng String JSON v1 nhưng muốn chuyển sang Hash v2, **không đổi kiểu của một key đang được reader cũ truy cập**. Nếu reader cũ dùng `GET` trên key mà writer mới chuyển thành Hash, sẽ có lỗi `WRONGTYPE`.

Một hướng triển khai an toàn:

1. Định nghĩa key v1 (`app:profile:{u42}:json:v1`) và key v2 (`app:profile:{u42}:hash:v2`) riêng biệt, kèm hợp đồng field và codec.
2. Deploy reader mới có thể đọc v2, fallback v1 hoặc tái dựng từ nguồn dữ liệu chính.
3. Thống nhất nguồn ghi có thẩm quyền; nếu dùng dual-write, phải xử lý revision, retry và lỗi ghi một phía.
4. Backfill theo đợt bằng `SCAN` (không dùng `KEYS *` trên keyspace lớn), tạo v2 idempotent, bảo toàn TTL và không ghi đè bản revision mới hơn.
5. Đo tỉ lệ fallback, key v2 thiếu field, độ trễ, RAM, eviction và tình trạng writer cũ trước khi chuyển đọc hoàn toàn.
6. Chỉ xóa v1 sau khi không còn client cũ phụ thuộc, qua thời hạn rollback và đã xác nhận xử lý xóa/invalidation đúng.

**Lưu ý với TTL:** khi chuyển String JSON có TTL sang Hash mới, `HSET` không tự sao chép TTL. Dùng `PTTL` để lấy thời gian còn lại rồi áp dụng có kiểm soát cho v2, hoặc tái tạo từ nguồn sự thật theo chính sách cache. Không để cache v2 sống lâu hơn dữ liệu nhạy cảm hay phiên đăng nhập.

## 16. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `WRONGTYPE Operation against a key holding the wrong kind of value` | Đọc `GET` trên Hash hoặc `HGET` trên String | `TYPE key`, xác minh schema/version |
| `HGET` trả nil | Field không tồn tại hoặc key hết hạn | `HEXISTS`, `EXISTS`, `TTL`; không nhầm với chuỗi rỗng |
| `GET` JSON trả dữ liệu cũ sau khi cập nhật | Lost update từ GET–SET hoặc cache invalidation sai | Kiểm tra revision, nguồn ghi, thời điểm ghi và retry |
| `MGET` trả nil ở một vị trí | Key thiếu hoặc sai Redis type | `TYPE` của key, đối chiếu tên key và TTL |
| `CROSSSLOT` trong Cluster | Các key của lệnh multi-key không cùng slot | Kiểm tra hash tag và `CLUSTER KEYSLOT` |
| Key sống quá lâu | `HSET` tạo Hash mới không có TTL; TTL mất sau `SET`/`MSET` | `TTL`/`PTTL`, quy tắc đặt expiration |
| Redis dùng RAM cao sau khi tách field | Số lượng String key và metadata tăng mạnh | `DBSIZE`, `INFO memory`, `MEMORY USAGE` |
| Lệnh `HGETALL` làm p99 tăng | Hash rất lớn; response nhiều field | `HLEN`, đo kích thước, dùng `HMGET`/`HSCAN` |
| `JSON.GET` trả unknown command | Không có RedisJSON hoặc không đủ quyền/module | Kiểm tra deployment, tính năng và quyền lệnh |
| Counter tăng hai lần | Retry lệnh `INCRBY`/`HINCRBY` sau timeout | Event ID, idempotency và log thao tác |

Trong quá trình điều tra, ưu tiên dùng key thử nghiệm và lệnh đọc có phạm vi nhỏ. `KEYS *`, `HGETALL` trên big key hoặc `MONITOR` liên tục có thể làm tăng tải hệ thống đang phục vụ người dùng.

## 17. Bài thực hành

### Bài 1 — Cùng dữ liệu, ba cách lưu

Trên Redis học tập, tạo:

~~~redis
HSET app:lab:exercise:{u7}:hash name "Mai" city "Da Nang" points 10
SET app:lab:exercise:{u7}:name "Mai" EX 300
SET app:lab:exercise:{u7}:city "Da Nang" EX 300
SET app:lab:exercise:{u7}:points 10 EX 300
SET app:lab:exercise:{u7}:json '{"name":"Mai","city":"Da Nang","points":10}' EX 300
~~~

Thực hiện `HGET`, `HMGET`, `MGET` và `GET` để trả về chỉ `name` hoặc toàn bộ object. So sánh số key, số lệnh, dạng phản hồi và cách xử lý TTL. Sau đó thử tăng điểm bằng `HINCRBY` và `INCRBY`, giải thích vì sao String JSON phải có cơ chế cập nhật khác.

### Bài 2 — Phát hiện lỗi do sai kiểu

~~~redis
SET app:lab:exercise:{u7}:wrong '{"name":"Mai"}'
HGET app:lab:exercise:{u7}:wrong name
TYPE app:lab:exercise:{u7}:wrong
~~~

Giải thích thông báo lỗi. Đề xuất cách đặt tên key/schema version để Java client cũ và mới có thể cùng hoạt động trong giai đoạn migration.

### Bài 3 — Khảo sát TTL

Tạo một Hash bằng `HSET`, đặt `EXPIRE ... 30`, sau đó sửa field bằng `HSET` và đọc lại `TTL`. Tạo một String bằng `SET ... EX 30`, sau đó dùng `SET key new-value` mà không có tùy chọn TTL và đối chiếu `TTL` trước/sau.

**Câu hỏi:** trường hợp nào có nguy cơ tạo key không hết hạn? Nếu đây là session, bạn sẽ sửa logic ghi như thế nào?

### Bài 4 — Thiết kế cho Redis Cluster

Thiết kế tên ba String key chứa `name`, `country`, `points` của cùng user để `MGET` không gặp `CROSSSLOT`. Giải thích vì sao không được đặt một tag duy nhất cho mọi user. Đề xuất trường hợp nên dùng Hash thay vì ba String key.

### Bài 5 — Tranh chấp cập nhật JSON

Mô phỏng hai client cùng đọc JSON rồi sửa hai trường khác nhau. Mô tả trình tự gây lost update; đưa ra cách giải quyết bằng `WATCH`/`MULTI`/`EXEC`, invalidation hoặc thay đổi mô hình dữ liệu. Chỉ rõ trường hợp **cập nhật khác field trong cùng một `HSET`** có lợi thế gì.

### Bài 6 — Quyết định từ số liệu

Giả sử có 2 triệu user, mỗi hồ sơ có 12 field ngắn; 80% request chỉ đọc hai field, 15% đọc toàn bộ, 5% cập nhật một field. Soạn kế hoạch benchmark các mô hình Hash, nhiều String và String JSON: đo memory, p95/p99, network bytes và số key. Nêu một trường hợp dữ liệu lồng nhau đủ lớn khiến bạn muốn thử RedisJSON và một giới hạn khiến bạn không chọn nó.

## 18. Câu hỏi tự kiểm tra

1. Một key có nội dung JSON nhưng được ghi bằng `SET` có phải RedisJSON không? Vì sao?
2. Khi chủ yếu đọc hai field của một hồ sơ phẳng, `HMGET` có lợi gì so với `GET` cả JSON String?
3. Khi nào nhiều String key hợp lý hơn một Hash dù có thêm metadata?
4. Vì sao `MSET` không đảm bảo giữ TTL của các String key bị ghi đè?
5. Redis 7.4 mở rộng khả năng TTL cho Hash field theo hướng nào, và vì sao vẫn phải kiểm tra server/client hiện tại?
6. Lệnh `HINCRBY` giải quyết loại concurrency nào? Nó có tự đảm bảo retry đúng một lần không?
7. Vì sao `JSON.SET` theo path khác với thao tác `GET` rồi `SET` toàn bộ JSON?
8. Tại sao Redis Cluster có thể báo `CROSSSLOT` khi `MGET` các String key của cùng user?
9. Khi chuyển String JSON sang Hash, vì sao chỉ dùng một tên key duy nhất có thể làm ứng dụng cũ lỗi?
10. Làm sao kiểm chứng lựa chọn bằng số liệu thay vì khẳng định Hash, String hay RedisJSON luôn tốt nhất?

**Ghi nhớ:** chọn Redis Hash khi có nhiều field tương đối phẳng và thường đọc/cập nhật từng field; chọn nhiều String key khi thuộc tính thật sự cần vòng đời hoặc chính sách độc lập; chọn String JSON khi thường đọc nguyên tài liệu và muốn đơn giản; xem xét RedisJSON khi cấu trúc lồng nhau và nhu cầu thao tác theo path đủ lớn để bù chi phí. Quyết định cuối cùng phải dựa trên **access pattern, TTL, atomicity, Redis Cluster, kích thước dữ liệu và kết quả đo thực tế**.
