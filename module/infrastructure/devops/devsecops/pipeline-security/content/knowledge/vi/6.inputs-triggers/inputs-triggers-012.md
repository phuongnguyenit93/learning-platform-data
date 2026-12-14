# Kiểm tra điều kiện kích hoạt để tránh chạy sai môi trường hoặc sai tham chiếu

Trong module `DEVSECOPS_PIPELINE_SECURITY`, điều kiện kích hoạt quyết định khi nào pipeline chạy, mã nguồn nào được đưa vào xử lý, job nào được thực thi và môi trường nào có thể nhận bản phát hành. Một trigger quá rộng có thể khiến pull request không tin cậy chạy trong job có secret; một biểu thức `if` thiếu điều kiện có thể cho phép branch thử nghiệm deploy production; một path filter sai có thể bỏ qua security gate khi workflow hoặc script build thay đổi.

Điều kiện kích hoạt cần được xem là một phần của chính sách bảo mật. Cấu hình phải xác định rõ event, repository, ref, actor/workflow identity, input, dependency và môi trường đích. Mỗi lần thay đổi trigger hoặc điều kiện chạy cần được review và kiểm thử cả trường hợp được phép lẫn trường hợp phải bị từ chối.

Mục tiêu của bài học là giúp thiết kế trigger và điều kiện chạy sao cho pipeline chỉ xử lý đúng source revision, đúng loại sự kiện, đúng workflow và đúng môi trường. Điều kiện trong YAML hỗ trợ điều phối; quyền thực tế vẫn phải được giới hạn ở repository, identity provider, registry, cloud và hệ thống triển khai.

## 1. Mô hình quyết định kích hoạt

Một workflow có thể được kích hoạt bởi push, pull request, tag, release, lịch chạy, thao tác thủ công, workflow khác hoặc integration bên ngoài. Sau khi workflow bắt đầu, từng job và step tiếp tục được quyết định bởi các điều kiện như `if`, `needs`, kết quả gate và approval của environment.

Trước khi cho phép một job chạy, cần trả lời:

1. **Event nào?** `push`, `pull_request`, `workflow_dispatch`, `schedule`, `workflow_call`, `workflow_run` hay event khác?
2. **Repository nào?** Sự kiện đến từ repository đích hay fork? Caller có nằm trong danh sách được phép không?
3. **Ref nào?** Branch, tag, merge ref hay commit SHA? Ref có được bảo vệ và có đúng loại không?
4. **Mã nào được thực thi?** Commit đã merge, pull request head, merge commit tạm thời hay script từ workflow tái sử dụng?
5. **Ai hoặc workload nào khởi tạo?** Actor, GitHub App, bot, workflow identity hay integration đã được xác thực?
6. **Job có quyền gì?** Token, secret, OIDC, runner, network và tài nguyên đích nào có thể truy cập?
7. **Điều kiện trước đó đã đạt chưa?** Test, scan, policy check, provenance và approval có thành công không?

```mermaid
flowchart TD
    A[Event đến pipeline] --> B[Kiểm tra event và repository]
    B --> C[Kiểm tra ref, loại ref và source revision]
    C --> D[Kiểm tra actor, workflow và input]
    D --> E{Được phép kích hoạt?}
    E -->|Không| X[Từ chối hoặc chỉ chạy kiểm tra read-only]
    E -->|Có| F[Chạy job với quyền tối thiểu]
    F --> G[Test, scan và policy gate]
    G --> H{Gate đạt?}
    H -->|Không| X
    H -->|Có| I[Kiểm tra artifact digest/provenance]
    I --> J[Environment approval và deploy policy]
    J --> K[Triển khai đúng môi trường]
```

Sơ đồ thể hiện các lớp quyết định độc lập. Một event hợp lệ không tự chứng minh ref đáng tin; ref hợp lệ không chứng minh actor có quyền; gate thành công không chứng minh artifact chưa bị thay thế. Mỗi lớp cần có kiểm soát và bằng chứng riêng.

## 2. Phân biệt event, ref và source revision

Trong GitHub Actions, các context như `github.event_name`, `github.ref`, `github.ref_type`, `github.sha`, `github.head_ref` và `github.base_ref` có ý nghĩa khác nhau tùy event. Không nên dùng một biến ref cho mọi trường hợp mà không xét event.

| Ngữ cảnh | Giá trị thường gặp | Ý nghĩa khi kiểm tra |
|---|---|---|
| Push lên branch | `github.ref` dạng `refs/heads/main` | Branch nhận commit; cần kiểm tra branch protection và commit SHA |
| Push tag | `github.ref` dạng `refs/tags/v2.4.1` | Tag kích hoạt workflow; cần xác minh tag và commit đích |
| Pull request | `github.ref` thường là `refs/pull/123/merge` | Ref merge tạm; không phải branch head |
| Pull request head | `github.head_ref` | Tên branch nguồn do contributor kiểm soát |
| Pull request base | `github.base_ref` | Branch đích của pull request |
| Commit được chạy | `github.sha` | Commit SHA theo semantics của event; cần hiểu đó là merge commit hay head commit |
| Workflow thủ công | Ref được chọn khi dispatch | Người chạy có thể chọn ref; phải kiểm tra ref thực tế và quyền actor |
| Schedule | Workflow chạy trên default branch | Không dùng lịch chạy làm bằng chứng rằng source vừa được review |

Với pull request, nền tảng có thể chạy kiểm tra trên merge ref để mô phỏng kết quả sau khi hợp nhất. Nếu cần so sánh source head và base, dùng các trường pull request tương ứng và xác định rõ commit SHA nào sẽ được build. Không suy luận rằng `github.ref == 'refs/heads/main'` sẽ đúng trong một workflow `pull_request` nhắm tới `main`.

### So sánh full ref

Khi một job chỉ được chạy trên branch `main`, nên kiểm tra full ref và event:

```yaml
if: github.event_name == 'push' && github.ref == 'refs/heads/main'
```

Điều kiện này giới hạn job vào push của ref `main`. Nó vẫn cần được kết hợp với branch protection, permission tối thiểu, kiểm tra repository/workflow và policy của hệ thống đích. Không dùng substring như `contains(github.ref, 'main')` hoặc prefix rộng để cấp quyền production.

### Phân biệt branch và tag

Branch `release/v2` và tag `release/v2` là hai loại ref khác nhau. Nếu workflow chỉ cho phép tag phát hành, kiểm tra cả event `push`, `github.ref_type == 'tag'` và full ref phù hợp. Không chỉ dùng `github.ref_name`, vì giá trị này bỏ phần phân biệt `refs/heads/` và `refs/tags/`.

## 3. Thiết kế trigger theo từng event

Mỗi event có nguồn dữ liệu và ngữ cảnh quyền riêng. Hãy chỉ bật event mà pipeline thực sự cần và ghi rõ job nào được chạy từ event đó.

| Event | Mục đích phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| `push` | Kiểm tra commit mới trên branch/tag | Branch/tag có thể khác mức tin cậy; tag cần bảo vệ |
| `pull_request` | Kiểm thử thay đổi trước merge | Mã từ fork có thể không tin cậy; không cấp secret/quyền ghi |
| `pull_request_target` | Phản hồi PR trong ngữ cảnh repository đích | Có thể có quyền/secret cao; không checkout và chạy mã PR |
| `workflow_dispatch` | Chạy thủ công hoặc vận hành có kiểm soát | Người dùng chọn ref/input; cần xác minh actor, ref và target |
| `schedule` | Kiểm tra định kỳ, bảo trì | Chạy trên default branch; lịch có thể trễ hoặc bị bỏ qua khi tải cao |
| `workflow_call` | Tái sử dụng workflow chuẩn | Caller, input, secret và quyền cần giới hạn |
| `workflow_run` | Kích hoạt bước sau khi workflow khác hoàn tất | Artifact và source từ workflow trước có thể không tin cậy |
| `repository_dispatch` | Nhận sự kiện từ integration bên ngoài | Payload không phải bằng chứng xác thực; cần xác minh nguồn gửi |
| `merge_group` | Kiểm tra merge queue | Cần cấu hình required check đúng với ref và semantics của queue |
| `release` | Phản ứng với vòng đời release | Phân biệt draft, prerelease, published và hành động cụ thể |

### Pull request từ fork

Job kiểm tra pull request cần được thiết kế như môi trường chạy mã không tin cậy:

- Chỉ cấp quyền đọc source và quyền báo cáo tối thiểu.
- Không inject secret production, token publish hoặc credential truy cập mạng nội bộ.
- Chạy trên runner tạm thời, cô lập và không chia sẻ workspace/cache nhạy cảm với job phát hành.
- Không để mã PR thay đổi điều kiện chạy, script đặc quyền hoặc security gate trong cùng ngữ cảnh có quyền cao.
- Nếu cần comment hoặc cập nhật trạng thái, tách thao tác có quyền ghi sang job riêng chỉ xử lý dữ liệu đã kiểm tra và không thực thi mã PR.

Pull request nội bộ cũng chưa mặc nhiên đáng tin. Source chưa merge có thể chứa mã độc hoặc tài khoản contributor có thể bị chiếm. Giới hạn quyền theo job thay vì chỉ dựa vào việc người gửi thuộc tổ chức.

### Cẩn trọng với `pull_request_target`

`pull_request_target` chạy trong ngữ cảnh repository đích và có thể có quyền token hoặc secret cao hơn `pull_request`. Event này hữu ích cho thao tác quản lý PR dựa trên metadata, nhưng không được checkout rồi thực thi script, action hoặc dependency từ head branch không tin cậy trong job đặc quyền. Metadata như title, body, branch và label vẫn là dữ liệu do contributor kiểm soát; truyền an toàn qua biến môi trường và xác thực theo mục đích.

## 4. Kiểm soát branch và tag filter

`branches`, `branches-ignore`, `tags` và `tags-ignore` giúp giới hạn ref có thể kích hoạt workflow. Chúng là bộ lọc điều phối, không thay thế branch protection hoặc quyền ở hệ thống đích.

Ví dụ workflow chỉ nhận push lên branch mặc định và tag release theo quy ước:

```yaml
on:
  push:
    branches:
      - main
    tags:
      - 'v*'
```

Ví dụ trên cho phép branch `main` và tag có tên bắt đầu bằng `v`. Nếu workflow release chỉ nên chạy trên tag, hãy tách workflow hoặc tách job bằng điều kiện event/ref rõ ràng. Không để một job deploy chạy trên cả push branch và tag chỉ vì hai bộ lọc cùng được khai báo.

Các lưu ý:

- Pattern branch/tag trong cấu hình trigger được so khớp theo quy tắc của nền tảng; không tự thêm `refs/heads/` vào giá trị filter nếu schema không yêu cầu.
- Nếu khai báo cả `branches` và `paths`, cả điều kiện branch và path phải khớp để workflow chạy.
- Với push tag, path filter không được áp dụng giống push branch; không dựa vào `paths` để bảo vệ release tag.
- `branches` và `branches-ignore` không thể được dùng cùng nhau cho cùng một event/ref filter theo một số schema; dùng dạng pattern phủ định phù hợp hoặc cấu hình ignore riêng theo tài liệu nền tảng.
- Pattern `v*` chỉ kiểm tra hình dạng tên; nó không xác minh người tạo tag, chữ ký, commit đích hoặc tính bất biến.
- Bảo vệ branch/tag ở source control, giới hạn quyền tạo/xóa tag và ghi audit thay đổi ruleset.

### Không dùng filter làm authorization

Một workflow có thể được chạy thủ công trên ref khác hoặc được gọi qua một event khác. Vì vậy, job nhạy cảm phải tự kiểm tra event/ref và dùng environment protection, OIDC trust policy hoặc IAM policy ở hệ thống đích. Không cấp role production chỉ vì workflow file có `tags: ['v*']`.

## 5. Kiểm soát path filter và thay đổi cấu hình

Path filter giảm số lần chạy bằng cách chỉ kích hoạt workflow khi các đường dẫn quan tâm thay đổi. Nếu danh sách path không đầy đủ, thay đổi workflow, script build hoặc policy có thể không kích hoạt kiểm tra bảo mật.

Với pipeline bảo mật, thường cần xem xét các nhóm đường dẫn:

- Source code và test.
- Workflow CI/CD và reusable workflow.
- Script build, test, scan, release và deploy.
- Dockerfile, buildpack, container manifest và runner image definition.
- Lockfile, dependency manifest, package registry config.
- Policy, security configuration, CODEOWNERS và branch rules được quản lý bằng mã.
- File tạo SBOM, provenance, signing và deployment metadata.

Ví dụ:

```yaml
on:
  pull_request:
    branches: [main]
    paths:
      - 'src/**'
      - 'tests/**'
      - 'ci/**'
      - '.github/workflows/**'
      - 'policy/**'
      - 'Dockerfile*'
      - '*lock*'
```

Đây là ví dụ minh họa; cần bổ sung các đường dẫn thực tế của dự án. Không nên dùng path filter làm cách duy nhất để quyết định có chạy security gate hay không. Có thể tách workflow kiểm tra source theo path khỏi workflow policy nền tảng luôn chạy khi workflow, script, dependency hoặc cấu hình quyền thay đổi.

### Hành vi diff và giới hạn

Nền tảng có thể tính path filter dựa trên diff khác nhau giữa pull request và push. Với GitHub Actions, pull request thường dùng diff ba chấm giữa head và base; push branch dùng diff hai chấm giữa commit trước và commit mới. Việc đổi tên, xóa file, merge base và số lượng file thay đổi lớn có thể ảnh hưởng kết quả. GitHub cũng có giới hạn số file được xem xét cho path filtering; khi diff vượt giới hạn, workflow có thể được kích hoạt theo cách không giống dự kiến. Hãy kiểm tra tài liệu nền tảng và test trường hợp biên.

Nếu workflow bị skip do path filter, required check có thể không tạo kết quả thành công và pull request có thể bị giữ ở trạng thái pending. Thiết kế required check sao cho trạng thái được báo rõ ràng; không để một filter vô tình bỏ qua gate bắt buộc.

## 6. Viết biểu thức `if` rõ ràng và an toàn

Biểu thức `if` quyết định job hoặc step có chạy sau khi workflow được kích hoạt. Điều kiện cần ngắn, tường minh và dễ kiểm thử. Với job có quyền publish/deploy, nên kiểm tra event, full ref và các điều kiện cần thiết.

Ví dụ job build chỉ chạy trên push lên `main`:

```yaml
if: github.event_name == 'push' && github.ref == 'refs/heads/main'
```

Ví dụ job release chỉ chạy trên tag release đã được xác định:

```yaml
if: github.event_name == 'push' && github.ref_type == 'tag' && startsWith(github.ref, 'refs/tags/v')
```

Điều kiện thứ hai vẫn chỉ kiểm tra tiền tố tag. Để cấp quyền phát hành, cần xác minh tag theo quy ước chặt, bảo vệ tag, kiểm tra commit SHA, workflow identity, artifact provenance và approval. Nếu chỉ cho phép một tag cụ thể, so sánh full ref chính xác.

### Tránh điều kiện phủ định rộng

Điều kiện như `github.event_name != 'pull_request'` có thể vô tình cho phép mọi event còn lại, bao gồm event không dự kiến. Với job đặc quyền, liệt kê rõ các event được phép thay vì chỉ loại trừ một event.

Tránh biểu thức dài có nhiều nhánh `&&`/`||` khó đọc. Dùng ngoặc để thể hiện thứ tự logic, hoặc tách thành job kiểm tra metadata không có quyền rồi chuyển kết quả dạng enum/boolean đã xác thực sang job tiếp theo. Không để dữ liệu title, body, branch name hoặc payload tự do trở thành một phần của shell command.

### Không dùng điều kiện như ranh giới quyền duy nhất

Người có quyền sửa workflow có thể sửa biểu thức `if`. Nếu cloud role được cấp chỉ vì job tự khai báo `environment: production`, một workflow khác có thể cố khai báo cùng environment. Trust policy cần ràng buộc issuer, audience, repository, ref, workflow identity và environment theo claim mà provider thực sự xác minh được.

## 7. Điều phối job bằng `needs` và trạng thái

Job release/deploy cần phụ thuộc vào tất cả bước kiểm tra bắt buộc. Dùng `needs` để biểu diễn dependency và kiểm tra rõ trạng thái của các job trước.

```yaml
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/test.sh

  scan:
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/scan.sh

  verify-provenance:
    needs: [test, scan]
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/verify-provenance.sh

  deploy:
    needs: [test, scan, verify-provenance]
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    environment: production
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/deploy.sh
```

Ví dụ minh họa thứ tự; cần cấu hình artifact/digest thực tế, permission, OIDC và environment protection. `needs` bảo đảm thứ tự và trạng thái dependency theo semantics của nền tảng, nhưng script deploy vẫn phải xác minh artifact được triển khai.

### Hàm trạng thái

Trong GitHub Actions, các hàm `success()`, `failure()`, `cancelled()` và `always()` ảnh hưởng đến việc job/step được chạy khi dependency có trạng thái khác nhau. Biểu thức `if` thường có kiểm tra trạng thái thành công ngầm định nếu không có status function phù hợp.

- Dùng `success()` cho bước cần tất cả dependency trước đó thành công.
- Dùng `failure()` cho thu thập chẩn đoán hoặc thông báo sự cố; không cấp quyền deploy cho job này.
- Dùng `cancelled()` cho cleanup/ghi nhận khi workflow bị hủy, nếu nền tảng còn khả năng thực thi.
- Dùng `always()` thận trọng cho cleanup hoặc báo cáo cần chạy sau nhiều trạng thái; không dùng nó để ép job triển khai chạy bất kể gate.

Không đặt `continue-on-error: true` cho security scan hoặc provenance verification nếu policy yêu cầu fail closed. Nếu cần cho phép ngoại lệ, dùng quy trình phê duyệt có owner, lý do, thời hạn và audit record.

## 8. Điều kiện chạy thủ công và input chọn môi trường

`workflow_dispatch` hỗ trợ vận hành thủ công, nhưng người gửi có thể chọn ref và input. Input là dữ liệu yêu cầu; nó không phải bằng chứng người gửi được quyền triển khai.

Nếu cho phép chọn môi trường, dùng enum rõ ràng và ánh xạ sang job/environment cố định. Không tạo environment name, runner label, cloud role hoặc namespace từ chuỗi tùy ý.

```yaml
on:
  workflow_dispatch:
    inputs:
      target:
        description: Target environment
        type: choice
        required: true
        options:
          - staging
          - production

permissions:
  contents: read

jobs:
  deploy-staging:
    if: inputs.target == 'staging'
    environment: staging
    permissions:
      contents: read
      id-token: write
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/deploy-staging.sh

  deploy-production:
    if: inputs.target == 'production' && github.ref == 'refs/heads/main'
    environment: production
    permissions:
      contents: read
      id-token: write
    runs-on: ubuntu-latest
    steps:
      - run: ./ci/deploy-production.sh
```

Đây là khung minh họa. Job production còn cần xác minh actor hoặc workload identity được phép, environment approval, branch protection và trust policy OIDC phía cloud. `choice` giúp giới hạn giao diện nhập liệu nhưng cần coi input là dữ liệu và xác thực lại trước khi sử dụng. Không giả định người bấm nút có quyền production chỉ vì workflow hiển thị lựa chọn đó.

Nếu workflow dispatch cho phép chạy trên ref tùy chọn, job nhạy cảm phải kiểm tra full ref và source revision. Một người có quyền chạy workflow có thể chọn branch khác; không dùng `github.ref_name` đơn lẻ hoặc giá trị input để quyết định quyền.

## 9. Kiểm soát workflow định kỳ và workflow được gọi

### Schedule

Workflow `schedule` chạy theo cron trên default branch. Nó phù hợp cho kiểm tra định kỳ, cập nhật báo cáo hoặc rà soát dependency. Không dùng lịch chạy làm cơ chế phát hành chính xác theo thời gian vì lịch có thể bị trễ hoặc bỏ qua khi hệ thống tải cao. Không giả định schedule chạy trên branch đang được phát triển; xác minh ref và workflow identity thực tế.

Nếu scheduled workflow có quyền cloud hoặc secret, giới hạn quyền ở job cần thiết, dùng identity riêng và audit từng lần chạy. Một script được thay đổi trên default branch có thể ảnh hưởng lần schedule tiếp theo; bảo vệ workflow và script bằng review.

### Workflow call

Reusable workflow (`workflow_call`) cần khai báo input có kiểu và secret được truyền tường minh. Giới hạn caller, pin workflow vào commit SHA và review cả caller lẫn workflow nguồn. Không nhận input tự do để chọn runner đặc quyền hoặc cloud role. Khi workflow trung tâm có quyền nhạy cảm, xác minh danh tính workflow nguồn và caller bằng claims phù hợp.

### Workflow run

`workflow_run` có thể được dùng để kích hoạt bước sau khi một workflow khác hoàn tất. Cần thận trọng vì workflow được kích hoạt sau có thể chạy với quyền và secret cao hơn workflow nguồn. Nếu workflow nguồn xử lý pull request không tin cậy, artifact của nó cũng là dữ liệu không tin cậy.

- Kiểm tra tên workflow nguồn, repository, branch/ref và conclusion theo policy.
- Không checkout source hoặc chạy script lấy từ artifact của workflow không tin cậy trong job có quyền cao.
- Xác minh artifact digest, provenance, source revision và builder identity trước khi sử dụng.
- Chỉ tải artifact được định danh từ đúng run ID; kiểm tra path, symlink và nội dung trước khi giải nén.
- Tách thao tác ghi comment/label hoặc deploy khỏi bước xử lý dữ liệu không tin cậy.

### Repository dispatch và integration bên ngoài

Payload từ `repository_dispatch` hoặc webhook có thể chứa branch, version, environment hay package name. Không tin payload tự khai báo danh tính hoặc quyền. Xác thực integration ở lớp webhook/app, kiểm tra schema và allowlist giá trị, giới hạn kích thước payload và chỉ cấp quyền theo danh tính integration đã xác minh.

## 10. Bảo vệ environment và bước triển khai

Environment như `development`, `staging` và `production` cần có policy khác nhau. Job deploy chỉ nên chạy khi trigger, ref, gate và approval phù hợp.

| Kiểm soát | Development | Staging | Production |
|---|---|---|---|
| Ref được phép | Branch phát triển đã xác định | Branch/release candidate được duyệt | Branch/tag phát hành đã bảo vệ |
| Credential | Sandbox, scope nhỏ | Credential staging riêng | OIDC/workload identity riêng, session ngắn |
| Approval | Theo quy trình nhóm | Có thể yêu cầu release owner | Reviewer độc lập hoặc change approval |
| Artifact | Build thử nghiệm | Artifact đã qua test/gate | Cùng digest đã xác minh và promote |
| Network | Cô lập, không truy cập production | Chỉ dịch vụ staging cần thiết | Network policy chặt và audit |
| Rollback | Theo nhu cầu nhóm | Artifact đã xác minh trước đó | Quy trình rollback được kiểm soát và ghi nhận |

Trong GitHub Actions, environment protection rules có thể yêu cầu reviewer, hạn chế branch/tag được phép và áp dụng các điều kiện triển khai khác tùy gói/nền tảng. Cấu hình tại environment cần được kiểm tra độc lập; chỉ khai báo `environment: production` trong YAML không tự tạo approval hoặc giới hạn quyền cloud.

### Gắn approval với artifact cụ thể

Approval nên hiển thị commit SHA, artifact digest, release metadata và security gate. Nếu artifact có thể bị thay thế sau khi duyệt, approval không còn ràng buộc với nội dung thực tế. Deploy job cần xác minh lại digest và provenance ngay trước thao tác.

### Tách danh tính deploy

Job test không nhận credential production. Job deploy dùng OIDC/workload identity với trust policy ràng buộc issuer, audience, repository, ref, event, workflow và environment theo claim mà cloud provider hỗ trợ. Role chỉ được thao tác trên tài nguyên đích cần thiết. Không dựa riêng vào `if` để bảo vệ role.

## 11. Kiểm soát concurrency và hủy lần chạy

Concurrency giúp tránh hai lần triển khai hoặc cập nhật cùng một tài nguyên đồng thời. Tuy nhiên, concurrency key được tạo từ ref/input có thể gây va chạm hoặc hủy nhầm run nếu dữ liệu không được chuẩn hóa.

Ví dụ:

```yaml
concurrency:
  group: deploy-${{ github.repository }}-${{ github.ref }}
  cancel-in-progress: false
```

Với deploy production, `cancel-in-progress: false` thường phù hợp hơn nếu hủy giữa chừng có thể để lại trạng thái không nhất quán. Cần xem xét semantics của nền tảng và chiến lược release cụ thể. Với test trên branch, có thể cho phép hủy run cũ để tiết kiệm tài nguyên.

Các điểm cần kiểm tra:

- Key có bao gồm repository và ref/trust domain để tránh va chạm giữa dự án không?
- Input có thể điều khiển key và khiến run khác bị hủy không?
- Hai workflow khác nhau có dùng chung group ngoài ý muốn không?
- Khi run bị hủy, cleanup và thu hồi credential có được thực hiện không?
- Job deploy có thể bị hủy sau khi đã thay đổi một phần tài nguyên không; có cơ chế rollback/health check không?

Concurrency là kiểm soát điều phối, không phải cơ chế phân quyền. Không dùng group name làm bằng chứng rằng run được phép deploy.

## 12. Kiểm tra trigger và điều kiện bằng ma trận

Mỗi workflow nhạy cảm cần test các trường hợp hợp lệ và không hợp lệ. Ma trận nên bao gồm event, repository, ref, actor, workflow identity, input, dependency và environment.

| Tình huống | Job test | Job build/publish | Job deploy production |
|---|---|---|---|
| Pull request từ fork | Chạy read-only trên runner cô lập | Không publish | Không chạy |
| Pull request nội bộ | Chạy test/scan theo policy | Không cấp credential phát hành | Không chạy |
| Push branch feature | Chạy test | Build thử nghiệm nếu cần | Không chạy |
| Push `main` đã bảo vệ | Test và scan bắt buộc | Build và provenance theo policy | Chờ gate và approval |
| Tag release hợp lệ | Kiểm tra commit/tag | Tạo hoặc xác minh artifact release | Chỉ deploy khi digest/provenance hợp lệ |
| Tag sai format hoặc không được bảo vệ | Có thể chạy kiểm tra read-only | Không phát hành | Không chạy |
| Manual dispatch trên ref không được phép | Từ chối hoặc chỉ chạy kiểm tra | Không publish | Không chạy |
| Schedule | Chạy tác vụ định kỳ được phép | Không mặc nhiên phát hành | Không chạy nếu không có policy riêng |
| Workflow nguồn không tin cậy kết thúc | Không nhận quyền đặc quyền | Kiểm tra dữ liệu/artifact như untrusted | Không chạy |
| OIDC audience/repository/ref sai | Không ảnh hưởng job read-only | Identity provider từ chối | Hệ thống đích từ chối |
| Security gate fail hoặc bị skip | Ghi nhận lỗi | Không phát hành | Không chạy |
| Artifact digest/provenance sai | Phát hiện sai lệch | Bị chặn | Bị chặn |

### Test các trường hợp biên

- Branch có tên gần giống `main`, tag có cùng tên với branch và ref từ repository khác.
- Pull request đổi workflow, script deploy, policy hoặc lockfile.
- Path filter gặp rename, delete, nhiều file hoặc file nằm ngoài danh sách.
- Dependency job bị skip, fail, timeout hoặc cancel.
- Input thủ công thiếu, sai kiểu, ngoài allowlist hoặc chọn production từ ref không được phép.
- Actor không có quyền approval; workflow khác trong cùng repository yêu cầu OIDC role.
- Artifact được tải từ run khác, digest không khớp hoặc provenance do builder không tin cậy ký.

Test nên chạy trong sandbox với token/credential giả lập. Xác nhận hệ thống đích từ chối truy cập sai; chỉ quan sát biểu thức `if` không đủ để chứng minh role hoặc resource đã được bảo vệ.

## 13. Kiểm tra cấu hình và policy tự động

Kết hợp validator cú pháp, schema và policy-as-code:

- YAML parser/linter phát hiện lỗi cú pháp, indentation và cấu trúc.
- Validator hiểu schema nền tảng kiểm tra event, filter, expression, permission và job dependency.
- Security linter kiểm tra action pinning, quyền token, event nguy hiểm, secret inheritance và điều kiện deploy.
- Policy-as-code xác nhận job nhạy cảm có event/ref allowlist, environment, gate và identity phù hợp.
- Test workflow condition kiểm tra các trường hợp allow/deny của biểu thức và trigger.
- Audit/drift detection đối chiếu cấu hình đang chạy với file đã được review.

Một số công cụ có thể hỗ trợ GitHub Actions như `actionlint` để kiểm tra workflow và biểu thức, cùng các security linter chuyên dụng. Công cụ không thay thế review và test hành vi. Policy không nên chỉ tìm chuỗi `production` hoặc tên job `deploy`; cần phân tích cấu trúc và quyền thực tế.

### Ví dụ policy mô tả

```yaml
workflow_rules:
  production_deploy:
    allowed_events:
      - push
      - workflow_dispatch
    allowed_refs:
      - refs/heads/main
      - refs/tags/v* # Chỉ chấp nhận khi tag protection và release policy xác minh
    required_jobs:
      - test
      - security_scan
      - verify_provenance
    required_environment: production
    require_approval: true
    require_oidc: true
    require_artifact_digest: true
```

Đây là cấu trúc policy minh họa, không phải schema chuẩn của GitHub. Parser của tổ chức cần định nghĩa chính xác cách xử lý wildcard tag, event dispatch, approval record và trạng thái job. Không dùng wildcard tag nếu chưa có kiểm tra tag protection, commit và provenance.

## 14. Những mẫu cấu hình nguy hiểm

| Mẫu | Rủi ro | Cách xử lý |
|---|---|---|
| Deploy chạy cho mọi `push` | Branch feature có thể deploy | Kiểm tra event và full ref; bảo vệ branch |
| Chỉ kiểm tra `ref_name == main` | Nhầm loại ref hoặc ngữ cảnh event | Kiểm tra `event_name` và full ref |
| `if: event != pull_request` | Mọi event khác có thể được phép ngoài dự kiến | Allowlist event rõ ràng |
| PR từ fork nhận secret | Mã không tin cậy có thể lấy credential | Không inject secret; runner cô lập |
| `pull_request_target` checkout head rồi chạy script | Mã PR chạy trong ngữ cảnh đặc quyền | Không thực thi mã head; tách job read-only |
| `workflow_run` tin artifact của workflow PR | Artifact có thể chứa mã hoặc path độc hại | Xác minh run, digest, provenance và xử lý như untrusted |
| Path filter bỏ qua workflow/policy | Thay đổi bảo mật không kích hoạt gate | Bao gồm file cấu hình và có workflow policy luôn chạy |
| `always()` cho deploy | Deploy có thể chạy sau gate fail/cancel | Kiểm tra trạng thái dependency; dùng always cho cleanup/report |
| `continue-on-error` cho scan | Gate có thể thất bại nhưng pipeline vẫn phát hành | Fail closed hoặc ngoại lệ được phê duyệt |
| Environment lấy trực tiếp từ input | Người dùng có thể chọn target ngoài policy | Map enum sang environment cố định và approval |
| Schedule dùng để phát hành đúng giờ | Lịch có thể trễ/bỏ qua | Dùng release trigger có xác minh và quan sát trạng thái |
| Concurrency key từ input tự do | Có thể hủy nhầm workflow khác | Chuẩn hóa và namespace key theo repository/ref |
| Điều kiện `if` là lớp bảo vệ duy nhất | Người sửa workflow có thể bỏ điều kiện | Trust policy/IAM và environment protection ở phía đích |

## 15. Rollout và thay đổi điều kiện kích hoạt

Thay đổi trigger có thể làm pipeline chạy nhiều hơn, ít hơn hoặc trong ngữ cảnh quyền khác. Cần triển khai có kiểm soát:

1. Mô tả event/ref/job bị ảnh hưởng và lý do thay đổi.
2. Liệt kê quyền token, secret, runner, network và environment mà các job có thể nhận.
3. Review workflow, script, policy và reusable workflow liên quan; yêu cầu owner phù hợp phê duyệt.
4. Chạy lint/schema/security policy và ma trận test allow/deny.
5. Thử trong repository sandbox hoặc environment không nhạy cảm.
6. Merge qua branch được bảo vệ; quan sát run đầu tiên và xác minh ref, source SHA, gate, identity và audit.
7. Chỉ mở quyền publish/deploy sau khi điều kiện và approval hoạt động đúng.
8. Có kế hoạch rollback; nếu quyền đã được cấp, thu hồi session/token liên quan và kiểm tra các run trong thời gian thay đổi có hiệu lực.

Nếu trigger bị mở rộng nhầm, revert YAML không tự thu hồi credential đã phát hành hoặc artifact đã publish. Cần đánh giá run đã xảy ra, revoke credential, xác minh artifact và kiểm tra các lần triển khai liên quan.

## 16. Audit và giám sát quyết định chạy

Để điều tra vì sao một job chạy hoặc bị bỏ qua, log cần nối được event với source, điều kiện và quyền hiệu lực. Ghi nhận tối thiểu:

- Repository ID/tên, workflow run ID, attempt và job ID.
- Event name, actor/integration identity, ref, ref type và commit SHA.
- Pull request number, base/head repository và SHA khi liên quan.
- Input đã được xác thực ở dạng không nhạy cảm; không ghi payload chứa secret.
- Kết quả filter/condition, dependency result và policy version.
- Runner identity/class, token audience/role (không lưu token), environment và approval record.
- Artifact digest, provenance verification result và deployment target.
- Người phê duyệt, thời điểm và kết quả deploy.

Theo dõi bất thường như deploy từ branch ngoài allowlist, tag mới không qua release process, workflow dispatch từ actor lạ, job production không có approval, OIDC request từ workflow khác hoặc security gate bị skip. Cảnh báo cần dẫn tới run ID và policy đã áp dụng để nhóm vận hành điều tra.

## 17. Chỉ số hiệu quả

Các chỉ số có thể dùng để đánh giá chất lượng điều kiện kích hoạt:

- Tỷ lệ workflow nhạy cảm có allowlist event và full ref rõ ràng.
- Tỷ lệ job production phụ thuộc đầy đủ test, scan và provenance gate.
- Tỷ lệ environment production có branch restriction và approval thực thi.
- Số workflow có trigger rộng hoặc path filter bỏ sót file cấu hình bảo mật.
- Số lần job đặc quyền bị kích hoạt từ event/ref không nằm trong policy.
- Tỷ lệ test matrix có trường hợp allow và deny cho branch, tag, event và input.
- Số lần deploy bị từ chối do identity, artifact digest hoặc approval không hợp lệ.
- Thời gian phát hiện và xử lý trigger drift hoặc run sai môi trường.

Không tối ưu chỉ số theo số lượng workflow chạy thành công. Một pipeline có thể luôn xanh vì điều kiện quá rộng hoặc security gate bị bỏ qua. Cần đo cả khả năng cho phép luồng hợp lệ và khả năng từ chối luồng không hợp lệ.

## 18. Checklist cho người review

- [ ] Event được liệt kê rõ ràng; không có trigger ngoài mục đích.
- [ ] Repository nguồn và caller được xác định.
- [ ] Branch/tag được so sánh theo full ref và đúng loại ref.
- [ ] Pull request/fork chạy với quyền tối thiểu, không secret và runner cô lập.
- [ ] Không thực thi mã PR trong `pull_request_target` hoặc workflow đặc quyền.
- [ ] Path filter bao gồm workflow, script, policy, dependency và build config cần thiết.
- [ ] `if` đơn giản, có ngoặc khi cần và không dùng phủ định rộng.
- [ ] Deploy phụ thuộc mọi security gate bắt buộc; không có `always()`/`continue-on-error` làm bypass.
- [ ] Manual input được schema/allowlist và không tự cấp quyền environment.
- [ ] Workflow reusable/dispatch/run xác minh caller, nguồn và artifact.
- [ ] Environment production có branch restriction, approval và identity riêng.
- [ ] OIDC trust policy ràng buộc issuer, audience, repository, ref, workflow và environment phù hợp.
- [ ] Artifact digest/provenance được xác minh ngay trước deploy.
- [ ] Concurrency không cho input tự do hủy nhầm run khác.
- [ ] Có test allow/deny, audit log và kế hoạch rollback.

## 19. Câu hỏi tự đánh giá

1. Workflow có thể chạy từ những event nào và mỗi event thực thi source revision nào?
2. Pull request từ fork có thể khiến job nào nhận secret, token ghi hoặc runner nội bộ không?
3. Một tag cùng tên với branch có thể đi vào cùng job release không?
4. Path filter có thể bỏ qua thay đổi trong workflow, script deploy, policy hoặc lockfile không?
5. Nếu test hoặc scan bị skip, deploy job có thể vẫn chạy do `always()` hoặc `continue-on-error` không?
6. Người chạy workflow thủ công có thể chọn ref hoặc environment ngoài allowlist không?
7. Workflow tái sử dụng có thể được caller không tin cậy gọi với secret hoặc quyền cao không?
8. Workflow `workflow_run` có thể nhận artifact từ run xử lý mã không tin cậy không, và artifact được xác minh thế nào?
9. Cloud trust policy có từ chối token sai repository, ref, event, workflow hoặc audience không?
10. Audit log có thể giải thích vì sao một lần deploy được phép, bị từ chối hoặc bị bỏ qua không?

Điều kiện kích hoạt tốt phải giúp pipeline chạy đúng việc trên đúng source và đúng môi trường, đồng thời từ chối các tổ hợp event/ref/identity không hợp lệ. Khi trigger, filter, `if`, dependency, environment và trust policy được thiết kế cùng nhau, pipeline sẽ giảm nguy cơ chạy sai tham chiếu, bỏ qua security gate hoặc đưa mã không tin cậy tới tài nguyên production.
