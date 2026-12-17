# Kết nối SSH, xác minh host key và quản lý known_hosts

## 1. Đích đúng là điều kiện trước khi đăng nhập

Một lệnh SSH yêu cầu hai câu hỏi khác nhau:

1. Bạn đang kết nối tới server nào?
2. Server đó có cho tài khoản của bạn đăng nhập không?

Host key giúp client kiểm tra danh tính server trong mô hình tin cậy đã chọn. User authentication kiểm tra người dùng với server. Nhập đúng password hoặc có một user key hợp lệ không thay thế việc xác minh host key.

Bài này giúp bạn:

- Đọc một lệnh kết nối SSH theo user, hostname và port.
- Phân biệt host public key, host private key, user key và known_hosts.
- So fingerprint qua kênh tin cậy trước khi chấp nhận server.
- Nhận diện khác biệt giữa unknown key, changed key và lỗi đăng nhập.
- Tìm entry kể cả khi hostname được hash.
- Cập nhật đúng entry sau thay đổi đã được xác minh.
- Dùng known_hosts riêng trong lab, có backup và readback.
- Hiểu giới hạn của ssh-keyscan, TOFU và các tùy chọn tự động.

Môi trường minh họa là OpenSSH client trên Ubuntu và một Ubuntu server lab có console được quản lý. Bài không triển khai sshd, không thay firewall hoặc host key của server và không cấu hình user key mới.

## 2. Các khóa và tệp có vai trò khác nhau

### 2.1. Hai hướng xác minh

~~~text
Client kiểm tra server:
  Server giữ host private key
  Server chứng minh sử dụng khóa tương ứng trong giao thức
  Client đối chiếu host public key với nguồn tin cậy/known_hosts

Server kiểm tra user:
  User chứng minh bằng password, user key hoặc phương thức được cấu hình
  Server kiểm tra tài khoản và policy đăng nhập
~~~

Host key không phải password của tài khoản learner. User private key trên laptop cũng không phải host private key của server.

### 2.2. Bảng phân biệt

| Thành phần | Thường nằm ở đâu | Vai trò |
|---|---|---|
| Host private key | Server, ví dụ `/etc/ssh/ssh_host_ed25519_key` | Danh tính mật mã của server, phải được bảo vệ |
| Host public key | Server, file `.pub` tương ứng hoặc nguồn quản lý | Dữ liệu công khai để xác minh danh tính host |
| User private key | Client hoặc thiết bị/agent được quản lý | Chứng minh danh tính người dùng |
| User public key | Ví dụ authorized_keys của tài khoản server | Một đầu vào cho user public-key authentication |
| known_hosts | Client, per-user hoặc system-wide | Liên kết host identity/pattern với public key/CA/revocation theo cấu trúc |
| ssh_config | Client | Quy tắc kết nối và kiểm tra theo host |
| sshd_config | Server | Policy của dịch vụ SSH |

Các vị trí chỉ là ví dụ phổ biến; deployment có thể dùng đường dẫn/cơ chế khác. Không tìm hoặc sao chép private host key để kiểm fingerprint. Public key là đủ cho bài này.

### 2.3. Fingerprint là bản biểu diễn của public key

Fingerprint thường được in dạng:

~~~text
SHA256:<chuỗi fingerprint đầy đủ>
~~~

Không gõ nguyên placeholder này vào một phép so. Trong lab, lấy giá trị thật của đúng key type từ nguồn tin cậy.

Fingerprint ngắn hơn public key và thuận tiện để đối chiếu. Nó khác với:

- Hostname hash trong known_hosts.
- Password/hash password.
- Fingerprint của user key.
- Một TLS certificate fingerprint của HTTPS.

Khi so, phải khớp **đúng key type, hash format và toàn bộ giá trị**. Không chấp nhận vì vài ký tự đầu hoặc cuối nhìn giống.

### 2.4. Một server có thể có nhiều host key

Server có thể cung cấp nhiều key type. Hai lần kết nối có thể thương lượng khác loại theo client, policy và dữ liệu đã biết.

Fingerprint Ed25519 không so trực tiếp với fingerprint RSA như thể đó là cùng một khóa. Khi khác loại, cần nguồn quản lý của đúng loại, không vội kết luận một trong hai là giả hoặc chấp nhận tất cả.

Bài lab chọn một key type cụ thể đã được cả client/server hỗ trợ để phép kiểm tra rõ. Đây không phải yêu cầu thay policy thuật toán toàn tổ chức.

## 3. Kết nối SSH cơ bản và đọc đúng đích

### 3.1. Cú pháp

~~~bash
ssh learner@ssh.lab.test
~~~

Nếu không chỉ định, port thường được client lấy từ cấu hình/default. Với port đã được cấp là 2222:

~~~bash
ssh -p 2222 learner@ssh.lab.test
~~~

Chữ `-p` của ssh là lowercase. Đừng suy ra mọi công cụ như scp dùng cùng option chữ hoa/thường.

Phần user là tài khoản ở server, không nhất thiết giống username trên client. Hostname xác định đích theo DNS/config hiện có; port chọn dịch vụ tại đích đó.

Lệnh và khả năng OpenSSH client được mô tả tại [ssh(1)](https://man.openbsd.org/ssh).

### 3.2. IP hoặc DNS đúng chưa đủ chứng minh danh tính

DNS/route giúp tìm và đi tới một địa chỉ. Host key kiểm tra danh tính server theo mô hình tin cậy.

Một hostname có thể resolve nhầm, IP được cấp lại cho VM khác, NAT chuyển port sang máy khác hoặc một thiết bị trung gian có hành vi không mong muốn. Host key mismatch là dữ kiện cần điều tra trong các tình huống đó.

Không nhập password chỉ vì trang quản lý ghi đúng IP nếu host key chưa được xác minh.

### 3.3. Kết nối có nhiều giai đoạn

~~~text
Đọc client config
  → phân giải tên/đường tới đích
  → kết nối TCP
  → thương lượng SSH và host key
  → xác minh host identity
  → user authentication
  → mở session/chạy command
~~~

Các giai đoạn có thể có chi tiết khác theo cấu hình. Sơ đồ giúp phân biệt lỗi:

- Timeout/refused chưa tới bước xác minh host key.
- Host key verification failed thuộc xác minh server.
- Permission denied sau đó thường liên quan user authentication.
- Session mở nhưng command bị từ chối có thể là policy/session khác.

Không dùng việc đổi known_hosts để chữa một TCP timeout hoặc sai password.

### 3.4. Phiên đã mở không là kênh tin cậy độc lập tự động

Nếu một phiên SSH được tạo từ một host key chưa từng xác minh, chạy lệnh đọc fingerprint bên trong phiên đó chỉ hỏi lại chính phía chưa xác minh.

Một phiên đã được xác thực bằng nguồn tin cậy trước đó có thể hỗ trợ quy trình rotation theo policy, nhưng cần biết chuỗi tin cậy đã có. Không gọi mọi terminal SSH là out-of-band.

## 4. Xác minh fingerprint qua kênh tin cậy

### 4.1. Kênh tin cậy trong lab

Người quản lý xác nhận đúng VM ở console hypervisor có danh tính/quyền truy cập đã được quản lý. Từ console của server lab, đọc **public key**:

~~~bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub -E sha256
~~~

Lệnh chỉ đọc public key, không tạo/đổi key và không cần hiển thị private key.

Phải xác nhận sshd của fixture thật sự dùng cặp host key tương ứng và file .pub khớp key đang phục vụ. Nếu dùng đường HostKey tùy chỉnh, đọc đúng public key do quản lý lab xác định; không mặc định một file tên phổ biến luôn là key của dịch vụ đang chạy.

Ghi fingerprint đầy đủ, type, server identity, port và thời điểm. Không đăng private key hoặc screenshot có secret khác trong console.

### 4.2. Những nguồn có thể phù hợp trong vận hành

Tùy mô hình tổ chức:

- Console/quản lý hạ tầng đã xác thực đúng instance.
- Manifest host public key được ký hoặc phân phối qua hệ thống quản lý tin cậy.
- Một quản trị viên đã được xác minh thông qua kênh công việc đã thiết lập.
- Host certificate/CA hoặc DNS SSHFP an toàn trong một thiết kế đã được triển khai đúng.

Tính độc lập và danh tính của nguồn quan trọng hơn việc nó nằm trong một ứng dụng khác. Một tin nhắn từ tài khoản chưa xác minh chứa cùng fingerprint không tự tạo trust.

Bài không gửi tin cho người khác và không tự cấu hình CA/SSHFP. Người quản lý lab cung cấp dữ liệu tin cậy trước phép thử.

### 4.3. Mẫu ghi thông tin xác minh

~~~text
Host/instance:
Hostname hoặc identity được quản lý:
Địa chỉ/port:
Host key type:
Fingerprint format:
Fingerprint đầy đủ:
Nguồn tin cậy:
Ai/quy trình xác nhận:
Thời điểm và phạm vi:
Có rotation/rebuild đã được phân công không:
~~~

Fingerprint chỉ gắn với public key. Muốn dùng nó để tin một server cụ thể, cần liên kết key với đúng instance/service từ nguồn quản lý.

### 4.4. Nếu không có nguồn tin cậy

Không nhập yes theo thói quen. Dừng ở bước xác minh, ghi host/port/type/fingerprint được trình bày và xác định nguồn còn thiếu.

Việc chưa có entry local có thể là kết nối đầu tiên, nhưng cũng có thể do dùng tài khoản/client mới, sai known_hosts file hoặc đổi alias. Không lấy “unknown” làm bằng chứng server mới hợp lệ.

Phần phân tích có thể tiếp tục trong khi chưa đăng nhập. Không cần bỏ kiểm tra để hoàn thành một lab thiếu fixture.

## 5. StrictHostKeyChecking và TOFU

### 5.1. Các chế độ cần đọc đúng

| Giá trị | Host chưa biết | Host key thay đổi so dữ liệu đã tin |
|---|---|---|
| `yes` | Không tự thêm; cần trust đã được chuẩn bị | Từ chối theo policy kiểm tra |
| `ask` | Hỏi xác nhận trong trường hợp thích hợp | Không phải cơ chế tự chấp nhận changed key |
| `accept-new` | Có thể tự thêm key mới | Không cho phép changed key theo cơ chế này |
| `no/off` | Nới kiểm tra và có thể cho tiếp tục với giới hạn | Không dùng làm lời giải trong bài |

Xem chi tiết theo bản cài tại [ssh_config: StrictHostKeyChecking](https://man.openbsd.org/ssh_config#StrictHostKeyChecking).

Mặc định và tùy chọn có thể chịu package/client config. Bài đặt rõ giá trị trong file lab thay vì đoán máy đang dùng chế độ nào.

### 5.2. TOFU cung cấp điều gì?

Trust On First Use ghi nhận key ở lần đầu được chấp nhận và giúp phát hiện khác biệt ở lần sau.

Nếu lần đầu bị giả mạo và không có xác minh độc lập, ghi nhận key đó không biến lần đầu thành đúng. Nó chỉ làm các lần sau nhất quán với quyết định ban đầu.

Ask hữu ích để người vận hành đối chiếu nguồn tin cậy trước khi ghi trust. Nó không có giá trị nếu quy trình chỉ là gõ yes cho mọi prompt.

### 5.3. Accept-new không thay xác minh bootstrap

Accept-new có thể phù hợp một số môi trường theo mô hình rủi ro đã quyết định. Nhưng nó tự nhận một key chưa biết; không so với nguồn độc lập chỉ vì tên option có chữ accept.

Bài chính dùng ask sau đối chiếu hoặc yes với public key đã xác minh được chuẩn bị sẵn. Không dùng accept-new để xử lý cảnh báo changed key.

### 5.4. Không biến known_hosts thành chỗ bỏ đi

Không dùng kết hợp nới kiểm tra và loại bỏ lưu host key để né prompt. Làm vậy làm mất cơ chế nhận diện thay đổi giữa các lần kết nối.

Một known_hosts riêng trong lab vẫn là kho trust thật của lab: có path rõ, quyền phù hợp, key đã xác minh và chế độ strict. Nó khác với việc không lưu hoặc bỏ qua trust.



## 6. Hiểu known_hosts trước khi sửa

### 6.1. Cấu trúc một dòng

Dạng khái niệm:

~~~text
[marker] hostnames keytype base64-public-key [comment]
~~~

Ví dụ **không phải key hợp lệ để sử dụng**:

~~~text
[ssh.lab.test]:2222 ssh-ed25519 <base64-public-key-thật> <ghi-chú>
~~~

Không chép placeholder vào kho trust. Một dòng thật phải có public key đầy đủ theo định dạng OpenSSH.

Hostnames có thể gồm pattern/alias theo cấu trúc. Marker đặc biệt như `@cert-authority` hoặc `@revoked` làm ý nghĩa dòng khác một raw host key thông thường. Không xóa marker để làm key được chấp nhận.

Định dạng được mô tả tại [sshd: SSH_KNOWN_HOSTS File Format](https://man.openbsd.org/sshd#SSH_KNOWN_HOSTS_FILE_FORMAT).

### 6.2. Per-user và system-wide

Các nguồn thường gặp:

~~~text
~/.ssh/known_hosts
/etc/ssh/ssh_known_hosts
~~~

Client có thể được cấu hình UserKnownHostsFile, GlobalKnownHostsFile hoặc nguồn kiểm tra khác. Chạy bằng user khác, sudo hoặc trong container có thể đọc kho khác.

Một entry do quản trị viên quản lý ở global file không được xem là file cá nhân để tự sửa. Khi cảnh báo trỏ global file, giữ bằng chứng và xử lý với chủ sở hữu nguồn.

Không dùng sudo ssh chỉ để “có quyền lưu key”. Nó có thể đổi user authentication environment và kho trust được đọc, gây thêm một trạng thái khác.

### 6.3. Hostname và port

Với port chuẩn, lookup thường dùng hostname/address theo cấu hình. Với port khác, dạng cần chú ý là:

~~~text
[ssh.lab.test]:2222
~~~

Các đích sau không được gộp tùy ý:

~~~text
ssh.lab.test:22
ssh.lab.test:2222
10.96.0.10:2222
một host key alias riêng
~~~

Chúng có thể trỏ cùng máy hoặc khác dịch vụ. Quy trình quản lý cần biết identity mong muốn, không chỉ IP hiện tại.

IPv6 literal cùng port còn cần cú pháp dấu ngoặc đúng. Dùng công cụ/tài liệu bản cài và entry thực tế, không tự tách chuỗi bằng một regex đơn giản.

### 6.4. Host alias trong client config

Ví dụ:

~~~sshconfig
Host lab-hostkey
    HostName ssh.lab.test
    User learner
    Port 2222
~~~

`lab-hostkey` là tên người dùng gõ để chọn block config; `HostName` là đích kết nối. Đừng mặc định entry known_hosts luôn mang tên alias của block.

Khi có `HostKeyAlias`, client dùng identity đó cho lookup/lưu host key theo cơ chế option. Nó có thể hữu ích khi tunnel hoặc nhiều host sau một địa chỉ, nhưng không dùng để che một mismatch chưa xác minh.

Ví dụ đọc ý nghĩa:

~~~sshconfig
HostKeyAlias instance-a-management
~~~

Identity alias phải được quản lý nhất quán. Nếu hai máy khác nhau dùng cùng HostKeyAlias, chúng có thể tạo xung đột hoặc làm việc phân biệt danh tính sai thiết kế.

### 6.5. CheckHostIP và nhiều địa chỉ

Theo cấu hình/bản cài, client có thể kiểm thêm IP. DNS thay đổi, NAT, IP tái cấp hoặc link IPv4/IPv6 có thể liên quan đến các entry khác nhau.

CheckHostIP bổ sung một phép kiểm tra, không thay host identity và không tự chữa DNS spoofing trong mọi tình huống. Nó cũng có giới hạn theo đường proxy/jump.

Bài lab đặt giá trị rõ để giảm biến số. Khi chẩn đoán hệ thật, đọc effective config và cảnh báo có host/IP nào thay vì đoán mặc định.

### 6.6. Hostname hash không phải mã hóa known_hosts

Một entry có thể bắt đầu kiểu:

~~~text
|1|<salt>|<hash>
~~~

Hash giúp giảm việc lộ trực tiếp danh sách tên host khi tệp bị đọc. Public key vẫn là dữ liệu public; hash không xác minh lại server và không bảo vệ khỏi một người có quyền sửa file.

Đừng nhầm hash hostname với fingerprint SHA256 của host key. Hai cơ chế hash dữ liệu khác nhau và có mục đích khác nhau.

Không tìm bằng grep tên rõ rồi kết luận entry không có khi file đã hash. Dùng ssh-keygen -F theo đúng lookup identity.

## 7. Các thao tác quản lý đúng phạm vi

### 7.1. Tìm một host kể cả entry hash

Với file đã xác định:

~~~bash
ssh-keygen -F '[ssh.lab.test]:2222' -f /path/to/known_hosts
~~~

Dấu nháy bảo vệ chuỗi khỏi việc shell diễn giải dấu ngoặc/pattern. Thay path bằng đúng kho trust client đang dùng, không chạy nguyên placeholder.

Đối với port 22 trong cấu hình thường, dùng host lookup thích hợp theo entry. Nếu HostKeyAlias có mặt, phải xem identity alias mà client dùng.

`-F` là tìm kiếm/đọc, không xóa key. Nó có thể in nhiều entry/type và vị trí. Đọc cả marker/comment liên quan khi có.

### 7.2. In fingerprint của dữ liệu đã tìm

Một cách lưu kết quả tìm vào file riêng trong workspace lab rồi đọc:

~~~bash
ssh-keygen -F '[ssh.lab.test]:2222' \
  -f "$SSH_HK_KNOWN" > "$SSH_HK_DIR/found-host.txt"
ssh-keygen -lf "$SSH_HK_DIR/found-host.txt" -E sha256
~~~

Phải kiểm file có entry hợp lệ; một tìm kiếm không thấy host không được biến thành fingerprint “đã xác minh”.

Fingerprint của entry hiện có chỉ cho biết kho local đang tin key nào. Cần so nguồn quản lý để quyết định key đó còn đúng không, nhất là sau incident.

### 7.3. Xóa theo host/port bằng -R

Chỉ sau khi đã xác minh thay đổi và backup đúng file:

~~~bash
ssh-keygen -R '[ssh.lab.test]:2222' -f "$SSH_HK_KNOWN"
~~~

Lệnh rút **mọi key thuộc identity được chỉ định trong file đó**, không chỉ một key type. Vì vậy phải đọc kết quả -F trước và hiểu phạm vi.

Nó không tự sửa entry cho một IP/alias khác, global file khác hoặc file được chọn bởi user khác. Không chạy thêm -R trên các tên phỏng đoán để cảnh báo biến mất.

Tùy công cụ, có thể có bản file `.old` được tạo. Không xem đó là bản backup duy nhất có thể tin trong mọi quy trình; chủ động backup và kiểm readback. Xem [ssh-keygen](https://man.openbsd.org/ssh-keygen).

### 7.4. Không dựa vào line number như identity vĩnh viễn

Cảnh báo có thể nêu file/dòng offending. Dòng đó giúp tìm dữ liệu, nhưng số dòng thay sau mỗi lần chỉnh.

Đừng tự động xóa dòng N từ thông báo cũ trên một file đã thay đổi. Đối chiếu nội dung, hostname/port/type và nguồn trust. Với dữ liệu hash hoặc nhiều alias, dùng công cụ hiểu cấu trúc.

Không dùng sed theo số dòng như một lệnh sửa mặc định được copy từ mạng.

### 7.5. Hash file chủ đích

Trên **bản sao lab**, có thể dùng:

~~~bash
ssh-keygen -H -f "$SSH_HK_DIR/known_hosts.hash-demo"
~~~

Lệnh thay nội dung file được chỉ định theo cơ chế hash và có thể để lại bản chứa hostname rõ. Chỉ thử khi file đó được tạo riêng từ dữ liệu lab.

Không chạy -H lên mọi kho trust rồi quên các bản .old còn chứa tên rõ. Hash không xóa mọi bản sao/log lịch sử của hostname.

### 7.6. Quyền và tính toàn vẹn

Kho known_hosts không chứa host private key, nhưng tính toàn vẹn của liên kết host-key rất quan trọng. Người không được phép sửa có thể thay trust của client.

Trong lab, directory user sở hữu mode 700 và các file mode 600 giúp phạm vi rõ. Một global file do root quản lý có mô hình quyền khác; không chmod toàn bộ `.ssh` đệ quy như cách chữa mọi lỗi.

Không đặt known_hosts vào một chỗ người khác có quyền ghi mà không có mô hình quản lý tin cậy. Không chép file trust từ nguồn chưa xác minh vì “đã có đủ server”.

## 8. ssh-keyscan: thu thập trước, xác minh sau

### 8.1. Công cụ không chứng minh danh tính

Một phép thu hữu hạn cho host lab đã cấp:

~~~bash
ssh-keyscan -T 5 -p 2222 -t ed25519 ssh.lab.test
~~~

Nó thu public key được phía mạng trả về. Không cần đăng nhập, nhưng cũng không tự xác thực key thật sự thuộc instance mong muốn.

Nếu một bên giả mạo trả key, scan có thể thu key của bên đó. Tài liệu nêu rõ giới hạn này tại [ssh-keyscan](https://man.openbsd.org/ssh-keyscan).

Không chạy scan một dải địa chỉ; bài chỉ cần một endpoint đã được phép.

### 8.2. Không nối scan thẳng vào kho trust

Tránh quy trình kiểu:

~~~text
scan host → append ngay vào known_hosts → strict yes → cho rằng đã xác minh
~~~

Strict yes chỉ buộc client dùng dữ liệu đã chuẩn bị. Nếu dữ liệu chuẩn bị từ nguồn chưa xác minh, việc ghi chúng vào file không tạo nguồn tin cậy.

Quy trình đúng của nhánh scan:

~~~text
Thu vào candidate file riêng
  → đọc host/port/type và public key
  → tính fingerprint
  → đối chiếu nguồn độc lập đã tin
  → chỉ đưa key khớp vào kho trust được sở hữu
  → kết nối strict và đọc kết quả
~~~

### 8.3. Thu candidate và đọc kết quả

Trong thư mục riêng của lab:

~~~bash
ssh-keyscan -T 5 -p 2222 -t ed25519 ssh.lab.test \
  > "$SSH_HK_DIR/candidate.known_hosts"
SSH_HK_SCAN_RC=$?
printf 'keyscan_rc=%s\n' "$SSH_HK_SCAN_RC"
ssh-keygen -lf "$SSH_HK_DIR/candidate.known_hosts" -E sha256
~~~

Không dựa vào exit code scan đơn lẻ để kết luận key đầy đủ/đúng. File có thể rỗng, thiếu type hoặc có lỗi trong quá trình thu. Đọc dữ liệu và kết quả fingerprint.

Đối chiếu expected host field `[ssh.lab.test]:2222` và đúng fingerprint/type. Nếu nhiều dòng ngoài expected, dừng và xác định trước khi chép.

Candidate chứa public key, không cần đưa private key lên client. Hash đầu ra scan cũng không thay bước xác minh.

## 9. Changed host key là cảnh báo cần điều tra

### 9.1. Các nguyên nhân có thể có

| Nguyên nhân | Dữ liệu cần xác minh |
|---|---|
| Rebuild/reinstall VM | Instance mới, thay đổi được ghi nhận, fingerprint mới từ console |
| Rotation host key theo kế hoạch | Quy trình/key manifest, thời điểm và phạm vi |
| Hostname/IP chuyển đích | DNS/NAT/load balancer/instance identity |
| Server nhiều backend không cùng thiết kế identity | Backend nào trả key, policy quản lý key/CA |
| Client dùng sai alias/port/file | Effective client config và entry cụ thể |
| Mạng bị can thiệp hoặc server không mong muốn | Giữ cảnh báo, đối chiếu kênh tin cậy và quy trình incident |

Không thể phân biệt “rebuild hợp lệ” với “giả mạo” chỉ bằng việc cả hai đều làm key đổi.

### 9.2. Thứ tự xử lý

1. Dừng trước user authentication; không gửi password cho host chưa được xác minh.
2. Ghi host/port/type/fingerprint mới, file/dòng/entry cũ và thời điểm.
3. Đọc effective config để xác định đích thật và kho trust.
4. Kiểm tra thay đổi hạ tầng được xác nhận qua nguồn tin cậy.
5. Lấy fingerprint mới của đúng instance/service theo kênh đó.
6. Nếu khớp và thay đổi được phép, backup rồi rút đúng entry cũ.
7. Thêm/chấp nhận key mới đã xác minh, kết nối strict và readback.
8. Ghi kết quả và nguồn xác nhận.

Nếu nguồn mới không khớp hoặc chưa có lời giải thích được xác minh, giữ trạng thái từ chối và điều tra. Không rút entry cũ chỉ để “thử đăng nhập xem có đúng máy không”.

### 9.3. Rotation có chuẩn bị tốt hơn reset trust

Một hệ thống có thể phân phối key mới trước, dùng host certificates/CA hoặc cơ chế UpdateHostKeys theo thiết kế.

UpdateHostKeys có thể học thêm key sau một kết nối đã được xác thực và theo các điều kiện của OpenSSH. Nó không làm một key thay đổi bất ngờ tự đáng tin và không thay bootstrap ban đầu.

Bài không triển khai rotation trên server. Chỉ nhận diện rằng một quy trình quản lý chủ động khác với việc xóa known_hosts khi cảnh báo xuất hiện.

### 9.4. Host certificates và SSHFP là mô hình nâng cao riêng

Một raw key pin, host certificate được CA ký và SSHFP với DNS validation có chuỗi tin cậy khác nhau.

Chỉ thấy record SSHFP từ một DNS lookup không đủ chứng minh nó an toàn. Chỉ thấy file `-cert.pub` cũng chưa chứng minh CA/principal/validity đúng với đích.

Nếu client dùng các mô hình đó, cần đọc cấu hình/tài liệu triển khai và có thể cả thời gian validator. Bài lab dùng raw host key đã xác minh, không thêm wildcard CA hoặc bỏ marker revocation.



## 10. Lab kết nối với kho known_hosts riêng

### 10.1. Fixture và phạm vi

Người quản lý chuẩn bị:

~~~text
Client: Ubuntu VM dùng riêng, có OpenSSH client
Server: Ubuntu VM lab có console hypervisor được quản lý
DNS:    ssh.lab.test → 10.96.0.10
Port:   2222
User:   learner
Host key type cho bài: Ed25519
~~~

Các điều kiện:

- Hostname/IP/port thật sự được cấp cho fixture, không trùng dịch vụ khác.
- Client/server hỗ trợ host key type đã chọn theo policy.
- Dịch vụ SSH đang hoạt động, không cần cài hoặc sửa sshd.
- Tài khoản learner và phương thức user authentication đã được chuẩn bị.
- Fingerprint Ed25519 đầy đủ của đúng server/service được xác nhận qua console trước.
- Không có credential trong lệnh, file config hoặc báo cáo.
- Không có forwarding hoặc jump host trong nhánh này.
- Có thư mục riêng để thao tác known_hosts, không dùng kho cá nhân hiện có.

Nếu môi trường không cho Ed25519 theo policy, cần fixture/type khác đã được cấp cùng fingerprint đúng loại. Không bật lại thuật toán bị cấm toàn hệ thống để làm bài giống ví dụ.

Không tự dò port hoặc thử username/password trên máy chưa được giao. Tất cả lệnh kết nối chỉ nhằm endpoint fixture.

### 10.2. Đọc phiên bản và đích

Trên client:

~~~bash
ssh -V
getent ahosts ssh.lab.test
ip -4 route get 10.96.0.10
~~~

Các phép đọc DNS/route không xác minh host key. Chúng giúp phát hiện đích sai trước khi đi sâu hơn.

Trên console server, thực hiện bước fingerprint public key ở mục 4 và ghi dữ liệu tin cậy. Chỉ tiếp tục khi có fingerprint/type/instance liên kết rõ.

### 10.3. Tạo thư mục lab user-owned

Trên Bash của client:

~~~bash
SSH_HK_DIR=$(mktemp -d /var/tmp/ssh-hostkey-lab.XXXXXX)
printf '%s\n' "$SSH_HK_DIR"
stat -c '%U:%G %a %F %n' -- "$SSH_HK_DIR"
~~~

Dừng nếu mktemp lỗi, biến rỗng hoặc kết quả không phải thư mục mới dưới `/var/tmp/ssh-hostkey-lab.*`. Kỳ vọng thuộc user hiện tại và mode 700.

Đặt biến cho các file trong đúng thư mục đó:

~~~bash
SSH_HK_CONFIG="$SSH_HK_DIR/client.conf"
SSH_HK_KNOWN="$SSH_HK_DIR/known_hosts"
SSH_HK_GLOBAL="$SSH_HK_DIR/global_known_hosts.empty"
~~~

Ghi đường dẫn thật vào ghi chú. Các biến không tự tồn tại khi mở terminal mới; cần đặt lại từ đường dẫn lần thử đã xác minh.

Không dùng sudo để tạo các file user-owned này.

### 10.4. Chuẩn bị hai file trust riêng rỗng

Kiểm tra chúng chưa tồn tại, kể cả symlink hỏng:

~~~bash
test ! -e "$SSH_HK_KNOWN"
test ! -L "$SSH_HK_KNOWN"
test ! -e "$SSH_HK_GLOBAL"
test ! -L "$SSH_HK_GLOBAL"
~~~

Chỉ tiếp tục nếu mọi điều kiện đúng:

~~~bash
install -m 600 /dev/null "$SSH_HK_KNOWN"
install -m 600 /dev/null "$SSH_HK_GLOBAL"
stat -c '%U:%G %a %s %F %n' -- "$SSH_HK_KNOWN" "$SSH_HK_GLOBAL"
~~~

Hai file rỗng cô lập kho trust lab khỏi kho cá nhân/system-wide. Chúng không tắt host key checking: unknown host vẫn phải được đối chiếu và chấp nhận theo quy trình.

File global riêng giữ rỗng. Không chép key chưa xác minh vào đó cho dễ kết nối.

### 10.5. Tạo client config riêng

Đích config phải chưa có. Tạo file với here-document từ các biến đường dẫn đã xác minh:

~~~bash
test ! -e "$SSH_HK_CONFIG"
test ! -L "$SSH_HK_CONFIG"
cat > "$SSH_HK_CONFIG" <<EOF
Host lab-hostkey
    HostName ssh.lab.test
    User learner
    Port 2222
    UserKnownHostsFile "$SSH_HK_KNOWN"
    GlobalKnownHostsFile "$SSH_HK_GLOBAL"
    StrictHostKeyChecking ask
    HashKnownHosts yes
    CheckHostIP no
    UpdateHostKeys no
    VerifyHostKeyDNS no
    HostKeyAlgorithms ssh-ed25519
    ForwardAgent no
    ClearAllForwardings yes
    ControlMaster no
    ControlPath none
    ConnectTimeout 5
    ConnectionAttempts 1
    NumberOfPasswordPrompts 1
EOF
chmod 600 -- "$SSH_HK_CONFIG"
cat -- "$SSH_HK_CONFIG"
~~~

Các giá trị là dữ liệu lab đã biết. Here-document chỉ đưa path đã chốt vào file; không chép script tải từ server chưa tin để tạo config.

| Thiết lập | Mục đích |
|---|---|
| File riêng với `-F` | Chọn nguồn client config của bài |
| Known-hosts paths riêng | Kiểm tra, backup và rút thay đổi trong phạm vi nhỏ |
| Ask | Dừng để đối chiếu fingerprint lần đầu |
| HashKnownHosts yes | Minh họa tìm entry hash |
| CheckHostIP no | Quản lý raw key theo hostname/port, không tạo thêm lookup IP trong nhánh này |
| UpdateHostKeys no | Không tự học thêm key type trong bài một key |
| VerifyHostKeyDNS no | Dùng fingerprint console, không trộn chuỗi DNS trust khác |
| HostKeyAlgorithms đã chọn | Cô lập đúng key type fixture |
| Không forwarding/multiplexing | Tạo kết nối mới dễ quan sát |

Đây là config riêng cho bài, không phải template policy sản xuất. Không chép cả block vào Host * của máy đang làm việc.

### 10.6. Đọc effective config

~~~bash
ssh -F "$SSH_HK_CONFIG" -G lab-hostkey
~~~

Đọc tối thiểu hostname, user, port, hai known-hosts paths, stricthostkeychecking, hashknownhosts, hostkeyalgorithms, hostkeyalias nếu có, controlpath và proxycommand/proxyjump nếu có.

Nếu output khác thiết kế, dừng trước kết nối. Không đọc một config rồi chạy lệnh thiếu `-F` và cho rằng nó dùng đúng nguồn.

`-G` đánh giá config rồi in ra, không là bằng chứng server đã được kết nối/xác thực. Với config có Match exec/nguồn động, việc đánh giá có thể chạy logic local; file lab ở đây không có logic đó.

Không công khai output config thật nếu có command, path hoặc thông tin hạ tầng riêng.

### 10.7. Kết nối lần đầu và đối chiếu

~~~bash
ssh -F "$SSH_HK_CONFIG" lab-hostkey
~~~

Khi prompt unknown host xuất hiện:

1. Xác nhận đích/port đúng fixture.
2. Đọc type và fingerprint đầy đủ.
3. So với fingerprint console của đúng instance/service.
4. Chỉ khi khớp hoàn toàn mới chấp nhận theo prompt.
5. Sau bước đó mới thực hiện user authentication theo phương thức lab.

Không dùng yes pipe, không đưa password vào dòng lệnh và không chấp nhận nếu type/fingerprint không khớp.

Nếu khớp nhưng user login bị từ chối, ghi riêng “host identity đã đối chiếu; user authentication chưa đạt”. Đừng xóa key đã xác minh để chữa account permission.

Một prompt có thể hỗ trợ cách xác nhận khác tùy bản client. Đọc giao diện bản cài, không gõ fingerprint placeholder.

### 10.8. Đọc danh tính session sau đăng nhập

Sau khi user authentication thành công, chạy read-only:

~~~bash
id -un
hostname
~~~

Kỳ vọng user/host của fixture. Các dòng hỗ trợ kiểm session nhưng không thay host key trước đó: một server giả có thể in hostname tùy ý.

Kết thúc bằng:

~~~bash
exit
~~~

Không chạy lệnh thay hệ thống hoặc mở tunnel trong bài.

### 10.9. Readback known_hosts

Trên client:

~~~bash
ssh-keygen -F '[ssh.lab.test]:2222' -f "$SSH_HK_KNOWN"
ssh-keygen -F '[ssh.lab.test]:2222' \
  -f "$SSH_HK_KNOWN" > "$SSH_HK_DIR/found-host.txt"
ssh-keygen -lf "$SSH_HK_DIR/found-host.txt" -E sha256
stat -c '%U:%G %a %s %F %n' -- "$SSH_HK_KNOWN"
~~~

Xác nhận entry tìm được dù host field đã hash, type/fingerprint khớp nguồn tin cậy, file đúng path/quyền và global file riêng vẫn rỗng. Không có nhiều entry/type ngoài dự kiến.

Sự hiện diện entry không là bằng chứng độc lập lần đầu đã xác minh đúng. Báo cáo cần giữ nguồn fingerprint và bước đối chiếu.

### 10.10. Kết nối strict ở lần tiếp theo

~~~bash
ssh -F "$SSH_HK_CONFIG" \
  -o StrictHostKeyChecking=yes \
  lab-hostkey 'id -un'
SSH_HK_SECOND_RC=$?
printf 'second_connection_rc=%s\n' "$SSH_HK_SECOND_RC"
~~~

Đây là kết nối mới vì config không dùng master session. Host key pin phù hợp thì không hỏi lại unknown host trong fixture.

Có thể vẫn có prompt user authentication. Không nhầm “không hỏi host key nữa” với “không còn kiểm tra host key”.

Exit code chịu cả kết nối/xác thực/lệnh remote; đọc lỗi nếu khác expected. Không coi mọi nonzero đều là mismatch.

## 11. Nhánh preseed bằng key đã xác minh

Nhánh này thay thế bootstrap tương tác, không cần làm thêm nếu mục tiêu lần đầu đã đạt.

### 11.1. Chuẩn bị candidate riêng

Scan đúng một endpoint như mục 8, tính fingerprint và so nguồn console.

Không thay kho known_hosts đã tốt bằng candidate chưa kiểm. Nếu scan không khớp nguồn, dừng trước khi đưa vào trust.

### 11.2. Kho preseed riêng

Giả sử candidate chỉ chứa đúng entry/type/fingerprint đã xác minh:

~~~bash
SSH_HK_PRESEEDED="$SSH_HK_DIR/known_hosts.preseeded"
test ! -e "$SSH_HK_PRESEEDED"
test ! -L "$SSH_HK_PRESEEDED"
cp -- "$SSH_HK_DIR/candidate.known_hosts" "$SSH_HK_PRESEEDED"
chmod 600 -- "$SSH_HK_PRESEEDED"
ssh-keygen -F '[ssh.lab.test]:2222' -f "$SSH_HK_PRESEEDED"
ssh-keygen -lf "$SSH_HK_PRESEEDED" -E sha256
~~~

Không chép cả candidate nếu có entry/type chưa kiểm. Khi nghi cấu trúc/dữ liệu, dừng thay vì cắt trường bằng lệnh tùy ý.

### 11.3. Kết nối bằng dữ liệu preseeded

~~~bash
ssh -F "$SSH_HK_CONFIG" \
  -o UserKnownHostsFile="$SSH_HK_PRESEEDED" \
  -o StrictHostKeyChecking=yes \
  lab-hostkey 'id -un'
~~~

Command-line option chọn kho preseeded. Global file riêng vẫn rỗng; trust đến từ key đã đối chiếu, không từ bỏ kiểm tra.

Kỳ vọng không có unknown-host prompt cho key đã chuẩn bị. Nếu lỗi khác, phân biệt đúng giai đoạn.

Đây là mô hình hữu ích cho automation: trust được phân phối qua nguồn xác thực trước, rồi strict checking khi chạy. Không thu key chưa xác minh ngay trong job rồi gọi đó là pinning đáng tin.

## 12. Lab xử lý entry cũ trên một bản sao riêng

### 12.1. Không đổi host key server để tạo lỗi

Người quản lý có thể cung cấp public file:

~~~text
/opt/ssh-hostkey-lab/stale.known_hosts
~~~

Contract: đúng một entry cho `[ssh.lab.test]:2222`; Ed25519 hợp lệ về cấu trúc; key khác key server hiện tại; dữ liệu đại diện association cũ; có tình huống rotation/rebuild giả lập và current fingerprint đã xác minh qua console; không có private key/credential.

Không tạo keypair mới, sửa sshd hoặc rotate host key thật. Nếu thiếu fixture stale, phân tích mẫu cảnh báo và ghi “nhánh negative chưa chạy”.

### 12.2. Tạo file thử riêng và backup

~~~bash
SSH_HK_STALE="$SSH_HK_DIR/known_hosts.stale-test"
test ! -e "$SSH_HK_STALE"
test ! -L "$SSH_HK_STALE"
cp -- /opt/ssh-hostkey-lab/stale.known_hosts "$SSH_HK_STALE"
chmod 600 -- "$SSH_HK_STALE"
ssh-keygen -F '[ssh.lab.test]:2222' -f "$SSH_HK_STALE"
ssh-keygen -lf "$SSH_HK_STALE" -E sha256
cp -a -- "$SSH_HK_STALE" "$SSH_HK_DIR/stale-before.known_hosts"
cmp -- "$SSH_HK_STALE" "$SSH_HK_DIR/stale-before.known_hosts"
~~~

Kho chính của bài và kho cá nhân không bị sửa. Backup giữ association cũ làm dữ kiện điều tra.

### 12.3. Quan sát từ chối changed key

~~~bash
ssh -F "$SSH_HK_CONFIG" \
  -o UserKnownHostsFile="$SSH_HK_STALE" \
  -o StrictHostKeyChecking=yes \
  -o BatchMode=yes \
  lab-hostkey 'id -un'
SSH_HK_CHANGED_RC=$?
printf 'changed_key_probe_rc=%s\n' "$SSH_HK_CHANGED_RC"
~~~

Kỳ vọng cảnh báo key không khớp và không tới user authentication thành công. Đây là kết quả negative mong muốn, không là lý do bỏ strict.

BatchMode tránh prompt credential ngoài ý muốn; nó không thay host verification. Đọc lỗi để chắc không phải timeout/account.

### 12.4. Điều tra trước cập nhật

Xác minh lại current key, instance/port và lý do association cũ khác bằng nguồn console/manifest.

Lab mô phỏng đã có xác nhận current key và phạm vi thay đổi. Ở hệ thật, nếu thiếu bằng chứng này, **dừng tại đây** và giữ cảnh báo.

Chỉ sau xác minh, rút identity cũ khỏi đúng stale-test:

~~~bash
ssh-keygen -R '[ssh.lab.test]:2222' -f "$SSH_HK_STALE"
ssh-keygen -F '[ssh.lab.test]:2222' -f "$SSH_HK_STALE"
~~~

Không thấy entry sau -R là expected ở file một identity. Nó chưa thêm key mới và chưa xác thực server.

### 12.5. Thêm key hiện tại đã xác minh

~~~bash
ssh -F "$SSH_HK_CONFIG" \
  -o UserKnownHostsFile="$SSH_HK_STALE" \
  -o StrictHostKeyChecking=ask \
  lab-hostkey 'id -un'
~~~

So fingerprint prompt với nguồn current rồi mới chấp nhận/user authentication. Đây là quyết định tin cậy mới có bằng chứng, không phải thao tác xóa cache vô hại.

Đọc lại:

~~~bash
ssh-keygen -F '[ssh.lab.test]:2222' -f "$SSH_HK_STALE"
ssh-keygen -lf "$SSH_HK_STALE" -E sha256
~~~

Có thể kết nối mới với strict yes để xác nhận association cập nhật. Giữ backup cũ làm dữ kiện, không phục hồi association sai vào kho active chỉ để “rollback”.

### 12.6. Giới hạn mô phỏng

Stale-test chứng minh client phát hiện/từ chối association không khớp trong điều kiện lab. Nó không chứng minh mạng đang bị tấn công thật hoặc rotation server đã được triển khai.

Bài không thay host key server, nên không có bước restore server key/restart sshd sau lab.



## 13. Chẩn đoán theo giai đoạn kết nối

### 13.1. Viết đích thật trước khi sửa trust

Ghi:

~~~text
Lệnh/alias:
User local và remote:
HostName effective:
Port:
HostKeyAlias nếu có:
Địa chỉ thật được kết nối:
ProxyJump/ProxyCommand nếu có:
UserKnownHostsFile:
GlobalKnownHostsFile hoặc nguồn trust khác:
Key type thương lượng:
Fingerprint được trình bày:
Thông báo lỗi và thời điểm:
~~~

Một lệnh trong CI, container hoặc sudo có thể khác terminal cá nhân dù cùng gõ hostname. Phải gắn dữ liệu với đúng process/môi trường, không dump mọi config/token vào báo cáo.

### 13.2. Debug vừa đủ

Trên endpoint lab:

~~~bash
ssh -F "$SSH_HK_CONFIG" -v \
  -o StrictHostKeyChecking=yes \
  lab-hostkey 'id -un'
~~~

Đọc phần config, đích kết nối, server host key, nguồn known-hosts và authentication stage. Nhiều dòng debug chỉ mô tả negotiation, không phải lỗi.

Debug có thể tiết lộ username, địa chỉ, path, fingerprint hoặc identity filename. Chỉ trích phần cần thiết; không công khai log dài của máy thật.

Không dùng -vvv khi -v và thông báo đã đủ. Không bật debug server trên production để giải một alias client sai.

### 13.3. Bảng phân biệt lỗi

| Triệu chứng | Điều đã/chưa đạt | Đọc tiếp |
|---|---|---|
| Could not resolve hostname | Chưa tìm được đích theo client | HostName/alias/DNS/config |
| Connection timed out | Chưa có phiên SSH cần thiết | Route, firewall, port và endpoint |
| Connection refused | Đích từ chối TCP ở điều kiện đó | Đúng port/dịch vụ/listener theo quyền |
| No matching host key type | Negotiation/policy chưa thống nhất | Capabilities và type được phép |
| Authenticity cannot be established | Key chưa được tin trong nguồn đang dùng | Fingerprint/type, lookup identity, nguồn xác minh |
| Remote host identification has changed | Xung đột với trust đã lưu | Entry cũ, key mới và thay đổi được xác nhận |
| Host key verification failed | Bước server identity chưa đạt | Lỗi trước đó, strict mode, path/quyền/entry |
| Permission denied | Có thể qua host verification nhưng user auth chưa đạt | User, method và account policy |
| Too many authentication failures | Có thể liên quan nhiều identity attempts | Identity selection/agent và policy |
| Known-hosts file không ghi được | Không lưu được trust | Owner/path/type; không dùng sudo để né |
| Không hỏi lại nhưng entry không thấy | Có thể dùng nguồn khác/master session | Global trust, CA, effective config, multiplexing |
| Đúng IP nhưng mismatch | Key identity vẫn khác dữ liệu pin | IP tái cấp, NAT, rebuild hoặc can thiệp |
| User login được nhưng key chưa so nguồn độc lập | User auth không sửa bootstrap trust | Nguồn và quyết định đã chấp nhận |

Đọc thông báo bản client và dữ liệu thực tế. Không gán mọi lỗi cuối command cho known_hosts.

### 13.4. Không sửa thuật toán như cách bỏ mismatch

Lỗi không có thuật toán chung khác với key khác key đã tin. Bật một thuật toán cũ có thể không chữa nguyên nhân và làm thay policy mật mã.

Không thêm option nới negotiation lấy từ mạng vào mọi Host. Nếu hệ legacy được phân công xử lý, cần xác nhận identity, ràng buộc và kế hoạch nâng cấp riêng.

RSA key type và một thuật toán chữ ký cụ thể cũng không hoàn toàn đồng nhất. Không xóa RSA key chỉ vì thấy tên thuật toán có chữ rsa trong thông báo.

Bài không đưa cấu hình legacy để bỏ kiểm tra.

### 13.5. Ca A — alias trỏ sai port

~~~text
Người học nghĩ port là 2222.
Effective config dùng port 22.
Port 22 là service trên instance khác sau NAT.
Fingerprint khác nguồn console của port 2222.
~~~

Chưa kết nối đúng service được cấp. Không rút entry port 22 hoặc tin key mới để đi tiếp.

Sửa client alias/port theo quyền, đọc -G rồi thử đúng fixture. Giữ trust của dịch vụ khác nguyên trạng.

### 13.6. Ca B — tên và IP là hai lookup identity

~~~text
ssh.lab.test:2222 đã được pin.
Người học chuyển sang 10.96.0.10:2222.
Client coi identity mới chưa biết trong cấu hình hiện tại.
Fingerprint cùng type khớp manifest của đúng instance.
~~~

Đây không tự là changed-key event của cùng lookup name. Cần xác minh IP liên kết đúng instance/port và quyết định quản lý identity theo policy.

Có thể bổ sung trust cho IP sau xác minh hoặc tiếp tục dùng tên đã quản lý. Không chép key sang mọi IP cùng subnet.

Giống fingerprint hỗ trợ liên kết nhưng không tự cấp quyền đăng nhập tới đích ngoài phạm vi.

### 13.7. Ca C — entry hash không thấy bằng tìm chuỗi

~~~text
Tìm tên rõ không có kết quả.
ssh-keygen -F đúng host/port tìm được entry hash.
Fingerprint entry khớp server đã xác minh.
~~~

Entry có tồn tại; tìm chuỗi không xử lý host hash như công cụ lookup. Không xóa file vì tưởng client không lưu được tên.

Dùng -F để lookup, -l cho fingerprint và đọc đúng path client sử dụng.

### 13.8. Ca D — login bị từ chối sau host đã khớp

~~~text
Debug xác nhận host key khớp entry tin cậy.
Client tới user authentication.
Server trả Permission denied.
~~~

Kiểm account, remote user, method, key selection hoặc policy theo quyền. Không xóa known_hosts; nó đang hoàn thành phần xác minh host.

Không mở password auth hoặc thêm authorized_keys ngoài phạm vi bài để ép đăng nhập.

### 13.9. Ca E — cảnh báo sau rebuild đã xác minh

~~~text
Có ghi nhận rebuild đúng instance/service.
Console tin cậy cho current fingerprint.
Fingerprint trình bày khớp nguồn mới.
Entry cũ thuộc đúng identity, có backup.
~~~

Có cơ sở cập nhật association: rút đúng identity trong file được sở hữu, thêm key mới đã xác minh và kết nối strict.

Giữ fingerprint cũ/mới và lý do. Không gọi mọi cảnh báo sau rebuild là vô hại. Nếu nguồn không khớp, điều kiện cập nhật không còn đạt.

## 14. Quản lý trust bền vững và kết thúc lab

### 14.1. Inventory key không cần private key

Inventory có thể ghi identity, type, fingerprint, nguồn phân phối, owner, vòng đời và phạm vi. Không cần host private key để client xác minh.

Backup host private key để phục hồi server là quy trình secret riêng. Bài không thu hoặc sao lưu nó.

Không chia sẻ một host private key cho nhiều máy chỉ để tránh prompt khi chưa có mô hình identity được thiết kế. Không clone image giữ key cũ rồi mặc định từng instance có danh tính riêng.

### 14.2. Automation cần bootstrap trust rõ

Job không tương tác thường cần kho trust/CA được chuẩn bị trước qua nguồn xác thực. Strict checking sau đó giúp dừng khi identity không mong muốn xuất hiện.

Pipeline scan-ngay-tin-ngay chỉ tự động nhận key từ mạng. Accept-new mọi host cũng không là đối chiếu độc lập. Phải ghi rõ mô hình bootstrap đã chọn.

Không đưa quyết định chấp nhận key mới vào regex nhìn cảnh báo. Khi mismatch, dừng để quy trình quản lý xác minh và cập nhật đúng nguồn.

### 14.3. Jump host không thay identity đích

ProxyJump có ít nhất danh tính jump host và target cần quản lý. Tin jump không tự làm mọi target phía sau đáng tin.

Config target không mặc nhiên áp mọi thiết lập cho jump host. Cần trust/config của từng chặng đúng identity.

Bài không mở jump/tunnel; đây là giới hạn khi áp kiến thức vào hạ tầng nhiều tầng.

### 14.4. ControlMaster có thể làm phép thử khó đọc

Một session mới có thể dùng lại kết nối master đã xác thực trước. Khi đó chưa quan sát handshake host key mới như kỳ vọng.

Lab dùng ControlPath none. Trên máy thật, không xóa socket hoặc giết mọi master session; xác định đúng phiên và quyền sở hữu.

Một kết nối cũ còn mở sau rotation không chứng minh kết nối mới sẽ tin key hiện tại.

### 14.5. Không rollback về association đã xác nhận sai

Backup giữ bằng chứng và hỗ trợ phục hồi thao tác file nhầm. Nhưng nếu key cũ bị thu hồi hoặc không còn thuộc identity hiện tại, chép backup cũ active có thể tái tin dữ liệu sai.

Hoàn nguyên thao tác file và phục hồi danh tính server là hai việc khác. Quyết định theo trạng thái trust hiện tại, không chỉ byte trước thay đổi.

Trong stale-test, giữ backup offline, không dùng nó làm kho active tiếp theo.

### 14.6. Kết thúc workspace lab

Bài chỉ thay thư mục user-owned mới và dùng config riêng; không sửa sshd, firewall hoặc kho cá nhân.

Kết thúc bằng việc đóng session, xác nhận không có forwarding/master job của bài, ghi kết quả/path, giữ hoặc dọn dữ liệu đúng quy định. Không đưa config lab vào Host * ngoài ý muốn.

Không cần xóa known_hosts cá nhân để dọn bài. Nếu giữ config riêng, kiểm tra lại khi vòng đời server thay đổi.

Bài không yêu cầu rm đệ quy. Nếu dọn sau, xác minh đường dẫn tuyệt đối đúng thư mục mktemp của lần thử và không có dữ liệu khác; không dùng wildcard bao nhiều phiên.

## 15. Bài tập tự kiểm tra

Làm trước khi xem phần hướng dẫn trả lời ở mục 16.

### Bài 1. Hai hướng xác minh

Phân biệt host key và user key. Server chấp nhận user key có thay việc client xác minh server không? Authorized_keys có cùng vai trò known_hosts không?

### Bài 2. Nguồn fingerprint

Bạn chấp nhận key chưa kiểm ở lần đầu, rồi đọc fingerprint trong chính phiên đó và thấy giống prompt. Vì sao chưa có xác minh độc lập? Nêu nguồn phù hợp hơn trong lab.

### Bài 3. Cùng type và format

Manifest cho Ed25519 SHA256, prompt lại trình bày RSA. Có nên chấp nhận vì cùng server name không? Cần làm gì?

### Bài 4. TOFU

Giải thích lợi ích/giới hạn của TOFU. Nếu lần đầu nhận key giả mà chưa đối chiếu, lần sau không cảnh báo có chứng minh host thật không?

### Bài 5. Strict modes

Phân biệt yes, ask và accept-new. Vì sao accept-new không chữa cảnh báo changed host key?

### Bài 6. Port và identity

Viết lookup string cho ssh.lab.test port 2222 dùng với -F/-R. Entry port 22 có đủ chứng minh service 2222 đáng tin không?

### Bài 7. Alias

Block Host là lab-hostkey nhưng HostName là ssh.lab.test. Vì sao tìm alias trong file có thể không ra? HostKeyAlias thay câu hỏi gì?

### Bài 8. Hostname hash

Field bắt đầu `|1|...` có nghĩa public key đã mã hóa để chỉ user giải được không? Dùng công cụ nào thay tìm tên rõ?

### Bài 9. Scan

Script scan rồi append ngay vào known_hosts, sau đó dùng strict yes. Còn thiếu gì? Strict yes bảo đảm và chưa bảo đảm điều gì?

### Bài 10. Changed key sau rebuild

Chỉ có lời nói “vừa reinstall nên chắc đúng”, chưa có nguồn fingerprint. Có nên -R và thử password không? Cần dữ kiện nào?

### Bài 11. Phạm vi -R

File có ba type cho cùng host/port. -R chỉ xóa type đang cảnh báo hay phạm vi rộng hơn? Vì sao backup và đọc -F trước?

### Bài 12. Global file

Cảnh báo trỏ /etc/ssh/ssh_known_hosts do quản trị viên quản lý. Có nên sudo xóa dòng theo số báo lỗi không? Nêu hướng xử lý.

### Bài 13. Login failure

Host key khớp trust; sau đó Permission denied. Xóa known_hosts có chữa đúng nguyên nhân không? Nêu ba nhóm kiểm user auth.

### Bài 14. Đúng IP, sai key

IP khớp inventory nhưng key khác. Nêu ba nguyên nhân, gồm ít nhất một thay đổi hạ tầng hợp lệ và một tình huống không đáng tin.

### Bài 15. Không hỏi lại

Kết nối thứ hai không hỏi key có nghĩa không kiểm tra key nữa không? Cần đọc gì để biết nguồn trust?

### Bài 16. Multiplexing

Lần gọi mới dùng master connection. Vì sao chưa chắc kiểm được key ở handshake mới? Lab giới hạn thế nào?

### Bài 17. Cập nhật và backup

Sau rotation đã xác minh, có nên chép backup key cũ active để rollback không? Backup còn vai trò gì?

### Bài 18. Báo cáo giới hạn

Lập ma trận first-connect, strict reconnect và stale-key test. Nêu ba điều chưa được chứng minh về hệ SSH thật dù các ca đạt expected.

## 16. Hướng dẫn trả lời — phần tự đối chiếu riêng

### Đáp án bài 1

Host key phục vụ identity server khi client xác minh; user key phục vụ identity tài khoản trong public-key authentication của server.

Authorized_keys là nguồn cho user authentication/authorization theo server; known_hosts là kho trust host của client. User key được nhận không chứng minh client đã tới đúng server.

Chỉ cần public host key/fingerprint phù hợp cho bài, không sao chép private host key.

### Đáp án bài 2

Bạn đang hỏi lại chính bên chưa xác minh. Một phía giả có thể trình bày key và tự trả fingerprint của key đó; nhất quán nội bộ không chứng minh đúng instance.

Dùng console hypervisor đã xác thực đúng VM, đọc public key mà service thật dùng và gắn fingerprint với host/port. Manifest được phân phối tin cậy cũng có thể phù hợp.

### Đáp án bài 3

Không so hai type như cùng dữ liệu. Lấy fingerprint đúng type đang thương lượng hoặc dùng fixture/policy đã xác nhận tương ứng.

Server nhiều type là bình thường. Không tự tin type khác vì cùng hostname; cũng không kết luận tấn công khi chưa xem negotiation và nguồn quản lý.

### Đáp án bài 4

TOFU lưu key được chấp nhận ở lần đầu và giúp phát hiện thay đổi về sau. Bootstrap chưa được đối chiếu độc lập thì lần đầu vẫn có thể sai.

Lần hai không cảnh báo chỉ chứng minh phù hợp association đã tin theo nguồn/điều kiện hiện có. Nó không biến key giả đầu tiên thành identity thật.

### Đáp án bài 5

Yes cần trust đã chuẩn bị và không tự thêm unknown. Ask cho người vận hành đối chiếu trước chấp nhận unknown. Accept-new tự thêm unknown nhưng không cho changed key theo cơ chế đó.

Changed key mâu thuẫn trust cũ, cần điều tra/cập nhật có xác minh. Đổi mode không tạo bằng chứng identity.

### Đáp án bài 6

~~~text
[ssh.lab.test]:2222
~~~

Truyền trong dấu nháy cho shell. Hai port có thể là hai service/instance khác nhau, nên không gộp trust từ cùng hostname.

Có HostKeyAlias hoặc lookup khác thì theo effective config, không áp mẫu mù quáng.

### Đáp án bài 7

Host alias chọn block; HostName là đích và thường là tên liên quan lookup khi không có override khác. Tên gõ và tên lưu không buộc trùng.

HostKeyAlias chỉ định identity khác cho database/certificate validation theo option. Nó cần quản lý nhất quán, không là cách đổi tên để né mismatch.

### Đáp án bài 8

Không. Đây là hash hostname/address, không mã hóa toàn public key và không bảo vệ file khỏi người có quyền sửa.

Dùng ssh-keygen -F với lookup identity và đúng file, rồi -l cho fingerprint. Hash giảm tên rõ, không thay xác minh server.

### Đáp án bài 9

Thiếu đối chiếu key thu được với nguồn độc lập hoặc trust chain phù hợp đã thiết kế.

Strict yes ép dùng dữ liệu đã chuẩn bị, nhưng không chứng minh dữ liệu lấy không xác thực từ mạng là đúng. Cần candidate riêng và xác minh host/type/fingerprint trước khi tin.

### Đáp án bài 10

Không. Cần đúng instance/service/port, thay đổi hạ tầng được xác nhận, current fingerprint/type từ nguồn tin cậy và entry/path cũ client đang dùng.

Nếu nguồn thiếu hoặc không khớp, giữ cảnh báo và dừng. Khi đủ bằng chứng mới backup, cập nhật đúng identity và kết nối strict.

### Đáp án bài 11

-R rút mọi key thuộc identity trong file đó theo công cụ, không chỉ type ở cảnh báo. Nó còn hỗ trợ entry hash.

-F giúp hiểu type/marker/association; backup giữ dữ kiện và hỗ trợ thao tác nhầm. File hết entry chưa có nghĩa trust mới được xác thực.

### Đáp án bài 12

Không tự sudo sửa nguồn của quản trị viên. Giữ path/entry/fingerprint và xác minh thay đổi với chủ quản lý để cập nhật đúng nguồn.

Số dòng không là identity ổn định. Không xóa theo thông báo cũ khi file có thể đã đổi.

### Đáp án bài 13

Không. Host verification đã đạt nên xóa trust không chữa user authentication.

Kiểm remote user/account state, phương thức server cho phép, key/agent selection hoặc quyền/policy authorized_keys theo phạm vi. Không thay access policy server ngoài bài.

### Đáp án bài 14

Có thể IP tái cấp sau rebuild, NAT/load balancer trỏ backend khác, client sai port/alias hoặc có can thiệp/giả mạo.

Đúng IP không thay identity key. Cần nguồn liên kết current key với đúng dịch vụ, không chỉ DNS lookup.

### Đáp án bài 15

Không. Client có thể vẫn kiểm key khớp mà không hỏi lại.

Xem effective paths/CA/nguồn khác, entry/fingerprint và debug phù hợp. Kiểm multiplexing/master session. Không prompt không đồng nghĩa không xác minh.

### Đáp án bài 16

Master đã có handshake trước; session ghép vào không nhất thiết nhận key qua TCP/SSH handshake mới.

Lab đặt ControlMaster no và ControlPath none. Trên hệ thật không giết mọi master session có thể thuộc công việc khác.

### Đáp án bài 17

Nếu key cũ thu hồi hoặc không còn đúng identity, chép active lại có thể tái tin dữ liệu sai. File giống bản cũ không tự là trust hiện tại đúng.

Backup giữ bằng chứng, hỗ trợ điều tra và khôi phục thao tác nhầm khi có thể xác minh. Quyết định trust phải theo nguồn hiện tại.

### Đáp án bài 18

| Phép thử | Expected | Bằng chứng |
|---|---|---|
| First connect | Chỉ chấp nhận key khớp | Console/manifest, type/fingerprint, host/port |
| Strict reconnect | Kiểm key pin, không cần unknown prompt | Paths, -F/-l, kết nối mới |
| Stale negative | Từ chối association không khớp | Đúng stale file, cảnh báo key, không auth thành công |
| Cập nhật hợp lệ | Tin current key đúng nguồn | Backup, xác minh thay đổi, -R/readback, strict test |

Chưa kiểm toàn bộ user auth, server hardening, CA/SSHFP, rotation thật, jump hoặc mọi backend. Host sở hữu key đã tin cũng chưa chứng minh server không bị compromise.

Bài kiểm host verification trong fixture, không là đánh giá an toàn toàn dịch vụ SSH.

## 17. Mẫu báo cáo kết nối và quản lý host key

~~~text
Mục tiêu:
  Endpoint/user/port được phép:
  Key type:
  Kho trust của bài:

Nguồn xác minh:
  Instance/service identity:
  Console/manifest/kênh tin cậy:
  Fingerprint format và đầy đủ:
  Thời điểm:
  Nguồn xác nhận thay đổi:
  Không có private key/password trong báo cáo:

Client:
  Ubuntu/OpenSSH:
  Config path:
  Host alias và HostName effective:
  HostKeyAlias nếu có:
  UserKnownHostsFile:
  GlobalKnownHostsFile/nguồn khác:
  Strict mode:
  Multiplexing/forwarding:

Kết quả:
  DNS/route:
  First fingerprint khớp hay không:
  Host trust đã ghi:
  User auth: đạt/chưa đạt:
  Readback -F/-l:
  Strict reconnect:
  Scan candidate đã xác minh hay chưa:
  Stale negative: đã/chưa làm:
  Lỗi đúng giai đoạn:

Nếu cập nhật:
  Entry cũ/type/fingerprint:
  Key mới/type/fingerprint:
  Lý do đã xác minh:
  Backup:
  Identity/file đã rút:
  Readback và strict test mới:

Trạng thái cuối:
  Session lab đã đóng:
  File được giữ:
  Không sửa kho cá nhân/system-wide:
  Không đổi sshd/host key server:
  Giới hạn và nhánh chưa làm:
~~~

Tin cậy SSH cần liên kết rõ giữa server identity và public key từ nguồn đã xác minh. Known_hosts giữ liên kết đó qua các lần kết nối; thay liên kết cần bằng chứng mới và phạm vi chỉnh sửa có thể đọc lại.

