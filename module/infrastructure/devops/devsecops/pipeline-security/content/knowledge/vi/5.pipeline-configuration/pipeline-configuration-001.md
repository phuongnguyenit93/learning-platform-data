# Xem tệp pipeline như mã có thể thay đổi quyền và luồng thực thi

Trong `DEVSECOPS_PIPELINE_SECURITY`, tệp pipeline là mã điều khiển quá trình xây dựng và phát hành phần mềm. Workflow YAML, pipeline definition, script được gọi, tham số, biến môi trường và cấu hình runner quyết định sự kiện nào kích hoạt công việc, lệnh nào được thực thi, dữ liệu nào được truyền giữa các bước và danh tính nào nhận quyền truy cập. Vì vậy, thay đổi một tệp cấu hình có thể làm thay đổi ranh giới tin cậy và quyền hạn của toàn bộ pipeline.

Không nên xem pipeline file là tài liệu mô tả thuần túy. Bộ điều phối diễn giải cấu hình thành các hành động thực tế: tạo job, chọn runner, cấp token, tải action, chạy script, xử lý artifact và triển khai. Cấu hình sai hoặc bị sửa trái phép có thể tạo ra hành vi nguy hiểm ngay cả khi mã ứng dụng không thay đổi. Bảo vệ pipeline vì thế phải áp dụng các nguyên tắc quản lý mã nguồn, review, kiểm thử, phân quyền và kiểm toán tương tự như với mã ứng dụng.

## 1. Pipeline-as-code là gì?

Pipeline-as-code là cách định nghĩa quy trình CI/CD bằng các tệp có thể quản lý phiên bản, review và thực thi tự động. Tệp có thể dùng YAML, JSON, DSL hoặc script tùy nền tảng. Bộ điều phối đọc định nghĩa đó và biến nó thành đồ thị công việc gồm trigger, job, step, điều kiện, phụ thuộc, quyền và đầu ra.

Một pipeline file thường kiểm soát nhiều khía cạnh:

| Thành phần cấu hình | Hành vi được quyết định | Tác động bảo mật |
|---|---|---|
| Trigger và event filter | Sự kiện, nhánh, tag hoặc thao tác nào khởi chạy workflow | Có thể cho phép nguồn chưa tin cậy kích hoạt job có quyền cao. |
| Job và step | Lệnh, action, container hoặc script được thực thi | Có thể đưa mã mới vào runner và truy cập dữ liệu mà job nhìn thấy. |
| Dependency và điều kiện | Thứ tự chạy, nhánh điều kiện, kết quả cần đạt | Có thể bỏ qua kiểm tra hoặc cho job đặc quyền chạy khi điều kiện chưa thỏa mãn. |
| Runner selection | Máy hoặc nhóm máy nhận job | Có thể đưa mã không tin cậy lên runner có quyền mạng hoặc host nhạy cảm. |
| Permission và identity | Token, service account, role hoặc quyền API được cấp | Có thể mở rộng quyền đọc/ghi, truy cập registry, cloud hoặc môi trường đích. |
| Environment và secrets | Secret nào được cung cấp, khi nào và cho job nào | Có thể làm lộ credential hoặc cho phép sử dụng sai mục đích. |
| Input, output và artifact | Dữ liệu truyền giữa step/job, cache và file phát hành | Có thể tạo đường đưa dữ liệu bị thao túng vào job có đặc quyền. |
| Reusable component | Action, plugin, template, image hoặc workflow bên ngoài | Có thể đưa mã của bên thứ ba vào pipeline với quyền của job gọi nó. |

Các tệp được gọi gián tiếp cũng thuộc phạm vi pipeline-as-code. Ví dụ, workflow gọi `./ci/build.sh`; script đó gọi `./tools/package.sh` và đọc `build.env`. Cả ba file đều có thể thay đổi kết quả build và cần được quản lý như mã thực thi. Tương tự, tham chiếu tới action, image hoặc reusable workflow bên ngoài là một phụ thuộc thực thi, dù nội dung của nó không nằm trong repository hiện tại.

## 2. Vì sao cấu hình có thể thay đổi quyền

Quyền trong pipeline thường đến từ nhiều nguồn: token do nền tảng CI cấp, secret của repository hoặc environment, danh tính liên kết qua OIDC, service account trên runner, credential của container registry và quyền mạng của host. Tệp pipeline có thể quyết định job nào nhận các quyền đó hoặc gọi bước nào để sử dụng chúng.

Một thay đổi tưởng như nhỏ có thể làm tăng đặc quyền:

- Thêm quyền ghi repository hoặc package vào job vốn chỉ cần đọc mã.
- Đổi runner label để job chạy trên máy có quyền truy cập mạng nội bộ hoặc production.
- Chuyển secret từ một environment được bảo vệ sang biến môi trường ở cấp workflow.
- Thay điều kiện để job deploy chạy trên mọi nhánh thay vì chỉ trên nhánh/tag phát hành.
- Gọi một reusable workflow hoặc action bên ngoài có thể nhận token và secret của caller.
- Thêm bước dùng credential của runner để truy cập cloud hoặc registry.
- Thay đổi quyền kế thừa ở cấp workflow khiến nhiều job nhận quyền rộng hơn dự kiến.

Do đó, khi review pipeline file, cần truy vết quyền hiệu lực của job sau khi áp dụng mọi cấu hình mặc định, kế thừa, policy của tổ chức và quyền do runner cung cấp. Không chỉ đọc dòng permission mới được thêm; phải xác định danh tính thực tế mà process chạy dưới quyền đó và tài nguyên mà danh tính có thể truy cập.

## 3. Cấu hình cũng thay đổi luồng thực thi

Pipeline file quyết định những bước nào được chạy và trong điều kiện nào. Các lỗi phổ biến không chỉ là lệnh nguy hiểm mà còn là logic điều khiển thiếu chặt chẽ.

### Trigger và điều kiện

Trigger xác định nguồn sự kiện có thể khởi chạy workflow. Các sự kiện như pull request từ fork, push vào nhánh thử nghiệm, tag phát hành, webhook hoặc thao tác thủ công có mức độ tin cậy khác nhau. Điều kiện nhánh hoặc tag cần được đánh giá cùng nguồn sự kiện và danh tính người yêu cầu; chỉ kiểm tra tên nhánh không đủ để chứng minh nguồn thay đổi đáng tin cậy.

Điều kiện của job cũng cần được xem là kiểm soát bảo mật. Ví dụ, một biểu thức có thể cho phép deploy khi job scan bị bỏ qua hoặc trả về trạng thái không xác định. Cần phân biệt rõ thành công, thất bại, lỗi, bị hủy và chưa chạy. Đối với hành động đặc quyền, thiếu kết quả kiểm tra bắt buộc phải được xử lý theo chính sách chặn hoặc ngoại lệ có phê duyệt.

### Phụ thuộc giữa job và step

Quan hệ phụ thuộc thường biểu diễn thứ tự và điều kiện chạy, nhưng không tự bảo đảm tính toàn vẹn của dữ liệu đầu ra. Job publish phụ thuộc vào job build không có nghĩa artifact do build tạo ra đã được xác minh. Job sau phải kiểm tra nguồn, digest, metadata và bằng chứng provenance trước khi sử dụng.

Đặc biệt, các cơ chế tiếp tục khi thất bại, điều kiện luôn chạy hoặc xử lý lỗi tùy chỉnh có thể làm thay đổi ý nghĩa của gate. Reviewer phải xác định điều gì xảy ra khi bước scan timeout, không tạo báo cáo, bị hủy hoặc không được lập lịch.

### Input và expression

Dữ liệu từ pull request, issue, webhook, tag, branch name, dispatch input hoặc API bên ngoài có thể do người dùng kiểm soát. Nếu dữ liệu được nội suy trực tiếp vào shell command, PowerShell, expression hoặc đường dẫn thực thi, nó có thể làm thay đổi lệnh được chạy. Cần truyền dữ liệu qua input/argument an toàn, xác thực định dạng, giới hạn giá trị và tránh ghép chuỗi đầu vào vào câu lệnh.

### Reusable workflow và thành phần ngoài

Workflow tái sử dụng, action, plugin và container image giúp chuẩn hóa quy trình nhưng cũng tạo thêm ranh giới tin cậy. Thành phần được gọi có thể nhận input, token, secret hoặc quyền mà job caller cung cấp. Cần ghim phiên bản bất biến hoặc digest, xác minh nguồn và quyền, review thay đổi cập nhật và chỉ truyền các quyền cần thiết.

## 4. Mô hình luồng điều khiển và quyền

Sơ đồ sau minh họa cách một pipeline file chuyển sự kiện thành job và hành động đặc quyền. Mỗi điểm quyết định phải có policy và bằng chứng phù hợp.

```mermaid
flowchart TD
    Event[Sự kiện: push / PR / tag / webhook] --> Trigger[Trigger và bộ lọc nguồn]
    Trigger --> Workflow[Pipeline definition]
    Workflow --> Policy[Policy: job, điều kiện, quyền]
    Policy --> Runner[Runner được chọn]
    Runner --> Steps[Step / action / script]
    Steps --> Results[Kết quả test, scan và artifact]
    Results --> Gate[Security gate và xác minh provenance]
    Gate -->|Đạt| Privileged[Job publish / deploy]
    Gate -->|Không đạt hoặc thiếu| Block[Chặn / ngoại lệ được phê duyệt]
    Privileged --> Target[Registry / hệ thống đích]
    Workflow -.-> Audit[Audit log và policy evidence]
    Runner -.-> Audit
    Gate -.-> Audit
    Privileged -.-> Audit
```

Một cấu hình an toàn cần bảo đảm rằng:

1. Nguồn sự kiện được phân loại trước khi job được cấp quyền.
2. Quyền được cấp ở phạm vi hẹp nhất, thường theo job và environment.
3. Runner được chọn theo mức tin cậy của đầu vào và nhiệm vụ cần thực hiện.
4. Mã và dữ liệu đầu vào không tin cậy được xử lý trong môi trường cách ly.
5. Job đặc quyền kiểm tra lại điều kiện, artifact và provenance trước khi hành động.
6. Các quyết định quan trọng có thể truy vết từ cấu hình, commit và run ID tới artifact hoặc hệ thống đích.

## 5. Các nhóm rủi ro khi quản lý pipeline file

| Nhóm rủi ro | Ví dụ thay đổi cấu hình | Hậu quả | Kiểm soát chính |
|---|---|---|---|
| Trigger không an toàn | Cho phép workflow nhạy cảm chạy từ fork hoặc mọi nhánh | Mã chưa review chạy trong ngữ cảnh có quyền | Phân loại nguồn sự kiện; giới hạn trigger và quyền; dùng runner cách ly. |
| Quyền quá rộng | Cấp token ghi hoặc role cloud ở cấp workflow | Job không cần quyền vẫn có thể sử dụng quyền đó | Quyền tối thiểu theo job; danh tính riêng cho build, publish và deploy. |
| Bỏ qua security gate | Sửa điều kiện hoặc biến lỗi scanner thành thành công | Artifact không đạt chính sách được phát hành | Required checks; policy-as-code; fail closed với trạng thái thiếu hoặc lỗi. |
| Command injection | Ghép input từ PR/webhook vào lệnh shell | Thực thi lệnh ngoài dự kiến trên runner | Input an toàn, kiểm tra định dạng, tách dữ liệu khỏi câu lệnh. |
| Thành phần ngoài không ghim | Dùng tag có thể thay đổi cho action hoặc image | Mã bên ngoài đổi hành vi mà không có diff tương ứng | Ghim phiên bản/digest; xác minh nguồn; review cập nhật. |
| Rò rỉ secret | Truyền secret vào job hoặc log không cần thiết | Mất credential repository, registry hoặc cloud | Secret scope hẹp; token ngắn hạn; masking và ngăn log nhạy cảm. |
| Artifact không đáng tin | Dùng tag thay đổi hoặc artifact từ job không xác minh | Phát hành sai nội dung hoặc không truy xuất được nguồn gốc | Digest bất biến; provenance; chữ ký và xác minh trước deploy. |
| Tồn lưu runner | Dùng workspace/cache/host giữa job khác mức tin cậy | Job sau chịu ảnh hưởng từ trạng thái job trước | Runner dùng một lần; cache phân vùng; làm sạch và tái tạo host. |
| Mất kiểm toán | Không lưu phiên bản policy, run ID hoặc quyết định gate | Không thể điều tra ai thay đổi và điều gì đã phát hành | Log tập trung, audit trail và liên kết source–build–artifact–deploy. |

## 6. Quản lý pipeline file như mã nguồn

Pipeline file cần nằm trong hệ thống quản lý phiên bản cùng ứng dụng hoặc trong repository cấu hình được kiểm soát. Mọi thay đổi nên có diff, tác giả, commit, reviewer và lịch sử merge rõ ràng. Tránh chỉnh sửa trực tiếp cấu hình đang chạy qua giao diện quản trị nếu thay đổi đó không được xuất ngược về nguồn chuẩn và lưu audit.

Các kiểm soát nền tảng gồm:

- Bảo vệ nhánh phát hành và thư mục chứa workflow, script, policy, manifest triển khai.
- Dùng CODEOWNERS hoặc cơ chế tương đương để yêu cầu review từ nhóm sở hữu pipeline/bảo mật.
- Bắt buộc approval độc lập với thay đổi nhạy cảm; approval phải gắn với commit/candidate hiện tại.
- Yêu cầu lint, schema validation, policy check và secret scanning thành required checks.
- Làm mất hiệu lực approval và kết quả kiểm tra phụ thuộc nội dung khi commit hoặc merge candidate thay đổi.
- Giới hạn quyền bypass; mọi ngoại lệ phải có người phê duyệt, lý do, phạm vi, thời hạn và bằng chứng.
- Quản lý thay đổi ngoài repository như runner pool, secret mapping, branch protection và OIDC trust policy qua quy trình có kiểm toán.

Review cần bao phủ cả thay đổi gián tiếp. Khi workflow gọi script, reviewer phải xem script đó và những cấu hình mà nó đọc. Khi một action được nâng phiên bản, reviewer cần hiểu nội dung thay đổi, quyền được cấp và nguồn phát hành. Một diff nhỏ không nhất thiết đồng nghĩa với tác động nhỏ.

## 7. Kiểm tra cấu hình trước khi thực thi

Pipeline file cần được kiểm tra trước khi merge và tiếp tục được đánh giá tại thời điểm chạy. Hai thời điểm này có mục đích khác nhau: kiểm tra trước merge phát hiện lỗi cấu hình trong thay đổi; kiểm tra runtime xác minh điều kiện thực tế như nguồn sự kiện, danh tính, ref, quyền, environment và artifact.

| Lớp kiểm tra | Nội dung | Kết quả cần lưu |
|---|---|---|
| Syntax/schema validation | Cấu trúc YAML/JSON/DSL, trường bắt buộc, tham chiếu và kiểu dữ liệu | Kết quả parse/validation gắn với commit. |
| Workflow lint | Trigger, job graph, điều kiện, biến và tham số có vấn đề | Vị trí lỗi và cảnh báo cụ thể. |
| Policy-as-code | Quyền, runner, trigger, secret, action và deploy condition có vi phạm policy | Quyết định pass/fail và phiên bản policy. |
| Secret scanning | Credential vô tình xuất hiện trong file hoặc script | Phát hiện, vị trí, xử lý và xác nhận thu hồi credential nếu cần. |
| Dependency/action verification | Phiên bản, digest, nguồn và chữ ký của thành phần ngoài | Danh sách thành phần được chấp nhận và bằng chứng xác minh. |
| Runtime authorization | Nguồn sự kiện, ref, identity, approval và môi trường tại thời điểm chạy | Quyết định cấp quyền và danh tính được sử dụng. |
| Artifact verification | Digest, provenance, chữ ký và trạng thái gate | Kết quả xác minh trước publish/deploy. |

Không được xem cấu hình hợp lệ về cú pháp là cấu hình an toàn. Một file YAML có thể parse thành công nhưng vẫn cấp quyền ghi rộng, chạy từ nguồn không tin cậy hoặc bỏ qua security gate. Policy check cần hiểu ngữ nghĩa của cấu hình và áp dụng quy tắc theo bối cảnh.

## 8. Ví dụ cấu hình khái niệm

Ví dụ sau minh họa cách tách quyền theo job. Tên trường chỉ mang tính khái niệm; cú pháp thực tế phụ thuộc nền tảng CI/CD.

```yaml
workflow:
  triggers:
    pull_request:
      trust_tier: untrusted
    protected_release_tag:
      trust_tier: release

jobs:
  verify:
    runs_on: isolated_untrusted_runner
    permissions:
      source_repository: read
      release_package: none
      production: none
    steps:
      - checkout_source
      - build_test_and_scan
      - upload_candidate_artifact

  authorize_release:
    needs: [verify]
    runs_on: controlled_verification_runner
    permissions:
      source_repository: read
      release_evidence: read
    checks:
      - protected_source_ref
      - required_security_gates_passed
      - artifact_digest_and_provenance_valid

  publish:
    needs: [authorize_release]
    environment: release
    runs_on: isolated_publisher
    permissions:
      release_package: write
    credential: short_lived_publish_identity
    input: verified_artifact_digest

  deploy_production:
    needs: [publish]
    environment: production
    requires: independent_environment_approval
    runs_on: isolated_deployer
    permissions:
      production_target: deploy_only
    credential: short_lived_production_identity
    input: published_artifact_digest
```

Ví dụ thể hiện một số nguyên tắc: pull request chạy ở miền không tin cậy; quyền publish và deploy được cấp riêng; artifact chuyển giao theo digest; job xác nhận kiểm tra gate và provenance; production cần phê duyệt môi trường. Trong triển khai thực tế, cần xác minh nền tảng thực thi đúng các ranh giới này. Không giả định rằng một trường tự đặt như `trust_tier` hay `requires` có tác dụng bảo mật nếu bộ điều phối không thực sự áp dụng nó.

## 9. Những câu hỏi cần trả lời khi thay đổi pipeline

Trước khi merge một thay đổi, người tạo và reviewer nên trả lời được các câu hỏi sau:

**Về nguồn và trigger:** Sự kiện nào kích hoạt workflow? Nguồn có thể do ai kiểm soát? Có pull request từ fork hoặc dữ liệu webhook không? Điều kiện nhánh/tag có được xác minh ở phía bộ điều phối không?

**Về thực thi:** Job chạy lệnh nào, gọi script/action nào và chạy trên runner nào? Có dữ liệu không tin cậy được nội suy vào lệnh không? Runner có thể truy cập tài nguyên host hoặc mạng nào?

**Về quyền:** Danh tính nào thực thi job? Token có quyền gì? Secret nào được cấp? Có quyền nào được kế thừa hoặc mở rộng do thay đổi cấu hình không? Credential có ngắn hạn và giới hạn theo môi trường không?

**Về kiểm soát:** Security gate nào bắt buộc? Trạng thái lỗi hoặc thiếu báo cáo được xử lý thế nào? Ngoại lệ có người duyệt và thời hạn không? Có thể chứng minh job publish/deploy kiểm tra lại điều kiện không?

**Về đầu ra:** Artifact nào được tạo, định danh bằng digest nào và gắn với commit/run ID nào? Provenance hoặc chữ ký được xác minh ra sao? Hệ thống đích chấp nhận artifact theo policy nào?

**Về kiểm toán:** Có thể truy vết ai sửa cấu hình, ai review, policy version nào được áp dụng, runner nào thực thi và artifact nào được triển khai không?

Nếu một câu hỏi chưa có câu trả lời, thay đổi chưa có đủ căn cứ để cấp quyền hoặc mở luồng thực thi tương ứng.

## 10. Xử lý thay đổi cấu hình ngoài quy trình

Một số nền tảng cho phép quản trị viên sửa workflow settings, runner group, secret, environment hoặc branch protection trực tiếp qua giao diện. Những thay đổi này có thể làm pipeline hoạt động khác với nội dung trong repository. Cần quản lý chúng như thay đổi mã cấu hình:

1. Xác định hệ thống và danh tính có quyền sửa cấu hình.
2. Lưu cấu hình chuẩn hoặc biểu diễn được version control khi nền tảng hỗ trợ.
3. Yêu cầu review/phê duyệt cho thay đổi quyền, secret mapping, runner pool, environment và bypass.
4. Ghi audit event với người thực hiện, thời gian, giá trị trước/sau và lý do.
5. Đối chiếu định kỳ cấu hình thực tế với cấu hình chuẩn; cảnh báo drift.
6. Đưa cấu hình về trạng thái đã phê duyệt nếu phát hiện thay đổi trái phép, đồng thời đánh giá các job/artifact đã chịu ảnh hưởng.

Đặc biệt, quyền quản trị nền tảng CI có thể cho phép sửa cả policy bảo vệ repository và runner. Cần tách quyền quản trị, giới hạn tài khoản break-glass và theo dõi thao tác quản trị độc lập với log do pipeline tạo.

## 11. Checklist bảo vệ pipeline-as-code

- [ ] Tất cả workflow, script được gọi gián tiếp và cấu hình liên quan được quản lý phiên bản.
- [ ] Thay đổi pipeline có review từ owner phù hợp và approval gắn với commit hiện tại.
- [ ] Trigger và nguồn sự kiện được phân loại theo mức độ tin cậy.
- [ ] Quyền token, secret, identity và runner được cấp tối thiểu theo job.
- [ ] Điều kiện phụ thuộc không cho phép bỏ qua gate khi kết quả thiếu, lỗi hoặc bị hủy.
- [ ] Input không tin cậy được truyền an toàn và không được ghép trực tiếp vào lệnh thực thi.
- [ ] Action, plugin, reusable workflow, image và tool được ghim vào phiên bản/digest đã xác minh.
- [ ] Job không tin cậy được cách ly khỏi runner, cache và credential có quyền phát hành.
- [ ] Artifact được định danh bằng digest và liên kết với commit, workflow, run ID cùng provenance.
- [ ] Job publish/deploy xác minh lại gate, provenance, approval và môi trường trước khi hành động.
- [ ] Cấu hình ngoài repository như runner group, secret mapping và branch protection có audit và kiểm soát thay đổi.
- [ ] Có log đủ để truy vết từ thay đổi cấu hình đến job, danh tính, artifact và triển khai.

Xem pipeline file như mã thực thi giúp nhóm nhận ra rằng mỗi thay đổi cấu hình có thể thay đổi quyền và luồng công việc. Khi các tệp này được review, kiểm tra theo policy, chạy trong miền quyền phù hợp và liên kết với bằng chứng build/phát hành, pipeline mới duy trì được ranh giới tin cậy từ nguồn mã tới hệ thống đích.
