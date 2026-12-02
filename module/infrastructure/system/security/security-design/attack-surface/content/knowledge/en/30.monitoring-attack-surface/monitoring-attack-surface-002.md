# DNS change monitoring (giám sát thay đổi DNS)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao thay đổi DNS có thể làm thay đổi bề mặt tấn công và đường đi của lưu lượng.
- Kiểm kê zone, registrar, nameserver, delegation, record và chủ sở hữu domain trong phạm vi tổ chức.
- Phân biệt thay đổi DNS hợp lệ, thay đổi ngoài dự kiến, record lỗi thời và dấu hiệu chiếm quyền domain.
- Thiết kế giám sát thay đổi cho A/AAAA, CNAME, MX, NS, TXT, SRV, CAA, DNSSEC và TTL.
- Kết hợp audit log của nhà cung cấp, DNS query, passive DNS và dữ liệu chứng thư để xác minh thay đổi.
- Xây dựng quy trình cảnh báo, điều tra, khôi phục và kiểm thử liên tục.

## 1. DNS change monitoring là gì?

DNS (Domain Name System) ánh xạ tên miền và tên dịch vụ sang địa chỉ hoặc thông tin định tuyến. Ứng dụng, người dùng, hệ thống email, API gateway, load balancer và dịch vụ cloud dựa vào DNS để tìm endpoint. Một thay đổi DNS có thể chuyển lưu lượng tới máy chủ khác, mở endpoint mới, làm ngừng dịch vụ hoặc khiến một tên miền trỏ tới tài nguyên không còn được kiểm soát.

**DNS change monitoring** là quá trình ghi nhận, so sánh và xác minh các thay đổi trong hệ thống DNS cùng các thành phần quản lý domain. Phạm vi gồm registrar, nameserver, zone delegation, DNS record, DNSSEC, TTL, dynamic update và cấu hình nhà cung cấp DNS.

Giám sát cần trả lời:

- Ai hoặc hệ thống nào thay đổi domain, zone, record hoặc nameserver?
- Thay đổi nào đã được phê duyệt và thay đổi nào nằm ngoài kế hoạch?
- Tên miền hiện trỏ tới endpoint nào, endpoint đó thuộc ai và có còn hoạt động không?
- Một record cũ có tạo cơ hội subdomain takeover hoặc làm lộ dịch vụ không?
- Thay đổi có ảnh hưởng tới website, API, email, xác thực, chứng thư hoặc luồng dữ liệu nào?
- Có thể khôi phục trạng thái trước đó và xác minh propagation trên các resolver không?

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, DNS là một phần của inventory tài sản và điểm vào. Thay đổi DNS có thể làm xuất hiện public endpoint mới, chuyển traffic qua hạ tầng khác, phá vỡ trust boundary hoặc mở đường tới dịch vụ không được kiểm soát. Vì vậy, DNS cần được theo dõi như một cấu hình bảo mật có lịch sử và owner.

## 2. Vì sao thay đổi DNS ảnh hưởng tới bề mặt tấn công?

DNS không trực tiếp xác thực người dùng hay cấp quyền ứng dụng, nhưng nó điều khiển cách client tìm tới dịch vụ. Khi bản ghi hoặc delegation thay đổi, client có thể kết nối tới endpoint khác mà không cần thay đổi URL hoặc cấu hình ứng dụng.

Các rủi ro thường gặp:

- **Traffic redirection:** A/AAAA hoặc CNAME bị đổi khiến client kết nối tới địa chỉ ngoài dự kiến.
- **Subdomain takeover:** CNAME trỏ tới dịch vụ bên ngoài đã bị xóa hoặc bỏ liên kết; kẻ khác có thể đăng ký lại tài nguyên đích và kiểm soát subdomain.
- **Domain/zone takeover:** nameserver, registrar hoặc delegation bị thay đổi trái phép, cho phép kiểm soát nhiều record.
- **Email routing abuse:** MX, SPF, DKIM hoặc DMARC thay đổi làm gián đoạn nhận thư hoặc hỗ trợ giả mạo email.
- **Certificate issuance risk:** DNS validation record hoặc quyền quản lý zone bị lạm dụng để chứng minh quyền kiểm soát tên miền.
- **Service exposure:** record mới công bố hostname hoặc endpoint chưa được đánh giá bảo mật.
- **Availability impact:** record bị xóa, TTL thay đổi hoặc delegation sai khiến dịch vụ không phân giải được.
- **Trust boundary change:** dịch vụ nội bộ bị trỏ qua proxy, CDN, vendor hoặc endpoint ngoài mà chưa được đánh giá.

DNS change monitoring cũng giúp phát hiện thay đổi vô tình do automation, lỗi thao tác hoặc migration. Không phải mọi thay đổi bất thường đều là tấn công; cần đối chiếu change request, owner, thời điểm và bằng chứng từ nhà cung cấp.

## 3. Kiểm kê domain và cấu trúc DNS

Trước khi giám sát, xác định toàn bộ tên miền và nơi quản lý:

- Domain đăng ký tại registrar nào, ai là registrant/contact và ngày gia hạn.
- Nameserver authoritative đang được ủy quyền và nhà cung cấp DNS nào quản lý zone.
- Zone nội bộ, public zone, split-horizon DNS và private DNS namespace.
- Subdomain, wildcard record, delegated subzone và domain phụ do vendor quản lý.
- Tên miền dùng cho website, API, email, SSO, VPN, admin, monitoring, staging và development.
- Certificate, DNS validation, ACME challenge và các dịch vụ phụ thuộc record.
- Tài khoản, API token, automation identity và quyền chỉnh sửa DNS.

### Các loại record cần theo dõi

| Record | Chức năng | Rủi ro khi thay đổi ngoài dự kiến |
|---|---|---|
| A | Ánh xạ hostname sang IPv4. | Chuyển traffic tới IP không được kiểm soát hoặc endpoint mới. |
| AAAA | Ánh xạ hostname sang IPv6. | Mở đường truy cập qua IPv6 dù IPv4 đã được bảo vệ. |
| CNAME | Bí danh trỏ tới hostname khác. | Dangling CNAME hoặc chuyển hướng sang vendor/endpoint khác. |
| MX | Xác định mail exchanger. | Chuyển luồng email hoặc làm gián đoạn nhận thư. |
| NS | Xác định nameserver authoritative hoặc delegation. | Thay đổi quyền kiểm soát zone hoặc subzone. |
| TXT | Chứa dữ liệu xác minh và policy như SPF, DKIM, DMARC. | Thay đổi xác minh domain, mail policy hoặc tích hợp SaaS. |
| SRV | Công bố dịch vụ và cổng cho client. | Công bố endpoint dịch vụ hoặc chuyển client sang host khác. |
| CAA | Giới hạn CA được phép cấp chứng thư. | Mở rộng hoặc thu hẹp quyền cấp certificate. |
| PTR | Reverse DNS. | Làm sai ánh xạ địa chỉ về tên, ảnh hưởng kiểm tra và vận hành. |
| DS/DNSKEY | Liên kết và xác minh DNSSEC. | Làm lỗi chuỗi tin cậy DNSSEC hoặc cho phép thay đổi dữ liệu không được xác thực. |

Không phải mọi record đều có cùng mức quan trọng. Ưu tiên domain xác thực, API, admin, email, payment, customer portal, domain dùng cho certificate và domain có dữ liệu nhạy cảm.

## 4. Nguồn dữ liệu giám sát

### 4.1 Audit log của registrar và DNS provider

Đây thường là nguồn tốt để biết ai thay đổi zone, record, nameserver, DNSSEC, account, API token hoặc quyền truy cập. Thu thập actor, thời gian, source IP nếu có, operation, resource, before/after value, request ID và kết quả. Bật audit cho cả thao tác qua console, API và automation.

### 4.2 DNS zone export và API snapshot

Lưu snapshot định kỳ hoặc theo sự kiện để so sánh trạng thái zone. Chuẩn hóa record name, type, value, TTL, routing policy, health check và metadata. Snapshot giúp phát hiện thay đổi nhưng không luôn cho biết ai thực hiện; cần kết hợp audit event.

### 4.3 DNS query và resolver telemetry

Resolver log cho biết client nào truy vấn tên nào và kết quả phân giải. Dữ liệu này hữu ích để xác định record còn được sử dụng, phát hiện tên mới hoặc truy vấn bất thường. Tuy nhiên, query log không thay thế audit thay đổi cấu hình và có thể không bao phủ resolver bên ngoài hoặc client dùng cache riêng.

### 4.4 Passive DNS và dữ liệu quan sát bên ngoài

Passive DNS có thể cho thấy lịch sử phân giải quan sát được từ các nguồn bên ngoài. Nó giúp phát hiện IP hoặc CNAME thay đổi, nhưng có thể trễ, không đầy đủ và không phải nguồn authoritative. Dùng như tín hiệu bổ sung, không làm bằng chứng duy nhất về trạng thái hiện tại.

### 4.5 Certificate Transparency và inventory chứng thư

Certificate Transparency log có thể phát hiện chứng thư mới được cấp cho domain hoặc subdomain. Kết hợp với DNS change monitoring để nhận diện hostname mới, tên miền thử nghiệm bị công bố hoặc thay đổi trong quá trình cấp chứng thư. Một chứng thư mới không tự chứng minh có thay đổi DNS trái phép; cần xác minh owner, CA, validation method và change request.

## 5. Thiết lập baseline và phân loại thay đổi

Baseline DNS là trạng thái mong muốn đã được owner xác nhận, bao gồm record, nameserver, DNSSEC, TTL, routing policy và quyền quản trị. Mỗi domain/zone cần có owner kỹ thuật, owner nghiệp vụ, mục đích, criticality và nguồn quản lý.

Phân loại thay đổi:

- **Approved:** có change request, owner và thời điểm triển khai hợp lệ.
- **Expected automation:** do pipeline hoặc controller đã đăng ký thực hiện theo policy.
- **Unplanned:** thay đổi không có trong lịch nhưng có thể là thao tác vận hành hợp lệ; cần xác minh.
- **Unauthorized/suspicious:** actor, nguồn, giá trị hoặc phạm vi không phù hợp; cần điều tra ngay.
- **Stale/deprecated:** record không còn owner hoặc target đã bị gỡ.
- **Failed/inconsistent:** thay đổi một phần, propagation không đồng nhất hoặc DNSSEC validation lỗi.

Baseline cần lưu lịch sử thay đổi. Không ghi đè snapshot cũ vì nó có thể là bằng chứng để khôi phục và điều tra.

## 6. Quy trình giám sát thay đổi DNS

1. **Kiểm kê phạm vi:** lập danh sách domain, zone, registrar, nameserver, owner và provider.
2. **Thu thập baseline:** lấy zone snapshot, DNSSEC state, TTL, delegation, account policy và quyền API.
3. **Kết nối audit:** nhận event từ registrar, DNS provider, IAM và hệ thống change management.
4. **Chuẩn hóa sự kiện:** chuyển record name, type, value, actor, time và resource ID về schema thống nhất.
5. **So sánh trước/sau:** xác định record được thêm, sửa, xóa, đổi TTL, đổi routing hoặc thay delegation.
6. **Đánh giá ngữ cảnh:** đối chiếu change request, owner, automation identity, môi trường và mức quan trọng.
7. **Kiểm tra tác động:** xác định hostname, service, certificate, email flow, API và data flow liên quan.
8. **Phát cảnh báo:** ưu tiên thay đổi nameserver, registrar, DNSSEC, record quản trị, auth, API và record trỏ tới tài nguyên chưa xác nhận.
9. **Xác minh propagation:** kiểm tra authoritative server và một số recursive resolver phù hợp; ghi nhận TTL và thời gian quan sát.
10. **Đóng hoặc điều tra:** cập nhật trạng thái, lưu bằng chứng, khôi phục nếu cần và điều chỉnh baseline sau thay đổi hợp lệ.

```mermaid
flowchart TD
    A[Registrar / DNS provider / DNSSEC event] --> B[Chuẩn hóa sự kiện]
    B --> C[So sánh với baseline]
    C --> D{Có change request hoặc automation hợp lệ?}
    D -- Có --> E[Xác minh owner và tác động]
    D -- Không --> F[Phân loại bất thường]
    F --> G[Điều tra và containment]
    E --> H[Kiểm tra propagation và service]
    G --> H
    H --> I[Lưu bằng chứng và cập nhật baseline]
```

## 7. Phát hiện thay đổi DNS nguy hiểm

### 7.1 Thay đổi registrar hoặc nameserver

Đây là thay đổi có phạm vi ảnh hưởng rộng vì có thể chuyển quyền quản lý domain hoặc toàn bộ zone. Cảnh báo khi registrant, account owner, recovery email, MFA, registrar lock, nameserver hoặc delegation thay đổi. Xác minh bằng kênh độc lập và quy trình phê duyệt domain.

### 7.2 Thay đổi A/AAAA/CNAME

So sánh IP/target cũ và mới với inventory tài sản. Một địa chỉ mới có thể thuộc load balancer hợp lệ hoặc vendor, nhưng cũng có thể là endpoint chưa được quản lý. Kiểm tra ownership, TLS certificate, service response, routing và change ticket.

### 7.3 Dangling CNAME và subdomain takeover

Dangling CNAME xảy ra khi record vẫn trỏ tới một dịch vụ bên ngoài nhưng tài nguyên đích đã bị xóa, bỏ liên kết hoặc không còn được tổ chức kiểm soát. Nếu nhà cung cấp cho phép người khác đăng ký lại tài nguyên cùng tên, kẻ tấn công có thể kiểm soát nội dung được phục vụ dưới subdomain của tổ chức.

Quy trình kiểm tra:

1. Lập danh sách CNAME và target theo zone.
2. Đối chiếu target với inventory dịch vụ/vendor và hợp đồng.
3. Xác minh resource đích còn tồn tại và thuộc account của tổ chức hay vendor được ủy quyền.
4. Kiểm tra trạng thái DNS, TLS và phản hồi dịch vụ trong phạm vi được phép.
5. Nếu target không còn được kiểm soát, gỡ record hoặc khôi phục tài nguyên theo change process.
6. Theo dõi các subdomain không có owner hoặc không có traffic nhưng vẫn được công bố.

Không thử claim hoặc đăng ký tài nguyên của bên thứ ba để kiểm chứng takeover trên hệ thống thật nếu chưa có ủy quyền và kế hoạch kiểm thử riêng. Có thể xác minh bằng trạng thái provider, hợp đồng, account ownership và môi trường thử nghiệm.

### 7.4 Thay đổi MX, SPF, DKIM và DMARC

MX quyết định mail exchanger. TXT record có thể chứa SPF, DKIM selector hoặc DMARC policy. Thay đổi sai có thể chuyển email tới máy chủ khác, làm mất khả năng xác thực hoặc giảm chính sách chống giả mạo. Giám sát cả record và nội dung policy; tránh cảnh báo chỉ theo chuỗi thô nếu thứ tự hoặc format có thể thay đổi hợp lệ.

### 7.5 Thay đổi CAA và DNS validation

CAA giới hạn CA được phép cấp chứng thư cho domain. Thay đổi CAA có thể mở rộng hoặc chặn CA. DNS TXT dùng cho ACME hoặc xác minh vendor có thể được thêm/xóa theo chu kỳ; cần xác định automation identity và thời hạn. Record validation tồn tại lâu hơn nhu cầu có thể tạo rủi ro quản trị và làm inventory khó hiểu.

### 7.6 Thay đổi DNSSEC

DNSSEC dùng chữ ký số để xác thực dữ liệu DNS. Theo dõi DNSKEY, DS, thuật toán, key tag, trạng thái ký zone, rollover và thời hạn chữ ký. Thay đổi DS ở parent không khớp DNSKEY của child có thể khiến resolver validating trả lỗi SERVFAIL. Xóa hoặc thay khóa không đúng thứ tự có thể làm mất khả năng phân giải.

DNSSEC bảo vệ tính xác thực của dữ liệu DNS theo chuỗi tin cậy; nó không bảo đảm record trỏ tới ứng dụng an toàn hoặc người quản trị domain không bị chiếm. Quản lý registrar và quyền zone vẫn cần được bảo vệ.

## 8. TTL, cache và propagation

TTL (time to live) quyết định thời gian resolver có thể cache record. Khi thay đổi record, resolver có thể tiếp tục trả giá trị cũ cho tới khi cache hết hạn. Một số provider có routing policy, health check hoặc propagation riêng.

Khi điều tra:

- Ghi TTL trước và sau thay đổi.
- Xác định thời điểm thay đổi tại authoritative provider.
- Kiểm tra authoritative nameserver và một số recursive resolver đại diện.
- Phân biệt propagation delay với thay đổi trái phép hoặc cấu hình split-horizon.
- Không kết luận thay đổi đã có hiệu lực toàn cầu chỉ từ một resolver.
- Với migration, hạ TTL trước theo kế hoạch và khôi phục TTL phù hợp sau khi hoàn tất.

TTL thấp giúp thay đổi lan nhanh hơn nhưng tăng truy vấn và có thể ảnh hưởng hiệu năng. TTL cao giảm tải resolver nhưng kéo dài thời gian chuyển đổi hoặc khôi phục. Chọn TTL theo mục đích và khả năng vận hành.

## 9. Phân tích tác động tới attack surface

Mỗi thay đổi cần được nối với tài sản và luồng liên quan:

| DNS change | Tài sản/luồng cần kiểm tra | Tác động tiềm năng |
|---|---|---|
| A/AAAA đổi IP | Load balancer, host, firewall, certificate, API. | Traffic tới endpoint mới hoặc public exposure. |
| CNAME đổi target | Vendor service, CDN, SaaS, storage website. | Thay đổi trust boundary hoặc takeover risk. |
| NS/delegation đổi | Domain, subdomain, DNS provider và registrar. | Mất quyền kiểm soát zone hoặc toàn domain. |
| MX/TXT đổi | Mail gateway, SPF/DKIM/DMARC, vendor email. | Mail routing hoặc spoofing risk. |
| CAA đổi | Certificate authority và TLS certificate lifecycle. | Mở rộng CA được phép cấp chứng thư. |
| DS/DNSKEY đổi | DNSSEC chain và recursive resolver. | Lỗi phân giải hoặc suy giảm xác thực DNS. |
| TTL đổi | Resolver cache, failover và migration. | Kéo dài exposure hoặc thay đổi availability. |

Ví dụ, một subdomain `api` đổi CNAME từ load balancer do tổ chức quản lý sang target SaaS. Cần xác minh hợp đồng, account ownership, TLS, data processing, authentication, logging và quyền quản lý target. Chỉ kiểm tra record mới phân giải thành công là chưa đủ.

## 10. Ví dụ thực tế: xử lý thay đổi CNAME bất thường

Một DNS monitoring system phát hiện `portal.example.test` đổi CNAME từ `portal-prod.vendor.example` sang `portal-new.vendor.example` vào ngoài cửa sổ thay đổi.

Quy trình điều tra:

1. Lấy audit event từ DNS provider: actor, source, timestamp, before/after value và request ID.
2. Kiểm tra registrar/zone account có thay đổi owner, token hoặc MFA gần đây không.
3. Đối chiếu change request và owner của portal.
4. Xác minh target mới thuộc vendor đã được phê duyệt và account của tổ chức.
5. Kiểm tra certificate, endpoint, authentication và data flow của portal.
6. Nếu không được phê duyệt, dùng quy trình containment để khôi phục record đã xác minh, thu hồi token/credential bị nghi ngờ và giữ audit evidence.
7. Kiểm tra authoritative server và resolver sau khi khôi phục; ghi nhận propagation delay.
8. Review các thay đổi khác trong zone và tài khoản quản lý cùng thời điểm.

```mermaid
flowchart TD
    A[CNAME change alert] --> B[Kiểm tra actor và before/after]
    B --> C{Change được phê duyệt?}
    C -- Có --> D[Xác minh target, owner và certificate]
    C -- Không --> E[Kiểm tra account/credential và zone]
    E --> F[Containment và restore record đã xác minh]
    D --> G[Kiểm tra propagation và service]
    F --> G
    G --> H[Giữ audit evidence và cập nhật baseline]
```

Không nên tự động hoàn nguyên mọi thay đổi không có ticket vì một số automation hợp lệ có thể không tạo change request truyền thống. Dùng allowlist có owner, identity, scope và thời hạn; các thay đổi còn lại cần xác minh.

## 11. Cảnh báo và ưu tiên

Mức ưu tiên nên dựa trên phạm vi ảnh hưởng và khả năng kiểm soát:

- **Critical:** registrar/account takeover, nameserver/delegation trái phép, DNSSEC bị thay đổi không rõ lý do cho domain trọng yếu, record auth/admin/payment chuyển tới endpoint không xác minh.
- **High:** A/AAAA/CNAME của dịch vụ quan trọng đổi ngoài kế hoạch, dangling CNAME có khả năng takeover, MX hoặc mail policy thay đổi bất thường.
- **Medium:** TTL, CAA, TXT hoặc SRV thay đổi không có owner rõ ràng nhưng tác động chưa xác định.
- **Low/informational:** thay đổi hợp lệ đã được phê duyệt, record test trong scope riêng hoặc thay đổi metadata không ảnh hưởng luồng.

Điều chỉnh theo criticality của domain, mức exposure, dữ liệu, danh tính và thời gian phát hiện. Một thay đổi TXT có thể rất quan trọng nếu nó liên quan tới xác minh quyền domain hoặc mail authentication.

## 12. Quy trình ứng phó sự cố DNS

1. **Xác nhận alert:** kiểm tra nguồn event, timestamp, zone, record và thay đổi before/after.
2. **Đánh giá quyền kiểm soát:** kiểm tra registrar, DNS provider, identity, API token, MFA và account recovery.
3. **Đánh giá tác động:** xác định service, user, email, certificate, API và dữ liệu bị ảnh hưởng.
4. **Containment:** thu hồi token, khóa session, giới hạn quyền hoặc khôi phục record theo change process đã xác minh.
5. **Kiểm tra propagation:** xác minh authoritative DNS, recursive resolver và TTL/cache.
6. **Rà soát liên quan:** kiểm tra các domain/zone khác, certificate mới, endpoint mới và thay đổi identity cùng thời điểm.
7. **Khôi phục:** xác nhận dịch vụ, TLS, mail, authentication và logging hoạt động đúng.
8. **Hậu kiểm:** lưu evidence, xác định root cause, cập nhật allowlist, baseline và quy trình phê duyệt.

Nếu nghi ngờ registrar account bị chiếm, cần dùng kênh liên hệ độc lập đã đăng ký trước và quy trình khôi phục của registrar. Không dựa vào email hoặc số điện thoại xuất hiện trong một thông báo đáng ngờ để xác minh.

## 13. Kiểm thử DNS change monitoring

Kiểm thử trong zone thử nghiệm hoặc phạm vi được phê duyệt:

| Ca kiểm thử | Mục tiêu | Kết quả mong đợi |
|---|---|---|
| Record add/update/delete | Phát hiện thay đổi A/AAAA/CNAME/TXT. | Event có actor, timestamp và before/after. |
| Registrar/NS change | Phát hiện thay đổi domain hoặc delegation. | Cảnh báo ưu tiên cao và yêu cầu xác minh độc lập. |
| Unauthorized API token | Dùng identity thử nghiệm ngoài allowlist. | Thao tác bị từ chối hoặc cảnh báo ngay. |
| Dangling CNAME | Tạo target thử nghiệm không còn được quản lý. | Inventory đánh dấu target cần xác minh; không tự claim tài nguyên. |
| TTL change | Thay đổi TTL theo test plan. | Diff ghi nhận giá trị cũ/mới và đánh giá propagation. |
| DNSSEC rollover | Thực hiện rollover trong zone test. | DS/DNSKEY chain hợp lệ, resolver validation thành công. |
| Audit gap | Tạm ngừng collector hoặc audit stream. | Monitoring báo mất nguồn và không coi không có event là không có thay đổi. |
| Propagation | Thay record trong zone test. | Xác minh authoritative và resolver theo TTL; ghi thời gian khác biệt. |
| Approved automation | Pipeline được allowlist thay đổi record. | Event được nhận diện là expected và vẫn lưu audit. |

Không kiểm thử bằng cách chiếm domain, thay đổi DNS production hoặc đăng ký tài nguyên của bên thứ ba khi chưa có ủy quyền cụ thể. Dùng zone test, domain do tổ chức kiểm soát và tài nguyên giả lập.

## 14. Chỉ số và giám sát liên tục

Các chỉ số hữu ích:

- Tỷ lệ domain/zone có audit log và owner xác nhận.
- Thời gian từ khi thay đổi xảy ra đến khi event được nhận và cảnh báo.
- Số thay đổi DNS không có change request hoặc identity được phê duyệt.
- Số record trỏ tới target không còn owner hoặc không xác minh được.
- Số dangling CNAME, stale record và subdomain chưa có owner.
- Số thay đổi NS, registrar, DNSSEC, MX, CAA và auth-related TXT.
- Tỷ lệ DNSSEC validation thành công và số lỗi SERVFAIL liên quan delegation.
- Số ngoại lệ allowlist sắp hết hạn và thời gian xử lý alert.

Theo dõi mất audit stream, quyền API hết hạn, collector không đồng bộ và zone chưa được đăng ký. Một hệ thống không phát cảnh báo có thể đang thiếu dữ liệu, không nhất thiết DNS không có thay đổi.

## 15. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra DNS record định kỳ | Có thể bỏ lỡ thay đổi ngắn hạn hoặc actor. | Kết hợp event audit với snapshot định kỳ. |
| Chỉ theo dõi A record | Bỏ qua NS, CNAME, MX, TXT, CAA và DNSSEC. | Theo dõi toàn bộ record và domain control plane liên quan. |
| Xem passive DNS là nguồn authoritative | Dữ liệu có thể trễ hoặc thiếu. | Đối chiếu DNS provider và authoritative server. |
| Không quản lý dangling CNAME | Subdomain có thể trỏ tới tài nguyên bên ngoài không còn được kiểm soát. | Đối soát target, owner và trạng thái provider định kỳ. |
| Cảnh báo mọi TXT change như nhau | Tạo nhiễu và bỏ sót thay đổi SPF/DKIM/DMARC hoặc domain validation. | Phân tích nội dung, owner và mục đích của record. |
| Không ghi TTL và propagation | Điều tra nhầm cache delay thành thay đổi khác. | Ghi TTL, authoritative state và resolver observations. |
| Bỏ qua registrar account | Kẻ tấn công có thể đổi nameserver hoặc recovery settings. | Bảo vệ registrar, MFA, lock và audit account. |
| Tắt cảnh báo khi automation chạy | Credential automation bị chiếm có thể thay đổi DNS mà không bị phát hiện. | Allowlist theo identity/scope/thời hạn nhưng vẫn audit và kiểm tra diff. |

## 16. Checklist DNS change monitoring

- [ ] Domain, registrar, zone, nameserver, owner và DNS provider đã được kiểm kê.
- [ ] Baseline record, TTL, routing policy, delegation và DNSSEC được lưu có lịch sử.
- [ ] Audit log registrar/provider và quyền API được giám sát.
- [ ] A/AAAA/CNAME/MX/NS/TXT/SRV/CAA/PTR và DS/DNSKEY được theo dõi phù hợp.
- [ ] Thay đổi có actor, timestamp, before/after value và request ID.
- [ ] Allowlist automation có owner, scope và thời hạn; mọi thay đổi vẫn được audit.
- [ ] Dangling CNAME, stale record và subdomain không owner được rà soát.
- [ ] Thay đổi mail, certificate validation và DNSSEC có kiểm tra chuyên biệt.
- [ ] TTL và propagation được ghi nhận khi điều tra hoặc migration.
- [ ] Alert được nối với service, asset, identity và data flow liên quan.
- [ ] Quy trình containment/restore và liên hệ registrar độc lập đã sẵn sàng.
- [ ] Có kiểm thử event, audit gap, DNSSEC rollover và propagation trong zone test.

## 17. Tự kiểm tra

**Tình huống 1:** Một CNAME trỏ tới dịch vụ SaaS không còn được đội ứng dụng sử dụng. Có thể chỉ xóa record ngay không?

**Gợi ý trả lời:** Trước hết xác minh owner, target, hợp đồng và phụ thuộc. Nếu target không còn được kiểm soát hoặc có nguy cơ takeover, xử lý theo change/incident process, lưu bằng chứng và gỡ record khi đã xác nhận không còn consumer hợp lệ.

**Tình huống 2:** DNS provider báo nameserver thay đổi nhưng website vẫn hoạt động bình thường. Có thể bỏ qua alert không?

**Gợi ý trả lời:** Không. Cache và TTL có thể khiến một số resolver vẫn dùng dữ liệu cũ. Cần xác minh registrar, actor, delegation, authoritative server, DNSSEC và account security; kiểm tra propagation từ nhiều resolver.

**Tình huống 3:** Một pipeline hợp lệ thay đổi TXT record mỗi lần cấp chứng thư. Có nên tắt cảnh báo cho TXT không?

**Gợi ý trả lời:** Không nên tắt toàn bộ. Allowlist identity và mục đích automation, giới hạn zone/record và thời hạn; vẫn ghi audit, so sánh giá trị và cảnh báo khi thay đổi vượt phạm vi.

**Bài tập áp dụng:** Chọn một domain do tổ chức kiểm soát. Lập inventory registrar, nameserver, zone và record; ghi owner, TTL, target, mục đích và dịch vụ phụ thuộc. Tạo baseline, xác định các thay đổi có mức ưu tiên cao, thiết kế alert cho NS, CNAME, MX, CAA và DNSSEC, rồi thử nghiệm trong zone riêng. Ghi lại bằng chứng, propagation, quy trình khôi phục và chỉ số theo dõi.

## Kết luận

DNS change monitoring giúp phát hiện khi cách hệ thống công bố và định tuyến dịch vụ thay đổi. Cần theo dõi cả registrar, delegation, record, DNSSEC và quyền quản trị; đối chiếu thay đổi với owner, automation và baseline; kiểm tra target cùng tác động tới service và trust boundary. Audit event, snapshot, resolver telemetry và quy trình ứng phó bổ sung cho nhau để phát hiện thay đổi trái phép, dangling record và lỗi cấu hình trước khi chúng trở thành đường tấn công hoặc sự cố sẵn sàng.
