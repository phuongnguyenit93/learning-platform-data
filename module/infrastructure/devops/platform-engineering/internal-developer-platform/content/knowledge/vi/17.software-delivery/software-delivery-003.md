# Quản lý registry, quyền xuất bản và quyền tải artifact

Trong quy trình phân phối phần mềm, mã nguồn được biên dịch, đóng gói và kiểm tra để tạo ra artifact có thể triển khai hoặc tái sử dụng. Artifact có thể là container image, package, thư viện, binary, chart, bundle frontend, file cấu hình đã đóng gói hoặc một thành phần phát hành khác. Các artifact cần được lưu trữ, định danh, kiểm soát truy cập và phân phối một cách đáng tin cậy.

Artifact registry là dịch vụ lưu trữ và phân phối những đầu ra này. Trong Internal Developer Platform (IDP), registry thường được tích hợp với source control, CI/CD, môi trường triển khai, service catalog và hệ thống bảo mật. Nhóm phát triển xuất bản artifact sau khi pipeline hoàn tất các kiểm tra; hệ thống triển khai tải đúng artifact đã được xác minh để đưa vào môi trường đích.

Trong `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, quản lý registry không chỉ là tạo một nơi để push và pull. Nền tảng cần xác định ai được xuất bản, ai được tải, artifact thuộc dịch vụ nào, cách bảo vệ artifact khỏi bị ghi đè, cách chứng minh nguồn gốc và cách thu hồi hoặc lưu giữ theo vòng đời. Bài học này tập trung vào thiết kế registry, quyền xuất bản và quyền tải artifact trong một quy trình phân phối có kiểm soát.

## 1. Artifact và artifact registry

Artifact là đầu ra được tạo từ một quy trình build, package hoặc phát hành. Nó có thể chứa mã thực thi, thư viện, nội dung tĩnh, cấu hình hoặc metadata cần thiết để triển khai một phần mềm.

Một số loại artifact phổ biến:

| Loại | Ví dụ | Registry hoặc định dạng thường gặp |
|---|---|---|
| Container image | Image của `invoice-api` | OCI/Docker registry |
| Package | Thư viện Java, .NET, Python, npm | Maven, NuGet, PyPI, npm-compatible registry |
| Binary | CLI, executable, installer | Generic artifact repository hoặc release storage |
| Helm chart | Chart triển khai ứng dụng Kubernetes | OCI registry hoặc chart repository |
| Frontend bundle | JavaScript/CSS đã build | Package registry hoặc object storage phân phối có kiểm soát |
| IaC module | Module Terraform hoặc bundle cấu hình | Module registry hoặc generic repository |
| SBOM và provenance | Danh sách thành phần, bằng chứng build | OCI referrer, attestation store hoặc generic repository |

Registry cung cấp một hoặc nhiều chức năng:

- Lưu artifact theo repository, package name, version hoặc digest.
- Hỗ trợ upload/push và download/pull theo giao thức phù hợp.
- Xác thực danh tính và phân quyền theo repository hoặc namespace.
- Quản lý metadata, tag, version, digest và trạng thái phát hành.
- Tích hợp với CI/CD, scanner, signing service và deployment platform.
- Áp dụng retention, replication, cleanup và audit.
- Cung cấp bằng chứng về nguồn gốc và tính toàn vẹn của artifact.

Registry khác với source control. Repository mã nguồn lưu lịch sử thay đổi của code; artifact registry lưu đầu ra đã được đóng gói và định danh. Một artifact có thể được tạo từ một commit cụ thể, nhưng không nên xem artifact và source repository là cùng một đối tượng.

## 2. Vai trò của registry trong IDP

IDP có thể cung cấp registry như một dịch vụ nền tảng để các nhóm không phải tự triển khai và quản lý từng hệ thống lưu trữ artifact. Nền tảng cung cấp quy ước tên, namespace, quyền mặc định, endpoint, hướng dẫn sử dụng và tích hợp pipeline.

Một luồng phân phối điển hình:

1. Lập trình viên thay đổi mã nguồn và mở pull request.
2. CI kiểm tra, build và tạo artifact.
3. Pipeline gắn metadata như service ID, commit SHA, version và build ID.
4. Artifact được kiểm tra policy, quét lỗ hổng và ký hoặc tạo attestation theo yêu cầu.
5. Pipeline có quyền publish đẩy artifact vào repository tương ứng.
6. Deployment workflow xác minh artifact và tải bằng digest đã chọn.
7. Runtime triển khai artifact vào môi trường được phép.
8. Registry giữ lịch sử, audit và metadata để hỗ trợ điều tra hoặc rollback.

Registry là một phần của chuỗi cung ứng phần mềm. Nếu quyền publish quá rộng, một người hoặc pipeline bị xâm nhập có thể thay thế artifact mà các môi trường tin cậy đang tải. Nếu quyền pull không được thiết kế đúng, workload không thể triển khai hoặc artifact nội bộ bị lộ. Vì vậy, push và pull cần được quản lý như hai quyền riêng.

## 3. Repository, namespace và ranh giới sở hữu

Registry thường tổ chức artifact theo namespace, project, repository hoặc package path. Cấu trúc này nên phản ánh ranh giới sở hữu và mục đích sử dụng.

Ví dụ:

```text
registry.internal/
  finance/
    invoice-api/
    invoice-worker/
  platform/
    base-images/
    deployment-tools/
  shared-libraries/
    logging-client/
```

Trong ví dụ, `finance/invoice-api` có thể thuộc `team-finance`; `platform/base-images` thuộc đội nền tảng; thư viện dùng chung có owner riêng và quy trình phát hành riêng. Cấu trúc thực tế có thể theo project, domain hoặc team, nhưng cần tránh tên không có owner hoặc không thể xác định nơi yêu cầu quyền.

### 3.1. Namespace và repository

Namespace thường là vùng tổ chức và phân quyền cấp cao. Repository là nơi chứa một artifact hoặc nhóm phiên bản cùng loại. Một namespace có thể có nhiều repository; mỗi repository có thể áp dụng quyền khác nhau.

Không nên giả định mọi registry đều có cùng mô hình. Một số hệ thống gán quyền theo project, một số theo repository, package, path hoặc scope token. IDP cần trừu tượng hóa khái niệm phù hợp nhưng vẫn ánh xạ chính xác tới quyền của registry backend.

### 3.2. Owner của artifact

Mỗi repository cần có owner chịu trách nhiệm về nội dung, version, retention và quyền publish. Owner thường là nhóm sở hữu dịch vụ hoặc nhóm duy trì thư viện. Đội nền tảng có thể vận hành registry nhưng không mặc nhiên sở hữu mọi artifact được lưu trong đó.

Metadata nên liên kết repository với service ID, owner team, source repository và loại artifact. Khi dịch vụ đổi owner hoặc bị retired, quyền và vòng đời repository cần được rà soát.

### 3.3. Tách môi trường bằng namespace hoặc policy

Artifact thường nên được promote giữa các môi trường bằng cùng một định danh bất biến, thay vì build lại một artifact khác cho production. Tuy nhiên, quyền triển khai và quyền truy cập registry có thể khác theo môi trường. Registry có thể dùng repository riêng cho snapshot, release và base image, hoặc dùng policy/tag để phân loại. Điều quan trọng là không để artifact chưa được xác minh trở thành đầu vào của production.

## 4. Phân biệt quyền publish và quyền pull

Quyền publish cho phép ghi artifact hoặc cập nhật metadata phát hành. Quyền pull cho phép đọc hoặc tải artifact. Hai quyền này có tác động bảo mật khác nhau và không nên gộp thành một quyền “registry access” chung.

| Quyền | Hành động thường bao gồm | Rủi ro nếu cấp quá rộng |
|---|---|---|
| Pull/read | Liệt kê, xem metadata, tải artifact | Lộ mã nội bộ, thư viện thương mại, binary hoặc thông tin nhạy cảm bị đóng gói nhầm |
| Push/write | Upload layer/package, tạo version, cập nhật tag hoặc metadata | Đưa artifact độc hại, ghi đè version, phát hành nhầm hoặc thay đổi đầu vào triển khai |
| Delete | Xóa artifact, tag, version hoặc repository | Làm hỏng build, deployment, rollback và khả năng tái lập |
| Admin | Tạo repository, quản lý policy, user, replication hoặc cấu hình registry | Mất kiểm soát toàn bộ chuỗi artifact và audit |

Một pipeline build có thể cần quyền push vào repository của chính dịch vụ nhưng không cần quyền delete hoặc admin. Một cluster runtime có thể chỉ cần pull artifact từ một tập repository được phép. Developer có thể đọc artifact của nhóm mình và một số thư viện dùng chung nhưng không nhất thiết có quyền publish vào repository của nhóm khác.

### 4.1. Ma trận quyền tham khảo

| Chủ thể | Repository của dịch vụ mình | Repository thư viện dùng chung | Base image được quản lý bởi platform |
|---|---|---|---|
| Developer trong team | Pull; push chỉ qua workflow được phép hoặc theo policy | Pull | Pull |
| CI job của dịch vụ | Push vào repository tương ứng | Không push nếu không phải owner | Pull |
| Deployment workload | Pull | Pull nếu artifact là dependency runtime | Pull |
| Team sở hữu thư viện | Pull và publish version thư viện | Push vào repository mình quản lý | Pull |
| Platform operator | Quản trị registry theo vai trò vận hành | Quản trị theo phạm vi được giao | Quản trị và publish base image |
| Anonymous/public consumer | Không có quyền mặc định | Chỉ đọc nếu được công bố công khai | Không có quyền mặc định |

Đây là ma trận minh họa. Tổ chức cần xác định quyền thực tế theo loại artifact, môi trường và policy. Đặc biệt, quyền publish của developer trực tiếp có thể được hạn chế để bảo đảm artifact phát hành phải đi qua pipeline có kiểm tra và bằng chứng.

## 5. Danh tính cho publish và pull

Registry cần xác thực người dùng và workload. Nên dùng danh tính cá nhân cho thao tác tương tác và workload identity cho CI/CD hoặc runtime.

### 5.1. Developer identity

Developer đăng nhập qua SSO hoặc cơ chế identity provider của tổ chức. Quyền pull và các thao tác quản trị được gắn với nhóm, role và repository. Nếu cho phép developer publish thủ công, cần xác định rõ trường hợp sử dụng và audit theo danh tính cá nhân.

Với artifact release hoặc production, có thể yêu cầu publish chỉ từ CI job được xác thực thay vì từ máy cá nhân. Điều này giúp bảo đảm artifact có build record, test result và provenance.

### 5.2. CI workload identity

CI job cần quyền push nên có identity riêng gắn với repository, workflow, branch hoặc environment. Token ngắn hạn qua OIDC federation hoặc credential broker được ưu tiên khi registry hỗ trợ. Nếu phải dùng robot account hoặc access token, giới hạn repository, scope, thời hạn và lưu trong secrets manager.

Không dùng một robot credential có quyền push vào mọi repository cho tất cả pipeline. Nếu một repository bị xâm nhập, credential chung có thể cho phép kẻ tấn công phát hành artifact giả cho nhiều dịch vụ.

### 5.3. Runtime pull identity

Kubernetes cluster, VM hoặc deployment agent cần quyền pull artifact để chạy workload. Runtime identity nên chỉ có quyền đọc các repository cần thiết. Không dùng credential publish của CI trong cluster chỉ để đơn giản hóa cấu hình.

Với Kubernetes, image pull secret hoặc cơ chế workload identity cần được quản lý theo namespace/service và rotate phù hợp. Nếu registry hỗ trợ token ngắn hạn, ưu tiên cấp token gần thời điểm pull và giới hạn audience/scope.

### 5.4. Tách build và deploy

Job build cần quyền push artifact; job deploy cần quyền pull và triển khai vào môi trường cụ thể. Không nên cấp cho mọi job quyền vừa publish artifact vừa thay đổi production. Tách quyền giúp giảm tác động nếu một bước pipeline bị xâm nhập.

## 6. Quy trình publish artifact

Publish nên được thực hiện qua một quy trình có thể kiểm chứng, không chỉ là lệnh upload.

```mermaid
flowchart TD
    A[Commit được chấp nhận] --> B[CI build artifact]
    B --> C[Test và kiểm tra chất lượng]
    C --> D[Quét dependency và artifact]
    D --> E[Tạo metadata, SBOM và provenance]
    E --> F[Kiểm tra policy phát hành]
    F -->|Không đạt| G[Chặn publish và báo lỗi]
    F -->|Đạt| H[Xác thực CI identity]
    H --> I[Publish vào repository được phép]
    I --> J[Ghi digest và build metadata]
    J --> K[Ký hoặc gắn attestation theo policy]
    K --> L[Cập nhật catalog và release record]
```

### 6.1. Định danh bản build

Mỗi artifact cần liên kết với thông tin đủ để xác định nó được tạo từ đâu: service ID, source repository, commit SHA, pipeline run, build ID, version và thời điểm build. Không nên chỉ dựa vào tên file hoặc tag có thể thay đổi.

### 6.2. Version và tag

Version package có thể theo Semantic Versioning hoặc quy ước riêng. Container image thường có tag như `1.4.2`, `main-<commit>` hoặc `build-123`. Tag thuận tiện cho con người nhưng có thể được di chuyển sang digest khác nếu registry cho phép.

Với triển khai production, nên tham chiếu artifact bằng digest bất biến như `sha256:...` hoặc một định danh version được registry bảo đảm không thể ghi đè. Tag có thể dùng để khám phá phiên bản, còn digest xác định nội dung chính xác.

### 6.3. Publish idempotent

Pipeline có thể retry sau timeout. Nếu registry đã nhận artifact nhưng client chưa nhận response, lần retry không nên tạo một release khác không rõ nguồn gốc hoặc ghi đè version đã tồn tại. Cần kiểm tra digest, version và trạng thái upload trước khi lặp thao tác.

### 6.4. Kiểm soát ghi đè

Registry nên có chính sách ngăn ghi đè release version hoặc tag quan trọng. Nếu cần phát hành bản sửa, tạo version mới hoặc digest mới và cập nhật release record. Việc tag `latest` thay đổi có thể được cho phép như alias, nhưng không nên dùng alias đó làm định danh duy nhất trong production.

## 7. Quy trình pull và tiêu thụ artifact

Pull là bước lấy artifact để kiểm thử, triển khai hoặc sử dụng làm dependency. Việc tải thành công không đồng nghĩa artifact đã được tin cậy.

Một luồng pull an toàn:

1. Consumer xác định artifact bằng repository và version/digest.
2. Runtime hoặc pipeline xác thực identity.
3. Registry kiểm tra quyền pull trên repository.
4. Client tải artifact và xác minh digest.
5. Policy kiểm tra chữ ký, provenance, SBOM hoặc trạng thái scan nếu được yêu cầu.
6. Artifact được đưa vào môi trường chạy hoặc build tiếp theo.
7. Hệ thống ghi nhận artifact digest, consumer và môi trường đã sử dụng.

### 7.1. Quyền pull theo nhu cầu

Một workload chỉ cần pull artifact mà nó triển khai. Không cấp quyền đọc toàn bộ registry nếu chỉ cần một vài repository. Với build dependency, có thể cho phép đọc namespace thư viện được phê duyệt.

### 7.2. Pull qua cache hoặc mirror

Cache và mirror có thể giảm độ trễ, tiết kiệm băng thông và tăng khả năng sẵn sàng. Tuy nhiên, chúng cần giữ nguyên digest, đồng bộ policy và không biến một artifact chưa được xác minh thành artifact tin cậy. Cache phải có cơ chế xác thực nguồn, kiểm soát truy cập và cập nhật trạng thái thu hồi.

### 7.3. Pull trong môi trường production

Production nên tải artifact đã được promote hoặc phê duyệt theo quy trình. Nên dùng digest đã được ghi nhận trong release manifest hoặc deployment record. Tránh resolve một tag mutable tại thời điểm deploy nếu cần tái lập chính xác phiên bản.

## 8. Tính bất biến và tính toàn vẹn của artifact

Tính bất biến (immutability) giúp bảo đảm artifact đã phát hành không âm thầm thay đổi nội dung. Đây là cơ sở để kiểm toán, rollback và tái lập deployment.

### 8.1. Digest

Digest là giá trị băm của nội dung artifact. Với cùng một thuật toán và cùng nội dung, digest xác định chính xác bytes hoặc manifest được băm. Nếu nội dung thay đổi, digest thay đổi với xác suất va chạm cực thấp khi dùng thuật toán phù hợp.

Digest giúp xác minh artifact tải về có đúng nội dung đã được tham chiếu. Nó không tự chứng minh ai đã tạo artifact hoặc artifact có an toàn hay không.

### 8.2. Immutable release

Registry có thể áp dụng quy tắc không ghi đè version release. Nếu cần sửa, publish version mới. Với container image, deploy bằng digest giúp tránh tag bị di chuyển sau khi đã phê duyệt.

### 8.3. Retention và deletion protection

Artifact đang được triển khai, được dùng làm dependency hoặc cần cho rollback không nên bị cleanup tự động. Policy retention cần xét version đang active, release được hỗ trợ, legal/audit retention và dung lượng lưu trữ.

Deletion protection có thể ngăn xóa nhầm repository hoặc version quan trọng. Quyền delete nên được tách khỏi quyền push và chỉ cấp cho vai trò quản trị hoặc workflow cleanup có policy rõ.

## 9. Provenance, SBOM và chữ ký

Digest xác minh nội dung, còn provenance và chữ ký giúp đánh giá nguồn gốc và tính xác thực.

### 9.1. Provenance

Provenance là bằng chứng mô tả artifact được tạo như thế nào: source repository, commit, builder, workflow, tham số build và các dependency liên quan. Nó giúp người tiêu thụ kiểm tra artifact có đến từ pipeline được tin cậy hay không.

Provenance cần được tạo bởi hệ thống build hoặc thành phần được tin cậy. Không nên chấp nhận một file metadata do bất kỳ người dùng nào tự upload rồi xem đó là bằng chứng đáng tin.

### 9.2. SBOM

Software Bill of Materials (SBOM) liệt kê thành phần phần mềm có trong artifact, bao gồm thư viện và phiên bản dependency theo định dạng phù hợp. SBOM hỗ trợ quản lý lỗ hổng, license và tác động khi một dependency gặp sự cố.

SBOM cần liên kết với digest artifact cụ thể. Nếu artifact được build lại hoặc dependency thay đổi, SBOM cũ không còn đại diện chính xác cho artifact mới.

### 9.3. Chữ ký artifact

Chữ ký số giúp xác minh artifact hoặc metadata được ký bởi một identity có thể tin cậy và nội dung chưa bị thay đổi sau khi ký. Signing key cần được bảo vệ; ưu tiên key management service hoặc signing service với workload identity thay vì lưu private key trong repository.

### 9.4. Attestation và policy verification

Attestation có thể ghi nhận kết quả kiểm tra, builder identity, provenance hoặc scan. Deployment policy có thể yêu cầu artifact có chữ ký hợp lệ, provenance từ pipeline được phê duyệt, SBOM và kết quả scan đáp ứng ngưỡng.

Không nên hiểu chữ ký hợp lệ là artifact an toàn tuyệt đối. Chữ ký chứng minh nguồn ký và tính toàn vẹn theo trust model; policy vẫn cần đánh giá nguồn build, nội dung và trạng thái bảo mật.

## 10. Quyền truy cập chi tiết và policy

Registry nên hỗ trợ quyền theo danh tính, repository và action. Mô hình phân quyền có thể kết hợp RBAC với thuộc tính như service ID, environment, repository path, branch hoặc pipeline identity.

### 10.1. Role gợi ý

| Role | Quyền điển hình | Chủ thể phù hợp |
|---|---|---|
| Reader | Xem metadata và pull artifact | Developer, runtime hoặc pipeline tiêu thụ |
| Publisher | Push artifact vào repository được giao | CI workload của dịch vụ hoặc owner thư viện |
| Maintainer | Quản lý version, metadata và một số cấu hình repository | Nhóm sở hữu artifact |
| Cleanup operator | Thực hiện cleanup theo retention policy | Workflow quản trị hoặc operator được giao |
| Registry administrator | Quản lý cấu hình, identity, policy và repository | Đội vận hành registry |

Không nhất thiết phải có đúng các role này. Cần ánh xạ tới khả năng thực tế của registry và tránh gộp quyền xóa hoặc quản trị vào role publish nếu không cần.

### 10.2. Policy theo môi trường

Có thể đặt quy tắc:

- Development pipeline được publish snapshot vào repository development.
- Release pipeline được publish version release sau khi test và scan đạt.
- Deployment staging được pull artifact đã build từ pipeline được tin cậy.
- Production chỉ pull digest đã được promote và có chữ ký/provenance đáp ứng policy.
- Không cho workload production push artifact vào registry.

### 10.3. Quyền delete và retention

Quyền delete có thể làm hỏng khả năng rollback và tái lập build. Nên tách khỏi push, áp dụng retention automation có kiểm thử và yêu cầu approval cho xóa release quan trọng. Nếu registry hỗ trợ soft delete hoặc recovery window, cần định nghĩa thời gian và người có thể phục hồi.

### 10.4. Public và private artifact

Artifact công khai cần quy trình publish riêng, kiểm tra license, secret, nội dung và quyền công bố. Không nên chuyển repository nội bộ thành public chỉ bằng cách thay một flag mà không có review. Public pull có thể không cần xác thực nhưng publish vẫn cần identity mạnh và audit.

## 11. Tích hợp registry với service catalog và golden path

Service catalog giúp liên kết artifact với dịch vụ và owner. Golden path tích hợp các bước tạo repository, build, publish, scan và deploy để nhóm không phải tự cấu hình mỗi lần.

Một bản ghi metadata có thể như sau:

```yaml
artifact:
  repository: registry.internal/finance/invoice-api
  kind: container-image
  owner_team: team-finance
  service_id: svc-invoice-api
  source_repository: scm.internal/finance/invoice-api
  publish_identity: ci-invoice-api
  pull_policy: approved-workloads
  immutability: release-tags
  retention_class: production-service
```

Đây là ví dụ minh họa, không phải schema bắt buộc. Catalog nên lưu tham chiếu, owner, loại artifact, nguồn và policy liên quan. Không lưu access token hoặc credential registry trong metadata.

### 11.1. Tạo repository khi bootstrap dịch vụ

Khi người dùng tạo dịch vụ từ template, IDP có thể tự tạo repository artifact, gắn owner và cấp publish permission cho CI identity. Developer không cần nhận một robot password có quyền toàn registry.

### 11.2. Publish từ pipeline

Golden path có thể tạo pipeline dùng chung để build, scan, tạo SBOM/provenance và publish. Các bước có thể được chuẩn hóa nhưng metadata và quyền phải được gắn với service cụ thể.

### 11.3. Promote artifact giữa môi trường

Promotion nên giữ nguyên digest của artifact đã kiểm tra. Thay đổi trạng thái phát hành hoặc quyền triển khai, không build lại một artifact khác chỉ vì chuyển môi trường. Nếu phải rebuild do cấu hình môi trường, cần ghi nhận artifact mới và bằng chứng tương ứng.

## 12. Bảo vệ registry và credential

Registry là tài sản quan trọng của chuỗi cung ứng. Cần bảo vệ control plane, dữ liệu artifact và credential truy cập.

- Dùng TLS cho client-registry communication.
- Ưu tiên SSO, workload identity hoặc token ngắn hạn.
- Giới hạn scope token theo repository và action.
- Không lưu credential trong Dockerfile, source code hoặc image layer.
- Không dùng một robot account có quyền push/pull toàn registry cho mọi workload.
- Rotate hoặc revoke credential khi pipeline, runner hoặc người dùng bị xâm nhập.
- Áp dụng network segmentation và private endpoint nếu phù hợp.
- Quét secret và lỗ hổng trong artifact theo policy.
- Bảo vệ signing key và trust root độc lập với registry storage.
- Ghi audit cho push, pull nhạy cảm, delete, permission change và admin action.
- Backup metadata, configuration và artifact theo yêu cầu phục hồi.

### 12.1. Không để secret trong image

Nếu secret được đưa vào image layer trong lúc build, xóa file ở layer sau không đảm bảo secret đã biến mất khỏi các layer trước. Khi phát hiện secret trong artifact, cần xem như credential đã lộ: revoke/rotate, xác định image và version bị ảnh hưởng, rồi build lại từ nguồn sạch.

### 12.2. Bảo vệ runner

CI runner có thể nhận quyền publish và tiếp xúc với signing service. Runner cần được cô lập giữa tenant không tin cậy, làm sạch workspace, giới hạn network egress và không để token tồn tại sau job. Workflow không tin cậy từ pull request bên ngoài không nên nhận credential publish release.

### 12.3. Audit và truy vết

Audit nên ghi subject, repository, action, artifact version/digest, pipeline run hoặc request ID, thời điểm, kết quả và nguồn identity. Không ghi secret hoặc token nguyên văn vào log.

## 13. Retention, replication và khả năng phục hồi

Registry cần chính sách lưu giữ phù hợp với vòng đời phần mềm. Xóa quá sớm có thể khiến rollback hoặc rebuild không thể thực hiện; giữ mọi artifact mãi mãi làm tăng chi phí và bề mặt rủi ro.

### 13.1. Retention theo loại artifact

Có thể phân loại:

- Snapshot hoặc development build: thời hạn ngắn, dọn tự động khi không còn tham chiếu.
- Release production: giữ theo thời hạn hỗ trợ và nhu cầu rollback.
- Base image hoặc dependency dùng chung: giữ phiên bản đang được sử dụng và phiên bản được hỗ trợ.
- SBOM, provenance và attestation: lưu theo yêu cầu audit và khả năng điều tra.
- Artifact đã bị thu hồi: giữ metadata trạng thái và bằng chứng theo policy, có thể ngăn pull mới.

### 13.2. Cleanup an toàn

Trước khi xóa artifact, kiểm tra nó có đang được deployment, manifest, dependency hoặc release record tham chiếu hay không. Cleanup policy cần hỗ trợ dry run, log các artifact dự kiến xóa, giới hạn phạm vi và cơ chế phục hồi nếu registry có hỗ trợ.

Không xóa artifact chỉ vì tag không còn được dùng nếu deployment thực tế tham chiếu digest. Ngược lại, tag mutable có thể trỏ tới digest khác, vì vậy inventory cần theo dõi digest được triển khai.

### 13.3. Replication và mirror

Replication có thể đồng bộ artifact giữa vùng hoặc registry để giảm latency và tăng availability. Cần xác minh digest sau đồng bộ, giữ metadata và policy, xác định độ trễ replication và cách xử lý artifact bị thu hồi.

### 13.4. Backup và restore

Kế hoạch phục hồi cần bao gồm artifact, metadata, quyền, cấu hình repository, signing trust và audit theo mức yêu cầu. Thử restore định kỳ để xác minh registry có thể phục hồi đúng digest và quan hệ. Chỉ backup metadata mà không có artifact bytes có thể không đủ để khôi phục khả năng deploy.

## 14. Thu hồi artifact và xử lý artifact bị xâm phạm

Một artifact có thể bị phát hiện có lỗ hổng nghiêm trọng, chứa secret, được build từ nguồn không tin cậy hoặc bị ký bởi identity đã bị xâm nhập. Khi đó cần có quy trình quarantine hoặc revoke.

Các bước xử lý:

1. Xác định repository, version và digest bị ảnh hưởng.
2. Xác minh nguồn phát hiện và mức độ tin cậy của cảnh báo.
3. Đánh dấu artifact không được promote hoặc pull mới theo policy.
4. Xác định dịch vụ, môi trường và deployment đang dùng digest đó.
5. Thông báo owner và đội vận hành liên quan.
6. Build hoặc phát hành artifact thay thế từ nguồn đã xác minh.
7. Cập nhật deployment theo quy trình change phù hợp.
8. Thu hồi quyền hoặc credential nếu identity/signing key bị ảnh hưởng.
9. Giữ audit và bằng chứng theo retention policy.

Không nên xóa ngay artifact bị xâm phạm nếu nó cần cho điều tra hoặc xác định phạm vi ảnh hưởng. Có thể chặn pull mới và quarantine trước, sau đó quyết định lưu giữ hoặc xóa theo quy trình.

## 15. Xử lý lỗi thường gặp

### 15.1. CI push bị từ chối

Kiểm tra identity của job, token expiry, audience, repository path, scope và quyền push. Xác nhận pipeline đang chạy từ branch/workflow được phép. Không khắc phục bằng cách cấp admin token toàn registry.

### 15.2. Runtime pull bị unauthorized

Kiểm tra runtime identity hoặc image pull credential, repository đúng, quyền pull, token expiry và network path. Phân biệt lỗi xác thực registry với lỗi không tìm thấy artifact.

### 15.3. Artifact tag tồn tại nhưng digest khác

Có thể tag đã bị di chuyển hoặc ghi đè. Kiểm tra audit, registry immutability policy và deployment record. Với production, dùng digest được ghi trong release manifest thay vì tag mutable.

### 15.4. Registry throttling hoặc không khả dụng

Kiểm tra rate limit, connection pool, network, storage và replication. Client có thể retry với backoff và jitter nhưng cần giới hạn để tránh khuếch đại tải. Không chuyển sang registry không tin cậy chỉ để bỏ qua kiểm tra nguồn.

### 15.5. Artifact bị cleanup nhưng vẫn cần rollback

Kiểm tra retention policy, deployment reference và release support window. Khôi phục từ replica hoặc backup nếu có; sau đó sửa policy để giữ artifact đang được triển khai hoặc còn trong thời hạn rollback.

## 16. Ví dụ xuyên suốt: publish và deploy `invoice-api`

Giả sử `team-finance` duy trì `invoice-api` và triển khai lên staging rồi production.

**Bootstrap.** Khi tạo dịch vụ từ golden path, IDP tạo repository `registry.internal/finance/invoice-api`, liên kết `svc-invoice-api` và gán owner `team-finance`. CI identity `ci-invoice-api` chỉ có quyền push vào repository này.

**Build.** Pull request được kiểm tra. Sau khi merge vào branch được bảo vệ, pipeline build image, chạy test, scan dependency và tạo SBOM/provenance. Build identity được xác minh qua federation hoặc token ngắn hạn.

**Publish.** Pipeline push image với version `1.8.0` và ghi digest. Registry áp dụng immutability cho release version. CI không có quyền delete hoặc quản trị repository.

**Deploy staging.** Deployment workflow xác minh provenance và policy, sau đó pull đúng digest. Runtime identity chỉ có quyền pull repository `finance/invoice-api`.

**Promote production.** Sau khi kiểm thử staging và approval theo policy, cùng digest được promote sang production. Pipeline không build lại image khác. Deployment record lưu digest, release, service ID và môi trường.

**Rollback.** Nếu bản phát hành mới gây lỗi, workflow có thể deploy digest của release trước đó còn trong retention. Không phụ thuộc vào tag `latest` có thể đã thay đổi.

**Thu hồi.** Khi một digest bị phát hiện có lỗ hổng nghiêm trọng, registry đánh dấu quarantine hoặc chặn promotion/pull mới. Catalog và deployment inventory giúp tìm môi trường đang sử dụng digest đó để lập kế hoạch thay thế.

## 17. Đo lường chất lượng registry và phân phối artifact

Nên đo cả trải nghiệm publish/pull, độ tin cậy, bảo mật và chi phí.

| Chỉ số | Ý nghĩa |
|---|---|
| Publish success rate | Tỷ lệ pipeline publish artifact thành công |
| Pull success rate | Tỷ lệ client/runtime tải artifact thành công |
| Publish/pull latency | Thời gian upload hoặc download theo kích thước và vùng |
| Unauthorized publish attempts | Số lần push bị từ chối do identity hoặc policy |
| Unauthorized pull attempts | Số lần pull bị từ chối theo repository hoặc scope |
| Immutable release coverage | Tỷ lệ release được bảo vệ khỏi ghi đè |
| Digest verification coverage | Tỷ lệ deployment xác minh digest trước khi sử dụng |
| Provenance/signature coverage | Tỷ lệ artifact thuộc phạm vi policy có bằng chứng nguồn gốc/chữ ký |
| Vulnerability policy compliance | Tỷ lệ artifact đáp ứng ngưỡng scan được định nghĩa |
| Artifact retention cost | Chi phí lưu trữ theo loại artifact và tuổi |
| Cleanup safety incidents | Số lần cleanup ảnh hưởng artifact còn được sử dụng |
| Registry availability | Độ sẵn sàng của registry và các endpoint cần thiết |

Phân tích theo repository, loại artifact, tenant và vùng. Ví dụ, publish success rate cao nhưng unauthorized publish attempts cũng tăng có thể cho thấy pipeline hoặc credential đang bị cấu hình sai. Pull latency tăng ở một vùng có thể chỉ ra vấn đề replication hoặc cache.

Không nên tối ưu dung lượng bằng cách xóa artifact đang được triển khai hoặc cần rollback. Retention cần cân bằng chi phí với khả năng phục hồi, audit và hỗ trợ release.

## 18. Những sai lầm thường gặp

**Gộp quyền push và pull.** Một runtime chỉ cần tải artifact nhưng có thể bị cấp quyền publish. Hãy tách action và scope.

**Dùng credential registry chung.** Một token có quyền trên nhiều repository làm tăng blast radius. Hãy dùng identity riêng cho pipeline, runtime và owner.

**Cho developer publish release trực tiếp mà không có kiểm soát.** Artifact có thể thiếu test, scan hoặc provenance. Hãy xác định quy trình publish release được tin cậy.

**Dùng tag mutable trong production.** Tag có thể trỏ tới nội dung khác sau này. Hãy deploy bằng digest hoặc version bất biến.

**Cho phép ghi đè release version.** Một artifact đã được kiểm tra có thể bị thay thế âm thầm. Hãy áp dụng immutability và phát hành version mới khi nội dung thay đổi.

**Coi digest là bằng chứng nguồn gốc.** Digest xác minh nội dung, không xác định ai tạo hoặc build như thế nào. Cần provenance và chữ ký theo policy.

**Lưu secret trong image.** Secret có thể còn trong layer hoặc cache. Hãy tránh đưa secret vào build context và rotate khi phát hiện lộ.

**Cleanup chỉ dựa trên tuổi artifact.** Artifact cũ có thể vẫn đang được deploy hoặc cần rollback. Hãy kiểm tra digest reference và retention class.

**Không liên kết registry với catalog.** Khó tìm owner, source và consumer khi cần thu hồi. Hãy liên kết repository, service ID và deployment inventory.

**Không kiểm thử restore.** Có backup nhưng không thể khôi phục artifact hoặc metadata khi registry gặp sự cố. Hãy thử restore và xác minh digest.

## 19. Danh sách kiểm tra thiết kế

- [ ] Mỗi namespace/repository có owner và service ID hoặc mục đích rõ.
- [ ] Loại artifact và giao thức registry được xác định.
- [ ] Quyền pull, push, delete và admin được tách biệt.
- [ ] Developer, CI workload và runtime dùng identity phù hợp.
- [ ] CI identity chỉ publish vào repository được giao.
- [ ] Runtime chỉ pull artifact cần cho workload.
- [ ] Credential có scope hẹp, thời hạn phù hợp và quy trình revoke/rotate.
- [ ] Release version có chính sách immutability.
- [ ] Deployment tham chiếu digest hoặc định danh bất biến.
- [ ] Artifact liên kết với source commit, build ID và service metadata.
- [ ] Provenance, SBOM, signature hoặc attestation được áp dụng theo policy.
- [ ] Pull workflow xác minh digest và bằng chứng cần thiết.
- [ ] Retention và cleanup kiểm tra deployment/dependency reference.
- [ ] Delete và quarantine có quyền, audit và quy trình riêng.
- [ ] Registry có replication, backup và restore được kiểm thử.
- [ ] Secret không xuất hiện trong image, source, log hoặc artifact metadata.
- [ ] Catalog và deployment inventory phản ánh artifact đang được sử dụng.
- [ ] Có metrics về publish/pull, access denial, integrity, availability và cost.

## 20. Bài tập áp dụng

Thiết kế registry cho ba loại artifact: container image của một dịch vụ, package thư viện dùng chung và base image do đội nền tảng quản lý. Xác định namespace/repository, owner, identity publish, identity pull, quyền delete và retention cho từng loại.

Sau đó mô tả pipeline publish một release: build, test, scan, SBOM/provenance, ký, push và ghi digest. Thiết kế quy trình để staging và production dùng cùng digest, đồng thời xác định cách xử lý nếu tag bị ghi đè hoặc artifact bị phát hiện có lỗ hổng nghiêm trọng. Cuối cùng, chọn ba chỉ số để đánh giá độ tin cậy và an toàn của registry.

## Kết luận

Artifact registry là một thành phần quan trọng trong chuỗi phân phối phần mềm của IDP. Nền tảng cần quản lý repository theo owner, tách quyền publish và pull, cấp danh tính riêng cho developer, CI và runtime, bảo vệ release khỏi ghi đè và liên kết artifact với source, build, digest cùng bằng chứng nguồn gốc. Khi retention, replication, cleanup, quarantine và audit được thiết kế theo vòng đời, các nhóm có thể xuất bản và tiêu thụ artifact nhanh chóng mà vẫn giữ được tính toàn vẹn, khả năng truy vết và độ tin cậy của quá trình triển khai.
