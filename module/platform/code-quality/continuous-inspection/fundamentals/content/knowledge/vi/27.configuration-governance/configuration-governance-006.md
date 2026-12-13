# Rà soát thay đổi cấu hình cùng người sở hữu chính sách

Cấu hình của hệ thống kiểm tra chất lượng mã quyết định code nào được phân tích, rule nào được áp dụng, ngưỡng nào làm quality gate đạt hoặc không đạt và ngoại lệ nào được chấp nhận. Vì vậy, thay đổi cấu hình có thể làm thay đổi tiêu chuẩn chất lượng của cả nhóm, dù không sửa một dòng source code nào. Một exclusion mới có thể khiến finding biến mất; một threshold rộng hơn có thể cho phép PR trước đây bị chặn được merge; một quality profile mới có thể tạo thêm hàng loạt cảnh báo.

Những thay đổi như vậy cần được rà soát cùng **người sở hữu chính sách (policy owner)**, tức người hoặc nhóm chịu trách nhiệm về mục tiêu, rủi ro và quy tắc chất lượng liên quan. Người thực hiện thay đổi hiểu kỹ thuật triển khai; policy owner xác nhận thay đổi có phù hợp với tiêu chuẩn, phạm vi và mức rủi ro mà tổ chức chấp nhận hay không. Reviewer mã vẫn xem xét tính đúng đắn của diff, còn policy owner đánh giá tác động của chính sách.

Trong module **Continuous Inspection Fundamentals**, các cấu hình quan trọng gồm rule, quality profile, quality gate, coverage/duplication/complexity thresholds, new-code definition, exclusions, scanner settings và CI workflow. Quản trị tốt cần làm rõ ai được đề xuất, ai được phê duyệt, bằng chứng nào phải có, cách thử nghiệm, cách triển khai và cách quay lui khi thay đổi gây tác động ngoài dự kiến.

## 1. Cấu hình cũng là một phần của chính sách chất lượng

Một cấu hình không chỉ là giá trị kỹ thuật trong YAML, properties hoặc giao diện quản trị. Nó thể hiện quyết định về mức chất lượng tối thiểu, rủi ro chấp nhận được và phạm vi kiểm soát.

Ví dụ:

- Quality profile xác định rule nào được bật, mức độ và tham số nào có hiệu lực.
- Quality gate đặt điều kiện như coverage tối thiểu trên mã mới hoặc số issue mới được phép.
- Exclusions xác định file, package hoặc generated code nào không nằm trong một phép đo.
- New-code definition xác định phần thay đổi nào được xem là mã mới.
- Scanner configuration xác định source roots, binary paths, report paths và project mapping.
- CI workflow xác định lúc nào kiểm tra chạy, kết quả nào bắt buộc trước merge và job nào có quyền cập nhật trạng thái.

Thay đổi một trong các mục này có thể làm thay đổi kết quả phân tích mà không cần thay đổi source. Do đó, cấu hình cần có owner, lịch sử, lý do và quy trình review tương xứng với tác động.

### 1.1. Phân biệt cấu hình vận hành và quyết định chính sách

Không phải mọi thay đổi cấu hình đều có mức rủi ro như nhau.

| Loại thay đổi | Ví dụ | Nội dung cần review |
|---|---|---|
| Vận hành ít rủi ro | Sửa URL report do đường dẫn build đổi nhưng scope không đổi | Xác minh path, artifact và pipeline |
| Cấu hình phân tích | Thêm source root hoặc binary path | Xác nhận module/scope được phân tích đúng |
| Rule/profile | Bật/tắt rule, đổi severity hoặc parameter | Xác nhận tiêu chuẩn và tác động lên findings |
| Quality gate | Đổi threshold coverage hoặc số issue cho phép | Đánh giá mức chất lượng tối thiểu và ảnh hưởng merge |
| Exclusion/suppression | Loại package hoặc finding khỏi analysis | Xác nhận lý do, phạm vi và nguy cơ che vấn đề |
| Baseline/new-code | Đổi reference branch hoặc thời điểm bắt đầu mã mới | Đánh giá tác động đến measures và tính so sánh |
| CI permission/workflow | Cấp token ghi hoặc thay đổi trigger | Đánh giá bảo mật, quyền và trust boundary |

Thay đổi càng ảnh hưởng đến tiêu chuẩn, phạm vi hoặc quyền hạn thì càng cần policy owner và phê duyệt rõ ràng.

### 1.2. Kết quả xanh hơn không tự động có nghĩa chất lượng tốt hơn

Nếu gate chuyển từ fail sang pass sau khi tăng threshold theo hướng dễ hơn hoặc loại bỏ một thư mục, có thể chỉ là tiêu chuẩn đã thay đổi. Khi báo cáo cải thiện, cần phân biệt:

- Source được sửa và vấn đề thực sự được giải quyết.
- Rule/profile được thay đổi.
- Gate threshold được nới hoặc siết.
- Source scope hoặc exclusion thay đổi.
- Baseline/new-code definition thay đổi.
- Dữ liệu report/pipeline được sửa để phản ánh đúng đầu vào.

Không so sánh hai kết quả như thể cùng tiêu chuẩn nếu cấu hình giữa chúng đã khác.

## 2. Xác định người sở hữu chính sách

Policy owner là vai trò chịu trách nhiệm cho quyết định về tiêu chuẩn và ngoại lệ. Vai trò này có thể là cá nhân hoặc nhóm, tùy quy mô tổ chức và loại cấu hình.

Ví dụ về ownership:

| Phạm vi | Policy owner có thể là | Trách nhiệm |
|---|---|---|
| Coding rules và quality profile | Code quality lead hoặc nhóm engineering standards | Xác định rule, severity và cách áp dụng |
| Security rules/exceptions | Security champion hoặc AppSec | Đánh giá rủi ro bảo mật và ngoại lệ |
| Quality gate | Engineering leadership hoặc quality owner | Xác định điều kiện tối thiểu trước merge/release |
| Coverage policy | Test lead hoặc engineering owner | Xác định phạm vi và mục tiêu test phù hợp |
| Project/module scope | Maintainer hoặc domain owner | Xác nhận source roots, generated code và module ownership |
| CI permissions/secrets | Platform/DevOps security owner | Quản lý token, runner, trigger và quyền workflow |
| Baseline/new-code definition | Repository/project owner cùng quality owner | Giữ định nghĩa mã mới nhất quán và có thể giải thích |

### 2.1. Người đề xuất không mặc nhiên là người phê duyệt

Developer hoặc maintainer có thể phát hiện cấu hình cần đổi và tạo PR. Tuy nhiên, người đề xuất không nên tự phê duyệt thay đổi chính sách có tác động rộng nếu quy trình yêu cầu owner độc lập.

Với thay đổi nhỏ, policy owner có thể là reviewer chính. Với thay đổi ảnh hưởng nhiều project hoặc bảo mật, cần thêm reviewer chuyên môn hoặc người chịu trách nhiệm ở cấp tổ chức.

### 2.2. Xác định owner trước khi thay đổi

Mỗi nhóm nên có nơi tra cứu ownership: CODEOWNERS, repository settings, tài liệu vận hành hoặc danh sách owner trong hệ thống quản trị. Nếu chưa rõ owner, cần xác định trách nhiệm trước khi merge thay đổi chính sách có tác động lớn. Không nên chọn ngẫu nhiên người đang trực CI chỉ vì họ có quyền chỉnh cấu hình.

### 2.3. Phân biệt policy owner và platform owner

Platform owner duy trì công cụ, pipeline, quyền truy cập và tính sẵn sàng. Policy owner quyết định tiêu chuẩn chất lượng và ngoại lệ. Một người có thể đảm nhiệm cả hai vai trò trong nhóm nhỏ, nhưng hai câu hỏi vẫn khác nhau:

- Cấu hình có được triển khai đúng về kỹ thuật không?
- Quyết định cấu hình có đúng với chính sách và mức rủi ro được chấp nhận không?

## 3. Phân loại thay đổi và chọn mức review phù hợp

Quy trình review cần đủ nghiêm cho thay đổi rủi ro cao nhưng không làm mọi thay đổi nhỏ trở thành thủ tục nặng nề.

### 3.1. Ma trận mức tác động

| Mức | Ví dụ | Review tối thiểu |
|---|---|---|
| Thấp | Sửa comment, format hoặc path không đổi scope | Maintainer kiểm tra kỹ thuật |
| Trung bình | Thêm source root, cập nhật report path hoặc điều chỉnh tham số rule cục bộ | Maintainer và owner module/quality liên quan |
| Cao | Tắt rule quan trọng, thay đổi gate threshold, mở rộng exclusion hoặc đổi baseline | Policy owner phê duyệt; có bằng chứng tác động và kế hoạch rollout |
| Rất cao | Thay đổi quyền CI, secret exposure, security policy hoặc gate dùng chung nhiều project | Owner chuyên môn và security/platform owner; thử nghiệm và audit rõ ràng |

Đây là mô hình tham khảo. Tổ chức cần điều chỉnh theo hệ thống, regulatory obligations và hậu quả của từng thay đổi.

### 3.2. Đánh giá phạm vi ảnh hưởng

Một thay đổi có thể áp dụng cho:

- Một rule trong một module.
- Một quality profile của một project.
- Nhiều project dùng chung profile.
- Quality gate mặc định của tổ chức.
- Tất cả PR trong một repository.
- Pipeline dùng chung cho nhiều nhóm.

Phạm vi càng rộng thì số consumer bị ảnh hưởng càng lớn. Một thay đổi nhỏ ở cấu hình global có thể có tác động lớn hơn một thay đổi nhiều dòng trong project riêng.

### 3.3. Đánh giá khả năng đảo ngược

Thay đổi có thể rollback nhanh thường ít rủi ro hơn, nhưng rollback không luôn khôi phục được tác động đã xảy ra. Ví dụ, một workflow đã publish package hoặc một gate đã cho phép merge code không đạt thì việc revert cấu hình không tự đảo ngược các hành động đó. Cần xem cả hậu quả trước và sau rollback.

## 4. Quy trình review thay đổi cấu hình

Một thay đổi cấu hình nên đi qua các bước có thể truy vết:

```mermaid
flowchart TD
    A[Đề xuất thay đổi] --> B[Mô tả vấn đề và mục tiêu]
    B --> C[Xác định phạm vi và mức rủi ro]
    C --> D[Chọn policy owner/reviewer]
    D --> E[Đánh giá tác động và bằng chứng]
    E --> F[Thử nghiệm trên project đại diện]
    F --> G{Kết quả phù hợp?}
    G -->|Không| H[Điều chỉnh hoặc từ chối]
    H --> E
    G -->|Có| I[Policy owner phê duyệt]
    I --> J[Merge và rollout có kiểm soát]
    J --> K[Theo dõi metrics, findings và gate]
    K --> L{Có tác động ngoài dự kiến?}
    L -->|Có| M[Rollback/mitigate và điều tra]
    L -->|Không| N[Cập nhật tài liệu và đóng thay đổi]
```

### 4.1. Mô tả vấn đề và mục tiêu

PR cấu hình nên giải thích:

- Điều gì đang không đáp ứng nhu cầu?
- Bằng chứng nào cho thấy cần thay đổi?
- Mục tiêu muốn đạt là gì?
- Những project/module/team nào bị ảnh hưởng?
- Có tiêu chuẩn hoặc cam kết nào không được hạ thấp?

Ví dụ, “coverage gate thường fail” không đủ. Cần biết fail do test thiếu, report bị thiếu, baseline sai hay threshold không phù hợp với đặc điểm project.

### 4.2. Xác định owner và reviewer

Gán reviewer theo loại chính sách. Nếu thay đổi quality gate, mời quality owner; nếu thay đổi security rule hoặc exception, mời security owner; nếu thay đổi runner/token, mời platform/security owner. CODEOWNERS hoặc required review có thể giúp tự động yêu cầu đúng người.

### 4.3. Đánh giá tác động trước khi sửa

Ước lượng:

- Số project/repository bị ảnh hưởng.
- Số finding có thể tăng hoặc giảm.
- PR nào có thể chuyển từ pass sang fail hoặc ngược lại.
- Coverage/duplication denominator có thay đổi không.
- Có thay đổi baseline hoặc phạm vi new code không.
- Có tác động đến thời gian pipeline, server load hoặc quyền CI không.
- Có yêu cầu migration hoặc thông báo đến nhóm sử dụng không.

### 4.4. Thử nghiệm và phê duyệt

Thử thay đổi trên project đại diện hoặc môi trường staging. Lưu kết quả trước/sau và kiểm tra các trường hợp biên. Policy owner xem bằng chứng rồi quyết định approve, yêu cầu điều chỉnh hoặc từ chối.

### 4.5. Rollout và theo dõi

Triển khai theo phạm vi nhỏ trước nếu có thể. Theo dõi findings, gate status, failure rate và phản hồi của nhóm. Ghi lại thời điểm rollout, version cấu hình và phương án rollback.

## 5. Nội dung cần có trong một PR thay đổi cấu hình

PR cấu hình nên giúp reviewer hiểu quyết định chính sách mà diff đang thực hiện. Có thể dùng mẫu sau:

```markdown
## Mục tiêu
Mô tả vấn đề hiện tại và kết quả mong muốn.

## Phạm vi
- Project/repository/module bị ảnh hưởng:
- Rule/profile/gate/exclusion/CI setting thay đổi:
- Phạm vi áp dụng: local / project / organization:

## Lý do và bằng chứng
- Finding/metric/log/incident liên quan:
- Giá trị trước thay đổi:
- Dự kiến sau thay đổi:

## Tác động
- PR/build nào có thể bị ảnh hưởng:
- Rủi ro chất lượng/bảo mật:
- Ảnh hưởng đến baseline hoặc metric:

## Thử nghiệm
- Project hoặc branch thử nghiệm:
- Kết quả trước/sau:
- Các trường hợp đã kiểm tra:

## Phê duyệt
- Policy owner:
- Reviewer chuyên môn:

## Rollout và rollback
- Cách triển khai:
- Cách khôi phục:
- Chỉ số theo dõi sau triển khai:
```

Không phải PR nào cũng cần đủ mọi mục ở mức chi tiết. Với thay đổi nhỏ, mô tả ngắn vẫn phải nêu mục tiêu, phạm vi và reviewer cần thiết. Với thay đổi policy rộng, không nên bỏ phần bằng chứng và rollback.

## 6. Rà soát thay đổi quality profile và rule

Quality profile tập hợp rule và tham số áp dụng cho một ngôn ngữ/project. Thay đổi profile có thể tạo hoặc loại bỏ hàng loạt finding.

### 6.1. Khi bật rule mới

Policy owner cần xem:

- Rule giải quyết rủi ro hoặc vấn đề nào?
- Rule có phù hợp ngôn ngữ, framework và phiên bản analyzer không?
- Severity mặc định có phù hợp không?
- Rule có false positive thường gặp không?
- Có cần cấu hình parameter hoặc exclusion hẹp không?
- Có nên bật thử ở một project trước khi áp dụng rộng không?

Nên chạy phân tích trên một số repository đại diện và xem số finding mới, phân bố severity, độ chính xác và effort xử lý. Nếu rule tạo quá nhiều cảnh báo không có giá trị, cần điều chỉnh trước khi rollout toàn tổ chức.

### 6.2. Khi tắt rule hoặc hạ severity

Đây là thay đổi cần giải thích rõ vì nó có thể làm giảm mức phát hiện. Reviewer cần biết:

- Rule không còn phù hợp hay đang tạo false positive?
- Có rule khác thay thế không?
- Rủi ro nào sẽ không còn được kiểm tra?
- Việc tắt áp dụng cho toàn project hay một phạm vi nhỏ?
- Có thời điểm review lại không?

Không tắt rule chỉ để làm gate pass hoặc giảm số lượng finding trong dashboard.

### 6.3. Khi thay đổi parameter

Parameter có thể thay đổi ngưỡng, pattern hoặc phạm vi phát hiện. PR cần nêu giá trị cũ/mới và một vài ví dụ code để chứng minh tác động. Với rule có nhiều mức cấu hình, cần xác minh cách inheritance/override hoạt động để không vô tình thay đổi project khác.

### 6.4. Khi nâng cấp analyzer/plugin

Phiên bản analyzer mới có thể thay đổi rule implementation, issue classification hoặc measures. Trước khi nâng cấp diện rộng, thử trên project đại diện, so sánh findings và ghi lại thay đổi hành vi. Không mặc định số issue tăng nghĩa là code vừa xấu đi; có thể rule engine đã phát hiện thêm mẫu trước đây chưa nhận diện.

## 7. Rà soát thay đổi quality gate và threshold

Quality gate là chính sách về điều kiện tối thiểu. Đổi threshold có thể thay đổi quyết định merge/release của nhiều PR.

### 7.1. Khi siết gate

Siết gate có thể nâng tiêu chuẩn nhưng cũng có thể tạo backlog lớn hoặc làm chậm delivery nếu áp dụng đột ngột. Cần:

- Xem baseline hiện tại và phân bố metric.
- Ước lượng số project/PR sẽ fail.
- Xác định thời gian chuẩn bị và hướng dẫn nhóm.
- Thử nghiệm ở project đại diện.
- Có lộ trình rollout và thời điểm hiệu lực.

### 7.2. Khi nới gate

Nới gate cần giải thích lý do, rủi ro được chấp nhận và thời hạn nếu là giải pháp tạm thời. Ví dụ, nếu coverage report sai do pipeline vừa thay đổi, nên sửa pipeline thay vì hạ coverage threshold. Nếu metric chưa phù hợp với loại project, cần bằng chứng và owner xác nhận tiêu chuẩn thay thế.

### 7.3. Phân biệt new-code gate và overall-code gate

Gate trên mã mới thường giúp ngăn nợ tăng thêm trong khi nhóm xử lý legacy debt dần. Gate trên toàn codebase có thể cần cho tiêu chuẩn release hoặc policy riêng. Khi thay đổi, phải nói rõ phạm vi nào bị ảnh hưởng; không đổi new-code definition hoặc reference branch để làm kết quả có vẻ tốt hơn.

### 7.4. Threshold phải có ý nghĩa đo lường

Coverage 80% không tự động phù hợp cho mọi project. Cần hiểu cách công cụ tính line/branch coverage, denominator, exclusions và test scope. Threshold nên phản ánh mức bảo vệ cần thiết và có thể được duy trì, không phải một con số chọn theo cảm tính.

## 8. Rà soát exclusions, suppressions và ngoại lệ

Exclusion và suppression có thể cần thiết cho generated code, vendor code hoặc false positive đã được xác minh. Tuy nhiên, chúng làm thay đổi phạm vi đo và có thể che giấu vấn đề.

Trước khi chấp thuận, policy owner cần xem:

- Lý do loại trừ có hợp lệ không?
- Phạm vi nhỏ nhất có thể áp dụng là gì?
- File/module bị loại có chứa logic nghiệp vụ hoặc bảo mật không?
- Coverage/duplication/issue counts sẽ thay đổi thế nào?
- Có owner, bằng chứng và thời điểm review lại không?
- Có phương án sửa rule hoặc code tốt hơn suppression không?

### 8.1. Exclusion rộng là dấu hiệu cần điều tra

Một pattern loại trừ toàn bộ `src/main` hoặc một package nghiệp vụ lớn có thể làm mất phần lớn tín hiệu kiểm tra. Reviewer cần yêu cầu giải thích và đánh giá tác động định lượng. Nếu chỉ một file generated, nên giới hạn pattern vào đúng generated path.

### 8.2. Quản lý ngoại lệ có thời hạn

Với accepted risk hoặc suppression tạm thời, ghi owner, lý do, phạm vi, ngày phê duyệt và ngày review lại. Khi hết hạn, cần xác minh lại hoặc loại bỏ ngoại lệ. Không để suppression tồn tại vô thời hạn mà không ai chịu trách nhiệm.

### 8.3. Không coi suppression là debt đã trả

Finding bị ẩn không đồng nghĩa vấn đề được sửa. Báo cáo tiến triển cần phân biệt fixed, false positive, accepted risk, excluded và open.

## 9. Rà soát baseline và định nghĩa mã mới

New-code definition xác định vùng mã được đánh giá như thay đổi mới. Các cấu hình như reference branch, merge base, project version hoặc ngày bắt đầu có thể ảnh hưởng đến measures và gate.

Thay đổi baseline cần có lý do rõ:

- Nhánh tham chiếu đã đổi theo chiến lược phát triển.
- Repository được hợp nhất hoặc tách.
- Project chuyển sang quy trình branch mới.
- Cần thiết lập baseline ban đầu sau migration.

Policy owner cần đánh giá:

- Phần mã nào được đưa vào hoặc loại khỏi new-code scope?
- Các PR đang mở có bị thay đổi kết quả không?
- Có làm biến mất issue cũ khỏi phạm vi theo dõi không?
- Dashboard trước/sau có còn so sánh được không?
- Có cần lưu snapshot hoặc thông báo thay đổi baseline không?

Không đổi baseline chỉ để loại bỏ finding hoặc làm coverage trên mã mới tăng mà không có thay đổi source tương ứng.

## 10. Rà soát scanner và CI configuration

Scanner properties và CI workflow quyết định dữ liệu nào được gửi lên hệ thống phân tích và khi nào kết quả được công bố.

### 10.1. Source, binary và report paths

Khi thay đổi source roots, class directories hoặc coverage report path, kiểm tra:

- Scanner có phân tích đúng module không?
- Bytecode có được tạo từ cùng source revision không?
- Report có thuộc đúng build/run không?
- Generated/test/vendor code có bị đưa nhầm vào scope không?
- Multi-module mapping có còn đúng không?

Một path sai có thể làm scanner bỏ qua report hoặc phân tích thiếu code mà không gây lỗi rõ ràng.

### 10.2. CI triggers và required checks

Thay đổi trigger có thể làm một số PR không chạy scanner hoặc gate. Review cần xác nhận mọi nhánh/event bắt buộc vẫn được kiểm tra, trạng thái pending/failed không bị coi là pass và kết quả gắn với đúng commit SHA.

### 10.3. Permissions và secrets

Thay đổi token permission, protected variables, runner tags hoặc environment secrets cần được review bởi platform/security owner. Job chạy mã từ fork hoặc nhánh chưa tin cậy không nên nhận secret có quyền cao. Không dùng một thay đổi quality policy để vô tình cấp thêm quyền CI.

### 10.4. Task dependency và thứ tự thực thi

Với Gradle, nếu scanner cần report, consumer phải phụ thuộc producer bằng `dependsOn` hoặc cơ chế input/task dependency được plugin hỗ trợ. `mustRunAfter` chỉ sắp xếp task nếu cả hai đã có trong graph. Review thay đổi task graph cần xác minh report được tạo trước scanner và thuộc đúng build.

## 11. Thử nghiệm thay đổi cấu hình trước khi rollout

Thay đổi chính sách có phạm vi rộng nên được thử nghiệm với dữ liệu đại diện trước khi áp dụng toàn bộ.

### 11.1. Chọn project thử nghiệm

Chọn một nhóm project đại diện cho:

- Ngôn ngữ/framework và phiên bản analyzer khác nhau.
- Kích thước codebase và cấu trúc module khác nhau.
- Mức độ legacy khác nhau.
- Loại pipeline/branch strategy khác nhau.
- Các trường hợp generated code hoặc exclusions đặc biệt.

Không chỉ chọn project sạch nhất vì kết quả có thể không đại diện cho hệ thống thực tế.

### 11.2. So sánh trước và sau

Ghi nhận:

| Dữ liệu | Trước thay đổi | Sau thay đổi |
|---|---|---|
| Số finding theo severity | Baseline hiện tại | Kết quả mới |
| Coverage/duplication/complexity | Measures hiện tại | Measures mới |
| Số PR gate fail | Tỷ lệ trước | Tỷ lệ sau |
| False positive | Finding đã xác minh | Finding mới phát sinh |
| Pipeline duration | p50/p95 trước | p50/p95 sau |
| Phạm vi source | Source/exclusion hiện tại | Source/exclusion mới |
| Nhóm bị ảnh hưởng | Repository/team hiện tại | Repository/team sau rollout |

So sánh cần cùng source revision hoặc cùng tập commit và ghi rõ khác biệt analyzer/baseline. Nếu nhiều yếu tố thay đổi cùng lúc, sẽ khó xác định nguyên nhân kết quả khác nhau.

### 11.3. Kiểm tra trường hợp biên

Thử với project không có test, project nhiều module, generated code, repository dùng merge request pipeline, PR từ fork và project có profile tùy chỉnh. Mục tiêu là tìm ra tác động ngoài dự kiến trước khi áp dụng rộng.

### 11.4. Đặt tiêu chí chấp nhận

Trước thử nghiệm, policy owner và platform owner nên thống nhất điều gì được xem là thành công, ví dụ:

- Rule mới phát hiện đúng nhóm vấn đề mục tiêu.
- False positive ở mức có thể xử lý.
- Không bỏ sót project/module bắt buộc.
- Gate không thay đổi ngoài phạm vi dự kiến.
- Thời gian pipeline vẫn trong giới hạn vận hành.
- Không mở rộng quyền hoặc làm lộ secret.

## 12. Versioning và lưu lịch sử cấu hình

Để có thể giải thích kết quả theo thời gian, cần lưu phiên bản cấu hình hoặc ít nhất lịch sử thay đổi.

Nên quản lý trong version control khi phù hợp:

- Scanner properties và build configuration.
- CI workflow/pipeline YAML.
- Rule profile export hoặc cấu hình rule nếu công cụ hỗ trợ.
- Quality gate definitions nếu có thể quản lý dưới dạng code/API.
- Exclusion patterns và exception records.
- Tài liệu mô tả baseline và chính sách.

Với cấu hình nằm trên server, cần lưu export/snapshot hoặc audit record theo khả năng sản phẩm. Ghi nhận ai thay đổi, thời điểm, giá trị trước/sau và lý do.

### 12.1. Thay đổi cấu hình như một phiên bản có thể truy vết

Một record thay đổi có thể gồm:

| Trường | Ví dụ nội dung |
|---|---|
| Change ID | CONFIG-184 |
| Policy | Quality gate cho Java services |
| Version | v3 → v4 |
| Requested by | Team maintainer |
| Approved by | Quality policy owner |
| Reason | Bổ sung điều kiện coverage cho mã mới |
| Scope | 4 repository Java |
| Effective date | Ngày rollout đã thống nhất |
| Evidence | Kết quả thử nghiệm và so sánh trước/sau |
| Rollback | Khôi phục gate version v3 |

Ví dụ này chỉ minh họa metadata quản trị; ID và version thực tế phụ thuộc quy trình của tổ chức.

### 12.2. Tránh chỉnh sửa thủ công không có lịch sử

Nếu một người thay đổi profile trực tiếp trên giao diện server mà không tạo ticket hoặc lưu snapshot, nhóm có thể không biết tại sao kết quả scanner thay đổi. Với policy quan trọng, nên dùng workflow có review và audit; hạn chế quyền chỉnh trực tiếp ở production.

## 13. Rollout, truyền thông và rollback

Một thay đổi được approve chưa có nghĩa mọi project nên nhận ngay cùng lúc.

### 13.1. Rollout theo giai đoạn

Có thể triển khai theo thứ tự:

1. Thử trên sandbox hoặc project đại diện.
2. Áp dụng cho một nhóm pilot.
3. Theo dõi findings, gate fail, false positive và pipeline duration.
4. Điều chỉnh nếu cần và xin policy owner phê duyệt lại.
5. Mở rộng theo nhóm repository.
6. Xác nhận toàn bộ consumer đã nhận phiên bản mới.

### 13.2. Truyền thông thay đổi

Thông báo nên nêu:

- Điều gì thay đổi và vì sao.
- Ai bị ảnh hưởng và từ thời điểm nào.
- Finding/gate nào có thể thay đổi.
- Developer cần làm gì khi PR fail.
- Nơi xem tài liệu và người liên hệ.
- Cách báo false positive hoặc yêu cầu ngoại lệ.

Thông báo trước giúp nhóm có thời gian xử lý backlog và tránh bất ngờ khi gate bắt đầu chặn merge.

### 13.3. Kế hoạch rollback

Trước rollout, xác định:

- Phiên bản cấu hình trước đó.
- Ai có quyền rollback.
- Cách khôi phục cấu hình và xác minh.
- Điều kiện kích hoạt rollback.
- Các hành động đã xảy ra trong thời gian cấu hình mới có hiệu lực.

Rollback cấu hình không tự đảo ngược package đã publish, PR đã merge hoặc deployment đã thực hiện. Nếu thay đổi policy đã cho phép một hành động rủi ro, cần xử lý hậu quả riêng.

## 14. Ví dụ: thay đổi quality gate coverage

Một nhóm muốn tăng coverage threshold trên mã mới từ 70% lên 80% cho các Java services.

Quy trình review:

1. Maintainer đề xuất thay đổi và cung cấp số liệu coverage của các repository hiện tại.
2. Quality owner xác định mục tiêu là cải thiện test trên mã mới, không áp dụng cho toàn bộ legacy code.
3. Nhóm phân tích số PR có thể fail và các project chưa có report ổn định.
4. Platform owner xác minh scanner nhận đúng JaCoCo XML và report gắn với đúng commit.
5. Thử threshold mới trên một số repository đại diện.
6. Review false positive, coverage denominator, test scope và thời gian pipeline.
7. Policy owner phê duyệt lộ trình rollout, ví dụ thông báo trước và ngày hiệu lực.
8. Theo dõi tỷ lệ gate fail và chất lượng test sau khi áp dụng.
9. Nếu report lỗi khiến nhiều PR fail sai, khắc phục pipeline hoặc rollback theo kế hoạch.

Điểm quan trọng là nhóm chứng minh ngưỡng mới đo đúng dữ liệu và phản ánh mục tiêu chính sách. Không nên tăng threshold trên toàn dự án nếu mục tiêu chỉ là cải thiện mã mới.

## 15. Ví dụ: đề nghị exclusion cho generated code

Scanner tạo nhiều finding trong thư mục code được sinh từ schema. Developer đề nghị loại `src/generated/**` khỏi một số rule.

Policy owner và module owner cần kiểm tra:

- Thư mục có thực sự chỉ chứa generated code không?
- Có file source viết tay nằm chung không?
- Generated code có được kiểm tra ở nguồn schema/generator không?
- Exclusion có ảnh hưởng đến coverage hoặc các rule bảo mật khác không?
- Có thể giới hạn vào đúng generator output path và đúng rule không?
- Có thể kiểm tra schema/generator bằng một cơ chế khác không?

Nếu chấp thuận, tạo exclusion hẹp và ghi lý do, owner, phạm vi cùng cách kiểm tra thay thế. Không loại toàn bộ module chỉ vì một số file generated tạo cảnh báo.

## 16. Ví dụ: thay đổi CI workflow và quyền token

Một PR muốn thêm bước tự động comment kết quả scanner lên PR. Để thực hiện, tác giả đề nghị cấp quyền ghi pull request cho toàn bộ workflow.

Platform/security owner cần xem:

- Job nào thực sự cần quyền comment?
- Có thể tách job publish metadata khỏi job chạy mã PR không?
- Job chạy fork PR có nhận token ghi không?
- Workflow có checkout hoặc thực thi script từ PR trong context có quyền cao không?
- Token có thể giới hạn đúng permission và thời gian không?
- Required checks có còn gắn với đúng commit SHA không?

Thiết kế phù hợp có thể giữ validation job ở quyền read-only, rồi dùng job metadata riêng với quyền tối thiểu và chỉ xử lý dữ liệu đã xác minh. Reviewer cần đánh giá cả quyền và luồng dữ liệu, không chỉ việc comment có hoạt động hay không.

## 17. Những sai lầm thường gặp khi review cấu hình

| Sai lầm | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Chỉ review diff YAML, không hỏi mục tiêu | Không hiểu chính sách bị thay đổi | Yêu cầu lý do, phạm vi và bằng chứng |
| Người đề xuất tự phê duyệt policy rộng | Thiếu kiểm soát độc lập | Yêu cầu policy owner theo loại thay đổi |
| Nới gate để xử lý report lỗi | Che vấn đề pipeline và hạ tiêu chuẩn | Sửa nguồn dữ liệu/report trước |
| Exclude cả package để xóa finding | Có thể che logic quan trọng | Giới hạn exclusion và đánh giá tác động |
| Tắt rule vì nhiều false positive | Mất khả năng phát hiện vấn đề thật | Kiểm tra rule, parameter và analyzer version |
| Đổi baseline mà không ghi nhận | Mất khả năng so sánh và che nợ cũ | Ghi lý do, snapshot và tác động new-code scope |
| Rollout toàn tổ chức ngay lập tức | Backlog fail và gián đoạn PR | Pilot, theo dõi và rollout theo giai đoạn |
| Không lưu version cấu hình | Khó điều tra kết quả khác nhau | Version control/export và audit log |
| Không có rollback plan | Khó khôi phục khi policy gây lỗi | Chuẩn bị version trước và tiêu chí rollback |
| Chỉ kiểm tra kết quả xanh/đỏ | Bỏ qua false positive, scope và metric denominator | So sánh trước/sau và kiểm tra dữ liệu |
| Bỏ qua quyền CI khi review workflow | Có thể làm lộ secret hoặc mở quyền ghi | Mời platform/security owner |

## 18. Checklist rà soát thay đổi cấu hình cùng policy owner

- [ ] PR mô tả vấn đề, mục tiêu và lý do thay đổi.
- [ ] Đã xác định loại cấu hình: rule, profile, gate, baseline, exclusion, scanner hay CI.
- [ ] Đã xác định phạm vi project/repository/team bị ảnh hưởng.
- [ ] Policy owner đúng chuyên môn đã được gán reviewer.
- [ ] Platform/security owner được mời nếu thay đổi liên quan CI, token, runner hoặc secret.
- [ ] Có số liệu hoặc ví dụ trước/sau để đánh giá tác động.
- [ ] Đã xem ảnh hưởng tới findings, severity, coverage, duplication và complexity.
- [ ] Đã kiểm tra new-code definition, baseline và source scope.
- [ ] Exclusion/suppression có lý do, phạm vi nhỏ và owner.
- [ ] Thay đổi được thử trên project đại diện.
- [ ] Kết quả thử nghiệm và false positive được ghi nhận.
- [ ] Policy owner phê duyệt trước khi rollout.
- [ ] Cấu hình có version hoặc audit record.
- [ ] Có ngày hiệu lực và thông báo cho nhóm bị ảnh hưởng.
- [ ] Có kế hoạch theo dõi và rollback.
- [ ] Kết quả sau rollout được so sánh theo cùng định nghĩa và revision phù hợp.
- [ ] Tài liệu/ownership được cập nhật sau thay đổi.

## 19. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Configuration governance | Quản trị cách đề xuất, review, phê duyệt và theo dõi thay đổi cấu hình |
| Policy owner | Người/nhóm chịu trách nhiệm về mục tiêu và rủi ro của chính sách |
| Platform owner | Người/nhóm vận hành công cụ, CI, quyền và hạ tầng |
| Quality profile | Tập rule và tham số áp dụng cho project/ngôn ngữ |
| Quality gate | Tập điều kiện quyết định kết quả chất lượng |
| Threshold | Ngưỡng dùng để đánh giá một measure |
| Exclusion | Quy tắc loại một phần source khỏi phạm vi phân tích/đo lường |
| Suppression | Cơ chế bỏ qua hoặc đánh dấu finding theo quy định công cụ |
| Baseline | Mốc tham chiếu để xác định mã mới hoặc so sánh kết quả |
| Change impact | Phạm vi và hậu quả của một thay đổi cấu hình |
| Rollout | Triển khai thay đổi tới các project/nhóm sử dụng |
| Rollback | Khôi phục cấu hình hoặc phiên bản trước |
| Audit trail | Lịch sử ai thay đổi gì, khi nào, vì sao và ai phê duyệt |
| CODEOWNERS | Cơ chế khai báo người/nhóm chịu trách nhiệm review đường dẫn trong repository |

Rà soát thay đổi cấu hình cùng policy owner giúp bảo đảm tiêu chuẩn chất lượng được thay đổi có chủ đích và có trách nhiệm. Người thực hiện cần trình bày vấn đề, phạm vi, bằng chứng và cách thử nghiệm; policy owner đánh giá mức rủi ro, ngưỡng và ngoại lệ; platform owner xác minh triển khai, quyền và dữ liệu. Lưu version, rollout theo giai đoạn, theo dõi kết quả và chuẩn bị rollback để nhóm có thể giải thích vì sao gate hoặc findings thay đổi. Khi cấu hình được quản trị như một phần của chính sách, continuous inspection duy trì được tính nhất quán giữa các project và các lần phát hành.
