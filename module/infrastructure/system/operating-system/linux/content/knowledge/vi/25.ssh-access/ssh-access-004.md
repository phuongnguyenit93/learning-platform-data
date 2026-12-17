# Cấu hình SSH client, alias và nhiều danh tính

Khi quản trị nhiều máy Linux, một lệnh SSH dài dễ dẫn đến chọn nhầm user, cổng hoặc khóa. Tệp cấu hình client giúp gói các lựa chọn ấy vào một alias có ý nghĩa, nhưng chỉ đáng tin khi bạn hiểu quy tắc hợp nhất và kiểm tra cấu hình hiệu lực.

Bài này thuộc chương **Truy cập SSH** của module **OPERATING_SYSTEM_LINUX**, lấy Ubuntu làm môi trường thực hành. Mục tiêu là tạo cấu hình client theo từng đích, quản lý nhiều danh tính xác thực, kiểm tra bằng ssh -G và kết nối mới, đồng thời giữ việc xác minh danh tính server.

## 1. Alias, tài khoản và danh tính không phải một thứ

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Alias ở client | Tên gọi để chọn một khối cấu hình | lab-dev |
| HostName | Địa chỉ hoặc tên đích thực sự | 192.0.2.20 |
| User | Tài khoản đăng nhập trên server | devops |
| Port | Cổng SSH ở endpoint đích | 22 |
| IdentityFile | Tệp danh tính dùng cho xác thực public key | ~/.ssh/id_ed25519_lab_dev |
| Host key | Danh tính của server mà client cần kiểm tra | Fingerprint đã đối chiếu qua console |
| Quyền trên server | Tác vụ được tài khoản/key cho phép | Do chính sách server quyết định |

Tên alias lab-dev không tự tạo một user tên lab-dev ở server. Đặt User auditor không làm tài khoản ấy chỉ có quyền đọc. Chọn một private key không tự cấp quyền nếu public key hoặc chứng thư tương ứng chưa được phía server chấp nhận.

Một máy chủ có thể được truy cập bằng nhiều tài khoản và nhiều danh tính. Ngược lại, một khóa có thể được cấp cho nhiều đích theo chính sách tổ chức. Cấu hình client cần biểu diễn đúng các mối quan hệ đã được cấp, không dùng tên tệp khóa để suy ra quyền.

### 1.1. Khóa người dùng và khóa máy chủ

Hai lần kiểm tra khác nhau trong cùng một kết nối:

- Client kiểm tra **host key của server**, nhằm biết đang nói chuyện với đúng máy dự kiến.
- Server kiểm tra **danh tính người dùng**, chẳng hạn chữ ký bằng khóa được cấp cho tài khoản.

IdentityFile liên quan việc thứ hai. Nó không thay thế known_hosts và không chữa một cảnh báo host key đổi. Không tắt StrictHostKeyChecking chỉ vì đang tập dùng nhiều khóa.

Tên khóa có phần “work”, “personal” hoặc “admin” chỉ là nhãn quản trị của bạn. Muốn xác nhận khóa nào đã dùng, đối chiếu fingerprint và log xác thực, không chỉ đọc đường dẫn mà bạn dự định cấu hình.

## 2. Môi trường và dữ kiện lab

### 2.1. Hai vai trò trên cùng server

| Alias | HostName | User | Port | Danh tính đã được cấp |
| --- | --- | --- | --- | --- |
| lab-dev | 192.0.2.20 | devops | 22 | ~/.ssh/id_ed25519_lab_dev |
| lab-audit | 192.0.2.20 | auditor | 22 | ~/.ssh/id_ed25519_lab_audit |

Lab giả định:

- Ubuntu client có OpenSSH client.
- Server và đường mạng đã hoạt động.
- Hai tài khoản từ xa đã được chuẩn bị.
- Public key tương ứng đã được đăng ký đúng tài khoản theo chính sách lab.
- Private key do người dùng client sở hữu, có passphrase nếu chính sách yêu cầu.
- Ca chính dùng public key; không cần bật đăng nhập root hoặc thay chính sách xác thực server.
- Host key của server đã được cung cấp qua console hoặc kênh tin cậy.

Địa chỉ 192.0.2.20 là dữ liệu tài liệu. Thay bằng server lab thật được phép truy cập; không có máy SSH được cung cấp sẵn tại địa chỉ đó. Bài không có đầu ra đã chạy thành công.

Bài tập trung cấu hình client, không tạo khóa mới, sao chép private key lên server hoặc chỉnh authorized_keys. Nếu điều kiện cấp quyền chưa có, vẫn có thể đọc cấu hình bằng -G nhưng chưa thể đánh dấu đăng nhập thành công.

### 2.2. Xác định đang dùng SSH của môi trường nào

Trên Ubuntu:

~~~bash
command -v ssh
ssh -V
~~~

Nếu chưa có client và được phép cài:

~~~bash
sudo apt update
sudo apt install openssh-client
~~~

Không cần cài openssh-server trên máy chỉ thực hiện kết nối đi. Client và server là hai vai trò riêng.

Nếu chạy ssh từ Windows PowerShell, WSL, Git Bash hoặc một IDE, các chương trình có thể có bản OpenSSH, thư mục người dùng và agent khác nhau. Kiểm tra chương trình thực tế trước khi sửa config ở một nơi rồi chờ mọi công cụ đọc cùng tệp.

Trong Ubuntu/WSL, ~/.ssh là thư mục của user Linux tương ứng. Không mặc định nó là cùng cấu hình, cùng quyền và cùng agent với một client chạy trong môi trường khác.

## 3. Nơi đặt cấu hình và thứ tự ưu tiên

### 3.1. Client config khác server config

| Đường dẫn trên Ubuntu | Mục đích |
| --- | --- |
| ~/.ssh/config | Cấu hình client cho user đang chạy ssh |
| /etc/ssh/ssh_config | Mặc định client toàn hệ thống |
| /etc/ssh/sshd_config | Cấu hình daemon server, không phải alias của client |
| ~/.ssh/known_hosts | Dữ liệu tin cậy về host key |
| ~/.ssh/authorized_keys trên server | Một nguồn cấp quyền public key cho tài khoản, theo cấu hình server |

Đừng sửa sshd_config để tạo một alias chỉ dùng ở laptop quản trị. Đừng đặt private key vào config; tệp cấu hình chỉ tham chiếu đường đến danh tính hoặc agent.

Thông thường không cần sudo khi chạy SSH client của bạn. Sudo ssh có thể dùng ngữ cảnh user, tệp cấu hình, known_hosts và agent khác, dẫn đến kết quả không giống lệnh vừa thử.

### 3.2. “Giá trị đầu tiên” cho phần lớn khóa

OpenSSH đọc tùy chọn dòng lệnh, cấu hình user rồi cấu hình toàn hệ thống. Với phần lớn directive, giá trị đã có đầu tiên được dùng. Vì vậy, phần đặc thù thường đặt trước phần mặc định rộng. Xem [thứ tự cấu hình SSH client](https://manpages.ubuntu.com/manpages/noble/man5/ssh_config.5.html).

Ví dụ:

~~~sshconfig
Host lab-dev
    User devops

Host lab-*
    User fallback
    ConnectTimeout 10
~~~

Với lab-dev, User đã có là devops; phần lab-* còn có thể cung cấp ConnectTimeout chưa được đặt. Đây không phải mô hình “khối cuối ghi đè toàn bộ khối trước”.

Nếu đặt User fallback trong Host * ở đầu tệp, một khối cụ thể phía sau có thể không đổi được User như bạn mong đợi. Đọc cấu hình hiệu lực bằng -G thay vì đoán từ vị trí cuối tệp.

Một số directive có hành vi cộng dồn, đặc biệt IdentityFile. Không áp dụng quy tắc scalar đầu tiên cho mọi loại danh sách.

### 3.3. Host khớp tên bạn đưa cho client

Trong ca đơn giản không bật canonicalization:

~~~sshconfig
Host lab-dev
    HostName 192.0.2.20
~~~

Lệnh ssh lab-dev chọn khối này rồi dùng HostName làm đích. Lệnh ssh 192.0.2.20 không tự chọn khối lab-dev chỉ vì hai giá trị cuối cùng trùng địa chỉ.

Alias không tạo bản ghi DNS hoặc mục /etc/hosts. Bình thường ping lab-dev hay một ứng dụng web không biết alias của SSH. Các công cụ dùng OpenSSH có thể đọc cấu hình client, nhưng cần xác nhận chúng dùng đúng chương trình và đúng ngữ cảnh user.

CanonicalizeHostname, Match và các cơ chế nâng cao có thể thêm lượt xử lý. Lab chính không bật chúng để giữ việc khớp tên rõ ràng.

### 3.4. Wildcard và loại trừ

Ví dụ một khối áp dụng cho nhóm, trừ một alias:

~~~sshconfig
Host lab-* !lab-sensitive
    ConnectTimeout 10
~~~

Mẫu phủ định không phải một khối chọn đích độc lập. Nó được dùng cùng mẫu dương phù hợp. Kiểm tra cả alias thuộc nhóm và alias được loại trừ bằng -G để chứng minh phạm vi.

Đừng đặt một khóa đặc quyền hoặc ForwardAgent yes trong Host * chỉ vì một đích cần nó. Mặc định rộng nên chứa những giá trị thực sự an toàn và phù hợp cho mọi đích trong phạm vi ấy.

## 4. Tạo cấu hình thử riêng trước khi nhập vào cấu hình đang dùng

### 4.1. Giữ nguyên cấu hình hiện hữu trong giai đoạn thử

Lab dùng tệp ~/.ssh/config-lab. Nếu tên đó đã tồn tại, chọn một tên mới hoặc sao lưu/đọc tệp trước; không ghi đè cấu hình của công việc khác.

Chuẩn bị thư mục của chính user:

~~~bash
install -d -m 0700 "$HOME/.ssh"
~~~

Mở tệp thử bằng editor, chẳng hạn:

~~~bash
nano ~/.ssh/config-lab
~~~

Không dùng sudo để editor tạo tệp thuộc root trong thư mục user. Khi thư mục đã có cấu hình, key hoặc agent socket, không chmod/chown đệ quy toàn bộ để “sửa quyền”.

### 4.2. Cấu hình cho hai alias

~~~sshconfig
Host lab-dev
    HostName 192.0.2.20
    User devops
    Port 22
    IdentityFile ~/.ssh/id_ed25519_lab_dev

Host lab-audit
    HostName 192.0.2.20
    User auditor
    Port 22
    IdentityFile ~/.ssh/id_ed25519_lab_audit

Host lab-*
    IdentitiesOnly yes
    PreferredAuthentications publickey
    ForwardAgent no
    ConnectTimeout 10
    ServerAliveInterval 30
    ServerAliveCountMax 3
~~~

Thay dữ kiện bằng môi trường thật. Mẫu dùng một key cụ thể cho mỗi alias, sau đó chia sẻ một số chính sách cho nhóm lab.

PreferredAuthentications publickey ở đây làm phép thử tập trung vào phương thức public key. Nếu server lab yêu cầu MFA có thêm một bước khác, mẫu phải phù hợp yêu cầu đó; không nới chính sách server để làm đúng một ca vốn được giả định key-only.

ForwardAgent no không vô hiệu hóa agent trên client; nó không đưa quyền dùng agent sang phiên từ xa. ConnectTimeout và ServerAlive phục vụ các giai đoạn khác nhau, không phải thời hạn hết phiên shell hay cam kết mọi lỗi sẽ được phát hiện đúng một số giây tuyệt đối.

Sau lưu:

~~~bash
chmod 0600 ~/.ssh/config-lab
ls -ld ~/.ssh
ls -l ~/.ssh/config-lab
~~~

Kiểm tra quyền của đúng key đã được cấp. Trên Ubuntu, private key và config nên được giới hạn cho user; ví dụ chỉ đổi những tệp cụ thể nếu bạn sở hữu và chính sách yêu cầu:

~~~bash
chmod 0600 ~/.ssh/id_ed25519_lab_dev
chmod 0600 ~/.ssh/id_ed25519_lab_audit
~~~

Không chạy các lệnh nếu key chưa tồn tại rồi tự tạo một tệp rỗng để hết lỗi. Public key .pub không có cùng tính bí mật với private key, nhưng vẫn cần quản lý nguồn và tính toàn vẹn.

### 4.3. Không phải shell script

Trong ssh_config, dùng các directive theo cú pháp OpenSSH. Không đặt export, lệnh gán Bash hoặc lệnh ssh-add như các dòng thực thi.

Dấu ~ và một số token được hỗ trợ theo từng khóa; không giả định mọi biểu thức shell, biến hoặc command substitution đều được mở rộng giống Bash. Nếu đường dẫn có khoảng trắng, dùng cú pháp trích dẫn được OpenSSH hỗ trợ và kiểm tra -G.

Tệp client có thể chứa các directive gọi helper như ProxyCommand hoặc Match exec. Chỉ dùng cấu hình mà bạn tin cậy và hiểu. Việc đọc một tệp config lạ không nên được coi như đọc một tài liệu văn bản vô hại.

### 4.4. Đọc cấu hình hiệu lực bằng ssh -G

~~~bash
ssh -F ~/.ssh/config-lab -G lab-dev
ssh -F ~/.ssh/config-lab -G lab-audit
~~~

Để tập trung trường liên quan:

~~~bash
ssh -F ~/.ssh/config-lab -G lab-dev |
    grep -E '^(hostname|user|port|identityfile|identitiesonly|preferredauthentications|forwardagent|proxyjump|controlpath) '
~~~

Lặp cho lab-audit. -G in cấu hình sau xử lý Host/Match rồi thoát, không tạo phiên SSH đến server. Tuy nhiên helper trong cấu hình tin cậy vẫn cần được xét nếu có; mẫu lab không dùng chúng. Xem [ssh và các tùy chọn -F, -G](https://man.openbsd.org/ssh).

Với -F trỏ tệp cấu hình riêng, client không đọc cấu hình toàn hệ thống theo cơ chế thông thường; đây là một khác biệt cần nhớ khi so tệp thử với lệnh mặc định của môi trường. Tệp được chọn vẫn có thể Include các nguồn khác nếu bạn thêm chúng.

-G không kiểm chứng key mở được, server tin key, host key đúng, route tồn tại hay tài khoản được phép đăng nhập. Nó là bước đọc **ý định đã hợp nhất**, cần tiếp theo bằng kết nối thật.

## 5. Nhiều danh tính và ssh-agent

### 5.1. IdentityFile không luôn là khóa duy nhất được thử

Nếu chỉ khai báo:

~~~sshconfig
Host lab-dev
    IdentityFile ~/.ssh/id_ed25519_lab_dev
~~~

client còn có thể thấy danh tính từ agent hoặc từ những IdentityFile khác cùng áp dụng. Việc bạn đã chỉ một tệp không bảo đảm nó là danh tính duy nhất trong toàn quá trình.

Đó là lý do mẫu lab dùng IdentitiesOnly yes. Khóa này giới hạn việc chọn danh tính theo những gì đã cấu hình thay vì thử các danh tính agent cung cấp thêm ngoài danh sách. Nhưng nếu danh sách cấu hình có ba IdentityFile, giới hạn vẫn có thể gồm cả ba. Tham khảo [IdentitiesOnly, IdentityFile và IdentityAgent](https://man.openbsd.org/ssh_config).

Ví dụ độc lập:

~~~sshconfig
Host lab-dev
    IdentityFile ~/.ssh/id_ed25519_lab_dev
    IdentitiesOnly yes

Host lab-*
    IdentityFile ~/.ssh/id_ed25519_shared
~~~

Với lab-dev, cả hai dòng IdentityFile đều có thể đóng góp vào danh sách. Không đọc mẫu này theo quy tắc “khối cụ thể đầu tiên đã thắng nên key shared biến mất”.

Nếu mục tiêu là một key cho alias, tránh IdentityFile toàn cục hoặc nhóm rộng áp lên alias đó. Đọc **mọi** dòng identityfile trong -G. Không chỉ lấy dòng đầu rồi bỏ qua các dòng tiếp.

### 5.2. Vì sao “Too many authentication failures” có thể xảy ra?

Agent có thể giữ nhiều key từ các công việc khác. Nếu client thử nhiều danh tính không phù hợp trước key cần dùng, server có thể ngắt kết nối theo giới hạn số lần xác thực.

Điều đó không tự có nghĩa người dùng gõ sai mật khẩu nhiều lần. Trình tự cần kiểm tra là:

1. User và endpoint có đúng không.
2. Agent đang cung cấp những fingerprint nào.
3. Cấu hình hiệu lực có những IdentityFile nào.
4. Client đã đề nghị danh tính nào trong log debug.
5. Server chấp nhận hay từ chối ở bước nào.

Giải pháp thường là chọn đúng danh tính theo đích và giữ IdentitiesOnly phù hợp. Không tăng MaxAuthTries ở server hoặc xóa mọi key khỏi agent như phản ứng đầu tiên.

### 5.3. Quan sát agent mà không làm thay đổi nó

Trên Ubuntu client:

~~~bash
ssh-add -l
~~~

Lệnh liệt kê fingerprint các danh tính trong agent mà client truy cập được. Nếu báo không có danh tính, đó khác với không kết nối được agent. Nếu dùng một agent của desktop hoặc key manager, hiểu bên sở hữu trước khi tạo thêm agent mới.

Có thể xem biến liên quan mà không đọc key:

~~~bash
printf '%s\n' "$SSH_AUTH_SOCK"
~~~

Đường socket là một dữ kiện, không phải nội dung private key. Đừng đưa output nhạy cảm không cần thiết vào báo cáo công khai; chỉ ghi loại trạng thái và fingerprint cần đối chiếu.

IdentityAgent có thể chọn agent khác với SSH_AUTH_SOCK. Vì thế đọc biến môi trường chưa đủ nếu cấu hình hiệu lực đã chỉ agent riêng.

### 5.4. Thêm một key có thời hạn khi lab cần

Nếu agent hiện tại đã được chuẩn bị và bạn được phép thêm danh tính của lab:

~~~bash
ssh-add -t 1h ~/.ssh/id_ed25519_lab_dev
ssh-add -l
~~~

Nhập passphrase ở prompt. Thời hạn giúp giới hạn thời gian danh tính được giữ trong agent theo cơ chế công cụ; nó không thu hồi public key khỏi server.

Đọc fingerprint public key để đối chiếu:

~~~bash
ssh-keygen -lf ~/.ssh/id_ed25519_lab_dev.pub -E sha256
~~~

Tệp .pub và private key tương ứng phải đúng cặp được cấp. Không in private key. Đường dẫn giống nhau về phần tên chưa thay cho việc kiểm tra định danh khi dữ liệu đã từng được thay.

Khi kết thúc một phép thêm mới của lab, nếu cần bỏ đúng danh tính ấy khỏi agent:

~~~bash
ssh-add -d ~/.ssh/id_ed25519_lab_dev.pub
ssh-add -l
~~~

Chỉ bỏ key mà bạn đã thêm cho ca này và không còn cần giữ. Không dùng ssh-add -D để hoàn tác một key vì nó xóa mọi danh tính khỏi agent, có thể ảnh hưởng công việc khác. Xem [ssh-add](https://man.openbsd.org/ssh-add).

Agent không phải nơi lưu cấu hình alias. Một key có trong agent chưa tự gán User, HostName hoặc quyền từ xa. Cấu hình và quyền ở server vẫn cần đúng.

### 5.5. IdentitiesOnly khác IdentityAgent none

| Lựa chọn | Tác dụng cần hiểu |
| --- | --- |
| IdentityFile đúng key | Nêu danh tính được dùng cho đích |
| IdentitiesOnly yes | Không thử mọi danh tính bổ sung agent/provider đưa ra ngoài danh sách cấu hình |
| IdentityAgent none | Không dùng authentication agent cho kết nối đó |
| ForwardAgent no | Không đưa khả năng truy cập agent vào phiên từ xa |
| AddKeysToAgent | Chính sách tự thêm key đã dùng vào agent, nếu có |

IdentitiesOnly yes vẫn có thể dùng agent để ký bằng đúng key đã chọn. Nó không buộc mọi thao tác ký phải đọc private key trên đĩa.

Nếu đang chẩn đoán một key có private key hợp lệ trên đĩa và muốn thử không qua agent, có thể dùng một lần:

~~~bash
ssh -F ~/.ssh/config-lab -o IdentityAgent=none lab-dev
~~~

Đây không phù hợp với một danh tính chỉ có trong agent hoặc thiết bị/provider cần cơ chế riêng. Đừng đặt none cho mọi alias rồi kết luận các key không có tệp private cục bộ đều hỏng.

Lab chính không bật AddKeysToAgent hoặc ForwardAgent tự động. Nếu môi trường đã quản lý agent theo cách khác, đọc chính sách ấy thay vì khởi động một agent mới trong mỗi terminal.

### 5.6. Passphrase của key khác mật khẩu tài khoản

Prompt hỏi passphrase cho một tệp private key là thao tác mở khóa key cục bộ. Prompt mật khẩu cho user@host thuộc một phương thức xác thực khác. Chúng có thể xuất hiện trong các cấu hình khác nhau, nhưng không được coi là cùng một bí mật.

Không bỏ passphrase hoặc thêm mật khẩu vào config để rút ngắn lệnh. Nếu muốn tiện sử dụng key có bảo vệ, dùng agent đã được quản lý phù hợp và kiểm tra thời gian/điều kiện sử dụng của nó. Agent giữ khả năng ký, không biến việc cấp quyền ở server thành không cần thiết.

## 6. Kết nối thật và chứng minh danh tính đã dùng

### 6.1. Host key vẫn cần được xác minh

Khi lần đầu đến server, đối chiếu host key với fingerprint đã lấy qua console/kênh tin cậy. Chỉ chấp nhận sau khi đúng loại khóa và fingerprint. Nếu cảnh báo khóa thay đổi, dừng để xác định sai endpoint, máy dựng lại hay một nguyên nhân khác.

Hai alias lab-dev và lab-audit cùng trỏ đến cùng HostName/port không mặc nhiên tạo hai máy chủ có host key khác nhau. Quyền của người dùng có thể khác, còn danh tính server vẫn là một đối tượng cần kiểm tra nhất quán.

HostKeyAlias là một tùy chọn riêng để thay tên dùng khi tra/lưu host key trong các trường hợp đặc biệt như nhiều server qua cùng endpoint tunnel. Nó không phải bước bắt buộc để tạo alias client và không dùng để che một cảnh báo khóa không khớp. Tham khảo [HostKeyAlias](https://man.openbsd.org/ssh_config#HostKeyAlias).

Không xóa toàn bộ known_hosts để “làm mới cấu hình nhiều key”. Known_hosts quản lý tin cậy server, không phải danh sách private key người dùng sẽ dùng.

### 6.2. Thử từng alias bằng một kết nối mới

~~~bash
ssh -F ~/.ssh/config-lab -o ControlMaster=no -o ControlPath=none lab-dev
~~~

Sau khi vào server:

~~~bash
whoami
hostname
exit
~~~

Lặp lại với lab-audit:

~~~bash
ssh -F ~/.ssh/config-lab -o ControlMaster=no -o ControlPath=none lab-audit
~~~

Đối chiếu user devops/auditor theo dữ kiện thật. Nếu tài khoản bị restricted command hoặc không có shell theo chính sách, kiểm tra hành vi được cấp thay vì cố mở shell bằng cách nới server.

Mẫu chỉ định publickey trong config, nên không coi một lần mật khẩu đăng nhập thành công ở cấu hình khác là chứng minh chọn key đã đúng. Tiêu chí phải phản ánh phương thức thực tế của lab.

### 6.3. Đọc debug có trọng tâm

Nếu cần:

~~~bash
ssh -F ~/.ssh/config-lab -vv \
    -o ControlMaster=no -o ControlPath=none lab-dev
~~~

Đọc các mốc:

- Tệp cấu hình nào được đọc, khối Host nào áp dụng.
- Địa chỉ, user và port thực tế.
- Danh tính dự kiến sẽ thử.
- Key nào được đưa ra.
- Server chấp nhận key/phương thức ở bước nào.
- Kết nối có kết thúc xác thực thành công hay không.

Một dòng “Offering public key” chỉ nói client đã đưa key ra, chưa chứng minh server đã chấp nhận. Một phản hồi ban đầu rằng server nhận ra key còn cần hoàn tất chữ ký/xác thực. Kết quả cuối cùng và tài khoản mở phiên mới là bằng chứng quan trọng.

Debug có thể chứa hostname, username, fingerprint và đường dẫn nội bộ. Chỉ trích đoạn cần thiết, không gửi private key, passphrase hoặc token. Không lặp thử vô hạn khi server có giới hạn đăng nhập.

### 6.4. Dòng lệnh có thể thay một số giá trị, nhưng không xóa mọi danh sách

Một phép đọc cấu hình:

~~~bash
ssh -F ~/.ssh/config-lab -G -l auditor lab-dev
~~~

User trên dòng lệnh có thể thay lựa chọn User của config theo ưu tiên, nhưng alias lab-dev vẫn có thể chọn IdentityFile của vai trò dev. Thay một trường không tự thay mọi trường có ý nghĩa tương ứng.

Tương tự, tùy chọn -i thêm/chọn một identity theo cơ chế OpenSSH, không phải cam kết xóa mọi IdentityFile đã áp dụng trong config. IdentitiesOnly yes cũng không xóa các identityfile đã cấu hình thêm.

Nếu cần phép thử chỉ có một danh tính, dùng tệp thử riêng chứa đúng endpoint, User và key với các thiết lập cần thiết, đọc -G rồi thử. Đừng chỉ thêm -i vào một cấu hình chưa hiểu và tuyên bố đã cô lập key.

## 7. Tái sử dụng kết nối và nhiều danh tính

ControlMaster/ControlPath có thể cho nhiều phiên dùng chung một kết nối SSH. Đây là tiện ích, nhưng một phiên mới dùng transport cũ có thể không thực hiện lại xác thực bằng key bạn vừa sửa.

Trong ca khó nhận biết, hai alias có thể cùng HostName, User và Port nhưng dùng key khác cho các ngữ cảnh khác nhau. Nếu ControlPath của chúng trùng, việc tái sử dụng có thể làm bạn tưởng identity mới đã được dùng trong khi kết nối đã xác thực trước đó vẫn được chia sẻ.

Để kiểm tra thay đổi identity, dùng ControlPath none và ControlMaster no như các lệnh lab. Không kill mọi tiến trình ssh hoặc đóng master đang phục vụ tác vụ khác.

Nếu sau này chủ động cấu hình multiplex:

- Đặt socket trong thư mục chỉ user quản lý.
- Phân biệt endpoint/user/port và, khi cần, cả alias/ngữ cảnh danh tính.
- Hiểu thời gian master còn tồn tại.
- Có cách nhận biết và đóng đúng master khi không còn dùng.

Một giá trị hash hoặc đường mặc định phù hợp endpoint không tự phân biệt hai persona dùng cùng endpoint/user. Đừng áp dụng một mẫu ControlPath mà chưa xét yêu cầu tách danh tính. Tham khảo [ControlMaster và ControlPath](https://man.openbsd.org/ssh_config#ControlMaster).

## 8. Đưa cấu hình đã thử vào cách dùng hằng ngày

### 8.1. Sao lưu trước khi sửa ~/.ssh/config

Nếu tệp chính đã tồn tại, đọc và sao lưu đúng tệp, gồm các Include có liên quan. Ví dụ Bash trên Ubuntu:

~~~bash
install -d -m 0700 "$HOME/.ssh/config-backups"
BACKUP_DIR=$(mktemp -d "$HOME/.ssh/config-backups/change.XXXXXXXX")
cp -a -- "$HOME/.ssh/config" "$BACKUP_DIR/config.before"
cmp -- "$HOME/.ssh/config" "$BACKUP_DIR/config.before"
printf 'Backup directory: %s\n' "$BACKUP_DIR"
~~~

Chỉ chạy nhánh này khi config thực sự tồn tại. Nếu trước đó không có tệp, ghi trạng thái “chưa tồn tại” để kế hoạch hoàn tác biết tệp nào được tạo mới. Không tạo một config rỗng chỉ để giả làm bản trước.

Nếu config là symlink, xác định bên sở hữu và đích trước khi chỉnh. Git/dotfile manager hoặc công cụ triển khai có thể là nguồn chính; đổi đầu ra tạm thời có thể bị lần quản lý tiếp theo ghi lại.

### 8.2. Nhập các khối có chủ đích

Đặt các khối cụ thể trước defaults rộng khi phù hợp quy tắc đầu tiên. Tránh sao chép một Host * có IdentityFile hoặc User chung vào đầu tệp làm ảnh hưởng các đích khác.

Sau nhập, chạy không có -F để kiểm tra cách dùng thật:

~~~bash
ssh -G lab-dev
ssh -G lab-audit
~~~

So với cấu hình đã thử, chú ý identityfile được cộng từ system config hoặc các khối khác. Kiểm tra một số alias hiện hữu trong phạm vi quản lý của bạn để bảo đảm defaults không gây thay đổi ngoài ý định.

Khi tệp bình thường đọc thêm nguồn toàn hệ thống, kết quả có thể khác lần dùng -F. Khác biệt cần được giải thích, không tự loại cấu hình tổ chức bằng cách luôn chỉ một tệp để vượt chính sách.

Sau đó thử kết nối mới:

~~~bash
ssh -o ControlMaster=no -o ControlPath=none lab-dev
~~~

Không cần restart ssh.service ở server hoặc reboot client để client đọc một cấu hình mới cho kết nối mới. Kết nối đang mở vẫn có trạng thái và cấu hình đã thiết lập trước đó.

### 8.3. Tách tệp bằng Include khi cần

Ví dụ cấu trúc tệp chính:

~~~sshconfig
Include config.d/*.conf

Host *
    ForwardAgent no
    ConnectTimeout 10
~~~

Các khối cụ thể của lab nằm trong một tệp do bạn quản lý dưới ~/.ssh/config.d, mỗi khối có Host rõ ràng. Mẫu không yêu cầu chia tệp cho một cấu hình hai alias đơn giản.

Include tương đối trong user config được giải theo quy tắc OpenSSH, không phải tùy theo thư mục shell hiện tại. Wildcard được đọc theo thứ tự từ điển; một tệp 99-...conf không mặc định ghi đè scalar đã có từ trước. Vị trí Include còn có thể chịu phạm vi Host/Match, nên không đặt nó vào một khối vô tình rồi gọi là include toàn cục.

Đọc các fragment như một phần của luồng cấu hình, không mặc định ranh giới tệp xóa mọi ngữ cảnh. Sau tách, dùng -G cho từng alias và so kết quả. Quyền của các tệp cấu hình phải được quản lý như config chính.

## 9. Một số cách dùng alias với nhiều ngữ cảnh

### 9.1. Hai tài khoản trên cùng một nền tảng

Hai alias có thể cùng HostName và thậm chí cùng User nhưng chọn key khác, nếu dịch vụ phía server ánh xạ key sang tài khoản/role riêng. Đây là mô hình thường gặp ở một số dịch vụ chuyên dụng.

Không suy rằng server Linux thông thường sẽ tự tạo role từ tên private key. Server phải thực sự có chính sách nhận diện và cấp quyền tương ứng. Trên server quản trị thông thường của lab, User devops và auditor đã là dữ kiện rõ ràng để đối chiếu.

Trong mô hình cùng endpoint/user với key khác, việc kiểm tra kết nối mới và tách multiplex càng quan trọng. Nếu một dịch vụ không cung cấp shell, dùng hành vi kiểm tra danh tính mà dịch vụ hỗ trợ thay vì coi thoát shell là dấu hiệu key thất bại.

### 9.2. Bastion dùng một danh tính riêng

Ca độc lập: bạn đã được cấp một bastion và server nội bộ. Key tương ứng đã được chấp nhận trên từng chặng; bastion cho phép TCP forwarding theo chính sách. Ví dụ:

~~~sshconfig
Host lab-bastion
    HostName 198.51.100.10
    User jumpops
    Port 22
    IdentityFile ~/.ssh/id_ed25519_lab_jump
    IdentitiesOnly yes
    ForwardAgent no

Host lab-internal
    HostName 10.88.0.20
    User devops
    Port 22
    IdentityFile ~/.ssh/id_ed25519_lab_internal
    IdentitiesOnly yes
    ForwardAgent no
    ProxyJump lab-bastion
~~~

Các địa chỉ tiếp tục là dữ kiện minh họa. Thêm các khối cụ thể trước defaults phù hợp và kiểm tra cả hai alias:

~~~bash
ssh -G lab-bastion
ssh -G lab-internal
~~~

Cấu hình đích cuối không tự áp đầy đủ cho jump host. Đó là lý do bastion có User/IdentityFile riêng. ProxyJump tạo đường tới đích qua kết nối jump; client có thể giữ private key của đích cuối trên máy cục bộ, không cần sao chép nó lên bastion hoặc bật agent forwarding chỉ để đi qua.

Host key của bastion và server cuối đều cần được xác minh. Đường hầm không biến server cuối thành cùng danh tính với bastion. Nếu một chặng lỗi, đọc log theo từng chặng thay vì đổi cả hai key cùng lúc. Tham khảo [ProxyJump](https://man.openbsd.org/ssh_config#ProxyJump).

ProxyCommand là cơ chế khác có thể cạnh tranh với ProxyJump theo thứ tự cấu hình. Đừng giữ một ProxyCommand cũ áp dụng từ Host * rồi chỉ thêm ProxyJump ở dưới và giả định đường mới đã được chọn. Dùng -G cùng debug để đọc giá trị và hành vi thật.

### 9.3. Agent forwarding không phải điều kiện của ProxyJump

Agent forwarding cho máy từ xa truy cập khả năng ký của agent cục bộ qua kênh chuyển tiếp. Một người có khả năng sử dụng socket được forward trên máy từ xa có thể yêu cầu agent thực hiện thao tác xác thực trong phạm vi cơ chế ấy.

Vì thế, đừng bật ForwardAgent yes toàn cục để làm “nhiều danh tính hoạt động”. Nó không chọn đúng key và mở thêm quyền sử dụng agent ở nơi khác. Nếu một công việc thật sự cần forwarding, giới hạn đúng đích, đánh giá mức tin cậy và chính sách agent tương ứng.

ProxyJump và agent forwarding giải quyết hai nhu cầu khác nhau. Ca bastion ở trên cố ý không cần chuyển private key hay bật forwarding vào phiên từ xa. Cảnh báo và mô hình agent được giải thích trong [ssh-agent](https://man.openbsd.org/ssh-agent) và [SSH client](https://man.openbsd.org/ssh).

### 9.4. SFTP và SCP có thể dùng cùng alias

Với OpenSSH SFTP client:

~~~bash
sftp -F ~/.ssh/config-lab lab-audit
~~~

Nếu tài khoản và subsystem cho phép, có thể dùng các lệnh chỉ đọc cơ bản trong phiên:

~~~text
pwd
bye
~~~

Alias cung cấp endpoint, port, user và danh tính theo cấu hình. Quyền đọc/ghi file vẫn do server quyết định; tên alias “audit” không tự cấm ghi.

SCP của OpenSSH cũng có thể dùng alias, nhưng một lệnh sao chép là thao tác dữ liệu cần đúng đường nguồn/đích và quyền được cấp. Không dùng tệp quan trọng để thử cấu hình đăng nhập lần đầu. Nếu chỉ cần xác minh kết nối, dùng phép đọc hoặc phiên đã chọn ở bài.

Cổng giữa ssh và một số công cụ sao chép có thể dùng tùy chọn chữ hoa/chữ thường khác nhau. Khi đã có Port trong alias, tránh thêm tùy chọn cổng ngoài lệnh một cách không cần thiết rồi ghi đè sai endpoint.

### 9.5. Tự động hóa cần tiêu chí riêng

BatchMode yes có thể dùng cho công việc không được chờ nhập tương tác, nhưng nó không tự cấp quyền, mở key có passphrase hoặc bỏ xác minh host key. Một tác vụ cần agent/key/known_hosts được chuẩn bị đúng ngữ cảnh chạy.

Tác vụ cron, service, IDE hoặc CI có thể chạy bằng user khác, agent khác hoặc không có home/config mà phiên shell của bạn dùng. Chứng minh alias dùng được trong shell chưa đủ để kết luận tác vụ tự động đã có cùng danh tính.

Không đặt passphrase vào script để tránh prompt. Thiết kế danh tính, nơi giữ bí mật và quyền của tác vụ phải phù hợp môi trường tự động hóa, rồi kiểm tra trong chính môi trường ấy.

## 10. Chẩn đoán cấu hình client

| Quan sát | Cần đọc trước | Hướng xử lý |
| --- | --- | --- |
| Alias không phân giải, client thử DNS cho alias | Tệp có được đọc, Host có khớp, HostName hiệu lực | Sửa đúng config/ngữ cảnh user |
| Đăng nhập nhầm User | Giá trị đầu tiên, defaults, dòng lệnh, Include | Đọc -G; đặt phần cụ thể đúng vị trí |
| Đã chỉ key nhưng còn thử nhiều key | identityfile cộng dồn, agent, IdentitiesOnly | Xử lý nguồn đóng góp thay vì chỉ thêm -i |
| Too many authentication failures | Danh tính được đề nghị và giới hạn server | Giới hạn đúng key theo alias |
| No such identity | Đường key, tệp thật, user/home | Sửa đường, không tạo tệp private rỗng |
| Bad permissions hoặc private key bị bỏ qua | Chủ sở hữu và quyền đúng tệp | Sửa có phạm vi, không chmod đệ quy |
| Could not open authentication agent | Agent/socket/ngữ cảnh phiên | Tìm agent thực tế, không coi như server từ chối key |
| Key có trong agent nhưng không được dùng | IdentityFile/IdentitiesOnly/IdentityAgent | Kiểm tra key đã chọn có khớp fingerprint |
| Offering key rồi Permission denied | Server chưa chấp nhận hoặc chưa hoàn tất xác thực | Kiểm tra đúng user/key/policy ở phía server |
| Host key changed | Endpoint/danh tính server | Xác minh qua kênh tin cậy, không tắt kiểm tra |
| Sửa key nhưng hành vi không đổi | Kết nối multiplex đang được tái dùng | Thử transport mới có kiểm soát |
| Terminal được, IDE/cron không được | SSH binary, user, config và agent khác | Kiểm tra đúng môi trường thực thi |
| Đích cuối đúng nhưng jump host lỗi | Khối riêng của bastion | Sửa đúng chặng và đúng danh tính |
| Tùy chọn không được hỗ trợ | Phiên bản client và tài liệu cài đặt | Chọn cú pháp hỗ trợ; không che lỗi tùy chọn quan trọng |

Dòng Bad configuration option cần được xử lý rõ. Không thêm IgnoreUnknown cho mọi khóa để lệnh tiếp tục khi một tùy chọn kiểm soát danh tính không có tác dụng. Dùng man ssh_config/ssh -V của bản cài và điều chỉnh theo khả năng thực tế.

Nếu cấu hình hiệu lực đúng nhưng xác thực không đạt, thu thập bằng chứng phía server trong phạm vi được cấp. Cài lại client hoặc tạo một key mới không tự sửa việc public key cũ chưa được đăng ký đúng tài khoản.

## 11. Hoàn tác và vệ sinh cấu hình

### 11.1. Tệp thử riêng

Nếu chỉ dùng -F với config-lab, cấu hình client chính chưa được thay. Khi không cần thử nữa, lưu hoặc đưa đúng tệp thử ra nơi lưu trữ theo quy trình của bạn.

Không xóa private key chỉ vì bỏ một alias. Key có thể còn được cấp cho việc khác; xóa tệp cục bộ cũng không tự thu hồi quyền mà server đã cấp. Thu hồi/rotation key là hạng mục quản lý riêng.

Nếu bạn đã thêm key vào agent cho ca lab, bỏ đúng key theo kế hoạch khi cần; không xóa mọi key. Nếu đã có key từ trước, giữ trạng thái ban đầu thay vì gọi việc dọn sạch agent là hoàn tác.

### 11.2. Khi đã sửa config chính

Dùng đúng backup đã ghi; trong cùng shell có biến BACKUP_DIR hợp lệ:

~~~bash
cp -a -- "$BACKUP_DIR/config.before" "$HOME/.ssh/config"
cmp -- "$BACKUP_DIR/config.before" "$HOME/.ssh/config"
~~~

Nếu mở phiên mới, gán BACKUP_DIR bằng đường thật. Nếu đã sửa nhiều fragment, phục hồi đúng những fragment đó; nếu tạo tệp mới thì đưa đúng tệp mới ra ngoài Include theo danh sách. Chép lại config chính không chắc đủ nếu Include vẫn đọc tệp ứng viên.

Nếu trước lab chưa có config, kế hoạch phải hoàn tác tệp mới thay vì chép một backup không tồn tại. Giữ các thay đổi hợp lệ của người khác phát sinh trong lúc làm; không dùng một bản cũ đè toàn bộ mà chưa đối chiếu.

Sau phục hồi:

~~~bash
ssh -G lab-dev
~~~

Alias có thể không còn tồn tại nếu chính sách ban đầu không có nó. Khi đó kiểm tra các đích thật cần phục hồi và hiểu kết quả theo trạng thái ban đầu, không cố làm alias lab tiếp tục tồn tại.

Kết nối đang mở không tự thay xác thực sau khi config được phục hồi. Thử kết nối mới khi cần, giữ quyền truy cập quản trị còn dùng được và không kết thúc hàng loạt phiên khác.

## 12. Bài thực hành và câu hỏi

### Bài thực hành — Hai alias, hai danh tính

Dựng theo dữ kiện hai vai trò của lab hoặc dùng dữ kiện tương đương đã được cấp. Public key và host key phải được chuẩn bị từ trước.

Yêu cầu:

1. Ghi phiên bản client, user cục bộ, vị trí config và trạng thái agent.
2. Tạo tệp thử riêng với hai alias.
3. Đọc -G cho từng alias, nêu endpoint/User/Port và toàn bộ IdentityFile.
4. Chứng minh IdentitiesOnly và phương thức xác thực phù hợp lab.
5. Tạo kết nối mới cho mỗi alias, xác minh host key và tài khoản thực tế.
6. Khi cần debug, đối chiếu fingerprint của key được dùng; không chép private key vào báo cáo.
7. Nhập cấu hình vào nguồn chính nếu đó là mục tiêu, rồi kiểm tra lại khi không dùng -F.
8. Giải thích khác biệt do nguồn hệ thống/Include nếu có.
9. Hoàn tác đúng nguồn đã sửa, giữ trạng thái key/agent không thuộc lab.

Nếu chưa có server hoặc chưa được đăng ký public key, chỉ báo cấu hình hiệu lực đã kiểm tra; không đánh dấu xác thực thành công. Một bài hoàn chỉnh cần phân biệt phần đã quan sát với điều kiện còn thiếu.

### Câu 1 — Giá trị đầu tiên

Cấu hình độc lập:

~~~sshconfig
Host *
    User common

Host lab-dev
    HostName 192.0.2.20
    User devops
~~~

Không có tùy chọn User trên dòng lệnh hoặc nguồn khác. Khi chạy ssh lab-dev, User dự kiến là gì? Sửa bố cục thế nào để khối cụ thể được dùng đúng ý định?

### Câu 2 — Danh sách IdentityFile

Một ca độc lập có:

~~~sshconfig
Host lab-dev
    IdentityFile ~/.ssh/key_dev
    IdentitiesOnly yes

Host lab-*
    IdentityFile ~/.ssh/key_shared
~~~

Có thể khẳng định chỉ key_dev được thử không? IdentitiesOnly yes thực sự đã giải quyết điều gì và chưa giải quyết điều gì?

### Câu 3 — Alias không phải DNS

Tệp có Host lab-dev, HostName 192.0.2.20 và User devops. Lệnh ssh lab-dev hoạt động, nhưng ping lab-dev báo không biết tên. Điều đó có nhất thiết là lỗi config SSH không?

Nếu chạy ssh 192.0.2.20, có tự nhận User/key của alias lab-dev không?

### Câu 4 — Agent chứa nhiều key

Agent có nhiều danh tính công việc. Server ngắt với Too many authentication failures trước khi key phù hợp hoàn tất. Có nên dùng ssh-add -D hoặc tăng giới hạn server trước không? Hãy nêu hướng xử lý có phạm vi.

### Câu 5 — Sửa key nhưng vẫn dùng phiên cũ

Hai alias cùng endpoint/User/Port có key khác. Client dùng một ControlPath chung và master đang hoạt động. Người học sửa IdentityFile rồi mở terminal mới, thấy vào được và kết luận key mới đã đúng.

Bằng chứng còn thiếu gì? Phép kiểm tra nào tách khỏi transport cũ?

### Câu 6 — Bastion và server cuối

Client có key_jump cho bastion và key_app cho server cuối. Người học định chép key_app lên bastion và bật ForwardAgent yes ở Host * để ProxyJump hoạt động.

Hai việc ấy có phải điều kiện bắt buộc không? Nên cấu hình danh tính theo chặng thế nào?

### Câu 7 — -G đạt nhưng đăng nhập chưa đạt

Ssh -G trả đúng HostName/User/IdentityFile. Server vẫn từ chối public key. Có thể kết luận lỗi ở route hoặc cổng chỉ từ kết quả đó không? Những lớp nào -G chưa kiểm tra?

## 13. Gợi ý tự đối chiếu

### Câu 1

User common đã được chọn trước theo quy tắc của scalar trong ca này. Đặt khối lab-dev trước khối mặc định rộng, hoặc giới hạn defaults để nó không phủ ngoài ý định, rồi kiểm tra bằng -G.

Không giải thích bằng “User ở cuối ghi đè User ở đầu” vì đó không phải quy tắc chung của SSH client.

### Câu 2

Không thể khẳng định chỉ một key: IdentityFile cộng dồn, nên cả key_dev và key_shared có thể nằm trong danh sách. IdentitiesOnly giới hạn việc thử danh tính ngoài danh sách cấu hình do agent/provider bổ sung, không xóa key_shared đã cấu hình.

Nếu mục tiêu là một key, sửa phạm vi/nguồn đóng góp danh sách và đọc mọi dòng identityfile trong -G.

### Câu 3

Không nhất thiết lỗi. Alias là tên nội bộ của SSH client, ping không đọc ~/.ssh/config. Khi nhập trực tiếp địa chỉ, trong ca đơn giản nó không tự khớp Host lab-dev chỉ vì HostName giống địa chỉ ấy.

Cần dùng alias hoặc cấu hình một pattern phù hợp có chủ đích. Tạo DNS/hosts là một thay đổi tên ở phạm vi khác.

### Câu 4

Chưa có lý do xóa mọi danh tính hoặc nới server. Ghi key đang có, đọc IdentityFile/IdentitiesOnly hiệu lực, dùng debug để thấy key nào được đề nghị và chọn đúng danh tính cho alias. Chỉ bỏ đúng key lab khỏi agent nếu đó là hành động cần và được xác định.

Nếu đã chọn đúng mà server vẫn từ chối, kiểm tra user/public key/policy phía server.

### Câu 5

Có thể terminal mới đang tái dùng kết nối đã xác thực trước đó. Cần một kết nối không dùng master cũ, như ControlPath none và ControlMaster no, rồi quan sát kết quả xác thực mới và fingerprint khi cần.

Không kill mọi master/phiên SSH. Khi chủ động multiplex nhiều persona, thiết kế control path để không trộn các ngữ cảnh cần tách.

### Câu 6

Không bắt buộc. ProxyJump có thể để key của server cuối ở client, xác thực từng chặng qua cấu hình riêng. Đặt User/IdentityFile của bastion trong alias bastion và User/IdentityFile của server cuối trong alias đích, rồi chọn ProxyJump tương ứng.

Không bật forwarding toàn cục để chữa chọn key. Host key của cả hai chặng vẫn phải được xác minh.

### Câu 7

-G kiểm tra cách client tính cấu hình, không xác nhận key đọc được, server cho phép key, host key, route/cổng hoặc mở phiên. Nếu debug đã cho thấy server trả từ chối public key, đã có thêm bằng chứng ở lớp xác thực; điều tra đúng lớp đó.

Không dùng kết quả -G một mình để tuyên bố kết nối mạng hoặc xác thực đã đạt.

## 14. Tiêu chí hoàn thành

| Mục | Bằng chứng |
| --- | --- |
| Ngữ cảnh client | Đúng chương trình, user, home/config và agent |
| Alias | Host/HostName/User/Port khớp dữ kiện đã cấp |
| Hợp nhất cấu hình | Hiểu giá trị đầu tiên, Include và IdentityFile cộng dồn |
| Danh tính | Danh sách key đúng phạm vi, fingerprint được đối chiếu khi kiểm tra |
| Tin cậy server | Host key được kiểm tra qua kênh đáng tin |
| Kết nối mới | Không dựa vào master cũ để xác nhận key mới |
| Quyền từ xa | Tài khoản/hành vi đúng chính sách, không suy quyền từ tên alias |
| Vận hành | Cấu hình chính được kiểm tra lại, có backup và hoàn tác có phạm vi |

Báo cáo tách rõ “cấu hình đã được tính đúng”, “key đã được server chấp nhận” và “tài khoản thực tế có quyền cần thiết”. Một alias ngắn chỉ hữu ích khi ba điều ấy đều được hiểu và kiểm chứng.
