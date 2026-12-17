# Setuid, setgid, sticky bit và các rủi ro thường gặp

Ba bit đặc biệt mở rộng mô hình quyền `rwx`, nhưng chúng không phải ba cách “cấp thêm toàn quyền”. Setuid và setgid trên một binary có thể đổi danh tính hiệu lực khi thực thi. Setgid trên thư mục ảnh hưởng group của đối tượng mới. Sticky bit trên thư mục hạn chế xóa hoặc đổi tên mục của người khác, không bảo vệ nội dung khỏi mọi phép ghi.

Bài thuộc chương Phân quyền của module OPERATING_SYSTEM_LINUX, lấy Ubuntu làm môi trường thực hành. Mục tiêu là đọc đúng mode, xác minh tác dụng bằng danh tính thật và nhận ra khi một thiết kế quyền làm mở rộng đặc quyền ngoài dự định.

## 1. Mục tiêu và phạm vi

Sau bài này, bạn cần:

- Đọc được `s`, `S`, `t`, `T` trong đầu ra `ls -l`.
- Chuyển giữa cách biểu diễn bằng số và biểu diễn ký hiệu của ba bit.
- Giải thích setuid/setgid trên binary theo real/effective UID/GID.
- Thiết kế một thư mục nhóm có setgid và hiểu phần việc còn lại của umask/ACL.
- Chứng minh sticky bit chặn một phép xóa nhưng vẫn có thể cho phép ghi nội dung.
- Nhận ra giới hạn do script, mount `nosuid`, `no_new_privs` và ngữ cảnh thực thi.
- Khảo sát các tệp có bit đặc biệt mà không tự xóa bit của những chương trình hệ thống hợp lệ.

Phần lab chính dùng một máy ảo Ubuntu riêng, hệ thống tệp Linux thông thường và tài khoản quản trị thường có quyền sudo. Một phần tùy chọn dùng trình biên dịch C đã có sẵn để tạo chương trình quan sát nhỏ, **không thuộc root**. Không sửa các bit của chương trình hệ thống để thực hành.

Các lệnh trong bài là hướng dẫn cho người học; không phải báo cáo đã chạy trên máy của bạn.

## 2. Ba bit trong mode và cách hiển thị

Mode bát phân thường được viết với một chữ số đặc biệt trước ba chữ số `rwx`:

```text
[đặc biệt][owner][group][others]
```

Ở chữ số đặc biệt:

| Bit | Giá trị | Ký hiệu khi thêm |
| --- | ---: | --- |
| Setuid, SUID | 4, tương ứng 04000 | `u+s` |
| Setgid, SGID | 2, tương ứng 02000 | `g+s` |
| Sticky | 1, tương ứng 01000 | `o+t` |

Có thể cộng các giá trị khi chủ đích dùng nhiều bit: 6 là setuid + setgid; 3 là setgid + sticky. Không phải mọi tổ hợp đều phù hợp với mọi loại đối tượng.

### 2.1. Ví dụ cần đọc cả loại đối tượng

| Mode | Dạng dài minh họa | Cách hiểu chính |
| --- | --- | --- |
| 4755 | `-rwsr-xr-x` | Tệp có setuid, owner cũng có execute |
| 2755 | `-rwxr-sr-x` | Tệp có setgid, group cũng có execute |
| 6755 | `-rwsr-sr-x` | Tệp có cả hai bit ID |
| 1777 | `drwxrwxrwt` | Thư mục cho mọi lớp rwx và có sticky |
| 2770 | `drwxrws---` | Thư mục nhóm có setgid, others không có quyền |
| 3770 | `drwxrws--T` | Thư mục nhóm có cả setgid và sticky |
| 4644 | `-rwSr--r--` | Setuid có mặt nhưng owner không có execute |

Ký tự đầu `-` hoặc `d` rất quan trọng. Cùng một bit setgid nhưng ý nghĩa trên binary và thư mục khác nhau.

### 2.2. Chữ thường và chữ hoa khác nhau ở bit x đi kèm

- `s` ở vị trí execute của owner: setuid và `u+x` cùng có.
- `S` ở vị trí đó: setuid có, `u+x` không có.
- `s`/`S` ở vị trí execute của group tương tự với setgid và `g+x`.
- `t` ở vị trí execute của others: sticky và `o+x` cùng có.
- `T`: sticky có nhưng `o+x` không có.

`T` trên thư mục 3770 không tự là lỗi: members đi qua bằng quyền group, còn others bị loại khỏi thư mục. Ngược lại, `s` không chứng minh chương trình đã chuyển danh tính khi chạy; còn phải xét loại tệp, quyền thực thi, mount và hạn chế của tiến trình.

`S` chỉ cho biết thiếu `x` ở chính lớp owner hoặc group được hiển thị. Phải đọc toàn bộ mode để biết người gọi có được execute qua lớp áp dụng cho mình hay không. Bit đặc biệt không tự cấp quyền execute. [chmod(1)](https://manpages.debian.org/bookworm/coreutils/chmod.1.en.html)

### 2.3. Quan sát bằng tên và bằng số

```bash
ls -ld -- /duong/dan/doi-tuong
stat -c 'type=%F mode=%a owner=%U:%G uid=%u gid=%g path=%n' -- /duong/dan/doi-tuong
```

Dùng `-d` để xem chính thư mục thay vì nội dung của nó. Khi phân tích danh tính, giữ lại UID/GID số, không chỉ tên hiển thị.

## 3. Setuid trên binary: effective UID theo owner của chương trình

Giả sử:

- Người gọi có UID B.
- Binary có owner UID A.
- Binary được gắn setuid và được phép thực thi.
- Không có cơ chế ngăn việc chuyển đặc quyền.
- Chương trình chưa tự thay hoặc bỏ quyền sau khi bắt đầu.

Khi binary được thực thi, effective UID được đặt theo owner A của tệp chương trình. Real UID của người gọi vẫn là B. Tương tự, setgid trên binary đặt effective GID theo group của tệp, còn real GID và nhóm bổ sung không tự được thay thành bộ nhóm của owner. [execve(2)](https://man7.org/linux/man-pages/man2/execve.2.html)

Điều này có hai hệ quả:

1. Setuid không phải một lần đăng nhập hoàn chỉnh vào tài khoản A.
2. Setuid của tệp thuộc một tài khoản thường không tự cho UID 0. Đích là UID owner của tệp, không mặc định root.

Một số chương trình quản trị hệ thống cần một phần quyền cao để thực hiện tác vụ có kiểm soát, chẳng hạn thay thông tin mà người dùng thường không được sửa trực tiếp. Tính an toàn nằm ở toàn bộ thiết kế chương trình, không chỉ ở việc một binary được phép có setuid.

### 3.1. Phải quan sát bên trong đúng chương trình

Chạy `id` trong shell cha sau khi một chương trình setuid kết thúc sẽ vẫn quan sát shell cha. Bit trên binary không đổi danh tính lâu dài của shell đã gọi nó.

Một chương trình cũng có thể chủ động bỏ quyền trước khi làm công việc tiếp theo. Do đó, chỉ thấy mode 4755 hoặc owner root chưa đủ để suy ra mọi lệnh con của chương trình đều chạy với quyền root.

Trong lab tùy chọn, chương trình C chỉ gọi `getuid()`, `geteuid()`, `getgid()`, `getegid()` rồi in kết quả ngay trong chính tiến trình. Cách đó tránh nhầm danh tính của chương trình cần quan sát với danh tính của một shell khác.

### 3.2. Setuid trên thư mục không làm người đi vào thành owner

Trên Linux thông thường, gắn setuid lên thư mục không tạo cơ chế “mọi tệp con mang owner của thư mục” và không đổi UID của người dùng khi họ `cd` vào đó.

Nếu mục tiêu là dữ liệu được tạo dưới tài khoản dịch vụ, hãy điều khiển tài khoản thực thi tạo dữ liệu và thiết kế quyền thư mục. Không dùng setuid trên thư mục như giải pháp kế thừa owner.

## 4. Setgid: phân biệt binary với thư mục

### 4.1. Trên binary

Setgid trên một binary đủ điều kiện làm effective GID thành group sở hữu của binary. Nó không tự đổi UID và không tự thêm mọi nhóm của một tài khoản khác.

Group đặc quyền cũng có thể cho khả năng truy cập dữ liệu nhạy cảm. Vì vậy, SGID không phải một biến thể vô hại chỉ vì effective UID không phải root.

Ví dụ khái niệm:

```text
Caller: ruid=B, euid=B, rgid=G_B, egid=G_B
Binary: owner=A, group=G_project, mode=2755
Sau exec đủ điều kiện: ruid=B, euid=B, rgid=G_B, egid=G_project
```

### 4.2. Trên thư mục

Setgid trên thư mục làm các đối tượng **mới được tạo trong đó** nhận group của thư mục cha theo ngữ nghĩa Linux phù hợp. Thư mục con mới cũng nhận setgid, giúp duy trì group dọc cây mới tạo. [mkdir(2)](https://man7.org/linux/man-pages/man2/mkdir.2.html)

Ví dụ:

```text
/srv/project   root:project   2770
    |
    +-- member tạo file mới -> group project
    +-- member tạo thư mục mới -> group project, có setgid
```

Owner của tệp vẫn theo danh tính tạo tệp; setgid thư mục không làm mọi tệp thuộc root.

### 4.3. Group được kế thừa không có nghĩa group được ghi

Với tệp mới thông thường, không có default ACL:

- Tiến trình tạo bằng mode cơ sở 0666 và umask 002 thường cho 0664.
- Cùng thao tác với umask 077 thường cho 0600.
- Trong cả hai trường hợp, group sở hữu có thể vẫn là group của thư mục setgid.

Tệp 0600 mang group dự án nhưng group không có quyền đọc/ghi. Nếu mục tiêu là cộng tác, còn phải thiết kế umask, default ACL hoặc hành vi tạo tệp của ứng dụng.

Setgid cũng không tự sửa group của tệp đã tồn tại. Đổi tên hoặc di chuyển một tệp có sẵn vào thư mục trong cùng hệ thống tệp không phải tạo một inode mới để mặc định áp dụng lại group. Sao chép và khôi phục dữ liệu còn chịu ảnh hưởng các tùy chọn giữ metadata.

### 4.4. Sticky không được kế thừa như setgid

Đặt sticky lên thư mục cha không tự đặt sticky lên mọi thư mục con mới. Nếu cần chính sách hạn chế xóa ở các thư mục con, phải xác định và đặt rõ ở những thư mục ấy.

Cũng cần xem ai là owner của thư mục con: owner thư mục có ngoại lệ quan trọng trong kiểm tra sticky. Một cây cộng tác gồm các thư mục con do người dùng sở hữu không hoàn toàn giống một thư mục gốc do root quản lý.

## 5. Sticky bit: hạn chế xóa/đổi tên mục trong thư mục

Một thư mục có quyền ghi và tìm kiếm `wx` cho một người dùng thường có thể cho họ xóa mục trong thư mục, ngay cả khi họ không có quyền đọc/ghi nội dung tệp đó. Sticky bổ sung điều kiện đối với việc xóa hoặc đổi tên mục đã tồn tại.

Trên Linux, ngoài các điều kiện truy cập khác, việc xóa trong sticky directory chỉ qua được kiểm tra sticky khi tiến trình phù hợp là:

- Owner của mục cần xóa; hoặc
- Owner của thư mục chứa; hoặc
- Tiến trình có đặc quyền thích hợp, cụ thể liên quan `CAP_FOWNER`.

Vì vậy, không nên diễn đạt tuyệt đối “chỉ owner tệp mới xóa được”. Owner thư mục và tiến trình đặc quyền là những ngoại lệ cần biết. [unlink(2)](https://man7.org/linux/man-pages/man2/unlink.2.html)

### 5.1. Sticky không cho thêm quyền cơ bản

Nếu người dùng không có quyền đi qua hoặc không có quyền ghi thư mục, sticky không mở quyền đó. Nó là điều kiện hạn chế thêm trên thao tác thư mục, không phải thay thế cho `rwx`.

1777 thường được thấy ở thư mục dùng chung kiểu `/tmp`: mọi người có thể tạo mục, nhưng người dùng thường không được xóa mục thuộc người khác nếu không thuộc ngoại lệ. Không đổi mode `/tmp` để thực hành; hãy tạo thư mục lab riêng.

Một thư mục nhóm có mode 3770 vừa giữ group dự án qua setgid, vừa áp dụng sticky và loại others khỏi quyền cơ bản.

### 5.2. Sticky không bảo vệ nội dung tệp có quyền ghi

Nếu B được group cấp quyền ghi vào tệp của A, sticky trên thư mục không cản B mở tệp đó và ghi nội dung theo quyền đã có. Ghi nối, ghi đè hoặc cắt ngắn nội dung là những thao tác khác với gỡ một tên khỏi thư mục.

Sticky vì vậy không thay thế:

- Mode/ACL của tệp.
- Phân chia quyền giữa các tác vụ.
- Kiểm soát phiên bản, sao lưu hoặc cơ chế ứng dụng bảo vệ dữ liệu.

Một mô hình nhóm có sticky có thể đạt yêu cầu “không xóa mục của nhau” nhưng vẫn cho phép các thành viên sửa nội dung chung. Nếu đó không phải nhu cầu, cần thay cả thiết kế quyền tệp.

### 5.3. Sticky trên tệp thường không phải cờ chống xóa trên Linux

Ý nghĩa quản trị hiện đại cần dùng ở đây là sticky **trên thư mục**. Đặt sticky lên một tệp văn bản không làm tệp đó trở thành “không thể xóa” và không tương đương thuộc tính immutable.

Nếu muốn chẩn đoán vì sao không xóa được, hãy kiểm tra thư mục cha, sticky tại thư mục đó, owner, ACL, mount và thuộc tính liên quan; đừng chỉ nhìn bit của tệp cuối.

## 6. Đặt và gỡ bit có chủ đích

Các ví dụ sau minh họa cú pháp; dùng trên đối tượng lab tương ứng sau khi tạo:

```bash
chmod u+s -- binary
chmod u-s -- binary

chmod g+s -- directory
chmod g-s -- directory

chmod o+t -- directory
chmod o-t -- directory
```

Ký hiệu cho phép giữ những quyền không thuộc thay đổi đang yêu cầu. Có thể gỡ cả ba bit tường minh:

```bash
chmod u-s,g-s,o-t -- doi-tuong
```

Một số mode điển hình:

```bash
chmod 4755 -- binary
chmod 2770 -- shared-directory
chmod 3770 -- shared-directory
```

Không chạy các lệnh này trên tệp hệ thống hoặc thay tất cả đối tượng trong một cây sang cùng mode.

### 6.1. Đừng đoán việc xóa bit từ mode ngắn trên thư mục

GNU `chmod` có quy tắc giữ setuid/setgid của thư mục trong một số cách đặt mode không tường minh yêu cầu thay chúng. Vì vậy, dùng lệnh ký hiệu như `g-s` khi yêu cầu là bỏ setgid và kiểm tra lại bằng `stat`, thay vì giả định một mode ngắn chắc chắn xóa mọi bit đặc biệt.

Cũng không dùng `chmod -R 777` như cách sửa một lỗi quyền: nó bỏ qua khác biệt tệp/thư mục, làm mở rộng quyền và không giải thích nguyên nhân.

### 6.2. Ownership, ghi tệp và triển khai lại có thể làm bit biến mất

Trên Linux, thay ownership hoặc ghi lại tệp có thể làm setuid/setgid bị xóa theo quyền và quy tắc của nhân. Một tiến trình không có đặc quyền phù hợp cũng có thể không đặt được SGID nếu group tệp không nằm trong các nhóm được phép của tiến trình. [chmod(2)](https://man7.org/linux/man-pages/man2/chmod.2.html)

Khi cần triển khai một binary đã được thiết kế để có bit đặc biệt, thứ tự thiết lập owner/group và mode cuối phải rõ ràng. Xác minh sau cùng, không giả định mode trước chown còn nguyên. Với tệp của gói hệ thống, ưu tiên quy trình khôi phục của gói và cấu hình quản trị đã biết.

## 7. Vì sao có bit nhưng không đổi danh tính?

### 7.1. Script không có hành vi setuid/SGID như binary trên Linux

Linux bỏ qua các bit setuid và setgid trên interpreter script. Gắn bit lên một shell script không biến nó thành cách chạy root đáng tin cậy.

Việc gọi `bash script.sh` còn là thực thi binary bash rồi để bash đọc script, không phải một cơ chế lấy owner của script làm effective UID. Không đặt setuid lên shell, trình thông dịch hoặc công cụ tổng quát để cố làm script chạy được.

Khi cần giao một thao tác quản trị cho người khác, thiết kế quyền sudo có phạm vi hoặc một dịch vụ được quản lý phù hợp sẽ cho điểm kiểm soát rõ hơn; vẫn cần đánh giá chương trình và đối số được cấp.

### 7.2. Mount nosuid, no_new_privs và việc theo dõi tiến trình

Các thay đổi effective ID do setuid/setgid bị ngăn trong những ngữ cảnh như filesystem có `nosuid`, tiến trình mang `no_new_privs` hoặc đang bị ptrace theo điều kiện của nhân. Chế độ `noexec` là một hạn chế khác, liên quan việc thực thi từ mount.

Có thể quan sát:

```bash
findmnt -T /duong/dan/binary
grep '^NoNewPrivs:' /proc/$$/status
```

Dòng `NoNewPrivs` ở đây thuộc shell có PID `$$`; phải đọc đúng tiến trình/ngữ cảnh cần chẩn đoán. Giá trị 1 được kế thừa qua con và exec, không thể tự gỡ trở lại 0 trong tiến trình ấy. [PR_SET_NO_NEW_PRIVS](https://man7.org/linux/man-pages/man2/PR_SET_NO_NEW_PRIVS.2const.html)

Không dùng debugger làm bằng chứng duy nhất rằng một chương trình setuid “không hoạt động”: cách quan sát có thể chính là điều làm thay đổi ngữ cảnh đặc quyền.

`nosuid` nhằm vào cơ chế đặc quyền khi thực thi; không nên coi nó là cách tắt cơ chế kế thừa group của thư mục setgid. Nếu lab binary không chuyển ID, kiểm tra môi trường rồi ghi nhận giới hạn; không tự remount bỏ bảo vệ chỉ để khớp đầu ra minh họa.

## 8. Những rủi ro cần gắn với đúng cơ chế

### 8.1. Binary có quyền cao phải kiểm soát công việc nó làm

Một binary setuid root có thể thực hiện hành động với effective UID 0 trước khi tự giảm quyền. Nếu chương trình xử lý không an toàn đối số, đường dẫn, dữ liệu đầu vào hoặc việc gọi lệnh con, đặc quyền có thể bị dùng ngoài mục tiêu ban đầu.

Những điều cần đánh giá gồm:

- Người dùng có thể sửa binary, thành phần đường dẫn, thư viện hoặc tệp cấu hình ảnh hưởng hành vi không?
- Chương trình có mở tệp theo tên dự đoán được, dùng đường dẫn tương đối hoặc tin môi trường của người gọi không?
- Nó có gọi công cụ tổng quát, editor, shell hoặc trình thông dịch với đặc quyền không?
- Có cơ chế giữ đặc quyền tối thiểu, kiểm tra lỗi và giảm quyền khi không cần nữa không?
- Nguồn binary, bản cập nhật và quyền triển khai có được kiểm soát không?

Nhân và dynamic loader có một số biện pháp bảo vệ, nhưng chúng không tự chứng minh mọi logic của chương trình là an toàn. Cũng không dựa vào việc bit có thể bị xóa sau một phép ghi để coi một đường dẫn triển khai không được bảo vệ là thiết kế tốt.

### 8.2. SGID group nhạy cảm vẫn là mở rộng quyền

Quyền truy cập có thể đến từ một group đặc biệt thay vì UID 0. Phải đánh giá dữ liệu và thiết bị mà group đó được truy cập, cùng hành vi của binary. Không chỉ rà soát SUID mà bỏ qua SGID.

### 8.3. Sticky giảm xóa nhầm nhưng không làm thư mục thành kho tin cậy

Thư mục cho nhiều người tạo mục có thể chứa tên do người khác chọn và dữ liệu do họ kiểm soát. Sticky không bảo đảm một tác vụ quản trị sẽ đọc đúng loại tệp hoặc đúng chủ thể chỉ vì tên nằm trong thư mục đó.

Với dữ liệu tạm, ứng dụng cần tạo đối tượng theo cách tránh trùng tên và kiểm soát thao tác mở; với dữ liệu dùng chung, cần thiết kế owner, nhóm, ACL và quyền nội dung. Không dùng sticky làm lời giải chung cho mọi rủi ro trong thư mục nhiều người ghi.

## 9. Lab chính: setgid và sticky trên thư mục nhóm

### 9.1. Dữ kiện và điều kiện bắt đầu

Dùng đúng các đối tượng sau trên máy ảo riêng:

| Đối tượng | Giá trị | Vai trò |
| --- | --- | --- |
| Người dùng A | `labsbit_a` | Tạo tệp trong thư mục chung |
| Người dùng B | `labsbit_b` | Cùng nhóm, thử đọc/ghi và xóa mục của A |
| Người ngoài nhóm | `labsbit_o` | Chứng minh others không được truy cập |
| Nhóm chung | `labsbit_team` | A và B là thành viên, O không là thành viên |
| Gốc lab | `/srv/labsbit-demo` | Root sở hữu, mode 0755 |
| Thư mục cộng tác | `/srv/labsbit-demo/shared` | Root:labsbit_team, ban đầu 2770 |

Không dùng dữ liệu thật trong các tệp sẽ bị xóa. Chỉ một tệp demo được xóa có chủ đích để so sánh trước và sau sticky.

Kiểm tra trước khi tạo:

```bash
id -u
sudo -v
getent passwd labsbit_a
getent passwd labsbit_b
getent passwd labsbit_o
getent group labsbit_a
getent group labsbit_b
getent group labsbit_o
getent group labsbit_team
sudo ls -ld -- /home/labsbit_a /home/labsbit_b /home/labsbit_o /srv/labsbit-demo
```

Chỉ tiếp tục khi UID hiện tại khác 0, quyền sudo cần thiết đã được cấp, các tên chưa có và bốn đường dẫn đều chưa tồn tại. Lỗi kiểm tra đường dẫn phải là không có đối tượng, không phải thiếu quyền khảo sát.

Nếu bất kỳ tên hoặc đường dẫn nào đã tồn tại, dừng phần tạo. Không xóa hay ghi đè để cố đạt trạng thái lab. Nếu một lệnh tạo ở các bước sau thất bại, cũng dừng và xác định trạng thái thay vì tiếp tục trên một lab chỉ tạo được một phần.

### 9.2. Chuẩn bị tài khoản và thư mục

```bash
sudo groupadd labsbit_team
sudo useradd -m -U -s /bin/bash labsbit_a
sudo useradd -m -U -s /bin/bash labsbit_b
sudo useradd -m -U -s /bin/bash labsbit_o
sudo usermod -aG labsbit_team labsbit_a
sudo usermod -aG labsbit_team labsbit_b

sudo install -d -o root -g root -m 0755 /srv/labsbit-demo
sudo install -d -o root -g labsbit_team -m 2770 /srv/labsbit-demo/shared
```

Các tài khoản không được thêm vào nhóm sudo và không cần đặt mật khẩu. Người quản trị thực hiện phép thử bằng các tiến trình mới qua `sudo -u`.

Xác minh:

```bash
sudo -u labsbit_a -- id
sudo -u labsbit_b -- id
sudo -u labsbit_o -- id
stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labsbit-demo/shared
ls -ld -- /srv/labsbit-demo/shared
```

Mong đợi A/B có GID của labsbit_team, O không có; thư mục là root:labsbit_team, mode 2770, hiển thị `drwxrws---`.

### 9.3. Setgid giữ group cho đối tượng mới

A tạo một tệp với umask cho phép cộng tác:

```bash
sudo -u labsbit_a -- /bin/sh -c 'umask 002; printf "created-by-A\n" > /srv/labsbit-demo/shared/collab.txt'
sudo stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labsbit-demo/shared/collab.txt
```

Với lab không có default ACL, mong đợi:

```text
owner=labsbit_a:labsbit_team mode=664
```

A là owner, group lấy từ shared có setgid. B đọc được:

```bash
sudo -u labsbit_b -- cat /srv/labsbit-demo/shared/collab.txt
printf 'member_read_exit=%s\n' "$?"
```

O thử vào thư mục:

```bash
sudo -u labsbit_o -- ls /srv/labsbit-demo/shared
printf 'outsider_exit=%s\n' "$?"
```

Mong đợi: B đọc thành công, O bị từ chối. Kết quả của O đến từ quyền cơ bản 2770 loại others, không phải vì setgid tự kiểm tra “chỉ thành viên mới được vào”.

### 9.4. Cùng group nhưng umask có thể loại quyền group

A tạo tệp chỉ dành cho owner:

```bash
sudo -u labsbit_a -- /bin/sh -c 'umask 077; printf "disposable-demo\n" > /srv/labsbit-demo/shared/delete-before.txt'
sudo stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labsbit-demo/shared/delete-before.txt
sudo -u labsbit_b -- cat /srv/labsbit-demo/shared/delete-before.txt
printf 'private_read_exit=%s\n' "$?"
```

Mong đợi: group vẫn labsbit_team nhưng mode là 600, B không đọc được. Không có mâu thuẫn với setgid: group sở hữu và các bit quyền là hai thông tin khác nhau.

### 9.5. Chưa có sticky: B vẫn có thể xóa tên tệp của A

Tệp delete-before.txt vừa tạo chỉ chứa dữ liệu demo và đã được xác nhận tồn tại. Thử xóa đúng tệp đó:

```bash
sudo -u labsbit_b -- rm -f -- /srv/labsbit-demo/shared/delete-before.txt
printf 'delete_without_sticky_exit=%s\n' "$?"
sudo ls -l -- /srv/labsbit-demo/shared/delete-before.txt
```

Mong đợi: xóa thành công; kiểm tra cuối báo không còn đường dẫn đó. B có quyền `wx` trên thư mục và chưa có kiểm tra sticky ngăn việc xóa mục A sở hữu.

`-f` ở đây tránh lời hỏi của rm khi tệp không ghi được. Nó không vượt qua quyền của nhân. Vì rm -f cũng không lỗi khi tên đã vắng sẵn, bằng chứng đầy đủ gồm trạng thái tồn tại trước phép thử và vắng sau phép thử, không chỉ mã thoát.

### 9.6. Có sticky: chặn xóa/đổi tên mục của người khác

Thêm sticky vào đúng thư mục shared:

```bash
sudo chmod o+t -- /srv/labsbit-demo/shared
stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labsbit-demo/shared
ls -ld -- /srv/labsbit-demo/shared
```

Mong đợi mode 3770 và `drwxrws--T`. Chữ `T` là bình thường vì others không có `x`.

Collab.txt vẫn thuộc A. B thử xóa và đổi tên:

```bash
sudo -u labsbit_b -- rm -f -- /srv/labsbit-demo/shared/collab.txt
printf 'sticky_delete_exit=%s\n' "$?"

sudo -u labsbit_b -- mv -- /srv/labsbit-demo/shared/collab.txt /srv/labsbit-demo/shared/renamed-by-B.txt
printf 'sticky_rename_exit=%s\n' "$?"

sudo ls -l -- /srv/labsbit-demo/shared/collab.txt
```

Mong đợi: hai thao tác bị từ chối, tên collab.txt vẫn tồn tại. B không phải owner tệp, không phải owner thư mục root quản lý và không có đặc quyền bỏ qua kiểm tra.

B tạo rồi xóa mục của chính mình:

```bash
sudo -u labsbit_b -- /bin/sh -c 'umask 007; printf "owned-by-B\n" > /srv/labsbit-demo/shared/b-owned.txt'
sudo -u labsbit_b -- rm -f -- /srv/labsbit-demo/shared/b-owned.txt
printf 'own_delete_exit=%s\n' "$?"
```

Mong đợi thành công. Sticky không cấm mọi phép xóa trong thư mục.

### 9.7. Sticky không cấm mọi phép ghi nội dung

Collab.txt có mode 0664 và group labsbit_team, nên B có quyền ghi nội dung theo lớp group. Tuy nhiên, trên Linux có bảo vệ bổ sung `fs.protected_regular`: ở giá trị phù hợp, nó chặn một số phép mở có cờ `O_CREAT` đối với tệp của người khác trong thư mục sticky có thể ghi chung. Giá trị 2 còn áp dụng cho thư mục group-writable. Shell thường dùng `O_CREAT` cho chuyển hướng, kể cả khi tên tệp đã tồn tại. [Tài liệu kernel về protected_regular](https://docs.kernel.org/admin-guide/sysctl/fs.html)

Quan sát mà không thay cấu hình:

```bash
sysctl fs.protected_regular
```

Để phép thử này tập trung vào việc **mở tệp đã có mà không yêu cầu tạo**, dùng GNU dd với đúng các đối số sau:

```bash
printf 'appended-by-B\n' | sudo -u labsbit_b -- dd of=/srv/labsbit-demo/shared/collab.txt oflag=append conv=notrunc,nocreat status=none
printf 'content_write_exit=%s\n' "$?"
sudo -u labsbit_a -- cat /srv/labsbit-demo/shared/collab.txt
```

Ở đây `nocreat` không tạo tệp mới, `notrunc` giữ nội dung hiện tại và `append` ghi nối. Chỉ dùng đúng đường dẫn tệp demo đã kiểm tra. [dd(1)](https://man7.org/linux/man-pages/man1/dd.1.html)

Trong lab cơ bản, mong đợi có dòng mới do B ghi dù B vẫn không được xóa collab.txt. Nếu một phép chuyển hướng thông thường cho kết quả khác, xem chính xác cờ mở tệp và bảo vệ bổ sung, không tắt sysctl để làm ví dụ chạy được.

Bằng chứng này không nói B đã được cấp mọi loại thao tác: nó nói sticky không tự thu hồi quyền ghi nội dung được mode/ACL cho phép. Nếu có AppArmor, mount hoặc hạn chế khác, các lớp ấy vẫn có thể từ chối.

### 9.8. Thư mục con kế thừa setgid, không tự kế thừa sticky

A tạo thư mục con sau khi shared đã là 3770:

```bash
sudo -u labsbit_a -- /bin/sh -c 'umask 007; mkdir /srv/labsbit-demo/shared/new-sub'
sudo stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labsbit-demo/shared/new-sub
```

Với dữ kiện lab, mong đợi owner A, group labsbit_team và mode 2770: có setgid, không có sticky.

Quy tắc sticky của shared bảo vệ mục new-sub ngay trong shared; nó không tự áp dụng cho các mục nằm bên trong new-sub. Khi thiết kế một cây nhiều cấp, kiểm tra chính sách ở từng thư mục cần quản lý, không chỉ mode của gốc.

### 9.9. Ngoại lệ owner thư mục

Tạo một thư mục sticky riêng do A sở hữu:

```bash
sudo install -d -o labsbit_a -g labsbit_team -m 3770 /srv/labsbit-demo/owned-by-A
sudo -u labsbit_b -- /bin/sh -c 'umask 077; printf "B-demo\n" > /srv/labsbit-demo/owned-by-A/b-file.txt'
sudo -u labsbit_a -- rm -f -- /srv/labsbit-demo/owned-by-A/b-file.txt
printf 'directory_owner_delete_exit=%s\n' "$?"
```

Mong đợi A xóa được mục của B nhờ ngoại lệ owner của thư mục, với quyền truy cập khác đã phù hợp. Đây là lý do câu “sticky nghĩa là chỉ owner tệp mới xóa được” chưa đầy đủ.

Không dùng ngoại lệ của root trong các phép thử trước để đánh giá quyền của B. Root hoặc tiến trình đặc quyền không phải đại diện cho một thành viên nhóm thông thường.

## 10. Lab tùy chọn: quan sát setuid/setgid bằng binary không thuộc root

### 10.1. Điều kiện và thiết kế chương trình

Phần này chỉ tiếp tục trên cùng máy ảo lab. Cần trình biên dịch C tin cậy đã được chuẩn bị:

```bash
command -v cc
```

Nếu chưa có compiler, bạn có thể bỏ qua phần biên dịch và phân tích bảng kết quả theo kiến thức đã học. Không tải một binary không rõ nguồn gốc để thay chương trình.

Chương trình chỉ in bốn số ID rồi kết thúc. Nó không mở tệp dữ liệu, không nhận đường dẫn người dùng và không gọi shell. Binary được cài với owner labsbit_a, không phải root.

Trong shell quản trị **thường**, tạo thư mục build riêng:

```bash
build_dir=$(mktemp -d /tmp/labsbit-build.XXXXXX)
printf 'build_dir=%s\n' "$build_dir"
```

Xác nhận mktemp thành công và giá trị là thư mục mới dự kiến trước khi ghi nguồn. Sau đó:

```bash
cat > "$build_dir/idprobe.c" <<'EOF'
#include <stdio.h>
#include <sys/types.h>
#include <unistd.h>

int main(void)
{
    printf("ruid=%lu euid=%lu rgid=%lu egid=%lu\n",
           (unsigned long)getuid(),
           (unsigned long)geteuid(),
           (unsigned long)getgid(),
           (unsigned long)getegid());
    return 0;
}
EOF

cc -Wall -Wextra -O2 -o "$build_dir/idprobe" "$build_dir/idprobe.c"
```

Nếu biên dịch lỗi, dừng phần này; không cài một đầu ra chưa xác định. Biên dịch không cần chạy bằng root.

Cài binary vào thư mục bin riêng do root quản lý:

```bash
sudo install -d -o root -g root -m 0755 /srv/labsbit-demo/bin
sudo install -o labsbit_a -g labsbit_team -m 0755 "$build_dir/idprobe" /srv/labsbit-demo/bin/idprobe

id labsbit_a
id labsbit_b
getent group labsbit_team
stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labsbit-demo/bin/idprobe
findmnt -T /srv/labsbit-demo/bin/idprobe
```

Ghi UID của A/B, GID chính của B và GID team. Nếu mount hoặc ngữ cảnh không cho chạy chương trình hoặc không cho cơ chế đặc quyền có hiệu lực, ghi nhận điều đó; không thay bảo vệ của máy để ép kết quả.

### 10.2. Chạy lần lượt các mode

Baseline không có bit đặc biệt:

```bash
sudo chmod 0755 -- /srv/labsbit-demo/bin/idprobe
sudo -u labsbit_b -- /srv/labsbit-demo/bin/idprobe
```

Chỉ setuid:

```bash
sudo chmod 4755 -- /srv/labsbit-demo/bin/idprobe
sudo -u labsbit_b -- /srv/labsbit-demo/bin/idprobe
```

Chỉ setgid:

```bash
sudo chmod 2755 -- /srv/labsbit-demo/bin/idprobe
sudo -u labsbit_b -- /srv/labsbit-demo/bin/idprobe
```

Cả hai:

```bash
sudo chmod 6755 -- /srv/labsbit-demo/bin/idprobe
sudo -u labsbit_b -- /srv/labsbit-demo/bin/idprobe
```

Nếu cơ chế được phép và chương trình đúng như nguồn trên, kết quả dự kiến là:

| Mode binary A:team | Real UID | Effective UID | Real GID | Effective GID |
| --- | --- | --- | --- | --- |
| 0755 | UID B | UID B | GID chính B | GID chính B |
| 4755 | UID B | UID A | GID chính B | GID chính B |
| 2755 | UID B | UID B | GID chính B | GID team |
| 6755 | UID B | UID A | GID chính B | GID team |

Các số thực tế do máy cấp. Không điền UID 0 vào cột hiệu lực chỉ vì thấy setuid: owner của chương trình là A.

Lệnh sudo ở đây tạo tiến trình bằng B; sau đó exec binary có bit đặc biệt mới quyết định các ID hiệu lực trong bảng. Chạy `id` riêng ở shell quản trị sau khi chương trình thoát không quan sát được credential bên trong idprobe.

### 10.3. Quan sát no_new_privs nếu có setpriv

Kiểm tra công cụ:

```bash
command -v setpriv
```

Đặt binary trở lại chế độ chỉ setuid, rồi tạo ngữ cảnh thử bị hạn chế:

```bash
sudo chmod 4755 -- /srv/labsbit-demo/bin/idprobe
sudo -u labsbit_b -- setpriv --no-new-privs /srv/labsbit-demo/bin/idprobe
```

Mong đợi effective UID vẫn là B khi chương trình chạy: `no_new_privs` ngăn chuyển đặc quyền qua bit trên binary. Thứ tự rất quan trọng: sudo chuyển sang B trước, rồi setpriv áp đặt hạn chế cho chương trình con. Hạn chế này không tự biến toàn bộ shell quản trị bên ngoài thành một ngữ cảnh khác. [setpriv(1)](https://man7.org/linux/man-pages/man1/setpriv.1.html)

Nếu bản công cụ không hỗ trợ hoặc môi trường có hạn chế khác, giữ kết quả và đối chiếu manual cục bộ; không dùng việc thất bại để suy ra bit trên đĩa đã biến mất.

### 10.4. Bỏ các bit thử nghiệm khi kết thúc

Dù có thực hiện bước setpriv hay không, sau phần binary:

```bash
sudo chmod u-s,g-s -- /srv/labsbit-demo/bin/idprobe
stat -c 'owner=%U:%G mode=%a path=%n' -- /srv/labsbit-demo/bin/idprobe
sudo -u labsbit_b -- /srv/labsbit-demo/bin/idprobe
```

Mong đợi mode 755; real/effective UID và GID trở lại danh tính B trong lần chạy không bị thay ID.

Các thư mục và nguồn build được giữ để đối chiếu; ghi lại đường dẫn build do mktemp trả về nếu cần dọn sau. Không chạy lệnh xóa đệ quy theo một biến chưa kiểm tra. Không để lại chương trình gắn bit đặc biệt chỉ để “có thể dùng lại” khi mục tiêu quan sát đã hoàn tất.

## 11. Khảo sát bit đặc biệt trên máy Ubuntu

Trong phạm vi máy được phép quản trị, một phép liệt kê chỉ đọc có thể bắt đầu ở các thư mục chương trình:

```bash
sudo find -P /usr/bin /usr/sbin -xdev -type f -perm /6000 -printf '%m %u:%g %p\n'
```

Với GNU find:

- `-perm /6000` khớp khi có ít nhất một trong hai bit SUID/SGID.
- `-perm -4000` yêu cầu có SUID.
- `-perm -2000` yêu cầu có SGID.
- `-perm -6000` yêu cầu đồng thời cả hai, khác với dấu `/` ở ví dụ.
- `-type f` tập trung tệp thường; không phải danh sách thư mục setgid.

`-xdev` hạn chế đi sang hệ thống tệp khác trong lần duyệt; phạm vi hai thư mục này không phải toàn bộ máy. Giữ lại lỗi truy cập thay vì che toàn bộ stderr rồi coi danh sách là đầy đủ.

Một tệp có bit đặc biệt không tự là lỗ hổng. Với mỗi mục cần quan tâm, đối chiếu:

1. Nguồn cung cấp: gói Ubuntu, phần mềm tổ chức hoặc tệp cài thủ công.
2. Owner/group và mode có khớp thiết kế đã biết không?
3. Binary, thư mục cha và các tài nguyên mà nó tin cậy có được bảo vệ không?
4. Bit này cần cho chức năng nào, ai được chạy và việc cập nhật được quản lý ra sao?
5. Có khác biệt mới so với trạng thái chuẩn của máy không?

Ví dụ tra gói của một đường dẫn hệ thống cụ thể:

```bash
dpkg-query -S /usr/bin/passwd
```

Việc tìm thấy gói chưa chứng minh tệp không bị thay đổi; việc không tìm thấy gói cũng chưa chứng minh tệp độc hại. Cần đánh giá theo nguồn triển khai và bằng chứng thực tế.

Không nối kết quả find vào lệnh xóa hoặc chmod hàng loạt. Gỡ toàn bộ SUID/SGID có thể làm hỏng chức năng hợp lệ mà không xử lý nguyên nhân triển khai sai. File capabilities và các cơ chế cấp quyền khác cũng nằm ngoài danh sách chỉ tìm hai bit này.

## 12. Bảng chẩn đoán theo triệu chứng

| Quan sát | Điều cần kiểm tra |
| --- | --- |
| Có `s` nhưng effective UID không đổi như dự đoán | Owner số thật, binary hay script, nosuid/no_new_privs/ptrace, chương trình có tự giảm quyền không |
| Thư mục có `S` hoặc `T` | Bit đặc biệt đang có nhưng thiếu execute ở lớp tương ứng; đọc toàn bộ mode và nhóm của người gọi |
| File mới đúng group nhưng thành viên không đọc/ghi được | Umask, mode yêu cầu lúc tạo, default ACL/mask và credential nhóm |
| Tệp cũ chuyển vào thư mục vẫn group cũ | Có phải inode được giữ khi di chuyển không; setgid không hồi tố metadata |
| Có sticky nhưng người khác vẫn sửa nội dung | Quyền tệp/ACL cho phép ghi; sticky kiểm soát thao tác mục trong thư mục |
| Sticky khiến chuyển hướng bị từ chối dù tệp group-writable | Cờ O_CREAT và fs.protected_regular, ngoài các quyền cơ bản khác |
| Tạo thư mục con mà không có sticky | Sticky không tự kế thừa; setgid là quy tắc kế thừa khác |
| Không xóa được tệp của mình | Quyền wx thư mục, đường dẫn cha, mount, immutable/ACL hoặc cơ chế khác vẫn phải phù hợp |
| Bỏ setgid rồi tệp cũ vẫn group dự án | Bỏ bit không thay GID đã ghi ở đối tượng cũ |
| Chown hoặc cập nhật binary xong mất bit | Cơ chế xóa bit do thay owner/ghi tệp hoặc do công cụ triển khai; kiểm tra metadata cuối |

Khi thu thập bằng chứng, ghi cùng lúc:

```bash
id
stat -c 'type=%F uid=%u gid=%g mode=%a path=%n' -- /srv/labsbit-demo/shared
namei -l /srv/labsbit-demo/shared/collab.txt
findmnt -T /srv/labsbit-demo/shared
```

Bổ sung ACL hoặc trạng thái tiến trình thật khi cần. Một phép thử bằng root không đại diện cho quyền của thành viên nhóm; một dòng mode cũng không mô tả toàn bộ ngữ cảnh thực thi.

## 13. Bài tập tự kiểm tra

Hãy trả lời trước khi đọc gợi ý. Các tình huống độc lập và không yêu cầu thay quyền của tệp hệ thống.

### Bài 1 — Đọc mode

Giải thích `drwxrws--T`. Có phải chữ T nói sticky không hoạt động? Người dùng ngoài group có được đi vào nhờ sticky không?

### Bài 2 — Setuid không đồng nghĩa root

Binary thuộc UID 1501, group 1600, mode 4755. Người gọi có real/effective UID 1502 và đủ quyền thực thi. Không có hạn chế ngăn đổi ID, binary không tự giảm quyền.

Effective UID ngay khi chương trình bắt đầu dự kiến là gì? Shell cha có đổi UID vĩnh viễn không?

### Bài 3 — Thư mục 2770 nhưng tệp 0600

A tạo tệp trong thư mục setgid bằng umask 077. Group tệp đúng là nhóm dự án nhưng B cùng nhóm không đọc được.

Setgid có thất bại không? Cần thay đổi loại chính sách nào nếu yêu cầu là cộng tác đọc/ghi?

### Bài 4 — Không xóa được nhưng vẫn ghi được

A sở hữu tệp mode 0660 trong một thư mục root:team mode 3770. B thuộc team, không có đặc quyền khác. B không xóa được mục nhưng một chương trình mở tệp đã tồn tại không có O_CREAT vẫn ghi được.

Hai kết quả này có mâu thuẫn không? Sticky bảo vệ điều gì?

### Bài 5 — Owner thư mục

Thư mục sticky thuộc A. Một tệp trong đó thuộc B. A có quyền wx trên thư mục và không bị hạn chế bổ sung.

Có thể kết luận A không được xóa vì không sở hữu tệp không?

### Bài 6 — Thử bằng shell script

Một người đặt setuid root lên script rồi thất vọng vì chạy trên Linux không thành root. Họ đề nghị chuyển bit đó sang binary shell.

Nêu lỗi trong mô hình ban đầu và cách tiếp cận phù hợp hơn cho một nhiệm vụ quản trị cụ thể.

### Bài 7 — Bảo vệ của môi trường

Binary thật có SUID và đúng owner; lần chạy trong một môi trường có NoNewPrivs=1 không chuyển effective UID. Một người đề nghị bỏ cờ bảo vệ để đạt đầu ra mong muốn.

Kết quả có thể đúng theo thiết kế không? Cần ghi lại bằng chứng gì trước khi quyết định có nhu cầu thay chính sách hay không?

### Bài 8 — Quét và tự động gỡ bit

Một danh sách find có nhiều binary SUID/SGID do gói hệ thống cung cấp. Một người muốn chmod bỏ bit trên toàn bộ danh sách.

Vì sao danh sách chỉ là điểm bắt đầu điều tra? Nêu dữ kiện cần có để xử lý một mục cụ thể.

## 14. Gợi ý đối chiếu

**Bài 1.** Đây là thư mục có owner rwx, group rwx kèm setgid, others không có quyền và sticky được đặt. T là sticky có nhưng o+x không có. Others không được vào bằng quyền cơ bản; sticky không cấp quyền đi qua.

**Bài 2.** Effective UID dự kiến là 1501, không phải 0. Real UID vẫn 1502 theo dữ kiện. Shell cha không tự đổi UID vì bit chỉ tác động khi thực thi binary trong ngữ cảnh của chương trình đó.

**Bài 3.** Setgid đã làm đúng phần group. Mode 0600 loại quyền group do quá trình tạo/umask trong ca không có default ACL. Cần thiết kế mode, umask/default ACL và hành vi tạo tệp phù hợp, đồng thời xem cả dữ liệu cũ; không thêm setuid để chữa việc này.

**Bài 4.** Không mâu thuẫn. Sticky hạn chế xóa/đổi tên mục trong thư mục; quyền nội dung vẫn cho B ghi qua group. Một bảo vệ bổ sung đối với O_CREAT có thể ảnh hưởng một số cách mở tệp, nhưng không biến sticky thành cơ chế thu hồi mọi quyền ghi nội dung.

**Bài 5.** Không. Owner thư mục là một ngoại lệ của kiểm tra sticky khi các điều kiện khác phù hợp. Cần mô tả cả owner tệp, owner thư mục và đặc quyền tiến trình.

**Bài 6.** Linux bỏ qua SUID/SGID của interpreter script. Gắn quyền đặc biệt lên shell mở rộng rất lớn bề mặt thao tác và không phải sửa đúng mô hình. Nên diễn đạt nhiệm vụ hẹp, đánh giá quyền sudo hoặc dịch vụ phù hợp, kiểm soát chương trình/đối số và nguồn triển khai.

**Bài 7.** Có thể hoàn toàn đúng. Ghi mode và UID/GID số, loại binary, mount, NoNewPrivs của ngữ cảnh thật, cách khởi chạy và ID chương trình quan sát. Quyết định chính sách cần xuất phát từ chức năng được phép, không phải yêu cầu cho mọi chương trình đều tăng được quyền.

**Bài 8.** Có bit không tự là bất thường; nhiều chương trình hợp lệ cần cơ chế đó. Đối chiếu nguồn gói/triển khai, trạng thái chuẩn, owner/group/mode, quyền đường dẫn, mục đích chức năng và lịch sử thay đổi. Tự gỡ hàng loạt có thể phá chức năng và bỏ sót những cơ chế đặc quyền khác.

## 15. Tiêu chí hoàn thành

Bạn hoàn thành khi ghi lại được:

- Mode số và dạng dài của một thư mục setgid, rồi của cùng thư mục sau khi thêm sticky.
- Một tệp mới nhận group dự án nhưng thiếu quyền group do umask.
- Một phép xóa của B thành công trước sticky và một phép xóa/đổi tên mục A bị từ chối sau sticky.
- Một phép ghi nội dung hợp lệ được phân biệt với xóa mục, có xét fs.protected_regular khi cần.
- Một thư mục con kế thừa setgid nhưng không tự có sticky.
- Nếu làm phần binary, bảng ID thực tế và trạng thái đã gỡ SUID/SGID khỏi chương trình lab khi kết thúc.

Dùng `man chmod`, `man 2 execve`, `man 2 unlink`, `man 2 mkdir` và `man setpriv` để đối chiếu phiên bản trên máy. Khi gặp lỗi, giữ ba câu hỏi riêng: bit đang nằm trên loại đối tượng nào, tiến trình mang danh tính gì và thao tác nào đang bị kiểm soát.
