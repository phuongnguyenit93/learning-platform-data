# Lỗi còn lọt, thời gian phản hồi và độ ổn định của bộ kiểm thử

## 1. Vì sao cần đo lỗi còn lọt, thời gian phản hồi và độ ổn định?

Một nhóm phát triển hoàn thành release mới. Báo cáo cho thấy 98% test tự động PASS, thời gian chạy pipeline trung bình là 12 phút và bộ kiểm thử có 1.200 test case. Tuy nhiên, sau khi phát hành, khách hàng phát hiện lỗi tính phí ở một nhóm tài khoản. Khi điều tra, nhóm nhận ra:

- Các test trước release chưa có dữ liệu cho nhóm tài khoản đó.
- Pipeline thường mất 12 phút nhưng một số lần phải chờ runner hơn 20 phút.
- Một số test lúc PASS, lúc FAIL trên cùng build; nhóm thường rerun cho đến khi xanh.
- Dashboard chỉ hiển thị tỷ lệ PASS cuối cùng nên không cho thấy số lần rerun và lỗi bị bỏ qua.

Những con số ban đầu không đủ để đánh giá hiệu quả kiểm thử. Số lượng test lớn hoặc tỷ lệ PASS cao không chứng minh rủi ro đã được kiểm soát. Một bộ kiểm thử có giá trị cần giúp phát hiện lỗi trước khi chúng gây tác động, trả kết quả đủ nhanh để nhóm hành động và tạo ra kết quả ổn định để mọi người tin cậy.

Ba góc nhìn trong bài học:

1. **Lỗi còn lọt (escaped defects/defect leakage):** lỗi được phát hiện ở giai đoạn muộn hơn hoặc sau khi phần mềm đã phát hành, dù có cơ hội phát hiện sớm hơn.
2. **Thời gian phản hồi (feedback/response time):** khoảng thời gian từ khi có thay đổi hoặc bắt đầu kiểm thử đến khi người liên quan nhận được kết quả đủ tin cậy để quyết định bước tiếp theo. Trong một số bài kiểm thử hiệu năng, response time còn chỉ độ trễ phản hồi của chính ứng dụng; cần phân biệt hai nghĩa này.
3. **Độ ổn định của bộ kiểm thử (test suite stability):** mức độ kết quả kiểm thử nhất quán khi chạy lại trong những điều kiện tương đương, không bị nhiễu bởi test flaky, dữ liệu dùng chung hoặc môi trường không ổn định.

Ba góc nhìn bổ sung cho nhau. Lỗi còn lọt phản ánh khoảng trống phát hiện; thời gian phản hồi phản ánh tốc độ nhận bằng chứng; độ ổn định phản ánh mức độ có thể tin vào bằng chứng đó.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng kiểm thử từ error, defect và failure đến verification, validation, cấp độ và loại kiểm thử; biết thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá coverage theo rủi ro. Bài học thuộc chương **Độ bao phủ và số liệu**, tập trung vào cách định nghĩa, tính và diễn giải các chỉ số lỗi còn lọt, thời gian phản hồi và độ ổn định để cải thiện hoạt động kiểm thử.

Sau bài học, bạn có thể:

- Giải thích escaped defect, defect leakage và phân biệt với defect reopen, duplicate hoặc lỗi mới.
- Xác định cohort, giai đoạn phát hiện và mẫu số phù hợp trước khi tính tỷ lệ lỗi còn lọt.
- Đọc chỉ số theo số lượng, mức nghiêm trọng, phạm vi ảnh hưởng và rủi ro.
- Đo thời gian phản hồi của pipeline/test feedback bằng các mốc thời gian có ý nghĩa.
- Phân biệt thời gian phản hồi của kiểm thử với response time của ứng dụng.
- Đo flaky rate, first-pass rate, rerun rate và các dấu hiệu test suite thiếu ổn định.
- Phân loại failure do sản phẩm, test, dữ liệu, môi trường hoặc hạ tầng.
- Thiết kế dashboard và hành động cải tiến dựa trên xu hướng, không chạy theo một con số đơn lẻ.

## 2. Lỗi còn lọt là gì?

**Escaped defect** là defect chỉ được phát hiện ở một giai đoạn muộn hơn so với giai đoạn mà đội kỳ vọng có thể phát hiện, chẳng hạn lỗi chỉ được tìm thấy trong system test, UAT hoặc production sau khi đã đi qua các hoạt động kiểm thử trước đó.

**Defect leakage** mô tả hiện tượng defect lọt qua một ranh giới kiểm soát hoặc một giai đoạn kiểm thử rồi được phát hiện ở giai đoạn sau. Trong một số tổ chức, escaped defect chỉ dùng cho lỗi được khách hàng hoặc production phát hiện; tổ chức khác dùng cho cả lỗi lọt từ unit sang integration, từ system sang UAT hoặc từ UAT sang production. Vì cách dùng khác nhau, nhóm cần định nghĩa rõ ranh giới báo cáo.

Ví dụ:

- Một lỗi trong hàm tính giảm giá không được unit test phát hiện nhưng integration test tìm thấy: lỗi đã lọt qua unit test.
- Một lỗi tích hợp giữa checkout và payment chỉ được UAT tìm thấy: lỗi đã lọt qua các test trước UAT.
- Một lỗi phân quyền chỉ được khách hàng phát hiện sau release: production escape.

Không phải mọi defect tìm thấy muộn đều chứng minh test trước đó được thiết kế sai. Có lỗi chỉ xuất hiện khi có dữ liệu, tải, hành vi người dùng hoặc dependency mà môi trường trước đó không tái hiện được. Chỉ số leakage là tín hiệu để điều tra khoảng trống, không phải kết luận tự động về lỗi cá nhân hay chất lượng của một nhóm.

### 2.1. Phân biệt các khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Escaped defect** | Defect được phát hiện sau ranh giới/giai đoạn kiểm soát đã định nghĩa | Lỗi chỉ được khách hàng báo sau release |
| **Defect leakage** | Defect đi qua một giai đoạn mà không được phát hiện rồi xuất hiện ở giai đoạn sau | Lỗi lọt từ component test sang system test |
| **Defect reopen** | Defect đã được đánh dấu resolved/closed nhưng được mở lại vì chưa sửa đúng hoặc tái xuất hiện | Bug đã fix nhưng vẫn tái hiện trên build mới |
| **Duplicate defect** | Báo cáo khác mô tả cùng một nguyên nhân gốc hoặc cùng một lỗi đã ghi nhận | Hai khách báo cùng lỗi tính phí |
| **New defect** | Một nguyên nhân lỗi khác, dù biểu hiện có thể giống defect cũ | Một lỗi mới trong luồng hoàn tiền |
| **Known issue** | Vấn đề đã được ghi nhận và chấp nhận/hoãn xử lý theo quyết định có thẩm quyền | Một giới hạn đã công bố trong release note |

Khi tính escaped defects, cần đếm defect gốc theo quy tắc đã thống nhất, không cộng mọi ticket, comment hoặc customer report như những defect độc lập.

### 2.2. Chọn ranh giới leakage

Trước khi đo, nhóm phải trả lời:

- Leakage từ giai đoạn nào sang giai đoạn nào?
- Chỉ tính lỗi được phát hiện sau release hay tính cả lỗi lọt giữa các cấp độ?
- Lỗi được phát hiện bởi QA, UAT, vận hành hay khách hàng có cùng cách phân loại không?
- Defect được tính theo ngày phát hiện, ngày mở ticket hay ngày xác nhận nguyên nhân?
- Lỗi có từ release trước nhưng chỉ được báo trong release hiện tại thuộc cohort nào?

Một định nghĩa mẫu:

> Production escape là defect được xác nhận có mặt trong một release đã phát hành và lần đầu được phát hiện sau khi release đó đến người dùng thật. Defect được gắn với release/change gây ra lỗi theo kết quả điều tra, không chỉ theo ngày ticket được tạo.

Định nghĩa phải được điều chỉnh theo quy trình của tổ chức và được dùng nhất quán qua các kỳ báo cáo.

## 3. Đo tỷ lệ lỗi còn lọt

Không có một công thức leakage duy nhất phù hợp với mọi tổ chức. Công thức chỉ có ý nghĩa khi mẫu số, cohort, thời gian quan sát và cách đếm defect được xác định rõ.

### 3.1. Tỷ lệ defect lọt qua release

Một công thức thường dùng cho một cohort release:

\[
\text{Production Escape Rate} =
\frac{\text{Số defect lần đầu phát hiện sau release}}
{\text{Tổng defect đã xác nhận thuộc cohort đó}}
\times 100\%
\]

Trong đó tổng defect thuộc cohort có thể bao gồm:

- Defect được phát hiện trước release.
- Defect được phát hiện trong UAT/release validation.
- Defect được phát hiện sau release trong cửa sổ quan sát đã định nghĩa.

Ví dụ, một release có 36 defect đã xác nhận: 30 được phát hiện trước khi phát hành và 6 được phát hiện sau release. Theo định nghĩa này:

\[
\frac{6}{30+6}\times100\% \approx 16{,}7\%
\]

Con số 16,7% chỉ có ý nghĩa nếu 36 defect được quy về cùng cohort và đã có đủ thời gian quan sát.

### 3.2. Tỷ lệ leakage giữa hai giai đoạn

Đội có thể đo leakage từ một giai đoạn cụ thể:

\[
\text{Stage Leakage Rate} =
\frac{\text{Defect lần đầu phát hiện sau giai đoạn}}
{\text{Tổng defect được xác nhận trong phạm vi cohort}}
\times100\%
\]

Ví dụ, trong một cohort có 20 defect liên quan đến component A:

- 14 defect được tìm thấy trong component test.
- 4 defect được tìm thấy trong integration test.
- 2 defect được tìm thấy trong system test.

Nếu đo leakage qua ranh giới component test, có 6 defect được phát hiện sau component test trên tổng 20 defect, tương đương 30%. Nếu đo leakage qua ranh giới integration test, có 2/20, tương đương 10%.

Không cộng hai tỷ lệ này thành 40% nếu chúng cùng dùng cohort và một defect có thể đi qua nhiều ranh giới. Cần định nghĩa rõ liệu chỉ tính giai đoạn phát hiện đầu tiên hay tính từng lần vượt qua một gate.

### 3.3. Defect Detection Effectiveness

Một cách nhìn bổ sung là tỷ lệ defect được phát hiện trước release trong tổng số defect đã biết của cohort:

\[
\text{Pre-release Detection Effectiveness} =
\frac{\text{Defect phát hiện trước release}}
{\text{Defect trước release}+\text{Defect escaped}}
\times100\%
\]

Nếu có 30 defect phát hiện trước release và 6 defect escaped, chỉ số là 83,3%. Với cùng cách phân loại và mẫu số, chỉ số này bổ sung cho production escape rate.

Không nên gọi mọi công thức khác nhau bằng cùng một tên mà không ghi cách tính. Một số tổ chức dùng tên Defect Removal Efficiency (DRE) với phạm vi defect và giai đoạn khác nhau; hãy ghi công thức ngay trong dashboard.

### 3.4. Ví dụ cohort release

| Release | Defect trước release | Defect escaped | Tổng defect đã biết | Escape rate |
| --- | ---: | ---: | ---: | ---: |
| R-101 | 42 | 3 | 45 | 6,7% |
| R-102 | 30 | 6 | 36 | 16,7% |
| R-103 | 48 | 2 | 50 | 4,0% |

R-102 có escape rate cao nhất trong ví dụ. Tuy nhiên, trước khi kết luận chất lượng giảm, cần kiểm tra:

- Quy mô thay đổi và độ phức tạp của release.
- Cửa sổ quan sát sau release có giống nhau không.
- Cách phân loại severity có nhất quán không.
- Có nhiều khách hàng sử dụng hơn nên khả năng phát hiện tăng không.
- R-102 có thêm tính năng hoặc vùng rủi ro mới không.
- Defect có được gắn đúng release gây ra không.

## 4. Đếm defect đúng cách

Chỉ số lỗi còn lọt dễ bị sai nếu dữ liệu defect không sạch.

### 4.1. Đếm nguyên nhân gốc thay vì số ticket

Một defect có thể tạo ra nhiều báo cáo:

- Nhiều khách hàng gửi ticket giống nhau.
- QA và support cùng mở issue.
- Một issue được tách thành nhiều ticket theo nền tảng.

Nếu chúng có cùng nguyên nhân gốc và cùng biểu hiện theo quy tắc tổ chức, cần liên kết duplicate và chỉ đếm defect gốc trong chỉ số. Ngược lại, hai lỗi có biểu hiện giống nhau nhưng nguyên nhân khác nhau có thể cần tính riêng.

### 4.2. Gắn defect với release/change gây ra lỗi

Defect có thể được phát hiện trong release R-105 nhưng thực tế đã tồn tại từ R-102. Nếu chỉ gắn theo ngày phát hiện, R-105 sẽ bị tính lỗi mà thay đổi của nó không gây ra. Cần phân biệt:

- **Detection release:** release mà defect được phát hiện.
- **Introduced release/change:** release hoặc change được xác định là đã đưa defect vào.
- **Affected versions:** các phiên bản có chứa defect.
- **Fix version:** phiên bản đã sửa defect.

Nếu chưa xác định được introduced release, đánh dấu unknown/pending attribution thay vì gán tùy tiện.

### 4.3. Xác định cửa sổ quan sát

Release mới phát hành một ngày chưa thể so sánh công bằng với release đã chạy ngoài production ba tháng. Đặt cửa sổ quan sát, ví dụ 30 ngày sau release, hoặc dùng một quy tắc theo mức sử dụng/số giao dịch.

Khi cửa sổ chưa kết thúc:

- Ghi số liệu là provisional.
- Nêu rõ số ngày đã quan sát.
- Không so sánh trực tiếp với cohort đã đủ thời gian.
- Cập nhật lại khi cửa sổ hoàn tất.

### 4.4. Severity và impact

Không phải mọi escaped defect có hậu quả như nhau. Nên phân tích ít nhất:

- Severity: mức độ nghiêm trọng theo tiêu chí defect management.
- Impact: số người dùng, giao dịch, tenant hoặc dữ liệu bị ảnh hưởng.
- Exposure: thời gian và mức độ lỗi tồn tại.
- Detectability: khả năng phát hiện bởi monitoring hoặc người dùng.
- Workaround: có cách giảm tác động hay không.

Một release có hai defect nghiêm trọng về thanh toán có thể rủi ro hơn release có mười defect hiển thị nhỏ, dù tổng số defect thấp hơn.

### 4.5. Severity-weighted escape rate

Đội có thể xây dựng chỉ số có trọng số để hỗ trợ ưu tiên:

\[
\text{Weighted Escape Share} =
\frac{\sum \text{Weight của escaped defects}}
{\sum \text{Weight của tất cả confirmed defects trong cohort}}
\times100\%
\]

Ví dụ tổ chức quy ước Critical = 8, High = 5, Medium = 2, Low = 1. Đây là trọng số nội bộ, không phải chuẩn phổ quát. Cần công bố trọng số và không dùng chỉ số này thay cho số lượng hoặc severity breakdown.

## 5. Đọc lỗi còn lọt theo nguyên nhân và ranh giới

Một tỷ lệ leakage cao chỉ cho biết có khoảng trống cần điều tra. Để cải thiện, cần biết defect lọt qua đâu và vì sao.

### 5.1. Nhóm nguyên nhân thường gặp

| Nhóm nguyên nhân | Ví dụ | Cơ hội cải thiện |
| --- | --- | --- |
| Requirement gap | Quy tắc nghiệp vụ chưa rõ hoặc thiếu acceptance criteria | Làm rõ requirement, ví dụ và decision table |
| Test design gap | Thiếu partition, boundary hoặc state transition | Review test basis và risk coverage |
| Test data gap | Không có dữ liệu cho tenant, role hoặc trạng thái hiếm | Bổ sung fixture/generator và dữ liệu đại diện |
| Environment gap | Test environment khác config/dependency production | Tăng fidelity ở chiều liên quan, thêm contract test |
| Automation gap | Test quan trọng chưa tự động hoặc không chạy trong gate | Đưa test phù hợp vào pipeline |
| Oracle gap | Expected result sai hoặc assertion yếu | Xác minh oracle và kiểm tra từng thành phần kết quả |
| Observability gap | Không có log/metric/trace để phát hiện sớm | Bổ sung monitoring và correlation |
| Process gap | Test bị bỏ qua, gate không được thực thi | Làm rõ ownership và release criteria |
| Concurrency/scale gap | Chỉ test dữ liệu nhỏ, không có request đồng thời | Thêm performance, stress hoặc concurrency test |

### 5.2. Root cause không phải lúc nào cũng là “QA bỏ sót”

Defect có thể bắt nguồn từ:

- Thiết kế hoặc requirement.
- Code, kiến trúc hoặc migration.
- Cấu hình và dependency.
- Dữ liệu production đặc thù.
- Tương tác giữa các service.
- Hành vi người dùng không được dự đoán.
- Monitoring hoặc quy trình phản hồi.

Không dùng escaped defect để quy trách nhiệm cho cá nhân. Mục tiêu là tìm điểm kiểm soát có thể cải thiện.

### 5.3. Phân tích Pareto

Nếu phần lớn leakage đến từ vài nguyên nhân, ưu tiên cải thiện những nguyên nhân đó. Ví dụ, trong 20 defect escaped:

- 8 defect do thiếu dữ liệu trạng thái/tenant.
- 5 defect do contract giữa hai service.
- 4 defect do rounding/biên.
- 3 defect do UI/browser.

Nhóm có thể ưu tiên dữ liệu/tenant và contract trước, nhưng cần cân nhắc severity. Một defect Critical về bảo mật vẫn có thể ưu tiên hơn nhóm lỗi số lượng lớn nhưng tác động thấp.

## 6. Thời gian phản hồi của hoạt động kiểm thử

Trong quản lý test, **feedback time** là thời gian từ một sự kiện kích hoạt kiểm thử đến khi người cần ra quyết định nhận được kết quả đủ tin cậy. Ví dụ:

- Từ khi push commit đến khi CI báo kết quả.
- Từ khi mở pull request đến khi có test gate result.
- Từ khi deploy test environment đến khi sanity result sẵn sàng.
- Từ khi defect được tái hiện đến khi có phân loại nguyên nhân ban đầu.

Feedback time quá dài làm developer chờ lâu, giảm số vòng phản hồi mỗi ngày và khiến lỗi được phát hiện muộn trong quá trình phát triển.

### 6.1. Phân rã thời gian phản hồi

Một pipeline có thể gồm:

1. Queue wait: chờ runner hoặc tài nguyên.
2. Environment/setup: khởi động service, database và test data.
3. Test execution: thực thi test.
4. Teardown/cleanup: dọn dữ liệu và tài nguyên.
5. Report/notification: tổng hợp kết quả và gửi tới người liên quan.

Tổng feedback time:

\[
\text{Feedback Time} =
\text{Queue}+\text{Setup}+\text{Execution}+\text{Teardown}+\text{Reporting}
\]

Nếu chỉ đo thời gian test execution, nhóm có thể bỏ sót phần queue hoặc setup đang chiếm phần lớn thời gian chờ.

### 6.2. Các chỉ số thời gian hữu ích

| Chỉ số | Định nghĩa | Câu hỏi |
| --- | --- | --- |
| Queue wait | Thời gian từ lúc job sẵn sàng đến lúc runner bắt đầu | Có thiếu runner hoặc giới hạn concurrency không? |
| Setup time | Thời gian chuẩn bị environment/data | Setup có quá phức tạp hoặc bị lặp không? |
| Test execution time | Thời gian thực thi các test | Suite nào hoặc test nào chậm? |
| End-to-end feedback time | Từ trigger đến kết quả cuối có thể hành động | Developer phải chờ bao lâu? |
| Time to first failure | Thời gian đến failure đầu tiên trong run | Có thể phát hiện lỗi sớm hơn không? |
| Time to detect | Thời gian từ khi defect được đưa vào đến khi phát hiện | Defect tồn tại bao lâu trước khi được tìm thấy? |
| Time to triage | Thời gian từ khi có failure đến khi xác định nhóm nguyên nhân/owner | Kết quả có đủ evidence để điều tra nhanh không? |
| Time to resolve | Thời gian từ khi defect được xác nhận đến khi có bản sửa được xác minh | Quá trình xử lý có bị nghẽn không? |

Các chỉ số trên có mốc bắt đầu/kết thúc khác nhau. Không cộng hoặc so sánh chúng như thể cùng đo một đại lượng.

### 6.3. Phân biệt feedback time và application response time

Hai khái niệm thường bị gọi chung là “response time”:

- **Test feedback time:** thời gian để bộ kiểm thử trả kết quả cho developer/QA.
- **Application response time:** thời gian ứng dụng phản hồi một request hoặc hành động người dùng.

Ví dụ, một API mất 300 ms để trả response nhưng pipeline mất 15 phút mới báo PASS/FAIL. Application response time là 300 ms; test feedback time là 15 phút. Cải thiện một chỉ số không tự động cải thiện chỉ số còn lại.

Nếu test suite dùng để đo performance, có thể báo cáo cả hai, nhưng phải đặt tên và đơn vị rõ ràng.

## 7. Đo thời gian phản hồi có ý nghĩa

### 7.1. Xác định mốc thời gian

Đối với CI:

- Trigger timestamp: commit/PR/job được tạo.
- Queue start: runner nhận job.
- Execution start/end.
- Result ready: report đã được tạo và có thể đọc.
- Notification delivered: người cần nhận đã được thông báo, nếu chỉ số đo tới đây.

Đối với defect:

- Introduced time: thời điểm change gây defect được merge/deploy, nếu xác định được.
- Detected time: thời điểm defect được phát hiện.
- Confirmed time: thời điểm defect được xác nhận.
- Resolved time: thời điểm bản sửa được xác minh.

Phải thống nhất timezone và nguồn timestamp. Không dùng thời điểm mở ticket làm detected time nếu defect đã được phát hiện từ trước nhưng ticket được tạo muộn.

### 7.2. Dùng percentile thay vì chỉ dùng trung bình

Thời gian pipeline thường có phân bố lệch: nhiều run nhanh nhưng một số run bị queue lâu hoặc timeout. Trung bình có thể che trải nghiệm ở đuôi phân bố.

- **Median/P50:** một nửa run hoàn tất nhanh hơn hoặc bằng giá trị này.
- **P90:** 90% run hoàn tất trong hoặc dưới thời gian này.
- **P95:** 95% run hoàn tất trong hoặc dưới thời gian này.
- **P99:** cho thấy đuôi rất chậm, hữu ích khi số run đủ lớn.

Ví dụ:

| Chỉ số | Feedback time |
| --- | ---: |
| P50 | 8 phút |
| P90 | 17 phút |
| P95 | 24 phút |
| P99 | 41 phút |

Nếu chỉ báo cáo trung bình 10 phút, nhóm có thể không nhận ra 10% run mất ít nhất 17 phút. Khi đặt mục tiêu, cần chọn percentile phù hợp với tần suất và mức độ quan trọng của pipeline.

### 7.3. Phân nhóm theo loại pipeline

Không nên gộp mọi job:

- Unit tests thường cần phản hồi nhanh.
- Component tests có thể lâu hơn vì setup.
- Integration tests có dependency thật.
- System/E2E tests thường chạy ít hơn và lâu hơn.
- Performance/security tests có thể chạy theo lịch hoặc gate riêng.

So sánh các pipeline cùng mục tiêu, quy mô và môi trường. Nếu gộp hết, một suite hiệu năng dài có thể làm chỉ số feedback của unit test trông xấu dù unit suite vẫn nhanh.

### 7.4. Đặt mục tiêu theo nhu cầu

Không có ngưỡng feedback time chung cho mọi dự án. Đội nên xác định:

- Loại thay đổi và mức rủi ro.
- Số vòng phản hồi cần thiết trong ngày.
- Thời gian chờ có thể chấp nhận với developer.
- Tài nguyên runner và dependency.
- Mức độ quan trọng của test gate.

Ví dụ mục tiêu nội bộ có thể là unit feedback P90 dưới 5 phút và PR gate P90 dưới 15 phút. Đây chỉ là ví dụ minh họa; không phải chuẩn áp dụng cho mọi đội.

## 8. Độ ổn định của bộ kiểm thử

**Test suite stability** là khả năng bộ kiểm thử tạo ra kết quả nhất quán khi chạy lại trên cùng build, cùng test data, cùng cấu hình và điều kiện tương đương.

Một test không ổn định có thể:

- PASS ở lần chạy đầu, FAIL ở lần sau mà không có thay đổi liên quan.
- Chỉ FAIL khi chạy song song.
- Phụ thuộc thứ tự test.
- Bị ảnh hưởng bởi thời gian, random, network hoặc shared state.
- Có lúc timeout do tài nguyên hoặc dependency.

### 8.1. Flaky test là gì?

**Flaky test** là test có kết quả không nhất quán trong những điều kiện được kỳ vọng là tương đương, mà không có thay đổi sản phẩm hoặc test basis giải thích được khác biệt.

Ví dụ:

- Test kiểm tra notification đôi khi chạy trước khi event được xử lý.
- Test dùng chung tài khoản và một test khác đổi mật khẩu.
- Test chờ 2 giây cố định trong khi thời gian xử lý biến động.
- Test so sánh thứ tự phần tử mà API không cam kết thứ tự.
- Test phụ thuộc dữ liệu ngẫu nhiên nhưng không lưu seed.

Flaky test làm giảm niềm tin vào pipeline. Nếu nhóm thường rerun cho đến khi PASS, failure thật có thể bị che.

### 8.2. Flaky test không đồng nghĩa test sản phẩm sai

Khi test FAIL không ổn định, nguyên nhân có thể là:

- Defect sản phẩm, ví dụ race condition thật.
- Defect trong test, ví dụ assertion sai hoặc setup không cô lập.
- Dữ liệu test bị thay đổi.
- Môi trường hoặc dependency không ổn định.
- Hạ tầng CI thiếu tài nguyên.

Không nên mặc định mọi intermittent failure là “test flaky”. Race condition chỉ xuất hiện khi tải hoặc timing thay đổi vẫn có thể là defect sản phẩm quan trọng.

## 9. Đo độ ổn định của bộ kiểm thử

Các chỉ số cần có định nghĩa rõ ràng và điều kiện chạy tương đương.

### 9.1. Flaky execution rate

Một cách đo theo lần thực thi:

\[
\text{Flaky Execution Rate} =
\frac{\text{Số execution có kết quả không nhất quán được xác nhận}}
{\text{Tổng execution đủ điều kiện đánh giá}}
\times100\%
\]

Đơn vị mẫu số là execution, không phải số test case. Đội cần định nghĩa thế nào là một execution “đủ điều kiện” và thế nào là kết quả không nhất quán.

### 9.2. Flaky test rate

Một cách đo theo test case:

\[
\text{Flaky Test Rate} =
\frac{\text{Số test case có kết quả thay đổi trong điều kiện tương đương}}
{\text{Tổng test case đã được đánh giá ổn định}}
\times100\%
\]

Chỉ số này cho biết tỷ lệ test case có biểu hiện flaky trong cửa sổ quan sát. Cần ghi số lần lặp, build, environment và tiêu chí xác nhận.

### 9.3. First-pass rate

\[
\text{First-pass Rate} =
\frac{\text{Số test/job PASS ngay lần chạy đầu}}
{\text{Tổng test/job được thực thi lần đầu}}
\times100\%
\]

First-pass rate thấp có thể do defect, flaky tests, môi trường, dữ liệu hoặc cấu hình. Không được diễn giải tự động là chất lượng sản phẩm thấp.

### 9.4. Rerun rate

\[
\text{Rerun Rate} =
\frac{\text{Số test/job được chạy lại}}
{\text{Tổng test/job đã chạy}}
\times100\%
\]

Rerun có thể hữu ích để thu thập thêm bằng chứng, nhưng rerun rate cao là tín hiệu cần điều tra. Không nên dùng rerun để làm đẹp tỷ lệ PASS cuối cùng.

### 9.5. Test quarantine rate

Có thể theo dõi:

\[
\text{Quarantine Rate} =
\frac{\text{Số test đang bị quarantine}}
{\text{Tổng test case trong suite}}
\times100\%
\]

Quarantine là trạng thái quản lý tạm thời cho test không đáng tin hoặc đang điều tra. Test bị quarantine không nên bị xóa khỏi báo cáo coverage/risk mà không ghi nhận khoảng trống bằng chứng.

### 9.6. Ví dụ dashboard stability

Giả sử trong tuần có:

- 1.000 job/test execution lần đầu.
- 920 PASS ngay lần đầu.
- 80 cần rerun.
- Trong 80 lần đó, 50 PASS khi rerun và 30 vẫn FAIL.
- Sau điều tra, 35 execution được xác nhận flaky.

Khi đó:

- First-pass rate = 920/1.000 = 92%.
- Rerun rate = 80/1.000 = 8%.
- Flaky execution rate = 35/1.000 = 3,5% nếu 1.000 là mẫu số execution đủ điều kiện đã định nghĩa.

Không báo “PASS rate 97%” bằng cách cộng các lần rerun PASS vào kết quả cuối mà không giải thích. Một lần chạy lại không xóa việc lần đầu đã thất bại.

## 10. Phân loại failure để không nhầm stability với product quality

Mỗi failure nên được triage theo nhóm nguyên nhân:

| Nhóm | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Product defect | Actual khác expected trong điều kiện hợp lệ | Mở/ liên kết defect, tái hiện và xác định severity |
| Test defect | Setup, assertion hoặc test logic sai | Sửa test, review oracle và giữ regression evidence |
| Test data issue | Fixture thiếu, shared data bị thay đổi hoặc state không đúng | Cô lập, reset và version hóa data |
| Environment/dependency | Service, network, config hoặc sandbox không sẵn sàng | Khôi phục điều kiện, ghi blocker và cải thiện fidelity |
| Infrastructure issue | Runner thiếu CPU/memory, disk hoặc network | Kiểm tra capacity và CI infrastructure |
| Flaky/unknown | Kết quả không ổn định, chưa rõ nguyên nhân | Lưu evidence, lặp lại có kiểm soát và điều tra |

### 10.1. Đừng tự động retry mọi failure

Retry tự động có thể:

- Che race condition hoặc defect chỉ xuất hiện thỉnh thoảng.
- Tạo giao dịch hoặc event trùng nếu test không idempotent.
- Làm tăng tải dependency.
- Kéo dài feedback time.
- Khiến dashboard chỉ hiện kết quả cuối mà mất dấu failure đầu tiên.

Nếu dùng retry, phải lưu lần chạy đầu, số lần retry, lý do retry và kết quả từng lần.

### 10.2. Quarantine có thời hạn và owner

Khi một test gây nhiễu liên tục, có thể tạm quarantine để pipeline chính không bị chặn bởi tín hiệu không đáng tin. Nhưng cần:

- Owner chịu trách nhiệm.
- Issue theo dõi và nguyên nhân đang điều tra.
- Ngày bắt đầu và hạn xem lại.
- Rủi ro/coverage bị giảm khi test không chạy gate.
- Cách chạy riêng để thu thập bằng chứng.

Không để quarantine trở thành nơi cất test hỏng vô thời hạn.

## 11. Quan hệ giữa ba nhóm chỉ số

Ba nhóm chỉ số phải được đọc cùng nhau:

~~~mermaid
flowchart TD
    A["Escaped defects"] --> D["Hiệu quả phát hiện và khoảng trống rủi ro"]
    B["Feedback time"] --> E["Tốc độ nhận bằng chứng và hành động"]
    C["Test suite stability"] --> F["Mức độ tin cậy của kết quả"]
    D --> G["Quyết định cải tiến test strategy"]
    E --> G
    F --> G
    G --> H["Thiết kế test, dữ liệu, môi trường và pipeline"]
~~~

Ví dụ:

- Leakage thấp nhưng feedback time quá dài: đội phát hiện được lỗi nhưng phản hồi chậm, làm giảm tốc độ phát triển.
- Feedback time ngắn nhưng flaky rate cao: kết quả đến nhanh nhưng không đáng tin.
- Flaky rate thấp nhưng escaped defects cao: bộ test ổn định nhưng thiếu coverage hoặc oracle cho các rủi ro quan trọng.
- Cả ba đều tốt nhưng severity của escaped defects cao: vẫn cần ưu tiên xử lý rủi ro nghiêm trọng.

Không có một chỉ số tổng hợp duy nhất phản ánh toàn bộ chất lượng kiểm thử.

## 12. Xây dựng dashboard có thể hành động

Dashboard nên giúp nhóm trả lời:

- Lỗi đang lọt qua ranh giới nào?
- Lỗi lọt có mức độ nghiêm trọng và tác động ra sao?
- Feedback chậm ở queue, setup, execution hay reporting?
- Test nào flaky và ai đang sở hữu việc xử lý?
- Khoảng trống nào đang bị quarantine hoặc chưa chạy?
- Xu hướng có cải thiện sau hành động hay không?

### 12.1. Bố cục dashboard gợi ý

| Nhóm | Chỉ số | Phân rã cần có |
| --- | --- | --- |
| Defect escape | Escape count, escape rate | Release, component, severity, introduced phase, detection phase |
| Feedback | P50/P90/P95 feedback time | Pipeline, suite, queue/setup/execution/reporting |
| Stability | First-pass rate, flaky rate, rerun rate | Test ID, owner, environment, failure category |
| Coverage risk | Risk coverage, untested high-risk conditions | Requirement, risk ID, test level, blocked/quarantined |
| Remediation | Time to triage, time to resolve | Severity, owner, root cause, age |

### 12.2. Dashboard mẫu theo cohort

| Cohort | Escape rate | P90 feedback | Flaky execution rate | High-risk gaps |
| --- | ---: | ---: | ---: | ---: |
| R-201 | 5,0% | 14 phút | 1,0% | 0 |
| R-202 | 12,5% | 22 phút | 4,5% | 2 |
| R-203 | 4,0% | 11 phút | 0,8% | 1 |

Các con số chỉ là ví dụ minh họa. R-202 cần được điều tra ở cả ba góc nhìn: escape rate cao, feedback chậm và flaky execution rate cao. Tuy nhiên, trước khi so sánh, cần xác minh cohort, cửa sổ quan sát, cách đếm defect và số execution đủ điều kiện.

### 12.3. Hiển thị cả mẫu số và độ tin cậy

Không chỉ hiển thị “escape rate 12,5%”. Hãy hiển thị:

- 5 escaped defects / 40 confirmed defects.
- 30 ngày quan sát sau release.
- 2 Critical, 1 High, 2 Medium.
- 3 defect chưa xác định introduced release.

Tương tự, không chỉ hiển thị P90 feedback time. Cần biết số run, pipeline nào, khoảng thời gian đo và các run bị hủy hoặc blocked được xử lý thế nào.

## 13. Diễn giải chỉ số mà không tạo động cơ sai

Chỉ số có thể bị thao túng nếu gắn trực tiếp với đánh giá cá nhân hoặc mục tiêu không có ngữ cảnh.

### 13.1. Tránh tối ưu số lượng test

Nếu nhóm bị đánh giá theo số lượng test case, họ có thể tạo nhiều test nhỏ, trùng lặp nhưng không giảm rủi ro. Hãy xem test coverage theo requirement/risk, chất lượng oracle và khả năng phát hiện defect.

### 13.2. Tránh tối ưu tỷ lệ PASS bằng rerun

Nếu dashboard chỉ ghi kết quả cuối, nhóm có động cơ rerun failure cho đến khi PASS. Hãy lưu first-run outcome và rerun history.

### 13.3. Tránh giảm escape rate bằng cách đổi nhãn

Không nên phân loại defect production thành “enhancement” hoặc “known issue” chỉ để giảm tỷ lệ. Tiêu chí severity, defect và change request cần minh bạch, có owner review.

### 13.4. Tránh rút ngắn feedback bằng cách bỏ test rủi ro cao

Pipeline nhanh hơn nhưng bỏ qua integration/security tests quan trọng có thể làm leakage tăng. Nên tối ưu song song, cache, test selection theo impact và môi trường, nhưng vẫn giữ gate theo risk.

### 13.5. Đo xu hướng ở cấp hệ thống, không dùng để quy trách nhiệm cá nhân

Escaped defects và flaky tests thường phản ánh nhiều yếu tố cùng lúc: thiết kế, requirement, kiến trúc, dữ liệu, môi trường, tooling và quy trình. Dùng metric để cải thiện hệ thống làm việc, không để phạt người viết test hoặc developer.

## 14. Quy trình điều tra và cải thiện

1. **Xác định định nghĩa:** thống nhất escaped defect, feedback time, flaky và các mẫu số.
2. **Chọn cohort/cửa sổ:** release, change, pipeline và thời gian quan sát.
3. **Thu thập dữ liệu:** defect tracker, CI, test runner, environment và monitoring.
4. **Làm sạch dữ liệu:** liên kết duplicate, phân biệt reopen, xác định introduced/detection phase.
5. **Tính metric:** báo cả số tuyệt đối, tỷ lệ, severity và percentile.
6. **Phân rã:** theo component, test suite, owner, environment và root cause.
7. **Ưu tiên rủi ro:** tập trung lỗi nghiêm trọng, khoảng trống high-risk và feedback bottleneck.
8. **Chọn hành động:** bổ sung test/data/oracle, sửa flaky test, tối ưu queue/setup hoặc cải thiện observability.
9. **Đo lại:** so sánh cohort tương đồng sau khi hành động có thời gian phát huy.
10. **Ghi giới hạn:** dữ liệu thiếu, cửa sổ chưa đủ, thay đổi cách phân loại hoặc môi trường.

### 14.1. Ví dụ kế hoạch cải tiến

Phân tích một release cho thấy:

- 4/25 defect escaped, trong đó 2 High.
- 60% escaped defects liên quan tenant và quyền truy cập.
- P90 PR feedback là 24 phút, trong đó queue wait chiếm 12 phút.
- Flaky execution rate là 5%, chủ yếu ở 8 test dùng chung customer account.

Hành động có thể là:

| Phát hiện | Hành động | Chỉ số theo dõi |
| --- | --- | --- |
| Thiếu dữ liệu tenant/role | Thêm test data cho ownership và tenant boundary; bổ sung negative tests | Escape theo nhóm quyền, risk coverage |
| Queue wait cao | Tăng runner capacity có kiểm soát, phân loại job, tối ưu scheduling | Queue P50/P90 |
| Test dùng chung account | Tạo account/namespace riêng theo run | Flaky rate, collision count |
| Hai defect High | Review requirement và release gate của vùng quyền | High/Critical escape count |

Sau thay đổi, cần so sánh với cohort tương đương và kiểm tra các tác dụng phụ như chi phí runner tăng hoặc test bị bỏ khỏi gate.

## 15. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Tính escape rate mà không định nghĩa mẫu số | Các nhóm báo cáo không thể so sánh | Ghi công thức, cohort và cửa sổ quan sát |
| Đếm mọi ticket là defect riêng | Tỷ lệ bị thổi phồng bởi duplicate | Liên kết duplicate và đếm root defect |
| Gắn defect theo ngày ticket tạo | Quy lỗi cho sai release | Ghi detection release và introduced release |
| So sánh release mới với release đã quan sát lâu | Kết luận thiếu công bằng | Dùng cửa sổ quan sát tương đương |
| Chỉ đếm số defect, bỏ qua severity | Che rủi ro nghiêm trọng | Phân rã theo severity và impact |
| Dùng average feedback time duy nhất | Không thấy run chậm ở đuôi phân bố | Báo P50/P90/P95 và phân rã queue/setup/run |
| Gộp application response time với test feedback time | Tối ưu nhầm hệ thống | Đặt tên và đo hai đại lượng riêng |
| Rerun cho tới khi PASS | Che failure đầu tiên và flaky behavior | Lưu first-run result và retry history |
| Coi flaky test luôn là lỗi test | Có thể bỏ sót race condition sản phẩm | Triage product/test/data/environment/infra |
| Quarantine không có thời hạn | Khoảng trống coverage kéo dài | Có owner, due date và risk record |
| Tối ưu metric thay vì giảm rủi ro | Tạo động cơ đổi nhãn hoặc bỏ test | Đọc metric cùng evidence và risk coverage |

## 16. Mẫu định nghĩa metric

Trước khi đưa một metric vào dashboard, ghi:

~~~text
Metric name:
Purpose / decision supported:
Operational definition:
Numerator:
Denominator:
Unit:
Cohort:
Time window:
Data source:
Inclusion / exclusion rules:
Severity / risk breakdown:
Refresh frequency:
Owner:
Known limitations:
Action threshold / response:
~~~

Ví dụ:

~~~text
Metric name: Production Escape Rate
Purpose: Theo dõi defect lọt qua release gate
Numerator: Defect root cause lần đầu phát hiện sau production release
Denominator: Tổng confirmed root defects được quy về cùng release cohort
Unit: Percent
Cohort: Mỗi release version
Time window: 30 ngày sau release
Exclusions: Duplicate reports; known issues đã có trước release
Breakdown: Severity, component, introduced phase
Data source: Defect tracker + release mapping
Owner: QA lead / release quality owner
Limitations: Defect chưa xác định introduced release được báo riêng
~~~

Các quy tắc loại trừ phải minh bạch và không được dùng để loại bỏ defect có ảnh hưởng thật.

## 17. Bài tập thực hành

### Bài 1 — Tính escaped defect rate

Một release có 24 defect được xác nhận trước release và 6 defect được khách hàng báo sau release trong cửa sổ 30 ngày. Hai báo cáo khách hàng khác nhau được xác định là duplicate của cùng một root defect, nên số escaped root defects là 5.

**Câu hỏi:** Tính production escape rate theo công thức của bài và nêu điều kiện để so sánh với release khác.

**Gợi ý:** Tổng root defects = 24 + 5 = 29. Escape rate = 5/29 × 100% ≈ 17,2%. Cần cùng cách đếm root defect, cohort mapping và cửa sổ quan sát.

### Bài 2 — Xác định leakage stage

Một defect được đưa vào trong component A, không được unit test phát hiện, integration test tìm thấy. Defect khác được UAT phát hiện sau khi system test PASS.

**Câu hỏi:** Mỗi defect đã lọt qua ranh giới nào? Có nên gọi cả hai là production escape không?

**Gợi ý:** Defect thứ nhất lọt qua unit test; defect thứ hai lọt qua system test sang UAT. Chỉ gọi production escape nếu nó được phát hiện sau production release theo định nghĩa của đội.

### Bài 3 — Đọc feedback time

Một pipeline có P50 = 7 phút, P90 = 19 phút, P95 = 27 phút. Queue wait chiếm 10 phút ở các run chậm.

**Câu hỏi:** Bottleneck có khả năng nằm ở đâu? Nên theo dõi metric nào sau cải tiến?

**Gợi ý:** Queue wait là thành phần đáng điều tra. Theo dõi queue P50/P90, end-to-end feedback P50/P90/P95, runner utilization và số job chờ.

### Bài 4 — Tính flaky và rerun

Trong 500 test/job execution lần đầu, 35 được chạy lại. Sau điều tra, 20 execution được xác nhận flaky.

**Câu hỏi:** Tính rerun rate và flaky execution rate theo mẫu số 500. Vì sao không được chỉ báo số PASS cuối cùng?

**Gợi ý:** Rerun rate = 35/500 = 7%; flaky execution rate = 20/500 = 4%. Kết quả PASS sau rerun không xóa failure ban đầu và có thể che defect.

### Bài 5 — Triage failure không ổn định

Một test kiểm tra số booking còn chỗ. Test đôi khi FAIL khi chạy song song nhưng PASS khi chạy riêng. Hai test dùng chung một slot.

**Câu hỏi:** Đây có chắc là flaky test do automation không? Hãy đề xuất cách điều tra.

**Gợi ý:** Có thể là shared test data, nhưng cũng có thể là race condition sản phẩm. Tạo slot riêng, lưu request/trace, kiểm tra transaction/locking và chạy concurrency test có kiểm soát.

### Bài 6 — Thiết kế dashboard

Hãy thiết kế dashboard cho một release gồm ba nhóm: escaped defects, feedback time và test suite stability. Với mỗi nhóm, ghi metric chính, mẫu số/percentile, phân rã và hành động khi vượt ngưỡng.

**Gợi ý:** Escape count/rate theo release, severity và introduced phase; feedback P50/P90/P95 cùng queue/setup/execution; first-pass/flaky/rerun/quarantine rate theo test ID/owner. Gắn metric với action và risk, không chỉ màu sắc.

## 18. Checklist sử dụng các chỉ số

- [ ] Định nghĩa escaped defect/leakage và ranh giới giai đoạn rõ.
- [ ] Công thức có numerator, denominator, cohort và cửa sổ quan sát.
- [ ] Duplicate, reopen, known issue và introduced release được xử lý nhất quán.
- [ ] Có phân rã theo severity, impact, component và root cause.
- [ ] Feedback time có mốc bắt đầu/kết thúc và được phân rã queue/setup/execution/reporting.
- [ ] Application response time được phân biệt với test feedback time.
- [ ] Báo percentile phù hợp, không chỉ average.
- [ ] First-pass, rerun và flaky metrics được tính riêng.
- [ ] Failure được phân loại theo product/test/data/environment/infra.
- [ ] Quarantine có owner, lý do, hạn xem lại và khoảng trống coverage.
- [ ] Dashboard hiển thị mẫu số, cửa sổ và giới hạn dữ liệu.
- [ ] Metric dẫn tới hành động cải tiến cụ thể và được đo lại.
- [ ] Không dùng số liệu để quy trách nhiệm cá nhân hoặc tạo động cơ che lỗi.

## 19. Ghi nhớ

**Lỗi còn lọt, thời gian phản hồi và độ ổn định của bộ kiểm thử đo ba khía cạnh khác nhau của hiệu quả kiểm thử.** Escaped defects cho biết khoảng trống phát hiện qua các giai đoạn; feedback time cho biết nhóm nhận bằng chứng nhanh đến đâu; stability cho biết kết quả có nhất quán và đáng tin hay không.

Trước khi tính metric, hãy thống nhất định nghĩa, mẫu số, cohort, cửa sổ quan sát và nguồn dữ liệu. Đếm defect gốc, xem severity/impact, phân rã feedback time, lưu first-run outcomes và điều tra flaky failures thay vì che chúng bằng rerun. Đọc các chỉ số cùng risk coverage và evidence thực tế. **Mục tiêu không phải làm dashboard đẹp hơn, mà là phát hiện rủi ro sớm hơn, rút ngắn thời gian hành động và tăng niềm tin vào kết quả kiểm thử.**
