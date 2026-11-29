# Bảo vệ CONFIG, MODULE, DEBUG và thao tác quản trị trong Redis

## 1. Tình huống mở đầu: một tài khoản ứng dụng có thể làm thay đổi cả Redis

Trong hệ thống học trực tuyến, Redis lưu cache bài giảng, String/Hash tiến độ học tập, Set quyền tạm thời, Sorted Set xếp hạng, Streams sự kiện và các key có TTL. Dịch vụ Java thường chỉ cần đọc, ghi những key nghiệp vụ được phép. Tuy nhiên, nếu tài khoản của dịch vụ còn thực thi được các lệnh **quản trị Redis**, một lỗi lập trình, tài khoản bị lộ hoặc một thao tác nhầm có thể ảnh hưởng toàn bộ cụm thay vì chỉ một bài giảng.

Ví dụ, những khả năng sau có phạm vi nguy hiểm rất khác nhau:

- `GET cache:course:42`: đọc một giá trị trong phạm vi được cấp.
- `HSET progress:student:42 completed 1`: thay đổi một đối tượng nghiệp vụ.
- `CONFIG SET ...`: thay đổi cấu hình runtime của Redis.
- `CONFIG REWRITE`: ghi lại cấu hình đang chạy vào file cấu hình khi được hỗ trợ.
- `MODULE LOAD ...`: yêu cầu nạp native module, có thể chạy mã trong tiến trình Redis.
- `DEBUG ...`: truy cập bề mặt chẩn đoán nội bộ, có những nhánh lệnh gây gián đoạn hoặc crash.
- `FLUSHALL`, `REPLICAOF`, `ACL SETUSER`, `CLUSTER FAILOVER`: xóa dữ liệu, đổi vai trò, phân quyền hoặc thay topology.

Điểm quan trọng là **xác thực thành công không đồng nghĩa người dùng đó được quyền quản trị**. Tài khoản application nên có quyền cần thiết cho business flow, trong khi thao tác vận hành được giới hạn ở danh tính và quy trình riêng.

Bài này thuộc chương **Bảo mật** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Trong phạm vi module, người học nghiên cứu Redis như hệ dữ liệu khóa–giá trị với String, Hash, Set, Sorted Set, Streams, TTL, persistence, cache, transactions, replication, clustering, Java client và chẩn đoán hiệu năng. Chủ đề trực tiếp ở đây là **“Bảo vệ CONFIG, MODULE, DEBUG và thao tác quản trị”**. Không có SPECIAL_NOTE bổ sung.

### Sau bài học, bạn sẽ làm được

1. Nhận diện nhóm lệnh Redis có thể thay cấu hình, chạy mã mở rộng, làm gián đoạn hoặc đổi trạng thái hệ thống.
2. Hiểu Redis ACL: users, command categories, key patterns, Pub/Sub channel patterns và các giới hạn của allowlist/denylist.
3. Phân quyền độc lập cho ứng dụng, giám sát, operator, automation và break-glass account.
4. Hiểu vai trò của `enable-protected-configs`, `enable-module-command` và `enable-debug-command` trên các Redis phiên bản hỗ trợ.
5. Kết hợp ACL, TLS, network isolation, filesystem permissions và quản trị cấu hình thay vì phụ thuộc một lớp bảo vệ.
6. Dùng `ACL DRYRUN`, `ACL GETUSER` và `ACL LOG` để xác minh mà không thực thi một lệnh nguy hiểm.
7. Thiết kế quy trình thay đổi quản trị, rollback, audit và xử lý sự cố khi credentials/quyền bị lạm dụng.
8. Áp dụng với Java clients, Sentinel, Redis Cluster và Redis dịch vụ managed.

## 2. Mô hình đe dọa và các ranh giới tin cậy

Hãy xem một kiến trúc tối giản:

```text
                 Business requests
                        |
                  Java API service
                  (app Redis user)
                        |
          +-------------v--------------+
          | Redis data-plane commands  |
          | GET, SET, HGET, ZADD, XADD  |
          +-------------+--------------+
                        |
                  Redis server
                 /     |      \
         config/runtime  modules  replication
                ^
                |
      Operator / automation identity
        (privileged, audited, gated)

Monitoring identity ---> limited telemetry
Break-glass identity -> exceptional recovery only
```

### 2.1. Các tác nhân và khả năng

| Tác nhân | Mục tiêu hợp lệ | Nguy cơ nếu được quyền quá rộng |
|---|---|---|
| Java application | Thực thi Redis commands trên key nghiệp vụ | Bug hoặc credential leak dẫn đến thay config/xóa toàn bộ |
| Monitoring exporter | Lấy metrics/tình trạng hệ | Vô tình đọc dữ liệu nhạy cảm hoặc có thể sửa server |
| Operator | Chẩn đoán, sửa cấu hình có kiểm soát | Thao tác nhầm, thay topologies, khóa người dùng |
| Deployment automation | Cập nhật version/config/module theo change plan | Secret leak, rollout sai hàng loạt |
| Break-glass administrator | Khôi phục trong sự cố đặc biệt | Quyền toàn diện tồn tại quá lâu, không audit |
| Redis/Sentinel/Cluster peers | Nhân bản, gossip, failover | Network/trust boundary cấu hình sai |

Phải đánh giá cả **người dùng hợp lệ thao tác nhầm**, không chỉ kẻ tấn công bên ngoài. Một script bảo trì gửi nhầm lệnh đến production có thể tạo thiệt hại tương đương một credential bị lộ.

### 2.2. Bốn lớp bảo vệ

1. **Network:** Redis không được phơi ra Internet; chỉ workloads và hosts được phép có thể kết nối.
2. **Identity:** mỗi vai trò dùng danh tính riêng, mật khẩu/ACL hoặc mTLS phù hợp.
3. **Authorization:** danh sách commands, key patterns, channels và chức năng quản trị bị hạn chế theo nhu cầu.
4. **Operational safeguards:** bảo vệ file, change approval, audit, backup, rollback, giám sát và kiểm thử negative cases.

Nếu chỉ đặt `protected-mode yes` nhưng cho toàn bộ ứng dụng dùng tài khoản `+@all`, hệ thống vẫn có rủi ro khi app đã được xác thực. Nếu chỉ đặt ACL mà Redis lộ qua mạng không mã hóa, credential và dữ liệu vẫn có thể bị thu thập trên đường truyền.

## 3. Phân loại lệnh theo rủi ro thay vì theo tên gọi

Một cách tiếp cận là nhóm commands dựa trên **blast radius**:

| Nhóm | Ví dụ | Điều có thể bị ảnh hưởng |
|---|---|---|
| Đọc/ghi nghiệp vụ | GET, SET, HGET, HSET, ZRANGE, ZADD, XADD | Các key được cấp quyền |
| Cấu hình hệ thống | CONFIG GET/SET/REWRITE/RESETSTAT | Behavior runtime, dữ liệu cấu hình và thống kê |
| Module native | MODULE LOAD/LOADEX/UNLOAD/LIST | Bề mặt code extension, process và dữ liệu |
| Chẩn đoán nội bộ | DEBUG và các subcommands | Internal state, có thể block/crash |
| ACL/security | ACL SETUSER/DELUSER/LOAD/SAVE/LOG | Người dùng, quyền, audit |
| Client control | CLIENT KILL/PAUSE/UNBLOCK, MONITOR | Connections, availability, dữ liệu quan sát |
| Dữ liệu diện rộng | FLUSHDB/FLUSHALL, SWAPDB, MIGRATE, RESTORE REPLACE | Nhiều key hoặc cả dataset |
| Topology/HA | REPLICAOF, FAILOVER, CLUSTER FAILOVER/RESET | Primary/replica, slot ownership |
| Persistence | SAVE, BGSAVE, BGREWRITEAOF, SHUTDOWN | Disk I/O, downtime, phục hồi |
| Scripting/functions | EVAL/EVALSHA, FUNCTION LOAD/DELETE/FLUSH | Logic thực thi trong Redis, thay đổi keys |

**Không nên coi mọi lệnh ngoài GET đều là admin**: một app có thể cần `SET`, `EXPIRE`, `ZADD`, `XADD` và `EVALSHA` để hoàn tất nghiệp vụ. Vấn đề là cấp đúng phạm vi key/command với chính sách đổi code và kiểm thử phù hợp.

### 3.1. Rủi ro theo tầm tác động

```text
Một key        -> SET, HSET, DEL (khi đúng phạm vi)
Nhiều keys     -> EVAL, SORT STORE, RESTORE, MIGRATE
Một database   -> FLUSHDB
Toàn server    -> FLUSHALL, CONFIG, DEBUG, MODULE, SHUTDOWN
Topology       -> REPLICAOF, FAILOVER, CLUSTER ...
Identity plane -> ACL SETUSER, ACL DELUSER, ACL LOAD
```

Đây là phân loại về **hậu quả tiềm năng**, không phải danh sách đầy đủ các ACL categories Redis tự gán. Khi xác định rule, cần đối chiếu với metadata command của **phiên bản Redis thực tế**.

### 3.2. ACL category @dangerous chỉ là một lớp

Redis phân loại lệnh trong các nhóm ACL như `@read`, `@write`, `@admin`, `@dangerous`, `@scripting` và nhiều category khác. Tập lệnh thực tế trong từng category có thể khác theo phiên bản/modules.

Để tìm hiểu trên Redis được phép quản trị:

```redis
ACL CAT
ACL CAT dangerous
COMMAND INFO CONFIG MODULE DEBUG
```

`ACL CAT dangerous` liệt kê tên commands thuộc category `@dangerous` theo phiên bản. Điều này rất hữu ích khi xây denylist, nhưng **không thể thay phân tích key patterns và business privileges**: một tài khoản có `+SET ~*` vẫn có thể ghi đè mọi key nghiệp vụ dù `CONFIG` bị chặn.

## 4. CONFIG: vì sao thay đổi runtime là quyền nhạy cảm?

Redis cung cấp họ lệnh cấu hình:

```text
CONFIG GET <pattern>
CONFIG SET <parameter> <value> [<parameter> <value> ...]
CONFIG REWRITE
CONFIG RESETSTAT
```

Lệnh và tham số hỗ trợ phụ thuộc Redis version/managed offering; không phải mọi cấu hình đều được phép thay đổi runtime.

### 4.1. CONFIG GET không đồng nghĩa vô hại

`CONFIG GET` thường là lệnh đọc nhưng có thể lộ những **chi tiết vận hành** như network binding, persistence, đường dẫn, TLS và feature flags. Một số giá trị nhạy cảm có thể được Redis che hoặc không trả theo bản Redis; đừng suy ra mọi secrets luôn hiển thị. Tuy nhiên, chính **sơ đồ cấu hình** vẫn có thể có giá trị đối với người không có quyền.

Chỉ cấp quyền đọc CONFIG cho monitor/operator nào thực sự cần. Monitoring đa số chỉ cần `INFO`/`PING` hoặc endpoint exporter phù hợp.

### 4.2. CONFIG SET có thể làm thay đổi hành vi ngay lập tức

Những nhóm tham số cần đặc biệt thận trọng:

- Memory/eviction: `maxmemory` và policy eviction có thể làm tăng lỗi ghi hoặc mất cache khi thay sai.
- Persistence: thay chế độ snapshot/AOF/fsync tác động chi phí và khả năng phục hồi.
- Network/security: những cấu hình được phép điều chỉnh có thể đổi ranh giới kết nối/xác thực.
- Replication/Cluster: thay timeout/guard có thể đổi availability.
- Latency/logging: thay threshold/retention có thể làm giảm thông tin chẩn đoán.

Một tham số được phép thay tại runtime không có nghĩa **thay đổi đó an toàn**. Trước khi thực thi cần baseline, change window, rollback và kiểm thử sự tương thích của client/replica.

### 4.3. CONFIG REWRITE có hậu quả trên disk

`CONFIG SET` thường ảnh hưởng cấu hình đang chạy; việc thay đổi còn tồn tại sau restart tùy cách Redis được khởi động, config management và có sử dụng `CONFIG REWRITE` hay không.

`CONFIG REWRITE` cố gắng viết lại file cấu hình Redis đang sử dụng để phản ánh giá trị runtime, nếu Redis có file và quyền ghi. Trong môi trường managed/container, behavior có thể bị hạn chế hoặc bị hệ điều phối ghi đè khi restart.

**Không gửi CONFIG REWRITE theo thói quen sau mọi thao tác thử nghiệm**: nó có thể biến thay đổi tạm thành cấu hình tồn tại lâu dài và lệch so với repository quản lý cấu hình.

### 4.4. CONFIG RESETSTAT tác động tới giám sát

`CONFIG RESETSTAT` đặt lại nhiều bộ đếm thống kê. Nó không xóa toàn bộ dataset nhưng có thể làm mất tính liên tục của dashboard hoặc gây nhầm lẫn khi tính delta từ `INFO`.

Chỉ operator có quy trình rõ ràng nên dùng, phải chú thích thời điểm reset để hệ thống giám sát không diễn giải nó thành traffic đột ngột âm hoặc mất số liệu.

### 4.5. Không dựa vào “không ai biết lệnh”

Một app bị cấp `+@all` có thể dùng `CONFIG` dù không có đoạn code trực tiếp gọi CONFIG hôm nay; library/plugin, một bug hoặc đường thực thi bị lạm dụng có thể phát sinh lệnh đó ngày mai. **Authorization phải được thực thi trên Redis server**, không chỉ ở tài liệu coding guideline.

## 5. MODULE: quyền nạp native code không dành cho service nghiệp vụ

Redis modules là cơ chế mở rộng command/data types và tính năng qua native modules. Trong các phiên bản hỗ trợ, họ lệnh `MODULE` có các chức năng như:

```text
MODULE LIST
MODULE LOAD ...
MODULE LOADEX ...
MODULE UNLOAD ...
```

Không phải mọi phiên bản/module platform đều hỗ trợ đầy đủ các subcommands; nhiều managed services khóa hẳn việc nạp code tùy ý.

### 5.1. Vì sao MODULE LOAD nhạy cảm?

Một module có thể hoạt động bên trong Redis process, đăng ký commands/hook và truy cập tài nguyên theo quyền tiến trình. Nạp mã chưa được kiểm tra có thể:

- làm hỏng dữ liệu hoặc crash server;
- tiêu tốn CPU/RAM không giới hạn theo ứng dụng;
- thay behavior và bề mặt lệnh mà các ACL hiện tại cần đánh giá lại;
- đưa lỗi memory-safety/supply-chain vào dịch vụ;
- tạo kết quả không tương thích giữa primary, replicas hoặc sau restart/failover.

**Chặn MODULE LOAD bằng ACL vẫn chưa đủ** nếu ai đó có quyền sửa startup command/container image hoặc filesystem để nạp module từ lúc khởi động. Vì vậy cần đồng thời kiểm soát deployment, image, file permissions và provenance artifact.

### 5.2. MODULE LIST cũng nên được xem xét quyền riêng

`MODULE LIST` thường dùng để kiểm tra modules đã nạp và version/metadata. Tuy rủi ro thao tác thấp hơn LOAD/UNLOAD, nó vẫn có thể tiết lộ inventory. Có thể cấp riêng cho monitoring/security audit nếu cần, thay vì cấp cả họ MODULE.

### 5.3. MODULE UNLOAD ảnh hưởng availability

Nếu một module cung cấp commands hoặc data type mà ứng dụng đang dùng, tháo nó giữa giờ cao điểm có thể khiến requests lỗi và thậm chí làm dữ liệu/module lifecycle phức tạp tùy module. Thao tác unload/upgrade cần:

1. Kiểm tra compatibility của module/Redis và persistence.
2. Đánh giá tác động tới clients, replicas, cluster sharding và restore.
3. Có backup và rollback đã diễn tập.
4. Thực hiện theo change approval, không qua API business.

### 5.4. Module supply-chain policy

| Điều cần kiểm soát | Biện pháp |
|---|---|
| Nguồn module | Chỉ artifact chính thức/được phê duyệt, version pin |
| Tính toàn vẹn | Verify checksums/signatures theo quy trình nội bộ |
| Build | Reproducible/scanned build khi khả thi |
| Filesystem | Module artifacts không writable bởi application user |
| Startup | Deployment config kiểm soát lệnh loadmodule |
| Runtime | Chặn quyền MODULE LOAD/LOADEX/UNLOAD cho application |
| HA | Thử replication, restart, failover/restore với module |
| Audit | Lưu ai phê duyệt, version, timestamp, kế hoạch rollback |

## 6. DEBUG: công cụ nội bộ, không phải API vận hành phổ thông

`DEBUG` gồm các subcommands phục vụ điều tra/kiểm thử nội bộ, không được thiết kế làm bề mặt API cho ứng dụng. Một số khả năng có thể gây block, crash hoặc ảnh hưởng trạng thái server.

### 6.1. Bảo vệ trước tiên bằng nguyên tắc không cần thì không cấp

```text
Java API user      -> KHÔNG có DEBUG
Metrics exporter   -> KHÔNG có DEBUG
Daily operator     -> KHÔNG có DEBUG theo mặc định
Break-glass admin  -> chỉ có khi policy/version cho phép,
                     dưới quy trình kiểm soát đặc biệt
```

Không có lý do chính đáng để endpoint HTTP như `/api/courses/42` có thể truyền chuỗi tự do sang Redis `DEBUG`. Nếu library/framework đòi DEBUG cho một tính năng routine, cần điều tra lại thiết kế hoặc security policy.

### 6.2. Phân biệt với SLOWLOG và LATENCY

Redis có những công cụ quan sát ít rủi ro hơn:

- `INFO`: các số liệu vận hành.
- `SLOWLOG GET`: lệnh thực thi chậm theo threshold.
- `LATENCY LATEST`, `LATENCY DOCTOR`: quan sát các sự kiện latency nội bộ.
- `MEMORY STATS`: trạng thái cấp phát bộ nhớ.
- `ROLE` hoặc `CLUSTER INFO`: trạng thái topology.

Nhưng **đọc logs/metrics cũng có thể tiết lộ keys, command arguments hoặc topology**. Vì vậy vẫn cần ACL scope, logging redaction và giới hạn người nhận dữ liệu.

### 6.3. Không dùng DEBUG để kiểm tra production còn khỏe

Một runbook “Redis chậm → gửi DEBUG command để xem có crash không” là phản tác dụng. Để điều tra an toàn:

1. Thu thập INFO/latency/slowlog và metrics từ application.
2. Phân biệt CPU, network, persistence, hot key, eviction.
3. Nếu thật sự cần tác vụ DEBUG nhạy cảm, tái hiện ở staging hoặc dùng hướng dẫn vendor với change approval.
4. Không đặt việc chạy DEBUG vào health check hoặc startup task.

## 7. Các thao tác quản trị khác cũng phải chặn theo vai trò

Chỉ khóa CONFIG/MODULE/DEBUG chưa phải kế hoạch least privilege hoàn chỉnh. Một người dùng vẫn có thể gây downtime hoặc dữ liệu bị thay đổi diện rộng bằng các commands khác.

### 7.1. Xóa/di chuyển hàng loạt

- `FLUSHALL` xóa keyspace trên phạm vi server (nhận biết topology Cluster khi đánh giá).
- `FLUSHDB` xóa logical database hiện hành.
- `SWAPDB` đổi database logical, nơi command hỗ trợ.
- `MIGRATE` có thể chuyển dữ liệu tới Redis khác.
- `RESTORE ... REPLACE` có thể ghi đè key đích.

Cho phép một app dùng `DEL ~app:*` khác xa cấp `FLUSHALL`: pattern key chỉ giới hạn **những commands kiểm tra key arguments**, không nhất thiết ràng buộc tác động của các lệnh quản trị không mang key arguments.

### 7.2. Điều khiển kết nối và availability

- `CLIENT KILL` có thể ngắt clients.
- `CLIENT PAUSE` có thể tạm dừng xử lý traffic.
- `SHUTDOWN` có thể ngừng Redis process.
- `SAVE` có thể block server tùy ngữ cảnh.
- `BGSAVE` và `BGREWRITEAOF` có thể phát sinh tài nguyên nặng.

Ngay cả lệnh ít có ý định phá hoại có thể gây spike ở p99 khi chạy sai thời điểm. Phân quyền phải xét **tác động availability**.

### 7.3. Identity, topology và scripting

- `ACL SETUSER` / `ACL DELUSER` / `ACL LOAD` / `ACL SAVE` thay đổi truy cập.
- `REPLICAOF` và `FAILOVER` thay đổi vai trò replication.
- `CLUSTER FAILOVER` / `CLUSTER RESET` tác động topology Redis Cluster.
- `FUNCTION LOAD` / `FUNCTION DELETE` / `FUNCTION FLUSH` thay code dùng chung.
- `EVAL` / `EVALSHA` là scripting API hợp lệ cho nghiệp vụ nhưng cần giới hạn commands/keys/logic và kiểm thử bảo mật.

Không nên cấp `+@scripting` cho mọi app chỉ để thay vì khai báo một vài thao tác Redis đơn giản. Nếu nghiệp vụ cần script, review script, key arguments, ACL execution context và timeout/CPU behavior theo phiên bản Redis đang dùng.

## 8. Redis ACL: bảo vệ bằng allowlist thay vì mở tất cả rồi nhớ chặn

Redis 6 trở lên hỗ trợ **ACL users**: có thể khai báo danh tính, mật khẩu, danh sách commands, key patterns và Pub/Sub channel patterns. Một rule tương đối hẹp nên trả lời:

1. Ai dùng? (user/role)
2. Được chạy commands nào?
3. Được tác động keys nào?
4. Nếu có Pub/Sub, được truy cập channels nào?
5. Các privileges đặc biệt có thực sự cần không?

### 8.1. Phân tách tài khoản

| Tài khoản khái niệm | Mục tiêu | Những quyền nên tránh |
|---|---|---|
| `course-api` | GET/SET/HGET/HSET/EXPIRE trên keys thuộc service | CONFIG, MODULE, DEBUG, ACL admin, FLUSHALL |
| `event-worker` | XADD/XREADGROUP/XACK trên Streams cho phép | MODULE, CLUSTER RESET, toàn bộ keys khác |
| `redis-observer` | PING/INFO/ROLE/metrics tối thiểu | CONFIG SET, dữ liệu người dùng, DEBUG |
| `redis-operator` | Điều tra topology và cấu hình theo quy trình | Ngầm có MODULE LOAD hoặc DEBUG mọi lúc |
| `break-glass-admin` | Khôi phục đặc biệt theo approval | Sử dụng thường xuyên, lưu secret trong code |

Không dùng một tài khoản `default` toàn quyền cho cả application, monitoring và CI/CD. Việc tách danh tính cho phép audit rõ **dịch vụ nào đã gửi thao tác**, đồng thời rotate/revoke credential theo phạm vi nhỏ.

### 8.2. Ví dụ ACL hạn chế cho API khóa học

Trong **Redis lab cô lập** và từ một Redis administrator session, cấu hình khái niệm:

```redis
ACL SETUSER course-api reset on >REPLACE_WITH_GENERATED_SECRET ~course:* +ping +get +set +hget +hset +expire +ttl
```

Đoạn ví dụ minh họa cú pháp ACL; **`REPLACE_WITH_GENERATED_SECRET` chỉ là placeholder**, không được dùng làm mật khẩu thật. Khi làm lab, sử dụng secret được tạo ngẫu nhiên và cách truyền credential không lộ trong shell history, log hay chat. Các client có thể cần thêm quyền handshake/connection theo Redis version và thư viện, phải kiểm thử thực tế.

Giải nghĩa:

- `reset` đưa user về tập quyền mặc định hạn chế trước khi dựng allowlist mới.
- `on` cho phép user đăng nhập.
- `>...` thiết lập credential qua cú pháp ACL.
- `~course:*` giới hạn key patterns mà các commands áp dụng kiểm tra.
- `+get +set +hget +hset +expire +ttl +ping` chỉ mở commands cần thiết.
- **Không cấp `+@all`, `+@admin`, `+config`, `+module` hoặc `+debug`**.

Đây là ví dụ cho *một* service. Nếu lệnh `HINCRBY` hoặc `ZADD` cần thiết, thêm đúng command đó sau khi xem xét business contract. Đừng mở `+@write` chỉ vì một thao tác bị NOPERM.

### 8.3. Pattern ~course:* là namespace, không phải quyền user cuối

Một API có thể cho mọi request của service truy cập `course:*`; ACL không tự biết học viên nào có quyền với `course:42`. **Authorization theo người dùng/tenant vẫn phải kiểm tra ở ứng dụng hoặc tầng data model.**

Nếu nhiều tenants dùng chung Redis, có thể tách Redis users/key prefixes theo service/tenant khi phù hợp, nhưng không biến chuỗi prefix thành thay thế cho kiểm tra identity của HTTP caller.

### 8.4. Channel permissions phải khai báo riêng

Redis ACL có pattern channels dạng `&pattern` (và những quyền liên quan Pub/Sub theo version). Với service **không dùng Pub/Sub**, không cần cấp quyền channels. Với service cần notification:

```text
allow commands: SUBSCRIBE/PUBLISH phù hợp nghiệp vụ
allow channels: &course-events:*
deny other channels
```

Không dùng `&*` cho mọi service chỉ để tránh lỗi subscription; nhiều channel nội bộ chứa event và metadata nhạy cảm.

## 9. ACL command categories và subcommands: cách đọc/kiểm thử chính xác

### 9.1. Vì sao +@all -@dangerous vẫn chưa đủ?

Một rule như:

```text
+@all -@dangerous
```

có thể giảm một phần bề mặt lệnh nguy hiểm, nhưng **không tương đương least privilege**. User có thể còn nhiều lệnh không cần thiết, nhiều write commands trong phạm vi key rộng hoặc nhiều lệnh mới từ module. Các categories cũng có thể thay đổi theo phiên bản.

**Ưu tiên `reset`, khai báo key patterns hạn chế rồi `+command` cụ thể.** Category broad chỉ nên dùng khi đã xác minh danh sách hiệu lực và nghiệp vụ thực sự cần.

### 9.2. Phân quyền subcommand cho lệnh nhiều nhánh

Trên các phiên bản hỗ trợ kiểm soát subcommand, có thể giới hạn riêng một nhánh như:

```text
+config|get
```

thay vì `+config` cho phép cả họ CONFIG. Điều này phù hợp với observer cần đọc một số cấu hình nhưng không được SET/REWRITE.

Tuy nhiên, **`+config|get` cấp quyền cho CONFIG GET nói chung**, không tự giới hạn pattern tham số cụ thể nào được đọc. Nếu chính sách cần bảo vệ tuyệt đối metadata cấu hình nhạy cảm, nên dùng exporter/metrics trung gian hoặc giao diện giám sát chỉ trả dữ liệu đã kiểm duyệt.

Trước khi dựa vào cú pháp subcommand, xác nhận phiên bản Redis và ACL rules của deployment; support và cách server phân loại các commands/modules có thể khác nhau.

### 9.3. Kiểm tra không tác động bằng ACL DRYRUN

Redis 7.0+ có `ACL DRYRUN` để **mô phỏng authorization check** của một lệnh dưới danh tính chỉ định mà không thực thi lệnh:

```redis
ACL DRYRUN course-api GET course:42
ACL DRYRUN course-api SET course:42 published
ACL DRYRUN course-api GET other-service:secret
ACL DRYRUN course-api CONFIG GET maxmemory
ACL DRYRUN course-api CONFIG SET maxmemory 1gb
ACL DRYRUN course-api MODULE LIST
ACL DRYRUN course-api DEBUG HELP
ACL DRYRUN course-api FLUSHALL
```

**Đây là cách kiểm thử lý tưởng cho negative authorization**: các đối số nguy hiểm nằm trong *đầu vào mô phỏng*, không làm Redis thực thi `CONFIG SET`, `MODULE`, `DEBUG` hay `FLUSHALL`.

Kết quả mong đợi:

| Trường hợp | Theo rule ở 8.2 |
|---|---|
| GET/SET key `course:42` | Được cho phép |
| GET key `other-service:secret` | Bị từ chối do key pattern |
| CONFIG GET/SET | Bị từ chối |
| MODULE LIST | Bị từ chối |
| DEBUG HELP | Bị từ chối |
| FLUSHALL | Bị từ chối |

**Lưu ý:** chính lệnh `ACL DRYRUN` cần quyền thích hợp cho account quản trị thực hiện kiểm tra. Các reply/định dạng NOPERM cụ thể thay đổi theo Redis version; đừng cố parse nguyên văn thông báo lỗi làm hợp đồng dài hạn.

### 9.4. Kiểm tra quyền đã cấu hình

Trên admin connection có kiểm soát:

```redis
ACL GETUSER course-api
ACL CAT dangerous
COMMAND INFO CONFIG MODULE DEBUG
```

Kết quả `ACL GETUSER` cho biết flags, command rules, key/channels và password hashes theo định dạng Redis đang chạy. **Không chia sẻ nguyên output có metadata tài khoản cho kênh công khai.**

### 9.5. Test hiệu lực bằng tài khoản thật

`ACL DRYRUN` là kiểm tra ACL authorization nhưng không thay thế integration test:

1. App kết nối với credential đúng.
2. App gọi commands hợp lệ và kiểm tra kết quả thật trên key lab.
3. App bị từ chối khi thử **một thao tác không phá hoại** ngoài namespace.
4. Kiểm tra tình huống reconnect, failover và role changes.
5. Đảm bảo không có fallback từ user bị hạn chế sang user toàn quyền.

Không cần chạy `FLUSHALL` thật để kiểm chứng rule chống FLUSHALL; dùng DRYRUN hoặc các công cụ static/ACL inspection trước.

## 10. Redis 7+: protected configuration, module và debug switches

Ngoài ACL, các Redis versions hiện đại có những **công tắc cấp server** để hạn chế bề mặt lệnh đặc biệt. Các lựa chọn được biết đến gồm:

```conf
enable-protected-configs no
enable-debug-command no
enable-module-command no
```

Trên Redis 7.x, các tùy chọn này được thiết kế để kiểm soát **protected CONFIG parameters**, **DEBUG** và **runtime module commands** theo chế độ như `no`, `local` hoặc `yes`. Cần đối chiếu Redis server version, bản phân phối và tài liệu tương ứng vì semantics và những subcommands chịu ảnh hưởng có thể khác.

### 10.1. ACL và server-level guard khác nhau

| Cơ chế | Trả lời câu hỏi | Không thay thế |
|---|---|---|
| ACL user | User này có được chạy command/key/channel không? | Network/TLS, file permissions |
| `enable-debug-command` | Bề mặt DEBUG có được bật ở cấp server không? | ACL cho các lệnh khác |
| `enable-module-command` | Runtime module command surface có được mở không? | Image/signature, startup module control |
| `enable-protected-configs` | Protected config changes có được cho phép không? | ACL CONFIG SET và review thay đổi |
| File/container policy | Process Redis có thể đọc/ghi những artifacts nào? | ACL network users |

Một app bị ACL chặn CONFIG vẫn an toàn hơn nếu server cũng tắt các khả năng debug/module không cần thiết. Ngược lại, nếu server switch cho phép thì ACL vẫn cần chặn user không phù hợp.

### 10.2. Cẩn trọng với chế độ local

Chế độ `local` nếu được hỗ trợ cho phép những thao tác theo khái niệm kết nối local được định nghĩa bởi Redis version. Điều đó **không có nghĩa mọi process local là đáng tin**: một service chạy trên cùng host hoặc container bị chiếm quyền có thể lợi dụng bề mặt local.

Ưu tiên tắt hoàn toàn chức năng không cần thiết; chỉ bật trong lab hoặc trường hợp vendor/runbook có quyền cụ thể, kết hợp ACL và host isolation.

### 10.3. “Không bật MODULE runtime” vẫn có thể có modules startup

Không thể suy rằng `enable-module-command no` ngăn tuyệt đối mọi module xuất hiện: operator có thể cấu hình modules nạp lúc khởi động hoặc nhà cung cấp có các built-in/module features. Kiểm soát module inventory cần xem **deployed artifact và startup configuration**, không chỉ dựa vào một flag runtime.

### 10.4. Những lệnh phải được kiểm chứng theo version

Trong Redis hiện đại, có những thay đổi về ACL categories, protected configs, module operations hoặc cấu trúc các lệnh CONFIG. Trước khi đưa policy vào production:

1. Ghi exact Redis major/minor và build flavor.
2. Tra `COMMAND INFO` / `ACL CAT` của chính version đó.
3. Kiểm tra cấu hình `enable-...` được server nhận hay không.
4. Thử `ACL DRYRUN` trên lab và xác minh expected allow/deny.
5. Khởi động lại một instance lab để xem policy có tồn tại đúng.

Không dựa vào một bài blog phiên bản cũ rồi áp các command flags lên Redis version khác.

## 11. Network, ACL, TLS và protected mode: áp dụng phòng thủ nhiều lớp

### 11.1. Redis không nên trực tiếp lộ Internet

```text
Public internet
     |
     X  No direct Redis data port
     |
Private VPC / controlled networks
     |
App services ---- TLS/auth/ACL ---- Redis primary/replica
Monitor --------- limited ACL ----- Redis metrics
Operator -------- restricted path - Redis admin
```

Firewall/security groups/network policies cần giới hạn clients được phép tới data port Redis; Redis Cluster còn dùng **cluster bus** giữa nodes và Sentinel có control-plane endpoints riêng. Chỉ “bật password” không thay ranh giới mạng.

### 11.2. bind và protected-mode là defense-in-depth

Ví dụ standalone Redis **lab chạy cùng máy**:

```conf
bind 127.0.0.1
protected-mode yes
```

Chỉ bind loopback hữu ích cho lab địa phương; production trong VPC cần lắng nghe trên interface phù hợp, bảo vệ bằng firewall/TLS/ACL. Protected mode là **lớp bảo vệ mặc định có điều kiện**, không phải quy tắc cho phép toàn bộ lưu lượng đã vào mạng nội bộ.

Không đặt `bind 0.0.0.0` và disable protected mode chỉ để “app kết nối được” rồi đưa server công khai.

### 11.3. TLS giúp bảo vệ credential và dữ liệu trên đường truyền

Trong những bản Redis hỗ trợ TLS, deployment có thể cấu hình cổng TLS, certificates và authentication phù hợp. Ví dụ các directive có thể gồm `tls-port`, `tls-cert-file`, `tls-key-file`, `tls-ca-cert-file` và cấu hình TLS phía replica/cluster.

Không copy certificate/private key vào Markdown hoặc source code. TLS phải kiểm tra **CA/hostname** và client chỉ nên kết nối những endpoints được cấp phép. Nếu dùng Cluster, các địa chỉ được công bố qua `MOVED` hoặc `CLUSTER SHARDS` phải reachable và phù hợp certificates; một seed có TLS không đảm bảo mọi redirect an toàn.

### 11.4. requirepass và default user

Redis cũ thường cấu hình `requirepass`; trên Redis có ACL, cần hiểu mối liên hệ của cấu hình tương thích với user `default`. Tài khoản mặc định có thể có quyền rộng để tương thích tùy cấu hình triển khai.

Không dựa vào `requirepass` duy nhất như giải pháp phân quyền chi tiết. Chuyển sang **named ACL users** và hạn chế/disable default user theo kế hoạch:

1. Tạo, xác minh account quản trị không bị lockout.
2. Tạo/test accounts cho apps và monitoring.
3. Chuyển clients sang credentials mới có giám sát.
4. Sau khi không còn dependency, cân nhắc `ACL SETUSER default off` bằng runbook.
5. Test failover/reconnect, restart, secret rotation và backup access.

**Không tắt default user mù quáng** khi chưa có con đường admin đã được kiểm chứng: rất dễ khóa đường truy cập Redis của chính operator.

### 11.5. Rename-command không nên là kiểm soát chính

Một số môi trường Redis truyền thống có cách đổi tên/vô hiệu lệnh bằng `rename-command`. Đây không phải nền tảng authorization linh hoạt và có thể gây lỗi tooling, upgrade hoặc module compatibility. Với Redis hỗ trợ ACL/protected switches, **ưu tiên allowlist ACL và bảo vệ cấp server**, kiểm tra chính sách theo phiên bản thay vì coi đổi tên lệnh là biện pháp bảo mật đủ mạnh.

## 12. Cấu hình phải được quản lý như mã nguồn hạ tầng

Phân quyền runtime không đủ nếu một người có thể thay `redis.conf`, mounted secret, container startup args hoặc module shared-library path rồi restart Redis.

### 12.1. Phân biệt trạng thái khai báo và trạng thái runtime

```text
Desired configuration (Git / IaC / managed config)
                  |
              Review / CI
                  |
           Deployment / restart
                  |
        Redis effective runtime config
                  |
            CONFIG SET (nếu được phép)
                  |
            CONFIG REWRITE (nếu được phép)
```

Nếu operator thay runtime mà không cập nhật IaC, lần deploy sau có thể ghi đè thay đổi. Ngược lại, nếu thay đổi không được phê duyệt bị ghi lại vào file cấu hình runtime, nó có thể tồn tại sau restart ngoài dự tính.

### 12.2. Những artifacts cần bảo vệ

| Artifact | Nguy cơ khi writable quá rộng | Biện pháp |
|---|---|---|
| `redis.conf` hoặc ConfigMap | Thay đổi port, ACL, persistence | Git review, chỉ deployment account có quyền |
| ACL file | Thêm user toàn quyền hoặc xóa quyền | Restricted ownership, audit, secret handling |
| TLS private key | Mất confidentiality/identity | Secret store, file modes phù hợp, rotation |
| Module .so/.dll | Nạp mã native không được phê duyệt | Immutable image/artifact verification |
| RDB/AOF/backup | Đọc/trích xuất dữ liệu hoặc phá restore | Encryption/access controls/backup retention |
| Cluster nodes.conf | Sai identity/epoch/slots nếu bị sửa tay | Redis-owned file, không manual edit |
| Sentinel config | Sai discovery/failover khi có sửa tùy tiện | Writable cho Sentinel, bảo vệ khỏi app |

Phân quyền filesystem theo **Redis process identity**, không cho application user chỉnh data directory hoặc executable/modules path của Redis.

### 12.3. Config secrets không nằm trong Git/console log

Mật khẩu Redis, ACL user hashes, private keys và endpoints nhạy cảm phải được quản lý bởi secret manager theo chính sách tổ chức. Nếu dùng ACL configuration files, giới hạn quyền đọc và tránh đẩy nội dung vào CI build logs. Không đưa chuỗi connection URI chứa password vào log HTTP error.

### 12.4. Managed Redis có ranh giới riêng

Một số dịch vụ managed Redis vô hiệu `CONFIG SET`, `MODULE LOAD`, `DEBUG` hoặc buộc thay đổi qua control plane/API nhà cung cấp. **Không coi đây là lỗi cần tìm cách vượt qua**. Cách quản trị hợp lệ là parameter group/managed console/IaC và RBAC của nhà cung cấp.

Policy bảo vệ phải bao gồm cả **quyền cloud account** thay đổi Redis instance, security groups, snapshots và credential rotation, vì Redis ACL không thể chặn hành động quản trị qua hạ tầng ngoài server.

## 13. Quy trình thay đổi cấu hình hoặc module an toàn

Các thay đổi CONFIG/MODULE/DEBUG/admin nên được phân loại thành:

- **Read-only diagnosis:** có thể cho operator/monitor đọc những phần được duyệt.
- **Routine controlled change:** thay cấu hình ít rủi ro, có diff và rollback.
- **High-impact change:** module load/unload, ACL cấp admin, restore, failover, reboot, network/security parameters.
- **Emergency break-glass:** xử lý sự cố đang diễn ra, quyền ngắn hạn và audit chặt.

### 13.1. Change checklist sáu bước

1. **Scope:** cụ thể node/cluster/shard nào, phiên bản Redis, giá trị hiện tại và mục tiêu.
2. **Impact:** RPO/RTO, Redis writes, replication, persistence, Java connections và phụ thuộc bên ngoài.
3. **Approval:** đúng vai trò, người phê duyệt, change window và tiêu chí rollback.
4. **Preflight:** backup/restore, monitoring healthy, replica readiness và các khóa quản trị.
5. **Execution:** qua automation/runbook có nhật ký; tránh gõ lệnh tùy hứng vào production.
6. **Verification:** trạng thái config/ACL/role, errors, latency, backup, client reconnect và security posture sau thay đổi.

### 13.2. Ví dụ thay đổi maxmemory ở mức quy trình

```text
Request: tăng maxmemory cho Redis cache shard A
Before: đọc current config, used_memory, RSS, eviction rate
Plan: cân nhắc node RAM, copy-on-write, replica sync buffers
Change: thực hiện qua phương thức quản lý được phê duyệt
Verify: config effective, no OOM, p99, miss/eviction trend
Rollback: revert desired config hoặc giá trị runtime theo runbook
Audit: who/when/why/expected/result
```

Vấn đề không chỉ là câu lệnh CONFIG SET đúng cú pháp, mà là **một thay đổi memory có thể làm process OOM hoặc tăng eviction** và phải có evidence trước/sau.

### 13.3. Emergency credentials không được là “admin mãi mãi”

Break-glass account phải có owner, điều kiện kích hoạt, cơ chế cấp quyền tạm thời nếu hạ tầng hỗ trợ, ghi nhận sự kiện và rotate/revoke sau sự cố. Không lưu password break-glass vào ứng dụng Java hoặc job CI định kỳ “cho tiện”.

## 14. Sự khác nhau giữa thao tác quản trị có thể đọc và thao tác có side effect

Không phải cứ tên lệnh “GET”, “INFO”, “LIST” là hoàn toàn không nhạy cảm; cũng không phải cứ tên lệnh “SET” là quản trị.

### 14.1. Bảng capability theo thực tế

| Command/nhánh | Nhóm nhu cầu | Nhận xét |
|---|---|---|
| `PING` | Health cơ bản | Không xác minh đúng role/ACL business |
| `INFO stats` | Monitoring | Có thể tiết lộ topology/counters, nên giới hạn |
| `CONFIG GET` | Config diagnostics | Đọc config, có thể lộ metadata |
| `CONFIG SET` | Change control | Thay runtime; cần admin riêng |
| `CONFIG REWRITE` | Persistence config | Ảnh hưởng file config khi được phép |
| `MODULE LIST` | Inventory | Thông tin module đã nạp |
| `MODULE LOAD/UNLOAD` | Code lifecycle | Privilege cao, approval |
| `DEBUG HELP` | Internal debug surface | Không cấp cho app/monitor theo mặc định |
| `SLOWLOG GET` | Troubleshooting | Có thể chứa key/arguments, cần redaction |
| `CLIENT LIST` | Connection diagnostics | Có thể chứa tên/địa chỉ clients |
| `MONITOR` | Command stream | Overhead và data exposure đáng kể |
| `ACL LOG` | Security audit | Metadata account/commands, chỉ security/operator |
| `ACL SETUSER` | Identity management | Thay quyền, không cho app |
| `FLUSHALL` | Destructive operation | Không có trong ứng dụng thông thường |

### 14.2. Ưu tiên API giám sát chuyên biệt

Nếu hệ thống observability chỉ cần memory và OPS, nên thu số liệu qua exporter/agent với danh tính đọc tối thiểu hoặc qua service giám sát đã lọc output, **không** cấp user monitor `+@all` để nó tự đọc mọi thứ.

### 14.3. Tránh lẫn lộn Redis quyền đọc với cloud quyền điều hành

Một người dùng không được `CONFIG SET` trong Redis nhưng có quyền thay image của StatefulSet, cloud parameter group hoặc Kubernetes Secret thì vẫn có thể thay hành vi hệ thống. Security review phải bao gồm cả **RBAC của control plane**, không chỉ file ACL của Redis.

## 15. Giám sát hành vi bị từ chối: ACL LOG và những giới hạn audit

Một chính sách ACL tốt cần bằng chứng rằng lệnh quản trị không được sử dụng bởi danh tính ứng dụng. Redis cung cấp `ACL LOG` để xem một số sự kiện **xác thực hoặc phân quyền thất bại**.

### 15.1. Đọc những sự kiện bị từ chối

Từ tài khoản security/operator đủ quyền:

```redis
ACL LOG 20
```

Những mục có thể giúp trả lời:

- User nào bị từ chối?
- Lệnh hoặc key/channel pattern nào liên quan?
- Lỗi do authentication, command privilege hay key access?
- Client address, timestamp và số lần lặp có gì đáng chú ý?

Chính xác các fields và cách tích lũy sự kiện phụ thuộc Redis version. **Không coi ACL LOG là audit ledger bền vững**. Nó có giới hạn retention/số mục, có thể mất khi process restart và thường không ghi lại mọi command quản trị **thành công**.

### 15.2. Không reset log tùy tiện

`ACL LOG RESET` có thể xóa lịch sử sự kiện trong ACL log của server. Đây là thao tác quản trị nhạy cảm đối với incident analysis; không cho monitoring exporter tự reset chỉ để giữ dashboard “sạch”.

Trước khi thay đổi retention/clear log trong production phải bảo đảm đã xuất dữ liệu cần giữ theo chính sách bảo mật và có audit trail bên ngoài.

### 15.3. Phân biệt ACL LOG, SLOWLOG, MONITOR và audit record

| Nguồn | Cho biết điều gì? | Không nên hiểu thành |
|---|---|---|
| `ACL LOG` | Các lần authentication/authorization bị từ chối | Bản ghi đầy đủ tất cả lệnh thành công |
| `SLOWLOG` | Lệnh chạy lâu hơn threshold trên server | Log tất cả truy cập; có thể chứa args nhạy cảm |
| `MONITOR` | Luồng lệnh được nhìn thấy khi quan sát trực tiếp | Nhật ký chuẩn không tốn overhead hoặc bất biến |
| Redis server log | Sự kiện vận hành, startup, failure, warnings | Audit business transactions đầy đủ |
| Deployment/IaC audit | Ai phê duyệt/thay file, module, config | Dấu vết của mọi command Redis qua socket |
| Managed cloud audit log | Ai gọi API nhà cung cấp, tùy dịch vụ | Bằng chứng mọi key/Redis command thay đổi |

Nếu tổ chức cần lưu đầy đủ ai đã thay đổi privileged config/module, cần **kiểm soát điểm thực thi thay đổi** (automation gateway/change tool), log có chữ ký/quyền bất biến phù hợp, và đối chiếu drift sau triển khai. Không thay bằng việc bật MONITOR liên tục trên production.

### 15.4. Thiết kế alert cho tín hiệu ACL

Các tín hiệu nên xem xét:

- User `course-api` liên tục bị từ chối `CONFIG`/`MODULE`/`DEBUG`.
- Nhiều lần `NOAUTH`/`WRONGPASS` sau triển khai.
- Có user mới xuất hiện ngoài danh sách được duyệt.
- Rule `+@all` hoặc key pattern `~*` được thêm ngoài change window.
- Managed policy chuyển từ disabled sang enabled cho module/debug.
- Config drift ở `enable-...`, bind, ACL, TLS, snapshot settings.

**Một lần NOPERM có thể là bug deploy hoặc thử nghiệm được duyệt**; cần correlate với release, actor và source address trước khi kết luận bị tấn công. Không bỏ qua lỗi liên tục vì tưởng đó chỉ là warning nhỏ.

## 16. Phân quyền cho ứng dụng Java và quản lý credentials

Một Java service thông thường nên dùng **named Redis ACL account**, không dùng default admin. Ví dụ cấu hình Spring Boot 3.x (minh họa, kiểm tra theo phiên bản):

```yaml
spring:
  data:
    redis:
      host: redis.internal
      port: 6379
      username: ${REDIS_APP_USER}
      password: ${REDIS_APP_PASSWORD}
      ssl:
        enabled: true
```

Trong file Markdown thực, hai tham chiếu `REDIS_APP_USER`/`REDIS_APP_PASSWORD` phải được resolve từ môi trường/secret provider ở thời gian chạy; không commit secret literal vào repository. Cấu hình TLS của Redis phải được triển khai thật ở server/network, không chỉ bật ở client.

### 16.1. Mỗi service chỉ có quyền đủ cho data model

| Java component | Ví dụ commands cần | Key namespace ví dụ |
|---|---|---|
| Course catalog API | GET, SET, EXPIRE, TTL | `cache:course:*` |
| Student progress service | HGET, HSET, HINCRBY, EXPIRE | `progress:*` |
| Ranking service | ZADD, ZRANGE, ZSCORE | `leaderboard:*` |
| Event publisher | XADD, XLEN | `stream:course:*` |
| Stream worker | XREADGROUP, XACK, XAUTOCLAIM (khi cần) | `stream:course:*` |
| Monitoring agent | PING, INFO và một số read-only admin phù hợp | Không cần quyền data keys tổng quát |

Mỗi component còn có thể cần commands nền như `HELLO`, `CLIENT SETNAME`, `SELECT` (không áp dụng chọn DB tương tự trong Cluster), hoặc `COMMAND` tùy library. **Không tự mở cả @admin** khi connection bootstrap gặp NOPERM: dùng logs, `ACL DRYRUN` và tài liệu client để cấp đúng subcommand/behavior.

### 16.2. Java client không tự động là security boundary

```text
Java Repository API: only GET/SET
                 |
         redisCommands (powerful user)
                 |
       Redis server: +@all ~*
```

Việc interface Java chỉ định nghĩa GET/SET không thay đổi đặc quyền server của credential. Nếu library bị lạm dụng hoặc có code path mới, Redis vẫn cho phép những lệnh quản trị ngoài interface. Phải enforce ACL **tại Redis**.

### 16.3. Secret rotation không phá availability

Một runbook rotation cần:

1. Phát hành credential mới qua secret manager/ACL theo policy.
2. Bảo đảm server chấp nhận credential mới.
3. Rollout Java instances theo batch, kiểm tra reconnect.
4. Xác minh không còn clients sử dụng credential cũ.
5. Thu hồi secret cũ, theo dõi AUTH failures.
6. Kiểm tra failover đến replica/new primary cũng nhận ACL config phù hợp.

Không thay password rồi restart toàn bộ Java instances đồng thời mà không kiểm tra pool/reconnect, vì có thể gây downtime hoặc reconnection stampede.

### 16.4. Không truyền secret vào log hay exception

Trong Java, tuyệt đối tránh log toàn bộ Redis URL nếu chứa password; không in env vars/secret values trong test reports. Với TLS client certificates, bảo vệ private keys và rotate như credentials riêng. Logs có thể chứa key names gắn học viên/tenant; cần redaction và giới hạn retention.

## 17. Sentinel, Redis Cluster và phạm vi của ACL/ADMIN

### 17.1. Standalone và replication

Trong standalone primary–replica, named ACL users cần được áp dụng đúng cho app/monitor trên các nodes liên quan. Redis replication có thể chuyển một số trạng thái security/ACL theo cách Redis version cấu hình, nhưng **không mặc định mọi file ACL hoặc secret trên mọi host đều đã hội tụ an toàn**. Kiểm thử trên primary và replica sau restart/failover.

Nếu admin cấp quyền CONFIG nhầm cho client đọc replica, replica có thể có những thay đổi local hoặc thao tác làm lệch hệ điều hành, dù nó không phải primary hiện hành. Role replica không đồng nghĩa Redis process không có bề mặt quản trị nguy hiểm.

### 17.2. Sentinel là control plane riêng

Sentinel process thường dùng cổng riêng và có commands `SENTINEL ...`, discovery và failover. Trong triển khai có ACL/password, phải tách:

- Redis data user của Java.
- Sentinel discovery user nếu cần, đủ quyền hỏi topology.
- Sentinel-to-Redis credentials cho monitoring/replication/failover.
- Operator identity để thay cấu hình Sentinel.

Không dùng một credential ứng dụng toàn quyền trên cả Sentinel và Redis data nodes chỉ để giảm số lượng secret. Một tài khoản có quyền gọi `SENTINEL FAILOVER` không nên là account của HTTP API.

### 17.3. Redis Cluster có nhiều primary với ACL policy thống nhất

Redis Cluster sharding theo slots. Key patterns của Redis ACL được kiểm tra trên **từng node xử lý command**; một account chỉ có quyền data keys ở node A không tự tạo quyền ở B/C. Khi client nhận `MOVED` và kết nối một primary khác, nó phải xác thực với credential phù hợp ở node mới.

Kiểm thử:

1. Bootstrap từ nhiều Cluster seed nodes.
2. Xác nhận cùng policy allow/deny trên từng primary/replica candidate.
3. Sau failover, promoted replica có quyền app giống policy mong đợi.
4. CLI/client không fallback sang default admin khi MOVED/reconnect.
5. Mọi node dùng TLS/ACL/announce settings tương thích.

**Một node bị cấu hình yếu là đường vào toàn bộ dữ liệu/shard nó nắm giữ**, dù các nodes khác có ACL tốt. Infrastructure automation nên kiểm tra compliance theo **từng node**, không lấy một sample node làm chứng cứ cho toàn cluster.

### 17.4. Managed Redis: RBAC trên control plane

Trong managed Redis, Redis users có thể chỉ quản lý data commands, còn cấu hình/module/diagnostic được khóa ở control plane của provider. Cần kiểm toán cả:

- Ai có quyền thay network exposure/TLS/ACL trong cloud console.
- Ai có quyền tạo/restore snapshot hay thay parameter group.
- Ai có quyền upload modules/plugins nếu sản phẩm hỗ trợ.
- Ai có quyền thay topology, restart instance hoặc failover thủ công.

**Một Redis ACL user không thể giới hạn một cloud IAM user toàn quyền.** Phân tách vai trò ở cả hai tầng.

## 18. Bài kiểm tra negative authorization an toàn trong lab

Mục tiêu là xác nhận user ứng dụng **không có quyền quản trị** mà không gây gián đoạn service. Không dùng production hoặc môi trường có dữ liệu người khác.

### 18.1. Chuẩn bị Redis lab local

Người học có thể khởi động Redis bản phù hợp **trên một port riêng không trùng production**, chỉ nghe localhost, với thư mục dữ liệu riêng. Đảm bảo account admin lab đã có trước khi thay user. Ví dụ:

```bash
mkdir -p /tmp/redis-security-lab
redis-server --port 16379 --bind 127.0.0.1 --protected-mode yes --dir /tmp/redis-security-lab --save "" --appendonly no
```

**Điều kiện:** máy lab Linux/macOS/WSL có binary Redis, cổng 16379 còn trống. Lệnh chỉ là hướng dẫn người học; bài STEP 4 này **không thực thi** Redis hay tạo file ngoài cặp bài được giao. Không dùng cấu hình persistence disabled trong production.

### 18.2. Cấu hình user chỉ trong lab

Vào `redis-cli -p 16379` bằng admin session trong môi trường cô lập:

```redis
ACL SETUSER course-api reset on >REPLACE_WITH_LONG_RANDOM_SECRET ~course:* +ping +get +set +hget +hset +ttl +expire
ACL GETUSER course-api
```

Chỉ sử dụng secret được tạo bằng công cụ bí mật phù hợp cho lab. Nếu dùng nguyên placeholder làm password thật thì đó là anti-pattern. Không gửi các dòng chứa secret thật vào ticket, screenshots hay Git. Trong production, các thay đổi ACL phải đi theo config/change process.

### 18.3. Kiểm chứng quyền bằng ACL DRYRUN

Từ admin connection, chạy:

```redis
ACL DRYRUN course-api GET course:42
ACL DRYRUN course-api SET course:42 published
ACL DRYRUN course-api GET another:secret
ACL DRYRUN course-api CONFIG GET maxmemory
ACL DRYRUN course-api CONFIG REWRITE
ACL DRYRUN course-api MODULE LIST
ACL DRYRUN course-api DEBUG HELP
ACL DRYRUN course-api FLUSHALL
ACL DRYRUN course-api ACL SETUSER intruder on
```

**Quan trọng:** đây là `ACL DRYRUN`, không phải thực thi `CONFIG REWRITE`, `FLUSHALL` hay thay ACL user thật. Thử nghiệm negative trên Redis 7+ có hỗ trợ DRYRUN; nếu bản cũ không hỗ trợ, kiểm tra ACL rules bằng cách đọc/đối chiếu cấu hình, hoặc chỉ thử **một command đọc không được cấp** ở user test, không dùng destructive admin commands.

### 18.4. Kiểm tra positive flow

Đăng nhập bằng user app trên một connection riêng rồi kiểm tra:

```redis
SET course:42 published
GET course:42
TTL course:42
```

Đảm bảo các commands trong namespace cho phép chạy được. Có thể dùng `ACL WHOAMI` để kiểm tra user hiện hành **nếu account có đủ quyền chạy lệnh này**; nếu không, xác minh bằng connection credentials và logs. Không cấp user toàn quyền chỉ để gọi WHOAMI.

### 18.5. Tách khỏi admin session

Một lỗi lab thường gặp là thử `ACL DRYRUN` bằng admin rồi quên thực sự kết nối với user `course-api`, sau đó kết luận app có quyền hạn chế vì test “GET course:42 thành công”. Cần có **hai connections độc lập**, một cho setup/readback policy và một cho positive tests bằng user hạn chế.

### 18.6. Dọn lab

Chỉ dừng Redis process/terminal do bạn tạo. Nếu dọn test keys/users, xác nhận rõ endpoint lab; không chạy `FLUSHALL` trên máy có dữ liệu công việc và không copy file secret vào báo cáo thực hành.

## 19. Thiết kế kiểm thử đa tầng cho CONFIG/MODULE/DEBUG

### 19.1. Ma trận kiểm thử quyền theo vai trò

| Hành động | App | Monitor | Operator thường | Break-glass |
|---|---|---|---|---|
| GET/SET trên key app | Cho phép theo namespace | Không cần | Tùy nhiệm vụ, thường không | Có thể dưới approval |
| INFO stats | Chỉ nếu app cần | Cho phép giới hạn | Cho phép | Cho phép |
| CONFIG GET | Không | Tùy policy, thường không | Có thể chỉ READ | Theo runbook |
| CONFIG SET | Không | Không | Qua change process, có thể tách account | Chỉ khi được phê duyệt |
| CONFIG REWRITE | Không | Không | Đặc quyền cao | Khi cần và có rollback |
| MODULE LIST | Không | Có thể read-only inventory | Có thể theo audit | Có thể |
| MODULE LOAD/UNLOAD | Không | Không | Deployment service có phê duyệt | Khẩn cấp rất hạn chế |
| DEBUG | Không | Không | Không theo mặc định | Chỉ trường hợp đặc biệt, cấp server permit |
| ACL SETUSER/LOAD | Không | Không | Security IAM automation | Khẩn cấp có audit |
| FLUSHALL/SHUTDOWN | Không | Không | Không trong thao tác hằng ngày | Chỉ runbook |

**Dấu “có thể” là quyết định tổ chức**, không phải command bắt buộc phải mở. Quyền break-glass nếu được thiết kế còn phải hạn chế thời gian, endpoint và audit.

### 19.2. Kiểm thử tác động phụ bằng môi trường cô lập

Đối với một thay đổi thực sự cần thiết như bật AOF hoặc nâng module, test ở staging trước:

1. Redis version/module version giống production.
2. Keyspace/payload/hotkey tương đương hoặc scale factor được công bố.
3. Primary–replica/Cluster topology phù hợp.
4. Snapshot/restore và rollback được xác nhận.
5. Đo connection errors, p95/p99, memory, persistence status.
6. Verify ACL state sau restart/failover.

Không cần “chạy DEBUG SEGFAULT để chứng minh ACL chặn được” nếu có thể kiểm tra bằng DRYRUN. Các bài negative tests nên tránh tạo side effect.

### 19.3. Policy drift detector

Một hệ thống kiểm tra định kỳ có thể so **expected policy** với **observed policy**:

```text
Expected:
  course-api: GET/SET/HGET/HSET/EXPIRE/TTL on course:*
  Redis module runtime loading disabled
  Redis debug command disabled

Observed:
  ACL GETUSER course-api
  approved Redis config snapshot
  deployment manifest / image digest

If changed:
  alert --> security review --> explain drift --> rollback if unauthorized
```

Không lưu nguyên secret/user hashes vào logs. Việc đọc cấu hình/audit cũng phải dùng identity ít quyền, thời gian định kỳ hợp lý và format có thể so sánh theo version.

## 20. Runbook khi phát hiện dấu hiệu quyền quản trị bị lạm dụng

### 20.1. Tín hiệu sự cố

- `ACL LOG` ghi user application bị từ chối CONFIG/MODULE/DEBUG liên tiếp.
- ACL user mới bất thường hoặc permission rộng bất ngờ xuất hiện.
- Redis config drift ngoài window triển khai.
- Một module/version không thuộc inventory được phê duyệt.
- Redis process restart/crash, persistence/replication thay đổi không có ticket.
- Một Java deployment bị lộ secret hoặc logs chứa credentials.

### 20.2. Quy trình phòng vệ theo thứ tự

1. **Xác minh phạm vi:** xác định node/cluster, time range, account và command categories liên quan.
2. **Giới hạn thiệt hại:** cô lập đường truy cập nghi vấn bằng firewall/RBAC/credential revocation theo incident plan; đánh giá ảnh hưởng tới services trước khi khóa user.
3. **Bảo toàn chứng cứ:** thu server logs, ACL LOG hiện có, config/IaC history, cloud audit và metrics; không reset logs ngay.
4. **Kiểm tra trạng thái:** so ACL users, command categories, protected flags, module inventory, topology, persistence với approved baseline.
5. **Khôi phục:** roll back thay đổi không được phê duyệt qua automation/runbook; nếu nghi process/image bị xâm nhập, build lại từ artifact tin cậy và restore dữ liệu đã xác minh.
6. **Rotate credentials:** app/admin/replication/TLS theo thứ tự có thể khôi phục dịch vụ, loại bỏ tài khoản cũ.
7. **Đánh giá dữ liệu:** tìm các keys bị thay đổi, mất/xóa, module tác động, backup integrity, replica convergence và business reconciliation.
8. **Postmortem:** root cause, scope ACL, missing controls, alerting gaps, timeline, hành động phòng ngừa.

### 20.3. Không phản ứng bằng lệnh phá hoại khi chưa hiểu hệ

Chạy `FLUSHALL`, `DEBUG`, `CLUSTER RESET`, đổi role tùy ý hoặc reset mọi credential cùng lúc có thể xóa evidence và làm outage nghiêm trọng hơn. **Ưu tiên cô lập quyền truy cập và thu thập read-only evidence**, sau đó mới thay topology/persistence theo kế hoạch.

### 20.4. Rủi ro từ tài khoản giám sát bị cấp quá rộng

Nếu monitoring exporter vô tình dùng root/admin account và bị lộ token, kẻ lạm dụng có thể có quyền CONFIG/MODULE/DEBUG dù exporter chỉ gọi INFO. Hành động khắc phục không chỉ là thêm firewall, mà còn:

- tách read-only monitor identity;
- loại credential admin khỏi cấu hình exporter;
- giới hạn network path;
- rotate secret và xác minh ACL DRYRUN;
- triển khai alert cho admin command attempts.

### 20.5. Biện pháp liên tục

Rà soát định kỳ accounts không còn sử dụng, secrets hết hạn, host/network exposure, module inventory, ACL policy drift và backup restore. Những thay đổi hợp lệ nhưng không được ghi nhận là một loại **configuration drift** cần xử lý trước khi trở thành sự cố.

## 21. Bài thực hành và tình huống có đáp án định hướng

Tất cả bài thực hành dùng **tình huống giả định hoặc Redis lab riêng**. Khi lệnh ví dụ xuất hiện bên trong `ACL DRYRUN`, nó chỉ là kiểm tra quyền, không được lấy phần đối số nguy hiểm chạy riêng trên Redis production. Những thay đổi ACL/runtime thật cần được phê duyệt.

### Bài 1 — Phân loại commands theo blast radius

Cho danh sách: `GET`, `HSET`, `CONFIG REWRITE`, `MODULE LOAD`, `DEBUG HELP`, `FLUSHALL`, `ROLE`, `ACL SETUSER`.

**Yêu cầu:** chia thành nghiệp vụ, chẩn đoán/quan sát, và quản trị rủi ro cao.

**Đáp án:** GET/HSET thường phục vụ nghiệp vụ nhưng vẫn cần key pattern; ROLE là đọc topology; CONFIG REWRITE, MODULE LOAD, DEBUG, FLUSHALL, ACL SETUSER có bề mặt quản trị hoặc nguy cơ cao. DEBUG HELP không nhất thiết gây crash, nhưng việc cấp họ DEBUG có thể mở nhánh nguy hiểm.

### Bài 2 — Vì sao GET cần giới hạn key namespace?

User app được `+get ~*` và không được CONFIG/MODULE/DEBUG.

**Yêu cầu:** policy đã đủ bảo vệ dữ liệu học viên không?

**Đáp án:** chưa. App có thể GET key nhạy cảm của service/tenant khác. Dùng allowlist key prefixes như `~cache:course:*` và xác minh business authorization ở Java.

### Bài 3 — CONFIG SET có bền qua restart không?

Operator thay một Redis setting qua `CONFIG SET` trong môi trường staging, nhưng deployment lần sau dùng file config cũ.

**Yêu cầu:** có thể xảy ra trạng thái nào?

**Đáp án:** runtime thay đổi ngay nhưng sau restart có thể quay về giá trị trong desired config; nếu đã CONFIG REWRITE và được phép, file có thể được cập nhật. Cần so desired với effective config và thực hiện qua change management.

### Bài 4 — CONFIG RESETSTAT có phá dữ liệu không?

Một exporter có quyền `CONFIG RESETSTAT` và chạy định kỳ.

**Yêu cầu:** nguy cơ chính là gì?

**Đáp án:** có thể reset thống kê làm dashboard/delta tính sai, gây mất continuity khi điều tra sự cố; không nên cấp cho exporter chỉ cần INFO.

### Bài 5 — MODULE LOAD và startup module

Redis đang có `enable-module-command no`, nhưng image production chứa cấu hình nạp module khi startup.

**Yêu cầu:** có thể kết luận không có native module nào chạy không?

**Đáp án:** không. Switch runtime không thay quyền của deployment image/startup config. Cần kiểm soát module artifact, config, file system, version và inventory.

### Bài 6 — DEBUG không dành cho health check

Nhóm vận hành muốn kiểm tra Redis có còn healthy bằng cách cho probe gọi DEBUG định kỳ.

**Yêu cầu:** đề xuất cách khác.

**Đáp án:** dùng PING/INFO/ROLE và latency/slowlog phù hợp với ACL đọc tối thiểu, kết hợp probe data path ở namespace lab. Không đưa DEBUG vào probe.

### Bài 7 — Cấp READ access riêng cho CONFIG

Observer cần lấy cấu hình memory, operator không muốn cho sửa. Có người đề nghị cấp `+config`.

**Đáp án:** rủi ro vì mở cả họ CONFIG; trên các bản hỗ trợ ACL subcommand có thể cân nhắc `+config|get`, nhưng vẫn là quyền đọc nhiều cấu hình. Tốt hơn nếu có exporter đã lọc những thông số cần.

### Bài 8 — DRYRUN cho lệnh phá hoại

```redis
ACL DRYRUN course-api FLUSHALL
ACL DRYRUN course-api CONFIG SET maxmemory 1gb
```

**Yêu cầu:** có xóa dữ liệu hoặc sửa maxmemory thật không? Kết quả chờ đợi với app least privilege?

**Đáp án:** không thực thi commands được mô phỏng. Rule app ở phần 8 từ chối cả hai. Chỉ tài khoản admin có quyền ACL DRYRUN mới thực hiện kiểm tra này.

### Bài 9 — Chặn MODULE nhưng không chặn FLUSHALL

Một policy có `-module -debug -config +@all` theo thứ tự/hiệu lực được server phân tích.

**Yêu cầu:** có nên chấp nhận vì đã chặn ba nhóm nổi bật?

**Đáp án:** không. Phải đánh giá cả FLUSHALL/SHUTDOWN/ACL/CLUSTER và key writes. Rule ACL có tính thứ tự nên cần xác minh trạng thái cuối bằng `ACL GETUSER`/`ACL DRYRUN`. Ưu tiên allowlist từ reset.

### Bài 10 — Vì sao MONITOR không phải audit an toàn?

Nhóm định bật MONITOR 24/7 để ghi lại mọi Redis command và gửi vào log tập trung.

**Đáp án:** rủi ro overhead, data exposure, bảo mật keys/arguments và không bảo đảm immutable full audit. Ưu tiên change gateway/IaC audit, ACL LOG cho deny events và telemetry đã lọc.

### Bài 11 — Mất quyền app sau rotation

Secret Java được rotate nhưng một số pods còn sử dụng credential cũ; Redis báo nhiều AUTH failures.

**Yêu cầu:** đề xuất trình tự an toàn hơn.

**Đáp án:** giai đoạn overlap credentials được phép, rollout từng batch, xác minh reconnect và số clients còn dùng secret cũ, rồi mới revoke, sau đó audit. Không reset hàng loạt cùng lúc.

### Bài 12 — Không được dùng default user trên mọi dịch vụ

Ba services course, progress và events đều dùng cùng account có `+@all ~*`.

**Đáp án:** một service bị lộ credential có thể tác động cả dữ liệu và admin plane. Tách accounts theo service, key patterns và commands; monitor/operator có identities riêng, disable default theo runbook khi đã chuyển thành công.

### Bài 13 — Observer cần INFO

Monitoring agent chỉ lấy memory, CPU, commandstats và trạng thái replica.

**Yêu cầu:** có cần CONFIG SET, MODULE LOAD, DEBUG hoặc FLUSHALL không?

**Đáp án:** không. Cấp quyền đọc số liệu tối thiểu, cấu hình exporter giới hạn field output và kiểm tra khả năng tiết lộ metadata.

### Bài 14 — Phân quyền bị lệch sau failover

Java có quyền SET trên Redis primary A, nhưng sau failover replica B được promote, client nhận NOPERM.

**Yêu cầu:** root cause có thể là gì?

**Đáp án:** policy/credentials ở B khác A, sai ACL persisted state, secret management/replication hoặc user client fallback. Kiểm tra ACL policy trên từng node/HA candidate và startup state; không mở +@all để chữa nhanh.

### Bài 15 — Cluster có ba primary và một node yếu

Redis Cluster nodes A/B/C. A có app user least privilege; B/C còn dùng default user toàn quyền.

**Đáp án:** Cluster không có security posture đồng đều. Client redirect sang B/C có thể dùng quyền rộng, tạo chỗ yếu. Cần policy được triển khai/test đồng nhất từng node.

### Bài 16 — Module update yêu cầu downtime?

Một tính năng phụ thuộc native module cần upgrade version.

**Yêu cầu:** những điều phải kiểm tra trước khi MODULE UNLOAD/LOAD?

**Đáp án:** compatibility Redis version/module, persistence/restore, data types/commands, replication/failover, clients, artifact provenance, backup và rollback. Nếu managed service không cho, dùng control plane quy định.

### Bài 17 — Bật enable-debug-command chỉ để chẩn đoán?

Operator muốn bật DEBUG ở production vì một lỗi p99, trong khi SLOWLOG/INFO và traces chưa được thu thập.

**Đáp án:** chưa đủ lý do. Thu thập công cụ quan sát an toàn trước; tái hiện staging; chỉ bật DEBUG khi có runbook/vendor guidance, approval, ACL và thời hạn hẹp.

### Bài 18 — Tài khoản đọc CONFIG có an toàn tuyệt đối?

Một account chỉ có `+config|get`.

**Yêu cầu:** có thể chia credential này cho mọi developer không?

**Đáp án:** không. Config metadata có thể lộ network/persistence/security posture; phải giới hạn người dùng và không coi subcommand GET là miễn mọi rủi ro.

### Bài 19 — ACL LOG trống có nghĩa không ai chạy CONFIG?

Một operator đã đổi config thành công theo quy trình, nhưng `ACL LOG` không có event.

**Đáp án:** ACL LOG chủ yếu ghi các sự kiện bị từ chối, không phải audit đầy đủ mọi command thành công. Cần đối chiếu change log, IaC history, console/API audit và effective config.

### Bài 20 — Phản ứng khi xuất hiện user bất thường

Hệ thống cảnh báo account `course-api` bị từ chối CONFIG nhiều lần; đồng thời một user mới được tạo trong ACL list ngoài change window.

**Yêu cầu:** viết runbook 6 bước không gây mất chứng cứ.

**Đáp án định hướng:** xác định source/actor/timeline; giới hạn truy cập credential nghi vấn; giữ ACL LOG/server logs/config snapshots/cloud audit; so expected vs observed ACL/modules/config; restore qua approved automation và rotate secrets; kiểm tra dữ liệu/replication, ghi incident report. Không chạy FLUSHALL hoặc xóa ACL LOG để “dọn dẹp”.

## 22. Câu hỏi tự kiểm tra

1. Tại sao tài khoản Redis của ứng dụng không nên dùng cùng danh tính với operator?
2. Redis `CONFIG GET` và `CONFIG SET` có giống nhau về side effects và thông tin có thể lộ không?
3. `CONFIG SET` có luôn tồn tại sau restart không? Phụ thuộc vào những yếu tố nào?
4. `CONFIG REWRITE` khác với một thay đổi chỉ tồn tại ở runtime như thế nào?
5. Tại sao `CONFIG RESETSTAT` có thể ảnh hưởng việc phân tích incident dù không xóa dữ liệu nghiệp vụ?
6. Bảo vệ `CONFIG SET` ở Redis ACL có chặn được cloud IAM admin thay parameter group không?
7. Tại sao `MODULE LOAD` nhạy cảm hơn nhiều so với GET trên một key?
8. `MODULE LIST` có rủi ro tiết lộ thông tin gì?
9. Vì sao cần kiểm tra signature/checksum và provenance của module?
10. `enable-module-command no` có thay mọi kiểm soát module startup không?
11. Nếu module được nạp thành công ở primary A, tại sao vẫn cần kiểm tra replicas, persistence và restore?
12. Tại sao không cấp `DEBUG` cho monitoring exporter?
13. Redis `SLOWLOG` đo điều gì? Nó có thay thế DEBUG cho mọi ca chẩn đoán không?
14. Vì sao lệnh đọc thông tin như INFO/CLIENT LIST cũng cần phân quyền và redaction?
15. Trong Redis ACL, khác nhau giữa command allowlist và key pattern là gì?
16. Rule `~course:*` có tự kiểm tra học viên được đọc course nào không?
17. Tại sao `+@all -@dangerous` chưa phải least privilege?
18. Các ACL categories có cần xác minh theo phiên bản Redis/module hay không?
19. Trên các version hỗ trợ, `+config|get` khác `+config` thế nào?
20. Vì sao quyền `+config|get` vẫn có thể nhạy cảm với metadata?
21. `ACL CAT dangerous` và `COMMAND INFO` phục vụ mục đích gì?
22. Redis 7+ `ACL DRYRUN` giúp kiểm thử lệnh nguy hiểm mà không chạy side effect như thế nào?
23. Ai nên có quyền chạy `ACL DRYRUN` trong môi trường quản trị?
24. Cần kiểm thử NOPERM của application bằng người dùng thật hay chỉ nhìn file config là đủ?
25. Vì sao `ACL SETUSER default off` nếu thực hiện sai thứ tự có thể gây lockout?
26. Redis `requirepass` có đáp ứng phân quyền theo từng service/command/key không?
27. `enable-protected-configs`, `enable-debug-command` và `enable-module-command` thuộc lớp bảo vệ nào?
28. Vì sao các tùy chọn Redis protected switches phải kiểm tra theo phiên bản?
29. Protected mode có thay thế firewall, TLS hoặc ACL không?
30. Nếu Redis chỉ lắng nghe private IP, có còn cần user least privilege không?
31. Credential bị leak qua Redis URL trong log có thể dẫn đến hậu quả nào?
32. Tài khoản Pub/Sub nên được cấp channels `&*` mặc định hay pattern hẹp?
33. Bề mặt nguy hiểm của `CLIENT PAUSE` và `CLIENT KILL` là gì?
34. Vì sao `FLUSHALL` vẫn phải chặn nếu CONFIG/MODULE/DEBUG đã bị chặn?
35. Quyền `EVAL` hoặc `FUNCTION LOAD` cần được đánh giá khác GET/SET ra sao?
36. Vì sao monitoring exporter không nên chạy `MONITOR` thường trực ở production?
37. `ACL LOG` có ghi lại đầy đủ mọi command quản trị thành công không?
38. Những nguồn audit nào khác cần kết hợp để điều tra thay đổi config/module?
39. Redis ACL có chặn được một developer có quyền thay container image chứa module không?
40. Vì sao mỗi Redis Cluster node phải áp dụng policy bảo mật thống nhất?
41. Khi Redis replica được promote, những yếu tố ACL/credentials nào cần kiểm chứng?
42. Redis Sentinel control plane dùng ACL/credentials giống hệt Redis data plane có bắt buộc không?
43. Vì sao không mở +@all khi Java client báo NOPERM trong bước HELLO/CLIENT SETNAME?
44. Khi rotate secrets, cần trình tự nào để tránh lockout và mất kết nối hàng loạt?
45. Các negative authorization tests nào có thể dùng ACL DRYRUN thay cho thao tác thật?
46. Nếu `ACL LOG` có nhiều NOPERM CONFIG nhưng chưa có lỗi business, có nên bỏ qua không?
47. Vì sao module artifact không nên writable bởi process user không đáng tin?
48. Cần kiểm tra những gì sau một lần thay Redis config do automation thực hiện?
49. Khi phát hiện admin command bị lạm dụng, tại sao không nên chạy FLUSHALL hoặc RESET log để “dọn sự cố”?
50. Ba lớp kiểm soát tối thiểu nào cần tồn tại bên cạnh Redis ACL để bảo vệ CONFIG, MODULE, DEBUG?

## 23. Checklist bảo vệ Redis trong phát triển và vận hành

### 23.1. Trước khi đưa dịch vụ Java lên production

| Nhóm | Điều cần xác nhận |
|---|---|
| **Users** | App, monitor, operator, automation và break-glass có accounts riêng |
| **Default account** | Không dùng user mặc định toàn quyền cho mọi service |
| **Commands** | App chỉ có allowlist commands cần cho nghiệp vụ |
| **Keys** | Giới hạn đúng namespace, tenant logic ở tầng ứng dụng |
| **Channels** | Pub/Sub channels được scope, không dùng `&*` bừa bãi |
| **CONFIG** | App không có CONFIG GET/SET/REWRITE/RESETSTAT ngoài yêu cầu được duyệt |
| **MODULE** | Không cho app load/unload modules; inventory được kiểm tra |
| **DEBUG** | Vô hiệu/giới hạn trên server và ACL theo version |
| **Additional admin** | ACL management, FLUSHALL, SHUTDOWN, REPLICAOF/CLUSTER commands bị kiểm soát |
| **Protected switches** | `enable-...` đúng policy và phiên bản Redis |
| **Network** | Redis port chỉ mở trong mạng được phép; không lộ Internet |
| **TLS** | Encrypted traffic và certificate verification nơi cần |
| **Secrets** | Không trong Git, command-line history, HTTP logs; có rotation |
| **Config** | Redis/IaC/ACL/module artifacts được kiểm soát quyền ghi |
| **Filesystem** | Không cho app write vào Redis config, module path, snapshots |
| **Monitoring** | Read-only identity, ACL LOG/metrics với redaction |
| **HA** | ACL consistent ở replica/Cluster nodes sau failover |
| **Audit** | Change approvals, config diffs và cloud control-plane log |
| **Backups** | Snapshot/restore đã kiểm thử, lưu an toàn |

### 23.2. Checklist trước một thay đổi có đặc quyền

```text
[ ] Đã xác định node, instance, cluster, Redis version và data criticality
[ ] Đã kiểm tra command/parameter support ở bản Redis đang dùng
[ ] Đã phân loại tác động: config / code module / debug / topology / identity
[ ] Đã có approval, người chịu trách nhiệm, change window
[ ] Đã lưu baseline được phê duyệt và kế hoạch rollback
[ ] Đã kiểm thử trong staging/lab tương ứng
[ ] Đã xác nhận backups và restore path phù hợp
[ ] Đã kiểm tra primary/replica/Cluster health trước thay đổi
[ ] Đã bảo vệ credentials và artifacts
[ ] Có health/SLO/error alerts trong suốt change
[ ] Có tiêu chí dừng, người có quyền rollback và incident escalation
```

### 23.3. Checklist sau thay đổi

```text
[ ] Redis effective config giống desired config hoặc diff được chấp thuận
[ ] ACL app vẫn chặn CONFIG, MODULE, DEBUG và các admin commands khác
[ ] ACL DRYRUN positive/negative checks PASS
[ ] Module inventory/version/signature phù hợp approved artifacts
[ ] Redis server, replica/Cluster/Sentinel topology healthy
[ ] Java clients reconnect được sau restart/failover khi cần
[ ] P95/P99, errors, memory, persistence và replication trong ngưỡng
[ ] Không xuất hiện ACL user/permission ngoài danh sách đã duyệt
[ ] Audit records/change ticket có timestamp, actor, result
[ ] Secret rotation/revocation được theo dõi
[ ] Không còn credentials trong logs/artifacts ngoài phạm vi cho phép
```

### 23.4. Những tín hiệu phải cảnh báo

| Tín hiệu | Độ ưu tiên tham khảo | Hướng điều tra |
|---|---|---|
| App user có CONFIG/MODULE/DEBUG allow rule | Cao | So expected ACL, rollback grant |
| CONFIG/MODULE/DEBUG NOPERM tăng bất thường | Cao | Source client, release, credential compromise |
| ACL SETUSER/LOAD ngoài change window | Cao | Operator activity, admin compromise |
| Module mới xuất hiện không nằm trong inventory | Cao | Image, filesystem, deployment/host access |
| Protected switches bị đổi ngoài change window | Cao | Config drift, cloud audit |
| Default user được bật toàn quyền ngoài kế hoạch | Cao | ACL/config state |
| Redis data port phơi Internet | Khẩn cấp | Firewall/bind/security group |
| MONITOR/SLOWLOG output bị gửi vào log public | Cao | Data exposure, log redaction |
| Redis primary và replica có ACL policy khác nhau | Cao | Failover readiness |
| App NOPERM vì thiếu một command hợp lệ | Trung bình | Client behavior, allowlist change review |

### 23.5. Bảng quyết định nhanh cho người trực vận hành

| Bạn thấy | **Không nên làm** | Nên làm |
|---|---|---|
| Java NOPERM GET/HSET | Cấp `+@all` | Xem ACL LOG + DRYRUN, thêm đúng command/key rule |
| Java báo NOPERM CONFIG | Cho app `+config` | Xác định vì sao app đang gọi CONFIG; loại bỏ dependency |
| Module cần update | Gọi MODULE UNLOAD ngay | Review compatibility, artifact, backup, change window |
| Redis bị chậm | Mở DEBUG tùy tiện | INFO/SLOWLOG/LATENCY/traces, lab reproduction |
| ACL LOG chứa NOPERM đáng ngờ | Reset ACL LOG | Thu evidence, kiểm tra source/actor |
| App failover rồi auth lỗi | Đổi default user thành admin | So policy/secret trên node được promote |
| Muốn sửa config nhanh | CONFIG SET rồi quên | Đồng bộ IaC, approval, runtime verification |
| Không tìm được module command ở managed service | Thử bypass policy | Dùng approved provider control plane |
| Một account admin bị lộ | Xóa toàn bộ data | Contain, revoke/rotate, preserve evidence, reconcile |

## 24. Tóm tắt thiết kế đúng và tài liệu tham khảo

### 24.1. Những nguyên tắc cần nhớ

**CONFIG, MODULE và DEBUG là các bề mặt quản trị có phạm vi lớn hơn lệnh đọc/ghi dữ liệu nghiệp vụ.** Hãy đánh giá chúng theo tác động đến cấu hình, code chạy trong Redis process, dữ liệu, security posture và availability.

Trong Redis có ACL, một ứng dụng Java nên **được phép rõ từng command/key/channel cần thiết**, không mặc nhiên hưởng `+@all`. Nhóm quản trị cần tài khoản và control-plane riêng; tài khoản quan sát nên đọc đúng metadata cần dùng. Các protected switches Redis 7+ bổ sung rào chắn cấp server, nhưng không thay ACL, firewall, TLS, bảo vệ startup config hoặc cloud IAM.

Khi xác minh policy, hãy dùng **`ACL DRYRUN` và `ACL GETUSER`** trong môi trường được phép thay vì chạy những commands phá hoại để thử. Khi phát hiện nguy cơ, giữ lại chứng cứ, giảm quyền, kiểm tra config drift và khôi phục qua quy trình đã phê duyệt. Bảo vệ server Redis bao gồm bảo vệ **người có quyền chỉnh Redis bên ngoài Redis**, như tài khoản Kubernetes/cloud/CI/CD.

### 24.2. Bảng “nhu cầu → quyền phù hợp”

| Nhu cầu | Hướng phân quyền |
|---|---|
| API đọc khóa học | GET/HGET trong namespace app |
| API ghi tiến độ | HSET/HINCRBY/EXPIRE theo namespace |
| Background worker xử lý Streams | XREADGROUP/XACK/XAUTOCLAIM khi cần và key scope |
| Exporter theo dõi Redis | PING/INFO và các read-only diagnostics cần thiết |
| Xem cấu hình để điều tra | CONFIG GET/subcommand-read nếu được version/policy cho phép |
| Thay cấu hình | Operator/automation có approval, audit, rollback |
| Kiểm tra module inventory | MODULE LIST read-only nếu policy cho |
| Nạp/tháo module | Deployment/security admin với artifact verification |
| Debug nội bộ | Trường hợp đặc biệt, staging/vendor runbook |
| ACL policy changes | Identity/security automation |
| Redis Cluster/Sentinel failover | HA control plane/runbook, không phải HTTP app |
| Kiểm thử lệnh bị chặn | ACL DRYRUN/negative tests không phá hoại |

### 24.3. Tài liệu Redis chính thức

- [Redis security](https://redis.io/docs/latest/operate/oss_and_stack/management/security/) — network, authentication, ACL và các lớp bảo vệ.
- [Redis Access Control Lists](https://redis.io/docs/latest/operate/oss_and_stack/management/security/acl/) — ACL users, categories, key/channel patterns.
- [ACL SETUSER](https://redis.io/docs/latest/commands/acl-setuser/) — tạo và cập nhật quyền cho Redis ACL user.
- [ACL GETUSER](https://redis.io/docs/latest/commands/acl-getuser/) — đọc effective user rules.
- [ACL DRYRUN](https://redis.io/docs/latest/commands/acl-dryrun/) — mô phỏng authorization mà không thực thi command.
- [ACL CAT](https://redis.io/docs/latest/commands/acl-cat/) — liệt kê các ACL command categories.
- [ACL LOG](https://redis.io/docs/latest/commands/acl-log/) — những sự kiện authentication/authorization bị từ chối.
- [Redis CONFIG](https://redis.io/docs/latest/commands/config/) — họ lệnh CONFIG.
- [CONFIG SET](https://redis.io/docs/latest/commands/config-set/), [CONFIG GET](https://redis.io/docs/latest/commands/config-get/) và [CONFIG REWRITE](https://redis.io/docs/latest/commands/config-rewrite/) — cấu hình runtime và lưu cấu hình.
- [Redis MODULE](https://redis.io/docs/latest/commands/module/) và [MODULE LIST](https://redis.io/docs/latest/commands/module-list/) — quản lý module.
- [Redis DEBUG](https://redis.io/docs/latest/commands/debug/) — bề mặt lệnh debug với giới hạn bảo mật.
- [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/) và [INFO](https://redis.io/docs/latest/commands/info/) — quan sát hiệu năng và trạng thái an toàn hơn.
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/) — bảo vệ đường discovery/failover control plane.
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — topology, slots, cluster bus và failover.

**Kết luận cuối:** Không cho phép một tài khoản Redis dùng để `GET/SET` của nền tảng học tập trở thành tài khoản có thể sửa CONFIG, nạp MODULE, gọi DEBUG hoặc thay ACL/topology. Security posture đáng tin cậy phải được áp dụng **đồng nhất trên mọi node, được kiểm chứng bằng negative tests an toàn, có audit và được duy trì qua restart/failover/deployment**. Đây là cách giảm blast radius khi code lỗi, credential rò rỉ hoặc thao tác vận hành nhầm.
