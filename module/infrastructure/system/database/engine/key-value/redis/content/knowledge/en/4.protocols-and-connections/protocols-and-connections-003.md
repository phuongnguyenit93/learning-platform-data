# Lệnh, đối số, giá trị trả về và các nhóm lỗi

## 1. Vì sao phải hiểu cả lệnh lẫn phản hồi?

Redis là hệ thống dữ liệu khóa–giá trị dùng trong bộ nhớ, hỗ trợ String, Hash, List, Set, Sorted Set, Streams, TTL, lưu bền, replication và clustering. Khi ứng dụng Java gọi Redis để cache, tăng bộ đếm, đọc trạng thái phiên hoặc xử lý hàng đợi, nó không chỉ gửi tên lệnh: mỗi yêu cầu gồm **lệnh**, **các đối số theo thứ tự** và nhận về **một phản hồi có kiểu cụ thể hoặc một lỗi**.

Trong chương **Giao thức và kết nối**, mục tiêu là hiểu một lời gọi Redis ở cả ba góc độ:

1. **Ngữ nghĩa lệnh:** lệnh tác động đến dữ liệu nào, các đối số nào bắt buộc, tùy chọn nào làm thay đổi hành vi?
2. **Ngữ nghĩa phản hồi:** giá trị trả về là trạng thái thành công, dữ liệu, số lượng, tập kết quả hay giá trị không tồn tại? Đâu là kết quả hợp lệ mang giá trị 0 hoặc rỗng?
3. **Ngữ nghĩa lỗi:** lỗi do cú pháp, kiểu dữ liệu, quyền, trạng thái server, topology hay mạng? Lệnh có thể đã thực thi dù client nhận timeout không?

Nắm được ba góc độ này giúp tránh các lỗi phổ biến như coi số 0 là thao tác thất bại, nhầm khóa không tồn tại với chuỗi rỗng, retry lệnh **INCR** sau timeout làm tăng hai lần, hoặc hiểu **MOVED** như lỗi dữ liệu thay vì tín hiệu phải định tuyến sang node khác.

### Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc cú pháp một lệnh Redis và phân biệt key, value, option, số nguyên, thời gian, cursor, ID.
- Giải thích cách Redis dùng **RESP2/RESP3** để mã hóa yêu cầu và phản hồi, không nhầm cách hiển thị của redis-cli với dữ liệu trên đường truyền.
- Xác định các kiểu phản hồi thông dụng, nhất là **OK**, số nguyên, chuỗi, mảng/map, null và lỗi.
- Phân loại lỗi server với lỗi ở thư viện client/mạng; chọn hành động phù hợp và retry có giới hạn.
- Áp dụng kiến thức vào Redis client Java và xác minh hành vi bằng một bài lab không cần thay đổi cấu hình server.

## 2. Hình thức một lệnh Redis

Một lời gọi thường có dạng:

~~~text
COMMAND key [argument ...] [OPTION ...]
~~~

Tuy nhiên, cú pháp cụ thể **phụ thuộc từng lệnh**. Không phải mọi lệnh đều có key, không phải tất cả tùy chọn đều ở cuối, và không nên tự suy ra kiểu đối số chỉ vì chuỗi ký tự trông giống số hoặc tên khóa.

Ví dụ:

~~~text
SET cart:42 "pending" EX 300 NX
    |          |       |   |
    |          |       |   +-- Chỉ đặt nếu key chưa tồn tại
    |          |       +------ TTL 300 giây
    |          +-------------- Giá trị String cần lưu
    +------------------------- Key
~~~

Trong ví dụ này:

| Thành phần | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **SET** | Tên lệnh Redis | Tên lệnh và từ khóa tùy chọn thường không phân biệt chữ hoa/chữ thường |
| **cart:42** | Tên key | Key là chuỗi byte; tên **Cart:42** và **cart:42** là hai key khác nhau |
| **pending** | Giá trị String | Redis lưu byte, không tự hiểu đây là enum nghiệp vụ |
| **EX 300** | Đặt thời gian sống 300 giây | **PX** dùng mili giây; có thể có các tùy chọn khác tùy phiên bản |
| **NX** | Điều kiện chỉ ghi nếu key chưa tồn tại | Khi điều kiện không đạt, phản hồi có thể là null; đó là kết quả hợp lệ |

Một số mẫu cú pháp phổ biến khác:

~~~text
GET key
INCR key
HSET key field value [field value ...]
HGET key field
LPUSH key element [element ...]
SADD key member [member ...]
ZADD key score member [score member ...]
XADD key * field value [field value ...]
EXPIRE key seconds
SCAN cursor [MATCH pattern] [COUNT count]
~~~

Một lệnh có thể có **đối số biến độ dài**: chẳng hạn HSET nhận nhiều cặp field/value, XADD nhận nhiều cặp field/value, MGET nhận nhiều key. Trật tự từng cặp rất quan trọng. Các lệnh quản trị như **PING**, **INFO**, **CLIENT LIST** có hình thức khác các lệnh thao tác key.

### 2.1. Nhóm đối số cần đọc cho đúng

| Nhóm | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Key | **session:42**, **order:{42}:status** | Quy ước tên, phân biệt hoa/thường; trong Cluster cần xét hash slot |
| Field | **email** trong HGET profile:42 email | Field thuộc một Hash, không phải key độc lập |
| Member | Thành viên của Set/Sorted Set | Có thể thêm lại member đã tồn tại; số đếm trả về có thể bằng 0 |
| Value | **active**, JSON, binary payload | Redis không tự xác thực schema JSON hay kiểu đối tượng của ứng dụng |
| Số nguyên / thời lượng | **300** trong EXPIRE, **1** trong INCRBY | Phải đúng miền giá trị lệnh cho phép; có thể lỗi khi ngoài phạm vi |
| Số thực / score | **12.5** trong ZADD | Kiểu score của Sorted Set; cách trả lại có thể là biểu diễn chuỗi |
| Cursor / ID | **0** trong SCAN, **0-0** trong XREAD | Có ý nghĩa giao thức hoặc điều hướng, không phải offset mảng tùy ý |
| Option | **NX**, **XX**, **EX**, **COUNT**, **BLOCK** | Có thể loại trừ nhau; cú pháp và phiên bản Redis quyết định tổ hợp hợp lệ |

Các cấu trúc dữ liệu Redis có phạm vi và thao tác khác nhau. Ví dụ cùng một key **user:42** không thể vừa là Hash vừa là String tại cùng thời điểm. Gọi **HGET user:42 name** khi key đang chứa String gây **WRONGTYPE**.

### 2.2. Những nhầm lẫn khi viết lệnh trong terminal

Trong **redis-cli**, dấu cách thường dùng để phân tách đối số do shell/CLI diễn giải; dấu ngoặc kép giúp gửi chuỗi chứa dấu cách thành một đối số:

~~~bash
redis-cli -p 6379 SET greeting "Xin chao Redis"
redis-cli -p 6379 GET greeting
~~~

Đối số trên **không** thực sự được Redis server phân tách bằng dấu cách. Thư viện client sẽ mã hóa chúng thành phần tử của một yêu cầu RESP; dấu ngoặc kép trong ví dụ là quy tắc nhập lệnh ở terminal, không phải một phần của giá trị được lưu. Ký tự đặc biệt như dấu sao **\*** khi dùng XADD, dấu ngoặc nhọn trong hash tags hoặc khoảng trắng trong value cần được quote theo shell tương ứng.

Với dữ liệu nhị phân, không nên ép bytes thành chuỗi có encoding tùy ý; ứng dụng phải chọn codec/serializer rõ ràng. Redis xem key/value là dữ liệu byte, còn Java client thường cung cấp các hàm tiện ích để mã hóa String thành UTF-8.

### 2.3. Cách tra cứu cú pháp thay vì đoán

Redis cho phép khám phá metadata lệnh:

~~~bash
redis-cli -p 6379 COMMAND INFO SET
redis-cli -p 6379 COMMAND INFO HSET
redis-cli -p 6379 COMMAND COUNT
~~~

Với Redis có hỗ trợ **COMMAND DOCS** (chẳng hạn các phiên bản Redis 7.x), có thể hỏi thêm:

~~~bash
redis-cli -p 6379 COMMAND DOCS SET
~~~

Lệnh **COMMAND INFO** cung cấp metadata như số đối số, cờ và thông tin về key theo phiên bản. Không dùng arity của một lệnh làm toàn bộ tài liệu cú pháp: nhiều lệnh có tùy chọn và các ràng buộc ngữ nghĩa bổ sung. Khi chạy Redis ở nhiều phiên bản, xác nhận phiên bản server trước khi dùng tùy chọn mới.

## 3. Từ API đến RESP: một request thực sự gồm những gì?

Redis dùng **RESP (Redis Serialization Protocol)** để biểu diễn yêu cầu và phản hồi. Thông thường client kết nối qua TCP, có thể qua TLS hoặc Unix-domain socket tùy cấu hình. RESP có khung thông điệp tự mô tả; server không dựa vào ranh giới gói TCP để biết lệnh đã kết thúc.

Một request chuẩn thường là **mảng các chuỗi**, trong đó phần tử đầu là tên lệnh, phần tử sau là các đối số. Ví dụ ứng dụng gọi:

~~~text
SET cart:42 pending
~~~

Trên đường truyền theo RESP2, có thể hình dung yêu cầu dưới dạng sau (**\r\n** biểu thị hai byte CR và LF; không phải bốn ký tự được gõ nguyên văn):

~~~text
*3\r\n
$3\r\n
SET\r\n
$7\r\n
cart:42\r\n
$7\r\n
pending\r\n
~~~

Giải thích: **\*3** là mảng có ba phần tử; **\$3** là chuỗi 3 byte mang tên lệnh SET; **\$7** chỉ độ dài byte của cart:42 và pending. Giá trị được tách theo **độ dài byte**, nên một value có dấu cách hoặc xuống dòng vẫn có thể được mã hóa chính xác. Với ký tự Unicode, số byte không nhất thiết bằng số ký tự hiển thị.

Nếu SET thành công, phản hồi đơn giản là:

~~~text
+OK\r\n
~~~

Yêu cầu GET:

~~~text
*2\r\n
$3\r\n
GET\r\n
$7\r\n
cart:42\r\n
~~~

Nếu giá trị là pending, server có thể gửi phản hồi String:

~~~text
$7\r\n
pending\r\n
~~~

Nếu key không tồn tại, RESP2 biểu diễn **null bulk string** bằng:

~~~text
$-1\r\n
~~~

Điều quan trọng: phần hiển thị **(nil)** trong redis-cli là cách CLI diễn giải giá trị null. Trên dây truyền không có chuỗi chữ **(nil)** trong phản hồi GET vắng key.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng Java
    participant Codec as Redis client / RESP codec
    participant Redis as Redis server
    App->>Codec: get("cart:42")
    Codec->>Redis: RESP array [GET, cart:42]
    Redis-->>Codec: RESP bulk string hoặc null
    Codec-->>App: Java String hoặc null
~~~

### 3.1. Vì sao một request có thể được gửi thành nhiều lần đọc?

TCP là luồng byte, không bảo đảm một lần client gọi write tương ứng một lần server gọi read. Redis dùng chiều dài RESP để xác định khi nào đủ byte cho một lệnh, kể cả khi socket nhận thành nhiều gói hoặc nhiều lệnh bị gộp trong một gói. Với pipeline, client gửi nhiều request liên tiếp mà chưa đợi từng phản hồi; server trả kết quả **theo thứ tự lệnh trên cùng kết nối**. RESP không có request ID chung để ghép phản hồi: client phải quản lý thứ tự của các lệnh chờ.

Khi kết nối có thêm cơ chế push message (nhất là ở RESP3 hoặc các chế độ Pub/Sub), client cần dùng bộ giải mã/dispatcher tương thích để phân biệt thông điệp chủ động từ server với phản hồi của lệnh đã gửi.

## 4. RESP2 và RESP3: kiểu phản hồi khác nhau thế nào?

**RESP2** phổ biến vì đơn giản: Simple String, Error, Integer, Bulk String và Array là các kiểu cơ bản. **RESP3**, có từ Redis 6, bổ sung kiểu biểu diễn phong phú hơn như Null, Boolean, Double, Map, Set, Push và các kiểu khác. Nhiều lệnh có **cùng ngữ nghĩa** nhưng hình dạng dữ liệu trả về thay đổi theo protocol đang đàm phán.

| Ý nghĩa | RESP2 | RESP3 | Ví dụ ứng dụng |
| --- | --- | --- | --- |
| Simple String | **+** | **+** | **+OK**, **+PONG** |
| Chuỗi dữ liệu | Bulk String **\$** | Blob String **\$** | Kết quả GET |
| Số nguyên | **:** | **:** | INCR, DEL, EXISTS |
| Dãy phần tử | Array **\*** | Array **\*** | LRANGE, SCAN |
| Giá trị không có | Null Bulk **\$-1** hoặc Null Array **\*-1** tùy ngữ cảnh | Null **_** | GET key không tồn tại |
| Lỗi server | Simple Error **-** | Simple Error **-**, có thêm Blob Error **!** | WRONGTYPE, NOAUTH |
| Map | Thường dùng array theo quy ước của lệnh | Map **%** | HGETALL |
| Set | Thường dùng array | Set **~** | SMEMBERS |
| Boolean, số thực | Thường biểu diễn bằng số/chuỗi theo lệnh | Boolean **#**, Double **,** | Một số phản hồi lệnh/metadata |
| Thông báo đẩy | Dựa trên quy tắc riêng, chẳng hạn Pub/Sub | Push **>** | Pub/Sub, invalidation |

Ngoài các kiểu trên, RESP3 còn có Big Number, Verbatim String và Attribute. Không phải mọi lệnh đều dùng mọi kiểu; ứng dụng không nên tự giả định rằng cứ nâng protocol thì mọi chuỗi số đều trở thành Number hoặc mọi array đều trở thành Map.

Client có thể đàm phán dùng RESP3 bằng:

~~~bash
redis-cli -p 6379 HELLO 3
~~~

Lệnh **HELLO 3** áp dụng cho **chính kết nối hiện tại**. Nếu gửi mỗi lần trong một lần gọi redis-cli mới, lệnh tiếp theo qua tiến trình redis-cli mới không tự kế thừa protocol của kết nối cũ. Một số bản redis-cli hỗ trợ tham số **-3** để mở kết nối trực tiếp với RESP3:

~~~bash
redis-cli -3 -p 6379 HGETALL profile:42
~~~

Mã ứng dụng nên dùng client có hỗ trợ RESP3 rõ ràng, thay vì tự phân tích output dạng text do redis-cli in ra. **HGETALL** ở RESP2 có thể là mảng các phần tử field/value xen kẽ, trong khi ở RESP3 là Map; một client Java tốt sẽ đưa chúng về kiểu API có ý nghĩa.

## 5. Không được đánh đồng "thành công" với một giá trị trả về duy nhất

Redis trả lời theo **ngữ nghĩa của từng lệnh**, không phải mọi lần ghi đều trả Boolean true và mọi lần đọc đều trả String.

| Lệnh | Ví dụ | Kiểu/ý nghĩa phản hồi điển hình |
| --- | --- | --- |
| **PING** | PING | Simple String **PONG** |
| **SET** | SET k value | Simple String **OK** nếu ghi thành công; với tùy chọn điều kiện có thể trả null |
| **GET** | GET k | String chứa giá trị hoặc null nếu key không tồn tại |
| **INCR** | INCR counter | Integer: **giá trị mới** sau tăng |
| **HSET** | HSET h field value | Integer: **số field mới thêm**, không phải số field được cập nhật |
| **HGET** | HGET h field | String hoặc null nếu field/key không tồn tại |
| **LPUSH** | LPUSH queue item | Integer: **độ dài danh sách mới** |
| **LPOP** | LPOP queue | Một phần tử hoặc null khi danh sách/key rỗng |
| **SADD** | SADD tags redis | Integer: **số member mới thêm** |
| **SMEMBERS** | SMEMBERS tags | Collection thành viên, có thể rỗng |
| **ZADD** | ZADD ranks 10 alice | Integer: số member mới thêm theo mặc định |
| **ZSCORE** | ZSCORE ranks alice | Giá trị score hoặc null; score có thể được biểu diễn bằng chuỗi số ở giao thức/API |
| **XADD** | XADD stream * type created | ID của entry vừa tạo, dạng chuỗi |
| **XREAD** | XREAD COUNT 2 STREAMS stream 0-0 | Tập kết quả theo stream và entry, hoặc null nếu dùng BLOCK và hết hạn chờ |
| **DEL** | DEL k1 k2 | Integer: **số key thật sự bị xóa** |
| **EXISTS** | EXISTS k1 k2 | Integer: **số key tìm thấy**, không nhất thiết chỉ là 0/1 |
| **EXPIRE** | EXPIRE k 60 | Integer **1** nếu đặt TTL thành công, **0** nếu không áp dụng được |
| **TTL** | TTL k | Số giây còn lại, **-1** nếu có key nhưng không có TTL, **-2** nếu key không tồn tại |
| **SCAN** | SCAN 0 MATCH user:* | Kết quả gồm **cursor tiếp theo** và danh sách key của lượt quét |
| **XACK** | XACK stream group id | Integer: số entry được xác nhận xử lý thành công |

Kiểu Java/CLI hiển thị có thể khác cách biểu diễn nguyên bản trên giao thức. Cần đọc tài liệu và thử đúng phiên bản Redis lẫn thư viện client đang chạy.

### 5.1. Cùng trả 0 nhưng mang nhiều ý nghĩa

~~~bash
redis-cli -p 6379 DEL demo:missing
redis-cli -p 6379 EXISTS demo:missing
redis-cli -p 6379 EXPIRE demo:missing 60
~~~

Trong môi trường không có key demo:missing, cả ba đều trả Integer **0**. Lệnh đã được server xử lý bình thường:

- **DEL = 0:** không xóa được key nào vì key không có.
- **EXISTS = 0:** không tìm thấy key.
- **EXPIRE = 0:** không áp dụng được TTL vì key không tồn tại.

Như vậy **0 không phải một Redis error**. Tương tự, HSET trả 0 có thể chỉ là đã cập nhật field sẵn có.

### 5.2. Phân biệt null, chuỗi rỗng, collection rỗng và lỗi

~~~bash
redis-cli -p 6379 SET demo:empty ""
redis-cli -p 6379 GET demo:empty
redis-cli -p 6379 GET demo:missing
redis-cli -p 6379 LRANGE demo:missing 0 -1
redis-cli -p 6379 HGETALL demo:missing
~~~

Kết quả có ý nghĩa khác nhau:

| Kết quả | Ý nghĩa |
| --- | --- |
| **GET demo:empty → chuỗi rỗng** | Key tồn tại, value là chuỗi có 0 byte |
| **GET demo:missing → null** | Key không tồn tại |
| **LRANGE demo:missing ... → danh sách rỗng** | Không có phần tử để trả về |
| **HGETALL demo:missing → collection/map rỗng** | Không có field trong Hash; không tương đương lỗi |
| **GET một key đang là Hash → WRONGTYPE** | Lệnh không áp dụng được cho kiểu dữ liệu hiện tại |

Khi thiết kế Java API, không nên dùng một chuỗi đặc biệt như **"null"** để giả lập key vắng mặt; nếu ứng dụng thật sự lưu chuỗi bốn ký tự đó, nó là dữ liệu hợp lệ. Phải dùng kết quả null/Optional hoặc kiểu kết quả rõ ràng theo driver.

## 6. Các nhóm lỗi do Redis server trả về

RESP biểu diễn lỗi như **Error reply**, thường bắt đầu bằng một mã lỗi như **ERR**, **WRONGTYPE**, **NOAUTH**, **NOPERM**... rồi đến thông điệp. Ví dụ một phản hồi RESP2/RESP3 dạng simple error:

~~~text
-WRONGTYPE Operation against a key holding the wrong kind of value\r\n
~~~

Trong redis-cli, dòng này thường được hiển thị như **(error) WRONGTYPE ...**; thư viện Java thường chuyển thành exception. Mã lỗi quan trọng hơn nguyên văn thông điệp vì mô tả chi tiết có thể thay đổi theo phiên bản.

### 6.1. Nhóm cú pháp, đối số và sai kiểu dữ liệu

| Mã / biểu hiện | Nguyên nhân điển hình | Hướng xử lý |
| --- | --- | --- |
| **ERR wrong number of arguments** | Thiếu/thừa đối số; ví dụ GET không có key | Sửa code tạo lệnh và kiểm tra cú pháp |
| **ERR syntax error** | Tùy chọn sai, thứ tự/tổ hợp đối số không hợp lệ | Đối chiếu tài liệu lệnh/phiên bản Redis |
| **ERR value is not an integer or out of range** | INCR trên String không phải số nguyên hợp lệ, thời lượng/số nguyên ngoài giới hạn | Kiểm tra dữ liệu và miền giá trị; tránh ép kiểu mù |
| **WRONGTYPE** | Gọi lệnh Hash cho String hoặc kiểu khác | Sửa thiết kế key/type hoặc dùng lệnh tương ứng |
| **ERR unknown command** | Tên lệnh không tồn tại hoặc bị vô hiệu hóa/đổi tên theo cấu hình | Kiểm tra phiên bản, cấu hình và tên lệnh |
| **CROSSSLOT** | Các key của một thao tác không thỏa yêu cầu cùng slot trong Cluster | Thiết kế hash tag hoặc tách thao tác có chủ đích |

**Ví dụ WRONGTYPE có thể tái hiện:**

~~~bash
redis-cli -p 6379 SET demo:type "text"
redis-cli -p 6379 HGET demo:type name
~~~

Lệnh thứ hai thất bại vì demo:type đang là String. Không nên giải quyết bằng retry liên tục: đây là lỗi hợp đồng dữ liệu hoặc mã gọi lệnh.

### 6.2. Nhóm xác thực và phân quyền

| Mã lỗi | Ý nghĩa chính | Hành động |
| --- | --- | --- |
| **NOAUTH** | Kết nối chưa xác thực để thực hiện lệnh cần quyền | Kiểm tra cấu hình xác thực và quy trình đăng nhập |
| **WRONGPASS** | Thông tin xác thực không hợp lệ hoặc user không dùng được theo cấu hình | Sửa thông tin xác thực, trạng thái user/ACL |
| **NOPERM** | User đã kết nối nhưng không có quyền với lệnh/key/channel | Kiểm tra chính sách ACL và phạm vi key/channel được phép |

Không sửa lỗi NOPERM bằng cách mở toàn bộ quyền cho tài khoản ứng dụng. Thay vào đó xác định lệnh, mẫu key và Pub/Sub channel mà ứng dụng thật sự cần. Không log password, token hoặc in nguyên thông tin nhạy cảm vào command line và nhật ký lỗi.

### 6.3. Nhóm trạng thái server, tài nguyên và script

| Mã lỗi | Nguyên nhân thường gặp | Hành động hợp lý |
| --- | --- | --- |
| **LOADING** | Redis đang nạp lại dữ liệu từ persistence và chưa phục vụ được lệnh thông thường | Kiểm tra thời gian khởi động, trạng thái phục hồi; chờ có giới hạn |
| **OOM** | Redis đã đạt giới hạn bộ nhớ và chính sách hiện tại không cho phép thao tác cần thêm RAM | Kiểm tra maxmemory, eviction policy, kích thước key, bộ nhớ và tải |
| **BUSY** | Redis đang bận thực thi script lâu, khiến một số lệnh khác bị từ chối | Phân tích script, thời gian chạy và khả năng vận hành; không retry dồn dập |
| **NOSCRIPT** | EVALSHA yêu cầu SHA không hiện diện trong script cache của node | Đảm bảo script được nạp ở node phù hợp, hoặc dùng cơ chế load/evaluate an toàn |
| **EXECABORT** | Giao dịch MULTI bị hủy vì lỗi khi xếp lệnh vào hàng đợi hoặc trạng thái tương ứng | Xem lỗi gốc trước EXEC; sửa giao dịch thay vì retry mù |
| **READONLY** | Ứng dụng đang gửi lệnh ghi vào replica chỉ đọc hoặc endpoint không còn là primary | Tìm lại primary và cấu hình kết nối/topology |

Không nên suy luận rằng mọi lỗi có chữ OOM đồng nghĩa máy chủ đã hết RAM vật lý: Redis có cấu hình giới hạn bộ nhớ riêng, các nhóm bộ nhớ và chính sách eviction. Tương tự, LOADING thường là **trạng thái tạm thời** nhưng thời gian phục hồi phải được giám sát, tránh chặn vô hạn luồng ứng dụng.

**NOSCRIPT** có thể xuất hiện sau restart hoặc failover khi script cache của node đích khác node cũ; client có thể nạp lại script theo nhu cầu. Khi script có tác dụng phụ, vẫn phải xét tình huống timeout khiến trạng thái thực thi không chắc chắn.

### 6.4. Nhóm topology và phân cụm

| Mã lỗi / phản hồi | Ý nghĩa | Client nên làm gì? |
| --- | --- | --- |
| **MOVED** | Slot hiện được sở hữu bởi node khác trong Cluster | Theo chuyển hướng và làm mới ánh xạ slot |
| **ASK** | Chuyển hướng tạm thời khi di chuyển slot | Gửi ASKING tới node đích và thực hiện lệnh thích hợp; không coi mapping đã đổi vĩnh viễn |
| **CROSSSLOT** | Lệnh truy cập các key không cùng slot theo quy định | Sửa thiết kế key/hash tag hoặc tách logic, không lặp lại nguyên lệnh |
| **TRYAGAIN** | Một tình huống cluster tạm thời chưa xử lý được lệnh, chẳng hạn trong quá trình chuyển slot | Retry có giới hạn với backoff và cập nhật topology khi phù hợp |
| **CLUSTERDOWN** | Cluster không thể phục vụ một phần/toàn bộ yêu cầu vì trạng thái cluster hoặc slot coverage | Kiểm tra node, quorum, slot coverage và trạng thái cluster; báo sự cố |
| **READONLY** | Lệnh ghi được gửi tới replica | Khám phá lại primary/master, kiểm tra driver |

Ví dụ một node có thể trả:

~~~text
-MOVED 12182 10.0.0.22:7002\r\n
~~~

Đây là một **error reply theo cú pháp RESP**, nhưng về mặt vận hành nó là **chỉ dẫn định tuyến**, không có nghĩa key hoặc value sai. Cần dùng client có hỗ trợ Redis Cluster. Trong môi trường Sentinel, client phải tìm lại primary qua Sentinel; Sentinel không tự chuyển lệnh GET/SET thay cho ứng dụng.

## 7. Lỗi Redis trả về khác lỗi mạng và thư viện client

Sự khác biệt này rất quan trọng khi thiết kế retry.

~~~mermaid
flowchart TD
    A["Ứng dụng gọi lệnh"] --> B{"Có nhận được phản hồi Redis?"}
    B -- "Có" --> C{"Error reply?"}
    C -- "Không" --> D["Giải mã kết quả hợp lệ: OK, số, chuỗi, null, collection"]
    C -- "Có" --> E["Phân loại mã lỗi Redis"]
    B -- "Không" --> F["Lỗi kết nối, timeout, TLS, DNS, client hoặc mạng"]
    E --> G["Sửa input/ACL/type hoặc điều hướng/retry có điều kiện"]
    F --> H["Xác định khả năng lệnh đã chạy; xử lý idempotency"]
~~~

**Lỗi do Redis phản hồi:** server đã nhận, phân tích hoặc xử lý yêu cầu và trả một thông điệp lỗi thuộc giao thức. Ví dụ WRONGTYPE, ERR syntax error, NOPERM, MOVED.

**Lỗi do client/mạng:** không có một phản hồi Redis hoàn chỉnh mà ứng dụng đọc được. Ví dụ:

- Không kết nối được vì **connection refused**, DNS lỗi, mất tuyến mạng.
- **TLS handshake** không thành công, chứng chỉ hoặc cấu hình mã hóa không phù hợp.
- **Connect timeout** trước khi tạo xong kết nối.
- **Command timeout** vì mạng chậm, client chờ connection, lệnh bị nghẽn hoặc phản hồi không đến đúng thời hạn.
- Socket bị đóng trong khi request/response đang truyền; retry và reconnect do connection pool/driver quản lý.
- Ứng dụng tự hủy request (cancellation) hoặc gặp lỗi giải mã dữ liệu từ serializer của nó.

Timeout **không chứng minh** server chưa thực thi lệnh. Có ba khả năng:

1. Request chưa tới Redis; không có tác động.
2. Request đã tới nhưng lệnh chưa/không chạy; ứng dụng vẫn chưa biết chính xác.
3. Lệnh đã thực thi nhưng phản hồi bị trễ hoặc mất trên đường về.

Ví dụ client gọi **INCR order:sequence**, Redis đã tăng từ 10 lên 11 nhưng socket đứt trước khi nhận Integer 11. Nếu ứng dụng tự gửi lại INCR, giá trị thành 12. Muốn tránh xử lý trùng phải dùng **idempotency key**, ghi nhận request ID, ràng buộc giao dịch phù hợp hoặc cơ chế kiểm tra trạng thái trước khi quyết định retry; không thể dựa duy nhất vào việc có nhận được ACK/OK hay không.

### 7.1. Ma trận xử lý lỗi thực tế

| Tình huống | Có thể retry nguyên lệnh ngay? | Lý do |
| --- | --- | --- |
| **WRONGTYPE, ERR syntax error** | **Không** | Input/schema/code sai, retry không sửa nguyên nhân |
| **NOAUTH, NOPERM** | **Không** | Cần giải quyết quyền/xác thực |
| **CROSSSLOT** | **Không** | Cần thiết kế lại các key hoặc thao tác |
| **MOVED, ASK** | **Theo client Cluster** | Cần định tuyến đúng, cập nhật topology/ASKING |
| **READONLY** | **Sau khi chọn đúng primary** | Gửi lại trên replica hiện tại vẫn lỗi |
| **LOADING, TRYAGAIN** | **Có điều kiện** | Backoff, số lần tối đa và theo dõi sức khỏe hệ thống |
| **OOM, CLUSTERDOWN** | **Không retry dồn dập** | Cần xử lý tài nguyên/cluster; giới hạn retry theo chính sách dịch vụ |
| **NOSCRIPT** | **Có thể nạp script và thử lại** | Cần bảo đảm script tương ứng và xét tính lặp lại |
| **Timeout của GET** | **Thường có thể** | Đọc lại không gây thay đổi dữ liệu; vẫn cần deadline |
| **Timeout của SET cùng một giá trị cố định** | **Tùy ngữ nghĩa** | Có thể ghi đè giá trị mới do client khác vừa cập nhật, hoặc làm mới TTL |
| **Timeout của INCR/LPUSH/XADD** | **Không tự động retry mù** | Có thể tạo tác dụng phụ hai lần |

Nguyên tắc retry: xác định **lệnh có idempotent theo nghiệp vụ hay không**, dùng deadline tổng, số lần thử tối đa, backoff có jitter, và tránh để nhiều client cùng tấn công server đang quá tải. Lưu log mã lỗi, loại lệnh, thời gian và endpoint phù hợp; không ghi toàn bộ value nhạy cảm.

## 8. Pipeline, transaction và phản hồi nhiều tầng

### 8.1. Pipeline: mỗi lệnh vẫn có phản hồi riêng

**Pipeline** là cách gửi nhiều yêu cầu trên một connection mà chưa chờ từng phản hồi, nhằm giảm số lần round trip. Ví dụ:

~~~text
Client gửi:
  SET k1 a
  INCR cnt
  GET k1

Server phản hồi theo thứ tự:
  OK
  (integer) 1
  "a"
~~~

Nếu lệnh thứ hai gặp lỗi kiểu dữ liệu, phản hồi thứ hai có thể là **WRONGTYPE** trong khi lệnh thứ nhất và thứ ba vẫn thực thi. Pipeline **không** tạo giao dịch nguyên tử và **không** tự rollback. Một client pipeline cần tiêu thụ các phản hồi theo đúng thứ tự và không coi một kết quả thành công là bằng chứng cho toàn batch.

### 8.2. MULTI/EXEC: phân biệt QUEUED, lỗi xếp hàng và lỗi khi chạy

Với transaction, Redis trả **QUEUED** khi lệnh được chấp nhận đưa vào hàng đợi sau MULTI. Chỉ đến **EXEC** các lệnh mới được thực hiện. Khi EXEC trả về, kết quả có thể là một mảng chứa giá trị hoặc **lỗi cho từng lệnh**.

Để thử trong **cùng một kết nối**, mở giao diện tương tác:

~~~bash
redis-cli -p 6379
~~~

Sau đó nhập lần lượt:

~~~text
SET demo:tx:count 5
MULTI
INCR demo:tx:count
LPUSH demo:tx:count value
EXEC
GET demo:tx:count
~~~

Luồng phản hồi có ý nghĩa:

| Lệnh | Kết quả điển hình | Giải thích |
| --- | --- | --- |
| SET | OK | Key chứa String "5" |
| MULTI | OK | Bắt đầu transaction |
| INCR | QUEUED | Chưa thực thi, chỉ đưa vào hàng đợi |
| LPUSH | QUEUED | Vẫn xếp hàng dù key thực tế là String |
| EXEC | Một mảng: Integer 6, Error WRONGTYPE | INCR chạy được, LPUSH thất bại vì key không phải List |
| GET | String "6" | Giá trị đã tăng, transaction không rollback thao tác thành công |

**Tính nguyên tử của MULTI/EXEC là không có lệnh từ client khác chen vào giữa quá trình thực thi các lệnh đã xếp**, không phải cơ chế rollback như giao dịch SQL. Nếu lỗi cú pháp/arity được phát hiện khi xếp hàng, transaction có thể bị hủy với EXECABORT. Nếu một lỗi kiểu dữ liệu chỉ phát hiện lúc EXEC, các lệnh khác vẫn có thể đã chạy và kết quả chứa lỗi riêng.

Với **WATCH**, nếu một key được theo dõi bị thay đổi trước EXEC, transaction có thể bị hủy và EXEC trả một kết quả null thích hợp với protocol; đây là tín hiệu optimistic concurrency thất bại, không nhất thiết là một Redis error reply.

### 8.3. Pub/Sub và thông điệp chủ động

Trong chế độ Pub/Sub, việc server gửi message có thể không gắn với một request GET/SET cụ thể. RESP2 có những quy tắc riêng cho kết nối đã subscribe; RESP3 có kiểu **Push** giúp biểu diễn thông điệp chủ động. Thư viện client cần phân biệt sự kiện được đẩy từ server với phản hồi lệnh để không gắn nhầm dữ liệu vào một Future hoặc callback.

## 9. Xử lý đúng trong Java bằng Lettuce

Ví dụ Java sau minh họa cách các kiểu dữ liệu Redis được ánh xạ sang kiểu Java. Giả sử đã cài Lettuce tương thích với Redis server và môi trường thử nghiệm không yêu cầu bổ sung TLS/auth:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisCommandExecutionException;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.RedisConnectionException;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisReplyExample {
    public static void main(String[] args) {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> commands = connection.sync();

            String status = commands.set("lab:reply:state", "ready"); // "OK"
            String value = commands.get("lab:reply:state");         // "ready"
            String absent = commands.get("lab:reply:missing");      // null
            Long added = commands.hset("lab:reply:user", "name", "An"); // 1 nếu field mới
            Long ttl = commands.ttl("lab:reply:state");              // -1 nếu chưa có TTL
            Long deleted = commands.del("lab:reply:missing");        // 0 nếu không có key

            System.out.printf(
                "status=%s, value=%s, absent=%s, added=%d, ttl=%d, deleted=%d%n",
                status, value, absent, added, ttl, deleted
            );
        } catch (RedisCommandExecutionException e) {
            // Redis trả error reply: phân loại và sửa nguyên nhân theo mã lỗi.
            System.err.println("Redis command rejected: " + e.getMessage());
        } catch (RedisCommandTimeoutException e) {
            // Lệnh có thể đã chạy trên server; cân nhắc idempotency trước retry.
            System.err.println("Redis command timed out: " + e.getMessage());
        } catch (RedisConnectionException e) {
            // Không thiết lập hoặc duy trì được kết nối.
            System.err.println("Redis connection failed: " + e.getMessage());
        } finally {
            client.shutdown();
        }
    }
}
~~~

Điểm cần rút ra:

- **SET** có thể ánh xạ thành String **"OK"**; với tùy chọn NX/XX có trường hợp nhận null.
- **GET** có thể trả **null** nếu key vắng, dù lời gọi không thất bại.
- **HSET**, **TTL**, **DEL** thường trả số Long theo API; 0 và -1 có thể mang ý nghĩa hợp lệ.
- **RedisCommandExecutionException** đại diện cho nhóm lỗi lệnh được Redis phản hồi; **RedisCommandTimeoutException** khác về ý nghĩa và phải kiểm tra việc retry.
- **RedisConnectionException** phản ánh kết nối có vấn đề; trong cấu hình Sentinel/Cluster, driver cần tự cập nhật endpoint/topology thích hợp.

Ở dự án thực, việc bắt exception chỉ để in ra và tiếp tục có thể làm ứng dụng hiểu nhầm lệnh đã thành công. Nên chuyển lỗi thành kết quả nghiệp vụ rõ ràng, log có ngữ cảnh, ghi metric và quyết định trả lỗi/retry ở tầng có đủ hiểu biết về yêu cầu.

### 9.1. Không tự parse output của redis-cli làm API

Redis-cli là công cụ tương tác, tự diễn giải Integer, Array, nil, String và Error thành dạng phù hợp để con người đọc. **redis-cli --raw** thay đổi cách hiển thị nhưng không biến mọi kết quả thành kiểu dữ liệu đơn giản có thể phân tách an toàn bằng dòng. Ví dụ một String có thể chứa dấu xuống dòng thật, và RESP3 map có cấu trúc khác RESP2 array.

Với ứng dụng Java, nên sử dụng codec và API của Redis client để đọc giá trị typed; nếu cần trao đổi JSON, định nghĩa serializer, schema và xử lý lỗi decode tách khỏi lỗi Redis server. Giá trị JSON không hợp lệ có thể gây lỗi của ứng dụng sau khi GET đã thành công: đó **không phải WRONGTYPE** nếu Redis chỉ lưu String.

## 10. Thực hành: tạo bốn loại kết quả và ba nhóm lỗi

Bài lab dùng một Redis instance cục bộ ở cổng 6379, chỉ tạo key có tiền tố **lab:reply:**. Đổi host/port theo môi trường học. Không chạy lệnh quản trị có tác động lớn, không cần bật Sentinel hoặc Cluster.

### Bước 1 — Trạng thái thành công và chuỗi dữ liệu

~~~bash
redis-cli -p 6379 SET lab:reply:state "active" EX 120
redis-cli -p 6379 GET lab:reply:state
redis-cli -p 6379 GET lab:reply:unknown
~~~

Quan sát:

- **SET** trả **OK**, vì ghi thành công.
- **GET state** trả chuỗi **active**.
- **GET unknown** trả null/nil tùy cách hiển thị của redis-cli.

### Bước 2 — Kết quả 0 vẫn hợp lệ

~~~bash
redis-cli -p 6379 HSET lab:reply:profile name An
redis-cli -p 6379 HSET lab:reply:profile name Binh
redis-cli -p 6379 EXISTS lab:reply:unknown
redis-cli -p 6379 TTL lab:reply:unknown
redis-cli -p 6379 TTL lab:reply:profile
~~~

Giải thích:

- HSET lần đầu trả **1** vì thêm field mới; lần hai thường trả **0** vì cập nhật field đã tồn tại.
- EXISTS key thiếu trả **0**.
- TTL key thiếu trả **-2**.
- TTL một key có tồn tại nhưng chưa đặt thời hạn trả **-1**.

### Bước 3 — Lỗi WRONGTYPE

~~~bash
redis-cli -p 6379 SET lab:reply:kind string-value
redis-cli -p 6379 HGET lab:reply:kind name
~~~

Lệnh thứ hai trả WRONGTYPE; retry nguyên lệnh nhiều lần không khiến String thành Hash.

### Bước 4 — Lỗi đối số và miền giá trị

~~~bash
redis-cli -p 6379 GET
redis-cli -p 6379 SET lab:reply:count abc
redis-cli -p 6379 INCR lab:reply:count
~~~

GET thiếu key báo sai số đối số. INCR trên chuỗi **abc** không phải số nguyên báo lỗi dữ liệu số, không trả Integer hợp lệ.

### Bước 5 — Điều kiện ghi không đạt không phải server error

~~~bash
redis-cli -p 6379 SET lab:reply:once "first" NX
redis-cli -p 6379 SET lab:reply:once "second" NX
redis-cli -p 6379 GET lab:reply:once
~~~

Lần SET NX đầu trả **OK** nếu key chưa có; lần hai trả null/nil vì điều kiện NX không đạt, và giá trị vẫn là **first**. Kết quả null ở đây là **thao tác có điều kiện không thay đổi dữ liệu**, không phải exception do Redis.

### Bước 6 — Dọn dữ liệu lab

~~~bash
redis-cli -p 6379 DEL lab:reply:state lab:reply:profile lab:reply:kind lab:reply:count lab:reply:once
~~~

Giá trị số nguyên DEL trả lại chính là số key được xóa thực tế. Bài lab chủ động dùng các key ít nguy cơ trùng, nhưng vẫn nên thực hiện trên Redis riêng cho học tập vì thao tác SET/DEL có tác động đến dữ liệu trùng tên.

## 11. Chọn phản hồi đúng cho từng tình huống nghiệp vụ

| Nhu cầu | Lệnh/nhóm lệnh có thể dùng | Xử lý kết quả cần có |
| --- | --- | --- |
| Đọc cache | **GET** | Null → cache miss, chuỗi rỗng → có giá trị rỗng, lỗi mạng → không kết luận cache miss |
| Đặt cache chỉ khi chưa có | **SET key value NX EX ...** | OK → tạo mới, null → đã tồn tại |
| Bộ đếm lượt xem | **INCR** | Integer → giá trị sau tăng, timeout → chưa biết tăng hay chưa |
| Cập nhật field của user | **HSET** | 1 → field mới, 0 → cập nhật field cũ; WRONGTYPE → sai schema |
| Xác nhận xóa | **DEL** | 0 → không có key để xóa, số dương → số key bị xóa |
| Hết hạn phiên | **TTL** | -2 → không có phiên, -1 → phiên không có TTL, không âm → còn thời gian |
| Nhận message từ Stream | **XREAD/XREADGROUP** | Parse stream, entry ID và field/value; phân biệt timeout chờ với lỗi |
| Duyệt key theo batch | **SCAN** | Lặp theo cursor đến khi về 0; COUNT là gợi ý, có thể trả batch rỗng |
| Giao dịch nhiều thao tác | **MULTI/EXEC** | QUEUED chỉ là xếp hàng; phải kiểm tra mọi kết quả trong EXEC |
| Truy cập Cluster | **Cluster-aware client** | Xử lý MOVED/ASK, CROSSSLOT và topology refresh |

Với **SCAN**, không tự kết thúc vòng lặp chỉ vì một batch không có key: việc kết thúc lượt duyệt được báo bằng **cursor 0**. Khi keyspace thay đổi trong lúc duyệt, có thể thấy key lặp lại hoặc bỏ sót key chưa ổn định theo tính chất quét; ứng dụng phải thiết kế logic chịu được sự lặp lại nếu phù hợp.

## 12. Quy tắc kiểm tra và ghi log khi xử lý lệnh

1. **Biết chính xác cú pháp lệnh đang gọi.** Cùng tên lệnh nhưng thêm NX, XX, GET, EX hoặc các tùy chọn mới có thể thay đổi cả điều kiện thực thi và kiểu phản hồi.
2. **Phân biệt dữ liệu hợp lệ với lỗi.** Null, Integer 0, TTL -1/-2 và collection rỗng có ngữ nghĩa riêng; không đưa chung vào một Boolean success.
3. **Đọc kiểu dữ liệu theo client/protocol.** Nếu dùng RESP3, các collection có thể được biểu diễn theo Map/Set; không tự parse text output của redis-cli.
4. **Xử lý exception theo tầng gây lỗi.** Error reply có mã Redis; timeout và kết nối là lỗi transport/client, có thể chưa biết trạng thái thực thi lệnh.
5. **Retry theo tác động nghiệp vụ.** GET thường có thể retry; INCR, LPUSH, XADD, giao dịch ghi có nguy cơ lặp; cần deadline và idempotency.
6. **Để driver xử lý topology.** Sentinel-aware client tìm primary; Cluster-aware client xử lý hash slots, MOVED/ASK. Không retry mãi lệnh sai slot hoặc gửi ghi vào replica.
7. **Đo độ trễ từ cả hai phía.** Thống kê lệnh như SLOWLOG/INFO commandstats giúp xem thời gian xử lý ở Redis; phía client còn có connection pool, DNS, TLS, network và thời gian chờ.
8. **Giữ log an toàn và hữu ích.** Ghi loại lệnh, mã lỗi, latency, endpoint, trace ID; hạn chế log raw value, password, session/token hoặc dữ liệu cá nhân.

## 13. Câu hỏi tự kiểm tra

1. Nếu **GET** trả null và **DEL** trả Integer 0 thì có phải hai lệnh đều thất bại không? Hãy giải thích.
2. Vì sao **HSET** trả 0 dù giá trị của field vừa được thay đổi?
3. Redis có thể trả **OK** cho lệnh SET trước khi dữ liệu được sao chép hoặc fsync bền vững không? Điều đó liên quan gì đến failover?
4. Khi Java client timeout sau **INCR**, có nên gửi lại INCR ngay? Cần cơ chế nào để tránh tăng trùng?
5. Sự khác nhau giữa **WRONGTYPE**, **NOAUTH**, **MOVED** và lỗi **connection refused** là gì?
6. **QUEUED** trong MULTI có chứng minh lệnh đã chạy thành công không? EXEC có rollback mọi lệnh trước một lỗi runtime không?
7. Nếu SCAN trả danh sách rỗng với cursor khác 0, có được dừng quét không?
8. RESP2 và RESP3 biểu diễn Hash/map và null khác nhau thế nào? Vì sao nên dùng client Redis thay vì parse output CLI?

Một cách đọc lệnh Redis nhất quán là lần lượt xác định **đầu vào gồm lệnh và các đối số gì**, **lệnh đó tạo ra kiểu phản hồi nào**, rồi **phản hồi hiện tại đại diện cho kết quả nghiệp vụ, lỗi Redis hay mất kết nối**. Phân biệt được các tầng này là nền tảng để thiết kế cache, giao dịch, Streams, Java client và cơ chế phục hồi đáng tin cậy khi Redis gặp sự cố.
