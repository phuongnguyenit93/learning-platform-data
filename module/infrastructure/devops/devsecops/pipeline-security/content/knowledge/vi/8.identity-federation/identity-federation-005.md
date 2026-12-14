# Kiểm tra nhánh, tag và ngữ cảnh thực thi khi ánh xạ quyền

Trong module `DEVSECOPS_PIPELINE_SECURITY`, liên kết danh tính (identity federation) cho phép workflow CI/CD nhận credential ngắn hạn từ cloud hoặc dịch vụ bên ngoài mà không phải lưu access key dài hạn trong repository. Cơ chế này chỉ an toàn khi hệ thống đích xác minh đúng danh tính của workflow và chỉ ánh xạ danh tính đó vào quyền phù hợp.

Một token OIDC có thể chứa thông tin về tổ chức, repository, branch hoặc tag, workflow, event, environment và lần chạy. Các thông tin này giúp hệ thống đích phân biệt một build từ branch đã bảo vệ với một job chạy từ pull request hoặc tag không được phép. Nếu trust policy chỉ kiểm tra repository hoặc một chuỗi `sub` quá rộng, nhiều workflow trong cùng repository có thể nhận cùng một role dù mức độ tin cậy khác nhau.

Bài học tập trung vào cách đánh giá branch, tag và ngữ cảnh thực thi trước khi ánh xạ quyền. Mục tiêu là ràng buộc danh tính theo nhiều thuộc tính có ý nghĩa, kiểm tra các đường chạy đặc biệt và bảo đảm quyền được cấp tại hệ thống đích tương ứng với đúng workflow, source revision, environment và mục đích.

## 1. Identity federation trong pipeline CI/CD

Với OIDC federation, workflow yêu cầu nhà cung cấp CI phát hành một identity token có chữ ký. Job gửi token đến cloud identity provider hoặc dịch vụ đích. Bên nhận xác minh chữ ký, issuer, audience và các claim, sau đó áp dụng trust policy để quyết định token có được đổi thành session hoặc role hay không.

```mermaid
sequenceDiagram
    participant W as CI workflow/job
    participant I as CI OIDC issuer
    participant C as Cloud identity provider
    participant R as Resource API
    W->>I: Yêu cầu OIDC token
    I-->>W: JWT có chữ ký và claims
    W->>C: Đổi token theo audience/role
    C->>C: Kiểm tra issuer, audience, subject và policy
    alt Danh tính phù hợp
        C-->>W: Session credential ngắn hạn
        W->>R: Gọi API trong phạm vi role
        R-->>W: Kết quả thao tác được phép
    else Danh tính không phù hợp
        C-->>W: Từ chối cấp credential
    end
```

Các thành phần cần phân biệt:

- **Issuer (`iss`):** hệ thống phát hành token. Bên nhận phải tin cậy đúng issuer và khóa ký của issuer đó.
- **Audience (`aud`):** dịch vụ hoặc mục đích mà token được phát hành cho. Audience giúp ngăn token dành cho một dịch vụ bị dùng ở dịch vụ khác.
- **Subject (`sub`):** định danh chủ thể theo quy ước của issuer. Subject có thể kết hợp repository, ref, pull request hoặc environment tùy event và cấu hình.
- **Claims:** các thuộc tính bổ sung như repository, repository ID, owner, ref, loại ref, event, workflow và environment. Chỉ sử dụng claim mà issuer thực sự phát hành và bên nhận có thể kiểm tra.
- **Trust policy:** điều kiện xác định danh tính nào được phép đổi token thành role/session.
- **Role/session policy:** tập quyền trên tài nguyên sau khi federation thành công. Trust policy quyết định ai được nhận quyền; role policy quyết định người nhận được làm gì.

Federation không tự động làm cho workflow an toàn. Nếu job có thể thực thi mã không tin cậy, bị chiếm runner hoặc nhận quyền quá rộng, nó vẫn có thể sử dụng session hợp lệ để gây thiệt hại. Vì vậy, cần kết hợp trust policy với quyền tối thiểu, runner isolation, review workflow, kiểm chứng artifact và audit.

## 2. Vì sao phải kiểm tra branch, tag và ngữ cảnh

Repository có thể chứa nhiều luồng thực thi với mức tin cậy khác nhau:

- Pull request từ fork chạy mã do contributor bên ngoài kiểm soát.
- Pull request nội bộ vẫn có thể chứa mã chưa được review hoặc đến từ tài khoản bị chiếm.
- Push vào branch tính năng thường phục vụ kiểm thử và không nên có quyền phát hành production.
- Push vào branch mặc định đã bảo vệ có thể được dùng để tạo ứng viên phát hành sau khi các kiểm tra bắt buộc đạt.
- Tag phát hành có thể kích hoạt publish/deploy nhưng cần kiểm soát người tạo, tính bất biến và commit đích.
- Workflow chạy thủ công có thể cho phép chọn ref hoặc input; người bấm nút và ref được chọn cần được xác minh.
- Workflow định kỳ hoặc workflow được gọi lại có thể chạy trong ngữ cảnh khác với một push thông thường.

Chỉ kiểm tra repository là chưa đủ nếu repository có cả job test và job deploy. Chỉ kiểm tra branch name cũng chưa đủ nếu tag hoặc event khác có thể kích hoạt workflow. Chỉ kiểm tra event cũng chưa đủ nếu workflow được tái sử dụng bởi caller không tin cậy.

Một quyết định cấp quyền nên xét tối thiểu bốn chiều:

1. **Nguồn mã:** repository, commit SHA, branch/tag hoặc pull request head/base.
2. **Nguồn kích hoạt:** event, actor, ref và điều kiện chạy.
3. **Danh tính workflow:** workflow file, reusable workflow, job hoặc environment đã được phê duyệt.
4. **Đích sử dụng:** audience, cloud account/project, role, namespace hoặc resource mà job cần truy cập.

## 3. Đọc và đánh giá claims từ OIDC token

Với GitHub Actions, token OIDC có thể cung cấp các claim hữu ích như `repository`, `repository_id`, `repository_owner`, `repository_owner_id`, `ref`, `ref_type`, `sha`, `event_name`, `actor`, `actor_id`, `workflow`, `workflow_ref`, `workflow_sha`, `job_workflow_ref`, `job_workflow_sha`, `environment` và `ref_protected`. Tập claim thực tế có thể thay đổi theo event, cách gọi workflow, cấu hình subject và phiên bản nền tảng.

Không nên giả định mọi claim đều có mặt trong mọi token. Trước khi viết trust policy, lấy token mẫu trong một môi trường thử nghiệm an toàn, kiểm tra tên claim và giá trị thực tế, rồi đối chiếu tài liệu của issuer và cloud provider. Không in token đầy đủ vào log; JWT có thể dùng được như bearer credential cho đến khi hết hạn.

| Claim/thuộc tính | Ý nghĩa | Cách sử dụng trong policy |
|---|---|---|
| `iss` | Issuer phát hành token | Chỉ tin cậy issuer đã cấu hình, không chấp nhận issuer tùy ý |
| `aud` | Dịch vụ nhận token | Yêu cầu audience riêng cho role hoặc dịch vụ cần truy cập |
| `sub` | Chủ thể theo định dạng của issuer | Ràng buộc repository cùng ref hoặc environment theo mẫu subject thực tế |
| `repository` | Tên owner/repository | Dùng để giới hạn repository; cân nhắc ID ổn định nếu provider hỗ trợ |
| `repository_id` | ID repository | Hạn chế rủi ro đổi tên hoặc chuyển repository làm thay đổi ý nghĩa tên |
| `repository_owner_id` | ID chủ sở hữu | Hỗ trợ xác minh tổ chức/owner ổn định khi tên hiển thị thay đổi |
| `ref` | Ref của lần chạy | So sánh chính xác full ref, ví dụ `refs/heads/main` hoặc `refs/tags/v2.4.1` |
| `ref_type` | Loại ref, thường là branch hoặc tag | Tránh nhầm branch và tag có tên tương tự |
| `sha` | Commit SHA của lần chạy | Liên kết lần chạy với source revision đã xác định |
| `event_name` | Sự kiện kích hoạt | Phân biệt push, pull request, workflow dispatch và các event khác |
| `workflow_ref` / `workflow_sha` | Vị trí và revision của workflow | Giới hạn workflow phát hành đã được review và pin |
| `job_workflow_ref` | Workflow tái sử dụng đang thực thi job, nếu có | Phân biệt caller với workflow trung tâm có quyền nhạy cảm |
| `environment` | Environment được job tham chiếu, nếu có | Giới hạn role theo environment có protection rule |
| `ref_protected` | Thông tin ref có protection rule/ruleset theo issuer | Là tín hiệu bổ sung; không thay thế kiểm tra ref cụ thể và policy release |

Claim chỉ đáng tin khi chữ ký token đã được xác minh và giá trị claim được ràng buộc trong trust policy. Không dùng `actor` hoặc `actor_id` một mình để cấp quyền production: danh tính người khởi tạo không chứng minh source, workflow và artifact đã được kiểm soát. Tương tự, `sha` xác định commit nhưng không tự chứng minh commit đã được review hoặc build tạo ra artifact đúng.

## 4. Hiểu subject theo branch, tag, pull request và environment

Định dạng `sub` phụ thuộc issuer và cấu hình. Với GitHub Actions, các subject mặc định thường có dạng sau:

| Ngữ cảnh | Dạng subject mặc định thường gặp | Điều cần lưu ý |
|---|---|---|
| Push branch | `repo:ORG/REPO:ref:refs/heads/BRANCH` | Ràng buộc full branch ref, không dùng prefix rộng |
| Push tag | `repo:ORG/REPO:ref:refs/tags/TAG` | Ràng buộc tag cụ thể và kiểm soát khả năng tạo/di chuyển tag |
| Pull request | `repo:ORG/REPO:pull_request` | Subject không đại diện một branch phát hành đã bảo vệ |
| Job gắn environment | `repo:ORG/REPO:environment:ENVIRONMENT` | Subject mặc định nhấn mạnh environment; không mặc nhiên ràng buộc branch trong chính chuỗi này |

Các mẫu trên là định dạng phổ biến của GitHub Actions, không phải quy ước chung cho mọi issuer. Subject có thể được tùy chỉnh và một số hệ thống có thể thay đổi định dạng. Policy phải dựa trên token thực tế và cấu hình hiện hành.

### Điểm quan trọng khi dùng environment

Khi job tham chiếu environment, subject mặc định của GitHub Actions có thể chứa tên environment thay cho ref. Nếu trust policy chỉ kiểm tra `sub` dạng `...:environment:production`, policy có thể nhận diện repository và environment nhưng chưa chắc đã giới hạn branch/tag được phép. Cần kiểm tra xem cloud provider có cho phép điều kiện bổ sung trên claim `ref`, `repository_id`, `workflow_ref` hoặc claim tùy chỉnh hay không; nếu có, ràng buộc chúng trong trust policy.

Nếu provider chỉ hỗ trợ một số claim nhất định, thiết kế subject tùy chỉnh hoặc tách role/environment theo cách provider có thể cưỡng chế. Không cho rằng biểu thức `if` trong workflow đủ bảo vệ cloud role: người sửa workflow có thể thay biểu thức, trong khi trust policy phía cloud là lớp quyết định cuối cùng.

### Không nhầm tên ref với loại ref

Branch `release/v2` và tag `release/v2` là hai ref khác nhau. So sánh `ref` chính xác và kiểm tra `ref_type` nếu issuer cung cấp. Không dùng điều kiện chuỗi như `startsWith(ref, 'refs/tags/v')` làm điều kiện duy nhất cho quyền phát hành; nó có thể chấp nhận tag không được phê duyệt hoặc tag giả dạng phiên bản.

## 5. Ánh xạ quyền cho branch

Branch thường phản ánh trạng thái phát triển và review của source. Mỗi nhóm branch nên có quyền riêng.

| Nhóm branch | Mức tin cậy | Quyền phù hợp |
|---|---|---|
| Branch pull request/fork | Không tin cậy | Chạy lint/test trong runner cô lập; không secret; token read-only |
| Branch feature | Đang phát triển | Build/test thử nghiệm; quyền ghi vào tài nguyên sandbox nếu cần |
| Branch release candidate | Có review theo quy trình release | Tạo artifact ứng viên, provenance và package thử nghiệm; chưa mặc nhiên có quyền production |
| Branch mặc định được bảo vệ | Đã qua điều kiện merge của repository | Build đáng tin cậy và có thể tạo artifact để promote sau khi gate đạt |
| Branch hotfix được bảo vệ | Luồng khẩn cấp có kiểm soát | Quyền release theo policy riêng, review và audit tăng cường |

### Bảo vệ branch tại source control

Trust policy cần đi cùng branch protection hoặc ruleset:

- Bắt buộc pull request và review độc lập cho branch mặc định và branch phát hành.
- Yêu cầu status check bắt buộc từ workflow bảo mật; không để người đóng góp tự tạo trạng thái giả hoặc bỏ qua check.
- Hạn chế force-push, xóa branch và bypass ruleset; ghi nhận các trường hợp bypass được phép.
- Bảo vệ thay đổi workflow, script build/deploy, policy, dependency lockfile và cấu hình runner bằng CODEOWNERS hoặc cơ chế tương đương.
- Rà soát quyền admin vì một số tài khoản quản trị có thể bypass quy tắc nếu policy cho phép.

### Ánh xạ role theo branch

Role build có thể chỉ đọc source và ghi artifact vào namespace ứng viên. Role deploy staging có thể chỉ truy cập staging. Role production cần điều kiện chặt hơn, ví dụ repository ID, full ref, workflow identity, environment và audience đã xác định. Tránh dùng một role duy nhất cho tất cả branch rồi dựa vào script để chọn tài nguyên.

Ví dụ logic trust policy:

```yaml
trusted_workload:
  issuer: https://token.actions.githubusercontent.com
  audience: payments-release
  repository_id: "123456789"
  ref_type: branch
  ref: refs/heads/main
  event_name: push
  workflow_ref: company/payments-api/.github/workflows/release.yml@refs/heads/main
permissions:
  resources:
    - staging/payments-api
  actions:
    - publish-release-candidate
```

Đây là mô tả policy trung lập, không phải cú pháp của AWS, Azure, Google Cloud hoặc GitHub. Cần chuyển từng điều kiện sang claim key và toán tử mà provider hỗ trợ. `repository_id` và `workflow_ref` chỉ được dùng nếu issuer phát hành claim và provider có thể kiểm tra nó.

## 6. Ánh xạ quyền cho tag phát hành

Tag thường được dùng để đánh dấu phiên bản phát hành. Tuy nhiên, tên tag chỉ là nhãn của một Git ref. Nếu người dùng có thể tạo, di chuyển hoặc xóa tag tùy ý, kẻ tấn công có thể kích hoạt workflow release với commit không được duyệt.

### Kiểm soát tag

- Dùng ruleset hoặc tag protection để giới hạn ai được tạo/xóa tag phát hành.
- Chặn force-update hoặc di chuyển tag sau khi phát hành nếu nền tảng hỗ trợ.
- Quy định định dạng tag, ví dụ `vMAJOR.MINOR.PATCH`, nhưng không xem regex là bằng chứng tin cậy.
- Kiểm tra tag trỏ tới commit nào và commit đó có nằm trong lịch sử branch đã được bảo vệ hay không.
- Nếu dùng annotated/signed tag, xác minh chữ ký với danh sách signer tin cậy và policy cụ thể. Chữ ký tag không thay thế kiểm soát quyền tạo tag hoặc kiểm tra source revision.
- Liên kết tag, commit SHA, artifact digest, provenance và release record trong audit.

### Kiểm tra ref và tag type

Với GitHub Actions, một job được kích hoạt bởi push tag thường có ref dạng `refs/tags/<name>` và `ref_type` là `tag`. Trust policy nên so sánh đúng full ref hoặc áp dụng quy tắc phiên bản có kiểm soát, đồng thời giới hạn repository, event, workflow và audience. Không dùng `github.ref_name` đơn lẻ vì nó bỏ phần phân biệt `refs/heads/` và `refs/tags/`.

Nếu cần cho phép một tập tag theo phiên bản, hãy xác định grammar chính xác và kiểm tra ở cả source control lẫn release process. Ví dụ, regex `^v[0-9]+\.[0-9]+\.[0-9]+$` chỉ xác minh hình dạng chuỗi; nó không chứng minh tag được tạo bởi người có quyền, trỏ tới commit đã duyệt hoặc không bị di chuyển sau đó.

### Tách quyền tạo tag và quyền deploy

Có thể cho phép release automation tạo tag sau khi gate đạt, nhưng job tạo tag không nhất thiết cần quyền deploy production. Job deploy nên nhận identity riêng, xác minh tag/commit và artifact digest, rồi mới dùng role ở environment đích. Tách các hành động này giúp thu hẹp phạm vi khi một bước bị xâm nhập.

## 7. Ánh xạ quyền theo event và ngữ cảnh thực thi

Branch và tag không mô tả đầy đủ ngữ cảnh. Cùng một ref có thể được chạy bởi event khác nhau; cùng một event có thể thực thi workflow trong ngữ cảnh quyền khác nhau.

| Event/ngữ cảnh | Đặc điểm | Hướng xử lý identity |
|---|---|---|
| `pull_request` từ fork | Source head do bên ngoài kiểm soát | Không cấp role publish/deploy; runner cô lập, không secret |
| `pull_request` nội bộ | Mã vẫn chưa merge và có thể chưa review | Quyền tối thiểu; chỉ cấp quyền thử nghiệm nếu cần |
| `push` lên branch feature | Source đang phát triển | Role build/test sandbox, không production |
| `push` lên branch mặc định | Có thể đã qua branch protection | Role build/release candidate theo điều kiện và gate |
| `push` tag phát hành | Tag có thể tạo workflow release | Xác minh tag policy, commit, workflow và provenance |
| `workflow_dispatch` | Người dùng có thể chọn ref và input | Kiểm tra actor, ref thực tế, input allowlist và approval |
| `schedule` | Chạy tự động theo lịch trên ref mặc định của workflow | Giới hạn workflow, ref và audience; không mặc nhiên coi lịch chạy là tin cậy |
| `workflow_call` | Workflow được gọi bởi workflow khác | Kiểm tra caller và reusable workflow identity; giới hạn secret và permission |
| `repository_dispatch` | Payload có thể do integration gửi | Xác thực nguồn integration, schema và allowlist; không tin payload tự khai báo actor |
| `merge_group` | Chạy kiểm tra cho merge queue | Cấu hình status check và ref theo semantics của nền tảng; không cấp release role chỉ vì event này |

### Pull request và `pull_request_target`

`pull_request_target` chạy trong ngữ cảnh của repository đích và có thể có quyền/secret cao hơn `pull_request`. Nếu workflow dùng event này để phản hồi pull request, không checkout rồi thực thi script, action hoặc dependency do pull request cung cấp trong job đặc quyền. Metadata của pull request vẫn là dữ liệu không tin cậy và cần truyền an toàn.

### Workflow dispatch

Người dùng có thể chạy workflow thủ công trên một ref được chọn. Việc người dùng có quyền bấm nút không chứng minh ref đó được phép phát hành. Cần kiểm tra actor/identity, repository, full ref, environment, input và approval. Role production ở cloud phải từ chối token đến từ ref hoặc workflow không nằm trong allowlist, kể cả khi workflow có điều kiện `if` sai.

### Workflow tái sử dụng

Khi workflow A gọi reusable workflow B, cần xác định danh tính nào được thể hiện trong token: caller, workflow đang chạy hay reusable workflow. Với GitHub Actions, `job_workflow_ref` và `job_workflow_sha` có thể giúp nhận diện reusable workflow trong ngữ cảnh hỗ trợ. Kiểm tra claims thực tế và ràng buộc đúng workflow được review; không chỉ tin repository caller. Pin reusable workflow vào commit SHA hoặc ref bất biến và truyền secret tường minh.

## 8. Ràng buộc workflow identity và environment

Một repository có thể chứa workflow kiểm thử, workflow tạo provenance và workflow triển khai. Nếu cả ba dùng cùng role chỉ dựa vào repository/ref, một workflow ít tin cậy có thể nhận quyền của workflow phát hành.

Nên ràng buộc thêm:

- Đường dẫn workflow và revision của workflow (`workflow_ref`, `workflow_sha`) nếu issuer/provider hỗ trợ.
- Reusable workflow identity (`job_workflow_ref`, `job_workflow_sha`) nếu workflow trung tâm là thành phần được phê duyệt.
- Environment cụ thể, chẳng hạn `staging` hoặc `production`.
- Event phù hợp, chẳng hạn `push` hoặc tag release được bảo vệ.
- Ref hoặc branch cụ thể và trạng thái protection nếu claim có sẵn.
- Audience riêng cho từng loại role hoặc dịch vụ.

Environment protection cần được cấu hình ở nền tảng CI, gồm branch/tag được phép, reviewer bắt buộc, thời gian chờ hoặc quy tắc triển khai khi phù hợp. Cloud trust policy phải kiểm tra environment claim nếu cần phân biệt role theo môi trường. Nếu subject mặc định chuyển sang `environment:NAME`, cần bảo đảm branch/ref vẫn được ràng buộc ở một claim mà provider thực sự kiểm tra được.

Không đặt tên environment theo dữ liệu tự do từ input. Dùng giá trị cố định trong workflow và mapping rõ ràng. Một chuỗi `production` trong input không được tự tạo quyền production.

## 9. Thiết kế trust policy theo nhiều lớp

Một trust policy vững chắc thường kết hợp các điều kiện sau:

1. Issuer chính xác, có kiểm tra chữ ký và metadata khóa công khai theo chuẩn OIDC.
2. Audience riêng cho dịch vụ/role cần truy cập.
3. Repository và owner được xác định; ưu tiên ID ổn định khi provider hỗ trợ.
4. Ref chính xác, gồm loại ref và full ref; tránh wildcard không cần thiết.
5. Event được phép và workflow identity đã được review.
6. Environment có protection rule khi role gắn với môi trường.
7. Thời hạn token/session ngắn, role scope nhỏ và resource policy giới hạn hành động.

Ví dụ pseudo-policy cho role deploy production:

```yaml
federation:
  issuer: trusted-ci-issuer
  audience: payments-production-deploy
  subject:
    repository_id: "123456789"
    repository_owner_id: "987654321"
    ref_type: branch
    ref: refs/heads/main
    event_name: push
    workflow_ref: company/payments-api/.github/workflows/release.yml@refs/heads/main
    environment: production
session:
  duration: short-lived
  role: payments-production-deployer
permissions:
  resources:
    - production/payments-api
  actions:
    - deploy
    - read-deployment-status
```

Pseudo-policy trên minh họa các thuộc tính cần kiểm tra. Không copy nguyên khối vào provider cụ thể. Cần xác minh claim nào được provider hỗ trợ trong trust relationship, claim nào chỉ có thể kiểm tra trong workflow và claim nào phải được kiểm tra ở API đích. Nếu provider chỉ hỗ trợ `aud` và `sub`, subject phải được cấu hình sao cho đủ chặt; không giả định mọi custom claim đều có thể dùng làm condition.

### Tránh wildcard rộng

Các điều kiện như `repo:company/*`, `refs/heads/*`, `refs/tags/v*` hoặc `environment:*` có thể cấp role cho nhiều repository, branch, tag hoặc environment ngoài mục đích. Nếu cần pattern, hãy giải thích phạm vi, giới hạn bằng owner/repository ID và kiểm thử các chuỗi gần giống để xác nhận không có đường ngoài ý muốn.

### Tách role theo nhiệm vụ

Thường nên có role riêng cho:

- Build/test không cần ghi vào registry.
- Publish artifact vào namespace cụ thể.
- Tạo attestation/provenance cho artifact đã xác định.
- Deploy staging.
- Deploy production.

Mỗi role có audience, trust condition, thời hạn và resource scope riêng. Không dùng role production để tiện cho mọi job trong repository.

## 10. Những lỗi thường gặp khi ánh xạ danh tính

| Lỗi cấu hình | Rủi ro | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra repository | Mọi workflow trong repository có thể nhận cùng role | Ràng buộc ref, event, workflow và environment |
| Chỉ kiểm tra tên branch | Nhầm branch/tag hoặc bỏ qua repository/event | Kiểm tra full ref, ref type, repository ID và event |
| Dùng wildcard branch quá rộng | Branch thử nghiệm có thể nhận quyền release | Chỉ cho phép full ref hoặc pattern có giới hạn rõ |
| Tin subject environment mà không kiểm tra ref | Job ở environment production từ branch không mong muốn có thể khớp subject | Kiểm tra claim ref riêng hoặc tùy chỉnh subject theo khả năng provider |
| Cho phép mọi tag bắt đầu bằng `v` | Tag không được phê duyệt có thể yêu cầu role release | Tag protection, grammar, signer policy, commit và provenance |
| Bỏ qua event | Pull request hoặc manual dispatch có thể nhận role từ cùng ref | Ràng buộc event và kiểm tra ngữ cảnh token |
| Tin actor hoặc label | Metadata/actor không chứng minh source đã được duyệt | Dùng branch protection, approval record và identity provider |
| Không ràng buộc reusable workflow | Caller có thể dùng workflow khác với quyền nhạy cảm | Pin workflow, kiểm tra workflow identity và caller |
| Dùng cùng audience cho mọi role | Token có thể bị tái sử dụng giữa các dịch vụ | Audience riêng và trust policy tách biệt |
| Role có quyền quản trị rộng | Token hợp lệ vẫn có thể gây thiệt hại lớn | Resource-level scope và hành động tối thiểu |
| Không kiểm tra token thực tế | Policy dựa trên claim không có hoặc khác định dạng | Lấy token thử nghiệm, kiểm tra claims và xác minh với provider |

## 11. Kiểm thử trust policy trước khi cấp quyền thật

Mỗi policy cần có test cho trường hợp được phép và bị từ chối. Dùng sandbox account/project và role không nhạy cảm trước khi bật production.

| Tình huống | Kết quả mong đợi |
|---|---|
| Push từ repository đúng, branch `main` được bảo vệ, workflow release đã pin | Có thể nhận role build/release đúng scope sau khi gate đạt |
| Push từ branch feature | Không nhận role production |
| Pull request từ fork | Không nhận role publish/deploy |
| Pull request nội bộ chưa merge | Chỉ nhận quyền kiểm thử tối thiểu |
| Tag release đúng định dạng nhưng do actor không có quyền tạo | Bị từ chối theo tag protection và policy |
| Tag trỏ tới commit không nằm trong lịch sử release đã duyệt | Bị từ chối |
| Tag bị di chuyển sau khi tạo release record | Digest/commit mismatch làm release bị chặn |
| Workflow khác trong cùng repository yêu cầu role production | Bị từ chối nếu workflow identity không khớp |
| Reusable workflow không được pin hoặc không nằm trong allowlist | Bị từ chối |
| Job dùng environment production nhưng chạy từ ref không được phép | Bị từ chối ở trust policy hoặc environment protection |
| Audience sai | Identity provider từ chối đổi token |
| Issuer hoặc signature không hợp lệ | Token bị từ chối |
| Repository được đổi tên hoặc chuyển owner | Kiểm tra ID/owner ID và policy xử lý theo chủ đích |
| Manual dispatch trên ref không được phép | Không nhận role phát hành/production |

### Quy trình kiểm thử

1. Tạo workflow thử chỉ có quyền đọc một tài nguyên sandbox.
2. Yêu cầu token trong từng event/ref cần đánh giá; không ghi JWT vào log hoặc artifact.
3. Kiểm tra `iss`, `aud`, `sub` và các claim cần thiết trong môi trường kiểm soát.
4. Đổi từng thuộc tính một: repository, ref, event, workflow, environment và audience.
5. Xác nhận token hợp lệ chỉ nhận đúng role, còn token không phù hợp bị từ chối.
6. Kiểm tra role không thể đọc/ghi resource ngoài phạm vi và session hết hạn theo cấu hình.
7. Lưu kết quả kiểm thử, policy version và ngày review.

Không chỉ kiểm tra rằng federation thành công. Cần kiểm tra cả những quyền bị từ chối. Nếu test sai repository vẫn nhận role, policy đang quá rộng dù workflow hợp lệ hoạt động bình thường.

## 12. Kiểm toán và xử lý sự cố federation

Để truy vết một hành động cloud về pipeline, cần liên kết log của issuer, identity provider, workflow và tài nguyên đích. Tùy nền tảng, lưu các trường:

- Repository ID, owner ID, tên repository và source revision.
- Event, ref, ref type, workflow identity, job/run ID và attempt.
- Audience, subject, issuer, role/session được cấp và thời điểm hết hạn.
- Người khởi tạo hoặc actor đã xác thực, approval record và environment.
- Artifact digest, provenance identity, deployment target và kết quả thao tác.
- Trust policy version hoặc change record tại thời điểm cấp quyền.

Không lưu raw OIDC token như log thông thường. Nếu cần điều tra claim, chỉ trích xuất các trường cần thiết trong môi trường kiểm soát và loại bỏ chữ ký/token sau khi xác minh. Tránh ghi secret hoặc session credential.

Khi nghi ngờ trust policy bị mở rộng hoặc token bị sử dụng sai:

1. Thu hồi role/session hoặc vô hiệu hóa federation relationship bị ảnh hưởng theo khả năng provider.
2. Tạm dừng workflow hoặc environment có thể tiếp tục lấy credential.
3. Thu hẹp trust policy và kiểm tra các lần thay đổi gần đây.
4. Truy vấn audit log theo repository, ref, workflow, audience, role và khoảng thời gian.
5. Xác định resource bị truy cập, artifact được phát hành và môi trường đã triển khai.
6. Thu hồi/rotate credential bổ sung nếu token đã được dùng để tạo secret hoặc key dài hạn.
7. Kiểm thử lại các trường hợp từ chối trước khi mở lại phát hành.

Session ngắn hạn giảm thời gian sử dụng credential bị lộ nhưng không loại bỏ nhu cầu điều tra. Một session có thể đã tạo tài nguyên, thay đổi cấu hình IAM hoặc phát hành artifact trước khi hết hạn.

## 13. Quy trình triển khai ánh xạ quyền

Có thể áp dụng theo trình tự sau:

1. **Lập danh mục workload:** liệt kê repository, workflow, event, branch/tag, reusable workflow, environment và tài nguyên cần truy cập.
2. **Phân loại độ tin cậy:** tách pull request, branch phát triển, branch đã bảo vệ, tag release, workflow dispatch và job production.
3. **Thu thập token mẫu:** trong sandbox, xác minh claim thực tế theo từng event/ref/environment; không đoán định dạng subject.
4. **Xác định role và audience:** tạo role theo nhiệm vụ, resource và environment; tránh role dùng chung toàn tổ chức.
5. **Viết trust policy:** ràng buộc issuer, audience, repository/owner, ref/type, event, workflow và environment theo khả năng provider.
6. **Cấu hình bảo vệ source và environment:** branch ruleset, tag protection, CODEOWNERS, approval và runner isolation.
7. **Kiểm thử allow/deny:** thử repository, ref, event, workflow, environment và audience sai; kiểm tra cả quyền của role sau khi được cấp.
8. **Bật audit và cảnh báo:** ghi nhận session, role, source revision, artifact digest và deployment target.
9. **Rà soát định kỳ:** kiểm tra wildcard, repository chuyển owner, workflow cũ, role không dùng, policy drift và ngoại lệ hết hạn.

Thay đổi branch naming, tag convention, reusable workflow, environment hoặc claim customization đều có thể làm federation ngừng hoạt động hoặc mở quyền ngoài dự kiến. Cần review các thay đổi này như thay đổi IAM và kiểm thử lại trust policy trước khi áp dụng production.

## 14. Checklist và câu hỏi tự đánh giá

### Checklist trước khi cấp role

- [ ] Issuer và chữ ký token được xác minh theo cấu hình tin cậy.
- [ ] Audience được giới hạn cho dịch vụ hoặc role cụ thể.
- [ ] Repository và owner được xác định; dùng ID ổn định nếu có thể.
- [ ] Full ref và loại ref được kiểm tra chính xác.
- [ ] Event được phép được liệt kê rõ ràng.
- [ ] Workflow/reusable workflow identity được ràng buộc khi provider hỗ trợ.
- [ ] Environment có protection rule và branch restriction phù hợp.
- [ ] Subject được kiểm tra trong trường hợp job có environment.
- [ ] Tag có bảo vệ, quy tắc tạo/xóa và liên kết tới commit đã duyệt.
- [ ] Role chỉ có quyền trên tài nguyên và hành động cần thiết.
- [ ] Token/session có thời hạn ngắn và có khả năng audit/thu hồi.
- [ ] Có test chứng minh token sai repository/ref/event/audience bị từ chối.

### Câu hỏi tự đánh giá

1. Hai workflow khác nhau trong cùng repository có thể nhận cùng cloud role không? Nếu có, vì sao điều đó được chấp nhận?
2. Subject của token thay đổi thế nào khi job gắn environment production?
3. Trust policy có kiểm tra được branch/ref bên cạnh environment hay chỉ nhìn tên environment?
4. Một tag hợp lệ về hình thức nhưng được tạo từ commit chưa review có thể nhận role release không?
5. Pull request từ fork có thể yêu cầu OIDC token đổi thành role có quyền publish hoặc deploy không?
6. Reusable workflow được nhận diện bằng claim nào và phiên bản của nó có được pin không?
7. Nếu repository đổi tên hoặc chuyển owner, policy có vô tình tin cậy một repository khác không?
8. Có thể chứng minh token sai audience, event, ref hoặc workflow identity bị từ chối không?
9. Log có thể liên kết cloud session với workflow run, commit, artifact digest và người phê duyệt không?
10. Khi policy bị thay đổi ngoài quy trình, ai phát hiện, ai thu hồi session và cách khôi phục là gì?

Ánh xạ quyền an toàn cần chứng minh được danh tính của đúng workload trong đúng ngữ cảnh, rồi giới hạn hành động của workload đó trên tài nguyên cụ thể. Branch, tag và environment là những tín hiệu quan trọng, nhưng chỉ có giá trị khi được xác minh bằng claims đã ký, policy ở hệ thống đích và các quy tắc bảo vệ source/release tương ứng.
