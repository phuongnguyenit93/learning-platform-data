# Sử dụng kiểm soát truy cập mạng theo tính năng của gói hoặc bản triển khai trong Bitbucket

Một repository có quyền **Private** chưa chắc đã đáp ứng yêu cầu: “chỉ được đọc mã nguồn từ mạng công ty”. Tương tự, một bước Bitbucket Pipelines chạy thành công không đồng nghĩa kết nối từ build tới hệ thống nội bộ đã được kiểm soát an toàn. **Kiểm soát truy cập mạng** phải được chọn theo **chiều kết nối**, **đối tượng cần bảo vệ**, **gói Bitbucket Cloud** hoặc **kiến trúc Bitbucket Data Center**.

Bài thuộc chương **Bảo mật** của mô-đun **COLLABORATION_BITBUCKET**. Mục tiêu là giúp nhóm giữ an toàn mã nguồn và dữ liệu trong workspace, repository, Git, pull request, code review, Pipelines, webhook, runner và triển khai, đồng thời tránh nhầm **IP allowlist** với xác thực người dùng, quyền repository hay bảo vệ một môi trường production.

> **Phạm vi:** Bitbucket **Cloud** và Bitbucket **Data Center** là hai cách triển khai khác nhau. Tính năng, vị trí thiết lập, quyền và giá gói có thể thay đổi. Bài tham khảo tài liệu Atlassian chính thức vào tháng 12/2026; trước khi áp dụng thật, quản trị viên phải kiểm tra phiên bản và gói đang dùng. Toàn bộ IP trong ví dụ sử dụng dải **dành riêng cho tài liệu** (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`), **không phải địa chỉ cần allowlist của Atlassian hay tổ chức**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **inbound/outbound**, **IP allowlist**, firewall egress, reverse proxy, VPN và kiểm soát theo danh tính.
2. Xác định Bitbucket Cloud **Premium** hỗ trợ điều kiện IP tại **Workspace Access controls**, trong khi Free/Standard không có đúng tính năng này.
3. Hiểu IP allowlisting của Cloud giới hạn **nội dung riêng tư** và các thao tác Git tương ứng; không tuyên bố toàn bộ metadata đều bị ẩn.
4. Thiết kế danh sách **public IP/CIDR IPv4, IPv6** cho người dùng qua văn phòng/VPN/NAT.
5. Triển khai theo từng giai đoạn, có kiểm thử và **phương án khôi phục quyền quản trị** để tránh tự khóa.
6. Phân biệt **Cloud workspace access allowlist** với **địa chỉ IP đầu ra của cloud Pipelines** khi gọi API nội bộ.
7. Dùng `size: 4x` trở lên kèm `runtime.cloud.atlassian-ip-ranges: true` khi cần dải IP đầu ra hẹp hơn cho cloud-hosted Pipelines và gói hỗ trợ.
8. Hiểu khi nào dùng **self-hosted runner** có mạng riêng thay cho mở rộng firewall để nhận IP cloud.
9. Phân biệt allowlist cho **webhook receiver**, **corporate firewall** và **Bitbucket Data Center Websudo**.
10. Chẩn đoán 403, lỗi SSH/HTTPS, IPv4/IPv6 không khớp, VPN/NAT, proxy, runner và thay đổi IP.
11. Kết hợp network restriction với **2SV/MFA, quyền tối thiểu, token scopes, OIDC và log/audit**.
12. Viết phương án cấu hình an toàn, kiểm chứng âm/dương và rollback mà không yêu cầu tắt bảo vệ để “chạy cho được”.

## 2. Xác định đang bảo vệ luồng kết nối nào

Trước khi cấu hình, hãy viết câu đầy đủ: **“Ai hoặc hệ thống nào, từ mạng nào, truy cập tài nguyên nào, theo giao thức nào?”**

| Luồng | Nơi bắt đầu | Đích | Cơ chế kiểm soát thường dùng |
| --- | --- | --- | --- |
| **A. Người dùng → Bitbucket Cloud** | Laptop qua văn phòng/VPN/Internet | Source/private repo, Git HTTPS/SSH, một phần nội dung riêng tư | **Bitbucket Cloud Premium IP allowlisting**, quyền repo, 2SV. |
| **B. Máy chủ công ty → Bitbucket Cloud** | Build server, bastion, runner | `bitbucket.org`, `api.bitbucket.org`, Git endpoints | **Corporate firewall outbound allowlist** theo domain/IP cập nhật của Atlassian, proxy và auth. |
| **C. Cloud Pipelines → hệ thống công ty** | Container build do Atlassian chạy | Registry, server staging, API triển khai | **Firewall inbound tại hệ thống đích**, dải IP Pipelines phù hợp, OAuth/OIDC/mTLS. |
| **D. Self-hosted runner → tài nguyên nội bộ** | Runner trong VPC/VPN/DMZ | Database, registry, deployment API | Network segmentation, runner permissions, service identity, egress NAT. |
| **E. Bitbucket webhook → receiver** | Hạ tầng gửi webhook của Bitbucket | HTTPS receiver của tổ chức | Danh sách **Outgoing Connections** Atlassian, xác minh HMAC, gateway/rate limits. |
| **F. Người dùng → Bitbucket Data Center** | Văn phòng/VPN/Internet | Máy chủ Bitbucket tự quản lý | Firewall, VPN, reverse proxy/WAF và chính sách DC; allowlist **Websudo** chỉ bảo vệ chức năng quản trị nhạy cảm. |

**Đây là sáu chính sách khác nhau.** Thêm IP của Pipelines vào **Workspace Access controls** không đồng nghĩa đã cho Pipelines đi qua firewall của database. Thêm IP người dùng vào firewall nội bộ không đồng nghĩa Bitbucket Cloud Premium đã bật allowlist.

### Sơ đồ đường đi

```mermaid
flowchart TD
    U["Developer qua VPN / NAT"] -->|"A: HTTPS / SSH"| B["Bitbucket Cloud private repository"]
    C["Máy build / runner công ty"] -->|"B: outbound firewall"| B
    B --> P["Pipelines cloud-hosted"]
    P -->|"C: outbound IP → inbound firewall"| S["Registry / Staging API nội bộ"]
    R["Self-hosted runner trong VPC"] -->|"D: private routing"| S
    B -->|"E: webhook outbound"| H["Webhook receiver + HMAC"]
    V["Developer / Admin"] -->|"F: reverse proxy / VPN"| DC["Bitbucket Data Center"]
    DC --> W["Websudo admin allowlist"]
```

## 3. Ma trận theo sản phẩm, gói và khả năng

| Bối cảnh | Có sẵn điều gì? | Phụ thuộc / phạm vi |
| --- | --- | --- |
| **Bitbucket Cloud Free** | Repository privacy, permission, cơ chế đăng nhập và 2SV theo khả năng của người dùng. | **Không có** cấu hình Premium workspace IP allowlisting cho private content. |
| **Bitbucket Cloud Standard** | Những kiểm soát thông thường và Pipelines theo gói. | **Không có** Premium Access controls IP allowlisting; Cloud Pipelines cỡ 4x trở lên có thể khả dụng theo gói. |
| **Bitbucket Cloud Premium** | **Access controls**: yêu cầu 2SV và **restrict access to certain IP addresses** với private content; chính sách kiểm soát khác theo gói. | Phải bật/cấu hình theo workspace hoặc trường hợp nội dung cá nhân phù hợp; không áp dụng như tường lửa toàn Internet. |
| **Cloud Pipelines cloud-hosted** | Cấu hình nguồn IP đầu ra qua `runtime.cloud.atlassian-ip-ranges`. | Dải hẹp hơn yêu cầu **step 4x trở lên**; không khả dụng với 1x/2x; kế hoạch gói phải hỗ trợ size. |
| **Cloud Pipelines self-hosted runner** | Runner trên hạ tầng do tổ chức quản lý. | Luồng mạng và IP đi ra phụ thuộc **host/VPC/NAT/VPN**, không mặc định sử dụng pool IP của Atlassian cloud runners. |
| **Bitbucket Data Center (self-managed)** | Quản trị hạ tầng mạng của instance; **Websudo IP allowlist** trong các bản DC hỗ trợ. | Cơ chế Websudo chỉ giới hạn **yêu cầu nâng quyền quản trị**, không thay thế firewall cho toàn bộ Git/Web/API. |

Đừng suy diễn “Premium IP allowlisting” đồng nghĩa IP filter cho **mọi** endpoint, public content, tất cả integration hoặc dữ liệu đã được tải xuống. Phạm vi cụ thể phải dựa vào tài liệu sản phẩm và kiểm thử.

### Khi không có Cloud Premium

Nhóm vẫn có thể dùng repository **Private**, phân quyền theo nhóm, 2SV, token ngắn hạn, branch restrictions, merge checks và chính sách truy cập mạng **ở lớp client/corporate firewall/VPN**. Tuy nhiên, firewall của chính công ty **không thể buộc Bitbucket Cloud từ chối** một người có credential khi họ kết nối từ mạng khác mà Cloud workspace không có chính sách IP tương ứng.

## 4. Cloud Premium: workspace IP allowlisting bảo vệ gì?

Atlassian xác nhận **Access controls là tính năng Premium** cho nội dung **private** trong workspace. Quản trị viên có thể yêu cầu 2SV và hạn chế người dùng truy cập từ **các địa chỉ IP cho phép**.

### Phạm vi được nêu rõ

- **Repository source code và dữ liệu Git** của repository private có thể bị hạn chế theo IP.
- Người ngoài allowlist có thể không xem được nội dung nguồn, **clone**, **pull** hay **push** repository private.
- Cơ chế này áp dụng cho **private repositories và snippets** phù hợp, **không phải công cụ hạn chế public content**.
- **Metadata** như tên repository, tiêu đề PR hoặc bình luận **không nhất thiết** thuộc cùng giới hạn; không quảng bá IP allowlist là “ẩn mọi thông tin repo”.
- IP allowlist **không cấp quyền**. Người ở IP được cho phép vẫn cần tài khoản/credential hợp lệ và quyền đọc/ghi tương ứng.
- Người ngoài allowlist đã có bản clone local trước đó vẫn giữ được dữ liệu local; chính sách mới không tự thu hồi những bản sao ấy.

### Vị trí giao diện Cloud

Theo hướng dẫn Atlassian:

1. Mở avatar → chọn **workspace**.
2. Chọn biểu tượng **Settings** → **Workspace settings**.
3. Trong menu trái, chọn **Access Management → Access controls**.
4. Bật **Restrict access to certain IP addresses**.
5. Chọn **Add or remove IP addresses**.
6. Nhập các **public IP** hoặc **CIDR ranges** đã được nhóm mạng xác minh.
7. Chọn **Save**, sau đó **Update** để lưu chính sách.

Chỉ quản trị viên được phân quyền mới nên thao tác. Đường đi UI có thể được thay đổi; nếu không thấy tùy chọn, kiểm tra gói, role và workspace trước khi kết luận tính năng đã bị xóa.

## 5. IP, CIDR, VPN, NAT và IPv6

### Địa chỉ mà Bitbucket nhìn thấy khác địa chỉ máy

Một laptop có thể dùng địa chỉ riêng như `10.x.x.x`, nhưng Bitbucket Cloud ở Internet nhìn thấy **địa chỉ IP công khai sau NAT, VPN hoặc proxy**, không phải IP trong card mạng. Nếu người dùng đang truy cập qua VPN split tunnel, đường tới Bitbucket có thể **không đi qua VPN gateway**.

| Người dùng | Đường đi giả định | Public source IP nhìn từ Internet | Cần lưu ý |
| --- | --- | --- | --- |
| Alice tại văn phòng | Corporate NAT | `203.0.113.10` | IP này chỉ là ví dụ. |
| Bob làm việc từ xa, full-tunnel VPN | VPN egress | `203.0.113.20` | Phải xác minh khi VPN hoạt động. |
| Carol làm việc từ xa, split-tunnel VPN | ISP trực tiếp | `198.51.100.70` | Không trùng VPN egress dù đã bật VPN. |
| Dev dùng IPv6 | ISP IPv6 | `2001:db8:1234::20` | Nếu chỉ allowlist IPv4 vẫn có thể bị chặn. |
| Build runner công ty | Egress NAT riêng | `203.0.113.30` | Không mặc nhiên chung IP với laptop. |

### Giá trị được Cloud hỗ trợ

- **IPv4 đơn lẻ:** ví dụ `203.0.113.10`.
- **IPv6 đơn lẻ:** ví dụ `2001:db8:1234::20`.
- **IPv4 CIDR:** ví dụ `203.0.113.0/28`.
- **IPv6 CIDR:** ví dụ `2001:db8:1234::/64`.

**CIDR càng rộng càng cho phép nhiều địa chỉ.** Một subnet `/24` IPv4 rộng hơn `/28`. Không thêm `0.0.0.0/0` hay `::/0` để “sửa 403”: cách đó tương đương cho phép gần như mọi nơi cho một họ IP và làm mất ý nghĩa hạn chế.

### Kiểm tra public source IP đúng cách

Trên một máy sandbox/được phép, người vận hành có thể dùng dịch vụ kiểm tra IP của tổ chức hoặc công cụ đã được phê duyệt:

```bash
# Chỉ đọc. Dịch vụ kiểm tra IP là bên ngoài: phải được tổ chức cho phép.
curl --fail --silent --show-error https://checkip.amazonaws.com/
```

Kết quả phản ánh **một đường kết nối tại thời điểm đó**, thường là IPv4 nếu dịch vụ/route trả IPv4. Với sự cố dual-stack, phải **đối chiếu cả đường IPv4 và IPv6** nếu có. Không sử dụng địa chỉ tài liệu ở trên làm IP thực để allowlist.

## 6. Triển khai Cloud allowlist an toàn, tránh khóa cả nhóm

IP allowlisting là thay đổi **có thể làm gián đoạn Git push/pull và hoạt động CI tích hợp**. Không nên bật đột ngột chỉ với IP laptop của một quản trị viên.

### Trước khi thay đổi

1. Lập danh sách **địa điểm và phương thức truy cập**: văn phòng, VPN, máy build, proxy egress, người trực on-call và thiết bị cần hỗ trợ.
2. Xác minh **public source IP/CIDR** do nhóm mạng cấp, cả IPv4 và IPv6.
3. Xác định **workspace admins** và cách phối hợp khôi phục khi bị khóa.
4. Lập **change ticket**, người phê duyệt, thông báo giờ bảo trì và đường liên lạc ngoài Bitbucket.
5. Chuẩn bị kiểm thử **cho phép** (trong mạng) và **từ chối** (ngoài mạng) trên private repo sandbox.
6. Kiểm kê các tích hợp sử dụng Git/API: IDE, CI ngoài, runners, bots, ứng dụng Jira/Slack và automation.
7. Bảo đảm phương án rollback/disable qua quy trình admin Atlassian khi cần; không chỉ có một người hay một đường mạng.

### Thực hiện theo pha

- **Pha 1:** Kiểm tra quyền hiện tại, bản ghi public IP từ nhiều địa điểm và rủi ro của từng integration.
- **Pha 2:** Nhập allowlist đã duyệt, chọn Save/Update theo UI.
- **Pha 3:** Test web và Git HTTPS/SSH với người dùng có quyền hợp lệ ở IP được phép.
- **Pha 4:** Test từ một IP **không** được phép: truy cập nội dung private và Git phải bị từ chối theo phạm vi sản phẩm.
- **Pha 5:** Đối chiếu các service accounts/automation, theo dõi 403 và workflow đang chạy.
- **Pha 6:** Cập nhật runbook, danh sách owner và lịch rà soát các dải IP.

**Không dùng public repository để test chặn IP:** theo Atlassian, Access controls không quản lý public content. Một phép thử public repo thành công từ IP ngoài danh sách **không chứng minh** chính sách private repo sai.

### Cơ chế khôi phục dành cho admin

Atlassian mô tả một **admin fallback** khi workspace admin bị chặn bởi IP allowlist: giao diện có thể cung cấp cơ chế **disable IP allowlisting**, kết hợp email xác nhận/thông báo cho quản trị viên. Người dùng thông thường **không có** cùng khả năng này. Đây là quy trình phục hồi **được thiết kế cho admin**, không phải lệnh bypass để dùng tùy tiện; thao tác thay đổi bảo vệ phải được ghi nhận, phê duyệt và bật lại sau khi khắc phục nguồn IP.

## 7. Lỗi 403 sau khi bật Cloud IP allowlisting

Một lỗi `403` khi Git HTTPS/SSH có nhiều nguyên nhân: thiếu quyền repo, 2SV bắt buộc chưa bật, credential sai/thiếu scope hoặc IP không được allowlist.

### Ví dụ thông báo

```text
To access this repository, an admin must whitelist your IP.
fatal: unable to access 'https://bitbucket.org/acme-dev/orders-api.git/':
The requested URL returned error: 403
```

Đây là **ví dụ minh họa**, không phải dấu hiệu duy nhất. Người dùng có thể nhìn thấy trang báo chặn trong UI.

### Chẩn đoán theo thứ tự

1. Xác nhận đúng **workspace + private repository**, URL Git và tài khoản.
2. Kiểm tra có thông báo **IP allowlisting** cụ thể hay không; đừng đoán chỉ từ 403.
3. Với quản trị viên, mở **Workspace settings → Access controls** để xác minh chính sách (theo quyền).
4. Đọc **public IP Bitbucket thật sự thấy** qua VPN/NAT/proxy, không dùng IP nội bộ laptop.
5. Kiểm tra **IPv6**: Atlassian ghi nhận trường hợp IPv4 đã có trong allowlist nhưng kết nối dùng IPv6 nên vẫn bị chặn.
6. Xác nhận user được quyền Read/Write repo và đã đáp ứng chính sách **2SV**; kiểm tra token/key hợp lệ.
7. Khi xác định nguyên nhân, quản trị viên cập nhật IP/CIDR **theo phê duyệt**, rồi chạy lại test.
8. Ghi thời gian, IP trước/sau, hành động và trạng thái Git; không dán credential vào ticket.

**Không tắt VPN hay nới CIDR đại trà chỉ để Git push thành công.** Cần hiểu chính xác đường mạng và thay đổi policy của tổ chức.

## 8. Firewall nội bộ cho người dùng/runner truy cập Bitbucket Cloud

Đây là **chiều ngược** với Cloud Premium workspace allowlist: mạng công ty cho phép thiết bị nội bộ **đi ra ngoài** để dùng Bitbucket Cloud.

### Những đích thường cần

- `bitbucket.org` cho giao diện và Git HTTPS.
- `api.bitbucket.org` cho Bitbucket Cloud REST API.
- `ssh.bitbucket.org` hoặc `altssh.bitbucket.org` cho các đường SSH được hỗ trợ.
- Các đích phụ thuộc như artifact/image registry, CDN và dịch vụ Atlassian liên quan đến workflow của nhóm.

Cổng mạng thông thường gồm HTTPS **443**, SSH **22** (hoặc phương án SSH được Atlassian hỗ trợ khi mạng chặn 22). Không cố định một bảng IP “mãi mãi đúng”; Atlassian sử dụng CDN và dải IP có thể thay đổi.

**Nguồn cập nhật chính thức:**

- [Atlassian IP ranges and domains](https://support.atlassian.com/organization-administration/docs/ip-addresses-and-domains-for-atlassian-cloud-products/)
- Danh sách máy đọc được [ip-ranges.atlassian.com](https://ip-ranges.atlassian.com/)
- [Bitbucket domains/IPs for corporate firewalls](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/)

### Phân biệt các vấn đề

| Dấu hiệu | Có thể là | Nơi điều tra |
| --- | --- | --- |
| Không resolve `bitbucket.org` | DNS, split DNS, proxy. | Host resolver và policy DNS. |
| TLS handshake/certificate error | Proxy kiểm tra TLS, CA trust, clock. | Network/security team và trust store. |
| HTTPS timeout | Firewall outbound hoặc proxy. | Egress logs, allow rules. |
| Git HTTPS được nhưng SSH không | Cổng 22/SSH domain bị chặn. | Firewall SSH; cân nhắc phương án được Atlassian hỗ trợ. |
| UI vào được nhưng private Git 403 | Bitbucket permission/2SV/Premium allowlist. | Workspace Access controls và quyền user. |
| Cloud API trả 401 | Credential/token không hợp lệ. | Authentication; không sửa firewall khi mạng đã thông. |

Không tắt TLS verification (`-k`, `sslVerify=false`) như cách chữa lỗi firewall hoặc chứng chỉ: điều đó làm giảm khả năng phát hiện tấn công xen giữa.

## 9. Cloud Pipelines gọi vào server nội bộ: nguồn IP đầu ra

Khi một **cloud-hosted Pipeline step** gọi tới API/registry trong công ty, hệ thống đích nhìn thấy **source IP của hạ tầng runner cloud**, không phải public IP laptop developer hay workspace slug.

Theo Atlassian:

- Các step Cloud Pipelines chạy trên AWS; pool outbound mặc định có phạm vi IP rộng, có thể thay đổi giữa runs/steps.
- Không nên dựa vào toàn bộ IP AWS EC2 như **biện pháp bảo mật duy nhất**.
- Bitbucket cho phép dùng dải IP hẹp hơn bằng `runtime.cloud.atlassian-ip-ranges: true` trên **step size 4x trở lên**.
- Tùy chọn **không hoạt động trên 1x hoặc 2x**; gói workspace phải hỗ trợ size 4x+.
- Tùy chọn chọn **pool Atlassian IP ranges**, **không phải dedicated static IP độc quyền của riêng workspace**.
- Vẫn phải lấy dải hiện hành từ Atlassian và dùng **xác thực đáng tin cậy** ở hệ thống đích.

### Ví dụ cấu hình YAML

```yaml
image: atlassian/default-image:4

pipelines:
  custom:
    probe-internal-staging:
      - step:
          name: Verify trusted egress for staging
          size: 4x
          runtime:
            cloud:
              atlassian-ip-ranges: true
          script:
            # Chỉ dùng sau khi firewall và endpoint được đội mạng phê duyệt.
            - test -n "$STAGING_HEALTH_URL"
            - curl --fail --silent --show-error --max-time 10 "$STAGING_HEALTH_URL"
```

**Điều kiện sử dụng:** Đây là **custom pipeline**, chỉ chạy khi được kích hoạt theo quyền; `STAGING_HEALTH_URL` phải trỏ tới một endpoint **không nhạy cảm**, được phép gọi, không chứa secret trong URL. Mục tiêu là minh họa cú pháp; không thực thi trên hệ thống thật khi chưa có phê duyệt.

`size: 4x` có ảnh hưởng tài nguyên và **hệ số tính build minutes**. Khi quy mô lớn hơn, chi phí tăng theo gói; không tăng size chỉ vì muốn nới IP firewall nếu có phương án kiến trúc an toàn và tiết kiệm hơn.

### Tránh nhầm “IP cố định”

```text
Sai: Bật atlassian-ip-ranges => tất cả build luôn dùng một địa chỉ IP.
Đúng: Bật tùy chọn => step hợp lệ dùng tập địa chỉ đầu ra hẹp hơn do Atlassian công bố.
```

Khi source IP khác giữa hai lần chạy, không kết luận có rò rỉ hay tấn công ngay; đối chiếu loại runner, size, cấu hình runtime và dải IP chính thức trước.

## 10. Self-hosted runner và đường mạng riêng

Nếu CI cần kết nối database hoặc dịch vụ nội bộ **không nên mở ra Internet**, self-hosted runner trong VPC/VPN có thể phù hợp hơn cho một số step được tin cậy.

```yaml
pipelines:
  custom:
    trusted-internal-tests:
      - step:
          name: Run on approved private-network runner
          runs-on:
            - self.hosted
            - linux
            - corp.network
          script:
            - echo "Example only: do not expose internal credentials"
```

`corp.network` là nhãn tùy chỉnh **phải được quản trị viên gắn đúng trên runner**; YAML không tạo mạng riêng và không chứng minh runner có quyền an toàn. Tất cả `runs-on` labels phải khớp, và runner phải Online.

### Những điều cần kiểm soát

1. Runner host có đường mạng riêng, subnet/NAT, DNS và policy egress phù hợp.
2. Firewall chỉ cho những **dịch vụ và cổng cần thiết**, không mặc định runner được truy cập toàn VPC.
3. Không cho code PR không tin cậy tự do chạy trên host có quyền production hoặc secret nhạy cảm.
4. Dùng service identity, short-lived credentials hoặc OIDC/mTLS khi hệ thống hỗ trợ.
5. Kiểm soát labels, scope workspace/repository, runner registration token và người thay đổi Pipelines YAML.
6. Theo dõi Docker/service logs, host update, concurrency và isolation.
7. Không dùng `size` trong YAML để giả định shell runner có thêm RAM/CPU hoặc IP egress mới.

**Self-hosted runner không đồng nghĩa Bitbucket Cloud Premium IP allowlisting.** Một runner nội bộ được chọn bằng `runs-on` là cơ chế **thực thi job và đường mạng**, không phải chính sách hạn chế mọi developer đọc repo qua Internet.

## 11. Webhook: Bitbucket gọi vào receiver của tổ chức

Bitbucket Cloud có thể gửi webhook HTTP/HTTPS tới receiver để kích hoạt Jira integration, automation hoặc CI bên ngoài. Đây là **kết nối outbound từ Bitbucket → inbound vào receiver**, khác hẳn Pipelines cloud egress.

### Nguyên tắc

- Nếu receiver dùng IP firewall allowlist, lấy **Atlassian Outgoing Connections** được công bố cho webhook; **không** tự dùng danh sách IP `atlassian-ip-ranges` của Pipelines để thay thế.
- Xác minh **chữ ký HMAC** từ webhook secret (khi được cấu hình), trên **raw request body** và dùng so sánh không rò rỉ thời gian.
- Dùng HTTPS, rate limiting, payload validation, timeout và idempotency.
- Không tin IP nguồn hoặc header `X-Forwarded-For` do người gọi tự gửi như bằng chứng duy nhất.
- Nếu receiver chỉ có private IP, cần thiết kế kênh/gateway/tunnel hoặc dịch vụ trung gian được tổ chức cho phép; allowlist không khiến Bitbucket Cloud tự định tuyến vào mạng riêng.

**IP allowlist không thay thế HMAC.** Một nguồn IP nằm trong dải được cho phép không chứng minh payload thực sự do webhook tin cậy gửi; các dải cloud có thể được chia sẻ và thay đổi.

## 12. Bitbucket Data Center: khác Cloud Premium ở đâu?

**Bitbucket Data Center** chạy trên máy/hạ tầng do tổ chức vận hành. Các cơ chế network control thường thuộc về **firewall, load balancer, VPN, reverse proxy/WAF, DNS và hệ thống quản trị**. Không có lý do áp dụng đường dẫn **Cloud → Workspace settings → Access controls** nguyên xi cho DC.

### Websudo IP allowlisting

Atlassian có chức năng **IP allowlisting cho secure administrator sessions (Websudo)** trên các phiên bản Data Center phù hợp. Nó hạn chế các yêu cầu **nâng quyền quản trị** đến từ IP ngoài danh sách, trong khi developer thông thường vẫn có thể truy cập các phần được cho phép theo chính sách khác.

Ví dụ cấu hình trong `bitbucket.properties` do quản trị viên Data Center áp dụng:

```properties
# Ví dụ dành riêng cho tài liệu, KHÔNG áp dụng trực tiếp.
websudo.allowlist.patterns=192.0.2.10,198.51.100.0/24
```

Theo hướng dẫn Atlassian, Websudo allowlist hỗ trợ pattern địa chỉ IPv4/IPv6 hoặc subnet bằng **CIDR** và các mẫu được tài liệu hóa; thay đổi property cần được triển khai/khởi động lại theo quy trình máy chủ.

**Quan trọng:**

- Đây là allowlist cho **Websudo/administrator functionality**, **không phải** IP allowlist cho toàn bộ Git clone/PR/API của Data Center.
- Muốn kiểm soát mạng tới **toàn bộ instance**, cần thiết kế ở **lớp reverse proxy/gateway/firewall/VPN** và kiểm tra giao thức SSH/HTTP(S), app links/automation.
- Nếu dùng reverse proxy, IP gốc người dùng có thể bị thay bởi IP của proxy. Chỉ tin các forwarded headers do **proxy tin cậy** thiết lập và không cho client trực tiếp gửi header giả qua đường bypass.
- Mọi thay đổi production phải qua staging, HA/load balancer checks, kiểm thử quản trị và đường rollback.
- Không tự sửa file server chỉ vì thấy một ví dụ Cloud về Access controls.

## 13. Thiết kế firewall/reverse proxy cho Data Center

### Mô hình minh họa

```mermaid
flowchart LR
    D["Developer via approved VPN"] --> F["Corporate firewall / WAF"]
    F --> P["Trusted reverse proxy"]
    P --> B["Bitbucket Data Center HTTPS"]
    G["CI runner in approved subnet"] --> F
    S["Git SSH client"] --> Q["Approved SSH gateway / network policy"]
    Q --> B
    B --> L["Application logs + audit"]
```

Nếu chỉ giới hạn HTTPS mà **SSH Git** vẫn truy cập trực tiếp vào backend qua cổng khác, policy “chỉ văn phòng được clone” **chưa hoàn chỉnh**. Nếu tin `X-Forwarded-For` từ Internet không qua trusted proxy, attacker có thể giả địa chỉ source IP trong ứng dụng. Đường kiểm thử cần bao trùm **Git HTTPS, Git SSH, UI, REST, integrations và đường quản trị**, theo topology thực tế.

### Checklist kiến trúc DC

- Xác định chính xác entry points DNS, public/private IP, load balancer và cổng.
- Chọn policy theo **source subnet và identity**, không chỉ theo header.
- Đảm bảo không có đường trực tiếp bypass proxy/firewall.
- Quản lý forwarded headers, TLS certificates và trust chain.
- Giữ private source code và automation hoạt động theo quyền cần thiết.
- Rà soát SSH access, build agents và hệ thống App Links.
- Kiểm thử fail-closed và cơ chế khôi phục dành cho quản trị viên.
- Bật audit/network logs để phân biệt block mạng với authentication 401/403.

## 14. Network allowlist không thay thế các lớp bảo mật khác

| Lớp | Bảo vệ gì? | Vì sao vẫn cần dù có IP allowlist? |
| --- | --- | --- |
| **Repository Private** | Hạn chế truy cập công khai. | Cloud IP policy chỉ áp dụng như lớp bổ sung cho private content. |
| **User/group permission** | Xác định ai có quyền Read/Write/Admin. | Nhiều người chia sẻ cùng public IP, nhưng quyền phải riêng từng người. |
| **2SV/MFA** | Giảm rủi ro lộ mật khẩu. | Source IP được phép có thể chứa máy bị xâm nhập. |
| **Access/API token scopes** | Giới hạn phạm vi máy/automation. | IP cho phép không giới hạn hành động của token quá quyền. |
| **Branch restrictions / merge checks** | Bảo vệ thay đổi vào nhánh quan trọng. | Có quyền Git Write không phải được merge trực tiếp. |
| **OIDC / workload identity** | Xác thực CI tới cloud service mà không giữ static secret dài hạn. | IP AWS/Atlassian pool không nhận diện duy nhất pipeline/trusted workload. |
| **mTLS / private endpoints** | Xác thực và mã hóa giữa dịch vụ, hạn chế đường đi. | IP source chỉ là điều kiện mạng, có thể bị chia sẻ/NAT. |
| **Webhook HMAC** | Xác nhận nội dung request nhận được. | Dải IP cho webhook không bảo đảm tính toàn vẹn payload. |
| **Logs/audit/monitoring** | Phát hiện policy drift, thất bại và hành vi bất thường. | Network policy không tự cho biết vì sao người dùng bị chặn. |

**Mẫu rủi ro:** Một developer bị lộ token và làm việc từ IP văn phòng đã được cho phép. IP allowlist sẽ **không** ngăn được hành động của token theo phạm vi quyền đó; token hygiene, MFA, hạn chế scope, audit và thu hồi credential là những lớp cần có.

## 15. Quy trình quyết định lựa chọn giải pháp

```text
Câu hỏi 1: Muốn hạn chế người/hệ thống nào truy cập TÀI NGUYÊN GÌ?
  - Mã nguồn private Bitbucket Cloud? → xét Cloud Premium Access controls.
  - Git/UI/API của Data Center?         → firewall/VPN/reverse proxy + DC policy.
  - API nội bộ từ cloud Pipelines?      → inbound firewall của API + Pipelines egress.
  - API nội bộ từ self-hosted runner?   → private routing + host/NAT policy.
  - Webhook receiver?                  → Atlassian Outgoing Connections + HMAC.

Câu hỏi 2: Ai/đường mạng nào phải tiếp tục hoạt động?
  - Developers trong/ngoài văn phòng, VPN IPv4/IPv6.
  - Admins và đường khôi phục.
  - CI bots, integrations, webhooks, runners, release pipelines.

Câu hỏi 3: Gói/kiểu triển khai có hỗ trợ tính năng định dùng?
  - Cloud Premium? Standard/Free?
  - Cloud Pipelines 4x+? Runner cloud hay self-hosted?
  - Data Center version/topology và Websudo support?

Câu hỏi 4: Những lớp identity và quyền nào bổ sung?
  - User/group permission, 2SV, token scope, OIDC, secrets, mTLS.

Câu hỏi 5: Đã có test allow + deny + recovery + monitoring?
  - Nếu chưa, chưa triển khai trên production workspace.
```

Đầu tiên phải xác định nguồn kết nối và tài nguyên cần bảo vệ, rồi mới chọn tính năng phù hợp.

## 16. Ba tình huống minh họa

### Tình huống A — Người dùng từ VPN vẫn bị Git 403

**Bối cảnh giả định:** Workspace `acme-dev` ở Cloud Premium, đã bật private-content IP allowlisting. Admin đã đưa IPv4 egress VPN `203.0.113.20/32` vào danh sách. Bob ở ngoài văn phòng bật VPN nhưng clone HTTPS vẫn bị từ chối.

**Cách điều tra:**

1. Kiểm tra đúng repo private và quyền Bob; đọc thông báo lỗi.
2. Xác minh VPN là full tunnel hay split tunnel, Bitbucket đi qua public IP nào.
3. Kiểm tra liệu kết nối thực đang đi qua **IPv6** thay vì IPv4 đã allowlist.
4. Kiểm tra yêu cầu 2SV và credential/token.
5. Admin thêm đúng IPv6 CIDR hoặc sửa định tuyến VPN theo change process, **không mở cả Internet**.
6. Kiểm tra lại từ mạng được phép và mạng không được phép.

**Bài học:** Biết “đã kết nối VPN” chưa đủ chứng minh Bitbucket nhìn thấy đúng source IP.

### Tình huống B — Pipelines gọi Staging API bị firewall từ chối

**Bối cảnh:** Step cloud-hosted size `1x` gọi API Staging, đội mạng chỉ allowlist một địa chỉ IP mà họ nhìn thấy trong một lần chạy. Lần sau source IP đổi và request timeout.

**Cách điều tra:**

1. Xác định step chạy cloud-hosted hay self-hosted.
2. Nếu cloud-hosted, kiểm tra size và `runtime.cloud.atlassian-ip-ranges`.
3. Với gói cho phép, cân nhắc step **4x+** dùng dải IP Atlassian hẹp hơn; cập nhật firewall theo **danh sách hiện hành**, không theo một mẫu log.
4. Đảm bảo API còn xác thực workload bằng **OIDC/mTLS/token ngắn hạn** và phân quyền.
5. Nếu hệ thống quá nhạy cảm, cân nhắc self-hosted runner trên mạng riêng.
6. Đo chi phí size và xác minh một số runs trước/sau.

**Bài học:** IP egress của cloud build **không phải địa chỉ tĩnh duy nhất** của project.

### Tình huống C — Webhook không tới receiver dù Cloud access hoạt động

**Bối cảnh:** Developer xem repository bình thường, Pipelines vẫn chạy nhưng Bitbucket webhook tới receiver HTTPS của công ty bị chặn.

**Cách điều tra:**

1. Mở Request logs của webhook và server logs của receiver để nhận diện lỗi kết nối.
2. Kiểm tra DNS, TLS, firewall **inbound** của receiver và proxy.
3. Đối chiếu source IP với dải **Outgoing Connections** Atlassian dành cho webhook, không dùng danh sách Pipelines.
4. Kiểm tra HMAC secret, raw-body verification, HTTP status và timeout.
5. Test bằng event sandbox có kiểm soát; không tắt HMAC chỉ để nhận event.
6. Ghi kết quả, điều chỉnh gateway/allowlist theo quy trình.

**Bài học:** Quyền xem Git và đường gửi webhook **không dùng cùng điều kiện mạng**.

## 17. Bảng lỗi và hướng khắc phục

| Hiện tượng | Khả năng | Kiểm tra đầu tiên |
| --- | --- | --- |
| Người dùng bên ngoài văn phòng vẫn xem được trang public repo. | Cloud Access controls không áp dụng public content. | Privacy của repo và phạm vi private content. |
| Private Git HTTPS 403 sau khi bật IP restriction. | Sai public IP, VPN/NAT, 2SV hoặc permission. | Workspace Access controls và lỗi trả về. |
| Người dùng IPv4 được allowlist nhưng vẫn bị chặn. | Kết nối qua public IPv6. | IPv4/IPv6 egress thực, dual-stack allowlist. |
| Admin không mở được private content. | Admin cũng ở ngoài allowlist. | Quy trình admin fallback chính thức, có audit và email. |
| Workspace không có mục IP allowlisting. | Gói Free/Standard, role không phù hợp hoặc UI khác. | Billing/plan và Workspace settings. |
| UI vào được nhưng Git SSH không. | Corporate firewall chặn SSH; hoặc policy/credential. | Kiểm tra port 22, SSH endpoint, auth, IP policy. |
| Cloud Pipelines 1x dùng flag `atlassian-ip-ranges`. | Tùy chọn không hỗ trợ size 1x/2x. | Step size, runtime và plan. |
| Source IP cloud Pipelines thay đổi qua các runs. | AWS IP pool và mỗi step/run khác nhau. | Official ranges, cloud/self-hosted type, YAML. |
| Self-hosted runner không ra Bitbucket. | DNS/proxy/firewall outbound hoặc TLS. | Runner logs, network/CA trust trên host. |
| Webhook delivery 403/timeout. | Receiver inbound firewall, signature, TLS hoặc route. | Webhook logs, Outgoing Connections ranges, HMAC. |
| Data Center admin bị Websudo denied. | Source IP không khớp Websudo property hoặc qua proxy. | `websudo.allowlist.patterns`, reverse proxy source IP. |
| Data Center UI bị chặn nhưng Git SSH vẫn dùng được. | Chỉ cấu hình proxy HTTPS. | Toàn bộ network entry points, SSH path. |
| Proxy trả 403 nhưng Bitbucket không có request log. | Chặn ở edge, chưa tới ứng dụng. | WAF/load balancer/firewall logs. |
| Mọi người trong văn phòng được Git Read không đúng quyền. | Network allowlist bị nhầm thành authorization. | Repository roles và group membership. |
| Repo đã public nhưng nhóm tin rằng Premium allowlist sẽ ẩn hết. | Public content ngoài phạm vi IP restriction. | Privacy settings và chính sách không cho public content nếu phù hợp. |

## 18. Quan trắc, audit và vận hành định kỳ

Một allowlist thay đổi theo **mạng, người dùng, runner và tích hợp**, vì vậy phải có chủ sở hữu dài hạn.

### Nên theo dõi

- Thay đổi Access controls, người phê duyệt và mốc thời gian.
- Số vụ Git/API `401`/`403`, phân loại lỗi quyền so với lỗi IP.
- Dải egress văn phòng/VPN/CI đã được chứng thực và thời hạn rà soát.
- Thông báo dải IP Atlassian thay đổi, các điều chỉnh CDN/outbound.
- Chức năng webhook, Jira/Slack integration và khả năng tự động hóa.
- Tình trạng runner, build queue và lỗi connect đến dịch vụ nội bộ.
- Lượt deploy production, lần khôi phục và tác động tới developers ngoài văn phòng.
- Các ngoại lệ tạm thời: lý do, owner, ngày hết hạn, kiểm thử đóng ngoại lệ.

**Không ghi raw token, password hoặc toàn bộ request body chứa dữ liệu nhạy cảm** vào audit. Ghi metadata đủ điều tra mà vẫn áp dụng quyền/retention thích hợp.

### Runbook khi policy gây outage

1. Xác nhận phạm vi: tất cả users hay một nhóm/mạng?
2. Phân biệt Cloud Premium IP policy, corporate outbound firewall hay Data Center proxy.
3. Dùng kênh quản trị **được phê duyệt** và người chịu trách nhiệm.
4. Lưu lại trạng thái cũ, các IP/CIDR đang hiệu lực và thay đổi mới.
5. Khôi phục cấu hình đúng phạm vi, ưu tiên bổ sung chính xác dải mạng được xác minh.
6. Chỉ dùng admin recovery chính thức khi cần; có ghi nhận và bật lại bảo vệ đúng.
7. Test Git HTTPS/SSH, CI, webhooks và các trường hợp **deny**.
8. Hoàn thành incident report và khắc phục gốc (VPN/IPv6/NAT/runner/proxy).

## 19. Thực hành có kiểm soát

**Bối cảnh:** Tổ chức có Cloud Premium workspace `acme-dev`, một mạng văn phòng, VPN và API Staging dùng firewall. Học viên không có quyền thay đổi production; toàn bộ thông số IP dưới đây là giả định.

### Phần A — Phân loại luồng

Cho yêu cầu:

1. Developer chỉ đọc mã nguồn private qua văn phòng/VPN.
2. Cloud Pipelines cần gọi tới HTTPS API Staging có firewall.
3. Self-hosted runner cần truy cập database private trong VPC.
4. Jira/Slack integration cần dùng private repo sau khi bật allowlist.
5. Bitbucket webhook cần gửi event tới receiver của tổ chức.
6. Một Data Center admin chỉ được vào màn hình Websudo từ bastion.

Với mỗi yêu cầu, hãy ghi: **nguồn, đích, chiều kết nối, cơ chế mạng, cơ chế danh tính bổ sung và điều kiện gói/triển khai**.

### Phần B — Thiết kế danh sách Cloud IP (trên giấy)

Các nguồn giả định:

| Nguồn | Egress | Ghi chú |
| --- | --- | --- |
| Văn phòng | `203.0.113.10` | NAT cố định trên ví dụ. |
| VPN full-tunnel | `203.0.113.20` | NAT VPN ví dụ. |
| Người dùng IPv6 | `2001:db8:abcd::10` | IPv6 ví dụ. |
| Một laptop dùng split tunnel | `198.51.100.44` | ISP thay đổi, không được cấp ngoại lệ tự động. |
| Cloud Pipeline 1x | IP AWS pool thay đổi | Không phải egress VPN của nhân viên. |

Hãy viết bản đề xuất **không áp dụng thật**:

- Cho phép những IP/CIDR nào và ai xác thực tính sở hữu?
- Trường hợp split tunnel được giải quyết qua routing/VPN thế nào?
- Người dùng từ IP ngoài allowlist sẽ được kiểm thử trên **private repo** ra sao?
- Ai là admin có khả năng khôi phục, phương án liên lạc dự phòng?
- Những bot/tích hợp nào cần được khảo sát trước thay đổi?

**Đáp án hướng dẫn:** Chỉ cân nhắc allowlist các **public egress IP đã được tổ chức xác minh** và CIDR tối thiểu, không cho phép toàn bộ ISP; kiểm tra cả IPv4/IPv6; thay đổi split-tunnel qua đội mạng; bố trí admin recovery và kiểm thử Git/PR/automation.

### Phần C — Đọc YAML và giải thích

```yaml
pipelines:
  custom:
    verify-egress:
      - step:
          name: Check cloud egress policy
          size: 4x
          runtime:
            cloud:
              atlassian-ip-ranges: true
          script:
            - echo "Only validate networking after approval"
```

Câu hỏi:

1. Đây là kiểm soát **inbound tới Bitbucket** hay **outbound từ cloud Pipelines**?
2. Nó có buộc mọi người đọc private repo từ VPN không?
3. Step 1x có dùng được lựa chọn này không?
4. Có tạo một public IP cố định, độc quyền cho `acme-dev` không?
5. API đích có còn cần auth/OIDC/mTLS và permissions không?
6. Với gói không hỗ trợ 4x, cần xem xét giải pháp nào?

**Đáp án:** (1) outbound cloud runner; (2) không; (3) không; (4) không; (5) có; (6) kiểm tra gói, kiến trúc runner riêng, private network hoặc phương án bảo mật khác, không mở rộng firewall tùy tiện.

### Phần D — Tình huống Data Center

Admin DC thêm vào `bitbucket.properties`:

```properties
websudo.allowlist.patterns=192.0.2.10
```

Hãy trả lời: (1) Những developer ngoài IP này có còn vào repo theo policy khác không? (2) Git SSH có bị chặn bởi property trên không? (3) Điều gì xảy ra nếu admin kết nối qua proxy mà Bitbucket chỉ thấy IP proxy? (4) Làm sao thiết kế kiểm soát **toàn bộ instance**?

**Đáp án:** Websudo allowlist chỉ giới hạn truy cập **chức năng quản trị nâng quyền**; không trực tiếp chặn Git SSH hay mọi developer. Cần reverse proxy/firewall/VPN theo entry points thật, bảo vệ trusted forwarding headers, có kế hoạch kiểm thử và khôi phục.

### Phần E — Câu hỏi tự kiểm tra

1. Cloud Premium allowlist có quản lý public repository không?
2. IP trong Access controls là private IP của laptop hay IP công khai mà Bitbucket nhìn thấy?
3. Vì sao phải kiểm thử IPv6 ngay cả khi đã allowlist IPv4?
4. Một IP được phép có tự cấp quyền Read repository không?
5. Cloud Pipelines 4x với `atlassian-ip-ranges` có thay workspace IP restriction không?
6. Vì sao webhook IP ranges khác Pipelines egress ranges?
7. `X-Forwarded-For` có được tin nếu gửi thẳng từ Internet không?
8. Khi admin bị khóa vì allowlist, có nên công khai token hoặc nới `0.0.0.0/0` không?
9. Vì sao công ty nên dùng OIDC/mTLS bên cạnh source IP filter?
10. Websudo Data Center allowlist có bảo vệ tất cả Git clone không?

**Gợi ý:** (1) không; (2) public source IP; (3) kết nối có thể dùng IPv6; (4) không; (5) không; (6) nguồn/kênh khác; (7) không; (8) không, dùng admin recovery được duyệt; (9) IP không phải danh tính; (10) không.

## 20. Checklist triển khai trước production

- [ ] Đã xác định **đúng chiều kết nối**, nguồn, đích và giao thức.
- [ ] Đã xác minh **Cloud Free/Standard/Premium** hoặc **Data Center version** và loại runner.
- [ ] Cloud IP allowlisting chỉ được coi là lớp bảo vệ **private content**, không phải toàn metadata/public.
- [ ] Public egress IPv4/IPv6 và CIDR đã được nhóm mạng xác nhận, không tự bịa.
- [ ] Gói Cloud Premium và quyền admin đủ để dùng Workspace Access controls.
- [ ] Có danh sách người dùng, service account, CI, integration và các ngoại lệ.
- [ ] Có **admin recovery** và kênh thông báo khi xảy ra lockout.
- [ ] Đã kiểm thử **cho phép và từ chối** trên private repo sandbox.
- [ ] Cloud Pipelines sử dụng egress IP range phù hợp, `4x+` khi dùng `atlassian-ip-ranges`.
- [ ] Không coi cloud egress pool là dedicated static IP hay cơ chế xác thực workload.
- [ ] Self-hosted runner và host được phân đoạn mạng, kiểm soát secrets/PR chưa tin cậy.
- [ ] Webhook receiver sử dụng Outgoing Connections ranges **kèm HMAC/HTTPS**.
- [ ] Data Center Websudo allowlist không bị nhầm là firewall cho toàn bộ Git.
- [ ] Reverse proxy chỉ tin forwarded headers từ các hop được kiểm soát.
- [ ] Không vô hiệu hóa TLS, mở `0.0.0.0/0` hoặc tắt bảo mật để sửa lỗi tạm.
- [ ] Có change ticket, owner, audit log, lịch rà soát và rollback plan.
- [ ] Vẫn duy trì repository permission, 2SV, token scopes, PR review và merge checks.

## 21. Tài liệu tham khảo chính thức

- [Atlassian — Control access to private content in a workspace](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-private-content-in-a-workspace/): Premium Access controls, private repo/snippet, IP allowlist, IPv4/IPv6 và CIDR.
- [Atlassian — Control access to your private content](https://support.atlassian.com/bitbucket-cloud/docs/control-access-to-your-private-content/): Access controls cho nội dung cá nhân và quản trị IP.
- [Atlassian — IP allowlisting fallback for administrators](https://support.atlassian.com/bitbucket-cloud/kb/ip-allowlisting-fallback-for-administrators/): cơ chế khôi phục có kiểm soát khi admin bị chặn.
- [Atlassian — 403 when performing Git operations](https://support.atlassian.com/bitbucket-cloud/kb/error-403-when-performing-git-operations/): phân biệt IP policy, 2SV và permissions.
- [Atlassian — IP allowlist error despite IPv4 being allowed](https://support.atlassian.com/bitbucket-cloud/kb/error-to-access-this-repository-an-admin-must-whitelist-your-ip-even-though-ips-are-whitelisted-in-bitbucket-cloud/): chẩn đoán IPv6.
- [Atlassian — IP addresses and domains to allowlist in corporate firewall](https://support.atlassian.com/bitbucket-cloud/docs/what-are-the-bitbucket-cloud-ip-addresses-i-should-use-to-configure-my-corporate-firewall/): Git/REST/SSH endpoints.
- [Atlassian — IP addresses for runners behind corporate firewalls](https://support.atlassian.com/bitbucket-cloud/docs/ip-addresses-for-runners-behind-corporate-firewalls/): Cloud Pipelines 4x+, `atlassian-ip-ranges`, webhook Outgoing Connections.
- [Atlassian — Global options](https://support.atlassian.com/bitbucket-cloud/docs/global-options/): cú pháp `runtime.cloud.atlassian-ip-ranges`.
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/): `size`, `runtime` ở step và cloud build settings.
- [Atlassian — Bitbucket Pipelines using unexpected IP](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-pipelines-using-unexpected-ip-address/): source IP thay đổi giữa runs và cấu hình IP range.
- [Atlassian — Configure secure administrator sessions (Websudo), Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/configure-secure-administrator-sessions-websudo-1791788528.html): `websudo.allowlist.patterns`, giới hạn admin functionality.
- [Atlassian — Differences administering Bitbucket Data Center and Cloud](https://support.atlassian.com/migration/docs/differences-administering-bitbucket-data-center-and-cloud/): khác biệt nền tảng và tính năng quản trị.

## Tổng kết

**Kiểm soát truy cập mạng phải đúng phạm vi.** Với **Bitbucket Cloud Premium**, Workspace Access controls có thể giới hạn **nội dung private và hoạt động Git** theo public IP/CIDR, nhưng không thay quyền tài khoản hay kiểm soát toàn bộ metadata public. Với **cloud Pipelines gọi tới mạng công ty**, nguồn IP là **egress của runner cloud**: step `4x+` có thể chọn dải Atlassian hẹp hơn nhưng vẫn cần xác thực mạnh. Với **self-hosted runner**, quản lý route/NAT/firewall trong hạ tầng riêng; với **webhook**, kết hợp danh sách outgoing IP và HMAC. Với **Data Center**, Websudo IP allowlist bảo vệ chức năng quản trị, còn hạn chế toàn instance cần firewall/VPN/proxy theo kiến trúc thực tế. Trước mọi thay đổi, hãy chuẩn bị **inventory IP/consumer, phép thử cho phép/từ chối, kế hoạch khôi phục, phân quyền, 2SV và giám sát** — không đánh đổi khả năng phục hồi hay bảo mật chỉ để một request hết lỗi 403.
