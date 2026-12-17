# Quản lý nhóm chính, nhóm bổ sung và quyền truy cập dùng chung

Thêm một người vào nhóm dự án chưa đủ để họ sửa được tài liệu dùng chung. Cơ sở dữ liệu phải chứa quan hệ thành viên đúng, tiến trình của người đó phải mang nhóm phù hợp, và thư mục/tệp phải cấp quyền cần thiết. Nếu một trong ba lớp không khớp, hệ thống vẫn có thể trả Permission denied dù tên người dùng đã xuất hiện trong danh sách nhóm.

Bài thuộc chương Người dùng và nhóm, thực hành trên **Ubuntu**. Người học sẽ phân biệt nhóm chính với nhóm bổ sung, dùng công cụ quản lý membership và thiết kế thư mục hợp tác bằng group ownership, setgid, umask cùng default ACL khi cần. Phần quan sát ban đầu chỉ đọc; lab thay đổi tài khoản/quyền được giới hạn cho **máy ảo Ubuntu dùng riêng cho thực hành**, với các tên mới không trùng dữ liệu đang dùng.

## 1. Nhóm của tài khoản, nhóm của tiến trình và nhóm của tệp

Ba thông tin thường bị gọi chung là “group”:

| Lớp | Ví dụ | Câu hỏi được trả lời |
| --- | --- | --- |
| Cơ sở dữ liệu định danh | labshare_a thuộc nhóm bổ sung labshare | Một phiên được khởi tạo mới nên nhận membership nào? |
| Credentials của tiến trình | Một shell có GID chính và các supplementary GID | Tiến trình đang yêu cầu truy cập với những ID nào? |
| Metadata đối tượng | Tệp có owning group labshare và quyền g+rw | Quyền của nhóm sở hữu đối tượng cho phép việc gì? |

Một tệp có một owning group theo mô hình quyền cơ bản, nhưng nhiều người dùng có thể cùng thuộc nhóm đó. Primary group không phải “nhóm duy nhất được xét”: các nhóm bổ sung của tiến trình cũng có thể cho nó khớp owning group của tệp.

Ví dụ:

```text
Tiến trình của Alice: primary=alice, supplementary=labshare
Tệp team.txt:         owner=bob, group=labshare, mode=0660
```

Theo quyền Unix cơ bản và khi không có điều kiện khác chặn, Alice có thể đọc/ghi tệp bằng quyền nhóm dù labshare không phải nhóm chính của cô ấy. Nếu đường dẫn cha không cho đi qua, quyền 0660 của riêng tệp vẫn chưa đủ.

ACL, AppArmor, mount read-only, thuộc tính immutable hoặc quyền của ứng dụng có thể bổ sung điều kiện. Bài bắt đầu từ filesystem cục bộ với quyền Unix thông thường, rồi thêm ACL có chủ đích; không coi một nhóm là cơ chế vượt qua mọi lớp kiểm soát khác.

## 2. Nhóm chính và nhóm bổ sung khác nhau ở đâu?

Một tài khoản có một GID nhóm chính trong bản ghi passwd. Nhóm bổ sung được phân giải qua cơ sở dữ liệu group/NSS và cơ chế khởi tạo nhóm của phiên.

| Đặc điểm | Nhóm chính | Nhóm bổ sung |
| --- | --- | --- |
| Số lượng trong bản ghi tài khoản | Một GID chính | Có thể nhiều nhóm |
| Nơi thấy trong dữ liệu local | Trường GID của `/etc/passwd` | Danh sách thành viên và thông tin nhóm liên quan |
| Cách sửa bằng usermod | `-g` | `-aG` để thêm, hoặc `-G` để đặt lại danh sách |
| Vai trò khi tạo tệp | Thường liên quan GID mặc định của tiến trình | Không tự trở thành owning group chỉ vì là thành viên |
| Có thể được xét cho quyền nhóm tệp | Có | Có |

Trên nhiều cấu hình Ubuntu, người dùng có nhóm riêng trùng tên làm nhóm chính, còn quyền dự án được cấp qua một nhóm bổ sung. Đó là cách tổ chức thường gặp, không phải yêu cầu bắt buộc của mọi Linux.

Trong `/etc/group`, danh sách thành viên cuối dòng không nhất thiết lặp lại những người dùng có nhóm đó làm primary. Do đó `getent group labshare` có danh sách tên rỗng chưa chứng minh không ai thuộc nhóm: cần xét nhóm chính và nguồn định danh liên quan.

Nếu hệ thống dùng LDAP/SSSD hoặc dịch vụ định danh ngoài, quản lý quan hệ ở nguồn sở hữu dữ liệu đó. Các công cụ sửa nhóm local không tự thay cấu hình của dịch vụ tập trung.

## 3. Quan sát trước khi thay đổi

Với tài khoản hiện tại:

```bash
id
id -un
id -gn
id -G
id -nG
```

`id` không đối số cho biết credentials của tiến trình hiện tại. `-gn` in tên nhóm chính hiệu lực theo lựa chọn của công cụ; `-G` in các GID và `-nG` in tên nhóm của tập đang xét.

Để tra cơ sở dữ liệu cho một người dùng cụ thể, thay tên bằng tài khoản đã xác minh:

```text
id TEN_TAI_KHOAN
getent passwd TEN_TAI_KHOAN
getent initgroups TEN_TAI_KHOAN
```

Các dòng trên là cú pháp minh họa, không phải yêu cầu tạo tài khoản có tên TEN_TAI_KHOAN. `getent initgroups` cần implementation/backend hỗ trợ và một khóa tên; nó không phải lệnh liệt kê mọi tài khoản.

So sánh hai lớp có ích sau khi membership thay đổi: `id NAME` có thể phản ánh cơ sở dữ liệu hiện tại, trong khi `id` bên trong shell cũ vẫn thấy tập nhóm đã có từ trước. Không chỉ xem một dòng group rồi kết luận phiên của người đó đã cập nhật.

Đối với tệp/thư mục dùng chung đã có, xem đúng đối tượng:

```text
ls -ld -- DUONG_DAN_THU_MUC
stat -c '%U %G %a %n' -- DUONG_DAN_DA_XAC_MINH
namei -l -- DUONG_DAN_DEN_TEP
getfacl -- DUONG_DAN_DA_XAC_MINH
```

Namei giúp đọc quyền trên từng cấp đường dẫn. Getfacl làm rõ ACL nếu có; công cụ này có thể cần gói acl. Các phép quan sát cần gắn với đường dẫn thực, không thực hiện chmod/chown hàng loạt chỉ từ một thông báo Permission denied.

## 4. Thêm và loại thành viên đúng ý định

### Thêm nhóm bổ sung mà giữ các nhóm đang có

Cú pháp phổ biến cho account local:

```text
sudo usermod -aG NHOM_DU_AN TEN_TAI_KHOAN
```

`-a` là append và dùng cùng `-G`. Chỉ dùng `usermod -G NHOM_DU_AN ...` có nghĩa đặt danh sách nhóm bổ sung theo danh sách được cho, có thể làm mất các quan hệ không được nêu. Sự khác biệt này đặc biệt quan trọng với tài khoản quản trị đang có nhiều nhóm.

Khi đặt nhiều nhóm, danh sách phân cách bằng dấu phẩy, không chèn khoảng trắng thành đối số mới:

```text
sudo usermod -aG NHOM_1,NHOM_2 TEN_TAI_KHOAN
```

[Usеrmod(8)](https://www.man7.org/linux/man-pages/man8/usermod.8.html) mô tả -a, -G và -g. Không đổi chữ g hoa/thường theo thói quen: chúng làm các việc khác nhau.

### Một người vào/ra một nhóm local

Gpasswd có giao diện trực tiếp:

```text
sudo gpasswd -a TEN_TAI_KHOAN NHOM_DU_AN
sudo gpasswd -d TEN_TAI_KHOAN NHOM_DU_AN
```

Dòng đầu thêm quan hệ, dòng sau loại một thành viên được liệt kê. Thứ tự đối số là user rồi group theo lựa chọn này. Các chức năng được nêu trong [gpasswd(1)](https://man7.org/linux/man-pages/man1/gpasswd.1.html).

Không dùng `gpasswd -M ...` để thêm một tên đơn lẻ nếu mục đích là giữ toàn danh sách cũ: đó là giao diện đặt danh sách, không cùng nghĩa với -a. Không gọi gpasswd chỉ với tên nhóm khi mục tiêu là sửa membership, vì có chế độ hỏi mật khẩu nhóm khác.

Gpasswd không thay primary GID của một tài khoản. Nếu người dùng có nhóm dự án làm primary, xóa tên khỏi danh sách cuối group không thu hồi quan hệ primary đó. Phải xác định cả hai nguồn membership trước khi báo đã loại khỏi nhóm.

Chỉ cấp nhóm dự án cụ thể có mục đích. Những nhóm như sudo, disk hoặc nhóm điều khiển một daemon có thể mang quyền rộng hơn đọc/ghi thư mục; không dùng chúng thay một nhóm cộng tác mới chỉ vì đã có sẵn.

## 5. Đổi nhóm chính là thay đổi khác với cấp nhóm dự án

Cú pháp:

```text
sudo usermod -g NHOM_MOI TEN_TAI_KHOAN
```

Nhóm phải tồn tại. Thay đổi này cập nhật GID chính của account; các tiến trình cũ không tự đổi GID. Ownership nhóm của các tệp trong home do nhóm chính cũ sở hữu có thể được usermod điều chỉnh theo điều kiện của công cụ, còn tệp ở nơi khác không tự được đổi hàng loạt theo.

Vì vậy không đổi primary chỉ để giải quyết một lần hợp tác với nhóm khác nếu thêm nhóm bổ sung đã diễn đạt đủ yêu cầu. Chọn theo chính sách tạo tệp và tổ chức account, đồng thời kiểm tra ảnh hưởng home/ownership trước thay đổi.

Ngược lại, thêm nhóm bổ sung không tự đổi nhóm sở hữu của mọi tệp người đó đã tạo. Nếu report.txt đang có group riêng của Alice, việc thêm Alice và Bob vào labshare chưa tự biến report.txt thành group labshare.

Đổi GID số của một nhóm cũng là một việc khác đổi nhóm chính của một người. Metadata tệp lưu ID số nên các thay đổi ID cần kiểm kê tài nguyên và nguồn định danh; không gộp vào một thao tác “đổi tên nhóm” trong suy nghĩ.

## 6. Đăng nhập mới và giới hạn của newgrp

Tập nhóm được thiết lập khi khởi tạo tiến trình/phiên; sửa database không đẩy một thông báo cập nhật vào mọi shell, editor và dịch vụ đang chạy.

Sau khi thêm người dùng vào nhóm, cách kiểm chứng thường dùng là một phiên đăng nhập mới rồi chạy id trong phiên đó. Với SSH, mở một phiên xác thực mới thực sự theo cơ chế môi trường; không chỉ tạo một tab terminal con kế thừa môi trường từ phiên desktop cũ rồi cho rằng membership đã được nạp lại.

Newgrp có thể mở một shell với GID hiện tại được đổi sang nhóm được chọn:

```text
newgrp NHOM_DA_DUOC_CAP
id
exit
```

Exit ở đây trở về shell gọi, không thay đổi vĩnh viễn primary GID trong passwd. Newgrp có quy tắc membership/password riêng và không cập nhật mọi tiến trình khác đang chạy. [Newgrp(1)](https://man7.org/linux/man-pages/man1/newgrp.1.html) mô tả môi trường shell và kiểm tra nhóm.

Không đặt mật khẩu nhóm dùng chung chỉ để làm bài thuận tiện. Lab bên dưới dùng sudo để quản trị viên khởi tạo những tiến trình ngắn dưới tài khoản thử, rồi kiểm tra id ngay trong các tiến trình đó; không cần mở đăng nhập SSH hay đặt mật khẩu cho người dùng mẫu.

Khi thu hồi membership, một phiên cũ vẫn có thể còn credentials hoặc descriptor tệp đã mở. Nếu yêu cầu là thu hồi truy cập ngay, phải xử lý những phiên/tiến trình và quyền sở hữu còn lại theo phạm vi vận hành, không chỉ xóa một tên trong group.

## 7. Quyền thư mục và quyền tệp phục vụ những hành động khác nhau

| Bit quyền | Trên tệp thường | Trên thư mục |
| --- | --- | --- |
| r | Đọc nội dung | Liệt kê tên trong thư mục |
| w | Sửa nội dung | Thay đổi các mục tên, khi có quyền đi qua phù hợp |
| x | Yêu cầu thực thi khi định dạng/cơ chế cho phép | Đi qua/tìm đối tượng bằng tên |

Đọc một tệp thường cần quyền x trên các thư mục cha và quyền đọc của tệp. Liệt kê tên mà không có x có thể thấy tên nhưng không truy cập metadata/nội dung như mong đợi.

Tạo tệp thường cần w+x trên thư mục chứa. Xóa hoặc đổi tên là thao tác trên mục tên của thư mục, nên người có w+x tại đó có thể xóa tên một tệp dù không có w trên nội dung của tệp, tùy sticky bit và các điều kiện khác.

Với quyền cơ bản, hệ thống chọn lớp owner khi UID khớp owner, rồi group khi phù hợp, rồi other; không đơn giản cộng tất cả rwx của mọi lớp. Đặc biệt, owner có quyền ít hơn không tự rơi xuống một lớp group rộng hơn để vượt hạn chế đó.

Một thư mục cộng tác cho phép các thành viên sửa tệp của nhau có thể cần group rw trên tệp, group rwx trên thư mục và quyền đi qua cha. Không cần cấp x cho mọi tài liệu hoặc cấp quyền other chỉ để nhóm làm việc được.

## 8. Setgid kế thừa group, umask kiểm soát quyền lúc tạo

Thư mục có setgid trên filesystem Linux thông thường làm đối tượng mới tạo bên trong nhận owning group của thư mục; các thư mục con thường tiếp tục có setgid để duy trì cơ chế đó.

Ví dụ ý tưởng:

```text
/srv/labshare-demo       root:labshare 2770
  ├── team.txt          alice:labshare 0660
  └── sub/              alice:labshare 2770
```

Chữ số 2 phía trước 770 là setgid của thư mục. Trong ls, `s` tại vị trí group execute thường biểu thị cả setgid lẫn x; `S` hoa nghĩa setgid có nhưng group x không được đặt.

**Setgid không tự cấp group write.** Nếu người tạo dùng umask 077 và không có default ACL, tệp mới mở với mode thường 0666 có thể còn 0600. Group được kế thừa đúng nhưng đồng nghiệp vẫn không sửa được.

Khi không có default ACL và ứng dụng yêu cầu mode thông thường:

| Đối tượng mới | Mode yêu cầu thường gặp | Umask | Quyền kết quả phần cơ bản |
| --- | ---: | ---: | ---: |
| Tệp dữ liệu | 0666 | 0007 | 0660 |
| Thư mục | 0777 | 0007 | 0770, cộng setgid nếu được kế thừa |
| Tệp dữ liệu | 0666 | 0077 | 0600 |

Umask loại các bit khỏi mode được yêu cầu, không tạo execute cho tệp dữ liệu và không sửa quyền tệp cũ. Một ứng dụng có thể yêu cầu 0600 rõ ràng hoặc chmod sau khi tạo, nên phải kiểm tra hành vi thực của công cụ viết tệp.

Setgid trên thư mục khác setgid trên executable; bài chỉ thiết lập nó trên các thư mục lab. [GNU Coreutils về Directory Setgid](https://www.gnu.org/software/coreutils/manual/html_node/Directory-Setuid-and-Setgid.html) mô tả sự kế thừa group và các bit liên quan.

Di chuyển một tệp đã có trong cùng filesystem thường giữ inode/ownership/quyền, không “tạo mới” lại theo default của nơi đến. Sao chép giữ thuộc tính hoặc editor lưu bằng thay thế tệp cũng cần được kiểm chứng theo công cụ. Đừng chỉ kiểm tra một lần touch rồi cho rằng mọi cách đưa dữ liệu vào thư mục sẽ có quyền giống nhau.

## 9. Lab quản trị: tạo nhóm và các account dành riêng

### Điều kiện

Thực hiện phần này trên máy ảo Ubuntu dùng riêng cho lab, có snapshot hoặc cách phục hồi của môi trường. Tài khoản đang dùng có quyền sudo; filesystem cục bộ hỗ trợ quyền Unix thông thường. Các lệnh được trình bày cho người học thực hành, không phải yêu cầu chạy trên máy trạm hay server đang có dữ liệu công việc.

Các tên cố định:

| Tên | Vai trò |
| --- | --- |
| `labshare_demo` | Nhóm bổ sung dành cho dự án |
| `labshare_a` | Thành viên tạo dữ liệu |
| `labshare_b` | Thành viên đọc/ghi cùng dữ liệu |
| `labshare_o` | Người ngoài nhóm để kiểm tra bị từ chối |
| `/srv/labshare-demo` | Thư mục dự án mới, chỉ dùng trong lab |

Không tái sử dụng những tên đó nếu chúng đã có. Không dùng account quản trị hiện tại làm người thử việc thay primary hoặc loại nhóm.

### Kiểm tra tên và đích trước khi tạo

```bash
getent passwd labshare_a labshare_b labshare_o
getent group labshare_demo labshare_a labshare_b labshare_o
ls -ld -- /srv/labshare-demo
```

Trên VM mới dành cho bài, các tên và đích phải chưa tồn tại. Những lệnh trên sẽ trả khác 0 khi không có mục; đọc đúng thông báo. Nếu có bất kỳ mục nào đã có, **dừng phần tạo**, không chạy groupdel, userdel hay rm để ép nó về điều kiện bài. Nếu backend định danh lỗi hoặc không rõ kết quả, xử lý nguyên nhân thay vì coi mọi mã lỗi là tên chưa tồn tại.

### Tạo dữ liệu quản trị mới

Sau khi xác nhận điều kiện, chạy lần lượt và chỉ tiếp tục khi từng lệnh thành công:

```bash
sudo groupadd labshare_demo
sudo useradd -m -U -s /bin/bash labshare_a
sudo useradd -m -U -s /bin/bash labshare_b
sudo useradd -m -U -s /bin/bash labshare_o

sudo usermod -aG labshare_demo labshare_a
sudo usermod -aG labshare_demo labshare_b
```

`-m` tạo home theo cấu hình, `-U` tạo nhóm riêng cùng tên cho mỗi tài khoản; các account không được đặt mật khẩu đăng nhập trong bài. Không truyền password bằng đối số hoặc tạo thêm khóa SSH để làm lab này.

Việc quản trị viên dùng sudo khởi chạy một lệnh ngắn dưới tài khoản mẫu không yêu cầu tạo đường đăng nhập từ xa cho account. `labshare_o` không được thêm vào nhóm dự án.

Xác minh database và một tiến trình mới:

```bash
id labshare_a
id labshare_b
id labshare_o
getent group labshare_demo

sudo -u labshare_a -- id
sudo -u labshare_b -- id
sudo -u labshare_o -- id
```

Trong cấu hình sudo thông thường đang khởi tạo nhóm cho target user, hai tiến trình a/b phải có labshare_demo trong tập nhóm, còn o không có. Không dùng lựa chọn giữ nguyên nhóm của người gọi để thay cho bộ nhóm target. Nếu `id` không khớp giả định, dừng trước phần kiểm tra filesystem.

Không suy rằng username trùng một tên trên máy khác thì UID/GID số cũng trùng. Ghi lại các ID thực của VM nếu cần đối chiếu, nhưng bài không ép một UID cụ thể.

## 10. Tạo thư mục dự án và kiểm tra hai thành viên

Sau khi `/srv/labshare-demo` đã được xác nhận không tồn tại, tạo thư mục với owner root và group dự án:

```bash
sudo install -d -o root -g labshare_demo -m 2770 /srv/labshare-demo
stat -c '%U %G %a %n' -- /srv/labshare-demo
```

Kết quả cần có root, labshare_demo và mode 2770. Chủ sở hữu root giữ quyền quản lý thư mục cấp dự án; thành viên có rwx qua group; other không có quyền theo mode cơ bản.

Kiểm tra đường đi nếu cần:

```bash
namei -l -- /srv/labshare-demo
```

Các thư mục cha phải cho target user đi qua. Không đổi quyền `/srv` hàng loạt nếu cấu hình khác; chỉ dùng VM phù hợp hoặc xác định vị trí lab được quản lý cho mục đích này.

### A tạo một tệp với umask hợp tác

```bash
sudo -u labshare_a -- bash -c '
    umask 0007
    printf "%s\n" "created by member a" > /srv/labshare-demo/team.txt
'

stat -c '%U %G %a %n' -- /srv/labshare-demo/team.txt
```

Trên filesystem/môi trường giả định, tệp có owner labshare_a, group labshare_demo, mode 660. Setgid của thư mục quyết định group kế thừa; umask 0007 cùng mode tạo thông thường làm group có write.

### B đọc và nối dữ liệu

```bash
sudo -u labshare_b -- cat -- /srv/labshare-demo/team.txt

sudo -u labshare_b -- bash -c '
    printf "%s\n" "updated by member b" >> /srv/labshare-demo/team.txt
'

sudo -u labshare_a -- cat -- /srv/labshare-demo/team.txt
```

Nội dung phải có hai dòng theo thứ tự tạo và cập nhật. Đây là bằng chứng b đã ghi được nội dung dưới credentials của b; chỉ chạy cùng lệnh bằng root không kiểm tra được quyền của b.

### Người ngoài nhóm bị từ chối

```bash
if sudo -u labshare_o -- cat -- /srv/labshare-demo/team.txt; then
    printf '%s\n' 'Can kiem tra: nguoi ngoai da doc duoc' >&2
else
    printf '%s\n' 'Lenh doc bi tu choi; doi chieu stderr va credentials'
fi
```

Mong đợi Permission denied do không có quyền group và không có other ở thư mục dự án. Một mã khác 0 bất kỳ chưa chứng minh đúng ranh giới quyền: nếu sudo không chạy được, tệp thiếu hoặc đường dẫn sai thì đó là nguyên nhân khác. Đối chiếu stderr, `sudo -u ... id` và sự tồn tại của tệp.

Không “sửa” kết quả mong đợi bị từ chối bằng chmod 777. Mục tiêu là xác nhận đúng người được quyền và người không được quyền, không phải làm mọi lệnh đều thành công.

## 11. Chứng minh setgid không tự cấp group write

A tạo thêm tệp mới với umask 077, trước khi thiết lập default ACL:

```bash
sudo -u labshare_a -- bash -c '
    umask 0077
    printf "%s\n" "private creation policy" > /srv/labshare-demo/restricted.txt
'

stat -c '%U %G %a %n' -- /srv/labshare-demo/restricted.txt
```

Group vẫn là labshare_demo nhưng mode dự kiến là 600. B có thể đi vào thư mục dự án nhưng không có quyền đọc nội dung tệp này theo mode cơ bản:

```bash
if sudo -u labshare_b -- cat -- /srv/labshare-demo/restricted.txt; then
    printf '%s\n' 'Can kiem tra quyen thuc te cua tep' >&2
else
    printf '%s\n' 'Tep khong cap read cho group theo du kien mau'
fi
```

Chỉ kết luận đúng khi chẩn đoán cho thấy lỗi quyền ở đích phù hợp, không phải lỗi gọi sudo hay thiếu tệp.

Trong phạm vi tệp lab này, owner A có thể chủ động cấp quyền nhóm:

```bash
sudo -u labshare_a -- chmod g+rw -- /srv/labshare-demo/restricted.txt
sudo -u labshare_b -- cat -- /srv/labshare-demo/restricted.txt
```

Bây giờ b đọc được. Không chạy chmod -R trên cả `/srv` hoặc home để chữa một tệp. Cần biết mục nào phải dùng chung và mục nào cần giữ riêng.

Nếu chính sách dự án mong mọi tệp mới tạo bằng các ứng dụng thông thường đều group-writable dù mỗi phiên có umask khác, default ACL là một cơ chế cần xem. Nó vẫn không tước quyền owner được giảm quyền sau đó hoặc vượt mọi mode ứng dụng yêu cầu.

## 12. Default ACL: kế thừa quyền ban đầu, không ghi lại lịch sử

### Access ACL khác default ACL

- Access ACL điều khiển truy cập đối tượng đang có.
- Default ACL gắn với thư mục để tạo ACL ban đầu cho đối tượng **mới được tạo** bên trong.

Default ACL không tự sửa tất cả tệp cũ. Nó cũng không tự thêm một người vào nhóm. Thiết lập group kế thừa và thiết lập quyền ban đầu là những phần cần phối hợp.

Kiểm tra công cụ:

```bash
command -v getfacl
command -v setfacl
```

Nếu thiếu trên VM lab được phép cài gói, có thể cài `acl` bằng APT:

```bash
sudo apt install acl
```

Chỉ tiếp tục phần ACL khi filesystem đích hỗ trợ cơ chế này và công cụ không báo lỗi. NFS, CIFS hoặc mount chuyển đổi quyền có thể có ngữ nghĩa khác; bài không dùng chúng làm đích.

### Đặt default ACL trên đúng thư mục lab

Thư mục đã có group labshare_demo và quyền 2770. Thiết lập default ACL cơ bản:

```bash
sudo setfacl -m 'd:u::rwx,d:g::rwx,d:m::rwx,d:o::---' \
  /srv/labshare-demo

getfacl -- /srv/labshare-demo
```

Các mục default được đọc như quyền ban đầu cho owner, owning group, mask và other. Chúng không phải các mục access hiện tại; `getfacl` hiển thị hai lớp để đối chiếu.

A tạo một tệp mới với umask 077:

```bash
sudo -u labshare_a -- bash -c '
    umask 0077
    printf "%s\n" "created with default ACL" > /srv/labshare-demo/acl-new.txt
'

getfacl -- /srv/labshare-demo/acl-new.txt
sudo -u labshare_b -- cat -- /srv/labshare-demo/acl-new.txt
```

Với mode tạo thông thường 0666 và default ACL trên filesystem Linux có hỗ trợ, b có quyền đọc/ghi hiệu lực qua group. Group entry có thể còn x trong cách lưu ACL nhưng mask của tệp mới loại x theo mode yêu cầu; phải đọc phần effective thay vì đoán một tệp dữ liệu được execute.

Khi có default ACL, cơ chế kế thừa không đơn giản là lấy 0666 rồi trừ umask như trường hợp không ACL. ACL được kế thừa và bị giới hạn bởi mode mà ứng dụng yêu cầu. Ứng dụng tạo tệp với 0600 rõ ràng vẫn có thể cho kết quả không group-writable; chmod sau tạo cũng có thể thu hẹp quyền.

Các quy tắc access/default ACL và kiểm tra quyền được mô tả trong [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html). Chỉ số mode của `ls` khi có ACL cũng cần đọc trong quan hệ với mask, không phải toàn bộ thông tin truy cập.

### ACL mask có thể giới hạn quyền tưởng đã cấp

Trên đúng tệp `acl-new.txt` của lab, quản trị viên giới hạn mask:

```bash
sudo setfacl -m 'm::r--' /srv/labshare-demo/acl-new.txt
getfacl -- /srv/labshare-demo/acl-new.txt
```

Nhóm có thể vẫn được ghi trong entry với rwx nhưng quyền hiệu lực bị giới hạn thành r. Thử chỉ một phép ghi mẫu:

```bash
if sudo -u labshare_b -- bash -c \
    'printf "%s\n" "mask test" >> /srv/labshare-demo/acl-new.txt'
then
    printf '%s\n' 'Can xem lai ACL va credentials' >&2
else
    printf '%s\n' 'Phep ghi bi tu choi; kiem tra mask hien tai'
fi
```

Khôi phục mask mong muốn của tệp lab:

```bash
sudo setfacl -m 'm::rw-' /srv/labshare-demo/acl-new.txt
sudo -u labshare_b -- bash -c \
  'printf "%s\n" "write restored" >> /srv/labshare-demo/acl-new.txt'
```

Mask giới hạn nhóm owning, các named user/group thuộc lớp mask; không giới hạn entry owner và other theo cùng cách. [Setfacl(1)](https://man7.org/linux/man-pages/man1/setfacl.1.html) mô tả hành vi tự tính lại mask khi sửa các entry. Đặt mask hẹp có thể làm quyền hiệu lực khác ý định; đặt nó rộng lên cũng có thể làm các entry khác rộng lên, nên phải xem toàn ACL.

Bài không thêm ACL named user vì nhóm dự án đã đủ mô hình. Khi có nhiều nhóm cần mức khác nhau, named group ACL có thể phù hợp, nhưng cần đánh giá tổng quyền, mask và tính nhất quán thay vì cộng nhiều ngoại lệ không quản lý.

## 13. Sticky bit: ngăn một số thao tác tên, không bảo vệ nội dung chung

Trong một thư mục group-writable, thành viên thường có thể đổi tên hoặc xóa mục của người khác khi có w+x. Điều này có thể là chủ đích của thư mục cộng tác, nhưng không phải mọi dự án đều muốn nó.

Sticky bit trên thư mục giới hạn việc xóa/đổi tên mục theo quan hệ owner/quyền thích hợp, như mô hình thường thấy ở `/tmp`. Với thư mục dự án đang là 2770, thêm sticky cho mô hình 3770 có thể phù hợp nếu yêu cầu mỗi người chỉ tự dọn tên của mình.

Trên đúng lab:

```bash
sudo chmod +t -- /srv/labshare-demo
stat -c '%a %n' -- /srv/labshare-demo
```

Khi có đủ các bit đang đặt, mode dự kiến là 3770. Do other x bằng 0, ls có thể hiển thị T hoa ở vị trí sticky tương ứng; đọc mode số hoặc toàn bộ chuỗi quyền thay vì suy từ một ký tự riêng.

Sticky **không ngăn b sửa nội dung team.txt** khi group write vẫn được cấp. Nó chủ yếu kiểm soát thao tác trên mục tên. Hơn nữa, một editor lưu bằng tạo tệp tạm rồi rename đè lên tệp có thể gặp giới hạn sticky khác với append trực tiếp vào nội dung.

Vì vậy không xem sticky là cơ chế làm mọi thành viên chỉ sửa được dữ liệu của mình. Nếu chính sách cần cô lập nội dung, thiết kế owner/quyền và phân thư mục khác; nếu cần tài liệu cộng tác đầy đủ, phải thử công cụ lưu thực tế.

Khôi phục chính sách lab ban đầu nếu không cần sticky:

```bash
sudo chmod -t -- /srv/labshare-demo
```

Không dùng sticky, setgid hoặc ACL như các công tắc “bảo mật hơn” không gắn với một yêu cầu quyền cụ thể. Mỗi cơ chế giải quyết một lớp hành vi khác nhau.

## 14. Thu hồi thành viên và kiểm tra bằng tiến trình mới

B đang là thành viên bổ sung, không có labshare_demo làm primary. Loại đúng quan hệ đó trên VM lab:

```bash
sudo gpasswd -d labshare_b labshare_demo
id labshare_b
sudo -u labshare_b -- id
```

Một tiến trình mới được khởi tạo nhóm đúng từ database không còn labshare_demo. Kiểm tra lại đọc:

```bash
if sudo -u labshare_b -- cat -- /srv/labshare-demo/team.txt; then
    printf '%s\n' 'Can dieu tra duong cap quyen con lai' >&2
else
    printf '%s\n' 'Lenh doc moi bi tu choi; doi chieu nguyen nhan'
fi
```

Theo dữ kiện mẫu không có quyền khác, b bị chặn bởi thư mục dự án. Một tiến trình b đã chạy từ trước hoặc descriptor đã mở có thể có hành vi khác; việc sửa membership không tự hủy toàn bộ trạng thái đó.

Khôi phục b vào nhóm để giữ lab ở trạng thái cộng tác nếu cần tiếp tục:

```bash
sudo usermod -aG labshare_demo labshare_b
sudo -u labshare_b -- id
```

Thử quyền bằng tiến trình mới sau khôi phục. Không đổi primary group của b hoặc sửa other thành r-x chỉ để làm phép thử qua.

### Thu hồi cần kiểm tra nhiều đường cấp quyền

Nếu người dùng vẫn truy cập được sau khi ra nhóm, xem họ có:

- Vẫn dùng nhóm đó làm primary hay còn phiên/tiến trình cũ.
- Đang là owner của tệp/thư mục.
- Có named-user ACL, nhóm khác phù hợp hoặc other permissions.
- Có quyền quản trị/đặc quyền hoặc truy cập qua một dịch vụ dùng tài khoản khác.
- Đã giữ một bản sao hoặc descriptor mở từ trước.

Thu hồi quyền truy cập tương lai không thể thu hồi dữ liệu đã được đọc ra và lưu lại ở nơi khác. Chọn kế hoạch offboarding theo tài nguyên và hệ thống thực tế, thay vì chỉ đánh dấu “đã chạy gpasswd -d”.

## 15. Ma trận kiểm chứng quyền dùng chung

Một kế hoạch quyền nên có kết quả dự kiến trước khi thử. Với mode và giả định cơ bản của lab:

| Hành động | A, thành viên | B, thành viên | O, ngoài nhóm |
| --- | --- | --- | --- |
| Đi vào thư mục dự án | Được | Được | Bị chặn |
| Đọc team.txt 0660 | Được | Được | Bị chặn |
| Nối nội dung team.txt 0660 | Được | Được | Bị chặn |
| Tạo tệp mới trong dự án | Được | Được | Bị chặn |
| Đọc tệp A tạo 0600 trước ACL | Owner đọc được | Bị chặn | Bị chặn |
| Đọc tệp mới có default ACL hiệu lực | Được | Được | Bị chặn |

Cột B chỉ đúng khi tiến trình b thực mang membership. Sau phần thu hồi, nó chuyển trạng thái cho các tiến trình mới như đã mô tả.

Không thử bằng root rồi dùng kết quả đó điền vào cột B. Kiểm tra id trong cùng ngữ cảnh tài khoản và xem đúng đối tượng, quyền trên cha, mode, ACL cùng stderr của phép thử.

Một báo cáo chẩn đoán hữu ích gồm:

1. Tên/ID của tiến trình thực hiện, không chỉ tên account trong database.
2. Đường dẫn cụ thể và hành động bị từ chối: đọc, ghi nội dung, tạo hay đổi tên.
3. Owner/group/mode và ACL của đối tượng liên quan.
4. Các thư mục cha và điều kiện ngoài DAC nếu có.
5. Thay đổi đã thực hiện cùng kết quả thử lại dưới tài khoản đúng.

Ghi lại metadata và sự kiện cần thiết; không chép dữ liệu tài liệu nhạy cảm chỉ để chứng minh cat đọc được. Nội dung lab tự tạo là đủ để kiểm tra luồng quyền trong bài.

## 16. Không sửa quyền toàn cây như phản xạ đầu tiên

Một số lỗi có hướng xử lý khác nhau:

| Triệu chứng | Giả định cần kiểm tra trước |
| --- | --- |
| Database có nhóm mới nhưng shell cũ không có | Phiên có nạp lại supplementary GID chưa? |
| File group đúng nhưng đồng nghiệp không ghi | Mode group, ACL mask, ứng dụng yêu cầu mode nào? |
| File rw đúng nhưng không mở được | Quyền x trên cha, ACL, AppArmor, mount, đường dẫn có đúng không? |
| Tệp mới đúng nhưng tệp chuyển vào vẫn sai group | Đó là rename giữ metadata hay tạo mới? |
| Ra nhóm nhưng vẫn đọc được | Owner, ACL, other, nhóm khác hoặc credentials cũ? |
| Ghi append được nhưng editor lưu lỗi | Cách editor tạo/rename tệp và quyền thư mục/sticky? |
| setfacl báo không hỗ trợ | Filesystem/mount có ACL phù hợp không? |

`chmod -R 777` bỏ giới hạn other và thường cấp execute không cần cho mọi tệp; nó không giải thích được lớp sai. `chown -R` hoặc `chgrp -R` trên đường dẫn rộng cũng có thể thay metadata của dữ liệu không thuộc dự án, nhất là khi có mount/link và cây thay đổi.

Nếu cần chuẩn hóa dữ liệu đã có, kiểm kê cây, phạm vi và những thuộc tính phải giữ; dùng thao tác phân biệt tệp/thư mục và kiểm tra đối tượng thật. Bài không yêu cầu chạy một lệnh sửa đệ quy lên dữ liệu có sẵn.

Quyền cộng tác cũng không giải quyết khóa ghi đồng thời hoặc xung đột nội dung. Hai thành viên có thể cùng ghi một tệp và làm mất thay đổi của nhau nếu ứng dụng không phối hợp. Dùng quy trình phiên bản, khóa hoặc công cụ cộng tác theo loại dữ liệu.

## 17. Kết thúc lab và quản lý tài nguyên đã tạo

Các thay đổi của phần lab gồm ba account với home/nhóm riêng, một nhóm dự án, thư mục dự án và có thể gói acl nếu đã cài. Không quên rằng đây là thay đổi tồn tại sau khi đóng terminal.

Có thể khôi phục snapshot VM đã chụp trước lab khi đó là môi trường hoàn toàn dùng riêng. Nếu giữ môi trường, ghi nhận các tài nguyên và trạng thái cuối, đặc biệt b đã được thêm lại hay chưa, sticky có được gỡ và default ACL đang tồn tại thế nào.

Nếu muốn dọn bằng công cụ account/filesystem, xác minh không có dữ liệu cần giữ hay tiến trình còn sử dụng các account, đồng thời xác nhận các đường dẫn home và thư mục dự án thực nằm trong phạm vi lab. Không đưa một lệnh userdel -r hoặc rm -rf chạy sẵn vào quy trình chỉ để tiện, vì nó có thể xóa dữ liệu đã được người học bổ sung sau đó.

Xóa tên nhóm không tự đổi owning GID của mọi tệp từng mang nhóm đó. Đừng xóa nhóm/account rồi tái sử dụng ID mà bỏ qua các tệp còn lại. Dọn tài nguyên là một công việc có kiểm kê và mục tiêu riêng, không phải hệ quả tự động của việc “học xong”.

## 18. Bài thực hành và hướng đối chiếu

### Đề bài

Trên VM riêng đáp ứng điều kiện lab:

1. Trước khi thay đổi, phân biệt đầu ra id trong shell đang dùng với id tra một account theo database.
2. Tạo nhóm dự án mới và thêm hai account thử bằng cách giữ nguyên nhóm bổ sung khác. Vì sao không dùng -G một mình cho ý định này?
3. Tạo thư mục 2770 root:labshare_demo. A tạo tệp với umask 0007; B đọc/nối; O bị từ chối. Thu thập metadata và status theo đúng tài khoản.
4. A tạo thêm tệp với umask 077 trước default ACL. Dự đoán group sở hữu và quyền group; kiểm tra vì sao setgid chưa đủ.
5. Đặt default ACL và tạo tệp mới với umask 077, mode ứng dụng thông thường. So quyền hiệu lực với tệp cũ và giải thích vì sao không tự sửa lịch sử.
6. Đặt mask r-- cho tệp ACL mẫu. B có được append không, dù một entry vẫn ghi rwx? Khôi phục mask rw- và thử lại.
7. Loại B khỏi nhóm bổ sung, chạy một tiến trình B mới và thử truy cập. Nêu các lý do một phiên cũ hoặc tệp do B sở hữu có thể cần kiểm tra riêng.
8. Sticky bit có ngăn B sửa nội dung team.txt đang group-writable không? Nó có thể làm editor gặp tình huống nào khác append?

### Hướng đối chiếu

**Câu 1:** Id không đối số phản ánh tiến trình hiện tại; truy vấn theo account phản ánh thông tin được tra cho tên đó theo cơ chế công cụ. Sau thay đổi database, phiên cũ có thể còn tập nhóm cũ.

**Câu 2:** `usermod -aG` thêm nhóm vào tập bổ sung hiện có. `-G` không -a đặt lại danh sách, có thể loại các nhóm không được liệt kê. -g chữ thường lại thay primary, không cùng thao tác.

**Câu 3:** Tệp mới thường là A:labshare_demo 0660, B có thể đọc/ghi, O bị chặn theo dữ kiện quyền cơ bản. Chỉ công nhận phép thử khi credentials, đường dẫn, lỗi và trạng thái thực phù hợp; lỗi sudo không phải bằng chứng DAC đúng.

**Câu 4:** Group vẫn được kế thừa labshare_demo, nhưng mode có thể 0600 nên B không đọc/ghi nội dung. Setgid chọn group, không tự cấp group write.

**Câu 5:** Default ACL tạo access ACL ban đầu cho đối tượng mới, bị giới hạn bởi mode ứng dụng yêu cầu. Nó không thay access ACL/mode của những tệp đã có; cần xem cả mask để biết quyền hiệu lực.

**Câu 6:** Mask r-- giới hạn lớp group/named entries tương ứng nên B không có write từ các entry đó. Khôi phục rw- cho đúng tệp mẫu mới trả quyền ghi theo dữ kiện, không tự làm mọi ACL trong cây đúng.

**Câu 7:** Tiến trình B mới không có nhóm dự án nên bị chặn theo thư mục 2770 của lab. Phiên cũ có thể giữ nhóm; owner, ACL hoặc đường cấp quyền khác cũng cần xem trong một công việc thu hồi thật.

**Câu 8:** Không: sticky không tắt group write của nội dung. Nó giới hạn xóa/rename mục tên và có thể ảnh hưởng một editor lưu bằng thay thế tệp tạm, trong khi append trực tiếp vẫn làm được.

### Tiêu chí hoàn thành

Người học phân biệt được primary, supplementary và owning group; thay membership có chủ đích và xác minh credentials của tiến trình mới. Thư mục chung giữ nhóm và quyền của các tệp mới theo yêu cầu, có kiểm tra cho thành viên lẫn người ngoài, không dựa vào chmod 777 hoặc kết quả chạy bằng root.

Một mô hình cộng tác Linux dễ vận hành cần cả chính sách thành viên và hành vi filesystem phù hợp. Khi có lỗi, theo dõi từ account qua tiến trình tới đối tượng cụ thể giúp sửa đúng lớp thay vì cấp rộng quyền chỉ để thông báo lỗi biến mất.