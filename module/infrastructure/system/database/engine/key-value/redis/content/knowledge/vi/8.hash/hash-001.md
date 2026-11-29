# Mô hình trường–giá trị và biểu diễn một thực thể

Trong Redis, **Hash** là kiểu dữ liệu lưu một tập các cặp **trường–giá trị** (*field–value*) dưới **một khóa Redis**. Cách tổ chức này rất phù hợp để biểu diễn các thuộc tính của một thực thể, chẳng hạn người dùng, sản phẩm, giỏ hàng, cấu hình hoặc trạng thái phiên. Thay vì tạo nhiều khóa độc lập cho từng thuộc tính, ứng dụng nhóm những thuộc tính liên quan vào một Hash và đọc hoặc cập nhật chúng bằng các lệnh `HSET`, `HGET`, `HMGET`, `HGETALL` và các lệnh khác.

Bài học thuộc chương **Hash** của mô-đun Redis về hệ thống dữ liệu khóa–giá trị. Mục tiêu là hiểu chính xác mô hình dữ liệu, quyết định khi nào một thực thể nên được biểu diễn bằng Hash, biết cách thao tác từ Redis CLI và Java, đồng thời nhận diện giới hạn về kiểu dữ liệu, quan hệ, TTL, cập nhật đồng thời và bộ nhớ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **khóa Redis**, **trường trong Hash** và **giá trị của trường**.
- Biểu diễn một thực thể có định danh bằng một Redis Hash với quy tắc đặt tên rõ ràng.
- Dùng những lệnh Hash căn bản để tạo, đọc, cập nhật, xóa và đếm thuộc tính.
- Giải thích cơ chế lưu giá trị dạng chuỗi byte, quy tắc mã hóa số, boolean, thời gian và thuộc tính lồng nhau.
- Chọn giữa Hash, String chứa JSON, nhiều khóa riêng lẻ và mô hình kết hợp dựa trên nhu cầu truy cập.
- Hiểu TTL của toàn khóa, lưu trữ Hash lớn, các vấn đề đồng thời và những tình huống Redis không thay thế được cơ sở dữ liệu quan hệ.

## 2. Cấu trúc của một Redis Hash

Một khóa Redis có **một kiểu dữ liệu**. Nếu khóa `app:user:1001` có kiểu `hash`, bên trong nó có thể chứa nhiều trường như `name`, `email`, `status` và `loginCount`.

```mermaid
flowchart TB
    K["Redis key: app:user:1001"]
    K --> T["Kiểu dữ liệu: Hash"]
    T --> N["name → Nguyễn An"]
    T --> E["email → an@example.test"]
    T --> S["status → active"]
    T --> C["loginCount → 12"]
    T --> V["schemaVersion → 1"]
```

Trong sơ đồ:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Redis key** | `app:user:1001` | Định danh một bản ghi được lưu trong không gian khóa Redis |
| **Redis type** | `hash` | Xác định các lệnh có thể áp dụng lên khóa |
| **Hash field** | `email` | Tên một thuộc tính bên trong Hash |
| **Hash value** | `an@example.test` | Giá trị thuộc tính tại field tương ứng |

Một Hash chứa **nhiều field duy nhất theo tên field**. Ghi lại cùng field sẽ thay thế giá trị cũ của field đó; nó không tạo thêm một dòng trùng tên. Các field khác vẫn được giữ nguyên khi một field được cập nhật.

Redis Hash là cấu trúc **phẳng, một cấp**. Một giá trị Hash không tự động trở thành Hash con. Ví dụ field `address` có thể chứa chuỗi JSON, nhưng Redis không cho phép `HGET user:1001 address.city` tự hiểu và truy cập một trường JSON lồng bên trong; đó chỉ là tên field nếu bạn thực sự đặt tên như vậy.

### 2.1. Hash field khác với Redis key

So sánh hai cách lưu cùng một người dùng:

**Cách A — mỗi thuộc tính là một Redis key riêng:**

```text
app:user:1001:name         → "Nguyễn An"   (String)
app:user:1001:email        → "an@example.test"
app:user:1001:status       → "active"
app:user:1001:loginCount   → "12"
```

**Cách B — một Redis key chứa nhiều field:**

```text
app:user:1001  (Hash)
  ├── name          → "Nguyễn An"
  ├── email         → "an@example.test"
  ├── status        → "active"
  └── loginCount    → "12"
```

Ở cách B, `app:user:1001` là khóa trong Redis; `email` không phải một Redis key độc lập. Lệnh `GET app:user:1001` sẽ trả lỗi `WRONGTYPE` vì `GET` dùng cho String. Để lấy email phải gọi `HGET app:user:1001 email`.

Cách B thường hợp lý khi nhiều trường mô tả cùng một thực thể và ứng dụng cần thao tác với từng field. Tuy nhiên, các lựa chọn thiết kế còn phụ thuộc quy mô, cách truy vấn, TTL và tính nhất quán.

## 3. Thực hành: tạo một thực thể người dùng

Ví dụ này dùng Redis CLI, trong một môi trường thử nghiệm nơi khóa `demo:user:1001` chưa chứa dữ liệu quan trọng. Các lệnh có thể được gửi qua `redis-cli` hoặc client Redis tương đương.

### 3.1. Tạo Hash bằng HSET

```redis
HSET demo:user:1001 name "Nguyễn An" email "an@example.test" status "active" loginCount "0" schemaVersion "1"
```

Lệnh `HSET` cho phép ghi một hoặc nhiều cặp `field value` cùng lúc:

```text
HSET key field value [field value ...]
```

Nếu khóa chưa tồn tại, Redis tự tạo Hash. Nếu field đã tồn tại, Redis ghi đè giá trị của field đó. **Giá trị trả về của HSET là số field mới được thêm**, không phải tổng số field được xử lý và cũng không phải mã thành công boolean.

Ở ví dụ đầu tiên, nếu cả năm field đều mới, `HSET` trả `5`. Nếu chạy lại cùng lệnh với năm field đã tồn tại, `HSET` trả `0`, nhưng vẫn là một lần ghi hợp lệ.

### 3.2. Kiểm tra kiểu và số field

```redis
TYPE demo:user:1001
HLEN demo:user:1001
```

Kết quả kỳ vọng:

```text
TYPE demo:user:1001
hash

HLEN demo:user:1001
(integer) 5
```

`HLEN` đếm số trường hiện có trong Hash, **không đếm số người dùng** và không phản ánh tổng dung lượng bộ nhớ tính bằng byte. Muốn xem bộ nhớ thực tế, có thể kiểm tra `MEMORY USAGE demo:user:1001` trong môi trường thích hợp.

### 3.3. Đọc một trường, một nhóm trường, hoặc toàn bộ thực thể

```redis
HGET demo:user:1001 name
HMGET demo:user:1001 name status loginCount
HGETALL demo:user:1001
```

Ý nghĩa:

- `HGET` lấy một giá trị field.
- `HMGET` lấy nhiều field theo thứ tự field đã yêu cầu; field không tồn tại được biểu diễn là `nil` tại vị trí tương ứng.
- `HGETALL` lấy toàn bộ các cặp field–value trong Hash; nhiều client Java ánh xạ thành `Map<String, String>`.

Ví dụ kết quả `HMGET`:

```text
1) "Nguyễn An"
2) "active"
3) "0"
```

**Không dựa vào thứ tự field trong phản hồi `HGETALL`.** Hash không phải danh sách có thứ tự nghiệp vụ; nếu cần sắp xếp theo một trường hoặc theo thời điểm, ứng dụng phải thực hiện logic riêng hoặc chọn cấu trúc dữ liệu/index phù hợp.

### 3.4. Thay đổi một trường mà không viết lại toàn bộ thực thể

```redis
HSET demo:user:1001 status "suspended"
HGET demo:user:1001 name
HGET demo:user:1001 status
```

Khi đó `status` là `suspended`, còn `name` vẫn là `Nguyễn An`. Đây là lợi thế của Hash so với một String chứa toàn bộ JSON: cập nhật field độc lập thường không yêu cầu đọc, phân tích và ghi lại cả object.

### 3.5. Thêm, kiểm tra và xóa field

```redis
HSET demo:user:1001 department "engineering"
HEXISTS demo:user:1001 department
HDEL demo:user:1001 department
HEXISTS demo:user:1001 department
HLEN demo:user:1001
```

`HEXISTS` trả `1` nếu field tồn tại, `0` nếu không. `HDEL` trả số field đã xóa. Khi xóa **field cuối cùng**, Redis không giữ một Hash rỗng vĩnh viễn: bản thân khóa Hash sẽ biến mất.

### 3.6. Phân biệt ba tình huống thiếu dữ liệu

| Trạng thái | `TYPE key` | `HGET key field` | Ý nghĩa |
| --- | --- | --- | --- |
| Khóa chưa tồn tại | `none` | `nil` | Không có thực thể tại khóa đó |
| Hash tồn tại nhưng field chưa có | `hash` | `nil` | Có thực thể, thiếu thuộc tính yêu cầu |
| Hash có field với chuỗi rỗng | `hash` | Chuỗi `""` | Thuộc tính tồn tại với giá trị rỗng |

`HGET` trả `nil` trong hai trường hợp đầu, nên riêng kết quả `nil` **không đủ phân biệt** không có thực thể hay thực thể có field thiếu. Nếu nghiệp vụ cần tách hai trạng thái, phải kiểm tra thêm sự tồn tại của khóa hoặc lưu các trường bắt buộc theo quy tắc schema.

## 4. Quy tắc đặt tên khóa để mô hình hóa thực thể

Một mô hình thông dụng:

```text
<application>:<entity-type>:<entity-id>
```

Ví dụ:

```text
shop:user:1001
shop:product:sku-42
shop:order:ord-2026-0099
support:ticket:78421
```

Đây là quy ước của ứng dụng, **không phải cú pháp bắt buộc** của Redis. Dấu hai chấm chỉ giúp con người và công cụ nhận biết phạm vi. Thiết kế khóa nên tuân theo các nguyên tắc:

1. **Có định danh ổn định:** cùng một thực thể có cùng Redis key trong phạm vi được xác định.
2. **Có namespace:** tránh va chạm giữa ứng dụng, loại thực thể và môi trường.
3. **Không dựa vào tên hay email làm ID** nếu các giá trị đó có thể thay đổi hoặc chứa dữ liệu nhạy cảm.
4. **Xác định chiến lược multi-tenant:** ví dụ `shop:tenant:42:user:1001`, tránh trùng ID giữa tenant.
5. **Cân nhắc Redis Cluster:** nếu cần thao tác nguyên tử trên nhiều khóa cùng một nhóm, có thể dùng hash tag `{...}` phù hợp để các khóa cùng slot; việc thêm tag tùy tiện có thể làm lệch phân phối tải.

Nếu ứng dụng cần tìm tất cả user có `status=active`, Redis Hash **không tự động tạo chỉ mục ngược** theo giá trị field. Một khóa riêng, tập Set/Sorted Set, Redis Search (khi được triển khai phù hợp), hoặc cơ sở dữ liệu nguồn có index có thể cần thiết. Tránh coi việc quét toàn bộ khóa Hash là phương án truy vấn sản xuất mặc định.

## 5. Kiểu dữ liệu của field và schema ứng dụng

Redis Hash lưu **field và value dưới dạng chuỗi byte**; ở mức ứng dụng, chúng thường được hiển thị như chuỗi. Redis không tự quản lý một kiểu `boolean`, `LocalDateTime`, enum hay đối tượng Java cho từng field.

| Thuộc tính nghiệp vụ | Giá trị lưu đề xuất | Cách xử lý ở ứng dụng |
| --- | --- | --- |
| Tên | `"Nguyễn An"` | Chuỗi UTF-8 theo quy ước client |
| Trạng thái | `"active"` / `"suspended"` | Enum được ứng dụng kiểm tra hợp lệ |
| Số lần đăng nhập | `"12"` | Parse số nguyên; có thể dùng `HINCRBY` |
| Giá tiền chính xác | `"129900"` (đơn vị tiền nhỏ nhất) | Dùng số nguyên; tránh sai số float cho nghiệp vụ tiền |
| Thời điểm cập nhật | `"2026-11-29T08:30:00Z"` | ISO 8601 UTC, parse thành `Instant` |
| Cờ xác minh | `"true"` / `"false"` | Quy ước rõ ràng, parse/validate |
| Nhãn nhiều giá trị | JSON chuỗi hoặc một Set riêng | Chọn theo kiểu truy cập và vòng đời |

Việc Redis chấp nhận `status = "banana"` hay `loginCount = "abc"` không có nghĩa đó là dữ liệu hợp lệ. **Ứng dụng chịu trách nhiệm về schema**: field bắt buộc, kiểu, ràng buộc, giá trị mặc định, phiên bản schema và xử lý khi thiếu field.

### 5.1. Một thực thể phẳng, không phải object lồng nhiều tầng

Ví dụ thực thể nghiệp vụ:

```json
{
  "id": "1001",
  "name": "Nguyễn An",
  "address": {
    "city": "Hà Nội",
    "postalCode": "100000"
  },
  "roles": ["viewer", "editor"]
}
```

Có ba cách biểu diễn thường gặp:

**Làm phẳng field:**

```redis
HSET shop:user:1001 id "1001" name "Nguyễn An" address.city "Hà Nội" address.postalCode "100000"
```

Field `address.city` là **một tên field nguyên vẹn**, chứ không phải cú pháp đường dẫn có khả năng duyệt đối tượng.

**Đóng gói giá trị phức hợp trong một field:**

```redis
HSET shop:user:1001 roles "[\"viewer\",\"editor\"]"
```

Redis không tự đọc từng phần tử trong chuỗi JSON đó; muốn thay một phần tử, thường phải đọc/giải mã/cập nhật/ghi lại cả field, hoặc dùng chức năng dữ liệu JSON chuyên biệt nếu môi trường Redis có hỗ trợ.

**Tách cấu trúc khác thành khóa liên quan:**

```redis
SADD shop:user:1001:roles "viewer" "editor"
```

Lúc này ứng dụng cần thống nhất quan hệ giữa `shop:user:1001` và `shop:user:1001:roles`, quản lý xóa dữ liệu và TTL ở **hai khóa khác nhau**. Có thể tận dụng hash tag khi cần tổ hợp nhiều khóa trên Redis Cluster.

Không có một cách đúng cho mọi trường hợp. Hãy chọn theo nhu cầu đọc, ghi, tìm kiếm và tính nhất quán thay vì cố nhét mọi dữ liệu vào cùng một Hash.

### 5.2. Schema version và nâng cấp dữ liệu

Khi thêm field mới vào Hash cũ, các thực thể đã lưu không tự có field đó. Ví dụ phiên bản mới có `preferredLanguage` nhưng phiên bản cũ chưa có.

```redis
HSET shop:user:1001 schemaVersion "2" preferredLanguage "vi"
```

Ứng dụng có thể:

- Chấp nhận field vắng và dùng giá trị mặc định được định nghĩa rõ.
- Ghi phiên bản schema, chuyển đổi dữ liệu khi đọc hoặc chạy migration có kiểm soát.
- Phân biệt “field chưa tồn tại” với “field chủ ý để rỗng”.
- Không làm mất field mới khi một phiên bản ứng dụng cũ cập nhật lại thực thể.

Với nhiều phiên bản ứng dụng cùng hoạt động, cần xem xét xung đột ghi và tương thích schema trước khi dùng `HSET` ghi nhiều field theo dữ liệu đã đọc từ trước.

## 6. Truy cập và cập nhật trường theo nhu cầu

Hash hữu ích vì ứng dụng có thể lấy **một phần thuộc tính** mà không phải truyền cả thực thể.

| Nhu cầu | Lệnh phù hợp | Đặc điểm |
| --- | --- | --- |
| Đọc một thuộc tính | `HGET` | Một field, thường `O(1)` |
| Đọc vài thuộc tính đã biết | `HMGET` | Phản hồi gồm các field được chọn |
| Đọc toàn bộ thực thể nhỏ | `HGETALL` | Trả mọi field/value; `O(N)` theo số field |
| Thêm hoặc cập nhật một số field | `HSET` | `O(1)` trung bình cho mỗi field |
| Kiểm tra field có mặt | `HEXISTS` | Không cần đọc giá trị |
| Đếm field | `HLEN` | Trả số thuộc tính |
| Xóa field | `HDEL` | Không xóa các field khác |
| Duyệt Hash lớn theo đợt | `HSCAN` | Cursor-based, cần xử lý khả năng dữ liệu thay đổi |

`HKEYS` liệt kê các tên field, `HVALS` liệt kê giá trị field; cả hai có thể trả về rất nhiều dữ liệu khi Hash lớn. `HGETALL` cũng không nên bị gọi vô điều kiện trong đường xử lý nóng nếu thực thể có hàng trăm nghìn field.

### 6.1. Hash là nhóm thuộc tính, không phải hệ quản trị truy vấn

Giả sử có một triệu khóa `shop:user:<id>` và cần tìm tất cả tài khoản có `status=active`. Redis không biết rằng các field tên `status` trong nhiều Hash tạo thành một bảng với chỉ mục. Dùng `SCAN` để liệt kê khóa rồi `HGET` từng khóa có thể gây tải và độ trễ lớn.

Cần quyết định nguồn dữ liệu và chỉ mục:

- Database nguồn (quan hệ, document…) có thể xử lý lọc, phân trang và ràng buộc.
- Redis Set có thể lưu danh sách ID theo trạng thái, nếu ứng dụng duy trì chỉ mục đồng bộ hợp lệ.
- Redis Search (khi được triển khai) có thể phục vụ truy vấn/đánh chỉ mục các field Hash theo cấu hình.

Mỗi giải pháp có chi phí duy trì dữ liệu và độ nhất quán riêng. Không cập nhật Hash và index ở hai bước tách rời rồi mặc định chúng luôn đồng bộ.

### 6.2. Hash lớn và HSCAN

Ví dụ duyệt field có tiền tố `metric:` trong một Hash:

```redis
HSCAN shop:user:1001 0 MATCH metric:* COUNT 100
```

Redis trả **cursor tiếp theo** và một nhóm field/value. Lặp lại với cursor mới đến khi cursor trở lại `0`. `COUNT` là gợi ý, không bảo đảm chính xác số phần tử. Tùy cách mã hóa nội bộ, một lần `HSCAN` vẫn có thể trả rất nhiều trường.

Nếu Hash bị thay đổi khi đang duyệt, có thể thấy field xuất hiện lặp hoặc kết quả không đại diện cho một ảnh chụp bất biến. Ứng dụng cần xử lý lặp/chênh lệch theo yêu cầu nghiệp vụ. `HSCAN` không thay thế cơ chế snapshot hay giao dịch khi cần một bản đọc nhất quán nhiều bước.

## 7. Cập nhật số trong Hash: bộ đếm của một thực thể

Một use case phổ biến là giữ bộ đếm như `loginCount` cùng thông tin người dùng.

```redis
HSET demo:user:1001 loginCount "12"
HINCRBY demo:user:1001 loginCount 1
HGET demo:user:1001 loginCount
```

Kết quả sau một lần tăng:

```text
HINCRBY demo:user:1001 loginCount 1
(integer) 13
```

`HINCRBY` tăng giá trị số nguyên một cách **nguyên tử theo lệnh** trên Redis; nhiều client tăng cùng field không phải tự đọc số cũ rồi ghi lại. Nếu field chưa tồn tại, giá trị ban đầu được coi như `0` khi thực hiện tăng. Nếu field chứa chuỗi không thể diễn giải thành số nguyên hoặc phép tính tràn phạm vi số nguyên có dấu được hỗ trợ, Redis trả lỗi.

`HINCRBYFLOAT` hỗ trợ tăng giá trị theo số thực, nhưng không phải lựa chọn phù hợp cho phép tính tiền cần độ chính xác thập phân tuyệt đối. Với số tiền, ưu tiên số nguyên của đơn vị nhỏ nhất hoặc một thiết kế dữ liệu phù hợp.

**Cần phân biệt “nguyên tử ở lệnh Redis” với “một lần cho mỗi nghiệp vụ”.** Nếu ứng dụng đã gửi `HINCRBY` và mất phản hồi, việc tự retry có thể tăng lần thứ hai. Với số đếm phục vụ thống kê xấp xỉ, sai số có thể chấp nhận được; với số lượt thanh toán hoặc số dư, phải có request ID/idempotency và nguồn dữ liệu đáng tin cậy.

## 8. TTL của một thực thể Hash

TTL thông thường của Redis áp dụng ở **cấp Redis key**. Nếu khóa `shop:user:1001` hết hạn, toàn bộ các field của Hash đó cùng hết hiệu lực. Lệnh:

```redis
EXPIRE demo:user:1001 1800
TTL demo:user:1001
```

đặt thời gian tồn tại cho **cả Hash** trong 1.800 giây.

Trong cách dùng cơ bản:

- `HSET` cập nhật/thêm field trong Hash đang tồn tại **không tự xóa TTL của cả khóa**.
- `HDEL` xóa một số field và thường vẫn giữ TTL của khóa nếu còn field.
- `DEL` xóa cả khóa và mọi field.
- `PERSIST` xóa thời hạn của toàn khóa, khiến `TTL` trả `-1`.
- Một lệnh ghi đè thành kiểu khác như `SET demo:user:1001 "text"` thay thế Hash bằng String, làm mất các field và thường xóa TTL cũ, trừ khi dùng tùy chọn bảo toàn hạn dùng phù hợp.

Ví dụ:

```redis
HSET demo:user:1001 status "active"
EXPIRE demo:user:1001 600
HSET demo:user:1001 status "suspended"
TTL demo:user:1001
```

Nếu các lệnh chạy liên tiếp và khóa vẫn còn tồn tại, `TTL` là thời gian còn lại xấp xỉ dưới hoặc bằng 600 giây, **không** trở thành `-1` chỉ vì `HSET` cập nhật field.

### 8.1. Field có TTL riêng hay không?

Không được suy luận rằng đặt TTL cho một field có thể thực hiện bằng `EXPIRE hash:key field seconds`: `EXPIRE` nhận **Redis key**, không phải tên field.

Redis **7.4 trở lên** đã bổ sung các lệnh hết hạn riêng cho field Hash (ví dụ `HEXPIRE`, `HPEXPIRE`, `HTTL`, `HPTTL`), với cú pháp và hành vi riêng theo phiên bản. Nếu sử dụng các tính năng này, cần kiểm tra máy chủ và thư viện client hỗ trợ hay chưa. Các lệnh `TTL`/`PTTL` vẫn truy vấn **hạn dùng của toàn khóa**. Bài này tập trung vào mô hình Hash và TTL cấp khóa thông dụng.

### 8.2. Vòng đời của các thành phần liên quan

Nếu biểu diễn roles trong khóa Set `shop:user:1001:roles` riêng và thông tin chính trong Hash `shop:user:1001`, hai khóa **không tự có chung TTL**. Cần thiết kế xóa đồng bộ, expiry phù hợp hoặc cơ chế dọn dữ liệu liên quan. Dùng Hash không tự tạo tính toàn vẹn khóa ngoại.

## 9. Thao tác nguyên tử, ghi đè và nhiều tác nhân đồng thời

Redis thực thi mỗi lệnh như `HSET` hoặc `HINCRBY` theo cơ chế xử lý lệnh nguyên tử đối với các lệnh khác. Một lần `HSET key field1 value1 field2 value2` cập nhật các field đó trong **cùng một lệnh**, giúp tránh việc client khác nhìn thấy trạng thái trung gian của riêng lần `HSET` đó.

Tuy nhiên, một chuỗi “đọc rồi quyết định rồi ghi” không tự trở thành nguyên tử:

```text
Ứng dụng A: HGET user:1001 status  -> "active"
Ứng dụng B: HSET user:1001 status "suspended"
Ứng dụng A: HSET user:1001 status "active"

Kết quả cuối: "active" dù B đã đình chỉ tài khoản.
```

Đây là ví dụ **lost update / ghi đè stale state**. Dữ liệu Hash không giải quyết tự động điều kiện chuyển trạng thái nghiệp vụ.

Các cách tiếp cận tùy trường hợp:

1. **Dùng lệnh cập nhật có sẵn** như `HINCRBY` thay cho cặp `HGET` + `HSET` để tăng số.
2. **Gộp nhiều field trong cùng HSET** khi các thay đổi luôn phải được nhìn thấy cùng nhau.
3. **Dùng `WATCH` / `MULTI` / `EXEC`** cho cập nhật dựa trên phiên bản hoặc điều kiện; đọc lại và thử lại có kiểm soát nếu có xung đột.
4. **Dùng Lua script hoặc Redis Function** để kiểm tra trạng thái hiện tại và cập nhật trong cùng một thao tác máy chủ; trong Redis Cluster, các khóa liên quan phải tuân thủ ràng buộc cùng hash slot.
5. **Định nghĩa nguồn dữ liệu chính** và ràng buộc giao dịch ở nơi phù hợp khi dữ liệu liên quan tới số dư, đơn hàng hoặc quyền truy cập quan trọng.

Một Hash không có ràng buộc **unique toàn hệ thống** cho field `email` giữa các user, không có khóa ngoại và không tự quản lý phiên bản của bản ghi. Nếu business rule cần những ràng buộc đó, chỉ lưu Hash đơn lẻ là chưa đủ.

### 9.1. Tạo Hash và đặt TTL trong cùng phạm vi xử lý

Nếu thực thể bắt buộc phải có thời hạn, gửi hai lệnh riêng:

```redis
HSET session:1001 userId "1001" status "active"
EXPIRE session:1001 1800
```

có khoảng trống giữa hai lần gửi. Nếu client bị ngắt sau `HSET` nhưng trước `EXPIRE`, khóa có thể tồn tại không hạn.

Có thể dùng transaction trên cùng connection:

```redis
MULTI
HSET session:1001 userId "1001" status "active"
EXPIRE session:1001 1800
EXEC
```

Redis chạy các lệnh được xếp hàng của `EXEC` liên tiếp mà không có lệnh từ client khác chen vào. Tuy vậy, transaction Redis **không rollback tất cả thao tác khi một lệnh gặp lỗi lúc thực thi**; cần kiểm tra kết quả và các trường hợp sai kiểu hoặc dữ liệu trước khi triển khai. Khi mất phản hồi `EXEC`, kết quả áp dụng cũng có thể không xác định ở phía client.

## 10. Khi nào nên dùng Hash và khi nào chọn cách khác?

| Cách lưu | Phù hợp khi | Hạn chế cần cân nhắc |
| --- | --- | --- |
| **Một Hash cho một thực thể** | Nhiều thuộc tính dạng phẳng, hay đọc/cập nhật một vài field | Không có truy vấn/index tự động trên field; TTL toàn khóa; nested data không tự nhiên |
| **String chứa JSON** | Thường đọc/ghi cả document; cần giữ cấu trúc lồng theo quy ước ứng dụng | Sửa một trường thường phải ghi lại document hoặc dùng tính năng JSON chuyên biệt |
| **Nhiều String key theo field** | Trường có TTL, quyền thao tác hoặc vòng đời độc lập | Nhiều key và round trip hơn; khó duy trì trạng thái thực thể đồng bộ |
| **Set / Sorted Set** | Thành viên duy nhất, tập quan hệ, xếp hạng, truy vấn theo điểm | Không biểu diễn trực tiếp tập thuộc tính tên–giá trị tùy ý |
| **Database quan hệ/document chính** | Ràng buộc, truy vấn phong phú, giao dịch nghiệp vụ bền vững | Chi phí truy cập và mô hình vận hành khác; Redis có thể bổ sung làm cache |

Ví dụ thiết kế hợp lý:

- **Cache hồ sơ người dùng:** `cache:user:1001` dưới dạng Hash, TTL toàn khóa vài phút; cơ sở dữ liệu chính lưu thông tin bền vững.
- **Thông số sản phẩm:** `product:sku-42` chứa tên, tình trạng, giá theo đơn vị tiền nhỏ nhất; cần cơ chế đồng bộ/invalidating với nguồn gốc.
- **Trạng thái worker tạm thời:** `job:78421` gồm `status`, `attempt`, `updatedAt`, `workerId`; có TTL hoặc cơ chế dọn phù hợp.
- **Cấu hình tính năng:** `feature:checkout` chứa nhiều cờ/giá trị; schema và quy trình cập nhật phải kiểm soát.

Một ví dụ không phù hợp nếu dùng Hash đơn thuần: ứng dụng cần “lấy 20 đơn hàng gần nhất của mỗi người dùng theo thời gian”. Hash lưu thông tin của **mỗi đơn hàng**, còn thứ tự và phân trang theo thời gian có thể cần Sorted Set/index riêng hoặc database có truy vấn phù hợp.

## 11. Bộ nhớ và hiệu năng của Hash

Redis có các cách mã hóa nội bộ tối ưu cho Hash nhỏ; ở các phiên bản hiện đại, những Hash có ít field và giá trị ngắn thường được lưu bằng dạng đóng gói như **listpack**, tùy ngưỡng cấu hình và phiên bản. Khi Hash lớn hơn hoặc giá trị dài hơn, Redis có thể chuyển sang cách tổ chức khác. Đây là chi tiết triển khai để tối ưu hiệu năng, không phải điều ứng dụng nên phụ thuộc làm hợp đồng nghiệp vụ.

Các điểm thực hành:

- Một Hash gọn gồm nhiều field nhỏ có thể tiết kiệm overhead so với rất nhiều Redis key độc lập.
- Một Hash khổng lồ tạo phản hồi lớn khi dùng `HGETALL`, `HKEYS` hay `HVALS`; chi phí truyền mạng, bộ nhớ phía client và độ trễ tăng.
- `HGET`/`HSET` thường có chi phí trung bình gần `O(1)` cho một field, nhưng hiệu năng thực tế phụ thuộc kích thước dữ liệu, mã hóa, tải và bố trí bộ nhớ.
- Tránh đưa hàng triệu field không liên quan vào một khóa vì dễ tạo hotspot, khó chia tải và khó quản lý vòng đời.
- Một Redis Hash là **một key** trong Redis Cluster, được ánh xạ vào một slot/node; không thể phân tán từng field của cùng Hash qua nhiều shard một cách tự động.
- Đặt tên field ngắn và có ý nghĩa; tránh lặp giá trị lớn không cần thiết, nhưng đừng hi sinh tính đọc hiểu chỉ để tiết kiệm vài byte.

Có thể tham khảo công cụ chẩn đoán:

```redis
TYPE demo:user:1001
HLEN demo:user:1001
MEMORY USAGE demo:user:1001
OBJECT ENCODING demo:user:1001
```

Các giá trị `MEMORY USAGE` và `OBJECT ENCODING` có thể khác theo phiên bản, cấu hình và dữ liệu. Không viết logic nghiệp vụ dựa vào tên mã hóa nội bộ; chúng phù hợp hơn cho profiling và tối ưu.

## 12. Tích hợp Hash vào ứng dụng Java

Ví dụ sau dùng **Lettuce** với Redis chạy tại `localhost:6379` trong môi trường thử nghiệm. Thông tin kết nối, xác thực và TLS của môi trường thực tế cần được quản lý theo cấu hình bảo mật riêng.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.Map;

public final class RedisHashExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            String key = "demo:user:1001";

            Map<String, String> fields = Map.of(
                "name", "Nguyễn An",
                "email", "an@example.test",
                "status", "active",
                "loginCount", "0",
                "schemaVersion", "1"
            );

            Long newlyAdded = redis.hset(key, fields);
            String name = redis.hget(key, "name");
            Long nextCount = redis.hincrby(key, "loginCount", 1);
            Map<String, String> snapshot = redis.hgetall(key);

            System.out.println("New fields: " + newlyAdded);
            System.out.println("Name: " + name);
            System.out.println("Login count: " + nextCount);
            System.out.println("Fields: " + snapshot);
        } finally {
            client.shutdown();
        }
    }
}
```

Điểm đáng lưu ý:

1. `RedisCommands<String, String>` minh họa cặp codec chuỗi. Với dữ liệu binary hay kiểu được serialize riêng, cần cấu hình codec phù hợp.
2. `redis.hset(key, fields)` trả số field **mới được thêm**, nên có thể là `0` ở lần chạy sau.
3. `redis.hgetall(key)` trả toàn bộ Hash, phù hợp thực thể nhỏ; nếu chỉ cần vài trường, nên dùng `hget` hoặc `hmget` để giảm dữ liệu truyền.
4. `redis.hincrby` cập nhật số nguyên ở phía Redis, phù hợp với bộ đếm đơn giản nhưng không giải quyết tự động retry bị gửi hai lần.
5. `snapshot` chỉ là dữ liệu được đọc tại thời điểm lệnh; nó không còn tự đồng bộ khi Redis thay đổi.

Trong dự án thật, nên tái sử dụng client/connection theo vòng đời ứng dụng và quy tắc của thư viện, quản lý timeout/reconnect, xử lý lỗi, bảo vệ thông tin xác thực và đóng tài nguyên đúng cách. Không tạo kết nối TCP mới cho mỗi lần đọc một field.

### 12.1. Chuyển Hash sang domain object

Lớp Java có thể có thuộc tính mạnh kiểu như `long loginCount`, `Instant updatedAt` và enum `UserStatus`. Chuyển từ `Map<String, String>` sang object cần:

- Kiểm tra trường bắt buộc như `name`, `status` hoặc `schemaVersion`.
- Xử lý trường thiếu, giá trị rỗng, số không hợp lệ và enum lạ.
- Dùng định dạng thời gian và múi giờ thống nhất, ví dụ ISO 8601 UTC.
- Giữ tương thích khi cập nhật schema hoặc gặp dữ liệu cũ.
- Không dùng dữ liệu Redis chưa kiểm tra để vượt qua quy tắc cấp quyền.

Mặc dù Redis Hash rất thuận tiện như một **representation** của thực thể, nó không tự cung cấp lớp validation, mapping hay transaction bền vững cho model Java.

## 13. Những lỗi thiết kế thường gặp

### Lỗi 1: Nhầm Hash với nhiều key độc lập

```redis
HSET user:1001 name "An"
GET user:1001
```

`GET` sẽ trả `WRONGTYPE` vì khóa có kiểu `hash`. Đúng là `HGET user:1001 name`.

### Lỗi 2: Diễn giải kết quả HSET = 0 là thất bại

`HSET` trả số field **mới**; nếu chỉ cập nhật field đã tồn tại, trả `0` vẫn có thể là thành công. Muốn biết giá trị cuối, đọc field cần thiết hoặc theo dõi kết quả/cơ chế lỗi của lệnh.

### Lỗi 3: Đọc HGETALL cho mọi request

Ứng dụng chỉ cần `status` nhưng gọi `HGETALL` cho Hash hàng nghìn field. Cần dùng `HGET` hoặc `HMGET` để giảm lưu lượng và độ trễ.

### Lỗi 4: Dùng một Hash làm “database bảng” để tìm theo field

Tạo hàng triệu user Hash rồi quét tất cả để lọc `status=active`. Hash phù hợp truy cập theo key; truy vấn theo thuộc tính cần index/cấu trúc khác.

### Lỗi 5: Ghi giá trị không thống nhất định dạng

Một client ghi `loginCount = "12"`, client khác ghi `loginCount = "12 lần"`, khiến `HINCRBY` thất bại. Phải có schema và quy tắc serialize/parse thống nhất.

### Lỗi 6: Đọc–sửa–ghi và vô tình ghi đè cập nhật đồng thời

Hai service cùng đọc trạng thái rồi ghi lại field; service đến sau có thể ghi đè thay đổi mới hơn. Cần kiểm tra điều kiện cập nhật, phiên bản hoặc dùng lệnh máy chủ nguyên tử.

### Lỗi 7: Quên TTL hoặc cho rằng field tự có TTL

`HSET` không tự đặt hạn dùng. Nếu thực thể tạm thời, cần xác định TTL toàn khóa và kiểm tra cách cập nhật. Nếu thật sự cần hạn dùng trên từng field, phải xem phiên bản Redis và lệnh Hash-field expiration tương ứng.

### Lỗi 8: Dùng Hash làm nguồn sự thật cho giao dịch cần bảo đảm mạnh

Redis là công cụ rất hiệu quả cho cache, bộ đếm và trạng thái nhanh, nhưng nếu nghiệp vụ đòi ràng buộc duy nhất, kiểm toán giao dịch và bền vững qua mọi sự cố, cần thiết kế nguồn dữ liệu chính phù hợp, đồng bộ Redis và quy trình khôi phục.

## 14. Bài tập thực hành và câu hỏi kiểm tra

### Bài 1 — Tạo và cập nhật sản phẩm

Thiết kế khóa Hash `shop:product:sku-42` có các field `name`, `priceMinor`, `currency`, `stock`. Tạo sản phẩm bằng một lệnh `HSET`, cập nhật `stock` tăng 5 bằng lệnh nguyên tử, rồi đọc `priceMinor` và `stock`.

**Đáp án tham khảo:**

```redis
HSET shop:product:sku-42 name "Bàn phím" priceMinor "129900" currency "VND" stock "10"
HINCRBY shop:product:sku-42 stock 5
HMGET shop:product:sku-42 priceMinor stock
```

Kết quả cuối là `priceMinor = "129900"`, `stock = "15"` nếu không có client khác thay đổi khóa. Đây chỉ là ví dụ tăng tồn kho; nghiệp vụ bán hàng cần kiểm soát giảm tồn kho không âm và idempotency ở mức đơn hàng.

### Bài 2 — Phân biệt key và field

Sau `HSET x a 1 b 2`, lệnh `HLEN x` trả gì? `HGET x z` trả gì? `TYPE x` trả gì?

**Đáp án:** `HLEN x` trả `2`, `HGET x z` trả `nil`, `TYPE x` trả `hash`.

### Bài 3 — Giá trị trả về HSET

Hash `h` đã có field `a`. Lệnh `HSET h a 2 b 3` trả bao nhiêu, giả sử `b` chưa có?

**Đáp án:** `1` vì chỉ có một field mới (`b`); field `a` được cập nhật nhưng không được đếm là field mới.

### Bài 4 — Chọn mô hình dữ liệu

Một ứng dụng lưu hồ sơ người dùng gồm 8 trường nhỏ, thường truy vấn theo ID và đôi khi cập nhật trạng thái. Có nên dùng Hash? Nếu cần tìm danh sách user theo trạng thái, cần bổ sung gì?

**Gợi ý:** Một Hash theo user ID là lựa chọn tốt cho truy cập theo ID và cập nhật field. Truy vấn theo trạng thái cần index/query engine hoặc nguồn dữ liệu khác; Hash tự thân không có chỉ mục ngược theo field.

### Bài 5 — TTL và xóa field

Cho `HSET h a 1 b 2` rồi `EXPIRE h 600`. Sau `HDEL h a`, TTL của `h` ra sao? Sau `HDEL h b`, `EXISTS h` trả gì?

**Đáp án:** Sau khi xóa `a`, khóa `h` vẫn còn field `b` và TTL toàn khóa tiếp tục chạy. Sau khi xóa field cuối `b`, khóa Hash không còn tồn tại, nên `EXISTS h` trả `0`.

### Bài 6 — Cạnh tranh ghi

Hai tiến trình đều đọc `status=active`, sau đó một tiến trình đặt `suspended` và tiến trình còn lại đặt `active` trở lại. Vì sao `HSET` đơn lẻ không bảo đảm đúng quy tắc chuyển trạng thái?

**Gợi ý:** Mỗi `HSET` nguyên tử, nhưng điều kiện “chỉ ghi nếu trạng thái vẫn là giá trị đã đọc” không nằm trong cùng lệnh. Hãy dùng `WATCH`/transaction, Lua script/Function hoặc một cơ chế cập nhật có điều kiện tại nguồn dữ liệu chính.

## 15. Checklist trước khi dùng Hash trong hệ thống thực tế

- [ ] Đã chọn một Redis key ổn định cho mỗi thực thể và namespace để tránh trùng.
- [ ] Đã xác định field nào bắt buộc, kiểu dữ liệu ở ứng dụng, định dạng mã hóa và quy tắc mặc định.
- [ ] Đã phân biệt field vắng (`nil`) với field có chuỗi rỗng.
- [ ] Truy cập một vài field dùng `HGET`/`HMGET`; tránh `HGETALL` không cần thiết trên Hash lớn.
- [ ] Đã hiểu rằng `HSET` trả số field mới thêm và `HINCRBY` không tự bảo đảm “một lần cho mỗi request”.
- [ ] Với thực thể tạm thời, đã quản lý TTL cấp khóa và hành vi khi cập nhật hoặc xóa field cuối.
- [ ] Đã tính nhu cầu truy vấn theo thuộc tính, index và quan hệ với các key khác.
- [ ] Đã xem xét tình huống nhiều client cùng đọc/sửa dữ liệu và cơ chế kiểm soát ghi đè.
- [ ] Không phụ thuộc thứ tự field, mã hóa nội bộ hoặc kết quả duyệt `HSCAN` như một snapshot ổn định.
- [ ] Redis được đặt vào đúng vai trò về cache, trạng thái nhanh hoặc nguồn dữ liệu, với các yêu cầu bền vững và bảo mật phù hợp nghiệp vụ.

**Kết luận:** Redis Hash biểu diễn một thực thể bằng **một Redis key chứa nhiều cặp field–value**. Mô hình này tiện lợi khi các thuộc tính dạng phẳng thường được truy cập theo ID và cập nhật độc lập. Để thiết kế đáng tin cậy, cần bổ sung schema ở ứng dụng, quy tắc TTL, kiểm soát cập nhật đồng thời và lựa chọn cấu trúc/index khác khi bài toán đòi truy vấn theo thuộc tính hoặc quan hệ phức tạp.
