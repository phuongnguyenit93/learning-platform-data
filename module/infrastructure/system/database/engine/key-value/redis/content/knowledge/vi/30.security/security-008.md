# ACL LOG, nhật ký bảo mật và xử lý từ chối truy cập trong Redis

Một ứng dụng Java đang hoạt động bình thường bỗng báo `NOPERM` sau khi đổi tài khoản Redis. Một worker dùng Redis Streams không thể `XREADGROUP` dù `PING` vẫn thành công. Một dịch vụ khác gặp `WRONGPASS` ngay sau khi secret được rotate. Đội vận hành cần trả lời nhanh: **kết nối đã xác thực chưa, quyền bị từ chối ở lệnh nào, ở key nào, hay ở Pub/Sub channel nào?** Nếu chỉ tăng quyền thành `+@all ~*` để “chạy lại cho được”, chúng ta có thể biến sự cố cấu hình thành lỗ hổng bảo mật.

Redis 6+ cung cấp **Access Control Lists (ACL)** cho từng user. Trong Redis Open Source, lệnh **`ACL LOG`** cho phép người quản trị xem các sự kiện bảo mật gần đây do xác thực hoặc kiểm tra quyền ACL thất bại. Bài học này trình bày cách đọc từng trường của ACL LOG, phân loại từ chối, đối chiếu với lỗi ở Java, thu thập nhật ký an toàn và sửa quyền theo **nguyên tắc đặc quyền tối thiểu**.

Đây là bài thuộc chương **Bảo mật** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Những ví dụ áp dụng cho Redis dùng làm cache, session, counter, Stream, replication và Redis Cluster/Sentinel trong kiến trúc Java. Nội dung tập trung vào **giám sát và xử lý quyền truy cập**, không phải hướng dẫn quét Redis của bên thứ ba.

**Nguyên tắc chính:** `ACL LOG` là **bộ đệm sự kiện từ chối gần đây trong bộ nhớ Redis**, không phải nhật ký kiểm toán bất biến, không ghi mọi thao tác thành công, và **không thay thế** server logs, ứng dụng, mạng, SIEM, backup hay chính sách bảo mật.

## 1. ACL LOG giải quyết vấn đề nào?

Redis ACL dùng các quy tắc để quyết định user nào có thể thực hiện command nào và tác động tới key hay channel nào. Khi một thao tác không được phép, client thường nhận một lỗi rõ ràng; Redis cũng có thể thêm một sự kiện vào ACL LOG để người vận hành phân tích.

```mermaid
flowchart TD
    A["Java / redis-cli gửi command"] --> B{"Kết nối có xác thực?"}
    B -->|"Sai AUTH/HELLO"| C["WRONGPASS / auth failure"]
    B -->|"Hợp lệ"| D{"Command được ACL cho phép?"}
    D -->|"Không"| E["NOPERM: command"]
    D -->|"Có"| F{"Key hoặc channel hợp lệ?"}
    F -->|"Không"| G["NOPERM: key / channel"]
    F -->|"Có"| H["Lệnh tới bước thực thi"]
    C --> L["ACL LOG: reason=auth"]
    E --> M["ACL LOG: reason=command"]
    G --> N["ACL LOG: reason=key/channel"]
```

Sơ đồ chỉ minh họa các điểm kiểm tra ACL. Thứ tự và thông điệp cụ thể có thể khác theo command, Redis version và ngữ cảnh (MULTI, Lua, module); **không dùng sơ đồ để suy rằng mọi lỗi Redis đều đi vào ACL LOG**.

| Câu hỏi vận hành | Nơi tìm bằng chứng |
| --- | --- |
| Sai username/password? | Reply `WRONGPASS`, sự kiện `reason=auth` |
| User thiếu quyền chạy lệnh? | `NOPERM`, `reason=command`, `ACL GETUSER` |
| User được chạy GET nhưng không được đọc key này? | `reason=key`, key pattern và read/write permission |
| Worker không được SUBSCRIBE một channel? | `reason=channel`, ACL Pub/Sub patterns |
| Client không tới được Redis? | DNS/TCP/firewall/TLS/server logs; **có thể không xuất hiện trong ACL LOG** |
| Script được phép nhưng báo lỗi dữ liệu? | Command error/ứng dụng; **không nhất thiết là ACL denial** |
| Ai đã đọc dữ liệu thành công ngày hôm qua? | **Không thể chứng minh chỉ bằng ACL LOG** |

## 2. Cú pháp, phiên bản và phạm vi quyền quản trị

Lệnh Redis Open Source:

```redis
ACL LOG
ACL LOG 20
ACL LOG RESET
```

- `ACL LOG` không đối số trả tối đa **10 mục gần nhất**.
- `ACL LOG 20` lấy tối đa **20 mục**, mới nhất trước.
- `ACL LOG RESET` **xóa các mục hiện có khỏi ACL log**. Đây là thao tác **thay đổi bằng chứng**, không phải lệnh xem trạng thái.
- Độ phức tạp đọc là **O(N)** với N là số mục được trả; không cần lấy hàng nghìn mục không giới hạn mỗi giây.

`ACL LOG` có từ **Redis Open Source 6.0.0**. Một số thông tin như `entry-id` và timestamps được bổ sung từ **Redis 7.2**; bài lab chọn Redis 7.4 để có thể quan sát các trường đó.

**Phân biệt Redis OSS với dịch vụ managed:** tài liệu Redis về compatibility cho biết `ACL LOG` **không được hỗ trợ trực tiếp** trong Redis Software và Redis Cloud tại phạm vi sản phẩm được liệt kê. Với Amazon ElastiCache, MemoryDB hoặc dịch vụ Redis-compatible khác, khả năng hỗ trợ/phân quyền và cơ chế audit cần xem **tài liệu sản phẩm/engine version thực tế**, không suy từ tên “Redis”. Nếu lệnh không có, phải dùng công cụ nhật ký/audit do dịch vụ đó cung cấp; **không tìm cách bypass giới hạn quản trị**.

### Ai được gọi ACL LOG?

Lệnh thuộc nhóm quản trị và nhạy cảm (`@admin`, `@slow`, `@dangerous` trong Redis OSS). **Không cấp `+acl` hoặc `+@admin` cho mọi service Java** chỉ để ứng dụng tự xem nhật ký. Dùng tài khoản vận hành/collector có phê duyệt, giới hạn network và audit riêng.

## 3. Bốn loại reason: auth, command, key và channel

Trường `reason` thường nhận một trong bốn giá trị:

| `reason` | Điều Redis từ chối | Tình huống điển hình | Hướng xử lý |
| --- | --- | --- | --- |
| `auth` | Xác thực bằng `AUTH`/`HELLO` thất bại | Password vừa rotate, username sai | Kiểm tra secret, user và auth mechanism |
| `command` | User không được chạy command | Cache reader gọi `SET`, worker gọi `XGROUP` chưa được phép | Xem command và quyền được cấp |
| `key` | User được chạy command nhưng không được chạm tới key theo ACL | `GET private:session:1` ngoài prefix cho phép | Kiểm tra pattern, phạm vi tenant, R/W ACL |
| `channel` | User không được dùng Pub/Sub channel | `SUBSCRIBE private:alerts` ngoài allowlist | Kiểm tra channel patterns và quyền subscribe |

**Không đồng nhất mọi `NOPERM` với lỗi password.** Nếu đã tới bước kiểm tra command/key/channel, kết nối đã có identity nhưng **quyền hiệu lực không phù hợp**.

### Lấy ví dụ ứng dụng giáo dục

Một service chỉ được đọc cache khóa học:

```text
User: course_cache_reader
Command được phép: PING, GET, MGET
Key được phép: edu:cache:course:*

GET edu:cache:course:42      -> có thể thành công
SET edu:cache:course:42 x    -> command bị từ chối
GET edu:session:user:9       -> key bị từ chối
```

Nếu ứng dụng cần `SET` thật sự vì chiến lược cache-aside, cần thiết kế user/role phù hợp và kiểm thử, **không mở `+@all ~*`** để giải quyết một command cụ thể.

## 4. Cấu trúc một entry ACL LOG

Trên Redis OSS gần đây, một mục có thể chứa những field sau:

| Field | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| `count` | Số sự kiện tương tự được gộp trong một cửa sổ khoảng **60 giây** | Không coi một entry luôn bằng một denial |
| `reason` | `auth`, `command`, `key`, `channel` | Phân loại lỗi |
| `context` | `toplevel`, `multi`, `lua` hoặc `module` | Xác định vị trí lệnh bị từ chối |
| `object` | Command hoặc tài nguyên liên quan từ chối | Khoanh vùng chính sách đang thiếu |
| `username` | User liên quan, kể cả user được cung cấp khi auth sai | Đối chiếu service/account; không coi username luôn đã xác thực |
| `age-seconds` | Tuổi sự kiện so với thời điểm truy vấn | Nhận diện sự kiện mới hay đã cũ |
| `client-info` | Thông tin connection gây sự kiện (ID, address, v.v.) | Điều tra nguồn, có thể chứa dữ liệu nhạy cảm |
| `entry-id` | ID tăng theo tiến trình Redis; có từ 7.2 | Phát hiện mục mới, phát hiện khoảng trống |
| `timestamp-created` | Unix timestamp mili giây khi mục được tạo; từ 7.2 | Dựng timeline |
| `timestamp-last-updated` | Unix timestamp mili giây khi mục được cập nhật; từ 7.2 | Theo dõi gộp sự kiện |

**Output ví dụ minh họa**, không phải kết quả lab đã chạy:

```text
1) "count"                   4
   "reason"                  "key"
   "context"                 "toplevel"
   "object"                  "edu:private:profile:17"
   "username"                "course_cache_reader"
   "age-seconds"             "3.5"
   "client-info"             "id=... addr=10.20.0.5:... cmd=get ..."
   "entry-id"                42
   "timestamp-created"       1730000000000
   "timestamp-last-updated"  1730000040000
```

Giá trị trên là **giả định**, không mô phỏng byte-for-byte định dạng RESP2/RESP3. Khi tích hợp, phải **parse theo field names**, không dựa vào thứ tự dòng hoặc giả định số trường cố định.

### Những chi tiết dễ sai

- `object` có thể là **tên key**, command hoặc thông tin liên quan ngữ cảnh; tránh đưa nguyên văn vào dashboard công khai.
- `username` trong `reason=auth` phản ánh **tên user được thử**, không chứng minh người kết nối là user đó.
- `client-info` có thể cho biết IP/cổng kết nối nhìn từ Redis, vốn có thể là IP NAT/proxy chứ không phải IP cuối của thiết bị.
- `entry-id` chỉ có ý nghĩa theo **vòng đời và identity tiến trình**; sau restart cần nhận diện epoch mới.
- Trên Redis OSS trước 7.2, **không dựa vào `entry-id` hay timestamp fields** vì có thể chưa được xuất.

## 5. Count, nhóm sự kiện và giới hạn lưu trữ

`ACL LOG` không nhất thiết tạo **một entry cho mỗi lệnh bị từ chối**. Redis có thể **gộp các sự kiện tương tự trong khoảng 60 giây**, khi đó `count` của entry tăng lên. Vì vậy hai cảnh báo sau là khác nhau:

```text
5 ACL LOG entries
≠ 5 lần từ chối

Entry A: count=15, reason=command
Entry B: count=3,  reason=auth
=> riêng hai entry đã đại diện cho 18 sự kiện theo định nghĩa gộp.
```

### Vòng đệm ACL LOG trong RAM

Redis giữ ACL LOG trong bộ nhớ và có cấu hình:

```redis
CONFIG GET acllog-max-len
```

Trong Redis OSS, file cấu hình mẫu thường dùng:

```conf
acllog-max-len 128
```

Con số **128 là ví dụ/default phổ biến**, không được coi là số thực tế khi chưa `CONFIG GET`. Khi log vượt kích thước cho phép, **các mục cũ có thể bị loại**. Một đợt auth failure lớn có thể khiến những sự kiện cần điều tra bị đẩy khỏi bộ đệm rất nhanh.

### Không phải log bền vững

| Hành động/tình huống | Hệ quả |
| --- | --- |
| Redis process restart | ACL LOG in-memory không phải nhật ký bền vững để tin cậy sau restart |
| `ACL LOG RESET` | Xóa những entry hiện có |
| Quá `acllog-max-len` | Entry cũ có thể bị đẩy ra |
| Collector tạm offline | Có thể bỏ lỡ sự kiện, nhất là khi rate cao |
| Một entry cập nhật `count` | Không tạo thêm entry-id cho mọi lần denial |
| Redis Replica/Sentinel/Cluster có nhiều tiến trình | Mỗi process có góc nhìn log riêng |

Muốn lưu bằng chứng lâu dài, **thu thập định kỳ sang hệ thống log tập trung có quyền truy cập, retention và chính sách bảo vệ độc lập**.

## 6. ACL LOG khác server log, audit trail, SLOWLOG và MONITOR

| Nguồn | Ghi những gì? | Phù hợp với | Hạn chế |
| --- | --- | --- | --- |
| `ACL LOG` | Auth failures và ACL denials gần đây | Phân tích từ chối quyền | Không ghi mọi command thành công; vòng đệm hữu hạn |
| Redis server log | Startup, connection/replication và những cảnh báo theo loglevel | Vận hành, lỗi process, topology | Không là audit toàn bộ lệnh; phụ thuộc config |
| Java application log | Request ID, service, exception, thời điểm, logic | Phân biệt tác động lên nghiệp vụ | Chỉ thấy điều app ghi; cần tránh secret |
| Firewall/SG/NetworkPolicy logs | Luồng mạng bị allow/drop | Từ chối ở lớp mạng | Không biết ACL command |
| TLS/proxy/load balancer logs | Kết nối, certificate/handshake | Điều tra transport | Không nhìn thấy quyền Redis bên trong |
| `SLOWLOG` | Những command vượt ngưỡng thực thi | Hiệu năng | Không phải nhật ký an ninh |
| `MONITOR` | Dòng command gần thời gian thực | Debug được ủy quyền trong phạm vi hẹp | Overhead lớn, privacy risk, không bền vững |
| SIEM/audit platform | Sự kiện tổng hợp, retention và correlation | Điều tra dài hạn, tuân thủ | Chất lượng phụ thuộc nguồn và chính sách ingest |

**Không coi `ACL LOG` là bản ghi chắc chắn của mọi lần user đã đọc key.** Một thao tác `GET` được phép có thể không tạo ACL LOG entry. Khi cần audit truy cập thành công ở mức nghiệp vụ, instrument ở tầng API/service hoặc dùng tính năng audit của dịch vụ quản lý phù hợp.

## 7. Phân loại lỗi Redis ở phía client

Một tình huống điển hình:

| Client nhận được | Khả năng chính | Có chắc vào ACL LOG? | Hướng điều tra |
| --- | --- | --- | --- |
| `WRONGPASS` | Username/password sai, user off hoặc credentials không hợp lệ | Sự kiện `auth` là loại mà ACL LOG ghi | Secret/rotation, username |
| `NOAUTH` | Chưa xác thực | Không mặc định đây là ACL-denial event `auth` giống một lần AUTH sai | Client gửi AUTH lúc nào? |
| `NOPERM` command | Đã xác thực nhưng thiếu command | `reason=command` | `ACL GETUSER` / `ACL DRYRUN` |
| `NOPERM` key | Key ngoài phạm vi ACL | `reason=key` | Key builder/pattern, R/W ACL |
| `NOPERM` Pub/Sub | Channel ngoài allowlist | `reason=channel` | Channel ACL, subscription path |
| `DENIED ... protected mode` | Redis protected mode chặn | **Không suy là ACL LOG auth failure** | Protected mode/bind/network |
| `Connection refused` | TCP không có listener phù hợp | Không, kết nối chưa vào ACL | Bind, port, service state |
| `Connection timed out` | Firewall/routing/timeout | Không nhất thiết | SG/NetworkPolicy/route |
| TLS handshake error | Sai protocol/cert/CA/client auth | Không nhất thiết | TLS endpoint/certificate |
| `READONLY` | Ghi vào replica | Không phải ACL deny | Sentinel/Cluster route |
| `OOM` | Maxmemory/noeviction | Không phải ACL deny | Memory, eviction, quota |
| `CROSSSLOT` | Các key khác hash slot trong Cluster | Không phải ACL deny | Key design và hash tag |

**Một exception string không phải nguyên nhân cuối cùng.** Ghi nhận error code, endpoint, user role, command template và request ID; đối chiếu ACL LOG theo node và thời điểm.

## 8. Kiểm tra user và quyền hiệu lực

Các lệnh quản trị/kiểm tra:

```redis
ACL WHOAMI
ACL USERS
ACL GETUSER course_cache_reader
ACL LIST
ACL CAT
```

| Lệnh | Ý nghĩa |
| --- | --- |
| `ACL WHOAMI` | User hiện đang được kết nối sử dụng |
| `ACL USERS` | Danh sách user |
| `ACL GETUSER username` | Các rule hiệu lực của user |
| `ACL LIST` | Toàn bộ rule ở dạng cấu hình ACL |
| `ACL CAT` | Các category command |

**Cảnh báo bảo mật:** `ACL LIST`/`ACL GETUSER` có thể hiển thị password hashes hoặc metadata quyền; không đưa output nguyên văn vào ticket công khai hay log ít bảo vệ. Quyền đọc ACL cũng phải giới hạn.

### Một quy trình kiểm tra đúng

1. Xác định **ứng dụng dùng user nào thật sự**; không đoán dựa trên tên secret.
2. Dùng `ACL WHOAMI` trên chính một connection đại diện khi an toàn.
3. Người quản trị đọc `ACL GETUSER`, đối chiếu command và key/channel patterns.
4. Dùng `ACL DRYRUN` trên Redis OSS 7+ để **kiểm tra permission mà không thực thi lệnh thử**.
5. Chỉ thay quyền khi có bản đồ thao tác cần thiết, reviewer và test negative/positive.

Không cấp một user `+@all ~* &*` để “xem có phải lỗi quyền không” trên production: hành vi đó bỏ cả ranh giới command, key và channel.

## 9. ACL DRYRUN: kiểm tra trước khi nới quyền

Redis Open Source 7+ hỗ trợ:

```redis
ACL DRYRUN course_cache_reader GET edu:cache:course:42
ACL DRYRUN course_cache_reader SET edu:cache:course:42 "new-value"
ACL DRYRUN course_cache_reader GET edu:private:session:1
```

`ACL DRYRUN` mô phỏng kiểm tra quyền cho user đối với command và đối số mà **không chạy side effect của lệnh**. Nó trả `OK` nếu được ACL cho phép hoặc mô tả lý do không được phép; điều này **khác với việc lệnh nghiệp vụ đã chạy thành công**.

**Không dùng `ACL DRYRUN` để chứng minh Redis đã cập nhật key hay quyền đã được áp dụng trên mọi process trong Cluster.** Nó chỉ kiểm tra ACL ở node được hỏi, với phiên bản hỗ trợ lệnh đó. Nếu service managed không hỗ trợ command tương ứng, dùng chính sách test IAM/RBAC/ACL của nhà cung cấp.

### Vì sao DRYRUN hữu ích khi điều tra?

```text
App lỗi NOPERM với XADD edu:events:course:42 ...
Admin xem ACL GETUSER -> thiếu XADD hoặc thiếu key pattern.
Admin ACL DRYRUN ... XADD ... -> xác nhận rule mismatch.
Thay đổi chính xác quyền cần thiết, sau đó test trong staging.
```

Như vậy không phải cấp `+@write` cho mọi key hay thử chạy command ghi thật trên dữ liệu đang phục vụ.

## 10. Thiết kế ACL theo nguyên tắc đặc quyền tối thiểu

Một service đọc cache course và một worker xử lý Stream cần **hai identity khác nhau**:

| Identity | Nhiệm vụ | Quyền gợi ý | Không được cấp |
| --- | --- | --- | --- |
| `course_reader` | Đọc metadata cache | `+get +mget +ping`, key prefix `edu:cache:course:*` | `+set`, `+flushall`, `+config` |
| `course_cache_writer` | Populate/invalidate cache | `+get +set +del +ping` trong prefix đã duyệt | Admin commands, key ngoài prefix |
| `stream_worker` | Đọc, ACK và ghi trạng thái xử lý cần thiết | Chỉ `XREADGROUP`/`XACK` và các command/key thực sự dùng | Full-access toàn Redis |
| `redis_operator` | Quan sát/điều hành Redis | Lệnh quản trị được duyệt | Nhúng credential vào ứng dụng |
| `security_collector` | Thu thập event được ủy quyền | Chỉ quyền log cần thiết theo policy hỗ trợ | Key write, ACL mutation không cần thiết |

Ví dụ rule dạng Redis ACL:

```text
user course_reader on >REPLACE_WITH_STRONG_SECRET resetkeys ~edu:cache:course:* +ping +get +mget
```

Đây là **cấu hình minh họa**, không phải mật khẩu dùng được cho production. Quy tắc thực tế cần bắt đầu từ bộ quyền deny và quản lý secret qua cơ chế riêng.

### Phân biệt quyền command với quyền key

`+get` cho phép user sử dụng **command GET**, nhưng key vẫn phải khớp pattern được cấp; ngược lại `~edu:cache:*` không tự cho phép mọi command. **Cần đồng thời đủ hai loại quyền**.

Redis 7+ hỗ trợ những pattern phân biệt read/write như `%R~pattern`, `%W~pattern` hoặc `%RW~pattern` trong những cấu hình phù hợp. Không sao chép syntax từ version mới vào Redis 6 mà không kiểm tra.

## 11. Auth failure: xử lý WRONGPASS có bằng chứng

Khi `reason=auth` xuất hiện:

1. Xác định **username được thử** (không coi đó là user đã xác thực).
2. Xem `client-info.addr` và mapping NAT/proxy để tìm nguồn thật.
3. Đối chiếu thời gian Redis, deploy và lịch rotate secret.
4. Xác nhận trạng thái user `on/off`, kiểu xác thực `AUTH`/`HELLO`, username/password trong client.
5. Xem lỗi xuất hiện trên **một service** hay nhiều service.
6. Nếu nghi lộ secret hoặc thử nhiều credential bất thường, xử lý theo incident procedure và network controls.

### Rotation không đồng bộ

```text
T0: Secret manager cấp secret mới cho Redis.
T1: Một số pod Java vẫn giữ secret cũ.
T2: Connection pool tạo connection mới -> WRONGPASS.
T3: ACL LOG có auth failures, user ở secret cũ.
```

**Giải pháp đúng** có thể là khôi phục quy trình rotation hai pha, cập nhật secret delivery/reconnect, kiểm tra users và làm sạch connection pool. Không tắt authentication hoặc đưa Redis về `nopass` để che lỗi.

### Không lộ credential trong quá trình điều tra

Không đưa password vào:

- Đối số command line có thể hiển thị trong process list.
- Screenshot/ticket/log không được kiểm soát.
- URI connection chứa user:password trên monitoring dashboard.
- Output debug của client khi in full config.

Ưu tiên secret manager, cơ chế truyền credential được SDK hỗ trợ và công cụ redaction theo quy định.

## 12. Command denial: thiếu lệnh hay thiếu category?

Một Java service chỉ đọc cache gọi:

```redis
SET edu:cache:course:42 "updated"
```

Nếu user không có `+set`, Redis có thể trả:

```text
NOPERM User course_reader has no permissions to run the 'set' command
```

`ACL LOG` sẽ giúp xác định `reason=command` và `object` là command liên quan. Nhưng **không tự động cấp command ngay**. Cần:

1. Xác định đó có phải hành vi hợp lệ của service không.
2. Kiểm tra code path đang chạy khác tài liệu (cache-aside writer hay reader).
3. Kiểm tra command mới do nâng cấp Redis client/library.
4. Nếu thực sự cần, cấp **duy nhất command phù hợp** cho user có phạm vi key giới hạn.
5. Kiểm thử bằng `ACL DRYRUN` và test chức năng trên staging.

### Command categories tiện nhưng có rủi ro

`+@read` hoặc `+@write` bao gồm nhiều command hơn một vài lệnh cụ thể. Một số subcommand của nhóm quản trị có quyền riêng như `+config|get` hoặc `+config|rewrite` tùy version. Hãy đọc `ACL CAT` và quyền hiệu lực trước khi cấp cả category rộng.

**Đừng cấp `+@admin` hay `+@dangerous` cho application user chỉ để một lệnh chạy được.**

## 13. Key denial: sai key pattern hay ranh giới dữ liệu?

Giả sử user được:

```text
~edu:cache:course:*
+get
```

Ứng dụng gửi:

```redis
GET edu:cache:course:42
GET edu:session:user:42
```

Lệnh GET đầu có thể được phép, lệnh sau bị từ chối do key không nằm trong pattern. Cần xác minh:

- Tên key do **key builder thực tế** tạo ra, có thêm prefix version/tenant không?
- Pattern có vô tình mở toàn bộ tenant hoặc namespace không?
- API có truy cập key khác phạm vi của service không?
- Command đa key có tất cả key nằm trong quyền được phép không?
- Redis Cluster có hash tag/slot riêng, không ảnh hưởng đến **ý nghĩa ACL key pattern**.
- Redis version có hỗ trợ phân biệt read/write selectors đang dùng không?

### Không mở wildcard vô hạn để sửa một key

Thay `~*` bằng `~edu:cache:course:*` hay phạm vi hẹp phù hợp, **nhưng đừng vô tình để user có quyền đọc key session/counter nhạy cảm**. Nếu key đang đổi version từ `edu:v1:*` sang `edu:v2:*`, lên kế hoạch migration và cấp quyền chuyển tiếp có thời hạn, thay vì mở quyền toàn bộ hệ thống.

## 14. Pub/Sub channel denial và Streams không phải cùng cơ chế

Redis Pub/Sub dùng channel. Từ Redis 6.2, ACL có cơ chế kiểm soát channel patterns như:

```text
resetchannels
&edu:events:public:*
```

Một user được `+subscribe` nhưng chỉ có `&edu:events:public:*` không được subscribe channel `edu:events:private:student`. `ACL LOG` có thể ghi `reason=channel`.

**Redis Streams khác Pub/Sub:**

- Streams dùng **key** và các command như `XADD`, `XREADGROUP`, `XACK`.
- Pub/Sub dùng **channel** và command `SUBSCRIBE`/`PUBLISH`.
- `reason=channel` thường liên quan Pub/Sub channel ACL, **không tự áp dụng** cho tên Stream key.
- Worker `XREADGROUP` bị `NOPERM` nên kiểm tra **command và key permissions**, không chỉ `&channel`.

Với Pub/Sub, kiểm tra cả pattern của `PSUBSCRIBE`; wildcard ACL phải được thiết kế theo nguyên tắc cho phép tối thiểu, không dựa vào quy ước tên tùy tiện.

## 15. Context: toplevel, multi, lua và module

Trường `context` cho biết **ngữ cảnh** Redis phát hiện ACL violation:

| Context | Ý nghĩa tổng quát | Ví dụ điều tra |
| --- | --- | --- |
| `toplevel` | Lệnh trực tiếp ở connection | Java gửi GET/SET/ACL |
| `multi` | Command trong transaction MULTI/EXEC | User được MULTI nhưng một lệnh được queue/execute vi phạm ACL |
| `lua` | Lệnh nội bộ của script Lua | EVAL/Function thực thi command cần quyền phù hợp |
| `module` | Command/module context | Theo dõi quyền của module đang sử dụng |

**Không suy ra script đã rollback** khi một command bị từ chối. Redis script/transaction không mang semantics rollback toàn bộ như một RDBMS; một lỗi sau side effect trước đó có thể khiến dữ liệu đã thay đổi.

### Lệnh trong MULTI/EXEC

```text
MULTI
GET edu:cache:course:42
SET edu:cache:course:42 x
EXEC
```

Tùy quyền của user và thời điểm lỗi, transaction có thể bị abort ở pha queue hoặc trả lỗi theo từng command khi thực thi. ACL LOG `context=multi` giúp chỉ ra nơi denial phát sinh, nhưng cần đối chiếu **reply của EXEC** và status ứng dụng trước khi kết luận lệnh nào đã có side effect.

### Lua/Functions

Khi một script gọi command Redis cần quyền ACL, hãy kiểm tra **quyền user đang thực thi**, phiên bản và command/key được script sử dụng. Không mở `+@all` để giải quyết một Lua script không được thiết kế ranh giới dữ liệu đúng.

## 16. Quy trình triage khi thấy ACL LOG mới

Một playbook vận hành có thể đi theo thứ tự:

```mermaid
flowchart TD
    A["Java lỗi / cảnh báo ACL LOG"] --> B["Ghi thời điểm, endpoint, node, request ID"]
    B --> C["Admin ACL LOG 20 và xem reason/context"]
    C --> D{"reason?"}
    D -->|"auth"| E["Kiểm tra secret rotation, user on/off"]
    D -->|"command"| F["Kiểm tra command ACL và code path"]
    D -->|"key"| G["Kiểm tra key builder và prefix pattern"]
    D -->|"channel"| H["Kiểm tra Pub/Sub allowlist"]
    E --> I["DRYRUN / test phù hợp trên staging"]
    F --> I
    G --> I
    H --> I
    I --> J["Sửa đúng lớp quyền, giữ bằng chứng"]
    J --> K["Theo dõi lỗi và audit sau deploy"]
```

### Sáu bước bắt buộc

1. **Không reset log ngay**: thu thập chứng cứ và xác định phạm vi truy cập.
2. Xác nhận node Redis thực sự nhận command lỗi; không lấy ACL LOG từ node khác rồi kết luận không có sự kiện.
3. Đọc `reason`, `context`, `object`, `username`, `client-info` và timestamp.
4. Đối chiếu log Java/trace có request ID, deploy và secret rotation.
5. Dùng `ACL GETUSER`/`ACL DRYRUN` theo quyền admin để xác nhận.
6. Chỉ sửa quyền đúng scope; kiểm tra cả **positive test** (lệnh hợp lệ chạy được) và **negative test** (lệnh/key bị cấm vẫn bị từ chối).

Nếu có dấu hiệu credential stuffing, đăng nhập từ nguồn không quen thuộc hay user admin bị thử nhiều lần, xử lý như **security incident**, không chỉ như lỗi chức năng ứng dụng.

## 17. Thu thập ACL LOG sang hệ thống log tập trung

Vì ACL LOG có giới hạn và không bền vững, một collector có quyền quản trị phù hợp có thể **poll định kỳ**:

```text
Redis OSS ACL LOG N
       |
       v
Collector: parse entry-id / timestamp / count / reason
       |
       v
Redact usernames/keys/client IP nếu cần
       |
       v
Log store / SIEM có retention, RBAC, encryption
       |
       v
Dashboard / alert / incident evidence
```

### Những lỗi ingest thường gặp

- Đếm **mỗi entry là một lần** dù `count` có thể lớn hơn 1.
- Mỗi lần scrape đều cộng lại `count` của entry đã xuất hiện trước đó → **đếm trùng**.
- Chỉ lọc theo `entry-id` mới và bỏ qua **entry cũ vừa tăng count**.
- Không nhận ra Redis process restart, nên tưởng entry-id thấp là sự kiện cũ.
- Dựa vào `age-seconds` rồi quy đổi bằng local clock không đồng bộ.
- Lấy `ACL LOG 10` quá thưa, gây mất entry ở mức rate cao.
- Đưa nguyên `object`/`client-info` chứa dữ liệu nhạy cảm vào metric label.

### Gợi ý dedup và delta có ngữ cảnh

Với Redis OSS **7.2+**, có thể dùng khóa nhận dạng:

```text
Redis node/process identity + process epoch + entry-id
```

và lưu `lastCount` cùng `timestamp-last-updated` của entry đã quan sát:

```text
Lần poll đầu: entry 42, count=3
Lần poll sau: entry 42, count=8

Delta của entry đó = 8 - 3 = 5 sự kiện mới được gộp
(nếu collector đã có trạng thái tin cậy và không có reset).
```

Đây là **mô hình thiết kế collector**, không phải công thức tái tạo tuyệt đối các sự kiện đã bị mất. Nếu Redis restart hoặc entry bị đẩy khỏi vòng đệm trước khi poll, phải đánh dấu khoảng trống dữ liệu và cảnh báo khả năng thiếu log.

**Không cấp user collector quyền `ACL SETUSER`, `ACL LOG RESET` hay admin toàn phần chỉ vì nó cần xem log** nếu platform hỗ trợ giới hạn command/subcommand phù hợp; kiểm tra đúng ACL grammar/version.

## 18. Thiết kế metrics, alert và dashboard

Một dashboard bảo mật Redis không nên chỉ là tổng entry ACL LOG:

| Panel | Tín hiệu | Hành động khi bất thường |
| --- | --- | --- |
| Denials theo reason | `auth`/`command`/`key`/`channel` theo cửa sổ | Phân biệt rotation, bug, misuse |
| Denials theo user/service | Số sự kiện gộp và client source | Điều tra thay đổi quyền, nguồn lạ |
| Alert admin user | `auth`/`NOPERM` liên quan privileged account | Ưu tiên kiểm tra lộ secret |
| Log coverage | Tuổi poll cuối, restart, entry-id gaps | Điều tra mất dữ liệu giám sát |
| App error rate | `WRONGPASS`/`NOAUTH`/`NOPERM` từ Jedis/Lettuce | Đo tác động dịch vụ |
| Network/TLS | Connection refused/timeout, TLS handshake errors | Phân biệt vấn đề ngoài ACL |
| Policy drift | Thay đổi ACL file/secret/role | Kiểm tra change approval |

### Ví dụ ý tưởng alert

- **Warning:** user `course_reader` đột ngột gặp nhiều `reason=command` ngay sau deploy.
- **Warning:** số `reason=key` tăng trên một service; nghi key prefix/version sai.
- **Critical:** nhiều `reason=auth` từ nguồn không thuộc allowlist, đặc biệt với account có quyền rộng.
- **Critical:** collector ngừng thu thập khiến log dễ bị đè, trong khi tốc độ denial tăng.
- **Warning:** nhiều `reason=channel` sau khi thay đổi cách đặt Pub/Sub channels.

**Alert phải có ngữ cảnh:** trong một integration test có chủ đích, các negative test tạo `NOPERM` là dấu hiệu đúng; không nên gửi cảnh báo production tương tự nếu environment đã đánh dấu lab. Ngược lại, một số auth failure duy nhất từ nguồn lạ vẫn có thể cần điều tra.

## 19. Đừng biến sự kiện bảo mật thành nguồn rò rỉ dữ liệu

Một entry ACL LOG có thể chứa tên key/username, client IP, source port, connection ID và thời gian. Những giá trị này có thể vô tình tiết lộ:

- ID học viên/người dùng nếu key chứa PII.
- Cấu trúc tenant, tên service và namespace dữ liệu.
- Địa chỉ nội bộ, topology, mẫu kết nối.
- Đường dẫn nghiệp vụ hoặc loại sự kiện đang được gửi.

Thực hành tốt:

1. Dùng **key naming không nhúng thông tin cá nhân nhạy cảm** nếu có thể.
2. Lọc/redact `object` khi xuất sang SIEM; dùng key template thay vì raw key cho metrics.
3. Không gửi đầy đủ `client-info` vào ticket/public chat.
4. Mã hóa nhật ký ở đường truyền/lưu trữ, giới hạn RBAC và retention.
5. Giữ bằng chứng raw ở kho riêng khi incident cần điều tra, có access audit.
6. Gắn source/timestamp/Redis version/role nhưng không log password/secret.
7. Quản lý quyền truy cập log theo vai trò vận hành và sự cần thiết.

**Không bật `MONITOR` thường trực để có “audit đầy đủ”**: nó có thể gây overhead và phơi dữ liệu lệnh, không phù hợp làm hệ thống lưu chứng cứ bền vững.

## 20. Redis Cluster, Sentinel và multi-node ACL LOG

Một Redis Cluster có nhiều process Redis data node. **ACL LOG là dữ liệu cục bộ của tiến trình được hỏi**, không phải log tập trung tự đồng bộ giữa các primary/replica.

```mermaid
flowchart LR
    J["Java Cluster client"] --> P1["Primary A: ACL LOG riêng"]
    J --> P2["Primary B: ACL LOG riêng"]
    J --> P3["Primary C: ACL LOG riêng"]
    P1 --> R1["Replica A: ACL LOG riêng"]
    P2 --> R2["Replica B: ACL LOG riêng"]
    P3 --> R3["Replica C: ACL LOG riêng"]
```

Các hệ quả:

- Java nhận `NOPERM` ở primary B: đọc `ACL LOG` trên A có thể **không thấy gì**.
- Cần instrument **từng endpoint/process** và gắn node identity/role.
- Failover đổi role và endpoint; collector phải phát hiện process restart/node promotion.
- Không giả định ACL user được cấu hình trên một node sẽ tự xuất hiện giống hệt trên mọi node **chỉ vì data replication**. Cách đồng bộ ACL/config tùy topology/management platform.
- Redis Cluster bus và Sentinel port cũng cần firewall/ACL/TLS phù hợp; ACL LOG không thay việc giám sát lớp mạng.

### Sentinel riêng

Sentinel cũng là Redis process ở chế độ Sentinel, có cấu hình bảo mật và ACL tương ứng. Nếu client Java lỗi khi hỏi Sentinel, cần điều tra **Sentinel endpoint/credential/role**; nếu lỗi khi ghi primary sau discovery, cần điều tra **Redis data node tương ứng**. Không gộp mọi sự kiện vào một nguồn rồi kết luận root cause.

## 21. Java Jedis: phân loại exception và log an toàn

Một service Java nên phân biệt **authentication**, **ACL authorization**, **transport** và **command lỗi nghiệp vụ**. Ví dụ dưới đây chỉ minh họa xử lý lỗi tại một endpoint Redis đã cấu hình qua secret/env, không minh họa toàn bộ pooling/TLS production:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.exceptions.JedisConnectionException;
import redis.clients.jedis.exceptions.JedisDataException;

public class RedisAclClientExample {
    public static void main(String[] args) {
        String host = System.getenv().getOrDefault("REDIS_HOST", "127.0.0.1");
        int port = Integer.parseInt(
            System.getenv().getOrDefault("REDIS_PORT", "6379"));
        String user = System.getenv("REDIS_USER");
        String password = System.getenv("REDIS_PASSWORD");

        if (user == null || password == null) {
            throw new IllegalStateException("Redis credentials not configured");
        }

        try (Jedis jedis = new Jedis(host, port)) {
            jedis.auth(user, password);
            // Key nghiệp vụ chỉ là ví dụ; cần đúng namespace ACL user.
            String result = jedis.get("edu:cache:course:42");
            System.out.println(result == null ? "CACHE_MISS" : "CACHE_HIT");
        } catch (JedisDataException ex) {
            // Phân loại code trả về theo API của driver/version thực tế.
            // Không log raw command arguments hay password.
            System.err.println("REDIS_COMMAND_OR_AUTH_ERROR");
        } catch (JedisConnectionException ex) {
            System.err.println("REDIS_CONNECTIVITY_ERROR");
        }
    }
}
```

**Chú ý version:** constructor, `auth(username, password)`, TLS và exception API thay đổi theo phiên bản Jedis. Production nên dùng client configuration/connection pool và secret manager, **không nhúng password vào source hoặc log**. Từ thông điệp exception, chỉ ghi error category, service, request ID, thời điểm và endpoint đã chuẩn hóa; không tự in nguyên raw Redis error nếu chứa tên key nhạy cảm.

### Tại sao retry không sửa NOPERM?

Nếu ACL policy đang từ chối `SET`, chạy lại `SET` 10 lần không tạo ra quyền mới mà chỉ tăng lỗi và làm log nhiễu. Khi gặp **`NOPERM` cố định**, cần **fail fast hoặc giảm retry** và báo cấu hình. Với `WRONGPASS` sau secret rotation cũng không được thử credential khác một cách vô hạn.

Nếu kết nối timeout đúng lúc Redis đổi role, xử lý riêng; **không nhầm timeout với ACL denial**.

## 22. Lab an toàn: Redis OSS 7.4 chỉ nghe loopback

Lab này được thiết kế để người học tạo **sự kiện từ chối có kiểm soát** và xem ACL LOG **trên Redis do chính mình sở hữu**. Không sử dụng Redis production, không dò mật khẩu, không thử user bên thứ ba.

### Bước A — Chạy một Redis container không publish cổng

Trên máy có Docker, shell POSIX/Bash:

```bash
docker pull redis:7.4
docker run --name redis-acl-security-lab --rm -d \
  --memory 256m \
  redis:7.4 redis-server \
  --bind 127.0.0.1 --protected-mode yes \
  --appendonly no --save ""

docker exec redis-acl-security-lab redis-cli PING
docker exec redis-acl-security-lab redis-cli INFO server
```

Container **không có `-p`** và Redis chỉ bind **loopback bên trong container**, nên không mở Redis ra host network. `--appendonly no --save ""` tắt persistence **chỉ vì đây là lab**, không dùng cho dữ liệu cần bảo toàn.

**Cảnh báo:** nếu một container tên `redis-acl-security-lab` đã tồn tại và không phải do bạn tạo, không dừng hay sửa nó; chọn tên lab khác theo quy trình quản trị.

### Bước B — Mở console admin bên trong container

```bash
docker exec -it redis-acl-security-lab redis-cli
```

Trong console Redis:

```redis
ACL WHOAMI
ACL LOG 5
CONFIG GET acllog-max-len
SET lab:acl:read:course42 "course metadata"
```

Redis image lab mặc định thường có `default` user `on nopass`, cho phép quản trị từ **loopback trong container**. Chính vì vậy toàn bộ lab phải cô lập, không có port publish. **Không dùng cấu hình default nopass trong production**.

### Bước C — Tạo user quyền hạn chế

Trong **console admin Redis** đang mở, tạo user lab:

```redis
ACL SETUSER lab_reader reset on >Lab-Only-Demo-Secret-9d42A resetchannels &lab:acl:public:* ~lab:acl:read:* +ping +get +subscribe
ACL GETUSER lab_reader
ACL DRYRUN lab_reader GET lab:acl:read:course42
ACL DRYRUN lab_reader SET lab:acl:read:course42 x
ACL DRYRUN lab_reader GET lab:acl:private:item
```

Chuỗi sau dấu `>` là **password tĩnh chỉ dành cho lab tạm thời**, **không phải secret an toàn để tái sử dụng**. Vì đang nhập trong phiên `redis-cli` tương tác bên trong container, bài tránh đặt password trong đối số `docker exec`/shell history của host; vẫn cần tránh chụp màn hình hoặc lưu transcript chứa secret. Trong production, dùng mật khẩu sinh ngẫu nhiên từ secret manager và phân phối theo chính sách.

User `lab_reader` có:

- Quyền `PING`, `GET` và `SUBSCRIBE`.
- Key pattern `lab:acl:read:*`.
- Channel pattern `lab:acl:public:*`.
- Không có `SET`, `FLUSHALL`, `CONFIG` hoặc `ACL LOG`.

`ACL DRYRUN` **không cập nhật dữ liệu** và hữu ích để kiểm tra trước khi thử trực tiếp; vì đây chỉ là mô phỏng, **không coi nó là một event NOPERM thực** để kiểm tra ACL LOG.

## 23. Lab: tạo bốn lý do từ chối và đọc ACL LOG

### Bước D — Mở console thứ hai, giả lập client

Từ terminal khác trên **cùng máy Docker**:

```bash
docker exec -it redis-acl-security-lab redis-cli
```

Trong console thứ hai, **kết nối mới**:

```redis
AUTH lab_reader Lab-Only-Demo-Secret-9d42A
ACL WHOAMI
PING
GET lab:acl:read:course42
```

**Lưu ý:** `ACL WHOAMI` là lệnh quản trị/quan sát và user `lab_reader` không được cấp `+acl|whoami`, nên bản thân thao tác này **có thể bị từ chối**. Để xác nhận identity, có thể dùng reply `AUTH OK` ở client và hỏi `CLIENT LIST`/**ACL LOG** từ console admin. Nếu muốn bài test identity dương, cấp riêng quyền `+acl|whoami` trong lab sau khi kiểm tra phiên bản, không cấp cả `+acl`.

Các lệnh `PING` và `GET lab:acl:read:course42` **được phép**. Các lệnh dưới đây cố ý tạo NOPERM:

```redis
SET lab:acl:read:course42 "unauthorized change"
GET lab:acl:private:item
SUBSCRIBE lab:acl:private:alerts
```

Kỳ vọng:

| Thao tác | Lý do ACL | Client có thể thấy |
| --- | --- | --- |
| `SET lab:acl:read:course42 ...` | `reason=command` | `NOPERM` thiếu quyền SET |
| `GET lab:acl:private:item` | `reason=key` | `NOPERM` key ngoài pattern |
| `SUBSCRIBE lab:acl:private:alerts` | `reason=channel` | `NOPERM` channel ngoài allowlist |

Nếu `SUBSCRIBE` trên client đã vào chế độ Pub/Sub vì cấu hình khác dự kiến, hãy mở connection mới để tiếp tục, không dùng cùng console để test lẫn lộn. Trong cấu hình ACL lab nêu trên, subscribe tới channel bị cấm dự kiến bị từ chối.

### Bước E — Tạo một auth failure riêng, không brute force

Mở **console Redis thứ ba** bằng lệnh `docker exec -it ... redis-cli` và nhập đúng **một** lệnh thử password sai:

```redis
AUTH lab_reader incorrect-demo-password
```

Kỳ vọng `WRONGPASS` và một ACL LOG entry có `reason=auth`, tùy cơ chế gộp và phiên bản. **Không thử nhiều password, không chạy vòng lặp dò mật khẩu**; đây chỉ là negative test trên user lab bạn vừa tạo.

### Bước F — Đọc ACL LOG từ console admin

Quay về **console admin đầu tiên**:

```redis
ACL LOG 20
ACL GETUSER lab_reader
CONFIG GET acllog-max-len
```

Ghi nhận từng entry:

| Field | Kết quả cần đối chiếu |
| --- | --- |
| `reason` | Có `command`, `key`, `channel`, `auth` theo các negative tests |
| `username` | Gắn với `lab_reader` |
| `object` | Command, key hoặc channel được từ chối |
| `context` | Thường `toplevel` trong những lệnh trực tiếp của lab |
| `count` | Có thể bằng 1 hoặc lớn hơn nếu sự kiện được gộp |
| `client-info` | Một connection thuộc loopback/container lab |
| `entry-id`, timestamps | Có trên Redis 7.4 theo format/version |

Không yêu cầu một số entry cố định: `ACL WHOAMI` từ user lab có thể tạo thêm **command denial**, sự kiện có thể được gộp, và output có thể khác tùy thời điểm đọc. **Mục tiêu là phân biệt đúng `reason` và quyền gây ra lỗi**, không đoán log sẽ có đúng bốn entry.

### Bước G — RESET chỉ sau khi ghi nhận bằng chứng, và dọn

`ACL LOG RESET` là thao tác **xóa log**, vì thế chỉ minh họa **sau khi đã lưu kết quả của lab**, không chạy trong production:

```redis
ACL LOG RESET
ACL LOG 10
```

Kỳ vọng ACL LOG không còn các entry cũ do vừa reset. Lưu ý reset **không sửa ACL rule**, không xóa key và không chữa lỗi quyền của `lab_reader`.

Thoát các console rồi dọn container lab:

```bash
docker stop redis-acl-security-lab
```

Container dùng `--rm`, không publish port hay gắn volume. **Chỉ dừng container do chính bạn tạo**, không chạy `FLUSHALL` hoặc sửa ACL user trên Redis của hệ thống khác.

## 24. Những tình huống thực tế và cách quyết định

### Tình huống A — Triển khai mới khiến Java bị NOPERM SET

Một thư viện cache được nâng cấp và bắt đầu ghi cache thay vì chỉ đọc. ACL LOG có `reason=command`, `object=SET`, user là `course_reader`.

**Xử lý:** kiểm tra code path/contract dịch vụ. Nếu service đúng là reader, sửa code hoặc route sang writer account; nếu kiến trúc cho phép ghi, cấp `+set` với prefix chính xác sau review. Không cấp `+@all`.

### Tình huống B — Sau rotate secret, auth failures tăng

`reason=auth` tăng từ vài pod cũ trong cùng pool, trong khi các pod mới hoạt động bình thường.

**Xử lý:** đối chiếu secret manager, pod rollout, connection pool lifecycle và policy rotation. Nếu nguồn lạ ngoài allowlist, xử lý như security incident; không mặc định đó chỉ là pod chưa cập nhật.

### Tình huống C — Một key prefix thay đổi

Trước deploy service đọc `edu:v1:course:*`, sau deploy chuyển `edu:v2:course:*` nhưng ACL vẫn chỉ `~edu:v1:course:*`. Các command GET vẫn được phép, nhưng ACL LOG ghi `reason=key`.

**Xử lý:** cập nhật policy migration có thời hạn/đúng namespace và test cả key hợp lệ lẫn key nhạy cảm bị cấm. Không cho `~*` để vượt qua lỗi schema.

### Tình huống D — Worker Pub/Sub sai channel

Service chuyển từ `edu:events:public:*` sang `edu:events:internal:*`. Lệnh SUBSCRIBE có quyền nhưng channel ngoài pattern, `reason=channel`.

**Xử lý:** kiểm tra channel naming và policy; không nhầm với lỗi `XREADGROUP` trên Redis Streams.

### Tình huống E — Collector báo không có denial nhưng ứng dụng vẫn NOPERM

Collector chỉ hỏi một primary, trong khi request bị Redis Cluster route sang primary khác.

**Xử lý:** thu thập từ đúng process/shard, đối chiếu endpoint, role và thời điểm. Không kết luận server khác không có event chỉ vì một ACL LOG rỗng.

### Tình huống F — SIEM đếm số lỗi tăng vô hạn

Collector đọc lại cùng entry `count=20` mỗi 5 giây và cộng 20 vào counter mỗi lần. Dashboard báo hàng nghìn lỗi dù Redis chỉ gộp 20 event.

**Xử lý:** dedup theo entry identity, tính delta count khi entry được cập nhật, xử lý restart và dữ liệu thiếu.

### Tình huống G — Khẩn cấp cần bằng chứng nhưng log bị reset

Operator chạy `ACL LOG RESET` khi vừa thấy các login failures. Các entry in-memory bị xóa trước khi collector kịp ingest.

**Xử lý:** thu thập server/app/network logs còn lại; ghi rõ khoảng bằng chứng bị mất và hạn chế quyền reset trong quy trình vận hành.

## 25. Troubleshooting theo triệu chứng

| Triệu chứng | Giả thuyết | Kiểm tra an toàn |
| --- | --- | --- |
| `ACL LOG` trả NOPERM | Tài khoản collector thiếu quyền | Dùng operator được ủy quyền, không cấp toàn admin cho app |
| `ACL LOG` không tồn tại/không hỗ trợ | Redis version hoặc managed service khác OSS | Xác minh engine/version, audit của provider |
| Client `WRONGPASS`, log không thấy | Hỏi sai node, entry bị đè/reset/restart, collector trễ | Node/time/process identity, retention |
| Client `NOAUTH` nhưng không có `reason=auth` | Chưa thực hiện AUTH sai | Kiểm tra client auth lifecycle |
| Client `NOPERM SET` | Thiếu command permission | `ACL GETUSER`, `ACL DRYRUN` |
| Client `NOPERM GET key` | Sai key pattern/permission | Key builder và pattern của user |
| Client `NOPERM SUBSCRIBE` | Sai channel pattern | `resetchannels`, `&pattern` |
| Log `context=lua` | Script gọi command chưa được phép | Kiểm tra script, command/key và side effects |
| Log `context=multi` | Transaction chứa thao tác bị từ chối | Kiểm tra reply MULTI/EXEC và quyền |
| Entry `count` tăng nhưng số entry không tăng | Redis đang gộp sự kiện tương tự | Tính delta `count`, xem timestamp updated |
| Entry-id nhảy | Entry cũ có thể đã biến mất khỏi vòng đệm | Kiểm tra poll interval, max-len, restart |
| Log đột nhiên rỗng | RESET/restart, không có denial hoặc nhầm node | Server uptime, change log, source |
| Source IP trùng gateway/proxy | NAT/LB làm thay địa chỉ | Proxy logs, network mapping |
| Java lỗi TLS nhưng ACL LOG rỗng | Handshake thất bại trước command ACL | TLS cert/CA/SNI, endpoint |
| Redis `DENIED protected mode` | Lớp mạng/protected mode | Bind, firewall, config; không tắt bảo vệ bừa |
| Java vẫn lỗi sau cấp quyền | Chưa cập nhật đúng node/role, sai user hoặc client pool | Test kết nối mới, GETUSER, endpoint |
| Log chứa key/username nhạy cảm | Collector xuất raw metadata ra nơi không phù hợp | Redaction, RBAC, retention |

Không sửa ACL bằng thao tác “cho hết quyền và xem lỗi hết chưa” trên production. Thứ cần thay là **rule cụ thể được chứng minh thiếu**, có regression tests và rollback.

## 26. Runbook xử lý sự cố bảo mật có phối hợp

### Khi phát hiện denial bất thường

1. **Ghi timestamp** và xác định môi trường, Redis node, role, client request ID.
2. **Thu thập `ACL LOG N`** bằng user quản trị được cấp phép trước khi reset/restart.
3. **Phân loại reason/context**, đối chiếu code và secret rollout.
4. **Kiểm tra network/TLS** trước khi suy lỗi ACL nếu client chưa vào được Redis.
5. **Đánh giá khả năng lạm dụng:** nguồn ngoài allowlist, tần suất auth sai, privileged username bị thử.
6. **Hạn chế tác động** bằng network control, account disable/credential rotation theo incident approval; tránh gây outage ngoài kế hoạch.
7. **Sửa nguyên nhân chính:** command/key/channel policy, app key builder, auth flow hoặc secret management.
8. **Kiểm tra lại:** positive test, negative test và Redis/app metrics.
9. **Đối soát bằng chứng:** log cục bộ, collector gaps, version, process restarts, timelines.
10. **Hậu kiểm:** chuẩn hóa least privilege, tests, alert, SIEM retention, quy trình quản lý thay đổi.

### Khi user có quyền rộng bị nghi lộ

Đây là tình huống nghiêm trọng hơn cấu hình thiếu `+get`. Cần cân nhắc cô lập endpoint, vô hiệu hóa/rotate credential, kiểm tra lệnh quản trị, dữ liệu/session bị ảnh hưởng, backup và việc thông báo sự cố theo policy. **ACL LOG không thể khẳng định không có thao tác đọc/ghi thành công**; phải có nguồn bằng chứng khác.

## 27. Checklist vận hành và kiểm thử hồi quy

1. Biết rõ Redis OSS/version hoặc managed service có hỗ trợ `ACL LOG` không.
2. Mỗi service có Redis user riêng, quyền command, key và channel tối thiểu.
3. Admin/collector đọc ACL LOG bằng quyền được duyệt; ứng dụng thông thường không có quyền reset log.
4. Dùng `ACL LOG N` thay vì chỉ mặc định 10 khi cần điều tra sự cố.
5. Ghi nhận `count`, `reason`, `context`, `username`, `object` và nguồn connection.
6. Với Redis 7.2+, thu thập `entry-id` và timestamps nhưng vẫn xử lý restart/gap.
7. Hiểu `acllog-max-len` chỉ giới hạn số entry gần đây, không đảm bảo retention.
8. Có collector định kỳ và kho log bảo vệ riêng; không dựa vào Redis in-memory sau incident.
9. Không cộng trùng `count` trên nhiều poll và không bỏ qua entry cập nhật.
10. Trên Redis Cluster/Sentinel, lấy log từ **đúng node/process**, có node/role labels.
11. Không coi `NOAUTH`, TLS error, protected mode, OOM hoặc READONLY là một loại ACL failure.
12. Sử dụng `ACL GETUSER` và `ACL DRYRUN` để kiểm chứng quyền trước khi sửa.
13. Không cấp `+@all ~*`, tắt authentication hoặc hạ bảo mật để chữa một `NOPERM`.
14. Cấu hình Java client dùng secret manager, TLS, auth và timeout phù hợp version.
15. Log ứng dụng chỉ giữ error category và request metadata được phép; redact key/username nếu cần.
16. Alert theo reason/user/node/time window và có phát hiện mất dữ liệu collector.
17. Dùng positive/negative tests trong staging và lab; không thử credential trên Redis bên thứ ba.
18. Không chạy `ACL LOG RESET` trước khi bảo quản bằng chứng, chỉ reset lab khi đã ghi nhận output.
19. Audit chính sách firewall/bind/TLS, không chỉ ACL command.
20. Kiểm thử quy trình secret rotation, account disable, failover và log collection theo định kỳ.

## 28. Câu hỏi tự kiểm tra

1. `ACL LOG` khác server log và audit trail đầy đủ như thế nào?
2. Vì sao `ACL LOG` không thể chứng minh mọi lần `GET` thành công của user?
3. `ACL LOG` không có đối số trả bao nhiêu entry theo mặc định?
4. `ACL LOG 20` khác `ACL LOG RESET` về tác động thế nào?
5. Bốn giá trị `reason` là gì? Hãy nêu một kịch bản mỗi loại.
6. Vì sao `reason=auth` không chứng minh `username` đã được xác thực?
7. `context=multi` và `context=lua` giúp điều tra điều gì?
8. Một entry có `count=12` có tương đương 12 entry độc lập không?
9. Vì sao collector không được cộng lại `count` mỗi lần poll cùng entry?
10. `acllog-max-len` giới hạn gì? Nó có đảm bảo retention qua Redis restart không?
11. Những trường `entry-id` và timestamp xuất hiện từ Redis OSS phiên bản nào?
12. Khi entry-id nhảy qua một khoảng, điều gì có thể đã xảy ra?
13. Tại sao `NOAUTH` và `WRONGPASS` cần được xử lý khác nhau?
14. Khi user có `+get` nhưng bị `NOPERM key`, cần kiểm tra gì?
15. Khi `SUBSCRIBE` bị từ chối, channel ACL khác Redis Stream key ACL ra sao?
16. `ACL GETUSER` và `ACL DRYRUN` trả lời câu hỏi khác nhau thế nào?
17. Vì sao chỉ định `+@admin` cho mọi backend là nguy hiểm?
18. ACL trên Redis Cluster có được kiểm chứng đầy đủ chỉ bằng một node không?
19. Nếu Java lỗi `NOPERM` nhưng ACL LOG của node A rỗng, bước tiếp theo là gì?
20. Cách tránh rò PII qua field `object` và `client-info` khi chuyển log sang SIEM?
21. Khi secret rotation xảy ra, dấu hiệu nào giúp phân biệt pod còn dùng secret cũ với nguồn đáng ngờ?
22. Vì sao `ACL LOG RESET` không “sửa” quyền bị từ chối?
23. Redis Cloud/Redis Software có được giả định hỗ trợ `ACL LOG` giống OSS không?
24. Tại sao TLS handshake error hoặc protected mode DENIED có thể không có entry ACL LOG?
25. Bài lab tạo `reason=command` và `reason=key` bằng những lệnh nào?
26. Một lần `ACL DRYRUN` trả `OK` có đồng nghĩa thao tác ghi đã chạy thành công không?
27. Khi nào sự cố NOPERM nên chuyển thành incident bảo mật thay vì chỉ change request?
28. Hãy thiết kế một dashboard gồm bốn panel và ba alert cho chương trình giám sát ACL.

**Ghi nhớ:** Redis OSS `ACL LOG` ghi nhận **những lần xác thực thất bại và ACL từ chối command, key hoặc Pub/Sub channel**. Một entry có `reason`, `context`, `object`, `username`, `client-info` và `count`; Redis 7.2+ còn có entry ID/timestamps. Log nằm **trong bộ nhớ, giới hạn độ dài và có thể gộp sự kiện**, nên không phải audit trail hoàn chỉnh. Khi có `WRONGPASS`/`NOPERM`, hãy đối chiếu đúng node/process, kiểm tra quyền bằng `ACL GETUSER`/`ACL DRYRUN`, sửa **ít quyền nhất cần thiết**, và giữ bằng chứng trước khi reset. Kết hợp nhật ký Java, mạng/TLS và hệ thống log tập trung để hiểu sự cố mà không mở rộng bề mặt tấn công.

### Tài liệu tham khảo chính thức

- [Redis ACL LOG — syntax, reason, context, count và các trường log](https://redis.io/docs/latest/commands/acl-log/).
- [Redis ACL DRYRUN — mô phỏng kiểm tra quyền không có side effect](https://redis.io/docs/latest/commands/acl-dryrun/).
- [Redis ACL management — user, command, key và channel rules](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/).
- [Redis NOPERM error — phân biệt command/key denial](https://redis.io/docs/latest/develop/reference/errors/common/noperm/).
- [ACL GETUSER — kiểm tra quyền user](https://redis.io/docs/latest/commands/acl-getuser/).
- [ACL WHOAMI — user hiện tại](https://redis.io/docs/latest/commands/acl-whoami/).
- [Redis security — nguyên tắc bảo vệ Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/security/).
- [Redis Cluster specification — địa chỉ node, topology và failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
