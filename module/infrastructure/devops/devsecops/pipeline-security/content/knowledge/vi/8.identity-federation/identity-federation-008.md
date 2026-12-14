# Ánh xạ danh tính sang vai trò có quyền tối thiểu

Trong module **DEVSECOPS_PIPELINE_SECURITY**, liên kết danh tính (identity federation) cho phép một workload trong pipeline chứng minh danh tính với nhà cung cấp dịch vụ khác mà không phải lưu một khóa truy cập dài hạn trong repository. Tuy nhiên, xác thực thành công chỉ cho biết bên gọi đáp ứng điều kiện danh tính. Hệ thống đích vẫn phải quyết định workload đó được làm gì và trên tài nguyên nào.

Ánh xạ danh tính sang vai trò là bước biến các thuộc tính đã xác minh của người dùng hoặc workload thành quyền cụ thể. Nếu mọi workflow thuộc cùng một tổ chức đều được ánh xạ vào role quản trị, federation chỉ thay thế cách lấy credential mà không giảm rủi ro. Một cấu hình an toàn cần ràng buộc issuer, audience, repository, workflow, ref, environment và các claim phù hợp; sau đó ánh xạ chính xác workload vào role chỉ có những quyền cần cho nhiệm vụ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt xác thực danh tính, federation và quyết định cấp quyền.
- Xác định claim đáng tin cậy để ánh xạ workload vào vai trò trong SCM, registry và cloud.
- Thiết kế role theo nhiệm vụ, tài nguyên và môi trường với quyền tối thiểu.
- Viết quy tắc ánh xạ có điều kiện chặt chẽ, tránh wildcard và claim quá rộng.
- Kiểm thử cả trường hợp được phép và bị từ chối, đồng thời lưu bằng chứng về danh tính và quyền hiệu lực.
- Quản lý vòng đời trust relationship, role mapping và ngoại lệ khi workflow hoặc repository thay đổi.

## 1. Tách xác thực khỏi phân quyền

Ba khái niệm cần được phân biệt:

1. **Xác thực (authentication):** xác minh bên gọi là ai. Với federation, workload thường trình một token có chữ ký do identity provider phát hành.
2. **Liên kết danh tính (federation):** hệ thống đích tin cậy một identity provider cụ thể và chấp nhận token khi issuer, audience, chữ ký, thời hạn và các điều kiện khác hợp lệ.
3. **Phân quyền (authorization):** ánh xạ danh tính đã xác minh sang role hoặc policy xác định hành động được phép trên tài nguyên cụ thể.

Một token OIDC hợp lệ không đồng nghĩa workload được phép đọc mọi repository, ghi mọi package hoặc deploy production. Token chỉ cung cấp các claim để hệ thống đích đánh giá. Role được nhận và policy gắn với role mới quyết định quyền thực tế.

| Lớp | Câu hỏi | Ví dụ trong CI/CD |
|---|---|---|
| Identity provider | Ai phát hành bằng chứng danh tính? | Nền tảng CI phát hành OIDC token cho một workflow run. |
| Federation trust | Hệ thống đích có chấp nhận issuer/audience và token này không? | Cloud IAM tin issuer của nền tảng CI và chỉ chấp nhận audience dành cho dịch vụ đó. |
| Claim validation | Token đại diện repository, workflow, ref và environment nào? | Workflow phát hành của repository `service-api`, chạy từ ref được bảo vệ. |
| Role mapping | Danh tính đã xác minh được nhận vai trò nào? | Role `package-publisher-service-api`. |
| Resource policy | Role đó được làm gì trên tài nguyên nào? | Chỉ được ghi package trong namespace `service-api`. |

Không nên gộp tất cả lớp thành một điều kiện chung như “token từ tổ chức hợp lệ”. Nếu trust policy quá rộng, bất kỳ workflow nào thỏa điều kiện chung đều có thể nhận role nhạy cảm.

## 2. Các claim thường dùng khi ánh xạ workload

OIDC token có các claim chuẩn và claim riêng do identity provider cung cấp. Tên claim và cách tạo subject phụ thuộc nền tảng, sự kiện, cấu hình và phiên bản. Cần đọc token schema và tài liệu hiện hành của nhà cung cấp trước khi xây dựng policy; không suy luận cấu trúc claim chỉ từ tên workflow hiển thị trong giao diện.

| Claim/thuộc tính | Ý nghĩa | Cách dùng khi phân quyền |
|---|---|---|
| `iss` (issuer) | Nhà cung cấp phát hành token | Chỉ tin issuer chính xác đã được cấu hình. |
| `aud` (audience) | Dịch vụ hoặc mục đích mà token được phát hành cho | Yêu cầu audience đúng với federation endpoint; tránh chấp nhận audience tùy ý. |
| `sub` (subject) | Danh tính chủ thể theo quy ước của issuer | Ràng buộc chính xác repository, workflow, ref hoặc environment theo cấu trúc subject của nền tảng. |
| Repository identity | Tổ chức và repository nguồn | Dùng định danh ổn định hoặc ID khi nền tảng hỗ trợ; không chỉ dựa trên tên repository có thể đổi. |
| Ref / branch / tag | Revision hoặc tham chiếu kích hoạt workflow | Giới hạn theo nhánh/tag được bảo vệ và kiểm tra ref thực tế. |
| Workflow identity | Workflow hoặc reusable workflow đã chạy | Chỉ cho phép workflow phát hành được quản lý và phê duyệt. |
| Environment | Môi trường mà job yêu cầu | Dùng làm điều kiện bổ sung cho role staging/production. |
| Actor / initiator | Người hoặc ứng dụng kích hoạt | Có thể dùng cho kiểm soát bổ sung; không dùng riêng actor để chứng minh mã an toàn. |
| Run / job identity | Định danh lần chạy hoặc job | Hỗ trợ audit, chống nhầm lẫn giữa các lần chạy và liên kết bằng chứng. |

Claim chỉ có giá trị khi issuer được tin cậy và cách tạo claim không thể bị bên gọi tùy ý giả mạo. Ví dụ, một workflow không được phép tự khai báo `environment=production` trong dữ liệu đầu vào rồi dùng chuỗi đó làm bằng chứng; environment phải đến từ claim do nền tảng CI xác nhận theo cấu hình được bảo vệ.

### Ưu tiên thuộc tính ổn định và có thể xác minh

Tên repository, tên nhánh, tên workflow và tên environment có thể đổi. Nếu nền tảng cung cấp ID bất biến hoặc claim subject được ràng buộc chặt chẽ, hãy ưu tiên chúng. Nếu buộc phải dùng tên, cần có quy trình cập nhật trust policy khi đổi tên và xác minh rằng tên cũ không được tái sử dụng để nhận quyền ngoài dự kiến.

Với GitHub Actions, cấu trúc `sub` có thể phụ thuộc trigger và environment; định dạng subject có thể được tùy chỉnh ở cấp tổ chức hoặc repository. Vì vậy, cần kiểm tra token thực tế từ một workflow thử nghiệm và cấu hình trust condition theo đúng mẫu đang được sử dụng. Không sao chép một chuỗi subject mẫu từ dự án khác mà không xác minh.

## 3. Thiết kế role theo nhiệm vụ

Role nên mô tả một nhiệm vụ cụ thể, một phạm vi tài nguyên và tập hành động tối thiểu. Tránh role chung như `ci-admin`, `pipeline-full-access` hoặc `release-all` nếu có thể tách thành các vai trò hẹp hơn.

Ví dụ các role thường gặp:

| Role | Nhiệm vụ | Quyền nên có | Quyền không nên có mặc định |
|---|---|---|---|
| `source-reader` | Checkout và kiểm tra source | Đọc repository cụ thể | Ghi source, publish, deploy, bypass. |
| `source-pr-writer` | Bot tạo nhánh hoặc pull request | Đọc và ghi nhánh làm việc trong repository được giao | Bypass branch protection, publish, deploy production. |
| `scan-result-writer` | Đăng kết quả scan | Ghi kết quả scan hoặc check cụ thể | Ghi source, package admin, deploy. |
| `package-publisher` | Publish package đã xác minh | Ghi một package/namespace được phép | Ghi source, xóa package khác, deploy production. |
| `artifact-reader` | Đọc artifact để xác minh hoặc triển khai | Đọc digest/package được chỉ định | Ghi package, quản trị registry. |
| `deploy-staging` | Triển khai staging | Cập nhật tài nguyên staging trong phạm vi | Truy cập production, ghi source, publish. |
| `deploy-production` | Triển khai production | Thay đổi workload production được chỉ định | Ghi source, ghi package, quản trị toàn cloud account. |
| `signing-requester` | Yêu cầu ký artifact | Gửi digest tới dịch vụ ký theo policy | Truy cập trực tiếp khóa riêng hoặc ký dữ liệu tùy ý. |

Role có thể được chia nhỏ hơn theo repository, namespace, project hoặc service. Một publisher của `service-api` không nên có quyền ghi package `billing-api`. Một deployer staging không nên nhận role production chỉ vì hai workflow dùng chung một file YAML.

### Tách role theo hành động và tài nguyên

Khi định nghĩa role, ghi rõ:

- Chủ thể được phép nhận role.
- Hành động cụ thể: read, write, upload, sign, deploy, delete hoặc approve.
- Tài nguyên và phạm vi: repository, package, namespace, cluster, project hoặc environment.
- Điều kiện thời gian, branch/ref, workflow và approval.
- Cách ghi audit và chủ sở hữu role.
- Ngày rà soát và điều kiện thu hồi.

Nếu một role có quyền wildcard như `*` trên toàn account hoặc toàn registry, phải có lý do rõ ràng và biện pháp bù trừ. Đối với pipeline thường xuyên, role theo resource scope cụ thể sẽ giảm đáng kể tác động khi token bị đánh cắp.

## 4. Ánh xạ claim sang role

Role mapping là tập quy tắc quyết định một danh tính đã xác thực nhận role nào. Một mapping nên có điều kiện dương tính cụ thể và điều kiện loại trừ các ngữ cảnh không được phép.

Ví dụ về logic mapping ở mức khái niệm:

| Nguồn danh tính | Điều kiện bắt buộc | Role được nhận |
|---|---|---|
| Workflow kiểm tra pull request | Issuer/audience đúng; repository đúng; sự kiện PR; không có environment production; workflow validation đã duyệt | `source-reader` |
| Workflow tạo pull request tự động | Repository đúng; workflow bot đã duyệt; ref thuộc nhánh làm việc; phạm vi ghi giới hạn | `source-pr-writer` |
| Workflow publish | Repository đúng; workflow release đúng; ref/commit đáp ứng policy phát hành; security gate đạt | `package-publisher` |
| Workflow deploy staging | Repository và workflow deploy đúng; environment staging; artifact digest đã xác minh | `deploy-staging` |
| Workflow deploy production | Repository và workflow release đúng; environment production; approval đã hoàn tất; provenance hợp lệ | `deploy-production` |

Không ánh xạ một claim riêng lẻ như `repository_owner` hoặc `actor` thành role nhạy cảm. Nhiều repository hoặc workflow khác nhau có thể cùng một owner hoặc actor. Cần kết hợp nhiều thuộc tính độc lập, đặc biệt với role publish, signing và production deploy.

### Ví dụ policy mapping dạng khái niệm

Đoạn YAML sau minh họa cách mô tả ý định policy. Đây không phải cú pháp thực thi chung cho AWS IAM, Azure, Google Cloud hay một nền tảng CI cụ thể; cần chuyển thành trust policy và role policy theo schema của nhà cung cấp:

```yaml
federation:
  issuer: https://token.actions.example
  audience: cloud-deploy-service

role_mappings:
  - role: source-reader
    when:
      repository_id: "repo-id-service-api"
      workflow_ref: ".github/workflows/validate.yml"
      event_type: pull_request
    permissions:
      - repository:contents:read

  - role: package-publisher
    when:
      repository_id: "repo-id-service-api"
      workflow_ref: ".github/workflows/release.yml"
      ref: "refs/heads/main"
      environment: release
      security_gate: passed
    permissions:
      - package:service-api:write

  - role: deploy-production
    when:
      repository_id: "repo-id-service-api"
      workflow_ref: ".github/workflows/deploy.yml"
      environment: production
      approval: approved
      provenance: verified
    permissions:
      - deployment:service-api:production
```

Trong policy thật, không phải claim nào trong ví dụ cũng được identity provider phát hành trực tiếp. `security_gate`, `approval` và `provenance` có thể cần được kiểm tra bởi hệ thống policy hoặc workflow gate độc lập thay vì được tin như claim tự khai báo. Không cho phép job tự tạo biến môi trường `approval=approved` hoặc `security_gate=passed` rồi dùng chúng làm bằng chứng phân quyền.

## 5. Ràng buộc federation trust policy

Trust policy xác định issuer nào được tin và điều kiện nào cho phép token nhận một role. Hãy thiết kế theo nguyên tắc từ chối mặc định:

- Chỉ đăng ký issuer chính xác; kiểm tra chữ ký qua metadata/JWKS của issuer theo cơ chế nhà cung cấp.
- Yêu cầu audience chính xác cho dịch vụ đích.
- Giới hạn subject/repository/workflow/ref/environment theo nhu cầu role.
- Tránh wildcard cho tổ chức, repository, branch hoặc workflow nếu không có lý do được phê duyệt.
- Không chấp nhận token hết hạn, sai thời gian hoặc không có claim bắt buộc.
- Không cho role production được nhận từ workflow pull request hoặc ref không được bảo vệ.
- Tách trust relationship cho staging, production, package publish và signing khi quyền hoặc điều kiện khác nhau.
- Rà soát policy khi đổi tên repository, workflow, branch, reusable workflow hoặc cấu hình subject claim.

### Cẩn trọng với wildcard và điều kiện phủ rộng

Các mẫu như `repo:org/*`, `ref:refs/heads/*` hoặc chấp nhận mọi audience có thể khiến repository thử nghiệm hoặc branch chưa review nhận role nhạy cảm. Một wildcard đôi khi cần cho một nhóm workload lớn, nhưng phải có giới hạn khác đủ mạnh, ví dụ danh sách repository ID, workflow identity và resource scope. Đánh giá điều kiện theo cách kết hợp: nếu một điều kiện rộng, các điều kiện còn lại phải đủ chặt để không tạo đường vào ngoài dự kiến.

Không dùng tên branch `main` làm bằng chứng duy nhất cho production. Cần bảo vệ branch, kiểm soát ai có quyền push/bypass, xác minh workflow và gắn kết quả security gate với commit SHA. Một ref có tên đúng vẫn có thể trỏ tới nội dung không được chấp nhận nếu quyền quản trị ref yếu.

### Subject claim và environment

Khi workflow yêu cầu một environment được bảo vệ, issuer có thể biểu diễn environment trong subject hoặc claim riêng. Điều này có thể giúp ràng buộc role production vào đúng environment. Tuy nhiên, phải bảo đảm environment có required reviewer, branch/tag restriction và secret policy đã cấu hình. Một workflow tự khai báo tên environment trong input không thay thế được xác minh của nền tảng.

## 6. Ánh xạ role trong các giai đoạn CI/CD

Một pipeline thường cần nhiều role. Không nên cấp role mạnh ngay từ đầu rồi hy vọng các bước chỉ dùng một phần quyền. Thay vào đó, mỗi job nhận đúng danh tính và role cần thiết trong thời gian thực thi.

| Giai đoạn | Danh tính/role | Điều kiện nhận role | Bằng chứng cần lưu |
|---|---|---|---|
| Pull request validation | `source-reader` | Repository và workflow validation đúng; token chỉ đọc; runner cách ly | Event, repository ID, head/base SHA, workflow identity và kết quả check. |
| Build/test | `source-reader` hoặc workload không cần quyền SCM bổ sung | Revision được xác định; dependency nguồn tin cậy theo policy | Commit SHA, builder, dependency và run ID. |
| Bot tạo PR | `source-pr-writer` | Workflow bot đã review; repository/ref nằm trong allowlist | Branch/PR tạo ra, actor, commit và quyền được dùng. |
| Publish package | `package-publisher` | Workflow release, commit hợp lệ, gate đạt và artifact digest được xác minh | Package/version/digest, provenance, signer và publish identity. |
| Deploy staging | `deploy-staging` | Artifact đã xác minh; environment staging được phép | Digest, environment, workload identity và kết quả triển khai. |
| Deploy production | `deploy-production` | Workflow/ref hợp lệ, approval production, provenance và security gate đạt | Người phê duyệt, claim, digest, deployment target và kết quả. |

Một job build có thể không cần federation nếu chỉ đọc source bằng token do nền tảng CI cấp. Nếu cần truy cập cloud để tải dependency riêng tư, hãy tạo role chỉ đọc đúng registry/package. Không dùng role publish hoặc deploy làm credential tải dependency.

## 7. Ví dụ GitHub Actions với role mapping tách biệt

Ví dụ dưới đây minh họa cách job nhận quyền OIDC riêng theo nhiệm vụ. Cấu hình trust policy phía cloud phải ràng buộc repository, workflow, ref và environment tương ứng; ví dụ không thay thế việc cấu hình IAM ở phía đích.

```yaml
permissions: {}

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run validation
        run: ./scripts/validate.sh

  publish:
    needs: [build, security_gate]
    if: ${{ github.ref == 'refs/heads/main' }}
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Request package publisher identity
        run: ./trusted-tools/federate-and-publish

  deploy_production:
    needs: [publish, verify_provenance]
    environment: production
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Request production deploy identity
        run: ./trusted-tools/federate-and-deploy
```

Các công cụ `federate-and-publish` và `federate-and-deploy` là chỗ giữ chỗ cho công cụ đã được tổ chức quản lý. Trong triển khai thật, chúng phải nhận đúng audience, xác minh artifact digest và dùng role mapping tương ứng. Job `publish` và `deploy_production` không cần `contents: write` hoặc `packages: write` nếu chỉ gọi dịch vụ ngoài qua federation. Nếu publisher cần đọc artifact, cấp quyền đọc package/artifact theo cơ chế riêng.

`id-token: write` chỉ cho phép job yêu cầu OIDC token từ nền tảng. Nó không tự cấp quyền cloud. Trust policy và role policy phía cloud mới quyết định token nào được chấp nhận và hành động nào được phép. Job deploy production còn cần environment protection được cấu hình ở nền tảng CI và điều kiện approval độc lập.

### Không tin kết quả gate do cùng workflow tự khai báo

Nếu role mapping phụ thuộc trạng thái security gate, cần lấy kết quả từ check/status hoặc policy engine có nguồn xác thực. Không cho job publish tự tạo output `security_gate=passed` rồi dùng output đó như một bằng chứng không thể giả mạo. Kết quả gate nên gắn với commit SHA và workflow identity, có chữ ký hoặc được truy vấn từ nguồn quản lý độc lập theo thiết kế hệ thống.

## 8. Ngăn privilege escalation qua claim và workflow

Kẻ tấn công có thể tìm cách làm cho một workflow không tin cậy nhận role mạnh bằng cách thay đổi ref, workflow file, reusable workflow, event input hoặc cách nền tảng tạo claim. Một số sai lầm thường gặp:

- Chỉ kiểm tra repository owner mà không kiểm tra repository cụ thể.
- Chấp nhận mọi workflow trong repository, kể cả workflow do pull request sửa.
- Dùng wildcard cho tất cả branch hoặc tag.
- Dùng claim actor làm điều kiện duy nhất cho role publish/deploy.
- Cấp role production cho subject không phân biệt pull request với push/release.
- Tin environment name hoặc approval flag từ payload do job tự tạo.
- Để workflow có quyền sửa trust policy hoặc role mapping của chính nó.
- Dùng reusable workflow từ ref có thể thay đổi trong job nhận secret hoặc quyền cao.
- Không kiểm tra ai có quyền bypass branch protection hoặc thay đổi workflow được phê duyệt.

Biện pháp giảm thiểu:

1. Bảo vệ repository chứa workflow dùng chung và policy mapping bằng review độc lập.
2. Pin reusable workflow và action quan trọng theo commit SHA đầy đủ.
3. Ràng buộc role vào workflow/ref/repository cụ thể, không chỉ vào owner hoặc tên branch.
4. Tách workflow kiểm tra pull request khỏi workflow publish/deploy có đặc quyền.
5. Kiểm tra subject claim thực tế cho từng loại event; dùng policy khác nhau cho PR, push, release và dispatch.
6. Giới hạn quyền thay đổi environment, required reviewer, trust policy và cloud IAM.
7. Tạo cảnh báo khi một danh tính mới nhận role nhạy cảm hoặc một role mapping được mở rộng.

## 9. Kiểm thử role mapping và quyền hiệu lực

Role mapping cần được kiểm thử như một policy bảo mật. Một bài kiểm thử chỉ xác nhận workflow hợp lệ nhận role chưa đủ; cần chứng minh các ngữ cảnh gần giống nhưng không được phép sẽ bị từ chối.

### Ma trận kiểm thử dương tính và âm tính

| Tình huống | Kết quả mong đợi |
|---|---|
| Workflow release được phê duyệt, đúng repository/ref/environment và provenance đạt | Nhận role publisher hoặc deploy tương ứng theo policy. |
| Workflow test từ cùng repository yêu cầu role publisher | Bị từ chối do workflow identity không khớp. |
| Pull request từ fork yêu cầu role production | Bị từ chối; job chỉ có quyền kiểm tra giới hạn. |
| Token có issuer đúng nhưng audience sai | Bị federation endpoint từ chối. |
| Token có repository owner đúng nhưng repository khác | Bị từ chối do repository identity không khớp. |
| Ref là branch chưa được bảo vệ hoặc tag không hợp lệ | Không nhận role release/production. |
| Environment production chưa được approval | Không nhận role deploy production. |
| Token hết hạn hoặc chữ ký không hợp lệ | Bị từ chối trước khi ánh xạ role. |
| Claim bắt buộc bị thiếu hoặc có giá trị không nhận diện | Từ chối mặc định và ghi nhận lý do. |
| Workflow/repository đã bị xóa nhưng trust rule cũ còn tồn tại | Phát hiện drift; xóa hoặc thu hẹp trust rule. |

### Kiểm tra quyền thực tế sau khi nhận role

Sau khi federation thành công, kiểm tra các hành động được phép và không được phép trên tài nguyên thử nghiệm:

- Role reader có thể đọc repository/package cần thiết nhưng không thể ghi.
- Role publisher có thể ghi đúng namespace nhưng không thể xóa package khác hoặc sửa repository.
- Role deploy staging có thể triển khai staging nhưng không thể truy cập production.
- Role deploy production chỉ có thể thay đổi service/environment được giao, không quản trị toàn account.
- Job không được ánh xạ role không thể yêu cầu credential bằng cách thay đổi input hoặc tên branch.

Không kiểm thử bằng cách cố tình ghi hoặc xóa dữ liệu production. Dùng sandbox, resource thử nghiệm và credential có thể thu hồi. Lưu request ID, claim đã được kiểm tra ở dạng không nhạy cảm, role được nhận, policy decision và kết quả từ chối.

## 10. Quản lý vòng đời role mapping và trust relationship

Role mapping thay đổi khi repository được đổi tên, workflow được chuyển, branch policy thay đổi, environment mới được tạo hoặc trách nhiệm phát hành thay đổi. Nếu trust policy không được cập nhật, nó có thể giữ quyền cho workload cũ hoặc vô tình cấp quyền cho workload mới có cùng tên.

Quy trình quản lý nên gồm:

1. **Đề xuất:** ghi rõ issuer, audience, claim, repository/workflow, role, resource scope và lý do.
2. **Đánh giá:** xác định ai có thể tạo token thỏa điều kiện; kiểm tra wildcard, quyền kế thừa và đường nâng quyền.
3. **Phê duyệt độc lập:** owner của dịch vụ đích và nhóm bảo mật xem xét role nhạy cảm.
4. **Triển khai:** cập nhật trust policy và role policy qua IaC hoặc quy trình có review.
5. **Kiểm thử:** chạy ma trận dương tính/âm tính trong môi trường thử nghiệm.
6. **Giám sát:** theo dõi role assumption, claim, resource action, từ chối và thay đổi policy.
7. **Rà soát định kỳ:** xác nhận repository/workflow vẫn tồn tại, owner còn hợp lệ và quyền còn cần.
8. **Thu hồi:** xóa mapping và trust relationship không còn dùng; kiểm tra credential/session hiện hành theo khả năng của nhà cung cấp.

Nếu một workflow cũ được thay thế, không nên để cả workflow cũ và mới cùng nhận role production trong thời gian dài. Có thể triển khai song song trong khoảng chuyển đổi ngắn, có thời hạn và log, sau đó xóa mapping cũ và xác minh không còn lượt assume từ subject cũ.

## 11. Audit và giám sát việc nhận role

Mỗi lần workload nhận role cần có bằng chứng đủ để trả lời: danh tính nào đã nhận role, dựa trên claim nào, role cho phép gì và workload đã thực hiện hành động nào.

Thông tin nên ghi nhận:

- Issuer, audience, subject và định danh repository/workflow/ref/environment đã được xác minh.
- Token ID hoặc request ID nếu nhà cung cấp cung cấp; không ghi raw token.
- Role được nhận, policy version và resource scope.
- Thời điểm bắt đầu/kết thúc phiên hoặc thời hạn credential.
- Hành động thực tế trên repository, registry, signing service hoặc cloud resource.
- Kết quả thành công/từ chối, lý do từ chối và policy condition liên quan.
- Actor hoặc workflow trigger, run ID, commit SHA và approval reference.
- Thay đổi trust policy, role policy, environment protection và mapping.

Gửi audit tới kho độc lập với repository và tài khoản có quyền nhận role. Giới hạn quyền sửa/xóa log; đồng bộ thời gian giữa CI, identity provider và dịch vụ đích. Không ghi token, private key hoặc secret. Với claim có thể chứa thông tin nhạy cảm, chỉ lưu các trường cần thiết hoặc bản đã giảm dữ liệu theo chính sách.

### Cảnh báo cần có

- Một repository hoặc workflow mới bắt đầu nhận role publish/deploy.
- Role production được nhận từ ref, workflow hoặc environment không nằm trong allowlist.
- Số lần assume role tăng đột biến hoặc đến từ runner/workflow bất thường.
- Trust policy được mở rộng wildcard hoặc đổi audience/subject.
- Role được cấp quyền rộng hơn baseline.
- Workflow cũ tiếp tục nhận role sau ngày chuyển đổi.
- Nhiều lần federation bị từ chối do claim không hợp lệ, có thể báo hiệu cấu hình sai hoặc thử dò quyền.

## 12. Các lỗi ánh xạ thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Một role dùng chung cho mọi workflow trong tổ chức | Workflow thử nghiệm có thể nhận quyền production | Tách role theo repository, workflow và nhiệm vụ. |
| Chỉ kiểm tra issuer | Bất kỳ workload từ issuer đó có thể được xem là hợp lệ | Kiểm tra audience, subject và claim cần thiết. |
| Audience wildcard | Token được phát hành cho dịch vụ khác có thể bị chấp nhận | Dùng audience chính xác cho từng dịch vụ đích. |
| Subject wildcard quá rộng | Branch/fork/workflow không tin cậy có thể nhận role | Ràng buộc repository ID, workflow, ref và environment. |
| Role có quyền `*` | Token bị lộ gây ảnh hưởng trên phạm vi lớn | Giới hạn action và resource; tách role theo nhiệm vụ. |
| Chỉ dùng branch name | Ref có thể bị thay đổi hoặc không được bảo vệ | Kiểm tra branch policy, commit SHA, workflow và approval. |
| Tin output `approved=true` do job tạo | Mã không tin cậy có thể tự khai báo đã qua gate | Lấy approval/gate từ nguồn độc lập và gắn với revision. |
| Không xóa trust policy cũ | Workflow hoặc repository đã ngừng vẫn nhận role | Rà soát mapping theo vòng đời và thu hồi sau chuyển đổi. |
| Không audit role assumption | Khó xác định ai nhận credential và đã làm gì | Ghi log nhận role và hành động tại dịch vụ đích. |

## 13. Checklist ánh xạ danh tính sang vai trò

- [ ] Đã tách authentication, federation trust, claim validation, role mapping và resource authorization.
- [ ] Issuer và audience được xác định chính xác; token được xác minh chữ ký, thời hạn và claim bắt buộc.
- [ ] Subject/repository/workflow/ref/environment được ràng buộc theo nhu cầu role.
- [ ] Không dùng owner, actor, branch name hoặc environment string đơn lẻ làm bằng chứng cho quyền nhạy cảm.
- [ ] Role được thiết kế theo nhiệm vụ, hành động và resource scope; tránh role quản trị dùng chung.
- [ ] Quyền source read, source write, package publish, signing và deploy được tách biệt.
- [ ] Role production yêu cầu workflow/ref/environment và approval được bảo vệ.
- [ ] Workflow PR/fork không thể nhận role publish hoặc production deploy.
- [ ] Policy không có wildcard quá rộng; ngoại lệ có lý do, owner và thời hạn.
- [ ] Claim dùng cho security gate/provenance đến từ nguồn xác thực độc lập, không phải output tự khai báo.
- [ ] Có kiểm thử dương tính và âm tính cho từng mapping quan trọng.
- [ ] Quyền thực tế sau khi nhận role được kiểm tra trên tài nguyên thử nghiệm.
- [ ] Trust policy, role mapping và role policy được quản lý qua review/audit.
- [ ] Mapping cũ được thu hồi khi repository, workflow, ref hoặc nhiệm vụ thay đổi.
- [ ] Audit lưu được identity, claim cần thiết, role, resource, hành động và kết quả mà không lưu raw token.

Nếu một mục chưa đạt, ghi rõ mapping, claim, role, tài nguyên, đường tấn công có thể xảy ra, owner và biện pháp khắc phục. Ưu tiên các mapping cho phép publish, ký hoặc deploy production.

## Kết luận

Liên kết danh tính chỉ an toàn khi token được xác minh đúng issuer và audience, claim phản ánh chính xác repository/workflow/ref/environment, rồi được ánh xạ vào role có quyền tối thiểu trên tài nguyên cần thiết. Hãy tách role đọc source, ghi source, publish package, ký và deploy; kiểm thử cả trường hợp được phép lẫn bị từ chối; đồng thời rà soát trust relationship khi workflow hoặc nhiệm vụ thay đổi. Khi mỗi lần nhận role và hành động tiếp theo đều có audit, tổ chức có thể chứng minh workload nào được phép làm gì và giới hạn tác động nếu một workflow bị xâm nhập.
