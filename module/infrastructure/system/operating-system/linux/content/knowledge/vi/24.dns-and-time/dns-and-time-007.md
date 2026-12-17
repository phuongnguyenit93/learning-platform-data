# Cấu hình proxy cho shell, APT và dịch vụ systemd

## 1. Cùng một proxy, ba phạm vi cấu hình

Bạn đặt `https_proxy` trong terminal và curl truy cập được Internet, nhưng `sudo apt-get update` vẫn lỗi. Sau đó bạn thêm biến vào `.bashrc`, khởi động lại một service và thấy service vẫn không dùng proxy.

Các hiện tượng đó có thể đúng với mô hình Linux. Môi trường của shell, cấu hình APT và môi trường process do systemd khởi chạy là ba phạm vi khác nhau. Ngoài ra, mỗi client quyết định nó có đọc biến proxy hay không và cách hiểu ngoại lệ ra sao.

Sau bài này, bạn có thể:

1. Phân biệt HTTP forward proxy, HTTPS qua CONNECT và proxy dùng TLS.
2. Cấu hình proxy tạm thời trong Bash mà không vô tình thay môi trường toàn máy.
3. Giải thích lowercase/uppercase và giới hạn tương thích của no_proxy.
4. Cấu hình APT bằng Acquire proxy và ngoại lệ DIRECT.
5. Cung cấp môi trường cho một service bằng drop-in đúng unit.
6. Phân biệt daemon-reload, reload ứng dụng và restart process.
7. Kiểm chứng đường proxy bằng bằng chứng phù hợp, không chỉ mã HTTP thành công.
8. Hoàn nguyên riêng từng phạm vi và bảo vệ credential.

Môi trường thực hành là Ubuntu VM dùng riêng. Proxy, endpoint và repository được người quản lý lab cấp; bài không tìm proxy công cộng, không đổi firewall và không cài/nâng cấp gói để thử.

## 2. Proxy nằm ở đâu trong đường truy cập?

### 2.1. Truy cập trực tiếp và qua forward proxy

~~~text
Trực tiếp:
  Client → DNS/route của client → Origin server

HTTP qua forward proxy:
  Client → Proxy → Origin server

HTTPS qua HTTP proxy hỗ trợ CONNECT:
  Client → Proxy
         → yêu cầu tunnel tới origin:443
         → TLS tới origin bên trong tunnel
~~~

Ở đây origin là server đích của URL; proxy là server trung gian được client cấu hình để sử dụng.

Proxy không tự trở thành default gateway IP và không thay route của mọi ứng dụng. Một chương trình không hỗ trợ proxy hoặc không đọc cấu hình tương ứng vẫn có thể truy cập trực tiếp hoặc thất bại theo policy mạng.

### 2.2. https_proxy không bắt buộc mang URL https://

Ví dụ:

~~~bash
https_proxy=http://proxy.lab.test:3128
~~~

Ý nghĩa: client sử dụng proxy HTTP đó cho URL đích HTTPS theo khả năng client/proxy. Nó không nói nội dung HTTPS được gửi dưới dạng HTTP plaintext tới origin.

Phân biệt hai scheme:

| Scheme | Nói về |
|---|---|
| `https://origin.lab.test/...` | Giao thức của URL đích |
| `http://proxy.lab.test:3128` | Giao thức kết nối tới proxy |
| `https://proxy.lab.test:8443` | Proxy endpoint có TLS, cần client/proxy hỗ trợ |

Đừng tự đổi proxy scheme thành https chỉ vì URL đích là HTTPS. Phải dùng đúng contract của proxy được cấp.

### 2.3. CONNECT không đồng nghĩa TLS inspection

Một proxy có thể chuyển tunnel CONNECT mà không giải mã TLS tới origin. Một hạ tầng khác có thể triển khai TLS inspection theo policy của tổ chức.

Nếu có inspection, client cần trust chain phù hợp do tổ chức quản lý. Không kết luận mọi HTTPS qua proxy đều bị giải mã, cũng không kết luận mọi CONNECT thành công đều chứng minh TLS tới origin đã được xác thực.

Bài dùng HTTPS endpoint với trust đã được chuẩn bị. Không thêm CA lạ và không dùng `curl -k`, tắt Verify-Peer hoặc bỏ kiểm tra hostname để làm phép thử thành công.

### 2.4. DNS có thể được hỏi ở phía khác

Client thường cần tìm địa chỉ proxy nếu cấu hình proxy bằng hostname. Proxy có thể thực hiện việc phân giải origin trong giao thức phù hợp. Với truy cập trực tiếp do no_proxy, client cần phân giải và đi tới origin bằng đường trực tiếp.

Do đó, một tên chỉ proxy biết có thể truy cập được qua proxy nhưng không truy cập trực tiếp được. SOCKS còn có lựa chọn local/remote DNS theo client và scheme; không coi mọi proxy đều cùng mô hình DNS.

Không thay DNS hệ thống để chữa lỗi proxy trước khi biết host nào đang cần được phân giải và ở phía nào.

## 3. Môi trường process và phạm vi shell

### 3.1. Biến chỉ có tác dụng khi chương trình đọc nó

`http_proxy`, `https_proxy` hoặc `no_proxy` là quy ước được nhiều chương trình hỗ trợ. Chúng không phải công tắc bắt kernel chuyển mọi kết nối qua proxy.

Một client có thể dùng option dòng lệnh, file riêng hoặc một proxy setting khác. Một ứng dụng Java, trình duyệt, Snap hay container không được coi là đã cấu hình chỉ vì curl trong terminal chạy được.

Trong Linux, process con nhận một bản môi trường từ process tạo nó theo cơ chế khởi chạy. Đổi biến trong một shell không sửa ngược process cha hoặc process đã chạy. Xem [environ(7)](https://man7.org/linux/man-pages/man7/environ.7.html).

### 3.2. Thiết lập cho một lần gọi

Với Bash hoặc shell tương thích phù hợp:

~~~bash
https_proxy=http://proxy.lab.test:3128 \
curl -q --connect-timeout 3 --max-time 10 \
  https://secure.proxy.lab.test/health
~~~

Biến đặt trước command được cung cấp cho lần gọi đó; shell hiện tại không cần giữ biến sau command. Ví dụ chỉ dùng khi endpoint và proxy thật đã được cấp.

Tuy nhiên, môi trường đang có còn có thể chứa no_proxy/ALL_PROXY hoặc cấu hình curl khác. Trong lab sẽ cô lập các yếu tố này thay vì cho rằng một dòng lệnh đã xóa mọi nguồn cấu hình cạnh tranh.

`-q` ở vị trí option đầu của curl giúp không đọc file cấu hình mặc định của curl cho phép thử. Nó không xóa mọi biến môi trường.

### 3.3. Export trong một subshell dùng riêng

Một cách thử rõ phạm vi:

~~~bash
(
  unset http_proxy https_proxy ftp_proxy all_proxy no_proxy
  unset HTTP_PROXY HTTPS_PROXY FTP_PROXY ALL_PROXY NO_PROXY

  export http_proxy='http://proxy.lab.test:3128'
  export https_proxy='http://proxy.lab.test:3128'
  export no_proxy='localhost,127.0.0.1,::1,intranet.lab.test'

  curl -q --connect-timeout 3 --max-time 10 \
    http://web.proxy.lab.test/health
)
~~~

Kết thúc dấu ngoặc, shell cha giữ trạng thái ban đầu. Các biến được unset chỉ trong subshell, không xóa proxy của phiên làm việc ngoài nó.

Ví dụ không có user/password. Không chạy nó với endpoint chưa được chuẩn bị hoặc trên một luồng công việc đang phụ thuộc cấu hình khác mà chưa hiểu phạm vi.

### 3.4. Export và biến shell thường khác nhau

~~~bash
http_proxy=http://proxy.lab.test:3128
~~~

Một assignment không có export trong shell có thể chỉ tạo biến shell, chưa bảo đảm chương trình con nhận nó.

~~~bash
export http_proxy=http://proxy.lab.test:3128
~~~

Export làm biến tham gia môi trường của process được khởi chạy tiếp theo từ shell đó. Nó không thay môi trường của một terminal khác đang mở hay của một service đã chạy từ PID 1.

### 3.5. Chữ hoa và chữ thường phải theo client

Với curl:

- `http_proxy` được dùng ở dạng lowercase.
- Các biến protocol khác có thể có dạng uppercase theo hỗ trợ.
- Một biến protocol cụ thể có vai trò khác `ALL_PROXY`.
- no_proxy/NO_PROXY và option proxy còn có quy tắc riêng.

Không chỉ đặt `HTTP_PROXY` rồi kết luận curl bị lỗi khi HTTP không đi proxy. Cũng không suy rộng quy tắc curl cho mọi client. Xem [curl: Proxy Environment Variables](https://everything.curl.dev/usingcurl/proxies/env.html).

Trong mẫu của bài, dùng lowercase nhất quán và loại bỏ biến uppercase cạnh tranh trong phạm vi thử. Với phần mềm cần uppercase, cấu hình theo tài liệu phần mềm đó và kiểm chứng chính process cần dùng.

### 3.6. Sudo là một ranh giới môi trường

Một lệnh chạy qua sudo chịu policy lọc/giữ môi trường. Không giả định export ở user shell sẽ được giữ nguyên khi chạy root.

`sudo -E` không phải cách sửa mặc định: nó yêu cầu giữ môi trường theo policy cho phép và có phạm vi rộng hơn một cấu hình proxy APT rõ ràng.

Bài không sửa sudoers, không tắt env_reset và không dùng ALL làm quy tắc giữ mọi biến. Nếu cần cấu hình APT bền vững, dùng nguồn APT phù hợp. Policy môi trường sudo được mô tả tại [sudoers của Ubuntu](https://manpages.ubuntu.com/manpages/noble/man5/sudoers.5.html).

### 3.7. Kiểm tra tên biến mà không in credential

Trên Bash, có thể liệt kê tên biến exported liên quan mà không in giá trị:

~~~bash
compgen -e | rg -i '(^|_)proxy$'
~~~

Nếu không có rg, dùng công cụ lọc tên sẵn có. Đây không phải cách liệt kê mọi cấu hình ứng dụng, chỉ là quan sát môi trường shell hiện tại.

Không dùng `env` hoặc `printenv` toàn bộ rồi gửi output vào báo cáo. Proxy URL có thể chứa credential; các biến khác còn có thể chứa token.

Trong lab không có secret nên có thể đọc giá trị mẫu khi cần. Trên máy thật, ghi “đã đặt/chưa đặt, nguồn và phạm vi” hoặc giá trị đã che phần nhạy cảm.

## 4. no_proxy là chính sách ngoại lệ theo client

### 4.1. Ngoại lệ phải xuất phát từ yêu cầu

Ví dụ danh sách minh họa:

~~~text
localhost,127.0.0.1,::1,intranet.lab.test
~~~

Nó diễn tả các đích không qua proxy với client hiểu cú pháp đó. Bypass còn yêu cầu client có DNS/route/quyền truy cập trực tiếp tới đích.

Nếu hạ tầng yêu cầu mọi lưu lượng tới một đích phải qua proxy, không tự thêm đích đó vào no_proxy để bỏ qua policy.

### 4.2. Không có một chuẩn no_proxy chung cho mọi phần mềm

Các khác biệt có thể liên quan:

- Exact hostname hay suffix domain.
- Dấu chấm đầu domain.
- Port trong entry.
- IPv4/IPv6 literal.
- CIDR và phiên bản client.
- Dấu wildcard và precedence giữa uppercase/lowercase.

Không dùng một chuỗi phức tạp chung rồi bảo đảm mọi công cụ sẽ hiểu giống nhau. Trong lab, dùng exact hostname cho trường hợp chính và thử bằng client thực.

Curl hỗ trợ các đặc điểm được tài liệu của nó mô tả, bao gồm CIDR ở các phiên bản thích hợp. Điều đó không chứng minh APT hoặc một ứng dụng khác có cùng parser.

### 4.3. Wildcard có thể làm hỏng phép kiểm tra proxy

Với curl, giá trị `*` cho no-proxy có thể bypass mọi host. Vì vậy một máy có `NO_PROXY=*` có thể không dùng proxy dù bạn đã đặt https_proxy.

Khi cố tình kiểm tra qua proxy bằng curl với endpoint lab, có thể dùng:

~~~bash
curl -q --proxy http://proxy.lab.test:3128 --noproxy '' \
  --connect-timeout 3 --max-time 10 \
  http://web.proxy.lab.test/health
~~~

Đây là phép thử client cụ thể, chỉ dùng trong lab được phép. Chuỗi rỗng ở `--noproxy` loại ngoại lệ no-proxy cho lần gọi này theo curl; nó không thay policy toàn máy.

### 4.4. Ngoại lệ đúng cần hai bằng chứng

Một request thành công chưa tự chứng minh nó đi trực tiếp. Cần đối chiếu:

1. Client cho thấy nó kết nối origin trực tiếp hoặc proxy theo dữ liệu không nhạy cảm.
2. Proxy/origin log lab xác nhận request tương ứng theo thời điểm và đường đi.

Header như Via hoặc X-Cache có thể hỗ trợ nhưng không phải hợp đồng mọi proxy đều thêm. Không đoán đường đi chỉ từ body trang web giống nhau.

## 5. Cấu hình shell bền vững

### 5.1. Chọn nguồn theo loại phiên

| Nguồn | Phạm vi thường cần xem xét | Giới hạn |
|---|---|---|
| Assignment trước command | Một process mới | Không lưu cho lần gọi khác |
| Export trong shell | Process con tiếp theo của shell | Không cập nhật process đã chạy |
| `~/.bashrc` | Bash interactive không-login theo startup rules | Không phải mọi shell/session |
| `~/.profile` hoặc file login phù hợp | Login session theo shell/mô hình thực | Không bảo đảm mọi service đọc |
| `/etc/environment` | Một số phiên đăng nhập qua cơ chế hệ thống/PAM | Không phải shell script và không tự áp cho mọi systemd service |
| File riêng ứng dụng | Theo client | Phải theo parser và vòng đời ứng dụng |

Không ghi cùng một biến ở mọi nơi “cho chắc”. Nhiều nguồn làm khó biết giá trị nào tới process thật.

### 5.2. Không coi /etc/environment là Bash

Một tệp environment kiểu hệ thống không phải nơi viết:

~~~text
export https_proxy=$http_proxy
~~~

rồi mong mọi thành phần thực hiện expansion như Bash.

Cần dùng đúng cú pháp của cơ chế đọc tệp. Bài không sửa file global này; phần thực hành shell dùng subshell nên không cần thay login config.

### 5.3. Bền vững vẫn cần phiên mới và readback

Nếu đã được phân công sửa nguồn shell local:

1. Backup đúng file, xác định shell và startup path.
2. Sửa đúng một nguồn có chủ đích, không đưa secret vào file dùng chung.
3. Kiểm tra cú pháp theo shell.
4. Mở đúng loại phiên mới rồi kiểm tra process/client.
5. Khôi phục file và mở phiên mới khi hoàn nguyên.

Source một file thay đổi shell hiện tại; nó không kiểm chứng toàn bộ quy trình login và có thể thực thi những dòng khác trong file. Không source một file tải về hoặc chưa đọc chỉ để nhận biến proxy.



## 6. Cấu hình proxy riêng cho APT

### 6.1. Vì sao curl được nhưng APT chưa chắc được?

Các khả năng cần phân biệt:

- APT chạy qua sudo không nhận môi trường của user shell.
- APT có Acquire proxy, host override hoặc autodetect riêng.
- Repository dùng scheme/host khác URL đã thử bằng curl.
- Proxy cho phép URL curl nhưng không cho host/path/CONNECT của repository.
- CA/trust hoặc chữ ký repository không hợp lệ.
- APT đang dùng một nguồn cũ khác nguồn bạn tưởng.

Curl thành công là bằng chứng cho lần gọi curl đó. Nó không kiểm chứng toàn bộ nguồn, transport và trust của APT.

### 6.2. Cú pháp Acquire proxy

Một fragment APT không có credential:

~~~text
Acquire::http::Proxy "http://proxy.lab.test:3128/";
Acquire::https::Proxy "http://proxy.lab.test:3128/";
~~~

Các dòng có dấu ngoặc kép và dấu chấm phẩy. Đây là cú pháp APT, không phải Bash và không phải INI systemd.

`Acquire::https::Proxy` nói proxy dùng cho URL repository HTTPS. Giá trị proxy vẫn có thể là `http://...` theo loại proxy được cấp.

Các tùy chọn HTTPS có quan hệ với HTTP theo bản APT; bài khai báo tường minh cả hai cho thiết kế dễ đọc. Đối chiếu [APT HTTP Transport](https://manpages.debian.org/bookworm/apt/apt-transport-http.1.en.html) và [APT HTTPS Transport](https://manpages.debian.org/bookworm/apt/apt-transport-https.1.en.html).

### 6.3. Ngoại lệ theo hostname với DIRECT

Ví dụ một mirror nội bộ phải truy cập trực tiếp:

~~~text
Acquire::http::Proxy::mirror.direct.lab.test "DIRECT";
Acquire::https::Proxy::mirror.direct.lab.test "DIRECT";
~~~

Ở đây key là hostname repository, không phải toàn URL. Scheme tương ứng thuộc nhánh http/https; giá trị `DIRECT` không phải URL proxy.

Không suy ra quy tắc glob/CIDR của no_proxy từ curl rồi đưa vào host key APT. Nếu có nhiều host hoặc redirect, phải xét từng URI thực tế theo contract repository.

DIRECT không tạo route hoặc cấp quyền trực tiếp. Host phải được client phân giải và truy cập được theo mạng lab.

### 6.4. Vị trí và thứ tự cấu hình

APT thường đọc các file hợp lệ dưới `/etc/apt/apt.conf.d` cùng các nguồn cấu hình khác. Tên file, extension và thứ tự phải theo apt.conf.

Một file mẫu có thể là:

~~~text
/etc/apt/apt.conf.d/80-lab-proxy
~~~

Không tạo tên bất kỳ như `proxy.txt` rồi mặc định nó được đọc. Cũng không coi file có số lớn là thắng mọi host-specific option, autodetect hoặc command-line option.

APT có thể nhận thêm nguồn từ APT_CONFIG và các thiết lập khác. Xem quy trình đọc tại [apt.conf(5)](https://manpages.debian.org/bookworm/apt/apt.conf.5.en.html).

### 6.5. Không đưa credential vào file proxy dùng chung

Proxy URL kiểu có user/password có thể bị lộ qua:

- Shell history và command line.
- File cấu hình đọc rộng.
- apt-config dump hoặc debug log.
- Unit environment hoặc công cụ thu thập trạng thái.

APT có auth.conf/auth.conf.d cho thông tin đăng nhập nguồn và proxy với quyền hạn chế. Cấu trúc match còn xét protocol/host/port/path theo tài liệu; khi dùng proxy HTTP cần khai báo đúng protocol, không bỏ scheme rồi mặc định nó match mọi trường hợp. Xem [apt_auth.conf(5)](https://manpages.debian.org/bookworm/apt/apt_auth.conf.5.en.html).

Bài lab không có xác thực. Khi hệ thống thật cần xác thực, dùng cơ chế được tổ chức/client hỗ trợ và quyền file phù hợp; không chép password mẫu vào URI, unit hoặc báo cáo.

## 7. Thực hành shell với proxy lab

### 7.1. Fixture và expected path

Người quản lý chuẩn bị một Ubuntu VM dùng riêng, có curl và console. Không có credential proxy hoặc token trong URL.

~~~text
Proxy HTTP:
  proxy.lab.test:3128
  địa chỉ lab: 10.94.0.20
  hỗ trợ HTTP và CONNECT tới HTTPS endpoint được cấp

HTTP endpoint:
  http://web.proxy.lab.test/health

HTTPS endpoint:
  https://secure.proxy.lab.test/health
  certificate/trust đã được chuẩn bị hợp lệ

Endpoint phải đi trực tiếp:
  http://intranet.lab.test/health
  địa chỉ lab: 10.94.0.30
~~~

DNS và route của fixture đã được xác nhận. Proxy/origin có log lab có thể đối chiếu theo thời điểm; người quản lý lab cung cấp bản ghi cần thiết, không cấp quyền đọc log của hệ thống khác.

Các URL chỉ là dữ liệu của fixture. Nếu chưa được cấp tương ứng, không chạy thử trên một proxy/host khác do đoán.

### 7.2. Baseline và phân biệt kết nối

Đọc phiên bản, phân giải tên proxy/direct và route:

~~~bash
curl --version
getent ahosts proxy.lab.test
getent ahosts intranet.lab.test
ip -4 route get 10.94.0.20
ip -4 route get 10.94.0.30
~~~

Ghi shell đang dùng và các nguồn proxy có thể có; không dump secret. Đảm bảo các client config cạnh tranh đã biết.

Để tạo baseline trực tiếp có chủ đích cho endpoint nội bộ:

~~~bash
curl -q --noproxy '*' --connect-timeout 3 --max-time 10 \
  --fail --show-error --silent \
  http://intranet.lab.test/health
~~~

Đây là bypass được contract lab yêu cầu cho đúng endpoint. Không mở rộng thành phép bypass policy trên mạng thật.

### 7.3. Kiểm tra explicit proxy trước

~~~bash
curl -q --proxy http://proxy.lab.test:3128 --noproxy '' \
  --connect-timeout 3 --max-time 10 \
  --fail --show-error --silent \
  http://web.proxy.lab.test/health
PROXY_HTTP_RC=$?
printf 'http_probe_rc=%s\n' "$PROXY_HTTP_RC"
~~~

Ghi exit code ngay sau curl. Nếu lỗi, phân biệt name resolution proxy, kết nối proxy, phản hồi proxy và origin.

HTTPS:

~~~bash
curl -q --proxy http://proxy.lab.test:3128 --noproxy '' \
  --connect-timeout 3 --max-time 10 \
  --fail --show-error --silent \
  https://secure.proxy.lab.test/health
PROXY_HTTPS_RC=$?
printf 'https_probe_rc=%s\n' "$PROXY_HTTPS_RC"
~~~

Không dùng `--location` khi fixture không cần redirect. Nếu endpoint trả redirect ngoài contract, đọc và xác định destination trước khi tự theo tiếp.

Một body expected và exit code phù hợp giúp kiểm chứng chức năng. Bằng chứng đường proxy cần đối chiếu log hoặc thông tin kết nối, vì một server có thể trả cùng body qua nhiều đường.

### 7.4. Kiểm tra qua biến môi trường

Trong một subshell:

~~~bash
(
  unset http_proxy https_proxy ftp_proxy all_proxy no_proxy
  unset HTTP_PROXY HTTPS_PROXY FTP_PROXY ALL_PROXY NO_PROXY

  export http_proxy='http://proxy.lab.test:3128'
  export https_proxy='http://proxy.lab.test:3128'
  export no_proxy='localhost,127.0.0.1,::1,intranet.lab.test'

  curl -q --connect-timeout 3 --max-time 10 \
    --fail --show-error --silent \
    http://web.proxy.lab.test/health
  PROXY_ENV_HTTP_RC=$?

  curl -q --connect-timeout 3 --max-time 10 \
    --fail --show-error --silent \
    https://secure.proxy.lab.test/health
  PROXY_ENV_HTTPS_RC=$?

  curl -q --connect-timeout 3 --max-time 10 \
    --fail --show-error --silent \
    http://intranet.lab.test/health
  PROXY_ENV_DIRECT_RC=$?

  printf 'http=%s https=%s direct=%s\n' \
    "$PROXY_ENV_HTTP_RC" "$PROXY_ENV_HTTPS_RC" "$PROXY_ENV_DIRECT_RC"
)
~~~

Các biến kết quả thuộc subshell. Đọc cả ba kết quả; không bỏ qua thất bại ở request đầu chỉ vì command cuối trả 0.

Đối chiếu log lab:

| Request | Expected path |
|---|---|
| HTTP web | Qua proxy |
| HTTPS secure | CONNECT/proxy theo contract, TLS được kiểm tra |
| Intranet | Trực tiếp do no_proxy |

### 7.5. Khi cần verbose

Với fixture không có secret, có thể chạy lại **một** request có giới hạn với `--verbose` để đọc kết nối/CONNECT/TLS.

Không dùng verbose hoặc trace tùy ý khi request có Authorization, cookie, URL token hay proxy credential. Chúng có thể đưa dữ liệu nhạy cảm vào terminal/log dù một số công cụ có che một số trường.

Chỉ lưu phần chứng minh đường đi đã được lọc; không chép toàn trace vào báo cáo.

## 8. Thực hành APT trên VM có repository lab

### 8.1. Điều kiện bổ sung

Chỉ làm khi người quản lý đã chuẩn bị:

- Nguồn APT của VM chỉ gồm các repository thử đã được cấp.
- Repository có metadata/chữ ký hợp lệ và key đã được cấu hình đúng.
- Host `apt.proxy.lab.test` cần qua proxy.
- Host `mirror.direct.lab.test` phải đi trực tiếp.
- Nếu có nguồn HTTPS, certificate/trust đã hợp lệ.
- Không có credential, host override, autodetect hoặc APT_CONFIG cạnh tranh chưa biết.
- Không có apt/dpkg task khác đang chạy.

Bài không sửa sources.list để trỏ máy đang làm việc tới một repository mẫu. Không thêm `trusted=yes`, bỏ kiểm tra chữ ký hoặc bỏ TLS để làm update thành công.

`apt-get update` thay chỉ mục package/cache liên quan; nó không cài hay nâng cấp package. Dù vậy chỉ chạy trên fixture được chuẩn bị, vì nó có thể truy cập mọi source đang bật.

### 8.2. Đọc cấu hình effective trong lab không có secret

~~~bash
apt-get --version
sudo apt-config dump
~~~

Chỉ dùng dump khi đã xác nhận lab không có credential trong cấu hình. Trên máy thật, đọc tại chỗ và không xuất toàn bộ dump vào chat/log dùng chung.

Kiểm tra các Acquire proxy, host-specific entry, autodetect và nguồn cấu hình liên quan. Một generic proxy đúng chưa bảo đảm không có host entry khác điều khiển repository cụ thể.

Không xóa lock file nếu có tiến trình package đang chạy. Chờ task hợp lệ kết thúc hoặc điều tra theo quy trình package manager.

### 8.3. Thử cấu hình APT cho một lần gọi

Khi fixture đã sạch nguồn cạnh tranh, có thể thử:

~~~bash
sudo apt-get \
  -o Acquire::http::Proxy=http://proxy.lab.test:3128/ \
  -o Acquire::https::Proxy=http://proxy.lab.test:3128/ \
  -o Acquire::http::Proxy::mirror.direct.lab.test=DIRECT \
  -o Acquire::https::Proxy::mirror.direct.lab.test=DIRECT \
  -o Acquire::Retries=0 \
  -o Acquire::http::Timeout=10 \
  -o Acquire::https::Timeout=10 \
  update
PROXY_APT_ONCE_RC=$?
printf 'apt_once_rc=%s\n' "$PROXY_APT_ONCE_RC"
~~~

Đọc toàn bộ kết quả cho từng source. Một số tình huống update có thể dùng index cũ và kết thúc với cảnh báo; không lấy exit code 0 đơn lẻ làm bằng chứng mọi repository vừa tải được.

Các bản APT hỗ trợ error-mode phù hợp có thể có cách buộc lỗi từng nguồn được phản ánh rõ hơn. Dùng help/man bản cài thay vì thêm option chưa biết hỗ trợ.

Đối chiếu proxy log cho host qua proxy và log/đường trực tiếp của mirror. Không cần bật debug HTTP có thể làm lộ header.

### 8.4. Lưu cấu hình APT nếu nhánh này được chọn

Giả sử đích mới của lab chưa có:

~~~bash
PROXY_APT_FILE=/etc/apt/apt.conf.d/80-lab-proxy
sudo test ! -e "$PROXY_APT_FILE"
sudo test ! -L "$PROXY_APT_FILE"
~~~

Nếu tệp đã tồn tại, dừng quy trình tạo mới; đọc chủ sở hữu và lập kế hoạch backup sửa đúng phạm vi. Không đè nội dung người khác.

Tạo backup/work directory riêng:

~~~bash
PROXY_LAB_BACKUP=$(sudo mktemp -d /var/tmp/proxy-lab-backup.XXXXXX)
printf '%s\n' "$PROXY_LAB_BACKUP"
sudo stat -c '%U:%G %a %F %n' -- "$PROXY_LAB_BACKUP"
~~~

Dừng nếu biến rỗng/lệnh lỗi hoặc không phải thư mục mới dưới prefix đó; kỳ vọng root sở hữu mode 700. Ghi trạng thái “APT file ban đầu không tồn tại”.

Mở đúng đích:

~~~bash
sudoedit "$PROXY_APT_FILE"
~~~

Nội dung:

~~~text
Acquire::http::Proxy "http://proxy.lab.test:3128/";
Acquire::https::Proxy "http://proxy.lab.test:3128/";
Acquire::http::Proxy::mirror.direct.lab.test "DIRECT";
Acquire::https::Proxy::mirror.direct.lab.test "DIRECT";
~~~

Đặt quyền và đọc lại:

~~~bash
sudo chown root:root -- "$PROXY_APT_FILE"
sudo chmod 644 -- "$PROXY_APT_FILE"
sudo cat -- "$PROXY_APT_FILE"
sudo cp -a -- "$PROXY_APT_FILE" "$PROXY_LAB_BACKUP/apt-authored.conf"
sudo cmp -- "$PROXY_APT_FILE" "$PROXY_LAB_BACKUP/apt-authored.conf"
~~~

Mode đọc được chỉ phù hợp vì file **không chứa credential**. Không dùng đây làm mẫu quyền cho auth.conf.

Đọc apt-config effective rồi chạy update với timeout của lab, không truyền lại proxy option để chứng minh cấu hình file được dùng:

~~~bash
sudo apt-get \
  -o Acquire::Retries=0 \
  -o Acquire::http::Timeout=10 \
  -o Acquire::https::Timeout=10 \
  update
PROXY_APT_FILE_RC=$?
printf 'apt_file_rc=%s\n' "$PROXY_APT_FILE_RC"
~~~

Không có service APT daemon cần restart chỉ để đọc file cấu hình cho lần apt-get mới. Mỗi lần gọi APT cần được đánh giá cùng nguồn hiện có.

### 8.5. Hoàn nguyên APT file do lab tạo

Chỉ khi file vẫn khớp authored và không có sửa cạnh tranh:

~~~bash
sudo cmp -- "$PROXY_APT_FILE" "$PROXY_LAB_BACKUP/apt-authored.conf"
sudo test ! -e "$PROXY_LAB_BACKUP/apt-after-trial.conf"
sudo test ! -L "$PROXY_LAB_BACKUP/apt-after-trial.conf"
sudo mv -- "$PROXY_APT_FILE" "$PROXY_LAB_BACKUP/apt-after-trial.conf"
~~~

Đọc lại effective config để chắc các entry lab không còn ngoài những nguồn baseline chủ đích. File ban đầu chưa có nên move đúng file do lab tạo đưa tập cấu hình về baseline.

Không dùng lệnh xóa mọi file có chữ proxy trong apt.conf.d. Không chạy upgrade hoặc install để “kiểm tra lần cuối”.

Một lần update đã tải index là thay đổi cache riêng; rút proxy config không tự trả mọi index về byte ban đầu. Snapshot VM là phương án nếu mục tiêu buổi học cần khôi phục toàn bộ trạng thái, không chỉ nguồn proxy.



## 9. Proxy của dịch vụ systemd

### 9.1. System service không đọc .bashrc của bạn

Một system service do system manager khởi chạy có môi trường được tạo theo unit và các nguồn manager liên quan. Nó không tự mở một Bash interactive và không tự đọc proxy trong terminal của người bấm restart.

User service và system service có mô hình môi trường khác nhau. Bài chính dùng **system service** với `sudo systemctl`; không trộn lệnh `--user` vào cùng quy trình.

Dù môi trường đã có biến, ứng dụng vẫn phải hỗ trợ biến đó. Cấu hình Environment không biến mọi chương trình thành proxy-aware.

### 9.2. Drop-in cho đúng unit

Ví dụ cấu trúc drop-in không có secret:

~~~ini
[Service]
Environment="http_proxy=http://proxy.lab.test:3128"
Environment="https_proxy=http://proxy.lab.test:3128"
Environment="no_proxy=localhost,127.0.0.1,::1,intranet.lab.test"
~~~

Một file dưới:

~~~text
/etc/systemd/system/<unit>.service.d/<name>.conf
~~~

bổ sung/override theo quy tắc unit. Phải dùng đúng unit đang chạy; template instance, socket activation hoặc một service khác có tên gần giống cần được nhận diện.

Ưu tiên local drop-in hơn sửa unit do package cung cấp dưới `/usr/lib` hoặc `/lib`. Không dùng `systemctl edit --full` để chép nguyên vendor unit khi chỉ cần thêm vài biến.

Quy tắc unit/drop-in có tại [systemd.unit](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html).

### 9.3. Environment không phải shell script

Trong Environment:

~~~ini
Environment="http_proxy=http://proxy.lab.test:3128"
Environment="https_proxy=$http_proxy"
~~~

dòng thứ hai không thực hiện Bash variable expansion để lấy giá trị dòng thứ nhất. Dùng giá trị đúng tường minh hoặc cơ chế riêng được thiết kế.

Unit có specifier expansion, ví dụ ký tự `%` theo quy tắc systemd; URL có percent-encoding không được coi là văn bản vô điều kiện trong mọi directive. Đối chiếu parser và escape đúng bản cài. Lab tránh credential và chuỗi đặc biệt để tập trung vào phạm vi môi trường.

Không dùng `export` trong Environment hoặc viết một lệnh shell vào field mà systemd chỉ chờ assignment.

### 9.4. EnvironmentFile là lựa chọn quản lý dữ liệu, không phải bí mật tự động

Ví dụ drop-in:

~~~ini
[Service]
EnvironmentFile=/etc/proxy-probe/proxy.env
~~~

Ví dụ nội dung env file:

~~~text
http_proxy=http://proxy.lab.test:3128
https_proxy=http://proxy.lab.test:3128
no_proxy=localhost,127.0.0.1,::1,intranet.lab.test
~~~

Không viết export, không trông chờ chạy command substitution hay source file như Bash. File này được systemd parse theo quy tắc EnvironmentFile.

Quyền file hạn chế giúp kiểm soát việc đọc file, nhưng khi secret trở thành environment của process, vẫn có các đường lộ dữ liệu. Environment không phải cơ chế chung để giữ secret. Xem [systemd.exec: Environment](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html#Environment).

Các cơ chế credential của systemd có thể phù hợp với chương trình hỗ trợ đọc credential file. Chỉ thêm LoadCredential không tự làm một ứng dụng đọc password rồi cấu hình proxy; cần thiết kế tích hợp với chính ứng dụng đó.

Lab không dùng env file chứa password và không cung cấp wrapper chuyển credential thành command-line argument.

### 9.5. Nguồn môi trường cạnh tranh

Khi giá trị không như dự kiến, xem:

- Environment từ các drop-in khác.
- EnvironmentFile và thứ tự được đọc.
- UnsetEnvironment có xóa biến cuối cùng không.
- Wrapper/ExecStart của ứng dụng.
- Cấu hình proxy riêng của ứng dụng.
- Môi trường user manager nếu đây là user service.

Không xóa toàn bộ Environment của unit chỉ để bỏ một biến proxy; thao tác reset list có thể làm mất biến khác cần thiết. Không dùng `systemctl set-environment` hoặc import-environment toàn bộ shell để giải quyết một unit đơn lẻ.

### 9.6. Đọc file, manager và process là ba bước

| Bằng chứng | Chứng minh được | Chưa chứng minh được |
|---|---|---|
| `systemctl cat` | Các backing file/drop-in trên đĩa | Manager đã reload hoặc process đã nhận |
| `systemctl show` property phù hợp | Góc nhìn cấu hình/trạng thái của manager | Ứng dụng thật sự sử dụng proxy |
| Process mới + phép thử/log | Hành vi sau lần khởi chạy | Mọi luồng chức năng của service |

`systemctl show -p Environment` có thể in dữ liệu nhạy cảm. Chỉ dùng trong lab đã xác nhận không có secret; không yêu cầu người vận hành dump environment của service thật vào báo cáo.

Đọc `/proc/<pid>/environ` cũng có thể phơi dữ liệu và không là phép kiểm chứng hành vi proxy đầy đủ. Bài không dùng cách đó để thu secret.

### 9.7. Daemon-reload, reload và restart

- `daemon-reload`: systemd đọc lại cấu hình unit/đồ thị liên quan.
- `reload <unit>`: yêu cầu ứng dụng reload nếu unit hỗ trợ, không mặc nhiên tạo process mới với environment mới.
- `restart <unit>`: dừng/chạy lại theo semantics unit, process mới có thể nhận môi trường đã cấu hình.
- `enable`: liên quan kích hoạt theo dependency/boot, không phải lưu environment cho process đang chạy.

Sau sửa unit/drop-in, đọc lại manager rồi khởi chạy lại đúng service theo kế hoạch. Không restart mọi service hoặc dùng daemon-reexec cho một thay đổi proxy đơn giản. Xem [systemctl](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html).

## 10. Lab systemd bằng service probe hữu hạn

### 10.1. Fixture của service

Người quản lý chuẩn bị sẵn unit `proxy-probe.service` chỉ dành cho bài. Nó không phục vụ người dùng, không có timer/socket tự kích hoạt và không có workload khác.

Nội dung minh họa của unit đã có:

~~~ini
[Unit]
Description=HTTP probe for the proxy lab

[Service]
Type=oneshot
DynamicUser=yes
ExecStart=/usr/bin/curl -q --connect-timeout 3 --max-time 10 --fail --show-error --silent http://web.proxy.lab.test/health
~~~

Unit này do lab cung cấp trước, không yêu cầu người học thay một service thật thành curl. Đường curl và khả năng systemd đã được kiểm tra ở bản Ubuntu của fixture.

Không có RemainAfterExit, nên một lần chạy thành công có thể trở lại inactive. Điều đó bình thường với oneshot này. Không dùng `is-active` như tiêu chí duy nhất để gọi phép thử thất bại.

Không enable service ở boot trong bài. Mục tiêu là chứng minh environment của process do systemd tạo, bằng một request hữu hạn.

### 10.2. Đọc đúng unit trước thay đổi

~~~bash
systemctl cat proxy-probe.service
systemctl show proxy-probe.service \
  -p FragmentPath -p DropInPaths -p Type -p User -p DynamicUser \
  -p ActiveState -p SubState -p Result -p ExecMainStatus
~~~

Đối chiếu tên, ExecStart, nguồn file, drop-in và trạng thái. Nếu unit không tồn tại hoặc là một service ngoài fixture, dừng bước ghi; không dùng `--force` tạo/drop-in cho một tên đoán.

Các nội dung in ở đây không có secret theo điều kiện lab. Trên service thật, cat có thể in credential đã cấu hình sai trong unit; xử lý tại chỗ và không xuất toàn bộ ra báo cáo.

### 10.3. Chốt drop-in mới

Đường dẫn mẫu:

~~~bash
PROXY_UNIT_DIR=/etc/systemd/system/proxy-probe.service.d
PROXY_UNIT_FILE=/etc/systemd/system/proxy-probe.service.d/50-lab-proxy.conf
~~~

Kiểm tra đích mới không có:

~~~bash
sudo test ! -e "$PROXY_UNIT_FILE"
sudo test ! -L "$PROXY_UNIT_FILE"
~~~

Kiểm tra parent nếu đã có: phải là directory thật, không phải symlink và các drop-in có sẵn đã được đọc. Nếu không có directory, tạo đúng parent đã chốt:

~~~bash
sudo install -d -o root -g root -m 755 -- "$PROXY_UNIT_DIR"
sudo stat -c '%U:%G %a %F %n' -- "$PROXY_UNIT_DIR"
~~~

Không dùng một path có biến rỗng hoặc trỏ unit khác. Không tạo cả loạt thư mục unit theo wildcard.

Nếu dùng lại biến backup từ lab APT, phải xác minh đó là đúng thư mục root/private đã tạo. Nếu làm nhánh systemd độc lập, tạo một thư mục backup riêng bằng mktemp như mục 8.4 và ghi lại đường dẫn thật.

### 10.4. Viết drop-in không có credential

~~~bash
sudoedit "$PROXY_UNIT_FILE"
~~~

Nội dung:

~~~ini
[Service]
Environment="http_proxy=http://proxy.lab.test:3128"
Environment="https_proxy=http://proxy.lab.test:3128"
Environment="no_proxy=localhost,127.0.0.1,::1,intranet.lab.test"
~~~

Lab đảm bảo không có uppercase/ALL_PROXY hoặc app config cạnh tranh từ nguồn khác. Trên service thật, phải xem toàn bộ nguồn môi trường để quyết định xử lý, không chỉ thêm ba dòng.

Đặt quyền, đọc và lưu bản authored:

~~~bash
sudo chown root:root -- "$PROXY_UNIT_FILE"
sudo chmod 644 -- "$PROXY_UNIT_FILE"
sudo cat -- "$PROXY_UNIT_FILE"
sudo cp -a -- "$PROXY_UNIT_FILE" "$PROXY_LAB_BACKUP/unit-authored.conf"
sudo cmp -- "$PROXY_UNIT_FILE" "$PROXY_LAB_BACKUP/unit-authored.conf"
~~~

Mode 644 chỉ dành cho drop-in không có secret. Đặt mode 600 cho một file environment có password cũng không biến environment thành một secret channel phù hợp.

### 10.5. Reload manager và đọc lại

Có thể kiểm tra unit bằng công cụ của bản cài, ví dụ:

~~~bash
sudo systemd-analyze verify proxy-probe.service
~~~

Nếu tool báo lỗi, đọc và sửa đúng nguồn trước khi chạy probe. Verify có giới hạn: nó không hỏi proxy hay endpoint.

Đọc lại unit configuration:

~~~bash
sudo systemctl daemon-reload
systemctl cat proxy-probe.service
systemctl show proxy-probe.service -p DropInPaths -p Environment
~~~

Đây là lab không có secret nên Environment có thể được đọc. Đối chiếu đúng ba biến/giá trị và các nguồn khác đã biết.

Không coi daemon-reload là đã gửi request mới. Với process đang chạy, môi trường cũ còn tồn tại tới khi process được khởi tạo lại theo thiết kế.

### 10.6. Chạy probe một lần

Vì đây là oneshot riêng, có thể chạy:

~~~bash
sudo systemctl restart proxy-probe.service
PROXY_SERVICE_RC=$?
printf 'service_start_rc=%s\n' "$PROXY_SERVICE_RC"
systemctl show proxy-probe.service \
  -p ActiveState -p SubState -p Result -p ExecMainCode -p ExecMainStatus
sudo journalctl -b -u proxy-probe.service --no-pager -n 30
~~~

Đọc kết quả lần chạy hiện tại theo timestamp, không chỉ một dòng success của lần cũ.

Tiêu chí:

- Command khởi chạy unit đạt theo semantics lab.
- Result/exit status của probe phù hợp.
- Expected body/phản hồi trong journal không chứa dữ liệu ngoài contract.
- Proxy log ghi request HTTP tương ứng từ fixture.
- Không có credential được in vào environment/log.

Inactive sau success là bình thường với unit oneshot này. Service active cũng không phải bằng chứng đủ cho một service dài hạn đã dùng proxy đúng.

### 10.7. Giới hạn phép thử service

Unit mẫu chỉ thử HTTP. Nó chứng minh trường hợp process curl do systemd tạo có cấu hình proxy tương ứng và đã đạt request đó.

Nó chưa chứng minh:

- HTTPS CONNECT của một ứng dụng khác.
- Một daemon không đọc biến lowercase.
- Container do service tạo tự nhận đúng proxy.
- Mọi URL hoặc redirect của workload thật.
- Hành vi khi proxy authentication hết hạn.

Muốn thử thêm cần một probe/tiêu chí đã được phân công, không sửa ExecStart của một service thật tùy ý.

### 10.8. Hoàn nguyên drop-in đã tạo

Với oneshot đã kết thúc, xác nhận không có job/process probe còn chạy:

~~~bash
systemctl show proxy-probe.service -p ActiveState -p SubState
systemctl list-jobs
~~~

Nếu đang chạy, chờ request hữu hạn kết thúc hoặc dừng đúng unit lab theo tình huống. Không stop một service khác vì tên gần giống.

So authored và move đúng drop-in:

~~~bash
sudo cmp -- "$PROXY_UNIT_FILE" "$PROXY_LAB_BACKUP/unit-authored.conf"
sudo test ! -e "$PROXY_LAB_BACKUP/unit-after-trial.conf"
sudo test ! -L "$PROXY_LAB_BACKUP/unit-after-trial.conf"
sudo mv -- "$PROXY_UNIT_FILE" "$PROXY_LAB_BACKUP/unit-after-trial.conf"
sudo systemctl daemon-reload
~~~

Đọc lại unit/manager để chắc drop-in lab đã rút:

~~~bash
systemctl cat proxy-probe.service
systemctl show proxy-probe.service -p DropInPaths -p Environment
~~~

Không dùng `systemctl revert proxy-probe.service` như nút hoàn nguyên chung, vì nó có thể rút local overrides khác ngoài file của bài. Không xóa cả thư mục .service.d nếu có nội dung khác.

Unit baseline vẫn tồn tại, không được enable mới và không có process cũ cần nhận environment. Với một service dài hạn khác đã được phân công, khôi phục file còn phải kèm khởi chạy lại theo kế hoạch để process nhận baseline; daemon-reload một mình chưa làm việc đó.

## 11. Credential, TLS và quyền truy cập proxy

### 11.1. Phân biệt ba loại xác thực

| Loại | Bên xác thực | Manh mối thường gặp |
|---|---|---|
| Proxy authentication | Client với proxy | HTTP 407 theo ngữ cảnh |
| Origin authentication | Client với server đích | HTTP 401 hoặc cơ chế ứng dụng |
| TLS server verification | Client xác minh endpoint TLS | CA chain, hostname, thời hạn |

Một HTTP 407 không phải lỗi DNS và không được chữa bằng password repository theo cảm tính. Một 401 từ origin không tự chứng minh proxy credential sai.

Với CONNECT, cần xác định phản hồi do proxy hay origin trong từng giai đoạn. Không gán mọi 403 cho cùng một bên.

### 11.2. Không đưa password vào nơi quan sát công khai

Tránh lưu password thật trong shell history, URL query, ExecStart hoặc Environment của unit. Không dùng việc che terminal bằng dấu sao làm bằng chứng dữ liệu chưa từng được lưu.

Nếu client hỗ trợ nhập tương tác hoặc file credential riêng, dùng đúng cơ chế theo chính sách. Với service tự động, cần tích hợp secret provisioning và client support có chủ đích.

Bài không có credential, vì mục tiêu là cơ chế phạm vi proxy. Không tự tạo một tài khoản thật hoặc yêu cầu mật khẩu để hoàn thành lab.

### 11.3. Giữ kiểm tra TLS

Curl xác minh chứng chỉ theo trust/backend của nó. Nếu có lỗi CA/hostname, đọc URL, trust chain, thời gian và policy inspection của mạng; không chuyển sang insecure để đánh dấu PASS. Xem [curl: TLS Certificate Verification](https://curl.se/docs/sslcerts.html).

APT còn có kiểm tra metadata/chữ ký repository, độc lập với việc TLS vận chuyển thành công. Không tắt chữ ký repository để “sửa proxy”.

Nếu cần CA nội bộ, phải nhận từ nguồn quản lý tin cậy và thay trust theo quy trình riêng. Bài chỉ quan sát trust đã chuẩn bị trong fixture.

### 11.4. Proxy không phải công cụ vượt kiểm soát mạng

no_proxy/DIRECT chỉ dùng cho đích được phép đi trực tiếp theo thiết kế. Lỗi policy ở proxy cần được xử lý bởi người quản lý với host/path/port đã xác minh, không bằng cách tìm một proxy khác hoặc tunnel ngoài phạm vi.

Đối chiếu log tối thiểu cần thiết. Không quét cổng proxy, dò endpoint quản trị hay thu request của người khác để chứng minh bài học.



## 12. Chẩn đoán theo lớp và theo process thật

### 12.1. Viết ma trận trước khi đổi cấu hình

~~~text
Client/process:
User hoặc systemd unit:
URL/scheme đích:
Proxy endpoint/scheme/port được cấp:
Phải qua proxy hay DIRECT:
Nguồn cấu hình expected:
Có authentication không:
Có TLS/inspection/trust riêng không:
Phép thử và expected response:
Bằng chứng đường đi:
~~~

Một câu “máy đã cấu hình proxy” chưa xác định đủ phạm vi. Cần biết process nào phải dùng proxy cho URL nào.

### 12.2. Thứ tự khoanh vùng

~~~text
Client có hỗ trợ cấu hình này?
  → Giá trị tới đúng process chưa?
  → Có option/config/no_proxy cạnh tranh không?
  → Client tìm và kết nối được proxy/direct target không?
  → Proxy cho phép host/path/CONNECT cần dùng không?
  → Authentication của đúng bên có đạt không?
  → TLS/chữ ký/dữ liệu ứng dụng có hợp lệ không?
  → Hành vi đã được kiểm chứng ở đúng scope chưa?
~~~

Nếu fail ở một lớp, không thay cùng lúc DNS, route, proxy, CA và credential. Mỗi thay đổi cần trả lời một giả thuyết cụ thể để còn kiểm chứng và hoàn nguyên.

### 12.3. Bảng triệu chứng

| Triệu chứng | Dữ liệu cần đọc trước | Khả năng cần phân biệt |
|---|---|---|
| Curl user được, sudo APT lỗi | APT Acquire/effective config, URI repo, sudo boundary | Môi trường khác hoặc transport/policy khác |
| HTTP không đi proxy, HTTPS có | Tên biến và client docs | Chỉ có uppercase HTTP_PROXY hoặc protocol setting khác |
| Explicit --proxy được, env không được | Export, spelling, no_proxy, ALL_PROXY, client config | Giá trị chưa tới process hoặc bị ngoại lệ |
| Proxy hostname không resolve | Client DNS cho chính proxy | Khác origin DNS do proxy thực hiện |
| CONNECT bị từ chối | Proxy response/log cho host:port | Policy, authentication hoặc proxy capability |
| TLS tới origin lỗi sau CONNECT | URL/trust/time/inspection | Không phải cứ CONNECT 200 là HTTPS đã hoàn tất |
| Intranet đi proxy ngoài ý muốn | no_proxy exact/suffix/parser và client | Ngoại lệ không match tên thực |
| no_proxy bypass nhưng request timeout | DNS/route/direct policy tới origin | Bypass không tạo đường trực tiếp |
| APT ignore file | Tên file, location, apt.conf effective | Extension hoặc nguồn cấu hình không được đọc |
| APT dùng DIRECT ngoài ý muốn | Host entry/autodetect/environment/effective URI | Generic proxy chưa điều khiển host cụ thể |
| Service không nhận proxy sau sửa .bashrc | Unit environment và process lifecycle | System service không đọc shell startup đó |
| Drop-in trên đĩa đúng, manager chưa thấy | Daemon-reload và đúng unit/instance | File mới chưa được manager nạp hoặc sai unit |
| Manager thấy proxy, service vẫn không dùng | Process mới, app support/config | Process cũ hoặc app không đọc biến |
| Update exit 0 nhưng có warning | Output từng source, index cũ, logs lab | Không đủ bằng chứng mọi index vừa tải thành công |
| 407 | Proxy authentication context | Không phải origin password/DNS |
| 401 | Origin authentication context | Không tự là proxy authentication |
| 403 | Bên trả và giai đoạn request | Policy proxy hoặc quyền origin |
| 502/504 | Proxy/upstream logs theo quyền | Proxy tới origin lỗi, không chỉ kết nối client-proxy |

Các mã HTTP là manh mối theo ngữ cảnh. Một endpoint tùy chỉnh có thể xử lý khác; cần đọc bên trả lỗi và contract của hệ thống.

### 12.4. Exit code của curl cần đi cùng thông báo

Những nhóm lỗi có thể gặp gồm:

- Không phân giải được tên proxy hoặc origin.
- Không kết nối được tới endpoint cần dùng.
- Request hết timeout.
- HTTP error khi dùng fail mode.
- TLS certificate/handshake thất bại.

Đọc tài liệu đúng phiên bản và thông báo, không chỉ ghi một số rồi suy diễn. HTTP status và exit code curl là hai lớp dữ liệu khác nhau.

`--fail` giúp nhiều phản hồi HTTP lỗi thể hiện thành thất bại của phép gọi, nhưng không thay việc xác minh response body/path. Một trang lỗi được proxy trả HTTP 200 vẫn có thể là sai với expected health response.

Các option/chức năng curl được mô tả tại [curl Manual](https://curl.se/docs/manpage.html).

### 12.5. Ca A: terminal được, service lỗi

Dữ liệu:

~~~text
User shell export https_proxy.
Curl của user thành công.
System service được restart nhưng unit không có proxy config.
Service log báo không tới được origin theo policy mạng.
~~~

Kết luận phù hợp: chưa có bằng chứng service nhận cấu hình proxy. Export của user không tự đi vào system service.

Bước tiếp theo là xác định app có đọc env không, thêm cấu hình cho đúng unit qua nguồn được phép rồi nạp/chạy lại theo kế hoạch. Không import toàn bộ môi trường shell vào system manager.

### 12.6. Ca B: unit Environment đúng nhưng process vẫn cũ

Dữ liệu:

~~~text
Drop-in đã được ghi.
Daemon-reload đã chạy.
Systemctl show hiển thị biến mới.
Daemon dài hạn chưa được khởi chạy lại.
Request vẫn đi đường cũ.
~~~

Điều đó chưa mâu thuẫn. Manager biết cấu hình mới nhưng process có thể còn môi trường từ lúc khởi chạy trước.

Phải chọn cách áp dụng được ứng dụng hỗ trợ, thường cần process mới khi thay environment. Với service thật, đánh giá tác động restart trước; không dùng reload như lời hứa chung rằng environment sẽ thay.

Nếu process mới đã nhận env mà vẫn đi đường cũ, kiểm tra app config/CLI/proxy support thay vì lặp daemon-reload.

### 12.7. Ca C: APT dùng proxy, mirror nội bộ bị timeout

Dữ liệu:

~~~text
Generic Acquire proxy đã có.
Mirror direct chưa có host override.
Proxy không được phép tới mirror nội bộ.
Curl direct tới mirror theo contract lab được.
~~~

Có thể cần host-specific DIRECT cho đúng scheme/host, nếu thiết kế thật yêu cầu direct và mạng cho phép.

Không thêm một no_proxy CIDR lấy từ curl rồi cho rằng APT parser giống hệt. Dùng cơ chế APT rõ ràng, đọc effective config và kiểm chứng host/path thật, kể cả redirect nếu có.

### 12.8. Ca D: bypass đúng nhưng DNS sai

Dữ liệu:

~~~text
no_proxy match intranet.lab.test.
Client chuyển sang kết nối trực tiếp.
Client không phân giải được tên đó.
Proxy trước đây có thể phân giải origin.
~~~

Bypass đã thay nơi cần thực hiện DNS. Cần chuẩn bị DNS/route direct theo contract hoặc sửa yêu cầu bypass nếu nó không phù hợp.

Không kết luận proxy bị hỏng. Không thêm IP vào hosts tùy tiện để che thiếu source DNS mà không có quản lý dữ liệu.

### 12.9. Ca E: HTTPS lỗi do trust

Dữ liệu:

~~~text
Client kết nối được proxy.
CONNECT tới origin được chấp nhận.
TLS verification lỗi với hostname/CA.
~~~

Kết nối proxy và tunnel đã đi tới một giai đoạn nhất định; TLS tới endpoint vẫn chưa đạt.

Kiểm tra hostname URL, certificate chain, đồng hồ và policy inspection. Không dùng insecure làm kết quả cuối. Nếu cần trust nội bộ, phối hợp đúng nguồn CA đã được xác minh theo quy trình riêng.

## 13. Quản lý thay đổi và hoàn nguyên

### 13.1. Mỗi scope có một cách rút thay đổi

| Scope | Cách kết thúc/hoàn nguyên của bài |
|---|---|
| Assignment cho một command | Kết thúc process; không lưu vào shell cha |
| Subshell export | Thoát subshell, shell cha giữ baseline |
| Shell startup file | Khôi phục đúng file và kiểm tra phiên mới |
| APT file mới của lab | Move đúng file authored ra ngoài config, đọc lại effective config |
| Systemd drop-in mới của lab | Rút đúng drop-in, daemon-reload, xử lý process theo lifecycle |
| EnvironmentFile đã có | Khôi phục nội dung gốc, áp lại đúng unit khi cần |
| Proxy config riêng ứng dụng | Theo cơ chế apply/rollback của ứng dụng |

Không dùng một lệnh unset trong terminal để tuyên bố đã rút proxy khỏi APT hoặc service. Nó chỉ tác động shell tương ứng và process khởi chạy sau từ shell đó.

### 13.2. Backup phải ghi trạng thái “không tồn tại”

Một file mới không có bản gốc để copy. Cần ghi rõ nó không tồn tại trước thử, lưu bản authored và chỉ rút đúng file do bài tạo.

Một file đã tồn tại cần backup cả nội dung và metadata trước sửa. Không dùng quy trình tạo mới để đè file có sẵn.

Trước khi khôi phục, kiểm tra có chỉnh sửa cạnh tranh không. Nếu có, dừng và giải quyết quyền sở hữu thay vì âm thầm ghi đè backup cũ.

### 13.3. Không dùng thao tác rộng để dọn vài dòng proxy

Tránh các cách như:

~~~text
xóa mọi file proxy trong /etc
xóa toàn bộ apt.conf.d
xóa cả thư mục drop-in của unit
systemctl revert mọi service
reset toàn bộ environment manager
sửa sudoers để giữ mọi biến
~~~

Những thao tác này vượt phạm vi ba cấu hình được phân công và có thể làm mất dữ liệu khác. Dọn theo đúng tài sản đã tạo/sửa.

### 13.4. Kiểm chứng persistence đúng phạm vi

- Một shell mới kiểm tra startup của shell đó.
- Một lần apt-get mới kiểm tra nguồn APT hiện tại.
- Một process service mới kiểm tra environment sau nạp/chạy lại.
- Boot test có kiểm soát là một sự kiện riêng nếu yêu cầu persistence ở boot.

Không reboot máy chỉ để thay thế các phép đọc nguồn và process. Cũng không đánh dấu persistence sau boot nếu mới thử một request trong terminal.

### 13.5. Tiêu chí kết thúc buổi lab

Có thể kết thúc khi:

1. Đã ghi rõ kết quả từng nhánh shell/APT/service đã thực hiện.
2. Expected path được đối chiếu bằng chứng phù hợp.
3. Mọi thất bại được giữ như dữ liệu, không bị bỏ qua vì command cuối thành công.
4. Các cấu hình lab đã giữ có chủ đích hoặc rút đúng phạm vi.
5. Không có password/token bị ghi vào output/report.
6. Các giới hạn chưa thử được nêu rõ.
7. Backup còn giữ tới khi baseline được xác minh.

Không cần thực hiện mọi nhánh nếu fixture không cung cấp đầy đủ. Khi thiếu repository/service lab, có thể hoàn thành phần phân tích nhánh đó và ghi “chưa thực hành”, không apply lên tài sản thật để lấp khoảng trống.

## 14. Bài tập tự kiểm tra

Làm trước khi xem hướng dẫn trả lời ở mục 15.

### Bài 1. Ba phạm vi

User export https_proxy, curl được; APT qua sudo và system service vẫn lỗi. Nêu ba lý do cấu hình shell không tự áp cho cả hai trường hợp còn lại.

### Bài 2. Hai scheme

Giải thích `https_proxy=http://proxy.lab.test:3128`. Vì sao không tự đổi thành https:// khi origin dùng HTTPS?

### Bài 3. Export và process cũ

Một daemon đã chạy trước khi người vận hành export proxy. Biến mới có tự xuất hiện trong daemon không? Nếu daemon do systemd chạy, cần xem nguồn nào?

### Bài 4. HTTP_PROXY với curl

Chỉ đặt uppercase `HTTP_PROXY` nhưng curl HTTP không đi proxy. Có đủ kết luận proxy server lỗi không? Cần dùng tên biến nào cho curl theo bài?

### Bài 5. no_proxy theo client

Một no_proxy CIDR hoạt động với curl mới nhưng một client khác vẫn qua proxy. Vì sao không nhất thiết là lỗi mạng? Cách kiểm chứng nào tốt hơn việc suy rộng từ curl?

### Bài 6. Explicit proxy nhưng vẫn direct

Một phép thử curl đặt --proxy nhưng môi trường có NO_PROXY=*. Điều gì có thể xảy ra? Trong lab được phép, làm sao tạo phép thử explicit proxy không bị ngoại lệ đó chi phối?

### Bài 7. Sudo

Có nên sửa sudoers để giữ mọi biến hoặc luôn dùng sudo -E nhằm chữa APT proxy không? Nêu cách cấu hình APT rõ phạm vi hơn.

### Bài 8. Cú pháp APT

Viết fragment không có credential để APT dùng proxy HTTP `proxy.lab.test:3128` cho repository HTTP/HTTPS và đi DIRECT tới `mirror.direct.lab.test` ở cả hai scheme.

### Bài 9. APT update và upgrade

Trong bài, update thay đổi gì? Vì sao exit code 0 với warning chưa chứng minh mọi index đã được tải mới thành công? Có cần cài/nâng cấp package để kiểm tra proxy không?

### Bài 10. Authentication của đúng bên

Phân biệt proxy 407, origin 401 và lỗi TLS verification sau CONNECT. Tại sao không dùng cùng một password hoặc tắt TLS để xử lý cả ba?

### Bài 11. Environment không expansion

Drop-in có:

~~~ini
Environment="http_proxy=http://proxy.lab.test:3128"
Environment="https_proxy=$http_proxy"
~~~

Giá trị dòng thứ hai có tự bằng dòng thứ nhất không? Viết cách rõ ràng cho fixture.

### Bài 12. Ba thao tác systemd

Phân biệt daemon-reload, reload unit và restart unit khi thay environment. Thao tác nào tự bảo đảm ứng dụng sử dụng proxy đúng cho mọi request?

### Bài 13. One-shot inactive

Proxy probe trả success và có log proxy đúng, nhưng systemctl báo inactive sau khi kết thúc. Điều đó có luôn là lỗi không? Cần đọc những property nào?

### Bài 14. Env file và secret

Một người đặt password proxy vào EnvironmentFile mode 600 rồi nói nó đã an toàn tuyệt đối. Nêu giới hạn của nhận định và một nguyên tắc chọn cơ chế credential phù hợp.

### Bài 15. Direct thất bại

Qua proxy tới intranet được, thêm no_proxy thì lỗi name resolution. Hãy giải thích nơi DNS có thể đã thay đổi và dữ liệu cần kiểm tra.

### Bài 16. Readback ba lớp

Systemctl cat đúng, show đúng nhưng daemon vẫn không dùng proxy. Hãy viết hai giả thuyết còn lại và bằng chứng phù hợp để phân biệt.

### Bài 17. Hoàn nguyên có file khác

Thư mục .service.d có drop-in lab và một drop-in quản trị khác. Có nên xóa cả thư mục hoặc dùng revert unit để rút proxy không? Nêu quy trình đúng tài sản.

### Bài 18. Báo cáo giới hạn

Lập ma trận shell/APT/systemd có bằng chứng đường đi. Kể cả các phép thử đạt, hãy nêu ít nhất ba điều chưa được chứng minh về workload thật.

## 15. Hướng dẫn trả lời — phần tự đối chiếu riêng

### Đáp án bài 1

Shell export chỉ truyền cho process con phù hợp, không sửa môi trường toàn máy. Sudo có policy lọc/giữ môi trường riêng; APT có Acquire/source config riêng. System service được manager khởi chạy, không tự đọc môi trường terminal hoặc .bashrc của user.

Ngoài scope, client còn phải hỗ trợ biến đó và không có cấu hình cạnh tranh. Phải kiểm chứng từng process, không lấy curl user làm đại diện.

### Đáp án bài 2

Biến https_proxy chỉ lựa chọn proxy cho URL HTTPS theo client. Giá trị http:// mô tả cách kết nối tới proxy HTTP; với proxy hỗ trợ, client có thể tạo CONNECT tunnel rồi thực hiện TLS tới origin.

Đổi thành https:// yêu cầu proxy endpoint/client hỗ trợ TLS tới proxy và trust tương ứng. Không có cơ sở tự thay scheme từ scheme của origin.

### Đáp án bài 3

Không. Process đã chạy giữ môi trường được tạo khi khởi chạy theo cơ chế của nó; export ở shell khác không cập nhật ngược.

Với system service, xem unit/drop-in, EnvironmentFile và app-specific config. Thay environment thường cần process mới theo kế hoạch, không chỉ ghi biến ở user shell.

### Đáp án bài 4

Chưa đủ. Curl có quy tắc riêng với biến HTTP: dùng lowercase `http_proxy`. Đọc client docs, export/phạm vi và no_proxy trước khi quy lỗi proxy server.

Bài dùng lowercase nhất quán và loại các biến cạnh tranh trong subshell lab. Không suy ra mọi client khác cũng có cùng quy tắc.

### Đáp án bài 5

Parser no_proxy và phiên bản client khác nhau. Hỗ trợ CIDR của curl không là cam kết cho client khác.

Đọc tài liệu client thực, dùng ngoại lệ đơn giản phù hợp contract rồi kiểm tra client/proxy/origin log. Nếu client có cấu hình bypass riêng, dùng cơ chế được hỗ trợ thay vì một chuỗi chung chưa được xác minh.

### Đáp án bài 6

Ngoại lệ có thể làm request đi direct dù có proxy setting. Trong phép thử curl của lab, dùng `--proxy ... --noproxy ''` và các timeout phù hợp, sau đó đối chiếu log để chứng minh đường đi.

Chỉ làm cho endpoint được phép qua proxy. Không dùng cách này để thay policy của tổ chức ngoài phạm vi thực hành.

### Đáp án bài 7

Không nên dùng như lời giải mặc định. Giữ mọi biến mở rộng phạm vi môi trường không cần thiết và không xử lý rõ nguồn APT.

Dùng Acquire proxy trong một lần gọi hoặc file APT được quản lý, cùng host-specific DIRECT nếu yêu cầu. Không đổi sudoers của lab để làm cho một cấu hình proxy tới đúng client.

### Đáp án bài 8

~~~text
Acquire::http::Proxy "http://proxy.lab.test:3128/";
Acquire::https::Proxy "http://proxy.lab.test:3128/";
Acquire::http::Proxy::mirror.direct.lab.test "DIRECT";
Acquire::https::Proxy::mirror.direct.lab.test "DIRECT";
~~~

Cần file name/location hợp lệ và đọc effective config; host-specific entry/autodetect khác có thể ảnh hưởng. Không chép credential vào fragment.

### Đáp án bài 9

Update tải/cập nhật chỉ mục package theo các source đang bật, không thực hiện việc cài/nâng cấp package như upgrade.

Một nguồn lỗi có thể được báo warning và index cũ còn được dùng theo tình huống/bản cài; phải đọc output từng source và bằng chứng request. Bài không cần install/upgrade để chứng minh proxy.

Rút proxy file không tự xóa mọi cache/index đã tải; đó là thay đổi trạng thái riêng của phép update.

### Đáp án bài 10

407 liên quan yêu cầu xác thực proxy trong ngữ cảnh thích hợp. 401 thường liên quan xác thực origin. Lỗi TLS verification là vấn đề trust/identity/thời gian của endpoint TLS theo giai đoạn kết nối.

Mỗi loại có cơ chế và dữ liệu khác. Dùng sai credential không giải quyết đúng bên; bỏ TLS loại một kiểm tra quan trọng thay vì chữa nguyên nhân. Xác định bên trả/giai đoạn, rồi dùng cấu hình được hỗ trợ.

### Đáp án bài 11

Không. Environment không thực hiện Bash variable expansion cho chuỗi đó.

Cách rõ ràng:

~~~ini
Environment="http_proxy=http://proxy.lab.test:3128"
Environment="https_proxy=http://proxy.lab.test:3128"
~~~

Vẫn phải xét các EnvironmentFile/UnsetEnvironment và app support. Không tự đưa command substitution vào unit để né việc thiết kế nguồn.

### Đáp án bài 12

Daemon-reload nạp lại cấu hình unit cho manager; reload unit yêu cầu ứng dụng reload theo khả năng của nó; restart tạo vòng dừng/chạy lại theo semantics unit, có thể làm process mới nhận môi trường mới.

Không thao tác nào tự bảo đảm mọi request của ứng dụng dùng proxy. Cần app support, config effective và phép thử/log cho URL liên quan.

### Đáp án bài 13

Không luôn là lỗi. Unit oneshot không RemainAfterExit có thể trở lại inactive sau khi command hoàn tất thành công.

Đọc Result, ExecMainCode/ExecMainStatus, exit code của command start/restart, journal đúng lần chạy và proxy log. Với daemon dài hạn, tiêu chí state khác và phải theo thiết kế service đó.

### Đáp án bài 14

Mode 600 bảo vệ việc đọc file theo quyền nhưng không xóa các rủi ro khi password trở thành environment hoặc bị công cụ/log thu thập. Không thể gọi an toàn tuyệt đối từ một mode bit.

Chọn cơ chế secret được ứng dụng và hệ thống hỗ trợ, có quản lý quyền/vòng đời. Systemd credential file chỉ hữu ích khi ứng dụng/tích hợp thực sự đọc nó; không tự giải quyết proxy authentication.

### Đáp án bài 15

Khi qua proxy, origin có thể được proxy phân giải. Khi bypass, client phải phân giải và kết nối trực tiếp theo đường của mình.

Cần kiểm tra exact hostname, no_proxy match, DNS client và route/direct policy. Không kết luận proxy hỏng; cũng không tự thêm entry hosts đoán để che thiếu DNS.

### Đáp án bài 16

Giả thuyết 1: process chưa được tạo lại sau thay environment. Kiểm tra lifecycle/thời điểm khởi chạy và áp dụng theo semantics của service.

Giả thuyết 2: ứng dụng không đọc biến hoặc app config/CLI override. Xem tài liệu/source config và phép thử hành vi đúng client. Environment có mặt là bằng chứng cấu hình, chưa phải bằng chứng sử dụng.

### Đáp án bài 17

Không xóa cả thư mục hoặc rút mọi local override. So khớp đúng file lab với authored, kiểm tra không có sửa cạnh tranh, move đúng file ra ngoài active path rồi daemon-reload.

Với process dài hạn, còn phải áp baseline bằng khởi chạy lại phù hợp. Đọc cat/show và kiểm chứng hành vi baseline. Giữ drop-in quản trị khác nguyên trạng.

### Đáp án bài 18

Ma trận có thể là:

| Scope | Cấu hình | Phép thử | Bằng chứng đường đi |
|---|---|---|---|
| Shell | Biến trong subshell | HTTP/HTTPS/direct health | Client output đã lọc + proxy/origin log |
| APT | Acquire generic + DIRECT host | Update các repo lab | Output từng source + log request |
| Systemd | Drop-in đúng unit | Probe process mới | Manager/readback + Result/journal + proxy log |

Giới hạn có thể gồm: chưa kiểm chứng mọi ứng dụng, HTTPS của daemon khác, credential expiry, redirect khác host, container bên trong service hoặc hành vi sau boot nếu chưa thử.

Cũng chưa thể suy ra proxy cung cấp HA, bảo toàn mọi phiên hoặc thay thế routing/DNS/firewall. Kết luận phải gắn với client, URL, scope và sự kiện đã kiểm tra.

## 16. Mẫu ghi nhận kết quả

~~~text
Mục tiêu:
  Client/process:
  URL và scheme:
  Proxy endpoint/scheme/port:
  Host phải qua proxy:
  Host phải DIRECT:
  Authentication/TLS contract:

Môi trường:
  Ubuntu:
  Shell:
  Curl/APT/systemd version:
  DNS/route tới proxy:
  DNS/route tới direct target:
  Proxy/repository/service fixture:
  Console/snapshot:
  Không có credential trong phép thử:

Baseline:
  Nguồn shell proxy:
  APT effective source:
  Unit/drop-in/environment source:
  File nào đã có/chưa có:
  Client config hoặc autodetect cạnh tranh:

Thay đổi:
  Scope:
  File/assignment:
  Backup và authored copy:
  Quyền/chủ sở hữu:
  Readback:
  Manager reload/process mới nếu có:

Kiểm tra:
  HTTP qua proxy:
  HTTPS qua proxy, TLS:
  Endpoint DIRECT:
  APT output từng source:
  Service Result/ExecMainStatus:
  Proxy/origin log đối chiếu:
  Lỗi và bên trả/giai đoạn:
  Secret đã được loại khỏi báo cáo:

Trạng thái cuối:
  Giữ hay rút từng scope:
  Shell cha:
  APT file/effective config:
  Unit drop-in/manager/process:
  Chức năng baseline:
  Persistence sau login/reconnect/boot: đã/chưa thử
  Giới hạn kết luận:
~~~

Quản lý proxy hiệu quả bắt đầu từ phạm vi của process và nguồn cấu hình mà client thực sự đọc. Đọc lại từng scope, kiểm chứng đường đi và giữ cách hoàn nguyên đúng tài sản giúp thay đổi có thể giải thích và vận hành được.

