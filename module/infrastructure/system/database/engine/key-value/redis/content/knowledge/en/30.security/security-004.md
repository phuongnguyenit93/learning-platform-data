# AUTH, tài khoản mặc định và nguyên tắc quyền tối thiểu trong Redis

## 1. Mục tiêu bài học và bối cảnh

Redis được sử dụng cho cache, session, rate limiter, queue/Stream, dữ liệu thời gian thực và nhiều cấu trúc String, Hash, Set, Sorted Set. Mỗi thành phần Java dùng Redis thường chỉ cần **một tập lệnh và một tập key rất nhỏ**, nhưng trong thực tế không ít hệ thống lại kết nối bằng tài khoản `default` với quyền truy cập tất cả.

Nếu một service cache vô tình hoặc do bị khai thác thực hiện `FLUSHALL`, `CONFIG SET`, `EVAL` hay đọc key session của dịch vụ khác, hậu quả có thể lan sang toàn bộ Redis. **Xác thực** chỉ trả lời “client này là ai?”, còn **ủy quyền** phải trả lời “danh tính đó được làm gì, trên dữ liệu nào?”.

Bài thuộc chương **Bảo mật** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mục tiêu là hiểu đúng `AUTH`, user `default`, Redis Access Control Lists (ACL), nguyên tắc **least privilege** và quy trình triển khai an toàn cho Redis độc lập, Sentinel, Cluster và ứng dụng Java.

Sau bài học, bạn có thể:

1. Phân biệt xác thực `AUTH` với giới hạn quyền Redis ACL, TLS, network isolation và bảo mật ứng dụng.
2. Mô tả hai hình thức `AUTH password` và `AUTH username password`, cùng vai trò của `HELLO ... AUTH`.
3. Giải thích ý nghĩa `default on nopass ~* &* +@all` trong cấu hình Redis OSS mặc định và các rủi ro của nó.
4. Hiểu `requirepass` là cơ chế tương thích với user `default`, không phải giải pháp least privilege.
5. Đọc/thiết kế một Redis ACL gồm `on/off`, `reset`, password rules, key patterns, channel patterns và command permissions.
6. Tạo user có **quyền đọc/ghi đúng mức**, giới hạn prefix, tránh `+@all` cho ứng dụng.
7. Sử dụng `ACL GETUSER`, `ACL WHOAMI`, `ACL CAT`, `ACL DRYRUN` và `ACL LOG` để xác minh/điều tra mà không thử những thao tác phá dữ liệu.
8. Biết các giới hạn của ACL đối với multi-key, Lua/Functions, module commands, Pub/Sub và client libraries.
9. Xây dựng kế hoạch vô hiệu hóa quyền của `default` và **luân chuyển secret** không gây lockout.
10. Viết Java/Jedis kết nối bằng named user, TLS và cấu hình secret bên ngoài mã nguồn.
11. Phân biệt `NOAUTH`, `WRONGPASS`, `NOPERM`, `READONLY` và lỗi network.
12. Thiết kế kiểm thử quyền, monitoring và runbook khôi phục theo nguyên tắc tối thiểu.

> **Giới hạn tác nghiệp:** tất cả câu lệnh thay đổi ACL trong bài chỉ dùng trên **Redis lab độc lập và có quyền quản trị**. Không chạy `ACL SETUSER default off`, `ACL LOAD`, `ACL DELUSER` hoặc thay đổi `requirepass` trên production nếu chưa chuẩn bị tài khoản quản trị thay thế, kiểm thử client/replica/Sentinel và phương án rollback. Các secret viết dưới dạng `LAB_ONLY_...` không được dùng thật.

## 2. Bức tranh các lớp bảo vệ Redis

Xác thực, phân quyền và mã hóa bảo vệ **những khía cạnh khác nhau**:

```text
                     Java application
                            |
                   Secret từ secret store
                            |
                 TLS + kiểm chứng server
                            |
                     Network controls
                            |
                 AUTH / HELLO ... AUTH
                            |
                   Redis ACL username
                            |
          +-----------------+-----------------+
          |                 |                 |
       Commands          Key patterns      Pub/Sub channels
          |                 |                 |
        GET/SET        cache:catalog:*      events:catalog:*
          |                 |                 |
          +-----------------+-----------------+
                            |
                    Redis data server
```

Một lớp bảo vệ không thay thế các lớp còn lại:

- **Firewall/private network** hạn chế ai có thể kết nối Redis, nhưng không biết một app nên được đọc những key nào.
- **TLS** bảo vệ dữ liệu/credential trên đường truyền và có thể xác thực server bằng chứng chỉ; nó không tự cấp/giới hạn quyền lệnh.
- **AUTH** xác thực một connection Redis.
- **ACL** gắn quyền command, key và Pub/Sub channel cho danh tính của connection.
- **Quản lý secret** tránh hardcode password và hỗ trợ xoay vòng/thu hồi.
- **Audit, monitoring, backup** giúp phát hiện truy cập sai, điều tra và khôi phục sau sự cố.

### 2.1. Redis không nên phơi Internet trực tiếp

Redis có nhiều lệnh có khả năng sửa toàn bộ dữ liệu và cấu hình. Không dùng một password để biện minh việc mở port Redis cho mọi IP. Redis production nên nằm trong mạng riêng được quản lý, chỉ cho những workload và admin endpoints cần thiết kết nối.

**Protected mode** của Redis là biện pháp an toàn hỗ trợ một số tình huống cấu hình không an toàn, **không phải thay thế** ACL, TLS hay firewall.

### 2.2. Authentication và authorization khác nhau

| Câu hỏi | Cơ chế Redis | Ví dụ |
| --- | --- | --- |
| “Client là ai?” | `AUTH`, `HELLO ... AUTH` | `AUTH svc_catalog ...` |
| “Client được chạy lệnh gì?” | ACL command permissions | `+get +mget`, không `+set` |
| “Client được chạm key nào?” | ACL key patterns | `~cache:catalog:*` |
| “Client được publish/subscribe channel nào?” | ACL channel patterns | `&events:catalog:*` |
| “Ai có quyền đổi cấu hình?” | Tài khoản admin riêng, giới hạn `ACL`/`CONFIG` | Không cấp cho web app |
| “Dữ liệu truyền có bị nghe lén?” | TLS/transport security | TLS Redis endpoint |
| “Password đang lưu ở đâu?” | Secret manager / runtime configuration | Không hardcode trong Git |

**Sai lầm điển hình:** dùng `AUTH` thành công để kết luận một service “đã được phân quyền an toàn”. Nếu user vừa xác thực có `+@all ~* &*`, service vẫn có quyền gần như toàn bộ.

## 3. Các thế hệ xác thực Redis cần phân biệt

Redis trước 6.0 chủ yếu dùng password cho một danh tính mặc định qua `requirepass`. Redis 6.0 đưa vào **ACL có named users**, hỗ trợ quản lý từng service theo tập quyền.

| Redis version / chế độ | Khả năng |
| --- | --- |
| Redis OSS trước 6.0 | `AUTH password` kiểu cũ, không có named ACL users theo Redis 6 |
| Redis OSS 6.0+ | `AUTH username password`, `ACL SETUSER` và command/key permissions |
| Redis OSS 6.2+ | ACL Pub/Sub channel patterns `&...`; default behavior có khác biệt theo version |
| Redis OSS 7.0+ | `ACL DRYRUN`, ACL key read/write patterns `%R~...`/`%W~...` |
| Redis Cluster | Mỗi Redis node áp dụng ACL theo cấu hình của node; phải đồng bộ deployment và credentials |
| Redis Sentinel | Sentinel là **control plane riêng** với authentication/configuration riêng |
| Redis Cloud/Software hoặc dịch vụ quản lý | Có thể phải quản lý user/role qua console/API, nhiều lệnh `ACL SETUSER` bị chặn |

Bài tập dùng Redis OSS có ACL; không mặc định tất cả managed Redis cung cấp quyền administrator hoặc cùng cú pháp cho mọi tính năng.

### 3.1. Kiểm tra phiên bản trước khi dùng lệnh mới

Trong Redis lab có quyền tương ứng:

```redis
INFO server
COMMAND INFO AUTH
COMMAND INFO ACL
```

`INFO server` giúp xác định `redis_version`. Một số lệnh ACL mở rộng chỉ có ở bản mới; nếu chạy vào Redis cũ có thể nhận unknown command. Với managed service, lệnh tồn tại chưa chắc user được phép gọi.

### 3.2. Redis ACL không tương đương role model đầy đủ của tổ chức

ACL tạo các **user** và luật trực tiếp cho user; không có generic role hierarchy như IAM của cloud. Nếu nhiều service cần cùng quyền, nên tạo template quyền ở Infrastructure as Code rồi áp dụng riêng cho từng user, tránh cho mọi service dùng chung một credential.

## 4. AUTH: cú pháp một tham số và hai tham số

`AUTH` xác thực **connection hiện tại**:

```redis
AUTH password
AUTH username password
```

- **Một tham số:** mặc định username là `default`.
- **Hai tham số:** chỉ rõ một named ACL user.
- Nếu credential hợp lệ và user đang `on`, Redis thường trả `OK`.
- Nếu sai, Redis có thể trả `WRONGPASS`; nguyên nhân có thể là username sai, password sai hoặc user `off`.
- `AUTH` không cấp thêm quyền vượt ACL của user vừa xác thực.

### 4.1. Ví dụ lab với named user

Sau khi administrator đã tạo user trong Redis lab:

```redis
AUTH svc_catalog LAB_ONLY_REPLACE_WITH_RANDOM_SECRET
ACL WHOAMI
```

Kỳ vọng `AUTH` trả `OK` và `ACL WHOAMI` trả `svc_catalog` **nếu** user được phép chạy `ACL WHOAMI` theo chính sách và phiên bản phù hợp. Không phải ứng dụng nào cũng nên có quyền gọi các lệnh introspection; nếu `ACL WHOAMI` bị `NOPERM`, cách xác thực chính vẫn là kết quả `AUTH` và kiểm thử command được phép.

> **Không nhập password thật trong transcript, ticket, command-line argument hoặc màn hình chia sẻ.** Command lab minh họa cú pháp, không khuyến khích gõ credential production ngay trong Redis CLI/history.

### 4.2. Lệnh AUTH không bật mã hóa

Nếu kết nối Redis không có TLS và mạng không được bảo vệ, dữ liệu xác thực hoặc payload Redis có thể đi qua kênh không mã hóa. `AUTH` chỉ là kiểm tra credential; nó **không chuyển kết nối TCP thành TLS**.

Ứng dụng production nên dùng TLS với xác minh hostname/certificate khi hạ tầng hỗ trợ; không vô hiệu hóa kiểm chứng chứng chỉ chỉ để “kết nối được”.

### 4.3. Authentication tồn tại theo connection

Khi connection pool cấp connection mới, nó phải được xác thực theo cấu hình client. Sau reconnect/failover, không giả định trạng thái AUTH của một socket cũ vẫn áp dụng cho socket mới.

Một Redis client chuẩn sẽ thực hiện AUTH/HELLO tương ứng trong handshake; không tự gắn một `AUTH` thủ công vào mỗi request HTTP.

### 4.4. HELLO ... AUTH

Với client hỗ trợ RESP3:

```redis
HELLO 3 AUTH svc_catalog LAB_ONLY_REPLACE_WITH_RANDOM_SECRET
```

`HELLO` có thể thương lượng phiên bản RESP và xác thực kết nối cùng lúc. Java client thường tự quản lý giao thức này; không phải tự thêm `HELLO 3` vào mọi workflow.

## 5. User default: vì sao cấu hình mặc định cần được hiểu rõ?

Trong Redis OSS dùng cấu hình ACL mặc định chưa được bảo vệ, một output điển hình của `ACL LIST` là:

```text
user default on nopass ~* &* +@all
```

Diễn giải:

| Thành phần | Ý nghĩa |
| --- | --- |
| `default` | User đặc biệt có sẵn khi Redis khởi tạo |
| `on` | User đang được bật |
| `nopass` | User không cần password theo ACL; bất kỳ password thử với user này cũng được chấp nhận theo semantics `nopass` |
| `~*` | Cho phép truy cập mọi key theo key pattern |
| `&*` | Cho phép mọi Pub/Sub channel theo channel pattern (khi tính năng hỗ trợ) |
| `+@all` | Cho phép tất cả Redis commands, bao gồm những command do module cung cấp |

**Đây không phải cấu hình an toàn để phơi ra cho những client không tin cậy.** Một kết nối mới có thể được mặc định gắn user `default` và không cần AUTH khi `default` đang `on nopass`.

### 5.1. Default user không phải chỉ là “người dùng không có tên”

`default` là một ACL user thực với trạng thái và quyền riêng. Redis giữ tính tương thích với các client cũ bằng cách cho phép `AUTH password` ngầm đăng nhập `default`.

Do đó, hai service kết nối mà không gửi username có thể đang dùng **cùng một danh tính**; khó phân biệt trách nhiệm và tách quyền.

### 5.2. Vì sao nopass nguy hiểm?

`nopass` **không có nghĩa password là chuỗi trống cần được bảo vệ**. Nó biểu diễn chế độ **không cần password**. Kết hợp với `+@all ~*`, bất kỳ client có thể kết nối sẽ có tập quyền rất lớn.

Đừng nhầm với:
- Một user có password mạnh nhưng chỉ được phép `+get`.
- Một user `off` không thể đăng nhập mới.
- Một user `on` nhưng không có password và không có `nopass`, không thể đăng nhập bằng credential thông thường.

### 5.3. Không kết luận production thực tế đang cấu hình như trên

Một Redis production có thể đã:
- Đặt password cho `default`.
- Vô hiệu hóa `default`.
- Giới hạn lệnh/key của `default`.
- Dùng `aclfile` hoặc cấu hình inline.
- Có RBAC từ managed Redis.

Vì vậy, **phải đọc cấu hình hiệu lực có quyền**, không suy từ phiên bản hay tài liệu rằng user `default` đang có quyền cao nhất.

### 5.4. Khi nào nên vô hiệu hóa default?

Trong một hệ thống đã chuyển toàn bộ ứng dụng sang named users, có admin/break-glass user riêng và đã xác nhận đường truy cập vận hành, tổ chức có thể chọn:

```redis
ACL SETUSER default off
```

**Đây chỉ là ví dụ thao tác quản trị**, không phải câu lệnh thực hành tùy tiện. Nếu thực hiện sớm, ứng dụng/monitoring/replica còn dùng `default` có thể mất khả năng reconnect; administrator có thể tự khóa cửa.

Ngoài ra, việc disable user không nhất thiết lập tức ngắt mọi **connection đang authenticated** với user đó. Phải có kế hoạch xử lý connection cũ và kiểm thử kết nối mới, không dùng “đã off nên không còn ai dùng được” như bằng chứng đầy đủ.

## 6. requirepass là gì và giới hạn của nó?

Một cấu hình kiểu cũ:

```conf
requirepass LAB_ONLY_NOT_A_REAL_SECRET
```

Trong Redis 6+, `requirepass` là cơ chế tương thích gắn yêu cầu password vào **default user**. Một client cũ có thể gọi:

```redis
AUTH LAB_ONLY_NOT_A_REAL_SECRET
```

Nhưng xét theo least privilege, “mọi service dùng cùng một password global” có các hạn chế:

1. Khó biết service nào thực hiện một lệnh.
2. Không dễ thu hồi credential của một service mà không ảnh hưởng service khác.
3. Nếu `default` có `+@all ~*`, password không ngăn command quá quyền.
4. Rotation cần phối hợp nhiều client cùng lúc.
5. Password bị lộ ở một service có thể ảnh hưởng toàn Redis.
6. Không giới hạn key namespace/channel riêng của từng tenant.

**Hướng nên chọn:** dùng **named users với ACL**, một danh tính cho mỗi service/role thực tế, quyền được cấp theo contract.

### 6.1. requirepass và aclfile

Các phiên bản Redis/cấu hình triển khai có quy tắc cụ thể khi dùng `requirepass` cùng ACL users/`aclfile`. Không nên dùng hai nguồn cấu hình cạnh tranh như một cách “xác thực hai lần”. Kiểm tra cách Redis instance thực tế nạp ACL và nguồn IaC đang quản lý.

### 6.2. Chuyển từ requirepass phải tương thích client

Nếu một service Java cũ chỉ gửi password mà không hỗ trợ username, nó sẽ tiếp tục đăng nhập `default`. Muốn chuyển sang `svc_catalog`, client cần hỗ trợ `username + password`, đồng thời driver/pool phải dùng đúng hai giá trị đó.

## 7. Redis ACL định nghĩa những chiều quyền nào?

Một ACL user có các thành phần:

```text
user <name>
    on|off
    password(s)
    command rules
    key patterns
    channel patterns
    optional selectors / advanced rules
```

Một ví dụ về ý tưởng:

```text
user svc_catalog
    on
    password: do secret manager cấp
    commands: GET, MGET, EXISTS, TTL
    keys: cache:catalog:*
    channels: không có
```

Đây là **mô hình phân quyền**, không phải cú pháp một câu lệnh. Các phần bên dưới sẽ chuyển thành ACL rule thực tế.

### 7.1. Trạng thái on/off

- `on`: user được phép authentication khi credential phù hợp.
- `off`: user không được AUTH mới.
- Disabled user vẫn có thể có các permission cấu hình sẵn để kích hoạt lại về sau.
- Thay đổi trạng thái user phải xét đến **connection hiện tại** và kế hoạch thu hồi.

### 7.2. Password rules

- `>password`: thêm password được chấp nhận cho user.
- `<password`: gỡ một password đang tồn tại.
- `resetpass`: bỏ danh sách password và loại bỏ trạng thái `nopass` tương ứng.
- `nopass`: không yêu cầu password; cũng xóa danh sách password được cấu hình.
- `#hash` và `!hash` hỗ trợ quản lý password dưới dạng SHA-256 hash theo cú pháp Redis ACL (chỉ dùng khi có pipeline quản lý bí mật phù hợp).

Câu lệnh `ACL SETUSER` có thể đưa password vào command argument. Trong shell, ký tự `>`/`<` còn có ý nghĩa redirection. **Không paste password thật vào terminal shell/script hoặc log công khai.** Ví dụ chỉ mô tả syntax để dùng trong Redis CLI lab; production phải đi qua secret manager và quy trình bảo vệ.

### 7.3. Reset không giống resetpass

- `resetpass`: chỉ xử lý phần mật khẩu.
- `resetkeys`: xóa các key patterns đang được phép.
- `resetchannels`: xóa channel patterns đang được phép.
- `-@all` hoặc `nocommands`: bỏ quyền command.
- `reset`: reset toàn diện rule set theo semantics user của Redis, đưa user về trạng thái hạn chế để cấu hình lại có chủ đích.

Dùng `reset` khi xây một ACL từ đầu trong lab/automation giảm rủi ro để sót quyền từ lần cấu hình trước, nhưng **không áp dụng trên user đang phục vụ production khi chưa có chuyển đổi từng bước**.

## 8. Cấp quyền command: chính xác thay vì cấp cả nhóm quá rộng

ACL dùng dấu cộng hoặc trừ:

```text
+get          Cho phép GET
+set          Cho phép SET
-mget         Cấm MGET
+@read        Cho phép category read
+@write       Cho phép category write
-@all         Loại bỏ mọi command
+@all         Cho phép mọi command
```

Các category có thể xem bằng:

```redis
ACL CAT
ACL CAT read
ACL CAT write
ACL CAT dangerous
```

### 8.1. Cấp từng command khi có thể

Một service chỉ đọc catalog thường cần:

```text
+get +mget +exists +ttl +pttl
```

Nếu chỉ cần năm lệnh đó, đừng cấp `+@all` hoặc `+@read` trước rồi trừ ngẫu nhiên, vì những category có thể chứa nhiều command service chưa cần.

### 8.2. Vì sao +@all -@dangerous vẫn quá rộng?

Cách cấp:

```text
+@all -@dangerous
```

vẫn có thể cho phép nhiều thao tác đọc/ghi ngoài mục tiêu của service và module commands, vì `+@all` bao gồm cả command của module. Danh sách category còn phụ thuộc phiên bản và module.

**Nguyên tắc:** ưu tiên allowlist command cụ thể thay vì cấp rộng rồi blacklist. `-@dangerous` không thay thế phân quyền key và quản lý admin.

### 8.3. Command categories không tự cấp module commands

Redis module (ví dụ Redis Search/JSON ở các bản phân phối liên quan) có command riêng; các category như `+@read` không mặc nhiên bao phủ toàn bộ module command. Cần kiểm tra bảng command/module của phiên bản và cấp đúng tên lệnh module khi cần.

Không sử dụng `+@all` để “sửa nhanh” lỗi `NOPERM` từ một module.

### 8.4. Quyền subcommand nâng cao

Một số command có subcommand nhạy cảm, ví dụ quản trị cấu hình. Redis ACL ở các phiên bản hỗ trợ có cơ chế cấp quyền subcommand như `+config|get`, nhưng cần thử trên đúng server version và công cụ quản lý ACL.

Ngay cả khi có thể cấp `CONFIG GET` riêng, không cấp `CONFIG SET`/`CONFIG REWRITE` cho service thường. Hãy cân nhắc có thật sự cần introspection config từ app hay không.

## 9. Giới hạn key bằng pattern

ACL dùng cú pháp:

```text
~cache:catalog:*
~session:web:*
~app:tenant42:*
```

`~pattern` cho phép command có truy cập key phù hợp với glob-style pattern. `~*` nghĩa mọi key, thường quá rộng cho service chỉ phụ trách một namespace.

### 9.1. Ví dụ reader chỉ truy cập catalog

```text
commands: +get +mget +exists
keys: ~cache:catalog:*
```

Khi đã xác thực:
- `GET cache:catalog:product:100` → được phép về command và key.
- `GET session:web:abc` → bị `NOPERM` vì key không thuộc prefix.
- `SET cache:catalog:product:100 ...` → bị `NOPERM` vì không có `+set`.

**Cả hai lớp đều phải đúng:** command được phép **và** key phù hợp. Cấp `+get` một mình không tự cho phép mọi key nếu không có key pattern.

### 9.2. Multi-key command

Với:

```redis
MGET cache:catalog:product:1 cache:catalog:product:2
```

cả hai key phải phù hợp ACL, đồng thời phải có `+mget`.

Nếu một key nằm trong `session:web:*`, kết quả thường bị `NOPERM`. Đừng xem ACL pattern chỉ kiểm tra key đầu tiên rồi suy những key sau được bỏ qua.

### 9.3. ACL pattern không phải cơ chế tenant isolation hoàn chỉnh

Một prefix ACL hữu ích nhưng chưa chắc đủ để cô lập tenant trong mọi kiểu dữ liệu:
- Một Hash chứa cả tenant A và tenant B ở **cùng key** không thể tách quyền tới từng field chỉ bằng `~prefix:*` thông thường.
- Redis module/search có thể dùng query/index riêng, cần đánh giá command/key semantics và tenant filtering.
- Lua/Functions có thể chạm nhiều key theo cách code cần kiểm tra.
- Không cấp một key pattern quá rộng nếu tên key có các biến do người dùng kiểm soát.

Thiết kế key naming và chia dữ liệu phải đi cùng ACL, không trông vào prefix như một hàng rào duy nhất cho dữ liệu nhạy cảm.

### 9.4. Đọc và ghi key patterns trên Redis 7.0+

Redis ACL hỗ trợ pattern theo loại truy cập:

```text
%R~cache:catalog:*
%W~cache:catalog:*
%RW~cache:catalog:*
```

Ý nghĩa:
- `%R~...`: cho phép thao tác đọc dữ liệu theo semantics của Redis ACL.
- `%W~...`: cho phép thao tác ghi.
- `%RW~...`: tương đương quyền đọc/ghi thông thường `~...`.

Cần lưu ý cách Redis xác định “read” có sắc thái riêng: một số command metadata hoặc kiểm tra tồn tại không được phân loại giống `GET`. Vì vậy, **phải kiểm thử câu lệnh thực tế bằng `ACL DRYRUN`** trên phiên bản phù hợp, không đoán quyền chỉ từ tên command.

## 10. Pub/Sub channel patterns và giới hạn quyền nhận/gửi

Từ Redis 6.2, ACL có thể giới hạn channel:

```text
&events:catalog:*
&notifications:order:*
```

Một user dùng Pub/Sub cần **cả quyền command** và **channel phù hợp**:

```text
+publish +subscribe
&events:catalog:*
```

### 10.1. Không quên resetchannels

Một user chỉ đọc key và **không dùng Pub/Sub** nên không có channel permission. Trong cấu hình ACL rõ ràng:

```text
resetchannels
```

Loại bỏ quyền channel đã cấp trước đó. Nếu user cần Pub/Sub, dùng `resetchannels` trước rồi cấp riêng channel được phép.

### 10.2. Khác biệt mặc định theo phiên bản

Redis 6.2 có behavior tương thích với Redis 6.0 liên quan quyền channel của **user mới**; Redis 7.0 thay đổi mặc định của `acl-pubsub-default` theo hướng hạn chế channel mới.

**Không dựa vào default behavior để bảo mật.** Cấu hình rõ `resetchannels` rồi cấp `&pattern` cho từng user; kiểm tra `ACL GETUSER` và test thật.

### 10.3. PSUBSCRIBE cần kiểm tra riêng

Với ACL, `PSUBSCRIBE` có quy tắc đối chiếu pattern channel không giống hoàn toàn `SUBSCRIBE`/`PUBLISH`. Một pattern subscription có thể cần **khớp literal với pattern đã cấp**, không chỉ giao nhau về mặt tập channel.

Do đó:
- Kiểm thử `SUBSCRIBE events:catalog:changed`.
- Kiểm thử `PUBLISH events:catalog:changed ...`.
- Kiểm thử `PSUBSCRIBE events:catalog:*` theo ACL pattern.
- Không cấp `&*` chỉ để tránh lỗi cho worker nhận một vài channel.

## 11. Tạo user mới: mặc định hạn chế và ACL SETUSER cộng dồn

Một user chưa tồn tại khi được tạo bằng `ACL SETUSER` thường bắt đầu ở trạng thái hạn chế: chưa có quyền command/key và chưa thể xác thực cho đến khi kích hoạt/cấp mật khẩu phù hợp.

Ví dụ lab:

```redis
ACL SETUSER svc_new
ACL GETUSER svc_new
```

User mới có thể xuất hiện `off` và không có quyền hoạt động.

### 11.1. ACL SETUSER áp dụng incrementally

Hai lệnh:

```redis
ACL SETUSER svc_new +get
ACL SETUSER svc_new +set
```

thường tạo ra **cả hai quyền** `+get` và `+set` trên user, không phải lệnh sau thay thế lệnh trước.

Tương tự, nếu thêm `~session:*` sau khi đã có `~cache:*`, cả hai prefix có thể tiếp tục được phép. Đây là lỗi phổ biến khi automation “cập nhật ACL” mà không reset các quyền cũ.

### 11.2. Reset để tạo contract deterministic

Khi làm trên lab/user riêng được phép thay:

```redis
ACL SETUSER svc_new reset
```

Sau đó đặt lại user theo contract đầy đủ. Trên production, thay đổi ACL phải là **quá trình migration có rollback** vì reset có thể khiến client đang chạy mất quyền ngay lập tức.

### 11.3. Không sửa user khác chỉ để test

Nếu Redis lab dùng chung, cũng không nên thay đổi user do lớp học khác quản lý. Tạo tên user lab riêng, key demo riêng và dọn đúng phạm vi được cấp phép sau bài học.

## 12. Bài lab A — user chỉ đọc namespace catalog

**Tiền đề:** Redis OSS 7+ chạy trong lab cô lập, có admin riêng với quyền quản lý ACL. Những chuỗi password viết dưới đây là **placeholder dùng để học**, tuyệt đối không dùng làm secret thực tế. Chỉ chạy trong **redis-cli interactive kết nối an toàn**; khi thao tác qua shell, phải xử lý ký tự `>` và chính sách bảo mật shell phù hợp.

### 12.1. Xác định contract trước khi cấp quyền

Ứng dụng `catalog-reader` cần:

- Đọc các key `cache:catalog:*`.
- Đọc một hoặc nhiều key qua `GET`/`MGET`.
- Kiểm tra tồn tại hoặc TTL.
- Thực hiện `PING` cho health check nếu thiết kế yêu cầu.
- Không được `SET`, `DEL` hoặc `FLUSHDB`.
- Không được đọc `session:*`, `payment:*`.
- Không dùng Pub/Sub.
- Không đổi ACL, config hay topology.

Từ contract mới xây ACL, không bắt đầu bằng `+@all`.

### 12.2. Lệnh tạo user trong Redis lab

Trong **phiên quản trị riêng**:

```redis
ACL SETUSER svc_catalog_reader reset on >LAB_ONLY_CHANGE_ME_TO_RANDOM_SECRET ~cache:catalog:* resetchannels +ping +get +mget +exists +ttl +pttl
```

Ý nghĩa của thứ tự rule:
- `reset` bỏ các quyền cũ để tránh tích lũy ngoài ý muốn.
- `on` bật user.
- `>...` đặt password placeholder cần thay bằng secret ngẫu nhiên trong lab thực tế.
- `~cache:catalog:*` chỉ cho phép key phù hợp.
- `resetchannels` không có quyền channel.
- `+ping +get ...` chỉ cho phép đúng các command đã liệt kê.

**Không chạy câu lệnh này để thay đổi một user đang được hệ thống production sử dụng.** `reset` có thể tước quyền ngay lập tức, còn password đặt trong câu lệnh có nguy cơ xuất hiện trong lịch sử/lệnh giám sát nếu thiếu kiểm soát.

### 12.3. Kiểm tra quyền bằng ACL DRYRUN

Trong **phiên admin** (Redis 7.0+):

```redis
ACL DRYRUN svc_catalog_reader GET cache:catalog:product:42
ACL DRYRUN svc_catalog_reader MGET cache:catalog:product:42 cache:catalog:product:43
ACL DRYRUN svc_catalog_reader GET session:web:token42
ACL DRYRUN svc_catalog_reader SET cache:catalog:product:42 changed
ACL DRYRUN svc_catalog_reader FLUSHALL
```

Kỳ vọng về **quyền**, không về sự tồn tại của key:

| Lệnh giả lập | Quyền kỳ vọng | Vì sao |
| --- | --- | --- |
| `GET cache:catalog:product:42` | Allow | Có `+get` và đúng pattern |
| `MGET` hai key catalog | Allow | Có `+mget` và mọi key đúng pattern |
| `GET session:web:token42` | Deny | Key ngoài prefix |
| `SET cache:catalog:product:42 ...` | Deny | Không có `+set` |
| `FLUSHALL` | Deny | Không có command permission |

`ACL DRYRUN` mô phỏng quyền nên **không thực thi** `SET` hoặc `FLUSHALL`. Đây là cách an toàn hơn để tạo negative tests thay vì chạy những command nguy hiểm bằng tài khoản đang có dữ liệu.

### 12.4. Kiểm tra dưới user reader trong kết nối mới

Trên một **kết nối lab khác**, xác thực:

```redis
AUTH svc_catalog_reader LAB_ONLY_CHANGE_ME_TO_RANDOM_SECRET
PING
GET cache:catalog:product:42
```

Nếu key chưa tồn tại, `GET` có thể trả `(nil)` nhưng đây là **kết quả lệnh đọc hợp lệ**, khác lỗi `NOPERM`.

Khi dùng connection để kiểm chứng, tránh gọi lệnh đã cố tình không cấp, trừ khi đang kiểm thử negative case có kiểm soát. Không dùng cùng kết nối admin để kết luận quyền của reader.

### 12.5. Mệnh đề cần nhớ

**Một user có quyền `+get` nhưng không có `~prefix:*` chưa được phép đọc key đó; một user có `~prefix:*` nhưng không có `+get` cũng không đọc được.** Least privilege là giao của nhiều lớp quyền.

## 13. Bài lab B — user cache writer chỉ sửa đúng namespace

Một cache writer có thể cần:
- `GET` đọc hiện trạng.
- `SET` tạo và cập nhật cache.
- `DEL` xóa cache do invalidation.
- `EXPIRE`/`TTL` quản lý vòng đời.
- Không có quyền mở rộng sang `session:*` hoặc thay cấu hình Redis.

### 13.1. Tạo user writer riêng

Trong Redis lab:

```redis
ACL SETUSER svc_catalog_writer reset on >LAB_ONLY_WRITER_RANDOM_SECRET ~cache:catalog:* resetchannels +ping +get +set +del +expire +ttl
```

Lệnh này có thể cho phép `DEL` trên những key thuộc prefix cache. Vì vậy, phải có **owner rõ ràng** của namespace và không để key dữ liệu chính không thể phục hồi nằm dưới cùng prefix nếu service không đáng tin.

### 13.2. Kiểm thử lệnh được phép

```redis
ACL DRYRUN svc_catalog_writer SET cache:catalog:product:42 value
ACL DRYRUN svc_catalog_writer GET cache:catalog:product:42
ACL DRYRUN svc_catalog_writer EXPIRE cache:catalog:product:42 600
ACL DRYRUN svc_catalog_writer DEL cache:catalog:product:42
```

Các lệnh giả lập trên được phép nếu user đúng cấu hình.

### 13.3. Kiểm thử lệnh không được phép

```redis
ACL DRYRUN svc_catalog_writer GET payment:order:42
ACL DRYRUN svc_catalog_writer SET session:web:42 token
ACL DRYRUN svc_catalog_writer CONFIG SET maxmemory 1048576
ACL DRYRUN svc_catalog_writer FLUSHDB
ACL DRYRUN svc_catalog_writer ACL SETUSER default on
```

Kỳ vọng tất cả bị từ chối vì command và/hoặc key ngoài contract.

**Đừng dùng `CONFIG SET`/`FLUSHDB` thật để thử user này.** `ACL DRYRUN` là điều kiện an toàn của bài lab.

### 13.4. Vì sao không dùng user reader cho writer?

Nếu thêm `+set` vào `svc_catalog_reader`, người dùng reader bất kỳ bị lộ credential cũng có thể sửa catalog cache. Tách hai user cho phép:
- Service chỉ đọc thực sự không thể ghi.
- Rotation/thu hồi riêng theo chức năng.
- Truy vết tên user rõ trong logs.
- Chính sách giới hạn kết nối và network linh hoạt hơn.
- Không cần cấp quyền rộng dần theo thời gian.

## 14. Bài lab C — quyền rate limiter không đồng nghĩa quyền admin

Một rate limiter thường dùng một key theo cửa sổ:

```text
rate:login:{user42}:2026-11-29T10:00
```

Với biến thể đơn giản:
- `INCR` đếm.
- `EXPIRE` đặt hạn.
- `GET` hoặc `TTL` phục vụ kiểm tra.

Một ACL lab:

```redis
ACL SETUSER svc_rate_limiter reset on >LAB_ONLY_RATE_RANDOM_SECRET ~rate:login:* resetchannels +ping +incr +expire +get +ttl
```

### 14.1. Cần thận trọng tính nguyên tử của flow

Một rate limiter chuẩn có thể cần script/Lua hoặc transaction để bảo đảm `INCR` và `EXPIRE` phối hợp đúng, nhưng **không có nghĩa nên cấp `+eval` đại trà** cho mọi application.

Nếu dùng Lua hoặc Redis Functions:
1. Xác định lệnh thực tế được script gọi.
2. Xem cách ACL kiểm tra script/function theo Redis version.
3. Giới hạn key namespace và khả năng truy cập trong script.
4. Kiểm thử những key/command không được phép.
5. Cân nhắc triển khai dedicated component/function với contract bảo mật rõ.

### 14.2. Không dùng `KEYS *` để đếm user request

Lệnh `KEYS *` quét keyspace và có thể gây block trên tập key lớn; rate limiter production không cần quyền này. Đừng cấp `+keys`/`+scan` cho user request chỉ vì một lần debug nhanh.

### 14.3. Khi dữ liệu cần độ bền

Rate limit có thể tái lập được, nhưng marker chống thanh toán trùng hoặc token revocation có mức rủi ro khác. Cần phân loại dữ liệu trước khi cho phép eviction/TTL hoặc chia namespace. ACL hạn chế truy cập, **không biến Redis thành lưu trữ có tính bền vững tuyệt đối**.

## 15. Bài lab D — user Pub/Sub chỉ có phạm vi channel cần thiết

Giả sử một service gửi notification catalog và một worker chỉ nhận:

```text
events:catalog:changed
events:catalog:deleted
```

Ta có thể tách publisher và subscriber.

### 15.1. Publisher chỉ được gửi

```redis
ACL SETUSER svc_catalog_pub reset on >LAB_ONLY_PUB_RANDOM_SECRET resetchannels &events:catalog:* +ping +publish
```

### 15.2. Subscriber chỉ được đăng ký

```redis
ACL SETUSER svc_catalog_sub reset on >LAB_ONLY_SUB_RANDOM_SECRET resetchannels &events:catalog:* +ping +subscribe +unsubscribe
```

Hai user trên **không cần key patterns** vì ví dụ chỉ làm Pub/Sub, không thao tác GET/SET. Nếu worker còn cần đọc key, thêm đúng command và namespace thay vì cấp `~*`.

### 15.3. Kiểm tra channel

```redis
ACL DRYRUN svc_catalog_pub PUBLISH events:catalog:changed "lab-event"
ACL DRYRUN svc_catalog_pub PUBLISH events:payments:paid "lab-event"
ACL DRYRUN svc_catalog_sub SUBSCRIBE events:catalog:changed
ACL DRYRUN svc_catalog_sub PUBLISH events:catalog:changed "lab-event"
```

Kỳ vọng publisher không gửi được channel payments, subscriber không tự publish. Các thử nghiệm `PSUBSCRIBE` cần kiểm tra literal pattern được phép, như đã nêu ở phần channel ACL.

### 15.4. Pub/Sub không tạo tính bền vững

Ngay cả khi ACL đúng, Pub/Sub vẫn là truyền thông điệp không có backlog/ACK/replay theo nghĩa queue bền. Đối với event bắt buộc xử lý, cần Streams/broker/transactional outbox và điều kiện độ bền phù hợp, đồng thời cấp ACL riêng cho luồng dữ liệu ấy.

## 16. Phân quyền admin và observability tách khỏi ứng dụng

Có ít nhất ba vai trò vận hành:

| Vai trò | Nhiệm vụ | Quyền nên có |
| --- | --- | --- |
| **Service runtime** | GET/SET/XADD/ZADD theo business | Key prefix và command đúng nhu cầu |
| **Metrics collector** | INFO/CLIENT INFO ở mức cần thiết | Read-only observability theo lệnh, không sửa key/config |
| **Redis operator** | Quản lý ACL, backup, failover, settings | Tài khoản quản trị riêng, network hạn chế, audit |
| **Break-glass** | Khôi phục khi admin/auth lỗi | Credential độc lập, bảo vệ nghiêm ngặt, quy trình hai người khi cần |

### 16.1. Tài khoản metrics không cần quyền sửa key

Ví dụ ý tưởng:

```redis
ACL SETUSER svc_redis_metrics reset on >LAB_ONLY_METRICS_RANDOM_SECRET resetchannels +ping +info
```

`INFO` có thể tiết lộ metadata/hạ tầng, nên chỉ cấp cho collector được tin cậy. Một số exporter cần thêm `CLIENT LIST`, `CONFIG GET`, `CLUSTER INFO` hoặc `SLOWLOG`; **không cấp rộng mặc định**. Liệt kê chính xác lệnh exporter thực sự gọi, kiểm tra theo phiên bản và policy.

### 16.2. Admin không dùng cùng user với API

Một tài khoản app mà có quyền `+acl`, `+config`, `+flushall`, `+replicaof` hoặc `+cluster` quản trị có thể biến một lỗi lập trình thành sự cố toàn Redis.

Dùng danh tính riêng cho thao tác quản trị, audit và giới hạn truy cập mạng. Với mỗi quyền nhạy cảm, cần biết ai yêu cầu, phạm vi, thời điểm, phê duyệt và cách rollback.

### 16.3. Không biến test user thành admin tạm

Khi gặp `NOPERM`, đừng làm:

```text
ACL SETUSER svc_catalog_reader +@all ~*
```

để “tìm hiểu lỗi”. Thay vào đó:
1. Xác định command/key/channel bị từ chối.
2. Kiểm tra có nằm trong chức năng hợp pháp của service không.
3. Nếu hợp pháp, đề xuất rule tối thiểu tương ứng.
4. Thử `ACL DRYRUN` và integration tests.
5. Áp dụng qua config/IaC có review.

## 17. ACL GETUSER, ACL LIST, ACL USERS và WHOAMI

Các lệnh kiểm tra thường gặp:

```redis
ACL USERS
ACL GETUSER svc_catalog_reader
ACL LIST
ACL WHOAMI
```

### 17.1. ACL USERS

Liệt kê tên users. Nó **không tự cho biết** mỗi user đang có quyền nào hoặc credential nào đang được dùng.

### 17.2. ACL GETUSER

Trả thông tin rule set của một user: trạng thái, password hashes, command permissions, key patterns và channel patterns.

**Không xuất nguyên văn ra dashboard công khai** vì kết quả có thể tiết lộ cấu trúc bảo mật, tên user, key namespace hoặc thông tin hash mật khẩu; hash không phải plaintext nhưng vẫn là metadata cần kiểm soát.

### 17.3. ACL LIST

Liệt kê các user ACL ở dạng rule. Dùng khi audit số lượng user, quyền broad như `+@all`/`~*`/`&*`, user `nopass` hoặc trạng thái `off`.

Một bản audit có thể chỉ lưu:
- Tên/role hoặc ID đã được bảo vệ.
- Có `nopass` hay không.
- Có `+@all` hay không.
- Số command/pattern được phép.
- Ngày review và owner.

Không cần ghi tất cả key patterns hoặc password hashes vào log ứng dụng.

### 17.4. ACL WHOAMI

Trả user đang gắn với connection, nếu caller được phép dùng lệnh introspection đó. Dùng hữu ích trong Redis lab để xác minh connection đã AUTH bằng user mong muốn.

Nếu không được phép `ACL WHOAMI`, `NOPERM` không có nghĩa AUTH thất bại; service có thể vẫn hoạt động với `GET` theo contract.

### 17.5. Không trao quyền introspection cho mọi runtime

Một service chỉ GET/SET dữ liệu thường không cần `ACL LIST`/`GETUSER`/`USERS`. Hãy để kiểm tra ACL trong admin/CI pipeline thay vì đưa chi tiết user/permission vào endpoint public.

## 18. ACL DRYRUN: kiểm thử quyền không gây side effect

`ACL DRYRUN username command [arg ...]` (Redis 7.0+) mô phỏng việc user thực hiện command. Đây là một công cụ quan trọng để **kiểm tra cả positive và negative permissions**.

### 18.1. Ma trận quyền ví dụ

```redis
ACL DRYRUN svc_catalog_reader GET cache:catalog:product:1
ACL DRYRUN svc_catalog_reader MGET cache:catalog:product:1 cache:catalog:product:2
ACL DRYRUN svc_catalog_reader GET payment:order:1
ACL DRYRUN svc_catalog_reader SET cache:catalog:product:1 value
ACL DRYRUN svc_catalog_reader CONFIG REWRITE
ACL DRYRUN svc_catalog_writer SET cache:catalog:product:1 value
ACL DRYRUN svc_catalog_writer SET session:web:1 token
ACL DRYRUN svc_catalog_sub SUBSCRIBE events:catalog:changed
```

### 18.2. DRYRUN không phải bài test hiệu năng hoặc nghiệp vụ

`ACL DRYRUN` chỉ xác minh **có được phép hay không**. Nó không:
- Thực thi `GET` để xem key tồn tại.
- Ghi dữ liệu của `SET`.
- Kiểm thử business idempotency.
- Mô phỏng chính xác các side effect của script/module theo mọi đường chạy.
- Chứng minh TLS hoặc secret rotation đã thiết lập đúng.
- Bảo đảm quyền trên các node Redis Cluster khác đều giống nhau.

Sau DRYRUN, vẫn cần positive integration tests qua **client thực** trong môi trường kiểm soát.

### 18.3. Xây test tự động theo contract

Một manifest test (không phải file thêm trong module) có thể được mô tả bằng bảng:

| User | Command | Key/channel | Expected |
| --- | --- | --- | --- |
| `svc_catalog_reader` | GET | `cache:catalog:x` | Allow |
| `svc_catalog_reader` | GET | `session:web:x` | Deny |
| `svc_catalog_reader` | SET | `cache:catalog:x` | Deny |
| `svc_catalog_writer` | SET | `cache:catalog:x` | Allow |
| `svc_catalog_writer` | FLUSHALL | Không cần key | Deny |
| `svc_catalog_pub` | PUBLISH | `events:catalog:changed` | Allow |
| `svc_catalog_pub` | PUBLISH | `events:payments:paid` | Deny |

Khi nâng Redis/Jedis/module version, chạy lại test. Một thay đổi cấu hình ACL hoặc hành vi command có thể làm chức năng hợp pháp bị chặn hoặc khiến quyền vượt phạm vi.

## 19. ACL LOG: phát hiện lỗi xác thực và permission denials

Redis cung cấp:

```redis
ACL LOG
ACL LOG 10
```

Lệnh này giúp điều tra một số sự kiện bị từ chối như authentication failure hoặc command/key/channel không được phép.

### 19.1. ACL LOG dùng để làm gì?

Một entry có thể chứa thông tin như:
- Reason: auth/key/command/channel hoặc nhóm lý do liên quan.
- User hoặc đối tượng xác thực.
- Command liên quan.
- Client address và tên client.
- Thời điểm/đếm số lần lặp.

Tập field cụ thể phụ thuộc phiên bản Redis. ACL LOG là **bộ đệm kiểm toán trong Redis**, không phải giải pháp lưu log bất biến dài hạn.

### 19.2. Không ghi lại secrets và key nhạy cảm

Metadata log có thể chứa địa chỉ client, tên user, command/key/channel. Không đưa nguyên output ACL LOG vào ticket công khai, file log ứng dụng chung hoặc hệ thống metrics có label theo key.

Nếu cần lưu lịch sử, gửi về hệ thống audit bảo vệ phù hợp, cắt/redact các trường nhạy cảm và giới hạn retention.

### 19.3. Một đợt NOPERM sau deploy cần xử lý thế nào?

Giả sử service mới dùng `svc_catalog_reader` và bị `NOPERM` với command `MGET`:
1. Kiểm tra service thực sự cần `MGET` hay có thể dùng `GET`.
2. Nếu đúng nhu cầu, xem ACL hiện tại và key patterns.
3. Tái hiện bằng `ACL DRYRUN`.
4. Áp dụng allowlist chính xác, có review.
5. Xem lại ACL LOG và application metrics sau rollout.

Đừng ngay lập tức tăng quyền user thành `+@all`.

### 19.4. ACL LOG RESET là thay đổi trạng thái

`ACL LOG RESET` có thể xóa bộ đệm sự kiện. **Không chạy khi đang điều tra incident** hoặc trước khi bằng chứng được thu thập theo quy trình. Collector thường chỉ cần đọc, không cần quyền reset log.

## 20. Các lỗi xác thực/phân quyền và cách nhận diện

| Lỗi | Ý nghĩa thường gặp | Cần kiểm tra |
| --- | --- | --- |
| `NOAUTH Authentication required.` | Connection chưa được xác thực trong cấu hình yêu cầu auth | Client có gửi AUTH/HELLO không, user default được bảo vệ chưa |
| `WRONGPASS invalid username-password pair or user is disabled.` | Sai user/password hoặc user đang `off` | Secret/version, tên user, trạng thái, khoảng thời gian rotation |
| `NOPERM this user has no permissions to run ...` | User xác thực nhưng command bị chặn | Command allowlist, ACL categories |
| `NOPERM ... keys ...` | Command có thể được phép nhưng key không đúng pattern | Key naming, hash tag, ACL key rules |
| `NOPERM ... channels ...` | Pub/Sub channel không được cấp | `&pattern`/`resetchannels` và command |
| `READONLY You can't write ...` | Gửi write nhầm replica hoặc endpoint đã đổi role | Replication/Sentinel/Cluster routing |
| `MISCONF` | Redis ngăn ghi do persistence/config như RDB/AOF | `INFO persistence`, logs, stop-writes-on-bgsave-error |
| `NOREPLICAS` | Primary không có đủ replica khỏe theo policy | Replication link, min-replicas config |
| `CLUSTERDOWN` | Node coi Cluster fail | `CLUSTER INFO`, slot coverage, majority |
| TLS handshake error | Transport/cert/hostname/port không hợp lệ | CA, TLS policy, endpoint, server cert |
| Connection refused/timeout | Network hoặc process chưa sẵn sàng | DNS, firewall, port, Redis health |

### 20.1. AUTH sai khác NOPERM

`WRONGPASS` xảy ra ở bước xác thực. `NOPERM` xảy ra **sau khi đã có danh tính**, khi command/key/channel không được cho phép.

Với Java, nên phân biệt:
- AuthenticationError → credential/config/rotation.
- PermissionError → ACL contract hoặc ứng dụng vượt quyền.
- TransportError → network/TLS.
- RedisCluster/Sentinel error → topology/role.
- Timeout sau lệnh ghi → outcome có thể unknown; không retry không idempotent mù.

### 20.2. “Có password” nhưng vẫn NOAUTH

Một service có secret đúng nhưng:
- Nó gửi password vào sai host/port.
- Nó chưa gửi AUTH trong handshake của connection mới.
- Client chỉ hỗ trợ một tham số, trong khi user đã chuyển sang named ACL.
- Credential đang bị thay giữa quá trình rolling restart.
- Connection tới Sentinel bị nhầm thành Redis data endpoint.

Không kết luận server “quên password” chỉ từ một lỗi.

### 20.3. Không đưa secret vào error log

Đừng log toàn bộ URI `redis://username:password@host` hoặc raw AUTH command khi xử lý exception. Một số client exception chứa endpoint và connection settings; áp dụng secret redaction trước khi đưa vào telemetry.

## 21. Kế hoạch chuyển từ default sang named users

Một migration an toàn phải cho phép **rollout không cắt kết nối ồ ạt** và có cách quay lại khi hệ thống dùng thêm những command chưa biết.

### Giai đoạn 1. Lập bản đồ tất cả client

Liệt kê (qua inventory và quan sát được cấp quyền):
- API/backend Java.
- Batch/worker/cron job.
- Cache warmers và consumer Streams.
- Redis exporters/monitoring.
- Admin automation/backup.
- Replication và Sentinel credentials.
- Redis Cluster nodes/clients.
- Third-party services kết nối trực tiếp.

Với mỗi thành phần ghi:
- Owner.
- Địa chỉ Redis và topology.
- Username hiện tại (`default` hay user khác).
- Tập command và key/channel thực dùng.
- Cách nhận/rotate secret.
- SLO và phương án rollback.

### Giai đoạn 2. Thiết kế các named users

Không tạo một user `app` chung cho tất cả. Tách:
- `svc_catalog_reader`.
- `svc_catalog_writer`.
- `svc_session`.
- `svc_rate_limiter`.
- `svc_redis_metrics`.
- `redis_operator`.
- Tài khoản riêng cho replication/Sentinel nếu topology yêu cầu.

### Giai đoạn 3. Tạo user mới và kiểm tra

Trên môi trường thử nghiệm:
1. Đặt luật ACL bắt đầu từ trạng thái hạn chế.
2. Cấp secret dài/ngẫu nhiên qua secret manager.
3. Kiểm tra `ACL GETUSER` (hạn chế lộ metadata).
4. Chạy positive/negative `ACL DRYRUN`.
5. Dùng Java client thực và test tất cả workflow.
6. Kiểm tra module, multi-key, Lua và Pub/Sub nếu có.
7. Kiểm tra connection mới, reconnect/failover.

### Giai đoạn 4. Rollout ứng dụng

- Triển khai username/secret mới theo từng service.
- Giữ tài khoản cũ trong giai đoạn tương thích đã kiểm soát.
- Theo dõi auth success, `WRONGPASS`, `NOPERM`, latency.
- Xác nhận không còn service mới/đang chạy phụ thuộc `default`.
- Kiểm tra kết nối khi restart/failover, không chỉ connection đang mở.

### Giai đoạn 5. Hạn chế rồi vô hiệu hóa default

Chỉ sau khi các client đã di chuyển:
- Kiểm tra tài khoản admin và break-glass qua **kết nối mới**.
- Kiểm tra Secret Manager/IaC/ACL persistence.
- Có phương án rollback cụ thể.
- Đóng quyền của `default` theo lịch được phê duyệt.
- Kiểm tra/đóng các connection cũ còn authenticated bằng default nếu yêu cầu security.
- Theo dõi NOPERM/WRONGPASS và ảnh hưởng production.

**Không làm ngược:** vô hiệu hóa `default` trước rồi mới hỏi service nào đang dùng nó.

## 22. Luân chuyển password không gây downtime

Redis ACL có thể cho phép **nhiều password hợp lệ cho cùng một user** trong giai đoạn ngắn, nhờ vậy secret rotation có thể theo hình thức overlap.

### 22.1. Quy trình hai password (conceptual)

Giả sử user `svc_catalog_reader` đang dùng secret cũ và cần xoay vòng:

1. Sinh secret mới đủ entropy ở secret manager.
2. Thêm secret mới vào user, **giữ secret cũ tạm thời**.
3. Kiểm tra client có thể AUTH bằng secret mới qua connection mới.
4. Deploy/configure toàn bộ client chuyển sang secret mới.
5. Đợi connection pool cũ được thay thế; kiểm tra mọi service/region.
6. Gỡ secret cũ, chỉ khi xác nhận không còn client cần.
7. Theo dõi `WRONGPASS`, NOPERM và reconnect; có rollback plan.

Cú pháp Redis ACL minh họa **trong Redis CLI lab**:

```redis
ACL SETUSER svc_catalog_reader >LAB_ONLY_NEW_RANDOM_SECRET
ACL SETUSER svc_catalog_reader <LAB_ONLY_OLD_RANDOM_SECRET
```

Chú ý: đây là **hai thời điểm khác nhau** của rotation, không phải hai lệnh cần chạy liền nhau trong hệ thống thật. Dùng placeholder để học rule; đừng sử dụng các secret hiển thị trong tài liệu.

### 22.2. Vì sao không dùng resetpass ngay trong bước đầu?

`resetpass` xóa password cũ, có thể làm các connection mới của những app chưa rollout bị từ chối. Nếu tổ chức không cho phép overlap, phải có quy trình cắt chuyển đồng thời và rollback đặc biệt.

### 22.3. Password rotation không đồng nghĩa revoke session tức thời

Khi gỡ password cũ, Redis có thể vẫn có connection đã xác thực trước đó. Nếu mục tiêu là **thu hồi quyền khẩn cấp** (credential compromise), cần đánh giá việc đóng connection của user liên quan.

Lệnh quản trị `CLIENT KILL USER ...` có thể dùng để ngắt các connection, nhưng đây là thao tác gây gián đoạn và có thể cần re-auth; chỉ thực hiện theo incident runbook đã được phê duyệt.

### 22.4. Xác nhận sau rotation

- Tất cả service có thể kết nối mới bằng credential mới.
- Không còn `WRONGPASS` tăng bất thường.
- User vẫn giữ đúng ACL command/key/channel.
- Các secret cũ đã bị thu hồi trong Redis và kho bí mật.
- Việc đăng nhập/reconnect trong Redis Cluster/Sentinel hoạt động.
- Không có bản sao secret trong log, config dump hoặc repo.

## 23. Thu hồi quyền user: off, DELUSER và connection đang sống

Có nhiều mức độ thu hồi:

| Cơ chế | Tác động | Lưu ý |
| --- | --- | --- |
| Gỡ command permission | User vẫn có thể AUTH nhưng bị `NOPERM` khi gọi command | Có thể ảnh hưởng ngay connection hiện tại |
| `ACL SETUSER name off` | Không cho AUTH mới bằng user đó | Không mặc nhiên đóng mọi connection cũ |
| Gỡ password bằng `<old` | Password cũ không còn dùng cho AUTH mới | Connection cũ có thể vẫn active |
| `ACL DELUSER name` | Xóa named user; có thể ngắt connection của user bị xóa | Không dùng cho user `default` |
| `CLIENT KILL USER name` | Chủ động ngắt connection của user | Có thể gây timeout/unknown write outcome |

### 23.1. Ví dụ sai lầm khi xử lý sự cố

Có nghi ngờ credential `svc_catalog_writer` bị lộ, người vận hành chạy:

```redis
ACL SETUSER svc_catalog_writer off
```

rồi tin rằng không còn connection nào có quyền ghi. Redis có thể giữ các connection đã authenticated trước khi user bị off. Khi cần cách ly khẩn cấp, phải **kiểm tra client hiện tại và cơ chế revoke connection** theo runbook.

### 23.2. Đừng tự xóa user default

`default` là user đặc biệt; Redis không cho xóa nó theo cách xóa ordinary named user. Nếu muốn loại bỏ truy cập không xác thực, cần **cấu hình quyền/trạng thái default** đúng cách, không dùng `ACL DELUSER default` như thao tác chuẩn.

### 23.3. Mọi quyết định revoke ảnh hưởng tới nghiệp vụ

Nếu service có lệnh `INCR`/`XADD` đã gửi nhưng connection bị kill trước khi nhận phản hồi, kết quả có thể **không xác định**. Khi phục hồi:
- Không tự retry lệnh không idempotent.
- Ghi request ID và trạng thái uncertain.
- Đối soát nguồn dữ liệu.
- Khởi tạo connection mới với credential đã được kiểm tra.
- Không dùng tài khoản admin để bypass lỗi ứng dụng.

## 24. Lưu ACL bền vững: redis.conf, aclfile và restart

`ACL SETUSER` thay đổi ACL **đang chạy**. Nếu không đồng bộ nguồn cấu hình, restart có thể trả quyền về cấu hình cũ. Redis OSS có hai mô hình chính:

- Định nghĩa dòng `user name ... rules ...` trong `redis.conf`. `CONFIG REWRITE` có thể lưu cấu hình hiện tại nếu deployment và quyền ghi cho phép.
- Dùng file riêng qua `aclfile /etc/redis/users.acl`. `ACL SAVE` ghi các ACL hiện tại vào file đã cấu hình; `ACL LOAD` nạp lại nội dung file.

Hai phương án không được dùng như hai nguồn user ACL tranh chấp trên cùng server.

### 24.1. Ví dụ dòng cấu hình

```conf
user svc_catalog_reader on >LAB_ONLY_REPLACE_ME ~cache:catalog:* resetchannels +ping +get +mget +exists +ttl
```

Chỉ minh họa cú pháp; **không ghi password production thật vào Git/manifest không bảo vệ**. Một file chứa password hash cũng cần quyền đọc thích hợp.

### 24.2. Không nhầm ACL SAVE với CONFIG REWRITE

```redis
ACL SAVE
ACL LOAD
```

- `ACL SAVE` chỉ lưu khi Redis cấu hình **aclfile**; nếu không có file hoặc không ghi được, lệnh có thể lỗi.
- `CONFIG REWRITE` **không tự gọi ACL SAVE** trong chế độ aclfile.
- `ACL LOAD` có thể thay quyền của nhiều user ngay lập tức; không dùng như thao tác thử vô hại trên production.
- Trên Kubernetes, nguồn cấu hình có thể là ConfigMap/Secret/Helm; sửa bên trong container không chứng minh cấu hình còn sau tái tạo pod.
- Redis Cloud/Redis Software có thể không hỗ trợ các lệnh mutation này, phải quản lý qua control plane.

### 24.3. Kiểm tra bền vững trước rollout

1. Có admin/break-glass user đăng nhập thành công bằng **connection mới**.
2. ACL đúng file/IaC/control plane được quản lý.
3. Replica, Sentinel, Cluster nodes đã có credential phù hợp.
4. Test restart/reconnect trong staging.
5. Có backup config và kế hoạch rollback.
6. Không in password/hash/key nhạy cảm ra log CI.

## 25. Secret management và TLS

Redis có thể tạo password ngẫu nhiên bằng:

```redis
ACL GENPASS 256
```

Kết quả trả về là **secret thật**. Chỉ chạy trong phiên admin bảo vệ và đưa kết quả vào secret store; không chia sẻ qua ticket/chat công khai.

### 25.1. Những rủi ro cần xử lý

| Cách làm | Rủi ro | Thay thế |
| --- | --- | --- |
| Hardcode password Java | Lộ qua source, JAR, build logs | Secret manager/runtime configuration |
| Chia sẻ URI có password | Lộ qua application logs | Tách trường và redaction |
| Gõ `redis-cli -a realpassword` trên shell chung | Process args/shell history | Workflow prompt/secret injection an toàn |
| Dùng shared secret cho mọi service | Blast radius rộng | Named users, secrets riêng |
| Không dùng TLS trên network không tin cậy | Lộ AUTH/payload | TLS với CA và hostname verification |
| Bỏ qua kiểm chứng certificate | Nguy cơ MITM/nhầm endpoint | Truststore đúng |
| Xóa password cũ trước khi rollout xong | `WRONGPASS` hàng loạt | Rotation có overlap, kiểm tra connection mới |

### 25.2. TLS không thay ACL

TLS bảo vệ **đường truyền/identity máy chủ**, ACL kiểm soát **command/key/channel**. Không dùng một lớp để thay thế lớp còn lại.

### 25.3. Environment variable là ví dụ, không phải mô hình bảo mật tuyệt đối

Environment variables có thể lộ qua debug/process introspection ở một số môi trường. Với production, ưu tiên secret store và hạn chế quyền host/container. Không log `REDIS_PASSWORD` hoặc đưa raw Redis URI vào telemetry.

## 26. Java/Jedis: kết nối bằng named user

Ví dụ dưới dùng các API Jedis có `DefaultJedisClientConfig` và constructor `Jedis(host, port, clientConfig)`; xác minh phiên bản dependency trước khi áp dụng. Redis endpoint giả định **đã bật TLS**.

```java
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisClientConfig;

public final class LeastPrivilegeRedisReader {
    private static String required(String key) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing config: " + key);
        }
        return value;
    }

    public static void main(String[] args) {
        String host = required("REDIS_HOST");
        int port = Integer.parseInt(required("REDIS_PORT"));
        String username = required("REDIS_USER");
        String password = required("REDIS_PASSWORD");

        JedisClientConfig config = DefaultJedisClientConfig
            .builder()
            .user(username)
            .password(password)
            .ssl(true)
            .connectionTimeoutMillis(2000)
            .socketTimeoutMillis(2000)
            .build();

        // Production: CA/truststore và xác minh certificate/hostname.
        try (Jedis jedis = new Jedis(host, port, config)) {
            String result = jedis.get("cache:catalog:product:42");
            System.out.println(result == null ? "cache miss" : "cache hit");
        }
    }
}
```

### 26.1. Không gọi AUTH sau mỗi request

Khi được cấu hình username/password, driver thực hiện authentication/handshake trên **connection mới**. Không cần viết raw `AUTH` vào mỗi request HTTP.

### 26.2. TLS API phụ thuộc phiên bản Jedis

Một số bản Jedis mới khuyến nghị `SslOptions` thay `ssl(true)`; mã ở đây minh họa API phổ biến. Sử dụng truststore/CA phù hợp, **không tắt hostname/certificate verification** để chữa lỗi TLS.

### 26.3. Lệnh khởi tạo connection cũng có ACL requirements

Driver có thể dùng `HELLO`, `PING`, `CLIENT SETNAME`/`CLIENT SETINFO` theo version và cấu hình. Nếu connection startup bị `NOPERM`, xem command thật sự cần rồi cấp subcommand hẹp như `+client|setname` khi thích hợp; không mở `+@all`.

### 26.4. Không tự nâng quyền khi lỗi

Khi nhận `WRONGPASS` hoặc `NOPERM`:
- Fail closed và kích hoạt runbook.
- Không fallback sang `default` admin.
- Không log credential hoặc URI có secret.
- Không retry `INCR`/`XADD` không idempotent sau timeout mà không đối soát.

## 27. Transaction, Lua, Functions và module commands

### 27.1. MULTI/EXEC vẫn phải kiểm tra quyền

```redis
MULTI
SET cache:catalog:product:42 "value"
EXPIRE cache:catalog:product:42 600
EXEC
```

User thực hiện transaction có thể cần `+multi +exec +discard` cùng `+set +expire` và key pattern phù hợp. `MULTI` không làm command bên trong vượt ACL được.

### 27.2. EVAL và script cần review

Không cấp `+eval`/`+evalsha` cho service chỉ GET cache nếu không có nhu cầu. Với Lua:
- Xác định command script thực hiện.
- Kiểm tra key truyền từ `KEYS`/`ARGV`.
- Áp chính sách Redis ACL theo server version.
- Kiểm tra trường hợp denied bằng test.
- Giới hạn CPU/runtime để tránh script blocking và DoS.

### 27.3. Functions và module là quyền triển khai code

`FUNCTION LOAD`, `MODULE LOAD`, `CONFIG SET` và những command điều khiển server chỉ dành cho tài khoản vận hành. Nếu app chỉ cần `FCALL`/`FCALL_RO` hoặc một lệnh Redis Search/JSON, cho phép đúng command và key/data contract; không dùng `+@all` để tránh NOPERM.

### 27.4. Key pattern không cô lập field của một Hash chung

Một Hash `tenant:all:profiles` chứa field của nhiều tenant không được cách ly theo từng field chỉ bằng ACL pattern của key. Phải thiết kế key model, tenant separation và access control ở tầng phù hợp.

## 28. Replication, Sentinel và Cluster có credential riêng

### 28.1. Replica → primary

Redis replica đăng nhập primary để thực hiện đồng bộ. Cấu hình có thể dùng `masteruser`/`masterauth` cùng user chuyên biệt được cấp những command cần cho replication, ví dụ `+psync +replconf +ping` trên bản Redis phù hợp. Không dùng credential catalog service cho replication.

### 28.2. Sentinel → Redis data nodes

Sentinel có thể cấu hình:

```conf
sentinel auth-user mymaster sentinel-redis-user
sentinel auth-pass mymaster LAB_ONLY_SENTINEL_SECRET
```

Đây là credential để Sentinel giám sát/điều phối Redis nodes, **khác với** credential client dùng để hỏi Sentinel và credential app dùng khi kết nối data Redis. Driver và Sentinel phải được cấu hình đúng ở từng đầu.

### 28.3. Bảo vệ channel nội bộ Sentinel

Sentinel dùng channel:

```text
__sentinel__:hello
```

để trao đổi thông tin discovery/topology. User ứng dụng **không được publish hoặc subscribe** channel này; quyền rộng có thể cho phép forged Sentinel messages và rủi ro redirect/gián đoạn.

Một user Sentinel được cấp channel hẹp:

```text
resetchannels &__sentinel__:hello
```

Danh sách command cho user Sentinel có thể gồm `+ping`, `+info`, `+role`, `+multi`, `+exec`, `+subscribe`, `+publish` và một số subcommand `CLIENT`/`CONFIG`/`SCRIPT`/`REPLICAOF` cần thiết. Lấy đúng danh sách từ Redis Sentinel docs theo phiên bản; không trao `+@all`.

### 28.4. Java → Sentinel và Java → Redis là hai đường auth

Một Java Sentinel-aware client có thể cần username/password/TLS **cho Sentinel endpoints** và bộ riêng **cho Redis data nodes**. Không trộn 2 loại endpoint hoặc mặc định user app cũng có quyền admin Sentinel.

### 28.5. Redis Cluster phải đồng bộ ACL trên từng node

Nếu user chỉ tồn tại trên primary A, sau `MOVED`/reshard/failover client có thể kết nối primary B rồi nhận `WRONGPASS` hoặc `NOPERM`.

- Cấp cùng username/secret/rules phù hợp trên mọi node có thể nhận connection.
- Kiểm thử primary/replica và reconnect/reshard.
- Theo dõi ACL drift khi rolling update.
- Bảo vệ cluster bus/network riêng: client ACL không thay node-to-node security.

## 29. Managed Redis: RBAC và control plane

Redis Cloud/Redis Software có thể không cho chạy `ACL SETUSER`, `ACL SAVE`, `ACL LOAD` hay `ACL LOG` như Redis OSS. Việc tạo users/roles phải qua console/API quản lý của nhà cung cấp; một số permissions cho transaction/module khác biệt.

Cách làm đúng:
1. Xác định sản phẩm/server version thực tế.
2. Đọc API/RBAC chính thức.
3. Tạo user theo control plane được hỗ trợ.
4. Chỉ cấp đúng command/key/channel nếu tính năng cho phép.
5. Kiểm tra permission bằng client Java thật.
6. Không sử dụng credential super-admin cho app chỉ vì lệnh ACL trực tiếp bị chặn.

## 30. Lab tổng hợp — kiểm thử AUTH và quyền tối thiểu

Chỉ thực hành trên **Redis OSS 7+ lab độc lập**, có tài khoản quản trị tách biệt và không chứa dữ liệu thật. Không thay `default` trên môi trường dùng chung.

### 30.1. Quan sát cấu hình hiện tại

Từ kết nối administrator:

```redis
ACL USERS
ACL GETUSER default
ACL CAT read
ACL CAT write
```

Ghi nhận user `default` là `on/off`, có `nopass` hay không, có `+@all`/`~*`/`&*` hay không. Không chụp màn hình làm lộ password hashes hoặc key patterns nhạy cảm.

### 30.2. Tạo một user lab chỉ đọc

```redis
ACL SETUSER svc_acl_lab reset on >LAB_ONLY_READER_SECRET ~demo:acl:catalog:* resetchannels +ping +get +mget +exists +ttl
```

Password là placeholder dùng trong lab; tuyệt đối không dùng nguyên chuỗi đó để bảo vệ dữ liệu thực.

### 30.3. Positive và negative tests không side effect

```redis
ACL DRYRUN svc_acl_lab GET demo:acl:catalog:42
ACL DRYRUN svc_acl_lab MGET demo:acl:catalog:42 demo:acl:catalog:43
ACL DRYRUN svc_acl_lab GET demo:acl:session:42
ACL DRYRUN svc_acl_lab SET demo:acl:catalog:42 wrong
ACL DRYRUN svc_acl_lab FLUSHALL
ACL DRYRUN svc_acl_lab CONFIG SET maxmemory 1048576
```

Hai câu đầu được phép; bốn câu sau phải bị từ chối theo contract. `ACL DRYRUN` **không thực thi** `SET`, `FLUSHALL` hoặc `CONFIG SET`.

### 30.4. Kiểm tra bằng kết nối khác

Admin tạo key thử với TTL:

```redis
SET demo:acl:catalog:42 "lab-value" EX 120
```

Client lab mới:

```redis
AUTH svc_acl_lab LAB_ONLY_READER_SECRET
GET demo:acl:catalog:42
```

Nếu key hết hạn giữa hai lệnh, `GET` có thể trả nil; **cache miss khác NOPERM**. Không test bằng key chứa session/token production.

### 30.5. Đọc ACL LOG và dọn đúng phạm vi

Admin có thể xem:

```redis
ACL LOG 10
```

Khi dọn, chỉ xử lý **key demo và user lab do mình tạo**. Không chạy `FLUSHALL`/`FLUSHDB`, không thử `ACL DELUSER default`, không đổi ACL user của nhóm khác.

## 31. Case study — ba Java services dùng chung Redis

Một Redis phục vụ:
- **Catalog API:** cache `cache:catalog:*`.
- **Identity API:** session `session:web:*`.
- **Order Worker:** Stream `jobs:order:*`.
- **Metrics:** quan sát Redis health.

### 31.1. Thiết kế sai

Tất cả dùng `default` với password chung và `+@all ~* &*`. Credential catalog bị lộ sẽ có khả năng đọc session, xóa Stream hoặc thay đổi cấu hình Redis.

### 31.2. Phân quyền theo contract

| Thành phần | User | Phạm vi | Command dự kiến |
| --- | --- | --- | --- |
| Catalog | `svc_catalog` | `cache:catalog:*` | `GET`, `MGET`, `SET`, `DEL`, `EXPIRE` |
| Identity | `svc_identity` | `session:web:*` | `GET`, `SET`, `DEL`, `EXPIRE` |
| Order Worker | `svc_order_worker` | `jobs:order:*` | `XADD`, `XREADGROUP`, `XACK`, `XGROUP` và `XPENDING` nếu flow cần |
| Metrics | `svc_metrics` | Không cần key nếu chỉ INFO | `PING`, `INFO` và lệnh exporter thực sự dùng |
| Operator | `redis_operator` | Theo quyền quản trị | Chỉ qua endpoint/admin workflow |

Danh sách là **đề xuất ban đầu** phải kiểm chứng qua code. `XREADGROUP`/`XACK` tác động trạng thái consumer group, không coi chúng là các lệnh GET thông thường.

### 31.3. Kiểm thử bắt buộc

- Catalog không đọc `session:web:*`.
- Identity không xóa `jobs:order:*`.
- Worker không sửa ACL/config.
- Metrics không ghi dữ liệu.
- Không service nào publish `__sentinel__:hello`.
- Thu hồi catalog user không làm identity mất quyền.
- Restart/failover không đưa server về `default nopass +@all` không mong muốn.
- Redis Cluster chuyển slot mà không gây drift user/secret.

## 32. Runbook — WRONGPASS/NOAUTH sau deploy

1. Thu service name, Redis endpoint/node ID, timestamp, Redis/Jedis version và cấu hình TLS; **không thu plaintext password** vào ticket.
2. Phân biệt `NOAUTH` (connection chưa auth), `WRONGPASS` (credential sai/user off) và TLS handshake error.
3. Kiểm tra mapping secret version và username trong deployment.
4. Kiểm tra Redis ACL user `on/off` trong phiên admin riêng.
5. Kiểm tra service có gửi username không, hay vẫn chỉ gửi password vào `default`.
6. Thử **connection mới**, không chỉ pool đã authenticated trước rotation.
7. Với Sentinel, xác minh cả thông tin auth tới Sentinel và Redis data node.
8. Với Cluster, kiểm tra ACL/secret trên node được redirect.
9. Nếu là rollout dở, khôi phục secret mapping an toàn, không dùng user admin làm fallback.
10. Theo dõi tỷ lệ lỗi auth sau khi sửa và đối soát những request ghi timeout có kết quả chưa xác định.

## 33. Runbook — NOPERM sau deploy

1. Xác định user, command, key namespace/channel, Redis node. Redact dữ liệu nhạy cảm.
2. Đọc `ACL GETUSER` và `ACL LOG` từ admin endpoint bảo vệ.
3. Dùng `ACL DRYRUN username command args` trong Redis 7+ để tái hiện.
4. Nếu code dùng command ngoài contract, **sửa code**, không tăng quyền.
5. Nếu chức năng hợp lệ nhưng thiếu lệnh, bổ sung đúng allowlist qua review/IaC.
6. Nếu key nằm ngoài namespace, kiểm tra key naming, hash tag hoặc service phân quyền sai.
7. Nếu là Cluster, đối chiếu rule trên mọi primary/replica liên quan.
8. Kiểm tra cả positive và negative tests sau khi sửa.
9. Không cấp `+@all`, `~*` hoặc `&*` cho app chỉ vì cần xử lý nhanh.
10. Lưu audit về lý do thay đổi quyền và thời hạn review.

## 34. Runbook — credential có khả năng bị lộ

Một password bị lộ có thể đã được dùng để **đọc** dữ liệu, không chỉ tạo login failures.

### 34.1. Khoanh vùng

- Xác định user, thời gian, nguồn sử dụng và phạm vi ACL.
- Tìm hiểu user có quyền `+@all`, `~*`, `&*` hay không.
- Bảo vệ `ACL LOG`, application logs và audit logs theo chính sách.
- Xác định data type/namespace có dữ liệu cá nhân hoặc nghiệp vụ.

### 34.2. Cắt truy cập tiếp diễn

- Thu hồi secret cũ và cấp secret mới qua secret store.
- Vô hiệu hóa user và ngắt authenticated connections nếu incident policy yêu cầu; thao tác có thể gián đoạn request.
- Hạn chế network sources không được phép.
- Kiểm tra các named users khác có dùng shared secret tương tự không.
- Không chỉ `ACL SETUSER user off` rồi mặc định mọi connection cũ đã biến mất.

### 34.3. Kiểm tra integrity và khôi phục

Nếu user có quyền ghi/xóa, đối soát key/state từ nguồn sự thật và backup/AOF/RDB thích hợp. Nếu user đọc được token/session, cân nhắc revoke/rotate token theo chính sách. Việc xoay password Redis **không thu hồi dữ liệu đã bị đọc**.

### 34.4. Sau incident

- Rà soát quyền `default`.
- Giảm blast radius bằng user riêng/command allowlist.
- Cứng hóa TLS/secret storage.
- Test ACL trên mọi Cluster/Sentinel node.
- Bổ sung kiểm thử negative, metrics và cảnh báo.
- Đối soát request outcome không chắc chắn nếu connection bị ngắt sau write.

## 35. Anti-patterns cần tránh

| Anti-pattern | Hậu quả | Thay thế |
| --- | --- | --- |
| Mọi service dùng `default` | Một secret lộ ảnh hưởng nhiều dịch vụ | Named users riêng |
| `default on nopass ~* &* +@all` trên network rộng | Truy cập không cần AUTH với quyền lớn | Network isolation, auth, ACL |
| Chỉ dùng `requirepass` để phân quyền | Password chung, quyền không tách | ACL command/key/channel |
| Cấp `+@all -@dangerous` | Nhiều command/module vẫn được phép | Allowlist cụ thể |
| Cấp `~*` cho service cache | Có thể đọc session/payment | Prefix pattern cụ thể |
| Cấp `&*` cho service không Pub/Sub | Quyền channel ngoài nhu cầu | `resetchannels` |
| Cho app publish `__sentinel__:hello` | Rủi ro topology spoofing | Channel riêng cho Sentinel |
| Tưởng ACL SETUSER replace mọi rule | Quyền cộng dồn | Reset/review có kế hoạch |
| Vô hiệu hóa default quá sớm | Lockout/reconnect failure | Migration từng giai đoạn |
| Xoay password bằng resetpass ngay | App cũ mất kết nối | Overlap + rollout |
| Không ngắt connection compromised | Connection cũ có thể còn hoạt động | Incident revoke có kiểm soát |
| Đưa password vào Git/URI logs | Lộ credential | Secret manager/redaction |
| Tắt TLS hostname validation | MITM/nhầm endpoint | CA/truststore đúng |
| Tự fallback admin khi NOPERM | Privilege escalation | Fail closed |
| Chỉ đặt ACL trên một Cluster node | WRONGPASS sau MOVED | Đồng bộ ACL per-node |
| Coi ACL LOG là audit bất biến | Mất log sau buffer overwrite | Centralized protected audit |
| Hash chung chứa nhiều tenant | Không cô lập field bằng key pattern | Data model phù hợp |
| Chạy FLUSHALL để kiểm tra denied | Rủi ro mất dữ liệu | `ACL DRYRUN` |
| Không lưu ACL sau thay đổi | Restart phục hồi quyền sai | aclfile/redis.conf/IaC |

## 36. Checklist production về AUTH và quyền tối thiểu

1. Xác định Redis OSS/Cloud/Software và server version.
2. Bảo vệ network Redis bằng private access/firewall.
3. Bật TLS khi cần, xác minh certificate và hostname.
4. Mỗi service/role có named user riêng.
5. Review `default`: `nopass`, `on/off`, `+@all`, `~*`, `&*`.
6. Không dùng `nopass` cho runtime production ngoài ngoại lệ phê duyệt.
7. Tránh `+@all` cho application users.
8. Key patterns không rộng hơn namespace cần thiết.
9. Tách read-only và writer user khi phù hợp.
10. Dùng `resetchannels` cho user không dùng Pub/Sub.
11. Không cấp channel `__sentinel__:hello` cho application.
12. Metrics/admin/replication/Sentinel dùng danh tính riêng.
13. Dùng secret manager, không hardcode/log secret.
14. Password đủ entropy và có rotation plan.
15. Biết cách ngắt connection cũ khi credential bị thu hồi khẩn cấp.
16. Có admin/break-glass và xác minh bằng connection mới.
17. ACL được lưu bền đúng redis.conf/aclfile/managed control plane.
18. Đồng bộ ACL các node Redis Cluster.
19. Kiểm thử reconnect/reshard/failover với named users.
20. Kiểm tra quyền transactions, Lua/Functions và module commands.
21. Tự động chạy positive/negative `ACL DRYRUN` tests nếu Redis hỗ trợ.
22. Giám sát `NOAUTH`/`WRONGPASS`/`NOPERM` và phân biệt `READONLY`.
23. Bảo vệ ACL LOG và audit logs khỏi lộ metadata.
24. Không tự fallback superuser khi thiếu quyền.
25. Có runbook credential compromise, rollback và đối soát write timeout.
26. Review user permission khi thêm Redis command/module.
27. Không giữ quyền debug tạm thời sau incident.
28. Không tự thay đổi user `default` trên production khi chưa có kế hoạch.
29. Có test quyền riêng cho Sentinel/replica/Cluster.
30. Có owner và kỳ review định kỳ cho từng user/ACL rule.

## 37. Câu hỏi tự đánh giá

1. `AUTH` và ACL khác nhau ở điểm nào?
2. `AUTH password` dùng username mặc định nào?
3. `default on nopass ~* &* +@all` rủi ro gì?
4. `requirepass` có thay thế named users không?
5. Vì sao TLS và ACL đều cần thiết?
6. `on/off`, `nopass`, `resetpass` khác nhau thế nào?
7. Vì sao nhiều lệnh `ACL SETUSER` có thể làm quyền tích lũy?
8. `reset` có ý nghĩa gì khi xây mới contract?
9. `+get` có đủ để đọc mọi key không?
10. `~cache:catalog:*` giới hạn điều gì?
11. Redis 7+ hỗ trợ gì qua `%R~` và `%W~`?
12. Vì sao `+@all -@dangerous` vẫn rộng?
13. Redis module commands có luôn thuộc `+@read` không?
14. `resetchannels` khác `&events:*` thế nào?
15. `PSUBSCRIBE` có lưu ý gì về pattern?
16. Dùng `ACL DRYRUN` kiểm tra DENY `FLUSHALL` ra sao?
17. `WRONGPASS` khác `NOPERM` ở bước nào?
18. Vì sao không tắt `default` trước khi di chuyển client?
19. Password rotation dùng giai đoạn hai password để làm gì?
20. `ACL SETUSER user off` có ngắt mọi connection cũ ngay không?
21. `ACL SAVE` khác `CONFIG REWRITE` thế nào khi dùng aclfile?
22. Cách Java/Jedis cấu hình username/password thay AUTH mỗi request?
23. Vì sao Redis Cluster cần đồng bộ ACL trên mọi node?
24. Sentinel dùng channel nội bộ nào và vì sao phải hạn chế?
25. Managed Redis có bắt buộc hỗ trợ `ACL SETUSER` không?
26. Vì sao key prefix không bảo vệ field trong một Hash chung?
27. Khi user writer bị lộ, ngoài rotation còn phải làm gì?
28. Nếu Redis trả `READONLY`, có cần cấp thêm `+set` không?
29. Vì sao đánh giá Lua/Functions khác GET/SET?
30. Làm sao xác minh least privilege tiếp tục đúng sau restart/failover?

## 38. Tài liệu tham khảo chính thức

- Redis — [AUTH](https://redis.io/docs/latest/commands/auth/): password-only và named authentication.
- Redis — [Redis ACL](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/): default user, quyền lệnh/key/channel, bảo mật tài khoản và aclfile.
- Redis — [ACL SETUSER](https://redis.io/docs/latest/commands/acl-setuser/): semantics của rule, reset, passwords.
- Redis — [ACL GETUSER](https://redis.io/docs/latest/commands/acl-getuser/), [ACL WHOAMI](https://redis.io/docs/latest/commands/acl-whoami/), [ACL USERS](https://redis.io/docs/latest/commands/acl-users/): introspection.
- Redis — [ACL CAT](https://redis.io/docs/latest/commands/acl-cat/): command categories.
- Redis — [ACL DRYRUN](https://redis.io/docs/latest/commands/acl-dryrun/): mô phỏng quyền không thực thi lệnh.
- Redis — [ACL LOG](https://redis.io/docs/latest/commands/acl-log/): denied commands và authentication failures.
- Redis — [ACL SAVE](https://redis.io/docs/latest/commands/acl-save/), [ACL LOAD](https://redis.io/docs/latest/commands/acl-load/): quản lý external ACL file.
- Redis — [ACL GENPASS](https://redis.io/docs/latest/commands/acl-genpass/): sinh secret ngẫu nhiên.
- Redis — [Redis security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/): network, TLS và ACL.
- Redis — [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): auth và `__sentinel__:hello`.
- Redis — [Jedis connect](https://redis.io/docs/latest/develop/clients/jedis/connect/): username/password/TLS Java.
- Redis — [Redis Cloud RBAC](https://redis.io/docs/latest/operate/rc/security/access-control/data-access-control/role-based-access-control/): quyền qua control plane managed service.

**Kết luận:** `AUTH` xác thực danh tính connection; **Redis ACL** xác định danh tính đó được chạy lệnh gì và chạm tới key hoặc Pub/Sub channel nào. User `default` với `nopass ~* &* +@all` tương thích lịch sử nhưng quá rộng cho ứng dụng production. Redis/Java nên dùng **named users riêng, allowlist command, key/channel patterns rõ ràng, TLS, secret manager và rotation có kiểm chứng**. Khi migration hoặc incident, phải bảo vệ admin/break-glass, xử lý connection cũ, lưu bền ACL, kiểm tra credential của Sentinel/replica/Cluster và đối soát dữ liệu khi cần. Least privilege là **hợp đồng được kiểm thử và duy trì liên tục**, không phải chỉ đặt một password chung.


