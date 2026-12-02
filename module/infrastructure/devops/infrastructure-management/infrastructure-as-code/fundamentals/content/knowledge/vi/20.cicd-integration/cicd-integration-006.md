# Ngăn đề xuất từ nguồn không tin cậy tiếp cận quyền môi trường sản xuất

Pipeline CI/CD của Infrastructure as Code (IaC) thường chạy mã do nhiều nguồn tạo ra: pull request từ nhánh tính năng, thay đổi từ fork bên ngoài, commit đã được review, bản phát hành và workflow tự động. Những nguồn này không có cùng mức độ tin cậy. Một pull request có thể chứa mã Terraform, module, script hoặc workflow độc hại; nếu pipeline chạy mã đó với credential production, mã có thể đọc state, truy cập secret hoặc thay đổi hạ tầng.

Nguyên tắc cốt lõi là **quyền sản xuất chỉ được cấp cho workflow chạy từ nguồn đã tin cậy và vượt qua các cổng kiểm soát đã định nghĩa**. Việc một job chạy thành công, một plan hợp lệ hoặc một người nhấn nút approve không tự chứng minh mã và artifact là an toàn. Cần thiết kế ranh giới giữa kiểm tra mã không tin cậy, tạo plan, phê duyệt và apply bằng danh tính, runner, artifact và quyền riêng biệt.

## 1. Mô hình mối đe dọa trong pipeline IaC

Mã IaC là mã có khả năng tác động đến hạ tầng và có thể thực thi logic trong quá trình kiểm tra. Một thay đổi không tin cậy có thể:

- Khai báo tài nguyên để mở cổng mạng, tạo tài khoản hoặc cấp quyền quản trị.
- Dùng data source hoặc provider để đọc thông tin từ cloud và backend.
- Thay đổi workflow để lấy token, in biến môi trường hoặc gửi dữ liệu ra ngoài.
- Thêm module, provider, action hoặc package có mã thực thi không an toàn.
- Thay đổi script kiểm tra, bước xác thực hoặc điều kiện phê duyệt.
- Tạo plan artifact có nội dung khác với thay đổi đã được reviewer kiểm tra.
- Tận dụng runner dùng chung, cache hoặc workspace còn lưu credential từ job trước.

Vì vậy, cần coi mã từ fork, pull request chưa review, branch không được bảo vệ và artifact không xác minh nguồn gốc là đầu vào không tin cậy. Ngay cả lệnh terraform plan cũng có thể khởi chạy provider plugin, đọc dữ liệu từ API hoặc thực thi các thành phần hỗ trợ cấu hình. Plan không phải một thao tác hoàn toàn vô hại nếu chạy với credential và môi trường có quyền truy cập rộng.

Phạm vi bảo vệ không chỉ là lệnh terraform apply. Nó bao gồm toàn bộ đường đi từ lúc nhận mã, tải dependency, chạy kiểm tra, tạo plan, lưu artifact, phê duyệt cho đến khi job nhận danh tính có quyền trên production.

## 2. Phân loại nguồn thay đổi theo mức độ tin cậy

Pipeline nên xác định nguồn thay đổi trước khi quyết định quyền được cấp:

| Nguồn | Mức tin cậy mặc định | Hành động phù hợp |
|---|---|---|
| Pull request từ fork bên ngoài | Không tin cậy | Kiểm tra tĩnh, lint và policy test trong môi trường không có secret |
| Pull request từ branch nội bộ chưa được review | Chưa tin cậy | Chạy kiểm tra giới hạn; không cấp quyền apply production |
| Commit trên branch đã được bảo vệ | Có điều kiện tin cậy | Có thể tạo plan theo chính sách và quyền được giới hạn |
| Commit đã merge vào branch phát hành | Tin cậy theo quy trình review | Tạo plan gắn với commit và chờ cổng phê duyệt |
| Release/tag đã xác minh | Tin cậy theo chính sách phát hành | Có thể triển khai theo environment approval và danh tính riêng |
| Workflow hoặc action bên thứ ba chưa rà soát | Không tin cậy | Không cho tiếp cận secret hoặc credential nhạy cảm |

“Nội bộ” không tự động đồng nghĩa với “đáng tin cậy”. Một tài khoản nội bộ bị xâm nhập hoặc một branch không có bảo vệ vẫn có thể đưa mã độc vào pipeline. Mức tin cậy cần dựa trên bảo vệ branch, review, nguồn workflow, danh tính người kích hoạt và các kiểm tra bắt buộc.

## 3. Tách pipeline kiểm tra pull request khỏi pipeline triển khai

Một thiết kế phổ biến là tách quy trình thành hai nhóm:

**Pipeline kiểm tra pull request**

- Chạy format, lint, validate, unit test và policy check.
- Không nhận secret production.
- Không nhận OIDC token có thể đổi thành production role.
- Không dùng backend hoặc state production.
- Dùng runner tạm thời hoặc môi trường sandbox nếu cần chạy mã có thể thực thi.
- Chỉ xuất kết quả kiểm tra và báo cáo gắn với commit.

**Pipeline triển khai từ nguồn đã tin cậy**

- Chỉ chạy sau khi thay đổi đã merge vào branch được bảo vệ hoặc release đã được xác minh.
- Dùng danh tính riêng cho môi trường đích.
- Tạo plan trong đúng backend, account/project và workspace.
- Lưu plan artifact có kiểm soát nguồn gốc và quyền truy cập.
- Chờ phê duyệt theo environment trước khi cấp quyền apply production.
- Áp dụng đúng plan đã được rà soát và xác minh.

~~~mermaid
flowchart TD
    A["Pull request / fork"] --> B["CI không có production secret"]
    B --> C["Format, lint, validate, unit và policy checks"]
    C --> D["Kết quả kiểm tra cho reviewer"]
    D --> E["Review và merge vào protected branch"]
    E --> F["Pipeline triển khai từ commit tin cậy"]
    F --> G["Plan với identity giới hạn"]
    G --> H["Rà soát plan và approval"]
    H --> I["Production environment gate"]
    I --> J["Apply với production role"]
    J --> K["Audit và xác minh sau triển khai"]
~~~

Không nên cho pipeline pull request tự chạy lại cùng workflow triển khai chỉ vì có một nhãn, comment hoặc biến đầu vào do người gửi pull request kiểm soát. Những tín hiệu đó có thể bị giả mạo hoặc thay đổi nếu không được xác thực và giới hạn người có quyền.

## 4. Vì sao plan từ mã không tin cậy vẫn nguy hiểm?

Plan thường được dùng để xem trước các thay đổi trước khi apply. Tuy nhiên, tạo plan có thể cần quyền đọc state và truy vấn API để refresh tài nguyên. Mã cấu hình cũng có thể gọi provider, data source hoặc external data source trong quá trình lập kế hoạch.

Rủi ro gồm:

- Credential đọc state có thể cho phép đọc thuộc tính nhạy cảm lưu trong state.
- Provider hoặc script có thể truy cập biến môi trường và dữ liệu mà runner được phép đọc.
- Data source có thể truy vấn tài nguyên production hoặc dữ liệu không nên tiết lộ cho người gửi pull request.
- Một cấu hình độc hại có thể đưa dữ liệu ra endpoint bên ngoài nếu môi trường cho phép kết nối mạng.
- Plan artifact có thể chứa giá trị nhạy cảm hoặc chi tiết hạ tầng.

Do đó, không nên cấp credential production chỉ để tạo plan cho một pull request chưa tin cậy. Có thể chạy kiểm tra tĩnh không cần cloud; nếu cần plan có tương tác provider, hãy dùng account sandbox với dữ liệu giả lập và quyền tối thiểu. Plan trên production nên được tạo từ commit đã qua review trong pipeline tin cậy.

Ngay cả quyền chỉ đọc cũng có thể nhạy cảm. Quyền đọc state, metadata mạng, danh tính và cấu hình bảo mật có thể tiết lộ cấu trúc nội bộ. Cần xác định rõ dữ liệu mà một pull request có thể truy cập.

## 5. Giới hạn quyền token của pipeline

Mỗi job chỉ nên nhận quyền cần cho nhiệm vụ của nó. Với GitHub Actions, có thể khai báo permissions ở mức workflow hoặc job. Nếu không cần token ghi hoặc OIDC, không cấp các quyền đó.

Ví dụ job kiểm tra pull request:

~~~yaml
name: IaC pull request checks

on:
  pull_request:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Format check
        run: terraform fmt -check -recursive

      - name: Initialize without backend
        run: terraform init -backend=false

      - name: Validate
        run: terraform validate
~~~

Đây là ví dụ tối giản cho kiểm tra cấu hình; môi trường thực tế cần pin action bên thứ ba theo commit SHA đã rà soát và kiểm tra dependency. Job không khai báo id-token: write, không truy cập production backend và không nhận cloud credential. terraform init -backend=false tránh khởi tạo backend từ cấu hình trong bước kiểm tra này, nhưng không biến mọi dependency hoặc mã thực thi thành đáng tin cậy. Runner vẫn cần được cô lập phù hợp.

Với workflow triển khai từ branch tin cậy, quyền OIDC có thể được cấp riêng ở job cần assume role:

~~~yaml
name: Deploy IaC to production

on:
  push:
    branches:
      - main

permissions:
  contents: read

jobs:
  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    environment: production-plan
    permissions:
      contents: read
      id-token: write
    runs-on: ubuntu-latest
    steps:
      - name: Checkout trusted commit
        uses: actions/checkout@v4

      - name: Obtain production session
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/iac-production-plan
          aws-region: ap-southeast-1

      - name: Verify identity
        run: aws sts get-caller-identity

      - name: Plan
        run: terraform plan -out=tfplan
~~~

Ví dụ minh họa job plan trên production bằng danh tính chỉ đọc cần thiết; cần cấu hình protected environment production-plan, branch restriction và trust policy tương ứng. Job apply phải là job riêng, gắn với protected environment production và role có quyền thay đổi. Không đưa credential vào job kiểm tra pull request.

## 6. Bảo vệ OIDC trust policy

Nếu cloud role chấp nhận OIDC token từ CI, trust policy phải giới hạn chính xác nguồn token được phép nhận role. Chỉ kiểm tra issuer của GitHub Actions hoặc một IdP tổ chức là chưa đủ vì issuer đó có thể phát hành token cho nhiều repository và workflow khác nhau.

Các điều kiện cần kiểm soát:

- **Issuer:** đúng IdP dự kiến, không tin cậy endpoint tương tự hoặc không xác minh.
- **Audience:** đúng dịch vụ nhận token, tránh token được phát hành cho mục đích khác.
- **Subject:** giới hạn repository, branch, tag hoặc environment cụ thể.
- **Event/workflow context:** nếu nền tảng cung cấp claim phù hợp, dùng để phân biệt pull request với push hoặc deployment.
- **Environment:** production role chỉ được nhận bởi job gắn với protected environment có kiểm soát.
- **Permission policy:** role chỉ được tạo, sửa hoặc xóa tài nguyên trong phạm vi triển khai cần thiết.

Ví dụ trust condition AWS cho job dùng GitHub Environment:

~~~json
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
~~~

Các giá trị account, organization và repository là chỗ giữ chỗ. Subject thực tế phụ thuộc cấu hình workflow và environment. Phải kiểm tra claim do IdP phát hành rồi mới viết điều kiện tin cậy. Không dùng wildcard rộng như mọi repository trong tổ chức cho role production nếu không có lý do và biện pháp bổ sung.

Trust policy xác định ai được nhận role; permission policy xác định role được làm gì. Cả hai phải được rà soát. Một subject bị giới hạn đúng nhưng role có quyền quản trị toàn tài khoản vẫn tạo ra rủi ro lớn.

## 7. Protected branch và quy tắc review

Branch production như main cần được bảo vệ để mã không thể tự ý đi vào đường triển khai:

- Bắt buộc pull request thay vì push trực tiếp.
- Yêu cầu số lượng review phù hợp và review từ code owner cho thư mục IaC/workflow nhạy cảm.
- Bắt buộc status checks từ pipeline được tin cậy.
- Chặn force push và xóa branch được bảo vệ.
- Yêu cầu cập nhật branch khi có thay đổi nền tảng hoặc xung đột quan trọng.
- Hủy hiệu lực approval cũ khi có commit mới làm thay đổi nội dung được review.
- Giới hạn người có quyền bypass quy tắc và ghi nhận mọi lần bypass.
- Bảo vệ file workflow, policy, backend và cấu hình trust bằng CODEOWNERS hoặc cơ chế tương đương.

Các file workflow, cấu hình action, Terraform provider, module source và policy có thể quyết định pipeline được cấp quyền gì. Thay đổi ở những file này cần được review bởi người hiểu ranh giới bảo mật CI/CD.

Không nên để một workflow tự sửa hoặc tự bỏ qua các status check bắt buộc của chính nó. Quyền quản trị repository và quyền sửa protection rules cũng cần được giới hạn.

## 8. Protected environment và phê duyệt production

Protected environment tạo cổng kiểm soát trước khi job được phép sử dụng tài nguyên hoặc secret gắn với môi trường. Với production, có thể yêu cầu:

- Reviewer được chỉ định phê duyệt deployment.
- Chỉ branch hoặc tag được phép mới có thể triển khai.
- Thời gian chờ hoặc cửa sổ triển khai theo chính sách.
- Quy tắc không cho người khởi tạo tự phê duyệt nếu nền tảng hỗ trợ.
- Ghi nhận người phê duyệt, commit, plan và lần triển khai.

Approval cần gắn với đúng nội dung sẽ được triển khai. Reviewer nên thấy commit SHA, môi trường đích, tóm tắt plan, các hành động create/update/replace/delete và những thay đổi nhạy cảm. Nếu source commit hoặc plan artifact thay đổi sau approval, phải tạo lại plan và yêu cầu review phù hợp.

Protected environment chỉ có tác dụng khi job cần quyền production thực sự bị ràng buộc với environment đó. Một job khác không gắn environment nhưng vẫn có thể nhận cùng role qua trust policy rộng sẽ làm mất ý nghĩa của cổng phê duyệt.

## 9. Tách quyền plan và apply

Plan và apply có nhu cầu quyền khác nhau. Có thể dùng các danh tính riêng:

| Job | Nguồn chạy | Quyền đề xuất |
|---|---|---|
| Static checks | Pull request, kể cả fork | Đọc repository; không cloud credential, không production secret |
| Sandbox plan | Pull request đã được chọn để kiểm thử | Quyền hạn chế trong account/project test; state riêng và dữ liệu giả lập |
| Production plan | Commit trên protected branch | Quyền đọc cần thiết trên production và state; không có quyền thay đổi nếu kiến trúc cho phép |
| Production apply | Commit/plan đã review và được phê duyệt | Quyền thay đổi đúng phạm vi tài nguyên production |
| Cleanup test | Job của môi trường test | Chỉ xóa tài nguyên có định danh của lần chạy test |

Trong thực tế, Terraform plan có thể cần quyền API vượt quá read-only đơn giản để refresh metadata hoặc truy vấn provider. Hãy kiểm tra hành vi provider và quyền thực tế. Nếu không thể tách hoàn toàn quyền plan/apply, có thể dùng cùng role nhưng chỉ cấp role sau khi nguồn đã tin cậy và environment gate đã đạt.

Không bao giờ dùng production apply role để tạo plan cho mã pull request chưa review. Quyền đọc state và API production cũng cần được đánh giá như dữ liệu nhạy cảm.

## 10. Bảo vệ plan artifact và liên kết với commit

Plan đã lưu có thể được dùng để áp dụng đúng thay đổi đã review, nhưng bản thân plan artifact cũng nhạy cảm và có thể bị thay thế. Pipeline cần bảo đảm artifact được tạo từ đúng mã nguồn và không thể bị sửa sau khi review.

Các thực hành:

- Gắn artifact với commit SHA, repository, workflow run, backend, workspace và môi trường.
- Lưu artifact trong kho có quyền truy cập hạn chế, thời hạn lưu ngắn và audit.
- Tạo checksum hoặc digest để xác minh artifact không bị thay đổi.
- Chỉ job tin cậy mới được tạo artifact dùng cho production apply.
- Job apply kiểm tra metadata và digest trước khi sử dụng.
- Không cho artifact từ pull request hoặc fork trở thành plan artifact production.
- Không tải artifact có tên giống nhau từ một run không được xác minh.
- Xem plan file là dữ liệu nhạy cảm vì có thể chứa giá trị cấu hình hoặc thông tin nhạy cảm.

Một quy trình mẫu:

~~~bash
terraform plan -out=tfplan
terraform show -no-color tfplan > tfplan-review.txt
sha256sum tfplan
~~~

Lưu ý: bản text phục vụ reviewer có thể làm lộ giá trị nhạy cảm tùy cấu hình và công cụ. Cần bảo vệ cả file plan lẫn bản tóm tắt, không công khai chúng trong log hoặc artifact mà người ngoài repository có thể đọc.

Apply nên sử dụng đúng plan đã được review nếu quy trình được thiết kế theo saved plan. Nếu plan hết hạn, state thay đổi hoặc cấu hình thay đổi, tạo plan mới và review lại. Không phê duyệt một plan rồi apply một plan khác.

## 11. Tránh workflow đặc quyền xử lý mã pull request

Một lỗi thiết kế nghiêm trọng là dùng trigger có quyền cao để chạy mã do pull request cung cấp. Ví dụ, GitHub Actions pull_request_target chạy workflow trong ngữ cảnh base repository và có thể được cấp quyền hoặc secret của repository. Nếu workflow checkout rồi thực thi mã từ head của pull request, mã không tin cậy có thể chạy trong ngữ cảnh đặc quyền.

Nguyên tắc:

- Không checkout và chạy script, action hoặc Terraform từ pull request trong job có secret/credential đặc quyền.
- Không dùng pull_request_target để chạy trực tiếp nội dung do contributor cung cấp.
- Nếu cần dùng trigger đặc quyền để gắn nhãn hoặc phản hồi, chỉ xử lý metadata đã kiểm tra; không thực thi mã head của pull request.
- Không truyền token ghi repository hoặc cloud token vào script do pull request kiểm soát.
- Tách workflow kiểm tra không đặc quyền khỏi workflow triển khai có đặc quyền.

Việc kiểm tra nội dung pull request, tạo comment hoặc cập nhật trạng thái cần dùng quyền token tối thiểu. Nếu một job cần quyền ghi để phản hồi, hãy tách job đó khỏi job thực thi mã không tin cậy và chỉ truyền dữ liệu đã kiểm tra.

## 12. Cô lập runner và dependency

Runner là một phần của ranh giới bảo mật. Self-hosted runner có thể giữ workspace, cache, process, file token hoặc credential giữa các job nếu không được dọn đúng cách.

Với mã không tin cậy:

- Ưu tiên runner ephemeral, hủy sau một job.
- Không chạy pull request từ fork trên runner có quyền truy cập mạng nội bộ hoặc production.
- Không chia sẻ filesystem, socket Docker hoặc credential store với job đặc quyền.
- Xóa workspace, cache và file tạm sau khi chạy.
- Giới hạn egress network khi test không cần truy cập Internet tùy tiện.
- Pin action và module bên thứ ba theo phiên bản hoặc commit đã rà soát.
- Kiểm tra .terraform.lock.hcl, checksum provider và nguồn module.
- Không dùng cache có thể bị pull request đầu độc rồi tái sử dụng trong job production.

Dependency IaC có thể thực thi mã hoặc thay đổi kết quả plan. Khi nâng cấp provider, module, action hoặc package, cần review nguồn, quyền, phiên bản và thay đổi. Một pipeline đáng tin cậy không nên tải phiên bản mới nhất không cố định của dependency rồi chạy với production role.

## 13. Workflow tái sử dụng và quyền kế thừa

Reusable workflow giúp chuẩn hóa quy trình nhưng cũng tạo thêm một lớp tin cậy. Workflow gọi có thể truyền input, secret hoặc permission cho workflow được gọi; nếu workflow dùng chung bị thay đổi hoặc tham chiếu đến nhánh không ổn định, nhiều repository có thể bị ảnh hưởng.

Khi sử dụng reusable workflow:

- Pin workflow bên ngoài theo commit SHA hoặc phiên bản phát hành đã kiểm tra.
- Chỉ khai báo permission cần thiết ở caller và callee.
- Tránh secrets: inherit nếu không cần chuyển toàn bộ secret.
- Không để workflow nhận input tùy ý rồi dùng input đó làm shell command hoặc đường dẫn có quyền cao.
- Xác minh repository, ref và môi trường caller trước khi cấp production role.
- Review thay đổi reusable workflow như thay đổi mã triển khai hạ tầng.
- Ghi nhận phiên bản workflow đã dùng trong kết quả deployment.

Một workflow trung tâm đáng tin cậy có thể giảm sai khác giữa các dự án, nhưng không tự bảo đảm an toàn nếu nó nhận mã hoặc artifact không tin cậy từ caller.

## 14. Ngăn thao tác sản xuất qua comment, label và input

Một số pipeline cho phép người dùng gõ comment như apply, thêm label hoặc nhập tham số để kích hoạt triển khai. Những cơ chế này cần kiểm soát chặt:

- Chỉ chấp nhận lệnh từ người dùng hoặc nhóm có quyền phù hợp.
- Kiểm tra repository, pull request, branch và trạng thái review.
- Không dùng nội dung comment trực tiếp làm shell command, Terraform argument hoặc biểu thức policy.
- Không để label do contributor tự thêm mở khóa production role.
- Gắn approval với commit SHA và plan digest cụ thể.
- Ghi audit ai yêu cầu, ai phê duyệt và job nào thực hiện.

Nếu có lệnh triển khai thủ công, nên sử dụng workflow dispatch có quyền được giới hạn, input được kiểm tra theo allowlist và protected environment. Không xem comment hoặc label đơn lẻ là bằng chứng đủ tin cậy.

## 15. Quy trình kiểm soát production từ đầu đến cuối

Một quy trình có thể được triển khai như sau:

1. Contributor mở pull request.
2. Pipeline không đặc quyền chạy format, lint, validate, unit test và policy checks.
3. Reviewer kiểm tra mã IaC, dependency, workflow, backend và policy.
4. Pull request chỉ được merge khi đạt required checks và review rules.
5. Pipeline tin cậy chạy từ commit trên protected branch.
6. Job plan nhận danh tính chỉ có quyền đọc cần thiết và tạo saved plan trong đúng môi trường.
7. Plan được lưu cùng commit SHA, môi trường, backend và digest; reviewer xem tóm tắt hành động.
8. Protected environment yêu cầu người có thẩm quyền phê duyệt.
9. Job apply nhận production role thông qua OIDC trust policy giới hạn theo repository/ref/environment.
10. Job xác minh danh tính, kiểm tra plan artifact rồi áp dụng đúng plan đã review.
11. Pipeline xác minh trạng thái sau triển khai và lưu audit evidence.
12. Credential hết hạn theo session; không lưu khóa dài hạn trong repository hoặc runner.

Nếu một bước thất bại hoặc dữ liệu nguồn thay đổi sau khi review, pipeline phải dừng và tạo lại plan thay vì tự bỏ qua cổng kiểm soát.

## 16. Checklist rà soát ranh giới tin cậy

Trước khi bật production deployment, hãy kiểm tra:

- [ ] Pull request từ fork không nhận production secret hoặc OIDC production token.
- [ ] Job kiểm tra mã không tin cậy không có quyền ghi repository hoặc cloud.
- [ ] Workflow không checkout và thực thi mã PR trong ngữ cảnh pull_request_target đặc quyền.
- [ ] Branch production yêu cầu review và status checks; bypass được giới hạn.
- [ ] File workflow, IaC, dependency và trust policy có code owner phù hợp.
- [ ] Production environment có reviewer và branch restrictions.
- [ ] OIDC trust policy giới hạn issuer, audience, subject và environment.
- [ ] Plan và apply dùng quyền riêng hoặc có cổng kiểm soát tương đương.
- [ ] Plan artifact được bảo vệ, gắn commit SHA và xác minh digest.
- [ ] Apply dùng đúng plan đã review; plan thay đổi phải được review lại.
- [ ] Runner không chia sẻ credential, workspace hoặc cache không tin cậy với job production.
- [ ] Action, provider và module được pin và rà soát nguồn.
- [ ] Log và artifact không làm lộ state, token hoặc secret.
- [ ] Audit có thể xác định commit, pipeline run, người phê duyệt và danh tính cloud.

## 17. Xử lý khi phát hiện pipeline không tin cậy đã nhận quyền production

Nếu phát hiện job từ nguồn không tin cậy đã nhận token hoặc credential production:

1. Dừng workflow và chặn các job tiếp theo có cùng đường cấp quyền.
2. Thu hồi hoặc vô hiệu hóa trust relationship/role session theo khả năng nền tảng.
3. Xác định issuer, subject, audience, repository, commit và thời gian token được cấp.
4. Kiểm tra audit log của cloud, backend state và repository để xác định hành động đã thực hiện.
5. Kiểm tra state, tài nguyên, policy và secret có bị đọc hoặc thay đổi không.
6. Thu hồi hoặc xoay vòng secret có khả năng đã bị lộ.
7. Cô lập runner và kiểm tra cache, workspace, artifact cùng file tạm.
8. Sửa trust policy, workflow trigger, permission và environment protection.
9. Tạo lại plan từ commit tin cậy và xác minh trạng thái hạ tầng trước khi mở lại triển khai.

Không chỉ xóa log hoặc rerun pipeline để làm mất dấu sự cố. Cần giữ bằng chứng cần thiết theo chính sách điều tra, đồng thời hạn chế quyền truy cập vào dữ liệu nhạy cảm.

## 18. Nguyên tắc thiết kế

- Xem mọi mã từ fork hoặc pull request chưa review là đầu vào không tin cậy.
- Không cấp production secret, state access hoặc cloud token cho job chạy mã không tin cậy.
- Tách static checks, sandbox testing, production plan và production apply thành các bước có quyền riêng.
- Bảo vệ branch, workflow, reusable workflow, dependency và policy như một phần của chuỗi triển khai.
- Giới hạn OIDC trust theo issuer, audience, repository, ref và protected environment.
- Dùng environment approval gắn với commit và plan cụ thể.
- Bảo vệ plan artifact và xác minh nguồn gốc trước apply.
- Dùng runner ephemeral, cache có kiểm soát và quyền tối thiểu.
- Không để comment, label hoặc input không xác thực mở khóa quyền production.
- Ghi audit đầy đủ và có quy trình ứng phó khi credential bị cấp sai.

Ngăn đề xuất từ nguồn không tin cậy tiếp cận quyền production đòi hỏi kiểm soát toàn bộ chuỗi CI/CD. Khi mã, runner, token, artifact và cổng phê duyệt được phân chia theo mức độ tin cậy, nhóm có thể nhận đóng góp từ nhiều nguồn mà vẫn giữ quyền thay đổi hạ tầng sản xuất trong một quy trình có thể kiểm tra và truy vết.
