# Thư mục dữ liệu, tệp nhật ký và quyền hệ điều hành

## 1. Vì sao đường dẫn và quyền hệ điều hành quyết định Redis có hoạt động ổn định?

Redis là hệ thống dữ liệu khóa–giá trị thường xử lý dữ liệu trong bộ nhớ, nhưng **vẫn cần tương tác với hệ thống tệp** để ghi snapshot RDB, lưu các tệp AOF, đọc cấu hình và ghi nhật ký. Khi triển khai thực tế, nhiều sự cố tưởng là lỗi dữ liệu lại bắt nguồn từ việc Redis không được phép tạo tệp, ổ đĩa đầy, thư mục được mount ở chế độ chỉ đọc hoặc tiến trình đang ghi dữ liệu vào một đường dẫn khác với đường dẫn dự kiến.

Trong nhóm bài *Cài đặt và cấu hình* của Redis, ba khái niệm phải được tách bạch:

1. **Thư mục dữ liệu:** nơi Redis ghi dữ liệu bền vững như RDB và AOF theo cấu hình.
2. **Đích ghi nhật ký:** có thể là một tệp log cụ thể hoặc luồng đầu ra của tiến trình được systemd/container thu thập.
3. **Quyền hệ điều hành:** quyết định tiến trình Redis có được đọc cấu hình, đi qua các thư mục, tạo/đổi tên/xóa tệp và ghi nhật ký hay không.

Redis có thể trả lời `PING` thành công nhưng **không ghi được snapshot**; cũng có thể phục vụ cache bình thường nhưng sau khởi động lại không còn dữ liệu mong đợi. Vì vậy, kiểm tra Redis “đang chạy” và kiểm tra “đang ghi bền đúng nơi, đúng quyền” là hai việc khác nhau.

### Kết quả cần đạt sau bài học

- Xác định đường dẫn dữ liệu và log thực tế của một Redis instance.
- Giải thích vai trò của `dir`, `dbfilename`, `appendonly`, `appendfilename`, `appenddirname` và `logfile`.
- Tổ chức quyền truy cập tối thiểu cho tài khoản chạy Redis trên Linux/systemd hoặc trong container.
- Đọc dấu hiệu lỗi quyền, lỗi dung lượng và lỗi mount; xác minh Redis thực sự tạo được dữ liệu bền vững.
- Biết các giới hạn khi đổi đường dẫn, sao lưu, luân chuyển log và chạy nhiều instance.

## 2. Phân biệt các đường dẫn Redis sử dụng

Một cấu hình triển khai trên Linux có thể được hình dung như sau:

~~~text
/etc/redis/
  redis.conf                   # Tệp cấu hình (nơi đặt tùy chọn Redis)

/var/lib/redis/                # Ví dụ thư mục dữ liệu: dir
  dump.rdb                     # RDB nếu cấu hình lưu snapshot
  appendonlydir/               # Ví dụ Redis 7+ khi bật AOF nhiều phần
    appendonly.aof.manifest
    ...                        # Các tệp AOF base/incremental

/var/log/redis/                # Chỉ cần nếu ghi log ra tệp
  redis-server.log
~~~

Đây là **cách bố trí minh họa**, không phải đường dẫn mặc định cho mọi bản cài đặt. Gói hệ điều hành, Docker image, cloud provider và phiên bản Redis có thể dùng đường dẫn khác.

| Thành phần | Nhiệm vụ | Đường dẫn thường gặp | Tùy chọn liên quan |
|---|---|---|---|
| Tệp cấu hình | Lưu lựa chọn khi Redis khởi động | `/etc/redis/redis.conf` | Đường dẫn được truyền cho `redis-server` |
| Thư mục dữ liệu | Thư mục cơ sở để Redis lưu RDB/AOF | `/var/lib/redis` hoặc `/data` | `dir` |
| Tệp snapshot | Ảnh chụp dữ liệu tại một thời điểm | `dump.rdb` trong `dir` | `dbfilename`, các quy tắc `save` |
| Dữ liệu AOF | Nhật ký các thao tác ghi phục vụ khôi phục | Tệp/thư mục AOF nằm dưới `dir` | `appendonly`, `appendfilename`, `appenddirname` |
| Tệp log vận hành | Thông báo khởi động, cảnh báo, lỗi | `/var/log/redis/redis-server.log` nếu cấu hình | `logfile`, `loglevel` |
| Nhật ký do hệ điều hành thu thập | Log stdout/stderr hoặc syslog tùy triển khai | systemd journal hoặc Docker logging | `logfile ""`, cài đặt dịch vụ |

Hai loại “log” rất dễ nhầm:

- **AOF (Append Only File)** là dữ liệu phục vụ **khôi phục trạng thái Redis**. Không dùng AOF thay cho log vận hành.
- **Logfile** chứa **thông tin chẩn đoán của Redis**. Không dùng log vận hành để khôi phục dữ liệu khóa–giá trị.

RDB/AOF và log vận hành có mục tiêu, chính sách lưu giữ, quyền truy cập và cách sao lưu riêng.

## 3. `dir` và `dbfilename`: Redis ghi RDB ở đâu?

Ví dụ trong `redis.conf`:

~~~conf
dir /var/lib/redis
dbfilename dump.rdb
~~~

Với hai thiết lập trên, tệp snapshot dự kiến là:

~~~text
/var/lib/redis/dump.rdb
~~~

`dir` đặt **thư mục làm việc cho hoạt động lưu bền** của Redis. `dbfilename` đặt tên tệp RDB, không phải tên thư mục. Vì vậy phải xét **kết hợp** cả hai giá trị mới biết vị trí snapshot.

Điểm cần nhớ:

- Redis chỉ tạo RDB khi các cơ chế snapshot được kích hoạt: theo quy tắc `save`, khi người quản trị thực hiện `BGSAVE`/`SAVE`, hoặc theo các tình huống liên quan đến quản lý persistence.
- Có `dir` đúng **không có nghĩa** Redis đã có RDB mới nhất; kiểm tra trạng thái lưu và thời điểm snapshot thành công.
- Redis thường cần **quyền ghi trong thư mục**, không chỉ quyền ghi lên một tệp `dump.rdb` đã có. Quy trình lưu an toàn có thể tạo tệp tạm rồi đổi tên tệp.
- Không nên để hai Redis instance không phối hợp cùng ghi vào một thư mục và cùng tên tệp persistence; điều này có thể gây đè lên dữ liệu, lỗi hoặc quá trình khôi phục sai.

Trong một lệnh khởi động thủ công, Redis còn chịu ảnh hưởng từ thư mục làm việc của tiến trình nếu dùng đường dẫn tương đối. Để tránh khó xác định vị trí dữ liệu, nên khai báo **đường dẫn tuyệt đối** cho `dir` ở môi trường triển khai.

## 4. `appendonly` và các tệp AOF

Redis có thể dùng AOF để ghi lại các thao tác thay đổi dữ liệu phục vụ khôi phục. Ví dụ:

~~~conf
dir /var/lib/redis
appendonly yes
appendfilename appendonly.aof
appendfsync everysec
~~~

`appendonly yes` bật AOF. `appendfsync everysec` là một lựa chọn cân bằng thông dụng giữa hiệu năng và cửa sổ mất dữ liệu do sự cố; nó **không bảo đảm tuyệt đối không mất ghi gần nhất**. Chi tiết độ bền phụ thuộc cấu hình, hệ điều hành, lưu trữ và tình huống sự cố.

### Redis 7 trở lên: AOF có thể gồm nhiều tệp

Với kiến trúc AOF nhiều phần, Redis sử dụng các tệp base, incremental và manifest. Tùy chọn `appenddirname` xác định thư mục con chứa chúng, ví dụ:

~~~conf
dir /var/lib/redis
appendonly yes
appendfilename appendonly.aof
appenddirname appendonlydir
~~~

Sơ đồ minh họa:

~~~text
/var/lib/redis/
  dump.rdb
  appendonlydir/
    appendonly.aof.manifest
    appendonly.aof.<sequence>.base.rdb
    appendonly.aof.<sequence>.incr.aof
~~~

Các tên tệp thực tế phụ thuộc phiên bản, quá trình rewrite và cấu hình. Phần `<sequence>` trong sơ đồ là ký hiệu minh họa, **không phải tên tệp cố định**. Phiên bản Redis cũ hơn có thể dùng một tệp AOF và không có `appenddirname`.

Không nên tự ý xóa tệp AOF “cũ” chỉ vì thấy đã có base mới: manifest và các phần AOF liên quan được Redis quản lý để tạo thành trạng thái khôi phục nhất quán. Việc thay đổi đường dẫn AOF cũng phải đi kèm kế hoạch di chuyển dữ liệu, kiểm tra phiên bản và thử khôi phục.

### AOF và RDB cùng tồn tại được không?

Có. Khi bật đồng thời, Redis có thể có cả RDB và AOF. Cả hai đều dùng dung lượng đĩa và có đặc tính khôi phục khác nhau. Khi khởi động, trong cấu hình thông dụng có AOF hợp lệ được bật, Redis ưu tiên dùng AOF để phục hồi dữ liệu. Cần thử nghiệm quy trình khôi phục cho **phiên bản và chính sách persistence cụ thể**, thay vì dựa vào việc các tệp hiện diện trên đĩa.

## 5. `logfile`: tệp log hay stdout?

Redis hỗ trợ ghi thông điệp vận hành ra tệp. Ví dụ:

~~~conf
logfile /var/log/redis/redis-server.log
loglevel notice
~~~

Redis cần tạo/mở được tệp log và thư mục cha phải cho phép thao tác ghi. Nên dùng đường dẫn tuyệt đối. Thư mục `/var/log/redis` **khác** với `dir`; đặt `dir /var/lib/redis` không tự chuyển log về `/var/lib/redis`.

Một lựa chọn khác:

~~~conf
daemonize no
logfile ""
loglevel notice
~~~

`logfile ""` nghĩa là Redis ghi log qua **đầu ra tiêu chuẩn**. Với systemd đã cấu hình thu thập stdout/stderr, log thường xem bằng `journalctl`. Với Docker, log thường xem qua `docker logs`. Nếu tự chạy Redis ở foreground, log có thể hiện trực tiếp trên terminal. Cách thức thu thập cụ thể phụ thuộc dịch vụ khởi chạy Redis.

Không nên vừa dùng file log riêng vừa mặc định chờ nhìn thấy toàn bộ thông điệp trong `docker logs` hoặc `journalctl`. Cần biết log của tiến trình thực sự đang được gửi tới đâu.

### Mức độ chi tiết log

Redis hỗ trợ các mức `debug`, `verbose`, `notice`, `warning`. Mức `notice` thường phù hợp để bắt đầu giám sát thông thường; tăng lên `verbose`/`debug` khi cần chẩn đoán có thể tạo lượng log lớn.

Log ứng dụng Redis có thể chứa thông tin vận hành, địa chỉ kết nối, tên khóa trong một số thông báo lỗi hoặc dữ liệu chẩn đoán khác. Vì vậy cần kiểm soát **quyền đọc và thời hạn lưu giữ**, đồng thời tránh để log lấp đầy phân vùng dữ liệu.

### Luân chuyển và lưu giữ log

- Khi dùng systemd journal, cấu hình retention/giới hạn dung lượng ở hệ thống quản lý journal.
- Khi ghi file trực tiếp, dùng chính sách log rotation phù hợp với Redis và bản phân phối. Cần xác minh cách tiến trình mở lại tệp sau rotation, tránh trường hợp Redis tiếp tục ghi vào tệp đã bị đổi tên.
- Không dùng lệnh xóa tệp đang mở hoặc truncate tùy tiện như một giải pháp quản lý log định kỳ. Việc này có thể làm khó chẩn đoán và không chắc giải phóng dung lượng ngay nếu tiến trình vẫn giữ file descriptor.

## 6. Tài khoản dịch vụ và nguyên tắc quyền tối thiểu

Trên Linux, Redis nên chạy bằng **tài khoản dịch vụ chuyên biệt, không có quyền quản trị**, thường có tên như `redis`. Nhưng tên thật phụ thuộc cách cài đặt; hãy kiểm tra trước khi cấp quyền.

~~~bash
systemctl show redis-server -p User -p Group -p ExecStart
systemctl cat redis-server
~~~

Trong ví dụ dùng gói có service `redis-server`; một số hệ thống sử dụng tên `redis` hoặc unit khác. `User=`/`Group=` trong unit file là căn cứ để biết tiến trình thực thi dưới danh tính nào, song cần đối chiếu cả cấu hình override.

Không nên vận hành Redis bằng `root` chỉ để tránh lỗi `Permission denied`. Chạy với đặc quyền quá cao khiến một sự cố bảo mật ở Redis có thể ảnh hưởng hệ thống tệp lớn hơn mức cần thiết.

### Quyền đọc, ghi và đi qua thư mục

Một tiến trình cần các quyền khác nhau cho từng hoạt động:

| Đối tượng | Quyền Redis thường cần | Lý do |
|---|---|---|
| Tệp cấu hình | Đọc | Đọc tùy chọn khi khởi động |
| Thư mục dữ liệu | Đi qua (`x`), tạo và xóa tệp (`w` cùng `x`) | RDB, AOF, tệp tạm và đổi tên |
| Tệp RDB/AOF có sẵn | Đọc; và quyền cần thiết theo thao tác ghi/rewrite | Nạp dữ liệu, tiếp tục ghi, phục hồi |
| Thư mục log nếu ghi log ra file | Đi qua, tạo/mở tệp để ghi | Tạo và cập nhật file log |
| Tệp log | Ghi; quản trị viên/collector có quyền đọc theo yêu cầu | Ghi thông báo vận hành |
| Thư mục cha của đường dẫn | Ít nhất phải đi qua được | Có quyền với thư mục con nhưng không qua được thư mục cha vẫn thất bại |

Ví dụ, thư mục `/var/lib/redis` thuộc sở hữu `redis:redis` với mode `0750` cho phép chủ sở hữu đọc, ghi và đi qua; nhóm có thể đọc/đi qua; người dùng khác không được vào. Không phải mọi hệ thống đều cần nhóm có quyền đọc: có thể dùng `0700` khi phù hợp.

Tệp cấu hình có thể do `root` sở hữu nhưng cho nhóm dịch vụ đọc, chẳng hạn `root:redis` với `0640`. Khi đó Redis không có quyền ghi trực tiếp vào config; `CONFIG REWRITE` có thể thất bại. Đây thường là lựa chọn có chủ đích ở môi trường quản lý cấu hình bằng công cụ triển khai.

**Quyền hệ điều hành không thay cho kiểm soát truy cập Redis qua mạng.** Redis còn cần bind/network policy, xác thực/ACL và TLS khi phù hợp. Ngược lại, bật ACL không thể sửa lỗi không ghi được `dump.rdb` ở cấp OS.

## 7. Ví dụ thiết lập thư mục trên Linux

Giả sử dịch vụ thật sự chạy dưới `redis:redis`, muốn lưu dữ liệu tại `/var/lib/redis` và sử dụng file log ở `/var/log/redis`.

Trước tiên xem trạng thái hiện tại:

~~~bash
systemctl show redis-server -p User -p Group -p StateDirectory -p LogsDirectory
ls -ld /var/lib/redis /var/log/redis
namei -l /var/lib/redis
~~~

Nếu thư mục chưa tồn tại, có thể tạo theo cách minh họa:

~~~bash
sudo install -d -o redis -g redis -m 0750 /var/lib/redis
sudo install -d -o redis -g redis -m 0750 /var/log/redis
~~~

Nếu distro đã tạo thư mục và đặt chủ sở hữu khác, **kiểm tra cấu hình dịch vụ trước khi thay đổi**. Đừng chạy `chown -R` trên toàn bộ cây dữ liệu khi chưa xác định rõ file đang thuộc instance nào hoặc có dữ liệu sản xuất trong đó.

Kiểm tra quyền bằng chính tài khoản dịch vụ:

~~~bash
sudo -u redis test -w /var/lib/redis && echo "Data directory writable"
sudo -u redis test -w /var/log/redis && echo "Log directory writable"
stat -c '%A %a %U:%G %n' /var/lib/redis /var/log/redis
~~~

Lệnh `test -w` chỉ kiểm tra quyền theo góc nhìn tiến trình thử; nó không kiểm chứng đầy đủ khả năng ghi dưới systemd sandbox, SELinux/AppArmor, quota, mount chỉ đọc hoặc trạng thái đĩa. Để xác minh thực tế, còn phải kiểm tra Redis tạo được file và lưu bền thành công.

**Không dùng `chmod 777`** để “sửa nhanh” một lỗi permission. Cách đó cho mọi người dùng quyền truy cập và thay đổi dữ liệu, trong khi nguyên nhân gốc có thể là sai account, sai đường dẫn hoặc chính sách bảo mật.

### Nếu dùng systemd

Một số unit Redis được cấu hình với các thiết lập hạn chế tệp:

~~~bash
systemctl show redis-server -p ProtectSystem -p ReadWritePaths -p StateDirectory -p LogsDirectory -p WorkingDirectory
systemctl cat redis-server
~~~

Các lựa chọn như `ProtectSystem=`, `ReadWritePaths=`, `StateDirectory=` và `LogsDirectory=` có thể giới hạn đường dẫn mà dịch vụ được ghi hoặc để systemd quản lý việc tạo thư mục. Vì vậy, đổi `dir` từ `/var/lib/redis` sang `/srv/redis-data` có thể cần điều chỉnh **cả Redis config và systemd unit/override**. Việc `chmod` đúng mà systemd vẫn chặn ghi là hoàn toàn có thể.

Không sửa trực tiếp unit do package quản lý khi có thể dùng cấu hình override/định nghĩa deployment thích hợp. Sau khi áp dụng thay đổi, xác minh Redis chạy bằng đúng unit, đúng tài khoản và đúng đường dẫn.

## 8. Ví dụ cấu hình Redis có thể kiểm tra được

Đây là **mẫu minh họa cho Redis 7+ trên Linux dùng systemd thu thập log stdout**, không phải file để chép đè lên mọi máy:

~~~conf
# Duong dan luu tru:
dir /var/lib/redis
dbfilename dump.rdb

# Persistence: can xem xet phu hop voi nhu cau do ben:
appendonly yes
appendfilename appendonly.aof
appenddirname appendonlydir
appendfsync everysec

# Log duoc thu thap tu stdout boi systemd:
daemonize no
logfile ""
loglevel notice
~~~

Với Redis phiên bản không hỗ trợ `appenddirname`, bỏ thiết lập đó và sử dụng cú pháp AOF tương ứng phiên bản. Bản cài đặt bằng Docker thường sử dụng `/data` thay cho `/var/lib/redis`.

Nếu muốn ghi log vào file thay vì stdout, có thể thay:

~~~conf
logfile /var/log/redis/redis-server.log
~~~

Khi đó phải bảo đảm thư mục cha tồn tại và tiến trình có quyền ghi. Quyền với file log và data nên được quản lý độc lập. **Không cấu hình cả hai đích rồi giả định log xuất hiện ở cả hai**.

Trước khi thay đổi cấu hình trên một instance đang chạy, cần biết đường dẫn file cấu hình thực sự do unit khởi động sử dụng, phương pháp reload/restart của bản cài đặt và kế hoạch bảo toàn dữ liệu. Một số lựa chọn persistence áp dụng qua `CONFIG SET`, số khác cần restart hoặc cơ chế chuyển đổi; thay đổi trên runtime cũng có thể không tồn tại sau restart nếu không lưu vào cấu hình do triển khai quản lý.

## 9. Xem cấu hình Redis đang sử dụng thực tế

Đọc file cấu hình trên đĩa chỉ cho thấy **giá trị mong muốn**. Để xem các tùy chọn runtime mà instance đang áp dụng, dùng kết nối quản trị có quyền thích hợp:

~~~redis
CONFIG GET dir
CONFIG GET dbfilename
CONFIG GET appendonly
CONFIG GET appendfilename
CONFIG GET appenddirname
CONFIG GET appendfsync
CONFIG GET logfile
CONFIG GET loglevel
~~~

Có thể thực hiện từ command line:

~~~bash
redis-cli -h 127.0.0.1 -p 6379 CONFIG GET dir
redis-cli -h 127.0.0.1 -p 6379 INFO persistence
redis-cli -h 127.0.0.1 -p 6379 INFO server
~~~

Các ví dụ giả định Redis cục bộ trên port `6379`, không yêu cầu thông tin đăng nhập. Trong thực tế, kết nối quản trị phải xác thực và tuân thủ ACL. Một số môi trường managed Redis hạn chế hoặc không cho phép `CONFIG GET`; nếu vậy, dùng công cụ cấu hình của nhà cung cấp.

Cần phân biệt:

| Câu hỏi | Cách kiểm tra | Ý nghĩa |
|---|---|---|
| Redis đang dùng thư mục dữ liệu nào? | `CONFIG GET dir` | Giá trị runtime, tránh đoán theo đường dẫn gói cài |
| RDB có được ghi thành công không? | `INFO persistence`, `LASTSAVE`, đối chiếu file | Kiểm tra hoạt động lưu bền thật sự |
| AOF có bật và hoạt động không? | `CONFIG GET appendonly`, `INFO persistence` | Kiểm tra cấu hình và trạng thái ghi |
| Log đang xuất ở đâu? | `CONFIG GET logfile`, unit systemd/container | `""` thường là stdout; đường dẫn khác là file |
| Redis chạy dưới người dùng nào? | `systemctl show` và thông tin tiến trình OS | Để cấp quyền đúng account |
| Lỗi nằm ở filesystem hay Redis? | Journal/file log, `df`, `namei`, mount, security policy | Khoanh vùng nguyên nhân |

`INFO persistence` có các trường hữu ích như `rdb_last_bgsave_status`, `aof_enabled` hoặc trạng thái ghi AOF, tùy phiên bản. `LASTSAVE` trả thời điểm lần lưu RDB thành công gần nhất; bản thân nó không chứng minh AOF đã đồng bộ xuống thiết bị lưu trữ.

## 10. Tình huống Docker và container: tập trung vào `/data` và volume

Với Redis image chính thức, `/data` là vị trí dữ liệu quen thuộc. Có thể chạy ví dụ lab bằng volume Docker:

~~~bash
docker volume create redis-lab-data
docker run -d --name redis-lab \
  -p 127.0.0.1:6379:6379 \
  -v redis-lab-data:/data \
  redis:7 redis-server --dir /data --appendonly yes --logfile ""
~~~

Đây là ví dụ **môi trường thử nghiệm**, với tag image minh họa; môi trường sản xuất cần chọn phiên bản/digest kiểm soát được, bảo mật cổng mạng và cấu hình xác thực phù hợp. Khi dùng volume, dữ liệu không nằm trong phần filesystem tạm của container.

Các lệnh quan sát:

~~~bash
docker logs redis-lab
docker exec redis-lab redis-cli CONFIG GET dir
docker exec redis-lab redis-cli INFO persistence
docker volume inspect redis-lab-data
~~~

Không nên khởi động lại container mới không mount volume rồi mong khôi phục dữ liệu trước đó. Nếu dùng **bind mount** từ host thay vì named volume, quyền UID/GID của tiến trình trong container phải phù hợp với thư mục host; tên người dùng trên host và trong container có thể khác nhưng hệ thống kiểm tra quyền theo UID/GID.

Khi vận hành trong Kubernetes, PersistentVolume, mount mode, `runAsUser`/`runAsGroup`/`fsGroup` và chính sách security context có thể quyết định quyền ghi. `fsGroup` chỉ hỗ trợ khi driver và kiểu volume thực sự áp dụng cơ chế quyền đó; không nên coi nó là cách sửa mặc định cho mọi permission error.

Với Windows, có thể học Redis qua Docker hoặc WSL2; đường dẫn Linux trong container/WSL2 không tương đương trực tiếp với ổ `C:\`. Phải xác định dữ liệu được lưu ở volume hay thư mục nào của môi trường đang thực thi Redis.

## 11. Quyền hệ điều hành nâng cao: SELinux, AppArmor, sandbox và mount

Quyền POSIX từ `ls -l` mới là một phần của bức tranh:

### SELinux và AppArmor

Một số bản phân phối bật cơ chế kiểm soát truy cập bắt buộc (MAC) như SELinux hoặc AppArmor. Khi chuyển dữ liệu từ đường dẫn chuẩn sang đường dẫn tự tạo, tiến trình có thể **được phép theo chmod/chown nhưng vẫn bị chính sách MAC chặn**.

Cần kiểm tra log từ kernel/audit tương ứng, rồi áp dụng đúng nhãn SELinux hoặc profile AppArmor theo chính sách tổ chức. Không nên tắt hoàn toàn SELinux/AppArmor chỉ để Redis khởi động.

### Read-only filesystem và quota

Các dấu hiệu khác:

- Thư mục data được mount `ro`: Redis không thể tạo RDB/AOF dù quyền UNIX đủ.
- Dung lượng đĩa hết hoặc inode cạn: Redis không tạo được file mới.
- Quota của tài khoản/container/volume đã đạt giới hạn: `df -h` vẫn có thể còn chỗ nhưng ghi thất bại.
- Chỉ cấp quyền trên thư mục cuối mà thiếu quyền `x` trên một thư mục cha: tiến trình không thể đi qua toàn bộ đường dẫn.
- Đường dẫn trong unit systemd, Redis config và volume mount không thống nhất: dữ liệu được ghi vào nơi khác hoặc đường dẫn không tồn tại.

Lệnh kiểm tra trên Linux:

~~~bash
df -h /var/lib/redis
df -i /var/lib/redis
findmnt /var/lib/redis
namei -l /var/lib/redis
stat -c '%A %a %U:%G %n' /var/lib/redis
~~~

Các lệnh kiểm tra này không thay đổi dữ liệu. Với mount và policy đặc thù, cần bổ sung công cụ của hệ điều hành tương ứng.

## 12. Chẩn đoán lỗi dữ liệu/log theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và hướng xử lý |
|---|---|---|
| Redis không mở được log lúc khởi động | `logfile` trỏ tới thư mục không tồn tại hoặc không có quyền | Đọc log startup, kiểm tra thư mục cha, tài khoản dịch vụ và đích log; tạo thư mục hợp lệ hoặc chuyển sang stdout |
| `BGSAVE` thất bại với `Permission denied` | Không thể tạo tệp tạm, sai owner, sai `dir`, sandbox | `CONFIG GET dir`, `INFO persistence`, `namei -l`, unit systemd, SELinux/AppArmor |
| AOF báo lỗi ghi hoặc rewrite | Đĩa đầy, inode hết, mount ro, permission, quota | Kiểm tra `df`/`findmnt`, trạng thái AOF và log; khôi phục dung lượng/quyền rồi xác minh lại |
| Sau restart dữ liệu không như mong đợi | Chưa bật persistence, dùng nhầm `dir`/volume, snapshot cũ, failover | So khớp config, volume, trạng thái persistence, quy trình startup và replica |
| Log không xuất hiện trong `journalctl` | Redis đang ghi vào file hoặc service không thu stdout | `CONFIG GET logfile`, `systemctl cat`, vị trí đích ghi thực tế |
| Log hoặc dữ liệu nằm trên đĩa khác dự kiến | Cấu hình runtime/working dir/mount khác suy đoán | `CONFIG GET dir`, unit/container mount, kiểm tra tệp thực tế |
| `CONFIG REWRITE` không lưu được | File config không cho user Redis ghi; config được quản lý tập trung | Sửa nguồn cấu hình do deployment quản lý; không cấp thêm quyền bừa bãi |
| Redis trả `MISCONF` khi ghi | Snapshot RDB đã lỗi trong một cấu hình chặn ghi khi persistence thất bại | Đọc `INFO persistence` và log, sửa lỗi lưu trữ; không tắt cơ chế bảo vệ chỉ để che triệu chứng |

### Quy trình tìm nguyên nhân theo thứ tự

1. **Xác nhận đúng instance:** địa chỉ Redis, port, service/container và phiên bản Redis.
2. **Đọc cấu hình runtime:** `dir`, `logfile`, tình trạng `appendonly`, `dbfilename`.
3. **Đọc lỗi chi tiết:** log từ journal/file/container và `INFO persistence`.
4. **Kiểm tra tài khoản và đường dẫn:** UID/GID, quyền của từng thư mục cha, owner của file hiện có.
5. **Kiểm tra nơi lưu trữ:** dung lượng, inode, quota, mount mode, systemd sandbox, MAC policy.
6. **Sửa đúng nguyên nhân:** cấu hình path, owner hoặc policy cần thiết; xác minh việc lưu bền thành công và khả năng khởi động lại có kiểm soát.

Nếu hệ thống đang xử lý dữ liệu quan trọng, không xóa tệp RDB/AOF hoặc chạy các lệnh `FLUSHALL`/`FLUSHDB` chỉ để thử. Chúng có thể làm mất dữ liệu và không giúp tìm nguyên nhân lỗi permission.

## 13. Quan sát log và persistence qua lệnh cụ thể

Trên Linux, khi biết tên unit phù hợp:

~~~bash
systemctl status redis-server
journalctl -u redis-server -b --no-pager -n 100
~~~

Nếu Redis ghi file, đọc quyền và nội dung bằng tài khoản có quyền:

~~~bash
ls -l /var/log/redis/redis-server.log
sudo tail -n 100 /var/log/redis/redis-server.log
~~~

Với `redis-cli`:

~~~redis
PING
CONFIG GET dir
CONFIG GET logfile
INFO persistence
LASTSAVE
~~~

Khi đánh giá RDB trong môi trường **thử nghiệm hoặc cửa sổ bảo trì đã được phép**, có thể yêu cầu một snapshot nền và kiểm tra trạng thái:

~~~redis
BGSAVE
INFO persistence
LASTSAVE
~~~

`BGSAVE` thường khởi tạo thao tác lưu nền, không phải lời bảo đảm ngay lập tức rằng tệp đã được ghi thành công. Cần quan sát đến khi quá trình kết thúc và trạng thái thành công. Snapshot có thể tăng I/O, CPU và bộ nhớ tạm; do đó không dùng làm phép thử tùy tiện trên instance sản xuất đang chịu tải.

## 14. Sao lưu, phục hồi và di chuyển dữ liệu: chỉ sao chép tệp là chưa đủ

Mục đích của RDB/AOF là hỗ trợ khôi phục, nhưng một hệ thống đáng tin cậy cần **quy trình sao lưu và phục hồi được thử nghiệm**:

- **RDB:** chọn bản snapshot đã ghi thành công, sao chép từ trạng thái nhất quán và lưu ở vị trí độc lập với máy/volume nguồn.
- **AOF nhiều phần:** bản sao phải chứa đúng các tệp liên quan cùng manifest nhất quán. Tránh sao chép từng tệp một trong lúc Redis đang rewrite và mặc định cho rằng chúng thuộc cùng một thời điểm.
- **Quyền tệp backup:** giới hạn ai được đọc bản sao vì dữ liệu có thể chứa thông tin nhạy cảm; dùng cơ chế mã hóa và kiểm soát truy cập phù hợp.
- **Khôi phục:** thử trên một Redis instance tách biệt, xác minh dữ liệu, phiên bản định dạng và thời gian phục hồi thực tế.
- **Di chuyển `dir`:** cần thiết kế thời điểm chốt dữ liệu, chuyển toàn bộ tệp persistence phù hợp, đặt lại owner/permission/mount, cập nhật cấu hình dịch vụ và thử startup trước khi đưa lại vào hoạt động.

Một bản backup chỉ đáng tin cậy khi **đã kiểm chứng khả năng restore**. Việc tạo ra một file `dump.rdb` không đồng nghĩa hệ thống sẽ khôi phục đúng mọi dữ liệu mới nhất.

## 15. Tối thiểu hóa quyền và tách tài nguyên theo vai trò Redis

Redis có thể dùng như **cache**, **database** hoặc **message broker** (ví dụ với Streams). Vai trò dữ liệu ảnh hưởng đến yêu cầu file và độ bền:

| Redis dùng làm gì? | Kỳ vọng khi dữ liệu trên đĩa bị mất | Lưu ý với đường dẫn/quyền |
|---|---|---|
| Cache tái tạo được | Có thể cache miss và tải lại dữ liệu gốc | Có thể không cần persistence, nhưng vẫn cần log và nơi hoạt động phù hợp; chú ý eviction |
| Kho phiên/bộ đếm/ranking là dữ liệu chính | Có thể mất trạng thái ứng dụng | Cần kế hoạch RDB/AOF, backup, khôi phục, giám sát ổ đĩa và quyền ghi nghiêm ngặt |
| Redis Streams chứa việc chưa xử lý | Có thể bỏ lỡ công việc hoặc cần tái phát sự kiện | Đánh giá persistence, retention, ack/retry và khôi phục; không chỉ dựa vào stream còn trong RAM |

Trong Redis Cluster hoặc kiến trúc có replica, **mỗi node có cấu hình đường dẫn và quyền truy cập tại host/container của riêng nó**. Đồng bộ qua replication không thay thế quyền ghi trên đĩa của mỗi node, và failover không tự làm cho dữ liệu đã ghi trên primary được bền vững tuyệt đối.

Nếu cache thường xuyên bị eviction trong khi Streams hoặc dữ liệu chính không được phép mất, nên cân nhắc cách ly chúng bằng Redis deployment riêng với hạn mức bộ nhớ, persistence và chính sách vận hành phù hợp. Prefix như `cache:`, `session:` và `stream:` giúp phân loại khóa nhưng không cách ly tài nguyên đĩa hay quyền hệ điều hành.

## 16. Thực hành kiểm chứng có kiểm soát

Các bài tập sau nên thực hiện trên **Redis cục bộ hoặc container lab**, không thao tác lên dữ liệu đang phục vụ người dùng.

### Bài A: Xác định đường dẫn dữ liệu

Chạy:

~~~bash
redis-cli CONFIG GET dir
redis-cli CONFIG GET dbfilename
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appenddirname
redis-cli INFO persistence
~~~

Ghi lại `dir` thực tế. Nếu bật RDB, dự đoán đường dẫn snapshot bằng `dir + dbfilename`. Nếu dùng Redis 7+ với AOF, xác định thư mục con AOF theo `appenddirname`. Kiểm tra đường dẫn có tồn tại và thuộc owner nào mà **không sửa tệp**.

**Câu hỏi:** Vì sao việc nhìn thấy `dump.rdb` chưa đủ khẳng định Redis đang ghi snapshot thành công?

**Gợi ý:** Đây có thể là bản cũ. Cần xem thời điểm và kết quả snapshot gần nhất, cấu hình lưu hiện tại và khả năng ghi tệp mới.

### Bài B: So sánh log file và stdout

Trong một container Redis lab có `logfile ""`:

~~~bash
docker logs redis-lab
docker exec redis-lab redis-cli CONFIG GET logfile
~~~

Quan sát giá trị `logfile` rỗng. So sánh với Redis chạy dưới systemd có `logfile` trỏ tới file: thông điệp sẽ xuất hiện ở đích đã cấu hình, nên cách đọc log cũng khác nhau.

**Câu hỏi:** Nếu `docker logs` trống nhưng Redis vẫn hoạt động, có thể kiểm tra điều gì trước tiên?

**Gợi ý:** Giá trị `logfile`, cách service/container thu stdout/stderr, mức `loglevel` và việc có phát sinh thông báo mới hay không.

### Bài C: Phân tích quyền theo tình huống

Giả sử tài khoản chạy Redis là `redis`, nhưng thư mục dữ liệu có trạng thái:

~~~text
drwx------ root root /srv/redis-data
~~~

Redis sẽ không đi qua/ghi vào thư mục đó nếu không có quyền đặc biệt phù hợp. Trong môi trường lab, xác nhận:

~~~bash
namei -l /srv/redis-data
sudo -u redis test -w /srv/redis-data && echo "Writable" || echo "Not writable"
~~~

Hãy xác định chủ sở hữu dự kiến, quyền cần thiết tại từng cấp và sandbox/SELinux/AppArmor có thể liên quan. **Không dùng `chmod 777`** làm đáp án.

### Bài D: Kiểm tra persistence theo vòng đời container

1. Chạy Redis lab với **named volume** và `appendonly yes`.
2. Thêm khóa thử: `SET lab:durable "hello"`.
3. Kiểm tra trạng thái AOF bằng `INFO persistence`; xác minh không có lỗi ghi.
4. Dừng và khởi động lại **cùng container có volume**, rồi kiểm tra `GET lab:durable`.
5. Giải thích vì sao volume giúp giữ file qua vòng đời container nhưng không tự bảo đảm an toàn khi host/ổ đĩa gặp sự cố.

Đây là thực hành về cơ chế đường dẫn và khôi phục trong môi trường kiểm soát. Muốn đánh giá độ bền khi mất điện, cần phương pháp thử và mức rủi ro riêng.

## 17. Checklist trước khi bàn giao một Redis instance

- [ ] Xác định đúng version, service/container, tài khoản hệ điều hành và file cấu hình đang được sử dụng.
- [ ] `CONFIG GET dir`, `dbfilename`, `appendonly`, `appenddirname` khớp thiết kế lưu trữ.
- [ ] Redis có quyền cần thiết trên thư mục dữ liệu, file persistence và tất cả thư mục cha.
- [ ] Đã kiểm tra systemd sandbox, SELinux/AppArmor và mount/volume nếu có.
- [ ] `logfile` rõ ràng: ghi file có rotation hoặc stdout được hệ thống thu thập.
- [ ] Giám sát dung lượng, inode, trạng thái RDB/AOF và lỗi persistence/log.
- [ ] Cấu hình persistence đáp ứng mục tiêu mất dữ liệu và thời gian phục hồi chấp nhận được.
- [ ] Có backup đủ thành phần, hạn chế quyền đọc và đã thử restore độc lập.
- [ ] Tránh cho nhiều instance ghi đè chung một cây dữ liệu.
- [ ] Quyền mạng, xác thực và ACL/TLS (nếu cần) được quản lý riêng với quyền hệ thống tệp.

### Các lỗi suy nghĩ cần tránh

**“Redis chạy trong RAM, không cần ổ đĩa.”** Sai nếu cần RDB/AOF hoặc log file; ngay cả khi không bật persistence, vẫn phải hiểu đích log và cấu hình khởi chạy.

**“`PING` trả `PONG` nghĩa là đã an toàn.”** Sai vì lệnh kiểm tra kết nối không chứng minh có thể snapshot, AOF hoạt động hay có backup.

**“Cấp root/chmod 777 là xong.”** Sai vì tăng phạm vi rủi ro, không sửa được các vấn đề mount, quota hoặc policy bảo mật.

**“AOF là file log cho kỹ sư đọc lỗi.”** Sai: AOF là dữ liệu phục hồi; log vận hành nằm ở `logfile` hoặc hệ thống thu thập log.

**“Có replica nên không cần backup.”** Sai: replication có thể lan truyền thao tác xóa nhầm hoặc trạng thái sai, và một số ghi mới có thể mất trong sự cố failover.

## 18. Tổng kết

Để vận hành Redis ổn định, cần quản lý cả **dữ liệu**, **log** và **quyền hệ điều hành** như một phần của kiến trúc. `dir` và các tùy chọn RDB/AOF xác định nơi Redis lưu dữ liệu; `logfile` xác định nơi Redis ghi thông tin chẩn đoán; tài khoản dịch vụ, quyền thư mục, systemd sandbox và volume quyết định tiến trình thực sự có thể thao tác trên những đường dẫn đó hay không.

Hãy luôn kiểm tra cấu hình **runtime**, kiểm chứng khả năng ghi bền, quan sát log và thử phục hồi theo đúng mục tiêu nghiệp vụ. Những thói quen này đặc biệt quan trọng khi Redis được dùng làm database chính, kho cache hoặc hàng đợi/Streams, cũng như khi triển khai replication, clustering và ứng dụng Java kết nối tới nhiều Redis instance.
