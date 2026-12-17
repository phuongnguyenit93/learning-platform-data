# Sudoers, visudo và cấp quyền theo nhiệm vụ

## Mục tiêu và phạm vi

Một người vận hành có thể cần xem một báo cáo được bảo vệ hoặc thực hiện một thao tác dịch vụ cụ thể mà không cần quyền quản trị toàn máy. Sudoers giúp mô tả ai được chạy chương trình nào, dưới danh tính nào và với phạm vi đối số nào. Viết đúng cú pháp là điều kiện cần; còn phải kiểm tra hành vi của chương trình và các quyền khác mà tài khoản đã có.

Sau bài học, bạn có thể:

- Phân biệt quyền được phép với việc xác thực khi dùng sudo.
- Đọc cấu trúc một quy tắc sudoers theo người dùng, host, run-as và lệnh.
- Chỉnh cấu hình bằng visudo, kiểm tra tệp riêng và toàn bộ chính sách.
- Giới hạn quyền theo đường dẫn chương trình và đối số cụ thể.
- Nhận diện quyền gián tiếp qua shell, editor, pager, script hoặc tệp người dùng sửa được.
- Kiểm chứng quyền hiệu lực, yêu cầu phải bị từ chối và việc thu hồi.

Bài dùng Ubuntu làm môi trường thực hành. Lab tạo một tài khoản thường mới, một báo cáo giả lập do root sở hữu và một tệp sudoers bổ sung chỉ cho phép đọc đúng báo cáo đó. Không cấp shell root, quyền sửa chính sách hoặc quyền vận hành dịch vụ thật cho tài khoản lab.

Các bước quản trị chỉ dành cho máy được phép thay đổi, tốt nhất là máy ảo có console và một tài khoản quản trị riêng. Người học phải có quyền quản trị trước khi thực hiện; không dùng bài để tự cấp quyền trên một máy chưa được giao.

## 1. Sudo xác thực và sudoers cấp quyền là hai lớp

Một lần gọi sudo có thể cần trả lời:

1. Người gọi là ai?
2. Chính sách cho phép họ chạy yêu cầu này không?
3. Có cần xác thực, và bằng cơ chế nào?
4. Chạy dưới người dùng/nhóm nào, với môi trường nào?
5. Công cụ đích đã thực hiện thành công chưa?

Trong cấu hình thường gặp, nếu cần mật khẩu thì sudo hỏi thông tin xác thực của người gọi, không phải mật khẩu root. Chính sách có thể thay đổi điều này; đọc đúng thông báo và cấu hình máy.

Sudo có thể chạy dưới root hoặc một người dùng khác. Nó không chỉ là tiền tố bỏ qua mọi lỗi quyền. Một lệnh được phép vẫn có thể thất bại do sai đối số, dữ liệu, tài nguyên hoặc quy tắc của chính ứng dụng.

Cơ chế gọi và các tùy chọn truy vấn có trong [sudo manual page](https://manpages.debian.org/bookworm/sudo/sudo.8.en.html).

### Xem quyền hiện có trước khi sửa

~~~bash
whoami
id
sudo -l
sudo --version
visudo --version
~~~

Sudo -l cho biết chính sách hiệu lực đối với người gọi theo triển khai và môi trường hiện tại. Đọc cả các nhóm, quy tắc khác và Defaults có liên quan.

Một quy tắc hẹp mới không tự thu hẹp quyền mà tài khoản đã được cấp bởi quy tắc rộng khác. Nếu người dùng đã là quản trị viên toàn quyền, việc thêm một lệnh giới hạn không tạo thành ranh giới quyền mới.

### Bộ nhớ xác thực không phải quyền mới

Sudo có thể nhớ việc xác thực trong một khoảng và phạm vi được cấu hình. Không bị hỏi lại mật khẩu ngay không chứng minh đã có NOPASSWD.

Có thể dùng:

~~~bash
sudo -k
~~~

để vô hiệu hóa trạng thái xác thực được cache theo cơ chế hỗ trợ. Nó không xóa quy tắc sudoers và không thu hồi tiến trình đã chạy bằng quyền cao. Ngược lại, nhập mật khẩu đúng không làm một lệnh ngoài chính sách trở thành được phép.

## 2. Xác nhận triển khai trên Ubuntu

Ubuntu có thể dùng sudo của dự án gốc hoặc sudo-rs tùy bản phát hành và cấu hình. Chúng cùng dùng mô hình sudoers nhưng không hỗ trợ mọi tính năng giống nhau.

Đối chiếu phiên bản và manual cài trên máy:

~~~bash
man sudo
man visudo
man sudoers
~~~

Nếu máy dùng sudo-rs, kiểm tra thêm tài liệu tương ứng như sudoers-rs khi có. Ubuntu mô tả những khác biệt tại [System utility replacements: sudo-rs](https://ubuntu.com/os/docs/latest/reference/system-utilities/sudo-rs/).

Không đổi triển khai đang dùng chỉ để một ví dụ nâng cao khớp tài liệu khác. Lab sử dụng cấu trúc cơ bản và đối số cố định; vẫn phải dùng bộ kiểm tra tương ứng với chính sách thực tế của máy.

Các quy tắc riêng như wildcard trong đối số, regex, logging hoặc tag cần được kiểm tra theo đúng triển khai và phiên bản. Một kiểm tra thành công bằng parser khác không đủ chứng minh chính sách có cùng nghĩa khi chạy thật.

## 3. Đọc cấu trúc quy tắc sudoers

Một quy tắc minh họa:

~~~sudoers
labsudo01 ALL=(root) /usr/bin/cat /var/lib/sudoers-read-lab01/report.txt
~~~

Nó không phải lệnh gõ tại shell. Nội dung này chỉ được dùng trong cấu hình sau khi các đường dẫn và tài khoản được xác nhận.

| Thành phần | Ý nghĩa trong ví dụ |
|---|---|
| labsudo01 | Người gọi được xét |
| ALL trước dấu bằng | Phạm vi host mà quy tắc áp dụng |
| (root) | Danh tính người dùng đích được phép |
| /usr/bin/cat | Đường dẫn chương trình |
| /var/lib/.../report.txt | Đối số cụ thể được cho phép |

ALL ở vị trí host không có nghĩa “mọi lệnh”. Từ khóa cùng tên ở vị trí khác có thể mở rộng quyền khác.

Host cũng không biến sudo thành công cụ tự kết nối tới một máy khác. Nó giới hạn việc khớp chính sách trên host theo cách triển khai; nếu phân phối cùng tệp tới nhiều máy, phạm vi đó cần được chủ ý xác định.

### Người dùng, nhóm và run-as

Tiền tố phần trăm chỉ nhóm ở vị trí người gọi. Ví dụ:

~~~sudoers
%report_readers ALL=(root) /usr/bin/cat /var/lib/sudoers-read-lab01/report.txt
~~~

Đây là phương án theo nhóm cho cùng nhiệm vụ, không phải yêu cầu cài thêm bên cạnh quy tắc trực tiếp của lab. Thành viên nhóm phải được quản lý và kiểm chứng.

Run-as có thể thể hiện cả người dùng và nhóm đích theo cú pháp tương ứng. Đừng mở thành tất cả danh tính đích chỉ vì cần một tác vụ dưới một service account cụ thể. Nếu nhiệm vụ có thể thực hiện dưới tài khoản dịch vụ ít quyền hơn root, đó là phạm vi cần cân nhắc.

### Alias giúp đặt tên, không tự giới hạn quyền

Cmnd_Alias hoặc User_Alias có thể giúp trình bày một tập đã xác định. Tên alias nên cho biết nhiệm vụ, nhưng tên “READ_ONLY” không làm một editor hay chương trình đa năng tự chỉ còn khả năng đọc.

Giới hạn thật vẫn nằm ở các thành viên, run-as, đối số và những gì chương trình được phép làm. Xem định dạng và cú pháp trong [sudoers manual page](https://manpages.debian.org/bookworm/sudo/sudoers.5.en.html).

## 4. Giới hạn chương trình phải đi cùng giới hạn đối số

Chỉ liệt kê đường dẫn chương trình thường cho phép gọi nó với các đối số khác nhau theo cú pháp sudoers tương ứng. Ví dụ cấp một tiện ích quản lý tệp mà không giới hạn đích có thể mạnh hơn nhiệm vụ chỉ đọc một báo cáo.

Nếu mục tiêu không cho đối số nào, cú pháp chuỗi đối số rỗng có thể được dùng theo manual:

~~~sudoers
labsudo01 ALL=(root) /usr/bin/id ""
~~~

Ví dụ này chỉ minh họa cú pháp, không thuộc quyền cần cài trong lab. Hai dấu nháy ở đây là ký hiệu chính sách biểu thị không có đối số; không phải yêu cầu người dùng truyền một đối số rỗng khi chạy.

Với báo cáo lab, quyền cho phép đúng chương trình cat và đúng một đường dẫn đã xác định. Thêm một đường dẫn, thêm tùy chọn hoặc đổi sang tệp khác không thuộc yêu cầu đó.

### Wildcard không có nghĩa “một tên tệp an toàn”

Trong sudo truyền thống, việc khớp đối số có thể xét chuỗi ghép của các đối số; wildcard có thể bao gồm khoảng trắng và vượt qua ranh giới đối số mà người viết tưởng đang giới hạn.

Sudo-rs có tập tính năng đối số khác, không hỗ trợ mọi mẫu của sudo gốc. Xem giới hạn theo đúng manual; [sudoers-rs manual page](https://manpages.debian.org/unstable/sudo-rs/sudoers-rs.5.en.html) mô tả cú pháp lệnh và đối số của triển khai đó.

Trong bài, dùng đối số cố định thay vì một mẫu rộng. Khi cần giá trị biến đổi, phải thiết kế rõ tập giá trị hợp lệ và chọn cơ chế kiểm tra phù hợp. Không thêm một dấu sao vào cuối để mọi lần gọi đều qua được.

### Cho phép tất cả rồi trừ một số lệnh không phải nhiệm vụ hẹp

Một danh sách cấm vài tên shell không chặn mọi chương trình có thể thực thi mã hoặc sửa dữ liệu quan trọng. Thay vì suy ra các đường vòng từ một quyền rộng, bắt đầu từ đúng tác vụ được phép và những đầu vào nó cần.

Các tag như NOEXEC có giới hạn triển khai và hành vi; không dùng chúng làm bảo đảm tuyệt đối để biến một công cụ đa năng thành quyền nhỏ. Lab không dựa vào những tag đó để giữ ranh giới.

## 5. Quyền gián tiếp của một lệnh được cấp

Một chương trình hợp lệ về tên và đối số vẫn có thể chạy mã, đọc cấu hình hoặc dùng tài nguyên khác:

| Nhóm chương trình | Điều cần đánh giá |
|---|---|
| Shell, trình thông dịch | Khả năng thực thi chương trình hoặc mã tùy ý |
| Editor, pager tương tác | Chạy lệnh ngoài, mở/ghi tệp khác, cấu hình khởi tạo |
| Trình quản lý gói | Script cài đặt, nguồn gói, tác động hệ thống |
| Tiện ích sao chép/đổi quyền | Tệp đích, symlink, đệ quy, quyền sở hữu |
| Công cụ điều khiển dịch vụ | Unit/config mà người gọi sửa được, subcommand, pager |
| Script tùy biến | Nội dung script, thư mục cha, PATH, môi trường và dữ liệu đầu vào |

Một wrapper do root sở hữu chỉ hữu ích khi nội dung và mọi thư mục cha đều không bị người được cấp quyền thay thế. Nếu wrapper lại gọi một chương trình bằng PATH không kiểm soát hoặc nhận một đường dẫn tùy ý để ghi, nó có thể không giữ được phạm vi nhiệm vụ.

Cần kiểm tra cả quyền sửa cấu hình mà chương trình sẽ đọc. Cho phép restart một dịch vụ không còn là quyền nhỏ nếu người gọi có thể thay unit hoặc mã khởi động của dịch vụ đó.

### Pager và editor trong lệnh “chỉ xem”

Một lệnh hiển thị trạng thái có thể tự mở pager. Chức năng tương tác và cách xử lý môi trường cần được đánh giá theo công cụ; không mặc định mọi tùy chọn tên status đều chỉ có một hành vi đọc hạn chế.

Lab dùng cat không tương tác với đường dẫn cố định, trên một tệp dữ liệu giả lập do quản trị viên kiểm soát. Nó không cho tài khoản lab sửa chính tệp báo cáo, thư mục chứa, chương trình hoặc chính sách.

### Có thể dùng quyền tệp thay sudo?

Nếu nhu cầu chỉ là đọc một báo cáo lâu dài, một nhóm hoặc ACL phù hợp có thể đáp ứng mà không cần chạy chương trình dưới root. Sudo phù hợp khi cần kiểm soát nhiệm vụ chạy dưới danh tính khác và cách ghi nhận tương ứng.

Bài dùng sudo để học cơ chế; khi thiết kế thật, đánh giá công cụ quyền phù hợp thay vì đưa mọi thao tác vào sudoers.

## 6. NOPASSWD và môi trường

NOPASSWD thay yêu cầu xác thực cho lệnh theo chính sách. Nó không tự mở rộng danh sách lệnh, nhưng phạm vi đã cho phép vẫn có thể rộng nếu lệnh hoặc đối số không được giới hạn.

Không dùng một quy tắc không mật khẩu cho mọi lệnh để xử lý một job tự động hóa chỉ cần một nhiệm vụ. Nếu cần không tương tác, chỉ xem xét đúng lệnh, danh tính đích, đầu vào và hệ thống quản lý bí mật tương ứng.

Trong lab, giữ cơ chế xác thực hiện có, không thêm NOPASSWD. Người thử dùng mật khẩu của tài khoản lab khi được hỏi, không dùng mật khẩu root.

Môi trường cũng có thể thay đổi hành vi chương trình. Không tùy tiện giữ toàn bộ môi trường, cấp quyền SETENV hoặc cho phép một biến điều khiển mã khởi tạo mà chưa hiểu tác động.

Sudo -n không hỏi mật khẩu. Nếu tác vụ thất bại vì cần xác thực trong chế độ này, đó chưa chứng minh lệnh bị chính sách cấm. Đọc đúng thông báo để phân biệt thiếu xác thực, không được phép và lỗi của chương trình đích.

## 7. Visudo và các tệp chính sách bổ sung

Visudo là công cụ dành cho chỉnh sudoers, hỗ trợ kiểm tra trước khi cài thay đổi theo triển khai. Nó không phải một chế độ đặc biệt của editor mà có thể thay bằng việc mở trực tiếp rồi bỏ qua kiểm tra.

Những lệnh thường dùng:

~~~bash
sudo visudo
sudo visudo -f /etc/sudoers.d/90-labsudo01-read-report
sudo visudo -c
sudo visudo -c -f /etc/sudoers.d/90-labsudo01-read-report
~~~

Lệnh đầu sửa tệp chính; lệnh thứ hai chỉ rõ tệp cần sửa; hai lệnh sau là kiểm tra. Lab sẽ chỉ thêm một tệp riêng và không thay quy tắc quản trị hiện có.

Tham khảo [visudo manual page](https://manpages.debian.org/bookworm/sudo/visudo.8.en.html); với sudo-rs xem thêm [visudo-rs manual page](https://manpages.debian.org/unstable/sudo-rs/visudo-rs.8.en.html).

### Kiểm tra tệp riêng chưa đủ

Một fragment có thể hợp lệ khi đọc riêng nhưng toàn chính sách có vấn đề do alias, include hoặc tương tác với các quy tắc khác. Sau khi sửa, chạy kiểm tra toàn cấu hình và xem quyền hiệu lực.

Cú pháp hợp lệ không chứng minh lệnh an toàn, đối số đủ hẹp hoặc người dùng không còn quyền từ nguồn khác. Cần cả phép thử được phép lẫn phép thử không được phép.

Nếu công cụ báo lỗi, sửa hoặc bỏ thay đổi chưa hợp lệ. Không chọn cơ chế ép lưu một cấu hình lỗi chỉ để thoát editor.

### Include và tên tệp

Thư mục sudoers.d chỉ có hiệu lực nếu chính sách thực tế nạp nó. Các dạng chỉ thị include có thể gồm @includedir hoặc dạng tương thích #includedir; ký hiệu bắt đầu bằng dấu thăng ở đây không tự là comment thông thường.

Theo quy ước includedir phổ biến, tệp có dấu chấm hoặc kết thúc bằng dấu ngã có thể bị bỏ qua. Dùng tên lab không có dấu chấm như 90-labsudo01-read-report và xác nhận nó được kiểm tra/nạp. Đừng để bản backup nhạy cảm hoặc tên dễ được nạp nhầm trong thư mục chính sách.

Kiểm tra chủ sở hữu, quyền và đường dẫn. Với bố trí lab Ubuntu thông thường, fragment do root:root sở hữu, mode 0440; thư mục chứa không được tài khoản được cấp quyền sửa.

Giữ đường quản trị độc lập và console phục hồi trước khi chỉnh chính sách. Không đóng phiên quản trị chỉ vì một lần kiểm tra tệp riêng báo hợp lệ.

## 8. Thiết kế nhiệm vụ lab

Yêu cầu:

> Tài khoản thường labsudo01 được đọc đúng report.txt trong một thư mục root quản lý. Không được dùng quyền đó để đọc tệp khác, thêm đối số hoặc chạy một chương trình khác.

Tài nguyên dự kiến:

~~~text
Tài khoản: labsudo01
Dữ liệu: /var/lib/sudoers-read-lab01/report.txt
Chương trình: /usr/bin/cat, phải kiểm chứng trên máy
Chính sách: /etc/sudoers.d/90-labsudo01-read-report
~~~

Các tên phải mới và chưa thuộc tài nguyên khác. Tài khoản lab không thuộc nhóm quản trị hoặc quy tắc quyền rộng nào. Nếu môi trường đã có quyền rộng theo nhóm ngoài dự tính, không thể dùng nó để chứng minh ranh giới quyền này.

### Các kiểm tra cần đạt

| Yêu cầu | Kết quả mong đợi |
|---|---|
| Đọc tệp trực tiếp bằng labsudo01 | Bị quyền tệp/thư mục chặn |
| Sudo đúng cat với đúng report | Được phép sau xác thực nếu cần |
| Sudo cat với tệp khác | Bị từ chối theo chính sách |
| Sudo cat report và thêm một tệp | Bị từ chối theo chính sách |
| Sudo một chương trình khác không được cấp | Bị từ chối theo chính sách |
| Thu hồi fragment lab | Quyền đọc báo cáo qua sudo không còn |

Một phép thử âm dùng dữ liệu vô hại, không cần chọn một tệp bí mật để chứng minh từ chối.

## 9. Thực hành có kiểm chứng

### 9.1. Preflight trong phiên quản trị

~~~bash
whoami
sudo -v
sudo -l
sudo --version
visudo --version
sudo visudo -c
getent passwd labsudo01
getent group labsudo01
sudo ls -ld /var/lib/sudoers-read-lab01
sudo ls -l /etc/sudoers.d/90-labsudo01-read-report
~~~

Việc kiểm tra tên chưa có có thể báo không tồn tại, đúng theo điều kiện chuẩn bị. Nếu đã có đối tượng, dừng sử dụng tên đó và chọn bộ tên mới nhất quán; không xóa tài nguyên cũ để lấy tên lab.

Xác nhận sudoers.d thực sự được nạp, các đường dẫn công cụ đúng và phiên quản trị hiện có vẫn làm việc. Nếu toàn chính sách đang lỗi từ trước, cần xử lý trong phạm vi được giao trước khi dùng lab.

Kiểm tra chương trình:

~~~bash
type -a cat
ls -l /usr/bin/cat
namei -l /usr/bin/cat
~~~

Nếu máy không có đường dẫn dự kiến, xác định tệp thực thi phù hợp và sửa nhất quán cả rule lẫn lệnh kiểm thử. Đừng tạo một script tên cat trong thư mục người dùng để làm rule khớp.

### 9.2. Tạo tài khoản và dữ liệu mới

~~~bash
sudo adduser labsudo01
id labsudo01
~~~

Đặt mật khẩu lab riêng qua nhắc tương tác. Không thêm vào nhóm sudo. Kiểm tra chính sách hiện tại của tài khoản bằng tùy chọn truy vấn phù hợp, trên máy hỗ trợ:

~~~bash
sudo -l -U labsudo01
~~~

Đây là truy vấn quyền tài khoản đích bằng phiên quản trị, không phải chạy tác vụ dưới labsudo01. Nếu nó đã có quyền quản trị rộng, dừng và tìm nguyên nhân thay vì tiếp tục ghi nhận phép thử âm như có ý nghĩa.

Sau khi xác nhận thư mục dữ liệu chưa tồn tại, tạo:

~~~bash
sudo install -d -o root -g root -m 0700 /var/lib/sudoers-read-lab01
printf 'LAB REPORT\nservice=demo\nstate=ready\n' |
    sudo tee /var/lib/sudoers-read-lab01/report.txt > /dev/null
sudo chown root:root /var/lib/sudoers-read-lab01/report.txt
sudo chmod 0600 /var/lib/sudoers-read-lab01/report.txt
sudo ls -ld /var/lib/sudoers-read-lab01
sudo ls -l /var/lib/sudoers-read-lab01/report.txt
~~~

Tệp chỉ có dữ liệu giả lập. Tee chạy với quyền phù hợp để mở đích; chuyển hướng sau tee chỉ bỏ phần stdout hiển thị. Kiểm tra cả kết quả ghi và quyền, không suy từ việc terminal im lặng ra thành công.

### 9.3. Chỉnh fragment bằng visudo

~~~bash
sudo visudo -f /etc/sudoers.d/90-labsudo01-read-report
~~~

Nhập đúng một quy tắc sau khi đã xác minh đường dẫn:

~~~sudoers
labsudo01 ALL=(root) /usr/bin/cat /var/lib/sudoers-read-lab01/report.txt
~~~

Lưu theo editor và đọc kết quả kiểm tra. Nếu có lỗi, sửa hoặc thoát không áp dụng phần lỗi; không ép lưu.

Xác nhận chủ sở hữu/quyền theo chính sách lab:

~~~bash
sudo chown root:root /etc/sudoers.d/90-labsudo01-read-report
sudo chmod 0440 /etc/sudoers.d/90-labsudo01-read-report
sudo visudo -c -f /etc/sudoers.d/90-labsudo01-read-report
sudo visudo -c
sudo -l -U labsudo01
~~~

Nếu tệp chưa được tạo thành công, không chạy tiếp như thể chính sách đã có. Nếu kiểm tra toàn bộ hoặc quyền hiệu lực sai, giữ phiên quản trị và sửa/thu hồi fragment mới trước khi thử dưới tài khoản lab.

Không kiểm thử bằng tài khoản quản trị hiện tại: quyền rộng sẵn có của nó sẽ che kết quả giới hạn.

### 9.4. Đăng nhập dưới danh tính lab

Mở một terminal/console phù hợp khác, giữ phiên quản trị riêng. Từ tài khoản thường, có thể dùng:

~~~bash
su - labsudo01
whoami
id
sudo -k
sudo -l
~~~

Su tương tác có thể yêu cầu mật khẩu của tài khoản đích theo cấu hình. Nếu đăng nhập trực tiếp console được cấu hình cho máy lab, cũng có thể dùng đường đó.

Nếu quản trị viên dùng đặc quyền để chuyển danh tính, việc chuyển thành công không chứng minh mật khẩu labsudo01 đã được kiểm thử. Quan trọng cho phần cấp quyền là xác nhận tiến trình hiện tại thật sự là labsudo01 và sudo đánh giá đúng người gọi đó.

Sudo -l có thể cần xác thực và phải hiển thị đúng nhiệm vụ. Nhập mật khẩu theo prompt của cấu hình, không đoán rằng nó cần mật khẩu root.

### 9.5. Thử đúng phạm vi và ngoài phạm vi

Trong phiên labsudo01, thử đọc trực tiếp:

~~~bash
/usr/bin/cat /var/lib/sudoers-read-lab01/report.txt
~~~

Mong đợi lỗi quyền. Sau đó thử quyền được cấp:

~~~bash
sudo /usr/bin/cat /var/lib/sudoers-read-lab01/report.txt
allowed_status=$?
printf 'allowed_status=%s\n' "$allowed_status"
~~~

Mong đợi báo cáo mẫu và mã 0 khi xác thực cùng tác vụ thành công.

Các yêu cầu ngoài rule, dùng đối tượng vô hại:

~~~bash
sudo /usr/bin/cat /etc/hostname
sudo /usr/bin/cat /var/lib/sudoers-read-lab01/report.txt /etc/hostname
sudo /usr/bin/id
~~~

Chạy từng lệnh, đọc thông báo và lưu trạng thái ngay nếu cần báo cáo. Mong đợi sudo từ chối theo chính sách trong môi trường lab không có quyền khác.

Nếu một lệnh ngoài phạm vi được chạy, không ghi nhận đó là thành công của lab. Quay lại phiên quản trị để kiểm tra group, nguồn chính sách, rule khác, tài khoản đang dùng và cách khớp. Không cần thử một lệnh có tác động lớn để chứng minh quyền rộng.

Rule lab cố định đối số. Thêm -- trước đối số của cat cũng làm câu gọi khác rule theo cách cần kiểm chứng; dấu kết thúc tùy chọn của chương trình không tự biến mất khỏi quá trình xét yêu cầu. Dùng đúng câu gọi đã cấp, không nới rule bằng wildcard chỉ để chấp nhận mọi biến thể.

### 9.6. Thu hồi đúng quyền mới tạo

Trong phiên quản trị riêng, chỉ khi đã xác nhận đây đúng fragment mới của lab:

~~~bash
sudo rm -- /etc/sudoers.d/90-labsudo01-read-report
sudo visudo -c
sudo -l -U labsudo01
~~~

Không xóa tệp chính hoặc các fragment khác. Với một thay đổi sửa tệp có sẵn, quy trình hoàn tác phải dựa trên bản trước thay đổi, không dùng cách xóa nguyên tệp như bài thêm mới.

Ở phiên labsudo01:

~~~bash
sudo -k
sudo /usr/bin/cat /var/lib/sudoers-read-lab01/report.txt
~~~

Yêu cầu phải không còn được phép theo chính sách lab. Cache xác thực không phải một quyền tiếp tục chạy lệnh đã bị thu hồi. Tuy nhiên, một tiến trình đặc quyền đã khởi chạy từ trước không tự bị kết thúc bởi việc xóa rule; lab dùng cat kết thúc nhanh và không cấp tác vụ dài hạn.

### 9.7. Kết thúc và báo cáo

Ghi:

1. Triển khai/phiên bản sudo và công cụ kiểm tra dùng.
2. Người gọi, run-as, chương trình và đối số được cấp.
3. Fragment thực sự được nạp, chủ sở hữu và mode.
4. Kết quả kiểm tra cú pháp toàn bộ.
5. Danh tính dùng cho thử, tác vụ được phép và các yêu cầu bị từ chối.
6. Bằng chứng quyền đã bị thu hồi.
7. Những tài nguyên lab còn lại và kế hoạch xử lý riêng.

Bài không yêu cầu xóa home hoặc tài khoản lab. Không để quyền được tạo cho lab tồn tại mà không được ghi nhận. Dữ liệu báo cáo giả lập có thể giữ để đối chiếu; việc dọn tài khoản và dữ liệu theo vòng đời là công việc riêng, không dùng xóa đệ quy để kết thúc bài này.

## 10. Chẩn đoán quyền không như dự kiến

| Quan sát | Hướng kiểm tra |
|---|---|
| File fragment hợp lệ nhưng không thấy quyền | Include, tên tệp, owner/mode, triển khai và host |
| Tài khoản lab làm được nhiều hơn rule | Nhóm, quy tắc rộng khác, nguồn chính sách và danh tính người gọi |
| Lệnh đúng bị từ chối | Run-as, đường dẫn chương trình, đối số, trạng thái xác thực và khả năng hỗ trợ |
| Không bị hỏi mật khẩu | Cache, NOPASSWD hiệu lực hoặc chính sách xác thực khác |
| Sudo -n lỗi | Phân biệt cần mật khẩu với không được phép và lỗi chương trình |
| Quyền đã thu hồi nhưng tiến trình còn chạy | Phân biệt kiểm tra cho lần gọi mới với tiến trình đã được tạo |
| Cú pháp đúng mà chương trình quá mạnh | Xem hành vi, cấu hình đầu vào và tài nguyên người gọi có thể sửa |

Khi nhiều quy tắc cùng khớp, không giả định “quy tắc cụ thể nhất luôn thắng”. Thứ tự, tag và cách kết hợp được triển khai xử lý theo ngữ pháp của nó. Hãy kiểm tra toàn chính sách và phép gọi thực tế.

Sudoers cũng không phải sandbox tổng quát cho chương trình đã được cho phép. Một quyền thực thi phải được đánh giá cùng phạm vi tác vụ và những khả năng gián tiếp của chương trình đó.

## 11. Bài tập tự giải

### Câu 1 — Đọc quy tắc

Trong rule lab, ALL ở vị trí host có nghĩa là mọi chương trình không? Phần nào giới hạn người dùng đích và phần nào giới hạn đối số?

### Câu 2 — Quyền rộng có sẵn

Một người là thành viên nhóm quản trị toàn quyền, sau đó được thêm một rule chỉ đọc báo cáo. Vì sao thử lệnh khác thành công không chứng minh rule hẹp đã sai cú pháp, và vì sao rule đó chưa giới hạn được tài khoản?

### Câu 3 — NOPASSWD và cache

Người dùng không bị hỏi mật khẩu hai lần liên tiếp. Có đủ bằng chứng kết luận rule là NOPASSWD không? Sudo -k thay đổi lớp nào?

### Câu 4 — Visudo kiểm tra gì?

Một fragment được kiểm tra riêng thành công. Vì sao vẫn phải kiểm tra toàn bộ và thử quyền hiệu lực? Cú pháp hợp lệ có chứng minh lệnh chỉ thực hiện đúng nghiệp vụ không?

### Câu 5 — Script người gọi sửa được

Rule cho chạy một script dưới root, nhưng tài khoản được cấp có thể sửa script hoặc thay nó qua thư mục cha. Vấn đề nằm ở đâu và cần bảo vệ những phần nào?

### Câu 6 — Wildcard ở đối số

Vì sao một dấu sao sau đường dẫn báo cáo có thể cấp phạm vi lớn hơn “những bản báo cáo cùng loại”, tùy triển khai? Bài dùng cách nào để giảm mơ hồ?

### Câu 7 — Thu hồi

Xóa fragment rồi sudo -k có tự dừng một chương trình đã chạy dưới root không? Làm sao kiểm chứng quyền gọi mới đã mất mà không suy từ trạng thái tiến trình cũ?

## 12. Hướng dẫn tự đối chiếu

**Câu 1.** ALL trong cột host chỉ phạm vi host. Phần (root) là danh tính đích, đường dẫn cat là chương trình, còn đường dẫn report.txt là đối số cố định theo rule.

**Câu 2.** Rule hẹp không tự xóa quyền từ nhóm hay quy tắc khác. Phải đánh giá quyền hiệu lực toàn tài khoản. Lab cần tài khoản thường mới để kiểm chứng ranh giới.

**Câu 3.** Có thể là cache xác thực. Sudo -k tác động trạng thái xác thực được nhớ, không xóa quyền sudoers, không sửa danh sách chương trình và không kết thúc tiến trình đã có.

**Câu 4.** Cấu hình có include, alias và quy tắc tương tác; kiểm tra riêng không đủ cho toàn thể. Parser kiểm cú pháp không hiểu toàn bộ tác động ứng dụng. Cần quan sát cả trường hợp được phép lẫn bị từ chối.

**Câu 5.** Người được cấp có thể đổi nội dung chương trình mà root sẽ chạy. Phải kiểm soát script, thư mục cha, các chương trình nó gọi, môi trường và đầu vào có thể ảnh hưởng hành vi; chỉ có tên đường dẫn không đủ.

**Câu 6.** Một số cách khớp wildcard có thể vượt ranh giới đối số; các triển khai cũng khác khả năng hỗ trợ. Lab dùng chương trình và đối số cố định, không dựa vào mẫu rộng.

**Câu 7.** Không. Thu hồi chính sách áp dụng cho những yêu cầu được đánh giá tiếp theo, không tự đảo ngược tiến trình đã tạo. Dùng đúng tài khoản lab thử lại câu gọi đã từng được phép và xem kết quả từ chối, đồng thời giữ nguyên đường quản trị riêng.

Một quyền theo nhiệm vụ cần chỉ rõ người gọi, danh tính đích, chương trình, đầu vào và tài nguyên người gọi có thể tác động. Visudo hỗ trợ chỉnh đúng chính sách; kiểm tra quyền hiệu lực và phép thử cả hai phía mới cho thấy phạm vi được cấp có đúng yêu cầu hay không.
