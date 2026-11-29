# JSON.SET, JSON.GET và JSON.DEL

## 1. Vì sao lưu JSON trong Redis?

Redis thường được biết đến như hệ thống khóa–giá trị với String, Hash, List, Set, Sorted Set và Streams. Trong ứng dụng Java, nhiều đối tượng nghiệp vụ lại có cấu trúc **lồng nhau**: hồ sơ người dùng có địa chỉ, đơn hàng có danh sách sản phẩm, cấu hình giao diện có nhóm tùy chọn. Chuyển toàn bộ đối tượng thành một String JSON bằng `SET` rất đơn giản, nhưng khi chỉ sửa một trường nhỏ, ứng dụng thường phải `GET` cả chuỗi, phân tích JSON rồi `SET` lại toàn bộ.

Khi Redis có khả năng **RedisJSON**, dữ liệu có thể được lưu như một **tài liệu JSON có cấu trúc**, hỗ trợ thao tác theo đường dẫn:

- `JSON.SET`: tạo hoặc cập nhật một giá trị JSON tại đường dẫn chỉ định.
- `JSON.GET`: đọc toàn bộ tài liệu hoặc một/một số phần theo đường dẫn.
- `JSON.DEL`: xóa tài liệu hoặc xóa phần tử/trường khớp đường dẫn.

Ví dụ một tài liệu hồ sơ:

~~~json
{
  "id": 42,
  "name": "An",
  "address": {
    "city": "Da Nang",
    "country": "VN"
  },
  "skills": ["java", "redis"],
  "visits": 10
}
~~~

Ứng dụng có thể chỉ lấy `address.city` hoặc thay `visits` mà không bắt buộc truyền toàn bộ JSON qua mạng cho mỗi thao tác.

**Ranh giới quan trọng:** `JSON.SET`, `JSON.GET` và `JSON.DEL` **không phải lệnh trên String JSON thông thường của Redis core**. Chúng cần Redis hỗ trợ kiểu tài liệu JSON, chẳng hạn môi trường Redis Stack/RedisJSON hoặc bản Redis tích hợp tính năng JSON tương thích. Không được giả định mọi Redis server chỉ có các lệnh `GET`/`SET` đều hỗ trợ `JSON.*`.

Trong module học về Redis, bài này thuộc chương **JSON** và tập trung vào ba lệnh nền tảng trên; những lệnh khác như `JSON.NUMINCRBY`, `JSON.ARRAPPEND` và `JSON.MERGE` chỉ được giới thiệu khi giúp tránh dùng sai ba lệnh chính.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt Redis String chứa văn bản JSON với tài liệu RedisJSON có thể truy vấn theo path.
2. Tạo và cập nhật tài liệu bằng `JSON.SET` với đường dẫn `$` và các đường dẫn con.
3. Đọc đúng kết quả `JSON.GET`, đặc biệt sự khác nhau giữa JSONPath `$` và cú pháp đường dẫn kiểu cũ `.`.
4. Xóa an toàn một field, một phần tử mảng hoặc toàn bộ tài liệu bằng `JSON.DEL`.
5. Hiểu giá trị trả về, đường dẫn không tồn tại, `NX`/`XX`, lỗi kiểu và tác động lên TTL.
6. Thiết kế thao tác Java, điều kiện cập nhật đồng thời, ACL và giới hạn hiệu năng cho JSON trong Redis.

## 2. Xác nhận Redis đang hỗ trợ JSON

Trước khi chạy ví dụ, hãy kết nối tới **instance thử nghiệm** đã bật tính năng JSON:

~~~bash
redis-cli -h 127.0.0.1 -p 6379
~~~

Ở chế độ tương tác:

~~~redis
PING
# PONG

COMMAND INFO JSON.SET
~~~

Nếu server hỗ trợ và user có quyền hỏi thông tin lệnh, Redis trả metadata của `JSON.SET`. Nếu không hỗ trợ, kết quả có thể là thông tin không tồn tại hoặc khi chạy thử `JSON.SET` sẽ gặp lỗi `unknown command`. Trên Redis có module kiểu cũ, `MODULE LIST` có thể giúp xác nhận module được nạp; trên các bản Redis tích hợp JSON, **không nên chỉ dựa vào MODULE LIST** để quyết định có hỗ trợ lệnh hay không.

Các ví dụ `redis-cli` bên dưới giả định:

- Server có `JSON.SET`, `JSON.GET` và `JSON.DEL`.
- User Redis có quyền chạy các lệnh này trên khóa `lab:json:*`.
- Dữ liệu thử nghiệm dùng prefix `lab:json:` để không đụng khóa nghiệp vụ.
- Không cần credential trong ví dụ; khi triển khai thật phải cấu hình ACL/TLS phù hợp.

### JSON String thông thường không giống RedisJSON

~~~redis
SET lab:json:as-string "{\"id\":42,\"name\":\"An\"}"
GET lab:json:as-string
# "{\"id\":42,\"name\":\"An\"}" ở lớp chuỗi phản hồi
~~~

Đây vẫn là kiểu **String**:

~~~redis
TYPE lab:json:as-string
# string
~~~

Redis không tự chuyển khóa này thành RedisJSON chỉ vì value bắt đầu bằng `{`. Thử `JSON.GET lab:json:as-string` có thể trả lỗi kiểu, còn `GET` trên một khóa RedisJSON cũng không phải phương thức đọc đúng kiểu tài liệu đó. Nên dùng một namespace riêng cho JSON, tránh hai phiên bản ứng dụng ghi cùng tên khóa theo hai kiểu khác nhau.

## 3. Đường dẫn JSON: $ và . có ý nghĩa gì?

Ba lệnh của bài sử dụng **path** để chọn vị trí thao tác trong tài liệu JSON. Nên phân biệt hai họ cú pháp:

| Dạng | Ví dụ | Ý nghĩa |
|---|---|---|
| JSONPath mới | `$` | Tài liệu JSON gốc |
| JSONPath mới | `$.name` | Field `name` ở root |
| JSONPath mới | `$.address.city` | Field `city` bên trong `address` |
| JSONPath mới | `$.skills[0]` | Phần tử đầu tiên của mảng `skills` |
| JSONPath mới | `$.skills[*]` | Các phần tử của mảng `skills` |
| Đường dẫn kiểu cũ | `.` | Tài liệu gốc |
| Đường dẫn kiểu cũ | `.name` | Field `name` ở root |
| Đường dẫn kiểu cũ | `.address.city` | Field con theo dạng truyền thống |

**Khuyến nghị:** đối với ứng dụng mới, dùng JSONPath bắt đầu bằng `$` một cách nhất quán. Một số chức năng và **hình dạng kết quả** của đường dẫn bắt đầu `$` khác với đường dẫn bắt đầu `.`; đặc biệt quan trọng khi parse phản hồi ở Java.

### JSONPath có thể khớp nhiều vị trí

Ví dụ tài liệu:

~~~json
{
  "items": [
    {"sku": "A", "price": 100},
    {"sku": "B", "price": 200}
  ]
}
~~~

Đường dẫn `$.items[0].price` chọn một giá, còn `$.items[*].price` có thể chọn nhiều giá. Khi sử dụng wildcard, cần hiểu một lần gọi có thể đọc hoặc tác động **nhiều vị trí**, thay vì chỉ một field.

### Không ghép path tùy ý từ đầu vào không đáng tin

Một path chứa wildcard, chỉ số mảng hoặc truy vấn đệ quy có phạm vi khác hẳn tên field đơn giản. Nếu API nhận path từ người dùng, không để họ tự do gửi `$` hoặc `$..*` rồi thực hiện thao tác ghi/xóa trên dữ liệu không được phép; hãy **allowlist những trường hợp hợp lệ** hoặc ánh xạ input thành path được ứng dụng kiểm soát.

## 4. JSON.SET: cú pháp và cách tạo tài liệu

Cú pháp:

~~~text
JSON.SET key path value [NX | XX]
~~~

Trong đó:

- `key`: khóa Redis chứa tài liệu JSON.
- `path`: vị trí cần tạo hoặc cập nhật, thường là `$` cho toàn tài liệu.
- `value`: **giá trị JSON hợp lệ** được gửi như một đối số lệnh.
- `NX` / `XX`: điều kiện để tránh cập nhật ngoài ý muốn tùy sự tồn tại của vị trí được chọn.

Tạo một tài liệu JSON tại root:

~~~redis
JSON.SET lab:json:profile:42 $ '{"id":42,"name":"An","visits":10,"active":true,"address":{"city":"Da Nang","country":"VN"},"skills":["java","redis"]}'
# OK
~~~

**Lưu ý cú pháp khi dùng redis-cli:** dấu nháy đơn bao bên ngoài giúp CLI truyền cả object JSON thành **một đối số**; bản JSON bên trong dùng dấu nháy kép đúng chuẩn. Khi gọi từ Java, cần gửi chuỗi JSON hợp lệ qua client, không gửi cả dấu nháy shell như một phần dữ liệu.

Khi `JSON.SET` tạo khóa mới tại root thành công, khóa mang kiểu tài liệu JSON của môi trường Redis hỗ trợ JSON. Nó **không** trở thành String chỉ vì dữ liệu có thể serialize thành văn bản JSON.

### Một số dạng JSON hợp lệ

~~~redis
JSON.SET lab:json:scalar:number $ 42
JSON.SET lab:json:scalar:bool $ true
JSON.SET lab:json:scalar:null $ null
JSON.SET lab:json:array $ '[1,2,3]'
JSON.SET lab:json:object $ '{"status":"draft"}'
~~~

JSON root **không bắt buộc là object**; RedisJSON có thể lưu số, boolean, null, String, mảng hoặc object JSON. Chọn schema root rõ ràng để client không bất ngờ khi đọc lại hoặc cập nhật một path con.

### JSON string cần dấu nháy JSON

Để lưu chuỗi `hello` làm giá trị JSON root, đối số value phải là JSON string:

~~~redis
JSON.SET lab:json:scalar:text $ '"hello"'
~~~

Nếu gửi `hello` không có dấu nháy JSON, nó **không phải** JSON value hợp lệ. Đừng nhầm việc shell có dấu nháy để gom đối số với việc JSON cần dấu nháy kép để biểu diễn kiểu String.

## 5. JSON.SET cập nhật một trường thay vì toàn bộ object

Sau khi tạo `lab:json:profile:42`, cập nhật tên:

~~~redis
JSON.SET lab:json:profile:42 $.name '"Binh"'
# OK

JSON.GET lab:json:profile:42 $.name
# ["Binh"] (JSON được serialize thành chuỗi phản hồi)
~~~

Đổi thành phố trong object lồng nhau:

~~~redis
JSON.SET lab:json:profile:42 $.address.city '"Ha Noi"'
# OK
~~~

Đặt giá trị số:

~~~redis
JSON.SET lab:json:profile:42 $.visits 11
# OK
~~~

Đặt boolean:

~~~redis
JSON.SET lab:json:profile:42 $.active false
# OK
~~~

Đặt một object mới thay cho field đang có:

~~~redis
JSON.SET lab:json:profile:42 $.address '{"city":"Hue","country":"VN"}'
# OK
~~~

Việc viết bằng JSON.SET tại **path con** cho phép Redis xử lý cấu trúc JSON phía server; Java client không cần tải và gửi lại mọi field không liên quan.

### Cập nhật field không phải merge toàn tài liệu

~~~redis
JSON.SET lab:json:profile:42 $.address '{"city":"Hue"}'
~~~

Lệnh trên **thay toàn bộ giá trị tại `$.address`** bằng object mới chỉ có `city`. Nó **không tự giữ** field `country` trước đó. Nếu chỉ muốn đổi thành phố và giữ country, phải ghi chính xác `$.address.city` hoặc dùng cơ chế merge có định nghĩa phù hợp.

Đây là lỗi dữ liệu đáng chú ý: nhìn một lệnh `JSON.SET` cập nhật object tưởng rằng Redis sẽ tự hợp nhất các field cũ và mới, trong khi thao tác **set** nghĩa là thay giá trị tại path.

## 6. Tạo field mới và giới hạn của parent path

Giả sử object `address` đã tồn tại trong tài liệu. Ứng dụng có thể thêm một thuộc tính mới bên dưới object đó theo path:

~~~redis
JSON.SET lab:json:profile:42 $.address.postalCode '"700000"'
# OK trên server hỗ trợ path tương ứng và parent đã có
~~~

Nhưng nếu document chưa có `settings`, gửi:

~~~redis
JSON.SET lab:json:profile:42 $.settings.theme '"dark"'
~~~

không có nghĩa Redis tự tạo toàn bộ nhánh `settings` bằng một chuỗi thao tác ngầm. Trong các thao tác path mới, **đường dẫn cha phải hợp lệ và có thể gán tại đó**; nếu không, lệnh có thể không áp dụng hoặc báo lỗi tùy ngữ nghĩa/path/server.

Cách an toàn cho một tài liệu do ứng dụng kiểm soát:

~~~redis
JSON.SET lab:json:profile:42 $.settings '{"theme":"dark"}'
JSON.SET lab:json:profile:42 $.settings.theme '"light"'
~~~

Nếu cần khởi tạo nhiều nhánh và bảo đảm tính nguyên tử với dữ liệu khác, cân nhắc tạo toàn bộ object tại root một lần hoặc gói các thao tác cùng chính sách rõ ràng vào transaction/script tương thích.

### Field mới cần đúng kiểu

Nếu `$.address` đang là String thay vì object, `$.address.postalCode` không còn là chỗ có thể gán field con. RedisJSON không thay mọi String thành object chỉ vì một lệnh muốn truy cập sâu hơn. Hãy định nghĩa schema và xử lý thay đổi phiên bản dữ liệu, không cố “tự sửa” mọi object sai kiểu bằng việc xóa cả key.

## 7. JSON.SET với NX và XX

Hai tùy chọn giúp diễn đạt **đặt giá trị có điều kiện**:

- `NX`: chỉ ghi nếu vị trí được chọn **chưa tồn tại** theo điều kiện của lệnh/path.
- `XX`: chỉ ghi nếu vị trí được chọn **đã tồn tại**.

Ví dụ rõ nhất ở root:

~~~redis
JSON.SET lab:json:nx-demo $ '{"state":"new"}' NX
# OK khi key chưa tồn tại

JSON.SET lab:json:nx-demo $ '{"state":"overwritten"}' NX
# (nil) khi root đã tồn tại nên NX không áp dụng

JSON.SET lab:json:nx-demo $ '{"state":"updated"}' XX
# OK khi root đã tồn tại
~~~

Với khóa chưa tồn tại:

~~~redis
JSON.SET lab:json:xx-missing $ '{"state":"new"}' XX
# (nil) - không có root để cập nhật
~~~

Đối với path con, `NX`/`XX` cũng cần được hiểu theo sự tồn tại của vị trí được chọn và ngữ nghĩa JSONPath hiện hành. Đừng giả định những path có thể khớp nhiều nút đều được kiểm tra như một boolean đơn giản. Khi nghiệp vụ phụ thuộc vào kết quả chi tiết của wildcard hoặc field mới, hãy thử trực tiếp trên phiên bản Redis mục tiêu.

### Phân biệt NX của JSON.SET và NX của SET

~~~redis
SET cache:item:42 "value" NX EX 60
~~~

Đây là lệnh Redis String, có tùy chọn đặt expiry cùng lúc. `JSON.SET key $ value NX` là thao tác trên **tài liệu JSON**; nó **không có cùng bộ tùy chọn EX/PX** của `SET`. Đừng thêm `EX 60` vào `JSON.SET` rồi kỳ vọng Redis hiểu TTL của String.

### NX/XX không thay thế điều kiện nghiệp vụ

Một khóa có thể tồn tại nhưng chứa version cũ:

~~~json
{"status":"pending","version":3}
~~~

`JSON.SET key $.status '"approved"' XX` chỉ biết path `status` tồn tại; nó **không** kiểm tra rằng `version=3` hoặc trạng thái hiện tại phải là `pending`. Với cập nhật có điều kiện trên giá trị, cần một thao tác nguyên tử kiểm tra và ghi theo version/trạng thái.

## 8. JSON.GET: đọc toàn bộ tài liệu

Cú pháp cơ bản:

~~~text
JSON.GET key [path ...]
~~~

Lệnh còn có các tùy chọn định dạng JSON như `INDENT`, `NEWLINE` và `SPACE` trong những phiên bản hỗ trợ; khi không cần xuất JSON cho người đọc, nên giữ response gọn.

Đọc tài liệu vừa tạo:

~~~redis
JSON.GET lab:json:profile:42
~~~

Kết quả là **một giá trị phản hồi chứa JSON đã được serialize**, ví dụ:

~~~json
{"id":42,"name":"Binh","visits":11,"active":false,"address":{"city":"Hue"},"skills":["java","redis"],"settings":{"theme":"light"}}
~~~

Định dạng, thứ tự các field và cách CLI hiển thị dấu nháy bên ngoài không nên được coi là hợp đồng nghiệp vụ. Java client cần **parse JSON** khi muốn truy cập thuộc tính, thay vì so sánh toàn bộ chuỗi kết quả.

### Khi khóa không tồn tại

~~~redis
JSON.GET lab:json:does-not-exist
# (nil)
~~~

Phản hồi nil khi **key thiếu** phải được phân biệt với một tài liệu JSON root có giá trị **null**:

~~~redis
JSON.SET lab:json:root-null $ null
JSON.GET lab:json:root-null
# "null" dưới dạng JSON được serialize, không phải key thiếu
~~~

Trong Java, “Redis không trả value” và “Redis trả JSON literal `null`” cần hai nhánh xử lý khác nhau.

## 9. JSON.GET theo path: kết quả của $ thường là một mảng

Đọc một field bằng JSONPath:

~~~redis
JSON.GET lab:json:profile:42 $.name
# ["Binh"]

JSON.GET lab:json:profile:42 $.skills
# [["java","redis"]]

JSON.GET lab:json:profile:42 $.skills[0]
# ["java"]
~~~

Các ví dụ mô tả **nội dung JSON đã serialize**. Dấu ngoặc ngoài thể hiện quy tắc quan trọng của JSONPath: **kết quả path bắt đầu `$` là một mảng các giá trị khớp**, ngay cả khi chỉ có một vị trí khớp.

Giả sử `skills` là mảng `["java","redis"]`:

| Lệnh | Ý nghĩa kết quả |
|---|---|
| `JSON.GET key` | Toàn bộ tài liệu dưới dạng JSON |
| `JSON.GET key $` | Mảng JSON chứa tài liệu gốc |
| `JSON.GET key $.skills` | Mảng có **một phần tử**, phần tử ấy là mảng skills |
| `JSON.GET key $.skills[0]` | Mảng có một phần tử là chuỗi `"java"` |
| `JSON.GET key $.skills[*]` | Mảng gồm các giá trị từng phần tử skills |

Đối với wildcard:

~~~redis
JSON.GET lab:json:profile:42 $.skills[*]
# ["java","redis"]
~~~

Không được tự động lấy `result[0]` cho mọi path: wildcard hoặc truy vấn đệ quy có thể trả **nhiều match**. Ứng dụng cần biết path đang dùng có hợp đồng trả một hay nhiều giá trị.

## 10. Đường dẫn legacy . và dạng kết quả khác JSONPath

Với các phiên bản RedisJSON hỗ trợ cú pháp legacy:

~~~redis
JSON.GET lab:json:profile:42 .name
# "Binh" (JSON scalar được serialize)

JSON.GET lab:json:profile:42 .skills
# ["java","redis"] (mảng skills thực tế)
~~~

So sánh:

~~~text
JSON.GET key .name    -> JSON scalar: "Binh"
JSON.GET key $.name   -> JSON array:  ["Binh"]
~~~

Đây là nguyên nhân phổ biến khiến Java code đang đọc theo `.name` chuyển sang `$.name` rồi bị lỗi deserialize: response không còn là một scalar mà là **một mảng chứa scalar**.

**Khuyến nghị triển khai:** chọn một họ path nhất quán trong codebase, lưu quy tắc dạng response trong lớp data access, có test cho root/field/mảng/missing path và không trộn hai cú pháp một cách vô tình.

### JSON.GET nhiều path trong cùng lệnh

~~~redis
JSON.GET lab:json:profile:42 $.name $.visits
~~~

Với nhiều path, response là một **object JSON ánh xạ mỗi biểu thức path tới kết quả của path đó** (thông thường là các mảng match khi dùng JSONPath), ví dụ về mặt cấu trúc:

~~~json
{
  "$.name": ["Binh"],
  "$.visits": [11]
}
~~~

Đừng hiểu kết quả là hai phản hồi Redis độc lập; đây là một giá trị JSON được trả về cho toàn bộ lệnh. Nên giới hạn số path được yêu cầu để giảm payload và độ phức tạp của việc parse.

## 11. Phân biệt JSON.GET khi thiếu key và thiếu path

Hai trường hợp:

~~~redis
JSON.GET lab:json:missing $.name
# (nil) nếu key không tồn tại

JSON.GET lab:json:profile:42 $.notAField
# [] nếu key tồn tại nhưng JSONPath không khớp giá trị nào
~~~

Với **JSONPath `$...`**, không có match thường biểu diễn bằng **mảng JSON rỗng**. Với **legacy path**, cách báo không khớp có thể khác; ứng dụng không nên coi các kết quả này là tương đương chỉ bằng phép kiểm tra String rỗng.

Khi xây dựng API:

- Key thiếu có thể tương ứng với **cache miss** hoặc tài nguyên không có trong Redis.
- Field thiếu có thể là **giá trị tùy chọn**, **lỗi schema** hoặc dấu hiệu dữ liệu cũ chưa migrate.
- Field có JSON literal `null` có thể là giá trị hợp lệ khác với **field không tồn tại**.
- Response `[]` từ JSONPath wildcard có thể có nghĩa không tìm thấy member, chứ không phải mảng gốc nhất định rỗng.

Không suy luận quá mức từ một response mà không biết path và schema được chọn.

## 12. JSON.DEL: xóa field, phần tử mảng hoặc root

Cú pháp:

~~~text
JSON.DEL key [path]
~~~

`path` là tùy chọn; nếu bỏ qua, lệnh nhắm tới **root** của tài liệu. Khi có path con, Redis xóa các vị trí phù hợp với biểu thức được chỉ định.

Ví dụ xóa thuộc tính nhỏ:

~~~redis
JSON.SET lab:json:delete-demo $ '{"id":42,"profile":{"name":"An","nickname":"anna"},"skills":["java","redis","sql"]}'

JSON.DEL lab:json:delete-demo $.profile.nickname
# (integer) 1

JSON.GET lab:json:delete-demo $.profile
# [{"name":"An"}]
~~~

Tài liệu còn tồn tại; chỉ field `nickname` bị xóa.

### Giá trị trả về

`JSON.DEL` trả **số vị trí được xóa**, thường là `1` cho một field cụ thể có tồn tại, `0` khi key/path không khớp, hoặc lớn hơn một nếu một biểu thức JSONPath khớp nhiều vị trí và các vị trí đó được xóa.

Ví dụ:

~~~redis
JSON.DEL lab:json:delete-demo $.profile.nickname
# (integer) 0 - field đã bị xóa ở lần trước

JSON.DEL lab:json:missing $.field
# (integer) 0 - key thiếu
~~~

**Kết quả `0` không đủ để kết luận nguyên nhân.** Key có thể không tồn tại hoặc path không khớp. Nếu cần biết chính xác, quan sát `JSON.GET`/`JSON.TYPE` trước hoặc sau, nhưng nhớ rằng nhiều lệnh độc lập không tạo snapshot nguyên tử.

## 13. JSON.DEL trên mảng: phần tử bị xóa làm thay đổi chỉ số

Giả sử:

~~~redis
JSON.GET lab:json:delete-demo $.skills
# [["java","redis","sql"]]
~~~

Xóa phần tử thứ hai (index bắt đầu từ 0):

~~~redis
JSON.DEL lab:json:delete-demo $.skills[1]
# (integer) 1

JSON.GET lab:json:delete-demo $.skills
# [["java","sql"]]
~~~

Việc xóa phần tử khỏi mảng sẽ làm các phần tử phía sau **dịch chỉ số**. Sau khi xóa index 1, `"sql"` trở thành phần tử ở index 1.

### Rủi ro khi hai client cùng sửa mảng

~~~text
Client A đọc: items = [A, B, C]
Client B thêm X vào đầu: items = [X, A, B, C]
Client A xóa $.items[1] vì tưởng đó là B
Kết quả: A bị xóa thay vì B
~~~

JSON.DEL tự nó nguyên tử đối với **path mà nó nhận lúc thực thi**, nhưng nó không biết rằng client A muốn xóa phần tử có **ID nghiệp vụ bằng B**. Khi ứng dụng cần cập nhật một phần tử theo định danh ổn định, hãy cân nhắc:

- Object được key bằng ID thay cho mảng phụ thuộc index.
- Một Hash/Set/Sorted Set riêng để biểu diễn tập ID.
- Logic kiểm tra phiên bản và cập nhật nguyên tử khi có nhiều client.
- Lưu mảng trong JSON chỉ khi thứ tự và index thực sự phù hợp mô hình.

Xóa nhiều vị trí bằng wildcard còn đòi hỏi hiểu rõ số match và cách Redis áp dụng thay đổi; không dùng wildcard từ input chưa kiểm soát vào một tài liệu quan trọng.

## 14. JSON.DEL root có thể xóa cả khóa Redis

Xóa root:

~~~redis
JSON.DEL lab:json:delete-demo $
# (integer) 1 nếu key còn tồn tại

EXISTS lab:json:delete-demo
# (integer) 0
~~~

Điểm nguy hiểm: **bỏ path cũng có thể xóa cả tài liệu**:

~~~redis
JSON.DEL lab:json:some-document
~~~

Trong code, một biến `path` null/empty không được âm thầm làm ứng dụng chọn lệnh không có path khi nghiệp vụ chỉ cho xóa một field. Hãy yêu cầu explicit path khi thực thi API xóa field và từ chối những giá trị như `$` nếu người dùng không có quyền xóa cả tài liệu.

### So sánh JSON.DEL và DEL

| Lệnh | Tác động |
|---|---|
| `JSON.DEL key $.profile.nickname` | Xóa một trường JSON cụ thể nếu có |
| `JSON.DEL key $.skills[0]` | Xóa phần tử mảng theo vị trí hiện tại |
| `JSON.DEL key $` | Xóa tài liệu JSON root, dẫn tới khóa không tồn tại |
| `JSON.DEL key` | Mặc định xóa root tài liệu JSON |
| `DEL key` | Xóa toàn bộ khóa Redis, bất kể kiểu dữ liệu |
| `UNLINK key` | Xóa tên khóa khỏi keyspace và có thể giải phóng nội dung bất đồng bộ |

`DEL` và `UNLINK` không cho phép chọn đường dẫn bên trong JSON. Chúng cũng phù hợp với kiểu dữ liệu Redis khác, nên **không dùng thay JSON.DEL path-con** nếu mục tiêu chỉ xóa một thuộc tính.

## 15. JSON.SET, JSON.GET và JSON.DEL qua một quy trình đầy đủ

Sơ đồ trạng thái khái niệm:

~~~mermaid
flowchart LR
    A["Key chưa tồn tại"] -->|"JSON.SET key $ object"| B["Có tài liệu JSON"]
    B -->|"JSON.SET key $.field value"| C["Đã cập nhật field"]
    C -->|"JSON.GET key $.field"| C
    C -->|"JSON.DEL key $.field"| D["Document còn, field đã mất"]
    D -->|"JSON.DEL key $"| E["Key không tồn tại"]
    B -->|"JSON.DEL key $"| E
~~~

Thực hành có thể lặp lại trên key lab:

~~~redis
JSON.SET lab:json:lifecycle $ '{"id":101,"status":"draft","meta":{"source":"web"}}'
# OK

JSON.GET lab:json:lifecycle $.status
# ["draft"]

JSON.SET lab:json:lifecycle $.status '"published"'
# OK

JSON.GET lab:json:lifecycle $.status
# ["published"]

JSON.DEL lab:json:lifecycle $.meta.source
# (integer) 1

JSON.GET lab:json:lifecycle $.meta
# [{}]

JSON.DEL lab:json:lifecycle $
# (integer) 1

JSON.GET lab:json:lifecycle
# (nil)
~~~

Các ví dụ về JSONPath trong bài biểu diễn nội dung JSON sau khi serialize; `redis-cli` có thể hiển thị thêm dấu nháy/escape ở lớp phản hồi Redis. Khi tự động hóa test, nên parse JSON thay vì so sánh hình thức trang trí của CLI.

## 16. Bảng kết quả và các lỗi cần phân biệt

| Thao tác | Trường hợp bình thường | Trường hợp cần xử lý |
|---|---|---|
| `JSON.SET key $ value` | `OK` khi ghi root thành công | JSON không hợp lệ, sai kiểu key, sai path hoặc thiếu quyền |
| `JSON.SET ... NX` | `OK` khi điều kiện thỏa | Nil khi điều kiện không thỏa |
| `JSON.SET ... XX` | `OK` khi điều kiện thỏa | Nil khi điều kiện không thỏa |
| `JSON.GET key` | Chuỗi phản hồi chứa JSON | Nil nếu key không tồn tại |
| `JSON.GET key $.field` | Mảng các giá trị khớp | Thường là `[]` nếu JSONPath không khớp |
| `JSON.DEL key $.field` | Số vị trí xóa, thường `1` | `0` nếu không có match |
| `JSON.DEL key $` | `1` khi xóa root có tồn tại | `0` nếu không có root để xóa |

Cần phân biệt **phản hồi hợp lệ nhưng không thỏa điều kiện** với **lỗi Redis**. Ví dụ `JSON.SET ... NX` trả nil không giống lỗi `NOPERM`. Một JSON path không khớp cũng khác với giá trị JSON literal `null`.

## 17. TTL của cả tài liệu JSON

Redis quản lý expiry ở cấp **key**. Khi dùng RedisJSON:

~~~redis
JSON.SET lab:json:session:42 $ '{"userId":42,"state":"active"}'
EXPIRE lab:json:session:42 900
TTL lab:json:session:42
# Gần 900 giây
~~~

TTL áp dụng cho **toàn bộ khóa JSON**, không phải từng field `userId` hay `state`. Khi key hết hạn, không còn đọc được tài liệu JSON bằng `JSON.GET`.

### JSON.SET không có EX như SET

Với String:

~~~redis
SET cache:user:42 '{"id":42}' EX 300
~~~

lệnh `SET` có thể tạo String và TTL cùng một lần. Nhưng với JSON, không viết:

~~~text
JSON.SET cache:user:42 $ '{"id":42}' EX 300   <-- không phải cú pháp JSON.SET
~~~

Hãy dùng `JSON.SET` rồi `EXPIRE`, hoặc thiết kế transaction/script khi yêu cầu cả hai cùng được thực thi như một đơn vị.

~~~redis
MULTI
JSON.SET lab:json:cache:42 $ '{"id":42,"state":"cached"}'
EXPIRE lab:json:cache:42 300
EXEC
~~~

Lưu ý: Redis transaction đảm bảo các lệnh trong `EXEC` chạy liền nhau, nhưng **không tự rollback** thay đổi nếu một lệnh trong quá trình thực thi bị lỗi. Cần kiểm tra kết quả từng lệnh trong phản hồi `EXEC`. Trong ứng dụng quan trọng, nên xác thực payload, kiểu dữ liệu và tham số trước khi cập nhật.

### Thay đổi JSON con có làm mất TTL không?

Thao tác cập nhật một vị trí trong cùng tài liệu JSON thường **không tự làm mới hoặc xóa expiry** của khóa đang tồn tại. Vì thế:

~~~redis
JSON.SET lab:json:session:42 $.state '"idle"'
TTL lab:json:session:42
# Vẫn là TTL còn lại, nếu key chưa hết hạn
~~~

Nếu nghiệp vụ cần **sliding session**, thao tác cập nhật field và gia hạn TTL phải được thiết kế rõ ràng. Nếu key bị xóa rồi tái tạo bằng JSON.SET root, key mới không tự kế thừa TTL cũ; cần gán lại chính sách hết hạn.

Không suy rằng “chỉ sửa JSON field” nghĩa là TTL sẽ tự gia hạn mỗi lần người dùng hoạt động.

## 18. Tính nguyên tử và nguy cơ mất cập nhật

Một lệnh `JSON.SET` đơn lẻ được Redis xử lý nguyên tử trên server. Tuy nhiên, chuỗi **JSON.GET → sửa ở Java → JSON.SET** gồm nhiều lệnh vẫn có race condition:

~~~text
Ban đầu: {"visits":10,"name":"An"}

Client A: JSON.GET key -> visits 10, name An
Client B: JSON.SET key $.name '"Binh"'
Client A: JSON.SET key $ '{"visits":11,"name":"An"}'

Kết quả: thay đổi name của B bị mất
~~~

Nếu chỉ muốn cập nhật `visits`, đừng ghi đè root bằng snapshot cũ. Có thể dùng lệnh thao tác số JSON:

~~~redis
JSON.NUMINCRBY lab:json:profile:42 $.visits 1
~~~

Lệnh này thực hiện phép tăng theo path phía Redis thay vì tải và ghi lại toàn bộ object. Tuy nhiên, nó vẫn không tự kiểm tra mọi giới hạn nghiệp vụ (ví dụ visits không vượt quota) hoặc tự cập nhật các hệ thống ngoài Redis.

### Check rồi set vẫn có race

~~~text
Client A: JSON.GET key $.status -> ["pending"]
Client B: JSON.SET key $.status '"cancelled"'
Client A: JSON.SET key $.status '"approved"'
~~~

Client A có thể ghi `approved` sau khi B đã hủy, dù A trước đó chỉ muốn duyệt nếu trạng thái còn pending. Cần sử dụng một **thao tác điều kiện nguyên tử**: chẳng hạn `WATCH` + `MULTI/EXEC` với retry, hoặc Lua/Redis Function kiểm tra trường và ghi trong một lần chạy, tùy phiên bản và ràng buộc server.

`JSON.SET ... XX` không giải quyết trường hợp này vì field `status` có thể tồn tại ở cả hai trạng thái `pending` và `cancelled`.

## 19. Khi nào dùng JSON.SET, khi nào dùng lệnh JSON chuyên biệt?

| Nhu cầu | Lệnh phù hợp | Tại sao |
|---|---|---|
| Tạo cả tài liệu | `JSON.SET key $ value` | Gán root |
| Thay một scalar đã xác định | `JSON.SET key $.field value` | Không ghi lại các field khác |
| Thay một object con hoàn chỉnh | `JSON.SET key $.address object` | Thay **cả object con** |
| Đọc một field | `JSON.GET key $.field` | Phản hồi nhỏ hơn toàn tài liệu |
| Xóa field | `JSON.DEL key $.field` | Không xóa cả document |
| Xóa toàn tài liệu | `JSON.DEL key $` hoặc `DEL key` | Xóa khóa |
| Tăng số JSON | `JSON.NUMINCRBY` | Tránh read–modify–write bằng client |
| Thêm phần tử vào mảng | `JSON.ARRAPPEND` | Không phải tự `JSON.GET` + thay root |
| Hợp nhất object theo quy tắc merge | `JSON.MERGE` nếu hỗ trợ | Khác với thay toàn object bằng JSON.SET |
| Truy vấn JSON theo chỉ mục trên nhiều key | Tính năng tìm kiếm/index của hệ thống phù hợp | JSON.GET chỉ đọc key xác định |

Ví dụ thêm skill:

~~~redis
JSON.ARRAPPEND lab:json:profile:42 $.skills '"docker"'
~~~

Lệnh này thao tác mảng trực tiếp. Nếu không có JSON array ở path hoặc schema sai, phải xử lý lỗi/không khớp theo ngữ nghĩa lệnh; không được tự biến kiểu khác thành mảng tùy tiện.

**Không phải lệnh JSON nào cũng xuất hiện trong mọi bản Redis có JSON.** Hãy xác nhận version/client khi dùng các lệnh nâng cao. Bài học tập trung vào ba lệnh nền tảng được giao; các lệnh bổ sung chỉ giúp chọn đúng thao tác.

## 20. JSON không thay thế kiểm tra schema ứng dụng

RedisJSON hỗ trợ cú pháp JSON chuẩn, nhưng việc một payload là JSON hợp lệ **không đồng nghĩa** nó tuân theo schema nghiệp vụ.

Ví dụ:

~~~json
{"id": "42", "visits": -99, "active": "yes"}
~~~

Đây có thể là JSON hợp lệ, nhưng ứng dụng kỳ vọng:

~~~json
{"id": 42, "visits": 0, "active": true}
~~~

Những khác biệt:

- `id` dạng String thay vì number.
- `visits` âm dù nghiệp vụ không chấp nhận.
- `active` là String thay vì boolean.

Khi ghi tài liệu:

1. Xác định schema và phiên bản schema.
2. Kiểm tra field bắt buộc và kiểu JSON.
3. Kiểm tra giới hạn số, độ dài String/mảng, số field và kích thước tổng.
4. Không chấp nhận các field bất ngờ nếu chúng có thể gây rủi ro.
5. Tổ chức migration khi đổi tên field hoặc đổi cấu trúc lồng nhau.
6. Phân biệt JSON literal `null`, field thiếu và key thiếu.

Có thể bổ sung `schemaVersion` trong object để hỗ trợ nhiều phiên bản client cùng đọc dữ liệu:

~~~redis
JSON.SET lab:json:versioned $ '{"schemaVersion":1,"id":42,"state":"active"}'
~~~

Nhưng một field `schemaVersion` tự nó không chặn ứng dụng cũ ghi đè dữ liệu của phiên bản mới. Vẫn cần cách kiểm soát luồng ghi, điều kiện phiên bản hoặc migration có giám sát.

## 21. Hiệu năng: JSON.GET theo path không phải miễn phí

Một lý do dùng RedisJSON là có thể đọc/cập nhật **một phần tài liệu**. Tuy nhiên, chi phí thực tế phụ thuộc:

- Kích thước và độ sâu của object/mảng.
- Đường dẫn được chọn là path cụ thể hay wildcard/đệ quy.
- Số node khớp path và tổng byte kết quả.
- Độ phức tạp của serialization JSON trong phản hồi.
- CPU/memory của Redis, băng thông và client Java.
- Tần suất cập nhật và số kết nối cùng truy cập.

Ví dụ, nếu tài liệu đơn hàng dài 2 MiB:

~~~redis
JSON.GET orders:42 $
~~~

trả toàn bộ root dưới dạng mảng JSONPath, nên response vẫn lớn. Nếu ứng dụng chỉ cần trạng thái:

~~~redis
JSON.GET orders:42 $.status
~~~

phản hồi có thể nhỏ hơn nhiều. **Không nên dùng JSON.GET key $ trước mọi thao tác chỉ để xác nhận dữ liệu còn tồn tại**; khi biết schema và key, hãy gọi thao tác cần thiết, xử lý lỗi và cache miss.

### JSONPath đệ quy và wildcard

Một path như `$..price` có thể khớp giá của rất nhiều object lồng nhau. Redis phải tìm các vị trí phù hợp và trả danh sách kết quả. Với tài liệu lớn hoặc mảng dài, việc truy vấn này có thể tốn CPU và tạo response đáng kể.

Không cho client API tự ý gửi các biểu thức JSONPath phức tạp từ request không tin cậy nếu không có quota và kiểm soát chi phí.

### Bộ nhớ JSON khác String serialized

RedisJSON lưu cấu trúc tài liệu theo biểu diễn nội bộ của nó. Một document JSON trong RedisJSON có overhead khác so với String chứa cùng văn bản JSON; không thể suy rằng “JSON.GET trả 2 KiB” nghĩa là Redis chỉ dùng đúng 2 KiB RAM.

Quan sát:

~~~redis
MEMORY USAGE lab:json:profile:42
INFO memory
~~~

Ở những phiên bản hỗ trợ, `JSON.DEBUG MEMORY key` có thể cung cấp thông tin bộ nhớ liên quan tài liệu JSON; hãy kiểm tra khả năng hỗ trợ, cú pháp và ACL trên server thực tế.

## 22. Khi nào nên chọn RedisJSON, String JSON hoặc Hash?

| Đặc điểm | RedisJSON | String chứa JSON | Hash |
|---|---|---|---|
| Dữ liệu lồng nhau | Tự nhiên, path tới object/mảng | Tự nhiên khi serialize, nhưng khó sửa phần nhỏ | Cần flatten hoặc tách trường |
| Đọc một field | `JSON.GET ... $.field` | Thường phải GET rồi parse cả chuỗi | `HGET` |
| Sửa một field | `JSON.SET path` | Thường phải serialize lại toàn object | `HSET` |
| Thay toàn bộ object | `JSON.SET key $ value` | `SET key value` | Nhiều field/ghi lại |
| Counter | `JSON.NUMINCRBY` | `INCR` nếu String là số, không phải JSON object | `HINCRBY` |
| Truy cập mảng | JSONPath/JSON.ARR* | Deserialize cả mảng | Không phải cấu trúc mảng trực tiếp |
| TTL | Cấp key | Cấp key | Cấp key |
| Phụ thuộc tính năng bổ sung | **Có** | Không | Không |
| Memory overhead | Phụ thuộc biểu diễn JSON | Phụ thuộc byte chuỗi | Phụ thuộc field/encoding |

### Hướng quyết định thực tế

- Chọn **String JSON** nếu object nhỏ, ít thay đổi, thường đọc cả object và muốn tránh phụ thuộc tính năng JSON.
- Chọn **Hash** nếu dữ liệu gần như phẳng, gồm nhiều field độc lập và có nhu cầu `HINCRBY`/`HGET`.
- Chọn **RedisJSON** nếu dữ liệu thật sự lồng nhau, đọc/cập nhật theo path có giá trị và môi trường hỗ trợ.
- Chọn **database hoặc object storage** làm nguồn chính nếu document rất lớn, cần transaction/phép truy vấn phức tạp hay có yêu cầu lưu bền khác Redis.

RedisJSON không tự giải quyết việc query theo mọi thuộc tính trên toàn bộ keyspace; nếu cần secondary index và tìm kiếm theo nội dung, phải thiết kế công cụ/index tương ứng và hiểu chi phí duy trì.

## 23. Redis Cluster và phạm vi tính nguyên tử

`JSON.SET`, `JSON.GET` và `JSON.DEL` trên **một key** có thể được định tuyến bởi Redis Cluster tới node sở hữu hash slot của key đó. Một lệnh cập nhật một key là nguyên tử trên node xử lý lệnh.

Nếu nghiệp vụ cần cập nhật **hai tài liệu** cùng lúc:

~~~text
JSON.SET order:42 $.status '"paid"'
JSON.SET inventory:sku-1 $.stock 9
~~~

hai lệnh độc lập không phải giao dịch. Trong Redis Cluster, transaction/script nhiều khóa còn có ràng buộc **cùng hash slot**.

Ví dụ hash tag:

~~~text
order:{checkout-42}:detail
order:{checkout-42}:payment
~~~

Hai khóa có cùng tag `{checkout-42}` thuộc cùng slot, hỗ trợ một số thao tác đa khóa theo giới hạn Redis Cluster. Nhưng đưa quá nhiều key nóng vào cùng tag có thể tạo **hot shard**. Và ngay cả transaction Redis cũng không commit nguyên tử cùng một database SQL hay dịch vụ thanh toán bên ngoài.

### Replication và persistence

Redis primary có thể xác nhận một lệnh JSON đã xử lý trước khi các replica nhìn thấy thay đổi. Persistence RDB/AOF và failover có các chính sách riêng; **`OK` từ JSON.SET không chứng minh ghi đã được fsync trên mọi node**.

Nếu Redis chỉ làm cache, cần xử lý cache miss và tái tạo dữ liệu. Nếu RedisJSON là nguồn dữ liệu chính, cần chính sách backup/restore, replication, persistence và độ mất dữ liệu chấp nhận được.

## 24. ACL, xác thực và bảo vệ dữ liệu JSON

Một tài liệu JSON có thể chứa email, số điện thoại hoặc metadata nhạy cảm. Nếu API chỉ cần field `status`, đừng luôn trả toàn bộ root JSON về ứng dụng hoặc ghi vào log.

Các biện pháp cần xem xét:

- Dùng **ACL** và key patterns để giới hạn dịch vụ nào được thao tác khóa JSON.
- Hạn chế quyền gọi các lệnh ghi/xóa; một tài khoản chỉ đọc không cần `JSON.SET` hoặc `JSON.DEL`.
- Kiểm soát path ở tầng ứng dụng; Redis ACL key pattern không tự tạo phân quyền cho từng **JSON field**.
- Sử dụng TLS, cấu hình mạng, secret manager và nguyên tắc quyền tối thiểu.
- Không ghi JSON payload nhạy cảm vào log HTTP hoặc thông báo lỗi.
- Kiểm tra giới hạn kích thước, chiều sâu, số lượng field, độ dài mảng và tần suất truy vấn.
- Xác thực ownership/tenant trước khi xây key và thực hiện JSON.DEL.

### Một số lỗi thường gặp

| Dấu hiệu | Nguyên nhân khả dĩ | Bước kiểm tra |
|---|---|---|
| `unknown command 'JSON.SET'` | Redis không hỗ trợ JSON hoặc chức năng chưa khả dụng | Kiểm tra server/phiên bản, `COMMAND INFO JSON.SET` |
| `NOAUTH` | Kết nối chưa xác thực | Cấu hình AUTH/HELLO và secret |
| `NOPERM` | ACL thiếu quyền lệnh hoặc key | User ACL, key pattern, quyền tối thiểu |
| `WRONGTYPE` | Cùng key đang lưu String/Hash thay vì JSON | `TYPE key`, migration, namespace |
| JSON parse error | `value` không phải JSON hợp lệ | Serialize JSON đúng chuẩn; kiểm tra escape |
| `JSON.SET ... NX` trả nil | Vị trí được chọn đã tồn tại | Đọc trạng thái/path hoặc xử lý idempotency |
| `JSON.GET ... $.field` trả `[]` | Path không có match | Kiểm tra schema, path, phiên bản dữ liệu |
| `JSON.DEL` trả `0` | Không có vị trí phù hợp để xóa | Phân biệt key thiếu với path thiếu |
| JSON.DEL xóa cả key | Truyền `$` hoặc bỏ path | Kiểm soát API delete và path allowlist |
| JSON field sai sau cập nhật | Ghi đè object cha hoặc race giữa client | Truy cập đúng path; kiểm soát concurrency |

Không dùng `FLUSHDB` hoặc xóa key tùy tiện để sửa lỗi `WRONGTYPE`. Nếu key chứa dữ liệu có thẩm quyền, cần kế hoạch migrate hoặc khôi phục rõ ràng.

## 25. Java Lettuce: gửi lệnh RedisJSON bằng giao thức Redis

Trong ứng dụng Java, cần thư viện client hỗ trợ JSON hoặc cho phép gửi **module/custom commands**. Lettuce cung cấp cơ chế gửi lệnh tùy biến qua `ProtocolKeyword` và `dispatch`. Ví dụ sau minh họa ba lệnh trên một Redis standalone thử nghiệm, dùng tên key trong namespace `lab:json:`.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import io.lettuce.core.codec.StringCodec;
import io.lettuce.core.output.IntegerOutput;
import io.lettuce.core.output.StatusOutput;
import io.lettuce.core.output.ValueOutput;
import io.lettuce.core.protocol.CommandArgs;
import io.lettuce.core.protocol.ProtocolKeyword;
import java.nio.charset.StandardCharsets;

public class RedisJsonCommandsDemo {

    enum JsonCommand implements ProtocolKeyword {
        SET("JSON.SET"), GET("JSON.GET"), DEL("JSON.DEL");

        private final byte[] keyword;
        JsonCommand(String name) {
            this.keyword = name.getBytes(StandardCharsets.US_ASCII);
        }
        @Override
        public byte[] getBytes() {
            return keyword;
        }
    }

    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();
            StringCodec codec = StringCodec.UTF8;
            String key = "lab:json:java:profile:42";

            // JSON.SET key $ {"id":42,"name":"An","city":"Hue"}
            String created = redis.dispatch(
                JsonCommand.SET,
                new StatusOutput<>(codec),
                new CommandArgs<>(codec)
                    .addKey(key)
                    .add("$")
                    .add("{\"id\":42,\"name\":\"An\",\"city\":\"Hue\"}")
            );
            System.out.println("Created: " + created);

            // JSON.GET key $.name  -> ["An"] (JSON serialized)
            String nameJson = redis.dispatch(
                JsonCommand.GET,
                new ValueOutput<>(codec),
                new CommandArgs<>(codec).addKey(key).add("$.name")
            );
            System.out.println("Name JSON: " + nameJson);

            // JSON.DEL key $.city -> số vị trí đã xóa
            Long deleted = redis.dispatch(
                JsonCommand.DEL,
                new IntegerOutput<>(codec),
                new CommandArgs<>(codec).addKey(key).add("$.city")
            );
            System.out.println("Deleted fields: " + deleted);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ minh họa giao diện lệnh tùy biến thông dụng của Lettuce; **cần kiểm tra API chính xác với phiên bản Lettuce trong dự án** và server Redis đang chạy. Khi dùng RedisJSON thường xuyên, thư viện/extension có API JSON chuyên biệt hoặc một lớp repository với serializer/JSON mapper thống nhất có thể giúp giảm lỗi xử lý JSONPath.

### Những điểm cần bảo vệ trong Java

1. Không ghép JSON bằng String concatenation từ dữ liệu người dùng; dùng Jackson hoặc thư viện JSON thích hợp để serialize và validate.
2. Phải parse `JSON.GET key $.name` như **JSON array**, không coi kết quả là chuỗi `An` trực tiếp.
3. Phải xử lý phản hồi nil khi key thiếu, và `[]` khi path không khớp.
4. Không lấy path trực tiếp từ request chưa kiểm tra để gửi vào `JSON.DEL`.
5. Dùng ACL/TLS, timeout, retry có kiểm soát, và không hard-code password.
6. Với Redis Cluster, kết nối đến đúng topology; các transaction/script nhiều key phải tuân thủ ràng buộc slot.
7. Không retry mù quáng thao tác không idempotent hoặc thao tác có điều kiện phức tạp sau timeout; phải biết trạng thái cuối và quy tắc nghiệp vụ.

## 26. Case study: cấu hình giao diện của người dùng

Giả sử một dịch vụ Java quản lý giao diện:

~~~json
{
  "userId": 42,
  "preferences": {
    "theme": "dark",
    "language": "vi",
    "notifications": {
      "email": true,
      "push": false
    }
  },
  "lastUpdated": "2026-11-29T08:00:00Z"
}
~~~

### Thiết kế ban đầu bằng String

~~~text
GET ui:42:preferences
parse JSON thành object Java
preferences.theme = "light"
SET ui:42:preferences newJson
~~~

Hai request cùng thực hiện cách này có thể ghi đè lẫn nhau, kể cả khi chỉ sửa hai trường khác nhau. Ngoài ra, `SET` không kèm tùy chọn expiry có thể làm mất TTL cũ của cache.

### Thiết kế RedisJSON

~~~redis
JSON.SET lab:json:ui:42 $ '{"userId":42,"preferences":{"theme":"dark","language":"vi","notifications":{"email":true,"push":false}},"lastUpdated":"2026-11-29T08:00:00Z"}'

JSON.GET lab:json:ui:42 $.preferences.theme
# ["dark"]

JSON.SET lab:json:ui:42 $.preferences.theme '"light"'

JSON.GET lab:json:ui:42 $.preferences.notifications.email
# [true]

JSON.DEL lab:json:ui:42 $.preferences.notifications.push
# (integer) 1
~~~

Ưu điểm: thay đổi đúng một path, tránh việc phải ghi lại toàn bộ object khi cập nhật field nhỏ. Tuy nhiên:

- Nếu client cần “chỉ đổi theme nếu version không đổi”, `JSON.SET` thông thường chưa đủ; cần CAS/transaction/script.
- Nếu cấu hình là dữ liệu chính, phải chọn nguồn lưu trữ và độ bền phù hợp; RedisJSON có thể là cache hoặc nguồn chính tùy kiến trúc.
- Nếu `preferences.notifications` bị thay bằng scalar do bug, các path con sẽ không còn hoạt động.
- Khi xóa field, API cần biết rõ “đưa về mặc định” khác với “field không tồn tại”.
- Nếu UI cần toàn bộ preferences mỗi lần, `JSON.GET key $.preferences` có thể đơn giản và đủ hiệu quả, không cần chia thành hàng chục request.

## 27. Bài thực hành 1 — Tạo và đọc toàn bộ JSON

Trên Redis có JSON, chạy:

~~~redis
JSON.SET lab:json:exercise:1 $ '{"id":1,"name":"Mai","active":true,"points":15}'
JSON.GET lab:json:exercise:1
JSON.GET lab:json:exercise:1 $
~~~

**Câu hỏi:** vì sao hai lệnh GET không nhất thiết có cùng cấu trúc JSON ngoài cùng?

**Đáp án gợi ý:** khi không truyền path, Redis trả toàn bộ JSON document; khi truyền JSONPath `$`, Redis trả một **mảng kết quả path**, thường chứa một document root.

## 28. Bài thực hành 2 — Phân biệt scalar và JSONPath array

~~~redis
JSON.SET lab:json:exercise:2 $ '{"name":"Lan","colors":["red","blue"]}'

JSON.GET lab:json:exercise:2 .name
JSON.GET lab:json:exercise:2 $.name
JSON.GET lab:json:exercise:2 $.colors
JSON.GET lab:json:exercise:2 $.colors[*]
~~~

**Kỳ vọng:**

| Path | Nội dung JSON của response |
|---|---|
| `.name` | `"Lan"` |
| `$.name` | `["Lan"]` |
| `$.colors` | `[["red","blue"]]` |
| `$.colors[*]` | `["red","blue"]` |

**Câu hỏi mở:** nếu Java mapper đang parse response thành `String` khi dùng `.name`, cần đổi kiểu parse thế nào khi chuyển sang `$.name`?

## 29. Bài thực hành 3 — Cập nhật đúng một field

~~~redis
JSON.SET lab:json:exercise:3 $ '{"name":"An","profile":{"city":"Hue","country":"VN"}}'
JSON.SET lab:json:exercise:3 $.profile.city '"Ha Noi"'
JSON.GET lab:json:exercise:3 $.profile
~~~

**Kỳ vọng:** object profile có `city = "Ha Noi"` và vẫn giữ `country = "VN"`.

Thử thay cả object:

~~~redis
JSON.SET lab:json:exercise:3 $.profile '{"city":"Da Lat"}'
JSON.GET lab:json:exercise:3 $.profile
~~~

**Kỳ vọng:** `country` biến mất vì object profile bị thay, không phải được merge. Giải thích vì sao một thao tác sửa field nhỏ nên dùng đúng path thay vì ghi đè object cha.

## 30. Bài thực hành 4 — NX, XX và key thiếu

~~~redis
JSON.SET lab:json:exercise:4 $ '{"mode":"new"}' NX
JSON.SET lab:json:exercise:4 $ '{"mode":"other"}' NX
JSON.SET lab:json:exercise:4 $ '{"mode":"updated"}' XX
JSON.GET lab:json:exercise:4 $.mode
~~~

**Kỳ vọng khi khóa ban đầu chưa tồn tại:** lần đầu trả `OK`; lần NX thứ hai trả nil; lần XX trả `OK`; mode cuối là `updated`.

Trường hợp khóa thiếu:

~~~redis
JSON.SET lab:json:exercise:4:missing $ '{"mode":"x"}' XX
~~~

**Kỳ vọng:** trả nil. `XX` không tạo root mới khi khóa không tồn tại.

## 31. Bài thực hành 5 — Xóa field, xóa phần tử mảng, xóa root

~~~redis
JSON.SET lab:json:exercise:5 $ '{"name":"An","meta":{"source":"api"},"tags":["a","b","c"]}'
JSON.DEL lab:json:exercise:5 $.meta.source
JSON.GET lab:json:exercise:5 $.meta
JSON.DEL lab:json:exercise:5 $.tags[1]
JSON.GET lab:json:exercise:5 $.tags
JSON.DEL lab:json:exercise:5 $
EXISTS lab:json:exercise:5
~~~

**Kỳ vọng:** xóa `source` làm `meta` thành object rỗng; xóa index 1 làm tags thành `["a","c"]`; cuối cùng xóa root khiến key không tồn tại.

**Câu hỏi:** tại sao route HTTP `DELETE /profile/{id}/field` không được truyền path rỗng xuống `JSON.DEL key`? Vì có thể xóa **cả document** thay vì field dự kiến.

## 32. Bài thực hành 6 — Key thiếu, field thiếu và null

~~~redis
JSON.SET lab:json:exercise:6 $ '{"nickname":null,"active":false}'
JSON.GET lab:json:exercise:6 $.nickname
JSON.GET lab:json:exercise:6 $.missingField
JSON.GET lab:json:exercise:6:missing $.nickname
~~~

**Kỳ vọng:**

- Field nickname có giá trị JSON literal `null` nên JSONPath trả dạng `[null]`.
- Field `missingField` không có match nên trả mảng `[]`.
- Key `lab:json:exercise:6:missing` không tồn tại nên Redis trả nil.

Viết pseudocode Java phân biệt ba trường hợp để không âm thầm thay dữ liệu bằng giá trị mặc định sai.

## 33. Bài thực hành 7 — TTL và cập nhật field

~~~redis
JSON.SET lab:json:exercise:7 $ '{"value":1,"status":"active"}'
EXPIRE lab:json:exercise:7 120
TTL lab:json:exercise:7
JSON.SET lab:json:exercise:7 $.status '"idle"'
TTL lab:json:exercise:7
~~~

**Kỳ vọng:** TTL giảm theo thời gian; sửa một field không tự gia hạn về 120 giây. Hãy giải thích sự khác biệt giữa **cache có thời hạn cố định** và **session có thời hạn trượt**.

Thử tạo một key JSON mới và dùng:

~~~redis
MULTI
JSON.SET lab:json:exercise:7b $ '{"value":1}'
EXPIRE lab:json:exercise:7b 60
EXEC
~~~

**Câu hỏi:** vì sao transaction được dùng để gộp hai lệnh, nhưng vẫn cần kiểm tra lỗi của từng lệnh trong kết quả `EXEC`?

## 34. Bài thực hành 8 — Phát hiện race condition

Hai worker cùng cập nhật document:

~~~text
Ban đầu: {"stock":10,"status":"available"}

Worker A:
  JSON.GET key -> stock=10

Worker B:
  JSON.SET key $.status '"disabled"'

Worker A:
  JSON.SET key $ '{"stock":9,"status":"available"}'
~~~

**Câu hỏi:** dữ liệu nào bị mất và cách sửa?

**Đáp án gợi ý:** A vô tình làm mất thay đổi `status="disabled"` của B vì ghi lại root từ snapshot cũ. Có thể cập nhật đúng field `stock` bằng lệnh số phù hợp, và với quy tắc “chỉ giảm tồn kho khi còn hàng và status available”, dùng thao tác kiểm tra–cập nhật nguyên tử phù hợp hoặc nguồn database có transaction nghiệp vụ.

## 35. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “SET key bằng JSON string rồi JSON.GET được luôn.” | Redis String và tài liệu RedisJSON là các kiểu lưu trữ khác nhau. |
| “JSON.SET không cần server hỗ trợ JSON.” | Cần RedisJSON hoặc bản Redis có tính năng JSON tương thích. |
| “JSON.SET key $.address object sẽ merge mọi field.” | Nó **thay giá trị tại path**; field cũ trong object có thể mất. |
| “JSON.SET tự tạo mọi object cha bị thiếu.” | Phải có đường dẫn cha có thể gán; không tự động tạo cả cây tùy ý. |
| “NX/XX kiểm tra trạng thái nghiệp vụ.” | Chúng chỉ kiểm tra điều kiện tồn tại của vị trí được chọn, không kiểm tra version/giá trị tùy ý. |
| “JSON.GET key $.name trả một String đơn.” | JSONPath `$` thường trả **mảng match**, ví dụ `["An"]`. |
| “Path `.name` và `$.name` có response giống nhau.” | Legacy path và JSONPath có cách đóng gói kết quả khác nhau. |
| “JSON.GET path không có = key không tồn tại.” | Key thiếu thường nil, JSONPath không match thường `[]`. |
| “JSON null nghĩa là Redis nil.” | Literal JSON `null` khác với không có khóa. |
| “JSON.DEL key không có path thì không làm gì.” | Bỏ path có thể **xóa root và cả key**. |
| “JSON.DEL $.items[1] xóa item mang ID=1.” | Nó xóa phần tử tại **chỉ số mảng 1 hiện tại**. |
| “JSON.DEL luôn xóa đúng một vị trí.” | Path có thể khớp nhiều vị trí; kết quả là số vị trí được xóa. |
| “JSON.SET có thể nhận EX 60 như SET.” | JSON.SET không có bộ tùy chọn TTL như Redis SET; quản lý expiry riêng. |
| “Cập nhật một JSON field tự gia hạn TTL.” | TTL thuộc key, không tự trượt mỗi lần sửa path. |
| “JSON.GET rồi JSON.SET bảo đảm không có lost update.” | Hai lệnh riêng có race khi nhiều client. |
| “RedisJSON tự kiểm tra đầy đủ schema nghiệp vụ.” | JSON hợp lệ không đồng nghĩa tuân thủ schema/giá trị nghiệp vụ. |
| “JSON.GET path chắc chắn rẻ trong mọi tài liệu.” | Wildcard, object sâu và response lớn vẫn tốn CPU/băng thông. |
| “Đã có RedisJSON thì không cần Hash hay String.” | Chọn cấu trúc theo thao tác, overhead, schema và yêu cầu vận hành. |

## 36. Checklist triển khai JSON an toàn trong ứng dụng

- [ ] Server Redis đang dùng thực sự hỗ trợ `JSON.SET`/`JSON.GET`/`JSON.DEL`?
- [ ] Namespace phân biệt rõ tài liệu RedisJSON và String chứa JSON?
- [ ] Chọn nhất quán đường dẫn JSONPath `$` hay legacy `.`, có test hình dạng kết quả?
- [ ] Payload đưa vào JSON.SET được serialize đúng JSON, không ghép chuỗi tùy ý?
- [ ] Field/root có schema, version và giới hạn kích thước/độ sâu?
- [ ] Khi cập nhật object cha, đã hiểu thao tác là **replace** chứ không tự merge?
- [ ] Có xử lý key thiếu, field thiếu và JSON literal null thành ba trường hợp khác nhau?
- [ ] Có xử lý phản hồi `OK`/nil của NX/XX và số vị trí được xóa của JSON.DEL?
- [ ] API xóa field có chặn path rỗng/`$` hoặc wildcard không được phép?
- [ ] Khi xóa phần tử mảng, có tránh phụ thuộc index đã lỗi thời vì thao tác đồng thời?
- [ ] Nếu ứng dụng cần counter hoặc append mảng, đã cân nhắc lệnh JSON chuyên biệt?
- [ ] Nếu cần kiểm tra trạng thái/version trước khi ghi, đã gộp điều kiện và cập nhật vào cơ chế nguyên tử?
- [ ] TTL của toàn document có được đặt và duy trì theo chính sách cache/session không?
- [ ] Redis ACL/TLS và phân quyền ứng dụng có bảo vệ được key và path nhạy cảm?
- [ ] Redis Cluster có được định tuyến đúng, và thao tác đa khóa có cùng slot nếu cần?
- [ ] Có theo dõi RAM, response size, p95/p99 latency, error rate và các path truy vấn nặng?
- [ ] Nếu Redis là nguồn dữ liệu chính, đã thiết kế persistence, replication, backup và khôi phục?
- [ ] Nếu Redis là cache, có fallback và cách tái tạo khi key bị eviction hoặc hết hạn?

## 37. Tổng kết

`JSON.SET`, `JSON.GET` và `JSON.DEL` cho phép Redis thao tác **tài liệu JSON có cấu trúc**: tạo hoặc cập nhật giá trị theo path, đọc toàn bộ hoặc một phần, và xóa field/phần tử/root. Điểm kỹ thuật quan trọng nhất là phân biệt **RedisJSON với String JSON**, hiểu JSONPath `$` khác legacy `.`, và nhớ rằng một path có thể khớp **một hoặc nhiều giá trị**.

Trong hệ thống Java, JSONPath giúp giảm việc tải–sửa–ghi lại toàn bộ object khi chỉ thay đổi một trường, nhưng không tự loại bỏ race condition giữa nhiều lệnh, không tự xác thực schema nghiệp vụ và không tự gia hạn TTL. Để sử dụng an toàn cần kết hợp **đường dẫn được kiểm soát, serializer đúng chuẩn, điều kiện cập nhật nguyên tử, chính sách expiry, ACL/TLS, đo hiệu năng và chiến lược persistence/replication**. Chọn RedisJSON khi mô hình dữ liệu lồng nhau thực sự cần truy cập theo path; với dữ liệu phẳng, counter hoặc String nhỏ, các cấu trúc Redis truyền thống vẫn có thể là giải pháp phù hợp hơn.
