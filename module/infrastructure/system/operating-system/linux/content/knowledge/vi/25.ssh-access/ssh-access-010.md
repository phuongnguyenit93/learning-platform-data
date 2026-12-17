# Chẩn đoán lỗi kết nối, host key và xác thực bằng chế độ verbose

## 1. Đọc kết nối theo giai đoạn

Một lệnh SSH có thể thất bại vì alias trỏ sai port, DNS chưa trả địa chỉ, TCP không tới được server, không có thuật toán chung, host key khác dữ liệu đã tin, user key không được gửi hoặc account không được phép.

Tất cả có thể kết thúc bằng một command không thành công. Vì vậy, bước đầu không phải “sửa SSH”, mà là xác định **giai đoạn cuối đã có bằng chứng đạt** và **giai đoạn đầu chưa đạt**.

Sau bài này, bạn có thể:

1. Dùng -v, -vv, -vvv với mục tiêu và phạm vi log rõ ràng.
2. Đọc effective client config bằng ssh -G trước khi thử mạng.
3. Phân biệt DNS, TCP, SSH negotiation, host verification, user authentication và session.
4. Đọc hành trình user key từ được cấu hình tới được offer, ký và xác thực.
5. Nhận diện lỗi agent, quá nhiều identity, BatchMode và chuỗi nhiều method.
6. Đối chiếu client debug với server journal và sshd -T -C theo context.
7. Thử ca positive/negative hữu hạn trong lab mà không nới kiểm tra.
8. Viết kết luận đúng giới hạn và chọn một thay đổi có thể kiểm chứng.

Bài dùng OpenSSH trên Ubuntu. Output minh họa đã rút gọn, thay hostname/fingerprint bằng dữ liệu mô phỏng; chúng không phải log được thu từ máy của bạn và không cần khớp từng ký tự với mọi phiên bản.

Bài không tắt host key checking, không bật thuật toán legacy để né lỗi, không sửa sshd/firewall hoặc account để tạo thất bại. Những thay đổi khắc phục thật phải được quyết định từ bằng chứng và phạm vi quản lý cụ thể.

## 2. Mô hình kết nối và câu hỏi ở từng lớp

### 2.1. Timeline khái quát

~~~text
A. Đọc command và cấu hình client
  ↓
B. Xác định đích: alias → hostname → địa chỉ, port, jump/proxy nếu có
  ↓
C. Kết nối transport/TCP tới chặng cần thiết
  ↓
D. Trao đổi banner, key exchange và thuật toán
  ↓
E. Xác minh host identity theo nguồn trust
  ↓
F. User authentication theo methods/policy
  ↓
G. Mở session/channel, PTY/command/subsystem
  ↓
H. Lệnh remote chạy và kết thúc
~~~

Trong một cấu hình jump/multiplexing, timeline có thể lồng nhiều chặng hoặc tái sử dụng kết nối đã có. Không áp sơ đồ một kết nối trực tiếp để đọc mọi trường hợp mà không kiểm nguồn config.

### 2.2. Bằng chứng có tính cục bộ

| Dòng/nhóm dữ liệu | Có thể chứng minh | Chưa chứng minh |
|---|---|---|
| Đọc đúng config/Host block | Client đã chọn nguồn/điều kiện đó | Đích mạng tồn tại |
| Đang kết nối tới IP/port | Client đang thử đích đó | TCP đã thành công |
| TCP connection established | Đã thiết lập kết nối ở bước đó | Đã tới đúng SSH server đáng tin |
| Có SSH version/banner | Có phía nói một phần giao thức SSH | Danh tính host đã được xác minh |
| Host key khớp nguồn trust | Điều kiện host verification đã đạt theo mô hình đó | User được phép đăng nhập |
| Offer user key | Client thử identity đó | Server đã xác thực chữ ký thành công |
| Authentication completed | Đã hoàn thành user authentication | Command/PTY/subsystem đã được phép |
| Command trả exit status | Có kết quả command theo session đó | Mọi chức năng SSH đều đạt |

Cụm “đã kết nối” cần ghi rõ là TCP, xác thực hay session. Một từ mơ hồ dễ dẫn tới sửa nhầm lớp.

### 2.3. Chọn một giả thuyết cho mỗi phép thử

Ví dụ câu hỏi tốt:

~~~text
Alias diag-ok có thực sự dùng user learner, port 2222 và key lab không?
TCP tới endpoint được cấp có thành công không?
Host key hiện được trình bày có khớp kho pin đã xác minh không?
Client có offer đúng user key không?
Server có yêu cầu phương thức thứ hai sau publickey không?
Command remote có chạy dù nó trả exit code khác 0 không?
~~~

Không thay cùng lúc user, port, key, host checking và thuật toán rồi gọi một lần login thành công là đã tìm nguyên nhân.

## 3. Verbose cung cấp gì?

### 3.1. Các mức -v

~~~bash
ssh -v user@host
ssh -vv user@host
ssh -vvv user@host
~~~

Đây là cú pháp minh họa; chỉ dùng với endpoint được cấp. Tối đa ba mức theo OpenSSH, giúp tăng chi tiết về cấu hình, negotiation, authentication và channel.

Bắt đầu ở -v khi câu hỏi ở mức giai đoạn. Tăng mức khi cần chi tiết chưa có, không vì số v nhiều hơn luôn tốt hơn.

Verbose chỉ tăng khả năng quan sát phía client. Nó không tự bật debug server, không đổi policy và không giải mã toàn bộ thông tin bí mật phía server. Các option client được mô tả tại [ssh(1)](https://man.openbsd.org/ssh).

### 3.2. Debug line không phải lỗi

Prefix như debug1/debug2/debug3 cho biết mức log, không phải severity tương ứng. Một dòng “không tìm thấy file identity mặc định” có thể bình thường nếu client sẽ dùng một identity khác.

Ngược lại, dòng cuối “connection closed” thường quá chung để giải thích nguyên nhân. Cần đọc vài mốc trước nó và đối chiếu server.

Đọc timeline liên tục trước khi lọc. Nếu chỉ tìm chữ error, bạn có thể bỏ mất một dấu hiệu source config hoặc partial success quan trọng.

### 3.3. Lưu log riêng với -E

Ví dụ trong thư mục lab đã tạo:

~~~bash
ssh -v -E "$SSH_DIAG_DIR/positive.debug.log" \
  -F "$SSH_DIAG_CONFIG" diag-ok 'id -un'
SSH_DIAG_RC=$?
printf 'ssh_rc=%s\n' "$SSH_DIAG_RC"
~~~

-E ghi debug theo cơ chế append của client. Không tái dùng cùng log cho nhiều ca rồi quên ranh giới giữa chúng. Dùng tên mới cho mỗi lần hoặc ghi thời gian/bản thử tường minh.

-E không có nghĩa mọi stdout/stderr ứng dụng đều nằm trong file debug. Command output, prompt và lỗi khác cần được thu theo mục tiêu, không tự giả định một file là bản ghi đầy đủ của phiên.

Không tạo pipeline qua tee rồi vô tình lấy exit code của tee làm exit code ssh. Trong mẫu, gán $? ngay sau ssh, trước mọi lệnh khác.

### 3.4. Exit status không phân loại lỗi một mình

SSH có thể trả exit status của remote command; lỗi SSH thường dùng 255. Nhưng một command remote cũng có thể tự trả 255, nên con số đơn lẻ không xác định chắc giai đoạn.

Ví dụ:

~~~text
Authenticated → Sending command → Exit status 7
~~~

có thể là command remote cố ý thất bại, không phải public-key authentication thất bại.

Luôn ghi cả command, các mốc cuối và exit code. Với remote command đáng tin có mã expected đã biết, phép so mới có ý nghĩa.

### 3.5. Log chứa dữ liệu cần bảo vệ

Dù không phải bản dump private key, debug có thể lộ:

- User, host/IP/port, jump topology.
- Đường dẫn file, fingerprint, key/certificate identity.
- Command remote và các tham số.
- Môi trường hoặc dữ liệu do chương trình phụ/ProxyCommand in ra.
- Thông tin account, policy hoặc backend khi được đối chiếu log server.

Không đưa password/token/passphrase vào command để “tiện debug”. Không chép private key, keytab, cookie hay mã OTP vào báo cáo.

Tạo directory riêng mode 700, log mode hạn chế và chỉ trích phần cần thiết đã che. Việc che bớt một screenshot không bảo đảm file log gốc hoặc shell history không có dữ liệu.

### 3.6. Không thu debug quá rộng

Một thử hữu hạn với command read-only thường đủ cho bài. Không lặp hàng chục lần vào account thật, không quét user/port và không giữ verbose trên workload nhạy cảm lâu hơn cần thiết.

Nếu có lockout/rate limit/MFA, cần tài khoản thử và quy trình riêng. Một loạt retry có thể tự tạo triệu chứng mới khiến kết luận sai.

## 4. Effective client config trước khi kiểm mạng

### 4.1. Phiên bản và command thật

~~~bash
ssh -V
command -v ssh
~~~

Xác nhận đang dùng client nào, user local nào và chạy trực tiếp hay qua wrapper. Một terminal trên Windows, WSL, container hoặc CI có thể dùng binary và kho config khác Ubuntu host.

Bài dùng Ubuntu VM với OpenSSH đã có. Không cài/nâng cấp client giữa lần thử để output giống tài liệu latest.

### 4.2. Đọc config bằng -G

~~~bash
ssh -G diag-ok
~~~

-G in cấu hình sau các điều kiện client phù hợp rồi thoát. Nó không xác minh server hoặc test login.

Config có Match exec có thể chạy logic local khi đánh giá. Vì vậy “không kết nối” không đồng nghĩa mọi config tùy ý đều chỉ là dữ liệu thụ động. Lab dùng config riêng không có command động.

Đọc tối thiểu:

~~~text
hostname, user, port, addressfamily
identityfile, certificatefile, identitiesonly, identityagent
userknownhostsfile, globalknownhostsfile
stricthostkeychecking, hostkeyalias
proxyjump/proxycommand
controlmaster, controlpath
preferredauthentications, batchmode
connecttimeout, connectionattempts
~~~

### 4.3. -F cô lập nguồn theo chủ đích, không dùng mù

~~~bash
ssh -F /path/to/lab-client.conf -G diag-ok
~~~

Một file -F riêng thay nguồn client theo cơ chế OpenSSH và có ảnh hưởng tới việc đọc config system-wide. Đó là lý do lab dễ kiểm, nhưng cũng có thể bỏ một ProxyJump, trust setting hoặc identity policy cần có ở môi trường thật.

Không dùng -F với một file trống để “sửa” lỗi rồi tuyên bố cấu hình công việc đã đúng. Hãy so effective config của trường hợp gốc và trường hợp kiểm soát, ghi biến nào đã khác.

### 4.4. Đọc thứ tự thay vì đoán file cuối thắng

Với nhiều setting client, giá trị đầu được chọn có vai trò quyết định theo semantics OpenSSH. IdentityFile là ví dụ có thể tích lũy nhiều identity thay vì một override đơn giản.

Vì vậy thêm -i vào một lệnh có nhiều IdentityFile không tự chứng minh chỉ một key được dùng. Đọc -G và log identity selection.

Các quy tắc client được trình bày tại [ssh_config(5)](https://man.openbsd.org/ssh_config). Đối chiếu man bản cài vì option mới và default có thể khác.

### 4.5. Multiplexing thay timeline

Nếu client dùng master connection, một lần gọi mới có thể không làm lại DNS/TCP/KEX/authentication như bạn mong quan sát. Nó có thể mở một channel trên kết nối cũ.

Lab đặt ControlPath none để tạo kết nối mới. Trên máy thật, không xóa socket/kill mọi master session của công việc khác. Xác định đúng connection cần thử và ghi rõ bạn đang kiểm handshake mới hay session tái sử dụng.



## 5. Lỗi trước và trong kết nối TCP

### 5.1. Config có thể lỗi trước khi hỏi mạng

Unknown option, bad configuration hoặc không đọc được file có thể xảy ra trước khi có kết nối tới server. Đọc path/dòng lỗi và phân biệt ssh_config client với sshd_config server.

Alias không khớp Host block có thể bị coi là hostname thật. Vì vậy “could not resolve hostname” đôi khi do alias sai, không phải DNS server hỏng.

### 5.2. DNS/NSS và đích effective

Trên client fixture:

~~~bash
getent ahosts verbose.lab.test
resolvectl query verbose.lab.test
~~~

Chỉ dùng resolvectl nếu máy dùng dịch vụ đó. Getent/resolvectl kiểm các đường liên quan nhưng không đại diện mọi client hoặc mọi phía của một jump chain.

Đối chiếu IP debug đang thử với IP được cấp. Có A/AAAA chưa có nghĩa cả hai family đều tới được SSH.

Các nguyên nhân có thể gồm HostName sai, thiếu VPN/search DNS, NSS/hosts khác giữa runtime, DNS lookup diễn ra ở jump host hoặc resolver không hoạt động. Không đổi DNS toàn máy trước khi biết tên cần resolve ở phía nào.

### 5.3. Phân loại lỗi transport

| Lỗi | Diễn giải cẩn thận | Chưa được suy ra |
|---|---|---|
| Timeout trước TCP | Không hoàn tất kết nối trong điều kiện thử | Chắc chắn server tắt/password sai |
| Refused | Có từ chối TCP ở đường/đích đó | Đã nói chuyện với đúng sshd |
| Unreachable/no route | Stack/đường mạng báo không tới được | Chỉ mở port là xong |
| Reset/closed | Kết nối bị đóng ở một giai đoạn | Host/user key chắc sai |
| TCP established rồi chờ banner | TCP đạt, protocol chưa hoàn tất | User auth/session đã đạt |

Firewall có thể drop hoặc reject; proxy/load balancer có thể đóng kết nối. Client message không xác định chính xác thiết bị gây lỗi nếu thiếu bằng chứng bổ sung.

### 5.4. Đọc hai đầu theo quyền

Trên client:

~~~bash
ip -br address
ip -4 route get 10.98.0.10
~~~

Trên console server:

~~~bash
sudo ss -lntp
systemctl status ssh.service --no-pager
~~~

Tên unit/listener cần theo bản cài. Service active không chứng minh client đi đúng IP/port. Không bật/tắt socket hoặc sửa firewall trong bước đọc.

Ping thành công không chứng minh TCP/SSH; ping thất bại cũng không luôn phủ định SSH vì ICMP có policy riêng.

### 5.5. IPv4/IPv6 là một biến thử

Nếu fixture có đường tương ứng, thử -4/-6 có thể khoanh vùng family. Không xóa AAAA hoặc tắt IPv6 toàn máy từ một lần -4 đạt.

Ghi IP/family thật và những điều kiện giữ nguyên. Đổi hostname sang IP còn có thể đổi host-key identity, nên không gọi hai phép thử tương đương nếu chưa kiểm trust.

### 5.6. Giới hạn timeout

ConnectTimeout liên quan kết nối/handshake ban đầu theo OpenSSH, không giới hạn mọi remote command hoặc mọi prompt credential.

ServerAliveInterval/CountMax phục vụ phát hiện peer không phản hồi ở kết nối đã có; không chữa DNS sai hoặc tạo route.

Lab dùng ConnectionAttempts 1 và timeout hữu hạn. Không retry dài để che một thất bại cần giải thích.

## 6. Banner, KEX và thuật toán

### 6.1. TCP chưa chứng minh dịch vụ là SSH

Một port có thể là HTTP, TLS, proxy hoặc dịch vụ khác. Kết nối TCP vẫn có thể thành công nhưng client không nhận SSH identification phù hợp.

Kiểm endpoint/port được cấp, NAT và listener console. Không quét nhiều port để tìm chỗ vào ngoài phạm vi.

Banner tự khai là OpenSSH cũng chưa hoàn tất host verification.

### 6.2. Những nhóm thuật toán khác nhau

| Nhóm | Vai trò |
|---|---|
| KEX | Thiết lập bí mật phiên |
| Host key/signature | Server chứng minh identity |
| Cipher/MAC/AEAD | Bảo vệ transport |
| User public-key signature | Xác thực user bằng key |
| Certificate/CA policy | Chuỗi tin cậy riêng khi được dùng |

Host key algorithm negotiation khác host key mismatch. User-key signature khác lỗi KEX/TCP.

Đọc chính nhóm “no matching …” và offer hai phía. Không thêm toàn bộ thuật toán cũ vào Host * để bỏ lỗi.

### 6.3. Capability không là policy effective

Ví dụ query local:

~~~bash
ssh -Q kex
ssh -Q HostKeyAlgorithms
~~~

Danh sách hỗ trợ không chứng minh config cho dùng, server cũng hỗ trợ hoặc lựa chọn đáp ứng policy tổ chức.

Sau xác định chênh lệch, giải pháp có thể là nâng cấp/cấu hình đúng phạm vi được duyệt. Bài không bật thuật toán legacy để tạo positive test.

### 6.4. kex_exchange_identification không chỉ một nguyên nhân

Nhóm lỗi này hoặc closed ở giai đoạn sớm có thể liên quan rate limit, MaxStartups, middlebox, sai dịch vụ, thiếu tài nguyên hoặc policy khác.

Chữ kex không tự chỉ định cần đổi KexAlgorithms. Đọc server log/state và số lần thử.

Không tạo nhiều kết nối để kích giới hạn trong lab, cũng không tăng limits vô hạn khi chưa biết nguồn tải.

## 7. Host key trong verbose

### 7.1. Bốn câu hỏi

~~~text
Type nào thương lượng?
Fingerprint server trình bày là gì?
Client tra identity/path nào?
Nguồn đó được bootstrap và quản lý ra sao?
~~~

Key khớp file local chứng minh liên kết với dữ liệu local, không tự chứng minh dữ liệu đó từng được xác minh đúng.

### 7.2. Unknown, changed và revoked khác nhau

| Tình huống | Ý nghĩa | Hướng tiếp |
|---|---|---|
| Unknown | Chưa có trust phù hợp ở nguồn đang dùng | Đối chiếu nguồn độc lập |
| Khớp đã tin | Đạt host verification theo nguồn đó | Kiểm user auth |
| Changed | Mâu thuẫn association đã lưu | Dừng credential, điều tra |
| Revoked | Nguồn policy cấm key/CA tương ứng | Không bỏ revocation để vào |
| Host certificate fail | Có thể principal/CA/validity/policy | Kiểm mô hình certificate riêng |

Known_hosts không là cache network để xóa tùy ý. Đổi association là quyết định trust mới.

### 7.3. Tìm đúng host/port

~~~bash
ssh-keygen -F '[verbose.lab.test]:2222' -f /path/to/known_hosts
~~~

Dùng path effective thật. -F hỗ trợ tìm entry hash; grep hostname rõ không đủ để kết luận entry vắng.

HostKeyAlias, CheckHostIP, global trust, CA hoặc nhiều user-known-hosts sources làm mô hình phức tạp hơn. Không sửa file cá nhân khác rồi chờ lỗi biến mất.

Công cụ quản lý fingerprint/entry được mô tả tại [ssh-keygen](https://man.openbsd.org/ssh-keygen).

### 7.4. Changed cần bằng chứng ngoài đường chưa tin

Rebuild/rotation/chuyển dịch vụ có thể hợp lệ; sai endpoint hoặc can thiệp cũng có thể làm key đổi.

Giữ old/new fingerprint, type, host/port/path. Lấy current fingerprint đúng instance qua console/manifest tin cậy. Chỉ sau xác minh mới backup và cập nhật đúng association.

Không nhập password vào host mismatch để hỏi hostname. Một server giả có thể in tên tùy ý.

### 7.5. Scan chưa xác thực nguồn

ssh-keyscan thu public key được mạng trả, không tự chứng minh instance mong muốn. Nối scan thẳng vào trust file chưa tạo xác minh độc lập.

Lab dùng known_hosts đã chuẩn bị từ nguồn quản lý. Nhánh stale chỉ đọc trên bản riêng và không cập nhật trust như cách chữa thử.

## 8. User authentication theo hành trình key

### 8.1. Các mốc cần phân biệt

~~~text
Identity được cấu hình
  → client biết/có thể đọc public identity
  → đưa vào danh sách thử
  → offer public key
  → server cho phép tiếp tục ở bước tương ứng
  → client ký bằng private key/agent/token
  → server xác minh method
  → mọi method bắt buộc hoàn tất
  → authentication toàn bộ đạt
~~~

Output không luôn in đủ từng mốc. Cần xác định ký và chuỗi method đã tới đâu, không chỉ tìm một dòng có chữ accepted.

### 8.2. Identity file type -1 chưa chắc lỗi cuối

Client có thể kiểm nhiều path mặc định, certificate companion hoặc counterpart. Một file vắng có thể bình thường khi identity khác được chọn đúng.

Đọc file expected và offer thật. Không tạo mọi key mặc định còn thiếu chỉ để log trông sạch.

Nếu path expected sai/quyền không đọc được, sửa đúng nguồn được giao. Không copy private key từ máy khác để thử tùy tiện.

### 8.3. Offering chưa là authentication

Offer chỉ cho biết client thử identity. Server có thể từ chối do key không cấp cho user, source/key options, algorithm hoặc account policy.

Một dòng server accepts key có thể nằm trước bước ký/hoàn thành. Agent, passphrase/token hoặc method thứ hai vẫn có thể thất bại.

Tìm mốc Authenticated/authentication completed tương ứng, rồi kiểm session. Không lấy dòng giữa làm verdict cuối.

### 8.4. Lỗi ký phía client

Các nhóm mô tả:

~~~text
agent refused operation / signing failed
không đọc được private key expected
batch job không có tương tác mở key
security key cần thao tác hoặc policy thiết bị
~~~

Kiểm agent/path/quyền và cơ chế tương tác được phép. Không xuất private key khỏi hardware token hoặc bỏ passphrase để né lỗi.

Không gọi ssh-add -D như bước đầu; nó có thể rút identity của công việc khác.

### 8.5. Agent và selection

Đọc fingerprint agent:

~~~bash
ssh-add -l -E sha256
~~~

Không có agent hoặc agent rỗng là dữ kiện, không là yêu cầu bật forwarding. Không cần in mọi public key khi fingerprint đã đủ.

IdentitiesOnly yes giới hạn theo identity được cấu hình; không phải “không dùng agent”. IdentityAgent none là lựa chọn khác cho phép thử có key file phù hợp.

IdentityFile có thể cộng dồn. Thêm -i chưa chứng minh chỉ một key. Đọc -G/offer order. Tài liệu công cụ tại [ssh-add](https://man.openbsd.org/ssh-add).

### 8.6. Quá nhiều lần xác thực

Too many authentication failures có thể do agent/client offer nhiều identity trước key đúng. Nó không tự chứng minh user gõ sai password nhiều lần.

Khoanh vùng bằng config/identity đúng, IdentitiesOnly và offer order. Không tăng MaxAuthTries hoặc xóa mọi key agent dùng chung ngay.

Account có thể còn lockout/PAM/rate limit khác. Không lặp retry để đợi hết lỗi; mỗi lần thử phải có mục đích.

### 8.7. Methods offered và partial success

Danh sách methods còn có thể thử là dữ kiện ở giai đoạn đó, không là cam kết account chắc được phép hoặc method nào cũng thành công.

AuthenticationMethods có thể đòi key rồi keyboard-interactive/PAM. Partial success chưa mở session. Không thấy prompt trong BatchMode cũng chưa chứng minh server tắt method, vì client đã loại tương tác.

### 8.8. Permission denied có nhiều nguyên nhân

User sai/không tồn tại, key sai account, quyền/path/algorithm, Allow/DenyUsers/Groups, Match, PAM account/expiry, MFA hoặc certificate principal/validity đều có thể liên quan.

Client không luôn được biết lý do chi tiết. Dùng server log/policy theo quyền; đừng ép client debug trả điều chỉ server biết.

## 9. Authentication đạt nhưng session lỗi

### 9.1. Một lớp sau authentication

Mở channel/PTY/subsystem, forced command, shell, home hoặc PAM session có thể thất bại sau auth.

PTY allocation failed không tự là user-key rejection. SFTP-only hoặc command-only policy có thể cố ý từ chối shell.

Không mở root/password để chữa restriction đúng thiết kế.

### 9.2. Remote exit khác transport

Authenticated rồi command trả 7 có thể là command thất bại đúng thiết kế. Một script dùng SSH cần giữ status đó và đọc timeline.

Remote command có thể tự trả 255, trùng số lỗi SSH thường dùng. Log/context giúp phân biệt.

Lab thử command harmless trả 7 trên account có quyền command. Không tạo file hoặc đổi server.

### 9.3. Forwarding là policy riêng

Shell đạt chưa chứng minh tunnel được phép. Forward bị deny chưa chứng minh user auth hỏng.

Bài không mở tunnel để kiểm mạng khác. Chỉ phân loại thông báo để chọn đúng scope xử lý tiếp.



## 10. Đối chiếu phía server khi được phép

### 10.1. Cùng request, cùng user/source/time

Một client debug chỉ mô tả phía client. Để kết luận về deny group, PAM hoặc authorized key source, cần dữ liệu server của **cùng lần thử**.

Ghi UTC trước/sau mỗi ca, user, destination và peer address server thấy. Không yêu cầu timestamp hai máy hoàn toàn bằng nhau nếu chưa kiểm clock; dùng cửa sổ thời gian, source port/PID/correlation khi có.

Không lấy một dòng failed của user khác ở hôm trước làm lý do cho request hiện tại.

### 10.2. Đọc journal đúng dịch vụ

Trên console server lab:

~~~bash
systemctl status ssh.service --no-pager
sudo journalctl -b -u ssh.service --no-pager -n 80
~~~

Unit/logging model phải theo bản cài. Nếu auth event không xuất hiện trong bộ lọc unit, xem metadata/tag logging thực tế; một số hệ ghi qua syslog/tag hoặc auth.log. Không coi “-u không thấy” là chứng minh server không nhận request.

Nếu fixture xác nhận tag sshd, có thể đọc:

~~~bash
sudo journalctl -b -t sshd --no-pager -n 80
~~~

Bản mới hoặc package khác có thể dùng process/tag khác. Chọn dữ liệu thật, không chạy mọi bộ lọc rồi công khai toàn log auth.

Khả năng lọc journal được mô tả tại [journalctl](https://www.freedesktop.org/software/systemd/man/latest/journalctl.html).

### 10.3. Read-only server policy

Nếu đã nhận diện nguồn daemon:

~~~bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T \
  -C user=learner,addr=10.98.0.20,host=client.lab.test,laddr=10.98.0.10,lport=2222
~~~

Các giá trị là contract lab. addr là peer source server thấy; laddr/lport là local endpoint server. Context sai có thể làm Match đánh giá sai.

Nếu daemon thực dùng -f/command-line khác, test đúng source/options liên quan. -t/-T mặc định không chứng minh một daemon khác đang dùng cùng policy.

-T -C in effective config, không làm login, không kiểm key possession/PAM end-to-end. Các chế độ test được mô tả tại [sshd(8)](https://man7.org/linux/man-pages/man8/sshd.8.html).

### 10.4. Identity/account data

Đọc user lab:

~~~bash
getent passwd learner
id learner
~~~

Khi được giao kiểm account state, đọc metadata bằng công cụ quản lý phù hợp. Không dump shadow, private keys hoặc keytab.

Cần xem authorized key source có phải file, command/identity backend hay CA. Không chỉnh AuthorizedKeysFile/UsePAM như một thử nghiệm chẩn đoán không có mục tiêu.

PAM account/session còn có thể áp sau key authentication trên OpenSSH portable. Đọc tài liệu Linux đúng phiên bản, ví dụ [sshd_config với UsePAM](https://manpages.debian.org/bookworm/openssh-server/sshd_config.5.en.html#UsePAM).

### 10.5. Không chạy sshd -ddd cạnh daemon thật để chữa thử

Server debug có thể hữu ích trong một môi trường được thiết kế, nhưng còn liên quan bind address/port, host key, privilege và hành vi xử lý kết nối.

Bài không dừng dịch vụ thật, không mở cổng mới và không chạy debug daemon cầm private host key. Client verbose + log server read-only đủ cho mục tiêu bài.

Nếu cần server debug sâu, phải có fixture/cửa sổ/quy trình riêng, không suy ra quyền từ việc có sudo.

## 11. Lab: một baseline và các thất bại có kiểm soát

### 11.1. Fixture

Người quản lý chuẩn bị:

~~~text
Client Ubuntu: 10.98.0.20
Server lab:   verbose.lab.test → 10.98.0.10
SSH port:     2222
User remote:  learner
Host key:     Ed25519, current fingerprint đã xác minh qua console
Port 2223:    được quản lý lab xác nhận đóng/reject trong fixture
DNS absent.lab.test: được DNS lab xác nhận không tồn tại
~~~

Port/hostname negative chỉ dùng khi quản lý lab đã cấp đúng tình huống. Không thử một port hoặc tên ngẫu nhiên trên mạng thật để tạo lỗi.

Các tệp fixture đã có trên client:

~~~text
/opt/ssh-verbose-lab/verified.known_hosts
/opt/ssh-verbose-lab/stale.known_hosts
/opt/ssh-verbose-lab/id_learner
/opt/ssh-verbose-lab/id_learner.pub
/opt/ssh-verbose-lab/id_unlisted
/opt/ssh-verbose-lab/id_unlisted.pub
~~~

Contract:

- verified chứa đúng một association hiện tại cho `[verbose.lab.test]:2222`, type Ed25519, đã đối chiếu nguồn console.
- stale chứa cùng host/port/type nhưng key cũ khác; chỉ là public association mô phỏng.
- id_learner là user key đúng, quyền/owner phù hợp, account còn hiệu lực và được phép chạy command read-only.
- id_unlisted là user key hợp lệ về cấu trúc nhưng không được cấp cho account learner qua bất kỳ nguồn key/certificate nào trong fixture.
- Các key thuộc riêng user lab, được bảo vệ theo quy trình; không có certificate companion tự động ngoài dự kiến.
- Không có agent requirement cho nhánh này; key file có thể được mở tương tác theo passphrase được cấp riêng.
- Server chỉ cho publickey trong fixture; không cần thử password/OTP.
- Không có ban/rate-limit bất thường từ một số phép thử hữu hạn đã được phân công.
- Có console/log server để đối chiếu, không có workload dùng chung.
- Host/service/account đã hoạt động trước bài; không cần sửa server.

Nếu thiếu fixture, làm phần đọc log mẫu và bài tập. Không tạo keypair hoặc account thật để lấp chỗ thiếu trong một bài chẩn đoán.

### 11.2. Ma trận mục tiêu

| Ca | Một yếu tố khác baseline | Expected stage |
|---|---|---|
| diag-ok | Không khác | Auth/session/command đạt |
| diag-namefail | HostName không tồn tại | Dừng trước TCP |
| diag-refused | Port đóng đã cấp | Dừng ở TCP |
| diag-stale | Kho trust stale riêng | Dừng ở host identity |
| diag-unlisted | User key không được cấp | Tới user auth rồi fail |
| diag-ok với command exit 7 | Remote command trả mã khác | Auth/session đạt, command status 7 |

Không cộng dồn lỗi. Mỗi ca dùng cùng nguồn nền tảng thích hợp và chỉ thay biến được mô tả.

### 11.3. Tạo workspace riêng, không chạm kho cá nhân

Trên client:

~~~bash
SSH_DIAG_DIR=$(mktemp -d /var/tmp/ssh-verbose-lab.XXXXXX)
printf '%s\n' "$SSH_DIAG_DIR"
stat -c '%U:%G %a %F %n' -- "$SSH_DIAG_DIR"
~~~

Dừng nếu lệnh lỗi, biến rỗng hoặc không phải directory mới dưới prefix đó. Kỳ vọng user hiện tại sở hữu mode 700.

Đặt path:

~~~bash
SSH_DIAG_CONFIG="$SSH_DIAG_DIR/client.conf"
SSH_DIAG_KNOWN="$SSH_DIAG_DIR/known_hosts.verified"
SSH_DIAG_STALE="$SSH_DIAG_DIR/known_hosts.stale"
SSH_DIAG_GLOBAL="$SSH_DIAG_DIR/global_known_hosts.empty"
~~~

Chỉ tiếp tục khi các đích chưa tồn tại, không phải symlink:

~~~bash
test ! -e "$SSH_DIAG_CONFIG"
test ! -L "$SSH_DIAG_CONFIG"
test ! -e "$SSH_DIAG_KNOWN"
test ! -L "$SSH_DIAG_KNOWN"
test ! -e "$SSH_DIAG_STALE"
test ! -L "$SSH_DIAG_STALE"
test ! -e "$SSH_DIAG_GLOBAL"
test ! -L "$SSH_DIAG_GLOBAL"
~~~

Tạo bản trust public riêng:

~~~bash
cp -- /opt/ssh-verbose-lab/verified.known_hosts "$SSH_DIAG_KNOWN"
cp -- /opt/ssh-verbose-lab/stale.known_hosts "$SSH_DIAG_STALE"
chmod 600 -- "$SSH_DIAG_KNOWN" "$SSH_DIAG_STALE"
install -m 600 /dev/null "$SSH_DIAG_GLOBAL"
ssh-keygen -F '[verbose.lab.test]:2222' -f "$SSH_DIAG_KNOWN"
ssh-keygen -lf "$SSH_DIAG_KNOWN" -E sha256
~~~

Đối chiếu fingerprint verified với nguồn đã tin. Global file riêng rỗng không tắt host checking; strict vẫn dùng kho verified để pin.

Không copy private key vào workspace/log. Chỉ tham chiếu key fixture đã được cấp quyền.

### 11.4. Tạo config với identity tách theo alias

~~~bash
cat > "$SSH_DIAG_CONFIG" <<EOF
Host diag-ok
    HostName verbose.lab.test
    Port 2222
    IdentityFile /opt/ssh-verbose-lab/id_learner
    UserKnownHostsFile "$SSH_DIAG_KNOWN"

Host diag-unlisted
    HostName verbose.lab.test
    Port 2222
    IdentityFile /opt/ssh-verbose-lab/id_unlisted
    UserKnownHostsFile "$SSH_DIAG_KNOWN"

Host diag-stale
    HostName verbose.lab.test
    Port 2222
    IdentityFile /opt/ssh-verbose-lab/id_learner
    UserKnownHostsFile "$SSH_DIAG_STALE"

Host diag-refused
    HostName verbose.lab.test
    Port 2223
    IdentityFile /opt/ssh-verbose-lab/id_learner
    UserKnownHostsFile "$SSH_DIAG_KNOWN"

Host diag-namefail
    HostName absent.lab.test
    Port 2222
    IdentityFile /opt/ssh-verbose-lab/id_learner
    UserKnownHostsFile "$SSH_DIAG_KNOWN"

Host diag-ok diag-unlisted diag-stale diag-refused diag-namefail
    User learner
    GlobalKnownHostsFile "$SSH_DIAG_GLOBAL"
    StrictHostKeyChecking yes
    CheckHostIP no
    UpdateHostKeys no
    VerifyHostKeyDNS no
    HostKeyAlgorithms ssh-ed25519
    IdentitiesOnly yes
    IdentityAgent none
    PreferredAuthentications publickey
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    ForwardAgent no
    ClearAllForwardings yes
    ControlMaster no
    ControlPath none
    ConnectTimeout 5
    ConnectionAttempts 1
    NumberOfPasswordPrompts 1
EOF
chmod 600 -- "$SSH_DIAG_CONFIG"
cat -- "$SSH_DIAG_CONFIG"
~~~

Config mới chỉ dành lab, không thêm vào Host * cá nhân. Không có Match exec, ProxyJump, forwarding hoặc master reuse.

Các alias không nhận IdentityFile ở common block, tránh tích lũy một key đúng ngoài ý muốn trong ca unlisted. Không dùng thêm -i rồi mặc định nó thay toàn bộ list.

IdentityAgent none chọn không dùng agent ở nhánh file-key đã chuẩn bị. Nó không là khuyến nghị tắt agent cho mọi hệ thống; không sửa SSH_AUTH_SOCK của shell.

### 11.5. Đọc effective trước chạy

~~~bash
ssh -F "$SSH_DIAG_CONFIG" -G diag-ok
ssh -F "$SSH_DIAG_CONFIG" -G diag-unlisted
ssh -F "$SSH_DIAG_CONFIG" -G diag-stale
~~~

Kiểm host/user/port/key/known-hosts, strict mode, controlpath và method. Đọc các alias namefail/refused tương tự để chắc chỉ biến intended khác.

Nếu config lỗi hoặc một option chưa được bản cài hỗ trợ, dừng và điều chỉnh fixture theo tài liệu; không IgnoreUnknown mọi option để lờ policy cần thiết.

### 11.6. Baseline positive với -v

Tạo log mới mode hạn chế:

~~~bash
test ! -e "$SSH_DIAG_DIR/ok.debug.log"
test ! -L "$SSH_DIAG_DIR/ok.debug.log"
install -m 600 /dev/null "$SSH_DIAG_DIR/ok.debug.log"
date -u --iso-8601=seconds
ssh -v -E "$SSH_DIAG_DIR/ok.debug.log" \
  -F "$SSH_DIAG_CONFIG" diag-ok 'id -un'
SSH_DIAG_OK_RC=$?
printf 'ok_rc=%s\n' "$SSH_DIAG_OK_RC"
date -u --iso-8601=seconds
~~~

Nếu key cần passphrase, mở theo prompt local được cấp; không ghi lại giá trị. Expected remote user learner và exit 0 của command.

Đọc log nguyên đoạn, đánh dấu config → IP/port → TCP → negotiation → host trust → key auth → session/command → exit.

Không cần nâng -vvv nếu -v đã trả đủ câu hỏi. Nếu baseline fail, khoanh vùng trước khi chạy negative cases.

### 11.7. Negative DNS

Log riêng và một lần thử:

~~~bash
install -m 600 /dev/null "$SSH_DIAG_DIR/namefail.debug.log"
ssh -v -E "$SSH_DIAG_DIR/namefail.debug.log" \
  -F "$SSH_DIAG_CONFIG" -o BatchMode=yes \
  diag-namefail 'id -un'
SSH_DIAG_NAME_RC=$?
printf 'namefail_rc=%s\n' "$SSH_DIAG_NAME_RC"
~~~

Chỉ dùng tên negative đã cấp. Expected không có TCP established/authentication. Nếu tên lại resolve, fixture không đúng contract; không coi lỗi giai đoạn khác là DNS test đạt.

### 11.8. Negative TCP refused

~~~bash
install -m 600 /dev/null "$SSH_DIAG_DIR/refused.debug.log"
ssh -v -E "$SSH_DIAG_DIR/refused.debug.log" \
  -F "$SSH_DIAG_CONFIG" -o BatchMode=yes \
  diag-refused 'id -un'
SSH_DIAG_REFUSED_RC=$?
printf 'refused_rc=%s\n' "$SSH_DIAG_REFUSED_RC"
~~~

Expected port 2223 đúng dữ liệu lab và bị từ chối trước SSH negotiation. Nếu timeout thay refused, ghi thực tế/đối chiếu hạ tầng, không sửa firewall để ép thông báo.

Không dùng -R known_hosts hoặc đổi key cho ca chưa tới host verification.

### 11.9. Negative host identity

~~~bash
install -m 600 /dev/null "$SSH_DIAG_DIR/stale.debug.log"
ssh -v -E "$SSH_DIAG_DIR/stale.debug.log" \
  -F "$SSH_DIAG_CONFIG" -o BatchMode=yes \
  diag-stale 'id -un'
SSH_DIAG_STALE_RC=$?
printf 'stale_rc=%s\n' "$SSH_DIAG_STALE_RC"
~~~

Expected TCP/negotiation đạt tới host key, rồi từ chối mismatch với stale file. Không tới user authentication thành công.

Không xóa stale entry để “sửa” ca này: nó là dữ liệu negative được giữ riêng. Current verified store vẫn đúng; server key không đổi.

### 11.10. Negative user key

~~~bash
install -m 600 /dev/null "$SSH_DIAG_DIR/unlisted.debug.log"
ssh -vv -E "$SSH_DIAG_DIR/unlisted.debug.log" \
  -F "$SSH_DIAG_CONFIG" -o BatchMode=yes \
  diag-unlisted 'id -un'
SSH_DIAG_UNLISTED_RC=$?
printf 'unlisted_rc=%s\n' "$SSH_DIAG_UNLISTED_RC"
~~~

Expected host verification đạt, key unlisted được xét/offer theo client, rồi auth không hoàn tất. Đối chiếu fingerprint public key và server log.

Nếu failure là không đọc được file hoặc host key, chưa đạt mục tiêu unauthorized-key test. Không chmod key quá rộng hoặc tắt strict để làm test chạy tiếp.

BatchMode hạn chế tương tác, nhưng không dùng sự vắng prompt làm bằng chứng server đã tắt password. Server fixture policy đã được xác nhận riêng.

### 11.11. Command trả mã 7

Sau baseline auth đã đạt, dùng alias đúng:

~~~bash
install -m 600 /dev/null "$SSH_DIAG_DIR/exit7.debug.log"
ssh -v -E "$SSH_DIAG_DIR/exit7.debug.log" \
  -F "$SSH_DIAG_CONFIG" diag-ok 'exit 7'
SSH_DIAG_EXIT7_RC=$?
printf 'remote_exit_probe_rc=%s\n' "$SSH_DIAG_EXIT7_RC"
~~~

Account fixture có shell/command phù hợp. Expected auth/session đạt và status 7. Không có file được sửa, không cần làm command nguy hiểm để tạo nonzero.

Nếu forced command policy trả mã khác, fixture không đúng contract; ghi giới hạn. Không sửa ForceCommand để ép bài.

### 11.12. Tăng lên -vvv khi còn câu hỏi

Chỉ lặp một ca cần thêm dữ liệu, dùng file log mới và ghi lý do. Ví dụ cần biết key selection/signing giai đoạn nào; không chạy mọi ca ba lần chỉ để có nhiều log.

Một lần auth negative đã đủ cho mục tiêu nếu log/cấu hình/server evidence giải thích được. Không tạo lockout/rate-limit từ việc thu debug không cần thiết.



## 12. Đọc các đoạn log mô phỏng

Các đoạn sau chỉ mô tả các mốc đã được viết lại cho bài học, không phải transcript chuẩn để grep máy móc. Số dòng, tên nội bộ và câu chữ thay theo OpenSSH/version.

### 12.1. Mẫu A — dừng ở tên đích

~~~text
Đã đọc client.conf
Đã áp block diag-namefail
Effective HostName: absent.lab.test
Không phân giải được tên đích
Kết thúc trước TCP
~~~

Kết luận: lớp config đã đi tới việc chọn tên; chưa có bằng chứng TCP hoặc server policy.

Bước tiếp: đọc -G, nguồn DNS/NSS và contract tên. Không rút known_hosts hoặc đổi user key.

### 12.2. Mẫu B — TCP đạt, SSH chưa tới authentication

~~~text
Đang kết nối 10.98.0.10 port 2222
TCP connection established
Chưa nhận SSH identification phù hợp
Peer đóng kết nối
~~~

Không gọi “password bị từ chối”. Tới đây có thể sai service, middlebox, giới hạn/preauth policy hoặc server không hoàn tất giai đoạn đầu.

Đọc listener/log server và đúng port, không đổi KEX vì chỉ thấy chữ handshake.

### 12.3. Mẫu C — mismatch đúng nơi

~~~text
TCP và SSH negotiation đã đạt
Server host key type: Ed25519
Fingerprint được trình bày: <current fingerprint>
Kho trust được tra: known_hosts.stale
Association cũ không khớp
Client từ chối trước user authentication
~~~

Trong lab đây là negative expected. Trong hệ thật, dừng credential và xác minh current fingerprint qua nguồn tin cậy.

Không lấy sự khác biệt làm lý do mặc định xóa entry cũ. Cần biết đúng instance/service, lý do thay và quyền chỉnh trust.

### 12.4. Mẫu D — key được offer nhưng chưa được chấp nhận

~~~text
Host key khớp kho verified
Danh sách identity chỉ có key unlisted của bài
Client offer public key có fingerprint unlisted
Server chưa hoàn thành publickey authentication
Không còn method phù hợp ở client/policy
Permission denied
~~~

Có thể kết luận failure ở user authentication sau host verification trong fixture. Muốn gắn lý do “key chưa được cấp” cần server source/log và contract user key, không chỉ một dòng offer.

Nếu offer là key khác expected, còn phải điều tra client selection trước khi sửa server.

### 12.5. Mẫu E — server cho tiếp tục key nhưng agent không ký

~~~text
Host verified
Public key được offer
Server cho phép bước tiếp của key
Client yêu cầu private-key operation
Agent/token từ chối operation
Authentication chưa hoàn tất
~~~

Không gọi đây là server đã login thành công. Khoanh vùng agent, key access, policy thiết bị hoặc tương tác local. Không chuyển private key ra file plaintext để né lỗi.

### 12.6. Mẫu F — nhiều phương thức

~~~text
Publickey method đã đạt
Authentication còn một bước
Method tiếp theo: keyboard-interactive
Challenge chưa hoàn thành
Không có session
~~~

Đây có thể đúng với key+MFA. Bật password hay bỏ AuthenticationMethods có thể tạo bypass, không phải cách chữa mặc định.

Đọc server effective policy/PAM và quy trình MFA. Không lấy một chữ success giữa log làm final success.

### 12.7. Mẫu G — xác thực đạt, command thất bại

~~~text
Host verified
User authentication completed
Session channel được mở
Command được gửi và chạy
Remote command exit status: 7
~~~

SSH transport/authentication có thể đạt, còn command trả 7. Sửa key không giải quyết logic command.

Báo cáo “lệnh remote trả 7 sau xác thực thành công” rõ hơn “SSH lỗi 7”. Một wrapper phải quyết định xử lý status của đúng lớp.

## 13. Từ bằng chứng tới quyết định

### 13.1. Bảng lỗi và hành động tiếp phù hợp

| Bằng chứng chính | Cần đọc tiếp | Hành động không phù hợp khi chưa có dữ liệu |
|---|---|---|
| Config parse fail | File/dòng/version | Restart server |
| HostName sai alias | Effective config và nguồn | Thay DNS toàn máy |
| DNS fail | NSS/resolver/lookup phía nào | Xóa known_hosts |
| TCP timeout | Route/listener/network policy | Đổi password |
| Refused đúng port | Listener/service/NAT mapping | Thêm user key |
| Không có thuật toán chung | Offer/capability/policy hai phía | Bật mọi legacy algorithm |
| Changed host key | Old/new key và nguồn identity | Tắt strict checking |
| Key file expected vắng | Path/owner/config | Tạo mọi key mặc định |
| Offer sai key | IdentityFile/agent/certificate sources | Tăng MaxAuthTries |
| Signing refused | Agent/token/local interaction | Xuất private key khỏi thiết bị |
| Partial success | Chuỗi method/backend | Xóa MFA requirement |
| PAM/account deny | Account/group/expiry/source | Chỉ chmod authorized_keys |
| Session/PTY fail sau auth | Shell/ForceCommand/subsystem/session policy | Mở root login |
| Command exit khác 0 | Command và remote output | Gán thành network error |

Bảng là hướng phân loại, không là script chữa tự động. Mỗi hành động khắc phục thật cần phạm vi và điều kiện của hệ thống.

### 13.2. Một kết luận có bốn phần

~~~text
Input đã thử
  + mốc cuối đạt
  + mốc đầu fail
  + dữ liệu còn thiếu/bước tiếp
~~~

Ví dụ:

~~~text
Với alias diag-unlisted, host/port và key selection đã đúng fixture.
TCP, KEX và host verification đạt.
User authentication không hoàn tất với key unlisted.
Cần đối chiếu server log/source key của cùng user/time để quy chính xác gate từ chối.
~~~

Không viết “server hỏng” khi chỉ có một client failure. Không viết “key chắc sai” khi client chưa từng offer đúng key.

### 13.3. Dữ liệu phủ định cũng quan trọng

Nếu log chưa có TCP established, chưa nên giải thích authorized_keys. Nếu host verification chưa đạt, một negative account test chưa đi tới gate tài khoản.

Ghi “chưa kiểm được lớp X vì dừng ở lớp Y” là kết luận hữu ích. Nó giúp chọn phép thử tiếp mà không giả vờ mọi ô ma trận đã được bao phủ.

### 13.4. So hai lần thử phải giữ biến số

Giữ rõ:

- Binary/version/user local.
- Config source và alias.
- HostName/IP/port/family.
- Known-hosts source và key type.
- User/identity/agent/certificate.
- Multiplexing/jump context.
- Command remote.
- Thời điểm và server backend.

Nếu nhiều yếu tố cùng đổi, một lần thử đạt chỉ chứng minh tổ hợp mới đó, chưa cô lập nguyên nhân cũ.

### 13.5. Không “sửa cho chạy” bằng nới trust

Các thay đổi không được xem là kết quả chẩn đoán đạt của bài:

~~~text
Bỏ host checking
Xóa toàn bộ known_hosts
Tin scan chưa xác minh
Bật thuật toán cũ toàn cục
Bật password/root login không có policy
Tắt PAM/MFA để bỏ challenge
Chmod đệ quy quá rộng
Xóa mọi key trong agent dùng chung
Restart/dừng sshd đang phục vụ để thử may
~~~

Chúng có thể làm triệu chứng khác đi nhưng chưa giải thích được nguyên nhân và có thể thay đổi mô hình truy cập ngoài mục tiêu.

## 14. Kết thúc lab và bảo toàn bằng chứng

### 14.1. Những gì bài đã thay

Lab tạo một workspace client, config riêng, bản sao public known_hosts và debug logs. Nó tham chiếu key fixture hiện có nhưng không sao chép hay đổi key.

Server không được sửa; không thay sshd config, account/group, firewall, host key hoặc service state. Các request chỉ chạy id -un/exit 7 theo contract.

Vì vậy không có bước restart/restore server hoặc key rotation để dọn bài. Không xóa credential fixture do người quản lý sở hữu.

### 14.2. Readback trust sau thử

Kiểm association chính vẫn là verified:

~~~bash
ssh-keygen -F '[verbose.lab.test]:2222' -f "$SSH_DIAG_KNOWN"
ssh-keygen -lf "$SSH_DIAG_KNOWN" -E sha256
cmp -- /opt/ssh-verbose-lab/verified.known_hosts "$SSH_DIAG_KNOWN"
~~~

UpdateHostKeys no và strict yes làm lab không tự học key mới ngoài ý đồ. Dù vậy readback vẫn chứng minh trạng thái file thật, không chỉ dựa vào config.

Stale file là dữ liệu negative, không cần biến thành verified. Giữ nhãn/path để không dùng nhầm về sau.

### 14.3. Ghi mỗi log theo một ca

Tên log riêng, command, UTC, exit code và expected/actual stage phải được liên kết. Vì -E append, nếu chạy lại cùng file cần biết ranh giới; tốt hơn dùng tên mới.

Không chỉ lưu vài dòng cuối nếu chúng bỏ mất config path/IP/key fingerprint cần giải thích. Khi trích chia sẻ, giữ một bản gốc private theo quy trình và một bản đã che tối thiểu cần thiết.

### 14.4. Dọn workspace có kiểm soát

Đóng session lab và xác nhận không có master/forwarding job do bài tạo. Config đã giới hạn chúng nhưng vẫn cần biết request nào đang chạy nếu có timeout.

Có thể giữ workspace cho buổi học hoặc dọn theo quy định. Trước xóa, xác minh path tuyệt đối đúng thư mục mktemp của lần này, user ownership và không có dữ liệu công việc khác.

Bài không yêu cầu một lệnh rm đệ quy. Không dùng wildcard quét mọi workspace/known_hosts/log của các phiên khác.

### 14.5. Không mất log gốc để “sạch lỗi”

Một negative test có lỗi expected là kết quả hợp lệ. Không xóa log fail rồi chỉ giữ success để báo cáo.

Với hệ thật, retention và quyền đọc auth logs phải theo quy trình tổ chức. Không tải cả kho auth log của nhiều user khi chỉ cần một request.

## 15. Bài tập tự kiểm tra

Làm trước khi mở hướng dẫn trả lời ở mục 16.

### Bài 1. Đọc giai đoạn

Log có config path, HostName và “could not resolve hostname”, chưa có TCP established. Có nên kiểm password/authorized_keys trước không? Nêu bước tiếp phù hợp.

### Bài 2. TCP established

TCP đã kết nối, rồi peer đóng trước SSH banner hợp lệ. Điều đó đã chứng minh server identity hoặc user auth chưa? Nêu ba khả năng cần phân biệt.

### Bài 3. Host key changed

Client tới negotiation rồi cảnh báo changed key trong global known-hosts. Có nên -R file cá nhân hoặc tắt strict để xem server hostname không? Cần bằng chứng nào?

### Bài 4. Offer chưa là auth

Client offer đúng key, sau đó Permission denied. Vì sao chưa đủ nói server đã chấp nhận chữ ký? Cần đọc mốc/log nào?

### Bài 5. Agent refused

Server cho phép tiếp tục key nhưng client báo agent refused operation. Nên mở password server hoặc export private key khỏi token không? Phân loại lỗi và bước tiếp.

### Bài 6. Partial success

Sau publickey thành công, server yêu cầu keyboard-interactive. Có phải key-only login đã đạt không? Điều gì trong AuthenticationMethods/PAM cần xem?

### Bài 7. Too many identities

Client agent giữ nhiều identity; fail trước khi tới key đúng. Có nên tăng MaxAuthTries hoặc ssh-add -D ngay không? Cách khoanh vùng ít tác động hơn là gì?

### Bài 8. -i và config

Config đã có nhiều IdentityFile; thêm -i expected-key có bảo đảm chỉ thử key đó không? Dùng bằng chứng nào để kiểm?

### Bài 9. BatchMode

BatchMode yes không hỏi passphrase/host confirmation. Có đủ chứng minh server không dùng password/MFA không? Vì sao positive test với key encrypted có thể fail?

### Bài 10. Multiplexing

Lệnh mới dùng master session. Vì sao bạn có thể không thấy KEX/host verification mới? Lab giới hạn yếu tố này thế nào?

### Bài 11. Exit 7 và 255

Auth/session đạt rồi remote exit 7. Phân loại. Với status 255 một mình, có thể kết luận nguyên nhân cụ thể chưa?

### Bài 12. -E và pipelines

-E append có rủi ro đọc log nào? Nếu pipe output qua tee rồi lấy $? thì có thể lấy status của command nào? Cách bài giữ status là gì?

### Bài 13. -G và -T -C

Phân biệt ssh -G với sshd -T -C. Context addr là IP client hay server? Hai lệnh có làm login thật không?

### Bài 14. Family

-4 thành công, default thất bại khi có AAAA. Có nên tắt IPv6 toàn máy? Phép thử/nguồn dữ liệu nào cần giữ để cô lập?

### Bài 15. Log server không thấy

journalctl -u ssh.service không thấy auth event. Có đủ chứng minh request chưa tới server không? Những nguồn logging/model nào cần xác minh?

### Bài 16. Host negative và auth negative

Một test key unlisted thất bại ở host key mismatch. Có được ghi “server đã từ chối user key chưa cấp” không? Cần sửa điều kiện thử ra sao mà không nới kiểm tra?

### Bài 17. Algorithm mismatch

No matching host key type có cùng nghĩa changed key không? Vì sao bật legacy option từ mạng không phải bước chẩn đoán mặc định?

### Bài 18. Báo cáo giới hạn

Lập bảng stage cuối đạt/stage đầu fail cho sáu ca lab. Kể cả baseline đạt, nêu ít nhất ba chức năng SSH chưa được chứng minh.

## 16. Hướng dẫn trả lời — phần tự đối chiếu riêng

### Đáp án bài 1

Chưa tới user authentication nên password/key server chưa là lớp đầu cần kiểm. Đọc effective HostName/alias, nguồn NSS/DNS và nơi lookup diễn ra.

Một alias sai có thể bị resolve như tên thật. Không đổi DNS hoặc tạo key trước khi xác định input đúng.

### Đáp án bài 2

Chưa chứng minh host identity hay user auth. Có thể sai service/port, middlebox đóng, preauth limit/policy hoặc daemon/resource lỗi.

Đối chiếu endpoint/listener/server log. TCP chỉ là một mốc, không là phiên SSH đáng tin hoàn chỉnh.

### Đáp án bài 3

Không. File global thuộc nguồn quản lý khác; rút file cá nhân chưa xử lý nguồn cảnh báo và có thể làm mất trust khác. Tắt strict để hỏi hostname còn gửi dữ liệu vào phía chưa xác minh.

Cần old/new type/fingerprint, đúng host/port/alias/source file và current fingerprint từ console/manifest tin cậy, cùng lý do thay đổi được xác nhận. Khi đủ bằng chứng mới cập nhật đúng nguồn theo quyền.

### Đáp án bài 4

Offer là hành vi client thử public identity; server có thể chưa chấp nhận nó hoặc chưa hoàn tất chữ ký/chuỗi method.

Đọc response/bước ký, mốc authentication completed và server log/source key/policy cùng request. Không lấy một dòng offer hoặc accepts-key trước signing làm verdict cuối.

### Đáp án bài 5

Không mở method hoặc xuất secret để né. Lỗi đang ở operation ký local/agent/token theo dữ liệu.

Kiểm agent đang dùng, key access/constraint, tương tác phần cứng/passphrase và client config theo quy trình được phép. Không xóa mọi identity agent đang phục vụ công việc khác.

### Đáp án bài 6

Chưa có login hoàn chỉnh. Publickey có thể chỉ là bước đầu của AuthenticationMethods chuỗi AND.

Đọc context server và PAM/backend/challenge được yêu cầu. Không bỏ bước thứ hai để gọi key đã thành công; phải hoàn thành đúng policy hoặc báo giới hạn.

### Đáp án bài 7

Không tăng server limit hoặc xóa toàn agent như bước đầu. Chọn config/IdentityFile/IdentitiesOnly phù hợp, đọc effective identity list và offer order.

IdentityAgent none chỉ dùng nếu phép thử thật sự có key-file path/tương tác phù hợp; không áp tùy tiện cho hardware/agent-only identity.

### Đáp án bài 8

Không. IdentityFile có thể tích lũy, nên thêm -i có thể chỉ thêm một identity.

Dùng -G, log danh sách/offer và fingerprint expected. Lab tách alias có key riêng, không đặt key đúng trong common block của ca unlisted.

### Đáp án bài 9

Không. BatchMode hạn chế interaction phía client, không sửa policy server. Key encrypted chưa mở được trong batch mode có thể fail vì không có prompt phù hợp.

Đọc server policy/method offer và client signing stage. Positive test cần credential/tương tác được chuẩn bị, không bỏ passphrase để ép batch pass.

### Đáp án bài 10

Session ghép vào master có handshake trước; lần gọi mới không bắt buộc kết nối TCP/KEX/auth lại. Lab dùng ControlPath none và không dùng forwarding/master.

Trên hệ thật không giết mọi connection; xác định đúng socket/session thuộc phạm vi mình.

### Đáp án bài 11

Đó là remote command nonzero sau auth/session đạt theo timeline. SSH có thể đã làm đúng nhiệm vụ chạy command.

255 có thể là lỗi SSH hoặc remote command tự trả cùng số; không phân loại từ một số. Cần mốc log, stderr/output và command expected.

### Đáp án bài 12

Append có thể trộn nhiều lần thử thành một timeline giả nếu không có ranh giới/tên mới. Tạo log riêng mỗi ca và ghi thời điểm.

Trong pipeline thông thường, $? có thể là status của command cuối như tee. Bài gán $? ngay sau ssh khi chưa có pipeline/lệnh xen vào, rồi mới printf. Nếu dùng pipeline thật cần xử lý status theo shell có chủ đích.

### Đáp án bài 13

Ssh -G đọc effective client config. Sshd -T -C đọc effective server config với user/source/local context, có thể áp Match.

Addr là peer source server thấy; laddr/lport thuộc endpoint local server. Không lệnh nào làm login/PAM/key-possession end-to-end.

### Đáp án bài 14

Không tắt IPv6 từ một ca. Ghi A/AAAA, IP/family thực, route/listener và giữ user/key/host identity/config cùng các yếu tố khác tới đâu.

Dùng -4/-6 hữu hạn trong fixture có đường được cấp để khoanh vùng, rồi sửa đúng nguồn mạng/DNS/service nếu bằng chứng xác định nguyên nhân.

### Đáp án bài 15

Chưa đủ. Event có thể ở tag/process khác, auth.log hoặc logging model khác, sai boot/time/unit filter, hoặc không có quyền đọc.

Xác minh listener/daemon thật, timestamp/source và metadata của log theo bản cài. Không xuất toàn auth log nhiều người để tìm một request.

### Đáp án bài 16

Không. Test dừng ở host identity chưa tới user-key gate.

Dùng đúng verified known-hosts đã xác minh cho ca unlisted, endpoint đúng, rồi lặp hữu hạn. Không nới strict. Failure phải xảy ra ở auth stage với key expected mới đạt mục tiêu.

### Đáp án bài 17

Không. Negotiation mismatch là không chọn được loại thuật toán chung theo policy; changed key là association identity khác key đã tin sau thương lượng tương ứng.

Cần đọc offer/capability/effective policy, ưu tiên giải pháp được quản lý như nâng cấp/đúng cấu hình. Bật legacy có thể làm lỏng policy và không xử lý trust hay sai endpoint.

### Đáp án bài 18

| Ca | Mốc cuối đạt | Mốc đầu fail hoặc kết quả |
|---|---|---|
| diag-ok | Command read-only chạy | Exit 0 expected |
| diag-namefail | Config chọn tên | Name resolution |
| diag-refused | Đã có đích/IP và thử port | TCP refusal theo fixture |
| diag-stale | TCP/negotiation | Host verification mismatch |
| diag-unlisted | Host verification | User auth chưa hoàn tất |
| diag-ok exit 7 | Auth/session/command | Command trả 7 expected |

Chưa chứng minh MFA/PAM mọi trường hợp, interactive PTY, SFTP/SCP, forwarding, jump hosts, root policy, mọi backend hoặc persistence sau thay đổi cấu hình. Bài không thay server nên cũng không kiểm một quy trình rollout server.

## 17. Mẫu báo cáo chẩn đoán SSH

~~~text
Câu hỏi:
  Triệu chứng cụ thể:
  Client/user local:
  Alias/command remote:
  Endpoint được phép:
  Sự kiện trước lỗi:

Nguồn:
  OpenSSH version/binary:
  Client config/effective fields:
  HostName/IP/port/family:
  User remote:
  Jump/proxy/master context:
  Known-hosts/CA source:
  Identity/key/agent source đã loại secret:

Lần thử:
  UTC bắt đầu/kết thúc:
  Log path private:
  Mức verbose và lý do:
  Số lần thử:
  Exit code:
  Mốc cuối đạt:
  Mốc đầu fail:
  Dòng bằng chứng đã che:
  Output remote liên quan:

Đối chiếu server:
  Quyền đọc:
  Daemon/unit/listener/source:
  User/peer/local context:
  -t/-T -C nếu được phép:
  Log/time/PID liên quan:
  Account/NSS/policy/key source:
  Dữ liệu chưa có:

Kết luận:
  Giả thuyết được hỗ trợ:
  Giả thuyết chưa chứng minh:
  Biến sẽ thay ở phép thử tiếp:
  Expected result:
  Nguồn cần sửa/chủ quản lý:
  Cách validate và khôi phục nếu có thay đổi:

Kết thúc:
  Session lab đóng:
  Không đổi server/account/firewall/host key:
  Kho verified readback:
  Stale file giữ riêng:
  Logs đã bảo vệ/che:
  Nhánh chưa làm và giới hạn:
~~~

Verbose hữu ích khi nó biến “SSH không vào được” thành một chuỗi bằng chứng về đúng client, đích, key và giai đoạn. Giữ các điều kiện tin cậy, thử từng giả thuyết hữu hạn và đối chiếu đúng phía giúp chọn cách sửa có thể kiểm chứng.

