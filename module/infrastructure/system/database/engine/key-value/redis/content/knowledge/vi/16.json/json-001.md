# Kiểm tra khả năng JSON theo phiên bản và bản phân phối Redis

## 1. Vì sao không thể chỉ hỏi “Redis có hỗ trợ JSON không?”

Redis lưu trữ nhiều cấu trúc dữ liệu như String, Hash, List, Set, Sorted Set và Streams. Một ứng dụng Java có thể lưu văn bản JSON vào **Redis String** bằng `SET` trên hầu hết các Redis server thông dụng. Tuy nhiên, việc **lưu một chuỗi JSON** hoàn toàn khác với khả năng sử dụng các lệnh chuyên biệt như `JSON.SET`, `JSON.GET`, `JSON.NUMINCRBY` để truy cập và cập nhật một trường trong tài liệu JSON.

Redis có các bản phân phối và cấu hình khác nhau:

- Redis server chỉ cung cấp các lệnh dữ liệu lõi.
- Redis server cũ có nạp thêm **RedisJSON** dưới dạng module.
- Các gói phân phối kiểu **Redis Stack** tích hợp sẵn nhiều tính năng dữ liệu, trong đó có JSON.
- Những bản Redis hiện đại, bao gồm các gói Redis 8 có khả năng JSON tích hợp, nhưng cách đóng gói và triển khai vẫn cần được kiểm chứng trên **instance đang chạy**.
- Dịch vụ Redis managed, Redis Enterprise hoặc endpoint thông qua proxy có thể khác nhau về các lệnh được bật, quyền ACL và cách cung cấp chức năng.

Vì vậy, **số phiên bản Redis không phải bằng chứng đầy đủ rằng endpoint cụ thể hỗ trợ các lệnh JSON**. Cách kiểm chứng đúng là xác định server đang kết nối, kiểm tra lệnh, thử một thao tác không phá dữ liệu trong môi trường được phép, rồi đối chiếu quyền truy cập và khả năng tương thích của client.

Bài học thuộc chương **JSON** của mô-đun Redis. Nội dung liên kết tới thiết kế key, Hash so với String, Redis Cluster, TTL, serialization, Java client, vận hành và chẩn đoán lỗi.

Sau bài này, bạn có thể:

1. Phân biệt **JSON text trong String** với **tài liệu RedisJSON**.
2. Hiểu vai trò của phiên bản server, gói phân phối, module/tính năng tích hợp, endpoint và quyền ACL.
3. Kiểm tra RedisJSON bằng `INFO server`, `COMMAND INFO`, `MODULE LIST` và thao tác `JSON.GET`/`JSON.SET` có kiểm soát.
4. Nhận diện các lỗi `unknown command`, `NOPERM`, `WRONGTYPE`, lỗi path, lỗi JSON và lỗi kết nối.
5. Chọn phương án thay thế bằng String JSON hoặc Hash khi lệnh RedisJSON không khả dụng.
6. Thiết kế kiểm tra khả năng JSON lúc khởi động ứng dụng Java và trong CI/deployment.
7. Lập checklist cấu hình, an toàn, hiệu năng và xác minh lại sau nâng cấp/failover.

## 2. Hai khái niệm JSON rất dễ nhầm

### 2.1. JSON dưới dạng văn bản trong Redis String

Bất kỳ Redis server thông dụng nào có lệnh `SET`/`GET` đều có thể chứa chuỗi byte là JSON:

~~~redis
SET app:lab:json:text '{"userId":"u42","name":"Lan","points":10}'
GET app:lab:json:text
TYPE app:lab:json:text
~~~

Kết quả `TYPE` là `string`. Redis core không tự parse JSON này để biết có field `points` hay `name`; Redis chỉ lưu và trả chuỗi byte.

Muốn tăng `points` trong mô hình trên, ứng dụng thường phải:

1. `GET` toàn bộ JSON text.
2. Parse thành object trong Java.
3. Sửa field và serialize lại thành JSON.
4. `SET` toàn bộ giá trị mới, kèm kiểm soát TTL và cạnh tranh giữa các writer.

Nếu nhiều client cùng đọc–sửa–ghi, có thể xảy ra **lost update**. Một lệnh `SET` nguyên tử không khiến cả chuỗi `GET → xử lý → SET` trở thành một transaction.

### 2.2. RedisJSON: kiểu dữ liệu và tập lệnh chuyên biệt

RedisJSON cho phép lưu tài liệu JSON dưới cấu trúc có thể thao tác qua đường dẫn:

~~~redis
JSON.SET app:lab:json:doc $ '{"userId":"u42","name":"Lan","points":10}'
JSON.GET app:lab:json:doc $
JSON.GET app:lab:json:doc $.points
JSON.NUMINCRBY app:lab:json:doc $.points 5
JSON.GET app:lab:json:doc $.points
~~~

Các lệnh `JSON.*` chỉ chạy khi **server thực sự cung cấp chức năng JSON** và **người dùng đang kết nối có quyền thực thi**. Không thể cài một thư viện Java có hàm `jsonSet()` rồi mong Redis server chưa có RedisJSON tự hiểu lệnh.

Khác biệt cơ bản:

| Nội dung cần phân biệt | JSON text trong String | Tài liệu RedisJSON |
|---|---|---|
| Lệnh ghi | `SET` | `JSON.SET` |
| Lệnh đọc | `GET` | `JSON.GET` |
| Redis server có cần khả năng JSON đặc biệt? | Không | Có |
| Server hiểu cấu trúc field/object? | Không | Có, theo lệnh JSON |
| Sửa riêng một path JSON | Ứng dụng đọc/sửa/ghi lại | `JSON.SET` theo path, nếu lệnh được hỗ trợ |
| Tăng một trường số JSON | Ứng dụng xử lý và CAS khi cần | `JSON.NUMINCRBY` theo path |
| Dạng dữ liệu Redis ở key | String thường | Kiểu dữ liệu do chức năng JSON quản lý |
| Tự có chỉ mục tìm kiếm theo field? | Không | Không tự động; cần công cụ indexing/query riêng khi phù hợp |
| TTL thông thường | Theo key | Theo key |
| Phụ thuộc phiên bản/bản phân phối | Chỉ cần các lệnh core | Phải kiểm chứng khả năng JSON trên server |

**Không nhầm thư viện JSON ở ứng dụng với RedisJSON ở server.** Jackson, Gson hay một JSON serializer bất kỳ chỉ làm nhiệm vụ chuyển object Java thành văn bản/byte. Nó không bổ sung các lệnh `JSON.GET` cho Redis.

## 3. Ma trận kiểm tra theo phiên bản và bản phân phối

Số `redis_version` cho biết phiên bản phần lõi của Redis server nhưng **không mô tả đầy đủ những chức năng bổ sung đang được bật**. Bảng dưới đây là định hướng xác minh, không thay thế việc thử trên endpoint thực tế.

| Môi trường | Cách hiểu sơ bộ | Việc bắt buộc kiểm tra |
|---|---|---|
| Redis OSS 6.x/7.x core, không nạp module JSON | Lưu được JSON text trong String; `JSON.*` không có sẵn theo mặc định | `COMMAND INFO JSON.GET`; `MODULE LIST` nếu có quyền |
| Redis 6.x/7.x có nạp RedisJSON | Có thể dùng `JSON.*`, phụ thuộc module/version/ACL | Xác nhận module được nạp và các lệnh JSON thật sự chạy |
| Redis Stack | Gói phân phối được thiết kế để cung cấp các khả năng dữ liệu như JSON và tìm kiếm | Đảm bảo ứng dụng nối đúng server Stack, không phải một Redis core khác |
| Redis 8 và các gói hiện đại có JSON tích hợp | Có thể có chức năng JSON ngay trong bản phân phối, không nhất thiết giống mô hình nạp module trước đây | Kiểm tra `COMMAND INFO` và lệnh JSON trên instance, không suy từ nhãn phiên bản |
| Redis Enterprise / Redis Cloud / managed Redis | Phụ thuộc dịch vụ, gói tính năng, cấu hình database/endpoint và quyền truy cập | Kiểm tra tài liệu dịch vụ, endpoint thực tế, ACL và lệnh được hỗ trợ |
| Redis-compatible server / proxy / serverless | Có thể chỉ triển khai một phần giao thức hoặc một tập con lệnh | Kiểm tra theo **khả năng cụ thể**, không dựa vào tên “Redis compatible” |
| Local Docker/WSL hoặc CI | Dễ dùng nhầm image/tag/server khi chạy nhiều instance | Kiểm tra container, port và `INFO server` trên đúng kết nối |

Lưu ý:

- **Redis Stack**, **RedisJSON** và **Redis server core** không phải ba tên đồng nghĩa.
- Trong các cách đóng gói cũ, RedisJSON có thể xuất hiện trong `MODULE LIST` với tên module riêng.
- Trong những bản phân phối mà chức năng JSON được tích hợp khác cách nạp module truyền thống, `MODULE LIST` không nhất thiết là bằng chứng quyết định duy nhất.
- Một provider có thể hỗ trợ JSON ở loại database A nhưng không ở endpoint B, dù cả hai có cùng số phiên bản Redis core.
- Gói client có tính năng JSON không chứng minh server tương ứng có lệnh đó.
- Nâng cấp server hoặc chuyển dịch vụ managed có thể đổi tập lệnh, khả năng tìm kiếm, quyền và độ tương thích, nên cần **kiểm tra lại sau deploy**.

**Quy tắc thực hành:** chỉ công bố hệ thống “có khả năng RedisJSON” khi phiên bản thực tế, endpoint, tập lệnh, quyền và thao tác mẫu được xác minh ở phạm vi phù hợp.

## 4. Bốn lớp phải được xác minh trước khi dùng JSON

~~~mermaid
flowchart TD
    A["Ứng dụng Java cần JSON.GET"] --> B{"Đã kết nối đúng Redis endpoint?"}
    B -- "Không" --> C["Xác minh host, port, TLS, auth, DB/cluster"]
    B -- "Có" --> D{"Server có lệnh JSON.GET?"}
    D -- "Không" --> E["Kiểm tra bản phân phối / tính năng JSON"]
    D -- "Có" --> F{"ACL cho phép JSON.GET?"}
    F -- "Không" --> G["Sửa quyền theo nguyên tắc tối thiểu"]
    F -- "Có" --> H{"Key đúng kiểu và path hợp lệ?"}
    H -- "Không" --> I["Kiểm tra schema, key type, JSONPath"]
    H -- "Có" --> J["Thử thao tác và đo latency/TTL"]
~~~

Bốn lớp chính:

1. **Kết nối đúng instance:** một máy có thể chạy nhiều Redis với các cổng và image khác nhau.
2. **Khả năng server:** lệnh `JSON.GET`, `JSON.SET` và các lệnh cần thiết có được đăng ký không.
3. **Quyền truy cập:** ACL của user hiện tại có cho phép các lệnh hoặc key đích không.
4. **Khả năng thao tác dữ liệu:** key đúng kiểu, path hợp lệ, cấu trúc JSON và logic ứng dụng đúng.

Một lệnh có xuất hiện trong bảng lệnh mà ứng dụng vẫn gọi không được có thể là vấn đề ACL. Ngược lại, user có quyền chạy `GET` không đồng nghĩa có quyền chạy `JSON.GET`.

### 4.1. Vì sao chỉ kiểm tra `redis-server --version` là chưa đủ?

`redis-server --version` (nếu chạy tại máy cục bộ) cho biết phiên bản **binary được thực thi bởi câu lệnh đó**, không nhất thiết là version của process mà ứng dụng đang kết nối. Nếu ứng dụng trỏ tới Redis trên Docker port khác, Redis Cloud hay proxy, thông tin đó có thể không liên quan.

Cách tin cậy hơn là kiểm tra **từ cùng endpoint và cùng loại credential** mà ứng dụng sử dụng, trước khi suy luận khả năng JSON.

## 5. Quy trình kiểm tra an toàn bằng redis-cli

### 5.1. Kết nối tới đúng server

Ví dụ môi trường lab Redis ở loopback:

~~~bash
redis-cli -h 127.0.0.1 -p 6379
~~~

Trong phiên tương tác `redis-cli`, chạy các lệnh tiếp theo. Nếu server yêu cầu ACL/TLS, sử dụng cấu hình kết nối tương ứng. Đối với tài khoản có mật khẩu, có thể dùng `--user app-user --askpass` để tránh ghi mật khẩu trực tiếp vào command line:

~~~bash
redis-cli -h redis.example.internal -p 6380 --tls --user app-user --askpass
~~~

Địa chỉ trên **chỉ là ví dụ cấu trúc**, không phải một endpoint thực để sử dụng. Trong production, cần cấu hình kiểm tra chứng chỉ CA, hostname và chính sách TLS theo hạ tầng; không tắt xác minh TLS chỉ để chạy được demo.

Không dán password hoặc connection URL có credential vào tài liệu, log hay ticket.

### 5.2. Bước 1 — Xác minh server hiện tại

~~~redis
PING
INFO server
ACL WHOAMI
~~~

`PING` xác nhận server xử lý được một lệnh đơn giản; nó **không kiểm tra JSON**. Trong kết quả `INFO server`, quan tâm các trường như:

~~~text
redis_version:<giá trị thực tế>
redis_mode:<standalone|cluster|sentinel hoặc chế độ tương ứng>
~~~

Hai dòng trên là **ký hiệu minh họa**, không phải output dự đoán cho môi trường của bạn. Với managed service hoặc ACL hạn chế, `INFO`/`ACL WHOAMI` có thể không được phép. Không tự xin quyền admin chỉ để biết server version nếu bài toán có thể được giải quyết bằng kiểm tra lệnh ở tài khoản ứng dụng.

Cũng cần xác nhận request đang vào đúng database/tenant/node và không có proxy chuyển tiếp sang server khác. Trên Redis Cluster, dùng client hỗ trợ cluster và quan tâm cách định tuyến key.

### 5.3. Bước 2 — Kiểm tra lệnh JSON có được đăng ký không

~~~redis
COMMAND INFO JSON.GET
COMMAND INFO JSON.SET
COMMAND INFO JSON.NUMINCRBY
~~~

Nếu `JSON.GET` được đăng ký, `COMMAND INFO JSON.GET` thường trả thông tin mô tả lệnh (với cấu trúc phụ thuộc Redis version). Nếu không có, Redis thường trả phần tử **nil/null** tương ứng.

**Cẩn trọng khi diễn giải:**

- Lệnh được đăng ký ≠ tài khoản đang kết nối có quyền dùng lệnh.
- `COMMAND INFO` có thể bị ACL/proxy giới hạn; lỗi `NOPERM` của lệnh kiểm tra **không đủ** để kết luận JSON không có.
- Một bản Redis cũ có thể khác về metadata và danh mục lệnh; vì thế kiểm tra thực tế bằng `JSON.GET` vẫn quan trọng.
- Khả năng `JSON.GET` không tự chứng minh **mọi lệnh `JSON.*`** mà ứng dụng cần đều được hỗ trợ. Kiểm tra riêng danh sách lệnh thực sử dụng.

Có thể dùng `COMMAND DOCS JSON.GET` nếu server hỗ trợ để xem mô tả lệnh, nhưng không nên coi đó là một phép kiểm tra khả năng áp dụng cho mọi Redis version.

### 5.4. Bước 3 — Tham khảo module/tính năng

~~~redis
MODULE LIST
~~~

Trong cách nạp module truyền thống, `MODULE LIST` có thể cho biết module JSON được nạp, cùng tên/version. Một tên thường được biết đến trong các bản triển khai RedisJSON là `ReJSON`.

Tuy nhiên, không nên kết luận máy chủ **chắc chắn không có JSON** chỉ vì `MODULE LIST` không hiển thị module tương ứng: các bản phân phối tích hợp tính năng theo cơ chế khác hoặc chặn lệnh quản trị có thể cho kết quả không tương ứng với cách nạp module cũ.

`MODULE LIST` cũng thường bị hạn chế bởi ACL ở môi trường managed. Nếu user ứng dụng không có quyền xem danh sách module nhưng `JSON.GET` hoạt động đúng, không cần nâng quyền chỉ để chạy `MODULE LIST`.

**Không thử `MODULE LOAD`, `CONFIG SET` hoặc khởi động lại Redis production chỉ để dò khả năng JSON.** Việc bật tính năng cần được quản lý như một thay đổi hạ tầng có kiểm soát.

### 5.5. Bước 4 — Kiểm tra đọc không phá dữ liệu

Nếu lệnh đã được đăng ký, có thể thử đọc một key lab chắc chắn không tồn tại:

~~~redis
JSON.GET app:lab:json:probe:absent $
~~~

Với RedisJSON và path hợp lệ, phản hồi thường là **nil/null** khi key không tồn tại. Đây vẫn là bằng chứng lệnh có thể được gọi với tài khoản hiện tại, nhưng **không xác nhận quyền ghi**.

Nếu nhận `ERR unknown command 'JSON.GET'`, khả năng cao server đích không đăng ký lệnh JSON đó, hoặc proxy chặn/không triển khai lệnh. Nếu nhận `NOPERM`, lệnh có thể tồn tại nhưng user không có quyền lệnh hoặc quyền key; cần kiểm tra ACL thay vì cài lại RedisJSON ngay.

Với tên key bất kỳ, lỗi kiểu dữ liệu có thể xuất hiện nếu key thực sự tồn tại và không phải JSON. Vì vậy sử dụng prefix lab và tên duy nhất khi thử, tuyệt đối không đoán rồi đọc/sửa key production.

### 5.6. Bước 5 — Thử ghi và đọc trong môi trường được phép

Chỉ thực hiện trên Redis thử nghiệm hoặc namespace lab mà tài khoản có quyền thay đổi. Trong **redis-cli tương tác**, ví dụ:

~~~redis
JSON.SET app:lab:json:probe:worker16 $ '{"name":"Lan","points":10,"tags":["redis"]}'
JSON.GET app:lab:json:probe:worker16 $
JSON.GET app:lab:json:probe:worker16 $.name
JSON.NUMINCRBY app:lab:json:probe:worker16 $.points 5
JSON.GET app:lab:json:probe:worker16 $.points
TYPE app:lab:json:probe:worker16
EXPIRE app:lab:json:probe:worker16 60
TTL app:lab:json:probe:worker16
DEL app:lab:json:probe:worker16
~~~

Ý nghĩa từng bước:

1. `JSON.SET key $ document` lưu một **JSON document** hợp lệ tại path gốc `$`.
2. `JSON.GET key $` đọc tài liệu từ root JSONPath.
3. `JSON.GET key $.name` đọc một field cụ thể.
4. `JSON.NUMINCRBY` tăng field số từ 10 lên 15 (theo cú pháp hỗ trợ).
5. `TYPE` xác nhận key có kiểu dữ liệu liên quan đến JSON, không phải String JSON thông thường.
6. `EXPIRE` cho TTL ở **cấp key**, không phải từng path JSON.
7. `DEL` chỉ dọn đúng key lab được tạo trong ví dụ.

Với JSONPath có tiền tố `$`, phản hồi `JSON.GET` thường là **một JSON array chứa các match**, kể cả khi chỉ match một path. Ví dụ `JSON.GET ... $.points` có thể trả `[15]` thay vì chữ `15` đơn lẻ. Cách dùng path legacy kiểu `.points` có thể tạo dạng phản hồi khác; client cần nhất quán cú pháp path và kỳ vọng output.

Một số shell, đặc biệt khi truyền lệnh trực tiếp qua PowerShell hoặc CMD, có quy tắc trích dẫn khác nhau. Ví dụ trên dành cho **chế độ tương tác của redis-cli** để tránh xử lý escape của shell. Trong Java, sử dụng client JSON API hoặc gửi các argument được mã hóa đúng; không ghép RESP hay escape JSON thủ công.

Nếu một bước báo lỗi, **đừng mặc định cả RedisJSON bị thiếu**. Kiểm tra lớp lỗi: lệnh thiếu, quyền, JSON không hợp lệ, path sai, key sai type hay phiên bản lệnh không hỗ trợ.

## 6. Cách giải mã các loại lỗi thường gặp

| Thông báo / triệu chứng | Nguyên nhân có thể | Cách phân biệt |
|---|---|---|
| `ERR unknown command 'JSON.GET'` | Server/proxy chưa hỗ trợ lệnh, nối nhầm Redis core | Xác minh endpoint và `COMMAND INFO`; đối chiếu bản phân phối |
| `NOPERM this user has no permissions...` | ACL không cho phép lệnh hoặc key đích | Kiểm tra chính sách ACL với quản trị viên; không khẳng định thiếu RedisJSON |
| `NOAUTH Authentication required` | Chưa xác thực | Dùng cơ chế ACL/TLS được cấp |
| `WRONGTYPE Operation against a key holding the wrong kind of value` | Key là String/Hash/Set thay vì tài liệu JSON hoặc ngược lại | `TYPE key`, xác minh key schema và writer |
| JSON parse error / syntax error | Payload JSON không hợp lệ, dùng sai dấu nháy/escape | Validate JSON UTF-8, thử bản tối giản |
| Path error / path does not exist / type mismatch | JSONPath sai, path không có, hoặc kiểu value không phù hợp lệnh | `JSON.GET key $`, kiểm tra schema và kiểu dữ liệu |
| `JSON.GET` trả nil | Key không tồn tại hoặc không có dữ liệu theo tình huống | `EXISTS`, `TYPE`, key prefix, TTL, chọn path |
| `JSON.GET $.field` trả array | Hành vi JSONPath, có thể có nhiều kết quả match | Parse dạng JSON và kiểm tra cú pháp path |
| `MODULE LIST` không hiển thị RedisJSON | Module không nạp kiểu truyền thống hoặc bị hạn chế introspection | Kiểm tra `JSON.GET`/`COMMAND INFO` thay vì kết luận đơn lẻ |
| Client có `jsonGet()` nhưng server báo unknown command | Thư viện Java hỗ trợ cú pháp, server đích không có lệnh | Kiểm tra server capability, không chỉ dependency |
| `JSON.SET` thành công nhưng reader `GET` lỗi | Đọc tài liệu JSON bằng lệnh String core | Dùng `JSON.GET`, phân biệt hai định dạng key |
| Redis Stack lab chạy được, staging không chạy | Hai môi trường có bản phân phối/tính năng/ACL khác | Ghi version, image digest, feature probe cho từng môi trường |
| Redis 8 nhưng `JSON.*` không chạy | Có thể nối sai instance, gói/cấu hình/provider không tương ứng hoặc thiếu quyền | Kiểm tra trực tiếp endpoint, không suy từ Redis version |

Đối với lỗi quyền, hãy dùng nguyên tắc **least privilege**: cấp đúng lệnh và đúng pattern key mà dịch vụ cần. Không dùng user admin cho toàn ứng dụng chỉ để vượt một lỗi `NOPERM`.

## 7. RedisJSON có bắt buộc phải cài từ module không?

Câu trả lời phụ thuộc **bản phân phối và phiên bản thực tế**.

### 7.1. Redis core trong những thế hệ cũ

Ở Redis core 6.x/7.x không nạp RedisJSON, lệnh `SET` vẫn lưu được JSON text nhưng `JSON.GET` không tự xuất hiện. Muốn dùng lệnh JSON ở môi trường đó, nhà vận hành thường phải chọn bản phân phối có RedisJSON hoặc cài/nạp module tương thích theo quy trình được phép.

Không được suy rằng “Redis 7” luôn thiếu JSON: Redis 7 chạy trong Redis Stack hoặc có module tương thích vẫn có thể cung cấp lệnh JSON.

### 7.2. Redis Stack

Redis Stack là một bản phân phối nhằm cung cấp thêm các chức năng dữ liệu, trong đó có khả năng JSON. Tuy nhiên, một dự án có thể vừa có Docker container `redis:7`, vừa có container Stack ở port khác. Nếu ứng dụng đang kết nối container Redis core, việc Stack tồn tại trên cùng máy **không có tác dụng**.

Cần xác minh image/container và cổng đích bằng các thông tin vận hành đã được cấp quyền, rồi chạy `COMMAND INFO`/`JSON.GET` trên **đúng kết nối**.

### 7.3. Redis 8 và các bản phân phối hiện đại

Một số gói Redis 8 cung cấp khả năng JSON tích hợp thay vì yêu cầu người dùng nạp RedisJSON theo mô hình module trước đó. Tuy nhiên, hành vi và danh sách khả năng cụ thể có thể thay đổi theo image, build, phiên bản, cấu hình, provider hoặc endpoint.

**Không viết logic kiểu**:

~~~text
if redisVersion >= 8:
    assumeJsonSupported = true
~~~

Đây là kiểm tra thiếu. Đúng hơn là kiểm tra lệnh và quyền trên server thực tế, kèm một thử nghiệm đọc/ghi được kiểm soát trong môi trường phù hợp.

### 7.4. Managed Redis, Enterprise và Redis-compatible services

Trên dịch vụ managed, có thể không được chạy `MODULE LIST`, không được `MODULE LOAD`, hoặc provider quản lý danh sách tính năng và quyền truy cập. Cũng có những sản phẩm chỉ tương thích một tập lệnh Redis core mà không có JSON server-side.

Hãy hỏi hoặc kiểm tra thông tin sau ở tài liệu vận hành của dịch vụ:

- Database/plan/region/engine có cung cấp RedisJSON không?
- Có bật tính năng ở endpoint đang dùng không?
- Tập lệnh JSON nào được hỗ trợ và có giới hạn nào?
- Quy tắc ACL, TLS, backup, replication và failover ra sao?
- Khi nâng cấp hoặc failover, khả năng JSON có nhất quán giữa các node/endpoint không?

Không tự suy rằng hai dịch vụ đều nói “Redis-compatible” sẽ có cùng tập lệnh `JSON.*`.

## 8. JSONPath, kiểu dữ liệu và khả năng tương thích client

### 8.1. Path root và path field

RedisJSON thường cho phép thao tác theo JSONPath với tiền tố `$`:

~~~redis
JSON.GET app:lab:json:probe:worker16 $
JSON.GET app:lab:json:probe:worker16 $.points
~~~

Dạng path legacy thường dùng dấu chấm (`.`) có thể còn được hỗ trợ vì tương thích, nhưng **cách trả kết quả** có thể khác: JSONPath dạng `$` hướng tới danh sách match, còn path legacy có thể trả scalar/object ở một số lệnh. Nếu chọn `$.field`, hãy parse dạng JSON response theo hợp đồng của lệnh và phiên bản client.

Không nên viết Java code giả định mọi `JSON.GET key $.field` luôn trả một số nguyên đơn lẻ, vì thực tế response có thể là JSON array, thậm chí nhiều match nếu path có wildcard.

### 8.2. RedisJSON hỗ trợ JSON document, không phải tùy ý object Java

Document cần là JSON hợp lệ với các kiểu cơ bản như object, array, string, number, boolean và null. Với Java object, serializer cần thỏa thuận rõ định dạng:

~~~json
{
  "userId": "u42",
  "name": "Lan",
  "points": 10,
  "tags": ["redis", "java"],
  "enabled": true
}
~~~

Không truyền Java `toString()` của object làm JSON. Ví dụ `User(id=u42, points=10)` không phải JSON chuẩn. Dữ liệu String trong JSON cần trích dẫn/escape hợp lệ; binary cần encoding/serializer phù hợp, không nhúng byte tùy ý trực tiếp vào text.

Các field quan trọng nên có schema, version, validator và quy tắc chuyển đổi. RedisJSON có thể thao tác theo đường dẫn, nhưng **không tự thay thế validation nghiệp vụ** như kiểm tra `points >= 0` hay định dạng mã quốc gia.

### 8.3. RedisJSON không đồng nghĩa có chỉ mục truy vấn

Ví dụ lệnh `JSON.GET key $.country` đọc một path **trong key đã biết**. Nếu ứng dụng muốn “tìm tất cả user có `country == VN`”, một key JSON không tự cung cấp chỉ mục toàn bộ kho theo field. Có thể cần Redis Search/Query Engine hoặc một hệ thống index khác, và phải kiểm tra riêng tính năng đó.

**Kiểm tra JSON.SET hoạt động không chứng minh chức năng tìm kiếm/query trên nhiều tài liệu đã có.** Đây là hai nhóm capability cần xác minh độc lập trong deployment.

## 9. Đề xuất kiểm tra tự động trong ứng dụng Java

### 9.1. Kiểm tra một lần ở khởi động thay vì phỏng đoán

Một ứng dụng phụ thuộc bắt buộc vào RedisJSON nên có bước **capability check** khi khởi động hoặc trong readiness test:

1. Kết nối tới Redis bằng đúng endpoint, username, TLS và cấu hình mà ứng dụng sẽ dùng.
2. Gửi lệnh introspection nếu được cấp quyền, ví dụ `COMMAND INFO JSON.GET`.
3. Nếu cần đọc JSON, thử `JSON.GET` trên key lab/nonexistent để phân biệt unknown command với NOPERM.
4. Nếu ứng dụng cần ghi JSON, chạy integration test `JSON.SET` + `JSON.GET` trong **môi trường test hoặc namespace được phép**.
5. Kiểm tra đúng cú pháp JSONPath và dạng response mà serializer của Java sẽ xử lý.
6. Cảnh báo rõ khi capability thiếu, thay vì để request đầu tiên của người dùng mới phát hiện lỗi.

Nếu dịch vụ **bắt buộc** cần RedisJSON, fail fast với thông báo cụ thể. Nếu nghiệp vụ hỗ trợ chế độ String JSON fallback, chỉ bật fallback khi schema và đường đọc/ghi đã được thiết kế tương thích; không tự động chuyển kiểu key trên môi trường đang có dữ liệu.

### 9.2. Ví dụ Java với String JSON chạy trên Redis core

Đây là Java/Jedis minh họa phương án **không cần RedisJSON**, vì các lệnh là `SET` và `GET` thông thường:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.params.SetParams;

public class PlainJsonStringDemo {
    public static void main(String[] args) {
        String key = "app:lab:json:plain-java";
        String json = "{\"userId\":\"u42\",\"name\":\"Lan\",\"points\":10}";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, json, SetParams.setParams().ex(60));
            String result = jedis.get(key);

            System.out.println(result);
            System.out.println(jedis.type(key)); // "string"

            jedis.del(key);
        }
    }
}
~~~

**Điểm cần nhấn mạnh:** ví dụ Java trên *không* chứng minh RedisJSON được hỗ trợ; nó chỉ chứng minh Redis có thể lưu JSON dưới dạng String. Nếu muốn gọi `JSON.GET`/`JSON.SET` bằng Jedis, dùng API JSON mà phiên bản thư viện cung cấp và xác minh Redis server tương ứng. Thư viện JSON hỗ trợ trong Java **không cài RedisJSON vào server**.

### 9.3. Mã giả của capability check

~~~text
connection = connectSameAsApplication()

if cannot_connect:
    fail("Redis connection unavailable")

readCommand = queryCommandInfo("JSON.GET") // nếu được phép
writeCommand = queryCommandInfo("JSON.SET") // nếu được phép

if JSON is mandatory:
    try JSON.GET("app:lab:json:capability:absent", "$")
    catch UnknownCommand:
        fail("Server endpoint does not expose RedisJSON")
    catch NoPermission:
        fail("ACL does not allow required JSON access")

if write capability is required:
    run controlled integration probe on an authorized test namespace
    verify expected result and cleanup

start application only if required capabilities are confirmed
~~~

Đây là **mã giả**, không phải Java biên dịch được. API kiểm tra command info và lệnh JSON cụ thể phụ thuộc Jedis/Lettuce/Spring Data Redis phiên bản sử dụng. Phân biệt rõ kết quả **lệnh không tồn tại** và **thiếu quyền**, vì cách khắc phục hoàn toàn khác nhau.

Không chạy `JSON.SET` tự động với một key production tùy ý trong readiness probe. Probe write cần namespace thử nghiệm, TTL ngắn, key duy nhất và cleanup, hoặc được tách sang CI môi trường test. Với health check production read-only, có thể chỉ kiểm tra lệnh đọc/metadata được cho phép.

## 10. TTL, schema và cập nhật dữ liệu khi có JSON

### 10.1. TTL cấp key

RedisJSON không tự biến mỗi path thành một Redis key có TTL riêng. TTL thông thường nằm ở **cấp key**:

~~~redis
JSON.SET app:lab:json:ttl $ '{"name":"Lan","points":10}'
EXPIRE app:lab:json:ttl 60
TTL app:lab:json:ttl
JSON.SET app:lab:json:ttl $.points 15
TTL app:lab:json:ttl
~~~

Khi JSON document đang có TTL, sửa path bên trong thường không có nghĩa key tự được cấp lại 60 giây. Nhưng nếu key bị xóa/hết hạn rồi được tạo mới, nó không tự có TTL trừ khi ứng dụng đặt lại.

Hai lệnh tạo JSON và đặt `EXPIRE` riêng có khoảng lỗi nếu client bị ngắt giữa chừng. Khi yêu cầu “khởi tạo dữ liệu và TTL nguyên tử”, cần transaction/script hoặc cách phối hợp do phiên bản/kiến trúc hỗ trợ; không mặc định pipeline tương đương transaction.

### 10.2. Versioning khi thay định dạng

Nếu ứng dụng cũ lưu:

~~~text
app:profile:{u42}:v1 -> Redis String chứa JSON text
~~~

và ứng dụng mới muốn:

~~~text
app:profile:{u42}:v2 -> RedisJSON document
~~~

nên dùng **key khác nhau** trong giai đoạn migration. Một reader cũ gọi `GET` trên key RedisJSON có thể gặp sai kiểu; một reader mới gọi `JSON.GET` trên String JSON cũ cũng có thể không đọc được.

Lộ trình chuyển đổi cơ bản:

1. Định nghĩa schema version và kiểu Redis cho v1/v2.
2. Deploy reader biết xử lý cả hai định dạng.
3. Xác nhận mọi endpoint/Redis node cần thiết hỗ trợ JSON và ACL.
4. Backfill từ nguồn sự thật, giữ TTL theo quy tắc và xử lý revision.
5. Chuyển đọc/ghi theo feature flag, theo dõi lỗi parse và fallback.
6. Chỉ xóa v1 sau cửa sổ rollback và khi không còn client cũ.

Không chạy `JSON.SET` lên cùng key String JSON đang được dùng chung rồi hy vọng nó tự chuyển kiểu mà không ảnh hưởng reader cũ.

### 10.3. Cập nhật path không thay thế transaction nghiệp vụ

Một lệnh `JSON.SET` theo path cập nhật một phần tài liệu trong phạm vi một lệnh server. Nhưng nếu nghiệp vụ gồm “kiểm tra điểm chưa vượt ngưỡng → tăng điểm → ghi log giao dịch ngoài Redis”, RedisJSON không tự tạo transaction xuyên dịch vụ.

Với concurrency, cần đánh giá revision/CAS, transaction Redis hoặc nguồn giao dịch có thẩm quyền. `JSON.NUMINCRBY` hữu ích cho thao tác tăng trường số trong một lệnh, nhưng retry sau timeout có thể **tăng hai lần** nếu thiếu idempotency theo event ID.

## 11. An toàn, giới hạn và hiệu năng khi xác minh JSON

| Rủi ro | Vì sao đáng quan tâm | Cách xử lý |
|---|---|---|
| Gọi probe trên production key | Có thể đọc hoặc thay đổi dữ liệu thật | Dùng key lab, quyền giới hạn và write probe có kiểm soát |
| Nâng ACL quá rộng | Một chức năng nhỏ dẫn tới quyền admin không cần thiết | Least privilege theo lệnh và key prefix |
| Không phân biệt 2 dạng JSON | Dẫn đến `WRONGTYPE` hoặc đọc sai schema | Namespace/version rõ ràng |
| Không tính độ lớn document | JSON có thể tiêu tốn RAM và CPU đáng kể | Giới hạn payload, test theo kích thước thực |
| Truy vấn JSONPath rộng | Có thể trả nhiều match hoặc response lớn | Chọn path cụ thể, giới hạn nhu cầu truy cập |
| Dùng RedisJSON như database tìm kiếm | Không có index tự động chỉ vì lưu JSON | Kiểm tra/query engine riêng khi cần |
| Thiếu TLS/ACL | Dữ liệu JSON có thể chứa thông tin nhạy cảm | TLS, ACL, bảo mật log và hạn chế truy cập |
| Chỉ thử trên một node | Deploy/failover có thể chuyển tới môi trường khác | Kiểm tra topology và quy trình rollout |
| Không kiểm tra serializer | Java có thể gửi JSON sai encoding/schema | UTF-8 và integration test |
| JSON mới tạo không có TTL | Dữ liệu cache lưu lâu hơn chính sách | Đặt TTL cùng lifecycle và kiểm tra |

Về bộ nhớ: JSON document là một cấu trúc do chức năng JSON quản lý; mức RAM không nhất thiết bằng số byte của chuỗi JSON text khi `GET` hoặc `JSON.GET`. Hãy đo với dữ liệu mẫu bằng công cụ được server hỗ trợ và theo dõi `INFO memory`, p95/p99, CPU, replication và persistence.

Về quyền riêng tư: không dùng profile thật, token hoặc mật khẩu trong ví dụ. Nếu hệ thống có yêu cầu về xóa dữ liệu, cần kiểm soát cả key, snapshot, AOF, backup, log và hệ thống nguồn, không chỉ chạy `JSON.DEL`.

## 12. Checklist nghiệm thu môi trường

| Kiểm tra | Kỳ vọng |
|---|---|
| Server endpoint | Đúng host, port, TLS, user và môi trường |
| Phiên bản & bản phân phối | Có thông tin đủ để hiểu cách cung cấp JSON |
| `COMMAND INFO JSON.GET` | Lệnh được nhận diện, nếu introspection được phép |
| `MODULE LIST` | Có thể hỗ trợ chẩn đoán; không dùng làm bằng chứng duy nhất |
| `JSON.GET` trên key test không tồn tại | Lệnh được thực thi, xử lý null như dự kiến |
| `JSON.SET` trên namespace test | Chỉ khi có quyền và môi trường cho phép |
| `JSON.GET key $` và `$.field` | Client hiểu đúng dạng phản hồi JSONPath |
| ACL | Quyền lệnh và key phù hợp least privilege |
| Schema & kiểu key | Không lẫn String JSON với RedisJSON |
| TTL | Dữ liệu được giữ/xóa đúng thời điểm |
| Java integration | Serializer, encoding, client version và error handling đúng |
| Redis Cluster | Lệnh đi tới đúng node/slot, không phụ thuộc một node tình cờ |
| Failover/upgrade | Khả năng JSON còn phù hợp sau thay đổi hạ tầng |
| Observability | Có log/metric phân biệt thiếu lệnh, thiếu quyền, sai type và lỗi parse |

Nếu bất kỳ điều kiện bắt buộc nào không đạt, ứng dụng không nên tự ý tạo hoặc chuyển đổi dữ liệu production. Hãy trả lỗi cấu hình rõ ràng hoặc dùng phương án fallback **đã được thiết kế và kiểm thử trước**.

## 13. Bài thực hành

### Bài 1 — Phân biệt hai cách lưu JSON

Trong Redis lab, ghi `app:lab:json:text` bằng `SET` với một document JSON và dùng `TYPE`/`GET` để xác nhận là String. Sau đó, nếu server có RedisJSON, ghi `app:lab:json:doc` bằng `JSON.SET` và đọc bằng `JSON.GET`.

**Yêu cầu:** giải thích vì sao hai key đều “chứa nội dung JSON” nhưng không thể luôn dùng cùng lệnh đọc/sửa.

### Bài 2 — Capability probe theo đúng thứ tự

Thực hiện lần lượt:

~~~redis
PING
INFO server
COMMAND INFO JSON.GET
COMMAND INFO JSON.SET
MODULE LIST
JSON.GET app:lab:json:probe:absent $
~~~

**Yêu cầu:** lập bảng kết quả cho môi trường của bạn. Nếu `MODULE LIST` báo NOPERM nhưng `JSON.GET` hoạt động, bạn sẽ kết luận thế nào? Nếu `JSON.GET` báo unknown command, cần làm gì trước khi thay code Java?

### Bài 3 — JSONPath và kiểm tra kiểu dữ liệu

Chỉ khi có RedisJSON ở lab:

~~~redis
JSON.SET app:lab:json:exercise $ '{"name":"Mai","points":3,"prefs":{"theme":"dark"}}'
JSON.GET app:lab:json:exercise $
JSON.GET app:lab:json:exercise $.prefs.theme
JSON.NUMINCRBY app:lab:json:exercise $.points 2
JSON.GET app:lab:json:exercise $.points
DEL app:lab:json:exercise
~~~

**Yêu cầu:** giải thích cấu trúc phản hồi của JSONPath dạng `$` và cách client nhận biết match không tồn tại. Vì sao không nên luôn parse response `JSON.GET $.points` như một con số thô?

### Bài 4 — Tình huống thiếu quyền

Ứng dụng có user ACL chỉ được chạy `GET` và `SET` trên `app:cache:*`. Redis server có RedisJSON nhưng `JSON.GET` trả `NOPERM`.

**Yêu cầu:** phân tích nguyên nhân, đề xuất cách cấp quyền theo nguyên tắc tối thiểu, giải thích vì sao cài thêm module không giải quyết được lỗi quyền, và vì sao không nên dùng user admin trong ứng dụng.

### Bài 5 — Docker/CI dùng nhầm image

Một developer chạy thử với gói Redis Stack, nhưng pipeline CI dùng image Redis core 7.x. Unit test JSON serializer vẫn PASS, integration test `JSON.SET` trên CI báo unknown command.

**Yêu cầu:** xác định nguyên nhân gốc và đề xuất cách ghi rõ image/tag/digest, health check capability, integration test và hành vi fail fast.

### Bài 6 — Chuyển đổi String JSON sang RedisJSON

Dịch vụ v1 dùng `SET profile:<id>:v1` và `GET`; v2 muốn `JSON.GET` theo path và tăng field số bằng `JSON.NUMINCRBY`.

**Yêu cầu:** thiết kế key version, đọc fallback, xác minh capability JSON, ACL, TTL, xử lý revision và rollback. Giải thích vì sao không được thay kiểu của key v1 khi reader cũ còn chạy.

### Bài 7 — Đánh giá deployment managed

Một nhà cung cấp quảng bá “Redis-compatible”, trả `PING/PONG` và `INFO server` cho biết phiên bản mới, nhưng tài liệu dịch vụ không xác nhận `JSON.*`.

**Yêu cầu:** soạn checklist kiểm tra không phá dữ liệu, phân biệt lỗi unsupported và ACL, và chọn giải pháp tạm bằng Redis String/Hash khi nghiệp vụ cho phép.

## 14. Câu hỏi tự kiểm tra

1. Vì sao Redis lưu được JSON bằng `SET` nhưng chưa chắc hỗ trợ `JSON.GET`?
2. `redis_version` có đủ để kết luận RedisJSON được bật trên một endpoint không?
3. Redis core, Redis Stack, RedisJSON module và Redis 8 tích hợp JSON khác nhau ở điểm nào?
4. Vì sao `MODULE LIST` có thể không phải bằng chứng duy nhất cho khả năng JSON?
5. `COMMAND INFO JSON.GET` trả thông tin lệnh nhưng `JSON.GET` vẫn báo `NOPERM` thì phải kiểm tra điều gì?
6. Nếu `JSON.GET key $` trả nil cho key không tồn tại, có chứng minh quyền `JSON.SET` không?
7. Vì sao `TYPE` của String JSON và tài liệu RedisJSON không nên bị hiểu là một loại?
8. Cú pháp `$` và `$.points` dùng để làm gì? Dạng JSONPath có thể trả array trong những trường hợp nào?
9. RedisJSON có tự tạo index để tìm tất cả user có cùng country không?
10. Vì sao dependency Jedis hỗ trợ hàm JSON không thể thay thế JSON capability ở Redis server?
11. Khi chuyển String JSON sang RedisJSON, tại sao cần version key và kế hoạch tương thích?
12. `JSON.SET` sửa path có đảm bảo transaction với database bên ngoài không?
13. Vì sao `PFCOUNT`, `ZSCORE` hoặc các lệnh Redis core khác không chứng minh có RedisJSON?
14. Với Redis Cluster hoặc managed service, tại sao phải xác minh đúng endpoint, quyền và topology?
15. Một write probe trong production nên có những giới hạn nào, và khi nào nên không chạy write probe?
16. Nếu ứng dụng hỗ trợ fallback String JSON, điều kiện nào phải được bảo đảm để không đọc/ghi nhầm schema?

**Ghi nhớ:** “**Redis lưu được JSON text**” không đồng nghĩa “**server hỗ trợ RedisJSON**”. Khả năng thực tế phụ thuộc **bản phân phối, phiên bản, cách cung cấp tính năng, endpoint, ACL và lệnh cụ thể**. Xác minh theo chuỗi: **đúng kết nối → đúng lệnh → đúng quyền → đúng key/path → đúng hành vi**. Không dựa riêng vào phiên bản hoặc `MODULE LIST`; chỉ bật chức năng JSON trong ứng dụng sau khi đã kiểm tra và có chiến lược TTL, schema, rollback, quan sát phù hợp.
