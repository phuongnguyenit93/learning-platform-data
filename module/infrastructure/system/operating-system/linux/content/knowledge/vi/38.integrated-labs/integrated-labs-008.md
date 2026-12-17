# Chẩn đoán các tình huống đầy đĩa, lỗi dịch vụ, mất DNS và OOM

## 1. Mục tiêu và phạm vi thực hành

Trong quản trị Linux, “ứng dụng không chạy” chỉ là triệu chứng. Đầy filesystem có thể làm dịch vụ ngừng ghi dữ liệu; DNS hỏng có thể làm APT, Snap hoặc một API cùng thất bại; tiến trình bị kết thúc vì thiếu bộ nhớ có thể trông giống lỗi ứng dụng. Bài thực hành tổng hợp này rèn cách tìm **nguyên nhân có bằng chứng**, khôi phục có kiểm soát và kiểm tra lại từ góc nhìn người dùng.

Sau bài học, bạn cần:

- Phân biệt hết block, hết inode, file đã xóa nhưng vẫn mở và filesystem chỉ đọc.
- Đọc trạng thái systemd, log và cấu hình hiệu lực thay vì khởi động lại liên tục.
- Tách lỗi kết nối IP, phân giải tên, TLS và HTTP; tìm đúng nơi quản lý DNS.
- Phân biệt kernel OOM toàn máy, OOM trong cgroup và hành động của `systemd-oomd`.
- Viết biên bản ngắn gồm triệu chứng, bằng chứng, nguyên nhân, thay đổi, kết quả và phòng ngừa.

Môi trường tham chiếu là **Ubuntu Server LTS 22.04/24.04**, systemd, Netplan với renderer `networkd`. Nhánh bộ nhớ sử dụng cgroup v2. Ubuntu Desktop có thể dùng NetworkManager; không áp nguyên cấu hình server cho desktop. Trên bản phân phối khác, tên gói và công cụ cấu hình mạng có thể khác nhưng quy trình suy luận vẫn dùng được.

> Toàn bộ số liệu, tên dịch vụ và log tình huống bên dưới là **dữ liệu giả lập để phân tích**, không phải kết quả đã chạy. Bài không yêu cầu làm đầy đĩa, làm cạn inode, gây OOM thật hoặc làm mất DNS thật.

## 2. Chuẩn bị và hàng rào an toàn

### 2.1. Môi trường được phép

Ưu tiên giải bài bằng dữ liệu giả lập. Nếu muốn thử lệnh:

1. Dùng VM bỏ đi do bạn sở hữu hoặc được phép quản trị; không dùng máy chủ dùng chung.
2. Tạo snapshot trước thay đổi. Không gắn ổ dữ liệu thật hoặc thư mục chia sẻ có quyền ghi từ host.
3. Chỉ cấp tài nguyên trong khả năng của host, chẳng hạn 1 vCPU, 2 GiB RAM và một ổ hệ thống có đủ chỗ trống. Không tăng tài nguyên chỉ để thử gây áp lực.
4. Có console của hypervisor, không dựa duy nhất vào SSH khi sửa mạng.
5. Chỉ chạy một nhánh phù hợp; không dán toàn bộ các khối lệnh nối tiếp.
6. Dừng nếu đích thực tế không khớp giả định, không có đường khôi phục, hoặc host có dấu hiệu chịu tải.

Các địa chỉ `10.10.10.0/24`, interface `enp1s0`, tên `api.lab.example` và đường dẫn `/srv/lab` đều là ví dụ. Chúng **không có sẵn** trên VM của bạn. Chỉ dùng chúng nếu mạng lab đã được cấu hình đúng; tên miền ví dụ không phải một dịch vụ Internet để thử.

Công cụ cơ bản gồm `df`, `du`, `findmnt`, `systemctl`, `journalctl`, `ip`, `free` và `vmstat`. `lsof` và `dig` có thể chưa được cài. Nếu chuẩn bị VM mới, cài gói `lsof` và `dnsutils` khi máy còn khỏe; không cố cài thêm gói vào hệ thống đang hết chỗ hoặc mất DNS.

### 2.2. Ghi nhận môi trường trước khi giải

Các lệnh sau chỉ đọc thông tin:

```bash
date -Is
cat /etc/os-release
uname -r
systemctl --version
findmnt -T /
findmnt -t cgroup2
systemctl --failed --no-pager
```

Ghi lại phiên bản Ubuntu, kernel, systemd, thời điểm và múi giờ. Tài liệu upstream có thể mô tả tùy chọn mới hơn bản LTS đang dùng; kiểm tra `man` tại máy trước khi áp dụng tùy chọn lạ. Không nâng cấp kernel, đổi bản phân phối hay nâng cấp LTS như bước “thử sửa” đầu tiên.

## 3. Quy trình chẩn đoán chung

### 3.1. Sáu bước cho mọi sự cố

| Bước | Câu hỏi cần trả lời | Sản phẩm |
| --- | --- | --- |
| Khoanh vùng | Một ứng dụng, một VM hay nhiều máy? Từ khi nào? | Phạm vi và mốc thời gian |
| Giữ bằng chứng | Có log, trạng thái, cấu hình trước khi restart không? | Trích đoạn nhỏ, có thời gian |
| Đặt giả thuyết | Có ít nhất hai nguyên nhân hợp lý nào? | Danh sách cần phân biệt |
| Kiểm tra ít rủi ro | Lệnh nào loại trừ được một giả thuyết? | Kết quả và cách diễn giải |
| Sửa tối thiểu | Thay đổi nào đúng nguyên nhân và có rollback? | Một thay đổi được kiểm soát |
| Xác minh | Chức năng thật đã hoạt động và lỗi không tái diễn chưa? | Kiểm tra trước/sau |

Không ghi cả bộ log lớn vào filesystem đang đầy. Có thể giữ một trích đoạn đã loại bí mật qua console hoặc một nơi lưu bằng chứng được phép, còn đủ dung lượng. Log và cấu hình có thể chứa token, tên tài khoản, địa chỉ nội bộ; không đưa nguyên văn lên diễn đàn công khai.

`journalctl` cho phép lọc theo unit, boot và khoảng thời gian. Ví dụ dưới giới hạn số dòng; thay cửa sổ 15 phút bằng khoảng xảy ra sự cố nếu cần. Xem [tài liệu journalctl của systemd](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

```bash
sudo journalctl -b -u lab-api.service --since "-15 min" -n 80 --no-pager
sudo journalctl -b -k --since "-15 min" -n 120 --no-pager
```

Nếu sự cố thuộc boot trước, kiểm tra `journalctl --list-boots` rồi chọn đúng boot. `-b -1` chỉ có dữ liệu nếu log boot trước còn được lưu. Không thấy log không đồng nghĩa sự cố chưa từng xảy ra.

### 3.2. Bảng định hướng, chưa phải kết luận

| Dấu hiệu ban đầu | Kiểm tra tiếp | Điều chưa được kết luận |
| --- | --- | --- |
| `No space left on device` | Filesystem của đường dẫn, block, inode | Không chắc ổ vật lý đã đầy |
| `Read-only file system` | Mount options, log kernel/I/O | Không phải lỗi hết chỗ thông thường |
| `status=203/EXEC` | Executable, interpreter, quyền, unit/drop-in | Chưa chắc ứng dụng có lỗi logic |
| `Temporary failure in name resolution` | IP/route, resolver, DNS upstream | Chưa chắc mất Internet |
| `code=killed, status=9/KILL` hoặc mã 137 | Log kernel, cgroup, oomd, lịch sử thao tác | Chưa đủ để kết luận OOM |

## 4. Ca A: “Đã xóa log nhưng vẫn hết chỗ”

### 4.1. Đề bài và dữ kiện

VM có filesystem ext4 riêng tại `/srv/lab`. Dịch vụ `lab-writer.service` ghi log vào đó. Người vận hành xóa một log lớn qua tên file, nhưng ứng dụng vẫn báo không ghi được dữ liệu.

Dữ liệu giả lập, các kích thước `-h` đã được làm tròn:

```text
$ df -hT /srv/lab
Filesystem     Type  Size  Used Avail Use% Mounted on
/dev/vdb1      ext4  2.0G  2.0G     0 100% /srv/lab

$ df -i /srv/lab
Filesystem     Inodes IUsed  IFree IUse% Mounted on
/dev/vdb1      131072  2048 129024    2% /srv/lab

$ sudo du -xsh /srv/lab
128M    /srv/lab

$ sudo lsof -nP +L1
COMMAND   PID USER   FD TYPE DEVICE   SIZE/OFF NLINK NODE NAME
labwrite 2310 lab    4w REG  252,17 1879048192     0  901 /srv/lab/app.log (deleted)
```

Thông tin bổ sung: file `app.log` là file thường không sparse; PID 2310 thuộc `lab-writer.service`. Thiết bị của file khớp filesystem `/srv/lab`.

**Nhiệm vụ:** Nêu nguyên nhân khả dĩ nhất, một bằng chứng loại trừ hết inode, cách giải phóng chỗ không xóa dữ liệu tùy tiện và cách xác minh.

### 4.2. Các phép đo đúng chỗ

Đối chiếu đường dẫn ứng dụng thực sự ghi, không chỉ chạy `df /`:

```bash
findmnt -T /srv/lab
df -hT /srv/lab
df -i /srv/lab
sudo du -xhd1 /srv/lab
sudo lsof -nP +L1
```

- `df` báo tình trạng filesystem chứa đường dẫn; `-i` xem inode thay vì block. Xem [GNU df trong bộ manpage Debian](https://manpages.debian.org/bookworm/coreutils/df.1.en.html).
- `du -xhd1` tổng hợp dữ liệu nhìn thấy theo cây thư mục, không đi sang filesystem khác. `-d1` chỉ giới hạn độ sâu **hiển thị**, vẫn có thể phải duyệt nhiều file bên dưới; chỉ dùng ở cây lab nhỏ. Xem [GNU du](https://manpages.debian.org/bookworm/coreutils/du.1.en.html).
- `lsof +L1` tìm file đang mở có link count nhỏ hơn 1. Đối chiếu thiết bị, PID, inode và unit, không chỉ dựa vào chuỗi tên. File đã unlink vẫn có thể chiếm chỗ cho tới khi tham chiếu cuối cùng được đóng. Xem [hướng dẫn chính thức của lsof](https://lsof.readthedocs.io/en/latest/tutorial/).

`df` và `du` không phải hai phép đo đồng nhất. Metadata, block dành riêng, snapshot, dữ liệu bị mount che khuất hoặc quyền duyệt thiếu cũng có thể tạo chênh lệch. Chênh lệch lớn chỉ mở ra giả thuyết; dòng `lsof` và việc đối chiếu filesystem mới làm giả thuyết file mở đáng tin hơn.

### 4.3. Tự đối chiếu và phương án khôi phục

**Kết luận cho dữ kiện này:** filesystem hết block khả dụng, không hết inode. File log 1,75 GiB đã mất tên trong thư mục nhưng còn được tiến trình giữ mở; việc xóa tên không giải phóng toàn bộ chỗ của file.

Trình tự hợp lý:

1. Giữ trích đoạn log và xác nhận log cũ có cần bảo toàn không. Nếu cần cứu nội dung, dừng thao tác xóa/đóng file và dùng quy trình khôi phục đã được phê duyệt.
2. Xác định chương trình có hỗ trợ reopen log hoặc quy trình rotate chính thức không. Không gửi tín hiệu tùy đoán.
3. Nếu không có reopen, lên lịch dừng/khởi động lại **đúng dịch vụ**, sau khi đánh giá mất kết nối và dữ liệu đang xử lý. Việc đóng tham chiếu cuối cùng cho phép kernel thu hồi chỗ.
4. Đo lại `df`, kiểm tra file deleted còn mở, rồi thực hiện một giao dịch nhỏ của ứng dụng.

Không dùng `kill -9` hàng loạt, không ghi đè `/proc/PID/fd/N`, không xóa cả `/var/log` và không xóa file dữ liệu cơ sở dữ liệu để lấy chỗ.

Nếu journal mới là thành phần lớn, xem `journalctl --disk-usage` và chính sách lưu giữ trước. Vacuum journal là **xóa bằng chứng lịch sử**, không phải kiểm tra chỉ đọc; nó chủ yếu xử lý journal đã archive và không thay thế việc tìm nguồn tăng trưởng.

### 4.4. Ba nhánh biến thể cần nhận ra

| Dữ kiện thay đổi | Hướng chẩn đoán | Không nên làm |
| --- | --- | --- |
| `df -h` còn nhiều chỗ, `df -i` đạt 100% | Quá nhiều file nhỏ trên filesystem đó; kiểm tra retention của cây dữ liệu liên quan | Tạo thêm hàng triệu file để thử |
| `df` còn chỗ, ứng dụng báo `Disk quota exceeded` | Quota của user/group/project và tài khoản chạy dịch vụ | Chỉ mở rộng ổ rồi coi đã xong |
| `findmnt` cho thấy `ro`, kernel có lỗi I/O | Điều tra storage/filesystem, bảo toàn dữ liệu, quy trình phục hồi offline | Ép remount rw hoặc chạy fsck trên filesystem đang mount |

Phòng ngừa phù hợp ca A là sửa cơ chế rotate/reopen, đặt retention và theo dõi cả dung lượng lẫn inode. Thêm ổ chỉ trì hoãn tái diễn nếu log tăng không giới hạn.

## 5. Ca B: Dịch vụ không khởi động sau một thay đổi

### 5.1. Đề bài và dữ kiện

Ca B độc lập với ca A. Filesystem còn chỗ, bộ nhớ không có cảnh báo. Sau thay đổi unit, `lab-api.service` thất bại:

```text
Active: failed (Result: exit-code)
Process: 2450 ExecStart=/opt/lab-api/bin/api-v2 (code=exited, status=203/EXEC)

Trích journal:
Failed to locate executable /opt/lab-api/bin/api-v2: No such file or directory

Trích systemctl cat:
# /etc/systemd/system/lab-api.service.d/override.conf
[Service]
ExecStart=
ExecStart=/opt/lab-api/bin/api-v2

Thông tin phát hành:
Bản đang được triển khai hợp lệ dùng /opt/lab-api/bin/api-v1.
File api-v2 không tồn tại; drop-in vừa đổi nhầm đường dẫn.
```

**Nhiệm vụ:** Chỉ ra lỗi ở tầng systemd hay tầng ứng dụng, nơi cần sửa và các kiểm tra trước khi start lại.

### 5.2. Thu thập bằng chứng

```bash
systemctl status lab-api.service --no-pager -l
systemctl show lab-api.service   -p LoadState -p ActiveState -p SubState -p Result   -p ExecMainCode -p ExecMainStatus -p NRestarts   -p FragmentPath -p DropInPaths
systemctl cat lab-api.service
sudo journalctl -b -u lab-api.service --since "-15 min" -n 80 --no-pager
namei -l /opt/lab-api/bin/api-v2
```

`status` cho ảnh chụp hiện tại; `cat` giúp thấy unit và drop-in; `show` lấy các thuộc tính cần đối chiếu. Sau khi sửa unit/drop-in cần `daemon-reload`; lệnh này không tự restart tiến trình. `reset-failed` xóa trạng thái thất bại và bộ đếm giới hạn khởi động, không sửa nguyên nhân. Xem [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Mã `203/EXEC` chỉ việc thực thi chương trình thất bại. Ngoài file không tồn tại, còn có thể là thiếu quyền truy cập/thực thi, thiếu interpreter của script hoặc môi trường không cho thực thi. `200/CHDIR` hướng tới `WorkingDirectory`; `217/USER` hướng tới thiết lập người dùng. Không coi mọi mã khác 0 là cùng một lỗi. Xem [bảng exit code của systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Process%20Exit%20Codes).

### 5.3. Tự đối chiếu và khôi phục

Trong ca này, chương trình chưa chạy được vì **drop-in trỏ nhầm executable**, không có bằng chứng ứng dụng v1 bị hỏng.

1. Sao lưu đúng drop-in vừa thay đổi và giữ lại nội dung lỗi.
2. Sửa duy nhất đường dẫn nhầm về bản phát hành hợp lệ. Kiểm tra quyền các thư mục cha và executable dưới đúng tài khoản dịch vụ.
3. Chạy `systemd-analyze verify` với đường dẫn unit thật đã xác định từ `FragmentPath`. Công cụ giúp phát hiện vấn đề unit nhưng không chứng minh nghiệp vụ của ứng dụng đúng. Xem [systemd-analyze verify](https://www.freedesktop.org/software/systemd/man/latest/systemd-analyze.html#systemd-analyze%20verify%20FILE%E2%80%A6).
4. Nạp lại cấu hình; nếu đã bị chặn vì khởi động thất bại quá nhiều lần thì mới reset trạng thái, sau đó start có kiểm soát.

Ví dụ các lệnh thay đổi trạng thái, **chỉ sau khi đã sửa đúng file**:

```bash
sudo systemctl daemon-reload
# Chỉ cần khi đã chạm start limit hoặc cần xóa trạng thái cũ để thử lại:
sudo systemctl reset-failed lab-api.service
sudo systemctl start lab-api.service
```

Xác minh bằng trạng thái, log mới và health check do ứng dụng cung cấp. Nếu ứng dụng phục vụ HTTP cục bộ tại cổng lab 8080, có thể dùng:

```bash
sudo ss -lntp 'sport = :8080'
curl --noproxy '*' --connect-timeout 2 --max-time 5   --fail http://127.0.0.1:8080/health
```

Chỉ dùng URL này nếu ứng dụng lab thực sự định nghĩa nó. Port đang listen không chứng minh truy cập từ client hoạt động; HTTP 200 cũng chưa chứng minh truy vấn cơ sở dữ liệu hay toàn bộ chức năng đúng.

Không dùng `chmod -R 777`, không đổi sang chạy root, không tắt AppArmor hoặc bỏ mọi giới hạn bảo vệ để “cho chạy được”. Nếu log báo permission denied, điều tra đúng quyền, đường dẫn và policy liên quan.

## 6. Ca C: Có địa chỉ IP nhưng không phân giải tên được

### 6.1. Đề bài và dữ kiện

Mạng lab giả lập được quản lý bởi bạn:

| Thành phần | Giá trị |
| --- | --- |
| Client Ubuntu | `10.10.10.10/24`, interface `enp1s0` |
| Gateway | `10.10.10.1` |
| DNS đúng của lab | `10.10.10.2` |
| DNS cũ đã ngừng phục vụ | `10.10.10.99` |
| Bản ghi cần dùng | `api.lab.example` → `10.10.10.20` |
| Nơi quản lý cấu hình | Netplan, renderer networkd, địa chỉ tĩnh |

Dữ kiện giả lập:

```text
ip -br address: enp1s0 UP 10.10.10.10/24
ip route: default via 10.10.10.1 dev enp1s0
Kiểm tra dịch vụ lab theo IP: thành công

resolvectl status enp1s0:
Current DNS Server: 10.10.10.99
DNS Servers: 10.10.10.99

resolvectl query api.lab.example:
... query timed out ...

dig @10.10.10.2 api.lab.example A +time=2 +tries=1:
status: NOERROR
api.lab.example. 60 IN A 10.10.10.20

readlink -f /etc/resolv.conf:
/run/systemd/resolve/stub-resolv.conf
```

**Nhiệm vụ:** Khoanh vùng lỗi, đề xuất sửa tạm và sửa bền vững, đồng thời giữ khả năng khôi phục mạng.

### 6.2. Đi theo từng lớp

Các truy vấn dưới chỉ hướng vào hạ tầng lab bạn được phép kiểm tra:

```bash
ip -br address
ip route
ip route get 10.10.10.2
systemctl status systemd-resolved.service --no-pager
resolvectl status
readlink -f /etc/resolv.conf
getent ahosts api.lab.example
resolvectl query api.lab.example
dig @10.10.10.2 api.lab.example A +time=2 +tries=1
```

- Có IP chưa chứng minh route đúng. `ip route get` cho quyết định định tuyến, chưa chứng minh gói đã đến đích.
- `getent` kiểm tra đường tra cứu NSS của hệ thống, có thể có kết quả từ `/etc/hosts` chứ không riêng DNS.
- `resolvectl status/query` xem cấu hình resolver và thử truy vấn qua systemd-resolved. Xem [resolvectl](https://www.freedesktop.org/software/systemd/man/latest/resolvectl.html).
- `dig @DNS` thử trực tiếp server được chỉ định; thành công không có nghĩa ứng dụng đang dùng đúng server đó.
- Một ping thất bại có thể do ICMP bị chặn; không dùng nó làm bằng chứng duy nhất rằng IP mất kết nối.

Nếu `dig` trả `NXDOMAIN`, đó khác timeout: resolver đã trả lời rằng tên không tồn tại. `SERVFAIL` lại cần xem lỗi phía resolver, upstream hoặc xác thực DNS. Không thay DNS ngẫu nhiên khi chưa đọc loại lỗi.

Ubuntu thường dùng systemd-resolved với stub `127.0.0.53`. Đây là địa chỉ loopback của resolver cục bộ, không phải DNS upstream “sai vì là địa chỉ nội bộ”. Các chế độ `/etc/resolv.conf` và nguồn DNS có thể khác nhau; xác định thực tế trước khi sửa. Xem [systemd-resolved](https://www.freedesktop.org/software/systemd/man/latest/systemd-resolved.service.html).

### 6.3. Tự đối chiếu: sửa đúng chủ sở hữu cấu hình

**Kết luận cho ca này:** client còn trỏ tới DNS cũ `10.10.10.99`. DNS đúng trả bản ghi mong đợi, còn đường phân giải mặc định timeout. Đây không phải bằng chứng phải sửa APT, cài lại Snap hay sửa ứng dụng.

Một phép thử tạm, chỉ trên interface lab đã xác nhận:

```bash
sudo resolvectl dns enp1s0 10.10.10.2
resolvectl status enp1s0
resolvectl query api.lab.example
getent ahosts api.lab.example
```

Đây là thay đổi runtime, có thể bị ghi đè khi interface được cấu hình lại; không coi là sửa bền vững. Có thể bỏ cấu hình runtime bằng `sudo resolvectl revert enp1s0`, sau đó kiểm tra lại trạng thái thực tế từ network manager. Trong môi trường VPN/split DNS, phải giữ đúng routing domain; không ép toàn bộ truy vấn qua DNS công cộng vì có thể làm hỏng tên nội bộ hoặc lộ truy vấn.

Với đúng mô hình tĩnh của đề, cấu hình mục tiêu Netplan có dạng:

```yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: false
      addresses:
        - 10.10.10.10/24
      routes:
        - to: default
          via: 10.10.10.1
      nameservers:
        addresses:
          - 10.10.10.2
        search:
          - lab.example
```

**Không chép đè toàn bộ `/etc/netplan` bằng ví dụ.** Trong ca đã cho, chỉ cần sửa địa chỉ DNS cũ trong file hiện quản lý interface. Giữ các thiết lập IPv6 và mạng khác. Netplan hợp nhất nhiều file; DHCP, cloud-init hoặc NetworkManager cũng có thể là nguồn cấu hình cần sửa. Xem [cấu hình YAML của Netplan](https://netplan.readthedocs.io/en/stable/netplan-yaml/) và [hướng dẫn mạng Ubuntu Server](https://ubuntu.com/server/docs/explanation/networking/configuring-networks/).

Trước khi áp dụng:

1. Sao lưu đúng file đang sửa ở nơi được bảo vệ, ghi lại quyền file và có console.
2. Kiểm tra YAML bằng `sudo netplan generate`. Lệnh này tạo cấu hình backend, **không phải chỉ đọc** và không tự chứng minh mạng sẽ hoạt động.
3. Dùng `sudo netplan try --timeout 60` từ console lab. Xác nhận trong cửa sổ đó chỉ khi IP, route, DNS và đường truy cập quản trị đều đúng.
4. Nếu hủy hoặc timeout, kiểm tra thực tế đã rollback chưa và nội dung trên đĩa đã trở về cấu hình mong muốn chưa. Không giả định chắc chắn mọi trường hợp đều tự khôi phục. Xem [Netplan try và các lưu ý rollback](https://netplan.readthedocs.io/en/stable/netplan-try/).

Không sửa trực tiếp file sinh tự động tại `/run`, không xóa symlink `/etc/resolv.conf` tùy tiện, không restart toàn bộ mạng từ phiên SSH duy nhất.

### 6.4. Xác minh theo đường ứng dụng

Chạy lại cả `resolvectl query`, `getent` và một request thật qua tên miền lab. Nếu DNS đã đúng nhưng TLS báo sai chứng chỉ, đó là vấn đề cần điều tra riêng, không dùng `curl -k` để coi là đã hết lỗi.

Muốn tách DNS khỏi HTTPS, có thể dùng `curl --resolve` với đúng hostname, cổng và IP lab đã biết, vẫn giữ kiểm tra chứng chỉ và SNI. Thử HTTPS trực tiếp bằng IP không tương đương vì hostname/chứng chỉ có thể không khớp.

Sau khôi phục bền vững, xác minh qua một lần cấu hình lại interface hoặc reboot có kế hoạch trong VM. Một lệnh tra cứu thành công ngay sau sửa runtime chưa đủ chứng minh cấu hình sẽ tồn tại.

## 7. Ca D: Tiến trình biến mất nhưng máy vẫn còn RAM

### 7.1. Đề bài và dữ kiện

Ca D độc lập với ba ca trên. `lab-worker.service` chạy trong cgroup v2. Trước và sau sự cố vẫn là cùng một cgroup, chưa restart dịch vụ:

```text
systemctl status:
Active: failed (Result: oom-kill)
Main process exited, code=killed, status=9/KILL

systemctl show:
ControlGroup=/system.slice/lab-worker.service
MemoryMax=268435456

Trích journal kernel cùng thời điểm:
oom-kill:constraint=CONSTRAINT_MEMCG,...,
oom_memcg=/system.slice/lab-worker.service,...
Memory cgroup out of memory: Killed process 3102 (lab-worker) ...

memory.events trước:
max 0
oom 0
oom_kill 0

memory.events sau:
max 37
oom 1
oom_kill 1

Một mẫu giám sát trước khi tiến trình chết:
memory.current = 267386880 bytes
MemAvailable của máy khoảng 1,1 GiB
```

`268435456 bytes = 256 MiB`; mẫu `memory.current` tương đương 255 MiB. Các mẫu giám sát và log là dữ kiện đề, không yêu cầu tạo tải để thu lại.

**Nhiệm vụ:** Phân loại OOM; giải thích vì sao còn RAM toàn máy nhưng tiến trình vẫn có thể chết; đề xuất sửa mà không bỏ giới hạn tùy tiện.

### 7.2. Thu thập trạng thái toàn máy và theo dịch vụ

```bash
free -h
vmstat 1 5
ps -eo pid,ppid,comm,rss,%mem --sort=-rss | head -n 12
cat /proc/pressure/memory
systemctl show lab-worker.service   -p Result -p ControlGroup -p MemoryCurrent   -p MemoryHigh -p MemoryMax -p MemorySwapMax
sudo journalctl -b -k --since "-15 min" -n 120 --no-pager
sudo journalctl -b -u lab-worker.service --since "-15 min" -n 80 --no-pager
```

`free` có cột `available`, ước lượng bộ nhớ có thể dành cho ứng dụng mới mà không phải swap; đừng coi `free` thấp đơn độc là OOM. Xem [manpage free của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man1/free.1.html).

Với `vmstat 1 5`, mẫu đầu của các thống kê tốc độ thường là trung bình từ boot, mẫu sau theo khoảng lấy mẫu. Xem `si/so` để nhận ra hoạt động swap, nhưng một giá trị riêng lẻ không xác nhận OOM. Xem [manpage vmstat của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/vmstat.8.html).

RSS trong `ps` dùng KiB và chỉ phản ánh tiến trình còn sống lúc đo. Sau khi bị kill, bộ nhớ đã được thu hồi nên ảnh chụp hiện tại không tái hiện đỉnh trước đó.

PSI mô tả thời gian công việc bị đình trệ vì tài nguyên: `some` và `full` không phải phần trăm RAM đã dùng. Đọc xu hướng `avg10/avg60/avg300` cùng tải và độ trễ, không đặt một ngưỡng phổ quát cho mọi máy. Xem [Linux kernel PSI](https://docs.kernel.org/accounting/psi.html).

### 7.3. Đọc cgroup an toàn

Chỉ thực hiện nhánh này nếu `findmnt -t cgroup2` xác nhận cgroup v2. Lấy `ControlGroup` từ systemd thay vì đoán theo PID:

```bash
cg="$(systemctl show lab-worker.service -p ControlGroup --value)"
if [ -n "$cg" ] && [ "$cg" != "/" ] && [ -d "/sys/fs/cgroup$cg" ]; then
    for f in memory.current memory.high memory.max memory.swap.max              memory.events memory.events.local; do
        if [ -r "/sys/fs/cgroup$cg/$f" ]; then
            printf '\n%s\n' "$f"
            cat "/sys/fs/cgroup$cg/$f"
        fi
    done
else
    printf '%s\n' "Không còn cgroup của dịch vụ; dùng log và số liệu đã lưu."
fi
```

Đây chỉ là thao tác đọc. Không ghi trực tiếp vào `cgroup.procs`, không chuyển tiến trình sang nhóm khác để né giới hạn.

Các bộ đếm `memory.events` là số tích lũy và có tính phân cấp; `memory.events.local` loại phần sự kiện từ nhóm con. `max` tăng không đồng nghĩa đã có kill; `oom_kill` đếm tiến trình thuộc nhóm bị OOM killer kết thúc. Đối chiếu **delta**, cgroup và log cùng thời điểm. Sau khi cgroup bị hủy/tạo lại, không so hai bộ đếm như cùng một chuỗi. Xem [giao diện bộ nhớ cgroup v2 của Linux kernel](https://docs.kernel.org/admin-guide/cgroup-v2.html#memory-interface-files).

Nếu unit không có giới hạn riêng nhưng vẫn bị OOM trong memcg, kiểm tra giới hạn slice/nhóm cha. Tăng `MemoryMax` của unit không vượt được giới hạn nghiêm hơn ở tổ tiên.

### 7.4. Ba cơ chế cần phân biệt

| Cơ chế | Bằng chứng ưu tiên | Hướng xử lý |
| --- | --- | --- |
| Kernel OOM toàn máy | Log kernel cùng thời điểm và số liệu áp lực toàn máy | Giảm tổng tải, tìm tăng trưởng bộ nhớ, cân đối RAM/swap |
| Kernel OOM trong cgroup | Log chỉ memcg, giới hạn liên quan và delta sự kiện | Xem ngân sách nhóm, nhóm cha và mức dùng ứng dụng |
| `systemd-oomd` | Journal của oomd, cấu hình/nhóm được theo dõi | Xem áp lực kéo dài và chính sách userspace |

`systemd-oomd` dùng cgroup v2 và PSI để có thể hành động trước kernel OOM. Không nhất thiết có dòng kernel OOM tương ứng. Nếu dịch vụ này được cài và hoạt động, kiểm tra:

```bash
systemctl status systemd-oomd.service --no-pager
sudo journalctl -b -u systemd-oomd.service --since "-15 min" -n 80 --no-pager
# Nếu có lệnh oomctl:
oomctl
```

Xem [systemd-oomd](https://www.freedesktop.org/software/systemd/man/latest/systemd-oomd.service.html). Không tắt oomd chỉ vì nó xuất hiện trong log; xác định nó có thực sự ra quyết định trong sự cố này không.

Mã 137 thường tương ứng quy ước shell `128 + SIGKILL(9)`, nhưng SIGKILL cũng có thể do người quản trị, timeout hoặc một công cụ khác gửi. Mã đó không tự nói nguyên nhân.

### 7.5. Tự đối chiếu và khôi phục

**Kết luận cho ca D:** đây là kernel OOM trong cgroup của dịch vụ. Bằng chứng kết hợp gồm `CONSTRAINT_MEMCG`, đường cgroup trong log, `MemoryMax=256 MiB` và delta `oom_kill=1`. RAM toàn máy còn không làm vô hiệu giới hạn 256 MiB.

Trình tự xử lý:

1. Giữ bằng chứng trước restart vì cgroup/số liệu có thể biến mất.
2. Giảm concurrency, batch size hoặc cache theo cấu hình được ứng dụng hỗ trợ. Kiểm tra rò rỉ bộ nhớ hay thay đổi phiên bản gần đây.
3. Đánh giá RAM thực, nhóm cha và tổng nhu cầu các dịch vụ trước khi đổi ngân sách. Không bỏ giới hạn bằng `infinity` như phản xạ.
4. Nếu cần tăng giới hạn, thử mức đã tính trên môi trường riêng với lượng việc nhỏ, có thể dừng và có theo dõi.
5. Kiểm tra nghiệp vụ, áp lực bộ nhớ và delta sự kiện sau khôi phục.

Trong systemd, `MemoryHigh` là cơ chế điều tiết/thu hồi; `MemoryMax` là hàng rào cuối có thể dẫn tới OOM trong unit khi không thu hồi đủ. `MemorySwapMax` là ngân sách swap riêng của nhóm, không phải RAM bổ sung được bảo đảm. Xem [systemd resource control](https://www.freedesktop.org/software/systemd/man/latest/systemd.resource-control.html).

Thêm swap không sửa rò rỉ bộ nhớ, cũng không tự loại bỏ mọi giới hạn cgroup. Không dùng `swapoff`, xóa cache kernel hoặc đặt mọi tiến trình vào diện miễn OOM để “chữa” ca này.

## 8. Bài thử tùy chọn: một dịch vụ lỗi, không gây áp lực tài nguyên

Phần này chỉ dành cho **VM bỏ đi**, không phải yêu cầu làm trên máy thật. Bạn có thể hoàn thành toàn bộ bài bằng bốn bộ dữ kiện ở trên. Không có bài thử làm đầy filesystem hoặc cấp phát bộ nhớ vô hạn.

Mục đích là quan sát `203/EXEC` bằng một unit mới, không sửa dịch vụ có sẵn. Trước hết kiểm tra `linux-diag-demo.service` chưa tồn tại:

```bash
systemctl cat linux-diag-demo.service
test ! -e /etc/systemd/system/linux-diag-demo.service
test ! -e /opt/linux-diag-demo-missing-binary
```

Nếu đã có unit, file hoặc drop-in cùng tên, **dừng**, không ghi đè. Chỉ tiếp tục khi đã xác nhận tên hoàn toàn chưa được dùng. Tạo file nhỏ sau trong VM:

```bash
sudo tee /etc/systemd/system/linux-diag-demo.service >/dev/null <<'EOF'
[Unit]
Description=Disposable diagnostic demo

[Service]
Type=exec
ExecStart=/opt/linux-diag-demo-missing-binary 30
Restart=no
RuntimeMaxSec=40
TimeoutStopSec=5
DynamicUser=yes
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
MemoryMax=64M
CPUQuota=5%
TasksMax=8
EOF

sudo systemctl daemon-reload
sudo systemctl start linux-diag-demo.service
```

Lệnh start được kỳ vọng thất bại, không phải tín hiệu để lặp lại vô hạn. Dùng `status`, `show` và journal để ghi lại bằng chứng. Sau đó sửa **chính file mới tạo**: thay dòng `ExecStart` bằng `ExecStart=/usr/bin/sleep 30`, sau khi xác nhận executable đó tồn tại. Chạy `systemd-analyze verify`, `daemon-reload` và start lại một lần.

Kết quả mong đợi: unit chạy một tiến trình sleep nhỏ, tự kết thúc sau khoảng 30 giây; giới hạn thời gian, RAM, CPU và số task vẫn tồn tại. Không cần health check HTTP vì đây không phải web service. Không dùng `enable`, nên bài thử không được cấu hình tự chạy ở boot.

Khi hoàn tất, chỉ dọn đúng file bạn vừa tạo:

```bash
sudo systemctl stop linux-diag-demo.service
sudo rm -- /etc/systemd/system/linux-diag-demo.service
sudo systemctl daemon-reload
sudo systemctl reset-failed linux-diag-demo.service
```

Sau khi unit bị gỡ, `reset-failed` có thể báo không còn unit; xác minh file đã mất và không còn tiến trình demo. Không dùng wildcard để xóa các service khác. Nếu không chắc về thay đổi, quay lại snapshot VM thay vì dọn lan rộng.

## 9. Tình huống tổng hợp: sửa theo quan hệ nhân quả

Một ticket giả lập bổ sung:

- T0: `lab-api` bắt đầu không ghi được file trạng thái, log có `ENOSPC`.
- T0 + 1 phút: dịch vụ thoát, systemd thử khởi động lại theo policy đã có.
- T0 + 2 phút: trạng thái cho biết đã chạm giới hạn khởi động.
- Phép đo chỉ ra filesystem chứa file trạng thái hết block; DNS vẫn truy vấn được; không có bằng chứng OOM trong cửa sổ đã kiểm tra.

**Nhiệm vụ:** Vẽ chuỗi nguyên nhân và chọn thứ tự khôi phục.

Tự đối chiếu:

```text
Filesystem hết block
    -> ghi trạng thái thất bại
    -> ứng dụng thoát
    -> nhiều lần khởi động thất bại
    -> chạm start limit
```

Cần xử lý nguyên nhân storage và kiểm tra dữ liệu trước, sau đó mới reset start limit/start dịch vụ và xác minh chức năng. Chỉ `reset-failed` sẽ không tạo thêm chỗ; chỉ restart DNS không tác động tới chuỗi này.

Không áp chuỗi trên vào mọi máy. Bốn ca A–D là **độc lập**; không cộng dồn số liệu hoặc giả định chúng cùng một nguyên nhân. Ở sự cố thật, dùng timeline để chứng minh quan hệ chứ không chỉ dựa vào hai log xuất hiện gần nhau.

## 10. Tiêu chí hoàn thành và mẫu biên bản

### 10.1. Checklist nghiệm thu

- [ ] Xác định đúng filesystem, unit, interface hoặc cgroup liên quan.
- [ ] Có ít nhất hai bằng chứng độc lập và một giả thuyết đã loại trừ cho mỗi ca.
- [ ] Giữ log/cấu hình cần thiết trước khi thay đổi, không lộ bí mật.
- [ ] Mọi thay đổi có phạm vi nhỏ, người chịu trách nhiệm và đường rollback.
- [ ] Đo lại tài nguyên, đọc log mới và kiểm tra chức năng thật.
- [ ] Không phát sinh lỗi cùng loại trong cửa sổ quan sát đã thống nhất với tải phù hợp.
- [ ] Ghi rõ phần chưa đủ bằng chứng, không tuyên bố hết rò rỉ chỉ từ một ảnh chụp.
- [ ] Dọn unit demo hoặc phục hồi snapshot; không để cấu hình thử tồn tại.

### 10.2. Mẫu báo cáo ngắn

```text
Sự cố:
Thời gian/múi giờ, máy và phạm vi:
Thay đổi gần nhất:

Triệu chứng người dùng thấy:
Bằng chứng 1:
Bằng chứng 2:
Giả thuyết đã loại trừ và lý do:

Nguyên nhân được xác nhận / phần còn chưa chắc:
Thay đổi đã thực hiện:
Tác động và rollback:

Kiểm tra trước/sau:
Chức năng đã xác minh:
Thời gian và tải quan sát:
Biện pháp ngăn tái diễn:
```

Một báo cáo tốt không chỉ ghi “restart đã chạy”. Nó giải thích **vì sao dịch vụ hỏng, bằng chứng nào chứng minh điều đó, thay đổi nào đã sửa nguyên nhân và kiểm tra nào cho thấy người dùng đã làm việc trở lại**.

