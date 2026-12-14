# Nhận diện đối tượng tấn công và quyền truy cập ban đầu trong hệ thống container

## Mục tiêu học tập và phạm vi

Trong chương **Mô hình đe dọa** của `DEVSECOPS_CONTAINER_SECURITY`, bài học này hướng dẫn cách xác định **ai có thể tấn công**, **họ tiếp cận hệ thống từ đâu**, **họ sở hữu quyền gì ở thời điểm đầu** và **đường nào có thể dẫn từ điểm tiếp cận đến tài sản cần bảo vệ**. Đây là bước đầu của việc xây dựng mô hình đe dọa có thể kiểm chứng, làm cơ sở cho các bài về thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, giới hạn đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.

Sau bài học, người học có thể:

1. Phân biệt đối tượng tấn công (*threat actor*), nguồn đe dọa, điểm vào (*entry point*), quyền truy cập ban đầu (*initial access*), leo thang đặc quyền và mục tiêu cuối của cuộc tấn công.
2. Xác định nhóm đối tượng tấn công có liên quan đến từng ranh giới tin cậy trong chuỗi **mã nguồn → build/CI → registry → triển khai → runtime → dữ liệu**.
3. Xây dựng các giả định có chứng cứ về khả năng và quyền khởi đầu của đối tượng tấn công; tránh mặc định kẻ tấn công đã có `root` hoặc `cluster-admin`.
4. Lập bảng đường truy cập ban đầu, điều kiện cần, tác động tiềm năng, lớp phòng vệ và dấu vết phát hiện trong hệ thống container/Kubernetes.
5. Từ một kiến trúc minh họa, tạo được các kịch bản đe dọa ưu tiên và bộ câu hỏi kiểm chứng để giao cho nhóm phát triển, nền tảng và bảo mật.

> Phạm vi của bài là **nhận diện và mô hình hóa** điểm truy cập ban đầu để phục vụ phòng thủ. Những đường tấn công bên dưới là tình huống giả định; chúng không khẳng định một hệ thống cụ thể đang có lỗ hổng hay đã bị xâm nhập.

## 1. Các khái niệm phải phân biệt trước khi mô hình hóa

| Khái niệm | Ý nghĩa trong mô hình đe dọa | Ví dụ container/Kubernetes |
| --- | --- | --- |
| **Đối tượng tấn công** (*threat actor*) | Chủ thể có ý định hoặc khả năng gây hành vi trái phép; có thể là người bên ngoài, người nội bộ, nhà cung cấp bị xâm nhập hoặc tác nhân hoạt động qua tài khoản bị chiếm | Người có credential của CI runner; kẻ tấn công ứng dụng công khai |
| **Tài sản** (*asset*) | Thứ cần bảo vệ về tính bí mật, toàn vẹn hoặc sẵn sàng | Dữ liệu khách hàng, khóa ký image, registry, Kubernetes API, quyền deploy |
| **Bề mặt tấn công** (*attack surface*) | Những thành phần, giao diện hoặc cơ chế mà một tác nhân có thể tương tác | API, webhook, login SSO, dependency, registry, endpoint quản trị, node |
| **Điểm vào** (*entry point*) | Vị trí/giao diện có thể bắt đầu một chuỗi tấn công; chưa đồng nghĩa với đã xâm nhập thành công | Public API `/upload`, hành động push image, giao diện CI, endpoint Kubernetes API |
| **Quyền truy cập ban đầu** (*initial access*) | Chỗ đứng hoặc quyền đầu tiên mà tác nhân đạt được **bên trong ranh giới hệ thống đang xét** | Thực thi mã trong process API, đăng nhập bằng tài khoản CI, push image trái phép |
| **Danh tính/đặc quyền khởi đầu** | Ai được hệ thống nhận diện và tập quyền tương ứng ngay khi truy cập | Anonymous HTTP client, user ứng dụng, `developer` trên Git, service account trong namespace |
| **Leo thang đặc quyền** (*privilege escalation*) | Có thêm quyền vượt mức quyền đang có | Từ process không đặc quyền đến khả năng thao tác host, từ quyền Pod đến API rộng hơn |
| **Di chuyển ngang** (*lateral movement*) | Từ một thành phần bị kiểm soát tiếp cận thành phần khác | Từ Pod bị xâm nhập đến dịch vụ nội bộ hoặc tài khoản cloud |
| **Mục tiêu/tác động** (*objective/impact*) | Điều tác nhân muốn gây ra hoặc hậu quả có thể xảy ra | Rò rỉ dữ liệu, sửa image, gián đoạn dịch vụ, chiếm quyền triển khai |

**Câu hỏi quan trọng nhất:** “Ban đầu đối tượng tấn công *có được chính xác năng lực nào*?” Các câu trả lời như “có quyền vào container” hoặc “là hacker” quá mơ hồ. Cần nói rõ: có thể gửi request HTTP không xác thực; có tài khoản Git chỉ đọc; có token registry chỉ push repo A; hay chạy được mã với UID 10001 trong một Pod nhất định.

Không nên đánh đồng “có thể gửi yêu cầu đến một endpoint” với “đã đăng nhập thành công”, “có RCE” với “có quyền root”, hoặc “có service account token” với “có quyền quản trị cluster”. Đây là những bước và các giả định khác nhau; mỗi bước cần một điều kiện thành công tương ứng.

### 1.1. Định nghĩa *initial access* phụ thuộc ranh giới đang phân tích

Nếu phạm vi là **ứng dụng HTTP**, một request không xác thực là tương tác bên ngoài; một lỗ hổng dẫn đến thực thi mã trong process mới có thể được xem là điểm giành quyền ban đầu. Nếu phạm vi là **chuỗi cung ứng phần mềm**, việc chiếm tài khoản có quyền thay đổi workflow build đã là một quyền truy cập ban đầu vào chuỗi cung ứng, dù tác nhân chưa chạm đến Pod sản xuất. Nếu phạm vi là **cluster**, sử dụng kubeconfig bị lộ để thực hiện thao tác được API server chấp nhận có thể là điểm truy cập ban đầu vào cluster.

Một đường tấn công có thể chứa nhiều “lần truy cập ban đầu” tương đối với từng ranh giới khác nhau. Hãy ghi rõ **ranh giới hệ thống** để tránh tranh luận thuật ngữ và giúp nhóm ưu tiên biện pháp đúng vị trí.

## 2. Nhận diện tài sản và ranh giới tin cậy trước khi liệt kê đối tượng

Không thể xác định một actor “nguy hiểm đến mức nào” nếu chưa biết hệ thống cần bảo vệ gì, những đường truy cập nào tồn tại và hệ thống đang tin cậy thành phần nào.

Với một sản phẩm triển khai bằng container, lập danh sách tối thiểu:

- **Tài sản nghiệp vụ:** dữ liệu khách hàng, giao dịch, khóa truy cập đối tác, thời gian sẵn sàng và tính toàn vẹn kết quả xử lý.
- **Tài sản chuỗi cung ứng:** source repository, lockfile, build recipe, CI runner, secret build, image, digest, SBOM, chữ ký/attestation, registry.
- **Tài sản điều khiển:** cấu hình deploy, GitOps repository, Kubernetes API, quyền RBAC, admission policy, danh tính cloud, token quản trị.
- **Tài sản runtime:** process container, Linux namespaces/capabilities, node/kernel, runtime socket, volume, Pod network, service-to-service credentials.
- **Tài sản quan sát và phục hồi:** audit log, image provenance, event, metric, bản sao dữ liệu và khả năng thu hồi credential/rollback.

Một ví dụ kiến trúc minh họa được biểu diễn dưới đây. Đường liền nét là luồng hợp lệ, mỗi khối biểu diễn một miền quản trị hoặc mức tin cậy khác nhau:

```mermaid
flowchart LR
    U[Người dùng Internet] -->|HTTPS| I[Ingress / API gateway]
    subgraph S[Miền phát triển và build]
        G[Git repository] --> CI[CI runner / build]
    end
    subgraph R[Miền phân phối artefact]
        REG[Private registry]
    end
    subgraph K[Miền Kubernetes production]
        AD[Admission & Deployment]
        API[API Pod]
        DB[(Database)]
        OBS[Audit & runtime telemetry]
        AD --> API
        API -->|Kết nối được phép| DB
        API -.-> OBS
    end
    CI -->|Push image| REG
    REG -->|Pull theo digest| AD
    I --> API
    IAM[IdP / Secrets / Cloud IAM] -. Danh tính, quyền .-> CI
    IAM -. Danh tính, quyền .-> API
    IAM -. Danh tính, quyền .-> AD
```

**Ranh giới cần đánh dấu:** Internet ↔ ingress; developer ↔ repository; repository ↔ runner; runner ↔ registry; registry ↔ deployment; control plane ↔ Pod/node; Pod ↔ database/secret manager; cluster ↔ cloud IAM. Một thiết kế có thể còn có GitOps controller, artifact signing service, mesh hoặc runtime security agent; thêm các thành phần này nếu chúng thực sự tồn tại trong hệ thống cần đánh giá.

Một sơ đồ chỉ liệt kê thành phần mà **không cho biết ai được đi qua ranh giới, bằng cơ chế xác thực nào và hành động nào được cho phép** vẫn chưa đủ để nhận diện đường truy cập ban đầu.

### 2.1. Ma trận điểm vào từ các ranh giới

| Ranh giới | Giao diện có thể tiếp cận | Danh tính/quyền ban đầu thường gặp | Dữ liệu phải xác minh |
| --- | --- | --- | --- |
| Internet → ứng dụng | API, giao diện đăng nhập, upload, webhook, ingress | Client ẩn danh hoặc user có tài khoản ứng dụng | Endpoint nào public, authn/authz, rate limiting, đường xử lý input |
| Người phát triển → nguồn | Git web UI, token Git, pull request, workflow config | Developer, contributor, bot, reviewer | Branch protection, quyền sửa workflow, yêu cầu review, audit commit |
| Hệ thống bên ngoài → CI | Webhook, dependency action, self-hosted runner, CI API | Bot/runner identity, job token, integration account | Trigger, runner isolation, quyền của token, secret scope |
| CI → registry | Push API, manifest/tag update, ký artefact | Credential chỉ push repo hoặc credential rộng hơn | Phân quyền registry, quy tắc tag, chữ ký, audit push |
| Registry → cluster | Pull image, admission, GitOps sync | Pull identity, deploy identity, controller | Digest pinning, signer trust policy, GitOps permission |
| Người dùng/automation → Kubernetes API | Kubeconfig, service account token, API endpoint | User/robot có Role/ClusterRole cụ thể | RBAC thực tế, điều kiện kết nối, MFA/IdP, audit |
| Pod → API, cloud và nội bộ | Mounted token, workload identity, metadata endpoint, network | UID process, service account, IAM role, network identity | Token mount, RBAC, cloud IAM, NetworkPolicy, egress, secret access |
| Node/host → runtime | Runtime socket, SSH, kubelet/runtime API, filesystem host | Node admin, host process hoặc danh tính quản trị | Node access, socket mount, hostPath, hardening/patch |

Các giao diện trong bảng là **ứng viên**. Đừng coi mọi Kubernetes cluster đều có API public, mọi workload đều mount token, hoặc mọi CI đều chạy self-hosted runner. Đánh dấu `Có / Không / Chưa xác minh` theo kiến trúc thực tế.

## 3. Các nhóm đối tượng tấn công điển hình

Nhận diện actor theo **vị trí xuất phát, quyền hiện có và năng lực có thể dùng**, không chỉ theo tên gọi chung như “external hacker” hoặc “insider”. Một tài khoản nội bộ bị chiếm quyền có thể được một tác nhân bên ngoài sử dụng; khi đó nên ghi riêng **người điều khiển** và **danh tính hệ thống đang nhìn thấy**.

| Nhóm đối tượng | Quyền/khả năng giả định ban đầu | Điểm tiếp cận có thể có | Mục tiêu hoặc tác động cần xem xét |
| --- | --- | --- | --- |
| **Khách Internet không xác thực** | Gửi request đến endpoint công khai, không có credential ứng dụng | Ingress, web/API, upload, webhook | Khai thác bug để giành thực thi mã hoặc đọc dữ liệu ngoài phạm vi |
| **Người dùng ứng dụng có quyền thấp** | Đăng nhập hợp lệ, chỉ xem/sửa dữ liệu của chính mình | API đã đăng nhập, chức năng import/export | Truy cập dữ liệu người khác qua lỗi authorization, lợi dụng chức năng đặc quyền |
| **Tác nhân có credential bị lộ** | Có một token/password/key còn hiệu lực, với đúng scope của credential đó | Git, CI, registry, cloud IAM, Kubernetes API | Sửa pipeline, push image, đọc tài nguyên được token cho phép |
| **Contributor hoặc dependency maintainer độc hại/bị xâm nhập** | Có khả năng gửi mã, package hoặc bản cập nhật vào một nguồn phụ thuộc | Pull request, package registry, action/plugin, base image | Đưa thay đổi độc hại vào build hoặc artefact mà hệ thống tin cậy |
| **Nhân sự nội bộ có quyền hợp lệ** | Quyền trên repo, cluster, registry hoặc môi trường theo vị trí công việc | Console, CI/CD, kubectl, secret manager | Dùng sai quyền, thay đổi vượt nhiệm vụ, phá vỡ quy trình phê duyệt |
| **Nhà cung cấp/tích hợp bên thứ ba** | Token webhook/API được cấp hoặc quyền tích hợp trong một phần hệ thống | SCM app, CI integration, image source, SaaS API | Lạm dụng trust giữa tổ chức và bên thứ ba |
| **Tác nhân đã kiểm soát một Pod** | Có khả năng thực thi trong một process/container cụ thể; quyền còn phụ thuộc cấu hình | Filesystem Pod, network egress, token mount, kernel API | Khai thác quyền quá rộng để di chuyển ngang, lấy Secret hoặc tấn công node |
| **Tác nhân có quyền trên node/host** | Truy cập hệ điều hành node hoặc runtime có mức quyền tương ứng | SSH, runtime socket, kubelet, host filesystem | Ảnh hưởng workload trên node và dữ liệu/credential liên quan |

Nhóm “đã kiểm soát một Pod” có thể là **trạng thái trung gian**, không phải actor xuất phát. Khi mô hình hóa toàn chuỗi, phải chỉ ra vì sao họ giành được chỗ đứng đó: lỗi ứng dụng, image độc hại, token bị lộ hoặc quyền deploy bị lạm dụng.

### 3.1. Gắn actor với năng lực kiểm chứng được

Sử dụng bốn chiều để tránh mô tả cảm tính:

1. **Điểm đứng:** ở Internet, trên workstation, trong mạng CI, trong namespace hay trên node?
2. **Danh tính:** anonymous, end-user, Git contributor, CI job token, registry bot, Kubernetes service account hay cloud role?
3. **Hành động được phép:** gửi request, sửa branch, kích hoạt build, push repo, tạo Pod, đọc ConfigMap, gọi dịch vụ nội bộ...?
4. **Ràng buộc:** chỉ một repository/namespace, yêu cầu approval, chỉ IP/VPN nhất định, hạn token, giám sát/audit, cấm egress...?

Ví dụ một actor profile tốt:

> **ACT-CI-01 — Người nắm token CI bị lộ.** Có quyền tạo job và đọc log build của project `catalog`, nhưng **không** có quyền sửa nhánh bảo vệ, không có khóa ký artefact và chỉ được push `registry.example.com/catalog/testing`. Chưa biết token có thời hạn bao lâu. Mục tiêu giả định: đưa một image trái phép vào môi trường staging. Cần kiểm tra quyền thực tế của job token và cấu hình bảo vệ registry.

Đoạn mô tả này đưa ra giả định có thể kiểm chứng. Nếu sau kiểm tra token thực sự có thể push image production, mô hình phải được sửa và đánh giá rủi ro tăng lên.

### 3.2. Động cơ không thay thế điều kiện kỹ thuật

Động cơ có thể là tài chính, gián đoạn dịch vụ, gián điệp, phá hoại hoặc thử nghiệm không được phép. Tuy nhiên, **mức nguy hiểm không thể suy ra từ động cơ một mình**. Một kẻ tấn công rất quyết tâm nhưng không thể chạm điểm vào có thể ít khả thi hơn một tài khoản tự động bị lộ có quyền push image production. Khi ưu tiên cần xét cả khả năng tiếp cận, điều kiện khai thác, quyền thực tế, biện pháp bảo vệ và tác động.

## 4. Các đường truy cập ban đầu quan trọng trong container security

Phân loại đường truy cập ban đầu theo **cửa mà tác nhân đã đi qua**, sau đó ghi kết quả đầu tiên đạt được. Các tình huống được nêu ở mức phục vụ kiểm soát và giám sát, không giả định mọi thành phần đều tồn tại trong một dự án.

### 4.1. Từ ứng dụng công khai vào tiến trình trong container

**Xuất phát:** actor ẩn danh hoặc user ứng dụng quyền thấp. **Điểm vào:** endpoint HTTP/TCP, queue consumer, file import/upload hoặc webhook. **Điều kiện:** có lỗi xác thực/ủy quyền, lỗi xử lý input hoặc lỗ hổng thư viện mà tác nhân chạm được. **Chỗ đứng đầu tiên:** đọc dữ liệu ngoài quyền hoặc thực thi mã trong *process* của container, với UID và quyền process hiện tại.

Việc process chạy trong container **không** đồng nghĩa tác nhân có quyền host hoặc Kubernetes API. Để đánh giá đường tấn công tiếp theo, phải kiểm tra `runAsUser`, capabilities, privilege escalation, filesystem write, mount host, service account token và network egress.

**Kiểm soát:** xác thực/ủy quyền theo tài nguyên, cập nhật thư viện, validate input, WAF nếu phù hợp, image tối giản, non-root, drop capabilities, seccomp, policy mạng và secret scope. **Dấu vết:** request bất thường, lỗi ứng dụng tăng, tiến trình/connections lạ, hành vi ngoài baseline runtime.

### 4.2. Từ Git/dependency vào pipeline build

**Xuất phát:** người có khả năng gửi thay đổi source, sửa workflow, cập nhật dependency hoặc kiểm soát một nguồn gói phụ thuộc. **Điểm vào:** pull request, action/plugin, package/build script, base image, build workflow. **Điều kiện:** hệ thống build lấy và chạy nội dung không đáng tin với quyền/secret quá rộng hoặc quy trình phê duyệt bị vượt qua. **Chỗ đứng đầu tiên:** code thực thi trong build job hoặc thay đổi artefact đầu ra.

Nhận diện riêng các đường: (a) thay đổi application code được merge; (b) package độc hại được tải; (c) base image bị thay; (d) lạm dụng workflow trigger và quyền job. **SBOM** giúp nhận diện thành phần liên quan nhưng không tự chứng minh package an toàn; provenance/attestation và tính toàn vẹn nguồn giúp xác định artefact được tạo từ đâu và bởi quy trình nào.

**Kiểm soát:** branch protection, code review, pin dependency và action phù hợp, runner isolation, job permission tối thiểu, credential ngắn hạn, không cấp secret nhạy cảm cho untrusted PR, build provenance, kiểm tra image và chữ ký. **Dấu vết:** commit/workflow bất thường, thay đổi dependency/lockfile, runner hành xử khác chuẩn, push ngoài lịch, khác biệt SBOM/artefact.

### 4.3. Từ registry hoặc quyền phân phối artefact vào triển khai

**Xuất phát:** tài khoản có quyền push/overwrite một image hoặc chiếm credential registry; cũng có thể là actor đã kiểm soát pipeline. **Điểm vào:** registry push API, tag update, cơ chế phát hành hoặc GitOps manifest. **Điều kiện:** môi trường deploy tin vào tag có thể thay đổi, cho phép artefact không qua xác minh, hoặc actor có quyền sửa deployment reference. **Chỗ đứng đầu tiên:** ảnh hưởng image mà môi trường tiêu thụ; khi được deploy, mã chạy dưới quyền container/workload tương ứng.

Tag như `latest` là tên có thể được trỏ sang nội dung khác; digest xác định một nội dung image cụ thể. Tuy nhiên, **pin digest không bảo đảm image đó đáng tin**: phải kiểm soát ai xây image, nguồn nào được tin cậy và xác minh attestation/chữ ký tại điểm triển khai.

**Kiểm soát:** pull/push theo repository, tách quyền CI staging/production, immutable tags khi phù hợp, digest pinning, ký và policy xác minh ở admission, audit registry, scan và quản lý ngoại lệ CVE. **Dấu vết:** digest bất ngờ, actor push không phù hợp, image mới ngoài pipeline chuẩn, admission rejection hoặc drift giữa GitOps và thực tế.

### 4.4. Từ danh tính bị lộ vào Kubernetes API

**Xuất phát:** người có kubeconfig/token hoặc credential SSO/cloud bị xâm nhập. **Điểm vào:** Kubernetes API endpoint qua mạng có thể truy cập. **Điều kiện:** credential vẫn còn hiệu lực, actor có thể kết nối đến API server và RBAC cho phép hành động. **Chỗ đứng đầu tiên:** chỉ những verb/resource/namespace mà danh tính đó được cấp (cộng các quyền phát sinh từ chính các verb đó).

Ví dụ quyền tạo Pod có thể tạo đường thực thi code trong workload; quyền đọc Secret có thể cho phép dùng credential của hệ thống khác; quyền sửa Deployment có thể thay image được chạy. Vì vậy phải xem xét **quyền hiệu dụng và khả năng suy diễn quyền**, không chỉ tên Role. Quyền `get pods` không tương đương `create pods` hoặc `get secrets`.

**Kiểm soát:** IdP/MFA với người dùng, token thời hạn ngắn, giới hạn đường mạng đến API, RBAC nhỏ nhất, admission policy, audit log, quy trình cấp quyền tạm thời. **Dấu vết:** đăng nhập bất thường, API audit `user`/`verb`/`objectRef` ngoài baseline, RoleBinding/Deployment/Pod thay đổi không đi qua quy trình.

### 4.5. Từ workload identity hoặc secret lộ vào dịch vụ khác

**Xuất phát:** actor đã có foothold trong Pod, actor đọc được secret ngoài ý muốn hoặc tài khoản được cấp credential nhầm. **Điểm vào:** service account token mount, secret volume, biến môi trường, ứng dụng log, cloud workload identity, metadata service, kết nối nội bộ. **Điều kiện:** credential tồn tại, được truy cập và có quyền trên tài nguyên đích. **Chỗ đứng đầu tiên đối với hệ thống thứ hai:** quyền gọi API Kubernetes/cloud/database/dịch vụ khác tương ứng credential.

Ở đây cần ghi **foothold trước đó** trong toàn chuỗi. Một Pod có thể không mount Kubernetes token nhưng vẫn mang cloud identity; chặn token Kubernetes không tự thu hồi quyền cloud. Tương tự, Secret là đối tượng API hoặc nội dung file, và quyền đọc một Secret không có nghĩa actor được đọc tất cả các Secret khác.

**Kiểm soát:** không automount token khi không cần, RBAC theo workload, secret manager và rotation, cloud IAM theo danh tính cụ thể, encryption at rest phù hợp, mạng default-deny/allowlist, log và giám sát truy cập nhạy cảm.

### 4.6. Từ node hoặc runtime host vào workload

**Xuất phát:** actor có quyền quản trị node, quyền truy cập runtime socket hoặc một host bị chiếm. **Điểm vào:** SSH, API quản trị node, runtime socket, host filesystem hoặc công cụ vận hành. **Điều kiện:** quyền trên host đủ cho thao tác tương ứng, runtime API bị expose/mount hoặc chính sách host yếu. **Chỗ đứng đầu tiên:** có thể thao tác một hoặc nhiều container trên node, tùy quyền thực tế.

Đây là đường truy cập đặc biệt nghiêm trọng vì container thường dùng chung kernel node. Không mặc định một lỗ hổng ứng dụng dẫn thẳng tới host; nếu kịch bản cần **container escape**, phải ghi rõ đó là bước tiếp theo với điều kiện riêng.

**Kiểm soát:** giới hạn host admin, tách node, không mount runtime socket vào workload, tránh `privileged`/`hostPath` tùy tiện, patch node/kernel/runtime, hardening và giám sát thao tác host. **Dấu vết:** node login bất thường, thao tác runtime không đi qua orchestrator, cấu hình Pod/host thay đổi, event và telemetry node.

## 5. Cách xác định quyền khởi đầu chính xác

Mỗi kịch bản nên có một *starting privilege statement*: **“Tại thời điểm T0, actor A được phép thực hiện các hành động X trên các tài nguyên Y, qua đường Z, trong thời hạn W.”** Nếu chưa biết, đánh dấu là giả định hoặc khoảng không chắc chắn, không tự điền mức quyền cao nhất.

### 5.1. Phân tầng quyền theo môi trường

| Môi trường | Quyền cụ thể cần hỏi | Ví dụ khác biệt quan trọng |
| --- | --- | --- |
| Ứng dụng | Anonymous, account thông thường, role nghiệp vụ, scope API token | Đăng nhập hợp lệ không đồng nghĩa được đọc dữ liệu của mọi tenant |
| Source/SCM | Read, tạo branch, mở PR, merge, sửa workflow, tạo release | Có quyền mở PR không có nghĩa được merge vào protected branch |
| CI/CD | Trigger, đọc log, đọc secret, thay workflow, push artefact, deploy | Job token chỉ đọc repo khác với token có quyền deploy production |
| Registry | Pull, push, overwrite tag, delete, quản lý policy, ký | Pull image không tương đương push hay overwrite image |
| Linux/container | UID/GID, DAC permission, capabilities, seccomp, namespace, mounts, host privilege | RCE dưới UID 10001 khác với `root` và rất khác với host admin |
| Kubernetes | `verb` + `resource` + `namespace` + scope cluster | `list pods` khác `create pods`; quyền có thể đến từ RoleBinding hoặc ClusterRoleBinding |
| Cloud | Role, action, resource, condition, token lifetime, trust relationship | Quyền đọc một bucket khác quyền thay đổi IAM/secret manager |
| Network | Nguồn, đích, port/protocol, egress control | Có HTTP ingress không có nghĩa Pod được kết nối mọi internal service |

### 5.2. Quyền trực tiếp và quyền có thể suy diễn

Quyền cần được đánh giá theo **khả năng tạo ra tác động**. Ví dụ:

- `update deployments` có thể cho phép thay image/command hoặc service account tham chiếu, tùy admission và policy đang áp dụng.
- `create pods` có thể cho phép tạo workload chạy image tùy chọn và yêu cầu mount volume hoặc service account; admission, Pod Security Standards và RBAC liên quan quyết định yêu cầu nào được chấp nhận.
- `get secrets` trên phạm vi rộng có thể làm lộ credential của dịch vụ khác, mở ra ranh giới tin cậy mới.
- Quyền chỉnh sửa pipeline kèm secret có thể có tác động cao dù actor chưa có quyền trực tiếp lên production cluster.

**Không kết luận tự động** các quyền trên dẫn đến cluster-admin. Cần xây chuỗi điều kiện cụ thể: nguồn quyền → hành động API được phép → cấu hình rào chắn → quyền tiếp theo có thể đạt được.

### 5.3. Mẫu ghi chép quyền ban đầu

```text
Actor ID: ACT-<mã>
Hệ thống/ranh giới: <ví dụ CI project catalog>
Điểm vào: <API / console / endpoint / dependency>
Điều kiện để vào: <credential còn hạn / endpoint public / quy trình merge>
Danh tính được hệ thống thấy: <anonymous / user / service account>
Quyền T0: <verb-action + resource + namespace/repository + thời hạn>
Quyền chưa có / bị cấm: <các quyền dễ bị suy diễn sai>
Bằng chứng: <RBAC export / policy / audit / test / người xác nhận>
Độ chắc chắn: Confirmed | Assumed | Unknown
Thời điểm xác minh / owner: <ngày, nhóm phụ trách>
```

Nếu thay đổi quyền sau khi mô hình hóa, cần cập nhật actor profile và tính lại ưu tiên; threat model là tài liệu sống gắn với kiến trúc và chính sách vận hành.

## 6. Quy trình nhận diện actor và initial access có hệ thống

Có thể dùng quy trình sáu bước sau trong buổi threat-modeling với nhóm ứng dụng, DevOps, platform và security. Mục tiêu không phải dự đoán mọi hành vi tấn công, mà là tạo một danh sách **đường vào có căn cứ và có thể giao việc xử lý**.

### Bước 1 — Chốt phạm vi và tài sản quan trọng

Ghi rõ service, namespace, môi trường, nguồn image, CI pipeline, registry, vùng mạng và các tài sản có tác động lớn nhất. Ví dụ: “Đánh giá luồng build–deploy và runtime của `catalog-api` trong namespace `catalog-prod`; tài sản ưu tiên là dữ liệu sản phẩm, khóa API đối tác và quyền deploy production”.

Nếu không chốt scope, nhóm có thể dành quá nhiều thời gian vào các tình huống ngoài hệ thống (ví dụ quyền administrator của toàn công ty) nhưng bỏ sót quyền deploy thực tế của service.

### Bước 2 — Vẽ ranh giới và xác định ai có thể đi qua

Đánh dấu mọi luồng *từ ít tin cậy sang nhiều tin cậy*: Internet vào API, contributor vào repository, job vào runner, runner vào registry, deploy controller vào cluster, Pod vào database, Pod vào metadata/cloud API. Bổ sung danh tính có quyền thực thi, các cơ chế xác thực và rào chắn hiện có tại từng ranh giới.

**Cần phân biệt** luồng dữ liệu với luồng quyền điều khiển: một người dùng có thể gửi dữ liệu đến API nhưng không có quyền sửa deployment; runner có thể đẩy image lên registry nhưng không nên có quyền sửa RBAC cluster.

### Bước 3 — Liệt kê actor với các điều kiện khởi đầu khác nhau

Đi từ đối tượng có khả năng tiếp cận thực tế, không giả định mọi actor có cùng năng lực. Có thể bắt đầu bằng các vai trò sau: Internet anonymous, app user, Git contributor, dependency maintainer, CI token holder, registry bot, Kubernetes service account, platform operator, nhân sự bên thứ ba. Sau đó chọn **những vai trò áp dụng được** cho kiến trúc.

Với mỗi actor, mô tả rõ **quyền đã được trao hợp lệ**, **quyền có thể bị chiếm/lạm dụng** và **quyền hiện chưa có bằng chứng**. Điều này giúp tách bài toán sai phân quyền khỏi bài toán khai thác lỗ hổng.

### Bước 4 — Xác định từng con đường có thể tạo foothold

Một câu hỏi dùng để dẫn dắt là: “Nếu actor chỉ có quyền T0 được ghi nhận, hành động đầu tiên nào có thể vượt qua ranh giới tin cậy?” Các đường giả định có thể là gửi input làm ứng dụng xử lý sai, dùng credential bị lộ, sửa workflow build, cập nhật image tag mà deploy đang dùng, hoặc lợi dụng quyền API Kubernetes.

Mỗi đường phải có tối thiểu:

- **Điểm vào**: endpoint, repository, registry, API hoặc danh tính cụ thể.
- **Điều kiện cần**: credential, quyền, trạng thái cấu hình hoặc class lỗi; ghi `Unknown` khi thiếu chứng cứ.
- **Kết quả đầu tiên**: đọc được một tài nguyên, chạy code trong job, thay image tham chiếu hoặc gọi một API; không mặc định quyền cao hơn.
- **Rào chắn và kiểm chứng**: kiểm soát ngăn chặn, dấu vết phát hiện, test hoặc audit có thể chứng minh đường vào bị ngăn.

### Bước 5 — Vẽ các bước sau foothold và giới hạn vùng ảnh hưởng

Chỉ sau khi đã chốt quyền ban đầu, mới xét khả năng tiến đến mục tiêu: có lấy được secret không, có gọi Kubernetes API không, có egress không, có sửa workload không? Mỗi mũi tên trong chuỗi là **một giả định riêng** cần bằng chứng. Nếu token không được mount thì đường “foothold → đọc token từ filesystem” không hợp lệ; nếu egress bị chặn và CNI đã được xác minh thì đường truyền dữ liệu qua kết nối đó khó thực hiện hơn.

### Bước 6 — Xếp ưu tiên và gán hành động

Với mỗi kịch bản, ghi: mức độ tiếp xúc, điều kiện cần, quyền T0, rào chắn hiện có, tác động, độ chắc chắn, owner, kiểm thử cần chạy và hạn xử lý. Đường thiếu bằng chứng được đặt vào danh sách **cần xác minh**, không âm thầm coi là an toàn hoặc chắc chắn bị khai thác.

```mermaid
flowchart TD
    A[Chốt phạm vi và tài sản] --> B[Vẽ trust boundaries]
    B --> C[Liệt kê actor và quyền T0]
    C --> D[Chọn entry point và điều kiện]
    D --> E{Foothold có khả thi?}
    E -->|Có bằng chứng / giả định rõ| F[Phân tích các bước tiếp theo]
    E -->|Thiếu bằng chứng| G[Giao xác minh cho owner]
    F --> H[Ưu tiên + kiểm soát + test]
    G --> H
    H --> I[Cập nhật khi kiến trúc hoặc quyền đổi]
```

## 7. Danh mục kịch bản truy cập ban đầu để khởi tạo threat model

Bảng này là **gợi ý đặt câu hỏi**, không phải danh sách lỗ hổng đã được xác nhận. Chỉ giữ những mục phù hợp với hệ thống và bổ sung đường tấn công đặc thù nghiệp vụ.

| ID | Actor xuất phát | Điểm vào / điều kiện cần | Quyền hoặc foothold đầu tiên | Bảo vệ phòng ngừa | Dấu vết và cách xác minh |
| --- | --- | --- | --- | --- | --- |
| IA-01 | Internet anonymous | Endpoint public nhận input nguy hiểm; tồn tại bug khai thác được | Thực thi trong process API hoặc truy cập dữ liệu trái phép | Review input/authz, patch, non-root, seccomp, giới hạn file/network | App access/error log; runtime process/network alerts; kiểm thử app được ủy quyền |
| IA-02 | User ứng dụng quyền thấp | API kiểm tra authorization theo object/tenant thiếu | Đọc/sửa resource nghiệp vụ ngoài scope | Authorization phía server theo từng resource, test phân quyền | Audit object access, test chéo tenant ở môi trường thử nghiệm |
| IA-03 | Người có token Git bị lộ | Token có quyền sửa branch/workflow hoặc merge | Thay source/build config | Bảo vệ branch, review, MFA/SSO, token scope/time | Audit login, push, workflow diff, token inventory |
| IA-04 | Dependency maintainer/nguồn package bị xâm nhập | Build chấp nhận package/script không đáng tin | Thực thi trong build hoặc tạo artefact bị thay | Lock/pin, provenance, isolated build, kiểm tra dependency | SBOM diff, dependency diff, build logs, provenance verification |
| IA-05 | Actor có quyền gọi job CI | Job nhận input không tin cậy; token và secret job quá rộng | Chạy lệnh trong runner với quyền job | Isolate runner, hạn secret cho untrusted input, least-privilege token | CI job logs, token usage, egress và registry push audit |
| IA-06 | Holder của credential registry | Credential có quyền push hoặc overwrite image được deploy | Thay artefact/tag được môi trường tham chiếu | Repo-scoped credentials, digest, policy signature/admission | Registry audit, digest mismatch, admission decision |
| IA-07 | Holder của credential deploy | Quyền chỉnh GitOps manifest hoặc deploy controller | Thay cấu hình workload được deploy | Protected config, approval, RBAC, policy admission | GitOps diff, audit Deployment/Pod, image reference tracking |
| IA-08 | Holder của kubeconfig/token | API server reachable, token hợp lệ, RBAC cho phép | Thực hiện các verb/resource trong RBAC | Network restriction, token rotation, MFA/IdP, RBAC nhỏ nhất | Kubernetes audit, authz review, API request anomalies |
| IA-09 | Actor đã điều khiển process Pod | Có service account token hoặc cloud identity rộng | Dùng quyền workload gọi API khác | Tắt mount token khi không cần, RBAC/IAM scope, secret controls | Kubernetes/cloud audit, kiểm tra token mount, policy review |
| IA-10 | Actor trong một workload | Mạng nội bộ mở, dịch vụ đích tin nhầm nguồn mạng | Kết nối/truy cập dịch vụ khác | NetworkPolicy, service authn/authz, egress gateway | Network flow, service access logs, test luồng bị cấm |
| IA-11 | Node operator/host attacker | Có quyền host hoặc runtime socket | Điều khiển container/process theo quyền host | Giới hạn host admin, chặn socket mount, node hardening | Host audit, runtime event, node process/log review |
| IA-12 | SaaS/integration account bị chiếm | OAuth/app token có scope trên SCM/CI/registry | Hành động tương ứng quyền integration | Review app scope, cấp phép ngắn hạn, approval và revocation | App authorization inventory, audit quyền và hành động |

Lưu ý rằng các hàng IA-09 và IA-10 thường mô tả **truy cập ban đầu vào hệ thống thứ hai** sau khi actor đã chiếm một workload. Chúng cần liên kết với một kịch bản ở giai đoạn trước, thay vì ghi sai actor “tự nhiên xuất hiện trong Pod”.

## 8. Ba chuỗi tấn công minh họa có phân tích quyền T0

### 8.1. Kịch bản A — Ứng dụng công khai bị khai thác nhưng Pod có quyền giới hạn

**Kiến trúc:** Internet → Ingress → `catalog-api` trong `catalog-prod` → database. Ứng dụng không có nhu cầu gọi Kubernetes API; có health endpoint và một database credential giới hạn vào schema riêng. Cấu hình được thiết kế với UID không đặc quyền, capabilities tối thiểu, filesystem chỉ đọc, Pod không mount Kubernetes token và chỉ được egress đến database/DNS cần thiết.

**Actor A0:** client Internet ẩn danh; quyền T0 chỉ là gửi HTTP request đến endpoint public, không có account ứng dụng hay quyền trên cluster.

| Bước | Khả năng giả định và quyền mới | Chứng cứ cần có | Rào chắn liên quan |
| --- | --- | --- | --- |
| A1. Tiếp cận API | Gửi request tới endpoint đã public | Ingress routing, authn, API inventory | Authn, input validation, rate limit |
| A2. Giành foothold | Nếu có lỗ hổng phù hợp, actor thực thi được trong process API | Kiểm thử lỗ hổng trong môi trường kiểm soát, code review | Patch, SAST/SCA, WAF nếu phù hợp, runtime alerts |
| A3. Thử dùng quyền workload | Quyền vẫn là UID/process hiện có; chỉ đọc được file/token mà OS cho phép | Pod securityContext, mount list, file permissions | Non-root, read-only root FS, drop capabilities, seccomp |
| A4. Tìm đường đến tài sản khác | Chỉ những egress/credential được cấp mới có thể sử dụng | RBAC, cloud IAM, NetworkPolicy/CNI, secret inventory | Token không mount, network allowlist, credential giới hạn |
| A5. Tác động tiềm năng | Có thể ảnh hưởng dữ liệu API được phép xử lý; mức độ tùy quyền DB và logic ứng dụng | Database privileges và audit, application logs | DB least privilege, phát hiện truy cập bất thường, khôi phục |

**Kết luận mô hình:** lỗ hổng ứng dụng vẫn là rủi ro cần sửa, nhưng không tự biến thành `cluster-admin`. Nhóm cần xác minh credential database, tính thực thi NetworkPolicy và quyền file thực tế để xác định vùng ảnh hưởng. Nếu DB credential có quyền đọc mọi bảng hoặc Pod dùng IAM role rộng, phạm vi sự cố thay đổi lớn.

### 8.2. Kịch bản B — Chuỗi cung ứng image bị tác động từ CI

**Kiến trúc:** người phát triển merge code → CI tự build → push image vào private registry → GitOps cập nhật Deployment → admission xác minh policy. Có môi trường staging và production tách biệt.

**Actor B0:** người có một credential CI bị lộ. Giả định ban đầu credential chỉ cho phép chạy job trên nhánh thử nghiệm và đọc log của project, **không** được push repo production hoặc sửa cấu hình GitOps.

```mermaid
flowchart LR
    A[Actor có CI credential] --> B{Token được phép làm gì?}
    B -->|Chỉ trigger staging| C[Staging build]
    B -->|Có quyền rộng hơn do sai cấu hình| D[Push / sửa artefact quan trọng]
    C --> E[Audit & restrict access]
    D --> F{Admission xác minh trust?}
    F -->|Từ chối| G[Ngăn deploy]
    F -->|Không có / cấu hình sai| H[Workload nhận artefact trái phép]
```

Chuỗi điều kiện đáng kiểm tra:

1. Token có thực sự thay được workflow, build input hoặc image cần phát hành không?
2. Có secret hoặc quyền ký image trong job mà actor gọi được không? Nếu khóa ký bị truy cập, chỉ yêu cầu “image có chữ ký” chưa đủ; phải xác định nguồn ký và provenance được tin.
3. Registry có tách quyền staging/production và ghi nhận chính xác actor push không? Tag có thể bị ghi đè không?
4. GitOps/admission có từ chối image không khớp digest, registry, signer và attestation policy không?
5. Nếu một artefact trái phép được triển khai, Pod chạy bằng service account/UID/IAM nào? Đây là bước chuyển từ supply-chain foothold sang runtime foothold.

**Điểm cần ghi trong threat model:** khả năng chạy job staging **chưa chứng minh** actor có quyền đưa image vào production. Ngược lại, nếu một runner dùng chung credential push production và không có admission verification, đó là một đường cần ưu tiên sửa. Dấu vết gồm CI execution log, thay đổi workflow, registry audit, image digest/signature và Kubernetes deployment audit.

### 8.3. Kịch bản C — Danh tính Kubernetes bị chiếm

**Kiến trúc:** một bot deploy có quyền `get`, `list`, `patch` Deployment trong namespace `catalog-prod`; không được tạo ClusterRoleBinding hoặc đọc Secret. Actor có token bot nhưng không có quyền cluster-admin.

**Actor C0:** người sở hữu token bot còn hiệu lực; điểm vào là Kubernetes API có thể kết nối. Quyền T0 dự kiến chỉ là các hành động được Role/RoleBinding của bot cho phép.

**Đường cần phân tích:** actor có thể sửa image của Deployment không; admission có giới hạn registry/digest và Pod settings không; Deployment có đang dùng service account nhiều quyền hơn bot không; có quyền đổi Pod spec sang tham chiếu service account khác không; policy nào ngăn việc vượt quyền gián tiếp? Cần kiểm tra khả năng đó bằng review chính sách và phép thử an toàn, không suy ra từ tên Role.

| Câu hỏi | Nếu câu trả lời là “Có” | Nếu là “Không” |
| --- | --- | --- |
| Bot được `patch deployments` trong namespace? | Đánh giá nguy cơ đổi image/Pod spec | Đường sửa Deployment qua bot không khả thi theo quyền hiện tại |
| Có admission hạn chế image và service account? | Có rào chắn bổ sung, phải kiểm chứng thực thi | Nguy cơ từ quyền `patch` có thể rộng hơn mong muốn |
| Có quyền đọc Secret trực tiếp? | Đánh giá phạm vi và credential có thể bị lộ | Không mặc định actor đọc được Secret; xem xét đường khác nếu có |
| Có audit log user/verb/object? | Có khả năng truy vết thay đổi trái phép | Cần bổ sung thu thập bằng chứng |

Kịch bản này minh họa sự khác biệt giữa **điểm truy cập ban đầu bằng credential hợp lệ nhưng bị lạm dụng** và **leo thang đặc quyền qua cấu hình hoặc quyền API quá rộng**.

## 9. Thu thập bằng chứng theo từng lớp

Để đánh giá quyền ban đầu và đường tiếp cận, nhóm thường cần các nguồn dưới đây. Chỉ thực hiện truy vấn trong môi trường và phạm vi được ủy quyền; tài liệu nên lưu tham chiếu hoặc kết quả đã che thông tin nhạy cảm, tránh đính kèm token/secret thực.

| Nguồn | Có thể xác minh điều gì | Điểm mù thường gặp |
| --- | --- | --- |
| Kiến trúc và inventory endpoint | Thành phần nào public, ai đi qua gateway, cổng và luồng mạng | Sơ đồ chưa cập nhật, shadow endpoint |
| Repo permissions / branch protection | Ai sửa code/workflow, ai merge và phát hành | Credential bot/integration có scope ngoài vai trò con người |
| CI job definition và runner policy | Job được chạy dưới danh tính nào, secret/permission gì, trigger nào | Runner thực tế dùng chung hoặc có quyền ngầm trên host |
| SBOM, provenance, image digest | Thành phần và nguồn gốc artefact, mối liên hệ build–release | SBOM thiếu thành phần, signer bị chiếm, policy không thực thi |
| Registry IAM và audit | Ai pull/push/delete, tag/digest thay đổi khi nào | Credential dùng chung gây khó quy trách nhiệm |
| Kubernetes RBAC và admission | Verb/resource/namespace được phép, yêu cầu Pod/image bị cấm | Quyền gián tiếp qua sửa workload, controller khác hay cloud IAM |
| PodSpec/node/runtime | UID, capabilities, token mount, volume, seccomp, host privileges | Cấu hình khai báo khác quyền thực tế, workload cũ chưa rollout |
| NetworkPolicy và CNI flow | Đường ingress/egress được phép và lưu lượng thực tế | CNI không enforce, mạng ngoài chính sách, DNS/metadata traffic |
| Cloud IAM và secret manager | Danh tính workload, trust policy, quyền tới tài nguyên ngoài cluster | Quyền kế thừa, credential tồn tại trong log/file, token hết hạn chậm |
| Audit/security telemetry | Actor đã thực hiện thao tác nào, cảnh báo nào xuất hiện | Thiếu log, clock lệch, retention ngắn, logging chỉ nằm trong Pod |

### 9.1. Kiểm tra quyền Kubernetes theo hướng an toàn

Trong môi trường đã được cấp quyền, có thể bắt đầu bằng những lệnh chỉ đọc để đối chiếu manifest với quyền khai báo:

```bash
# Liệt kê các danh tính và binding trong một namespace đã được phép kiểm tra
kubectl -n catalog-prod get serviceaccounts
kubectl -n catalog-prod get roles,rolebindings

# Quan sát thông tin cấu hình bảo mật của Pod trong phạm vi được cấp quyền
kubectl -n catalog-prod get pods -o yaml

# Kiểm tra quyền của CHÍNH danh tính hiện tại
kubectl auth can-i get secrets -n catalog-prod
kubectl auth can-i patch deployments -n catalog-prod

# Kiểm tra có namespace policy và network policy nào được khai báo
kubectl get namespace catalog-prod --show-labels
kubectl -n catalog-prod get networkpolicies
```

Để kiểm tra quyền của service account khác, người vận hành có thể dùng `kubectl auth can-i ... --as=system:serviceaccount:catalog-prod:<service-account>` nếu được cấp **quyền impersonate** cần thiết, hoặc dùng quy trình được platform team phê duyệt. Không coi lệnh trả về `yes/no` là bằng chứng toàn diện về mọi cách đạt quyền; cần xem cả RoleBinding/ClusterRoleBinding, admission và quyền phát sinh từ sửa resource.

### 9.2. Bộ bằng chứng tối thiểu cho một kịch bản

Mỗi kết luận nên có một đường kiểm chứng. Ví dụ một mục trong bảng rủi ro có thể ghi:

```yaml
scenario_id: IA-08
asset: catalog-prod deployment integrity
actor: compromised deployment bot token
initial_identity: deploy-bot
starting_access:
  action: patch
  resource: deployments
  namespace: catalog-prod
entry_point: Kubernetes API
preconditions:
  - token remains valid
  - API endpoint is reachable
evidence:
  - RBAC Role and RoleBinding snapshot
  - authorized access review result
  - admission policy review
confidence: assumed_pending_verification
owner: platform-security
next_action: verify effective patch scope and deployment admission
```

YAML này chỉ là **mẫu ghi nhận threat model**, không phải Kubernetes manifest để `kubectl apply`. Trường `confidence` ngăn việc trình bày giả định như một kết luận đã xác thực. Khi lưu hồ sơ cần thêm ngày kiểm tra, kết quả và liên kết đến bằng chứng đã bảo vệ thông tin nhạy cảm.

### 9.3. Phân biệt dấu vết truy cập, hành vi và tác động

- **Dấu vết truy cập:** lần đăng nhập CI/registry, request Kubernetes API, request đến endpoint public, việc cấp token.
- **Dấu vết foothold:** image bị push trái lịch, workflow bị sửa, workload chạy image bất ngờ, process mới xuất hiện trong container.
- **Dấu vết hậu quả:** database bị truy vấn bất thường, secret được đọc, egress ra đích lạ, dữ liệu bị thay đổi hoặc dịch vụ gián đoạn.

Một alert chỉ báo “có request lỗi 500” không chứng minh RCE; một request API Kubernetes thành công bằng token hợp lệ không chứng minh người sử dụng token có thẩm quyền nghiệp vụ. Phải kết hợp nhiều nguồn bằng chứng và mốc thời gian để kết luận.

## 10. Xếp ưu tiên kịch bản ban đầu theo rủi ro

Không phải actor nào cũng nguy hiểm như nhau. Một đường ít điều kiện, tiếp cận trực tiếp từ Internet, dẫn đến tài sản nhạy cảm và thiếu kiểm soát có thể đáng ưu tiên hơn đường chỉ khả thi khi nhiều người cùng có quyền admin. Cách đánh giá đơn giản:

1. **Khả năng tiếp cận:** công khai, cần tài khoản thường, hay cần credential đặc biệt?
2. **Điều kiện để có foothold:** phụ thuộc lỗ hổng chưa xác nhận, token bị lộ, hay một quyền đang được cấp thật?
3. **Quyền/ảnh hưởng sau foothold:** một process/namespace, nhiều workload, registry hay cloud account?
4. **Rào chắn ngăn chặn:** có và thực sự enforce không? Có tách quyền và sự phê duyệt độc lập không?
5. **Khả năng phát hiện và khôi phục:** có audit log, cảnh báo, revoke credential và artefact đã kiểm chứng không?
6. **Độ chắc chắn của thông tin:** chứng cứ hiện tại, giả định chưa test hay tình trạng unknown?

Có thể xếp hạng **Cao / Trung bình / Thấp / Cần xác minh** cho từng kịch bản. Nếu tổ chức dùng công thức định lượng, phải thống nhất thang đo, nguồn dữ liệu và cách xử lý uncertainty. Không nên nhân các con số tùy ý rồi coi điểm số là xác suất thực của một cuộc tấn công.

Ví dụ minh họa cách ưu tiên; các kết luận chỉ đúng với giả định trong bảng:

| Kịch bản | Giả định đã biết | Điều chưa rõ | Hướng xử lý sơ bộ |
| --- | --- | --- | --- |
| IA-06: CI token push production | Runner dùng credential ghi được repository production, không có admission verification | Credential có được phát cho job untrusted hay không | **Cao nếu giả định đúng**; tách quyền push, triển khai verification, xác minh CI secret scope |
| IA-01: API public | Endpoint public; chưa có bằng chứng lỗ hổng khai thác | Tính chất input và lỗ hổng ứng dụng | **Cần xác minh** bằng review/scan/test được phép; vẫn thực hiện hardening runtime |
| IA-09: Pod lấy Kubernetes token | Pod không automount token; chưa có quyền cloud được xác nhận | Workload identity/cloud permission | **Cần xác minh** quyền cloud và secret khác; không tự kết luận đã có token Kubernetes |

Nguyên tắc thực hành: giữ **giả định, bằng chứng, rủi ro và khuyến nghị** ở các cột riêng. Bằng cách đó người review có thể phản biện một giả định mà không cần viết lại toàn bộ mô hình.

## 11. Bài thực hành: lập mô hình actor và initial access cho dịch vụ đơn hàng

### 11.1. Bối cảnh giả định

Một hệ thống `orders-api` chạy trên Kubernetes namespace `orders-prod`. Người dùng truy cập qua HTTPS ingress; dịch vụ đọc/ghi cơ sở dữ liệu đơn hàng và có một tác vụ bất đồng bộ. Image được xây từ Git qua CI runner, push đến private registry rồi triển khai qua GitOps. Nhóm đang cân nhắc triển khai scan image, SBOM, ký artefact, hạn chế quyền Pod, NetworkPolicy và giám sát runtime.

Thông tin ban đầu được cung cấp cho học viên:

- API có endpoint đăng nhập và endpoint tạo đơn hàng. Một số endpoint cho phép người dùng đã đăng nhập truy vấn đơn của mình.
- CI có hai workflow `pull-request-check` và `release`. Chưa có bản đồ quyền và secret scope của hai workflow.
- Registry có repository `orders/staging` và `orders/production`. Chưa xác minh liệu token CI có quyền ghi cả hai hay không.
- Deployment dùng service account `orders-api`; chưa kiểm tra quyền Kubernetes/cloud IAM và token mount.
- Pod cần kết nối database và DNS; chưa xác minh chính sách egress thực tế hoặc CNI enforcement.
- Nhóm lưu access log và audit Kubernetes; chưa biết có registry audit log và runtime event forwarding hay không.

**Không được tự suy diễn**: API đang có RCE, token CI đã bị lộ, service account được cấp `cluster-admin` hoặc Internet truy cập được Kubernetes API. Những điều đó chỉ được đưa thành giả thuyết khi có dấu hiệu/điều kiện phù hợp.

### 11.2. Nhiệm vụ

1. Chọn ít nhất **bốn actor profile** có vị trí xuất phát khác nhau: anonymous client, app user, CI-related actor, một danh tính Kubernetes hoặc cloud; ghi rõ quyền T0 của từng actor.
2. Vẽ sơ đồ trust boundaries từ Internet, Git, CI, registry, GitOps, Kubernetes runtime tới database và secret manager.
3. Xây dựng ít nhất **sáu giả thuyết initial access** có `entry point`, `precondition`, `first foothold` và hậu quả nếu lớp tiếp theo không chặn.
4. Chọn hai kịch bản ưu tiên, mỗi kịch bản mô tả **ít nhất ba bước nối tiếp** từ quyền khởi đầu tới tài sản, nêu rõ bước nào đã xác nhận, bước nào chưa xác nhận.
5. Đề xuất biện pháp ngăn chặn/phát hiện cho từng trust boundary và phép thử xác minh không gây ảnh hưởng môi trường thật.
6. Lập danh sách câu hỏi gửi cho owner của Git/CI, registry, platform, ứng dụng và cloud IAM; mỗi câu hỏi phải giúp quyết định một giả định cụ thể.

### 11.3. Mẫu worksheet có thể sử dụng ngay

| ID | Actor / quyền T0 | Entry point | Điều kiện cần | Foothold đầu tiên | Đường tới asset | Kiểm soát hiện có | Bằng chứng / owner | Ưu tiên |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| IA-EX-01 | Anonymous HTTP client; chỉ gửi request | `orders-api` public endpoint | Có lỗi ứng dụng khai thác được | Process API hoặc đọc dữ liệu trái phép | Credential/DB theo quyền process | Chưa xác minh | App team: review auth/input, Pod config | Cần xác minh |
| IA-EX-02 | CI job actor; quyền chưa xác minh | Workflow release → registry | Có thể sử dụng credential push production | Image production bị thay | GitOps/admission → Pod | Chưa xác minh | CI owner + registry owner | Cần xác minh |
| IA-EX-03 | Holder của token `orders-api` nếu token tồn tại | Kubernetes API | Token mount và RBAC cho phép hành động | Truy cập resource theo RBAC | Secret/Pod khác nếu có quyền | Chưa xác minh | Platform: SA, RBAC, mount, audit | Cần xác minh |

Worksheet có thể mở rộng các trường về mức độ tin cậy, ngày xác minh và tài liệu bằng chứng. Những ô `Chưa xác minh` là công việc tiếp theo, không phải kết luận lỗi.

### 11.4. Ví dụ một kết quả phân tích đã diễn giải

**Giả thuyết IA-EX-02:** Nếu job `pull-request-check` có khả năng sử dụng credential có quyền push `orders/production`, một contributor điều khiển build input có thể tác động artefact mà production deploy. Đây là một chuỗi có hai điều kiện độc lập: (i) nội dung/command không đáng tin có thể được chạy trong job sở hữu credential; (ii) môi trường triển khai chấp nhận image bị tác động. Cần xác minh cả hai điều kiện qua workflow permission, secret injection policy, registry ACL và admission verification.

**Bằng chứng có thể bác bỏ hoặc giới hạn giả thuyết:** PR từ người không tin cậy chạy trong runner riêng, không nhận secret nhạy cảm; token job chỉ có quyền đọc và registry production chỉ cho phép push bởi release identity; admission yêu cầu image có provenance từ release workflow được phép. Khi đó đường vào production đã bị chặn ở nhiều lớp, dù vẫn nên giám sát build và registry.

**Bằng chứng làm tăng mức ưu tiên:** cùng một token có thể push staging và production, workflow không kiểm soát nguồn input, tag deployment mutable và không kiểm tra chữ ký. Một phần trong số này có thể dẫn đến rủi ro cao; vẫn cần kiểm chứng phạm vi credential thật thay vì chỉ nhìn tên job.

### 11.5. Tiêu chí đánh giá bài thực hành

| Tiêu chí | Đạt yêu cầu khi |
| --- | --- |
| Actor | Có danh tính, vị trí, quyền T0 và giới hạn quyền; không chỉ liệt kê “hacker” |
| Entry point | Mỗi đường vào gắn đúng interface/ranh giới tin cậy; chỉ ra điều kiện cần |
| Chuỗi tấn công | Phân biệt initial access, leo thang, di chuyển ngang và tác động cuối |
| Bằng chứng | Mọi giả định chính có nguồn kiểm tra, owner và độ chắc chắn |
| Phòng vệ | Có ngăn chặn, phát hiện và cách thử enforcement phù hợp cho từng kịch bản ưu tiên |
| Giá trị thực tế | Kết quả tạo ra được backlog hành động cụ thể về CI, registry, IAM, Pod hoặc network |

## 12. Những lỗi tư duy thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Bắt đầu bằng “attacker là cluster-admin” | Mô hình bỏ qua đường truy cập thực tế và đánh giá sai ưu tiên | Bắt đầu từ quyền T0 có thể kiểm chứng của từng actor |
| Đồng nhất entry point với xâm nhập thành công | Tạo kết luận sai rằng endpoint public mặc nhiên có RCE | Viết riêng điều kiện khai thác và kết quả foothold |
| Chỉ xem xét actor từ Internet | Bỏ qua pipeline, dependency, registry, nhân sự và tích hợp | Liệt kê actor ở mọi trust boundary trong chuỗi cung ứng và runtime |
| Nhầm image đã ký với image không có mã độc | Bỏ qua khả năng nguồn ký, builder hoặc mã nguồn bị ảnh hưởng | Kiểm tra build provenance, signer trust và admission policy |
| Nhầm Pod có service account với quyền API rộng | Phóng đại rủi ro mà chưa kiểm tra token mount và RBAC | Xác minh token, verb/resource/namespace và cloud identity |
| Cho rằng NetworkPolicy tồn tại thì chắc chắn enforce | Đánh giá thấp khả năng di chuyển ngang hoặc egress | Xác minh CNI, allow policy hợp nhất và kiểm thử luồng thực tế |
| Viết “có thể truy cập mọi Secret” từ một quyền chưa xác minh | Tạo đường tấn công không có bằng chứng | Ghi RBAC trực tiếp, quyền phát sinh và kết quả kiểm chứng riêng |
| Chỉ liệt kê tool scan / alert | Không trả lời ai vào được đâu, qua điều kiện nào | Kết nối actor → entry → foothold → tài sản → kiểm soát |
| Không ghi trạng thái giả định | Threat model nhanh chóng lỗi thời hoặc khó review | Dùng `Confirmed / Assumed / Unknown`, ngày và owner |
| Không xem quyền cloud ngoài cluster | Bỏ sót quyền mà Pod có qua workload identity hoặc metadata | Lập bản đồ RBAC Kubernetes **và** cloud IAM cho workload |

## 13. Checklist trước khi hoàn tất mô hình truy cập ban đầu

- [ ] Đã chốt phạm vi, môi trường, tài sản và trust boundaries cần phân tích.
- [ ] Có danh sách endpoint public, nguồn code, runner, registry, deploy controller, cluster API và danh tính cloud áp dụng cho hệ thống.
- [ ] Mỗi actor có vị trí xuất phát, danh tính, hành động/resource được phép, giới hạn thời gian/phạm vi và độ chắc chắn.
- [ ] Từng initial-access hypothesis nêu rõ interface, điều kiện cần, kết quả foothold đầu tiên và bằng chứng.
- [ ] Không đồng nhất RCE trong container với root/host admin và không tự suy diễn service account token có quyền quản trị.
- [ ] Đã xem xét đường vào từ ứng dụng, SCM/dependency, CI, registry, Kubernetes API, workload identity và node phù hợp thực tế.
- [ ] Có ít nhất một lớp ngăn chặn và một nguồn phát hiện cho các kịch bản quan trọng; đã đánh dấu lớp nào chưa được kiểm thử thực thi.
- [ ] Đã phân biệt kết luận có chứng cứ với giả định; mỗi mục chưa rõ có owner và bước xác minh.
- [ ] Các đường ưu tiên có hành động cụ thể: sửa phân quyền, giảm quyền runtime, bảo vệ image, hạn chế mạng, tăng quan sát hoặc chuẩn bị ứng phó.
- [ ] Có lịch cập nhật mô hình khi đổi quyền CI/registry, service account, kiến trúc mạng, source dependency hoặc cơ chế triển khai.

## Kết luận

Nhận diện đối tượng tấn công và quyền truy cập ban đầu là quá trình **xác định điểm xuất phát có thật, quyền T0 cụ thể và điều kiện vượt qua từng ranh giới tin cậy**. Với bảo mật container, các điểm xuất phát trải dài từ request HTTP đến dependency, CI runner, registry, Kubernetes API, Pod identity và node. Mô hình tốt phải chỉ ra được **actor nào có thể vào đâu, từ đó làm được gì, điều gì còn chưa biết và kiểm soát nào ngăn chặn hoặc phát hiện hành vi vượt quyền**. Kết quả này giúp nhóm `DEVSECOPS_CONTAINER_SECURITY` ưu tiên đúng nơi cần hardening image, quét lỗ hổng, bảo vệ SBOM/registry, giới hạn Linux/Kubernetes permissions, secrets, runtime monitoring và chuẩn bị ứng phó sự cố.
