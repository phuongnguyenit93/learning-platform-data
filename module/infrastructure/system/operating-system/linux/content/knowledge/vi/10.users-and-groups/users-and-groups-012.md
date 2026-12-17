# Đối chiếu nhóm và UID giữa tài khoản cục bộ với danh tính LDAP hoặc Active Directory khi truy cập thư mục dùng chung

Một người có thể đăng nhập bằng tài khoản cục bộ trên máy Ubuntu, đồng thời có một danh tính trong LDAP hoặc Active Directory. Hai tài khoản có tên gần giống nhau vẫn có thể mang UID và nhóm hoàn toàn khác. Khi mở thư mục dùng chung, quyền truy cập phụ thuộc vào danh tính mà hệ thống thực sự sử dụng tại nơi kiểm tra quyền.

Bài học thuộc phần **Người dùng và nhóm**, tập trung vào chẩn đoán trên Ubuntu: tìm tài khoản qua NSS, đọc UID/GID số, đối chiếu nhóm của tiến trình và kiểm tra quyền của đường dẫn. Phần thực hành chỉ quan sát cấu hình cùng dữ liệu có sẵn; không yêu cầu triển khai LDAP, gia nhập miền hay đổi cơ chế ánh xạ danh tính.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tên tài khoản, UID/GID, thuộc tính POSIX và SID của Active Directory.
- So sánh bản ghi cục bộ với kết quả phân giải danh tính mà ứng dụng đang sử dụng.
- Phân biệt nhóm được tra cứu cho tài khoản với nhóm đang nằm trong một tiến trình đã chạy.
- Đọc chủ sở hữu số, quyền truy cập đường dẫn và ACL để giải thích một trường hợp bị từ chối.
- Xác định những thông tin cần đối chiếu thêm ở máy chủ khi thư mục được chia sẻ bằng NFS hoặc SMB.

## 1. Tên tài khoản là một lớp biểu diễn

### 1.1. Tên giống nhau chưa đủ xác nhận cùng danh tính

Ví dụ giả định trên một máy Ubuntu:

| Nguồn danh tính | Tên dùng để tra cứu | UID | GID chính | Nhóm bổ sung liên quan |
|---|---|---:|---:|---|
| Cục bộ | linh | 1001 | 1001 | Không có nhóm dự án |
| Danh bạ | linh@ad.example.com | 20400 | 20000 | 20010 |

Nếu shell hiện tại chạy bằng UID 1001, việc tra cứu được linh@ad.example.com với UID 20400 không biến shell đó thành UID 20400. Cũng không có quy tắc tự động gộp quyền chỉ vì hai tên cùng bắt đầu bằng linh.

Ngược lại, nếu hai bản ghi trên một hệ thống vô tình dùng cùng UID, lớp kiểm tra quyền tệp thông thường không có thêm nhãn “cục bộ” hay “LDAP” để tách hai danh tính đó. Vì vậy, trùng số ngoài chủ đích có thể gây cấp quyền nhầm, chứ không chỉ gây khó đọc tên.

Đối chiếu cần giữ cả hai chiều:

- **Tên sang số:** tên đang xét được phân giải thành UID và các GID nào?
- **Số sang tên:** UID/GID đang lưu trên đối tượng được máy hiện tại trình bày bằng tên nào?

Một lần tra ngược trả một tên không phải chứng minh rằng số đó duy nhất trong mọi nguồn danh tính của tổ chức.

### 1.2. Các thuật ngữ dễ nhầm

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| UID Linux | Số định danh người dùng mà môi trường Linux sử dụng |
| GID Linux | Số định danh nhóm; tài khoản có nhóm chính và có thể có nhóm bổ sung |
| uid trong LDAP | Có thể là thuộc tính tên đăng nhập theo schema; không tự đồng nghĩa với UID số |
| uidNumber, gidNumber | Các thuộc tính thường dùng để cung cấp định danh POSIX |
| SID trong Active Directory | Định danh bảo mật của đối tượng AD, không phải UID/GID Linux |
| Ánh xạ danh tính | Cách liên hệ danh tính trong danh bạ với định danh dùng trên Linux |
| NSS | Cơ chế chọn nguồn cung cấp thông tin tên và số cho nhiều ứng dụng Linux |
| Xác thực | Kiểm tra điều kiện chứng minh danh tính khi truy cập |
| Kiểm tra quyền | Quyết định danh tính đó được thực hiện thao tác nào trên tài nguyên |

Đăng nhập thành công không có nghĩa được ghi vào mọi thư mục. Ngược lại, getent tìm được bản ghi tài khoản chỉ chứng minh việc tra cứu đã trả dữ liệu; nó không xác nhận mật khẩu đúng hoặc một phiên đăng nhập sẽ được cho phép.

### 1.3. Xác định nơi thực sự kiểm tra quyền

Với thư mục trên hệ thống tệp cục bộ, Linux thường kiểm tra thông tin tiến trình với metadata của đối tượng. Với thư mục chia sẻ qua mạng, còn có máy chủ, giao thức và thông tin xác thực của kết nối.

Trước khi so sánh UID, hãy trả lời:

1. Thao tác thất bại là đi vào thư mục, liệt kê tên, đọc tệp hay tạo tệp mới?
2. Tiến trình nào thực hiện thao tác?
3. Đường dẫn là thư mục cục bộ, một mount NFS hay một mount SMB/CIFS?
4. Danh tính được kiểm tra ở phía nào?
5. Dữ liệu đang đọc là kết quả từ NSS, từ cache hay từ nguồn danh bạ được quản trị viên xác nhận?

Đặt đúng câu hỏi giúp tránh sửa quyền tệp cho một vấn đề thực ra nằm ở cách phân giải tài khoản.

## 2. Hiểu cơ chế cấp UID/GID trước khi so sánh

### 2.1. Tài khoản cục bộ và LDAP có thuộc tính POSIX

Tài khoản cục bộ thường được cung cấp qua nguồn files, với thông tin người dùng và nhóm trong các cơ sở dữ liệu cục bộ tương ứng. Một cấu hình LDAP có thể cung cấp UID/GID từ các thuộc tính POSIX của đối tượng.

Trong cả hai trường hợp, điều cần so sánh là con số thực tế mà từng máy đang sử dụng. Không giả định rằng tên nhóm duan trên hai máy luôn tương ứng cùng GID.

Nếu tổ chức dùng các thuộc tính POSIX làm nguồn chuẩn, cần đối chiếu bản ghi được quản trị và kết quả phân giải tại mỗi máy. Giá trị trong danh bạ chưa chắc là giá trị hiệu lực nếu máy có cấu hình ánh xạ, ghi đè hoặc dữ liệu cache khác.

### 2.2. Active Directory có nhiều cách cung cấp định danh Linux

Với SSSD AD provider, UID/GID có thể được ánh xạ từ SID. Một cấu hình khác có thể sử dụng các thuộc tính POSIX đã được quản trị trong AD. Tài liệu [sssd-ad(5)](https://manpages.debian.org/bookworm/sssd-ad/sssd-ad.5.en.html) mô tả hai hướng này.

Vì vậy, không lấy một uidNumber nhìn thấy trong AD rồi mặc định đó phải là kết quả id trên Ubuntu. Trước hết, cần xác nhận máy đang dùng mô hình nào.

Khi so sánh hai máy, ghi tối thiểu:

| Nội dung cần xác nhận | Vì sao cần |
|---|---|
| Miền và tên tài khoản đầy đủ | Tránh nhầm các tên ngắn trùng nhau |
| Thành phần tích hợp danh tính | SSSD, Winbind hoặc cơ chế khác có cách cấu hình riêng |
| Nguồn UID/GID | Thuộc tính POSIX hay ánh xạ từ SID |
| Phạm vi định danh và các ghi đè liên quan | Có thể ảnh hưởng số được trả về |
| Thời điểm và tình trạng nguồn/cache | Hai ảnh chụp có thể phản ánh trạng thái khác nhau |

Không có bảo đảm chung rằng SSSD và Winbind dùng cấu hình bất kỳ sẽ sinh cùng số cho một SID. Chính sách nhất quán phải được thiết kế và xác minh.

### 2.3. Phân biệt máy khách đăng nhập với máy chủ Samba

Một máy Ubuntu tích hợp AD để người dùng đăng nhập và một máy chủ Samba cung cấp SMB là hai vai trò cần xem riêng. Không sao chép cấu hình của vai trò này sang vai trò kia chỉ vì đều có AD.

Chẳng hạn, Winbind có backend idmap_ad đọc các thuộc tính POSIX; cấu hình phạm vi của backend có thể lọc các ID ngoài khoảng. Xem [idmap_ad](https://www.samba.org/samba/docs/current/man-html/idmap_ad.8.html).

Bài học không thay đổi backend, phạm vi hoặc thuộc tính danh bạ. Những thay đổi đó có thể làm số định danh được phân giải khác đi, trong khi dữ liệu tệp cũ vẫn giữ chủ sở hữu số trước đó. Đối chiếu trước khi sửa giúp tránh làm mất dấu nguyên nhân.

## 3. Tra cứu bản ghi cục bộ và bản ghi hiệu lực qua NSS

### 3.1. Chuẩn bị hai tên cần so sánh

Các lệnh minh họa dùng dữ liệu giả định. Thay bằng tên thật đã được phép kiểm tra:

~~~bash
local_user='linh'
directory_user='linh@ad.example.com'
~~~

Tên miền và cách viết tên phải theo cấu hình thực tế. Một hệ thống có thể yêu cầu tên đầy đủ dạng user@domain; hệ thống khác dùng quy ước khác. Hãy đặt biến trong dấu nháy khi truyền cho lệnh, đặc biệt với tên có dấu gạch chéo ngược hoặc khoảng trắng.

Tài liệu [Ubuntu về SSSD với AD](https://ubuntu.com/server/docs/how-to/sssd/with-active-directory/) minh họa việc tra cứu tài khoản bằng tên đầy đủ. Không đổi cấu hình tên chỉ để làm lệnh minh họa hoạt động.

### 3.2. Xem nguồn NSS liên quan

~~~bash
awk '/^(passwd|group|initgroups):/ { print }' /etc/nsswitch.conf
~~~

Ví dụ cấu hình giả định:

~~~text
passwd: files sss
group:  files sss
~~~

Trong ví dụ, files và sss là các nguồn tra cứu. Thứ tự và các điều kiện xử lý kết quả trong cấu hình NSS ảnh hưởng nguồn được sử dụng. Dữ liệu thực tế có thể có nguồn khác hoặc quy tắc trong dấu ngoặc vuông. Xem [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html).

Không sửa thứ tự NSS trong một lượt chẩn đoán. Một tên ngắn trùng giữa nguồn cục bộ và danh bạ cần được xác định rõ trước khi thay đổi.

### 3.3. Tra cứu có mục tiêu bằng getent

Trên Ubuntu dùng GNU libc:

~~~bash
getent -s files passwd "$local_user"
getent passwd "$local_user"
getent passwd "$directory_user"
~~~

-s files giới hạn truy vấn vào nguồn files; truy vấn không ép nguồn sử dụng cơ chế NSS đang cấu hình. Với cơ sở dữ liệu passwd, trường thứ ba là UID và trường thứ tư là GID chính. Xem [getent(1)](https://man7.org/linux/man-pages/man1/getent.1.html).

Ví dụ tự dựng:

~~~text
linh:x:1001:1001:Linh local:/home/linh:/bin/bash
linh@ad.example.com:*:20400:20000:Linh directory:/home/linh@ad.example.com:/bin/bash
~~~

Không suy ra nguồn chỉ từ ký hiệu x hay * ở trường mật khẩu. Để xác định bản ghi cục bộ, sử dụng truy vấn nguồn files và đối chiếu cấu hình, thay vì đoán từ hình thức của dòng.

Có thể kiểm tra chiều số sang tên:

~~~bash
getent passwd 20400
getent group 20010
getent -s files passwd 20400
getent -s files group 20010
~~~

Nếu truy vấn không trả dữ liệu, giữ lại thông báo và mã thoát khi cần. “Không phân giải được tại máy này, thời điểm này” khác với “đối tượng chắc chắn không tồn tại trong AD”.

Không dùng getent passwd không có khóa rồi coi danh sách ấy là toàn bộ danh bạ. Một cấu hình SSSD có thể không cho liệt kê toàn miền dù truy vấn một tên cụ thể vẫn hoạt động; tùy chọn enumerate được mô tả trong [sssd.conf(5)](https://manpages.debian.org/bookworm/sssd-common/sssd.conf.5.en.html).

## 4. So sánh nhóm của tài khoản với nhóm của tiến trình

### 4.1. id có và không có đối số trả lời hai câu hỏi khác nhau

Trong shell đang gặp lỗi, chạy:

~~~bash
id
id -u
id -g
id -G
~~~

Để tra cứu một tài khoản theo tên:

~~~bash
id "$local_user"
id "$directory_user"
id -G "$directory_user"
~~~

Khi không chỉ định người dùng, id báo thông tin của tiến trình hiện tại. Khi có tên, nó tra thông tin tài khoản tương ứng. -u lấy UID, -g lấy GID chính theo ngữ cảnh lệnh, -G lấy các GID. Xem [id(1)](https://man7.org/linux/man-pages/man1/id.1.html).

Ví dụ giả định:

~~~text
# Trong shell đang bị từ chối:
uid=1001(linh) gid=1001(linh) groups=1001(linh)

# Khi tra cứu tài khoản danh bạ:
uid=20400(linh@ad.example.com) gid=20000(nhanvien)
groups=20000(nhanvien),20010(duan)
~~~

Kết quả thứ hai không mô tả quyền của shell thứ nhất. Nếu ứng dụng thất bại là một dịch vụ, còn cần xác định UID/GID và nhóm thực tế của tiến trình dịch vụ. Chạy id trong terminal quản trị không thay thế bước ấy.

Khi báo cáo, giữ các con số. Tên nhóm hữu ích để đọc, nhưng danh sách tên có khoảng trắng không nên được tách bằng khoảng trắng để tự động so sánh.

### 4.2. Thành viên nhóm không chỉ nằm trong dòng getent group

Có thể truy vấn nhóm liên quan và danh sách nhóm của tài khoản:

~~~bash
getent group 20010
getent initgroups "$directory_user"
~~~

getent initgroups hỗ trợ truy vấn theo tài khoản trên GNU libc. Tuy nhiên, kết quả tra cứu vẫn phụ thuộc NSS và dữ liệu được nguồn cung cấp.

Không thấy tên tài khoản ở cuối dòng getent group chưa đủ phủ định tư cách thành viên. Nhóm chính không cần được liệt kê như thành viên bổ sung; cách xử lý nhóm lồng nhau và cấu hình trả danh sách thành viên cũng có thể ảnh hưởng đầu ra. SSSD có tùy chọn ignore_group_members cho truy vấn nhóm, được mô tả trong [sssd.conf(5)](https://manpages.debian.org/bookworm/sssd-common/sssd.conf.5.en.html).

Trong chẩn đoán quyền của một người dùng, ưu tiên đối chiếu các GID được trả về cho người dùng và các GID nằm trong tiến trình thực hiện thao tác. Danh sách thành viên được lấy trực tiếp từ danh bạ là dữ kiện bổ sung, cần hiểu theo schema và chính sách của hệ thống.

### 4.3. Thay đổi nhóm không tự cập nhật mọi tiến trình cũ

Ví dụ, quản trị viên vừa thêm linh vào nhóm dự án:

- Danh bạ có thể đã cập nhật.
- Cache của máy khách có thể chưa cập nhật.
- Một truy vấn id theo tên có thể đã thấy nhóm mới.
- Shell hoặc dịch vụ được khởi tạo trước đó có thể vẫn giữ tập nhóm cũ.

Đó là các lớp trạng thái riêng. Tài liệu Ubuntu về SSSD đã dẫn cũng lưu ý độ trễ do cache sau thay đổi thành viên nhóm.

Cách đối chiếu là ghi thời điểm thay đổi, so sánh tra cứu tài khoản với tiến trình hiện hành, rồi kiểm chứng trong phiên mới hoặc vòng đời dịch vụ theo quy trình vận hành đã được cho phép. Không xóa cache, khởi động lại dịch vụ xác thực hay đổi nhóm trong bài thực hành chỉ để đồng bộ đầu ra.

Ngay cả một phiên mới cũng cần dữ liệu phân giải đúng; “đăng xuất rồi đăng nhập lại” không thay thế việc xác minh nguồn và cache.

## 5. Đọc quyền của đúng đường dẫn bằng định danh số

### 5.1. Xác định hệ thống tệp trước

Chọn đường dẫn thư mục đã tồn tại và được phép kiểm tra:

~~~bash
shared_dir='/srv/nhom-duan'
findmnt -T "$shared_dir" -o TARGET,SOURCE,FSTYPE
~~~

Kết quả giúp phân loại đường dẫn thuộc hệ thống tệp cục bộ, NFS, CIFS hay loại khác. Đường dẫn minh họa không bắt buộc phải tồn tại trên máy của bạn; hãy thay bằng đường dẫn được giao thực hành.

Không công khai toàn bộ tùy chọn mount hoặc tệp cấu hình kết nối. Chúng có thể chứa thông tin nội bộ. Để phân tích sâu, ghi những thuộc tính liên quan như loại hệ thống tệp và chế độ xác thực đã được quản trị viên xác nhận.

Nếu đây là một mount mạng, kết quả metadata nhìn ở máy khách phải được diễn giải theo giao thức; chưa được xem nó như toàn bộ quyết định quyền của máy chủ.

### 5.2. Đọc chủ sở hữu và mode

~~~bash
ls -ldn -- "$shared_dir"
stat -Lc 'type=%F uid=%u gid=%g mode=%a path=%n' -- "$shared_dir"
~~~

Ví dụ giả định:

~~~text
type=directory uid=0 gid=20010 mode=2770 path=/srv/nhom-duan
~~~

Các số cần giữ lại là UID chủ sở hữu 0, GID nhóm 20010 và mode 2770. Tên được ls thông thường hiển thị là kết quả phân giải tại máy đang chạy lệnh, không phải nhãn nguồn danh tính được lưu kèm trong đối tượng.

stat -L xem đối tượng đích nếu đường dẫn là liên kết tượng trưng. ls -ldn có thể hiển thị chính liên kết. Nếu hai lệnh dường như mô tả hai loại đối tượng, kiểm tra đường dẫn thay vì vội kết luận metadata không nhất quán.

Với thư mục 2770 trong ví dụ:

| Thành phần | Cách đọc |
|---|---|
| 2 ở đầu | Bit setgid của thư mục |
| 7 của owner | Chủ sở hữu có rwx |
| 7 của group | Nhóm có rwx khi không có ACL mở rộng làm thay đổi cách đọc |
| 0 của other | Các danh tính còn lại không có quyền theo lớp này |
| GID 20010 | Số nhóm cần đối chiếu với nhóm của tiến trình |

Setgid giúp định hướng nhóm kế thừa cho đối tượng mới theo cơ chế hệ thống tệp. Nó không thêm người dùng vào nhóm và không tự cấp quyền ghi cho người chưa có quyền.

### 5.3. Kiểm tra các thành phần cha của đường dẫn

~~~bash
namei -l -- "$shared_dir"
~~~

namei theo đường dẫn và giúp nhìn từng thành phần, bao gồm liên kết tượng trưng. Xem [namei(1)](https://man7.org/linux/man-pages/man1/namei.1.html).

Một người có quyền phù hợp trên thư mục cuối nhưng thiếu quyền tìm kiếm x trên thư mục cha vẫn có thể bị chặn. Khi cần phân tích nhóm của một thư mục cha, đọc riêng metadata số của chính thư mục đó; tên do namei hiển thị chưa thay thế phép so sánh GID.

Cần phân biệt thao tác:

- Đi qua một thư mục cần quyền tìm kiếm x theo cơ chế quyền áp dụng.
- Liệt kê tên trong thư mục liên quan đến quyền r.
- Tạo một tên mới trong thư mục thường cần w và x trên thư mục đó.
- Ghi nội dung tệp đã có còn cần xét quyền của tệp, không chỉ thư mục chứa.

Phân tích dưới đây giả định tiến trình thông thường, không có đặc quyền vượt kiểm tra quyền, mount cho phép thao tác và không có lớp chính sách khác chặn. Khi giả định không đúng, phải bổ sung lớp kiểm tra tương ứng.

### 5.4. Đọc ACL theo số và quyền hiệu lực

Nếu có getfacl và hệ thống tệp cung cấp loại ACL tương ứng:

~~~bash
getfacl -n -- "$shared_dir"
~~~

-n giữ UID/GID ở dạng số. Công cụ có thể hiển thị access ACL và default ACL; xem [getfacl(1)](https://man7.org/linux/man-pages/man1/getfacl.1.html).

ACL POSIX có thể cấp quyền cho người dùng hoặc nhóm được chỉ định. Mask giới hạn quyền hiệu lực của các mục thuộc lớp nhóm, bao gồm mục người dùng được chỉ định; default ACL liên quan quyền khởi tạo của đối tượng mới. Xem [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html).

Ví dụ tự dựng cho một thư mục không thuộc sở hữu của người dùng đang xét:

~~~text
user::rwx
group::---
group:20010:rwx
mask::r-x
other::---
~~~

Một tiến trình thuộc nhóm 20010 không nhận được quyền w từ mục này: rwx bị giới hạn bởi mask r-x, còn r-x. Chỉ nhìn chữ rwx ở dòng nhóm rồi kết luận tạo tệp được là sai.

Nếu có default:group:20010:rwx, dòng đó cũng không tự bổ sung quyền truy cập hiện tại vào thư mục. Phải xem access ACL của thư mục đang được mở.

Với ACL mở rộng, các bit group trong mode có thể phản ánh mask, không đơn giản là quyền của mục group::. Không áp dụng cách đọc “ba nhóm bit là toàn bộ quyền” mà bỏ qua ACL.

ACL POSIX, ACL NFSv4 và ACL ở máy chủ SMB không phải các định dạng có thể thay thế tùy ý. Nếu công cụ không hiển thị đầy đủ mô hình quyền của nguồn chia sẻ, cần dữ kiện từ máy chủ và công cụ thích hợp.

## 6. Một phép đối chiếu hoàn chỉnh trên thư mục cục bộ

Giả sử:

- Đường dẫn là thư mục cục bộ, không phải mount mạng.
- Các thư mục cha cho phép đi qua.
- Thư mục cuối thuộc UID 0, GID 20010, mode 2770.
- Không có ACL mở rộng; không có lớp chính sách khác ngăn thao tác.
- Hai tiến trình đều không có đặc quyền vượt kiểm tra quyền.

Kết quả:

| Tiến trình | UID | Tập GID có liên quan | Tạo tệp mới trong thư mục? | Giải thích |
|---|---:|---|---|---|
| Shell cục bộ linh | 1001 | 1001 | Không | Không khớp owner hoặc nhóm; other là --- |
| Shell danh bạ linh@ad.example.com | 20400 | 20000, 20010 | Có theo quyền đã cho | Khớp GID 20010, có w và x |

UID 20400 không cần bằng UID chủ sở hữu 0 trong trường hợp này. Quyền đến từ nhóm. Đây là lý do một yêu cầu chung chung như “hãy làm cho UID giống nhau” có thể nhắm sai nguyên nhân.

Cũng không cần đổi tên nhóm cục bộ cho giống tên nhóm AD. Điều cần xác định là chính sách mong muốn có cấp nhóm GID 20010 cho đúng danh tính và tiến trình đang sử dụng hay không.

## 7. Khi thư mục dùng chung nằm trên NFS

### 7.1. Kiểm tra UID/GID trong bối cảnh chế độ xác thực

Với NFS dùng AUTH_SYS, thông tin UID/GID số từ máy khách là thành phần quan trọng trong yêu cầu. Vì vậy, khác biệt số giữa các máy có thể làm thay đổi kết quả dù tên hiển thị giống nhau. Cơ chế này được mô tả trong [nfs(5)](https://man7.org/linux/man-pages/man5/nfs.5.html).

Cần đối chiếu:

1. UID/GID của tiến trình ở máy khách.
2. Metadata và ACL của đối tượng ở máy chủ.
3. Danh tính cùng các nhóm thực sự được máy chủ dùng khi kiểm tra.
4. Chính sách export và chế độ xác thực đã xác nhận.

Không giả định mọi nhóm mà id -G liệt kê đều được xử lý nguyên vẹn theo cùng cách ở mọi cấu hình NFS. Cần xem cả giới hạn và cách xử lý nhóm của hệ thống đang triển khai.

### 7.2. Squash và ánh xạ ở máy chủ

Máy chủ NFS có thể ánh xạ một số yêu cầu sang danh tính ẩn danh. root_squash và all_squash là ví dụ về chính sách ảnh hưởng danh tính được kiểm tra, được giải thích trong [exports(5)](https://man7.org/linux/man-pages/man5/exports.5.html).

Do đó, dùng sudo ở máy khách không phải phép kiểm tra thay thế cho quyền của người dùng. Kết quả với root có thể khác vì chính sách export; nó không tự chỉ ra nhóm nào đang thiếu.

Trong bài này, không tắt squash, đổi export hoặc remount. Hãy ghi chính sách đã được xác nhận vào báo cáo.

### 7.3. Không gộp mọi NFSv4 vào cùng một quy tắc tên hoặc số

NFSv4 có cơ chế biểu diễn và ánh xạ thông tin chủ sở hữu; môi trường dùng Kerberos còn có danh tính xác thực cần được máy chủ xử lý. Vì vậy:

- Hai số nhìn thấy khác nhau ở máy khách chưa đủ tự giải thích mọi lỗi NFSv4.
- Tên chủ sở hữu hiện thành nobody hoặc một giá trị chưa phân giải cần được đối chiếu thêm.
- Có ticket Kerberos chưa đồng nghĩa được cấp quyền trên mọi đối tượng.
- Cần phân biệt ánh xạ metadata để hiển thị với danh tính dùng để quyết định thao tác.

Không kết luận chung rằng “NFSv4 chỉ cần tên giống nhau” hoặc “mọi NFS bắt buộc cùng UID trong mọi cấu hình”. Hãy nêu rõ phiên bản, chế độ xác thực và nơi đã thu dữ liệu.

## 8. Khi thư mục dùng chung nằm trên SMB/CIFS

Trên một mount CIFS, UID/GID nhìn từ Linux có thể chịu ảnh hưởng của tùy chọn mount và thông tin máy chủ cung cấp. Đặc biệt, uid= hoặc gid= có thể dùng để trình bày chủ sở hữu khi máy chủ không cung cấp thông tin đó. Đây không tự xác nhận danh tính AD được máy chủ sử dụng. Xem [mount.cifs(8)](https://man7.org/linux/man-pages/man8/mount.cifs.8.html).

Cần phân biệt hai phía:

| Phía máy khách Linux | Phía máy chủ SMB |
|---|---|
| UID/GID của tiến trình | Danh tính đã xác thực cho kết nối |
| Chủ sở hữu/mode được mount trình bày | Quyền chia sẻ và ACL trên tài nguyên |
| Kiểm tra quyền tại máy khách nếu áp dụng | Kiểm tra quyền do máy chủ thực hiện |
| Có thể dùng kết nối chung hoặc cơ chế nhiều người dùng theo cấu hình | Áp dụng quyền theo ngữ cảnh kết nối thực tế |

Ví dụ, id của linh@ad.example.com hiển thị đúng nhóm, nhưng mount đang sử dụng kết nối của một tài khoản dịch vụ. Việc thêm nhóm cho linh chưa chắc thay đổi quyền mà máy chủ áp dụng cho kết nối ấy.

Đổi uid= không phải thao tác cấp tư cách thành viên nhóm AD. Bỏ kiểm tra quyền ở máy khách bằng noperm cũng không bỏ được kiểm tra quyền phía máy chủ; không dùng tùy chọn đó như một cách sửa chung cho Permission denied.

Nếu cần dữ liệu từ quản trị viên máy chủ, yêu cầu danh tính kết nối và quyền liên quan đến đường dẫn, không yêu cầu họ gửi mật khẩu hoặc tệp credentials. Phạm vi thu thập chỉ cần đủ để xác định lớp đang từ chối.

## 9. Trình tự chẩn đoán và hướng xử lý

### 9.1. Thu thập bằng chứng theo từng lớp

| Thứ tự | Điều cần xác nhận | Bằng chứng điển hình |
|---:|---|---|
| 1 | Thao tác và đường dẫn chính xác | Mở thư mục, đọc tệp hay tạo mới; thời điểm lỗi |
| 2 | Danh tính tiến trình gặp lỗi | UID, GID chính, nhóm bổ sung của chính tiến trình |
| 3 | Danh tính được tra cứu | getent có khóa, id theo tên đầy đủ |
| 4 | Có trùng với bản ghi cục bộ không | getent -s files theo tên và theo số liên quan |
| 5 | Loại hệ thống tệp | findmnt cho đúng đường dẫn |
| 6 | Quyền của đường dẫn | Metadata số, thư mục cha, access ACL |
| 7 | Lớp máy chủ nếu là chia sẻ mạng | Danh tính kết nối, mapping, export hoặc ACL máy chủ |
| 8 | Tính mới của dữ liệu | Thời điểm đổi nhóm, cache và vòng đời tiến trình |

Không cần lặp tất cả các bước nếu bằng chứng đã xác định được một nguyên nhân cụ thể. Nhưng trước khi kết luận, phải bảo đảm nguyên nhân đó giải thích đúng thao tác bị từ chối.

Ví dụ: thiếu nhóm ở shell cũ có thể giải thích không tạo được tệp trong thư mục cục bộ chỉ cho nhóm ghi. Nó chưa tự giải thích vì sao một ứng dụng dùng tài khoản dịch vụ khác cũng bị lỗi trên SMB.

### 9.2. Đề xuất thay đổi sau khi xác định lớp lỗi

Các hướng xử lý phải bám chính sách định danh đã được thống nhất:

- Nếu đang dùng nhầm tài khoản cục bộ, sử dụng đúng đường đăng nhập của danh tính được cấp quyền.
- Nếu tiến trình giữ tập nhóm cũ, xác minh kết quả phân giải trước, rồi cập nhật vòng đời phiên hoặc dịch vụ theo quy trình phù hợp.
- Nếu các máy trả UID/GID không thống nhất với thiết kế, phối hợp người quản trị danh bạ và máy chủ tệp để xác định nguồn số chuẩn.
- Nếu ACL hoặc quyền thư mục không thể hiện chính sách mong muốn, điều chỉnh đúng đối tượng và đúng quyền cần thiết sau khi đã đối chiếu danh tính.
- Nếu SMB dùng ngữ cảnh kết nối khác dự đoán, xử lý danh tính kết nối và quyền máy chủ tương ứng.

Không dùng đổi UID, chown đệ quy, thêm nhóm hoặc chmod 777 làm bước thử đầu tiên. Những thao tác đó có thể thay đổi dữ kiện mà vẫn không sửa lớp xác thực hoặc ánh xạ đang gây lỗi.

Khi cần đổi chính sách UID/GID, phải tính cả dữ liệu đã có, ACL chứa số định danh, máy khách khác và phương án khôi phục. “Đổi một số cho khớp trên một máy” chưa phải kế hoạch di chuyển danh tính hoàn chỉnh.

## 10. Thực hành chỉ đọc trên môi trường có sẵn

### 10.1. Chuẩn bị

Cần một máy Ubuntu bạn được phép kiểm tra, một thư mục có sẵn và một tài khoản cục bộ. Nếu môi trường đã có LDAP hoặc AD, chọn thêm một danh tính danh bạ được phép tra cứu.

Nếu máy chưa tích hợp danh bạ, không cài gói hoặc gia nhập miền để làm bài này. Thực hiện các phần cục bộ, ghi “chưa có nguồn danh bạ trong môi trường”, rồi làm các tình huống ở mục 11.

Không dùng tài khoản root để đánh giá quyền truy cập thông thường của một người dùng. Nếu phải đọc một số metadata bằng quyền quản trị, ghi rõ dữ liệu nào được thu với quyền đó và không coi kết quả truy cập của root là kết quả của người dùng đang xét.

### 10.2. Bước 1 — Ghi ngữ cảnh

~~~bash
hostname
date -u '+%Y-%m-%d %H:%M:%S UTC'
command -v getent id findmnt stat namei getfacl
id
~~~

Ghi tài khoản đang dùng, thời điểm và công cụ tìm được. Không có getfacl là một giới hạn của công cụ hiện có, không chứng minh thư mục không có ACL.

Xác định thao tác cần phân tích, chẳng hạn “tạo tệp mới trong thư mục đã được cấp cho nhóm dự án”. Bài thực hành không yêu cầu thực sự ghi hay xóa một tệp trong thư mục dùng chung.

### 10.3. Bước 2 — So sánh bản ghi người dùng

Đặt các biến theo tên thực tế, rồi dùng các lệnh ở mục 3 và 4 để ghi bảng:

| Trường | Tài khoản cục bộ | Danh tính danh bạ |
|---|---|---|
| Tên tra cứu đầy đủ | Điền từ môi trường | Điền từ môi trường hoặc ghi chưa có |
| Kết quả từ nguồn files | Bản ghi hoặc không thấy | Bản ghi hoặc không thấy |
| UID qua NSS | Số đã đọc | Số đã đọc |
| GID chính qua NSS | Số đã đọc | Số đã đọc |
| Nhóm bổ sung liên quan | Các GID | Các GID |
| Nguồn/cơ chế đã xác nhận | files hoặc dữ kiện khác | SSSD, Winbind hoặc chưa xác định |

Không điền “LDAP” chỉ vì UID lớn. Miền giá trị UID là một chi tiết thiết kế, không phải cách chứng minh nguồn danh tính.

Nếu một truy vấn thất bại, ghi lỗi hoặc trạng thái không tìm thấy. Không sửa tên tài khoản hay tự tạo bản ghi để hoàn thành bảng.

### 10.4. Bước 3 — So sánh với tiến trình hiện tại

Chạy id không đối số trong chính shell đang xét. Đối chiếu UID và các GID với hàng tương ứng trong bảng.

Trả lời:

1. Shell đang dùng UID cục bộ hay UID của danh tính danh bạ?
2. GID của nhóm được cấp quyền có nằm trong tập nhóm của shell không?
3. Tra cứu theo tên và nhóm của shell có khác nhau không?
4. Nếu ứng dụng khác gặp lỗi, bạn đã có thông tin tiến trình của ứng dụng đó chưa?

Không dùng id của shell hiện tại để kết luận chắc chắn về một dịch vụ chưa được kiểm tra.

### 10.5. Bước 4 — Thu metadata của thư mục

Dùng findmnt, stat, namei và getfacl theo mục 5 khi công cụ khả dụng. Ghi:

~~~text
Đường dẫn và đối tượng đích:
Loại hệ thống tệp:
UID/GID trên đối tượng theo góc nhìn đang đọc:
Mode:
Các thư mục cha liên quan:
Access ACL và mask nếu đọc được:
Danh tính ở máy chủ nếu là chia sẻ mạng:
Những thông tin chưa có:
~~~

Nếu không đọc được một thư mục cha, chính lỗi đó là dữ kiện. Không đổi quyền thư mục cha để tiếp tục bài.

Với chia sẻ mạng, có thể hoàn thành bảng ở mức máy khách và ghi rõ phần cần quản trị viên máy chủ cung cấp. Không suy ra quyền phía máy chủ từ một màn hình ls.

### 10.6. Bước 5 — Viết nhận xét

Bài làm đạt yêu cầu khi có kết luận giới hạn theo bằng chứng. Ví dụ:

> Shell hiện tại chạy bằng UID cục bộ 1001 và không có GID 20010. Thư mục cục bộ được quan sát thuộc nhóm 20010; access ACL không cấp thêm quyền cho UID 1001. Theo dữ kiện đã thu về đường dẫn và thao tác cần thực hiện, tư cách nhóm của shell không khớp nhóm dự kiến được cấp quyền. Kết quả tra cứu cho danh tính danh bạ UID 20400 là dữ kiện riêng, không phải quyền hiện tại của shell này.

Chỉ dùng câu mẫu khi số liệu và các điều kiện đúng với máy của bạn. Nếu còn thiếu loại mount, ACL hoặc dữ liệu phía máy chủ, nêu phần chưa xác định thay vì điền bằng giả định.

## 11. Bài tập tình huống

Ba ca dưới đây do bài học tự dựng và độc lập với nhau. Tất cả là dữ liệu giả định, không phải chỉ dẫn kết nối vào hệ thống thật. Không cộng dồn UID/GID hay kết quả giữa các ca.

### Ca A — Cùng tên gần giống, khác danh tính

Trên một máy Ubuntu, tại thời điểm thu thập:

| Bản ghi | UID | GID chính | Nhóm bổ sung |
|---|---:|---:|---|
| Cục bộ linh | 1001 | 1001 | Không có |
| Danh bạ linh@ad.example.com | 20400 | 20000 | 20010 |

Shell đang gặp lỗi có UID 1001 và chỉ có GID 1001.

Thư mục cục bộ /srv/duan-a thuộc UID 0, GID 20010, mode 2770. Không có ACL mở rộng. Các thư mục cha cho phép đi qua, hệ thống tệp cho phép ghi và không có lớp chính sách khác chặn. Các tiến trình được xét không có đặc quyền.

Yêu cầu:

1. Shell hiện tại có được tạo tệp mới trong thư mục theo các điều kiện đã cho không?
2. Nếu một shell của danh tính danh bạ thực sự chạy với UID 20400 và các GID 20000, 20010, kết quả quyền khác thế nào?
3. Có cần làm UID của người dùng bằng UID chủ sở hữu thư mục trong ca này không?
4. Việc getent tìm được danh tính danh bạ có tự đổi quyền của shell hiện tại không?

### Ca B — Tên nhóm giống nhau trên hai máy NFS

Máy khách A và B truy cập cùng thư mục trên máy chủ bằng NFSv3 với sec=sys. Dữ kiện đã được xác nhận:

- Thư mục trên máy chủ thuộc UID 0, GID 20010, mode 2770.
- Không có ACL mở rộng hoặc lớp chính sách khác chặn; các đường dẫn cần thiết truy cập được.
- Export cho phép ghi; không có phép squash hoặc xử lý khác làm đổi các UID/GID trong ca.
- Máy chủ thực sự dùng đúng tập định danh số trong bảng dưới đây khi kiểm tra.
- Các tiến trình không có đặc quyền.

| Máy khách | UID tiến trình | GID chính | GID bổ sung | Tên nhóm bổ sung mà máy khách hiển thị |
|---|---:|---:|---:|---|
| A | 20400 | 20000 | 20010 | duan |
| B | 20400 | 20000 | 30010 | duan |

Yêu cầu:

1. Máy khách nào có quyền tạo tệp mới theo dữ kiện?
2. Vì sao tên duan trên cả hai máy chưa đủ?
3. Đổi riêng tên hiển thị nhóm 30010 thành một tên khác có sửa được phép so sánh quyền không?
4. Cần chuyển dữ kiện nào cho nhóm quản trị trước khi đề xuất sửa mapping?

### Ca C — Thành viên đúng nhóm nhưng mask hạn chế

Một tiến trình trên hệ thống tệp cục bộ có UID 20400 và các GID 20000, 20010.

Thư mục thuộc UID 0, GID 20000, có setgid và access ACL:

~~~text
user::rwx
group::---
group:20010:rwx
mask::r-x
other::---
~~~

Không có mục người dùng được chỉ định. Các thư mục cha cho phép đi qua; không có lớp ngăn chặn khác; tiến trình không có đặc quyền. Mode tương ứng của thư mục là 2750.

Yêu cầu:

1. Mục group:20010:rwx mang lại quyền hiệu lực nào trong ca này?
2. Tiến trình có thể tạo tệp mới trong thư mục theo ACL đã cho không?
3. Vì sao mode không phải 2770 dù một dòng nhóm ghi rwx?
4. Nếu chỉ thêm default ACL cho nhóm 20010 mà giữ nguyên access ACL trên, quyền tạo tên mới trong thư mục hiện tại có tự thay đổi không?

## 12. Hướng dẫn tự đối chiếu

Hãy làm bài trước khi đọc phần này.

### 12.1. Đáp án ca A

**Câu 1:** Không. UID 1001 không phải chủ sở hữu 0 và tiến trình không có GID 20010. Với dữ kiện không có ACL bổ sung, lớp other là --- nên không có w và x cần cho thao tác tạo tên mới.

**Câu 2:** Shell danh bạ có GID 20010 nên được nhóm cấp rwx. Theo toàn bộ điều kiện của ca, nó có quyền tạo tệp mới.

**Câu 3:** Không cần. UID 20400 khác UID 0 vẫn truy cập được nhờ nhóm. Đổi UID để thành chủ sở hữu sẽ không phải lời giải đúng cho chính sách nhóm của tình huống.

**Câu 4:** Không. Kết quả tra cứu danh bạ mô tả tài khoản được hỏi; nó không thay đổi danh tính hoặc nhóm của tiến trình đã chạy.

### 12.2. Đáp án ca B

**Câu 1:** A có quyền theo nhóm 20010; B không có quyền tạo mới theo các điều kiện đã cho. UID của cả hai không khớp owner, nên khác biệt quan trọng ở đây là GID nhóm.

**Câu 2:** Tên duan là lớp phân giải tại từng máy. Máy chủ đang dùng số: 20010 ở A khớp nhóm thư mục, còn 30010 ở B không khớp.

**Câu 3:** Không. Đổi tên hiển thị mà không đổi tập định danh được máy chủ kiểm tra vẫn giữ nguyên phép so sánh số.

**Câu 4:** Cần cung cấp tên đầy đủ của danh tính, UID/GID được mỗi máy phân giải, nhóm thực tế của tiến trình, số chủ sở hữu trên máy chủ, cơ chế ánh xạ và chế độ xác thực/export đã xác nhận. Kết luận nên chỉ ra sự lệch 20010/30010; chưa tự chọn máy nào phải đổi số nếu chưa biết chính sách chuẩn.

Đáp án này dựa trên các giả định cụ thể về NFSv3 sec=sys của đề. Không sao chép nguyên kết luận sang một môi trường Kerberos hoặc SMB mà chưa xác nhận danh tính phía máy chủ.

### 12.3. Đáp án ca C

**Câu 1:** Quyền hiệu lực của mục nhóm 20010 là r-x: giao của rwx với mask r-x.

**Câu 2:** Không. Tiến trình có quyền đi qua và đọc theo dữ kiện nhưng thiếu w để tạo tên mới trong thư mục.

**Câu 3:** Khi có mask trong ACL POSIX, các bit group trong mode biểu diễn mask. Mask r-x tương ứng 5; cùng owner 7, other 0 và setgid cho mode 2750.

**Câu 4:** Không. Default ACL phục vụ việc khởi tạo quyền của đối tượng mới, không sửa access ACL đang quyết định quyền truy cập vào thư mục này.

### 12.4. Tự kiểm tra bài thực hành

Một bài quan sát đầy đủ không bắt buộc phải có LDAP/AD hoạt động trên máy cá nhân. Điều cần đạt là:

- Ghi rõ nguồn nào có thật trong môi trường.
- Giữ được UID/GID số cùng ngữ cảnh của chúng.
- Không nhầm thông tin tra cứu tài khoản với nhóm của tiến trình.
- Đọc đúng đối tượng, thư mục cha và ACL trong phạm vi có quyền xem.
- Tách quyền máy khách khỏi danh tính và quyền máy chủ khi có giao thức mạng.
- Phân biệt dữ kiện đã xác nhận với điều còn cần kiểm tra.

## 13. Mẫu báo cáo chẩn đoán

~~~text
Máy khách, thời điểm và múi giờ:
Thao tác bị từ chối, đường dẫn:
Tiến trình/phiên thực hiện:
UID, GID chính và nhóm thực tế:
Tên tài khoản cục bộ và tên danh bạ đầy đủ:
Kết quả files và kết quả NSS:
Cơ chế cung cấp UID/GID đã xác nhận:
Loại hệ thống tệp/giao thức:
UID/GID của đối tượng tại nơi đang quan sát:
Quyền đường dẫn và access ACL:
Danh tính/nhóm được máy chủ sử dụng, nếu có:
Điểm khác biệt tìm thấy:
Kết luận trong phạm vi dữ liệu:
Thông tin còn thiếu:
Đề xuất bước kiểm chứng hoặc xử lý:
~~~

Không đưa mật khẩu, keytab, tệp credentials hay toàn bộ cấu hình xác thực vào báo cáo. Có thể thay tên nội bộ bằng ký hiệu nhất quán, nhưng giữ nguyên quan hệ giữa các UID/GID và các đối tượng để người đọc kiểm tra được kết luận.
