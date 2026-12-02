# Domain và subdomain review

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vai trò của domain và subdomain trong bề mặt tấn công của tổ chức.
- Xác định phạm vi domain thuộc sở hữu, được quản lý hoặc được ủy quyền sử dụng.
- Kết hợp nguồn DNS, registrar, certificate transparency, cloud inventory, service catalog và dữ liệu vận hành để khám phá hostname.
- Phân tích record A, AAAA, CNAME, NS, MX, TXT, CAA và DNSSEC trong ngữ cảnh exposure.
- Phân biệt subdomain đang hoạt động, không còn sử dụng, chưa xác minh, bên thứ ba quản lý và nằm ngoài phạm vi.
- Phát hiện rủi ro dangling DNS, subdomain takeover, shadow domain và cấu hình công khai ngoài dự kiến.
- Lập inventory domain/subdomain có owner, mục đích, bằng chứng, trạng thái và lịch sử thay đổi.
- Đề xuất xử lý an toàn và theo dõi thay đổi theo vòng đời domain.

## 1. Domain và subdomain trong attack surface

Domain là tên định danh trong hệ thống DNS, được sử dụng để định tuyến người dùng và hệ thống tới website, API, email, dịch vụ cloud hoặc các tài nguyên khác. Subdomain là tên nằm dưới một domain khác, ví dụ api.example.test hoặc admin.example.test. Một tổ chức có thể quản lý nhiều domain, nhiều zone và hàng trăm hoặc hàng nghìn subdomain phục vụ sản phẩm, môi trường, đối tác và vận hành.

Domain và subdomain thường là điểm khám phá đầu tiên khi đánh giá bề mặt tấn công bên ngoài. Một hostname có thể công bố ứng dụng web, API, giao diện quản trị, VPN, hệ thống hỗ trợ, môi trường staging, dịch vụ thử nghiệm hoặc tài nguyên do vendor lưu trữ. Một tên miền không còn được sử dụng vẫn có thể trỏ tới dịch vụ bên ngoài đã bị gỡ, tạo nguy cơ dangling DNS và subdomain takeover.

**Domain và subdomain review** là quá trình kiểm kê, xác minh quyền sở hữu, mục đích, trạng thái, DNS configuration, exposure, owner và dependency của domain cùng các hostname liên quan. Review giúp trả lời:

- Domain thuộc sở hữu hoặc được tổ chức quản lý bởi ai?
- Subdomain nào tồn tại và dịch vụ nào đang được công bố?
- Hostname nào có thể truy cập từ Internet, partner hoặc mạng nội bộ?
- Record DNS có trỏ tới tài nguyên còn được kiểm soát không?
- Có subdomain thử nghiệm, legacy, shadow IT hoặc không rõ owner không?
- Có domain hoặc record nào bị thay đổi ngoài quy trình không?
- Có thể gỡ, giới hạn hoặc chuyển giao hostname như thế nào mà không làm gián đoạn dịch vụ hợp lệ?

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, domain inventory cần nối với asset inventory, điểm vào, luồng dữ liệu, ranh giới tin cậy và attack path. Tên miền chỉ là một phần của tài sản; cần biết endpoint đích, owner, service và dữ liệu liên quan để đánh giá rủi ro thực tế.

## 2. Phạm vi và quyền quản lý domain

Trước khi khám phá hoặc kiểm tra, xác định ranh giới quyền sở hữu và quyền sử dụng. Việc một hostname trỏ tới hạ tầng của tổ chức không tự chứng minh tổ chức có quyền kiểm thử toàn bộ tài nguyên đó. Ngược lại, một subdomain do vendor vận hành vẫn có thể là dependency quan trọng cần được ghi vào inventory.

### 2.1 Phân loại domain

- **Owned domain:** domain đã được tổ chức đăng ký và kiểm soát tại registrar.
- **Managed zone:** zone DNS mà tổ chức có quyền quản trị record và delegation.
- **Delegated subdomain:** subdomain được ủy quyền cho một team hoặc hệ thống khác quản lý.
- **Vendor-managed hostname:** hostname hoặc target được nhà cung cấp quản lý theo hợp đồng.
- **Partner domain:** domain thuộc đối tác nhưng có liên kết hoặc tích hợp với tổ chức.
- **Observed domain:** tên được phát hiện qua certificate, DNS, redirect, tài liệu hoặc traffic nhưng chưa xác nhận quyền sở hữu.
- **Out-of-scope domain:** domain không nằm trong quyền quản lý hoặc ủy quyền kiểm thử hiện tại.

### 2.2 Bằng chứng quyền sở hữu và quản lý

Đối chiếu:

- Registrar account, registrant organization và hồ sơ gia hạn.
- DNS provider account và zone ownership.
- Nameserver authoritative và delegation tại parent zone.
- Hợp đồng vendor, partner agreement hoặc tài liệu ủy quyền.
- Service catalog, owner record và change management.
- Cloud account, project hoặc tenant sở hữu tài nguyên đích.

WHOIS/RDAP, DNS record và certificate là nguồn tham khảo hữu ích nhưng không phải lúc nào cũng chứng minh được chủ thể kiểm soát hiện tại. Dữ liệu đăng ký có thể được ẩn qua privacy service; DNS có thể trỏ tới hạ tầng dùng chung; certificate có thể được cấp cho một tenant trên nền tảng vendor. Ghi rõ mức tin cậy và nguồn bằng chứng.

### 2.3 Quy tắc phạm vi

1. Chỉ thực hiện truy vấn hoặc kiểm tra chủ động với domain đã được phê duyệt.
2. Domain quan sát được nhưng chưa xác nhận ownership phải được ghi nhận để owner xác minh.
3. Không scan IP hoặc dịch vụ của vendor chỉ vì domain thuộc tổ chức trỏ tới đó.
4. Không đăng ký, claim hoặc chiếm tài nguyên cloud của bên thứ ba để chứng minh takeover nếu không có ủy quyền riêng.
5. Nếu cần kiểm tra sâu, xác định rõ host, IP, phương pháp, cửa sổ và giới hạn request.

## 3. Nguồn khám phá domain và subdomain

Không có nguồn đơn lẻ nào đảm bảo đầy đủ. Kết hợp dữ liệu authoritative, nguồn nội bộ và nguồn quan sát bên ngoài.

### 3.1 Registrar và DNS provider

Danh sách domain trong registrar và zone trong DNS provider là nền tảng để xác định domain đang được quản lý. Thu thập domain, zone, nameserver, owner, renewal date, DNSSEC state, account, quyền API và audit log. Kiểm tra cả domain phụ, domain marketing, domain cũ và zone được giao cho team khác.

### 3.2 DNS records và zone export

Zone export hoặc DNS API có thể liệt kê record hiện tại: A, AAAA, CNAME, NS, MX, TXT, CAA, SRV, PTR và các record liên quan DNSSEC. Ghi timestamp, provider và zone. Record hiện diện trong zone không chứng minh target đang hoạt động hoặc có owner hợp lệ.

### 3.3 Certificate Transparency

Certificate Transparency (CT) log có thể tiết lộ hostname xuất hiện trong certificate đã phát hành. Đây là nguồn khám phá hữu ích để phát hiện subdomain mới, host thử nghiệm hoặc tên chưa có trong service catalog.

CT log có giới hạn:

- Chỉ ghi nhận hostname xuất hiện trong certificate được log.
- Không chứng minh hostname hiện còn hoạt động hoặc thuộc môi trường production.
- Wildcard certificate có thể che khuất tên cụ thể.
- Một hostname có thể được cấp certificate cho tenant hoặc dịch vụ do vendor quản lý.

Dùng CT như nguồn ứng viên, sau đó xác minh với DNS, owner và service catalog.

### 3.4 Cloud và nền tảng triển khai

Load balancer, API gateway, CDN, object storage website, ingress, Kubernetes Service, serverless endpoint và managed application có thể tạo hostname tự động. Đối chiếu cloud resource inventory, deployment manifest, IaC và provider configuration với DNS zone.

### 3.5 Source code, CI/CD và tài liệu

Repository, configuration, deployment manifest, release note, API specification và tài liệu tích hợp có thể chứa hostname, callback URL, redirect URI hoặc endpoint môi trường. Chỉ phân tích repository và tài liệu được cấp quyền; không ghi secret hoặc token vào domain inventory.

### 3.6 Telemetry và dữ liệu vận hành

Access log, DNS resolver log, WAF, proxy, service mesh và tracing có thể xác định hostname đang được sử dụng. Log phản ánh cửa sổ quan sát; hostname không xuất hiện trong log không nhất thiết đã ngừng hoạt động vì có thể được gọi theo lịch hoặc trong tình huống hiếm.

### 3.7 Passive DNS và nguồn quan sát bên ngoài

Passive DNS có thể cung cấp lịch sử record được quan sát từ nhiều resolver. Dữ liệu giúp nhận diện IP hoặc target thay đổi, nhưng có thể trễ, thiếu và không authoritative. Dùng làm tín hiệu bổ sung, không dùng làm bằng chứng duy nhất về trạng thái hiện tại.

## 4. Quy trình khám phá và xác minh

1. **Xác định scope:** lập danh sách domain, zone, registrar, provider và các ngoại lệ.
2. **Thu thập nguồn nội bộ:** lấy zone, registrar, cloud inventory, service catalog và owner records.
3. **Thu thập nguồn bổ sung:** đối chiếu CT, passive DNS, certificate inventory và tài liệu được phép.
4. **Chuẩn hóa hostname:** chuẩn hóa chữ thường, dấu chấm cuối, IDN/punycode và wildcard.
5. **Ghép bản ghi:** nối hostname với DNS record, certificate, cloud resource, service và owner.
6. **Xác minh ownership:** phân biệt owned, delegated, vendor-managed, partner và observed.
7. **Xác minh trạng thái:** kiểm tra DNS response, target ownership, runtime evidence và consumer.
8. **Đánh giá exposure:** xác định public, partner, internal, management hoặc private-only.
9. **Đánh giá rủi ro:** ưu tiên dangling record, unknown owner, admin exposure và target không còn được kiểm soát.
10. **Ghi bằng chứng:** lưu source, timestamp, record value, owner, confidence và quyết định.
11. **Xử lý và theo dõi:** gỡ hoặc sửa record theo change process; kiểm tra lại sau thay đổi.
12. **Đối soát định kỳ:** cập nhật inventory theo domain lifecycle và thay đổi hạ tầng.

~~~mermaid
flowchart TD
    A[Registrar / DNS / Cloud / CT / Catalog] --> B[Chuẩn hóa hostname]
    B --> C[Ghép DNS record và target]
    C --> D[Xác minh ownership và owner]
    D --> E{Target còn được kiểm soát?}
    E -- Có --> F[Đánh giá exposure và service]
    E -- Chưa rõ --> G[Đánh dấu unknown và xác minh]
    E -- Không --> H[Đánh giá dangling record / takeover risk]
    F --> I[Inventory có evidence]
    G --> I
    H --> I
    I --> J[Remediation và continuous review]
~~~

## 5. Phân tích các DNS record quan trọng

| Record | Chức năng | Điểm cần review |
|---|---|---|
| A | Ánh xạ hostname sang IPv4. | IP có thuộc tổ chức hoặc provider được phê duyệt không? |
| AAAA | Ánh xạ hostname sang IPv6. | IPv6 có được bảo vệ và giám sát tương đương IPv4 không? |
| CNAME | Bí danh trỏ tới hostname khác. | Target còn tồn tại và còn được kiểm soát không? |
| NS | Nameserver authoritative hoặc delegation. | Ai kiểm soát zone con và quyền thay đổi? |
| MX | Mail exchanger. | Mail flow có đúng provider và policy không? |
| TXT | Xác minh domain, SPF, DKIM, DMARC và cấu hình dịch vụ. | Có record cũ, quyền xác minh không cần thiết hoặc policy yếu không? |
| CAA | Giới hạn CA được phép cấp certificate. | Danh sách CA có phù hợp và được review không? |
| SRV | Công bố host/port của dịch vụ. | Dịch vụ có cần công khai và target có đúng owner không? |
| PTR | Reverse DNS. | Reverse mapping có đúng mục đích và tài sản không? |
| DS/DNSKEY | Thành phần của DNSSEC chain. | Delegation và key rollover có hợp lệ không? |

Không chỉ kiểm tra tên record. Cần xem giá trị, TTL, routing policy, health check, provider, lịch sử và quan hệ với service.

## 6. Chuẩn hóa và quản lý hostname

Một inventory hữu ích cần biểu diễn hostname nhất quán:

- Lưu FQDN ở dạng chuẩn, chữ thường và có quy tắc thống nhất về dấu chấm cuối.
- Xử lý IDN bằng cách ghi cả dạng hiển thị và dạng ASCII/punycode khi cần.
- Phân biệt wildcard record như *.example.test với từng hostname cụ thể.
- Không tự mở rộng wildcard thành danh sách hostname chưa có bằng chứng.
- Ghi alias/CNAME riêng và liên kết với canonical target.
- Ghi thời gian quan sát, TTL và source để hiểu trạng thái theo thời điểm.
- Giữ lịch sử khi hostname đổi target, owner, environment hoặc lifecycle.

### Tránh gộp nhầm

Hai hostname có thể trỏ tới cùng IP nhưng phục vụ hai ứng dụng khác nhau. Một hostname có thể resolve ra nhiều IP do load balancing hoặc CDN. Một CNAME có thể trỏ tới target dùng chung của vendor. Vì vậy, không gộp domain chỉ dựa trên IP hoặc tên gần giống; cần xác minh certificate, routing, application owner và provider mapping.

## 7. Phân loại subdomain theo mục đích

Các nhóm phổ biến:

- **Production:** website, API, customer portal, authentication, payment và dịch vụ chính.
- **Staging/UAT:** môi trường kiểm thử gần production.
- **Development:** môi trường phát triển và tích hợp.
- **Admin/management:** console, control plane, support và vận hành.
- **Monitoring/observability:** metrics, tracing, dashboard, health và alert endpoint.
- **Mail:** MX, SPF, DKIM, DMARC và mail gateway.
- **Integration:** webhook, callback, SSO, partner và vendor.
- **Static/content:** CDN, static asset, media và download.
- **Legacy/temporary:** endpoint cũ, migration, campaign và tài nguyên tạm.

Tên hostname gợi ý mục đích nhưng không chứng minh môi trường. Một subdomain có chữ dev hoặc test vẫn có thể chứa dữ liệu thật, secret hoặc quyền production. Xác minh từ deployment, owner và cấu hình.

## 8. Đánh giá exposure của domain và subdomain

Phân loại theo khả năng tiếp cận:

- **Public:** có thể truy cập từ Internet qua DNS và network path công khai.
- **Partner:** giới hạn theo kết nối hoặc identity của đối tác.
- **Internal:** chỉ truy cập từ mạng hoặc workload nội bộ được phép.
- **Management:** dành cho quản trị, vận hành hoặc control plane.
- **Private-only:** chỉ resolve trong private DNS hoặc network riêng.
- **Unknown:** chưa xác định được đường truy cập hoặc phạm vi kiểm soát.

Để xác minh, đối chiếu:

1. DNS public và private zone.
2. A/AAAA/CNAME cùng target.
3. Public IP, CDN, load balancer, ingress và gateway.
4. Firewall, security group, route và IPv6 policy.
5. Authentication, authorization và TLS.
6. Log truy cập và owner của service.

Một domain resolve công khai chưa chắc service có thể truy cập; ngược lại, một hostname private có thể tiếp cận qua VPN, peering hoặc mạng đối tác. Cần phân biệt DNS visibility với network reachability.

## 9. Dangling DNS và subdomain takeover

### 9.1 Dangling DNS là gì?

Dangling DNS xảy ra khi record vẫn trỏ tới một hostname hoặc tài nguyên đích đã bị xóa, bỏ liên kết hoặc không còn được tổ chức kiểm soát. Ví dụ, một CNAME vẫn trỏ tới một ứng dụng trên nền tảng SaaS nhưng ứng dụng hoặc tenant đích đã bị gỡ.

Dangling record không phải lúc nào cũng có thể bị takeover. Khả năng khai thác phụ thuộc vào nhà cung cấp, cách định danh tài nguyên, trạng thái target và khả năng người khác đăng ký lại tài nguyên đó.

### 9.2 Điều kiện tạo rủi ro takeover

- Subdomain của tổ chức vẫn trỏ tới target bên ngoài.
- Target không còn tồn tại hoặc đã bỏ liên kết với tenant.
- Provider cho phép người khác đăng ký hoặc claim tài nguyên tương ứng.
- Domain validation, routing hoặc certificate behavior cho phép nội dung từ target mới được phục vụ dưới hostname của tổ chức.

Nếu các điều kiện phù hợp, một bên khác có thể kiểm soát nội dung được phân phối dưới subdomain của tổ chức, dẫn tới phishing, giả mạo thương hiệu, cookie/session risk tùy cấu hình và ảnh hưởng niềm tin.

### 9.3 Quy trình rà soát

1. Liệt kê CNAME, ALIAS và record trỏ tới dịch vụ bên ngoài.
2. Xác định provider và tài nguyên đích.
3. Đối chiếu cloud account, tenant, service catalog, hợp đồng và owner.
4. Xác minh target còn được tổ chức hoặc vendor được ủy quyền kiểm soát.
5. Ghi bằng chứng về trạng thái target, DNS response và thời điểm quan sát.
6. Đánh giá khả năng đăng ký lại theo tài liệu hoặc xác nhận của provider.
7. Nếu không còn sử dụng, gỡ record hoặc khôi phục tài nguyên theo change process.
8. Kiểm tra lại authoritative DNS, resolver và certificate sau thay đổi.

Không đăng ký lại, claim hoặc tạo tài nguyên trên provider để thử chiếm subdomain thật nếu chưa có ủy quyền rõ ràng. Có thể xác minh qua account ownership, trạng thái provider, tài liệu chính thức và môi trường test do tổ chức kiểm soát.

### 9.4 Ưu tiên xử lý

Dangling CNAME của domain production, login, admin, customer portal hoặc hostname có cookie scope rộng cần được ưu tiên. Record của campaign đã hết hạn nhưng không có dữ liệu nhạy cảm vẫn cần cleanup, song mức ưu tiên có thể khác nếu không có điều kiện takeover.

## 10. Domain shadow IT và hostname không rõ owner

Shadow domain có thể phát sinh từ chiến dịch marketing, dự án thử nghiệm, đội phát triển, vendor, mua domain riêng hoặc migration chưa được quản lý tập trung.

Khi phát hiện hostname không có trong inventory:

1. Ghi nguồn phát hiện và thời điểm.
2. Kiểm tra registrar, DNS provider, certificate và target.
3. Xác minh domain thuộc tổ chức, vendor hay bên khác.
4. Tìm owner qua repository, deployment, service catalog, contract hoặc team vận hành.
5. Xác định exposure, dữ liệu, authentication và dependency.
6. Phân loại: legitimate, unknown owner, vendor-managed, temporary, legacy, out of scope hoặc suspicious.
7. Giao owner xác minh và đặt thời hạn review.
8. Nếu có exposure đáng kể, xử lý theo quy trình change/incident phù hợp.

Không gán nhãn rogue chỉ vì hostname không có trong CMDB. Nó có thể là tài sản mới chưa đồng bộ hoặc do vendor quản lý hợp lệ. Cần xác minh quyền sở hữu và mục đích trước khi containment.

## 11. Đánh giá domain control plane

Rủi ro không chỉ nằm ở record mà còn ở tài khoản quản lý domain:

- Registrar account và recovery method.
- MFA, phishing-resistant authentication và session.
- Registrar lock, transfer lock và domain renewal.
- DNS provider roles, API tokens và automation identity.
- Nameserver và delegation change.
- DNSSEC signing key, DS record và rollover.
- Audit log, alert và quy trình khôi phục.
- Owner, approver và quy trình thay đổi khẩn cấp.

Quyền sửa nameserver hoặc registrar có thể ảnh hưởng toàn bộ domain. Hạn chế quyền theo least privilege, dùng MFA, bảo vệ recovery channel và cảnh báo thay đổi nhạy cảm. API token của DNS automation cần scope theo zone và được luân chuyển theo policy.

## 12. Certificate, DNSSEC và email domain

### 12.1 Certificate inventory

Đối chiếu hostname với certificate đang dùng, SAN, wildcard, issuer, expiry và owner. Certificate mới có thể là tín hiệu subdomain mới; certificate hết hạn hoặc không khớp hostname có thể gây gián đoạn hoặc làm suy giảm bảo vệ TLS.

Certificate Transparency giúp phát hiện chứng thư công khai, nhưng không chứng minh endpoint đang hoạt động. Xác minh với certificate inventory, deployment và service owner.

### 12.2 DNSSEC

DNSSEC giúp resolver xác thực tính toàn vẹn và nguồn gốc dữ liệu DNS qua chuỗi tin cậy. Review DS, DNSKEY, signing state, rollover và trạng thái validation. DS không khớp DNSKEY có thể làm resolver validating trả SERVFAIL; key rollover sai trình tự có thể gây mất phân giải.

DNSSEC không thay thế bảo vệ registrar, DNS provider, quyền truy cập hoặc bảo mật ứng dụng đích. Một record được ký hợp lệ vẫn có thể trỏ tới endpoint không an toàn.

### 12.3 Email security records

Kiểm tra MX, SPF, DKIM và DMARC theo mục đích domain. Xác minh record còn phù hợp với mail provider, policy alignment và owner. TXT record cũ có thể giữ quyền xác minh dịch vụ hoặc làm policy email yếu đi.

Không thay đổi record mail khi chưa có owner và kế hoạch kiểm tra gửi/nhận. Một thay đổi sai có thể làm gián đoạn email nghiệp vụ.

## 13. Case study: rà soát subdomain của một doanh nghiệp

### 13.1 Bối cảnh

Một doanh nghiệp có domain chính example.test, sử dụng DNS provider tập trung, CDN và một số SaaS. Inventory hiện có website, API và mail nhưng chưa có danh sách subdomain đầy đủ. Đội bảo mật nhận được yêu cầu xác minh domain public và hostname không rõ owner.

Phạm vi đã được phê duyệt:

- Domain example.test và các zone do tổ chức quản lý.
- DNS provider account của doanh nghiệp.
- Cloud resource thuộc các account được chỉ định.
- Certificate inventory và service catalog nội bộ.
- Chỉ kiểm tra metadata và reachability nhẹ trên hostname được xác nhận thuộc scope.
- Các hostname vendor chỉ được ghi nhận như dependency; không scan hoặc claim tài nguyên của provider.

### 13.2 Thu thập và đối chiếu

Nhóm review:

1. Xuất danh sách domain từ registrar và zone từ DNS provider.
2. Thu thập A, AAAA, CNAME, NS, MX, TXT, CAA và DNSSEC metadata.
3. Đối chiếu CT hostname với service catalog.
4. Ghép target cloud/CDN với resource inventory.
5. Đối chiếu access log và deployment manifest trong cửa sổ quan sát.
6. Xác nhận owner, purpose, environment và data classification.

### 13.3 Kết quả mẫu

| Hostname | Record/target | Mục đích | Trạng thái | Hành động |
|---|---|---|---|---|
| www.example.test | A/AAAA tới CDN | Website public | Active, owner xác nhận | Giữ và giám sát |
| api.example.test | CNAME tới API gateway | API khách hàng | Active, public | Review auth, WAF và API inventory |
| admin.example.test | A tới public load balancer | Quản trị | Exposure cần xác minh | Xác minh source restriction và identity |
| staging.example.test | CNAME tới staging platform | Kiểm thử | Active, chưa xác nhận dữ liệu | Xác minh owner, dữ liệu và access policy |
| old-campaign.example.test | CNAME tới SaaS cũ | Campaign đã kết thúc | Target không còn owner | Xác minh dangling record, gỡ theo change |
| mail.example.test | MX/TXT | Email | Active | Giữ, review SPF/DKIM/DMARC |
| unknown.example.test | A tới cloud IP | Chưa rõ | Unknown owner | Tìm owner và xác minh exposure |

Đây là dữ liệu giả lập để minh họa cách ghi inventory, không phải phát hiện từ một domain thật.

### 13.4 Quyết định xử lý

- www và api được giữ trong inventory, owner xác nhận và gắn lịch review.
- admin được ưu tiên kiểm tra network path, authentication, MFA và logging.
- staging được owner xác nhận có dữ liệu test; cần giới hạn nguồn và loại bỏ secret production.
- old-campaign được xác nhận không còn consumer. Owner phê duyệt gỡ CNAME, sau đó kiểm tra authoritative DNS và resolver.
- unknown được giao cho cloud team xác định resource ID và owner trước khi quyết định giữ hoặc decommission.

Không xóa đồng loạt các record chưa rõ mục đích. Mỗi thay đổi phải có owner, dependency review, change record và xác minh sau triển khai.

## 14. Thiết kế schema inventory domain/subdomain

Một bản ghi nên có các nhóm trường:

| Nhóm | Trường gợi ý |
|---|---|
| Identity | domain_id, fqdn, parent_domain, canonical_name |
| Ownership | registrar, registrant, zone_owner, technical_owner, business_owner |
| DNS | record_type, record_value, ttl, nameserver, dnssec_state |
| Target | target_hostname, provider, cloud_resource_id, target_owner |
| Exposure | public/private, network_zone, ipv4, ipv6, ingress |
| Application | service_id, application, environment, purpose |
| Data | data_classification, authentication, sensitive_function |
| Dependency | upstream, downstream, vendor, certificate, mail |
| Lifecycle | active, deprecated, temporary, unknown, removed |
| Evidence | source, observed_at, last_seen, request/change_id, confidence |
| Governance | approval, exception, review_date, expiry, remediation_owner |

Không lưu API token, registrar password, private key hoặc secret vào inventory. Lưu tham chiếu tới hệ thống quản lý credential và kho evidence được kiểm soát.

### Trạng thái lifecycle

- **Active:** owner xác nhận và có bằng chứng dịch vụ đang được sử dụng.
- **Temporary:** có mục đích và ngày hết hạn rõ ràng.
- **Deprecated:** có kế hoạch ngừng nhưng cần xác minh consumer.
- **Inactive candidate:** chưa quan sát thấy hoạt động trong cửa sổ dữ liệu.
- **Unknown:** chưa rõ owner, purpose hoặc target ownership.
- **Removed:** record và dependency đã được gỡ, có bằng chứng sau thay đổi.
- **Out of scope:** không thuộc quyền quản lý hoặc phạm vi review hiện tại.

Giữ lịch sử thay đổi. Không ghi đè record cũ khi target thay đổi; lịch sử có thể giúp điều tra takeover, drift hoặc sự cố định tuyến.

## 15. Ưu tiên rủi ro domain/subdomain

Ưu tiên review dựa trên nhiều yếu tố:

- Domain có vai trò authentication, customer portal, payment hoặc admin không?
- Hostname có public exposure hoặc truy cập từ partner không?
- Có xử lý dữ liệu nhạy cảm hoặc session cookie không?
- Target có phải tài nguyên bên thứ ba và còn được kiểm soát không?
- Có dangling CNAME, delegation không rõ hoặc owner gap không?
- Registrar/DNS account có MFA, lock và audit không?
- DNSSEC và certificate lifecycle có được quản lý không?
- Có dependency tới nhiều ứng dụng hoặc nhiều tenant không?
- Thay đổi có được phê duyệt và có bằng chứng không?

### Ma trận tham khảo

| Tình trạng | Mức ưu tiên gợi ý | Hướng xử lý |
|---|---|---|
| Registrar hoặc NS thay đổi không rõ lý do | Critical | Xác minh quyền kiểm soát domain và xử lý theo incident process. |
| Dangling record có khả năng takeover trên host quan trọng | High | Xác minh target và gỡ/khôi phục theo change khẩn cấp. |
| Admin hoặc auth subdomain public không đúng policy | High | Thu hẹp exposure và xác minh identity controls. |
| Unknown public hostname có dữ liệu hoặc quyền cao | High | Xác minh owner, service và access path. |
| Staging public, dữ liệu test và không có secret | Medium | Giới hạn truy cập, kiểm tra drift và owner. |
| Temporary domain hết hạn nhưng không còn record | Low/cleanup | Đóng lifecycle và lưu lịch sử. |

Điều chỉnh theo bằng chứng, khả năng khai thác và business impact. Không dùng nhãn mức độ để thay thế việc xác minh target và owner.

## 16. Remediation và xác minh sau thay đổi

Các hành động có thể gồm:

- Xóa record không còn cần thiết sau khi owner xác nhận không có consumer.
- Sửa target sai hoặc trỏ về tài nguyên đã được xác minh.
- Khôi phục tài nguyên vendor nếu vẫn cần sử dụng và hợp đồng còn hiệu lực.
- Thu hẹp exposure qua private DNS, firewall, gateway hoặc source restriction.
- Chuyển quyền quản lý zone về account có kiểm soát.
- Bảo vệ registrar bằng MFA, lock, least privilege và audit.
- Sửa DNSSEC, CAA, SPF, DKIM hoặc DMARC theo change plan.
- Cập nhật service catalog, owner, dependency và ngày review.

Sau thay đổi:

1. Đọc lại authoritative zone và xác nhận record đúng.
2. Kiểm tra NS/delegation và DNSSEC validation khi có thay đổi liên quan.
3. Kiểm tra resolver đại diện, ghi TTL và propagation delay.
4. Xác minh endpoint hoặc dịch vụ hợp lệ vẫn hoạt động.
5. Xác nhận target cũ không còn được công bố ngoài dự kiến.
6. Cập nhật inventory và lưu change ID, approver, timestamp cùng evidence.

Không kết luận propagation hoàn tất toàn cầu chỉ từ một resolver. Cache và TTL có thể khiến kết quả khác nhau trong một khoảng thời gian.

## 17. Theo dõi thay đổi liên tục

Đưa domain review vào quy trình vòng đời:

- Khi đăng ký hoặc gia hạn domain.
- Khi tạo zone, subdomain, delegation hoặc nameserver.
- Khi triển khai ứng dụng, API, CDN, load balancer hoặc SaaS.
- Khi cấp hoặc thu hồi certificate.
- Khi thay đổi registrar, DNS provider, API token hoặc owner.
- Khi migration, đổi vendor hoặc kết thúc campaign.
- Khi decommission service hoặc cloud resource.
- Theo chu kỳ để tìm unknown owner, stale record và dangling target.

Kết hợp event-based monitoring từ registrar/DNS provider với snapshot/reconciliation định kỳ. Event giúp phát hiện thay đổi sớm; reconciliation phát hiện event bị mất hoặc nguồn dữ liệu chưa đồng bộ.

### Chỉ số theo dõi

- Domain coverage: tỷ lệ domain trong scope có owner và registrar được xác nhận.
- Subdomain owner coverage: tỷ lệ hostname có technical/business owner.
- DNS freshness: tỷ lệ record được đối soát trong thời hạn mục tiêu.
- Unknown hostname rate: tỷ lệ hostname chưa rõ mục đích hoặc owner.
- Dangling record count: số record có target không còn được kiểm soát.
- Public exposure review coverage: tỷ lệ hostname public đã được xác minh.
- DNSSEC coverage: tỷ lệ zone áp dụng và kiểm tra validation theo policy.
- Expired exception count: số ngoại lệ hoặc domain tạm thời đã quá hạn.
- Change detection latency: thời gian từ thay đổi đến khi cảnh báo được phát.

Mỗi chỉ số phải nêu scope, mẫu số, nguồn và thời điểm. Không dùng số hostname đã thu thập làm bằng chứng rằng toàn bộ domain của tổ chức đã được khám phá.

## 18. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ dùng CT log để lập inventory | Không bao phủ mọi hostname và không chứng minh trạng thái hiện tại. | Kết hợp registrar, DNS zone, cloud và service catalog. |
| Coi mọi hostname phát hiện được là thuộc tổ chức | Có thể là vendor, partner hoặc domain ngoài scope. | Xác minh ownership và quyền quản lý. |
| Chỉ kiểm tra A record | Bỏ sót CNAME, AAAA, NS, MX, TXT và DNSSEC. | Review toàn bộ record liên quan. |
| Dựa vào IP để gộp hostname | CDN và hosting dùng chung IP cho nhiều dịch vụ. | Dùng FQDN, routing, certificate và owner. |
| Coi không có traffic là đã ngừng | Endpoint có thể chỉ hoạt động theo lịch. | Xác minh owner, consumer và cửa sổ quan sát. |
| Thử claim target để chứng minh takeover | Có thể chiếm tài nguyên của bên thứ ba. | Dùng bằng chứng provider, account ownership và môi trường test được phép. |
| Xóa record không rõ mục đích ngay | Có thể làm hỏng dịch vụ hoặc tích hợp. | Xác minh owner/dependency và dùng change process. |
| Bỏ qua registrar account | Kẻ tấn công có thể đổi nameserver hoặc recovery. | Bảo vệ account, MFA, lock, audit và cảnh báo. |
| Không lưu lịch sử DNS | Mất bằng chứng điều tra và khó xác định thời điểm thay đổi. | Giữ snapshot, timestamp và provenance. |

## 19. Checklist domain và subdomain review

- [ ] Scope domain, zone, registrar, provider và out of scope đã được xác định.
- [ ] Ownership được xác minh bằng registrar, DNS provider, hợp đồng hoặc owner record.
- [ ] Nguồn DNS, CT, cloud, service catalog và telemetry được đối chiếu.
- [ ] Hostname được chuẩn hóa, phân biệt wildcard, alias và canonical target.
- [ ] A, AAAA, CNAME, NS, MX, TXT, CAA, SRV và DNSSEC được review phù hợp.
- [ ] Mỗi subdomain có purpose, environment, exposure và owner.
- [ ] Vendor/partner hostname được ghi như dependency và tôn trọng phạm vi kiểm thử.
- [ ] Dangling record và target không còn được kiểm soát được xác minh.
- [ ] Admin, auth, staging và management hostname được review exposure.
- [ ] Registrar, DNS provider, API token, MFA, lock và audit được bảo vệ.
- [ ] Certificate, DNSSEC và email security record có owner và lifecycle.
- [ ] Unknown, temporary và deprecated hostname có hạn xử lý.
- [ ] Thay đổi DNS được phê duyệt, lưu lịch sử và xác minh sau triển khai.
- [ ] Inventory có source, timestamp, confidence và review date.

## 20. Tự kiểm tra

**Tình huống 1:** CT log cho thấy một subdomain mới nhưng hostname không có trong service catalog. Có thể kết luận đây là shadow IT không?

**Gợi ý trả lời:** Chưa. CT chỉ cho biết hostname xuất hiện trong certificate. Cần đối chiếu DNS, registrar, cloud resource, vendor, deployment và owner trước khi phân loại.

**Tình huống 2:** Một CNAME trỏ tới SaaS đã ngừng sử dụng. Có thể kết luận subdomain takeover chắc chắn xảy ra không?

**Gợi ý trả lời:** Không. Đây là dangling record và cần đánh giá điều kiện takeover theo provider, trạng thái tenant và khả năng đăng ký lại. Không claim tài nguyên thật để thử; xác minh bằng account/provider evidence và gỡ record theo change process.

**Tình huống 3:** Một hostname không có request trong access log 90 ngày. Có thể xóa record không?

**Gợi ý trả lời:** Chưa. Xác minh cửa sổ quan sát, job theo lịch, consumer đối tác, owner và dependency. Đánh dấu inactive candidate cho tới khi có xác nhận decommission.

**Bài tập áp dụng:** Chọn một domain do tổ chức quản lý trong môi trường được phê duyệt. Kết hợp zone export, registrar record, certificate inventory và service catalog để lập danh sách hostname. Với mỗi subdomain, ghi record type/target, purpose, owner, environment, exposure, data/service dependency, lifecycle, evidence và confidence. Chọn một CNAME có target bên ngoài để thực hiện review ownership bằng metadata và tài liệu provider; đề xuất quyết định keep/restrict/remove cùng kế hoạch xác minh sau thay đổi. Không scan hoặc claim tài nguyên ngoài scope.

## Kết luận

Domain và subdomain review giúp tổ chức biết những tên miền nào đang công bố dịch vụ, ai kiểm soát chúng và chúng dẫn tới tài sản nào. Cần kết hợp registrar, DNS, certificate, cloud inventory, service catalog và telemetry; xác minh ownership, target, exposure, lifecycle và dependency; đặc biệt rà soát dangling record cùng quyền quản trị domain. Inventory có bằng chứng, lịch sử và owner giúp phát hiện hostname bị bỏ sót, shadow IT, cấu hình sai và nguy cơ takeover. Review cần lặp lại theo thay đổi hạ tầng và luôn tuân thủ phạm vi được ủy quyền.
