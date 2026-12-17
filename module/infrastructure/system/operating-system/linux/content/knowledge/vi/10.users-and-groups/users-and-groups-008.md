# Chuyển danh tính bằng su, sudo và kiểm tra quyền hiệu lực

Một quản trị viên đọc được tệp bằng `sudo cat`, nhưng ứng dụng vẫn báo `Permission denied`. Một người khác chạy `sudo echo ... > file` và cho rằng `sudo` không hoạt động. Hai tình huống này đều cần trả lời cùng một câu hỏi: **tiến trình nào đang thực hiện thao tác, với danh tính và môi trường nào?**

Trong chương Người dùng và nhóm của module OPERATING_SYSTEM_LINUX, bài này hướng dẫn chuyển danh tính có chủ đích và kiểm tra kết quả trên Ubuntu. Đây là kỹ năng dùng khi quản trị máy trạm, kiểm tra tài khoản dịch vụ và chẩn đoán quyền truy cập trên máy chủ. Bạn sẽ thực hành với dữ liệu riêng, không sửa cấu hình của một dịch vụ đang chạy.

## 1. Kết quả cần đạt và môi trường thực hành

Sau bài học, bạn cần làm được các việc sau:

- Chọn giữa chạy một lệnh bằng `sudo -u` và mở shell đăng nhập bằng `su -` hoặc `sudo -i -u`.
- Phân biệt người gọi lệnh, tài khoản đích, danh tính của tiến trình và thông tin trong biến môi trường.
- Đọc UID, GID hiệu lực và nhóm bổ sung; đối chiếu chúng với một thao tác truy cập thật.
- Giải thích mật khẩu được hỏi thuộc về ai, vì sao chính sách có thể từ chối và vì sao có lúc không xuất hiện lời nhắc mật khẩu.
- Xác định shell nào xử lý biến, dấu chuyển hướng và từng phần của pipeline.
- Thoát shell đặc quyền, vô hiệu hóa thời hạn xác thực đã lưu và hiểu giới hạn của hai thao tác đó.

Phần thực hành được thiết kế cho **máy ảo Ubuntu 24.04 LTS riêng**, dùng Bash và bản `sudo` truyền thống. Bạn đăng nhập bằng tài khoản thường đã được phép quản trị qua `sudo`. Không dùng tài khoản đang phục vụ ứng dụng thật để thay cho tài khoản lab.

Trên Ubuntu từ 25.10, lệnh `sudo` mặc định được cung cấp bởi `sudo-rs`; các trường hợp dùng phổ biến được hỗ trợ nhưng một số tùy chọn khác bản truyền thống. Nếu môi trường khác bản lab, đọc `sudo --version` và `man sudo` ngay trên máy trước khi dùng tùy chọn nâng cao. Bài này không yêu cầu đổi triển khai mặc định. [Tài liệu Ubuntu về quản lý người dùng](https://ubuntu.com/server/docs/how-to/security/user-management/)

Các khối lệnh trong bài là hướng dẫn để người học thực hiện trên máy ảo. Kết quả minh họa không có nghĩa là lệnh đã được chạy trên máy của bạn.

## 2. Danh tính thuộc về tiến trình

Một tài khoản có tên và UID trong cơ sở dữ liệu tài khoản. Khi chương trình chạy, nhân Linux gắn các thông tin định danh cho tiến trình của chương trình đó. Thay biến `USER` thành `root` không thay những thông tin này.

| Thành phần | Ý nghĩa khi kiểm tra |
| --- | --- |
| Real UID, real GID | UID và GID thực của tiến trình; không phải một bản ghi bất biến về người đăng nhập ban đầu |
| Effective UID, effective GID | UID và GID hiệu lực dùng trong nhiều phép kiểm tra quyền của nhân |
| Nhóm bổ sung | Các GID bổ sung của tiến trình, có thể cho phép truy cập tài nguyên qua quyền nhóm |
| Filesystem UID, filesystem GID | Linux dùng cùng nhóm bổ sung khi xét quyền tệp; thông thường bằng UID/GID hiệu lực |
| Saved set UID/GID | Giá trị phục vụ cơ chế đổi quyền của một số chương trình đặc quyền; không cần tự thay đổi trong lab này |

Thông thường, sau khi `sudo` chạy một lệnh dưới tài khoản đích, cả real UID và effective UID của lệnh đều là UID của tài khoản đích. Vì vậy, không thể dựa vào real UID của lệnh con để tìm người đã gõ `sudo`. Cần phân biệt danh tính thực thi với thông tin về người khởi tạo được lưu trong nhật ký. [credentials(7)](https://man7.org/linux/man-pages/man7/credentials.7.html), [getuid(2)](https://man7.org/linux/man-pages/man2/getuid.2.html)

### 2.1. Bộ lệnh quan sát ban đầu

Chạy trong shell hiện tại:

```bash
id
id -u
id -ru
id -g
id -G
whoami
```

- `id -u` in UID hiệu lực; `id -ru` in UID thực.
- `id -g` in GID hiệu lực; `id -G` in các nhóm mà lệnh hiện tại mang.
- `whoami` cho biết tên ứng với UID hiệu lực.
- `id` không có tên tài khoản quan sát danh tính hiện tại; `id labid_app` tra thông tin của tài khoản được chỉ định.

Điểm cuối rất quan trọng: `id labid_app` **không chuyển bạn sang labid_app**. Sau khi chỉnh thành viên nhóm, thông tin tra từ cơ sở dữ liệu cũng có thể mới hơn danh sách nhóm mà một phiên cũ đang giữ. [id(1)](https://manpages.debian.org/bookworm/coreutils/id.1.en.html)

Muốn quan sát shell đang mở trong Bash:

```bash
printf 'PID shell=%s\n' "$$"
grep -E '^(Uid|Gid|Groups):' /proc/$$/status
```

Ví dụ cấu trúc đầu ra, không phải UID cố định cho máy lab:

```text
Uid:    1002    1002    1002    1002
Gid:    1002    1002    1002    1002
Groups: 1002
```

Bốn cột của `Uid:` và `Gid:` lần lượt là **real, effective, saved set, filesystem**. Dòng `Groups:` là nhóm bổ sung. Trong lệnh trên, shell thay `$$` bằng PID của chính nó trước khi gọi `grep`. Đọc `/proc/self/status` bằng một lệnh ngoài lại quan sát tiến trình đang mở tệp đó, chẳng hạn `cat`, chứ không mặc nhiên là shell cha. [proc_pid_status(5)](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html)

### 2.2. Những dấu hiệu không đủ để kết luận

Dấu nhắc có ký tự `#`, thư mục đang đứng, `echo "$USER"` hoặc tên hiển thị trên cửa sổ terminal đều có thể gây hiểu nhầm. Biến `SUDO_USER`, khi có, là thông tin môi trường về ngữ cảnh gọi `sudo`; chương trình không được dùng riêng biến đó làm bằng chứng cấp quyền.

Trong Bash, `UID` và `EUID` phản ánh danh tính của Bash, nhưng chúng không phải biến có sẵn trong mọi shell. Khi viết quy trình kiểm tra dùng chung, ưu tiên các lệnh `id` và một phép truy cập thực tế dưới danh tính đích.

## 3. su: khởi chạy shell dưới tài khoản khác

Cú pháp thường gặp:

```bash
su labid_app
su - labid_app
```

Nếu không ghi tài khoản, `su` mặc định chọn root. Với người dùng thường và cấu hình PAM thông dụng, `su` xác thực bằng mật khẩu của **tài khoản đích**. Biết mật khẩu của chính mình hoặc thuộc nhóm `sudo` không tự làm cho `su - root` thành công.

Nên chủ động chọn chế độ đăng nhập khi cần làm việc như một tài khoản đích:

```bash
su --pty --login labid_app
```

`--login` (viết ngắn là `-` hoặc `-l`) tạo môi trường tương tự đăng nhập, chuyển đến home của tài khoản đích và chạy login shell. `--pty` tạo terminal giả riêng cho phiên tương tác khi phiên bản `su` hỗ trợ. PAM và tệp khởi tạo shell vẫn có thể điều chỉnh môi trường cuối cùng. [su(1)](https://man7.org/linux/man-pages/man1/su.1.html)

| Lệnh | Cách đọc |
| --- | --- |
| `su labid_app` | Chạy shell đích nhưng giữ thư mục hiện tại; môi trường có thể trộn với phiên gọi |
| `su - labid_app` | Dùng login shell và môi trường đăng nhập của tài khoản đích |
| `su --pty --login labid_app` | Dùng login shell với terminal giả riêng |
| `su --login --command 'id' labid_app` | Gửi chuỗi lệnh cho shell đích, chạy xong thì kết thúc |

Login shell ở đây không đồng nghĩa với tạo một phiên SSH mới hoặc tái hiện đầy đủ phiên đăng nhập do systemd quản lý. Cũng không có cam kết rằng môi trường sẽ giống hệt một dịch vụ được systemd khởi động.

Bên trong shell mới, kiểm tra và thoát rõ ràng:

```bash
id
pwd
printf 'HOME=%s\n' "$HOME"
exit
```

Sau `exit`, chạy lại `id` ở shell cha. Nếu đã mở nhiều shell lồng nhau, mỗi lần `exit` chỉ đóng một lớp; đừng đoán danh tính hiện tại dựa trên trí nhớ.

## 4. sudo: chạy hành động được chính sách cho phép

`sudo` kiểm tra người gọi có được chạy **lệnh cụ thể**, dưới **tài khoản đích cụ thể**, trong ngữ cảnh hiện tại hay không. Khi không chỉ định `-u`, tài khoản đích mặc định thường là root; chính sách có thể thay đổi mặc định đó.

```bash
sudo -- id
sudo -u labid_app -- id
```

Dấu `--` kết thúc phần tùy chọn của `sudo`. Nó giúp tách rõ tùy chọn của `sudo` với chương trình và đối số phía sau.

Lệnh thứ hai chạy `id` bằng labid_app rồi trả điều khiển về shell ban đầu. Nó không đổi danh tính của shell cha. Tài khoản đích được chọn để kiểm tra quyền, không nhất thiết là root.

| Nhu cầu | Lệnh hoặc cách làm |
| --- | --- |
| Quan sát danh tính của một lệnh dưới tài khoản đích | `sudo -u labid_app -- id` |
| Đọc tệp như tài khoản đích | `sudo -u labid_app -- cat /duong/dan/tuyet/doi` |
| Làm một chuỗi công việc trong môi trường đăng nhập đích | `sudo -i -u labid_app`, rồi kiểm tra `id`, `pwd` |
| Mở login shell quản trị khi thực sự cần | `sudo -i`, kiểm tra UID rồi thoát ngay sau công việc |
| Xem quyền mà chính sách công bố cho người gọi | `sudo -l` |

`sudo -i` dùng shell đăng nhập của tài khoản đích. `sudo -s` mở shell theo lựa chọn shell của môi trường/người gọi và không phải chế độ đăng nhập tương đương. Không giả định chúng cho cùng home, tệp khởi tạo hoặc biến môi trường. Với một việc có thể diễn đạt bằng một lệnh, hãy dùng lệnh cụ thể để dễ xác định phạm vi thực thi. [sudo(8)](https://manpages.debian.org/bookworm/sudo/sudo.8.en.html)

Ví dụ khi ứng dụng chạy bằng labid_app, phép thử có ích là:

```bash
sudo -u labid_app -- cat /srv/labid-demo/private/note.txt
```

Thử bằng root có thể thành công nhờ quyền của root, trong khi ứng dụng vẫn bị từ chối. Bản thân việc chuyển sang đúng UID cũng chưa tái tạo mọi điều kiện của dịch vụ: working directory, biến môi trường, nhóm do trình quản lý dịch vụ cấp, AppArmor, namespace và hạn chế của unit có thể khác.

## 5. Phân biệt xác thực, cấp quyền và thời hạn đã lưu

Ba câu hỏi phải được xét riêng:

1. **Xác thực:** người gọi đã chứng minh danh tính theo yêu cầu chưa?
2. **Cấp quyền:** người gọi có được chạy lệnh này với tài khoản đích này không?
3. **Truy cập tài nguyên:** sau khi lệnh chạy, danh tính của nó có đọc/ghi được tài nguyên không?

Một mật khẩu đúng không tạo ra quyền chưa được cấp. Ngược lại, lệnh được chính sách cho phép vẫn có thể bị hệ thống tệp từ chối sau khi đã chạy dưới tài khoản đích.

Theo cấu hình sudoers thông dụng, `sudo` hỏi mật khẩu của **người gọi**, khác với `su` của người dùng thường. Chính sách có thể yêu cầu cơ chế khác, chọn mật khẩu khác hoặc cho phép `NOPASSWD`; hãy đọc lời nhắc và chính sách thực tế. Không suy ra rằng mọi máy đều dùng một cách xác thực. [sudoers(5)](https://manpages.debian.org/bookworm/sudo/sudoers.5.en.html)

### 5.1. Vì sao sudo không hỏi mật khẩu?

Một số khả năng:

- Thời hạn xác thực trước đó còn hiệu lực trong ngữ cảnh được chính sách chấp nhận.
- Quy tắc cho lệnh này không yêu cầu mật khẩu.
- Người gọi hoặc phương thức xác thực đang thuộc trường hợp được miễn hỏi lại.

Không nên coi “không hỏi mật khẩu” là bằng chứng bạn đang ở trong root shell. Chạy `id` trong shell hiện tại và `sudo -- id` là hai phép quan sát khác nhau.

Các tùy chọn thường dùng:

```bash
sudo -v
sudo -k
sudo -n -- id
```

- `-v` xác thực hoặc cập nhật thời hạn đã lưu mà không chạy lệnh công việc.
- `-k` khi dùng riêng vô hiệu hóa thời hạn xác thực được áp dụng; lần chạy sau có thể phải xác thực lại.
- `-n` không hỏi tương tác. Nếu cần hỏi mật khẩu hoặc tương tác khác, lệnh thất bại để bên gọi xử lý.

Bản `sudo` truyền thống còn có `-K` để xóa các bản ghi thời hạn đã lưu của người dùng; đọc manual cục bộ trước khi dùng trên triển khai khác. Không coi một số phút cụ thể là hằng số: phạm vi cache và thời hạn là tham số chính sách.

**Thoát root shell và chạy `sudo -k` không thu hồi quyền của tiến trình đặc quyền đã khởi chạy trước đó.** Nếu đã chạy một tác vụ nền, tác vụ có thể tiếp tục sống sau khi shell kết thúc. Cũng cần phân biệt việc hết thời hạn xác thực với việc xóa quyền trong sudoers.

### 5.2. Đọc sudo -l đúng mục đích

```bash
sudo -l
sudo -l -u labid_app
```

Đọc tài khoản có thể chạy thay, chương trình được phép, giới hạn đối số và các tùy chọn áp dụng. Việc `sudo -u labid_app -- id` thành công không đảm bảo `sudo -u labid_app -- cat ...` cũng được cấp quyền.

Trên Ubuntu được cài theo cấu hình thông thường, nhóm `sudo` thường có quyền quản trị rộng. Chỉ thêm người vào nhóm đó khi chủ đích là cấp khả năng quản trị tương ứng; một nhu cầu đọc tệp riêng lẻ không tự đòi hỏi quyền này. Khi chính sách cần thay đổi, quản trị viên dùng quy trình với `visudo` và kiểm tra cú pháp, đồng thời đánh giá chương trình được cấp có cho phép chạy lệnh con hay sửa mã sẽ được thực thi hay không.

Bài này không yêu cầu sửa `/etc/sudoers`, cấp `NOPASSWD: ALL` hoặc thêm tài khoản lab vào nhóm `sudo`.

## 6. Môi trường và dấu nháy: lệnh được diễn giải ở đâu?

Chuyển UID không đảm bảo chuyển mọi thứ sang ngữ cảnh mong muốn. Hãy quan sát:

```bash
pwd
printf 'HOME=%s\nUSER=%s\nPATH=%s\n' "$HOME" "$USER" "$PATH"
umask
```

Chạy lại bên trong shell đích để so sánh. Một chương trình có thể chạy đúng UID nhưng vẫn đọc nhầm cấu hình do thư mục hiện tại hoặc đường dẫn tương đối.

### 6.1. Biến có thể được thay trước khi sudo chạy

Xét lệnh:

```bash
sudo -u labid_app -- printf '%s\n' "$HOME"
```

Shell đang gọi thay `"$HOME"` thành một đối số trước khi `sudo` nhận lệnh. Chương trình `printf` đích chỉ in đối số đó. Kết quả không chứng minh home của tài khoản đích được cấu hình thế nào.

Muốn xem biến trong môi trường mà chương trình đích nhận, dùng chương trình đọc biến tại đó:

```bash
sudo -u labid_app -- /usr/bin/printenv HOME
```

Hoặc để shell đích diễn giải biến:

```bash
sudo -u labid_app -- /bin/sh -c 'printf "HOME=%s\n" "$HOME"'
```

Dấu nháy đơn bảo vệ chuỗi khỏi việc shell ngoài thay `$HOME`; shell bên trong mới mở rộng nó. Giá trị cuối cùng vẫn chịu ảnh hưởng của chính sách môi trường. Nếu mục tiêu là làm việc trong login shell đích, dùng `sudo -i -u labid_app` rồi kiểm tra trực tiếp.

Không nối dữ liệu chưa tin cậy vào chuỗi `sh -c`. Với chương trình nhận được đối số trực tiếp, truyền các đối số riêng và đặt dấu nháy cho biến ở shell gọi sẽ dễ kiểm soát hơn.

### 6.2. sudo không mặc nhiên khởi chạy shell cho mọi lệnh

```bash
sudo -u labid_app -- id
```

Ở đây chương trình đích là `id`, không cần một shell đích để phân tích chuỗi lệnh. Các ký hiệu như `>`, `|` và `*` viết trực tiếp trong dòng lệnh vẫn do shell gọi xử lý.

Muốn dùng lệnh dựng sẵn như `cd`, phải có shell thực hiện nó. Nhưng chạy `cd` trong shell con không đổi thư mục của shell cha:

```bash
sudo -u labid_app -- /bin/sh -c 'cd /home/labid_app && pwd'
pwd
```

Hai dòng `pwd` có thể in hai thư mục khác nhau mà không có lỗi nào.

## 7. sudo và chuyển hướng: ai mở tệp?

Các ví dụ dưới dùng đường dẫn được tạo ở phần thực hành. Chỉ chạy sau khi chuẩn bị lab.

Lệnh thường gây nhầm:

```bash
sudo printf 'mode=demo\n' > /srv/labid-demo/admin/config.txt
```

Shell thường mở tệp ở vế `>` trước khi gọi `sudo`. Nếu shell không có quyền ghi, thao tác thất bại ngay và chương trình `printf` phía sau `sudo` chưa được chạy. Đưa `sudo` trước chương trình không nâng quyền cho chính shell đang gõ lệnh.

Một cách ghi nối vào tệp với chương trình mở tệp dưới quyền quản trị:

```bash
printf 'mode=demo\n' | sudo tee -a /srv/labid-demo/admin/config.txt > /dev/null
```

Trong lệnh này:

- `printf` chạy bằng tài khoản thường, tạo dữ liệu.
- `tee` được `sudo` chạy với quyền đích, mở và ghi tệp.
- `-a` yêu cầu ghi nối; thiếu `-a`, `tee` sẽ ghi đè nội dung.
- `> /dev/null` do shell ngoài xử lý, chỉ bỏ phần đầu ra mà `tee` in lại.

Nếu đã được cấp quyền chạy shell quản trị và cần shell thực hiện chuyển hướng:

```bash
sudo -- /bin/sh -c 'printf "mode=demo\n" >> /srv/labid-demo/admin/config.txt'
```

Cả `printf` và `>>` khi đó được diễn giải trong shell đích. Cách này có phạm vi quyền rộng hơn một chương trình ghi tệp cụ thể; đừng mặc nhiên cấp shell chỉ để giải quyết một lỗi chuyển hướng.

Tương tự, trong `sudo cat file | grep pattern`, phần `grep` vẫn chạy bằng tài khoản thường. Trong `cat file | sudo tee destination`, phần `cat` vẫn phải có quyền đọc nguồn bằng tài khoản thường. Hãy phân tích từng tiến trình, từng đầu vào và từng tệp được mở.

## 8. Ubuntu, tài khoản root và tài khoản dịch vụ

Ubuntu mặc định khóa xác thực bằng mật khẩu của root. Điều đó không xóa UID 0 và không ngăn một người được cấp quyền dùng `sudo` để chạy hành động quản trị. Vì thế, `su - root` thất bại trong khi `sudo -- id` thành công có thể hoàn toàn phù hợp với cấu hình mặc định. Không cần đặt mật khẩu root để hoàn thành bài. [Tài liệu Ubuntu về root và sudo](https://ubuntu.com/server/docs/how-to/security/user-management/)

Tài khoản dịch vụ có thể dùng shell `nologin`. Login shell không khả dụng không đồng nghĩa tài khoản đó không thể là danh tính thực thi của một chương trình được quản trị viên cho phép chạy. Việc chạy lệnh trực tiếp bằng `sudo -u` còn phụ thuộc vào chính sách và kiểm tra tài khoản/PAM trên máy.

Khi chẩn đoán một dịch vụ, đừng tự đổi shell đăng nhập hay mở mật khẩu của tài khoản dịch vụ chỉ để có terminal. Hãy kiểm tra tài khoản đích, chạy phép thử nhỏ được phép và đối chiếu với cấu hình thực tế của trình quản lý dịch vụ. Phần lab sau dùng tài khoản riêng có Bash để quan sát sự khác biệt mà không sửa tài khoản hệ thống.

## 9. Lab: chứng minh danh tính và quyền truy cập

### 9.1. Dữ kiện và điều kiện bắt đầu

Lab sử dụng đúng các đối tượng sau:

| Đối tượng | Giá trị | Vai trò |
| --- | --- | --- |
| Người thao tác | Tài khoản thường hiện tại, đã được cấp quyền sudo quản trị | Chuẩn bị lab và thực hiện phép so sánh |
| Tài khoản đích | `labid_app` | Tài khoản thường, có Bash, không được thêm vào nhóm sudo |
| Nhóm chính của tài khoản đích | `labid_app` | Do `useradd -U` tạo |
| Thư mục lab | `/srv/labid-demo` | Gốc chứa dữ liệu thực hành |
| Thư mục riêng | `/srv/labid-demo/private` | Chỉ labid_app được truy cập theo quyền owner |
| Thư mục quản trị | `/srv/labid-demo/admin` | Người thường được đi qua nhưng không được ghi |

Mọi dữ liệu chỉ là chuỗi demo. Không đặt khóa riêng, mật khẩu hoặc cấu hình thật vào lab.

Trước khi tạo, chạy từng lệnh và đọc kết quả:

```bash
id -u
sudo -v
sudo -l
getent passwd labid_app
getent group labid_app
sudo ls -ld -- /home/labid_app /srv/labid-demo
```

Điều kiện tiếp tục:

- `id -u` khác 0: bạn đang ở tài khoản thường.
- `sudo -v` thành công và chính sách thực tế cho phép các lệnh quản trị trong lab.
- Hai lệnh `getent` không tìm thấy tài khoản/nhóm được đặt tên.
- Lệnh `ls` cho biết **cả hai** đường dẫn chưa tồn tại.

Nếu tên hoặc đường dẫn đã có sẵn, dừng phần tạo. Không tái sử dụng dữ liệu chưa rõ nguồn gốc, không xóa hay ghi đè để cố làm cho lab chạy được. Nếu lỗi là thiếu quyền hoặc không kết nối được nguồn tài khoản, không coi đó là bằng chứng đối tượng chưa tồn tại.

### 9.2. Chuẩn bị tài khoản và dữ liệu

Chỉ thực hiện sau khi các điều kiện trên đạt:

```bash
sudo useradd -m -U -s /bin/bash labid_app

sudo install -d -o root -g root -m 0755 /srv/labid-demo
sudo install -d -o labid_app -g labid_app -m 0700 /srv/labid-demo/private
sudo install -d -o root -g root -m 0755 /srv/labid-demo/admin

printf 'owner=root\n' | sudo tee /srv/labid-demo/admin/config.txt > /dev/null
sudo chmod 0644 /srv/labid-demo/admin/config.txt

sudo -u labid_app -- /bin/sh -c 'umask 077; printf "owner=labid_app\n" > /srv/labid-demo/private/note.txt'
```

Tài khoản mới chưa được đặt mật khẩu để người dùng thường đăng nhập bằng mật khẩu. Lab vẫn có thể chạy các lệnh dưới danh tính đó nhờ quyền đã cấp cho tài khoản quản trị.

Kiểm tra trạng thái đã tạo:

```bash
getent passwd labid_app
id labid_app
sudo passwd -S labid_app
sudo ls -ld /srv/labid-demo /srv/labid-demo/private /srv/labid-demo/admin
sudo ls -l /srv/labid-demo/private/note.txt /srv/labid-demo/admin/config.txt
```

Kết quả mong đợi về quyền:

```text
/srv/labid-demo                     root:root               0755
/srv/labid-demo/private             labid_app:labid_app     0700
/srv/labid-demo/private/note.txt     labid_app:labid_app     0600
/srv/labid-demo/admin               root:root               0755
/srv/labid-demo/admin/config.txt    root:root               0644
```

UID/GID cụ thể do hệ thống cấp; không sửa chúng để trùng một con số minh họa. Với cấu hình mặc định và tài khoản vừa tạo, đầu ra `passwd -S` thể hiện mật khẩu bị khóa, thường bằng trạng thái `L`.

Nếu bất kỳ lệnh tạo nào thất bại, dừng và đọc lỗi trước khi chạy tiếp. Không dùng kết quả của một lab chỉ tạo được một phần để kết luận về cơ chế `sudo`.

### 9.3. So sánh một lệnh với một shell mới

Ở shell người quản trị:

```bash
cd /srv/labid-demo
id
pwd
sudo -u labid_app -- id
id
```

Hai lần `id` ngoài cùng phải vẫn là tài khoản thường của bạn. Dòng `id` được chạy qua `sudo -u` phải mang UID của labid_app và không tự có nhóm `sudo`.

Quan sát sâu hơn bằng một shell con:

```bash
sudo -u labid_app -- /bin/sh -c 'id; pwd; printf "HOME=%s\n" "$HOME"; grep -E "^(Uid|Gid|Groups):" /proc/$$/status'
```

Ghi lại UID/GID thực, hiệu lực và nhóm của tiến trình đích. Với cấu hình lab thông thường, các cột UID là UID của labid_app. Không dùng UID thực của shell con để kết luận rằng người gõ lệnh ban đầu chính là labid_app.

Lệnh `sudo -u` trực tiếp thông thường giữ working directory của nơi gọi; trong bước này đó là `/srv/labid-demo`. Giá trị `HOME` chịu chính sách môi trường. Quan sát rồi mới kết luận, thay vì suy từ tên người dùng.

Tiếp theo mở login shell đích:

```bash
sudo -i -u labid_app
```

**Trong shell labid_app**, chạy:

```bash
id
pwd
printf 'HOME=%s\nUSER=%s\n' "$HOME" "$USER"
grep -E '^(Uid|Gid|Groups):' /proc/$$/status
exit
```

Với home hợp lệ vừa tạo và tệp khởi tạo mặc định, `pwd` và `HOME` dự kiến đều chỉ đến `/home/labid_app`. Sau `exit`, ở shell cha:

```bash
id
pwd
```

Kết quả phải trở lại danh tính người quản trị và working directory của shell cha. Nếu khác, xác định lớp shell đang đứng trước khi làm phép thử tiếp theo.

### 9.4. Kiểm tra truy cập bằng hành động thật

Đọc tệp riêng bằng tài khoản thường hiện tại:

```bash
cat /srv/labid-demo/private/note.txt
printf 'exit=%s\n' "$?"
```

Mong đợi: bị từ chối và mã thoát khác 0. Mặc dù bạn được phép dùng `sudo`, lệnh `cat` này chưa được chạy qua `sudo`. Quyền quản trị có thể sử dụng không làm mọi tiến trình hiện tại tự trở thành root.

Đọc đúng tệp bằng tài khoản đích:

```bash
sudo -u labid_app -- cat /srv/labid-demo/private/note.txt
printf 'exit=%s\n' "$?"
```

Mong đợi: in `owner=labid_app`, mã thoát bằng 0.

Thử ghi nối vào tệp cấu hình của root bằng labid_app:

```bash
sudo -u labid_app -- /bin/sh -c 'printf "should-fail\n" >> /srv/labid-demo/admin/config.txt'
printf 'exit=%s\n' "$?"
```

Mong đợi: shell đích báo lỗi mở tệp, mã thoát khác 0. Lệnh được `sudo` cho chạy nhưng labid_app không có quyền ghi vào tệp root sở hữu ở mode 0644.

Không sửa thành 0777 để làm phép thử thành công. Kết quả bị từ chối ở đây là bằng chứng mô hình quyền đang hoạt động đúng theo dữ kiện.

### 9.5. Tái hiện lỗi chuyển hướng và cách viết đúng

Đảm bảo đã thoát shell đích và `id -u` vẫn khác 0. Sau đó:

```bash
sudo printf 'outer-shell-write\n' > /srv/labid-demo/admin/config.txt
printf 'exit=%s\n' "$?"
```

Mong đợi: lỗi chuyển hướng do shell thường không ghi được tệp. Nội dung `owner=root` vẫn còn, vì shell chưa mở được tệp để cắt ngắn nó.

Bây giờ ghi nối có chủ đích:

```bash
printf 'added-by-tee\n' | sudo tee -a /srv/labid-demo/admin/config.txt > /dev/null
printf 'exit=%s\n' "$?"
sudo cat /srv/labid-demo/admin/config.txt
```

Mong đợi: mã thoát của pipeline bằng 0 khi các chương trình hoạt động bình thường; tệp có dòng đầu `owner=root` và dòng mới `added-by-tee`. Trong Bash mặc định, mã thoát của pipeline là mã thoát của phần cuối; nếu viết quy trình cần phát hiện lỗi ở mọi phần, xem xét `set -o pipefail` thay vì chỉ dựa vào phần cuối. Các quy tắc mở rộng biến, chuyển hướng và pipeline thuộc trách nhiệm của shell. [bash(1)](https://man7.org/linux/man-pages/man1/bash.1.html)

Lab đã chứng minh hai điều khác nhau:

- Chạy một chương trình với quyền cao không đổi quyền của shell ngoài.
- Cho phép chuyển sang labid_app không làm labid_app có quyền ghi tệp của root.

### 9.6. So sánh su với sudo mà không mở mật khẩu root

Sau bước tạo, labid_app chưa có mật khẩu dùng được. Nếu chạy từ tài khoản thường:

```bash
su --pty --login labid_app
```

Với PAM mặc định, `su` sẽ đòi xác thực tài khoản đích. Bạn chưa có mật khẩu đích để hoàn tất phép đăng nhập này. Có thể dùng Ctrl+C để hủy; không nhập mật khẩu người quản trị với giả định nó là mật khẩu của labid_app.

Đối chiếu với:

```bash
sudo -u labid_app -- id
```

Lệnh này dựa vào quyền của người gọi và cơ chế xác thực của `sudo`, nên trong lab được cấp quyền đầy đủ, nó vẫn có thể chạy. Khóa mật khẩu tài khoản đích không đồng nghĩa với cấm mọi cách thực thi dưới UID đó.

**Bước tùy chọn, chỉ trên máy ảo riêng:** nếu cần quan sát một lần `su` thành công, đặt mật khẩu tạm cho tài khoản lab bằng lời nhắc tương tác:

```bash
sudo passwd labid_app
su --pty --login labid_app
```

Ở lời nhắc `su`, nhập mật khẩu vừa đặt cho labid_app. Không đưa mật khẩu vào đối số lệnh, pipeline hoặc nội dung ghi chép. Trong shell đích, chạy `id`, `pwd`, rồi `exit`.

Sau khi trở lại shell người quản trị, khóa lại mật khẩu:

```bash
sudo passwd -l labid_app
sudo passwd -S labid_app
sudo -u labid_app -- id
```

Mong đợi: mật khẩu trở về trạng thái khóa và phép chạy `id` qua quyền sudo của quản trị viên vẫn hoạt động. Khóa mật khẩu chỉ tác động đến xác thực bằng mật khẩu đó; nó không kết thúc phiên đang mở, không thu hồi quyền sudo của người gọi và không tự vô hiệu hóa phương thức như khóa SSH nếu phương thức ấy đã được cấu hình.

Không thực hiện bước tùy chọn bằng tài khoản root hoặc tài khoản dịch vụ thật. Nếu bỏ qua bước này, bạn vẫn hoàn thành được các mục tiêu kiểm tra danh tính và quyền hiệu lực của lab.

### 9.7. Quan sát thời hạn xác thực

Ở shell quản trị ban đầu:

```bash
sudo -k
sudo -n -u labid_app -- /usr/bin/id
printf 'exit=%s\n' "$?"
```

Với quy tắc yêu cầu mật khẩu và chưa còn thời hạn hợp lệ, lệnh `-n` dự kiến thất bại thay vì hiện lời nhắc. Nếu nó thành công, ghi nhận khả năng chính sách miễn xác thực hoặc cơ chế khác đang áp dụng; không cố thay chính sách để tạo kết quả giống ví dụ.

Tiếp theo:

```bash
sudo -v
sudo -n -u labid_app -- /usr/bin/id
printf 'exit=%s\n' "$?"
```

Với cache thời hạn dương được bật trong cùng ngữ cảnh và quy tắc cho phép lệnh, lần chạy ngay sau `sudo -v` dự kiến thành công. Cấu hình yêu cầu xác thực mỗi lần có thể cho kết quả khác. Điều cần học là nối kết kết quả với chính sách đang áp dụng, không học thuộc một số phút.

Kết thúc các phép thử:

```bash
id
sudo -k
```

Dữ liệu lab được giữ lại để bạn đối chiếu. Nếu đã làm bước đặt mật khẩu tạm, xác nhận đã khóa lại trước khi rời máy ảo. Không có lệnh xóa đệ quy trong bài; chỉ dọn đối tượng sau khi đã đối chiếu đúng tên, đường dẫn và không còn tiến trình cần sử dụng chúng.

## 10. Quy trình chẩn đoán theo bằng chứng

Khi một lệnh thất bại, chép lại lệnh chính xác và thông báo lỗi trước khi thay quyền. Một chuỗi điều tra có ích:

1. **Xác định shell gọi.** Chạy `id`, `pwd`; kiểm tra mình đang ở lớp shell nào.
2. **Xác định chương trình đích.** Đâu là chương trình được `sudo` chạy, đâu là shell thực hiện chuyển hướng hoặc mở rộng biến?
3. **Kiểm tra quyền được cấp.** Dùng `sudo -l`, đọc tài khoản đích, đường dẫn chương trình và đối số.
4. **Quan sát danh tính khi thực thi.** Chạy `sudo -u <tai_khoan> -- id` nếu được phép, hoặc thêm phép ghi nhận danh tính vào đúng ngữ cảnh kiểm thử được phê duyệt.
5. **Thử đúng thao tác trên đúng tài nguyên.** Đọc tệp, mở tệp để ghi hoặc đi qua thư mục có thể cần những quyền khác nhau.
6. **Đối chiếu lớp hạn chế còn lại.** Khi UID/nhóm và quyền tệp đã phù hợp, mới xem ACL, mount, cơ chế kiểm soát bắt buộc và ngữ cảnh dịch vụ.

Ví dụ khảo sát đường dẫn của lab:

```bash
namei -l /srv/labid-demo/admin/config.txt
ls -ld /srv /srv/labid-demo /srv/labid-demo/admin
ls -l /srv/labid-demo/admin/config.txt
sudo -u labid_app -- id
```

Với đường dẫn riêng mà người gọi không đi qua được, quản trị viên có thể cần chạy lệnh khảo sát qua `sudo`. Nhưng hành động đọc/ghi thử vẫn phải chạy bằng danh tính đang cần chẩn đoán.

Nếu có ACL và công cụ tương ứng đã cài:

```bash
getfacl /srv/labid-demo/admin/config.txt
```

Quyền trên tệp cuối không đủ: tiến trình cần quyền tìm kiếm `x` trên từng thư mục cha. Đối với một tệp đã tồn tại, ghi nội dung chủ yếu cần quyền ghi trên tệp và khả năng đi qua đường dẫn; tạo, xóa hoặc đổi tên một mục liên quan đến quyền trên thư mục chứa nó. Đừng đổi cả cây thư mục khi chưa biết thao tác nào đang bị từ chối.

| Dấu hiệu | Hướng kiểm tra trước |
| --- | --- |
| `su` báo xác thực thất bại | Tài khoản đích, mật khẩu đích, trạng thái tài khoản và PAM; không giả định mật khẩu sudo dùng được |
| `sudo` báo người gọi không được phép | Chính sách cấp quyền, tài khoản RunAs, chương trình và đối số |
| `sudo -n` báo cần mật khẩu | Không còn thời hạn xác thực phù hợp hoặc chính sách yêu cầu xác thực; xử lý nhánh thất bại trong tự động hóa |
| Shell báo không mở được tệp ở dấu `>` | Danh tính của shell thực hiện chuyển hướng, trước khi chương trình đích chạy |
| `sudo -u ... cat` chạy nhưng báo không đọc được | Quyền tài khoản đích, nhóm, các thư mục cha, ACL và hạn chế khác |
| Đúng UID nhưng chương trình đọc nhầm cấu hình | `HOME`, working directory, đường dẫn tương đối, `PATH`, tệp khởi tạo |
| Tra tài khoản thấy nhóm mới nhưng phiên hiện tại chưa có | Phân biệt cơ sở dữ liệu nhóm với nhóm của tiến trình; tạo phiên mới phù hợp |
| Root vẫn không ghi được | Tệp/thư mục chỉ đọc, thuộc tính tệp, NFS, AppArmor hoặc giới hạn namespace; tránh kết luận rằng UID 0 bỏ qua mọi cơ chế |

Không mặc định sửa bằng `sudo -E` để giữ toàn bộ môi trường, `chmod -R 777` hoặc chạy ứng dụng lâu dài bằng root. Mỗi thay đổi cần gắn với nguyên nhân đã được chứng minh. Trong bài này, lỗi ghi của labid_app vào tệp cấu hình root là kết quả mong đợi, không phải lỗi cần “sửa”.

## 11. Ghi nhận thao tác và giới hạn của bằng chứng

Trong máy dùng journal, quản trị viên có thể xem các bản ghi gần đây của triển khai truyền thống:

```bash
sudo journalctl --since '-10 min' _COMM=sudo
sudo journalctl --since '-10 min' _COMM=su
```

Bộ lọc phụ thuộc tên tiến trình và nơi triển khai gửi log. Kết quả rỗng không chứng minh chưa có thao tác. Nếu máy dùng rsyslog và được cấu hình ghi xác thực vào `/var/log/auth.log`, có thể kiểm tra tệp đó theo quyền được cấp.

Nhật ký sự kiện sudo thường hỗ trợ đối chiếu người gọi, tài khoản đích và lệnh được yêu cầu; phạm vi ghi nhận còn do cấu hình quyết định. Việc ghi toàn bộ đầu vào/đầu ra là tính năng riêng cần được cấu hình, không mặc nhiên tồn tại. Một bản ghi mở root shell cũng không tự liệt kê mọi lệnh được gõ bên trong shell ấy.

Một ghi chép lab hữu ích có dạng:

```text
Người gọi: tài khoản quản trị thường của máy ảo
Tài khoản đích: labid_app
Lệnh thử: sudo -u labid_app -- /bin/sh -c 'printf "should-fail\n" >> /srv/labid-demo/admin/config.txt'
Danh tính đã quan sát: UID hiệu lực của labid_app, không phải 0
Tài nguyên: config.txt, root:root, mode 0644
Kết quả: không mở được tệp để ghi, mã thoát khác 0
Kết luận: sudo đã cho chạy shell đích; quyền ghi của tài khoản đích không đủ
```

Ghi rõ số UID/GID thực tế bạn quan sát, thời điểm và thông báo lỗi của máy mình. Không ghi mật khẩu, token hoặc dữ liệu bí mật vào đối số lệnh để tránh chúng xuất hiện trong lịch sử, danh sách tiến trình hay nhật ký.

## 12. Bài tập tự kiểm tra

Hãy trả lời trước khi đọc phần đối chiếu. Các tình huống độc lập, không yêu cầu sửa chính sách hệ thống.

### Bài 1 — Một dòng tra cứu có chuyển danh tính không?

Bạn đang đăng nhập bằng tài khoản `operator`. Lệnh `id labid_app` in đúng các nhóm của labid_app. Ngay sau đó bạn chạy `cat` vào thư mục 0700 của labid_app và bị từ chối.

Giải thích kết quả, rồi viết một lệnh kiểm tra danh tính của chương trình được chạy bằng labid_app.

### Bài 2 — Người dùng nào có mật khẩu đang được hỏi?

Trên máy dùng cấu hình PAM/sudoers thông thường:

- `su - labid_app` hiện lời nhắc mật khẩu.
- `sudo -u labid_app -- id` cũng hiện lời nhắc mật khẩu.

Hai lời nhắc thường yêu cầu mật khẩu của ai? Vì sao nhập đúng mật khẩu của operator không đảm bảo dùng được `su`?

### Bài 3 — HOME đã được mở rộng ở đâu?

Lệnh sau in home của operator:

```bash
sudo -u labid_app -- printf '%s\n' "$HOME"
```

Có đủ căn cứ để kết luận `sudo` đã chạy sai UID không? Nêu hai phép quan sát phù hợp hơn.

### Bài 4 — Được phép chạy nhưng vẫn không ghi được

Trong lab, lệnh `sudo -u labid_app -- id` thành công. Lệnh chạy shell bằng labid_app để ghi nối vào `admin/config.txt` thất bại.

Hãy tách hai tầng quyết định đã xảy ra. Có nên thêm labid_app vào nhóm sudo để giải quyết yêu cầu “kiểm tra quyền của ứng dụng” không?

### Bài 5 — Chuyển hướng và cache

Một người chạy `sudo printf ... > config.txt`, nhận lỗi từ Bash rồi mở root shell. Sau công việc, họ chạy `sudo -k` ở một terminal khác và tin rằng root shell cũ đã mất quyền.

Chỉ ra hai hiểu nhầm và nêu cách kiểm tra/khắc phục tương ứng.

### Bài 6 — Phép thử root không đại diện cho dịch vụ

Root đọc được tệp cấu hình, nhưng dịch vụ chạy bằng tài khoản khác không đọc được. Bạn đã chạy đúng UID dịch vụ bằng `sudo -u` nhưng kết quả vẫn khác dịch vụ thật.

Nêu các thông tin tiếp theo cần đối chiếu mà không thay dịch vụ sang root.

## 13. Gợi ý đối chiếu bài tập

**Bài 1.** `id labid_app` chỉ tra cứu tài khoản. Shell và lệnh `cat` trực tiếp vẫn mang danh tính operator. Dùng `sudo -u labid_app -- id` để quan sát một lệnh đích, sau đó thử đọc đúng tệp bằng `sudo -u labid_app -- cat ...` nếu chính sách cho phép.

**Bài 2.** `su` của người dùng thường thường hỏi mật khẩu labid_app; `sudo` theo sudoers thông dụng hỏi mật khẩu operator. Đây là hai cơ chế và hai chủ thể xác thực khác nhau. Quy tắc PAM hoặc sudoers tùy chỉnh có thể thay đổi hành vi, nên phải đọc lời nhắc và cấu hình thực tế.

**Bài 3.** Chưa đủ căn cứ. Shell ngoài đã thay `$HOME` thành đối số trước khi chạy `sudo`. Dùng `sudo -u labid_app -- id` để kiểm tra danh tính và `sudo -u labid_app -- /usr/bin/printenv HOME` để đọc biến do chương trình đích nhận. Nếu cần ngữ cảnh login shell, mở `sudo -i -u labid_app` rồi kiểm tra bên trong.

**Bài 4.** Tầng đầu là sudo cho phép người gọi thực thi shell dưới tài khoản đích. Tầng sau là kiểm tra quyền truy cập tệp của tiến trình đích. Labid_app không có quyền ghi mode 0644 của root. Thêm nhóm sudo làm thay đổi khả năng quản trị, không chứng minh hoặc sửa đúng quyền tệp của ứng dụng.

**Bài 5.** Dấu `>` do shell ngoài xử lý nên đặt sudo trước printf không giúp shell đó ghi tệp. Dùng chương trình mở tệp đã được cấp quyền, chẳng hạn `tee -a` khi muốn ghi nối. Ngoài ra, `sudo -k` chỉ tác động đến thời hạn xác thực, không đổi UID của root shell đang sống; phạm vi cache cũng có thể phân biệt terminal. Phải thoát root shell, kiểm tra lại `id`, đồng thời quản lý riêng các tiến trình đặc quyền đã khởi chạy.

**Bài 6.** So sánh nhóm bổ sung và nhóm chính thực tế, đường dẫn và quyền tìm kiếm thư mục cha, ACL, working directory, biến môi trường và hạn chế của unit/systemd, AppArmor, mount hoặc namespace. Phép thử bằng sudo là một điểm quan sát có kiểm soát; nó không tự sao chép toàn bộ ngữ cảnh của dịch vụ.

## 14. Tiêu chí hoàn thành thực hành

Bạn hoàn thành khi ghi lại được bằng chứng cho các điểm sau:

- `sudo -u labid_app -- id` chạy dưới UID đích, trong khi shell cha giữ nguyên danh tính.
- Login shell đích có home/working directory được quan sát và bạn thoát về đúng shell cha.
- Labid_app đọc được tệp riêng của mình nhưng bị từ chối ghi tệp cấu hình root.
- Bạn giải thích được vì sao chuyển hướng bên ngoài thất bại và vì sao `tee` được cấp quyền có thể mở tệp.
- Bạn phân biệt được mật khẩu đích của su, xác thực người gọi của sudo và quyết định cấp quyền.
- Bạn không coi biến môi trường, cache xác thực hoặc phép thử bằng root là bằng chứng thay thế cho danh tính và thao tác thực tế.
- Nếu đã đặt mật khẩu tạm cho tài khoản lab, bạn đã khóa lại và xác nhận trạng thái sau thực hành.

Để tra cứu theo đúng phiên bản đang dùng, mở `man su`, `man sudo`, `man sudoers`, `man id` và `man bash` trên máy lab. Các phần cần chú ý là login shell, môi trường lệnh, thời hạn xác thực, chuyển hướng và danh tính tiến trình.
