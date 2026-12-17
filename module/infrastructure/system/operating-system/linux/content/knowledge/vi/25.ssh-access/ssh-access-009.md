# Local forwarding, remote forwarding, SOCKS và jump host

## 1. Đọc đường đi trước khi chọn tùy chọn

SSH ngoài việc mở shell còn có thể mang các kết nối TCP qua một transport đã mã hóa. Với quản trị Linux trên Ubuntu, chức năng này thường dùng để truy cập một cổng nội bộ, trình diễn một dịch vụ đang chạy ở máy trạm, hoặc đi tới máy chủ chỉ có thể tiếp cận qua bastion.

Một tunnel cần được mô tả bằng bốn dữ kiện:

1. Máy nào chạy lệnh `ssh` ban đầu.
2. Listener nằm ở máy nào, địa chỉ bind và cổng là gì.
3. Máy nào mở TCP connection cuối tới dịch vụ đích.
4. Ai được phép sử dụng listener và ai xác thực tại dịch vụ đích.

Từ “local” và “remote” được xét theo phía client của lệnh SSH đó. Nếu bạn SSH vào gateway rồi chạy thêm một lệnh SSH ở đó, gateway trở thành client của lệnh thứ hai; không tiếp tục gọi laptop là local cho mọi lệnh.

### 1.1. Bảng lựa chọn

| Nhu cầu | Dùng | Listener | Máy mở kết nối tới dịch vụ |
| --- | --- | --- | --- |
| Ứng dụng trên máy trạm cần một cổng ở mạng server | `-L` | Máy chạy SSH client | SSH server đích của transport |
| Người ở server cần truy cập dịch vụ phía máy trạm | `-R` | SSH server | Máy chạy SSH client |
| Ứng dụng chọn nhiều đích qua SOCKS | `-D` | Máy chạy SSH client | SSH server, theo yêu cầu SOCKS |
| Đăng nhập SSH vào máy nội bộ qua bastion | `-J` hoặc `ProxyJump` | Không cần tạo cổng local riêng | Bastion mở kết nối tới cổng SSH của máy cuối |

`-L` và `-R` trong bài là các TCP forwarding có đích cố định. `-D` là dynamic forwarding, nơi mỗi yêu cầu SOCKS có thể nêu đích khác. Đây không phải việc đổi bảng định tuyến của toàn máy.

Cơ chế channel của SSH cho phép nhiều luồng hoạt động trên cùng kết nối mã hóa, như được mô tả trong [RFC 4254, SSH Connection Protocol](https://www.rfc-editor.org/rfc/rfc4254.html). Tuy nhiên, có một transport hoạt động chưa có nghĩa mọi dịch vụ đích đều truy cập được.

### 1.2. Phạm vi mã hóa và giới hạn

Ví dụ local forwarding tới máy thứ ba:

~~~text
Ứng dụng C -> listener trên C
                 ||
                 || SSH được mã hóa giữa C và S
                 \/
              sshd trên S -> dịch vụ trên T
~~~

Đoạn S đến T là một kết nối riêng. Nếu ứng dụng dùng HTTP thuần, SSH không tự thêm TLS cho đoạn S đến T. Nếu dùng HTTPS, vẫn cần xác minh chứng thư và tên dịch vụ đúng. Tunnel không thay thế đăng nhập database, token API, TLS hay quyền của ứng dụng.

Các ví dụ `-L`, `-R`, `-D` ở đây chuyển TCP. Không suy ra rằng UDP, DNS của mọi ứng dụng, broadcast hay toàn bộ lưu lượng hệ điều hành sẽ đi qua. Một ứng dụng bỏ qua proxy hoặc dùng giao thức khác vẫn có thể đi trực tiếp.

Loopback chỉ giới hạn đường truy cập theo host/network namespace, không xác thực từng người dùng. Một tài khoản khác trên cùng host có thể kết nối một TCP listener ở `127.0.0.1` nếu không có kiểm soát bổ sung. Vì vậy giữ cơ chế xác thực của dịch vụ.

## 2. Lab Ubuntu và điều kiện bắt đầu

### 2.1. Ba máy và các dịch vụ đã chuẩn bị

| Ký hiệu | Vai trò | Dữ kiện mẫu |
| --- | --- | --- |
| C | Máy trạm Ubuntu, chạy OpenSSH client | `192.0.2.10`; HTTP demo C tại `127.0.0.1:8081`, nội dung nhận diện `C-DEMO` |
| S | Gateway/bastion Ubuntu, có OpenSSH server | `198.51.100.10:22`, user `tunnel`; HTTP demo S tại `127.0.0.1:8080`, nội dung `S-DEMO` |
| T | Máy nội bộ sau S | `10.20.0.10:22`, user `appadmin`; HTTP demo T tại `10.20.0.10:8080`, nội dung `T-DEMO` |

`192.0.2.0/24` và `198.51.100.0/24` là địa chỉ minh họa, không phải server công cộng để thử. `10.20.0.10` là dữ kiện mạng riêng của lab. Thay bằng IP và tuyến thật. Tên `app.lab.example.test` chỉ dùng trong nhánh DNS nếu đã được cấu hình phân giải trên S.

Lab giả định:

- C kết nối SSH được tới S; S kết nối được tới T.
- C chưa có tuyến trực tiếp tới T. S có quyền mở các kết nối TCP cần thiết.
- Host key của S và T đã được xác minh qua nguồn tin cậy; user/key/MFA đã được cấp đúng mục đích.
- Ba HTTP demo là dịch vụ thử, không chứa dữ liệu thật và có thể dừng sau buổi học. Có thể dùng dịch vụ HTTP có sẵn của lab thay cho các marker nêu trên.
- Cổng 18080, 18081, 18082 và 1080 chưa bị chiếm trên đúng máy sẽ bind.
- Policy của S cho phép ca forwarding đang thử; remote forwarding ở ca chính bị giới hạn loopback, không có `GatewayPorts yes` buộc wildcard.

Các lệnh được cung cấp để người học chạy trong môi trường Ubuntu của mình. Những chuỗi kết quả như `S-DEMO` là tiêu chí dự kiến của dữ kiện lab, không phải báo cáo đã chạy thành công trên máy của bạn.

### 2.2. Kiểm tra công cụ và đường truy cập

Trên C:

~~~bash
ssh -V
command -v curl
command -v ss
ssh tunnel@198.51.100.10
~~~

Nếu thiếu công cụ, cài gói theo quy trình quản trị Ubuntu, chẳng hạn `openssh-client`, `curl` và `iproute2` bằng APT. SSH server phải được cài và vận hành trên S/T từ trước; bài không yêu cầu đổi cổng, tắt xác thực hay chỉnh firewall đại trà.

Từ một shell quản trị hợp lệ trên S, xác nhận dịch vụ của S và khả năng tới T:

~~~bash
curl --noproxy '*' --max-time 10 http://127.0.0.1:8080/
curl --noproxy '*' --max-time 10 http://10.20.0.10:8080/
~~~

Trên C, xác nhận dịch vụ dùng cho remote forwarding:

~~~bash
curl --noproxy '*' --max-time 10 http://127.0.0.1:8081/
~~~

Dừng và sửa các điều kiện này nếu chưa đạt. Tunnel không chữa được một dịch vụ đích đang tắt hay S không có route đến T.

### 2.3. Những tùy chọn dùng trong bài

| Tùy chọn | Ý nghĩa trong ca lab |
| --- | --- |
| `-N` | Không chạy remote command; phù hợp một kết nối chỉ làm forwarding |
| `-T` | Không cấp pseudo-terminal |
| `-p 22` | Cổng SSH của S/T, khác các cổng được forward |
| `ExitOnForwardFailure=yes` | Thoát nếu không thiết lập được forwarding yêu cầu, ví dụ bind/listen thất bại |
| `ControlMaster=no` và `ControlPath=none` | Tạo transport riêng cho lab, tránh dùng lại master khó theo dõi |
| `-v` hoặc `-vv` | Thêm chẩn đoán client khi cần |

Chạy foreground trong buổi đầu. Một terminal “đứng yên” sau xác thực với `-N` có thể là hoạt động bình thường vì không có shell để hiển thị. Dùng terminal khác kiểm tra listener và gửi request.

`ExitOnForwardFailure` không kiểm tra trước rằng mỗi request sau này sẽ đến được ứng dụng cuối. Nếu listener đã tạo nhưng T tắt dịch vụ, SSH có thể tiếp tục chạy trong khi channel kết nối đích lỗi. Điều kiện này được phân biệt rõ trong [ssh_config(5), ExitOnForwardFailure](https://man.openbsd.org/ssh_config#ExitOnForwardFailure).

## 3. Local forwarding: listener ở C, đích được gọi từ S

### 3.1. Cú pháp và cách đọc

~~~text
ssh -L [bind_trên_C:]cổng_trên_C:host_đích_nhìn_từ_S:cổng_đích user@S
~~~

Các trường của một ví dụ:

~~~text
-L 127.0.0.1:18080:127.0.0.1:8080
   └ listener C ┘ └ đích từ S ┘

Ứng dụng C -> C:18080 ==SSH C-S==> S -> S-loopback:8080
~~~

Hai chuỗi `127.0.0.1` nằm ở hai host khác nhau. Chuỗi thứ nhất là địa chỉ bind trên C. Chuỗi thứ hai là đích mà S sẽ kết nối, nên nó trỏ loopback của S.

### 3.2. Truy cập HTTP chỉ nghe loopback của S

Trên C, terminal 1:

~~~bash
ssh -N -T \
    -o ControlMaster=no \
    -o ControlPath=none \
    -o ExitOnForwardFailure=yes \
    -L 127.0.0.1:18080:127.0.0.1:8080 \
    tunnel@198.51.100.10
~~~

Sau khi xác thực, giữ terminal 1 mở. Trên C, terminal 2:

~~~bash
ss -ltnp 'sport = :18080'
curl --noproxy '*' --max-time 10 http://127.0.0.1:18080/
~~~

Kỳ vọng: listener tại `127.0.0.1:18080` thuộc tiến trình SSH của bạn và HTTP trả marker của S. Việc mở được `18080` bằng kiểm tra TCP chỉ xác minh một phần; cần request đúng giao thức để chứng minh ứng dụng đích trả lời.

`--noproxy '*'` trong phép thử trực tiếp giúp curl bỏ qua các biến proxy và kết nối đúng listener local. Đừng để một proxy doanh nghiệp hoặc `NO_PROXY` vô tình làm sai đường kiểm tra.

Không cần mở inbound firewall trên S cho cổng 18080: listener đó nằm ở C. S cần cho phép kết nối SSH và kết nối outbound tới đích được chỉ định; nếu đích là loopback trên S thì không có một cổng 18080 mới trên S.

### 3.3. Local forwarding tới T

Dừng tunnel trước bằng Ctrl+C trong terminal 1, hoặc dùng một cổng local riêng cho ca này:

~~~bash
ssh -N -T \
    -o ControlMaster=no \
    -o ControlPath=none \
    -o ExitOnForwardFailure=yes \
    -L 127.0.0.1:18082:10.20.0.10:8080 \
    tunnel@198.51.100.10
~~~

Trên C:

~~~bash
curl --noproxy '*' --max-time 10 http://127.0.0.1:18082/
~~~

Kỳ vọng là `T-DEMO`. S mở TCP tới `10.20.0.10:8080`; C không cần có route trực tiếp tới T. T thường thấy source là địa chỉ S dùng cho kết nối tới mạng T, không phải địa chỉ TCP ban đầu của ứng dụng trên C. ACL của T phải xét đúng source này.

Nếu thay IP đích bằng `app.lab.example.test` trong trường đích của `-L`, tên đó được xử lý ở phía kết nối đích trên S. Còn tên `S` sau dấu `@` cần được client/proxy tương ứng tìm tới. Phân biệt hai tên để chẩn đoán DNS đúng nơi.

Cú pháp và hành vi của `-L`, `-R`, `-D` và `-J` có thể tra theo bản cài tại `man ssh` hoặc [ssh(1) của Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/ssh.1.html).

### 3.4. HTTPS và tên dịch vụ

Nếu dịch vụ là HTTPS, truy cập `https://127.0.0.1:18082` có thể sai tên chứng thư hoặc virtual host. Không dùng `curl -k` làm cách sửa mặc định. Giữ URL/tên dịch vụ đúng và ánh xạ điểm kết nối local bằng cơ chế client hỗ trợ, ví dụ `curl --connect-to` cho ca lab đã biết rõ tên TLS.

Ví dụ độc lập: T có HTTPS hợp lệ cho `app.lab.example.test:443`, tunnel local là `18443:10.20.0.10:443`. Khi đó:

~~~bash
curl --noproxy '*' --max-time 10 \
    --connect-to app.lab.example.test:443:127.0.0.1:18443 \
    https://app.lab.example.test/
~~~

Chỉ chạy khi CA/chứng thư và ứng dụng được chuẩn bị đúng. `--connect-to` đổi điểm kết nối, giữ tên URL cho xác minh TLS và giao thức ứng dụng; xem [curl, --connect-to](https://curl.se/docs/manpage.html#--connect-to).

## 4. Remote forwarding: listener ở S, đích được gọi từ C

### 4.1. Đổi phía listener, giữ cách đọc rõ ràng

~~~text
ssh -R [bind_trên_S:]cổng_trên_S:host_đích_nhìn_từ_C:cổng_đích user@S
~~~

Ca lab:

~~~text
Người dùng trên S -> S-loopback:18081
                           ||
                           || qua SSH đã được C mở tới S
                           \/
                      C -> C-loopback:8081
~~~

SSH transport ban đầu vẫn do C khởi tạo tới S. Khi một người kết nối listener trên S, dữ liệu của channel đi về phía C, rồi client SSH trên C mở TCP tới đích. Vì vậy C có thể ở sau NAT mà không cần nhận một kết nối SSH inbound mới, miễn đường outbound tới S được phép và được duy trì.

Đây là khả năng nối mạng cần được phê duyệt trong môi trường vận hành; không tự dùng remote forwarding để vượt chính sách phân đoạn mạng.

### 4.2. Cho S đọc dịch vụ thử của C qua loopback

Trên C, terminal giữ tunnel:

~~~bash
ssh -N -T \
    -o ControlMaster=no \
    -o ControlPath=none \
    -o ExitOnForwardFailure=yes \
    -R 127.0.0.1:18081:127.0.0.1:8081 \
    tunnel@198.51.100.10
~~~

Lần này `127.0.0.1` trước 18081 là listener trên S; `127.0.0.1:8081` cuối là dịch vụ ở C.

Trong một shell quản trị khác trên S:

~~~bash
ss -ltnp 'sport = :18081'
curl --noproxy '*' --max-time 10 http://127.0.0.1:18081/
~~~

Kỳ vọng là `C-DEMO`. Có thể cần sudo để thấy đầy đủ PID của listener trên server; không cần sudo chỉ để curl vào cổng không đặc quyền này.

Nếu cổng 18081 đã bị chiếm trên S hoặc server từ chối forwarding, đọc lỗi ở terminal C. Nếu listener tồn tại nhưng C:8081 tắt, lỗi thường chỉ xuất hiện khi có người thử dùng tunnel. Đó là hai lớp lỗi khác nhau.

### 4.3. Bind remote chịu policy của server

`GatewayPorts` trong `sshd_config` kiểm soát bind của remote forwarding:

| Giá trị phía server | Tác động cần biết |
| --- | --- |
| `no` | Buộc remote forwarding về loopback |
| `yes` | Buộc bind wildcard; có thể làm phạm vi rộng hơn địa chỉ client mong muốn |
| `clientspecified` | Cho phép client chọn địa chỉ bind, trong các giới hạn còn lại |

Đừng kết luận remote listener chỉ nội bộ dựa trên chuỗi `-R 127.0.0.1:...` nếu server đang ép wildcard. Xác minh listener thực bằng `ss` và policy hiệu lực trước khi cho phép sử dụng. Ý nghĩa ba giá trị được mô tả trong [sshd_config(5), GatewayPorts](https://man.openbsd.org/sshd_config#GatewayPorts).

Bài giữ loopback và không cần đổi `GatewayPorts`. Nếu yêu cầu chia sẻ cho một máy khác, phải chọn địa chỉ cụ thể, kiểm soát firewall/ACL và xác thực ứng dụng, rồi kiểm tra từ cả phía được phép và không được phép. `0.0.0.0`, `*` hoặc địa chỉ trống không phải một lựa chọn mặc định cho buổi lab.

Loopback remote vẫn có thể được các user khác trên S sử dụng. Nếu dịch vụ C chỉ tin rằng mọi truy cập từ loopback là quản trị viên, tunnel có thể mở rộng tập người có khả năng gọi nó. Cần đánh giá quyền tại dịch vụ, không chỉ việc SSH đã xác thực user `tunnel`.


## 5. Dynamic forwarding: SOCKS chọn đích theo từng request

### 5.1. Listener SOCKS ở C

`-D` tạo SOCKS proxy trên client. Mỗi ứng dụng kết nối proxy và yêu cầu một host/cổng cụ thể; không phải cố định một đích ở ngay dòng lệnh SSH:

~~~text
Ứng dụng có SOCKS trên C
        |
        v
 C-loopback:1080 ==SSH C-S==> S -> host/cổng do ứng dụng yêu cầu
~~~

Trên C:

~~~bash
ssh -N -T \
    -o ControlMaster=no \
    -o ControlPath=none \
    -o ExitOnForwardFailure=yes \
    -D 127.0.0.1:1080 \
    tunnel@198.51.100.10
~~~

Trong terminal khác:

~~~bash
ss -ltnp 'sport = :1080'
curl --noproxy '' \
    --proxy socks5h://127.0.0.1:1080 \
    --max-time 10 \
    http://10.20.0.10:8080/
~~~

`socks5h://` yêu cầu proxy xử lý tên đích khi URL có hostname. Với URL là IP như trên, không có lookup tên T cần thực hiện. `--noproxy ''` xóa danh sách bypass của curl cho phép thử này, để `NO_PROXY` của môi trường không làm request bỏ qua SOCKS.

Một HTTP proxy và SOCKS proxy nói hai giao thức khác nhau. Lệnh `curl http://127.0.0.1:1080/` trực tiếp coi 1080 như một HTTP server sẽ không phải phép thử đúng. Cần dùng tùy chọn proxy của ứng dụng.

### 5.2. Ai phân giải DNS?

Nếu S phân giải được `app.lab.example.test` tới T còn C không biết tên đó, thử:

~~~bash
curl --noproxy '' \
    --proxy socks5h://127.0.0.1:1080 \
    --max-time 10 \
    http://app.lab.example.test:8080/
~~~

So sánh hai dạng của curl:

| Dạng proxy | Nơi xử lý tên đích của URL trong ca SOCKS |
| --- | --- |
| `socks5://127.0.0.1:1080` | Curl trên C phân giải tên trước rồi gửi địa chỉ tới proxy |
| `socks5h://127.0.0.1:1080` | Curl gửi hostname trong yêu cầu SOCKS để phía proxy xử lý |
| `--socks5-hostname 127.0.0.1:1080` | Một cách biểu đạt khác cho yêu cầu proxy phân giải tên |

Sự khác biệt này được curl mô tả tại [--socks5](https://curl.se/docs/manpage.html#--socks5) và [--socks5-hostname](https://curl.se/docs/manpage.html#--socks5-hostname). Với OpenSSH `-D`, kết nối đích được thực hiện qua phía S; ứng dụng phải thật sự gửi hostname để lookup diễn ra ở phía đó.

Đừng báo “DNS đã qua tunnel” chỉ vì bật SOCKS trong giao diện trình duyệt. Kiểm tra tùy chọn DNS của chính ứng dụng, bypass, extension và các cơ chế như DNS over HTTPS theo chính sách của lab. Một ứng dụng tự phân giải tên trước hoặc không dùng SOCKS sẽ có đường DNS khác.

### 5.3. SOCKS không tự trở thành VPN

Các biến `HTTP_PROXY`, `HTTPS_PROXY` hoặc cấu hình proxy của một chương trình không buộc mọi process tuân theo. Các ứng dụng có thể bỏ qua proxy, có danh sách bypass hoặc chỉ hỗ trợ HTTP proxy. Cũng không nên giả định mọi biến môi trường đều dùng cùng chữ hoa/chữ thường và cùng cú pháp.

SOCKS listener của OpenSSH không tự cung cấp một hệ thống đăng nhập riêng cho người dùng proxy. Vì vậy:

- Bind rõ `127.0.0.1` cho lab.
- Không dùng `-D 0.0.0.0:1080` để chia sẻ tùy tiện.
- Xem cả user/process cùng máy có thể sử dụng listener.
- Giữ xác thực và TLS của dịch vụ cuối.
- Tắt cấu hình proxy của ứng dụng sau buổi học để tránh những lần truy cập sau bị lỗi hoặc đi sai đường.

Một proxy động có phạm vi đích rộng hơn một `-L` cố định nếu server không giới hạn request. Khi chỉ cần một dịch vụ, một local forward có đích rõ cùng policy `PermitOpen` có thể dễ quản lý hơn. Việc chọn công cụ phải khớp mục đích và quyền mạng được cấp.

### 5.4. Biến thể remote SOCKS

Một số phiên bản OpenSSH hỗ trợ `-R` chỉ có cổng, không có host/cổng đích, để tạo SOCKS listener phía remote. Khi đó đích động được mở từ phía client C. Cú pháp này khác `-D` và khác `-R port:host:hostport` cố định.

Đây không phải ca chính của bài. Nếu sử dụng, phải kiểm tra phiên bản, bind của server và `PermitRemoteOpen` phía client để giới hạn đích động. Không nhầm `PermitRemoteOpen` với `PermitOpen` của sshd hoặc cho rằng nó tự giới hạn mọi remote forward cố định.

## 6. Jump host: SSH tới T qua S

### 6.1. Hai lần xác thực, không chép khóa lên bastion

`ProxyJump` dùng một kết nối SSH tới S để mở đường TCP tới cổng SSH của T. Client trên C vẫn thực hiện kết nối SSH tới T qua đường đó:

~~~text
C --SSH xác thực S--> S --TCP--> T:22
 \________________ SSH tới T ______________/
       Client C xác minh host key T
       và xác thực user appadmin tại T
~~~

S biết đích và metadata kết nối mà nó chuyển tiếp, nhưng luồng SSH C–T có mã hóa riêng. Một bastion độc hại có thể chặn, làm gián đoạn hoặc thử đưa C tới máy khác; kiểm tra host key T là phần ngăn việc chấp nhận một máy thay thế không đúng danh tính.

Trên C:

~~~bash
ssh -J tunnel@198.51.100.10 \
    appadmin@10.20.0.10
~~~

Cần quyền đăng nhập S, quyền TCP forwarding phù hợp trên S và quyền đăng nhập T. Một shell trên S mở được không tự chứng minh forwarding tới T:22 được cho phép.

Không cần `-A` và không cần chép private key của T lên S cho cách dùng này. Client C có thể dùng key/agent cục bộ để xác thực riêng với từng host. Agent forwarding là tính năng khác: nó có thể cho host remote yêu cầu agent ký bằng các danh tính đã nạp. Đừng bật chỉ để làm ProxyJump hoạt động.

`-p` áp dụng cho host cuối của lệnh chính; không mặc định đặt cổng cho mọi jump host. Khi cổng, user hay key khác nhau, cấu hình từng host là cách rõ hơn.

### 6.2. Cấu hình từng host trong ~/.ssh/config

Ví dụ trên C, các private key dưới đây đã được tạo/cấp từ trước:

~~~sshconfig
Host lab-gateway
    HostName 198.51.100.10
    Port 22
    User tunnel
    IdentityFile ~/.ssh/id_ed25519_lab_gateway
    IdentitiesOnly yes
    ForwardAgent no

Host lab-app
    HostName 10.20.0.10
    Port 22
    User appadmin
    IdentityFile ~/.ssh/id_ed25519_lab_app
    IdentitiesOnly yes
    ProxyJump lab-gateway
    ForwardAgent no
~~~

Đặt các khối cụ thể ở vị trí phù hợp so với `Host *` có sẵn; đa số tùy chọn client dùng giá trị gặp đầu tiên. Không ghi đè toàn bộ config hiện có chỉ để thêm hai khối. Nếu thêm tệp mới, chuẩn bị thư mục và quyền thuộc user:

~~~bash
install -d -m 700 ~/.ssh
chmod 600 ~/.ssh/config
~~~

`chmod` trên chỉ dùng khi tệp config đã tồn tại và thuộc user của bạn. Kiểm tra owner, đường dẫn và symlink trước khi thay quyền; không chạy chmod đệ quy mọi key trong máy.

Kiểm tra cấu hình tính ra trước khi kết nối:

~~~bash
ssh -G lab-gateway
ssh -G lab-app
ssh lab-app
~~~

`ssh -G` in kết quả đánh giá config của client rồi thoát; nó không kiểm tra mạng, quyền forwarding của S, key/MFA hay dịch vụ SSH của T. Đọc các trường `hostname`, `user`, `port`, `identityfile` và `proxyjump` liên quan. Với config có `Match exec` hoặc hook do bạn quản lý, hiểu các lệnh được tham chiếu trước khi đánh giá.

Các tùy chọn command line của host cuối nhìn chung không tự cấu hình mọi jump host. Ví dụ `ssh -i key_T -J lab-gateway lab-app` không phải cách đặt key S là `key_T`. Dùng khối riêng cho S, như khuyến nghị về jump-host config trong [ssh(1), -J](https://manpages.ubuntu.com/manpages/noble/man1/ssh.1.html#-J).

### 6.3. Hostname nội bộ và policy của bastion

Nếu `HostName` của T là tên nội bộ chỉ S phân giải được, ProxyJump thông thường đưa tên/cổng đó tới phía S để mở kết nối. Những tùy chọn canonicalization hoặc ProxyCommand tùy chỉnh có thể làm cách xử lý khác; đối chiếu `ssh -G`, log `-v` và cấu hình thật thay vì mặc định rằng mọi lookup diễn ra cùng nơi.

Bastion có thể giới hạn destination string bằng `PermitOpen`. Cấu hình cho phép `10.20.0.10:22` không nên được coi tự động tương đương một request `app.lab.example.test:22`. Cần khớp tên/địa chỉ mà client gửi cùng policy được cấp. Một giới hạn tên chuỗi không tự là cơ chế xác minh toàn bộ đường DNS.

### 6.4. Đi qua nhiều jump host

Dạng command line:

~~~bash
ssh -J user1@jump1.lab.example.test,user2@jump2.lab.example.test \
    appadmin@10.20.0.10
~~~

Mỗi hop phải được cấp quyền và có đường tới hop kế tiếp. Quản lý host key/user/key/cổng cho từng hop, kiểm tra log theo thứ tự, không chép private key giữa các máy cho tiện.

Nhiều hop tăng các điểm có thể lỗi và phạm vi quản lý, không tự tăng quyền truy cập. Bài lab chính chỉ dùng một bastion để người học nhìn rõ kết quả.

### 6.5. Kết hợp jump host và local forwarding

Muốn tới một dịch vụ chỉ nghe loopback trên T, có thể để SSH server cuối là T qua jump S:

~~~bash
ssh -N -T \
    -o ControlMaster=no \
    -o ControlPath=none \
    -o ExitOnForwardFailure=yes \
    -L 127.0.0.1:18083:127.0.0.1:8080 \
    lab-app
~~~

Ở lệnh này, `127.0.0.1:8080` là loopback của T, vì T là SSH server cuối. `ProxyJump lab-gateway` chỉ tạo đường vận chuyển tới T.

Ca này chỉ dùng khi lab có HTTP trên loopback T. Nó độc lập với dịch vụ T tại `10.20.0.10:8080` trong bảng ban đầu; không suy ra rằng một socket bind duy nhất trên IP mạng cũng nghe trên loopback. Trước khi chạy, xác nhận dịch vụ loopback bằng console/shell hợp lệ trên T.

So sánh:

| Lệnh | `127.0.0.1` ở trường đích chỉ ai? |
| --- | --- |
| `ssh -L ...:127.0.0.1:8080 tunnel@S` | S |
| `ssh -J S -L ...:127.0.0.1:8080 appadmin@T` | T |
| `ssh -R ...:127.0.0.1:8081 tunnel@S` chạy trên C | C |

## 7. Giới hạn forwarding phía server

### 7.1. Các lớp policy cần đọc

Một request hợp lệ về cú pháp vẫn có thể bị từ chối bởi policy, key hoặc mạng. Tại SSH server liên quan, kiểm tra các lớp:

| Lớp | Điều khiển chính | Phạm vi |
| --- | --- | --- |
| Toàn bộ forwarding | `DisableForwarding` | Có thể chặn các loại forwarding dù tùy chọn riêng cho phép |
| TCP forwarding | `AllowTcpForwarding` | Cho phép local/remote theo góc nhìn client, hoặc chặn TCP forwarding |
| Đích TCP do server mở | `PermitOpen` | Giới hạn đích của các request như `-L`, `-D` và đường TCP của jump host |
| Listener của remote TCP | `PermitListen` | Giới hạn địa chỉ/cổng được yêu cầu cho `-R` |
| Bind remote | `GatewayPorts` trong sshd | Tiếp tục giới hạn hoặc ép địa chỉ bind của remote forward |
| Key/certificate | `restrict`, `no-port-forwarding`, `permitopen`, `permitlisten` và quyền certificate nếu áp dụng | Có thể thu hẹp thêm quyền của danh tính đăng nhập |
| Mạng/ứng dụng | Route, firewall, service bind, authentication | Vẫn phải cho phép kết nối đích riêng |

`GatewayPorts` trong client config và trong server config là hai ngữ cảnh khác nhau. Client ảnh hưởng local forwarding; server ảnh hưởng remote forwarding. Không thay một bên rồi kỳ vọng mọi loại bind đổi theo.

`PermitListen` không phải whitelist của dịch vụ cuối C sẽ gọi ở ca `-R` cố định. Nó giới hạn listener phía S. Server không nhận cùng thông tin đích C như ở request local forwarding, nên không được tuyên bố `PermitOpen` trên S đủ kiểm soát mọi đích phía C của fixed remote forwarding.

Quyền key, certificate và daemon cùng tham gia đánh giá; một lớp cho phép không bỏ qua lớp hạn chế khác. Tùy chọn `ForceCommand` hay `internal-sftp` cũng không tự là bằng chứng mọi forwarding đã bị tắt.

### 7.2. Ví dụ phân tích policy cho một user riêng

Đây là ví dụ để đọc và tính cấu hình, không chép vào daemon của lab đang dùng chung các ca:

~~~sshdconfig
Match User tunnel-web
    AllowTcpForwarding local
    PermitOpen 10.20.0.10:8080
~~~

Ý định: user riêng `tunnel-web` được yêu cầu TCP đích `10.20.0.10:8080` qua local/dynamic forwarding, nhưng không được remote TCP forwarding bởi dòng `AllowTcpForwarding local`. Nếu request SOCKS chọn cổng khác, nó không được tự động bỏ qua `PermitOpen`.

Hai dòng này không tạo một tài khoản bị cô lập hoàn chỉnh. Nếu user còn shell/exec và quyền chạy công cụ trên S, họ có thể có những cách mạng khác theo quyền hệ điều hành. Thiết kế tài khoản chỉ làm tunnel cần xét shell, exec, filesystem, key, egress và các quyền khác; bài không gọi đoạn trên là một sandbox.

Với remote-only user, cần xét `AllowTcpForwarding remote` cùng listener được cấp, chẳng hạn `PermitListen 127.0.0.1:18081`, và `GatewayPorts`. Địa chỉ `localhost` trong request có thể được xử lý khác chuỗi `127.0.0.1`/`::1`; dùng cùng dạng đã lập kế hoạch và xác minh listener thật.

### 7.3. Kiểm tra cấu hình trước khi áp dụng

Trên S, nếu bạn là người quản trị có quyền đọc policy:

~~~bash
sudo /usr/sbin/sshd -t
sudo /usr/sbin/sshd -T \
    -C user=tunnel,addr=192.0.2.10,host=client.lab.example.test,laddr=198.51.100.10,lport=22
~~~

Thay dữ kiện bằng kết nối thật mà S nhìn thấy, đặc biệt khi có NAT. `host` trong `-C` là tên nguồn của client, không phải tên S. Nếu service chạy với file `-f` hoặc tham số `-o` riêng, kiểm tra phải tái hiện đúng nguồn/tham số đó.

`-t` xác minh cấu hình, không chứng minh user mở được từng tunnel. `-T -C` tính policy cho ngữ cảnh giả định, không kiểm tra ACL của mạng T hay ứng dụng cuối. Sau khi đổi daemon, phải backup, validate và áp dụng theo unit thực rồi thử transport mới. Không restart SSH giữa buổi chỉ để sửa một flag client.

OpenSSH mô tả các giới hạn này trong [sshd_config(5)](https://man.openbsd.org/sshd_config). Trang “latest” có thể có directive mới hơn bản Ubuntu đang cài; luôn tra `man sshd_config` tại máy và dùng kiểm tra cú pháp của đúng binary.


## 8. Kiểm chứng theo từng lớp

### 8.1. Lớp 1: SSH transport và danh tính

Kiểm tra rằng client tới đúng S, host key được xác minh và user đã xác thực. Với jump host, kiểm tra cả S và T. Khi cần xem tiến trình:

~~~bash
ssh -vv -J lab-gateway lab-app
~~~

Không dùng `StrictHostKeyChecking=no` hoặc xóa `known_hosts` để “sửa tunnel”. Một cảnh báo host key đổi là vấn đề danh tính cần xác minh độc lập. Nếu key hợp lệ đã thay theo quy trình, cập nhật đúng entry sau khi đối chiếu nguồn tin cậy.

Log verbose có thể chứa user, hostname, đường dẫn key, fingerprint và thông tin nội bộ. Chia sẻ phần cần thiết và loại bỏ bí mật; không dán private key hoặc token vào báo cáo.

### 8.2. Lớp 2: Listener đúng máy và đúng phạm vi

| Ca | Kiểm tra ở đâu | Cổng lab |
| --- | --- | --- |
| `-L` tới S | C | 18080 |
| `-L` tới T | C | 18082 |
| `-R` từ C tới S | S | 18081 |
| `-D` | C | 1080 |
| `-J` đơn thuần | Kiểm tra đường SSH từng hop | Không cần một cổng local mới |

Dùng `ss -ltnp` trên đúng host. Đọc cả địa chỉ bind, không chỉ số cổng. `127.0.0.1:18080`, `0.0.0.0:18080` và `[::]:18080` có phạm vi khác nhau. Với IPv6 wildcard, khả năng nhận cả IPv4 phụ thuộc hệ thống/socket; không suy từ một dòng output rằng mọi họ địa chỉ đã được giới hạn đúng.

Dùng cổng lớn hơn 1024 cho lab để tránh cần quyền root chỉ vì bind cổng đặc quyền. Không chạy toàn bộ SSH client bằng sudo để chữa `Address already in use` hoặc policy forwarding bị từ chối; cách đó còn có thể đổi key, config và known_hosts đang dùng.

### 8.3. Lớp 3: Kết nối từ phía mở đích

Nếu local forwarding tới T lỗi, kiểm tra S tới T. Nếu remote forwarding tới C-loopback lỗi, kiểm tra C tới dịch vụ local. Nếu SOCKS gửi hostname, kiểm tra lookup và TCP ở phía phù hợp với request.

Ví dụ trên S:

~~~bash
ip route get 10.20.0.10
getent ahosts app.lab.example.test
curl --noproxy '*' --max-time 10 http://10.20.0.10:8080/
~~~

Tên trong lệnh `getent` chỉ có ý nghĩa nếu đã dựng nhánh DNS của lab. Một lookup thành công không chứng minh cổng ứng dụng mở; route tồn tại cũng không chứng minh firewall hay authentication cho phép.

Trên C cho ca `-R`:

~~~bash
ss -ltnp 'sport = :8081'
curl --noproxy '*' --max-time 10 http://127.0.0.1:8081/
~~~

Chạy phép thử trực tiếp trên phía mở đích giúp tách lỗi tunnel khỏi lỗi dịch vụ. Không thay firewall giữa chừng khi chưa biết listener thực sự nằm ở đâu.

### 8.4. Lớp 4: Giao thức và quyền ứng dụng

Thành công TCP không đủ cho:

- HTTP trả đúng virtual host hoặc marker.
- TLS xác minh đúng tên và chuỗi chứng thư.
- Database chấp nhận user/password/certificate cần thiết.
- API chấp nhận token đúng phạm vi.
- Một giao thức có nhiều kết nối phụ hoạt động đầy đủ qua một cổng cố định.

Ví dụ local forwarding tới database có thể đưa TCP tới đúng server nhưng database vẫn từ chối user hoặc yêu cầu TLS. Đọc log ứng dụng và giữ cơ chế bảo vệ đúng; không đổi quyền database cho mọi host để làm bài thử xanh.

Nếu dịch vụ trả URL redirect sang tên/cổng khác, ứng dụng có thể tạo một kết nối mới ngoài forward ban đầu. Xác minh đường request tiếp theo. SOCKS hoặc thêm forward có thể phù hợp trong một số ca, nhưng phải có phạm vi được phép và không tự thay thế cấu hình dịch vụ đúng.

## 9. Vòng đời tunnel và dọn dẹp

### 9.1. Dừng một tunnel foreground

Các lệnh ca chính dùng `ControlPath=none`, chạy foreground và có terminal riêng. Khi thử xong, nhấn Ctrl+C tại terminal đó. Sau đó kiểm tra listener biến mất trên đúng host:

~~~bash
ss -ltnp 'sport = :18080'
~~~

Với `-R`, kiểm tra trên S. Sau một mất kết nối không sạch hoặc đứt mạng, trạng thái phía server có thể cần thời gian phát hiện; không tuyên bố đã đóng chỉ vì cửa sổ client mất. Đối chiếu PID/session và listener thực.

Không chạy `killall ssh`, `pkill ssh` hay dừng `ssh.service` để dọn một tunnel. Chúng có thể ảnh hưởng các phiên và tunnel khác. Dừng đúng tiến trình mà bạn đã tạo theo terminal/PID được ghi nhận.

### 9.2. Phát hiện mất transport

Có thể thêm vào client:

~~~sshconfig
ServerAliveInterval 30
ServerAliveCountMax 3
~~~

Hoặc dùng `-o` với cùng tên tùy chọn. Khi không nhận dữ liệu, cơ chế này gửi yêu cầu phản hồi trong kênh SSH; nếu liên tục không có phản hồi, client sẽ ngắt theo ngưỡng. Với ví dụ trên, khoảng phát hiện trong tình huống không phản hồi thường cỡ 90 giây, không phải một cam kết chính xác cho mọi trạng thái mạng.

Các tùy chọn này không khởi động lại SSH, không tự phục hồi ứng dụng và không kiểm tra health của HTTP/database cuối. Một S còn trả lời SSH trong khi T:8080 đã tắt vẫn có thể giữ transport sống. Theo dõi cả health ứng dụng nếu tunnel phục vụ công việc dài hạn.

Hành vi của `ServerAliveInterval` và `ServerAliveCountMax` được mô tả trong [ssh_config(5)](https://man.openbsd.org/ssh_config#ServerAliveInterval).

### 9.3. Background và supervision

`ssh -f -N ...` cho client chạy background sau xác thực. Nó thuận tiện nhưng làm việc tìm đúng tiến trình, log và kết thúc khó hơn; vì vậy bài học không dùng cho lần kiểm tra đầu. `ExitOnForwardFailure=yes` vẫn nên được xét khi chuyển sang background, cùng kiểm tra ứng dụng sau khi khởi chạy.

Một tunnel cần tồn tại lâu dài nên có người sở hữu, cấu hình được quản lý, log, cách dừng rõ ràng và supervisor phù hợp. Không nhét mật khẩu hoặc private key vào unit/script để tránh prompt. Nếu dùng systemd, phải xem context user, đường key/known_hosts, chính sách xác thực và phạm vi restart; một service liên tục tự khởi động cũng có thể liên tục tái mở một listener ngoài ý định.

Không có yêu cầu tunnel lâu dài trong lab này. Chạy thử, ghi bằng chứng rồi dừng là đủ.

### 9.4. Multiplexing làm việc dọn dẹp khác đi

Vận hành có thể dùng ControlMaster/ControlPersist để chia sẻ một transport. Khi đó đóng một shell con chưa chắc đóng master hay các forwarding gắn vào master. Các lệnh điều khiển như `ssh -O check`, `-O cancel` và `-O exit` cần đúng host/config/control socket; `exit` có thể đóng toàn bộ công việc đang dùng master đó.

Trong lab, tắt chia sẻ kết nối để quan sát dễ. Khi chuyển sang multiplexing, ghi ownership của từng forward và tác động trước khi hủy. Không dùng một lệnh `-O exit` không rõ master đang phục vụ ai.

### 9.5. Checklist kết thúc buổi học

- Dừng đúng transport đã tạo; kiểm tra local/remote listener không còn.
- Trả proxy của trình duyệt/curl/app về trạng thái trước buổi thử nếu có chỉnh.
- Dừng các HTTP demo thuộc buổi lab; giữ dịch vụ dùng chung theo thỏa thuận.
- Hoàn tác những thay đổi config client/server chỉ dành cho lab bằng diff/backup đã ghi.
- Xác nhận không để key riêng, token hoặc log nhạy cảm ở nơi chia sẻ.
- Ghi ca nào chưa kiểm chứng thay vì coi mọi đường mạng đã thành công.

## 10. Bảng chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng cần phân biệt | Bước kiểm tra phù hợp |
| --- | --- | --- |
| `Address already in use` với `-L`/`-D` | Cổng local trên C bị chiếm | `ss` trên C, chọn cổng lab khác hoặc dừng đúng owner; không tăng quyền |
| Remote forwarding setup failed | Bind cổng S lỗi hoặc policy từ chối | Log client, `ss` trên S, `AllowTcpForwarding`/`PermitListen`/key options |
| Listener local có nhưng request đích bị refused | Dịch vụ S/T không nghe hoặc sai địa chỉ đích | Curl trực tiếp từ S, service bind, route và cổng đích |
| `administratively prohibited` khi mở channel | Policy của server/key từ chối request | Kiểm tra ngữ cảnh user/key, `DisableForwarding`, `PermitOpen` và loại forward |
| SSH đứng yên sau xác thực | `-N` không mở shell, có thể bình thường | Kiểm tra listener ở terminal khác và gửi request ứng dụng |
| SOCKS có listener nhưng curl HTTP trực tiếp lỗi | Dùng sai giao thức ở cổng SOCKS | Dùng `--proxy socks5h://...` thay vì gọi HTTP vào 1080 |
| Tên nội bộ chỉ lỗi qua SOCKS | DNS được giải ở C hoặc bypass proxy | So sánh `socks5://`/`socks5h://`, `NO_PROXY` và DNS trên S |
| Tunnel tới IP được nhưng HTTPS báo sai tên | URL/SNI/host certificate không khớp | Giữ tên TLS đúng, dùng ánh xạ client phù hợp; không mặc định bỏ xác minh |
| `-R` truy cập được từ máy ngoài S ngoài ý định | Wildcard bind hoặc GatewayPorts phía server | Xem `ss` thực, policy hiệu lực, firewall và người có quyền sử dụng |
| `-R` listener có nhưng dịch vụ C không trả | Đích sau dấu `-R` nằm ở C, có thể sai port hoặc app tắt | Kiểm tra C:8081 trực tiếp; đọc client log khi request tới |
| Login S được nhưng `-J` không tới T | Bastion không mở được T:22 hoặc policy chặn | Route/firewall/`PermitOpen` trên S; sau đó xác thực và host key T |
| Key đúng T nhưng jump xác thực thất bại | Key/user/cổng S chưa được cấu hình riêng | Khối `Host lab-gateway` và config tính ra, không chỉ `-i` của host cuối |
| Host key changed | Danh tính máy hoặc ánh xạ đích thay đổi | Xác minh qua console/inventory; không xóa entry để thử vận may |
| Đóng shell mà cổng còn | Master/ControlPersist hoặc tiến trình khác giữ listener | PID/control socket và ownership; dừng đúng transport |
| Keepalive ổn nhưng HTTP lỗi | Transport sống, ứng dụng hoặc tuyến đích lỗi | Kiểm tra ứng dụng/route phía mở đích; ServerAlive không phải health HTTP |

Khi có nhiều lỗi, xử lý từ transport/danh tính, listener, đường đích tới giao thức ứng dụng. Ghi thời điểm thử và command line đã loại bí mật; không đổi đồng thời nhiều biến khiến kết quả khó giải thích.

## 11. Bài tập độc lập

### 11.1. Đề bài

Các tình huống dưới đây độc lập. Không tạo wildcard listener hay sửa policy quản trị thật chỉ để chứng minh một đáp án.

**Bài 1 — Hai loopback trong -L**

C chạy:

~~~bash
ssh -L 127.0.0.1:15432:127.0.0.1:5432 tunnel@S
~~~

Listener 15432 ở đâu? Cổng 5432 nằm trên host nào? Nếu database chỉ có trên T và S không chạy database, cần thay trường nào? User database có được xác thực chỉ nhờ SSH user `tunnel` không?

**Bài 2 — Chia sẻ demo bằng -R**

C có HTTP demo tại `127.0.0.1:8081`. C chạy remote forwarding chỉ bind `127.0.0.1:18081` ở S, server thực sự giữ loopback. Người dùng trên máy U khác S gọi `http://S:18081` nhưng không được. Điều này có chứng minh tunnel hỏng không? Cần thử ở đâu trước?

**Bài 3 — ExitOnForwardFailure**

Tunnel `-L` bind thành công, nhưng vài phút sau dịch vụ T:8080 tắt. Client SSH vẫn chạy dù có `ExitOnForwardFailure=yes`. Tại sao? Cần hai loại kiểm tra nào để báo tình trạng đúng?

**Bài 4 — SOCKS và DNS**

C không biết `app.lab.example.test`; S phân giải được và truy cập dịch vụ. Một lệnh curl dùng `socks5://` báo lỗi resolve ở C. Hãy sửa cách biểu đạt proxy, nêu tác động của `NO_PROXY` và lý do thay đổi đó không đưa mọi DNS của toàn máy qua SSH.

**Bài 5 — GatewayPorts**

User yêu cầu `-R 127.0.0.1:18081:127.0.0.1:8081` nhưng server có `GatewayPorts yes`. Có được kết luận listener chỉ loopback từ command line client không? Cần kiểm tra gì và vì sao `clientspecified` khác `yes`?

**Bài 6 — Jump host và key**

S yêu cầu key S, T yêu cầu key T. Một người chạy `ssh -i key_T -J userS@S userT@T`, lỗi xác thực xảy ra ở S, rồi đề nghị chép key T lên S và bật `-A`. Hãy đề xuất cấu hình khớp từng host và nêu hai lần kiểm tra host key phải giữ.

**Bài 7 — PermitOpen và remote target**

Admin S đặt `PermitOpen 10.20.0.10:8080` rồi kết luận mọi `-R` cố định của user không thể tới dịch vụ khác bên C. Kết luận sai ở điểm nào? Directive nào giới hạn listener remote? Có phải một allowlist destination phía server tự giới hạn được mọi hành vi mạng của user có shell không?

**Bài 8 — Điểm cuối của -L qua jump**

C chạy `ssh -J S -L 127.0.0.1:18083:127.0.0.1:8080 userT@T`. S và T đều có dịch vụ loopback 8080 khác nhau. Request tại C:18083 tới dịch vụ của ai? Việc đổi jump host có tự đổi host của loopback đích không?

**Bài 9 — Dọn tunnel**

Có hai SSH tunnel và một shell quản trị đang chạy. Một người đề xuất `pkill ssh` để đóng cổng lab 18080. Hãy nêu cách dừng có phạm vi rõ, bằng chứng cần kiểm tra sau dừng và yếu tố bổ sung khi có ControlMaster.

### 11.2. Tự đối chiếu

**Bài 1:** Listener ở C:15432; server S mở kết nối tới loopback S:5432. Nếu database thuộc T, trường đích phải là địa chỉ/tên T mà S truy cập được, chẳng hạn `10.20.0.10:5432`, cùng quyền/policy mạng phù hợp. SSH authentication không tự xác thực user database; giữ yêu cầu database/TLS.

**Bài 2:** Chưa chứng minh hỏng. Với bind loopback đúng, U không được truy cập listener qua địa chỉ mạng S là kết quả phù hợp. Trước tiên dùng `ss` và curl trên S; kỳ vọng marker C. Nếu muốn mở cho U, đó là thay đổi phạm vi riêng cần policy/ACL/xác thực và kiểm tra.

**Bài 3:** Tùy chọn xử lý việc thiết lập forward, không làm SSH thoát chỉ vì kết nối ứng dụng về sau bị lỗi. Theo dõi transport/listener và health ứng dụng riêng. Gửi request đúng giao thức sau setup, và trong thời gian sử dụng nếu cần.

**Bài 4:** Dùng `--proxy socks5h://127.0.0.1:1080` hoặc `--socks5-hostname`; với phép thử curl có thể xóa bypass bằng `--noproxy ''`. Chỉ chương trình/request dùng SOCKS với hostname theo cách đó mới có lookup phía proxy. Ứng dụng khác và các resolver khác của host không tự đổi.

**Bài 5:** Không. Server `GatewayPorts yes` có thể ép wildcard. Kiểm tra policy hiệu lực và `ss` trên S, rồi giới hạn phạm vi trước sử dụng. `clientspecified` cho client lựa chọn bind trong các giới hạn khác, còn `yes` ép wildcard theo cơ chế của sshd.

**Bài 6:** Tạo các khối `Host` riêng với `IdentityFile`, `User`, `Port` tương ứng và `ProxyJump` ở host T. Key có thể ở C; không cần chép key T lên S hay bật agent forwarding. Xác minh host key S và host key T độc lập; kiểm tra config S trước khi phân tích T.

**Bài 7:** Với fixed `-R`, C mở kết nối đích; `PermitOpen` trên S không phải giới hạn mọi target phía C. `PermitListen` giới hạn request listener remote và `GatewayPorts` kiểm soát bind. User có shell/exec còn có thể chạy công cụ theo quyền hệ điều hành, nên một allowlist forwarding không tạo sandbox toàn diện.

**Bài 8:** T mở kết nối đích cuối tới loopback của T. S chỉ là jump trong đường tới SSH server T. Đổi bastion không tự đổi nghĩa loopback của một forwarding kết thúc tại T, miễn endpoint T và cấu hình chính vẫn như cũ.

**Bài 9:** Với lab foreground không multiplex, Ctrl+C ở terminal tunnel 18080 và kiểm tra listener trên C đã mất. Nếu cần theo PID, đối chiếu command/owner/PID trước khi dừng đúng process. Với ControlMaster, xác định master và các forward dùng chung trước khi cancel/exit vì có thể ảnh hưởng công việc khác.

## 12. Phiếu thực hành và tiêu chí hoàn thành

### 12.1. Mẫu ghi kết quả

Điền kết quả thực tế, không chép chữ PASS khi chưa chạy:

~~~text
Ubuntu/OpenSSH client và server:
User/host key của C-S và C-T đã xác minh bằng nguồn nào:
Mục đích và phạm vi mạng được cấp:

Ca: -L / -R / -D / -J
Máy chạy lệnh:
Command/config đã dùng, loại bỏ bí mật:
Listener: host, bind address, port
Phía mở kết nối đích:
Destination string và nơi phân giải DNS:
Policy server/key liên quan:

Kết quả xác thực SSH:
Kết quả ss trên đúng host:
Request ứng dụng và nội dung/status nhận được:
TLS/application authentication nếu có:
Source mà dịch vụ cuối nhìn thấy:
Thời điểm, mã thoát và log cần thiết:

Cách dừng đúng tunnel:
Listener sau dừng:
Proxy/config/demo đã trả về trạng thái trước lab:
Điểm chưa kiểm chứng:
~~~

### 12.2. Điều kiện hoàn thành

Bài thực hành đạt khi bạn có thể:

- Chỉ đúng listener và phía mở kết nối đích cho `-L`, `-R` và `-D`.
- Giải thích đúng mỗi `127.0.0.1` theo host của từng lệnh.
- Thử một local forward, một remote forward và SOCKS bằng request ứng dụng đúng giao thức.
- Phân biệt DNS local với DNS phía SOCKS bằng cách cấu hình request có hostname.
- Đăng nhập T qua ProxyJump, dùng cấu hình user/key riêng và xác minh cả hai host key.
- Đọc policy forwarding, không coi setup thành công là chứng minh dịch vụ cuối hoạt động.
- Giữ listener trong phạm vi dự kiến và dừng đúng tunnel sau thử.
- Nêu rõ ca không có hạ tầng để kiểm chứng thay vì suy ra kết quả.

### 12.3. Tra cứu theo bản cài

Dùng manual của máy trước khi áp dụng một tùy chọn mới:

~~~bash
man ssh
man ssh_config
man sshd_config
man curl
~~~

Đối chiếu [OpenSSH server của Ubuntu](https://ubuntu.com/server/docs/how-to/security/openssh-server/) khi quản lý dịch vụ, [ssh(1) Ubuntu 24.04](https://manpages.ubuntu.com/manpages/noble/man1/ssh.1.html) cho cú pháp client, cùng [ssh_config(5)](https://man.openbsd.org/ssh_config) và [sshd_config(5)](https://man.openbsd.org/sshd_config) cho tùy chọn. Tài liệu latest có thể mới hơn gói Ubuntu đang dùng; kiểm tra khả năng tại máy và không áp dụng directive chưa được bản cài hỗ trợ.
