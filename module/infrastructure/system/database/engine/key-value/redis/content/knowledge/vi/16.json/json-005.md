# Cập nhật chuỗi, số, mảng và đối tượng trong RedisJSON

## 1. Khi nào cần cập nhật một phần tài liệu JSON?

Trong một hệ thống thương mại điện tử, dữ liệu một sản phẩm có thể được biểu diễn như sau:

```json
{
  "id": "sku-42",
  "name": "Bình giữ nhiệt",
  "price": 249000,
  "stock": 12,
  "tags": ["gia-dung", "du-lich"],
  "details": {
    "color": "xanh",
    "warrantyMonths": 12
  }
}
```

Một request chỉ muốn giảm `stock` một đơn vị, thêm một `tag` hoặc sửa `details.color`. Nếu tải cả tài liệu về Java, sửa một field rồi ghi lại toàn bộ, ứng dụng có thể gặp **lost update** khi nhiều instance cùng sửa các thuộc tính khác nhau. RedisJSON cung cấp nhóm lệnh để cập nhật ngay tại server theo **JSON path**, từ giá trị đơn giản đến mảng và đối tượng.

Đây là bài học thuộc chương **JSON** trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, nơi người học hiểu Redis như hệ thống khóa–giá trị, sử dụng String/Hash/Set/Sorted Set/Streams, TTL, persistence, replication, clustering, Java client và phân tích hiệu năng. RedisJSON mở rộng Redis với khả năng lưu tài liệu JSON có cấu trúc thay vì coi toàn bộ JSON chỉ là chuỗi văn bản.

**Cần phân biệt:**

- `SET key '{"price":1}'` của Redis String lưu văn bản JSON nhưng **không** tạo RedisJSON document; `JSON.NUMINCRBY` không thể thao tác nó như một JSON number.
- `JSON.SET key $ '{"price":1}'` tạo một RedisJSON document có root là object; có thể cập nhật trực tiếp `$.price`.
- `JSON.SET`, `JSON.STRAPPEND`, `JSON.NUMINCRBY`, `JSON.ARRAPPEND`, `JSON.MERGE` là **các lệnh có ngữ nghĩa khác nhau**; không tùy tiện thay thế.

### Mục tiêu

Sau bài này, bạn có thể:

1. Phân biệt các kiểu JSON **string, number, array, object** với các kiểu dữ liệu Redis bên ngoài.
2. Dùng `JSON.SET` cập nhật/thay thế giá trị ở một path, kèm `NX`/`XX` khi thích hợp.
3. Thay đổi chuỗi bằng `JSON.STRAPPEND`, số bằng `JSON.NUMINCRBY` và `JSON.NUMMULTBY`.
4. Cập nhật mảng bằng `JSON.ARRAPPEND`, `JSON.ARRINSERT`, `JSON.ARRPOP`, `JSON.ARRTRIM`.
5. Chỉnh object bằng `JSON.SET`, `JSON.MERGE`, `JSON.DEL` và hiểu vì sao merge khác replace.
6. Đọc và diễn giải kết quả của **JSONPath (`$`)** và **legacy path (`.`)**, nhất là khi path khớp nhiều vị trí.
7. Thiết kế cập nhật nguyên tử, tránh mất dữ liệu do retry/concurrency, và sử dụng an toàn từ Java.

## 2. Điều kiện môi trường: RedisJSON không phải Redis String

Các lệnh có prefix `JSON.` cần một Redis deployment **có khả năng RedisJSON**. Tùy phiên bản/phân phối, tính năng có thể được tích hợp, cung cấp trong Redis Stack hoặc dưới dạng module. Không phải mọi dịch vụ Redis cũ đều có sẵn lệnh JSON.

Kiểm tra trên **môi trường lab**:

```bash
redis-cli PING
redis-cli COMMAND INFO JSON.SET
redis-cli COMMAND INFO JSON.GET
```

Nếu Redis trả lỗi `unknown command` khi gọi `JSON.SET`, cần xác nhận phiên bản và bản phân phối có RedisJSON; đừng tưởng do JSON chưa được tạo. Cũng cần xác nhận quyền ACL của user Redis, vì một server hỗ trợ lệnh nhưng tài khoản có thể không được cấp quyền ghi hoặc đọc JSON.

RedisJSON có giới hạn độ sâu, kích thước tài liệu và những khả năng/configuration khác nhau theo phiên bản. Các ví dụ dưới đây chủ yếu sử dụng cú pháp phổ biến, nhưng không mặc định tất cả các phiên bản cũ đều hỗ trợ cùng một tính năng. Đặc biệt, thao tác **tự tạo path lồng sâu** có thể phụ thuộc cấu hình bản mới; bài học sẽ chỉ rõ trường hợp nên tạo cấu trúc cha trước.

## 3. JSONPath và legacy path: nền tảng để cập nhật đúng nơi

Với RedisJSON, path chọn vị trí bên trong tài liệu. Hai dạng thường gặp:

| Dạng | Ví dụ | Ý nghĩa | Hình thức phản hồi |
|---|---|---|---|
| JSONPath bắt đầu bằng `$` | `$.details.color` | Truy vấn một hoặc nhiều vị trí khớp | Nhiều lệnh trả **array/list kết quả** |
| Legacy path bắt đầu bằng `.` | `.details.color` | Kiểu path cũ, thường chỉ thao tác một vị trí | Nhiều lệnh trả **một kết quả đơn** |
| Root JSONPath | `$` | Gốc tài liệu; cũng có thể trả array chứa một root khi GET | Phụ thuộc lệnh |
| Root legacy | `.` | Gốc tài liệu | Phụ thuộc lệnh |
| Index mảng | `$.tags[0]` | Phần tử đầu tiên của mảng | Một JSONPath |
| Wildcard | `$.items[*].price` | Mọi price của các item phù hợp | Có thể nhiều match |
| Đệ quy | `$..price` | Price ở các cấp lồng nhau | Có thể nhiều match |

Ví dụ tạo tài liệu lab:

```bash
redis-cli JSON.SET lab:json:order:1 '$' '{"id":"ord-1","customer":{"name":"Mai"},"total":100,"items":[{"sku":"A","qty":2,"price":20},{"sku":"B","qty":1,"price":60}],"note":"moi"}'
redis-cli JSON.GET lab:json:order:1 '$.customer.name'
redis-cli JSON.GET lab:json:order:1 '.customer.name'
redis-cli JSON.GET lab:json:order:1 '$.items[*].price'
```

**Kết quả logic:**

- `JSON.GET ... '$.customer.name'` trả JSON-encoded array chứa một chuỗi, tương đương `["Mai"]`.
- `JSON.GET ... '.customer.name'` trả một JSON string tương đương `"Mai"`.
- `JSON.GET ... '$.items[*].price'` trả array tương đương `[20,60]`.

CLI có thể thêm dấu nháy/escape do bao bọc RESP bulk string; khi phân tích, tách **payload JSON** khỏi hình thức terminal in ra.

### 3.1. Không có match khác với JSON null

Giả sử:

```bash
redis-cli JSON.SET lab:json:state '$' '{"nickname":null,"active":false,"count":0,"tags":[]}'
redis-cli JSON.GET lab:json:state '$.nickname'
redis-cli JSON.GET lab:json:state '$.notDefined'
redis-cli JSON.TYPE lab:json:state '$.nickname'
redis-cli JSON.TYPE lab:json:state '$.notDefined'
```

`nickname` **tồn tại** và có giá trị JSON `null`, còn `notDefined` **không tồn tại**. Với JSONPath:

- Giá trị JSON null có thể được trả như `[null]`.
- Path không khớp thường tạo array rỗng `[]` trong kết quả JSON.GET/hoặc kết quả rỗng tương ứng của lệnh.
- Key RedisJSON không tồn tại là tình huống khác nữa.

Đừng gọi `"null"` (chuỗi có bốn ký tự), JSON `null` (giá trị null) và key/path vắng mặt là một trạng thái. Khi mapping sang Java, phải giữ ngữ nghĩa này bằng kiểu dữ liệu thích hợp.

### 3.2. Path có thể khớp nhiều vị trí

```bash
redis-cli JSON.GET lab:json:order:1 '$.items[*].qty'
redis-cli JSON.NUMINCRBY lab:json:order:1 '$.items[*].qty' 1
redis-cli JSON.GET lab:json:order:1 '$.items[*].qty'
```

Thao tác tăng ở trên tác động lên **mọi qty khớp** trong một command. Mảng kết quả tương ứng là số lượng sau cập nhật, ví dụ `[3,2]`. Việc dùng wildcard trong lệnh **ghi** có thể sửa nhiều item cùng lúc, nên chỉ dùng khi thực sự có chủ ý.

Đặc biệt, kết quả thao tác nhiều match có thể chứa `null` cho vị trí sai kiểu, trong khi các vị trí hợp lệ khác vẫn thay đổi. Không coi “một lệnh” là “mọi match đều thành công” nếu có lẫn kiểu dữ liệu.

## 4. JSON.SET: tạo, thay thế và cập nhật một path

Cú pháp cốt lõi:

```text
JSON.SET key path value [NX | XX]
```

`value` là **một giá trị JSON hợp lệ**: số, chuỗi có quote JSON, boolean, null, mảng hoặc object. RedisJSON không tự lấy văn bản `hello` và coi nó là JSON string nếu thiếu dấu quote bao bên trong.

### 4.1. Tạo tài liệu tại root

```bash
redis-cli DEL lab:json:product:42
redis-cli JSON.SET lab:json:product:42 '$' '{"id":"sku-42","name":"Binh nuoc","price":249000,"stock":12,"tags":["gia-dung"],"details":{"color":"xanh"}}'
redis-cli JSON.GET lab:json:product:42 '$'
```

Lệnh tạo tài liệu trả `OK`. Trên key chưa tồn tại, **đường dẫn tạo gốc** `$` hoặc `.` là cách chuẩn để tạo RedisJSON document. Cố gắng ghi ngay `$.stock` trên một key chưa có root sẽ không tự xây đầy đủ tài liệu và thường trả lỗi.

### 4.2. Thay một thuộc tính đã tồn tại

```bash
redis-cli JSON.SET lab:json:product:42 '$.price' 259000
redis-cli JSON.SET lab:json:product:42 '$.name' '"Binh giu nhiet"'
redis-cli JSON.GET lab:json:product:42 '$.price' '$.name'
```

Đối với trường `price`, đối số `259000` là JSON number. Đối với `name`, đối số cần là **JSON string literal** chứa cặp dấu quote, vì vậy trong shell POSIX có thể dùng `'"Binh giu nhiet"'` để giữ dấu nháy của JSON.

Không nhầm:

```text
259000               JSON number
"259000"             JSON string
true                 JSON boolean
"true"               JSON string
null                 JSON null
"null"               JSON string
```

### 4.3. Thêm field mới vào object có sẵn

```bash
redis-cli JSON.SET lab:json:product:42 '$.details.material' '"steel"'
redis-cli JSON.GET lab:json:product:42 '$.details'
```

Field `material` được thêm vào object `details` đã tồn tại. Trong môi trường phổ biến, RedisJSON cho phép tạo **field mới dưới object cha có sẵn** nhưng không mặc định tạo mọi object trung gian thiếu. Ví dụ, nếu chưa có `shipping`, lệnh `JSON.SET key '$.shipping.address.city' '"HCM"'` có thể không thực hiện được do thiếu cha.

**Lưu ý phiên bản/cấu hình:** một số bản Redis mới có cấu hình `json-auto-create-deep-paths`, có thể cho phép tạo sâu hơn theo quy tắc riêng. Không dựa vào nó khi thiết kế ứng dụng chạy nhiều phiên bản; cách dễ dự đoán là tạo object cha rõ ràng:

```bash
redis-cli JSON.SET lab:json:product:42 '$.shipping' '{"address":{}}'
redis-cli JSON.SET lab:json:product:42 '$.shipping.address.city' '"HCM"'
```

### 4.4. NX và XX kiểm tra sự tồn tại của path

`NX` nghĩa là chỉ đặt khi path chưa khớp; `XX` chỉ đặt khi path đã tồn tại/match:

```bash
redis-cli JSON.SET lab:json:product:42 '$.details.color' '"do"' NX
redis-cli JSON.SET lab:json:product:42 '$.details.color' '"do"' XX
redis-cli JSON.GET lab:json:product:42 '$.details.color'
```

Nếu `details.color` ban đầu có giá trị, lệnh NX không ghi và có thể trả nil; lệnh XX ghi cập nhật và trả `OK`.

**Bẫy:** `NX/XX` ở JSON.SET được áp dụng theo **điều kiện tại JSON path**, khác với `SET key value NX` của Redis String vốn kiểm tra nguyên Redis key. Cần test kỹ khi path có wildcard hoặc nhiều match; đừng coi nó là compare-and-swap giá trị cũ.

### 4.5. JSON.SET thay thế cả array/object nếu trỏ vào container

```bash
redis-cli JSON.SET lab:json:product:42 '$.tags' '["moi","uu-dai"]'
redis-cli JSON.GET lab:json:product:42 '$.tags'
```

Lệnh này **thay toàn bộ mảng**, không nối thêm. Tương tự, `JSON.SET ... '$.details' '{"color":"den"}'` thay object `details` và **xóa những field cũ không nằm trong object mới**. Khi muốn chỉ sửa một field, chọn đúng path con hoặc dùng `JSON.MERGE` phù hợp.

## 5. Cập nhật JSON string bằng JSON.STRAPPEND

Cú pháp:

```text
JSON.STRAPPEND key [path] value
```

Lệnh nối một **JSON string** vào cuối string đang có tại path khớp. Giá trị append phải được truyền như một **JSON string literal hợp lệ**, không phải đoạn text thô:

```bash
redis-cli JSON.SET lab:json:message '$' '{"text":"Xin chao","count":0}'
redis-cli JSON.STRAPPEND lab:json:message '$.text' '" Redis"'
redis-cli JSON.GET lab:json:message '$.text'
redis-cli JSON.STRLEN lab:json:message '$.text'
```

Kết quả text tương đương `"Xin chao Redis"`; độ dài sau nối là `14` ký tự ASCII trong ví dụ này. Với path JSONPath `$.text`, lệnh trả danh sách kết quả chứa độ dài, ví dụ `[14]`.

### 5.1. Phân biệt STRAPPEND và SET

| Lệnh | Trước | Tác động | Sau |
|---|---|---|---|
| `JSON.SET $.text '"Moi"'` | `"Xin chao"` | Thay thế giá trị | `"Moi"` |
| `JSON.STRAPPEND $.text '" Redis"'` | `"Xin chao"` | Nối thêm | `"Xin chao Redis"` |
| `JSON.SET $.text null` | `"Xin chao"` | Đặt JSON null | `null` |
| `JSON.DEL $.text` | `"Xin chao"` | Xóa property | Không còn key `text` trong object |

### 5.2. Không tự suy diễn chuỗi trên path sai kiểu

```bash
redis-cli JSON.STRAPPEND lab:json:message '$.count' '"abc"'
```

`count` là number, không phải string. Với JSONPath, những match sai kiểu có thể trả phần tử null trong danh sách kết quả, và không được cập nhật. Với legacy path, lệnh có thể trả lỗi kiểu dữ liệu. Điều quan trọng là **không tự chuyển number thành string** để nối.

`JSON.STRAPPEND` cũng **không có chức năng tạo key RedisJSON chưa tồn tại**. Khi đường dẫn vắng mặt, kết quả phụ thuộc dạng path và cấu hình tự tạo path của server; ứng dụng không nên dựa vào việc nó tự tạo cả cấu trúc cha.

### 5.3. Độ dài string và Unicode

Không đánh đồng kết quả `JSON.STRLEN` với số byte UTF-8 của một HTTP payload hoặc số *grapheme cluster* hiển thị trên màn hình. Với dữ liệu Unicode, ký tự tổ hợp hoặc emoji, cách tính và mã hóa có thể khác Java `String.length()` (đếm UTF-16 code units). Khi giới hạn độ dài tên/ghi chú theo UI, xác định phép đo ở một tầng nhất quán và kiểm thử với tiếng Việt có dấu.

Nối chuỗi ở Redis không tự xác thực kích thước tối đa của ghi chú nghiệp vụ. Nếu người dùng có thể gửi đoạn text lớn, phải áp dụng limit trước khi ghi để tránh phình tài liệu/hot key.

## 6. Cập nhật JSON number: NUMINCRBY và NUMMULTBY

Hai lệnh số học:

```text
JSON.NUMINCRBY key path number
JSON.NUMMULTBY key path number
```

- `JSON.NUMINCRBY` cộng một số (có thể âm) vào numeric value.
- `JSON.NUMMULTBY` nhân numeric value với một hệ số.
- Redis thực thi phép toán trực tiếp trên document, không cần Java đọc toàn tài liệu rồi ghi lại.

Ví dụ:

```bash
redis-cli JSON.SET lab:json:stats '$' '{"views":10,"price":100,"quantity":3}'
redis-cli JSON.NUMINCRBY lab:json:stats '$.views' 5
redis-cli JSON.NUMINCRBY lab:json:stats '$.quantity' -1
redis-cli JSON.NUMMULTBY lab:json:stats '$.price' 1.1
redis-cli JSON.GET lab:json:stats '$'
```

Trạng thái logic sau các lệnh: `views=15`, `quantity=2` và `price=110` theo phép tính ví dụ. Cách hiển thị number có thể là integer hoặc floating-point tùy dữ liệu và biểu diễn server, không nên so sánh text response từng ký tự khi kiểm thử số thực.

### 6.1. Mỗi lệnh số học là nguyên tử, nhưng không thực thi bất biến nghiệp vụ

Nếu hai worker cùng `JSON.NUMINCRBY key '$.views' 1`, hai lần tăng được Redis xử lý lần lượt, tránh kiểu lost update của:

```text
JSON.GET wholeDocument
parse Java object
views++
JSON.SET wholeDocument
```

Tuy nhiên, lệnh `JSON.NUMINCRBY` **không tự cấm** `stock` xuống âm. Nếu stock ban đầu 1, hai worker cùng trừ 1 sẽ lần lượt thu được 0 và -1. Muốn “chỉ trừ nếu đủ hàng” phải gộp điều kiện và cập nhật vào một thao tác có bảo đảm phù hợp hoặc giữ dữ liệu tồn kho ở hệ transaction chính.

### 6.2. Số nguyên, số thực và độ chính xác

RedisJSON hỗ trợ JSON numeric values, bao gồm dạng số nguyên và số có phần thập phân. Việc nhân `price` với `1.1` liên quan đến biểu diễn floating-point; **không dùng phép nhân số thực mà không có quy tắc làm tròn** để tính tiền cần chính xác đến đồng/cent.

Với tiền, có thể lưu **đơn vị nhỏ nhất dạng số nguyên** và sử dụng các thao tác kiểm tra, hoặc áp dụng decimal/integer arithmetic ở hệ lưu trữ chính. Các trường có giá trị rất lớn có thể bị giới hạn theo khả năng biểu diễn/kiểm tra overflow của server/client.

**Đừng nhầm:** `JSON.NUMINCRBY` không phải `INCRBY` trên Redis String, và `JSON.NUMMULTBY` không thay thế phép tính giao dịch được xác nhận ở database.

### 6.3. Path không phải number, multi-match và giá trị trả về

```bash
redis-cli JSON.SET lab:json:mixed '$' '{"a":2,"b":{"a":5},"c":{"a":"khong-phai-so"}}'
redis-cli JSON.NUMINCRBY lab:json:mixed '$..a' 2
redis-cli JSON.GET lab:json:mixed '$'
```

Khi JSONPath `$..a` khớp nhiều vị trí, những value là số được tăng, còn match không phải số có thể xuất hiện dưới dạng null trong mảng kết quả. Trạng thái logic: `a=4`, `b.a=7`, `c.a` vẫn là string.

**Phản hồi cần decode theo RESP và JSONPath:**

- Với RESP2, `JSON.NUMINCRBY` dùng JSONPath có thể trả một bulk string chứa **JSON-encoded array** như `"[4,7,null]"`.
- Với RESP3, giao thức hoặc client có thể biểu diễn kết quả đa match bằng aggregate tương ứng.
- Với legacy path, thường là một kết quả đơn dạng text số hoặc nil khi không phải number.

Không hardcode parser lấy một số duy nhất nếu đường dẫn chứa `$` hoặc wildcard. Hãy tách kết quả null và trường hợp không có match ra khỏi kết quả 0 hợp lệ.

## 7. Cập nhật JSON array: thêm, chèn, xóa và cắt

RedisJSON có các lệnh dành riêng cho JSON array. Chúng thay đổi cấu trúc mảng **tại path**, khác hoàn toàn Redis List ở cấp Redis key.

| Lệnh | Tác động | Điểm cần nhớ |
|---|---|---|
| `JSON.ARRAPPEND` | Nối phần tử vào cuối array | Có thể nối nhiều JSON values |
| `JSON.ARRINSERT` | Chèn trước một index | Phải tính index/miền hợp lệ |
| `JSON.ARRPOP` | Xóa và trả phần tử tại index | Mặc định lấy cuối mảng |
| `JSON.ARRTRIM` | Giữ lại đoạn index start..stop | Stop **bao gồm** |
| `JSON.ARRLEN` | Đếm số phần tử | Chỉ đọc |
| `JSON.ARRINDEX` | Tìm index của một JSON value | Phù hợp tìm equality, không phải search engine |
| `JSON.SET` vào `$.arr[i]` | Thay phần tử hiện có | Không phải thêm phần tử vượt độ dài |

### 7.1. ARRAPPEND: nối nhiều loại giá trị

```bash
redis-cli JSON.SET lab:json:cart '$' '{"items":["A"],"quantity":1}'
redis-cli JSON.ARRAPPEND lab:json:cart '$.items' '"B"' '"C"'
redis-cli JSON.GET lab:json:cart '$.items'
redis-cli JSON.ARRLEN lab:json:cart '$.items'
```

Kết quả mảng tương đương `["A","B","C"]`, độ dài `3`. Nếu đường dẫn `$.items` chỉ khớp một mảng, RESP2 thường hiển thị kết quả `[3]` theo JSONPath; không nhầm là tổng số document được cập nhật.

`JSON.ARRAPPEND` nhận **giá trị JSON**, không phải text JSON tự do. Ví dụ các đối số:

```text
'"B"'                 JSON string "B"
7                   JSON number 7
true                JSON boolean true
null                JSON null
'{"sku":"A","qty":2}' JSON object
'[1,2]'             JSON array (một phần tử array lồng nhau khi append)
```

**Nếu muốn nối hai số 1 và 2 như hai phần tử**, truyền `1 2`; còn truyền `'[1,2]'` thường thêm **một phần tử là một JSON array** vào mảng đích.

### 7.2. ARRINSERT: chèn trước vị trí

```bash
redis-cli JSON.SET lab:json:insert '$' '{"tags":["red","blue"]}'
redis-cli JSON.ARRINSERT lab:json:insert '$.tags' 1 '"green"'
redis-cli JSON.GET lab:json:insert '$.tags'
```

Sau chèn, mảng là `["red","green","blue"]`, vì giá trị mới được đặt **trước index 1**. Chèn ở index 0 đặt tại đầu. Index âm được tính từ cuối theo ngữ nghĩa lệnh; index nằm ngoài miền hợp lệ có thể gây lỗi, vì vậy không dùng `ARRINSERT` để “gán phần tử ở index tùy ý” mà không kiểm tra kích thước mảng.

`JSON.ARRINSERT` có thể phải dịch chuyển nhiều phần tử, nên chi phí tăng theo kích thước mảng và vị trí chèn. Với dữ liệu tăng dài liên tục, không mặc định đây là hàng đợi hiệu quả như Redis List/Streams.

### 7.3. ARRPOP: lấy và xóa một phần tử

```bash
redis-cli JSON.ARRPOP lab:json:insert '$.tags'
redis-cli JSON.GET lab:json:insert '$.tags'
```

Index mặc định là `-1`, nên lệnh lấy phần tử cuối và xóa nó. Nếu mảng trước đó là `["red","green","blue"]`, phần tử bị lấy là JSON string `"blue"` và mảng còn `["red","green"]`.

```bash
redis-cli JSON.ARRPOP lab:json:insert '$.tags' 0
```

Lệnh này lấy phần tử đầu (index 0). Nếu mảng rỗng, `ARRPOP` trả null phù hợp với ngữ nghĩa “không có phần tử để lấy”, **không đồng nghĩa** JSON null được lưu như một phần tử. Nếu phần tử thực sự có giá trị JSON null, phải decode đúng loại phản hồi và cấu trúc để tránh nhầm.

Đừng biến JSON array thành queue công việc quan trọng chỉ bằng ARRPOP: phần tử bị xóa khỏi JSON document trước khi worker thực thi side effect, không có sẵn ACK/processing/reclaim.

### 7.4. ARRTRIM: giữ một đoạn có cả hai biên

```bash
redis-cli JSON.SET lab:json:trim '$' '{"events":[0,1,2,3,4]}'
redis-cli JSON.ARRTRIM lab:json:trim '$.events' 1 3
redis-cli JSON.GET lab:json:trim '$.events'
```

Mảng còn `[1,2,3]`. `start=1` và `stop=3` đều **bao gồm**. Index âm có thể chỉ vị trí từ cuối; các giá trị vượt phạm vi thường được clamp theo quy tắc lệnh thay vì tự động tạo phần tử mới. Không dựa vào các góc cạnh legacy/version khác nhau mà không test.

Lệnh này có thể hữu ích để giữ lịch sử gần nhất, nhưng **xóa dữ liệu ngoài khoảng**: không dùng trên mảng các sự kiện bắt buộc lưu đầy đủ nếu không có nguồn dữ liệu bền vững khác.

### 7.5. ARRINDEX và ARRLEN

```bash
redis-cli JSON.ARRINDEX lab:json:trim '$.events' 2
redis-cli JSON.ARRLEN lab:json:trim '$.events'
```

Đối với mảng `[1,2,3]`, giá trị 2 nằm ở index 1 và độ dài là 3. Các lệnh này giúp tra cứu/kiểm tra nhanh nhưng **không thay thế chỉ mục tìm kiếm nhiều thuộc tính**. Nếu phải tìm phần tử trong mảng JSON khổng lồ theo một trường object, cân nhắc mô hình key riêng hoặc hệ index phù hợp.

## 8. Cập nhật JSON object: SET, MERGE, DEL và CLEAR

Object chứa các property tên–giá trị; RedisJSON cho phép sửa tại path con hoặc áp dụng merge patch. Đây là điểm rất dễ gây mất field ngoài ý muốn nếu ứng dụng hiểu sai phép toán.

### 8.1. JSON.SET thay object hoàn toàn

```bash
redis-cli JSON.SET lab:json:profile '$' '{"name":"An","contact":{"email":"a@example.test","phone":"0123"},"flags":{"verified":true}}'
redis-cli JSON.SET lab:json:profile '$.contact' '{"email":"new@example.test"}'
redis-cli JSON.GET lab:json:profile '$.contact'
```

Sau lệnh thứ hai, object `contact` còn **email mới**, không còn `phone`. Vì `JSON.SET` thay toàn bộ giá trị tại path, nó không tự merge thuộc tính của object cũ.

Nếu chỉ muốn đổi email mà giữ phone:

```bash
redis-cli JSON.SET lab:json:profile '$.contact.email' '"newer@example.test"'
```

### 8.2. JSON.MERGE tuân theo JSON Merge Patch

`JSON.MERGE key path value` xử lý theo **RFC 7396 JSON Merge Patch** khi merge các object:

```bash
redis-cli JSON.SET lab:json:merge '$' '{"name":"An","contact":{"email":"a@example.test","phone":"0123"},"tags":["vip","beta"]}'
redis-cli JSON.MERGE lab:json:merge '$' '{"contact":{"email":"b@example.test"},"active":true}'
redis-cli JSON.GET lab:json:merge '$'
```

Kết quả logic:

```json
{
  "name": "An",
  "contact": {
    "email": "b@example.test",
    "phone": "0123"
  },
  "tags": ["vip", "beta"],
  "active": true
}
```

Điểm khác biệt so với `JSON.SET` tại `$.contact`: merge giữ `phone` vì patch chỉ thay `email`.

### 8.3. JSON.MERGE với null **xóa property**

```bash
redis-cli JSON.MERGE lab:json:merge '$' '{"contact":{"phone":null}}'
redis-cli JSON.GET lab:json:merge '$.contact'
```

Theo Merge Patch, `phone:null` nghĩa là **xóa property phone** khỏi object `contact`, không phải đặt `phone` thành JSON null.

Muốn lưu giá trị JSON null thực sự:

```bash
redis-cli JSON.SET lab:json:merge '$.contact.phone' null
redis-cli JSON.GET lab:json:merge '$.contact'
```

Khi thiết kế API PATCH, phải định nghĩa client muốn “xóa trường” hay “gán null”. Đây là ngữ nghĩa rất quan trọng với dữ liệu hồ sơ, quyền/consent hoặc fields cho phép giá trị null.

### 8.4. Merge mảng không giống append

```bash
redis-cli JSON.MERGE lab:json:merge '$' '{"tags":["new"]}'
redis-cli JSON.GET lab:json:merge '$.tags'
```

Sau merge, mảng `tags` là `["new"]`: **mảng cũ bị thay thế**, không nối `"new"`. Nếu mục tiêu là thêm một tag vào mảng hiện có, dùng `JSON.ARRAPPEND`. Nếu mục tiêu là thay mảng hoàn toàn, `JSON.SET` hoặc `JSON.MERGE` có thể phù hợp.

### 8.5. JSON.DEL khác JSON.SET ... null

```bash
redis-cli JSON.SET lab:json:profile '$.flags' '{"verified":true,"trial":false}'
redis-cli JSON.DEL lab:json:profile '$.flags.trial'
redis-cli JSON.GET lab:json:profile '$.flags'
```

`JSON.DEL` xóa value tại path. Khi trỏ vào property object, property bị **loại khỏi object**; khác với `JSON.SET path null` là giữ tên property và gán giá trị JSON null.

**Cảnh báo:** `JSON.DEL key '$'` xóa cả JSON document và có thể xóa Redis key, không phải chỉ làm object trống. Khi xóa nhiều path có quan hệ cha–con, phải kiểm tra điều kiện và trạng thái cuối; không tùy tiện dùng wildcard hoặc recursive path trong lệnh xóa.

### 8.6. JSON.CLEAR và các lệnh đo kích thước object

`JSON.CLEAR` hỗ trợ xóa nội dung container object/array thành `{}`/`[]`, hoặc đặt numeric value về 0 theo lệnh; nó **khác** `JSON.DEL` vì path/value thường vẫn tồn tại sau khi clear.

```bash
redis-cli JSON.SET lab:json:clear '$' '{"details":{"color":"xanh","size":"M"},"tags":["a","b"],"count":7}'
redis-cli JSON.CLEAR lab:json:clear '$.details'
redis-cli JSON.CLEAR lab:json:clear '$.tags'
redis-cli JSON.GET lab:json:clear '$'
```

Kết quả là document với `details:{}`, `tags:[]`, `count:7`. Muốn đặt number về 0, có thể dùng `JSON.SET ... 0` hoặc `JSON.CLEAR` vào numeric path khi semantics phù hợp.

Đọc cấu trúc:

```bash
redis-cli JSON.OBJLEN lab:json:clear '$.details'
redis-cli JSON.OBJKEYS lab:json:clear '$'
redis-cli JSON.TYPE lab:json:clear '$.details'
```

`OBJLEN` đếm số property, `OBJKEYS` trả danh sách tên property, `TYPE` phân biệt object/array/string/number/boolean/null. Những lệnh này giúp xác minh biến đổi, không bảo đảm schema hoặc quyền chỉnh sửa.

## 9. Bảng quyết định: lệnh nào đúng cho kiểu dữ liệu nào?

| Mục tiêu | Lệnh nên dùng | Không nên thay bằng |
|---|---|---|
| Đặt toàn bộ tài liệu mới | `JSON.SET key '$' json` | Redis `SET` nếu cần thao tác JSON sau đó |
| Thay một thuộc tính | `JSON.SET key '$.x' value` | `JSON.MERGE` nếu muốn thay hẳn object |
| Chỉ tạo khi path chưa tồn tại | `JSON.SET ... NX` | Đọc rồi ghi tách rời, dễ race |
| Chỉ sửa path có sẵn | `JSON.SET ... XX` | Ghi tùy tiện không kiểm tra |
| Nối ký tự vào chuỗi | `JSON.STRAPPEND` | `JSON.SET` nếu không muốn thay toàn bộ |
| Cộng/trừ một số | `JSON.NUMINCRBY` | `GET` → Java cộng → `SET` |
| Nhân một số | `JSON.NUMMULTBY` | `JSON.SET` nếu không cần thay hoàn toàn |
| Thêm cuối mảng | `JSON.ARRAPPEND` | `JSON.SET mảng cũ+phần tử` nếu có concurrency |
| Chèn vào giữa mảng | `JSON.ARRINSERT` | `ARRAPPEND` vì không giữ vị trí |
| Lấy và xóa phần tử mảng | `JSON.ARRPOP` | `JSON.GET` rồi `JSON.DEL` bằng nhiều lệnh |
| Giữ đoạn mảng | `JSON.ARRTRIM` | `JSON.SET` sau khi sửa ở client nếu cần atomicity |
| Merge object theo RFC7396 | `JSON.MERGE` | `JSON.SET object` vì SET thay toàn bộ |
| Xóa một property | `JSON.DEL path` hoặc `JSON.MERGE` null patch | `JSON.SET path null` |
| Đặt null thành giá trị | `JSON.SET path null` | `JSON.DEL` hoặc `JSON.MERGE` với null |
| Làm object/mảng rỗng | `JSON.CLEAR` hoặc `JSON.SET` giá trị rỗng | Xóa cả Redis key nếu không muốn mất document |

Trong thực tế, chọn lệnh không chỉ dựa vào kiểu JSON mà còn dựa vào **bất biến nghiệp vụ**, concurrency, TTL, khả năng retry và chi phí cập nhật tài liệu lớn.

## 10. Tính nguyên tử và race condition khi sửa JSON

Redis xử lý **một command** trên primary theo thứ tự nhất quán với những command khác. Vì vậy:

- Hai client cùng gửi `JSON.NUMINCRBY key '$.views' 1` không bị lost update kiểu GET–SET.
- `JSON.ARRAPPEND` thêm các giá trị trong cùng command, không bị một command khác chen giữa từng giá trị của command đó.
- `JSON.SET ... NX` kiểm tra điều kiện path và cập nhật trong cùng command, tránh race của “GET thấy thiếu → SET”.

Tuy nhiên, **nhiều command tách rời không tự là transaction**, và command cập nhật không tự bảo đảm mọi điều kiện của domain.

### 10.1. Lost update vì ghi lại toàn bộ document

Giả sử có tài liệu:

```json
{"stock":10,"name":"Binh nuoc"}
```

Hai service đọc cùng phiên bản:

```text
Thời gian    Service A                         Service B
t1          JSON.GET doc -> stock=10
t2                                            JSON.GET doc -> name="Binh nuoc"
t3          JSON.SET doc $ {"stock":9, ...}
t4                                            JSON.SET doc $ {"stock":10,"name":"Ten moi"}
```

Service B ghi lại bản cũ của `stock`, nên kết quả của A bị **mất**. Giải pháp khi sửa độc lập một field là:

```redis
JSON.NUMINCRBY lab:json:product:42 '$.stock' -1
JSON.SET lab:json:product:42 '$.name' '"Ten moi"'
```

Nhưng nếu cùng một transaction nghiệp vụ yêu cầu cả hai field được sửa đồng thời hoặc kiểm tra trước một điều kiện, phải thiết kế cụ thể (script/Function, transaction hoặc nguồn dữ liệu chính).

### 10.2. “Chỉ trừ tồn kho nếu đủ” không thể chỉ gọi NUMINCRBY

Giả sử `stock=1`, hai người cùng đặt một đơn vị. Cả hai cùng gọi `JSON.NUMINCRBY ... -1`; hai phép trừ đều hoàn tất nhưng kết quả cuối có thể thành `-1`. Lệnh số học không áp đặt điều kiện `stock >= 0`.

**Sai vì race:**

```text
stock = JSON.GET key .stock
if stock >= amount:
    JSON.NUMINCRBY key .stock -amount
```

**Một cách nguyên tử trên cùng key:** dùng Lua script kiểm tra rồi trừ. Ví dụ minh họa cho **số nguyên nhỏ, không vượt giới hạn chính xác của Lua number**:

```lua
-- KEYS[1]: RedisJSON document
-- ARGV[1]: lượng muốn trừ, số nguyên dương
local amount = tonumber(ARGV[1])
if not amount or amount < 1 or amount % 1 ~= 0
   or amount > 1000000 then
    return redis.error_reply('invalid amount')
end

local raw = redis.call('JSON.GET', KEYS[1], '.stock')
if not raw then
    return redis.error_reply('stock field missing')
end

local stock = tonumber(raw)
if not stock or stock % 1 ~= 0 then
    return redis.error_reply('stock must be an integer')
end
if stock < amount then
    return -1  -- Không đủ tồn kho, mã quy ước của ứng dụng.
end

return redis.call('JSON.NUMINCRBY', KEYS[1], '.stock', -amount)
```

Ý nghĩa: đọc điều kiện và cập nhật trong **một script** ở Redis, không có lệnh client khác chen vào giữa. Script chỉ gọi `JSON.NUMINCRBY` sau khi tất cả điều kiện đã được kiểm tra. Với nghiệp vụ thật, phải thêm kiểm tra quyền, idempotency, chính sách xử lý timeout, kiểm soát số nguyên rất lớn và các quy tắc tồn kho ở database chính.

**Giới hạn Lua:** Redis Lua sử dụng kiểu số có hạn chế độ chính xác; không dùng `tonumber` để xử lý mọi số nguyên 64-bit một cách chắc chắn. Nếu stock phải chính xác trên miền cực lớn hoặc liên quan giao dịch tài chính, dùng mô hình khác có bảo đảm phù hợp.

### 10.3. Nhiều path khớp và kết quả một phần

```bash
redis-cli JSON.SET lab:json:multi '$' '{"items":[{"qty":1},{"qty":"invalid"},{"qty":3}]}'
redis-cli JSON.NUMINCRBY lab:json:multi '$.items[*].qty' 1
redis-cli JSON.GET lab:json:multi '$.items[*].qty'
```

Những value số được tăng; value string không được chuyển thành số và có thể nhận một phần tử kết quả null. Điều này là **cập nhật một phần theo các match**, không có nghĩa Redis thực thi một command theo kiểu “all-or-nothing mọi điều kiện nghiệp vụ”.

Nếu yêu cầu “nếu bất kỳ item nào có qty sai kiểu thì không tăng item nào”, phải **xác thực tất cả trước khi ghi**, chọn mô hình dữ liệu tốt hơn hoặc dùng một script/transaction có validation. Đừng dùng wildcard write trên dữ liệu có schema tùy ý.

### 10.4. Transaction và Redis Cluster

`MULTI/EXEC` có thể nhóm các lệnh trên một Redis instance, nhưng **không rollback các lệnh thành công** nếu một lệnh bên trong EXEC phát sinh lỗi runtime. `WATCH` hỗ trợ optimistic concurrency với retry có giới hạn. Lua script/Redis Function phù hợp khi cần kiểm tra và cập nhật có điều kiện tại server.

Trong Redis Cluster, các thao tác nhiều key phải tuân thủ quy tắc hash slot; một script cập nhật hai RedisJSON key ở hai primary **không tự trở thành transaction phân tán**. Nếu một tài liệu JSON có thể lưu các trường cần cập nhật cùng nhau mà không làm nó quá lớn/hot, việc giữ cùng key có thể đơn giản hóa atomicity.

## 11. Retry, idempotency và kết quả không xác định sau timeout

Hãy xem một request gửi:

```redis
JSON.ARRAPPEND order:42 '$.events' '{"id":"event-A","type":"paid"}'
```

Redis đã thêm phần tử nhưng phản hồi bị mất do mạng. Client không biết chắc lệnh đã chạy. Nếu gửi lại vô điều kiện, `event-A` có thể xuất hiện hai lần.

| Phép cập nhật | Idempotent nếu lặp lại cùng lệnh? | Vì sao |
|---|---|---|
| `JSON.SET key '$.name' '"An"'` | Thường có, nếu trạng thái khác không bị tác động | Đặt cùng một giá trị |
| `JSON.SET key '$.profile' '{"x":1}'` | Có xu hướng idempotent nhưng có thể ghi đè cập nhật mới hơn | Cần version/CAS nếu có concurrency |
| `JSON.NUMINCRBY ... 1` | **Không** | Mỗi lần gọi đều cộng tiếp |
| `JSON.NUMMULTBY ... 2` | **Không** | Nhân tiếp mỗi lần |
| `JSON.STRAPPEND ... '"x"'` | **Không** | Nối thêm x mỗi lần |
| `JSON.ARRAPPEND ... value` | **Không** | Thêm phần tử mới mỗi lần |
| `JSON.ARRPOP` | **Không** | Lấy và xóa phần tử tiếp theo |
| `JSON.ARRTRIM ... 0 9` | Thường cùng kết quả nếu không có ghi xen giữa | Nhưng có thể xóa dữ liệu mới nếu thứ tự thay đổi |
| `JSON.MERGE` cùng một patch object | Thường cho cùng trạng thái khi không có ghi xen giữa | Patch vẫn có thể xóa/cập nhật dữ liệu đến muộn |

**Không suy ra “server đã trả lỗi timeout” nghĩa là lệnh chưa chạy.** Nếu một thao tác không idempotent, cần correlation ID/event ID, deduplication, kiểm tra trạng thái đã commit hoặc API hỗ trợ idempotency key.

### 11.1. Dùng event ID để tránh ARRAPPEND trùng

Một mô hình là lưu các event theo ID trong một RedisJSON object:

```json
{
  "eventsById": {
    "event-A": {
      "type": "paid",
      "amount": 100
    }
  }
}
```

Nếu nghiệp vụ chỉ muốn ghi một event duy nhất, có thể dùng `JSON.SET key '$.eventsById.event-A' value NX` khi path cha đã tồn tại. Nhưng điều này **không tự đảm bảo xử lý side effect đúng một lần xuyên database/Redis**. Với sự kiện cần lưu bền, dùng database/outbox và một cơ chế idempotency cho cả luồng.

Nếu event ID chứa dấu chấm, khoảng trắng, dấu ngoặc hoặc ký tự đặc biệt, không nối trực tiếp vào JSONPath dot notation. Dùng cú pháp bracket với escaping phù hợp hoặc thay schema thành key riêng để tránh path injection.

## 12. TTL, xóa dữ liệu và vòng đời JSON document

TTL Redis thông thường áp dụng **theo Redis key chứa cả JSON document**, không tự áp dụng riêng cho một property hoặc phần tử array:

```bash
redis-cli JSON.SET lab:json:ttl '$' '{"name":"An","views":10,"tags":["a"]}'
redis-cli EXPIRE lab:json:ttl 120
redis-cli TTL lab:json:ttl
redis-cli JSON.NUMINCRBY lab:json:ttl '$.views' 1
redis-cli TTL lab:json:ttl
```

Trong hành vi thông thường của các lệnh cập nhật RedisJSON, việc thay đổi nội dung document **không mặc định xóa TTL cấp key đã có**. TTL vẫn giảm theo thời gian; không bị reset về 120 giây sau mỗi lần cập nhật.

Nếu key hết hạn, toàn bộ tài liệu biến mất và việc gọi `JSON.NUMINCRBY`/`JSON.STRAPPEND` vào key thiếu có thể trả lỗi. Đừng ngầm coi số thiếu là 0 giống `INCR` của Redis String.

**Nếu cần TTL cho một phần JSON**, có thể lưu expiry timestamp trong property và kiểm tra ở application, hoặc tách phần dữ liệu có vòng đời độc lập sang key riêng. Không dùng `EXPIRE document` để xóa một array item đơn lẻ.

### 12.1. Xóa root, path và xóa theo điều kiện

```bash
redis-cli JSON.SET lab:json:delete '$' '{"name":"An","settings":{"theme":"dark"}}'
redis-cli JSON.DEL lab:json:delete '$.settings.theme'
redis-cli JSON.GET lab:json:delete '$'
redis-cli JSON.DEL lab:json:delete '$'
redis-cli EXISTS lab:json:delete
```

Sau lần `JSON.DEL` đầu, `settings` vẫn là object rỗng `{}`; sau xóa root, Redis key không còn. Trong các luồng cache, việc document hết TTL/eviction cũng làm path không thể truy vấn như trước. Khác với JSON null, path thiếu không nên được giải mã như “giá trị null đã ghi”.

## 13. Java: ánh xạ JSON đúng kiểu và giữ nguyên semantics

Ứng dụng Java có thể dùng Lettuce/Jedis với RedisJSON support phù hợp phiên bản, cùng thư viện JSON như Jackson. Vì API RedisJSON của các bản client có thể khác nhau theo phiên bản, phần dưới dùng **adapter do dự án tự định nghĩa** để minh họa hợp đồng lệnh, tránh bịa tên phương thức client.

### 13.1. Tạo document từ POJO hoặc Jackson JsonNode

Ví dụ với Jackson (các dependency phải được cấu hình trong ứng dụng):

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

public final class ProductJsonBuilder {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    public static String createProductJson() throws Exception {
        ObjectNode root = MAPPER.createObjectNode();
        root.put("id", "sku-42");
        root.put("name", "Binh giu nhiet");
        root.put("price", 249000);
        root.put("stock", 12);
        root.putArray("tags").add("gia-dung").add("du-lich");
        ObjectNode details = root.putObject("details");
        details.put("color", "xanh");
        details.put("warrantyMonths", 12);
        return MAPPER.writeValueAsString(root);
    }

    public static void main(String[] args) throws Exception {
        String json = createProductJson();
        JsonNode decoded = MAPPER.readTree(json);
        System.out.println(decoded.get("stock").asInt()); // 12
    }
}
```

Truyền kết quả `createProductJson()` làm **value JSON** cho lệnh `JSON.SET key '$' value`. Không “escape” JSON hai lần: ví dụ nếu client helper đã nhận POJO và serialize giúp bạn, truyền chuỗi JSON đã serialize như một JSON string khác có thể tạo ra root kiểu string thay vì object.

### 13.2. Adapter API minh họa

```java
import java.math.BigDecimal;
import java.util.List;

interface JsonDocumentPort {
    void set(String key, String path, String jsonValue);
    String get(String key, String path);
    List<Long> appendToArray(String key, String path,
                             List<String> jsonValues);
    String incrementNumber(String key, String path, BigDecimal amount);
    void merge(String key, String path, String jsonMergePatch);
}
```

**Hợp đồng bắt buộc đối với implementation:**

1. `set` chuyển JSON text hợp lệ cho `JSON.SET`, không coi mọi input là string literal.
2. `appendToArray` gọi `JSON.ARRAPPEND` và xử lý nhiều kết quả theo JSONPath.
3. `incrementNumber` gọi `JSON.NUMINCRBY`, trả kết quả đủ để phân biệt không match/sai kiểu và một hay nhiều numeric value.
4. `merge` dùng ngữ nghĩa RFC7396; kiểm soát khi patch có field `null`.
5. Timeout/ACL/WRONGTYPE/JSON syntax error là lỗi, **không** tự biến thành tài liệu trống hoặc số 0.

Nếu chọn `BigDecimal` trong adapter, **không hứa RedisJSON sẽ giữ chính xác decimal giống BigDecimal** cho mọi phép tính. Xác định quy tắc chuyển đổi, miền giá trị và cách làm tròn của phía server.

### 13.3. Ví dụ domain service tránh GET–SET khi tăng số lượng

```java
public final class ProductViewService {
    private final JsonDocumentPort json;

    public ProductViewService(JsonDocumentPort json) {
        this.json = json;
    }

    public void registerView(String productId) {
        String key = "product:" + productId;
        // Adapter thực thi JSON.NUMINCRBY key $.views 1.
        // views phải tồn tại và có kiểu JSON number.
        json.incrementNumber(key, "$.views", java.math.BigDecimal.ONE);
    }

    public void changeTitle(String productId, String newTitle)
            throws Exception {
        String key = "product:" + productId;
        // Cần serialize thành JSON string có dấu quote/escape đúng.
        String serializedTitle =
            new com.fasterxml.jackson.databind.ObjectMapper()
                .writeValueAsString(newTitle);
        json.set(key, "$.name", serializedTitle);
    }
}
```

Đây là code minh họa cách gọi port, chưa bao gồm xác thực product ID, quyền ghi, timeout, idempotency, pooling hay Redis Cluster. Trong dự án thực tế, phải tránh lấy user-supplied key trực tiếp nếu không kiểm tra namespace và giới hạn độ dài.

### 13.4. Xử lý phản hồi nhiều path và JSON null

Với Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class JsonPathResultReader {
    private final ObjectMapper mapper = new ObjectMapper();

    public void inspectGetResult(String rawJson) throws Exception {
        JsonNode result = mapper.readTree(rawJson);
        if (!result.isArray()) {
            throw new IllegalArgumentException("Expected JSONPath array");
        }
        if (result.isEmpty()) {
            System.out.println("No path match");
            return;
        }
        for (JsonNode node : result) {
            if (node.isNull()) {
                System.out.println("Matched JSON null");
            } else if (node.isNumber()) {
                System.out.println("Numeric value: " + node.numberValue());
            } else if (node.isTextual()) {
                System.out.println("String value: " + node.textValue());
            } else {
                System.out.println("Container or boolean: " + node);
            }
        }
    }
}
```

Hàm này dành cho **raw JSON payload do JSON.GET với path bắt đầu `$` trả về**, không áp dụng trực tiếp cho RESP array của mọi command JSON. Một số command mutation trả số nguyên, null hoặc mảng RESP, trong khi số khác trả JSON-encoded string; cần dùng parser theo **lệnh, RESP version và client**.

## 14. Schema, validation, index và rủi ro thay đổi kiểu

RedisJSON không tự áp đặt schema domain. Một service có thể ghi:

```redis
JSON.SET product:42 '$.stock' '"12"'
```

Sau đó `JSON.NUMINCRBY product:42 '$.stock' -1` không thể thao tác như number hợp lệ, vì `"12"` là **string**, không phải number. Tương tự, một field `tags` bị thay từ array thành object sẽ làm `JSON.ARRAPPEND` sai kiểu.

### 14.1. Kiểm tra kiểu trước khi triển khai

```bash
redis-cli JSON.TYPE lab:json:product:42 '$.stock'
redis-cli JSON.TYPE lab:json:product:42 '$.tags'
redis-cli JSON.TYPE lab:json:product:42 '$.details'
redis-cli JSON.ARRLEN lab:json:product:42 '$.tags'
redis-cli JSON.OBJLEN lab:json:product:42 '$.details'
```

Lưu ý kiểm tra kiểu bằng một lệnh rồi ghi bằng lệnh khác vẫn có race. Để bảo đảm bất biến nghiêm ngặt, logic **kiểm tra và cập nhật** phải cùng transaction/script hoặc được thực thi ở nguồn dữ liệu có bảo đảm phù hợp.

### 14.2. Quản lý version schema

Nếu bản v1 lưu `details.color` là string, bản v2 thay bằng object `{"code":"BLUE","label":"Xanh"}`, các worker cũ có thể tiếp tục gọi `JSON.STRAPPEND $.details.color` và gặp lỗi hoặc tạo dữ liệu sai.

Một cách thiết kế:

```json
{
  "schemaVersion": 2,
  "id": "sku-42",
  "details": {
    "color": {"code": "BLUE", "label": "Xanh"}
  }
}
```

Ứng dụng đọc version, triển khai migration có kiểm soát và không lẫn code ghi hai schema. Với dữ liệu cache có thể tái dựng, đôi khi dễ hơn là **đổi namespace key theo version** và nạp lại từ database.

### 14.3. Tài liệu JSON có index tìm kiếm không tự có?

RedisJSON lưu và cho phép cập nhật tài liệu, nhưng **không có nghĩa mọi property tự được lập chỉ mục cho tìm kiếm đa document**. Nếu cần tìm mọi sản phẩm có `stock>0` và `details.color="xanh"`, phải tạo index bằng Redis Search/Query Engine hỗ trợ JSON hoặc dùng nguồn dữ liệu thích hợp.

Việc cập nhật một property có thể kéo theo chi phí duy trì chỉ mục bên ngoài và ảnh hưởng độ trễ. Không coi `JSON.GET` trên một key là tương đương truy vấn tìm kiếm nhiều document.

## 15. Hiệu năng: khi nào cập nhật từng path thực sự tốt hơn?

Một command JSON được gửi với payload nhỏ có thể tiết kiệm **network bytes** so với tải và ghi lại toàn bộ document. Nhưng chi phí tại server còn phụ thuộc kích thước tài liệu, số match, loại cập nhật và mức độ phải tái cấu trúc array/object.

| Thao tác | Mẫu chi phí đáng chú ý | Khuyến nghị |
|---|---|---|
| `JSON.SET` root lớn | Thay toàn document, parse/serialize dữ liệu lớn | Chỉ ghi root khi thật cần |
| `JSON.SET` một field | Giới hạn payload gửi, nhưng có thể phải cập nhật cấu trúc nội bộ | Chọn path cụ thể |
| `JSON.NUMINCRBY` một number | Thao tác nhỏ trên một match | Phù hợp cho counter đơn |
| `JSON.STRAPPEND` text dài | String có thể tăng không giới hạn | Giới hạn kích thước và tần suất |
| `JSON.ARRAPPEND` | Array tăng theo thời gian | Đặt quota/cắt lịch sử khi được phép |
| `JSON.ARRINSERT` giữa array lớn | Phải dịch phần tử | Tránh dùng làm hàng đợi tốc độ cao |
| `JSON.ARRTRIM` | Xóa ngoài đoạn, có chi phí phụ thuộc array | Chỉ trim dữ liệu có thể mất |
| `JSON.MERGE` object lớn | Có thể đi sâu, thay array và xóa property | Review patch và dung lượng |
| JSONPath wildcard/recursive | Có thể tìm nhiều match, scan phạm vi lớn | Hạn chế wildcard trong write |

### 15.1. Big document và hot key

Một JSON document chứa hàng chục nghìn items hoặc mảng lịch sử không giới hạn có nguy cơ trở thành **big key**. Nếu nhiều request đồng thời sửa cùng key, đó cũng là **hot key**, vì một key thuộc một primary Redis Cluster.

Cách giảm rủi ro:

1. Tách mảng lịch sử dài sang Streams/List hoặc các key theo trang nếu cần quản lý riêng.
2. Giữ thông tin product cơ bản trong JSON document nhỏ, các biến động lượng cao như view count có thể tách Redis String counter hoặc key riêng.
3. Tránh JSONPath recursive writes trên tài liệu quá lớn.
4. Đo latency p95/p99, memory, network và kích thước key thực tế.
5. Có giới hạn kích thước văn bản, số phần tử array và độ sâu document.

### 15.2. Lệnh chẩn đoán

```bash
redis-cli EXISTS lab:json:product:42
redis-cli JSON.GET lab:json:product:42 '$'
redis-cli JSON.TYPE lab:json:product:42 '$.stock'
redis-cli JSON.ARRLEN lab:json:product:42 '$.tags'
redis-cli JSON.OBJLEN lab:json:product:42 '$.details'
redis-cli MEMORY USAGE lab:json:product:42
redis-cli TTL lab:json:product:42
redis-cli INFO memory
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

`MEMORY USAGE` là ước tính memory của Redis key, bao gồm overhead triển khai; không phải số byte của JSON text được trả qua mạng. `SLOWLOG` không phản ánh toàn bộ độ trễ mạng/parse Java và không tự chỉ ra path nào là hot. Nên đo số lệnh/mỗi request, kích thước payload, lỗi sai kiểu và thời gian thực hiện ở tầng API.

## 16. Redis Cluster, persistence và quyền truy cập

### 16.1. Ranh giới một document

Một RedisJSON document là **một Redis key**, nằm ở một hash slot và được xử lý bởi một primary. Các thao tác path trên cùng document được định tuyến về primary ấy. Redis Cluster không tự chia một document lớn thành nhiều primary theo các property.

Khi cập nhật nhiều JSON key trong một script/transaction, các key cần đáp ứng ràng buộc same-slot. Dùng hash tag có chủ đích nếu hai key phải cùng slot, nhưng không gom mọi document dưới một hash tag chung rồi tạo hot shard.

### 16.2. Atomicity khác với durability

`JSON.NUMINCRBY` hoặc `JSON.ARRAPPEND` có thể được xử lý nguyên tử trên primary, nhưng kết quả đã trả thành công **không tự bảo đảm** đã được fsync xuống đĩa hoặc replica đã nhận. AOF/RDB, replication, failover và backup ảnh hưởng RPO/RTO.

Nếu dữ liệu gồm đơn hàng/thanh toán không thể mất, RedisJSON thường nên là cache hoặc lớp dữ liệu phục vụ nhanh, không thay thế nguồn có transaction và lịch sử ghi bền vững trừ khi kiến trúc đã đánh giá kỹ những bảo đảm cần thiết.

### 16.3. ACL, path injection và JSON đầu vào

Redis ACL thường phân quyền theo command/key pattern, **không tự trở thành hệ phân quyền từng property JSON theo domain**. Một tài khoản được phép `JSON.SET` trên key có thể sửa những path ngoài quyền nghiệp vụ nếu ứng dụng để client tự chọn path.

Không nhận raw JSONPath từ user rồi truyền trực tiếp cho các lệnh ghi nếu chưa kiểm soát: wildcard như `$..price` có thể sửa nhiều vị trí ngoài ý định. Định nghĩa danh sách path được phép hoặc mapping từ field nghiệp vụ sang path nội bộ.

Với RedisJSON chứa thông tin người dùng, cần áp dụng TLS/ACL/secret management, retention, mã hóa phù hợp, validation payload và logging không làm lộ PII. Đặc biệt, không đưa nguyên document vào log lỗi nếu có token, địa chỉ hoặc thông tin thanh toán.

## 17. Bài thực hành có lời giải định hướng

Chỉ chạy các lệnh tạo/xóa ví dụ trên Redis lab có JSON support. Mỗi bài dùng namespace `lab:json:` để tránh đụng dữ liệu hệ thống thật.

### Bài 1 — Cập nhật chuỗi, số và JSON null

```bash
redis-cli JSON.SET lab:json:ex1 '$' '{"title":"Hello","views":2,"note":null}'
redis-cli JSON.STRAPPEND lab:json:ex1 '$.title' '" Redis"'
redis-cli JSON.NUMINCRBY lab:json:ex1 '$.views' 3
redis-cli JSON.GET lab:json:ex1 '$'
redis-cli JSON.GET lab:json:ex1 '$.note'
redis-cli JSON.GET lab:json:ex1 '$.absent'
```

**Đáp án:** `title="Hello Redis"`, `views=5`, `note` vẫn tồn tại với JSON null; `absent` không có path match. Giải thích tại sao kết quả `[null]` và `[]` khác nhau.

### Bài 2 — NX, XX và kiểu số

```bash
redis-cli JSON.SET lab:json:ex2 '$' '{"stock":5}'
redis-cli JSON.SET lab:json:ex2 '$.stock' 8 NX
redis-cli JSON.SET lab:json:ex2 '$.stock' 8 XX
redis-cli JSON.SET lab:json:ex2 '$.stock' '"8"'
redis-cli JSON.NUMINCRBY lab:json:ex2 '$.stock' -1
```

**Đáp án:** NX không ghi vì field đã tồn tại; XX ghi thành 8. Sau đó lệnh SET ghi string `"8"`, khiến NUMINCRBY không có numeric match hợp lệ. Không tự coi string trông giống số là JSON number.

### Bài 3 — Nối, chèn và cắt mảng

```bash
redis-cli JSON.SET lab:json:ex3 '$' '{"tags":["red","blue"]}'
redis-cli JSON.ARRAPPEND lab:json:ex3 '$.tags' '"green"'
redis-cli JSON.ARRINSERT lab:json:ex3 '$.tags' 1 '"yellow"'
redis-cli JSON.ARRTRIM lab:json:ex3 '$.tags' 1 2
redis-cli JSON.GET lab:json:ex3 '$.tags'
```

**Đáp án:** sau append là `["red","blue","green"]`; sau insert thành `["red","yellow","blue","green"]`; sau trim giữ chỉ số 1..2 nên còn `["yellow","blue"]`. Stop của ARRTRIM là inclusive.

### Bài 4 — ARRPOP và phần tử JSON null

```bash
redis-cli JSON.SET lab:json:ex4 '$' '{"values":[1,null,3]}'
redis-cli JSON.ARRPOP lab:json:ex4 '$.values' 1
redis-cli JSON.GET lab:json:ex4 '$.values'
redis-cli JSON.ARRPOP lab:json:ex4 '$.values'
```

**Yêu cầu:** phân biệt phần tử JSON null được pop với tình huống mảng rỗng không còn item; xem chi tiết RESP/JSON payload trước khi ánh xạ sang Java null. Sau lần pop ở index 1, mảng còn `[1,3]`; pop mặc định tiếp theo lấy số 3.

### Bài 5 — MERGE khác SET

```bash
redis-cli JSON.SET lab:json:ex5 '$' '{"contact":{"email":"a@test.local","phone":"123"},"tags":["a","b"]}'
redis-cli JSON.MERGE lab:json:ex5 '$' '{"contact":{"email":"b@test.local"},"tags":["c"]}'
redis-cli JSON.GET lab:json:ex5 '$'
redis-cli JSON.MERGE lab:json:ex5 '$' '{"contact":{"phone":null}}'
redis-cli JSON.GET lab:json:ex5 '$'
```

**Đáp án:** merge đầu giữ `contact.phone`, đổi email và **thay** mảng tags bằng `["c"]`. Merge sau xóa property `phone`. Nếu muốn `phone:null` thật, dùng `JSON.SET '$.contact.phone' null`.

### Bài 6 — Đếm nhiều vị trí bằng JSONPath

```bash
redis-cli JSON.SET lab:json:ex6 '$' '{"items":[{"qty":1},{"qty":3},{"qty":"unknown"}]}'
redis-cli JSON.NUMINCRBY lab:json:ex6 '$.items[*].qty' 2
redis-cli JSON.GET lab:json:ex6 '$.items[*].qty'
```

**Đáp án:** hai qty số trở thành 3 và 5; string `"unknown"` giữ nguyên. Phân tích mảng kết quả nhiều match và lý do không coi tất cả mục là numeric.

### Bài 7 — Lost update giữa hai Java worker

Hai worker cùng `JSON.GET` document có `stock=10`, một worker giảm stock xuống 9, worker kia đổi name. Cả hai ghi lại toàn bộ document tại root.

**Yêu cầu:** xây một lịch thực thi làm mất stock=9; sửa thiết kế bằng `JSON.NUMINCRBY '$.stock' -1` và `JSON.SET '$.name' '"new"'`. Sau đó giải thích vì sao cách mới vẫn **chưa đủ** nếu phải kiểm tra stock không âm.

### Bài 8 — Xây API PATCH có schema

Thiết kế HTTP PATCH cho sản phẩm với ba thao tác: đổi tên, thêm tag và cập nhật object contact. Quy ước:

- Chỉ cho phép những path đã duyệt, không nhận raw JSONPath của client.
- `name` phải là non-empty JSON string, có giới hạn chiều dài.
- `tags` tối đa 20 phần tử, tránh append trùng theo nhu cầu nghiệp vụ.
- Patch `contact.phone:null` nghĩa là **xóa field** theo RFC7396; nếu cần lưu JSON null thật, dùng operation khác.
- Mỗi request có idempotency key, validation và chính sách retry.

**Bài toán mở:** Nếu phải append tag chỉ khi chưa có và array chưa đầy, cách `ARRINDEX` rồi `ARRAPPEND` bằng hai lệnh có race nào? Cần thiết kế kiểm tra–ghi nguyên tử ra sao?

## 18. Câu hỏi tự kiểm tra

1. Redis String chứa text JSON khác RedisJSON document ở điểm gì?
2. Vì sao `JSON.SET key '$' value` có thể tạo document trên key vắng mặt nhưng ghi `$.x` thường không?
3. `JSON.SET ... NX` kiểm tra Redis key hay JSON path?
4. Sự khác nhau của root `$` và `.` khi dùng với JSON.GET là gì?
5. Vì sao `JSON.STRAPPEND` cần đối số là JSON string literal hợp lệ?
6. Nối `" Redis"` vào `"Xin chao"` khác gì dùng JSON.SET đặt chuỗi mới?
7. Vì sao `JSON.NUMINCRBY` giúp tránh lost update nhưng không tự cấm stock âm?
8. Khi JSONPath có nhiều match, nếu một match không phải number, những match khác có thể thay đổi không?
9. `JSON.NUMMULTBY` khác `JSON.NUMINCRBY` thế nào?
10. Vì sao không nên dùng floating-point multiply trực tiếp làm kế toán tiền?
11. `JSON.ARRAPPEND '$.tags' '"x"'` khác `JSON.ARRAPPEND '$.tags' '["x"]'` thế nào?
12. `JSON.ARRINSERT` chèn trước hay sau index?
13. `JSON.ARRPOP` mặc định xóa phần tử đầu hay cuối?
14. Stop index của `JSON.ARRTRIM` có được bao gồm không?
15. `JSON.SET '$.obj' '{"a":1}'` khác `JSON.MERGE '$.obj' '{"a":1}'` ở cách giữ field cũ ra sao?
16. Trong JSON Merge Patch, property với value null có nghĩa gì?
17. `JSON.DEL '$.x'` khác `JSON.SET '$.x' null` thế nào?
18. `JSON.CLEAR` trên object/array làm gì và khác xóa cả document thế nào?
19. Vì sao retry `JSON.NUMINCRBY` hoặc `JSON.ARRAPPEND` sau socket timeout có thể tính trùng?
20. TTL của JSON document có tự hết hạn riêng từng array item không?
21. Một RedisJSON key có thể trải các property của nó trên nhiều Redis Cluster primary không?
22. Vì sao cho client tự truyền JSONPath vào command ghi có rủi ro?
23. Khi nào bạn nên tách một array lớn sang Streams hoặc List?
24. Vì sao cần schema version khi nhiều Java service cùng cập nhật document JSON?

## 19. Checklist trước khi triển khai

| Hạng mục | Cần xác nhận |
|---|---|
| **Redis server** | Có RedisJSON, đúng phiên bản và quyền ACL |
| **Kiểu dữ liệu** | Key là JSON document, không phải String chứa text JSON |
| **JSONPath** | Dùng `$` hay legacy `.` có chủ ý; kiểm soát wildcard writes |
| **Input** | JSON hợp lệ, quoted string đúng, validation số và Unicode |
| **Lệnh cập nhật** | SET/STRAPPEND/NUMINCRBY/NUMMULTBY/ARR*/MERGE đúng ngữ nghĩa |
| **Path thiếu** | Phân biệt JSON null, thiếu path, thiếu key và sai kiểu |
| **Merge patch** | Null xóa property, array bị thay thế, không tự append |
| **Atomicity** | Một lệnh nguyên tử khác nhiều lệnh GET–SET; rule nhiều field cần điều kiện chung |
| **Retry** | Idempotency/dedup với số học, append, pop |
| **TTL** | Hạn ở cấp document; cập nhật không tự reset TTL |
| **Performance** | Giới hạn array/string/object, tránh JSONPath rộng/hot key |
| **Java mapping** | Parse JSON-encoded string vs RESP arrays theo lệnh/client |
| **Cluster** | Một document thuộc một slot; multi-key operation cần thiết kế riêng |
| **Vận hành** | Metrics latency, memory, lỗi JSON path/type, backup/replication |
| **Bảo mật** | ACL/TLS, allowlist path, schema validation, tránh log PII |

## 20. Tổng kết

| Nhu cầu | Lệnh/cách làm | Điều phải nhớ |
|---|---|---|
| Thay toàn bộ hoặc một phần giá trị | `JSON.SET` | Chọn path chính xác; SET object có thể làm mất field cũ |
| Chỉ đặt khi path thiếu/có sẵn | `JSON.SET ... NX/XX` | Điều kiện theo path, không phải CAS giá trị |
| Nối chuỗi | `JSON.STRAPPEND` | Đối số là JSON string literal |
| Cộng/trừ số | `JSON.NUMINCRBY` | Không bảo đảm điều kiện stock không âm |
| Nhân số | `JSON.NUMMULTBY` | Chú ý floating-point và miền số |
| Thêm cuối mảng | `JSON.ARRAPPEND` | Nối JSON values, không tự dedup |
| Chèn vào mảng | `JSON.ARRINSERT` | Chèn trước index, chi phí dịch phần tử |
| Lấy rồi xóa phần tử | `JSON.ARRPOP` | Mặc định phần tử cuối, không có ACK |
| Giữ một đoạn mảng | `JSON.ARRTRIM` | Stop index bao gồm, dữ liệu ngoài đoạn bị xóa |
| Merge object | `JSON.MERGE` | RFC7396: null xóa property, array replace |
| Xóa field | `JSON.DEL` | Khác gán JSON null |
| Làm rỗng array/object | `JSON.CLEAR` | Khác xóa document |
| Xem kiểu/kích thước | `JSON.TYPE/ARRLEN/OBJLEN` | Không thay thế schema và validation |

**Kết luận:** RedisJSON cho phép cập nhật **chuỗi, số, mảng và đối tượng** tại những path cụ thể mà không phải tải và ghi lại toàn bộ tài liệu. Hiệu quả và tính đúng phụ thuộc vào việc chọn đúng lệnh, hiểu rõ JSONPath và kiểu phản hồi, kiểm soát path thiếu/JSON null, phòng chống retry trùng và giữ nguyên các bất biến nghiệp vụ. Với Java, nên bọc các lệnh bằng adapter có validation, đo hiệu năng trên workload thực và tách dữ liệu quan trọng sang nguồn lưu trữ có bảo đảm phù hợp khi cần.

### Tài liệu tham khảo chính thức

- [RedisJSON data type](https://redis.io/docs/latest/develop/data-types/json/) — mô hình JSON, ví dụ truy cập.
- [JSON.SET](https://redis.io/docs/latest/commands/json.set/) và [JSON.GET](https://redis.io/docs/latest/commands/json.get/) — tạo, thay thế, đọc theo path.
- [JSON.STRAPPEND](https://redis.io/docs/latest/commands/json.strappend/) — nối JSON string.
- [JSON.NUMINCRBY](https://redis.io/docs/latest/commands/json.numincrby/) và [JSON.NUMMULTBY](https://redis.io/docs/latest/commands/json.nummultby/) — số học trong document.
- [JSON.ARRAPPEND](https://redis.io/docs/latest/commands/json.arrappend/), [JSON.ARRINSERT](https://redis.io/docs/latest/commands/json.arrinsert/), [JSON.ARRPOP](https://redis.io/docs/latest/commands/json.arrpop/) và [JSON.ARRTRIM](https://redis.io/docs/latest/commands/json.arrtrim/) — thao tác array.
- [JSON.MERGE](https://redis.io/docs/latest/commands/json.merge/) — JSON Merge Patch theo RFC7396.
- [JSON.DEL](https://redis.io/docs/latest/commands/json.del/), [JSON.CLEAR](https://redis.io/docs/latest/commands/json.clear/), [JSON.TYPE](https://redis.io/docs/latest/commands/json.type/) — xóa, làm rỗng và kiểm tra kiểu.
- [RFC 7396](https://www.rfc-editor.org/rfc/rfc7396) — ngữ nghĩa JSON Merge Patch.
