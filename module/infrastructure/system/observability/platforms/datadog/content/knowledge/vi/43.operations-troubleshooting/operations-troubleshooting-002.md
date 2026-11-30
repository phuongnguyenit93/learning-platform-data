# Điều tra sai API key, sai site, DNS, proxy và chứng chỉ

Khi metrics, logs hoặc traces ngừng xuất hiện trong Datadog, lỗi có thể nằm trước bước xác thực: tiến trình không phân giải được tên, không kết nối được proxy hoặc không tin chuỗi chứng chỉ TLS. Nếu đổi API key trong lúc DNS vẫn lỗi, đường dữ liệu sẽ không được khôi phục và bằng chứng ban đầu còn khó đối chiếu hơn.

Cách điều tra hiệu quả là xác định **thành phần đang gửi, đích thực tế, đường kết nối và lớp đầu tiên thất bại**. Mỗi phép thử phải trả lời một câu hỏi hẹp. Sau khi sửa, cần chứng minh không chỉ HTTP hoạt động mà telemetry mới đã xuất hiện trong đúng site, organization và phạm vi truy vấn.

Bài học tập trung vào Datadog Agent và các request HTTP tới Datadog. Với Browser/Mobile SDK, Collector hoặc thành phần gửi dữ liệu riêng, dùng cùng phương pháp phân lớp nhưng kiểm tra đúng cấu hình, loại credential và trust store của thành phần đó. Các ví dụ dùng EU1; thay đích theo site của organization đang điều tra.

## 1. Xác định thành phần và phạm vi lỗi

Trước khi chạy lệnh, ghi rõ dữ liệu đang thiếu và nơi có lỗi:

| Câu hỏi | Ví dụ thông tin cần thu thập |
| --- | --- |
| Thiếu tín hiệu nào? | Metrics toàn host, chỉ logs, chỉ traces hoặc một integration |
| Thành phần gửi là gì? | Core Agent, Trace Agent, Logs Agent, SDK hoặc một forwarder riêng |
| Chạy ở đâu? | Windows service, Linux service, container, pod hoặc thiết bị người dùng |
| Đích thực tế là gì? | Hostname, port, site, đường đi qua proxy nếu có |
| Lỗi bắt đầu khi nào? | Mốc thời gian và múi giờ, lần gửi thành công gần nhất |
| Thay đổi gần đây? | Secret rotation, rollout, DNS, proxy, CA bundle, site hoặc egress policy |
| Phạm vi bị ảnh hưởng? | Một pod, một node, một cluster hay nhiều nguồn độc lập |

Nếu metrics vẫn đến nhưng logs ngừng, tập trung vào đường gửi logs trước. Không giả định mọi sản phẩm dùng cùng hostname, giao thức hoặc cấu hình proxy.

Datadog hướng dẫn kiểm tra API key, site, kết nối qua proxy và trạng thái Agent; sau đó dùng status và Agent logs để lấy thêm thông tin. [Tài liệu Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/).

### 1.1. Thu thập trạng thái trước khi thay đổi

Trên Linux có Agent cài trên host:

```shell
sudo datadog-agent status
sudo datadog-agent version
sudo datadog-agent diagnose --help
```

Trên Windows, với đường cài đặt mặc định, chạy PowerShell bằng quyền phù hợp:

```powershell
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" status
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" version
& "$env:ProgramFiles\Datadog\Datadog Agent\bin\agent.exe" diagnose --help
```

`status` cung cấp trạng thái Agent và integrations; `diagnose` thực hiện chẩn đoán kết nối. Xem `--help` của phiên bản đang cài trước khi chọn tùy chọn. [Tài liệu Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/), [hướng dẫn Agent trên Windows](https://docs.datadoghq.com/agent/supported_platforms/windows/).

Trong container hoặc Kubernetes, chạy lệnh tương ứng trên đúng container Agent. Ví dụ, thay tên pod/container thực tế:

```shell
kubectl exec <POD_NAME> -c <AGENT_CONTAINER> -- agent status
docker exec <CONTAINER_NAME> agent status
```

Chọn đúng nền tảng để dùng; không cần chạy toàn bộ nhóm lệnh trong bài. Giữ lại endpoint, thời điểm lỗi và trạng thái gửi. Một service đang chạy chỉ chứng minh tiến trình tồn tại, chưa chứng minh payload được Datadog nhận.

### 1.2. Không đưa bí mật vào hồ sơ điều tra

Ghi tên hoặc ID nguồn secret, organization liên quan và phiên bản triển khai; không chép giá trị API key, token hay mật khẩu proxy. Output cấu hình hoặc môi trường có thể chứa dữ liệu nhạy cảm, vì vậy chỉ trích phần cần thiết và che giá trị trước khi chia sẻ.

Tránh xuất toàn bộ biến môi trường chỉ để tìm một cấu hình. Một lệnh kiểm tra sự hiện diện không cần in giá trị, ví dụ trong PowerShell:

```powershell
Test-Path Env:DD_API_KEY
Test-Path Env:DD_SITE
Test-Path Env:DD_PROXY_HTTPS
```

Kết quả chỉ phản ánh môi trường của tiến trình PowerShell hiện tại. Nó không chứng minh Windows service hoặc container Agent nhận cùng các biến đó.

## 2. Đọc lỗi theo lớp kết nối

Với kết nối trực tiếp, client cần phân giải tên đích, kết nối transport, hoàn tất TLS rồi mới nhận phản hồi HTTP. Khi dùng proxy, có thêm đường tới proxy và bước proxy mở kết nối tới đích.

```mermaid
flowchart TD
    A[Tiến trình gửi dữ liệu] --> B{Đường đi thực tế}
    B -->|Trực tiếp| C[Phân giải hostname đích]
    C --> D[Kết nối tới đích]
    B -->|HTTP proxy| E[Phân giải và kết nối proxy]
    E --> F[Proxy cho phép CONNECT tới đích HTTPS]
    D --> G[Kiểm tra TLS và hostname]
    F --> G
    G --> H[Nhận phản hồi HTTP từ dịch vụ đích]
    H --> I[Xác thực credential và chấp nhận payload]
    I --> J[Telemetry xuất hiện trong đúng phạm vi]
```

Sơ đồ là mô hình chẩn đoán. Đường dùng HTTPS proxy còn có thể có TLS tới proxy riêng trước TLS tới đích; một proxy có TLS inspection cũng làm thay đổi chứng chỉ mà client nhìn thấy.

| Dấu hiệu | Lớp cần điều tra đầu tiên | Điều chưa thể kết luận |
| --- | --- | --- |
| Không tìm được hostname, NXDOMAIN | DNS hoặc sai tên đích | API key đúng hay sai |
| DNS timeout hoặc SERVFAIL | Resolver và đường tới DNS | Datadog đã từ chối request |
| Connection refused | Kết nối tới đúng host/port | TLS hoặc credential có hợp lệ |
| Timeout | Xác định đang chờ DNS, connect, proxy hay response | Một nguyên nhân duy nhất chỉ từ chữ timeout |
| Unknown authority, unable to get issuer | Trust chain TLS | API key đã được kiểm tra |
| Hostname mismatch | URL, SNI và tên trong chứng chỉ | Cần thay API key |
| HTTP 407 | Xác thực hoặc policy của proxy | Datadog không chấp nhận API key |
| HTTP 403 | Xác định bên trả lời và endpoint | Mọi trường hợp đều là sai API key |
| HTTP 429 hoặc 5xx | Giới hạn/request hoặc dịch vụ/đường trung gian | Credential chắc chắn sai |

Các dòng là hướng khoanh vùng, không phải phép ánh xạ tuyệt đối từ một thông báo sang một nguyên nhân. Giữ nguyên lỗi và endpoint cụ thể để tránh sửa nhầm lớp.

## 3. Xác nhận site, organization và endpoint

Datadog sites độc lập với nhau. Bảng site công bố cả URL ứng dụng web và site parameter; chúng không phải cùng một loại giá trị. [Tài liệu Datadog Sites](https://docs.datadoghq.com/getting_started/site/).

Ví dụ EU1:

| Loại giá trị | Ví dụ |
| --- | --- |
| Ứng dụng web | `https://app.datadoghq.eu` |
| Site parameter của Agent | `datadoghq.eu` |
| API host dùng trong ví dụ validate | `api.datadoghq.eu` |

API validate có endpoint theo site trong [API Reference: Validate API key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/). Không lấy địa chỉ web có tiền tố `app` để thay vào mọi API/intake URL.

Agent dùng `site` trong cấu hình chính hoặc `DD_SITE` để chọn site; nếu organization nằm ngoài site mặc định, cần cấu hình phù hợp. [Tài liệu Agent Site Issues](https://docs.datadoghq.com/agent/troubleshooting/site/).

Ví dụ đoạn cấu hình cho EU1:

```yaml
site: datadoghq.eu
```

Hoặc giá trị biến môi trường tương ứng:

```text
DD_SITE=datadoghq.eu
```

Kiểm tra cấu hình có hiệu lực của tiến trình gửi, không chỉ file vừa sửa. Trong triển khai qua chart/operator hoặc biến môi trường, một giá trị còn sót có thể khiến endpoint thực tế khác điều người trực đang đọc trong YAML.

### 3.1. Kiểm tra override và đường gửi riêng

Ngoài site, một triển khai có thể có endpoint override, gateway hoặc additional destination đã cấu hình trước đó. Hãy ghi lại đích Agent đang gọi trong status/logs rồi so với đích dự kiến.

Trang Network Traffic liệt kê destinations theo dịch vụ và site. Traffic của Agent khởi tạo từ Agent tới Datadog. [Tài liệu Agent Network Traffic](https://docs.datadoghq.com/agent/configuration/network/).

Nếu API validation đi tới đúng EU1 nhưng Logs Agent còn gọi đích khác, kết quả validation không kiểm chứng đường logs đó. Tương tự, endpoint của metrics hoạt động chưa chứng minh tracing hoặc profiling có egress đầy đủ.

### 3.2. Nhận diện sai organization dù key được chấp nhận

Một key hợp lệ của organization khác trên cùng site có thể không tạo lỗi “invalid key”. Tuy nhiên, người trực không tìm thấy dữ liệu trong org mong đợi.

Đối chiếu organization gắn với nguồn secret, quy trình cấp phát và nơi đang mở query. Chỉ kết quả `valid: true` không cho biết dữ liệu đã thuộc đúng organization theo thiết kế của mình. Phải có bước xác minh telemetry trong org đích sau cùng.

## 4. Kiểm tra loại credential và nguồn cấp phát

API keys thuộc organization và được Agent dùng để gửi dữ liệu. Application keys phục vụ thao tác API trong ngữ cảnh tương ứng; Browser/Mobile SDK dùng client tokens để gửi dữ liệu phía người dùng. [Tài liệu API and Application Keys](https://docs.datadoghq.com/account_management/api-app-keys/).

Đừng đưa application key hoặc client token vào trường `api_key` của Agent rồi chẩn đoán đây là lỗi mạng. Nếu thành phần đang dùng cơ chế xác thực khác, kiểm tra theo tài liệu của chính thành phần đó.

### 4.1. Những lỗi cấp phát thường cần loại trừ

- Secret đang trỏ tới key của org/site khác.
- Key đã bị revoke hoặc secret chưa cập nhật sau rotation.
- Giá trị rỗng, thiếu phần nội dung, chứa dấu nháy hoặc xuống dòng do quá trình tạo secret.
- Dùng tên/ID của key thay cho giá trị key.
- Tiến trình chưa nạp lại cấu hình hoặc pod mới vẫn dùng secret reference cũ.
- Hai nguồn cấu hình cùng tồn tại khiến Agent nhận giá trị khác dự kiến.

Không dựa riêng vào độ dài chuỗi để xác nhận key hợp lệ. Dùng nguồn quản lý credential và phép validate đúng site sau khi DNS/TLS hoạt động.

Datadog lưu ý thay đổi API/application keys có độ trễ lan truyền ngắn; một key mới có thể chưa dùng được ngay lập tức. [Tài liệu Key Propagation](https://docs.datadoghq.com/account_management/api-app-keys/#key-propagation-delay-and-eventual-consistency). Nếu vừa tạo key, ghi thời điểm và thử lại có giới hạn theo hướng dẫn; không tạo liên tiếp nhiều keys chỉ vì một lỗi tức thời chưa được phân loại.

### 4.2. Sửa nguồn cấu hình thực sự được triển khai

Nếu key đúng trong secret manager nhưng Agent vẫn dùng bản cũ, sửa việc phân phối hoặc nạp cấu hình. Tạo key mới sẽ không chữa được đường cấp phát bị sai.

Sau cập nhật, nạp lại hoặc rollout đúng thành phần theo phương thức triển khai. Giữ thay đổi nhỏ để có thể so sánh trước/sau. Không thay đồng thời key, site, proxy và TLS settings khi chưa có bằng chứng chỉ ra cần làm như vậy.

## 5. Điều tra DNS và kết nối tới đúng hop

Chạy phép thử từ môi trường gửi dữ liệu hoặc môi trường chẩn đoán có cùng đường mạng. Thành công từ laptop chưa chứng minh pod hoặc Windows service có cùng DNS, proxy và egress.

### 5.1. Kiểm tra phân giải hostname

Trên Windows:

```powershell
Resolve-DnsName -Name api.datadoghq.eu
```

`Resolve-DnsName` thực hiện truy vấn phân giải tên và có thể chỉ định resolver khi cần so sánh. [Tài liệu Resolve-DnsName](https://learn.microsoft.com/en-us/powershell/module/dnsclient/resolve-dnsname).

Trên Linux có các công cụ tương ứng, ví dụ:

```shell
getent ahosts api.datadoghq.eu
```

`getent` đi theo cơ chế phân giải của hệ thống; khi cần xem phản hồi DNS cụ thể, dùng công cụ DNS sẵn có như `nslookup` hoặc `dig`. Giữ hostname thực tế từ lỗi thay vì chỉ thử một domain Datadog bất kỳ.

Nếu dùng proxy, kiểm tra cả hostname của proxy. Với HTTP CONNECT, việc phân giải đích có thể diễn ra ở phía proxy; kết quả phân giải đích từ client không mô tả trọn vẹn đường này.

### 5.2. Diễn giải kết quả trước khi sửa

| Kết quả | Việc cần kiểm tra tiếp |
| --- | --- |
| NXDOMAIN | Hostname có sai, thiếu phần site hoặc bị chính sách DNS trả lời khác không? |
| SERVFAIL | Resolver có gặp lỗi upstream, xác thực hoặc cấu hình không? |
| Timeout | Có đi được tới resolver đang cấu hình không; lỗi ở host hay chỉ ở pod? |
| Có A/AAAA nhưng connect lỗi | Kiểm tra routing, firewall và đường IPv4/IPv6 được client dùng |
| Host phân giải được, container không | Kiểm tra DNS của container/pod và đường tới resolver trong phạm vi đó |
| Đích phân giải được, proxy không | Nếu tiến trình bắt buộc qua proxy, sửa đường tới proxy trước |

Không cố định một IP vừa tra được như cách chữa DNS lâu dài. Endpoint có thể thay đổi địa chỉ; gọi HTTPS qua IP cũng có thể làm lệch kiểm tra hostname/SNI.

So với một nguồn đang hoạt động có cùng phạm vi, nhưng ghi rõ điểm khác nhau: resolver, node, subnet, network policy hoặc proxy route. “Máy khác chạy được” chỉ hữu ích khi biết hai máy khác nhau ở đâu.

### 5.3. Kiểm tra TCP cho hop mà client thật sự kết nối

Với đường trực tiếp trên Windows:

```powershell
Test-NetConnection -ComputerName api.datadoghq.eu -Port 443
```

Với đường qua proxy, kiểm tra host và port của proxy đã cấu hình, ví dụ:

```powershell
Test-NetConnection -ComputerName proxy.corp.example -Port 3128
```

Các tham số trên dùng khả năng kiểm tra TCP của [Test-NetConnection](https://learn.microsoft.com/en-us/powershell/module/nettcpip/test-netconnection). Thay proxy ví dụ bằng địa chỉ thật của môi trường.

Kết quả TCP thành công chỉ chứng minh mở được kết nối tới hop đó. Nó chưa chứng minh proxy cho phép CONNECT, TLS hợp lệ hoặc API key được chấp nhận. Không lấy ping thất bại làm bằng chứng HTTPS chắc chắn hỏng vì hai phép thử dùng đường kiểm soát khác nhau.

## 6. Điều tra proxy theo cấu hình có hiệu lực

Datadog Agent hỗ trợ cấu hình proxy trong file, biến môi trường hoặc phương thức triển khai như Helm/Operator. Biến môi trường proxy ghi đè giá trị trong file cấu hình. [Tài liệu Datadog Agent Proxy Configuration](https://docs.datadoghq.com/agent/configuration/proxy/).

Ví dụ đơn giản cho HTTPS traffic đi qua một HTTP proxy, không minh họa credentials:

```yaml
proxy:
  https: http://proxy.corp.example:3128
```

Tên khóa `https` chỉ loại traffic cần proxy; URL của proxy trong ví dụ vẫn bắt đầu bằng `http://`, đúng với kiểu proxy đang dùng. Nếu tổ chức sử dụng HTTPS proxy, đối chiếu scheme và điều kiện TLS tới proxy của triển khai đó.

### 6.1. Những cấu hình cần đối chiếu

- `proxy.http`, `proxy.https` và `proxy.no_proxy` trong cấu hình Agent.
- `DD_PROXY_HTTP`, `DD_PROXY_HTTPS`, `DD_PROXY_NO_PROXY` nếu có.
- Cấu hình proxy của đúng service/container, thay vì môi trường shell cá nhân.
- Credentials proxy, allowlist nguồn/đích và quyền CONNECT tới port cần thiết.
- Các thiết lập bypass theo đúng cú pháp của client đang sử dụng.

Tài liệu Datadog dùng danh sách cách nhau bằng khoảng trắng cho `DD_PROXY_NO_PROXY` và có thiết lập `no_proxy_nonexact_match` để điều chỉnh cách khớp. [Tài liệu Agent Proxy và NO_PROXY](https://docs.datadoghq.com/agent/configuration/proxy/#no_proxy-accepted-values).

Không tự sao chép nguyên định dạng `NO_PROXY` của một công cụ khác sang Agent. Khi đang lỗi, xác định hostname nào thực tế được bypass và đường trực tiếp đó có đi được hay không.

### 6.2. Thử HTTP qua đúng proxy mà chưa gửi API key

Trên Linux có curl:

```shell
curl --proxy http://proxy.corp.example:3128 \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code}\n' \
  https://api.datadoghq.eu/api/v1/validate
```

Trên Windows, dùng `curl.exe` để gọi đúng executable:

```powershell
curl.exe --proxy http://proxy.corp.example:3128 --connect-timeout 5 --max-time 15 --silent --show-error --output NUL --write-out "http_code=%{http_code}`n" https://api.datadoghq.eu/api/v1/validate
```

Các tùy chọn proxy, timeout và kết quả HTTP được mô tả trong [curl manual](https://curl.se/docs/manpage.html). Phép thử này không có API key, nên không kỳ vọng validation thành công. Nó giúp xác định có đi qua proxy, hoàn tất TLS và nhận được phản hồi HTTP hay không.

Nếu proxy cần xác thực, dùng cơ chế cấp phát credentials được môi trường hỗ trợ; không chèn mật khẩu thật vào ví dụ, ticket hoặc lệnh sẽ được chia sẻ. Một shell cá nhân có thể tự dùng thông tin đăng nhập mà service Agent không có.

### 6.3. Phân biệt lỗi proxy với lỗi đích

- **407**: ưu tiên kiểm tra xác thực tại proxy.
- **403 với trang HTML policy của proxy**: kiểm tra rule, allowlist hoặc CONNECT; request có thể chưa tới Datadog.
- **502/504 từ proxy**: kiểm tra khả năng proxy kết nối upstream và thời điểm lỗi.
- **TLS lỗi sau CONNECT**: kiểm tra chứng chỉ phía client nhìn thấy và trust store liên quan.

Không kết luận bằng status code đơn lẻ. Đối chiếu response headers/body không chứa bí mật, log proxy và log của tiến trình gửi để xác định bên trả lời.

### 6.4. Kiểm tra riêng đường logs

Trong hướng dẫn proxy, Datadog khuyến nghị dùng HTTP cho việc gửi logs khi áp dụng cấu hình proxy tương ứng:

```yaml
logs_config:
  force_use_http: true
```

[Tài liệu Agent Proxy Configuration](https://docs.datadoghq.com/agent/configuration/proxy/).

Không áp đoạn này một cách máy móc vào kiến trúc TCP/SOCKS hoặc forwarder riêng. Trước hết xác nhận phương thức truyền logs đang dùng. Nếu metrics qua được HTTP proxy nhưng logs còn đi theo đường khác, đó là lý do cần tách hai đường điều tra.

## 7. Điều tra TLS và chứng chỉ

Khi có lỗi TLS, client có thể đã kết nối tới server hoặc proxy nhưng chưa xác minh được danh tính mà nó cần tin cậy. Kiểm tra bốn nhóm: hostname, thời hạn, chuỗi tin cậy và trust store của chính tiến trình gửi.

### 7.1. Giữ hostname và SNI đúng khi thử

Với đường trực tiếp từ Linux có OpenSSL, ví dụ:

```shell
openssl s_client \
  -connect api.datadoghq.eu:443 \
  -servername api.datadoghq.eu \
  -verify_hostname api.datadoghq.eu \
  -verify_return_error \
  -showcerts </dev/null
```

`-servername` gửi SNI, `-verify_hostname` kiểm tra tên và `-verify_return_error` làm lỗi xác minh trở thành lỗi của phép thử. Chỉ nhìn thấy chuỗi chứng chỉ không có nghĩa xác minh đã thành công. [Tài liệu openssl s_client](https://docs.openssl.org/master/man1/openssl-s_client/).

Đây là phép thử đường trực tiếp. Nếu đường thật phải qua HTTP proxy, OpenSSL có `-proxy host:port` với HTTP CONNECT; dùng tùy chọn tương ứng để phép thử đi đúng đường. [Tài liệu OpenSSL proxy](https://docs.openssl.org/master/man1/openssl-s_client/#options).

OpenSSL, curl và Agent có thể dùng nguồn CA khác nhau. Thành công từ một công cụ là bằng chứng cho công cụ và cấu hình đó; vẫn cần kiểm tra Agent sau khi thay đổi.

### 7.2. Đọc lỗi để chọn cách sửa

| Lỗi hoặc hiện tượng | Hướng điều tra |
| --- | --- |
| Unknown authority / thiếu issuer | CA không nằm trong store đang dùng, thiếu intermediate hoặc bị TLS inspection |
| Certificate expired | Đối chiếu thời hạn, chứng chỉ nào hết hạn và đồng hồ client |
| Certificate not yet valid | Kiểm tra đồng hồ và thời điểm hiệu lực |
| Hostname mismatch | URL, SNI, SAN của chứng chỉ và proxy/endpoint override |
| Trình duyệt được, Agent lỗi | So CA store, danh tính service và đường proxy |
| Máy host được, container lỗi | Kiểm tra CA bundle trong image/container và quyền đọc file |

Các trường hợp lỗi thời hạn, trust và tên chứng chỉ cũng được phân biệt trong [tài liệu TLS errors của Datadog](https://docs.datadoghq.com/synthetics/api_tests/errors/#ssl-errors). Với Agent, giữ nguyên thông báo thực tế của thư viện TLS đang chạy để đối chiếu.

Kiểm tra giờ UTC hiện tại là một bước đơn giản:

```powershell
[DateTime]::UtcNow
```

Hoặc trên Linux:

```shell
date -u
```

So với nguồn thời gian tin cậy của môi trường. Không đổi thời gian máy chủ chỉ để làm một chứng chỉ trông hợp lệ; xử lý việc đồng bộ thời gian hoặc chứng chỉ đúng nguyên nhân.

### 7.3. Với TLS inspection, cài đúng CA cho đúng thành phần

Nếu proxy doanh nghiệp ký lại chứng chỉ, issuer mà client nhìn thấy có thể thuộc CA nội bộ. Xác nhận đây là đường inspection dự kiến, lấy CA từ nguồn quản trị hợp lệ và đưa vào trust store/bundle mà thành phần gửi thực sự sử dụng.

Với curl, `--cacert` chỉ định CA file cho transfer đó. Ví dụ phép thử không chứa API key:

```shell
curl --cacert /path/to/approved-ca-bundle.pem \
  --connect-timeout 5 --max-time 15 \
  --silent --show-error --output /dev/null \
  --write-out 'http_code=%{http_code}\n' \
  https://api.datadoghq.eu/api/v1/validate
```

curl xác minh chứng chỉ mặc định và có thể dùng native hoặc file-based CA store tùy bản build. [Tài liệu curl TLS Certificate Verification](https://curl.se/docs/sslcerts.html).

Một phép thử thành công với `--cacert` chưa cấu hình CA cho Agent. Với Agent, chọn cách cập nhật CA phù hợp hệ điều hành, image, phiên bản và package đang dùng; kiểm tra file mount, quyền đọc và đường store có hiệu lực.

Nếu dùng HTTPS proxy, TLS tới proxy và TLS tới server là hai lớp cần xem riêng. curl cũng phân biệt CA cho proxy với CA cho server. [Tài liệu curl HTTPS Proxy Certificates](https://curl.se/docs/sslcerts.html#https-proxy).

### 7.4. Không coi bỏ kiểm tra TLS là đã khắc phục

Các tùy chọn như `curl -k`, `--insecure` hoặc thiết lập bỏ SSL validation làm thay đổi điều kiện kiểm tra. Thành công khi bỏ xác minh chỉ cho thấy lỗi có liên quan đến quá trình xác minh; nó không chứng minh chuỗi tin cậy và hostname đã đúng.

Cách hoàn tất là sửa endpoint, CA chain, trust store hoặc thời gian theo bằng chứng, rồi thử lại với TLS verification bật. Đừng gửi API key để “thử cho nhanh” qua một đường mà mình chưa xác minh được đích tin cậy.

## 8. Validate API key sau khi đường truyền đã rõ

Endpoint `GET /api/v1/validate` kiểm tra API key, không kiểm tra application key. Nếu key không hợp lệ, tài liệu nêu phản hồi 403; khi hợp lệ, phản hồi có trường `valid: true`. [Tài liệu Validate API key](https://docs.datadoghq.com/api/latest/authentication/validate-api-key/).

Dùng đúng hostname theo site và chỉ gửi key qua kết nối HTTPS đã được xác minh. Ví dụ PowerShell đọc key đã được cấp vào môi trường, không ghi giá trị trong lệnh:

```powershell
if ([string]::IsNullOrWhiteSpace($env:DD_API_KEY)) {
    throw 'DD_API_KEY chưa được nạp cho tiến trình thử nghiệm.'
}

$validationParameters = @{
    Uri         = 'https://api.datadoghq.eu/api/v1/validate'
    Method      = 'Get'
    Headers     = @{ 'DD-API-KEY' = $env:DD_API_KEY }
    TimeoutSec  = 15
    ErrorAction = 'Stop'
}

# Nếu đường thực tế cần explicit proxy, cấu hình Proxy phù hợp tại đây.
# $validationParameters.Proxy = 'http://proxy.corp.example:3128'

$validationResult = Invoke-RestMethod @validationParameters
$validationResult | Select-Object -Property valid
```

Đây là phép thử HTTP từ PowerShell. Nó không tự đọc toàn bộ cấu hình Agent; giữ endpoint, proxy và trust phù hợp với mục tiêu thử, rồi kiểm tra lại bằng chính Agent. Không bật log request headers hoặc in object chứa key khi lưu bằng chứng.

### 8.1. Diễn giải kết quả

| Kết quả phép validate | Kết luận hẹp có thể dùng | Việc tiếp theo |
| --- | --- | --- |
| `valid: true` từ đúng API host | Key được chấp nhận ở endpoint/site đã gọi | Kiểm tra Agent dùng cùng nguồn key và telemetry vào đúng org |
| 403 từ Datadog validation endpoint | Key không được chấp nhận trong phép thử đó | Kiểm tra loại key, site, org, trạng thái và nguồn cấp phát |
| 403/407 do proxy trả | Phép thử chưa xác thực được với Datadog | Sửa đường proxy theo log và policy |
| DNS/TLS/connect lỗi | Chưa hoàn tất tới lớp validate | Tiếp tục điều tra transport, không kết luận về key |
| 429 hoặc lỗi dịch vụ | Chưa có kết luận ổn định về validation | Thử lại có giới hạn, ghi thời điểm và phản hồi |

Nếu validation thành công nhưng Agent vẫn báo invalid key, ưu tiên so **đường cấu hình thật** với môi trường thử. Cùng tên biến hoặc secret không bảo đảm cùng giá trị đã được nạp vào tiến trình sau rollout.

Nếu validation thành công và Agent gửi không lỗi nhưng không thấy dữ liệu, kiểm tra org, time range, hostname và tag. Một key hợp lệ không xác nhận bộ lọc dashboard đang đúng.

### 8.2. Đừng thử key bằng cách dò nhiều site

Xác định site từ tài khoản và nguồn quản lý credential trước, rồi validate tới đích đã xác nhận. Việc gửi key tới nhiều hostname không cần thiết tạo thêm nhiễu điều tra.

Với một loại credential khác hoặc endpoint khác, đọc yêu cầu xác thực tương ứng. Không dùng thất bại ở `/api/v1/validate` để kết luận một client token, application key hay access token không hoạt động trong đúng chức năng của nó.

## 9. Sửa theo bằng chứng và xác nhận toàn đường dữ liệu

Một vòng xử lý nên giữ được quan hệ giữa giả thuyết, thay đổi và kết quả:

```text
Giả thuyết → phép thử hẹp → bằng chứng → thay đổi phù hợp
           → thử lại cùng điều kiện → kiểm tra telemetry đầu cuối
```

### 9.1. Thứ tự thực hành

1. Ghi thành phần gửi, mốc lỗi, đích và cấu hình có hiệu lực.
2. Xác nhận site/org và loại credential cần dùng.
3. Xác định đường trực tiếp hay proxy, rồi kiểm tra DNS của hop thích hợp.
4. Kiểm tra kết nối và CONNECT nếu dùng proxy.
5. Kiểm tra TLS với hostname và trust store phù hợp.
6. Validate key đúng site khi transport đã đủ điều kiện.
7. Sửa nguồn cấu hình, nạp lại đúng tiến trình rồi chạy lại phép thử.
8. Xác nhận dữ liệu mới xuất hiện trong đúng organization và query scope.

Không nhất thiết phải chờ hoàn tất mọi lệnh mới đọc log của lớp cao hơn. Mục tiêu của thứ tự là tránh kết luận về credential khi request chưa tới bước đó, đồng thời bỏ qua các phép thử không liên quan nếu đã có bằng chứng rõ.

### 9.2. Bằng chứng cần có sau sửa

| Lớp | Bằng chứng hoàn tất |
| --- | --- |
| DNS | Thành phần gửi hoặc proxy phân giải được hostname cần thiết theo đường thật |
| Kết nối/proxy | Mở được đường tới đích; không còn lỗi policy hoặc xác thực proxy đang xét |
| TLS | Xác minh thành công với hostname đúng, verification bật và CA phù hợp |
| API key/site | Phép xác thực đúng loại credential và đúng site thành công |
| Agent | Không còn lỗi gửi tương ứng; trạng thái thành phần bị ảnh hưởng phục hồi |
| Datadog UI/query | Có telemetry mới với thời điểm, service/env/host dự kiến trong org đích |

Dùng mốc thời gian sau thay đổi để tìm dữ liệu mới. Một điểm dữ liệu cũ còn trong dashboard không chứng minh lỗi đã hết. Cũng không dùng một điểm thành công duy nhất để bỏ qua lỗi ngắt quãng vẫn còn ở các nguồn khác.

Nếu có retry hoặc backlog, theo dõi đường gửi ổn định trong cửa sổ phù hợp. Ghi riêng phần dữ liệu đã thấy, phần chậm và khoảng còn thiếu; không khẳng định đã khôi phục mọi dữ liệu lịch sử khi chưa kiểm chứng.

### 9.3. Kiểm tra các tín hiệu liên quan

Nếu thay proxy hoặc CA dùng chung, kiểm tra riêng metrics, logs, traces và những thành phần được cấu hình sử dụng đường đó. Nếu chỉ thay cấu hình một thành phần, giữ kết luận theo đúng phạm vi.

Đối chiếu tag và hostname để tránh tạo cảm giác dữ liệu mất trong khi nó đang xuất hiện dưới định danh mới. Nếu nhiều nơi cùng gửi lại sau sự cố, theo dõi volume và retry để phát hiện vòng lặp lỗi hoặc gửi trùng không mong muốn.

## 10. Ba tình huống minh họa

Các kết quả trong mục này là giả định để luyện cách lập luận. Không phải đầu ra thật từ một tài khoản hoặc máy người dùng.

### 10.1. Key đúng, nhưng Agent đang gửi sai site

**Hiện tượng:** sau rollout, một nhóm pods không còn metrics trong org EU1. Log có lỗi xác thực tới endpoint thuộc site khác.

**Điều tra:** nguồn secret được xác nhận thuộc org EU1; validate key tới API EU1 thành công. Trong deployment của nhóm pods lỗi vẫn có cấu hình site cũ, còn file YAML người trực đang xem đã được sửa sang EU1. Các pods đang chạy chưa dùng bộ cấu hình dự kiến.

**Xử lý:** sửa nguồn cấu hình triển khai đang có hiệu lực và rollout đúng thành phần. Giữ key đang hợp lệ, không tạo key mới để che lỗi endpoint.

**Xác nhận:** status/log cho thấy đích EU1, lỗi xác thực hết và metrics mới xuất hiện trong org EU1 với tag dự kiến.

**Bài học:** key hợp lệ trong shell thử nghiệm không chứng minh tiến trình Agent dùng đúng site hoặc cùng cấu hình.

### 10.2. Sửa proxy xong mới lộ lỗi trust chain

**Hiện tượng:** Agent trên Windows báo lỗi gửi qua proxy. Thử từ terminal cá nhân thành công, nhưng service tiếp tục thất bại.

**Điều tra:** phép thử theo đường service cho thấy 407 từ proxy. Terminal cá nhân có ngữ cảnh xác thực khác. Sau khi sửa cấu hình proxy phù hợp cho service, lỗi đổi sang unknown authority. Chứng chỉ client nhận có issuer là CA của TLS inspection nội bộ.

**Xử lý:** xác nhận proxy inspection là đường dự kiến, đưa CA được quản trị vào nguồn tin cậy mà Agent sử dụng và kiểm tra quyền truy cập của service. Giữ TLS verification bật.

**Xác nhận:** TLS hoàn tất, validate thành công qua đường phù hợp, Agent gửi lại và telemetry mới xuất hiện.

**Bài học:** lỗi thay đổi sau một bước sửa có thể nghĩa là đã đi qua lớp thất bại trước để tới lớp tiếp theo. Đừng coi việc chưa thấy dữ liệu ngay là bằng chứng cấu hình proxy vừa sửa sai.

### 10.3. Đích phân giải được nhưng hostname proxy bị lỗi DNS

**Hiện tượng:** người trực chạy DNS cho API Datadog từ host và thấy kết quả hợp lệ, nhưng Agent trong container vẫn báo lỗi lookup.

**Điều tra:** hostname trong thông báo lỗi là proxy nội bộ, không phải API Datadog. Container có cấu hình resolver khác host và không phân giải được tên proxy. Agent bắt buộc đi qua proxy nên chưa có cơ hội kết nối tới Datadog.

**Xử lý:** sửa điều kiện phân giải của container cho đường proxy, thử lại từ cùng phạm vi và xác nhận bước CONNECT/TLS tiếp theo.

**Xác nhận:** Agent kết nối proxy, hoàn tất TLS và dữ liệu tới org đích. Không cần đổi API key hoặc hardcode IP Datadog.

**Bài học:** phải đọc đúng hostname và hop thất bại; một phép thử thành công với domain khác không loại trừ lỗi DNS đang xảy ra.

## 11. Ghi hồ sơ để bàn giao và phòng lỗi lặp lại

Một hồ sơ ngắn có thể dùng mẫu:

```text
Tín hiệu bị ảnh hưởng:
Thành phần gửi / phiên bản / nơi chạy:
Thời gian bắt đầu và múi giờ:
Site và organization dự kiến:
Endpoint thực tế và đường proxy:
Nguồn cấu hình/secret reference, không ghi giá trị bí mật:
Lỗi nguyên văn đã che phần nhạy cảm:
Kết quả DNS / connect / proxy / TLS:
Kết quả validation và bên trả lời:
Giả thuyết được xác nhận hoặc loại trừ:
Thay đổi đã thực hiện:
Bằng chứng telemetry mới sau sửa:
Phần còn thiếu hoặc cần theo dõi:
Owner và thời điểm kiểm tra tiếp:
```

Để phòng lặp lại, gắn site với quy trình cấp phát credential, giữ cấu hình triển khai nhất quán và kiểm tra CA/proxy từ chính môi trường runtime. Khi rotation, xác nhận việc phân phối tới tất cả thành phần liên quan thay vì chỉ xác nhận key mới đã được tạo.

Nếu cần hỗ trợ thêm, chuẩn bị bằng chứng theo lớp cùng phiên bản và thời điểm. Datadog có cơ chế flare để thu thập chẩn đoán cho support. [Tài liệu Agent Troubleshooting](https://docs.datadoghq.com/agent/troubleshooting/). Xem nội dung và phạm vi chia sẻ theo quy trình của đội; không gửi nguyên secrets hoặc output debug chưa được xem lại.

## 12. Bài thực hành

Dùng môi trường thử hoặc một bộ output đã che thông tin nhạy cảm. Không cần thu hồi key đang dùng, làm hỏng DNS toàn hệ thống hoặc bỏ xác minh TLS để luyện phương pháp.

### 12.1. Phân loại năm dấu hiệu

Với mỗi dấu hiệu dưới đây, ghi lớp cần điều tra và điều chưa thể kết luận:

1. `lookup proxy.corp.example: no such host`.
2. HTTP 407 khi mở đường tới proxy.
3. TLS báo thiếu CA tin cậy sau CONNECT.
4. Datadog validation endpoint đúng site trả 403.
5. Validate trả `valid: true`, Agent không lỗi gửi nhưng dashboard vẫn trống.

Hướng trả lời:

| Dấu hiệu | Bước tiếp theo có cơ sở |
| --- | --- |
| 1 | Kiểm tra phân giải hostname proxy trong runtime đang lỗi |
| 2 | Kiểm tra xác thực/policy proxy, chưa đổi key Datadog |
| 3 | Kiểm tra chain và CA store của tiến trình gửi |
| 4 | Đối chiếu key, site, org, trạng thái và việc cấp phát |
| 5 | Kiểm tra org, query scope, thời gian, định danh và telemetry mới |

### 12.2. Thực hiện một vòng điều tra có giới hạn

Chọn một nguồn đang hoạt động trong môi trường thử và lập inventory site, endpoint, proxy và loại credential. Chạy các phép thử đọc trạng thái, DNS và kết nối cần thiết; chỉ thực hiện validate khi có credential được cấp đúng phạm vi và đường TLS đã xác minh.

Ghi mỗi phép thử theo ba dòng: câu hỏi, kết quả, kết luận hẹp. Ví dụ:

```text
Câu hỏi: container Agent có phân giải được hostname proxy không?
Kết quả: phép lookup từ container thất bại, cùng tên từ host thành công.
Kết luận: cần điều tra khác biệt DNS/runtime; chưa có kết luận về API key.
```

Kết quả đạt yêu cầu là chỉ ra được lớp đầu tiên thất bại, đề xuất thay đổi đúng nguyên nhân và nêu cách xác nhận telemetry sau sửa. Nếu không có môi trường thực hành, hoàn thành phần lập luận trên output giả định và đánh dấu rõ những điều chưa được kiểm chứng thực tế.