# Thiết lập chia sẻ tệp bằng NFS và Samba

## Mục tiêu

Trong chương **Dịch vụ máy chủ** của module **OPERATING_SYSTEM_LINUX**, bài này hướng dẫn thiết lập một máy chủ tệp Ubuntu, kiểm tra quyền truy cập từ máy khách và chẩn đoán lỗi theo từng lớp.

Sau bài học, bạn có thể:

- Chọn NFS hoặc Samba theo môi trường sử dụng.
- Phân biệt quyền của giao thức, danh tính người dùng và quyền trên hệ thống tệp.
- Xuất một thư mục chỉ đọc bằng NFSv4.
- Tạo một Samba share yêu cầu tài khoản và mã hóa SMB3.
- Kiểm tra cả thao tác được phép lẫn thao tác phải bị từ chối, rồi thu hồi cấu hình thực hành.

> Chỉ thực hành trên máy và mạng mà bạn được phép quản trị. Ví dụ dùng dữ liệu giả trong mạng máy ảo riêng, không mở dịch vụ ra Internet.

## 1. NFS và Samba giải quyết việc gì?

**NFS** cho phép gắn thư mục ở máy chủ vào cây thư mục của máy Linux. Chương trình thao tác qua một đường dẫn như `/mnt/linux-docs`, nhưng việc đọc dữ liệu đi qua mạng. Ubuntu cung cấp gói máy chủ `nfs-kernel-server` và gói máy khách `nfs-common`. [Ubuntu: Network File System](https://ubuntu.com/server/docs/how-to/networking/install-nfs/).

**Samba** triển khai các dịch vụ tương thích SMB trên Linux, thường dùng để chia sẻ với Windows. Samba là phần mềm; SMB là giao thức. Tên `cifs` vẫn xuất hiện ở công cụ gắn share trên Linux, nhưng không có nghĩa phải dùng SMB1 cũ. [Ubuntu: Introduction to Samba](https://ubuntu.com/server/docs/explanation/intro-to/samba/), [Linux Kernel: CIFS/SMB usage](https://www.kernel.org/doc/html/latest/admin-guide/cifs/usage.html).

| Tiêu chí | NFS | Samba/SMB |
|---|---|---|
| Nhu cầu điển hình | Máy Linux dùng chung thư mục | Người dùng Windows, Linux, macOS trao đổi tệp |
| Cách truy cập trong bài | Gắn `server:/` vào thư mục | Mở `\\server\team` hoặc dùng `smbclient` |
| Kiểm soát ở máy chủ | Export, danh tính NFS, quyền tệp | Tài khoản, cấu hình share, quyền tệp |
| Dịch vụ chính trong bài | `nfs-server.service` | `smbd.service` |
| Chính sách thực hành | NFSv4, chỉ đọc, một máy khách | SMB3, có đăng nhập, được đọc/ghi |
| Bảo vệ đường truyền | `sec=sys` của bài không mã hóa | Bắt buộc mã hóa cho share |

Đây là lựa chọn theo tính tương thích và mô hình vận hành, không phải kết luận giao thức nào luôn nhanh hơn. Hiệu năng còn phụ thuộc lưu trữ, độ trễ, kiểu truy cập và ứng dụng.

## 2. Hiểu đúng các lớp quyền

Có thể hình dung một yêu cầu đi qua chuỗi kiểm tra:

```text
Máy khách
  → định tuyến và tường lửa
  → dịch vụ đang lắng nghe
  → export/share cho phép truy cập
  → danh tính người dùng
  → quyền trên từng thư mục và tệp
  → thao tác đọc/ghi thực tế
```

Mở được cổng chưa chứng minh đăng nhập thành công. Đăng nhập thành công chưa chứng minh được ghi tệp.

### 2.1. Danh tính trong NFS

Với `sec=sys`, máy chủ dựa vào thông tin UID/GID do máy khách cung cấp. Cùng tên người dùng trên hai máy chưa chắc cùng UID. Khi triển khai thư mục ghi chung, cần quản lý danh tính nhất quán và xem xét Kerberos; địa chỉ IP không thay thế xác thực người dùng mạnh. NFSv4 tự nó không bảo đảm mã hóa. [NFS: security considerations](https://manpages.debian.org/bookworm/nfs-common/nfs.5.en.html).

Bài thực hành chỉ xuất tài liệu giả ở chế độ đọc, cho một máy khách do bạn quản lý. Không áp dụng mẫu `sec=sys` này cho tài liệu nhạy cảm trên mạng không tin cậy.

### 2.2. Danh tính trong Samba

Ở chế độ máy chủ độc lập, tài khoản Linux và thông tin đăng nhập Samba là hai phần riêng. Tạo người dùng Linux chưa tự tạo mật khẩu SMB. Một tài khoản cần tồn tại trên Linux trước khi được thêm vào cơ sở dữ liệu Samba. [Ubuntu: Share access controls](https://ubuntu.com/server/docs/how-to/samba/share-access-controls/).

Quyền hiệu lực bị giới hạn đồng thời bởi cấu hình share và quyền hệ thống tệp:

- `read only = no` không vượt qua thư mục Linux đang cấm ghi.
- Quyền Linux cho ghi không vượt qua share đã đặt chỉ đọc.
- Thư mục cha cần quyền đi qua, tức bit `x`, để truy cập thư mục con.
- `browseable = no` chỉ ảnh hưởng việc liệt kê, không phải cơ chế bảo mật.

Không sửa lỗi bằng `chmod -R 777`, bật guest hoặc cấp quyền quản trị Samba cho mọi người.

## 3. Một tình huống thực hành: máy chủ tệp cho nhóm nhỏ

### 3.1. Dữ kiện và tiêu chí hoàn thành

Dùng Ubuntu Server **24.04 LTS** cho máy chủ và Ubuntu **24.04 LTS** cho máy khách Linux. Đây là môi trường mẫu được chọn cho bài, không phải yêu cầu nâng cấp hệ thống đang chạy.

| Thành phần | Địa chỉ trên mạng riêng | Vai trò |
|---|---|---|
| `filesrv` | `192.168.56.10/24` | Chạy NFS và Samba |
| `linux-client` | `192.168.56.20/24` | Kiểm tra cả hai giao thức |
| Máy Windows tùy chọn | `192.168.56.30/24` | Mở SMB share trong File Explorer |

Mục tiêu:

1. Linux đọc được `README.txt` qua NFS nhưng không ghi được.
2. Tài khoản Samba `labuser` đọc/ghi được share `team`.
3. Kết nối Samba không có thông tin đăng nhập bị từ chối.
4. Chỉ các địa chỉ đã chỉ định được mở cổng chia sẻ.
5. Thư mục NFS và Samba độc lập để không trộn hai mô hình quyền và khóa tệp.

Dữ liệu:

- NFS: `/srv/nfs/linux-docs`, chỉ chứa tài liệu mẫu.
- Samba: `/srv/samba/team`, chỉ chứa tệp thử nghiệm.
- Nhóm Linux: `labshare`.
- Tài khoản Samba: `labuser`, không dùng để đăng nhập shell.

### 3.2. Chuẩn bị an toàn

Tạo snapshot máy ảo trước khi cấu hình. Dùng mạng host-only hoặc mạng nội bộ không có máy lạ; không cấu hình chuyển tiếp cổng từ Internet. Nếu cần Internet để cài gói, có thể thêm kết nối NAT phục vụ lưu lượng đi ra, không mở cổng đi vào.

Các lệnh sau giả định máy thực hành mới, chưa có NFS/Samba, chưa có tên tài khoản và thư mục trên. Nếu đã tồn tại, dừng để kiểm tra thay vì ghi đè cấu hình hoặc đổi chủ sở hữu dữ liệu cũ.

Trên hai máy Ubuntu, kiểm tra:

```bash
cat /etc/os-release
ip -br address
ip route
```

Trên máy chủ, xem trạng thái ban đầu:

```bash
getent passwd labuser
getent group labshare
sudo ufw status verbose
sudo ss -lntup
```

Hai lệnh `getent` không có kết quả là điều mong đợi trên máy mới. Ghi lại trạng thái tường lửa và dịch vụ để có thể khôi phục.

## 4. Chặn truy cập ngoài phạm vi trước khi bật dịch vụ

**Thực hiện trên filesrv từ console máy ảo.** Không chạy nguyên mẫu này qua một phiên SSH duy nhất: chính sách chặn kết nối vào có thể làm mất quyền quản trị. Với máy thật cần giữ riêng đường quản trị đã được phê duyệt.

```bash
sudo apt update
sudo apt install ufw
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from 192.168.56.20 to 192.168.56.10 port 2049 proto tcp
sudo ufw allow from 192.168.56.20 to 192.168.56.10 port 445 proto tcp
sudo ufw allow from 192.168.56.30 to 192.168.56.10 port 445 proto tcp
sudo ufw enable
sudo ufw status verbose
```

Bỏ quy tắc dành cho `.30` nếu không dùng Windows. Kiểm tra UFW quản lý cả IPv4 và IPv6 khi máy có IPv6; không để một đường vào khác bỏ qua chính sách.

NFSv4 của bài dùng TCP 2049. SMB trực tiếp dùng TCP 445. Không dùng profile mở rộng toàn bộ các cổng Samba khi bài không cần NetBIOS. NFSv3 có thêm nhu cầu RPC và không dùng nguyên chính sách cổng của bài. Cú pháp quy tắc theo địa chỉ nguồn được mô tả trong [Ubuntu: Firewall](https://ubuntu.com/server/docs/how-to/security/firewalls/).

Cài gói trên **filesrv**:

```bash
sudo apt install nfs-kernel-server samba
sudo cp -a /etc/samba/smb.conf /etc/samba/smb.conf.before-lab
```

Trên **linux-client**:

```bash
sudo apt update
sudo apt install nfs-common smbclient
```

Các gói có thể tự khởi động dịch vụ khi cài. Đó là lý do thiết lập giới hạn mạng trước và vẫn dùng mạng thực hành riêng.

## 5. Thiết lập NFSv4 chỉ đọc

### 5.1. Tạo dữ liệu giả trên filesrv

```bash
sudo install -d -o root -g root -m 0755 /srv/nfs/linux-docs
printf 'Tai lieu mau chi doc qua NFS.\n' | sudo tee /srv/nfs/linux-docs/README.txt >/dev/null
sudo chmod 0644 /srv/nfs/linux-docs/README.txt
```

Trong bài, tài liệu được phép đọc bởi người dùng cục bộ và máy khách NFS được cấp quyền. Không đặt khóa riêng, mật khẩu hay dữ liệu cá nhân vào đây.

### 5.2. Chỉ phục vụ NFSv4

Tạo thư mục chứa cấu hình bổ sung nếu cần:

```bash
sudo install -d -m 0755 /etc/nfs.conf.d /etc/exports.d
sudoedit /etc/nfs.conf.d/90-lab-v4.conf
```

Nội dung file mới:

```ini
[nfsd]
vers3 = n
vers4 = y
udp = n
tcp = y
```

Ubuntu từ 22.04 dùng cấu hình INI trong `/etc/nfs.conf` và các file `/etc/nfs.conf.d/*.conf`. Các khóa phiên bản và giao vận trên thuộc mục `[nfsd]`. Xem cấu hình gộp bằng `sudo nfsconf --dump`; một file bổ sung khác có thể thay đổi giá trị hiệu lực. [Ubuntu: NFS configuration](https://ubuntu.com/server/docs/how-to/networking/install-nfs/), [nfs.conf(5) trên Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man5/nfs.conf.5.html).

### 5.3. Khai báo export

Mở file mới:

```bash
sudoedit /etc/exports.d/linux-docs.exports
```

Thêm đúng một dòng:

```text
/srv/nfs/linux-docs 192.168.56.20(ro,sync,root_squash,no_subtree_check,fsid=0,sec=sys)
```

Các điểm cần đọc được từ dòng này:

| Thành phần | Ý nghĩa |
|---|---|
| `192.168.56.20` | Chỉ cấp export cho máy khách này |
| `ro` | Máy chủ không cho sửa dữ liệu qua export |
| `sync` | Chính sách phản hồi ghi sau khi dữ liệu được lưu bền vững |
| `root_squash` | Ánh xạ root từ máy khách sang danh tính vô danh |
| `no_subtree_check` | Tắt kiểm tra cây con |
| `fsid=0` | Đặt thư mục làm gốc không gian NFSv4 |
| `sec=sys` | Không có bảo vệ mật mã cho yêu cầu NFS |

Không có khoảng trắng giữa địa chỉ máy khách và dấu `(`. Với `fsid=0`, đường dẫn máy khách dùng là `192.168.56.10:/`, không phải thư mục gốc `/` thật của máy chủ. [exports(5), tài liệu nfs-utils do Debian cung cấp](https://manpages.debian.org/bookworm/nfs-kernel-server/exports.5.en.html).

`root_squash` không biến một máy khách không tin cậy thành đáng tin cậy. Không đổi thành `no_root_squash` để chữa lỗi quyền. Khi thiết kế thực tế, ưu tiên export từ filesystem dành riêng cho dữ liệu chia sẻ, không từ một cây chứa dữ liệu ngoài phạm vi. Bài dùng cây nhỏ chỉ có dữ liệu giả.

### 5.4. Áp dụng và kiểm tra tại máy chủ

```bash
sudo exportfs -rav
sudo systemctl enable --now nfs-kernel-server.service
sudo systemctl restart nfs-server.service
sudo systemctl status nfs-server.service --no-pager
sudo exportfs -v
cat /proc/fs/nfsd/versions
sudo ss -lnt 'sport = :2049'
```

Dừng nếu có lỗi phân tích export; không coi thông báo khởi động dịch vụ là bằng chứng cấu hình export đúng.

Đối chiếu:

- `exportfs -v` phải hiện đúng đường dẫn, đúng `.20`, có `ro` và `root_squash`.
- Danh sách phiên bản phải cho thấy NFSv3 tắt và NFSv4 hoạt động.
- TCP 2049 phải đang lắng nghe.
- Dịch vụ NFS có thể hiện trạng thái `active (exited)` vì phục vụ dữ liệu liên quan tới kernel; cần kết hợp kiểm tra mount thực tế.

### 5.5. Gắn và đọc tại linux-client

Đảm bảo `/mnt/linux-docs` là thư mục mới, rỗng. Gắn lên một thư mục có sẵn dữ liệu sẽ che dữ liệu cục bộ cho đến khi tháo mount.

```bash
sudo install -d -m 0755 /mnt/linux-docs
sudo mount -t nfs -o vers=4.2,ro,hard,nosuid,nodev,noexec 192.168.56.10:/ /mnt/linux-docs
findmnt -T /mnt/linux-docs
cat /mnt/linux-docs/README.txt
sudo touch /mnt/linux-docs/should-not-exist.txt
```

Lệnh `touch` cuối **phải thất bại**, thường báo hệ thống tệp chỉ đọc. Đây là kết quả đúng, không phải lỗi cần nới quyền.

`ro` ở máy khách cũng chặn ghi cục bộ. Do đó phép thử này chứng minh đường mount đang chỉ đọc, không tự chứng minh độc lập rằng máy chủ đã đặt `ro` hay đã thực hiện root squashing. Kiểm tra `exportfs -v` ở bước trước vẫn bắt buộc.

`hard` cho phép tiếp tục thử lại khi yêu cầu NFS bị gián đoạn, nên ứng dụng có thể chờ lúc máy chủ mất kết nối. Không tùy tiện đổi thành `soft` để tránh chờ: tài liệu NFS cảnh báo rủi ro hỏng dữ liệu trong một số trường hợp. [nfs(5): mount options](https://manpages.debian.org/bookworm/nfs-common/nfs.5.en.html).

`nosuid,nodev,noexec` phù hợp kho tài liệu; chúng không thay thế việc kiểm tra nội dung tệp hoặc phân quyền.

## 6. Thiết lập Samba có xác thực và mã hóa

### 6.1. Tạo danh tính và thư mục trên filesrv

Chỉ thực hiện khi đã xác nhận các tên này chưa được sử dụng:

```bash
sudo groupadd labshare
sudo useradd --no-create-home --shell /usr/sbin/nologin --groups labshare labuser
sudo smbpasswd -a labuser
sudo install -d -o root -g labshare -m 2770 /srv/samba/team
id labuser
ls -ld /srv/samba/team
```

Nhập mật khẩu Samba tại lời nhắc, không ghi mật khẩu vào dòng lệnh, script hay tài liệu. `smbpasswd -a` thêm tài khoản vào kho thông tin đăng nhập Samba. Tài khoản Linux không có shell đăng nhập vẫn có thể được dùng cho mô hình chia sẻ độc lập này. [Samba: smbpasswd(8)](https://www.samba.org/samba/docs/current/man-html/smbpasswd.8.html).

Mode `2770` cho chủ sở hữu và nhóm quyền đầy đủ trên thư mục, không cấp quyền cho người khác. Bit setgid giúp thư mục con kế thừa nhóm. Không chown toàn bộ dữ liệu cũ chỉ để làm khớp ví dụ.

### 6.2. Cấu hình máy chủ độc lập

Trên máy thực hành mới, mở:

```bash
sudoedit /etc/samba/smb.conf
```

Thay nội dung bằng cấu hình tối thiểu sau. **Không thay toàn bộ file này trên máy đang phục vụ share hoặc tham gia domain.**

```ini
[global]
    workgroup = WORKGROUP
    server role = standalone server
    security = user
    map to guest = Never
    server min protocol = SMB3_00
    server smb encrypt = required
    smb ports = 445
    disable netbios = yes

[team]
    path = /srv/samba/team
    browseable = yes
    guest ok = no
    valid users = @labshare
    read only = no
    create mask = 0660
    force create mode = 0660
    directory mask = 2770
    force directory mode = 2770
```

`[team]` là tên share mà máy khách sử dụng, khác với đường dẫn lưu trữ. `valid users` giới hạn nhóm được vào; ký hiệu `@` chỉ nhóm. Mask giới hạn các bit quyền, còn `force ... mode` buộc bật các bit đã chọn khi tạo mới. Các thiết lập này không tự sửa quyền mọi tệp đã tồn tại.

Cấu hình chủ động yêu cầu SMB3 và mã hóa; máy khách không đáp ứng sẽ bị từ chối. Không hạ xuống SMB1 để xử lý lỗi tương thích. Tham khảo chính xác các tham số trong [Samba 4.19: smb.conf(5)](https://www.samba.org/samba/docs/4.19/man-html/smb.conf.5.html).

### 6.3. Kiểm tra trước khi khởi động lại

```bash
sudo testparm -s /etc/samba/smb.conf
```

Chỉ khi lệnh kiểm tra thành công mới tiếp tục:

```bash
sudo systemctl disable --now nmbd.service
sudo systemctl enable --now smbd.service
sudo systemctl restart smbd.service
sudo systemctl status smbd.service --no-pager
sudo ss -lnt 'sport = :445'
```

Bài dùng truy cập trực tiếp bằng IP, không cần dịch vụ NetBIOS `nmbd`. Việc share không tự xuất hiện trong mục Network chưa chứng minh SMB hỏng.

`testparm` kiểm tra tính hợp lệ nội bộ của cấu hình, **không bảo đảm** mạng, mật khẩu, đường dẫn và quyền thực tế hoạt động đúng. [Samba: testparm(1)](https://www.samba.org/samba/docs/current/man-html/testparm.1.html).

### 6.4. Kiểm tra từ linux-client

Tạo một tệp giả và kết nối bằng tài khoản đã cấp:

```bash
printf 'Tep thu nghiem Samba.\n' > /tmp/samba-lab-upload.txt
smbclient //192.168.56.10/team -U labuser --client-protection=encrypt
```

Nhập mật khẩu Samba. Trong lời nhắc `smb: \\>`, chạy:

```text
ls
put /tmp/samba-lab-upload.txt upload.txt
get upload.txt /tmp/samba-lab-download.txt
quit
```

Ở shell máy khách:

```bash
cmp /tmp/samba-lab-upload.txt /tmp/samba-lab-download.txt
smbclient //192.168.56.10/team -N -c 'ls'
```

Kết quả mong đợi:

- `put` và `get` thành công.
- `cmp` không in khác biệt và trả mã thành công.
- Kết nối `-N`, không cung cấp mật khẩu, không truy cập được share.

Không đưa mật khẩu vào dạng `-U user%password`. Các thao tác `put`, `get` và yêu cầu bảo vệ phiên kết nối được mô tả trong [Samba: smbclient(1)](https://www.samba.org/samba/docs/current/man-html/smbclient.1.html).

Trên **filesrv**, kiểm tra tệp mới:

```bash
sudo stat -c '%U %G %a %n' /srv/samba/team/upload.txt
```

Tệp phải thuộc `labuser`, nhóm `labshare`, mode `660` theo cấu hình bài. Nếu không khớp, kiểm tra cấu hình hiệu lực và đường dẫn trước khi đổi quyền.

Có thể giữ một phiên `smbclient` đang mở, rồi xem trên máy chủ:

```bash
sudo smbstatus
```

Đối chiếu người dùng, địa chỉ máy khách, dialect SMB và thông tin mã hóa; phiên đã đóng có thể không còn xuất hiện. [Samba: smbstatus(1)](https://www.samba.org/samba/docs/current/man-html/smbstatus.1.html).

### 6.5. Kiểm tra trên Windows nếu có

Trong thanh địa chỉ File Explorer, nhập:

```text
\\192.168.56.10\team
```

Đăng nhập bằng tài khoản Samba `labuser`; khi cần chỉ rõ máy chủ, dùng `FILESRV\labuser` theo tên máy chủ thực tế. Tạo tệp văn bản thử rồi mở lại. Không nhập mật khẩu quản trị Windows hoặc tài khoản khác thay cho mật khẩu đã đặt bằng `smbpasswd`.

Truy cập IP trực tiếp giúp tách lỗi dịch vụ tệp khỏi lỗi phân giải tên hoặc khám phá mạng. Cách truy cập này cũng được nêu trong [Ubuntu: Set up Samba as a file server](https://ubuntu.com/server/docs/how-to/samba/file-server/).

## 7. Gắn NFS sau khởi động, chỉ khi thực sự cần

Mount thủ công phù hợp kiểm tra ban đầu. Nếu kho tài liệu cần xuất hiện lâu dài, sao lưu `/etc/fstab` trên **linux-client**, rồi thêm:

```fstab
192.168.56.10:/ /mnt/linux-docs nfs vers=4.2,ro,hard,nosuid,nodev,noexec,_netdev,nofail,x-systemd.automount 0 0
```

Ý nghĩa vận hành:

- `x-systemd.automount`: yêu cầu mount khi có truy cập.
- `nofail`: việc mount thất bại không được coi là phụ thuộc bắt buộc để hoàn tất khởi động.
- `_netdev`: thể hiện mount cần mạng; NFS vốn đã được nhận diện là filesystem mạng.
- `nofail` không làm mọi thao tác đọc trở nên tức thì nếu máy chủ mất kết nối.

Sau khi lưu, tháo mount thủ công trước khi thử cơ chế mới. Bảo đảm không có tiến trình đang sử dụng đường dẫn:

```bash
sudo umount /mnt/linux-docs
sudo systemctl daemon-reload
sudo systemctl start "$(systemd-escape --path --suffix=automount /mnt/linux-docs)"
ls /mnt/linux-docs
findmnt -T /mnt/linux-docs
```

Lệnh trên dùng `systemd-escape` để tạo đúng tên unit từ đường dẫn, tránh gõ sai các ký tự escape. Không khởi động lại máy chỉ để thử một dòng fstab chưa kiểm tra. [systemd.mount: fstab và automount](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html).

Nếu tự động gắn SMB trên Linux, dùng `cifs-utils` và file credentials được bảo vệ chỉ cho root đọc; không đặt mật khẩu trực tiếp trong fstab. Một mount SMB dùng chung thông tin đăng nhập cũng không tự tạo danh tính riêng cho từng người dùng cục bộ. [Linux Kernel: SMB client usage](https://www.kernel.org/doc/html/latest/admin-guide/cifs/usage.html).

## 8. Chẩn đoán lỗi theo bằng chứng

### 8.1. Thu thập tối thiểu trên filesrv

```bash
sudo systemctl status nfs-server.service smbd.service --no-pager
sudo journalctl -u nfs-server.service -u smbd.service --since '-10 min' --no-pager
sudo exportfs -v
sudo testparm -s
sudo ufw status numbered
sudo ss -lntup
df -h /srv/nfs/linux-docs /srv/samba/team
df -i /srv/nfs/linux-docs /srv/samba/team
```

NFS và Samba có thể ghi thêm thông tin qua các dịch vụ liên quan hoặc file trong `/var/log/samba/`. Trước khi chia sẻ log để nhờ hỗ trợ, xóa tên người dùng, địa chỉ hoặc tên tệp nhạy cảm không cần thiết.

### 8.2. Đi từ triệu chứng tới lớp cần kiểm tra

| Triệu chứng | Kiểm tra trước | Không nên làm ngay |
|---|---|---|
| Kết nối chờ lâu hoặc timeout | Địa chỉ, route, cổng lắng nghe, UFW | Tắt toàn bộ tường lửa |
| NFS báo `access denied by server` | IP nguồn thật, export hiệu lực, đường dẫn NFSv4 | Thay máy khách bằng `*` |
| NFS báo không hỗ trợ phiên bản | `/proc/fs/nfsd/versions`, cấu hình `nfs.conf.d` | Mở toàn bộ cổng RPC |
| NFS không ghi được trong bài | `ro` trên client và export | Coi đây là lỗi |
| NFS ghi chung có chủ sở hữu lạ | UID/GID, ánh xạ danh tính | Bỏ `root_squash` |
| Samba báo `NT_STATUS_LOGON_FAILURE` | Tài khoản Samba, mật khẩu, trạng thái tài khoản | Bật guest |
| Samba báo `NT_STATUS_ACCESS_DENIED` | Nhóm, share, quyền từng thư mục cha | `chmod -R 777` |
| Samba báo `NT_STATUS_BAD_NETWORK_NAME` | Tên `[team]`, cấu hình đã nạp | Đổi mật khẩu liên tục |
| Tạo tệp thất bại dù quyền đúng | Dung lượng, inode, filesystem chỉ đọc | Chown toàn bộ cây |

Để xem một đường dẫn bị chặn ở thư mục cha nào, chạy trên máy chủ:

```bash
namei -l /srv/samba/team
id labuser
sudo -u labuser test -w /srv/samba/team
```

Lệnh cuối kiểm tra quyền ghi cục bộ, không kiểm tra giao thức SMB. Nếu quyền cục bộ đúng nhưng truy cập mạng sai, tiếp tục xem lớp share, danh tính phiên và log, không coi kết quả đó là phép thử đầu cuối.

Một lỗi dễ nhầm là `showmount -e` không trả danh sách trên máy chỉ phục vụ NFSv4. Công cụ này hỏi dịch vụ MNT; NFSv4-only không bắt buộc công bố export theo cách đó. Dùng `exportfs -v` ở máy chủ và mount NFSv4 thực tế để kiểm tra. [Ubuntu: showmount(8)](https://manpages.ubuntu.com/manpages/noble/man8/showmount.8.html).

Nếu log chỉ ra AppArmor từ chối, kiểm tra chính sách và đường dẫn đúng của dịch vụ. Không vô hiệu hóa toàn bộ cơ chế bảo vệ chỉ để phép thử thành công.

## 9. Vận hành và thu hồi

### 9.1. Khi chuyển từ lab sang hệ thống thật

Bài thực hành không thay thế một thiết kế lưu trữ:

- Xác định ai cần đọc, ghi, xóa và quản trị; kiểm thử bằng tài khoản thường.
- Không chia sẻ cùng một cây dữ liệu đồng thời qua NFS và SMB nếu chưa thiết kế quyền, khóa tệp và cách ứng dụng sử dụng nó.
- NFS có nhu cầu xác thực mạnh và riêng tư nên đánh giá Kerberos, chẳng hạn `sec=krb5p`, cùng quản trị danh tính, DNS và thời gian.
- Giữ bản vá Ubuntu và Samba theo quy trình thay đổi; kiểm tra lại quyền sau nâng cấp LTS.
- Theo dõi dung lượng, inode, lỗi I/O và khôi phục sau mất mạng.
- Sao lưu dữ liệu và cấu hình, đồng thời thử phục hồi. Share, RAID hay snapshot trên cùng máy không tự là bản sao lưu độc lập.
- Không giả định cơ sở dữ liệu hoặc ứng dụng bất kỳ hỗ trợ đặt dữ liệu trên network filesystem; kiểm tra yêu cầu của chính ứng dụng.

Khả năng tích hợp Kerberos cho NFS được hướng dẫn riêng trong [Ubuntu: NFS with Kerberos](https://ubuntu.com/server/docs/how-to/networking/install-nfs/#nfs-with-kerberos).

### 9.2. Thu hồi bài thực hành

Cách khôi phục đầy đủ nhất cho máy ảo dùng riêng là quay lại snapshot trước bài. Nếu dọn thủ công, thực hiện theo thứ tự:

1. Đóng tệp và kết nối từ các máy khách.
2. Nếu đã thêm fstab, bỏ đúng dòng của bài, chạy `sudo systemctl daemon-reload`, dừng automount tương ứng rồi `sudo umount /mnt/linux-docs`.
3. Trên filesrv, bỏ file export `/etc/exports.d/linux-docs.exports` do bài tạo và chạy `sudo exportfs -ra`.
4. Khôi phục `/etc/samba/smb.conf.before-lab` về `/etc/samba/smb.conf`, chạy `testparm` rồi khởi động lại `smbd`.
5. Bỏ riêng `/etc/nfs.conf.d/90-lab-v4.conf` nếu không còn cần; khởi động lại NFS để áp dụng. Trả trạng thái dịch vụ về trạng thái trước bài.
6. Thu hồi thông tin đăng nhập thử bằng `sudo smbpasswd -d labuser`. Không xóa tài khoản Linux trước khi kiểm tra các tệp còn thuộc tài khoản đó.
7. Dùng `sudo ufw status numbered` và xóa đúng các quy tắc đã thêm, không reset toàn bộ tường lửa.
8. Giữ dữ liệu thử để đối chiếu hoặc xóa có chọn lọc sau khi xác nhận không còn dữ liệu cần giữ. Không dùng lệnh xóa đệ quy với đường mount còn đang hoạt động.

Sau khi thu hồi, kiểm tra lại export, share, socket và đường truy cập từ máy khách. Không kết luận đã đóng chia sẻ chỉ vì đã sửa file cấu hình.

## 10. Tự kiểm tra và đối chiếu

### Câu hỏi

1. Vì sao mở TCP 2049 không chứng minh người dùng được quyền đọc mọi tệp?
2. Vì sao `sudo` ở máy khách NFS không nên đồng nghĩa quyền root trên máy chủ?
3. `read only = no` đã đủ để `labuser` ghi vào Samba share chưa?
4. `testparm` thành công nhưng `smbclient` thất bại có mâu thuẫn không?
5. Vì sao bài không xuất cùng một thư mục cho cả hai giao thức?
6. Cần chứng cứ nào trước khi kết luận lab thành công?

### Đối chiếu

1. Sau tường lửa còn export, danh tính và quyền hệ thống tệp.
2. Máy chủ phải bảo vệ ranh giới quản trị; root squashing hạn chế ánh xạ UID/GID 0.
3. Chưa đủ: tài khoản, nhóm, quyền thư mục và trạng thái lưu trữ vẫn phải cho phép.
4. Không. Kiểm tra cú pháp khác với kiểm tra xác thực, mạng và I/O.
5. Để giữ việc kiểm tra quyền và hành vi tệp rõ ràng trong một tình huống nhỏ.
6. Phải đọc được NFS, ghi NFS bị chặn đúng chính sách; Samba đọc/ghi có xác thực thành công, truy cập không mật khẩu bị chặn; đồng thời kiểm tra cấu hình hiệu lực và phạm vi cổng.

**Điểm cần nhớ:** chọn giao thức theo nhu cầu, giới hạn máy khách, xác thực đúng danh tính và kiểm tra quyền trên đĩa. Một dịch vụ “đang chạy” chỉ là điểm bắt đầu của việc xác minh.

