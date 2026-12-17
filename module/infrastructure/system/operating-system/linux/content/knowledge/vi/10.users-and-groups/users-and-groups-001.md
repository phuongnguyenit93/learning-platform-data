# UID, GID, tài khoản hệ thống và tài khoản đăng nhập

Một thư mục khôi phục từ bản sao lưu có thể hiện chủ sở hữu là `1005` thay vì tên người. Một dịch vụ có tài khoản riêng nhưng không thể đăng nhập bằng shell. Một người vừa được thêm vào nhóm nhưng terminal cũ vẫn báo thiếu quyền. Cả ba tình huống đều liên quan đến danh tính trên Linux, nhưng cần quan sát những lớp dữ liệu khác nhau.

Bài học dùng Ubuntu làm môi trường thực hành để giải thích UID, GID, nhóm chính, nhóm bổ sung và mục đích của từng loại tài khoản. Các ví dụ xét một máy thông thường, cùng phạm vi định danh người dùng; việc ánh xạ UID/GID giữa container và máy chủ không thuộc phạm vi bài này. Phần thực hành chỉ đọc thông tin, không tạo, xóa hay sửa tài khoản.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt tên tài khoản với UID, tên nhóm với GID.
- Đọc thông tin cơ bản trong bản ghi người dùng và bản ghi nhóm.
- Phân biệt nhóm chính với nhóm bổ sung, dữ liệu tài khoản với danh tính của tiến trình đang chạy.
- Nhận diện mục đích của tài khoản hệ thống, tài khoản dịch vụ và tài khoản dùng để đăng nhập.
- Dùng `id`, `getent`, `ls` và `stat` để kiểm tra danh tính, quyền sở hữu bằng số.
- Giải thích những rủi ro khi tái sử dụng UID hoặc chuyển dữ liệu giữa hai máy có cách gán ID khác nhau.

## 1. Tên là nhãn dễ đọc, UID và GID là số định danh

**UID**, viết tắt của User ID, là số định danh người dùng. **GID**, viết tắt của Group ID, là số định danh nhóm. Tên như `lan` hoặc `developers` giúp con người thao tác thuận tiện; những số như `1001` hoặc `2400` tham gia vào cơ chế định danh của hệ điều hành.

Ví dụ giả định:

| Đối tượng | Tên | Số định danh |
|---|---|---|
| Người dùng | `lan` | UID `1001` |
| Nhóm riêng của Lan | `lan` | GID `1001` |
| Nhóm làm việc | `developers` | GID `2400` |

UID và GID thuộc hai loại định danh khác nhau. UID `1001` không phải GID `1001`; hai số bằng nhau không làm người dùng và nhóm trở thành một đối tượng. Một tài khoản và một nhóm có cùng tên là cách tổ chức thường gặp, không phải yêu cầu bắt buộc.

Một tên cũng không có ý nghĩa toàn cục trên mọi máy. Máy A có thể gán `lan` thành UID `1001`, còn máy B gán `lan` thành UID `1050`. Muốn so sánh danh tính khi di chuyển dữ liệu, cần biết cả máy hoặc nguồn danh tính đang xét và giá trị số.

### Quyền sở hữu của tệp được ghi bằng số

Trên hệ thống tệp Linux thông dụng như ext4, metadata của tệp chứa UID của chủ sở hữu và GID của nhóm sở hữu. Khi hiển thị tên, công cụ tra số này trong cơ sở dữ liệu danh tính. [inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html)

Ví dụ đầu ra minh họa của cùng một tệp:

```text
$ ls -l report.txt
-rw-r----- 1 lan developers 840 Dec 15 09:00 report.txt

$ ls -ln report.txt
-rw-r----- 1 1001 2400 840 Dec 15 09:00 report.txt
```

Hai dòng mô tả cùng UID `1001` và GID `2400`. Chữ `lan` và `developers` là kết quả phân giải tên. Nếu máy không tra được UID `1001`, công cụ có thể hiển thị số đó ngay cả khi không dùng tùy chọn hiển thị số.

Từ đây có thể suy ra hai điều quan trọng:

- Đổi tên tài khoản nhưng giữ UID không tự chuyển quyền sở hữu tệp sang một UID khác.
- Xóa bản ghi tài khoản không tự làm những tệp mang UID cũ biến mất.

Một tệp hiện chủ là `1005` chưa đủ để kết luận tệp bị hỏng. Có thể dữ liệu đến từ máy khác, tài khoản đã bị xóa hoặc nguồn tra cứu tên đang gặp vấn đề.

## 2. Phân biệt ba lớp: tài khoản, tiến trình và tệp

Khi chẩn đoán vấn đề quyền, hãy xác định bạn đang hỏi về lớp nào:

| Lớp | Thông tin cần biết | Ví dụ cách quan sát |
|---|---|---|
| Cơ sở dữ liệu tài khoản | Tên tương ứng UID nào, nhóm chính là gì, có những nhóm bổ sung nào theo dữ liệu hiện tại | `getent passwd lan`, `id lan` |
| Tiến trình đang chạy | Tiến trình hiện mang những UID/GID và danh sách nhóm nào | `id` trong terminal đang xét |
| Đối tượng hệ thống tệp | Tệp hoặc thư mục mang UID/GID sở hữu nào | `ls -ln`, `stat` |

Bản ghi tài khoản giống thông tin để thiết lập danh tính. Tiến trình mới là đối tượng đang thực hiện thao tác như mở tệp, ghi nhật ký hoặc kết nối dịch vụ. Tệp có thông tin sở hữu riêng để hệ thống đối chiếu với danh tính của tiến trình.

```text
Nguồn dữ liệu tài khoản
        |
        | được dùng khi thiết lập danh tính
        v
Tiến trình: UID, GID và các nhóm bổ sung
        |
        | thực hiện thao tác lên tài nguyên
        v
Tệp/thư mục: UID sở hữu, GID sở hữu và các quy tắc quyền
```

Một tiến trình Linux có nhiều loại UID/GID: real, effective, saved và filesystem. Khi kiểm tra truy cập tệp, Linux dùng filesystem UID/GID cùng các nhóm bổ sung; filesystem ID thông thường bằng effective ID. Trong shell đăng nhập bình thường, các giá trị tương ứng thường trùng nhau. Tiến trình con kế thừa bản sao các ID của tiến trình cha khi được tạo bằng `fork`. [credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html)

Bài này tập trung vào trường hợp thông thường. Nếu kết quả `id` có thêm `euid` hoặc `egid`, cần chú ý rằng danh tính thực và danh tính hiệu lực đã khác nhau; không nên chỉ đọc trường `uid` rồi bỏ qua các trường còn lại.

## 3. Nhóm chính và nhóm bổ sung

### Nhóm chính

Bản ghi người dùng có một trường GID cho **nhóm chính**. Ví dụ tài khoản `lan` có UID `1001`, GID chính `1001`, tương ứng với nhóm `lan`.

Nhóm chính không bắt buộc cùng tên hoặc cùng số với tài khoản. Một tổ chức có thể gán nhóm chính của nhiều người thành `staff`, miễn cách tổ chức phù hợp với chính sách quản trị.

### Nhóm bổ sung

Một tài khoản có thể được đưa vào nhiều **nhóm bổ sung** để phục vụ công việc. Ví dụ:

```text
Người dùng: lan
UID: 1001
Nhóm chính: lan, GID 1001
Nhóm bổ sung: developers, GID 2400
Nhóm bổ sung: reports, GID 2401
```

Với một phiên được thiết lập theo dữ liệu trên, đầu ra minh họa là:

```text
$ id
uid=1001(lan) gid=1001(lan) groups=1001(lan),2400(developers),2401(reports)
```

Trường `groups` hiển thị toàn bộ các nhóm mà lệnh báo cáo, có thể bao gồm cả nhóm chính. Vì vậy không được gọi tất cả các mục trong `groups` là nhóm bổ sung. Trong ví dụ này, `1001` là nhóm chính; `2400` và `2401` là các nhóm bổ sung.

Nhóm giúp cấp quyền cho một tập hợp danh tính thay vì phải gán quyền riêng cho từng người. Tuy nhiên, chỉ biết một người thuộc nhóm nào chưa đủ để khẳng định người đó đọc hoặc ghi được một đường dẫn; còn phải xét quyền của tài nguyên và những lớp kiểm soát liên quan.

### Nhóm sở hữu của tệp là một khái niệm riêng

Trong ví dụ `report.txt`, nhóm sở hữu tệp là GID `2400`. Đây là metadata của tệp, không phải danh sách tất cả người dùng được phép truy cập tệp.

Đối với tệp mới, GID sở hữu có thể lấy từ nhóm hiệu lực của tiến trình hoặc từ nhóm của thư mục cha, tùy cơ chế kế thừa như bit setgid trên thư mục. Vì vậy, không nên dùng quy tắc tuyệt đối “tệp mới luôn thuộc nhóm chính ghi trong tài khoản”. [inode(7)](https://man7.org/linux/man-pages/man7/inode.7.html)

### Đổi dữ liệu nhóm không cập nhật mọi tiến trình đang chạy

Danh sách nhóm của tiến trình được lưu trong trạng thái của chính tiến trình. Cơ sở dữ liệu nhóm có thể đã thay đổi trong khi terminal cũ vẫn giữ danh sách được thiết lập trước đó. Việc thiết lập các nhóm bổ sung cho một phiên mới thường dựa vào tra cứu nhóm của người dùng, chẳng hạn thông qua `initgroups`. [initgroups(3)](https://man7.org/linux/man-pages/man3/initgroups.3.html)

Ví dụ giả định sau khi quản trị viên thêm `lan` vào `reports`:

```text
Terminal cũ:
$ id
uid=1001(lan) gid=1001(lan) groups=1001(lan),2400(developers)

Tra cứu tài khoản theo tên:
$ id lan
uid=1001(lan) gid=1001(lan) groups=1001(lan),2400(developers),2401(reports)
```

Hai kết quả có thể cùng đúng: một kết quả mô tả danh tính hiện có của tiến trình, một kết quả tra cứu thông tin tài khoản theo tên. Một phiên đăng nhập mới hoàn toàn thường nhận danh sách nhóm mới. Chỉ mở terminal con từ phiên cũ không phải lúc nào cũng tạo lại danh tính từ đầu. Dịch vụ chạy lâu cũng cần được xem xét theo vòng đời của tiến trình và cách khởi chạy của nó.

## 4. Đọc bản ghi người dùng trong `/etc/passwd`

Tệp `/etc/passwd` lưu các bản ghi tài khoản cục bộ. Mỗi dòng có bảy trường, ngăn bằng dấu hai chấm:

```text
name:password:UID:GID:GECOS:directory:shell
```

Bảng dưới giải thích bằng một bản ghi giả định:

```text
lan:x:1001:1001:Lan Nguyen:/home/lan:/bin/bash
```

| Thứ tự | Trường | Giá trị ví dụ | Cách hiểu |
|---|---|---|---|
| 1 | `name` | `lan` | Tên tài khoản |
| 2 | `password` | `x` | Dấu chỉ việc dùng dữ liệu mật khẩu shadow trong cấu hình thông dụng |
| 3 | `UID` | `1001` | Số định danh người dùng |
| 4 | `GID` | `1001` | Số định danh nhóm chính |
| 5 | `GECOS` | `Lan Nguyen` | Thông tin mô tả |
| 6 | `directory` | `/home/lan` | Đường dẫn thư mục nhà được khai báo |
| 7 | `shell` | `/bin/bash` | Chương trình shell được khai báo cho đăng nhập |

Định dạng và ý nghĩa các trường được mô tả trong [passwd(5)](https://man7.org/linux/man-pages/man5/passwd.5.html).

Ký tự `x` không phải mật khẩu của người dùng và cũng không khẳng định mật khẩu đang dùng được. Dữ liệu kiểm chứng mật khẩu và thông tin tuổi hạn của tài khoản cục bộ thường nằm trong `/etc/shadow`, với quyền đọc hạn chế. Bài thực hành không cần đọc hoặc sao chép nội dung shadow.

Đường dẫn thư mục nhà là dữ liệu cấu hình. Chỉ nhìn bản ghi chưa chứng minh đường dẫn tồn tại, đang được gắn đúng hoặc người dùng có quyền truy cập. Tương tự, khai báo `/bin/bash` chưa chứng minh một tài khoản được phép đăng nhập qua mọi dịch vụ.

Ví dụ một tài khoản dịch vụ giả định:

```text
catalog-api:x:998:998:Catalog API:/var/lib/catalog-api:/usr/sbin/nologin
```

Bản ghi nói rằng UID là `998`, nhóm chính là GID `998`, đường dẫn nhà được khai báo là `/var/lib/catalog-api`. Tên và phần mô tả gợi ý mục đích chạy dịch vụ Catalog API. Muốn xác nhận mục đích thực tế cần đối chiếu cách dịch vụ được triển khai, thay vì kết luận chỉ từ một trường.

## 5. Đọc bản ghi nhóm trong `/etc/group`

Một dòng nhóm cục bộ có bốn trường:

```text
group_name:password:GID:user_list
```

Danh sách ở trường cuối dùng dấu phẩy giữa các tên thành viên. Ví dụ giả định:

```text
lan:x:1001:
developers:x:2400:lan,minh
reports:x:2401:lan
```

| Dòng | GID | Ý nghĩa quan sát được |
|---|---|---|
| `lan:x:1001:` | `1001` | Có nhóm tên `lan`; danh sách tên ở trường cuối rỗng |
| `developers:x:2400:lan,minh` | `2400` | Có tên `lan` và `minh` trong danh sách thành viên |
| `reports:x:2401:lan` | `2401` | Có tên `lan` trong danh sách thành viên |

Định dạng bản ghi nhóm được mô tả trong [group(5)](https://man7.org/linux/man-pages/man5/group.5.html).

Trường thành viên rỗng của nhóm `lan` không chứng minh nhóm này không có người dùng nào sử dụng. Trong bản ghi người dùng ở phần trước, GID chính của `lan` là `1001`; quan hệ nhóm chính đã được khai báo tại đó, không bắt buộc lặp lại tên `lan` ở trường cuối bản ghi nhóm.

Do vậy, để trả lời “Lan thuộc những nhóm nào?”, hãy dùng phép tra cứu như `id lan`. Việc chỉ tìm tên trong `/etc/group` có thể bỏ sót quan hệ nhóm chính và thông tin từ nguồn danh tính bên ngoài.

## 6. Cơ sở dữ liệu danh tính có thể rộng hơn hai tệp cục bộ

Ubuntu có thể lấy thông tin tài khoản và nhóm từ nhiều nguồn thông qua **NSS**, tức Name Service Switch. Tệp `/etc/nsswitch.conf` quyết định các nguồn và thứ tự tra cứu cho những cơ sở dữ liệu liên quan. Nguồn có thể bao gồm tệp cục bộ hoặc dịch vụ thư mục được tích hợp vào hệ thống. [nsswitch.conf(5)](https://man7.org/linux/man-pages/man5/nsswitch.conf.5.html)

Vì thế, hai câu hỏi sau khác nhau:

- “Tệp `/etc/passwd` đang chứa những dòng nào?” là câu hỏi về dữ liệu cục bộ.
- “Hệ thống hiện tra được tài khoản `lan` như thế nào?” là câu hỏi về cơ sở dữ liệu danh tính đang dùng.

Dùng `getent` để tra cứu theo cơ chế NSS:

```bash
getent passwd lan
getent passwd 1001
getent group developers
getent group 2400
```

Ở hai lệnh `passwd`, khóa là tên hoặc UID. Ở hai lệnh `group`, khóa là tên nhóm hoặc GID. Các số ở đây thuộc bộ dữ liệu minh họa; khi thực hành hãy dùng giá trị có trên máy của bạn. [getent(1)](https://man7.org/linux/man-pages/man1/getent.1.html)

Có thể bỏ khóa để yêu cầu liệt kê:

```bash
getent passwd
getent group
```

Tuy nhiên, một số nguồn không hỗ trợ hoặc không cho phép liệt kê đầy đủ. Việc một tài khoản không xuất hiện trong kết quả liệt kê chưa đủ chứng minh phép tra trực tiếp theo tên cũng thất bại. Khi đã biết đối tượng cần kiểm tra, nên tra trực tiếp.

Nếu không có kết quả, cần xem xét cả tên đã nhập, nguồn danh tính, kết nối và tình trạng dịch vụ tra cứu. Không tự tạo tài khoản cục bộ trùng tên chỉ vì một lần tra cứu không trả về dữ liệu.

## 7. Tài khoản hệ thống, tài khoản dịch vụ và tài khoản đăng nhập

Đây là cách phân loại theo mục đích quản trị, không phải ba loại đối tượng hoàn toàn tách biệt trong nhân Linux.

| Cách gọi | Mục đích thường gặp | Đặc điểm thường gặp | Điểm cần xác nhận |
|---|---|---|---|
| Tài khoản dùng để đăng nhập | Gắn hoạt động với một người hoặc vai trò vận hành | Có phương thức xác thực, môi trường làm việc, thư mục nhà và shell phù hợp | Những dịch vụ nào cho phép đăng nhập, có quyền gì sau đăng nhập |
| Tài khoản hệ thống | Phục vụ các chức năng của hệ điều hành và phần mềm | Có thể được tạo sẵn hoặc do gói phần mềm tạo | Thành phần nào sử dụng và có cần giữ ổn định UID/GID không |
| Tài khoản dịch vụ | Gắn tiến trình và dữ liệu với một ứng dụng cụ thể | Thường không cần shell tương tác; có thư mục dữ liệu riêng | Dịch vụ nào chạy dưới danh tính này và truy cập những tài nguyên nào |

Tài khoản dịch vụ thường là một trường hợp của tài khoản hệ thống. Trong quản trị thực tế cũng có tài khoản tự động hóa do tổ chức tạo ở dải UID thường dùng cho người; số UID không thay thế được việc xác minh mục đích.

Một máy mới cài có nhiều tài khoản hệ thống là điều bình thường. Không thể kết luận mỗi dòng trong cơ sở dữ liệu người dùng là một người đang làm việc trên máy, cũng không nên xóa tài khoản lạ chỉ vì chưa nhận ra tên. Ubuntu phân biệt những tài khoản hệ thống cài sẵn, tài khoản hệ thống do phần mềm tạo và các tài khoản phục vụ người dùng trong tài liệu [User management](https://ubuntu.com/server/docs/how-to/security/user-management/).

### Vì sao cần danh tính riêng cho dịch vụ?

Giả sử Catalog API có UID riêng và sở hữu thư mục dữ liệu riêng. Khi quan sát tiến trình hoặc tệp, quản trị viên có thể liên hệ tài nguyên với dịch vụ. Quyền truy cập cũng có thể được giới hạn theo nhu cầu ứng dụng, thay vì buộc dịch vụ dùng cùng danh tính với người vận hành.

Nếu hai dịch vụ cùng dùng một UID, cơ chế quyền sở hữu theo UID sẽ không phân biệt chúng thành hai người dùng khác nhau. Tên tiến trình khác nhau không tự tạo ra ranh giới danh tính. Mức cách ly thực tế còn phụ thuộc cấu hình quyền và các cơ chế khác của hệ thống.

### Shell `nologin` không làm tài khoản mất khả năng chạy tiến trình

`/usr/sbin/nologin` là chương trình thường được dùng thay shell để từ chối truy cập đăng nhập theo đường chạy shell đó. [nologin(8)](https://man7.org/linux/man-pages/man8/nologin.8.html)

Một trình quản lý dịch vụ có thể thiết lập UID/GID rồi chạy trực tiếp chương trình của ứng dụng, không cần khởi chạy shell đăng nhập. Chẳng hạn, `User=` và `Group=` của systemd xác định danh tính thực thi; các nhóm bổ sung có thể được lấy từ cơ sở dữ liệu và cấu hình dịch vụ. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#User/Group%20Identity)

Vì vậy, dịch vụ Catalog API chạy dưới UID `998` vẫn phù hợp với bản ghi có shell `nologin`. Không có mâu thuẫn giữa “không dành cho đăng nhập shell” và “đang sở hữu tiến trình ứng dụng”.

## 8. Dải UID/GID là quy ước cấp phát có thể cấu hình

Trong tài liệu `adduser.conf` của Ubuntu 26.04 LTS, các dải mặc định cấp phát động được mô tả như sau:

| Đối tượng do `adduser`/`addgroup` cấp phát | Dải mặc định được tài liệu nêu |
|---|---|
| Người dùng hệ thống | UID `100–999` |
| Người dùng không phải hệ thống | UID `1000–59999` |
| Nhóm hệ thống | GID `100–999` |
| Nhóm không phải hệ thống | GID `1000–59999` |

Đây là cấu hình của công cụ trong phiên bản được nêu, có thể thay đổi bởi quản trị viên. Nó không mô tả mọi ID dành riêng, mọi tài khoản cài sẵn hoặc mọi cách tạo tài khoản. [adduser.conf(5), Ubuntu 26.04 LTS](https://manpages.ubuntu.com/manpages/resolute/man5/adduser.conf.5.html)

Nếu gặp UID `998`, bạn có một dấu hiệu phù hợp với tài khoản hệ thống trong cấu hình thông dụng. Nếu gặp UID `1001`, bạn có một dấu hiệu phù hợp với tài khoản không phải hệ thống. Cả hai đều là điểm bắt đầu để điều tra, không phải chứng cứ quyết định mục đích hoặc quyền hạn.

Các ngưỡng này cũng không phải thang bậc quyền lực. UID `1000` không mạnh hơn UID `2000`; UID `998` không tự có quyền quản trị. Quyền truy cập phụ thuộc danh tính và chính sách gắn với nó, không phải số lớn hay nhỏ.

Khi cần đối chiếu quy ước trên máy đang dùng, đọc tài liệu cài tại máy:

```bash
man 5 adduser.conf
man 8 adduser
```

Không thay đổi dải cấp phát để làm cho các ví dụ trong bài khớp với máy thực hành.

## 9. UID 0, root và quyền quản trị trên Ubuntu

UID `0` là định danh đặc biệt của tài khoản siêu người dùng, thông thường mang tên `root`. Tên gọi và giá trị số cần được phân biệt: đặt tên một tài khoản là `admin` không tự cấp quyền root; GID `0` cũng không đồng nghĩa UID `0`.

Trên Linux, quyền đặc biệt còn được phân chia qua capabilities. Vì vậy không nên diễn đạt quyền root thành “luôn làm được mọi việc trong mọi hoàn cảnh”; vẫn cần xét các giới hạn và cơ chế kiểm soát của môi trường. [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html)

Theo cấu hình mặc định thông dụng của Ubuntu, mật khẩu của `root` bị khóa để không đăng nhập trực tiếp bằng mật khẩu đó. Tài khoản `root` vẫn tồn tại và người được ủy quyền dùng `sudo` để thực hiện công việc quản trị. [Ubuntu: User management](https://ubuntu.com/os/docs/latest/how-to/security/user-management/)

Một người có UID `1001` và được chính sách `sudo` cho phép vẫn là người dùng UID `1001` trong các lệnh thông thường. Quyền thực thi lệnh quản trị được xét khi họ yêu cầu thao tác đó. Việc nằm trong nhóm mang tên `sudo` là dữ kiện về nhóm; quyền được cấp cụ thể cần đối chiếu chính sách thực tế.

Có thể quan sát tài khoản UID `0` bằng lệnh chỉ đọc:

```bash
getent passwd 0
```

Không cần đổi mật khẩu root hoặc mở phiên root để học cách đọc UID/GID.

## 10. Có tài khoản, xác thực được và được phép làm việc là ba câu hỏi khác nhau

| Câu hỏi | Ý nghĩa | Ví dụ |
|---|---|---|
| Danh tính có được tra cứu không? | Hệ thống có ánh xạ tên thành UID/GID và thông tin liên quan không? | `getent passwd lan` trả một bản ghi |
| Xác thực có thành công không? | Một phương thức được chấp nhận có chứng minh được người yêu cầu là ai không? | Dịch vụ kiểm tra mật khẩu hoặc khóa SSH |
| Hành động có được cho phép không? | Chính sách có cho phép đăng nhập, chạy lệnh hoặc truy cập tài nguyên không? | Quyền của tệp, chính sách dịch vụ, chính sách `sudo` |

Một bản ghi có shell `/bin/bash` chỉ là một phần của dữ liệu môi trường. Nó không khẳng định mật khẩu hợp lệ, khóa SSH được chấp nhận hoặc chính sách cho phép phiên đăng nhập.

**Khóa mật khẩu** cũng không đồng nghĩa vô hiệu hóa mọi cách dùng tài khoản. Tài liệu `passwd` nêu rõ khóa mật khẩu không tự vô hiệu hóa tài khoản và một phương thức khác như khóa SSH vẫn có thể được dùng; kết quả cụ thể còn phụ thuộc dịch vụ và chính sách của máy. [passwd(1)](https://man7.org/linux/man-pages/man1/passwd.1.html)

Đồng thời, khóa mật khẩu không tự kết thúc các tiến trình đã chạy. Tài khoản dịch vụ không có mật khẩu dùng được vẫn có thể là danh tính hợp lệ cho tiến trình do trình quản lý dịch vụ khởi chạy.

Khi đọc báo cáo “tài khoản đã khóa”, hãy làm rõ đó là khóa mật khẩu, đặt shell không đăng nhập, giới hạn dịch vụ hay một biện pháp khác. Những biện pháp này tác động đến các đường sử dụng khác nhau.

## 11. Thực hành chỉ đọc trên Ubuntu

### Chuẩn bị

Mở terminal trên Ubuntu và dùng tài khoản hiện có. Các lệnh dưới đây không cần `sudo` trong môi trường thông thường. Kết quả mẫu trong bài là dữ liệu minh họa; tên, số, nhóm và đường dẫn trên máy bạn có thể khác.

Không dán các bản ghi giả định vào `/etc/passwd` hoặc `/etc/group`. Chúng chỉ là dữ liệu để học cách đọc.

### Bước 1: xem danh tính của tiến trình hiện tại

```bash
id
id -u
id -un
id -g
id -gn
id -G
id -Gn
```

| Lệnh | Nội dung quan sát |
|---|---|
| `id` | Thông tin tổng hợp của tiến trình đang chạy lệnh khi không truyền tên người dùng |
| `id -u` | UID hiệu lực |
| `id -un` | Tên tương ứng UID hiệu lực, nếu phân giải được |
| `id -g` | GID hiệu lực |
| `id -gn` | Tên tương ứng GID hiệu lực, nếu phân giải được |
| `id -G` | Các GID được báo cáo, gồm nhóm chính và các nhóm bổ sung theo trường hợp thông thường |
| `id -Gn` | Các tên nhóm thay cho số, nếu phân giải được |

Các tùy chọn cơ bản này được mô tả trong [id(1)](https://man7.org/linux/man-pages/man1/id.1.html). Đọc `man id` trên máy nếu cần đối chiếu phiên bản triển khai đang cài. Không dựa vào thứ tự hiển thị các nhóm bổ sung để suy ra mức ưu tiên hoặc quyền cao thấp.

Ghi nhận UID, GID và những nhóm xuất hiện. Bạn chưa cần suy đoán quyền quản trị từ tên nhóm.

### Bước 2: tra cứu bản ghi bằng số vừa quan sát

```bash
getent passwd "$(id -u)"
getent group "$(id -g)"
```

Trong Bash, `$(...)` lấy đầu ra của lệnh bên trong làm đối số cho lệnh bên ngoài. Dấu ngoặc kép giữ kết quả thành một đối số.

Ở dòng người dùng, xác định bảy trường. Đối chiếu trường thứ ba với UID vừa xem và trường thứ tư với nhóm chính được cấu hình cho tài khoản. Trong phiên thông thường chúng thường phù hợp; nếu khác, giữ lại sự khác biệt để điều tra lớp tiến trình và lớp dữ liệu, không sửa bản ghi ngay.

Nếu một lệnh không trả kết quả, ghi lại phép tra nào thất bại. Tiến trình có thể vẫn đang chạy dù nguồn tên hiện tại không trả được bản ghi cho UID/GID của nó.

### Bước 3: so sánh tra cứu theo tên với tiến trình hiện tại

Nếu `id -un` đã trả về tên hợp lệ, dùng tên đó trong lệnh sau. Ví dụ máy của bạn có tên `lan`:

```bash
id
id lan
```

Dòng đầu xem danh tính tiến trình hiện tại; dòng sau hỏi thông tin của tài khoản được chỉ định. Nếu khác nhau, ghi rõ nhóm nào chỉ có trong một kết quả. Không kết luận ngay rằng công cụ lỗi.

### Bước 4: đối chiếu tên và số trên cùng một đối tượng

```bash
ls -ld "$HOME"
ls -ldn "$HOME"
stat -c 'path=%n uid=%u user=%U gid=%g group=%G' "$HOME"
```

Tùy chọn `-d` yêu cầu `ls` hiển thị chính thư mục thay vì liệt kê nội dung của nó; `-n` yêu cầu thông tin chủ sở hữu và nhóm bằng số. Với `stat`, `%u`/`%g` là UID/GID, `%U`/`%G` là tên tương ứng. [stat(1)](https://man7.org/linux/man-pages/man1/stat.1.html)

Quan sát xem UID/GID của thư mục nhà có khớp tài khoản không. Đây là phép đối chiếu, không phải khẳng định mọi thư mục nhà bắt buộc có cùng một cách gán nhóm.

Nếu `$HOME` không tồn tại hoặc lệnh báo không truy cập được, giữ lại thông báo. Đừng tạo thư mục hoặc đổi quyền sở hữu trong bài thực hành này.

### Bước 5: quan sát một tài khoản dịch vụ nếu có

Ubuntu có thể có tài khoản `www-data`. Thử tra cứu trực tiếp:

```bash
getent passwd www-data
id www-data
```

Nếu tìm thấy, đọc UID, GID chính, thư mục nhà và shell được khai báo. Nếu không tìm thấy, ghi nhận “máy này hiện không tra được tài khoản đó”; bạn không cần cài thêm phần mềm hoặc tự tạo tài khoản để hoàn thành bài.

Một bản ghi không chứng minh dịch vụ tương ứng đang chạy. Ngược lại, tài khoản có shell `nologin` không có nghĩa nó không thể sở hữu tiến trình.

### Kết quả cần tự ghi nhận

Bạn hoàn thành phần quan sát khi có thể trả lời:

1. UID và GID hiệu lực trong terminal là bao nhiêu?
2. Bản ghi người dùng hiện được tra cứu có nhóm chính nào?
3. `id -G` đang báo những GID nào?
4. Tên và số sở hữu của thư mục nhà tương ứng thế nào?
5. Bạn đã phân biệt được quan sát tiến trình với tra cứu tài khoản chưa?

Không cần các số trên máy trùng bộ dữ liệu mẫu.

## 12. Bài tập đọc dữ liệu: dịch vụ và nhóm dùng chung

### Đề bài

Đây là một tình huống giả định độc lập, không yêu cầu tạo tài khoản trên máy. Mọi dữ kiện cần dùng được cung cấp bên dưới.

Nguồn tài khoản trả về:

```text
lan:x:1001:1001:Lan Nguyen:/home/lan:/bin/bash
minh:x:1002:1002:Minh Tran:/home/minh:/bin/bash
catalog-api:x:998:998:Catalog API:/var/lib/catalog-api:/usr/sbin/nologin
```

Nguồn nhóm trả về:

```text
lan:x:1001:
minh:x:1002:
catalog-api:x:998:
reports:x:2401:lan,catalog-api
```

Một tiến trình của Lan có UID/filesystem UID `1001`, GID/filesystem GID `1001` và nhóm bổ sung `2401`. Tiến trình của Minh có các UID tương ứng là `1002`, các GID tương ứng là `1002` và không có nhóm bổ sung. Một tiến trình Catalog API có các UID tương ứng là `998`, các GID tương ứng là `998` và nhóm bổ sung `2401`.

Tệp dữ liệu có thông tin:

```text
-rw-r----- 1 998 2401 4096 Dec 15 10:00 /srv/reports/daily.csv
```

Giả sử cả ba tiến trình đều có quyền đi qua các thư mục cha. Không có ACL mở rộng, capabilities đặc biệt, cơ chế MAC hay lớp hạn chế bổ sung tác động đến thao tác đang hỏi. Tệp có quyền `rw-` cho chủ, `r--` cho nhóm và `---` cho người khác.

Hãy trả lời trước khi xem phần tự đối chiếu:

1. UID và GID chính của `catalog-api` là gì?
2. Nhóm chính của Lan là `lan` hay `reports`? Dữ kiện nào chứng minh?
3. Vì sao dòng `lan:x:1001:` không có tên thành viên mà Lan vẫn có nhóm chính đó?
4. Tệp `daily.csv` thuộc người dùng và nhóm nào theo bộ dữ liệu?
5. Theo quyền đã cho, mỗi tiến trình đọc và ghi được tệp không? Vì sao?
6. Shell `nologin` có ngăn trình quản lý dịch vụ chạy Catalog API dưới UID `998` không?
7. Nếu nhóm `reports` được đổi tên nhưng vẫn giữ GID `2401`, GID sở hữu của tệp có tự đổi không?

### Tự đối chiếu

1. `catalog-api` có UID `998`, GID chính `998`. Hai giá trị đến từ trường thứ ba và thứ tư của bản ghi người dùng.
2. Nhóm chính của Lan là `lan`, GID `1001`, vì bản ghi người dùng ghi GID chính `1001`. `reports`, GID `2401`, là nhóm bổ sung trong dữ kiện của tiến trình.
3. Nhóm chính được xác định từ trường GID của bản ghi người dùng; tên không bắt buộc được lặp ở danh sách thành viên cuối bản ghi nhóm.
4. UID sở hữu `998` phân giải thành `catalog-api`; GID sở hữu `2401` phân giải thành `reports`.
5. Catalog API đọc và ghi được vì UID khớp chủ sở hữu và phần quyền chủ là `rw-`. Lan đọc được, không ghi được vì có nhóm `2401` và phần quyền nhóm chỉ là `r--`. Minh không đọc hoặc ghi được vì không khớp chủ, không thuộc nhóm sở hữu và phần quyền người khác là `---`.
6. Không. Khi chạy trực tiếp chương trình dưới UID/GID của dịch vụ, trình quản lý dịch vụ không cần dùng shell đăng nhập `nologin`.
7. Không. Tệp vẫn mang GID `2401`; tên mà công cụ hiển thị có thể thay đổi khi phân giải số đó bằng dữ liệu mới.

Phần quyền ở câu 5 sử dụng các giả định đã cho. Trong tình huống thật, kết quả còn phải xét toàn bộ đường dẫn và những cơ chế kiểm soát đang áp dụng. Quy tắc đối chiếu chủ, nhóm và người khác được trình bày trong [path_resolution(7)](https://man7.org/linux/man-pages/man7/path_resolution.7.html).

## 13. UID/GID khi xóa tài khoản, khôi phục và chuyển dữ liệu

### Tái sử dụng UID có thể nối một danh tính mới với dữ liệu cũ

Giả sử tài khoản cũ `hoa` có UID `1005`. Sau khi bản ghi tài khoản bị xóa, một tệp vẫn mang UID sở hữu `1005`. Về sau, tài khoản mới `khanh` được gán đúng UID đó.

```text
Trước đây: UID 1005 -> hoa
Tệp còn lại: chủ sở hữu UID 1005
Sau này: UID 1005 -> khanh
```

Tên hiển thị cho chủ sở hữu tệp có thể thành `khanh`, dù không ai sửa trực tiếp tệp để chuyển chủ. Theo cơ chế quyền dựa trên UID, danh tính mới có thể được đối chiếu như chủ của dữ liệu cũ. GID được tái sử dụng cũng tạo vấn đề tương tự cho quyền nhóm.

Cách suy luận cần giữ là: quyền sở hữu bằng số tồn tại độc lập với vòng đời của tên tài khoản. Việc quản lý tài khoản và dữ liệu liên quan cần được phối hợp, thay vì chỉ kiểm tra xem tên cũ còn xuất hiện hay không.

### Cùng tên giữa hai máy chưa bảo đảm cùng quyền sở hữu

Xét hai máy độc lập:

| Máy | Tài khoản | UID |
|---|---|---|
| A | `lan` | `1001` |
| B | `lan` | `1050` |
| B | `testuser` | `1001` |

Nếu khôi phục một tệp từ máy A sang máy B bằng phương thức giữ nguyên UID `1001`, máy B có thể hiển thị chủ là `testuser`. Việc người vận hành nhìn thấy cùng tên `lan` trên cả hai máy không làm UID tự khớp.

Ngược lại, nếu dùng phương thức khôi phục ánh xạ theo tên, kết quả có thể khác. Vì vậy, trước khi chuyển dữ liệu cần làm rõ cách công cụ bảo toàn hoặc ánh xạ chủ sở hữu, rồi đối chiếu UID/GID ở nguồn và đích.

Với hệ thống tệp dùng chung, cũng phải biết cơ chế định danh và ánh xạ mà giao thức đang dùng; không nên áp dụng một quy tắc duy nhất cho mọi kiểu lưu trữ mạng. Các ví dụ ở đây mô tả trường hợp giữ nguyên số sở hữu, không khẳng định mọi lần sao chép đều làm như vậy.

Khi điều tra dữ liệu phục hồi, có thể bắt đầu bằng các phép quan sát chỉ đọc:

```bash
ls -ln /duong-dan/tep-can-kiem-tra
getent passwd 1001
getent group 2401
```

Đường dẫn và số ở đây là chỗ cần thay theo tình huống thực tế. Không đổi chủ hàng loạt trước khi biết những ID đó đại diện cho ai ở hệ thống nguồn và hệ thống đích.

## 14. Những kết luận thường bị suy ra quá sớm

| Quan sát | Kết luận chưa đủ căn cứ | Điều cần kiểm tra tiếp |
|---|---|---|
| UID nhỏ hơn `1000` | “Tài khoản này có quyền quản trị” | Danh tính đặc biệt, chính sách quyền và mục đích sử dụng |
| Tên tài khoản là `admin` | “Đây là root” | UID và quyền được ủy quyền thực tế |
| Tài khoản có `/bin/bash` | “Chắc chắn đăng nhập SSH được” | Phương thức xác thực và chính sách dịch vụ |
| Tài khoản có `nologin` | “Không thể chạy tiến trình nào” | Cách tiến trình được khởi chạy và danh tính được thiết lập |
| Trường thành viên nhóm rỗng | “Nhóm không có người dùng nào” | GID chính trong dữ liệu người dùng và phép tra cứu nhóm đầy đủ |
| `id lan` có nhóm mới | “Mọi tiến trình của Lan đã có nhóm đó” | Danh sách nhóm của chính phiên hoặc tiến trình đang gặp lỗi |
| Chủ sở hữu hiện bằng số | “Tệp chắc chắn bị hỏng” | Tra cứu ID, lịch sử tài khoản, nguồn dữ liệu và tình trạng dịch vụ tên |
| Hai máy đều có người tên `lan` | “Có thể giữ nguyên số sở hữu mà không cần đối chiếu” | UID/GID và cơ chế ánh xạ trong thao tác chuyển dữ liệu |

Khi thực hành quản trị Linux, thói quen hữu ích là ghi rõ mỗi kết luận dựa trên bản ghi tài khoản, danh tính tiến trình hay metadata của tệp. Từ đó bạn mới chọn được bước kiểm tra tiếp theo và tránh sửa nhầm lớp dữ liệu.
