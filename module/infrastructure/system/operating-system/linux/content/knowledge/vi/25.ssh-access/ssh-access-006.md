# Cấu hình sshd, kiểm tra cú pháp và reload an toàn

Một tệp SSH đúng cú pháp vẫn có thể chặn tài khoản quản trị. Một lệnh reload thành công vẫn chưa chứng minh kết nối mới dùng chính sách mong muốn. Khi cấu hình daemon nhận truy cập từ xa, cần kiểm tra cả ý định trên đĩa, cấu hình được tính cho từng kết nối và hành vi thực tế sau nạp lại.

Bài này thuộc chương **Truy cập SSH** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường quản trị máy trạm và máy chủ. Mục tiêu là sửa đúng nguồn cấu hình sshd, dùng chế độ kiểm tra trước khi áp dụng, reload theo mô hình dịch vụ đang có, kiểm tra kết nối mới và phục hồi được khi kết quả không đạt.

## 1. Cấu hình SSH server là một thay đổi trên đường quản trị

### 1.1. Ba loại kết quả cần kiểm chứng

| Lớp | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Tệp nguồn | Đã sửa đúng giá trị và đúng phạm vi chưa? | Backup, diff, thứ tự Include và Match |
| Cấu hình được daemon tính | Một user/source cụ thể nhận chính sách gì? | sshd -t, sshd -T, sshd -T -C |
| Runtime và kết nối | Daemon đã nạp và kết nối mới thực sự dùng được chưa? | Unit/log, listener, phiên client mới |

Không lớp nào thay thế hoàn toàn lớp khác. Một bản diff đẹp không chứng minh service đọc đúng tệp ấy. Một kết quả -T đúng không chứng minh listener đã nạp lại. Một phiên SSH cũ còn hoạt động không chứng minh tài khoản vẫn vào được bằng kết nối mới.

### 1.2. Client và daemon đọc hai tệp khác nhau

| Đối tượng | Tệp thông dụng trên Ubuntu |
| --- | --- |
| SSH client toàn hệ thống | /etc/ssh/ssh_config |
| SSH client của user | ~/.ssh/config |
| SSH server | /etc/ssh/sshd_config và các Include được đọc |
| Unit quản lý daemon | ssh.service cùng drop-in |
| Socket activation nếu dùng | ssh.socket cùng nguồn/drop-in/generator liên quan |

Bài sửa phía **server**. Alias hay IdentityFile của client có thể giúp thử kết nối nhưng không đặt policy cho sshd. Đừng chỉnh ssh_config rồi reload ssh.service và mong server đổi chính sách.

### 1.3. Reload không có cửa sổ tự xác nhận như netplan try

Không có một bước “tự trở lại bản trước sau 120 giây” mặc định trong quy trình sshd ở bài này. Backup, console và kiểm tra trước/sau là những phần bạn phải chuẩn bị.

Giữ phiên quản trị đang dùng, nhưng coi nó là một kênh quan sát còn hoạt động chứ không phải bảo đảm phục hồi. Một lỗi khác có thể làm phiên đó mất. Console hoặc kênh ngoài băng cần được thử đăng nhập trước khi thay đổi có thể ảnh hưởng truy cập.

## 2. Dữ kiện lab và phạm vi thay đổi

Lab chính dùng một thay đổi nhỏ về mức log để luyện chu trình, tránh đồng thời thay tài khoản, phương thức xác thực và cổng.

| Mục | Giả định |
| --- | --- |
| Server | Ubuntu VM có OpenSSH Server đang hoạt động |
| Cổng | TCP 22, giữ nguyên |
| Địa chỉ server | 192.0.2.20 trong dữ liệu minh họa |
| Client quản trị | 192.0.2.30 nhìn từ server trong dữ liệu minh họa |
| Tài khoản quản trị | labadmin đã đăng nhập mới thành công |
| Cấu hình gốc | /etc/ssh/sshd_config, không có -f/-o tùy chỉnh ngoài kế hoạch |
| Tệp được sửa | /etc/ssh/sshd_config.d/40-lab-policy.conf đã tồn tại |
| Nội dung liên quan ban đầu | LogLevel INFO ở phạm vi global, đã xác nhận có hiệu lực |
| Ứng viên | Đổi đúng dòng đó thành LogLevel VERBOSE |
| Cứu hộ | Console VM đã đăng nhập được và có sudo |
| Quyền sở hữu | Một người/quy trình sửa nguồn trong suốt lượt thay đổi |

192.0.2.0/24 là vùng địa chỉ tài liệu. Thay bằng thông số thật của lab được phép; bài không cung cấp một server chạy sẵn và không có đầu ra đã thực thi thành công.

Tệp 40-lab-policy.conf là giả định được người dựng lab chuẩn bị. Nếu máy thực tế không có tệp ấy, đừng tự tạo nó rồi áp dụng mẫu như thể đã hiểu thứ tự nguồn. Chọn đúng tệp sở hữu policy sau khi quan sát, hoặc dựng ca riêng theo kế hoạch.

LogLevel VERBOSE tăng dữ liệu vận hành có thể ghi nhận. Trong lab, chỉ quan sát các sự kiện kiểm tra đã chọn và giữ log theo phạm vi quản trị. Khi kết thúc có thể phục hồi mức trước. Không dùng các mức DEBUG diện rộng trên hệ thống thật như một bước mặc định.

Ca chính không đổi Port, ListenAddress, khóa máy chủ, firewall, PAM, AllowUsers hay cơ chế xác thực. Các mục đó được dùng để giải thích và bài tập độc lập; khi thực hiện thật, mỗi mục cần phạm vi và tiêu chí riêng.

## 3. Ghi hiện trạng và xác định đúng tiến trình quản lý

### 3.1. Kiểm tra server và đường truy cập

Trên server:

~~~bash
cat /etc/os-release
dpkg-query -W openssh-server
printf '%s\n' "$SSH_CONNECTION"
ip -br address
sudo ss -ltnp 'sport = :22'
~~~

Nếu SSH_CONNECTION có dữ liệu, nó giúp xác định địa chỉ/cổng của chặng SSH hiện tại. Với NAT hoặc bastion, source mà server thấy có thể không phải IP laptop. Dùng chính dữ kiện thực tế ấy khi xây phép kiểm tra Match.

Ghi phương thức đăng nhập đã hoạt động, tài khoản và tác vụ cần thiết sau đăng nhập. Một thay đổi không nên được chấp nhận nếu chỉ biết cổng còn mở nhưng tài khoản quản trị không tạo được phiên mới.

### 3.2. Đọc unit, tham số và cấu hình khởi động

~~~bash
systemctl status ssh.service ssh.socket --no-pager
systemctl cat ssh.service
systemctl cat ssh.socket
systemctl show ssh.service \
    --property=CanReload --property=ExecStart --property=ExecReload
~~~

Các lệnh có thể báo một unit không tồn tại ở môi trường không dùng nó. Đọc kết quả thay vì coi mọi mã khác 0 là lý do bật cả hai mô hình.

Tìm các dữ kiện:

- Daemon chạy trực tiếp hay được socket kích hoạt.
- Unit có hỗ trợ reload không, và reload thực hiện lệnh nào.
- Daemon có đọc tệp khác qua -f không.
- Có -o, -p hoặc tùy chọn khác làm khác với cấu hình mặc định không.
- Có file môi trường/drop-in do hệ thống quản lý không.

Nếu unit dùng tham số tùy chỉnh, phép kiểm tra phải mô phỏng đúng nguồn và tùy chọn liên quan. Chạy sshd -t với tệp mặc định không kiểm chứng một service thực tế đang đọc tệp khác.

Đừng sao chép nguyên một chuỗi ExecStart vào eval trong shell. Đọc và chuyển các tùy chọn cần kiểm tra có chủ đích; chuỗi trạng thái không phải dữ liệu an toàn để thực thi tùy tiện.

### 3.3. Xác lập baseline trước khi sửa

Trong giả định mặc định của lab:

~~~bash
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config
sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config
~~~

Lệnh đầu cần thành công trước khi bạn tạo ứng viên. Nếu baseline đang lỗi trong khi daemon cũ vẫn chạy, phải xử lý sự lệch giữa tệp và runtime trước; backup một cấu hình sai chưa tạo một điểm quay lại tốt.

Lệnh -T cho biết cấu hình được tính ở thời điểm chạy lệnh. Đó không phải bản dump bộ nhớ của listener đang chạy. Một giá trị mới trên đĩa có thể xuất hiện trong -T dù bạn chưa reload.

Giữ output baseline liên quan trong hồ sơ thay đổi và đọc đầy đủ lỗi/warning. Không ghi đè bản “before” bằng kết quả ứng viên rồi mất dữ kiện so sánh.

## 4. Đọc luồng cấu hình: Include, thứ tự và Match

### 4.1. Không phải “dòng cuối luôn thắng”

Sshd_config là các directive và đối số. Với nhiều directive, giá trị nhận đầu tiên có ý nghĩa quyết định, nhưng một số khóa có quy tắc đặc biệt hoặc cộng danh sách. Phải đọc tài liệu đúng directive thay vì áp một mẹo cho mọi mục.

Ubuntu thường Include các tệp *.conf trong sshd_config.d ở đầu tệp chính. Vì thế, thêm một giá trị ở cuối sshd_config có thể không đổi policy đã được đặt trước trong snippet. Xem [cấu hình OpenSSH của Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

Một tệp tên 99-local.conf không mặc định “ghi đè tất cả”. Thứ tự từ điển của Include và giá trị đã nhận trước đó cần được xét. Tệp backup vẫn khớp wildcard Include có thể trở thành nguồn bổ sung ngoài ý định.

Lab sửa đúng nơi đang sở hữu LogLevel; không thêm một bản sao nữa của cùng khóa rồi mong parser chọn theo ý mình.

### 4.2. Khoảng trắng và chú thích không tạo một phạm vi mới

Ví dụ global:

~~~sshdconfig
LogLevel INFO
~~~

Một dòng thụt vào bằng khoảng trắng không tự trở thành một khối. Phạm vi trong sshd_config được điều khiển bằng các directive như Match, không phải cây YAML theo indentation.

Cấu hình này cũng không phải shell script: không đặt export, lệnh gán shell hay lệnh systemctl vào tệp. Dùng giá trị đúng cú pháp của directive và đúng phiên bản OpenSSH được cài.

### 4.3. Match áp dụng theo ngữ cảnh kết nối

Ví dụ để phân tích, không phải thay đổi của ca chính:

~~~sshdconfig
Match User lab-audit Address 192.0.2.0/24
    X11Forwarding no
~~~

Trong khối này, các tiêu chí cần được thỏa theo cơ chế Match; user đúng nhưng source ngoài phạm vi không tự nhận cùng policy. Address là địa chỉ peer mà server xét, có thể là NAT/bastion.

Không phải mọi directive đều được phép đặt trong Match. Nếu đưa một khóa global-only vào đó, kiểm tra cú pháp có thể báo lỗi. Đặt một dòng thụt lề “giống global” sau Match không làm nó thoát phạm vi.

Match tiếp tục ảnh hưởng phần cấu hình theo luồng đọc cho đến điểm thay ngữ cảnh tương ứng. Ranh giới snippet không nên được dùng như một giả định rằng mọi phạm vi tự trở về global. Đặt các directive global ở phần được xác định rõ trước các khối điều kiện; dùng -T -C để kiểm tra.

Match all là một cách thể hiện điều kiện khớp rộng trong luồng Match, không phải lời hứa rằng mọi directive global-only giờ đều hợp lệ ở bất kỳ vị trí nào. Đọc danh sách khóa hỗ trợ và kiểm tra đúng toàn bộ cây.

Tham khảo [sshd_config](https://man.openbsd.org/sshd_config) và man sshd_config cài trên server.

### 4.4. Các nguồn khác ngoài dòng bạn sửa

Một cấu hình có thể bị tác động bởi:

| Nguồn | Ví dụ cần xem |
| --- | --- |
| Snippet được Include | Giá trị global, Match, thứ tự wildcard |
| Tệp chính | Include và defaults |
| Dòng lệnh daemon | -f, -o, -p trong mô hình thực tế |
| Unit/drop-in | Cách start/reload, môi trường và socket |
| Công cụ triển khai | Template, cloud image hoặc config manager tạo lại nguồn |
| Tài khoản/PAM/key policy | Điều kiện xác thực không nằm hết trong sshd_config |

Cần xác định ai sở hữu tệp trước khi sửa. Đầu ra được công cụ khác sinh có thể bị ghi lại ở lần triển khai. Khi có nhiều người quản trị, một lần reload có thể áp dụng cả thay đổi chưa thuộc kế hoạch của bạn nếu chúng đã nằm trên đĩa.

## 5. Kiểm tra cú pháp và cấu hình hiệu lực đúng mục đích

### 5.1. Sshd -t: điều kiện cần trước áp dụng

Trong ca mặc định:

~~~bash
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config
~~~

Chế độ này kiểm tra tính hợp lệ cấu hình và sanity của host key theo khả năng daemon. Khi thành công thường không in một thông báo dài; đọc mã trả về và stderr. Không dùng “không có chữ ERROR trên màn hình” làm thay thế cho việc lệnh đã thoát thành công.

Nếu báo tên tệp và dòng lỗi, đọc đúng vị trí cùng ngữ cảnh Include/Match. Một lỗi “directive không được phép trong Match” có thể do phạm vi phía trước, không chỉ do bản thân dòng được chỉ ra.

Lệnh không:

- Thử đăng nhập bằng mọi tài khoản.
- Xác nhận public key đã đăng ký đúng.
- Kiểm tra toàn bộ PAM, MFA, shell, home hoặc quyền file runtime.
- Chứng minh cổng đã mở và firewall cho phép.
- Bảo đảm tất cả policy đúng yêu cầu vận hành.

Sshd -t thành công là một cổng kiểm tra, không phải kết luận cuối cùng. Chế độ -t và -T được mô tả trong [sshd của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man8/sshd.8.html).

### 5.2. Sshd -T: xem giá trị đã được tính

~~~bash
sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config
~~~

Trong ca LogLevel, tìm giá trị loglevel trong output đầy đủ. Cần thấy INFO ở baseline, VERBOSE ở ứng viên theo cách parser trình bày.

Nếu tệp đã ghi VERBOSE nhưng -T vẫn cho giá trị cũ, chưa nên reload. Tìm source nhận trước, phạm vi, tệp được đọc hoặc tùy chọn dòng lệnh khác. Reload một ứng viên chưa đúng ý định không giải quyết thứ tự cấu hình.

Không chạy -f trỏ riêng một snippet rồi gọi đó là kiểm tra toàn bộ cấu hình. Snippet có thể chỉ hợp lệ trong luồng Include thật, còn giá trị cuối phụ thuộc nguồn khác.

### 5.3. Sshd -T -C: tính theo một kết nối giả định

Ví dụ dữ kiện lab:

~~~bash
sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config \
    -C user=labadmin,addr=192.0.2.30,host=client.lab.example.test,laddr=192.0.2.20,lport=22
~~~

| Khóa ngữ cảnh | Ý nghĩa cần cung cấp đúng |
| --- | --- |
| user | Tài khoản người dùng từ xa được xét |
| addr | Địa chỉ nguồn của client mà server nhìn thấy |
| host | Tên host nguồn theo ngữ cảnh kiểm tra, không phải tên server đích |
| laddr | Địa chỉ cục bộ của server ở chặng kết nối |
| lport | Cổng cục bộ mà server nhận |

Đây là mô phỏng đầu vào cho đánh giá cấu hình, không tạo kết nối từ địa chỉ ấy. Tên client ví dụ không cần được bạn tạo trong DNS chỉ để in output -C; khi policy có Match Host hoặc liên quan phân giải tên, giá trị phải phản ánh ngữ cảnh thật cần xét.

User phải là tài khoản đúng của môi trường nếu policy phụ thuộc dữ kiện như group. Nếu server dùng Match Group hoặc điều kiện khác, kiểm tra cả dữ kiện tài khoản và các nguồn cần thiết; không coi một chuỗi user bất kỳ là đại diện cho mọi quyền.

Một kiểm tra chỉ cho labadmin từ 192.0.2.30 không kiểm chứng được tài khoản triển khai, auditor hoặc kết nối qua bastion khác source. Lập ma trận ngữ cảnh theo phạm vi thay đổi.

### 5.4. Ma trận kiểm tra policy trước reload

Ví dụ một đợt thay đổi có Match:

| Ca | User | Source theo server | Ý định cần đối chiếu |
| --- | --- | --- | --- |
| Quản trị chính | labadmin | IP quản trị thật | Vẫn có phương thức quản trị bắt buộc |
| Tài khoản trong khối | lab-audit | Nguồn khớp điều kiện | Nhận đúng hạn chế của khối |
| Cùng user ngoài nguồn | lab-audit | Nguồn không khớp | Hành vi đúng policy ngoài khối |
| Tài khoản khác | deploy | Nguồn triển khai thật | Không bị thay đổi ngoài ý định |
| Đường IPv6 nếu sử dụng | User liên quan | Peer IPv6 thật | Policy không bị bỏ sót họ giao thức |

Đọc các trường liên quan như authenticationmethods, pubkeyauthentication, passwordauthentication, kbdinteractiveauthentication, permitrootlogin, allowusers/denyusers và forwarding theo yêu cầu. Không đánh dấu “đăng nhập chắc chắn được” chỉ vì một khóa có giá trị yes; các điều kiện còn lại vẫn có thể từ chối.

Lọc output bằng grep có thể tiện đọc, nhưng pipeline có thể che mã lỗi của lệnh sshd nếu chỉ nhìn mã lệnh cuối. Hãy chạy kiểm tra đầy đủ và xác nhận thành công trước; phần lọc dùng để đọc giá trị, không thay kiểm tra lỗi.

## 6. Sao lưu và viết ứng viên cho ca chính

### 6.1. Backup đúng tệp ở ngoài Include

Các lệnh chạy trong Bash trên server Ubuntu, sau khi baseline đã được xác nhận tốt. Tệp ví dụ phải tồn tại và thuộc quyền quản lý của lab:

~~~bash
SSHD_FILE=/etc/ssh/sshd_config.d/40-lab-policy.conf

sudo test -f "$SSHD_FILE"
sudo install -d -m 0700 /root/sshd-changes
CHANGE_DIR=$(sudo mktemp -d /root/sshd-changes/change.XXXXXXXX)
BACKUP_FILE="$CHANGE_DIR/40-lab-policy.conf.before"

sudo cp -a -- "$SSHD_FILE" "$BACKUP_FILE"
sudo cmp -- "$SSHD_FILE" "$BACKUP_FILE"
sudo stat -c '%a %U:%G %n' "$SSHD_FILE"
printf 'Backup file: %s\n' "$BACKUP_FILE"
~~~

Chạy từng bước và dừng nếu lỗi. Ghi đường thật vào kế hoạch; các biến này không tự có ở một console mới. Cp -a giữ metadata theo cơ chế công cụ, còn cmp xác minh nội dung byte.

Backup nằm ngoài thư mục/wildcard cấu hình đang được đọc. Không tạo một bản sao có đuôi .conf trong sshd_config.d rồi quên rằng nó vẫn được Include.

Nếu tệp là symlink hoặc do template sinh, cần xác định đúng đối tượng/đích và nguồn sở hữu trước. Lab giả định một tệp thường được quản trị trực tiếp.

### 6.2. Nếu phạm vi có nhiều tệp

Lập danh sách cho từng tệp:

- Tệp đang tồn tại nào sẽ được sửa, backup tương ứng ở đâu.
- Tệp mới nào sẽ được tạo và khi bỏ ứng viên phải đưa nó ra khỏi luồng Include thế nào.
- Unit/drop-in hoặc source quản lý nào có thể cần thay.
- Các phụ thuộc được giữ nguyên và các công cụ có thể ghi lại source.

Chép lại một tệp cũ không loại bỏ một snippet mới sai còn được Include. Ngược lại, xóa cả thư mục snippet có thể bỏ policy hợp lệ của hệ thống.

Không cần sao chép private host key vào một báo cáo cấu hình. Nếu quy trình quản trị có backup bí mật, dùng cơ chế bảo vệ riêng phù hợp; bài chỉ đổi tệp policy và không thay host key.

### 6.3. Sửa đúng một directive

Mở tệp:

~~~bash
sudoedit "$SSHD_FILE"
~~~

Đổi đúng giá trị đã xác nhận thuộc phạm vi global:

~~~sshdconfig
LogLevel VERBOSE
~~~

Không thay toàn bộ tệp nếu nó có các dòng khác cần giữ. Không đặt directive vào cuối một Match chưa được hiểu. Lab không thêm một bản LogLevel thứ hai ở nơi khác.

Đọc diff và metadata:

~~~bash
sudo diff -u -- "$BACKUP_FILE" "$SSHD_FILE"
sudo stat -c '%a %U:%G %n' "$SSHD_FILE"
~~~

Diff có mã 1 khi thấy khác biệt là bình thường. Cần xác nhận chỉ thay đúng giá trị theo kế hoạch và quyền sở hữu không cho user ngoài phạm vi sửa policy server. Không dùng chmod/chown đệ quy toàn bộ /etc/ssh.

### 6.4. Kiểm tra toàn bộ luồng ngay sau lưu

~~~bash
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config
sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config \
    -C user=labadmin,addr=192.0.2.30,host=client.lab.example.test,laddr=192.0.2.20,lport=22
~~~

Thay dữ kiện kết nối thật, đọc giá trị loglevel cùng các trường truy cập quan trọng. Trong ca này policy truy cập không được đổi. Nếu có khác biệt ngoài LogLevel, tìm nguyên nhân trước áp dụng.

Nếu không có thay đổi hoặc thay đổi sai, không tiếp tục reload để “thử xem”. Bạn đang dùng một daemon có đường quản trị quan trọng, không cần tạo thêm lần áp dụng chưa có mục đích.

Giữa lần kiểm tra cuối và reload, không có chỉnh sửa nguồn khác. Trên hệ thống có nhiều người/công cụ, cần đảm bảo quyền sở hữu lượt thay đổi hoặc kiểm tra lại. Một lệnh -t chỉ xác nhận trạng thái nguồn tại thời điểm nó đọc.

## 7. Chọn đúng loại nạp lại

### 7.1. So sánh các thao tác systemd

| Thao tác | Đối tượng được tác động | Điều chưa tự xảy ra |
| --- | --- | --- |
| systemctl reload ssh.service | Yêu cầu service nạp lại cấu hình theo ExecReload | Không nạp lại mọi unit systemd hoặc mọi listener do socket giữ |
| systemctl restart ssh.service | Dừng rồi khởi động service | Có thể tạo gián đoạn; không phải đồng nghĩa reload |
| systemctl daemon-reload | Systemd đọc lại unit, chạy lại generator | Không tự là yêu cầu sshd đọc policy ứng dụng mới |
| reload-or-restart | Có thể chuyển thành restart nếu không hỗ trợ reload | Không bảo đảm chỉ thực hiện reload |

Đừng dùng reload-or-restart như một cách viết ngắn của reload an toàn. Nó có thể thực hiện stop/start hoặc khởi động service chưa chạy, tùy trạng thái và khả năng unit. Hành vi được mô tả trong [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

Lệnh reload được unit triển khai như thế nào phải đọc từ unit thật. Với sshd, daemon có cơ chế đọc lại cấu hình khi nhận SIGHUP theo cách khởi động của nó. Nhưng không nên gửi kill/HUP tới mọi tiến trình tên sshd: bạn có thể chọn cả tiến trình phiên người dùng hoặc nhầm daemon khác.

### 7.2. Ca policy của lab: service đang chạy và hỗ trợ reload

Ca chính giữ một phiên SSH quản trị đã xác thực, do đó daemon phục vụ nó đã hoạt động theo mô hình lab. Sau khi kiểm tra cuối thành công, CanReload phù hợp và không đổi cổng/unit:

~~~bash
sudo systemctl reload ssh.service
~~~

Dừng để đọc kết quả. Không đặt restart ở sau lệnh bằng một chuỗi fallback tự động nếu reload lỗi. Một lỗi cần được chẩn đoán trước khi thực hiện thao tác có phạm vi khác.

Tiếp tục:

~~~bash
systemctl status ssh.service ssh.socket --no-pager
sudo journalctl -b -u ssh.service -u ssh.socket --no-pager -n 80
sudo ss -ltnp 'sport = :22'
~~~

Đọc log đúng thời điểm. Service còn active, listener còn đúng endpoint và không có lỗi reload là điều kiện để thử client; chúng chưa thay cho phiên mới.

### 7.3. Phiên cũ và kết nối mới

Reload policy chủ yếu cần được kiểm chứng ở các kết nối mới. Các phiên đã xác thực có thể giữ trạng thái riêng từ trước; không dùng chúng để chứng minh một hạn chế mới đã có hiệu lực cho mọi phiên hiện hành.

Đừng hứa rằng mọi loại reload/restart trong mọi unit sẽ giữ nguyên mọi session. Các lựa chọn unit, phiên bản và thao tác cụ thể có thể khác. Đó là lý do phải giữ console và biết phương án phục hồi.

Nếu yêu cầu thu hồi quyền của một phiên đang mở, đó là một mục tiêu riêng cần quy trình quản lý phiên. Chỉ đổi policy cho lần xác thực mới không tự chứng minh các phiên cũ đã bị thu hồi.

### 7.4. Khi socket activation đang chờ, service chưa chạy

Nếu socket đang nghe nhưng service chưa active, reload service có thể không phải bước phù hợp. Với thay đổi policy daemon và không đổi endpoint, kết nối kích hoạt mới cần đọc source được kiểm tra theo mô hình đang cài; quan sát activation và xác minh kết quả.

Không tự chuyển service/socket sang một mô hình khác chỉ để lệnh reload trả 0. Xác định unit và trạng thái thật, rồi dùng quy trình của môi trường.

Ca chính bắt đầu bằng kết nối quản trị hoạt động để tập reload; phần này giải thích biến thể. Socket nghe không tự chứng minh daemon sẽ đọc và chấp nhận cấu hình khi được kích hoạt, nên -t trước kết nối vẫn có giá trị.

### 7.5. Đổi Port/ListenAddress là nhánh endpoint riêng

Một policy như LogLevel khác với endpoint. Trên hệ thống socket activation, systemd có thể giữ listener; nguồn/generator/drop-in quyết định địa chỉ/cổng theo gói cài. Reload daemon một mình không chứng minh socket đã chuyển sang cổng mới.

Nếu thật sự phải đổi endpoint, lập kế hoạch riêng:

1. Ghi source sshd, unit/socket và các drop-in/generator liên quan.
2. Chuẩn bị firewall/NAT/security group và đường quản trị mới.
3. Kiểm tra cấu hình cùng chính sách tài khoản.
4. Nạp lại source unit/generator và áp dụng listener theo tài liệu đúng phiên bản.
5. Kiểm tra ss và kết nối mới tới endpoint mới.
6. Chỉ gỡ endpoint cũ khi đường mới đã được xác minh.

Daemon-reload có thể chạy lại generator nhưng không phải bằng chứng socket runtime đã đóng/mở đúng. Không sửa tệp sinh trong /run làm nguồn lâu dài. Ubuntu mô tả thay đổi socket activation và generator trong [tài liệu cộng đồng về OpenSSH](https://discourse.ubuntu.com/t/sshd-now-uses-socket-based-activation-ubuntu-22-10-and-later/30189/1).

Bài không cung cấp một cặp restart áp dụng đại trà cho đổi cổng vì trạng thái unit và gói thực tế phải được biết trước. Với mục tiêu luyện reload policy, giữ endpoint là lựa chọn rõ ràng của ca lab.



## 8. Xác minh bằng một transport mới

### 8.1. Giữ đường lui trong suốt phép thử

Giữ nguyên console hoặc phiên quản trị đã được kiểm tra cho đến khi phiên mới thành công và kết quả được ghi lại. Không đóng phiên cũ ngay sau reload; nó là đường phục hồi nếu xác thực mới thất bại. Nếu có bastion, VPN, jump host hoặc MFA, giữ đúng chuỗi đó trong phép thử thay vì kết nối tắt để làm cho ca thử dễ hơn.

Từ máy client thật, mở một transport mới. Tắt multiplexing để không vô tình dùng lại một TCP connection đã xác thực:

~~~bash
ssh -o ControlMaster=no \
    -o ControlPath=none \
    -o ConnectTimeout=10 \
    -p 22 labadmin@192.0.2.20
~~~

Đây là mẫu lệnh; thay địa chỉ, user, port, `IdentityFile`, `ProxyJump` và cơ chế MFA theo lab. Không thêm `StrictHostKeyChecking=no`, không xóa `known_hosts` để che một thay đổi host key. Nếu host key thực sự đổi, dừng phép thử và điều tra nguyên nhân độc lập; đổi policy `sshd` không phải lý do hợp lệ để bỏ kiểm tra danh tính máy chủ.

Sau khi đăng nhập, kiểm tra một dấu vết tối thiểu:

~~~bash
whoami
hostname --fqdn
printf 'SSH_CONNECTION=%s\n' "$SSH_CONNECTION"
sudo -n true
~~~

`sudo -n true` chỉ phù hợp khi lab đã xác nhận quyền sudo không cần prompt. Nếu không, dùng thao tác sudo được phê duyệt và ghi rõ nó đã yêu cầu yếu tố nào. `whoami` phải là user thử nghiệm; `SSH_CONNECTION` cho biết peer và cổng mà server nhìn thấy, hữu ích khi có NAT. Không coi một shell mở được là bằng chứng cho mọi policy, forwarding hoặc subsystem.

Nếu ca thay đổi là `LogLevel`, tạo một sự kiện bình thường mà không cố tình làm lộ bí mật, rồi đối chiếu log server theo thời điểm kết nối:

~~~bash
sudo journalctl -b -u ssh.service --since "5 minutes ago" --no-pager
~~~

Thông điệp cụ thể phụ thuộc phiên bản OpenSSH, unit, facility và journald/syslog; không viết trước một chuỗi log rồi đánh dấu PASS chỉ vì chuỗi đó không xuất hiện. Log phía server là bằng chứng hoạt động của daemon. `ssh -v` hoặc `ssh -vv` ở client là chẩn đoán phía client, không thay thế log server và không chứng minh rằng `LogLevel` đã được áp dụng cho mọi tiến trình.

`sshd -T` sau reload vẫn đọc cấu hình trên đĩa trong một lần chạy kiểm tra. Nó hữu ích để đối chiếu source hiện tại, nhưng không phải ảnh chụp bộ nhớ của daemon đang phục vụ. Kết luận “đã áp dụng” nên ghép ba mảnh: reload của đúng unit thành công, log hoặc trạng thái runtime không báo lỗi, và transport mới đạt tiêu chí dự kiến.

### 8.2. Kiểm tra theo ma trận kết nối

| Trường hợp | Cách tạo transport | Kết quả phải ghi |
| --- | --- | --- |
| `labadmin` từ mạng quản trị | Kết nối mới với source thật | Phương thức quản trị bắt buộc còn dùng được |
| User nằm trong `Match` | User và địa chỉ thỏa điều kiện thật | Directive hạn chế trong khối có hiệu lực |
| Cùng user ngoài mạng | Địa chỉ thật không khớp | Nhận policy ngoài khối |
| `deploy` qua bastion | Giữ `ProxyJump`/NAT như vận hành | Server thấy source và quyền đúng dự kiến |
| IPv6 nếu có | Ép `AddressFamily inet6` khi cần | Không bỏ sót nhánh địa chỉ |

Một ca bị từ chối chỉ là bằng chứng an toàn khi môi trường thử có console, tài khoản khôi phục và tiêu chí rõ ràng. Không khóa thử user quản trị duy nhất trên máy thật để chứng minh `AllowUsers` hay `DenyUsers`. Với phép thử từ chối, ghi mã thoát, thời điểm và log liên quan; không dựa vào một thông báo client đã bị wrapper che mất.

### 8.3. Phân biệt host, addr và địa chỉ local

Khi dùng `-T -C`, `addr` là địa chỉ nguồn mà daemon nhìn thấy, còn `host` là tên host nguồn được phân giải trong ngữ cảnh `sshd`; `laddr` và `lport` là địa chỉ/cổng local của server. OpenSSH mô tả các khóa này cùng `user` và `rdomain` trong đặc tả `-C` của [sshd(8)](https://manpages.ubuntu.com/manpages/noble/man8/sshd.8.html).

Qua bastion, `addr` thường là IP của bước kết nối cuối nhìn từ server, không phải IP laptop ban đầu. Nếu policy dựa vào DNS hoặc `Match LocalAddress`, ghi lại dữ kiện thực tế và kiểm tra forward/reverse lookup theo cách hệ thống đang cấu hình. Không thay IP bằng tên dễ nhớ trong lệnh `-C`; đó là hai trường khác nhau.

### 8.4. Điều gì được coi là bằng chứng đủ

Phiếu ghi nhận một lần áp dụng nên có:

1. Hash hoặc bản sao backup của source trước thay đổi và diff chỉ ra thay đổi dự kiến.
2. Lệnh `sshd -t` thành công với đúng file được daemon dùng.
3. Ít nhất một `sshd -T -C` cho user/source quan trọng, cùng giá trị trước/sau của directive liên quan.
4. Unit reload và trạng thái listener sau thao tác.
5. Một transport mới không dùng ControlMaster, với user, source, thời gian và kết quả.
6. Log server hoặc quan sát runtime đủ để nối lần kết nối với daemon đã reload.
7. Đường rollback và người chịu trách nhiệm nếu tiêu chí không đạt.

Không ghi mật khẩu, private key, token MFA hay toàn bộ output có chứa dữ liệu nhạy cảm vào bài hoặc ticket. Có thể lưu các dòng cần thiết, đã loại bỏ bí mật, cùng mã lệnh và thời gian.

## 9. Hoàn tác có kiểm soát

### 9.1. Lỗi trước khi reload

Nếu `sshd -t` thất bại sau khi sửa mà chưa reload, đừng cố reload để xem chuyện gì xảy ra. Giữ phiên cũ, phục hồi đúng backup, rồi kiểm tra lại:

~~~bash
sudo cp -a -- "$BACKUP_FILE" "$SSHD_FILE"
sudo cmp -- "$BACKUP_FILE" "$SSHD_FILE"
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config
sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config \
    -C user=labadmin,addr=192.0.2.30,host=client.lab.example.test,laddr=192.0.2.20,lport=22
~~~

Nếu `sshd -t` đã thất bại thì daemon đang chạy có thể vẫn phục vụ theo cấu hình cũ trong bộ nhớ, nhưng source trên đĩa đang nguy hiểm cho lần restart/boot sau. Vì vậy vẫn phải sửa source ngay; không coi việc phiên cũ còn hoạt động là đã an toàn.

`cp -a` ở đây chỉ là ví dụ khi backup là bản sao chính xác của cùng đối tượng. Nếu file là symlink, template hoặc đã có chỉnh sửa hợp lệ khác sau lúc backup, dừng lại và khôi phục qua nguồn sở hữu đúng. Không chép mù một bản cũ lên tệp do công cụ quản lý cấu hình kiểm soát.

### 9.2. Lỗi sau reload hoặc transport mới thất bại

Nếu reload trả lỗi, đọc `systemctl status`, journal và mã thoát trước khi chọn thao tác tiếp theo. Không nối `reload || restart` trong một lệnh tự động. Nếu reload đã thành công nhưng kết nối mới thất bại, giữ console và phiên cũ, xác định là lỗi endpoint, xác thực, Match, PAM, firewall hay client trước khi rollback.

Quy trình rollback cho ca đã áp dụng:

~~~bash
sudo cp -a -- "$BACKUP_FILE" "$SSHD_FILE"
sudo diff -u -- "$BACKUP_FILE" "$SSHD_FILE"
sudo /usr/sbin/sshd -t -f /etc/ssh/sshd_config
sudo /usr/sbin/sshd -T -f /etc/ssh/sshd_config \
    -C user=labadmin,addr=192.0.2.30,host=client.lab.example.test,laddr=192.0.2.20,lport=22
sudo systemctl reload ssh.service
systemctl status ssh.service --no-pager
sudo ss -ltnp 'sport = :22'
~~~

Chỉ reload sau khi source phục hồi đã vượt qua kiểm tra. Sau đó lặp transport mới và đối chiếu log. Nếu service không active, không gọi reload inactive một cách mù quáng: xác định service/socket đang dùng, validate source, rồi start đúng unit hoặc khôi phục theo mô hình activation của máy.

Nếu change set từng tạo thêm snippet, phục hồi file chính là chưa đủ. Đưa snippet mới ra khỏi wildcard `Include` bằng cách đổi tên/quarantine theo quy trình được kiểm soát, hoặc phục hồi chính xác danh sách tệp trước thay đổi. Chạy `sshd -t` sau khi toàn bộ tập nguồn đã trở lại trạng thái dự kiến. Không xóa cả `/etc/ssh/sshd_config.d`; có thể làm mất policy hợp lệ của hệ thống.

### 9.3. Giữ an toàn danh tính và đường quản trị

Rollback policy không đồng nghĩa xóa host key, đặt lại firewall hoặc xóa user. Host key là danh tính của máy chủ; xóa nó có thể gây cảnh báo và làm mất tin cậy của client. Firewall và PAM có nguồn/quy trình riêng. Không reboot trước khi source trên đĩa đã hợp lệ và đường đăng nhập khôi phục đã được xác nhận.

Nếu mất cả phiên cũ lẫn phiên mới, chuyển sang console, out-of-band hoặc nhà cung cấp VM theo kế hoạch đã chuẩn bị; không cố đoán một lệnh restart từ xa. Trên console, lưu journal và trạng thái trước khi sửa, phục hồi nguồn tối thiểu, validate, rồi mới đưa service về đúng mô hình. Ghi lại thời điểm mất kết nối và các lệnh đã chạy để người khác có thể tái dựng.

### 9.4. Bản ghi hoàn tác

Một bản ghi tốt nêu rõ: backup nào được dùng, file nào đã phục hồi, diff sau phục hồi, kết quả `-t` và `-T -C`, unit đã reload/start, listener quan sát được, và một transport mới sau rollback. Nếu có tệp nguồn bên ngoài `/etc/ssh`, ghi chủ sở hữu của nguồn đó và hành động cần chạy ở lần triển khai kế tiếp; sửa thủ công chỉ là biện pháp phục hồi tạm thời khi source chuẩn chưa được cập nhật.

## 10. Ma trận chẩn đoán nhanh

| Triệu chứng | Kiểm tra ưu tiên | Hướng xử lý |
| --- | --- | --- |
| `sshd -t` báo lỗi | Đường dẫn `-f`, dòng lỗi, quyền đọc, include và key | Sửa/khôi phục source; chưa reload |
| `-t` PASS nhưng `-T -C` không như mong đợi | User, `addr`, `host`, `laddr`, `lport`, thứ tự Include, Match | Chạy lại với dữ kiện thật; đọc toàn bộ output liên quan |
| `-T` thấy giá trị mới nhưng SSH vẫn hành xử cũ | Đang dùng session multiplex, daemon chưa reload, hoặc sai unit/source | Tắt ControlMaster, kiểm tra reload/log/unit, mở transport mới |
| Reload báo unit không hỗ trợ | `systemctl show` và mô hình service/socket | Dùng thao tác được unit hỗ trợ sau khi validate; không tự restart |
| Service active nhưng không có listener 22 | `systemctl status`, `ss -ltnp`, `Port`, `ListenAddress`, socket | Xác định endpoint thực; không sửa `/run` sinh tự động |
| Client báo host key changed | `ssh-keygen -F`, inventory host key, console xác minh | Điều tra thay đổi danh tính; không bỏ strict checking |
| Chỉ một user bị từ chối | Account lock, Allow/Deny, group, PAM, key options, shell | Đối chiếu log server và `-T -C`; không kết luận chỉ từ một directive |
| User đăng nhập được nhưng forwarding hỏng | `AllowTcpForwarding`, `DisableForwarding`, request và policy key | Kiểm tra channel cụ thể; shell thành công chưa đủ |
| Log không có chuỗi mong đợi | Facility/journal, thời gian, log level, unit thực | Lọc theo thời điểm và PID; không bịa thông điệp cố định |
| Rollback file chính nhưng vẫn lỗi | Snippet mới còn trong Include hoặc template ghi đè | Kiểm kê toàn bộ source và chủ sở hữu; validate lại toàn luồng |
| Socket nghe dù service inactive | Socket activation | Quan sát unit/generator theo phiên bản; không ép mô hình service thường |
| Tính năng chỉ hỏng sau reboot | Source trên đĩa khác runtime hoặc generator/override chưa được lưu | So sánh source, unit, drop-in và `-T`; sửa nguồn chuẩn trước reboot |

Khi chẩn đoán, đổi một biến tại một thời điểm và ghi mã thoát. Tránh chạy đồng thời nhiều lệnh sửa khiến log không còn chỉ ra nguyên nhân. Nếu cần tăng `LogLevel` để quan sát, ghi đó là thay đổi tạm thời và lập kế hoạch trả về mức cũ sau khi đủ bằng chứng.



## 11. Bài tập độc lập

Các tình huống sau độc lập với nhau. Không áp dụng chúng đồng thời lên ca lab chính. Chỉ thực hiện thay đổi trên VM có console; các câu hỏi phân tích có thể giải mà không gây lỗi trên máy.

### 11.1. Đề bài

**Bài 1 — Cú pháp hợp lệ nhưng không còn quyền quản trị**

Máy có hai user là `labadmin` và `deploy`. Cả hai đang đăng nhập được bằng khóa, không có Match. Một ứng viên chứa:

~~~sshdconfig
AllowUsers deploy
~~~

`sshd -t` trả 0. Một người đề xuất reload rồi đóng phiên `labadmin` cũ. Hãy chỉ ra điều chưa được kiểm chứng, user nào nằm ngoài danh sách và việc cần làm trước khi áp dụng.

**Bài 2 — Tên 99 không bảo đảm ưu tiên**

Trong lab, toàn bộ các dòng sau đều thuộc global; wildcard được đọc theo thứ tự từ điển tại Include ở đầu file:

~~~text
/etc/ssh/sshd_config.d/10-baseline.conf: LogLevel INFO
/etc/ssh/sshd_config.d/99-debug.conf:    LogLevel VERBOSE
~~~

Không có `LogLevel` nào khác và không có Match. Người vận hành kỳ vọng `99-debug.conf` ghi đè `10-baseline.conf`. Hãy dự đoán giá trị cần thấy từ `sshd -T` và cách sửa source cho đúng ý định mà không tiếp tục thêm dòng trùng.

**Bài 3 — Source qua bastion**

Laptop có IP `192.0.2.30` nhưng server nhận TCP từ bastion `192.0.2.40`. User là `labadmin`, server local là `192.0.2.20:22`. Policy dùng `Match Address 192.0.2.40`. Bạn muốn kiểm tra với `-T -C`. Hãy nêu `addr`, `laddr`, `lport` và giải thích vì sao `host` không phải tên server đích.

**Bài 4 — Đĩa đã thay, runtime chưa thay**

Sau khi sửa source từ `LogLevel INFO` thành `VERBOSE`, `sshd -T` cho `loglevel VERBOSE` nhưng chưa chạy reload. Có được kết luận daemon đang phục vụ đã dùng giá trị mới không? Cần ghép thêm bằng chứng nào?

**Bài 5 — Hai lệnh có chữ reload**

Một người chỉ chạy `systemctl daemon-reload` sau khi sửa `sshd_config` rồi báo SSH policy đã nạp. Hãy phân biệt đối tượng mà lệnh đó tác động với `systemctl reload ssh.service`. Khi nào cần đọc unit thay vì đoán?

**Bài 6 — Socket không đổi theo kỳ vọng**

Máy dùng socket activation. Sau khi sửa `Port`, chạy `sshd -t` và `systemctl daemon-reload`, `ss` vẫn thấy cổng cũ. Hãy nêu vì sao hai bước trên chưa chứng minh endpoint runtime đã đổi, và cần biết thêm những nguồn nào trước khi áp dụng listener.

**Bài 7 — Đăng nhập thứ hai thực ra là channel cũ**

Client bật ControlMaster. Sau reload, lệnh `ssh` thứ hai mở shell ngay mà không thực hiện trao đổi xác thực mới tới server. Kết quả đó có đủ chứng minh một thay đổi phương thức xác thực không? Hãy viết cách thử dùng transport mới mà vẫn giữ kiểm tra host key.

**Bài 8 — Hoàn tác chưa đủ tập tệp**

Change set sửa `sshd_config` và tạo `sshd_config.d/50-lab-new.conf`. Rollback chỉ chép lại backup của file chính. Snippet mới vẫn thuộc wildcard Include. Hãy nêu rủi ro còn lại, điều kiện để coi source đã phục hồi và các bước xác minh trước khi đóng phiên quản trị cũ.

### 11.2. Tự đối chiếu

**Bài 1:** `-t` chỉ kiểm tra cú pháp và key sanity trong phạm vi chức năng của nó; danh sách `AllowUsers deploy` có thể hợp lệ về cú pháp nhưng loại `labadmin` khỏi policy. Cần giữ đường phục hồi, kiểm tra toàn bộ policy với `-T -C` cho `labadmin`, sửa ứng viên nếu trái mục tiêu và chỉ áp dụng sau khi các tiêu chí truy cập được đáp ứng. Nếu thật sự có chủ đích thu hồi user, cần kế hoạch quản trị thay thế và xử lý phiên hiện hành riêng.

**Bài 2:** Với các giả định đã cho, `LogLevel INFO` được lấy trước. Tên 99 chỉ quyết định thứ tự đọc, không biến directive thành override. Sửa nguồn sở hữu giá trị hiệu lực hoặc tổ chức lại luồng Include theo kế hoạch; bỏ sự mơ hồ thay vì thêm `100-debug.conf` rồi hy vọng. Xác nhận bằng `-t` và `-T`.

**Bài 3:** `addr=192.0.2.40`, `laddr=192.0.2.20` và `lport=22`. `host` đại diện tên nguồn trong ngữ cảnh daemon; phải dùng dữ kiện phân giải thật nếu policy cần tên. Laptop IP không đại diện peer trực tiếp của kết nối tại server khi bastion tạo kết nối đích.

**Bài 4:** Chưa. `-T` đang tính từ source được chỉ định tại lần gọi công cụ, không đọc bộ nhớ daemon. Cần đúng quy trình nạp, log/trạng thái runtime, listener và transport mới theo tiêu chí. Không dùng kết quả `-T` làm chứng cứ duy nhất cho runtime.

**Bài 5:** `daemon-reload` cho systemd đọc lại định nghĩa unit và chạy generator; service reload yêu cầu ứng dụng nạp cấu hình theo cơ chế của unit. Đọc `systemctl cat/show` khi chưa biết `ExecStart`, `ExecReload`, file cấu hình hoặc mô hình socket/service. Không chuyển sang restart tự động chỉ vì reload không hỗ trợ.

**Bài 6:** Validate cú pháp không tái tạo listener. `daemon-reload` cũng không chứng minh socket đang chạy đã đóng/mở theo port mới. Cần biết phiên bản/gói, generator, unit/drop-in, listener owner và đường firewall/NAT. Sau khi lập kế hoạch theo đúng môi trường, kiểm tra `ss` và transport mới tới endpoint dự kiến.

**Bài 7:** Chưa đủ; một channel trên connection đã xác thực không lặp lại đầy đủ phép thử xác thực của transport mới. Dùng `ssh -o ControlMaster=no -o ControlPath=none ...` và giữ cấu hình key/bastion cùng kiểm tra host key. Các tùy chọn `ControlMaster` và `ControlPath` được mô tả trong [ssh_config(5)](https://man.openbsd.org/ssh_config); đối chiếu `man ssh_config` của client đang dùng.

**Bài 8:** Snippet mới vẫn có thể thay policy hoặc làm parse lỗi. Phục hồi toàn bộ tập source theo manifest của change set, đưa tệp mới ra khỏi Include khi đó là hành động rollback đã định, rồi chạy `-t` và `-T -C`. Sau áp dụng phục hồi, kiểm tra unit/listener/log và transport mới. Chỉ đóng đường quản trị cũ khi các tiêu chí đã đạt.

## 12. Phiếu thực hành và tiêu chí hoàn thành

### 12.1. Mẫu ghi kết quả

Điền bằng kết quả thật; không sao chép chữ PASS nếu chưa chạy lệnh trên lab:

~~~text
Máy và phiên bản Ubuntu:
Phiên bản gói OpenSSH:
Nguồn sshd thực sự dùng và tham số khởi động:
Mô hình listener: service / socket activation / mô hình khác
Đường console phục hồi đã thử:
User, source, local endpoint của ca quản trị:

Tệp thay đổi:
Backup ngoài Include:
Chủ sở hữu source:
Diff dự kiến:
Giá trị LogLevel trước:
Giá trị LogLevel ứng viên:

Kết quả sshd -t, thời điểm và mã thoát:
Ngữ cảnh -T -C đã dùng:
Giá trị hiệu lực liên quan:
Các khác biệt policy ngoài ý định:
Thao tác reload và mã thoát:
Trạng thái unit/listener sau thao tác:

Transport mới không multiplex:
User/source/thời điểm:
Kết quả thao tác quản trị bắt buộc:
Log server đối chiếu:
Kết quả các hàng Match cần thử:

Quyết định: giữ thay đổi / hoàn tác
Nếu hoàn tác: tập tệp phục hồi, validate, áp dụng, transport mới
Điểm chưa kiểm chứng:
Mức LogLevel cuối cùng và thời điểm trả về nếu là thay đổi tạm:
~~~

Mẫu này buộc tách rõ source, kiểm tra cấu hình và kết quả chạy thật. Một báo cáo “reload xong, SSH vẫn được” thiếu user/source/transport và thời điểm sẽ khó dùng khi sự cố xảy ra sau đó.

### 12.2. Tiêu chí hoàn thành ca chính

Ca thực hành đạt khi:

- Xác định được file server, Include, tham số khởi động và unit đang quản lý.
- Có baseline tốt và bản backup phục hồi được, nằm ngoài luồng Include.
- Diff chỉ đổi `LogLevel INFO` sang `LogLevel VERBOSE` tại nguồn global đã biết hiệu lực.
- `sshd -t` thành công và `sshd -T -C` phản ánh đúng ứng viên cho ngữ cảnh quản trị.
- Reload đúng unit theo mô hình đang hoạt động; log và listener không chỉ ra lỗi mới.
- Kết nối quản trị bằng transport mới thành công, host key được xác minh và quyền cần thiết được đối chiếu.
- Có quyết định giữ thay đổi hoặc hoàn tác; nếu hoàn tác thì source và transport mới sau phục hồi đều đã kiểm chứng.
- Các giới hạn được ghi rõ: chưa thử IPv6, tài khoản khác, failover hoặc reboot thì không tuyên bố đã xác nhận các phần đó.

Một lần reboot không phải điều kiện mặc định của bài reload. Nếu môi trường yêu cầu kiểm tra sau reboot trong cửa sổ bảo trì riêng, bảo đảm source đã hợp lệ, backup/console còn dùng được, rồi quan sát unit, listener và đăng nhập mới sau khởi động.

### 12.3. Tài liệu để tra đúng phiên bản

Ưu tiên manual cài trên máy để biết directive và hành vi của phiên bản đang chạy:

~~~bash
man sshd
man sshd_config
man ssh
man ssh_config
man systemctl
~~~

Có thể đối chiếu với [OpenSSH server của Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/), [sshd(8) cho Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man8/sshd.8.html), [sshd_config(5) của OpenBSD](https://man.openbsd.org/sshd_config) và [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html). Tài liệu “latest” có thể mô tả tùy chọn mới hơn gói trên máy; chỉ dùng directive mà bản cài thực sự hỗ trợ và luôn chạy kiểm tra ứng viên trước áp dụng.
