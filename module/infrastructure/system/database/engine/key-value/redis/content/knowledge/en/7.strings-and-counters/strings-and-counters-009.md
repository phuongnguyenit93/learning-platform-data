# Giới hạn kích thước, chi phí sao chép và lựa chọn cấu trúc

## 1. Vì sao một khóa Redis nhỏ về số lượng có thể lớn về chi phí?

Redis là cơ sở dữ liệu khóa–giá trị thường giữ tập dữ liệu làm việc trong RAM. Dù Redis có các cấu trúc String, Hash, List, Set, Sorted Set và Streams, nhiều ứng dụng bắt đầu bằng lựa chọn đơn giản nhất: serialize toàn bộ đối tượng thành JSON rồi lưu vào một **String**. Cách làm này thuận tiện khi dữ liệu nhỏ và thường được đọc nguyên khối; nhưng khi đối tượng lớn dần hoặc chỉ một phần nhỏ được cập nhật, chi phí có thể tăng nhanh.

Ví dụ, dịch vụ quản lý giỏ hàng ghi cả giỏ hàng thành một JSON String:

~~~redis
SET cart:user:42 "{\"items\":[{\"sku\":\"A\",\"quantity\":1},{\"sku\":\"B\",\"quantity\":2}]}" EX 1800
~~~

Nếu muốn tăng số lượng của sản phẩm A, ứng dụng phải đọc toàn bộ JSON, deserialize, sửa một trường, serialize lại và ghi toàn bộ chuỗi. Nếu có nhiều instance Java cùng làm việc, chuỗi `GET` rồi `SET` còn có thể gây **mất cập nhật (lost update)**. Khi giỏ hàng lớn, các byte không thay đổi vẫn phải được truyền qua mạng và xử lý lại.

Với cùng nghiệp vụ, có thể dùng Hash:

~~~redis
HSET cart:user:42:items A 1 B 2
HINCRBY cart:user:42:items A 1
HGET cart:user:42:items A
~~~

`HINCRBY` diễn đạt phép cập nhật một field ngay trên Redis. Ứng dụng không cần đọc và gửi lại toàn bộ giỏ hàng, đồng thời phép tăng của một lệnh là nguyên tử trên Redis server.

Đây là trọng tâm của bài trong chương **Chuỗi và bộ đếm**: hiểu **giới hạn kích thước**, **chi phí sao chép/truyền/ghi lại dữ liệu**, rồi **chọn cấu trúc lưu trữ theo thao tác nghiệp vụ**. Cùng một Redis có thể làm cache, database, bộ đếm hay nơi truyền sự kiện, nhưng cách thiết kế khóa quyết định hiệu năng và khả năng vận hành.

Sau bài học, người học cần có thể:

1. Phân biệt kích thước **một value String** với tổng RAM mà Redis dùng.
2. Nhận diện tác động của String lớn tới kết nối client, CPU, bộ nhớ, snapshot, AOF và replication.
3. Chọn giữa String, Hash, List, Set, Sorted Set và Streams dựa trên truy cập thực tế.
4. Sử dụng lệnh kiểm tra kích thước, kiểu và bộ nhớ để chẩn đoán big key.
5. Thiết kế bộ đếm và dữ liệu phân mảnh hợp lý, tránh đọc–sửa–ghi nguyên khối.

## 2. String của Redis là chuỗi byte, không chỉ là văn bản

Redis String là một dãy byte **binary-safe**. Nó có thể chứa:

- Văn bản UTF-8, mã định danh, token hoặc thông báo ngắn.
- Số nguyên hoặc biểu diễn số được các lệnh bộ đếm xử lý.
- JSON, CSV, Protobuf, MessagePack hoặc dữ liệu nhị phân.
- Nội dung nén, bitmap hay dữ liệu tuần tự hóa do ứng dụng định nghĩa.

Ví dụ:

~~~redis
SET lab:string:text "hello"
SET lab:string:number "120"
SET lab:string:json "{\"name\":\"An\",\"active\":true}"

TYPE lab:string:text
# string

TYPE lab:string:number
# string

TYPE lab:string:json
# string
~~~

Việc Redis thấy `string` không có nghĩa nó hiểu schema JSON hay luôn xem số là số thực. Nội dung do ứng dụng chịu trách nhiệm mã hóa và diễn giải.

### Giới hạn kích thước của một String

Theo giới hạn thông dụng của Redis, một giá trị String có kích thước tối đa khoảng **512 MiB (536.870.912 byte)**. Đây là giới hạn **cho một value String**, không phải giới hạn tổng kích thước dữ liệu của Redis instance. Khi dùng bản Redis hoặc dịch vụ được quản lý có thiết lập/giới hạn khác, cần kiểm tra tài liệu và cấu hình thực tế.

Không nên lấy giới hạn tối đa làm mục tiêu thiết kế. Một value chỉ vài MiB cũng có thể là **big key** nếu xuất hiện trong đường truy cập nóng, được truyền hàng nghìn lần mỗi giây hoặc phải serialize/deserialize liên tục. Ngược lại, nhiều khóa nhỏ cộng lại cũng có thể chiếm rất nhiều RAM do chi phí metadata, bộ cấp phát và số lượng đối tượng lớn.

| Phạm vi | Điều cần tính | Sai lầm thường gặp |
|---|---|---|
| Một value String | Số byte của value, chi phí đọc/ghi nguyên khối | Nghĩ rằng nhỏ hơn 512 MiB là luôn an toàn |
| Một khóa Redis | Tên khóa, kiểu, metadata, value và expiry nếu có | Chỉ nhìn dung lượng payload |
| Một collection lớn | Số field/member/entry, độ dài mỗi phần tử, cấu trúc nội bộ | Một Hash/Set có một triệu phần tử vẫn chỉ là “một khóa” |
| Toàn instance | Dữ liệu, overhead, client buffers, fragmentation, replication/persistence | Cộng `STRLEN` rồi coi đó là RAM thực |
| Hệ thống đa node | Mỗi shard, replica và tải phân phối theo khóa | Nhìn tổng RAM cluster mà bỏ qua shard nóng |

**String không tự động tốt hơn Hash chỉ vì tên “String” ngắn hơn**, cũng không phải mọi đối tượng có nhiều thuộc tính đều nên chuyển sang Hash. Phải xét loại thao tác và cách dữ liệu thay đổi.

## 3. STRLEN đo byte, MEMORY USAGE ước tính RAM

Redis cung cấp các góc nhìn khác nhau về kích thước:

~~~redis
STRLEN lab:string:text
MEMORY USAGE lab:string:text
TYPE lab:string:text
OBJECT ENCODING lab:string:text
~~~

- `STRLEN` trả **độ dài giá trị String tính theo byte**, thường có độ phức tạp O(1). Nó không bao gồm byte của tên khóa, metadata Redis hay chi phí allocator.
- `MEMORY USAGE` cho biết lượng bộ nhớ Redis ước tính dùng để lưu khóa và giá trị đó, gồm overhead liên quan; con số phụ thuộc encoding, phiên bản, allocator và cách lấy mẫu của một số kiểu tập hợp.
- `TYPE` cho biết kiểu dữ liệu logic của khóa.
- `OBJECT ENCODING` giúp quan sát biểu diễn nội bộ, nhưng không phải API schema hay hợp đồng ứng dụng nên phụ thuộc vào encoding cụ thể.

Ví dụ với ký tự Unicode:

~~~redis
SET lab:string:unicode "Việt"
STRLEN lab:string:unicode
# (integer) 6 trong UTF-8: V(1) + i(1) + ệ(3) + t(1) = 6 byte
~~~

**Chú ý:** chuỗi `Việt` gồm bốn ký tự hiển thị nhưng sử dụng **6 byte** trong UTF-8. Khi thực hành, terminal hoặc client phải gửi đúng UTF-8 mới cho kết quả dự kiến.

`STRLEN` áp dụng cho String. Muốn biết Hash có bao nhiêu field dùng `HLEN`; List có bao nhiêu phần tử dùng `LLEN`; Set dùng `SCARD`; Sorted Set dùng `ZCARD`; Stream có số entry qua `XLEN`. Các lệnh đếm phần tử không trực tiếp cho biết số **byte trong RAM**.

### Vì sao MEMORY USAGE không trùng STRLEN?

Một khóa có tên dài, expiry, con trỏ, metadata cấu trúc và overhead allocator. Với nhiều khóa rất nhỏ, chi phí này có thể đáng kể so với payload. Với Hash/Set/Sorted Set, Redis còn có thể dùng các biểu diễn tối ưu theo kích thước phần tử và số lượng member; giới hạn chuyển encoding phụ thuộc phiên bản/cấu hình. `OBJECT ENCODING` có ích khi điều tra, nhưng **không nên viết logic Java dựa vào nó**.

Ví dụ:

~~~redis
MEMORY USAGE lab:string:json
MEMORY USAGE lab:string:missing
# nil nếu khóa không tồn tại
~~~

Khi khảo sát collection lớn, đọc hướng dẫn của `MEMORY USAGE ... SAMPLES` theo phiên bản server để hiểu độ chính xác và chi phí của phép đo. Không chạy liên tục các phép đo quét toàn bộ collection đang rất lớn chỉ để tạo dashboard.

## 4. Một GET lớn tốn gì?

Giả sử ứng dụng lưu bản JSON 4 MiB ở khóa `cache:report:daily` và một request chỉ cần một trường nhỏ `totalOrders`. Với Redis String thông thường:

~~~text
Java client              Redis server
     |                        |
     |-- GET report --------->|
     |                        | Chuẩn bị phản hồi
     |<-- 4 MiB dữ liệu ------|
     | Giải mã JSON            |
     | Lấy totalOrders         |
~~~

Thao tác này có nhiều loại chi phí:

| Nơi phát sinh | Chi phí |
|---|---|
| Redis | Xử lý lệnh và chuẩn bị dữ liệu phản hồi; phục vụ một payload lớn |
| Mạng | Truyền toàn bộ value dù ứng dụng chỉ dùng một phần |
| Java client | Nhận byte, giải mã UTF-8, phân tích JSON, tạo đối tượng trong heap |
| JVM | Cấp phát bộ nhớ, tạo áp lực garbage collection nếu thường xuyên tải payload lớn |
| Độ trễ | Chờ truyền dữ liệu và giải mã; có thể ảnh hưởng các request khác cùng connection |

Nếu một response có kích thước `B` byte và được phục vụ `R` lần trong khoảng thời gian đo, riêng lượng dữ liệu phản hồi đã xấp xỉ `B × R`, chưa kể header, request, TLS và replication. Giảm số lần đi mạng bằng pipeline **không làm biến mất** số byte phải chuyển.

Redis xử lý lệnh rất nhanh trên dữ liệu nhỏ, nhưng thông lượng của một đường truy cập vẫn chịu giới hạn băng thông, CPU, kết nối, serialization và bộ nhớ. Đừng dùng một con số benchmark tổng quát để suy rằng một `GET` nhiều MiB luôn có độ trễ thấp.

### GETRANGE chỉ hữu ích khi dữ liệu thực sự là chuỗi byte có thể chia phạm vi

Redis hỗ trợ đọc một đoạn String:

~~~redis
SET lab:range "abcdefghij"
GETRANGE lab:range 0 3
# "abcd"

GETRANGE lab:range 4 7
# "efgh"
~~~

Chỉ số đầu/cuối là **offset byte tính từ 0**, và **vị trí cuối được lấy cùng**. Với dữ liệu văn bản UTF-8, cắt byte có thể rơi giữa một ký tự nhiều byte; client sẽ không giải mã thành văn bản hợp lệ. Với JSON, chỉ cắt một đoạn byte thường không tạo JSON độc lập hợp lệ.

`GETRANGE` có ích cho định dạng nhị phân hoặc payload đã thiết kế sẵn cho truy cập theo offset, không thay thế lựa chọn Hash/field access khi ứng dụng cần lấy các trường nghiệp vụ.

## 5. Ghi đè String lớn: phần chưa đổi vẫn bị xử lý lại

Khi một String chứa cả đối tượng, cập nhật trường nhỏ theo lối thông thường:

~~~text
GET key
deserialize toàn bộ JSON
đổi field nhỏ
serialize toàn bộ JSON
SET key newJson
~~~

Tác động:

1. Ứng dụng nhận lại **toàn bộ String** rồi gửi lại **toàn bộ String**.
2. Java có thể cần đồng thời giữ bản cũ, cấu trúc đối tượng trung gian và bản mới.
3. Redis phải xử lý giá trị mới; trong quá trình thay thế có thể có thời điểm cần thêm bộ nhớ tạm.
4. Thao tác `GET` và `SET` tách biệt; client khác có thể ghi đè giá trị ở giữa, dẫn đến lost update.
5. `SET` mặc định **xóa TTL cũ** của khóa nếu không dùng tùy chọn expiry/`KEEPTTL` phù hợp.

Đối với counter, cách sau dễ sai:

~~~text
value = GET counter:orders
SET counter:orders (value + 1)
~~~

Nên dùng:

~~~redis
SET counter:orders 0
INCR counter:orders
INCRBY counter:orders 10
GET counter:orders
# "11"
~~~

`INCR`/`INCRBY` vừa đọc vừa thay đổi giá trị trong cùng **một lệnh nguyên tử trên Redis server**, tránh mất cập nhật do các instance ứng dụng cùng tăng counter. Kiểu của khóa vẫn là `string`.

### SETRANGE có phải giải pháp cho mọi String lớn?

`SETRANGE` ghi dữ liệu ở offset byte trong String:

~~~redis
SET lab:range:write "abcdefgh"
SETRANGE lab:range:write 2 "XY"
GET lab:range:write
# "abXYefgh"
~~~

Nó hữu ích khi định dạng dữ liệu là một mảng byte với offset ổn định. Nhưng nếu ghi vượt độ dài hiện tại, Redis có thể phải mở rộng value và điền byte `0` vào phần trống; một offset rất xa tạo ra String lớn ngoài dự kiến. Cũng không nên dùng `SETRANGE` để cập nhật “ký tự thứ N” trong UTF-8 hoặc một field JSON: vị trí byte có thể thay đổi khi nội dung được serialize lại.

## 6. APPEND và tăng trưởng không giới hạn

Redis cho phép nối byte vào cuối String:

~~~redis
SET lab:append:log "event-1\n"
APPEND lab:append:log "event-2\n"
STRLEN lab:append:log
~~~

`APPEND` thuận tiện với String ngắn, nhưng nếu mỗi event được ghép vào cùng một value, khóa có thể tăng không giới hạn:

~~~text
event-1
event-2
event-3
...
event-1000000
~~~

Vấn đề của cách lưu log dưới một String:

- Chỉ cần đọc `GET` là tải toàn bộ lịch sử.
- Xóa event cũ ở đầu chuỗi không phải thao tác queue thuận tiện.
- Không có ID sự kiện và ack/retry tích hợp.
- Value ngày càng lớn, tạo big key và nhiều chi phí bộ nhớ/sao chép.

Nếu bài toán là **hàng đợi**, cân nhắc List với `RPUSH`/`LPOP` hoặc giao thức queue thích hợp. Nếu là **sự kiện cần ID, consumer group, ack và retention**, cân nhắc Redis Streams với `XADD`, `XREADGROUP`, `XACK` và quy tắc trim. Nếu là **nội dung log dài hạn**, có thể cần một hệ thống lưu trữ log chuyên dụng.

`APPEND` không sai; sai là dùng nó cho một lịch sử không giới hạn mà không xác định chính sách tăng trưởng, cách đọc và dọn dữ liệu.

## 7. Counter: String phù hợp vì mỗi lần cập nhật nhỏ và nguyên tử

Redis String rất phù hợp cho số đếm:

~~~redis
SET lab:counter:views 0
INCR lab:counter:views
INCRBY lab:counter:views 5
DECR lab:counter:views
DECRBY lab:counter:views 2
GET lab:counter:views
# "3"
~~~

Các lệnh tăng/giảm số nguyên làm việc trên String chứa biểu diễn số nguyên hợp lệ. Nếu khóa không tồn tại, `INCR` thường khởi tạo giá trị từ `0` rồi tăng. Nếu khóa chứa nội dung không phải số nguyên hợp lệ, lệnh trả lỗi và không tự chuyển JSON hay văn bản thành số.

~~~redis
SET lab:counter:bad "not-a-number"
INCR lab:counter:bad
# Lỗi: value không phải integer hoặc nằm ngoài phạm vi hỗ trợ
~~~

### Giới hạn số nguyên và tràn

Các lệnh số nguyên như `INCR`/`INCRBY` hoạt động với số nguyên có dấu **64 bit**; phạm vi biểu diễn là:

~~~text
-9,223,372,036,854,775,808
đến
 9,223,372,036,854,775,807
~~~

Nếu phép tăng/giảm vượt phạm vi, Redis báo lỗi, không âm thầm wrap thành số âm. Dù giới hạn rất lớn, hệ thống có bộ đếm tích lũy nhiều năm hoặc gộp dữ liệu từ nhiều nguồn cần tính toán giới hạn trước.

`INCRBYFLOAT` hỗ trợ cập nhật số thực trên String, nhưng kết quả và độ chính xác của biểu diễn số thực không phù hợp để thay thế cơ chế tính tiền/sổ cái cần quy tắc làm tròn chặt chẽ. Với dữ liệu tiền tệ, thường nên dùng **đơn vị nguyên nhỏ nhất** và quy tắc nghiệp vụ/transaction có kiểm soát.

### Counter không giải quyết mọi điều kiện nghiệp vụ

~~~redis
DECR stock:sku-42
~~~

Lệnh này là nguyên tử, nhưng vẫn có thể đưa tồn kho xuống âm. Nếu yêu cầu là “chỉ giảm nếu còn hàng”, cần gộp kiểm tra điều kiện và cập nhật trong một Lua script/Redis Function hoặc dùng cơ chế giao dịch phù hợp. Đừng nhầm **atomic increment** với việc Redis tự kiểm tra mọi quy tắc nghiệp vụ.

## 8. Khi nào thay một String JSON bằng Hash?

Giả sử hồ sơ người dùng được lưu như sau:

~~~redis
SET profile:user:42 "{\"name\":\"An\",\"city\":\"Da Nang\",\"visits\":10}"
~~~

Khi chỉ tăng `visits` hoặc cập nhật `city`, ứng dụng phải xử lý lại toàn bộ JSON. Với Hash:

~~~redis
HSET profile:user:42 name "An" city "Da Nang" visits 10
HINCRBY profile:user:42 visits 1
HSET profile:user:42 city "Ha Noi"
HGET profile:user:42 city
HMGET profile:user:42 name visits
~~~

Ưu điểm của Hash khi nghiệp vụ cập nhật từng field:

- `HGET`/`HSET` truy cập field cụ thể.
- `HINCRBY` tăng số nguyên ở field theo một lệnh.
- Có thể giảm băng thông so với đọc/ghi JSON nguyên khối.
- Các Hash nhỏ, field/value ngắn có thể hưởng lợi từ encoding tiết kiệm bộ nhớ, tùy phiên bản và cấu hình Redis.

Giới hạn cần cân nhắc:

- Một Hash có **rất nhiều field hoặc field/value rất lớn** vẫn là big key.
- `HGETALL` đọc tất cả field, nên có nguy cơ phản hồi rất lớn; chỉ lấy field cần thiết hoặc dùng `HSCAN` khi cần duyệt theo lô.
- Redis core không tự xác thực kiểu `city`, `visits` như schema ứng dụng.
- TTL ở cấp khóa Hash áp dụng cho toàn Hash. Các phiên bản Redis mới còn có tính năng expiry ở cấp field Hash; phải xác minh server/client hỗ trợ nếu muốn dùng.
- Nhiều field thay đổi cùng lúc với điều kiện phức tạp vẫn có thể cần transaction hoặc script; Hash không tự giải quyết toàn bộ nhất quán nghiệp vụ.

### Hash hay String: chọn theo thao tác

| Đặc điểm | String JSON | Hash |
|---|---|---|
| Đọc toàn bộ đối tượng nhỏ | Đơn giản, một `GET` | `HGETALL` hoặc nhiều field |
| Chỉ đọc 1–2 thuộc tính | Thường phải nhận và parse toàn JSON | `HGET`/`HMGET` đúng field |
| Cập nhật một thuộc tính | Có thể cần read–modify–write nguyên khối | `HSET` tại field |
| Tăng một trường số nguyên | Cần logic và đồng bộ bên ngoài | `HINCRBY` nguyên tử |
| Dữ liệu lồng nhau phức tạp | Dễ giữ cấu trúc khi serialize | Cần quy ước flatten hoặc tách Hash |
| Sử dụng JSON query chuyên dụng | Cần module phù hợp | Hash không thay thế đầy đủ truy vấn JSON |
| Kích thước quá lớn | Big String vẫn tốn truyền/copy | Big Hash vẫn tốn RAM/duyệt |

Không nên tự động chuyển mọi JSON nhỏ sang Hash. Nếu dữ liệu gần như bất biến và mọi request đều đọc toàn bộ, một String serialized có thể đơn giản và hiệu quả hơn.

## 9. Một String khổng lồ so với nhiều khóa nhỏ

Không có một đáp án “chia càng nhỏ càng tốt”. Có thể cân nhắc ba thiết kế cho một đối tượng lớn:

~~~text
Phương án A:
  product:42 -> String JSON chứa toàn bộ thông tin

Phương án B:
  product:42:summary -> String JSON nhỏ
  product:42:price   -> String
  product:42:stock   -> String

Phương án C:
  product:42 -> Hash {name, price, stock, ...}
~~~

**Phương án A** phù hợp nếu tất cả dữ liệu nhỏ, thường được đọc cùng lúc, cập nhật không nhiều. **Phương án B** cho phép quản lý TTL/vòng đời riêng, nhưng tăng số lượng khóa và overhead metadata; thao tác nhiều khóa có thể tạo khoảng trống nhất quán. **Phương án C** hợp lý khi fields có chung vòng đời và ứng dụng cần truy cập từng field.

Các câu hỏi phải đặt trước khi chia dữ liệu:

1. Từng trường có **được đọc cùng nhau** không, hay chỉ vài trường là nóng?
2. Có cần **TTL riêng** cho từng loại dữ liệu?
3. Cập nhật yêu cầu **nguyên tử** giữa những trường nào?
4. Một khóa có thể tăng đến hàng triệu field/member không?
5. Môi trường chạy Redis Cluster có cần các khóa cùng **hash slot** cho thao tác đa khóa không?
6. Tổng số khóa mới có khiến metadata, RDB/AOF hoặc quản lý dữ liệu tốn hơn lợi ích nhận được không?

Giải pháp hợp lý đôi khi là tách **phần tóm tắt nóng** vào Redis, còn **phần mô tả lớn/ít dùng** nằm ở database hoặc object storage.

## 10. Lựa chọn cấu trúc theo kiểu thao tác

Redis cung cấp nhiều cấu trúc để ứng dụng diễn đạt truy cập dữ liệu rõ hơn một String chung.

| Nhu cầu chính | Cấu trúc thường phù hợp | Lệnh ví dụ | Rủi ro khi kích thước tăng |
|---|---|---|---|
| Giá trị đơn, JSON nhỏ, token, counter | **String** | `GET`, `SET`, `INCR` | GET/SET payload lớn, read–modify–write |
| Bản ghi có các field độc lập | **Hash** | `HGET`, `HSET`, `HINCRBY` | `HGETALL` rất lớn; Hash có quá nhiều field |
| Hàng đợi hoặc chuỗi phần tử theo vị trí | **List** | `LPUSH`, `RPUSH`, `LPOP`, `LRANGE` | List không giới hạn; đọc phạm vi quá dài |
| Tập phần tử không trùng lặp | **Set** | `SADD`, `SISMEMBER`, `SCARD` | `SMEMBERS` trả toàn tập rất lớn |
| Xếp hạng/phần tử có score | **Sorted Set** | `ZADD`, `ZINCRBY`, `ZRANGE` | Member rất nhiều; truy vấn phạm vi rộng |
| Dòng sự kiện có ID/consumer group | **Stream** | `XADD`, `XREADGROUP`, `XACK` | Stream tăng không giới hạn nếu thiếu retention |

Để cập nhật một thuộc tính trong Hash, không cần đọc toàn bộ Hash; để tăng một score, `ZINCRBY` tránh đọc toàn bộ leaderboard. Tuy nhiên, **kiểu cấu trúc không tự đặt giới hạn bộ nhớ**. Mỗi thiết kế phải có quy tắc xóa/trim, TTL hoặc quy hoạch dữ liệu.

### Một số ví dụ thay thế String lớn

Thành viên một nhóm:

~~~redis
SADD group:42:members user:1 user:2 user:3
SISMEMBER group:42:members user:2
SCARD group:42:members
~~~

Điểm xếp hạng:

~~~redis
ZADD leaderboard:weekly 120 user:1 90 user:2
ZINCRBY leaderboard:weekly 5 user:2
ZREVRANGE leaderboard:weekly 0 9 WITHSCORES
~~~

Sự kiện đơn hàng:

~~~redis
XADD events:orders MAXLEN ~ 10000 * type created orderId 1001
~~~

Trong ví dụ Streams, `MAXLEN ~ 10000` yêu cầu **trim xấp xỉ theo số entry**, không phải giới hạn chính xác số byte trong RAM. Với bài toán cần giao nhận tin cậy, vẫn phải thiết kế retention, consumer group, pending/ack và trường hợp consumer tụt hậu.

## 11. Chi phí của lệnh phụ thuộc lượng dữ liệu thực sự xử lý

Độ phức tạp danh nghĩa là một điểm bắt đầu, nhưng **độ dài phản hồi và việc cấp phát bộ nhớ** có thể quyết định độ trễ thực.

| Lệnh | Đặc điểm chi phí cần chú ý |
|---|---|
| `STRLEN key` | Thường O(1); chỉ lấy độ dài String, không truyền toàn value |
| `GET key` | Trả toàn value; byte truyền/copy tăng theo kích thước |
| `GETRANGE key start end` | Trả đoạn được chọn; chi phí theo độ dài đoạn nhận |
| `SET key value` | Ghi toàn payload, có thể thay thế value lớn |
| `APPEND key value` | Thêm byte; giá trị tích lũy có thể ngày càng lớn |
| `HGET key field` | Trả một field; tránh `HGETALL` nếu không cần |
| `HGETALL key` | Trả mọi field/value; chi phí tăng cùng quy mô Hash |
| `SMEMBERS key` | Trả toàn bộ Set; dễ tạo phản hồi lớn |
| `LRANGE` / `ZRANGE` | Chọn phạm vi vừa phải thay vì toàn collection |
| `XRANGE` / `XREAD` | Giới hạn số entry và quản lý điểm đọc |
| `DEL big-key` | Giải phóng dữ liệu lớn có thể tốn thời gian trên đường lệnh |
| `UNLINK big-key` | Tách khóa khỏi keyspace rồi thu hồi bộ nhớ bất đồng bộ nếu phù hợp |

`UNLINK` thường hữu ích để tránh việc giải phóng dữ liệu rất lớn làm tăng độ trễ xử lý lệnh. Tuy nhiên, nó **không phải bảo đảm giải phóng RAM ngay lập tức**, và có thể vẫn cần tài nguyên cho công việc nền. Chỉ dùng để xóa dữ liệu đã được phép xóa, vì việc một khóa biến mất vẫn là thay đổi nghiệp vụ.

### COPY và DUMP/RESTORE cũng có giá

Redis hỗ trợ `COPY` (trên phiên bản tương thích) để nhân bản giá trị giữa khóa nguồn và khóa đích; thao tác sao chép có chi phí phụ thuộc lượng dữ liệu/cấu trúc được nhân bản và có thể làm tăng bộ nhớ. Không nên nhầm `COPY` với một phép gán alias không tốn tài nguyên.

~~~redis
SET lab:copy:source "small-value"
COPY lab:copy:source lab:copy:destination
GET lab:copy:destination
~~~

Với giá trị lớn, `GET` rồi `SET` qua client còn khiến payload đi **ra khỏi server và quay lại**, tạo thêm lượt mạng và bộ nhớ client. `DUMP`/`RESTORE` phục vụ serialization và nạp lại dữ liệu nhưng cũng tiêu tốn CPU/byte truyền và cần kiểm soát TTL, phiên bản, quyền và topology; không coi chúng là phương án miễn phí cho việc chia nhỏ một String lớn.

Trong Redis Cluster, thao tác liên quan nhiều khóa còn chịu ràng buộc slot/định tuyến. Không giả định một lệnh sao chép hoặc giao dịch nhiều khóa có thể tự động chạy xuyên các shard.

## 12. Big key tác động ra ngoài chính lệnh GET/SET

Một khóa rất lớn có thể ảnh hưởng đến nhiều phần của hệ thống Redis:

### Sao chép qua replication

Khi primary ghi giá trị lớn, thông tin thay đổi và dữ liệu cần đồng bộ với replica có thể tăng lưu lượng replication, buffer và thời gian truyền. Khi replica phải đồng bộ lại từ đầu, dataset và file snapshot có thể gây tải I/O/băng thông đáng kể.

Replication Redis thường **bất đồng bộ**. Việc ghi một String lớn trên primary không bảo đảm replica đã có giá trị đó ngay lập tức. Nếu ứng dụng đọc từ replica, phải hiểu khả năng nhìn thấy dữ liệu cũ sau khi ghi.

### Snapshot RDB và AOF rewrite

Redis dùng cơ chế persistence như RDB và AOF để phục hồi. Với các quá trình lưu nền dựa trên fork, hệ điều hành có thể sử dụng **copy-on-write**: các trang bộ nhớ cần được sao chép khi dữ liệu đang thay đổi trong lúc tiến trình con tồn tại. Cập nhật nhiều dữ liệu, nhất là tập dữ liệu lớn, có thể làm tăng RAM phát sinh trong thời gian snapshot/rewrite.

Không thể suy rằng “Redis có 8 GiB dữ liệu thì chỉ cần đúng 8 GiB RAM” trong mọi thời điểm. Còn có overhead của cấu trúc, client buffers, fragmentation, dữ liệu mới được cấp phát, bộ nhớ phục vụ persistence/replication và các yếu tố của hệ điều hành.

### Luồng thực thi và độ trễ

Một lệnh thao tác trên dữ liệu lớn có thể tiêu thụ nhiều thời gian, làm các client khác chờ thêm. Chẳng hạn đọc toàn bộ Set rất lớn bằng `SMEMBERS` hoặc giải phóng một key lớn bằng `DEL` có thể gây latency spike. Bản thân cấu trúc được lưu trong RAM không làm mọi thao tác có chi phí hằng số.

### Cluster và hot key

Redis Cluster phân phối key theo hash slot. Nếu một key cực lớn hoặc cực nóng tập trung trên một shard, tổng dung lượng/toàn cluster còn thừa không nhất thiết giúp shard đó. Cần đo tải của **node sở hữu key** và xét thiết kế dữ liệu, caching nhiều tầng, phân vùng hoặc thay đổi cách truy cập khi cần.

## 13. Mô hình lựa chọn: một value lớn, nhiều field, nhiều khóa hay lưu ngoài Redis?

Giả sử một nội dung có kích thước vài MiB và chỉ có tiêu đề, trạng thái cùng một phần preview được đọc thường xuyên.

| Phương án | Đọc/ghi | Khi nào hợp lý |
|---|---|---|
| Một String chứa toàn bộ nội dung | GET tải cả value; SET ghi lại cả value | Payload nhỏ, bất biến, luôn cần đọc đủ |
| Một Hash với các field | HGET field nhỏ; HSET field nhỏ | Dữ liệu dạng thuộc tính, thay đổi độc lập, cùng vòng đời |
| Nhiều khóa String/Hash có namespace | Đọc riêng phần nóng; TTL riêng | Các phần có vòng đời, tần suất truy cập khác nhau |
| Redis chỉ giữ metadata và đường dẫn đối tượng | Đọc phần nhỏ từ Redis; tải nội dung lớn khi cần | Blob lớn, ít truy cập, cần lưu dài hạn/tiết kiệm RAM |
| Một String chia thành các chunk có chỉ mục | Tải từng đoạn; cần ghép/kiểm tra phiên bản | Payload binary thực sự cần truy cập theo block; chấp nhận thêm độ phức tạp |

### Thiết kế theo phần nóng/phần lạnh

~~~text
Redis:
  article:42:summary -> {title, preview, updatedAt}
  article:42:blob-ref -> object://bucket/articles/42/v7

Object storage / database:
  article 42 version 7 -> nội dung đầy đủ
~~~

Lợi ích là request thông thường chỉ cần summary, không tải cả blob. Nhưng kiến trúc có thêm trách nhiệm: quản lý version, quyền truy cập object, thời gian hết hạn của cache, invalidation và xử lý khi Redis có metadata mới còn blob chưa sẵn sàng. Với dữ liệu quan trọng, **nguồn dữ liệu có thẩm quyền** phải được chỉ rõ.

### Nếu buộc chia String thành chunk

Ví dụ ý tưởng:

~~~text
doc:42:manifest -> {version: 7, chunkCount: 3}
doc:42:v7:part:0 -> binary block 0
doc:42:v7:part:1 -> binary block 1
doc:42:v7:part:2 -> binary block 2
~~~

Không đơn giản `SET` từng chunk và coi cả tài liệu được commit nguyên tử. Có thể ghi một **bộ chunk theo version mới**, rồi cập nhật manifest ở bước cuối chỉ khi tất cả chunk đã sẵn sàng. Reader cần kiểm tra version và định nghĩa cách xử lý khi chunk thiếu; cleanup các version cũ cũng cần tránh xóa dữ liệu còn đang được reader dùng. Trong Redis Cluster, cần đánh giá hash slot nếu muốn thao tác đa khóa.

Chia chunk chỉ nên được chọn khi yêu cầu thực tế biện minh cho sự phức tạp; với blob lớn, object storage thường là phương án tự nhiên hơn.

## 14. Kiểm tra big key và memory trên Redis

Những lệnh chẩn đoán hữu ích:

~~~redis
TYPE cache:report:daily
STRLEN cache:report:daily
MEMORY USAGE cache:report:daily
OBJECT ENCODING cache:report:daily
TTL cache:report:daily
INFO memory
INFO stats
~~~

Giải thích:

- `TYPE` cho biết cấu trúc Redis dự kiến; chỉ gọi `STRLEN` nếu khóa có kiểu String.
- `MEMORY USAGE` giúp đo overhead ở cấp khóa.
- `INFO memory` hiển thị bức tranh sử dụng bộ nhớ chung, bao gồm các chỉ số như `used_memory`, `used_memory_rss` và fragmentation theo phiên bản.
- `INFO stats` có các chỉ số liên quan key eviction như `evicted_keys`; cần đối chiếu với chính sách `maxmemory-policy`.
- `TTL` giúp phân biệt khóa có expiry với khóa có thể tồn tại cho đến khi bị xóa hoặc eviction.

Ví dụ CLI có chức năng quét tìm khóa lớn:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --bigkeys
~~~

`--bigkeys` sử dụng cơ chế duyệt keyspace để báo những khóa có độ lớn nổi bật theo kiểu dữ liệu. Đây là công cụ **khám phá**, không phải phép đo chính xác mọi byte RAM, và vẫn phát sinh lệnh/quét trên server. Dùng vào thời điểm thích hợp, trong phạm vi được cấp phép; đừng quét dữ liệu production liên tục hoặc để lộ tên khóa nhạy cảm trong báo cáo.

Redis cũng có thể hỗ trợ:

~~~redis
SCAN 0 MATCH cache:* COUNT 100
~~~

`SCAN` duyệt tăng dần theo cursor, không tạo snapshot nhất quán khi tập khóa thay đổi. Nó có thể trả phần rỗng trước khi cursor về `0` và có thể trả lặp tên khóa; không dùng `KEYS *` để thay thế trên dataset lớn. Với Redis Cluster, một lần quét trên một node không mặc định bao phủ mọi shard.

### SLOWLOG và giám sát độ trễ

~~~redis
SLOWLOG GET 10
LATENCY DOCTOR
~~~

`SLOWLOG` giúp phát hiện lệnh mất nhiều thời gian thực thi trên Redis, nhưng **không bao gồm toàn bộ thời gian truyền dữ liệu qua mạng hay chờ phía Java**. Vì thế `GET` trả một payload lớn đôi khi có độ trễ ứng dụng cao mà slowlog không phản ánh đầy đủ. Kết hợp metrics client (request latency, bytes received, timeout, pool wait), metrics node và đo kích thước value để kết luận.

## 15. Java Lettuce: tránh kéo cả blob vào heap khi không cần

Ví dụ Java sau thể hiện việc cập nhật counter và Hash mà không cần trao đổi một JSON lớn qua lại:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.nio.charset.StandardCharsets;

public class RedisStringSizeDemo {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String key = "lab:java:string";
            String value = "Tiếng Việt";
            redis.setex(key, 120, value);

            long utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;
            long redisBytes = redis.strlen(key);
            System.out.println("UTF-8 bytes: " + utf8Bytes);
            System.out.println("Redis STRLEN: " + redisBytes);

            long views = redis.incr("lab:java:views");
            long visits = redis.hincrby("lab:java:user:42", "visits", 1);

            System.out.println("Views = " + views);
            System.out.println("User visits = " + visits);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ giả định Redis lab cục bộ không yêu cầu xác thực và không dùng Redis Cluster. Với môi trường thực, cung cấp ACL/TLS/topology thông qua cấu hình client; không viết secret trực tiếp vào source code.

### Lưu ý về Java String và dữ liệu nhị phân

- `String.length()` trong Java đếm **đơn vị mã UTF-16**, không phải byte UTF-8 Redis sẽ nhận.
- `value.getBytes(StandardCharsets.UTF_8).length` gần với số byte value khi ứng dụng dùng codec UTF-8; codec thực tế có thể khác.
- Khi tải một blob lớn qua Lettuce, thư viện có thể tạo buffer, sau đó Java tạo String/đối tượng đã parse. Phải tính cả **peak memory** và GC, không chỉ dung lượng trong Redis.
- Nếu dữ liệu thực sự là binary, dùng codec/kiểu byte phù hợp thay vì ép dữ liệu ngẫu nhiên qua `String`.
- Với dữ liệu thường xuyên đọc theo field, `HGET` có thể giảm byte truyền nhiều hơn việc tối ưu một lời gọi `GET` nguyên khối.

**Không dựa vào `redis.strlen(key)` để chặn việc ghi ngay trước một `SET` lớn trong tình huống nhiều client.** Giá trị có thể thay đổi giữa hai lệnh; giới hạn kích thước payload cần được kiểm tra tại phía ứng dụng trước khi gửi, đồng thời cần quota và kiểm soát tài nguyên phù hợp.

## 16. Pipelining, MGET và batch không triệt tiêu chi phí dữ liệu lớn

Ứng dụng có thể giảm round trip bằng pipeline, hoặc lấy nhiều khóa String với `MGET`:

~~~redis
MGET cache:product:1 cache:product:2 cache:product:3
~~~

Đây là cách đọc nhiều giá trị có thể giảm overhead đi/về mạng, nhưng **tổng byte của tất cả response vẫn phải được truyền**. Nếu mỗi key chứa một JSON rất lớn, batch hàng trăm key có thể tạo response lớn và áp lực client memory.

Thiết kế batch cần xác định:

1. Số lượng key tối đa trong một lần gọi.
2. Kích thước response dự kiến, không chỉ số key.
3. Giới hạn timeout, concurrency, connection buffers và khả năng backpressure.
4. Cách xử lý một key không tồn tại hoặc một shard phản hồi chậm.
5. Ràng buộc multi-key trong Redis Cluster: `MGET` trên các key khác hash slot có thể không được thực thi như trên standalone; dùng API cluster-aware hoặc bố trí khóa cùng slot khi cần.

Pipeline **không tạo giao dịch nguyên tử nhiều lệnh**. Nếu ứng dụng đọc một String rồi gửi `SET` trong cùng pipeline, vẫn phải xử lý lost update bằng lệnh nguyên tử, `WATCH` hoặc Lua/Redis Function tùy nghiệp vụ.

## 17. Bộ nhớ, TTL và eviction: dữ liệu lớn có thể biến mất sớm

Redis cho phép đặt TTL:

~~~redis
SET cache:report:daily "small-report" EX 300
TTL cache:report:daily
~~~

TTL là quy tắc hết hạn theo thời gian, còn **eviction** là cơ chế loại khóa khi Redis chịu áp lực `maxmemory` tùy chính sách cấu hình. Một khóa có TTL vẫn có thể bị eviction trước khi hết hạn; ở chính sách có `allkeys-*`, khóa không có TTL cũng có thể bị loại bỏ.

Một số rủi ro với value lớn:

- Một thay đổi nhỏ nhưng ghi `SET` lại cả value có thể làm tăng đột biến dung lượng RAM tạm.
- Dữ liệu cache lớn chiếm chỗ của nhiều khóa nóng nhỏ và ảnh hưởng hit ratio.
- Nếu `SET` ghi đè String, TTL cũ **mặc định mất** trừ khi dùng `KEEPTTL` hoặc đặt expiry mới.
- Khi ghi nhiều dữ liệu vào primary, replication/persistence có thể cần thêm bộ đệm, làm việc duy trì headroom quan trọng hơn.

Nếu key là dữ liệu chính không thể tái tạo, cấu hình eviction có thể khiến mất dữ liệu nghiệp vụ. Với cache, phải bảo đảm cache miss dẫn tới fallback có giới hạn tải; với database, cần quyết định persistence và khôi phục theo yêu cầu.

### Big key không tự bảo đảm dữ liệu bền vững

`SET` trả `OK` hoặc `INCR` trả giá trị mới nghĩa là primary đã xử lý lệnh; điều đó khác với việc AOF đã fsync, snapshot đã chứa dữ liệu, replica đã đồng bộ hay failover không thể làm mất ghi. Kích thước lớn có thể làm hoạt động đồng bộ và khôi phục nặng hơn, nhưng chính sách durability vẫn phải được cấu hình riêng.

## 18. Case study: giỏ hàng từ JSON String sang Hash

Giả sử hai instance ứng dụng Java cùng thêm sản phẩm vào giỏ hàng. Thiết kế ban đầu:

~~~text
GET cart:user:42
parse JSON
cart.items["A"] += 1
SET cart:user:42 newJson
~~~

Hai request đồng thời đều đọc giá trị ban đầu `A = 1`; mỗi bên tăng thành `2` rồi ghi lại. Kết quả cuối có thể là `2` thay vì `3`. Vấn đề gồm:

- **Lost update** do nhiều lệnh độc lập.
- **Chi phí sao chép** cả JSON dù chỉ tăng một con số.
- **Rủi ro mất TTL** khi gọi `SET` không kèm expiry.

Thiết kế dùng Hash:

~~~redis
HSET cart:user:42:items A 1
EXPIRE cart:user:42:items 1800
HINCRBY cart:user:42:items A 1
HINCRBY cart:user:42:items A 1
HGET cart:user:42:items A
# "3"
~~~

`HINCRBY` tránh lost update cho **một field counter**. Tuy nhiên, hai lệnh `HINCRBY` và `EXPIRE` riêng không bảo đảm cập nhật số lượng và đặt TTL trong cùng một đơn vị nguyên tử. Nếu chính sách của giỏ hàng là “mỗi lần thay đổi phải gia hạn TTL”, có thể dùng Lua/Redis Function phù hợp.

Hãy đánh giá lại thiết kế nếu giỏ hàng có hàng trăm nghìn sản phẩm (bất thường nhưng có thể xảy ra với dữ liệu lỗi), có nhiều field không cần thiết hoặc nghiệp vụ đòi hỏi mọi cập nhật giỏ hàng cùng một transaction với database. Hash giúp các thao tác nhỏ hiệu quả hơn, **không tự thay thế giới hạn nghiệp vụ hay giao dịch xuyên hệ thống**.

## 19. Case study: báo cáo lớn nhưng giao diện chỉ cần số tổng

Giả sử một dashboard thường yêu cầu tổng số lượt xem và tổng đơn hàng trong báo cáo JSON vài MiB. Một thiết kế đơn giản:

~~~text
report:dashboard:today -> String JSON vài MiB
~~~

Mỗi lần refresh giao diện, client phải tải và parse toàn bộ. Có thể tách phần dữ liệu nóng:

~~~redis
HSET metrics:dashboard:today totalViews 1000 totalOrders 25
HMGET metrics:dashboard:today totalViews totalOrders
HINCRBY metrics:dashboard:today totalViews 1
HINCRBY metrics:dashboard:today totalOrders 1
~~~

Nếu người dùng mở biểu đồ chi tiết hiếm khi mới cần tải báo cáo lớn từ database hoặc object storage. Đối với metric lũy kế, cần xác định nguồn dữ liệu có thẩm quyền, tính đúng khi mất Redis, thời điểm rollover sang ngày mới, và cách đồng bộ khi có late event.

Lựa chọn Hash ở đây dựa vào **các trường thường được đọc riêng**, không dựa vào việc String luôn tệ hoặc Hash luôn nhanh hơn trong mọi bài toán.

## 20. Bài thực hành chẩn đoán và lựa chọn cấu trúc

Thực hiện trên Redis lab với khóa có prefix `lab:`. Không tạo value nhiều trăm MiB hoặc quét toàn bộ production chỉ để kiểm chứng giới hạn lý thuyết.

### Bài A: Phân biệt số ký tự và số byte

~~~redis
SET lab:size:ascii "abc"
SET lab:size:utf8 "Việt"
STRLEN lab:size:ascii
STRLEN lab:size:utf8
~~~

**Kỳ vọng:** ASCII có 3 byte; `Việt` có 6 byte khi mã hóa UTF-8. Giải thích vì sao Java `String.length()` không đủ để dự đoán kích thước dữ liệu gửi cho Redis.

### Bài B: Quan sát value và memory

~~~redis
SET lab:size:value "hello"
STRLEN lab:size:value
MEMORY USAGE lab:size:value
OBJECT ENCODING lab:size:value
~~~

**Câu hỏi:** Tại sao `MEMORY USAGE` có thể lớn hơn 5 byte?

**Gợi ý:** Tên khóa, metadata và allocator overhead cũng dùng bộ nhớ; representation nội bộ thay đổi theo phiên bản.

### Bài C: Chỉ lấy một phần String

~~~redis
SET lab:size:range "0123456789"
GETRANGE lab:size:range 2 5
~~~

**Kỳ vọng:** `2345`. Hỏi vì sao `GETRANGE` không thích hợp để lấy trường `price` từ một JSON String nếu không có chỉ mục byte/định dạng ổn định.

### Bài D: So sánh bộ đếm String và Hash

~~~redis
SET lab:size:counter 0
INCR lab:size:counter
INCRBY lab:size:counter 2
GET lab:size:counter

HSET lab:size:hash views 0
HINCRBY lab:size:hash views 3
HGET lab:size:hash views
~~~

**Kỳ vọng:** cả hai kết quả là `3`. Phân tích khi nào nên dùng một khóa counter riêng, khi nào nên nhóm các counter của cùng đối tượng vào Hash.

### Bài E: Thấy chi phí ghi lại toàn bộ JSON

~~~redis
SET lab:size:profile "{\"name\":\"An\",\"visits\":1}" EX 120
TTL lab:size:profile
SET lab:size:profile "{\"name\":\"An\",\"visits\":2}"
TTL lab:size:profile
~~~

**Kỳ vọng:** sau `SET` thứ hai, khóa không còn TTL (`-1`), vì `SET` mặc định thay expiry hiện có. Nêu hai cách sửa: `SET ... EX` đặt TTL mới hoặc `SET ... KEEPTTL` khi cần giữ hạn cũ và server hỗ trợ.

### Bài F: Phát hiện một collection có thể thành big key

~~~redis
HSET lab:size:cart sku:A 2 sku:B 5
HLEN lab:size:cart
MEMORY USAGE lab:size:cart
HGET lab:size:cart sku:A
~~~

Mô tả điều gì xảy ra nếu thay `HGET` bằng `HGETALL` trên một Hash rất lớn. Khi cần duyệt hàng nghìn field mà không tải hết một lượt, chọn `HSCAN` và xử lý cursor đúng cách.

### Bài G: Chọn cấu trúc dựa trên yêu cầu

Với từng yêu cầu sau, chọn cấu trúc phù hợp và giải thích:

1. Một counter lượt xem được nhiều instance tăng liên tục.
2. Một hồ sơ người dùng thường chỉ sửa `lastLogin` và `visits`.
3. Một bảng xếp hạng cần top 10 theo score.
4. Một tập user ID cần kiểm tra có là thành viên hay không.
5. Một dòng sự kiện cần ID, consumer group và ack.
6. Một ảnh lớn hiếm khi được đọc, chỉ cần URL và kích thước ở Redis.

**Đáp án gợi ý:** lần lượt String + `INCR`; Hash; Sorted Set; Set; Stream; object storage giữ ảnh và Redis giữ metadata hoặc cache link. Phải xét TTL, quyền sở hữu dữ liệu, số lượng phần tử và các yêu cầu đảm bảo giao nhận cho từng trường hợp.

## 21. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| “String tối đa 512 MiB nên String 200 MiB là bình thường.” | Giới hạn kỹ thuật không bảo đảm chi phí latency/memory/network có thể chấp nhận. |
| “STRLEN là RAM key đang dùng.” | STRLEN chỉ đếm byte value String; dùng MEMORY USAGE/INFO memory để xem góc nhìn RAM. |
| “String là văn bản nên GETRANGE theo ký tự.” | String là byte; offset GETRANGE theo byte, có thể cắt giữa ký tự UTF-8. |
| “Một khóa luôn nhẹ hơn nhiều khóa.” | Một big key có thể rất nặng, nhưng nhiều khóa nhỏ cũng tốn overhead; cần đo theo workload. |
| “Hash giải quyết mọi vấn đề big key.” | Hash cũng có thể có rất nhiều field hoặc value lớn; HGETALL có thể trả payload khổng lồ. |
| “Chuyển JSON sang Hash tự có transaction nghiệp vụ.” | Atomicity của một lệnh field khác với kiểm tra/cập nhật nhiều bước hoặc nhiều hệ thống. |
| “Pipelining làm GET payload lớn trở thành nhỏ.” | Pipeline giảm round trip, không giảm byte phải truyền. |
| “MSET/MGET luôn chạy trên mọi khóa trong Cluster.” | Multi-key operations chịu ràng buộc hash slot/topology. |
| “APPEND là lựa chọn tốt cho lịch sử sự kiện vô hạn.” | String sẽ tăng mãi; nên xét Streams/queue và retention. |
| “DEL big key luôn tức thì và rẻ.” | Giải phóng nhiều phần tử có thể tốn thời gian; UNLINK có thể giảm ảnh hưởng lên luồng lệnh. |
| “INCR chắc chắn tránh số âm.” | INCR/DECR nguyên tử nhưng không tự áp đặt ngưỡng nghiệp vụ. |
| “Redis trong RAM không cần nghĩ đến persistence.” | Snapshot/AOF/rewrite và replication có thể tạo tải bổ sung, nhất là với dữ liệu lớn. |

## 22. Checklist thiết kế trước khi lưu một String hoặc counter

- [ ] Đã ước lượng kích thước value trung bình, p95/p99 và tốc độ tăng trưởng chưa?
- [ ] Dữ liệu được đọc **nguyên khối** hay thường chỉ lấy một số field?
- [ ] Có thao tác cập nhật một phần rất nhỏ nhưng vẫn phải serialize toàn bộ không?
- [ ] Có counter cần `INCR`/`INCRBY`/`HINCRBY` thay vì `GET` rồi `SET` không?
- [ ] Có giới hạn độ dài payload và số lượng field/member/entry ở tầng nghiệp vụ không?
- [ ] Đã tính byte truyền và memory peak của Java client/codec chưa?
- [ ] Có TTL, retention hoặc cơ chế xóa để tránh key tăng vô hạn không?
- [ ] Có nguy cơ big key làm nghẽn shard nóng hoặc tăng thời gian snapshot/AOF rewrite không?
- [ ] Đã xem `STRLEN`, `MEMORY USAGE`, `INFO memory` và metrics độ trễ thực tế chưa?
- [ ] Có dữ liệu lớn nên lưu ở object storage/database, chỉ giữ metadata trong Redis không?
- [ ] Có yêu cầu consistency giữa nhiều field/key hay với hệ thống khác không?
- [ ] Redis Cluster, replication và persistence có làm thay đổi quyết định phân mảnh dữ liệu không?

## 23. Tổng kết

Redis String là lựa chọn tốt cho **giá trị nhỏ, dữ liệu nhị phân, bộ đếm và đối tượng thường đọc toàn bộ**. Nhưng lưu một JSON lớn rồi `GET`/`SET` nguyên khối có thể tiêu tốn băng thông, CPU, RAM và làm tăng nguy cơ mất cập nhật, mất TTL hoặc độ trễ khi tải cao. Giới hạn kích thước của một value không phải ngưỡng bảo đảm an toàn về hiệu năng.

Khi dữ liệu có nhiều field truy cập độc lập, **Hash** có thể giảm chi phí sao chép. Với danh sách, thành viên duy nhất, bảng xếp hạng và dòng sự kiện, hãy xem xét **List, Set, Sorted Set và Streams** theo đúng ngữ nghĩa truy cập. Với blob lớn, cân nhắc đặt nội dung ở nơi lưu trữ phù hợp rồi chỉ giữ cache/metadata trong Redis.

Thiết kế tốt cần kết hợp **kích thước dữ liệu, thao tác nóng, TTL, tính nguyên tử, bộ nhớ thực dùng, replication, persistence và hành vi client Java**. Hãy đo theo workload thực tế, giới hạn tăng trưởng và ưu tiên các lệnh Redis trực tiếp thao tác trên phần dữ liệu nghiệp vụ cần thay đổi.
