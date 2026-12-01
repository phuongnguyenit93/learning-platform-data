# Giới hạn chủ thể được đọc, cấp và xoay vòng thông tin xác thực

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Trong quá trình đó, ứng dụng và người vận hành cần sử dụng nhiều loại thông tin xác thực: mật khẩu database, API token, khóa truy cập, chứng chỉ TLS, private key và credential do hệ thống bên ngoài cấp. Nếu mọi thành viên trong nhóm đều có thể đọc mọi secret, tự tạo credential có quyền rộng hoặc xoay vòng thông tin xác thực của dịch vụ khác, nền tảng sẽ mất khả năng giới hạn phạm vi truy cập và truy vết trách nhiệm.

Quản lý thông tin xác thực an toàn cần xác định rõ **chủ thể nào** được thực hiện **hành động nào** trên **credential nào**, trong **ngữ cảnh nào** và trong **thời hạn bao lâu**. Quyền đọc secret, yêu cầu cấp credential, phê duyệt việc cấp, nhận giá trị bí mật, xoay vòng và thu hồi là các quyền khác nhau. IDP nên dùng danh tính người dùng và workload identity để xác thực chủ thể, áp dụng policy ở secret manager hoặc credential broker, rồi ghi audit cho toàn bộ vòng đời mà không lưu giá trị bí mật vào log.

## 1. Xác định chủ thể và loại thông tin xác thực

Chủ thể (principal) là danh tính được hệ thống xác thực và dùng để đánh giá quyền. Trong IDP, chủ thể có thể là:

- **Người dùng:** developer, service owner, on-call engineer, platform operator hoặc security administrator.
- **Workload:** ứng dụng, Pod, service account, job hoặc service chạy trong runtime.
- **Pipeline/automation:** CI/CD runner, deployment controller, operator hoặc tác vụ định kỳ.
- **Dịch vụ nền tảng:** secret broker, certificate issuer, controller hoặc hệ thống tích hợp cần gọi API khác.

Không nên xem mọi thao tác do pipeline thực hiện là thao tác của một người dùng chung. Audit cần phân biệt người khởi tạo (`initiatedBy`), workload thực thi (`executedBy`) và người phê duyệt (`approvedBy`) nếu có. Điều này giúp giới hạn quyền của từng danh tính và xác định trách nhiệm khi có thay đổi.

Thông tin xác thực có thể được chia thành các nhóm:

| Loại | Ví dụ | Đặc điểm cần quản lý |
|---|---|---|
| Static secret | Mật khẩu database, API key lâu dài | Có thể tồn tại lâu; cần kiểm soát đọc, lưu trữ, rotation và thu hồi |
| Dynamic credential | Tài khoản database hoặc token được tạo theo yêu cầu | Có TTL/lease; cần gia hạn hoặc thu hồi khi hết nhu cầu |
| Access token | OAuth access token, token gọi API | Có audience, scope, expiry và cơ chế cấp lại |
| Certificate | TLS server/client certificate | Có issuer, subject/SAN, thời hạn, mục đích sử dụng và trạng thái thu hồi |
| Private key | Khóa ký, khóa TLS, khóa mã hóa | Cần bảo vệ chặt; thường không cho phép đọc hoặc export tùy tiện |
| Bootstrap credential | Credential ban đầu để kết nối secret manager | Phải có phạm vi hẹp và được thay bằng danh tính workload ngắn hạn càng sớm càng tốt |

Mỗi loại credential cần vòng đời và chính sách riêng. Quyền đọc private key có thể nguy hiểm hơn quyền xem metadata của certificate; quyền yêu cầu một certificate mới cũng khác quyền lấy private key đã tồn tại.

## 2. Tách xác thực khỏi quyết định cấp quyền

Authentication xác minh chủ thể là ai. Authorization quyết định chủ thể được làm gì trên tài nguyên nào. Một workload đăng nhập thành công vào secret manager chưa có nghĩa workload đó được đọc mọi secret trong tổ chức.

Policy nên đánh giá ít nhất bốn yếu tố:

1. **Subject:** user ID, workload identity, pipeline identity hoặc service identity.
2. **Action:** `read`, `issue`, `renew`, `rotate`, `revoke`, `list-metadata` hoặc `administer-policy`.
3. **Resource:** secret path, secret version, certificate profile, key hoặc credential lease.
4. **Context:** service, environment, namespace, thời điểm, TTL, mức rủi ro, approval và trạng thái tài nguyên.

Ví dụ, workload `orders-api` ở `staging` có thể được đọc secret database staging của chính nó. Cùng workload đó không được đọc secret production chỉ vì tên secret tương tự. Một developer có thể yêu cầu rotation cho dịch vụ mình sở hữu, nhưng thao tác production có thể cần service owner hoặc approver khác xác nhận.

## 3. Phân biệt quyền xem metadata, đọc giá trị và quản trị

Một hệ thống quản lý secret thường chứa cả metadata và giá trị nhạy cảm. Người dùng có thể cần biết secret tồn tại, owner là ai, lần xoay vòng gần nhất khi nào hoặc phiên bản nào đang được workload tham chiếu mà không cần xem giá trị secret.

Nên tách các quyền như sau:

| Quyền | Khả năng | Ví dụ chủ thể phù hợp |
|---|---|---|
| `list-metadata` | Xem tên tham chiếu, owner, trạng thái, version metadata | Service owner, platform operator theo phạm vi |
| `read-value` | Lấy giá trị secret hoặc private material | Workload được cấp quyền, operator trong quy trình đặc biệt |
| `request-issue` | Yêu cầu tạo credential mới | Service owner hoặc automation được ủy quyền |
| `approve-issue` | Phê duyệt yêu cầu cấp credential | Approver theo policy và môi trường |
| `issue` | Tạo credential hoặc lease | Broker/controller có quyền thực thi |
| `rotate` | Tạo phiên bản mới và điều phối chuyển đổi | Workflow được phép, có thể cần approval |
| `revoke` | Vô hiệu hóa credential hoặc certificate | Security/platform role theo phạm vi |
| `manage-policy` | Thay đổi ACL, role hoặc policy | Nhóm quản trị danh tính/bảo mật rất hạn chế |

Không nên cấp quyền `read-value` chỉ để người dùng có thể xem trạng thái credential. Portal có thể hiển thị metadata, version, expiry và lịch sử mà không nhận giá trị bí mật. Quyền quản trị policy cũng nên tách khỏi quyền sử dụng secret hằng ngày.

## 4. Xây dựng ranh giới truy cập theo service và environment

Secret nên được tổ chức theo cấu trúc phản ánh ownership và môi trường, nhưng cấu trúc đường dẫn không tự tạo ra bảo mật. Secret manager phải thực thi policy trên từng request và xác minh danh tính thực.

Một cách tổ chức khái niệm:

```text
secret://commerce/orders-api/dev/database
secret://commerce/orders-api/staging/database
secret://commerce/orders-api/production/database
secret://commerce/payments-api/production/provider
```

Policy cần bảo đảm workload của `orders-api` chỉ đọc credential thuộc phạm vi được cấp. `orders-api` staging không được suy rộng quyền sang production; `payments-api` không được truy cập secret của `orders-api`. Nếu một dịch vụ cần chia sẻ credential, phải tạo quan hệ chia sẻ có chủ sở hữu, mục đích và thời hạn rõ ràng.

Tránh policy wildcard rộng như `secret://commerce/*` cho một workload chỉ cần một secret. Khi số lượng secret lớn, có thể dùng template policy theo service ID và environment, nhưng dữ liệu đầu vào để dựng policy phải lấy từ service catalog hoặc identity provider có thẩm quyền, không tin tên do client tự gửi.

## 5. Dùng workload identity thay cho credential dùng chung

Ứng dụng và pipeline không nên dùng một API key tĩnh được nhúng trong image hoặc cấu hình repository để truy cập secret manager. IDP có thể cấp workload identity ngắn hạn dựa trên danh tính runtime hoặc federation với CI/CD provider.

Một luồng tham khảo:

```mermaid
flowchart TD
    W[Workload hoặc pipeline] --> I[Xác thực workload identity]
    I --> V[Identity provider / federation]
    V --> T[Token ngắn hạn với subject và audience]
    T --> P[Secret manager policy check]
    P -->|Được phép| S[Đọc secret hoặc yêu cầu credential]
    P -->|Bị từ chối| D[Từ chối và ghi audit]
    S --> A[Workload sử dụng credential]
```

Workload identity có thể dựa trên OIDC federation, service account được xác minh, SPIFFE/SPIRE hoặc cơ chế tương đương của runtime. Token cần có audience, subject, thời hạn và scope phù hợp. Secret manager phải kiểm tra issuer, chữ ký, expiry và thuộc tính danh tính theo cấu hình tin cậy.

Với pipeline, nên dùng federation từ workload identity của CI/CD thay vì lưu access token cá nhân hoặc client secret dài hạn trong repository. Quyền cần giới hạn theo repository, branch, workflow, environment và action khi nhà cung cấp hỗ trợ các thuộc tính đó.

## 6. Thiết kế policy theo chủ thể, hành động và tài nguyên

Policy cần được quản lý tập trung, review và kiểm thử như mã. Ví dụ YAML dưới đây mô tả ý tưởng về quyền đọc một secret cụ thể cho workload staging:

```yaml
policyId: orders-api-staging-db-read
subject:
  type: workload
  id: "spiffe://platform.example/ns/commerce/sa/orders-api"
action:
  - read-value
resource:
  secretRef: "secret://commerce/orders-api/staging/database"
conditions:
  environment: staging
  audience: secret-manager
  maxTokenAge: 10m
  requireActiveService: true
effect: allow
```

Đây là policy minh họa, không phải cú pháp của một sản phẩm cụ thể. Policy thực tế cần xác minh `subject` từ token hoặc identity provider; không chấp nhận workload ID, environment hay owner do request body tự khai báo. Nếu thiếu thuộc tính hoặc policy engine không thể đánh giá, hành động nhạy cảm nên bị từ chối theo nguyên tắc default deny.

Các policy cần có owner, version, ngày hiệu lực, phạm vi áp dụng và quy trình review. Khi thay đổi mapping hoặc quyền, cần đánh giá tác động đến workload hiện có và khả năng thu hồi quyền đã cấp.

## 7. Giới hạn ai được yêu cầu cấp credential

Yêu cầu cấp credential là một hành động có thể tạo ra quyền truy cập mới. IDP cần xác định ai được yêu cầu, ai được phê duyệt, thành phần nào thực sự tạo credential và ai có thể nhận giá trị.

Một workflow cấp credential có thể gồm:

1. Service owner hoặc workload gửi yêu cầu với service ID, environment, loại credential, scope và TTL mong muốn.
2. IDP xác minh requester có quyền trên service và môi trường.
3. Policy kiểm tra loại credential, scope, quota, TTL và mức rủi ro.
4. Nếu cần, approver độc lập phê duyệt nội dung yêu cầu cụ thể.
5. Credential broker tạo credential trong secret manager hoặc hệ thống đích.
6. Quyền đọc được cấp cho workload identity cần sử dụng; requester chỉ nhận metadata hoặc reference theo policy.
7. IDP lưu lease/version, expiry, owner và execution record.

Không nên để người yêu cầu tự chọn principal bất kỳ làm người nhận. Danh tính nhận credential cần được kiểm tra với service ownership và runtime identity đã đăng ký. Quyền cấp credential không đồng nghĩa quyền đọc mọi credential vừa tạo.

## 8. Ưu tiên dynamic credential và TTL ngắn

Dynamic credential được tạo theo yêu cầu và thường có thời hạn giới hạn. Ví dụ, secret broker có thể tạo database user với quyền trên một schema, TTL 30 phút hoặc vài giờ, rồi tự thu hồi khi lease hết hạn.

Ưu điểm:

- Giảm thời gian credential có thể bị lạm dụng nếu bị lộ.
- Có thể cấp quyền tối thiểu cho một workload hoặc tác vụ.
- Có thể thu hồi theo lease thay vì phải tìm và thay một mật khẩu dùng chung.
- Audit được ai hoặc workload nào yêu cầu credential.
- Hỗ trợ automation mà không cần lưu secret dài hạn trong repository.

Dynamic credential vẫn cần kiểm soát. Broker phải giới hạn role, TTL, số lease, khả năng gia hạn và quyền của database user. Khi workload bị xóa hoặc deployment kết thúc, lease không còn cần thiết phải được thu hồi theo policy. Nếu dịch vụ đích không hỗ trợ tạo credential động, có thể dùng static secret nhưng cần owner, scope và rotation rõ ràng.

TTL phải phù hợp thời gian thực hiện. Quá ngắn có thể khiến request đang chạy bị gián đoạn; quá dài làm tăng cửa sổ rủi ro. Với tác vụ batch, nên cấp credential cho thời gian job cộng một khoảng dự phòng có kiểm soát, thay vì cấp vô thời hạn.

## 9. Cấp và phân phối secret mà không làm lộ giá trị

Sau khi credential được tạo, cần quyết định cách workload nhận giá trị. Các lựa chọn gồm:

- Secret manager API với workload identity và lấy giá trị khi cần.
- Volume hoặc CSI driver mount secret vào filesystem với quyền truy cập hạn chế.
- Agent đồng bộ secret vào runtime theo phiên bản và policy.
- Cơ chế injection của CI/CD cho một job cụ thể, với thời hạn và masking.

Biến môi trường có thể thuận tiện nhưng giá trị có thể xuất hiện trong process inspection, crash dump, debug output hoặc child process. Nếu dùng, cần hiểu mô hình process isolation và tránh dump môi trường. File mount có thể giới hạn quyền filesystem và hỗ trợ cập nhật, nhưng ứng dụng phải biết reload khi nội dung đổi.

Trong Kubernetes, đối tượng Secret mặc định không tự bảo đảm mã hóa dữ liệu tại etcd chỉ vì giá trị được biểu diễn bằng Base64. Cần bật encryption at rest cho dữ liệu nhạy cảm, giới hạn RBAC, tránh cấp quyền đọc Secret diện rộng và cân nhắc secret store CSI/external secret manager. Không nên đưa secret vào ConfigMap, image layer, Helm values công khai hoặc manifest trong Git.

Portal và API không nên trả secret value sau khi lưu. Nếu cần cho phép người dùng nhận một lần, phải có cơ chế one-time retrieval, xác thực lại, thời hạn ngắn và audit; không lưu lại giá trị trong lịch sử request hoặc browser storage.

## 10. Phân biệt quyền đọc secret với quyền xoay vòng

Rotation tạo phiên bản credential mới và chuyển consumer sang sử dụng phiên bản đó. Người có quyền đọc secret không nhất thiết cần quyền rotation; người được yêu cầu rotation cũng không nhất thiết cần nhìn thấy giá trị mới.

Một phân quyền phù hợp có thể là:

- Workload được `read` đúng secret reference mà nó cần.
- Service owner được `request-rotate` secret thuộc dịch vụ mình sở hữu.
- Credential broker có quyền tạo phiên bản mới ở hệ thống đích.
- Rotation controller có quyền cập nhật secret store và kích hoạt rollout theo policy.
- Security approver được `approve-rotate` cho credential production nhạy cảm.
- Chỉ một nhóm rất hạn chế có quyền `revoke` khẩn cấp hoặc thay đổi policy.

Thiết kế này giảm việc con người phải xem giá trị bí mật trong lúc xoay vòng. Hệ thống có thể tự tạo và phân phối phiên bản mới, trong khi người vận hành chỉ theo dõi metadata, trạng thái và kết quả kiểm tra.

## 11. Thực hiện rotation theo quy trình có overlap

Rotation an toàn thường cần giai đoạn chuyển tiếp để ứng dụng và hệ thống đích không bị mất kết nối. Một luồng tổng quát:

```mermaid
flowchart TD
    A[Yêu cầu rotation] --> B[Kiểm tra quyền, policy và approval]
    B --> C[Tạo credential version mới]
    C --> D[Cấp quyền cho consumer và phân phối reference]
    D --> E[Consumer tải hoặc reload phiên bản mới]
    E --> F[Kiểm tra kết nối và hành vi]
    F -->|Thành công| G[Thu hồi phiên bản cũ]
    F -->|Thất bại| H[Giữ phiên bản cũ trong thời hạn an toàn]
    H --> I[Điều tra, retry hoặc rollback theo policy]
    G --> J[Đóng rotation và ghi audit]
```

Các bước chính:

1. Xác định secret, consumer, môi trường và phiên bản hiện tại.
2. Xác minh quyền, thời hạn, trạng thái dịch vụ và điều kiện phê duyệt.
3. Tạo credential mới ở hệ thống đích, nếu có thể cho phép hai credential cùng hợp lệ trong một khoảng overlap.
4. Lưu phiên bản mới vào secret manager và cập nhật reference hoặc signal reload.
5. Xác minh tất cả consumer cần thiết đã nhận phiên bản mới.
6. Chạy kiểm tra kết nối hoặc thao tác đại diện, theo dõi lỗi xác thực.
7. Thu hồi credential cũ khi đủ điều kiện; đóng lease và ghi nhận kết quả.

Không được thu hồi phiên bản cũ chỉ vì secret manager đã lưu phiên bản mới. Cần xác minh consumer đã chuyển đổi. Nếu hệ thống đích chỉ cho phép một credential hợp lệ tại một thời điểm, phải dùng quy trình đặc thù như cập nhật credential và rollout theo thứ tự có kiểm soát, hoặc chấp nhận maintenance window đã được phê duyệt.

## 12. Quản lý rotation cho nhiều consumer

Một secret có thể được nhiều workload sử dụng. Rotation cần biết đầy đủ consumer để tránh một ứng dụng bị bỏ sót. Service catalog hoặc secret inventory nên lưu quan hệ giữa secret reference, service, environment và workload identity.

Trước khi rotation, hệ thống cần xác định:

- Consumer nào đang được cấp quyền đọc secret.
- Consumer nào thực sự đã truy cập trong khoảng thời gian gần đây.
- Consumer có hỗ trợ reload mà không restart không.
- Consumer có thể dùng đồng thời hai credential không.
- Consumer nào đang chạy phiên bản cũ hoặc ở trạng thái không sẵn sàng.
- Có consumer ngoài IDP hoặc tích hợp legacy chưa được đăng ký không.

Nếu không xác định được toàn bộ consumer, không nên tự động thu hồi credential cũ ngay. Có thể cần thông báo owner, thời hạn chuyển đổi và xác minh truy cập trước khi kết thúc phiên bản cũ. Credential có dấu hiệu bị lộ cần được thu hồi khẩn cấp theo incident procedure, kể cả khi việc đó gây gián đoạn.

## 13. Quản lý vòng đời certificate và private key

Certificate là một dạng thông tin xác thực có cấu trúc, thường được CA ký để liên kết public key với một danh tính hoặc mục đích sử dụng. Một quy trình cấp certificate cần xác định:

- Subject và Subject Alternative Name (SAN), ví dụ DNS name hoặc URI identity.
- Extended Key Usage (EKU), chẳng hạn server authentication hoặc client authentication.
- Key algorithm và độ dài khóa theo chuẩn tổ chức.
- Certificate Authority (CA) hoặc issuer được phép.
- Thời hạn hiệu lực và chính sách gia hạn.
- Nơi lưu private key và cách workload sử dụng.
- Cách thu hồi, kiểm tra trạng thái và xử lý khi key bị lộ.

Private key nên được tạo và giữ trong môi trường được bảo vệ như workload filesystem với permission chặt, TPM/HSM hoặc key management service tùy mức nhạy cảm. Nếu có thể, private key được tạo tại nơi sử dụng và chỉ gửi Certificate Signing Request (CSR) đến CA; tránh truyền private key qua portal hoặc API.

Certificate cần được cấp theo danh tính cụ thể. Ví dụ, certificate của `orders-api` nên có SAN tương ứng service DNS hoặc workload identity đã đăng ký; không cấp wildcard certificate quá rộng nếu không có lý do và kiểm soát phù hợp.

## 14. Gia hạn và thu hồi certificate

Certificate sắp hết hạn cần được phát hiện trước thời điểm hết hiệu lực. Rotation certificate thường gồm tạo key hoặc CSR mới, xin certificate mới, phân phối, reload listener, xác minh handshake và sau đó thu hồi certificate cũ nếu cần.

Các kiểm tra sau khi cấp:

- Certificate chain dẫn đến CA được tin cậy.
- SAN khớp hostname hoặc URI identity dự kiến.
- EKU và key usage phù hợp với mục đích.
- `NotBefore`/`NotAfter` hợp lệ và thời gian hệ thống đồng bộ.
- Private key tương ứng với public key trong certificate.
- Workload đã nạp certificate mới và handshake thành công.

Khi private key bị lộ hoặc certificate không còn đáng tin cậy, cần thu hồi qua cơ chế CA hỗ trợ như CRL hoặc OCSP, đồng thời phân phối certificate mới và xác minh consumer không còn sử dụng certificate cũ. Thu hồi certificate có thể không được mọi client nhận biết ngay lập tức; cần xem xét cache, stapling, trust store và hành vi của client.

## 15. Giới hạn quyền gia hạn và thu hồi

Renewal và revocation có tác động khác nhau. Renewal duy trì danh tính hoặc credential hợp lệ bằng cách tạo phiên bản mới; revocation làm credential hiện tại không còn được tin cậy.

Quyền nên được tách:

- Workload có thể tự động renew certificate của chính nó nếu identity, SAN và profile không thay đổi.
- Service owner có thể yêu cầu cấp lại khi thay đổi endpoint hoặc môi trường.
- CA/broker chỉ cấp certificate khi request đáp ứng policy và identity proof.
- Security operator có thể revoke khi có incident hoặc vi phạm policy.
- Thay đổi CA profile, trust bundle hoặc issuer policy thuộc quyền quản trị nền tảng rất hạn chế.

Không nên cho workload tự yêu cầu SAN tùy ý hoặc gia hạn certificate với danh tính rộng hơn. Renewal cần xác minh lại subject, audience, owner, môi trường và profile. Với certificate tự động có thời hạn ngắn, việc renew định kỳ có thể không cần phê duyệt từng lần nếu policy và identity proof được kiểm soát chặt.

## 16. Xử lý credential bị lộ hoặc nghi bị lạm dụng

Khi có dấu hiệu secret hoặc private key bị lộ, ưu tiên là hạn chế khả năng sử dụng tiếp và xác định phạm vi ảnh hưởng. Quy trình incident nên gồm:

1. Xác định credential, version, owner, consumer và thời điểm nghi bị lộ.
2. Đánh giá hành động cần thiết: disable, revoke, rotate hoặc chặn principal.
3. Thu hồi session/token/lease liên quan nếu có thể.
4. Cấp credential mới và phân phối qua đường an toàn.
5. Kiểm tra log truy cập, nguồn phát tán và dấu hiệu sử dụng trái phép.
6. Xác minh consumer đã chuyển đổi và credential cũ không còn hiệu lực.
7. Xem xét tác động đến dịch vụ, thông báo owner và cập nhật incident record.
8. Khắc phục nguyên nhân gốc như quyền quá rộng, log lộ secret hoặc credential tĩnh trong pipeline.

Không nên chỉ xóa secret khỏi repository rồi coi sự cố đã được xử lý. Giá trị đã lộ có thể vẫn hợp lệ ở hệ thống đích hoặc còn trong lịch sử Git, artifact, log và cache. Cần rotation/revocation tại nguồn xác thực và kiểm tra các bản sao có thể đã bị truy cập.

## 17. Kiểm soát quyền trong CI/CD và môi trường runtime

Pipeline và runtime có vòng đời khác nhau, nên quyền cũng cần khác nhau. CI job có thể cần đọc một secret để ký artifact hoặc truy cập registry; workload production có thể cần một credential database trong suốt thời gian chạy. Không nên dùng cùng một credential rộng cho cả hai.

Các nguyên tắc:

- Dùng workload identity federation cho pipeline khi có thể.
- Giới hạn token theo repository, workflow, branch, environment và audience.
- Cấp secret đúng job và đúng bước cần sử dụng; không đưa vào toàn bộ pipeline nếu không cần.
- Mask log chỉ là lớp giảm rủi ro; không in secret ra output ngay từ đầu.
- Tách credential build, deploy và runtime.
- Dùng short-lived token/lease và thu hồi khi job kết thúc.
- Không dùng personal access token của nhân viên làm credential automation dài hạn.
- Không đưa secret vào Docker build argument hoặc image layer; dùng secret mount/build secret mechanism phù hợp.

Ở runtime, workload identity nên được xác minh từ môi trường chạy. Việc một Pod tự khai báo service name trong header không đủ để chứng minh nó là workload đó. Secret manager cần dựa vào token hoặc chứng thư được ký và ràng buộc với runtime identity.

## 18. Bảo vệ secret trong Kubernetes và nền tảng container

Nếu IDP cấp workload trên Kubernetes, cần kiểm soát cả Kubernetes API lẫn secret manager:

- Không cấp quyền `get/list/watch` toàn bộ Secret cho mọi service account.
- Dùng service account riêng cho workload và bật token audience/expiry phù hợp nếu nền tảng hỗ trợ.
- Bật encryption at rest cho Secret trong etcd và giới hạn quyền truy cập etcd/backup.
- Ưu tiên external secret store hoặc CSI integration khi phù hợp với kiến trúc.
- Mount secret với quyền filesystem tối thiểu; tránh ghi vào image hoặc shared volume không cần thiết.
- Xác định ứng dụng có reload secret khi file thay đổi hay cần rollout.
- Hạn chế debug shell, ephemeral container và quyền đọc filesystem trong production.
- Kiểm soát backup, snapshot và export để secret không bị sao chép ra nơi ít bảo vệ hơn.

Nếu secret được đồng bộ thành Kubernetes Secret, cần hiểu rằng quyền truy cập Kubernetes API có thể trở thành đường đọc giá trị. Policy ở secret manager không đủ nếu một principal khác có thể đọc bản sao trong etcd. Phải kiểm soát cả đường phân phối và nơi lưu cuối cùng.

## 19. Audit quyền đọc, cấp và xoay vòng

Audit cần cho biết ai hoặc workload nào đã yêu cầu, đọc, cấp, renew, rotate hoặc revoke credential. Tuy nhiên, audit log tuyệt đối không nên chứa giá trị secret, private key hoặc token.

Các trường nên ghi nhận:

- Subject ID, workload identity, issuer và audience liên quan.
- Action, secret/certificate reference và version/lease ID.
- Service ID, environment, owner và resource scope.
- Request ID, correlation ID và kênh gọi (portal, CLI, API, pipeline).
- Policy ID/version và kết quả authorization.
- Approval ID, requester, approver và lý do nếu có.
- Thời điểm cấp, expiry, renewal, rotation và revocation.
- Consumer đã xác nhận chuyển đổi hay chưa.
- Kết quả, reason code và nguồn thực thi.

Không ghi access token, refresh token, password, private key, certificate private material hoặc response body có chứa secret. Nếu cần liên kết sự kiện, dùng reference ID và version ID thay vì giá trị. Audit log cần phân quyền, bảo vệ tính toàn vẹn và lưu giữ theo policy.

## 20. Xử lý khi secret manager hoặc CA không sẵn sàng

Secret manager, identity provider hoặc CA có thể gặp gián đoạn. Cần xác định hành vi của workload và operator trong từng tình huống.

| Tình huống | Hành vi nên cân nhắc |
|---|---|
| Workload mới cần secret nhưng secret manager không sẵn sàng | Không cấp quyền mặc định; retry có backoff và báo trạng thái chưa sẵn sàng |
| Workload đang chạy có credential còn hiệu lực | Tiếp tục theo lease/expiry policy; không kéo dài vô hạn khi không thể renew |
| Token workload hết hạn | Lấy token mới qua identity provider; không chuyển sang credential dùng chung dự phòng |
| Rotation tạo version mới nhưng consumer chưa nhận | Giữ version cũ trong overlap đã định nghĩa, cảnh báo và không revoke sớm |
| CA không sẵn sàng khi certificate gần hết hạn | Cảnh báo trước, dùng grace period nếu policy cho phép và không bỏ kiểm tra certificate |
| Credential bị nghi lộ | Ưu tiên revoke/chặn theo incident policy; chấp nhận gián đoạn nếu cần để giảm rủi ro |
| Audit pipeline bị lỗi | Hành động nhạy cảm có thể bị chặn nếu không bảo đảm ghi nhận theo yêu cầu |

Không nên fail open bằng cách cho phép mọi workload đọc secret khi policy engine lỗi. Grace period phải được xác định theo loại credential, thời hạn còn lại và mức độ nhạy cảm. Quyền cached không được tồn tại lâu hơn nhu cầu hoặc vượt quá chính sách đã công bố.

## 21. Ví dụ: cấp và xoay vòng credential database cho một dịch vụ

`orders-api` ở `production` cần kết nối PostgreSQL. Khi workload khởi động, runtime cung cấp identity đã được xác minh. Secret manager kiểm tra subject tương ứng với `orders-api`, environment production và policy cho phép đọc reference database của dịch vụ. Credential được tạo động với quyền chỉ trên database/schema cần thiết và lease có TTL giới hạn.

Khi credential sắp hết hạn, rotation controller yêu cầu phiên bản mới. Broker tạo database user hoặc credential mới, secret manager lưu version mới và thông báo workload reload. IDP kiểm tra kết nối bằng một thao tác không phá hủy, theo dõi lỗi xác thực và xác nhận consumer đã dùng phiên bản mới. Sau khi các replica chuyển đổi thành công, broker thu hồi credential cũ và đóng lease.

Nếu một replica vẫn dùng credential cũ, workflow không đánh dấu rotation hoàn tất. Nó chỉ rõ workload chưa chuyển đổi, giữ phiên bản cũ trong thời hạn overlap được policy cho phép và cảnh báo service owner. Nếu phát hiện credential cũ bị lạm dụng, incident workflow có thể thu hồi ngay và phối hợp rollout khẩn cấp.

Người vận hành theo dõi trạng thái, version và kết quả rotation trong portal mà không cần xem mật khẩu database. Audit lưu subject, secret reference, lease ID, version, approval và thời điểm; giá trị credential không xuất hiện trong log.

## 22. Đo lường hiệu quả quản lý thông tin xác thực

Một số chỉ số giúp đánh giá quyền có được giới hạn đúng và vòng đời credential có hoạt động tốt hay không:

- Tỷ lệ workload dùng workload identity thay cho credential tĩnh.
- Số secret có owner, service và environment được khai báo đầy đủ.
- Tỷ lệ credential được rotation trước expiry.
- Số credential quá hạn hoặc không có consumer/owner rõ ràng.
- Thời gian từ yêu cầu rotation đến khi tất cả consumer chuyển đổi.
- Số lần đọc secret bị từ chối và nguyên nhân phổ biến.
- Số policy wildcard hoặc quyền đọc rộng cần được thu hẹp.
- Số certificate sắp hết hạn, renew thất bại hoặc bị revoke.
- Số sự cố liên quan đến secret leak, quyền dư thừa hoặc credential không được thu hồi.
- Tỷ lệ audit event có đủ subject, resource, action và correlation ID.

Tỷ lệ rotation cao không tự động chứng minh an toàn nếu rotation làm gián đoạn ứng dụng hoặc credential cũ vẫn còn hiệu lực. Cần đo cả thời gian chuyển đổi, xác nhận consumer và kết quả vận hành sau rotation.

## 23. Mẫu rà soát policy và vòng đời credential

Trước khi đưa một secret hoặc certificate vào service catalog, nhóm nền tảng và owner nên rà soát:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Principal | User, workload hay pipeline nào cần truy cập? Identity được xác minh bằng cách nào? |
| Resource | Secret/certificate nào, service và environment nào sở hữu? |
| Action | Có cần metadata, read, issue, renew, rotate, revoke hay policy admin? |
| Scope | Quyền có giới hạn theo version, path, audience, TTL và consumer không? |
| Issuance | Ai được yêu cầu, ai phê duyệt và broker nào tạo credential? |
| Delivery | Workload nhận giá trị qua API, mount, agent hay CI secret injection? |
| Storage | Giá trị được mã hóa, phân quyền và backup ở đâu? |
| Rotation | Có overlap, reload, health check và xác nhận consumer không? |
| Certificate | SAN, EKU, CA, private key, expiry và revocation được quản lý thế nào? |
| Revocation | Ai được thu hồi và xử lý credential đang được sử dụng ra sao? |
| Resilience | Secret manager/CA lỗi thì lease và grace period xử lý thế nào? |
| Audit | Có truy vết requester, executor, approver, version và kết quả không? |
| Cleanup | Credential hết nhu cầu, service bị xóa hoặc owner rời nhóm được xử lý ra sao? |

Giới hạn chủ thể được đọc, cấp và xoay vòng thông tin xác thực giúp IDP duy trì ranh giới tin cậy giữa người dùng, workload và dịch vụ nền tảng. Khi mỗi hành động có principal rõ ràng, policy theo service/environment, credential có thời hạn phù hợp và rotation được xác minh trước khi thu hồi phiên bản cũ, nhóm phát triển có thể sử dụng secret và certificate qua quy trình tự phục vụ mà vẫn kiểm soát được rủi ro, trách nhiệm và khả năng phục hồi.
