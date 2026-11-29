# ACL: người dùng, nhóm lệnh, mẫu khóa và mẫu kênh trong Redis

## 1. Vì sao Redis cần ACL dù đã đặt sau firewall?

Trong một hệ thống học trực tuyến, Java API có thể dùng Redis để đọc bài học, ghi cache, tăng lượt xem, duy trì session, xử lý Redis Streams hoặc gửi thông báo Pub/Sub. Tất cả cùng kết nối tới một server Redis, nhưng **không phải tiến trình nào cũng được phép thực hiện mọi lệnh và truy cập mọi key**.

Giả sử các dịch vụ:

| Thành phần | Nhu cầu hợp lệ | Quyền không nên có |
|---|---|---|
| API đọc bài học | `GET` cache bài học | `FLUSHALL`, sửa session, xóa Streams |
| Worker cập nhật cache | `GET`/`SET` một namespace cache | Đọc token, thay đổi ACL |
| Worker chứng chỉ | Đọc/ACK Stream nghiệp vụ | `CONFIG SET` hoặc xóa mọi key |
| Notification publisher | `PUBLISH` trong namespace kênh cho phép | Publish vào kênh nội bộ khác |
| Notification subscriber | `SUBSCRIBE` những kênh được phép | Đọc mọi Redis key, đăng ký mọi kênh |
| Công cụ quản trị | Điều tra ACL theo quy trình | Không cấp cho tất cả application pods |

Một mật khẩu Redis dùng chung, có quyền `+@all` và `~*`, khiến việc lộ credential từ một service có thể tác động toàn bộ server. Redis **Access Control Lists (ACL)** cho phép đặt quyền cho **từng Redis user**, gồm:

1. **User và authentication:** user bật/tắt, password, trạng thái truy cập.
2. **Command permissions:** lệnh hoặc nhóm lệnh được phép chạy.
3. **Key patterns:** những key mà command được phép đọc/ghi.
4. **Channel patterns:** những kênh Pub/Sub mà user có thể publish/subscribe.

ACL là một lớp **authorization** quan trọng nhưng không thay thế TLS, firewall, network segmentation, secret management, dữ liệu mã hóa phù hợp, auditing hoặc kiểm soát dữ liệu ở application.

Bài thuộc chương **Bảo mật** của dịch vụ `DATABASE_ENGINE_KEY_VALUE_REDIS`. Nội dung gắn với String/Hash/Set/Sorted Set, Streams, TTL, giao dịch, Lua/Functions, Redis Cluster, Sentinel, Java client và vận hành Redis an toàn.

### Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích mô hình user trong ACL và sự khác nhau giữa authentication và authorization.
- Phân biệt quyền command `+get`, nhóm `+@read`, key pattern `~...` và channel pattern `&...`.
- Thiết kế ít quyền nhất (*least privilege*) cho cache reader, cache writer, Pub/Sub publisher và subscriber.
- Đọc `ACL GETUSER`, `ACL CAT`, `ACL WHOAMI`; dùng `ACL DRYRUN` khi phiên bản hỗ trợ.
- Hiểu thứ tự rule, `reset`, `resetpass`, `resetkeys`, `resetchannels` và dấu `+`/`-`.
- Biết tùy chọn key read/write tách biệt `%R~`, `%W~` và `%RW~` ở Redis hỗ trợ.
- Phân biệt Redis Pub/Sub channel với Redis Stream key; hiểu các hạn chế với key fields và multi-tenant.
- Thiết lập ứng dụng Java/Jedis dùng ACL và TLS phù hợp, không hardcode password.
- Lập kế hoạch rotation, lưu cấu hình ACL, theo dõi `NOPERM` và xử lý sự cố an toàn.

## 2. Bốn câu hỏi authorization trong một kết nối Redis

Khi client gửi một lệnh, có thể suy luận theo các lớp:

~~~mermaid
flowchart TD
    A["Client mở kết nối Redis"] --> B{"AUTH/HELLO: user hợp lệ?"}
    B -- "Không" --> C["NOAUTH/WRONGPASS hoặc từ chối"]
    B -- "Có" --> D{"Command được phép?"}
    D -- "Không" --> E["NOPERM: thiếu command permission"]
    D -- "Có" --> F{"Key arguments hợp pattern/quyền truy cập?"}
    F -- "Không" --> G["NOPERM: key permission"]
    F -- "Có" --> H{"Pub/Sub channel hợp pattern?"}
    H -- "Không" --> I["NOPERM: channel permission"]
    H -- "Có hoặc không áp dụng" --> J["Redis thực hiện command theo semantics"]
~~~

Đây là mô hình khái niệm: không phải mọi command đều có cả key và channel, và Redis có thể thực hiện kiểm tra theo trình tự nội bộ khác. Một lệnh được ACL cho phép **vẫn có thể** thất bại vì `WRONGTYPE`, `CROSSSLOT`, `OOM`, thiếu dữ liệu hoặc lỗi khác.

### 2.1. Authentication khác authorization

- **Authentication:** xác định user được kết nối/đăng nhập, ví dụ `AUTH username password`.
- **Authorization:** sau khi xác định user, giới hạn command, key, channel user được dùng.

Một credential chính xác không có nghĩa user có quyền gọi `CONFIG SET`, `FLUSHALL` hoặc đọc key thuộc tenant khác.

### 2.2. User Redis không phải user của ứng dụng

Redis ACL user thường đại diện **service account**, ví dụ `svc_lesson_reader`, `svc_cache_writer` hoặc `svc_notification_pub`. Không nhất thiết tạo một Redis user cho từng học viên hay từng session HTTP.

Trách nhiệm tách tầng:

~~~text
User đăng nhập nền tảng
  ↓
API authentication + business authorization (tenant, role, course)
  ↓
Java service sử dụng credential Redis của service
  ↓
Redis ACL kiểm tra command/key/channel theo service identity
~~~

Nếu ứng dụng xác định sai tenant trong tên key, Redis ACL chỉ giúp ngăn vượt namespace **nếu** pattern đã giới hạn đúng namespace đó. ACL không hiểu vai trò “giảng viên”, “học viên”, quyền xem một bài học hoặc field nội dung của Hash.

### 2.3. Redis ACL không có nhóm user/role như một số RDBMS

`+@read`, `+@write`, `+@admin` là **nhóm lệnh (command categories)**, không phải nhóm thành viên người dùng. Redis ACL thường quản lý user với tập rule; không tự tạo role inheritance giống database SQL.

Muốn nhiều ứng dụng chia sẻ cùng profile quyền, quản lý các rule bằng configuration management hoặc template đã kiểm tra. Tránh dùng một superuser chung chỉ vì cấu hình role khó.

## 3. User, trạng thái, password và default user

### 3.1. User có thể bật hoặc tắt

Trong cú pháp `ACL SETUSER`:

| Rule | Ý nghĩa |
|---|---|
| `on` | Cho phép user được sử dụng cho authentication theo điều kiện |
| `off` | Tắt user |
| `>password` | Thêm password theo cú pháp Redis ACL |
| `<password` | Bỏ một password đã cấu hình (theo cơ chế tương ứng) |
| `resetpass` | Xóa các password đã cấu hình và trạng thái liên quan |
| `nopass` | Không yêu cầu password theo semantics Redis user |
| `reset` | Đưa các rule của user về trạng thái mặc định hạn chế, cần thêm lại quyền và `on` |

**Không đặt `nopass` cho service account production** chỉ để đơn giản hóa Java client. User được bật và không cần password có thể tạo lỗ hổng nghiêm trọng nếu endpoint bị lộ.

### 3.2. Default user và kết nối không chỉ rõ username

Redis có user tên `default`. Hành vi và quyền ban đầu phụ thuộc Redis version, cấu hình, bản phân phối và cấu hình cũ `requirepass` nếu có. Một số cài đặt mẫu có default user rất rộng, như `on nopass ~* &* +@all`, phù hợp môi trường lab cô lập nhưng **không phải cấu hình production an toàn**.

Kiểm tra bằng quyền admin thích hợp:

~~~redis
ACL WHOAMI
ACL GETUSER default
~~~

Không suy chỉ vì Redis có ACL nghĩa user `default` tự được hạn chế. Nếu muốn vô hiệu hóa default user, phải **thiết lập và kiểm thử account thay thế** với quyền quản trị/phục hồi trước, đồng thời kiểm tra tất cả clients đang dùng connection ngầm.

### 3.3. Đăng nhập bằng username và password

Trên connection interactive trong môi trường test:

~~~redis
AUTH svc_lesson_reader REPLACE_WITH_ACTUAL_SECRET
ACL WHOAMI
~~~

`REPLACE_WITH_ACTUAL_SECRET` chỉ là placeholder, **không phải password thật**. Đừng gõ secret vào terminal có history/screen recording hoặc log session nếu không được phép.

Ở client `redis-cli` có option như `--user` và `--askpass` theo version để tránh đặt password trực tiếp vào command line:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --user svc_lesson_reader --askpass
~~~

Không ghi password vào URL, shell command history, source code hoặc log. Khi triển khai thật, dùng secret manager/env injection theo chính sách của tổ chức, TLS khi cần và rotation.

### 3.4. NOPERM, NOAUTH và WRONGPASS

Các nhóm lỗi thường gặp:

| Nhóm lỗi | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| `NOAUTH` | Client chưa xác thực, server yêu cầu auth | Client startup/auth flow |
| `WRONGPASS` | Credential/user không hợp lệ hoặc user bị vô hiệu | Secret store, account state, rotation |
| `NOPERM` | User được xác thực nhưng thiếu command/key/channel permission | `ACL GETUSER`, `ACL DRYRUN`, `ACL LOG` |
| `WRONGTYPE` | Command tác động sai kiểu dữ liệu | Schema/key type; không phải ACL |
| `CROSSSLOT` | Command nhiều key không thỏa ràng buộc slot | Cluster key design; không phải ACL |
| `OOM` | Không còn ngân sách memory cho write | maxmemory/capacity; không phải ACL |

Không sửa `NOPERM` bằng cách thêm `+@all`. Cần tìm **lệnh, key hoặc channel cụ thể** bị từ chối.

## 4. Cú pháp ACL SETUSER và nguyên tắc viết rule

### 4.1. Cú pháp khái quát

~~~text
ACL SETUSER <username> [rule ...]
~~~

Rule được Redis xử lý theo **thứ tự**, nên việc `reset`, `-@all`, `+get`, `~pattern` và các rule sau đó có thể thay đổi kết quả cuối.

Ví dụ chỉ chạy trên **Redis lab riêng** bằng tài khoản quản trị:

~~~redis
ACL SETUSER svc_lesson_reader reset on >CHOOSE_UNIQUE_SECRET ~cache:lesson:* +get +mget +exists +ttl +pttl +type +ping
~~~

Ý tưởng:

- `reset` đưa user về bộ quyền cơ bản hạn chế, không giữ permissions/password từ lần cấu hình trước.
- `on` bật user.
- `>CHOOSE_UNIQUE_SECRET` thêm password **minh họa**, phải thay bằng secret đủ mạnh theo quy trình.
- `~cache:lesson:*` chỉ định những key được phép.
- `+get`, `+mget`, `+exists`, `+ttl`, `+pttl`, `+type`, `+ping` cấp đúng tập command.

**Không dùng chính chuỗi `CHOOSE_UNIQUE_SECRET` ngoài lab.** Với shell, ký tự `>` có nghĩa redirect output; các dòng `ACL SETUSER` trong bài giả định được nhập ở Redis CLI interactive hoặc kênh cấu hình bảo vệ secret, **không sao chép vào shell trực tiếp**.

### 4.2. reset, resetkeys và resetchannels

| Rule | Mục đích |
|---|---|
| `reset` | Reset toàn bộ trạng thái rule của user theo cú pháp ACL |
| `resetpass` | Xóa passwords |
| `resetkeys` | Xóa danh sách key patterns/quyền truy cập key |
| `resetchannels` | Xóa channel patterns theo Redis version hỗ trợ |
| `-@all` | Loại bỏ toàn bộ command permissions trong tập hiện tại |
| `+get` | Cho phép một command cụ thể |
| `-get` | Thu hồi một command cụ thể |
| `~pattern` | Cho phép truy cập key phù hợp pattern |
| `&pattern` | Cho phép Pub/Sub channel phù hợp pattern |

Cẩn trọng với thứ tự. Ví dụ:

~~~redis
ACL SETUSER svc_demo reset on >CHOOSE_UNIQUE_SECRET ~cache:* +get
ACL SETUSER svc_demo -@all +get
~~~

Ở ví dụ hai lệnh độc lập, lệnh thứ hai đưa command permissions về chỉ `GET` nhưng **không nhất thiết reset key patterns**. Để xác minh kết quả cuối, dùng `ACL GETUSER svc_demo`.

### 4.3. Quyền cộng dồn và cách tránh cấu hình thừa

Gọi:

~~~redis
ACL SETUSER svc_demo +get
~~~

thường **bổ sung** quyền vào state đã có, không tự xóa quyền cũ. Nếu user đã có `+@all`, thêm `+get` không làm user hạn chế hơn.

Trong quá trình xây profile quyền từ đầu, nên dùng reset được lên kế hoạch và bộ allowlist nhỏ, rồi xác minh. Trong production, reset trực tiếp user đang được nhiều clients sử dụng có thể làm request lỗi; dùng quy trình rollout/canary và rotation.

### 4.4. Khả năng hồi phục nếu cấu hình quá hạn chế

Nếu thu hồi tất cả quyền admin hoặc thay default user trước khi có account quản trị hoạt động, có thể tự khóa đường vận hành. Trước khi sửa ACL production cần:

1. Một account quản trị dự phòng được bảo vệ.
2. Kênh truy cập console/managed Redis được cấp quyền.
3. Cấu hình ACL lưu bền, có bản sao bảo mật.
4. Test `ACL WHOAMI` và lệnh cần thiết trên **connection mới**.
5. Rollback/recovery theo policy.
6. Audit những thay đổi quyền.

Không dùng `reset` trên user quản trị đang chạy nếu chưa có đường phục hồi được kiểm chứng.

## 5. Nhóm lệnh: +command và +@category

### 5.1. Chỉ cho những command thực sự cần

Phép cấp command riêng:

~~~text
+get +mget +exists +ttl +pttl +type
~~~

thường ít rủi ro hơn:

~~~text
+@read
~~~

vì nhóm `@read` có thể bao gồm những command đọc khác ngoài `GET` theo Redis version đang dùng, và một số command đọc có chi phí CPU/network lớn.

### 5.2. Các nhóm lệnh phổ biến

| Category thường gặp | Ví dụ mục đích | Rủi ro nếu cấp rộng |
|---|---|---|
| `@read` | Command đọc dữ liệu | Đọc ngoài nhu cầu, response rất lớn |
| `@write` | Command thay đổi dữ liệu | Ghi/xóa key trong phạm vi cho phép |
| `@string` | Command cho String | Không đồng nghĩa chỉ đọc |
| `@hash` | Command cho Hash | Bao gồm các thao tác ghi/đọc khác nhau |
| `@set` | Command cho Set | Có thể có biến đổi membership |
| `@sortedset` | Command cho Sorted Set | Có thể thay điểm và xóa thành viên |
| `@stream` | Redis Streams | Bao gồm lệnh vận hành consumer groups |
| `@pubsub` | Publish/Subscribe | Có thể gửi/nhận trên channels được phép |
| `@connection` | Các lệnh liên quan kết nối | Cần kiểm tra phạm vi thật |
| `@admin` | Lệnh quản trị | Có thể thay đổi trạng thái server |
| `@dangerous` | Nhóm lệnh có tác động/nguy cơ cao | Không cấp cho application thông thường |
| `@slow` | Những lệnh có chi phí tiềm năng lớn | Không phù hợp dùng không giới hạn |
| `@scripting` | Lua/Functions liên quan | Cần test key restrictions và code triển khai |

Bảng mang tính hướng dẫn; **category membership thay đổi theo Redis version, module và bản phân phối**. Không giả định mọi lệnh trong cùng category đều có cùng mức an toàn.

### 5.3. Tra cứu danh mục thay vì đoán

Trên Redis có quyền phù hợp:

~~~redis
ACL CAT
ACL CAT read
ACL CAT write
ACL CAT pubsub
ACL CAT dangerous
COMMAND INFO GET
COMMAND INFO SET
~~~

`ACL CAT` liệt kê command categories; `ACL CAT read` trả các command thuộc nhóm `read` theo version hiện hành. `COMMAND INFO` có metadata của command. Với module RedisJSON, Search hoặc Functions, cần kiểm tra quyền cho **command thực tế được cài** chứ không suy từ Redis core.

### 5.4. +@all và -@dangerous không thay thế allowlist

Một cấu hình kiểu:

~~~text
+@all -@dangerous
~~~

vẫn có thể cho phép nhiều command không cần thiết hoặc các command mới thêm vào phiên bản sau. Nếu workload chỉ cần `GET`, `EXISTS` và `TTL`, cấp từng lệnh thường dễ audit và có phạm vi rủi ro nhỏ hơn.

Đối với user quản trị, có thể cần quyền rộng nhưng phải giới hạn nơi dùng, giám sát và bảo vệ secret. **Không dùng user có `+@all` trong backend Java chỉ để tránh NOPERM**.

### 5.5. ACL không là bộ giới hạn chi phí tài nguyên

Một user chỉ có `+get` và `~cache:*` vẫn có thể đọc một String khổng lồ, tạo network traffic lớn. Một user có `+smembers` có thể trả toàn bộ Set rất lớn, dù giới hạn theo key pattern.

ACL **không tự cấp quota** về QPS, CPU, bandwidth, kích thước payload hay memory theo user. Cần bổ sung application rate limiting, data modeling, timeout và observability.


## 6. Mẫu khóa: ~pattern là ranh giới key, không phải quyền tổng thể

### 6.1. ~pattern có ý nghĩa gì?

Rule:

~~~text
~cache:lesson:*
~~~

cho phép những key có tên phù hợp mẫu glob mà Redis ACL sử dụng, ví dụ:

~~~text
cache:lesson:101
cache:lesson:chapter:42
cache:lesson:
~~~

và **không** khớp:

~~~text
session:user:42
cache:search:query1
progress:course:42
~~~

Đây là ví dụ giới hạn key ở cấp Redis, không phải biểu thức chính quy (*regex*) và không áp dụng cho tên command, channel Pub/Sub hoặc tên field bên trong Hash.

### 6.2. Key pattern không cấp quyền thực thi GET

Chỉ thêm:

~~~text
~cache:lesson:*
~~~

mà user không có `+get` hoặc nhóm command tương ứng thì không thể thực hiện `GET`. Ngược lại, chỉ có `+get` mà không có key pattern phù hợp thì lệnh `GET` trên key đó vẫn có thể bị từ chối.

Hãy nhớ như một phép giao:

\[
\text{Allowed} =
\text{Command permitted}
\land
\text{Key scope permitted}
\land
\text{Channel scope permitted (nếu liên quan)}.
\]

Một Redis command còn có thể kiểm tra nhiều key, key đọc/ghi khác nhau hoặc channel; cần xét **tất cả tài nguyên** mà command thực sự truy cập.

### 6.3. Quyền đối với MGET nhiều key

Giả sử user chỉ được:

~~~text
~cache:lesson:* +get +mget
~~~

Thử:

~~~redis
MGET cache:lesson:101 cache:lesson:102
~~~

Có thể được phép vì cả hai key phù hợp. Ngược lại:

~~~redis
MGET cache:lesson:101 session:user:42
~~~

phải bị từ chối do lệnh chứa key ngoài phạm vi. Redis không trả riêng giá trị hợp lệ của key thứ nhất như một “partial authorization success”.

Trong Redis Cluster, lệnh nhiều key còn phải đáp ứng **cùng hash slot** nếu command yêu cầu; ACL cho phép cả hai key **không** loại bỏ lỗi `CROSSSLOT`.

### 6.4. Một user có thể có nhiều mẫu khóa

Ví dụ:

~~~text
~cache:lesson:* ~cache:category:*
~~~

Các mẫu là lựa chọn khớp phạm vi key; chúng không yêu cầu key phải đồng thời nằm ở hai namespace khác nhau.

Đừng dùng `~*` để chữa các lỗi key bị từ chối nếu user chỉ cần hai namespace cụ thể.

### 6.5. Mẫu glob không phải regex và có ký tự đặc biệt

Các mẫu ACL key/channel thường dùng cú pháp glob như `*` (chuỗi ký tự), `?` (một ký tự) và một số dạng tập ký tự theo implementation, không phải regex đầy đủ.

Ví dụ `~app:tenant:42:*` chỉ bảo vệ đúng prefix string đó. Nếu application xây key từ một tenant ID có ký tự `:` hoặc wildcard không được kiểm soát, key naming có thể bị sai phạm vi. Nên chuẩn hóa ID thành tên nội bộ và kiểm thử cả các tên key có ký tự đặc biệt.

### 6.6. Redis không kiểm tra quyền trên field của Hash bằng key pattern

Giả sử:

~~~text
Key: user:42:profile
Fields: name, email, privateNote, isAdmin
~~~

ACL `~user:42:profile` áp dụng cho **key**, không tự hạn chế user chỉ được `HGET name` nhưng không được `HGET privateNote` nếu cùng được phép gọi `HGET` trên key đó.

Muốn tách quyền theo field, phải thiết kế lại schema thành các key/Redis instances khác nhau hoặc áp authorization tại application. Không xem ACL key patterns là bảo vệ dữ liệu field-level.

## 7. Phân biệt quyền đọc và ghi trên key

### 7.1. Vì sao ~pattern có thể chưa đủ?

Một service cần đọc mọi bài học nhưng chỉ được sửa cache bản nháp. Nếu cấp:

~~~text
~cache:lesson:* +get +set
~~~

thì `+set` có thể ghi **bất kỳ key phù hợp pattern**, kể cả bài học đã phát hành. Đó là quyền rộng hơn nhu cầu.

### 7.2. %R~, %W~, %RW~ ở Redis hỗ trợ

Redis 7.0 trở lên cung cấp các rule key pattern có phân biệt hướng truy cập trong ACL, theo khả năng version:

| Rule | Ý nghĩa |
|---|---|
| `%R~pattern` | Cho phép đọc key phù hợp pattern |
| `%W~pattern` | Cho phép ghi key phù hợp pattern |
| `%RW~pattern` | Cho phép cả đọc và ghi, tương đương ý tưởng `~pattern` |
| `~pattern` | Mẫu key read/write thông thường |

Ví dụ **lab với Redis hỗ trợ read/write key patterns**:

~~~redis
ACL SETUSER svc_lesson_editor reset on >CHOOSE_UNIQUE_SECRET %R~cache:lesson:* %W~cache:lesson:draft:* +get +mget +set +ping
~~~

Mục đích:

- `GET cache:lesson:101` có thể được phép.
- `GET cache:lesson:draft:101` có thể được phép.
- `SET cache:lesson:draft:101 value` có thể được phép.
- `SET cache:lesson:published:101 value` phải bị từ chối vì không thuộc write pattern.

Đây là điều kiện trên **key và loại quyền truy cập**; command `+set` vẫn phải được cấp, và ACL chỉ có ý nghĩa khi server phân loại các key arguments đúng.

### 7.3. Cảnh báo tương thích phiên bản

Redis 6.2 có ACL key patterns nhưng **không hỗ trợ tất cả tính năng phân quyền key read/write kiểu Redis 7.0**. Nếu chạy Redis cũ và cần cùng một service vừa đọc rộng vừa ghi hẹp, không tự sao chép `%R~`/`%W~` mà mong server hiểu.

Lựa chọn thay thế:

- Tách service identity hoặc endpoints.
- Dùng application authorization có kiểm thử bên cạnh ACL.
- Tách namespace Redis deployment.
- Nâng version qua kế hoạch tương thích và kiểm thử.
- Chỉ cấp một tập lệnh cần thiết và giảm tối đa dữ liệu nhạy cảm trong phạm vi cho phép.

### 7.4. Một command có thể vừa đọc vừa ghi key

Ví dụ `RENAME source destination`, `COPY source destination`, một số lệnh di chuyển giá trị hoặc script có thể truy cập key theo các hướng khác nhau. Redis cần kiểm tra key permissions theo semantics command đó, không đơn giản coi toàn bộ command là read hoặc write dựa tên.

Khi dùng key R/W restrictions, **test các command phức tạp** như `COPY`, `RENAME`, `SORT ... STORE` hoặc Lua trên Redis version thực; không cấp quyền chung chỉ vì tên command “có vẻ an toàn”.

### 7.5. Mẫu key không phân biệt mọi trường hợp dữ liệu tenant

Nếu tất cả tenant được lưu chung trong một Hash:

~~~text
HSET all_users 42:email ... 43:email ...
~~~

ACL `~all_users` không thể tự bảo vệ tenant 42 khỏi việc đọc field tenant 43 nếu user có `HGET` và application truyền field sai.

Nếu muốn Redis ACL hỗ trợ tách tenant, nên phân tách key namespaces hoặc tách deployment theo yêu cầu isolation; tuy nhiên vẫn cần authorization cấp ứng dụng.

## 8. Mẫu kênh Pub/Sub: &pattern

### 8.1. Channel khác Redis key

Redis Pub/Sub dùng những tên **kênh** độc lập với keyspace:

~~~redis
PUBLISH course:events:42 "lesson-completed"
SUBSCRIBE course:events:42
~~~

Trong mô hình ACL, rule:

~~~text
&course:events:*
~~~

giới hạn kênh có thể publish/subscribe. Rule `~course:events:*` là **key pattern**, không phải channel pattern và không thay thế `&course:events:*`.

### 8.2. Publisher chỉ cần quyền gửi

Ví dụ profile lab cho service gửi thông báo:

~~~redis
ACL SETUSER svc_event_publisher reset on >CHOOSE_UNIQUE_SECRET resetchannels &course:events:* +publish +ping
~~~

Ý tưởng:

- Có quyền `PUBLISH`.
- Chỉ publish tới kênh phù hợp `course:events:*`.
- Không có `GET`, `SET` hoặc các command khác không cần thiết.
- Không cần `~*` để gửi Pub/Sub message.

Kiểm tra (bằng account có quyền kiểm thử):

~~~redis
ACL DRYRUN svc_event_publisher PUBLISH course:events:42 hello
ACL DRYRUN svc_event_publisher PUBLISH internal:ops:secret hello
~~~

Dòng thứ nhất dự kiến được phép; dòng thứ hai dự kiến từ chối. `ACL DRYRUN` có trong các Redis versions hỗ trợ; nếu không có lệnh, cần test với một user lab và dữ liệu không nhạy cảm.

### 8.3. Subscriber chỉ cần nhận kênh cho phép

Ví dụ:

~~~redis
ACL SETUSER svc_event_subscriber reset on >CHOOSE_UNIQUE_SECRET resetchannels &course:events:* +subscribe +unsubscribe +ping
~~~

Sau khi authenticated bằng user này:

~~~redis
SUBSCRIBE course:events:42
~~~

phù hợp mục đích. Ngược lại, `SUBSCRIBE internal:ops:secret` phải bị từ chối theo channel pattern.

Khi dùng pattern subscriptions (`PSUBSCRIBE`) hoặc sharded Pub/Sub (`SPUBLISH`/`SSUBSCRIBE`) ở Redis Cluster, cần thêm đúng command permissions và **kiểm thử cách Redis version áp channel ACL**. Không mặc định `+subscribe` tự cấp toàn bộ các lệnh Pub/Sub khác.

### 8.4. &* rất rộng

Rule `&*` cho phép tất cả Pub/Sub channels theo semantics ACL. Điều này tiện cho demo nhưng nguy hiểm với multi-tenant events, audit channels hoặc thông báo nội bộ.

Giới hạn scope cụ thể, ví dụ:

~~~text
&course:events:*
&notifications:tenant42:*
~~~

và không dùng `&*` trừ khi chức năng thực sự cần có phạm vi toàn bộ channel cùng kiểm soát phù hợp.

### 8.5. resetchannels và mặc định theo version

Hành vi ban đầu của channel permissions, đặc biệt với user `default` hoặc cấu hình Redis 6.x so với 7.x, có khác biệt theo version và cách khai báo user. Vì thế, với mọi profile Pub/Sub:

1. Khởi tạo có kiểm soát bằng `reset`/`resetchannels` khi được hỗ trợ.
2. Cấp `&pattern` một cách tường minh.
3. Xác minh `ACL GETUSER` và `ACL DRYRUN`.
4. Thử đăng ký/publish kênh được phép **và** kênh bị cấm trên Redis lab.
5. Tránh giả định user không có `&...` lúc nào cũng mặc định “được mọi kênh”.

### 8.6. Pub/Sub không là durable queue

ACL chỉ hạn chế ai được publish/subscribe channel. Redis Pub/Sub không lưu lịch sử để subscriber offline replay message theo mặc định. Nếu event chứng chỉ bắt buộc được xử lý, cân nhắc Redis Streams hoặc một durable message broker phù hợp.

**Một service không thể có bảo đảm bền vững chỉ bằng việc cấp channel ACL chính xác.**

## 9. Redis Streams là key, không phải Pub/Sub channel

### 9.1. Khác biệt ở lớp ACL

Redis Streams dùng **Redis keys**:

~~~redis
XADD stream:course-events * course 42 event completed
XREAD COUNT 10 STREAMS stream:course-events 0
~~~

Đối với `XADD`/`XREAD`/`XREADGROUP`/`XACK`, đối tượng dữ liệu chính là một Stream key, vì vậy **key patterns** (`~stream:...` hoặc R/W patterns ở phiên bản phù hợp) rất quan trọng. Đừng dùng `&stream:course-events` để giới hạn Redis Stream rồi kỳ vọng Redis hiểu đó là một channel.

### 9.2. Consumer group có state cần ghi

Một Stream consumer dùng `XREADGROUP` để đọc, `XACK` để xác nhận và có thể dùng `XAUTOCLAIM` hoặc `XGROUP` để quản lý trạng thái. Những lệnh này có thể làm thay đổi consumer-group state hoặc metadata.

Ví dụ profile chỉ minh họa về mặt nhu cầu:

~~~text
Key scope: ~stream:course-events
Commands: +xreadgroup +xack +xpending +ping
Additional commands: chỉ thêm nếu consumer thực sự cần
~~~

Không nói rằng tất cả thao tác Redis Streams chỉ “đọc” vì API tên `XREADGROUP`: consumer groups và pending entries có state. Nếu dùng `%R~`/`%W~`, phải test command được phân loại ra sao ở version thực.

### 9.3. Cảnh giác khi cấp XGROUP, XDEL và XTRIM

Một consumer bình thường có thể không cần:

- `XGROUP DESTROY` — thay đổi/xóa group.
- `XDEL` — xóa entry.
- `XTRIM` — cắt bớt Stream.
- `DEL` trên Stream key — xóa toàn bộ Stream.

Đây là các quyền vận hành tác động tới retention và khả năng xử lý event. Cấp từng command theo trách nhiệm thực, không dùng `+@stream` cho mọi consumer chỉ vì cần đọc Stream.

### 9.4. Cluster slot và ACL là hai điều kiện độc lập

Nếu Stream key thuộc Redis Cluster, client còn phải route theo hash slot. Có quyền `~stream:course-events` không đảm bảo client gửi lệnh đúng primary; vẫn có thể gặp `MOVED`/`ASK` hoặc yêu cầu cùng slot với các thao tác multi-key.

Không chữa lỗi Cluster bằng cách cấp `+@all`.

## 10. Test ACL bằng ma trận cho phép/từ chối

### 10.1. Một policy phải được kiểm thử bằng negative tests

Chỉ chạy `GET` thành công với key cho phép chưa đủ. Một bộ kiểm thử tối thiểu nên gồm:

| User | Thao tác | Kỳ vọng |
|---|---|---|
| svc_lesson_reader | `GET cache:lesson:101` | ALLOW |
| svc_lesson_reader | `GET session:user:42` | DENY |
| svc_lesson_reader | `SET cache:lesson:101 x` | DENY |
| svc_lesson_reader | `FLUSHALL` | DENY |
| svc_event_publisher | `PUBLISH course:events:42 x` | ALLOW |
| svc_event_publisher | `PUBLISH internal:ops x` | DENY |
| svc_event_publisher | `GET cache:lesson:101` | DENY |
| svc_event_subscriber | `SUBSCRIBE course:events:42` | ALLOW |
| svc_event_subscriber | `SUBSCRIBE internal:ops` | DENY |
| svc_lesson_editor | `GET cache:lesson:101` | ALLOW |
| svc_lesson_editor | `SET cache:lesson:draft:101 x` | ALLOW |
| svc_lesson_editor | `SET cache:lesson:published:101 x` | DENY |

Những kỳ vọng giả định profiles đã được tạo **đúng như mục tiêu các ví dụ** và Redis version hỗ trợ tương ứng. Không suy kết quả chỉ từ tên user; phải đọc cấu hình thực tế.

### 10.2. ACL DRYRUN không thực thi command

Trên Redis có hỗ trợ và với quyền admin:

~~~redis
ACL DRYRUN svc_lesson_reader GET cache:lesson:101
ACL DRYRUN svc_lesson_reader GET session:user:42
ACL DRYRUN svc_lesson_reader SET cache:lesson:101 x
ACL DRYRUN svc_lesson_reader FLUSHALL
~~~

`ACL DRYRUN username command [args...]` kiểm tra liệu user **được ACL cho phép thực hiện command hay không** mà không thực thi command đó. Nó hữu ích cho negative tests an toàn, nhưng:

- Không chứng minh command chạy thành công về mặt type/data/Cluster/TTL.
- Không chứng minh end-to-end TLS, authentication, connection pool hoặc performance.
- Phải dùng đúng user, command args và Redis version.
- Output chính xác khác theo version; kiểm tra ý nghĩa success/denial thay vì parse text cố định.
- Không dùng để khẳng định script phức tạp sẽ không chạm key ngoài danh sách nếu chưa test thêm.

### 10.3. ACL GETUSER để đối chiếu final profile

~~~redis
ACL GETUSER svc_lesson_reader
ACL GETUSER svc_event_publisher
ACL GETUSER svc_event_subscriber
~~~

Quan sát flags, commands, keys, channels và những metadata khác mà Redis trả theo version. Đặc biệt:

- User đã `on` chưa?
- Có password/credential hợp lệ?
- Có vô tình `+@all`?
- Key patterns có quá rộng?
- Channel patterns có `&*` không cần thiết?
- Có command delete/admin nằm ngoài mục đích?
- Có selectors hoặc rule thừa làm mở rộng quyền?

### 10.4. ACL LIST và ACL USERS

~~~redis
ACL USERS
ACL LIST
~~~

`ACL USERS` liệt kê tên ACL users. `ACL LIST` có thể xuất user definitions, command/key/channel rules và **password hashes hoặc thông tin bảo mật cấu hình**. Đừng đưa toàn bộ output vào ticket/chat công khai, vì dù không chứa plaintext password, nó có thể tiết lộ policy và dữ liệu nhạy cảm.

### 10.5. Quy trình test không được tự phá production

- Không chạy `FLUSHALL`, `DEL` hoặc `PUBLISH` vào kênh production để “thử quyền”.
- Dùng `ACL DRYRUN` với commands phá hủy nếu version hỗ trợ.
- Nếu cần test thực thi, dùng Redis lab riêng với dataset và credentials kiểm thử.
- Ghi test evidence theo ID và đã redacted.
- Không lưu secret thật vào test fixture hoặc command logs.


## 11. Audit và xử lý lỗi NOPERM

### 11.1. NOPERM có thể xuất hiện ở ba phạm vi khác nhau

Một client đã authenticate có thể bị từ chối vì:

- **Command permission:** không có `+set`, `+publish` hoặc command khác.
- **Key permission:** command được phép nhưng một key argument nằm ngoài phạm vi `~pattern`.
- **Channel permission:** Pub/Sub channel không phù hợp `&pattern`.

Cần phân biệt với `WRONGPASS` hoặc `NOAUTH` (authentication thất bại), `WRONGTYPE` (sai kiểu dữ liệu) và `CROSSSLOT` (ràng buộc Redis Cluster).

### 11.2. Xem ACL LOG có kiểm soát

~~~redis
ACL LOG 10
~~~

`ACL LOG` có thể hiển thị các sự kiện authentication/authorization failures theo Redis version, gồm user, loại lỗi, command hoặc key/channel và metadata client. Log có thể chứa tên tài nguyên hoặc endpoint nhạy cảm, vì vậy chỉ chia sẻ kết quả đã redacted.

`ACL LOG` không phải kho audit vĩnh viễn; dung lượng/vòng đời log có giới hạn và có thể bị reset. Để audit dài hạn cần quy trình thu thập sự kiện phù hợp.

### 11.3. Không xóa evidence chỉ để thử

~~~redis
ACL LOG RESET
~~~

Đây là thao tác **xóa trạng thái ACL log**; không phải lệnh xem. Không chạy trong điều tra sự cố hoặc trên production nếu chưa có quy trình lưu evidence và phê duyệt. Dùng lab để kiểm thử một tình huống NOPERM mà không tác động log production.

### 11.4. Runbook khi Java báo NOPERM

1. Xác định Redis endpoint và user thực sự được client dùng.
2. Ghi lại command type, key namespace/channel name đã được redacted.
3. Kiểm tra `ACL GETUSER username` và `ACL LOG 10` bằng account quản trị.
4. Dùng `ACL DRYRUN` cho đúng user/command/arguments để xác minh lý do.
5. Xem ứng dụng vừa đổi tên key, thêm command, thay Pub/Sub channel hay deploy client mới chưa.
6. Kiểm tra Redis Cluster/Sentinel failover có chuyển client sang node khác với ACL khác nhau không.
7. Chỉ thêm quyền tối thiểu cần thiết.
8. Test **denied paths** vẫn bị từ chối; không chỉ test happy path.
9. Rollout theo canary, theo dõi NOPERM rate và business errors.
10. Lưu cấu hình/đồng bộ các node theo runbook, ghi nhận change ticket.

### 11.5. Metrics liên quan

Một số tên metric ở lớp application/observability **đề xuất**:

~~~text
redis_acl_auth_failures_total
redis_acl_command_denied_total{service="lesson"}
redis_acl_key_denied_total{service="lesson"}
redis_acl_channel_denied_total{service="notifications"}
redis_acl_policy_drift_total
redis_acl_changes_total
~~~

Đây không phải những metric Redis mặc định xuất đúng tên. Không gắn raw password, key thực, access tokens hay PII vào label. Dùng user/service role ở mức cardinality có kiểm soát.

## 12. Lưu cấu hình ACL, ACL SAVE và ACL LOAD

### 12.1. ACL có thể được khai báo từ nhiều cách quản trị

Redis có thể nhận users qua:

- Các dòng `user ...` trong cấu hình Redis được tổ chức quản lý; hoặc
- Một file ACL chuyên dụng, khi Redis được cấu hình `aclfile`; hoặc
- Cơ chế riêng của managed Redis provider/automation.

Không dựa vào thay đổi runtime để bảo đảm user vẫn hiện diện sau restart nếu chưa biết nguồn cấu hình nào được **lưu và áp dụng lại**.

### 12.2. ACL SAVE và ACL LOAD

~~~redis
ACL SAVE
ACL LOAD
~~~

Khi Redis có `aclfile` tương thích, `ACL SAVE` lưu trạng thái ACL tới file. `ACL LOAD` tải lại từ file, có thể thay đổi nhiều users/rules cùng lúc. Nếu không có `aclfile`, `ACL SAVE` có thể không hoạt động.

**ACL LOAD không phải lệnh chỉ đọc.** Tải một file cũ có thể thu hồi credential hiện tại hoặc mở rộng quyền ngoài ý muốn. Chỉ thực hiện trong quy trình change được bảo vệ, với backup và đường rollback đã xác minh.

### 12.3. Cấu hình qua Redis config và CONFIG REWRITE

Một số deployments quản lý Redis ACL bằng Redis configuration và lưu thay đổi qua phương thức được build/platform hỗ trợ, có thể liên quan `CONFIG REWRITE` trong điều kiện phù hợp.

Không coi `CONFIG REWRITE` là cách universal thay `ACL SAVE`: phương pháp phụ thuộc nguồn cấu hình/ACL file, quyền filesystem, Redis version và orchestration. Trên Kubernetes, config map/volume có thể bị ghi đè khi pod restart; managed service có thể quản lý credentials bằng API riêng.

### 12.4. ACL file vẫn là dữ liệu nhạy cảm

ACL file có thể chứa usernames, command/key/channel rules và password hashes. Hash không phải plaintext, nhưng vẫn là thông tin cần kiểm soát:

- Giới hạn file permissions, owner và những bản backup.
- Không commit vào repository công khai.
- Mã hóa/tách quyền truy cập bản sao cấu hình.
- Audit thay đổi và giữ một account quản trị có đường phục hồi.
- Xác minh Redis process đọc/ghi đúng file khi restart.
- Không tự reset ACL của admin trên production khi chưa có break-glass.

### 12.5. High availability yêu cầu đồng bộ chính sách

Không mặc định tạo user trên Redis primary A thì mọi node Redis Cluster/Sentinel/replica đã có cùng ACL state. Với client có thể route sang node B sau `MOVED` hoặc failover, mỗi endpoint cần account và rules thích hợp.

Một lỗi `NOPERM` chỉ xảy ra sau resharding có thể là **policy drift** giữa các nodes, không phải lỗi slot routing hay mạng. Nên kiểm tra bằng chính hành trình kết nối của Java client.

## 13. Credential rotation và nguyên tắc secret management

### 13.1. Không nhúng secret trong source code

Ví dụ **không an toàn**:

~~~java
// TUYỆT ĐỐI không hardcode password production.
String password = "hard-coded-secret";
~~~

Dùng secret manager, runtime injection hoặc cơ chế cung cấp credential được tổ chức duyệt. TLS, endpoint validation và rotation là các điều kiện bổ sung; chỉ giấu password trong env variable không tự giải quyết mọi vấn đề bảo mật.

### 13.2. Quy trình xoay vòng không gián đoạn

Một Redis ACL user có thể có nhiều password được chấp nhận theo tính năng Redis đang dùng. Quy trình chung:

1. Tạo một secret mới qua hệ thống đáng tin cậy.
2. Thêm secret mới trong Redis qua kênh quản trị bảo vệ.
3. Triển khai client mới dùng secret mới, giữ đường quay lui.
4. Quan sát xác thực từ **connection mới** và health của pool.
5. Khi không còn client dùng secret cũ, thu hồi password cũ.
6. Test kết nối bằng credential cũ bị từ chối ở connection mới.
7. Lưu ACL theo cơ chế chính xác và audit kết quả.

### 13.3. Cú pháp password rule để hiểu, không dùng secret mẫu

Ví dụ **chỉ ở Redis CLI lab**:

~~~text
ACL SETUSER svc_lesson_reader >NEW_SECRET_EXAMPLE
ACL SETUSER svc_lesson_reader <OLD_SECRET_EXAMPLE
~~~

Trong ACL syntax, `>...` dùng để thêm password, `<...` dùng để loại password theo quy tắc Redis. **Không copy thẳng vào shell có history**: ký tự `>`/`<` còn có nghĩa I/O redirection của shell. Các chuỗi ở trên chỉ là placeholder.

### 13.4. Không dùng resetpass để thay rotation từng giai đoạn

`resetpass` có thể xóa tất cả password đã cấu hình trước khi ứng dụng được chuyển sang secret mới. `off` có thể làm account không còn dùng được cho kết nối mới. Khi Redis Cluster/Sentinel có nhiều nodes, thay đổi không đồng bộ còn gây lỗi ngẫu nhiên khi route sang endpoint khác.

Phải dùng canary, secret rotation plan và metrics authentication failures; đừng xoay vòng bằng cách xóa tất cả credentials trực tiếp trên production mà không có rollback.

### 13.5. ACL GENPASS và hash password

Redis có `ACL GENPASS` trong những version thích hợp để tạo random secret, và ACL hỗ trợ các dạng biểu diễn password hash theo cú pháp tương ứng.

- Random secret là thông tin nhạy cảm, không ghi vào ticket/log.
- Hash trong ACL file không phải credential mà Java client gửi khi AUTH.
- Không tự chọn hash format theo suy đoán; xác minh Redis version.
- Managed Redis có thể có rotation/password APIs riêng.
- Cần giữ secret history và ACL change records an toàn theo chính sách.

### 13.6. Kết nối đã mở và connection mới

Thay đổi ACL/password trong runtime có thể ảnh hưởng tới cả authenticated sessions và những lần connect mới theo rule cụ thể. Đừng suy rằng một connection pool hiện đang hoạt động chứng minh **restart/failover vẫn authenticate được**.

Test một connection mới với secret mới, rotation dưới tải và khả năng rollback; tránh rò password qua Java exception hoặc connection string logs.


## 14. Java/Jedis: sử dụng ACL đúng thay vì một superuser

### 14.1. Cấu hình username và password

Các phiên bản Jedis hiện đại có khả năng cấu hình username, password, TLS và connection options. Ví dụ minh họa một API thông dụng:

~~~java
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.JedisClientConfig;
import redis.clients.jedis.JedisPooled;

public final class RedisAclReaderDemo {
    public static void main(String[] args) {
        String username = System.getenv("REDIS_USERNAME");
        String password = System.getenv("REDIS_PASSWORD");

        if (username == null || username.isBlank()
                || password == null || password.isBlank()) {
            throw new IllegalStateException("Redis credential not configured");
        }

        JedisClientConfig clientConfig =
            DefaultJedisClientConfig.builder()
                .user(username)
                .password(password)
                .ssl(true)
                .build();

        // Host/cổng TLS chỉ minh họa, cần certificate verification
        // và trust-store theo chính sách thực tế.
        try (JedisPooled redis = new JedisPooled(
                new HostAndPort("redis.example.internal", 6380),
                clientConfig)) {
            String cached = redis.get("cache:lesson:101");
            System.out.println(cached == null ? "MISS" : "HIT");
        }
    }
}
~~~

Ví dụ giả định một bản Jedis có những class/constructor đã nêu. Trước khi dùng trong dự án thật, cần kiểm tra dependency version, cấu hình SSL context/certificate/trust-store, timeout, pool và class API thực tế. Port 6380 là ví dụ, không phải cổng TLS Redis bắt buộc.

### 14.2. Không đưa credential hoặc payload ra log

Không làm:

~~~java
// KHÔNG AN TOÀN:
System.out.println("Redis password=" + password);
~~~

Thay bằng telemetry ở cấp role/namespace đã redacted như `redis_request_failed{reason="noperm"}` hoặc correlation ID. Tránh gắn raw key names chứa user ID/PII làm metric label có cardinality lớn.

### 14.3. Tách credentials theo trách nhiệm

Một Java application có thể có nhiều logical Redis clients với quyền khác nhau:

~~~mermaid
flowchart LR
    A["Lesson API"] --> B["Redis reader identity"]
    A --> C["Event publisher identity"]
    B --> D[("Redis")]
    C --> D
~~~

- Reader: chỉ `GET`/`MGET`/`TTL` trên `cache:lesson:*`.
- Publisher: `PUBLISH` trên `course:events:*`.
- Background worker: tập `XREADGROUP`/`XACK` trên một Stream key theo yêu cầu.

Tách service identity làm giảm blast radius khi một credential bị lộ và giúp phân tích NOPERM. Một user dùng chung nhiều service có thể tạo tập quyền tổng hợp quá lớn.

### 14.4. Một Java client có thể cần command khởi tạo phụ

Các client library có thể gửi `PING`, `HELLO`, `CLIENT SETINFO` hoặc các command discovery/metadata tùy phiên bản và mode RESP. Một profile chỉ có `+get` có thể bị NOPERM **trước cả khi GET được gọi** nếu driver cần lệnh phụ.

Quy trình xử lý:

1. Đọc exception/log để biết command cụ thể.
2. Xác minh library/version có thực sự yêu cầu command đó.
3. Chỉ thêm command tối thiểu phù hợp.
4. Test lại negative paths; không thêm `+@all` để cho mọi thứ đi qua.
5. Kiểm tra sau upgrade client library.

### 14.5. Kết nối đã authenticate không chứng minh rotation xong

Pool có thể giữ connection cũ đã authenticated. Sau restart/failover, những connection mới có thể nhận `WRONGPASS` nếu password mới chưa được đồng bộ trên Redis node đích.

Test cold start, rolling restart, reconnect và failover bằng user/password mới trước khi thu hồi credential cũ.

### 14.6. Redis ACL và Java business authorization

Redis ACL không thể tự biết:

- Người dùng nào được xem bài học riêng tư.
- User có thuộc tenant hiện tại hay không.
- Field trong Hash có chứa dữ liệu nhạy cảm không.
- Một request thanh toán có được gửi hai lần không.

Các logic trên vẫn phải xử lý ở application và database có thẩm quyền. ACL là **defense in depth**, không thay business authorization hoặc transaction logic.

## 15. ACL khi có Redis Cluster, Sentinel và nhiều node

### 15.1. Cluster: client có thể route sang nhiều endpoints

Một client Cluster-aware có thể khởi tạo từ seed A nhưng sau đó gửi lệnh theo hash slots tới B/C. Nếu A có account `svc_lesson_reader` mà B không có, một command chuyển node có thể gặp `WRONGPASS` hoặc `NOPERM`.

~~~text
Client bootstrap từ A: AUTH thành công
  → tính hash slot của cache:lesson:101
  → B là owner hoặc đích MOVED
  → B thiếu user/rule tương ứng
  → operation bị lỗi authentication/authorization
~~~

Do đó mỗi Redis endpoint thực sự tham gia phục vụ workload phải có ACL state nhất quán và được quản trị như một phần của topology.

### 15.2. Không suy ACL tự sao chép như dữ liệu ứng dụng

Redis replication, cluster gossip và Sentinel có những vai trò khác nhau. Không được mặc định chỉnh `ACL SETUSER` trên một node sẽ tự triển khai account/rules như mong muốn ở tất cả nodes/replicas/Sentinel.

Dùng cơ chế quản lý cấu hình theo fleet/provider và xác nhận trên **mọi node có thể được client kết nối**, đặc biệt sau promotion hoặc resharding.

### 15.3. Sentinel control plane cần quyền riêng

Sentinel giám sát và có thể điều phối failover primary/replica. Quyền Sentinel thực thi tác vụ này khác hoàn toàn một API chỉ đọc cache.

Trong các Redis versions hỗ trợ, những directive như `sentinel auth-user` và `sentinel auth-pass` có thể cấu hình credential cho Sentinel kết nối Redis data nodes. Cần tham khảo yêu cầu ACL Sentinel đúng version: không copy profile `+get` của cache reader rồi mong failover hoạt động.

### 15.4. Một ma trận quyền theo thành phần

| Thành phần | Tối thiểu nên hướng tới | Tránh |
|---|---|---|
| Cache reader | Read commands + key patterns của cache | `+@all`, `~*` |
| Cache writer | Lệnh ghi cache + key namespace | Config, ACL mutation, key khác |
| Pub/Sub publisher | `+publish` + `&channel-pattern` | Publish mọi channel |
| Pub/Sub subscriber | `+subscribe`/`+unsubscribe` + channel pattern | Subscribe wildcard không kiểm soát |
| Stream consumer | Command và Stream key cần thiết | Xóa Stream, reset group vô điều kiện |
| Monitoring exporter | Lệnh xem health/metrics cần thiết | Thay đổi config |
| Sentinel | Lệnh giám sát/failover theo version | Dùng credential của Java API |
| Admin break-glass | Quyền quản trị đặc biệt, mạng hạn chế | Chia sẻ credential cho toàn bộ services |

### 15.5. ACL và Redis Cluster routing là hai điều kiện độc lập

Ngay cả khi ACL cho phép đọc hai key, một lệnh `MGET` xuyên hai hash slots vẫn có thể gặp `CROSSSLOT`. Ngược lại, gửi đúng slot owner không giải quyết NOPERM.

Trong Redis Cluster, ACL scope có thể dùng hash tags trong key name:

~~~text
~cache:{tenant42}:lesson:*
~~~

Đây là **glob key pattern**, không phải Redis Cluster slot routing rule; cặp ngoặc nhọn chỉ là ký tự tên key từ góc nhìn ACL, còn Redis Cluster có semantics hash tag khi tính slot. Phải xác minh cả authorization và routing.

### 15.6. HA và bảo mật không thay durability

Một quyền `+set` hợp lệ và một Redis failover thành công không chứng minh write đã được replicate/durable trên mọi replica. Bảo vệ Redis state quan trọng vẫn cần persistence/backup, RPO/RTO, data reconciliation và idempotency.

## 16. Lua, Functions, modules và giới hạn cách li

### 16.1. Không cho application EVAL chỉ vì dùng Redis

Lua scripting/Functions có thể giúp thực hiện logic nhiều lệnh trên key cùng slot, nhưng chúng làm tăng attack surface và nguy cơ CPU blocking nếu cấp quá rộng.

Nếu một service chỉ dùng `GET` và `SET`, không có lý do mặc định cấp `+eval`, `+fcall` hoặc `+@scripting`. Nếu service cần Lua:

- Chỉ cấp command cần thiết.
- Giới hạn key namespace và test bằng script thật.
- Không xây dynamic key names từ input người dùng không kiểm soát.
- Xem xét CPU/time limits và failover behavior.
- Quản lý source script/function và version deploy.

### 16.2. ACL kiểm tra key trong scripts/Functions cần test thực tế

Một script có thể sử dụng `KEYS`, `ARGV` và gọi Redis commands nội bộ. Không suy rằng cấp `+eval` thì mọi access trong script đều bỏ qua ACL. Đồng thời cũng không chỉ chạy `ACL DRYRUN user EVAL ...` rồi coi đó là kiểm thử hoàn chỉnh của mọi key mà script sinh ra động.

Cần kiểm thử runtime trên dataset lab với những key được phép và bị cấm, theo đúng Redis version và ACL function/script semantics.

### 16.3. Redis modules mở rộng command surface

RedisJSON, Search hoặc modules khác có command riêng, có thể có categories và cách gắn key arguments khác core Redis. Sau khi bật module hoặc nâng Redis version:

1. Inventory commands và keyspaces modules sử dụng.
2. Kiểm tra `ACL CAT` và metadata command nếu build hỗ trợ.
3. Chỉ cấp module commands thật sự cần.
4. Test positive/negative cases với tài liệu module.
5. Quan sát NOPERM và regression khi deploy.

Không mặc định `+@read` luôn bao gồm đúng các command JSON/Search cần thiết hoặc mọi command module đều được bảo vệ theo ý nghĩa của tên.

### 16.4. ACL selectors là tính năng nâng cao

Các Redis releases mới có thể hỗ trợ **ACL selectors** để mô tả nhiều tập command/key permission độc lập trong một user, thay vì một tập rule chính. Chúng có syntax/semantics riêng, bao gồm cách ghép điều kiện cho command và key.

Cần đặc biệt cẩn trọng: thêm một selector có thể **mở rộng** quyền của user ngoài rule chính nếu nó cho phép một tổ hợp command/key mới. Chỉ dùng selectors khi:

- Redis version hỗ trợ.
- Đã hiểu chính xác phạm vi của từng selector.
- Có policy review.
- Có `ACL DRYRUN`/runtime tests bao phủ cả những key ngoài scope.

Không tạo selectors theo suy đoán rồi coi chúng luôn thu hẹp quyền.

### 16.5. ACL không phải sandbox dữ liệu hoàn chỉnh

Các key patterns ràng buộc truy cập key theo semantics của Redis commands, nhưng không cung cấp đầy đủ:

- Field-level access control trong Hash.
- Per-value/element access control của Sets/Sorted Sets.
- Business authorization theo học viên/tenant.
- Rate limiting/bandwidth quota theo Redis user.
- Isolation CPU/RAM tuyệt đối giữa các workloads.
- Sự bảo đảm bảo mật nếu client còn được chạy commands quản trị không key-bound.

Đặc biệt cần kiểm tra lệnh liệt kê metadata/key names, lệnh modules và các chức năng script khi xây multi-tenant model. Với yêu cầu isolation cao, tách Redis deployments/credentials/network scopes có thể phù hợp hơn chỉ dùng ACL patterns.

## 17. Bảo vệ ACL bằng nhiều lớp

### 17.1. Không lộ Redis trực tiếp ra Internet

Một Redis có ACL tốt nhưng mở cổng công khai vẫn có nguy cơ brute-force, abuse hoặc lỗi cấu hình. Nên có firewall/private networking, TLS, ACL credentials riêng, logging/auditing và quản lý cập nhật phiên bản.

`protected-mode` và `bind` có ích trong phạm vi chức năng nhưng **không thay thế** policy mạng, ACL hoặc TLS. Managed Redis có thể dùng cơ chế VPC/firewall riêng.

### 17.2. Phân quyền tối thiểu cần đi kèm secret lifecycle

| Lớp | Biện pháp |
|---|---|
| Network | Chỉ service/subnet được phép kết nối |
| Transport | TLS với certificate validation đúng |
| Authentication | User/service credentials riêng, password mạnh |
| Authorization | Command allowlist + key/channel patterns |
| Application | Tenant/business authorization và input validation |
| Observability | ACL failures, config drift, redacted logs |
| Operations | Rotation, backup ACL, break-glass, restore test |
| Data | Encryption/retention/RPO theo yêu cầu nghiệp vụ |

### 17.3. Cảnh giác lệnh quản trị không có key arguments

Một số lệnh như thay config, flush database hoặc ACL mutation **không phụ thuộc vào một Redis key thông thường** để kiểm soát tác động. Chỉ đặt `~cache:*` mà vẫn cấp command admin có thể tạo quyền rất rộng.

Vì vậy command allowlist là hàng phòng thủ đầu tiên, key/channel restrictions là hàng tiếp theo. Không dựa vào key pattern để bảo vệ khỏi một `FLUSHALL` đã được cấp.

### 17.4. Negative testing phải là bắt buộc trong CI/CD

Một bộ kiểm thử quyền có thể kiểm tra:

- App reader chỉ đọc cache namespace.
- App reader không thể ghi/xóa hoặc gọi admin commands.
- Publisher chỉ publish channel được phép.
- Subscriber không thể đăng ký kênh ngoài phạm vi.
- Stream worker không thể xóa Stream hoặc reset group.
- Secrets cũ bị từ chối sau rotation.
- Mọi Cluster node phù hợp cùng một profile.
- Sau Redis/Jedis upgrade, lệnh khởi tạo vẫn hoạt động mà không mở quyền không cần thiết.

### 17.5. Không phụ thuộc duy nhất vào ACL để bảo vệ dữ liệu nhạy cảm

Nếu cùng Redis key chứa cả public và private fields, ACL key patterns không đủ để phân quyền theo field. Nếu dữ liệu phải bảo vệ theo tenant nghiêm ngặt, cân nhắc tách key/instance, encryption phù hợp, authorization ở API, và quyết định RPO/retention đúng nhu cầu.


## 18. Thực hành ACL: từ profile tối thiểu đến negative testing

**An toàn:** chỉ thao tác trên Redis lab hoặc staging được cấp phép, với tài khoản và dữ liệu thử nghiệm. Không chạy `ACL LOAD`, `ACL LOG RESET`, `FLUSHALL`, thay `default` hoặc admin account trên production để thử quyền. Các chuỗi `>CHOOSE_UNIQUE_SECRET` là placeholder: **không dùng như password thật** và không sao chép vào shell command có history hoặc redirection.

### Bài 1 — Khám phá user và categories

~~~redis
ACL WHOAMI
ACL USERS
ACL CAT
ACL CAT read
ACL CAT pubsub
~~~

**Yêu cầu:** phân biệt user hiện tại, danh sách users và command category. Giải thích vì sao `+@read` không tương đương chỉ `+get`.

### Bài 2 — Tạo reader giới hạn key

~~~redis
ACL SETUSER svc_lesson_reader reset on >CHOOSE_UNIQUE_SECRET ~cache:lesson:* +get +mget +exists +ttl +pttl +type +ping
ACL GETUSER svc_lesson_reader
~~~

**Yêu cầu:** giải thích từng rule và cách kiểm tra user thật sự chỉ đọc namespace `cache:lesson:*`.

### Bài 3 — Positive và negative test không side effect

~~~redis
ACL DRYRUN svc_lesson_reader GET cache:lesson:101
ACL DRYRUN svc_lesson_reader GET session:user:42
ACL DRYRUN svc_lesson_reader SET cache:lesson:101 x
ACL DRYRUN svc_lesson_reader FLUSHALL
~~~

**Yêu cầu:** lập bảng ALLOW/DENY; phân biệt command và key permission denial. `ACL DRYRUN` không thực thi lệnh `FLUSHALL`.

### Bài 4 — MGET có key ngoài scope

~~~redis
ACL DRYRUN svc_lesson_reader MGET cache:lesson:101 cache:lesson:102
ACL DRYRUN svc_lesson_reader MGET cache:lesson:101 session:user:42
~~~

**Yêu cầu:** tại sao chỉ một key không hợp pattern có thể làm toàn command bị từ chối? Redis Cluster còn điều kiện nào ngoài ACL?

### Bài 5 — Phân biệt read-only và write scope trên Redis 7+

Trên Redis hỗ trợ quyền `%R~` và `%W~`:

~~~redis
ACL SETUSER svc_lesson_editor reset on >CHOOSE_UNIQUE_SECRET %R~cache:lesson:* %W~cache:lesson:draft:* +get +mget +set +ping
ACL DRYRUN svc_lesson_editor GET cache:lesson:published:101
ACL DRYRUN svc_lesson_editor SET cache:lesson:draft:101 value
ACL DRYRUN svc_lesson_editor SET cache:lesson:published:101 value
~~~

**Yêu cầu:** nêu expected outcome và cách thiết kế thay thế trên bản Redis không hỗ trợ tính năng này.

### Bài 6 — Publisher chỉ được gửi trong một channel namespace

~~~redis
ACL SETUSER svc_event_publisher reset on >CHOOSE_UNIQUE_SECRET resetchannels &course:events:* +publish +ping
ACL DRYRUN svc_event_publisher PUBLISH course:events:42 hello
ACL DRYRUN svc_event_publisher PUBLISH internal:ops hello
~~~

**Yêu cầu:** giải thích vì sao `~course:events:*` không bảo vệ channel Pub/Sub và vì sao `&*` quá rộng cho service này.

### Bài 7 — Subscriber và pattern subscription

Thiết kế user chỉ có `+subscribe +unsubscribe` và `&course:events:*`.

**Yêu cầu:** test subscription hợp lệ và channel bị cấm trên Redis lab. Nếu cần `PSUBSCRIBE`, xác minh thêm command permission, semantics của wildcard channel patterns và hạn chế subscribe mọi channel.

### Bài 8 — Redis Stream là key

Một consumer cần `XREADGROUP`, `XACK` trên key `stream:course-events`.

**Yêu cầu:** chọn `~stream:course-events` và command allowlist phù hợp; tại sao không dùng `&stream:course-events` hoặc cấp `XTRIM`/`XDEL` cho consumer không làm retention?

### Bài 9 — Reset và thứ tự ACL rules

~~~redis
ACL SETUSER svc_demo reset on >CHOOSE_UNIQUE_SECRET ~cache:* +get +set
ACL GETUSER svc_demo
ACL SETUSER svc_demo -@all +get
ACL GETUSER svc_demo
~~~

**Yêu cầu:** giải thích quyền nào bị xóa, quyền nào vẫn được giữ và tại sao không giả định `ACL SETUSER +get` tự reset quyền cũ.

### Bài 10 — Mẫu key không phân quyền Hash fields

Giả sử key `user:42:profile` gồm field `name`, `email` và `privateNote`.

**Yêu cầu:** chứng minh `~user:42:profile` không tự giới hạn `HGET privateNote`. Đề xuất tách schema/key hoặc authorization trong Java.

### Bài 11 — Điều tra NOPERM bằng evidence

Trong lab, tạo một lệnh bị từ chối và đọc:

~~~redis
ACL LOG 10
ACL GETUSER svc_lesson_reader
~~~

**Yêu cầu:** phân loại command/key/channel denial, ghi log đã redacted, không xóa logs của môi trường thật bằng `ACL LOG RESET`.

### Bài 12 — Rotation secret không gián đoạn

Diễn tập thêm secret mới, chuyển Java client sang secret mới, kiểm tra connection mới, thu hồi password cũ và xác minh old secret bị từ chối ở connection mới.

**Yêu cầu:** có timeline và rollback, giải thích vì sao `resetpass` quá sớm có thể tạo outage.

### Bài 13 — Persistence ACL

Trên Redis lab được cấu hình đúng cơ chế ACL file/config, thay đổi một rule hợp lệ rồi lưu/restart theo runbook.

**Yêu cầu:** user/rule có còn sau restart không? Khi nào `ACL SAVE` có thể thất bại? Vì sao `ACL LOAD` không phải lệnh xem?

### Bài 14 — ACL policy drift khi Redis Cluster failover

Client có user hợp lệ trên primary A nhưng không có trên primary B sau `MOVED` hoặc failover.

**Yêu cầu:** thiết kế kiểm tra đăng nhập/command/namespace trên các nodes và quy trình đồng bộ credentials không log secrets.

### Bài 15 — Tích hợp Jedis trên TLS

Sử dụng ví dụ `RedisAclReaderDemo` với account chỉ đọc cache.

**Yêu cầu:** kiểm tra cold start, TLS endpoint, quyền GET, NOPERM trên SET, reconnect và cách xử lý secret rotation. Không mở rộng quyền thành `+@all` vì một command bootstrap.

### Bài 16 — Review multi-tenant và modules

Một Java service dùng key `tenant:{tenantId}:profile` và ACL `~tenant:* +@read`, đồng thời dự kiến bổ sung RedisJSON.

**Yêu cầu:** tìm nguy cơ key pattern quá rộng, tenant ID không validate, thiếu phân quyền field, modules commands và shared resource contention. Thiết kế negative tests trước/sau upgrade.

### Bài 17 — Break-glass trước khi tắt default user

Tổ chức muốn tắt `default` và toàn bộ users không password.

**Yêu cầu:** soạn checklist account admin thay thế, console recovery, permissions, config persistence, test connection mới, phê duyệt, audit và rollback. **Không thực thi thay đổi trên production để làm bài học.**


## 19. Sai lầm thường gặp và câu hỏi tự kiểm tra

### 19.1. Bảng xử lý những nhầm lẫn ACL

| Nhầm lẫn | Vì sao sai | Phương án |
|---|---|---|
| “Redis có mật khẩu nên mọi service an toàn” | Một credential có thể mang `+@all` | Mỗi service một user ít quyền |
| “+@read chỉ cho phép GET” | Category có thể rộng và thay đổi theo version | `ACL CAT read`, allowlist cụ thể |
| “~cache:* hạn chế Pub/Sub” | `~` là key pattern | Dùng `&channel-pattern` |
| “&stream:* bảo vệ Redis Streams” | Stream là key, không phải channel | Key pattern cho Stream |
| “Key pattern lọc field trong Hash” | Permission áp vào key, không từng field | Tách schema + app authorization |
| “ACL SETUSER tự xóa mọi rule cũ” | Rule có thể bổ sung/cộng dồn | `reset` phù hợp, `ACL GETUSER` |
| “ACL DRYRUN ALLOW nghĩa lệnh chạy thành công” | DRYRUN không thực thi và không test business logic | Runtime lab tests |
| “+@all ~cache:* đã an toàn” | Lệnh admin có thể không bị key pattern hạn chế | Command allowlist |
| “ACL thay rate limiter” | Không mặc định quota QPS/CPU theo user | Rate limit và resource isolation |
| “Chỉ cần đặt account trên một node Cluster” | Client route/failover sang node khác | Policy đồng bộ theo fleet |
| “Xoay mật khẩu bằng resetpass ngay” | Client cũ có thể không kết nối mới được | Rotation theo giai đoạn |
| “ACL SAVE luôn chạy được” | Có thể cần cấu hình aclfile | Kiểm tra deployment persistence |
| “ACL LOG không có dữ liệu nhạy cảm” | Có thể có client/key/channel metadata | Redaction và giới hạn xem |
| “Redis ACL thay TLS” | ACL không mã hóa network traffic | TLS + ACL + firewall |
| “Quyền trong Redis bảo vệ mọi tenant” | Business/field-level checks vẫn cần | App authz, schema/isolation |
| “Lỗi NOPERM chỉ xuất hiện ở ứng dụng” | Có thể do ACL drift khi đổi Redis node | Audit topology/config |

### 19.2. Câu hỏi tự kiểm tra

1. Redis ACL quản lý những thành phần nào của user, command, key và channel?
2. Vì sao Redis user không đồng nghĩa user đăng nhập nền tảng học?
3. `+@read` là nhóm command hay nhóm người dùng?
4. Authentication khác authorization như thế nào?
5. Vì sao một default user không giới hạn có thể nguy hiểm?
6. `on`, `off` và `nopass` có tác động gì?
7. Lệnh nào giúp xác minh username của connection hiện tại?
8. `ACL GETUSER` khác `ACL USERS` và `ACL LIST` như thế nào?
9. `+get` khác `+@read` ở độ rộng ra sao?
10. `-@all` và `reset` khác nhau theo phạm vi rule nào?
11. Vì sao thứ tự rule của `ACL SETUSER` quan trọng?
12. Key pattern `~cache:lesson:*` có phải regex không?
13. Chỉ có key pattern mà thiếu command permission có đọc được key không?
14. Nếu `MGET` có hai key nhưng chỉ một key hợp pattern thì sao?
15. Redis ACL có thể giới hạn `HGET` theo field riêng lẻ không?
16. `%R~`, `%W~` và `%RW~` được dùng để làm gì?
17. Cần lưu ý Redis version nào trước khi dùng tách read/write key scope?
18. `&course:events:*` khác `~course:events:*` thế nào?
19. Vì sao `&*` không phù hợp cho publisher chỉ phát một namespace?
20. `PUBLISH` và `SUBSCRIBE` cần quyền command và channel như thế nào?
21. Nếu dùng `PSUBSCRIBE` với wildcard, cần test điều gì?
22. Tại sao Redis Stream cần `~stream:...` thay vì channel permission?
23. Một Stream consumer có cần `XTRIM` và `XDEL` không?
24. `ACL DRYRUN` giúp test quyền gì mà không thực thi lệnh?
25. `ACL DRYRUN` ALLOW có chứng minh Redis Cluster slot hợp lệ không?
26. `NOAUTH`, `WRONGPASS`, `NOPERM` khác nhau thế nào?
27. `ACL LOG` có thể làm lộ những dữ liệu nào khi gửi vào ticket?
28. Vì sao không chạy `ACL LOG RESET` tùy tiện?
29. Khi nào `ACL SAVE`/`ACL LOAD` được dùng và rủi ro của LOAD?
30. Runtime ACL changes có luôn sống qua restart hoặc pod recreation không?
31. Secret rotation nên thêm credential mới hay xóa hết password cũ trước?
32. Java client có thể gửi thêm lệnh khởi tạo nào ngoài `GET`?
33. `WRONGPASS`/`NOPERM` sau failover/reshard gợi ý lỗi triển khai nào?
34. Sentinel vì sao cần một service account khác với Java cache reader?
35. Redis Lua/Functions/modules thay đổi việc review ACL ra sao?
36. ACL có thay thế authorization theo tenant, firewall hoặc TLS không?
37. Vì sao Redis ACL không tự đặt memory/QPS quota cho từng user?
38. Khi nào phải tách Redis deployments thay vì chỉ thêm key patterns?
39. Vì sao trước khi tắt `default` phải có account quản trị thay thế và rollback?
40. Nêu quy trình thiết kế/kiểm thử least privilege từ danh sách API commands đến canary production.

## 20. Tổng kết và checklist vận hành Redis ACL

### 20.1. Ma trận lựa chọn

| Nhu cầu | Rule/công cụ phù hợp | Lưu ý |
|---|---|---|
| Service reader đọc cache | `+get +mget +exists ~cache:lesson:*` | Không cấp command ngoài nhu cầu |
| Service writer ghi cache | `+set` và key pattern của writer | Chỉ quyền ghi nơi được phép |
| Đọc rộng, ghi hẹp | `%R~...`, `%W~...` | Cần Redis version phù hợp |
| Publisher phát một loại event | `+publish &course:events:*` | Không dùng `&*` nếu không cần |
| Subscriber nhận event | `+subscribe +unsubscribe &...` | Kiểm tra PSUBSCRIBE riêng |
| Redis Streams consumer | `~stream:...` + command group cần thiết | Stream là Redis key |
| Kiểm tra user/rules | `ACL GETUSER`, `ACL CAT` | Cần quyền xem tương ứng |
| Kiểm tra ALLOW/DENY | `ACL DRYRUN` | Không thay thế runtime tests |
| Điều tra NOPERM | `ACL LOG`/GETUSER/DRYRUN | Redact thông tin nhạy cảm |
| Xoay credentials | Add new → rollout → revoke old | Test connection mới |
| Lưu cấu hình ACL | ACL file/config managed workflow | Không mặc định runtime persisted |
| Redis Cluster/Sentinel | User riêng + deployment đồng bộ | Test failover và routing |
| Multi-tenant cần isolation mạnh | Nhiều lớp authz + tách namespace/deployment | ACL không field-level |
| Admin/break-glass | User riêng, truy cập mạng hạn chế | Có recovery và audit |

### 20.2. Checklist triển khai ACL

- [ ] Đã inventory các commands thực tế của từng Java service, Redis Stream worker, publisher/subscriber.
- [ ] Mỗi service có Redis user riêng hoặc lý do cụ thể khi dùng chung.
- [ ] Không có service thường dùng `+@all`, `~*` hoặc `&*` không cần thiết.
- [ ] User production không dùng `nopass` và credential được tạo bằng quy trình an toàn.
- [ ] Redis được bảo vệ bằng network policy/firewall và TLS/certificate verification thích hợp.
- [ ] Command permissions được cấp bằng allowlist nhỏ nhất khả thi.
- [ ] `ACL CAT`/command metadata được kiểm tra theo Redis version/module thật.
- [ ] Key patterns đã giới hạn đúng namespace, không gộp nhầm tenant.
- [ ] Channel patterns dùng `&pattern`, không thay bằng key pattern.
- [ ] Redis Streams được bảo vệ theo key scope và lệnh consumer group cần thiết.
- [ ] Nếu dùng `%R~`/`%W~` thì version Redis hỗ trợ và đã test runtime.
- [ ] Có negative tests cho command nguy hiểm, key ngoài namespace và channel ngoài scope.
- [ ] `ACL DRYRUN` được dùng khi hỗ trợ; không chạy destructive test production.
- [ ] Các ACL events/logs đã được giới hạn quyền xem và redacted.
- [ ] Một đường truy cập admin/break-glass đã được xác minh trước khi thu hẹp default user.
- [ ] ACL config được lưu đúng cách và test sau Redis restart.
- [ ] Các Redis nodes có thể nhận traffic được đồng bộ ACL theo vai trò.
- [ ] Java client cold start/reconnect/failover/secret rotation đã được thử trong lab.
- [ ] Lua/Functions/module commands được kiểm thử theo Redis version cụ thể.
- [ ] Không cho rằng Redis ACL thay thế authorization ứng dụng, TLS, backup hoặc RPO.
- [ ] Có rollout/canary, cảnh báo NOPERM/WRONGPASS, rollback và người chịu trách nhiệm.

**Ghi nhớ:** Redis ACL phải kết hợp **user authentication**, **command allowlist**, **key patterns** và **channel patterns**. `+@read` là command category; `~cache:lesson:*` hạn chế key; `&course:events:*` hạn chế Pub/Sub channel. Chúng kiểm soát những chiều khác nhau. Trên Redis hỗ trợ, `%R~` và `%W~` cho phép phân biệt phạm vi đọc/ghi theo key, nhưng không tự phân quyền field, tenant hay CPU/RAM. Quy trình đáng tin cậy là **xây rule theo nhu cầu thực → kiểm thử ALLOW và DENY → lưu/đồng bộ cấu hình → triển khai có canary → giám sát failures và rotation → giữ rollback**. Đây là một lớp defense-in-depth cùng TLS, mạng riêng, secret management, business authorization và thiết kế dữ liệu an toàn.
