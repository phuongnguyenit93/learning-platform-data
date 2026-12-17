# Giới hạn tài khoản đăng nhập và cấu hình xác thực theo chính sách

## 1. Từ “SSH đang chạy” tới chính sách truy cập rõ ràng

Một server SSH hoạt động chưa trả lời những câu hỏi:

- Tài khoản nào được phép vào?
- Được vào từ nguồn nào?
- Cần phương thức xác thực nào và theo thứ tự nào?
- Root có được đăng nhập trực tiếp không?
- Tài khoản đã xác thực được phép mở shell, chạy lệnh hay chỉ dùng một chức năng riêng?
- Quản trị viên còn đường phục hồi nào nếu cấu hình sai?

Bài này tập trung hai tầng đầu của chính sách: **ai được xét cho đăng nhập** và **bằng chứng xác thực phải hoàn thành**. Những giới hạn session/forwarding được nhắc khi cần phân biệt, không triển khai một hệ thống chroot hoặc SFTP riêng.

Sau bài này, bạn có thể:

1. Thiết kế ma trận tài khoản, nhóm, nguồn kết nối và phương thức xác thực.
2. Phân biệt AllowUsers, DenyUsers, AllowGroups và DenyGroups.
3. Giải thích PasswordAuthentication, KbdInteractiveAuthentication, PubkeyAuthentication và UsePAM.
4. Đọc AuthenticationMethods theo quan hệ AND/OR thay vì chỉ bật nhiều phương thức.
5. Dùng Match đúng phạm vi và kiểm cấu hình theo từng connection context.
6. Đối chiếu tài khoản/nhóm thực qua NSS, không chỉ đọc một tệp nhóm.
7. Kiểm tra bằng sshd -t và sshd -T -C trước khi áp dụng.
8. Thử chính sách trên VM có console, giữ đường quản trị và kiểm cả ca được phép lẫn ca bị từ chối.
9. Khôi phục đúng nguồn cấu hình nếu kết quả không khớp ma trận.

Bài dùng Ubuntu và OpenSSH. Không sao chép chính sách key-only của lab vào một server đang dùng MFA, LDAP/SSSD, GSSAPI hoặc tài khoản tự động mà chưa có thiết kế tương ứng.

## 2. Tách các lớp của quyền truy cập

### 2.1. Một kết nối đi qua nhiều điều kiện

~~~text
Đúng endpoint và kết nối mạng
  → Client xác minh host identity
  → Server nhận diện user/account
  → Policy user/group/source cho phép xét đăng nhập
  → Hoàn thành chuỗi authentication bắt buộc
  → Các điều kiện account/session/PAM phù hợp
  → Mở session hoặc chức năng được cấp
  → Quyền hệ điều hành/sudo quyết định thao tác tiếp theo
~~~

Sơ đồ là mô hình để phân tích; thứ tự chi tiết của log có thể khác theo implementation. Kết quả cuối cần thỏa tất cả điều kiện liên quan, không chỉ một dòng “public key accepted”.

### 2.2. Được vào SSH không đồng nghĩa có sudo

AllowGroups của sshd chọn nhóm được phép đăng nhập SSH. Nhóm đó không tự nhận quyền sudo.

Ngược lại, thuộc nhóm có quyền sudo không tự vượt AllowGroups hoặc DenyGroups của SSH. Một account quản trị có thể bị tự khóa đường SSH nếu không được đưa vào tập cho phép.

Không dùng nhóm sudo làm tên viết tắt của mọi nhóm SSH nếu yêu cầu tổ chức có vai trò khác nhau. Thiết kế nhóm riêng cần có chủ sở hữu và quy trình cấp/rút thành viên.

### 2.3. Public key không vượt mọi policy tài khoản

Một key có trong authorized_keys có thể vẫn không cho login vì:

- User nằm trong deny list hoặc thiếu allow group.
- Account hết hạn hoặc PAM account policy từ chối.
- Nguồn kết nối không phù hợp.
- Key có option giới hạn hoặc không đáp ứng policy.
- Thuật toán/chữ ký không được phép.
- Các điều kiện authentication khác chưa hoàn thành.
- Session/shell hoặc tài nguyên cần thiết bị từ chối.

Đừng xóa/rút toàn bộ allow list chỉ vì một key hợp lệ chưa vào được. Khoanh vùng lớp từ bằng chứng.

### 2.4. Giới hạn login không tự thu hồi phiên đã mở

Một chính sách mới thường ảnh hưởng các lần xác thực mới. Nó không phải lời hứa đóng mọi phiên đã có hoặc thu hồi tất cả quyền trong các process đang chạy.

Thu hồi khẩn cấp một account có thể cần xử lý session, token/key/certificate, nhóm và nguồn danh tính theo quy trình riêng. Bài chỉ kiểm kết nối mới; không tự kill phiên người khác.

### 2.5. Nhận diện host trước khi đưa credential

Bài tập trung server policy nhưng client vẫn phải xác minh host key. Nếu host identity không khớp, dừng trước khi nhập credential.

Không dùng StrictHostKeyChecking=no để làm các test auth chạy tiếp. Một ca bị từ chối bởi host verification chưa kiểm được chính sách tài khoản của server.

## 3. Thiết kế ma trận trước cấu hình

### 3.1. Viết yêu cầu theo hành vi

Một ma trận minh họa:

| Vai trò | SSH login | Phương thức | Nguồn | Quản trị sau login |
|---|---|---|---|---|
| Quản trị vận hành | Có theo cấp quyền | Theo policy quản trị, ví dụ key hoặc key + MFA | Mạng quản trị được cấp | Sudo theo policy riêng |
| Người vận hành ứng dụng | Có khi cần | Theo policy của vai trò | Được quản lý | Quyền ứng dụng cụ thể |
| Account bị đình chỉ | Không | Dù còn key hợp lệ | Mọi nguồn trong phạm vi | Xử lý thu hồi riêng |
| Service account không cần SSH | Không | Không mở ngoại lệ chỉ vì account tồn tại | Không áp dụng | Chạy service theo thiết kế |
| Root | Theo quyết định rõ | Không suy từ default | Theo thiết kế | Khác với admin dùng sudo |

Không có một policy mẫu đúng cho mọi máy. Lab phía sau chọn key-only để minh họa kiểm chứng, không phủ nhận những thiết kế MFA được quản lý.

### 3.2. Ghi đường khôi phục

Trước một thay đổi có thể từ chối login:

~~~text
Console/OOB đã dùng thử:
Tài khoản quản trị còn được phép:
Key/phương thức của quản trị đã kiểm từ kết nối mới:
Nguồn IP thật server thấy:
Tệp nguồn và ai quản lý:
Backup:
Cách validate, áp và khôi phục:
Người/nhóm chịu trách nhiệm nếu identity backend lỗi:
~~~

Một phiên SSH đang mở hữu ích để giữ trong lúc thử, nhưng không thay console độc lập. Nó có thể mất do mạng, timeout hoặc thao tác khác.

### 3.3. Authentication và authorization phải được ghi riêng

Ví dụ “key A đúng” là một dữ kiện authentication. “User thuộc nhóm được login” là dữ kiện policy tài khoản. “Được sudo lệnh X” là quyền sau session.

Báo cáo rõ từng lớp giúp tránh một kết luận quá mức như “SSH an toàn” chỉ từ một lần đăng nhập thành công.

## 4. Giới hạn theo user và group

### 4.1. AllowUsers và DenyUsers

Fragment:

~~~sshconfig
AllowUsers opsadmin appoperator
DenyUsers retired-account
~~~

Nếu AllowUsers được cấu hình, user phải khớp tập cho phép tương ứng. DenyUsers từ chối user khớp, không được ghi đè đơn giản bằng việc đưa tên đó thêm vào AllowUsers.

Dùng **tên user**, không dùng UID số với ý nghĩa ID. Pattern cần theo cú pháp OpenSSH, không phải regex tùy ý.

Fragment chỉ để đọc khái niệm, không chép lên máy có tài khoản quản trị khác.

### 4.2. AllowGroups và DenyGroups

~~~sshconfig
AllowGroups ssh-login ssh-admin
DenyGroups ssh-suspended
~~~

Group policy xét primary hoặc supplementary group theo dữ liệu danh tính được server dùng. Một user thuộc nhóm allowed nhưng đồng thời thuộc nhóm denied vẫn bị từ chối bởi điều kiện deny liên quan.

Dùng tên group, không đặt GID số rồi mặc định sshd hiểu nó là ID.

Các directive và quan hệ allow/deny được mô tả tại [sshd_config](https://man.openbsd.org/sshd_config). Đối chiếu man của bản Ubuntu đang cài trước khi dựa vào hành vi phiên bản mới.

### 4.3. Khi có cả allow user và allow group

Nếu cả hai điều kiện được cấu hình cho một context, user phải vượt **cả** điều kiện user và điều kiện group. Đây không phải “chỉ cần nằm trong một trong hai danh sách”.

Ví dụ:

~~~text
AllowUsers:  opsadmin
AllowGroups: ssh-login

opsadmin không thuộc ssh-login → không đạt group gate
learner thuộc ssh-login nhưng không khớp AllowUsers → không đạt user gate
~~~

Deny rules, account state và authentication còn áp dụng tiếp. Không dùng một allow list để “cứu” user bị một deny rule chặn.

### 4.4. Giới hạn nguồn trong USER@HOST

Fragment minh họa:

~~~sshconfig
AllowUsers appoperator@10.97.0.0/24
~~~

HOST ở đây là **nguồn client theo server nhìn thấy**, không phải hostname server cần đăng nhập. CIDR phải đúng network/mask theo schema.

NAT, bastion hoặc proxy SSH có thể làm server thấy địa chỉ khác laptop. Xác minh từ log/context trước khi áp.

Một IP nằm trong subnet được cấp chưa chứng minh identity người dùng. Điều kiện nguồn chỉ là một lớp, không thay authentication.

### 4.5. Tránh pattern mơ hồ

Cẩn thận với wildcard, pattern phủ rộng, hostname phụ thuộc DNS và các điều kiện negation. Không viết một negative pattern đơn lẻ rồi tự coi đó là “cho mọi thứ trừ X” khi chưa có positive match theo cú pháp yêu cầu.

Khi có nhiều nhóm/user tương tự, dùng tên tường minh cho lab để dễ kiểm chứng. Một chính sách production cần quy ước tên và vòng đời, không chỉ một glob tiện tay.

## 5. Đọc tài khoản và nhóm thực tế

### 5.1. NSS có thể dùng nguồn ngoài /etc

Dữ liệu account có thể tới từ local files, LDAP/SSSD hoặc nguồn khác. Không chỉ tìm tên trong /etc/passwd rồi kết luận user không tồn tại.

Các lệnh read-only, với user lab có thật:

~~~bash
getent passwd sshlab-admin
id sshlab-admin
id -nG sshlab-admin
getent group ssh-lab-login
getent group ssh-lab-suspended
~~~

Cột member của getent group không nhất thiết thể hiện mọi user có primary group đó. Dùng id cho đúng user để kiểm primary/supplementary group.

Thông tin id được mô tả tại [id(1)](https://man7.org/linux/man-pages/man1/id.1.html).

### 5.2. Nhóm của process hiện có và tra cứu user

`id` không tên user có thể mô tả credentials của process đang chạy. `id username` tra user theo cơ chế của hệ thống.

Sau thay membership, session cũ có thể giữ group credentials cũ; một lookup/new login có thể có kết quả khác theo backend/cache. Không dựa vào một terminal cũ để kết luận sshd mới sẽ áp cùng dữ liệu.

Bài lab dùng account/group đã chuẩn bị trước, không thêm/rút nhóm trong khi đang thử policy.

### 5.3. Khóa password không đồng nghĩa disable mọi login

Có thể đọc trạng thái password/account ở phạm vi được phép, ví dụ:

~~~bash
sudo passwd -S sshlab-learner
sudo chage -l sshlab-learner
~~~

Không dump /etc/shadow hoặc hash password. Password lock, password expiry và account expiry là các trạng thái khác nhau; tác động lên SSH còn phụ thuộc PAM/implementation/policy.

Lệnh khóa password không được coi là cơ chế bảo đảm từ chối mọi loại credential. Một key có thể còn được dùng trong một số mô hình. Xem [passwd(1)](https://man7.org/linux/man-pages/man1/passwd.1.html).

Nếu mục tiêu là đình chỉ SSH, dùng policy được quản lý và kiểm chứng mọi đường vào liên quan. Thu hồi toàn account cần quy trình riêng, không đổi trạng thái thật trong bài này.

### 5.4. Shell, PAM và nguồn danh tính còn có thể từ chối

Một shell không đăng nhập được, account hết hạn hoặc PAM account rule có thể ngăn session ngay cả khi key được xác nhận. Forced command/SFTP có semantics riêng; không dùng một nhận định về shell để hứa chặn mọi chức năng.

Nếu LDAP/SSSD đang lỗi hoặc cache không nhất quán, trước hết xác định dữ liệu danh tính mà host đang dùng. Không tạo một user local trùng tên để đi vòng khi chưa có thiết kế.



## 6. Chọn phương thức xác thực theo chính sách

### 6.1. Những directive không thay thế nhau

| Directive | Điều khiển chính | Không được suy ra |
|---|---|---|
| `PubkeyAuthentication` | Cho phép public-key authentication theo policy key khác | Mọi key được gửi đều hợp lệ |
| `PasswordAuthentication` | Phương thức SSH password | Đã tắt mọi cách nhập password/prompt khác |
| `KbdInteractiveAuthentication` | Trao đổi keyboard-interactive | Chắc chắn là OTP hoặc MFA |
| `UsePAM` trên Ubuntu/Linux phù hợp | Tích hợp PAM auth/account/session theo cấu hình | Tự cài hoặc tự yêu cầu MFA |
| `AuthenticationMethods` | Chuỗi phương thức bắt buộc/nhánh thay thế | Tự bật method đang bị disable |
| `PermitEmptyPasswords` | Có cho phép password rỗng trong trường hợp tương ứng | Là cách khóa toàn bộ account |
| `PermitRootLogin` | Chính sách root SSH trực tiếp | Là chính sách sudo của admin |

Đọc directive trên server; option ở client chỉ lựa chọn thử trong khả năng server cho phép, không ép server bật một method bị tắt.

### 6.2. Password và keyboard-interactive có thể cùng hỏi password

Với PAM, keyboard-interactive có thể hiển thị prompt mật khẩu hoặc một chuỗi challenge khác. Vì vậy chỉ đặt:

~~~sshconfig
PasswordAuthentication no
~~~

chưa đủ để kết luận không còn đường password qua keyboard-interactive.

Nếu policy thực là key-only, phải đọc cả keyboard-interactive và AuthenticationMethods cho từng context. Nếu policy là key + MFA qua PAM, keyboard-interactive lại có thể là thành phần cần bật.

Không dùng cùng một template tắt tất cả prompt cho cả hai yêu cầu trái nhau.

### 6.3. UsePAM không chỉ là xác thực password

Trên OpenSSH với PAM, account/session processing còn có thể chạy cho các authentication type khác khi được bật. Key-only không đồng nghĩa phải tắt PAM.

Tắt UsePAM có thể bỏ các kiểm tra account/session đang cần. Bài giữ UsePAM theo baseline Ubuntu đã xác minh, không chỉnh PAM stack, không đổi module/control flag.

Hành vi tích hợp Linux được mô tả trong [sshd_config của OpenSSH portable trên Debian](https://manpages.debian.org/bookworm/openssh-server/sshd_config.5.en.html#UsePAM). Đây là lý do cần đối chiếu tài liệu của đúng bản Linux, thay vì áp nguyên option hệ điều hành khác.

### 6.4. Key-only là một policy cụ thể

Fragment đọc ý nghĩa:

~~~sshconfig
PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
~~~

User phải hoàn thành publickey và còn vượt các gate account/policy khác. Nó không kiểm chứng đã có key hợp lệ hoặc đường quản trị còn hoạt động.

Nếu một quy trình tự động dùng GSSAPI, certificate hoặc cơ chế khác theo thiết kế, fragment này có thể thay hành vi cần thiết. Chỉ áp khi ma trận đã quyết định đúng và preflight đã kiểm hết các actor.

### 6.5. Dấu phẩy là chuỗi, dấu cách là nhánh

Ví dụ:

~~~sshconfig
AuthenticationMethods publickey,password
~~~

Nghĩa là publickey **rồi** password đều phải thành công trong chuỗi đó. Không phải key hoặc password.

Ví dụ khác:

~~~sshconfig
AuthenticationMethods publickey,password publickey,keyboard-interactive:pam
~~~

Có hai nhánh: key rồi password, **hoặc** key rồi keyboard-interactive qua PAM theo khả năng server. Dấu cách giữa hai list không làm cả hai list bắt buộc cùng lúc.

Các method được liệt kê vẫn phải được cấu hình bật và có backend phù hợp. Nếu yêu cầu password nhưng PasswordAuthentication no, policy có thể không thể hoàn thành hoặc bị validation từ chối theo bản cài.

Cú pháp và các điều kiện được mô tả tại [AuthenticationMethods](https://man.openbsd.org/sshd_config#AuthenticationMethods).

### 6.6. Bật key và password không tự bắt cả hai

Cấu hình bật cả publickey và password mà vẫn dùng policy chấp nhận một method phù hợp thường cho các lựa chọn thay thế, không tự buộc hai bước.

Muốn bắt chuỗi phải thiết kế AuthenticationMethods và backend chính xác. Không đếm số dòng yes để gọi đó là MFA.

Key có passphrase local cũng không tự biến một lần SSH publickey thành hai bước mà server xác minh độc lập. Server không nhìn thấy cách user mở private key trên client.

### 6.7. Hai public key khác với hai factor đã được chứng minh

Chuỗi:

~~~sshconfig
AuthenticationMethods publickey,publickey
~~~

yêu cầu các khóa khác nhau theo cơ chế OpenSSH. Nhưng nếu cả hai private key cùng nằm trên một client không bảo vệ độc lập, không thể chỉ từ chuỗi này kết luận có hai yếu tố độc lập đúng yêu cầu tổ chức.

Phải phân biệt tên method trong protocol với factor, quy trình cấp phát và bảo vệ credential. Bài không tạo hay phân phối key mới.

### 6.8. Nhánh key + PAM MFA chỉ khi MFA đã sẵn sàng

Ý tưởng:

~~~sshconfig
PubkeyAuthentication yes
PasswordAuthentication no
KbdInteractiveAuthentication yes
UsePAM yes

Match Group ssh-mfa
    AuthenticationMethods publickey,keyboard-interactive:pam
~~~

Đây là fragment **thiết kế**, không apply trong lab chính. Nó chưa mô tả PAM stack, module MFA, enroll, fallback, recovery hay account/session policy.

Keyboard-interactive:pam có thể chỉ hỏi password nếu PAM stack chỉ làm việc đó. Phải kiểm chứng challenge đúng, lỗi đúng và quy trình phục hồi trước khi triển khai.

Không sửa /etc/pam.d/sshd từ một snippet ngắn để “thêm MFA nhanh”. PAM có thể ảnh hưởng nhiều tài khoản/đường đăng nhập theo nội dung thật.

### 6.9. Partial success không là login thành công

Trong chuỗi nhiều method, client có thể báo một bước thành công nhưng còn phương thức tiếp theo cần hoàn thành. Không lấy “public key accepted” hoặc “partial success” làm bằng chứng đã có session.

Đọc kết quả cuối, thứ tự method và log server. Nếu ca key-only unexpectedly yêu cầu thêm bước, xem Match/AuthenticationMethods thay vì lập tức mở rộng password.

## 7. Root login và đường quản trị

### 7.1. Các giá trị có ý nghĩa khác nhau

| Giá trị PermitRootLogin | Ý nghĩa khái quát |
|---|---|
| `no` | Không cho root SSH login |
| `prohibit-password` | Tắt password và keyboard-interactive cho root; các điều kiện/method khác vẫn cần xem |
| `forced-commands-only` | Trường hợp root publickey bị giới hạn forced command theo yêu cầu tương ứng |
| `yes` | Không chặn root bằng gate này, nhưng các policy khác vẫn áp |

Không gọi prohibit-password là “đã tắt root hoàn toàn”. Không gọi no là “đã cấp sudo cho admin”.

Lab chọn root SSH login không được phép và account quản trị riêng dùng key đã kiểm. Không đổi password root, sudoers hoặc quyền console.

### 7.2. Kiểm quản trị trước khi rút đường cũ

Trước khi bật key-only:

- Key admin được chuẩn bị đúng user.
- Kết nối **mới** bằng key thành công trên baseline.
- Admin nằm trong allow gate và không nằm trong deny gate.
- Chức năng quản trị cần thiết theo policy đã được xác minh.
- Console/OOB thực sự đăng nhập được.
- Không cần dùng root SSH để sửa cấu hình nếu test sai.

Nếu một điều kiện thiếu, chưa áp global policy hạn chế. Tiếp tục thiết kế/đọc cấu hình, không đánh đổi đường phục hồi để làm bài đúng mẫu.

## 8. Include, thứ tự và Match

### 8.1. Đọc cây nguồn cấu hình

OpenSSH có file chính và có thể Include snippets. Ubuntu thường có Include tới /etc/ssh/sshd_config.d/*.conf ở đầu file, nhưng cần đọc file thật của fixture.

Với nhiều directive kiểu scalar, giá trị được lấy đầu tiên có vai trò quyết định. Một file tên 99 không tự ghi đè mọi file trước như ở một số hệ cấu hình khác.

Một số list có hành vi đặc biệt hoặc có thay đổi hỗ trợ theo phiên bản. Không dùng quy tắc scalar cho mọi directive, cũng không giả định nối list luôn tạo policy mong muốn. Đọc effective config của đúng bản.

Tài liệu Ubuntu giải thích cách dùng snippet và yêu cầu test trước áp tại [OpenSSH Server](https://ubuntu.com/server/docs/how-to/security/openssh-server/).

### 8.2. Client config không phải server config

`~/.ssh/config` điều khiển ssh client. `/etc/ssh/sshd_config` và Includes của nó điều khiển server.

Đặt AllowGroups vào client config không thay server policy. Ngược lại, PreferredAuthentications ở client chỉ chọn cách thử, không thay AuthenticationMethods của server.

Đừng đọc một file đúng tên gần giống rồi apply sai component.

### 8.3. Match chọn context, không tạo account

Ví dụ thiết kế:

~~~sshconfig
Match User backupjob Address 10.97.0.0/24
    AuthenticationMethods publickey
~~~

Điều kiện trên cùng Match phải cùng thỏa theo cú pháp. User phải thật sự tồn tại và còn thỏa các gate khác.

Match không tạo user/nhóm, không cấp authorized_keys và không tạo route từ subnet đó. Address là peer address server thấy, không phải IP do client tự khai qua một biến.

### 8.4. Các block khớp không mặc định lấy “cụ thể nhất”

Nếu nhiều Match cùng thỏa, một directive được lấy theo quy tắc của daemon, không theo cảm nhận block nào cụ thể hơn. Không đặt một ngoại lệ quan trọng ở cuối rồi mong nó luôn thắng.

Ví dụ để phân tích:

~~~sshconfig
Match Group ssh-mfa
    AuthenticationMethods publickey,keyboard-interactive:pam

Match User emergency-admin
    AuthenticationMethods publickey
~~~

Nếu emergency-admin cũng thuộc ssh-mfa, phải kiểm effective config; không mặc định block user phía sau ghi đè block group trước.

Thiết kế exceptions cần rõ nguồn/thứ tự và test giao điểm. Đừng tạo một account “emergency” thực sự bypass MFA chỉ từ fragment minh họa này.

### 8.5. Kết thúc phạm vi Match có chủ đích

Match kéo dài theo cấu trúc parser tới block tiếp theo hoặc cuối dữ liệu tương ứng. Include có thể đặt trong context Match, nên không mặc định mỗi file snippet là một namespace global tách biệt.

`Match all` mở một context match mọi kết nối; không nên hiểu nó như một dấu đóng ngoặc cho phép đặt mọi directive chỉ hợp lệ global ở phía sau.

Cách dễ kiểm trong thay đổi cơ bản là giữ global policy trong nguồn global đã xác định, đặt các Match theo cấu trúc được thiết kế và tránh những directive global đi sau vùng Match không rõ.

Bài chính dùng một snippet global **không có Match** để giảm biến số; phần Match được kiểm bằng dữ liệu/context riêng.

### 8.6. Một lệnh -T không context chưa đủ

Các lệnh kiểm:

~~~bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T
sudo /usr/sbin/sshd -T \
  -C user=sshlab-admin,addr=10.97.0.20,host=client.lab.test,laddr=10.97.0.10,lport=22
~~~

Các địa chỉ/user là ví dụ fixture, không phải dữ liệu máy bạn. Context cần khớp nguồn peer, local address/port và user thật cần đánh giá.

`-t` test syntax/sanity theo daemon; `-T -C` in effective configuration với context. Chúng không thực hiện login, không kiểm hoàn chỉnh key possession, PAM/MFA availability hoặc quyền command sau session.

Cơ chế test được mô tả tại [sshd(8)](https://man.openbsd.org/sshd#t).



## 9. Lab chính: giới hạn nhóm và key-only trên VM riêng

### 9.1. Fixture bắt buộc

Người quản lý chuẩn bị server lab dùng riêng:

~~~text
Server: policy.lab.test, 10.97.0.10
SSH listener: TCP 22
Client lab: 10.97.0.20
Console hypervisor/OOB: đã đăng nhập và thao tác được
OpenSSH server: đã cài, đang hoạt động
Host key: đã xác minh độc lập và pin ở client
~~~

| User có sẵn | Nhóm liên quan | Key đúng trên baseline | Sau policy lab |
|---|---|---|---|
| `sshlab-admin` | `ssh-lab-admin` | Có, login mới thành công | Cho phép key |
| `sshlab-learner` | `ssh-lab-login` | Có, login mới thành công | Cho phép key |
| `sshlab-blocked` | `ssh-lab-login` và `ssh-lab-suspended` | Có, baseline cho phép | Từ chối bởi deny group |
| `sshlab-outsider` | Không thuộc hai allow group | Có, baseline cho phép | Từ chối bởi allow group gate |
| `root` | Theo hệ thống | Không cấp credential root cho bài | Effective policy không cho SSH root |

Account không hết hạn, shell/session/PAM baseline hoạt động. Nhóm suspended chỉ là dữ liệu mô phỏng, chưa có deny gate trên baseline.

Key user được chuẩn bị đúng nguồn/quyền. Bài không tạo user/group, đổi membership/password/authorized_keys/PAM/sudoers. Không lấy user công việc thật làm ca bị chặn.

Thiếu console, key admin hoặc baseline thì dừng ghi. Có thể làm phần đọc/thiết kế mà không áp.

### 9.2. Nguồn cấu hình được giao

Người quản lý xác nhận sshd thật đọc `/etc/ssh/sshd_config` và Include đã biết; có Include `/etc/ssh/sshd_config.d/*.conf` ở vị trí global phù hợp.

Đích mới `/etc/ssh/sshd_config.d/10-lab-access-policy.conf` chưa có. Không có directive trước đó, Match hay automation cạnh tranh làm lệch policy.

Unit thực đã được xác minh là `ssh.service`, hỗ trợ reload. Socket/listener topology đã biết; bài không đổi port, ListenAddress hoặc socket activation.

Nếu daemon dùng `-f` khác/command-line override, phải kiểm đúng nguồn thật. Không dùng -t default để kiểm file daemon không đọc.

VM không đúng contract cần kế hoạch riêng, không đổi tên file nhiều lần để cố thắng nguồn chưa hiểu.

### 9.3. Baseline từ console server

~~~bash
cat /etc/os-release
dpkg-query -W openssh-server
sudo /usr/sbin/sshd -t
systemctl status ssh.service --no-pager
systemctl status ssh.socket --no-pager
systemctl cat ssh.service
sudo ss -lntp
~~~

Socket unit không tồn tại/inactive có thể bình thường. Không tự bật/tắt nó.

Đọc nguồn:

~~~bash
sudo cat /etc/ssh/sshd_config
sudo ls -l /etc/ssh/sshd_config.d
~~~

Đọc đúng Include liên quan, không chỉ file mới. Không xuất host private key hoặc shadow.

Thu identity:

~~~bash
id sshlab-admin
id sshlab-learner
id sshlab-blocked
id sshlab-outsider
getent group ssh-lab-admin
getent group ssh-lab-login
getent group ssh-lab-suspended
~~~

Xác nhận primary/supplementary group và nguồn danh tính. Không đổi account state giữa buổi thử.

### 9.4. Baseline effective theo user

Ví dụ admin:

~~~bash
sudo /usr/sbin/sshd -T \
  -C user=sshlab-admin,addr=10.97.0.20,host=client.lab.test,laddr=10.97.0.10,lport=22
~~~

Lặp với từng user và root. Context dùng peer/local thật; addr không phải IP server.

Đọc tối thiểu:

~~~text
allowusers / denyusers nếu có
allowgroups / denygroups nếu có
pubkeyauthentication
passwordauthentication
kbdinteractiveauthentication
authenticationmethods
usepam
permitrootlogin
permitemptypasswords
authorizedkeysfile / authorizedkeyscommand theo nguồn hiện có
~~~

Lưu baseline vào ghi chú hoặc backup riêng. Thiếu dòng allowgroups có thể là chưa khai báo, không tự chứng minh mọi account login được.

### 9.5. Baseline từ client

Client có file lab sẵn:

~~~text
/opt/ssh-access-lab/client.conf
~~~

Các alias policy-admin, policy-learner, policy-blocked và policy-outsider trỏ đúng user/server/port, có IdentityFile riêng được cấp. Host key được pin strict; không forwarding/multiplexing để mỗi test tạo kết nối mới.

Đọc effective config:

~~~bash
ssh -F /opt/ssh-access-lab/client.conf -G policy-admin
~~~

Không in private key hoặc đưa passphrase vào command/report. Mở key theo cơ chế được cấp.

Baseline login mới:

~~~bash
ssh -F /opt/ssh-access-lab/client.conf policy-admin 'id -un'
ssh -F /opt/ssh-access-lab/client.conf policy-learner 'id -un'
ssh -F /opt/ssh-access-lab/client.conf policy-blocked 'id -un'
ssh -F /opt/ssh-access-lab/client.conf policy-outsider 'id -un'
~~~

Cả bốn được chuẩn bị để baseline đạt bằng key. Nếu blocked/outsider đã fail trước thay đổi, chưa thể lấy fail sau đó làm bằng chứng group gate mới.

Giữ một session admin cũ cùng console. Phiên cũ chỉ hỗ trợ, không thay kiểm admin mới sau reload.

### 9.6. Backup và ghi nhận đích mới chưa có

Trên console server:

~~~bash
SSH_POLICY_FILE=/etc/ssh/sshd_config.d/10-lab-access-policy.conf
sudo test ! -e "$SSH_POLICY_FILE"
sudo test ! -L "$SSH_POLICY_FILE"
SSH_POLICY_BACKUP=$(sudo mktemp -d /var/tmp/ssh-policy-backup.XXXXXX)
printf '%s\n' "$SSH_POLICY_BACKUP"
sudo stat -c '%U:%G %a %F %n' -- "$SSH_POLICY_BACKUP"
~~~

Dừng nếu đích có, biến rỗng/lệnh lỗi hoặc backup không phải thư mục mới đúng prefix. Kỳ vọng root sở hữu mode 700.

Lưu reference file chính:

~~~bash
sudo cp -a -- /etc/ssh/sshd_config "$SSH_POLICY_BACKUP/sshd_config.before"
sudo cmp -- /etc/ssh/sshd_config "$SSH_POLICY_BACKUP/sshd_config.before"
~~~

File chính không sửa. Include có sẵn đã được ghi nhận/lưu theo fixture để phát hiện sửa cạnh tranh; không backup private host key vào đây.

Policy file chưa tồn tại, nên rollback là rút đúng file mới. Không để backup .conf trong Include directory.

### 9.7. Nội dung policy global

~~~bash
sudoedit "$SSH_POLICY_FILE"
~~~

Nhập:

~~~sshconfig
AllowGroups ssh-lab-admin ssh-lab-login
DenyGroups ssh-lab-suspended

PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
PermitRootLogin no
UsePAM yes
~~~

File không có Match. Policy chỉ áp khi cây nguồn fixture đã được xác nhận không cạnh tranh. UsePAM yes giữ account/session integration của baseline Ubuntu.

~~~bash
sudo chown root:root -- "$SSH_POLICY_FILE"
sudo chmod 644 -- "$SSH_POLICY_FILE"
sudo cat -- "$SSH_POLICY_FILE"
sudo cp -a -- "$SSH_POLICY_FILE" "$SSH_POLICY_BACKUP/policy-authored.conf"
sudo cmp -- "$SSH_POLICY_FILE" "$SSH_POLICY_BACKUP/policy-authored.conf"
~~~

File không chứa credential. Quyền 644 không áp cho private key/secret.

Nếu admin thật không khớp tên/nhóm mẫu, không ghi nguyên template. Chốt ma trận và xác minh quyền trước, không thêm đại mọi group để login được.

### 9.8. Validate trước apply

~~~bash
sudo /usr/sbin/sshd -t
SSH_POLICY_TEST_RC=$?
printf 'sshd_test_rc=%s\n' "$SSH_POLICY_TEST_RC"
~~~

Khác 0 thì dừng. Sửa nguồn hoặc rút file mới trước reload. Không restart để xem syntax có lỗi không.

Dùng binary/options/source đúng daemon thật, không một phiên bản khác. Bỏ một directive lỗi cũng cần đánh giá policy còn đúng không.

### 9.9. Readback effective từng ca

Chạy lại -T -C với admin, learner, blocked, outsider, root. Đọc đủ output trước khi lọc.

Expected:

~~~text
AllowGroups: ssh-lab-admin và ssh-lab-login
DenyGroups: ssh-lab-suspended
PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
PermitRootLogin no
UsePAM yes
~~~

Cùng auth fields không nghĩa mọi user được vào. Admin/learner đạt group gate, blocked bị deny, outsider thiếu allow; phải đối chiếu membership.

-T không in verdict cuối user chắc chắn login. Nếu output sai, chưa reload: tìm Include/thứ tự/Match/command-line/automation. Không thêm file 99 để thử may.

### 9.10. Reload đúng daemon, giữ console

Fixture đã xác nhận ssh.service hỗ trợ reload và không đổi listener:

~~~bash
sudo systemctl reload ssh.service
SSH_POLICY_RELOAD_RC=$?
printf 'reload_rc=%s\n' "$SSH_POLICY_RELOAD_RC"
systemctl status ssh.service --no-pager
sudo journalctl -b -u ssh.service --no-pager -n 60
~~~

Reload lỗi hoặc daemon khác baseline thì dùng console khôi phục.

Daemon-reload phục vụ unit systemd, không thay sshd đọc lại file ứng dụng. Nếu topology không hỗ trợ reload, cần quy trình apply đúng bản cài; không tự chuyển restart khi chưa hiểu tác động.

Reload/phiên cũ chưa chứng minh policy mới. Kiểm bằng kết nối mới.

### 9.11. Positive: admin và learner

Kiểm admin trước:

~~~bash
ssh -F /opt/ssh-access-lab/client.conf \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  policy-admin 'id -un'
SSH_POLICY_ADMIN_RC=$?
printf 'admin_rc=%s\n' "$SSH_POLICY_ADMIN_RC"
~~~

Admin mới fail thì giữ console/session cũ, điều tra hoặc hoàn nguyên. Không tiếp tục sửa nhiều lớp để cứu một policy chưa hiểu.

Khi admin đạt:

~~~bash
ssh -F /opt/ssh-access-lab/client.conf \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  policy-learner 'id -un'
SSH_POLICY_LEARNER_RC=$?
printf 'learner_rc=%s\n' "$SSH_POLICY_LEARNER_RC"
~~~

Kỳ vọng username đúng, command đạt. Quyền quản trị sau login kiểm riêng bằng thao tác được cấp; bài không sửa sudoers.

### 9.12. Negative: group gate

Thử đúng một lần account chuẩn bị:

~~~bash
ssh -F /opt/ssh-access-lab/client.conf \
  -o PreferredAuthentications=publickey \
  -o PasswordAuthentication=no \
  -o KbdInteractiveAuthentication=no \
  policy-blocked 'id -un'
SSH_POLICY_BLOCKED_RC=$?
printf 'blocked_rc=%s\n' "$SSH_POLICY_BLOCKED_RC"
~~~

Làm tương tự với policy-outsider. Expected không có command session thành công.

Client fail chưa chứng minh group gate: đối chiếu server log đúng user/source/time với membership và policy. Host-key failure/timeout không đạt mục tiêu negative này.

Không brute-force, thử password hoặc lặp nhiều lần gây khóa/rate limit. Đây là kiểm một quyết định policy với account/key baseline đã biết.

### 9.13. Method disabled phải có bằng chứng phía server

-T -C cho thấy PasswordAuthentication và KbdInteractiveAuthentication disabled. Có thể dùng probe hữu hạn không có secret, publickey tắt và BatchMode yes, để đọc methods offered trong debug theo bản cài.

Không lấy việc client tự tắt method hoặc không hỏi vì BatchMode làm bằng chứng server đã disable. Kết luận cần effective server config và negotiation phù hợp.

Không nhập password/OTP thật để tạo fail, không mở lại password chỉ để chứng minh nó từng hoạt động.

### 9.14. Root policy và giới hạn kiểm thử

Đọc -T -C root, xác nhận PermitRootLogin no. Không có credential root, nên thử bằng key sai không cô lập được lý do từ chối.

Ghi rõ “đã kiểm effective root policy; chưa làm login root end-to-end bằng credential hợp lệ”. Không tạo root key/password để mở rộng bài.

## 10. Match: phân tích thêm mà không mở ngoại lệ thật

### 10.1. Ma trận giao điểm

Với thiết kế key-only/key+MFA riêng, xét:

~~~text
Admin nhóm MFA từ nguồn quản trị
Admin nhóm MFA từ nguồn khác
User key-only từ nguồn quản trị
User đồng thời ở nhóm bị đình chỉ
Account không tồn tại
Root
~~~

Mỗi ca cần expected result. Không chỉ kiểm một user/source thuận lợi.

### 10.2. Candidate với -f cần là nguồn đã hiểu

Một bài riêng có thể cung cấp candidate đầy đủ để kiểm sshd -t -f và -T -f -C trước apply.

Fragment Match không tự là server config đầy đủ. Include tuyệt đối trong candidate có thể vẫn đọc nguồn active; -f không tự cô lập toàn bộ cây.

Lab chính không tạo candidate thứ hai/không apply MFA. Có thể làm ma trận trên giấy từ các fragment mục 6–8.

### 10.3. Localhost khác nguồn quản trị thật

Ssh localhost từ console có source/context khác client 10.97.0.20, có thể Match khác. Nó chưa chứng minh đường quản trị thật.

-T -C mô phỏng đọc policy; login mới từ client thật kiểm những lớp còn lại. Hai dữ liệu bổ sung nhau.



## 11. Hoàn nguyên và kiểm chứng sau thay đổi

### 11.1. Nếu policy mới làm admin thất bại

Giữ console/OOB và session admin cũ nếu còn. Lưu bằng chứng -t/-T -C, client debug đã che, server log và bản authored. Không thêm directive chữa cháy khi chưa biết nguyên nhân.

Trên console:

~~~bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T \
  -C user=sshlab-admin,addr=10.97.0.20,host=client.lab.test,laddr=10.97.0.10,lport=22
sudo cat -- /etc/ssh/sshd_config.d/10-lab-access-policy.conf
sudo journalctl -b -u ssh.service --no-pager -n 100
~~~

Đối chiếu user/group, allow/deny, key method, PAM/account state và source addr. Không mở mọi auth method chỉ từ một lỗi client.

### 11.2. Rút đúng policy file mới

Chỉ khi file vẫn khớp authored, không có chỉnh sửa cạnh tranh và biến backup trỏ đúng thư mục đã ghi:

~~~bash
sudo cmp -- /etc/ssh/sshd_config.d/10-lab-access-policy.conf \
  "$SSH_POLICY_BACKUP/policy-authored.conf"
sudo test ! -e "$SSH_POLICY_BACKUP/policy-after-trial.conf"
sudo test ! -L "$SSH_POLICY_BACKUP/policy-after-trial.conf"
sudo mv -- /etc/ssh/sshd_config.d/10-lab-access-policy.conf \
  "$SSH_POLICY_BACKUP/policy-after-trial.conf"
sudo /usr/sbin/sshd -t
~~~

Đọc kết quả từng lệnh, không tiếp tục apply nếu validate lỗi. Khi -t đạt:

~~~bash
sudo systemctl reload ssh.service
~~~

Đọc -T -C và kiểm admin **kết nối mới** về baseline. Nếu file đã đổi bởi người/công cụ khác, dừng; không đè dữ liệu lạ bằng backup cũ.

File ban đầu không tồn tại nên move đúng file mới đưa nguồn về trạng thái trước bài. Không xóa cả `/etc/ssh/sshd_config.d` hoặc sửa main config vì tiện hơn.

### 11.3. Backup main file không phải lệnh restore mặc định

Bài không sửa `/etc/ssh/sshd_config`, nên không chép bản main backup trở lại như một bước thường lệ. Bản đó phục vụ đối chiếu.

Nếu main hoặc Include khác bị thay cạnh tranh, giữ console và xử lý với chủ nguồn. Không dùng backup để xóa thay đổi mới chưa hiểu.

### 11.4. Kiểm baseline sau hoàn nguyên

Trên server:

~~~bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T \
  -C user=sshlab-admin,addr=10.97.0.20,host=client.lab.test,laddr=10.97.0.10,lport=22
systemctl status ssh.service --no-pager
~~~

Từ client đã xác minh:

~~~bash
ssh -F /opt/ssh-access-lab/client.conf policy-admin 'id -un'
~~~

Đối chiếu learner/blocked/outsider theo baseline nếu đó là tiêu chí buổi học. Không chỉ ghi “admin vào lại” khi các account khác vẫn khác baseline.

Không restart mọi dịch vụ sau khi reload đúng unit đã đạt. Không dùng daemon-reload thay sshd reload ứng dụng.

### 11.5. Tách các lớp bằng chứng

| Bằng chứng | Điều thể hiện | Giới hạn |
|---|---|---|
| Policy file rút khỏi Include | Nguồn trên đĩa trở lại tập trước | Chưa apply daemon |
| -t đạt | Parser/sanity của nguồn được kiểm | Chưa login |
| -T -C đúng | Policy effective của context đầu vào | Chưa kiểm key/PAM/session |
| Reload thành công | Thao tác apply theo daemon/unit | Chưa chứng minh behavior mọi user |
| Kết nối mới đúng ma trận | Hành vi của user/client/context đã thử | Không bao phủ mọi nguồn/backends |
| Session cũ còn sống | Phiên đó chưa đóng | Không chứng minh policy mới |

Một báo cáo nên gắn kết luận với đúng lớp. Không gọi -t là kiểm MFA end-to-end hoặc một session cũ là kiểm allow group mới.

## 12. Chẩn đoán theo triệu chứng

### 12.1. Bảng khoanh vùng

| Triệu chứng | Đọc trước | Khả năng cần phân biệt |
|---|---|---|
| -t lỗi | Dòng lỗi và Include liên quan | Typo, directive sai phiên bản, path/quyền |
| -T không có policy mới | Cây Include, source/binary thật | File không đọc, first value, context khác |
| Admin fail, learner đạt | Group/key/account/source của admin | Thiếu allow, bị deny, key khác hoặc context |
| Mọi user fail sau reload | Global policy/method/PAM | AllowGroups sai, key chưa sẵn, account policy |
| Blocked vẫn login | Identity data và deny effective | Cache/backend khác, policy không đọc |
| Outsider thất bại | Client và server stage | Group deny đúng hay lỗi key/network khác |
| Key accepted, session lỗi | PAM account/session/shell | Authentication chưa bảo đảm session |
| Vẫn hỏi password | KbdInteractive/PAM/Match | Một method khác vẫn có prompt |
| Key+MFA thất bại | AuthenticationMethods và PAM backend | Method tắt hoặc challenge chưa sẵn |
| Root fail | PermitRootLogin context | Có thể đúng mục tiêu |
| -T -C đúng, login sai | Client/key/PAM/source/listener | Effective config chưa end-to-end |
| Reload OK, behavior cũ | Kết nối mới và đúng unit | Session cũ, master reuse, service khác |
| User mới group chưa áp | id/getent/NSS/cache | Session cũ hoặc identity backend |
| MFA bị bypass | List AuthenticationMethods/Match | Nhánh alternative hoặc block sai |
| USER@HOST không match | Peer address và pattern | NAT/bastion, host criterion sai |
| File mất sau boot | Chủ nguồn/automation/cloud-init | Tác nhân khác quản lý cấu hình |

Một lỗi client chung chưa chỉ ra gate server. Luôn đối chiếu user/source/time với log và nguồn danh tính.

### 12.2. Ca A — blocked vẫn vào

Dữ kiện:

~~~text
sshlab-blocked có membership suspended theo inventory.
DenyGroups có trong file authored.
sshd -t đạt.
Kết nối mới vẫn login.
~~~

Kiểm effective -T -C của blocked; cây Include thật; id/getent trên server; user/source/timestamp trong log và daemon/listener thực tế.

Inventory có thể khác dữ liệu NSS hiện tại. File authored có thể chưa được đọc hoặc reload sai unit. Không thêm DenyUsers tùy ý trước khi biết group gate đang thất bại ở nguồn nào.

### 12.3. Ca B — admin mất sau key-only

Nếu key baseline đúng và -T -C cho publickey, vẫn có thể client không gửi key expected, alias/IdentityFile sai, authorized key source khác, admin bị group gate, source context khác hoặc PAM/account từ chối.

Dùng client debug và server log có giới hạn, đối chiếu key fingerprint và account metadata không chứa secret. Giữ console để rút đúng policy nếu cần.

Không đổi AuthenticationMethods thành any hoặc bật password như phản xạ. Những thay đổi đó có thể làm lỏng chính sách và che nguyên nhân thật.

### 12.4. Ca C — password vẫn xuất hiện

Một prompt giống password có thể từ keyboard-interactive/PAM. Đọc effective methods của user/source, chuỗi bắt buộc và PAM stack được quản lý.

Nếu key-only, sửa đúng method/context rồi kiểm lại. Nếu key+MFA, cần chứng minh challenge đúng policy; không tắt cả PAM để biến test thành key-only ngoài ý muốn.

### 12.5. Ca D — outsider bị từ chối đúng

Khi host identity, kết nối, user/source và server log đều phù hợp, group gate deny có thể là kết quả expected.

Không thêm outsider vào nhóm chỉ để mọi ô bảng đều success. Negative test đạt khi bị từ chối đúng lớp và đúng nguyên nhân, không chỉ có exit code khác 0.

### 12.6. Ca E — MFA bị bypass ở giao điểm

Đọc -T -C cho mọi giao điểm user/group/source, Include order và các list AuthenticationMethods. Một dấu cách có thể tạo nhánh OR; Match trước có thể lấy directive khác expected; context có thể không thỏa.

Sửa tại nguồn được sở hữu và kiểm cả positive/negative sau validate. Không tạo emergency bypass ngoài quy trình để giải một test MFA thất bại.

## 13. Vòng đời account và quyền SSH

### 13.1. Cấp quyền phải có owner

Ghi tối thiểu:

~~~text
Owner:
Mục đích account:
Nhóm SSH:
Phương thức được yêu cầu:
Nguồn key/certificate:
Nguồn client:
Thời hạn/review:
Đường khôi phục:
~~~

AllowGroups là gate kỹ thuật, không thay quy trình cấp quyền, inventory hoặc review thành viên.

### 13.2. Rút quyền có thể cần nhiều nguồn

Rút user khỏi nhóm SSH, thu hồi key/certificate, đổi account state, xử lý session/token đã mở và ghi audit là các tác vụ riêng theo mục tiêu.

Xóa một authorized_keys có thể chưa đủ nếu credential còn được cấp qua AuthorizedKeysCommand, CA hoặc identity backend khác. Phải nhận diện nguồn thật.

Bài không thay account/credential. Nó yêu cầu người học phân biệt một policy login mới với việc thu hồi toàn bộ quyền đang tồn tại.

### 13.3. Emergency access là một thiết kế có quản lý

Root policy cần gắn với console/OOB, admin+sudos, audit và quy trình break-glass nếu tổ chức có.

Không tự tạo một account bypass MFA để “đề phòng”. Account phục hồi thực sự cần owner, credential bảo vệ, quy trình dùng/review và test riêng. Một Match block bí mật không phải phương án khôi phục đáng tin.

### 13.4. Password lock không chặn mọi đường

Khóa password không tự thu hồi key/certificate hoặc đóng phiên. Account expiry, group gate và credential revocation có semantics khác.

Chọn cơ chế theo mục tiêu và kiểm đúng phương thức. Không lock/unlock user thật trong buổi thực hành này.

## 14. Bài tập tự kiểm tra

Làm trước khi mở hướng dẫn trả lời ở mục 15.

### Bài 1. Deny và allow

User thuộc một allow group và một deny group. Expected là gì? Vì sao thêm tên vào AllowUsers chưa chắc làm user vào được?

### Bài 2. Hai allow gate

AllowUsers chỉ chứa opsadmin, AllowGroups chứa ssh-login. User khác thuộc group có vào không? Opsadmin không thuộc group thì sao?

### Bài 3. USER@HOST

AllowUsers app@10.97.0.0/24 dùng địa chỉ nào? NAT/bastion làm thay đổi dữ kiện match ra sao?

### Bài 4. Key đúng nhưng account fail

Key đúng nhưng PAM/account hết hạn. Có được kết luận server không nhận key không? Cần xem giai đoạn nào?

### Bài 5. Prompt password

PasswordAuthentication no nhưng KbdInteractiveAuthentication yes, UsePAM yes. Có thể vẫn hỏi password không? Dữ liệu nào phân biệt với MFA?

### Bài 6. Chuỗi phương thức

Giải thích:

~~~sshconfig
AuthenticationMethods publickey,password publickey,keyboard-interactive:pam
~~~

Dấu phẩy và dấu cách có ý nghĩa gì?

### Bài 7. Key-only

Viết fragment key-only. Vì sao không mặc định tắt UsePAM? Fragment đã chứng minh user có key hợp lệ chưa?

### Bài 8. Hai public key

Chuỗi publickey,publickey yêu cầu gì? Vì sao chưa tự là bằng chứng hai factor độc lập?

### Bài 9. Match giao điểm

User vừa thuộc nhóm MFA vừa có Match User key-only ở phía sau. Có thể đoán block sau thắng không? Cần kiểm thế nào?

### Bài 10. Include order

File 99-policy.conf không đổi effective value. Nêu ba nguyên nhân có thể có, không giả định tên lớn luôn ưu tiên.

### Bài 11. Test config

Phân biệt -t, -T và -T -C. Lệnh nào thực hiện user authentication/PAM/session end-to-end?

### Bài 12. Phiên cũ

Reload xong session cũ vẫn sống. Có mâu thuẫn với chính sách login mới không? Cần kiểm gì?

### Bài 13. Root

No và prohibit-password khác nhau thế nào? Vì sao cần đường quản trị thay thế trước khi tắt root SSH?

### Bài 14. NSS

Group từ LDAP/SSSD không được thể hiện đầy đủ trong /etc/group. Cần dữ liệu nào? Có nên tạo user/group local trùng tên để chữa không?

### Bài 15. Negative sai lớp

Outsider thất bại nhưng client báo host key mismatch. Có được tính là group deny test đạt không? Điều kiện thử lại là gì?

### Bài 16. Rollback

Admin mới không vào sau policy file mới. Vì sao không bật password ngay? Mô tả các bước khôi phục đúng phạm vi.

### Bài 17. Nguồn key

Xóa authorized_keys nhưng certificate từ CA vẫn login. Nguồn nào cần kiểm? Vì sao một file không đại diện mọi credential?

### Bài 18. Báo cáo giới hạn

Lập ma trận admin/learner/blocked/outsider/root, method và source. Kể cả lab đạt, nêu ba điều chưa được chứng minh.

## 15. Hướng dẫn trả lời — phần tự đối chiếu riêng

### Đáp án bài 1

Deny group làm user bị từ chối theo gate tương ứng. Allow group không xóa deny, và AllowUsers không cứu một user vẫn bị gate khác chặn.

Cần điều chỉnh policy/membership đúng nguồn theo mục tiêu, không thêm user vào nhiều allow lists để thử.

### Đáp án bài 2

Hai allow gate cùng áp phải cùng thỏa. User chỉ thuộc group nhưng không khớp AllowUsers bị từ chối; opsadmin thiếu allow group cũng bị từ chối.

Các account/authentication gate khác còn tồn tại. Không gọi đây là OR giữa user và group.

### Đáp án bài 3

Địa chỉ peer/source server thấy. NAT/bastion có thể làm nó khác IP gốc của laptop.

Dùng log và context addr đúng, không gán addr là IP server hoặc tin địa chỉ client tự báo qua một biến.

### Đáp án bài 4

Không. Authentication key có thể đã đạt nhưng account/session bị từ chối sau đó. Đọc server stage/log, account expiry và PAM policy.

Không xóa key hoặc nới allow gate chỉ từ thông báo client chung.

### Đáp án bài 5

Có thể vì keyboard-interactive/PAM cung cấp prompt password. Cần effective config của user/source, AuthenticationMethods và PAM backend/challenge thật để phân biệt.

UsePAM không là một nút MFA đơn giản. Đừng tắt nó nếu account/session/MFA đang cần.

### Đáp án bài 6

Dấu phẩy trong một list yêu cầu chuỗi AND theo thứ tự: key rồi password, hoặc key rồi keyboard-interactive:pam. Dấu cách tách hai nhánh OR.

Method phải bật và backend sẵn. Bật nhiều dòng yes mà không định chuỗi chưa tự buộc nhiều bước.

### Đáp án bài 7

~~~sshconfig
PubkeyAuthentication yes
AuthenticationMethods publickey
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitEmptyPasswords no
~~~

PAM vẫn có thể cần cho account/session trên Ubuntu. Fragment chỉ yêu cầu policy; phải chuẩn bị key/client và kiểm login mới để chứng minh end-to-end.

### Đáp án bài 8

OpenSSH yêu cầu các public keys khác nhau khi method lặp như vậy. Nhưng chúng có thể cùng lưu trên một thiết bị hoặc cùng quy trình yếu, nên chưa chứng minh factor độc lập.

Cần xem issuance, owner, nơi lưu và bảo vệ credential theo yêu cầu tổ chức.

### Đáp án bài 9

Không đoán block sau hoặc block cụ thể hơn luôn thắng. Dùng -T -C với user/source/local context thật, đọc Include order và mọi Match khớp.

Test cả giao điểm và các ca ngoài nhóm/source. Chỉ một positive case không chứng minh exception đúng.

### Đáp án bài 10

Có thể file không được Include, directive trước được lấy đầu tiên, Match/context khác, daemon dùng -f/command-line khác hoặc automation tạo lại.

Một số list có semantics riêng theo phiên bản. Đọc effective bằng đúng binary/source thay vì đổi số tên file liên tục.

### Đáp án bài 11

-t kiểm syntax/sanity; -T in effective cấu hình; -T -C áp connection context cho Match khi in.

Không lệnh nào làm login/key possession/PAM/MFA/session end-to-end. Cần kết nối mới với fixture hợp lệ và server log.

### Đáp án bài 12

Không mâu thuẫn. Phiên đã xác thực thường không tự làm lại login khi policy đổi. Cần admin/learner positive và negative cases bằng kết nối mới.

Không kill session khác để chứng minh reload; giữ console và phân biệt nguồn/runtime/test.

### Đáp án bài 13

No chặn root SSH; prohibit-password chặn password/keyboard-interactive của root nhưng có thể còn method khác theo gate liên quan.

Cần admin/console/OOB đã kiểm trước để tránh khóa quản trị. Không tạo credential root chỉ để làm test bài này.

### Đáp án bài 14

Đọc id user/getent theo NSS thực server dùng và xem backend/cache. /etc/group không là toàn bộ dữ liệu ở môi trường dùng nguồn ngoài.

Không tạo local identity trùng để đi vòng; có thể làm lệch ownership và nguồn quyền. Xử lý theo chủ identity backend.

### Đáp án bài 15

Chưa đạt vì fail ở host verification trước gate account server. Thử lại với host key đã pin đúng, endpoint/source đúng và user/key baseline, rồi đọc log denial.

Không tắt strict host checking để hoàn thành test group.

### Đáp án bài 16

Bật password có thể tạo bypass và che nguyên nhân. Giữ console/session cũ; đọc -t/-T -C, membership, client key/source và log.

So file authored để loại chỉnh sửa cạnh tranh; rút đúng policy file mới, validate, reload và kiểm admin mới về baseline. Không restore main config chưa sửa hoặc xóa Include khác.

### Đáp án bài 17

Kiểm TrustedUserCAKeys, AuthorizedPrincipalsFile/Command, AuthorizedKeysCommand, certificate policy/validity và Match.

Một file authorized_keys chỉ là một nguồn có thể có. Thu hồi cần xử lý nguồn phát/CA/policy đúng, không chỉ xóa file rồi tuyên bố mọi key đã vô hiệu.

### Đáp án bài 18

Ma trận cần user/group, peer source, methods required/offered, expected result, effective context, client stage và server log.

Lab có thể kiểm admin/learner key positive, blocked/outsider group negative, root effective no và password/kbd-interactive disabled. Nó chưa chứng minh MFA/PAM deployment thật, sudo, session đã mở, key/cert revocation, command/forwarding restrictions hoặc mọi identity backend.

## 16. Mẫu báo cáo chính sách SSH

~~~text
Mục tiêu:
  Server/listener:
  User/role/group:
  Nguồn client:
  Method/chuỗi yêu cầu:
  Root policy:
  Console và đường khôi phục:

Nguồn:
  Main và Include tree:
  Policy file:
  Binary/unit/command-line:
  Automation/identity backend:
  Owner:

Baseline:
  -t:
  -T:
  -T -C theo ca:
  Account/group/NSS:
  Login mới từng user:
  Host trust/client config:

Thay đổi:
  Đích ban đầu có/chưa có:
  Backup:
  Authored copy:
  Quyền/chủ sở hữu:
  Validate:
  Reload đúng unit:
  Không sửa account/PAM/sudoers/key source:

Kiểm chứng:
  Effective fields:
  Admin positive:
  Learner positive:
  Blocked negative:
  Outsider negative:
  Root effective và giới hạn:
  Password/kbd-interactive evidence:
  User/source/time trong server log:
  Session mới/cũ:
  Sai khác:

Trạng thái cuối:
  Giữ/rút file policy:
  Source và effective baseline:
  Reload:
  Admin kết nối mới:
  Backup còn giữ:
  Boot persistence đã/chưa thử:
  Giới hạn:
~~~

Một chính sách SSH cần trả lời ai được vào, bằng chứng nào bắt buộc, trong context nào và cách phục hồi nếu policy sai. Đọc cấu hình và kiểm kết nối mới theo ma trận giúp quyết định truy cập có thể giải thích được.

