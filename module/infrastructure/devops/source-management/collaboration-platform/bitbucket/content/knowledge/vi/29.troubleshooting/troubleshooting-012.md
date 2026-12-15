# Phân biệt sự cố dịch vụ Cloud với lỗi mạng hoặc cấu hình Data Center

Khi không mở được Bitbucket, không clone được repository hoặc Git push liên tục timeout, triệu chứng nhìn thấy có thể giống nhau dù nguyên nhân rất khác. Bitbucket Cloud do Atlassian vận hành; Bitbucket Data Center do tổ chức tự triển khai và chịu trách nhiệm về máy chủ, database, load balancer, proxy, DNS và mạng nội bộ. Một lỗi trên máy người dùng hoặc firewall công ty cũng có thể làm cả hai mô hình không truy cập được.

Bài này hướng dẫn phân loại sự cố theo **phạm vi ảnh hưởng và đường đi của kết nối**. Bạn sẽ kiểm tra trạng thái dịch vụ Cloud theo từng component, cô lập mạng/máy khách, xác minh cấu hình Git và authentication, rồi kiểm tra health endpoint, load balancer, cluster và dependency của Data Center.

> **Phạm vi:** Bitbucket Cloud và Bitbucket Data Center tự quản lý. Các lệnh PowerShell, Git, SSH và `curl` là ví dụ chẩn đoán chỉ đọc. Thay hostname, port và repository bằng giá trị môi trường thực tế; không đưa token, mật khẩu, private key hoặc URL chứa credential vào log/ticket.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt sự cố do Atlassian Cloud, mạng người dùng và hạ tầng Bitbucket Data Center.
2. Đọc Bitbucket Cloud Status theo component thay vì chỉ nhìn trạng thái tổng thể.
3. Dùng incident history và thông báo trạng thái để xác định thời gian, phạm vi và dịch vụ bị ảnh hưởng.
4. Cô lập nguyên nhân bằng cách so sánh nhiều người dùng, máy tính, mạng và giao thức.
5. Kiểm tra DNS, TCP, TLS, proxy, firewall, IPv4/IPv6 và đường truyền Git.
6. Phân biệt lỗi kết nối với lỗi authentication, permission hoặc URL repository.
7. Xử lý các thay đổi kết nối Bitbucket Cloud, bao gồm SSH hostname và API token.
8. Kiểm tra health endpoint và node của Bitbucket Data Center.
9. Phân tích load balancer, reverse proxy, port HTTP/HTTPS/SSH và kết nối giữa các cluster nodes.
10. Khoanh vùng lỗi database, shared home, DNS nội bộ và các dependency tự quản lý.
11. Thu thập bằng chứng đủ để chuyển đúng nhóm Cloud Support, Network, System hoặc DBA.
12. Thực hiện runbook và bài thực hành mà không thay đổi cấu hình production khi chưa xác định nguyên nhân.

## 2. Phân biệt ba miền nguyên nhân

Có ba miền cần tách riêng:

| Miền | Ai vận hành? | Ví dụ nguyên nhân | Nguồn kiểm tra đầu tiên |
| --- | --- | --- | --- |
| **Bitbucket Cloud service** | Atlassian | Website/API degraded, Git HTTPS/SSH outage, authentication, webhooks hoặc Pipelines incident. | Bitbucket Cloud Status và Atlassian incident history. |
| **Client/network path** | Người dùng, ISP, doanh nghiệp hoặc nhà cung cấp mạng | DNS sai, proxy, firewall, VPN, IPv6, TLS inspection, MTU, route hoặc credential manager. | Kiểm tra từ máy lỗi, máy khác và mạng khác. |
| **Bitbucket Data Center** | Tổ chức triển khai Bitbucket | Application node down, load balancer, reverse proxy, SSH port, database, shared home, Hazelcast hoặc cấu hình TLS. | `/status` từng node, application logs, load balancer, database và monitoring nội bộ. |

Một request tới Bitbucket Cloud đi qua mạng của người dùng rồi mới tới hạ tầng Atlassian. Một request tới Data Center có thể đi qua VPN, DNS nội bộ, WAF, load balancer, reverse proxy rồi tới application node. Vì thế, cần xác định **điểm đầu tiên không còn phản hồi** thay vì suy luận từ thông báo lỗi cuối cùng của Git.

## 3. Ma trận triệu chứng và hướng khoanh vùng

| Triệu chứng | Khả năng cần kiểm tra trước |
| --- | --- |
| Nhiều người dùng ở nhiều mạng không truy cập được cùng một Cloud component | Atlassian Cloud incident hoặc degradation. |
| Chỉ một người dùng/máy bị lỗi, đồng nghiệp cùng mạng vẫn dùng được | Máy khách, Git config, credential manager, browser extension hoặc chứng chỉ. |
| Nhiều người trong cùng văn phòng lỗi, dùng hotspot lại được | Firewall, proxy, DNS, VPN, ISP hoặc IPv6 của mạng công ty. |
| Cloud hoạt động nhưng URL Data Center của công ty không truy cập được | Hạ tầng, DNS, VPN, load balancer hoặc dịch vụ Data Center. |
| Data Center UI mở được nhưng Git SSH không kết nối | SSH port, firewall, TCP forwarding, SSH base URL hoặc key. |
| Data Center SSH chạy được nhưng HTTPS trả 502/503/504 | Reverse proxy, load balancer, HTTP worker/thread hoặc upstream node. |
| Chỉ một node Data Center lỗi, các node khác bình thường | Node-local service, route, disk, JVM hoặc health check. |
| UI và Git cùng lỗi trên mọi node Data Center | Database, shared home, network chung hoặc cluster-wide dependency. |
| Cloud UI hoạt động nhưng Pipelines/Git LFS/API lỗi | Kiểm tra đúng component trên Cloud Status và quyền/tích hợp tương ứng. |
| Git trả 401/403 nhưng TCP/TLS kết nối được | Authentication, token scope, repository permission hoặc policy; không vội kết luận outage. |

Đây là ma trận ưu tiên điều tra, không phải quy tắc kết luận tuyệt đối. Một sự cố Cloud có thể chỉ ảnh hưởng một component hoặc một nhóm request; một lỗi mạng có thể trùng thời điểm với incident Cloud.

## 4. Thu thập thông tin trước khi thay đổi

Ghi lại các dữ kiện sau ngay khi sự cố xảy ra:

- Bitbucket Cloud hay Data Center; nếu Data Center, ghi base URL và môi trường.
- Thời điểm bắt đầu, múi giờ, thời điểm lỗi gần nhất và tần suất tái hiện.
- Người dùng, máy tính, văn phòng/VPN, ISP và hệ điều hành bị ảnh hưởng.
- Thao tác lỗi: mở UI, REST API, `clone`, `fetch`, `pull`, `push`, SSH, HTTPS, Pipelines, webhook hay LFS.
- URL repository và giao thức đang dùng; che workspace/repository riêng tư nếu chia sẻ ra ngoài.
- Nguyên văn thông báo lỗi, HTTP status, hostname và port.
- Kết quả khi thử trên máy khác, mạng khác và giao thức khác.
- Với Data Center: node, load balancer, proxy, database và log liên quan.
- Thay đổi gần đây: firewall rule, VPN, DNS, certificate, proxy, Git/SSH upgrade, deploy hoặc maintenance.

**Không xóa credential, đổi DNS, tắt TLS verification, restart node hoặc mở firewall ngay từ đầu.** Trước hết hãy ghi nhận trạng thái ban đầu để giữ bằng chứng và tránh làm mất nguyên nhân.

## 5. Kiểm tra trạng thái chính thức của Bitbucket Cloud

Mở [Atlassian Bitbucket Status](https://bitbucket.status.atlassian.com/). Đây là trang trạng thái dành riêng cho Bitbucket Cloud. [Atlassian Status hub](https://status.atlassian.com/) cũng liên kết đến các trang trạng thái sản phẩm.

Trang Bitbucket Cloud Status theo dõi nhiều component độc lập:

| Component | Khi nào cần xem |
| --- | --- |
| Website | Trang đăng nhập, workspace, repository UI không tải. |
| API | REST API, app integration hoặc automation nhận lỗi. |
| Git via SSH | Clone/fetch/push qua SSH. |
| Authentication and user management | Đăng nhập, xác thực hoặc quản lý người dùng. |
| Git via HTTPS | Git operations qua HTTPS. |
| Webhooks | Event không được gửi hoặc delivery bị ảnh hưởng diện rộng. |
| Source downloads | Tải source archive. |
| Pipelines | Build queue, step scheduling hoặc build service. |
| Git LFS | LFS object transfer. |
| Packages | Container/package registry. |
| Email delivery | Email notification hoặc các thông báo liên quan. |

### Cách đọc status

1. Xem trạng thái tổng thể: Operational, Degraded Performance, Partial Outage, Major Outage hoặc Maintenance.
2. Xem đúng component liên quan thao tác đang lỗi.
3. Mở incident để đọc thời gian bắt đầu, phạm vi ảnh hưởng, cập nhật và thời điểm resolved.
4. So sánh timestamp incident với thời điểm người dùng bắt đầu gặp lỗi.
5. Nếu không có incident, tiếp tục kiểm tra mạng và máy khách; không kết luận rằng Cloud chắc chắn không có vấn đề.

**Operational không đồng nghĩa mọi đường truyền tới Cloud đều hoạt động.** Status page phản ánh dịch vụ Atlassian; nó không đo được DNS, ISP, proxy hoặc firewall trên đường từ văn phòng của bạn tới Atlassian.

### Theo dõi incident

Trang trạng thái Bitbucket hỗ trợ đăng ký thông báo qua email, SMS, Slack, RSS/Atom và webhook. Hãy đăng ký bằng địa chỉ nhóm vận hành để có người tiếp nhận thông báo khi có incident hoặc maintenance.

Nguồn: [Bitbucket Cloud Status](https://bitbucket.status.atlassian.com/), [Atlassian Status hub](https://status.atlassian.com/).

## 6. Đọc incident history và phân biệt ảnh hưởng theo component

Incident history giúp xác định sự cố đã xảy ra trong quá khứ, thời điểm nào và component nào bị ảnh hưởng. Ví dụ, lịch sử Atlassian từng ghi nhận:

- Sự cố website/API slowness và intermittent errors của Bitbucket Cloud vào tháng 11/2026.
- Sự cố authentication service degraded vào tháng 11/2026.
- Sự cố Cloud làm gián đoạn website và Pipelines trong tháng 10/2026.

Các ví dụ này cho thấy một incident có thể ảnh hưởng website/API, authentication hoặc Pipelines với phạm vi khác nhau. Không nên dùng trạng thái Website để kết luận Git SSH, Pipelines hay Git LFS cũng đang lỗi.

### Quy trình đối chiếu

- Nếu Git HTTPS lỗi, kiểm tra component Git via HTTPS.
- Nếu SSH lỗi, kiểm tra Git via SSH.
- Nếu đăng nhập lỗi, kiểm tra Authentication and user management.
- Nếu build không chạy, kiểm tra Pipelines.
- Nếu API integration lỗi, kiểm tra API và Atlassian Developer Status khi dịch vụ developer/API có liên quan.
- Nếu không có incident tương ứng, chuyển sang kiểm tra client/network.

Nguồn: [Bitbucket Status incident history](https://bitbucket.status.atlassian.com/history), [Atlassian Developer Status](https://developer.status.atlassian.com/).

## 7. Cô lập lỗi máy khách hay mạng doanh nghiệp

Dùng ma trận thử nghiệm có kiểm soát:

| Thử nghiệm | Kết quả | Nhận định ban đầu |
| --- | --- | --- |
| Máy A, mạng văn phòng | Lỗi | Điểm xuất phát |
| Máy B, cùng mạng văn phòng | Thành công | Nghiêng về máy A hoặc cấu hình người dùng A |
| Máy A, hotspot di động | Thành công | Nghiêng về mạng văn phòng, proxy, VPN hoặc firewall |
| Máy B, hotspot di động | Thành công | Củng cố giả thuyết mạng văn phòng |
| Máy A, văn phòng và hotspot đều lỗi; máy B đều tốt | Lỗi riêng máy A | Kiểm tra Git, proxy, antivirus, chứng chỉ và credential manager |
| Nhiều máy, nhiều mạng đều lỗi và Cloud Status có incident cùng component | Lỗi dịch vụ Cloud có khả năng cao | Theo dõi incident và cập nhật khách hàng |
| Cloud tốt, Data Center của công ty lỗi với mọi người | Data Center/infrastructure | Kiểm tra DNS nội bộ, LB, proxy, nodes và dependencies |

Khi so sánh, giữ nguyên thao tác, repository và giao thức. Nếu máy A thử SSH còn máy B thử HTTPS, kết quả không thể dùng để kết luận mạng giống nhau.

### Kiểm tra browser

Nếu chỉ giao diện Cloud bị lỗi:

- Thử cửa sổ private/incognito hoặc browser khác.
- Tạm kiểm tra extension có can thiệp request không.
- Mở Developer Tools → Network để xem request nào trả lỗi.
- Tìm `ERR_CONNECTION_RESET`, DNS error, TLS error hoặc request bị chặn.
- Nếu cần gửi Atlassian Support, tạo HAR khi tái hiện; kiểm tra và xóa cookie, authorization header, token và dữ liệu nhạy cảm trước khi chia sẻ.

Nguồn: [Intermittent connection issues in Bitbucket Cloud UI](https://support.atlassian.com/bitbucket-cloud/kb/intermittent-connection-issues-that-prevent-the-loading-of-pages-in-the-bitbucket-cloud-ui/).

## 8. Kiểm tra DNS, TCP và HTTPS tới Bitbucket Cloud

Trước khi điều tra Git, xác nhận máy khách phân giải được hostname và thiết lập được kết nối TCP/TLS.

### Windows PowerShell

```powershell
# Kiểm tra DNS
Resolve-DnsName bitbucket.org
Resolve-DnsName ssh.bitbucket.org

# Kiểm tra HTTPS
Test-NetConnection bitbucket.org -Port 443

# Kiểm tra SSH thông thường
Test-NetConnection ssh.bitbucket.org -Port 22

# Kiểm tra SSH thay thế qua cổng 443
Test-NetConnection altssh.bitbucket.org -Port 443

# Kiểm tra TLS/HTTP
curl.exe -Iv https://bitbucket.org
```

### Linux/macOS

```bash
# DNS
nslookup bitbucket.org
nslookup ssh.bitbucket.org

# TCP/HTTPS
nc -vz bitbucket.org 443

# SSH
nc -vz ssh.bitbucket.org 22
nc -vz altssh.bitbucket.org 443

# TLS/HTTP
curl -Iv https://bitbucket.org
```

### Diễn giải

- DNS không phân giải: kiểm tra DNS resolver, split DNS, VPN và policy.
- `Connection timed out`: có thể bị firewall drop, route lỗi hoặc upstream không phản hồi.
- `Connection refused`: host/port tới được nhưng không có listener hoặc thiết bị trung gian chủ động từ chối.
- TCP kết nối được nhưng TLS handshake thất bại: kiểm tra proxy inspection, certificate chain, hostname và client TLS.
- TLS thành công nhưng HTTP 401/403: chuyển sang authentication/authorization.
- HTTP 200 nhưng Git operation vẫn lỗi: kiểm tra URL, Git config, credential helper và repository permission.

Ping không phải phép kiểm tra duy nhất. ICMP có thể bị chặn trong khi TCP 443 vẫn hoạt động; vì vậy hãy dùng kiểm tra đúng port của giao thức cần chẩn đoán.

## 9. DNS, proxy, firewall và IP allowlist của Cloud

### DNS

Bitbucket Cloud sử dụng hostname và hạ tầng phân phối nội dung. Không ghim một IP trả về từ DNS vào file hosts hoặc firewall rule dài hạn. Kiểm tra DNS bằng hostname chính thức và so sánh resolver trong mạng lỗi với mạng hoạt động.

### Proxy

Kiểm tra cả proxy của hệ điều hành và proxy được cấu hình riêng trong Git:

```bash
git config --show-origin --get-regexp '^(http|https)\..*proxy$'
git config --show-origin --get-regexp '^url\..*\.insteadof$'
```

Các lệnh có thể hiển thị proxy URL hoặc credential được nhúng. Chỉ lưu output trong môi trường bảo mật và phải che thông tin xác thực trước khi chia sẻ.

Kiểm tra biến môi trường `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` và cấu hình proxy của VPN/client. Một proxy có thể cho browser đi qua nhưng không được Git CLI sử dụng, hoặc ngược lại.

### Firewall và allowlist

Bitbucket Cloud sử dụng các port chuẩn:

- HTTP: TCP 80.
- HTTPS: TCP 443.
- SSH: TCP 22.

Atlassian công bố danh sách IP/domain cho `bitbucket.org`, `api.bitbucket.org`, `ssh.bitbucket.org`, `altssh.bitbucket.org`, Pipelines và webhook delivery. Danh sách có thể thay đổi; dùng trang chính thức hoặc endpoint IP ranges do Atlassian cung cấp, không sao chép một danh sách IP tĩnh từ ticket cũ.

Nếu firewall chỉ cho phép một số destination, xác nhận đúng hostname/domain và hướng kết nối. Với Pipelines, phân biệt IP của build environment gọi vào hạ tầng công ty với kết nối runner đi ra Atlassian.

Nguồn: [IP addresses and domains to allowlist in your corporate firewall](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/).

## 10. Kiểm tra SSH Cloud: port 22, IPv6 và hostname

Bitbucket Cloud dùng hostname SSH `ssh.bitbucket.org`. Kể từ **10/12/2026**, Atlassian từ chối SSH connections tới hostname cũ `bitbucket.org`; các integration còn dùng hostname cũ phải được cập nhật. HTTPS không bị ảnh hưởng bởi thay đổi hostname SSH này.

### Kiểm tra SSH

```bash
ssh -vvvT git@ssh.bitbucket.org
```

Nếu kết nối thành công, Bitbucket trả thông báo nhận diện tài khoản và cho biết shell access bị vô hiệu hóa. Đây là phản hồi bình thường của Git SSH endpoint.

### Nếu port 22 bị chặn

Một số firewall doanh nghiệp chặn outbound SSH port 22. Atlassian cung cấp alternate SSH hostname qua TCP 443:

```bash
git clone ssh://git@altssh.bitbucket.org:443/<workspace>/<repository>.git
```

Có thể cấu hình trong `~/.ssh/config`:

```sshconfig
Host altssh.bitbucket.org
    HostName altssh.bitbucket.org
    Port 443
    User git
    IdentityFile ~/.ssh/id_ed25519
```

Dùng URL SSH do Bitbucket hiển thị trong trang Source và thay bằng hostname/port thay thế theo hướng dẫn Atlassian. Không tự thay đổi host key verification để bỏ qua cảnh báo.

### Nếu nghi ngờ IPv6

```bash
ssh -6Tv git@ssh.bitbucket.org
ssh -4Tv git@ssh.bitbucket.org
```

Nếu IPv6 lỗi nhưng IPv4 thành công, có thể mạng/ISP/firewall chưa định tuyến IPv6 đúng. Hãy chuyển kết quả cho network team để xử lý IPv6; chỉ dùng ép IPv4 như workaround có kiểm soát, không kết luận đây là lỗi Atlassian.

Nguồn: [Port 22 is blocked on local network](https://support.atlassian.com/bitbucket-cloud/kb/port-22-is-blocked-on-local-network/), [Bitbucket Cloud complains “Network is down”](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-complains-network-is-down-and-cannot-operate-commands-via-ssh/), [SSH hostname change notice](https://support.atlassian.com/bamboo/kb/prepare-bamboo-data-center-repositories-for-bitbucket-cloud-ssh-hostname-change/).

## 11. Phân biệt lỗi authentication với lỗi mạng trên Cloud

Khi Git trả `Authentication failed`, `Invalid username or password`, `Permission denied (publickey)` hoặc `repository not found`, trước tiên xác nhận TCP/TLS đã kết nối được.

### HTTPS Git và API token

Từ **09/06/2026**, Bitbucket Cloud đã vô hiệu hóa app passwords hiện có. Git HTTPS dùng API token thay thế:

- Dùng Bitbucket username đúng như hiển thị trong account settings; username có phân biệt chữ hoa/chữ thường.
- Dùng API token làm password khi Git hỏi credential.
- Token cần scope phù hợp, ví dụ `read:repository:bitbucket` để clone; push cần thêm `write:repository:bitbucket`.
- Không dùng Atlassian account password, email hoặc token name thay cho Bitbucket username.
- Không nhúng token vào remote URL, script hoặc log.

Ví dụ clone qua HTTPS:

```bash
git clone https://<bitbucket-username>@bitbucket.org/<workspace>/<repository>.git
```

Khi Git hỏi password, nhập API token. Với CI, lưu token trong secret store của công cụ và cấp scope tối thiểu.

### SSH key

- Kiểm tra public key đã thêm vào đúng Bitbucket account hoặc access key.
- Kiểm tra key được agent nạp bằng `ssh-add -l`.
- Dùng `ssh -vvvT git@ssh.bitbucket.org` để biết client đang thử key nào.
- Nếu server nhận diện tài khoản nhưng repository không truy cập được, kiểm tra repository permission, workspace access và branch restriction.

### Phân biệt nhanh

| Kết quả | Hướng điều tra |
| --- | --- |
| TCP 443/22 không kết nối | DNS/firewall/proxy/route trước |
| SSH timeout | Port 22, firewall, IPv6 hoặc dùng alternate host 443 |
| `Permission denied (publickey)` | SSH key, SSH agent, account mapping |
| HTTPS 401 | Username/API token/scope/credential cache |
| HTTPS 403 | Token scope, workspace/repository permission hoặc policy |
| Repository not found | URL sai, workspace slug sai hoặc user không có quyền xem |
| Clone được nhưng push bị từ chối | Write permission, branch restriction, token scope hoặc policy |

Nguồn: [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/), [Resolve authentication error](https://support.atlassian.com/bitbucket-cloud/kb/authentication-error-remote-invalid-username-or-password/), [Configure SSH](https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/).

## 12. Kiểm tra tốc độ Git Cloud

Khi clone/push chậm nhưng status page không có incident, hãy xác định vấn đề nằm ở máy, mạng hay tuyến kết nối tới Atlassian.

Atlassian cung cấp Git mirror công khai để kiểm tra đường truyền HTTPS:

```bash
git clone https://bitbucket.org/mirror/git.git
```

Quan sát dòng `Receiving objects` để xem tốc độ tải. Hướng dẫn Atlassian nêu khoảng **200 KiB/s trở lên** là mốc tham khảo tốt cho bài test này; đây không phải SLA hay cam kết tốc độ cho mọi repository, khu vực và thời điểm.

### Cô lập nguồn chậm

1. Chạy cùng lệnh trên một máy khác trong cùng mạng.
2. Chạy trên máy ban đầu qua hotspot hoặc mạng khác.
3. So sánh HTTPS và SSH.
4. Kiểm tra DNS, VPN, proxy, antivirus, Wi-Fi, cáp mạng và thiết bị trung gian.
5. Nếu chỉ một máy chậm, kiểm tra Git version/config, network adapter và credential helper.
6. Nếu toàn bộ mạng công ty chậm nhưng hotspot bình thường, chuyển log traceroute và kết quả TCP cho ISP/network team.

### Kiểm tra route

Windows:

```powershell
tracert bitbucket.org
pathping bitbucket.org
```

Linux/macOS:

```bash
traceroute bitbucket.org
```

Một hop không trả lời ICMP không đủ để kết luận đường truyền hỏng; đối chiếu với TCP 443/22 và kết quả Git thực tế.

Nguồn: [Troubleshooting Network Issues — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-network-issues/).

## 13. Nếu Cloud Status bình thường nhưng chỉ Git lỗi

Thực hiện theo thứ tự:

1. Xác nhận remote URL bằng `git remote -v`; che username/token nếu URL có credential.
2. Xác nhận host SSH là `ssh.bitbucket.org`, không phải hostname cũ.
3. Nếu HTTPS, kiểm tra API token và scope.
4. Nếu SSH, kiểm tra key, port 22 và alternate SSH port 443.
5. Kiểm tra Git URL rewrite (`url.*.insteadOf`) có đổi SSH sang HTTPS hoặc ngược lại ngoài ý muốn không.
6. Kiểm tra proxy và TLS inspection.
7. Chạy `git ls-remote <repository-url>` để kiểm tra đọc refs mà không clone toàn bộ repository.
8. Nếu lỗi vẫn còn, bật Git trace tạm thời và lưu output an toàn.

Ví dụ PowerShell:

```powershell
$env:GIT_TRACE = "1"
$env:GIT_CURL_VERBOSE = "1"

git ls-remote https://bitbucket.org/<workspace>/<repository>.git

Remove-Item Env:GIT_TRACE
Remove-Item Env:GIT_CURL_VERBOSE
```

Verbose trace có thể chứa hostname, đường dẫn, username, headers hoặc thông tin nhạy cảm. Không gửi log thô ra ticket công khai; phải rà soát và che dữ liệu trước khi chia sẻ.

## 14. Phân biệt Cloud với Data Center về trách nhiệm vận hành

| Hạng mục | Bitbucket Cloud | Bitbucket Data Center |
| --- | --- | --- |
| Hạ tầng ứng dụng | Atlassian vận hành | Khách hàng vận hành |
| Upgrade/maintenance nền tảng | Atlassian thực hiện | Admin lập kế hoạch và thực hiện |
| Status page | Atlassian công bố trạng thái service | Khách hàng tự xây monitoring/incident status |
| Database | Atlassian quản lý dịch vụ | Khách hàng/DBA quản lý database |
| Load balancer/reverse proxy | Atlassian quản lý nền tảng Cloud | Khách hàng cấu hình |
| DNS/SSL của public service | Atlassian quản lý dịch vụ; client vẫn có DNS/network path riêng | Khách hàng quản lý domain, proxy, certificate và trust |
| SSH/HTTPS endpoints | `ssh.bitbucket.org`, `bitbucket.org` | Hostname và port do tổ chức cấu hình |
| Cluster node/Hazelcast | Không truy cập quản trị node Cloud | Khách hàng quản lý nodes và node-to-node network |
| Logs/metrics | Cloud diagnostics và support tooling | Application, access, proxy, DB, OS và monitoring nội bộ |

Trang Bitbucket Cloud Status không phải health page của một instance Data Center riêng. Nếu Data Center nội bộ lỗi trong khi Cloud hoạt động, hãy kiểm tra hệ thống do tổ chức quản lý.

Nguồn: [Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/).

## 15. Kiểm tra health endpoint của Bitbucket Data Center

Atlassian cung cấp endpoint:

```text
<BITBUCKET_BASE_URL>/status
```

Trong cluster, hãy gửi request trực tiếp tới **từng application node**, không chỉ tới load balancer. Endpoint này giúp xác định ứng dụng trên node đã sẵn sàng nhận request hay chưa.

Ví dụ:

```bash
curl -i http://<node-hostname>:7990/status
```

Các trạng thái được Atlassian mô tả:

| Body/status | Ý nghĩa | Hành động |
| --- | --- | --- |
| `{"state":"RUNNING"}` / 200 | Node đang chạy và sẵn sàng nhận request | Tiếp tục kiểm tra Git/UI và dependency nếu vẫn lỗi |
| `{"state":"STARTING"}` / 503 | Node đang khởi động, chưa sẵn sàng | Chờ startup hoàn tất, xem application log |
| `{"state":"STOPPING"}` / 503 | Node đang shutdown | Kiểm tra maintenance hoặc service lifecycle |
| `{"state":"ERROR"}` / 500 | Ứng dụng ở trạng thái lỗi | Kiểm tra logs, DB và shared home |
| `{"state":"MAINTENANCE"}` / 200 | Ứng dụng đang maintenance, chưa phục vụ người dùng | Kiểm tra runbook maintenance; không chặn request cần thiết để thoát maintenance |
| Empty reply | Tomcat/Bitbucket quá bận hoặc không phản hồi | Kiểm tra thread/connections, node load và logs |

Health endpoint chỉ phản ánh trạng thái ứng dụng trên node tại thời điểm kiểm tra. Nó không thay thế việc kiểm tra database, shared home, load balancer, Hazelcast và Git operation.

Nguồn: [How to monitor if Bitbucket is up and running](https://support.atlassian.com/bitbucket-data-center/kb/how-to-monitor-if-bitbucket-server-is-up-and-running/).

## 16. Kiểm tra load balancer và port Data Center

Theo tài liệu cài đặt Bitbucket Data Center 11.0, các port thường gặp:

| Luồng | Port phía load balancer | Port phía node | Giao thức/chế độ |
| --- | ---: | ---: | --- |
| HTTP | 80 | 7990 | HTTP |
| HTTPS | 443 | 7990 | HTTP tới node khi TLS terminate tại LB |
| SSH Git | 7999 | 7999 | TCP |
| Hazelcast node-to-node | — | 5701 | TCP/UDP theo cấu hình cluster |
| Database | — | Theo DB vendor/config | TCP |

### Những điều cần kiểm tra

- Load balancer có listener HTTP/HTTPS/SSH đúng không?
- Health check có gọi `/status` trực tiếp từng node không?
- Node không healthy có bị loại khỏi pool không?
- Sticky session có dùng cookie `BITBUCKETSESSIONID` theo tài liệu 11.0 không?
- HTTPS certificate và TLS termination có đúng không?
- SSH listener có được forward TCP tới port 7999 không?
- Các node có kết nối được với nhau qua port Hazelcast 5701 không?
- Firewall có cho phép node-to-node và node-to-database traffic không?

Port 5701 dành cho cluster communication, không phải port client Git. Không mở port này ra Internet hoặc mạng người dùng.

### Lệnh kiểm tra Windows

```powershell
Test-NetConnection <bitbucket-lb> -Port 443
Test-NetConnection <bitbucket-lb> -Port 7999
Test-NetConnection <node-1> -Port 7990
Test-NetConnection <node-2> -Port 7990
Test-NetConnection <node-1> -Port 5701
Test-NetConnection <db-host> -Port <db-port>
```

Lệnh test TCP chỉ xác nhận khả năng mở kết nối tới port; nó không chứng minh ứng dụng, authentication hay Git operation hoạt động.

Nguồn: [Install Bitbucket Data Center 11.0 — Load balancer](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html), [Which ports does Bitbucket Data Center listen on?](https://support.atlassian.com/bitbucket-data-center/kb/which-ports-does-bitbucket-server-listen-on-and-what-are-they-used-for/).

## 17. Data Center: lỗi HTTP/HTTPS qua reverse proxy

Một số triệu chứng:

- UI trả 502/503/504.
- Browser nhận 499.
- Git clone qua HTTPS timeout nhưng SSH vẫn chạy.
- Lỗi tạm biến mất sau restart rồi tái diễn.
- Proxy log ghi `upstream timed out`, `no live upstreams` hoặc `connection reset`.

### Cách khoanh vùng

1. Gọi `/status` trực tiếp từng node.
2. So sánh request qua load balancer với request tới node.
3. Đọc access/error log của proxy và `atlassian-bitbucket-access.log`.
4. Đối chiếu request timestamp, upstream node, response time và số kết nối đồng thời.
5. Kiểm tra load balancer có đánh dấu node healthy sai không.
6. Kiểm tra CPU, memory, thread pool, database latency và shared home latency.
7. Kiểm tra CI/CD có polling liên tục REST API hoặc `Jenkinsfile` không.

Atlassian ghi nhận một số trường hợp 502/503/504/499 phát sinh do số kết nối đồng thời cao; CI/CD polling có thể tạo tải lớn. Khi phù hợp, chuyển sang webhook hoặc integration notification thay cho polling liên tục, đồng thời xem xét rate limiting cho REST API.

Không tăng timeout hoặc restart node chỉ để che triệu chứng trước khi kiểm tra upstream latency và request volume.

Nguồn: [HTTP timeouts and errors 502, 503, 504, 499 with Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/http-timeouts-and-errors-502-503-504-499-logged-by-reverse-proxy-with-bitbucket-data-center/).

## 18. Data Center: lỗi SSH Git sau migration hoặc upgrade

Triệu chứng thường gặp:

```text
ssh: connect to host <bitbucket-host> port 7999: Connection refused
fatal: Could not read from remote repository.
```

Các bước kiểm tra:

1. Xác nhận SSH access đã được bật trong Bitbucket.
2. Xác nhận clone URL dùng đúng SSH hostname và port do instance công bố.
3. Kiểm tra từ client tới port SSH công khai của load balancer.
4. Kiểm tra load balancer có TCP forwarding từ public port tới node port 7999.
5. Kiểm tra reverse proxy có nằm trên hostname SSH hay chỉ proxy HTTP/HTTPS.
6. Xác nhận SSH base URL trong Bitbucket khớp topology thực tế.
7. Dùng `ssh -vvv` để biết kết nối dừng ở DNS, TCP handshake hay public-key authentication.

Ví dụ:

```bash
ssh -vvv -p 7999 git@bitbucket.example.internal
```

Nếu load balancer nhận SSH ở port 22 rồi forward tới 7999, kiểm tra rule đó trên load balancer. Nếu TCP bị từ chối ngay tại public port, không nên bắt đầu bằng việc đổi SSH key.

Nguồn: [Connection refused after migrating or upgrading Bitbucket](https://support.atlassian.com/bitbucket-data-center/kb/connection-refused-error-upon-running-git-ssh-operations-after-migrating-or-upgrading-bitbucket/), [Enable SSH access to Git repositories](https://confluence.atlassian.com/bitbucketserver/ssh-access-776640358.html).

## 19. Data Center: cluster node không thấy nhau

Nếu một node biến mất khỏi trang Clustering hoặc các node thấy những membership khác nhau, kiểm tra:

- Service Bitbucket trên từng node có đang chạy không?
- Node có phân giải hostname/IP của các node khác nhất quán không?
- Port Hazelcast 5701 có được phép hai chiều giữa các node không?
- Firewall hoặc security group có thay đổi không?
- `hazelcast.network.multicast` hay `hazelcast.network.tcpip` được cấu hình đúng topology không?
- Các node có dùng cùng cluster name và shared home không?
- Đồng hồ hệ thống các node có được đồng bộ không?

Không đồng thời bật multicast và TCP/IP discovery nếu cấu hình không yêu cầu; làm theo hướng dẫn version đang chạy.

Nếu mỗi node chỉ nhìn thấy chính nó hoặc một phần cluster, có thể xảy ra split-brain. Tránh restart đồng loạt hoặc thay cluster config khi chưa xác định node membership và tình trạng shared home.

Nguồn: [One or more Bitbucket Data Center nodes does not start successfully](https://support.atlassian.com/bitbucket-data-center/kb/one-or-more-bitbucket-data-center-nodes-does-not-start-successfully/), [Recover missing node caused by split-brain](https://support.atlassian.com/bitbucket-data-center/kb/recover-missing-node-caused-by-split-brain-in-bitbucket-data-center/).

## 20. Data Center: lỗi database hoặc shared home

Nếu UI báo database không truy cập được hoặc nhiều chức năng lỗi cùng lúc:

### Database

- Kiểm tra DB service đang chạy.
- Xác nhận hostname/port trong `bitbucket.properties`.
- Kiểm tra DNS và TCP từ từng application node tới database.
- Kiểm tra connection limit, pool exhaustion, TLS, credentials và DB maintenance.
- Đối chiếu DB logs với Bitbucket logs cùng timestamp.
- Nhờ DBA kiểm tra replication/failover nếu dùng database cluster.

### Shared home

- Xác nhận shared home mount đang hoạt động trên mọi application node.
- Kiểm tra mount path, permissions, owner/group và latency.
- Kiểm tra NFS/storage server, network route và filesystem capacity.
- So sánh cùng một file/path từ các node để phát hiện mount khác nhau.
- Nếu dùng Mesh, kiểm tra riêng kết nối và storage của Mesh nodes.

Ping database host thành công không chứng minh port database mở hoặc DB nhận kết nối. Dùng TCP test tới đúng database port và kiểm tra log của database service.

Nguồn: [Database is not accessible — Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/when-attempting-to-access-the-url-for-bitbucket-data-center-through-a-browser-an-error-stating-the-database-as-currently-configured-is-not-accessible/).

## 21. Phân biệt lỗi quyền với lỗi kết nối

Một số thông báo như `repository not found`, `could not read from remote repository`, 401 hoặc 403 có thể khiến người dùng nghĩ server đang down.

| Bằng chứng | Khả năng |
| --- | --- |
| DNS không resolve hoặc TCP timeout | Mạng, DNS, firewall hoặc host không phản hồi |
| TCP/TLS thành công, HTTP 401 | Credential không hợp lệ hoặc hết hạn |
| HTTP 403 | Đã tới dịch vụ nhưng không được phép theo policy/permission |
| HTTP 404 / repository not found | URL sai, repo không tồn tại hoặc user không có quyền xem |
| SSH `Permission denied (publickey)` | SSH key không được nhận diện hoặc sai account |
| Git push bị từ chối nhưng fetch thành công | Thiếu write permission, branch restriction hoặc merge policy |
| UI mở được nhưng API 429 | Rate limit hoặc request volume |
| Data Center `/status` RUNNING nhưng một repo không clone được | Repository permission, Git storage, LFS, hook hoặc repo-specific issue |

Luôn kiểm tra kết nối trước, rồi mới xác minh authentication và permission. Không yêu cầu người dùng gửi password, API token hoặc private key để chẩn đoán.

## 22. Runbook tổng quát: Cloud hay client/network?

Khi nhận ticket “Bitbucket Cloud không truy cập được”:

### Bước 1 — Xác nhận service

- Mở Bitbucket Cloud Status.
- Kiểm tra đúng component và incident window.
- Đọc incident history và thông báo maintenance.
- Nếu có incident tương ứng, ghi nhận incident ID và theo dõi cập nhật.

### Bước 2 — Xác nhận phạm vi

- Hỏi có bao nhiêu người bị ảnh hưởng.
- Thử máy khác cùng mạng.
- Thử cùng máy qua mạng khác.
- Thử UI, Git HTTPS, Git SSH và API theo chức năng bị lỗi.

### Bước 3 — Kiểm tra client/network

- DNS và TCP 443/22.
- Proxy, VPN, firewall, IPv4/IPv6.
- TLS certificate/inspection.
- Git remote URL, URL rewrite và credential helper.
- SSH hostname và port hiện hành.
- API token, scope và permission nếu kết nối đã thành công.

### Bước 4 — Kết luận và chuyển đúng nhóm

- Cloud incident: cập nhật người dùng và theo dõi Atlassian.
- Mạng công ty: chuyển Network/ISP với timestamp, DNS, TCP và traceroute.
- Máy khách: chuyển Desktop/Developer Support với Git trace đã làm sạch.
- Authentication/permission: chuyển Workspace/Repository admin.
- Nếu không thể phân loại: gửi Atlassian Support bộ dữ liệu đã che secrets.

## 23. Runbook tổng quát: Data Center nội bộ không truy cập được

Khi nhận ticket “Bitbucket Data Center down”:

1. Xác nhận có phải toàn bộ người dùng hay chỉ một nhóm/VPN/site.
2. Kiểm tra DNS nội bộ và TCP tới load balancer.
3. Kiểm tra load balancer health pool và certificate.
4. Gọi `/status` trực tiếp từng application node.
5. Kiểm tra application service, startup/shutdown và `atlassian-bitbucket.log`.
6. Kiểm tra `atlassian-bitbucket-access.log` và reverse proxy error log.
7. Kiểm tra database, shared home, Mesh, search và cluster membership.
8. Kiểm tra port 5701 giữa nodes và port DB từ nodes.
9. Xác định node nào lỗi, request nào lỗi và thời điểm bắt đầu.
10. Chỉ restart/failover khi runbook vận hành và owner phê duyệt; ghi nhận tác động tới dữ liệu và cluster.

Nếu chỉ một node unhealthy, loại node đó khỏi load balancer theo health policy đã kiểm thử rồi điều tra riêng. Không tắt toàn cluster chỉ vì một node mất kết nối.

## 24. Tình huống thực hành 1: Cloud Status bình thường nhưng văn phòng không clone được

**Bối cảnh:** Developer ở văn phòng A không clone được Bitbucket Cloud qua SSH. Đồng nghiệp dùng hotspot vẫn clone được. Bitbucket Cloud Status báo Git via SSH Operational.

### Điều tra

1. Xác nhận remote URL dùng `ssh.bitbucket.org`, không dùng hostname cũ `bitbucket.org`.
2. Chạy `Test-NetConnection ssh.bitbucket.org -Port 22`.
3. Chạy `ssh -vvvT git@ssh.bitbucket.org`.
4. Thử `ssh -4T` và `ssh -6T` để phân biệt IPv4/IPv6.
5. Nếu port 22 bị chặn, thử `altssh.bitbucket.org:443`.
6. So sánh kết quả qua hotspot.
7. Nhờ network team kiểm tra firewall, proxy và route của văn phòng A.

**Kết luận mong đợi:** Nếu hotspot hoạt động, Cloud status không có incident và văn phòng A chặn port 22, nguyên nhân nằm ở network path. Có thể dùng alternate SSH 443 theo policy hoặc yêu cầu network team cho phép port 22.

## 25. Tình huống thực hành 2: Data Center UI trả 502 nhưng SSH vẫn hoạt động

**Bối cảnh:** Người dùng không mở được PR page; reverse proxy ghi 502/504. Git clone qua SSH vẫn thành công.

### Điều tra

1. Gọi `/status` từng node qua HTTP port 7990.
2. Kiểm tra node có bị load balancer loại nhầm không.
3. Đọc Nginx/Apache upstream timeout và `no live upstreams`.
4. Đối chiếu access log để xem request nào chậm.
5. Kiểm tra số HTTP request đồng thời và REST polling từ CI.
6. Kiểm tra CPU, memory, thread pools, DB latency và shared home latency.
7. Thử request trực tiếp tới node healthy để so sánh với URL load balancer.

**Kết luận mong đợi:** Nếu node trực tiếp trả lời bình thường nhưng qua proxy lỗi, kiểm tra LB/proxy. Nếu node cũng chậm, tiếp tục điều tra tài nguyên, DB và request volume.

## 26. Bài thực hành 3: Sau upgrade Data Center, SSH clone bị Connection refused

**Bối cảnh:** UI Data Center hoạt động nhưng mọi SSH clone đều lỗi ngay tại port 22.

### Điều tra

1. Lấy SSH clone URL từ trang repository.
2. Chạy `Test-NetConnection <public-host> -Port 22`.
3. Chạy `Test-NetConnection <public-host> -Port 7999`.
4. Kiểm tra load balancer có forward TCP 22 tới 7999 không.
5. Kiểm tra SSH service/port trên Bitbucket node.
6. Kiểm tra SSH base URL và proxy topology.
7. Đối chiếu thay đổi load balancer trong maintenance record.

**Kết luận mong đợi:** Nếu client kết nối được public host nhưng LB không forward tới port 7999, lỗi nằm ở TCP forwarding; thay SSH key không giải quyết được.

## 27. Câu hỏi tự kiểm tra

1. Bitbucket Cloud Status khác monitoring của Data Center như thế nào?
2. Vì sao cần kiểm tra component Git SSH thay vì chỉ trạng thái Website?
3. `All Systems Operational` có chứng minh ISP của người dùng đang hoạt động tốt không?
4. Làm thế nào phân biệt lỗi một máy với lỗi mạng công ty?
5. Vì sao nên thử cùng thao tác trên hotspot?
6. Cloud SSH dùng hostname nào sau thay đổi tháng 12/2026?
7. Nếu port 22 bị chặn, Atlassian cung cấp alternate SSH host/port nào?
8. App passwords còn được dùng cho Git HTTPS Cloud sau ngày 09/06/2026 không?
9. HTTP 401/403 khác TCP timeout như thế nào?
10. Data Center `/status` trả `RUNNING` có nghĩa gì?
11. Vì sao phải gọi `/status` trực tiếp từng node trong cluster?
12. Load balancer thường forward HTTP/HTTPS tới port nào trên Bitbucket node?
13. Port 7999 và 5701 dùng cho việc gì?
14. Vì sao không mở port 5701 ra mạng người dùng?
15. HTTP 502/503/504 qua reverse proxy cần kiểm tra thành phần nào?
16. Nếu SSH hoạt động nhưng HTTPS timeout, nên kiểm tra gì trước?
17. Nếu Cloud UI mở được nhưng Git push bị 403, cần kiểm tra gì?
18. Khi nào cần chuyển ticket cho DBA?
19. Vì sao không được ghim IP Cloud lấy từ một lần `nslookup`?
20. Khi nào có thể kết luận lỗi nằm ở Atlassian Cloud?

**Gợi ý:** (1) Cloud có status do Atlassian công bố; DC cần monitoring nội bộ; (2) component có thể bị lỗi độc lập; (3) không; (4) so sánh máy/mạng; (5) tách mạng văn phòng khỏi client; (6) `ssh.bitbucket.org`; (7) `altssh.bitbucket.org:443`; (8) không; (9) 401/403 là HTTP response, TCP timeout là chưa thiết lập/hoàn tất kết nối; (10) node sẵn sàng nhận request; (11) LB có thể che lỗi node riêng; (12) 7990; (13) 7999 là SSH, 5701 là cluster communication; (14) đây là luồng nội bộ; (15) proxy, LB, node, request concurrency và dependencies; (16) proxy/HTTP listener; (17) token, write permission, branch restriction; (18) DB connection/availability/latency; (19) IP có thể thay đổi; (20) có incident tương ứng và nhiều user/network bị ảnh hưởng, sau khi loại trừ đường truyền cục bộ.

## 28. Checklist đóng sự cố

### Cloud

- [ ] Đã kiểm tra Bitbucket Cloud Status và đúng component.
- [ ] Đã xem incident history và thời gian ảnh hưởng.
- [ ] Đã xác định số người dùng, máy và mạng bị ảnh hưởng.
- [ ] Đã kiểm tra DNS, TCP, TLS và proxy.
- [ ] Đã thử HTTPS và SSH riêng biệt.
- [ ] SSH dùng hostname `ssh.bitbucket.org`.
- [ ] Đã kiểm tra port 22 hoặc alternate SSH port 443.
- [ ] Đã kiểm tra IPv4/IPv6 nếu có dấu hiệu route lỗi.
- [ ] HTTPS Git dùng API token và scope phù hợp.
- [ ] Đã kiểm tra credential cache, remote URL và Git rewrite.
- [ ] IP/domain allowlist lấy từ nguồn Atlassian hiện hành.
- [ ] Log đã được làm sạch trước khi chia sẻ.

### Data Center

- [ ] Đã xác định phạm vi người dùng/site/node.
- [ ] Đã kiểm tra DNS nội bộ, VPN và TCP tới LB.
- [ ] Đã kiểm tra certificate, reverse proxy và LB.
- [ ] Đã gọi `/status` trực tiếp từng application node.
- [ ] Đã kiểm tra HTTP 7990, HTTPS 443 và SSH 7999 theo topology.
- [ ] Đã kiểm tra port 5701 giữa các cluster nodes.
- [ ] Đã kiểm tra database connection và shared home.
- [ ] Đã đối chiếu application, access và proxy logs.
- [ ] Đã kiểm tra node membership và split-brain nếu có.
- [ ] Đã xác định root cause trước restart/failover.
- [ ] Đã ghi lại thay đổi và kết quả sau khắc phục.

## 29. Tài liệu Atlassian tham khảo

1. [Atlassian Bitbucket Status](https://bitbucket.status.atlassian.com/) — component status, incidents và maintenance của Bitbucket Cloud.
2. [Atlassian Status hub](https://status.atlassian.com/) — danh sách trạng thái dịch vụ Atlassian.
3. [Bitbucket Status incident history](https://bitbucket.status.atlassian.com/history) — lịch sử sự cố và thời gian ảnh hưởng.
4. [Troubleshooting Network Issues — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/kb/troubleshooting-network-issues/) — Git mirror, network isolation, DNS, route và performance.
5. [Port 22 is blocked on local network](https://support.atlassian.com/bitbucket-cloud/kb/port-22-is-blocked-on-local-network/) — alternate SSH `altssh.bitbucket.org:443`.
6. [Bitbucket Cloud complains “Network is down”](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-complains-network-is-down-and-cannot-operate-commands-via-ssh/) — chẩn đoán IPv6 và SSH.
7. [SSH hostname change notice](https://support.atlassian.com/bamboo/kb/prepare-bamboo-data-center-repositories-for-bitbucket-cloud-ssh-hostname-change/) — thay đổi từ hostname SSH cũ sang `ssh.bitbucket.org`.
8. [Using API tokens](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/) — xác thực Git HTTPS và token scopes.
9. [IP addresses and domains to allowlist](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/) — hostname, IP ranges, Pipelines và webhook delivery.
10. [Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/) — khác biệt trách nhiệm quản trị.
11. [Install Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html) — load balancer, sticky sessions, port và cluster setup.
12. [How to monitor if Bitbucket is up and running](https://support.atlassian.com/bitbucket-data-center/kb/how-to-monitor-if-bitbucket-server-is-up-and-running/) — `/status` và health state.
13. [HTTP timeouts and errors 502, 503, 504, 499](https://support.atlassian.com/bitbucket-data-center/kb/http-timeouts-and-errors-502-503-504-499-logged-by-reverse-proxy-with-bitbucket-data-center/) — reverse proxy, request concurrency và polling.
14. [Connection refused after migrating or upgrading Bitbucket](https://support.atlassian.com/bitbucket-data-center/kb/connection-refused-error-upon-running-git-ssh-operations-after-migrating-or-upgrading-bitbucket/) — SSH, firewall và load balancer forwarding.
15. [One or more Bitbucket Data Center nodes does not start successfully](https://support.atlassian.com/bitbucket-data-center/kb/one-or-more-bitbucket-data-center-nodes-does-not-start-successfully/) — cluster connectivity và Hazelcast.
16. [Database is not accessible](https://support.atlassian.com/bitbucket-data-center/kb/when-attempting-to-access-the-url-for-bitbucket-data-center-through-a-browser-an-error-stating-the-database-as-currently-configured-is-not-accessible/) — kiểm tra kết nối database.

## Tổng kết

Để phân biệt sự cố Cloud, lỗi mạng và lỗi Data Center, hãy bắt đầu từ **phạm vi ảnh hưởng**, sau đó lần theo đường kết nối. Với Cloud, kiểm tra đúng component trên Bitbucket Status rồi cô lập máy khách, DNS, proxy, firewall, IPv4/IPv6, SSH và API token. Với Data Center, kiểm tra health endpoint từng node, load balancer, reverse proxy, các port HTTP/HTTPS/SSH, cluster communication, database và shared home. Chỉ kết luận nguyên nhân sau khi có bằng chứng từ nhiều lớp; ghi lại timestamp, hostname, port, HTTP status và log đã làm sạch để chuyển đúng nhóm phụ trách.
