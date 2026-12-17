# Mount thư mục từ xa bằng NFS hoặc SMB và bảo vệ thông tin xác thực

## 1. Từ một share trên máy chủ đến một đường dẫn Linux

Mount một thư mục từ xa làm cho dữ liệu trên máy chủ xuất hiện dưới một điểm gắn trên máy Ubuntu. Ứng dụng có thể đọc các tệp qua đường dẫn đó, nhưng dữ liệu vẫn phụ thuộc vào máy chủ, mạng, cơ chế xác thực và quyền ở cả hai đầu.

~~~text
Ứng dụng trên Ubuntu
  → đường dẫn /srv/shared
    → NFS client hoặc SMB client
      → kết nối mạng
        → export/share trên máy chủ
          → filesystem, quyền và dữ liệu của máy chủ
~~~

Một mount thành công không chứng minh mọi tài khoản cục bộ được phép đọc, kết nối đã được mã hóa hoặc ứng dụng có thể chịu được mất mạng. Những điều đó phải được thiết kế và kiểm chứng riêng.

Sau bài này, bạn có thể:

- Phân biệt nguồn NFS và SMB, chọn helper và cú pháp mount phù hợp.
- Giải thích danh tính dùng ở máy khách và máy chủ.
- Mount thử một export/share đã được cấp quyền, kiểm tra nguồn và tháo mount bình thường.
- Dùng lời nhắc mật khẩu hoặc credentials file được hạn chế quyền cho SMB.
- Soạn cấu hình fstab, hiểu chính sách thủ công, tùy chọn và automount.
- Chẩn đoán lỗi DNS, giao thức, xác thực, quyền và mount đang bận mà không hạ bảo vệ tùy tiện.

Môi trường thực hành là Ubuntu làm **máy khách**. Máy chủ NFS/SMB, export/share, DNS và tài khoản thử đã được người quản trị chuẩn bị. Bài không cấu hình máy chủ, không mở firewall diện rộng, không xuất dữ liệu thật và không quét mạng để tìm share.

Lab chính dùng dữ liệu mẫu, mount chỉ đọc và không sửa fstab. Phần áp dụng fstab là một nhánh riêng sau khi đã kiểm chứng mount thủ công.

## 2. Chọn NFS hay SMB

### 2.1. Hai cách biểu diễn nguồn

| Giao thức | Nguồn minh họa | Ý nghĩa |
|---|---|---|
| NFS | `nfs-lab.example.test:/labdata` | Máy chủ và đường dẫn export nhìn từ client |
| SMB | `//smb-lab.example.test/labshare` | Máy chủ và tên share theo dạng UNC |
| Điểm gắn cục bộ | `/srv/shared` | Thư mục trên Ubuntu nơi dữ liệu xuất hiện |

Tên miền `example.test` là minh họa; không phải máy chủ để kết nối. Phải thay bằng thông tin do người quản trị cấp.

Với NFSv4, đường dẫn client mount có thể nằm trong namespace/pseudo-root được máy chủ công bố. Nó không nhất thiết giống đường dẫn vật lý trên máy chủ. Với SMB, tên share cũng không phải đường dẫn kiểu `C:\...` của máy Windows.

Không đổi `server:/path` thành `//server/path` chỉ để thử khi bị lỗi: đó là cú pháp của hai giao thức khác nhau.

### 2.2. Điểm mạnh phụ thuộc môi trường và yêu cầu

| Câu hỏi | NFS | SMB |
|---|---|---|
| Môi trường thường gặp | Chia sẻ giữa các hệ thống kiểu Unix/Linux và NAS | Windows, Samba, NAS và môi trường hỗn hợp |
| Danh tính cơ bản | Có thể là AUTH_SYS hoặc cơ chế như Kerberos | Tài khoản máy chủ/domain, Kerberos hoặc cơ chế hỗ trợ |
| Quyền phía máy chủ | Export policy, danh tính và quyền filesystem | Quyền share cùng ACL/quyền filesystem của máy chủ |
| Mã hóa đường truyền | Phải chọn và triển khai cơ chế phù hợp | SMB3 có khả năng mã hóa; cần yêu cầu/chính sách phù hợp |
| Công cụ client Ubuntu | Bộ công cụ NFS client | `cifs-utils` và kernel CIFS client |

Tên filesystem `cifs` của Linux vẫn được dùng để mount SMB hiện đại; nó không có nghĩa bạn đang dùng SMB1. Loại filesystem, phiên bản giao thức và cơ chế bảo vệ là các thông tin khác nhau.

Không chọn chỉ theo nhãn “nhanh hơn”. Cần xét danh tính, khóa tệp, tính nhất quán, tính sẵn sàng, ứng dụng và quản trị.

### 2.3. Mount không phải sao chép hoặc đồng bộ ngoại tuyến

Nếu mở một tệp dưới mount từ xa, thao tác có thể cần phản hồi của máy chủ dù có cache. Khi mất mạng, ứng dụng có thể chờ hoặc gặp lỗi theo giao thức và tùy chọn.

Mount không tự tạo bản sao đầy đủ trên máy khách, không thay thế backup và không bảo đảm mọi thao tác có cùng ngữ nghĩa như đĩa cục bộ. Trước khi đặt dữ liệu cơ sở dữ liệu, VM image hoặc dữ liệu có nhiều máy ghi đồng thời, phải kiểm tra yêu cầu hỗ trợ của ứng dụng.

## 3. Danh tính, quyền và mã hóa là ba lớp khác nhau

### 3.1. Những câu hỏi cần trả lời

~~~text
Đang liên lạc đúng máy chủ nào?
  → cơ chế tin cậy máy chủ

Ai được máy chủ coi là người thực hiện?
  → xác thực và ánh xạ danh tính

Người đó được làm gì?
  → quyền share/export và quyền filesystem

Dữ liệu trên đường truyền được bảo vệ thế nào?
  → tính toàn vẹn và mã hóa

Ai trên máy Ubuntu có thể dùng mount này?
  → quyền cục bộ và thiết kế session
~~~

Có một mật khẩu SMB hợp lệ không có nghĩa tài khoản có quyền vào mọi share. Có thể đọc được tên thư mục không có nghĩa được đọc mọi tệp. Mã hóa giao thức không làm một tài khoản sai quyền trở thành hợp lệ.

### 3.2. NFS AUTH_SYS và ranh giới tin cậy

Với `sec=sys`, NFS dùng thông tin định danh kiểu UID/GID được client cung cấp, kết hợp chính sách export và quyền trên server. Đây không phải xác thực mật khẩu cho từng user và không tự cung cấp bảo vệ mật mã cho nội dung.

Cấu hình này phù hợp với một số mạng được quản lý và có mô hình tin cậy client rõ ràng. Không xem nó như ranh giới nhận diện mạnh đối với máy khách không đáng tin.

Hai user có cùng tên trên hai máy nhưng khác UID/GID không nhất thiết là cùng danh tính đối với dữ liệu. NFSv4 còn có cơ chế ánh xạ owner/name; phải đồng bộ hệ thống danh tính và cấu hình liên quan, không chữa sai quyền chỉ bằng cách đổi tên hiển thị.

Lab NFS của bài dùng `sec=sys` trên mạng thử cách ly, không có dữ liệu nhạy cảm và một tài khoản cục bộ đã được server cấp quyền đọc marker. Nó là môi trường học cú pháp và kiểm chứng mount, không phải mẫu bảo vệ cho mọi mạng sản xuất.

### 3.3. root_squash không phải cách đăng nhập và không mã hóa dữ liệu

NFS server thường ánh xạ yêu cầu UID/GID 0 sang danh tính vô danh qua `root_squash`. Vì vậy, `sudo cat` hoặc `sudo touch` trên client không bảo đảm có quyền root ở server.

Cơ chế này chỉ nhắm phạm vi định danh tương ứng, không ngăn mọi hành vi giả mạo của một client không đáng tin và không làm nội dung đường truyền được mã hóa. Tùy chọn ánh xạ này thuộc cấu hình export của server; xem [exports(5)](https://man7.org/linux/man-pages/man5/exports.5.html).

Không đề nghị tắt root squash để giải quyết một lỗi đọc thông thường. Kiểm tra danh tính người dùng dự kiến và quyền trên máy chủ.

### 3.4. NFS dùng Kerberos

Một số flavor bảo vệ thường gặp:

| Tùy chọn | Mục tiêu chính |
|---|---|
| `sec=krb5` | Xác thực danh tính bằng Kerberos |
| `sec=krb5i` | Thêm bảo vệ tính toàn vẹn |
| `sec=krb5p` | Thêm bảo vệ bí mật nội dung bằng mã hóa |

Không chỉ thêm `sec=krb5p` vào một lệnh bất kỳ rồi kỳ vọng hoạt động. Cần realm, DNS, đồng bộ thời gian, principal, dịch vụ client/server và cơ chế ticket/credential phù hợp. Tệp keytab và ticket cache là thông tin cần được bảo vệ.

Ví dụ thiết kế cho môi trường Kerberos đã chuẩn bị:

~~~text
nfs.example.test:/team /srv/team nfs vers=4.1,sec=krb5p,hard,_netdev,nodev,nosuid 0 0
~~~

Đây không phải cấu hình của lab `sec=sys`. NFSv4 không tự đồng nghĩa với mã hóa; ngoài Kerberos, một số môi trường có thể triển khai bảo vệ transport riêng như RPC-with-TLS. Phải xác minh cả client/server và chính sách thực tế.

### 3.5. SMB có danh tính máy chủ và quyền cục bộ

Một SMB mount dùng credentials file thông thường có thể dùng **một bộ thông tin đăng nhập máy chủ** cho các truy cập qua mount đó. Nó không tự đăng nhập riêng cho mỗi user Linux cùng dùng đường dẫn.

Các tùy chọn như `uid=`, `gid=`, `file_mode=` và `dir_mode=` ảnh hưởng cách quyền/ownership được biểu diễn hoặc kiểm tra trên client trong các chế độ tương ứng. Chúng không cấp thêm quyền cho tài khoản SMB trên server.

Ví dụ:

~~~text
Client trình bày owner là UID 1001
SMB session xác thực bằng tài khoản labreader
  → server vẫn xét quyền của labreader
~~~

Nếu cần danh tính máy chủ riêng cho từng người dùng, phải thiết kế cơ chế multiuser/Kerberos/keyring tương ứng. Không thêm `multiuser` vào một mount dùng chung rồi coi mọi user đã được xác thực đúng. Đó là phạm vi tích hợp khác.

### 3.6. Signing khác encryption

Signing bảo vệ tính toàn vẹn/xác thực của thông điệp theo cơ chế giao thức; nó không tự che nội dung khỏi việc nghe lén. Encryption bảo vệ bí mật dữ liệu trên đường truyền.

Với SMB, chọn một dialect SMB3 không tự chứng minh session/share đang được mã hóa. Linux có tùy chọn `seal` để yêu cầu mã hóa ở lớp SMB khi được hỗ trợ. Khả năng và chính sách phía server cũng phải phù hợp.

SMB Encryption là tính năng có thể được áp ở mức share hoặc server trong các môi trường hỗ trợ; xem [SMB security enhancements của Microsoft](https://learn.microsoft.com/en-us/windows-server/storage/file-server/smb-security). Lab SMB yêu cầu máy chủ hỗ trợ SMB 3.1.1 và mã hóa, dùng `vers=3.1.1,seal`. Nếu không đáp ứng, dừng nhánh thay vì bỏ mã hóa hoặc hạ xuống SMB1.

## 4. Chuẩn bị máy khách và thông tin đầu vào

### 4.1. Bộ công cụ

Kiểm tra:

~~~bash
command -v mount.nfs
command -v mount.cifs
command -v findmnt
~~~

Trên Ubuntu, NFS client thường dùng gói `nfs-common`, SMB mount dùng `cifs-utils`. Nếu VM học tập thiếu helper, cài đúng gói từ kho APT của phiên bản máy đang dùng:

~~~bash
sudo apt update
sudo apt install nfs-common cifs-utils
~~~

Lệnh cài này chỉ dành cho máy thực hành đã được phép quản trị. Không cần cài NFS server hoặc Samba server để làm client. Nếu chỉ học một giao thức, chỉ cài thành phần tương ứng.

Sau cài, đọc local man của `nfs` và `mount.cifs` để đối chiếu phiên bản. Kernel và helper cùng ảnh hưởng tùy chọn được hỗ trợ.

### 4.2. Phiếu kết nối không chứa mật khẩu

| Mục | NFS | SMB |
|---|---|---|
| Máy chủ đã được xác minh | Hostname/FQDN | Hostname/FQDN |
| Nguồn | Đường dẫn export nhìn từ client | Tên share |
| Phiên bản | NFS 4.1 trong lab | SMB 3.1.1 trong lab |
| Bảo vệ | sec=sys chỉ trên mạng thử tin cậy | Tài khoản thử và seal |
| Danh tính đọc | User/GID hoặc principal được cấp | User/domain của tài khoản thử |
| Điểm gắn | Thư mục mới, rỗng | Thư mục mới, rỗng |
| Bằng chứng dữ liệu | Marker và nội dung dự kiến | Marker và nội dung dự kiến |
| Quyền cho lab | Chỉ đọc | Chỉ đọc |
| Khi máy chủ mất kết nối | Không tự tạo sự cố trong lab | Không tự tạo sự cố trong lab |

Không ghi mật khẩu, nội dung keytab, ticket hoặc khóa vào phiếu. Người học phải nhận thông tin xác thực qua kênh được quản trị viên chỉ định, không yêu cầu gửi bí mật vào báo cáo bài tập.

### 4.3. Kiểm tra tên và đường mạng có phạm vi

~~~bash
getent ahosts TEN_MAY_CHU_DA_DUOC_CAP
ip route
~~~

Thay placeholder trước khi chạy. So sánh kết quả DNS với thông tin môi trường đã cấp; không gửi thông tin đăng nhập tới một máy chủ chỉ vì nó có tên gần giống.

Ping thành công không chứng minh dịch vụ file đang hoạt động. Ping thất bại cũng chưa chứng minh TCP/NFS/SMB bị chặn vì ICMP có thể bị lọc.

SMB direct hosting thường dùng TCP 445. NFSv4 thường dùng TCP 2049; NFSv3 có thể cần thêm RPC/mountd/locking theo cấu hình. Đây là dữ liệu để làm việc với quản trị mạng, không phải chỉ dẫn mở mọi cổng hoặc tắt firewall.

Không đổi hostname Kerberos thành một IP ngẫu nhiên để né DNS: danh tính dịch vụ có thể phụ thuộc tên. Không quét subnet để tự tìm nơi thử mật khẩu.

## 5. Bảo vệ thông tin xác thực SMB

### 5.1. Hai lựa chọn theo nhu cầu

| Tình huống | Cách phù hợp trong phạm vi bài |
|---|---|
| Thử mount một lần, có người thao tác | Cung cấp username, để helper hỏi mật khẩu tương tác |
| Mount lặp lại hoặc dùng fstab | Đường dẫn credentials file được bảo vệ |
| Danh tính domain/Kerberos đã tích hợp | Dùng quy trình ticket/keyring được thiết kế riêng |
| Nhiều user cần danh tính server riêng | Thiết kế multiuser phù hợp, không dùng chung mật khẩu tùy tiện |

Một lệnh thử có thể cung cấp username nhưng không cung cấp password:

~~~text
sudo mount -t cifs //MAY_CHU/SHARE /DIEM_GAN -o ro,vers=3.1.1,seal,username=USER_DA_CAP
~~~

Đây là cấu trúc minh họa, chưa phải lệnh lab để chạy nguyên văn. Trong môi trường không có credential gián tiếp khác, helper sẽ hỏi mật khẩu. Nhập tại lời nhắc của helper, không gõ mật khẩu thành một lệnh mới.

Các biến môi trường có thể là một nguồn credential đối với helper. Không dùng cách export mật khẩu như một “kho bí mật”, không in toàn bộ môi trường ra báo cáo để tìm nguyên nhân.

### 5.2. Những nơi không nên đặt mật khẩu

Không đưa mật khẩu vào:

- `password=...` trong câu lệnh mount.
- Một dòng `/etc/fstab` dùng chung.
- Script được commit, shell history, ghi chú hoặc bản nháp bài học.
- Tin nhắn hỗ trợ, ảnh terminal hoặc báo cáo log không được kiểm soát.
- Tên tệp, tên mountpoint hoặc biến hiển thị qua công cụ debug.

Credentials file giúp tách bí mật khỏi cấu hình mount thông thường. Nó không mã hóa mật khẩu trên đĩa; người có quyền root hoặc quyền đọc bản sao của tệp vẫn có thể lấy nó.

Hướng dẫn Ubuntu khuyến nghị credentials file với quyền hạn chế thay vì mật khẩu trong fstab; xem [Mount CIFS shares permanently](https://ubuntu.com/server/docs/how-to/samba/mount-cifs-shares-permanently/).

### 5.3. Định dạng credentials file

Nội dung có dạng:

~~~text
username=TEN_TAI_KHOAN_MAY_CHU
password=MAT_KHAU_DUOC_NHAP_TRUC_TIEP_TRONG_EDITOR
domain=DOMAIN_NEU_MOI_TRUONG_YEU_CAU
~~~

Đây là mô tả trường, không phải bộ credential để sử dụng. Chỉ giữ dòng domain khi môi trường yêu cầu; username và domain cần đúng thông tin được cấp.

Không thêm khoảng trắng quanh dấu `=`, không dùng cú pháp shell `export` trong tệp. Không tự thêm dấu ngoặc kép quanh mật khẩu chỉ vì nó có ký tự đặc biệt: đây là định dạng file của helper, không phải một shell command.

Credentials file cũng tránh một số vấn đề phân tách tùy chọn bằng dấu phẩy khi đưa password vào chuỗi `-o`. Cú pháp trường được mô tả trong [mount.cifs(8)](https://man7.org/linux/man-pages/man8/mount.cifs.8.html).

### 5.4. Quyền tệp, thư mục cha và vòng đời

Một bố trí phù hợp cho mount do hệ thống quản lý:

~~~text
Thư mục riêng của root: mode 0700
  └─ smb.credentials: root:root, mode 0600
~~~

Đặt quyền hạn chế **trước khi** nhập bí mật. Sau lưu, kiểm tra owner/mode bằng `stat` mà không in nội dung.

Cần xét thêm:

- Trình soạn thảo có tạo swap, backup hoặc bản sao tạm ở nơi khác không?
- Tệp có đi vào backup/snapshot, thư mục đồng bộ hoặc artifact không?
- Mật khẩu thuộc tài khoản dịch vụ có phạm vi quyền tối thiểu không?
- Có lịch đổi/thu hồi credential và chủ sở hữu rõ ràng không?
- Khi đổi mật khẩu, session đang mount và lần mount mới sẽ được kiểm chứng thế nào?

Xóa credentials file không tự thu hồi tài khoản trên server và không bảo đảm một session đã xác thực lập tức mất quyền. Muốn thu hồi phải làm việc với chính sách tài khoản/session phía máy chủ.

Không hứa “xóa an toàn tuyệt đối” bằng một lần ghi đè tệp: journal, snapshot, SSD và backup có thể còn bản sao. Đối với lab, dùng credential thử có vòng đời ngắn và thu hồi ở server sau bài theo quy trình môi trường.

## 6. Thực hành A — mount thủ công trong môi trường thử

### 6.1. Điều kiện

Dùng một VM Ubuntu client riêng do bạn quản trị, có terminal của một user thường và quyền sudo. Không chạy toàn bộ lab trong root shell.

Người chuẩn bị môi trường cung cấp một hoặc cả hai nhánh:

**Nhánh NFS**

- Máy chủ và đường dẫn NFSv4.1 đã được cấp.
- Export chấp nhận `sec=sys` trên mạng thử được quản lý, không chứa dữ liệu nhạy cảm.
- User thường thực hiện lab có danh tính/quyền đọc đúng.
- Có tệp `LAB-MARKER.txt` với nội dung dự kiến.

**Nhánh SMB**

- Máy chủ/share thử hỗ trợ SMB 3.1.1 và mã hóa SMB.
- Tài khoản thử chỉ có quyền cần cho việc đọc marker; domain nếu cần.
- Mật khẩu được cấp qua kênh thích hợp.
- Share dùng mô hình phù hợp cho lab mapping UID/GID của client; nếu server trả ownership khác, người chuẩn bị đã mô tả cách kiểm chứng quyền.
- Có `LAB-MARKER.txt` với nội dung dự kiến.

Không cần hoàn thành cả hai nhánh nếu chỉ có một dịch vụ được chuẩn bị. Nếu chưa có dịch vụ phù hợp, làm phần bản nháp và bài tập; không tự tìm share trong mạng hoặc thử credential vào máy khác.

### 6.2. Ghi danh tính cục bộ và tạo điểm gắn riêng

Trong shell của user thường:

~~~bash
id
local_uid=$(id -u)
local_gid=$(id -g)
printf 'uid=%s gid=%s\n' "$local_uid" "$local_gid"
~~~

UID cần khác 0. Đây là danh tính cục bộ được dùng để quan sát khả năng truy cập SMB ở lab, không phải username/password SMB.

Tạo thư mục gốc lab có tên ngẫu nhiên:

~~~bash
netlab_root=$(sudo mktemp -d /mnt/netmount-lab.XXXXXX)
printf '%s\n' "$netlab_root"
~~~

Chỉ tiếp tục khi lệnh thành công và đường dẫn nằm trực tiếp dưới `/mnt` theo tên mới vừa tạo. Không thay biến bằng một thư mục có sẵn.

~~~bash
sudo chmod 0755 "$netlab_root"
nfs_mount="$netlab_root/nfs"
smb_mount="$netlab_root/smb"
sudo mkdir -- "$nfs_mount" "$smb_mount"
ls -ld -- "$netlab_root" "$nfs_mount" "$smb_mount"
findmnt --mountpoint "$nfs_mount"
findmnt --mountpoint "$smb_mount"
~~~

Hai điểm gắn mới phải rỗng, chưa có exact mount. Kết quả “không tìm thấy mount” ở đây là dự kiến. Nếu có mount hoặc đường dẫn không đúng, dừng để xác minh, không tháo một mount có trước.

### 6.3. Nhánh NFS: thay nguồn đúng thông tin được cấp

Dòng gán dưới là chỗ điền nguồn, không chạy nguyên văn placeholder:

~~~bash
nfs_source='TEN_MAY_CHU_DA_CAP:/DUONG_DAN_EXPORT_NHIN_TU_CLIENT'
~~~

Kiểm tra tên máy chủ bằng thông tin môi trường, rồi mount:

~~~bash
sudo mount -t nfs -o ro,vers=4.1,sec=sys,hard,nodev,nosuid,noexec "$nfs_source" "$nfs_mount"
~~~

Ý nghĩa trong lab:

| Tùy chọn | Mục đích |
|---|---|
| `ro` | Client mount chỉ đọc |
| `vers=4.1` | Dùng phiên bản đã được server thử hỗ trợ |
| `sec=sys` | Dùng cơ chế danh tính đã xác định cho mạng thử |
| `hard` | Giữ chính sách retry của nhánh NFS theo thiết kế |
| `nodev,nosuid,noexec` | Hạn chế một số cách sử dụng nội dung tại mount dữ liệu mẫu |

`ro` ở client không biến server/share thành chỉ đọc đối với mọi client khác. `noexec` cũng không thay thế kiểm soát nội dung: người dùng vẫn có thể đọc một script và đưa nó cho interpreter theo cách khác nếu có quyền.

Không tự bỏ `sec=`, đổi phiên bản hoặc thêm tùy chọn nới quyền khi mount thất bại. Giữ thông báo lỗi để chẩn đoán.

### 6.4. Kiểm chứng NFS

Sau mount thành công:

~~~bash
findmnt --mountpoint "$nfs_mount" -o SOURCE,TARGET,FSTYPE,OPTIONS
nfsstat -m
ls -ln -- "$nfs_mount/LAB-MARKER.txt"
cat -- "$nfs_mount/LAB-MARKER.txt"
~~~

Đối chiếu:

1. Exact target là điểm gắn lab.
2. Source đúng hostname/export đã cấp.
3. Loại filesystem là NFS; công cụ có thể hiển thị `nfs4` cho mount NFSv4.
4. Phiên bản và flavor bảo vệ khớp.
5. Có trạng thái chỉ đọc cùng các tùy chọn cần thiết.
6. User thường đọc được marker và nội dung khớp.

Không dùng `sudo cat` như cách bỏ qua một lỗi quyền. Với NFS, root trên client có thể còn bị root squash và không đại diện user dự kiến.

`nfsstat -m` có thể liệt kê các mount NFS khác trên máy; chỉ giữ dòng lab trong báo cáo. Không duyệt cây từ xa lớn hoặc chạy `du` toàn share chỉ để xác nhận một marker.

### 6.5. Nhánh SMB: tạo credentials file riêng trước khi nhập bí mật

Đặt nguồn đúng thông tin đã cấp:

~~~bash
smb_source='//TEN_MAY_CHU_DA_CAP/TEN_SHARE_DA_CAP'
~~~

Tạo thư mục bí mật mới có owner root, quyền mặc định hạn chế:

~~~bash
smb_secret_dir=$(sudo mktemp -d /etc/netmount-lab.XXXXXX)
smb_cred="$smb_secret_dir/smb.credentials"
printf '%s\n' "$smb_secret_dir"
sudo install -o root -g root -m 0600 /dev/null "$smb_cred"
sudo stat -c '%U:%G %a %n' -- "$smb_secret_dir" "$smb_cred"
~~~

Đường dẫn phải đúng thư mục mới được tạo. Kỳ vọng thư mục root:root 700, tệp root:root 600. Nếu khác, giải quyết trước khi nhập bí mật.

Mở editor:

~~~bash
sudoedit "$smb_cred"
~~~

Nhập username/password/domain thật theo định dạng đã học. Không dán các placeholder rồi coi đó là credential hợp lệ. Chọn editor/cấu hình không để bản sao bí mật ở thư mục chia sẻ; nếu môi trường có ghi phiên terminal, dùng cơ chế nhập được quản trị viên chấp thuận.

Sau lưu, chỉ kiểm tra metadata:

~~~bash
sudo stat -c '%U:%G %a %n' -- "$smb_secret_dir" "$smb_cred"
~~~

Không chạy `cat`, `grep` hoặc lệnh debug in nội dung credentials file vào báo cáo. `sudoedit` không phải cơ chế mã hóa bí mật; vẫn cần kiểm soát bản sao tạm/backup của editor và tài khoản thao tác.

### 6.6. Mount SMB với tùy chọn đã chọn

~~~bash
sudo mount -t cifs "$smb_source" "$smb_mount" -o "ro,vers=3.1.1,seal,credentials=$smb_cred,uid=$local_uid,gid=$local_gid,file_mode=0600,dir_mode=0700,nodev,nosuid,noexec"
~~~

Chuỗi lệnh chứa đường dẫn credentials file, không chứa password. Các biến trong shell phải còn đúng giá trị vừa xác minh.

Trong lab, `uid/gid` và mode tạo góc nhìn cục bộ hạn chế cho user đang thử ở cấu hình server không cung cấp ownership Unix tương ứng. Nếu server cung cấp ownership/extension khác, các mode có thể không quyết định mọi quyền như trong mô hình đơn giản; hãy đọc trạng thái thật, không thêm `forceuid` hoặc `noperm` tùy tiện.

`seal` yêu cầu bảo vệ mã hóa SMB, `vers=3.1.1` yêu cầu dialect đã thống nhất. Khi yêu cầu không được đáp ứng, coi đó là lỗi cần sửa ở tính tương thích/chính sách, không tự hạ xuống SMB1 hay guest.

### 6.7. Kiểm chứng SMB mà không làm lộ credential

~~~bash
findmnt --mountpoint "$smb_mount" -o SOURCE,TARGET,FSTYPE,OPTIONS
ls -ln -- "$smb_mount/LAB-MARKER.txt"
cat -- "$smb_mount/LAB-MARKER.txt"
~~~

Kiểm tra source, target, `cifs`, trạng thái `ro`, dialect/bảo vệ được báo và quyền đọc của user thường. Một số chi tiết session cần công cụ chẩn đoán riêng tùy kernel; nếu không có bằng chứng rõ cho yêu cầu mã hóa, ghi “chưa xác minh đầy đủ”, không suy ra từ việc mount trả về 0.

Đầu ra mount/log có thể chứa username, domain, địa chỉ máy chủ hoặc đường dẫn bí mật. Xem cục bộ, chỉ trích phần cần và che định danh phù hợp trước khi chia sẻ. Không thu thập toàn bộ CIFS debug state của máy thật vào bài.

Marker phải có sẵn và khớp nội dung được cấp. Nếu thiếu, không tạo marker mới để tự làm kết quả đúng. Nếu đọc bị từ chối, phân biệt local mode/ownership với quyền tài khoản SMB trên server.

### 6.8. Thu hồi mount theo thứ tự bình thường

Đóng trình xem và terminal đang dùng share, chuyển thư mục làm việc ra ngoài:

~~~bash
cd /
~~~

Chỉ với nhánh đã mount thành công:

~~~bash
sudo umount "$nfs_mount"
~~~

hoặc:

~~~bash
sudo umount "$smb_mount"
~~~

Xác nhận exact mount đã vắng bằng `findmnt --mountpoint`. Không chạy hai lệnh unmount mù khi một nhánh chưa được dùng hoặc còn nghi ngờ đường dẫn.

Nếu unmount báo busy, kiểm tra tiến trình/thư mục làm việc đang giữ tài nguyên và đóng chúng bình thường. Không dùng force, lazy unmount hoặc kill hàng loạt như bước mặc định.

Nếu server mất kết nối làm thao tác chờ, dừng các phép truy cập lặp lại và chuyển sang quy trình xử lý kết nối của môi trường. Không giả định việc bọc bằng timeout sẽ luôn thu hồi được một tác vụ đang chờ trong kernel.

### 6.9. Xóa đúng credentials file thử và điểm gắn rỗng

Chỉ khi SMB mount đã được tháo và không còn cấu hình nào tham chiếu tệp lab:

~~~bash
printf '%s\n' "$smb_secret_dir" "$smb_cred"
sudo stat -c '%U:%G %a %n' -- "$smb_cred"
~~~

Đối chiếu đúng đường dẫn đã tạo rồi thu hồi:

~~~bash
sudo rm -- "$smb_cred"
sudo rmdir -- "$smb_secret_dir"
~~~

Nếu không chạy nhánh SMB, không dùng các biến rỗng hoặc phỏng đoán đường dẫn để xóa. Không xóa đệ quy `/etc` hoặc thư mục có credential của cấu hình khác.

Sau khi cả hai điểm gắn không còn mount:

~~~bash
sudo rmdir -- "$nfs_mount" "$smb_mount"
sudo rmdir -- "$netlab_root"
~~~

`rmdir` cần thư mục rỗng. Nếu thất bại, xem đó là tín hiệu kiểm tra dữ liệu nền hoặc mount còn tồn tại, không chuyển sang xóa đệ quy.

Việc xóa tệp lab không thay thao tác thu hồi/đổi mật khẩu tài khoản thử trên server. Thực hiện phần vòng đời tài khoản theo quy trình do người quản trị môi trường cung cấp.

## 7. Soạn fstab cho mount lặp lại

### 7.1. Sáu trường và chỗ đặt bí mật

Dạng tổng quát:

~~~text
nguồn    điểm_gắn    loại    tùy_chọn    dump    fsck
~~~

Ví dụ **bản nháp** NFS cho môi trường thử đã mô tả:

~~~text
nfs-lab.example.test:/labdata /mnt/nfs-lab nfs ro,vers=4.1,sec=sys,hard,noauto,_netdev,nodev,nosuid,noexec 0 0
~~~

Ví dụ **bản nháp** SMB:

~~~text
//smb-lab.example.test/labshare /mnt/smb-lab cifs ro,vers=3.1.1,seal,credentials=/etc/netmount/smb.credentials,uid=UID_DA_XAC_MINH,gid=GID_DA_XAC_MINH,file_mode=0600,dir_mode=0700,noauto,_netdev,nodev,nosuid,noexec 0 0
~~~

Các hostname, UID/GID và đường dẫn credential phải được thay trước khi áp dụng. `/etc/netmount/smb.credentials` trong ví dụ là một đường dẫn thiết kế: bài lab thủ công không tự tạo tệp lâu dài tại đó. Không trỏ một cấu hình lâu dài tới credentials file thử đã bị thu hồi.

Đối với filesystem mạng, hai trường cuối thường dùng `0 0`; không yêu cầu fsck của client kiểm tra filesystem vật lý ở máy chủ qua dòng này. Cấu trúc fstab được mô tả trong [fstab(5)](https://man7.org/linux/man-pages/man5/fstab.5.html).

Mật khẩu vẫn nằm ngoài fstab. Fstab có thể đọc được bởi nhiều tài khoản trên máy; việc đổi mode của toàn bộ fstab để giấu một password là cách thiết kế không phù hợp.

### 7.2. noauto để thử một dòng có chủ đích

`noauto` giúp dòng không được kéo vào tự động theo target boot thông thường. Bạn vẫn có thể mount đích danh:

~~~bash
sudo mount /mnt/nfs-lab
~~~

hoặc:

~~~bash
sudo mount /mnt/smb-lab
~~~

Dùng đúng đích của nhánh đã chuẩn bị. Một lệnh chỉ nêu target cho phép `mount` tra dòng tương ứng trong fstab. Nếu cung cấp cả source và target ở dòng lệnh, bạn có thể đang kiểm chứng một bộ tùy chọn khác, không phải dòng fstab muốn thử.

Không dùng `mount -a` để thử một dòng mới trên máy có nhiều cấu hình. Nó có thể kích hoạt các mount khác ngoài phạm vi bài.

### 7.3. Khoảng trắng phải được escape trong fstab

Shell quote và escape của fstab là hai cơ chế khác nhau. Trong fstab, khoảng trắng trong một trường cần được mã hóa như `\040`, ví dụ:

~~~text
//smb.example.test/Team\040Docs /srv/team-docs cifs credentials=/etc/netmount/team.credentials,noauto,ro,vers=3.1.1,seal 0 0
~~~

Trong lệnh shell, dùng quote thích hợp quanh đường dẫn/nguồn chứa khoảng trắng. Đừng chép dấu nháy shell vào fstab rồi cho rằng parser sẽ giữ nguyên cả trường như shell.

Để bài thực hành dễ kiểm chứng, dùng tên điểm gắn và credentials file không có khoảng trắng.

### 7.4. Kiểm tra bản nháp mà chưa áp dụng

Tạo thư mục bản nháp không chứa password:

~~~bash
mount_draft_dir=$(mktemp -d)
mount_draft="$mount_draft_dir/fstab.network.draft"
printf '%s\n' "$mount_draft"
~~~

Dùng editor tạo một dòng NFS hoặc SMB đã điền đủ dữ kiện. Sau đó:

~~~bash
findmnt --verify --verbose --tab-file "$mount_draft"
~~~

Lệnh giúp phát hiện vấn đề của bảng mount. Nó không xác thực password, không kiểm tra ACL server, không bảo đảm máy chủ sẽ online ở boot và không chứng minh encryption đã được thương lượng.

Nếu target hoặc credentials file chưa tồn tại, các thông báo liên quan cần được giải thích trong trạng thái bản nháp. Không xóa thông báo lỗi chỉ để có một báo cáo “PASS”. Bản nháp có placeholder phải được ghi là chưa sẵn sàng áp dụng.

### 7.5. Nếu áp dụng một dòng trên VM, theo một giao dịch rõ ràng

Chỉ sau khi nhánh mount thủ công đã thành công và VM cho phép thử cấu hình:

1. Chọn điểm gắn mới chưa có cấu hình/mount, tạo thư mục rỗng và xác minh nguồn.
2. Với SMB, chuẩn bị credentials file lâu dài theo owner/mode đã học; ghi nhận vòng đời và bản sao.
3. Sao lưu fstab để đối chiếu, rồi dùng `sudoedit /etc/fstab` thêm đúng một dòng `noauto` của nhánh.
4. Đọc lại dòng, chạy kiểm tra fstab, nạp lại systemd manager.
5. Mount đúng target, đối chiếu source/type/options và marker.
6. Unmount bình thường trước khi sửa/gỡ dòng.
7. Gỡ đúng dòng/comment của lab, reload, xác nhận mount vắng và chỉ thu hồi tệp/điểm gắn do mình tạo.

Các lệnh quản lý trong giai đoạn đó:

~~~bash
sudoedit /etc/fstab
sudo findmnt --verify --verbose
sudo systemctl daemon-reload
~~~

Giữ các dòng root, boot, swap và mount khác nguyên vẹn. Khi có thay đổi đồng thời, bản sao cũ chỉ dùng đối chiếu; không chép đè toàn bộ fstab để quay lại.

Không reboot chỉ để hoàn thành lab `noauto`. Thử runtime từ fstab và thử boot là hai giai đoạn khác nhau.

## 8. Boot, automount và sự cố máy chủ

### 8.1. Chọn hành vi theo vai trò dữ liệu

| Chính sách | Khi phù hợp | Giới hạn cần hiểu |
|---|---|---|
| Mount bắt buộc khi boot | Dữ liệu cần để hệ thống/dịch vụ đạt trạng thái mong muốn | Cần đường mạng, credential và kế hoạch xử lý lỗi |
| `nofail` | Máy được phép tiếp tục boot khi share không có | Không bảo đảm ứng dụng có dữ liệu |
| `noauto` | Chủ động mount khi cần | Dependency khác vẫn có thể yêu cầu mount |
| Automount | Chỉ thực hiện mount khi đường dẫn được truy cập | Lần truy cập đầu vẫn có thể chờ hoặc lỗi |

NFS/SMB được systemd nhận diện là filesystem mạng qua loại. `_netdev` thể hiện hoặc ép phân loại mạng khi cần; nó không tạo DNS, VPN, ticket, password hoặc bảo đảm server đang nhận kết nối.

`network-online.target` là điểm đồng bộ theo cơ chế mạng của máy, không phải phép giám sát máy chủ file liên tục. Đọc ý nghĩa của target trong [systemd.special](https://www.freedesktop.org/software/systemd/man/latest/systemd.special.html).

### 8.2. nofail không ngăn ứng dụng ghi vào thư mục nền

Nếu một dịch vụ luôn ghi vào `/srv/shared` nhưng share chưa mount, đường dẫn có thể chỉ là thư mục trên filesystem gốc. Ứng dụng có thể tạo dữ liệu ngoài nơi dự kiến.

Do đó, dịch vụ cần mount phải có dependency/điều kiện phù hợp với mount và cách xử lý khi thiếu dữ liệu. Cấu hình `nofail` ở fstab chỉ cho phép boot tiếp; nó không tự dừng mọi dịch vụ liên quan và không chuyển dữ liệu cục bộ sang server sau này.

Tương tự, không dùng việc thư mục có tệp như bằng chứng share đã mount. Kiểm tra exact mountpoint và source.

### 8.3. Automount là hai trạng thái

Một ví dụ thiết kế, chỉ xét trên giấy:

~~~text
nfs.example.test:/team /srv/team nfs ro,vers=4.1,sec=krb5p,hard,_netdev,nofail,x-systemd.automount,x-systemd.idle-timeout=5min,x-systemd.mount-timeout=30s,nodev,nosuid 0 0
~~~

Môi trường Kerberos trong ví dụ phải đã tích hợp. Không thay nguồn lab `sec=sys` bằng dòng này mà bỏ qua điều kiện xác thực.

Chuỗi trạng thái:

~~~text
.automount hoạt động tại /srv/team
  → chưa nhất thiết có remote filesystem
  → một tiến trình truy cập đường dẫn
  → .mount được kích hoạt
  → xác thực và mount thành công hoặc lỗi
~~~

Một mount loại `autofs` tại điểm gắn có thể chỉ là cơ chế chờ automount. Nó chưa chứng minh NFS/SMB đã được gắn và marker đọc được.

Khi dùng `x-systemd.automount`, `noauto` không còn tác dụng như cách “tắt tự khởi động automount”. Không kết hợp chúng rồi suy luận theo nghĩa từng từ riêng. Cơ chế kích hoạt theo đường dẫn được mô tả trong [systemd.automount](https://www.freedesktop.org/software/systemd/man/latest/systemd.automount.html).

### 8.4. Các loại timeout khác nhau

| Cấu hình | Câu hỏi nó hướng tới |
|---|---|
| Timeout lệnh mount do manager | Chờ bước thiết lập mount hoàn tất bao lâu? |
| Timeout/retry của giao thức | Một yêu cầu mạng được thử lại thế nào? |
| Idle timeout automount | Khi không dùng, lúc nào thử unmount? |
| Timeout của ứng dụng | Ứng dụng chờ thao tác của mình theo chính sách nào? |

`x-systemd.mount-timeout=30s` không hứa mọi lần đọc/ghi sau khi mount đều trả trong 30 giây. `x-systemd.idle-timeout=5min` cũng không hứa tháo được khi vẫn có tài nguyên đang dùng.

`x-systemd.device-timeout` hướng tới chờ thiết bị; nó không phải tùy chọn chung để kiểm soát một SMB server. Các lựa chọn generator và ngữ nghĩa noauto/nofail được mô tả trong [systemd.mount](https://www.freedesktop.org/software/systemd/man/latest/systemd.mount.html).

### 8.5. Không chữa NFS chờ bằng cách đổi sang soft vô điều kiện

NFS `hard` có thể tiếp tục retry khi yêu cầu chưa được đáp ứng. Đổi sang `soft`/`softerr` làm thay đổi cách trả lỗi cho ứng dụng và có thể gây rủi ro toàn vẹn dữ liệu trong một số tình huống.

`timeo` và `retrans` điều khiển các phần của retry, không đơn giản là “tổng thời gian ứng dụng được phép chờ”. Các lựa chọn đó phải dựa trên workload và yêu cầu dữ liệu. Xem cảnh báo trong [nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html).

Lab không tắt server hoặc ngắt mạng để quan sát treo. Muốn kiểm thử lỗi mạng cần môi trường riêng, dữ liệu bỏ được, ứng dụng hiểu lỗi và kế hoạch thu hồi rõ ràng.

### 8.6. Xem unit được sinh

Với điểm gắn cố định, lấy tên unit bằng:

~~~bash
systemd-escape --path --suffix=mount /srv/team
systemd-escape --path --suffix=automount /srv/team
~~~

Dùng đúng kết quả để xem `systemctl cat`, `systemctl status` và journal theo unit. Dấu gạch ngang trong đường dẫn có thể được escape; không tự đoán tên unit khi không chắc.

Không sửa tệp trong `/run/systemd/generator*`. Cấu hình nguồn nằm ở fstab hoặc native unit đã được quản trị. Không dùng `systemctl enable` cho generated unit như cách lưu thay đổi fstab.

Nếu có automount, việc đọc hoặc liệt kê đường dẫn cũng có thể kích hoạt mount. Khi thu hồi, kiểm soát tiến trình truy cập và trạng thái automount; unmount remote đơn lẻ có thể bị truy cập tiếp kéo lên lại. Phần lab thủ công không tạo automount nên tránh được sự lẫn trạng thái này.

## 9. Chẩn đoán theo lớp

### 9.1. Bảng triệu chứng

| Triệu chứng | Lớp cần kiểm tra trước | Tránh cách sửa tạm |
|---|---|---|
| Không phân giải được hostname | DNS, tên được cấp, VPN/mạng | Gửi credential tới IP phỏng đoán |
| Timeout/kết nối bị từ chối | Route, dịch vụ, firewall đúng phạm vi | Tắt firewall toàn máy |
| Helper không tồn tại | Gói client/kernel hỗ trợ | Cài server không cần thiết |
| NFS access denied khi mount | Export path/policy/client/security flavor | Export toàn mạng hoặc bỏ kiểm soát |
| NFS mount được nhưng user không đọc | UID/GID, ánh xạ, ACL/quyền trên server | Tắt root squash |
| SMB logon failure | Username/domain/password/account policy | Thử mật khẩu liên tục hoặc bật guest |
| SMB không hỗ trợ yêu cầu dialect/encryption | Khả năng client/server và chính sách | Hạ SMB1 hoặc bỏ seal tùy tiện |
| SMB có mount nhưng user bị từ chối | Local mode/ownership và ACL server | Thêm noperm hoặc chmod 777 toàn cây |
| Marker không khớp | Source/share/export hoặc môi trường sai | Tạo marker mới để tự xác nhận |
| Mount đang busy | FD, thư mục làm việc, ứng dụng | Force/lazy/kill hàng loạt |
| Boot tiếp nhưng ứng dụng ghi local | Thiếu dependency và exact mount | Chỉ thêm nofail rồi coi hoàn tất |

Một thông báo “permission denied” có thể xuất hiện ở bước xác thực, chọn share/export hoặc truy cập tệp. Cần ghi thao tác cụ thể và thời điểm, không đoán chỉ từ một câu cuối.

### 9.2. showmount không phải phép thử quyết định cho NFSv4

Trong phạm vi được phép, quản trị viên có thể dùng `showmount` để hỏi thông tin từ dịch vụ MNT của server. Nhưng server chỉ phục vụ NFSv4 có thể không công bố dịch vụ đó.

Vì vậy, `showmount -e` lỗi hoặc không liệt kê điều mong đợi không tự chứng minh NFSv4 không hoạt động. Dùng export path và phiên bản được người quản trị cấp, kết hợp mount/log đúng phạm vi. Giới hạn này được nêu trong [showmount(8)](https://man7.org/linux/man-pages/man8/showmount.8.html).

Không dùng danh sách export như quyền tự động được đọc mọi export. Quyền mount và quyền dữ liệu vẫn thuộc chính sách server.

### 9.3. Giữ kiểm tra quyền hai phía của SMB

Client có thể kiểm tra quyền cục bộ, còn server xét quyền tài khoản session. Tùy chọn `noperm` bỏ một lớp kiểm tra trên client, không làm server cấp quyền mới.

Dùng nó để “sửa lỗi cho nhanh” có thể mở dữ liệu của cùng session cho các user khác trên máy khách. Hãy xem UID/GID/mode, cơ chế ownership được thương lượng và ACL share/filesystem trên server trước.

Tương tự, `chmod` qua SMB không phải lúc nào cũng có hành vi như ext4 cục bộ; cần xem Unix/POSIX extensions và khả năng lưu quyền của server. Đừng dùng `chmod -R 777` như một phép chẩn đoán.

### 9.4. Log cần có phạm vi và được che thông tin

Có thể xem kernel log quanh thời điểm thử trên máy lab:

~~~bash
sudo journalctl -b -k --since "10 minutes ago" --no-pager
~~~

Với fstab/systemd, ưu tiên thêm log của đúng mount unit. Với Kerberos hoặc credential helper, chỉ xem thành phần liên quan theo quy trình môi trường.

Không bật shell tracing `set -x` quanh xử lý credential, không in credentials file, không ghi lại password để “chứng minh nhập đúng”. Trước khi chia sẻ đầu ra, kiểm tra username, domain, địa chỉ và đường dẫn có cần che không.

### 9.5. Lệnh quan sát cũng có thể chạm mạng

`ls`, `stat`, `df`, trình quản lý tệp hoặc một ứng dụng index có thể cần truy cập mount và chờ server. Khi một mount đã mất phản hồi, lặp nhiều lệnh không làm bằng chứng tốt hơn và có thể tạo thêm tiến trình chờ.

Thu thập trạng thái manager/mount table có mục tiêu, xác định tiến trình bị ảnh hưởng và làm việc với người quản trị server/mạng. Không thử đổi hàng loạt timeout hay force unmount trên dữ liệu thật trong lúc chưa biết có ghi đang chờ hay không.

## 10. Các tình huống vận hành cần xử lý đúng

### 10.1. Máy trạm có nhiều user dùng một SMB mount

Một quản trị viên mount share bằng tài khoản `team-reader` rồi đặt ownership cục bộ cho một nhóm Linux. Khi nhiều người trong nhóm truy cập, server có thể vẫn thấy cùng danh tính SMB của mount.

Điều đó có thể phù hợp với một vùng tài liệu dùng chung nếu chính sách đã chấp nhận. Nó không phù hợp nếu server phải kiểm toán hoặc phân quyền riêng từng người mà hệ thống lại chỉ dùng một session chung.

Cần chọn giữa các mô hình:

| Mục tiêu | Điều cần thiết kế |
|---|---|
| Một tài khoản dịch vụ đọc chung | Quyền server tối thiểu, giới hạn user cục bộ được dùng |
| Mỗi người có quyền server riêng | Cơ chế danh tính/session theo user và quản lý credential |
| Chỉ mount sau đăng nhập | Tích hợp vòng đời đăng nhập và logout phù hợp |
| Dịch vụ không có phiên người dùng | Credential/ticket phù hợp cho dịch vụ, không dựa vào cache của người đăng nhập tình cờ |

Không lưu mật khẩu tài khoản domain cá nhân của quản trị viên để một dịch vụ tự mount lâu dài chỉ vì nó đang hoạt động trong phiên thử.

### 10.2. NFS cùng tên user nhưng khác số định danh

Trên client có user `an`, server cũng hiển thị tên `an`. Điều đó chưa đủ để khẳng định mapping đã đúng.

Một hồ sơ chẩn đoán cần đối chiếu ID số của tiến trình/tệp, nguồn danh tính, domain ánh xạ nếu có và flavor bảo vệ. Người quản trị server xác nhận đối tượng nào được phép đọc, thay vì chỉ đổi hiển thị ownership trên client.

Không chữa bằng cách gán UID của root cho user hoặc chown cả share từ client. Cấu hình danh tính là nền tảng của quyền, không phải một chi tiết trang trí cho `ls -l`.

### 10.3. Credential đổi nhưng mount cũ vẫn dùng được

Session đã xác thực và lần mount mới không nhất thiết có cùng trạng thái ngay khi mật khẩu server đổi. Một credentials file được cập nhật trên client cũng không tự bảo đảm mọi session cũ đã đổi.

Quy trình đổi cần:

1. Xác định mount/dịch vụ đang dùng credential.
2. Cấp và lưu bí mật mới qua kênh thích hợp.
3. Thực hiện thay session theo cơ chế được hỗ trợ, có kế hoạch dừng/khôi phục nếu cần.
4. Kiểm chứng lần mount và truy cập mới.
5. Thu hồi credential cũ phía server và quản lý bản sao phía client.

Không đưa cả mật khẩu cũ và mới vào một ticket hỗ trợ. Không kết luận thu hồi đã thành công chỉ vì đã xóa một tệp local.

### 10.4. Máy chủ đổi export hoặc phục hồi dữ liệu

NFS có thể báo stale file handle trong một số tình huống khi đối tượng/export phía server thay đổi. Lỗi đó không đồng nghĩa mật khẩu sai hoặc client thiếu quyền root.

Cần xác định thay đổi ở server, tiến trình đang giữ tệp và cách khôi phục mount theo kế hoạch. Đừng bắt đầu bằng force unmount hoặc xóa nội dung tại điểm gắn.

Với SMB, share đổi tên, tài khoản khóa hoặc chính sách encryption thay đổi cũng có thể làm mount/reconnect thất bại. Giữ source và chính sách mong muốn làm chuẩn để điều tra, không tự chọn một share khác “có vẻ giống”.

### 10.5. Mất mount làm xuất hiện hai bộ dữ liệu

Một dịch vụ ghi dưới `/srv/team` khi remote mount chưa có. Sau đó mount lại, bộ tệp local bị che, trong khi dữ liệu server lại xuất hiện.

Đây là sự cố về thứ tự và dependency, không phải một cơ chế sync bị chậm. Cần:

- Ngăn nguồn ghi tiếp tục làm hai bộ lệch thêm.
- Xác định thời gian nào dữ liệu nằm local và thời gian nào nằm remote.
- Sao lưu/đối chiếu theo quyền và trách nhiệm của dữ liệu.
- Hợp nhất bằng quy trình phù hợp, không ghi đè tự động.
- Sửa điều kiện khởi chạy dịch vụ và cảnh báo mất mount.

Bài thực hành không tạo dữ liệu ghi nên không có phép hợp nhất này. Trong vận hành, `nofail` cần được xem cùng thiết kế ứng dụng.

## 11. Bằng chứng và giới hạn của việc kiểm chứng

### 11.1. Mỗi bằng chứng trả lời một câu hỏi

| Bằng chứng | Có thể kết luận | Chưa đủ để kết luận |
|---|---|---|
| DNS trả địa chỉ đúng hồ sơ | Tên được phân giải như dự kiến tại thời điểm đo | Dịch vụ file hoạt động hoặc server được tin cậy mật mã |
| Mount trả thành công | Một mount đã được thiết lập theo cơ chế được gọi | Đúng mọi quyền ứng dụng hoặc đúng encryption nếu chưa xem |
| Exact mount có source/type đúng | Đường dẫn đang gắn filesystem mong muốn | Marker đúng hoặc dữ liệu đọc được |
| User thường đọc đúng marker | Luồng đọc cụ thể có quyền và đúng nội dung mẫu | Mọi user đều đúng quyền hoặc quyền ghi phù hợp |
| Tùy chọn/session chứng minh bảo vệ | Yêu cầu được kiểm chứng cho mount/session đó | Mọi mount khác cũng được bảo vệ |
| Unmount thành công | Mount đó đã được tháo trong namespace đang xem | Tài khoản server đã bị thu hồi |
| Bản nháp fstab kiểm tra được | Đã kiểm tra một phần cấu trúc/cấu hình | Xác thực, server availability hoặc boot đã PASS |

Đối với NFS, `nfsstat -m` báo thông tin từng NFS mount; đó là công cụ giúp đối chiếu mount cụ thể chứ không phải lệnh thay đổi export. Xem [nfsstat(8)](https://man7.org/linux/man-pages/man8/nfsstat.8.html).

### 11.2. Báo cáo thực hành không chứa bí mật

Mẫu báo cáo:

~~~text
Nhánh đã thực hiện: NFS / SMB
Môi trường: VM client và dịch vụ thử được cấp
Nguồn: đã xác minh, định danh che nhất quán nếu cần
Điểm gắn: đường dẫn lab
Danh tính đọc: UID/GID cục bộ và loại xác thực server
Phiên bản/bảo vệ: giá trị dự kiến và bằng chứng quan sát
Exact mount: PASS/FAIL
Marker: PASS/FAIL
Credential file: owner/mode PASS/FAIL, không đính kèm nội dung
Unmount: PASS/FAIL
Thu hồi tệp/điểm gắn lab: PASS/FAIL
Fstab: chỉ dự thảo / đã thử runtime
Boot: chưa thử hoặc kết quả của phép thử riêng
Giới hạn/chưa xác minh:
~~~

Không cần đưa password, nội dung credentials file hoặc ticket cache vào bất kỳ bằng chứng nào. Nếu một bí mật vô tình xuất hiện trong ảnh/lệnh/log đã chia sẻ, che bản sao không thay thế việc đánh giá và thu hồi/đổi bí mật theo quy trình.

### 11.3. Việc gì nằm ngoài lab này?

Lab không xác minh tính sẵn sàng khi server hỏng, dữ liệu ghi nhiều client, khóa ứng dụng, throughput, backup, khôi phục hoặc quyền của mọi user. Không lấy một lần đọc marker để chứng nhận một ứng dụng sản xuất đã tương thích với network filesystem.

Nếu cần mở rộng, tách thành các phép thử có mục tiêu và dữ liệu bỏ được. Mỗi phép thử phải nêu phạm vi, điều kiện lỗi, tiêu chí thành công và cách thu hồi.

## 12. Bài tập tự luyện

Thực hiện phần đề trước khi xem hướng dẫn trả lời. Mọi hostname và account ở bài tập là ký hiệu minh họa.

### Bài 1 — Chọn cú pháp nguồn

Cho:

~~~text
NFS server: nfs.example.test
Đường dẫn client được cấp: /team
SMB server: smb.example.test
Tên share được cấp: TeamDocs
~~~

Viết source tương ứng của hai giao thức. Có thể suy ra đường dẫn vật lý trên server chỉ từ source đó không?

### Bài 2 — Phiên bản và bảo vệ

Một người nói: “Đã mount NFSv4 nên dữ liệu chắc chắn được mã hóa.” Người khác nói: “Filesystem type là cifs nên chắc đang dùng SMB1.”

Giải thích sai ở đâu. Nêu những thông tin cần xem thêm để xác nhận bảo vệ đường truyền.

### Bài 3 — NFS không hỏi password

Một export dùng `sec=sys` không hỏi mật khẩu khi mount. Người học cho rằng server không có quyền truy cập và ai cũng đọc được.

Chỉ ra kết luận chưa đúng, vai trò của UID/GID và giới hạn tin cậy của cơ chế này.

### Bài 4 — Root trên client không đọc được

User thường dự kiến có quyền đọc marker, nhưng quản trị viên thử `sudo cat` và bị từ chối. Có nên đề nghị tắt root squash ngay không?

Nêu hướng kiểm tra và vì sao root cục bộ không bảo đảm quyền tương ứng ở NFS server.

### Bài 5 — SMB uid khác tài khoản máy chủ

Một mount dùng credential `labreader` cùng `uid=1001`. User UID 1001 đọc được tệp. Người quản trị nói server đang xác thực bằng tài khoản tên “1001”.

Phân biệt hai danh tính. Nếu labreader không có quyền share, `uid=1001` có cấp quyền server không?

### Bài 6 — Credential trong câu lệnh

Một người đặt mật khẩu vào tùy chọn `password=` của lệnh rồi chụp terminal gửi nhóm hỗ trợ.

Nêu các nơi bí mật có thể đã xuất hiện và cách thay quy trình cho lần sau. Nếu ảnh đã được chia sẻ, chỉ xóa dòng history có đủ xử lý không?

### Bài 7 — Tệp credential 0644

Một credentials file chứa account dịch vụ được tạo trong thư mục home, mode 0644. Sau đó người học đổi thành 0600 và kết luận chưa từng có rủi ro vì “chỉ dùng vài phút”.

Giải thích vì sao kết luận đó chưa có cơ sở. Quy trình nên đặt quyền ở thời điểm nào, và còn phải xem những bản sao nào?

### Bài 8 — Permission denied sau mount SMB

Mount SMB thành công, nhưng user thường không đọc được marker. Có đề xuất thêm `noperm` và chạy chmod 777 cả cây.

Nêu hai lớp quyền cần xem và vì sao các cách sửa đó chưa phù hợp để chẩn đoán.

### Bài 9 — nofail và ứng dụng

Dòng mount từ xa có `nofail`. Máy boot được khi server không có, ứng dụng vẫn ghi vào `/srv/team`.

Dữ liệu mới có thể đang nằm ở đâu? Vì sao việc boot thành công không chứng minh cấu hình dữ liệu đúng? Cần bổ sung loại ràng buộc nào cho dịch vụ?

### Bài 10 — Automount chưa phải remote mount

`findmnt` cho thấy `autofs` tại `/srv/team`. Chưa ai truy cập tệp trong đó. Người học báo NFS và Kerberos đều PASS.

Kết luận đó thiếu bằng chứng gì? Nếu dòng còn có `noauto`, có thể tin rằng automount sẽ không được kéo vào boot không?

### Bài 11 — Timeout không cùng phạm vi

Một dòng có `x-systemd.mount-timeout=30s`. Sau mount thành công, server mất phản hồi và một lần đọc chờ lâu hơn 30 giây.

Có nhất thiết nghĩa systemd bỏ qua cấu hình không? Giải thích phạm vi timeout. Vì sao không đổi NFS thành `soft` một cách mặc định?

### Bài 12 — showmount không có kết quả

Server được mô tả là NFSv4-only. `showmount -e` không trả danh sách mong đợi nhưng quản trị viên đã cấp đúng đường dẫn mount NFSv4.

Đã đủ để kết luận dịch vụ NFS hỏng chưa? Cần dựa vào thông tin và phép kiểm tra nào tiếp theo?

### Bài 13 — Mount nhầm và marker

Một đường dẫn chứa marker do người học tự tạo sau khi mount lỗi. Sau đó người đó đọc marker và báo share đã truy cập được.

Vì sao phép chứng minh không hợp lệ? Nêu thứ tự kiểm chứng đúng trước khi đọc marker.

### Bài 14 — Thu hồi và vòng đời credential

Sau lab SMB, người học đã xóa credentials file nhưng mount vẫn còn active. Người đó cho rằng access đã bị thu hồi và dùng xóa đệ quy điểm gắn để dọn.

Chỉ ra hai sai lầm. Nêu thứ tự thu hồi của lab và phân biệt thu hồi mount với thu hồi account server.

## 13. Hướng dẫn trả lời và tự đối chiếu

### Bài 1

Nguồn NFS:

~~~text
nfs.example.test:/team
~~~

Nguồn SMB:

~~~text
//smb.example.test/TeamDocs
~~~

Chúng mô tả namespace được dịch vụ công bố. Không suy ra chắc chắn đường dẫn vật lý: NFSv4 có namespace/pseudo-root, còn share SMB có tên được ánh xạ phía server.

### Bài 2

NFS version và security flavor/transport là các thông tin khác nhau. Cần xem cơ chế như Kerberos privacy hoặc bảo vệ transport đã triển khai và được thương lượng.

`cifs` là tên filesystem/client của Linux, vẫn dùng được cho SMB hiện đại. Cần xem dialect `vers` cùng trạng thái session/bảo vệ. Signing và encryption cũng không đồng nghĩa; SMB3 có khả năng mã hóa không tự là bằng chứng một mount cụ thể đã mã hóa.

### Bài 3

Không có lời nhắc password không có nghĩa không có policy. Server có thể giới hạn client/export và xét thông tin UID/GID/quyền filesystem theo AUTH_SYS.

Cơ chế này dựa vào ranh giới tin cậy của client và mạng, không cung cấp xác thực mật mã mạnh cho từng user chỉ bằng `sec=sys`. Phải dùng đúng môi trường đã được thiết kế, không mở nó cho các client không đáng tin theo một mẫu chung.

### Bài 4

Không tắt root squash như phản xạ. Xem user thực tế được cấp quyền, owner/GID/ACL, export policy và cơ chế mapping.

Root trên client có thể bị ánh xạ sang danh tính vô danh tại server. Phép kiểm chứng nên chạy bằng user dự kiến của ứng dụng. Root squash không phải một lỗi cần bỏ để user đọc tài liệu.

### Bài 5

`labreader` là danh tính SMB dùng để server xác thực/ủy quyền trong mô hình mount một credential. `uid=1001` liên quan góc nhìn ownership/quyền trên Linux client trong chế độ phù hợp.

Nó không biến UID 1001 thành tài khoản server và không cấp quyền share cho labreader. ACL/quyền server vẫn phải cho phép thao tác.

### Bài 6

Bí mật có thể xuất hiện trong history, log ghi lệnh, ảnh terminal, script/bản sao câu lệnh hoặc công cụ quan sát tiến trình theo môi trường. Lần sau dùng lời nhắc tương tác hoặc credentials file được bảo vệ; không đưa password vào `-o`.

Nếu đã chia sẻ, xóa history chỉ xử lý một bản. Cần đánh giá nơi đã lộ và đổi/thu hồi credential theo quy trình, đồng thời quản lý các bản sao liên quan. Không gửi lại bí mật trong báo cáo xử lý.

### Bài 7

Trong khoảng mode 0644, user khác có quyền phù hợp có thể đã đọc. Không có bằng chứng đọc không đồng nghĩa chưa có khả năng lộ.

Đặt owner/mode hạn chế trước khi nhập bí mật, bảo vệ thư mục cha và xem backup, snapshot, editor swap/temp, đồng bộ file và log/ảnh. Đổi mode về sau không thu hồi những bản đã được tạo.

### Bài 8

Cần xem quyền/ownership/mode ở client và quyền tài khoản session trên share/filesystem server. Mount thành công mới chứng minh một phần bước kết nối, chưa chứng minh user đọc được tệp.

`noperm` bỏ một lớp kiểm tra client và có thể mở rộng khả năng truy cập local; nó không cấp thêm ACL server. Chmod toàn cây có thể thay quyền dữ liệu thật hoặc không có ngữ nghĩa như ext4, nên không phù hợp làm phép dò lỗi.

### Bài 9

Dữ liệu có thể nằm trong thư mục nền trên filesystem cục bộ, thường là root nếu không có mount cha riêng. `nofail` chỉ đổi yêu cầu của quá trình boot; nó không làm dữ liệu xuất hiện và không giữ ứng dụng khỏi ghi local.

Dịch vụ cần dependency/điều kiện phù hợp tới mount và hành vi rõ khi thiếu dữ liệu. Khi mount lại, dữ liệu nền bị che chứ không được tự chuyển lên server.

### Bài 10

Autofs có thể chỉ cho biết điểm automount đã sẵn sàng chờ truy cập. Cần mount remote thực với đúng source/type/bảo vệ và đọc marker bằng danh tính phù hợp; Kerberos còn cần chứng cứ luồng xác thực tương ứng.

Khi dùng `x-systemd.automount`, `noauto` không có tác dụng tắt việc kéo automount theo cách hiểu đơn giản. Đọc ngữ nghĩa kết hợp và unit được sinh.

### Bài 11

Không nhất thiết. Timeout đó kiểm soát thời gian manager chờ lệnh thiết lập mount, không phải giới hạn mọi I/O sau khi mount đã thành công.

NFS hard/soft điều khiển phản ứng retry/lỗi của yêu cầu. Soft có rủi ro toàn vẹn trong một số trường hợp và phải dựa trên yêu cầu workload, không phải nút chữa treo chung. Cần điều tra server/mạng và thiết kế chịu lỗi.

### Bài 12

Chưa đủ. Showmount dùng dịch vụ MNT; NFSv4-only có thể không công bố dịch vụ đó.

Dùng hostname/export path và version/security flavor đã được cấp, kiểm tra DNS/route/dịch vụ đúng phạm vi, thử mount được phép và xem thông báo/log. Không tự đoán đường dẫn hoặc mở toàn bộ firewall để làm showmount có kết quả.

### Bài 13

Marker tự tạo khi mount chưa có có thể chỉ nằm trên filesystem local. Đọc lại nó chỉ chứng minh đường dẫn local có dữ liệu, không chứng minh share.

Cần trước hết xác nhận mount thành công, exact target, đúng source/type/options và danh tính. Marker phải do môi trường từ xa chuẩn bị sẵn với nội dung dự kiến, rồi mới dùng nó để kiểm chứng luồng đọc.

### Bài 14

Xóa file không tự kết thúc session đã mount hoặc thu hồi account server. Xóa đệ quy điểm gắn đang active có thể tác động trực tiếp dữ liệu remote và không phải cách tháo mount.

Thứ tự của lab là đóng người dùng tài nguyên, ra khỏi thư mục, unmount bình thường, xác nhận exact mount vắng, gỡ cấu hình lab nếu có, thu hồi đúng credentials file do lab tạo và dùng rmdir cho điểm gắn rỗng. Thu hồi/đổi mật khẩu account server là thao tác riêng theo quản trị dịch vụ.

## 14. Tiêu chí hoàn thành

Bạn hoàn thành bài khi có thể chỉ rõ source từ xa, target cục bộ, giao thức/version, danh tính server, quyền local và cơ chế bảo vệ đường truyền; sau đó chứng minh mount đúng và user dự kiến đọc đúng marker.

Với SMB, thông tin xác thực phải được nhập hoặc lưu theo cách tránh xuất hiện trong lệnh/fstab/báo cáo, có owner/mode và vòng đời rõ ràng. Với NFS, cần hiểu flavor bảo vệ, quan hệ danh tính và phạm vi tin cậy của client.

Ghi rõ kết quả runtime, phần chỉ dự thảo và điều chưa kiểm chứng. Thu hồi đúng mount, credential và thư mục lab đã tạo; không mở rộng quyền hoặc hạ bảo vệ chỉ để đạt một lần mount thành công.

