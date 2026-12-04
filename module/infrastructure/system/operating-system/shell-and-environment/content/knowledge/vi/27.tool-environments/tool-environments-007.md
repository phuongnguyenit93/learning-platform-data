# Biến proxy và cấu hình riêng của từng công cụ

Bạn ở trong mạng doanh nghiệp phải đi qua một HTTP proxy để tải gói. `curl` truy cập được registry, nhưng `git clone` vẫn lỗi; `npm install` chạy được trong terminal nhưng thất bại khi CI chạy trong container; `Invoke-WebRequest` trên PowerShell lại dùng một đường kết nối khác. Việc đặt `HTTPS_PROXY` một lần **không bảo đảm** mọi công cụ sẽ tự sử dụng cùng proxy hoặc cùng quy tắc bỏ qua proxy.

Trong chương **Môi trường công cụ** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, bài này giải thích ranh giới giữa **biến môi trường của shell**, **cấu hình riêng từng công cụ**, **cấu hình hệ điều hành** và **mạng thật**. Đây là kỹ năng thiết yếu khi làm chủ Bash, PowerShell, `PATH`, quoting, pipeline, mã thoát, script, container và tự động hóa có thể kiểm chứng.

> **Nguyên tắc an toàn:** tất cả hostname như `proxy.example.net`, `packages.example.org` và `internal.example.org` trong bài là **giả định**. Không sao chép lệnh ghi cấu hình vào máy làm việc hoặc CI thật khi chưa có quyền quản trị. Proxy URL có thể chứa tài khoản, mật khẩu, tên máy nội bộ; **không in thẳng proxy credentials vào terminal, logs, ticket, chat hay Git repository**. Những ví dụ thiết lập biến được đánh dấu rõ phạm vi và nên thử trong một phiên riêng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích HTTP/HTTPS forward proxy, cách máy khách kết nối và tại sao **URL đích `https://` không bắt buộc proxy URL bắt đầu bằng `https://`**.
- Phân biệt `http_proxy`, `https_proxy`, `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, `no_proxy` và các quy tắc **phụ thuộc chương trình**.
- Hiểu ngoại lệ bảo mật **`HTTP_PROXY` viết hoa trong `curl`** và rủi ro HTTPoxy/CGI.
- Biết `NO_PROXY` là danh sách bypass **không có ngữ nghĩa hoàn toàn thống nhất** giữa các công cụ; phân tích domain suffix, cổng, IPv4/IPv6, CIDR và localhost.
- Xác định biến proxy ở **Process/User/Machine** trên Windows hoặc shell session trên Unix; phân biệt inheritance với cấu hình persistent.
- Chẩn đoán proxy của `curl`, `wget`, Git, npm, pip/Requests, APT, Maven/Gradle, Docker và PowerShell mà không làm rò bí mật.
- Giải thích cách công cụ chọn giữa **CLI flag, config file, environment và OS proxy/PAC**, cùng vai trò proxy auth.
- Phân biệt lỗi mạng/DNS, proxy auth `407`, firewall, TLS trust, sai certificate và lỗi của registry/package manager.
- Thiết kế workflow kiểm tra **scope → nguồn config → đường kết nối → trust → kết quả**, khôi phục được mà không tắt TLS verification.
- Cấu hình theo đặc quyền tối thiểu cho **một lệnh, một dự án, một job/container**, tránh lan credentials sang tiến trình không liên quan.

## 2. Proxy đứng ở đâu trong đường kết nối?

Một **forward proxy** nhận kết nối từ client rồi thay client truy cập máy đích theo chính sách mạng:

```text
             Không dùng proxy
  Client ----------------------------> origin.example.org

                   Dùng proxy
  Client -----> proxy.example.net:3128 -----> origin.example.org
                 |                              |
                 +--- auth / allowlist / log ---+
```

Proxy có thể được dùng để kiểm soát egress, ghi log, cache, xác thực hoặc kiểm tra dữ liệu theo chính sách. Nó không phải **VPN**, cũng không phải DNS resolver hay firewall dù những hệ thống này có thể kết hợp.

### 2.1. HTTP target và HTTPS target là hai khái niệm khác proxy scheme

Hai URL sau mô tả **đường đích**:

```text
http://packages.example.org
https://packages.example.org
```

Còn URL proxy mô tả **giao thức kết nối tới proxy**:

```text
http://proxy.example.net:3128
```

Một HTTPS request hoàn toàn có thể dùng **HTTP proxy URL** qua cơ chế HTTP `CONNECT` để thiết lập tunnel TLS tới origin. Vì thế, ví dụ thông dụng:

```text
http_proxy=http://proxy.example.net:3128
https_proxy=http://proxy.example.net:3128
```

không phải lỗi chỉ vì giá trị của `https_proxy` bắt đầu bằng `http://`. Nếu proxy endpoint thật sự cung cấp **HTTPS tới chính proxy**, giá trị có thể bắt đầu `https://` khi client hỗ trợ. **Không đổi scheme theo tên biến một cách máy móc.**

### 2.2. TLS tới đích và TLS tới proxy có thể là hai lớp

```text
Client --(HTTP hoặc HTTPS tới proxy)--> Proxy
Client ===== TLS tunnel tới origin qua CONNECT ===== Origin
```

Khi dùng HTTP `CONNECT`, chứng thư của **origin** vẫn cần được xác minh bởi client. Nếu doanh nghiệp triển khai **TLS inspection**, client có thể thấy certificate được ký bởi CA do doanh nghiệp quản lý. Việc cài/ủy quyền CA này phải theo chính sách bảo mật; **không giải quyết bằng cách tắt kiểm tra TLS**.

### 2.3. DNS và SOCKS proxy có thể khác

Một client HTTP proxy có thể gửi tên host đích cho proxy xử lý trong tunnel. Với SOCKS, cách giải quyết DNS tại client hoặc phía proxy có thể phụ thuộc giao thức và lựa chọn client, ví dụ `socks5://` so với `socks5h://` trong các công cụ hỗ trợ cách phân biệt đó.

Không suy rằng mọi proxy đều phân giải DNS hộ client; khi lỗi `Could not resolve host`, cần phân biệt client đang phân giải **proxy host** hay **origin host**.

## 3. Nhóm biến môi trường thường gặp

| Biến | Ý nghĩa phổ biến | Lưu ý |
| --- | --- | --- |
| `http_proxy` | Proxy cho request có URL đích HTTP | `curl` ưu tiên dạng thường và **không dùng `HTTP_PROXY` viết hoa** trên hệ phân biệt hoa/thường |
| `https_proxy` | Proxy cho request có URL đích HTTPS | Giá trị thường là URL của HTTP proxy; không bắt buộc `https://` |
| `HTTP_PROXY` | Biến viết hoa nhiều library nhận | Có ngoại lệ bảo mật quan trọng với `curl`; không được giả định portable |
| `HTTPS_PROXY` | Biến viết hoa cho HTTPS destination | Nhiều công cụ đọc, nhưng thứ tự ưu tiên có thể khác |
| `ALL_PROXY` / `all_proxy` | Fallback chung cho giao thức chưa có proxy riêng | Không phải mọi tool hỗ trợ SOCKS hoặc fallback này |
| `NO_PROXY` / `no_proxy` | Danh sách đích **không** đi qua proxy | Quy tắc match phụ thuộc implementation, không có parser chung |
| `FTP_PROXY` / `ftp_proxy` | Proxy cho một số công cụ/giao thức FTP | Chỉ có ý nghĩa khi tool còn hỗ trợ |

Trên Linux/macOS, tên biến môi trường **phân biệt hoa thường**, nên `https_proxy` và `HTTPS_PROXY` có thể cùng tồn tại với **hai giá trị khác nhau**. `curl` thường ưu tiên lowercase khi cả hai được định nghĩa; công cụ khác có thể chọn khác.

Trên Windows, xử lý tên environment variables nhìn chung **không phân biệt hoa/thường** ở cấp hệ điều hành. Không xây script dựa vào việc giữ hai giá trị độc lập chỉ khác kiểu chữ trên Windows.

### 3.1. Một ví dụ minh họa không có credentials

```text
http_proxy  = http://proxy.example.net:3128
https_proxy = http://proxy.example.net:3128
no_proxy    = localhost,127.0.0.1,.internal.example.org
```

Ở đây `no_proxy` dự định bỏ proxy cho các địa chỉ local và một domain nội bộ. **Không có bảo đảm** tất cả tool sẽ hiểu dấu chấm đầu domain giống nhau hoặc bỏ proxy cho IPv6 loopback khi chỉ có `127.0.0.1`.

### 3.2. Proxy URL có username/password là dữ liệu nhạy cảm

Dạng URL trong nhiều công cụ:

```text
scheme://username:password@proxy.example.net:3128
```

Chỉ là **sơ đồ**, không nên dùng trong script thực. Credentials nằm trong environment, shell history, process argument, diagnostic logs, Docker configuration, CI variable expansion hoặc config file có thể bị người có quyền truy cập đọc được.

Nếu mạng dùng proxy authentication, ưu tiên **credential helper, OS-integrated authentication, secret store hoặc cơ chế do tổ chức hỗ trợ**; không lưu mật khẩu thô trong tài liệu, repository hoặc `Dockerfile`.

### 3.3. Vì sao `HTTP_PROXY` là ngoại lệ với curl?

Trong môi trường CGI, HTTP request header tên `Proxy` có thể tạo biến môi trường `HTTP_PROXY`. Nếu một HTTP client tự tin dùng giá trị đó làm proxy, **request bên ngoài có thể ảnh hưởng proxy của server-side program**; đây là nguồn gốc của nhóm lỗ hổng được gọi là *HTTPoxy*.

Do đó, theo tài liệu curl, khi hệ điều hành phân biệt tên biến hoa/thường, curl chỉ chấp nhận **`http_proxy` viết thường** cho HTTP target; `HTTPS_PROXY` và các biến khác có thể dùng viết hoa. **Không tạo HTTP_PROXY từ header không đáng tin rồi truyền xuống child processes.**

### 3.4. Môi trường là input, không phải hợp đồng bắt buộc của mọi chương trình

Các biến trên là **quy ước được nhiều HTTP libraries hỗ trợ**. Một chương trình có thể:

- Không đọc bất kỳ biến proxy nào.
- Đọc chỉ lowercase, chỉ uppercase, hoặc hỗ trợ cả hai.
- Đọc environment một lần lúc khởi động/khởi tạo client rồi cache.
- Ưu tiên command flag, config file, OS settings, PAC hoặc API option.
- Chọn proxy riêng theo URL, scheme, registry hoặc tài khoản.

Vì vậy, không nên nói “đã `export HTTPS_PROXY` thì toàn bộ ứng dụng phải đi qua proxy”.

## 4. `NO_PROXY` không phải ngôn ngữ cấu hình thống nhất

Với nhiều HTTP clients, `NO_PROXY` là danh sách các host/domain cần **bỏ qua proxy**. Nhưng dấu chấm đầu, wildcard, địa chỉ IP, CIDR, cổng và tên host ngắn không được mọi thư viện xử lý giống nhau.

### 4.1. Các mục thường xuất hiện

```text
localhost,127.0.0.1,::1,.internal.example.org
```

Mục đích thường là cho loopback hoặc tài nguyên nội bộ đi thẳng. Tuy nhiên, `localhost` **khác** `127.0.0.1` và `::1` trong một số cơ chế match: client có thể so **hostname trong URL**, không nhất thiết resolve DNS rồi tự nhận mọi địa chỉ tương ứng là loopback.

Nếu có service dùng `http://service:8080` trong container, `NO_PROXY=localhost` không tự bỏ proxy cho hostname `service`.

### 4.2. Matching theo domain và dấu chấm

Trong curl, một mục dạng `.example.org` thường dùng để match domain và subdomains theo quy tắc curl. Ví dụ dự định:

```text
no_proxy=.internal.example.org
```

Nhưng các implementation khác có thể hiểu `example.org`, `.example.org`, `*.example.org` không giống nhau. Dùng **tài liệu của chính client**, kiểm thử host gốc, subdomain và host có suffix dễ nhầm như `notexample.org`.

### 4.3. Dấu `*` có thể tắt proxy cho mọi đích

Với curl:

```text
NO_PROXY=*
```

nghĩa là **bỏ qua proxy với tất cả host**. Đây không phải cấu hình an toàn để “chữa lỗi tạm” ở môi trường bắt buộc egress qua proxy; nó có thể làm request đi trực tiếp, bị firewall chặn hoặc vượt quy định truy cập mạng.

Đừng suy wildcard `*` có cùng ý nghĩa ở mọi tool hoặc chèn wildcard rộng vào CI/shared environment khi chưa được phép.

### 4.4. CIDR và IP address

Curl hỗ trợ dạng CIDR trong `NO_PROXY` từ **curl 7.86.0**, ví dụ:

```text
no_proxy=127.0.0.1,192.0.2.0/24
```

Tuy nhiên, nhiều tool hoặc thư viện khác **không hỗ trợ CIDR** trong `NO_PROXY`, hoặc chỉ match host literal chứ không resolve địa chỉ. Phân biệt **địa chỉ host trong URL** với IP được DNS trả về; đừng kỳ vọng `NO_PROXY=10.0.0.0/8` tự hoạt động ở mọi chương trình.

### 4.5. Port-specific bypass

Một số clients cho phép entry dạng `host:port`; một số khác không, hoặc match port theo quy tắc riêng. Vì vậy:

```text
no_proxy=internal.example.org:8443
```

không thể được xem là cú pháp portable. Nếu ứng dụng dùng nhiều cổng cho cùng host, phải kiểm tra **client thực tế** thay vì suy rằng danh sách giống cURL.

### 4.6. `NO_PROXY` sai có thể gây cả lỗi và rủi ro

- **Bỏ proxy quá rộng:** kết nối đi trực tiếp, không qua kiểm soát mạng dự kiến.
- **Bỏ proxy quá hẹp:** traffic nội bộ bị gửi tới egress proxy bên ngoài; có thể lộ hostname/tên dịch vụ và bị từ chối.
- **Không nhất quán giữa app:** `curl` bypass được, npm hoặc Java vẫn dùng proxy.
- **Nhầm resolver:** một số clients so domain trước khi DNS; một số khác có logic IP riêng.

Giải pháp là **định nghĩa danh sách đích cần bypass cho từng tool**, kiểm thử và chỉ cấp đúng scope cần thiết, không phải sao chép một chuỗi `NO_PROXY` rất dài vào mọi profile.

## 5. Scope biến môi trường: lệnh, phiên, user và machine

Proxy env thường được **tiến trình con kế thừa** giống các biến môi trường khác. Việc một tool chạy trong terminal nhìn thấy biến **không chứng minh** service, IDE, CI runner hoặc container được khởi tạo với cùng environment block.

### 5.1. Bash: gắn proxy cho một lời gọi

Với lệnh **chỉ minh họa**, chưa thực hiện network:

```bash
https_proxy='http://proxy.example.net:3128' \
    curl --version
```

Shell truyền `https_proxy` cho **lời gọi `curl --version`**, không sửa cấu hình persistent. `curl --version` thường chỉ in thông tin phiên bản và không cần kết nối mạng; ở đây ta học **cú pháp gán tạm theo command**, không xác minh proxy hoạt động.

### 5.2. Bash: đặt cho shell và child processes

```bash
# CÓ TÁC DỤNG trong shell hiện tại và child được tạo sau đó:
export https_proxy='http://proxy.example.net:3128'

# Chỉ xem biến nào đã được khai báo, không in giá trị:
if printenv https_proxy >/dev/null; then
    printf 'https_proxy is set\n'
fi
```

Lệnh `export` làm biến trở thành một phần environment được truyền cho child. Nó **không tự làm các process đang chạy trước đó cập nhật giá trị**, và không tự biến thành thiết lập của OS.

### 5.3. Bash: dùng subshell để tránh làm bẩn phiên

```bash
(
    export http_proxy='http://proxy.example.net:3128'
    export https_proxy='http://proxy.example.net:3128'
    export no_proxy='localhost,127.0.0.1,.internal.example.org'

    # Chạy command đã kiểm tra trong phạm vi subshell ở đây.
    # curl --version
)

# Proxy environment của shell cha không bị thay bởi nhóm trên.
```

Cần chú ý: nếu shell cha **đã có proxy variables**, subshell kế thừa chúng trước khi các lệnh gán mới chạy. Muốn có môi trường hoàn toàn xác định, phải **chủ động kiểm soát toàn bộ các biến liên quan** cả hoa/thường, không chỉ đặt một biến rồi cho rằng mọi nguồn cũ biến mất.

### 5.4. PowerShell: chỉ đổi Process environment

```powershell
# MINH HỌA: chỉnh environment trong chính phiên PowerShell.
$env:HTTPS_PROXY = 'http://proxy.example.net:3128'

# Quan sát tên biến proxy đang có; KHÔNG in giá trị.
Get-ChildItem Env: |
    Where-Object { $_.Name -match '(?i)(^|_)proxy$' } |
    Select-Object -ExpandProperty Name
```

Tại Windows PowerShell 5.1 hoặc PowerShell 7+, cú pháp `$env:NAME` thay **Process scope**. Nó không tự ghi registry User/Machine, không đổi proxy Settings của Windows và không đảm bảo `Invoke-WebRequest`, Git hay chương trình đang chạy sẵn sẽ đọc giá trị mới.

### 5.5. PowerShell: save/restore trong cùng phiên

```powershell
$original = [Environment]::GetEnvironmentVariable(
    'HTTPS_PROXY', 'Process'
)

try {
    $env:HTTPS_PROXY = 'http://proxy.example.net:3128'
    # Chỉ chạy công cụ tin cậy ở đây.
}
finally {
    [Environment]::SetEnvironmentVariable(
        'HTTPS_PROXY', $original, 'Process'
    )
}
```

Mẫu này hoàn nguyên **một biến**, nhưng có thể còn các biến proxy khác ở case khác hoặc các cấu hình riêng của tool. `finally` chỉ chạy khi tiến trình còn có cơ hội thực thi cleanup. Để cách ly tốt hơn, khởi chạy **một child process với environment kiểm soát**.

### 5.6. Windows User/Machine không phải Process

Trên Windows, environment variables có thể tồn tại ở `User` và `Machine`. Đọc một **tên biến cụ thể**:

```powershell
$name = 'HTTPS_PROXY'

[pscustomobject]@{
    ProcessDefined = ($null -ne
        [Environment]::GetEnvironmentVariable($name, 'Process'))
    UserDefined = ($null -ne
        [Environment]::GetEnvironmentVariable($name, 'User'))
    MachineDefined = ($null -ne
        [Environment]::GetEnvironmentVariable($name, 'Machine'))
}
```

Đây là **chẩn đoán chỉ đọc**, không in URL hoặc credentials. Việc tạo biến User/Machine persistent cần quyền, approval và kiểm tra an toàn vì những phiên mới có thể kế thừa credentials; không khuyến nghị lưu proxy password ở scope Machine.

### 5.7. CI, service và IDE khác terminal tương tác

Một build runner hoặc service account có thể:

- Không đọc `~/.bashrc`, PowerShell profile hoặc file cấu hình cá nhân.
- Chạy dưới identity/`HOME` khác.
- Đọc proxy env ở thời điểm process startup rồi cache.
- Được container runtime hoặc service manager cấp environment riêng.
- Thấy config từ volume/project hoặc chính sách tổ chức.

Khi proxy hoạt động ở terminal nhưng không hoạt động ở CI, cần xác minh **đúng process/launcher**, không tự thêm biến persistent cho toàn máy để “chắc ăn”.

## 6. `curl`: môi trường, tham số và ngoại lệ bảo mật

`curl` là công cụ quan sát mạng hữu ích vì có tài liệu proxy tương đối rõ. Nhưng phiên bản curl, cách biên dịch libcurl, native proxy support và tính năng TLS có thể khác nhau.

### 6.1. Cách curl chọn biến proxy

Với URL đích:

```text
http://api.example.org/health
```

`curl` trên hệ phân biệt hoa/thường kiểm tra `http_proxy` viết thường; với:

```text
https://api.example.org/health
```

`curl` có thể đọc `https_proxy` hoặc `HTTPS_PROXY`. Nếu không có biến proxy theo giao thức, `ALL_PROXY`/`all_proxy` có thể đóng vai trò fallback.

Khi cả dạng hoa/thường của một biến hợp lệ cùng có trên hệ phân biệt hoa/thường, curl thường ưu tiên **lowercase**. Ngoại lệ: curl **không chấp nhận `HTTP_PROXY` viết hoa** cho HTTP target vì lý do HTTPoxy.

### 6.2. `--proxy` đặt proxy cho một lời gọi

```bash
# MINH HỌA, sẽ kết nối mạng nếu chạy:
curl --proxy 'http://proxy.example.net:3128' \
    --head 'https://packages.example.org/'
```

Chương trình dùng `--proxy` để chỉ định proxy cho lời gọi này, không cần ghi `~/.curlrc` hoặc biến môi trường bền vững. Với mạng bắt buộc có authentication, cần cơ chế xác thực được phê duyệt; **không đưa `user:password@...` vào command history**.

### 6.3. `--noproxy` là ngoại lệ per-command

```bash
# MINH HỌA: tùy chọn bỏ proxy cho hostname ở lời gọi này.
curl --noproxy 'localhost,127.0.0.1' \
    --head 'http://localhost:8080/'
```

Khi dùng `--noproxy '*'` trong curl, mọi host được yêu cầu đi thẳng; không dùng để vượt proxy doanh nghiệp. `--noproxy` chỉ áp dụng cho **curl**, không tự thay `NO_PROXY` của process hay cách npm/Maven lựa chọn kết nối.

### 6.4. Quan sát thông tin phiên bản trước

```bash
curl --version
```

Lệnh này thường không cần mạng. Phiên bản giúp xác định tính năng như hỗ trợ CIDR trong `NO_PROXY`. Trên Windows/PowerShell, `curl` có thể được ánh xạ thành alias trong Windows PowerShell 5.1; kiểm tra lệnh thực ở phần PowerShell trước khi suy đó là executable curl.

### 6.5. Không bật verbose tùy tiện trên request có secret

```bash
# CÓ RỦI RO LOG SENSITIVE: chỉ minh họa khi được phép.
curl --verbose 'https://packages.example.org/'
```

`-v` có thể tiết lộ hostname proxy, headers, proxy authentication flow hoặc thông tin cấu hình mạng tùy phiên bản và redaction của công cụ. Không đính kèm **log verbose thô** vào ticket công khai. Nếu cần điều tra, giới hạn scope, sử dụng endpoint test, redact và tuân thủ quy định tổ chức.

## 7. GNU Wget: có `.wgetrc` ngoài environment

GNU Wget hỗ trợ các biến thông dụng `http_proxy`, `https_proxy`, `ftp_proxy`, `no_proxy`; đồng thời có các tùy chọn trong file cấu hình như `.wgetrc` hoặc command options.

### 7.1. File cấu hình riêng

Ví dụ **chỉ mô tả**, không yêu cầu tạo `.wgetrc` thật:

```text
# Dạng cấu hình GNU Wget, không phải cú pháp Bash:
use_proxy = on
http_proxy = http://proxy.example.net:3128/
https_proxy = http://proxy.example.net:3128/
no_proxy = localhost,.internal.example.org
```

Ở Wget, cấu hình trong file có thể ghi đè environment tương ứng. Vì vậy cùng process có biến `https_proxy` nhưng `wget` vẫn có thể đi theo một proxy khác nếu có config file riêng.

### 7.2. Bỏ proxy cho đúng một lời gọi

```bash
# CHỈ MINH HỌA, sẽ kết nối trực tiếp nếu chạy:
wget --no-proxy 'https://packages.example.org/'
```

`--no-proxy` tắt sử dụng proxy của Wget trong lời gọi đó. Không dùng như workaround khi tổ chức yêu cầu egress qua proxy; kiểm tra trước xem đây là **đích nội bộ được phép direct** hay không.

### 7.3. Wget không hoàn toàn giống curl

Hai tool có thể khác cách đọc biến hoa/thường, matching `no_proxy`, authentication, version và config. Không dùng kết quả `curl` làm chứng cứ duy nhất cho **Wget**; kiểm tra cấu hình và phiên bản GNU Wget thực sự chạy.

## 8. Git: `http.proxy` có thể ghi đè proxy environment

Git sử dụng HTTP transport cho các remote dạng `https://...` và có cấu hình `http.proxy` riêng. Với Git/libcurl, giá trị `http.proxy` có thể **override proxy được cung cấp qua `http_proxy`, `https_proxy`, `all_proxy`** theo tài liệu Git.

### 8.1. Các lớp Git config thường gặp

| Phạm vi | Ví dụ nguồn | Ý nghĩa |
| --- | --- | --- |
| System | Cấu hình Git toàn máy | Ảnh hưởng nhiều tài khoản dùng Git tương ứng |
| Global | Config của user | Ảnh hưởng nhiều repository của user |
| Local | `.git/config` trong repository | Chỉ repository đó |
| Worktree | Cấu hình worktree khi được bật/hỗ trợ | Scope phù hợp từng worktree |
| CLI `-c` | `git -c key=value ...` | Ưu tiên cho lời gọi Git đó |
| Environment | `http_proxy`, `https_proxy`, v.v. | Nguồn proxy mà Git/libcurl có thể dùng |

Thứ tự thắng thua của **mọi** tùy chọn còn phụ thuộc key, config includes, command options và phiên bản. `git -c` có thể được dùng khi cần giới hạn thay đổi một lời gọi. **Đừng giả định một `git config --global` là không thể bị override**.

### 8.2. Quan sát config nguồn mà không in credentials

Trong repository đã được phép kiểm tra, một lệnh hữu ích:

```bash
git config --list --show-origin --show-scope
```

**Cảnh báo:** đầu ra đầy đủ có thể chứa proxy URLs có credentials, token ở URL remote và thông tin nội bộ. Không chạy rồi copy nguyên output lên chat công khai. Với phiên bản Git hỗ trợ, có thể chỉ lấy **tên key** để kiểm tra:

```bash
git config --name-only --list |
    grep -Ei '(^http\..*proxy$|^remote\..*proxy$)'
```

Danh sách key cũng có thể tiết lộ host/path nội bộ nếu Git dùng config key theo URL. Đừng coi nó là dữ liệu công khai mặc định.

### 8.3. Cấu hình proxy cho đúng một lời gọi Git

```bash
# MINH HỌA, KHÔNG GỌI FETCH/CLONE THẬT:
git -c http.proxy='http://proxy.example.net:3128' --version
```

Đoạn này minh họa `-c` nhưng `--version` không thực hiện network nên **không xác minh kết nối proxy**. Khi dùng với `fetch`/`clone` thật, phải được phép kết nối và biết cách Git chọn remote/HTTP transport.

### 8.4. Cấu hình theo URL trong Git

Git có thể hỗ trợ cấu hình HTTP theo URL như:

```ini
# Ví dụ cú pháp Git config, không phải shell script:
[http "https://packages.example.org/"]
    proxy = http://proxy.example.net:3128
```

Mức độ match prefix URL, ưu tiên và hỗ trợ proxy theo host phụ thuộc quy tắc Git. Ưu điểm là có thể giới hạn proxy cho **một remote/domain**, thay vì đưa nó cho mọi request. Tuy nhiên, đừng áp cấu hình vào `.git/config` chưa được xem hoặc `.gitconfig` toàn user khi chỉ muốn thử một lời gọi.

### 8.5. Git SSH không nhất thiết đọc HTTP proxy

Một Git remote:

```text
git@example.org:team/repo.git
```

có thể sử dụng **SSH transport**, không phải HTTPS/libcurl. `http.proxy` hoặc `HTTPS_PROXY` không tự có hiệu lực cho SSH. SSH có cơ chế `ProxyCommand`, `ProxyJump` và cấu hình riêng; không tự thêm chúng vào `~/.ssh/config` nếu chưa có hướng dẫn bảo mật.

Khi `git clone` thất bại, bước đầu tiên là xác định **remote URL dùng HTTPS hay SSH**, rồi mới chọn tầng proxy đúng.

### 8.6. Không dùng `http.sslVerify=false` để sửa proxy

Nếu Git báo TLS certificate problem, việc tắt SSL/TLS verification để “cho clone chạy” làm mất khả năng kiểm tra máy đích/proxy theo chính sách và có thể che tình huống MITM. Đúng hướng là xác định CA bundle/trust store, proxy inspection và cơ chế cấu hình CA **được quản trị chấp thuận**.

## 9. npm/Node.js: `.npmrc`, environment và ứng dụng con

`npm` có cấu hình riêng như `proxy`, `https-proxy`, `noproxy`, `registry` và `cafile`/`strict-ssl` trong các phiên bản hỗ trợ. Nhiều truy cập registry của npm sử dụng thư viện HTTP hỗ trợ `HTTP_PROXY`, `HTTPS_PROXY` hoặc dạng lowercase, nhưng **không đồng nghĩa mọi ứng dụng Node.js dùng cùng cơ chế**.

### 9.1. Các nguồn cấu hình npm

| Nguồn | Ví dụ | Tác động |
| --- | --- | --- |
| CLI option | `--https-proxy` khi phiên bản hỗ trợ | Chỉ lời gọi npm tương ứng |
| Environment npm | Tên biến dạng `npm_config_*` theo cơ chế npm | Được npm interpret theo rules của nó |
| Project `.npmrc` | File config trong project | Có thể ảnh hưởng developer và CI của project |
| User `.npmrc` | Cấu hình npm của user | Nhiều project của user |
| Global/builtin config | Cài đặt npm môi trường | Có thể tác động nhiều scope |
| `HTTP_PROXY`/`HTTPS_PROXY` | Environment của tiến trình npm | Có thể được HTTP fetch library đọc |

**Thứ tự ưu tiên không tự suy từ thứ tự dòng trong bảng.** npm kết hợp các config sources theo quy tắc npm và version; một dependency hoặc lifecycle script có thể chạy HTTP client riêng.

### 9.2. Ví dụ `.npmrc` chỉ để minh họa

```ini
# KHÔNG chèn credentials vào file được commit.
proxy=http://proxy.example.net:3128
https-proxy=http://proxy.example.net:3128
noproxy=localhost,.internal.example.org
registry=https://registry.npmjs.org/
```

Registry ở đây là một ví dụ công khai thông dụng; trong công ty có thể phải dùng **internal mirror/registry** đã phê duyệt. Đừng đổi registry hoặc bỏ mirror chỉ vì không cài được một package: đó có thể là đường phân phối bảo mật bắt buộc.

### 9.3. `npm install` gọi script khác là một tầng riêng

Khi chạy package scripts hoặc lifecycle hooks, tiến trình con có thể:

- Kế thừa proxy environment.
- Nhận một số biến cấu hình npm.
- Gọi `git`, `curl`, Python, Java hoặc một binary có quy tắc proxy khác.
- Tải dependency từ URL không nằm ở npm registry.

Vì vậy, **npm truy cập registry thành công không chứng minh tất cả postinstall scripts sẽ truy cập mạng thành công**. Cần xác định tool con, egress destination và policy cho phép.

### 9.4. Kiểm tra npm version và nguồn config cẩn thận

```bash
npm --version
npm config get userconfig
```

Các lệnh thường chỉ in version và đường file config; đường path có thể là dữ liệu nội bộ. Ngược lại, `npm config list`, `npm config get proxy`, `npm config get https-proxy` hoặc logs từ `npm install --verbose` **có thể lộ hostname/credentials**. Chỉ sử dụng ở môi trường điều tra có kiểm soát và redact đầu ra trước khi chia sẻ.

### 9.5. Node.js application không tự là npm

Ứng dụng Node sử dụng `fetch`, `http`, `https`, Axios hoặc thư viện HTTP khác có **chế độ proxy khác nhau theo version và library**. Cấu hình `.npmrc` thường phục vụ chính npm, không tự trở thành `proxy` của mọi HTTP request trong ứng dụng Node.

Luôn kiểm tra tài liệu HTTP client **thực tế được ứng dụng dùng**, không chỉ `npm config`.

## 10. Python: pip và Requests có những lớp cấu hình riêng

Python là một hệ sinh thái, không phải một HTTP client duy nhất. `pip`, `urllib`, `requests`, `httpx`, ứng dụng dùng sockets trực tiếp và chương trình viết thêm logic đều có thể xử lý proxy khác nhau.

### 10.1. pip: option, config và environment

`pip` có option `--proxy`, biến cấu hình như `PIP_PROXY` và cấu hình trong `pip.conf`/`pip.ini` tùy hệ thống; các HTTP libraries liên quan còn có thể sử dụng proxy environment thông dụng.

```bash
# Chỉ in thông tin phiên bản pip của interpreter được gọi:
python -m pip --version
```

Không dùng `pip install --proxy 'http://user:password@...'` trong terminal được ghi history hoặc runner log. Những lệnh như `python -m pip config debug` hữu ích để xác định nguồn config nhưng **có thể in giá trị nhạy cảm**; không dán toàn bộ output vào ticket.

### 10.2. Đừng nhầm pip index với proxy

Hai khái niệm:

```text
index-url  = URL của package repository/mirror
proxy      = server trung gian cho network request
```

Một tổ chức có thể yêu cầu `pip` dùng **internal index** cùng một proxy riêng. Đổi `index-url` sang PyPI công khai khi gặp lỗi proxy không nhất thiết sửa được vấn đề và có thể vi phạm supply-chain policy.

### 10.3. Requests: sử dụng environment khi phù hợp

Python Requests thường đọc các biến như `http_proxy`, `https_proxy`, `no_proxy`, `all_proxy` và bản uppercase theo cơ chế môi trường; có thể nhận proxy theo từng request.

Mẫu **không thực hiện network**, chỉ tạo đối tượng:

```python
import requests

session = requests.Session()
print("trust_env:", session.trust_env)
session.close()
```

Trong Requests, thuộc tính `trust_env` ảnh hưởng việc sử dụng môi trường (gồm proxy và một số nguồn config khác). **Không tự đặt `trust_env=False` để vượt proxy**; chỉ làm khi ứng dụng có hợp đồng network cụ thể và được phép.

### 10.4. Session proxy có thể tương tác bất ngờ với environment

Theo tài liệu Requests, `session.proxies` có thể bị proxy environment **ghi đè trong một số đường xử lý**; để chỉ định một proxy cụ thể, tài liệu có hướng truyền `proxies` **ngay trên request**. Dù vậy, không suy thứ tự ưu tiên cho mọi library hoặc version từ một ví dụ của Requests.

Nếu ứng dụng Python chạy dưới cron/CI không thấy proxy, cần đọc **environment của đúng process Python** và config của chính HTTP client, không chỉ `pip config` từ terminal developer.

### 10.5. `NO_PROXY` và trust bundle là hai cơ chế khác nhau

Trong Requests có thể dùng `REQUESTS_CA_BUNDLE` hoặc cơ chế CA riêng theo tài liệu. CA bundle được chọn để **xác minh certificate**, không quyết định host nào phải bypass proxy.

Không dùng `verify=False` trong Requests hay `--trusted-host` của pip như cách chữa một lỗi proxy chưa được xác định. Nếu CA của proxy TLS inspection hợp lệ, cài đặt trust theo hướng dẫn của tổ chức và kiểm chứng chain.

## 11. Java tools: Maven và Gradle không mặc định dùng chuỗi `NO_PROXY`

Nhiều Java networking libraries dựa trên **JVM system properties**, cấu hình của framework hoặc application-specific proxy selectors. Maven và Gradle có những cấu hình chính thức khác nhau.

### 11.1. Maven: `<proxies>` trong `settings.xml`

Ví dụ khái niệm, **không phải file phải tạo thật**:

```xml
<settings>
  <proxies>
    <proxy>
      <id>example-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.net</host>
      <port>3128</port>
      <nonProxyHosts>localhost|*.internal.example.org</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
```

Maven dùng **dấu `|`** để ngăn cách `nonProxyHosts` theo quy ước Java/Maven, khác danh sách dấu phẩy phổ biến của `NO_PROXY`. File user Maven thường ở `~/.m2/settings.xml`, nhưng CI/tool có thể chọn settings file khác. Không hardcode username/password plaintext trong ví dụ hoặc commit settings nội bộ.

### 11.2. Gradle: system properties của JVM

Ví dụ đoạn trong `gradle.properties`:

```properties
systemProp.http.proxyHost=proxy.example.net
systemProp.http.proxyPort=3128
systemProp.https.proxyHost=proxy.example.net
systemProp.https.proxyPort=3128
systemProp.http.nonProxyHosts=localhost|*.internal.example.org
```

Gradle document proxy qua các **JVM system properties**, không thể giả định `https_proxy` hay `NO_PROXY` sẽ tự được dùng bởi mọi plugin/repository resolver.

Chi tiết có thể thay đổi theo Java/Gradle version và plugin. Gradle Daemon có thể giữ process sống qua nhiều lệnh; khi đổi cấu hình cần kiểm chứng **daemon và môi trường thực tế**, không chỉ terminal vừa sửa biến.

### 11.3. `nonProxyHosts` không giống `no_proxy`

Với Maven/Gradle/JVM, quy tắc wildcard, case, separator và port được quyết định bởi Java/tools. Ví dụ cấu hình:

```text
nonProxyHosts = localhost|*.internal.example.org
no_proxy      = localhost,.internal.example.org
```

Chúng có **ý định gần nhau** nhưng không phải hai chuỗi có thể tự thay thế từng byte. Một cấu hình đúng cho curl có thể **sai** khi đưa nguyên vào `gradle.properties`.

### 11.4. TLS/CA của Java có truststore riêng

Một JVM có thể dùng Java truststore hoặc trust manager riêng. Nếu proxy thực hiện TLS inspection, việc browser và curl truy cập được **không chứng minh** Maven/Gradle sẽ tin cùng CA.

Không thay:

```text
https.protocols / trustStore / disable SSL checks
```

một cách thử mò. Cần xem certificate chain và phương án truststore được quản trị, áp dụng phạm vi nhỏ nhất cho tool cần thiết.

## 12. APT trên Debian/Ubuntu: proxy của package manager

APT có thể đọc `http_proxy` trong những tình huống phù hợp, nhưng còn hỗ trợ cấu hình riêng như:

```text
Acquire::http::Proxy
Acquire::https::Proxy
Acquire::http::Proxy::hostname
```

và các cơ chế per-host/direct/proxy auto-detection khác theo phiên bản.

### 12.1. Ví dụ cú pháp APT config

```text
// Đoạn minh họa cấu hình apt.conf, KHÔNG phải shell script:
Acquire::http::Proxy "http://proxy.example.net:3128/";
Acquire::https::Proxy "http://proxy.example.net:3128/";
```

Những dòng kiểu này có thể được triển khai qua file `apt.conf` hoặc các file dưới `apt.conf.d` theo hệ thống đích. **Không chỉnh cấu hình APT toàn máy** khi chỉ muốn kiểm tra một lệnh; cần quyền và policy của máy.

### 12.2. `DIRECT` và per-host config

APT có thể dùng giá trị `DIRECT` ở cấu hình hỗ trợ để bỏ proxy đối với một host nhất định. Điều đó **khác** với việc đặt `NO_PROXY=*` cho toàn bộ process hoặc mọi tool.

Tham số cấu hình APT cần tuân thủ **syntax của APT**; không sao chép `Acquire::http::Proxy` sang `.npmrc` hoặc biến môi trường và mong nó được nhận.

### 12.3. `sudo apt` có thể không thấy biến của shell

Một lời gọi chạy qua `sudo` có environment **khác** terminal của user, theo `sudoers`/PAM/launcher. Do đó:

- `curl` của developer nhìn thấy `http_proxy` không bảo đảm tiến trình APT có cùng biến.
- `sudo` có thể lọc environment variables theo policy.
- Cấu hình APT toàn máy có thể vẫn áp dụng dù biến Process vắng mặt.
- Không mặc định chọn `sudo -E` để cố truyền toàn bộ môi trường (có thể mang credentials hoặc biến không tin cậy).

Giải pháp hợp lệ là cấu hình APT hoặc môi trường của đúng workload theo runbook của tổ chức.

## 13. Docker: proxy của daemon, build và container khác nhau

Trong Docker có ít nhất **ba bối cảnh mạng**:

```text
  Host / Docker CLI
          |
          v
  Docker daemon  --------> Image registry
          |
          +----> Docker build process ----> package repositories
          |
          +----> Running container  ------> API/services
```

**Một biến `HTTPS_PROXY` trong terminal host không tự giải quyết cả ba**. Docker daemon có thể chạy như service riêng; build và container có environment do Docker config/flags cung cấp.

### 13.1. Daemon proxy

Trên Docker Engine, daemon có thể có cấu hình proxy riêng cho việc truy cập image registries; có thể được đặt qua daemon configuration hoặc environment của service.

Ví dụ **chỉ minh họa cấu trúc**, không yêu cầu sửa `daemon.json`:

```json
{
  "proxies": {
    "http-proxy": "http://proxy.example.net:3128",
    "https-proxy": "http://proxy.example.net:3128",
    "no-proxy": "localhost,127.0.0.1,.internal.example.org"
  }
}
```

Theo Docker Docs, cấu hình proxy trực tiếp của daemon có thể **ưu tiên hơn** daemon environment. Riêng **Docker Desktop** có cơ chế cài proxy qua giao diện Desktop; không tự áp cấu hình `daemon.json` của Engine như một công thức hoạt động trên mọi Desktop.

### 13.2. Docker client config có thể cấp proxy cho build/container

Docker CLI có file cấu hình người dùng như `~/.docker/config.json`; vùng `proxies` theo Docker Docs có thể cung cấp biến proxy cho builds/containers được tạo:

```json
{
  "proxies": {
    "default": {
      "httpProxy": "http://proxy.example.net:3128",
      "httpsProxy": "http://proxy.example.net:3128",
      "noProxy": "localhost,127.0.0.1,.internal.example.org"
    }
  }
}
```

Đây là **một lớp config khác daemon**. Việc client trên host có proxy không chứng minh image pull của daemon hoặc network trong container đang theo cùng đường.

### 13.3. Build args, runtime environment và image layers

Docker có các cơ chế như:

```bash
# CHỈ MINH HỌA; build cần context và có tác dụng.
docker build \
    --build-arg HTTPS_PROXY='http://proxy.example.net:3128' \
    .

# CHỈ MINH HỌA; chạy container là thao tác thực.
docker run \
    --env HTTPS_PROXY='http://proxy.example.net:3128' \
    example-image:tag
```

Build args **khác** runtime `--env`. Với proxy build args được Docker hỗ trợ, Docker có cơ chế đặc biệt tránh lưu một số proxy arguments vào image history/cache trong điều kiện nhất định. Nhưng **không đưa secrets vào Dockerfile `ENV` hoặc vô tình in build args trong `RUN`/logs**; ứng dụng hoặc layer có thể làm lộ giá trị.

### 13.4. Container env có thể bị inspect

Theo Docker Docs, biến môi trường của container có thể xuất hiện trong container configuration qua API/inspection, và có nguy cơ tồn tại trong image nếu commit/ghi sai. Nếu proxy URL chứa credentials, coi đó là secret và dùng đường cấp quyền được tổ chức cho phép.

**Không dùng `docker inspect` hoặc xuất toàn bộ config rồi chia sẻ thô** khi đang chẩn đoán, vì nó có thể chứa nhiều biến nhạy cảm khác.

### 13.5. `NO_PROXY` trong container cần phản ánh tên mạng container

Một app trong container có thể truy cập `http://db:5432`, `http://service:8080` hoặc hostname DNS nội bộ. `localhost` trong container thường chỉ **chính container**, không phải host hoặc container khác.

Vì vậy, `NO_PROXY` của host có thể không phù hợp cho container. Xác định **đúng hostname/port của request thực tế**, không copy nguyên bypass list của laptop.

### 13.6. Kubernetes cũng có nhiều scope

Trong Kubernetes, proxy env có thể được cấp cho từng Pod/Container, trong khi image pull do node/container runtime phụ trách. Một biến đặt trong Deployment **không tự sửa proxy của container runtime trên node**.

Nếu gặp lỗi `ImagePullBackOff`, phân biệt đường đi **node→registry** với đường **container→API**. Mỗi trường hợp cần chủ sở hữu, policy và log đúng thành phần.

## 14. PowerShell: `Invoke-WebRequest` và native `curl.exe`

PowerShell có nhiều HTTP client khác nhau. Cùng một câu lệnh gõ trong PowerShell không bảo đảm dùng cùng proxy stack.

### 14.1. `Invoke-WebRequest` trong PowerShell 7+

Theo Microsoft Learn, PowerShell 7+ dùng cơ chế **`.NET HttpClient.DefaultProxy`** trong những đường web cmdlet phù hợp. Trên Windows, nó có thể lấy proxy từ **environment variables**, rồi sử dụng user proxy settings khi biến phù hợp không được đặt. Trên macOS có thể dùng system proxy settings; trên Linux, nếu không có proxy env phù hợp, default thường là direct.

Điều này giải thích vì sao PowerShell 7+ có thể hành xử **khác `curl`** khi cùng environment:

- .NET có thể nhận `HTTP_PROXY` viết hoa theo quy tắc riêng, trong khi curl trên hệ phân biệt hoa/thường có ngoại lệ HTTPoxy.
- .NET có quy tắc riêng để hiểu `NO_PROXY` và OS proxy settings.
- Web cmdlet có thể dùng `-Proxy` khi được hỗ trợ.
- Kết quả còn phụ thuộc runtime, authentication và TLS trust.

### 14.2. Windows PowerShell 5.1 không nhất thiết theo đường .NET hiện đại

Windows PowerShell 5.1 chạy trên **.NET Framework** và có thể lấy proxy từ cấu hình Internet/proxy settings của Windows qua các API cũ. Không lấy hành vi `HttpClient.DefaultProxy` của PowerShell 7 rồi tuyên bố chính xác cho mọi `Invoke-WebRequest` trên PS5.1.

Khi hai phiên khác nhau, so sánh:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
```

Các lệnh chỉ đọc runtime. Chúng không chứng minh proxy endpoint có thể kết nối.

### 14.3. Kiểm tra PowerShell gọi curl hay alias

Trong **Windows PowerShell 5.1**, tên `curl` có thể là alias của `Invoke-WebRequest`, không phải `curl.exe`. Trên PowerShell 7+ hoặc các môi trường khác, việc resolve có thể khác.

```powershell
Get-Command -Name curl -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source

Get-Command -Name curl.exe -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

Không kết luận “curl không đọc `https_proxy`” trước khi biết đang gọi **curl binary** hay **PowerShell web cmdlet**.

### 14.4. `-Proxy` của web cmdlet là option theo lời gọi

Mẫu cú pháp, **không tự chạy network**:

```powershell
# MINH HỌA: nếu chạy sẽ gửi request qua proxy chỉ định.
Invoke-WebRequest `
    -Uri 'https://packages.example.org/' `
    -Proxy 'http://proxy.example.net:3128'
```

`-Proxy` của web cmdlet khác `--proxy` của curl. Cách credential được cấp cần theo tài liệu của đúng phiên bản `Invoke-WebRequest`/`Invoke-RestMethod` và chính sách bảo mật; đừng hardcode password vào URI hoặc script.

### 14.5. `Invoke-RestMethod` và ứng dụng .NET khác nữa

`Invoke-RestMethod` cùng họ web cmdlet, nhưng một ứng dụng C# có thể tự tạo `HttpClientHandler`, `WebProxy`, `HttpClient` hay chọn `UseProxy = false`, thay đổi các quy tắc đọc môi trường. Không suy rằng **mọi ứng dụng .NET** đều đọc proxy giống PowerShell.

Tương tự, `git.exe`, `curl.exe`, `python.exe` là native processes khác: chúng có thể kế thừa environment, nhưng không tự dùng cấu hình của PowerShell web cmdlet.

## 15. Cấu hình proxy của hệ điều hành: PAC, browser và WinHTTP

Nhiều doanh nghiệp cấu hình proxy qua **Windows Settings**, Group Policy/MDM, PAC/WPAD hoặc cơ chế quản lý khác. Các tầng này **không đồng nhất** với `HTTPS_PROXY` trong environment.

### 15.1. Windows user proxy và PAC

Trên Windows, user có thể có cấu hình proxy thủ công, auto-detect hoặc **PAC (Proxy Auto-Configuration)**. PAC có thể quyết định theo hostname/URL rằng request đi `DIRECT` hay qua proxy thích hợp.

Nhưng:

- Không phải mọi CLI tool đều dùng PAC/Windows proxy settings.
- Một tool có `--proxy` hoặc biến environment có thể dùng cấu hình khác.
- PAC có thể được cập nhật bởi chính sách tổ chức.
- Một phần mềm có thể cache quyết định proxy trong phiên chạy.

Không tự tắt PAC/WPAD hoặc sửa policy toàn máy để làm một tool cài package hoạt động.

### 15.2. WinHTTP là một tầng riêng

Windows có WinHTTP proxy configuration thường liên quan một số dịch vụ/API. Một lệnh đọc quen thuộc trong Windows:

```powershell
# Chỉ đọc WinHTTP proxy, không thay cấu hình:
netsh winhttp show proxy
```

Kết quả **chỉ nói về WinHTTP settings**, không phải toàn bộ browser, `curl`, npm hay PowerShell 7+. Không suy rằng nếu lệnh hiển thị `Direct access` thì tất cả ứng dụng đều bỏ proxy.

**Không tự dùng** `netsh winhttp set proxy` hoặc `reset proxy`: đó là thay đổi có thể ảnh hưởng hệ thống/dịch vụ ngoài phạm vi một tool.

### 15.3. Proxy của browser có thể hoạt động nhưng CLI vẫn lỗi

Browser có thể dùng system proxy/PAC, cookie, integrated authentication hoặc certificate store riêng. Trong khi:

- Curl có thể chọn environment và trust store của bản build.
- Git dùng libcurl/config và credential helper.
- npm dùng fetch library/config.
- JVM có Java truststore và system properties.
- Docker daemon là một service có môi trường riêng.

Browser truy cập được một trang chỉ chứng minh **đường đi của browser** đã hoạt động. Chẩn đoán CLI phải đúng proxy stack của nó.

### 15.4. Linux desktop proxy và CLI có thể khác

Linux desktop environment có thể có cấu hình proxy GUI, trong khi shell đăng nhập qua SSH chỉ có environment do login/session tạo. Một daemon systemd có thể không kế thừa `~/.profile` hoặc proxy của desktop session.

Trên macOS, system proxy settings và environment shell cũng có thể khác. **Không tự đặt toàn bộ shell startup files** chỉ vì một app cần proxy.

### 15.5. Proxy env không phải `PATH`

`PATH` ảnh hưởng cách shell tìm executable. Các proxy vars ảnh hưởng **network behavior khi tool chọn đọc chúng**. Nếu lệnh `curl` trỏ đến một binary khác do `PATH`, thay `HTTPS_PROXY` có thể chẳng giải quyết được lỗi.

Lúc điều tra, ghi rõ **binary thực tế và version**, bên cạnh proxy config. Cùng tên lệnh chưa chắc cùng chương trình hoặc cùng code path.

## 16. Bảo mật proxy credentials và TLS

Đặt proxy cho một lời gọi HTTP có thể là yêu cầu hợp lệ của hệ thống, nhưng **cách lưu credentials, CA và bypass list** quyết định nhiều rủi ro thực tế.

### 16.1. Đừng nhúng password vào proxy URL

Một URL như:

```text
http://username:password@proxy.example.net:3128
```

không phải chỗ an toàn để lưu secret, dù giao thức/công cụ có hỗ trợ. Nó có thể lộ qua:

- Shell history hoặc process command line.
- Các lệnh `env`, `printenv`, PowerShell `Get-ChildItem Env:`.
- `npm config list`, Git config, `pip config debug` hoặc logging verbose.
- CI logs khi bật shell tracing (`set -x`) hay debug mode.
- Container metadata / image layers / build logs.
- Support ticket, crash report, profiler hoặc chương trình con nhận environment.

**Không in toàn bộ `env` hoặc `Get-ChildItem Env:`** khi gửi thông tin chẩn đoán, nhất là trên máy có proxy authentication.

### 16.2. Mã hóa đặc biệt trong URL không phải bảo mật

Nếu bắt buộc phải truyền tên đăng nhập có ký tự đặc biệt, các URL parsers có thể yêu cầu **percent-encoding** theo quy tắc URI. Nhưng `%40` thay `@` hoặc `%3A` thay `:` **không che giấu secret** và không phải encryption.

Ưu tiên cơ chế authentication từ credential store/OS hoặc proxy configuration được cấp quyền, hạn chế in hoặc truyền plaintext. Với script có mật khẩu thật, cần quy trình quản lý secrets và rotation.

### 16.3. Mỗi ứng dụng có cơ chế xác thực riêng

Proxy có thể yêu cầu Basic, NTLM, Negotiate/Kerberos hoặc cơ chế được tổ chức hỗ trợ. Một công cụ có thể nhận credentials từ Windows user token, công cụ khác cần proxy authentication option; một số cơ chế không được hỗ trợ ở mọi OS/build.

Không thể sửa `407 Proxy Authentication Required` chỉ bằng cách thay `https_proxy` thành `HTTPS_PROXY` trong mọi tình huống. Cần biết **proxy đang yêu cầu scheme nào** và client có hỗ trợ hay không.

### 16.4. Không tắt TLS verification để “fix proxy”

Những mẹo sau làm suy yếu xác minh kết nối và **không phải hướng xử lý mặc định**:

```text
curl --insecure
git config http.sslVerify false
NODE_TLS_REJECT_UNAUTHORIZED=0
npm config set strict-ssl false
requests.get(..., verify=False)
```

Không chạy các lệnh hoặc đặt biến trên chỉ để sửa certificate error. Cần xác định CA của origin, CA của proxy TLS inspection, certificate chain, hostname, thời gian hệ thống và trust store **của client cụ thể**.

### 16.5. `HTTPS_PROXY` không bảo đảm end-to-end trust

Một HTTPS target được truy cập qua HTTP proxy `CONNECT` có thể vẫn bảo vệ TLS tới origin nếu không bị can thiệp. Nhưng môi trường enterprise có thể thực hiện TLS interception theo chính sách, khiến client xác minh một chain có CA doanh nghiệp.

Không tự nhập CA tải từ nguồn không tin cậy hoặc chuyển certificate bundle không rõ nguồn sang hệ thống production. Quá trình cấp trust phải qua kênh tin cậy và người quản trị có thẩm quyền.

### 16.6. Proxy còn là vấn đề riêng tư

Proxy có thể ghi nhận hostname, URL và metadata request theo mô hình cấu hình. Một `NO_PROXY` sai có thể gửi hostname nội bộ ra proxy ngoài; một bypass quá rộng có thể bỏ qua kiểm soát egress.

Khi thiết kế `NO_PROXY`, chỉ khai báo những đích được cho phép truy cập trực tiếp, không dùng wildcard rộng cho “đỡ lỗi”. Quyền kỹ thuật kết nối được không đồng nghĩa được phép bỏ qua chính sách mạng.

### 16.7. Tính lặp lại và audit của CI

Một CI job đáng tin nên:

1. Được cấp proxy settings **trong phạm vi job/container** cần dùng.
2. Lấy credentials từ secret store được tổ chức quản lý.
3. Không đưa secrets vào file được commit, Docker `ENV`, build output hoặc debug logs.
4. Dùng CA bundle/truststore đúng chính sách và kiểm tra TLS.
5. Ghi nhận **đích, tool/version, proxy source, kết quả** mà không in secret.
6. Có cơ chế cleanup và rotation, không để lại proxy credentials trong workspace/artifacts.

## 17. Chẩn đoán lỗi kết nối: nhận diện tầng nào sai

Một triệu chứng “không tải được package” có thể bắt nguồn từ nhiều lớp:

```text
               Một tool thất bại khi tải dữ liệu
                              |
                     Nhận diện executable
                        và phiên bản
                              |
                  Xác định URL/protocol thật
                              |
               Đọc config riêng + env (redact)
                              |
                    Tool chọn proxy nào?
                              |
                +-------------+-------------+
                |                           |
             Đi thẳng                    Qua proxy
                |                           |
        DNS / firewall / TLS       DNS proxy / TCP / auth
                |                           |
                +-------------+-------------+
                              |
                Origin TLS / HTTP / app error
```

### 17.1. Bảng triệu chứng thường gặp

| Dấu hiệu | Lớp có thể liên quan | Kiểm tra phù hợp |
| --- | --- | --- |
| Không phân giải được **proxy hostname** | DNS của proxy | DNS/network tới proxy trong đúng process/network |
| Không phân giải được **origin hostname** | DNS origin hoặc route direct | Proxy đã được chọn chưa? Client hay proxy resolve origin? |
| TCP connection refused/timed out | Port, firewall, route hoặc proxy service | Endpoint/port và phạm vi network thực |
| HTTP `407 Proxy Authentication Required` | Proxy authentication | Scheme auth được yêu cầu và credentials hợp lệ |
| HTTP `401 Unauthorized` | Thường là authentication **của origin** | Phân biệt response của origin với proxy |
| HTTP `403 Forbidden` | Có thể origin hoặc proxy/policy | Response headers/logs từ đúng thành phần |
| `certificate verify failed` | TLS trust/chain/hostname | CA của client, origin, interception và clock |
| `curl` chạy được, Git không | Git config/HTTP transport/credentials | `http.proxy`, remote type, libcurl |
| `curl` chạy được, Java không | JVM proxy properties hoặc truststore | Maven/Gradle config và Java TLS chain |
| Browser được, terminal không | PAC/OS proxy khác env/CLI | So riêng từng proxy stack |
| Terminal được, CI không | User/launcher/container environment khác | Kiểm tra đúng runner và child |
| `docker pull` lỗi, container internet được | Daemon proxy khác container proxy | Daemon registry path và Docker Desktop/Engine config |
| Container lỗi, `docker pull` được | App/container network/config | Runtime env, DNS và `NO_PROXY` |
| Tool chỉ lỗi với host nội bộ | `NO_PROXY` hoặc split-horizon DNS | Host thực, bypass list, client matching |
| Tool chỉ lỗi với HTTPS | CONNECT, proxy auth hoặc TLS trust | Proxy scheme/port, certificate chain |
| Log có nội dung không đúng hostname | File config/CLI flag override env | Kiểm tra nguồn config và scope |
| Đổi env mà tool không đổi | Process đã chạy và cache proxy client | Restart đúng process theo quy trình |

### 17.2. Mã thoát curl chỉ gợi ý tầng lỗi

Một số `curl` exit codes thường gặp:

| Code | Gợi ý điển hình |
| --- | --- |
| `5` | Không phân giải được proxy |
| `6` | Không phân giải được host |
| `7` | Kết nối tới server/proxy thất bại |
| `22` | HTTP response bị xem là failure khi dùng tùy chọn phù hợp như `--fail` |
| `28` | Hết thời gian chờ |
| `35` | Lỗi thiết lập SSL/TLS connection |
| `60` | Xác minh certificate không thành công |

Đây là **gợi ý chẩn đoán**, không phải bằng chứng tuyệt đối rằng root cause nằm ở proxy. `curl --fail` và cờ khác làm thay đổi cách HTTP status thành exit code; luôn đọc thông báo lỗi, version và endpoint.

### 17.3. Quy trình điều tra theo thứ tự

1. **Xác nhận lệnh thật:** `curl.exe` hay PowerShell alias? `git.exe` dùng HTTPS hay SSH? npm/pip gọi child nào?
2. **Xác nhận nơi chạy:** laptop, container, Docker daemon, CI runner, service hay WSL?
3. **Liệt kê tên nguồn proxy được cấu hình:** variables có tồn tại không, config file/tool có key proxy không? Không in credentials.
4. **Xác định quy tắc ưu tiên của đúng phiên bản:** CLI flags, config, env, OS settings, PAC, default.
5. **Phân biệt direct/proxy:** host nào được `NO_PROXY` match, request có đi tới proxy thực không?
6. **Kiểm tra kết nối được phép:** DNS và TCP tới đúng hop; không chạy test tới endpoint trái chính sách.
7. **Kiểm tra authentication/TLS:** `407` khác `401`; CA trust khác proxy selection.
8. **Sửa đúng một lớp**, ghi nhận snapshot/approval rồi thử lại.
9. **Xác minh consumer thực**, mã thoát, và tránh lưu log có secret.

### 17.4. Vì sao timeout không chứng minh biến proxy sai?

Timeout có thể do DNS, firewall, proxy quá tải, origin không phản hồi hoặc cấu hình TLS/trust. Chỉ đổi `NO_PROXY` rồi thấy tình trạng khác không đủ để chứng minh đúng đường egress; cần kết hợp **kết nối từng hop, request path và logs redacted**.

## 18. Bài thực hành: quan sát proxy mà không làm lộ giá trị

Mục tiêu của bài thực hành là nhận diện **những tên biến proxy đã được đặt** và **đúng tool đang được gọi**. Không có bước nào dưới đây yêu cầu request Internet, thay environment hoặc ghi file.

### 18.1. Bash: liệt kê tên biến đang được đặt

```bash
for name in \
    http_proxy https_proxy all_proxy no_proxy \
    HTTP_PROXY HTTPS_PROXY ALL_PROXY NO_PROXY
do
    if printenv "$name" >/dev/null 2>&1; then
        printf 'defined: %s\n' "$name"
    fi
done
```

Đầu ra chỉ chứa **tên biến**; không in URL hay credentials. Trên hệ phân biệt hoa/thường có thể thấy cả hai tên khác kiểu chữ. Kết quả không phản ánh config riêng của Git/npm/Java, và một biến **có tồn tại** vẫn có thể rỗng hoặc không được tool sử dụng.

### 18.2. PowerShell: chỉ in tên proxy variables

```powershell
Get-ChildItem Env: |
    Where-Object {
        $_.Name -match '^(?i)(http_proxy|https_proxy|all_proxy|no_proxy)$'
    } |
    Select-Object -ExpandProperty Name
```

Lệnh không in `.Value`. Dù vậy, tên biến có thể được tổ chức xem là thông tin nội bộ; không tự đính kèm toàn bộ environment vào bản ghi sự cố.

### 18.3. PowerShell: kiểm tra command resolution

```powershell
foreach ($name in @('curl', 'curl.exe', 'git', 'npm', 'python')) {
    Get-Command -Name $name -All -ErrorAction SilentlyContinue |
        Select-Object CommandType, Name, Source
}
```

Kết quả cho biết **lệnh nào PowerShell có thể tìm thấy**, không gọi các chương trình đó. Trên máy không cài một tool, việc không có kết quả là bình thường. Một alias/function có thể che native executable cùng tên.

### 18.4. Bash: không nhầm shell expansion với nội dung proxy

Trong Bash, có thể kiểm tra giá trị một URL **giả lập** ở biến local mà không kết nối:

```bash
demo_proxy='http://proxy.example.net:3128'
printf 'Length of demonstration URL: %s\n' "${#demo_proxy}"
```

Ví dụ không in secret và không thay global environment. Nhưng với **proxy URL thực có credentials**, độ dài, hostname hay token fragment cũng có thể nhạy cảm; không xây công cụ logging tiết lộ metadata hơn mức cần thiết.

### 18.5. Kiểm tra hợp đồng network trước khi thử thật

Trước bất kỳ kiểm thử có network, hãy xác định:

| Trường | Điều cần ghi (không ghi secret) |
| --- | --- |
| Công cụ | Tên binary và phiên bản chính xác |
| Đích | Host/protocol/port được phép kiểm tra |
| Nguồn proxy | Environment, CLI flag, config file, PAC hay daemon |
| Bypass | Quy tắc `NO_PROXY`/`nonProxyHosts` cụ thể của tool |
| Identity | User, service, container hoặc CI runner |
| Trust | CA/truststore đã được quản trị phê duyệt |
| Kỳ vọng | Đi proxy hay direct, HTTP status/mã thoát phù hợp |
| Bảo mật | Log sẽ được redacted ở đâu, cleanup/rollback thế nào |

### 18.6. Ví dụ lựa chọn theo tình huống

| Tình huống | Bối cảnh cần cấu hình | Không nên tự chọn |
| --- | --- | --- |
| `curl` cần proxy cho một URL | `--proxy` trong một lệnh được phép | Biến Machine persistent |
| `git fetch` HTTPS trong một repo | Git `http.proxy`/URL-specific hoặc env theo scope thích hợp | Proxy SSH khi remote dùng HTTPS |
| `git clone` SSH | SSH transport/network policy | Giả định `HTTPS_PROXY` là đủ |
| npm registry dùng được nhưng postinstall lỗi | Child tool thực sự chạy, process env | Chỉ sửa `.npmrc` rồi kết luận xong |
| `pip` dùng internal index | pip index/config và HTTP proxy | Tự đổi index ra công khai |
| Gradle không tải dependency | JVM properties và truststore | Copy nguyên `NO_PROXY` dấu phẩy sang `nonProxyHosts` |
| `docker pull` thất bại | Docker daemon/registry network | Chỉ đặt proxy trong container |
| Container gọi API nội bộ lỗi | Container app env/DNS/NO_PROXY | Chỉ sửa daemon proxy |
| `Invoke-WebRequest` khác `curl.exe` | .NET/Windows proxy stack và curl config | Coi `curl` luôn là native binary |
| Browser được, CLI không | Proxy/PAC và credentials của từng client | Tắt TLS verification |

### 18.7. Tiêu chí hoàn thành một lần chẩn đoán

Một lỗi proxy được xem là **đã giải thích được** khi bạn biết:

1. **Process nào** thực sự tạo network request.
2. **Tầng nào** quyết định proxy và vì sao.
3. Traffic đi **đúng hop** và đúng chính sách (proxy/direct).
4. Lỗi hiện tại thuộc DNS, kết nối, authentication, certificate hay ứng dụng.
5. Cấu hình được sửa ở **scope nhỏ nhất** và có thể tái hiện bằng runbook/test.
6. Không lộ credentials, không bỏ qua bảo vệ TLS và có khả năng hoàn nguyên.

## 19. Bài tập thực hành có lời giải

### Bài 1 — `HTTPS_PROXY` đang mô tả URL nào?

Cho:

```text
HTTPS_PROXY=http://proxy.example.net:3128
```

**Câu hỏi:** Giá trị này có sai vì URL proxy bắt đầu bằng `http://` không?

**Đáp án:** Không. `HTTPS_PROXY` thường được dùng cho request **có URL đích HTTPS**; một HTTP proxy có thể hỗ trợ HTTPS destinations qua `CONNECT`. Proxy URL scheme mô tả cách client nối với proxy, không nhất thiết trùng scheme của origin.

### Bài 2 — Vì sao `curl` bỏ qua `HTTP_PROXY` trên Linux?

**Đáp án:** Curl cố ý không dùng biến `HTTP_PROXY` viết hoa khi lấy proxy cho HTTP target trên hệ phân biệt hoa/thường để tránh rủi ro HTTPoxy qua CGI headers. Dùng cấu hình curl được hỗ trợ như `http_proxy` viết thường khi nhiệm vụ hợp lệ; không suy mọi client khác cũng có ngoại lệ này.

### Bài 3 — `http_proxy` và `https_proxy` có cùng giá trị được không?

**Đáp án:** Có, khi cùng một proxy endpoint hỗ trợ các request HTTP và HTTPS theo cơ chế cần thiết. Nhưng không tự kết luận chỉ cần một server proxy là mọi giao thức đều được mạng cho phép.

### Bài 4 — Nếu đặt `ALL_PROXY`, các biến riêng có còn ý nghĩa?

**Đáp án:** Có. Trong curl, biến proxy **theo giao thức** thường ưu tiên hơn fallback `ALL_PROXY`. Một thư viện khác có thể không hỗ trợ `ALL_PROXY`; cần đọc contract của tool đích.

### Bài 5 — `NO_PROXY=localhost` có bỏ qua `127.0.0.1` không?

**Đáp án:** Không nên giả định. Một số clients match **hostname literal trong URL**, không tự suy hai giá trị là đồng nhất. Nếu cần cả loopback hostname, IPv4 và IPv6, kiểm thử `localhost`, `127.0.0.1`, `::1` theo parser của công cụ thật.

### Bài 6 — `NO_PROXY=192.0.2.0/24` có portable không?

**Đáp án:** Không. Curl hỗ trợ CIDR từ phiên bản **7.86.0**, nhưng nhiều parser `NO_PROXY` khác không nhận CIDR. Với tool khác, cần xem tài liệu và test, không copy CIDR vào mọi environment.

### Bài 7 — Vì sao `NO_PROXY=*` nguy hiểm?

**Đáp án:** Với curl nó yêu cầu bỏ proxy cho mọi host. Trong mạng bắt buộc egress proxy, cấu hình này có thể khiến request đi thẳng, thất bại hoặc vượt kiểm soát. Không dùng như “quick fix” hay tự thêm vào environment toàn máy.

### Bài 8 — Chỉ đặt proxy cho một lời gọi Bash

**Đáp án:**

```bash
https_proxy='http://proxy.example.net:3128' \
    curl --version
```

Lệnh minh họa truyền biến tới process curl, không ghi profile. Vì `curl --version` không cần network, nó chỉ kiểm tra cú pháp/khả năng gọi binary, **không xác nhận proxy kết nối tốt**.

### Bài 9 — Git HTTPS bị lỗi dù curl được

**Đáp án:** Xem `git` đang dùng transport HTTPS hay SSH, các key `http.proxy` hoặc URL-specific proxy config, origin của cấu hình Git và credentials. `http.proxy` có thể override biến môi trường; không sửa proxy toàn máy chỉ vì một repository.

### Bài 10 — Git remote SSH có dùng `HTTPS_PROXY`?

**Đáp án:** Không có bảo đảm. SSH có transport và cấu hình riêng, ví dụ ProxyCommand/ProxyJump khi được cho phép. `https_proxy` thường áp cho HTTP(S) clients, không tự điều khiển `ssh` của Git.

### Bài 11 — npm truy cập registry được nhưng `postinstall` lỗi

**Đáp án:** Lifecycle script có thể gọi **native tool/HTTP library khác** với cấu hình npm. Xác định đúng child process và destination, kiểm tra env được kế thừa, proxy riêng của tool đó và proxy auth/TLS. Không suy npm registry thành công thì mọi chương trình con đều dùng cùng đường.

### Bài 12 — `pip` dùng internal index có phải là proxy không?

**Đáp án:** Không. Internal index là **nguồn package**. Proxy là server trung gian chuyển request. `pip` có thể phải dùng cả hai. Đừng chuyển index ra PyPI công khai như workaround nếu tổ chức yêu cầu package mirror.

### Bài 13 — Maven nhận `nonProxyHosts` theo dấu phẩy?

**Đáp án:** Maven/JVM dùng cú pháp danh sách thường phân tách bằng **`|`** với wildcard theo quy tắc Java, ví dụ `localhost|*.internal.example.org`, không phải cùng grammar với `NO_PROXY` dạng dấu phẩy của nhiều CLI.

### Bài 14 — `docker pull` lỗi, nhưng `curl` trên host được

**Đáp án:** Docker daemon có môi trường/cấu hình proxy **riêng**, có thể là service khác user. Kiểm tra daemon registry network và nguồn config Docker Engine/Desktop; không suy biến của terminal host được daemon kế thừa.

### Bài 15 — Container không truy cập `http://service:8080`

**Đáp án:** Kiểm tra hostname `service` được DNS trong container phân giải ra sao, `NO_PROXY` **bên trong container** có bypass đúng hay không, proxy/egress policy và port. `localhost` của container không phải service khác.

### Bài 16 — `curl` trên PowerShell 5.1 là gì?

**Đáp án:** Nó **có thể** là alias `Invoke-WebRequest`. Kiểm tra:

```powershell
Get-Command -Name curl -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

Không dùng đặc điểm của `curl.exe` để suy hành vi `Invoke-WebRequest`.

### Bài 17 — Browser dùng proxy được, PowerShell 7 cũng sẽ dùng?

**Đáp án:** Có thể, nhưng không bảo đảm. Browser có thể dựa vào PAC hoặc tích hợp hệ điều hành, còn PowerShell 7+ web cmdlets có cơ chế dựa vào `.NET HttpClient.DefaultProxy` và các environment variables/fallback theo OS. Kiểm tra tool và phiên thực tế, không suy từ browser.

### Bài 18 — Lỗi `407` khác lỗi TLS certificate ra sao?

**Đáp án:** `407 Proxy Authentication Required` cho biết proxy yêu cầu xác thực; certificate verification failure liên quan trust/chain/hostname của một kết nối TLS. Cần xét proxy scheme, authentication, origin/interception và truststore. **Không dùng `--insecure` để chữa lỗi xác thực proxy.**

### Bài 19 — Có nên đưa password proxy vào `Dockerfile ENV`?

**Đáp án:** Không nên. Environment trong image/container hoặc build logs có thể lộ qua image layers, metadata và inspection. Dùng cơ chế cấp secrets/proxy phù hợp của hạ tầng, giữ scope hẹp, không commit secrets vào Dockerfile.

### Bài 20 — Lập kế hoạch sửa một lỗi CI sau khi cài proxy

**Tình huống:** Laptop tải package được, CI container không tải được Maven dependency, `curl` trong runner có thể truy cập vài URL nhưng build báo certificate error.

**Đáp án đề xuất:**

1. Xác định chính xác job, image, **JDK/Maven version**, user và dependency host.
2. Đọc tên proxy env và cấu hình Maven/JVM hiện diện **không in credentials**.
3. Xác định liệu Maven dùng `<proxies>` trong `settings.xml`, JVM properties hay một repository transport/plugin riêng.
4. Kiểm tra `nonProxyHosts` dạng Java và xem host đích phải đi proxy hay direct.
5. Phân biệt lỗi TCP, HTTP `407` và **Java TLS truststore/certificate chain**; việc curl thành công chưa chứng minh Java tin cùng CA.
6. Yêu cầu CA/truststore và proxy authentication theo nguồn được tổ chức chấp thuận; **không tắt TLS verification**.
7. Đặt cấu hình tối thiểu trong phạm vi job/runner, bảo vệ secrets và tránh log thô.
8. Kiểm thử lại trên chính runner, so mã lỗi/artifact, rồi ghi runbook và rollback.

## 20. Ghi nhớ

- **Proxy environment chỉ là một nguồn cấu hình.** Shell, tool config, CLI flags, OS proxy/PAC, daemon và HTTP library có thể có quy tắc ưu tiên riêng.
- **`http_proxy`/`https_proxy` xác định proxy cho URL đích**, không bắt buộc scheme của proxy giống scheme đích. HTTPS qua HTTP proxy thường dùng `CONNECT`.
- **`curl` đặc biệt không chấp nhận uppercase `HTTP_PROXY` cho HTTP target trên hệ phân biệt hoa/thường** để tránh HTTPoxy; không coi biến uppercase/lowercase portable giữa mọi tool.
- **`NO_PROXY` không có grammar thống nhất** cho suffix, wildcard, port, CIDR, IPv6 hay IP resolution. Kiểm chứng trong client thực tế; `NO_PROXY=*` có thể khiến curl bỏ proxy cho mọi host.
- **Chỉ đặt proxy trong scope cần thiết:** một lệnh, một process, một project, một runner. Biến môi trường được child kế thừa nhưng không tự cập nhật mọi process đã chạy.
- **Git HTTP có `http.proxy`; npm có `.npmrc`; pip/Requests có config riêng; Maven/Gradle dùng JVM properties/settings; APT có `Acquire::*`; Docker có daemon/client/build/container config.** Không sao chép một cấu hình cho mọi chương trình.
- **PowerShell 5.1 và 7+ có HTTP stacks khác nhau; `curl` có thể là alias trong PS5.1.** WinHTTP, browser PAC và `.NET HttpClient.DefaultProxy` không phải một setting duy nhất.
- **Proxy auth khác TLS trust.** HTTP `407` không phải bằng chứng certificate lỗi; certificate lỗi không nên giải quyết bằng tắt TLS verification.
- **Proxy URLs có thể chứa credentials hoặc hostname nội bộ.** Không in `env`, npm/Git config, Docker inspect, debug log thô lên hệ thống chia sẻ; không hardcode mật khẩu vào source.
- **Chẩn đoán theo đường request thật:** xác định binary, identity, môi trường, nguồn config, proxy/direct, DNS/TCP/auth/TLS, rồi xác minh với consumer và network policy thật.

## Tài liệu tham khảo

Các nguồn sau có hướng dẫn kỹ thuật theo từng tool; khi áp dụng cần kiểm tra **phiên bản thực tế** và chính sách tổ chức:

- [curl — environment variables và proxy](https://curl.se/docs/manpage.html): `http_proxy`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, ngoại lệ uppercase.
- [Git — git-config](https://git-scm.com/docs/git-config): `http.proxy`, URL-specific HTTP config và các nguồn config.
- [GNU Wget Manual — Proxies](https://www.gnu.org/software/wget/manual/html_node/Proxies.html): `http_proxy`, `https_proxy`, `no_proxy` và `.wgetrc`.
- [npm Docs — Config](https://docs.npmjs.com/cli/using-npm/config/): `proxy`, `https-proxy`, `.npmrc` và environment.
- [pip Documentation — pip command options](https://pip.pypa.io/en/stable/cli/pip/): `--proxy`, `PIP_PROXY`, config và các option.
- [Requests — Advanced Usage: Proxies](https://docs.python-requests.org/en/latest/user/advanced/): environment, per-request proxies và `trust_env`.
- [APT transport HTTP](https://manpages.debian.org/unstable/apt/apt-transport-http.1.en.html): `Acquire::http::Proxy`, per-host proxy và `DIRECT`.
- [Maven — Configuring a Proxy](https://maven.apache.org/guides/mini/guide-proxies.html): `settings.xml` và `nonProxyHosts`.
- [Gradle — Networking with Gradle](https://docs.gradle.org/current/userguide/networking.html): JVM system properties và `nonProxyHosts`.
- [Docker — Daemon proxy configuration](https://docs.docker.com/engine/daemon/proxy/): daemon proxy và sự khác biệt Docker Desktop.
- [Docker — Use a proxy server with Docker CLI](https://docs.docker.com/engine/cli/proxy/): client config, build args, containers và rủi ro secrets.
- [Microsoft Learn — Invoke-WebRequest](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/invoke-webrequest): hành vi proxy theo PowerShell/OS và tham số `-Proxy`.

**Kết luận:** Cấu hình proxy đúng không phải “đặt một biến cho toàn máy”, mà là **cung cấp đúng settings cho đúng HTTP client, đúng process và đúng network policy**, đồng thời giữ xác minh TLS và bảo vệ credentials.
