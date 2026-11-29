# Nhật ký máy chủ, sự kiện khởi động và lỗi cấu hình trong Redis

## 1. Mục tiêu và tình huống thực tế

Một dịch vụ Java dùng Redis làm cache và lưu trạng thái ngắn hạn. Sau khi triển khai cấu hình Redis mới, dashboard báo `Connection refused`, API timeout và pod liên tục restart. Người vận hành chạy `redis-cli PING` nhưng không kết nối được. Liệu Redis bị thiếu RAM, lỗi cổng mạng, sai cấu hình ACL, đọc hỏng AOF hay ứng dụng đang gọi nhầm endpoint?

Khi Redis **chưa khởi động thành công**, nhiều lệnh thông thường như `INFO`, `CONFIG GET`, `SLOWLOG GET` đều **không dùng được**. Lúc này, **nhật ký của tiến trình Redis** và nhật ký của process manager/container mới là nguồn chẩn đoán chính.

Bài thuộc chương **Quan sát vận hành** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Phạm vi module bao gồm Redis String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster, Java client và chẩn đoán hiệu năng. Chủ đề này tập trung vào **server log, sự kiện khởi động, lỗi cấu hình** và cách kết hợp chúng với các tín hiệu vận hành khác.

Sau bài học, bạn có thể:

1. Phân biệt **Redis server log**, **Redis command stream**, **SLOWLOG**, **ACL LOG** và nhật ký từ Java application.
2. Xác định Redis gửi log vào **stdout/stderr, file, syslog, systemd journal hoặc hệ thống log của container**.
3. Giải thích `loglevel`, `logfile`, `daemonize` và `supervised`, tránh cấu hình khiến log mất dấu.
4. Đọc được chuỗi sự kiện điển hình từ **start process → parse config → bind ports → load RDB/AOF → ready**.
5. Phân biệt lỗi **trước khi mở cổng** với lỗi **khi đang phục vụ**.
6. Chẩn đoán lỗi file cấu hình, quyền thư mục, cổng bị chiếm, bind/TLS, ACL, RDB/AOF, memory/fork và network.
7. Tương quan log Redis với `INFO server`, `INFO persistence`, `INFO replication`, `CONFIG GET` và health check.
8. Thu thập bằng chứng đúng thời điểm trên **systemd, Docker và Kubernetes**, gồm log của container vừa crash.
9. Thiết kế cấu trúc sự kiện, cảnh báo, retention và giới hạn quyền để log hữu ích nhưng không lộ thông tin nhạy cảm.
10. Viết probe Java/Jedis và runbook phân loại lỗi, xử lý retry an toàn sau restart/failover.

> **Quy tắc an toàn:** các lệnh xem log/`INFO` dùng để quan sát. Không tự sửa cấu hình production, xóa AOF/RDB, đổi ACL, hạ mức bảo mật, mở cổng mạng hoặc kích hoạt failover chỉ để làm mất thông báo lỗi. Mọi ví dụ khởi động Redis, chỉnh file cấu hình và tạo lỗi chỉ thực hiện trên **lab cô lập**.

## 2. Redis server log là gì và không phải là gì?

**Server log** là thông điệp do tiến trình Redis phát ra trong quá trình khởi tạo và vận hành: bắt đầu lắng nghe socket, tải dữ liệu, đồng bộ replica, lưu RDB, rewrite AOF, chấp nhận client, lỗi cấu hình và các cảnh báo quan trọng.

Sơ đồ quan sát:

```text
                  Java application
                   |            |
                GET/SET       App log
                   |            |
                   v            v
               Redis node     Log platform
                   |
          +--------+---------+
          |                  |
      Server log         Runtime metrics
      startup / I/O      INFO / LATENCY /
      persistence        SLOWLOG / ACL LOG
          |                  |
          +--------+---------+
                   |
              Correlation:
          timestamp + node + role
           + deployment + event
```

Các nguồn quan sát khác nhau trả lời các câu hỏi khác nhau:

| Nguồn | Trả lời câu hỏi | Giới hạn |
| --- | --- | --- |
| **Redis server log** | Redis đã khởi động, tải dữ liệu, ghi bền, lỗi socket/replication thế nào? | Không ghi đầy đủ từng lệnh ứng dụng theo mặc định |
| `INFO server` | Redis hiện đang chạy với phiên bản, mode, uptime, process ID nào? | Không gọi được khi process chưa sẵn sàng |
| `INFO persistence` | RDB/AOF có đang chạy/lỗi, thời điểm lưu gần nhất? | Không giải thích được mọi nguyên nhân OS/file |
| `INFO replication` | Primary/replica và liên kết có khỏe không? | Không thay thế log timeline |
| `INFO clients`/`stats` | Client, traffic, errors, commands, cache behavior? | Nhiều giá trị là counter/tổng hợp |
| `SLOWLOG GET` | Những lệnh tốn thời gian thực thi trong Redis | Không đo network RTT, queueing hoặc toàn bộ startup |
| `ACL LOG` | Sự kiện vi phạm ACL/auth được Redis ghi nhận | Không phải nhật ký mọi lần đăng nhập thành công |
| `MONITOR` | Quan sát luồng lệnh gần thời gian thực | Có overhead và có thể lộ thông tin; không phải server log |
| **Application log/tracing** | Request nào gặp timeout, retry, Redis error? | Không tự cho biết root cause trong Redis |

### 2.1. Đừng nhầm Redis server log với AOF

Redis **AOF (Append Only File)** cũng được gọi là log trong tài liệu persistence, nhưng nó là **nhật ký thao tác ghi để phục hồi dữ liệu**, không phải dòng thông báo vận hành như `Ready to accept connections`.

```text
logfile /var/log/redis/redis-server.log
    -> thông báo vận hành, cảnh báo, startup, lỗi

appendonly yes
    -> dữ liệu ghi bền, được Redis replay sau restart
```

Không dùng `tail` trên AOF để suy toàn bộ diễn biến server startup, và không dùng file log vận hành để phục hồi dataset.

### 2.2. Không phải mọi Redis command đều xuất hiện trong log

Thông thường Redis không in từng `GET`, `SET` và từng response vào server log. Nếu application báo `WRONGTYPE` hoặc `NOPERM`, có thể chỉ thấy trong log client hoặc bộ đếm/ACL log, không có một dòng lỗi server tương ứng.

Do đó, **không thấy lỗi trong server log không chứng minh request thành công**. Phải phối hợp source ở client, metrics và Redis.

### 2.3. Quan sát trước khi sửa

Khi process Redis liên tục crash:
1. Lấy **startup log của lần lỗi gần nhất**.
2. Lấy status/exit reason từ process manager.
3. Ghi phiên bản Redis, đường config, thời điểm deploy và endpoint.
4. Phân loại lỗi parser, bind, persistence, ACL/TLS hay OS.
5. Chỉ sau đó mới quyết định thay cấu hình/rollback.

Restart liên tục hoặc xóa file dữ liệu có thể làm mất ngữ cảnh và tăng thiệt hại.

## 3. Redis ghi log đi đâu? File, stdout, syslog và journal

Redis có một số tham số logging cơ bản trong `redis.conf`:

```conf
loglevel notice
logfile ""
# syslog-enabled no
# syslog-ident redis
# syslog-facility local0
```

Đây là **ví dụ cấu hình**, không khẳng định mọi package và dịch vụ Redis dùng cùng giá trị; kiểm tra binary/package/deployment thực tế.

### 3.1. logfile ""

`logfile ""` hướng Redis ghi thông báo log tới **standard output**. Khi Redis được chạy foreground trong container với `daemonize no`, đây thường là lựa chọn phù hợp để Docker/Kubernetes thu stdout/stderr.

### 3.2. logfile là đường dẫn file

```conf
logfile "/var/log/redis/redis-server.log"
```

Redis sẽ cần quyền ghi vào thư mục/file tương ứng. Những lỗi thường gặp:
- Service account không có quyền.
- Thư mục chưa tồn tại.
- Filesystem read-only hoặc volume đã đầy.
- Log rotation sai làm file log tiếp tục phình to.
- Cấu hình log path khác với nơi kỹ sư đang xem.

Khi startup thất bại **ngay ở bước mở file log**, có thể phải đọc stderr/journal của process manager thay vì đợi nội dung trong chính file đó.

### 3.3. daemonize no/yes

```conf
daemonize no
```

Khi foreground, process manager giữ Redis process chính và có thể thu stdout/stderr. Với `daemonize yes`, Redis chạy nền theo cơ chế daemon ở môi trường phù hợp. Nếu đồng thời `logfile ""`, stdout của daemon có thể bị đưa tới `/dev/null`, khiến nhiều thông điệp **không xuất hiện nơi bạn mong đợi**.

Trong Docker/Kubernetes, **không tự bật `daemonize yes`** vì container thường cần PID chính chạy foreground. Trong systemd, cần cấu hình phù hợp với unit và `supervised` thay vì sao chép một file config từ mô hình init cũ.

### 3.4. syslog-enabled

Trong những môi trường Linux sử dụng syslog:

```conf
syslog-enabled yes
syslog-ident redis
syslog-facility local0
```

Các tùy chọn phải phù hợp hệ điều hành, cấu hình journald/rsyslog và log routing thực tế. Không bật syslog rồi mặc định toàn bộ log sẽ có mặt ở một file cố định như `/var/log/syslog` trên mọi distro.

### 3.5. Không phải Redis nào cũng cho phép đổi log path tại runtime

`CONFIG GET` giúp quan sát những tham số hiện hành khi Redis còn sống; một số tham số có thể chỉnh bằng `CONFIG SET`, một số chịu ràng buộc hoặc không được dịch vụ managed cho phép.

Không giả định `CONFIG REWRITE` tự ghi vào ConfigMap của Kubernetes hoặc sửa service unit. Đường cấu hình nguồn và cách khởi động vẫn là nguồn cần kiểm soát.

## 4. loglevel: chọn đủ thông tin, không tạo bão log

Các mức log phổ biến của Redis:

| Mức | Mô tả | Khi nào thích hợp |
| --- | --- | --- |
| `debug` | Thông tin chi tiết phục vụ chẩn đoán/development | Lab, phiên điều tra có thời hạn |
| `verbose` | Nhiều chi tiết hơn mức notice | Điều tra được phê duyệt |
| `notice` | Thông tin vận hành quan trọng vừa phải | Thường phù hợp làm baseline production |
| `warning` | Chỉ những cảnh báo nghiêm trọng | Khi cần giảm lượng log, phải đảm bảo signal khác |
| `nothing` | Một số bản Redis mới hỗ trợ tắt hầu hết log | Không nên dùng mặc định; kiểm tra version trước |

Lưu ý thứ tự/mức cụ thể có thể thay đổi theo phiên bản. Với Redis OSS thường gặp, `notice` là cấu hình hợp lý cho vận hành; không chuyển `debug` trên toàn cụm lúc peak traffic chỉ để bắt một lỗi.

### 4.1. Log level thấp không phải không còn sự cố

Nếu `loglevel warning`, một số thông điệp khởi động hoặc chuyển trạng thái bình thường có thể không hiện; điều đó không chứng minh Redis không restart hoặc không có failover.

Phải kết hợp:
- Process uptime.
- Container restart count.
- `INFO server`.
- Redis metrics.
- Sentinel/Cluster logs.
- Application error timeline.

### 4.2. Tăng log level có chi phí

`debug`/`verbose` tăng số message, CPU/IO, dung lượng lưu trữ và khả năng lộ tên host, địa chỉ mạng hoặc nội dung context. Một số thay đổi không cần thiết có thể khiến log volume lấp đầy ổ đĩa chứa RDB/AOF, tạo sự cố mới.

Quy trình production:
1. Chọn một instance cụ thể, thời lượng cố định.
2. Xác nhận điểm thu thập log và đủ disk/quota.
3. Chỉ tăng mức khi cần, được phê duyệt.
4. Khôi phục baseline sau điều tra.
5. Không coi server log là một kênh packet capture đầy đủ.

## 5. Nhật ký Redis thường có những phần nào?

Định dạng truyền thống của Redis server log có thể hiển thị:

```text
1234:M 29 Nov 2026 09:00:01.234 * Ready to accept connections
```

Một số yếu tố:

| Thành phần | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `1234` | PID process ghi log | Có thể thay đổi khi restart/fork |
| `M` | Vai trò Redis process (`M` master/primary, `S` replica, `C` child...) | Ký hiệu thay đổi theo nơi phát message |
| Timestamp | Thời gian message được phát | Timezone/định dạng phụ thuộc môi trường |
| `*` / `#` / `.` / `-` | Ký hiệu độ ưu tiên/log level truyền thống | Không dựa vào một ký hiệu để định nghĩa mọi severity phiên bản |
| Nội dung | Sự kiện server đang mô tả | Cần đọc toàn dòng và ngữ cảnh trước/sau |

Đây chỉ là ví dụ **dựng để minh họa**, không phải log thực từ máy cụ thể. Container platform có thể thêm timestamp, pod name hoặc JSON envelope.

### 5.1. Role letter chưa phải bằng chứng primary của toàn hệ thống

Một dòng có `M` phản ánh vai trò process tại **thời điểm log**; sau Sentinel failover hoặc Cluster promotion, node có thể đổi vai trò. Không dùng một message startup cũ để kết luận endpoint hiện là primary.

### 5.2. PID không nhất thiết ổn định

Redis process được restart có thể nhận PID khác, nhưng container có thể luôn thấy Redis PID 1. Vì vậy, một PID giống nhau qua lần tái tạo pod **không chứng minh không restart**. Dùng cả container ID/restart count, `run_id` và uptime.

### 5.3. Phân biệt thời gian event với thời gian thu thập

Collector có thể nhận log muộn vì network/queue. Khi dựng timeline sự cố, ghi:
- Timestamp Redis phát log.
- Timestamp collector nhận.
- Timezone và đồng bộ đồng hồ giữa host.
- Container/pod/node identity.
- Deployment/config revision.

Không so hai hệ thống chưa đồng bộ giờ rồi kết luận “client lỗi trước server crash” từ một sai lệch vài giây.

## 6. Chuỗi khởi động Redis: các giai đoạn quan sát

Một startup Redis thường trải qua các nhóm bước, nhưng **thứ tự và cách log cụ thể thay đổi theo phiên bản, mode, persistence và deployment**:

```text
Process manager chạy Redis
          |
          v
Đọc tham số / file cấu hình
          |
          v
Khởi tạo Redis server
          |
          v
Bind port/TLS/Unix socket
          |
          v
Đọc hoặc khôi phục dataset (RDB/AOF)
          |
          v
Khởi tạo replication/Cluster/Sentinel (nếu có)
          |
          v
Ready to accept connections
          |
          v
Runtime: client traffic, persistence, failover...
```

Không phải cứ thấy `Server initialized` là dataset đã được load xong. Một số log “Listening on port” chỉ cho thấy socket đang mở; **readiness phục vụ dữ liệu** phải dựa trên sự kiện sẵn sàng và healthcheck thực sự.

### 6.1. Cấu hình được parse trước khi có Redis socket

Nếu `redis.conf` có cú pháp sai, option không được hỗ trợ, hoặc file include không đọc được, Redis có thể thoát **trước** khi `redis-cli PING` kết nối được.

Trong trường hợp đó:
- `INFO` và `CONFIG GET` **không thể truy vấn**.
- Đọc stderr từ lệnh khởi chạy hoặc journal/container log.
- Kiểm tra chính xác config file được service manager chỉ định.
- So thay đổi cấu hình và phiên bản Redis sau deploy.

### 6.2. Server initialized chưa chắc ready

Redis có thể in message dạng:

```text
* Server initialized
* Loading RDB produced by version ...
* DB loaded from disk: ...
* Ready to accept connections
```

Chỉ là **mẫu logic**; không phải mọi mode đều in đủ bốn dòng trên hoặc đúng thứ tự. Cần đặt trọng tâm vào việc **dữ liệu được load thành công** và server **thực sự trả kết quả đúng** khi phục vụ.

### 6.3. Ready chưa chứng minh hệ thống HA khỏe

Một Redis node có thể sẵn sàng nhận client nhưng:
- Cluster vẫn `cluster_state:fail`.
- Replica đang mất liên kết với primary.
- BGSAVE liên tục thất bại.
- AOF fsync lỗi.
- Redis đang ở protected mode với client từ xa.
- Application dùng sai user/password/TLS.

Vì vậy startup-readiness của process và readiness của **dependency Redis theo nghiệp vụ** phải được kiểm tra riêng.

## 7. Sự kiện khởi động sạch và khôi phục từ persistence

Trong startup bình thường, Redis có thể load từ RDB, AOF hoặc khởi tạo dataset trống, tùy cấu hình.

### 7.1. RDB

Ví dụ **log minh họa**:

```text
* Loading RDB produced by version ...
* RDB age 43 seconds
* RDB memory usage when created ...
* Done loading RDB, keys loaded: 104201, keys expired: 15
* DB loaded from disk: 0.742 seconds
* Ready to accept connections
```

Thông điệp và trường số liệu có thể khác theo phiên bản. Các điều cần kiểm tra:

- File nào thực sự được Redis nạp?
- Dataset có đúng số key/loại dữ liệu dự kiến không?
- Có cảnh báo corruption/truncated/unsupported format không?
- Thời gian load có bất thường so với baseline không?
- Có message ready sau khi load không?

### 7.2. AOF

Với `appendonly yes`, Redis thường ưu tiên dùng AOF để phục hồi dataset trong cấu hình thông dụng khi cả AOF/RDB cùng bật. Redis 7+ có **multi-part AOF** (base/increment files và manifest), có thể xuất hiện thông báo liên quan tải RDB preamble, đọc incremental AOF và quản lý manifest.

Ví dụ mẫu:

```text
* Reading RDB preamble from AOF file ...
* Reading the remaining AOF tail ...
* DB loaded from disk: ...
* Ready to accept connections
```

Không suy rằng `dump.rdb` mới nhất được chọn nếu AOF đang bật; phải xem cấu hình và log startup thực tế.

### 7.3. AOF bị cắt cụt sau crash

Redis có thể phát cảnh báo kiểu:

```text
# !!! Warning: short read while loading the AOF file !!!
# !!! Truncating the AOF at offset ... !!!
# AOF loaded anyway because aof-load-truncated is enabled
```

Trong cấu hình cho phép phục hồi AOF tail, Redis có thể **cắt phần AOF bị hỏng ở cuối** để khởi động, dẫn đến mất một phần lệnh ở tail. Đây không phải trạng thái “khởi động bình thường không mất dữ liệu” chỉ vì server cuối cùng trả PONG.

Cần:
- Lưu log và trạng thái file/backup.
- Xác định khoảng thay đổi có thể mất.
- Đối soát dữ liệu nghiệp vụ sau start.
- Không tự sửa/xóa AOF gốc khi chưa bảo toàn chứng cứ.

### 7.4. AOF hỏng giữa file

Khi định dạng AOF hỏng không thể nạp, Redis có thể từ chối khởi động và báo lỗi dạng `Bad file format reading the append only file`.

Không chạy `redis-check-aof --fix` trực tiếp trên file production duy nhất chỉ để pod lên xanh. Chuyên gia vận hành cần **backup bản gốc**, đọc báo cáo chẩn đoán và áp dụng quy trình phục hồi theo phiên bản/manifest hiện hành.

### 7.5. RDB hỏng/không tương thích

Nếu file RDB corrupt, checksum sai hoặc phiên bản/file không được hỗ trợ, Redis có thể ngừng startup hoặc không nạp được dataset theo policy. Một lệnh `mv dump.rdb` rồi restart có thể khiến Redis khởi động với database trống và làm mất cơ hội phục hồi dữ liệu.

Trong incident, ưu tiên:
- Bảo toàn tệp hỏng để phân tích.
- So checkpoint/backup đáng tin.
- Kiểm tra phiên bản Redis và format.
- Thử restore trên môi trường cách ly.
- Đối soát dữ liệu và quyết định cutover có phê duyệt.

## 8. Sự kiện restart: phân biệt start mới, reload cấu hình và failover

Một số tín hiệu có ý nghĩa rất khác nhau:

| Tín hiệu | Ý nghĩa gợi ý | Chưa đủ kết luận |
| --- | --- | --- |
| Dòng banner/`Server initialized` | Một process Redis được khởi tạo | Dữ liệu đã load xong |
| `Ready to accept connections` | Process đã qua một phần startup để phục vụ connection | Cluster/replication/persistence đều khỏe |
| `INFO server uptime_in_seconds` giảm mạnh | Redis process vừa restart | Lý do restart |
| `INFO server run_id` thay đổi | Identity tiến trình mới | Dataset chắc chắn không mất |
| Container restart count tăng | Container được restart | Redis có phải nguyên nhân hay do host/OOM |
| `ROLE` đổi master↔replica | Role đổi do replication/failover | Redis process phải restart |
| Sentinel `+switch-master` | Sentinel chuyển cấu hình primary | Tất cả client đã chuyển và dữ liệu được bảo toàn |
| `CLUSTER NODES` epoch/slot map đổi | Cluster failover/reshard/reconfig | Có restart thực sự hay không |

### 8.1. INFO server khi Redis đã chạy

```redis
INFO server
```

Các trường hữu ích:

- `redis_version`.
- `redis_mode`: standalone/sentinel/cluster tùy mode.
- `process_id`.
- `run_id`.
- `uptime_in_seconds`.
- `tcp_port`.
- `config_file` khi server cung cấp.
- `executable` trên một số phiên bản.
- `server_time_usec` khi hỗ trợ.

Đây là **ảnh hiện tại** của server. Để biết sự kiện trước khi process này ra đời, phải đọc log của process/container **trước đó** từ nền tảng vận hành.

### 8.2. Không dùng một PONG để phủ nhận restart

Ứng dụng có thể chỉ mất Redis trong 3 giây và pod đã tự khởi động lại trước khi nhân viên kiểm tra. `PING` trả `PONG` sau sự cố hoàn toàn có thể đúng, trong khi nhiều write đã timeout hoặc cache đang cold start.

Đối chiếu:
- Timeline Java errors.
- Pod restart events.
- `run_id`/uptime.
- Log Redis từ lần chạy trước.
- Metrics memory/load/persistence.
- Số key hoặc trạng thái dataset sau restart.

## 9. Đọc log với systemd và journalctl

Trên Linux dùng systemd, Redis có thể được quản lý bởi một unit như `redis-server.service` hoặc `redis.service`, tùy distribution/package.

Ví dụ lệnh **chỉ đọc**:

```bash
systemctl status redis-server.service --no-pager
journalctl -u redis-server.service --since "1 hour ago" --no-pager
journalctl -u redis-server.service -b --no-pager
journalctl -u redis-server.service -n 200 --no-pager
systemctl show -p ExecStart redis-server.service
```

Những lệnh này chỉ là ví dụ, chạy trên máy được phép quản trị và thay đúng unit name.

### 9.1. Thứ gì có trong journal?

Tùy unit và cấu hình:
- Redis ghi stdout/stderr vào journal.
- Systemd ghi state process: starting, failed, stopped, restart counter, exit code.
- Kernel/OS có thể ghi OOM-kill hoặc cgroup-related failure ở nơi khác.

**Lưu ý:** nếu Redis tự ghi vào file qua `logfile "/path"`, `journalctl -u` có thể chỉ có message của service manager mà không chứa mọi Redis log. Phải tìm đúng sink thay vì kết luận “không có lỗi”.

### 9.2. Unit có ExecStart khác file bạn vừa sửa

Một lỗi phổ biến:

```text
Developer sửa /etc/redis/redis.conf
Service thực tế chạy:
  /usr/bin/redis-server /etc/redis/redis-prod.conf ...
```

Restart service không dùng file bạn vừa sửa. Kiểm tra `ExecStart`, các override của unit và tham số dòng lệnh. Không suy từ tên package rằng config path chắc chắn là `/etc/redis/redis.conf`.

### 9.3. Journal có thể không giữ log của quá khứ xa

Log retention của journal phụ thuộc dung lượng/chính sách và có thể bị rotate. Để điều tra nguyên nhân crash từ hôm trước, nên có **centralized logging** hoặc log file retention phù hợp. Không giả định `journalctl` luôn lưu toàn bộ lịch sử vô hạn.

## 10. Đọc log trong Docker

Với Redis chạy foreground, log thường được runtime thu từ stdout/stderr:

```bash
docker logs --timestamps redis-lab
docker logs --since 30m --timestamps redis-lab
docker inspect redis-lab
```

`redis-lab` là tên container minh họa; không có container cụ thể nào được giả định đang tồn tại.

### 10.1. docker logs không phải nơi mọi Redis log tự động xuất hiện

Nếu Redis được cấu hình:

```conf
daemonize yes
logfile "/var/log/redis/redis-server.log"
```

thì `docker logs` có thể không thấy dòng Redis mong muốn. Cần kiểm tra process và log sink thật. Trong container, thường ưu tiên:

```conf
daemonize no
logfile ""
```

để runtime thu log theo mô hình chuẩn.

### 10.2. Restart policy che mất lý do crash

Container restart policy có thể khởi chạy lại Redis nhiều lần. Khi cuối cùng chạy được, `docker ps` báo “Up” không chứng minh các lần trước không lỗi.

Thu:
- Restart count.
- Exit code/oomKilled nếu runtime có thông tin.
- Log từ lần chạy gần đây.
- Config và image digest/version.
- Events về volume, network và deployment.

### 10.3. Đừng lưu dữ liệu persistence trong writable layer tạm mà không biết

Nếu Redis lưu `dump.rdb`/AOF vào filesystem tạm của container không có volume phù hợp, khởi động lại/recreate có thể làm mất dữ liệu dù log lúc trước báo save thành công.

Điều tra cần kiểm tra **volume mapping và persistence contract**, không chỉ dòng “DB saved”.

## 11. Đọc log và restart events trong Kubernetes

Trong Kubernetes, lệnh quan sát thường dùng:

```bash
kubectl logs -n demo redis-0 -c redis --timestamps
kubectl logs -n demo redis-0 -c redis --previous --timestamps
kubectl describe pod -n demo redis-0
kubectl get pod -n demo redis-0 -o wide
```

`demo`, `redis-0` và `redis` là namespace/pod/container **minh họa**.

### 11.1. --previous rất quan trọng với CrashLoopBackOff

Nếu container Redis crash ngay trong vài giây đầu, `kubectl logs` có thể đọc được log của lần chạy hiện tại (mới start), trong khi thông điệp lỗi ở **container trước đó**.

`kubectl logs --previous` giúp đọc log container trước khi restart, nếu runtime còn giữ nó. Không có bảo đảm cluster lưu vô hạn mọi incarnation trước đó; nên gửi log ra collector tập trung.

### 11.2. Pending, ImagePullBackOff khác Redis startup error

Nếu Pod đang `Pending` hoặc `ImagePullBackOff`, Redis process **có thể chưa từng chạy**, nên không có Redis startup log. Lúc này cần xem Kubernetes events, scheduling, image pull credentials, PVC và node health.

Một lỗi thường gây nhầm:
- `kubectl logs` trả “container waiting to start”.
- Đội vận hành cố chỉnh `loglevel` Redis.
- Nguyên nhân thật là image không pull được hoặc volume không mount.

Đọc `kubectl describe pod` và các events của platform trước khi đụng config Redis.

### 11.3. Probe failure không đồng nghĩa Redis chết

Liveness/readiness/startup probes có mục đích khác nhau:
- **Startup probe** cho Redis có thời gian load dữ liệu lớn.
- **Readiness probe** xác định service có nên nhận request.
- **Liveness probe** phát hiện process ở trạng thái cần restart.

Một Redis tải AOF/RDB nhiều GiB có thể cần lâu để ready. Liveness quá gắt có thể kill Redis giữa chừng, tạo vòng restart và làm quá trình khôi phục càng lâu.

Cần đọc cả log Redis, probe failure events và thời gian nạp dataset, không chỉ tăng ngưỡng timeout một cách vô hạn.

### 11.4. StatefulSet và địa chỉ/volume

Một Redis StatefulSet có PVC, identity và network endpoint. Khi startup lỗi sau rollout:
- Image/version có hỗ trợ file persistence hiện có không?
- PVC mount read-only hoặc hết dung lượng?
- UID/GID container có quyền ghi `dir`/AOF không?
- Headless Service/DNS có làm Redis Cluster announce sai IP?
- Secret/TLS cert có được mount đúng đường?
- Pod mới có đủ RAM cho dataset và fork/COW?

Đây đều là những câu hỏi cần trả lời từ **bằng chứng log + Kubernetes events + Redis metrics**, không tự suy từ trạng thái pod.

## 12. Trước khi có INFO: quy trình “Redis không lên” ba tầng

Khi `redis-cli PING` báo `Connection refused` hoặc timeout, phân tích theo trình tự:

```text
                    Không kết nối được Redis
                              |
               +--------------+--------------+
               |              |              |
       Process không chạy?  Socket không mở?  Client sai đường?
               |              |              |
       service/container    bind/port/TLS      DNS/NAT/ACL/
       exit reason          Unix socket        endpoint
               |              |              |
       startup stderr       server logs        client logs
               +--------------+--------------+
                              |
                        Dựng timeline
                              |
                      Sửa nguyên nhân thật
```

### 12.1. Tầng 1 — Redis process có được chạy?

Kiểm tra status từ systemd/container runtime. Nếu exit code ngay sau start, đọc **log trước khi chết**; `INFO server` không dùng được.

### 12.2. Tầng 2 — Redis mở đúng socket không?

Kiểm tra config thực tế của:
- `port` và `bind`.
- `tls-port` và thiết lập TLS.
- `unixsocket` nếu sử dụng.
- Host interface và address availability.
- Port bị chiếm bởi process khác.
- Quyền socket path và network policy.

Một Redis chỉ bind loopback có thể hoàn toàn healthy khi gọi từ `localhost` nhưng không thể nhận client ở host khác.

### 12.3. Tầng 3 — Client kết nối đúng giao thức/quyền không?

Một TCP port mở không chứng minh client dùng đúng TLS, username/password hoặc key ACL:
- `NOAUTH`/`WRONGPASS` liên quan xác thực.
- `NOPERM` liên quan quyền lệnh/key/channel.
- TLS handshake failure khác Redis TCP startup.
- `MOVED`/`ASK` là vấn đề routing Redis Cluster, không phải cấu hình file sai.
- `READONLY` sau failover là gửi ghi nhầm replica, không nhất thiết Redis khởi động lỗi.

## 13. Lỗi cấu hình Redis: phân loại theo thời điểm xuất hiện

Một lỗi config có thể xuất hiện **trước lúc process sẵn sàng** hoặc **sau khi server đã hoạt động**.

| Nhóm | Ví dụ | Thời điểm thường thấy | Nguồn quan sát |
| --- | --- | --- | --- |
| Cú pháp/sai tên option | Unknown directive, sai số tham số | Parse startup | stderr/journal/container logs |
| Kiểu giá trị không hợp lệ | Port ngoài range, timeout không hợp lệ | Parse/validate | Startup log |
| Include file lỗi | `include` trỏ file không đọc được | Parse startup | Startup stderr/file log |
| Log path lỗi | `logfile` không mở được | Rất sớm trong startup | Process manager stderr |
| Port/bind lỗi | Address in use, cannot bind | Khởi tạo socket | Startup logs/OS |
| TLS cert/key lỗi | File không tồn tại, permission, certificate invalid | Khởi tạo TLS | Startup logs |
| ACL file lỗi | `aclfile` không đọc được, rule không hợp lệ | Load cấu hình/ACL | Startup logs |
| Persistence file lỗi | AOF/RDB corrupt/permission | Loading dataset | Startup logs |
| Runtime write failure | BGSAVE/AOF disk full | Sau khi ready | Server log + `INFO persistence` |
| Replica/Cluster failure | Link down, node FAIL, slot uncovered | Sau khi ready hoặc join topology | Server/Cluster/Sentinel logs |
| Client auth error | `NOAUTH`, `WRONGPASS`, `NOPERM` | Khi xử lý request | Client error + `ACL LOG` |
| Policy error | `MISCONF`, `NOREPLICAS`, `OOM` | Runtime | Client reply + INFO/log |

**Đừng chữa một lỗi startup bằng lệnh `CONFIG SET`**: khi server không chạy thì không có API để gọi.

## 14. Cú pháp redis.conf và lỗi phiên bản

Ví dụ Redis server khởi chạy từ config:

```bash
redis-server /path/to/redis-lab.conf
```

Chỉ dùng lệnh này trong lab; nó **tạo process Redis thật** và có thể chiếm port, ghi file, nên không chạy ở production nếu chưa biết tác động.

Một file config cơ bản:

```conf
port 6380
bind 127.0.0.1
daemonize no
loglevel notice
logfile ""
save 300 100
appendonly no
```

Nếu thêm directive mà binary Redis hiện tại không hỗ trợ, startup có thể thất bại với thông tin **line number + offending directive**. Chú ý Redis 7/8 và các bản đóng gói managed/module có thể hỗ trợ tập option khác nhau.

### 14.1. Bẫy copy config từ phiên bản mới

Không copy nguyên file `redis.conf` từ nhánh mã nguồn mới nhất vào Redis binary cũ. Những option được thêm ở Redis mới có thể khiến binary cũ dừng khi parse.

Quy trình:
1. Kiểm tra version binary sẽ chạy.
2. Dùng mẫu config đúng phiên bản.
3. Chỉ thay những option có yêu cầu rõ ràng.
4. Test startup trong môi trường tách biệt với volume dữ liệu thử nghiệm.
5. Theo dõi log/exit code và kiểm tra từng service mode.
6. Lưu thay đổi vào nguồn cấu hình được quản lý.

### 14.2. CLI flags có thể override config

Ví dụ:

```bash
redis-server /path/to/redis-lab.conf --port 6381
```

Cấu hình hiệu lực có thể khác file nếu command line override tham số. Khi server chạy được, kiểm tra bằng:

```redis
CONFIG GET port
CONFIG GET logfile
CONFIG GET loglevel
```

Khi không chạy, dùng systemd `ExecStart`, container command/args, Helm/manifest thay vì chỉ nhìn file source.

### 14.3. Cẩn thận với include

Một file cấu hình có thể có `include` tới các file khác, và cách override phụ thuộc thứ tự/nguồn config. **Không đọc mỗi một file** rồi kết luận mọi option đã được áp dụng; phải biết đường khởi chạy và logic include thực tế.

Trong incident, không sửa bừa file hệ thống khi cấu hình nguồn được quản lý qua IaC/ConfigMap và sẽ ghi đè lại trong lần deploy sau.

## 15. Lỗi port/bind: vì sao Redis không mở cổng?

Một số sự kiện startup liên quan network:

- Port đã có process khác giữ.
- Redis yêu cầu bind IP không tồn tại trên host/container.
- File path Unix socket không thể tạo.
- Network namespace/port mapping không khớp.
- TLS port dùng nhầm với TCP không mã hóa.
- Host firewall chặn đường client, dù Redis đã bind thành công.

Ví dụ các **message diễn đạt ý nghĩa**, không bảo đảm khớp nguyên văn từng bản Redis:

```text
# Could not create server TCP listening socket ...
# Address already in use
# Cannot assign requested address
```

### 15.1. Lỗi “Address already in use”

Một tiến trình đã bind port. Không tự kill process đang nghe port vì có thể đó là Redis production hiện tại. Xác định PID/service owner, compare unit/container và deployment plan trước khi đổi port/stop service.

### 15.2. bind 127.0.0.1 không giống network public

```conf
bind 127.0.0.1
```

Chỉ nhận kết nối trên loopback interface tương ứng. Một Java service nằm ở máy khác không truy cập được chỉ bằng việc mở firewall.

**Không sửa thành `bind 0.0.0.0` và tắt `protected-mode`** để chữa “Connection refused” mà chưa có kiểm soát mạng, ACL và TLS. Mở Redis ra internet không an toàn.

### 15.3. Protected mode: server chạy nhưng client bị từ chối

Redis protected mode có thể ngăn truy cập từ xa trong những điều kiện cấu hình không an toàn; khi đó process vẫn có thể start và trả lời từ local.

Đây là **lỗi khả năng truy cập theo chính sách bảo vệ**, không nhất thiết lỗi parser startup. Phải sửa thiết kế bind/ACL/TLS/firewall hợp lệ thay vì vô hiệu hóa bảo vệ.

### 15.4. TLS mismatch

Một client `redis://` plaintext gửi tới cổng yêu cầu TLS, hoặc client `rediss://` TLS gửi vào cổng plaintext, có thể báo protocol/handshake errors. Redis cũng có thể từ chối startup nếu file certificate/private key không thể load.

Điều tra:
- `port` vs `tls-port`.
- Certificate chain/CA validity.
- Quyền file private key.
- TLS enablement trong Redis build.
- Java SSL/truststore/user credentials.
- Không ghi key/cert/password vào log.

## 16. Lỗi quyền file, volume và đường persistence

Redis cần quyền để:
- Mở hoặc tạo log file nếu cấu hình ghi file.
- Tạo/persist RDB trong thư mục `dir`.
- Ghi AOF/manifests theo `appendonly`/`appenddirname`.
- Đọc RDB/AOF đã tồn tại lúc startup.
- Tạo Unix socket hoặc PID file nếu cấu hình.
- Đọc ACL file/certificate nếu được bật.

Những lỗi như `Permission denied`, `Read-only file system` hoặc `No space left on device` là **dấu hiệu nguyên nhân OS/storage**, cần tìm **đường dẫn cụ thể** trong message.

### 16.1. Không suy mọi Permission denied là log file

Nếu Redis vẫn chạy nhưng `BGSAVE` thất bại, có thể log file hoàn toàn hoạt động tốt; Redis không tạo được **file RDB tạm** trong `dir`.

Ngược lại, nếu không có server log vì `logfile` không thể mở, đây là failure trước khi Redis xử lý persistence. Phân biệt đường dẫn log, RDB, AOF, ACL và cert.

### 16.2. Dữ liệu Redis không nên nằm chung volume log mà không tính quota

Nếu Redis ghi log dày đặc lên cùng filesystem với AOF/RDB, một đợt log storm có thể làm đầy ổ, khiến AOF fsync hoặc BGSAVE thất bại.

Thiết kế:
- Log rotation/retention.
- Quota và cảnh báo disk.
- Tách volume nếu phù hợp.
- Centralized logging.
- Không để `debug` vô thời hạn.
- Đo cả dung lượng tệp log và persistence.

### 16.3. Container UID/GID khác owner của volume

Sau thay đổi image hoặc security context, Redis process có thể chạy bằng UID khác, dẫn đến lỗi đọc ACL/cert hoặc ghi persistence.

Không vội `chmod -R 777` thư mục dữ liệu. Cần xác định file owner, ACL, SELinux/AppArmor, mount policy và user Redis; sửa theo nguyên tắc tối thiểu.

## 17. Lỗi RDB trong log: snapshot có bắt đầu và hoàn thành không?

Sau khi Redis đã phục vụ request, những thông điệp về **RDB snapshot** giúp phân biệt hoạt động ghi bền bình thường với sự cố.

Ví dụ **timeline minh họa**:

```text
09:00:00  Background saving started by pid 123
09:00:05  DB saved on disk
09:00:05  Background saving terminated with success
```

Một ví dụ khác:

```text
09:10:00  Background saving started by pid 456
09:10:04  Failed opening the temp RDB file ... Permission denied
09:10:04  Background saving terminated with error
```

Nội dung/ngữ pháp thật của log tùy phiên bản, nền tảng và trạng thái. Không dùng các chuỗi trên như regex duy nhất để kết luận BGSAVE thành công/thất bại.

### 17.1. BGSAVE started không phải completed

`BGSAVE` thường chỉ xác nhận **đã khởi động** một tác vụ nền. Sau đó:
- Tiến trình con có thể ghi RDB thành công.
- Có thể lỗi disk/permission hoặc bị hệ điều hành kill.
- Có thể `fork()` thất bại trước khi child được tạo.
- Việc ghi/rename file có thể kéo dài.

Cần kiểm tra kết quả cuối:

```redis
INFO persistence
LASTSAVE
```

Các trường tiêu biểu:
- `rdb_bgsave_in_progress`.
- `rdb_last_bgsave_status`.
- `rdb_last_save_time`.
- `rdb_last_bgsave_time_sec`.
- `rdb_last_cow_size`.

### 17.2. Tại sao lệnh ghi trả MISCONF?

Nếu Redis cấu hình snapshot và `stop-writes-on-bgsave-error yes`, lỗi RDB có thể làm server từ chối những lệnh sửa dataset:

```text
MISCONF Redis is configured to save RDB snapshots,
but it's currently unable to persist to disk ...
```

Để điều tra:

```redis
INFO persistence
CONFIG GET stop-writes-on-bgsave-error
CONFIG GET dir
CONFIG GET dbfilename
```

Nếu `rdb_last_bgsave_status:err`, log thường cung cấp nguyên nhân thực: disk full, permission, read-only FS, thiếu memory hoặc lỗi `fork()`.

### 17.3. Không tắt bảo vệ trước khi tìm nguyên nhân

`CONFIG SET stop-writes-on-bgsave-error no` có thể khiến Redis tiếp tục nhận ghi trong một số điều kiện lỗi RDB, nhưng nó **không sửa persistence** và có thể che rủi ro mất dữ liệu sau crash.

Cần đánh giá data durability với owner, khôi phục cơ chế lưu an toàn và xác nhận BGSAVE thành công. Không xem việc API hết trả `MISCONF` là bằng chứng dữ liệu đã được ghi bền.

### 17.4. Log lỗi fork cần được đối chiếu với memory

Nếu log báo không tạo được background child, kiểm tra:
- `INFO memory` và `INFO persistence`.
- RSS, memory limits của container/cgroup.
- Overcommit của OS nếu chạy Linux.
- COW peak trong snapshot trước.
- Lưu lượng ghi hiện tại.

Không thay kernel setting hoặc tăng RAM theo phản xạ mà chưa biết limit đang ở host, pod hay process.

## 18. Lỗi AOF khi khởi động và trong runtime

AOF lưu chuỗi thao tác ghi để phục hồi sau restart. Log liên quan AOF thường thuộc một trong ba loại:

1. **Startup loading:** đọc AOF/base/manifest/tail để dựng lại dataset.
2. **Runtime append/fsync:** ghi data đang chạy, báo lỗi IO/permission/disk.
3. **Rewrite:** tạo cấu trúc AOF mới gọn hơn trong background, có thể cần `fork()` và disk tạm.

### 18.1. Khi khởi động, AOF có thể được ưu tiên

Nếu cả RDB và AOF được bật và Redis sử dụng AOF để khôi phục theo cơ chế thông thường, không kết luận dữ liệu Redis sẽ là nội dung của `dump.rdb`. Đọc log về AOF loading và manifest trước khi thay file.

### 18.2. Cắt đuôi AOF là dấu hiệu cần đối soát

Ví dụ thông điệp có thể gặp khi AOF cuối file bị cắt cụt:

```text
!!! Warning: short read while loading the AOF file !!!
Truncating the AOF at offset ...
AOF loaded anyway because aof-load-truncated is enabled
```

Redis có thể tiếp tục startup khi được cấu hình cho phép xử lý tail truncation. Nhưng phần lệnh bị cắt có thể đại diện cho dữ liệu đã từng được client ghi. Cần xem đây là **sự kiện an toàn dữ liệu**, không chỉ warning kỹ thuật.

### 18.3. AOF bad format có thể chặn khởi động

Nếu AOF hỏng giữa file hoặc manifest/file không phù hợp, Redis có thể abort startup. Trước khi sửa:
- Bảo toàn file AOF gốc và manifest liên quan.
- Xác nhận phiên bản/format.
- Thu log vị trí/offset được báo.
- Đánh giá backup/replica tốt hơn.
- Thử kiểm tra và phục hồi trên **bản sao** trong môi trường cách ly.
- Không xóa AOF để “Redis lên được” nếu nguồn dữ liệu không tái tạo được.

### 18.4. AOF write error không giống BGSAVE error

`INFO persistence` có các trường như:

```redis
INFO persistence
```

- `aof_enabled`.
- `aof_rewrite_in_progress`.
- `aof_last_write_status`.
- `aof_last_bgrewrite_status`.
- `rdb_last_bgsave_status`.

Nếu `aof_last_write_status:err`, không được tắt `stop-writes-on-bgsave-error` rồi kỳ vọng lỗi AOF biến mất; cấu hình đó chủ yếu liên quan **lỗi RDB snapshot**.

### 18.5. Rewrite scheduled không phải completed

Khi RDB BGSAVE đang chạy, AOF rewrite có thể phải chờ. Log/số liệu cho biết rewrite được lên lịch **chưa chứng minh** file AOF mới đã hợp lệ.

Theo dõi `aof_rewrite_in_progress`, `aof_rewrite_scheduled`, `aof_last_bgrewrite_status` và log đến khi kết thúc.

## 19. Lỗi ACL và xác thực: startup hay lỗi client?

Redis ACL liên quan người dùng, quyền command, key patterns, channels và có thể được quản lý qua `aclfile` hoặc cấu hình thích hợp.

Hai tình huống cần tách:

- **Startup config lỗi:** Redis không đọc/parse được ACL file, server có thể abort.
- **Runtime client lỗi:** Redis đã ready, nhưng client gửi sai username/password hoặc thiếu quyền, nhận `NOAUTH`/`WRONGPASS`/`NOPERM`.

### 19.1. Khi Redis không thể load ACL file

Điều tra:
- Đường `aclfile` thật được Redis startup dùng.
- UID/GID và permission của file/parent dir.
- Thay đổi ACL rule hoặc format so với phiên bản.
- Secret mount bị thiếu/chậm.
- File cấu hình bị định dạng sai khi deploy.

Không sửa bằng cách xóa ACL file hoặc bật user mặc định không mật khẩu trên production.

### 19.2. ACL LOG giúp gì?

Khi Redis còn chạy và user có quyền:

```redis
ACL LOG 10
```

Lệnh này trả một phần các sự kiện ACL gần đây, như:
- Authentication failed.
- Command not permitted.
- Key/channel not permitted.

Số lượng, thông tin client và cấu trúc trả về tùy phiên bản. Đây **không phải** log mọi command hay mọi lần login thành công, và có giới hạn lưu nội bộ.

### 19.3. Client error đôi khi không có server log tương ứng

Java exception kiểu `WRONGPASS` hoặc `NOPERM` có thể xuất hiện trong ứng dụng mà server log ở `notice` không chứa một dòng phản ánh từng request. Hãy so:
- App log với exception class và Redis error type (không in password).
- `ACL LOG` nếu được phép.
- Phiên bản user/credential secret được rollout.
- Địa chỉ endpoint thực tế và Redis role.

### 19.4. Không thu thập secrets trong log

Tránh ghi:
- URI `redis://user:password@host` nguyên văn.
- ACL password, token, private key, cert key material.
- Redis `AUTH` command parameters.
- Full command từ `MONITOR` hoặc dump serialized session.

Chỉ log endpoint host/port đã chuẩn hóa, loại lỗi, request ID không nhạy cảm và cấu hình version/hash phù hợp.

## 20. Lỗi Cluster và Sentinel: log một node không nói hết sự thật

Khi triển khai Redis Cluster hoặc Redis Sentinel, ngoài Redis server log cần thu **control-plane logs** và topology state.

### 20.1. Redis Cluster

Sự kiện quan trọng:
- Node được đánh dấu `PFAIL` rồi `FAIL`.
- Replica election/failover.
- Cluster state chuyển `ok`/`fail`.
- Slot ownership/config epoch thay đổi.
- Replica disconnected/resynchronized.
- Cluster bus không liên lạc được.

Lệnh quan sát:

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
INFO replication
```

Lệnh `CLUSTER SHARDS` yêu cầu Redis 7.0+; khi Redis cũ, dùng `CLUSTER SLOTS`.

Một lỗi `CLUSTERDOWN` có thể đến từ slot thiếu, primary owner FAIL hoặc node mất majority. Một dòng `Ready to accept connections` trên một node **không chứng minh** Cluster đã phục hồi.

### 20.2. Redis Sentinel

Các event phổ biến gồm:

```text
+sdown
+odown
+try-failover
+elected-leader
+selected-slave
+promoted-slave
+switch-master
+failover-end
```

Tên event và timing cụ thể phụ thuộc phiên bản. Đọc **toàn bộ timeline** từ các Sentinel liên quan, không chỉ một sự kiện `+switch-master`.

### 20.3. Redis server restart khác failover

Một replica có thể được promote thành primary **không cần restart**; Redis role đổi nhưng `run_id` vẫn giữ. Ngược lại, Redis primary restart và trở thành replica khi trở lại cũng có thể tạo log mới.

Khi hỏi “Redis đã restart hay chỉ failover?”, phối hợp:

```redis
INFO server
ROLE
INFO replication
```

và Sentinel/Cluster events, process/container restart count.

### 20.4. Replication sync chưa chắc là lỗi

Log dạng “Connecting to MASTER”, “Full resync from master”, “MASTER <-> REPLICA sync started/finished” có thể xuất hiện bình thường khi replica mới tham gia.

Nhưng nếu full sync lặp liên tục:
- Network chập chờn.
- Replication backlog không đủ.
- Replica thường xuyên restart.
- Disk/memory/tốc độ tải RDB không đáp ứng.
- Config/ACL/TLS replication sai.

Không mở incident chỉ vì một lần full sync sau deployment hợp lệ; xem **tần suất**, duration và ảnh hưởng lên SLO.

## 21. Cấu hình runtime khác cấu hình khởi động

Một bẫy vận hành: Redis chạy tốt sau `CONFIG SET`, nhưng restart lại áp dụng file cấu hình cũ.

Ví dụ lý thuyết:

```text
T0: Redis startup từ redis.conf
T1: Operator CONFIG SET maxmemory ...
T2: Runtime có maxmemory mới
T3: Pod/VM restart
T4: Redis đọc redis.conf cũ -> maxmemory quay về giá trị cũ
```

Khi Redis còn chạy:

```redis
CONFIG GET logfile
CONFIG GET loglevel
CONFIG GET save
CONFIG GET appendonly
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET bind
CONFIG GET port
```

Những lệnh `CONFIG GET` có thể bị giới hạn theo ACL hoặc dịch vụ managed; không mọi option đều được trả hoặc có thể sửa từ runtime.

### 21.1. CONFIG REWRITE có giới hạn

`CONFIG REWRITE` có thể ghi các tham số runtime về file config phù hợp nếu Redis hỗ trợ và có quyền. Nhưng nó **không phải** cơ chế thay Git/IaC/Helm/ConfigMap của tổ chức.

Trong môi trường immutable container:
- File config có thể read-only.
- ConfigSet runtime có thể mất khi pod được tái tạo.
- Nguồn cấu hình chuẩn là manifest/secret/config-management.

### 21.2. Diff cấu hình phải tránh secret

Khi kiểm tra cấu hình ở các phiên bản:
- Chỉ xuất **whitelist option không chứa secret** ra báo cáo.
- Bảo vệ giá trị `requirepass`/ACL/TLS key.
- Gắn config revision, image digest và startup timestamp.
- Phân biệt config source và config đang hiệu lực.

Không gửi nguyên file Redis config ra chat/ticket công khai nếu có địa chỉ nội bộ hoặc secrets.

### 21.3. Một lỗi chỉ xảy ra sau reload có thể không phải parser

Khi thay config runtime, Redis có thể chấp nhận một số option nhưng hệ quả xuất hiện sau:
- RDB mới thất bại vì path/permission.
- Bật AOF gây rewrite/IO load.
- Giảm `maxmemory` gây eviction/OOM.
- Đổi client timeout làm connection bị đóng.
- Đổi TLS/ACL khiến client mới không auth được.

Những triệu chứng này cần so **thời điểm thay config** với log, counter và app telemetry.

## 22. Ma trận lỗi cấu hình thường gặp

| Triệu chứng | Bằng chứng gợi ý | Nguyên nhân cần kiểm tra | Không nên làm |
| --- | --- | --- | --- |
| Service exit ngay sau start | Fatal config parse log, exit code | Unknown directive, invalid value, include | Đổi toàn bộ redis.conf không kiểm chứng |
| Không thấy server log | Journal có lỗi open logfile | Log path, permission, daemonize/stdout | Kết luận Redis chưa từng chạy |
| Port không mở | TCP bind error | Port clash, bind IP, TLS port | Kill process khác chưa xác minh |
| Chỉ local connect được | Remote connection refused/protected mode | bind, ACL, firewall, protected-mode | Mở `0.0.0.0` công khai, tắt bảo vệ |
| TLS handshake fail | Cert/private key/handshake error | TLS mode, CA, expiry, file perms | Tắt TLS để bỏ lỗi |
| Redis start nhưng dataset trống | Không có loading event hoặc mount sai | AOF/RDB path, volume, mode | Chấp nhận dữ liệu trống mà không đối soát |
| Startup abort khi load AOF | Truncated/bad file format/manifest | AOF corruption, crash, storage | Xóa AOF/manifest gốc |
| RDB BGSAVE fail | `rdb_last_bgsave_status:err` | Disk, permission, fork, COW | Tắt stop-writes không phê duyệt |
| AOF write fail | `aof_last_write_status:err` | Full disk, IO, fsync | Nhầm là lỗi RDB |
| Replica `MASTERDOWN` | Link down, stale policy | Network/auth/topology | Ghi trực tiếp lên replica |
| `CLUSTERDOWN` | `cluster_state:fail` | Slot coverage, FAIL, majority | Ép slot ownership mù |
| Client `WRONGPASS` | App logs/ACL LOG | Secret rollout, ACL user | In password vào log |
| Client `READONLY` sau failover | ROLE cho thấy replica | Stale primary endpoint | Bật ghi trên replica |
| Container OOMKilled | Kubernetes/OS event | RSS/COW/cgroup limit | Chỉ tăng `maxmemory` |
| Redis reboot lặp | CrashLoopBackOff, startup log | Probe quá gắt, data load chậm | Restart vô hạn không đọc log |

### 22.1. Cùng error nhưng nguyên nhân thay đổi theo môi trường

`Permission denied` lúc mở file ACL khác hoàn toàn `Permission denied` lúc tạo RDB tạm. Cần lưu **path, operation, phase** trong sự kiện điều tra, không chỉ grep một từ “permission”.

### 22.2. Severity trong log không phải mức ưu tiên incident tự động

Một warning về memory overcommit có thể có ảnh hưởng dài hạn, nhưng chưa khiến service down ngay; một client-side `WRONGPASS` có thể ngăn toàn bộ lưu lượng mặc dù server log ít thông tin.

Alerting phải dựa trên **tác động dịch vụ, tần suất và điều kiện môi trường**, không chỉ lọc mọi dòng có `#`.

## 23. Dựng timeline sự cố có thể kiểm chứng

Một kỹ sư không nên chỉ cắt 3 dòng Redis log và tuyên bố nguyên nhân. Xây timeline chứa bằng chứng từ nhiều thành phần.

Ví dụ mô phỏng:

| Thời gian | Nguồn | Sự kiện | Kết luận có thể rút ra |
| --- | --- | --- | --- |
| 09:00:00 | Deployment | Config revision B được đưa vào pod | Có thay đổi gần thời điểm lỗi |
| 09:00:02 | Kubernetes | Redis container bắt đầu | Process được tạo |
| 09:00:03 | Redis stderr | Error loading ACL file | Redis có thể abort trước ready |
| 09:00:03 | Kubernetes | Container exit code != 0 | Startup không thành công |
| 09:00:05 | Application | Connection refused | Client không thể dùng endpoint |
| 09:00:15 | Kubernetes | Restart lần 2, cùng lỗi | Vòng crash lặp |
| 09:10:00 | Deployment | Rollback config được phê duyệt | Giảm rủi ro nếu lỗi do B |
| 09:10:05 | Redis | Ready to accept connections | Process đã khởi động |
| 09:10:06 | Health | PING/INFO và kiểm tra key contract OK | Có bằng chứng phục hồi thêm |

### 23.1. Correlation ID nào có ích?

Trong telemetry hợp nhất:
- `service` và `environment`.
- Redis node ID/hostname/port.
- Pod UID/container ID.
- Process `run_id`, PID.
- Deployment/config/image version.
- Event timestamp và time zone.
- Redis role và topology epoch (nếu Cluster).
- Trace/request ID **không chứa PII**.
- Error class/message đã redact.

Redis server log không có trace ID của từng request theo mặc định, do đó chỉ có thể tương quan **theo thời gian, node và context**, không tạo trực tiếp một span ID mà Redis không phát.

### 23.2. Định nghĩa chính xác “root cause”

Nếu app nhận `Connection refused` vì pod không ready:
- **Triệu chứng:** Java connect lỗi.
- **Nguyên nhân gần:** Redis process không mở socket.
- **Nguyên nhân gốc:** ACL file mới bị mount sai permission.
- **Điều kiện góp phần:** deployment không test startup với UID/GID production.
- **Biện pháp:** sửa secret mount, test config, thêm pre-deploy check/alert.

Dùng những cấp độ này để tránh postmortem kết luận chung chung “Redis crash”.

## 24. Thu thập bằng chứng tối thiểu cho incident

Tùy Redis còn chạy hay không, bộ bằng chứng khác nhau.

### 24.1. Khi Redis đang chạy

```redis
PING
INFO server
INFO persistence
INFO replication
INFO clients
INFO memory
INFO stats
CONFIG GET loglevel
CONFIG GET logfile
CONFIG GET appendonly
CONFIG GET dir
CONFIG GET save
ROLE
```

**Chỉ chạy khi user/ACL cho phép**, không dùng quyền admin của mọi service. Không nhất thiết phải gọi mọi lệnh trong mỗi healthcheck; ưu tiên thu bộ dữ kiện vừa đủ theo incident.

Nếu có Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
```

Nếu là Sentinel process:

```redis
SENTINEL MASTER mymaster
SENTINEL CKQUORUM mymaster
```

### 24.2. Khi Redis không chạy

Không chạy `CONFIG GET`/`INFO` và báo “không có dữ liệu”; cần:
- Log stderr/stdout của lần start thất bại.
- systemd journal/container previous logs.
- Exit code/OOM reason.
- ExecStart/container args + config revision.
- Quyền/mount của file config, ACL, TLS, log, RDB/AOF.
- OS/kernel events và disk/memory.
- Version Redis binary/image.

### 24.3. Không dùng MONITOR như một startup debugger

`MONITOR` yêu cầu Redis đã chạy và có thể tạo overhead/hiển thị command data. Nó không cứu được thông điệp từ process đã chết trước ready.

Tương tự, `SLOWLOG` chủ yếu đo thời gian thực thi command, không phải nhật ký quá trình parse config và load RDB.

## 25. Bảo mật và độ tin cậy của log

Log là dữ liệu vận hành nhạy cảm, có thể chứa:
- Hostname/IP nội bộ.
- Path của volume/certificate.
- Tên key/namespace, tenant, user ID nếu app tự log.
- Tên user ACL.
- Tên database/endpoint trong error.
- Thông tin liên quan thời điểm restart/failover.
- Stack trace Java có URI đầy đủ (nguy cơ lộ password).

### 25.1. Chính sách log an toàn

- Tách log theo environment/service/team, cấp quyền đọc tối thiểu.
- Mask/redact credentials và token trước khi gửi collector.
- Giới hạn quyền vào pod shell, journal và log platform.
- Bật TLS giữa collector và hệ nhận log phù hợp.
- Có retention/rotation theo policy, không giữ vĩnh viễn vì “đề phòng”.
- Có audit khi ai xem/export log chứa metadata nhạy cảm.
- Không tự ghi raw Redis command arguments vào Redis server log.

### 25.2. Các thao tác chẩn đoán có thể làm lộ dữ liệu

Không đưa vào ticket công khai:
- `MONITOR` output với command đầy đủ.
- `ACL LIST` chưa redact.
- Full container environment variables.
- Redis config file chứa password/secrets.
- Redis key names chứa session token hoặc email.
- Coredump, heap dump, RDB/AOF file từ production.

Phải có quy trình cấp quyền riêng cho artifacts phục vụ forensics.

### 25.3. Log injection và dữ liệu không tin cậy

Ứng dụng có thể log message chứa giá trị user nhập; nếu đưa thẳng vào log không chuẩn hóa, newline/control characters có thể làm đảo lộn việc phân tích dòng log.

Ưu tiên log có cấu trúc, escape các giá trị không tin cậy và không đưa raw payload vào trường message mà không lọc.

### 25.4. Log không phải backup

Server log có thể mô tả một thao tác save thành công, nhưng:
- Không chứng minh backup đã chuyển sang nơi khác.
- Không chứng minh backup có thể restore.
- Không chứa toàn bộ dữ liệu cần phục hồi.
- Không đảm bảo mọi ghi đã được fsync nếu application ACK trước đó.

Cần test restore và metrics persistence theo thiết kế durability, không thay bằng một dòng log `DB saved on disk`.

## 26. Thiết kế alerting: không chỉ grep ERROR

Một alert có ích cần gắn **ngữ cảnh và hành động**.

| Alert | Signal gợi ý | Ý nghĩa | Phản ứng |
| --- | --- | --- | --- |
| Redis startup failed | Container exit + không có ready | Process không phục vụ | Thu previous logs, config, volume |
| CrashLoopBackOff | Restart count tăng + startup errors | Service liên tục crash | Ngăn vòng restart vô ích, tìm root cause |
| Unexpected restart | Uptime giảm/run_id đổi ngoài lịch | Mất process, cache cold | Đối chiếu OOM, deploy, exit |
| RDB save failed | Log + `rdb_last_bgsave_status:err` | Snapshot không bền | Kiểm tra disk/fork/permissions |
| AOF write error | Log + `aof_last_write_status:err` | Mất bảo vệ AOF | Kiểm tra IO/fsync, dữ liệu rủi ro |
| ACL failures spike | `ACL LOG`/Java `WRONGPASS` | Credential rollout/attack/misconfig | Kiểm tra identity và nguồn |
| Replication link down | Log + `INFO replication` | Replica lag/HA suy giảm | Điều tra network/auth/sync |
| Cluster state fail | `cluster_state:fail` + client `CLUSTERDOWN` | Slot/quorum lỗi | CLUSTER INFO/NODES, safe runbook |
| Sentinel failover | `+switch-master` + role đổi | Primary đổi | Xác minh client discovery và data |
| Disk near full | OS metrics, RDB/AOF/log | Nguy cơ persistence fail | Capacity/rotation có kiểm soát |
| TLS cert expiry | Cert telemetry, handshake errors | Khách hàng không kết nối | Renew/rollout đúng hạn |
| High log volume | Bytes/s tăng, disk quota | Khả năng log storm | Điều chỉnh sampling/level có quản lý |

### 26.1. Sự kiện log đơn lẻ chưa chắc incident

Ví dụ một `BGSAVE` success là sự kiện bình thường, không nên cảnh báo pager. Một replica full sync sau deploy có thể bình thường, nhưng full sync lặp 100 lần/giờ là bất thường.

Alert nên xét:
- Rate/số lần trong cửa sổ thời gian.
- Có ảnh hưởng request/SLO không.
- Trạng thái từ metrics.
- Config/deploy revision.
- Retry hay transient đã khôi phục chưa.
- Số primary/replica bị ảnh hưởng.

### 26.2. Khi server chết trước ready, metric vắng mặt cũng là signal

Nếu Redis chưa khởi động, các metrics exporter kết nối Redis cũng không thu được. Không chỉ cảnh báo khi `rdb_last_bgsave_status:err`; phải có:
- `up`/scrape success.
- Process/container exit/restarts.
- “No data” detector có phân biệt maintenance.
- Central logs và control-plane events.

### 26.3. Alert không được chứa password

Một thông báo nên nói:

```text
service=checkout
redis_node=redis-prod-02
error_class=WRONGPASS
count_last_5m=120
deployment_revision=abc123
action=verify_acl_secret_and_rollout
```

Không gửi `redis://user:real-password@redis-prod-02:6379` trong email/slack alert.

## 27. Java/Jedis: health probe có thể giúp xác nhận restart

Khi Redis đang chạy, chương trình Java có thể thu `INFO server` và `INFO persistence` để bổ sung cho logs.

Ví dụ dùng Jedis với Redis lab **không bật auth/TLS**. Trong production, cấu hình credentials, TLS, timeout và pooling theo chuẩn dự án.

```java
import java.util.HashMap;
import java.util.Map;

import redis.clients.jedis.Jedis;
import redis.clients.jedis.exceptions.JedisConnectionException;
import redis.clients.jedis.exceptions.JedisDataException;

public final class RedisStartupObservabilityProbe {
    private static Map<String, String> parseInfo(String raw) {
        Map<String, String> info = new HashMap<>();
        for (String line : raw.split("\\r?\\n")) {
            if (line.isBlank() || line.charAt(0) == '#') {
                continue;
            }
            int idx = line.indexOf(':');
            if (idx > 0) {
                info.put(line.substring(0, idx),
                    line.substring(idx + 1));
            }
        }
        return info;
    }

    public static void main(String[] args) {
        try (Jedis redis = new Jedis("127.0.0.1", 6379)) {
            String ping = redis.ping();

            Map<String, String> server =
                parseInfo(redis.info("server"));
            Map<String, String> persistence =
                parseInfo(redis.info("persistence"));
            Map<String, String> repl =
                parseInfo(redis.info("replication"));

            System.out.println("ping=" + ping);
            System.out.println("redis_version=" +
                server.getOrDefault("redis_version", "unknown"));
            System.out.println("redis_mode=" +
                server.getOrDefault("redis_mode", "unknown"));
            System.out.println("run_id=" +
                server.getOrDefault("run_id", "unknown"));
            System.out.println("uptime=" +
                server.getOrDefault("uptime_in_seconds", "unknown"));
            System.out.println("role=" +
                repl.getOrDefault("role", "unknown"));
            System.out.println("rdb_status=" +
                persistence.getOrDefault(
                    "rdb_last_bgsave_status", "unknown"));
            System.out.println("aof_status=" +
                persistence.getOrDefault(
                    "aof_last_write_status", "unknown"));

        } catch (JedisConnectionException e) {
            // Redis co the chua start, khong phai INFO tra data rong.
            System.err.println(
                "redis_unreachable; inspect service/container startup logs");
        } catch (JedisDataException e) {
            // Redis reply voi loi command/auth/ACL.
            System.err.println(
                "redis_command_rejected; verify ACL and server state");
        }
    }
}
```

### 27.1. Tại sao không in nguyên exception message?

Một số exception hoặc connection URL có thể chứa host, user hay thông tin nhạy cảm tùy client/configuration. Trong ví dụ, chương trình in **nhãn lỗi chung**; production cần structured logging đã mask và có request ID/endpoint được kiểm soát.

### 27.2. Probe không thay thế platform logs khi Redis không chạy

Nếu Redis abort trước socket:
- `JedisConnectionException` chỉ giúp biết Redis không thể kết nối.
- Java **không có** log parse-config hoặc lỗi đọc AOF.
- Phải lấy log systemd/Docker/Kubernetes ở server side.

Không biến lỗi kết nối thành kết quả health “Redis OK nhưng chưa có metrics”.

### 27.3. Cần so run_id giữa nhiều mẫu

Một `run_id` chỉ có ý nghĩa khi so với mẫu trước đó của **cùng node/instance identity**. Nếu client được load balance tới hai Redis node khác nhau, run_id thay đổi không nhất thiết là restart; có thể chỉ là route mới.

### 27.4. Probe mỗi request là không cần thiết

Thu metrics định kỳ qua exporter/agent, không gọi ba lệnh `INFO` cho mọi HTTP request. Việc tăng tần suất health probe trong incident cần cân đối tải Redis và tính hữu ích của dữ liệu.

## 28. Java: phân loại lỗi client để liên hệ với log server

Một service cần giữ tách biệt:
- **Connection error:** Redis endpoint chưa sẵn sàng hoặc network/TLS lỗi.
- **Authentication/ACL error:** Redis trả lỗi từ chối.
- **Read-only replica:** Sau failover, client ghi nhầm node.
- **Cluster routing error:** `MOVED`, `ASK`, `CLUSTERDOWN`.
- **Persistence policy error:** `MISCONF` hoặc OOM.
- **Timeout khi ghi:** outcome **không biết chắc**.

Ví dụ pseudo-code policy, **không phải mã Jedis biên dịch nguyên xi**:

```java
Result performWriteWithPolicy(Request request) {
    try {
        return redisClusterAwareClient.write(request);
    } catch (RedisAuthRejected error) {
        alert("redis_auth_error");
        throw new DependencyMisconfigured(error);
    } catch (RedisReadOnly error) {
        redisClusterAwareClient.refreshTopology();
        throw new RetryRequiresIdempotency(error);
    } catch (RedisClusterDown error) {
        alert("redis_cluster_down");
        throw new DependencyUnavailable(error);
    } catch (RedisTimeoutAfterSend error) {
        // Redis co the da xu ly write nhung response bi mat.
        return reconcileWithDurableRequestId(request);
    }
}
```

Chú ý:
- Các class exception trên **đặt tên mô tả**, không phải type thật của một phiên bản Jedis.
- Nếu lệnh `INCR` đã thực thi nhưng client timeout, retry có thể tăng hai lần.
- Với thanh toán/inventory, giữ source of truth và idempotency bên ngoài Redis khi yêu cầu bền vững nghiêm ngặt.
- Đối chiếu time window của client exception với log Redis startup/role/persistence trước khi kết luận root cause.

## 29. Lab A — đọc log và so trạng thái Redis bình thường

Chạy trên Redis lab đã có sẵn, không cần chỉnh cấu hình:

```redis
PING
INFO server
INFO persistence
INFO replication
CONFIG GET loglevel
CONFIG GET logfile
CONFIG GET daemonize
CONFIG GET supervised
CONFIG GET save
CONFIG GET appendonly
```

Trả lời:

1. Redis báo phiên bản và mode nào?
2. `run_id` và `uptime_in_seconds` là gì?
3. `loglevel` hiện tại?
4. Log dự kiến nằm ở file, stdout hay syslog?
5. `daemonize` có phù hợp cách chạy trong container/systemd không?
6. RDB/AOF nào được bật?
7. Server log có ghi startup/ready của cùng lần chạy không?
8. Nếu không tìm được log, đã kiểm tra đúng sink chưa?
9. Nếu node là replica, có `master_link_status:up` không?
10. Nếu Redis Cluster, `cluster_state` có `ok` không?

Không sửa cấu hình chỉ để trả lời các câu hỏi trên.

## 30. Lab B — phân tích ba đoạn log giả lập

### 30.1. Ca 1: sai cấu hình khiến Redis không start

```text
08:00:01 Service redis-server: starting
08:00:01 *** FATAL CONFIG FILE ERROR ***
08:00:01 Bad directive or wrong number of arguments
08:00:01 service exited with code 1
08:00:04 Java: Connection refused 127.0.0.1:6379
```

Hãy xác định:
- Redis lỗi trước hay sau khi phục vụ connection?
- Có thể gọi `INFO server` không?
- Cần xem config revision và exact line nào?
- Vì sao sửa Java connection pool không giải quyết được root cause?
- Cần rollback hay sửa cú pháp theo binary version?

### 30.2. Ca 2: Redis start được nhưng BGSAVE lỗi

```text
08:00:00 Ready to accept connections
08:10:00 Background saving started
08:10:03 Failed opening temp RDB: Permission denied
08:10:03 Background saving terminated with error
08:10:05 Java SET -> MISCONF
```

Hãy xác định:
- Vì sao `PING` có thể vẫn thành công?
- Lỗi ở log file hay RDB directory?
- Kiểm tra `INFO persistence` field nào?
- Có nên tắt `stop-writes-on-bgsave-error` không?
- Khi nào xác nhận persistence đã phục hồi?

### 30.3. Ca 3: Redis chạy nhưng client sai TLS/auth

```text
08:00:00 Ready to accept connections
08:00:02 App A: TLS handshake error
08:00:02 App B: WRONGPASS
08:00:02 App C: PONG
```

Hãy xác định:
- Redis đã thực sự ready hay chưa?
- App nào dùng đúng giao thức/cert/user?
- Những lỗi client này có phải tất cả đều do Redis server crash không?
- Có thông tin nào cần redact trước khi gửi log cho đội khác?
- Vì sao một app trả PONG không chứng minh mọi ứng dụng auth đúng?
## 31. Lab C — thiết kế một Redis startup test an toàn

Bài thực hành này **không yêu cầu làm hỏng hệ thống thật**. Bạn có thể phân tích trên giấy, hoặc dùng Redis riêng trong testbed không chứa dữ liệu production.

### 31.1. Chuẩn bị lab

Một Redis test instance có:
- Port không trùng Redis đang chạy.
- File cấu hình độc lập.
- Thư mục persistence/log riêng, user và quyền riêng.
- Dataset demo có thể tạo lại.
- Công cụ ghi nhận stdout/stderr và exit code.
- Cơ chế dừng/dọn lab do người quản trị chịu trách nhiệm.

Ví dụ config riêng:

```conf
port 6389
bind 127.0.0.1
daemonize no
loglevel notice
logfile ""
save ""
appendonly no
```

Đây là cấu hình **lab cache tạm**, chủ động tắt RDB/AOF để không đụng dữ liệu thật. Không dùng config này cho Redis chứa trạng thái không thể mất.

### 31.2. Kiểm tra lần khởi động sạch

Chỉ trong lab và sau khi đã xác minh port/config:

```bash
redis-server /path/to/redis-lab.conf
```

Trên terminal khác:

```bash
redis-cli -h 127.0.0.1 -p 6389 PING
redis-cli -h 127.0.0.1 -p 6389 INFO server
```

Kỳ vọng:
- Redis phát event startup và ready trên stdout.
- `PING` trả `PONG`.
- `INFO server` có `redis_version`, `run_id`, `uptime_in_seconds`.
- Log không có lỗi bind/config/persistence.

### 31.3. Lab lỗi cấu hình trên bản sao

Nếu muốn minh họa parser failure:
1. **Sao chép** file lab đã tách biệt.
2. Thay một directive bằng tên không hợp lệ trong **bản sao**, không sửa file đang phục vụ.
3. Khởi động một process Redis lab dùng chính bản sao đó, khi port khác còn trống.
4. Đọc thông báo fatal, offending directive/line và exit code.
5. Khôi phục bản sao hoặc xóa lab theo quy trình.
6. Không mang config lỗi này vào nguồn deploy production.

**Bài học:** startup log của quá trình không ready có thể là bằng chứng duy nhất xác định dòng config sai.

### 31.4. Không tái hiện lỗi disk bằng cách làm đầy ổ thật

Để học dạng lỗi `No space left on device`, dùng **mẫu log giả lập** hoặc môi trường fault injection đã được cấp quyền, không viết file vô hạn lên cùng volume mà Redis/OS đang dùng.

## 32. Lab D — đọc sự kiện restart và phân biệt ready với healthy

Có một timeline:

```text
09:00:00 Pod created
09:00:01 Redis loading AOF
09:00:10 Redis loading AOF
09:00:20 Kubernetes readiness failed
09:00:25 Redis loading AOF
09:00:40 Redis ready to accept connections
09:00:42 INFO server: uptime_in_seconds=42
09:00:45 Java GET success
```

Trả lời:

1. Redis có nhất thiết crash trước `09:00:40` không?
2. Khi readiness failed, có nên tự động tăng Redis `maxmemory` không?
3. Nếu liveness probe kill Redis lúc `09:00:20`, điều gì có thể xảy ra?
4. Phải đo thời gian load AOF/RDB và xác định probe startup như thế nào?
5. Sau ready, có cần kiểm tra replica/Cluster/persistence/namespace không?

**Định hướng:** Redis có thể đang tải dữ liệu hợp lệ trong một khoảng dài. Một readiness failure **không tương đương process crash**. Startup probe và thời gian tải dataset cần được thiết kế phù hợp với SLA và dữ liệu thực tế.

## 33. Lab E — phân loại lỗi từ ba nguồn quan sát

Bảng mô phỏng:

| Nguồn | Bằng chứng |
| --- | --- |
| Java application | `READONLY You can't write against a read only replica` |
| Sentinel log | `+switch-master mymaster old-ip old-port new-ip new-port` |
| Redis node | `ROLE` trả `slave` ở endpoint cũ |

### 33.1. Cách suy luận

- Redis endpoint cũ **không nhất thiết đã crash**.
- Sentinel đã thay đổi cấu hình primary.
- App Java còn một connection/endpoint cũ sau failover.
- Gửi `SET` tới replica bị từ chối `READONLY`.
- Cần refresh Sentinel discovery hoặc pool đúng version.

### 33.2. Điều không nên làm

Không bật `replica-read-only no` chỉ để ghi được trên node cũ. Những write này không tự động trở thành dữ liệu chính thức trên primary mới, và có thể bị loại khi đồng bộ.

### 33.3. Kết luận vận hành

Dùng **log Sentinel + ROLE + Java error** để xác định vấn đề routing, thay vì đọc `READONLY` như lỗi file cấu hình startup.

## 34. Quản lý log rotation, retention và lưu trữ tập trung

Bản thân một dòng log rất hữu ích có thể mất giá trị nếu file đã bị rotate hoặc pod bị thay thế trước khi incident được phân tích.

### 34.1. Định nghĩa chính sách log

Một hệ thống Redis production nên xác định:
- Sink: stdout/journal/syslog/file.
- Owner của collector và nơi lưu log tập trung.
- Thời gian lưu hot/cold log.
- Disk quota/local retention để không chiếm volume RDB/AOF.
- Tỷ lệ sampling cho message tần suất cao.
- Quyền truy cập audit và encryption at rest/in transit.
- Cách tìm log của **previous container**/process trước restart.
- Time sync và nhãn service/environment/role.

### 34.2. Rotation trên file có rủi ro riêng

Nếu Redis ghi vào một file, giải pháp rotation phải hiểu server có mở lại file handle như thế nào theo phiên bản và nền tảng.

Một số cách quản lý log dùng copy/truncate hoặc quy trình reopen/restart có thể có trade-off:
- Mất một phần dòng đang ghi khi rotate.
- Tăng I/O khi copy file lớn.
- Giữ file descriptor tới file cũ.
- Đầy disk nếu rotation không đúng.

**Không đưa một cấu hình logrotate vào production theo kiểu copy-paste** khi chưa kiểm tra hành vi Redis process và yêu cầu không mất log của tổ chức.

### 34.3. Collector không nên trở thành điểm gây sập Redis

Nếu log agent CPU/IO cao:
- Giới hạn resource của agent.
- Ưu tiên asynchronous ingestion/buffer phù hợp.
- Dự phòng khi log backend không nhận dữ liệu.
- Không dùng synchronous remote logging trong đường thực thi của mỗi Redis command.
- Tránh debug log volume tạo disk pressure cùng volume persistence.

### 34.4. Log không bảo đảm chính xác tuyệt đối mọi sự kiện

Nếu process bị `SIGKILL`/OOM kill tức thì, Redis có thể **không kịp phát một dòng shutdown**. Không thấy shutdown log không chứng minh server tự nhiên mất dữ liệu; phải xem kernel/container exit/OOM events.

## 35. Runbook tổng hợp: Redis không khởi động sau deploy

### Bước 1 — Dừng các thao tác có thể làm mất chứng cứ

Không:
- Xóa AOF/RDB/manifest để “fix startup”.
- Recreate PVC mà chưa lưu dữ liệu quan trọng.
- Restart vô hạn mà không xem log lần trước.
- Hạ ACL/TLS/protected-mode để truy cập tạm.
- Thay file config của nhiều node cùng lúc.

Nếu có dữ liệu giao dịch, xác định snapshot/backup/replica và rủi ro mất dữ liệu trước mọi thay đổi destructive.

### Bước 2 — Xác định process có chạy không

Quan sát:
- systemd unit status và exit code.
- Docker container restart count.
- Kubernetes pod events/`CrashLoopBackOff`/`OOMKilled`.
- Redis data/log process đang chạy hay không.
- Thời điểm rollout và phiên bản image.

Nếu Redis chưa từng chạy (image pull/PVC chưa mount), chuyển sang xử lý hạ tầng, không săn Redis log không tồn tại.

### Bước 3 — Đọc **log ngay trước exit**

- systemd: `journalctl` đúng unit/boot.
- Docker: `docker logs` đúng container instance.
- Kubernetes: `kubectl logs --previous` và `kubectl describe pod`.
- Redis file: đúng `logfile`, đúng mount, quyền đọc.

Thu một đoạn đủ **trước và sau dòng fatal**, tránh mất context parser/IO.

### Bước 4 — Phân loại phase bị lỗi

```text
Redis không ready
    |
    +-- Fail parse config    -> offending option/value/include
    |
    +-- Fail bind/listen     -> port/IP/socket/TLS
    |
    +-- Fail load ACL/TLS    -> file/permission/format/secret
    |
    +-- Fail load RDB/AOF    -> file health/format/manifest/version
    |
    +-- Fail resource       -> OOM/cgroup/disk/process limits
    |
    +-- Redis ready          -> kiểm tra client/protected mode/
                               Cluster/Sentinel/replication
```

### Bước 5 — Xác minh cấu hình nguồn và quyền

- Chính xác ExecStart/command/args?
- Đúng file `redis.conf`/include không?
- Version Redis tương thích directive?
- File ACL/TLS/volume tồn tại và có quyền?
- Port và bind có hợp lệ trong namespace mạng?
- Có thay đổi secret hoặc container UID/GID?
- Đường RDB/AOF/log có disk quota phù hợp?

Không chỉ chỉnh biến môi trường mà chưa xác nhận service manager có truyền biến đó cho Redis hay không.

### Bước 6 — Khôi phục theo phương án được phê duyệt

Tùy nguyên nhân:
- Rollback cấu hình/release.
- Sửa permission/mount.
- Chỉnh port hoặc mapping khi đã xác nhận ownership.
- Cập nhật TLS cert và Java truststore.
- Khôi phục file persistence từ backup đã kiểm chứng.
- Điều chỉnh startup probe khi Redis cần tải dataset lâu.
- Sửa routing Sentinel/Cluster sau failover.

Những thao tác này thuộc **quy trình vận hành**, không phải lệnh khám phá cần auto-run từ health probe.

### Bước 7 — Xác minh server và dữ liệu

Khi Redis đã chạy, kiểm tra:

```redis
PING
INFO server
INFO persistence
INFO replication
ROLE
```

Nếu Cluster:

```redis
CLUSTER INFO
CLUSTER NODES
```

Nếu Sentinel:

```redis
SENTINEL MASTER mymaster
```

Cần thêm:
- Dữ liệu key/namespace test hợp lệ.
- RDB/AOF thực sự khỏe (nếu có).
- Java clients kết nối/đọc/ghi đúng role và TLS/ACL.
- Số lượng key/tình trạng dữ liệu sau reload phù hợp kỳ vọng.
- Không còn restart loop và error rate cao.
- Xử lý lại các thao tác có outcome unknown theo request ID.

### Bước 8 — Hoàn thành postmortem

Ghi lại:
- Root cause và contributing factors.
- Timeline và evidence (đã redact).
- Vì sao pre-deploy check chưa phát hiện?
- Thời gian nhận biết, thời gian khôi phục.
- Dữ liệu có bị mất/stale không?
- Hành động phòng ngừa: test config compatibility, ACL/TLS mount, PV, probes, log collector.
- Owner và hạn thực hiện.

## 36. Những hiểu lầm thường gặp

| Hiểu lầm | Hậu quả | Cách hiểu đúng |
| --- | --- | --- |
| `PING=PONG` nghĩa Redis chưa từng lỗi | Bỏ qua restart rất ngắn | Xem uptime/run_id/container events |
| Redis server log ghi mọi GET/SET | Không tìm được command và suy sai | Server log khác MONITOR/SLOWLOG |
| Redis AOF là file log vận hành | Đọc sai nguồn | AOF là dữ liệu persistence |
| Không thấy log trong journal nghĩa Redis không có lỗi | Lỗi nằm ở logfile hoặc stdout khác | Kiểm tra log sink và ExecStart |
| `logfile ""` luôn xem được trong Docker | Daemonize có thể đưa stdout đi nơi khác | Foreground và runtime collector |
| `debug` giúp mọi sự cố nhanh hơn | Overhead, disk full, lộ thông tin | Chỉ dùng tạm có phạm vi |
| `notice` không có error nghĩa server khỏe | Client auth errors có thể nằm nơi khác | Đối chiếu ACL LOG/app metrics |
| Redis "initialized" nghĩa dataset đã nạp | Cho traffic quá sớm | Quan sát load/ready/readiness |
| `Ready to accept connections` nghĩa Cluster khỏe | Cluster vẫn có thể fail | CLUSTER INFO/NODES |
| Readiness failure nghĩa process crash | Restart loop khi loading lớn | Phân biệt startup/readiness/liveness |
| Redis khởi động không lên thì gọi CONFIG GET | Không có socket để gọi | Đọc journal/container startup stderr |
| File redis.conf mình sửa luôn được dùng | Có ExecStart/override/includes | Xác minh config source |
| CONFIG SET được giữ sau restart | Drift khi redeploy | Đồng bộ nguồn config |
| `Permission denied` luôn do AOF | Có thể logfile/ACL/TLS/RDB | Xem operation và exact path |
| Disk full là lỗi client | Bỏ root cause storage | Log + OS disk + INFO persistence |
| BGSAVE started nghĩa snapshot đã lưu | Báo durability sai | Đợi status hoàn thành |
| AOF loaded with truncation nghĩa không mất dữ liệu | Có thể mất tail | Đối soát nghiệp vụ |
| Xóa AOF để Redis start là sửa lỗi an toàn | Mất dữ liệu phục hồi | Bảo toàn file và backup |
| `READONLY` là lỗi startup | Client ghi nhầm replica | ROLE/Sentinel discovery |
| `MOVED` là Redis config syntax error | Sửa server sai | Cluster client routing |
| OOMKilled có thể tìm thấy nguyên văn trong Redis log | Process có thể bị kill đột ngột | Xem platform/kernel events |
| ACL LOG ghi mọi lần auth thành công | Đánh giá sai audit | ACL LOG tập trung sự kiện ACL |
| Lấy nguyên URI Redis trong exception để gửi ticket | Lộ credentials | Redact trước |
| Chỉ cảnh báo keyword “error” là đủ | Noise và bỏ sót absence of metrics | Alert kết hợp state/counter/SLO |
| Một dòng `+switch-master` nghĩa app đã reconnect | Đọc/ghi nhầm primary cũ | Theo dõi role và Java errors |
| Log hiện tại đủ dựng lần crash trước | Mất previous incarnation | Central logs/`--previous` |
| Một lần restart không thể làm mất dữ liệu | Bỏ qua AOF/RDB/replication gap | Xem persistence và đối soát |

## 37. Checklist production cho nhật ký và khởi động Redis

1. **Đã biết log sink?** Redis ghi file, stdout, syslog, journal hay collector nào?
2. **Đã biết chính xác ExecStart/command?** Config file, flags và overrides nào đang hiệu lực?
3. **Đã định nghĩa loglevel?** Baseline `notice`/`warning` theo nhu cầu, không bật debug vô hạn.
4. **Daemonize/supervised đúng kiểu deploy?** Foreground cho container khi phù hợp.
5. **Collector thu được startup failures trước ready?**
6. **Collector giữ được previous container/process logs?**
7. **Có timestamp được chuẩn hóa và đồng hồ đồng bộ?**
8. **Có Redis node/role/run_id/pod UID trong context?**
9. **Có thể phân biệt start, restart, failover và reconnect?**
10. **Có alert when Redis never becomes ready?**
11. **Có startup probe cho thời gian load RDB/AOF lớn?**
12. **Có theo dõi RDB/AOF status và lỗi disk/fork/fsync?**
13. **Có đo disk capacity của cả log và persistence?**
14. **Có log rotation/retention được test theo server behavior?**
15. **Có whitelist fields và redact credentials?**
16. **Có bảo vệ ACL file, TLS cert/private key và log artifacts?**
17. **Có test cú pháp config với Redis version đúng trước deploy?**
18. **Có kiểm tra include/override/ConfigMap/secret mount?**
19. **Có đọc previous journal/log khi pod CrashLoopBackOff?**
20. **Có phân loại bind/port/TLS/ACL/persistence trước khi sửa?**
21. **Có quan sát `INFO server` và identity process sau recovery?**
22. **Có quan sát `INFO replication` và role sau failover?**
23. **Có quan sát `CLUSTER INFO` khi Redis Cluster?**
24. **Có quan sát Sentinel events khi dùng Sentinel?**
25. **Có phân biệt client error với server startup error?**
26. **Có idempotency/reconciliation cho writes bị timeout?**
27. **Có backup/restore test trước khi sửa AOF/RDB?**
28. **Có tách log và AOF về retention/permissions/usage?**
29. **Có runbook khôi phục và rollback deployment?**
30. **Có postmortem và hành động phòng ngừa được theo dõi?**

## 38. Câu hỏi tự đánh giá

1. Redis server log khác Redis AOF như thế nào?
2. `SLOWLOG GET` có ghi mọi GET/SET không?
3. `logfile ""` có ý nghĩa gì trong Redis foreground?
4. Vì sao `daemonize yes` kết hợp stdout có thể làm khó xem log?
5. Redis `loglevel debug` có các chi phí gì?
6. Thấy `Ready to accept connections` có đủ chứng minh Cluster khỏe không?
7. Khi Redis abort vì config syntax, có gọi `CONFIG GET` được không?
8. `INFO server run_id` giúp phân biệt restart thế nào?
9. Vì sao PID=1 trong container không chứng minh process chưa restart?
10. `journalctl -u` có luôn chứa file log Redis tự ghi không?
11. Khi CrashLoopBackOff, `kubectl logs --previous` giúp gì?
12. Redis không chạy vì ImagePullBackOff, có Redis startup log không?
13. Lỗi `Address already in use` khác `Connection refused` như thế nào?
14. Có nên tắt protected mode để Java kết nối từ xa ngay không?
15. `WRONGPASS` và `NOPERM` xuất hiện ở đâu trong pipeline quan sát?
16. RDB startup log và AOF startup log khác gì?
17. `BGSAVE` bắt đầu thành công có nghĩa snapshot đã hoàn tất không?
18. Lỗi `MISCONF` nên đối chiếu với những trường `INFO persistence` nào?
19. Redis cắt tail AOF khi load có cần đối soát dữ liệu không?
20. Vì sao `CONFIG SET` có thể mất tác dụng sau pod restart?
21. Khi một node `ROLE=slave` sau Sentinel failover, app ghi vào đó gặp gì?
22. Một dòng Redis warning có đủ để kết luận severity P1 không?
23. Nếu host OOM-kill Redis, vì sao có thể không có shutdown log?
24. Log collector cần redact những thông tin nào?
25. Hãy mô tả quy trình 8 bước điều tra một Redis startup failure trên Kubernetes.

## 39. Tài liệu tham khảo chính thức

- Redis — [Configuration](https://redis.io/docs/latest/operate/oss_and_stack/management/config/): cách cấu hình Redis server, giá trị runtime và thay đổi config.
- Redis — [redis.conf theo mã nguồn](https://github.com/redis/redis/blob/unstable/redis.conf): `loglevel`, `logfile`, `daemonize`, `supervised`, syslog, persistence options. **Đối chiếu đúng tag/version đang chạy**, không lấy nhánh unstable làm cấu hình production mặc định.
- Redis — [CONFIG GET](https://redis.io/docs/latest/commands/config-get/), [CONFIG SET](https://redis.io/docs/latest/commands/config-set/) và [CONFIG REWRITE](https://redis.io/docs/latest/commands/config-rewrite/): truy vấn runtime, thay đổi và ghi lại cấu hình.
- Redis — [INFO](https://redis.io/docs/latest/commands/info/): `server`, `persistence`, `replication`, `clients` và `stats`.
- Redis — [Redis persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB, AOF, startup loading, AOF tail truncation và rewrite.
- Redis — [MISCONF error](https://redis.io/docs/latest/develop/reference/errors/common/misconf/): phân loại lỗi snapshot/AOF và nguyên nhân disk/permission/fork.
- Redis — [ACL LOG](https://redis.io/docs/latest/commands/acl-log/): sự kiện vi phạm ACL và authentication.
- Redis — [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/): thời gian thực thi lệnh được Redis ghi nhận.
- Redis — [MONITOR](https://redis.io/docs/latest/commands/monitor/): quan sát command stream và chi phí/cảnh báo bảo mật.
- Redis — [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): trạng thái giám sát và event failover.
- Redis — [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): cluster state, failure detection và cập nhật topology.
- Redis — [Jedis Java client](https://redis.io/docs/latest/develop/clients/jedis/): kết nối và xử lý Redis trong Java.
- Kubernetes — [Debug running pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): `kubectl describe`, events và troubleshooting.
- Kubernetes — [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/): đọc log container hiện tại và trước đó bằng `--previous`.
- systemd — [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html): lọc log theo unit/boot/time.

**Kết luận:** log Redis là công cụ quan trọng nhất khi server **chưa khởi động đủ để phục vụ `INFO`**; sau khi ready, kết hợp server log với metrics, topology, ACL LOG và Java errors mới có thể chẩn đoán đầy đủ. Hãy xác định **đúng sink, đúng lần chạy, đúng phase**, phân biệt lỗi config/ACL/TLS/port với lỗi tải RDB/AOF và lỗi runtime. Một dòng `Ready to accept connections` không chứng minh dữ liệu/replication/Cluster đều an toàn; một kết nối `PONG` sau restart cũng không xóa lịch sử lỗi. Quy trình đáng tin cậy luôn **thu chứng cứ → phân loại → sửa có kiểm soát → xác minh readiness lẫn dữ liệu → đối soát ảnh hưởng nghiệp vụ**, đồng thời bảo vệ secrets và giới hạn chi phí logging.


