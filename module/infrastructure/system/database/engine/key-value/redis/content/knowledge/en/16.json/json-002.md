# Lựa chọn tài liệu JSON, Hash hoặc chuỗi JSON trong Redis

## 1. Ba cách lưu một đối tượng: giống nhau về dữ liệu, khác nhau về khả năng thao tác

Redis là hệ thống khóa–giá trị có nhiều kiểu dữ liệu như String, Hash, Set, Sorted Set và Streams. Một đối tượng nghiệp vụ trong ứng dụng Java, chẳng hạn hồ sơ người dùng, có thể được lưu trong Redis theo ít nhất ba cách:

1. **Tài liệu JSON được Redis xử lý theo cấu trúc:** sử dụng các lệnh `JSON.SET`, `JSON.GET` và những lệnh liên quan khi máy chủ có **khả năng JSON** (thường được cung cấp bởi RedisJSON/Redis Stack hoặc bản phân phối Redis hỗ trợ JSON).
2. **Redis Hash:** một key chứa các cặp **field–value**; dùng `HSET`, `HGET`, `HMGET`, `HINCRBY` và những lệnh Hash phổ biến.
3. **Redis String chứa văn bản JSON:** ứng dụng tự tuần tự hóa đối tượng thành một chuỗi JSON rồi lưu bằng `SET`, đọc bằng `GET`; Redis không tự hiểu cấu trúc JSON bên trong String đó.

Ví dụ cùng một đối tượng:

```json
{
  "id": 42,
  "name": "An",
  "active": true,
  "stats": {
    "views": 10,
    "likes": 2
  },
  "tags": ["new", "vip"]
}
```

Với **JSON document**, đây là cây giá trị có Boolean, Number, Object và Array. Với **Hash**, cần quyết định cách biểu diễn `stats` và `tags` thành các chuỗi field/value. Với **String JSON**, ứng dụng lưu toàn bộ nội dung dưới dạng một blob văn bản, rồi tự parse khi cần thao tác.

**Không có một lựa chọn luôn tốt nhất về hiệu năng hoặc bộ nhớ.** Quyết định phụ thuộc vào cấu trúc đối tượng, kiểu truy vấn, tần suất cập nhật từng phần, nhu cầu tìm kiếm, TTL, khả năng của Redis server, chi phí vận hành và Java client.

**Mục tiêu học tập**

- Hiểu khác biệt giữa Redis có hỗ trợ JSON document và Redis chỉ có String/Hash.
- So sánh tính biểu đạt kiểu dữ liệu, thao tác từng trường, đồng thời, băng thông và bộ nhớ.
- Biết lựa chọn kiểu lưu cho cache đối tượng, cấu hình, session, hồ sơ hoặc dữ liệu lồng nhau.
- Thực hành các lệnh `JSON.*`, `H*` và `GET`/`SET` trong đúng điều kiện hỗ trợ.
- Phân biệt TTL cấp key, thao tác ghi nguyên tử và chuỗi đọc–sửa–ghi có thể gây lost update.
- Thiết kế quy trình đo và chuyển đổi mô hình dữ liệu trong ứng dụng Java.

## 2. Bước đầu tiên: xác định server Redis có hỗ trợ JSON hay không

Redis String và Hash là kiểu dữ liệu phổ biến của Redis. Ngược lại, **các lệnh `JSON.*` không mặc nhiên có trên mọi Redis server hoặc mọi phiên bản**. Khả năng JSON có thể đến từ RedisJSON, Redis Stack hoặc một bản phân phối tích hợp tính năng JSON. Các dịch vụ được quản lý cũng có thể giới hạn phiên bản, module và quyền gọi lệnh.

Để kiểm tra trên một endpoint được phép sử dụng:

```redis
INFO server
COMMAND INFO JSON.SET JSON.GET JSON.NUMINCRBY
```

Nếu có quyền, có thể kiểm tra thêm:

```redis
MODULE LIST
```

**Cách hiểu kết quả:**

- `COMMAND INFO JSON.SET` có thông tin về lệnh: server đã đăng ký lệnh; vẫn cần xem ACL và các tính năng cụ thể.
- Trả `nil` hoặc lệnh không tồn tại: không nên gửi `JSON.SET` rồi kỳ vọng Redis tự chuyển sang String.
- `MODULE LIST` chỉ phản ánh những module được liệt kê theo cách triển khai; **không nên dùng một kết quả trống làm bằng chứng duy nhất rằng mọi triển khai đều không có JSON**.
- Kết nối Redis client dùng được `GET`/`HGET` **không có nghĩa** client hoặc server chắc chắn hỗ trợ các lệnh JSON.

Nếu hạ tầng **không hỗ trợ `JSON.*`**, hai lựa chọn thực tế vẫn là Hash hoặc String chứa JSON. Nếu yêu cầu truy vấn cây JSON bằng lệnh Redis và cập nhật các đường dẫn lồng nhau, cần xem xét triển khai có hỗ trợ JSON, đồng thời kiểm tra chi phí bản quyền, tương thích và vận hành phù hợp với tổ chức.

## 3. Cách A: tài liệu JSON được lưu và thao tác theo cấu trúc

Khi server hỗ trợ JSON, một key có thể chứa đối tượng/array/giá trị JSON mà Redis hiểu được cấu trúc bên trong. Những đường dẫn JSON cho phép thao tác mà không cần ứng dụng kéo toàn bộ tài liệu về mỗi lần.

### Tạo tài liệu

Ví dụ trên Redis có `JSON.SET`:

```redis
JSON.SET lab:profile:json:42 $ '{"id":42,"name":"An","active":true,"stats":{"views":10,"likes":2},"tags":["new","vip"]}'
JSON.GET lab:profile:json:42
JSON.TYPE lab:profile:json:42 $
```

`$` là **đường dẫn JSONPath biểu thị gốc của tài liệu** trong các lệnh RedisJSON hiện đại. `JSON.SET` yêu cầu tham số value là **văn bản JSON hợp lệ**, vì vậy `true` là Boolean, `42` là Number, còn `"An"` phải có dấu nháy JSON bên trong chuỗi được gửi đến server.

Trong trình bao `redis-cli` hoặc terminal, dấu nháy đơn bên ngoài ví dụ dùng để giữ nguyên nội dung JSON khi truyền tới Redis. Cách escape tham số trong PowerShell, Java hoặc các shell khác có thể khác; không đưa nguyên dấu nháy của một shell vào Java client mà không kiểm tra cách encode.

### Đọc một phần tài liệu

```redis
JSON.GET lab:profile:json:42 '$.name'
JSON.GET lab:profile:json:42 '$.stats.views'
JSON.GET lab:profile:json:42 '$.tags'
```

Với cú pháp **JSONPath** có tiền tố `$`, nhiều lệnh RedisJSON trả dữ liệu theo dạng **mảng các kết quả khớp đường dẫn**. Chẳng hạn `JSON.GET key '$.name'` có thể trả văn bản JSON là `["An"]`, chứ không đơn giản là `An`. Cú pháp đường dẫn truyền thống (legacy path) có thể trả hình dạng kết quả khác. Java client phải giải mã kết quả theo **cú pháp đường dẫn và phiên bản server**, không giả định luôn là một scalar.

### Cập nhật từng phần

```redis
JSON.SET lab:profile:json:42 '$.name' '"Binh"'
JSON.NUMINCRBY lab:profile:json:42 '$.stats.views' 1
JSON.ARRAPPEND lab:profile:json:42 '$.tags' '"premium"'
JSON.GET lab:profile:json:42 '$.stats'
JSON.GET lab:profile:json:42 '$.tags'
```

- `JSON.SET` sửa giá trị tại đường dẫn; chỉ định JSON string phải truyền thêm dấu nháy bên trong `'"Binh"'`.
- `JSON.NUMINCRBY` tăng giá trị số hiện có tại đường dẫn phù hợp; không phải phép cộng vào chuỗi văn bản.
- `JSON.ARRAPPEND` thêm phần tử vào một array, không yêu cầu ứng dụng nhận rồi gửi lại toàn bộ document.
- Các lệnh tác động trực tiếp trên Redis được thực thi như một đơn vị tại server cho thao tác tương ứng. Nhưng một **chuỗi nhiều lệnh** vẫn có thể bị thao tác của client khác xen giữa.

Đừng suy luận rằng thao tác một đường dẫn luôn có thời gian hoặc bộ nhớ hằng số: Redis phải định vị đường dẫn, kiểm tra kiểu và có thể cần cấp phát hay cập nhật phần cấu trúc nội bộ. Cây rất lớn, đường dẫn khớp nhiều node hoặc chỉnh sửa array khổng lồ vẫn có thể đắt.

### Ưu điểm và giới hạn của JSON document

**Phù hợp khi** dữ liệu có Object/Array lồng nhau; ứng dụng phải cập nhật vài nhánh nhưng muốn giữ ngữ nghĩa JSON (Number, Boolean, null, Array); nhiều thành phần ứng dụng dùng chung cấu trúc tài liệu.

**Cần cân nhắc khi** chỉ có vài trường phẳng; server không hỗ trợ JSON; key có document quá lớn; yêu cầu bộ nhớ rất chặt; các query cần index nhưng hệ thống chưa có Redis Query Engine/RediSearch. **Lưu JSON document không tự động tạo index cho mọi field**.

## 4. Cách B: Redis Hash cho thuộc tính phẳng và thao tác theo field

Hash lưu nhiều cặp field–value dưới một Redis key:

```redis
HSET lab:profile:hash:42 id "42" name "An" active "true" views "10" likes "2"
HGET lab:profile:hash:42 name
HMGET lab:profile:hash:42 name views
HGETALL lab:profile:hash:42
```

Hash có lợi khi đối tượng gồm một số trường phẳng thường được cập nhật độc lập. Nếu chỉ cần lấy tên và lượt xem, `HMGET` tránh kéo về các trường không liên quan. Với Redis hỗ trợ mã hóa Hash gọn như `listpack`, các Hash có ít field/value ngắn có thể sử dụng bộ nhớ rất tiết kiệm.

### Hash lưu chuỗi field/value, không giữ ngữ nghĩa JSON đầy đủ

Ví dụ `active "true"` là **chuỗi byte**, không phải Boolean JSON thực. Tương tự, `id "42"` ở Hash là dữ liệu chuỗi, dù ứng dụng có thể parse thành số. Các lệnh số học như `HINCRBY` kiểm tra và xử lý biểu diễn số nguyên khi chạy, nhưng bản thân field không được gắn schema kiểu JSON.

```redis
HINCRBY lab:profile:hash:42 views 1
HGET lab:profile:hash:42 views
HSET lab:profile:hash:42 active "false"
```

Nếu cần lưu thuộc tính lồng nhau hoặc array trong Hash, có hai hướng thường gặp:

1. **Flatten:** đặt field `stats.views`, `stats.likes` và `tags` theo quy ước riêng.
2. **Nhúng JSON trong field:** ví dụ `HSET key stats '{"views":10,"likes":2}'`, tức field `stats` là một blob chuỗi JSON.

Cả hai **không biến Hash thành RedisJSON**. `HGET` không hiểu JSONPath; `HINCRBY key stats.views 1` chỉ làm việc nếu `stats.views` là một field riêng biểu diễn số nguyên. Nếu toàn bộ `stats` nằm trong một field JSON, muốn cập nhật `views` bên trong phải parse/serialize field đó và kiểm soát truy cập đồng thời.

### Một field có thể lớn đến đâu?

Redis không mặc định bắt Hash phải có mọi field ngắn; nhưng field/value rất dài có thể khiến Hash chuyển mã hóa nội bộ từ dạng gọn sang `hashtable`, tăng overhead. Cấu hình điển hình để xem xét trên Redis có hỗ trợ:

```redis
CONFIG GET hash-max-listpack-entries
CONFIG GET hash-max-listpack-value
OBJECT ENCODING lab:profile:hash:42
MEMORY USAGE lab:profile:hash:42
```

Ngưỡng cụ thể phụ thuộc phiên bản và cấu hình; không lấy một giá trị mặc định ở môi trường khác làm bảo đảm. Tách hay gộp field phải dựa vào mẫu dữ liệu thật và cách ứng dụng truy cập, không chỉ số field.

## 5. Cách C: String chứa JSON do ứng dụng tự serialize

Đây là cách đơn giản về hạ tầng: Redis chỉ nhìn thấy một **String** gồm các byte biểu diễn văn bản JSON. Java client tự quyết định schema và dùng thư viện như Jackson để đọc/ghi.

```redis
SET lab:profile:string:42 '{"id":42,"name":"An","active":true,"stats":{"views":10,"likes":2},"tags":["new","vip"]}' EX 300
GET lab:profile:string:42
TYPE lab:profile:string:42
```

`TYPE` trả `string`. `GET` trả toàn bộ văn bản JSON; Redis **không tự parse** và không biết `stats.views` là số, `active` là Boolean hay `tags` là Array.

Vì không có cấu trúc JSON được server hiểu, lệnh:

```redis
HGET lab:profile:string:42 name
```

sẽ báo lỗi kiểu dữ liệu `WRONGTYPE` trên key String đang tồn tại. `JSON.GET` cũng không phải công cụ mặc nhiên dùng được trên String chứa JSON; RedisJSON đòi một tài liệu mang định dạng JSON của nó, không tự coi String JSON tùy ý là JSON document.

### Ưu điểm

- Hoạt động với Redis hỗ trợ String thông thường, không cần triển khai tính năng JSON riêng.
- Phù hợp với **cache một đối tượng** thường đọc/ghi nguyên khối.
- Dễ dùng với Java ObjectMapper, version hóa schema trong mã nguồn và tái sử dụng DTO.
- Tài liệu nhỏ có thể tiết kiệm chi phí cấu trúc bên trong Redis so với mô hình nhiều metadata, nhưng không nên khẳng định luôn dùng ít RAM nhất khi chưa đo.
- Có thể đặt giá trị và TTL trong **cùng lệnh** `SET ... EX/PX`.

### Giới hạn

- Muốn sửa một trường, ứng dụng thường phải `GET`, parse, thay đổi, serialize và `SET` lại **toàn bộ blob**.
- Băng thông cho cập nhật nhỏ có thể lớn; thay một số đếm 10 thành 11 vẫn phải gửi cả tài liệu.
- Khi hai request cùng đọc rồi ghi lại, có thể xảy ra **lost update**.
- Redis không tự tìm kiếm theo các field bên trong blob JSON bằng những lệnh String thông thường.

Không nên chọn String JSON chỉ vì DTO được định nghĩa dưới dạng JSON: nếu cập nhật từng trường là luồng nóng nhất, chi phí truyền/parse và tính đồng thời có thể lớn hơn lợi thế triển khai ban đầu.

## 6. So sánh trực tiếp ba mô hình

| Tiêu chí | JSON document (có JSON capability) | Hash | String chứa JSON |
| --- | --- | --- | --- |
| Hạ tầng | Cần server hỗ trợ lệnh JSON. | Redis với kiểu Hash. | Redis với kiểu String. |
| Cấu trúc lồng nhau | Object, Array và kiểu JSON thực. | Chủ yếu field–value phẳng; phải tự flatten/serialize. | Có thể biểu diễn JSON bất kỳ nhưng **ứng dụng** phải parse. |
| Đọc một field | `JSON.GET key path`. | `HGET key field`. | Thường `GET` toàn blob rồi parse. |
| Ghi một field | `JSON.SET` đường dẫn, `JSON.NUMINCRBY`, ... | `HSET`, `HINCRBY`, ... | Thường đọc–sửa–ghi cả String. |
| Mảng/đối tượng lồng nhau | Trực tiếp qua các lệnh JSON phù hợp. | Tự biểu diễn bằng field hoặc JSON phụ. | Có trong blob; server không biết cấu trúc. |
| Kiểu Number/Boolean/null | Theo JSON. | Giá trị field là chuỗi byte; cần quy ước. | Theo JSON sau khi Java parse. |
| Đọc toàn bộ đối tượng | `JSON.GET key`. | `HGETALL key` rồi dựng DTO. | `GET key`. |
| Tìm theo field ở nhiều key | Cần cấu hình index/search được hỗ trợ, không tự động. | Cần index/search hoặc mô hình tra cứu riêng. | Thường phải duy trì index ngoài blob. |
| Chi phí bộ nhớ | Có overhead cấu trúc JSON; phụ thuộc kích thước và dạng cây. | Hash nhỏ có thể rất gọn; ngưỡng mã hóa ảnh hưởng. | Blob thường đơn giản; kích thước JSON và metadata vẫn có chi phí. |
| TTL | TTL của **key**. | TTL của **key** theo cách thông thường. | TTL của **key**. |
| Đồng thời sửa cùng field | Một lệnh cập nhật đường dẫn nguyên tử; nhiều lệnh vẫn cần phối hợp. | Một lệnh `HSET`/`HINCRBY` nguyên tử. | `SET` nguyên tử, nhưng chuỗi GET→SET không nguyên tử. |
| Phù hợp điển hình | Đối tượng lồng nhau, cập nhật từng phần. | Thuộc tính phẳng, cập nhật field. | Cache nguyên đối tượng, đọc/ghi nguyên khối. |

**Câu hỏi cốt lõi không phải “JSON hay Hash nhanh hơn?” mà là “ứng dụng đọc và cập nhật theo đơn vị nào?”** Nếu truy vấn chủ yếu là hồ sơ đầy đủ, String JSON có thể hợp lý. Nếu chỉ thay các bộ đếm và cờ trạng thái riêng lẻ, Hash thường đơn giản hơn. Nếu phải thao tác các phần tử của mảng hoặc đường dẫn lồng nhau, JSON document có thể giảm nhiều mã ứng dụng.

## 7. Ba tình huống cập nhật: chỉ thay một giá trị, thêm phần tử và ghi lại toàn bộ

Giả sử hồ sơ `user:42` đang có `stats.views = 10`.

### JSON document: cập nhật đường dẫn số

```redis
JSON.NUMINCRBY lab:profile:json:42 '$.stats.views' 1
```

Server hiểu đường dẫn đến phần tử số và tăng giá trị. Một lệnh thành công làm cập nhật này như một thao tác Redis đơn lẻ; không cần Java parse cả document. Nếu đường dẫn không tồn tại hoặc kiểu dữ liệu không phù hợp, phải xem phản hồi và ngữ nghĩa của lệnh trên server.

### Hash: cập nhật một field số nguyên

```redis
HINCRBY lab:profile:hash:42 views 1
```

Tương tự, Redis tự xử lý tăng giá trị số nguyên nằm trong field, không cần một cặp `HGET` rồi `HSET`. Nếu cần tăng số thực, Redis có các lệnh phù hợp như `HINCRBYFLOAT`, nhưng phải cân nhắc quy tắc làm tròn và miền giá trị.

### String JSON: đọc–sửa–ghi dễ mất cập nhật

```text
Request A: GET profile -> views=10
Request B: GET profile -> views=10
Request A: đổi views=11, SET toàn bộ JSON
Request B: đổi views=11, SET toàn bộ JSON

Mong muốn: 12 lượt xem
Kết quả: 11 lượt xem (một cập nhật bị mất)
```

`SET` của từng request vẫn là một lệnh Redis nguyên tử, nhưng quy trình `GET -> sửa -> SET` gồm nhiều bước **không nguyên tử**. Nếu bắt buộc giữ String JSON và có sửa từng phần đồng thời, cần một cơ chế như `WATCH` + `MULTI/EXEC` với retry có giới hạn, hoặc Lua script được thiết kế/kiểm thử thích hợp.

Đối với đếm lượt xem có lưu lượng lớn, một lựa chọn khác là giữ bộ đếm trong một field Hash hoặc String số riêng, sau đó tổng hợp thành DTO khi trả về, thay vì luôn sửa blob JSON.

## 8. Tính nguyên tử và cập nhật đồng thời cần hiểu đúng

Redis bảo đảm mỗi lệnh đơn được xử lý như một đơn vị trên server, nhưng **không tự tạo giao dịch cho toàn bộ quy trình Java/SQL/Redis**.

| Tác vụ | Tình huống an toàn tương đối | Điều kiện cần chú ý |
| --- | --- | --- |
| `JSON.NUMINCRBY` trên một đường dẫn số | Nhiều client tăng cùng field qua một lệnh. | Kiểu dữ liệu/đường dẫn hợp lệ; không gộp với các bước ngoài Redis. |
| `HINCRBY` trên field số | Nhiều client tăng cùng field theo lệnh nguyên tử. | Xem khả năng tràn số và trạng thái khởi tạo field. |
| `HSET` sửa một field | Mỗi lần ghi một field không bị thực thi dở dang. | Hai client cùng sửa field vẫn có nguyên tắc giá trị cuối cùng được ghi. |
| `JSON.SET` sửa một đường dẫn | Một lệnh cập nhật tại Redis. | Nhiều client có thể ghi đè cùng đường dẫn; JSONPath khớp nhiều node cần được hiểu rõ. |
| `SET` ghi lại blob JSON | Một bản JSON mới được thay thế nguyên tử. | Read–modify–write trước đó có thể mất cập nhật. |
| `HSET` nhiều field trong một lệnh | Các field của một lệnh được ghi cùng nhau. | Không đảm bảo nhất quán với SQL hay một key khác. |

Nếu cập nhật phụ thuộc **phiên bản** của dữ liệu (`version`, `updatedAt`) hoặc nhiều key phải thay đổi nhất quán, một lệnh field đơn lẻ có thể chưa đủ. Hãy xác định rõ invariant trước khi chọn transaction, optimistic locking, script hay mô hình sự kiện.

### Hạn chế của các thao tác nhiều key

Trong Redis Cluster, mỗi key được ánh xạ tới một hash slot. Một tài liệu JSON, một Hash hay một String có thể được thao tác trên key riêng theo slot của nó. Khi dùng `MULTI/EXEC`, script hoặc lệnh nhiều key, cần kiểm tra ràng buộc các key phải thuộc slot phù hợp; không mặc nhiên một transaction có thể thay đổi tùy ý nhiều slot.

## 9. TTL và vòng đời đối tượng

Ba kiểu lưu đều cần xác định dữ liệu là cache tạm hay trạng thái có vòng đời dài hạn.

```redis
EXPIRE lab:profile:json:42 300
EXPIRE lab:profile:hash:42 300
TTL lab:profile:json:42
TTL lab:profile:hash:42
```

Đối với String JSON:

```redis
SET lab:profile:string:42 '{"id":42,"name":"An"}' EX 300
TTL lab:profile:string:42
```

**TTL thông thường gắn với toàn bộ key**, không gắn với từng thuộc tính `name`, `views` hoặc phần tử `tags`. Khi key hết hạn, toàn bộ tài liệu/Hash/String hết hiệu lực.

Đặc biệt:

- `SET key value` thông thường làm mất TTL cũ nếu ghi đè key; nếu muốn giữ hạn, Redis hỗ trợ `KEEPTTL` ở các phiên bản phù hợp hoặc ứng dụng chủ động đặt lại hạn.
- Các lệnh sửa field Hash như `HSET` thường giữ TTL đang có của **key**.
- Với các lệnh JSON, cần xác minh hành vi TTL trên **phiên bản tính năng JSON đang dùng**; không suy diễn từ thao tác String `SET` sang mọi lệnh JSON.
- Nếu mục tiêu là **sliding expiration**, cần logic gia hạn có chủ đích và không vượt quá deadline tuyệt đối; đừng cho rằng mỗi lượt đọc tự kéo dài TTL.
- Một số bản Redis mới có tính năng hết hạn theo field Hash; sự tồn tại/tương thích của tính năng này không làm `EXPIRE key` trở thành TTL cho từng field/JSON path trên mọi deployment.

Nếu đối tượng có trường `verificationCode` chỉ tồn tại 5 phút nhưng hồ sơ tồn tại 30 ngày, không nên đặt TTL 5 phút cho cả tài liệu. Cân nhắc lưu mã xác thực thành key riêng với TTL riêng, đồng thời đặt chính sách bảo mật và xóa dữ liệu nhạy cảm đúng yêu cầu.

## 10. Bộ nhớ: vì sao phải đo thay vì đoán?

Kích thước tệp JSON nhìn thấy từ Java **không bằng** bộ nhớ Redis cấp phát cho một document. Còn có metadata key, đối tượng nội bộ, bảng băm, cấu trúc cây JSON, overhead module và allocator.

### Một bộ so sánh hợp lý

Với ba key thử nghiệm chứa cùng thông tin logic, quan sát:

```redis
TYPE lab:profile:json:42
TYPE lab:profile:hash:42
TYPE lab:profile:string:42
MEMORY USAGE lab:profile:json:42
MEMORY USAGE lab:profile:hash:42
MEMORY USAGE lab:profile:string:42
STRLEN lab:profile:string:42
HLEN lab:profile:hash:42
OBJECT ENCODING lab:profile:hash:42
```

Nếu Redis không hỗ trợ JSON document, bỏ phần thử nghiệm JSON thay vì giả lập bằng String rồi gọi nó là JSON native. `MEMORY USAGE key` trả byte được Redis ước tính cho key và dữ liệu cùng overhead liên quan; không bằng toàn bộ RSS của tiến trình và không phản ánh đầy đủ băng thông, CPU parse hoặc bộ nhớ heap của Java.

### Những yếu tố ảnh hưởng tới kết quả

| Yếu tố | Tác động có thể có |
| --- | --- |
| Số field và độ dài tên | Hash lặp tên field và cấu trúc lưu; JSON document cũng có khóa thuộc tính, String JSON chứa nguyên tên trong văn bản. |
| Độ sâu của object/array | JSON document chịu overhead cấu trúc; String giữ blob; Hash cần flatten hoặc encode riêng. |
| Value dài | Có thể phá lợi ích mã hóa gọn của Hash; tăng payload phản hồi ở cả ba cách. |
| Mã hóa số | String JSON lưu dạng văn bản; Hash có biểu diễn/mã hóa phụ thuộc kiểu; JSON document lưu số theo cơ chế nội bộ. |
| Lịch sử cập nhật | Hash có thể chuyển mã hóa; phân mảnh/cấp phát khác nhau tùy thao tác. |
| Số key | Mỗi key có overhead; chia một hồ sơ thành quá nhiều key sẽ tăng chi phí. |
| TTL và index | Metadata expiration và index tìm kiếm nếu bật đều có chi phí riêng. |
| Dạng truy vấn | Đọc cả tài liệu hay vài trường làm thay đổi chi phí mạng và parse ở phía client. |

Đối với 100.000 hồ sơ, không lấy số byte của **một** key nhỏ rồi nhân 100.000 làm kết luận cuối. Hãy đo nhiều mẫu đại diện, sau đó đo tổng `used_memory`, độ trễ, băng thông và heap khi chạy workload gần thực tế.

## 11. Truy vấn theo field trên nhiều key: cần mô hình index riêng

Một câu hỏi khác với “đọc field `city` của key user:42” là: **“tìm tất cả user có city = Ha Noi”**.

- `JSON.GET user:42 '$.city'` chỉ đọc trên **một key** đã biết.
- `HGET user:42 city` cũng chỉ đọc một key đã biết.
- `GET user:42` lấy blob JSON, không có chức năng truy vấn tự động trên mọi key theo trường.

Nếu server có Redis Query Engine/RediSearch phù hợp, có thể tạo index cho JSON document hoặc Hash theo schema đã khai báo. Tuy nhiên **index không xuất hiện tự động khi gọi `JSON.SET` hoặc `HSET`**; phải xác nhận khả năng search, định nghĩa index, prefix, trường cần đánh chỉ số, bộ nhớ và chiến lược cập nhật.

Nếu môi trường không có search/index trong Redis, lựa chọn khác là duy trì thêm một chỉ mục phụ theo nghiệp vụ, ví dụ Set chứa user IDs theo thành phố, hoặc truy vấn nguồn dữ liệu chính (SQL/search service). Chỉ mục phụ phải có quy trình cập nhật và khôi phục nhất quán; **không** dùng `KEYS user:*` rồi `GET/HGET` từng key để lọc trên đường request production.

## 12. Chọn kiểu lưu theo truy vấn chủ đạo

### Trường hợp A — Cache DTO đọc/ghi nguyên khối

**Tình huống:** Java API lấy hồ sơ sản phẩm từ database, cache 5 phút; request chủ yếu lấy cả đối tượng, thỉnh thoảng invalidation toàn bộ.

**Khuyến nghị ban đầu:** **String chứa JSON** với `SET key json EX 300` có thể là lựa chọn đơn giản. Redis không cần biết cấu trúc nội bộ; ứng dụng dùng chung serializer với API. Nếu tài liệu khổng lồ hoặc tỷ lệ hit rất cao, cần đo băng thông và heap.

### Trường hợp B — Một nhóm trường phẳng, đọc/cập nhật độc lập

**Tình huống:** session nội bộ có `userId`, `status`, `lastSeen`, `requestCount`; server thường `HGET status` và `HINCRBY requestCount`.

**Khuyến nghị ban đầu:** **Hash**, vì phù hợp với cập nhật field phẳng, lệnh số nguyên trên server và khả năng lưu gọn các field nhỏ. Chú ý toàn bộ Hash cùng TTL key và quy ước giá trị số/Boolean bằng chuỗi.

### Trường hợp C — Đối tượng có nhiều nested object/array, cập nhật từng phần

**Tình huống:** giỏ hàng có array items, object địa chỉ, nhiều phần tử cần thêm/xóa mà không muốn client viết lại toàn bộ document.

**Khuyến nghị ban đầu:** **JSON document** nếu hạ tầng hỗ trợ và chi phí phù hợp. Các lệnh thao tác đường dẫn/mảng giúp giảm logic parse/rewrite ở Java. Cần đo chi phí cập nhật mảng lớn, kiểm thử điều kiện đồng thời và xác định index có thật sự cần thiết hay không.

### Trường hợp D — Bộ đếm/cờ có lưu lượng rất cao

**Tình huống:** hàng trăm request/giây chỉ tăng `views` của một sản phẩm.

**Khuyến nghị ban đầu:** cân nhắc **Hash với `HINCRBY`** hoặc **String số với `INCR`** nếu chỉ là một bộ đếm. Không bắt buộc đặt bộ đếm bên trong một JSON blob; nếu phải giữ đồng bộ giữa counter và document, thiết kế rõ độ trễ nhất quán hay cơ chế hợp nhất.

### Trường hợp E — Dữ liệu bền vững cần tìm kiếm phức tạp

**Tình huống:** cần lọc đa điều kiện, join, audit và transaction trên nhiều thực thể.

**Khuyến nghị:** Redis có thể làm cache/index bổ trợ, không mặc định thay database chính. Chọn mô hình của hệ thống nguồn làm cơ sở; xác định tính nhất quán, TTL, replication, persistence, khôi phục và cách rebuild cache/index khi có lỗi.

## 13. Java Lettuce: triển khai Hash và String JSON

Ví dụ dưới đây dùng Lettuce cho hai lựa chọn không cần module JSON, và Jackson để serialize dữ liệu. Các dependency Lettuce/Jackson phải được thêm đúng phiên bản vào dự án; ví dụ dành cho Redis thử nghiệm.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.List;
import java.util.Map;

public class RedisObjectStorageExample {
    public static void main(String[] args) throws Exception {
        ObjectMapper mapper = new ObjectMapper();
        RedisClient client = RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();

            // A. String JSON: ghi và đọc nguyên cả DTO.
            String jsonKey = "lab:profile:serialized:42";
            String jsonValue = mapper.writeValueAsString(Map.of(
                    "id", 42,
                    "name", "An",
                    "active", true,
                    "tags", List.of("new", "vip")
            ));
            redis.setex(jsonKey, 300, jsonValue);

            String rawJson = redis.get(jsonKey);
            if (rawJson != null) {
                JsonNode dto = mapper.readTree(rawJson);
                System.out.println("JSON name=" + dto.path("name").asText());
            }

            // B. Hash: thao tác từng field, value là chuỗi.
            String hashKey = "lab:profile:hash-java:42";
            redis.hset(hashKey, Map.of(
                    "id", "42",
                    "name", "An",
                    "active", "true",
                    "views", "10"
            ));
            redis.expire(hashKey, 300);
            Long newViews = redis.hincrby(hashKey, "views", 1);
            String name = redis.hget(hashKey, "name");

            System.out.println("Hash name=" + name + ", views=" + newViews);
        } finally {
            client.shutdown();
        }
    }
}
```

Điểm cần lưu ý:

- Ví dụ dùng `Map.of`/Java hiện đại và API Lettuce tương ứng; chỉnh theo phiên bản JDK và thư viện thực tế.
- **String JSON:** thao tác `setex` gắn TTL cùng ghi giá trị. `ObjectMapper` bảo toàn cấu trúc JSON theo kiểu dữ liệu Java khi tuần tự hóa.
- **Hash:** `hset` rồi `expire` là hai lệnh riêng; nếu tiến trình chết giữa hai lệnh, key có thể chưa được gắn TTL. Với yêu cầu bắt buộc, dùng quy trình khởi tạo/giao dịch/script phù hợp.
- `hincrby` phù hợp bộ đếm nguyên; `active` ở Hash chỉ là chuỗi `"true"`, phải được giải mã theo schema ứng dụng.
- Trên production, dùng cấu hình TLS, ACL, timeout, connection pool và chính sách retry; không tạo client kết nối mới cho mỗi HTTP request.

### Khi Java cần RedisJSON

Các Java client hoặc thư viện bổ trợ có thể cung cấp API cho `JSON.SET`, `JSON.GET` hoặc lệnh mở rộng. Không nên tự giả định mọi `RedisCommands` đều có phương thức `jsonSet` cùng chữ ký. Hãy kiểm tra thư viện/module, schema JSONPath và cách parse phản hồi; có thể dùng API hỗ trợ RedisJSON hoặc cơ chế gửi custom command được thư viện cho phép.

Thiết kế Java nên ẩn lựa chọn storage sau repository/service interface:

```java
public interface ProfileCache {
    String getName(long userId);
    void putProfile(long userId, String serializedJson, long ttlSeconds);
    void invalidate(long userId);
}
```

Interface trên chỉ là ví dụ về ranh giới thiết kế, không phải khẳng định cả ba backend triển khai hoàn toàn giống nhau. Khi dịch vụ cần tăng số đếm hoặc thêm array element, nên thiết kế method **theo nghiệp vụ**, để một bản triển khai Hash/JSON có thể dùng lệnh nguyên tử thích hợp; không ép mọi backend vào chiến lược `GET` rồi `SET`.

## 14. Chuyển đổi giữa ba mô hình mà không gây mất dữ liệu

Không nên chuyển kiểu dữ liệu của key đang được nhiều phiên bản ứng dụng cùng đọc mà không có kế hoạch. Một key Hash không thể đột ngột được `GET` như String; một key String không thể được `HGET`; một key JSON document cần lệnh JSON tương ứng.

Quy trình chuyển đổi nên có các bước:

1. **Kiểm kê cách truy cập:** những nơi đang `GET`, `HGET`, `JSON.GET`, cập nhật đồng thời và xử lý TTL.
2. **Định nghĩa schema đích:** kiểu giá trị, quy ước `null`, trường thiếu, số nguyên/số thực, tên field/path và kiểu array.
3. **Tạo namespace/version key mới:** ví dụ `profile:v2:user:42`, tránh ghi đè key kiểu cũ khi còn client sử dụng.
4. **Backfill có kiểm soát:** đọc dữ liệu cũ và chuyển đổi, giới hạn tốc độ, ghi nhận lỗi JSON không hợp lệ, field thiếu hoặc trùng logic.
5. **Duy trì cập nhật đúng:** tạm thời dual-write hoặc đổi đường ghi theo thứ tự an toàn; đo độ lệch dữ liệu giữa hai mô hình.
6. **Chuyển đường đọc:** thử nghiệm theo nhóm nhỏ, có fallback và cơ chế rollback.
7. **Kiểm tra TTL và memory:** key mới phải có chính sách hết hạn riêng; không để dữ liệu tạm trở thành vĩnh viễn.
8. **Dọn key cũ sau khi hết thời gian chuyển đổi:** chỉ xóa khi chắc các consumer cũ đã ngừng dùng và dữ liệu được xác minh.

Đặc biệt khi chuyển **Hash → JSON document**, một field `active="false"` phải được chuyển thành Boolean `false` nếu schema đích yêu cầu, không phải chuỗi `"false"`. Khi chuyển **String JSON → Hash**, một array `tags` không thể đưa nguyên vào Hash rồi giả định `HGET tags` trả một array kiểu Redis; phải thống nhất cách encode.

## 15. Vận hành: chẩn đoán lỗi và giới hạn

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `JSON.SET` báo `unknown command`. | Server không có khả năng JSON hoặc lệnh bị giới hạn. | Kiểm tra `COMMAND INFO JSON.SET`, bản phân phối và ACL. |
| `HGET` trên String chứa JSON báo `WRONGTYPE`. | Redis chỉ thấy kiểu String, không phải Hash. | Dùng `GET` rồi parse hoặc chuyển mô hình dữ liệu có kế hoạch. |
| `JSON.GET '$.name'` trả mảng thay vì chuỗi. | JSONPath trả tập kết quả khớp đường dẫn. | Parse theo cú pháp path và kiểu phản hồi của RedisJSON đang chạy. |
| `JSON.SET` với chuỗi tên người dùng thất bại. | Dữ liệu value không phải literal JSON hợp lệ. | Truyền JSON string có dấu nháy JSON, ví dụ `'"An"'`. |
| Hai request cùng sửa blob JSON làm mất một thay đổi. | Chuỗi `GET` → parse → `SET` không nguyên tử. | Chọn cập nhật field/JSONPath hoặc WATCH/script thích hợp. |
| Bộ đếm trong Hash không tăng. | Field không chứa chuỗi số nguyên hợp lệ. | Kiểm tra schema và `HINCRBY`, không dùng trực tiếp field JSON phức tạp. |
| Cache String JSON không tự hết hạn sau lần ghi lại. | `SET` thường xóa TTL cũ khi ghi đè. | Dùng `SET ... EX/PX` hoặc `KEEPTTL` khi thích hợp. |
| Hash không tự mất dù ứng dụng có gọi `HSET`. | `HSET` không tự tạo TTL key. | Kiểm tra `TTL`, chiến lược khởi tạo và lỗi giữa các lệnh. |
| Đổi từ Hash sang JSON document làm bộ nhớ tăng. | Overhead cấu trúc, hình dạng dữ liệu và phiên bản khác nhau. | Đo `MEMORY USAGE` trên dữ liệu đại diện, không giả định JSON luôn gọn. |
| Không tìm được tất cả key có field `city`. | Lệnh đọc theo key không phải công cụ search toàn keyspace. | Dùng index/search được hỗ trợ hoặc nguồn dữ liệu có chỉ mục. |
| Cluster có một key JSON rất nóng. | Tất cả dữ liệu của một key nằm trên một hash slot. | Chia theo thực thể/tenant khi phù hợp; cân bằng tải và ngữ nghĩa truy vấn. |
| Tái tạo DTO từ Hash ra sai kiểu. | Hash lưu chuỗi value, thiếu schema kiểu JSON. | Khai báo quy ước parse rõ ràng và kiểm thử các trường null/Boolean/number. |

### Đọc số liệu đo mà không tự tạo tải lớn

```redis
INFO memory
INFO commandstats
TTL lab:profile:string:42
MEMORY USAGE lab:profile:string:42
```

`INFO commandstats` là số liệu tổng hợp theo lệnh của server, không thay thế đo độ trễ một API Java thực tế. `MEMORY USAGE` trên vài key mẫu có ích để xác định xu hướng; tránh chạy chẩn đoán quy mô lớn hoặc quét tất cả key ngay trên production khi chưa đánh giá tải.

## 16. Bài thực hành lựa chọn mô hình

### Bài A — Cùng một hồ sơ lưu theo ba cách

1. Trên Redis có khả năng JSON, tạo `lab:profile:json:42` bằng `JSON.SET` và dùng `JSON.GET '$.stats.views'`.
2. Tạo `lab:profile:hash:42` bằng `HSET`, xem `HGET views` và tăng bằng `HINCRBY`.
3. Tạo `lab:profile:string:42` bằng `SET ... EX 300`, rồi `GET` và kiểm tra `TYPE`.
4. Ghi lại `MEMORY USAGE`, số byte truyền khi chỉ đọc `views`, số lệnh phải dùng và trạng thái TTL.
5. Nếu server không hỗ trợ JSON, ghi rõ **không thực hiện được phần 1**; không giả kết quả.

Giải thích vì sao một Hash chỉ lưu `views="10"` không hoàn toàn cùng schema với JSON document có `stats.views = 10`, và vì sao phép so sánh bộ nhớ phải tính đến cách biểu diễn thực tế.

### Bài B — Tình huống mất cập nhật

Giả sử hai request đọc một String JSON có `views=10`, cả hai cùng ghi `views=11`. Hãy vẽ timeline và đề xuất hai cách giải quyết:

- Dùng một trường số Hash với `HINCRBY`, hoặc đường dẫn số trong JSON document với `JSON.NUMINCRBY`.
- Nếu bắt buộc giữ String JSON, dùng optimistic locking như `WATCH`/`MULTI`/`EXEC` và retry có giới hạn.

Giải thích vì sao `SET` nguyên tử không đủ ngăn lost update.

### Bài C — Bộ nhớ và kích thước dữ liệu

Với 100.000 hồ sơ, mỗi hồ sơ có 8 trường phẳng ngắn và một array `recentPurchases` khoảng 50 phần tử:

- Nêu chiến lược lưu bằng JSON document, Hash hoặc String JSON.
- Chỉ ra trường nào có thể khiến Hash phải nhúng một blob JSON phụ.
- Đề xuất một bài đo với `MEMORY USAGE` và thời gian truy cập cho ba kiểu workload: đọc toàn bộ, cập nhật lượt xem, thêm một phần tử vào array.
- Giải thích vì sao tối ưu một tiêu chí (RAM) có thể làm xấu tiêu chí khác (CPU, băng thông, độ phức tạp ứng dụng).

### Bài D — Cache có TTL và migrate

Một dịch vụ chuyển cache profile từ String JSON sang Hash, trong lúc vẫn còn hai phiên bản ứng dụng chạy đồng thời. Hãy xây kế hoạch key version, backfill, TTL, dual-write, cutover, theo dõi tỷ lệ miss, rollback và xóa key cũ. Xác định rủi ro khi dùng cùng tên key và gọi `HSET` lên một key đang chứa String.

### Câu hỏi tự đánh giá

1. Redis String chứa JSON có tự hỗ trợ `JSON.GET` hoặc JSONPath không? Điều kiện nào phải thỏa để dùng `JSON.SET`?
2. Vì sao `active="true"` trong Hash không có cùng kiểu dữ liệu với Boolean `true` trong JSON document?
3. Khi nào `HINCRBY` là lựa chọn đơn giản hơn việc cập nhật một blob JSON?
4. Tại sao String JSON có thể phù hợp với cache DTO nhưng không phù hợp với bộ đếm cập nhật dày đặc?
5. `JSON.GET '$.name'` có thể trả hình dạng kết quả nào, và vì sao Java client phải chú ý JSONPath?
6. Ba mô hình có tự tạo index tìm kiếm theo field trên toàn bộ keyspace không?
7. Vì sao `SET` ghi đè String JSON cần được xem lại TTL?
8. Một tài liệu JSON hay Hash bị chia ra nhiều primary Redis Cluster theo field không?
9. Vì sao không thể kết luận JSON document luôn dùng ít RAM hơn Hash/chuỗi JSON?
10. Nếu phải chuyển kiểu lưu khi ứng dụng đang phục vụ, cần tránh rủi ro gì về key type, schema và cache consistency?

## 17. Kết luận

**JSON document** là lựa chọn đáng cân nhắc khi máy chủ Redis hỗ trợ JSON và ứng dụng có đối tượng lồng nhau cần thao tác từng phần. **Redis Hash** thường hợp với các thuộc tính phẳng, cập nhật độc lập, bộ đếm và các key nhỏ cần tối ưu bộ nhớ. **Redis String chứa JSON** đơn giản cho cache nguyên DTO, nhưng việc cập nhật từng field thường đòi đọc–sửa–ghi toàn bộ và cần bảo vệ đồng thời.

Không nên quyết định chỉ dựa vào tên cấu trúc dữ liệu. Hãy bắt đầu từ **truy vấn và cập nhật thực tế**, kiểm tra tính sẵn có của JSON/Query Engine, xác định TTL/key namespace, đồng thời đo bộ nhớ, chi phí mạng, CPU parse và độ trễ Java. Một mô hình tốt phải đáp ứng tính đúng đắn của nghiệp vụ trước, sau đó mới tối ưu hiệu năng và tài nguyên theo dữ liệu đại diện.
