# Phân biệt phát hiện mới với tồn đọng đã có

Trong module `DEVSECOPS_PIPELINE_SECURITY`, security gate cần phát hiện rủi ro mới được đưa vào pipeline mà vẫn giữ được khả năng theo dõi và xử lý các vấn đề đã tồn tại. Nếu mỗi lần chạy đều chặn vì toàn bộ backlog, nhóm phát triển có thể mất khả năng phát hành và dần tìm cách bỏ qua gate. Nếu pipeline tự động bỏ qua mọi phát hiện đã thấy trước đó, lỗ hổng nghiêm trọng có thể tiếp tục tồn tại vô thời hạn. Cả hai cách đều làm giảm hiệu quả kiểm soát.

Để giải quyết, pipeline phải so sánh kết quả hiện tại với một baseline có nguồn gốc tin cậy, nhận diện cùng một phát hiện qua nhiều lần quét, phân loại trạng thái rõ ràng và áp dụng policy riêng cho phát hiện mới, tồn đọng, tái xuất hiện hoặc thay đổi mức độ rủi ro. Baseline chỉ giúp phân biệt lịch sử; nó không phải giấy phép chấp nhận mọi vấn đề cũ.

Nguyên tắc xuyên suốt là **phát hiện mới phải được xử lý ngay tại gate; tồn đọng phải có owner, mức độ rủi ro, thời hạn và trạng thái xử lý; mọi thay đổi làm rủi ro tăng phải được đánh giá lại**. Một finding cũ vẫn có thể chặn phát hành nếu quá hạn, bị khai thác, tăng severity hoặc vi phạm policy hiện hành.

## 1. Vì sao cần phân biệt phát hiện mới và tồn đọng?

Security scanner có thể trả về hàng trăm hoặc hàng nghìn findings trong một repository lâu năm. Khi gate chỉ đếm tổng số findings, một thay đổi nhỏ có thể bị chặn bởi các vấn đề tồn tại từ trước mà pull request không tạo ra. Ngược lại, nếu nhóm chỉ nhìn số lượng tổng mà không so sánh, một lỗ hổng mới có thể bị che khuất trong backlog lớn.

Phân loại theo baseline giúp trả lời các câu hỏi khác nhau:

- Finding có xuất hiện do thay đổi hiện tại không?
- Finding đã tồn tại ở source revision nền hay mới được phát hiện vì scanner/database/policy cập nhật?
- Finding cũ có được sửa, tái xuất hiện hoặc tăng mức độ nghiêm trọng không?
- Finding nào có ngoại lệ được phê duyệt và còn hiệu lực?
- Backlog nào đã quá SLA hoặc trở thành rủi ro không thể chấp nhận?

| Cách đánh giá | Ưu điểm | Hạn chế |
|---|---|---|
| Chặn theo tổng số findings | Đơn giản, dễ triển khai | Backlog cũ có thể làm gate không khả dụng; khó thấy phần rủi ro mới |
| Chỉ chặn findings ở dòng thay đổi | Tập trung vào diff | Có thể bỏ sót dependency, cấu hình, luồng dữ liệu hoặc lỗi phát sinh gián tiếp |
| So sánh với baseline tin cậy | Nhìn được new/fixed/reopened và backlog | Cần fingerprint ổn định, baseline đúng source và policy rõ ràng |
| Chỉ dùng suppression thủ công | Có thể xử lý false positive/accepted risk | Dễ tạo ngoại lệ vĩnh viễn và che giấu rủi ro nếu thiếu owner/expiry |

So sánh baseline thường là cơ chế hữu ích nhất, nhưng cần kết hợp full scan định kỳ, diff-aware analysis, triage và SLA. Không nên coi “không có finding mới” là đồng nghĩa “artifact an toàn”.

## 2. Định nghĩa baseline và nguồn tin cậy

Baseline là tập findings được ghi nhận tại một source revision và một bộ điều kiện quét xác định. Baseline cần có nguồn gốc, thời điểm, scanner/configuration và phạm vi coverage để kết quả so sánh có ý nghĩa.

Một baseline tối thiểu nên lưu:

- Repository/project và source commit SHA.
- Branch/ref nền, merge base hoặc release revision được chọn.
- Scanner name, version, plugin và rule set/configuration digest.
- Vulnerability/advisory database snapshot hoặc timestamp, nếu scanner phụ thuộc dữ liệu thay đổi theo thời gian.
- Scope được quét: thư mục, ngôn ngữ, dependency graph, image digest, IaC target hoặc secret history.
- Finding IDs/fingerprints và metadata cần thiết để phân loại.
- Thời điểm quét, invocation ID, builder/scanner identity và kết quả hoàn tất.
- Policy version và trạng thái các exception có liên quan.
- Chữ ký hoặc access control bảo vệ baseline khỏi bị sửa trái phép.

Baseline nên được tạo từ branch/release được bảo vệ hoặc từ một lần quét được xác minh. Không lấy kết quả từ pull request không tin cậy làm baseline cho nhánh chính. Nếu baseline bị ghi bởi contributor có thể sửa workflow hoặc giả mạo report, họ có thể đưa finding mới vào danh sách “đã tồn tại” để né gate.

### Baseline là mốc so sánh, không phải danh sách được chấp nhận

Một finding có trong baseline chỉ có nghĩa là nó đã được quan sát ở mốc đó. Nó không tự động được miễn trừ policy. Ví dụ, lỗ hổng critical có thể đã tồn tại nhiều tháng nhưng vẫn cần chặn release mới; một secret đang hoạt động có thể phải thu hồi ngay cả khi đã có trong baseline. Quyết định chấp nhận backlog cần một record riêng với owner, lý do, biện pháp giảm thiểu và hạn xử lý.

## 3. Chọn đúng revision để so sánh

Kết quả so sánh phụ thuộc vào source revision nền. Với pull request, baseline thường là commit nền của nhánh đích tại merge base hoặc snapshot branch đích được kiểm soát; kết quả hiện tại là source revision hoặc merge result được pipeline kiểm tra. Phải xác định rõ lựa chọn này và giữ nhất quán.

Các mốc thường gặp:

| Mục đích | Baseline phù hợp | Kết quả hiện tại |
|---|---|---|
| Đánh giá pull request | Merge base hoặc snapshot branch đích trước thay đổi | PR head hoặc merge result theo policy |
| Theo dõi backlog của main | Baseline gần nhất được xác minh trên main | Commit main mới nhất |
| Đánh giá release | Baseline release trước hoặc snapshot được phê duyệt | Release candidate commit/digest |
| So sánh image | Findings của image digest nền | Findings của image digest ứng viên |
| So sánh dependency | Dependency graph nền đã resolve | Graph hiện tại từ lockfile/registry |
| Đánh giá định kỳ | Baseline đã lưu cùng scanner/policy metadata | Full scan hiện tại với dữ liệu cập nhật |

Không dùng tên branch như định danh duy nhất vì branch di chuyển. Ghi commit SHA, ref và cách chọn merge base. Nếu pull request thay đổi workflow, scanner config hoặc policy, cần review thay đổi đó và có thể yêu cầu full scan thay vì tin cơ chế diff-only.

### PR head và merge result

Một số nền tảng chạy pull request trên merge ref tạm thời để kiểm tra kết quả sau khi hợp nhất. Khi đó, finding có thể xuất hiện do thay đổi từ PR, do branch đích vừa cập nhật hoặc do tương tác giữa hai phía. Báo cáo cần ghi cả base SHA, head SHA và merge SHA nếu có. Nếu chỉ ghi một branch name, nhóm điều tra sẽ khó xác định nguồn tạo finding.

## 4. Nhận diện cùng một finding qua nhiều lần quét

Để phân loại new/existing/fixed, scanner hoặc bộ so sánh cần biết hai kết quả có đại diện cho cùng một vấn đề hay không. Việc này thường dựa trên finding ID hoặc fingerprint ổn định.

Một fingerprint có thể kết hợp các thuộc tính như:

- Scanner/rule ID hoặc vulnerability identifier.
- Repository và loại tài nguyên.
- File/path hoặc package/component identity.
- Code fingerprint, function/symbol hoặc normalized location.
- Dependency PURL, package version, dependency path hoặc image layer.
- Resource address/identifier đối với IaC/cloud configuration.
- Loại secret và vị trí phát hiện, không lưu giá trị secret.
- Finding category và các thuộc tính ngữ nghĩa cần thiết.

Không nên dựa duy nhất vào số dòng. Chèn vài dòng code có thể làm line number thay đổi dù lỗi vẫn là một; đổi tên file hoặc refactor có thể làm fingerprint cũ biến mất. Ngược lại, fingerprint quá rộng có thể gộp hai vấn đề khác nhau thành một finding.

### Stable ID và fallback fingerprint

Nếu scanner cung cấp ID ổn định qua lần quét, ưu tiên dùng ID đó cùng metadata cần thiết. Nếu không, tạo fingerprint chuẩn hóa theo loại finding. Cần version hóa thuật toán fingerprint vì thay đổi cách tính có thể làm toàn bộ backlog bị coi là new hoặc fixed.

Ví dụ record chuẩn hóa:

```json
{
  "fingerprint_version": 2,
  "scanner": "sast-engine",
  "rule_id": "SQL_INJECTION",
  "category": "sast",
  "resource": "src/api/orders.ts",
  "code_fingerprint": "<NORMALIZED_CODE_DIGEST>",
  "symbol": "createOrder",
  "severity": "high",
  "source_commit": "<COMMIT_SHA>"
}
```

Ví dụ không chứa code hoặc secret thật. Fingerprint nên được tạo từ thông tin cần thiết để nhận diện finding; không đưa token hoặc giá trị secret vào record. Với secret scan, chỉ lưu loại secret, location và fingerprint một chiều phù hợp, không lưu giá trị phát hiện.

### Di chuyển và refactor

Khi file hoặc code được di chuyển, matcher có thể cần so sánh code fingerprint, symbol hoặc git rename mapping để tránh đánh dấu finding cũ thành new. Nếu không đủ dữ liệu để liên kết chắc chắn, phân loại `UNMATCHED/NEEDS_TRIAGE` và yêu cầu review, không tự động gán accepted. Sai số fingerprint cần được đo và cải thiện bằng test fixture.

## 5. Các trạng thái finding cần phân biệt

Chỉ dùng hai trạng thái `new` và `existing` thường không đủ. Một finding có thể biến mất, tái xuất hiện, thay đổi severity hoặc được chấp nhận có điều kiện.

| Trạng thái | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| `NEW` | Không có finding tương ứng trong baseline tin cậy | Đánh giá policy; thường chặn nếu vượt ngưỡng |
| `EXISTING` | Đã có trong baseline và vẫn còn | Theo dõi backlog, SLA và owner |
| `FIXED` | Có trong baseline nhưng không còn trong scan hiện tại | Xác minh coverage và đóng finding |
| `REOPENED` | Đã được xác nhận fixed nhưng xuất hiện lại | Xử lý như finding mới hoặc tái phát; thường chặn |
| `CHANGED` | Finding còn tồn tại nhưng severity, scope hoặc exploitability thay đổi | Đánh giá lại theo rủi ro hiện tại |
| `NEWLY_DISCLOSED` | Thành phần/vấn đề đã có từ trước nhưng advisory hoặc rule mới làm nó trở thành phát hiện actionable | Tính SLA theo thời điểm được biết và mức độ rủi ro |
| `ACCEPTED` | Có exception được phê duyệt, còn hiệu lực và đúng scope | Theo dõi expiry và điều kiện giảm thiểu |
| `EXPIRED_EXCEPTION` | Exception hết hạn hoặc không còn đáp ứng điều kiện | Đánh giá lại; có thể chặn gate |
| `UNMATCHED` | Không đủ dữ liệu để xác định có phải cùng finding không | Triage thủ công hoặc chạy lại với metadata tốt hơn |

Các trạng thái là kết quả phân loại. Gate policy quyết định trạng thái nào được phép tiếp tục. Ví dụ, `EXISTING` có thể tiếp tục ở môi trường dev nhưng bị chặn khi quá SLA hoặc xuất hiện exploit công khai.

## 6. Phân biệt finding mới do thay đổi với finding mới được biết đến

Đây là khác biệt quan trọng trong SCA, container scan và vulnerability management.

- **Introduced finding:** thay đổi source, dependency, image, IaC hoặc workflow đã đưa vấn đề mới vào hệ thống so với baseline.
- **Newly disclosed finding:** dependency hoặc code đã tồn tại, nhưng scanner/database/rule mới phát hiện một lỗ hổng trước đó chưa được biết hoặc chưa được nhận diện.
- **Newly actionable finding:** finding cũ nay vượt ngưỡng do exploit được công bố, severity tăng, package bị cấm hoặc policy thay đổi.

Ví dụ, một package đã nằm trong lockfile sáu tháng. Advisory mới công bố CVE ảnh hưởng phiên bản đó. So với baseline scanner cũ, finding có thể không tồn tại; tuy nhiên, đây không phải lý do để gọi nó là “không mới” rồi bỏ qua. Nó là newly disclosed/actionable và phải được xử lý theo chính sách rủi ro hiện tại.

Để tránh nhầm lẫn, record nên có ít nhất hai chiều:

1. **Nguồn xuất hiện:** introduced, pre-existing, newly disclosed hoặc unknown.
2. **Trạng thái xử lý:** open, accepted, fixed, reopened hoặc expired.

Không gộp hai chiều thành một nhãn khiến finding mới được công bố bị che khuất trong backlog cũ.

## 7. So sánh baseline công bằng khi scanner hoặc dữ liệu thay đổi

Nếu scanner version, rule set hoặc vulnerability database thay đổi giữa hai lần quét, số findings có thể tăng/giảm do công cụ thay đổi chứ không phải source. So sánh cần ghi nhận và xử lý khác biệt đó.

Các cách tiếp cận:

- Dùng cùng scanner/rule/database snapshot cho phép so sánh introduction thuần túy, nếu có thể tái tạo snapshot.
- Đồng thời chạy scan với dữ liệu mới nhất để tìm rủi ro mới được công bố.
- Phân loại riêng findings xuất hiện do cập nhật scanner/database/policy.
- Version hóa rule/configuration và fingerprint algorithm.
- Khi thay engine hoặc rule set lớn, tạo baseline migration có review; không tự động coi toàn bộ findings là backlog cũ.
- Giữ report gốc để có thể giải thích vì sao trạng thái finding thay đổi.

### Hai phép so sánh bổ sung cho nhau

Một mô hình hiệu quả là chạy hai phép đánh giá:

1. **Delta theo source:** so sánh current và baseline với scanner/config/dữ liệu tương đương để tìm vấn đề do thay đổi code/dependency.
2. **Reassessment theo threat/policy hiện tại:** quét đối tượng hiện tại với database/rule/policy mới nhất để tìm rủi ro vừa được công bố hoặc vừa vượt ngưỡng.

Kết quả thứ hai có thể làm finding cũ chuyển sang `NEWLY_DISCLOSED` hoặc `CHANGED`, nhưng không nên gán nhầm là lỗi do PR tạo ra. Cả hai phép đánh giá đều có thể ảnh hưởng gate tùy severity và release policy.

## 8. Chính sách gate cho phát hiện mới

Phát hiện mới cần được đánh giá dựa trên severity, exploitability, exposure, asset criticality và loại pipeline. Không nên chỉ dùng một ngưỡng severity chung cho mọi repository.

Ví dụ ma trận policy:

| Loại finding mới | PR check | Release/deploy |
|---|---|---|
| Critical, có exploit đang khai thác | Chặn | Chặn |
| High, ảnh hưởng đường chạy production | Chặn hoặc yêu cầu review security | Chặn cho tới khi xử lý/exception hợp lệ |
| Medium, có thể khai thác trong context hiện tại | Yêu cầu owner/triage; có thể chặn theo policy | Chặn nếu vượt SLA hoặc policy release |
| Low, không có đường khai thác thực tế đã xác định | Ghi nhận và tạo backlog có hạn | Theo dõi theo policy |
| Secret có khả năng còn hiệu lực | Chặn và thu hồi/rotate | Chặn; xác minh credential đã bị vô hiệu hóa |
| License/package bị cấm | Chặn theo compliance policy | Chặn |
| False positive đã được xác minh | Có thể suppress có thời hạn và audit | Chỉ bỏ qua trong scope đã phê duyệt |

Ma trận chỉ là ví dụ. Tổ chức phải định nghĩa threshold theo loại asset, môi trường và quy định. Một finding medium trong thư viện public không có nghĩa giống finding medium trên endpoint xác thực production.

### Chặn theo thay đổi có liên quan

Gate có thể dùng diff-aware analysis để chỉ chặn finding mới trong phần thay đổi, nhưng vẫn phải có full scan định kỳ và kiểm tra các thay đổi gián tiếp. Dependency update, build script, workflow, Dockerfile, policy và IaC có thể tạo rủi ro ngoài dòng code trực tiếp. Không giới hạn gate vào line diff nếu scanner không thể ánh xạ chính xác nguyên nhân.

## 9. Chính sách cho backlog tồn đọng

Backlog cần có quy tắc quản trị riêng. Nếu finding cũ được phép tồn tại, phải biết ai chịu trách nhiệm, rủi ro nào được chấp nhận và khi nào phải xử lý.

Mỗi finding tồn đọng nên có:

- Owner hoặc team chịu trách nhiệm.
- Severity và risk rating hiện tại.
- Ngày phát hiện đầu tiên và ngày được xác nhận.
- SLA/remediation deadline.
- Mô tả impact, exploitability và asset/environment bị ảnh hưởng.
- Trạng thái xử lý, ticket/reference và kế hoạch sửa.
- Exception ID, approver, lý do và ngày hết hạn nếu được chấp nhận.
- Biện pháp giảm thiểu tạm thời và điều kiện xem xét lại.

### Không biến backlog thành miễn trừ vô thời hạn

Các điều kiện có thể làm finding cũ chặn gate:

- Quá remediation SLA.
- Severity hoặc exploitability tăng.
- Có exploit công khai hoặc threat intelligence mới.
- Finding xuất hiện trên asset/environment nhạy cảm hơn.
- Exception hết hạn, owner rời nhóm hoặc điều kiện giảm thiểu không còn.
- Finding được mở lại sau khi từng xác nhận fixed.
- Policy mới cấm loại package, license hoặc cấu hình đó.

Nếu tổ chức cho phép một finding cũ tiếp tục trong một số môi trường, phải giới hạn scope. Một exception cho staging không tự động cho phép production.

## 10. SLA và ưu tiên xử lý backlog

SLA nên dựa trên mức rủi ro, không chỉ số lượng findings. Thời hạn cần được phê duyệt theo chuẩn tổ chức và có cơ chế escalation.

Ví dụ khung tham khảo:

| Mức rủi ro | Hành động | Ví dụ thời hạn mục tiêu |
|---|---|---|
| Critical/actively exploited | Chặn phát hành, cô lập/mitigate và xử lý khẩn cấp | Ngay lập tức hoặc trong vài ngày theo incident policy |
| High | Gán owner, ưu tiên sửa và theo dõi hàng ngày | Vài ngày đến vài tuần |
| Medium | Đưa vào sprint, theo dõi tuổi backlog | Một đến hai chu kỳ sprint |
| Low | Gom xử lý theo kế hoạch và kiểm tra định kỳ | Theo quý hoặc chuẩn nội bộ |

Các mốc trên chỉ là ví dụ để thiết kế quy trình; phải thay bằng SLA được tổ chức phê duyệt. Không để một con số chung áp dụng cho mọi asset. Finding đã được khai thác thực tế cần quy trình incident response, không chỉ ticket backlog.

### Age không thay thế risk

Finding tồn tại lâu không có nghĩa ít nguy hiểm. Age là một tín hiệu quản trị để escalation. Risk còn phụ thuộc exploitability, exposure, dữ liệu, privilege, compensating controls và khả năng tác động.

## 11. Xử lý false positive và exception

False positive là kết quả không phản ánh vấn đề thực tế trong context đã kiểm tra. Exception là quyết định chấp nhận một rủi ro có thật hoặc chưa thể xử lý ngay. Hai trường hợp cần quy trình khác nhau.

**False positive** cần bằng chứng kỹ thuật: đường dữ liệu không thể tới sink, code path không được gọi, dependency không được sử dụng, resource không tồn tại hoặc scanner hiểu sai ngữ cảnh. Ghi rule ID, fingerprint, phạm vi, lý do và reviewer. Không dùng nhãn false positive chỉ để làm giảm số lượng gate failure.

**Risk acceptance** cần nêu rủi ro còn lại, impact, biện pháp giảm thiểu, owner, approver và expiry. Ví dụ, package chưa thể nâng cấp vì tương thích nhưng đã được cô lập khỏi input không tin cậy. Exception cần được rà soát lại khi package, kiến trúc hoặc môi trường thay đổi.

### Suppression phải có scope và thời hạn

- Suppress đúng fingerprint hoặc tài nguyên, không tắt toàn bộ rule/repository.
- Ghi lý do và ticket tham chiếu.
- Có owner và người phê duyệt phù hợp.
- Có ngày hết hạn hoặc điều kiện tự động mở lại.
- Không cho pull request tự thêm suppression cho chính finding mà không review độc lập.
- Theo dõi suppression drift và exception không còn hợp lệ.

Suppression không xóa lịch sử finding. Report nên giữ trạng thái và quyết định suppression để kiểm toán.

## 12. Không để baseline poisoning

Baseline poisoning xảy ra khi finding mới bị đưa vào baseline như thể đã tồn tại, hoặc baseline bị sửa để xóa findings trước khi gate so sánh. Đây là cách bypass phổ biến nếu pipeline tin artifact do chính PR tạo.

Các biện pháp:

- Chỉ baseline từ branch/release được bảo vệ và pipeline có identity đáng tin.
- Lưu baseline như artifact/evidence bất biến, gắn commit SHA, scanner/policy version và thời gian.
- Bảo vệ quyền ghi baseline bằng role riêng; PR không được cập nhật baseline trusted.
- Yêu cầu review độc lập khi baseline thay đổi, đặc biệt khi số findings giảm đột ngột.
- Ghi diff giữa baseline cũ và mới, gồm findings được thêm, xóa, suppress hoặc đổi fingerprint.
- Không tự động cập nhật baseline chỉ vì job scan thành công.
- Kiểm tra coverage và scanner completion trước khi chấp nhận baseline mới.
- Có khả năng khôi phục baseline trước và audit người phê duyệt.

### Tín hiệu baseline bị thay đổi bất thường

- Findings giảm mạnh nhưng source không thay đổi tương ứng.
- Nhiều finding chuyển từ NEW sang EXISTING sau một PR duy nhất.
- Scanner scope bị thu hẹp, rule bị tắt hoặc path bị exclude.
- Baseline được tạo từ fork/branch không được bảo vệ.
- Fingerprint version thay đổi mà không có migration plan.
- Báo cáo thiếu phần scan hoặc có trạng thái partial/incomplete.

Nếu baseline nghi bị đầu độc, dừng việc phân loại dựa trên nó, khôi phục bản tin cậy và chạy full scan độc lập.

## 13. Theo dõi trạng thái finding qua vòng đời

Finding cần có lifecycle để biết khi nào xuất hiện, được xử lý, tái phát hoặc được chấp nhận.

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> OPEN: triage xác nhận
    OPEN --> ACCEPTED: exception được duyệt
    OPEN --> FIXED: sửa và xác minh
    ACCEPTED --> OPEN: exception hết hạn hoặc điều kiện đổi
    FIXED --> REOPENED: xuất hiện lại
    REOPENED --> OPEN: triage
    REOPENED --> FIXED: sửa và xác minh lại
    OPEN --> OPEN: vẫn tồn tại, theo dõi SLA
```

Trạng thái `EXISTING` có thể là phân loại tương đối so với baseline, còn `OPEN/ACCEPTED/FIXED` là trạng thái vòng đời. Nên lưu hai chiều riêng thay vì dùng một field cho cả hai. Nhờ vậy, finding có thể là `EXISTING + OPEN`, `NEW + OPEN`, hoặc `EXISTING + ACCEPTED` mà không làm mất thông tin.

### Khi nào được đánh dấu fixed?

Không đánh dấu fixed chỉ vì scanner không còn trả finding. Trước tiên xác minh:

- Scan hoàn tất và coverage tương đương hoặc tốt hơn baseline.
- File/resource/package vẫn nằm trong scope quét.
- Rule không bị disable hoặc suppression mới.
- Fingerprint không thay đổi chỉ vì refactor/rename.
- Dependency/image đã thực sự được cập nhật hoặc loại bỏ.
- Test hoặc kiểm tra xác minh remediation đã đạt.

Nếu không chắc chắn, dùng trạng thái `NOT_OBSERVED/UNCONFIRMED` hoặc yêu cầu triage thay vì đóng finding tự động.

## 14. Áp dụng theo từng loại scanner

Baseline và fingerprint khác nhau theo loại finding. Không nên dùng một thuật toán duy nhất cho SAST, SCA, secret, IaC và image scanning.

| Loại scan | Định danh so sánh phù hợp | Điểm cần lưu ý |
|---|---|---|
| SAST | Rule ID, code fingerprint, symbol, normalized path | Line number thay đổi khi refactor; cần xử lý rename và code movement |
| Secret scan | Secret type, location, safe fingerprint | Không lưu giá trị secret; secret đã lộ cần revoke kể cả khi finding cũ |
| SCA | Package URL/PURL, version, advisory/CVE, dependency path | Advisory DB đổi có thể tạo newly disclosed finding |
| Container | Image digest, package identity, layer/platform, CVE | Tag mutable và multi-arch manifest cần xử lý riêng |
| IaC | Rule ID, resource address, module/path, config fingerprint | Module/version/environment thay đổi có thể ảnh hưởng kết quả |
| License | Package identity, license expression, policy version | Policy hoặc danh mục license cấm có thể thay đổi |
| DAST/API | Endpoint, parameter, vulnerability class, environment | Test data, deployment version và trạng thái dịch vụ ảnh hưởng kết quả |
| Cloud posture | Account/project, resource ID, control ID | Resource có thể được tạo/xóa/đổi cấu hình ngoài source control |

### SAST

Một finding SAST có thể thay line number sau khi thêm code phía trên. Matcher nên dùng code fingerprint, rule, symbol và path normalization. Khi method được chuyển sang file khác, cần rename/copy mapping hoặc triage. Nếu rule engine thay đổi, ghi rõ đó là scanner/rule change và chạy baseline migration khi cần.

### SCA

Dependency graph cần được resolve từ lockfile và registry thực tế. Một package có thể đã tồn tại trong baseline nhưng CVE mới công bố sau đó; phân loại là newly disclosed. Nếu PR thêm package hoặc nâng version sang bản dễ bị khai thác, đó là introduced finding. Dependency path giúp xác định package trực tiếp hay bắc cầu và khả năng remediation.

### Secret scanning

Secret có thể xuất hiện trong commit history, branch, generated file hoặc config. Không lưu giá trị secret trong baseline. Khi một secret vẫn còn hiệu lực, xử lý như incident/credential exposure; việc finding đã tồn tại không làm credential an toàn hơn. Nếu secret đã revoke và được xóa khỏi mọi nơi cần thiết, đóng finding sau khi xác minh theo policy.

### Container và IaC

Với container, so sánh theo image digest và package identity, không theo tag. Với IaC, finding có thể liên quan resource address hoặc cấu hình module; khi resource được tạo ở cloud nhưng không còn trong repo, cần đối chiếu runtime inventory để tránh coi là fixed chỉ vì file biến mất.

## 15. Thiết kế dữ liệu finding và baseline

Một schema chuẩn hóa giúp scanner khác nhau có thể được so sánh nhất quán. Ví dụ cấu trúc mô tả:

```yaml
finding:
  fingerprint: "<STABLE_FINGERPRINT>"
  fingerprint_version: 2
  scanner: "dependency-scanner"
  scanner_version: "<VERSION>"
  rule_or_advisory: "CVE-20XX-XXXXX"
  category: "sca"
  resource: "pkg:npm/example-library@1.2.3"
  severity: "high"
  first_seen_at: "<UTC_TIMESTAMP>"
  last_seen_at: "<UTC_TIMESTAMP>"
  source_commit: "<COMMIT_SHA>"
  artifact_digest: "sha256:<DIGEST>"
  baseline_id: "<BASELINE_ID>"
  introduction_state: "NEWLY_DISCLOSED"
  lifecycle_state: "OPEN"
  owner: "team-payments"
  remediation_due: "<DATE>"
```

Đây là schema minh họa, không phải định dạng chuẩn của scanner. Cần xác định field bắt buộc, kiểu dữ liệu, timezone, enum và version. Không lưu secret value hoặc dữ liệu cá nhân không cần thiết. `first_seen_at` là thời điểm hệ thống quan sát lần đầu, không nhất thiết là thời điểm lỗ hổng được đưa vào source.

### Giữ dữ liệu gốc và dữ liệu chuẩn hóa

Lưu report gốc của scanner để điều tra và lưu normalized finding để so sánh. Khi chuẩn hóa, ghi phiên bản adapter/mapping. Không sửa report gốc để làm cho nó khớp baseline. Nếu scanner thay schema, chuyển đổi bằng adapter versioned và kiểm thử kết quả migration.

## 16. Quy trình xử lý một pull request

Một luồng PR có thể triển khai theo các bước:

1. Xác định base SHA, head SHA và merge result (nếu có).
2. Lấy baseline đã xác minh từ branch đích hoặc baseline snapshot tương ứng.
3. Chạy scanner trên source/dependency/config hiện tại với scope đầy đủ theo policy.
4. Chuẩn hóa findings bằng fingerprint version đã chọn.
5. So sánh current findings với baseline và lifecycle database.
6. Phân loại NEW, EXISTING, FIXED, REOPENED, CHANGED và NEWLY_DISCLOSED.
7. Áp dụng policy cho new/actionable findings, backlog SLA và exception còn hiệu lực.
8. Xuất report có summary, finding IDs, source/baseline IDs và policy version.
9. Required check thành công chỉ khi scanner hoàn tất và gate policy pass.
10. Cập nhật trạng thái/ticket/baseline qua workflow có quyền riêng sau khi review.

Không để PR tự ghi baseline trusted. Nếu PR có thay đổi rule, scanner config hoặc suppression, yêu cầu review owner của policy và có thể chạy full scan trên môi trường được kiểm soát.

## 17. Ví dụ policy-as-code cho new findings và backlog

Policy nên tách rõ quy tắc phân loại và quy tắc quyết định. Ví dụ:

```yaml
security_gate:
  baseline:
    source: protected-target-branch
    require_commit_sha: true
    require_complete_scan: true
    allow_pull_request_writer: false

  new_findings:
    block_severities:
      - critical
      - high
    block_secret_exposure: true
    block_prohibited_license: true
    require_triage_for_medium: true

  existing_findings:
    enforce_remediation_sla: true
    block_if_overdue: true
    block_if_exploited: true
    block_if_severity_increased: true

  exceptions:
    require_owner: true
    require_approver: true
    require_reason: true
    require_expiry: true

  baseline_update:
    require_security_owner_review: true
    require_change_report: true
```

Đây là cấu hình minh họa; parser và policy engine của tổ chức cần định nghĩa semantics chính xác. `protected-target-branch` phải ánh xạ tới snapshot bất biến, không phải đọc một branch mutable tại thời điểm bất kỳ mà không ghi SHA. Threshold phải phù hợp asset, môi trường và SLA được phê duyệt.

### Pseudocode phân loại

```python
def classify(current, baseline, lifecycle):
    if current.fingerprint not in baseline:
        if lifecycle.was_fixed(current.fingerprint):
            return "REOPENED"
        if lifecycle.is_newly_disclosed(current):
            return "NEWLY_DISCLOSED"
        return "NEW"

    previous = baseline[current.fingerprint]
    if current.risk_changed_from(previous):
        return "CHANGED"
    return "EXISTING"

def gate_decision(finding, policy, now):
    if finding.is_secret_exposure and finding.credential_active:
        return "BLOCK"
    if finding.severity in policy.block_severities and finding.is_actionable:
        return "BLOCK"
    if finding.lifecycle_state == "EXISTING":
        if finding.is_exploited or finding.is_overdue(now):
            return "BLOCK"
    if finding.exception_is_valid(now) and finding.within_exception_scope:
        return "ALLOW_WITH_TRACKING"
    return "ALLOW_OR_TRIAGE"
```

Pseudocode mô tả ý tưởng, không phải implementation production. Hệ thống thật phải xác minh fingerprint, trạng thái lifecycle, exception và thời gian từ nguồn dữ liệu có thẩm quyền. Đặc biệt, không tin `credential_active`, `is_exploited` hoặc `exception_is_valid` nếu chúng chỉ là field do scanner hoặc pull request tự khai báo.

## 18. Ví dụ tích hợp với CI

Một workflow có thể chạy scanner, so sánh với baseline và xuất gate result. Các lệnh `scan`, `compare` và `evaluate` dưới đây là script nội bộ minh họa; cần triển khai bằng scanner, API và policy engine của tổ chức.

```yaml
name: security-delta-gate

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  security-delta:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          fetch-depth: 0

      - name: Resolve source and baseline revisions
        run: ./ci/resolve-security-revisions.sh

      - name: Run current security scans
        run: ./ci/security-scan.sh --output current-findings.json

      - name: Retrieve verified baseline
        run: ./ci/fetch-baseline.sh --output baseline-findings.json

      - name: Compare findings
        run: ./ci/compare-findings.sh baseline-findings.json current-findings.json --output delta.json

      - name: Evaluate gate policy
        run: ./ci/evaluate-security-gate.sh delta.json --policy policy/security-gate.yml

      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@<FULL_COMMIT_SHA>
        with:
          name: security-delta-${{ github.run_id }}
          path: |
            current-findings.json
            delta.json
```

Các action SHA là placeholder phải thay bằng commit SHA đã xác minh. Ví dụ không cho PR ghi baseline; bước fetch cần xác minh chữ ký/nguồn và chọn đúng base SHA. Upload report sau khi gate fail giúp điều tra nhưng artifact phải có retention/access control phù hợp và không chứa secret. Trong thực tế, có thể dùng `always()` cho thu thập báo cáo; không dùng nó để biến gate fail thành pass.

### Bảo vệ baseline update

Baseline update nên nằm trong workflow riêng chỉ chạy sau merge vào branch được bảo vệ, hoặc thao tác có approval của security owner. Workflow đó phải:

- Chạy full scan thành công và xác minh coverage.
- Tạo diff baseline cũ/mới.
- Giữ lại findings chưa xử lý và exception metadata.
- Yêu cầu review khi finding bị xóa, suppress hoặc fingerprint thay đổi hàng loạt.
- Ghi commit SHA, scanner/rule/database version và policy version.
- Ký hoặc lưu snapshot trong kho có access control và audit.

Không tự động thay baseline bằng output của PR vừa merge mà không triage. Nếu làm vậy, finding mới có thể ngay lập tức biến thành existing và không còn bị gate chặn.

## 19. Xử lý trường hợp baseline thiếu hoặc không đáng tin

Nếu baseline không tồn tại, bị lỗi, không xác minh được hoặc scanner coverage không tương đương, pipeline không nên tự động coi mọi finding là existing.

Các lựa chọn an toàn:

- Chạy full scan và áp dụng policy strict cho findings hiện tại.
- Dùng baseline fallback đã được phê duyệt, ghi rõ source SHA và tuổi của baseline.
- Chặn release/deploy cho tới khi baseline được tái tạo nếu mức rủi ro yêu cầu.
- Cho phép PR check ở chế độ report-only có thời hạn, nhưng không cấp quyền publish/deploy và phải có owner/approval.
- Ghi trạng thái `BASELINE_UNAVAILABLE` rõ ràng; không biến thành `PASS`.

### Baseline quá cũ

Baseline cũ có thể bỏ sót findings đã được phát hiện từ lâu nhưng chưa được scan. Đặt freshness requirement cho baseline và chạy full scan định kỳ. Nếu baseline cũ hơn policy, tạo baseline mới qua review; không chỉ kéo dài TTL để tránh gate failure.

### Scanner coverage không tương đương

Nếu scanner hiện tại không quét một thư mục hoặc ngôn ngữ đã có trong baseline, việc finding biến mất không phải bằng chứng fixed. So sánh phải kiểm tra coverage metadata; thiếu coverage thì trạng thái finding là `UNKNOWN/UNCONFIRMED`, không phải `FIXED`.

## 20. Backlog burn-down và báo cáo quản trị

Phân biệt new với existing cho phép nhóm vừa giữ gate có hiệu lực vừa giảm backlog theo kế hoạch. Dashboard nên thể hiện:

- Số findings mới theo severity/category/team.
- Số findings newly disclosed hoặc risk-changed.
- Backlog hiện tại theo age, SLA và owner.
- Findings đã fixed và reopened.
- Findings accepted/suppressed cùng ngày hết hạn.
- Tỷ lệ finding quá SLA và số lượng đang bị khai thác.
- Xu hướng theo repository, service, release và môi trường.
- Coverage scanner, baseline freshness và tỷ lệ scan incomplete.

Không chỉ đo tổng số findings giảm. Backlog có thể giảm giả tạo do scanner bị tắt, scope bị thu hẹp, fingerprint đổi hoặc baseline bị cập nhật không kiểm soát. Dashboard cần hiển thị số finding bị suppress, mất coverage và trạng thái unknown để tránh khuyến khích làm đẹp số liệu.

### Chỉ số chất lượng phân loại

- Tỷ lệ findings được match với baseline ổn định.
- Tỷ lệ `UNMATCHED` cần triage.
- Tỷ lệ false positive được xác nhận qua review.
- Số findings bị phân loại new do scanner migration.
- Số findings bị reopen sau khi đánh dấu fixed.
- Số exception hết hạn nhưng vẫn còn hiệu lực trong pipeline.
- Thời gian từ finding mới tới owner assignment và remediation.

## 21. Kiểm thử baseline và gate

Trước khi đưa gate vào required status, cần kiểm thử cả đường cho phép và đường từ chối.

| Tình huống | Phân loại mong đợi | Quyết định mẫu |
|---|---|---|
| Finding xuất hiện lần đầu trong PR | NEW | Chặn theo severity/policy |
| Finding có trong baseline và vẫn còn | EXISTING | Theo dõi SLA; có thể chặn nếu quá hạn/rủi ro cao |
| Finding có trong baseline và đã được sửa | FIXED | Đóng sau khi coverage xác nhận |
| Finding fixed xuất hiện lại | REOPENED | Chặn hoặc triage như finding mới |
| CVE mới công bố cho dependency cũ | NEWLY_DISCLOSED | Đánh giá theo risk hiện tại; có thể chặn |
| Severity tăng do exploit mới | CHANGED | Đánh giá lại và áp dụng gate mới |
| Line number thay đổi nhưng code fingerprint giống | EXISTING | Không tạo finding mới giả |
| Finding chuyển file do rename | EXISTING hoặc UNMATCHED | Dùng rename/code mapping; triage nếu không chắc |
| Scanner version đổi và fingerprint thay đổi hàng loạt | MIGRATION/UNMATCHED | Không tự coi tất cả là NEW hoặc FIXED |
| Baseline được tạo từ PR không tin cậy | BASELINE_UNTRUSTED | Từ chối baseline |
| Baseline thiếu hoặc scan incomplete | BASELINE_UNAVAILABLE/INCOMPLETE | Không pass gate mặc định |
| Exception hết hạn | EXPIRED_EXCEPTION | Đánh giá lại; có thể chặn |
| Secret đã revoke nhưng finding vẫn xuất hiện trong history | EXISTING/REMEDIATION_PENDING | Xác minh revoke và xử lý lịch sử theo policy |

### Kiểm thử fingerprint

- Thêm dòng trước finding; fingerprint không nên đổi chỉ vì line number.
- Rename file hoặc move function; kiểm tra matcher và trạng thái `UNMATCHED`.
- Tạo hai lỗi cùng rule trong cùng file; bảo đảm không gộp nhầm.
- Thay package version hoặc dependency path; xác nhận PURL/version được xét.
- Thay scanner/rule version; kiểm tra migration và mapping.
- Xóa finding rồi thêm lại; xác nhận trạng thái reopened được nhận diện.

### Kiểm thử baseline integrity

- Thử dùng baseline do fork/PR tạo; phải bị từ chối.
- Thử sửa baseline artifact; chữ ký/digest phải không hợp lệ.
- Thử cập nhật baseline khi không có security approval; phải bị chặn.
- Thử xóa hàng loạt findings khỏi baseline; cần cảnh báo/review.
- Thử baseline cũ hoặc scan partial; phải trả trạng thái không hợp lệ.

## 22. Audit và bằng chứng quyết định gate

Mỗi quyết định cần có thể giải thích được: finding nào được coi là mới, finding nào là tồn đọng, baseline nào được dùng và policy nào quyết định kết quả.

Audit record nên có:

- Repository ID/URI, base SHA, head SHA, merge SHA và invocation ID.
- Baseline ID, digest, source revision, scanner/rule/database version và thời điểm tạo.
- Current scan ID, coverage, scanner identity và kết quả hoàn tất.
- Fingerprint version, finding IDs và trạng thái phân loại.
- Severity, exploitability, asset/environment và SLA.
- Exception ID, approver, scope, reason và expiry.
- Policy version/digest và từng điều kiện pass/fail.
- Gate result, người override nếu có và lý do.
- Baseline update diff, reviewer và thời điểm phê duyệt.

Không ghi giá trị secret hoặc dữ liệu nhạy cảm trong finding record. Bảo vệ audit log và baseline snapshot khỏi sửa/xóa trái phép. Giữ liên kết tới report gốc để điều tra; normalized finding không nên là bản sao duy nhất.

### Override có kiểm soát

Nếu có quy trình override khẩn cấp, ghi rõ ai phê duyệt, artifact/source nào, môi trường nào, lý do, rủi ro còn lại và hạn hết hiệu lực. Override phải tạo audit event riêng; không sửa kết quả scanner hoặc baseline để giả lập pass.

## 23. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi mọi finding trong baseline là an toàn | Backlog critical tồn tại vô thời hạn | Áp dụng SLA, exploitability và policy hiện hành |
| Cập nhật baseline tự động sau mọi PR | Finding mới được hấp thụ thành existing | Chỉ update qua workflow trusted và review |
| Baseline từ branch/fork không bảo vệ | Baseline poisoning | Xác minh source, signer và quyền writer |
| Fingerprint chỉ dùng line number | Refactor tạo nhiều finding mới giả | Dùng stable ID/code/resource fingerprint |
| Fingerprint quá rộng | Hai vấn đề khác nhau bị gộp | Kết hợp rule, resource, code/package identity |
| So sánh scanner khác version không có migration | New/fixed sai lệch hàng loạt | Version hóa scanner/rule/fingerprint và migration |
| Không xét advisory database mới | CVE mới bị ẩn trong backlog | Reassessment với threat data hiện tại |
| Coi finding biến mất là fixed | Có thể do scan scope bị thu hẹp | Xác minh coverage và remediation |
| Suppression không expiry | Rủi ro bị che lâu dài | Owner, approver, reason và expiry |
| Chỉ chặn findings trong diff | Bỏ sót dependency/IaC/flow thay đổi gián tiếp | Kết hợp full scan và category-specific analysis |
| Baseline thiếu vẫn pass | Gate mất khả năng phân loại | Trạng thái unavailable và fail/report-only có kiểm soát |
| Dashboard chỉ đếm tổng findings | Không thấy new/reopened/overdue | Báo cáo theo trạng thái, age, risk và coverage |

## 24. Checklist thiết kế security gate

- [ ] Baseline lấy từ source revision được bảo vệ và có commit SHA bất biến.
- [ ] Baseline ghi scanner, rule, database, scope, fingerprint version và thời điểm.
- [ ] Baseline được bảo vệ bằng access control/chữ ký; PR không thể ghi trusted baseline.
- [ ] Current scan hoàn tất và coverage đáp ứng policy trước khi so sánh.
- [ ] Fingerprint ổn định, không phụ thuộc duy nhất vào line number.
- [ ] Có trạng thái NEW, EXISTING, FIXED, REOPENED, CHANGED và NEWLY_DISCLOSED.
- [ ] Phân biệt nguồn xuất hiện với trạng thái lifecycle.
- [ ] Finding mới/actionable được đánh giá theo severity, exploitability và asset context.
- [ ] Backlog có owner, SLA, remediation plan và escalation.
- [ ] Finding cũ quá hạn, bị khai thác hoặc tăng severity vẫn có thể chặn gate.
- [ ] False positive và risk acceptance có review, scope và expiry.
- [ ] Baseline update có diff, security owner review và audit.
- [ ] Scanner/rule/database migration không tự biến findings thành existing hoặc fixed.
- [ ] Baseline unavailable/incomplete không tự động pass.
- [ ] Test cover fingerprint, rename, reopen, advisory mới, poisoning và exception expiry.
- [ ] Gate decision lưu baseline ID, source SHA, policy version và finding classification.

## 25. Câu hỏi tự đánh giá

1. Baseline hiện tại được tạo từ commit và workflow nào; ai có quyền cập nhật?
2. Pull request có thể thay baseline hoặc suppression để làm finding mới thành tồn đọng không?
3. Fingerprint có giữ ổn định khi line number thay đổi hoặc file được rename không?
4. Pipeline phân biệt finding do code/dependency mới với vulnerability vừa được công bố như thế nào?
5. Scanner/database/policy update có làm thay đổi kết quả so sánh và được ghi nhận ra sao?
6. Finding cũ nào vẫn phải chặn do severity, exploitability hoặc SLA?
7. Làm sao chứng minh finding biến mất vì đã sửa chứ không phải scanner bỏ qua scope?
8. Exception có owner, approver, scope và expiry không?
9. Khi baseline thiếu, lỗi hoặc bị nghi poisoning, gate xử lý thế nào?
10. Audit có giải thích được vì sao một finding được coi là new, existing, fixed hoặc reopened không?

Phân biệt phát hiện mới với tồn đọng đã có giúp security gate tập trung vào thay đổi rủi ro mà vẫn giữ trách nhiệm xử lý backlog. Khi baseline có nguồn gốc tin cậy, fingerprint ổn định, trạng thái lifecycle rõ ràng và policy vẫn đánh giá severity/SLA hiện tại, pipeline có thể chặn vấn đề mới mà không biến tồn đọng thành ngoại lệ vĩnh viễn.
