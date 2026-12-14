# Giới hạn job được yêu cầu token và dịch vụ được chấp nhận token

OIDC federation cho phép một job CI/CD chứng minh danh tính workload với cloud provider hoặc dịch vụ đích mà không cần lưu khóa truy cập dài hạn trong repository. Cơ chế này giảm số lượng secret tĩnh, nhưng chỉ an toàn khi kiểm soát được cả hai phía: job nào được quyền yêu cầu token và dịch vụ nào chấp nhận token đó. Nếu mọi job đều có thể yêu cầu token, hoặc dịch vụ chỉ kiểm tra token đến từ một issuer quen thuộc mà không giới hạn repository, workflow và audience, mã chưa được thẩm định có thể nhận quyền ngoài dự kiến.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần thiết kế federation như một hợp đồng tin cậy hai chiều. CI cấp token có chữ ký với các claim mô tả workload; dịch vụ đích xác minh chữ ký, issuer, audience, subject và điều kiện bổ sung; sau đó mới ánh xạ danh tính hợp lệ sang quyền hẹp. Việc token hợp lệ không tự chứng minh mã nguồn an toàn, artifact đáng tin hoặc người dùng đã phê duyệt triển khai. Các điều kiện đó vẫn phải được kiểm tra bằng branch policy, environment gate, provenance và security gate riêng.

## 1. Hai câu hỏi bảo mật cần trả lời

Federation có hai điểm kiểm soát độc lập:

1. **Ai được yêu cầu token?** Đây là câu hỏi về quyền của workflow/job tại CI provider. Chỉ job cần truy cập dịch vụ đích mới được cấp quyền yêu cầu OIDC token. Mã chạy trong job có quyền đó phải được xem là có khả năng yêu cầu token.
2. **Dịch vụ nào chấp nhận token?** Đây là câu hỏi về trust policy và authorization ở phía nhận. Dịch vụ chỉ chấp nhận token từ issuer cụ thể, cho đúng audience, repository, workflow, ref, environment và mục đích đã cho phép.

~~~mermaid
flowchart LR
    A["Workflow / Job"] --> B{"Job có quyền yêu cầu OIDC?"}
    B -->|Không| C["Không có token workload"]
    B -->|Có| D["OIDC issuer phát hành token"]
    D --> E["Dịch vụ nhận / Identity provider"]
    E --> F{"Xác minh chữ ký, issuer, audience, subject và claims"}
    F -->|Không đạt| G["Từ chối"]
    F -->|Đạt| H["Áp dụng authorization policy"]
    H --> I["Credential ngắn hạn / Quyền hẹp"]
~~~

Chỉ kiểm soát một phía là chưa đủ. Job được phép yêu cầu token nhưng dịch vụ từ chối đúng cách thì không có quyền tài nguyên. Ngược lại, trust policy phía dịch vụ quá rộng có thể cho phép nhiều job khác nhau nhận cùng một role nếu chúng có thể lấy token từ issuer được chấp nhận.

## 2. OIDC token là gì và nó chứng minh điều gì?

OIDC ID token thường là một JSON Web Token (JWT) có chữ ký. Token chứa các claim do issuer phát hành, chẳng hạn:

- iss: issuer phát hành token.
- sub: subject, định danh principal hoặc ngữ cảnh workload theo quy ước của issuer.
- aud: audience, xác định dịch vụ hoặc nhóm dịch vụ được phép nhận token.
- iat, nbf, exp: thời điểm phát hành, thời điểm bắt đầu hiệu lực và thời điểm hết hạn.
- Các claim riêng của CI provider, ví dụ repository, project, ref, workflow, environment, event hoặc run.

Token có chữ ký chứng minh rằng issuer đã phát hành các claim đó và nội dung chưa bị sửa đổi sau khi ký, với điều kiện chữ ký được xác minh đúng. Token không chứng minh rằng mã được checkout đã qua review, script không độc hại, dependency an toàn hoặc artifact đã vượt qua security gate. Dịch vụ đích phải kết hợp danh tính workload với policy phát hành phù hợp.

Phân biệt ba khái niệm:

- **OIDC token:** bằng chứng danh tính workload do CI issuer phát hành.
- **Federation/token exchange:** quá trình dịch vụ nhận xác minh OIDC token và ánh xạ workload hợp lệ sang principal hoặc credential cục bộ.
- **Credential truy cập tài nguyên:** token hoặc thông tin xác thực ngắn hạn được cấp sau exchange, với quyền cụ thể trên registry, cloud resource hoặc API.

Không nên coi OIDC token là một khóa truy cập chung cho mọi dịch vụ. Audience phải giới hạn đúng bên nhận; credential sau exchange phải có scope hẹp và thời hạn phù hợp.

## 3. Chỉ cấp quyền yêu cầu token cho job cần thiết

Trong GitHub Actions, quyền id-token: write cho phép job yêu cầu OIDC token từ issuer của GitHub Actions. Quyền này không tự cấp quyền ghi cloud hoặc registry; dịch vụ đích vẫn phải xác minh token và áp dụng trust policy. Tuy nhiên, bất kỳ mã nào chạy trong job có quyền này có thể cố yêu cầu token, vì vậy đây là ranh giới bảo mật ở cấp job.

Nguyên tắc cấu hình:

- Đặt quyền mặc định của workflow ở mức tối thiểu, thường là không cấp quyền OIDC.
- Chỉ khai báo id-token: write trong job thực sự cần federation.
- Không cấp quyền này cho job chạy pull request từ fork hoặc mã chưa được thẩm định.
- Tách job kiểm thử, build, publish, signing và deploy nếu chúng cần mức quyền khác nhau.
- Không chạy script, test, package hook hoặc local action chưa tin cậy trong cùng job có quyền yêu cầu token.
- Pin action bên thứ ba và reusable workflow bằng commit SHA đầy đủ đã được review.

Không thể dùng step boundary để cô lập mã trong cùng một job. Nếu một step trước đó chạy mã không tin cậy, mã đó có thể để lại tiến trình, sửa file hoặc tác động đến môi trường để ảnh hưởng bước sau. Vì vậy, job có id-token: write chỉ nên chạy logic đã được kiểm soát từ nguồn tin cậy.

### 3.1. Ví dụ tách job kiểm thử và job deploy

Ví dụ dưới đây minh họa job kiểm thử chỉ đọc source và job deploy mới có quyền yêu cầu OIDC token. Các action trong ví dụ là placeholder; cần thay bằng action đã được tổ chức rà soát và pin bằng SHA đầy đủ.

~~~yaml
name: verify-and-deploy

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  test:
    if: github.event_name == 'pull_request' || github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests
        run: ./ci/test.sh

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Exchange workload identity for deployment access
        uses: organization/security-actions/deploy-by-digest@<reviewed-full-commit-SHA>
        with:
          audience: https://deploy.example.internal
          artifact-digest: <verified-artifact-digest>
~~~

Các điểm quan trọng:

- Job test không có id-token: write, nên không thể yêu cầu OIDC token theo quyền của job.
- Job deploy chỉ chạy khi push lên nhánh được chỉ định và sau khi job test thành công.
- Environment production cần được cấu hình protection, reviewer và giới hạn branch phù hợp.
- Action deploy cần được quản lý độc lập, pin revision và tự xác minh artifact digest/provenance trước khi thay đổi môi trường.
- Không đưa mã từ pull request vào job deploy. Nếu cần promote artifact đã build ở job khác, kiểm tra nguồn workflow, commit và digest trước khi sử dụng.

Điều kiện if trong YAML không thay thế branch protection. Nếu người dùng có thể sửa workflow hoặc push trực tiếp vào nhánh, điều kiện này không đủ để bảo vệ production.

## 4. Xác định dịch vụ nào được phép chấp nhận token

Dịch vụ nhận cần có trust policy rõ ràng. Không nên chỉ cấu hình “chấp nhận mọi token được ký bởi issuer của CI”. Một issuer có thể phát hành token cho nhiều repository, branch, workflow và người dùng khác nhau.

Trust policy nên xác định:

| Điều kiện | Câu hỏi | Ví dụ giới hạn |
|---|---|---|
| Issuer (iss) | Token do hệ thống nào phát hành? | Chỉ issuer OIDC chính thức đã cấu hình |
| Audience (aud) | Token dành cho dịch vụ nào? | Audience riêng cho deployment service hoặc cloud provider |
| Subject (sub) | Principal hoặc ngữ cảnh workload nào được phép? | Repository, branch, environment hoặc subject template được chỉ định |
| Repository identity | Token đến từ repository/project nào? | Repository ID và owner ID đã đăng ký |
| Ref/event | Mã đến từ branch, tag hoặc event nào? | Chỉ nhánh release được bảo vệ và event push hợp lệ |
| Workflow identity | Workflow nào yêu cầu token? | Workflow path/revision hoặc reusable workflow đã được phê duyệt |
| Environment | Job có thuộc môi trường đã bảo vệ không? | Environment production với approval policy |
| Thời hạn | Token còn hiệu lực trong khoảng nào? | exp, nbf, iat hợp lệ và thời hạn ngắn |

Các claim cụ thể và khả năng dùng chúng trong trust policy phụ thuộc CI provider và dịch vụ nhận. Hãy kiểm tra tài liệu provider, xem token mẫu trong môi trường thử nghiệm và xác minh claim thực tế trước khi triển khai. Không tự giả định mọi issuer cung cấp cùng tên claim hoặc cùng cấu trúc sub.

### 4.1. Giới hạn audience

Audience ngăn token được phát hành cho một dịch vụ bị sử dụng nhầm ở dịch vụ khác. Dịch vụ nhận phải so sánh aud với giá trị dự kiến, theo đúng kiểu dữ liệu và quy tắc của issuer. Nếu token có nhiều audience, chỉ chấp nhận khi policy cho phép chính xác tập audience cần thiết.

Tránh dùng audience chung chung cho nhiều dịch vụ có mức quyền khác nhau. Một token được cấp cho deployment API không nên được chấp nhận tại registry hoặc dịch vụ ký nếu không có lý do và policy riêng. Nếu dịch vụ hỗ trợ, dùng audience riêng cho từng bên nhận hoặc từng nhóm chức năng.

### 4.2. Giới hạn subject và nguồn repository

sub thường là claim quan trọng để xác định workload. Với GitHub Actions, subject mặc định có thể mang ngữ cảnh repository và ref, environment hoặc pull request; định dạng chính xác thay đổi theo loại event và có thể được tùy chỉnh bằng subject template.

Ví dụ định dạng mặc định thường gặp:

~~~text
repo:ORGANIZATION/REPOSITORY:ref:refs/heads/main
repo:ORGANIZATION/REPOSITORY:environment:production
repo:ORGANIZATION/REPOSITORY:pull_request
~~~

Đây là ví dụ minh họa, không phải danh sách đầy đủ cho mọi cấu hình. Dịch vụ phải dùng giá trị subject thực tế từ issuer đã xác minh. Tránh wildcard quá rộng như chấp nhận mọi repository trong tổ chức hoặc mọi ref. Khi hỗ trợ, bổ sung điều kiện repository ID và owner ID để giảm phụ thuộc vào tên có thể thay đổi.

### 4.3. Giới hạn workflow và reusable workflow

Chỉ giới hạn repository và branch có thể chưa đủ. Một repository có thể chứa nhiều workflow: workflow test, workflow release và workflow deploy. Nếu dịch vụ cấp role production cho mọi workflow trên branch main, một workflow khác có thể nhận cùng quyền ngoài mục đích.

Khi issuer cung cấp claim phù hợp, hãy giới hạn workflow path/revision hoặc reusable workflow identity. Với GitHub Actions, các claim như workflow_ref, workflow_sha, job_workflow_ref hoặc job_workflow_sha có thể giúp xác định workflow caller và reusable workflow; khả năng và giá trị thực tế cần được kiểm tra theo token/configuration đang dùng.

Pin reusable workflow và action bên ngoài bằng SHA đầy đủ. Nếu trust policy chỉ cho phép workflow được quản lý trong repository policy, đảm bảo job không thể gọi workflow thay thế hoặc truyền input không được kiểm tra để làm thay đổi hành vi đặc quyền.

### 4.4. Giới hạn event, ref và environment

Một token từ push vào nhánh phát hành có thể có mức tin cậy khác token từ pull_request. Dịch vụ nhận cần phân biệt event và ref khi issuer cung cấp các claim đó. Không cấp quyền production cho token từ pull request, branch thử nghiệm hoặc tag không được bảo vệ.

Environment claim có thể chứng minh job đang chạy trong một environment được CI provider khai báo. Tuy nhiên, tên environment tự nó không chứng minh đã có phê duyệt. Cần cấu hình environment protection ở CI provider và ghi nhận approval event riêng. Dịch vụ nhận nên yêu cầu đúng environment claim, đồng thời dựa trên policy CI và bằng chứng phê duyệt theo thiết kế của tổ chức.

## 5. Xác minh token ở phía dịch vụ nhận

Trước khi chấp nhận token, dịch vụ hoặc identity provider cần thực hiện đầy đủ quy trình xác minh. Không chỉ giải mã JWT rồi đọc claim; giải mã không xác minh chữ ký.

Các bước chính:

1. **Xác định issuer được phép:** so sánh iss với issuer URL chính xác đã cấu hình; không chấp nhận issuer do request tự cung cấp.
2. **Lấy khóa xác minh đáng tin:** dùng OIDC discovery metadata và JWKS endpoint của issuer đã được cấu hình; xử lý key rotation theo metadata.
3. **Xác minh chữ ký:** kiểm tra chữ ký với khóa phù hợp và thuật toán được cho phép; từ chối thuật toán không an toàn hoặc none.
4. **Kiểm tra audience:** xác nhận token được phát hành cho đúng dịch vụ nhận.
5. **Kiểm tra thời gian:** xác minh exp, nbf, iat theo chính sách và clock skew nhỏ; từ chối token hết hạn hoặc chưa có hiệu lực.
6. **Kiểm tra subject và claim:** xác minh repository/project, ref, event, workflow, environment và các điều kiện bắt buộc.
7. **Áp dụng authorization:** ánh xạ danh tính hợp lệ sang role có quyền tối thiểu trên đúng tài nguyên.
8. **Ghi audit event:** lưu principal, claim cần thiết, quyết định, role, resource và correlation metadata; không lưu token nguyên vẹn.

Nếu một claim bắt buộc bị thiếu hoặc không đúng định dạng, mặc định từ chối. Không suy ra claim từ header, query parameter hoặc input do client gửi kèm. Các giá trị dùng cho quyết định tin cậy phải đến từ token đã xác minh hoặc từ policy nội bộ.

## 6. Mô hình trust policy ở phía dịch vụ

Ví dụ dưới đây là policy giả lập để minh họa các điều kiện. Đây không phải cú pháp trực tiếp của AWS IAM, Azure federated credential, Google Cloud Workload Identity Federation hay một provider cụ thể. Khi cấu hình thực tế, chuyển các điều kiện tương đương sang định dạng của nền tảng nhận.

~~~yaml
trusted_issuer: https://token.actions.githubusercontent.com
accepted_audience:
  - https://deploy.example.internal

required_claims:
  repository_id: <approved-repository-id>
  repository_owner_id: <approved-owner-id>
  ref: refs/heads/main
  event_name: push
  workflow_ref: organization/application/.github/workflows/deploy.yml@refs/heads/main
  environment: production

authorization:
  principal: application-production-deployer
  allowed_actions:
    - deploy:production-service
  credential_ttl: short
~~~

Các giá trị placeholder phải được thay bằng ID và claim thực tế. Nếu provider không phát hành một claim cụ thể hoặc dịch vụ nhận không thể kiểm tra nó, không giả vờ rằng policy đã bảo vệ điều kiện đó; cần chọn cơ chế kiểm soát tương đương ở CI provider hoặc identity layer.

Không ánh xạ mọi token hợp lệ sang cùng một role. Ví dụ token test có thể được chấp nhận bởi một dịch vụ chỉ đọc artifact metadata, trong khi token deploy production cần subject, workflow, environment và approval policy chặt hơn.

## 7. Tách dịch vụ nhận và quyền theo mục đích

Mỗi dịch vụ nên chấp nhận audience và workload identity phù hợp với chức năng. Một thiết kế có thể tách:

| Dịch vụ nhận | Audience gợi ý | Workload được phép | Quyền sau federation |
|---|---|---|---|
| Artifact metadata service | Audience riêng cho metadata | Job kiểm tra được phê duyệt | Đọc metadata hoặc provenance |
| Package registry | Audience riêng cho publish | Job publish trên branch/tag được bảo vệ | Ghi đúng package namespace |
| Signing service | Audience riêng cho signing | Job ký đã qua gate | Yêu cầu ký digest đã xác minh |
| Staging deployment | Audience cho staging | Workflow deploy staging | Cập nhật tài nguyên staging |
| Production deployment | Audience cho production | Workflow deploy production trong environment được bảo vệ | Triển khai artifact digest đã phê duyệt |

Tách audience không thay thế role scope, nhưng giảm nguy cơ token dùng nhầm dịch vụ. Dịch vụ nhận cũng nên xác minh action và resource trong request; một token hợp lệ cho deploy không có nghĩa principal được phép xóa hoặc quản trị mọi tài nguyên.

## 8. Rủi ro thường gặp khi cấu hình federation

**Cấp id-token: write ở cấp workflow.** Mọi job có thể thừa hưởng quyền nếu không bị giới hạn. Hãy cấp ở đúng job cần federation.

**Job có OIDC permission chạy mã pull request.** Script, dependency hook hoặc action chưa tin cậy có thể yêu cầu token. Tách job và runner; không đặt mã chưa thẩm định cùng job có quyền token.

**Trust policy chỉ kiểm tra issuer.** Nhiều repository và workflow có thể dùng chung issuer. Giới hạn audience, subject, repository ID, ref, event và workflow.

**Audience dùng chung cho nhiều dịch vụ.** Token có thể bị chấp nhận ở dịch vụ ngoài mục đích ban đầu. Dùng audience cụ thể và kiểm tra chính xác ở bên nhận.

**Wildcard subject quá rộng.** Cho phép mọi branch hoặc mọi repository làm mất ý nghĩa của trust boundary. Dùng điều kiện hẹp và ưu tiên ID ổn định khi provider hỗ trợ.

**Tin vào tên environment mà không bảo vệ environment.** Job có thể khai báo cùng tên nhưng chưa có review. Kết hợp environment protection và audit approval.

**Không kiểm tra claim workflow.** Một workflow khác trong cùng repository có thể nhận quyền production. Giới hạn workflow hoặc reusable workflow identity khi có thể.

**Chỉ giải mã JWT.** Claim có thể bị giả mạo nếu không xác minh chữ ký, issuer, audience và thời hạn. Dùng thư viện hoặc dịch vụ xác minh OIDC đã được duy trì.

**Ghi token vào log để điều tra.** Token bearer có thể bị tái sử dụng trong thời hạn hiệu lực. Chỉ ghi claim cần thiết và kết quả xác minh; bảo vệ log.

## 9. Phát hiện và ứng phó khi token bị lạm dụng

Theo dõi các tín hiệu:

- Job test hoặc pull request yêu cầu OIDC token dù không có nhu cầu nghiệp vụ.
- Token exchange đến từ repository, branch, workflow hoặc environment không nằm trong allowlist.
- Một workload subject yêu cầu nhiều audience hoặc role bất thường.
- Token được dùng từ runner, địa chỉ mạng hoặc thời điểm không phù hợp với run.
- Credential sau exchange truy cập resource ngoài scope dự kiến.
- Trust policy, subject template, audience hoặc role mapping bị thay đổi ngoài quy trình.
- Một service account dùng chung xuất hiện trong hoạt động không liên quan đến run/job đã đăng ký.

Khi nghi ngờ:

1. Tạm dừng job/workflow và chặn workload subject hoặc trust binding liên quan.
2. Thu hồi credential sau exchange; giảm thời hạn hoặc tạm vô hiệu hóa role nếu cần.
3. Kiểm tra audit log của CI issuer, identity provider, cloud, registry và dịch vụ đích.
4. Xác định run ID, attempt, job, workflow revision, source SHA và tài nguyên đã bị truy cập.
5. Kiểm tra thay đổi trust policy, artifact, package và môi trường triển khai.
6. Sửa điều kiện job và trust policy, tạo credential mới sau khi xác minh nguồn tin cậy.
7. Mở lại federation theo từng chức năng và theo dõi các lần exchange tiếp theo.

Không chỉ xoay vòng khóa nếu vấn đề nằm ở trust policy quá rộng. Nếu mọi job trong repository vẫn được phép nhận role production, token mới sẽ tiếp tục có thể bị lạm dụng.

## 10. Checklist hai phía của federation

**Ở CI provider — job yêu cầu token**

- [ ] Quyền OIDC mặc định bị tắt hoặc không được cấp rộng ở cấp workflow.
- [ ] Chỉ job cần federation có id-token: write hoặc quyền tương đương.
- [ ] Job có token không chạy mã từ pull request hoặc dependency chưa được thẩm định.
- [ ] Workflow và action được bảo vệ, review và pin revision.
- [ ] Job chạy trên runner phù hợp với mức tin cậy và chỉ dùng credential trong thời gian cần thiết.
- [ ] Environment production có protection và approval policy.

**Ở dịch vụ nhận — token được chấp nhận**

- [ ] Issuer được cấu hình cố định và chữ ký được xác minh bằng khóa từ metadata/JWKS đáng tin cậy.
- [ ] Audience được kiểm tra chính xác và dành cho dịch vụ nhận.
- [ ] Subject, repository/project ID, owner ID và ref được giới hạn theo policy.
- [ ] Event, workflow/reusable workflow và environment được kiểm tra khi claim có sẵn.
- [ ] exp, nbf, iat và thời hạn token được xác minh.
- [ ] Thiếu claim bắt buộc hoặc token không hợp lệ thì từ chối mặc định.
- [ ] Principal sau federation chỉ có quyền trên đúng resource và action.
- [ ] Credential ngắn hạn; token bearer không bị ghi vào log hoặc artifact.
- [ ] Audit log ghi principal, quyết định, role, resource và run correlation.

## Kết luận

Federation an toàn cần giới hạn cả job được quyền yêu cầu token lẫn dịch vụ được quyền chấp nhận token. Ở CI provider, quyền OIDC phải được cấp riêng cho job tin cậy và không chia sẻ với mã chưa thẩm định. Ở phía nhận, chữ ký, issuer, audience, subject, repository, ref, workflow, environment và thời hạn phải được xác minh trước khi ánh xạ sang role hẹp. Khi hai phía cùng thực thi policy, ghi audit metadata và liên kết token exchange với run/job cùng artifact digest, pipeline có thể dùng credential ngắn hạn mà vẫn kiểm soát được nguồn gốc và phạm vi quyền của từng lần truy cập.
