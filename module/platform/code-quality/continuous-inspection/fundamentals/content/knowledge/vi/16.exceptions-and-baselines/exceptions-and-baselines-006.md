# Kiểm tra ngoại lệ hết hạn hoặc không còn tương ứng với mã

Trong continuous inspection, nhóm đôi khi cần tạo ngoại lệ để xử lý một finding chưa thể sửa ngay, đánh dấu một cảnh báo không áp dụng trong ngữ cảnh cụ thể hoặc duy trì một baseline cho các vấn đề đã tồn tại. Ngoại lệ giúp quy trình phát triển tiếp tục có kiểm soát, nhưng chỉ có giá trị khi nó còn đúng với finding, mã nguồn, cấu hình và điều kiện đã được phê duyệt.

Theo thời gian, mã có thể được sửa, di chuyển, xóa hoặc thay đổi hành vi; rule và scanner cũng có thể được cập nhật. Một ngoại lệ từng hợp lý có thể hết hạn, trỏ tới vị trí không còn tồn tại hoặc vô tình che một finding mới. Vì vậy, nhóm cần rà soát định kỳ và theo sự kiện để xác định ngoại lệ nào còn hiệu lực, ngoại lệ nào phải gia hạn có phê duyệt, và ngoại lệ nào cần thu hồi.

## 1. Ngoại lệ và baseline khác nhau như thế nào?

**Ngoại lệ (exception)** là quyết định cho phép một finding hoặc một phạm vi cụ thể được xử lý khác với chính sách thông thường. Ví dụ: chấp nhận rủi ro trong một thời hạn, xác nhận false positive hoặc tạm miễn một điều kiện theo phê duyệt.

**Baseline** là mốc hoặc tập vấn đề đã biết dùng để so sánh kết quả phân tích hiện tại. Baseline có thể giúp phân biệt finding tồn tại từ trước với finding mới, hoặc giữ lại trạng thái ban đầu để theo dõi tiến triển. Baseline không tự chứng minh các finding cũ an toàn và cũng không thay thế quyết định chấp nhận rủi ro.

| Cơ chế | Mục đích | Điều cần kiểm tra |
| --- | --- | --- |
| False-positive decision | Xác nhận finding không áp dụng trong ngữ cảnh đã đánh giá. | Bằng chứng vẫn đúng với code path, revision và điều kiện hiện tại. |
| Accepted-risk exception | Chấp nhận rủi ro còn tồn tại theo phạm vi và thời hạn. | Rủi ro, biện pháp giảm thiểu, người phê duyệt và thời hạn còn hợp lệ. |
| Suppression | Bỏ qua finding theo rule, vị trí hoặc phạm vi được cấu hình. | Phạm vi suppression có còn hẹp và không che mã mới không. |
| Baseline/existing issue set | Ghi nhận vấn đề đã tồn tại để so sánh với kết quả mới. | Mốc tham chiếu, tập issue và cách phân loại new/existing còn chính xác. |
| Temporary waiver | Miễn một điều kiện trong một khoảng thời gian hoặc tình huống cụ thể. | Điều kiện kết thúc, người sở hữu và cơ chế tự hết hiệu lực. |

Tên gọi và khả năng thực thi khác nhau giữa các scanner. Có công cụ lưu false positive hoặc accepted state trên server; có công cụ dùng annotation, file cấu hình, ignore pattern hoặc baseline report. Nhóm phải xác định cơ chế thực tế và nơi lưu quyết định.

## 2. Vì sao ngoại lệ có thể trở nên lỗi thời?

Ngoại lệ được tạo tại một thời điểm dựa trên bằng chứng của thời điểm đó. Khi một yếu tố nền thay đổi, kết luận cũ có thể không còn đúng.

Các nguyên nhân thường gặp:

- **Mã đã thay đổi:** finding được sửa, method được viết lại hoặc đường dữ liệu đã khác.
- **Mã đã di chuyển:** file hoặc symbol đổi tên, vị trí dòng thay đổi; ngoại lệ dựa trên vị trí cũ không còn trỏ đúng đối tượng.
- **Mã đã bị xóa:** finding gốc không còn tồn tại nhưng suppression hoặc waiver vẫn còn.
- **Hành vi đã thay đổi:** validation, quyền truy cập, cấu hình hoặc cách gọi API đã đổi, làm thay đổi điều kiện rủi ro.
- **Rule thay đổi:** rule ID, logic phát hiện, severity hoặc phạm vi hỗ trợ được cập nhật.
- **Scanner thay đổi:** engine mới phát hiện thêm đường đi hoặc tạo lại finding với định danh khác.
- **Dependency thay đổi:** package, phiên bản, đường phụ thuộc hoặc artifact đã được cập nhật.
- **Baseline thay đổi:** nhánh tham chiếu, merge base hoặc định nghĩa mã mới không còn giống lúc tạo ngoại lệ.
- **Biện pháp giảm thiểu không còn:** endpoint được mở lại, quyền được mở rộng hoặc cấu hình bảo vệ bị gỡ.
- **Thời hạn đã qua:** ngày hết hạn hoặc ngày review đã đến nhưng chưa có quyết định mới.

Ngoại lệ cũ không nên tự động được áp dụng cho mọi finding xuất hiện ở cùng dòng hoặc cùng file. Một thay đổi mới có thể tạo ra vấn đề khác tại đúng vị trí cũ.

## 3. Những chiều cần xác minh khi rà soát ngoại lệ

Một ngoại lệ còn hợp lệ khi quyết định ban đầu vẫn áp dụng cho đúng đối tượng, điều kiện và thời gian. Việc rà soát nên kiểm tra nhiều chiều, không chỉ nhìn ngày hết hạn.

| Chiều kiểm tra | Câu hỏi cần trả lời | Dấu hiệu cần hành động |
| --- | --- | --- |
| Finding identity | Finding hiện tại có phải đúng finding đã được miễn không? | Rule hoặc issue key khác; finding mới cùng vị trí. |
| Code identity | File, symbol, method hoặc dependency có còn tương ứng không? | File bị xóa/đổi tên, method thay thế hoặc package đã đổi phiên bản. |
| Code behavior | Điều kiện và đường thực thi có còn như lúc đánh giá? | Validation, quyền, source/sink hoặc cấu hình đã thay đổi. |
| Scope | Ngoại lệ có còn giới hạn đúng module, branch, environment và revision không? | Pattern rộng hơn dự kiến hoặc được kế thừa sang nhánh khác. |
| Evidence | Bằng chứng hỗ trợ quyết định còn mới và đầy đủ không? | Test, code path, advisory hoặc tài liệu đã lỗi thời. |
| Mitigation | Biện pháp giảm thiểu còn được triển khai và giám sát không? | Control bị tắt, hết hiệu lực hoặc không còn bao phủ đường rủi ro. |
| Approval | Người phê duyệt còn có thẩm quyền và quyết định có đúng policy không? | Thiếu phê duyệt, thay đổi risk owner hoặc policy. |
| Time | Ngoại lệ còn trong thời hạn không? | Expiry/review date đã tới hoặc sắp tới. |
| Baseline | Mốc so sánh và phân loại new/existing còn chính xác không? | Base branch, merge base hoặc baseline snapshot thay đổi. |

Kết quả review nên được ghi rõ là còn hiệu lực, cần gia hạn, cần điều tra, đã được xử lý hoặc phải thu hồi. Trạng thái “chưa xem xét” không nên được hiểu là “đã gia hạn”.

## 4. Xác định ngoại lệ còn tương ứng với mã hiện tại

Đây là bước quan trọng để tránh một ngoại lệ cũ che finding mới hoặc tiếp tục tồn tại sau khi mã gốc biến mất.

### 4.1. Ưu tiên định danh finding ổn định

Nếu scanner cung cấp issue key hoặc finding ID ổn định qua các lần phân tích, hãy dùng định danh đó để tìm đối tượng hiện tại. Tuy nhiên, không phải công cụ nào cũng giữ nguyên ID khi rule, project key hoặc cấu trúc mã thay đổi. ID cần được đối chiếu với metadata khác.

Một bộ thông tin đối chiếu có thể gồm:

- Project/module và repository.
- Rule ID, loại issue và phiên bản rule.
- File path và symbol/method liên quan.
- Vị trí hoặc đoạn code được đánh dấu.
- Commit tạo finding và commit gần nhất được xác minh.
- Code flow hoặc dependency path.
- Finding fingerprint do scanner cung cấp, nếu có.

### 4.2. Không chỉ dựa vào số dòng

Line number là định danh yếu vì có thể thay đổi khi thêm comment, format hoặc di chuyển code. Nếu ngoại lệ chỉ ghi PaymentService.java:120, một lần refactor có thể khiến nó trỏ tới câu lệnh khác.

Để xác định đúng đối tượng, nên kết hợp:

1. Rule ID và finding key.
2. Đường dẫn file và symbol/method.
3. Đoạn code hoặc cấu trúc AST có liên quan.
4. Commit hoặc revision đã được phê duyệt.
5. Source/sink hoặc dependency path nếu finding dựa trên luồng dữ liệu.

Một số nền tảng có fingerprint tự tạo; hãy hiểu cách nền tảng tính fingerprint và giới hạn của nó. Không tự tạo hash đơn giản rồi coi đó là định danh chuẩn nếu chưa xác minh cách xử lý thay đổi format, refactor hoặc code generation.

### 4.3. Kiểm tra trường hợp mã bị di chuyển hoặc viết lại

Nếu file hoặc method đã đổi tên, cần xác định finding có được chuyển theo code sang vị trí mới hay không. Có thể dùng lịch sử Git, symbol search, diff và call graph để truy vết. Sau đó đọc lại điều kiện rule trên mã hiện tại.

Không tự động chuyển ngoại lệ sang vị trí mới chỉ vì đoạn mã trông giống nhau. Hành vi có thể đã thay đổi, hoặc vị trí mới có đường gọi và mức exposure khác. Chuyển ngoại lệ cần một lần xác minh và lưu dấu vết mới.

### 4.4. Kiểm tra dependency finding

Với ngoại lệ liên quan dependency, đối chiếu:

- Package identity (hệ sinh thái, namespace, tên và định danh chuẩn nếu có).
- Phiên bản thực tế trong lockfile hoặc artifact.
- Direct/transitive dependency path.
- Advisory ID và dải phiên bản bị ảnh hưởng.
- Runtime/build scope và khả năng sử dụng chức năng bị ảnh hưởng.

Nếu package đã được nâng lên phiên bản đã vá, ngoại lệ có thể không còn cần thiết. Nếu package vẫn bị ảnh hưởng nhưng đường phụ thuộc đã đổi, cần đánh giá lại điều kiện rủi ro thay vì chỉ xóa ngoại lệ theo tên package.

## 5. Kiểm tra thời hạn và trạng thái hết hạn

Mọi ngoại lệ tạm thời nên có ngày hết hạn hoặc ngày xem xét lại. Hai mốc này có ý nghĩa khác nhau:

- **Expiry date:** sau thời điểm này, ngoại lệ không còn được coi là có hiệu lực theo chính sách.
- **Review date:** ngày người sở hữu phải đánh giá lại; ngoại lệ có thể còn hiệu lực trong lúc chờ review nếu policy cho phép.

Không nên dùng một trường ngày duy nhất cho cả hai ý nghĩa nếu hệ thống cần phân biệt chúng.

### 5.1. Trạng thái theo thời gian

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Active | Ngoại lệ còn trong thời hạn và đã được phê duyệt. | Theo dõi điều kiện và biện pháp giảm thiểu. |
| Due soon | Sắp tới ngày review hoặc expiry. | Nhắc owner chuẩn bị bằng chứng và quyết định tiếp theo. |
| Review overdue | Đã quá ngày review nhưng chưa có kết quả đánh giá. | Chuyển cho owner/risk owner; không tự gia hạn. |
| Expired | Đã quá expiry date theo policy. | Thu hồi waiver hoặc áp dụng lại chính sách mặc định. |
| Renewed | Đã đánh giá lại và được phê duyệt thời hạn mới. | Lưu quyết định, bằng chứng và expiry mới. |
| Revoked | Ngoại lệ bị thu hồi trước hạn do điều kiện thay đổi hoặc rủi ro tăng. | Khôi phục kiểm tra và xử lý finding theo policy. |
| Obsolete | Finding hoặc đối tượng gốc không còn tồn tại. | Xóa/đóng ngoại lệ theo cơ chế có audit trail. |

Trạng thái cụ thể phụ thuộc công cụ và quy trình nội bộ. Nếu scanner không có các trạng thái này, có thể theo dõi trong issue tracker hoặc hệ thống quản lý ngoại lệ, nhưng CI vẫn cần biết quyết định nào đang được áp dụng.

### 5.2. Điều gì xảy ra khi hết hạn?

Hết hạn không có nghĩa finding tự biến mất hoặc đã được sửa. Khi ngoại lệ hết hạn:

1. Hệ thống đánh dấu ngoại lệ hết hiệu lực hoặc yêu cầu review.
2. Finding trở lại quy trình xử lý thông thường theo policy.
3. Quality gate đánh giá finding theo cấu hình hiện hành.
4. Owner phải sửa, đề nghị gia hạn có phê duyệt mới hoặc cung cấp bằng chứng mới.
5. Lịch sử ngoại lệ và quyết định cũ vẫn được giữ để audit.

Không nên tự động chuyển ngoại lệ hết hạn thành false positive, accepted risk vô thời hạn hoặc trạng thái resolved. Nếu policy cho phép grace period, cần ghi rõ độ dài, người có quyền phê duyệt và cách CI xử lý trong giai đoạn đó.

### 5.3. Gia hạn cần là một quyết định mới

Gia hạn không nên chỉ đổi ngày. Owner cần xác nhận:

- Finding vẫn tồn tại và vẫn là đúng đối tượng.
- Lý do chưa sửa còn phù hợp.
- Exposure, impact và khả năng khai thác không tăng ngoài mức đã chấp nhận.
- Biện pháp giảm thiểu vẫn hoạt động.
- Có tiến triển hoặc kế hoạch cụ thể để xử lý.
- Người phê duyệt vẫn có thẩm quyền.

Nếu điều kiện đã thay đổi đáng kể, cần tạo đánh giá mới thay vì sao chép nguyên văn quyết định cũ.

## 6. Phát hiện ngoại lệ không còn tương ứng với mã

Rà soát có thể được thực hiện theo lịch và theo sự kiện. Rà soát theo lịch giúp tìm ngoại lệ bị bỏ quên; rà soát theo sự kiện giúp phát hiện sớm khi mã hoặc policy thay đổi.

### 6.1. Các sự kiện nên kích hoạt review

- Pull request sửa hoặc xóa file/symbol chứa finding.
- Refactor di chuyển method hoặc thay đổi code flow.
- Thay đổi validation, authorization, sanitizer hoặc sink.
- Nâng/hạ dependency hoặc thay đổi lockfile.
- Thay đổi source scope, exclusion hoặc baseline.
- Nâng scanner, rule engine hoặc quality profile.
- Thay đổi môi trường triển khai hoặc exposure.
- Gỡ hoặc thay thế biện pháp giảm thiểu.
- Đến ngày review hoặc expiry.

### 6.2. So sánh trước và sau thay đổi

Khi có pull request chạm tới vị trí có ngoại lệ, pipeline hoặc reviewer có thể:

1. Lấy danh sách ngoại lệ liên quan tới file, symbol, dependency hoặc rule.
2. Xác định đối tượng có còn tồn tại trong revision mới không.
3. So sánh finding fingerprint hoặc code context trước/sau.
4. Kiểm tra code path và điều kiện rủi ro có thay đổi không.
5. Đánh dấu ngoại lệ cần review nếu không thể xác định tự động.

Đây là cơ chế phát hiện và gợi ý; không nên tự động thu hồi hoặc chuyển ngoại lệ chỉ dựa trên việc file thay đổi. Thay đổi một comment không làm rủi ro biến mất; thay đổi một validator có thể làm rủi ro biến mất hoặc tạo rủi ro mới. Cần xem ngữ nghĩa của diff.

### 6.3. Phát hiện ngoại lệ mồ côi

Ngoại lệ mồ côi (orphaned exception) là bản ghi không còn tìm thấy finding hoặc đối tượng mã tương ứng. Nguyên nhân có thể là finding đã được sửa, file bị xóa, rule đã bị loại bỏ hoặc scanner đổi cách định danh.

Trước khi xóa bản ghi, hãy xác định:

- Finding đã được giải quyết thật chưa?
- Có finding tương đương được tạo lại dưới ID mới không?
- Rule có bị tắt hoặc source scope có bị thu hẹp không?
- Đối tượng có được di chuyển sang file/module khác không?
- Có cần giữ lịch sử ngoại lệ để audit không?

Nếu finding đã được sửa, đóng ngoại lệ với liên kết tới commit và kết quả scan xác nhận. Nếu chỉ không tìm thấy do mapping hoặc rule thay đổi, giữ trạng thái cần điều tra cho tới khi xác định được.

## 7. Baseline drift và ảnh hưởng tới ngoại lệ

Baseline drift xảy ra khi mốc hoặc tập vấn đề dùng để so sánh thay đổi theo thời gian. Một finding từng được coi là existing có thể trở thành new theo baseline mới; một finding từng thuộc new code có thể chuyển sang existing sau khi baseline tiến lên.

Các thay đổi baseline có thể gồm:

- Đổi reference branch.
- Thay đổi merge base hoặc lịch sử Git khả dụng trong CI.
- Chuyển từ release baseline sang pull request diff.
- Đổi ngày bắt đầu new-code period.
- Tái phân tích lịch sử bằng scanner/profile mới.
- Thay đổi source scope hoặc exclusion.

### 7.1. Baseline không phải danh sách miễn trừ vĩnh viễn

Nếu một issue được đưa vào baseline, điều đó chỉ cho biết nó đã tồn tại tại mốc tham chiếu theo cách phân loại của công cụ. Nó không có nghĩa vấn đề được phê duyệt chấp nhận, không cần sửa hoặc không thể gây rủi ro.

Một baseline tốt cần lưu:

- Revision hoặc mốc thời gian dùng làm tham chiếu.
- Project và source scope.
- Scanner/rule/profile version.
- Tập finding hoặc báo cáo gốc.
- Cách phân biệt new và existing.
- Thời điểm tạo và người chịu trách nhiệm.

Khi baseline thay đổi, cần đánh giá tác động tới issue classification và quality gate. Không dùng baseline mới để âm thầm biến finding nghiêm trọng thành vấn đề lịch sử mà không có review.

### 7.2. Khi baseline và exception cùng áp dụng

Một finding có thể vừa nằm trong baseline existing issues, vừa có accepted-risk exception. Hai cơ chế này cần được theo dõi độc lập:

- Baseline cho biết finding thuộc nhóm cũ hay mới.
- Exception cho biết quyết định xử lý hoặc miễn trừ finding đó.

Nếu ngoại lệ hết hạn nhưng finding vẫn nằm trong baseline, finding vẫn là vấn đề existing; tuy nhiên, ngoại lệ không còn hiệu lực. Chính sách có thể không chặn mọi issue cũ, nhưng các yêu cầu bảo mật hoặc vận hành riêng vẫn có thể yêu cầu xử lý.

## 8. Quy trình rà soát định kỳ

Một đợt review có thể thực hiện theo các bước:

### Bước 1: Lập danh sách ngoại lệ

Xuất hoặc truy vấn các ngoại lệ đang active, sắp hết hạn, quá hạn và chưa được review. Lấy cả ngoại lệ lưu trong scanner, cấu hình repository, annotation và hệ thống quản lý rủi ro nếu có.

### Bước 2: Nhóm theo owner và mức độ rủi ro

Nhóm theo module, rule, severity, risk owner và expiry date. Xử lý ngoại lệ nghiêm trọng hoặc sắp hết hạn trước. Ngoại lệ không có owner cần được gán người chịu trách nhiệm.

### Bước 3: Kiểm tra finding identity và code correspondence

Đối chiếu issue key, fingerprint, rule, path, symbol, revision và dependency identity. Xác minh đối tượng hiện tại có còn là đối tượng đã được phê duyệt không.

### Bước 4: Kiểm tra điều kiện và bằng chứng

Đọc lại code flow, test, cấu hình, advisory và biện pháp giảm thiểu. Xác minh các giả định ban đầu còn đúng trong môi trường triển khai hiện tại.

### Bước 5: Chọn kết quả review

Có thể chọn:

- Giữ ngoại lệ trong thời hạn hiện tại.
- Gia hạn sau khi đánh giá và phê duyệt lại.
- Thu hồi vì điều kiện rủi ro đã thay đổi.
- Đóng ngoại lệ vì finding đã được sửa.
- Đánh dấu obsolete/orphaned sau khi xác minh đối tượng không còn.
- Chuyển sang điều tra nếu thiếu bằng chứng.

### Bước 6: Cập nhật CI và hệ thống theo dõi

Đảm bảo quyết định mới được phản ánh trong nơi CI thực sự đọc. Nếu ngoại lệ nằm trong file cấu hình, thay đổi phải được review và merge. Nếu nằm trên server, lưu audit trail và xác nhận trạng thái đồng bộ.

### Bước 7: Lưu kết quả và hành động tiếp theo

Ghi người review, ngày, bằng chứng, lý do, trạng thái mới và ticket sửa nếu có. Tạo nhắc việc cho ngoại lệ được gia hạn hoặc finding cần xử lý.

## 9. Mô hình dữ liệu ngoại lệ có thể rà soát

Một bản ghi ngoại lệ nên chứa đủ metadata để tìm lại đối tượng và đánh giá quyết định. Ví dụ khái niệm:

~~~yaml
exception:
  id: EXC-1042
  project: billing-service
  finding:
    issue_key: ISSUE-778
    rule_id: example-security-rule
    fingerprint: scanner-generated-fingerprint
    file: src/main/java/PaymentService.java
    symbol: PaymentService.executePayment
    dependency: null
  code_context:
    approved_revision: commit-sha
    verified_revision: commit-sha
    scope: "method executePayment"
  decision:
    type: accepted-risk
    rationale: "Chưa thể nâng dependency trong thời gian tương thích."
    evidence_ref: "security-review-record"
    mitigation_ref: "control-record"
  governance:
    owner: team-billing
    approver: risk-owner
    approved_at: 2026-12-01
    review_by: 2027-01-15
    expires_at: 2027-01-31
    status: active
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của scanner. Không nên lưu bí mật, token hoặc dữ liệu cá nhân trong metadata ngoại lệ. Dùng tham chiếu tới hệ thống quản lý có quyền truy cập phù hợp nếu bằng chứng gốc chứa thông tin nhạy cảm.

Các trường approved_revision và verified_revision giúp phân biệt revision được phê duyệt với revision gần nhất đã kiểm tra. Khi mã thay đổi sau verified_revision, hệ thống có thể yêu cầu review lại thay vì giả định ngoại lệ vẫn áp dụng.

## 10. Tự động hóa kiểm tra ngoại lệ trong CI

CI có thể kiểm tra metadata và phát hiện trường hợp cần review. Tự động hóa phù hợp nhất với điều kiện rõ ràng như expiry date, finding ID không còn tồn tại hoặc file/symbol đã bị xóa. Các đánh giá ngữ nghĩa như code path còn an toàn hay mitigation còn hiệu quả thường cần con người xác minh.

Một luồng kiểm tra khái niệm:

~~~text
CI bắt đầu phân tích revision mới
          |
          v
Tải exception registry và baseline version
          |
          v
Kiểm tra expiry/review date
          |
          v
Đối chiếu finding key, rule và code identity
          |
          v
Kiểm tra file/symbol/dependency còn tồn tại
          |
          v
Đánh dấu:
  active / due / expired / orphaned / review-required
          |
          v
Áp dụng policy hiện hành cho quality gate
          |
          v
Xuất báo cáo và tạo yêu cầu review
~~~

Ví dụ logic giả:

~~~python
for exception in exception_registry:
    if today > exception.expires_at:
        state = "expired"
    elif not finding_exists(exception.finding_key):
        state = "orphaned"
    elif code_context_changed(exception):
        state = "review_required"
    elif mitigation_is_inactive(exception):
        state = "review_required"
    else:
        state = "active"

    publish_exception_state(exception.id, state)
~~~

Đây chỉ là logic minh họa. Việc finding_exists, code_context_changed và mitigation_is_inactive cần dùng dữ liệu đáng tin cậy từ scanner, SCM và hệ thống kiểm soát. Không nên tự động thu hồi ngoại lệ chỉ vì fingerprint thay đổi sau một lần format; hãy chuyển sang review nếu không thể kết luận chắc chắn.

### 10.1. Quy tắc áp dụng cho quality gate

Chính sách có thể quy định:

- Ngoại lệ active và đã phê duyệt được áp dụng trong đúng phạm vi.
- Ngoại lệ expired không được miễn finding.
- Ngoại lệ review overdue được cảnh báo hoặc chặn theo mức rủi ro.
- Ngoại lệ orphaned cần được đóng sau khi xác minh.
- Ngoại lệ không có owner/approver không được tự động coi là hợp lệ.
- Finding mới không được thừa hưởng ngoại lệ cũ chỉ vì cùng rule hoặc file.

CI nên báo rõ ngoại lệ nào làm thay đổi kết quả gate, lý do và thời hạn. Không chỉ trả về trạng thái fail chung chung.

## 11. Xử lý các tình huống thường gặp

| Tình huống | Cách đánh giá | Hành động phù hợp |
| --- | --- | --- |
| Ngoại lệ hết hạn, finding vẫn còn | Quyết định cũ không còn hiệu lực theo expiry. | Khôi phục policy mặc định; sửa hoặc xin gia hạn có phê duyệt mới. |
| Finding đã được sửa nhưng exception còn | Đối tượng gốc không còn trong phân tích mới. | Xác nhận bằng commit và scan; đóng exception, giữ lịch sử. |
| File bị xóa hoặc đổi tên | Có thể là obsolete hoặc finding đã di chuyển. | Kiểm tra Git diff, symbol và finding tương đương trước khi đóng/chuyển. |
| Cùng dòng có finding mới | Vị trí giống nhau không chứng minh cùng vấn đề. | So sánh rule, fingerprint, code context và revision; không kế thừa tự động. |
| Rule được cập nhật | Điều kiện hoặc severity có thể đổi. | Đọc rule mới và đánh giá lại ngoại lệ trên finding hiện tại. |
| Dependency đã nâng phiên bản | Rủi ro có thể đã được loại bỏ hoặc thay đổi. | Kiểm tra lockfile, artifact và advisory; scan lại rồi đóng/gia hạn theo bằng chứng. |
| Mitigation bị gỡ | Giả định chấp nhận rủi ro không còn đúng. | Thu hồi hoặc đánh giá lại ngay, không chờ ngày expiry. |
| Baseline đổi nhánh tham chiếu | New/existing classification có thể thay đổi. | Xác minh baseline mới và tính lại tác động tới gate. |
| Không tìm thấy finding do scanner lỗi | Chưa thể kết luận đã sửa. | Giữ review pending; sửa pipeline/mapping và chạy lại. |
| Không có owner hoặc approver | Không có trách nhiệm rõ cho quyết định. | Chuyển tới quản lý/risk owner để xác định; không tự gia hạn. |

## 12. Ví dụ rà soát một ngoại lệ đã cũ

Một finding bảo mật trong PaymentService.executePayment từng được chấp nhận có điều kiện vì dependency liên quan chưa tương thích với phiên bản framework hiện tại. Ngoại lệ có owner, approver, mitigation và ngày review.

Trong lần review tiếp theo, nhóm phát hiện:

1. Framework đã được nâng cấp trong một release gần đây.
2. Lockfile hiện dùng dependency version mới.
3. Dependency scanner không còn báo advisory trên phiên bản đã phân giải.
4. Code path của executePayment cũng đã được refactor.
5. Exception registry vẫn giữ trạng thái active và vẫn miễn finding cũ.

Nhóm cần xác minh rằng finding thực sự không còn trong phân tích mới, kiểm tra dependency graph và test liên quan. Nếu bằng chứng xác nhận rủi ro đã được loại bỏ, đóng ngoại lệ với liên kết tới commit, lockfile và analysis mới. Nếu scanner tạo finding mới với rule hoặc fingerprint khác, triage finding mới độc lập; không tự động áp dụng quyết định cũ.

Trường hợp khác: dependency chưa được nâng cấp nhưng endpoint đã bị mở lại cho đối tác bên ngoài. Dù expiry còn ở tương lai, exposure đã thay đổi so với lúc phê duyệt. Nhóm phải review ngay, đánh giá lại mitigation và có thể thu hồi ngoại lệ trước hạn.

Hai ví dụ cho thấy kiểm tra ngoại lệ phải dựa trên cả thời gian và sự tương ứng với mã/điều kiện hiện tại.

## 13. Báo cáo sức khỏe của exception và baseline

Để quản lý có hệ thống, nhóm có thể theo dõi:

- Tổng số ngoại lệ active.
- Số ngoại lệ sắp tới hạn, quá hạn và không có ngày review.
- Số ngoại lệ không có owner hoặc approver.
- Số ngoại lệ orphaned hoặc cần xác minh code context.
- Số ngoại lệ được gia hạn, thu hồi và đóng trong kỳ.
- Tuổi trung bình và thời gian tồn tại của ngoại lệ.
- Số finding mới bị ảnh hưởng bởi suppression hoặc pattern ngoại lệ.
- Baseline version, ngày tạo và số finding new/existing.

Các chỉ số này cần được diễn giải cẩn thận. Số ngoại lệ giảm có thể do finding được sửa, nhưng cũng có thể do rule bị tắt hoặc scope thay đổi. Số ngoại lệ tăng có thể do phát hiện mới hoặc do quy trình ghi nhận tốt hơn. Hãy đối chiếu với lịch sử cấu hình và trạng thái finding.

Một báo cáo review nên có danh sách hành động, không chỉ biểu đồ:

| Nhóm | Câu hỏi quản lý |
| --- | --- |
| Sắp hết hạn | Owner nào cần quyết định trước ngày nào? |
| Quá hạn | Ngoại lệ nào đang được áp dụng sai thời hạn? |
| Orphaned | Finding nào đã biến mất và cần xác minh để đóng? |
| Code drift | Ngoại lệ nào cần review vì file/symbol/logic đã thay đổi? |
| Mitigation drift | Control nào không còn hoạt động như phê duyệt? |
| Baseline drift | Thay đổi baseline nào làm thay đổi phân loại new/existing? |

## 14. Những lỗi thường gặp khi quản lý ngoại lệ

**Chỉ kiểm tra expiry date:** ngoại lệ còn hạn vẫn có thể sai nếu code path, exposure hoặc mitigation đã thay đổi. Kết hợp kiểm tra thời gian với code correspondence.

**Dựa vào line number:** dòng có thể dịch chuyển sau format hoặc refactor. Dùng finding key, rule, symbol, fingerprint và revision.

**Tự động kế thừa ngoại lệ cho finding mới:** cùng file hoặc cùng rule không có nghĩa cùng vấn đề. Xác minh finding identity và bằng chứng.

**Gia hạn bằng cách đổi ngày:** quyết định cũ có thể dựa trên giả định đã lỗi thời. Đánh giá lại rủi ro, mitigation và người phê duyệt.

**Xóa ngoại lệ mồ côi ngay khi scanner không tìm thấy finding:** scanner có thể lỗi hoặc mapping thay đổi. Xác minh scan hoàn tất, scope và rule trước khi đóng.

**Coi baseline là accepted risk:** baseline chỉ phân loại vấn đề theo mốc tham chiếu. Rủi ro vẫn cần được đánh giá và xử lý theo policy.

**Không kiểm tra mitigation:** control có thể đã bị gỡ hoặc không còn bao phủ endpoint. Kiểm tra cấu hình và bằng chứng vận hành.

**Không lưu lịch sử:** xóa ngoại lệ làm mất lý do và quyết định trước. Đóng hoặc thu hồi với audit trail thay vì xóa dấu vết.

**Không xử lý baseline drift:** finding có thể bị phân loại sai hoặc lọt khỏi gate. Lưu version và review tác động mỗi lần đổi baseline.

**Chỉ xem dashboard tổng:** số liệu không cho biết ngoại lệ nào cần hành động. Theo dõi từng exception ID, owner, ngày và trạng thái.

## 15. Checklist rà soát ngoại lệ và baseline

- [ ] Ngoại lệ có finding ID/rule ID và project rõ ràng.
- [ ] Finding hiện tại vẫn tương ứng với code, symbol hoặc dependency đã phê duyệt.
- [ ] Đã kiểm tra revision, code path và điều kiện rủi ro mới nhất.
- [ ] Không dựa duy nhất vào file path hoặc line number để xác định đối tượng.
- [ ] Bằng chứng ban đầu vẫn đúng và có thể truy xuất.
- [ ] Biện pháp giảm thiểu còn được triển khai, giám sát và có hiệu lực.
- [ ] Owner và approver được xác định, còn phù hợp với policy.
- [ ] Review date và expiry date được phân biệt rõ.
- [ ] Ngoại lệ sắp hết hạn hoặc quá hạn được xử lý theo chính sách.
- [ ] Gia hạn có đánh giá và phê duyệt mới, không chỉ đổi ngày.
- [ ] Ngoại lệ orphaned được xác minh trước khi đóng.
- [ ] Finding mới không thừa hưởng ngoại lệ cũ chỉ vì cùng vị trí hoặc rule.
- [ ] Baseline version, reference revision và source scope được ghi nhận.
- [ ] Baseline không bị dùng thay cho quyết định accepted risk.
- [ ] CI áp dụng đúng trạng thái ngoại lệ và báo rõ ảnh hưởng tới quality gate.
- [ ] Lịch sử tạo, gia hạn, thu hồi và đóng ngoại lệ được giữ để audit.

Ngoại lệ chỉ nên tồn tại khi còn đúng với đối tượng và điều kiện đã được đánh giá. Rà soát theo thời hạn giúp loại bỏ quyết định bị bỏ quên; rà soát theo sự kiện giúp phát hiện code drift và baseline drift ngay khi chúng xảy ra. Khi finding identity, bằng chứng, owner, approval và expiry được quản lý cùng nhau, continuous inspection có thể duy trì các ngoại lệ có kiểm soát mà không để chúng che khuất rủi ro mới.
