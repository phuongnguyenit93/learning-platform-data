# Chia sẻ tệp, mount SMB và truy cập tài nguyên trong mạng nội bộ

## 1. Mục tiêu và phạm vi

Trên máy trạm Ubuntu, một thư mục mạng có thể được mở trong ứng dụng Files hoặc được gắn vào cây thư mục Linux bằng thao tác **mount**. Hai cách này phục vụ nhu cầu khác nhau: duyệt tài liệu tương tác không giống cung cấp một đường dẫn ổn định cho chương trình.

Sau bài này, bạn có thể:

- Phân biệt máy cung cấp tệp, máy truy cập, tên share và mount point.
- Mở tài nguyên SMB bằng Files, kiểm tra bằng `smbclient` và mount bằng `cifs-utils`.
- Quản lý thông tin đăng nhập, quyền truy cập và tự động mount trên laptop.
- Chẩn đoán theo từng lớp thay vì sửa quyền hoặc hạ giao thức một cách tùy tiện.

Bài thực hành dùng **Ubuntu 24.04 LTS** trên hai máy do bạn quản trị, một máy cung cấp tệp bằng Samba và một máy trạm truy cập. Các lệnh dưới đây là hướng dẫn để thực hiện trong phòng lab, không phải kết quả đã chạy trên một hệ thống thật.

## 2. Hiểu đúng tài nguyên SMB

### 2.1. SMB, Samba và CIFS không phải ba dịch vụ cần cài cùng nhau

**SMB** là họ giao thức chia sẻ tệp qua mạng. **Samba** là bộ phần mềm có thể cung cấp dịch vụ SMB trên Linux. Ở phía Ubuntu client, `mount -t cifs` dùng trình điều khiển hệ thống tệp SMB của nhân Linux cùng chương trình hỗ trợ `mount.cifs`.

Tên loại hệ thống tệp `cifs` vẫn được dùng khi kết nối bằng SMB3; nó không có nghĩa là phải bật SMB1 cũ. Tài liệu nhân Linux mô tả trình điều khiển này hỗ trợ họ giao thức SMB3. [Nguồn: Linux Kernel, CIFS usage](https://docs.kernel.org/admin-guide/cifs/usage.html).

```text
Máy trạm Ubuntu                      Máy cung cấp SMB
Files / smbclient / mount.cifs   -->  smbd hoặc Windows/NAS
                                     |
                                     +-- share: tailieu
                                         thư mục thật: /srv/samba/tailieu
```

Các cách viết cùng một tài nguyên:

| Nơi sử dụng | Địa chỉ |
|---|---|
| Files trên Ubuntu | `smb://192.168.50.20/tailieu` |
| Lệnh mount hoặc smbclient | `//192.168.50.20/tailieu` |
| File Explorer trên Windows | `\\192.168.50.20\tailieu` |
| Đường dẫn sau khi mount trên client | `/mnt/tailieu` |

`tailieu` là **tên share**, không nhất thiết trùng tên thư mục trên server. Client không dùng `//server/srv/samba/tailieu` trừ khi server thực sự xuất bản một share tên `srv` có cấu trúc tương ứng.

Mount cũng không phải sao chép hay đồng bộ: dữ liệu vẫn ở server. Khi mạng mất, thao tác tệp có thể chờ, báo lỗi hoặc bị gián đoạn.

### 2.2. Chọn cách truy cập

| Cách | Phù hợp | Điều cần nhớ |
|---|---|---|
| Files với URL `smb://` | Mở, kéo thả, sao chép tài liệu trong phiên desktop | Không phải một kernel mount ổn định cho mọi dịch vụ |
| `smbclient` | Kiểm tra đăng nhập, tên share và thao tác tệp | Không tạo mount point |
| `mount -t cifs` | Chương trình cần đường dẫn Linux như `/mnt/tailieu` | Cần cấu hình quyền và vòng đời mount |
| `/etc/fstab` cùng systemd automount | Dùng lại thường xuyên, máy hay rời mạng LAN | Chỉ kết nối khi đường dẫn được truy cập |

SMB phù hợp khi dùng chung tệp với Windows và NAS. Nếu máy đích chỉ cung cấp SSH/SFTP, hãy dùng đúng giao thức đó, không mặc định rằng mọi máy trong LAN đều chạy SMB.

### 2.3. Ba lớp quyền khác nhau

Một thao tác ghi cần vượt qua:

1. **Xác thực SMB:** server có chấp nhận tài khoản không?
2. **Quyền trên server:** share có cho ghi và hệ thống tệp/ACL có cho tài khoản đó ghi không?
3. **Quyền phía client:** tiến trình Ubuntu có được truy cập mount này không?

`uid=`, `gid=`, `file_mode=` và `dir_mode=` phục vụ việc biểu diễn/kiểm tra quyền phía Linux client. Chúng không biến tài khoản chỉ đọc trên server thành tài khoản có quyền ghi. Khi server cung cấp quyền sở hữu hoặc chế độ Unix, cách áp dụng các giá trị này còn phụ thuộc những tính năng đã thương lượng. [Nguồn: Linux Kernel, quyền và ánh xạ UID/GID](https://docs.kernel.org/admin-guide/cifs/usage.html#mount-options).

Một mount dùng một tài khoản SMB thường gửi các thao tác lên server dưới danh tính SMB đó, dù tiến trình gọi đến thuộc người dùng Linux nào. Vì vậy, không nên mở quyền local cho tất cả người dùng rồi kỳ vọng server tự nhận ra từng người.

## 3. Một ví dụ xuyên suốt: thư mục tài liệu có đăng nhập

### 3.1. Dữ kiện phòng lab

| Thành phần | Giá trị |
|---|---|
| Server Ubuntu | `192.168.50.20` |
| Client Ubuntu Desktop | `192.168.50.30` |
| Tài khoản SMB thử nghiệm | `smblab` |
| Share | `tailieu` |
| Thư mục dữ liệu trên server | `/srv/samba/tailieu` |
| Mount point trên client | `/mnt/tailieu` |
| Quyền mong muốn | Tài khoản thử nghiệm đọc, tạo, sửa và xóa tệp lab |
| Giao thức trong lab | SMB 3.1.1, mã hóa khi kernel mount |
| Môi trường định danh | Samba độc lập, không dùng AD, Kerberos hay authd |

Hai địa chỉ IP đã được cấu hình hợp lệ và không trùng máy khác. Server không công khai SMB ra Internet. Các tên tài khoản, share, đường dẫn dưới đây dành riêng cho lab và chưa chứa dữ liệu cần bảo toàn.

Trong một tổ chức, nên cấp tài khoản riêng cho từng người và quản lý nhóm/ACL để có khả năng thu hồi và truy vết. Một tài khoản lab không phải mẫu quản lý danh tính cho cả phòng ban.

### 3.2. Trên server: tạo nơi chia sẻ

Cài Samba và sao lưu cấu hình trước khi sửa:

```bash
sudo apt update
sudo apt install samba
sudo cp -a /etc/samba/smb.conf /etc/samba/smb.conf.before-tailieu
```

Không chạy lại lệnh sao lưu nếu bản `before-tailieu` đã được dùng làm mốc khôi phục cần giữ. Tệp cấu hình chính là `/etc/samba/smb.conf`; `/srv` là vị trí phù hợp cho dữ liệu được máy cung cấp ra ngoài. [Nguồn: Ubuntu, Samba file server](https://ubuntu.com/os/docs/latest/how-to/windows-integration/samba/file-server/).

Tạo tài khoản hệ thống chỉ phục vụ lab và đăng ký mật khẩu SMB:

```bash
sudo adduser --system --group --no-create-home \
  --shell /usr/sbin/nologin smblab
sudo smbpasswd -a smblab
sudo install -d -m 0755 /srv/samba
sudo install -d -o smblab -g smblab -m 0700 /srv/samba/tailieu
```

Nhập mật khẩu riêng khi `smbpasswd` hỏi. Tài khoản hệ thống phải tồn tại trước khi thêm vào cơ sở tài khoản Samba với backend thông thường. Không cần cấp quyền sudo hoặc cho phép đăng nhập shell để người dùng này truy cập share. Mật khẩu Samba không tự động bằng mật khẩu đăng nhập Ubuntu. [Nguồn: Samba, smbpasswd](https://www.samba.org/samba/docs/current/man-html/smbpasswd.8.html).

Mở cấu hình:

```bash
sudoedit /etc/samba/smb.conf
```

Giữ cấu hình hiện có, thêm đúng một section mới ở cuối:

```ini
[tailieu]
    path = /srv/samba/tailieu
    browseable = yes
    guest ok = no
    read only = no
    valid users = smblab
    create mask = 0600
    directory mask = 0700
```

- `path` chỉ đến thư mục thật trên server.
- `guest ok = no` không cho truy cập khách.
- `valid users` giới hạn tài khoản được vào share này.
- `read only = no` cho phép yêu cầu ghi, nhưng không thay thế quyền hệ thống tệp.
- Hai `mask` giới hạn các bit quyền khi tạo đối tượng; không tự sửa quyền của tệp cũ.

Đây là share đơn giản cho một danh tính thử nghiệm, không dùng `force user = root` hoặc mở thư mục cho mọi người. Ý nghĩa các tùy chọn được định nghĩa trong [tài liệu smb.conf của Samba](https://www.samba.org/samba/docs/current/man-html/smb.conf.5.html).

Kiểm tra rồi mới khởi động lại:

```bash
sudo testparm -s
```

Nếu không có lỗi cấu hình, chạy:

```bash
sudo systemctl restart smbd
sudo systemctl status smbd --no-pager
sudo ss -lntp 'sport = :445'
```

`testparm` kiểm tra tính hợp lệ nội bộ của cấu hình, **không chứng minh** đăng nhập hay ghi tệp sẽ thành công. Restart có thể gián đoạn kết nối đang có, vì vậy lab này không dùng server sản xuất. [Nguồn: Samba, testparm](https://www.samba.org/samba/docs/current/man-html/testparm.1.html).

Nếu server đang dùng UFW, kiểm tra chính sách và chỉ cho client lab truy cập SMB trực tiếp qua TCP 445:

```bash
sudo ufw status verbose
sudo ufw allow from 192.168.50.30 to any port 445 proto tcp
```

Quy tắc không có tác dụng lọc nếu UFW đang inactive. Không bật firewall mù quáng trong phiên quản trị từ xa: phải bảo toàn đường quản trị và các dịch vụ cần thiết trước. Bài không yêu cầu mở các cổng discovery/NetBIOS vì client sẽ kết nối thẳng bằng IP. [Nguồn: Ubuntu, firewall và quy tắc giới hạn nguồn](https://ubuntu.com/server/docs/how-to/security/firewalls/).

### 3.3. Trên client: kiểm tra trước khi mount

Cài các công cụ cần thiết:

```bash
sudo apt update
sudo apt install smbclient cifs-utils netcat-openbsd
```

Chỉ truy cập server bạn được phép dùng. Kiểm tra đúng một dịch vụ trên máy đích đã biết:

```bash
ip route get 192.168.50.20
nc -vz -w 3 192.168.50.20 445
smbclient //192.168.50.20/tailieu -U smblab -c 'ls'
```

Khi được hỏi, nhập mật khẩu SMB đã tạo trên server. Không ghép mật khẩu vào `-U smblab%matkhau`, URL hoặc lịch sử shell.

Nếu muốn xem các share mà server công bố cho tài khoản:

```bash
smbclient -L 192.168.50.20 -U smblab
```

Thử trực tiếp `//server/share` quan trọng hơn việc share có hiện trong danh sách duyệt hay không. `smbclient` hỗ trợ liệt kê và thao tác tệp nhưng không gắn share vào cây thư mục Linux. [Nguồn: Samba, smbclient](https://www.samba.org/samba/docs/current/man-html/smbclient.1.html).

TCP 445 mở chỉ xác nhận dịch vụ có thể được tiếp cận, không xác nhận tài khoản hợp lệ. Ngược lại, ping thất bại chưa đủ kết luận SMB bị chặn vì ICMP có thể bị lọc riêng.

### 3.4. Mở bằng Files trong phiên desktop

Trên client:

1. Mở **Files → Other Locations**.
2. Trong **Connect to Server**, nhập `smb://192.168.50.20/tailieu`.
3. Chọn đăng nhập bằng người dùng đã đăng ký, nhập `smblab` và mật khẩu SMB.
4. Với Samba standalone mặc định trong lab, nếu hộp thoại hỏi domain/workgroup, dùng `WORKGROUP`.
5. Sau khi dùng xong, ngắt kết nối bằng nút eject bên cạnh tài nguyên.

Tên mục có thể khác theo ngôn ngữ giao diện. Nếu máy không xuất hiện trong mục Network, vẫn thử URL trực tiếp; discovery và truy cập share là hai việc khác nhau. [Nguồn: GNOME, kết nối file server](https://help.gnome.org/gnome-help/nautilus-connect.html).

Chỉ lưu mật khẩu trong kho khóa của phiên người dùng trên máy bạn tin cậy. Trên máy dùng chung, không chọn ghi nhớ lâu dài. Bookmark chỉ giúp tìm lại địa chỉ; nó không đảm bảo tài nguyên luôn sẵn sàng cho một tác vụ chạy nền.

### 3.5. Tạo credentials file cho kernel mount

Thực hiện trên **client**, không phải server. Đây là thông tin xác thực để client truy cập server, không phải cơ sở mật khẩu của Samba.

```bash
sudo install -d -o root -g root -m 0700 /etc/smb-credentials.d
sudo touch /etc/smb-credentials.d/tailieu
sudo chown root:root /etc/smb-credentials.d/tailieu
sudo chmod 0600 /etc/smb-credentials.d/tailieu
sudoedit /etc/smb-credentials.d/tailieu
```

Nội dung:

```ini
username=smblab
password=THAY_BANG_MAT_KHAU_SMB_THAT
```

Thay giá trị minh họa bằng mật khẩu đã tạo. Không thêm dấu cách quanh dấu `=` hoặc dấu nháy bao quanh mật khẩu. Môi trường domain có thể cần thêm `domain=TEN_DOMAIN`; không tự thêm domain không tồn tại vào lab này.

Credentials file tránh đặt mật khẩu trực tiếp trong `/etc/fstab`, vốn thường đọc được bởi người dùng local. Nó vẫn là **bí mật dạng văn bản**, cần bảo vệ cả khi sao lưu; quyền `0600` không phải mã hóa. [Nguồn: Ubuntu, mount thư mục có mật khẩu](https://ubuntu.com/os/docs/latest/how-to/windows-integration/samba/mount-cifs-shares-permanently/).

### 3.6. Mount thủ công và xác minh bằng tài khoản thường

Đóng kết nối Files nếu không cần dùng song song. Trong terminal của người dùng desktop bình thường:

```bash
id -u
id -g
sudo install -d -o root -g root -m 0755 /mnt/tailieu
findmnt --mountpoint /mnt/tailieu
```

Nếu mount point đã được dùng bởi tài nguyên khác, dừng lại và chọn đường dẫn phù hợp, không mount chồng lên. Thư mục đích phải rỗng: mount sẽ che các tệp local sẵn có cho đến khi unmount.

Lấy UID/GID **trước sudo** rồi mount:

```bash
LOCAL_UID=$(id -u)
LOCAL_GID=$(id -g)

sudo mount -t cifs //192.168.50.20/tailieu /mnt/tailieu \
  -o "credentials=/etc/smb-credentials.d/tailieu,uid=$LOCAL_UID,gid=$LOCAL_GID,file_mode=0600,dir_mode=0700,vers=3.1.1,seal,nosuid,nodev,noexec"
```

Lựa chọn của lab:

| Tùy chọn | Ý nghĩa |
|---|---|
| `credentials=...` | Đọc tài khoản và mật khẩu từ file được bảo vệ |
| `uid`, `gid` | UID/GID local dùng cho ánh xạ chủ sở hữu khi thích hợp |
| `file_mode=0600,dir_mode=0700` | Quyền local hạn chế cho mount tài liệu khi server không cung cấp mode Unix |
| `vers=3.1.1` | Yêu cầu SMB 3.1.1, phù hợp hai máy Ubuntu của lab |
| `seal` | Yêu cầu mã hóa SMB |
| `nosuid,nodev,noexec` | Không sử dụng share tài liệu làm nơi chạy chương trình đặc quyền hoặc thiết bị |

Kết nối tới NAS/Windows khác cần đối chiếu khả năng giao thức và chính sách quản trị. Nếu `seal` hoặc dialect không được hỗ trợ, hãy xác định nguyên nhân thay vì hạ xuống SMB1 hay tắt bảo vệ một cách tự động. `noexec` cũng không biến tệp tải về thành nội dung an toàn. [Nguồn: cifs-utils, mount.cifs](https://manpages.debian.org/bookworm/cifs-utils/mount.cifs.8.en.html).

Xác minh mount rồi tạo một tệp kiểm tra có tên riêng, không ghi đè tài liệu thật:

```bash
findmnt -t cifs -T /mnt/tailieu -o SOURCE,TARGET,FSTYPE,OPTIONS

TEST_FILE=$(mktemp /mnt/tailieu/.smb-check.XXXXXX)
printf 'Kiem tra SMB tu Ubuntu\n' > "$TEST_FILE"
cat "$TEST_FILE"
mv -- "$TEST_FILE" "$TEST_FILE.done"
rm -- "$TEST_FILE.done"
```

Chạy phần tạo/đọc/đổi tên/xóa **không có sudo**. Nếu chỉ kiểm tra bằng root, bạn có thể bỏ sót lỗi quyền của người dùng thực tế. Chỉ tiếp tục các bước sau khi từng lệnh thành công.

Kết quả mong đợi:

- `findmnt` hiển thị nguồn `//192.168.50.20/tailieu`, đích `/mnt/tailieu`, loại `cifs`.
- Người dùng desktop thực hiện đủ thao tác với tệp kiểm tra.
- Tệp kiểm tra đã được xóa, dữ liệu khác không bị tác động.

Không dùng `chmod -R 777` hoặc `noperm` để biến lỗi quyền thành “hoạt động được”. Cần xác định lỗi ở client hay server trước.

### 3.7. Tự động mount khi truy cập bằng fstab

Laptop có thể khởi động khi không ở LAN. Thay vì luôn kết nối ngay lúc boot, dùng **systemd automount**.

Ghi lại kết quả `id -u` và `id -g`. Ví dụ bên dưới giả định cả hai là `1000`; nếu kết quả khác, phải thay bằng số thực tế. `fstab` không chạy `$(id -u)`, không mở rộng biến shell hoặc `~`.

Sao lưu `/etc/fstab` vào một tên chưa dùng rồi chỉnh:

```bash
sudo cp -a /etc/fstab /etc/fstab.before-tailieu
sudoedit /etc/fstab
```

Thêm **một dòng**, không chia dòng tại các dấu phẩy:

```fstab
//192.168.50.20/tailieu /mnt/tailieu cifs credentials=/etc/smb-credentials.d/tailieu,uid=1000,gid=1000,file_mode=0600,dir_mode=0700,vers=3.1.1,seal,nosuid,nodev,noexec,_netdev,nofail,x-systemd.automount,x-systemd.idle-timeout=5min,x-systemd.mount-timeout=15s 0 0
```

Các tùy chọn systemd:

- `_netdev`: xác định đây là tài nguyên cần mạng.
- `nofail`: không coi việc mount tài nguyên này là điều kiện bắt buộc để hoàn tất boot.
- `x-systemd.automount`: tạo điểm kích hoạt, truy cập đường dẫn mới yêu cầu kết nối.
- `x-systemd.idle-timeout=5min`: có thể tháo mount sau thời gian không sử dụng.
- `x-systemd.mount-timeout=15s`: giới hạn thời gian chờ lệnh mount, không phải giới hạn cho mọi thao tác I/O về sau.

Automount không biến tài nguyên thành dữ liệu offline; ứng dụng mở đường dẫn khi server vắng mặt vẫn có thể phải chờ và nhận lỗi. [Nguồn: systemd.mount, tùy chọn fstab](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html#fstab).

Kiểm tra cú pháp, tháo mount thủ công rồi khởi động automount mới:

```bash
sudo findmnt --verify --verbose
cd ~
sudo umount /mnt/tailieu
sudo systemctl daemon-reload
sudo systemctl start mnt-tailieu.automount
systemctl status mnt-tailieu.automount --no-pager
ls /mnt/tailieu
findmnt -t cifs -T /mnt/tailieu
```

Chỉ thực hiện unmount khi không có chương trình dùng tài nguyên. Nếu `findmnt --verify` phát hiện lỗi, sửa trước khi tiếp tục. Kết quả verify không thay thế kiểm tra đăng nhập hay khả năng mount thực tế.

Tên unit `mnt-tailieu.automount` được suy ra từ `/mnt/tailieu`. Sau khi khởi động lại, thử truy cập một lần ở LAN và một lần khi server không sẵn sàng để hiểu hành vi chờ/lỗi. Không cần `enable` thủ công unit sinh từ dòng `fstab`.

## 4. Chẩn đoán có thứ tự

Đi theo chuỗi:

```text
Đường đi mạng -> dịch vụ TCP 445 -> xác thực SMB
             -> đúng share -> quyền server -> quyền/mount client
```

| Biểu hiện | Kiểm tra tiếp theo |
|---|---|
| Dùng IP được, dùng tên không được | Kiểm tra DNS hoặc cơ chế phân giải tên đang dùng |
| Máy không hiện trong Network nhưng URL chạy được | Vấn đề discovery, không phải bằng chứng share hỏng |
| TCP 445 timeout | Kiểm tra route, IP server, firewall hai đầu, cách ly Wi-Fi/VLAN |
| Connection refused | Kiểm tra `smbd` đang chạy và lắng nghe đúng địa chỉ |
| `NT_STATUS_LOGON_FAILURE` | Tài khoản SMB, mật khẩu, domain hoặc trạng thái tài khoản |
| `NT_STATUS_BAD_NETWORK_NAME` | Tên share đã công bố, không phải đường dẫn ổ đĩa server |
| `mount error(13): Permission denied` | Xem log để phân biệt xác thực, quyền share và chính sách bảo mật |
| Liệt kê được nhưng không ghi được | `read only`, ACL/quyền server, mount `ro` và quyền local |
| Lỗi dialect/encryption | Đối chiếu khả năng SMB và yêu cầu bảo vệ của hai đầu |
| Mount point “busy” khi tháo | Có terminal, trình xem tệp hoặc ứng dụng đang giữ đường dẫn |

Nếu dùng tên server, có thể kiểm tra bằng:

```bash
getent ahosts ten-server-thuc-te
```

Không gán tùy tiện một IP vào DNS/hosts chỉ để làm lỗi biến mất. Trước hết xác nhận máy được trả về đúng là server mong muốn.

Thu thập log trong khoảng thời gian vừa tái hiện lỗi:

```bash
# Client
sudo journalctl -k -b --since '-10 min' --no-pager
sudo journalctl -b -u mnt-tailieu.mount -u mnt-tailieu.automount --no-pager

# Server
sudo journalctl -b -u smbd --since '-10 min' --no-pager
sudo testparm -s
namei -l /srv/samba/tailieu
sudo -u smblab test -w /srv/samba/tailieu
```

Lệnh `test -w` trả mã thoát 0 khi phép kiểm tra quyền ghi local thành công, thường không in gì. Nó không chứng minh kết nối SMB sẽ thành công. Kiểm tra quyền đi xuyên qua các thư mục cha, không chỉ quyền thư mục cuối.

Một số thông tin Samba còn nằm trong `/var/log/samba/` tùy cấu hình. Chỉ chia sẻ phần log liên quan sau khi bỏ tên người dùng, địa chỉ nội bộ và đường dẫn nhạy cảm; không gửi nội dung credentials file.

Với ứng dụng Snap, truy cập được bằng terminal chưa đảm bảo ứng dụng truy cập được cùng đường dẫn vì còn có cơ chế confinement. Hãy kiểm tra quyền truy cập của ứng dụng thay vì nới quyền server hoặc tắt toàn bộ bảo vệ hệ thống.

## 5. Tháo kết nối, thu hồi và vận hành an toàn

### Tháo mount

Với mount thủ công, đóng ứng dụng, chuyển terminal ra ngoài mount point rồi chạy:

```bash
cd ~
sudo umount /mnt/tailieu
```

Với cấu hình automount, dừng cả điểm kích hoạt và mount:

```bash
cd ~
sudo systemctl stop mnt-tailieu.automount mnt-tailieu.mount
```

Nếu muốn bỏ dùng vĩnh viễn, xóa hoặc comment đúng dòng của share trong `/etc/fstab`, chạy `sudo systemctl daemon-reload`, rồi mới xóa credentials file sau khi xác nhận không còn cấu hình nào tham chiếu nó. Không cần xóa thư mục dữ liệu trên server để ngắt kết nối client.

Không dùng lazy/forced unmount làm phản xạ đầu tiên khi còn tác vụ ghi. Đóng ứng dụng và xử lý tiến trình đang dùng mount trước để tránh bỏ sót thao tác chưa hoàn tất.

### Thu hồi quyền

- Đổi mật khẩu SMB cần cập nhật credentials ở những client được phép; không công bố mật khẩu mới trong kênh chat/log.
- Có thể vô hiệu hóa tài khoản lab cho các lần xác thực SMB mới bằng `sudo smbpasswd -d smblab`.
- Không giả định đổi mật khẩu hoặc vô hiệu hóa tài khoản sẽ lập tức cắt mọi phiên đang mở. Khi cần thu hồi ngay, phải xử lý cả các phiên hiện hữu theo quy trình quản trị. [Nguồn: Samba, quản lý trạng thái tài khoản](https://www.samba.org/samba/docs/current/man-html/smbpasswd.8.html).

### Những điều không nên đánh đổi

Không mở SMB trực tiếp ra Internet; dùng kết nối mạng riêng được tổ chức cho phép nếu cần truy cập từ xa. Không chia sẻ toàn bộ `/`, `/home` hoặc dữ liệu không liên quan chỉ để tiện tìm file. Không coi LAN là ranh giới tin cậy tuyệt đối.

Share không thay thế backup. Một người dùng có quyền xóa qua SMB cũng có thể xóa dữ liệu server. Cần sao lưu độc lập và kiểm tra phục hồi, đặc biệt trước khi nhiều máy cùng sử dụng dữ liệu.

## 6. Tiêu chí hoàn thành bài thực hành

Bạn đã hoàn thành khi có thể chứng minh:

- Biết phân biệt địa chỉ share với thư mục thật trên server và mount point trên client.
- Truy cập được share bằng tài khoản SMB hợp lệ, không dùng guest.
- Người dùng desktop, không phải root, tạo/đọc/đổi tên/xóa được đúng tệp thử nghiệm.
- Credentials không xuất hiện trong dòng lệnh hoặc `fstab`, chỉ root đọc được file chứa mật khẩu.
- Đã kiểm tra automount, tháo kết nối và tình huống server không sẵn sàng.
- Khi có lỗi, xác định được lớp cần kiểm tra tiếp theo mà không mở quyền tràn lan hoặc hạ xuống SMB1.

Điểm cốt lõi: **đúng địa chỉ, đúng danh tính, đúng quyền và đúng vòng đời kết nối**. Một thư mục hiện lên trong Files chỉ là bước đầu; một cấu hình máy trạm tốt còn phải dễ kiểm tra, bảo vệ bí mật và không gây bất ngờ khi laptop rời mạng.

