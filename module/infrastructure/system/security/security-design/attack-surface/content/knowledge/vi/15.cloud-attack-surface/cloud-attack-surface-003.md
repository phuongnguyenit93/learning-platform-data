# IAM role

Hạ tầng cloud sử dụng danh tính để xác định ai hoặc thành phần nào đang yêu cầu một hành động, và dùng quyền để quyết định hành động đó có được phép hay không. Một workload có thể cần đọc object storage, một service cần truy vấn database, một pipeline cần triển khai ứng dụng hoặc một quản trị viên cần vận hành tài nguyên. Nếu mỗi thành phần dùng credential dài hạn và quyền rộng, một sự cố ở một nơi có thể mở đường truy cập tới nhiều tài nguyên khác.

**IAM role** là một danh tính hoặc tập quyền có thể được một principal đủ điều kiện đảm nhiệm trong một khoảng thời gian hoặc ngữ cảnh nhất định. Trong nhiều nền tảng cloud, role được dùng để cấp quyền tạm thời cho người dùng, workload hoặc dịch vụ mà không cần chia sẻ một credential dài hạn cho từng thành phần. Cách triển khai cụ thể khác nhau giữa các nhà cung cấp, nhưng các khái niệm quan trọng gồm principal, trust relationship, permission policy, điều kiện nhận role, session và phạm vi tài nguyên.

IAM role là một phần quan trọng của cloud attack surface. Một role cấu hình sai có thể cho phép principal không phù hợp nhận quyền, cho phép workload truy cập tài nguyên ngoài nhu cầu, hoặc tạo đường leo thang đặc quyền từ một dịch vụ ít nhạy cảm tới tài khoản quản trị. Vì vậy, cần quản lý role như một tài sản bảo mật: có owner, mục đích, trust boundary, quyền tối thiểu, vòng đời, bằng chứng và kiểm thử định kỳ.

## 1. Vai trò của IAM role trong cloud identity

IAM (Identity and Access Management) quản lý danh tính, xác thực, quyền và chính sách truy cập tài nguyên. Role là một cách biểu diễn quyền có thể được sử dụng bởi nhiều loại principal theo một trust policy hoặc cơ chế cấp quyền tương ứng.

Các thành phần thường gặp:

- **Principal:** người dùng, nhóm, service account, workload, ứng dụng, tài khoản cloud hoặc dịch vụ yêu cầu truy cập.
- **Role:** danh tính hoặc tập quyền được đảm nhiệm trong một ngữ cảnh cụ thể.
- **Trust relationship:** quy tắc xác định principal hoặc nguồn danh tính nào được phép nhận hoặc sử dụng role.
- **Permission policy:** quy tắc xác định những hành động role được phép hoặc bị từ chối thực hiện trên tài nguyên.
- **Session:** phiên sử dụng role, thường có thời hạn và có thể mang theo context hoặc claims.
- **Resource policy:** chính sách gắn trực tiếp với tài nguyên để quy định principal nào được truy cập.
- **Condition:** điều kiện bổ sung như audience, source identity, network, thời gian, tag hoặc mức xác thực.

Không nên gộp trust policy và permission policy thành một khái niệm. Trust policy quyết định ai có thể nhận role; permission policy quyết định role có thể làm gì sau khi được nhận. Cả hai đều cần được kiểm tra.

### 1.1. Role khác user và service account

User thường đại diện cho một người hoặc một danh tính con người. Service account hoặc workload identity đại diện cho một ứng dụng, tiến trình hoặc dịch vụ. Role thường mô tả quyền mà principal có thể nhận trong một ngữ cảnh.

Một user có thể được phép đảm nhiệm role quản trị trong thời gian ngắn. Một workload có thể nhận role đọc một bucket. Một pipeline có thể nhận role triển khai vào một môi trường cụ thể.

Tên gọi và mô hình khác nhau giữa cloud provider. Một nền tảng có thể gọi danh tính workload là managed identity hoặc service account; một nền tảng khác dùng role assumption hoặc federated identity. Khi thiết kế, hãy tập trung vào principal, trust, quyền, thời hạn và tài nguyên thay vì chỉ dựa vào tên sản phẩm.

### 1.2. Role không tự chứng minh danh tính

Việc một request mang tên role hoặc một claim có giá trị nhất định không đủ để chứng minh request được phép. Hệ thống phải xác minh credential, issuer, audience, chữ ký hoặc cơ chế xác thực phù hợp; sau đó mới áp dụng policy để xác định quyền.

Không dùng tên role, biến môi trường hoặc header do client tự đặt làm bằng chứng authorization. Danh tính phải đến từ một nguồn xác thực được tin cậy và được ràng buộc với đúng workload hoặc người dùng.

## 2. Vòng đời sử dụng role

Một luồng sử dụng role thường gồm các bước:

~~~mermaid
sequenceDiagram
  participant P as Principal
  participant I as Identity / STS
  participant T as Trust policy
  participant R as Role permissions
  participant S as Cloud service
  P->>I: Yêu cầu nhận role
  I->>T: Kiểm tra principal và điều kiện trust
  T-->>I: Cho phép hoặc từ chối
  I->>I: Tạo session credential có thời hạn
  I-->>P: Cấp credential/session
  P->>S: Gọi API bằng session credential
  S->>R: Đánh giá permission policy
  R-->>S: Allow hoặc deny
  S-->>P: Trả kết quả
~~~

Luồng cụ thể có thể dùng token exchange, federation, service account binding, managed identity hoặc cơ chế riêng của nhà cung cấp. Dù triển khai thế nào, cần kiểm tra cả bước nhận role và bước sử dụng quyền.

### 2.1. Role session

Role session là khoảng thời gian principal sử dụng quyền của role. Session có thể có thời hạn, source identity, session name, tags, audience hoặc claims. Các thuộc tính này giúp giới hạn và truy vết quyền.

Thời hạn session nên phù hợp với nhiệm vụ. Session quản trị nhạy cảm nên ngắn và có thể yêu cầu xác thực tăng cường. Workload có thể cần session tự động làm mới, nhưng việc làm mới phải tiếp tục xác minh danh tính và điều kiện trust.

### 2.2. Credential tạm thời

Credential tạm thời giúp giảm rủi ro so với secret dài hạn được nhúng trong mã nguồn hoặc image. Tuy nhiên, credential tạm thời vẫn có thể bị đánh cắp và sử dụng cho tới khi hết hạn hoặc bị thu hồi theo cơ chế hỗ trợ.

Cần bảo vệ:

- Nơi credential được cấp và lưu trong tiến trình.
- Quyền đọc bộ nhớ, file tạm và process environment.
- Log, crash dump và telemetry.
- Giao tiếp với token service hoặc metadata endpoint.
- Cơ chế refresh và thời hạn credential.
- Quy trình phản ứng khi credential bị lộ.

## 3. Trust policy và permission policy

Hai lớp policy này giải quyết hai câu hỏi khác nhau.

| Policy | Câu hỏi | Ví dụ |
|---|---|---|
| Trust policy | Principal nào được phép nhận role? | Workload identity từ một cluster và namespace đã xác định |
| Permission policy | Role được làm gì? | Chỉ đọc object trong một bucket cụ thể |
| Resource policy | Ai được truy cập tài nguyên này? | Một role cụ thể được đọc queue |
| Boundary/guardrail | Quyền tối đa hoặc hành động nào bị giới hạn? | Không cho role tạo principal quản trị |
| Session condition | Phiên phải đáp ứng điều kiện gì? | Audience, source identity hoặc thời hạn cụ thể |

Một trust policy quá rộng có thể cho phép principal không mong muốn nhận role. Một permission policy quá rộng có thể biến role thành điểm truy cập tới nhiều tài nguyên. Một resource policy sai có thể mở quyền trực tiếp và làm kết quả khác với dự kiến từ identity policy.

### 3.1. Trust relationship

Trust relationship xác định nguồn danh tính được chấp nhận. Cần xem xét:

- Principal hoặc account nào được phép.
- Issuer nào được tin cậy.
- Audience hoặc subject nào được chấp nhận.
- Namespace, service account hoặc workload nào được ràng buộc.
- Điều kiện MFA hoặc authentication context đối với user.
- Source identity hoặc session tag nào được truyền.
- Thời hạn session tối đa.
- Có cho phép role chaining hoặc delegation không.

Không nên tin toàn bộ một account, tenant hoặc issuer nếu chỉ một workload cụ thể cần role. Giới hạn trust theo principal, subject, audience và điều kiện phù hợp với nền tảng.

### 3.2. Permission policy

Permission policy xác định action, resource và condition. Một policy tốt chỉ cấp các hành động cần thiết trên đúng tài nguyên và trong đúng ngữ cảnh.

Ví dụ YAML minh họa một policy trừu tượng:

~~~yaml
role: invoice-reader
permissions:
  allow:
    - action: object.read
      resource: storage://invoice-approved/*
      conditions:
        tenant: from_verified_identity
  deny:
    - action: object.delete
      resource: "*"
    - action: iam.change_policy
      resource: "*"
session:
  max_duration_minutes: 30
owner: finance-platform
~~~

Đây là ví dụ khái niệm, không phải cú pháp policy của một cloud provider. Policy thực tế cần dùng đúng ngôn ngữ và semantics của nền tảng.

### 3.3. Allow và explicit deny

Trong nhiều hệ thống IAM, quyền cuối cùng được tính từ nhiều policy, resource policy, boundary, organization guardrail và điều kiện. Cách kết hợp allow/deny khác nhau theo nhà cung cấp và loại policy.

Không giả định một policy allow luôn có hiệu lực hoặc một deny ở bất kỳ vị trí nào cũng có cùng semantics trên mọi dịch vụ. Cần hiểu evaluation model của nền tảng, kiểm thử policy và xem xét các ngoại lệ.

## 4. Các loại role thường gặp

### 4.1. Human access role

Role cho người dùng hoặc nhóm vận hành, ví dụ đọc log, hỗ trợ khách hàng, quản trị database hoặc triển khai production.

Nên:

- Dùng federation hoặc SSO khi phù hợp.
- Yêu cầu MFA cho quyền nhạy cảm.
- Tách role đọc và role thay đổi.
- Dùng just-in-time hoặc time-bound access.
- Ghi source identity và lý do sử dụng.
- Review membership và loại bỏ quyền khi người dùng đổi vai trò hoặc rời tổ chức.

### 4.2. Workload role

Role cho ứng dụng, container, function, VM hoặc job. Workload role nên được gắn với workload identity riêng, không dùng chung một role có quyền rộng cho nhiều service.

Ví dụ, image processor chỉ cần đọc object của job và ghi kết quả thumbnail. Nó không cần quyền đọc database khách hàng hoặc thay đổi IAM.

### 4.3. Deployment role

Role cho CI/CD hoặc deployment agent. Role này có thể thay đổi tài nguyên production, vì vậy cần giới hạn theo repository, branch, workflow, environment, artifact provenance và phạm vi deploy.

Không nên cấp một role quản trị toàn account cho mọi pipeline. Tách build, publish artifact và deploy; mỗi giai đoạn chỉ có quyền cần thiết.

### 4.4. Cross-account hoặc cross-project role

Một principal từ account/project/tenant khác có thể nhận role hoặc được cấp quyền qua resource policy. Đây là trust boundary giữa các miền quản trị.

Cần xác định account nguồn, principal cụ thể, mục đích, tài nguyên đích, thời hạn và cách thu hồi. Không dùng wildcard account hoặc trust toàn bộ organization nếu không cần.

### 4.5. Service-linked và provider-managed role

Một số dịch vụ cloud tạo role hoặc principal để thực hiện tác vụ quản lý. Không xóa hoặc sửa các role này mà chưa hiểu dependency. Tuy nhiên, cần inventory, xem quyền, trust service principal và xác nhận dịch vụ nào được phép sử dụng.

## 5. Workload identity và federation

Workload identity cho phép ứng dụng nhận danh tính mà không phải nhúng secret dài hạn. Federation cho phép một identity provider phát hành token mà cloud provider xác minh để cấp session hoặc quyền.

### 5.1. Các mô hình phổ biến

- VM hoặc instance nhận role thông qua identity gắn với instance.
- Container nhận identity theo service account hoặc workload binding.
- Kubernetes workload dùng OIDC federation để đổi token service account lấy cloud credential.
- CI/CD dùng OIDC token để nhận role triển khai ngắn hạn.
- Service-to-service dùng managed identity hoặc token exchange.

### 5.2. Kiểm tra claims

Khi dùng federation, cần xác minh:

- Issuer đúng và được tin cậy.
- Audience đúng với dịch vụ nhận token.
- Subject được giới hạn tới workload, repository hoặc service account cần thiết.
- Token có thời hạn và chữ ký hợp lệ.
- Claims về namespace, branch, environment hoặc workflow không thể bị giả mạo bởi principal ngoài phạm vi.
- Token không được chấp nhận ở role khác với mục đích phát hành.

Chỉ kiểm tra issuer là chưa đủ nếu một issuer phục vụ nhiều workload. Một trust policy cần ràng buộc cả audience và subject hoặc điều kiện tương đương.

### 5.3. CI/CD federation

Pipeline thường chạy mã từ repository, branch hoặc pull request. Nếu role trust quá rộng, mã không tin cậy có thể lấy credential production.

Biện pháp:

- Giới hạn repository, branch, tag hoặc workflow identity.
- Tách pull request từ fork khỏi job có quyền production.
- Dùng protected environment và phê duyệt deployment.
- Giới hạn audience và thời gian token.
- Tách role build, publish và deploy.
- Không cho pipeline tự sửa trust policy hoặc cấp role rộng hơn.
- Audit workflow, runner và thay đổi cấu hình federation.

## 6. Least privilege và thiết kế quyền

Least privilege là nguyên tắc chỉ cấp quyền tối thiểu cần cho nhiệm vụ, trong phạm vi và thời gian cần thiết.

### 6.1. Thu hẹp action và resource

Thay vì cấp quyền quản lý toàn bộ storage, role chỉ nên có action đọc object và chỉ trên bucket/prefix cần thiết. Thay vì cấp quyền quản trị IAM, pipeline chỉ nên cập nhật tài nguyên thuộc stack mà nó triển khai.

Kiểm tra:

- Action có cần quyền ghi hoặc xóa không?
- Resource có thể được chỉ định cụ thể không?
- Có condition theo tenant, tag, region hoặc environment không?
- Có quyền list toàn bộ resource khi chỉ cần một object không?
- Có thể tách role theo nhiệm vụ không?

### 6.2. Tránh wildcard rộng

Wildcard action hoặc resource có thể mở quyền vượt nhu cầu. Một role có thể ban đầu chỉ phục vụ một service nhưng sau này được dùng lại cho service khác, làm phạm vi quyền tăng mà không ai nhận ra.

Nếu wildcard là bắt buộc, cần ghi lý do, giới hạn bằng condition hoặc guardrail, owner và thời hạn review.

### 6.3. Tách read, write và admin

Tách quyền giúp giảm tác động khi credential bị lộ:

- Read-only role cho quan sát và điều tra.
- Application role cho hoạt động nghiệp vụ.
- Deployment role cho phát hành.
- Admin role cho thay đổi cấu hình đặc quyền.
- Break-glass role cho tình huống khẩn cấp có giám sát.

Không cấp quyền admin chỉ để giải quyết một lỗi truy cập của ứng dụng. Hãy xác định action cụ thể đang thiếu và cấp đúng quyền.

### 6.4. Quyền theo tài nguyên và tag

ABAC (Attribute-Based Access Control) có thể dùng tag hoặc attribute của principal và resource để quyết định quyền. Ví dụ, workload chỉ truy cập tài nguyên có environment và owner tag phù hợp.

Tag chỉ hữu ích nếu việc tạo và sửa tag được bảo vệ. Nếu principal có thể tự gắn tag làm điều kiện cấp quyền, nó có thể tự mở rộng phạm vi truy cập. Phải xác định ai được phép sửa tag và có kiểm tra tính toàn vẹn không.

## 7. Privilege escalation và attack path

IAM role có thể tạo đường leo thang đặc quyền khi một principal có quyền thay đổi policy, tạo principal, gắn role hoặc chuyển quyền cho workload khác.

### 7.1. Các mẫu rủi ro

- Principal có thể sửa trust policy để tự nhận role mạnh hơn.
- Principal có thể gắn permission policy rộng cho role khác.
- Principal có thể tạo access key hoặc credential dài hạn cho principal đặc quyền.
- Principal có thể tạo workload rồi gắn role mạnh vào workload đó.
- Principal có thể truyền role cho dịch vụ hoặc job mà họ kiểm soát.
- Principal có thể sửa pipeline để chạy mã dưới deployment role.
- Principal có thể thay đổi resource policy để cấp quyền trực tiếp.
- Principal có thể sửa tag hoặc attribute dùng trong ABAC.
- Principal có thể tạo hoặc sửa federation provider và claims mapping.

### 7.2. Một số quyền nhạy cảm cần rà soát

Tên action cụ thể khác nhau theo cloud provider, nhưng nhóm quyền thường nhạy cảm gồm:

- Tạo, sửa hoặc xóa role.
- Sửa trust relationship hoặc federation configuration.
- Gắn, thay thế hoặc xóa permission policy.
- Tạo access key hoặc credential cho principal khác.
- Gắn role vào VM, function, container hoặc service.
- Chuyển role cho dịch vụ khác hoặc cho phép service assume role.
- Sửa organization policy, permission boundary hoặc guardrail.
- Thay đổi resource policy, key policy hoặc secret policy.
- Sửa pipeline, runner hoặc deployment workflow.

Một quyền tưởng như chỉ quản lý workload có thể trở thành đường tới quyền cao nếu principal có thể gắn role mạnh vào workload mà mình kiểm soát.

### 7.3. Phân tích attack path

~~~mermaid
flowchart LR
  low["Principal quyền thấp"] --> deploy["Có quyền sửa workload"]
  deploy --> attach["Gắn role đặc quyền"]
  attach --> session["Workload nhận credential"]
  session --> admin["Truy cập tài nguyên quản trị"]
  admin --> data["Đọc hoặc thay đổi dữ liệu quan trọng"]
~~~

Khi đánh giá một role, không chỉ xem quyền trực tiếp. Cần tìm những principal có thể thay đổi code, cấu hình, trust, tag hoặc workload để khiến role được sử dụng theo cách khác.

### 7.4. Ngăn leo thang

- Tách quyền sửa workload khỏi quyền gắn role đặc quyền.
- Giới hạn role được gắn theo allowlist.
- Dùng permission boundary hoặc organization guardrail khi nền tảng hỗ trợ.
- Chặn thay đổi trust và policy từ workload thông thường.
- Tách quản trị IAM khỏi quản trị ứng dụng.
- Bảo vệ pipeline và artifact provenance.
- Cảnh báo khi role có quyền tạo principal hoặc thay đổi policy.
- Review đường đi từ quyền thấp tới quyền cao, không chỉ policy từng role riêng lẻ.

## 8. Cross-account và cross-project trust

Cross-account access cho phép một principal từ miền quản trị này truy cập tài nguyên ở miền khác. Đây là mô hình phổ biến cho tổ chức nhiều account, vendor, shared services và workload phân tách.

### 8.1. Rủi ro trust quá rộng

Trust toàn bộ account hoặc organization có thể cho phép nhiều principal hơn dự kiến. Nếu account nguồn bị xâm phạm, role đích có thể trở thành đường di chuyển ngang.

### 8.2. Thiết kế trust có giới hạn

- Chỉ định account hoặc principal cụ thể.
- Giới hạn source identity hoặc external identifier khi phù hợp.
- Dùng audience và subject conditions cho federation.
- Giới hạn role session duration.
- Giới hạn permission ở tài nguyên đích.
- Dùng resource policy và identity policy nhất quán.
- Ghi owner ở cả account nguồn và account đích.
- Có quy trình ngừng trust khi đối tác hoặc workload không còn cần.

External ID hoặc điều kiện tương đương có thể giúp chống confused deputy trong một số mô hình dịch vụ bên thứ ba. Nó không thay thế việc xác minh principal và giới hạn quyền.

### 8.3. Confused deputy

Confused deputy xảy ra khi một dịch vụ có quyền cao bị một principal khác lợi dụng để thực hiện hành động thay cho principal đó mà không kiểm tra đúng nguồn yêu cầu hoặc mục đích. Dịch vụ có thể được tin cậy để nhận role, nhưng trust quá rộng khiến một tenant hoặc khách hàng khác lợi dụng quyền của dịch vụ.

Biện pháp:

- Ràng buộc trust với account/principal của khách hàng hoặc đối tác.
- Dùng external identifier hoặc request context được xác minh.
- Kiểm tra resource owner và tenant ở mỗi thao tác.
- Không cho dịch vụ sử dụng quyền của mình trên tài nguyên do caller tùy ý chọn.
- Ghi source identity để truy vết.

## 9. Role trong các nền tảng cloud

Các nhà cung cấp có cách gọi và mô hình khác nhau. Những ví dụ sau giúp định hướng so sánh; không nên coi cú pháp hoặc semantics là giống nhau.

### 9.1. AWS

Trong AWS IAM, role có trust policy xác định principal nào được phép assume role và permission policies xác định quyền của role. STS có thể cấp temporary security credentials. Các khái niệm liên quan gồm instance profile, service role, cross-account role, web identity federation, session policy, permissions boundary và service control policy.

Điểm cần rà soát:

- Trust principal và condition.
- Action assume role hoặc pass role.
- Policy attachment và resource ARN.
- Session duration và source identity.
- Instance profile hoặc service role binding.
- SCP, permission boundary và resource policy.

### 9.2. Microsoft Azure

Azure sử dụng Microsoft Entra identities, managed identities, service principals và Azure role-based access control (Azure RBAC). Một số khái niệm gần với role gồm role definition, role assignment, scope và managed identity.

Điểm cần rà soát:

- Principal được gán role.
- Role definition và actions/dataActions.
- Scope assignment: management group, subscription, resource group hoặc resource.
- Managed identity gắn với workload.
- Quyền tạo role assignment hoặc thay đổi role definition.
- Federation credential và trust với workload identity.

### 9.3. Google Cloud

Google Cloud sử dụng IAM principal, service account, role và policy binding. Workload có thể dùng service account, service account impersonation hoặc Workload Identity Federation.

Điểm cần rà soát:

- Principal và binding.
- Role predefined hoặc custom.
- Scope và resource hierarchy.
- Quyền actAs, impersonate hoặc tạo service account key.
- Workload Identity Federation provider và attribute condition.
- Service account gắn với workload.

### 9.4. Nguyên tắc so sánh

Khi làm việc đa cloud, lập một mô hình chung:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Principal | Ai hoặc workload nào nhận quyền? |
| Trust | Nguồn danh tính nào được tin? |
| Permission | Có thể thực hiện action nào? |
| Scope | Quyền áp dụng ở account, project, subscription hay resource nào? |
| Session | Credential có thời hạn bao lâu? |
| Delegation | Principal có thể cấp hoặc chuyển quyền cho ai? |
| Guardrail | Cơ chế nào giới hạn quyền tối đa? |
| Audit | Sự kiện nào ghi nhận việc nhận role và sử dụng quyền? |

Không sao chép policy giữa các provider chỉ bằng cách đổi tên action. Hãy ánh xạ semantics và kiểm thử kết quả thực tế ở từng nền tảng.

## 10. Credential, metadata service và role binding

Workload thường lấy credential tạm thời thông qua metadata service, agent hoặc token exchange endpoint. Đây là điểm nhạy cảm vì bất kỳ tiến trình nào truy cập được credential đều có thể sử dụng quyền của workload.

### 10.1. Instance metadata

VM hoặc instance có thể truy cập metadata endpoint để lấy thông tin cấu hình hoặc credential gắn với instance. Nếu ứng dụng có SSRF hoặc proxy không giới hạn, kẻ tấn công có thể tìm cách truy cập metadata và lấy credential.

Biện pháp:

- Dùng cơ chế metadata bảo vệ theo nền tảng, chẳng hạn yêu cầu token/session hoặc phiên bản an toàn hơn.
- Giới hạn truy cập metadata từ workload không cần.
- Chặn SSRF và truy cập link-local metadata endpoint ở egress layer.
- Không cho container không tin cậy dùng chung quyền của node.
- Dùng workload identity riêng thay vì role node có quyền rộng.
- Theo dõi truy cập metadata bất thường.

### 10.2. Container và Kubernetes

Không nên gắn role quyền rộng cho toàn node nếu mỗi pod chỉ cần quyền nhỏ. Dùng service account hoặc workload identity riêng cho từng ứng dụng, namespace và môi trường.

Rà soát:

- Pod nào được mount service account token?
- Token có audience và subject phù hợp không?
- Ai có quyền tạo pod với service account đặc quyền?
- Ai có quyền exec vào pod hoặc sửa deployment?
- Node role có thể được dùng từ container không?
- Workload có thể lấy credential từ metadata của node không?
- Namespace và admission policy có giới hạn binding không?

### 10.3. Token theft và credential exposure

Credential có thể bị lộ qua environment, file, debug endpoint, log, crash dump, image hoặc memory. Nếu role có quyền rộng, thời hạn credential càng dài thì cửa sổ lạm dụng càng lớn.

Giảm rủi ro bằng session ngắn, quyền tối thiểu, storage an toàn, không log token, rotation/thu hồi và kiểm tra hoạt động sau thời điểm nghi lộ.

## 11. Quyền quản trị và break-glass role

Role quản trị có thể thay đổi IAM, network, logging, key, data store và workload. Cần bảo vệ nghiêm ngặt hơn role nghiệp vụ.

### 11.1. Privileged role

- Chỉ cấp cho nhóm và người dùng có nhiệm vụ rõ.
- Yêu cầu MFA hoặc phishing-resistant authentication khi phù hợp.
- Dùng just-in-time access và thời hạn ngắn.
- Tách quyền đọc, thay đổi và phê duyệt.
- Ghi lý do, ticket hoặc incident ID khi nhận role.
- Cảnh báo việc sử dụng ngoài giờ hoặc ngoài baseline.
- Review định kỳ membership và quyền.

### 11.2. Break-glass access

Break-glass role là cơ chế truy cập khẩn cấp khi hệ thống xác thực hoặc vận hành thông thường không khả dụng. Cần:

- Xác định tình huống được phép sử dụng.
- Bảo vệ credential và kênh truy cập.
- Yêu cầu phê duyệt hoặc cơ chế dual control khi có thể.
- Ghi audit độc lập và cảnh báo ngay khi được dùng.
- Hạn chế thời gian và quyền.
- Kiểm tra credential, quy trình và khả năng phục hồi định kỳ.
- Rà soát sau mỗi lần sử dụng.

Không để break-glass trở thành tài khoản quản trị thường dùng hoặc ngoại lệ không được giám sát.

## 12. Role inventory và access review

Một tổ chức không thể quản lý least privilege nếu không biết role nào tồn tại, ai có thể nhận role và role có thể truy cập tài nguyên gì.

### 12.1. Trường inventory

| Trường | Mục đích |
|---|---|
| Role ID / name | Định danh role |
| Provider/account/project | Nền tảng và miền quản trị |
| Role type | Human, workload, deployment, cross-account hoặc managed |
| Owner | Nhóm chịu trách nhiệm |
| Business purpose | Lý do tồn tại |
| Trusted principals | Principal hoặc nguồn federation được phép |
| Trust conditions | Issuer, subject, audience, MFA, source identity |
| Permission policies | Action, resource và condition |
| Resource scope | Account, project, subscription hoặc resource |
| Sensitive actions | IAM, key, network, data hoặc deployment actions |
| Session duration | Thời hạn tối đa |
| Credential source | STS, managed identity, federation hoặc khác |
| Delegation path | Principal nào có thể gắn/chuyển role |
| Guardrails | Boundary, organization policy và deny rules |
| Last used | Lần sử dụng gần nhất |
| Last reviewed | Ngày rà soát |
| Evidence | Policy export, audit log và test result |

Không lưu access token, secret hoặc private key trong inventory. Lưu metadata và tham chiếu an toàn tới hệ thống quản lý credential.

### 12.2. Access review

Review cần hỏi:

- Role còn phục vụ nghiệp vụ không?
- Owner còn đúng không?
- Principal nào thực sự sử dụng role?
- Trust policy có rộng hơn nhu cầu không?
- Có quyền chưa dùng hoặc không cần thiết không?
- Có quyền có thể dẫn tới privilege escalation không?
- Có role trùng hoặc role không owner không?
- Session duration có phù hợp không?
- Có resource policy hoặc policy attachment ngoài dự kiến không?
- Có cần thu hồi hoặc tách role không?

Không nên xóa quyền chỉ dựa trên một khoảng thời gian không sử dụng nếu có tác vụ định kỳ hoặc khẩn cấp. Xác minh với owner và lịch vận hành trước khi thay đổi.

## 13. Logging và phát hiện bất thường

IAM audit log giúp xác định ai đã nhận role, thay đổi policy hoặc sử dụng quyền để truy cập tài nguyên.

### 13.1. Sự kiện cần theo dõi

- Assume role, token exchange hoặc impersonation.
- Role creation, deletion và trust policy change.
- Permission policy attach/detach hoặc edit.
- Role assignment, service account binding và delegation.
- Access key hoặc service account key creation.
- Thay đổi permission boundary hoặc organization guardrail.
- Resource policy và key policy changes.
- Sử dụng role đặc quyền.
- Truy cập metadata service hoặc token endpoint bất thường.
- Thay đổi pipeline hoặc federation provider.

### 13.2. Context cần ghi

- Principal nguồn và role đích.
- Account/project/subscription và resource.
- Source identity, session name và audience.
- Thời điểm, địa chỉ nguồn và user agent nếu có.
- Action được gọi và kết quả allow/deny.
- Policy hoặc cấu hình thay đổi.
- Correlation ID, deployment revision hoặc ticket.

Log cần được bảo vệ khỏi sửa/xóa trái phép, tập trung ở nơi có quyền truy cập hạn chế và có retention phù hợp. Tránh ghi credential thô hoặc token.

### 13.3. Tín hiệu cảnh báo

- Role mới có quyền quản trị hoặc wildcard rộng.
- Trust policy thay đổi để thêm principal hoặc issuer mới.
- Một workload nhận role chưa từng sử dụng.
- Một role được assume từ account, region hoặc network bất thường.
- Tạo key dài hạn cho service account.
- Role được dùng để thay đổi IAM hoặc logging.
- Principal có quyền gắn role vào workload đặc quyền.
- Session duration tăng bất thường.
- Một role truy cập tài nguyên ngoài phạm vi nghiệp vụ.

Kết hợp audit event với cloud asset inventory, deployment history, network flow và workload identity để xác định attack path.

## 14. Quy trình thiết kế và triển khai IAM role

### Bước 1: Xác định nhiệm vụ

Ghi rõ role phục vụ ai, workload nào, hành động nào và tài nguyên nào. Tránh tạo role chỉ vì cần làm cho một request lỗi chạy được.

### Bước 2: Chọn principal và identity source

Chọn user federation, managed identity, service account hoặc workload identity phù hợp. Tránh secret dài hạn nếu có cơ chế credential tạm thời.

### Bước 3: Thiết kế trust policy

Giới hạn principal, issuer, audience, subject và điều kiện session. Xác định delegation và role chaining có cần thiết không.

### Bước 4: Thiết kế permission policy

Liệt kê action, resource và condition. Bắt đầu từ quyền tối thiểu; thêm quyền theo bằng chứng nhu cầu. Xác định quyền nhạy cảm và đường leo thang.

### Bước 5: Áp dụng guardrail

Dùng organization policy, permission boundary, resource policy hoặc deny rule phù hợp để giới hạn quyền tối đa và ngăn thay đổi nguy hiểm.

### Bước 6: Kiểm thử

Kiểm tra principal được phép và không được phép nhận role; kiểm tra action được phép và bị từ chối; kiểm tra delegation, cross-account, session expiry và resource scope.

### Bước 7: Triển khai và giám sát

Triển khai theo môi trường, bật audit, cảnh báo policy change và theo dõi quyền thực tế được sử dụng.

### Bước 8: Review và decommission

Rà soát role định kỳ, loại bỏ principal không còn cần, thu hồi trust và credential, xóa role khi không còn dependency.

## 15. Kiểm thử IAM role có kiểm soát

Chỉ kiểm thử account, project, subscription, role và tài nguyên được tổ chức phê duyệt. Ưu tiên policy simulator, test account và principal thử nghiệm. Không thử leo thang đặc quyền trên production ngoài phạm vi cho phép.

### 15.1. Ma trận kiểm thử

| Hạng mục | Tình huống | Kết quả mong đợi |
|---|---|---|
| Trust allow | Principal được phép yêu cầu role | Nhận session đúng policy |
| Trust deny | Principal ngoài phạm vi yêu cầu role | Bị từ chối |
| Audience | Token có audience sai | Không nhận role |
| Subject | Workload hoặc repository không đúng | Không nhận role |
| Permission allow | Role thực hiện action cần thiết trên resource đúng | Được phép |
| Permission deny | Role thực hiện action ngoài nhiệm vụ | Bị từ chối |
| Resource scope | Role truy cập resource ngoài phạm vi | Bị từ chối |
| Session expiry | Dùng credential sau khi hết hạn | Không được chấp nhận |
| Delegation | Principal cố gắn role đặc quyền | Bị chặn nếu không có quyền |
| Policy change | Workload cố sửa trust/permission policy | Bị từ chối và ghi audit |
| Cross-account | Principal từ account không được phép | Không assume hoặc truy cập |
| ABAC tag | Principal tự sửa tag để mở quyền | Không thể vượt policy |
| Metadata | Workload không được phép truy cập credential node | Bị chặn |
| Key creation | Tạo credential dài hạn ngoài policy | Bị chặn hoặc cảnh báo |
| Audit | Assume role và policy change | Có event truy vết đầy đủ |

### 15.2. Kiểm thử attack path

Lập sơ đồ từ principal có quyền thấp tới tài nguyên nhạy cảm. Xác định từng bước cần thiết: sửa workload, gắn role, thay trust, lấy credential, gọi action hoặc thay resource policy. Kiểm tra mỗi cạnh có thể bị chặn bởi policy, separation of duties hoặc guardrail nào.

### 15.3. Kiểm thử sau thay đổi

Sau khi sửa trust hoặc permission policy, chạy lại test cả allow và deny. Một policy change có thể vô tình cấp quyền mới hoặc chặn tác vụ hợp lệ. Lưu policy version, kết quả test và người phê duyệt.

## 16. Ứng phó khi IAM role bị lạm dụng

Khi phát hiện role bị assume hoặc sử dụng trái phép:

1. Xác định principal nguồn, role đích, session và thời điểm.
2. Xác định credential source và workload đang sử dụng role.
3. Thu hồi hoặc vô hiệu trust/credential theo cơ chế của nền tảng.
4. Chặn principal hoặc workload bị xâm phạm nếu cần.
5. Kiểm tra các action đã thực hiện và tài nguyên bị truy cập.
6. Tìm thay đổi IAM, resource policy, key, network, logging và pipeline.
7. Xác định role khác có thể được nhận qua delegation hoặc trust chain.
8. Bảo toàn audit log và policy snapshot.
9. Thu hồi key hoặc secret có dấu hiệu bị lộ.
10. Khôi phục policy từ phiên bản đã xác minh và kiểm thử lại.
11. Rà soát dữ liệu bị đọc, thay đổi hoặc xóa.
12. Cập nhật inventory, attack path và biện pháp phòng ngừa.

Không chỉ xóa role bị nghi ngờ mà bỏ qua workload hoặc principal có thể tạo lại role, sửa trust hoặc lấy credential mới.

## 17. Những sai lầm thường gặp

- **Trust toàn bộ account hoặc tenant:** principal không cần thiết có thể nhận role.
- **Nhầm trust với permission:** role có thể được nhận hợp lệ nhưng quyền bên trong quá rộng, hoặc ngược lại.
- **Dùng wildcard action/resource:** mở phạm vi quyền lớn hơn nhiệm vụ.
- **Dùng một role cho nhiều workload:** một credential bị lộ ảnh hưởng nhiều hệ thống.
- **Cấp role quản trị cho pipeline:** mã build hoặc workflow có thể thay đổi toàn bộ môi trường.
- **Cho phép sửa role policy từ workload:** tạo đường leo thang đặc quyền.
- **Không kiểm soát pass/attach/impersonate:** principal có thể gắn role mạnh vào workload do mình kiểm soát.
- **Dùng credential dài hạn:** tăng thời gian lạm dụng khi secret bị lộ.
- **Bỏ qua resource policy:** quyền có thể được cấp trực tiếp ngoài identity policy.
- **Không kiểm tra federation claims:** token từ issuer hợp lệ nhưng subject hoặc audience không phù hợp.
- **Coi tag là dữ liệu đáng tin:** principal có thể sửa attribute dùng trong ABAC.
- **Không audit assume role:** khó xác định ai sử dụng quyền và từ đâu.
- **Không decommission trust:** đối tác hoặc workload đã ngừng vẫn có thể nhận role.

## 18. Checklist thiết kế và vận hành

Trước khi đưa role vào production, hãy kiểm tra:

- [ ] Role có mục đích nghiệp vụ và owner rõ ràng.
- [ ] Principal được xác định cụ thể.
- [ ] Trust policy giới hạn account, issuer, subject, audience và điều kiện cần thiết.
- [ ] Permission policy giới hạn action, resource và condition.
- [ ] Wildcard có lý do, giới hạn và thời hạn review.
- [ ] Role được tách theo workload và nhiệm vụ.
- [ ] Ưu tiên workload identity hoặc credential tạm thời.
- [ ] Session duration phù hợp với mức nhạy cảm.
- [ ] MFA hoặc xác thực tăng cường được áp dụng cho role người dùng nhạy cảm.
- [ ] Quyền tạo/sửa role, trust, policy và credential được giới hạn.
- [ ] Có guardrail ngăn privilege escalation.
- [ ] Cross-account trust có owner ở cả hai phía.
- [ ] Metadata service và token endpoint được bảo vệ.
- [ ] CI/CD role giới hạn repository, branch, workflow và environment.
- [ ] Resource policy và policy evaluation được kiểm tra cùng nhau.
- [ ] Audit log ghi assume role, policy change và sensitive actions.
- [ ] Có access review và quy trình decommission.
- [ ] Có kiểm thử allow/deny và attack path trong môi trường được phép.
- [ ] Có quy trình ứng phó khi credential hoặc role bị lạm dụng.

## 19. Ví dụ thực hành: role cho dịch vụ xử lý hóa đơn

Giả sử nền tảng cloud có dịch vụ nhận hóa đơn, xử lý PDF và lưu kết quả vào object storage. Parser worker chỉ cần đọc một tệp đầu vào và ghi một tệp kết quả.

### 19.1. Phân tách role

| Role | Principal | Quyền cần thiết |
|---|---|---|
| invoice-ingest | API ingestion service | Ghi object vào quarantine theo tenant |
| invoice-parser | Parser worker | Đọc object của job và ghi output vào vùng tạm |
| invoice-approval | Approval service | Đọc kết quả và chuyển trạng thái approved |
| invoice-download | Download service | Đọc object approved sau khi kiểm tra quyền user |
| invoice-deploy | CI/CD workload | Triển khai service trong môi trường được phê duyệt |

### 19.2. Trust và permission

- Mỗi role chỉ tin workload identity tương ứng.
- Parser worker không nhận role của node hoặc quyền đọc toàn bộ bucket.
- Role parser không được sửa IAM, secret, network hoặc policy.
- Ingestion chỉ ghi quarantine; không thể tự approve tài liệu.
- Approval service không có quyền deploy production.
- Deployment role chỉ tin workflow/repository/environment được phê duyệt.
- Session credential có thời hạn phù hợp và không được ghi vào log.

### 19.3. Kiểm thử

- Workload khác không thể assume invoice-parser role.
- Parser worker không đọc được object của tenant khác.
- Parser không thể xóa bản gốc hoặc chuyển tài liệu sang approved.
- Ingestion service không thể đọc dữ liệu đã approved nếu không cần.
- Pipeline từ pull request không tin cậy không thể nhận invoice-deploy role.
- Parser không thể thay trust policy hoặc tạo access key.
- Audit log thể hiện principal nguồn, role, session và action.

Ví dụ cho thấy role nên phản ánh nhiệm vụ cụ thể và trust boundary của từng workload. Việc tách role giúp giới hạn tác động nếu một thành phần bị xâm phạm.

## 20. Tự kiểm tra

1. Trust policy khác permission policy ở điểm nào?
2. Vì sao role credential tạm thời vẫn cần được bảo vệ?
3. Những claims nào cần được ràng buộc khi dùng workload identity federation?
4. Quyền gắn role vào workload có thể tạo attack path như thế nào?
5. Confused deputy xuất hiện trong mô hình cross-account ra sao?
6. Vì sao cần phân tích resource policy cùng identity policy?
7. Những quyền nào có thể dẫn tới privilege escalation?
8. Làm thế nào để xác minh một role chỉ có quyền tối thiểu cần thiết?

IAM role là điểm kết nối giữa danh tính, quyền và tài nguyên cloud. Một thiết kế an toàn xác định rõ principal được phép nhận role, giới hạn permission theo action và resource, dùng credential tạm thời, bảo vệ federation và metadata, ngăn delegation nguy hiểm, đồng thời theo dõi việc sử dụng và thay đổi policy. Inventory, access review và kiểm thử attack path giúp phát hiện role thừa quyền hoặc trust relationship đã lỗi thời trước khi chúng trở thành đường xâm nhập vào cloud environment.
