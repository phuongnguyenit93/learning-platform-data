# Tạo tài khoản bằng adduser, chỉnh sửa bằng usermod và xóa bằng deluser trên Ubuntu

## Mục tiêu và phạm vi

Quản lý tài khoản là quản lý một vòng đời: tạo đúng danh tính, cấp nhóm phù hợp, thay đổi thuộc tính và thu hồi khi không còn dùng. Tên đăng nhập chỉ là một phần; quyền trên tệp gắn với UID/GID, còn dữ liệu và tiến trình có thể tồn tại ngoài thời điểm bản ghi tài khoản được sửa.

Sau bài học, bạn có thể:

- Tạo tài khoản cục bộ thông thường bằng adduser trên Ubuntu.
- Kiểm tra UID, GID, nhóm, home và shell trước/sau thay đổi.
- Dùng usermod để sửa thuộc tính, đặc biệt phân biệt -aG với -G và -g.
- Hiểu phạm vi của đổi login, đổi home và khóa mật khẩu.
- Phân biệt xóa tài khoản, bỏ thành viên nhóm và xóa dữ liệu bằng deluser.
- Thực hiện lab trên một tài khoản mới, không đụng tài khoản quản trị đang dùng.

Bài học dành cho tài khoản cục bộ. Tài khoản từ LDAP, Active Directory hoặc nguồn NSS khác cần được quản lý tại hệ thống danh tính tương ứng. Không dùng lệnh sửa tài khoản cục bộ để cố thay đổi một tài khoản từ xa.

Các thao tác ghi cần quyền quản trị đã được cấp. Thực hành trên máy ảo Ubuntu có console và một tài khoản quản trị riêng đang hoạt động; không dùng tài khoản làm bài làm đường quản trị duy nhất.

## 1. Ba công cụ trong vòng đời tài khoản

| Công cụ | Vai trò chính trong bài |
|---|---|
| adduser | Tạo người dùng theo lớp chính sách của Debian/Ubuntu, hoặc thêm người dùng vào nhóm với cú pháp khác |
| usermod | Thay đổi thuộc tính tài khoản cục bộ đã có |
| deluser | Xóa tài khoản hoặc bỏ thành viên khỏi một nhóm theo số đối số và tùy chọn |

Adduser khác useradd. Trên Debian/Ubuntu, adduser là lớp giao diện thuận tiện hơn, sử dụng cấu hình và các công cụ mức thấp để thực hiện công việc. Không suy ra adduser trên mọi bản phân phối là cùng chương trình hoặc có cùng hành vi.

Tương tự, deluser là giao diện có chính sách và cấu hình, khác việc chỉ biết cú pháp userdel. Tổng quan phù hợp Ubuntu có tại [Ubuntu Server: User management](https://ubuntu.com/server/docs/how-to/security/user-management/).

### Dùng trợ giúp của đúng máy

~~~bash
man adduser
man usermod
man deluser
~~~

Cấu hình của máy, phiên bản gói và các hook quản trị có thể làm thay đổi tác động. Đừng chỉ nhớ một giá trị UID hoặc một mode home từ máy mẫu rồi xem đó là quy tắc bắt buộc trên mọi Ubuntu.

## 2. Những dữ kiện cần kiểm tra

### 2.1. Tài khoản và định danh số

~~~bash
getent passwd labuser01
id labuser01
~~~

Getent truy vấn cơ sở dữ liệu theo Name Service Switch. Nó có thể trả người dùng cục bộ hoặc từ nguồn danh tính khác. Id cho biết UID, GID chính và các nhóm được xác định cho người dùng.

Một bản ghi passwd minh họa:

~~~text
labuser01:x:1002:1002:Tai khoan lab:/home/labuser01:/bin/bash
~~~

Đây là ví dụ cấu trúc, không phải UID/GID phải được cấp trên máy bạn.

| Trường | Ý nghĩa |
|---|---|
| Tên | Login name |
| Trường mật khẩu | Thường là ký hiệu tham chiếu, không phải mật khẩu rõ |
| UID | Định danh người dùng dạng số |
| GID | Nhóm chính dạng số |
| Comment | Thông tin mô tả, thường gọi là GECOS |
| Home | Thư mục nhà được khai báo |
| Shell | Shell đăng nhập được cấu hình |

Các bản ghi bảo mật liên quan mật khẩu không nên được đưa vào báo cáo học tập. Không cần đọc hoặc sao chép hash mật khẩu để xác nhận tài khoản được tạo.

### 2.2. Phân biệt cục bộ với toàn bộ nguồn NSS

Trên Ubuntu dùng glibc, có thể kiểm tra riêng nguồn files:

~~~bash
getent -s files passwd labuser01
~~~

Dùng truy vấn theo đúng tên thay vì liệt kê mọi tài khoản từ xa. Nếu máy có dịch vụ danh tính tập trung mà tra cứu đang lỗi, đừng kết luận tên trống chỉ từ một lần không nhận kết quả rồi tạo tài khoản cục bộ trùng tên.

Khi tên đã tồn tại, xác định đúng đối tượng và chủ sở hữu trước khi sửa. Không tái sử dụng một tài khoản có sẵn chỉ vì tên khớp với tên minh họa của bài.

### 2.3. Home, nhóm và tiến trình

~~~bash
getent group labteam01
ls -ld -- /home/labuser01
ps -u labuser01 -o pid,tty,cmd
~~~

Home trong ví dụ phải được đối chiếu với bản ghi thực tế. Kết quả ps là một lát cắt thông tin tiến trình, không phải toàn bộ kiểm kê quyền truy cập hoặc tác vụ đã lập lịch.

Trước một thay đổi lớn, ghi UID/GID, home, nhóm, shell và những dữ kiện cần hoàn tác. Đừng chỉ lưu tên tài khoản: quyền sở hữu tệp dùng định danh số.

## 3. Tạo tài khoản thông thường bằng adduser

### 3.1. Lệnh cơ bản

~~~bash
sudo adduser labuser01
~~~

Trong cấu hình thông thường, công cụ chọn UID/GID phù hợp, thiết lập nhóm theo chính sách, tạo home, chép các tệp khởi tạo và hỏi mật khẩu cùng thông tin mô tả nếu các bước đó chưa bị tùy chọn/cấu hình tắt.

Adduser thường tạo một nhóm cùng tên cho người dùng thông thường, nhưng chính sách nhóm và home có thể được cấu hình. Hãy xác nhận kết quả bằng id và getent. Tham khảo [adduser manual page](https://manpages.debian.org/bookworm/adduser/adduser.8.en.html).

Dùng mật khẩu riêng phù hợp chính sách máy, nhập qua cơ chế tương tác. Không đưa mật khẩu thật vào ví dụ, lịch sử shell hoặc tệp bài nộp.

### 3.2. Kiểm tra sau tạo

~~~bash
getent -s files passwd labuser01
id labuser01
getent group labuser01
ls -ld -- /home/labuser01
~~~

Bạn cần xác nhận tài khoản đúng loại, đúng home, đúng nhóm và shell phù hợp. Nếu đường dẫn home khác, dùng giá trị thật để kiểm tra thay vì tự tạo thêm thư mục mặc định.

Sự tồn tại của bản ghi không tự chứng minh mọi đường đăng nhập đã được cấu hình. SSH còn liên quan dịch vụ, chính sách và phương thức xác thực; bài không yêu cầu mở truy cập SSH cho tài khoản lab.

### 3.3. Tài khoản người dùng và tài khoản dịch vụ

Chế độ adduser --system có chính sách khác, thường liên quan UID hệ thống, shell và home dành cho dịch vụ. Không dùng nó cho tài khoản người thao tác chỉ để tránh bước hỏi mật khẩu.

Ngược lại, một dịch vụ không cần đăng nhập tương tác không nên tự được cấp shell, mật khẩu và các nhóm của người quản trị. Với dịch vụ do gói cài đặt, ưu tiên cơ chế tài khoản của gói và tài liệu tương ứng.

### 3.4. Hai đối số có thể là thao tác nhóm

~~~bash
sudo adduser labuser01 labteam01
~~~

Cú pháp này thêm người dùng đã có vào nhóm đã có; không tạo hai tài khoản. Cần đọc số đối số và tùy chọn của công cụ để biết tác động.

Trong phần chỉnh sửa, bài dùng usermod -aG để minh họa rõ sự khác nhau giữa nhóm bổ sung và nhóm chính.

## 4. Sửa tài khoản bằng usermod

### 4.1. Cấu trúc chung

~~~text
usermod TÙY_CHỌN LOGIN_HIỆN_TẠI
~~~

Một số tùy chọn cần nhận diện:

| Tùy chọn | Ý nghĩa chính | Điểm phải kiểm tra |
|---|---|---|
| -c | Sửa trường mô tả | Không đổi UID hay login |
| -aG | Thêm nhóm bổ sung, giữ các nhóm bổ sung khác | Nhóm phải có; -a dùng cùng -G |
| -G | Đặt lại danh sách nhóm bổ sung | Nhóm không nằm trong danh sách có thể bị loại |
| -g | Đổi nhóm chính | Khác với thêm thành viên nhóm bổ sung |
| -s | Đổi shell | Shell và chính sách đăng nhập phải phù hợp |
| -l | Đổi login name | Không tự đổi mọi đường dẫn, mail hay tham chiếu ứng dụng |
| -d | Đặt home được khai báo | Không tự đồng nghĩa đã di chuyển dữ liệu |
| -d kết hợp -m | Đổi home và yêu cầu chuyển nội dung | Cần kiểm kê, dừng sử dụng và kiểm tra kết quả |
| -u | Đổi UID | Tác động quyền sở hữu; cần kế hoạch riêng |
| -L / -U | Khóa/mở khóa mật khẩu | Không phải cơ chế thu hồi mọi kiểu truy cập |

Chi tiết phạm vi thay đổi có tại [usermod manual page](https://manpages.debian.org/bookworm/passwd/usermod.8.en.html).

### 4.2. Sửa mô tả

~~~bash
sudo usermod -c 'Tai khoan thuc hanh quan tri' labuser01
getent -s files passwd labuser01
~~~

Nháy giữ phần mô tả thành một đối số. Đây là thay thuộc tính nhận diện, không cấp quyền cho tài khoản.

### 4.3. Thêm nhóm bổ sung và giữ nhóm cũ

Nhóm phải tồn tại trước. Ví dụ lab tạo một nhóm thường riêng:

~~~bash
sudo addgroup labteam01
sudo usermod -aG labteam01 labuser01
id labuser01
~~~

Thêm nhiều nhóm dùng danh sách ngăn bằng dấu phẩy, không chèn dấu cách trong danh sách:

~~~bash
sudo usermod -aG labteam01,labextra01 labuser01
~~~

Chỉ dùng sau khi cả hai nhóm đã có và việc thêm được cho phép. Tham gia một nhóm có thể mang quyền mạnh tùy ứng dụng, không chỉ mang một nhãn mô tả. Bài dùng các nhóm mới không có quyền quản trị.

### 4.4. Vì sao thiếu -a có thể mất nhóm?

Với usermod -G, bạn đang đặt danh sách nhóm bổ sung mới. Nếu tài khoản đang có nhiều nhóm mà lệnh chỉ liệt kê một nhóm, các nhóm bổ sung không có trong danh sách có thể bị loại.

Không sửa lỗi bằng cách đoán rồi thêm lại nhóm quản trị. Ghi trạng thái trước, hiểu mục đích thay đổi và chỉ phục hồi những quyền được xác nhận.

Nhóm chính của tài khoản là một thuộc tính khác. Đổi bằng -g không tương đương -aG. Nó còn có thể làm điều chỉnh sở hữu nhóm của các tệp phù hợp trong home theo cơ chế công cụ; tệp ngoài home cần kiểm kê riêng.

## 5. Nhóm trong cơ sở tài khoản khác nhóm của phiên đang chạy

Sau khi đổi nhóm, phép hỏi id labuser01 thường phản ánh tra cứu danh tính hiện tại. Nhưng một tiến trình đã chạy mang các định danh nhóm được thiết lập cho nó trước đó; cơ sở tài khoản đổi không tự viết lại mọi tiến trình.

So sánh:

~~~bash
id
id labuser01
~~~

Lệnh không có tên hỏi định danh của tiến trình đang chạy lệnh. Lệnh có tên tra cứu thông tin người dùng được nêu. Nếu bạn đang ở phiên của một tài khoản khác, hai kết quả vốn có thể mô tả hai đối tượng khác nhau.

Để thử một tiến trình mới dưới tài khoản lab:

~~~bash
sudo -iu labuser01 id
~~~

Đây là chuyển ngữ cảnh nhờ quyền của quản trị viên. Nó kiểm tra danh tính của tiến trình mới, không chứng minh mật khẩu riêng của labuser01 đã xác thực được trong một đường đăng nhập độc lập.

Khi thêm hoặc thu hồi nhóm, kiểm tra phiên mới và xử lý các phiên cũ theo chính sách. Thu hồi thành viên trong cơ sở dữ liệu không tự chấm dứt phiên đang giữ quyền cũ.

## 6. Đổi login, home hoặc UID cần phạm vi rộng hơn một tên

### Đổi login

Mẫu cú pháp:

~~~text
sudo usermod -l LOGIN_MỚI LOGIN_CŨ
~~~

Nó đổi tên đăng nhập nhưng không tự đổi mọi tài nguyên liên quan. Một thư mục home có tên cũ, nhóm riêng có tên cũ, mail spool hoặc đường dẫn trong script có thể vẫn còn.

UID thường là mối liên hệ với quyền sở hữu tệp. Đổi login mà giữ UID không tự làm những tệp cùng UID mất chủ sở hữu; cách hiển thị tên khi tra cứu có thể đổi. Tuy nhiên, cấu hình ứng dụng dùng tên hoặc đường dẫn cũ vẫn phải được đánh giá.

### Đổi đường dẫn home và chuyển nội dung

Mẫu cú pháp:

~~~text
sudo usermod -d HOME_MỚI -m LOGIN
~~~

Cần xác nhận nguồn, đích, dung lượng, backup và việc tài khoản không còn dùng home trong lúc chuyển. Nếu home cũ không tồn tại hoặc có mount/ACL/metadata đặc biệt, kết quả có thể cần xử lý riêng theo công cụ.

Không xem -d một mình là bằng chứng dữ liệu đã chuyển. Kiểm tra bản ghi, đường dẫn, quyền và một lần sử dụng mới sau thay đổi.

### Đổi UID

Đổi UID có thể yêu cầu cập nhật quyền sở hữu dữ liệu ngoài home, vùng chia sẻ hoặc ứng dụng. Không chọn UID trùng để vượt lỗi; hai login cùng UID có thể cùng được hệ thống coi là một định danh quyền.

Các ví dụ này cần kế hoạch bảo trì khi áp dụng thật. Phần thực hành chính giữ nguyên login và UID để tập trung vòng tạo, sửa mô tả/nhóm và xóa tài khoản lab.

## 7. Khóa mật khẩu không đồng nghĩa thu hồi toàn bộ truy cập

~~~bash
sudo usermod -L labuser01
~~~

Tùy chọn này khóa mật khẩu theo cơ chế tài khoản cục bộ. Nó không tự chấm dứt tiến trình đang chạy, không tự xóa SSH key, token ứng dụng hay mọi cách xác thực khác.

Tương tự, đặt shell nologin chỉ xử lý những đường dùng shell theo cơ chế liên quan. Không xem một thay đổi riêng lẻ là một chính sách offboarding đầy đủ.

Trước khi thu hồi thật, kiểm kê phương thức đăng nhập, phiên, tác vụ theo lịch, dịch vụ, nhóm và dữ liệu. Nếu có thay đổi thời hạn tài khoản, cần xác định cơ chế PAM/ứng dụng nào thực thi nó và cách xử lý phiên đang có.

Bài không yêu cầu khóa tài khoản quản trị hiện tại, bật tài khoản root hoặc cấp nhóm sudo cho tài khoản lab. Tài khoản lab chỉ dùng các nhóm thường mới tạo.

## 8. Xóa bằng deluser: đọc đúng phạm vi

### 8.1. Ba yêu cầu khác nhau

| Yêu cầu | Cú pháp điển hình |
|---|---|
| Xóa tài khoản, theo mặc định thông thường giữ home/dữ liệu | sudo deluser labuser01 |
| Xóa tài khoản cùng phạm vi home/mail theo tùy chọn và cấu hình | sudo deluser --remove-home labuser01 |
| Bỏ người dùng khỏi một nhóm cụ thể | sudo deluser labuser01 labextra01 |

Cú pháp hai đối số không xóa tài khoản. Nếu nhóm đó là nhóm chính, không thể chỉ bỏ quan hệ như một nhóm bổ sung thông thường.

Theo mặc định được tài liệu mô tả, deluser không xóa home hay mọi tệp sở hữu của người dùng. Tuy nhiên, công cụ đọc cấu hình deluser.conf, adduser.conf và có thể có hook của máy. Phải kiểm tra chính sách thực tế trước khi dựa vào điều đó. Xem [deluser manual page](https://manpages.debian.org/bookworm/adduser/deluser.8.en.html) và [deluser.conf manual page](https://manpages.debian.org/bookworm/adduser/deluser.conf.5.en.html).

Không mặc định công cụ sẽ hỏi xác nhận lần cuối. Xác nhận đúng tên, UID và đường dẫn trước khi chạy lệnh.

### 8.2. --remove-home không phải “xóa mọi dấu vết”

Tùy chọn yêu cầu xóa home và mail spool trong phạm vi công cụ/cấu hình. Tệp ngoài đó, backup, log hoặc dữ liệu ở dịch vụ khác có thể còn.

Tùy chọn --remove-all-files có phạm vi rất rộng và phụ thuộc chính sách loại trừ/duyệt của công cụ. Không dùng nó làm bước dọn mặc định. Lab chỉ dùng --remove-home sau khi xác nhận tài khoản và home mới hoàn toàn thuộc bài học.

Các tùy chọn backup của deluser cũng không thay thế việc xác định dữ liệu quan trọng, kiểm tra bản sao và khả năng khôi phục theo yêu cầu ứng dụng.

### 8.3. Tệp còn lại có chủ sở hữu dạng số

Quyền sở hữu tệp gắn với UID/GID. Sau khi xóa tên khỏi cơ sở tài khoản, dữ liệu còn lại có thể hiển thị định danh số nếu không còn ánh xạ tên.

Nếu UID/GID đó được cấp lại, tài khoản mới có thể thừa hưởng khả năng truy cập dữ liệu cũ theo quyền. Vì vậy, giữ home sau xóa cần kế hoạch lưu giữ, bàn giao và quyền sở hữu, không chỉ để thư mục nằm nguyên rồi tạo người dùng khác.

Ghi UID trước khi xóa để kiểm kê dữ liệu ngoài home. Với một vùng liên quan cụ thể đã biết:

~~~bash
sudo find "$known_root" -xdev -uid "$saved_uid" -ls
~~~

Hai biến phải được đặt từ phạm vi và tài khoản đã xác nhận. Lệnh chỉ khảo sát; không thêm hành động xóa. Không cần quét toàn bộ hệ thống để làm lab này.

### 8.4. Quy trình trước xóa thật

- Xác nhận đúng tài khoản cục bộ và đường quản trị còn hoạt động.
- Kiểm kê phiên, tiến trình, cron, dịch vụ và các khóa truy cập.
- Xác định dữ liệu cần giữ, người nhận bàn giao và bản sao có thể khôi phục.
- Ghi UID/GID, home, nhóm và những dữ kiện phục vụ truy vết.
- Chọn rõ giữ dữ liệu hay xóa trong phạm vi được phép.
- Sau xóa, kiểm tra cơ sở tài khoản, nhóm và dữ liệu còn lại.

Không cưỡng ép xóa một tài khoản đang được dịch vụ dùng chỉ để công cụ không còn báo bận. Hãy xử lý phụ thuộc và dừng công việc theo quy trình phù hợp trước.

## 9. Thực hành vòng đời một tài khoản mới

### 9.1. Điều kiện và preflight

Dùng máy ảo Ubuntu được phép quản trị, có console/snapshot hoặc phương án quay lại phù hợp. Giữ một tài khoản quản trị riêng, ổn định.

Các tên dự kiến:

~~~text
Người dùng: labuser01
Nhóm bổ sung: labteam01, labextra01
Home theo cấu hình lab thông thường: /home/labuser01
~~~

Kiểm tra trước:

~~~bash
whoami
sudo -v
getent passwd labuser01
getent group labuser01
getent group labteam01
getent group labextra01
sudo ls -ld -- /home/labuser01
~~~

Các tên và đường dẫn phải chưa thuộc tài nguyên có sẵn. Lệnh liệt kê home không có có thể báo không tồn tại, đúng theo preflight. Nếu có đối tượng hoặc tra cứu có vấn đề chưa rõ, dừng việc dùng những tên đó và chọn một bộ tên lab khác nhất quán; không xóa đối tượng cũ để giải phóng tên.

Trước bước xóa cuối bài, đọc cấu hình thực tế của công cụ trên máy lab. Nếu có chính sách REMOVE_HOME, REMOVE_ALL_FILES hoặc hook khác với giả định, xác định tác động trước khi tiếp tục.

### 9.2. Tạo nhóm và tài khoản

~~~bash
sudo addgroup labteam01
sudo addgroup labextra01
sudo adduser labuser01
~~~

Hoàn thành mật khẩu và mô tả theo nhắc tương tác. Nếu một bước thất bại, đọc lỗi trước khi chạy tiếp; không coi mọi lần báo tên tồn tại là lần tạo mới đã thành công.

Kiểm tra:

~~~bash
getent -s files passwd labuser01
id labuser01
getent group labuser01
~~~

Ghi UID, GID chính và home thực tế. Nếu home không đúng đường dẫn lab đã nêu, điều chỉnh kế hoạch theo thông tin thật; chưa thực hiện những bước ghi/xóa giả định đường dẫn cũ.

Sau khi đã xác nhận bản ghi cục bộ và home, có thể lưu các giá trị để báo cáo:

~~~bash
saved_uid="$(id -u labuser01)"
saved_gid="$(id -g labuser01)"
printf 'UID=%s GID=%s\n' "$saved_uid" "$saved_gid"
ls -ld -- /home/labuser01
~~~

Không dùng UID số từ tài liệu để thay kết quả thật.

### 9.3. Sửa mô tả và nhóm

~~~bash
sudo usermod -c 'Tai khoan lab vong doi nguoi dung' labuser01
sudo usermod -aG labteam01,labextra01 labuser01
getent -s files passwd labuser01
id labuser01
sudo -iu labuser01 id
~~~

Đối chiếu rằng nhóm chính không bị đổi và hai nhóm bổ sung đã có trong thông tin của tiến trình mới. Không cần thêm nhóm sudo, docker hoặc một nhóm có đặc quyền hệ thống để làm bài này.

Bỏ một nhóm bổ sung:

~~~bash
sudo deluser labuser01 labextra01
id labuser01
sudo -iu labuser01 id
~~~

Tài khoản vẫn tồn tại, còn labteam01 nhưng không còn labextra01 theo tra cứu và tiến trình mới. Điều này giúp phân biệt deluser hai đối số với xóa người dùng.

### 9.4. Tạo một tệp mẫu thuộc tài khoản

Chỉ sau khi home thật đã được xác nhận là /home/labuser01 và thuộc tài khoản lab mới:

~~~bash
sudo -u labuser01 -- sh -c 'umask 077; printf "lab data\n" > /home/labuser01/lab-note.txt'
sudo ls -ln -- /home/labuser01/lab-note.txt
~~~

Chuỗi lệnh là mã cố định cho dữ liệu mẫu, không ghép từ đầu vào tùy ý. Lệnh chạy dưới labuser01 nên tệp có UID của tài khoản đó. Tùy chính sách nhóm và thư mục, đối chiếu GID thực tế thay vì tự đoán.

Tệp này chỉ chứa dữ liệu lab không cần giữ. Nếu có dữ liệu khác ngoài phạm vi, dừng kế hoạch xóa home để xác định nguồn và cách lưu giữ.

### 9.5. Kiểm tra trước khi xóa home lab

~~~bash
getent -s files passwd labuser01
id labuser01
ps -u labuser01 -o pid,tty,cmd
sudo ls -la -- /home/labuser01
~~~

Đảm bảo không còn phiên lab đang mở hoặc tác vụ dùng tài khoản. Nếu ps còn tiến trình cần giữ, xử lý nó theo tình trạng thực tế; không thêm tùy chọn force để bỏ qua.

Đối chiếu lại UID với saved_uid, home chính xác và nội dung chỉ thuộc lab. Kiểm tra chính sách deluser, dữ liệu cần giữ và quyền quản trị của tài khoản hiện tại.

### 9.6. Xóa đúng tài khoản mới cùng home mẫu

Khi những điều kiện trên đã đạt và dữ liệu lab được phép bỏ:

~~~bash
sudo deluser --remove-home labuser01
~~~

Đây là thao tác xóa dữ liệu trong home theo công cụ và cấu hình, không phải bước thu hồi có thể hoàn tác chỉ bằng một lệnh tạo lại tên.

Kiểm tra:

~~~bash
getent -s files passwd labuser01
getent passwd labuser01
sudo ls -ld -- /home/labuser01
~~~

Tài khoản cục bộ không còn và home lab không còn theo tác động đã kiểm chứng. Truy vấn tên không có hoặc liệt kê đường dẫn không có sẽ trả trạng thái khác 0; đó là kết quả cần diễn giải theo yêu cầu kiểm tra.

Nếu getent toàn nguồn vẫn trả tên, xác định nguồn NSS hoặc cache trước khi kết luận xóa cục bộ thất bại hay cố sửa một tài khoản từ xa.

### 9.7. Nhóm còn lại và báo cáo

Các nhóm bổ sung được tạo riêng cho lab có thể được dọn khi không còn người dùng và không có phụ thuộc khác:

~~~bash
sudo delgroup --only-if-empty labteam01
sudo delgroup --only-if-empty labextra01
~~~

Nhóm riêng labuser01 có thể đã được công cụ dọn theo chính sách hoặc còn tồn tại. Nếu nó còn và được xác nhận là nhóm do bài tạo, kiểm tra không còn quan hệ sử dụng rồi dùng delgroup với điều kiện phù hợp. Không xóa một nhóm có sẵn hoặc nhóm chính của người khác để làm kết quả giống tài liệu.

Báo cáo gồm trạng thái trước/sau, UID/GID đã cấp, nhóm chính/bổ sung, home và tác động của lệnh xóa. Không nộp mật khẩu, hash hoặc dữ liệu cá nhân.

## 10. Tình huống cần tự giải

### Câu 1 — Tên đã có

Getent trả labuser01 nhưng không thấy mục tương ứng ở nguồn files. Vì sao chưa nên chạy usermod hay tạo tài khoản cục bộ trùng tên? Bạn cần xác định nguồn nào?

### Câu 2 — Thiếu -a

Một tài khoản có nhiều nhóm bổ sung. Người quản trị chạy usermod -G labteam01 LOGIN chỉ để “thêm nhóm”. Điều gì có thể xảy ra và cần bằng chứng nào để khôi phục đúng?

### Câu 3 — Phiên cũ chưa thay đổi

Id LOGIN cho thấy nhóm mới nhưng id trong một shell đã mở trước đó không có nhóm này. Hai kết quả có nhất thiết mâu thuẫn không? Điều đó cũng liên quan thế nào khi thu hồi nhóm?

### Câu 4 — Đổi tên và đường dẫn

Sau usermod -l, tên login đã đổi nhưng home vẫn mang tên cũ. Có thể kết luận công cụ lỗi không? Các tài nguyên nào còn cần kiểm tra?

### Câu 5 — Khóa mật khẩu

Sau usermod -L, một phiên đang mở vẫn chạy và tài khoản còn cấu hình SSH key. Vì sao không được báo đã thu hồi toàn bộ truy cập chỉ từ lệnh khóa mật khẩu?

### Câu 6 — Chọn lệnh deluser

Phân biệt tác động của:

~~~text
deluser USER
deluser --remove-home USER
deluser USER GROUP
~~~

Nêu vì sao phải kiểm tra cấu hình máy trước khi quyết định home sẽ được giữ hay xóa.

### Câu 7 — UID được dùng lại

Một người bị xóa tài khoản nhưng dữ liệu cũ vẫn thuộc UID đó. Tài khoản mới sau này được cấp cùng UID. Vì sao đây là vấn đề quản lý dữ liệu và quyền, không chỉ là vấn đề tên?

## 11. Hướng dẫn tự đối chiếu

### Kết quả chính của lab

| Giai đoạn | Điều cần kiểm chứng |
|---|---|
| Preflight | Tên tài khoản, nhóm và home không đè tài nguyên cũ |
| Sau adduser | Có bản ghi cục bộ, UID/GID thật, home/shell đúng chính sách |
| Sau usermod -c | Mô tả đổi, không tự đổi login hoặc UID |
| Sau usermod -aG | Có hai nhóm bổ sung, giữ các quan hệ cần giữ |
| Sau deluser USER GROUP | Tài khoản vẫn còn, nhóm bổ sung được nêu đã bị bỏ |
| Sau tạo tệp | UID sở hữu tệp khớp tài khoản lab |
| Trước xóa | Đã kiểm tra dữ liệu, phiên, tiến trình và chính sách |
| Sau --remove-home | Tài khoản cục bộ và home lab được xử lý đúng phạm vi xác nhận |
| Nhóm cuối bài | Dọn theo trạng thái thực tế, không xóa quan hệ ngoài lab |

Không cần máy của bạn cấp cùng một UID với máy khác. Báo cáo phải dùng dữ kiện thật, không sửa số liệu để giống bản ghi minh họa.

### Gợi ý tình huống

**Câu 1.** Có thể là người dùng từ nguồn NSS khác. Xác định dịch vụ danh tính và trạng thái tra cứu; quản lý tại nguồn đúng, không tự tạo/sửa bản cục bộ để che vấn đề.

**Câu 2.** Danh sách nhóm bổ sung có thể bị thay, làm mất các nhóm không được liệt kê. Cần bản ghi trước thay đổi và yêu cầu quyền được xác nhận, không đoán để thêm lại những nhóm mạnh.

**Câu 3.** Không nhất thiết. Tra cứu danh tính hiện tại và nhóm đã gắn cho tiến trình cũ là hai trạng thái. Phiên mới cần được kiểm tra; phiên cũ có thể giữ quyền cũ sau khi quan hệ nhóm đã được thu hồi.

**Câu 4.** Không. Đổi login không tự đổi mọi dữ liệu và đường dẫn. Kiểm tra home, nhóm riêng, mail, cấu hình dịch vụ, tác vụ theo lịch và những tham chiếu tên cũ.

**Câu 5.** Khóa mật khẩu chỉ tác động cơ chế mật khẩu tương ứng. Phiên đang có, khóa truy cập và ứng dụng còn cần đánh giá theo chính sách thu hồi.

**Câu 6.** Một đối số xóa tài khoản theo cấu hình, tùy chọn remove-home yêu cầu xử lý thêm home/mail trong phạm vi công cụ, còn hai đối số bỏ thành viên nhóm. Cấu hình và hook có thể đổi tác động, nên không suy từ cú pháp ngắn ra toàn bộ chính sách dữ liệu.

**Câu 7.** Quyền sở hữu dùng UID số. Dùng lại UID có thể ánh xạ tài khoản mới tới quyền trên dữ liệu cũ. Cần lưu giữ, bàn giao, điều chỉnh quyền và kiểm kê theo chính sách trước khi tái sử dụng định danh.

Một vòng đời tài khoản được quản lý đầy đủ cần gắn thay đổi danh tính với nhóm, phiên và dữ liệu. Mỗi lệnh phải được kiểm chứng ở đúng nguồn tài khoản và đúng phạm vi tác động, đặc biệt khi thu hồi hoặc xóa.
