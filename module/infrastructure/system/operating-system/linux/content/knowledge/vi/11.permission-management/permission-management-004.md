# Umask và quyền mặc định của tệp, thư mục mới

Hai chương trình chạy bằng cùng một tài khoản có thể tạo tệp với quyền khác nhau. Một terminal tạo tệp `0644`, trong khi dịch vụ tạo tệp `0600`; một thư mục mới có `0750` dù tệp mới cạnh nó chỉ có `0640`. Để giải thích đúng, cần biết chương trình yêu cầu mode nào, tiến trình dùng umask nào và thư mục cha có cơ chế kế thừa ACL hay không.

**Umask** là bộ lọc quyền được lưu trong trạng thái tiến trình. Trong trường hợp không có default ACL, những bit có trong umask bị loại khỏi mode mà chương trình yêu cầu khi tạo đối tượng mới. Nó không phải quyền được cấp sẵn cho tệp, cũng không phải một phép đổi quyền hàng loạt.

Bài học dùng Ubuntu và Bash làm môi trường minh họa. Những phép tính cơ bản dưới đây xét chín bit `rwx` thông thường và giả định không có default ACL trên thư mục cha, trừ phần nêu rõ ngoại lệ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Đọc, đặt và kiểm tra umask của một phiên Bash.
- Tính quyền ban đầu từ mode yêu cầu bằng phép lọc bit.
- Giải thích vì sao tệp thông thường mới thường không có quyền thực thi.
- Phân biệt umask với `chmod` và quyền của thư mục cha.
- Áp dụng umask trong một tác vụ giới hạn mà không đổi ngược shell cha.
- Xác định đúng nơi cấu hình cho phiên đăng nhập, script và dịch vụ.
- Chẩn đoán kết quả khác dự đoán do mode ứng dụng, ACL hoặc việc thay quyền sau khi tạo.

## 1. Ba giá trị cần phân biệt

| Giá trị | Ai quyết định? | Vai trò |
|---|---|---|
| Mode được yêu cầu lúc tạo | Chương trình đang tạo đối tượng | Những quyền chương trình đề nghị cho đối tượng mới |
| Umask | Trạng thái của tiến trình tạo | Loại những bit bị che trong trường hợp áp dụng umask thông thường |
| Mode thực tế sau thao tác | Kết quả tạo, kế thừa và có thể cả bước chỉnh quyền sau đó | Giá trị bạn quan sát trên đối tượng |

Một chương trình tạo tệp có thể yêu cầu `0666`, chương trình khác yêu cầu `0600`. Cùng umask `0022` không làm hai yêu cầu đó trở thành cùng mode.

Trong giao diện tạo tệp như `open`, mode được dùng cho đối tượng mới; khi không có default ACL, quyền được tạo bằng mode yêu cầu kết hợp với umask. [open(2)](https://man7.org/linux/man-pages/man2/open.2.html)

Sơ đồ cơ bản:

```text
Mode mà chương trình yêu cầu
             |
             | bỏ các bit có trong umask của tiến trình
             v
Mode ban đầu của đối tượng mới
             |
             | chương trình có thể còn thay quyền sau khi tạo
             v
Mode bạn quan sát
```

Không suy ngược một umask duy nhất từ một tệp đang tồn tại. Tệp đó có thể đã được tạo bởi chương trình khác, với mode riêng, ở thời điểm khác hoặc đã qua `chmod`.

## 2. Đọc umask trong Bash

Trong terminal Bash:

```bash
umask
umask -S
```

Ví dụ đầu ra:

```text
0027
u=rwx,g=rx,o=
```

Dòng đầu là mặt nạ dạng bát phân. Dòng thứ hai biểu diễn các bit không bị che theo dạng ký hiệu. Nó không khẳng định mọi tệp được tạo ra sẽ có mode `0750`.

Bash hỗ trợ xem mask khi không truyền mode, xem dạng ký hiệu bằng `-S` và đặt mode khi có đối số. [bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html)

### Đặt umask hiện tại

```bash
umask 027
```

Trong Bash, đối số số của `umask` được hiểu là bát phân. Kết quả hiển thị có thể thêm số `0` đầu thành `0027`.

Các bit được hiểu theo lớp owner, group và others:

| Chữ số | Bit có thể biểu diễn |
|---|---|
| `4` | Đọc |
| `2` | Ghi |
| `1` | Thực thi hoặc tìm kiếm |
| Tổng các bit | Những quyền bị che bởi chữ số mask |

Ví dụ `027`:

- Owner: `0`, không che bit nào.
- Group: `2`, che quyền ghi.
- Others: `7`, che cả đọc, ghi, thực thi/tìm kiếm.

Những số trong mask là **quyền bị bỏ**, khác cách đọc một mode như `0750` là quyền đang có.

### Lưu và khôi phục trong một phiên

Nếu cần thử trực tiếp trên shell hiện tại:

```bash
saved_umask=$(umask)
umask 077

# Thực hiện tác vụ cần dùng mask này.

umask "$saved_umask"
unset saved_umask
```

Đây là thay đổi trạng thái shell, không chỉ đặt một biến môi trường. Viết `UMASK=0077` vào môi trường không tự gọi cơ chế umask của nhân Linux; nó chỉ có tác dụng nếu một chương trình cụ thể được thiết kế để đọc biến đó.

Với tác vụ ngắn, phần thực hành sẽ dùng shell con để tránh quên khôi phục trạng thái của phiên chính.

## 3. Công thức đúng: lọc bit, không trừ số học

Trong trường hợp không có default ACL, với chín bit quyền thông thường:

```text
quyền ban đầu = mode yêu cầu AND (NOT umask)
```

Nếu giới hạn rõ vào chín bit:

```text
quyền ban đầu = mode yêu cầu & (~umask & 0777)
```

Umask loại những bit được đặt trong nó; không bật thêm bit mà mode yêu cầu chưa có. Cơ chế che các bit được mô tả trong [umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html).

Cách tính bằng ký hiệu thường dễ hiểu hơn công thức:

```text
Mode yêu cầu:          rw- rw- rw-     0666
Những bit umask che:   --- -w- rwx     0027
Kết quả:               rw- r-- ---     0640
```

Ở group, `rw-` bị bỏ `w` nên còn `r--`. Ở others, tất cả quyền được yêu cầu đều bị che.

Với thư mục được yêu cầu `0777`:

```text
Mode yêu cầu:          rwx rwx rwx     0777
Những bit umask che:   --- -w- rwx     0027
Kết quả:               rwx r-x ---     0750
```

### Vì sao phép trừ có lúc trông đúng?

Với `0666` và `0022`, phép trừ bát phân cho ra `0644`, trùng kết quả lọc bit. Nhưng đó không phải quy tắc tổng quát.

Ví dụ phản chứng:

```text
Mode yêu cầu:          rw- rw- rw-     0666
Umask:                --- --x --x     0011
Kết quả lọc bit:       rw- rw- rw-     0666
```

Mode yêu cầu không có bit thực thi, nên che các bit thực thi không làm thay đổi gì. Phép trừ `0666 - 0011` sẽ cho `0655`, sai với cơ chế umask và còn gợi ra những bit thực thi vốn chưa được yêu cầu.

Một ví dụ khác:

```text
Mode yêu cầu: 0640
Umask:        0022
Kết quả:      0640
```

Các bit group-write và others-write mà mask che vốn không có trong `0640`. Umask không tiếp tục “trừ” quyền đọc hoặc quyền khác để bù.

Quy tắc tự kiểm tra: trong mô hình này, kết quả phải là một tập con các bit của mode yêu cầu. Nếu phép tính sinh ra quyền mới, cách tính đã sai.

## 4. Vì sao tệp thường bắt đầu từ `0666` còn thư mục từ `0777`?

Nhiều thao tác tạo tệp dữ liệu thông thường yêu cầu `0666`, tức `rw-rw-rw-`, trước khi bị lọc. Chúng không yêu cầu thực thi. Tạo thư mục thông thường thường yêu cầu `0777` vì thư mục cần search để đi qua và dùng tên bên trong.

Đó là những yêu cầu phổ biến của chương trình, không phải hai hằng số bắt buộc cho mọi ứng dụng. Lệnh gọi `mkdir` cũng nhận mode do chương trình truyền vào và áp dụng umask theo trường hợp thông thường. [mkdir(2)](https://man7.org/linux/man-pages/man2/mkdir.2.html)

Với umask `0000`:

- Tệp được yêu cầu `0666` vẫn chỉ có `0666`.
- Thư mục được yêu cầu `0777` có `0777`.

Mask không tự làm tệp có `x`. Một script vừa được tạo bằng phép chuyển hướng thường vẫn cần được cấp quyền thực thi riêng nếu muốn chạy trực tiếp.

Ngược lại, chương trình có thể tạo tệp chỉ yêu cầu `0600` để giữ dữ liệu riêng. Umask `0000` không mở quyền group hoặc others cho yêu cầu đó.

## 5. Một số umask thường gặp và hệ quả

Bảng xét tệp yêu cầu `0666`, thư mục yêu cầu `0777` và không có default ACL:

| Umask | Tệp mới | Dạng ký hiệu của tệp | Thư mục mới | Dạng ký hiệu của thư mục |
|---|---|---|---|---|
| `0000` | `0666` | `rw-rw-rw-` | `0777` | `rwxrwxrwx` |
| `0002` | `0664` | `rw-rw-r--` | `0775` | `rwxrwxr-x` |
| `0022` | `0644` | `rw-r--r--` | `0755` | `rwxr-xr-x` |
| `0027` | `0640` | `rw-r-----` | `0750` | `rwxr-x---` |
| `0077` | `0600` | `rw-------` | `0700` | `rwx------` |

Cách chọn phải dựa vào nhu cầu chia sẻ:

- `0077` phù hợp khi muốn các đối tượng mới thông thường chỉ có quyền của owner.
- `0027` có thể phù hợp khi owner cần ghi, nhóm cần đọc hoặc đi qua, và others không được cấp quyền.
- `0002` có thể phục vụ một nhóm làm việc cùng chỉnh sửa, nếu nhóm sở hữu và quyền các thư mục đã được tổ chức đúng.

Không có một mask tối ưu cho mọi dữ liệu và mọi ứng dụng. Chọn mask quá mở có thể cấp quyền ngoài nhu cầu; chọn quá chặt có thể làm job hoặc thành viên nhóm không truy cập được dữ liệu cần dùng.

### Umask không chọn nhóm sở hữu

`0002` không tự đưa tệp vào một nhóm làm việc cụ thể. Nó chỉ giữ lại các bit group mà chương trình đã yêu cầu. GID sở hữu còn phụ thuộc danh tính tiến trình và cơ chế kế thừa của thư mục hoặc hệ thống tệp.

Ví dụ, tệp `0664` nhưng thuộc nhóm riêng chỉ có người tạo vẫn chưa đạt mục tiêu để cả nhóm dự án cùng sửa. Muốn chia sẻ, cần thiết kế đồng thời nhóm, quyền thư mục, umask và cách ứng dụng tạo hoặc thay thế tệp.

## 6. Phạm vi umask là tiến trình và các tiến trình kế thừa

Umask không phải thuộc tính nằm trong inode của thư mục, cũng không phải một giá trị toàn hệ thống mà mọi tiến trình tự dùng chung.

Tiến trình con được tạo bằng `fork` kế thừa umask của cha; việc thay chương trình bằng `execve` không tự xóa giá trị đó. [umask(2)](https://man7.org/linux/man-pages/man2/umask.2.html)

Sơ đồ:

```text
Shell A: umask 0022
        |
        +--> chương trình được chạy từ A nhận 0022
        |
        +--> shell con B nhận 0022
                 |
                 | B đổi thành 0077
                 v
             chương trình chạy từ B nhận 0077

Shell A vẫn giữ giá trị riêng của A.
```

Đổi mask trong một terminal không tự sửa trạng thái của terminal khác hoặc dịch vụ đã chạy từ trước.

### Giới hạn trong shell con

```bash
(
    umask 077
    # Những lệnh ở đây dùng trạng thái của shell con.
)
```

Sau khi khối kết thúc, mask của shell cha vẫn như trước. Dữ liệu được tạo bên trong vẫn giữ quyền đã được gán lúc tạo; chỉ trạng thái shell con chấm dứt.

Một script có lệnh `umask` thay đổi tiến trình đang chạy script và những chương trình con của nó. Chạy script như một tiến trình con không đổi ngược mask của terminal cha. Nếu nạp script vào shell hiện tại bằng `.` hoặc `source` thì tác động khác, vì mã thực thi ngay trong ngữ cảnh shell hiện tại.

### Xem mask của một tiến trình trên Linux

Tệp `/proc/<PID>/status` có trường `Umask` dạng bát phân. Ví dụ quan sát shell chính hiện tại trong Bash:

```bash
sed -n '/^Umask:/p' "/proc/$$/status"
```

Để xem một dịch vụ, dùng PID đã xác định thay vì lấy mask của terminal làm đại diện. Ý nghĩa trường `Umask` được mô tả trong [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html).

Đọc procfs còn phụ thuộc quyền quan sát và trạng thái tiến trình. PID có thể kết thúc hoặc thay đổi giữa các lần kiểm tra; nếu không tìm thấy, xác nhận lại PID thay vì kết luận dịch vụ không có umask.

## 7. Umask không sửa tệp đã có và không khóa thay đổi về sau

So sánh:

| Thao tác | Tác động của umask |
|---|---|
| Tạo một tệp mới | Có thể lọc mode ban đầu theo cơ chế đang áp dụng |
| Mở tệp đã tồn tại để nối nội dung | Không tự đặt lại mode theo mask mới |
| `touch` một tệp đã tồn tại | Không tự thu hẹp mode theo umask hiện tại |
| `chmod` trên tệp đang có | Đặt hoặc sửa mode theo thao tác riêng; không phải tạo lại |
| Đổi tên trong cùng hệ thống tệp | Không tự tính lại mode chỉ vì đường dẫn thay đổi |
| Ứng dụng tạo tệp tạm rồi thay thế tên cũ | Có đối tượng mới tham gia; cần xem cách ứng dụng đặt quyền |

Ví dụ, tệp đang có `0644` không thành `0600` chỉ vì bạn chạy `umask 077` rồi mở hoặc ghi nối vào nó.

Umask cũng không phải một chính sách bắt buộc ngăn owner cấp quyền lại. Một chương trình hoặc chủ sở hữu có thể thực hiện `chmod` sau khi tạo nếu được phép. Nếu cần ràng buộc mạnh hơn, phải thiết kế các cơ chế kiểm soát phù hợp; không dùng umask như lời bảo đảm rằng dữ liệu không bao giờ có thể được chia sẻ.

## 8. Ngoại lệ quan trọng: default ACL của thư mục cha

Nếu thư mục cha có **default ACL**, Linux sử dụng ACL được kế thừa để hình thành quyền của đối tượng mới; cơ chế umask thông thường không được áp dụng như một lớp lọc độc lập thứ hai. Những quyền không có trong mode yêu cầu vẫn bị loại khỏi kết quả kế thừa. [acl(5)](https://man7.org/linux/man-pages/man5/acl.5.html)

Vì vậy, không áp dụng máy móc công thức `0666 & ~umask` ở mọi thư mục.

Ví dụ giả định thư mục cha có default ACL cơ bản:

```text
default:user::rwx
default:group::rwx
default:other::---
```

Một chương trình yêu cầu tạo tệp `0666` có thể nhận quyền `0660` theo ACL đó, dù umask tiến trình là `0077`. Các bit `x` vẫn không được thêm vào tệp vì mode yêu cầu không có chúng.

Đây là ví dụ về nguồn quyết định quyền, không phải yêu cầu triển khai ACL. Khi kiểm tra một thư mục thật:

```bash
getfacl -p /duong-dan/thu-muc-cha
```

Các dòng bắt đầu `default:` là dữ kiện cần chú ý. ACL access của thư mục và default ACL có vai trò khác nhau: một loại kiểm soát truy cập thư mục hiện tại, loại kia tham gia khởi tạo ACL cho đối tượng mới.

Nếu tệp có ACL mở rộng, bộ bit group hiển thị bởi công cụ có thể tương ứng với ACL mask thay vì diễn tả đầy đủ quyền của riêng nhóm sở hữu. Không chỉ đọc ba chữ số mode rồi kết luận ai được truy cập.

## 9. Vì sao quyền thực tế có thể chặt hơn hoặc khác dự đoán?

### Chương trình yêu cầu ít quyền hơn

Một tiện ích tạo tệp tạm có thể chỉ yêu cầu owner-read và owner-write. Với mask `0022`, kết quả vẫn có thể là `0600` vì chương trình không yêu cầu group-read hay others-read.

Tài liệu `mktemp` mô tả tệp được tạo với quyền cho owner, thư mục với quyền tương ứng cho owner, trừ các hạn chế của umask. [mktemp(1)](https://man7.org/linux/man-pages/man1/mktemp.1.html)

Không dùng một tệp tạm tạo bằng công cụ như vậy để chứng minh “umask 022 không hoạt động vì không ra 644”. Trước hết phải biết công cụ đề nghị mode nào.

### Công cụ đặt mode một cách chủ động

Tùy chọn mode của công cụ không nhất thiết chỉ là “truyền mode rồi để umask lọc giống một lần tạo mặc định”.

Ví dụ, `mkdir -m` có ngữ nghĩa đặt mode được chỉ định theo cách công cụ mô tả, khác việc chỉ dựa vào quyền mặc định và umask. Với `mkdir -p`, các thư mục cha còn có quy tắc riêng; không cho rằng một giá trị `-m` áp dụng giống nhau cho mọi thành phần. [mkdir(1)](https://man7.org/linux/man-pages/man1/mkdir.1.html)

Tương tự, `install -m` có nhiệm vụ chép và đặt thuộc tính mode. Đây là hành vi rõ ràng của công cụ, không phải bằng chứng umask đã tự cấp thêm bit. [install(1)](https://man7.org/linux/man-pages/man1/install.1.html)

Khi cần hiểu một kết quả, xem cả tùy chọn command và những bước ứng dụng thực hiện sau tạo.

### Bản chép hoặc dữ liệu khôi phục có thể giữ quyền nguồn

Công cụ sao chép, giải nén hoặc phục hồi có thể bảo toàn quyền từ dữ liệu nguồn hoặc đặt lại mode sau tạo. Cần đọc đúng chế độ đang dùng thay vì suy từ mask của terminal.

Việc sửa một tệp bằng trình soạn thảo cũng có thể là ghi trực tiếp hoặc tạo đối tượng mới rồi thay thế. Khi mode đổi sau mỗi lần lưu, kiểm tra hành vi ứng dụng trước khi chỉnh umask ở nơi không liên quan.

### Không phải mọi hệ thống tệp đều biểu diễn quyền như ext4

Trên một số hệ thống tệp hoặc bộ lưu trữ mạng, quyền còn phụ thuộc cách gắn, ánh xạ danh tính và máy chủ. Bài toán bit trong bài là mô hình cho ngữ cảnh đã nêu, không thay thế tài liệu của mọi kiểu lưu trữ.

## 10. Cấu hình umask ở đúng nơi khởi chạy

### Một phiên tương tác

`umask 027` trong terminal tác động đến chính shell đó và các tiến trình kế thừa được khởi chạy sau đó. Nó không cấu hình lâu dài cho mọi phiên của tài khoản.

Muốn giữ cấu hình cho lần khởi động sau, đặt vào hồ sơ thực sự được shell nạp, theo mục đích:

- Hồ sơ login phù hợp cho chính sách phiên đăng nhập.
- `.bashrc` phù hợp cho những Bash tương tác được tổ chức nạp tệp đó.
- Một wrapper hoặc script phù hợp cho đúng job cần kiểm soát.

Bash login và non-login không tự đọc cùng một tập tệp. Đừng thêm cùng dòng vào nhiều nơi rồi bỏ qua việc một tệp nạp tệp khác hoặc có lệnh umask xuất hiện về sau.

Sau thay đổi, kiểm tra bằng một phiên mới đúng loại và tạo đối tượng thử. Không dùng tệp đã tồn tại làm bằng chứng duy nhất.

### PAM và cấu hình đăng nhập trên Ubuntu

Một phiên đăng nhập có thể nhận umask từ `pam_umask` nếu dịch vụ dùng PAM và module được cấu hình. Module có những nguồn cấu hình như tùy chọn module và `UMASK` trong `/etc/login.defs`; tùy chọn `usergroups` cũng có thể biến đổi các bit nhóm trong điều kiện phù hợp. [pam_umask(8)](https://man7.org/linux/man-pages/man8/pam_umask.8.html)

Do vậy:

- Có dòng `UMASK` trong một tệp không có nghĩa mọi tiến trình đều đang dùng giá trị đó.
- Một shell có thể đặt lại umask sau khi nhận môi trường phiên.
- Những đường đăng nhập hoặc dịch vụ khác nhau cần được đối chiếu riêng.

Bài học không yêu cầu sửa PAM hay chính sách hệ thống. Với nhu cầu vận hành thật, xác định phạm vi và kiểm chứng phiên mới trước khi thay một cấu hình ảnh hưởng nhiều người.

### Script và tác vụ định kỳ

Ví dụ một wrapper có chủ đích:

```sh
#!/bin/sh
umask 027
exec /usr/local/bin/export-report
```

Chương trình trong ví dụ phải là chương trình có thật trong môi trường triển khai. Lệnh `exec` thay shell wrapper bằng chương trình, giữ umask đã đặt, trừ khi chương trình tự đổi lại.

Đối với job được bộ lập lịch gọi, đừng giả định nó tự đọc cùng hồ sơ với terminal cá nhân. Đặt cấu hình ở chính job hoặc môi trường khởi chạy được quản lý, rồi kiểm tra tệp do job thật tạo.

### Dịch vụ systemd

Một đoạn cấu hình minh họa:

```ini
[Service]
UMask=0027
```

`UMask=` đặt mặt nạ tạo tệp cho các tiến trình được unit khởi chạy theo cấu hình. Đây là nơi phù hợp để xác định chính sách khởi chạy của một dịch vụ, thay vì dựa vào umask của người gõ `systemctl`. [systemd.exec](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)

Có thể quan sát cấu hình đã được manager hiểu với unit thực tế đã xác định:

```bash
systemctl show export-report.service -p UMask -p MainPID
```

Đối chiếu thêm trường `Umask` của tiến trình khi cần, vì ứng dụng có thể tự đổi trạng thái sau khởi động. Việc đọc cấu hình unit không chứng minh mọi tệp mới sẽ có một mode cố định; mode yêu cầu, ACL và hành vi ứng dụng vẫn tham gia.

Thay đổi tệp unit hoặc drop-in cần được áp dụng theo quy trình systemd và vòng đời dịch vụ. Một tiến trình đang chạy không tự nhận mask mới chỉ vì tệp cấu hình trên đĩa vừa được sửa.

## 11. Thực hành tạo đối tượng mới với các mask khác nhau

Phần này tạo và xóa một số tệp thử trong một thư mục riêng. Không cần `sudo`. Các nhóm lệnh dùng shell con để mask của phiên chính không bị thay đổi.

Điều kiện để kết quả khớp bảng:

- Thực hành trên hệ thống tệp hỗ trợ quyền Linux thông thường.
- Thư mục thử không có default ACL.
- Các tên mục thử chưa tồn tại.
- Chương trình không bị alias hoặc wrapper thay đổi hành vi liên quan.
- Bạn giữ nguyên biến `lab_root` trong cùng một phiên Bash.

### Bước 1: ghi nhận mask hiện tại và tạo vùng thử

```bash
umask
umask -S

lab_root=$(umask 077; mktemp -d "$HOME/linux-umask.XXXXXX")
printf 'lab_root=%s\n' "$lab_root"
ls -ld -- "$lab_root"
```

Phần command substitution tạo tiến trình/ngữ cảnh con, đặt mask cho việc tạo thư mục thử. Shell chính giữ mask ban đầu.

Chỉ tiếp tục khi lệnh thành công và đường dẫn in ra là một thư mục mới dưới home của bạn. Nếu có công cụ ACL:

```bash
getfacl -p "$lab_root"
```

Nếu có các dòng `default:`, phép thử trong thư mục đó thuộc nhánh ACL, nên không dùng bảng umask thuần để khẳng định kết quả sai. Chọn một vùng thử không có default ACL hoặc phân tích ACL riêng; không xóa chính sách ACL trên thư mục dữ liệu thật để làm ví dụ khớp.

### Bước 2: so sánh `0022`, `0027` và `0077`

Chạy từng khối:

```bash
(
    umask 022
    : > "$lab_root/file-022"
    mkdir -- "$lab_root/dir-022"
)
```

```bash
(
    umask 027
    : > "$lab_root/file-027"
    mkdir -- "$lab_root/dir-027"
)
```

```bash
(
    umask 077
    : > "$lab_root/file-077"
    mkdir -- "$lab_root/dir-077"
)
```

Trong Bash, `:` là lệnh không làm việc hữu hình; phần chuyển hướng tạo tệp mới để làm phép thử. Các tên khác nhau giúp tránh vô tình mở lại một tệp đã tồn tại.

Quan sát:

```bash
stat -c '%a %A %n' \
    "$lab_root/file-022" "$lab_root/dir-022" \
    "$lab_root/file-027" "$lab_root/dir-027" \
    "$lab_root/file-077" "$lab_root/dir-077"
```

Kết quả dự kiến theo điều kiện bài:

| Đối tượng | Mode |
|---|---|
| `file-022` | `0644` |
| `dir-022` | `0755` |
| `file-027` | `0640` |
| `dir-027` | `0750` |
| `file-077` | `0600` |
| `dir-077` | `0700` |

`stat` có thể in `644` thay vì `0644`; hai cách biểu diễn ở đây nói cùng các bit mode.

Kiểm tra lại:

```bash
umask
```

Mask của shell chính phải vẫn như trước các khối thử. Nếu có một cấu hình shell khác tự chạy giữa những lệnh, cần ghi nhận nó khi đối chiếu; bài không giả định mọi phiên đều có cấu hình giống nhau.

### Bước 3: chứng minh không dùng phép trừ

```bash
(
    umask 011
    : > "$lab_root/file-011"
    mkdir -- "$lab_root/dir-011"
)
stat -c '%a %A %n' "$lab_root/file-011" "$lab_root/dir-011"
```

Dự kiến:

- Tệp: `0666` vì mode được yêu cầu không có các bit thực thi mà mask này che.
- Thư mục: `0766` vì group-search và others-search bị che khỏi `0777`.

`0766` không phải đề xuất cho thư mục chia sẻ: thiếu search làm group và others không dùng tên bên trong theo cách thông thường. Mask `0011` ở đây chỉ là phản chứng giúp nhìn thấy phép lọc bit.

### Bước 4: mask mới không sửa mode của tệp cũ

```bash
(
    umask 077
    printf '%s\n' 'appended later' >> "$lab_root/file-022"
    : > "$lab_root/new-after-077"
)
stat -c '%a %A %n' "$lab_root/file-022" "$lab_root/new-after-077"
```

Dự kiến:

- `file-022` vẫn có `0644` vì đó là tệp đã tồn tại, lần này chỉ được mở để ghi nối.
- `new-after-077` có `0600` vì được tạo mới dưới mask `0077`.

Chỉ nhìn dấu `>` hay `>>` chưa đủ để biết có tính mode mới hay không; phải biết đối tượng đích đã tồn tại hay chưa.

### Bước 5: yêu cầu riêng của chương trình

Nếu máy có công cụ `mktemp` theo hành vi đã nêu:

```bash
(
    umask 022
    mktemp "$lab_root/private.XXXXXX"
)
```

Lệnh in đường dẫn của tệp mới. Kiểm tra đúng đường dẫn đó bằng `stat` và ghi nhận mode. Tệp có thể vẫn là `0600` vì yêu cầu ban đầu đã chỉ cấp quyền owner, dù cùng mask `0022` mà phép chuyển hướng trong phần trước tạo `0644`.

Không đổi umask thành `0000` để “sửa” tệp tạm về `0666`. Kết quả riêng tư hơn là lựa chọn của chương trình.

### Bước 6: dọn vùng thử

Nếu đã làm bước tạo tệp `private.XXXXXX`, xóa đúng tệp có đường dẫn vừa được công cụ in ra trước khi xóa thư mục. Không dùng tên template có `XXXXXX` như thể đó là tên thật.

Với những tên cố định đã tạo ở các bước trên:

```bash
rm -- \
    "$lab_root/file-022" \
    "$lab_root/file-027" \
    "$lab_root/file-077" \
    "$lab_root/file-011" \
    "$lab_root/new-after-077"

rmdir -- \
    "$lab_root/dir-022" \
    "$lab_root/dir-027" \
    "$lab_root/dir-077" \
    "$lab_root/dir-011"

rmdir -- "$lab_root"
unset lab_root
```

Nếu bạn bỏ qua một bước, lệnh dọn tương ứng có thể báo tên không tồn tại. Nếu thư mục còn nội dung, kiểm tra chính vùng thử và xác định mục còn lại; không chuyển sang xóa đệ quy một đường dẫn chưa xác minh.

## 12. Bài tập tính quyền

### Đề bài

Mỗi dòng là một lần tạo độc lập. Không có default ACL, không có bước `chmod` sau tạo và chỉ xét chín bit `rwx`. Hãy tính mode ban đầu:

| Mã | Đối tượng | Mode chương trình yêu cầu | Umask |
|---|---|---|---|
| A | Tệp | `0666` | `0027` |
| B | Thư mục | `0777` | `0027` |
| C | Tệp | `0600` | `0002` |
| D | Tệp | `0640` | `0022` |
| E | Tệp | `0666` | `0011` |
| F | Thư mục | `0770` | `0002` |
| G | Tệp | `0660` | `0077` |
| H | Thư mục | `0700` | `0000` |

Trả lời thêm:

1. Có dòng nào được phép bật thêm bit mà mode yêu cầu không có không?
2. Có thể luôn tính bằng phép trừ mode yêu cầu trừ umask không?
3. Dùng `umask 0000` có làm mọi tệp mới có quyền thực thi không?

### Tự đối chiếu

| Mã | Mode kết quả | Giải thích |
|---|---|---|
| A | `0640` | Bỏ group-write và mọi quyền others khỏi `0666` |
| B | `0750` | Bỏ group-write và mọi quyền others khỏi `0777` |
| C | `0600` | Yêu cầu không có others-write để mask loại; không có bit mới được cấp |
| D | `0640` | Hai bit write bị che vốn đã không có trong yêu cầu |
| E | `0666` | Các bit execute bị che vốn chưa được yêu cầu |
| F | `0770` | Others-write đã không có trong yêu cầu |
| G | `0600` | Quyền group bị che hết |
| H | `0700` | Mask không che gì nhưng yêu cầu vẫn chỉ có quyền owner |

Cả ba câu phụ đều cho thấy cùng một nguyên tắc: umask không sinh quyền mới; phép trừ không tổng quát; mask bằng không không tự yêu cầu execute.

## 13. Bài tập phân tích khác biệt giữa terminal và dịch vụ

### Dữ kiện

Đây là tình huống giả định độc lập:

- Terminal của Lan đang có umask `0022`.
- Dịch vụ Export chạy trong một tiến trình riêng với umask `0077`.
- Chương trình Export yêu cầu tạo tệp `0666` và thư mục `0777`.
- Lan đổi umask terminal thành `0002` sau khi dịch vụ đã chạy.
- Không có default ACL, thay đổi umask bên trong Export hoặc bước chỉnh mode sau tạo.
- Tệp `old.csv` của dịch vụ đã có mode `0600` từ trước.
- Tệp `new.csv` và thư mục `batch-new` chưa tồn tại.

### Câu hỏi

1. Export tạo `new.csv` và `batch-new` thì mode là gì?
2. Đổi mask terminal có sửa umask của tiến trình Export đang chạy không?
3. Export ghi nối vào `old.csv` có làm nó thành `0664` theo mask mới của terminal không?
4. Nếu cần thay chính sách tạo mới của Export, phải xác định những gì?
5. Có thể kết luận mask của Export bằng cách chỉ chạy `umask` trong terminal Lan không?

### Tự đối chiếu

1. Export vẫn dùng `0077`, nên tệp mới `0600` và thư mục mới `0700`.
2. Không. Hai tiến trình giữ trạng thái riêng; đổi shell hiện tại không sửa ngược một dịch vụ đang chạy.
3. Không. Đó là tệp cũ và mask terminal cũng không phải mask của Export.
4. Cần xem nơi khởi chạy dịch vụ, cấu hình mask của unit hoặc wrapper, khả năng ứng dụng tự đổi mask và cách áp dụng cấu hình đến tiến trình mới; sau đó kiểm tra một đối tượng mới thật.
5. Không. Phải quan sát cấu hình và trạng thái của tiến trình dịch vụ.

## 14. Bài tập nhận diện nhánh ACL

### Dữ kiện

Một thư mục có default ACL:

```text
default:user::rwx
default:group::rwx
default:other::---
```

Tiến trình có umask `0077`, yêu cầu tạo một tệp `0666`. Không có chỉnh quyền sau tạo hoặc cơ chế đặc biệt khác.

### Câu hỏi

1. Có áp dụng độc lập công thức `0666 & ~0077` rồi coi đó là kết quả đầy đủ không?
2. Kết quả mode cơ bản được dự đoán từ default ACL và mode yêu cầu là gì?
3. Vì sao tệp không có bit execute dù ACL mẫu có các bit đó?

### Tự đối chiếu

1. Không. Có default ACL nên phải xét cơ chế kế thừa ACL.
2. Theo dữ kiện ACL cơ bản này, kết quả là `0660`.
3. Những quyền không được yêu cầu trong mode tạo bị loại; ACL mẫu không làm xuất hiện execute ngoài yêu cầu `0666`.

Bài tập này nhấn mạnh bước nhận diện đúng nguồn quyết định quyền. Không dùng nó để suy ra rằng default ACL luôn tạo một mode duy nhất bất kể ứng dụng yêu cầu gì.

## 15. Chẩn đoán kết quả không khớp dự đoán

| Hiện tượng | Điều nên kiểm tra |
|---|---|
| Umask `022` nhưng tệp là `0600` | Ứng dụng có yêu cầu mode riêng tư hơn không? |
| Đổi mask nhưng tệp cũ không đổi | Đang mở lại tệp có sẵn hay tạo đối tượng mới? |
| Terminal tạo đúng quyền nhưng dịch vụ tạo khác | Tiến trình nào thực sự tạo và nó đang có umask nào? |
| Umask `077` nhưng có quyền group | Thư mục cha có default ACL hoặc ứng dụng đặt lại mode không? |
| Mask trong hồ sơ không xuất hiện ở phiên mới | Tệp hồ sơ có được nạp không, có dòng sau ghi đè không? |
| Bản sao giữ quyền khác bảng | Công cụ có bảo toàn metadata hoặc chỉnh mode sau chép không? |
| Group-write có nhưng người cùng nhóm vẫn không sửa được | Đúng nhóm sở hữu chưa, có search trên đường dẫn và có giới hạn khác không? |
| Thư mục mới thiếu search | Mask đã che bit `x` nào, chương trình yêu cầu mode gì? |
| Cùng đường dẫn nhưng mode đổi sau mỗi lần lưu | Ứng dụng có tạo tệp tạm rồi thay thế không? |

Thứ tự điều tra hiệu quả là: xác định đối tượng có mới thật không, tìm tiến trình tạo, kiểm tra umask của nó, xác định mode yêu cầu, xem default ACL rồi xem bước đặt quyền tiếp theo. Cuối cùng kiểm chứng bằng chính hành vi tạo mới cần sử dụng, với tên và dữ liệu thử riêng.

Umask giúp khởi đầu với quyền phù hợp cho các đối tượng mới. Để kết luận ai được truy cập, vẫn cần xét chủ sở hữu, nhóm, toàn bộ đường dẫn, ACL và những chính sách đang áp dụng.
