# Vì sao token ngắn hạn vẫn nguy hiểm nếu chính sách tin cậy quá rộng

Trong module `DEVSECOPS_PIPELINE_SECURITY`, liên kết danh tính (identity federation) cho phép workflow CI/CD chứng minh danh tính workload với cloud, registry hoặc dịch vụ bên ngoài để nhận credential tạm thời. Cách này giảm nhu cầu lưu khóa truy cập dài hạn trong secret của pipeline. Tuy nhiên, **token ngắn hạn không tự làm cho một workload trở nên đáng tin cậy**. Nếu trust policy chấp nhận quá nhiều repository, branch, workflow, event hoặc audience, một job ngoài dự kiến vẫn có thể đổi token lấy credential có quyền cao trong khoảng thời gian token hoặc session còn hiệu lực.

Rủi ro không chỉ nằm ở thời gian sống của credential. Nó bắt đầu từ quyết định của dịch vụ đích: token nào được chấp nhận, claim nào được kiểm tra và role nào được cấp sau khi xác minh. Một token chỉ tồn tại vài phút vẫn nguy hiểm nếu bất kỳ workflow nào trong tổ chức đều có thể nhận token được chấp nhận, hoặc nếu role được cấp có quyền ghi toàn bộ registry và triển khai nhiều môi trường. Vì vậy, cần kiểm soát cả **trust policy**, **quyền của role**, **điều kiện cấp token** và **thời hạn credential**.

## 1. Identity federation hoạt động như thế nào?

Trong mô hình phổ biến, nền tảng CI/CD đóng vai trò identity provider (IdP) và phát hành một token OIDC cho job. Job gửi token đến cloud hoặc dịch vụ đích. Dịch vụ đích xác minh chữ ký, issuer, audience, thời hạn và các claim; nếu trust policy phù hợp, dịch vụ cấp credential tạm thời cho một role hoặc service account.

Luồng cơ bản:

```mermaid
flowchart LR
    A[CI event] --> B[Workflow / job]
    B -->|Yêu cầu token| C[OIDC issuer]
    C -->|JWT có claims| D[Job]
    D -->|Trao đổi token| E[Cloud / Registry]
    E --> F{Trust policy đạt?}
    F -- Không --> G[Từ chối]
    F -- Có --> H[Credential tạm thời]
    H --> I[Role và quyền tài nguyên]
    I --> J[Publish / Deploy]
```

Các thành phần chính:

- **Issuer (`iss`):** hệ thống phát hành token. Dịch vụ đích phải tin đúng issuer và kiểm tra metadata/chữ ký theo cơ chế của issuer đó.
- **Subject (`sub`):** định danh chủ thể được token đại diện. Tùy nền tảng, subject có thể gắn với repository, branch, tag, pull request, environment hoặc workflow.
- **Audience (`aud`):** dịch vụ mà token được dự định gửi đến. Audience giúp ngăn token dành cho một dịch vụ bị dùng tại dịch vụ khác nếu hai bên kiểm tra đúng giá trị.
- **Claims:** các thuộc tính ngữ cảnh được issuer ký, chẳng hạn repository, owner, ref, event, workflow, environment hoặc runner environment.
- **Trust policy:** điều kiện của dịch vụ đích quyết định token nào được phép nhận role hoặc credential.
- **Role/session policy:** giới hạn hành động và tài nguyên mà credential được cấp có thể sử dụng, cùng thời hạn session.

Token OIDC là bằng chứng về danh tính và ngữ cảnh do issuer xác nhận. Nó không phải kết luận rằng mã đang chạy trong job an toàn. Dịch vụ đích cũng không thể suy ra rằng một pull request đã được review chỉ từ việc chữ ký token hợp lệ, trừ khi trust policy kiểm tra được một claim đáng tin cậy đại diện cho điều kiện đó.

## 2. Token ngắn hạn giảm rủi ro nào?

Credential tạm thời có lợi thế rõ rệt so với khóa dài hạn lưu trong repository secret:

1. Credential tự hết hạn sau một khoảng thời gian được giới hạn.
2. Không cần duy trì một khóa cloud tĩnh trong kho secret CI cho mọi lần chạy.
3. Có thể cấp quyền theo job, repository, ref hoặc môi trường dựa trên claim.
4. Dễ liên kết sự kiện sử dụng credential với run ID, workflow và danh tính workload.
5. Khi job kết thúc, credential thường không còn hữu ích sau thời hạn session.

Nhưng các lợi ích này chỉ giới hạn một phần tác động. Nếu mã độc chạy trong job có quyền yêu cầu OIDC token, nó có thể lấy token và trao đổi ngay trong lúc job đang hoạt động. Nếu role có quyền quá rộng, mã độc có thể đọc dữ liệu, ghi artifact hoặc thay đổi môi trường trước khi credential hết hạn. Nếu trust policy cho phép mọi branch hoặc mọi workflow, kẻ tấn công chỉ cần đưa mã vào một ngữ cảnh được chấp nhận để nhận credential mới mỗi lần chạy.

| Kiểm soát | Rủi ro được giảm | Rủi ro vẫn còn nếu cấu hình rộng |
|---|---|---|
| Token OIDC ngắn hạn | Credential bị lộ khó dùng lâu dài | Kẻ tấn công có thể lấy token mới khi job tiếp tục chạy |
| Audience cụ thể | Giảm khả năng dùng token sai dịch vụ | Trust policy vẫn có thể chấp nhận quá nhiều workload cho audience đó |
| Subject có repository | Hạn chế token đến một repository | Mọi branch, workflow hoặc event trong repository có thể vẫn được chấp nhận |
| Điều kiện branch/tag | Hạn chế nguồn revision | Nhánh/tag có thể thay đổi hoặc chứa mã chưa được review theo kỳ vọng |
| Role riêng theo job | Giảm quyền của credential | Role vẫn nguy hiểm nếu quyền tài nguyên và hành động quá rộng |
| Session duration ngắn | Thu hẹp thời gian sử dụng credential | Không ngăn hành động nguy hiểm xảy ra trong cửa sổ ngắn đó |

Thời hạn ngắn là một lớp phòng vệ, không thay thế trust policy chặt và quyền role tối thiểu.

## 3. Trust policy rộng tạo ra đường cấp credential ngoài dự kiến

Trust policy trả lời câu hỏi: **những workload nào được phép đổi token lấy credential?** Nếu policy chỉ kiểm tra issuer mà không giới hạn subject hoặc claims, bất kỳ workflow nào có thể nhận token từ issuer đó có thể trở thành ứng viên được cấp quyền.

Các mẫu cấu hình rủi ro thường gặp:

- Chấp nhận mọi subject thuộc một tổ chức hoặc mọi repository, dù role chỉ phục vụ một ứng dụng.
- Dùng wildcard quá rộng cho branch, tag, environment hoặc workflow.
- Chỉ kiểm tra repository nhưng bỏ qua ref và loại event.
- Chấp nhận audience chung được nhiều dịch vụ hoặc workflow sử dụng mà không có lý do.
- Cho phép mọi workflow trong repository, kể cả workflow có thể chạy mã pull request chưa tin cậy.
- Tin rằng tên branch hoặc tag đã được bảo vệ trong khi quyền tạo, sửa hoặc xóa tag chưa được kiểm soát.
- Cấp role có quyền quản trị rộng dù workflow chỉ cần ghi một package hoặc triển khai một service.

Ví dụ, một policy chấp nhận `repo:acme/*` có thể mở rộng quyền cho mọi repository thuộc tổ chức `acme`. Nếu chỉ `payments-api` cần publish, việc chấp nhận cả tổ chức làm tăng đáng kể số workflow có thể thử lấy role. Tương tự, policy chấp nhận mọi branch của `payments-api` có thể cho phép workflow từ branch thử nghiệm nhận credential release nếu các điều kiện khác không giới hạn.

Không nên đánh giá trust policy chỉ bằng độ dài của token hoặc thời hạn session. Cần xem tập workload thực sự có thể thỏa điều kiện và những hành động chúng có thể thực hiện sau khi nhận role.

## 4. Kiểm tra issuer, audience và subject chính xác

### Issuer

Chỉ tin issuer chính thức và đúng tenant/instance cần sử dụng. Nếu hệ thống có nhiều tổ chức, GitHub Enterprise Server instance, CI tenant hoặc môi trường, cần xác định issuer cụ thể. Không chấp nhận issuer chỉ vì tên miền có vẻ giống hoặc vì token được gửi từ mạng nội bộ.

Dịch vụ đích cần xác minh chữ ký token bằng khóa công khai tương ứng, kiểm tra thời hạn (`exp`, `nbf`, `iat` theo khả năng của nền tảng) và xử lý việc xoay vòng khóa theo metadata của issuer. Không tự triển khai kiểm tra JWT bằng cách chỉ giải mã payload; nội dung JWT có thể đọc được mà không cần xác minh chữ ký.

### Audience

Audience cần đại diện cho đúng dịch vụ nhận token. Tránh dùng một audience chung cho nhiều hệ thống nếu không có yêu cầu kiến trúc rõ ràng. Nếu registry và deployment service có thể dùng audience riêng, hãy tách để token phát hành cho một dịch vụ không thể được dùng ở dịch vụ còn lại.

Audience không thay thế subject. Một token có `aud` đúng nhưng được phát hành cho repository hoặc workflow không phù hợp vẫn phải bị từ chối. Dịch vụ đích cần kiểm tra cả audience lẫn danh tính workload.

### Subject và claims

Subject nên xác định chính xác workload được phép. Với CI, các thuộc tính hữu ích có thể gồm repository ID, repository owner ID, ref, ref type, workflow, reusable workflow, environment, event name và runner environment. Claim thực tế phụ thuộc issuer và có thể không phải claim nào cũng được nhà cung cấp cloud hỗ trợ làm điều kiện policy.

Khi có thể, ưu tiên ID bất biến cho repository/owner thay vì chỉ dựa vào tên có thể đổi hoặc được chuyển giao. Tên repository, branch và tag vẫn hữu ích để con người đọc policy, nhưng cần hiểu quy tắc của nền tảng khi repository đổi tên, chuyển owner hoặc tag bị di chuyển.

Với GitHub Actions, subject mặc định có thể thay đổi theo ngữ cảnh, ví dụ ref, environment hoặc pull request. Các claim như `repository`, `repository_id`, `repository_owner_id`, `ref`, `ref_type`, `event_name`, `workflow`, `environment`, `job_workflow_ref` và `runner_environment` có thể giúp mô tả ngữ cảnh, nhưng claim nào có thể kiểm tra còn tùy cấu hình và dịch vụ đích. Không sao chép một chuỗi `sub` mẫu mà không xác minh token thực tế của workflow đang dùng.

## 5. Giới hạn theo repository, ref và workflow

Một trust policy cho pipeline phát hành nên mô tả workload cụ thể thay vì chấp nhận mọi hoạt động trong repository. Hãy xác định:

- Repository/owner nào được phép yêu cầu credential.
- Branch hoặc tag nào được phép phát hành.
- Workflow file hoặc reusable workflow nào được phép sử dụng danh tính.
- Event nào được phép kích hoạt job có quyền cao.
- Environment nào phải được tham chiếu và bảo vệ.
- Runner environment hoặc runner group nào phù hợp, nếu issuer cung cấp claim đáng tin cậy.

Ví dụ, role publish của `payments-api` có thể chỉ được cấp cho workflow release đã được review, chạy trên tag release được bảo vệ và gắn với environment `release`. Một workflow kiểm thử trên pull request không nên thỏa điều kiện này, dù nó thuộc cùng repository.

Đường dẫn workflow cũng cần được bảo vệ bằng review. Nếu người không được phép có thể sửa file workflow được trust policy tin cậy, họ có thể thay đổi cách job chạy hoặc thêm bước lấy credential. Dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu nhóm chịu trách nhiệm review thay đổi đối với workflow phát hành, script xác thực và cấu hình deployment.

Khi dùng reusable workflow, xác minh workflow gọi và workflow được gọi. Nếu dịch vụ đích hỗ trợ claim `job_workflow_ref` hoặc thông tin workflow tương đương, ràng buộc đến workflow dùng lại đã được kiểm duyệt. Tránh chỉ tin repository caller nếu caller có thể gọi một reusable workflow tùy ý hoặc thay đổi workflow được tham chiếu.

## 6. Pull request, fork và các ngữ cảnh đặc biệt

Pull request thường chứa mã do người đóng góp kiểm soát. Ngay cả khi người tạo pull request có tài khoản trong tổ chức, revision vẫn cần được xem xét theo policy trước khi chạy với credential phát hành.

Một số ngữ cảnh cần được phân biệt:

| Ngữ cảnh | Rủi ro | Quy tắc trust nên xem xét |
|---|---|---|
| Pull request từ fork | Mã và tham số do bên ngoài repository kiểm soát | Không cấp role publish/deploy; chạy trong runner cô lập với quyền thấp |
| Pull request nội bộ | Contributor có tài khoản nhưng mã chưa chắc đã được review | Không dùng membership làm điều kiện duy nhất để cấp credential |
| Push vào branch được bảo vệ | Mã đã qua một số policy nhưng vẫn có thể có lỗi hoặc hành vi độc hại | Kiểm tra đúng branch/ref, workflow và gate trước khi cấp role |
| Tag release | Tag có thể được tạo hoặc di chuyển bởi principal có quyền | Giới hạn người tạo tag, bảo vệ tag và xác minh commit SHA |
| Workflow dispatch | Người kích hoạt có thể chọn input hoặc ref | Allowlist ref/input và yêu cầu environment protection cho quyền cao |
| Schedule | Workflow chạy tự động theo cấu hình hiện tại | Xác định ref cố định, bảo vệ workflow và rà soát quyền định kỳ |
| Workflow được gọi lại | Caller có thể truyền input hoặc gọi workflow khác | Kiểm tra workflow identity và quyền được truyền sang callee |

Không cấp OIDC permission cho job chạy mã pull request nếu job không cần truy cập dịch vụ bên ngoài. Nếu một job có `id-token: write`, mọi bước trong job có thể có cơ hội yêu cầu token theo cơ chế của nền tảng. Do đó, giữ job có OIDC thật nhỏ, không chạy script hoặc action chưa tin cậy trong cùng job và pin action bên ngoài theo commit SHA.

## 7. Giới hạn quyền của role sau khi trust policy đạt

Trust policy chỉ quyết định ai được nhận credential. Role policy quyết định credential đó có thể làm gì. Cả hai đều cần chặt.

Ví dụ, role publish chỉ cần ghi image vào `registry/payments-api/releases`. Nó không cần quyền xóa mọi image trong registry, quản trị user, đọc secret production hoặc triển khai cluster. Role deploy staging chỉ cần cập nhật namespace staging của một ứng dụng; không cần quyền truy cập production hoặc quản trị toàn cluster.

| Workload | Role phù hợp | Quyền nên tránh |
|---|---|---|
| Build | Đọc dependency và ghi output tạm của lần build | Ghi registry phát hành hoặc deploy |
| Publish | Ghi artifact vào namespace được chỉ định | Xóa artifact khác, quản trị registry hoặc đọc secret production |
| Sign/attest | Ký digest/provenance đã xác định | Đọc khóa ký thô hoặc ký tùy ý mọi artifact |
| Deploy staging | Đọc digest và cập nhật staging | Quyền production hoặc quyền quản trị cloud toàn cục |
| Deploy production | Đọc artifact đã duyệt và cập nhật tài nguyên cụ thể | Ghi source, thay trust policy hoặc cấp role cho workload khác |

Giới hạn cả hành động lẫn tài nguyên. Một policy `write` trên toàn bộ account hoặc project có thể quá rộng dù chỉ cấp cho một workflow. Dùng ARN, resource ID, repository, namespace hoặc đối tượng cụ thể nếu dịch vụ hỗ trợ. Tránh wildcard `*` trong permission của role trừ khi có lý do kỹ thuật rõ ràng, phạm vi được đánh giá và kiểm soát bù trừ.

Nếu cần nhiều giai đoạn, tạo role riêng cho publish, sign và deploy. Tách role giúp audit biết credential nào thực hiện thao tác nào và hạn chế một job bị xâm nhập có thể thay đổi cả artifact lẫn môi trường đích.

## 8. Ví dụ trust policy khái niệm

Policy quá rộng có thể trông như sau:

```yaml
federation:
  issuer: https://ci.example/oidc
  audience: cloud
  subject: "repo:acme/*"
  role:
    permissions:
      - "*"
```

Đây là ví dụ minh họa một cấu hình rủi ro, không phải policy hợp lệ cho nhà cung cấp cụ thể. Nó chấp nhận nhiều repository và gắn với role có quyền không giới hạn. Token ngắn hạn không khắc phục được việc mọi workload trong phạm vi subject có thể nhận quyền quá lớn.

Một mô hình chặt hơn nên thể hiện ý định cụ thể:

```yaml
federation:
  issuer: https://ci.example/oidc
  audience: artifact-publisher
  subject:
    repository_id: "REPOSITORY_ID_FOR_PAYMENTS_API"
    ref: "refs/tags/v*"
    workflow: ".github/workflows/release.yml"
    environment: "release"
  role:
    permissions:
      - action: "artifact:write"
        resource: "registry/payments-api/releases"
    session_duration: short
```

Đây cũng là YAML khái niệm, không phải schema chuẩn. Claim và cú pháp condition khác nhau giữa GitHub, GitLab, cloud provider và registry. Hãy ánh xạ các điều kiện sang claim thực tế mà issuer phát hành và dịch vụ đích có thể kiểm tra. Nếu issuer không cung cấp một claim cần thiết, bổ sung kiểm soát ở workflow/repository/environment hoặc chọn mô hình liên kết danh tính khác phù hợp.

Một policy thực tế cần kiểm tra đồng thời:

1. Issuer chính xác và chữ ký hợp lệ.
2. Audience đúng dịch vụ đích.
3. Repository/owner hoặc ID bất biến đúng.
4. Ref/tag được bảo vệ và đúng loại sự kiện.
5. Workflow/reusable workflow đúng phiên bản hoặc nguồn được phê duyệt.
6. Environment đúng và protection rule đã đạt.
7. Role chỉ có quyền trên tài nguyên cần thiết.
8. Session có thời hạn ngắn phù hợp với thời gian công việc.

## 9. Ví dụ GitHub Actions dùng OIDC với job riêng

Đoạn workflow sau minh họa việc giới hạn OIDC permission vào job phát hành. Các giá trị `PINNED_COMMIT_SHA` là placeholder; phải thay bằng SHA đầy đủ đã được kiểm duyệt trước khi sử dụng. Trust policy cloud và environment protection cần được cấu hình riêng.

```yaml
name: release-with-federation

on:
  push:
    tags:
      - "v*"

permissions: {}

jobs:
  verify:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          persist-credentials: false
      - run: ./ci/test-and-build.sh
      - run: ./ci/verify-release-inputs.sh

  publish:
    needs: verify
    runs-on: ubuntu-24.04
    environment: release
    permissions:
      contents: read
      id-token: write
      packages: write
    steps:
      - uses: actions/checkout@PINNED_COMMIT_SHA
        with:
          persist-credentials: false
      - run: ./ci/verify-artifact-digest-and-provenance.sh
      - run: ./ci/exchange-oidc-and-publish.sh
```

Điểm cần lưu ý:

- Workflow chỉ được kích hoạt bởi tag theo quy ước `v*`; quyền tạo và sửa tag cần được bảo vệ ở repository.
- `permissions: {}` đặt quyền mặc định về mức không cấp; job `verify` chỉ đọc nội dung repository.
- Chỉ job `publish` có `id-token: write`, nên job test/build không có nhu cầu OIDC sẽ không nhận quyền yêu cầu token.
- `environment: release` chỉ tham chiếu môi trường. Required reviewers và allowed tags/branches phải được cấu hình trong nền tảng.
- Job publish phải xác minh digest và provenance của artifact trước khi ghi registry.
- Cloud trust policy phải kiểm tra issuer, audience, subject, repository/ref/workflow/environment phù hợp và cấp role chỉ ghi namespace release.
- `packages: write` là permission của GitHub package; quyền cloud/registry bên ngoài vẫn phải được giới hạn riêng.

Trong hệ thống thực tế, nên tránh checkout và thực thi lại script từ revision khác trong job publish nếu script đó không nằm trong revision đã được xác minh. Nếu job publish cần lấy artifact từ job verify, tải artifact theo run ID và xác minh digest, commit SHA cùng provenance trước khi sử dụng. Không dùng tên artifact làm bằng chứng duy nhất.

## 10. Những kiểu tấn công mà token ngắn hạn không ngăn được

### Workflow không đáng tin nhận token hợp lệ

Nếu trust policy chấp nhận mọi workflow trong repository, người có thể sửa hoặc kích hoạt một workflow khác có thể khiến job đó nhận role. Token được issuer ký hợp lệ nhưng workload không phải workflow phát hành dự kiến. Ràng buộc workflow/ref/environment và bảo vệ file workflow giúp thu hẹp đường này.

### Dependency hoặc action bị xâm nhập trong job có OIDC

Một action hoặc dependency độc hại chạy trong job được cấp `id-token: write` có thể yêu cầu OIDC token và sử dụng nó trong thời gian job hoạt động. Pin action, khóa dependency, giảm số bước trong job có OIDC và tách job cấp quyền giúp giảm khả năng này.

### Credential bị lấy trong cửa sổ session

Mã độc có thể lấy credential tạm thời ngay sau khi job đổi token và sử dụng nó trước khi hết hạn. Session ngắn hơn thu hẹp thời gian, nhưng role cần giới hạn hành động và tài nguyên để giảm tác động ngay cả khi credential bị sử dụng.

### Confused deputy giữa nhiều dịch vụ

Nếu nhiều dịch vụ chấp nhận cùng audience hoặc cùng subject quá rộng, token được cấp cho một mục đích có thể bị sử dụng ở dịch vụ khác. Tách audience và trust policy theo dịch vụ, đồng thời xác minh token ở đúng endpoint, giúp tránh việc một dịch vụ trở thành trung gian cấp quyền ngoài ý muốn.

### Tag hoặc branch bị thay đổi

Trust policy có thể cho phép `refs/tags/v*`, nhưng nếu principal không phù hợp có thể tạo hoặc di chuyển tag thì một commit ngoài quy trình có thể thỏa điều kiện. Bảo vệ tag, giới hạn người tạo và xác minh tag trỏ đến commit được review. Khi có thể, ghi nhận revision SHA trong provenance và không dựa vào tên tag như định danh nội dung.

### Quyền role quá rộng

Ngay cả khi chỉ một workflow tin cậy nhận được token, role có thể có quyền quản trị account, xóa registry hoặc deploy nhiều ứng dụng. Hạn chế role theo hành động và resource, không dựa vào độ tin cậy của workflow để biện minh cho quyền toàn cục.

## 11. Đánh giá và kiểm thử trust policy

Trust policy cần được kiểm tra như một phần của cấu hình bảo mật. Việc đọc YAML hoặc IAM policy bằng mắt chưa đủ nếu không xác minh claim thực tế và quyền hiệu lực.

Quy trình kiểm tra nên gồm:

1. Liệt kê các workflow cần federation và dịch vụ đích mà chúng truy cập.
2. Xác định issuer, subject, audience và các claim mà issuer thực sự phát hành.
3. Thu thập token claims trong môi trường thử nghiệm an toàn; không ghi token đầy đủ hoặc secret vào log.
4. Viết policy với điều kiện chính xác; dùng equality khi có thể và wildcard hẹp chỉ khi cần.
5. Kiểm tra trường hợp hợp lệ: đúng repository, ref, workflow, environment và audience phải được chấp nhận.
6. Kiểm tra trường hợp không hợp lệ: repository khác, branch khác, pull request từ fork, workflow khác, audience khác và environment không được bảo vệ phải bị từ chối.
7. Kiểm tra role policy sau khi token được chấp nhận: chỉ hành động và tài nguyên dự kiến được phép.
8. Kiểm tra thời hạn session, khả năng revoke và log của dịch vụ đích.
9. Lưu policy version, người review, kết quả kiểm thử và chủ sở hữu.

Một bộ test policy nên có cả trường hợp dương và âm. Nếu chỉ kiểm tra rằng workflow release nhận được role, nhóm có thể bỏ sót việc một branch thử nghiệm cũng nhận được role. Các trường hợp âm giúp phát hiện wildcard quá rộng và claim không được ràng buộc.

## 12. Giám sát việc sử dụng credential liên kết

Sau khi cấp credential, cần giám sát cách nó được sử dụng. Audit log của cloud hoặc registry nên liên kết được principal/role session với các claim hoặc session tag từ OIDC nếu nền tảng hỗ trợ.

Ghi nhận tối thiểu:

- Issuer, audience, subject và các claim được dùng trong quyết định trust.
- Repository ID/name, ref, workflow và environment tương ứng.
- Run ID, job ID và thời điểm yêu cầu token/đổi credential.
- Role được cấp, session duration và permission policy áp dụng.
- Tài nguyên, hành động, kết quả và địa chỉ nguồn theo khả năng của dịch vụ.
- Artifact digest, registry hoặc môi trường bị tác động.

Không ghi JWT đầy đủ, access key, session secret hoặc credential vào log. Token có thể chứa thông tin nội bộ và bản thân nó là bearer credential trong thời gian còn hiệu lực. Nếu cần điều tra, dùng ID sự kiện, role session name, run ID và claim metadata đã được lọc.

Thiết lập cảnh báo cho các tình huống như role được sử dụng từ repository/ref không dự kiến, số lần assume role tăng bất thường, hành động xóa hoặc quản trị ngoài nhiệm vụ, session được tạo từ workflow mới, hay credential phát hành được dùng để triển khai môi trường không tương ứng.

## 13. Ứng phó khi trust policy quá rộng hoặc credential bị lạm dụng

Khi phát hiện policy chấp nhận workload không phù hợp hoặc credential bị sử dụng bất thường:

1. Xác định issuer, subject, audience, role và tài nguyên bị ảnh hưởng.
2. Tạm thời thu hẹp hoặc vô hiệu hóa trust binding có rủi ro nếu cần ngăn cấp credential mới.
3. Thu hồi session/credential còn hiệu lực theo khả năng của nhà cung cấp; không chỉ chờ token OIDC hết hạn nếu role session đã được cấp riêng.
4. Rà soát audit log để tìm lần assume role, publish, sửa tag hoặc deploy liên quan.
5. Kiểm tra artifact theo digest, provenance và môi trường đã nhận artifact.
6. Xác định workflow, action, dependency hoặc tài khoản đã tạo đường lấy token.
7. Cập nhật trust policy và role policy; kiểm thử lại cả trường hợp hợp lệ lẫn không hợp lệ.
8. Xoay vòng credential tĩnh có thể đã bị truy cập và rà soát các secret liên quan.
9. Ghi nhận thời điểm, người xử lý, phạm vi ảnh hưởng và bằng chứng kiểm toán.

Thu hẹp trust policy có thể làm gián đoạn pipeline nếu điều kiện hiện tại đang được dùng bởi nhiều workflow. Trước khi thay đổi trên diện rộng, xác định các workload hợp lệ, tạo policy mục tiêu và kiểm thử trong phạm vi kiểm soát. Trong sự cố đang diễn ra, ưu tiên ngăn cấp credential ngoài dự kiến rồi khôi phục từng workload hợp lệ theo policy chặt.

## 14. Những lỗi cấu hình thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Chỉ kiểm tra issuer | Mọi workflow từ issuer có thể trở thành ứng viên | Kiểm tra thêm audience, subject và claims |
| Subject chấp nhận mọi repository | Một pipeline khác có thể nhận role ngoài dự kiến | Giới hạn repository/owner hoặc ID cụ thể |
| Subject chấp nhận mọi branch | Branch thử nghiệm có thể lấy credential release | Ràng buộc ref/tag và bảo vệ nguồn phát hành |
| Chấp nhận audience dùng chung | Token có thể bị sử dụng ở dịch vụ không dự kiến | Dùng audience riêng và xác minh tại dịch vụ đích |
| Không ràng buộc workflow | Workflow mới hoặc bị sửa có thể yêu cầu role | Giới hạn workflow/reusable workflow và bảo vệ file cấu hình |
| Cấp OIDC cho job chạy mã PR | Mã chưa tin cậy có thể lấy token | Tách job PR khỏi job có OIDC; không cấp token không cần thiết |
| Role có quyền `*` | Token hợp lệ có thể thay đổi nhiều tài nguyên | Giới hạn action và resource cụ thể |
| Chỉ dựa vào thời hạn token | Hành động nguy hiểm có thể xảy ra ngay trong session | Kết hợp trust policy chặt, role hẹp và giám sát |
| Không kiểm thử trường hợp bị từ chối | Wildcard hoặc claim sai không bị phát hiện | Test policy với repository/ref/workflow/audience không hợp lệ |
| Không liên kết log CI và cloud | Khó truy ra workflow nào đã nhận role | Gắn run ID, subject, role session và artifact digest |

## 15. Checklist thiết kế identity federation

- [ ] Issuer chính xác, chữ ký và thời hạn token được xác minh.
- [ ] Audience được giới hạn theo dịch vụ đích.
- [ ] Subject và claims xác định repository/workload cụ thể.
- [ ] Ref, branch/tag và event được giới hạn theo nhiệm vụ.
- [ ] Workflow hoặc reusable workflow được ràng buộc khi nền tảng hỗ trợ.
- [ ] Environment claim và protected environment được cấu hình cho quyền phát hành/production.
- [ ] Workflow file, script phát hành và policy trust được bảo vệ bằng review phù hợp.
- [ ] Job chạy mã không tin cậy không có quyền yêu cầu OIDC token.
- [ ] Role policy chỉ cho phép hành động và tài nguyên cần thiết.
- [ ] Publish, sign, staging deploy và production deploy dùng role riêng khi cần.
- [ ] Session duration ngắn phù hợp nhưng không được xem là biện pháp duy nhất.
- [ ] Có test dương và âm cho trust policy.
- [ ] Audit log liên kết claim, run ID, role session, artifact digest và hành động.
- [ ] Có quy trình thu hẹp trust, revoke session và điều tra khi credential bị lạm dụng.

Token ngắn hạn chỉ giới hạn thời gian credential có thể được sử dụng. Trust policy quyết định workload nào được nhận credential; role policy quyết định credential đó có thể làm gì. Khi policy chỉ chấp nhận đúng issuer, audience, repository, ref, workflow và môi trường cần thiết, đồng thời role bị giới hạn theo tài nguyên, identity federation mới giảm được rủi ro khóa dài hạn mà không mở ra một đường cấp quyền rộng cho toàn bộ pipeline.
