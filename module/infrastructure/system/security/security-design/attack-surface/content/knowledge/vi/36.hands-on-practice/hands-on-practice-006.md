# Tìm surface bị bỏ quên

## Mục tiêu thực hành

Sau bài thực hành này, người học có thể:

- Nhận diện các loại tài sản và điểm vào thường bị bỏ sót trong inventory attack surface.
- Kết hợp dữ liệu DNS, chứng thư, cloud, code, CI/CD, identity, network và quan sát vận hành để tìm tài sản chưa được quản lý.
- Phân biệt tài sản mới, tài sản cũ, shadow IT, tài sản orphaned và dấu vết không còn hoạt động.
- Xác minh quyền sở hữu, khả năng truy cập, mục đích và mức độ nhạy cảm của tài sản.
- Ưu tiên xử lý theo khả năng tiếp cận, quyền, dữ liệu, mức phơi lộ và bằng chứng.
- Thiết lập quy trình phát hiện liên tục và cập nhật inventory khi hệ thống thay đổi.

## 1. Tình huống thực hành

Một công ty cho rằng inventory attack surface của mình đã đầy đủ vì đã ghi nhận website chính, API gateway, các cụm Kubernetes production và database. Trong một đợt rà soát, nhóm an ninh phát hiện nhiều tài sản không xuất hiện trong danh sách:

- Một subdomain thử nghiệm còn trỏ tới load balancer cũ.
- Một API version cũ vẫn hoạt động và có chức năng export dữ liệu.
- Một hostname quản trị được tạo bởi nhóm dự án nhưng không có owner hiện tại.
- Một storage bucket chứa bản export và log cũ.
- Một cloud function có quyền đọc secret và gọi metadata service.
- Một webhook receiver được cấu hình từ SaaS nhưng không nằm trong sơ đồ luồng dữ liệu.
- Một IPv6 address có listener khác với cấu hình IPv4 đã rà soát.
- Một CI runner cũ còn credential triển khai production.

Các tài sản này xuất hiện vì hệ thống thay đổi qua nhiều nhóm, cloud account, nhà cung cấp và vòng đời release. Inventory được cập nhật thủ công theo dự án nên không theo kịp DNS, tài nguyên tạm, tích hợp mới và endpoint cũ.

Bài thực hành xây dựng quy trình tìm surface bị bỏ quên bằng nhiều nguồn dữ liệu, sau đó xác minh từng phát hiện và đưa vào inventory có owner.

## 2. Surface bị bỏ quên là gì?

Surface bị bỏ quên là tài sản, điểm vào, đường giao tiếp, danh tính hoặc chức năng có ảnh hưởng tới khả năng bị tấn công nhưng chưa được ghi nhận, chưa có owner rõ ràng, chưa được đánh giá hoặc không còn nằm trong quy trình kiểm soát hiện tại.

Các thuật ngữ thường gặp:

- **Shadow IT:** hệ thống hoặc dịch vụ được triển khai, mua hoặc tích hợp ngoài quy trình quản lý chính thức.
- **Orphaned asset:** tài sản còn tồn tại nhưng owner đã rời nhóm, dự án kết thúc hoặc không ai chịu trách nhiệm.
- **Forgotten endpoint:** API, route, hostname hoặc cổng quản trị cũ vẫn hoạt động sau khi chức năng đã thay thế.
- **Temporary asset:** môi trường thử nghiệm, preview, ephemeral deployment hoặc tài nguyên hỗ trợ được tạo tạm nhưng chưa được dọn.
- **Unmanaged integration:** webhook, OAuth app, SaaS connector, service account hoặc API key chưa có inventory và owner.
- **Unknown exposure:** tài sản có thể truy cập từ một miền mạng nhưng khả năng tiếp cận hoặc kiểm soát chưa được xác minh.

Không phải mọi bản ghi cũ đều là tài sản đang hoạt động. DNS record có thể đã stale, certificate có thể còn hạn dù service đã tắt, IP có thể được tái cấp cho chủ thể khác. Cần xác minh bằng nhiều nguồn và ghi rõ mức tin cậy trước khi kết luận.

## 3. Vì sao surface bị bỏ quên nguy hiểm?

Tài sản ngoài inventory thường không được vá, không có logging, không có owner và không nằm trong quy trình review. Kẻ tấn công có thể tìm thấy chúng trước đội vận hành vì DNS, certificate, cloud endpoint hoặc API vẫn công khai.

| Nhóm bị bỏ sót | Nguyên nhân phổ biến | Rủi ro |
|---|---|---|
| Subdomain và hostname cũ | Dự án ngừng nhưng DNS chưa xóa | Subdomain takeover, trang cũ, endpoint thử nghiệm |
| API version cũ | Client cũ còn dùng hoặc chưa có deprecation | Authorization yếu, dữ liệu cũ, chức năng chưa được vá |
| IPv6 | Chỉ rà soát IPv4 hoặc firewall rule chưa đồng bộ | Listener hoặc policy khác với đường IPv4 |
| Cloud resource tạm | Preview, test, sandbox hoặc PoC không được dọn | Public storage, function, database hoặc console bị lộ |
| SaaS và webhook | Tích hợp do nhóm nghiệp vụ tự tạo | Data flow không rõ, token dài hạn, webhook giả mạo |
| Identity và credential | Service account hoặc API key không có owner | Quyền tồn tại sau khi dự án kết thúc |
| CI/CD và build | Runner, artifact registry hoặc deploy key cũ | Đường vào supply chain và production |
| Storage và backup | Snapshot, export hoặc bucket cũ | Rò rỉ dữ liệu và credential |
| Management plane | Dashboard hoặc console phụ không có trong sơ đồ | Quyền quản trị tập trung và khả năng thay đổi hệ thống |
| Egress và callback | Luồng outbound không được kiểm kê | Rò rỉ dữ liệu, SSRF hoặc kết nối tới dịch vụ ngoài |

Một tài sản bị bỏ quên có thể trở thành mắt xích đầu tiên của attack path. Ví dụ, subdomain cũ trỏ tới dịch vụ cloud không còn owner; kẻ tấn công chiếm được hostname đó, thu thập token từ callback hoặc lợi dụng trust giữa ứng dụng và dịch vụ nội bộ.

## 4. Các nhóm surface thường bị bỏ sót

### 4.1. DNS, domain và certificate

Tìm các bản ghi A, AAAA, CNAME, MX, TXT, NS, SRV và các subdomain liên quan. Đặc biệt chú ý:

- Subdomain của staging, dev, test, preview, demo, beta, old, legacy và admin.
- CNAME trỏ tới dịch vụ cloud/SaaS không còn được quản lý.
- Hostname có certificate nhưng không có trong inventory.
- Domain phụ dùng cho upload, download, image, static asset, callback hoặc API.
- Wildcard DNS hoặc wildcard certificate che giấu số lượng host thực tế.
- IPv6 AAAA record có thể dẫn tới địa chỉ và listener khác IPv4.

Certificate Transparency log có thể giúp nhận diện hostname từng được cấp certificate công khai. Đây là nguồn khám phá, không phải bằng chứng một dịch vụ đang hoạt động hoặc thuộc quyền sở hữu hiện tại.

### 4.2. API, web application và giao thức

Tìm endpoint cũ, route ẩn, API version, GraphQL schema, gRPC service, WebSocket, webhook, file upload/download, health/debug endpoint và admin route. Đối chiếu API specification với route thực tế, gateway, code và log.

Các dấu hiệu đáng chú ý:

- `/v1`, `/legacy`, `/internal`, `/debug`, `/test`, `/export` hoặc route không có trong tài liệu.
- GraphQL introspection hoặc resolver chưa được review.
- WebSocket endpoint không có trong API inventory.
- Endpoint callback nhận dữ liệu từ bên ngoài nhưng thiếu owner.
- Giao thức phụ như FTP, SFTP, SMTP, SSH, RDP hoặc database listener.
- HTTP/HTTPS listener trên IPv6 chưa được kiểm tra.

### 4.3. Cloud, container và serverless

Rà soát cloud account, project, subscription, region và cluster. Tìm resource không có tag owner, tài nguyên được tạo ngoài IaC, load balancer cũ, public IP, bucket, snapshot, function, managed database, queue và container registry.

Trong Kubernetes, chú ý namespace thử nghiệm, Service kiểu LoadBalancer/NodePort, Ingress cũ, orphaned PVC, CronJob, Job, custom resource, dashboard, operator và service account. Một resource không còn Pod đang chạy vẫn có thể để lại storage, public endpoint hoặc credential.

### 4.4. Identity, secret và tích hợp

Tìm user, group, service account, OAuth client, API key, access key, SSH key, certificate, webhook secret và token không có owner hoặc không có ngày hết hạn. Đối chiếu danh tính với workload, pipeline, SaaS integration và cloud IAM.

Credential cũ có thể tiếp tục có quyền dù tài sản ban đầu đã ngừng. Cần xác minh last-used, scope, issuer, audience, quyền được gán và quy trình thu hồi. Không đưa giá trị secret vào inventory hoặc báo cáo.

### 4.5. CI/CD, developer tooling và supply chain

Kiểm kê runner, agent, build service, artifact registry, package repository, preview deployment, code hosting integration, deploy key và webhook. Xác định runner có thể truy cập production network, secret store hoặc management plane không.

Các môi trường preview theo pull request có thể tạo hostname và endpoint mới tự động. Cần kiểm soát thời hạn tồn tại, dữ liệu được dùng, credential, quyền mạng và việc dọn sau khi merge hoặc đóng pull request.

### 4.6. Storage, backup và observability

Rà soát bucket, file share, snapshot, disk image, backup, export, log archive, metrics endpoint, tracing collector và dashboard. Các tài sản này thường chứa dữ liệu nhạy cảm hoặc thông tin hạ tầng dù không phải ứng dụng chính.

Đặc biệt kiểm tra quyền public/read, presigned URL, lifecycle, retention, encryption, access log và danh tính có thể tải dữ liệu.

### 4.7. Bên thứ ba và hệ thống ngoại vi

Các hệ thống SaaS, payment provider, email provider, analytics, support portal, CRM, identity broker và managed service có thể tạo endpoint hoặc luồng dữ liệu ngoài sơ đồ. Ghi owner hợp đồng, technical owner, dữ liệu trao đổi, phương thức xác thực, webhook và quy trình offboarding.

## 5. Quy trình tìm surface bị bỏ quên

### Bước 1 — Chốt phạm vi và quyền khám phá

Ghi module, domain gốc, cloud account, project, region, cluster, môi trường, đơn vị sở hữu và thời điểm kiểm kê. Xác định rõ tài sản thuộc tổ chức, tài sản do nhà cung cấp quản lý và phạm vi được phép kiểm tra.

Trước khi chạy discovery chủ động, xác nhận dải mạng, hostname, tài khoản, thời gian và mức tải được phép. Ưu tiên nguồn dữ liệu thụ động và API inventory có quyền đọc. Không mở rộng sang domain, IP hoặc tài khoản bên thứ ba chỉ vì chúng xuất hiện trong một bản ghi.

### Bước 2 — Tạo baseline từ inventory hiện có

Thu thập asset ID, hostname, IP, service, owner, environment, business purpose, data classification, network zone và trạng thái. Chuẩn hóa chữ hoa/thường, FQDN, IPv4/IPv6, cloud resource ID và tên service để giảm bản ghi trùng.

Ghi snapshot và nguồn. Nếu hai nguồn mâu thuẫn, giữ cả hai bằng chứng và đánh dấu cần xác minh; không tự chọn nguồn thuận tiện.

### Bước 3 — Khám phá từ DNS và certificate

Đối chiếu zone file hoặc DNS provider API, passive DNS, certificate inventory và Certificate Transparency. Tìm host mới, host cũ, CNAME chưa rõ đích, AAAA record và certificate không có owner.

Với mỗi hostname mới, kiểm tra:

- Domain có thuộc phạm vi tổ chức hoặc vendor được ủy quyền không?
- DNS hiện trỏ tới tài nguyên nào và thời điểm record được thay đổi?
- Có listener hoặc response từ dịch vụ không?
- Certificate có SAN, issuer, thời hạn và fingerprint gì?
- Host có trong IaC, CMDB, repository hoặc release record không?
- CNAME có trỏ tới dịch vụ cloud/SaaS đã bị xóa hoặc không còn được kiểm soát không?

Không kết luận takeover chỉ dựa trên CNAME hoặc lỗi phân giải. Cần xác minh trạng thái resource đích và quyền kiểm soát theo quy trình được phép.

### Bước 4 — Khám phá từ cloud và hạ tầng

Đối chiếu cloud resource inventory theo mọi account/project/region trong phạm vi. Tìm public IP, load balancer, listener, storage, database, function, container service, snapshot, key, secret, queue và tài nguyên không có tag owner.

So sánh resource với IaC và deployment record. Tài nguyên không có trong IaC có thể là thay đổi thủ công, tài nguyên do controller tạo, tài nguyên tạm hoặc tài nguyên ngoài quản lý. Cần truy vết creator, audit event, tag, network attachment và phụ thuộc trước khi phân loại.

### Bước 5 — Khám phá từ ứng dụng và code

Đối chiếu OpenAPI/Swagger, GraphQL schema, gRPC definition, route table, API gateway, reverse proxy và code. Tìm endpoint không có trong tài liệu, version cũ, route admin, debug, export, upload, callback và giao thức phụ.

Đối chiếu log access để tìm host/path đang được gọi nhưng không có trong inventory. Một endpoint không xuất hiện trong traffic gần đây vẫn có thể hoạt động; log ít hoặc thiếu không chứng minh endpoint đã ngừng.

### Bước 6 — Khám phá identity và tích hợp

Tìm service account, OAuth app, API key, webhook, credential và role không có owner. Đối chiếu last-used, issuer, scope, audience, tài nguyên được truy cập và ứng dụng tiêu thụ. Rà soát các tích hợp SaaS cùng callback URL và token grant.

Đánh dấu credential không rõ owner hoặc có quyền rộng để xác minh. Không thu thập giá trị secret vào bảng; chỉ lưu ID hoặc reference an toàn, owner, scope, trạng thái và ngày xoay vòng.

### Bước 7 — Đối chiếu nhiều nguồn và loại bỏ false positive

Một phát hiện đáng tin cậy nên có nhiều bằng chứng độc lập khi có thể. Ví dụ hostname có trong CT log, DNS còn phân giải và cloud inventory có load balancer cùng tag ứng dụng là bằng chứng mạnh hơn một kết quả tìm kiếm đơn lẻ.

Phân loại phát hiện:

- `confirmed-active`: tài sản đang tồn tại và có bằng chứng hoạt động.
- `configured-not-observed`: cấu hình cho thấy tài sản tồn tại nhưng chưa thấy traffic.
- `historical/stale`: chỉ còn dấu vết lịch sử, chưa có bằng chứng hiện tại.
- `duplicate`: cùng tài sản đã được ghi dưới ID hoặc tên khác.
- `third-party`: thuộc vendor/đối tác, cần xác minh quan hệ và phạm vi.
- `unknown-owner`: chưa xác định được người chịu trách nhiệm.
- `false-positive`: đã có bằng chứng rõ rằng phát hiện không thuộc phạm vi hoặc không phải tài sản.

Không xóa bản ghi chỉ vì không truy cập được tại thời điểm kiểm tra. Giữ trạng thái lịch sử và bằng chứng để có thể truy vết khi tài sản xuất hiện lại.

### Bước 8 — Xác minh khả năng truy cập và tác động

Với tài sản đang hoạt động, xác định nguồn truy cập, port, protocol, xác thực, authorization, dữ liệu và chức năng. Kiểm tra public/private route, proxy, VPN, peering, IPv6, egress và đường truy cập trực tiếp.

Đối với chức năng nhạy cảm, dùng tài khoản kiểm thử được cấp để xác minh quyền. Không thử đăng nhập bằng credential không rõ nguồn, không khai thác hệ thống ngoài phạm vi và không thực hiện thao tác phá hủy để chứng minh rủi ro.

### Bước 9 — Gắn owner, ưu tiên và xử lý

Tìm owner từ tag, repository, deployment pipeline, DNS change, cloud audit, ticket và đơn vị nghiệp vụ. Nếu không xác định được, giao nhóm quản trị tài sản hoặc incident triage chịu trách nhiệm xác minh.

Ưu tiên theo:

- Public reachable hoặc có đường vào từ miền không tin cậy.
- Quyền quản trị, thực thi, export hoặc thay đổi dữ liệu.
- Dữ liệu nhạy cảm, credential hoặc dữ liệu nhiều tenant.
- Mức độ lỗi thời, thiếu vá, thiếu logging hoặc không có owner.
- Đường liên kết tới cloud control plane, CI/CD, identity hoặc hệ thống trọng yếu.
- Độ tin cậy và độ mới của bằng chứng.

Biện pháp có thể gồm đưa tài sản vào inventory, giới hạn truy cập, thu hồi credential, gỡ endpoint, đóng listener, xóa DNS sau khi xác nhận phụ thuộc, cập nhật owner hoặc mở hồ sơ sự cố.

### Bước 10 — Cập nhật và thiết lập discovery liên tục

Tích hợp phát hiện vào quy trình tạo tài nguyên, DNS change, certificate issuance, API release, cloud deployment, identity provisioning và offboarding. Thiết lập đối soát định kỳ để phát hiện tài sản mới, stale hoặc mất owner.

Mỗi phát hiện cần có nguồn, thời điểm, trạng thái, owner, quyết định và ngày review. Giữ lịch sử để phân tích tài sản xuất hiện rồi biến mất hoặc tái xuất hiện.

## 6. Nguồn dữ liệu và giá trị bằng chứng

| Nguồn | Có thể phát hiện | Giới hạn cần lưu ý |
|---|---|---|
| DNS provider / zone | Hostname, record mới, CNAME, AAAA, MX, TXT | Không chứng minh service còn hoạt động |
| Certificate Transparency | Hostname từng có certificate công khai | Không chứng minh owner hiện tại hoặc endpoint reachable |
| Cloud inventory/API | Resource, public IP, listener, bucket, function, IAM | Có thể thiếu SaaS và account chưa được kết nối |
| IaC repository | Cấu hình dự kiến và lịch sử thay đổi | Drift hoặc thay đổi thủ công có thể không xuất hiện |
| API specification | Endpoint và schema được tài liệu hóa | Có thể cũ hoặc thiếu route thực tế |
| Source code / route table | Handler, resolver, endpoint, feature flag | Code chưa chắc đã deploy; dynamic route có thể khó tìm |
| Gateway / proxy log | Host/path đang được gọi, nguồn và response | Log retention và sampling có thể tạo điểm mù |
| Identity provider | User, OAuth app, service identity và đăng nhập | Không nhất thiết cho biết mọi credential cục bộ |
| CI/CD và registry | Runner, artifact, deploy key, image và release | Có thể thiếu pipeline do team tự vận hành |
| EDR / network telemetry | Process, connection, listener và host activity | Chỉ bao phủ thiết bị/agent được quản lý |
| CMDB / service catalog | Owner, mục đích, criticality và lifecycle | Có thể cập nhật chậm hoặc thiếu tài sản tạm |
| Vendor inventory | SaaS, integration, endpoint và trách nhiệm | Cần xác minh hợp đồng và dữ liệu trao đổi |

Không nguồn nào đủ để bao phủ toàn bộ surface. Hãy kết hợp nguồn cấu hình, nguồn quan sát và nguồn sở hữu để giảm điểm mù.

## 7. Mẫu ghi nhận phát hiện

| Trường | Nội dung |
|---|---|
| `finding_id` | Mã phát hiện ổn định |
| `asset_identifier` | FQDN, IP, cloud resource ID, API route hoặc identity ID |
| `asset_type` | Web, API, cloud resource, identity, storage, pipeline, integration |
| `first_seen` / `last_seen` | Thời điểm phát hiện đầu tiên và gần nhất |
| `source_evidence` | DNS, CT, cloud API, log, IaC, code hoặc audit event |
| `owner` | Owner đã xác minh hoặc nhóm chịu trách nhiệm tìm owner |
| `purpose` | Mục đích nghiệp vụ hoặc chưa rõ |
| `reachability` | Public, partner, VPN, internal, local hoặc unknown |
| `authentication` | Anonymous, SSO, OAuth, mTLS, API key hoặc chưa rõ |
| `permissions` | Quyền và scope có thể đạt được |
| `data` | Loại dữ liệu và độ nhạy cảm, không ghi giá trị secret |
| `status` | Active, stale, duplicate, third-party, unknown-owner hoặc false-positive |
| `risk` | Mức ưu tiên và lý do |
| `action` | Xác minh, giới hạn, gỡ, vá, thu hồi hoặc chấp nhận ngoại lệ |
| `due_date` | Hạn xử lý hoặc ngày review tiếp theo |

Ví dụ bản ghi rút gọn:

| Trường | Giá trị minh họa |
|---|---|
| Asset | `preview-old.example.test` |
| Loại | Hostname / load balancer |
| Bằng chứng | DNS CNAME còn tồn tại; cloud inventory có listener HTTPS; không có owner trong CMDB |
| Khả năng truy cập | Public DNS; reachable cần xác minh từ nguồn thử nghiệm được phép |
| Mục đích | Preview deployment cũ, chưa xác nhận |
| Rủi ro | Cao nếu backend có dữ liệu hoặc credential production; hiện cần xác minh |
| Hành động | Tìm deployment creator, kiểm tra dữ liệu, giới hạn truy cập và dọn sau khi xác nhận phụ thuộc |

## 8. Tình huống thực hành có hướng dẫn

Giả sử nhóm được giao rà soát domain `example.test` và cloud account `commerce-prod`. Kết quả khám phá ban đầu có:

| Phát hiện | Dữ liệu ban đầu | Việc xác minh tiếp theo |
|---|---|---|
| `api-v1.example.test` | DNS còn phân giải; API v2 đang được tài liệu hóa | Kiểm tra listener, traffic, owner client cũ, auth policy và dữ liệu |
| `preview-123.example.test` | Certificate log ghi nhận hostname; DNS hiện tại không có record | Xác minh lịch sử, không coi là active chỉ từ CT log |
| `files-old.example.test` | CNAME tới storage endpoint | Xác minh bucket ownership, public access, object data và lifecycle |
| `hooks.example.test` | Có traffic webhook nhưng không có service catalog entry | Xác minh vendor, signing secret reference, event type và owner |
| `runner-legacy-02` | VM private, có role deploy và lần dùng credential gần đây | Xác minh pipeline, quyền production, owner và nhu cầu duy trì |
| `db-export-snapshot` | Snapshot database không có tag owner | Xác minh nguồn, dữ liệu, encryption, access policy và retention |
| IPv6 listener | AAAA record trỏ tới host có cổng HTTPS | Đối chiếu IPv6 firewall và listener với policy IPv4 |

### Cách xử lý theo bằng chứng

1. `api-v1` có listener và trả response từ nguồn thử nghiệm trong phạm vi. Nhóm xác minh policy, owner và client còn sử dụng. Nếu không còn nhu cầu, lập kế hoạch deprecation và tắt theo change process.
2. `preview-123` chỉ có dấu vết certificate cũ, DNS hiện không phân giải và không tìm thấy resource hoạt động. Ghi `historical/stale`, lưu bằng chứng và đưa vào kiểm tra định kỳ; không kết luận có lỗ hổng hiện tại.
3. `files-old` trỏ tới storage endpoint. Nhóm kiểm tra cloud resource, bucket policy và object metadata bằng quyền đọc. Nếu bucket còn public hoặc chứa dữ liệu nhạy cảm, giới hạn truy cập và mở finding.
4. `hooks` có traffic thực tế. Nhóm truy vết API gateway, vendor configuration và secret reference để xác định nguồn gửi, xác minh chữ ký và owner.
5. `runner-legacy-02` có quyền deploy production. Nhóm kiểm tra last-used, pipeline và audit; nếu runner không còn cần, thu hồi credential rồi gỡ sau khi bảo toàn bằng chứng và xác minh phụ thuộc.
6. `db-export-snapshot` có thể chứa dữ liệu production. Nhóm xác định owner, encryption, quyền restore, retention và việc xóa an toàn.
7. IPv6 listener được kiểm tra riêng từ nguồn được phép; nhóm đối chiếu firewall, route và certificate, sau đó cập nhật inventory cùng policy.

### Kết quả cần bàn giao

- Danh sách tài sản mới, stale, duplicate, third-party và unknown-owner.
- Bằng chứng cùng mức tin cậy cho mỗi phát hiện.
- Danh sách public/internal exposure chưa đúng thiết kế.
- Tài sản có quyền cao, dữ liệu nhạy cảm hoặc credential chưa rõ owner.
- Kế hoạch xử lý, owner, thời hạn và cách retest.
- Nguồn dữ liệu cần tích hợp để phát hiện liên tục.

## 9. Ưu tiên xử lý

| Mức độ | Ví dụ | Hướng xử lý |
|---|---|---|
| Nghiêm trọng | Tài sản public không rõ owner có quyền quản trị hoặc chứa credential/dữ liệu nhạy cảm; có bằng chứng truy cập trái phép | Kích hoạt quy trình sự cố, giới hạn truy cập, bảo toàn bằng chứng và rà soát danh tính/dữ liệu |
| Cao | API cũ public, bucket lộ dữ liệu, runner có quyền production không owner, admin endpoint bị bỏ quên | Giới hạn hoặc thu hồi đường vào, xác minh tác động và giao owner khắc phục |
| Trung bình | Hostname hoặc service cũ còn hoạt động nhưng chưa thấy dữ liệu/quyền nhạy cảm | Xác minh owner, phụ thuộc, deprecation và lịch gỡ |
| Thấp | Dấu vết lịch sử, duplicate hoặc metadata thiếu nhưng không có tài sản active | Cập nhật trạng thái, giữ bằng chứng và theo dõi tái xuất hiện |

Mức độ phải dựa trên bằng chứng và khả năng thực thi. Không xếp mọi tài sản unknown thành nghiêm trọng, nhưng cũng không mặc định chúng ít rủi ro. Cần xem xét quyền và dữ liệu mà tài sản có thể cung cấp.

## 10. Duy trì discovery liên tục

Để giảm việc tài sản bị bỏ quên, gắn kiểm kê với các sự kiện vòng đời:

- Domain hoặc DNS record mới được tạo.
- Certificate mới được cấp hoặc sắp hết hạn.
- Public IP, load balancer, ingress hoặc listener mới xuất hiện.
- Cloud resource, namespace, workload hoặc storage được tạo.
- API route, schema, webhook hoặc OAuth app được thêm.
- Service account, API key hoặc role mới được cấp.
- Pipeline, runner, artifact repository hoặc preview environment được tạo.
- Dự án, tenant, nhà cung cấp hoặc môi trường bị ngừng.

Thiết lập đối soát giữa IaC, cloud inventory, DNS, CMDB, API catalog và log. Mỗi sự kiện cần có owner, trạng thái và thời hạn. Với tài sản tạm, đặt TTL hoặc ngày hết hạn ngay khi tạo; nếu cần kéo dài, owner phải xác nhận lại mục đích và quyền.

## 11. Những sai lầm cần tránh

**Chỉ tìm hostname public.** Surface còn gồm private endpoint, IPv6, egress, identity, storage, webhook, CI/CD và management plane.

**Coi mọi kết quả discovery là tài sản active.** Certificate cũ, DNS stale hoặc IP đã tái cấp có thể tạo false positive. Cần xác minh trạng thái và quyền sở hữu.

**Chỉ dùng CMDB.** CMDB có thể thiếu shadow IT, resource tạm và tích hợp SaaS. Đối chiếu cloud, DNS, code, log và identity.

**Bỏ qua IPv6.** Firewall hoặc scanner chỉ bao phủ IPv4 có thể bỏ sót listener và route IPv6.

**Chỉ kiểm tra ứng dụng chính.** Backup, export, log, preview, runner và credential cũ có thể tạo đường vào hoặc dữ liệu rò rỉ.

**Gỡ tài sản ngay khi thấy không có owner.** Tài sản có thể còn phụ thuộc hoặc chứa bằng chứng. Xác minh, bảo toàn và theo quy trình change/incident trước khi gỡ.

**Không theo dõi sau khi phát hiện.** Inventory nhanh lỗi thời nếu không có owner, thời hạn, TTL và discovery theo sự kiện.

## 12. Checklist tìm surface bị bỏ quên

- [ ] Chốt domain, cloud account, region, cluster, môi trường và phạm vi được phép.
- [ ] Đối chiếu CMDB, service catalog và inventory ứng dụng.
- [ ] Tìm DNS A/AAAA/CNAME/MX/TXT/NS/SRV, subdomain và certificate mới/cũ.
- [ ] Kiểm tra IPv4 và IPv6, public IP, listener, load balancer và route.
- [ ] Tìm API version cũ, route debug/admin/export, GraphQL, gRPC, WebSocket và webhook.
- [ ] Rà soát cloud resource, bucket, snapshot, function, database và tài nguyên không có owner.
- [ ] Rà soát Kubernetes service, ingress, namespace, PVC, Job, CronJob và service account.
- [ ] Rà soát OAuth app, API key, service account, certificate và secret reference.
- [ ] Kiểm kê CI/CD runner, deploy key, artifact registry và preview environment.
- [ ] Kiểm tra backup, export, log, metrics và storage.
- [ ] Đối chiếu vendor/SaaS integration, callback và data flow.
- [ ] Xác minh owner, mục đích, khả năng truy cập, quyền và dữ liệu.
- [ ] Phân biệt active, stale, duplicate, third-party, unknown-owner và false-positive.
- [ ] Ưu tiên, giao owner, thời hạn và bước retest.
- [ ] Thiết lập discovery liên tục, TTL và quy trình offboarding.

## 13. Tự kiểm tra

1. Vì sao Certificate Transparency log không đủ để chứng minh một hostname đang hoạt động?
2. Những nguồn nào có thể giúp tìm API version cũ hoặc endpoint không có trong tài liệu?
3. Vì sao phải kiểm tra IPv6 cùng với IPv4?
4. Một CI runner cũ trong private subnet có thể tạo rủi ro gì?
5. Làm thế nào để phân biệt tài sản stale với tài sản active nhưng không có traffic gần đây?
6. Những trường nào cần có trong finding để giao owner và xử lý được?
7. Làm thế nào để gắn discovery với quy trình tạo và ngừng tài nguyên?

## Kết luận

Surface bị bỏ quên thường nằm ở những phần thay đổi nhanh hoặc ít được quản lý: DNS và certificate cũ, API version, IPv6, cloud resource tạm, storage, identity, SaaS, webhook và CI/CD. Tìm kiếm hiệu quả cần kết hợp dữ liệu cấu hình, quan sát, code và quyền sở hữu; sau đó xác minh trạng thái, khả năng truy cập và tác động trước khi xử lý. Inventory chỉ bền vững khi discovery được gắn với vòng đời tài sản, có owner, bằng chứng, thời hạn và cơ chế rà soát liên tục.
