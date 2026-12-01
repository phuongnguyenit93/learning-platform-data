# Phân biệt quyền của người yêu cầu với danh tính hệ thống thực thi

Trong Internal Developer Platform (IDP), lập trình viên có thể yêu cầu tạo repository, cấp database, triển khai dịch vụ, mở kết nối mạng hoặc thay đổi cấu hình hạ tầng. Những yêu cầu này thường được thực hiện bất đồng bộ bởi workflow engine, provisioning service hoặc automation worker. Người gửi yêu cầu là một con người; thành phần gọi cloud API, Kubernetes API hay secrets manager lại là một workload có danh tính máy riêng.

Hai danh tính này có vai trò khác nhau. Quyền của người yêu cầu quyết định họ có được phép yêu cầu hành động đó trong bối cảnh cụ thể hay không. Danh tính hệ thống thực thi xác định workflow nào đang gọi hệ thống đích và nó có quyền kỹ thuật nào để thực hiện thao tác. Nếu gộp hai khái niệm, nền tảng có thể vô tình cho phép người dùng mượn quyền quản trị của automation để vượt qua giới hạn của chính họ, hoặc không thể truy vết ai đã khởi tạo một thay đổi.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, thiết kế đúng cần xác minh quyền của requester, thực thi bằng workload identity có phạm vi hẹp và giữ liên kết giữa yêu cầu, quyết định, người phê duyệt và hành động thực tế. Bài học này phân tích ranh giới đó, các mô hình delegated execution, rủi ro confused deputy, cách xử lý workflow bất đồng bộ và cách ghi audit để phân biệt người khởi tạo với hệ thống thực hiện.

## 1. Hai câu hỏi quyền khác nhau

Một workflow cần trả lời ít nhất hai câu hỏi:

1. **Người yêu cầu có được phép yêu cầu hành động này không?** Đây là kiểm tra authorization của requester đối với dịch vụ, tài nguyên, môi trường và loại thao tác.
2. **Hệ thống thực thi có được phép gọi API đích để thực hiện hành động đó không?** Đây là kiểm tra quyền của execution identity tại hệ thống đích.

Ví dụ, một developer thuộc `team-finance` có thể được phép yêu cầu tạo database development trong project của nhóm theo golden path. Developer đó không nhất thiết có quyền trực tiếp gọi cloud API để tạo database. IDP xác minh quyền yêu cầu, sau đó provisioning worker dùng workload identity có quyền tạo database nhưng chỉ trong project, region, loại tài nguyên và quota được phép.

Đây là mô hình tự phục vụ hợp lệ nếu IDP kiểm soát chặt việc ủy quyền và giới hạn phạm vi. Việc worker có quyền kỹ thuật không có nghĩa mọi người dùng đều được phép yêu cầu mọi thao tác mà worker có thể thực hiện.

| Khía cạnh | Quyền của requester | Quyền của execution identity |
|---|---|---|
| Đại diện cho ai? | Người dùng hoặc workload khởi tạo yêu cầu | Workflow, worker hoặc service gọi hệ thống đích |
| Câu hỏi chính | Chủ thể này có được phép yêu cầu hành động trong ngữ cảnh này không? | Thành phần này có được phép thực hiện API/action trên resource đích không? |
| Nguồn quyền | Nhóm, vai trò, ownership, policy IDP, approval | IAM role, service account, workload identity, token scope |
| Phạm vi | Ai được yêu cầu loại thao tác nào trên service/environment nào | Worker được gọi API nào trên account/project/resource nào |
| Vòng đời | Thay đổi theo membership, vai trò, trạng thái yêu cầu và approval | Thay đổi theo workload, phiên chạy, role binding và credential TTL |
| Bằng chứng | Requester, lý do, policy decision, approver | Executor identity, API action, resource và kết quả |

Hai kiểm tra này bổ sung cho nhau. Chỉ kiểm tra requester mà không giới hạn executor có thể khiến workflow thất bại hoặc tạo quyền quá rộng. Chỉ kiểm tra executor mà không kiểm tra requester có thể biến automation thành đường vòng để người dùng thực hiện hành động họ không được phép yêu cầu.

## 2. Các vai trò trong một hành động được ủy quyền

Trong một workflow có thể có nhiều chủ thể. Không nên gom tất cả vào một trường `user` hoặc `actor` chung.

- **Requester / initiator:** người hoặc workload khởi tạo yêu cầu.
- **Resource owner:** nhóm hoặc cá nhân chịu trách nhiệm về tài nguyên bị tác động.
- **Approver:** người có thẩm quyền chấp thuận yêu cầu nếu policy yêu cầu.
- **Policy decision point:** thành phần đánh giá quyền và policy.
- **Workflow orchestrator:** thành phần điều phối các bước bất đồng bộ.
- **Execution identity:** danh tính máy mà worker sử dụng khi gọi hệ thống đích.
- **Target system:** cloud provider, Kubernetes, database, registry hoặc dịch vụ nhận thao tác.

Một người có thể đồng thời là requester và resource owner trong một số thao tác. Tuy nhiên, với thay đổi rủi ro cao, policy có thể yêu cầu approver độc lập. Execution identity vẫn là danh tính máy, kể cả khi workflow đang thực hiện hành động thay mặt một requester cụ thể.

### 2.1. Ví dụ một yêu cầu provisioning

Developer `alice` yêu cầu tạo database staging cho `invoice-api`.

1. IDP xác thực Alice qua SSO.
2. Authorization service kiểm tra Alice có thuộc `team-finance` và có quyền yêu cầu database staging cho `svc-invoice-api` hay không.
3. Policy engine kiểm tra region, loại database, quota, dữ liệu và cấu hình chuẩn.
4. Nếu cần, resource owner hoặc cost owner phê duyệt.
5. Workflow engine tạo job và giao cho provisioning worker.
6. Worker lấy credential ngắn hạn của execution identity được cấp quyền tạo database trong project được chỉ định.
7. Cloud provider ghi nhận worker identity là caller kỹ thuật.
8. IDP lưu liên kết giữa Alice, request ID, policy decision, approval và worker execution.

Cloud provider có thể chỉ thấy worker identity trong audit API. Vì vậy, IDP cần giữ bằng chứng riêng để trả lời ai đã yêu cầu và theo quyết định nào worker thực hiện hành động đó.

## 3. Vì sao không thể chỉ dựa vào quyền của hệ thống thực thi?

Automation thường cần quyền rộng hơn một developer để thực hiện provisioning. Nếu worker có thể tạo database, xóa namespace và thay đổi IAM, mọi API mà worker cung cấp đều có nguy cơ trở thành đường vòng để người dùng thực hiện các hành động đó.

Ví dụ, một developer không có quyền tạo database production. Nếu API IDP chỉ kiểm tra rằng provisioning worker có quyền tạo database, developer có thể gửi request chỉ định environment là production và workflow vẫn chạy thành công. Hệ thống đích thấy một service account hợp lệ và không biết yêu cầu ban đầu có được phép hay không.

Đây là dạng rủi ro *confused deputy*: một thành phần có đặc quyền bị lợi dụng để thực hiện hành động thay cho caller không có đủ quyền. Worker không nhất thiết bị chiếm quyền; nó có thể tự nguyện dùng quyền của mình vì tin dữ liệu đầu vào mà caller cung cấp.

Để ngăn rủi ro này, IDP phải:

- Xác thực requester và kiểm tra quyền trước khi tạo job.
- Lấy service owner, environment và resource scope từ nguồn có thẩm quyền.
- Không tin các thuộc tính nhạy cảm chỉ vì chúng xuất hiện trong request body.
- Giới hạn execution identity theo loại workflow và phạm vi tài nguyên.
- Kiểm tra policy ở server-side trước khi gọi hệ thống đích.
- Ràng buộc job với request đã được chấp thuận, không cho sửa nội dung sau approval mà vẫn dùng quyết định cũ.
- Ghi audit cả requester lẫn execution identity.

## 4. Quyền yêu cầu không đồng nghĩa quyền thao tác trực tiếp

Một đặc điểm quan trọng của IDP là người dùng có thể được phép yêu cầu một kết quả mà không được cấp quyền quản trị trực tiếp trên hạ tầng.

Ví dụ:

- Developer được phép yêu cầu tạo namespace development, nhưng không có quyền tạo namespace tùy ý trong cluster.
- Tech lead được phép yêu cầu tăng quota staging trong giới hạn, nhưng không có quyền sửa billing account.
- Pipeline được phép yêu cầu publish image vào repository của dịch vụ, nhưng không có quyền quản trị toàn registry.
- On-call được phép yêu cầu truy cập database production theo JIT, nhưng không có quyền giữ database admin role vĩnh viễn.

Đây là sự phân tách có chủ đích. IDP cung cấp một tập hành động tự phục vụ đã được giới hạn và kiểm soát. Quyền requester là quyền sử dụng giao diện/API của nền tảng; execution identity là quyền kỹ thuật cần thiết để hoàn thành workflow.

Không nên diễn giải quyền yêu cầu thành quyền sử dụng mọi API của hệ thống đích. Tương tự, không nên yêu cầu mọi developer phải có cloud IAM role trực tiếp chỉ để sử dụng một golden path an toàn.

## 5. Mô hình thực thi: service identity và delegated identity

Có hai mô hình chính, có thể kết hợp tùy loại thao tác.

```mermaid
flowchart TD
    A[Requester gửi yêu cầu] --> B[Xác thực và kiểm tra quyền requester]
    B -->|Không được phép| C[Từ chối và ghi audit]
    B -->|Được phép| D[Đánh giá policy và approval]
    D -->|Không đạt| C
    D -->|Đạt| E[Chọn execution identity theo workflow]
    E --> F[Kiểm tra scope của executor]
    F -->|Không đủ quyền| G[Dừng và xử lý cấu hình quyền]
    F -->|Đủ quyền| H[Gọi hệ thống đích]
    H --> I[Ghi kết quả và liên kết requester với executor]
```

Sơ đồ thể hiện hai lớp authorization độc lập: requester được phép yêu cầu và executor được phép thực hiện. Cả hai phải đạt trước khi side effect được tạo.

### 5.1. Platform-mediated execution

Trong mô hình này, requester gửi yêu cầu tới IDP. Sau khi xác minh quyền và policy, platform service thực hiện hành động bằng workload identity của chính nó.

Ví dụ, provisioning worker dùng role `idp-db-provisioner` để tạo database theo cấu hình được phê duyệt. Developer không nhận cloud credential và không gọi trực tiếp API tạo database.

Ưu điểm:

- Credential và quyền kỹ thuật được quản lý tập trung.
- Người dùng không cần có quyền trực tiếp trên hệ thống đích.
- Workflow có thể áp dụng policy, quota, naming convention và guardrail thống nhất.
- Dễ chuẩn hóa audit và quy trình rollback/compensation.

Điều kiện quan trọng là worker chỉ thực hiện hành động mà requester được phép yêu cầu. Execution identity cần được chia theo loại workflow, môi trường hoặc resource scope để hạn chế blast radius.

### 5.2. Delegated execution / on-behalf-of

Trong mô hình delegated execution, hệ thống nhận được một bằng chứng ủy quyền cho phép thực hiện hành động dưới ngữ cảnh của requester hoặc một subject được ủy quyền. Credential có thể là token exchange, delegated token hoặc cơ chế impersonation có kiểm soát.

Ví dụ, một API gateway xác thực người dùng và đổi token lấy token dành cho service đích với scope giới hạn. Service đích có thể đánh giá quyền của subject thay vì chỉ nhìn thấy một service account chung.

Ưu điểm:

- Hệ thống đích có thể áp dụng authorization theo người dùng.
- Bằng chứng truy cập có thể giữ được subject ban đầu.
- Phù hợp khi API đích hỗ trợ delegation và cần quyết định quyền theo từng user.

Hạn chế:

- Token delegation cần được giới hạn audience, scope, resource và thời hạn.
- Chuỗi trust phức tạp hơn và phụ thuộc khả năng của hệ thống đích.
- Không phải mọi API hoặc provider đều hỗ trợ delegated token.
- Cần tránh chuyển tiếp token người dùng nguyên bản qua nhiều dịch vụ mà không kiểm soát.

### 5.3. Chọn mô hình phù hợp

| Tình huống | Mô hình thường phù hợp | Lý do |
|---|---|---|
| Tạo tài nguyên theo golden path đã chuẩn hóa | Platform-mediated execution | Worker thực hiện bằng role giới hạn; IDP kiểm soát requester và policy |
| API đích cần authorization chi tiết theo user | Delegated execution nếu backend hỗ trợ | Hệ thống đích đánh giá subject và scope được ủy quyền |
| CI job publish artifact | Workload identity của pipeline | Danh tính gắn với repository/workflow, credential ngắn hạn |
| Truy cập database tạm của developer | JIT delegated session hoặc broker | Có thể gắn session với người dùng và thu hồi theo TTL |
| Tạo network rule dùng chung | Platform-mediated execution có approval | Worker thực thi thay đổi sau khi policy/owner phê duyệt |

Không có mô hình nào phù hợp cho mọi hành động. Cần xem hệ thống đích hỗ trợ gì, yêu cầu audit ra sao và quyền có thể được giới hạn đến mức nào.

## 6. Thiết kế execution identity có phạm vi hẹp

Execution identity không nên là một tài khoản quản trị chung cho toàn IDP. Nên tách danh tính theo loại công việc và phạm vi ảnh hưởng.

Ví dụ các identity:

| Execution identity | Công việc | Phạm vi nên giới hạn |
|---|---|---|
| `idp-repo-provisioner` | Tạo repository từ template | Tổ chức hoặc namespace được giao; không có quyền quản trị billing |
| `idp-db-provisioner-staging` | Tạo database staging | Project, region và loại database staging được phép |
| `idp-deployer-staging` | Triển khai staging | Cluster/namespace staging và workload được chỉ định |
| `idp-network-operator` | Tạo network rule theo request | Network zone, source/destination và action được policy cho phép |
| `idp-catalog-sync` | Cập nhật metadata catalog | Chỉ resource metadata; không có quyền xóa hạ tầng |
| `idp-artifact-publisher` | Publish artifact | Repository cụ thể; không có quyền pull mọi private repository hoặc admin |

### 6.1. Least privilege cho worker

Role của worker chỉ nên chứa API action cần thiết. Nếu workflow chỉ tạo database, không cấp quyền xóa project hoặc quản trị IAM. Nếu một bước cần quyền cao hơn, tách thành worker hoặc role chuyên biệt và chỉ kích hoạt khi policy cho phép.

### 6.2. Tách theo môi trường

Staging và production nên dùng execution identity riêng. Điều này giúp giới hạn lỗi cấu hình và tránh việc worker staging có thể thay đổi tài nguyên production.

### 6.3. Credential ngắn hạn

Ưu tiên workload identity, OIDC federation hoặc credential broker để worker nhận token ngắn hạn. Tránh lưu access key dài hạn trong file cấu hình hoặc biến môi trường dùng chung. Credential cần có audience, scope và thời hạn phù hợp.

### 6.4. Không tin tên role do client gửi

Client không được tự chọn execution role bằng cách gửi `role=admin` hoặc tên service account trong request. Server quyết định identity/role dựa trên loại workflow, environment, policy và cấu hình đã được quản lý.

## 7. Kiểm tra quyền của requester

Authorization của requester cần đánh giá chủ thể, hành động, tài nguyên và ngữ cảnh. Một kiểm tra đơn giản kiểu “user thuộc team” thường chưa đủ.

Các thuộc tính có thể cần xem xét:

- `subject_id`: danh tính ổn định của người dùng hoặc workload.
- `team_id`: nhóm mà subject thuộc về tại thời điểm yêu cầu.
- `service_id`: dịch vụ mà yêu cầu tác động.
- `environment`: development, staging hay production.
- `resource_id`: tài nguyên đích hoặc phạm vi resource.
- `action`: create, update, delete, deploy, read hoặc grant.
- `request_context`: lý do, incident ID, change ID hoặc workflow type.
- `resource_owner`: owner lấy từ catalog hoặc inventory.
- `approval_state`: trạng thái phê duyệt nếu policy yêu cầu.
- `time_context`: thời điểm, change window và thời hạn.

### 7.1. Kiểm tra quyền ở server-side

Ẩn nút trên portal không phải là authorization. API phải xác minh quyền mỗi khi nhận request. Client có thể bị sửa đổi hoặc gọi trực tiếp endpoint.

### 7.2. Lấy metadata từ nguồn có thẩm quyền

Không tin `team_id`, `owner`, `environment` hoặc `resource_id` chỉ vì client gửi lên. Xác minh membership từ identity provider, owner từ service catalog và trạng thái resource từ hệ thống quản lý tương ứng.

### 7.3. Quyền yêu cầu và quyền phê duyệt

Người có quyền gửi request không nhất thiết có quyền tự phê duyệt. Với thay đổi rủi ro cao, cần separation of duties và approver có thẩm quyền với loại tài nguyên/môi trường đó.

### 7.4. Policy theo thuộc tính

ABAC có thể diễn tả quy tắc như: thành viên team sở hữu service được yêu cầu tạo database staging trong quota; nhưng chỉ owner môi trường hoặc approver được chỉ định mới có thể chấp thuận thay đổi production. Các thuộc tính phải đến từ nguồn tin cậy.

## 8. Ranh giới tin cậy trong workflow bất đồng bộ

Khi request được tiếp nhận, workflow có thể chạy sau vài giây hoặc vài phút. Trong khoảng chờ, membership, quyền, owner, trạng thái resource hoặc policy có thể thay đổi.

Đây là rủi ro time-of-check to time-of-use (TOCTOU): điều kiện được kiểm tra tại thời điểm gửi request có thể không còn đúng tại thời điểm thực thi.

Một workflow an toàn cần:

1. Xác minh requester và policy khi tiếp nhận.
2. Ghi request ID, subject, action, resource, environment và quyết định.
3. Đóng băng nội dung quan trọng đã được phê duyệt.
4. Xếp job vào queue với execution context có thể kiểm chứng.
5. Trước side effect quan trọng, kiểm tra lại quyền hoặc điều kiện có thể thay đổi.
6. Xác nhận approval vẫn có hiệu lực và gắn với đúng request version.
7. Lấy execution credential đúng loại workflow và scope.
8. Gọi hệ thống đích và lưu kết quả.

### 8.1. Snapshot quyết định và revalidation

Không phải mọi policy đều cần đánh giá lại toàn bộ ở mọi bước. Có thể lưu snapshot của quyết định ban đầu cùng policy version, subject, resource và thời hạn. Với hành động rủi ro cao hoặc có độ trễ dài, revalidate membership, ownership, approval, resource state và policy trước khi thực thi.

Nếu requester bị thu hồi quyền trong lúc job đang chờ, tổ chức cần quy định rõ: hủy job, yêu cầu owner xác nhận hoặc tiếp tục nếu đây là một giao dịch đã được chấp thuận và không phụ thuộc membership hiện tại. Không nên để hành vi này xảy ra ngẫu nhiên theo cách worker lấy credential.

### 8.2. Nội dung yêu cầu không được thay đổi sau approval

Approval cần gắn với request version hoặc hash của các thuộc tính quan trọng. Nếu environment, resource, action hoặc scope thay đổi sau khi được duyệt, cần đánh giá lại. Không được dùng approval cho một request khác chỉ vì request ID giống nhau.

### 8.3. Credential của requester không nên được lưu lâu trong queue

Không nên lưu access token dài hạn của người dùng trong message queue để worker sử dụng sau. Lưu subject ID, request context và bằng chứng ủy quyền cần thiết; khi thực thi, dùng delegation token ngắn hạn hoặc execution identity theo mô hình đã chọn. Nếu cần token delegation, phải bảo vệ token như secret và giới hạn thời gian lưu.

## 9. Ngăn confused deputy và privilege escalation

Confused deputy xảy ra khi một service có quyền mạnh thực hiện hành động theo chỉ dẫn của caller mà không kiểm tra caller có quyền yêu cầu hay không. Privilege escalation xảy ra khi caller lợi dụng đường thực thi để có tác động vượt quyền ban đầu.

Các biện pháp phòng ngừa:

- Không cho client chọn tùy ý service account, cloud role hoặc project đích.
- Xác minh owner và resource scope từ catalog/inventory.
- Áp dụng policy theo subject, action, resource và environment.
- Giới hạn worker identity theo workflow và môi trường.
- Kiểm tra quota, naming convention, region và loại tài nguyên ở server.
- Không chuyển tiếp token hoặc header do client cung cấp tới hệ thống đích một cách mù quáng.
- Dùng audience và scope riêng cho token exchange.
- Ràng buộc approval với request version.
- Kiểm tra lại trạng thái trước khi thực hiện side effect.
- Ghi audit để liên kết requester với executor.

### 9.1. Không tin header giả mạo

Một số hệ thống dùng header như `X-User`, `X-Forwarded-User` hoặc `X-Actor` để truyền danh tính. Chỉ tin các header được gateway hoặc proxy đáng tin cậy thiết lập sau khi xác thực; loại bỏ header cùng tên do client tự gửi. Nếu backend nhận request trực tiếp từ mạng không tin cậy, cần xác thực token hoặc cơ chế ký phù hợp.

### 9.2. Không để workflow nhận resource tùy ý

Nếu API cho phép client gửi `project_id` hoặc `cluster_name`, server phải kiểm tra resource đó thuộc phạm vi requester và workflow. Worker không nên có quyền thực thi trên mọi project chỉ vì request có thể chứa tên project bất kỳ.

### 9.3. Tách quyền tạo và quyền xóa

Một worker provisioning có thể cần quyền create/update nhưng không cần quyền destroy. Nếu destroy là một workflow riêng, dùng execution identity và approval policy riêng để giới hạn rủi ro.

## 10. Ví dụ: tạo database bằng platform-mediated execution

Giả sử developer `alice` yêu cầu database development cho `invoice-api`.

**Bước 1 — Xác thực requester.** IDP nhận danh tính Alice từ SSO và xác minh session hợp lệ.

**Bước 2 — Authorization.** Hệ thống kiểm tra Alice thuộc `team-finance`, có quyền yêu cầu database cho `svc-invoice-api`, chọn đúng environment development và không vượt quota.

**Bước 3 — Policy.** Policy yêu cầu database nằm trong region được hỗ trợ, encryption bật, backup theo cấu hình development và network access chỉ từ workload liên quan.

**Bước 4 — Tạo job.** IDP ghi request ID, subject ID, service ID, environment, resource parameters và policy decision. Nội dung được version hóa.

**Bước 5 — Execution identity.** Provisioning worker lấy credential ngắn hạn cho role `idp-db-provisioner-dev`. Role này chỉ có quyền tạo database trong project development được cấu hình.

**Bước 6 — Thực thi.** Worker gọi cloud API, gắn resource với request ID và lưu resource ID. Cloud audit ghi execution identity; IDP audit giữ requester và request context.

**Bước 7 — Hoàn tất.** Workflow xác minh database sẵn sàng, cập nhật catalog và trả kết quả cho Alice.

Alice được phép yêu cầu kết quả tự phục vụ mà không cần cloud IAM permission trực tiếp. Tuy nhiên, nếu Alice gửi environment là production hoặc project ngoài phạm vi, authorization/policy phải từ chối trước khi worker dùng quyền kỹ thuật của nó.

## 11. Ví dụ: triển khai production cần approval

Một developer muốn triển khai phiên bản mới của `invoice-api` lên production. Người đó có quyền tạo release request nhưng policy yêu cầu approval của owner production.

1. Requester xác thực và tạo deployment request gắn với artifact digest cụ thể.
2. IDP kiểm tra requester được phép yêu cầu release cho service đó.
3. Pipeline kiểm tra test, scan, provenance và release policy.
4. Owner production xem diff, digest, rollout plan, SLO và rollback plan.
5. Approval được gắn với request version và artifact digest.
6. Deployment worker dùng identity `idp-deployer-prod` chỉ có quyền cập nhật workload của service trong namespace production được giao.
7. Trước khi deploy, workflow xác minh approval còn hiệu lực, artifact digest không đổi và policy vẫn đạt.
8. Worker triển khai, kiểm tra health và ghi deployment event.
9. Audit liên kết requester, approver, executor, artifact và kết quả.

Approver chấp thuận thay đổi cụ thể; execution identity có quyền kỹ thuật để triển khai; requester là người khởi tạo. Ba vai trò không nên bị gộp thành một danh tính.

## 12. Thiết kế token và delegation

Khi cần truyền ngữ cảnh requester tới service khác, nên dùng token hoặc assertion được phát hành và xác minh bởi hệ thống tin cậy, thay vì truyền một chuỗi user ID tự khai báo.

### 12.1. Token exchange

Một service có thể nhận token dành cho chính nó, sau đó đổi lấy token có audience và scope dành cho service đích. Token mới cần được giới hạn theo resource và thời hạn.

### 12.2. On-behalf-of

On-behalf-of cho phép service gọi API đích trong ngữ cảnh một user đã xác thực. Service đích có thể nhận biết subject ban đầu, trong khi client secret hoặc credential của service không được đưa cho người dùng.

### 12.3. Delegation chain

Nếu request đi qua nhiều service, cần giữ thông tin về initiator và các service trung gian. Không nên tin một header actor được truyền qua nhiều hop mà không có chữ ký hoặc cơ chế bảo vệ. Có thể dùng token claims, signed assertion hoặc trace context kết hợp với audit event.

### 12.4. Giới hạn token

Token cần có issuer, audience, subject, scope, expiry và các claim được tin cậy. Không cấp token dùng được cho nhiều hệ thống không liên quan. Không ghi token vào log hoặc lưu lâu trong queue. Khi delegation kết thúc, token cần hết hạn hoặc bị revoke theo khả năng của hệ thống.

## 13. Audit: phân biệt requester, approver và executor

Một bản ghi audit hữu ích cần cho biết ai khởi tạo, ai quyết định và hệ thống nào thực hiện. Chỉ lưu `user_id` hoặc chỉ lưu cloud service account đều không đủ.

Các trường có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `request_id` | Định danh yêu cầu IDP |
| `workflow_id` / `step_id` | Workflow và bước thực thi |
| `initiated_by` | Subject khởi tạo yêu cầu |
| `initiator_type` | Human hoặc workload |
| `on_behalf_of` | Subject được đại diện nếu dùng delegation |
| `approved_by` | Người hoặc policy authority chấp thuận |
| `executed_by` | Workload identity gọi hệ thống đích |
| `execution_role` | Role hoặc scope kỹ thuật được sử dụng |
| `target_system` | Hệ thống nhận thao tác |
| `resource_id` | Tài nguyên bị tác động |
| `action` | Hành động thực tế |
| `environment` | Môi trường liên quan |
| `policy_version` | Phiên bản policy được áp dụng |
| `request_version` | Phiên bản nội dung đã được kiểm tra/phê duyệt |
| `decision` | Allow, deny, approve hoặc reject |
| `result` | Success, failure hoặc partial |
| `occurred_at` | Thời điểm sự kiện xảy ra |
| `correlation_id` | Liên kết event qua các thành phần |

Không phải mọi hệ thống đích đều hỗ trợ ghi requester gốc. IDP cần giữ audit record của mình và liên kết với cloud/IAM/database audit bằng request ID, correlation ID, session ID hoặc resource ID.

### 13.1. Bằng chứng quyết định và thực thi

Policy decision cho biết requester được phép yêu cầu; approval record cho biết người có thẩm quyền chấp thuận; target audit cho biết execution identity đã gọi API nào. Ba nguồn này cần được liên kết để tái dựng chuỗi hành động.

### 13.2. Không ghi credential

Audit lưu execution identity, role, token ID hoặc session ID nếu an toàn, nhưng không lưu access token, password hay private key. Nếu cần liên kết credential, dùng ID hoặc fingerprint không thể dùng để xác thực.

### 13.3. Tính toàn vẹn và retention

Audit cần quyền ghi/đọc tách biệt, retention phù hợp và giám sát pipeline ingest. Người thực thi không nên có quyền sửa hoặc xóa bằng chứng của chính hành động mình thực hiện.

## 14. Trạng thái và xử lý lỗi workflow

Một workflow có thể được requester cho phép nhưng thất bại khi execution identity gọi hệ thống đích. Ngược lại, worker có thể gọi thành công một API nhưng bước cập nhật catalog hoặc thông báo thất bại. Cần phân biệt các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `submitted` | Requester đã gửi yêu cầu |
| `validating_requester` | Đang kiểm tra danh tính và quyền yêu cầu |
| `policy_denied` | Requester không được phép hoặc yêu cầu vi phạm policy |
| `pending_approval` | Chờ người có thẩm quyền |
| `approved` | Yêu cầu cụ thể đã được chấp thuận |
| `queued` | Job chờ worker thực thi |
| `revalidating` | Kiểm tra lại điều kiện trước side effect |
| `executing` | Worker đang gọi hệ thống đích |
| `executor_denied` | Hệ thống đích từ chối execution identity |
| `succeeded` | Hành động đã hoàn tất và được xác minh |
| `failed` | Thực thi thất bại |
| `partially_completed` | Một số side effect đã xảy ra, còn bước chưa hoàn tất |
| `cancelled` | Workflow đã dừng theo quy tắc an toàn |

### 14.1. Requester được phép nhưng executor bị từ chối

Điều này có thể xảy ra khi role worker thiếu quyền, credential hết hạn hoặc resource nằm ngoài scope của execution identity. Không nên tự động nâng quyền worker thành admin. Hãy xác định API action cần thiết, sửa role theo quy trình quản trị và retry an toàn sau khi xác minh trạng thái side effect.

### 14.2. Executor có quyền nhưng requester không được phép

Workflow phải dừng trước khi gọi hệ thống đích. Không được xem việc worker có quyền là lý do để tiếp tục. Ghi policy denial và thông báo lý do phù hợp.

### 14.3. Requester mất quyền khi job đang chờ

Áp dụng quy tắc revalidation đã công bố. Với thao tác rủi ro cao, thường cần xác minh lại membership, ownership và approval ngay trước khi thực thi. Nếu job không còn hợp lệ, hủy hoặc chuyển owner review theo policy.

### 14.4. Retry và idempotency

Nếu worker timeout, không biết hệ thống đích đã thực hiện hay chưa. Dùng request ID/idempotency key và kiểm tra trạng thái resource trước khi retry. Không tạo thêm resource hoặc lặp side effect chỉ vì worker không nhận được response.

## 15. Bảo vệ API của IDP

API nhận yêu cầu là ranh giới bảo mật quan trọng. Một số biện pháp cần có:

- Xác thực token và kiểm tra issuer, audience, signature, subject, expiry.
- Authorization server-side cho từng action/resource/environment.
- Validation schema và allowlist giá trị hợp lệ.
- Không cho client chọn execution identity hoặc role tùy ý.
- Lấy owner, team và environment từ nguồn có thẩm quyền.
- Rate limit và quota theo requester, tenant và loại workflow.
- Idempotency key để chống tạo yêu cầu lặp.
- CSRF protection nếu API được gọi từ browser session theo mô hình cần thiết.
- Audit request và policy decision.
- Không trả lỗi nội bộ chứa credential, role ARN nhạy cảm hoặc thông tin hệ thống không cần thiết.

### 15.1. Kiểm tra object-level authorization

Ngay cả khi user được phép gọi endpoint `create-resource`, họ chỉ được thao tác trong phạm vi service hoặc project mà họ có quyền. API cần kiểm tra quyền trên object cụ thể, không chỉ kiểm tra quyền truy cập endpoint.

### 15.2. Mass assignment và thuộc tính đặc quyền

Không bind toàn bộ request body trực tiếp vào cấu hình workflow hoặc IAM policy. Client có thể thêm trường như `owner`, `project`, `role`, `admin` hoặc `environment` để thay đổi phạm vi. Chỉ chấp nhận trường được định nghĩa và server tự tính các thuộc tính nhạy cảm từ nguồn tin cậy.

## 16. Quản trị và rà soát execution identity

Execution identity là tài sản có đặc quyền và cần được quản lý như một phần của nền tảng.

- Có owner cho từng identity và role.
- Ghi rõ workflow nào sử dụng identity.
- Giới hạn resource scope, action và environment.
- Ưu tiên credential ngắn hạn và federation.
- Rà soát quyền định kỳ theo mức sử dụng thực tế.
- Thu hồi identity khi workflow hoặc service không còn tồn tại.
- Phát hiện role không được sử dụng hoặc quyền vượt nhu cầu.
- Tách quyền quản trị identity khỏi quyền vận hành workflow khi cần.
- Kiểm thử policy và role thay đổi trước khi triển khai.

Không nên dùng một identity duy nhất cho toàn bộ IDP chỉ vì dễ cấu hình. Nếu identity bị xâm nhập hoặc policy của workflow có lỗi, blast radius có thể bao phủ mọi tenant và môi trường.

## 17. Ví dụ cấu hình policy minh họa

Một policy đơn giản có thể mô tả ai được yêu cầu hành động và execution identity nào được dùng:

```yaml
workflow: create-database
requester_policy:
  allowed_teams:
    - team-finance
  allowed_environments:
    - development
    - staging
  allowed_actions:
    - database.create
  require_service_ownership: true
  max_size_gib: 500
executor:
  workload_identity: idp-db-provisioner-nonprod
  allowed_projects:
    - finance-nonprod
  allowed_regions:
    - region-a
  allowed_actions:
    - database.create
    - database.describe
approval:
  production: required
  quota_exception: required
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Policy thực tế cần được kiểm thử và quản lý phiên bản. Đặc biệt, `allowed_projects` của executor và `allowed_environments` của requester phải được kiểm tra độc lập; không để một trường do client gửi quyết định cả hai.

## 18. Đo lường chất lượng phân tách requester/executor

Nên theo dõi cả trải nghiệm tự phục vụ và chất lượng kiểm soát.

| Chỉ số | Ý nghĩa |
|---|---|
| Request authorization denial rate | Tỷ lệ request bị từ chối vì requester không có quyền |
| Executor authorization failure rate | Tỷ lệ hệ thống đích từ chối workload identity |
| Privileged execution identity count | Số execution identity có quyền đặc biệt |
| Overprivileged role findings | Số role có quyền vượt nhu cầu workflow |
| Request-to-execution traceability | Tỷ lệ hành động đích liên kết được với requester và request ID |
| Approval attribution coverage | Tỷ lệ hành động cần duyệt có approver được ghi nhận |
| Revalidation failure rate | Tỷ lệ job bị dừng do điều kiện thay đổi trước thực thi |
| Orphaned execution identity count | Số identity không còn workflow hoặc owner hợp lệ |
| Credential lifetime | Thời gian sống của credential được worker sử dụng |
| Workflow privilege incident count | Số sự cố liên quan tới lạm dụng quyền của automation |
| Provisioning fulfillment time | Thời gian từ yêu cầu hợp lệ tới kết quả hoàn tất |

Phân tích theo workflow, environment, tenant và execution identity. Executor failure cao có thể do role thiếu quyền hoặc policy drift; không nên giải quyết bằng cách cấp quyền rộng hơn cho tất cả worker. Request authorization denial tăng có thể phản ánh tài liệu golden path chưa rõ hoặc quyền nhóm chưa được cấu hình đúng.

## 19. Những sai lầm thường gặp

**Chỉ kiểm tra quyền của worker.** Người dùng có thể lợi dụng worker để thực hiện hành động họ không được phép yêu cầu. Hãy kiểm tra requester trước khi tạo job.

**Chỉ kiểm tra requester một lần rồi tin mãi.** Quyền, owner và resource state có thể thay đổi khi job đang chờ. Hãy revalidate ở điểm thực thi phù hợp với rủi ro.

**Dùng một service account admin cho mọi workflow.** Một lỗi có thể ảnh hưởng toàn bộ nền tảng. Hãy tách identity theo workflow, environment và resource scope.

**Cho client chọn execution role.** Caller có thể yêu cầu role mạnh hơn. Server phải chọn identity theo policy và cấu hình đã quản lý.

**Tin owner hoặc project từ request body.** Caller có thể giả mạo phạm vi. Hãy lấy metadata từ catalog, identity provider hoặc resource inventory.

**Gộp requester và executor trong audit.** Không biết ai khởi tạo và hệ thống nào thực hiện. Hãy ghi riêng initiator, approver và executed_by.

**Lưu user token dài hạn trong queue.** Credential có thể bị lộ hoặc dùng sai ngữ cảnh. Hãy lưu subject/request context và dùng token exchange hoặc execution identity ngắn hạn.

**Coi approval là quyền kỹ thuật.** Approval cho phép thay đổi theo quy trình nhưng worker vẫn cần role phù hợp; ngược lại role worker không thay thế approval.

**Không kiểm tra nội dung sau approval.** Request có thể bị sửa environment hoặc resource. Hãy gắn approval với request version hoặc hash.

**Tự động nâng quyền khi executor bị từ chối.** Điều này biến lỗi cấu hình thành privilege escalation. Hãy sửa role có kiểm soát sau khi xác định action thực sự cần thiết.

## 20. Danh sách kiểm tra thiết kế

- [ ] Requester, resource owner, approver và execution identity được phân biệt.
- [ ] API xác thực requester và kiểm tra quyền server-side trên resource cụ thể.
- [ ] Owner, team, environment và resource scope lấy từ nguồn có thẩm quyền.
- [ ] Requester chỉ được yêu cầu các hành động phù hợp với vai trò và policy.
- [ ] Execution identity được tách theo workflow, environment hoặc resource scope.
- [ ] Worker dùng least privilege và credential ngắn hạn.
- [ ] Client không thể chọn tùy ý service account, role hoặc project đích.
- [ ] Approval gắn với request version, action, resource và environment cụ thể.
- [ ] Workflow revalidate điều kiện quan trọng trước side effect.
- [ ] Có quy tắc rõ khi requester mất quyền trong lúc job chờ.
- [ ] Token delegation có issuer, audience, scope và TTL phù hợp.
- [ ] Queue không lưu credential người dùng lâu dài nếu không cần.
- [ ] Retry và execution idempotent; trạng thái side effect được kiểm tra.
- [ ] Audit tách initiator, approver, executor và target system.
- [ ] Có liên kết request ID/correlation ID với audit của hệ thống đích.
- [ ] Không ghi token, password hoặc private key vào audit/log.
- [ ] Execution identity có owner, review và quy trình thu hồi.
- [ ] Có metrics về authorization denial, executor failure và traceability.

## 21. Bài tập áp dụng

Chọn hai workflow của IDP: tạo database staging và triển khai production. Với mỗi workflow, xác định requester, resource owner, approver, policy decision point, workflow service, execution identity và target system. Liệt kê quyền requester cần có và quyền kỹ thuật của worker; giải thích vì sao hai tập quyền không giống nhau.

Sau đó mô phỏng ba tình huống: requester không có quyền nhưng worker có quyền; requester được phép nhưng execution identity bị từ chối; requester bị thu hồi membership khi job đang chờ. Xác định workflow phải dừng ở đâu, cần revalidate điều kiện nào và audit cần ghi những actor nào. Cuối cùng, đề xuất một thay đổi để giảm blast radius nếu execution identity bị xâm nhập.

## Kết luận

Quyền của người yêu cầu và danh tính hệ thống thực thi trả lời hai câu hỏi khác nhau trong một workflow của IDP. Requester phải được phép yêu cầu hành động trên đúng service, resource và environment; execution identity chỉ được cấp quyền kỹ thuật cần thiết để thực hiện workflow đó. Khi nền tảng xác minh cả hai lớp, ràng buộc approval với nội dung yêu cầu, revalidate trước side effect và ghi audit riêng requester, approver cùng executor, automation có thể cung cấp trải nghiệm tự phục vụ mà không biến quyền mạnh của nền tảng thành đường vòng vượt kiểm soát.
