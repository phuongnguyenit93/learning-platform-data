# Quản lý rsyslog và chuyển tiếp log tới máy chủ tập trung

## Mục tiêu và phạm vi

Trong quản trị Linux, đọc log ngay trên máy gặp lỗi thường chưa đủ. Nếu máy đó mất kết nối, đầy đĩa hoặc bị thay đổi trái phép, quản trị viên cần một bản log ở nơi khác để đối chiếu. Bài này xây dựng một luồng cụ thể: máy Ubuntu `app01` chuyển tiếp log của một ứng dụng tới máy Ubuntu `log01`, qua TLS có xác thực hai chiều.

Sau bài học, bạn có thể:

- Phân biệt nguồn nhận log, bộ quy tắc, hành động và hàng đợi của rsyslog.
- Thêm cấu hình mà không thay thế toàn bộ cấu hình Ubuntu đang có.
- Kiểm chứng log đi từ ứng dụng tới tệp trên máy tập trung.
- Thử tình huống máy nhận tạm dừng, đọc lỗi kết nối và hoàn tác cấu hình.

Đây là bài thực hành quản trị trên hai máy bạn được phép quản lý. Các lệnh dừng dịch vụ ở phần thử sự cố chỉ dành cho máy thực hành, không áp dụng trực tiếp cho hệ thống đang thu log sản xuất.

## 1. Hiểu đường đi của một bản ghi

Một cấu hình rsyslog có thể được đọc theo bốn câu hỏi:

| Thành phần | Câu hỏi cần trả lời | Trong bài thực hành |
|---|---|---|
| Input | Bản ghi đi vào bằng đường nào? | Socket log cục bộ ở máy gửi; `imtcp` ở máy nhận |
| Filter/ruleset | Bản ghi nào được xử lý, theo nhóm quy tắc nào? | Chỉ facility `local0` được chuyển tiếp; log từ xa có ruleset riêng |
| Action | Thực hiện việc gì với bản ghi? | `omfwd` gửi qua mạng; `omfile` ghi ra tệp |
| Queue | Giữ bản ghi ở đâu khi action xử lý chưa kịp? | Hàng đợi riêng của action gửi |

```text
app01
  logger / ứng dụng dùng syslog facility local0
           |
     đường nhận log cục bộ
           |
        rsyslog
           +---- quy tắc ghi log cục bộ hiện có
           |
           +---- local0.* -> hàng đợi -> omfwd
                                           |
                                  TCP + TLS, cổng 6514
                                           |
log01                                   imtcp
                                           |
                                 ruleset receive_app01
                                           |
                              /var/log/remote/app01.log
```

Trên Ubuntu dùng systemd, journald và rsyslog có thể cùng tham gia đường đi này. Cách kết nối cụ thể phụ thuộc gói và cấu hình của máy. Không tự nạp thêm `imjournal` chỉ vì thấy `journalctl` đọc được log: nếu cùng một nguồn đã được nhận qua đường khác, bạn có thể tạo bản ghi trùng.

Rsyslog cũng không tự đọc mọi tệp trong `/var/log`. Ứng dụng chỉ ghi ra tệp riêng cần một cơ chế nhập phù hợp, chẳng hạn `imfile`; điều đó nằm ngoài luồng đang xây dựng.

## 2. Chọn giao thức đúng với yêu cầu

| Cách truyền | Điểm cần nhớ |
|---|---|
| UDP | Không có xác nhận giao nhận như TCP; không phù hợp làm mặc định khi cần độ tin cậy |
| TCP thuần | Có kết nối và điều khiển luồng, nhưng nội dung không được mã hóa |
| TCP với TLS | Mã hóa đường truyền và có thể xác thực đầu bên kia bằng chứng thư |
| RELP với TLS | Có cơ chế giao dịch/xác nhận ở tầng ứng dụng; cần cấu hình các module RELP ở cả hai đầu |

Trong cú pháp truyền thống, `@máy:514` biểu thị UDP và `@@máy:514` biểu thị TCP. **Hai dấu `@` không có nghĩa là TLS.** Bài này dùng action tường minh để dễ kiểm tra driver, danh tính máy nhận và hàng đợi. Tham khảo [omfwd của rsyslog](https://docs.rsyslog.com/doc/configuration/modules/omfwd.html).

Đừng suy luận rằng “TCP đã gửi thành công” đồng nghĩa “tệp trên máy nhận đã ghi bền vững”. TCP xác nhận luồng byte; TLS bảo vệ kết nối. Nếu yêu cầu nghiệp vụ cần xác nhận từng thông điệp, hãy đánh giá [omrelp và imrelp](https://docs.rsyslog.com/doc/configuration/modules/omrelp.html), đồng thời thiết kế lưu trữ, hàng đợi và xử lý trùng. Chỉ thay giao thức không tạo ra bảo đảm tuyệt đối không mất hoặc không trùng log.

## 3. Dữ kiện của ví dụ

Dùng hai máy ảo Ubuntu 24.04 LTS có quyền `sudo`:

| Thuộc tính | Máy gửi | Máy nhận tập trung |
|---|---|---|
| Tên dùng cho TLS | `app01.example.test` | `log01.example.test` |
| IP mạng thực hành | `10.20.30.21` | `10.20.30.10` |
| Vai trò | Gửi facility `local0` | Nhận TCP/TLS trên `10.20.30.10:6514` |
| Tệp cấu hình mới | `/etc/rsyslog.d/20-forward-log01.conf` | `/etc/rsyslog.d/20-receive-app01.conf` |

Các địa chỉ trên là dữ kiện mẫu. Nếu mạng máy ảo khác, thay đồng bộ IP, phân giải tên, địa chỉ bind và luật firewall. Không gán thêm IP mẫu lên máy đang dùng một mạng khác.

### Điều kiện về chứng thư

Phần thực hành giả định quản trị viên PKI đã cấp sẵn:

- Một CA tin cậy trực tiếp ký chứng thư cho hai máy.
- Chứng thư máy nhận có DNS SAN `log01.example.test`, dùng được cho TLS server.
- Chứng thư máy gửi có DNS SAN `app01.example.test`, dùng được cho TLS client.
- Mỗi máy có khóa riêng tương ứng; không dùng chung một khóa cho hai máy.
- Chứng thư còn hạn, đồng hồ hai máy đúng và các gói bảo mật được cập nhật.

Trên **mỗi máy**, bộ cấp phát được đặt sẵn trong `/root/rsyslog-provision/`:

```text
ca.pem        Chứng thư công khai của CA
machine.pem   Chứng thư của chính máy đó
machine.key   Khóa riêng tương ứng của chính máy đó
```

Đây là đầu vào cần chuẩn bị, không phải các tệp do cài gói rsyslog tự sinh. Không sao chép khóa riêng của CA lên hai máy. Nếu tổ chức dùng CA trung gian, cần cấp và kiểm tra đủ chuỗi chứng thư theo PKI của tổ chức trước khi tiếp tục. Bài học tập trung vào vận hành rsyslog, không thay thế quy trình cấp chứng thư.

Driver `gtls` hỗ trợ `x509/name` để kiểm tra chứng thư và tên peer. Chế độ `anon` không xác thực peer, vì vậy không dùng nó để “sửa nhanh” lỗi TLS. Xem [các chế độ của gtls](https://docs.rsyslog.com/doc/concepts/ns_gtls.html).

## 4. Chuẩn bị cả hai máy

### 4.1. Cài gói và xem hiện trạng

Chạy trên **cả hai máy**:

```bash
sudo apt update
sudo apt install rsyslog rsyslog-gnutls openssl logrotate

rsyslogd -v
systemctl status rsyslog --no-pager
timedatectl status
```

Gói `rsyslog-gnutls` bổ sung hỗ trợ TLS bằng GnuTLS, phù hợp với `StreamDriver="gtls"` dùng dưới đây. Ubuntu có gói này trong kho cho bản LTS của ví dụ. Xem [thông tin gói chính thức của Ubuntu](https://packages.ubuntu.com/noble/rsyslog-gnutls). Không giả định mọi bản phân phối cài sẵn cùng module hoặc cùng phiên bản rsyslog.

Kiểm tra cấu hình hiện có:

```bash
sudo grep -RnsE 'imtcp|imjournal|omfwd|6514|PrivDrop|IncludeConfig|include\(' \
  /etc/rsyslog.conf /etc/rsyslog.d

getent passwd syslog
getent group syslog
getent group adm
ps -eo user,group,args | grep '[r]syslogd'
```

Ví dụ sử dụng tài khoản dịch vụ `syslog`, nhóm `syslog` để đọc khóa và nhóm `adm` để đọc tệp log. Nếu máy đã được tùy biến dùng tài khoản khác, điều chỉnh quyền theo danh tính thực tế, không cấp `777` để vượt qua lỗi.

Đọc `/etc/rsyslog.conf` để xác nhận có include các tệp `/etc/rsyslog.d/*.conf`. Kiểm tra cả quy tắc chuyển tiếp dạng `@`/`@@` nếu có. Cần xử lý xung đột trước khi làm tiếp nếu:

- `imtcp` đã được nạp hoặc cổng 6514 đã được dùng.
- Máy có cấu hình TLS toàn cục khác.
- Một quy tắc `stop` có thể chặn log trước quy tắc mới.
- Đang có luồng gửi tất cả log tới cùng máy nhận, có thể gây trùng.

Không dán nguyên một `rsyslog.conf` mẫu đè lên cấu hình Ubuntu. Giữ các input và quy tắc ghi log cục bộ đang hoạt động.

### 4.2. Sao lưu trước khi thay đổi

Trên cả hai máy:

```bash
backup="/root/rsyslog-backup-$(date -u +%Y%m%dT%H%M%SZ)"
sudo install -d -m 0700 "$backup"
sudo cp -a /etc/rsyslog.conf /etc/rsyslog.d "$backup/"
printf 'Backup: %s\n' "$backup"
```

Ghi lại đường dẫn được in ra để có thể khôi phục nếu phải chỉnh cấu hình cũ.

### 4.3. Cài chứng thư và đặt quyền

Trên từng máy, dùng bộ chứng thư **của đúng máy đó**:

```bash
sudo install -d -o root -g syslog -m 0750 /etc/rsyslog.d/tls

sudo install -o root -g syslog -m 0644 \
  /root/rsyslog-provision/ca.pem /etc/rsyslog.d/tls/ca.pem
sudo install -o root -g syslog -m 0644 \
  /root/rsyslog-provision/machine.pem /etc/rsyslog.d/tls/machine.pem
sudo install -o root -g syslog -m 0640 \
  /root/rsyslog-provision/machine.key /etc/rsyslog.d/tls/machine.key

sudo openssl verify -CAfile /etc/rsyslog.d/tls/ca.pem \
  /etc/rsyslog.d/tls/machine.pem
sudo openssl x509 -in /etc/rsyslog.d/tls/machine.pem \
  -noout -subject -issuer -dates -ext subjectAltName

sudo -u syslog test -r /etc/rsyslog.d/tls/machine.key
```

Lệnh cuối phải có mã thoát 0. Khi không đọc được khóa, kiểm tra quyền của cả thư mục cha bằng `namei -l`. Bảo vệ cả bản cấp phát trong `/root/rsyslog-provision/` theo quy trình quản lý bí mật; không đưa khóa riêng vào Git hay đính kèm phiếu hỗ trợ.

Trên máy gửi, xác nhận tên máy nhận phân giải đúng:

```bash
getent ahostsv4 log01.example.test
```

Kết quả phải trỏ tới `10.20.30.10`. Trong lab không có DNS, có thể cấu hình ánh xạ đó trong `/etc/hosts` của máy gửi. Tên hệ điều hành, tên trong chứng thư và trường HOSTNAME của thông điệp là các khái niệm khác nhau; chứng thư phải khớp danh tính TLS được cấu hình bên dưới.

## 5. Cấu hình máy nhận log01

### 5.1. Chuẩn bị nơi ghi log

Trên **log01**:

```bash
sudo install -d -o syslog -g adm -m 0750 /var/log/remote
sudo touch /var/log/remote/app01.log
sudo chown syslog:adm /var/log/remote/app01.log
sudo chmod 0640 /var/log/remote/app01.log
```

Không dùng thư mục do người dùng không tin cậy có quyền ghi. Ở đây dùng một tên tệp cố định vì chỉ có một máy gửi, tránh lấy trực tiếp nội dung HOSTNAME do phía gửi cung cấp để tạo đường dẫn.

### 5.2. Tạo bộ nhận TLS và ruleset riêng

Mở `/etc/rsyslog.d/20-receive-app01.conf` bằng `sudoedit`, nhập:

```rsyslog
global(
    DefaultNetstreamDriverCAFile="/etc/rsyslog.d/tls/ca.pem"
    DefaultNetstreamDriverCertFile="/etc/rsyslog.d/tls/machine.pem"
    DefaultNetstreamDriverKeyFile="/etc/rsyslog.d/tls/machine.key"
)

module(
    load="imtcp"
    StreamDriver.Name="gtls"
    StreamDriver.Mode="1"
    StreamDriver.AuthMode="x509/name"
    StreamDriver.PrioritizeSAN="on"
)

ruleset(name="receive_app01") {
    action(
        type="omfile"
        file="/var/log/remote/app01.log"
        template="RSYSLOG_FileFormat"
        fileCreateMode="0640"
        fileOwner="syslog"
        fileGroup="adm"
    )
    stop
}

input(
    type="imtcp"
    address="10.20.30.10"
    port="6514"
    PermittedPeer=["app01.example.test"]
    ruleset="receive_app01"
)
```

Cách đọc cấu hình:

1. Ba đường dẫn trong `global()` trỏ tới CA, chứng thư và khóa của **log01**.
2. `imtcp` mở input dùng driver GnuTLS; mode `1` bật TLS.
3. `x509/name` và `PermittedPeer` chỉ chấp nhận peer có chứng thư hợp lệ với tên được cho phép. Đây không phải phép so sánh chuỗi HOSTNAME trong thông điệp. Tham khảo [PermittedPeer](https://docs.rsyslog.com/doc/reference/parameters/imtcp-permittedpeer.html).
4. Input gắn với `receive_app01`, tách log từ xa khỏi các quy tắc log cục bộ.
5. `omfile` ghi vào tệp cố định. `stop` kết thúc xử lý bản ghi này trong ruleset, không dừng dịch vụ.

Nếu `imtcp` đã được nạp ở cấu hình cũ, không tạo một lần nạp thứ hai. Hợp nhất tham số một cách có chủ đích, chạy kiểm tra cấu hình và xem ảnh hưởng tới các listener khác. Cấu hình bài này giả định chưa có listener mạng rsyslog trước đó. Các tham số input/ruleset được mô tả trong [tài liệu imtcp](https://docs.rsyslog.com/doc/configuration/modules/imtcp.html).

### 5.3. Giới hạn truy cập mạng và kích hoạt

Nếu UFW đã được bật và là firewall đang quản lý máy, thêm đúng nguồn gửi:

```bash
sudo ufw allow from 10.20.30.21 to 10.20.30.10 port 6514 proto tcp
sudo ufw status numbered
```

Không bật UFW một cách mù quáng trong phiên SSH, và không mở `6514/tcp` cho toàn Internet. Nếu máy dùng firewall khác hoặc security group của nền tảng ảo hóa, áp dụng giới hạn tương đương ở đó. Máy gửi cần được phép kết nối ra máy nhận và nhận lưu lượng trả về của kết nối.

Kiểm tra rồi mới restart:

```bash
sudo rsyslogd -N1 &&
sudo systemctl restart rsyslog

systemctl is-active rsyslog
sudo journalctl -u rsyslog -b -n 50 --no-pager
sudo ss -ltnp 'sport = :6514'
```

Kỳ vọng: kiểm tra cấu hình thành công, dịch vụ `active`, socket nghe tại `10.20.30.10:6514`. Nếu `-N1` thất bại, toán tử `&&` ngăn restart. Nó không kiểm chứng máy gửi truy cập được, bắt tay TLS được hoặc tệp sẽ ghi được trong mọi điều kiện. Xem [hướng dẫn chẩn đoán chính thức](https://docs.rsyslog.com/doc/troubleshooting/troubleshoot.html).

## 6. Cấu hình máy gửi app01

### 6.1. Tạo thư mục hàng đợi

Trên **app01**:

```bash
sudo install -d -o syslog -g syslog -m 0700 \
  /var/spool/rsyslog/forward
```

Thư mục phải tồn tại và ghi được bởi tài khoản dịch vụ. Không đặt spool trong `/tmp` hay một filesystem không đủ chỗ.

### 6.2. Chuyển tiếp local0 và vẫn giữ ghi log cục bộ

Tạo `/etc/rsyslog.d/20-forward-log01.conf`:

```rsyslog
global(
    DefaultNetstreamDriverCAFile="/etc/rsyslog.d/tls/ca.pem"
    DefaultNetstreamDriverCertFile="/etc/rsyslog.d/tls/machine.pem"
    DefaultNetstreamDriverKeyFile="/etc/rsyslog.d/tls/machine.key"
)

local0.* action(
    name="send_to_log01"
    type="omfwd"
    target="log01.example.test"
    port="6514"
    protocol="tcp"
    template="RSYSLOG_SyslogProtocol23Format"
    TCP_Framing="octet-counted"

    StreamDriver="gtls"
    StreamDriverMode="1"
    StreamDriverAuthMode="x509/name"
    StreamDriverPermittedPeers="log01.example.test"
    StreamDriver.PrioritizeSAN="on"

    action.resumeRetryCount="-1"
    action.resumeInterval="5"

    queue.type="LinkedList"
    queue.filename="to-log01"
    queue.spoolDirectory="/var/spool/rsyslog/forward"
    queue.size="10000"
    queue.highWatermark="8000"
    queue.lowWatermark="2000"
    queue.maxDiskSpace="1g"
    queue.saveOnShutdown="on"
)
```

Đây là biến thể có bộ lọc và hàng đợi của [cấu hình TLS phía client trong tài liệu rsyslog](https://docs.rsyslog.com/doc/tutorials/tls_cert_client.html). Khóa/chứng thư ở đây là của **app01**; danh tính được phép ở đầu xa là **log01**.

Những quyết định quan trọng:

- `local0.*` gửi mọi severity của facility `local0`. Log `user.notice` hoặc `daemon.info` không được action này chọn. Facility là nhãn phân loại, không phải danh tính được xác thực.
- Không có `stop` sau action gửi, nên các quy tắc ghi cục bộ tiếp theo vẫn có thể xử lý bản ghi. Cần kiểm tra cả các quy tắc trước nó.
- Template trên tạo định dạng thông điệp RFC 5424. `TCP_Framing="octet-counted"` xác định ranh giới thông điệp bằng độ dài, là vấn đề khác với TLS hay định dạng nội dung. Tham khảo [tham số omfwd](https://docs.rsyslog.com/doc/configuration/modules/omfwd.html).
- Action có tên và hàng đợi riêng để dễ theo dõi, đồng thời giảm ảnh hưởng tức thời của đích gửi đang lỗi lên các action khác.
- `action.resumeRetryCount="-1"` yêu cầu tiếp tục thử lại khi action bị suspended; nó không tạo dung lượng lưu vô hạn.

Bật cấu hình trên **app01**:

```bash
sudo rsyslogd -N1 &&
sudo systemctl restart rsyslog

systemctl is-active rsyslog
sudo journalctl -u rsyslog -b -n 50 --no-pager
```

### 6.3. Hàng đợi này bảo vệ đến mức nào?

Với cấu hình trên:

| Tham số | Ý nghĩa |
|---|---|
| `LinkedList` + `queue.filename` | Hàng đợi bộ nhớ có hỗ trợ tràn xuống đĩa |
| `queue.size="10000"` | Giới hạn phần hàng đợi bộ nhớ theo số thông điệp |
| High/low watermark | Bắt đầu tràn xuống đĩa ở ngưỡng cao, trở về chế độ bộ nhớ khi giảm tới ngưỡng thấp |
| `queue.maxDiskSpace="1g"` | Hạn mức dung lượng spool đĩa của queue, không phải hạn mức tệp log tập trung |
| `queue.saveOnShutdown="on"` | Lưu phần đang ở bộ nhớ khi rsyslog dừng có trật tự |

Các tham số này được mô tả trong [General Queue Parameters](https://docs.rsyslog.com/doc/rainerscript/queue_parameters.html). Tên `queue.filename` là tiền tố tệp, không phải đường dẫn thư mục, và phải khác các queue khác cùng nơi lưu.

**Disk-assisted queue vẫn ưu tiên bộ nhớ.** Vài thông điệp chưa tới ngưỡng cao có thể chưa tạo tệp spool. `saveOnShutdown` không chạy được nếu mất điện, kernel crash hoặc tiến trình bị `SIGKILL`. Yêu cầu chống mất dữ liệu kiểu đó cần đánh giá pure disk queue và các tùy chọn đồng bộ/checkpoint, với chi phí I/O tương ứng. Xem [mô hình độ bền của queue](https://docs.rsyslog.com/doc/concepts/queues.html).

## 7. Kiểm chứng toàn tuyến

### 7.1. Kiểm tra TLS trước

Trên **app01**:

```bash
sudo openssl s_client \
  -connect log01.example.test:6514 \
  -servername log01.example.test \
  -CAfile /etc/rsyslog.d/tls/ca.pem \
  -cert /etc/rsyslog.d/tls/machine.pem \
  -key /etc/rsyslog.d/tls/machine.key \
  -verify_return_error \
  -verify_hostname log01.example.test </dev/null
```

Kỳ vọng việc xác minh chứng thư server thành công và không có thông báo server từ chối chứng thư client. Lệnh này giúp phân biệt lỗi TLS với lỗi định tuyến thông điệp; nó **chưa chứng minh** action `omfwd` đã gửi log hay `omfile` đã ghi tệp.

Cả hai đầu đều yêu cầu đúng danh tính. `StreamDriver.PrioritizeSAN="on"` ưu tiên kiểm tra SAN khi chứng thư có SAN, thay vì cho CN cứu một SAN sai. Trong bài, SAN là đầu vào bắt buộc. Xem [quy tắc SAN của gtls](https://docs.rsyslog.com/doc/concepts/ns_gtls.html).

### 7.2. Gửi một marker qua đường nhận cục bộ

Trên **app01**:

```bash
marker="rsyslog-lab-$(date -u +%Y%m%dT%H%M%SZ)"
logger -p local0.notice -t central-lab "$marker path=app01-to-log01"
printf 'Marker: %s\n' "$marker"
```

Trên **log01**, sau một khoảng chờ ngắn:

```bash
sudo grep -F 'rsyslog-lab-' /var/log/remote/app01.log | tail -n 5
```

Đối chiếu đúng marker vừa in ra, không chỉ nhìn thấy một dòng cũ. Kết quả cần chứa thời gian, thông tin máy/app và `path=app01-to-log01`; hình thức chi tiết phụ thuộc thông điệp đầu vào.

Dùng `logger` **không có `-n`** là có chủ ý: bản ghi đi qua rsyslog cục bộ, bộ lọc và hàng đợi vừa cấu hình. Gửi thẳng từ một công cụ tới máy nhận có thể bỏ qua các bước đó.

Thử đối chứng trên **app01**:

```bash
logger -p user.notice -t central-lab 'local-only-facility-check'
```

Thông điệp này không được quy tắc `local0.*` chuyển tiếp. Nếu nó vẫn đến tập trung, kiểm tra xem có action gửi khác trong cấu hình hay không. Khi cần gửi thêm log hệ thống trong thực tế, mở rộng bộ lọc có chủ đích và đánh giá dữ liệu nhạy cảm trước; không đổi ngay thành `*.*` chỉ để làm bài test qua.

## 8. Thử máy nhận tạm dừng và khôi phục

Mục đích là kiểm tra retry và backlog trong **lab**, không mô phỏng mọi kiểu mất dữ liệu.

1. Trên **log01**, dừng bộ nhận:

   ```bash
   sudo systemctl stop rsyslog
   ```

2. Trên **app01**, tạo 100 bản ghi có mã đợt và số thứ tự:

   ```bash
   batch="rsyslog-outage-$(date -u +%s)"
   for i in $(seq 1 100); do
       logger -p local0.notice -t central-lab "$batch seq=$i"
       sleep 0.05
   done
   printf 'Batch: %s\n' "$batch"
   sudo journalctl -u rsyslog --since '-2 minutes' --no-pager
   ```

   Ghi lại mã batch. Tìm thông báo kết nối lỗi hoặc action suspended; nếu chưa thấy, đợi rsyslog phát hiện kết nối hỏng rồi xem lại.

3. Sau khi đã xác nhận action gửi bị suspended, trên **app01** restart có trật tự trong lúc log01 vẫn dừng:

   ```bash
   sudo systemctl restart rsyslog
   sudo ls -lah /var/spool/rsyslog/forward
   sudo journalctl -u rsyslog --since '-2 minutes' --no-pager
   ```

   Đây là phép thử `saveOnShutdown`. Không dùng `kill -9`. Chỉ 100 bản ghi thường chưa vượt watermark 8000, nên việc chưa có spool trước lần restart không chứng minh cấu hình bị lỗi. Cũng không suy số bản ghi còn chờ từ số tệp spool.

4. Trên **log01**, bật lại:

   ```bash
   sudo systemctl start rsyslog
   sudo ss -ltnp 'sport = :6514'
   ```

5. Chờ action phía gửi kết nối lại. Trên **log01**, gán đúng mã batch vừa ghi, không dùng nguyên giá trị minh họa:

   ```bash
   batch='DAN-MA-BATCH-THUC-TE-VAO-DAY'
   sudo grep -F "$batch " /var/log/remote/app01.log | wc -l
   sudo grep -F "$batch " /var/log/remote/app01.log |
       sed -n 's/.*seq=\([0-9][0-9]*\)$/\1/p' |
       sort -n | uniq | wc -l
   ```

Mục tiêu là có 100 số thứ tự phân biệt. Nếu số dòng lớn hơn số thứ tự phân biệt, đã có bản ghi trùng; nếu nhỏ hơn 100, cần tìm số thiếu và chẩn đoán. TCP có thể còn dữ liệu trong buffer khi kết nối hỏng, nên ngay cả phép thử này cũng không phải lời cam kết “không mất log trong mọi sự cố”.

Không xóa tệp queue để làm mất cảnh báo. Queue có thể đang chứa bản ghi duy nhất chưa tới máy nhận.

## 9. Chẩn đoán theo từng tầng

Luôn kiểm tra từ nguồn tới đích, tránh sửa đồng thời nhiều biến.

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| `rsyslogd -N1` báo lỗi | Tên tệp, dòng lỗi, module nạp trùng | Sửa cú pháp/tham số theo phiên bản cài đặt, chưa restart |
| Không có listener 6514 | `systemctl status`, `journalctl -u rsyslog`, `ss` | Kiểm tra input, địa chỉ bind, cổng bị chiếm |
| Máy gửi báo refused/timeout | Phân giải tên, route, firewall, trạng thái máy nhận | Phân biệt không có dịch vụ nghe với gói tin bị chặn |
| TLS báo unknown CA/name mismatch | CA, SAN, danh tính permitted peer, chứng thư đúng máy | Sửa chuỗi tin cậy/tên; không chuyển sang `anon` |
| TLS thành công nhưng tệp không tăng | Marker có đúng `local0`? Input gắn ruleset nào? | Lần theo filter, `stop`, action và đường ghi |
| Permission denied hoặc action file suspended | Chủ sở hữu, mode, thư mục cha, chính sách bảo mật | Cấp đúng quyền tối thiểu, không tắt bảo vệ toàn hệ thống |
| Log tới hai lần | Nhiều đường input hoặc nhiều action gửi | So sánh cấu hình trước khi kết luận là lỗi mạng |
| Không thấy spool khi đích lỗi | Số bản ghi, watermark, trạng thái action | Có thể queue còn ở RAM; xem lỗi và số liệu queue |

Một nhóm lệnh hữu ích:

```bash
sudo journalctl -u rsyslog --since '-10 minutes' --no-pager
sudo namei -l /etc/rsyslog.d/tls/machine.key
sudo namei -l /var/log/remote/app01.log
df -h /var/log /var/spool/rsyslog
df -i /var/log /var/spool/rsyslog
```

Lệnh đường dẫn log hoặc spool chỉ áp dụng ở máy có đường dẫn tương ứng. Nếu quyền Unix đúng mà vẫn bị chặn, kiểm tra log từ AppArmor hoặc cơ chế kiểm soát truy cập đang dùng; không vô hiệu hóa chúng chỉ để thử.

## 10. Vận hành lâu dài: dung lượng, xoay log và danh tính

### Dung lượng không phải là vô hạn

Ước lượng tối thiểu cho một khoảng gián đoạn:

```text
dung lượng thô = số bản ghi/giây × kích thước trung bình × số giây gián đoạn

Ví dụ:
200 bản ghi/giây × 500 byte × 3600 giây
= 360.000.000 byte, khoảng 343 MiB
```

Đây là phép tính lập kế hoạch, không phải kích thước spool đo được. Cần thêm phần dư cho metadata queue, biến động kích thước, đợt tăng tải và tốc độ gửi bù. Đích nhận phải xử lý nhanh hơn tốc độ phát sinh trong giai đoạn xả backlog.

Giới hạn `1g` của queue chỉ là một ngân sách thực hành. Khi queue hoặc filesystem đầy, retry vô hạn không cứu được bản ghi: luồng có thể bị chặn và/hoặc dữ liệu bị loại theo loại input và chính sách queue. Hàng đợi riêng không cách ly vô hạn một đích hỏng.

### Xoay log trên máy nhận

Không để `/var/log/remote/app01.log` tăng mãi. Ví dụ chính sách lab trong `/etc/logrotate.d/rsyslog-remote-lab` trên **log01**:

```text
/var/log/remote/app01.log {
    daily
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    create 0640 syslog adm
    sharedscripts
    postrotate
        /bin/systemctl kill --kill-who=main --signal=HUP rsyslog.service
    endscript
}
```

Kiểm tra trước bằng:

```bash
sudo logrotate -d /etc/logrotate.conf
```

Cấu hình này cần lịch chạy logrotate của hệ thống hoạt động. `rotate 14` giữ tối đa 14 bản xoay, không phải cam kết đủ 14 ngày trong mọi cách chạy. Quy trình đổi tên rồi HUP giúp rsyslog mở tệp mới; chỉ đổi tên mà không báo cho tiến trình có thể khiến nó tiếp tục ghi vào tệp cũ. Tham khảo [omfile và lưu ý xoay tệp](https://docs.rsyslog.com/doc/configuration/modules/omfile.html). Không cấu hình thêm một stanza khác cùng xoay tệp này.

### Theo dõi những gì?

Ngoài trạng thái `active`, cần theo dõi:

- Tuổi của marker/heartbeat gần nhất từ từng máy.
- Action suspended/resumed, backlog và số bản ghi bị loại; có thể dùng `impstats` khi triển khai giám sát.
- Dung lượng và inode của cả kho log lẫn spool.
- Chứng thư sắp hết hạn, lỗi đồng bộ thời gian và thay đổi CA.
- Quyền đọc log và thời hạn lưu theo nhu cầu điều tra, bảo mật và chính sách dữ liệu.

TLS xác thực peer kết nối, không đảm bảo mọi trường trong nội dung log là sự thật. Máy gửi bị chiếm quyền vẫn có thể phát sinh nội dung sai dưới danh tính của chính nó. Khi mở rộng nhiều máy, lập ánh xạ danh tính được phép và vùng lưu riêng; không coi trường HOSTNAME là bằng chứng xác thực.

Trên Ubuntu 24.04 của ví dụ, dùng kiểm tra `-N1` rồi restart có kiểm soát cho các thay đổi cấu hình. Không coi HUP trong quy trình xoay tệp là một cách nạp lại đầy đủ mọi thay đổi cấu hình trên mọi phiên bản rsyslog.

## 11. Hoàn tác mà không làm mất log đang chờ

Nếu chỉ thêm các tệp của bài này:

1. Khi có thể, khôi phục máy nhận trước và chờ backlog phía gửi được chuyển hết.
2. Trên app01, đổi tên `20-forward-log01.conf` sang hậu tố `.disabled` để nó không còn khớp include `*.conf`.
3. Chạy `sudo rsyslogd -N1`, chỉ restart nếu kiểm tra thành công.
4. Trên log01, vô hiệu hóa tương tự `20-receive-app01.conf`, kiểm tra rồi restart.
5. Gỡ đúng luật firewall đã thêm và chính sách logrotate của lab nếu không còn sử dụng.
6. Giữ lại tệp log và spool cần điều tra. Không xóa spool khi chưa xác nhận xử lý xong backlog.

Ví dụ bước phía gửi:

```bash
sudo mv /etc/rsyslog.d/20-forward-log01.conf \
  /etc/rsyslog.d/20-forward-log01.conf.disabled
sudo rsyslogd -N1 &&
sudo systemctl restart rsyslog
```

Nếu trước đó phải hợp nhất với cấu hình cũ, so sánh với bản sao lưu và phục hồi đúng phần đã sửa, tránh đè lên thay đổi hợp lệ của người khác.

## Tiêu chí hoàn thành

Một luồng được coi là thực hành thành công khi có đủ bằng chứng:

- Hai máy vượt kiểm tra cấu hình và rsyslog đang chạy.
- Listener chỉ xuất hiện ở địa chỉ/cổng dự kiến, firewall chỉ cho nguồn cần thiết.
- TLS dùng đúng CA và danh tính hai đầu, không hạ xuống xác thực ẩn danh.
- Marker đi qua rsyslog cục bộ và xuất hiện đúng trong tệp tập trung.
- Bộ lọc facility hoạt động như dự định; các quy tắc ghi cục bộ không bị vô hiệu hóa ngoài ý muốn.
- Đợt thử gián đoạn đã được đối chiếu số thứ tự, đồng thời hiểu giới hạn của TCP và queue.
- Có chính sách dung lượng, xoay log, thay chứng thư và đường hoàn tác.

Điểm cốt lõi: quản lý rsyslog tốt là kiểm soát được toàn bộ đường đi của bản ghi, từ nguồn nhập tới nơi lưu, chứ không chỉ làm cho một cổng mạng mở.

