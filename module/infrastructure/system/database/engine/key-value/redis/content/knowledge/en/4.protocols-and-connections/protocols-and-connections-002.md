# Mở phiên làm việc với AUTH, HELLO và SELECT

## 1. Phiên làm việc Redis bắt đầu như thế nào?

Redis là hệ thống dữ liệu khóa–giá trị thường được truy cập qua kết nối TCP hoặc Unix domain socket. Một ứng dụng có thể dùng Redis để đọc/ghi String, Hash, Set, Sorted Set và Streams, thiết lập TTL, thực hiện giao dịch hoặc tương tác với các cơ chế replication và clustering. Trước khi gửi các lệnh nghiệp vụ đó, ứng dụng cần hiểu **phiên làm việc trên một kết nối Redis** được thiết lập ra sao.

Ba lệnh quan trọng trong giai đoạn khởi tạo là:

| Lệnh | Mục đích | Tác động đến |
|---|---|---|
| `AUTH` | Xác thực người dùng hoặc tài khoản ACL với Redis | Danh tính và quyền được áp dụng cho kết nối |
| `HELLO` | Thỏa thuận phiên bản giao thức RESP; có thể đồng thời xác thực và đặt tên client | Phiên bản giao thức cùng thông tin phiên của kết nối |
| `SELECT` | Chọn logical database theo số chỉ mục | Ngữ cảnh tra cứu khóa trên kết nối hiện tại |

Ba lệnh phục vụ **ba nhu cầu khác nhau**: danh tính, định dạng giao tiếp và không gian khóa logic. Không lệnh nào tự thiết lập TLS hoặc biến nhiều lệnh Redis thành một giao dịch nguyên tử.

### Phân biệt các lớp

~~~text
Ứng dụng Java / redis-cli
           |
           |  TCP hoặc Unix socket
           v
  [Kết nối tới Redis server]
           |
           |  TLS nếu client và server cấu hình
           v
  [AUTH hoặc HELLO ... AUTH]
           |  Danh tính ACL, quyền lệnh/khóa
           v
  [HELLO 2 / HELLO 3]
           |  RESP2 hoặc RESP3
           v
  [SELECT <db-index>]           (chỉ khi deployment hỗ trợ)
           |  Logical DB đang hoạt động
           v
  [GET / SET / HGET / XADD ...]
~~~

Sơ đồ thể hiện các **khái niệm**, không buộc phải có đúng thứ tự riêng biệt: `HELLO 3 AUTH user password` có thể thực hiện đàm phán giao thức và xác thực trong một lệnh. TLS, nếu dùng, được thỏa thuận ở tầng truyền tải **trước** các lệnh Redis.

Kết thúc bài, người học cần có khả năng mở một phiên bằng `redis-cli`, phân biệt tài khoản ACL với logical database, chọn RESP2/RESP3, hiểu cách Java client tái kết nối, và giải thích vì sao `SELECT` không thích hợp làm ranh giới bảo mật.

## 2. Kết nối mạng không đồng nghĩa đã sẵn sàng thao tác

Một Redis client thường trải qua các bước:

1. **Định vị đích:** hostname, port, Unix socket hoặc địa chỉ do hệ thống service discovery cung cấp.
2. **Thiết lập transport:** TCP; nếu bật TLS thì thực hiện TLS handshake và xác minh chứng chỉ theo cấu hình.
3. **Xác thực:** kết nối có thể cần `AUTH` hoặc `HELLO ... AUTH`, tùy cấu hình Redis và client.
4. **Đàm phán giao thức:** chọn RESP2 hoặc RESP3 nếu client cần, thường bằng `HELLO`.
5. **Chọn logical database:** `SELECT` nếu đang dùng Redis standalone/Sentinel và cần DB khác `0`.
6. **Gửi lệnh:** thao tác dữ liệu hoặc kiểm tra phiên; phản hồi được giải mã theo phiên bản RESP đã chọn.

Không phải instance nào cũng yêu cầu password. Một Redis cục bộ với cấu hình mặc định thích hợp cho lab có thể chấp nhận lệnh ngay sau khi kết nối. Ngược lại, Redis được cấu hình ACL có thể trả:

~~~text
(error) NOAUTH Authentication required.
~~~

Điều này cho biết Redis đã nhận kết nối nhưng chưa chấp nhận thao tác cần xác thực. Việc TCP kết nối thành công chỉ chứng minh đích mạng có thể truy cập; **không chứng minh** người dùng có quyền chạy `GET`, `SET` hoặc `SELECT`.

### Kiểm tra nhanh với redis-cli

Ví dụ trên máy có Redis phục vụ ở loopback:

~~~bash
redis-cli -h 127.0.0.1 -p 6379
~~~

Trong giao diện tương tác:

~~~redis
PING
# PONG nếu phiên được phép chạy PING
~~~

Nếu server yêu cầu xác thực, hãy đăng nhập bằng cách phù hợp ở phần sau. Không sử dụng một phản hồi `PONG` để suy luận rằng kết nối đang được mã hóa hoặc có quyền truy cập tất cả khóa.

## 3. AUTH: xác thực danh tính trên kết nối

Redis hỗ trợ xác thực qua ACL (*Access Control Lists*) từ Redis 6. ACL cho phép định nghĩa user, password và quyền đối với nhóm lệnh, khóa và những tài nguyên được hỗ trợ. Lệnh `AUTH` có hai cách dùng thường gặp:

~~~redis
AUTH <password>
AUTH <username> <password>
~~~

**Đây là cú pháp với placeholder**: thay `<username>` và `<password>` bằng thông tin của môi trường kiểm thử; không nhập dấu ngoặc nhọn hay dấu nhỏ hơn/lớn hơn như một phần của mật khẩu.

- `AUTH <password>` dùng để xác thực với tài khoản `default`, phù hợp một số cấu hình dùng password truyền thống.
- `AUTH <username> <password>` xác thực một tài khoản ACL cụ thể, là lựa chọn phù hợp khi các dịch vụ dùng danh tính và quyền riêng.
- Khi thành công, Redis trả `OK`. Nếu sai username/password, có thể nhận lỗi `WRONGPASS` hoặc lỗi xác thực tương đương tùy tình huống.

Trong Redis 6+, `requirepass` là cấu hình tương thích với cách xác thực truyền thống thông qua user `default`; mô hình ACL rõ ràng thường phù hợp hơn khi cần giới hạn quyền cho từng ứng dụng.

### AUTH và phân quyền là hai bước logic

Xác thực đúng trả lời câu hỏi **“Bạn là ai?”**, nhưng không tự trả lời **“Bạn được thao tác gì?”**.

Ví dụ, tài khoản `analytics_reader` có thể được phép đọc khóa `metrics:*` nhưng không được sửa chúng. Sau khi `AUTH` thành công:

~~~redis
GET metrics:requests
# Có thể trả giá trị nếu được cấp quyền đọc khóa này

SET metrics:requests 10
# Có thể trả NOPERM nếu user không được cấp quyền ghi
~~~

`NOPERM` là lỗi **thiếu quyền**, khác với `NOAUTH` là chưa được xác thực. Quyền được áp dụng theo ACL của user, không dựa chỉ vào database index mà kết nối chọn.

### Tránh lộ mật khẩu khi đăng nhập

Nếu truyền password trực tiếp trong dòng lệnh, URL chứa credentials hoặc lệnh nhập ở terminal, bí mật có thể bị lưu trong shell history, lộ qua tham số tiến trình, công cụ ghi màn hình hay log vận hành. Với `redis-cli`, có thể yêu cầu chương trình hỏi password:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --user app_rw --askpass
~~~

Lệnh trên giả định Redis đã có user ACL tên `app_rw`. Client sẽ yêu cầu nhập password và thực hiện xác thực bằng thông tin được cung cấp. Không cần gõ một lệnh `AUTH` chứa mật khẩu thật vào phần lịch sử của phiên tương tác.

Trong hệ thống thực tế, lấy credentials từ secret manager hoặc cơ chế cấp phát bí mật theo môi trường; tránh commit password vào mã nguồn hay file cấu hình công khai. Xác thực bằng password qua TCP **không tự mã hóa** đường truyền; dùng TLS hoặc kênh truyền tin cậy theo kiến trúc triển khai.

## 4. HELLO: chọn RESP2 hoặc RESP3 và nhận thông tin kết nối

RESP (*Redis Serialization Protocol*) là định dạng thông điệp giữa Redis server và client. RESP2 được nhiều ứng dụng sử dụng lâu năm; RESP3 bổ sung các kiểu dữ liệu phản hồi phong phú hơn như map, set, boolean và null tường minh.

Từ Redis 6, `HELLO` cho phép đàm phán phiên bản RESP:

~~~redis
HELLO 2
HELLO 3
~~~

Sau `HELLO 3` thành công, client cần **giải mã phản hồi theo RESP3** cho các lệnh tiếp theo trên cùng kết nối. Chẳng hạn phản hồi kiểu map/set có thể khác cách biểu diễn ở RESP2. Một số lệnh vẫn cho kết quả ý nghĩa tương đương, nhưng thư viện client phải xử lý đúng kiểu dữ liệu ở mức giao thức.

`HELLO` cũng trả thông tin nhận diện server và phiên như tên server, phiên bản, giao thức đã chọn, ID client, chế độ triển khai và vai trò node. Ví dụ minh họa về **trường dữ liệu**, không cam kết từng phiên bản có chính xác cùng định dạng hiển thị:

~~~text
server: redis
version: <redis-version>
proto: 3
id: <client-id>
mode: standalone
role: master
modules: ...
~~~

Khi `HELLO` đổi giao thức, nội dung phản hồi có thể được hiển thị khác nhau giữa `redis-cli` và thư viện Java do các công cụ trình bày kiểu RESP theo cách riêng.

### HELLO kết hợp AUTH và SETNAME

Cú pháp đầy đủ thường dùng:

~~~redis
HELLO 3 AUTH <username> <password> SETNAME <client-name>
~~~

Một lệnh như vậy có thể:

1. Xác thực bằng user/password ACL.
2. Chuyển kết nối sang RESP3.
3. Đặt tên cho kết nối để việc quan sát client dễ hơn.

`SETNAME` trong `HELLO` tương đương về mục đích với thao tác đặt tên client, ví dụ:

~~~redis
CLIENT SETNAME order-service-01
CLIENT GETNAME
~~~

Tên client là thông tin chẩn đoán, **không phải user ACL** và không tạo quyền. Quyền gọi các lệnh quan sát/đặt tên phụ thuộc cấu hình ACL hiện hành.

Nếu cần tương thích với client chưa hỗ trợ RESP3, chọn RESP2 hoặc dùng phiên bản giao thức do thư viện client hỗ trợ. Không nên bật RESP3 chỉ để “cải thiện hiệu năng” khi chưa xác minh định dạng phản hồi mà client đang xử lý.

## 5. Ba cách bắt đầu một phiên hợp lệ

Tùy môi trường và thư viện, có thể gặp các cách khởi tạo sau.

### Cách A: Server lab không bật xác thực

~~~redis
HELLO 3
PING
~~~

Giả định server cho phép kết nối chưa xác thực. `HELLO` chuyển giao thức; `PING` xác nhận giao tiếp hoạt động. `SELECT` chỉ cần khi muốn dùng logical database khác DB `0` trên deployment hỗ trợ.

### Cách B: AUTH trước, HELLO sau

~~~redis
AUTH app_rw <PASSWORD>
HELLO 3
SELECT 1
PING
~~~

Đây là ví dụ dạng sơ đồ lệnh, với password placeholder và điều kiện:

- User `app_rw` đã được quản trị viên cấu hình và có quyền dùng các lệnh liên quan.
- Server chấp nhận RESP3.
- Redis là standalone/Sentinel và có logical database `1`.

Thứ tự giúp dễ thấy riêng phần xác thực, đàm phán giao thức và chọn database.

### Cách C: HELLO kết hợp xác thực

~~~redis
HELLO 3 AUTH app_rw <PASSWORD> SETNAME inventory-worker-1
SELECT 1
PING
~~~

Trong cách này, `AUTH` là tham số của `HELLO`, vì vậy không cần gửi riêng một lệnh `AUTH`. Nhiều thư viện client hiện đại thực hiện handshake tương đương ở bên trong mà ứng dụng chỉ cần cấu hình username/password, protocol và database.

**Không được suy luận** rằng một chuỗi lệnh trong ví dụ luôn chạy được trên mọi Redis deployment: cấu hình ACL, phiên bản server, giao thức client và giới hạn Redis Cluster có thể khác nhau.

## 6. SELECT: chọn logical database trong Redis

Redis standalone hỗ trợ các **logical database** được đánh số nguyên bắt đầu từ `0`. Kết nối mới thường bắt đầu ở DB `0`. Số DB khả dụng phụ thuộc cấu hình `databases`; nhiều bản cài mặc định có `16` database, tức các index `0` đến `15`, nhưng cần kiểm tra môi trường thực tế.

~~~redis
SELECT 0
SET lab:greeting "from-db0"

SELECT 1
GET lab:greeting
# (nil), nếu DB 1 chưa có khóa này
SET lab:greeting "from-db1"

SELECT 0
GET lab:greeting
# "from-db0"

SELECT 1
GET lab:greeting
# "from-db1"
~~~

Trong ví dụ, cùng tên khóa `lab:greeting` tồn tại độc lập trong DB `0` và DB `1`. Dữ liệu **không bị chuyển** từ DB này sang DB khác khi gọi `SELECT`; lệnh chỉ đổi ngữ cảnh của kết nối để các lệnh tiếp theo thao tác trên database khác.

### SELECT là trạng thái của kết nối, không phải một tham số của GET/SET

~~~text
Connection A: SELECT 1 -> SET item A -> GET item
Connection B: SELECT 0 -> SET item B -> GET item
~~~

Hai connection có thể chọn DB khác nhau cùng lúc. `SELECT 1` trên connection A **không đổi** database đang dùng của connection B.

Lệnh `SELECT` trả `OK` khi thành công. Các lệnh sau đó trên **chính connection ấy** sử dụng DB đã chọn cho tới khi connection chọn DB khác hoặc bị đóng. Khi tạo connection mới, ứng dụng phải khởi tạo lại DB mong muốn hoặc để thư viện client làm việc đó.

### Cách xem DB đang hoạt động

Sau khi chọn DB, có thể kiểm tra số lượng khóa bằng:

~~~redis
DBSIZE
~~~

`DBSIZE` trả số khóa của **database hiện đang chọn**, không phải tổng số khóa của toàn Redis server. Với quyền phù hợp, lệnh `CLIENT INFO` hoặc thông tin trong `CLIENT LIST` có thể hiển thị database index của connection. Không nên dùng `KEYS *` trên dữ liệu lớn chỉ để xác nhận DB.

## 7. Giới hạn quan trọng: SELECT không được dùng trong Redis Cluster

Redis Cluster phân phối dữ liệu theo **hash slot** trên các shard và chỉ hỗ trợ logical database `0`. Lệnh `SELECT` không được dùng để chuyển sang DB `1`, `2` hoặc một DB khác trong Redis Cluster; client cần làm việc theo quy tắc định tuyến slot của cluster.

Nếu ứng dụng chạy trên standalone:

~~~redis
SELECT 1
~~~

có thể thành công; nhưng cùng yêu cầu trên Redis Cluster thường trả lỗi như:

~~~text
(error) ERR SELECT is not allowed in cluster mode
~~~

Đây là khác biệt kiến trúc, **không phải lỗi password**. Nếu hệ thống cần tách khóa giữa nhiều dịch vụ khi sử dụng Redis Cluster, hãy đặt tên khóa rõ ràng (ví dụ `orders:...`, `sessions:...`), dùng chính sách ACL phù hợp và tách deployment nếu cần cách ly thực sự.

Đặc biệt với Java client:

- Cấu hình `database=1` có thể phù hợp với Redis standalone nhưng không phù hợp với Redis Cluster.
- Không dựa vào URL kết nối chứa chỉ mục DB khác `0` khi chuyển từ standalone sang cluster.
- Các thao tác nhiều khóa trong cluster còn chịu ràng buộc hash slot; logical DB không giải quyết được bài toán giao dịch xuyên shard.

Redis Sentinel dùng để giám sát/failover một mô hình primary–replica; nó **không tự biến** Redis standalone thành Redis Cluster, nên cần phân biệt hai kiến trúc khi bàn về `SELECT`.

## 8. Logical database không phải ranh giới bảo mật

Một nhầm lẫn thường gặp là nghĩ:

> “DB 0 dành cho ứng dụng A, DB 1 dành cho ứng dụng B, vậy hai ứng dụng đã được cách ly an toàn.”

Điều đó không đúng nếu chỉ dựa vào `SELECT`. Logical DB chủ yếu là cách tổ chức không gian khóa, **không phải cơ chế tạo tài khoản, giới hạn quyền tài nguyên hay cách ly hiệu năng**.

| Vấn đề | SELECT có giải quyết? | Cách xử lý phù hợp |
|---|---|---|
| Hai DB có cùng tên khóa nhưng dữ liệu riêng | Có, trên standalone hỗ trợ nhiều DB | `SELECT` khi thật sự cần |
| Tài khoản A không được sửa khóa của B | Không chỉ bằng SELECT | ACL giới hạn lệnh/khóa; tách instance nếu cần |
| Hạn mức RAM và CPU riêng cho từng ứng dụng | Không | Tách deployment/instance, hạn mức và giám sát |
| Persistence và failover tách biệt theo từng DB | Không | Thiết kế hạ tầng và backup theo ranh giới dữ liệu |
| Dữ liệu trên các shard của Redis Cluster | Không | Hash slot, định tuyến cluster và thiết kế khóa |
| Tenant cần tách biệt chặt về bảo mật | Không | Ranh giới dịch vụ/deployment và kiểm soát truy cập |

ACL thường sử dụng **mẫu tên khóa** (key patterns), không dùng số logical DB làm ranh giới cấp phép. Một user có quyền trên pattern `app:*` có thể truy cập những khóa phù hợp với pattern trong logical DB mà user đang chọn, tùy quyền lệnh và cơ chế triển khai. Đặt prefix giúp quản lý dữ liệu nhưng **không thay thế** cách ly tenant có yêu cầu bảo mật cao.

## 9. AUTH, HELLO và SELECT tương tác thế nào trong một kết nối?

Trạng thái một kết nối có thể được mô tả bằng ba thuộc tính:

~~~text
Connection {
    authenticatedUser: "app_rw"
    respProtocol: 3
    selectedDatabase: 1
}
~~~

Đây là **mô hình khái niệm**, không phải cấu trúc dữ liệu mà ứng dụng được phép đọc trực tiếp từ server.

| Thao tác | Điều gì thay đổi? | Điều gì không tự thay đổi? |
|---|---|---|
| `AUTH app_rw ...` | Danh tính/xác thực trên connection | Không tự chuyển DB hay bật TLS |
| `HELLO 3` | Giao thức RESP của connection | Không tự chọn DB khác và không mở rộng quyền ACL |
| `HELLO 3 AUTH ... SETNAME ...` | Giao thức, xác thực, tên client | Không thay chọn DB nếu không có `SELECT` |
| `SELECT 1` | Logical database của connection | Không đổi user ACL hoặc protocol RESP |
| Đóng connection và kết nối lại | Tạo phiên connection mới | Không nên giả định trạng thái thủ công còn nguyên |

Khi client bị rớt mạng và tự kết nối lại, trạng thái từ kết nối cũ không thể được coi là còn nguyên một cách tự động. Thư viện Redis phù hợp thường có cơ chế thiết lập lại **AUTH/HELLO/SELECT** từ cấu hình khi reconnect; ứng dụng phải kiểm tra hành vi và phiên bản thư viện đang dùng.

### Chú ý khi dùng connection pool hoặc multiplexing

Nếu ứng dụng Java chia sẻ kết nối giữa nhiều tác vụ:

~~~text
Request A: SELECT 1
Request B: GET user:42
~~~

Request B có thể đọc ở **DB 1**, dù tác vụ B vốn kỳ vọng DB 0. Điều này không phải lỗi nguyên tử của `GET` mà là **rò rỉ trạng thái connection dùng chung**.

Thực hành tốt là gắn database vào cấu hình connection hoặc connection pool khi tạo kết nối, không đổi database bằng `SELECT` tùy ý trong từng HTTP request. Tương tự, không đổi danh tính bằng `AUTH` hoặc giao thức bằng `HELLO` giữa các tác vụ đang chia sẻ cùng một connection.

## 10. Các phản hồi lỗi cần nhận biết

| Phản hồi / hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `NOAUTH Authentication required` | Chưa xác thực mà đã gửi lệnh cần quyền | Cung cấp thông tin ACL đúng hoặc dùng `HELLO ... AUTH` |
| `WRONGPASS ...` | Username/password không hợp lệ hoặc user bị khóa | Xác minh secret, tên user và cấu hình ACL; tránh in secret |
| `NOPERM ...` | Đã xác thực nhưng thiếu quyền lệnh/khóa/channel | Đối chiếu ACL với tác vụ được cấp phép; không mở `+@all` tùy tiện |
| `ERR DB index is out of range` | `SELECT` một index không có trong cấu hình | Chọn DB hợp lệ hoặc cập nhật thiết kế/config có kiểm soát |
| `ERR SELECT is not allowed in cluster mode` | Đang kết nối Redis Cluster | Dùng DB 0 và tên khóa/định tuyến cluster |
| `NOPROTO ...` hoặc lỗi protocol version | Server/client không hỗ trợ phiên bản RESP yêu cầu | Xem phiên bản Redis/client, chọn RESP tương thích |
| Cùng khóa nhưng `GET` trả nil ở kết nối khác | Kết nối đang chọn DB khác, khóa đã hết hạn hoặc kết nối tới instance khác | Kiểm tra đúng host, DB, prefix, TTL và topology |
| Đọc được nhưng không ghi được | ACL chỉ cho phép đọc hoặc lệnh cụ thể bị chặn | Xem quyền của user, kiểm tra `NOPERM` |
| Lệnh đọc lỗi khi kết nối lại | Client reconnect nhưng chưa hoàn tất handshake, credential hết hiệu lực hoặc config sai | Kiểm tra log handshake và cách client khôi phục AUTH/HELLO/SELECT |

**Đừng xử lý mọi lỗi bằng cách chạy lại `AUTH`.** Lỗi `NOPERM` cần điều chỉnh quyền đúng nghiệp vụ; lỗi `SELECT` trong cluster cần thay thiết kế; lỗi kết nối/TLS cần kiểm tra transport.

## 11. Thực hành có kiểm soát với redis-cli

Các ví dụ dưới đây dùng khóa `lab:` và dành cho Redis thử nghiệm. Nếu Redis yêu cầu xác thực, nên mở CLI bằng `--user ... --askpass` như đã hướng dẫn. Các câu lệnh chỉ hoạt động nếu ACL của phiên cho phép.

### Bài A: Kiểm tra RESP2 và RESP3

~~~bash
redis-cli -h 127.0.0.1 -p 6379
~~~

Trong phiên CLI:

~~~redis
HELLO 2
PING
HELLO 3
PING
HELLO 2
~~~

**Quan sát:** `HELLO` trả thông tin server/client, `PING` vẫn có ý nghĩa “server đang trả lời”. Phản hồi từ các lệnh khác có thể được mã hóa theo kiểu RESP khác khi chuyển phiên bản. Công cụ hiển thị có thể chuyển đổi kiểu dữ liệu trước khi in ra màn hình.

Thay vì gửi `HELLO` thủ công, có thể yêu cầu CLI bắt đầu bằng RESP3:

~~~bash
redis-cli -3 -h 127.0.0.1 -p 6379
~~~

Tùy cách cài đặt, tên option và tính năng của `redis-cli` phụ thuộc phiên bản công cụ; sử dụng Redis CLI phù hợp server.

### Bài B: Kiểm tra logical DB

Chỉ thực hiện trên Redis standalone có ít nhất hai logical database:

~~~redis
SELECT 0
SET lab:dbtest "value-from-0"
SELECT 1
GET lab:dbtest
SET lab:dbtest "value-from-1"
SELECT 0
GET lab:dbtest
SELECT 1
GET lab:dbtest
~~~

**Kỳ vọng:** lần đọc ở DB 1 trước khi ghi trả nil; lần đọc ở DB 0 trả `value-from-0`; lần cuối ở DB 1 trả `value-from-1`. Để dọn dữ liệu, xóa đúng khóa lab trên cả hai DB:

~~~redis
SELECT 0
DEL lab:dbtest
SELECT 1
DEL lab:dbtest
SELECT 0
~~~

Không dùng `FLUSHALL` cho bài này: lệnh đó xóa dữ liệu khỏi các database và không phù hợp với lab có thể chia sẻ.

### Bài C: So sánh trạng thái của hai connection

Mở hai terminal Redis CLI cùng kết nối tới **một Redis standalone**:

~~~text
Terminal A: SELECT 1
Terminal B: SELECT 0
Terminal A: SET lab:state A
Terminal B: GET lab:state      # nil nếu DB 0 chưa có khóa
Terminal A: GET lab:state      # "A"
~~~

**Giải thích:** Redis quản lý selected database theo từng connection. Terminal B không tự đổi sang DB 1 khi terminal A dùng `SELECT 1`.

### Bài D: Quan sát xác thực và quyền ACL

Nếu quản trị viên lab đã cung cấp một user đọc được khóa `lab:*`:

~~~bash
redis-cli --user lab_reader --askpass -h 127.0.0.1 -p 6379
~~~

Thử:

~~~redis
PING
GET lab:sample
SET lab:sample "new-value"
~~~

**Quan sát:** phiên có thể xác thực thành công, đọc được khóa nhưng bị từ chối ghi bằng `NOPERM`, tùy ACL. Không thay đổi user production hoặc ghi lộ password chỉ để chứng minh một lỗi.

### Bài E: Bài tập dự đoán lỗi

Cho một ứng dụng cấu hình:

~~~text
Redis Cluster
User: order_reader
Protocol: RESP3
Database index: 2
Key: orders:1001
~~~

Hỏi:

1. Nếu user/password hợp lệ, bước nào vẫn có thể thất bại?
2. Nếu `GET orders:1001` trả `NOPERM`, có thể kết luận đã đăng nhập sai không?
3. Nếu chuyển sang DB `0`, đã giải quyết mọi vấn đề chưa?

**Đáp án:** (1) Chọn DB `2` không phù hợp Redis Cluster. (2) Chưa chắc: có thể đã xác thực thành công nhưng thiếu quyền đọc khóa/lệnh. (3) Chưa: vẫn cần xác minh quyền ACL, RESP3 được client hỗ trợ, kết nối đúng node/topology và chính sách bảo mật.

## 12. Ví dụ Java với Lettuce: cấu hình phiên ngay từ lúc tạo kết nối

Với Java, thư viện như Lettuce thường tự thực hiện handshake khi khởi tạo/reconnect. Ứng dụng nên truyền username, secret và logical DB vào cấu hình client, thay vì rải các lệnh `AUTH` và `SELECT` trong từng phương thức nghiệp vụ.

Ví dụ **Redis standalone** dùng Lettuce với ACL user và DB `1`:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisSessionExample {
    public static void main(String[] args) {
        String password = System.getenv("REDIS_PASSWORD");
        if (password == null || password.isEmpty()) {
            throw new IllegalStateException("REDIS_PASSWORD must be configured");
        }

        RedisURI uri = RedisURI.Builder.redis("127.0.0.1", 6379)
            .withAuthentication("app_rw", password.toCharArray())
            .withDatabase(1)
            .build();

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            RedisCommands<String, String> commands = connection.sync();
            String result = commands.set("lab:java:session", "ready");
            System.out.println("SET result: " + result);
            System.out.println("GET result: " + commands.get("lab:java:session"));
        } finally {
            client.shutdown();
        }
    }
}
~~~

Đây là ví dụ học tập cho một Redis instance có user `app_rw` và DB `1` hợp lệ. Với Redis Cluster, không cấu hình database `1`; cần dùng cluster client và thiết kế khóa theo hash slot.

Một số phiên bản Lettuce hỗ trợ lựa chọn RESP3 qua client options, ví dụ:

~~~java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.protocol.ProtocolVersion;

// Áp dụng cho RedisClient trước khi tạo connection:
client.setOptions(ClientOptions.builder()
    .protocolVersion(ProtocolVersion.RESP3)
    .build());
~~~

Đây là **đoạn cấu hình bổ sung**, không phải chương trình Java độc lập. Cần kiểm tra phiên bản Lettuce/Redis và các option hiện có trong ứng dụng, vì thay `ClientOptions` nguyên khối có thể làm mất những thiết lập khác đã cấu hình. Thư viện chịu trách nhiệm handshake giao thức, xác thực và chọn DB theo cơ chế kết nối của nó.

Không chia sẻ một connection rồi gọi `SELECT` theo từng request. Redis connection có trạng thái; khi nhiều luồng cùng dùng, việc đổi DB có thể ảnh hưởng những lệnh khác trên connection đó. Nếu ứng dụng thực sự cần nhiều logical DB, hãy tổ chức các client/connection với cấu hình DB ổn định và quản lý việc đóng kết nối.

## 13. Bảo mật khi mở phiên Redis

Quy trình kết nối đúng không chỉ là nhận `OK` từ `AUTH`. Các thực hành thiết yếu gồm:

- **Giới hạn mạng:** chỉ mở Redis cho ứng dụng, mạng hoặc socket cần thiết; tránh công khai cổng Redis cho Internet.
- **Bảo vệ kênh truyền:** nếu kết nối qua mạng không tin cậy, dùng TLS với xác minh chứng chỉ khi Redis deployment hỗ trợ. TLS được thiết lập trước các lệnh Redis, không phải thông qua `AUTH`.
- **ACL theo vai trò:** ứng dụng chỉ nên có quyền lệnh, khóa và channel cần thiết; tách user cho ứng dụng đọc và ứng dụng ghi khi phù hợp.
- **Giữ bí mật an toàn:** lấy password từ môi trường quản lý bí mật; cân nhắc luân chuyển và thu hồi thông tin xác thực.
- **Quan sát kết nối:** đặt tên client dễ nhận diện, giám sát kết nối và lỗi xác thực mà không in password vào log.
- **Tái kết nối:** bảo đảm client thực hiện lại authentication, protocol negotiation và DB selection sau khi mở connection mới.

Ví dụ với Redis CLI có TLS (giả định server đã cấu hình TLS, CA hợp lệ và user ACL được cấp):

~~~bash
redis-cli --tls --cacert /path/to/ca.crt \
  --user app_rw --askpass \
  -h redis.internal.example -p 6379
~~~

Đây là **cú pháp minh họa**: cổng TLS và đường dẫn chứng chỉ phải lấy từ deployment thực. Không được mặc định mọi server sử dụng port `6379` cho TLS, cũng không bỏ qua kiểm tra CA/chứng chỉ chỉ để kết nối thành công.

## 14. Hiểu phản hồi HELLO và trạng thái kết nối khi chẩn đoán

Thông tin phiên do Redis trả giúp nhận diện các vấn đề cụ thể:

| Trường / kiểm tra | Thông tin có thể rút ra | Giới hạn cần nhớ |
|---|---|---|
| `proto` trong `HELLO` | Client đang dùng RESP2/RESP3 | Không nói TLS đang bật hay tắt |
| `mode` | Server báo standalone/sentinel/cluster tùy ngữ cảnh | Không thay thế kiểm tra topology thực tế |
| `role` | Vai trò node Redis đang kết nối | Vai trò có thể thay đổi sau failover |
| `id` | ID của client connection tại server | ID khác khi connection được tạo mới |
| `ACL WHOAMI` | User ACL hiện tại nếu được phép gọi | Không liệt kê mọi quyền đã được cấp |
| `CLIENT GETNAME` | Tên client đang dùng | Tên chỉ phục vụ quan sát, không phải danh tính xác thực |
| `DBSIZE` | Số khóa trong logical DB hiện chọn | Không phải tổng mọi DB của toàn server |
| `PING` | Lệnh được server phản hồi | Không chứng minh persistence, quyền ghi hoặc độ bền |

Khi ứng dụng báo “đã kết nối nhưng không tìm thấy khóa”, cần đối chiếu **host/port, topology, user ACL, logical DB, tên khóa và TTL**. Khác logical DB hay khác server thường khiến dữ liệu “biến mất” từ góc nhìn client dù bản ghi vẫn nằm ở nơi khác.

Trong mô hình replication, việc mở phiên trên một replica và đọc dữ liệu có thể cho kết quả khác primary do độ trễ sao chép. `AUTH`, `HELLO` hay `SELECT` không tự bảo đảm dữ liệu đã đồng bộ giữa các node.

## 15. Các sai lầm cần tránh

**“Kết nối TCP thành công là đăng nhập Redis thành công.”** Không đúng. Server có thể chấp nhận transport nhưng trả `NOAUTH` cho lệnh nếu chưa xác thực.

**“AUTH bảo vệ được mật khẩu trên đường truyền.”** Không đúng. `AUTH` xác thực ở tầng giao thức Redis; cần TLS hoặc môi trường truyền tin bảo vệ để bảo mật khi truyền.

**“HELLO 3 có nghĩa Redis đang chạy phiên bản 3.”** Không đúng. Số `3` là **phiên bản giao thức RESP**, không phải phiên bản Redis server.

**“SELECT 1 tạo database mới.”** Không đúng. Nó chọn một logical database có index hợp lệ; không tạo một instance mới, không cấp CPU/RAM riêng, không tách quyền.

**“Mỗi lần GET phải gửi AUTH và SELECT trước.”** Không đúng. Hai trạng thái này thường tồn tại trên connection hiện tại; client nên thiết lập chúng khi mở/reconnect, tránh gửi liên tục không cần thiết.

**“Đổi SELECT trong một connection dùng chung là an toàn cho mọi request.”** Không đúng. SELECT thay đổi ngữ cảnh của chính connection và có thể khiến request khác đọc/ghi sai DB.

**“Redis Cluster hỗ trợ nhiều logical DB như standalone.”** Không đúng. Cluster chỉ hỗ trợ DB `0`, dữ liệu được phân phối bằng hash slot.

**“Password đúng thì có đủ quyền.”** Không đúng. ACL có thể giới hạn user tới một nhóm lệnh hoặc key pattern nhất định; `NOPERM` không đồng nghĩa `WRONGPASS`.

## 16. Tóm tắt quy tắc thiết kế phiên làm việc

Khi triển khai Redis trong ứng dụng Java hoặc dùng `redis-cli` để vận hành, hãy xác định **trước khi gửi lệnh dữ liệu**:

1. **Kết nối tới đâu?** Host/port/socket, TLS và node/topology nào.
2. **Xác thực với ai?** User ACL, nguồn cấp credentials và quyền tối thiểu.
3. **Dùng giao thức nào?** RESP2/RESP3 được server lẫn client hỗ trợ; `HELLO` chỉ đàm phán giao thức.
4. **Đang ở logical DB nào?** Mặc định thường là `0`; `SELECT` chỉ dành cho deployment hỗ trợ nhiều DB, không dùng để phân quyền.
5. **Khi reconnect sẽ ra sao?** Client cần thiết lập lại các trạng thái cần thiết của connection mới.
6. **Có chia sẻ kết nối không?** Tránh đổi user/DB/protocol giữa các tác vụ dùng chung một connection.

Hiểu đúng `AUTH`, `HELLO` và `SELECT` giúp giảm lỗi `NOAUTH`/`NOPERM`, tránh đọc nhầm logical DB và xây dựng kết nối ổn định khi làm việc với TTL, String, Hash, Sorted Set, Streams, cache và giao dịch. Đây cũng là nền tảng để mở rộng sang Redis replication, Sentinel, Cluster và các Java client trong các bài học tiếp theo.
