# Nhân bản, lưu trữ và triển khai script hoặc function trong Redis

## 1. Bối cảnh: logic nguyên tử cũng cần vòng đời vận hành

Redis thường được sử dụng trong hệ thống Java để cache, quản lý phiên, counter, Set, Sorted Set, Streams, TTL, replication và clustering. Khi một thao tác cần **đọc – kiểm tra – ghi nhiều lệnh mà không cho client khác xen vào**, ta có thể dùng Lua script qua `EVAL`/`EVALSHA` hoặc **Redis Functions** qua `FCALL`.

Giả sử hệ thống đăng ký khóa học có hai key:

~~~text
course:{redis101}:remaining   = "1"          # Redis String
course:{redis101}:enrolled    = Set user ID  # Redis Set
~~~

Một đoạn Lua có thể kiểm tra còn chỗ và user chưa đăng ký, rồi giảm `remaining` và thêm user vào Set trong **một lượt thực thi phía máy chủ**. Điều đó xử lý được race giữa hai request cùng đăng ký.

Nhưng khi đưa vào vận hành, có thêm các câu hỏi khác:

- Script đã được tải vào server nào? Sau restart hoặc failover, `EVALSHA` còn chạy không?
- Nếu primary thực thi script và tạo hai write, **replica nhận gì**? Những thay đổi đó vào AOF như thế nào?
- Redis Functions được lưu trữ và nhân bản khác script cache ra sao?
- Làm sao triển khai phiên bản mới, canary, rollback và bảo đảm mọi primary trong Redis Cluster có logic cần thiết?
- Có thể chỉ dựa vào một `EXEC`/`EVAL` thành công để kết luận dữ liệu đã bền vững không?
- Khi thay logic, làm sao tránh client gọi nhầm phiên bản hoặc thực hiện lại yêu cầu sau timeout?

Bài này tập trung vào **nhân bản, lưu trữ và triển khai script hoặc function**, không chỉ cách viết Lua. Đây là chủ đề thuộc chương **Lua và Functions** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`, liên kết với persistence (RDB/AOF), replication, failover, Redis Cluster, Java client và chẩn đoán hiệu năng.

Sau bài này, bạn sẽ:

1. Phân biệt **kết quả thực thi script**, **cache mã script**, và **thư viện Redis Functions**.
2. Giải thích sự khác biệt giữa **replication of effects**, RDB/AOF, failover và một lời xác nhận thành công.
3. Dùng `SCRIPT LOAD`, `SCRIPT EXISTS`, `EVALSHA` và xử lý `NOSCRIPT` đúng cách.
4. Tạo, gọi và kiểm tra một thư viện Functions bằng `FUNCTION LOAD`, `FCALL`, `FUNCTION LIST`, `FUNCTION STATS`.
5. Hiểu cách Functions được đưa vào cơ chế lưu bền và replication, cùng các giới hạn của replication bất đồng bộ.
6. Thiết kế triển khai theo phiên bản, canary, rollback, backup, khôi phục và nhiều node.
7. Xử lý quyền ACL, timeout, idempotency, script chạy dài và Redis Cluster.
8. Thử nghiệm restart/failover có kiểm soát và quan sát trạng thái thực tế thay vì dựa vào suy đoán.

## 2. Bốn khái niệm phải tách biệt

| Khái niệm | Nội dung | Không đồng nghĩa với |
|---|---|---|
| **Mã nguồn Lua** | Text script hoặc thư viện function do đội phát triển quản lý | Dữ liệu đã được ghi trong Redis |
| **Script cache** | Bản mã Lua được server biết qua `EVAL`/`SCRIPT LOAD`, tra bằng SHA | Kho lưu bền, bền vững qua restart/failover |
| **Library Functions** | Tập function đăng ký qua `FUNCTION LOAD` và được Redis quản lý như thư viện | Một script `EVAL` tạm thời trên client |
| **Write effects** | Các thay đổi `SET`, `SADD`, `DECR`... tạo ra khi script/function chạy | Bản sao của chính source code hoặc khả năng retry an toàn |

Ví dụ khi chạy:

~~~redis
EVAL "return redis.call('INCR', KEYS[1])" 1 app:lab:lua:counter
~~~

ta đang yêu cầu server **thực thi logic** tăng counter. Khi server trả một con số, điều được xác nhận là lần thực thi trên server đã trả kết quả đó; không có nghĩa script text vừa được đưa vào một kho artifact bền vững cho mọi node.

Nếu thay bằng Redis Function `FCALL inc_one_v1 1 app:lab:lua:counter`, ứng dụng gọi một function **đã được deploy ở server**, thay vì gửi source code mỗi lần. Nhưng tính nguyên tử của thao tác và tính bền vững của dữ liệu vẫn là **hai vấn đề khác nhau**.

### 2.1. Sơ đồ vòng đời

~~~mermaid
flowchart TB
    A["Source code Lua trong repository/release"] --> B{"Cách triển khai?"}
    B --> C["EVAL hoặc SCRIPT LOAD"]
    B --> D["FUNCTION LOAD thư viện"]
    C --> E["Script cache tại Redis server"]
    D --> F["Library Functions do Redis quản lý"]
    E --> G["EVALSHA thực thi"]
    F --> H["FCALL thực thi"]
    G --> I["Thay đổi key/value (write effects)"]
    H --> I
    I --> J["Replication tới replica"]
    I --> K["Persistence RDB/AOF theo cấu hình"]
    D --> L["Định nghĩa Functions cũng được quản lý cho replication/persistence"]
~~~

Sơ đồ nhấn mạnh **hai đường khác nhau**: logic đã triển khai và các thay đổi dữ liệu do logic ấy tạo ra. Việc function được lưu bền không tự làm một request nghiệp vụ exactly-once.

## 3. Nhắc lại tính nguyên tử và những giới hạn quan trọng

Trong mô hình thực thi Redis thông dụng, Lua script và Redis Function được chạy mà **lệnh từ client khác không xen vào giữa các bước** của đoạn logic đang thực thi. Nhờ vậy có thể đọc điều kiện rồi ghi atomically tại server, thay vì `GET` rồi `DECR` từ hai round trip phía Java.

Tuy nhiên:

- **Không có tự động rollback** cho write đã thực hiện nếu một lệnh trong script/function sau đó báo lỗi runtime.
- Không có transaction xuyên Redis và cơ sở dữ liệu/email/payment service bên ngoài.
- Script/function chạy lâu có thể **chặn các request Redis khác**, làm tăng tail latency.
- Một lời gọi trả thành công chưa phải bằng chứng đã được fsync lên đĩa hoặc được mọi replica nhận.
- Nếu client mất phản hồi sau khi server đã ghi, retry thiếu idempotency có thể thực thi lại tác động.
- Trong Redis Cluster, các key mà một script/function cần thao tác cùng nhau thường phải cùng **hash slot**.

### 3.1. Ví dụ lỗi runtime không rollback

~~~lua
redis.call('SET', KEYS[1], 'written')
redis.call('INCR', KEYS[2]) -- key2 có thể chứa "not-a-number"
return 'ok'
~~~

Nếu `INCR` lỗi, key thứ nhất **có thể đã được ghi**. Redis không tự quay lại trạng thái trước khi gọi script. Vì thế khi thiết kế logic production, kiểm tra **TYPE, range, schema, quyền và tiền điều kiện trước khi ghi**, đồng thời có kế hoạch reconcile nếu một lỗi bất ngờ xảy ra sau write.

### 3.2. Atomic execution không có nghĩa distributed transaction

Một function thao tác hai key **cùng slot** có thể bảo vệ invariant của hai key trong phạm vi một Redis node. Nhưng nếu dữ liệu thanh toán nằm ở database khác, hoặc hai key ở hai Redis Cluster slot khác nhau, function này không biến chúng thành một transaction nguyên tử toàn hệ thống.

## 4. Script cache: EVAL, SCRIPT LOAD và EVALSHA

### 4.1. Lệnh EVAL

Cú pháp cơ bản:

~~~redis
EVAL script numkeys key [key ...] arg [arg ...]
~~~

Ví dụ:

~~~redis
SET app:lab:lua:counter 0
EVAL "return redis.call('INCR', KEYS[1])" 1 app:lab:lua:counter
GET app:lab:lua:counter
~~~

- `script` là chuỗi mã Lua.
- `numkeys` cho biết số key trong các đối số tiếp theo.
- Các key được truy cập qua `KEYS[1]`, `KEYS[2]`...
- Tham số dữ liệu đi qua `ARGV[1]`, `ARGV[2]`...

Redis có thể cache mã script theo định danh nội dung để tái sử dụng. Tuy nhiên, **không nên xem script cache là artifact bền vững**.

### 4.2. SCRIPT LOAD

~~~redis
SCRIPT LOAD "return redis.call('INCR', KEYS[1])"
~~~

Lệnh trả một **SHA1 digest** của mã script. Đây là định danh theo **nội dung byte của script**, không phải tên logic nghiệp vụ do đội dự án đặt. Thay một ký tự trong script có thể làm digest thay đổi.

Sau khi nhận digest thật từ server, có thể dùng:

~~~text
EVALSHA <sha1-của-script> 1 app:lab:lua:counter
~~~

Dòng trên là **mẫu cú pháp**, không chạy với `<sha1-của-script>` nguyên văn. Trong triển khai Java, nên giữ script source trong artifact ứng dụng và xử lý SHA tương ứng, thay vì hardcode một digest đoán trước.

Lệnh kiểm tra sự hiện diện của script trong cache:

~~~text
SCRIPT EXISTS <sha1-của-script>
~~~

`SCRIPT EXISTS` chỉ phản ánh script cache của **server đang được hỏi**. Nó không chứng minh toàn bộ cluster, node replica hoặc một primary mới sau failover đều có script.

### 4.3. Vì sao EVALSHA có thể gặp NOSCRIPT?

Một vài tình huống:

1. Redis server **restart** làm mất cache script không bền vững.
2. Instance đã chạy `SCRIPT FLUSH`.
3. Client chuyển sang node khác sau **failover** hoặc resharding.
4. Redis Cluster định tuyến script tới một node chưa biết digest.
5. Một số phiên bản Redis mới có cơ chế **eviction đối với script được nạp qua EVAL**, ví dụ từ Redis 7.4, nên không nên giả định cache vô hạn.

Khi `EVALSHA` trả `NOSCRIPT`, cách xử lý thông thường là **gửi lại script source qua EVAL hoặc SCRIPT LOAD**, rồi gọi lại với digest phù hợp. Phải kiểm soát idempotency nếu **kết quả thực thi nghiệp vụ** không rõ do network timeout; `NOSCRIPT` là tình huống khác với “lệnh đã chạy nhưng mất reply”.

### 4.4. SCRIPT FLUSH và script cache

~~~redis
SCRIPT FLUSH
~~~

Lệnh này xóa script cache ở Redis server theo cơ chế hỗ trợ. Không dùng tùy tiện trên production: những ứng dụng dựa vào `EVALSHA` nhưng không xử lý `NOSCRIPT` có thể gặp lỗi hàng loạt.

`SCRIPT FLUSH` **không phải lệnh xóa dữ liệu Redis**, và **không thay thế `FUNCTION FLUSH`**. Hai cơ chế script cache và thư viện Redis Functions có vòng đời riêng. Tùy bản phân phối/version, `SCRIPT FLUSH` có thể hỗ trợ chế độ đồng bộ/bất đồng bộ, nên kiểm tra cú pháp trước khi dùng.

**Quy tắc:** luôn giữ **script source** trong release/deployment của ứng dụng; digest chỉ là phương tiện tối ưu lời gọi.

## 5. Redis Functions: thư viện là đơn vị triển khai

Redis Functions được giới thiệu trong Redis 7 và cho phép đăng ký logic chạy phía server thông qua các thư viện. Khác `EVAL`, function đã được nạp có thể gọi bằng **tên function**:

~~~text
FCALL function_name numkeys key... arg...
~~~

Function names được quản lý trong tập function của Redis; khi đặt tên/version cần tránh xung đột giữa các thư viện, không mặc định một tên function giống nhau có thể cùng tồn tại ở hai library độc lập.

### 5.1. Mẫu thư viện Lua

Ví dụ thư viện đếm:

~~~lua
#!lua name=lab_counter_v1

redis.register_function('lab_inc_one_v1', function(keys, args)
  if #keys ~= 1 then
    return redis.error_reply('one key required')
  end

  local currentType = redis.call('TYPE', keys[1]).ok
  if currentType ~= 'none' and currentType ~= 'string' then
    return redis.error_reply('wrong counter type')
  end

  return redis.call('INCR', keys[1])
end)
~~~

Các thành phần:

- Dòng `#!lua name=lab_counter_v1` khai báo engine và tên **library**.
- `redis.register_function` đăng ký function được gọi từ client.
- `keys` là danh sách key mà client truyền theo `numkeys`.
- `args` chứa tham số không phải key.
- `redis.call` chạy lệnh Redis từ phía server.
- Function trả kết quả của `INCR` cho client.

Ví dụ này chỉ được thiết kế cho **một key counter**; khi key chứa String không phải số nguyên, `INCR` vẫn có thể lỗi. Ở code production cần validate trạng thái chặt hơn nếu có nguy cơ dữ liệu bị tạo sai kiểu/nội dung.

### 5.2. FUNCTION LOAD, FCALL, FUNCTION LIST

Mẫu quy trình sau khi thư viện Lua đã được đặt trong artifact release được quản lý:

~~~text
FUNCTION LOAD "<toàn-bộ-source-library>"
FCALL lab_inc_one_v1 1 app:lab:function:counter
FUNCTION LIST
FUNCTION STATS
~~~

`FUNCTION LOAD` nhận **source code thư viện**, không phải tên file. Trong `redis-cli` hoặc deployment tool, cần truyền nguyên vẹn nội dung Lua theo cú pháp phù hợp; ví dụ trên dùng placeholder, **không thể chạy nguyên văn**.

Sau khi thư viện đã được nạp, ở môi trường lab:

~~~redis
SET app:lab:function:counter 0
FCALL lab_inc_one_v1 1 app:lab:function:counter
FCALL lab_inc_one_v1 1 app:lab:function:counter
GET app:lab:function:counter
~~~

Giá trị sau hai lần gọi thành công là `2`.

Các lệnh quản trị/quan sát thường gặp:

| Lệnh | Mục đích |
|---|---|
| `FUNCTION LOAD` | Nạp một library có tên, có thể hỗ trợ `REPLACE` |
| `FUNCTION LIST` | Liệt kê libraries/functions trên node |
| `FUNCTION LIST WITHCODE` | Xem source library nếu có quyền |
| `FUNCTION STATS` | Thống kê về function execution theo server |
| `FCALL` | Gọi function đã đăng ký, có thể ghi dữ liệu |
| `FCALL_RO` | Gọi function được đánh dấu chỉ đọc theo cơ chế hỗ trợ |
| `FUNCTION DUMP` | Xuất dữ liệu lưu functions ở dạng binary để di chuyển/backup có kiểm soát |
| `FUNCTION RESTORE` | Khôi phục dữ liệu function archive, với chính sách xung đột |
| `FUNCTION DELETE` | Xóa một library cụ thể |
| `FUNCTION FLUSH` | Xóa libraries/functions trên server: hành động phá hoại cần kiểm soát |

### 5.3. FCALL_RO khác FCALL

Function chỉ đọc có thể được đăng ký với cờ `no-writes` theo API Redis Functions, để dùng qua `FCALL_RO` trên những server hỗ trợ. Đây là khả năng thích hợp khi muốn thực hiện logic đọc trên replica mà không tạo write.

Nhưng đọc từ replica có thể **trễ hơn primary** do asynchronous replication, nên một lời gọi read-only thành công không tự bảo đảm dữ liệu mới nhất. Hơn nữa, function đọc vẫn có thể tốn CPU và chặn các thao tác khác nếu chạy quá lâu.

### 5.4. EVAL_RO khác EVAL

Trong các phiên bản Redis hỗ trợ (từ thế hệ Redis 7), `EVAL_RO` cung cấp cách gọi script **chỉ đọc**. Nó không phải cách để vượt ACL hay bí mật ghi vào replica. Những lệnh write từ script chỉ đọc sẽ bị giới hạn theo cơ chế của Redis.

Ứng dụng nên thể hiện rõ **đặc tính đọc/ghi** của script/function trong thiết kế, vì điều này ảnh hưởng route replica, quyền và cách đo consistency.

## 6. So sánh vòng đời: script cache và Function library

| Thuộc tính | EVAL/EVALSHA script | Redis Function |
|---|---|---|
| Code được đưa tới server qua | `EVAL` hoặc `SCRIPT LOAD` | `FUNCTION LOAD` |
| Cách gọi tối ưu | Digest qua `EVALSHA` | Tên qua `FCALL` |
| Đơn vị triển khai | Mã source đi kèm client/release | Library được deploy tới Redis |
| Tên nghiệp vụ | Tự quản lý bên client | Function name/library name |
| Vòng đời sau restart | **Không tin vào cache**, phải sẵn sàng load lại | Library được quản lý trong cơ chế lưu bền của Redis |
| Sau failover | Node mới có thể thiếu script trong cache | Replica được nhân bản library đã nhận; vẫn phải kiểm tra đồng bộ/failover |
| Rủi ro khi cache/library bị xóa | `NOSCRIPT` ở EVALSHA | `FCALL` báo function/library không tồn tại |
| Điều kiện ghi dữ liệu | Lua có thể đọc/ghi theo KEYS/ARGV | Function callback có thể đọc/ghi theo keys/args |
| Atomic execution | Có trong phạm vi script | Có trong phạm vi function |
| Rollback lỗi runtime | **Không** | **Không** |
| Quản lý phiên bản | Source/digest và chiến lược application release | Library/function names, FUNCTION LOAD REPLACE hoặc triển khai song song |
| Quản trị quyền | EVAL/SCRIPT theo ACL và key pattern | FUNCTION/FCALL theo ACL và key pattern |
| Bảo đảm exactly-once xuyên sự cố | Không tự có | Không tự có |

**Kết luận quan trọng:** Redis Functions giúp quản lý **vòng đời triển khai logic** thuận tiện hơn, nhưng không tự nâng tính đúng của một phép cập nhật thành transaction xuyên database hoặc khả năng khôi phục chắc chắn trong mọi failover.

## 7. Replication of effects: replica nhận gì khi script chạy?

Khi một Lua script hoặc Redis Function thực thi trên **primary** và tạo các thay đổi dữ liệu, Redis cần đưa những thay đổi ấy tới replica và persistence theo cơ chế replication/AOF.

Với Redis 7 trở lên, mô hình script replication dựa trên **effects**: những lệnh ghi do script thực thi được Redis tạo ra để nhân bản/lưu trữ theo cơ chế phù hợp, thay vì dựa vào việc replica tự chạy lại toàn bộ script như một đầu vào có thể bị nondeterministic.

Ví dụ script:

~~~lua
redis.call('DECR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return 'ok'
~~~

Về ý tưởng, primary phát sinh **hai thay đổi dữ liệu**; replica cần nhận tác động dữ liệu của lần chạy này để hội tụ state. Không nên tự giả định replica sẽ dùng `EVALSHA` trên cùng digest hoặc bắt buộc có script source trong script cache để nhận được write effects.

### 7.1. Hình dung luồng nhân bản

~~~mermaid
sequenceDiagram
    participant C as Java client
    participant P as Redis primary
    participant R as Redis replica
    participant D as AOF/RDB (theo cấu hình)
    C->>P: EVAL / FCALL
    Note over P: Thực thi logic và write effects
    P-->>C: Reply
    P->>R: Nhân bản thay đổi theo cơ chế Redis
    P->>D: Ghi/đưa vào persistence theo cấu hình
    Note over P,R: Thứ tự và thời điểm xác nhận không tự đồng nghĩa đồng bộ bền vững
~~~

**Sơ đồ chỉ mô tả quan hệ khái niệm**, không ấn định thứ tự vật lý rằng reply luôn đến trước khi Redis gửi dữ liệu replication/AOF. Hệ thống có nhiều cơ chế buffering, event loop và chính sách persistence.

### 7.2. Lịch sử phiên bản và sự khác biệt cần lưu ý

Các phiên bản Redis trước đây từng hỗ trợ những chế độ replication cho scripting khác nhau, gồm cả khả năng liên quan tới **script replication**. Trong các Redis hiện đại, nên dựa vào mô hình **replication of effects** được mô tả cho phiên bản thực tế; không sao chép những hướng dẫn cũ yêu cầu thay đổi chế độ replication trong Lua mà không kiểm tra compatibility.

Điểm nên đặt trong tài liệu vận hành là:

- Phiên bản Redis và cách cung cấp scripting/Functions.
- Khả năng nhân bản **write effects** sang replica.
- Cách **FUNCTION LOAD/restore** phân phối định nghĩa function, khác với write effects của `FCALL`.
- RPO, cấu hình AOF/RDB và xử lý failover.
- Script cache tại từng node có thể khác nhau; **không đồng bộ script cache** là điều kiện đúng dữ liệu của replication effects.

### 7.3. Replication bất đồng bộ vẫn có cửa sổ mất dữ liệu

Redis replication thường **bất đồng bộ**. Nếu primary phản hồi thành công nhưng fail ngay trước khi replica nhận một thay đổi, primary mới sau failover **có thể không có cập nhật đó**.

Đây là vấn đề về consistency/durability của dữ liệu, **không được giải quyết chỉ bằng chuyển từ EVALSHA sang FCALL**. Tương tự, việc library function đã được load ở primary chưa bảo đảm mọi replica có cùng library ngay tức thì nếu quá trình replication chưa bắt kịp.

Đối với hệ thống cần mức độ bền cao, phải thiết kế persistence/replication/acknowledgement, sao lưu, đối soát và cơ chế failover theo SLA thực tế.


## 8. Lưu trữ qua RDB, AOF và sự khác biệt của Functions

### 8.1. RDB và AOF giải quyết điều gì?

**RDB** ghi snapshot dữ liệu Redis theo những thời điểm được cấu hình. **AOF** ghi các thao tác thay đổi dữ liệu theo chính sách append/rewrite và flush/fdatasync phù hợp. Khi khôi phục, Redis xây lại trạng thái từ dữ liệu có thể sử dụng trong các tệp persistence.

Trong một Redis có Lua/Functions:

- **Write effects** của script/function góp phần thay đổi dataset, nên được phản ánh trong cơ chế RDB/AOF theo cấu hình và phiên bản Redis.
- **Script cache** của `EVAL`/`SCRIPT LOAD` là cache mã thực thi, không nên giả định được đưa vào RDB/AOF như một thư viện bền vững. Sau restart, ứng dụng phải sẵn sàng tải lại.
- **Function libraries** được Redis quản lý như thành phần có vòng đời bền vững, được tích hợp với cơ chế persistence/replication khi đã nạp thành công, khác cache mã script thông thường.

Điều này không có nghĩa cứ cấu hình RDB/AOF là **mọi** thao tác đã nhận reply đều chắc chắn có sau mọi crash. Phải xem tần suất snapshot, chính sách AOF fsync, tình trạng replication và cửa sổ sự cố.

### 8.2. Bảng so sánh theo sự kiện

| Sự kiện | EVAL/EVALSHA script cache | Redis Function library | Dữ liệu do logic đã ghi |
|---|---|---|---|
| Client disconnect, server còn chạy | Cache có thể còn, không bảo đảm mãi mãi | Library vẫn được quản lý tại server | Dữ liệu không mất chỉ vì client ngắt |
| Redis process restart | **Phải chuẩn bị cache miss/NOSCRIPT** | Có thể được phục hồi theo persistence hiện có | Phụ thuộc RDB/AOF và trạng thái bền vững |
| `SCRIPT FLUSH` | Cache script bị xóa theo lệnh | Không phải cơ chế xóa Functions | Dataset không tự bị xóa |
| `FUNCTION FLUSH` | Không phải cơ chế xóa EVAL cache | Xóa function libraries theo phạm vi lệnh | Key/value không tự bị xóa |
| Primary failover | New primary có thể thiếu script digest | Library cần đã được nhân bản tới replica/new primary | Có thể mất write chưa replicate |
| RDB/AOF restore | Client phải load lại script nếu cache trống | Library có thể được khôi phục từ snapshot/log phù hợp | Dữ liệu khôi phục tới mốc persistence |
| Thay script source | SHA thường thay đổi | Cần library/function version hoặc load/replace | Data cũ không tự migrate |
| Chuyển sang Cluster khác | Warm/load cache trên các node đích | Deploy/restore thư viện theo từng node/quy trình | Cần migration dữ liệu riêng |

**Điểm quan trọng:** library và dataset có thể ở các mốc khôi phục khác nhau nếu thao tác backup, copy file hoặc deploy thủ công không đồng bộ. Không nên chỉ copy một file mà chưa hiểu trạng thái và thứ tự khôi phục.

### 8.3. Ví dụ crash-window

Giả sử:

~~~text
T0: Primary nhận EVAL và cập nhật inventory.
T1: Redis trả kết quả thành công cho client.
T2: Primary bị crash trước khi cập nhật đạt điều kiện bền vững theo SLA.
T3: Redis khởi động từ snapshot cũ hoặc replica chưa bắt kịp.
~~~

Sau T3, tình trạng inventory có thể **không chứa cập nhật ở T0**. Redis Function không thay đổi sự thật này: Functions chỉ thay đổi cách quản lý code, không tự biến mọi write thành durable transaction.

Với dữ liệu không thể tái dựng, cần một nguồn giao dịch có thẩm quyền hoặc cấu hình/kiến trúc bảo đảm phù hợp với rủi ro chấp nhận được. Với cache, có thể chọn rebuild từ database khi mất dữ liệu.

### 8.4. FUNCTION DUMP và FUNCTION RESTORE

Redis có lệnh:

~~~text
FUNCTION DUMP
FUNCTION RESTORE <binary-payload> [FLUSH|APPEND|REPLACE]
~~~

`FUNCTION DUMP` xuất dữ liệu functions dưới dạng **binary payload**. Đây không phải một chuỗi JSON/human-readable, và không phải cơ chế sao lưu key/value thông thường. `FUNCTION RESTORE` có các chính sách quản lý library trùng tên/thư viện đã tồn tại theo phiên bản lệnh.

Các nguyên tắc:

1. Không copy phần output binary trực tiếp vào terminal hay tài liệu làm mất byte.
2. Lưu archive trong kho artifact/backup có quyền và mã hóa phù hợp.
3. Kiểm tra compatibility với Redis version và cú pháp restore.
4. Trên môi trường đã có libraries, xác định rõ xung đột và dùng `FLUSH`/`APPEND`/`REPLACE` đúng ý đồ; **không** khôi phục mù quáng vào production.
5. Thử restore trên staging/backup sandbox trước khi áp dụng chính thức.
6. Backup function libraries **không** thay thế backup dataset, schema nguồn và lịch sử release.

Không chạy `FUNCTION FLUSH` rồi `FUNCTION RESTORE` trên hệ thống đang phục vụ request chỉ để thử archive.

## 9. Từ Lua script sang Redis Function: một ví dụ thực tế

Mục tiêu: đăng ký user vào lớp mà không giảm số chỗ khi user đã đăng ký, không vượt số ghế còn lại.

Dữ liệu:

~~~text
KEYS[1] = course:{redis101}:remaining  (String integer, đã khởi tạo)
KEYS[2] = course:{redis101}:enrolled   (Set user IDs)
ARGV[1] = stableUserId
~~~

Cả hai key có cùng hash tag `{redis101}`, nên nằm cùng slot nếu dùng Redis Cluster.

### 9.1. Phiên bản Lua script truyền theo EVAL

~~~lua
-- KEYS[1] remaining, KEYS[2] enrolled
-- ARGV[1] stableUserId
local remainingKey = KEYS[1]
local enrolledKey = KEYS[2]
local userId = ARGV[1]

if redis.call('TYPE', remainingKey).ok ~= 'string' then
  return redis.error_reply('MISSING_OR_INVALID_REMAINING')
end

local memberType = redis.call('TYPE', enrolledKey).ok
if memberType ~= 'set' and memberType ~= 'none' then
  return redis.error_reply('INVALID_ENROLLED_TYPE')
end

local raw = redis.call('GET', remainingKey)
local n = tonumber(raw)
if not n or n < 0 or n % 1 ~= 0 then
  return redis.error_reply('INVALID_REMAINING_VALUE')
end

if not userId or userId == '' then
  return redis.error_reply('INVALID_USER_ID')
end

if redis.call('SISMEMBER', enrolledKey, userId) == 1 then
  return {0, n} -- đã đăng ký, không ghi
end

if n == 0 then
  return {1, n} -- hết chỗ, không ghi
end

redis.call('DECR', remainingKey)
redis.call('SADD', enrolledKey, userId)
return {2, n - 1} -- thành công
~~~

Điều kiện được kiểm tra **trước write**, hạn chế khả năng gây partial side effect do dữ liệu sai kiểu. Tuy nhiên, đây vẫn là ví dụ lab: production cần giới hạn ID, xác thực tenant, đảm bảo invariant và xử lý dữ liệu từ các nguồn khác. Khi đã bắt đầu ghi, Redis không tự rollback nếu gặp một lỗi runtime bất ngờ.

Quy ước mã kết quả:

| Mã | Ý nghĩa | Số chỗ bị giảm? |
|---:|---|---|
| `0` | User đã có trong Set | Không |
| `1` | Hết chỗ | Không |
| `2` | Đăng ký mới thành công | Có, giảm 1 |

Lỗi reply là nhóm lỗi khác ba mã trạng thái trên; ứng dụng phải parse rõ.

### 9.2. Chuyển thành Function library version 1

Với Redis Functions, cần định nghĩa library và đăng ký function:

~~~lua
#!lua name=course_enrollment_v1

redis.register_function('reserve_course_v1', function(keys, args)
  if #keys ~= 2 or #args ~= 1 then
    return redis.error_reply('INVALID_ARGUMENTS')
  end

  local remainingKey = keys[1]
  local enrolledKey = keys[2]
  local userId = args[1]

  if not userId or userId == '' then
    return redis.error_reply('INVALID_USER_ID')
  end

  if redis.call('TYPE', remainingKey).ok ~= 'string' then
    return redis.error_reply('MISSING_OR_INVALID_REMAINING')
  end

  local memberType = redis.call('TYPE', enrolledKey).ok
  if memberType ~= 'set' and memberType ~= 'none' then
    return redis.error_reply('INVALID_ENROLLED_TYPE')
  end

  local n = tonumber(redis.call('GET', remainingKey))
  if not n or n < 0 or n % 1 ~= 0 then
    return redis.error_reply('INVALID_REMAINING_VALUE')
  end

  if redis.call('SISMEMBER', enrolledKey, userId) == 1 then
    return {0, n}
  end
  if n == 0 then
    return {1, n}
  end

  redis.call('DECR', remainingKey)
  redis.call('SADD', enrolledKey, userId)
  return {2, n - 1}
end)
~~~

Sự khác biệt chủ đạo:

- Source phải được **deploy** một lần vào Redis bằng `FUNCTION LOAD`.
- Client gọi tên function đã đăng ký, không truyền Lua source mỗi request.
- Library được Redis quản lý để replication/persistence như đã phân tích.
- Function name `reserve_course_v1` và library `course_enrollment_v1` có version giúp canary/rollback.
- Code vẫn phải kiểm soát type/branch và không có tự động rollback sau write.

### 9.3. Gọi function đã được nạp

Sau khi deployment đã kiểm tra thư viện trên Redis lab:

~~~redis
SET app:lab:course:{redis101}:remaining 1
DEL app:lab:course:{redis101}:enrolled
FCALL reserve_course_v1 2 app:lab:course:{redis101}:remaining app:lab:course:{redis101}:enrolled u42
FCALL reserve_course_v1 2 app:lab:course:{redis101}:remaining app:lab:course:{redis101}:enrolled u42
FCALL reserve_course_v1 2 app:lab:course:{redis101}:remaining app:lab:course:{redis101}:enrolled u43
GET app:lab:course:{redis101}:remaining
SMEMBERS app:lab:course:{redis101}:enrolled
~~~

Kỳ vọng:

1. User `u42` đầu tiên nhận mã `2`; remaining từ 1 về 0.
2. Gọi lại với cùng user trả `0`, không giảm thêm.
3. User `u43` gặp hết chỗ, trả `1`.
4. Remaining bằng `0`; Set chỉ chứa `u42`.

Trong production, `SMEMBERS` có thể tốn chi phí lớn; ví dụ dùng Set nhỏ và chỉ dành cho lab.

### 9.4. Hạn chế của ví dụ: retry và version dữ liệu

Việc gửi lại `FCALL reserve_course_v1` với **cùng user** được bảo vệ ở phạm vi Set membership, nhưng nếu người dùng rút đăng ký rồi yêu cầu retry cũ, invariant có thể khác. Nếu muốn exactly-once **theo requestId**, phải lưu requestId/response trong cùng phạm vi atomicity, với vòng đời và TTL rõ ràng.

Đừng coi `{userId}` luôn là idempotency key đủ mạnh cho mọi workflow. Ví dụ hệ thống thanh toán có nhiều đơn của cùng user nên cần idempotency gắn với request hoặc đơn hàng, không chỉ danh tính.

## 10. Release/versioning: triển khai và rollback không downtime

### 10.1. Vì sao phải version function?

Khi sửa function đã phục vụ traffic, có thể có nhiều phiên bản ứng dụng Java chạy song song trong quá trình rolling deploy. Nếu thay đổi ý nghĩa tham số hoặc mã trả về dưới cùng một tên, client cũ có thể giải thích sai kết quả.

Một quy tắc đơn giản:

~~~text
Library v1: course_enrollment_v1
Function v1: reserve_course_v1

Library v2: course_enrollment_v2
Function v2: reserve_course_v2
~~~

Function names cần là **duy nhất** trong tập functions mà Redis quản lý. Đặt tên rõ phiên bản giúp deploy song song và chỉ chuyển client v2 sau khi library v2 đã sẵn sàng.

Nếu code thay đổi nội bộ nhưng API/semantics hoàn toàn tương thích, có thể cân nhắc `FUNCTION LOAD REPLACE` trên một library hiện có, nhưng thao tác ấy **có thể thay toàn bộ nội dung library**. Phải biết tất cả function đang được gọi, versioning policy và cách rollout để không làm client đang chạy mất function.

### 10.2. Quy trình triển khai an toàn theo giai đoạn

<escape>**Giai đoạn 0 — Chuẩn bị:**</escape>

- Đặt source Lua và metadata release cùng mã ứng dụng hoặc trong artifact repository được kiểm soát.
- Version source library, hợp đồng `KEYS`/`ARGV`, mã reply, schema và quyền cần thiết.
- Unit test các nhánh: key thiếu, sai type, hết chỗ, duplicate, counter bất hợp lệ, nhiều client đồng thời.
- Xác định Redis version, bản phân phối, topology standalone/Cluster, ACL và khả năng `FUNCTION LOAD`.

<escape>**Giai đoạn 1 — Staging:**</escape>

- Nạp library v2 trong Redis test/staging với quyền deploy được phê duyệt.
- Xác minh `FUNCTION LIST`, `FUNCTION STATS` và `FCALL` trên các key lab.
- Chạy load/concurrency test và kiểm tra invariant, p95/p99, tỷ lệ lỗi.
- Thử restart/failover có kiểm soát theo mô hình persistence và replication tương ứng.

<escape>**Giai đoạn 2 — Deploy server trước client:**</escape>

- Với Cluster, đảm bảo mọi primary có thể nhận request dùng function đã được nạp/library tương thích.
- Kiểm tra replica/failover plan và xác nhận không có node nào thiếu v2 theo ngưỡng readiness.
- Không chuyển lưu lượng Java sang v2 khi chưa có bằng chứng rằng mọi đích thực thi cần thiết có v2.

<escape>**Giai đoạn 3 — Canary:**</escape>

- Bật một tỷ lệ nhỏ request gọi `reserve_course_v2` qua feature flag.
- Giám sát error, latency, invariant, trạng thái dữ liệu, replication lag và timeout.
- Giữ v1 hoạt động để có rollback nhanh về client route.

<escape>**Giai đoạn 4 — Cutover:**</escape>

- Tăng traffic v2 sau khi tiêu chí nghiệm thu PASS.
- Giám sát cả clients cũ trong cửa sổ rolling deployment.
- Có kế hoạch phản ứng với function bị thiếu ở node sau failover.

<escape>**Giai đoạn 5 — Cleanup:**</escape>

- Chỉ xóa library v1 khi chắc chắn không còn client/cron/job nào dùng nó.
- Lưu artifact để audit hoặc rollback theo chính sách.
- Không dùng `FUNCTION FLUSH` nếu chỉ muốn thu hồi một library cụ thể.

### 10.3. So sánh thay đổi script với thay đổi function

| Mục | Script dùng EVALSHA | Functions |
|---|---|---|
| Mang mã phiên bản mới vào hệ thống | Deploy Java artifact/source mới, có thể preload `SCRIPT LOAD` | Deploy library mới bằng `FUNCTION LOAD` |
| Client chọn phiên bản | Chọn SHA/source tương ứng | Gọi function name v1/v2 |
| Một node chưa có code | `NOSCRIPT`, client có thể gửi source tương ứng | `FCALL` lỗi thiếu function; cần quy trình nạp/khôi phục |
| Rollback | Đổi Java/client về source/SHA cũ | Đổi client về function v1 còn tồn tại |
| Xóa phiên bản cũ | Có thể để cache tự quản lý hoặc flush theo quy trình | `FUNCTION DELETE library` khi không còn phụ thuộc |
| Quyền quản lý | Không nhất thiết cần deploy admin mỗi request; EVAL vẫn theo ACL | Nạp/thay library là thao tác deploy có quyền |
| Rủi ro compatibility | SHA cũ/mới đều có thể được gọi | Function name/schema/reply version phải tương thích |

**Không dùng fallback âm thầm** từ function v2 sang v1 nếu dữ liệu đã migrate và semantic của v1 không còn an toàn. Fallback chỉ đúng khi được thiết kế như một đường rollback hợp lệ cho trạng thái dữ liệu hiện thời.

### 10.4. Rollback code khác rollback dữ liệu

Nếu v2 đã ghi schema mới hoặc làm thay đổi ý nghĩa key, chỉ việc chuyển `FCALL reserve_course_v1` không chắc bảo đảm đúng. Phải lập kế hoạch migration data v1/v2, rollback window, compatibility reader/writer và kiểm tra key contract.

Đối với thay đổi lớn, nên dùng key version hoặc revision rõ ràng, tránh ghi đè dữ liệu v1 theo cách client cũ không đọc được.

## 11. Redis Cluster: thư viện, script cache và key slot

Redis Cluster phân chia key trên nhiều hash slot. Một script hoặc function chạy trên một node không phải transaction toàn cluster. Khi thao tác nhiều key trong một lần thực thi, các key cần được định tuyến hợp lệ và thường phải **cùng slot**.

Ví dụ:

~~~text
app:lab:course:{redis101}:remaining
app:lab:course:{redis101}:enrolled
                ^------^
                 cùng hash tag
~~~

Kiểm tra hash slot khi đang kết nối Redis Cluster:

~~~redis
CLUSTER KEYSLOT app:lab:course:{redis101}:remaining
CLUSTER KEYSLOT app:lab:course:{redis101}:enrolled
~~~

Hai kết quả phải khớp nhau. Trong `EVAL`/`FCALL`, khai báo rõ **toàn bộ key** qua danh sách `KEYS`, không tự tạo tên key động tùy tiện trong Lua rồi truy cập các slot khác.

### 11.1. Deploy Function library qua các node

Trong một hệ thống Cluster, ứng dụng có thể gửi `FCALL` cho key ở những slot khác nhau, nên cần đảm bảo function tương ứng **đã có ở các primary có thể xử lý các slot đó**. Việc nạp library vào một primary đơn lẻ không phải bằng chứng nó đã có trên mọi primary khác.

Một quy trình deploy phù hợp cần:

1. Liệt kê các primary/shard theo công cụ quản trị Cluster được cấp quyền.
2. Nạp hoặc xác nhận library trên **mọi primary liên quan** theo quy trình triển khai đã được duyệt.
3. Kiểm tra tình trạng library trên các node và replica cần phục vụ failover.
4. Chạy smoke test `FCALL` với key lab ở các slot đại diện.
5. Có cơ chế reconcile sau thêm node, thay node hoặc failover.
6. Đảm bảo client Redis Cluster định tuyến lệnh bằng danh sách key chính thức.

Không gom tất cả key doanh nghiệp vào một hash tag toàn cục để tiện cho Lua; làm thế có thể gây hotspot và mất khả năng phân tán.

### 11.2. Cache SHA là đặc tính của mỗi node

Ngay cả khi một SHA đã chạy trên node A, nó có thể chưa được biết đến ở node B. Ứng dụng dùng `EVALSHA` trong Cluster phải chuẩn bị xử lý `NOSCRIPT` **trên node đích**, không dựa vào một global flag “scriptLoaded=true”.

`SCRIPT EXISTS` hỏi một node cụ thể. Với Cluster, metadata của client phải gắn với topology/nodes hoặc đơn giản xử lý `NOSCRIPT` bằng source luôn có sẵn.

### 11.3. Replica có thể chưa nhận library mới

Function library được nhân bản theo cơ chế Redis, nhưng replication thường bất đồng bộ. Nếu failover xảy ra sát sau `FUNCTION LOAD`, cần xác minh **node trở thành primary mới đã nhận library**. Đừng giả định thay primary luôn giữ được mọi deployment vừa được xác nhận ở primary cũ.

Một smoke test sau failover có thể kiểm tra `FUNCTION LIST` và chạy function trên key thử nghiệm; trong production, không dùng key nghiệp vụ thật để probe ghi.

## 12. Java/Jedis: gọi script và function an toàn

### 12.1. Mẫu Java cho EVAL khi cần source ngay

Ví dụ Jedis dùng lệnh `EVAL` để tăng một counter nếu đang dưới giới hạn, với một key và mã Lua nhúng ngắn:

~~~java
import java.util.List;
import redis.clients.jedis.Jedis;

public class LuaCounterExample {
    private static final String KEY = "app:lab:lua:java:counter";

    private static final String LUA =
        "local raw = redis.call('GET', KEYS[1]); " +
        "if not raw then return -1 end; " +
        "local n = tonumber(raw); " +
        "if not n then return redis.error_reply('invalid counter') end; " +
        "if n >= tonumber(ARGV[1]) then return 0 end; " +
        "redis.call('INCR', KEYS[1]); return 1";

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(KEY, "0");

            Object result = jedis.eval(
                LUA,
                List.of(KEY),
                List.of("3")
            );

            System.out.println(result);   // 1
            System.out.println(jedis.get(KEY)); // "1"

            jedis.del(KEY);
        }
    }
}
~~~

Ý nghĩa kết quả:

- `1`: đã tăng counter.
- `0`: đạt giới hạn nên không tăng.
- `-1`: key chưa được khởi tạo.

Đây là **mã minh họa** của Jedis với các overload thường gặp. API của Jedis có thể khác tùy phiên bản; cần kiểm tra dependency thực tế.

### 12.2. EVALSHA + NOSCRIPT fallback

Một client thường ưu tiên gọi `EVALSHA` để tránh gửi lại source. Luồng khái niệm:

~~~text
source = lấy script Lua từ artifact release (không lấy từ Redis)
sha = SHA1(source) hoặc kết quả SCRIPT LOAD

try:
    EVALSHA sha numkeys keys args
catch NOSCRIPT:
    EVAL source numkeys keys args

Nếu là network timeout:
    KHÔNG tự đồng nhất với NOSCRIPT
    Kiểm tra idempotency trước khi retry nghiệp vụ
~~~

Điểm cốt lõi: lỗi `NOSCRIPT` xác nhận server **không có mã theo SHA** để chạy; lỗi timeout không xác nhận script có được thực thi hay không. Vì vậy fallback source ở `NOSCRIPT` thông thường hợp lý, còn retry tác động nghiệp vụ sau timeout phải có kiểm soát.

Một Java client có thể tự quản lý script load/retry, nhưng thư viện không tự bảo đảm exactly-once cho event. Khi cần idempotency, sử dụng request ID và trạng thái đã xử lý trong cùng phạm vi atomicity.

### 12.3. FCALL qua Java

Đối với Functions, ứng dụng gửi tên function, danh sách key và arguments. Dạng ý niệm:

~~~text
functionName = "reserve_course_v1"
keys = [
  "app:lab:course:{redis101}:remaining",
  "app:lab:course:{redis101}:enrolled"
]
args = ["u42"]

FCALL functionName 2 keys[0] keys[1] args[0]
~~~

Khi dùng Jedis, tham khảo overload `fcall` hoặc API command tương ứng **của phiên bản đang dùng**; không tự giả định mọi Jedis có cùng chữ ký `fcall`. Client Redis Cluster cần nhận đúng key list để route lệnh.

Nếu `FCALL` báo function không tồn tại, nên coi là lỗi **deployment/readiness**, không tự động chạy `FUNCTION LOAD` bằng tài khoản ứng dụng thường ở giữa request. Deployment privilege và runtime privilege nên được tách.

### 12.4. Khởi động và health check của ứng dụng

Một readiness check có thể:

1. Xác minh endpoint, auth/TLS và Redis version phù hợp.
2. Kiểm tra khả năng `FCALL`/`FUNCTION LIST` nếu ứng dụng cần Functions.
3. Xác minh thư viện/function theo tên version đã triển khai trên các primary đích.
4. Đối chiếu response schema bằng một function **read-only** khi được phép.
5. Không viết lên key production trong health check.
6. Nếu function bắt buộc nhưng chưa sẵn sàng, **fail fast** hoặc giữ service chưa nhận traffic thay vì gọi v1 ngẫu nhiên.

Với script `EVALSHA`, health check không nhất thiết phải warm cache mọi node; quan trọng là source đã được đóng gói trong ứng dụng và cơ chế `NOSCRIPT` được kiểm thử đầy đủ.


## 13. Quyền, an toàn và giới hạn logic phía server

### 13.1. Phân biệt quyền deploy và quyền runtime

Một môi trường production thường có hai vai trò:

- **Deployment/maintenance:** nạp hoặc thay đổi thư viện bằng `FUNCTION LOAD`, xóa/thay library, backup/restore theo quy trình.
- **Runtime:** gọi `EVALSHA`/`EVAL` hoặc `FCALL`/`FCALL_RO` trên những key được phép.

Không cấp tài khoản quản trị Redis cho mọi service Java chỉ vì cần gọi `FCALL`. Redis ACL có thể giới hạn command và key pattern, và cách kiểm tra quyền khi logic Lua gọi các lệnh Redis nội bộ cần được kiểm thử trên bản phân phối thực tế.

Một số lệnh đọc trạng thái có thể bị ACL chặn:

~~~redis
ACL WHOAMI
FUNCTION LIST
FUNCTION STATS
~~~

Nếu nhận `NOPERM`, không mặc định chức năng bị thiếu; xác minh chính sách quyền qua quản trị viên. Không dùng mật khẩu admin, `ACL SETUSER` hay `FUNCTION LOAD` ngay trong request bình thường để “sửa” vấn đề thiếu quyền.

### 13.2. Chỉ truy cập các key được khai báo

Ở `EVAL` và `FCALL`, các key phải được truyền qua danh sách key chính thức. Không tạo tên key động trong Lua từ argument rồi truy cập slot khác:

~~~lua
local userId = ARGV[1]
local dynamicKey = 'user:' .. userId .. ':balance'
return redis.call('GET', dynamicKey) -- key chưa được khai báo qua KEYS
~~~

Thay bằng việc ứng dụng xác định đúng key đã kiểm tra namespace/tenant rồi truyền qua `KEYS[1]`. Với Redis Cluster, ràng buộc cùng hash slot áp dụng cho những key cần thao tác atomically trên một node.

### 13.3. Read-only Functions và replica

Một thư viện Functions chỉ đọc có thể đăng ký cờ `no-writes`:

~~~lua
#!lua name=lab_reader_v1

redis.register_function{
  function_name = 'lab_get_counter_v1',
  callback = function(keys, args)
    if #keys ~= 1 then
      return redis.error_reply('one key required')
    end
    return redis.call('GET', keys[1])
  end,
  flags = {'no-writes'}
}
~~~

Sau khi library được nạp ở Redis hỗ trợ và ACL cho phép:

~~~redis
FCALL_RO lab_get_counter_v1 1 app:lab:function:counter
~~~

Function `no-writes` không được dùng để lén thực hiện write ở replica. Cần nhớ replica thường nhận dữ liệu **bất đồng bộ**, nên một kết quả đọc từ replica có thể stale; không dùng read-only function trên replica để ra quyết định đặt ghế cần state mới nhất.

### 13.4. Script chạy lâu có thể làm ngưng trệ server

Script/Function chạy Lua với vòng lặp lớn hoặc nhiều lệnh trên tập dữ liệu khổng lồ có thể chặn các request khác. Những lệnh như `SCRIPT KILL`, `FUNCTION KILL` có giới hạn, đặc biệt sau khi script đã ghi dữ liệu; không mặc định có thể hủy đoạn logic đang chạy mà vẫn bảo toàn dữ liệu.

Các biện pháp cần thiết:

1. Giới hạn số key, số phần tử, kích thước argument và vòng lặp.
2. Tránh quét toàn bộ keyspace hoặc duyệt nhiều triệu member trong script.
3. Kiểm tra type/schema và mọi tiền điều kiện **trước write**.
4. Có code review, test tải và giám sát latency khi phát hành.
5. Đẩy tác vụ dài như HTTP, email hoặc báo cáo sang ứng dụng/queue thay vì Lua.

## 14. CI/CD: quản lý source và chất lượng release

### 14.1. Một release phải có hợp đồng rõ ràng

Ví dụ metadata đặt cùng artifact của ứng dụng/deployment:

~~~text
Release:             course-enrollment-2.1
Redis compatibility: bản phân phối + version đã test
Library:             course_enrollment_v2
Function:            reserve_course_v2
Input:               KEYS[1]=remaining, KEYS[2]=enrolled, ARGV[1]=userId
Output:              [code, remaining], code=0/1/2
Side effects:        DECR remaining và SADD enrolled khi đủ điều kiện
Invariant:           remaining >= 0; user không đăng ký trùng
Cluster:             hai key có cùng hash slot
Rollback:            v1 vẫn tồn tại và schema tương thích
~~~

SHA của script source hoặc checksum của Function library hữu ích để truy vết bản build. Nhưng SHA **không tự mô tả semantics** và tên function version cũng không tự chứng minh server đang chạy đúng source của release.

### 14.2. Các bước kiểm thử trước triển khai

| Bước | Cần xác nhận |
|---|---|
| Review Lua | Không có truy cập key động, vòng lặp không bị chặn |
| Test case | Key thiếu/sai type, duplicate, hết chỗ, input không hợp lệ |
| Concurrency | Nhiều client cạnh tranh, invariant không bị vi phạm |
| Cluster | Các key cùng slot, library đã có trên các primary cần thiết |
| ACL | Runtime chỉ có quyền gọi function/lệnh/key theo contract |
| Persistence | Restart từ cấu hình RDB/AOF thực tế và kiểm tra code/data |
| Failover | Thư viện có trên primary mới; xử lý cửa sổ replication lag |
| Latency | p95/p99 script runtime, CPU, QPS và contention |
| Rollback | v1 hoạt động trên dữ liệu có thể quay lui; chưa bị xóa quá sớm |
| Observability | Cảnh báo NOSCRIPT, missing function, lỗi và timeout |

### 14.3. Tránh 100 ứng dụng cùng deploy Functions lúc khởi động

Nếu mỗi Java pod tự chạy `FUNCTION LOAD REPLACE` khi start, nhiều pod có thể cùng thay library, gây tranh chấp, khác biệt version và khó kiểm soát rollout.

Cách tiếp cận tốt hơn:

1. Deployment controller/ops có quyền nạp library.
2. Xác minh từng primary/shard đã nhận đúng version.
3. Chạy integration test với key thử nghiệm.
4. Chuyển application v2 sang ready/canary.
5. Giữ library v1 cho đến khi tất cả client cũ đã rời khỏi luồng.
6. Chỉ cleanup thư viện cũ sau khi hết rollback window.

`FUNCTION LOAD REPLACE` cần được review giống một thay đổi code server-side; nó có thể loại bỏ hoặc thay đổi function trong library hiện có.

## 15. Lỗi thực tế và hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Phương án |
|---|---|---|
| `EVALSHA` trả `NOSCRIPT` | Cache trên node đích thiếu digest | Gửi source qua EVAL/SCRIPT LOAD |
| `FCALL` báo function không tồn tại | Library chưa deploy, sai tên/version, failover | Xác minh FUNCTION LIST và release inventory |
| `FUNCTION LOAD` báo trùng library | Library cùng tên đang tồn tại | Deploy version riêng hoặc REPLACE có kiểm soát |
| Runtime `NOPERM` | ACL không cho phép lệnh/key | Phân quyền đúng, không dùng admin mặc định |
| `CROSSSLOT` | Keys thuộc các slot khác nhau | Hash tag theo aggregate boundary |
| Script báo lỗi sau write | Không có automatic rollback | Validate trước write, reconcile dữ liệu |
| Java nhận timeout | Reply mất, có thể đã áp dụng write | Idempotency, tránh retry mù |
| Replica có code nhưng dữ liệu cũ | Replication lag hoặc persistence state cũ | Đối chiếu INFO replication/persistence |
| Function missing sau failover | Replica chưa nhận code hoặc topology chưa reconcile | Deploy verification trên primary mới |
| Client v2 parse sai reply | Hàm mới đổi response schema | Version reply, backward compatibility |
| Script chậm làm p99 tăng | Script CPU-bound hoặc duyệt nhiều phần tử | Giới hạn input/loop, benchmark |
| Function cũ bị xóa sớm | Cleanup trước khi clients drain | Kiểm tra caller, rollback window |
| Redis restart làm EVALSHA lỗi | Tưởng script cache bền vững | Cài NOSCRIPT fallback |
| Redis restart làm dữ liệu thay đổi | RDB/AOF chưa theo kịp theo SLA | Cấu hình persistence/backup, đối soát |
| Multi-key script lỗi | Chỉ khai báo thiếu KEYS hoặc khác slot | Khai báo toàn bộ key, kiểm tra CLUSTER KEYSLOT |

### 15.1. NOSCRIPT không giống timeout

`NOSCRIPT` xác nhận **server không có mã nguồn cache theo SHA để thực thi lệnh EVALSHA đó**. Fallback bằng source lúc này khác với retry một lời gọi đã chạy nhưng mất phản hồi.

Khi gặp **network timeout**, client không chắc server đã áp dụng thay đổi hay chưa. Không được tự gọi lại `INCR`, `DECR` hoặc một function thanh toán non-idempotent chỉ vì thấy timeout. Phải có requestId/idempotency và trạng thái đối soát.

### 15.2. Code availability không giống data replication state

Một node có thể đã có library đúng version nhưng chưa nhận write dữ liệu mới nhất; hoặc đã có dữ liệu tương đối đầy đủ nhưng thiếu function vừa deploy. Do đó theo dõi riêng:

- **Availability/version của mã** trên primary/replica liên quan.
- **Replication/persistence state của dữ liệu** theo SLA.

Một `FUNCTION LIST` trả đúng không chứng minh dữ liệu đã sync, và một `GET` thành công không chứng minh mọi function đã deploy.

## 16. Giám sát vận hành và chỉ số nên đo

Nếu tài khoản được quyền, có thể kiểm tra:

~~~redis
INFO server
INFO replication
INFO persistence
INFO commandstats
INFO memory
FUNCTION LIST
FUNCTION STATS
SLOWLOG GET 10
LATENCY LATEST
~~~

| Lệnh/nguồn | Điều cần xem |
|---|---|
| `INFO server` | Redis version, mode, thông tin process |
| `INFO replication` | Primary/replica state, lag và kết nối |
| `INFO persistence` | Trạng thái RDB/AOF, save/rewrite, lỗi |
| `INFO commandstats` | Tần suất và thời gian thực thi các nhóm lệnh |
| `FUNCTION LIST` | Library và function có ở node hay không |
| `FUNCTION STATS` | Trạng thái/thống kê cơ chế Functions |
| `SLOWLOG` | Thời gian xử lý lệnh ở Redis vượt ngưỡng |
| `LATENCY LATEST` | Sự kiện latency khi monitor đã được cấu hình |
| Java client metrics | RTT, pool wait, retry count, lỗi, p95/p99 |

`SLOWLOG` không tính thời gian mạng, connection pool hoặc chuẩn bị request phía Java. Một request chậm có thể do client pool, failover, Redis CPU, persistence hoặc Lua chạy lâu.

Các metric nên bổ sung: tỉ lệ `NOSCRIPT` theo node; số lỗi thiếu function; số primary xác nhận đúng library version; `FCALL` latency; thời gian script chạy; lỗi dữ liệu sau failover; số request bị retry; và số lần invariant bị vi phạm.

Không log tham số nhạy cảm vào hệ thống observability một cách vô ý. `MONITOR` kéo dài trên hệ thống nhiều traffic có thể tạo overhead và lộ dữ liệu.


## 17. Kế hoạch thử restart, failover và rollback

Những bước dưới đây là **kịch bản kiểm thử staging/lab**, không phải hướng dẫn restart production chưa được phê duyệt.

### 17.1. Thử EVALSHA sau cache miss

1. Chuẩn bị một script Lua đơn giản và gọi `SCRIPT LOAD` trên Redis lab, ghi lại digest.
2. Gọi `SCRIPT EXISTS sha` và xác nhận script có trên node đang thử.
3. Gọi `EVALSHA sha ...`, đối chiếu kết quả dữ liệu.
4. Chỉ trên instance thử nghiệm, chạy `SCRIPT FLUSH` hoặc restart Redis theo quy trình đã chuẩn bị.
5. Thử `SCRIPT EXISTS sha` / `EVALSHA sha ...` lần nữa; có thể nhận `NOSCRIPT`.
6. Dùng source để `EVAL` hoặc `SCRIPT LOAD` lại, xác nhận chương trình phục hồi.
7. Kiểm tra data còn hay mất **theo RDB/AOF**, tách khỏi kết luận về script cache.

Không dùng `SCRIPT FLUSH` trên instance có ứng dụng khác đang dựa vào EVALSHA.

### 17.2. Thử Functions qua restart

1. Trên staging có cấu hình persistence đã biết, nạp `lab_counter_v1` theo deployment process.
2. Kiểm tra `FUNCTION LIST`, gọi `FCALL`, đọc counter.
3. Restart Redis staging có kiểm soát.
4. Kiểm tra function library và dữ liệu sau khôi phục theo snapshot/log thực tế.
5. So sánh với một lab khác **không bật persistence** nếu muốn thấy tác động của cấu hình; không khẳng định library bất tử trong mọi deployment.
6. Báo cáo khoảng thời gian/mốc persistence, version source và số liệu đối chiếu.

### 17.3. Thử failover có replication lag

1. Dựng primary + replica trong lab, quan sát `INFO replication`.
2. Deploy Function v2 lên primary qua quy trình đã được phép.
3. Chờ tiêu chí readiness của replica, ghi nhận độ trễ.
4. Phát sinh một số thao tác `FCALL`, đồng thời lưu request ID và kết quả kỳ vọng.
5. Thực hiện failover **chỉ ở lab**.
6. Kiểm tra library và data trên primary mới, chạy smoke test.
7. Đối chiếu những write sát thời điểm failover để tìm cửa sổ mất dữ liệu.
8. Xác minh cách client phát hiện primary mới và xử lý timeout không làm double-write.

Điểm đánh giá là **khả năng code + dữ liệu được phục hồi theo thiết kế**, không phải chỉ `PING` trả `PONG`.

### 17.4. Thử rollback v2 về v1

1. Triển khai `course_enrollment_v1` và `course_enrollment_v2` song song với function names khác nhau.
2. Cho một phần request test gọi v2 qua feature flag.
3. Đối chiếu invariant, schema, mã trả về, latency.
4. Đổi flag về v1 khi dữ liệu còn tương thích.
5. Xác nhận không còn client/job dùng v2 trước khi cleanup.
6. Chỉ dùng `FUNCTION DELETE` với **library chỉ định**, không `FUNCTION FLUSH` toàn bộ.
7. Giữ source và kiểm chứng dữ liệu sau rollback.

Rollback **logic** không tự undo những thay đổi dữ liệu v2 đã ghi. Nếu v2 đã chuyển schema, cần kế hoạch migration/compatibility riêng.

## 18. Bài thực hành

Làm trên Redis học tập và chỉ dùng key có prefix `app:lab:`. Đối với các bước restart/failover/flush, cần môi trường staging riêng, không tác động Redis dùng chung.

### Bài 1 — Phân biệt cache, library và dataset

Tạo một bảng ba cột: script cache, Function library, key/value. Với các sự kiện **client disconnect**, **restart**, **SCRIPT FLUSH**, **FUNCTION FLUSH** và **failover**, ghi điều gì có thể thay đổi ở mỗi cột.

**Yêu cầu:** giải thích vì sao các sự kiện không tương đương nhau và sự tồn tại của một SHA không chứng minh dữ liệu đã được lưu bền.

### Bài 2 — SCRIPT LOAD, EXISTS và EVALSHA

~~~redis
SET app:lab:lua:ex2 0
SCRIPT LOAD "return redis.call('INCR', KEYS[1])"
~~~

Lấy SHA thực từ output rồi gọi `SCRIPT EXISTS` và `EVALSHA` bằng SHA đó.

**Yêu cầu:** mô tả fallback khi NOSCRIPT, phân biệt với timeout khi reply bị mất. Không dùng chữ `<sha>` nguyên văn làm digest.

### Bài 3 — Function library có version

Nạp thư viện mẫu `lab_counter_v1` trên Redis lab có Functions. Chạy:

~~~redis
SET app:lab:function:counter 0
FCALL lab_inc_one_v1 1 app:lab:function:counter
FUNCTION LIST
FUNCTION STATS
GET app:lab:function:counter
~~~

**Yêu cầu:** xác định library name khác function name, kiểm tra mã đã deploy và data đã thay đổi. Không nạp Function nếu Redis/ACL hiện tại không hỗ trợ.

### Bài 4 — So sánh code replication với write effects

Một script thực hiện `DECR remaining` và `SADD enrolled userId`.

**Yêu cầu:** vẽ luồng primary → replica, so sánh với cách Redis quản lý source script cache và Function library. Phân tích tại sao replication effects không đòi replica có cùng EVAL SHA để cập nhật data.

### Bài 5 — Đăng ký lớp không vượt quá sức chứa

Khởi tạo:

~~~redis
SET app:lab:course:{redis101}:remaining 1
DEL app:lab:course:{redis101}:enrolled
~~~

Gọi `reserve_course_v1` cho u42 hai lần và u43 một lần sau khi đã deploy library.

**Yêu cầu:** nêu ba mã reply, kiểm tra Set và counter; giải thích tại sao user duplicate không bị giảm thêm một chỗ. Sau đó phân tích timeout có thể vẫn đòi request ID riêng.

### Bài 6 — Test script runtime error

~~~redis
SET app:lab:lua:not-number xyz
DEL app:lab:lua:flag
EVAL "redis.call('SET', KEYS[1], 'written'); return redis.call('INCR', KEYS[2])" 2 app:lab:lua:flag app:lab:lua:not-number
GET app:lab:lua:flag
~~~

**Yêu cầu:** chỉ ra write đầu có thể đã xảy ra dù INCR lỗi. Viết một phiên bản kiểm tra kiểu và dữ liệu của key thứ hai **trước khi ghi** key thứ nhất.

### Bài 7 — Hash slot và phát hành trên Cluster

~~~redis
CLUSTER KEYSLOT app:lab:course:{redis101}:remaining
CLUSTER KEYSLOT app:lab:course:{redis101}:enrolled
~~~

**Yêu cầu:** giải thích tại sao hai key cùng slot; vì sao tải library lên một primary không đủ chứng minh mọi primary có nó; lập kế hoạch kiểm tra library khi reshard/failover.

### Bài 8 — Backup và khôi phục Functions

Lập kế hoạch `FUNCTION DUMP` và `FUNCTION RESTORE` cho staging với nguồn backup nhị phân được lưu an toàn.

**Yêu cầu:** giải thích các lựa chọn xử lý thư viện trùng tên, sự khác nhau giữa archive function và backup dataset, cách verify sau restore và vì sao không dùng `FUNCTION FLUSH` trước khi kiểm tra kế hoạch.

### Bài 9 — Triển khai canary v1 → v2

Giả sử Function v2 thay đổi quy tắc kiểm tra enrollment và thêm một mã lỗi mới.

**Yêu cầu:** viết thứ tự deploy library, smoke test, feature flag, canary, monitor, rollback, xóa v1; nêu điều kiện khiến việc chỉ quay flag về v1 không an toàn.

### Bài 10 — Đánh giá durability

Một request `FCALL` đã thành công ở primary nhưng replica đang lag; ngay sau đó primary crash.

**Yêu cầu:** nêu những trạng thái có thể xảy ra ở primary mới, vai trò RDB/AOF, backup và đối soát; giải thích vì sao dùng Function thay cho EVAL không loại bỏ cửa sổ bất đồng bộ.

## 19. Câu hỏi tự kiểm tra

1. `EVAL` và `EVALSHA` khác nhau về cách truyền source như thế nào?
2. Vì sao `SCRIPT LOAD` trả SHA1 nhưng không tự tạo một script artifact bền vững?
3. Lỗi `NOSCRIPT` chứng minh điều gì và không chứng minh điều gì?
4. `SCRIPT EXISTS` trên node A có đủ kết luận ở node B trong Cluster không?
5. Redis 7+ nhân bản write effects của Lua theo ý tưởng nào?
6. Vì sao replica không nhất thiết chạy lại cùng source script để đồng bộ dữ liệu?
7. Function library được phân biệt với dữ liệu key/value và script cache như thế nào?
8. RDB/AOF khôi phục chức năng gì và vì sao không bảo đảm mọi write đã có reply đều bền vững?
9. Khi `FUNCTION LOAD` thành công trên primary, có bảo đảm replica đã nhận tức thì không?
10. `FUNCTION DUMP`/`FUNCTION RESTORE` khác backup dữ liệu của Redis ra sao?
11. `FUNCTION LOAD REPLACE` có thể làm hỏng client cũ bằng cách nào?
12. Vì sao tên function, library và source checksum đều có vai trò quản lý version?
13. Khi nào cần giữ hai version function cùng lúc?
14. Điều kiện gì cần cho các key của một script nhiều key trong Redis Cluster?
15. Vì sao Redis Functions không tự là transaction phân tán xuyên hai shard?
16. Read-only function và `FCALL_RO` có đặc tính gì khác `FCALL` ghi dữ liệu?
17. Vì sao đọc từ replica có thể trả state cũ dù function không lỗi?
18. Script/function có tự rollback những write trước lỗi runtime không?
19. Tại sao retry một `DECR` sau timeout có thể gây mất thêm một suất?
20. Cần kiểm tra những metric nào trước khi chuyển traffic canary sang Function v2?
21. `SCRIPT FLUSH` và `FUNCTION FLUSH` khác đối tượng bị xóa thế nào?
22. Vì sao không cấp quyền triển khai thư viện cho mọi service runtime?
23. Một Function chạy dài có thể gây ảnh hưởng gì tới p95/p99 của các client khác?
24. Khi phục hồi sau failover, tại sao phải kiểm tra cả version code và state dữ liệu?
25. Khi nào dùng script với NOSCRIPT fallback thay cho triển khai Redis Function là hợp lý?

## 20. Bảng quyết định và nguyên tắc ghi nhớ

| Nhu cầu chính | Cơ chế/cách làm |
|---|---|
| Thao tác đơn đã có primitive nguyên tử | Ưu tiên `INCR`, `SET NX EX`, `SADD`… |
| Logic Lua nhỏ do Java quản lý | `EVAL`/`EVALSHA` + source đi kèm release + `NOSCRIPT` fallback |
| Logic server-side dùng lâu, nhiều client chia sẻ | Redis Functions, library/function version và CI/CD |
| Replication dữ liệu thay đổi bởi logic | Hiểu **replication of effects**, giám sát replica |
| Khôi phục sau restart | RDB/AOF và bài test restore; không dựa vào script cache |
| Rollout trên Cluster | Deploy kiểm tra mọi primary; key đa khóa cùng slot |
| Đọc function trên replica | `FCALL_RO` với `no-writes` nếu được hỗ trợ; chấp nhận replica lag |
| Update không được thực hiện hai lần | Idempotency key, kiểm soát retry và nguồn dữ liệu có thẩm quyền |
| Thay code không gián đoạn | Deploy trước client, version riêng, canary, rollback/cleanup có điều kiện |
| Sự cố hoặc latency tăng | `INFO`, `FUNCTION STATS`, `SLOWLOG`, metrics application và đối soát |

**Ghi nhớ:** `EVAL`/`EVALSHA` dựa vào mã source do client/deployment quản lý và **script cache có thể mất**; Redis Functions quản lý **thư viện server-side** được triển khai, nhân bản và lưu bền theo cơ chế Redis. **Nhân bản write effects** không đồng nghĩa nhân bản script source, và **lưu bền Function library** không phải cam kết dữ liệu nghiệp vụ luôn được bảo toàn qua mọi crash. Dù chọn script hay function, phải kiểm tra key slot, các tiền điều kiện trước write, idempotency, ACL, latency, version, RDB/AOF, replication và kế hoạch failover. Một lời gọi chạy nguyên tử không tạo transaction bền vững xuyên mọi dịch vụ.
