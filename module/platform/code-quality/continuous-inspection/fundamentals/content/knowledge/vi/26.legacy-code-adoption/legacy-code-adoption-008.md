# Đào tạo cách đọc phát hiện và giải quyết cổng không đạt

Khi một pull request (PR) hoặc lần build có quality gate không đạt, nhóm cần biết chính xác điều kiện nào thất bại, dữ liệu nào tạo ra kết quả và hành động nào có thể giải quyết nguyên nhân. Chỉ nhìn thấy trạng thái đỏ rồi sửa ngẫu nhiên, tắt rule hoặc thêm suppression sẽ làm mất thời gian và có thể che giấu rủi ro thật.

Quality gate là tập điều kiện được cấu hình để đánh giá chất lượng của một lần phân tích. Gate có thể dựa trên issue, coverage, duplication, complexity hoặc các measures khác; một số dự án áp dụng điều kiện riêng cho mã mới và điều kiện khác cho toàn bộ codebase. Gate không đạt có nghĩa ít nhất một điều kiện đã cấu hình không được đáp ứng. Điều đó không tự động cho biết nguyên nhân là lỗi mã nguồn: kết quả còn có thể bị ảnh hưởng bởi report thiếu, baseline sai, scanner chưa hoàn tất hoặc cấu hình không phù hợp.

Trong module **Continuous Inspection Fundamentals**, người học cần biết đọc findings, quality profile, quality gate và các chỉ số coverage, duplication, complexity; phân biệt lỗi chất lượng với lỗi pipeline/dữ liệu; xử lý theo mức độ rủi ro; và xác minh bằng một lần phân tích mới gắn với đúng commit. Mục tiêu là biến trạng thái gate thành một quy trình chẩn đoán và cải tiến có bằng chứng.

## 1. Hiểu quality gate đang trả lời điều gì

Quality gate là một tập điều kiện có thể được đánh giá tự động trên kết quả phân tích. Mỗi điều kiện thường gồm:

- **Metric/measure:** đại lượng được kiểm tra, ví dụ coverage trên mã mới hoặc số issue mới.
- **Phạm vi:** toàn dự án, mã mới, một nhánh hoặc một phạm vi module tùy công cụ.
- **Operator:** phép so sánh như lớn hơn, nhỏ hơn hoặc bằng.
- **Threshold:** ngưỡng cấu hình.
- **Actual value:** giá trị được phân tích trả về.
- **Status:** trạng thái điều kiện, chẳng hạn đạt hoặc không đạt.

Ví dụ minh họa:

| Điều kiện gate | Ngưỡng giả định | Giá trị phân tích | Kết quả |
|---|---:|---:|---|
| Coverage trên mã mới | Ít nhất 80% | 72% | Fail |
| Duplication trên mã mới | Không quá 3% | 1,8% | Pass |
| Issue mới mức Blocker | Bằng 0 | 1 | Fail |

Trong ví dụ, gate không đạt vì coverage thấp hơn ngưỡng và có một issue mới mức Blocker. Duplication đạt. Ngưỡng 80% và 3% chỉ dùng để minh họa; mỗi tổ chức cần xác định ngưỡng theo chính sách, công cụ, loại dự án và mức rủi ro.

### 1.1. Gate fail không phải một finding duy nhất

Một gate có thể tổng hợp nhiều điều kiện. Khi gate fail, cần mở chi tiết để xác định tất cả điều kiện thất bại. Sửa một finding chưa chắc làm gate pass nếu còn điều kiện khác chưa đạt.

### 1.2. Gate pass không chứng minh phần mềm không có lỗi

Gate chỉ đánh giá các metric và rule đã cấu hình trên phạm vi dữ liệu được phân tích. Gate pass không chứng minh mọi yêu cầu nghiệp vụ đúng, mọi lỗ hổng đã được phát hiện hoặc test đã xác minh mọi hành vi. Human review và các kiểm thử khác vẫn cần thiết.

### 1.3. Phân biệt gate fail với analysis failure

Đây là bước đầu tiên khi đọc trạng thái:

| Trạng thái | Ý nghĩa | Việc cần làm |
|---|---|---|
| Quality gate failed | Phân tích đã có kết quả nhưng một hoặc nhiều điều kiện không đạt | Mở điều kiện fail và điều tra nguyên nhân |
| Analysis/scanner failed | Scanner hoặc bước phân tích gặp lỗi trước khi tạo kết quả hợp lệ | Xem log, cấu hình, quyền, kết nối và đầu vào |
| Analysis pending | Server vẫn đang xử lý task | Chờ đúng task hoàn tất; chưa kết luận gate |
| No analysis/no report | Không có dữ liệu phân tích hoặc report cần thiết | Kiểm tra trigger, task, artifact và report path |
| Unknown/stale result | Không xác định được kết quả thuộc revision nào hoặc dữ liệu cũ | Không dùng làm bằng chứng cho commit hiện tại; chạy lại đúng revision |

Không nên xử lý scanner failure bằng cách sửa code theo một finding cũ, và không nên xử lý gate fail bằng cách chỉ tăng timeout nếu analysis đã hoàn tất và báo điều kiện chất lượng không đạt.

## 2. Đọc chi tiết một gate không đạt

Khi mở trang kết quả hoặc PR decoration, hãy đọc theo thứ tự sau:

1. **Đúng revision chưa?** Xác nhận repository/project, branch hoặc PR, commit SHA, run ID và analysis task.
2. **Analysis hoàn tất chưa?** Phân biệt task pending, failed và completed.
3. **Gate nào được áp dụng?** Kiểm tra tên gate, profile/rule và cấu hình có hiệu lực.
4. **Điều kiện nào fail?** Ghi metric, phạm vi, threshold và actual value.
5. **Finding nào liên quan?** Mở issue hoặc vị trí mã tạo ra vấn đề.
6. **Dữ liệu đầu vào có hợp lệ không?** Kiểm tra coverage report, source scope, baseline và artifact.
7. **Phạm vi ảnh hưởng là gì?** Mã mới, toàn dự án, module hay nhiều project.
8. **Hành động nào xử lý nguyên nhân?** Sửa code, bổ sung test, điều chỉnh cấu hình có kiểm soát hoặc quản lý ngoại lệ.

### 2.1. Ghi lại bằng chứng trước khi sửa

Tạo một ghi chú ngắn cho mỗi lần điều tra:

| Trường | Nội dung cần ghi |
|---|---|
| Commit/revision | SHA của source được phân tích |
| Pipeline/task | Run ID, job ID và analysis task ID nếu có |
| Gate | Tên gate hoặc policy đang áp dụng |
| Failed conditions | Metric, phạm vi, threshold và actual value |
| Findings | Rule ID, severity, file/dòng hoặc issue ID |
| Inputs | Coverage report, source scope, baseline và tool version |
| Decision | Sửa mã, bổ sung test, sửa pipeline, cấu hình hoặc ngoại lệ |
| Verification | Commit mới và kết quả phân tích sau xử lý |

Ghi lại thông tin này giúp reviewer và developer cùng nhìn một bằng chứng, tránh trao đổi chung chung như “quality gate bị đỏ”.

## 3. Xác minh kết quả thuộc đúng commit

Trước khi điều tra nội dung, hãy xác nhận kết quả gate thuộc đúng source revision đang được review. PR có thể nhận commit mới trong khi pipeline cũ vẫn đang chạy; task cũ có thể hoàn tất sau task mới.

Kiểm tra:

- Commit SHA của PR head hoặc merge result theo chính sách repository.
- Commit SHA được checkout trong runner.
- Branch/PR ID và target/reference branch.
- Pipeline run, attempt và scanner job.
- Analysis task ID được server trả về.
- Commit và branch mà task đó thực sự phân tích.
- Coverage/test artifacts thuộc cùng revision và run.

Không dùng gate pass/fail của commit trước để kết luận cho commit mới. Nếu SHA không khớp, hãy giữ kết quả cũ như lịch sử và chạy phân tích cho revision hiện tại.

### 3.1. Kiểm tra baseline và mã mới

Gate trên mã mới phụ thuộc định nghĩa new code và baseline/reference branch. Nếu baseline dịch chuyển hoặc target branch cập nhật, tập dòng được coi là mới có thể thay đổi. Khi chỉ số thay đổi bất thường, kiểm tra baseline, merge base, branch mapping và thời điểm phân tích trước khi kết luận code đã tốt lên hoặc xấu đi.

### 3.2. Kiểm tra profile và rule version

Nếu source không đổi nhưng số issue hoặc gate result khác, profile, rule parameters, scanner/analyzer version hoặc exclusions có thể đã thay đổi. Ghi nhận cấu hình có hiệu lực tại từng lần chạy để so sánh công bằng.

## 4. Phân loại nguyên nhân gate fail

Không phải mọi gate fail đều cần cùng một hành động. Có thể chia nguyên nhân thành các nhóm:

| Nhóm | Dấu hiệu | Hướng xử lý đầu tiên |
|---|---|---|
| Code issue | Finding mới có vị trí và rule cụ thể | Đọc rule, xác minh hành vi và sửa nguyên nhân |
| Test/coverage gap | Coverage thấp hoặc test report thiếu nhánh | Kiểm tra report, test scope, assertion và bổ sung test |
| Duplication | Clone block mới hoặc tỷ lệ vượt ngưỡng | Xem các vị trí clone và đánh giá ý nghĩa nghiệp vụ |
| Complexity | Hàm/lớp vượt ngưỡng hoặc cấu trúc khó hiểu | Xem nhánh, dependency, testability và refactor khi phù hợp |
| Configuration/policy | Gate/profile/exclusion không đúng phạm vi | Xác minh cấu hình, owner và thay đổi gần đây |
| Data/pipeline | Report thiếu, stale hoặc sai commit | Sửa pipeline/provenance và chạy lại analysis |
| Server/integration | Task pending, failed, queue hoặc quyền truy cập lỗi | Kiểm tra task ID, server log, quyền và kết nối |

Một gate có thể có nhiều nguyên nhân cùng lúc. Hãy xử lý theo thứ tự phụ thuộc: nếu report không hợp lệ, trước tiên khôi phục dữ liệu; sau đó mới đánh giá metric và findings.

## 5. Đọc finding và xác định mức độ ưu tiên

Finding là một phát hiện cụ thể từ rule hoặc analyzer. Khi mở finding, hãy xem các trường mà công cụ cung cấp:

- Rule ID và tên rule.
- Loại vấn đề hoặc nhóm rule.
- Severity/impact theo hệ thống.
- File, dòng, symbol hoặc clone locations.
- Mô tả và lý do rule kích hoạt.
- Trạng thái/resolution hiện tại.
- Finding thuộc mã mới hay mã cũ.
- Hướng sửa hoặc tài liệu tham chiếu nếu có.

Tên field và cách phân loại phụ thuộc nền tảng. Không suy diễn severity chỉ từ màu sắc hoặc biểu tượng trên dashboard.

### 5.1. Ưu tiên theo rủi ro, không chỉ theo số lượng

Một issue liên quan đến authorization hoặc dữ liệu nhạy cảm có thể quan trọng hơn nhiều code smell về naming. Khi ưu tiên, xem:

1. Mức độ tác động nếu vấn đề xảy ra.
2. Khả năng xảy ra hoặc khả năng khai thác.
3. Phạm vi người dùng, dữ liệu và module bị ảnh hưởng.
4. Finding có nằm trong mã mới và có thể chặn merge không.
5. Có biện pháp giảm thiểu hoặc rollback không.
6. Chi phí và phụ thuộc của việc sửa.

Severity do tool cung cấp là một tín hiệu; nhóm vẫn cần diễn giải trong bối cảnh hệ thống.

### 5.2. Phân biệt issue mới và issue cũ

Gate có thể chỉ kiểm tra new code hoặc kiểm tra cả overall code. Nếu điều kiện fail do issue lịch sử, không nên tự động yêu cầu PR nhỏ xử lý toàn bộ backlog. Cần xác định policy đang áp dụng và xem có điều kiện riêng cho mã mới hay không.

Ngược lại, không nên bỏ qua issue mới chỉ vì tỷ lệ overall vẫn thấp. Một vấn đề mới có thể quan trọng dù ảnh hưởng nhỏ đến chỉ số toàn dự án.

## 6. Giải quyết gate fail do coverage

Coverage phản ánh phần mã được thực thi trong các test theo định nghĩa của công cụ. Gate có thể kiểm tra line coverage, branch coverage hoặc một measure khác; phải đọc đúng metric.

### 6.1. Kiểm tra report trước khi viết thêm test

Nếu coverage bằng 0 hoặc giảm đột ngột, chưa vội kết luận thiếu test. Kiểm tra:

- Test task có thực sự chạy và pass không?
- JaCoCo agent có thu thập execution data không?
- XML report có tồn tại, không rỗng và parse được không?
- Scanner có nhập đúng report path không?
- Source/class paths có ánh xạ đúng module và revision không?
- Report có thuộc đúng commit/build/run không?
- Test source và production source có được phân loại đúng không?

Nếu dữ liệu không hợp lệ, sửa pipeline và chạy lại trước khi đánh giá coverage.

### 6.2. Tìm vùng chưa được cover

Khi report hợp lệ, mở file/class hoặc dòng chưa được thực thi. Xác định:

- Nhánh nào chưa chạy?
- Điều kiện đầu vào nào kích hoạt nhánh đó?
- Đây có phải logic nghiệp vụ quan trọng hoặc đường lỗi không?
- Có thể viết unit test thuần hay cần integration test?
- Có dependency cần mock/fake hoặc test fixture không?

Ưu tiên nhánh liên quan đến quyền, tiền, trạng thái, dữ liệu và xử lý lỗi. Không thêm test chỉ để chạy qua dòng mà không kiểm tra kết quả.

### 6.3. Viết assertion có ý nghĩa

Một test tốt xác minh hành vi mong đợi: giá trị trả về, trạng thái được lưu, event được phát, exception phù hợp hoặc side effect được gọi đúng. Test chỉ gọi hàm mà không assertion có thể làm coverage tăng nhưng không bảo vệ hành vi.

### 6.4. Ví dụ coverage fail

Giả sử gate yêu cầu coverage mã mới ít nhất 80%, nhưng PR đạt 68%. Report hợp lệ cho thấy các nhánh từ chối hoàn tiền chưa được test.

Hướng xử lý:

1. Đọc điều kiện gate và xác nhận metric là coverage trên new code.
2. Xác định đúng commit và report.
3. Mở các nhánh chưa cover trong `RefundPolicy`.
4. Thêm test cho đơn hàng chưa thanh toán, yêu cầu quá hạn và người dùng không có quyền.
5. Kiểm tra kết quả/side effect trong từng test.
6. Chạy lại test và tạo report mới.
7. Chạy scanner trên commit mới và xác nhận gate.

Không loại file khỏi coverage chỉ để tỷ lệ vượt ngưỡng nếu file đó chứa logic sản phẩm cần kiểm thử.

## 7. Giải quyết gate fail do duplication

Duplication cho biết các đoạn mã có cấu trúc tương tự theo thuật toán của analyzer. Gate có thể kiểm tra duplicated lines hoặc duplication percentage trên mã mới/toàn dự án.

### 7.1. Đọc clone locations

Mở tất cả vị trí liên quan và xác định:

- Đoạn nào mới được thêm hoặc sửa?
- Đoạn nào đã tồn tại trước PR?
- Hai đoạn có cùng ý nghĩa nghiệp vụ không?
- Khác biệt có chỉ là tham số/cấu hình hay là chính sách độc lập?
- Khi quy tắc thay đổi, hai nơi có cần cập nhật cùng lúc không?

### 7.2. Chọn cách xử lý

- Trích xuất hàm khi logic và vòng đời thay đổi thực sự dùng chung.
- Tạo module/helper khi nhiều consumer cần cùng một quy tắc ổn định.
- Dùng cấu hình hoặc bảng dữ liệu nếu chỉ khác tham số.
- Giữ mã riêng nếu hai miền nghiệp vụ cần thay đổi độc lập hoặc abstraction làm coupling tăng.
- Ghi nhận ngoại lệ hẹp khi duplication có chủ đích và được chấp nhận theo quy trình.

Không refactor chỉ để giảm số phần trăm. Cần test bảo vệ hành vi và xem lại cấu trúc sau refactor.

### 7.3. Ví dụ duplication fail

Gate giới hạn duplication trên mã mới tối đa 3%, nhưng PR đạt 6%. Scanner chỉ ra hai đoạn kiểm tra quyền gần giống nhau trong hai endpoint.

Reviewer xác định hai endpoint thực hiện cùng một chính sách truy cập. Nhóm trích xuất `AccessPolicy` dùng chung, bổ sung test cho vai trò và tài nguyên, rồi chạy lại scanner. Nếu hai endpoint thuộc hai miền có chính sách khác nhau, nhóm có thể giữ riêng và ghi rõ lý do; không tắt duplication rule toàn project.

## 8. Giải quyết gate fail do complexity

Complexity có thể được đo bằng cyclomatic complexity, cognitive complexity hoặc metric khác. Cần xem rule cụ thể và đơn vị đo (function, method, class hoặc file).

### 8.1. Đọc cấu trúc tạo ra complexity

- Điều kiện và nhánh quyết định.
- Vòng lặp, exception path và nesting.
- Điều kiện logic kết hợp.
- Trạng thái ẩn hoặc side effect.
- Dependency bên ngoài và các trách nhiệm đang trộn lẫn.

### 8.2. Chọn refactor theo nguyên nhân

Có thể dùng guard clause để giảm nesting, tách hàm theo trách nhiệm, biểu diễn quy tắc bằng strategy/table hoặc tách logic thuần khỏi I/O. Nhưng không chia hàm hình thức chỉ để mỗi function thấp hơn ngưỡng nếu tổng thể khó hiểu hơn.

### 8.3. Ví dụ complexity fail

Một hàm `evaluateOrder` vượt ngưỡng cognitive complexity vì chứa nhiều nhánh về tài khoản, tồn kho, vùng giao hàng và thanh toán. Nhóm liệt kê quyết định nghiệp vụ, viết test cho các đường quan trọng, sau đó tách `isCustomerEligible`, `hasAvailableStock` và `isPaymentAllowed` với tên phản ánh đúng trách nhiệm.

Sau refactor, chạy lại test để bảo đảm hành vi không đổi, kiểm tra complexity của cả helper lẫn module và xem dependency có rõ hơn không. Metric giảm mà logic bị phân tán không phải kết quả tốt.

## 9. Giải quyết gate fail do issue/rule finding

Khi gate fail vì issue mới, đọc rule và vị trí trước khi sửa. Không dựa vào tên rule đơn lẻ; cần hiểu điều kiện kích hoạt và luồng dữ liệu.

Quy trình:

1. Mở finding và đọc rule description.
2. Xem code context, caller/callee và input có thể đi vào vị trí đó.
3. Xác minh đây là lỗi thật, false positive hay accepted risk.
4. Nếu lỗi thật, sửa nguyên nhân thay vì chỉ làm mất cảnh báo.
5. Bổ sung test cho hành vi đã sửa và các trường hợp biên.
6. Nếu false positive, ghi bằng chứng và dùng trạng thái/suppression đúng quy trình.
7. Nếu accepted risk, cần owner, phê duyệt, biện pháp bù và ngày review theo chính sách.
8. Chạy scanner lại và xác nhận finding được xử lý đúng.

### 9.1. Không sửa cảnh báo bằng cách che nó

Tắt rule, exclude cả thư mục hoặc suppress không có lý do có thể làm gate pass nhưng không loại bỏ rủi ro. Chỉ dùng ngoại lệ khi có cơ sở rõ và phạm vi nhỏ nhất phù hợp.

### 9.2. Severity và gate condition không nhất thiết giống nhau

Một gate có thể fail theo metric tổng hợp dù không có issue mức cao, hoặc fail vì một issue cụ thể. Cần đọc điều kiện gate thực tế thay vì suy ra gate từ số lượng màu đỏ trên issue list.

## 10. Khi gate fail do dữ liệu hoặc pipeline

Trước khi sửa source, hãy xác định scanner có nhận đúng dữ liệu không. Các lỗi phổ biến:

- Coverage report thiếu hoặc rỗng.
- Bytecode không được tạo hoặc sai đường dẫn.
- Source và binary thuộc hai commit khác nhau.
- Scanner chạy trước report task.
- Artifact tải từ pipeline cũ.
- Shallow clone làm thiếu baseline/SCM metadata.
- Project key, branch hoặc PR metadata sai.
- Analysis task chưa hoàn tất nhưng CI đã đọc gate.
- Scanner/server version hoặc quyền truy cập không tương thích.

### 10.1. Kiểm tra thứ tự task

Với Gradle, report task cần chạy trước scanner. Consumer phải phụ thuộc producer bằng `dependsOn` khi report là đầu vào bắt buộc. `mustRunAfter` chỉ sắp xếp thứ tự nếu cả hai task đã có trong graph; nó không tự đưa report task vào graph.

### 10.2. Kiểm tra artifact provenance

Đối chiếu commit SHA, build/run ID, module, toolchain, report digest và đường dẫn. Không dùng report `latest` hoặc file còn sót trong workspace nếu không xác minh được nguồn gốc.

### 10.3. Chạy lại đúng revision

Sau khi sửa pipeline, tạo report và scanner analysis mới trên đúng commit. Chờ chính analysis task đó hoàn tất rồi đọc gate. Không dùng trạng thái của task cũ để kết luận pipeline mới đã đạt.

## 11. Xử lý nhiều điều kiện fail theo thứ tự

Khi gate có nhiều điều kiện không đạt, nên nhóm theo nguyên nhân và quan hệ phụ thuộc.

Ví dụ:

| Điều kiện fail | Nguyên nhân cần xác minh | Thứ tự xử lý gợi ý |
|---|---|---:|
| Coverage = 0% | Report thiếu hoặc không được nhập | 1: xác minh pipeline/report trước |
| Coverage dưới ngưỡng | Test chưa bao phủ nhánh | 2: bổ sung test sau khi report hợp lệ |
| New issues = 2 | Có finding mới | 3: phân loại và sửa theo rủi ro |
| Duplication vượt ngưỡng | Clone block mới | 4: review clone và refactor phù hợp |

Nếu coverage bằng 0 vì report không được nhập, không nên viết hàng loạt test trước khi sửa report path. Sau khi dữ liệu đúng, các metric có thể thay đổi và danh sách việc cần làm sẽ rõ hơn.

### 11.1. Tạo danh sách hành động có owner

Với mỗi điều kiện fail, ghi:

- Nguyên nhân đã xác minh hoặc giả thuyết cần kiểm tra.
- Hành động cụ thể.
- Người phụ trách.
- Bằng chứng cần có sau khi xử lý.
- Phụ thuộc và rủi ro còn lại.

Không gom tất cả thành một task chung “fix quality gate” nếu có nhiều nguyên nhân độc lập.

## 12. Ví dụ điều tra một PR không đạt gate

Một PR thay đổi module `OrderService`. Kết quả phân tích hiển thị:

| Điều kiện | Ngưỡng minh họa | Giá trị | Trạng thái |
|---|---:|---:|---|
| New-code coverage | ≥ 80% | 74% | Fail |
| New-code duplication | ≤ 3% | 4,5% | Fail |
| New blocker issues | = 0 | 0 | Pass |
| New critical issues | = 0 | 1 | Fail |

### Bước 1: xác minh revision và report

Reviewer kiểm tra gate thuộc đúng PR head SHA. JaCoCo report tồn tại, khớp build ID và được scanner nhập thành công. Như vậy coverage thấp là một tín hiệu hợp lệ, không phải lỗi report.

### Bước 2: phân loại findings

Issue critical liên quan đến việc dữ liệu đầu vào có thể đi vào truy vấn mà không được kiểm soát đúng. Nhóm đọc rule, xác minh đường dữ liệu và xác định đây là lỗi thật. Đây là việc ưu tiên cao.

### Bước 3: xem vùng chưa cover

Report cho thấy nhánh xử lý trạng thái đơn hàng bị từ chối chưa được test. Nhóm thêm test cho trạng thái không hợp lệ và kiểm tra cả kết quả lẫn side effect.

### Bước 4: review clone block

Duplication đến từ hai đoạn chuẩn hóa dữ liệu. Nhóm xác minh chúng có cùng quy tắc và cùng vòng đời thay đổi; nếu đúng, trích xuất helper chung và giữ test bảo vệ.

### Bước 5: xác minh lại

Tác giả push commit mới. CI chạy build, test, coverage và scanner cho revision mới; server hoàn tất analysis task; gate được đọc từ đúng task. Reviewer kiểm tra diff, test và findings trước khi approve.

Ví dụ cho thấy cần giải quyết từng nguyên nhân bằng bằng chứng. Không nên sửa một metric bằng cách exclude file hoặc suppress issue khi vấn đề thực sự còn tồn tại.

## 13. Khi nào được dùng ngoại lệ?

Có trường hợp finding là false positive, mã generated hoặc rủi ro được chấp nhận có chủ đích. Ngoại lệ cần theo quy trình và không được dùng như lối tắt mặc định.

Trước khi suppress/exclude, hãy xác định:

- Finding có đúng hay không?
- Đây là false positive, accepted risk, won't fix hay duplicate?
- Ngoại lệ tác động tới một finding, symbol, file, module hay toàn project?
- Có cách sửa code hoặc cấu hình hẹp hơn không?
- Metric, denominator, new-code scope và gate sẽ thay đổi ra sao?
- Ai là owner/approver và khi nào cần review lại?

Chọn phạm vi nhỏ nhất phù hợp, ghi reason/evidence, owner và expiry/review date khi cần. Sau khi áp dụng, chạy lại scanner để xác nhận chỉ đúng finding/phạm vi bị ảnh hưởng.

## 14. Cách giao tiếp khi gate không đạt

Thông báo “gate fail” chưa đủ để developer hành động. Một phản hồi hữu ích cần nêu:

1. Commit SHA và PR/run liên quan.
2. Điều kiện gate thất bại và giá trị thực tế so với ngưỡng.
3. Finding hoặc report cụ thể.
4. Mức độ ưu tiên và tác động.
5. Bằng chứng đã kiểm tra và điều còn chưa rõ.
6. Hành động đề xuất, owner và cách xác minh.

Ví dụ:

> Gate của commit `c82d440` không đạt ở coverage mã mới: 74% so với ngưỡng 80%. Report JaCoCo khớp build và được scanner nhập thành công. Hai nhánh từ chối đơn hàng chưa có test. Hãy bổ sung test kiểm tra kết quả và trạng thái đơn hàng sau thao tác; sau đó chạy lại test, tạo report và phân tích trên commit mới. Gate cũng có một issue critical cần được xử lý trước khi merge.

Thông điệp này cho biết điều gì fail, dữ liệu có đáng tin không và bước tiếp theo là gì. Không đổ lỗi cho developer hoặc chỉ gửi ảnh chụp dashboard không có revision/metric.

## 15. Checklist giải quyết quality gate không đạt

- [ ] Gate result thuộc đúng commit/PR/analysis task hiện tại.
- [ ] Đã phân biệt gate fail với scanner/build/analysis failure.
- [ ] Đã xác định gate, profile, rule và baseline có hiệu lực.
- [ ] Đã liệt kê tất cả điều kiện fail, threshold và actual value.
- [ ] Đã xác định điều kiện thuộc new code hay overall code.
- [ ] Coverage/test report được xác minh về path, revision và nội dung.
- [ ] Bytecode/source/report không bị trộn giữa các build.
- [ ] Finding được đọc cùng rule, vị trí và ngữ cảnh mã.
- [ ] Severity được xem cùng tác động nghiệp vụ và khả năng xảy ra.
- [ ] Duplication được review ở tất cả clone locations.
- [ ] Complexity được xem cùng nhánh, dependency và testability.
- [ ] Đã sửa nguyên nhân trước khi cân nhắc suppression/exclusion.
- [ ] Ngoại lệ có reason, evidence, scope, owner và approval phù hợp.
- [ ] Mỗi hành động có người phụ trách và bằng chứng hoàn thành.
- [ ] CI chạy lại trên commit mới và tạo report mới/hợp lệ.
- [ ] Gate được đọc từ đúng analysis task sau khi server xử lý xong.
- [ ] Reviewer đánh giá diff, test và rủi ro trước khi approve.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Quality gate | Tập điều kiện tự động đánh giá kết quả chất lượng |
| Gate condition | Một điều kiện metric/issue với phạm vi và threshold cụ thể |
| Actual value | Giá trị thực tế từ lần phân tích |
| Threshold | Ngưỡng dùng để xác định điều kiện đạt hay không |
| Finding | Phát hiện cụ thể từ rule/analyzer |
| New code | Phần mã mới theo baseline/reference definition của công cụ |
| Overall code | Toàn bộ phạm vi source của project theo cấu hình |
| Coverage | Tỷ lệ phần mã được thực thi theo report và định nghĩa công cụ |
| Duplication | Mức độ mã trùng theo thuật toán và phạm vi đo |
| Complexity | Metric phản ánh cấu trúc/luồng điều khiển theo công cụ |
| Analysis task | Tác vụ xử lý kết quả scanner trên server |
| Stale result | Kết quả cũ không đại diện cho revision hiện tại |
| False positive | Finding được xác minh là không đúng hoặc không áp dụng |
| Accepted risk | Rủi ro có thật được chấp nhận có chủ đích và có trách nhiệm |

Đọc và giải quyết quality gate không đạt cần bắt đầu bằng việc xác minh revision và tính hợp lệ của dữ liệu, sau đó xác định từng điều kiện fail, phạm vi và finding liên quan. Phân biệt lỗi mã với lỗi report/pipeline; ưu tiên theo rủi ro; sửa nguyên nhân bằng code, test hoặc cấu hình có kiểm soát; chỉ dùng ngoại lệ khi có bằng chứng và phê duyệt phù hợp. Cuối cùng, chạy lại phân tích trên commit mới, chờ đúng analysis task và kiểm tra gate cùng human review. Quy trình này biến trạng thái fail thành phản hồi có thể hành động, giúp nhóm cải thiện mã cũ mà vẫn bảo vệ chất lượng của những thay đổi mới.
