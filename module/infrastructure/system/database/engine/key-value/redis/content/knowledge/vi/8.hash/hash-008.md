# Mã hóa nội bộ, kích thước trường và chi phí bộ nhớ của Redis Hash

## 1. Vì sao hai Hash có cùng số trường lại tiêu tốn bộ nhớ khác nhau?

Redis là hệ thống dữ liệu khóa–giá trị trong bộ nhớ. Bên cạnh String, Set, Sorted Set và Streams, **Hash** là kiểu dữ liệu phù hợp để lưu nhiều cặp *field–value* dưới một khóa, chẳng hạn thông tin hồ sơ người dùng, thuộc tính sản phẩm hoặc các bộ đếm liên quan tới một thực thể.

Ví dụ:

```redis
HSET user:42 name "An" age "25" city "Ha Noi"
HGET user:42 name
HGETALL user:42
```

Từ phía ứng dụng, `user:42` là một khóa có ba trường. Nhưng ở bên trong, Redis không nhất thiết dùng cùng một cấu trúc để lưu mọi Hash. Cách mã hóa dữ liệu (*internal encoding*) có thể thay đổi dựa trên số lượng trường, kích thước từng tên trường/giá trị và phiên bản hoặc cấu hình máy chủ.

Điều này quan trọng vì một Hash có vài trường ngắn thường có thể lưu rất gọn, trong khi một Hash có nhiều trường hoặc chỉ **một trường/giá trị quá dài** có thể chuyển sang cấu trúc sử dụng nhiều bộ nhớ hơn. Cấu trúc được chọn cũng ảnh hưởng chi phí truy xuất và cập nhật.

Sau bài học, người học có thể:

- Phân biệt **kiểu dữ liệu Hash ở mức lệnh** với **mã hóa vật lý bên trong Redis**.
- Giải thích cơ chế lưu gọn bằng `listpack`, cấu trúc `hashtable` và những điều kiện có thể làm Redis chuyển mã hóa.
- Hiểu vì sao **số byte của field/value**, số trường, TTL và các chi phí cấp phát có ảnh hưởng tới bộ nhớ.
- Sử dụng `OBJECT ENCODING`, `HLEN`, `HSTRLEN`, `MEMORY USAGE` và công cụ thống kê để kiểm chứng trên máy chủ thực tế.
- Thiết kế Hash hợp lý trong cache, hồ sơ dữ liệu và ứng dụng Java, đồng thời nhận biết khi nào nên tách hoặc gộp khóa.

## 2. Hash có hai tầng cần phân biệt

Nhìn từ giao thức Redis, Hash là một kiểu dữ liệu với các lệnh như `HSET`, `HGET`, `HMGET`, `HDEL`, `HINCRBY`, `HLEN`, `HSCAN`. Các lệnh ấy giữ nguyên ý nghĩa cho dù Redis thay đổi cách tổ chức bộ nhớ ở phía dưới.

```text
Tên khóa Redis: user:42
         |
         v
  Redis object kiểu HASH
         |
         +---- Mã hóa gọn cho Hash nhỏ: listpack
         |      [name, An, age, 25, city, Ha Noi]
         |
         +---- Mã hóa phục vụ nhiều trường: hashtable
                name  -> An
                age   -> 25
                city  -> Ha Noi
```

Ở Redis 7.0 trở lên, Hash nhỏ không cần tính năng đặc biệt thường có thể dùng **`listpack`**. Các Redis cũ từng dùng **`ziplist`**; đây là tên cấu trúc trước đó, không nên áp dụng cứng cho mọi bản Redis. Hash lớn hơn hoặc vượt giới hạn lưu gọn có thể được mã hóa bằng **`hashtable`**. Những phiên bản hỗ trợ tính năng mới, chẳng hạn hết hạn theo từng field, có thể có thêm chi tiết/mã hóa cần kiểm tra trên chính máy chủ.

**Cách xem:**

```redis
TYPE user:42
OBJECT ENCODING user:42
```

`TYPE` trả kiểu dữ liệu ở mức Redis, ví dụ `hash`; `OBJECT ENCODING` trả tên mã hóa nội bộ, ví dụ `listpack` hoặc `hashtable`. Một khóa vẫn là `hash` trong cả hai trường hợp. Mã hóa là chi tiết thực thi, có thể thay đổi khi nội dung thay đổi hoặc khi nâng cấp Redis; ứng dụng không nên phụ thuộc vào một tên mã hóa để quyết định tính đúng đắn của nghiệp vụ.

## 3. `listpack`: lưu gọn các cặp field–value

Với Hash nhỏ, Redis có thể lưu dữ liệu trong một vùng nhớ liên tục, xếp xen kẽ tên trường và giá trị. Định dạng `listpack` có metadata để duyệt từng phần tử và có thể biểu diễn một số giá trị số nguyên theo dạng tiết kiệm byte.

```text
Hash user:42 (minh họa logic của listpack)

┌────────────┬─────────┬───────────┬─────────┬───────────┬──────────────┐
│ "name"     │ "An"    │ "age"     │ "25"    │ "city"    │ "Ha Noi"     │
└────────────┴─────────┴───────────┴─────────┴───────────┴──────────────┘
    field       value     field       value     field         value
```

**Ưu điểm:** ít con trỏ và cấu trúc cấp phát riêng cho mỗi cặp; nhờ vậy các Hash nhỏ với tên trường/giá trị ngắn có thể tiết kiệm nhiều bộ nhớ so với lưu từng thuộc tính dưới một khóa Redis riêng biệt.

**Đánh đổi:** để tìm một field, Redis có thể phải duyệt các phần tử bên trong vùng nhớ gọn. Với Hash nhỏ, chi phí này thường chấp nhận được; với nhiều field, việc tìm kiếm/cập nhật có thể tốn thêm công việc. Thao tác mở rộng vùng liên tục đôi khi cần di chuyển dữ liệu.

Ví dụ hồ sơ gọn:

```redis
HSET lab:hash:compact id "42" name "An" active "1"
HLEN lab:hash:compact
OBJECT ENCODING lab:hash:compact
```

Trên Redis dùng `listpack` cho Hash nhỏ và chưa bị thay đổi cấu hình, kết quả có thể là `3` và `listpack`. Kết quả cần **quan sát thực tế**; không nên khẳng định mọi Redis và mọi trường hợp đều phải trả mã hóa đó.

### Trường ngắn chưa chắc chi phí bằng số ký tự nhìn thấy

Redis xử lý tên field và giá trị dưới dạng **chuỗi byte**. Cách mã hóa ký tự của client quyết định số byte phải lưu. Ví dụ một giá trị có dấu tiếng Việt khi gửi dưới UTF-8 có thể chiếm nhiều byte hơn số ký tự hiển thị; chuỗi số nguyên phù hợp có thể được mã hóa gọn hơn chuỗi văn bản cùng độ dài.

Kích thước bộ nhớ không bằng phép cộng đơn giản `length(field) + length(value)`, vì còn metadata của định dạng và chi phí của khóa Redis.

## 4. `hashtable`: tối ưu thao tác với nhiều field

Khi Hash trở nên lớn, Redis có thể dùng một bảng băm để ánh xạ từng tên trường tới giá trị tương ứng.

```text
Redis key: catalog:product:42
                |
           Hash object
                |
          Internal dict
          /     |      \
       bucket bucket  bucket ...
          |      |       |
        field -> value (các cặp được phân bổ qua bảng băm)
```

**Ưu điểm:** tra cứu và cập nhật field riêng lẻ thường có độ phức tạp trung bình gần `O(1)`, phù hợp với Hash có nhiều trường. **Chi phí:** bảng băm cần các bucket, con trỏ, phần tử quản lý và những vùng cấp phát khác; ngoài payload của field/value, nó có overhead cao hơn so với cách lưu gọn trong nhiều tình huống.

| Yếu tố | Hash nhỏ, mã hóa gọn như `listpack` | Hash mã hóa `hashtable` |
| --- | --- | --- |
| Tổ chức dữ liệu | Field/value nằm gần nhau trong vùng nhớ liên tục. | Các phần tử được quản lý qua bảng băm. |
| Overhead trên mỗi field | Thường thấp hơn. | Thường cao hơn do metadata và các vùng cấp phát. |
| Truy xuất một field | Có thể phải duyệt trong danh sách gọn. | Tra cứu bằng hash, trung bình gần `O(1)`. |
| Phù hợp nhất | Ít field, field/value ngắn. | Nhiều field hoặc nội dung vượt ngưỡng mã hóa gọn. |
| Quan sát | `OBJECT ENCODING`. | `OBJECT ENCODING`. |

Độ phức tạp trong tài liệu lệnh thường mô tả hành vi tổng quát. Hiệu năng thực tế còn chịu ảnh hưởng của mã hóa, số field, kích thước giá trị, sự phân mảnh bộ nhớ, tải máy chủ và lượng dữ liệu trả về qua mạng.

## 5. Khi nào Redis chuyển từ `listpack` sang `hashtable`?

Trên các phiên bản Redis dùng cách mã hóa này, hai tham số thường gặp là:

```redis
CONFIG GET hash-max-listpack-entries
CONFIG GET hash-max-listpack-value
```

Trong nhiều bản Redis 7.x/8.x, cấu hình mặc định thường là:

```text
hash-max-listpack-entries = 512
hash-max-listpack-value   = 64
```

Đây là **ngưỡng cấu hình thường gặp**, không phải quy tắc cố định của mọi máy chủ. Nhà cung cấp Redis, phiên bản, cấu hình hoặc các tính năng Hash bổ sung có thể làm kết quả thực tế khác. Lệnh `CONFIG GET` có thể bị chặn bởi ACL hoặc dịch vụ được quản lý.

- **`hash-max-listpack-entries`**: số cặp field–value tối đa để Hash đủ điều kiện sử dụng mã hóa gọn. Khi số field vượt ngưỡng, Redis có thể chuyển sang `hashtable`.
- **`hash-max-listpack-value`**: giới hạn kích thước **tính bằng byte** của **mỗi tên field hoặc mỗi giá trị** để đủ điều kiện lưu gọn. Không phải giới hạn tổng byte của cả Hash và cũng không phải giới hạn riêng độ dài giá trị.
- Vượt **một trong hai** điều kiện có thể khiến Redis chuyển mã hóa; không cần đồng thời vượt cả hai.

Ví dụ với ngưỡng giá trị là 64 byte, chỉ một value dài hơn 64 byte cũng có thể làm một Hash đang gọn chuyển thành `hashtable`, dù Hash chỉ có hai field.

```redis
HSET lab:hash:wide id "42"
OBJECT ENCODING lab:hash:wide
HSET lab:hash:wide description "This example deliberately stores a value longer than sixty-four bytes."
HSTRLEN lab:hash:wide description
OBJECT ENCODING lab:hash:wide
```

Nếu cấu hình đúng như giả định và mã hóa ban đầu là `listpack`, `OBJECT ENCODING` sau khi thêm trường `description` thường chuyển sang `hashtable`. Hãy dùng `HSTRLEN` để kiểm tra byte của giá trị, thay vì đếm ký tự bằng mắt.

### Một chiều chuyển đổi và tác động khi xóa field

Trong nhiều triển khai Redis, khi Hash được chuyển từ cấu trúc gọn sang `hashtable`, xóa bớt các field bằng `HDEL` **không tự động chuyển trở lại `listpack`**. Vì vậy một Hash chỉ còn rất ít trường vẫn có thể dùng nhiều bộ nhớ hơn một Hash mới được tạo với cùng nội dung.

```redis
HDEL lab:hash:wide description
HLEN lab:hash:wide
OBJECT ENCODING lab:hash:wide
```

Đổi cấu hình ngưỡng cũng không bảo đảm mã hóa của mọi Hash hiện có được xây dựng lại ngay. Khi cần đánh giá tiết kiệm bộ nhớ, đo trên **dữ liệu thực, phiên bản thực và trạng thái sau cả quá trình cập nhật**, thay vì chỉ tính từ số field cuối cùng.

Việc xây dựng lại một Hash để đổi cách mã hóa có thể liên quan tới giá trị, TTL, tính đồng thời và thời điểm chuyển đổi. Không thực hiện thao tác tái tạo toàn bộ trên môi trường đang phục vụ lưu lượng chỉ nhằm tiết kiệm vài byte khi chưa có số liệu chứng minh.

## 6. Kích thước tên field và value ảnh hưởng thế nào?

**Tên field cũng là dữ liệu được lưu.** Một thiết kế lặp tên rất dài trên hàng triệu Hash có thể tiêu tốn đáng kể bộ nhớ, dù mỗi giá trị chỉ một vài byte.

Giả sử ứng dụng có 1.000.000 hồ sơ:

| Cách đặt field | Ví dụ | Nhận xét |
| --- | --- | --- |
| Tên ngắn, rõ nghĩa | `name`, `age`, `city` | Ít byte; dễ đọc và duy trì. |
| Tên dài không cần thiết | `customer_primary_display_name` | Lặp nhiều lần qua các Hash và có thể làm vượt ngưỡng. |
| Mã rút gọn quá mức | `n`, `a`, `c` | Tiết kiệm thêm byte nhưng giảm khả năng đọc và gây khó khăn khi thay đổi schema. |
| Value lớn | `description` chứa tài liệu nhiều KB | Có thể phá lợi ích lưu gọn; tăng băng thông khi đọc toàn Hash. |

Với **10 field**, tên trung bình **12 byte** và value trung bình **30 byte**, riêng dữ liệu thô ước tính:

```text
10 x (12 + 30) = 420 byte/Hash
1.000.000 Hash x 420 byte = 420.000.000 byte payload thô
```

Đó **chưa phải bộ nhớ Redis thực dùng**. Còn có tên khóa, cấu trúc Redis object, metadata listpack/dict, cấp phát bộ nhớ, bảng băm, TTL (nếu có), và phần bộ nhớ cho vận hành server. Ngược lại, một số giá trị số có thể được mã hóa gọn hơn chuỗi byte ban đầu. Chỉ dùng phép tính thô để ước lượng xu hướng, không dùng làm số định cỡ sản xuất.

### `HSTRLEN` đo value, không đo tên field

```redis
HSET lab:hash:length text "Viet Nam" greeting "Xin chào"
HSTRLEN lab:hash:length text
HSTRLEN lab:hash:length greeting
HSTRLEN lab:hash:length missing
```

`HSTRLEN key field` trả **số byte của value** thuộc field đã cho; nếu field/khóa không tồn tại thì trả `0`. Nó **không** trả độ dài tên field và cũng không đếm số ký tự Unicode theo cách người dùng nhìn thấy. Ví dụ `"Xin chào"` bằng UTF-8 có số byte lớn hơn số ký tự do dấu tiếng Việt.

Tên field lớn cần được đo từ dữ liệu tạo key/client theo đơn vị byte (chẳng hạn byte UTF-8), vì `HSTRLEN` không hỗ trợ tính độ dài tên field.

### Field chứa số và bộ đếm

```redis
HSET lab:hash:counters views 100 likes 2
HINCRBY lab:hash:counters views 1
HINCRBY lab:hash:counters likes 5
```

Redis Hash có thể lưu giá trị thể hiện số nguyên để dùng với `HINCRBY`, nhưng đó vẫn là các giá trị của **field trong Hash**, không phải từng key Redis độc lập. Một số mã hóa gọn có thể lưu biểu diễn số nguyên tiết kiệm hơn; không suy luận tỷ lệ tiết kiệm chính xác nếu chưa đo.

## 7. Đo chi phí bộ nhớ bằng các lệnh Redis

### Bước 1: xác định phiên bản và cấu hình thực tế

Trên Redis thử nghiệm, với quyền phù hợp:

```redis
INFO server
CONFIG GET hash-max-listpack-entries
CONFIG GET hash-max-listpack-value
```

Điểm cần ghi nhận: phiên bản Redis, nhà cung cấp nếu có, giá trị của hai ngưỡng, và có tính năng ảnh hưởng tới cấu trúc Hash hay không. Nếu `CONFIG GET` bị từ chối, ghi rõ giới hạn quyền, không suy đoán rằng máy chủ dùng cấu hình mặc định.

### Bước 2: tạo Hash nhỏ để có đường cơ sở

```redis
HSET lab:hash:small id "42" name "An" active "1"
TYPE lab:hash:small
HLEN lab:hash:small
OBJECT ENCODING lab:hash:small
MEMORY USAGE lab:hash:small SAMPLES 0
```

- `HLEN` là số field đang có.
- `OBJECT ENCODING` cho biết dạng lưu trữ nội bộ của chính khóa đó.
- `MEMORY USAGE key` trả **ước tính byte bộ nhớ Redis cấp phát** cho khóa cùng giá trị và overhead liên quan. Với cấu trúc gồm nhiều phần tử, `SAMPLES 0` yêu cầu lấy mẫu toàn bộ phần tử lồng nhau khi tính; việc quan sát có thể tốn thêm CPU.
- `MEMORY USAGE` trả `nil` nếu khóa không tồn tại; không thể dùng số đo đó thay cho tổng RSS của tiến trình hoặc dung lượng tối đa cần cấp phát.

Lệnh `MEMORY USAGE` có từ Redis 4.0. Nếu môi trường giới hạn quyền truy vấn bộ nhớ, ghi nhận hạn chế thay vì coi kết quả thiếu là 0 byte.

### Bước 3: thay đổi một yếu tố để xem mã hóa

```redis
HSET lab:hash:long id "42"
MEMORY USAGE lab:hash:long SAMPLES 0
OBJECT ENCODING lab:hash:long
HSET lab:hash:long description "This example deliberately stores a value longer than sixty-four bytes."
HSTRLEN lab:hash:long description
OBJECT ENCODING lab:hash:long
MEMORY USAGE lab:hash:long SAMPLES 0
```

Nếu thấy mã hóa đổi từ `listpack` thành `hashtable`, cần phân biệt hai nguyên nhân làm `MEMORY USAGE` tăng: **payload vừa dài hơn**, và **overhead của cấu trúc đã thay đổi**. Để so sánh công bằng, tạo một Hash khác có cùng nội dung nhưng khác lịch sử thay đổi, hoặc chạy nhiều mẫu dữ liệu và đo sau khi cả hai đạt trạng thái ổn định.

### Bước 4: xem chỉ số bộ nhớ toàn máy chủ

```redis
INFO memory
INFO keyspace
```

`INFO memory` có thể cho biết `used_memory`, `used_memory_rss`, `mem_fragmentation_ratio` và các chi tiết khác tùy phiên bản. `INFO keyspace` báo thống kê số khóa theo database. Hai nhóm số liệu này giúp xác định xu hướng ở cấp server, nhưng không tự cho biết một field cụ thể đang tiêu tốn bao nhiêu byte.

| Phép đo | Phạm vi | Không nên diễn giải thành |
| --- | --- | --- |
| `HLEN key` | Số field trong một Hash. | Số byte của Hash. |
| `HSTRLEN key field` | Số byte **giá trị field**. | Tổng byte cả field + value + overhead. |
| `OBJECT ENCODING key` | Tên mã hóa đang được Redis sử dụng. | Cam kết mã hóa sẽ không thay đổi. |
| `MEMORY USAGE key` | Bộ nhớ ước tính của khóa và giá trị trong Redis. | Toàn bộ RAM vật lý/chi phí persistence của riêng key. |
| `INFO memory` | Thống kê bộ nhớ máy chủ. | Chi phí chính xác của một Hash riêng lẻ. |

**Gợi ý đo lường:** so sánh nhiều Hash có cùng trường và cùng giá trị, chỉ thay đổi chiều dài field hoặc số lượng field; ghi lại phiên bản và mã hóa, rồi tính chênh lệch bộ nhớ trên mỗi đối tượng. Kết quả cần lấy ở nhiều quy mô, vì overhead bảng băm, allocator và rehash có thể tạo các bước nhảy thay vì tăng tuyến tính đều.

## 8. Một Hash lớn hay nhiều String riêng biệt?

Hai cách biểu diễn một hồ sơ:

```text
Phương án A: một Redis Hash
  key = user:42
  fields = name, age, city, status

Phương án B: nhiều Redis String
  user:42:name
  user:42:age
  user:42:city
  user:42:status
```

Một Hash nhỏ có thể tiết kiệm bộ nhớ do **chỉ cần một Redis key** và chia sẻ phần metadata ở cấp key; đồng thời giảm số lệnh phải gửi khi ghi/đọc nhiều field cùng lúc (`HSET` nhiều cặp, `HMGET`). Tuy nhiên, phương án B cho phép đặt TTL và quản lý quyền/định tuyến theo từng key linh hoạt hơn trong một số bài toán.

| Yêu cầu | Một Hash | Nhiều String |
| --- | --- | --- |
| Nhiều thuộc tính nhỏ, cùng vòng đời | Thường có lợi. | Nhiều tên khóa và metadata hơn. |
| Đọc một vài thuộc tính | `HGET`/`HMGET`. | `GET`/`MGET`, cần xem giới hạn hash slot nếu dùng Cluster. |
| Đọc toàn bộ đối tượng | `HGETALL` phù hợp với Hash vừa/nhỏ. | Cần lấy nhiều key, có thể phức tạp hơn. |
| TTL của toàn đối tượng | `EXPIRE user:42 ...`. | Đặt TTL cho từng key. |
| TTL khác nhau cho từng field | Phụ thuộc tính năng Hash field expiration ở phiên bản triển khai; không mặc định có trong mọi Redis. | Các key riêng có thể có TTL riêng. |
| Trường rất lớn hoặc tăng không giới hạn | Có nguy cơ tăng bộ nhớ/độ trễ cho một key. | Có thể tách cấu trúc và giới hạn theo truy cập thực tế. |
| Phân bổ trên Cluster | Toàn Hash nằm trên slot của **một key**. | Các key có thể trải trên nhiều slot nếu thiết kế phù hợp. |

### TTL cấp khóa và TTL cấp field

Trên Redis truyền thống, `EXPIRE user:42 300` đặt TTL **cho cả Hash**, không cho một field cụ thể. Khi key hết hạn, tất cả field đều hết hiệu lực. Redis mới hơn có các lệnh hết hạn theo field (ví dụ `HEXPIRE` trên những phiên bản hỗ trợ), nhưng chức năng này và overhead đi kèm phải được kiểm tra ở **máy chủ đang dùng**; không nên mặc định là mọi deployment Redis 6/7 đều hỗ trợ.

Nếu cần TTL độc lập cho từng trường trên hệ thống cũ, cân nhắc tách thành những key riêng; nếu không, ứng dụng phải tự định nghĩa cách lưu và kiểm tra thời hạn của từng field, kèm cơ chế dọn dữ liệu, vốn phức tạp hơn.

### Hash lớn và truy cập nóng

Một Hash gồm hàng chục nghìn field có thể trở thành **big key**. Dù `HGET` chỉ lấy một field, một thao tác `HGETALL` sẽ tạo phản hồi lớn, tăng băng thông và thời gian xử lý. Nếu mọi hoạt động đều dồn về một key, key đó có thể thành **hot key**, gây chênh lệch tải giữa các node Redis Cluster.

Đừng gộp toàn bộ dữ liệu của một khách hàng, một tenant hoặc toàn ứng dụng vào một Hash khổng lồ chỉ để giảm overhead key. Nên chia theo thực thể hoặc nhóm truy cập thực tế, kiểm soát số field tối đa và dự kiến cách xử lý khi kích thước tăng.

## 9. Ảnh hưởng đến chi phí các lệnh Hash

| Lệnh | Công việc chính | Ghi chú hiệu năng |
| --- | --- | --- |
| `HGET key field` | Tìm và trả một field. | Với listpack có thể phải duyệt; với hashtable thường tra cứu trung bình gần `O(1)`. |
| `HSET key field value` | Thêm/sửa một field. | Có thể làm vùng gọn lớn lên hoặc kích hoạt chuyển mã hóa. |
| `HDEL key field [field ...]` | Xóa field được chỉ định. | Không giả định xóa xong Redis tự chuyển lại mã hóa gọn. |
| `HMGET key field [field ...]` | Đọc tập field đã biết. | Khối lượng công việc và phản hồi tăng theo số field được yêu cầu. |
| `HGETALL key` | Trả mọi cặp field–value. | Công việc và dữ liệu trả về tăng theo số field; thận trọng với big key. |
| `HLEN key` | Trả số field. | Không nói lên dung lượng bộ nhớ. |
| `HSCAN key cursor` | Quét dần field/value. | Cần xử lý cursor, lặp phần tử và dữ liệu biến động; không phải snapshot. |
| `HINCRBY key field n` | Tăng số nguyên ở field. | Phù hợp bộ đếm cùng nhóm; phải xét khả năng tăng tải lên một key. |

`HSCAN` giúp tránh đọc toàn bộ Hash quá lớn trong một phản hồi. Thông thường cần gọi tiếp với cursor trả về cho tới khi cursor bằng `0`; `COUNT` chỉ là gợi ý. Với Hash mã hóa gọn, lần gọi đầu có thể trả nhiều hoặc toàn bộ phần tử dù đã truyền `COUNT`, vì thuật toán quét có những tối ưu theo mã hóa. Vì vậy vẫn cần giới hạn kích thước Hash ở mức thiết kế.

```redis
HSCAN user:42 0 COUNT 10
HMGET user:42 name age
```

Để chẩn đoán sản xuất, đo độ trễ ở phân vị cao, kích thước phản hồi, số field và tải Redis. Không rút kết luận chỉ từ việc `HGET` được mô tả là nhanh ở mức độ phức tạp trung bình.

## 10. Thiết kế Hash thực tế cho ứng dụng Java

Ví dụ dịch vụ Java lưu hồ sơ người dùng vào một Hash:

```text
Key:  profile:user:42
Fields:
  name   -> "An"
  city   -> "Ha Noi"
  level  -> "3"
```

Với Lettuce, ứng dụng có thể ghi nhiều field qua `HSET`, đọc theo nhu cầu và đặt TTL cho toàn khóa:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.Map;

public class HashMemoryExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String key = "lab:profile:user:42";

            redis.hset(key, Map.of(
                    "name", "An",
                    "city", "Ha Noi",
                    "level", "3"
            ));
            redis.expire(key, 300);

            String name = redis.hget(key, "name");
            Long fields = redis.hlen(key);
            System.out.println("name=" + name + ", fields=" + fields);
        } finally {
            client.shutdown();
        }
    }
}
```

Ví dụ sử dụng Java hiện đại và API Lettuce tương ứng; cần điều chỉnh phiên bản thư viện, cấu hình bảo mật/TLS, cách kết nối và chiến lược lỗi cho môi trường thực tế. Để đo byte sử dụng, có thể chạy `MEMORY USAGE lab:profile:user:42` bằng `redis-cli` trên cùng server nếu được cấp quyền, tránh gắn lệnh chẩn đoán này vào mọi request ứng dụng.

**Nguyên tắc thiết kế:**

1. Chọn một Hash cho các field thường được truy cập cùng nhau và có cùng vòng đời.
2. Dùng tên field ngắn gọn nhưng còn dễ hiểu; chú ý kích thước **byte** và encoding ở phía Java client.
3. Không lưu tài liệu rất lớn trong một field chỉ vì đối tượng logic có quan hệ với Hash; cân nhắc một key riêng cho dữ liệu có kích thước và tần suất truy cập khác hẳn.
4. Theo dõi `HLEN`, kích thước value, `MEMORY USAGE` và độ trễ với mẫu dữ liệu thực trước khi tối ưu ngưỡng.
5. Xác định TTL cho toàn bộ Hash hoặc từng field nếu máy chủ hỗ trợ; tránh làm mất hạn sống ngoài ý muốn.
6. Với Redis Cluster, một Hash là **một key và một hash slot**; không kỳ vọng field của cùng Hash được phân phối sang các node khác nhau.

## 11. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể xảy ra | Cách kiểm tra |
| --- | --- | --- |
| Hash chỉ có vài field nhưng `OBJECT ENCODING` là `hashtable`. | Trước đó đã vượt ngưỡng; giá trị/tên field dài; cấu hình hoặc phiên bản khác. | Xem lịch sử ghi nếu có, `CONFIG GET`, `HSTRLEN`, `OBJECT ENCODING`. |
| Thêm một field làm tăng bộ nhớ đột ngột. | Vượt ngưỡng số field hoặc byte, chuyển cấu trúc; hoặc cấp phát/bảng băm thay đổi. | Đo trước/sau bằng `MEMORY USAGE`, xem mã hóa. |
| `HDEL` nhiều field nhưng bộ nhớ giảm ít. | Mã hóa không tự chuyển về gọn; allocator giữ vùng nhớ; Hash còn overhead. | Kiểm tra `OBJECT ENCODING`, `MEMORY USAGE`, `INFO memory`. |
| `HSTRLEN` không bằng số ký tự Java hiển thị. | Đơn vị của Redis là byte, UTF-8 có nhiều byte cho một số ký tự. | So sánh byte UTF-8, không đếm ký tự hiển thị. |
| `MEMORY USAGE` không giống chênh lệch RSS. | RSS còn gồm allocator, phân mảnh và nhiều thành phần server. | Đối chiếu `INFO memory` và mẫu theo thời gian. |
| `HGETALL` gây độ trễ hoặc phản hồi rất lớn. | Hash có quá nhiều field/giá trị lớn. | Chỉ lấy field cần thiết bằng `HMGET`, cân nhắc phân chia key. |
| `CONFIG GET` hoặc `MEMORY USAGE` trả `NOPERM`. | ACL/dịch vụ giới hạn quyền chẩn đoán. | Dùng tài khoản giám sát được cấp phép, không nới quyền ứng dụng tùy tiện. |
| Một giá trị dài làm mất lợi ích gọn của cả Hash. | Ngưỡng xét từng field **hoặc** value. | Tách dữ liệu lớn, kiểm tra ngưỡng và đo lại với mẫu thực. |
| Dùng TTL trên Hash mà chỉ muốn xóa một field. | `EXPIRE` áp dụng cho cả key. | Xem khả năng field expiration trên phiên bản đang chạy hoặc tách key. |

## 12. Bài thực hành kiểm chứng mã hóa và bộ nhớ

Thực hiện trên **Redis thử nghiệm**, không dùng các key trùng dữ liệu có giá trị. Mục tiêu là quan sát, không cố đạt một số byte “chuẩn” cố định.

### Bài A: đo Hash nhỏ

```redis
HSET lab:exercise:small f1 "1" f2 "2" f3 "3"
HLEN lab:exercise:small
OBJECT ENCODING lab:exercise:small
MEMORY USAGE lab:exercise:small SAMPLES 0
```

Ghi nhận số field, tên mã hóa và số byte. Thử thêm các field ngắn bằng `HSET`; sau mỗi lần thêm, quan sát `HLEN` và `MEMORY USAGE`. Nếu không có quyền dùng `MEMORY USAGE`, có thể vẫn quan sát các lệnh được phép và ghi rõ giới hạn của bài thực hành.

### Bài B: thay đổi chiều dài value

```redis
HSET lab:exercise:wide f1 "1"
OBJECT ENCODING lab:exercise:wide
HSET lab:exercise:wide description "This example deliberately stores a value longer than sixty-four bytes."
HSTRLEN lab:exercise:wide description
OBJECT ENCODING lab:exercise:wide
MEMORY USAGE lab:exercise:wide SAMPLES 0
```

Đối chiếu độ dài value với `hash-max-listpack-value` của server. Vì sao có thể chỉ thêm một field mà mã hóa lại thay đổi? Nếu ngưỡng thực tế khác 64 byte, điều chỉnh dữ liệu thử nghiệm theo kết quả cấu hình thay vì cho rằng ví dụ luôn phải chuyển mã hóa.

### Bài C: xóa field và xem mã hóa có đổi lại không

```redis
HDEL lab:exercise:wide description
HLEN lab:exercise:wide
OBJECT ENCODING lab:exercise:wide
MEMORY USAGE lab:exercise:wide SAMPLES 0
```

So sánh với Hash mới chỉ chứa `f1 = 1`. Từ kết quả, giải thích vì sao **hai Hash có cùng nội dung logic vẫn có thể khác chi phí bộ nhớ** nếu lịch sử cập nhật dẫn tới cấu trúc nội bộ khác nhau.

### Bài D: đưa ra quyết định thiết kế

Một dịch vụ Java cần lưu 1 triệu đối tượng, mỗi đối tượng có 8 trường ngắn và một trường `description` dài 2 KB. Hãy đề xuất ít nhất hai phương án:

- Giữ mọi field trong cùng Hash.
- Đặt các field nhỏ vào Hash và lưu `description` dưới key riêng.

So sánh số key, khả năng duy trì mã hóa gọn, TTL, số lệnh cần đọc, độ trễ khi tải toàn bộ đối tượng và cách phân phối dữ liệu nếu chạy Cluster. Không kết luận phương án nào tiết kiệm bộ nhớ hơn tuyệt đối khi chưa đo trên workload thực.

### Câu hỏi tự đánh giá

1. Vì sao `TYPE key` vẫn trả `hash` khi `OBJECT ENCODING key` đổi từ `listpack` thành `hashtable`?
2. Hai ngưỡng `hash-max-listpack-entries` và `hash-max-listpack-value` khác nhau ở điều gì?
3. Một value có 30 ký tự Unicode có luôn chiếm 30 byte không?
4. `HSTRLEN` có đo số byte của tên field không?
5. Vì sao xóa field có thể không làm mã hóa quay về `listpack`?
6. `HLEN` và `MEMORY USAGE` trả lời những câu hỏi khác nhau thế nào?
7. Vì sao một Hash rất lớn có thể gây vấn đề khi dùng `HGETALL` hoặc trong Redis Cluster?
8. Nếu cần TTL khác nhau cho từng thuộc tính, cần kiểm tra gì trước khi chọn một Hash?
9. Vì sao không thể dùng một công thức overhead cố định cho mọi phiên bản Redis và mọi giá trị Hash?

## 13. Kết luận

Redis Hash là một kiểu dữ liệu ở tầng lệnh, còn cách lưu bên trong phụ thuộc **số field, số byte của field/value, cấu hình và phiên bản server**. Mã hóa gọn như `listpack` giúp giảm overhead với nhiều đối tượng nhỏ; `hashtable` thuận lợi cho tra cứu/cập nhật ở quy mô lớn hơn nhưng thường dùng nhiều bộ nhớ phụ trợ.

Đối với thiết kế hệ thống và ứng dụng Java, nên chọn kích thước Hash theo cách dữ liệu được truy cập và hết hạn, rồi đo bằng `OBJECT ENCODING`, `HLEN`, `HSTRLEN`, `MEMORY USAGE` và số liệu bộ nhớ toàn server. Cần kiểm tra cả **lịch sử phát triển của Hash**, khả năng truy cập đồng thời, big key và giới hạn phân phối theo hash slot, thay vì tối ưu chỉ theo số trường nhìn thấy.
