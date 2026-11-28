# Đánh dấu entry point

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Thiết kế case study**. Bài học hướng dẫn cách nhận diện và đánh dấu entry point trong kiến trúc, luồng dữ liệu và môi trường vận hành để xác định nơi một tác nhân có thể bắt đầu tương tác với hệ thống. Entry point được mô tả chính xác giúp nhóm lập attack path, đánh giá exposure, xác định trust boundary và chọn vị trí cần kiểm soát hoặc kiểm thử.

## 1. Entry point là gì?

**Entry point** là một giao diện, tài sản hoặc cơ chế mà qua đó một người dùng, hệ thống bên ngoài, workload hoặc tác nhân khác có thể gửi dữ liệu, yêu cầu, lệnh hoặc tín hiệu vào một phạm vi hệ thống. Entry point có thể được công khai trên Internet, chỉ truy cập qua mạng nội bộ, dành cho đối tác hoặc chỉ được sử dụng bởi một workload đã xác thực.

Ví dụ về entry point:

- Website, mobile backend, REST/GraphQL API, WebSocket và endpoint upload.
- Listener TCP/UDP, SSH, RDP, database port, VPN và remote access gateway.
- API gateway, reverse proxy, load balancer, ingress controller và CDN origin.
- Login, SSO, federation endpoint, OAuth callback, identity provider và admin console.
- Webhook, message broker, queue consumer, event subscription và callback URL.
- Cloud control plane, serverless trigger, storage endpoint và metadata service.
- CI/CD runner, source repository, artifact registry, package feed và build webhook.
- Email gateway, file transfer, partner integration và thiết bị kết nối mạng.

Entry point không nhất thiết là một lỗ hổng. Nó là vị trí cần hiểu rõ cách truy cập, xác thực, kiểm tra dữ liệu và chuyển tiếp yêu cầu. Một entry point được thiết kế tốt vẫn cần được kiểm kê và giám sát vì cấu hình, phiên bản hoặc phụ thuộc của nó có thể thay đổi.

## 2. Phân biệt entry point, attack surface và trust boundary

- **Entry point:** vị trí hoặc cơ chế bắt đầu tương tác với hệ thống.
- **Attack surface:** tập hợp các entry point cùng tài sản, giao diện, luồng và chức năng có thể bị tác động.
- **Trust boundary:** ranh giới nơi dữ liệu, danh tính hoặc quyền đi từ một miền tin cậy sang miền khác và cần được xác minh.
- **Attack path:** chuỗi bước từ một điểm bắt đầu qua các tài sản và điều kiện để đạt mục tiêu.

Ví dụ, API gateway là entry point; các route, method, header và chức năng phía sau tạo thành một phần attack surface; ranh giới giữa client và gateway là trust boundary; chuỗi từ request công khai đến database có thể là một attack path.

Không đánh dấu toàn bộ một hệ thống là một entry point duy nhất nếu nó có nhiều giao diện với mức exposure và cơ chế xác thực khác nhau. Tách theo giao thức, hostname, route, principal hoặc môi trường khi những yếu tố đó làm thay đổi rủi ro.

## 3. Vì sao cần đánh dấu entry point?

Việc đánh dấu tạo một danh sách có thể kiểm tra và liên kết với kiến trúc. Nó giúp nhóm:

- Nhìn thấy các điểm có thể nhận dữ liệu hoặc lệnh từ miền khác.
- Phân biệt public, partner, internal, management và workload-only access.
- Xác định nơi cần authentication, authorization, input validation và rate limiting.
- Theo dõi dữ liệu qua gateway, service, queue và storage.
- Phát hiện endpoint cũ, route thử nghiệm, cổng quản trị hoặc tài nguyên mồ côi.
- Xác định vị trí thu thập log, telemetry và bằng chứng kiểm thử.
- Ưu tiên entry point theo exposure, độ nhạy cảm và đường dẫn đến tài sản quan trọng.

Nếu không có inventory entry point, nhóm có thể chỉ kiểm tra các route được ghi trong tài liệu mà bỏ sót listener, webhook, IPv6, API version cũ hoặc endpoint được tạo tự động.

## 4. Phân loại entry point theo nguồn truy cập

Phân loại theo nguồn truy cập giúp xác định threat và kiểm soát phù hợp:

| Loại | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Public / Internet-facing | Website, public API, mail gateway, public load balancer | Ai cũng có thể kết nối không? Có authentication và abuse control nào? |
| Partner-facing | B2B API, VPN, private link, webhook đối tác | Đối tác nào được phép, credential và phạm vi dữ liệu ra sao? |
| Internal user-facing | Intranet, employee portal, internal API | Danh tính nội bộ được xác minh thế nào? Có thể truy cập từ thiết bị không quản lý không? |
| Management | Admin console, SSH/RDP, orchestration API | Có tách mạng, MFA, JIT access và audit không? |
| Workload-to-workload | Service API, database listener, broker | Workload identity và policy east-west có giới hạn không? |
| Build / supply chain | Git webhook, CI runner, registry, package feed | Ai có thể thay đổi code, artifact hoặc pipeline? |
| Physical / device | Kiosk, IoT gateway, console thiết bị | Có bảo vệ vật lý, firmware, network và danh tính thiết bị không? |

Một entry point có thể thuộc nhiều loại. Ví dụ, một API vừa public vừa được đối tác sử dụng. Hãy ghi rõ các principal, route và policy khác nhau thay vì gắn một nhãn chung.

## 5. Quy trình nhận diện entry point

Một quy trình thực hành có thể triển khai theo các bước:

1. Xác định hệ thống, môi trường, tenant, region và mục tiêu lập inventory.
2. Thu thập sơ đồ kiến trúc, asset inventory, DNS, route, cloud resource và service catalog.
3. Liệt kê giao diện mạng, API, identity, event, file transfer và pipeline có thể nhận tương tác.
4. Đối chiếu cấu hình khai báo với trạng thái runtime để tìm endpoint thực tế.
5. Xác định nguồn truy cập, principal, giao thức, cổng, hostname và chức năng.
6. Theo dõi request hoặc dữ liệu đi qua các thành phần trung gian.
7. Ghi trust boundary, tài sản đích và dependency liên quan.
8. Xác minh owner, mục đích nghiệp vụ và trạng thái lifecycle.
9. Đánh giá exposure, dữ liệu, quyền và kiểm soát hiện có.
10. Gắn ID ổn định, bằng chứng, confidence và ngày review cho từng entry point.

Nguồn dữ liệu có thể gồm cloud API, firewall/security group, load balancer, API gateway, DNS zone, ingress, service mesh, flow log, CMDB, source code và trao đổi với owner. Không chỉ dựa vào port scan hoặc tài liệu thiết kế: một nguồn có thể bỏ sót endpoint không hoạt động trong thời gian quan sát hoặc tài sản chỉ xuất hiện theo lịch.

## 6. Các nhóm entry point cần kiểm kê

### Web và API

Ghi hostname, base path, version, route, method, content type, authentication scheme, tenant và loại client. Kiểm tra endpoint public, internal, admin, debug, health, metrics, upload, export, callback và API version cũ. Xác định gateway có chuyển tiếp đến origin trực tiếp hay có đường bypass.

### Network và remote access

Ghi IP/CIDR, protocol, port, listener, interface, firewall rule, security group, route, VPN, bastion và nguồn được phép. Kiểm tra IPv4 và IPv6, public IP, NAT, peering và các đường truy cập thay thế. Với SSH/RDP hoặc database listener, ghi rõ nhóm người dùng và phương thức xác thực.

### Identity và federation

Đánh dấu login endpoint, SSO, OAuth/OIDC authorization/token endpoint, SAML assertion consumer, password reset, MFA enrollment, device registration và federation trust. Ghi principal, issuer, audience, redirect URI, scope và nơi thực hiện authorization. Kiểm tra callback hoặc redirect URL có bị mở rộng không cần thiết.

### Event, queue và webhook

Ghi producer, consumer, topic/queue, subscription, callback URL, signing method, retry, replay protection và schema version. Message nội bộ vẫn có thể chứa dữ liệu không đáng tin nếu producer nhận input bên ngoài hoặc credential bị chiếm.

### Cloud, storage và control plane

Đánh dấu public storage endpoint, database endpoint, serverless trigger, API quản trị, metadata service, secret endpoint và service discovery. Ghi account/project, region, resource ID, policy, principal và mức public/private. Xác minh quyền truy cập hiệu lực, không chỉ cấu hình ở một lớp.

### Supply chain và delivery

Ghi source repository, pull request webhook, build runner, artifact registry, package repository, signing service và deployment controller. Xác định ai có thể gửi trigger, thay đổi source, xuất bản artifact hoặc kích hoạt deploy.

## 7. Gắn nhãn entry point trên sơ đồ

Một sơ đồ hữu ích cần thể hiện nguồn truy cập, entry point, thành phần nhận request, trust boundary và tài sản đích. Có thể dùng màu hoặc ký hiệu thống nhất, nhưng nhãn phải đọc được khi in đen trắng và không phụ thuộc riêng vào màu sắc.

Ví dụ sơ đồ:

```mermaid
flowchart LR
    U[Internet user] -->|HTTPS| E[EP-01 Public API gateway]
    P[Partner system] -->|mTLS| W[EP-02 Partner webhook]
    A[Admin operator] -->|MFA / ZTNA| M[EP-03 Management portal]
    E --> B[Application service]
    W --> B
    M --> C[Management control plane]
    B --> D[(Customer database)]
```

Sơ đồ minh họa ba entry point có principal và đường truy cập khác nhau. Trong sơ đồ thực tế, ghi ID, protocol, authentication, owner và trust boundary cạnh mỗi điểm. Không đưa hostname hoặc IP nhạy cảm vào tài liệu chia sẻ rộng nếu không cần thiết.

## 8. Mẫu thông tin cho từng entry point

Một bản ghi entry point nên có các trường:

| Trường | Ý nghĩa |
|---|---|
| Entry point ID | Mã định danh ổn định, ví dụ EP-API-001 |
| Name / description | Tên và chức năng nghiệp vụ |
| Asset / environment | Service, resource ID, tenant, region và môi trường |
| Interface | Hostname, route, port, protocol hoặc event channel |
| Exposure | Public, partner, internal, management hoặc workload-only |
| Source / principal | Ai hoặc thành phần nào có thể tương tác |
| Authentication | Cách xác minh danh tính và credential |
| Authorization | Quyền, scope, tenant và resource policy |
| Input / data | Loại dữ liệu nhận, phân loại và validation |
| Destination / dependency | Service, database, queue hoặc control plane phía sau |
| Trust boundary | Ranh giới bị đi qua và kiểm soát tại đó |
| Owner / lifecycle | Người chịu trách nhiệm, trạng thái và ngày review |
| Evidence / confidence | Nguồn bằng chứng, thời điểm và độ tin cậy |
| Risk / control | Rủi ro chính, kiểm soát và finding liên quan |

Ví dụ bản ghi:

```yaml
entry_point_id: EP-API-001
name: customer-profile-api
environment: production
interface:
  hostname: api.example.test
  path_prefix: /v2/profile
  protocol: HTTPS
  methods: [GET, PATCH]
exposure: public
source_principal: authenticated-customer
authentication: OIDC access token
authorization: object-and-tenant-policy
input_data:
  - profile_id
  - display_name
destination:
  - profile-service
  - customer-database
owner: customer-platform-team
lifecycle: active
evidence: gateway-config-and-access-log
confidence: confirmed
```

Đây là ví dụ cấu trúc. Dùng hostname, principal và ID đã được phê duyệt trong inventory thật; không lưu token hoặc secret vào bản ghi.

## 9. Đánh giá exposure và mức ưu tiên

Không phải entry point public nào cũng có cùng mức rủi ro, và internal không có nghĩa là an toàn. Đánh giá theo nhiều yếu tố:

- Khả năng tiếp cận: Internet, partner network, corporate network hay chỉ một workload.
- Authentication: anonymous, credential yếu, federation hay workload identity.
- Authorization: quyền chức năng, object, tenant và dữ liệu được phép.
- Input: dữ liệu tùy ý, file, URL, message, command hoặc dữ liệu có schema chặt chẽ.
- Tài sản phía sau: dữ liệu nhạy cảm, quyền đặc biệt, database, control plane hoặc shared service.
- Kiểm soát: WAF, rate limit, network policy, validation, monitoring và segmentation.
- Lifecycle: active, deprecated, temporary, orphaned hoặc pending removal.
- Threat context: dấu hiệu bị dò quét, abuse, exploit hoặc credential compromise.

Có thể ưu tiên cao cho entry point công khai dẫn đến dữ liệu quan trọng, endpoint quản trị, callback có quyền cao hoặc trigger pipeline. Entry point nội bộ cũng có thể có rủi ro cao nếu nhiều workload có thể truy cập và policy không ràng buộc danh tính.

## 10. Xác minh entry point và chất lượng bằng chứng

Mỗi bản ghi cần nêu nguồn và mức độ chắc chắn:

- **Observed:** thấy trong cấu hình hiệu lực, DNS, listener, gateway hoặc log tại thời điểm cụ thể.
- **Confirmed:** đã xác minh tương tác hoặc luồng bằng phương pháp được phép và có bằng chứng.
- **Inferred:** suy ra từ kiến trúc, code hoặc dependency nhưng chưa kiểm tra runtime.
- **Assumed:** giả định để lập mô hình, cần owner hoặc kiểm thử xác nhận.
- **Unknown:** chưa đủ thông tin để kết luận.

Một entry point chỉ xuất hiện trong sơ đồ thiết kế chưa chứng minh nó đang hoạt động. Một endpoint không có traffic trong log cũng chưa chứng minh đã bị gỡ. Kiểm tra trạng thái DNS, route, listener, policy và resource ở nguồn có thẩm quyền; ghi rõ thời điểm quan sát và giới hạn của nguồn dữ liệu.

Khi xác minh chủ động, chỉ sử dụng phương pháp nằm trong phạm vi được phê duyệt. Không thử truy cập tài sản không rõ owner hoặc của bên thứ ba chỉ vì phát hiện được hostname hay IP.

## 11. Theo dõi thay đổi và entry point lỗi thời

Entry point thay đổi khi release, migration, thay đổi DNS, cloud resource, identity hoặc tích hợp. Cần có quy trình cập nhật inventory khi:

- Tạo route, listener, hostname, public IP hoặc webhook mới.
- Thay authentication, scope, role, tenant hoặc trust relationship.
- Thêm service, queue, event subscription hoặc partner.
- Chuyển môi trường, region, gateway hoặc nhà cung cấp.
- Deprecate API, ngừng service hoặc xóa tài nguyên.
- Phát hiện DNS dangling, endpoint không owner hoặc cổng mở ngoài baseline.

Rà soát định kỳ và phát hiện drift để tìm entry point ngoài inventory. Khi một entry point không còn cần, xác minh dependency trước khi disable; sau đó thu hồi credential, gỡ DNS/network rule và kiểm tra tài nguyên mồ côi theo quy trình change lifecycle.

## 12. Ví dụ case study: đánh dấu entry point cho nền tảng SaaS

Một nền tảng SaaS có website khách hàng, API công khai, webhook đối tác, trang quản trị, service nội bộ và pipeline deploy. Mục tiêu là xác định điểm bắt đầu có thể dẫn đến dữ liệu hồ sơ khách hàng hoặc thay đổi production.

**EP-01 — Public API:** nhận HTTPS từ khách hàng, xác thực bằng OIDC, xử lý path và body do client gửi, gọi profile service. Cần kiểm tra object authorization, tenant binding, input validation và response minimization.

**EP-02 — Partner webhook:** nhận event từ đối tác qua endpoint riêng, xác minh chữ ký, timestamp và replay protection. Cần kiểm tra schema, quyền event và side effect của consumer.

**EP-03 — Admin portal:** chỉ truy cập qua management path, dùng MFA và role quản trị. Cần kiểm tra public exposure, session, privileged action và audit.

**EP-04 — CI/CD trigger:** nhận webhook từ repository, kích hoạt build/deploy. Cần xác minh signature, branch protection, runner identity, artifact provenance và quyền deploy.

Sơ đồ tổng hợp:

```mermaid
flowchart TB
    C[Customer] --> EP1[EP-01 Public API]
    V[Partner] --> EP2[EP-02 Webhook]
    O[Operator] --> EP3[EP-03 Admin portal]
    R[Repository event] --> EP4[EP-04 CI/CD trigger]
    EP1 --> S[Profile service]
    EP2 --> Q[Event consumer]
    EP3 --> CP[Production control plane]
    EP4 --> B[Build and deployment]
    S --> D[(Customer data)]
    Q --> S
    B --> CP
```

Case study cần lưu owner, principal, policy và bằng chứng riêng cho từng EP. Không gộp public API và admin portal thành một điểm chỉ vì chúng cùng dùng một domain hoặc load balancer.

## 13. Từ entry point đến attack path và test case

Sau khi đánh dấu, nối entry point với tài sản và trust boundary phía sau để hình thành các giả thuyết attack path. Mỗi giả thuyết cần chỉ ra:

1. Tác nhân và năng lực ban đầu.
2. Entry point có thể tiếp cận.
3. Authentication và authorization tại điểm nhận.
4. Dữ liệu hoặc hành động được chuyển vào service.
5. Trust boundary và privilege transition.
6. Tài sản cuối và tác động nếu đạt mục tiêu.
7. Kiểm soát ngắt path và bằng chứng cần kiểm tra.

Từ đó tạo test case có phạm vi: truy cập endpoint bằng principal khác nhau, kiểm tra route cũ, thử input sai schema, xác minh webhook signature, kiểm tra quyền admin và đối chiếu network policy. Mỗi test cần có điều kiện thành công/thất bại, tài khoản thử, môi trường và bằng chứng đã che dữ liệu.

## 14. Checklist đánh dấu entry point

- [ ] Hệ thống, môi trường, tenant và phạm vi inventory được xác định.
- [ ] Web, API, network, identity, event, cloud, storage và supply chain được xem xét.
- [ ] Mỗi entry point có ID, interface, exposure, owner và lifecycle.
- [ ] Nguồn truy cập, principal, authentication và authorization được ghi rõ.
- [ ] Input, dữ liệu, destination và dependency được mô tả.
- [ ] Trust boundary và privilege transition được đánh dấu trên sơ đồ.
- [ ] Public, partner, internal, management và workload-only được phân biệt.
- [ ] IPv4, IPv6, DNS, route phụ và origin trực tiếp được xem xét.
- [ ] Bằng chứng phân biệt observed, confirmed, inferred, assumed và unknown.
- [ ] Entry point dùng chung hoặc thuộc bên thứ ba có owner/authorization phù hợp.
- [ ] Entry point cũ, tạm thời hoặc mồ côi có kế hoạch xử lý.
- [ ] Inventory được cập nhật khi release, thay đổi cấu hình hoặc decommission.
- [ ] Entry point quan trọng được liên kết với attack path, control và test case.

## Kết luận

Đánh dấu entry point giúp xác định nơi tác nhân có thể bắt đầu tương tác với hệ thống và theo dõi đường đi qua các trust boundary. Bản ghi tốt mô tả interface, nguồn truy cập, principal, dữ liệu, destination, owner và bằng chứng; sơ đồ cần phân biệt public, partner, internal, management và workload access. Duy trì inventory cùng thay đổi kiến trúc giúp nhóm phát hiện điểm vào mới hoặc bị bỏ quên và chuyển chúng thành attack path cùng kiểm thử có mục tiêu.
