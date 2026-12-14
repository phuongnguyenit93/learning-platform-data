# Độ bao phủ cần được gắn với đối tượng hoặc tiêu chí cụ thể

## Mục tiêu học tập

Một báo cáo ghi “độ bao phủ kiểm thử đạt 90%” nghe có vẻ rõ ràng, nhưng con số đó chưa có ý nghĩa nếu không biết 90% của đối tượng nào: yêu cầu, tiêu chí chấp nhận, câu lệnh mã nguồn, nhánh điều kiện, dữ liệu, API, cấu hình hay rủi ro nghiệp vụ. Hai nhóm có thể cùng báo 90% nhưng một nhóm đang đo số test case đã chạy, nhóm còn lại đo statement coverage của mã nguồn. Hai con số không thể thay thế cho nhau.

Độ bao phủ (coverage) cho biết phạm vi của một đối tượng hoặc tiêu chí đã được xem xét, thiết kế kiểm thử, thực thi hoặc xác minh đến mức nào. Muốn dùng số liệu để ra quyết định, phải xác định rõ đối tượng đo, phạm vi áp dụng, đơn vị đếm, mẫu số, điều kiện được coi là đã bao phủ và trạng thái bằng chứng.

Trong nền tảng kiểm thử phần mềm, coverage hỗ trợ đánh giá mức độ kiểm tra yêu cầu, quy tắc, mã nguồn, dữ liệu, giao diện tích hợp và rủi ro. Nó cần được đọc cùng kết quả PASS/FAIL, defect, mức độ nghiêm trọng và phần chưa được kiểm tra.

Sau bài học, người học có thể:

- Phân biệt coverage của yêu cầu, test case, mã nguồn, dữ liệu, giao diện, cấu hình và rủi ro.
- Chọn đối tượng đo và tiêu chí bao phủ phù hợp với mục tiêu kiểm thử.
- Xác định mẫu số, tử số, phạm vi áp dụng và quy tắc loại trừ.
- Phân biệt coverage được thiết kế, đã thực thi và đã xác minh đạt.
- Tính và diễn giải các chỉ số coverage mà không đánh đồng chúng với pass rate.
- Dùng traceability để liên kết yêu cầu, tiêu chí chấp nhận, test case và bằng chứng.
- Đánh giá coverage theo rủi ro và nhận diện khoảng trống quan trọng.
- Báo cáo giới hạn của số liệu và đề xuất hành động kiểm thử tiếp theo.

## 1. Coverage là gì và vì sao phải nói rõ đối tượng?

**Độ bao phủ kiểm thử** mô tả phần của một tập đối tượng hoặc tiêu chí nằm trong phạm vi đã được kiểm tra theo một quy tắc xác định. Một con số coverage chỉ có thể diễn giải khi người đọc biết:

1. **Đối tượng:** đang đo yêu cầu, tiêu chí, dòng lệnh, nhánh, API, dữ liệu hay rủi ro nào?
2. **Phạm vi:** phiên bản sản phẩm, thành phần, nền tảng, môi trường và thời gian nào?
3. **Đơn vị đếm:** một requirement, một acceptance criterion, một branch, một endpoint hay một risk scenario?
4. **Mẫu số:** tổng số đối tượng nào được xem là áp dụng trong phạm vi?
5. **Điều kiện bao phủ:** chỉ cần có test liên kết, test đã chạy hay phải có bằng chứng đạt?
6. **Loại trừ:** đối tượng nào không áp dụng và căn cứ loại trừ là gì?

Một công thức tổng quát là:

\[
\text{Coverage} =
\frac{\text{số đối tượng đáp ứng tiêu chí bao phủ}}
{\text{tổng số đối tượng áp dụng trong phạm vi}}
\times 100\%
\]

Công thức đơn giản, nhưng “đáp ứng tiêu chí bao phủ” phải được định nghĩa theo loại coverage. Với requirement coverage, một yêu cầu có test liên kết có thể được coi là đã có thiết kế kiểm thử. Với verified requirement coverage, chỉ có test liên kết là chưa đủ; các tiêu chí bắt buộc phải được thực thi và đạt.

### 1.1. Một con số không đại diện cho mọi loại coverage

Ví dụ:

- 95% test case đã được chạy không chứng minh 95% yêu cầu đã được xác minh.
- 90% statement coverage không chứng minh các nhánh điều kiện đều được kiểm tra.
- 100% requirement có test liên kết không chứng minh mọi test đã chạy hoặc PASS.
- 100% endpoint đã được gọi không chứng minh quyền truy cập và mọi response contract đều đúng.
- 100% kịch bản đã chạy không chứng minh test đủ nhạy để phát hiện defect.

Vì vậy, báo cáo nên đặt tên chỉ số cụ thể, chẳng hạn “requirement design coverage”, “branch coverage” hoặc “risk scenario execution coverage”, thay vì chỉ ghi “coverage”.

### 1.2. Coverage là bằng chứng về phạm vi, không phải chứng minh không có defect

Coverage cao có thể cho thấy nhóm đã kiểm tra nhiều đối tượng theo tiêu chí đã chọn. Nhưng test có thể dùng expected result sai, dữ liệu không đại diện hoặc assertion quá yếu. Một dòng mã có thể đã chạy mà kết quả chưa được xác minh. Một yêu cầu có thể được liên kết với test nhưng test chỉ kiểm tra trường hợp thuận lợi.

Coverage cần được đọc cùng:

- Chất lượng test design và oracle.
- Kết quả PASS/FAIL/BLOCKED/NOT RUN.
- Mức nghiêm trọng và khả năng xảy ra của rủi ro.
- Defect đã phát hiện và defect còn mở.
- Tính đại diện của dữ liệu và môi trường.
- Giới hạn của phạm vi kiểm thử.

## 2. Xác định phạm vi trước khi tính

Trước khi tính bất kỳ tỷ lệ nào, hãy chốt phạm vi và đối tượng. Nếu mẫu số thay đổi giữa các báo cáo, tỷ lệ có thể tăng dù không có thêm kiểm thử.

### 2.1. Chọn sản phẩm và phiên bản

Ghi rõ:

- Sản phẩm, service hoặc module.
- Build, commit hoặc release.
- Các thành phần nằm trong phạm vi.
- Môi trường và cấu hình liên quan.
- Khoảng thời gian hoặc execution/run.

Ví dụ, statement coverage của build A không nên so trực tiếp với build B nếu phạm vi mã nguồn, generated code hoặc cách loại trừ đã thay đổi mà chưa được giải thích.

### 2.2. Xác định tập đối tượng áp dụng

Không phải mọi đối tượng đều áp dụng cho mọi sản phẩm hoặc run. Ví dụ, một tính năng chỉ hỗ trợ trình duyệt desktop không có nghĩa test mobile bị thiếu nếu mobile nằm ngoài phạm vi đã được phê duyệt. Tuy nhiên, việc loại trừ phải có căn cứ và được ghi nhận.

Tách rõ:

- **In scope:** phải được xem xét trong lần đánh giá.
- **Out of scope:** không thuộc phạm vi đã thống nhất.
- **Not applicable (N/A):** không có ý nghĩa áp dụng cho sản phẩm hoặc cấu hình cụ thể.
- **Unknown:** chưa xác định được có áp dụng hay không.

Không dùng N/A để che giấu đối tượng khó kiểm thử. N/A cần có lý do, người xác nhận và phạm vi áp dụng.

### 2.3. Khóa mẫu số theo một quy tắc nhất quán

Ví dụ, nếu báo cáo requirement coverage tháng này loại bỏ 5 yêu cầu vì “chưa sẵn sàng”, nhưng tháng sau đưa chúng trở lại mẫu số, tỷ lệ có thể giảm dù số test không đổi. Báo cáo cần ghi thay đổi mẫu số và lý do.

Khi requirement được thêm, xóa, gộp hoặc tách, cập nhật traceability và lưu lịch sử. Không so sánh phần trăm mà bỏ qua thay đổi phạm vi.

## 3. Các loại coverage thường gặp

Mỗi loại trả lời một câu hỏi khác nhau. Chọn chỉ số dựa trên mục tiêu ra quyết định.

| Loại coverage | Đối tượng được đo | Câu hỏi chính |
| --- | --- | --- |
| Requirement coverage | Yêu cầu chức năng/phi chức năng | Yêu cầu nào đã có test hoặc đã được xác minh? |
| Acceptance-criteria coverage | Tiêu chí chấp nhận | Những điều kiện cụ thể nào đã được kiểm tra? |
| Test-case execution coverage | Test case trong kế hoạch | Bao nhiêu test đã thực sự được thực thi? |
| Code coverage | Statement, branch, condition, function | Phần mã nào đã được thực thi? |
| Data coverage | Phân vùng, biên, tổ hợp dữ liệu | Những lớp dữ liệu nào đã được kiểm tra? |
| Interface coverage | Endpoint, operation, contract, response | Những giao diện và biến thể hợp đồng nào đã được kiểm tra? |
| Configuration/platform coverage | Trình duyệt, OS, thiết bị, cấu hình | Những tổ hợp môi trường nào đã được xác minh? |
| Risk coverage | Rủi ro và kịch bản gây tác động | Rủi ro nào đã có biện pháp kiểm thử đủ bằng chứng? |

Không cần báo cáo tất cả chỉ số cho mọi dự án. Chọn những loại giúp trả lời câu hỏi chất lượng và rủi ro cụ thể.

## 4. Requirement coverage và acceptance-criteria coverage

Requirement coverage cho biết yêu cầu có được liên kết với hoạt động kiểm thử hay không. Acceptance-criteria coverage đi sâu hơn vào các điều kiện có thể xác minh của yêu cầu.

### 4.1. Requirement design coverage

Một yêu cầu được tính là có thiết kế kiểm thử khi có ít nhất một test case liên kết rõ ràng với nó. Công thức:

\[
\text{Requirement design coverage} =
\frac{\text{số requirement có test liên kết}}
{\text{tổng requirement áp dụng}}
\times 100\%
\]

Chỉ số này trả lời: “Các yêu cầu trong phạm vi đã có kế hoạch kiểm thử chưa?” Nó không chứng minh test đã chạy hoặc kết quả đạt.

### 4.2. Acceptance-criteria coverage

Một requirement có thể có nhiều tiêu chí chấp nhận. Ví dụ yêu cầu áp dụng mã giảm giá có thể gồm:

- Mã còn hiệu lực được chấp nhận.
- Mã hết hạn bị từ chối.
- Mã không đủ điều kiện đơn hàng bị từ chối.
- Mã chỉ áp dụng một lần không được dùng lại.
- Tổng tiền được tính đúng sau giảm giá.

Nếu chỉ có test cho trường hợp mã hợp lệ, requirement đã có test liên kết nhưng acceptance-criteria coverage vẫn thấp.

Nên dùng từng criterion làm đơn vị đếm khi các điều kiện có ý nghĩa độc lập và có thể xác minh.

### 4.3. Execution coverage và verified coverage

Để tránh đánh đồng thiết kế với bằng chứng, có thể báo ba chỉ số:

- **Designed:** criterion đã có test liên kết.
- **Executed:** các test bắt buộc cho criterion đã được chạy và có actual result.
- **Verified/pass:** các test bắt buộc và assertion liên quan đã đạt theo quy tắc xác minh.

Một test FAIL vẫn chứng minh criterion đã được thực thi, nhưng không chứng minh criterion đạt. Một test ABORTED có thể tạo partial evidence nhưng không tự động được tính là executed đầy đủ.

### 4.4. Ma trận truy vết

Traceability matrix liên kết requirement, criterion, test case và bằng chứng:

| Requirement | Acceptance criterion | Test ID | Execution | Kết quả |
| --- | --- | --- | --- | --- |
| REQ-SHIP | Phí dưới ngưỡng được tính đúng | SHIP-01 | RUN-101 | PASS |
| REQ-SHIP | Đúng ngưỡng được miễn phí | SHIP-02 | RUN-101 | PASS |
| REQ-SHIP | Trên ngưỡng được miễn phí | SHIP-03 | Chưa chạy | NOT RUN |
| REQ-PAY | Retry cùng key không tạo giao dịch trùng | PAY-04 | RUN-101 | FAIL |

Ma trận giúp nhìn ra khoảng trống: một yêu cầu có thể đã có test, nhưng một criterion chưa chạy hoặc một test đã phát hiện defect.

## 5. Test-case execution coverage và trạng thái thực thi

Chỉ số này thường được dùng trong báo cáo run hoặc release:

\[
\text{Test execution coverage} =
\frac{\text{số test case đã hoàn tất thực thi}}
{\text{tổng test case áp dụng được lên kế hoạch}}
\times 100\%
\]

Nhóm cần định nghĩa “hoàn tất thực thi”. Có thể tính test có verdict PASS hoặc FAIL; SKIPPED, NOT RUN và test bị ABORTED trước khi hoàn tất không được tính là hoàn tất. Nếu một test bị BLOCKED sau khi đã thực hiện một phần, ghi riêng trạng thái và quy tắc đếm.

Ví dụ có 50 test case trong phạm vi:

- 35 PASS.
- 5 FAIL.
- 4 SKIPPED.
- 2 ABORTED trước assertion cuối.
- 2 BLOCKED.
- 2 NOT RUN.

Nếu quy ước chỉ PASS và FAIL là hoàn tất, execution coverage là 40/50 = 80%. Pass rate trong các test có verdict là 35/(35+5) = 87,5%. Hai tỷ lệ trả lời hai câu hỏi khác nhau:

- 80%: bao nhiêu test đã có kết luận hoàn tất?
- 87,5%: trong số test đã có verdict, bao nhiêu test đạt?

Không tính SKIPPED hoặc ABORTED như PASS. Không dùng pass rate để thay cho execution coverage.

## 6. Code coverage: statement, branch và condition

Code coverage thường được thu bởi công cụ instrumentation khi chạy unit hoặc component test. Nó cho biết phần mã được thực thi trong một lần chạy hoặc một tập test.

### 6.1. Statement coverage

Statement coverage đo tỷ lệ câu lệnh thực thi được trên tổng số câu lệnh thực thi được trong phạm vi:

\[
\text{Statement coverage} =
\frac{\text{số statement đã thực thi}}
{\text{tổng executable statement}}
\times 100\%
\]

Ví dụ:

~~~python
def shipping_fee(total):
    if total >= 500_000:
        return 0
    return 30_000
~~~

Nếu chỉ chạy test với total = 600.000, câu lệnh return 0 được thực thi nhưng nhánh return 30.000 chưa chạy. Statement coverage có thể chưa đạt 100%.

### 6.2. Branch coverage

Branch coverage đo các nhánh kết quả của quyết định điều kiện, chẳng hạn nhánh True và False:

\[
\text{Branch coverage} =
\frac{\text{số branch đã được thực thi}}
{\text{tổng branch trong phạm vi}}
\times 100\%
\]

Với ví dụ trên, cần ít nhất một test total >= 500.000 và một test total < 500.000 để thực thi cả hai nhánh.

### 6.3. Condition coverage

Một decision có thể chứa nhiều điều kiện con. Condition coverage đo mỗi điều kiện con đã nhận cả giá trị True và False hay chưa.

Ví dụ:

~~~python
if is_member and cart_total >= 500_000:
    apply_discount()
~~~

Có hai điều kiện: is_member và cart_total >= 500_000. Bộ test cần làm từng điều kiện nhận True và False. Chỉ kiểm tra nhánh tổng thể True và False chưa chắc đã làm mọi điều kiện con nhận cả hai giá trị.

### 6.4. MC/DC và path coverage

Modified Condition/Decision Coverage (MC/DC) yêu cầu chứng minh mỗi điều kiện con có thể độc lập làm thay đổi kết quả quyết định, trong khi các điều kiện khác được giữ phù hợp. MC/DC hữu ích trong một số hệ thống có yêu cầu bảo đảm cao, nhưng cần thiết kế bộ test cẩn thận.

Path coverage xem xét các đường đi qua chương trình. Số đường đi có thể tăng rất nhanh do vòng lặp, nhánh và trạng thái; với nhiều hệ thống, bao phủ mọi đường đi là không khả thi. Cần chọn đường đi đại diện theo rủi ro.

### 6.5. Statement coverage 100% không đồng nghĩa test tốt

Một test có thể thực thi mọi statement nhưng không kiểm tra kết quả. Ví dụ, gọi hàm rồi chỉ xác minh “không có exception” có thể đạt statement coverage cao nhưng không kiểm tra số tiền, trạng thái hoặc side effect.

Code coverage nên được dùng để tìm mã chưa được thực thi và hỗ trợ review test design. Nó không thay thế requirement coverage, branch/condition analysis hoặc đánh giá oracle.

## 7. Data coverage: phân vùng, biên và tổ hợp

Coverage dữ liệu đo những lớp hoặc giá trị đầu vào được kiểm tra theo chiến lược test design.

### 7.1. Equivalence partition coverage

Chia miền đầu vào thành các phân vùng mà các giá trị trong cùng phân vùng được kỳ vọng xử lý tương tự. Ví dụ tuổi hợp lệ từ 18 đến 65:

- Dưới 18: không hợp lệ.
- Từ 18 đến 65: hợp lệ.
- Trên 65: không hợp lệ.

Nếu có ba phân vùng áp dụng, test một giá trị đại diện trong mỗi phân vùng cho biết các lớp đã được kiểm tra. Tuy nhiên, nó chưa bao phủ các giá trị biên.

### 7.2. Boundary-value coverage

Lỗi thường xuất hiện tại ranh giới. Với khoảng từ 18 đến 65, các giá trị đáng chú ý là 17, 18, 19, 64, 65 và 66. Ghi rõ biên dưới/biên trên, giá trị ngay dưới, tại biên và ngay trên biên.

### 7.3. Combination coverage

Nhiều yếu tố đầu vào có thể kết hợp: vai trò, trạng thái tài khoản, phương thức thanh toán, vùng giao hàng. Kiểm thử toàn bộ tổ hợp có thể quá lớn. Có thể dùng pairwise hoặc combinatorial testing để bao phủ các tổ hợp được chọn, nhưng cần xác định rủi ro tương tác nào có thể bị bỏ sót.

### 7.4. Ví dụ ma trận dữ liệu

| Biến | Phân vùng/giá trị | Tiêu chí |
| --- | --- | --- |
| Tổng đơn | Dưới ngưỡng | Tính phí chuẩn |
| Tổng đơn | Đúng ngưỡng | Áp dụng miễn phí |
| Tổng đơn | Trên ngưỡng | Áp dụng miễn phí |
| Thành viên | Có | Có thể đủ điều kiện ưu đãi |
| Thành viên | Không | Không áp dụng ưu đãi thành viên |

Coverage dữ liệu cần nói rõ số phân vùng, biên hoặc tổ hợp trong mẫu số. Không chỉ ghi “đã thử nhiều dữ liệu”.

## 8. Interface và API coverage

Với hệ thống tích hợp, đối tượng có thể là endpoint, operation, message type hoặc contract variant.

### 8.1. Endpoint coverage

Có thể đo số endpoint trong phạm vi đã có test gọi:

\[
\text{Endpoint coverage} =
\frac{\text{số endpoint có test}}
{\text{tổng endpoint áp dụng}}
\times 100\%
\]

Nhưng một endpoint có nhiều method, role, response code và điều kiện dữ liệu. Endpoint đã được gọi một lần chưa có nghĩa hợp đồng đã được kiểm tra đầy đủ.

### 8.2. Contract coverage

Đối với API, xác định tiêu chí cụ thể:

- Method và path.
- Request schema và trường bắt buộc.
- Response schema.
- Status code thành công và lỗi.
- Authentication và authorization.
- Validation, idempotency và version.
- Error response và retry semantics.

Có thể lập ma trận operation × role × response class. Chỉ số coverage cần nêu đơn vị đếm, ví dụ “response class đã có test”, thay vì chỉ nói “API coverage”.

### 8.3. Message và event coverage

Với hệ thống event-driven, cần xem xét event type, schema version, consumer, trạng thái xử lý, message trùng, message sai thứ tự và dead-letter behavior. Một event được publish không chứng minh consumer đã xử lý đúng.

## 9. Configuration và platform coverage

Một sản phẩm có thể chạy trên nhiều trình duyệt, hệ điều hành, thiết bị, locale hoặc cấu hình feature flag.

### 9.1. Xác định ma trận hỗ trợ

Ví dụ:

| Nền tảng | Phiên bản | Trạng thái hỗ trợ | Ưu tiên test |
| --- | --- | --- | --- |
| Browser A | Phiên bản mới nhất được hỗ trợ | In scope | Cao |
| Browser B | Phiên bản được hỗ trợ trước đó | In scope | Trung bình |
| Mobile OS A | Phiên bản hỗ trợ tối thiểu | In scope | Cao |
| Browser C | Không được hỗ trợ | Out of scope | Không áp dụng, cần ghi căn cứ |

Mẫu số nên dựa trên ma trận hỗ trợ được xác nhận. Không thêm hoặc bỏ nền tảng tùy ý để làm tỷ lệ đẹp hơn.

### 9.2. Pairwise và tổ hợp cấu hình

Nếu có 4 trình duyệt, 3 hệ điều hành và 3 locale, kiểm thử toàn bộ tổ hợp có thể tốn kém. Pairwise testing chọn các tổ hợp sao cho mỗi cặp giá trị xuất hiện ít nhất một lần. Cách này giảm số tổ hợp nhưng không chứng minh mọi tương tác bậc cao đều được kiểm tra.

Với rủi ro cao, bổ sung tổ hợp cụ thể như browser × locale hoặc OS × authentication method.

### 9.3. Ghi cấu hình thực tế

Mỗi execution cần lưu build, browser/version, OS, viewport, locale, timezone, feature flag và dependency version có ảnh hưởng. Chỉ ghi “tested on staging” là chưa đủ để tái hiện.

## 10. Risk coverage: đo theo rủi ro thay vì đếm test

Risk coverage giúp tập trung vào những failure có tác động lớn. Một rủi ro có thể cần nhiều kịch bản: điều kiện bình thường, biên, lỗi phụ thuộc, retry và concurrency.

### 10.1. Định nghĩa risk scenario

Mỗi rủi ro nên mô tả:

- Tài sản hoặc mục tiêu bị ảnh hưởng.
- Sự kiện hoặc điều kiện có thể gây lỗi.
- Hậu quả nếu lỗi xảy ra.
- Khả năng xảy ra và mức tác động.
- Biện pháp kiểm soát.
- Test scenario và bằng chứng cần có.

Ví dụ: thanh toán bị gửi lặp sau timeout có thể dẫn đến ghi nợ hai lần. Test cần xác minh idempotency key, retry, callback trùng và trạng thái giao dịch.

### 10.2. Risk-weighted coverage

Có thể gán trọng số cho từng rủi ro theo mức ưu tiên đã thống nhất. Một công thức minh họa:

\[
\text{Risk-weighted coverage} =
\frac{\sum \text{trọng số của rủi ro đã được xác minh đủ tiêu chí}}
{\sum \text{trọng số của rủi ro trong phạm vi}}
\times 100\%
\]

Phải định nghĩa “đã được xác minh đủ tiêu chí” trước khi tính. Một rủi ro có thể cần nhiều test bắt buộc; chỉ một test PASS chưa đủ nếu các kịch bản retry hoặc concurrent vẫn chưa chạy.

Nếu một rủi ro mới chỉ được thực thi nhưng FAIL, nó đã được kiểm tra nhưng chưa được xác minh đạt. Có thể báo thêm execution coverage theo rủi ro và verified risk coverage để không làm mất khác biệt này.

### 10.3. Không để trọng số che rủi ro nghiêm trọng

Một chỉ số tổng hợp có thể cao dù một rủi ro nghiêm trọng chưa được kiểm tra. Luôn liệt kê rủi ro trọng yếu còn hở, không chỉ báo phần trăm tổng.

## 11. Ví dụ xuyên suốt: coverage cho dịch vụ đặt hàng

Nhóm kiểm thử một dịch vụ đặt hàng với bốn yêu cầu và chín acceptance criteria:

| Requirement | Tiêu chí bắt buộc | Số criterion |
| --- | --- | ---: |
| REQ-SHIP: Phí giao hàng | Dưới ngưỡng; đúng ngưỡng; trên ngưỡng | 3 |
| REQ-PAY: Idempotency thanh toán | Retry cùng key; request trùng đồng thời | 2 |
| REQ-TENANT: Cô lập tenant | Cùng tenant được phép; tenant khác bị từ chối | 2 |
| REQ-REFUND: Giới hạn hoàn tiền | Trong giới hạn; vượt giới hạn bị từ chối | 2 |
| **Tổng** | | **9** |

Trạng thái thiết kế và thực thi:

| Requirement | Criterion có test liên kết | Criterion đã thực thi | Criterion PASS |
| --- | ---: | ---: | ---: |
| REQ-SHIP | 3 | 2 | 2 |
| REQ-PAY | 2 | 2 | 1 |
| REQ-TENANT | 2 | 2 | 2 |
| REQ-REFUND | 0 | 0 | 0 |
| **Tổng** | **7** | **6** | **5** |

Từ dữ liệu trên:

- Criterion design coverage = 7/9 = 77,8%.
- Criterion execution coverage = 6/9 = 66,7%.
- Criterion passed verification coverage = 5/9 = 55,6%.
- Requirement design coverage = 3/4 = 75%.
- Requirement fully verified coverage = 1/4 = 25%, vì chỉ REQ-TENANT có tất cả criterion bắt buộc PASS.

REQ-SHIP có một criterion chưa chạy. REQ-PAY đã thực thi cả hai criterion nhưng một criterion FAIL. REQ-REFUND chưa có test liên kết. Chỉ số 75% requirement design coverage không có nghĩa 75% yêu cầu đã đạt.

### 11.1. Ưu tiên hành động

1. Điều tra failure idempotency ở REQ-PAY vì có nguy cơ giao dịch trùng.
2. Chạy criterion còn thiếu của REQ-SHIP.
3. Thiết kế test cho REQ-REFUND.
4. Giữ REQ-TENANT ở trạng thái đã xác minh trong phạm vi hai criterion.
5. Cập nhật matrix và tính lại coverage sau khi có bằng chứng mới.

### 11.2. Báo cáo trung thực

Một kết luận phù hợp có thể là: “75% requirement trong phạm vi đã có test liên kết; 25% requirement đã được xác minh đầy đủ. Một criterion thanh toán đã FAIL, một criterion phí giao hàng chưa chạy và hai criterion hoàn tiền chưa có test.”

Kết luận này cho biết phần nào có thiết kế, phần nào đã chạy, phần nào đạt và phần nào còn thiếu. Nó hữu ích hơn một con số coverage chung.

## 12. Thiết kế traceability và quản lý thay đổi

Coverage chỉ đáng tin nếu liên kết giữa đối tượng và test được duy trì.

### 12.1. Traceability hai chiều

Nên truy vết:

- Requirement → acceptance criteria → test case.
- Test case → requirement/risk được xác minh.
- Test execution → build, dataset, môi trường và evidence.
- Defect → test, requirement và failure scenario liên quan.

Truy vết hai chiều giúp tìm yêu cầu chưa có test và test không còn liên kết với mục tiêu nào.

### 12.2. Khi requirement thay đổi

Khi yêu cầu được thêm, sửa, xóa hoặc chia nhỏ:

1. Xác định criterion thay đổi.
2. Xem test nào bị ảnh hưởng.
3. Cập nhật dữ liệu và expected result.
4. Đánh giá lại test đã chạy trên phiên bản cũ.
5. Cập nhật mẫu số và phạm vi coverage.
6. Ghi lý do thay đổi tỷ lệ.

Không giữ test cũ như bằng chứng cho criterion mới nếu ý nghĩa đã thay đổi.

### 12.3. Test không liên kết

Test không có requirement link có thể là test thăm dò, kiểm tra kỹ thuật hoặc kiểm thử rủi ro. Không cần loại bỏ tự động, nhưng phải gắn mục tiêu phù hợp để biết nó đóng góp bằng chứng cho đâu.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ ghi “coverage 90%” | Không biết đo đối tượng nào | Ghi tên metric, đơn vị và phạm vi |
| Dùng code coverage thay requirement coverage | Bỏ sót yêu cầu chưa được kiểm tra | Báo riêng từng loại |
| Tính requirement có một test liên kết là đã đạt | Phóng đại verified coverage | Tách designed, executed và passed |
| Đếm test FAIL là criterion PASS | Nhầm thực thi với xác minh đạt | Báo execution và verified coverage riêng |
| Bỏ qua SKIPPED/ABORTED trong báo cáo | Che giấu khoảng trống thực thi | Ghi trạng thái và ảnh hưởng coverage |
| Thay đổi mẫu số mà không ghi lý do | Không so sánh được theo thời gian | Version scope và giải thích thay đổi |
| Dùng N/A để loại trường hợp khó | Coverage tăng giả tạo | Cần căn cứ và người xác nhận |
| Đạt statement coverage rồi kết luận test đủ | Có thể chưa kiểm tra branch/condition hoặc oracle | Chọn tiêu chí code phù hợp và review assertion |
| Đếm mọi tổ hợp cấu hình là bắt buộc | Chi phí kiểm thử quá lớn | Chọn pairwise và bổ sung theo rủi ro |
| Chỉ dùng trung bình có trọng số | Rủi ro nghiêm trọng có thể bị che | Liệt kê các risk gap trọng yếu |
| Không cập nhật traceability | Số liệu lỗi thời | Review liên kết khi requirement thay đổi |

## 14. Checklist xây dựng báo cáo coverage

1. **Đối tượng:** Đang đo requirement, criterion, test, code, data, interface, configuration hay risk?
2. **Mục tiêu:** Số liệu này hỗ trợ quyết định nào?
3. **Phạm vi:** Build, release, module, môi trường và thời gian nào?
4. **Đơn vị đếm:** Một item trong mẫu số là gì?
5. **Mẫu số:** Tổng số item áp dụng được xác định từ đâu?
6. **Loại trừ:** Out of scope và N/A có căn cứ không?
7. **Tiêu chí:** Designed, executed hay passed được tính là covered?
8. **Trạng thái:** FAIL, BLOCKED, SKIPPED, ABORTED và NOT RUN được xử lý ra sao?
9. **Traceability:** Có liên kết đến test và evidence không?
10. **Rủi ro:** Khoảng trống nào có tác động cao nhất?
11. **Lịch sử:** Mẫu số hoặc tiêu chí có thay đổi so với báo cáo trước không?
12. **Giới hạn:** Số liệu không chứng minh điều gì?
13. **Hành động:** Test nào cần bổ sung, chạy lại hoặc điều tra?

## 15. Bài tập tự kiểm tra

Một nhóm đánh giá release với 12 acceptance criteria:

- 9 criterion đã có test liên kết.
- Trong 9 criterion đó, 7 đã được thực thi.
- 5 criterion có tất cả test bắt buộc PASS.
- 1 criterion có test FAIL.
- 1 criterion bị BLOCKED vì sandbox không hoạt động.
- 3 criterion chưa có test.

Ngoài ra, công cụ code coverage báo statement coverage 92% và branch coverage 76%.

Hãy:

1. Tính design coverage, execution coverage và passed verification coverage theo criterion.
2. Giải thích vì sao statement coverage 92% không thay thế requirement coverage.
3. Nêu các khoảng trống cần được đưa vào báo cáo release.
4. Đề xuất thứ tự hành động tiếp theo.

<details>
<summary>Gợi ý đáp án</summary>

- Design coverage = 9/12 = 75%.
- Execution coverage = 7/12 = 58,3%.
- Passed verification coverage = 5/12 = 41,7%.
- Có 3 criterion chưa có test, 1 criterion FAIL và 1 criterion BLOCKED. Bảy criterion đã thực thi không có nghĩa tất cả đã đạt.
- Statement coverage 92% chỉ cho biết tỷ lệ câu lệnh trong phạm vi mã đã được thực thi. Nó không cho biết yêu cầu nào đã được xác minh, expected result có đúng hay branch/condition nào còn thiếu. Branch coverage 76% là một chỉ số code khác.
- Báo cáo cần nêu rõ mẫu số 12, trạng thái từng criterion, build/môi trường và các giới hạn. Không gộp criterion BLOCKED vào PASS.
- Ưu tiên điều tra criterion FAIL theo rủi ro; khôi phục sandbox và chạy criterion BLOCKED; thiết kế test cho ba criterion chưa có liên kết; sau đó cập nhật traceability và tính lại các metric.

</details>

## Ghi nhớ

Độ bao phủ chỉ có ý nghĩa khi gắn với một đối tượng, phạm vi, đơn vị đếm và tiêu chí cụ thể. Requirement coverage, acceptance-criteria coverage, test execution coverage, code coverage, data coverage, interface coverage, configuration coverage và risk coverage trả lời những câu hỏi khác nhau. Hãy xác định mẫu số trước khi tính, tách thiết kế khỏi thực thi và xác minh đạt, giữ trạng thái FAIL/BLOCKED/SKIPPED/ABORTED/NOT RUN riêng, đồng thời duy trì traceability đến bằng chứng. Coverage cao không chứng minh sản phẩm không có defect; nó giúp chỉ ra phần đã được kiểm tra và khoảng trống cần xử lý theo rủi ro.
