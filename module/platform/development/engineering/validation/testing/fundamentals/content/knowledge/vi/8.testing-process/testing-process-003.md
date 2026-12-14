# Theo dõi, đối chiếu tiến độ và điều chỉnh hoạt động kiểm thử

> **Chương:** Quy trình kiểm thử  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, các cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao cần theo dõi và điều chỉnh hoạt động kiểm thử?

Một nhóm chuẩn bị phát hành tính năng đặt vé xem phim. Kế hoạch có 120 test case. Sau hai ngày, dashboard cho thấy 76 test đã được đưa vào thực thi: 60 pass, 12 fail và 4 blocked; còn 44 test chưa chạy. Trong số test chưa chạy có các kịch bản thanh toán lặp và giữ ghế đồng thời. Một lỗi nghiêm trọng liên quan đến giữ ghế vẫn đang mở, trong khi môi trường thanh toán sandbox thường xuyên gián đoạn.

Nếu chỉ nhìn tỷ lệ pass trên các test đã có kết quả, nhóm có thể tưởng rằng công việc gần hoàn thành. Nhưng tỷ lệ đó không nói lên các kịch bản quan trọng đã được kiểm tra chưa, test blocked có thể chạy lại khi nào, hay lỗi nghiêm trọng đã được xử lý chưa.

Theo dõi kiểm thử giúp biết công việc thực tế đang ở đâu so với kế hoạch, phát hiện trở ngại và đánh giá chất lượng bằng chứng. Đối chiếu giúp nhận ra chênh lệch và nguyên nhân. Điều chỉnh giúp thay đổi thứ tự, phạm vi, nguồn lực hoặc phương pháp để tập trung vào rủi ro quan trọng nhất.

Ba hoạt động phải đi cùng nhau:

1. **Theo dõi (monitoring):** thu thập trạng thái thực thi, coverage, defect, môi trường, dữ liệu và nguồn lực.
2. **Đối chiếu (assessment):** so sánh kết quả với baseline, mục tiêu, tiêu chí hoàn tất và rủi ro.
3. **Điều chỉnh/kiểm soát (control):** quyết định hành động tiếp theo, giao người phụ trách và theo dõi hiệu quả.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Lập baseline và theo dõi tiến độ kiểm thử theo phạm vi, thời gian, trạng thái và mức rủi ro.
- Phân biệt số lượng test đã thiết kế, đã thực thi, pass, fail, blocked và not run.
- Đọc đúng các chỉ số execution progress, pass rate, requirement/risk coverage và defect trend.
- Nhận diện chậm tiến độ, thiếu bằng chứng, môi trường không ổn định, dữ liệu không phù hợp và test flaky.
- Điều chỉnh thứ tự, phạm vi, phương pháp, môi trường và nguồn lực theo rủi ro.
- Viết báo cáo kiểm thử nêu rõ chênh lệch, nguyên nhân, giới hạn và quyết định cần thiết.

## 2. Theo dõi, đánh giá và kiểm soát khác nhau thế nào?

| Hoạt động | Câu hỏi | Ví dụ |
|---|---|---|
| **Monitoring — theo dõi** | Chuyện gì đang xảy ra? | Hôm nay 18 test đã chạy, 14 pass, 2 fail, 2 blocked. |
| **Assessment — đánh giá/đối chiếu** | Kết quả có phù hợp kế hoạch và rủi ro không? | Hai test fail thuộc luồng thanh toán; sáu test rủi ro cao vẫn chưa chạy. |
| **Control — điều chỉnh/kiểm soát** | Cần làm gì tiếp theo, ai thực hiện? | Ưu tiên xử lý lỗi thanh toán, khôi phục sandbox và chuyển nguồn lực sang kiểm thử retry. |

Theo dõi không chỉ là cập nhật dashboard. Số test chạy mỗi ngày giảm có thể do môi trường hỏng, test dài hơn, dữ liệu chưa sẵn sàng hoặc nhóm đang điều tra lỗi quan trọng. Không nên kết luận năng suất thấp chỉ từ một con số.

~~~mermaid
flowchart TD
    A["Kế hoạch, baseline và tiêu chí hoàn tất"] --> B["Thu thập trạng thái, kết quả và bằng chứng"]
    B --> C["Đối chiếu tiến độ, coverage, defect và rủi ro"]
    C --> D{"Có chênh lệch hoặc rủi ro mới?"}
    D -->|Không| E["Tiếp tục theo dõi"]
    E --> B
    D -->|Có| F["Phân tích nguyên nhân và tác động"]
    F --> G["Chọn hành động, owner và thời hạn"]
    G --> H["Thực hiện điều chỉnh"]
    H --> I["Đo lại và xác nhận hiệu quả"]
    I --> B
~~~

Nếu điều chỉnh làm thay đổi phạm vi hoặc thời hạn, cần cập nhật baseline và thông báo cho các bên liên quan. Không âm thầm thay mục tiêu để dashboard trở lại màu xanh.

## 3. Bắt đầu từ kế hoạch và baseline có thể đo được

**Baseline kiểm thử** là mốc tham chiếu đã thống nhất để so sánh tiến độ và kết quả. Baseline không chỉ là ngày bắt đầu và ngày kết thúc; nó cần xác định phạm vi, tiêu chí, giả định và điều kiện thực hiện.

### 3.1. Những gì cần có trong kế hoạch

| Thành phần | Nội dung cần xác định |
|---|---|
| Phạm vi | Tính năng, yêu cầu, đối tượng, hệ thống, phiên bản và phần ngoài phạm vi. |
| Rủi ro | Failure có thể xảy ra, tác động, phơi nhiễm và ưu tiên kiểm thử. |
| Căn cứ | Requirement, acceptance criteria, hợp đồng API, mô hình trạng thái và tiêu chuẩn chất lượng. |
| Hoạt động | Review, thiết kế test, chuẩn bị dữ liệu, môi trường, thực thi, retest, regression và UAT. |
| Ước lượng | Công sức, thời lượng, người thực hiện, phụ thuộc và khoảng đệm. |
| Mốc | Build sẵn sàng, test cycle, triage, regression và release decision. |
| Tiêu chí vào/ra | Điều kiện bắt đầu, điều kiện hoàn tất và ngưỡng cần escalation. |
| Báo cáo | Chỉ số, nguồn dữ liệu, nhịp cập nhật, người nhận và người quyết định. |

Kế hoạch cần đủ chi tiết để quản lý, nhưng không nên tạo cảm giác chính xác giả. Ước lượng ban đầu là giả định có thể thay đổi khi nhóm phát hiện test khó tái hiện, môi trường không ổn định hoặc phạm vi yêu cầu tăng.

### 3.2. Baseline minh họa cho tính năng đặt vé

| Nhóm công việc | Kế hoạch ban đầu | Điều kiện hoàn tất |
|---|---|---|
| Review yêu cầu | 15 yêu cầu và tiêu chí | Quy tắc giữ ghế, thanh toán và hết hạn được làm rõ. |
| Thiết kế test | 120 test case | Test liên kết với yêu cầu/rủi ro; expected result có oracle. |
| Chuẩn bị môi trường | Staging, database, payment sandbox | Smoke test môi trường đạt; dữ liệu thử có thể tái tạo. |
| Thực thi | Unit, integration, system, security, performance và UAT theo phạm vi | Kết quả và giới hạn được ghi; tiêu chí phát hành trọng yếu được xem xét. |
| Sửa lỗi và xác minh | Retest, regression | Defect ưu tiên cao đã xử lý hoặc có quyết định rủi ro được phê duyệt. |

Baseline có thể phân rã theo sprint, build hoặc test cycle. Khi có thay đổi, lưu **baseline ban đầu**, **baseline được phê duyệt mới** và lý do để người đọc hiểu sự thay đổi.

### 3.3. Tiêu chí vào và ra

**Entry criteria** mô tả điều kiện để bắt đầu một hoạt động: build sẵn sàng, môi trường truy cập được, test basis đủ rõ, dữ liệu có thể tạo và dependency đáp ứng.

**Exit criteria** mô tả điều kiện kết thúc một hoạt động hoặc giai đoạn: test trọng yếu đã chạy, kết quả được ghi nhận, defect được phân loại, rủi ro còn lại được đánh giá và báo cáo được chấp thuận.

Ví dụ entry criteria cho system test:

- Bản dựng có mã phiên bản/commit rõ.
- Các service phụ thuộc và database test hoạt động.
- Dữ liệu và tài khoản theo vai trò đã chuẩn bị.
- Smoke test đạt.
- Yêu cầu và acceptance criteria của luồng đặt vé đã được thống nhất.

Ví dụ exit criteria:

- Các kịch bản rủi ro cao trong phạm vi đã thực thi hoặc có ngoại lệ được ghi nhận.
- Không còn defect blocker chưa có quyết định xử lý.
- Retest và regression cần thiết đã hoàn tất.
- Test blocked/not run và khác biệt môi trường được báo cáo.
- Chủ sở hữu rủi ro xem xét bằng chứng trước quyết định phát hành.

Exit criteria không nhất thiết yêu cầu mọi test trong mọi dự án đều pass. Nếu có ngoại lệ, phải ghi rõ **ai chấp nhận, trên cơ sở nào và với điều kiện gì**.

## 4. Theo dõi trạng thái thực thi test

Mỗi test case hoặc test run cần có trạng thái nhất quán. Quy ước cụ thể tùy công cụ, nhưng nên phân biệt:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| **Not run** | Chưa thực thi. | Xác định lý do, ưu tiên và thời điểm dự kiến. |
| **In progress** | Đang thực hiện, chưa có kết luận. | Theo dõi người phụ trách và trở ngại. |
| **Pass** | Đã chạy, actual đáp ứng expected trong điều kiện ghi nhận. | Lưu bằng chứng, build và môi trường. |
| **Fail** | Đã chạy, actual không đáp ứng expected. | Ghi failure, phân tích và liên kết defect. |
| **Blocked** | Không thể kết luận vì điều kiện cản trở. | Ghi nguyên nhân, tác động và điều kiện gỡ chặn. |
| **Skipped / Deferred** | Chủ động không chạy hoặc dời sang giai đoạn khác. | Ghi lý do và người phê duyệt; không tính là pass. |

Không nên gộp blocked, skipped và not run thành một trạng thái không giải thích. Blocked thường do trở ngại ngoài test; skipped/deferred là quyết định phạm vi hoặc ưu tiên; not run chỉ mô tả chưa thực thi.

### 4.1. Một test run cần lưu thông tin gì?

- Test ID, requirement/risk ID và test suite.
- Build/commit, cấu hình và thời điểm chạy.
- Môi trường, dependency thật/mock/sandbox và dữ liệu.
- Người hoặc công cụ thực hiện.
- Expected result, actual result và trạng thái.
- Log, trace, ảnh hoặc kết quả đối soát phù hợp.
- Defect ID nếu fail; blocker/owner nếu không thể chạy.

Một test pass trên build cũ không tự động là bằng chứng cho build mới. Khi build thay đổi, cần xác định test nào phải chạy lại theo tác động và rủi ro.

### 4.2. Tránh đếm trùng

Một test case có thể được chạy nhiều lần trên nhiều build. Báo cáo cần phân biệt:

- **Test case được thiết kế:** số định danh test trong phạm vi.
- **Test case đã thực thi ít nhất một lần:** số test có lần chạy trong cycle.
- **Test run:** số lần thực thi, có thể nhiều hơn số test case.
- **Kết quả hiện tại của build/cycle:** trạng thái của lần chạy được chọn làm căn cứ báo cáo.

Nếu một test fail ở build trước rồi pass ở build mới, không nên cộng cả hai như hai test case khác nhau. Có thể báo lịch sử lần chạy và trạng thái hiện tại riêng.

## 5. Đọc đúng các chỉ số tiến độ

Chỉ số chỉ hữu ích khi có **định nghĩa, mẫu số, khoảng thời gian và phạm vi**. Cần công bố cách tính thay vì chỉ hiển thị phần trăm.

### 5.1. Execution progress — tiến độ thực thi

Một cách tính đơn giản:

$$
\text{Execution progress} =
\frac{\text{Số test case đã có kết quả thực thi}}{\text{Tổng test case trong phạm vi}} \times 100\%
$$

Trong công thức này, “đã có kết quả thực thi” có thể tính pass + fail; tổ chức có thể báo riêng blocked nếu muốn theo dõi số test đã bắt đầu nhưng chưa có kết luận. Cần nêu quy ước rõ.

Ví dụ: kế hoạch 120 test, 72 test đã hoàn tất có kết quả (60 pass + 12 fail), 4 blocked và 44 not run. Nếu định nghĩa chỉ tính pass + fail, execution progress là **72/120 = 60%**. Bốn blocked chiếm 3,3% tổng phạm vi và cần được báo riêng; không cộng vào số test hoàn tất.

### 5.2. Pass rate — tỷ lệ pass

Một cách tính thường dùng:

$$
\text{Pass rate} =
\frac{\text{Pass}}{\text{Pass} + \text{Fail}} \times 100\%
$$

Với 60 pass và 12 fail: **60/72 = 83,3%** trên các test có kết quả pass/fail. Công thức không bao gồm blocked, not run, skipped. Vì vậy phải báo kèm số lượng và trạng thái đó; không gọi 83,3% là “83,3% chất lượng sản phẩm”.

Nếu có test flaky hoặc nhiều lần retry, cần nói pass rate tính theo **test case hiện tại**, **test run**, hay lần chạy cuối; ba cách có thể cho kết quả khác nhau.

### 5.3. Requirement và risk coverage

**Requirement coverage** có thể được định nghĩa là tỷ lệ yêu cầu trong phạm vi có ít nhất một test phù hợp được liên kết; nhưng “có test thiết kế”, “đã thực thi” và “đã đạt” là ba trạng thái khác nhau.

Ví dụ:

- 15 yêu cầu trong phạm vi.
- 13 yêu cầu có test liên kết.
- 10 yêu cầu có ít nhất một test đã thực thi.
- 8 yêu cầu có bằng chứng đạt cho các tiêu chí bắt buộc.

Không thể rút gọn tất cả thành “87% requirement coverage” mà không nói rõ đang đếm gì.

**Risk coverage** xem xét các kịch bản rủi ro đã nhận diện:

- Rủi ro cao nào có test?
- Test đã thực thi trên môi trường nào?
- Bằng chứng có đủ tin cậy và đại diện không?
- Rủi ro nào chưa có cách kiểm tra hoặc chưa được kiểm soát?

Một test suite có 100% test case chạy nhưng thiếu kịch bản callback thanh toán lặp vẫn có thể có risk coverage kém.

### 5.4. Defect trend — xu hướng lỗi

Theo dõi các chiều:

- Defect mới, đang mở, đã sửa, đã xác minh và đã đóng.
- Severity/priority và tuổi của defect.
- Defect mở lại sau khi xác minh.
- Defect lọt tới môi trường sau kiểm thử (escape) nếu có dữ liệu.
- Thời gian từ phát hiện đến triage, sửa và xác nhận.

Số defect tăng có thể do test tốt hơn, phạm vi rộng hơn hoặc chất lượng giảm. Số defect giảm có thể vì đã sửa được nhiều lỗi, nhưng cũng có thể vì nhóm chưa chạy các test có khả năng phát hiện lỗi. Luôn đọc xu hướng cùng với **test execution, phạm vi, thay đổi build và mức phơi nhiễm**.

### 5.5. Các tín hiệu bổ sung

| Tín hiệu | Câu hỏi cần trả lời |
|---|---|
| Môi trường sẵn sàng | Bao nhiêu thời gian test bị mất do môi trường hoặc dependency? |
| Dữ liệu sẵn sàng | Dữ liệu có đúng trạng thái, đủ quyền và có thể tái tạo không? |
| Test flaky | Test nào cho kết quả không ổn định khi không có thay đổi sản phẩm? |
| Năng suất thực thi | Test nào mất nhiều thời gian, phụ thuộc thao tác thủ công hoặc chờ bên ngoài? |
| Retest/regression | Sau khi sửa, test xác nhận và test liên quan đã chạy lại chưa? |
| Coverage theo nền tảng | Trình duyệt, thiết bị, cấu hình hoặc phiên bản nào đã được kiểm tra? |

## 6. Đối chiếu kế hoạch với thực tế

Một báo cáo tiến độ cần trả lời ba câu:

1. **Đang ở đâu so với baseline?**
2. **Chênh lệch do nguyên nhân nào?**
3. **Ảnh hưởng tới mục tiêu chất lượng và thời điểm quyết định ra sao?**

### 6.1. Đối chiếu theo phạm vi và thời gian

| Hạng mục | Baseline | Thực tế tại ngày báo cáo | Chênh lệch/nhận xét |
|---|---|---|---|
| Test case thiết kế | 120 | 120 | Đạt mục tiêu thiết kế. |
| Test hoàn tất pass/fail | 80 dự kiến | 72 | Chậm 8 so với đường cơ sở. |
| Test blocked | 0 dự kiến | 4 | Môi trường sandbox gây trở ngại. |
| Defect severity cao mở | 0 ở mốc release | 1 | Có nguy cơ ảnh hưởng quyết định phát hành. |
| Kịch bản rủi ro cao đã chạy | 100% trong phạm vi | 7/10 | Còn ba kịch bản chưa có bằng chứng thực thi. |

Các số liệu ở bảng chỉ là ví dụ. Không nên dùng một biểu đồ phần trăm chung để che việc các hạng mục có mức quan trọng khác nhau.

### 6.2. Đối chiếu theo rủi ro

| Kịch bản | Mức ưu tiên | Trạng thái | Bằng chứng/việc còn thiếu |
|---|---|---|---|
| Hai khách giữ cùng ghế cuối cùng | Rất cao | Fail | Có hai lượt giữ thành công; cần sửa và retest concurrency. |
| Callback thanh toán lặp | Rất cao | Not run | Chưa có dữ liệu callback lặp trên sandbox. |
| Thông báo trạng thái trên màn hình nhỏ | Trung bình | Pass | Đã thử trên các thiết bị thuộc ma trận hiện tại. |

Nếu chỉ còn một ngày, không nên chọn test theo thứ tự dễ chạy. Ưu tiên lỗi bán trùng ghế và callback lặp trước khi mở rộng test màu sắc hoặc bố cục ít tác động.

### 6.3. Phân tích nguyên nhân chênh lệch

Phân loại nguyên nhân giúp chọn biện pháp đúng:

- **Phạm vi tăng:** yêu cầu mới, thay đổi acceptance criteria, thêm trình duyệt/thiết bị.
- **Build chưa sẵn sàng:** lỗi tích hợp, migration hoặc cấu hình chưa ổn định.
- **Môi trường/dependency:** sandbox hỏng, queue chậm, thiếu quyền hoặc tài nguyên.
- **Dữ liệu:** fixture sai, trạng thái cũ còn sót, dữ liệu nhạy cảm không được phép dùng.
- **Test design:** expected result chưa rõ, thiếu test oracle hoặc test case phải viết lại.
- **Defect:** failure cần điều tra, sửa và regression.
- **Nguồn lực/phụ thuộc:** người có kỹ năng chuyên biệt chưa sẵn sàng, chờ nghiệp vụ/đối tác.
- **Ước lượng chưa chính xác:** test phức tạp hơn dự kiến, thời gian điều tra và retest chưa được tính.

Không nên kết luận “QA chậm” khi chưa biết phần lớn thời gian đang bị tiêu hao ở đâu.

## 7. Dự báo tiến độ và thời điểm hoàn tất

Dự báo giúp nhóm sớm nhận ra mốc có nguy cơ trễ, nhưng phải thể hiện **giả định và độ bất định**.

### 7.1. Dự báo đơn giản bằng tốc độ thực thi

Giả sử còn 48 test chưa có kết quả và nhóm hoàn tất trung bình 12 test/ngày trong ba ngày gần nhất. Phép chia đơn giản cho ra 4 ngày làm việc.

Đây chỉ là ước lượng thô. Nó giả định:

- Test còn lại có độ phức tạp tương tự test đã chạy.
- Build, môi trường và dữ liệu tiếp tục sẵn sàng.
- Không phát sinh nhiều defect cần điều tra, retest hoặc regression.
- Nhân lực và dependency không thay đổi.

Nếu 12 test còn lại là security/performance hoặc concurrency khó chạy, dự báo 4 ngày có thể quá lạc quan. Nên dự báo theo **nhóm công việc và độ phức tạp**, không chỉ theo số lượng.

### 7.2. Tách thời gian theo công việc

| Nhóm việc còn lại | Ước lượng minh họa | Phụ thuộc/rủi ro |
|---|---:|---|
| Chạy test chức năng còn lại | 1 ngày | Build và dữ liệu sẵn sàng. |
| Sửa lỗi giữ ghế đồng thời | 1–2 ngày | Điều tra, review và build mới. |
| Retest và regression | 1 ngày | Phụ thuộc bản sửa. |
| Khôi phục sandbox, chạy callback lặp | 0,5–1 ngày | Phụ thuộc môi trường đối tác. |
| Tổng hợp bằng chứng và đánh giá release | 0,5 ngày | Cần kết quả và người quyết định sẵn sàng. |

Không cộng máy móc các khoảng thời gian nếu công việc có thể song song; cũng không bỏ qua quan hệ phụ thuộc. Cần nêu mốc sớm nhất và yếu tố có thể làm thay đổi dự báo.

### 7.3. Burndown và burnup

- **Burndown:** khối lượng công việc còn lại theo thời gian.
- **Burnup:** khối lượng hoàn thành so với tổng phạm vi; hữu ích khi phạm vi có thể tăng.

Nếu số test còn lại giảm nhưng tổng số test cũng bị cắt, burndown có thể trông tốt hơn mà rủi ro chưa được xử lý. Burnup giúp nhìn thấy thay đổi phạm vi, nhưng vẫn cần phân loại test theo rủi ro và trạng thái bằng chứng.

## 8. Điều chỉnh hoạt động kiểm thử theo rủi ro

Khi thấy chênh lệch, nhóm cần chọn **điều chỉnh cụ thể**, không chỉ cập nhật màu dashboard.

### 8.1. Các đòn bẩy điều chỉnh

| Đòn bẩy | Khi nên xem xét | Ví dụ |
|---|---|---|
| **Thứ tự ưu tiên** | Rủi ro cao chưa được kiểm tra, có failure nghiêm trọng. | Chuyển concurrency và payment retry lên trước test UI ít rủi ro. |
| **Phạm vi** | Thời gian không đủ để kiểm tra mọi cấu hình. | Thu hẹp rollout hoặc loại một nền tảng khỏi release nếu có quyết định phù hợp. |
| **Phương pháp** | Test thủ công lặp lại nhiều, cần phản hồi nhanh; hoặc automation không phù hợp. | Tự động hóa regression ổn định; giữ exploratory testing cho hành vi mới. |
| **Môi trường** | Sandbox hoặc staging không phản ánh điều kiện cần. | Khôi phục sandbox, dựng fault injection hoặc môi trường đại diện. |
| **Dữ liệu** | Thiếu trạng thái hiếm, dữ liệu biên hoặc dữ liệu cô lập. | Tạo fixture cho callback trùng, ghế hết hạn và nhiều người dùng đồng thời. |
| **Nguồn lực** | Có bottleneck chuyên môn hoặc dependency. | Nhờ kỹ sư database hỗ trợ test transaction; yêu cầu nghiệp vụ làm rõ oracle. |
| **Tiêu chí phát hành** | Có rủi ro mới hoặc thay đổi phạm vi. | Cập nhật exit criteria, yêu cầu bằng chứng bổ sung và phê duyệt ngoại lệ. |
| **Thời gian** | Ước lượng ban đầu không còn thực tế. | Điều chỉnh mốc release và thông báo tác động dựa trên dữ liệu. |

### 8.2. Không cắt giảm tùy tiện

Khi thiếu thời gian, có thể:

- Giảm test trùng lặp có giá trị thông tin thấp.
- Dùng kiểm thử theo rủi ro để tập trung vào kịch bản tác động lớn.
- Chạy song song các test độc lập nếu môi trường và dữ liệu cho phép.
- Tự động hóa test lặp lại, ổn định và có oracle rõ.
- Thu hẹp phạm vi release khi có thể cô lập rủi ro và người có thẩm quyền chấp thuận.

Không nên:

- Bỏ qua test bảo mật hoặc tính toàn vẹn dữ liệu trọng yếu chỉ để đạt ngày release.
- Đánh dấu blocked/not run thành pass.
- Xóa test fail hoặc thay expected result không có căn cứ.
- Coi việc giảm mẫu số là tiến độ thật nếu rủi ro chưa được xem xét.
- Chấp nhận defect nghiêm trọng mà không ghi người có thẩm quyền và điều kiện xử lý.

### 8.3. Quy trình chọn hành động

1. Mô tả chênh lệch so với baseline.
2. Xác định nguyên nhân gốc hoặc giả thuyết có bằng chứng.
3. Ước lượng ảnh hưởng đến rủi ro, thời gian và phạm vi.
4. Đưa ra lựa chọn có thể thực hiện, gồm lợi ích và đánh đổi.
5. Giao owner, thời hạn và điều kiện hoàn tất.
6. Đo lại sau hành động; cập nhật kế hoạch và thông báo.

## 9. Quản lý defect như một phần của theo dõi tiến độ

Defect không chỉ là số lượng phiếu. Cần xem mức độ nghiêm trọng, ưu tiên, tuổi lỗi, trạng thái, vùng ảnh hưởng và tác động đến test còn lại.

### 9.1. Triage và phân loại

| Thuộc tính | Câu hỏi |
|---|---|
| **Severity** | Nếu failure xảy ra, hậu quả nghiêm trọng đến đâu? |
| **Priority** | Cần xử lý sớm đến mức nào so với công việc khác? |
| **Status** | New, triaged, in progress, fixed, ready for retest, verified, closed, reopened? |
| **Age** | Lỗi đã tồn tại bao lâu? |
| **Reproducibility** | Có tái hiện ổn định không, trên build/môi trường nào? |
| **Risk/requirement link** | Yêu cầu và kịch bản rủi ro nào bị ảnh hưởng? |
| **Owner/next action** | Ai chịu trách nhiệm và bước tiếp theo là gì? |

Severity và priority không giống nhau. Lỗi nhỏ về hiển thị có thể có priority cao trước một sự kiện lớn; lỗi nghiêm trọng nhưng chỉ xuất hiện ở phần không phát hành vẫn cần đánh giá tác động và phạm vi thay vì bỏ qua.

### 9.2. Đọc defect trend

Ví dụ:

| Thời điểm | Defect mới | Đã đóng sau xác minh | Đang mở cuối kỳ | Defect nghiêm trọng đang mở |
|---|---:|---:|---:|---:|
| Ngày 1 | 10 | 3 | 7 | 1 |
| Ngày 2 | 8 | 4 | 11 | 2 |
| Ngày 3 | 4 | 7 | 8 | 1 |

Số liệu minh họa. Defect đang mở cuối kỳ được tính từ tồn đầu + lỗi mới - lỗi đóng trong kỳ (bỏ qua các điều chỉnh khác trong ví dụ). Ngày 2 số lỗi mới ít hơn ngày 1 nhưng tồn mở tăng do số đóng thấp; ngày 3 tồn giảm. Dù vậy, vẫn còn một lỗi nghiêm trọng mở nên chưa thể kết luận rủi ro đã được kiểm soát.

### 9.3. Kết nối defect với retest và regression

Khi defect được đánh dấu fixed:

- Chạy **confirmation testing/retest** để xác minh failure cụ thể đã hết.
- Chạy **regression testing** ở các vùng chịu ảnh hưởng.
- Nếu retest fail, mở lại defect hoặc tạo defect liên kết theo quy trình.
- Ghi build, test ID, expected/actual và evidence.

Defect đóng trong công cụ chưa tự động có nghĩa test đã được xác minh. Báo cáo cần phân biệt “developer đã sửa” với “QA đã xác nhận”.

## 10. Theo dõi môi trường, dữ liệu và độ ổn định của test

Nhiều dự án trễ không phải vì thiếu người chạy test mà vì **không thể tạo điều kiện kiểm thử đáng tin cậy**.

### 10.1. Môi trường

Theo dõi:

- Tính sẵn sàng của staging, database, queue, sandbox và dịch vụ phụ thuộc.
- Khác biệt cấu hình giữa test và production.
- Build/version đã triển khai trên từng môi trường.
- Lỗi mạng, timeout, tài nguyên, certificate và quyền truy cập.
- Thời gian môi trường không sử dụng được và công việc bị ảnh hưởng.

Nếu môi trường không ổn định, hãy tách **failure của môi trường** khỏi **failure của sản phẩm** khi có đủ bằng chứng. Không nên gán mọi test fail cho môi trường chỉ vì chạy trên staging.

### 10.2. Dữ liệu

Theo dõi:

- Fixture có thể tạo lại, reset và cô lập không?
- Có đủ dữ liệu hợp lệ, biên, lỗi, lịch sử và trạng thái hiếm không?
- Test có phụ thuộc thứ tự chạy hoặc dữ liệu của test khác không?
- Dữ liệu có tuân thủ chính sách bảo vệ thông tin không?
- Kết quả có thể đối soát qua ID giao dịch hoặc correlation ID không?

Dữ liệu cần được quản lý để có thể tái tạo và dọn sạch. Với trường hợp đồng thời hoặc bất đồng bộ, phải ghi ID tương quan, thời điểm và số lần thử. Khi kiểm tra thanh toán, ưu tiên tài khoản và dữ liệu giả lập được phép; không đưa thông tin thẻ, token hoặc dữ liệu cá nhân vào log chia sẻ.

### 10.3. Flaky test

**Flaky test** là test có thể cho kết quả khác nhau dù sản phẩm và điều kiện liên quan không thay đổi đáng kể. Nguyên nhân có thể là race condition, thời gian chờ cố định, phụ thuộc bên ngoài, dữ liệu dùng chung hoặc môi trường không ổn định.

Theo dõi test flaky riêng:

1. Ghi lịch sử lần chạy và môi trường.
2. Xác định test nào chập chờn và mức ảnh hưởng tới pipeline.
3. Điều tra nguyên nhân thay vì rerun cho tới khi xanh.
4. Sửa điều kiện đồng bộ, dữ liệu, dependency hoặc cách chờ.
5. Nếu phải quarantine, ghi lý do, owner và thời hạn xử lý; test bị quarantine không được tính là đã cung cấp bằng chứng pass.

## 11. Tổ chức nhịp báo cáo và giao tiếp

Nhịp báo cáo phụ thuộc độ dài dự án và rủi ro. Điều quan trọng là người nhận có thông tin đủ sớm để hành động.

| Nhịp | Nội dung | Người dùng thông tin |
|---|---|---|
| **Trong ngày** | Test mới chạy, fail/blocker, build/môi trường, cần hỗ trợ gì. | Tester, developer, test lead. |
| **Daily sync** | Chênh lệch hôm qua, ưu tiên hôm nay, phụ thuộc đang chặn. | Nhóm delivery. |
| **Triage định kỳ** | Defect theo severity/priority, quyết định mở lại/đóng, owner. | QA, developer, product/engineering. |
| **Test cycle report** | Execution, pass/fail/blocked/not run, coverage, defect trend, rủi ro. | Test lead, product owner, quản lý dự án. |
| **Release readiness** | Exit criteria, bằng chứng trọng yếu, ngoại lệ, rủi ro tồn dư và khuyến nghị. | Người có thẩm quyền phát hành. |

Không cần gửi tất cả log cho mọi người. Báo cáo cấp quản lý cần **tác động, xu hướng, quyết định cần thiết**; báo cáo kỹ thuật cần **test ID, build, log, bước tái hiện và dữ liệu**.

### 11.1. Mẫu báo cáo trạng thái ngắn

~~~text
TEST STATUS — [Tính năng / Build / Ngày giờ]

PHẠM VI VÀ BASELINE
- Phạm vi: [...]
- Tổng test case trong phạm vi: [...]
- Baseline/mốc dự kiến: [...]

TIẾN ĐỘ THỰC THI
- Pass: [...]
- Fail: [...]
- Blocked: [...]
- Not run / deferred: [...]
- Execution progress (định nghĩa/mẫu số): [...]
- Pass rate (định nghĩa/mẫu số): [...]

COVERAGE VÀ CHẤT LƯỢNG BẰNG CHỨNG
- Yêu cầu/rủi ro ưu tiên cao đã có kết quả: [...]
- Kịch bản chưa chạy hoặc môi trường khác biệt: [...]
- Retest/regression còn lại: [...]

DEFECT VÀ TRỞ NGẠI
- Defect nghiêm trọng đang mở: [...]
- Blocker/môi trường/dữ liệu: [...]
- Nguyên nhân và tác động: [...]

DỰ BÁO VÀ ĐIỀU CHỈNH
- Mốc hoàn tất dự báo + giả định: [...]
- Việc ưu tiên tiếp theo: [...]
- Owner / thời hạn / hỗ trợ cần thiết: [...]

KHUYẾN NGHỊ / QUYẾT ĐỊNH CẦN CÓ
- Release / delay / limited rollout / bổ sung bằng chứng: [...]
- Rủi ro tồn dư và người chấp nhận: [...]
~~~

Mẫu này cần được điều chỉnh theo quy trình của nhóm. Số liệu phải lấy từ nguồn thống nhất; không tự ước lượng số pass hoặc coverage khi chưa có dữ liệu.

## 12. Ví dụ tổng hợp: điều chỉnh kế hoạch kiểm thử đặt vé

Giả sử tại cuối ngày thứ hai, nhóm có báo cáo sau. **Toàn bộ số liệu trong ví dụ là giả định để minh họa cách phân tích.**

### 12.1. Snapshot tiến độ

| Trạng thái | Số test | Diễn giải |
|---|---:|---|
| Tổng trong phạm vi | 120 | Baseline hiện tại. |
| Pass | 60 | Có kết quả đạt. |
| Fail | 12 | Có kết quả không đạt. |
| Blocked | 4 | Chưa kết luận vì trở ngại. |
| Not run | 44 | Chưa thực thi. |
| Đã có kết quả pass/fail | 72 | 60 + 12. |
| Execution progress theo định nghĩa pass + fail | 72/120 = **60%** | Không tính blocked/not run. |
| Pass rate trên test có kết quả pass/fail | 60/72 = **83,3%** | Không phải phần trăm chất lượng sản phẩm. |

Nhóm cũng biết 10 kịch bản rủi ro cao: 7 đã chạy có kết quả (5 pass, 2 fail), 1 blocked và 2 not run. Vì vậy, dù pass rate là 83,3%, **chưa đủ bằng chứng** cho các rủi ro trọng yếu.

### 12.2. Phân tích nguyên nhân

- Hai test fail thuộc xử lý giữ ghế đồng thời và callback thanh toán lặp.
- Bốn test blocked đều cần sandbox thanh toán; môi trường mất kết nối.
- Trong 44 test not run có test hồi quy thông báo, tương thích trình duyệt và ba kịch bản rủi ro cao.
- Một defect severity cao vẫn mở; bản sửa dự kiến cần build mới và retest.

### 12.3. Kế hoạch điều chỉnh

| Hành động | Lý do | Owner giả định | Điều kiện hoàn tất |
|---|---|---|---|
| Ưu tiên điều tra hai failure | Có nguy cơ bán trùng và xử lý giao dịch lặp. | Developer + QA | Có nguyên nhân/giải pháp, build mới và test xác nhận. |
| Khôi phục sandbox hoặc dựng phương án fault injection đại diện | Bốn test bị blocked và callback chưa có bằng chứng. | DevOps/integration owner | Môi trường hoạt động; test có thể chạy và đối soát. |
| Chạy ba kịch bản rủi ro cao chưa thực thi | Khoảng trống có tác động lớn. | QA | Có kết quả hoặc ngoại lệ được phê duyệt. |
| Chuyển test giao diện ít rủi ro sang sau | Dùng nguồn lực cho rủi ro trọng yếu. | Test lead | Ghi rõ phạm vi dời và tác động tới release. |
| Chốt lại dự báo sau build mới | Retest/regression phụ thuộc bản sửa. | Test lead + PM | Có ước lượng mới và phụ thuộc rõ. |

### 12.4. Kết luận phù hợp

> “Đợt kiểm thử có 72/120 test đã có kết quả pass/fail; pass rate trên nhóm này là 83,3%. Tuy nhiên, 4 test bị blocked, 44 test chưa chạy và hai failure ảnh hưởng trực tiếp tới tính duy nhất của lượt giữ ghế và xử lý callback. Trong 10 kịch bản rủi ro cao, một kịch bản blocked và hai chưa chạy. Đề nghị chưa mở rộng phát hành; ưu tiên xử lý hai failure, khôi phục môi trường thanh toán và chạy các kịch bản rủi ro cao trước khi đánh giá lại.”

Kết luận nêu rõ **mẫu số, khoảng trống, failure và hành động**. Nó không biến một tỷ lệ pass thành tuyên bố release-ready.

## 13. Điều kiện dừng, mở rộng hoặc thu hẹp hoạt động kiểm thử

### 13.1. Tiếp tục theo kế hoạch

Phù hợp khi:

- Chênh lệch nhỏ và có giải thích.
- Build, môi trường và dữ liệu sẵn sàng.
- Rủi ro ưu tiên cao đang được kiểm tra đúng tiến độ.
- Không có defect mới làm thay đổi quyết định.

### 13.2. Mở rộng kiểm thử

Cần xem xét khi:

- Thay đổi mã/cấu hình có ảnh hưởng rộng hơn dự kiến.
- Failure mới cho thấy một loại rủi ro chưa được đưa vào test basis.
- Phụ thuộc hoặc môi trường thực tế khác đáng kể staging.
- Phản hồi người dùng/UAT làm xuất hiện yêu cầu hoặc tình huống mới.
- Test hiện tại có oracle yếu hoặc không đủ để kết luận.

### 13.3. Thu hẹp phạm vi hoặc hoãn

Có thể cân nhắc khi:

- Không đủ thời gian hoặc môi trường cho toàn bộ phạm vi.
- Có thể cô lập một phần tính năng/nhóm người dùng mà không làm phát sinh rủi ro không kiểm soát.
- Người có thẩm quyền chấp thuận phạm vi, điều kiện, rủi ro và kế hoạch theo dõi.

Thu hẹp phạm vi không có nghĩa xóa bỏ các test chưa chạy khỏi lịch sử. Cần ghi rõ test deferred, lý do và điều kiện quay lại.

### 13.4. Dừng kiểm thử một hoạt động

Có thể dừng tạm một test cycle nếu build không ổn định, môi trường không thể sử dụng, dữ liệu sai hoặc có incident cần ưu tiên. Ghi rõ lý do, phạm vi ảnh hưởng và điều kiện khởi động lại. Không dùng “dừng test” như cách che giấu failure.

## 14. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm điển hình trong theo dõi/điều chỉnh |
|---|---|
| **Tester/QA engineer** | Cập nhật test run, lưu bằng chứng, báo blocker/failure và đề xuất kiểm tra tiếp. |
| **Test lead/QA lead** | Tổng hợp tiến độ, coverage, rủi ro, dự báo, ưu tiên và báo cáo. |
| **Developer** | Điều tra/sửa defect, cung cấp build và log, hỗ trợ phân tích tác động, retest. |
| **DevOps/platform owner** | Đảm bảo môi trường, pipeline, quyền, dữ liệu và quan sát vận hành. |
| **Product owner/business** | Làm rõ yêu cầu, tiêu chí chấp nhận và quyết định ưu tiên nghiệp vụ. |
| **Project/release manager** | Điều phối phụ thuộc, mốc, nguồn lực và truyền thông chênh lệch. |
| **Người có thẩm quyền phát hành** | Xem xét bằng chứng, ngoại lệ và chấp nhận rủi ro tồn dư. |

Một người có thể đảm nhiệm nhiều vai trò ở nhóm nhỏ. Dù phân công thế nào, **người ghi nhận kết quả không tự động là người có quyền chấp nhận rủi ro phát hành**.

## 15. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ báo phần trăm pass | Che khuất test chưa chạy, blocked và lỗi nghiêm trọng. | Báo pass/fail/blocked/not run, mẫu số và risk coverage. |
| Đếm test run thay vì test case | Một test chạy lại nhiều lần làm tiến độ phình to. | Tách test case, test run và trạng thái hiện tại theo build. |
| Coi blocked là pass hoặc bỏ khỏi báo cáo | Tạo cảm giác đã có bằng chứng. | Báo riêng blocker và tác động. |
| Chỉ theo dõi số defect | Không thấy severity, tuổi lỗi, reopened và escape. | Kết hợp xu hướng với tác động và phạm vi. |
| Rerun flaky test tới khi xanh | Che khuất failure và làm giảm niềm tin. | Điều tra nguyên nhân, theo dõi quarantine và owner. |
| Thay baseline để che trễ | Mất khả năng đối chiếu và trách nhiệm. | Lưu baseline cũ, phê duyệt baseline mới và giải thích. |
| Cắt test không dựa trên rủi ro | Bỏ sót kịch bản quan trọng. | Ưu tiên theo hậu quả, phơi nhiễm và giá trị bằng chứng. |
| Dự báo bằng tốc độ trung bình duy nhất | Không phản ánh độ khó, phụ thuộc và retest. | Phân nhóm công việc, nêu giả định và cập nhật theo dữ liệu. |
| Dashboard không có hành động | Nhóm biết có vấn đề nhưng không giải quyết. | Mỗi chênh lệch có owner, thời hạn và điều kiện hoàn tất. |
| Báo cáo mọi chi tiết cho mọi người | Người nhận khó tìm được quyết định cần thiết. | Điều chỉnh mức chi tiết theo vai trò người đọc. |

## 16. Bài tập thực hành

### Tình huống

Nhóm đang kiểm thử ứng dụng đặt lịch khám. Baseline có 80 test case:

- 30 pass.
- 6 fail.
- 4 blocked vì môi trường gửi SMS không sẵn sàng.
- 40 not run.

Trong 8 kịch bản rủi ro cao, 5 đã có kết quả (3 pass, 2 fail), 1 blocked và 2 not run. Một failure có thể tạo hai lịch hẹn cho cùng một bệnh nhân khi gửi lại request sau timeout. Một test khác phát hiện người dùng không hiểu lịch hẹn đang chờ phòng khám xác nhận hay đã được xác nhận.

**Yêu cầu:**

1. Tính execution progress theo định nghĩa pass + fail và pass rate trên test có kết quả.
2. Giải thích vì sao chưa thể kết luận hệ thống sẵn sàng phát hành.
3. Đề xuất ít nhất bốn hành động điều chỉnh theo thứ tự ưu tiên.
4. Nêu chỉ số/bằng chứng cần theo dõi ở vòng kế tiếp.
5. Viết một đoạn status report ngắn cho người quyết định phát hành.

### Gợi ý lời giải

- Execution progress = (30 + 6) / 80 = **45%**.
- Pass rate = 30 / (30 + 6) = **83,3%**.
- Trong nhóm rủi ro cao, 2/5 test đã có kết quả fail; còn 1 blocked và 2 not run. Vì vậy, tỷ lệ pass chung không phản ánh đủ các rủi ro trọng yếu.

Hành động đề xuất:

1. Ưu tiên defect tạo lịch hẹn trùng: điều tra idempotency, retest request retry và regression luồng đặt lịch bình thường.
2. Làm rõ trạng thái “đang chờ” và “đã xác nhận”; cập nhật tiêu chí, kiểm thử UI và thử tác vụ với người dùng.
3. Khôi phục môi trường SMS hoặc dựng dependency giả lập phù hợp; chạy test gửi, retry và trạng thái thông báo.
4. Thực thi hai kịch bản rủi ro cao còn not run; ghi bằng chứng và giới hạn.
5. Cập nhật dự báo sau khi biết thời gian sửa, build mới và regression.

Ví dụ status report:

> “36/80 test đã có kết quả pass/fail, tương ứng 45% execution progress; pass rate trên nhóm đã chạy là 83,3%. Trong 8 kịch bản rủi ro cao, hai test đã fail, một blocked và hai chưa chạy. Có nguy cơ tạo lịch hẹn trùng khi retry và vấn đề validation về trạng thái chờ xác nhận. Đề nghị chưa phát hành rộng; ưu tiên sửa idempotency, làm rõ trạng thái với người dùng, khôi phục kiểm thử SMS và hoàn tất các kịch bản rủi ro cao trước lần đánh giá tiếp theo.”

## 17. Checklist theo dõi và điều chỉnh

### Baseline và kế hoạch

- [ ] Phạm vi, build, yêu cầu và rủi ro đã được xác định?
- [ ] Có baseline, mốc, owner và phụ thuộc rõ?
- [ ] Entry/exit criteria đã được thống nhất?
- [ ] Chỉ số có định nghĩa, mẫu số và nguồn dữ liệu?

### Theo dõi và đối chiếu

- [ ] Pass, fail, blocked, not run và skipped được tách rõ?
- [ ] Test case, test run và trạng thái theo build không bị đếm trùng?
- [ ] Coverage theo requirement/risk có chỉ rõ đã thiết kế, đã chạy hay đã đạt?
- [ ] Defect được phân loại theo severity, priority, tuổi và trạng thái?
- [ ] Môi trường, dữ liệu, dependency và flaky test được theo dõi?
- [ ] Dự báo có giả định và phụ thuộc?

### Điều chỉnh và báo cáo

- [ ] Chênh lệch có nguyên nhân và tác động được phân tích?
- [ ] Ưu tiên tiếp theo dựa trên rủi ro?
- [ ] Thay đổi phạm vi/baseline có được ghi và phê duyệt?
- [ ] Mỗi hành động có owner, thời hạn và điều kiện hoàn tất?
- [ ] Rủi ro tồn dư và test chưa chạy được thông báo rõ?
- [ ] Người có thẩm quyền đã xem xét bằng chứng trước quyết định release?

## 18. Ghi nhớ

**Theo dõi cho biết hoạt động kiểm thử đang diễn ra thế nào; đối chiếu cho biết kết quả có đáp ứng kế hoạch và mục tiêu rủi ro không; điều chỉnh biến thông tin đó thành hành động.** Tiến độ không chỉ là số test đã chạy hoặc tỷ lệ pass. Nó còn phụ thuộc coverage theo rủi ro, chất lượng bằng chứng, defect, môi trường, dữ liệu và khả năng hoàn tất các tiêu chí ra quyết định.

Một báo cáo tốt luôn cho biết **đang ở đâu, vì sao có chênh lệch, điều gì chưa biết, việc gì cần làm tiếp theo và ai chịu trách nhiệm**. Khi các thông tin ấy được cập nhật thường xuyên, nhóm có thể thay đổi kế hoạch có căn cứ và đưa ra quyết định phát hành minh bạch.
