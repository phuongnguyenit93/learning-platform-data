# New service review

Khi một dịch vụ mới được đưa vào môi trường công nghệ, tổ chức thường bổ sung nhiều thành phần cùng lúc: hostname, API, cổng mạng, workload, tài khoản dịch vụ, kho dữ liệu, pipeline triển khai, nhà cung cấp và luồng dữ liệu mới. Mỗi thành phần có thể tạo thêm điểm vào hoặc ranh giới tin cậy. Nếu chỉ xem xét chức năng nghiệp vụ mà không đánh giá các thay đổi này, dịch vụ có thể đi vào vận hành với endpoint công khai ngoài dự kiến, quyền quá rộng, bí mật khó quản lý hoặc thiếu khả năng giám sát.

New service review là hoạt động đánh giá bảo mật trước khi phê duyệt và đưa một dịch vụ mới vào sử dụng. Việc đánh giá cần bắt đầu từ đề xuất, theo suốt thiết kế và triển khai, sau đó xác nhận trạng thái thực tế sau khi phát hành. Kết quả phải cho biết dịch vụ sở hữu tài sản nào, tiếp xúc với ai, xử lý dữ liệu gì, phụ thuộc vào hệ thống nào, ai chịu trách nhiệm và điều kiện nào phải đạt trước khi vận hành.

Sau bài học này, người học có thể:

- Xác định thay đổi nào cần kích hoạt New service review và phạm vi cần đánh giá.
- Thu thập thông tin về chủ sở hữu, kiến trúc, dữ liệu, danh tính, kết nối, phụ thuộc và nhà cung cấp.
- Phân loại rủi ro để chọn mức review tương ứng.
- Kiểm tra bề mặt tấn công và các ranh giới tin cậy do dịch vụ mới tạo ra.
- Đặt tiêu chí bảo mật, bằng chứng và điều kiện Go/No-Go trước khi phát hành.
- Theo dõi drift, quyền sở hữu và các thay đổi tiếp theo trong suốt vòng đời dịch vụ.

## 1. New service review là gì?

New service review là quy trình xem xét một dịch vụ, ứng dụng, nền tảng hoặc tích hợp mới trước khi nó được cấp quyền truy cập vào môi trường của tổ chức hoặc phục vụ người dùng. “Dịch vụ mới” có thể là một microservice do nội bộ phát triển, một API công khai, một workload cloud, một cụm Kubernetes, một sản phẩm SaaS, một kết nối với nhà cung cấp, một hệ thống định danh hoặc một nền tảng dữ liệu.

Review cần trả lời sáu câu hỏi cốt lõi:

1. Dịch vụ là gì, phục vụ mục đích nào và ai chịu trách nhiệm?
2. Dịch vụ được triển khai ở đâu, có những tài sản và điểm vào nào?
3. Dịch vụ xử lý dữ liệu gì và dữ liệu đi qua những ranh giới tin cậy nào?
4. Danh tính nào có thể truy cập dịch vụ, và dịch vụ được cấp quyền tới những tài nguyên nào?
5. Dịch vụ phụ thuộc vào thành phần nội bộ, nhà cung cấp và chuỗi cung ứng nào?
6. Kiểm soát nào phải có trước phát hành và cách xác minh chúng trong vận hành là gì?

Review không phải một lần phê duyệt giấy tờ tách rời khỏi kỹ thuật. Kết quả cần liên kết với kiến trúc, cấu hình triển khai, kiểm thử, hồ sơ rủi ro, inventory tài sản và kế hoạch vận hành.

## 2. Khi nào cần kích hoạt review?

Nên kích hoạt quy trình khi một dịch vụ mới được tạo, mua, tích hợp, tiếp nhận hoặc chuyển vào phạm vi quản lý của tổ chức. Một dịch vụ hiện hữu cũng có thể cần review lại khi thay đổi làm tăng đáng kể bề mặt tấn công hoặc thay đổi cách xử lý dữ liệu.

| Sự kiện | Ví dụ | Lý do cần review |
|---|---|---|
| Phát triển dịch vụ nội bộ | Microservice, API, portal hoặc worker mới | Có tài sản, điểm vào, danh tính và luồng dữ liệu mới |
| Mua hoặc thuê SaaS | CRM, ticketing, analytics, file sharing | Dữ liệu và quyền truy cập được chuyển tới nhà cung cấp |
| Tích hợp nhà cung cấp | Webhook, SFTP, API key, OAuth app | Tạo kết nối và ranh giới tin cậy mới |
| Tạo workload cloud | VM, container, serverless, database hoặc storage | Có cấu hình mạng, IAM và public exposure mới |
| Mở rộng môi trường | Region mới, tenant mới, production mới | Thay đổi nơi lưu dữ liệu, quyền truy cập và phụ thuộc |
| Công bố endpoint | Public API, admin console, callback URL | Tạo điểm vào từ vùng mạng hoặc danh tính mới |
| Thêm loại dữ liệu | Dịch vụ bắt đầu xử lý dữ liệu cá nhân hoặc bí mật | Tăng tác động nếu bị truy cập hoặc làm lộ |
| Thay đổi mô hình xác thực | SSO, federation, workload identity hoặc API token | Thay đổi cách cấp và xác minh quyền |
| Chuyển giao quyền sở hữu | Dịch vụ được tiếp nhận từ nhóm hoặc công ty khác | Cần xác minh inventory, quyền, cấu hình và trách nhiệm |

Không phải mọi bản sửa nhỏ đều cần một review mới hoàn chỉnh. Tổ chức có thể định nghĩa ngưỡng thay đổi đáng kể và quy trình review rút gọn. Quyết định rút gọn phải dựa trên tác động thực tế tới tài sản, dữ liệu, danh tính, kết nối và rủi ro.

## 3. Mục tiêu và nguyên tắc review

**Xác định tài sản trước khi phát hành.** Dịch vụ phải có danh sách thành phần, hostname, endpoint, môi trường, tài khoản cloud, kho dữ liệu và chủ sở hữu. Những gì chưa biết cần được ghi thành câu hỏi mở có người xử lý.

**Đánh giá theo luồng dữ liệu và ranh giới tin cậy.** Cần biết dữ liệu đi từ người dùng hoặc hệ thống nguồn qua gateway, ứng dụng, queue, storage và nhà cung cấp nào. Mỗi lần dữ liệu vượt ranh giới cần có cơ sở chia sẻ, xác thực, phân quyền và bảo vệ phù hợp.

**Áp dụng quyền tối thiểu.** Tài khoản người dùng, tài khoản dịch vụ, pipeline và nhà cung cấp chỉ nhận quyền cần thiết cho chức năng được giao. Quyền phải có chủ sở hữu và cách thu hồi.

**Kiểm soát phơi lộ mặc định.** Endpoint, cổng quản trị, storage và giao diện vận hành chỉ được mở cho đối tượng và mạng cần thiết. Mọi điểm công khai phải có lý do, chủ sở hữu và kiểm soát tương ứng.

**Xác minh cấu hình thực tế.** Tài liệu thiết kế cần khớp với IaC, manifest, policy, gateway, DNS và trạng thái cloud. Review phải có bằng chứng từ môi trường hoặc pipeline.

**Gắn trách nhiệm với quyết định.** Mỗi điều kiện chưa đạt cần có mức rủi ro, người chấp nhận hoặc xử lý, hạn hoàn thành và tiêu chí kiểm tra lại.

## 4. Vai trò và trách nhiệm

Một review có thể cần nhiều nhóm. Quy mô tổ chức quyết định số người tham gia, nhưng trách nhiệm phải rõ ràng.

| Vai trò | Trách nhiệm chính |
|---|---|
| Service owner | Chịu trách nhiệm cuối cùng về mục đích, phạm vi, rủi ro và trạng thái vận hành của dịch vụ |
| Technical owner/architect | Cung cấp kiến trúc, phụ thuộc, luồng dữ liệu, cấu hình và quyết định kỹ thuật |
| Security reviewer | Đánh giá bề mặt tấn công, ranh giới tin cậy, kiểm soát, bằng chứng và rủi ro còn lại |
| Platform/cloud/network team | Xác minh tài khoản, mạng, IAM, DNS, ingress/egress, logging và nền tảng triển khai |
| Data owner/privacy | Phân loại dữ liệu, mục đích xử lý, nơi lưu, thời hạn lưu và yêu cầu chia sẻ |
| IAM owner | Xác nhận danh tính, cơ chế xác thực, quyền và quy trình cấp/thu hồi |
| Procurement/vendor owner | Đánh giá nhà cung cấp, hợp đồng, quyền hỗ trợ và phụ thuộc bên ngoài |
| Operations/SRE | Xác nhận giám sát, cảnh báo, backup, khôi phục, SLA và quy trình ứng phó |
| Change/release owner | Điều phối cửa kiểm soát, phê duyệt phát hành và lưu hồ sơ quyết định |

Service owner chịu trách nhiệm bảo đảm các nhóm liên quan tham gia đúng lúc. Security reviewer không thể thay thế trách nhiệm của chủ sở hữu dịch vụ đối với dữ liệu, vận hành hoặc quyết định chấp nhận rủi ro.

## 5. Tiếp nhận đề xuất dịch vụ

Review bắt đầu bằng một hồ sơ intake ngắn nhưng đủ để xác định phạm vi. Không nên bắt đầu quét hoặc đánh giá cấu hình khi chưa biết dịch vụ nào đang được đề xuất và ai có quyền cung cấp thông tin.

Hồ sơ intake cần có:

| Nhóm thông tin | Trường cần ghi |
|---|---|
| Định danh | Tên dịch vụ, mã dịch vụ, mô tả, phiên bản và môi trường dự kiến |
| Nghiệp vụ | Mục đích, người dùng, quy trình quan trọng và mức độ phụ thuộc nghiệp vụ |
| Chủ sở hữu | Service owner, technical owner, data owner và nhóm vận hành |
| Triển khai | Cloud/on-premises/SaaS, tài khoản, project, region, cluster và nền tảng |
| Kết nối | Domain, IP, port, API, webhook, ingress, egress và tích hợp |
| Danh tính | Người dùng, service account, OAuth app, workload identity và nhóm quyền |
| Dữ liệu | Loại dữ liệu, nguồn, đích, phân loại, nơi lưu, thời hạn và chia sẻ |
| Nhà cung cấp | Tên nhà cung cấp, dịch vụ phụ, quyền hỗ trợ và vị trí xử lý dữ liệu |
| Vận hành | SLA, giờ hỗ trợ, logging, monitoring, backup, DR và incident contact |
| Vòng đời | Ngày dự kiến thử nghiệm, phát hành, đánh giá lại và kế hoạch ngừng dịch vụ |

Nếu chưa có thông tin, ghi “chưa xác định”, người chịu trách nhiệm và hạn bổ sung. Không tự suy ra rằng một dịch vụ không có dữ liệu nhạy cảm hoặc không công khai chỉ vì hồ sơ intake bỏ trống.

## 6. Phân loại mức độ review

Review cần tương xứng với tác động và độ phức tạp của dịch vụ. Có thể dùng ma trận sơ bộ sau để chọn chiều sâu đánh giá; chính sách nội bộ có thể quy định mức và ngưỡng cụ thể.

| Mức | Dấu hiệu | Nội dung review |
|---|---|---|
| Cơ bản | Dịch vụ nội bộ nhỏ, không xử lý dữ liệu nhạy cảm, không mở endpoint công khai, quyền và phụ thuộc hạn chế | Inventory, owner, mạng, IAM, cấu hình nền tảng, logging và quy trình thay đổi |
| Nâng cao | Có API hoặc kết nối liên dịch vụ, xử lý dữ liệu nội bộ/khách hàng, có nhà cung cấp hoặc nhiều môi trường | Thêm threat modeling, DFD, phân quyền chi tiết, kiểm tra dependency, kiểm thử bảo mật và kế hoạch ứng phó |
| Chuyên sâu | Dịch vụ công khai hoặc trọng yếu, dữ liệu nhạy cảm, quyền đặc quyền, thanh toán, danh tính, nhiều tenant hoặc chuỗi cung ứng phức tạp | Review kiến trúc chuyên sâu, attack path, kiểm soát đa lớp, kiểm thử độc lập, phục hồi và phê duyệt rủi ro cấp phù hợp |

Mức phân loại cần được điều chỉnh nếu phát hiện đường tấn công có thể dẫn tới hệ thống trọng yếu, dữ liệu nhạy cảm hoặc quyền quản trị. Một dịch vụ có ít thành phần vẫn có thể cần review chuyên sâu nếu nó là cổng xác thực hoặc có quyền truy cập rộng.

## 7. Xác định tài sản và bề mặt tấn công

Lập inventory từ đề xuất, sơ đồ kiến trúc, cấu hình triển khai và nguồn dữ liệu nền tảng. Tìm cả tài sản trực tiếp lẫn tài sản được tạo tự động bởi pipeline hoặc nhà cung cấp.

Các nhóm cần xem xét:

- **Ứng dụng và API:** web app, REST/GraphQL/gRPC, endpoint nội bộ, webhook, callback và giao diện quản trị.
- **DNS và chứng thư:** domain, subdomain, CNAME, zone, TLS certificate, SAN và quy trình gia hạn.
- **Mạng:** IP, port, load balancer, ingress, egress, firewall, VPN, private link và network segment.
- **Compute:** VM, container, Kubernetes workload, serverless function, job và runner.
- **Dữ liệu:** database, cache, queue, object storage, backup, snapshot, data lake và export.
- **Danh tính:** user group, service account, workload identity, role, key, token, certificate và OAuth client.
- **Chuỗi cung ứng:** repository, dependency, build system, registry, artifact, image và nhà cung cấp.
- **Quan sát và vận hành:** log, metric, trace, alert, dashboard, admin tool và kênh hỗ trợ.

Mỗi tài sản cần có định danh ổn định, môi trường, owner, vị trí, trạng thái phơi lộ, dữ liệu liên quan và nguồn bằng chứng. Nếu một hostname phân giải tới hạ tầng chia sẻ, xác định rõ phạm vi kiểm soát của tổ chức trước khi đưa IP đó vào hoạt động kiểm tra.

## 8. Kiến trúc, luồng dữ liệu và ranh giới tin cậy

Sơ đồ kiến trúc cần cho thấy các thành phần, vùng mạng, danh tính và quan hệ phụ thuộc. Data Flow Diagram (DFD) cần thể hiện nguồn dữ liệu, xử lý, lưu trữ, đích nhận và ranh giới tin cậy.

Ví dụ một dịch vụ đơn hàng mới:

```mermaid
flowchart LR
    U[Người dùng] -->|HTTPS| G[API Gateway]
    G -->|OIDC token| S[Order Service]
    S -->|Service identity| D[(Order Database)]
    S --> Q[Message Queue]
    Q --> W[Invoice Worker]
    W --> O[(Object Storage)]
    W -->|TLS + scoped credential| P[Payment Provider]
    S --> L[Central Logging]
```

Sơ đồ là điểm khởi đầu. Người review cần hỏi:

- Gateway có xác thực và kiểm tra quyền theo tenant, chức năng và đối tượng không?
- Service identity có quyền đọc/ghi đúng database và queue không?
- Worker có thể truy cập storage hoặc payment provider tới mức nào?
- Queue có xác minh producer, consumer, encryption và retention không?
- Dữ liệu nào được gửi tới payment provider và có trường nào không cần thiết?
- Log có loại bỏ token, dữ liệu thanh toán và thông tin cá nhân không?
- Có đường quản trị hoặc debug nằm ngoài luồng được mô tả không?

Mỗi ranh giới tin cậy cần ghi loại đối tượng vượt qua, giao thức, cơ chế xác thực, phân quyền, mã hóa, kiểm tra đầu vào và giám sát. Không chỉ vẽ ranh giới mạng; danh tính, tenant, môi trường, nhà cung cấp và pipeline cũng là ranh giới tin cậy.

## 9. Review mạng, DNS và mức phơi lộ

Đối chiếu sơ đồ mạng với cấu hình thực tế. Xác định dịch vụ có cần truy cập Internet, mạng đối tác, mạng nội bộ hoặc chỉ một nhóm workload cụ thể.

Các câu hỏi review:

1. Domain và endpoint nào được tạo? Có chủ sở hữu và mục đích rõ không?
2. Cổng nào cần mở và giao thức nào chạy trên từng cổng?
3. Ingress có đi qua WAF, API gateway hoặc reverse proxy phù hợp không?
4. Có giao diện quản trị, health endpoint, metrics hoặc debug endpoint bị công khai không?
5. Egress được giới hạn theo đích cần thiết hay workload có thể kết nối tùy ý ra ngoài?
6. Security group, firewall, route và network policy có áp dụng nguyên tắc mặc định từ chối không?
7. TLS có được bật đúng, chứng thư có owner và lịch gia hạn không?
8. Tài nguyên staging/dev có bị nối vào dữ liệu hoặc danh tính production không?

Chỉ mở cổng và tuyến mạng cần cho chức năng. Endpoint nội bộ vẫn cần xác thực và phân quyền vì ranh giới mạng có thể thay đổi hoặc bị vượt qua. Health check nên tiết lộ trạng thái tối thiểu; endpoint metrics và admin phải giới hạn người truy cập.

## 10. Review danh tính và quyền truy cập

Dịch vụ mới thường cần ít nhất một danh tính workload hoặc tài khoản dịch vụ. Cần kiểm tra vòng đời cấp, sử dụng, xoay vòng và thu hồi danh tính đó.

| Thành phần | Câu hỏi review |
|---|---|
| Người dùng | Ai được phép truy cập? Vai trò được gán theo nhóm hay theo từng cá nhân? |
| Authentication | Dùng OIDC, SAML, mTLS, API key hay cơ chế nào? Có xác minh issuer/audience và vòng đời phiên không? |
| Authorization | Quyền được kiểm tra ở cấp chức năng, đối tượng, tenant và trường dữ liệu như thế nào? |
| Service identity | Có danh tính riêng cho từng workload và môi trường không? |
| IAM role | Quyền có giới hạn tài nguyên và hành động cần thiết không? |
| Secret | Bí mật được lưu ở secret manager nào, ai có quyền đọc và cách xoay vòng là gì? |
| Certificate | Chứng thư được cấp, gia hạn và thu hồi ra sao? Có theo dõi hết hạn không? |
| Break-glass | Có tài khoản khẩn cấp không, ai phê duyệt và mọi lần sử dụng có được giám sát không? |
| Deprovisioning | Khi service hoặc nhân sự rời đi, quyền và credential được thu hồi như thế nào? |

Không dùng chung một tài khoản dịch vụ cho nhiều ứng dụng nếu điều đó làm mờ trách nhiệm hoặc mở rộng phạm vi ảnh hưởng. Tách credential theo workload và môi trường; ưu tiên danh tính ngắn hạn hoặc cơ chế cấp token có kiểm soát khi nền tảng hỗ trợ.

## 11. Review dữ liệu và quyền riêng tư

Phân loại dữ liệu trước khi xác định kiểm soát. Dữ liệu có thể gồm thông tin công khai, nội bộ, bí mật kinh doanh, dữ liệu cá nhân, dữ liệu tài chính, thông tin xác thực hoặc dữ liệu được quản lý theo quy định chuyên ngành.

Đánh giá từng luồng dữ liệu:

- Nguồn thu thập và mục đích xử lý.
- Trường dữ liệu thực sự cần thiết cho chức năng.
- Cách xác thực người gửi và kiểm tra quyền truy cập.
- Mã hóa khi truyền và khi lưu, cùng cách quản lý khóa.
- Vị trí xử lý, sao lưu, replication và nhà cung cấp phụ.
- Thời hạn lưu, quy trình xóa và lan truyền yêu cầu xóa tới bản sao.
- Quyền truy cập nhân sự vận hành, hỗ trợ và bên thứ ba.
- Cách dữ liệu xuất hiện trong log, trace, analytics, crash dump và bản export.

Không thu thập thêm dữ liệu chỉ vì nền tảng có thể lưu. Mỗi trường cần mục đích, owner và thời hạn. Nếu dịch vụ xử lý dữ liệu cá nhân hoặc dữ liệu được quản lý, phối hợp với data owner/privacy để xác định yêu cầu đánh giá, hợp đồng và thông báo cần thiết.

## 12. Review ứng dụng, cấu hình và API

Đánh giá các kiểm soát ứng dụng theo kiến trúc và loại giao diện:

- Xác thực và phân quyền ở phía máy chủ; không tin vào trạng thái do client gửi.
- Kiểm tra input, schema, kích thước, encoding và giới hạn tài nguyên.
- Bảo vệ khỏi injection, SSRF, path traversal, deserialization và xử lý tệp không an toàn.
- CORS, CSRF, cookie, session, cache và security headers phù hợp với cách sử dụng.
- API versioning, rate limit, quota, idempotency và bảo vệ webhook.
- Upload/download, export, report, search và chức năng quản trị.
- Error handling không để lộ stack trace, secret, query hoặc trạng thái nội bộ.
- Cấu hình mặc định an toàn, tắt tài khoản mặc định và dịch vụ không cần thiết.

Với API, cần inventory route, method, authentication scheme, authorization policy, dữ liệu vào/ra và downstream dependency. Với webhook, xác minh chữ ký hoặc cơ chế xác thực nguồn, chống replay, giới hạn payload và cách xử lý retry.

## 13. Review cloud, container và nền tảng triển khai

Đối chiếu tài nguyên với baseline bảo mật của tổ chức. Kiểm tra account/project/subscription, region, network, IAM, storage, database, key management, audit logging và policy guardrail.

Đối với container và Kubernetes, xem xét:

- Image có nguồn đáng tin, được scan và có provenance phù hợp không?
- Container có chạy non-root, quyền Linux tối thiểu và filesystem phù hợp không?
- Service account có token tự động mount hoặc quyền cluster quá rộng không?
- NetworkPolicy có giới hạn giao tiếp giữa namespace và workload không?
- Secret được mount hoặc inject theo cách nào? Có bị đưa vào image, manifest hoặc log không?
- Ingress, service type, node port và dashboard có phơi lộ ngoài dự kiến không?
- Admission policy, resource limit, runtime security và audit log đã được cấu hình chưa?

Đối với serverless, kiểm tra trigger, event source, permission, concurrency, timeout, egress, secret và quyền gọi dịch vụ khác. Với database/storage, xác minh public access, encryption, backup, access policy và audit trail.

## 14. Review dependency và chuỗi cung ứng

Dịch vụ mới kéo theo dependency trực tiếp và gián tiếp: thư viện, package, base image, plugin, build action, runner, artifact, registry và dịch vụ do nhà cung cấp vận hành.

Review cần xác định:

- Dependency có nguồn và phiên bản rõ ràng không?
- Có lockfile, SBOM hoặc cơ chế inventory tương đương không?
- Có kiểm tra lỗ hổng, malware, license và dependency confusion theo quy trình không?
- Build có chạy trong môi trường được kiểm soát và quyền tối thiểu không?
- Artifact có được ký hoặc xác minh tính toàn vẹn trước triển khai không?
- Ai có thể sửa repository, pipeline, runner và release approval?
- Nhà cung cấp có quyền hỗ trợ hoặc truy cập production không? Quyền đó có giới hạn và ghi log không?
- Có quy trình cập nhật, vá lỗi, thông báo sự cố và chấm dứt hợp đồng không?

Không chỉ đánh giá nhà cung cấp chính. Xem xét các subprocessors hoặc dịch vụ phụ có thể nhận dữ liệu, token hoặc quyền truy cập. Rủi ro chuỗi cung ứng phải được gắn với dữ liệu và quyền thực tế mà dependency có thể chạm tới.

## 15. Logging, monitoring và ứng phó sự cố

Một dịch vụ chỉ có thể vận hành an toàn khi tổ chức phát hiện được hoạt động bất thường và biết ai chịu trách nhiệm xử lý. Trước khi phát hành, xác nhận:

- Audit log ghi nhận đăng nhập, thay đổi quyền, thay đổi cấu hình và thao tác quản trị.
- Application log và trace có request ID/correlation ID để liên kết sự kiện.
- Cảnh báo cho lỗi xác thực, truy cập trái phép, thay đổi public exposure, quyền IAM và hoạt động dữ liệu bất thường.
- Log được gửi tới nền tảng tập trung, có kiểm soát quyền và chống sửa đổi theo yêu cầu.
- Secret, token, password, dữ liệu cá nhân và payload nhạy cảm được loại bỏ hoặc che.
- Có owner nhận cảnh báo, lịch trực, escalation path và runbook.
- Có quy trình cô lập, thu hồi credential, bảo toàn bằng chứng và phục hồi.

Thiết lập baseline cho hành vi bình thường sau khi phát hành. Cảnh báo cần có hướng dẫn xử lý, mức ưu tiên và tiêu chí xác nhận; tránh bật quá nhiều cảnh báo không có owner.

## 16. Tính sẵn sàng, backup và phục hồi

Review tính sẵn sàng theo mức độ quan trọng nghiệp vụ. Xác định mục tiêu RTO/RPO, phụ thuộc đơn điểm, giới hạn quota, capacity, timeout, retry và hành vi khi dịch vụ phụ trợ không hoạt động.

Kiểm tra:

- Backup có bao phủ dữ liệu và cấu hình cần khôi phục không?
- Backup có mã hóa, quyền truy cập riêng và khả năng chống xóa trái phép không?
- Việc khôi phục đã được thử nghiệm theo tần suất phù hợp chưa?
- Queue và retry có thể tạo duplicate hoặc xử lý sự kiện sai thứ tự không?
- Rate limit, circuit breaker và bulkhead có bảo vệ dịch vụ khi dependency lỗi không?
- Có phương án failover, rollback và thông báo người dùng không?
- Dịch vụ có phụ thuộc vào một cá nhân, một khóa hoặc một nhà cung cấp duy nhất không?

Không chấp nhận kế hoạch backup chỉ dựa trên trạng thái “job thành công”. Cần bằng chứng khôi phục dữ liệu hoặc cấu hình trong điều kiện thử nghiệm phù hợp.

## 17. Tiêu chí bảo mật và cửa phê duyệt

Trước khi review, xác định tiêu chí bắt buộc và tiêu chí có thể chấp nhận theo mức rủi ro. Ví dụ:

| Miền kiểm soát | Tiêu chí chấp nhận tối thiểu |
|---|---|
| Ownership | Có service owner, technical owner và vận hành owner được xác nhận |
| Inventory | Tài sản, hostname, endpoint, cloud resource và dependency chính được ghi nhận |
| Exposure | Ingress/egress, cổng và giao diện quản trị có mục đích và giới hạn rõ |
| Identity | Authentication, authorization, service identity và secret có owner, quyền tối thiểu |
| Data | Phân loại, luồng dữ liệu, mã hóa, retention và chia sẻ đã được đánh giá |
| Application | Kiểm soát API, input, session, error handling và cấu hình nền tảng đã được kiểm tra |
| Supply chain | Dependency, build, artifact và quyền nhà cung cấp được kiểm soát |
| Monitoring | Audit log, cảnh báo, owner và runbook đã sẵn sàng |
| Resilience | Backup, khôi phục, rollback và phụ thuộc trọng yếu đã được xác minh |
| Evidence | Có kết quả kiểm thử, cấu hình hoặc bằng chứng vận hành hỗ trợ quyết định |

Có thể dùng ba trạng thái:

- **Go:** tiêu chí bắt buộc đạt; rủi ro còn lại được chấp nhận theo thẩm quyền.
- **Conditional Go:** chỉ cho phép phát hành có giới hạn khi điều kiện, thời hạn, owner và kiểm soát bù được ghi rõ.
- **No-Go:** còn lỗ hổng hoặc thiếu bằng chứng có thể gây rủi ro vượt ngưỡng; cần xử lý trước phát hành.

Quyết định Conditional Go phải có người chấp nhận rủi ro đúng thẩm quyền, thời hạn hết hiệu lực và kế hoạch đóng điều kiện. Không dùng trạng thái này để biến một rủi ro nghiêm trọng chưa kiểm soát thành việc tồn đọng không thời hạn.

## 18. Quy trình New service review từ đầu đến cuối

Quy trình tham khảo gồm các bước sau:

1. **Intake:** service owner gửi mục đích, phạm vi, owner, dữ liệu, môi trường và thời điểm dự kiến.
2. **Triage:** phân loại mức độ review và xác định nhóm cần tham gia.
3. **Discovery:** lập inventory tài sản, endpoint, danh tính, dữ liệu, dependency và nhà cung cấp.
4. **Design review:** xem kiến trúc, DFD, trust boundary, attack path và yêu cầu bảo mật.
5. **Implementation review:** kiểm tra cấu hình, IaC, IAM, secret, pipeline, dependency và log.
6. **Verification:** chạy kiểm thử phù hợp, xác minh bằng chứng và khắc phục phát hiện.
7. **Decision:** ghi Go/Conditional Go/No-Go, rủi ro tồn dư và người phê duyệt.
8. **Release:** phát hành theo change process, theo dõi telemetry và xác minh trạng thái thực tế.
9. **Post-launch review:** đối chiếu inventory với tài sản đang chạy, kiểm tra drift và hoàn thành điều kiện còn lại.

```mermaid
flowchart TD
    A[Đề xuất dịch vụ] --> B[Intake và phân loại]
    B --> C[Inventory và sơ đồ luồng dữ liệu]
    C --> D[Review kiến trúc và kiểm soát]
    D --> E[Triển khai và kiểm thử]
    E --> F{Tiêu chí bảo mật đạt?}
    F -->|Chưa| G[Khắc phục hoặc No-Go]
    G --> D
    F -->|Đạt| H[Phê duyệt phát hành]
    H --> I[Go-live và giám sát]
    I --> J[Post-launch review và cập nhật inventory]
```

Mỗi bước cần đầu vào, người chịu trách nhiệm, đầu ra và tiêu chí hoàn thành. Không chuyển trạng thái chỉ vì đã tổ chức cuộc họp; cần có bằng chứng cho quyết định.

## 19. Tình huống thực hành: đưa dịch vụ thông báo mới vào vận hành

Một nhóm sản phẩm đề xuất dịch vụ thông báo gửi email giao dịch và webhook cho khách hàng. Dịch vụ chạy trên cloud, có public API nhận yêu cầu từ backend, queue xử lý bất đồng bộ, worker gửi email qua nhà cung cấp và lưu trạng thái gửi trong database. Dịch vụ cần thông tin email, mã khách hàng, mẫu thông báo và trạng thái giao dịch.

### Bước 1: Intake và phân loại

Service owner xác nhận mục đích, người dùng, môi trường, dữ liệu và SLA. Dịch vụ nhận dữ liệu khách hàng và gọi nhà cung cấp bên ngoài; review được xếp mức nâng cao. Data owner và vendor owner tham gia để xác định trường dữ liệu cần gửi, vị trí xử lý và điều khoản hỗ trợ.

### Bước 2: Inventory và luồng dữ liệu

Nhóm lập danh sách API gateway, hostname, queue, worker, database, secret, service identity, DNS và endpoint webhook. DFD cho thấy email và mã khách hàng đi từ backend tới queue, sau đó worker gửi một phần dữ liệu tới nhà cung cấp. Nhóm xác định ranh giới tin cậy tại API gateway, queue, cloud account và nhà cung cấp.

### Bước 3: Review kiểm soát

Security reviewer yêu cầu xác thực service-to-service, quyền queue riêng cho producer/consumer, secret lưu trong secret manager và egress giới hạn tới endpoint nhà cung cấp cần thiết. API kiểm tra tenant và quyền gửi thông báo. Payload webhook có chữ ký, timestamp và cơ chế chống replay. Log ghi trạng thái gửi và request ID nhưng không ghi nội dung email hoặc token.

### Bước 4: Kiểm thử và bằng chứng

Nhóm kiểm tra quyền truy cập chéo tenant, xác thực webhook, retry, duplicate delivery, rate limit, secret rotation và public exposure. Kết quả kiểm thử được lưu cùng cấu hình IAM, network policy, log mẫu đã che dữ liệu và bằng chứng backup/restore database.

### Bước 5: Quyết định và phát hành

Review xác nhận các tiêu chí bắt buộc đã đạt. Một cảnh báo về tỷ lệ gửi lỗi còn thiếu được ghi thành điều kiện Conditional Go với owner và thời hạn ngắn, đồng thời có dashboard và cảnh báo cơ bản thay thế trong giai đoạn đầu. Người có thẩm quyền chấp nhận rủi ro ký quyết định. Sau phát hành, nhóm xác minh DNS, endpoint, queue, quyền và log thực tế khớp inventory.

### Bước 6: Đánh giá sau phát hành

Sau giai đoạn vận hành đầu tiên, nhóm kiểm tra tỷ lệ lỗi, retry, egress, quyền truy cập, dữ liệu gửi tới nhà cung cấp và các endpoint mới xuất hiện. Điều kiện cảnh báo được hoàn tất; inventory và sơ đồ luồng dữ liệu được cập nhật theo trạng thái thực tế.

Tình huống cho thấy review cần theo dõi cả dịch vụ, nhà cung cấp, danh tính workload, dữ liệu và hành vi sau khi phát hành. Một thiết kế ban đầu đúng vẫn có thể drift nếu cấu hình, quyền hoặc dependency thay đổi.

## 20. Hồ sơ review và bằng chứng cần lưu

Hồ sơ cần đủ để người khác hiểu quyết định đã được đưa ra trên cơ sở nào. Có thể lưu:

- Intake và phân loại mức review.
- Tên dịch vụ, mã, version, owner, môi trường và ngày phát hành.
- Inventory tài sản, domain, IP, port, API, cloud resource và dependency.
- Sơ đồ kiến trúc, DFD và trust boundary.
- Phân loại dữ liệu, retention, vị trí xử lý và danh sách nhà cung cấp.
- Ma trận danh tính, role, service account và quyền IAM.
- Kết quả kiểm tra mạng, cấu hình, ứng dụng, dependency và pipeline.
- Kết quả kiểm thử bảo mật, finding, mức rủi ro và bằng chứng khắc phục.
- Quyết định Go/Conditional Go/No-Go và người phê duyệt.
- Điều kiện còn lại, owner, deadline, biện pháp bù và tiêu chí đóng.
- Kết quả post-launch review, thay đổi inventory và drift đã xử lý.

Không lưu mật khẩu, token, private key hoặc dữ liệu thật không cần thiết trong hồ sơ review. Bằng chứng nhạy cảm phải được đặt trong kho có quyền truy cập, thời hạn lưu và kiểm soát chia sẻ phù hợp.

## 21. Theo dõi sau phát hành và quản lý drift

Review không kết thúc ở thời điểm Go-live. Sau phát hành, so sánh inventory được duyệt với trạng thái thực tế:

- Hostname, endpoint, port hoặc public IP mới xuất hiện.
- IAM role, service account, key, token hoặc OAuth grant thay đổi.
- Storage, database, queue hoặc snapshot đổi quyền truy cập.
- Dependency, image, artifact, pipeline hoặc runner được cập nhật.
- Nhà cung cấp thêm subprocessors, region hoặc quyền hỗ trợ.
- Luồng dữ liệu, loại dữ liệu hoặc retention thay đổi.
- Logging, alert, backup hoặc cấu hình phục hồi bị tắt hay suy giảm.

Mọi drift cần được phân loại: thay đổi đã được duyệt, thay đổi ngoài dự kiến, thay đổi tạm thời hoặc phát hiện sai. Với drift có rủi ro, mở change/incident phù hợp, gắn owner và xác minh khắc phục. Cập nhật inventory và DFD sau khi thay đổi được chấp thuận.

Tần suất post-launch review nên theo rủi ro và chính sách nội bộ. Dịch vụ công khai, trọng yếu hoặc xử lý dữ liệu nhạy cảm cần giám sát liên tục và đánh giá lại khi có thay đổi đáng kể.

## 22. Ngừng dịch vụ và thu hồi quyền

Khi dịch vụ được thay thế hoặc ngừng sử dụng, cần đóng các điểm truy cập và xóa quyền còn sót:

1. Xác nhận service owner, thời điểm ngừng và hệ thống phụ thuộc cần chuyển đổi.
2. Thông báo người dùng, nhà cung cấp và nhóm vận hành theo kế hoạch.
3. Tắt endpoint, DNS, ingress, port, webhook và lịch chạy không còn cần thiết.
4. Thu hồi service account, IAM role, API key, token, certificate và quyền nhà cung cấp.
5. Di chuyển hoặc xóa dữ liệu theo retention, hợp đồng và yêu cầu áp dụng.
6. Xử lý backup, snapshot, queue tồn đọng, log và bản sao dữ liệu.
7. Xác minh không còn endpoint hoặc credential hoạt động ngoài dự kiến.
8. Cập nhật inventory, sơ đồ kiến trúc, danh mục dependency và trạng thái dịch vụ.

Không chỉ xóa workload rồi coi dịch vụ đã biến mất. DNS cũ, token chưa thu hồi, bucket mồ côi hoặc tài khoản nhà cung cấp còn hiệu lực vẫn có thể tạo bề mặt tấn công.

## 23. Sai lầm thường gặp

- **Review quá muộn:** dịch vụ đã được triển khai trước khi owner và security biết. Hãy đưa review vào quy trình intake và release.
- **Chỉ xem tài liệu thiết kế:** cấu hình thực tế có thể khác sơ đồ. Hãy xác minh IaC, IAM, DNS và trạng thái cloud.
- **Bỏ sót danh tính dịch vụ:** workload có thể dùng role mặc định hoặc credential dùng chung. Hãy lập ma trận identity và quyền.
- **Bỏ qua nhà cung cấp phụ:** dữ liệu có thể được chuyển tiếp tới subprocessors. Hãy xem chuỗi xử lý và hợp đồng liên quan.
- **Chỉ đánh giá ingress:** egress có thể mở đường tới dịch vụ bên ngoài hoặc dữ liệu nhạy cảm. Hãy kiểm tra cả hai chiều.
- **Không có owner cho tài sản:** phát hiện và cảnh báo không được xử lý. Mỗi tài sản cần owner kỹ thuật và nghiệp vụ phù hợp.
- **Chấp nhận ngoại lệ không thời hạn:** rủi ro tạm thời trở thành trạng thái lâu dài. Hãy đặt deadline, owner và điều kiện đóng.
- **Không cập nhật inventory sau go-live:** tài sản thực tế lệch khỏi hồ sơ được duyệt. Hãy đối chiếu trạng thái sau phát hành.
- **Coi kiểm thử đạt là bảo đảm tuyệt đối:** kiểm thử chỉ phản ánh phạm vi và thời điểm cụ thể. Hãy kết hợp thiết kế, cấu hình, giám sát và quản lý thay đổi.
- **Quên ngừng dịch vụ:** DNS, credential, backup hoặc tích hợp vẫn còn hoạt động. Hãy có quy trình decommission và xác minh.

## 24. Checklist New service review

### Intake và phạm vi

- [ ] Có mô tả dịch vụ, mục đích, service owner và technical owner.
- [ ] Xác định môi trường, mức quan trọng, người dùng và thời điểm phát hành.
- [ ] Phân loại dữ liệu, nhà cung cấp, tích hợp và các hệ thống phụ thuộc.
- [ ] Xác định mức review và các nhóm cần tham gia.

### Kiến trúc và bề mặt tấn công

- [ ] Có inventory domain, IP, port, API, workload, storage và dependency.
- [ ] Có sơ đồ kiến trúc, DFD và trust boundary.
- [ ] Ingress, egress, DNS, TLS và giao diện quản trị được xem xét.
- [ ] Danh tính người dùng, service identity, IAM role và secret được xác định.
- [ ] Quyền được giới hạn theo chức năng, tài nguyên, tenant và môi trường.
- [ ] Dữ liệu có mục đích, mã hóa, retention và quy tắc chia sẻ rõ.
- [ ] Dependency, pipeline, artifact và quyền nhà cung cấp được đánh giá.

### Kiểm soát và phát hành

- [ ] Cấu hình nền tảng, ứng dụng và API được kiểm tra.
- [ ] Logging, monitoring, alert, incident contact và runbook sẵn sàng.
- [ ] Backup, restore, rollback và mục tiêu phục hồi được xác minh.
- [ ] Kiểm thử phù hợp đã hoàn thành và finding được xử lý hoặc chấp nhận đúng thẩm quyền.
- [ ] Quyết định Go/Conditional Go/No-Go có bằng chứng và người phê duyệt.
- [ ] Ngoại lệ có owner, deadline, biện pháp bù và tiêu chí đóng.

### Sau phát hành và ngừng dịch vụ

- [ ] Trạng thái thực tế đã được đối chiếu với inventory được duyệt.
- [ ] Drift và điều kiện còn lại có owner và thời hạn.
- [ ] Review sau phát hành đã được lên lịch và hoàn thành theo mức rủi ro.
- [ ] Khi ngừng dịch vụ, endpoint, DNS, credential, quyền nhà cung cấp và dữ liệu được xử lý.
- [ ] Inventory và hồ sơ vòng đời được cập nhật.

## 25. Kết luận

New service review đưa bảo mật vào toàn bộ quá trình tiếp nhận và vận hành một dịch vụ mới. Review cần bắt đầu từ mục đích và chủ sở hữu, sau đó xác định tài sản, luồng dữ liệu, ranh giới tin cậy, danh tính, mạng, dependency, nhà cung cấp và khả năng vận hành. Quyết định phát hành phải dựa trên tiêu chí rõ ràng và bằng chứng có thể kiểm tra. Sau go-live, inventory cần được đối chiếu với trạng thái thực tế, drift phải có người xử lý và khi dịch vụ ngừng hoạt động, mọi điểm truy cập cùng quyền còn lại phải được thu hồi.
