# Tạo attack surface register

> Chương: Thực hành tổng hợp  
> Đề bài: Tạo attack surface register

## Mục tiêu thực hành

Sau bài thực hành, người học có thể:

- Giải thích vai trò của attack surface register trong quản lý tài sản và rủi ro bảo mật.
- Xác định phạm vi, chủ sở hữu, mục đích và vòng đời của từng bản ghi tài sản.
- Thiết kế cấu trúc dữ liệu có định danh ổn định, nguồn bằng chứng và thời điểm xác minh.
- Chuẩn hóa hostname, IP, endpoint, cloud resource, workload, identity và phụ thuộc bên thứ ba.
- Mô hình hóa quan hệ giữa tài sản, điểm vào, luồng dữ liệu và ranh giới tin cậy.
- Phân biệt asset register với vulnerability register, CMDB và danh sách phát hiện từ scanner.
- Đánh giá exposure, criticality, confidence và mức ưu tiên rà soát.
- Thiết lập quy trình tạo, cập nhật, xác minh, retire và kiểm soát chất lượng bản ghi.
- Tạo một register mẫu có thể dùng để bàn giao cho nhóm security, platform và service owner.

## 1. Bối cảnh và yêu cầu

Một tổ chức đang vận hành nền tảng OrderHub gồm website, API, dịch vụ xử lý đơn hàng, cơ sở dữ liệu, cụm Kubernetes, tài nguyên cloud, hệ thống định danh và nhiều tích hợp với nhà cung cấp. Thông tin tài sản hiện nằm rải rác trong CMDB, DNS, cloud console, repository, API gateway, pipeline và bảng theo dõi của từng nhóm.

Khi nhóm bảo mật cần đánh giá bề mặt tấn công, họ gặp các vấn đề:

- Một hostname có nhiều bản ghi ở các nguồn khác nhau.
- Một IP được thay đổi nhưng tài liệu cũ vẫn giữ địa chỉ trước đó.
- Không biết ai chịu trách nhiệm cho một endpoint.
- Tài sản production và staging bị gộp chung.
- Scanner phát hiện endpoint nhưng không có bối cảnh về owner hoặc mục đích.
- Một số dịch vụ bên thứ ba được nhắc đến như tài sản nội bộ.
- Không xác định được tài sản nào đã retire và tài sản nào chỉ tạm thời không phản hồi.
- Không thể truy vết vì sao một tài sản được đánh dấu public hoặc critical.

Nhóm quyết định xây dựng attack surface register để thống nhất cách nhận diện và quản lý tài sản. Register phải giúp trả lời:

1. Tài sản nào tồn tại trong hệ thống?
2. Tài sản thuộc môi trường và phạm vi nào?
3. Ai chịu trách nhiệm và ai có quyền quyết định?
4. Tài sản có thể tiếp cận từ đâu?
5. Tài sản kết nối hoặc phụ thuộc vào thành phần nào?
6. Dữ liệu nào đi qua tài sản và có độ nhạy cảm ra sao?
7. Bằng chứng nào xác nhận thông tin?
8. Khi nào bản ghi được xác minh gần nhất?
9. Thay đổi nào cần review lại bề mặt tấn công?
10. Tài sản đang active, planned, unknown hay retired?

## 2. Attack surface register là gì?

Attack surface register là danh mục có cấu trúc ghi nhận tài sản, điểm vào, quan hệ và thuộc tính bảo mật cần thiết để hiểu bề mặt tấn công của một hệ thống.

Một bản ghi tài sản thường mô tả:

- Định danh ổn định và tên dễ đọc.
- Loại tài sản và môi trường.
- Owner kỹ thuật, owner nghiệp vụ và nhóm vận hành.
- Phạm vi quản lý hoặc ủy quyền.
- Exposure và các điểm vào.
- Quan hệ với ứng dụng, API, hạ tầng, dữ liệu và nhà cung cấp.
- Mức criticality và phân loại dữ liệu.
- Nguồn, bằng chứng, confidence và thời điểm xác minh.
- Trạng thái vòng đời và lịch sử thay đổi.
- Liên kết tới finding, ticket, change hoặc risk record.

Register là một mô hình quản lý có kiểm soát. Nó không chỉ là file CSV chứa tên máy chủ. Nếu thiếu định danh, owner, nguồn và vòng đời, danh sách nhanh chóng trở nên cũ và không thể dùng để ra quyết định.

### 2.1. Register giải quyết vấn đề nào?

| Vấn đề | Khả năng của register |
|---|---|
| Tài sản phân tán ở nhiều hệ thống | Tập hợp bản ghi và liên kết tới nguồn gốc |
| Không rõ owner | Yêu cầu owner và người xác nhận |
| Hostname hoặc IP trùng | Chuẩn hóa và gộp theo định danh |
| Không biết exposure | Ghi điểm tiếp cận và phạm vi mạng |
| Thiếu quan hệ phụ thuộc | Mô hình hóa edge giữa các tài sản |
| Inventory cũ | Có last_verified, freshness và review date |
| Không rõ trạng thái | Dùng vòng đời thống nhất |
| Finding thiếu bối cảnh | Liên kết finding với asset ID |
| Khó điều tra thay đổi | Giữ history và change reference |

### 2.2. Phân biệt với các hệ thống liên quan

| Hệ thống | Câu hỏi chính | Quan hệ với attack surface register |
|---|---|---|
| CMDB | Tổ chức có cấu hình và quản lý những thành phần nào? | Nguồn dữ liệu quan trọng; có thể đồng bộ một số field |
| Asset inventory | Tổ chức sở hữu hoặc sử dụng tài sản nào? | Có thể là tập dữ liệu nền |
| Vulnerability register | Tài sản có lỗ hổng nào và ai xử lý? | Liên kết finding theo asset ID |
| Attack surface register | Tài sản được tiếp cận ra sao và quan hệ nào tạo bề mặt tấn công? | Tập trung exposure, entry point, trust boundary và relationship |
| Software inventory/SBOM | Artifact gồm những thành phần phần mềm nào? | Liên kết image, package, dependency và build artifact |
| Risk register | Rủi ro nào cần chấp nhận hoặc xử lý? | Liên kết risk với tài sản và finding |

Không cần thay thế mọi hệ thống bằng một register duy nhất. Chọn nguồn authoritative cho từng field và lưu reference để tránh tạo nhiều bản sao không đồng bộ.

## 3. Xác định phạm vi của register

Trước khi thiết kế schema, xác định hệ thống, tổ chức, môi trường và loại tài sản cần quản lý.

Một phạm vi có thể gồm:

- Ứng dụng web và mobile backend.
- API REST, GraphQL, gRPC và WebSocket.
- Domain, subdomain, hostname, IP và network segment.
- VM, container, Kubernetes cluster và serverless function.
- Database, object storage, cache và message broker.
- Cloud account, subscription, project và managed service.
- Identity provider, user, role, service account và workload identity.
- Build pipeline, artifact registry và dependency.
- SaaS, vendor endpoint, webhook và partner integration.
- Thiết bị, gateway hoặc hệ thống tại văn phòng nếu thuộc mục tiêu.

### 3.1. Định nghĩa ranh giới

Ghi rõ:

| Câu hỏi | Quyết định cần có |
|---|---|
| Register áp dụng cho đơn vị nào? | Business unit, product, service hoặc toàn tổ chức |
| Bao gồm môi trường nào? | Development, test, staging, production |
| Có bao gồm tài sản bên thứ ba không? | Ghi nhận dependency và owner nội bộ; xác định giới hạn quản lý |
| Có ghi tài sản tạm thời không? | Có, nếu tài sản có exposure hoặc ảnh hưởng đáng kể |
| Có lưu dữ liệu khách hàng không? | Chỉ lưu metadata tối thiểu, không sao chép dữ liệu thực |
| Ai có quyền sửa bản ghi? | Asset owner, platform team hoặc register steward |
| Ai xác nhận thông tin? | Owner và reviewer được chỉ định |
| Chu kỳ review? | Theo criticality và mức độ thay đổi |

Register cần nêu rõ mục đích sử dụng. Một register cho đánh giá external attack surface có thể ưu tiên domain, IP, certificate và public service. Register phục vụ kiến trúc nội bộ cần thêm service dependency, identity, data flow và trust boundary.

### 3.2. Phạm vi không đồng nghĩa với quyền kiểm thử

Ghi nhận một tài sản trong register không tự cấp quyền kiểm thử. Field scope cần phản ánh trạng thái quản lý hoặc ủy quyền hiện hành. Các hoạt động chủ động vẫn phải tuân thủ văn bản phê duyệt riêng.

Tách các khái niệm:

- Ownership: ai sở hữu hoặc chịu trách nhiệm về tài sản.
- Administration: ai có quyền quản trị.
- Assessment authorization: ai cho phép kiểm tra bảo mật.
- Vendor responsibility: phần nào do nhà cung cấp quản lý.
- Data responsibility: ai quyết định mục đích và cách xử lý dữ liệu.

## 4. Thiết kế mô hình dữ liệu

Schema phải đủ để quản lý tài sản nhưng không quá phức tạp đến mức owner không thể cập nhật. Bắt đầu từ các nhóm field có mục đích rõ ràng.

### 4.1. Nhóm định danh

| Field | Ý nghĩa | Ví dụ |
|---|---|---|
| asset_id | ID ổn định của bản ghi | AST-ORD-00042 |
| canonical_name | Tên chuẩn dễ đọc | OrderHub Public API |
| aliases | Tên hoặc hostname khác | api.orderhub.example.com |
| asset_type | Loại tài sản | api |
| parent_asset_id | Tài sản cha nếu có | AST-ORD-00010 |
| external_id | ID từ hệ thống nguồn | Cloud resource ID |
| record_version | Phiên bản bản ghi | 4 |

asset_id không nên phụ thuộc vào IP hoặc hostname có thể thay đổi. Khi địa chỉ IP thay đổi, bản ghi vẫn giữ ID nếu đó là cùng một tài sản logic. Nếu một tài sản được thay thế bằng một resource mới có vòng đời và định danh độc lập, tạo asset_id mới và liên kết quan hệ replacement.

### 4.2. Nhóm phân loại và môi trường

| Field | Ý nghĩa |
|---|---|
| asset_type | Application, API, domain, host, database, storage, identity, cloud_resource, workload, pipeline, vendor_service |
| environment | Development, test, staging, production, shared hoặc unknown |
| lifecycle_status | Planned, active, degraded, suspended, retired hoặc unknown |
| business_service | Dịch vụ nghiệp vụ mà tài sản hỗ trợ |
| criticality | Mức độ quan trọng đối với tổ chức |
| data_classification | Public, internal, confidential, restricted hoặc unknown |
| region | Khu vực địa lý hoặc cloud region |
| tenant_scope | Tenant hoặc phạm vi khách hàng có liên quan |

Không gộp environment và lifecycle status. Một tài sản có thể là production nhưng đang suspended; một tài sản staging vẫn có thể active.

### 4.3. Nhóm owner và trách nhiệm

| Field | Nội dung |
|---|---|
| business_owner | Người hoặc nhóm chịu trách nhiệm nghiệp vụ |
| technical_owner | Nhóm chịu trách nhiệm kỹ thuật |
| operational_contact | Đầu mối vận hành |
| security_contact | Đầu mối bảo mật |
| vendor | Nhà cung cấp nếu có |
| support_team | Nhóm hỗ trợ |
| owner_verified_at | Thời điểm owner xác nhận |
| escalation_reference | Kênh hoặc ticket escalation |

Ưu tiên group hoặc team ID ổn định thay cho tên cá nhân. Nếu cần tên cá nhân để liên hệ, quản lý trong hệ thống identity hoặc directory phù hợp và chỉ lưu reference. Khi nhân sự thay đổi, owner group vẫn có thể duy trì.

### 4.4. Nhóm định danh kỹ thuật

Tùy asset_type, ghi các field phù hợp:

- Domain: registrar, zone, hostname, record type.
- Network: IP, CIDR, ASN, subnet, VPC/VNet.
- Endpoint: scheme, host, port, method, route template.
- Cloud resource: provider, account, project, region, resource ID.
- Workload: cluster, namespace, workload name, image digest.
- Database: engine, instance ID, network endpoint, data owner.
- Identity: issuer, client ID, principal ID, role reference.
- Artifact: repository, package coordinate, digest và source revision.

Không tạo một cột duy nhất chứa mọi định danh không có cấu trúc. Dùng field theo loại tài sản hoặc bảng identifier liên kết.

### 4.5. Nhóm exposure và điểm vào

| Field | Ví dụ |
|---|---|
| exposure_zone | Internet, partner, corporate, internal, isolated |
| ingress_points | HTTPS listener, API gateway route, VPN |
| egress_dependencies | Payment provider, identity provider |
| authentication_mode | Public, session, OAuth, mTLS, service identity |
| network_reachability | Public, private, restricted, unknown |
| public_address | IP hoặc hostname công khai đã xác minh |
| exposed_ports | Danh sách port được xác nhận |
| entrypoint_verified_at | Thời điểm xác minh điểm vào |

Exposure cần có bằng chứng và thời điểm. Không dùng field boolean public duy nhất nếu cần phân biệt Internet, partner network, VPN, corporate network và internal segment.

### 4.6. Nhóm quan hệ

Một tài sản có thể:

- Được triển khai trên host hoặc cluster.
- Được expose qua load balancer hoặc API gateway.
- Đọc hoặc ghi database.
- Gọi service khác.
- Dùng identity hoặc secret reference.
- Phụ thuộc vào vendor.
- Nhận dữ liệu từ webhook hoặc message queue.
- Được build từ repository và pipeline.
- Được bảo vệ bởi WAF, firewall hoặc policy.

Mỗi quan hệ nên có loại, hướng, nguồn bằng chứng, thời điểm xác minh và owner xác nhận.

### 4.7. Nhóm bằng chứng và nguồn

Mỗi bản ghi nên có:

- source_system: CMDB, DNS, cloud API, Kubernetes, repository, scanner hoặc owner attestation.
- source_record_id: định danh trong hệ thống nguồn.
- evidence_id: ID bằng chứng.
- observed_at: thời điểm dữ liệu được thu thập.
- verified_at: thời điểm người hoặc quy trình xác minh.
- confidence: mức tin cậy.
- verification_method: phương pháp xác nhận.
- reviewer: người hoặc quy trình review.
- limitations: giới hạn của bằng chứng.

Phân biệt observed_at và verified_at. Dữ liệu có thể được quan sát hôm nay nhưng chỉ là bản ghi lịch sử chưa được owner xác nhận.

## 5. Quy tắc đặt asset ID

ID phải ổn định, duy nhất và không chứa thông tin nhạy cảm.

Một format đơn giản:

~~~text
AST-<SERVICE>-<SEQUENCE>
AST-ORD-00001
AST-ORD-00002
AST-SHR-00001
~~~

Trong đó:

- AST là prefix cho asset.
- SERVICE là mã ngắn của service hoặc domain nghiệp vụ.
- SEQUENCE là số tăng đơn điệu được cấp từ nguồn authoritative.

Không tái sử dụng asset ID đã retire. Nếu bản ghi được tạo nhầm, giữ audit history và đánh dấu invalidated theo quy trình. Không xóa lịch sử chỉ để làm sạch số thứ tự.

### 5.1. Khi nào giữ ID và khi nào tạo ID mới?

| Thay đổi | Xử lý |
|---|---|
| Hostname vẫn cùng ứng dụng, IP thay đổi | Giữ asset ID; cập nhật identifier và history |
| Certificate được gia hạn | Giữ ID cho endpoint; thêm certificate record hoặc evidence mới |
| VM được rebuild nhưng giữ cùng logical service | Có thể giữ ID service; resource instance có ID riêng |
| Database instance được thay thế bằng instance mới | Tạo ID resource mới, liên kết replaces |
| API route mới trên cùng API service | Tạo entry point record riêng; liên kết API service |
| Tách một service thành hai service độc lập | Tạo ID mới cho hai service và lưu quan hệ split_from |
| Tài sản được retire | Giữ ID và lifecycle status retired |

## 6. Chuẩn hóa dữ liệu

Dữ liệu đến từ nhiều nguồn có thể khác nhau về chữ hoa, format, timezone, tên môi trường và cách đặt tên. Chuẩn hóa trước khi gộp.

### 6.1. Hostname và domain

- Chuyển hostname sang chữ thường.
- Bỏ dấu chấm cuối DNS khi chuẩn hóa.
- Giữ nguyên FQDN gốc trong evidence.
- Phân biệt root domain, subdomain và hostname alias.
- Không gộp CNAME source với target thành một tài sản.
- Không coi wildcard là danh sách hostname đang hoạt động.

### 6.2. IP và network

- Chuẩn hóa IPv4/IPv6 theo định dạng chuẩn.
- Ghi CIDR khi tài sản đại diện cho subnet.
- Lưu observed_at vì IP có thể được cấp lại.
- Ghi private/public và network zone theo bằng chứng.
- Không dùng IP làm khóa chính cho service logic.
- Ghi rõ IP là static, dynamic hay shared nếu nguồn xác nhận.

### 6.3. Endpoint

Định danh endpoint nên gồm:

- Scheme.
- Host.
- Port.
- HTTP method hoặc protocol operation.
- Route template.
- Environment.
- Authentication boundary.

Ví dụ, GET /orders/{orderId} và POST /orders/{orderId}/cancel là hai entry point khác nhau dù cùng hostname. Không lưu URL chứa token hoặc dữ liệu cá nhân.

### 6.4. Tên môi trường và loại tài sản

Dùng controlled vocabulary để tránh các biến thể như prod, production, live, prd cùng xuất hiện. Tạo danh sách giá trị được phép và quy tắc ánh xạ.

Nếu dữ liệu nguồn không khớp, giữ raw value trong ingestion log và gán normalized value là unknown hoặc needs_review cho đến khi có quyết định.

## 7. Mô hình quan hệ và attack path

Danh sách tài sản phẳng không thể hiện được đường kết nối. Dùng relationship record để biểu diễn quan hệ giữa node.

### 7.1. Các loại quan hệ phổ biến

| Relationship | Ý nghĩa | Ví dụ |
|---|---|---|
| hosted_on | Được triển khai trên | API chạy trên Kubernetes |
| exposed_by | Được công khai qua | API được expose qua ingress |
| resolves_to | DNS phân giải tới | Hostname trỏ đến load balancer |
| calls | Gọi dịch vụ | Order service gọi payment service |
| reads_from | Đọc dữ liệu từ | API đọc database |
| writes_to | Ghi dữ liệu vào | Worker ghi order table |
| authenticates_with | Xác thực qua | Admin portal dùng identity provider |
| trusts | Tin cậy identity hoặc principal | Workload tin cậy role |
| depends_on | Phụ thuộc | App phụ thuộc SaaS |
| built_from | Được build từ | Image được tạo từ pipeline |
| protected_by | Được bảo vệ bởi | Endpoint được bảo vệ bởi WAF |
| replaces | Thay thế tài sản | VM mới thay VM cũ |

### 7.2. Relationship record

Mẫu:

~~~yaml
relationship_id: REL-ORD-00018
source_asset_id: AST-ORD-00012
relationship_type: exposed_by
target_asset_id: AST-ORD-00004
direction: source_to_target
environment: staging
confidence: confirmed
evidence_ids:
  - EVD-ORD-00421
observed_at: "2026-11-20T10:30:00+07:00"
verified_at: "2026-11-20T11:00:00+07:00"
owner_verified: true
status: active
~~~

Trong ví dụ, API service được expose qua một ingress/load balancer. Hệ thống có thể lưu edge theo chiều source-to-target đã quy định. Duy trì một quy ước hướng thống nhất để tránh hai nhóm diễn giải ngược nhau.

### 7.3. Biểu diễn sơ đồ

Ví dụ luồng đơn giản:

~~~mermaid
flowchart LR
    U[Người dùng Internet] --> W[WAF]
    W --> L[Load Balancer]
    L --> A[OrderHub API]
    A --> I[Identity Provider]
    A --> D[(Order Database)]
    A --> P[Payment Provider]
    A --> Q[Message Queue]
    Q --> R[Order Worker]
    R --> D
~~~

Sơ đồ giúp nhận diện điểm vào và dependency. Register vẫn phải lưu node và edge có ID để có thể lọc, truy vấn và đối soát tự động. Sơ đồ không thay thế metadata và bằng chứng.

## 8. Phân loại exposure và trust boundary

Dùng danh mục nhất quán để xác định cách tài sản có thể được tiếp cận.

| Zone | Diễn giải | Ví dụ |
|---|---|---|
| Internet | Có thể tiếp cận từ Internet theo cấu hình hiện tại | Public web/API |
| Partner | Chỉ dành cho mạng hoặc tích hợp đối tác | Partner API |
| Corporate | Mạng nội bộ doanh nghiệp | Admin console nội bộ |
| Internal | Service-to-service trong môi trường riêng | Internal worker |
| Restricted | Có kiểm soát mạng hoặc identity bổ sung | Database subnet |
| Isolated | Môi trường cô lập theo thiết kế | Security lab |
| Unknown | Chưa có đủ bằng chứng | Asset candidate |

Một tài sản có thể có nhiều interface thuộc nhiều zone. Khi đó, lưu từng entry point hoặc interface riêng và liên kết về asset chính.

### 8.1. Trust boundary

Ghi ranh giới tin cậy tại nơi thay đổi:

- Danh tính hoặc issuer.
- Quyền truy cập.
- Chủ sở hữu dữ liệu.
- Mạng hoặc tenant.
- Tổ chức hoặc nhà cung cấp.
- Mức phân loại dữ liệu.
- Môi trường hoặc tài khoản cloud.

Mỗi crossing nên có source, destination, protocol, authentication, data class và policy reference. Điều này giúp xác định đường đi của dữ liệu và quyền giữa các tài sản.

## 9. Criticality, exposure và confidence

Không nên gộp mọi đánh giá thành một điểm số duy nhất. Criticality, exposure, confidence và vulnerability severity trả lời những câu hỏi khác nhau.

### 9.1. Criticality

Ví dụ thang phân loại:

| Mức | Tiêu chí |
|---|---|
| Critical | Ngừng hoạt động gây ảnh hưởng nghiêm trọng tới chức năng trọng yếu hoặc dữ liệu nhạy cảm quy mô lớn |
| High | Ảnh hưởng đáng kể tới hoạt động, khách hàng hoặc quy trình quan trọng |
| Medium | Có ảnh hưởng giới hạn và phương án thay thế |
| Low | Tác động nhỏ, phạm vi hẹp |
| Unknown | Chưa có owner hoặc chưa đánh giá |

Criticality cần owner nghiệp vụ xác nhận. Không suy ra chỉ từ kích thước máy chủ hoặc số lượng endpoint.

### 9.2. Exposure

Ghi nhận bối cảnh tiếp cận:

- Internet-facing.
- Partner-facing.
- Corporate network.
- Internal service-to-service.
- Restricted network.
- Isolated.
- Unknown.

Một public endpoint không nhất thiết có rủi ro cao nhất; cần xét authentication, dữ liệu, chức năng và dependency. Tuy nhiên, public exposure làm tăng khả năng tiếp cận và thường yêu cầu freshness cùng review chặt hơn.

### 9.3. Confidence

| Mức | Điều kiện |
|---|---|
| Confirmed | Nguồn authoritative và bằng chứng hiện hành xác nhận |
| High | Nhiều nguồn độc lập phù hợp, owner đã xác nhận một phần |
| Medium | Có nguồn đáng tin nhưng còn thiếu xác minh |
| Low | Chỉ có dữ liệu lịch sử hoặc suy luận |
| Unknown | Chưa thể đánh giá |

Không tăng confidence chỉ vì có nhiều bản sao của cùng một nguồn. Ba bảng được đồng bộ từ cùng một CMDB không phải ba nguồn độc lập.

### 9.4. Risk priority

Register có thể cung cấp dữ liệu đầu vào để ưu tiên review, nhưng không thay thế quy trình đánh giá rủi ro. Có thể xây dựng quy tắc ưu tiên:

- Exposure cao và criticality cao: review thường xuyên.
- Owner unknown hoặc confidence thấp: tạo tác vụ xác minh.
- Public endpoint mới xuất hiện: yêu cầu owner xác nhận.
- Asset có dữ liệu restricted: review access và data flow.
- Dependency vendor thay đổi: đánh giá lại trust relationship.
- Asset retired nhưng còn DNS hoặc route: kiểm tra quá trình decommission.

Nếu dùng điểm số, công bố công thức, thang đo, trọng số, người phê duyệt và cách xử lý missing data. Không tạo điểm số chính xác giả tạo khi dữ liệu còn thiếu.

## 10. Mẫu asset record hoàn chỉnh

Ví dụ YAML cho một API staging:

~~~yaml
asset_id: AST-ORD-00042
canonical_name: OrderHub Public API
asset_type: api
aliases:
  - api.orderhub.example.com
environment: staging
business_service: order-management
lifecycle_status: active
criticality: high
data_classification: confidential
owners:
  business_owner: team-order-business
  technical_owner: team-order-platform
  operational_contact: oncall-order-platform
scope:
  management_scope: owned
  assessment_authorization: AS-2026-017
identifiers:
  - type: hostname
    value: api.orderhub.example.com
  - type: endpoint
    scheme: https
    port: 443
    method: GET
    route: /orders/{orderId}
exposure:
  zone: internet
  authentication_mode: oauth
  network_reachability: public
relationships:
  - relationship_id: REL-ORD-00018
    type: exposed_by
    target_asset_id: AST-ORD-00004
  - relationship_id: REL-ORD-00019
    type: reads_from
    target_asset_id: AST-ORD-00021
sources:
  - source_system: api_gateway_inventory
    source_record_id: gw-route-8842
    observed_at: "2026-11-20T10:30:00+07:00"
evidence_ids:
  - EVD-ORD-00421
  - EVD-ORD-00422
confidence: confirmed
first_seen: "2026-08-01T09:00:00+07:00"
last_verified: "2026-11-20T11:00:00+07:00"
next_review: "2026-12-20"
record_status: active
record_version: 1
~~~

Mẫu này minh họa cách nhóm field. Trong hệ thống thật, có thể tách owner, identifier, exposure, relationship và evidence thành bảng riêng. Không lưu credential, token, private key hoặc dữ liệu khách hàng trong asset record.

## 11. Tạo register từ nhiều nguồn

Bắt đầu bằng ingestion có kiểm soát. Không nhập thẳng dữ liệu thô vào register production mà không kiểm tra schema, nguồn và quyền truy cập.

### 11.1. Xác định nguồn authoritative

| Nhóm dữ liệu | Nguồn ưu tiên | Field có thể lấy |
|---|---|---|
| Domain và DNS | DNS management, registrar | Hostname, record, TTL, zone owner |
| Cloud | Cloud asset inventory/API | Resource ID, account, region, tags |
| Kubernetes | Cluster API, CMDB | Cluster, namespace, workload, service |
| API | API gateway, OpenAPI registry | Host, route, method, auth mode |
| Identity | IAM/IdP inventory | Principal ID, role, issuer |
| Application | CMDB/service catalog | Business service, owner, criticality |
| Dependency | SBOM, artifact registry | Package, image digest, build reference |
| Vendor | Vendor catalog, contract inventory | Provider, service, internal owner |
| Exposure | Firewall, load balancer, WAF | Listener, network zone, public IP |

Nguồn authoritative có thể khác nhau theo field. Ví dụ, CMDB là nguồn cho business owner nhưng cloud API là nguồn cho resource ID và region.

### 11.2. Ingestion workflow

~~~mermaid
flowchart TD
    A[Thu thập từ nguồn] --> B[Kiểm tra quyền và nguồn]
    B --> C[Chuẩn hóa field]
    C --> D[Đối chiếu asset ID]
    D --> E{Đã có bản ghi?}
    E -->|Có| F[So sánh và tạo change]
    E -->|Chưa| G[Tạo candidate record]
    F --> H[Kiểm tra conflict]
    G --> H
    H --> I[Owner xác minh]
    I --> J[Publish bản ghi]
    J --> K[Theo dõi freshness]
~~~

Các bước:

1. Xác định nguồn và quyền truy cập.
2. Ghi timestamp, source record ID và ingestion job.
3. Kiểm tra dữ liệu bắt buộc.
4. Chuẩn hóa hostname, IP, environment và asset type.
5. Ghép với asset ID hiện có bằng khóa đáng tin cậy.
6. Tạo candidate khi chưa đủ căn cứ gộp.
7. So sánh field và ghi change proposal.
8. Đưa conflict cho owner hoặc steward review.
9. Cập nhật bản ghi đã được xác minh.
10. Lưu lịch sử và thời điểm đồng bộ.

### 11.3. Tránh tự động gộp sai

Không gộp chỉ vì hai bản ghi cùng:

- IP tại một thời điểm.
- Tên service gần giống nhau.
- Hostname có cùng hậu tố.
- Tag owner giống nhau.
- Image name giống nhau.

Dùng định danh authoritative, parent-child relationship và bằng chứng owner. Khi chưa đủ chắc chắn, giữ candidate riêng và đánh dấu duplicate review.

## 12. Quản lý trạng thái vòng đời

Một asset record cần trạng thái rõ ràng.

| Status | Ý nghĩa | Hành động |
|---|---|---|
| Planned | Đã được phê duyệt nhưng chưa triển khai | Theo dõi ngày dự kiến |
| Active | Đang được sử dụng | Review theo chu kỳ |
| Degraded | Có lỗi hoặc hoạt động không đầy đủ | Ghi tình trạng và owner |
| Suspended | Tạm dừng có chủ đích | Giữ bản ghi, xác minh exposure |
| Retiring | Đang trong quy trình ngừng sử dụng | Theo dõi dependency và deadline |
| Retired | Đã xác nhận ngừng sử dụng | Kiểm tra DNS, access và dependency còn sót |
| Unknown | Chưa đủ thông tin | Tạo nhiệm vụ xác minh |

Không dùng status retired chỉ vì scanner không thấy host. Cần xác nhận từ owner, cloud inventory, DNS, deployment và dependency.

### 12.1. Quy trình retire

Khi tài sản ngừng sử dụng:

1. Owner xác nhận quyết định retire và thời điểm.
2. Kiểm tra consumer, DNS, route, certificate và dependency.
3. Lập kế hoạch decommission.
4. Gỡ public exposure và access theo change được duyệt.
5. Thu hồi identity, credential và integration không còn cần.
6. Xác minh tài sản không còn được workload sử dụng.
7. Cập nhật lifecycle status và evidence.
8. Giữ bản ghi lịch sử theo retention policy.

Register phải giữ được quan hệ tới tài sản thay thế nếu có.

## 13. Freshness và chu kỳ review

Một bản ghi chính xác lúc tạo có thể nhanh chóng lỗi thời. Định nghĩa freshness theo loại tài sản và mức criticality.

Ví dụ policy nội bộ:

| Nhóm tài sản | Chu kỳ xác minh đề xuất |
|---|---|
| Public critical service | 30 ngày hoặc khi có change |
| Public endpoint thông thường | 60–90 ngày |
| Cloud resource production | 30–60 ngày |
| Internal service | 90 ngày |
| Identity và privileged role | 30–90 ngày |
| Vendor dependency | Theo thay đổi hợp đồng hoặc kiến trúc |
| Candidate chưa xác minh | Theo SLA xác minh ngắn đã định nghĩa |

Đây là ví dụ để thiết kế policy, không phải thời hạn bắt buộc cho mọi tổ chức. Owner và security governance cần phê duyệt theo bối cảnh.

### 13.1. Freshness state

- Fresh: đã xác minh trong thời hạn.
- Due: gần tới hạn review.
- Stale: đã quá hạn.
- Unknown: chưa có timestamp.
- Change pending: nguồn phát hiện thay đổi nhưng chưa được xác nhận.

Không tự động xóa tài sản stale. Tạo task cho owner, giữ bản ghi và hiển thị trạng thái cần review.

## 14. Quản lý thay đổi và audit history

Mỗi thay đổi quan trọng nên ghi:

- asset_id và record_version.
- Field trước và sau.
- Nguồn thay đổi.
- Người hoặc job tạo thay đổi.
- Timestamp.
- Change ticket hoặc deployment reference.
- Reviewer và quyết định.
- Evidence liên quan.

Ví dụ:

| Thời điểm | Field | Giá trị cũ | Giá trị mới | Nguồn |
|---|---|---|---|---|
| 10:00 | public_address | 192.0.2.20 | 192.0.2.21 | Cloud inventory |
| 10:05 | owner | team-web | team-platform | Owner attestation |
| 10:10 | exposure | internal | internet | Load balancer config |

Không ghi đè mất giá trị cũ nếu thay đổi có ý nghĩa đối với điều tra hoặc lịch sử. Dùng audit log hoặc version history để tái dựng trạng thái tại một thời điểm.

## 15. Quyền truy cập và bảo vệ register

Register có thể chứa sơ đồ nội bộ, public endpoint, resource ID, trust relationship và thông tin owner. Nếu bị lộ, dữ liệu này có thể hỗ trợ kẻ tấn công lập bản đồ hệ thống.

Thiết kế quyền:

| Vai trò | Quyền |
|---|---|
| Register steward | Quản lý schema, taxonomy và quality rules |
| Asset owner | Xem và đề xuất cập nhật tài sản thuộc trách nhiệm |
| Security reviewer | Xem và review exposure, relationship và evidence |
| Platform operator | Đồng bộ dữ liệu kỹ thuật theo quyền |
| Auditor | Đọc bản ghi và lịch sử theo phạm vi |
| General user | Chỉ xem thông tin đã được phân loại cho phép |

Biện pháp bảo vệ:

- SSO và MFA.
- RBAC theo service, environment hoặc business unit.
- Audit log cho read/write/export khi phù hợp.
- Encryption at rest và in transit.
- Secret-free record policy.
- Backup và phục hồi.
- Retention và deletion policy.
- Kiểm soát export và chia sẻ.
- Phân loại dữ liệu của chính register.

Không đưa nội dung secret vào register. Lưu reference tới secret manager hoặc credential inventory có kiểm soát.

## 16. Liên kết register với vulnerability management

Finding nên tham chiếu asset ID để tránh nhập lại thông tin tài sản. Một finding có thể ảnh hưởng nhiều asset; một asset có thể có nhiều finding.

Ví dụ:

~~~yaml
finding_id: FIND-ORD-00912
title: Public admin endpoint missing required authentication
asset_ids:
  - AST-ORD-00051
source: authorized_security_review
severity: high
first_observed: "2026-11-20T12:10:00+07:00"
owner: team-order-platform
status: open
evidence_ids:
  - EVD-ORD-00430
remediation_ticket: SEC-3812
~~~

Finding ghi vấn đề và cách xử lý. Asset record ghi danh tính, owner, exposure và quan hệ. Khi asset thay đổi hoặc retire, vulnerability management có thể dùng relationship và lifecycle để xác định finding còn áp dụng hay cần revalidate.

## 17. Kiểm soát chất lượng dữ liệu

Đặt quality rule để phát hiện bản ghi thiếu hoặc mâu thuẫn.

### 17.1. Required fields

Tùy asset_type, có thể yêu cầu:

- asset_id.
- canonical_name.
- asset_type.
- environment hoặc lý do unknown.
- lifecycle_status.
- technical_owner hoặc trạng thái owner_unknown có ticket.
- source và observed_at.
- confidence.
- last_verified hoặc trạng thái chưa xác minh.
- scope decision nếu dùng trong assessment.

Không ép tất cả loại tài sản có cùng field kỹ thuật. Một domain không cần cluster namespace; một workload không nhất thiết có registrar.

### 17.2. Quality checks

| Kiểm tra | Điều kiện cần phát hiện |
|---|---|
| Uniqueness | asset_id trùng |
| Duplicate candidate | Hai bản ghi có identifier trùng chưa được giải quyết |
| Owner completeness | Asset active nhưng thiếu owner |
| Freshness | Quá hạn review |
| Source completeness | Không có source hoặc evidence |
| Environment consistency | Hostname production nhưng tag staging |
| Relationship integrity | Edge trỏ tới asset ID không tồn tại |
| Lifecycle consistency | Retired nhưng vẫn có public endpoint active |
| Scope consistency | Vendor asset bị gán owned không có bằng chứng |
| Secret hygiene | Field có dấu hiệu chứa token hoặc key |

### 17.3. Data quality score

Có thể đo các tỷ lệ riêng:

- Tỷ lệ asset active có owner.
- Tỷ lệ asset có source authoritative.
- Tỷ lệ public asset có last_verified còn hạn.
- Tỷ lệ relationship có evidence.
- Tỷ lệ candidate đã được xử lý.
- Tỷ lệ retired asset đã xác minh decommission.

Không nên chỉ công bố một điểm chất lượng tổng hợp. Cần hiển thị metric theo nhóm và giải thích mẫu số.

## 18. Ví dụ tình huống OrderHub

### 18.1. Nguồn dữ liệu

Nhóm nhận được các dữ kiện:

| Nguồn | Phát hiện |
|---|---|
| CMDB | OrderHub Web và OrderHub API có owner |
| DNS management | orderhub.example.com và api.orderhub.example.com |
| Cloud inventory | Load balancer, database và Kubernetes cluster |
| API gateway | Route GET /orders/{orderId}, POST /orders |
| Kubernetes | order-api và order-worker trong namespace orders |
| IAM inventory | Workload identity cho order-worker |
| Vendor catalog | Payment provider và email provider |
| Deployment pipeline | Image digest và commit được triển khai |

### 18.2. Bản ghi tài sản rút gọn

| Asset ID | Tên | Loại | Environment | Exposure | Owner | Criticality |
|---|---|---|---|---|---|---|
| AST-ORD-00001 | OrderHub Web | Application | Production | Internet | team-web | High |
| AST-ORD-00002 | OrderHub API | API | Production | Internet | team-order-platform | Critical |
| AST-ORD-00003 | Order API Ingress | Ingress | Production | Internet | team-platform | High |
| AST-ORD-00004 | Order Database | Database | Production | Restricted | team-data | Critical |
| AST-ORD-00005 | Order Worker | Workload | Production | Internal | team-order-platform | High |
| AST-ORD-00006 | Order Workload Identity | Identity | Production | Internal | team-iam | High |
| AST-ORD-00007 | Payment Provider | Vendor service | Shared | Partner | vendor-management | High |
| AST-ORD-00008 | Email Provider | Vendor service | Shared | Partner | team-messaging | Medium |

Bảng này là ví dụ rút gọn. Trong register thật, mỗi asset cần source, evidence, timestamps, lifecycle và relationship records.

### 18.3. Quan hệ chính

| Source | Relationship | Target |
|---|---|---|
| AST-ORD-00002 | exposed_by | AST-ORD-00003 |
| AST-ORD-00002 | reads_from | AST-ORD-00004 |
| AST-ORD-00002 | calls | AST-ORD-00007 |
| AST-ORD-00002 | publishes_to | Queue asset |
| AST-ORD-00005 | reads_from | Queue asset |
| AST-ORD-00005 | writes_to | AST-ORD-00004 |
| AST-ORD-00005 | authenticates_with | AST-ORD-00006 |
| AST-ORD-00001 | calls | AST-ORD-00002 |

Nhóm có thể nhìn thấy đường từ Internet tới Web, API, ingress, database và vendor dependency. Relationship giúp tìm tài sản chịu ảnh hưởng khi một endpoint hoặc identity thay đổi.

### 18.4. Phát hiện mâu thuẫn

Giả sử cloud inventory cho thấy load balancer có public IP mới, nhưng CMDB vẫn ghi IP cũ. Quy trình:

1. Giữ raw source values.
2. So sánh timestamp và source authority.
3. Xác định load balancer resource ID.
4. Kiểm tra DNS record và deployment change.
5. Yêu cầu platform owner xác nhận.
6. Cập nhật identifier với effective time.
7. Lưu old value trong history.
8. Review exposure và certificate dependency.
9. Đóng conflict khi evidence đầy đủ.

Không xóa IP cũ ngay khi thấy giá trị mới. Nó có thể vẫn được dùng trong DNS cache, allowlist hoặc log lịch sử.

## 19. Quy trình vận hành register

Một quy trình vận hành có thể gồm:

1. Register steward quản lý schema và taxonomy.
2. Nguồn dữ liệu đồng bộ theo lịch hoặc theo event.
3. Ingestion tạo candidate và change proposal.
4. Validation kiểm tra required field, duplicate và relationship.
5. Owner xác minh bản ghi.
6. Security review các tài sản public, critical hoặc có trust boundary mới.
7. Bản ghi được publish.
8. Freshness job tạo task cho bản ghi sắp hoặc đã quá hạn.
9. Decommission workflow xác nhận retire.
10. Audit định kỳ kiểm tra chất lượng và quyền truy cập.

### 19.1. RACI minh họa

| Hoạt động | Register steward | Asset owner | Platform | Security |
|---|---|---|---|---|
| Định nghĩa schema | A/R | C | C | C |
| Tạo candidate | A | C | R | C |
| Xác nhận owner và mục đích | C | A/R | C | I |
| Xác minh exposure | C | C | R | A |
| Review trust boundary | C | R | C | A |
| Cập nhật lifecycle | C | A/R | R | C |
| Audit chất lượng | A/R | C | C | C |

RACI cần điều chỉnh theo cơ cấu tổ chức. Mỗi field phải có người hoặc hệ thống chịu trách nhiệm.

## 20. Lỗi thường gặp khi xây dựng register

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng hostname làm asset ID | ID thay đổi khi domain đổi | Dùng ID ổn định riêng |
| Gộp nhiều môi trường | Không phân biệt exposure và owner | Tách theo environment |
| Không lưu source | Không thể xác minh dữ liệu | Bắt buộc source và timestamp |
| Chỉ lưu IP | Không biết logical service | Ghi loại tài sản và identifier |
| Gộp CNAME source và target | Mất quan hệ vendor | Tạo asset và edge riêng |
| Owner là tên cá nhân duy nhất | Bản ghi mất owner khi nhân sự đổi | Dùng team ID và contact reference |
| Không lưu history | Không biết thay đổi khi nào | Version và audit log |
| Tự động xóa asset stale | Mất dấu tài sản shadow hoặc tạm ngừng | Tạo task review |
| Ghi secret vào record | Register thành kho credential | Chỉ lưu reference |
| Chấm risk bằng một số duy nhất | Che khuất bối cảnh | Tách criticality, exposure, confidence |
| Relationship không có hướng | Diễn giải graph không nhất quán | Quy định source/target |
| Không có quy trình retire | Endpoint cũ vẫn tồn tại | Decommission workflow |
| Không có steward | Taxonomy và chất lượng phân rã | Chỉ định vai trò quản trị |

## 21. Checklist thiết kế và triển khai

### Schema

- [ ] Có asset ID ổn định và duy nhất.
- [ ] Có canonical name, asset type và environment.
- [ ] Có lifecycle status và criticality.
- [ ] Có business owner và technical owner.
- [ ] Có identifiers theo loại tài sản.
- [ ] Có exposure zone và entry point.
- [ ] Có relationship model.
- [ ] Có source, evidence, confidence và timestamps.
- [ ] Có version history và review date.
- [ ] Không lưu secret value hoặc dữ liệu người dùng không cần thiết.

### Ingestion và vận hành

- [ ] Đã xác định nguồn authoritative cho từng field.
- [ ] Có chuẩn hóa hostname, IP và environment.
- [ ] Có quy tắc gộp và duplicate review.
- [ ] Có quy trình owner attestation.
- [ ] Có quy trình conflict resolution.
- [ ] Có freshness policy.
- [ ] Có lifecycle và retire workflow.
- [ ] Có RBAC và audit log.
- [ ] Có quality rules và dashboard.
- [ ] Có quy trình export và retention.

### Bàn giao

- [ ] Register bao phủ đúng phạm vi đã thống nhất.
- [ ] Tài sản public và critical có owner.
- [ ] Relationship quan trọng có evidence.
- [ ] Candidate và unknown được gắn trạng thái rõ.
- [ ] Finding liên kết tới asset ID.
- [ ] Change và retire có history.
- [ ] Owner biết trách nhiệm cập nhật.

## 22. Bài tập thực hành

### Bài tập 1: Thiết kế schema

Tạo schema cho tối thiểu năm loại tài sản: application, API, cloud resource, identity và vendor service. Với mỗi loại, xác định required fields, optional fields và nguồn authoritative.

**Sản phẩm cần nộp:** Bảng schema và danh sách controlled vocabulary cho asset_type, environment, lifecycle_status, exposure_zone và confidence.

### Bài tập 2: Cấp asset ID

Từ tình huống OrderHub, tạo asset ID cho tám tài sản. Giải thích trường hợp nào giữ ID khi IP thay đổi và trường hợp nào phải tạo ID mới.

**Sản phẩm cần nộp:** Asset inventory có canonical name, asset ID, type, owner và environment.

### Bài tập 3: Tạo relationship map

Mô hình hóa quan hệ Web → API → Ingress → Database, cùng Worker → Queue → Database và API → Payment Provider. Ghi chiều quan hệ và evidence reference.

**Sản phẩm cần nộp:** Bảng relationship có source asset ID, type, target asset ID, confidence và observed_at.

### Bài tập 4: Xử lý dữ liệu mâu thuẫn

CMDB ghi public IP cũ, cloud inventory ghi public IP mới. Viết quy trình giải quyết conflict, xác định nguồn authoritative và cách giữ lịch sử.

**Sản phẩm cần nộp:** Một change proposal có source, timestamp, owner reviewer, quyết định và evidence.

### Bài tập 5: Thiết lập freshness

Đề xuất chu kỳ review cho public critical API, database restricted, internal worker, identity và vendor integration. Giải thích vì sao chu kỳ khác nhau.

**Sản phẩm cần nộp:** Freshness policy, trạng thái stale và workflow nhắc owner.

### Bài tập 6: Đánh giá chất lượng

Tạo năm quality rules để phát hiện asset thiếu owner, duplicate identifier, relationship hỏng, public asset quá hạn và retired asset vẫn có endpoint active.

**Sản phẩm cần nộp:** Ma trận rule, điều kiện kích hoạt, owner xử lý và kết quả mong đợi.

### Tiêu chí hoàn thành

Người học hoàn thành khi tạo được register có asset ID ổn định, schema theo loại tài sản, owner, environment, exposure, relationship, evidence, confidence, lifecycle và freshness; có quy trình ingestion, review, conflict resolution và retire; đồng thời giải thích được cách register hỗ trợ attack path analysis và vulnerability management.

## 23. Câu hỏi tự kiểm tra

1. Vì sao asset ID không nên phụ thuộc vào IP hoặc hostname?
2. CMDB và attack surface register có mục đích khác nhau như thế nào?
3. Khi nào nên tạo asset record riêng cho endpoint?
4. Tại sao relationship cần source, target và hướng rõ ràng?
5. Làm thế nào xử lý một asset có nhiều exposure zone?
6. Vì sao ba bản sao từ cùng một nguồn không được xem là ba bằng chứng độc lập?
7. Tại sao stale asset không nên tự động bị xóa?
8. Khi nào một tài sản thay thế cần asset ID mới?
9. Register cần liên kết với vulnerability register ra sao?
10. Những trường nào cần có để kiểm tra freshness và provenance?

## Thuật ngữ

- **Attack surface register:** Danh mục có cấu trúc về tài sản, điểm vào, exposure, quan hệ và bằng chứng.
- **Asset ID:** Định danh ổn định và duy nhất của tài sản.
- **Canonical name:** Tên chuẩn được chọn làm tên chính của bản ghi.
- **Identifier:** Định danh kỹ thuật như hostname, IP, resource ID hoặc endpoint.
- **Relationship:** Quan hệ có hướng hoặc loại xác định giữa hai tài sản.
- **Entry point:** Điểm mà người dùng, hệ thống hoặc actor có thể tương tác với tài sản.
- **Exposure zone:** Vùng mạng hoặc nhóm chủ thể có thể tiếp cận tài sản.
- **Trust boundary:** Ranh giới nơi thay đổi về danh tính, quyền, mạng, tổ chức hoặc mức tin cậy.
- **Criticality:** Mức quan trọng của tài sản đối với hoạt động hoặc dữ liệu.
- **Confidence:** Mức độ tin cậy dựa trên nguồn và bằng chứng.
- **Authoritative source:** Nguồn được chỉ định làm căn cứ chính cho một field.
- **Ingestion:** Quá trình thu thập và đưa dữ liệu từ nguồn vào register.
- **Freshness:** Mức độ mới và còn hiệu lực của dữ liệu.
- **Owner attestation:** Xác nhận của chủ sở hữu về thông tin tài sản.
- **Lifecycle status:** Trạng thái của tài sản trong vòng đời.
- **Decommission:** Quy trình ngừng sử dụng và loại bỏ tài sản an toàn.
- **Data quality rule:** Quy tắc phát hiện bản ghi thiếu, sai hoặc mâu thuẫn.
- **Audit history:** Lịch sử thay đổi có thể truy vết.

Một attack surface register hữu ích khi mỗi tài sản có định danh ổn định, owner chịu trách nhiệm, exposure và relationship có bằng chứng, cùng trạng thái vòng đời được cập nhật. Duy trì nguồn authoritative, freshness và lịch sử thay đổi giúp tổ chức nhìn thấy bề mặt tấn công theo thời gian và ưu tiên review đúng nơi.

