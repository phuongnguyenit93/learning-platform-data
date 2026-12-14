# Đọc báo cáo ca đạt, ca bị bỏ qua và phần chưa có bằng chứng

## 1. Đọc đúng báo cáo trước khi quyết định release

Một báo cáo kiểm thử ghi 22 ca PASS, 3 ca FAIL, 5 ca SKIPPED và 10 ca còn lại chưa có kết quả. Trên dashboard, tỷ lệ PASS hiển thị 88%. Một người đọc vội có thể nghĩ phần lớn chức năng đã được xác minh và chỉ còn vài trường hợp phụ.

Nhưng báo cáo chi tiết cho thấy:

- Ba ca PASS không có log hoặc evidence bắt buộc để xác minh kết quả.
- Bốn ca BLOCKED vì môi trường thanh toán không hoạt động.
- Ba ca NOT RUN vì hết thời gian.
- Ba ca INCONCLUSIVE vì oracle không xác định được expected result.
- Trong năm ca SKIPPED có hai ca kiểm tra phân quyền tenant, thuộc rủi ro cao.

Con số 88% chỉ mô tả kết quả công cụ ghi nhận trong một nhóm ca có kết quả PASS/FAIL theo một cách tính nhất định. Nó không có nghĩa 88% phạm vi đã được xác minh, càng không có nghĩa release an toàn 88%.

Để đọc báo cáo đúng, cần tách ba câu hỏi:

1. **Đã thực thi bao nhiêu?** Đây là câu hỏi về execution.
2. **Trong phần đã thực thi, bao nhiêu đạt tiêu chí?** Đây là câu hỏi về pass/fail.
3. **Bằng chứng có đủ để tin vào kết quả và phần chưa chạy còn rủi ro gì?** Đây là câu hỏi về evidence, coverage và release risk.

**Báo cáo kiểm thử (test report)** tổng hợp phạm vi, điều kiện chạy, trạng thái test, kết quả, bằng chứng và các giới hạn của một lần hoặc một giai đoạn kiểm thử. Người đọc cần hiểu định nghĩa trạng thái và mẫu số trước khi diễn giải tỷ lệ.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ error, defect và failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Thực hành tổng hợp**, tập trung vào việc đọc báo cáo có ca đạt, ca bị bỏ qua và ca thiếu bằng chứng để đưa ra nhận định có căn cứ.

Sau bài học, bạn có thể:

- Phân biệt PASS, FAIL, BLOCKED, SKIPPED, NOT RUN và INCONCLUSIVE.
- Nhận diện evidence missing dù công cụ đã hiển thị PASS.
- Phân biệt pass rate, execution rate, execution completion và mức hoàn tất báo cáo.
- Chọn đúng numerator, denominator, cohort và quy tắc tính.
- Đọc retry/rerun mà không che failure đầu tiên.
- Đánh giá ảnh hưởng của ca bị bỏ qua, chưa chạy hoặc không đủ bằng chứng theo risk.
- Xác định điều kiện release dựa trên kết quả, coverage gap và residual risk.
- Truyền đạt rõ phần đã xác minh, phần chưa biết và người cần quyết định.

## 2. Trạng thái test mô tả điều gì?

Các công cụ quản lý test có thể dùng tên trạng thái hơi khác nhau. Đội cần thống nhất định nghĩa nội bộ và ghi rõ trong báo cáo. Một cách phân loại thực dụng:

| Trạng thái | Ý nghĩa | Đã thực thi test? | Cách hiểu |
| --- | --- | --- | --- |
| **PASS** | Test đã chạy và actual đáp ứng expected theo tiêu chí đã xác định, evidence bắt buộc đầy đủ | Có | Có bằng chứng đạt trong phạm vi test |
| **FAIL** | Test đã chạy trong điều kiện hợp lệ nhưng actual không đáp ứng expected | Có | Có sai khác cần triage; có thể là defect sản phẩm hoặc lỗi test/oracle |
| **BLOCKED** | Không thể bắt đầu hoặc hoàn tất do thiếu điều kiện/phụ thuộc | Tùy thời điểm bị chặn | Chưa có kết luận về behavior cần kiểm tra |
| **SKIPPED** | Test được chủ động bỏ qua theo lựa chọn hoặc chính sách có ghi nhận | Không, theo nghĩa không thực hiện test objective | Phạm vi này chưa có bằng chứng từ lần chạy đó |
| **NOT RUN** | Test nằm trong phạm vi/kế hoạch nhưng chưa được bắt đầu | Không | Chưa có bằng chứng thực thi |
| **INCONCLUSIVE** | Đã thực hiện một phần hoặc toàn bộ nhưng không đủ căn cứ để kết luận PASS/FAIL | Thường có | Bằng chứng hoặc oracle chưa đủ tin cậy |

### 2.1. PASS

Một ca chỉ nên được coi là PASS khi:

- Điều kiện tiên quyết và dữ liệu ban đầu hợp lệ.
- Test thực hiện đúng hành động/steps.
- Expected result có căn cứ.
- Actual result đáp ứng expected.
- Các assertion quan trọng đã được kiểm tra.
- Evidence bắt buộc được lưu và truy nguyên.

Nếu công cụ chỉ kiểm tra HTTP 200 nhưng requirement yêu cầu order được ghi đúng, inventory giảm đúng một lần và payment không bị tạo trùng, status 200 không đủ để xác nhận toàn bộ behavior PASS.

### 2.2. FAIL

FAIL nghĩa là có sai khác giữa actual và expected trong điều kiện kiểm thử được xác nhận là hợp lệ. FAIL chưa tự động chứng minh sản phẩm có defect. Triage cần phân biệt:

- Product defect.
- Test script/assertion defect.
- Test data hoặc initial state không hợp lệ.
- Oracle/requirement sai hoặc chưa rõ.
- Environment/dependency issue.

Nếu test setup sai hoặc oracle không đáng tin, kết quả có thể phải chuyển thành INCONCLUSIVE sau khi điều tra.

### 2.3. BLOCKED

BLOCKED thường xảy ra khi điều kiện cần thiết không sẵn sàng:

- Environment không thể truy cập.
- Test account hoặc quyền chưa được cấp.
- Dependency sandbox ngừng hoạt động.
- Dữ liệu nền không được chuẩn bị.
- Build chưa được deploy.

BLOCKED không có nghĩa sản phẩm PASS hoặc FAIL. Cần ghi nguyên nhân, owner, thời điểm, bước bị chặn và kế hoạch xử lý.

Nếu test đã bắt đầu và thực hiện được một phần trước khi dependency lỗi, hãy ghi rõ phần đã thực hiện và phần chưa hoàn tất. Tùy quy ước, ca có thể vẫn là BLOCKED hoặc INCONCLUSIVE; không được bỏ mất bằng chứng đã thu được.

### 2.4. SKIPPED

SKIPPED là quyết định chủ động không thực thi một ca trong lần chạy hiện tại. Lý do có thể là:

- Test không liên quan đến thay đổi theo tiêu chí selection đã review.
- Test chỉ chạy theo lịch riêng.
- Test bị quarantine do đang điều tra flaky behavior.
- Một test khác thay thế có căn cứ trong phạm vi cụ thể.
- Thời gian hoặc tài nguyên không đủ và người phụ trách quyết định hoãn.

SKIPPED cần lý do, người quyết định và risk liên quan. Bỏ qua một ca không làm requirement được xác minh. Nếu ca thuộc risk High/Critical, việc skip có thể là khoảng trống release quan trọng.

### 2.5. NOT RUN

NOT RUN thường mô tả ca vẫn nằm trong kế hoạch hoặc phạm vi nhưng chưa được bắt đầu. Ví dụ:

- Pipeline chưa tới suite đó.
- Hết thời gian chạy.
- Test selection không đưa ca vào job.
- Người thực hiện chưa bắt đầu.

Khác biệt giữa SKIPPED và NOT RUN phụ thuộc quy ước công cụ/đội. Một số hệ thống dùng SKIPPED cho cả hai. Báo cáo phải định nghĩa cách phân biệt để người đọc không suy diễn.

### 2.6. INCONCLUSIVE

INCONCLUSIVE nghĩa là đã có hoạt động kiểm thử nhưng bằng chứng không đủ để kết luận. Ví dụ:

- Oracle chưa xác định vì requirement mơ hồ.
- Log hoặc observation point bị mất.
- Kết quả thay đổi giữa các lần chạy và chưa phân loại được.
- Environment drift làm mất tính hợp lệ của run.
- Assertion không bao phủ outcome cần xác minh.
- Dependency trả kết quả không thể đối chiếu với contract.

INCONCLUSIVE không phải PASS. Cũng không nhất thiết là product FAIL. Cần ghi rõ điều gì đã quan sát, vì sao chưa thể kết luận và bằng chứng nào còn thiếu.

## 3. Evidence missing: khi có kết quả nhưng thiếu bằng chứng

Một báo cáo có thể hiển thị PASS nhưng không có evidence bắt buộc. Đây là tình huống nguy hiểm vì màu xanh dễ tạo cảm giác kết luận đã được chứng minh.

**Evidence (bằng chứng kiểm thử)** là dữ liệu có thể kiểm tra lại để chứng minh điều kiện, hành động và kết quả của test. Tùy loại test, evidence có thể gồm:

- Request/response đã che thông tin nhạy cảm.
- Screenshot, video hoặc accessibility tree.
- Log, trace, correlation ID.
- Database state hoặc query read-only có kiểm soát.
- Event/message metadata.
- Assertion output, test runner report.
- Environment/build/config snapshot.
- Dữ liệu ban đầu và seed để tái hiện.

### 3.1. Kết quả và evidence là hai chiều riêng

Nên tách:

1. **Execution status:** test runner báo gì?
2. **Evidence status:** evidence bắt buộc có đầy đủ, đúng nguồn và truy nguyên được không?

Ví dụ:

| Execution status | Evidence status | Diễn giải cho quyết định |
| --- | --- | --- |
| PASS | Complete | Có thể tính là verified PASS nếu oracle và setup hợp lệ |
| PASS | Missing/incomplete | PASS danh nghĩa, nhưng chưa đủ căn cứ để coi là verified PASS |
| FAIL | Complete | Có evidence để triage sai khác |
| FAIL | Missing/incomplete | Có tín hiệu failure nhưng chưa đủ bằng chứng xác nhận nguyên nhân/kết quả |
| INCONCLUSIVE | Complete | Evidence có thể đầy đủ nhưng oracle hoặc điều kiện vẫn chưa cho kết luận |
| BLOCKED | Not applicable/partial | Ghi điều kiện khiến test không thể hoàn thành |

### 3.2. Xử lý PASS nhưng evidence thiếu

Ví dụ test kiểm tra thanh toán báo PASS, nhưng:

- Không lưu transaction ID.
- Không có response body.
- Không có audit/event record theo yêu cầu.
- Không biết build/config nào đã chạy.

Nếu evidence đó là bắt buộc để chứng minh transaction chỉ được ghi nhận một lần, không nên tính ca là verified PASS. Có thể giữ raw tool result là PASS để bảo toàn lịch sử, đồng thời gắn evidence status là MISSING và xếp ca vào nhóm chưa đủ bằng chứng/INCONCLUSIVE trong release assessment.

Không nên âm thầm sửa lịch sử tool result. Hãy bảo toàn raw outcome và ghi rõ cách diễn giải cho quyết định.

### 3.3. Evidence phải phù hợp với claim

Screenshot trang “Đặt hàng thành công” có thể chứng minh UI hiển thị thông báo. Nó không tự chứng minh:

- Order được commit bền vững.
- Payment chỉ được ghi một lần.
- Inventory được cập nhật đúng.
- Event được gửi tới consumer.

Mỗi claim cần điểm quan sát tương ứng. Evidence nhiều nhưng không liên quan vẫn không chứng minh được behavior cần thiết.

## 4. Phân biệt pass rate, execution rate và completion

Các tỷ lệ thường bị nhầm vì dùng cùng tập test nhưng mẫu số khác nhau. Trước khi đọc phần trăm, hãy hỏi: numerator là gì, denominator là gì, test nào được đưa vào mẫu số và retry được đếm ra sao?

### 4.1. Pass rate

Một cách tính phổ biến là tỷ lệ PASS trong số các ca có kết quả kết luận PASS hoặc FAIL:

\[
\text{Pass Rate} =
\frac{\text{Số ca PASS}}
{\text{Số ca PASS}+\text{Số ca FAIL}}
\times 100\%
\]

Đây là **pass rate among conclusive outcomes**. BLOCKED, SKIPPED, NOT RUN và INCONCLUSIVE không nằm trong mẫu số của công thức này. Vì vậy, pass rate cao có thể đi cùng execution rate thấp.

Nếu báo cáo có evidence missing, cần tách raw PASS khỏi verified PASS. Một cách diễn giải nghiêm ngặt là chỉ đưa PASS có evidence đầy đủ vào tử số; ca thiếu evidence chuyển sang nhóm chưa đủ bằng chứng trong decision view.

### 4.2. Execution rate

Một định nghĩa rõ ràng:

\[
\text{Execution Rate} =
\frac{\text{Số test case duy nhất đã bắt đầu thực thi}}
{\text{Tổng số test case trong phạm vi kế hoạch}}
\times 100\%
\]

Đơn vị đếm là test case duy nhất, không phải số lần thử. Một ca chạy ba lần vẫn chỉ là một ca đã được thực thi trong numerator. Nếu test bị BLOCKED trước khi bước thực thi bắt đầu, nó không được tính là started. Nếu đã bắt đầu rồi mới bị chặn, cần quy ước và báo cáo riêng.

### 4.3. Execution completion rate

Completion cũng có nhiều cách dùng. Để tránh mơ hồ, bài học dùng định nghĩa:

\[
\text{Execution Completion Rate} =
\frac{\text{Số ca đã bắt đầu và đạt trạng thái kết thúc}}
{\text{Số ca đã bắt đầu thực thi}}
\times 100\%
\]

Trạng thái kết thúc có thể là PASS, FAIL hoặc INCONCLUSIVE. Một ca đã kết thúc INCONCLUSIVE vẫn là execution đã hoàn tất về mặt thực thi, dù chưa có kết luận đạt/không đạt.

Chỉ số này trả lời “bao nhiêu ca đã bắt đầu không còn ở trạng thái đang chạy?”. Nó không có nghĩa mọi ca đều PASS.

### 4.4. Plan disposition completeness

Một chỉ số khác hữu ích cho quản lý kế hoạch:

\[
\text{Disposition Completeness} =
\frac{\text{Số ca trong phạm vi có trạng thái, lý do và owner phù hợp}}
{\text{Tổng số ca trong phạm vi}}
\times100\%
\]

SKIPPED, BLOCKED hoặc NOT RUN có thể có disposition đầy đủ nếu lý do, owner và bước tiếp theo được ghi rõ. Đây là mức hoàn tất báo cáo/kế hoạch, không phải mức hoàn tất kiểm thử.

Không gọi chỉ số này đơn giản là “test completion 100%” nếu người đọc có thể hiểu nhầm rằng mọi test đã được chạy.

### 4.5. Bảng so sánh

| Metric | Tử số | Mẫu số | Trả lời câu hỏi |
| --- | --- | --- | --- |
| Pass rate | PASS đủ điều kiện | PASS + FAIL đủ điều kiện | Trong các kết quả kết luận, bao nhiêu đạt? |
| Execution rate | Ca duy nhất đã bắt đầu | Tổng ca trong scope | Bao nhiêu phạm vi đã được thực thi? |
| Execution completion | Ca đã bắt đầu và kết thúc | Ca đã bắt đầu | Bao nhiêu execution đã có trạng thái kết thúc? |
| Disposition completeness | Ca có disposition đầy đủ | Tổng ca trong scope | Bao nhiêu ca đã được giải trình trạng thái? |
| Verified-pass share | PASS có evidence đầy đủ | Tổng ca trong scope | Bao nhiêu phạm vi đã có bằng chứng đạt? |

Các metric này không thay thế nhau. Báo cáo nên hiển thị tên và mẫu số thay vì chỉ hiển thị một phần trăm.

## 5. Một báo cáo mẫu có PASS, SKIPPED và evidence missing

Giả sử release candidate có 40 test case trong scope. Sau một vòng chạy, báo cáo thô ghi:

| Trạng thái thô | Số ca | Ghi chú |
| --- | ---: | --- |
| PASS | 22 | Trong đó 3 ca thiếu evidence bắt buộc |
| FAIL | 3 | Có sai khác cần triage |
| BLOCKED | 4 | Dependency/environment chặn trước khi thực thi |
| SKIPPED | 5 | Chủ động bỏ qua có ghi lý do |
| NOT RUN | 3 | Chưa bắt đầu do hết thời gian |
| INCONCLUSIVE | 3 | Đã chạy nhưng không đủ căn cứ kết luận |
| **Tổng** | **40** | Toàn bộ scope đã có trạng thái thô |

Trong 22 ca PASS:

- 19 ca có evidence đầy đủ và oracle hợp lệ.
- 3 ca thiếu log hoặc observation bắt buộc.

Với góc nhìn release decision, 3 ca PASS thiếu evidence không được xem là verified PASS. Giữ nguyên raw tool status là PASS, nhưng chuyển cách diễn giải của chúng sang “chưa đủ bằng chứng/INCONCLUSIVE” cho đến khi evidence được khôi phục hoặc test được chạy lại hợp lệ.

### 5.1. Bảng trạng thái dùng cho quyết định

| Nhóm quyết định | Số ca | Ý nghĩa |
| --- | ---: | --- |
| Verified PASS | 19 | PASS và evidence đầy đủ |
| FAIL | 3 | Sai khác cần xử lý/triage |
| INCONCLUSIVE | 6 | 3 ca inconclusive ban đầu + 3 ca thiếu evidence |
| BLOCKED | 4 | Không thể thực thi do điều kiện chặn |
| SKIPPED | 5 | Chủ động bỏ qua |
| NOT RUN | 3 | Chưa bắt đầu |
| **Tổng** | **40** | Đủ 40 ca |

### 5.2. Tính các tỷ lệ

Số ca đã bắt đầu thực thi là:

\[
22\text{ PASS thô}+3\text{ FAIL}+3\text{ INCONCLUSIVE}=28
\]

Execution rate:

\[
\frac{28}{40}\times100\%=70\%
\]

Giả sử cả 28 ca đã bắt đầu đều đạt trạng thái kết thúc:

\[
\text{Execution Completion Rate}=\frac{28}{28}\times100\%=100\%
\]

Pass rate danh nghĩa từ raw result PASS/FAIL:

\[
\frac{22}{22+3}\times100\%=88\%
\]

Nhưng ba ca PASS thiếu evidence không đủ điều kiện verified. Verified pass rate trong các kết quả có bằng chứng kết luận:

\[
\frac{19}{19+3}\times100\%\approx86{,}4\%
\]

Verified-pass share trên toàn bộ scope:

\[
\frac{19}{40}\times100\%=47{,}5\%
\]

Các tỷ lệ trả lời những câu hỏi khác nhau. Không nên chọn con số 88% rồi gọi đó là “coverage” hoặc “mức độ an toàn”.

### 5.3. Điều báo cáo chưa nói hết

Ngay cả bảng trên vẫn chưa đủ để quyết định release. Cần biết:

- Ba FAIL có severity và impact thế nào?
- Bốn BLOCKED có thuộc payment, security hoặc dữ liệu quan trọng không?
- Năm SKIPPED có được review và có risk owner chấp nhận không?
- Ba NOT RUN là test phụ hay gate bắt buộc?
- Sáu INCONCLUSIVE có thể được giải quyết bằng cách lấy lại evidence hay phải làm rõ oracle?
- Có test nào được rerun và kết quả lần đầu ra sao?
- Build/config/data của lần chạy có hợp lệ không?

## 6. Đếm test case, test execution và retry

Một test case có thể được thực thi nhiều lần. Nếu không phân biệt case với execution attempt, số liệu dễ bị thổi phồng.

### 6.1. Ba đơn vị cần tách

- **Test case:** điều kiện/hành vi được thiết kế để kiểm tra.
- **Execution:** một lần chạy test case trên build, data và environment cụ thể.
- **Attempt/retry:** một lần thử trong chuỗi chạy lại của cùng execution hoặc cùng test case theo quy ước runner.

Ví dụ TC-PAY-07 chạy lần đầu FAIL do timeout, retry lần hai PASS, retry lần ba PASS. Đây vẫn là một test case đã thực thi; báo cáo cần giữ cả ba attempts.

### 6.2. Không ghi đè kết quả đầu tiên

| Test case | Attempt 1 | Attempt 2 | Kết quả tổng hợp nên thể hiện |
| --- | --- | --- | --- |
| TC-01 | PASS | Không retry | PASS, 1 attempt |
| TC-02 | FAIL | PASS | PASS after retry / flaky candidate; giữ failure đầu |
| TC-03 | BLOCKED | Không retry | BLOCKED; không có bằng chứng behavior |
| TC-04 | INCONCLUSIVE | INCONCLUSIVE | Chưa có kết luận |
| TC-05 | FAIL | FAIL | FAIL; hai attempts |

Nếu test chỉ PASS sau retry, không nên trình bày như một first-pass PASS. Failure đầu tiên có thể là defect thật, race condition hoặc môi trường chập chờn.

### 6.3. Công thức cần nói rõ có tính attempts hay unique cases

Ví dụ:

- Unique-case execution rate: 28/40 = 70%.
- Attempt count: có thể là 34 vì một số ca chạy lại.
- First-pass rate: số ca PASS ở attempt đầu / số ca có attempt đầu đủ điều kiện.
- Retry recovery rate: số ca FAIL/ERROR ban đầu nhưng PASS ở retry / số ca được retry.

Retry recovery rate không phải pass rate tổng và cũng không chứng minh test ổn định. Cần theo dõi flaky rate và nguyên nhân retry.

### 6.4. Rerun có thể che failure

Không nên cấu hình pipeline chỉ giữ kết quả cuối cùng rồi bỏ attempt đầu. Hãy lưu:

- Kết quả mỗi attempt.
- Timestamp và environment.
- Build/config/data.
- Lý do retry.
- Người hoặc rule quyết định retry.
- Kết quả cuối và trạng thái ổn định.

## 7. Đọc evidence gap theo mức độ quan trọng

Không phải mọi evidence missing đều có cùng hậu quả. Mất screenshot của một nhãn phụ có thể ít rủi ro hơn mất transaction ID của test chống thanh toán trùng.

### 7.1. Phân loại evidence

| Evidence | Claim có thể hỗ trợ | Giới hạn |
| --- | --- | --- |
| Screenshot | UI hiển thị nội dung/trạng thái tại thời điểm chụp | Không chứng minh persistence hoặc side effect backend |
| API request/response | Contract và phản hồi API | Không tự chứng minh dữ liệu commit bền vững |
| Database state | Trạng thái bản ghi tại điểm quan sát | Cần hiểu transaction, replica lag và quyền truy cập |
| Event/message record | Event được tạo/nhận theo metadata | Chưa chắc consumer xử lý đúng nếu không quan sát state sau |
| Log/trace | Đường đi request và lỗi liên quan | Sampling hoặc thiếu correlation có thể làm evidence không đầy đủ |
| Test runner report | Steps, assertions và kết quả | Không xác nhận requirement/oracle đúng |
| Environment manifest | Build, config, dependency và điều kiện chạy | Không chứng minh behavior nếu thiếu output evidence |

### 7.2. Mức độ thiếu evidence

- **Critical evidence missing:** không thể xác minh một control quan trọng, ví dụ idempotency hoặc tenant isolation.
- **Material evidence missing:** ảnh hưởng đáng kể đến kết luận hoặc khả năng tái hiện.
- **Minor evidence missing:** thiếu thông tin phụ, nhưng các assertion và bằng chứng chính vẫn đủ theo tiêu chí đã định nghĩa.

Phân loại phải dựa trên claim và risk, không dựa trên loại file. Một screenshot có thể là evidence chính cho visual requirement nhưng chỉ là evidence phụ cho transaction integrity.

### 7.3. Khôi phục evidence hay chạy lại?

Có thể khôi phục evidence nếu:

- Log/trace còn lưu và liên kết được với đúng run.
- Artifact có timestamp, build, test ID và correlation ID.
- Nguồn evidence đáng tin và chưa bị biến đổi.

Nên chạy lại nếu:

- Không thể xác định evidence thuộc run nào.
- Initial state hoặc build/config không còn rõ.
- Evidence bắt buộc chưa từng được thu thập.
- Kết quả cần xác minh có thể tái tạo an toàn.

Không tạo evidence hồi tố bằng cách chạy một test khác rồi gắn nhầm vào run cũ.

## 8. Đánh giá SKIPPED, BLOCKED và NOT RUN theo risk

Một ca bị bỏ qua có thể là quyết định hợp lý nếu rủi ro thấp và lý do được chấp nhận. Nhưng nếu ca thuộc release gate hoặc risk High/Critical, nó có thể khiến quyết định release chưa đủ căn cứ.

### 8.1. Bảng đánh giá

| Trạng thái | Câu hỏi cần hỏi | Hành động |
| --- | --- | --- |
| SKIPPED | Ai quyết định skip? Có thay thế tương đương? Risk nào chưa có bằng chứng? | Ghi rationale, owner và residual risk |
| BLOCKED | Điều kiện nào chặn? Có thể khắc phục hoặc dùng môi trường thay thế? | Khôi phục dependency, reschedule hoặc ghi blocker |
| NOT RUN | Vì sao chưa bắt đầu? Có phải gate bắt buộc? | Ưu tiên chạy, loại khỏi scope có phê duyệt hoặc chấp nhận risk |
| INCONCLUSIVE | Thiếu oracle, evidence hay điều kiện? | Bổ sung căn cứ, chạy lại hoặc làm rõ requirement |
| PASS evidence missing | Claim nào chưa được chứng minh? | Khôi phục evidence hoặc chạy lại với observation đúng |

### 8.2. Không phải skip nào cũng giống nhau

Ví dụ:

- Skip test trên browser không còn được hỗ trợ có thể hợp lý nếu support policy được xác nhận.
- Skip test callback duplicate vì sandbox không hỗ trợ là một khoảng trống tích hợp; cần test thay thế hoặc risk control.
- Skip tenant isolation vì “đã test tháng trước” có thể không hợp lý nếu code authorization vừa thay đổi.

Rationale phải gắn với change impact và risk hiện tại.

### 8.3. BLOCKED không phải là “không có lỗi”

Nếu payment sandbox không hoạt động, test callback chưa thể kết luận. Không có failure quan sát được vì test chưa đi qua behavior cần kiểm tra. Không được biến BLOCKED thành PASS hoặc dùng nó như bằng chứng rằng payment hoạt động.

## 9. Đọc pass rate và execution rate cùng nhau

Hai tỷ lệ có thể tạo ra những câu chuyện rất khác.

| Pass rate | Execution rate | Cách diễn giải ban đầu |
| --- | --- | --- |
| Cao | Cao | Có nhiều test đã chạy và phần kết luận có tỷ lệ PASS cao; vẫn cần xem risk, evidence và severity |
| Cao | Thấp | Phần nhỏ đã chạy có thể PASS, nhưng phần lớn scope chưa được thực thi |
| Thấp | Cao | Nhiều test đã chạy và phát hiện nhiều sai khác; cần triage, không che bằng cách giảm scope |
| Thấp | Thấp | Bằng chứng hạn chế và phần đã chạy có nhiều vấn đề; uncertainty cao |

### 9.1. Ví dụ hai release

| Metric | Release A | Release B |
| --- | ---: | ---: |
| Planned cases | 100 | 100 |
| Started unique cases | 95 | 40 |
| PASS đủ evidence | 90 | 40 |
| FAIL | 5 | 0 |
| Pass rate trong PASS + FAIL | 94,7% | 100% |
| Execution rate | 95% | 40% |

Release B có pass rate 100%, nhưng chỉ thực thi 40% scope. Nếu 60 ca chưa chạy chứa payment, security và migration risks, không thể kết luận B có chất lượng cao hơn A.

### 9.2. Tỷ lệ cao không nói lên severity

Một test FAIL về màu sắc có thể có impact thấp. Một test FAIL về phân quyền tenant có thể có impact nghiêm trọng. Báo cáo cần hiển thị:

- Số lượng FAIL.
- Severity/impact.
- Risk ID và requirement liên quan.
- Trạng thái xử lý.
- Có workaround/control nào không.

## 10. Worked example: quyết định release từ báo cáo có evidence gap

Giả sử nhóm chuẩn bị phát hành một thay đổi checkout và payment. Test plan có 40 ca. Báo cáo thô và decision view ở mục 5 cho thấy:

- 19 verified PASS.
- 3 FAIL.
- 6 INCONCLUSIVE (gồm 3 ca oracle/evidence chưa đủ và 3 ca khác không thể kết luận).
- 4 BLOCKED.
- 5 SKIPPED.
- 3 NOT RUN.

### 10.1. Xem chi tiết theo risk

| Risk | Test/status | Evidence | Mức ảnh hưởng |
| --- | --- | --- | --- |
| Tính phí tại ngưỡng | PASS | Calculation breakdown và policy version đầy đủ | High risk đã có bằng chứng cho các biên đã chạy |
| Payment callback duplicate | BLOCKED | Sandbox không phát được callback lặp | High risk chưa được xác minh |
| Tenant isolation | SKIPPED | Không có negative access test trong run | Critical/High tùy dữ liệu và policy |
| Order persistence | PASS danh nghĩa | Thiếu DB state evidence | Chưa đủ chứng minh commit đúng |
| Voucher retry | FAIL | Trace cho thấy usage count tăng hai lần | High risk, defect cần triage |
| Browser cũ | NOT RUN | Không có execution | Có thể thấp hơn, phụ thuộc support policy |

### 10.2. Điều gì có thể kết luận?

Có thể kết luận:

- Các ca tính phí tại những biên đã chạy PASS với evidence đầy đủ.
- Có một failure liên quan voucher retry cần điều tra.
- Callback duplicate bị BLOCKED nên chưa có bằng chứng.
- Tenant isolation bị SKIPPED nên chưa được xác minh trong run này.
- Order persistence có raw PASS nhưng evidence bắt buộc bị thiếu.

Không thể kết luận:

- Toàn bộ checkout/payment đã được xác minh.
- Callback duplicate được xử lý an toàn.
- Không có lỗi phân quyền tenant.
- Order được commit bền vững chỉ dựa trên response PASS.
- Release có thể phát hành chỉ vì pass rate danh nghĩa cao.

### 10.3. Quyết định release minh họa

Với dữ kiện trên, một quyết định thận trọng là **chưa cho phép full rollout** cho đến khi:

1. Failure voucher retry được phân loại và sửa hoặc có quyết định risk rõ ràng.
2. Tenant isolation có bằng chứng phù hợp hoặc có biện pháp giới hạn exposure được người có thẩm quyền chấp nhận.
3. Callback duplicate được kiểm tra bằng môi trường/scenario thay thế đáng tin hoặc được ghi nhận là residual risk với control phù hợp.
4. Evidence order persistence được khôi phục từ nguồn hợp lệ hoặc test được chạy lại.

Nếu tổ chức cân nhắc rollout giới hạn, cần có feature flag, monitoring, rollback/disable condition, owner trực và risk acceptance rõ ràng. Điều kiện này không biến các ca BLOCKED/SKIPPED thành PASS; nó chỉ là một cách quản lý exposure trong khi khoảng trống còn tồn tại.

### 10.4. Mẫu thông điệp release

> **Trạng thái kiểm thử:** 40 ca trong scope; 28 ca đã bắt đầu thực thi (execution rate 70%). Có 19 verified PASS, 3 FAIL và 6 INCONCLUSIVE theo decision view. Bốn ca BLOCKED, năm ca SKIPPED và ba ca NOT RUN.
>
> **Bằng chứng:** Ba ca có raw PASS thiếu evidence bắt buộc nên chưa được tính là verified PASS. Evidence order persistence cần được khôi phục hoặc test lại.
>
> **Rủi ro còn lại:** Callback duplicate và tenant isolation chưa được xác minh; voucher retry có failure cần triage. Đây là các rủi ro liên quan giao dịch và quyền truy cập.
>
> **Quyết định đề xuất:** Chưa full rollout. Chỉ xem xét rollout giới hạn khi các điều kiện kiểm soát, monitoring, rollback và người chấp nhận residual risk đã được xác định. Người có thẩm quyền cần ghi quyết định và rationale.

Đây là ví dụ học tập. Quyết định release thực tế phải dựa trên policy, severity, governance và bằng chứng của hệ thống cụ thể.

## 11. Denominator: mẫu số phải phù hợp với câu hỏi

Một trong những lỗi phổ biến nhất là thay mẫu số mà không nói rõ.

### 11.1. Các tập hợp thường gặp

- **Planned scope:** toàn bộ test case được xác định thuộc phạm vi.
- **Selected scope:** tập test được chọn cho lần chạy.
- **Eligible cases:** các ca có đủ điều kiện để bắt đầu theo rule đã thống nhất.
- **Started cases:** ca đã bắt đầu thực thi ít nhất một lần.
- **Conclusive outcomes:** ca có kết quả PASS hoặc FAIL đủ điều kiện.
- **Verified outcomes:** kết quả có evidence và oracle đủ tin cậy.
- **Attempts:** tổng số lần thực thi, bao gồm retry theo cách đếm đã chọn.

Không được dùng các tập hợp này thay thế nhau mà không đổi tên metric.

### 11.2. Ví dụ thay mẫu số làm thay đổi tỷ lệ

Có 40 ca trong scope:

- 28 ca đã bắt đầu.
- 22 raw PASS, 3 FAIL, 3 INCONCLUSIVE.
- 4 BLOCKED, 5 SKIPPED, 3 NOT RUN.
- Trong 22 raw PASS có 3 ca thiếu evidence.

Các phép tính:

| Metric | Công thức | Kết quả |
| --- | --- | ---: |
| Raw tool pass rate | 22 / (22 + 3) | 88,0% |
| Verified pass rate | 19 / (19 + 3) | 86,4% |
| Execution rate | 28 / 40 | 70,0% |
| Verified-pass share of scope | 19 / 40 | 47,5% |
| Execution completion | 28 / 28 nếu cả 28 đã kết thúc | 100% |
| Disposition completeness | 40 / 40 nếu mọi ca có status/reason/owner phù hợp | 100% |

Không có phép tính nào sai nếu định nghĩa đúng. Sai lầm là gọi tất cả bằng “completion” hoặc “coverage” mà không nêu mẫu số.

### 11.3. Xử lý ca ngoài scope

Nếu một test được loại khỏi release scope theo quyết định hợp lệ, hãy:

- Ghi lý do và người phê duyệt.
- Ghi risk/requirement liên quan.
- Tách khỏi denominator nếu định nghĩa metric là selected scope.
- Vẫn giữ dấu vết trong planned scope/history khi cần quản lý gap.

Không âm thầm loại test khỏi mẫu số để tăng pass rate hoặc execution rate.

## 12. Retry, rerun và trạng thái cuối

Retry là lần chạy lại sau một kết quả trước đó. Có thể do tool tự động, người vận hành hoặc pipeline policy.

### 12.1. Phân biệt các trường hợp

| Chuỗi kết quả | Cách ghi nhận phù hợp |
| --- | --- |
| PASS → không retry | First-pass PASS |
| FAIL → PASS | PASS after retry; giữ failure đầu và điều tra flaky/product/environment |
| BLOCKED → PASS sau khi dependency hồi phục | Lần đầu BLOCKED, lần sau PASS; không gộp thành một PASS không chú thích |
| INCONCLUSIVE → PASS sau khi bổ sung evidence | Ghi lý do evidence mới và run nào cung cấp kết luận |
| FAIL → FAIL | Persistent failure, triage defect/test |
| PASS → FAIL | Không ổn định; điều tra data, state, concurrency và environment |

### 12.2. Chỉ tính một test case một lần trong execution rate

Nếu TC-12 chạy bốn attempts, numerator unique started cases vẫn tăng một. Attempts có metric riêng. Nếu đếm bốn lần như bốn test case, execution rate có thể vượt 100% hoặc tạo ảo giác coverage.

### 12.3. First-pass và final status

Nên lưu cả:

- First attempt status.
- Attempt count.
- Final status theo quy tắc tổng hợp.
- Flaky flag hoặc stability classification.
- Reason for retry.
- Evidence cho từng attempt.

Không xóa failure ban đầu khi attempt sau PASS.

## 13. Khi nào một ca PASS chưa đủ để xác minh requirement?

Ngay cả khi evidence đầy đủ, test vẫn có thể không đủ mạnh nếu:

- Requirement mơ hồ hoặc lỗi thời.
- Expected result được lấy từ implementation đang test.
- Test data không kích hoạt đúng phân vùng.
- Assertion chỉ kiểm tra status code.
- Không kiểm tra state hoặc side effect quan trọng.
- Môi trường khác mục tiêu ở chiều có ảnh hưởng.
- Scope bỏ qua actor, tenant, role hoặc trạng thái rủi ro cao.

Vì vậy, verified PASS cần cả ba thành phần:

1. **Execution validity:** test đã chạy trong điều kiện hợp lệ.
2. **Oracle validity:** expected/criterion có căn cứ.
3. **Evidence sufficiency:** có bằng chứng phù hợp để kiểm tra kết luận.

Nếu một thành phần thiếu, cần hạ mức tin cậy hoặc chuyển sang INCONCLUSIVE theo quy ước.

## 14. Những lỗi thường gặp khi đọc báo cáo

| Sai lầm | Vì sao sai | Cách đọc đúng |
| --- | --- | --- |
| Pass rate 90% nghĩa là 90% scope đã chạy | Pass rate có thể chỉ dùng PASS + FAIL | Xem execution rate và mẫu số |
| PASS của tool luôn là verified PASS | Có thể thiếu evidence hoặc oracle sai | Kiểm tra evidence và test basis |
| SKIPPED nghĩa là không có rủi ro | Skip chỉ là quyết định không chạy | Xem reason, risk và approver |
| BLOCKED được tính như PASS vì không thấy FAIL | Test chưa tạo bằng chứng behavior | Giữ BLOCKED và ghi dependency |
| NOT RUN giống PASS vì không có failure | Chưa có execution | Báo gap và lý do |
| INCONCLUSIVE được tính vào PASS | Không đủ căn cứ kết luận | Tách khỏi conclusive pass/fail |
| Retry PASS xóa FAIL lần đầu | Che flaky behavior hoặc defect | Giữ attempt history |
| Completion 100% nghĩa mọi test đã chạy | Có thể chỉ là disposition completeness | Ghi đúng tên metric và denominator |
| Evidence càng nhiều càng tốt | Evidence có thể không liên quan claim | Chọn evidence phù hợp với assertion |
| Tất cả FAIL là product defect | Có thể là test/oracle/data/environment issue | Triage trước khi quy nguyên nhân |
| Coverage tổng cao nên release an toàn | Có thể bỏ sót risk High/Critical | Đọc risk gaps và residual risk |

## 15. Quy trình đọc báo cáo và đưa ra nhận định

1. **Xác nhận scope:** tổng test case, test level/type, requirement và risk được đưa vào báo cáo.
2. **Xác nhận điều kiện chạy:** build, environment, configuration, data và thời gian.
3. **Đọc định nghĩa status:** PASS, FAIL, BLOCKED, SKIPPED, NOT RUN, INCONCLUSIVE.
4. **Kiểm tra evidence:** ca PASS có evidence bắt buộc không; evidence có đúng run không?
5. **Kiểm tra retry:** first attempt, số lần chạy và final status.
6. **Tính metric:** pass rate, execution rate, execution completion và disposition completeness với mẫu số riêng.
7. **Phân rã risk:** severity, requirement, component, role, state và dependency.
8. **Lập coverage gap:** ghi các ca chưa chạy, blocked, skipped hoặc inconclusive.
9. **Đánh giá residual risk:** xem hậu quả, exposure, controls và khả năng rollback.
10. **Đưa ra release communication:** nêu rõ đã xác minh, chưa xác minh và điều kiện quyết định.

### 15.1. Mẫu checklist review report

~~~text
Release/build:
Environment/configuration:
Test window:
Planned scope:

Status counts:
  PASS:
  FAIL:
  BLOCKED:
  SKIPPED:
  NOT RUN:
  INCONCLUSIVE:

Evidence:
  PASS with complete evidence:
  PASS with evidence missing:
  Required evidence sources:

Execution:
  Unique started cases:
  Total attempts:
  First-pass results:
  Retry outcomes:

Metrics:
  Pass rate + denominator:
  Execution rate + denominator:
  Execution completion + denominator:
  Disposition completeness + denominator:

Risk gaps:
  High/Critical:
  Medium/Low:
  Owner and due date:

Residual risk / controls:
Release decision / approver / rationale:
~~~

## 16. Bài tập thực hành

### Bài 1 — Đọc status và xác định execution

Một suite có 25 ca:

- 12 PASS.
- 2 FAIL.
- 3 BLOCKED trước khi test bắt đầu.
- 4 SKIPPED.
- 2 NOT RUN.
- 2 INCONCLUSIVE đã thực thi.

**Câu hỏi:** Có bao nhiêu ca đã bắt đầu? Execution rate là bao nhiêu? Vì sao BLOCKED trước khi bắt đầu không được tính vào started cases?

**Gợi ý:** Started = 12 + 2 + 2 = 16. Execution rate = 16/25 = 64%. Ba BLOCKED chưa bắt đầu behavior test; ghi riêng là blocked.

### Bài 2 — Tính pass rate đúng mẫu số

Trong 16 ca đã bắt đầu ở Bài 1, có 12 PASS, 2 FAIL và 2 INCONCLUSIVE.

**Câu hỏi:** Pass rate among conclusive outcomes là bao nhiêu? Có được nói 75% toàn bộ scope đã PASS không?

**Gợi ý:** Pass rate = 12/(12+2) ≈ 85,7%. Không thể nói 75% toàn scope đã PASS; 12/25 = 48% là verified/pass share nếu cả 12 PASS có evidence đầy đủ.

### Bài 3 — Xử lý PASS nhưng thiếu evidence

Một test báo PASS nhưng không lưu response body và transaction ID, trong khi requirement yêu cầu chứng minh giao dịch chỉ được tạo một lần.

**Câu hỏi:** Bạn sẽ giữ status và diễn giải thế nào?

**Gợi ý:** Bảo toàn raw tool result PASS, gắn evidence status MISSING; trong decision view không tính là verified PASS và xếp INCONCLUSIVE/chưa đủ bằng chứng cho đến khi khôi phục evidence hợp lệ hoặc chạy lại.

### Bài 4 — Đọc retry

TC-09 có chuỗi FAIL → PASS → PASS. Dashboard chỉ hiển thị PASS.

**Câu hỏi:** Thông tin nào bị mất? Cần bổ sung metric hoặc evidence nào?

**Gợi ý:** Mất first-run failure, retry count, timing và stability signal. Lưu attempt history, first-pass rate, rerun/flaky rate và triage failure đầu.

### Bài 5 — Đánh giá skipped risk

Hai ca SKIPPED:

- Test font trên browser đã hết thời hạn hỗ trợ theo policy.
- Test ngăn user tenant A đọc order tenant B bị skip vì hết thời gian.

**Câu hỏi:** Hai quyết định có mức rủi ro giống nhau không? Cần ghi gì?

**Gợi ý:** Không. Ca browser có thể được loại khỏi scope nếu support policy và approver xác nhận. Tenant isolation là security risk; cần test thay thế, kiểm soát exposure hoặc quyết định risk có thẩm quyền. Ghi rationale, owner và residual risk.

### Bài 6 — Đưa ra quyết định release

Một release có 90% pass rate trong PASS + FAIL, execution rate 55%, ba ca High risk BLOCKED và một ca PASS thiếu evidence. Hãy viết kết luận ngắn cho release owner.

**Gợi ý:** Nêu rõ 90% chỉ áp dụng trên kết quả kết luận; 55% scope đã bắt đầu; ba High risk chưa có bằng chứng do BLOCKED; một PASS thiếu evidence chưa phải verified PASS. Đề xuất hành động hoặc điều kiện trước release, không kết luận an toàn từ pass rate.

## 17. Checklist cuối cùng khi đọc báo cáo

- [ ] Tổng scope và test selection được xác định.
- [ ] Định nghĩa từng trạng thái phù hợp với quy ước đội.
- [ ] PASS có expected hợp lệ và evidence bắt buộc.
- [ ] FAIL được triage, không tự động coi mọi FAIL là product defect.
- [ ] BLOCKED, SKIPPED, NOT RUN và INCONCLUSIVE được tách riêng.
- [ ] Evidence missing được gắn cờ và không bị tính thành verified PASS.
- [ ] Pass rate nêu rõ numerator/denominator.
- [ ] Execution rate đếm unique test cases đã bắt đầu.
- [ ] Completion được định nghĩa cụ thể, không dùng từ mơ hồ.
- [ ] Retry/attempt history được giữ lại.
- [ ] Coverage gap được phân rã theo risk và severity.
- [ ] Residual risk, owner và controls được ghi.
- [ ] Release communication không suy rộng quá bằng chứng.

## 18. Ghi nhớ

**Một báo cáo kiểm thử tốt phải cho biết không chỉ bao nhiêu ca PASS, mà còn bao nhiêu ca đã thực thi, bao nhiêu ca bị bỏ qua hoặc bị chặn, và bao nhiêu kết quả chưa có đủ bằng chứng.** Pass rate, execution rate, execution completion và disposition completeness có mẫu số khác nhau; phải ghi rõ cách tính. Retry không xóa failure đầu tiên, còn PASS thiếu evidence không phải verified PASS.

Khi đọc báo cáo, hãy kiểm tra scope, trạng thái, evidence, retry, denominator và risk gaps trước khi kết luận. Release decision cần nêu phần đã xác minh, phần chưa biết, residual risk, biện pháp kiểm soát và người có thẩm quyền quyết định. **Kết luận đáng tin không phải là một tỷ lệ xanh đẹp mắt, mà là mô tả trung thực điều đã được chứng minh và điều vẫn cần được xử lý.**
