# Ngăn dùng danh tính của luồng không tin cậy để nhận quyền đặc biệt

Liên kết danh tính (identity federation) cho phép một job CI/CD chứng minh danh tính với cloud provider hoặc dịch vụ bên ngoài và đổi token OIDC lấy credential tạm thời. Cơ chế này giảm nhu cầu lưu access key dài hạn trong repository secret. Tuy nhiên, credential ngắn hạn vẫn có thể rất mạnh. Nếu trust policy chấp nhận danh tính từ pull request, nhánh chưa được bảo vệ hoặc workflow không đáng tin cậy, một luồng chạy không an toàn có thể nhận chính quyền truy cập mà chỉ job phát hành đáng lẽ được sử dụng.

Trong phần **Liên kết danh tính** của module `DEVSECOPS_PIPELINE_SECURITY`, yêu cầu trực tiếp là **ngăn dùng danh tính của luồng không tin cậy để nhận quyền đặc biệt**. Phạm vi module bao gồm bảo vệ toàn bộ pipeline từ nguồn mã và định nghĩa workflow đến runner, dependency, secret và artifact phát hành. Vì vậy, trust policy phải ràng buộc danh tính vào đúng repository, sự kiện, ref, workflow hoặc environment đã được phê duyệt; job chỉ được yêu cầu token khi có nhu cầu; và role phía hệ thống đích chỉ được cấp quyền tối thiểu.

## 1. Identity federation trong CI/CD hoạt động như thế nào?

Với OpenID Connect (OIDC), nền tảng CI đóng vai trò identity provider (IdP). Khi job được phép yêu cầu token, nền tảng phát hành một JWT có chữ ký. JWT chứa issuer, audience và các claim mô tả ngữ cảnh chạy. Cloud provider hoặc dịch vụ đích xác minh chữ ký, issuer, audience và các điều kiện tin cậy, sau đó có thể cấp credential tạm thời cho role được chỉ định.

Luồng cơ bản:

```mermaid
sequenceDiagram
    participant J as CI job
    participant I as CI OIDC provider
    participant C as Cloud identity service
    participant R as Cloud role
    J->>I: Yêu cầu OIDC token
    I-->>J: JWT có issuer, audience và claims
    J->>C: Gửi JWT để đổi credential
    C->>C: Kiểm tra chữ ký và trust policy
    C->>R: Xác định role được phép nhận
    R-->>J: Credential tạm thời theo quyền của role
    J->>R: Gọi API trong phạm vi được cấp
```

Có bốn lớp kiểm soát cần phân biệt:

- **Issuer (`iss`):** xác định IdP nào phát hành token. Provider phải tin đúng issuer và kiểm tra khóa ký/metadata của IdP.
- **Audience (`aud`):** xác định token được phát hành cho dịch vụ nào. Trust policy cần yêu cầu audience đúng với dịch vụ nhận token, tránh token được phát hành cho mục đích khác bị tái sử dụng.
- **Subject (`sub`):** định danh chủ thể hoặc ngữ cảnh workload theo định dạng của IdP. Đây thường là điều kiện quan trọng để giới hạn repository, ref hoặc environment.
- **Claims bổ sung:** có thể mô tả repository ID, chủ sở hữu, sự kiện, workflow, ref, environment, reusable workflow hoặc runner. Chỉ dùng claim mà provider thực sự nhận và hỗ trợ làm điều kiện policy.

Token OIDC không tự tạo ra quyền truy cập. Quyền thực tế đến từ role hoặc service account mà trust policy cho phép job nhận. Vì thế, cần bảo vệ đồng thời **quyền yêu cầu token**, **điều kiện đổi token** và **quyền của role sau khi đổi token**.

## 2. Thế nào là luồng không tin cậy?

Một luồng được xem là không tin cậy khi mã, cấu hình hoặc dữ liệu điều khiển nó có thể đến từ người chưa được ủy quyền hoặc chưa qua review đủ mức. Các trường hợp thường gặp gồm:

- Pull request từ fork hoặc contributor bên ngoài.
- Pull request trên nhánh nội bộ nhưng thay đổi chưa được review, đặc biệt khi thay đổi workflow, script build hoặc action.
- Nhánh thử nghiệm, nhánh cá nhân hoặc tag có thể được người dùng không đủ thẩm quyền tạo.
- Workflow được kích hoạt bởi sự kiện có payload do người dùng kiểm soát.
- Workflow đặc quyền gọi reusable workflow hoặc action chưa được ghim và kiểm tra.
- Workflow chạy sau một workflow khác rồi tải artifact của lần chạy không tin cậy.
- Self-hosted runner dùng chung với job có quyền truy cập mạng nội bộ hoặc credential nhạy cảm.

Không thể chỉ dựa vào tên người khởi tạo hoặc việc workflow nằm trong repository chính để kết luận một lần chạy đáng tin cậy. Một job chạy trong repository nội bộ vẫn có thể thực thi mã do fork cung cấp. Một workflow có thể được kích hoạt từ nhánh được bảo vệ nhưng tải và chạy script hoặc artifact do một workflow khác tạo ra.

Cần xác định ranh giới tin cậy dựa trên **nguồn mã, sự kiện kích hoạt, ref, workflow revision, runner, artifact đầu vào và khả năng sửa cấu hình**. Nếu một trong các đầu vào có thể bị điều khiển bởi contributor chưa được tin cậy, job không nên nhận danh tính có quyền đặc biệt trừ khi có một lớp xác minh độc lập và chính sách rõ ràng cho phép.

## 3. Những kiểu cấu hình có thể cấp nhầm danh tính đặc quyền

| Lỗi cấu hình | Vì sao nguy hiểm | Kiểm soát cần có |
|---|---|---|
| Trust policy chỉ kiểm tra tên repository quá rộng | Mọi branch, tag hoặc loại sự kiện trong repository có thể khớp | So khớp chính xác subject/ref/environment và các claim cần thiết |
| Chấp nhận wildcard như `repo:ORG/REPO:*` | Có thể chấp nhận cả ngữ cảnh pull request hoặc branch không được bảo vệ | Dùng điều kiện chính xác; chỉ wildcard khi có lý do và phạm vi được chứng minh |
| Job kiểm thử pull request có `id-token: write` | Mã pull request có thể yêu cầu OIDC token | Chỉ cấp quyền token cho job deploy riêng |
| Environment production không giới hạn branch | Workflow từ ref không mong muốn có thể xin phê duyệt hoặc truy cập environment | Required reviewers và deployment branch/tag rules |
| Workflow đặc quyền chạy mã pull request | Mã không tin cậy chạy trong ngữ cảnh có quyền của repository đích | Không checkout/thực thi mã PR trong workflow đặc quyền |
| Workflow sau `workflow_run` tin artifact từ lần chạy trước | Artifact có thể được tạo bởi workflow hoặc commit không tin cậy | Xác minh run ID, repository, head SHA, nguồn artifact, digest và nội dung trước khi dùng |
| Reusable workflow hoặc action không được ghim | Nội dung thực thi có thể thay đổi mà caller không thay đổi | Ghim commit SHA và review thay đổi workflow dùng chung |
| Role cloud có quyền quản trị rộng | Token hợp lệ bị lạm dụng có thể gây tác động lớn | Role riêng cho nhiệm vụ, resource scope nhỏ và session ngắn hạn |

### Ví dụ về subject của GitHub Actions

GitHub Actions tạo subject (`sub`) theo ngữ cảnh chạy. Các định dạng mặc định phổ biến gồm:

- Job chạy trên branch: `repo:ORG/REPO:ref:refs/heads/BRANCH`
- Job chạy trên tag: `repo:ORG/REPO:ref:refs/tags/TAG`
- Job gắn với environment: `repo:ORG/REPO:environment:ENVIRONMENT`
- Sự kiện pull request: `repo:ORG/REPO:pull_request`

Định dạng thực tế có thể thay đổi nếu tổ chức cấu hình custom subject claim template. Luôn kiểm tra token/claim mà IdP thực sự phát hành và tài liệu của provider trước khi viết trust policy.

Điểm dễ bỏ sót: khi job sử dụng GitHub Environment, subject mặc định chứa tên environment thay vì branch ref. Vì vậy, trust policy khớp `repo:ORG/REPO:environment:production` cần đi cùng branch/tag deployment rules của environment, required reviewers và bảo vệ workflow. Nếu chỉ kiểm tra subject này mà environment cho phép mọi branch, ranh giới branch chưa được bảo vệ.

## 4. Thiết kế trust policy theo danh tính đã được phê duyệt

Trust policy nên giới hạn càng cụ thể càng tốt theo các thuộc tính provider hỗ trợ:

1. **Issuer chính xác:** chỉ tin IdP chính thức đã cấu hình.
2. **Audience chính xác:** chỉ chấp nhận token dành cho dịch vụ nhận token.
3. **Repository hoặc repository ID:** giới hạn đúng repository và tổ chức sở hữu. Nếu provider hỗ trợ claim ID ổn định, có thể dùng để giảm phụ thuộc vào tên repository.
4. **Ref hoặc environment:** chỉ chấp nhận branch/tag đã bảo vệ hoặc environment đã có approval và deployment rules.
5. **Workflow identity:** nếu provider hỗ trợ claim workflow hoặc reusable workflow, giới hạn workflow phát hành được phép yêu cầu role.
6. **Sự kiện:** loại trừ pull request và sự kiện không phù hợp khi provider hỗ trợ điều kiện claim này.
7. **Role permissions:** sau khi xác thực danh tính, role vẫn chỉ có quyền cần thiết trên tài nguyên cụ thể.

Không phải provider nào cũng hỗ trợ mọi claim hoặc cho phép dùng mọi claim trong trust policy. Ví dụ, một dịch vụ có thể chỉ hỗ trợ `aud` và `sub` cho GitHub OIDC. Không tự thêm điều kiện dựa trên claim chưa được provider hỗ trợ rồi cho rằng policy đã bảo vệ. Nếu cần kiểm soát branch khi subject chỉ chứa environment, cấu hình branch rules ở chính environment và bảo vệ quyền sửa cấu hình đó.

### Ví dụ trust policy AWS cho environment production

Đoạn JSON sau minh họa trust policy chỉ chấp nhận token có audience của AWS STS và subject đúng environment production trong một repository cụ thể. Thay `ORG`, `REPO` và account ID bằng giá trị thực tế. Provider OIDC `token.actions.githubusercontent.com` cần được đăng ký trong AWS account.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:ORG/REPO:environment:production"
        }
      }
    }
  ]
}
```

Policy này chỉ xác thực danh tính được phép assume role. Nó **không** giới hạn các hành động AWS sau khi role được nhận. Cần gắn permission policy riêng cho role, chỉ cho phép các hành động deploy cần thiết trên đúng tài nguyên. Ngoài ra, environment `production` trong GitHub phải giới hạn branch/tag được phép deploy và bật required reviewers. Subject theo environment không tự chứng minh branch là `main`.

Với provider hỗ trợ claim workflow/ref riêng, có thể ràng buộc thêm workflow phát hành, repository ID hoặc ref theo tài liệu của provider. Với AWS, không giả định rằng mọi claim tùy chỉnh của GitHub đều có thể dùng làm IAM condition key; hãy thiết kế dựa trên claim AWS thực sự hỗ trợ.

## 5. Chỉ cấp `id-token: write` cho job cần liên kết danh tính

Trong GitHub Actions, `id-token: write` cho phép job yêu cầu OIDC token từ GitHub. Quyền này không tự cấp quyền ghi repository hoặc quyền trong cloud, nhưng nếu trust policy cho phép, job có thể đổi token lấy credential bên ngoài. Vì vậy, job chạy mã chưa tin cậy không nên nhận scope này.

Ví dụ tách job kiểm thử và triển khai:

```yaml
name: release

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests
        run: ./ci/test.sh

      - name: Build candidate
        run: ./ci/build.sh

      - name: Upload candidate
        uses: actions/upload-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Download candidate
        uses: actions/download-artifact@<40_HEX_COMMIT_SHA>
        with:
          name: candidate
          path: dist/

      - name: Verify artifact provenance
        run: ./ci/verify-provenance.sh dist/

      - name: Obtain cloud credentials and deploy
        run: ./ci/deploy-with-oidc.sh dist/
```

Các điểm cần cấu hình cùng workflow:

- Job `verify` không có `id-token: write`, không nhận secret production và chỉ có quyền đọc repository.
- Job `deploy` chỉ chạy sau khi `verify` thành công và trên push lên `main`. Điều kiện `if` là lớp kiểm soát bổ sung, không thay thế branch protection hoặc trust policy.
- Environment `production` phải có required reviewers và deployment branch rules chỉ cho phép branch/tag được phê duyệt. Người có quyền sửa environment protection cũng cần được kiểm soát.
- Trust policy của cloud phải khớp đúng issuer, audience và subject/environment dự kiến. Role cloud chỉ có quyền triển khai dịch vụ mục tiêu.
- Artifact cần được xác minh digest và provenance trước deploy. Không mặc nhiên tin artifact chỉ vì nó được tải từ cùng workflow run; kiểm tra repository, run, commit và nguồn tạo.
- Các action phải được ghim vào commit SHA đầy đủ đã review. Placeholder SHA trong ví dụ cần được thay trước khi dùng.

Nếu một job cần upload báo cáo SARIF, ghi package hoặc tạo release, cấp đúng scope cho job đó. Không cấp `id-token: write` chỉ vì workflow có một job deploy khác.

## 6. Bảo vệ các trigger và workflow đặc quyền

Trust policy không thể bù đắp cho một workflow được phép thực thi mã không tin cậy trong ngữ cảnh đặc quyền. Cần thiết kế trigger và đường chuyển dữ liệu giữa workflow cẩn thận.

**Pull request:** Job chạy mã từ pull request, nhất là fork, nên chỉ có quyền đọc và không nhận secret hoặc OIDC. Nếu cần test từ fork, chạy trong runner cô lập và dùng artifact đầu ra như dữ liệu không tin cậy cho đến khi được xác minh.

**`pull_request_target`:** Sự kiện này chạy workflow theo ngữ cảnh của repository đích và có thể có quyền/secret cao hơn pull request thông thường. Không checkout rồi thực thi mã, script hoặc action do pull request cung cấp trong workflow đó. Nếu cần tự động gắn nhãn hoặc phản hồi metadata, xử lý dữ liệu sự kiện như input không tin cậy và không cấp danh tính cloud đặc quyền.

**`workflow_run`:** Workflow được kích hoạt sau một workflow khác có thể chạy với quyền cao hơn. Không tải rồi thực thi artifact, script hoặc repository state do workflow nguồn không tin cậy tạo ra. Xác minh repository, workflow identity, run ID, head SHA, artifact digest và nội dung trước khi tiêu thụ. Không dùng artifact làm kênh chuyển mã có thể thực thi sang job đặc quyền.

**`workflow_dispatch`:** Hạn chế ai có thể kích hoạt và branch nào được phép chạy. Inputs là dữ liệu do người gọi cung cấp; xác thực và kiểm tra trước khi dùng trong lệnh hoặc policy.

**Reusable workflow:** Ghim reusable workflow vào commit SHA đã review; kiểm tra caller, permissions được truyền và secrets được chuyển tiếp. Workflow được gọi không thể tự nâng quyền vượt quá quyền caller cấp, nhưng caller có thể cấp quyền quá rộng. Nếu provider hỗ trợ claim workflow identity, đưa reusable workflow được phê duyệt vào trust policy.

**Tag và release:** Chỉ cho phép tag phát hành được tạo bởi người/nhóm có thẩm quyền, bảo vệ quy tắc tag và xác minh tag trỏ đến commit đã được review. Không coi mọi tag là nguồn tin cậy chỉ vì tag có tên giống phiên bản phát hành.

## 7. Phòng ngừa rò rỉ và lạm dụng token OIDC

OIDC token là bearer token trong thời gian hiệu lực: bất kỳ bên nào lấy được token và đáp ứng điều kiện đổi token có thể thử sử dụng nó. Credential tạm thời giảm thời gian phơi lộ nhưng không loại bỏ rủi ro nếu token bị ghi vào log hoặc gửi ra ngoài.

Các kiểm soát nên áp dụng:

- Chỉ yêu cầu token ngay trước bước cần truy cập dịch vụ đích; không tạo token sớm rồi để trong workspace lâu.
- Không in JWT, access token, response credential hoặc biến môi trường nhạy cảm ra log.
- Không lưu token trong cache, artifact, file build hoặc output của step.
- Hạn chế network egress của runner nếu job chỉ cần gọi một số dịch vụ xác định.
- Dùng credential session ngắn hạn và giới hạn thời gian session theo khả năng provider.
- Cấp role riêng cho staging và production; tránh dùng một role quản trị chung.
- Kiểm tra log phát hành credential và hoạt động API của cloud để phát hiện token được sử dụng ngoài workflow hoặc thời điểm dự kiến.
- Thu hồi role/trust relationship hoặc credential có liên quan khi phát hiện cấu hình sai; xác định artifact và tài nguyên đã bị truy cập.

Không truyền token OIDC cho action bên thứ ba nếu action không cần gọi hệ thống đích. Nếu cần sử dụng action để lấy credential, review mã và nguồn action, ghim SHA và giới hạn quyền của job.

## 8. Kiểm toán danh tính được liên kết

Một lần triển khai có thể kiểm toán cần nối được các bằng chứng từ CI sang cloud:

| Bằng chứng | Câu hỏi cần trả lời |
|---|---|
| Repository, repository ID và source revision | Mã nào được kiểm tra và phát hành? |
| Event, ref, workflow file và workflow revision | Điều gì kích hoạt job và workflow nào thực thi? |
| Job identity và OIDC claims đã xác minh | Danh tính nào đã yêu cầu token và vì sao được chấp nhận? |
| Issuer và audience | Token đến từ IdP nào và dành cho dịch vụ nào? |
| Role/service account và session ID | Credential tạm thời được đổi thành quyền nào? |
| Environment approval | Ai hoặc policy nào cho phép triển khai? |
| Artifact digest và provenance | Artifact nào được xác minh và triển khai? |
| Cloud API audit log | Credential đã thực hiện hành động gì trên tài nguyên nào? |

Log CI và log cloud nên có thông tin liên kết như workflow run ID, session name, role ARN/service account, artifact digest và deployment ID. Tránh ghi toàn bộ token hoặc secret để tạo liên kết; dùng metadata không nhạy cảm và identifier của session.

Khi điều tra một job nhận nhầm quyền, hãy xác định claim nào khiến trust policy khớp, trigger và workflow revision nào đã chạy, ai có thể sửa các cấu hình liên quan, credential đã gọi API nào và artifact nào bị ảnh hưởng. Sau đó thu hồi hoặc thu hẹp quyền, sửa trust policy, bảo vệ environment/branch và đánh giá lại các lần triển khai trong khoảng thời gian bị ảnh hưởng.

## 9. Checklist review trust policy và workflow

- **Issuer:** Provider chỉ tin đúng issuer OIDC dự kiến?
- **Audience:** Audience được so khớp chính xác với dịch vụ nhận token?
- **Subject:** Subject có giới hạn đúng repository và branch, tag hoặc environment được phép?
- **Repository identity:** Nếu hỗ trợ, policy có kiểm tra repository ID/owner ID để tránh phụ thuộc vào tên dễ thay đổi?
- **Workflow:** Workflow hoặc reusable workflow được phép yêu cầu role đã được review và ghim vào revision đáng tin?
- **Event:** Pull request, fork, workflow dispatch không được kiểm soát và trigger không tin cậy có bị loại trừ?
- **Environment:** Production có required reviewers và deployment branch/tag rules?
- **Job permission:** Chỉ job cần federation mới có `id-token: write`?
- **Role:** Role chỉ có quyền cần thiết trên đúng tài nguyên và có thời hạn session phù hợp?
- **Artifact:** Digest/provenance được xác minh trước khi deploy; artifact từ workflow không tin cậy không được thực thi trực tiếp?
- **Runner và secrets:** Job đặc quyền chạy trên runner phù hợp, không nhận dữ liệu/secret không cần thiết?
- **Audit:** Có thể truy vết claims, role session, cloud API, artifact và phê duyệt của một lần triển khai?

Một security gate nên từ chối phát hành nếu subject/audience không khớp chính xác, workflow không nằm trong danh sách tin cậy, environment chưa được phê duyệt, role vượt phạm vi cần thiết hoặc artifact thiếu provenance hợp lệ. Ngoại lệ phải có chủ sở hữu, lý do, phạm vi và thời hạn; không cho job tự bỏ qua trust policy.

## Kết luận

Identity federation giúp CI/CD truy cập hệ thống bên ngoài bằng credential ngắn hạn, nhưng độ an toàn phụ thuộc vào việc xác định đúng workload nào được phép nhận credential. Hãy ràng buộc issuer, audience, subject và các claim được provider hỗ trợ; bảo vệ branch, workflow và environment; chỉ cấp `id-token: write` cho job phát hành; giới hạn role; và xác minh artifact trước khi triển khai. Như vậy, luồng không tin cậy không thể dựa vào danh tính chung của repository để nhận quyền đặc biệt.
