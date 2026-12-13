# Kiểm soát ai được thay quy tắc, ngưỡng và kết luận ngoại lệ

Continuous Inspection chỉ bảo vệ chất lượng mã khi các quy tắc và kết quả đánh giá được quản lý đáng tin cậy. Nếu bất kỳ người viết mã nào cũng có thể tự tắt rule, hạ threshold, thêm exclusion hoặc tự phê duyệt ngoại lệ trong cùng pull request, Quality Gate có thể vẫn hiển thị trạng thái Passed trong khi cơ chế kiểm soát đã bị vô hiệu hóa.

Vì vậy, cần quản trị cả **mã nguồn được kiểm tra** lẫn **chính sách dùng để kiểm tra mã**. Chính sách này gồm Quality Profile, rule, tham số rule, Quality Gate, threshold, baseline, exclusion, cách diễn giải finding và quyền kết luận ngoại lệ. Mọi thay đổi có ảnh hưởng tới mức bảo vệ phải có người chịu trách nhiệm, quy trình phê duyệt độc lập, lịch sử có thể truy nguyên và cơ chế phát hiện việc thay đổi trái phép.

Bài học tập trung vào cách phân quyền và bảo vệ pipeline để xác định rõ ai được đề xuất, ai được review, ai được phê duyệt và ai được phát hành thay đổi đối với quy tắc, ngưỡng và ngoại lệ.

## 1. Vì sao cần kiểm soát quyền thay đổi chính sách?

Một pipeline có thể được cấu hình rất chặt nhưng vẫn dễ bị vượt qua nếu quyền thay đổi chính sách quá rộng. Các thao tác sau đều có thể làm thay đổi kết quả đánh giá:

- Tắt một rule hoặc hạ severity của rule.
- Tăng ngưỡng cho phép, chẳng hạn giảm yêu cầu coverage hoặc tăng mức duplication tối đa.
- Loại trừ file, thư mục, module hoặc ngôn ngữ khỏi phạm vi phân tích.
- Thay New Code Definition hoặc reference branch.
- Sửa Quality Gate để bỏ một điều kiện.
- Đánh dấu finding là False Positive hoặc Won't Fix.
- Thêm suppression hoặc annotation để scanner bỏ qua đoạn mã.
- Sửa pipeline để bỏ qua bước scan hoặc không chờ kết quả gate.
- Thay token, integration hoặc check publisher khiến trạng thái báo cáo không còn đáng tin cậy.

Một thay đổi nhỏ trong cấu hình có thể ảnh hưởng tới hàng trăm repository hoặc nhiều lần phát hành. Do đó, quyền sửa chính sách cần được xem là quyền quản trị chất lượng và rủi ro, không phải quyền chỉnh sửa cấu hình thông thường.

### Các rủi ro khi quyền quá rộng

| Rủi ro | Hệ quả |
|---|---|
| Người viết PR tự hạ threshold | PR có thể đạt gate nhờ thay đổi tiêu chí |
| Người tạo finding tự kết luận False Positive | Vấn đề thực tế có thể bị đóng mà không được xác minh |
| Exclusion quá rộng | Scanner bỏ qua cả mã mới và khu vực nhạy cảm |
| Pipeline YAML có thể bị sửa tùy ý | Job scan có thể bị bỏ qua hoặc thay đổi điều kiện chạy |
| Token có quyền quản trị được dùng trong job không tin cậy | Mã từ PR có thể thay đổi policy hoặc dữ liệu trên hệ thống phân tích |
| Không có audit trail | Không thể xác định ai thay đổi rule, threshold hoặc quyết định ngoại lệ |
| Ngoại lệ không có thời hạn | Rủi ro được chấp nhận tạm thời có thể tồn tại vô thời hạn |

## 2. Phân biệt các loại quyền

Không nên gom tất cả quyền vào một vai trò “admin”. Hãy tách quyền theo hành động và phạm vi.

| Quyền | Ý nghĩa |
|---|---|
| View policy | Xem rule, profile, gate, threshold và lịch sử |
| Propose policy change | Đề xuất thay đổi rule hoặc cấu hình |
| Review policy change | Đánh giá tác động kỹ thuật và rủi ro |
| Approve policy change | Chấp thuận thay đổi theo thẩm quyền |
| Publish policy | Phát hành hoặc áp dụng phiên bản chính sách |
| Manage exceptions | Tạo, gia hạn, thu hồi hoặc kết luận ngoại lệ |
| Triage findings | Phân loại finding và cập nhật trạng thái trong phạm vi được phép |
| Administer platform | Quản trị người dùng, tích hợp, runner và cấu hình nền tảng |
| Audit | Đọc lịch sử và bằng chứng thay đổi |

Một người có thể có nhiều quyền trong một số tổ chức, nhưng các quyền có rủi ro cao nên được tách để tránh một người tự đề xuất, tự phê duyệt và tự áp dụng thay đổi ảnh hưởng tới chính công việc của mình.

### Phân biệt quyền repository và quyền nền tảng

- **Repository permission:** cho phép thay đổi mã, mở PR, review hoặc quản lý nhánh của một repository.
- **Policy permission:** cho phép thay rule, Quality Profile, Quality Gate, threshold hoặc exclusion.
- **Finding permission:** cho phép triage, kết luận False Positive, Won't Fix hoặc Accepted Risk.
- **Platform administration:** cho phép quản lý tích hợp, người dùng, token, runner, storage và cấu hình hệ thống.

Người có quyền merge mã không nhất thiết cần quyền quản trị Quality Gate. Người quản trị scanner không nhất thiết có quyền tự chấp nhận rủi ro bảo mật trong từng ứng dụng.

## 3. Áp dụng RBAC và nguyên tắc quyền tối thiểu

Role-Based Access Control (RBAC) gán quyền theo vai trò công việc. Nguyên tắc least privilege yêu cầu mỗi người hoặc service account chỉ có những quyền cần thiết để thực hiện nhiệm vụ.

Một ma trận vai trò minh họa:

| Vai trò | Quyền chính | Giới hạn cần áp dụng |
|---|---|---|
| Developer | Đọc finding, đề xuất sửa mã, mở PR | Không tự sửa policy dùng để đánh giá PR của mình |
| Reviewer / Code Owner | Review mã và thay đổi trong phạm vi sở hữu | Không tự phê duyệt thay đổi do chính mình đề xuất nếu cần độc lập |
| Quality Maintainer | Đề xuất và duy trì rule/profile/gate | Thay đổi có ảnh hưởng rộng cần reviewer độc lập |
| Security Reviewer | Review vulnerability rule, security finding và accepted risk | Chỉ phê duyệt trong phạm vi thẩm quyền được giao |
| Exception Approver | Phê duyệt ngoại lệ có lý do và thời hạn | Không tự phê duyệt ngoại lệ do mình tạo nếu chính sách yêu cầu separation of duties |
| Platform Administrator | Quản lý tích hợp, runner, token và dịch vụ | Không mặc nhiên có quyền kết luận finding nghiệp vụ |
| Auditor | Đọc audit log và bằng chứng | Không sửa policy hoặc finding |

Đây là mô hình tham khảo. Tổ chức cần điều chỉnh theo quy mô và mức rủi ro, nhưng nên giữ rõ ai chịu trách nhiệm cho từng quyết định.

### Quyền cần giới hạn đặc biệt

Các thao tác sau thường cần thẩm quyền cao hơn quyền phát triển thông thường:

- Thay đổi Quality Gate đang áp dụng cho nhánh chính.
- Tắt hoặc hạ mức rule bảo mật.
- Thay đổi exclusion toàn dự án.
- Thay New Code Definition hoặc baseline dùng chung.
- Sửa required check hoặc điều kiện merge.
- Kết luận Accepted Risk cho vulnerability nghiêm trọng.
- Tạo hoặc sử dụng token có quyền quản trị scanner.
- Thay đổi pipeline template dùng chung cho nhiều repository.

## 4. Separation of Duties: tách người đề xuất và người phê duyệt

Separation of Duties (SoD) giảm nguy cơ một cá nhân tự thay đổi tiêu chí rồi tự xác nhận kết quả đạt. Với thay đổi ảnh hưởng mức bảo vệ, nên có ít nhất hai vai trò độc lập:

1. Người đề xuất giải thích nhu cầu và phạm vi thay đổi.
2. Người review đánh giá ảnh hưởng tới chất lượng, bảo mật và các repository chịu tác động.
3. Người có thẩm quyền phê duyệt chấp thuận theo chính sách.
4. Hệ thống hoặc maintainer được ủy quyền phát hành phiên bản mới.
5. Audit log ghi lại toàn bộ quá trình.

Không phải mọi thay đổi nhỏ đều cần nhiều cấp phê duyệt. Có thể áp dụng mức review theo rủi ro:

| Loại thay đổi | Mức kiểm soát gợi ý |
|---|---|
| Sửa mô tả rule hoặc link tài liệu | Một reviewer phù hợp |
| Điều chỉnh rule trong một module thử nghiệm | Owner module và quality maintainer |
| Thay threshold của gate trên mã mới | Reviewer độc lập và owner chất lượng |
| Tắt rule bảo mật hoặc thay exclusion rộng | Security reviewer và policy owner |
| Thay required check hoặc cơ chế publish gate | Repository/platform owner và reviewer độc lập |
| Chấp nhận rủi ro nghiêm trọng | Người có thẩm quyền rủi ro và security owner |

### Ngăn tự phê duyệt

Một người không nên tự approve PR của mình chỉ vì họ có quyền maintainer. Có thể dùng các cơ chế như:

- Required approvals từ reviewer khác.
- Code Owner approval cho file policy.
- Dismiss stale approvals khi có commit mới.
- Yêu cầu approval sau lần push cuối nếu nền tảng hỗ trợ.
- Cấm author tự approve hoặc tự thỏa mãn review requirement.
- Bắt buộc status check từ hệ thống CI đáng tin cậy.

Cần bảo vệ cả cấu hình review và danh sách Code Owners. Nếu người viết PR có thể sửa file CODEOWNERS hoặc bỏ required review trong cùng PR, cơ chế phê duyệt sẽ mất tác dụng.

## 5. Bảo vệ các file và thành phần điều khiển pipeline

Các file cấu hình không phải mã nghiệp vụ nhưng có thể quyết định mã nào được phân tích và điều kiện nào được phép merge. Vì vậy, chúng cần được xem là tài sản nhạy cảm.

Các thành phần thường cần bảo vệ:

- File định nghĩa pipeline workflow.
- Scanner configuration và rule profile.
- Quality Gate definition hoặc policy-as-code.
- Exclusions và inclusions.
- Baseline và New Code Definition.
- CODEOWNERS và branch protection configuration.
- Script build, test, scan và publish report.
- File quản lý dependency hoặc action/plugin của CI.
- Script tạo, cập nhật hoặc đóng finding.
- Template pipeline dùng chung.

Một PR sửa mã ứng dụng có thể đồng thời sửa file pipeline. Reviewer cần nhìn thấy cả hai loại thay đổi; không nên để thay đổi pipeline bị xem như chỉnh sửa phụ không quan trọng.

### Gắn ownership cho file policy

Ví dụ CODEOWNERS minh họa:

~~~text
# Ví dụ cấu hình ownership, cú pháp phụ thuộc nền tảng SCM
/.github/workflows/             @platform-team
/quality/                       @quality-maintainers
/security/                      @security-team
/CODEOWNERS                     @repository-admins
/scripts/inspection/             @quality-maintainers
~~~

Khi một PR thay đổi các đường dẫn này, hệ thống yêu cầu nhóm sở hữu review. Cú pháp thực tế cần theo nền tảng SCM đang dùng; điều quan trọng là ownership phải bao phủ chính file cấu hình kiểm soát và cơ chế bảo vệ nó.

## 6. Bảo vệ nhánh chính và required checks

Branch protection hoặc quy tắc bảo vệ nhánh giúp đảm bảo thay đổi chỉ được hợp nhất khi đáp ứng điều kiện đã thống nhất.

Các điều kiện thường dùng:

- Cấm force push hoặc xóa nhánh chính.
- Yêu cầu pull request thay vì push trực tiếp.
- Yêu cầu số lượng approval tối thiểu.
- Yêu cầu Code Owner review cho file nhạy cảm.
- Yêu cầu build, test và Quality Gate checks.
- Không cho phép merge khi check đang pending hoặc không có kết quả hợp lệ.
- Hủy hoặc yêu cầu review lại khi có commit mới.
- Giới hạn quyền bypass cho nhóm nhỏ và có audit.
- Yêu cầu merge queue nếu repository cần xác minh tích hợp với target mới nhất.

Required check cần được gắn với đúng commit và phát ra từ integration đáng tin cậy. Không nên coi một check cùng tên do job tùy ý trong PR tạo ra là bằng chứng tương đương với kết quả của scanner được quản trị.

### Không để PR tự vô hiệu hóa check

Một pipeline có thể bị vô hiệu hóa nếu workflow cho phép PR sửa điều kiện chạy, bỏ job scan, đổi tên check bắt buộc hoặc khiến job kết thúc thành công khi scanner không chạy. Để giảm rủi ro:

- Dùng pipeline template hoặc policy được quản lý từ nguồn tin cậy khi phù hợp.
- Bảo vệ file workflow và script scan bằng Code Owner review.
- Đặt required check ở cấu hình repository được bảo vệ.
- Đảm bảo scanner failure không bị chuyển thành success.
- Không dùng điều kiện kiểu “bỏ qua nếu không có token” rồi vẫn báo gate đạt.
- Kiểm tra trạng thái analysis hoàn tất trước khi publish Passed.

## 7. Bảo vệ nguồn chính sách khỏi chính thay đổi đang được đánh giá

Một điểm quan trọng là PR không nên tự quyết định chính sách dùng để đánh giá chính PR đó mà không qua kiểm soát độc lập.

Ví dụ, một PR vừa thêm code mới vừa sửa Quality Gate để giảm yêu cầu coverage từ 80% xuống 50%. Nếu pipeline tải policy trực tiếp từ nhánh PR rồi dùng nó làm tiêu chí đánh giá, thay đổi có thể tự làm cho mình đạt gate.

Các cách giảm rủi ro:

1. Lấy policy từ nhánh tin cậy hoặc kho policy trung tâm đã được phê duyệt.
2. Với thay đổi policy trong PR, chạy kiểm tra tác động nhưng chưa áp dụng policy mới cho chính PR đó.
3. Yêu cầu reviewer độc lập và owner policy phê duyệt.
4. Chỉ phát hành policy mới sau khi thay đổi được merge vào nguồn chính sách tin cậy.
5. Ghi policy version hoặc digest vào kết quả phân tích.
6. Chạy lại analysis sau khi policy mới có hiệu lực.

Cách triển khai tùy kiến trúc. Một số tổ chức quản lý policy trong repository riêng; một số dùng server-side Quality Profile; một số dùng pipeline template tập trung. Dù dùng mô hình nào, cần xác định nguồn nào là authoritative và cách xác minh tính toàn vẹn của policy.

### Tách policy evaluation và policy change validation

Có thể thực hiện hai phép kiểm tra riêng:

- **Evaluation:** dùng policy hiện hành đã được phê duyệt để đánh giá mã.
- **Policy validation:** kiểm tra thay đổi policy đề xuất có hợp lệ, ảnh hưởng ra sao và có làm suy yếu bảo vệ không.

Không nên trộn hai phép kiểm tra thành một kết quả Passed duy nhất. Reviewer cần thấy mã đạt policy hiện hành hay policy mới đang được đề xuất.

## 8. Quản lý thay đổi rule và Quality Profile

Mỗi rule có thể ảnh hưởng tới nhiều file và repository. Thay đổi rule nên có mô tả rõ:

- Rule nào được thêm, sửa, tắt hoặc thay severity?
- Điều kiện phát hiện thay đổi thế nào?
- Ngôn ngữ, framework và phạm vi áp dụng?
- Finding hiện tại nào có thể xuất hiện thêm hoặc biến mất?
- Có ảnh hưởng tới false positive và false negative không?
- Có cần cập nhật hướng dẫn remediation hoặc test rule không?
- Thay đổi có áp dụng ngay cho tất cả repository không?

Một quy trình thay đổi rule có kiểm soát:

1. Tạo đề xuất với lý do và ví dụ mã.
2. Chạy rule trên tập mã đại diện.
3. So sánh findings trước và sau.
4. Xác minh một mẫu finding bằng reviewer.
5. Đánh giá tác động tới CI latency và Quality Gate.
6. Review độc lập theo mức rủi ro.
7. Phát hành profile version mới.
8. Ghi lại repository, branch và thời điểm áp dụng.
9. Theo dõi false-positive feedback và finding mới sau rollout.

Nên version hóa Quality Profile hoặc lưu snapshot cấu hình. Nếu chỉ sửa trực tiếp trên server mà không có lịch sử, nhóm sẽ khó tái tạo kết quả của commit cũ.

## 9. Quản lý threshold và Quality Gate

Threshold là ngưỡng dùng để quyết định metric có đạt yêu cầu hay không. Thay threshold có thể làm gate chuyển Passed/Failed mà không có dòng mã nào thay đổi.

Ví dụ:

| Điều kiện | Threshold hiện tại | Đề xuất | Tác động cần review |
|---|---:|---:|---|
| New Code Coverage | >= 80% | >= 85% | Có thể làm nhiều PR thất bại hơn; cần kiểm tra test report và tính khả thi |
| New Code Duplication | <= 3% | <= 2% | Cần đánh giá cách tính và scope |
| Critical Vulnerabilities | = 0 | = 0 | Không thay đổi |
| Maximum Cognitive Complexity | <= 20 | <= 15 | Có thể tạo thêm finding trên hàm hiện có |

Các giá trị trên chỉ là ví dụ. Threshold thực tế phải dựa trên định nghĩa metric, baseline, rủi ro và năng lực của nhóm.

### Thay threshold theo hướng nới lỏng và siết chặt

- **Nới lỏng gate:** làm giảm mức bảo vệ hoặc cho phép nhiều thay đổi đi qua hơn. Cần review tác động và phê duyệt có thẩm quyền.
- **Siết chặt gate:** tăng yêu cầu chất lượng. Cũng cần đánh giá để tránh chặn hàng loạt PR vì ngưỡng không thực tế hoặc dữ liệu không ổn định.

Không phải thay đổi siết chặt nào cũng vô hại. Nếu threshold tăng đột ngột trên toàn hệ thống, nhóm có thể tạo nhiều false failures và áp lực xin ngoại lệ. Nên thử nghiệm trên mã đại diện, dùng report-only hoặc rollout theo giai đoạn khi cần.

### Ghi lại điều kiện gate đầy đủ

Mỗi gate cần lưu:

- Tên và version.
- Metric và định nghĩa.
- Operator (>=, <=, =).
- Threshold.
- Scope: PR, New Code, branch hay Overall.
- Baseline/New Code Definition.
- Cách xử lý dữ liệu thiếu hoặc analysis incomplete.
- Quy tắc exception và quyền bypass.
- Ngày hiệu lực và owner.

## 10. Quản lý exclusion và suppression

Exclusion có thể cần thiết cho generated code, vendor code hoặc phần không thuộc phạm vi quản lý. Nhưng exclusion quá rộng có thể làm giảm độ bao phủ phân tích.

Trước khi thêm exclusion, cần trả lời:

- Tại sao phạm vi này không nên được phân tích?
- Có phải mã sinh tự động hoặc mã bên thứ ba không?
- Phạm vi có chứa logic nghiệp vụ hoặc điểm vào nhạy cảm không?
- Có thể loại trừ finding cụ thể thay vì toàn bộ thư mục không?
- Ai sở hữu mã bị loại trừ?
- Có kế hoạch kiểm tra hoặc cập nhật khi nguồn mã thay đổi không?

Ưu tiên phạm vi hẹp nhất có thể. Một exclusion cho một finding hoặc một thư mục generated xác định thường dễ kiểm soát hơn exclusion toàn bộ module. Cần lưu owner, lý do, ngày tạo và review date nếu ngoại lệ có thể thay đổi theo thời gian.

Không nên dùng exclusion để làm giảm số finding cho đẹp báo cáo. Nếu mã vẫn được triển khai và xử lý dữ liệu quan trọng, cần đánh giá rủi ro trước khi loại khỏi inspection.

## 11. Quản lý kết luận ngoại lệ và trạng thái finding

Kết luận ngoại lệ ảnh hưởng trực tiếp tới cách tổ chức hiểu và báo cáo rủi ro. Các quyết định cần được phân biệt:

| Kết luận | Ý nghĩa | Ai nên phê duyệt |
|---|---|---|
| Fixed | Vấn đề đã được sửa và xác minh | Reviewer/owner theo workflow |
| False Positive | Rule không phản ánh vấn đề trong ngữ cảnh đã kiểm tra | Reviewer có đủ chuyên môn |
| Won't Fix | Vấn đề được ghi nhận nhưng quyết định không sửa | Owner có thẩm quyền theo chính sách |
| Accepted Risk | Rủi ro có thật nhưng được chấp nhận có điều kiện | Risk owner; security approver nếu liên quan bảo mật |
| Deferred | Tạm hoãn xử lý | Owner công việc và người quản lý ưu tiên |

Không nên cấp quyền kết luận mọi loại ngoại lệ cho tất cả developer. Đặc biệt, Accepted Risk không phải là cách đánh dấu một finding khó sửa. Nó cần người chịu trách nhiệm rủi ro, lý do, biện pháp giảm thiểu và thời hạn xem xét.

### Nội dung tối thiểu của một exception request

- Finding ID và Rule ID.
- Repository, branch, commit và vị trí.
- Scope chính xác của ngoại lệ.
- Lý do đề xuất.
- Evidence và cách đã xác minh.
- Severity và tác động còn lại.
- Mitigation hiện có hoặc kế hoạch giảm thiểu.
- Owner và approver.
- Ngày tạo, ngày hết hạn hoặc review date.
- Ticket liên quan và điều kiện đóng ngoại lệ.

Một ngoại lệ không có owner hoặc không có ngày xem xét dễ trở thành miễn trừ vĩnh viễn.

## 12. Quy trình phê duyệt exception có kiểm soát

Một workflow tham khảo:

~~~mermaid
flowchart TD
    A["Developer / team tạo exception request"] --> B["Gắn finding, scope, evidence và reason"]
    B --> C["Owner triage và đánh giá rủi ro"]
    C --> D{"Đủ bằng chứng và đúng thẩm quyền?"}
    D -->|Không| E["Yêu cầu bổ sung hoặc từ chối"]
    D -->|Có| F["Approver độc lập xem xét"]
    F --> G{"Phê duyệt?"}
    G -->|Không| E
    G -->|Có| H["Áp dụng exception có phạm vi và thời hạn"]
    H --> I["Audit log và theo dõi expiry"]
    I --> J["Rà soát: sửa, gia hạn hoặc thu hồi"]
~~~

Người tạo request không nên tự phê duyệt nếu tổ chức yêu cầu separation of duties. Nếu ngoại lệ ảnh hưởng nhiều repository, cần owner chính sách hoặc nhóm bảo mật review thay vì chỉ dựa vào maintainer của một module.

### Gia hạn ngoại lệ

Gia hạn không nên là thao tác tự động không cần xem xét. Owner cần cập nhật:

- Finding còn tồn tại không?
- Rủi ro có thay đổi không?
- Mitigation còn hiệu lực không?
- Vì sao chưa thể sửa?
- Có phương án thay thế không?
- Ai phê duyệt gia hạn và đến khi nào?

Nếu điều kiện ban đầu không còn đúng, ngoại lệ cần được thu hồi và finding quay lại workflow xử lý.

## 13. Bảo vệ CI credentials, runner và artifact

Quyền policy có thể bị lạm dụng nếu pipeline sử dụng token hoặc runner có quyền quá rộng. Đây là phần bảo vệ control plane của Continuous Inspection.

Các nguyên tắc quan trọng:

- Dùng service account riêng cho scanner, publisher và administration.
- Cấp token đúng phạm vi project/repository cần thiết.
- Không đưa token quản trị vào job chạy mã từ fork hoặc PR không đáng tin cậy.
- Giới hạn quyền ghi; job phân tích thường chỉ cần quyền đọc source và gửi report.
- Tách job scan khỏi job có quyền publish hoặc quản trị khi kiến trúc yêu cầu.
- Lưu secrets trong secret manager hoặc cơ chế được nền tảng CI bảo vệ.
- Rotate và thu hồi token khi người sở hữu hoặc integration thay đổi.
- Dùng runner được cô lập, hạn chế network và filesystem theo nhu cầu.
- Pin action, plugin, scanner và dependency quan trọng theo version hoặc digest khi hỗ trợ.
- Lưu artifact gắn với commit và run ID; bảo vệ tính toàn vẹn của report.
- Không cho artifact từ job không tin cậy tự quyết định trạng thái Passed.

### Tách job xử lý mã không tin cậy và job có quyền

Một PR từ fork có thể chứa mã hoặc pipeline definition do người ngoài kiểm soát. Nếu job đó được cấp secrets hoặc quyền ghi lên repository, mã độc có thể đọc token hoặc thay đổi trạng thái.

Có thể thiết kế:

1. Job build/test/scan chạy với quyền tối thiểu và không có secret quản trị.
2. Kết quả được lưu thành artifact có định danh và digest.
3. Một job tin cậy riêng xác minh nguồn artifact, commit SHA và trạng thái run.
4. Chỉ job tin cậy mới được publish check hoặc cập nhật hệ thống ngoài, với quyền giới hạn.
5. Các thao tác quản trị policy yêu cầu workflow và approval riêng.

Cách chia job cần tránh để artifact có thể bị thay thế hoặc giả mạo giữa bước scan và bước publish. Publisher phải xác minh artifact gắn với đúng run và commit.

## 14. Bảo vệ nguồn phát hành và tính toàn vẹn của policy

Khi policy được quản lý dưới dạng mã (policy-as-code), repository chứa policy trở thành nguồn kiểm soát quan trọng.

Nên áp dụng:

- Review bắt buộc cho mọi thay đổi policy.
- Code Owner độc lập cho thư mục policy.
- Required checks kiểm tra schema, syntax và policy regression.
- Version hoặc tag bất biến cho policy release.
- Digest hoặc chữ ký nếu hệ thống hỗ trợ xác minh artifact.
- Quy trình phát hành có approval và audit.
- Phân biệt branch thử nghiệm với policy version đang áp dụng.
- Có khả năng rollback về phiên bản đã biết là hợp lệ.

Ví dụ policy manifest minh họa:

~~~yaml
policy:
  id: backend-quality
  version: 3
  owner: quality-platform

quality_gate:
  new_code_coverage:
    operator: ">="
    threshold: 80
  new_code_duplication:
    operator: "<="
    threshold: 3
  critical_vulnerabilities:
    operator: "="
    threshold: 0

governance:
  require_independent_approval: true
  policy_change_codeowners: true
  exception_requires_expiry: true
~~~

Đây là ví dụ minh họa, không phải schema dùng trực tiếp cho một scanner cụ thể. Khi triển khai, cần dùng định dạng được công cụ hỗ trợ và xác thực policy trước khi phát hành.

### Policy release phải có định danh

Kết quả analysis nên ghi policy version hoặc digest. Khi gate thất bại, reviewer cần biết nó được đánh giá theo phiên bản nào. Khi policy thay đổi, nhóm có thể so sánh cùng commit bằng policy cũ và mới để xác định ảnh hưởng.

Không sửa trực tiếp policy đang chạy mà không có release record. Nếu nền tảng lưu Quality Profile trên server, cần có cách xuất snapshot, version hóa hoặc audit lịch sử tương đương.

## 15. Audit trail và khả năng truy nguyên

Mọi thay đổi có ảnh hưởng tới mức bảo vệ cần để lại lịch sử. Audit trail nên ghi được:

| Trường | Nội dung |
|---|---|
| Actor | Người hoặc service account thực hiện |
| Action | Tạo, sửa, phê duyệt, phát hành, thu hồi hoặc bypass |
| Object | Rule, profile, gate, threshold, exclusion, finding hoặc exception |
| Before / after | Giá trị trước và sau thay đổi |
| Scope | Repository, branch, module, rule hoặc finding bị ảnh hưởng |
| Reason | Lý do thay đổi |
| Evidence | Kết quả thử nghiệm, ticket, review hoặc risk assessment |
| Approver | Người phê duyệt |
| Timestamp | Thời điểm thực hiện |
| Policy version | Phiên bản policy trước và sau |
| Change reference | PR, commit hoặc ticket liên quan |

Audit log nên được bảo vệ khỏi sửa/xóa tùy tiện. Nếu nền tảng hỗ trợ export sang hệ thống log tập trung hoặc lưu trữ append-only, hãy dùng cơ chế đó cho sự kiện nhạy cảm.

### Audit cần bao gồm cả thao tác quản trị

Không chỉ ghi nhận thay đổi rule. Cần theo dõi:

- Ai thêm hoặc xóa thành viên có quyền quản trị.
- Ai tạo, rotate hoặc thu hồi token.
- Ai thay đổi required checks.
- Ai bypass branch protection.
- Ai kết luận False Positive hoặc Accepted Risk.
- Ai thêm suppression hoặc exclusion.
- Ai phát hành policy version mới.
- Ai thay đổi cấu hình runner hoặc integration.

Nếu chỉ lưu trạng thái hiện tại mà không có lịch sử, nhóm sẽ khó điều tra khi gate đột nhiên đạt dù mã không thay đổi.

## 16. Cơ chế khẩn cấp (break-glass) có kiểm soát

Đôi khi tổ chức cần bypass tạm thời để xử lý sự cố phát hành hoặc khôi phục dịch vụ. Break-glass là quyền khẩn cấp, không phải lối tắt thường xuyên.

Một cơ chế hợp lý nên có:

- Chỉ một nhóm nhỏ được cấp quyền khẩn cấp.
- Lý do và phạm vi bypass bắt buộc.
- Thời hạn ngắn hoặc hiệu lực cho một lần merge/deploy.
- Ghi audit ngay cả khi quy trình thông thường không thể thực hiện.
- Thông báo tới owner chất lượng hoặc bảo mật.
- Hậu kiểm độc lập sau khi sự cố được xử lý.
- Ticket remediation cho rủi ro được bỏ qua.
- Thu hồi quyền tạm thời sau khi hoàn tất.

Không nên dùng break-glass để giải quyết việc gate thường xuyên quá nghiêm hoặc false positive chưa được hiệu chỉnh. Nếu bypass lặp lại, đó là dấu hiệu cần xem lại policy, dữ liệu, workflow hoặc năng lực xử lý nợ kỹ thuật.

### Bản ghi break-glass tối thiểu

~~~text
Request ID:
Repository / branch / commit:
Gate or control bypassed:
Reason and incident reference:
Scope and duration:
Requester:
Approver:
Risk accepted:
Mitigation:
Post-review owner and due date:
Revocation time:
~~~

Các trường này giúp quyết định khẩn cấp vẫn có thể được truy nguyên và đánh giá lại.

## 17. Phát hiện policy drift và thay đổi bất thường

Policy drift xảy ra khi cấu hình đang áp dụng khác với phiên bản đã được phê duyệt hoặc thay đổi mà không có quy trình hợp lệ.

Có thể phát hiện qua:

- So sánh cấu hình server với policy version trong repository.
- Theo dõi threshold, rule activation và exclusions thay đổi.
- Cảnh báo khi required check bị xóa hoặc đổi nguồn.
- Kiểm tra định kỳ quyền admin và service account.
- So sánh Quality Gate result với policy digest đã ghi trong analysis.
- Phát hiện số finding giảm đột ngột trong khi commit và scope không đổi.
- Theo dõi số lượng exception, expiry và bypass.
- Kiểm tra scanner job có thực sự chạy và report có được xác minh không.

Một thay đổi đột ngột như coverage giảm nhưng gate vẫn Passed có thể đến từ threshold, scope hoặc report import. Cần điều tra nguyên nhân thay vì giả định mã đã được cải thiện.

### Định kỳ xác minh cấu hình thực tế

Có thể tạo một báo cáo drift theo chu kỳ:

| Thành phần | Giá trị đã phê duyệt | Giá trị đang áp dụng | Hành động |
|---|---|---|---|
| Quality Profile | backend-v3 | backend-v3 | Không cần |
| Gate threshold | Coverage >= 80% | Coverage >= 60% | Điều tra và khôi phục nếu trái phép |
| Exclusion | build/generated/** | **/src/** | Mở incident thay đổi phạm vi |
| Required check | trusted-inspection | missing | Khôi phục protection |
| Exception expiry | 2027-03-31 | Không có hạn | Yêu cầu rà soát |

Các giá trị trong bảng chỉ minh họa. So sánh phải dùng đúng cấu hình authoritative và scope của từng repository.

## 18. Quy trình thay đổi chính sách từ đề xuất tới phát hành

Một workflow tiêu chuẩn có thể gồm:

1. **Đề xuất:** mô tả rule, threshold, exclusion hoặc exception cần thay đổi và lý do.
2. **Xác định phạm vi:** liệt kê repository, branch, module, metric và nhóm bị ảnh hưởng.
3. **Đánh giá tác động:** chạy thử trên mã đại diện và so sánh findings/gate trước-sau.
4. **Review chuyên môn:** quality owner, security reviewer hoặc code owner xem xét theo loại thay đổi.
5. **Phê duyệt độc lập:** người có thẩm quyền xác nhận thay đổi và rủi ro.
6. **Kiểm tra tự động:** validate schema, required checks, test policy và phát hiện cấu hình nguy hiểm.
7. **Phát hành:** tạo policy version mới và áp dụng theo phạm vi đã phê duyệt.
8. **Xác minh sau phát hành:** chạy analysis trên commit đại diện và xác nhận gate hoạt động đúng.
9. **Theo dõi:** kiểm tra false positive, gate failures, exceptions và policy drift.
10. **Rollback hoặc điều chỉnh:** nếu phát hiện tác động ngoài dự kiến, quay lại phiên bản đã biết là hợp lệ theo quy trình.

### Tách thay đổi rule khỏi thay đổi ứng dụng khi cần

Nếu một PR vừa sửa mã nghiệp vụ vừa nới Quality Gate, reviewer khó đánh giá độc lập tác động của từng thay đổi. Nên tách thành PR riêng hoặc ít nhất tách các bước review và approval để thay đổi chính sách không được ẩn trong thay đổi ứng dụng.

Trong trường hợp phải kết hợp vì lý do kỹ thuật, cần có approval riêng cho phần policy và báo cáo impact rõ ràng.

## 19. Ví dụ: một PR đề xuất hạ coverage threshold

Giả sử nhóm có Quality Gate yêu cầu coverage mã mới ít nhất 80%. Một PR có coverage 74% và đồng thời đề xuất hạ threshold xuống 70%.

Cách xử lý có kiểm soát:

1. Pipeline đánh giá PR bằng policy hiện hành, nên kết quả gate là Failed ở điều kiện coverage.
2. PR có thể chạy thêm policy validation để mô phỏng threshold mới, nhưng kết quả này chỉ là thông tin đề xuất.
3. Author giải thích lý do cần thay đổi, ví dụ loại test đặc biệt hoặc giới hạn của một module.
4. Quality maintainer kiểm tra coverage report, scope và tính đúng đắn của metric.
5. Code Owner và người quản lý policy review tác động tới các repository khác.
6. Nếu thay đổi làm suy yếu kiểm soát, cần phê duyệt theo mức thẩm quyền cao hơn và ghi nhận rủi ro.
7. Sau khi policy change được phê duyệt và phát hành, chạy lại analysis trên commit thích hợp.
8. Lưu cả kết quả theo policy cũ và policy mới để giải thích quyết định.

Không nên cho PR tự thay threshold rồi dùng threshold mới để kết luận chính PR đạt. Policy đang có hiệu lực phải tiếp tục là nguồn đánh giá cho tới khi thay đổi được phê duyệt và phát hành.

## 20. Các sai lầm thường gặp khi bảo vệ pipeline

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Ai có quyền merge cũng có quyền sửa Quality Gate | Người tạo thay đổi có thể tự nới tiêu chí | Tách repository permission và policy permission |
| Người đề xuất tự phê duyệt | Thiếu kiểm soát độc lập | Áp dụng separation of duties |
| Không bảo vệ pipeline YAML | PR có thể bỏ qua scanner | CODEOWNERS và required review cho file workflow |
| PR tự cung cấp policy để đánh giá chính nó | Policy yếu có thể làm PR tự đạt gate | Dùng policy từ nguồn tin cậy |
| Exclusion toàn thư mục để xóa finding | Che cả vấn đề mới | Scope ngoại lệ nhỏ và có lý do |
| False Positive dùng cho rủi ro khó sửa | Báo cáo không phản ánh rủi ro thật | Phân biệt false positive, won't fix và accepted risk |
| Ngoại lệ không có expiry | Rủi ro tồn tại vô thời hạn | Owner, review date và quy trình gia hạn |
| Token quản trị dùng trong job PR không tin cậy | Mã PR có thể chiếm quyền hệ thống | Least privilege và tách job |
| Không audit thao tác bypass | Không truy nguyên được quyết định | Log actor, reason, scope, approver và thời gian |
| Break-glass dùng thường xuyên | Cơ chế khẩn cấp trở thành đường bypass mặc định | Hậu kiểm và điều tra nguyên nhân lặp lại |
| Không kiểm tra policy drift | Cấu hình thực tế có thể khác bản phê duyệt | Đối chiếu định kỳ policy digest và cấu hình áp dụng |

## 21. Checklist kiểm soát quyền thay đổi rule, threshold và exception

- [ ] Vai trò Developer, Reviewer, Quality Maintainer, Security Reviewer, Exception Approver và Platform Admin được phân biệt.
- [ ] Quyền được cấp theo nguyên tắc least privilege.
- [ ] Thay đổi policy có review độc lập và không tự phê duyệt khi cần separation of duties.
- [ ] Pipeline YAML, scanner config, policy, exclusions và CODEOWNERS được bảo vệ.
- [ ] Branch protection yêu cầu review và required checks phù hợp.
- [ ] Required check đến từ nguồn CI/scanner đáng tin cậy và gắn đúng commit.
- [ ] PR không thể tự thay policy đang dùng để đánh giá chính nó.
- [ ] Thay đổi rule/profile có impact analysis và version.
- [ ] Thay threshold có lý do, scope, approval và ngày hiệu lực.
- [ ] Exclusion và suppression có phạm vi nhỏ, owner và review date.
- [ ] False Positive, Won't Fix, Accepted Risk và Deferred được phân biệt.
- [ ] Exception có finding/rule, evidence, risk, mitigation, approver và expiry.
- [ ] Token và runner có quyền tối thiểu; job từ fork không nhận secrets quản trị.
- [ ] Artifact/report được gắn commit, run và kiểm tra tính toàn vẹn.
- [ ] Audit log ghi actor, action, before/after, reason, scope và approver.
- [ ] Break-glass có phạm vi, thời hạn, audit và hậu kiểm.
- [ ] Policy drift được kiểm tra định kỳ.
- [ ] Có quy trình phát hành, xác minh và rollback policy version.

## Kết luận

Bảo vệ pipeline đòi hỏi kiểm soát cả quyền thay đổi mã lẫn quyền thay đổi chính sách dùng để đánh giá mã. RBAC và least privilege xác định ai được thực hiện từng hành động; separation of duties và Code Owner review tạo kiểm soát độc lập; branch protection và required checks ngăn PR tự vô hiệu hóa bước kiểm tra.

Rule, threshold, exclusion và exception cần được version hóa, thử nghiệm, phê duyệt và ghi audit. Các kết luận False Positive, Won't Fix và Accepted Risk phải dựa trên bằng chứng và đúng thẩm quyền. Khi kết hợp bảo vệ credentials, runner, artifact, cơ chế break-glass và kiểm tra policy drift, tổ chức có thể giữ Quality Gate đáng tin cậy qua nhiều commit, pull request và lần phát hành.

