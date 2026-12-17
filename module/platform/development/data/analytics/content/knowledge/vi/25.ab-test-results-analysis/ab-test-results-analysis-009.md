# Đánh giá guardrail, độ lớn tác động và chi phí triển khai

Một A/B test cho luồng đặt thuê mới có kết quả ban đầu rất hấp dẫn: tỷ lệ người có đơn thuê được xác nhận trong bảy ngày tăng từ **10% ở A lên 11,5% ở B**, p-value cho phép so sánh chính nhỏ hơn 0,05. Nhóm sản phẩm muốn triển khai B cho toàn bộ người dùng. Nhưng trong cùng thử nghiệm, tỷ lệ người gặp ít nhất một lỗi thanh toán tăng từ **1,5% lên 2,1%**. Hơn nữa, mỗi người dùng tiếp xúc B phát sinh thêm chi phí dịch vụ, còn phần lợi ích từ số đơn tăng thêm **chưa bù được chi phí vận hành** theo giả định tài chính của bài.

Có nên triển khai ngay? **Không thể quyết định chỉ vì chỉ số chính có ý nghĩa thống kê.** Một quyết định có căn cứ phải trả lời đồng thời:

1. **Tác động chính lớn bao nhiêu?** Khoảng tin cậy cho phép những mức lợi ích thực tế nào? Có đạt mức cải thiện đáng giá không?
2. **Có làm xấu điều kiện bảo vệ (*guardrail*) không?** Dấu hiệu có đủ để kết luận an toàn hoặc rủi ro vượt ngưỡng không?
3. **Giá trị ròng là bao nhiêu?** Đơn tăng thêm tạo đóng góp kinh tế gì; phải trả thêm những chi phí nào; kết quả thay đổi ra sao khi các giả định kinh tế biến động?
4. **Dữ liệu có hợp lệ để ra quyết định không?** Randomization, mẫu số, cửa sổ đo, sai lệch nhóm, dữ liệu đến trễ và các lần nhìn kết quả đã được xử lý thế nào?

Bài **“Đánh giá guardrail, độ lớn tác động và chi phí triển khai”** thuộc chương **Đọc kết quả A/B test** trong học phần **DATA_ANALYTICS**. Học phần này hướng tới chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài tập trung vào **đọc kết quả sau thử nghiệm và đưa ra quyết định có điều kiện**, không thay thế bước thiết kế randomization, tính power hoặc phương pháp phân tích chuyên sâu.

**Phạm vi dữ liệu:** toàn bộ con số, ngưỡng rủi ro, mức chi phí và tình huống kinh doanh trong bài đều là **giả định để học**, không phải KPI, chính sách hay dữ liệu thử nghiệm có thật của Rental App. Các ngưỡng như +0,2 điểm phần trăm phải được **chính người chịu trách nhiệm nghiệp vụ phê duyệt trước khi mở kết quả**, không phải ngưỡng mặc định của ngành.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **primary metric**, **guardrail**, **diagnostic metric** và **business/economic metric**.
2. Đọc kết quả A/B theo **hiệu ứng tuyệt đối, tương đối, khoảng tin cậy và ý nghĩa thực tế**, thay vì chỉ nhìn p-value.
3. Viết một **biên tổn hại chấp nhận được** cho guardrail và phân biệt “không thấy khác biệt” với “đã có bằng chứng không kém hơn ngưỡng”.
4. Đặt **quy tắc quyết định trước thử nghiệm**: metric chính đạt, guardrail đạt, economics hợp lý và không có lỗi chất lượng nghiêm trọng.
5. Tính **chi phí tăng thêm, đóng góp tăng thêm, giá trị ròng, ROI có định nghĩa rõ** và điểm hòa vốn.
6. Diễn giải độ bất định kinh tế từ CI của hiệu ứng, kết hợp phân tích độ nhạy với biên lợi nhuận, chi phí và quy mô rollout.
7. Nhận ra vì sao **mẫu số theo người**, **cửa sổ outcome**, **người dùng lặp** và **mẫu bị lọc sau phân nhóm** có thể làm sai kết luận.
8. Nhận biết rủi ro **nhiều guardrail, nhiều phân khúc, nhiều lần xem dữ liệu** và các yêu cầu về kiểm soát sai lầm thống kê.
9. Tạo **scorecard** và phân tích tái lập bằng pandas/NumPy/SciPy trên dữ liệu tổng hợp giả định.
10. Viết **decision memo** cân bằng lợi ích, tổn hại, chi phí, bất định, giới hạn và bước cần thực hiện trước khi triển khai.

## 2. Bốn lớp quyết định khi đọc kết quả thử nghiệm

| Lớp | Câu hỏi | Nếu bỏ qua |
|---|---|---|
| **Primary effect** | B có cải thiện chỉ số chính không; cải thiện bao nhiêu và chính xác đến đâu? | Có thể triển khai thay đổi không đem lại giá trị rõ |
| **Guardrail** | B có gây tác hại ngoài ngưỡng đã chốt không? | Có thể tăng conversion nhưng làm hỏng thanh toán, hỗ trợ hoặc trải nghiệm |
| **Unit economics** | Lợi ích tăng thêm có bù chi phí tăng thêm theo quy mô dự kiến không? | Có thể thắng thống kê nhưng lỗ tiền |
| **Validity & operational readiness** | Randomization, logging, eligibility, thời gian theo dõi và khả năng rollback có tốt không? | Mọi phép tính đẹp vẫn có thể dựa trên dữ liệu không đáng tin |

Một A/B test không chỉ có lựa chọn nhị phân “thắng/thua”. Trên thực tế có thể đưa ra một trong nhiều hành động:

- **Triển khai có kiểm soát** khi bằng chứng về lợi ích, an toàn và kinh tế đạt quy tắc đã chốt.
- **Không triển khai**, sửa thiết kế rồi thử lại khi rủi ro rõ hoặc kinh tế không đạt.
- **Thu thập thêm dữ liệu theo thiết kế hợp lệ** nếu bất định còn quá lớn hoặc thiếu power cho guardrail.
- **Tạm dừng điều tra chất lượng dữ liệu** nếu phát hiện SRM, lỗi randomization hay tracking.
- **Giới hạn rollout** cho nhóm phù hợp nếu có bằng chứng chắc chắn về hiệu ứng khác biệt và kế hoạch kiểm soát rủi ro; không chọn phân khúc sau khi thấy số đẹp mà coi như đã xác nhận.

### 2.1. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["Đã đủ mẫu, đủ horizon và đạt data QA?"] --> B{"Validity đạt?"}
    B -- "Không" --> X["Dừng kết luận, điều tra dữ liệu"]
    B -- "Có" --> C["Ước lượng effect và CI của metric chính"]
    C --> D{"Đạt tiêu chí lợi ích đã chốt?"}
    D -- "Không/chưa rõ" --> N["Không tự tuyên bố thắng"]
    D -- "Có" --> E["Đọc guardrails và biên rủi ro"]
    E --> F{"Guardrails đạt điều kiện?"}
    F -- "Không/chưa đủ dữ liệu" --> G["Không rollout đại trà; điều tra/sửa/đo thêm"]
    F -- "Có" --> H["Tính net value, bất định và rủi ro"]
    H --> I{"Economics và vận hành đạt?"}
    I -- "Không" --> J["Thiết kế lại chi phí/giải pháp"]
    I -- "Có" --> K["Rollout có giám sát và rollback"]
~~~

**Lưu ý:** “chưa rõ guardrail” không được mặc định thành “an toàn”. Quy tắc cụ thể có thể nghiêm ngặt hơn hoặc khác nhau theo mức độ tác hại; lỗi thanh toán nghiêm trọng có thể yêu cầu dừng ngay mà không chờ đủ power.

## 3. Hợp đồng thử nghiệm giả định: đúng đơn vị và đúng cửa sổ

Giả định một thí nghiệm **ngẫu nhiên 1:1 ở cấp người dùng**, A là luồng đặt thuê hiện tại, B là luồng mới. Mỗi người đủ điều kiện được gán một lần theo `user_id`, giữ nguyên biến thể khi quay lại. Phân tích theo **intention-to-treat (ITT)**: mẫu số là mọi người dùng đã randomize theo điều kiện chốt trước, không chỉ người đã click hoặc hoàn tất thanh toán.

| Thành phần | Đặc tả giả định |
|---|---|
| **Đơn vị randomization** | Một **người dùng duy nhất**, khóa `user_id` |
| **Nhóm** | A = control, B = biến thể |
| **Số được gán** | **10.000 A, 10.000 B** |
| **Thời điểm gốc** | `assigned_at` của từng người |
| **Outcome window** | Từ lúc gán đến hết **7 ngày** theo quy tắc thời gian nhất quán |
| **Primary** | Người có **ít nhất một đơn thuê được xác nhận hợp lệ trong 7 ngày** |
| **Guardrail chính** | Người gặp **ít nhất một lỗi thanh toán trong 7 ngày** |
| **Mẫu số cả hai metric** | **Toàn bộ người đã gán và có nhãn đủ trưởng thành**, theo ITT |
| **Chất lượng dữ liệu** | Giả định nhãn đủ kỳ, không lỗi gán, không mất sự kiện, không có crossover |
| **Phương pháp ví dụ** | Hiệu hai tỷ lệ, CI xấp xỉ chuẩn, kiểm định khác biệt hai phía cho primary |
| **Biên bảo vệ** | B không được làm tỷ lệ người gặp lỗi tăng từ A **từ +0,2 điểm phần trăm trở lên** |
| **Cửa sổ kinh tế** | Giá trị trên **10.000 người tiếp xúc B** và quy mô rollout giả định |
| **Mục tiêu quyết định** | Đưa ra lựa chọn có nên mở B cho tất cả người đủ điều kiện hay không |

**Cảnh báo về guardrail lỗi thanh toán:** metric “có ít nhất một lỗi trên mỗi người được randomize” khác với “số lỗi trên mỗi lần thử thanh toán”. B có thể làm nhiều người bắt đầu thanh toán hơn nên tỷ lệ lỗi **trên mọi người** tăng ngay cả khi tỷ lệ lỗi **trên mỗi attempt** không tăng. Guardrail ITT vẫn phản ánh rủi ro khách hàng trên mỗi người được tiếp xúc; muốn phân tích cơ chế phải xem thêm attempt rate và error-per-attempt, nhưng **không được thay lén mẫu số chính sau khi đã thấy kết quả**.

### 3.1. Điều kiện tiên quyết trước khi tính

- Bảng gán nhóm có `user_id` **duy nhất** và timestamp.
- Cả hai metric dùng cửa sổ bảy ngày và cohort đã đủ **7 ngày + độ trễ ingest**.
- Hành vi điều kiện sau gán (click, attempt, checkout) **không làm loại người** khỏi mẫu số ITT.
- Người có ba đơn vẫn được tính **một chuyển đổi**; người có hai lỗi vẫn được tính **một người gặp lỗi**.
- Định nghĩa trạng thái “đơn xác nhận” và “lỗi thanh toán” được hai đội sản phẩm/kỹ thuật phê duyệt.
- Chốt nguyên tắc xử lý duplicate, bot, account thử nghiệm **trước** gán, không lọc sau theo outcome.
- Lưu dấu thay đổi sản phẩm, dữ liệu và chiến dịch trong kỳ; không có interference đáng kể.

**Giả định cho bài:** tất cả các bước QA trên đã đạt để tập trung học cách đánh giá kết quả. Với dữ liệu thật, nếu một bước hỏng, không nên đi tiếp sang quyết định rollout chỉ vì phép tính trên bảng tổng hợp vẫn chạy.

## 4. Bảng dữ liệu tổng hợp của ví dụ

Bảng chỉ chứa số đếm giả định, **không có người dùng hay giao dịch thật**.

| Chỉ số | A (control) | B (treatment) | Cách hiểu |
|---|---:|---:|---|
| Người đã randomize, nhãn trưởng thành | **10.000** | **10.000** | Mẫu số mỗi metric |
| Người có đơn xác nhận trong 7 ngày | **1.000** | **1.150** | Primary, mỗi người tối đa một lần |
| Người gặp ít nhất một lỗi thanh toán | **150** | **210** | Guardrail, mỗi người tối đa một lần |
| Người không xác nhận đơn trong 7 ngày | **9.000** | **8.850** | Bù của primary |
| Người không gặp lỗi thanh toán | **9.850** | **9.790** | Bù của guardrail |

Không có thông tin hai outcome **cùng xảy ra trên những người nào**. Vì vậy từ bảng này **không thể** suy ra số người vừa xác nhận đơn vừa gặp lỗi, hoặc ước lượng correlation giữa outcome và guardrail. Cũng không được cộng `1.150+210` rồi nói có 1.360 người “được phục vụ”: hai tập người có thể chồng lên nhau.

### 4.1. Hai tỷ lệ chính

\[
\begin{aligned}
\widehat p_{A,\mathrm{confirm}}&=1000/10000=0.10,\\
\widehat p_{B,\mathrm{confirm}}&=1150/10000=0.115,\\[3pt]
\widehat p_{A,\mathrm{error}}&=150/10000=0.015,\\
\widehat p_{B,\mathrm{error}}&=210/10000=0.021.
\end{aligned}
\]

Dấu của hiệu ứng luôn định nghĩa **B−A**, nhưng ý nghĩa tốt/xấu **khác nhau theo metric**:

- Với **confirmation rate**, B−A **dương là lợi ích**.
- Với **payment error rate**, B−A **dương là tổn hại**.

Không dùng một quy tắc “chênh lệch dương thì tốt” cho mọi metric.

## 5. Đọc độ lớn tác động chính: tuyệt đối, tương đối và số đơn tăng thêm

### 5.1. Hiệu ứng tuyệt đối

Với tỷ lệ xác nhận:

\[
\widehat\delta_{\mathrm{confirm}}
=\widehat p_B-\widehat p_A
=0.115-0.100=0.015.
\]

Tức:

\[
\boxed{\widehat\delta_{\mathrm{confirm}}
=+1.5\ \text{điểm phần trăm}}.
\]

Đây là chênh lệch trên **mỗi người được gán**, không phải tăng 1,5% tương đối, không phải tăng 1,5 đơn và không phải tăng 1,5 điểm của mọi phễu.

### 5.2. Hiệu ứng tương đối

\[
\frac{\widehat p_B-\widehat p_A}{\widehat p_A}
=\frac{0.015}{0.10}
=0.15=\boxed{+15\%}.
\]

Tỷ lệ B so với A:

\[
RR=\frac{0.115}{0.10}=1.15.
\]

**Cùng một kết quả** có thể được báo là **+1,5 điểm phần trăm tuyệt đối** hoặc **+15% tương đối**. Khi baseline thấp, cách nói tương đối dễ tạo ấn tượng tăng rất lớn. Luôn báo **cả baseline, chênh lệch tuyệt đối, chênh lệch tương đối và đơn vị**.

### 5.3. Quy đổi sang số người tăng thêm trong 10.000 người

Với 10.000 người sẽ nhận B thay cho A trong cùng bối cảnh:

\[
\mathrm{Incremental\ confirmations}
=10000\times0.015
=\boxed{150\text{ người có đơn xác nhận thêm}}.
\]

Đây là **kỳ vọng tăng thêm dưới giả định có thể chuyển hiệu ứng sang rollout**, không phải đã quan sát chính 150 người nào “được cứu”: ta không biết outcome phản thực tế của từng người.

Nếu một người có nhiều đơn, metric hiện tại chỉ đếm **người có ít nhất một đơn**. Không nhân 150 với số đơn trung bình rồi gọi đó là số đơn tăng thêm nếu chưa có dữ liệu và estimand phù hợp.

## 6. Ý nghĩa thống kê và khoảng tin cậy của primary metric

### 6.1. SE và CI cho hiệu hai tỷ lệ

Trong mô hình hai nhóm người dùng độc lập, một CI Wald xấp xỉ dùng:

\[
SE(\widehat\delta)
=\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+
\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
\]

Thay số:

\[
SE
=\sqrt{
\frac{0.10(0.90)}{10000}
+
\frac{0.115(0.885)}{10000}
}
\approx\boxed{0.0043792}.
\]

CI hai phía 95% xấp xỉ:

\[
\widehat\delta\pm1.96SE
\approx0.015\pm0.008583.
\]

\[
\boxed{
\mathrm{CI}_{95\%}(\delta_{\mathrm{confirm}})
\approx[0.006417,\ 0.023583]
}
\]

Tức **[+0,642; +2,358] điểm phần trăm** (làm tròn).

**Diễn giải đúng:** theo mô hình và quy tắc suy luận đã chọn, khoảng này biểu thị những giá trị chênh lệch **phù hợp với dữ liệu ở mức tin cậy 95%**; nó không có nghĩa xác suất 95% rằng chênh lệch cố định của quần thể nằm trong khoảng sau khi quan sát dữ liệu theo định nghĩa frequentist.

### 6.2. P-value cho kiểm định khác biệt hai phía

Nếu kiểm định giả thuyết `H0:p_A=p_B` bằng z-test hai tỷ lệ **gộp** trong giả thuyết không:

\[
\hat p_{\mathrm{pool}}
=\frac{1000+1150}{10000+10000}
=0.1075.
\]

\[
SE_0
=\sqrt{
\hat p_{\mathrm{pool}}(1-\hat p_{\mathrm{pool}})
\left(\frac1{10000}+\frac1{10000}\right)
}.
\]

\[
z=\frac{0.015}{SE_0}\approx3.4243,
\qquad
p_{\mathrm{two-sided}}\approx\boxed{0.000617}.
\]

Kết quả cung cấp bằng chứng chống `H0` theo thử nghiệm và giả định, **không cho biết B đáng triển khai về nghiệp vụ**.

**Đừng nhầm:** CI trên được tính bằng **SE không gộp** để ước lượng hiệu ứng, còn z-test dùng **SE gộp dưới H0**. Hai phép tính có mục đích khác nhau và đều là xấp xỉ chuẩn, có thể cho chênh lệch nhỏ về ngưỡng trong các tình huống biên. Với tỷ lệ gần 0/1, n thấp hoặc dữ liệu cụm, cần CI/test phù hợp hơn.

### 6.3. “Có ý nghĩa thống kê” khác “đáng giá”

Giả sử trước thử nghiệm, nhóm đã xác định **mức cải thiện tối thiểu đáng đầu tư** là **+2 điểm phần trăm**. CI 95% của lợi ích chính là **[+0,642; +2,358] điểm**:

- Có bằng chứng **chênh lệch lớn hơn 0** theo kiểm định hai phía.
- **Ước lượng điểm +1,5** thấp hơn mục tiêu nghiệp vụ +2.
- CI gồm các giá trị **dưới và trên +2**, nên chưa xác định chắc chắn lợi ích có đạt ngưỡng +2 theo tiêu chí độ tin cậy cao.
- Một p-value rất nhỏ **không nâng +1,5 thành +2**.

**MDE** được dùng cho **thiết kế power**, còn **minimum worthwhile effect** là **ngưỡng quyết định thực tế**; chúng có thể khác nhau. Nếu muốn tuyên bố chắc chắn hiệu ứng **vượt +2 điểm**, cần tiêu chí suy luận một phía/CI phù hợp được chốt trước, không chỉ so ước lượng điểm.

## 7. Guardrail là gì và tại sao phải đo riêng?

**Guardrail metric** là chỉ số đặt giới hạn rủi ro cho một thay đổi, ví dụ:

- Tỷ lệ người gặp lỗi thanh toán, lỗi ứng dụng, crash.
- Tỷ lệ giao dịch bị đảo/hủy, mất dữ liệu hoặc tính sai giá.
- Độ trễ thao tác, P95/P99 checkout latency.
- Số ticket hỗ trợ trên người đủ điều kiện.
- Tỷ lệ hoàn tiền, sự cố liên quan quyền riêng tư hoặc bảo mật.
- Chỉ số tác động bất lợi đối với nhóm khách quan trọng.

Guardrail **không phải chỉ số phụ để xem cho vui**. Nó cần có:

1. **Định nghĩa chuẩn**: numerator, denominator, thời điểm, phân khúc, đơn vị.
2. **Chiều bất lợi**: tăng hay giảm là xấu?
3. **Ngưỡng chấp nhận**: tốt nhất chốt **trước khi chạy**.
4. **Quy tắc phân tích**: point estimate, CI, non-inferiority hoặc giới hạn an toàn nghiêm ngặt?
5. **Phương án hành động**: dừng, rollback, điều tra, giảm traffic hoặc thử lại.
6. **Power/thông tin cần thiết** nếu muốn dùng bằng chứng thống kê để **xác nhận không vượt biên**.

### 7.1. Phân biệt ba nhóm metric

| Vai trò | Ví dụ | Quyết định |
|---|---|---|
| **Primary** | Tỷ lệ người có đơn xác nhận trong 7 ngày | Có tạo lợi ích chính không? |
| **Guardrail** | Tỷ lệ người gặp lỗi thanh toán trong 7 ngày | Có gây hại vượt mức chấp nhận không? |
| **Diagnostic** | Số attempt checkout/người, vị trí lỗi, loại thiết bị | Giải thích cơ chế và tìm chỗ cần sửa |

Một diagnostic có thể hữu ích để hiểu guardrail tăng nhưng **không thay thế guardrail đã chốt**. Ví dụ tỷ lệ lỗi trên mỗi attempt giảm không tự bác bỏ việc **nhiều người gặp ít nhất một lỗi hơn**.

### 7.2. Guardrail “hard stop” và guardrail thống kê

Không phải mọi rủi ro đều nên được xử lý bằng một khoảng tin cậy rồi “đợi đủ mẫu”:

- **Sự cố bảo mật nghiêm trọng, dữ liệu tiền sai, lỗi thanh toán nguy hiểm** có thể yêu cầu ngừng ngay và điều tra theo runbook.
- **Tỷ lệ lỗi không nghiêm trọng** có thể được đánh giá theo biên không kém hơn.
- **Độ trễ P95** cần phương pháp ước lượng phân vị/CI phù hợp, không dùng SE của hai tỷ lệ trực tiếp.
- **Giá trị tiền hoàn do lỗi** có thể rất lệch, hiếm, đòi mô hình/phân tích riêng.

Tổ chức phải phân loại guardrail theo hậu quả thực tế **trước** khi đặt ngưỡng; không dùng cùng biên +0,2 điểm cho mọi loại thiệt hại.

## 8. Đánh giá guardrail lỗi thanh toán với biên rủi ro

### 8.1. Tác động guardrail quan sát

Trong ví dụ:

\[
\widehat p_{A,\mathrm{error}}=150/10000=0.015,
\]

\[
\widehat p_{B,\mathrm{error}}=210/10000=0.021.
\]

Chênh lệch:

\[
\widehat\delta_{\mathrm{error}}
=0.021-0.015
=\boxed{+0.006}
=\boxed{+0.6\text{ điểm phần trăm}}.
\]

Mức tăng tương đối:

\[
0.006/0.015=0.40=\boxed{+40\%}.
\]

Quy ra **10.000 người được tiếp xúc B** so với A:

\[
10000\times0.006=\boxed{60\text{ người gặp lỗi thêm}}.
\]

Ở đây rủi ro không nhỏ chỉ vì tỷ lệ lỗi tuyệt đối vẫn dưới 3%: cần so với **mức tăng tổn hại chấp nhận được** và mức độ nghiêm trọng của lỗi.

### 8.2. CI 95% cho guardrail

Sai số chuẩn không gộp:

\[
SE_{\mathrm{error}}
=\sqrt{
\frac{0.015(0.985)}{10000}
+
\frac{0.021(0.979)}{10000}
}
\approx0.00187973.
\]

CI hai phía 95%:

\[
0.006\pm1.96(0.00187973)
\approx\boxed{[0.002316,\ 0.009684]}.
\]

Theo điểm phần trăm:

\[
\boxed{[+0.232;\ +0.968]\text{ điểm phần trăm}}.
\]

Toàn bộ khoảng này **lớn hơn 0**, và thậm chí cận dưới cũng lớn hơn **+0,2 điểm phần trăm**, biên rủi ro đã giả định. Đây là **dấu hiệu rõ trong ví dụ rằng mức tăng lỗi vượt ngưỡng chấp nhận**, dưới mô hình thống kê đã chọn.

### 8.3. Vì sao “guardrail p>0,05 nên an toàn” là sai?

Giả sử một thử nghiệm khác chỉ có vài trăm người, tỷ lệ lỗi của B cao hơn A **0,3 điểm phần trăm** nhưng p-value lớn. Điều đó chỉ nghĩa **chưa đủ bằng chứng phát hiện khác 0** theo kiểm định ấy. Nó **không chứng minh** rằng mức tăng tổn hại nhỏ hơn biên an toàn **+0,2**.

Muốn **khẳng định B không kém A quá ngưỡng**, có thể thiết kế kiểm định **non-inferiority một phía** cho metric mà **giá trị cao là xấu**.

Với:

\[
\delta_g=p_{B,\mathrm{error}}-p_{A,\mathrm{error}}
\]

và biên tổn hại \(\Delta_g=0.002\) (tức **+0,2 điểm phần trăm**):

\[
H_0:\delta_g\ge\Delta_g
\quad\text{vs}\quad
H_1:\delta_g<\Delta_g.
\]

Để bác bỏ `H0` ở `alpha=0.05` một phía, cần bằng chứng cận trên một phía 95% của \(\delta_g\) **nhỏ hơn** \(\Delta_g\) theo phương pháp đã định.

Cận trên một phía 95% bằng xấp xỉ chuẩn:

\[
U_{95\%,\,1\text{ phía}}
=\widehat\delta_g+z_{0.95}SE
\]

\[
\approx0.006+1.645(0.00187973)
=\boxed{0.009092}
=\boxed{+0.9092\text{ điểm phần trăm}}.
\]

Vì **+0,9092 > +0,2**, guardrail **không đạt tiêu chí non-inferiority**. Với dữ liệu giả định này, còn có bằng chứng về mức tăng lỗi vượt biên theo CI hai phía như đã tính.

**Cần phân biệt hai trạng thái:**

- **Không chứng minh an toàn**: CI chồng biên, chưa thể kết luận liệu có vượt biên.
- **Có bằng chứng tổn hại vượt biên**: CI nằm hoàn toàn phía vượt biên theo mức suy luận được xác định.

Trong ví dụ này, kết quả thuộc **trạng thái thứ hai** theo CI xấp xỉ đã trình bày. Không nên mô tả chung là “guardrail chưa đủ mẫu nên chưa rõ”.

### 8.4. Chỉ đặt biên khi có căn cứ nghiệp vụ

\(\Delta_g=0.002\) là **giả định học tập**, không phải ngưỡng được chứng minh là an toàn. Trong thực tế:

- Ai phê duyệt biên? Nhóm thanh toán, bảo mật, tài chính hay pháp chế?
- Một lỗi thanh toán có thể gây mất tiền, khóa tài khoản hay chỉ yêu cầu thử lại?
- Một người có thể bị lặp lỗi bao nhiêu lần và tổn thất ra sao?
- Có phân khúc nhạy cảm với lỗi hơn, ví dụ phương thức thanh toán hoặc loại thiết bị?
- Ngưỡng nên là chênh lệch **tuyệt đối** (điểm %) hay giới hạn **tương đối**?
- Mức rủi ro cần đánh giá theo ITT, trên một giao dịch hay theo số tiền thất thoát?

Biên càng nhỏ thì **cần nhiều dữ liệu hơn** để chứng minh không kém hơn. Không được nới từ 0,2 lên 1,0 điểm phần trăm **sau khi thấy CI** chỉ để guardrail đạt.

## 9. Xem nhiều guardrail: quyết định giao nhau và multiplicity

Một biến thể có thể cần đồng thời:

| Metric | Chiều xấu | Ngưỡng minh họa | Mức độ |
|---|---|---|---|
| Lỗi thanh toán/người trong 7 ngày | Tăng | Không tăng quá +0,2 điểm % | Guardrail chính |
| Crash/người trong 7 ngày | Tăng | Chốt bằng chính sách kỹ thuật | Có thể hard stop |
| P95 checkout latency | Tăng | Biên giây hoặc % phù hợp | Phân vị, cần CI riêng |
| Khiếu nại nghiêm trọng | Tăng | Có thể yêu cầu không có sự cố đặc biệt | Theo severity |
| Tỷ lệ đơn hủy sau 30 ngày | Tăng | Biên đã chốt | Cần chờ **30 ngày** |

**Đừng tự gộp các metric khác đơn vị** thành một “điểm an toàn” bằng cách lấy trung bình tùy ý. Một lỗi thanh toán nghiêm trọng không thể tự được bù bằng 20 mili giây nhanh hơn.

### 9.1. Nguyên tắc điều kiện đồng thời

Nếu quyết định rollout yêu cầu **primary tốt và tất cả guardrail bắt buộc đều đạt**, đó là điều kiện **giao nhau**. Một guardrail quan trọng không đạt có thể **chặn rollout**, dù các chỉ số khác tăng.

Về thống kê, khi đưa ra **nhiều tuyên bố thành công riêng biệt** hoặc tìm nhiều nhóm/metric để báo, phải có chiến lược kiểm soát sai lầm. Không được nói “đã chứng minh an toàn về 20 metric” chỉ vì 20 kiểm định khác biệt đều có p-value lớn.

### 9.2. Khi nào cần hiệu chỉnh nhiều phép kiểm định?

- Nếu có **nhiều primary endpoints** và chỉ cần **ít nhất một** kết quả tốt để tuyên bố thắng, cần kiểm soát multiplicity phù hợp.
- Nếu yêu cầu **mọi tiêu chí cùng đạt** cho một tuyên bố giao nhau, logic intersection–union có thể hỗ trợ kiểm soát lỗi của tuyên bố chung dưới điều kiện phù hợp; nhưng **các tuyên bố riêng** và việc lựa chọn sau dữ liệu vẫn cần được xử lý.
- Nếu liên tục xem guardrail/primary hằng giờ để dừng vì “p<0,05”, cần chiến lược tuần tự hợp lệ hoặc tách **giám sát an toàn theo runbook** với **kiểm định xác nhận**.
- Đừng áp dụng Bonferroni máy móc cho mọi phép kiểm định mà không phân biệt **quy tắc quyết định** và **family of claims**.

Trong mọi trường hợp, **severity của guardrail** và nghĩa vụ bảo vệ người dùng có thể tạo ngưỡng hành động không dựa vào p-value.

## 10. Từ uplift sang unit economics

**Một điểm phần trăm tăng conversion không trực tiếp bằng một số tiền lợi nhuận.** Cần mô hình hóa cách outcome tạo giá trị và các chi phí chỉ phát sinh nếu triển khai B.

Bộ giả định kinh tế bổ sung:

| Tham số | Giá trị giả định | Định nghĩa |
|---|---:|---|
| Hiệu ứng primary ước lượng | **+1,5 điểm %** | Thêm người có ít nhất một đơn xác nhận trên người randomize |
| Quy mô so sánh | **10.000 người nhận B** | So với 10.000 người tương tự nhận A |
| Đóng góp trên một **người chuyển đổi tăng thêm** | **90.000 VND** | Giả định sau chi phí vận hành thông thường của đơn, **trước chi phí tính năng B và chi phí phát sinh do lỗi** |
| Phí dịch vụ B tăng thêm | **1.800 VND/người nhận B** | Chi phí biến đổi trên mọi người tiếp xúc B, không chỉ người chuyển đổi |
| Chi phí triển khai một lần | **60.000.000 VND** | Giả định phải chi nếu rollout |
| Quy mô rollout dự tính để phân bổ fixed cost | **120.000 người nhận B** | Cần được kiểm tra bằng forecast |
| Chi phí lỗi thanh toán phát sinh | **Chưa lượng hóa** | Vì không có dữ liệu thiệt hại/trung bình mỗi lỗi |

**Lưu ý:** giá trị `90.000 VND` không phải giá trị đơn, GMV hay doanh thu; bài giả định đó là **incremental contribution margin trên mỗi người chuyển đổi thêm** và không đếm trùng chi phí fulfillment thông thường. Nếu người chuyển đổi thêm tạo nhiều đơn, cần định nghĩa rõ giá trị 90.000 VND thuộc về **một người chuyển đổi thêm**, không mặc nhiên một booking cụ thể.

### 10.1. Incremental gross contribution

Với 10.000 người dự kiến nhận B:

\[
N_{\mathrm{incremental\ converted}}
=10000(0.115-0.10)=150.
\]

Giá trị đóng góp tăng thêm:

\[
\mathrm{Benefit}
=150\times90{,}000
=\boxed{13{,}500{,}000\ \mathrm{VND}}.
\]

Đây là **ước lượng theo effect quan sát và giả định giá trị trên người chuyển đổi**. Không phải tiền thu thực tế đã ghi nhận.

### 10.2. Incremental feature cost

Chi phí tăng thêm theo traffic B:

\[
\mathrm{VariableCost}
=10000\times1800
=\boxed{18{,}000{,}000\ \mathrm{VND}}.
\]

Phân bổ chi phí triển khai một lần theo quy mô dự kiến:

\[
\mathrm{AllocatedFixedCost}
=60{,}000{,}000\times\frac{10000}{120000}
=\boxed{5{,}000{,}000\ \mathrm{VND}}.
\]

Tổng chi phí tăng thêm được phân bổ cho 10.000 người:

\[
\mathrm{Cost}
=18{,}000{,}000+5{,}000{,}000
=\boxed{23{,}000{,}000\ \mathrm{VND}}.
\]

**Giải thích:** phân bổ fixed cost là một **giả định phân tích kinh tế khi lập kế hoạch rollout đủ 120.000 người**. Chi phí thực tế 60 triệu không “biến mất” vì phép chia; nếu quy mô thực thấp hơn, fixed cost/người tăng lên. Không dùng phân bổ này để khẳng định dòng tiền tại thời điểm rollout nếu chưa xét ngày chi, thời gian thu, chiết khấu và công suất hệ thống.

### 10.3. Giá trị ròng theo giả định

\[
\mathrm{NetValue}
=\mathrm{Benefit}-\mathrm{Cost}.
\]

\[
=13{,}500{,}000-23{,}000{,}000
=\boxed{-9{,}500{,}000\ \mathrm{VND}}
\]

trên **10.000 người nhận B**.

Đây mới là **net value trước chi phí phát sinh do lỗi thanh toán**. Nếu lỗi tăng làm phát sinh ticket, phí ngân hàng, hoàn tiền hoặc khách bỏ đi, net value **có thể còn xấu hơn**. Vì chưa có dữ liệu tiền tổn thất, **không được tự điền 0 và trình bày như đã xác minh không có chi phí**.

### 10.4. ROI có định nghĩa rõ

Nếu định nghĩa:

\[
\mathrm{ROI}_{\mathrm{incremental}}
=\frac{\mathrm{Benefit}-\mathrm{Cost}}{\mathrm{Cost}},
\]

thì:

\[
\mathrm{ROI}
=\frac{-9.5}{23}\approx
\boxed{-41.3\%}.
\]

ROI này dựa trên **chỉ các khoản incremental đã liệt kê** và trên cách phân bổ fixed cost giả định. Tổ chức có thể dùng NPV, payback, contribution margin, net revenue hoặc các định nghĩa ROI khác; **phải ghi rõ công thức**, không so kết quả khác định nghĩa.

### 10.5. Không so 10.000 B với 20.000 A+B để tính chi phí

Trong A/B test, hiệu ứng \(\delta\) là chênh **mỗi người B so với một người A**. Khi ngoại suy cho **10.000 người sẽ dùng B thay A**, benefit tăng thêm là **150 người chuyển đổi**. Nếu phí B là 1.800 VND trên **người B**, cost là `10.000×1.800`, không phải `20.000×1.800`. Nhưng nếu chi phí tăng thêm phát sinh cho **cả hai nhánh** do hạ tầng thử nghiệm, phải phân bổ đúng theo câu hỏi và giai đoạn.

Luôn ghi **đơn vị của mỗi tham số**: VND/người, VND/đơn, VND/tháng, VND một lần. Không cộng chi phí phát sinh trong ba tháng với lợi ích một tuần mà không đưa về cùng kỳ.

## 11. Điểm hòa vốn và giá trị tối thiểu cần đạt

Giữ cố định quy mô 120.000 người dùng dự kiến, chi phí tăng thêm **mỗi người nhận B**:

\[
c_{\mathrm{variable}}=1800,\qquad
c_{\mathrm{fixed\ allocated}}=500.
\]

Tổng:

\[
c_{\mathrm{incremental}}=2300\ \mathrm{VND/người}.
\]

Với giá trị tăng thêm mỗi người chuyển đổi là `m=90.000 VND`, break-even uplift:

\[
\delta_{\mathrm{break-even}}
=\frac{2300}{90000}
\approx0.02556
=\boxed{+2.56\text{ điểm phần trăm}}.
\]

Tức theo giả định, B cần tăng conversion từ **10% lên khoảng 12,56%** để **chỉ vừa hòa vốn** trên những chi phí đã liệt kê.

Hiệu ứng quan sát chỉ là **+1,5 điểm phần trăm**. Vì thế B **chưa đạt ngưỡng kinh tế theo ước lượng điểm**, dù có ý nghĩa thống kê so với 0.

### 11.1. Break-even theo contribution margin thay vì uplift

Với hiệu ứng dự kiến cố định \(\delta=0.015\), margin cần để hòa vốn:

\[
m_{\mathrm{break-even}}
=\frac{2300}{0.015}
\approx\boxed{153{,}333\ \mathrm{VND/người\ chuyển\ đổi\ thêm}}.
\]

Nếu margin thực sự là 90.000 VND, kinh tế âm. Nếu margin thật cao hơn 153.333 VND và các giả định khác giữ nguyên, economics **có thể** dương; điều này **không tự khiến guardrail lỗi thanh toán đạt yêu cầu**.

### 11.2. Một cải thiện thống kê không đảm bảo giá trị thực

| Thước đo | Ví dụ | Hệ quả |
|---|---|---|
| `p_two_sided≈0.000617` của primary | Có bằng chứng khác 0 | Chưa xác định đáng triển khai |
| `+1,5 điểm %` uplift | Thêm khoảng 150 người/10k B | Cần nhân đúng margin |
| Break-even `+2,56 điểm %` | Cao hơn uplift quan sát | Economics điểm ước lượng âm |
| Payment error `+0,6 điểm %` | Cao hơn biên +0,2 | Guardrail không đạt |
| Chi phí lỗi chưa lượng hóa | Thiệt hại có thể lớn hơn | Economics hiện **lạc quan** |

**Không gọi một thử nghiệm “thắng” chỉ vì primary có p nhỏ; cũng không gọi “đã chứng minh tổng lợi nhuận âm” nếu mô hình chi phí chưa có căn cứ thực tế.** Ta có một **kết quả thống kê minh họa** và một **đánh giá kinh tế có điều kiện trên các giả định minh họa**.

## 12. Đưa bất định thống kê vào phép tính kinh tế

### 12.1. Lan truyền CI của hiệu ứng vào benefit

CI 95% xấp xỉ cho primary:

\[
\delta_{\mathrm{confirm}}
\in[0.006417,\ 0.023583].
\]

Quy về số người chuyển đổi tăng thêm trên 10.000 người:

\[
10000\times\mathrm{CI}
\approx
[64.17,\ 235.83].
\]

Nếu **margin =90.000 VND**, chi phí =23 triệu cho 10.000 người và mọi giả định khác cố định:

\[
\begin{aligned}
\mathrm{NetLow}
&\approx64.17\times90{,}000-23{,}000{,}000\\
&\approx\boxed{-17.22\text{ triệu VND}},\\[3pt]
\mathrm{NetHigh}
&\approx235.83\times90{,}000-23{,}000{,}000\\
&\approx\boxed{-1.78\text{ triệu VND}}.
\end{aligned}
\]

Khoảng chuyển đổi tuyến tính:

\[
\boxed{\mathrm{NetValue}\approx[-17.22;\ -1.78]
\text{ triệu VND / 10.000 người B}}.
\]

**Diễn giải cẩn trọng:** đây là **ảnh của CI cho uplift dưới một hàm kinh tế tuyến tính với các tham số chi phí/margin coi như biết chính xác**. Nó không phải CI bao gồm mọi nguồn bất định về margin, hành vi khi mở rộng, lượng truy cập, chi phí lỗi, tương quan giữa các metric hoặc thay đổi chính sách. Khi giả định bất định, khoảng rủi ro thực có thể rộng hơn rất nhiều.

### 12.2. Không dùng CI primary để nói gì về guardrail

CI của \(\delta_{\mathrm{confirm}}\) chỉ phản ánh độ bất định của **chênh lệch conversion**. Nó không thay thế:

- CI của \(\delta_{\mathrm{error}}\).
- Bất định của số ticket/chi phí lỗi.
- Rủi ro hiếm khi triển khai ở nhiều quy mô.
- Phân bố tác động theo khu vực/thiết bị.
- Khả năng hiệu ứng giảm do novelty hoặc thay đổi môi trường.

Do hai metric có thể xảy ra trên cùng người, một mô hình **net value gồm cả chi phí lỗi** cần xử lý phân phối kết hợp hoặc ít nhất phân tích độ nhạy; không tự coi chúng độc lập chỉ vì bảng tổng hợp có hai hàng.

### 12.3. Sensitivity theo margin và chi phí

Dưới uplift điểm \(\delta=0.015\), cố định 10.000 B users và fixed allocated 5 triệu:

| Giả định | Variable cost trên người B | Margin trên người chuyển đổi thêm | Benefit /10k | Tổng cost /10k | Net /10k |
|---|---:|---:|---:|---:|---:|
| **Base case** | 1.800 VND | 90.000 VND | 13,5 triệu | 23 triệu | **−9,5 triệu** |
| Giảm giá dịch vụ | **500 VND** | 90.000 VND | 13,5 triệu | 10 triệu | **+3,5 triệu** |
| Margin tốt hơn | 1.800 VND | **160.000 VND** | 24 triệu | 23 triệu | **+1 triệu** |
| Margin thấp hơn | 1.800 VND | **60.000 VND** | 9 triệu | 23 triệu | **−14 triệu** |

Các kịch bản là **phép tính giả định**, không được suy từ những quan sát A/B hiện có. Và **guardrail vẫn không đạt** trong mọi hàng vì không có kịch bản nào sửa tỷ lệ lỗi thanh toán. Một economics dương hơn **không “bù” việc vượt ngưỡng an toàn đã cam kết** trừ khi tổ chức có một thiết kế quyết định khác được phê duyệt minh bạch và không xâm phạm các giới hạn bắt buộc.

### 12.4. Giá trị dài hạn cần được tách khỏi kỳ đo bảy ngày

Primary theo dõi **có đơn xác nhận trong 7 ngày**; tác động tới tái thuê, hoàn trả, chargeback, phí hỗ trợ và lifetime value có thể cần lâu hơn. Nếu dự báo CLV từ dữ liệu lịch sử, đó là **mô hình với giả định riêng**, không phải số tiền đã quan sát trực tiếp trong thí nghiệm.

Đừng cộng **CLV giả định 12 tháng** với **chi phí rollout một tuần** rồi gọi là ROI thực nghiệm mà không xét kỳ, chiết khấu, độ bất định và incrementality. Khi chưa đủ dữ liệu, báo **short-term net estimate** và **unmeasured long-term risks/benefits** riêng.

## 13. Python tự chứa: scorecard kết quả thống kê và kinh tế

Phần này chỉ dùng **số đếm tổng hợp giả định**, NumPy, pandas và SciPy; không cần CSV, hệ thống ngoài hay dữ liệu người dùng. Mục đích là có một phép tính **có thể đọc, tái lập và kiểm toán**.

### 13.1. Tạo bảng theo hai nhánh

~~~python
import numpy as np
import pandas as pd
from scipy.stats import norm

summary = pd.DataFrame({
    "arm": ["A", "B"],
    "assigned_users": [10000, 10000],
    "confirmed_users_7d": [1000, 1150],
    "users_with_payment_error_7d": [150, 210],
}).set_index("arm")

assert summary.index.is_unique
assert (summary["assigned_users"] > 0).all()
assert (
    summary["confirmed_users_7d"]
    <= summary["assigned_users"]
).all()
assert (
    summary["users_with_payment_error_7d"]
    <= summary["assigned_users"]
).all()

summary["confirm_rate"] = (
    summary["confirmed_users_7d"]
    / summary["assigned_users"]
)
summary["error_rate"] = (
    summary["users_with_payment_error_7d"]
    / summary["assigned_users"]
)

print(summary)
~~~

### 13.2. Viết hàm hiệu hai tỷ lệ và CI xấp xỉ

~~~python
def diff_prop_wald(
    success_a: int,
    total_a: int,
    success_b: int,
    total_b: int,
    alpha: float = 0.05,
):
    if not (0 <= success_a <= total_a):
        raise ValueError("A count không hợp lệ")
    if not (0 <= success_b <= total_b):
        raise ValueError("B count không hợp lệ")
    if min(total_a, total_b) <= 0:
        raise ValueError("Mẫu số phải dương")

    pa = success_a / total_a
    pb = success_b / total_b
    delta = pb - pa

    se = np.sqrt(
        pa * (1-pa)/total_a
        + pb * (1-pb)/total_b
    )
    z_ci = norm.ppf(1-alpha/2)

    return {
        "p_a": pa,
        "p_b": pb,
        "delta": delta,
        "se": se,
        "ci_low": delta - z_ci*se,
        "ci_high": delta + z_ci*se,
    }

primary = diff_prop_wald(
    1000, 10000, 1150, 10000
)
guardrail = diff_prop_wald(
    150, 10000, 210, 10000
)

print("Primary:", primary)
print("Guardrail:", guardrail)

assert np.isclose(primary["delta"], .015)
assert np.isclose(primary["se"], .0043792123)
assert np.isclose(primary["ci_low"], .00641690)
assert np.isclose(primary["ci_high"], .02358310)

assert np.isclose(guardrail["delta"], .006)
assert np.isclose(guardrail["se"], .0018797340)
assert np.isclose(guardrail["ci_low"], .002315789)
assert np.isclose(guardrail["ci_high"], .009684211)
~~~

**Phạm vi:** CI Wald chỉ là minh họa phù hợp xấp xỉ với số đếm này, nếu mỗi `user_id` là đơn vị độc lập và phép đo hợp lệ. Với tỷ lệ rất nhỏ, cụm, phân tầng đặc biệt hoặc nhiều tham số phụ thuộc, cần phương pháp khác (score-based, randomization-based, cluster-robust hoặc bootstrap theo đơn vị phù hợp). Không bê hàm này sang mọi loại metric.

### 13.3. Z-test hai tỷ lệ cho primary

~~~python
na, nb = 10000, 10000
xa, xb = 1000, 1150

pooled_rate = (xa+xb) / (na+nb)
se_null = np.sqrt(
    pooled_rate*(1-pooled_rate)*(1/na+1/nb)
)

z_null = (xb/nb - xa/na) / se_null
p_two_sided = 2*norm.sf(abs(z_null))

print("Primary z:", z_null)
print("Primary p two-sided:", p_two_sided)

assert np.isclose(z_null, 3.4242693)
assert np.isclose(p_two_sided, .00061655, atol=1e-7)
~~~

**Không đánh giá guardrail chỉ bằng p-value kiểm định khác biệt 0**; trong phần tiếp theo ta dùng **biên tổn hại**.

### 13.4. Kiểm guardrail bằng cận trên một phía

~~~python
harm_margin = .002  # +0.2 điểm phần trăm
alpha_one_sided = .05

guard_upper_95_one_sided = (
    guardrail["delta"]
    + norm.ppf(1-alpha_one_sided)
    * guardrail["se"]
)

# H0: B - A >= harm_margin
# H1: B - A < harm_margin
guardrail_noninferiority_pass = (
    guard_upper_95_one_sided < harm_margin
)

print("Biên harm (điểm %):", harm_margin*100)
print("Cận trên 1 phía 95% (điểm %):",
      guard_upper_95_one_sided*100)
print("Guardrail đạt?", guardrail_noninferiority_pass)

assert np.isclose(
    guard_upper_95_one_sided, .0090918873
)
assert not bool(guardrail_noninferiority_pass)
~~~

Phép kiểm `not bool(guardrail_noninferiority_pass)` chuẩn hóa kết quả về kiểu Boolean Python trước khi assert, tránh phụ thuộc vào việc thư viện trả về `bool` hay `np.bool_`.

### 13.5. Tính kinh tế và hòa vốn

~~~python
treated_users_for_projection = 10_000
margin_per_incremental_convert_vnd = 90_000
extra_variable_cost_per_b_user_vnd = 1_800
fixed_launch_cost_vnd = 60_000_000
planned_total_b_users = 120_000

incremental_converts = (
    treated_users_for_projection * primary["delta"]
)
gross_benefit = (
    incremental_converts
    * margin_per_incremental_convert_vnd
)

variable_cost = (
    treated_users_for_projection
    * extra_variable_cost_per_b_user_vnd
)
allocated_fixed = (
    fixed_launch_cost_vnd
    * treated_users_for_projection
    / planned_total_b_users
)

incremental_cost = variable_cost + allocated_fixed
net_value = gross_benefit - incremental_cost

allocated_fixed_per_user = (
    fixed_launch_cost_vnd / planned_total_b_users
)
break_even_uplift = (
    extra_variable_cost_per_b_user_vnd
    + allocated_fixed_per_user
) / margin_per_incremental_convert_vnd

roi_incremental = net_value / incremental_cost

print("Thêm người chuyển đổi:", incremental_converts)
print("Gross benefit:", gross_benefit)
print("Incremental cost:", incremental_cost)
print("Net:", net_value)
print("Break-even pp:", break_even_uplift*100)
print("ROI incremental:", roi_incremental)

assert np.isclose(incremental_converts, 150)
assert np.isclose(gross_benefit, 13_500_000)
assert np.isclose(incremental_cost, 23_000_000)
assert np.isclose(net_value, -9_500_000)
assert np.isclose(break_even_uplift, .0255555556)
~~~

Nếu doanh nghiệp xác định margin/chi phí khác, thay **tham số đúng nguồn và đúng đơn vị**, không lấy `90.000` như chân lý. Với cost phụ thuộc lượng chuyển đổi hay hoạt động server, dùng đúng hàm chi phí mới thay vì quy về cost/user cố định không còn phù hợp.

### 13.6. Chiếu CI của uplift sang net value

~~~python
net_low = (
    treated_users_for_projection
    * primary["ci_low"]
    * margin_per_incremental_convert_vnd
    - incremental_cost
)
net_high = (
    treated_users_for_projection
    * primary["ci_high"]
    * margin_per_incremental_convert_vnd
    - incremental_cost
)

print("Net range chỉ từ uplift CI:",
      net_low, net_high)

assert np.isclose(net_low, -17_224_788.48, atol=1)
assert np.isclose(net_high, -1_775_211.52, atol=1)
~~~

Đây **không phải phân bố xác suất đầy đủ của lãi/lỗ**. Code coi `margin_per_incremental_convert_vnd` và toàn bộ cost đã biết chắc chắn; nếu chưa có bằng chứng, phải nêu rõ giả định. Cần thêm model hoặc kịch bản cho uncertainty kinh tế, đặc biệt chi phí lỗi tăng.

### 13.7. Tạo scorecard tự chứa

~~~python
scorecard = pd.DataFrame([
    {
        "dimension": "Primary confirmed in 7d",
        "effect_B_minus_A_pp": primary["delta"]*100,
        "ci95_low_pp": primary["ci_low"]*100,
        "ci95_high_pp": primary["ci_high"]*100,
        "decision": "Có bằng chứng tăng vs 0; xét mức đáng giá",
    },
    {
        "dimension": "Payment error in 7d",
        "effect_B_minus_A_pp": guardrail["delta"]*100,
        "ci95_low_pp": guardrail["ci_low"]*100,
        "ci95_high_pp": guardrail["ci_high"]*100,
        "decision": "KHÔNG đạt biên tổn hại +0.2 pp",
    },
])

print(scorecard.to_string(index=False))
print("Net value /10k B:", net_value)
~~~

**Không thay bảng quyết định bằng một weighted average tùy ý** của các điểm số metric. Quy tắc rollout phải phản ánh sự khác nhau giữa lợi ích, rủi ro bắt buộc và chi phí thật.

## 14. Đánh giá mức độ chắc chắn về kinh tế và ngưỡng rollout

Một quyết định tài chính thường có ít nhất ba ngưỡng:

1. **Không lỗ kỳ vọng** theo mô hình incremental value: \(\widehat{\mathrm{NetValue}}>0\).
2. **Đủ lợi ích cho chi phí cơ hội**: net value cao hơn phương án thay thế hoặc ngưỡng lợi nhuận nội bộ.
3. **Độ chắc chắn chấp nhận được**: theo tiêu chí rủi ro đã thống nhất, ví dụ cận dưới của một khoảng phù hợp lớn hơn 0, hoặc xác suất net positive theo một mô hình Bayes có kiểm tra giả định.

Không thể kết luận điều (2) hoặc (3) chỉ nhờ một p-value của conversion khác 0.

### 14.1. Công thức tổng quát

Ký hiệu:

- \(N\): số người thực sự sẽ dùng B thay A trong kỳ dự kiến.
- \(\delta\): chênh lệch xác suất conversion trên người, B−A.
- \(m\): đóng góp tăng thêm trên mỗi người chuyển đổi tăng thêm.
- \(c\): chi phí biến đổi tăng thêm trên mỗi người nhận B.
- \(F\): chi phí một lần không phát sinh nếu giữ A.
- \(L\): thiệt hại tăng thêm liên quan lỗi/hoàn/hỗ trợ, nếu được ước lượng riêng và không nằm trong \(m\).

Khi các thành phần được đo nhất quán:

\[
\mathrm{NetValue}(N)
=N\delta m-Nc-F-L.
\]

Nếu mô hình dùng `m` đã **bao gồm chi phí hỗ trợ tăng thêm**, không trừ tiếp `L` cho cùng khoản chi vì sẽ **đếm hai lần**. Nếu B thay đổi basket size, repeat rate hoặc chi phí fulfillment của **cả người chuyển đổi nền**, công thức đơn giản này cần được mở rộng cho incremental effects trên từng thành phần.

### 14.2. Hiệu ứng A/B có thể không chuyển nguyên sang rollout

Khi mở B ra tất cả người dùng:

- Khác cơ cấu thiết bị/khu vực/nguồn traffic so với thử nghiệm.
- Khách quay lại nhiều lần nên tỷ lệ chuyển đổi bảy ngày khác.
- Năng lực xử lý đơn/số lượng thiết bị không theo kịp.
- Tác động ban đầu có thể là **novelty effect**.
- Giảm thiểu lỗi trong bản B có thể cũng làm **thay đổi uplift**.
- Chi phí vendor có thể có bậc giá, phí tối thiểu hoặc giảm giá theo volume.

Vì vậy kết quả A/B đo **tác động trong quần thể/thời kỳ thử nghiệm** dưới thiết kế hiện có. Kế hoạch tài chính cho rollout dùng thêm **giả định ngoại suy**, phải nêu rõ không được xác nhận từ bảng A/B.

## 15. Guardrail và chi phí có thể phụ thuộc lẫn nhau

Trong ví dụ, lỗi thanh toán tăng **60 người trên mỗi 10.000 người**. Giả sử chi phí xử lý **mỗi người gặp lỗi tăng thêm** là \(k\) VND, thì một phân tích mô tả đơn giản có thể thêm:

\[
\mathrm{ExtraErrorCost}
\approx60k.
\]

Ví dụ **chỉ để tính nhẩm**, nếu \(k=20.000\) VND thì đó là **1,2 triệu VND** trên 10.000 người và net value điểm giảm từ **−9,5 triệu** xuống **−10,7 triệu VND**.

Tuy nhiên, cách nhân này có những điều kiện:

- Lỗi đã được đo **theo người**, nên `k` phải là chi phí kỳ vọng **trên người gặp lỗi thêm**, không phải trên mỗi lần lỗi nếu một người lặp nhiều attempt.
- Cần phân biệt **lỗi mới do B gây ra** và lỗi có sẵn dưới A.
- Một người gặp lỗi có thể vẫn chuyển đổi; có thể có **thiệt hại doanh thu đã được phản ánh trong uplift**, tránh cộng trùng.
- Lỗi thanh toán có thể gây mất niềm tin dài hạn vượt chi phí ticket tức thời.
- Không thể suy quan hệ nhân quả **chi phí lỗi đối với từng người** chỉ từ hai bảng tổng hợp, dù randomization hỗ trợ ước lượng **chênh lệch trung bình theo người**.

Nếu chưa có đơn giá tổn thất được phê duyệt, hãy để `L` **chưa ước lượng** và trình bày kịch bản, thay vì khẳng định 0.

## 16. Kiểm chất lượng và hiệu lực suy luận trước quyết định

### 16.1. Sample ratio mismatch (SRM)

Trong bảng tổng hợp, A và B có 10.000 người mỗi bên, phù hợp **về số lượng** với phân bổ 50/50. Nhưng **không có SRM không chứng minh randomization đúng**.

Cần rà:

- Một người có bị gán hai biến thể không?
- User ID của người chưa click có được log đều không?
- Có thiết bị/kênh chỉ ghi được gán B nhưng mất gán A?
- Có loại người **sau randomization** dựa vào hành vi?
- Các cohort có đủ **7 ngày + ingest lag** đồng đều không?
- Thay đổi phiên bản sản phẩm/khuyến mãi có cùng lúc ở hai nhánh không?

Nếu có SRM bất thường, phải điều tra **trước** khi suy tác động. P-value primary nhỏ không khắc phục được lỗi gán nhóm.

### 16.2. Data completeness và sự kiện đến muộn

Outcome có bảy ngày theo dõi. Người randomize ở cuối enrollment cần đủ bảy ngày trước khi được ghi **Y=0** nếu chưa có sự kiện. Dữ liệu thanh toán/đơn có thể được cập nhật hoặc đảo trạng thái sau đó.

Cần thống nhất:

- **Event time**, **known/ingestion time** và **snapshot time**.
- Thế nào là **đơn xác nhận hợp lệ**, thời điểm nào được xem là xác nhận.
- Một đơn xuất hiện trùng sự kiện có được dedupe không.
- Có sự kiện lỗi/success nào đến trễ hơn thời gian đối soát giả định không.
- Quy tắc xử lý sự kiện hoàn/hủy/đảo trong cùng cửa sổ.

Nếu nhóm B có log lỗi chính xác hơn A, sự tăng error rate có thể là **measurement artifact**; nhưng không vì vậy được bỏ guardrail mà phải **điều tra instrumentation và đối soát raw logs**.

### 16.3. Đơn vị độc lập và variance

Nếu một người có nhiều session, không lấy session làm số quan sát độc lập trong CI. Nếu randomization theo **hub** thay vì user, 20.000 người có thể chỉ thuộc vài chục cụm; SE từ công thức hai tỷ lệ iid trên user có thể **quá nhỏ**. Phải dùng variance phù hợp thiết kế cụm và số cụm.

Nếu randomization phân tầng theo khu vực/thiết bị, phân tích có thể cần điều chỉnh theo cấu trúc gán và các covariate tiền can thiệp đã lên kế hoạch, không thay đổi hậu nghiệm để làm p-value đẹp.

### 16.4. Kiểm tra ITT và hiệu ứng can thiệp thực nhận

Primary được định nghĩa trên **người được gán B**, không chỉ người **thực sự xem hoặc dùng luồng B**. Nếu chỉ phân tích những người click vào B:

- Tỷ lệ sử dụng/click có thể bị chính B thay đổi.
- Lọc sau randomization phá so sánh nhóm.
- Hiệu ứng không còn là **effect of assignment** như kế hoạch.

Nếu cần hiệu ứng trên người thực sự tiếp xúc, phải xác định estimand và phương pháp phù hợp với noncompliance; không chỉ đổi mẫu số rồi gọi là A/B causal effect.

## 17. Phân khúc, dị biệt hiệu ứng và nguy cơ chọn lựa hậu nghiệm

### 17.1. Trung bình toàn test có thể che rủi ro tập trung

Có thể primary tăng **ở app** nhưng giảm trên **web**, hoặc lỗi thanh toán tăng mạnh chỉ ở một phương thức. Khi quyết định, cần xem:

- Device/app version, OS, trình duyệt.
- Kênh/nguồn traffic, khách mới/khách quay lại.
- Phương thức thanh toán, khu vực, loại thiết bị thuê.
- Mức giá đơn, thời điểm trong tuần.
- Nhóm có độ nhạy cao với lỗi hoặc ít khả năng khôi phục.

**Phân khúc phải đủ mẫu và metric nhất quán**. Một cell có 12 người không đủ để kết luận an toàn dù “0 lỗi”.

### 17.2. Tránh “chỉ rollout nơi có p<0,05”

Nếu thử 30 phân khúc rồi chọn 2 phân khúc có p-value tốt nhất, rủi ro lựa chọn sau dữ liệu rất cao. Để đưa ra quyết định **rollout có mục tiêu**:

1. Ưu tiên nhóm được xác định **trước khi chạy** hoặc dựa trên cơ chế sản phẩm có căn cứ.
2. Kiểm tương tác `treatment × subgroup` phù hợp, không chỉ so “nhóm A có p nhỏ, nhóm B có p lớn”.
3. Đánh giá guardrail **ở chính nhóm định rollout**.
4. Xét cỡ mẫu, độ bất định và multiple comparisons.
5. Có thể cần một thử nghiệm **xác nhận trên phân khúc đã chọn**.

Không dùng việc một nhóm không có lỗi quan sát được để suy xác suất lỗi bằng 0; khi số người nhỏ, CI một phía vẫn có thể rộng.

### 17.3. Heterogeneity không được tạo bằng biến hậu can thiệp

Phân khúc “người có checkout attempt” có thể là **hậu quả của treatment**; so tỷ lệ lỗi trên nhóm này có thể hữu ích để chẩn đoán quá trình nhưng không phải hiệu ứng ITT trên một nhóm đã xác định trước. Muốn dùng subgroup để suy nhân quả, ưu tiên các biến đo **trước randomization** hoặc dùng phương pháp cho estimand hậu can thiệp riêng.

## 18. Khi nào cần thử nghiệm bổ sung thay vì rollout?

Có nhiều lý do hợp lệ để **không ra quyết định đại trà**:

### 18.1. Guardrail không đạt

Trong ví dụ, primary có bằng chứng tăng, nhưng tỷ lệ lỗi B−A **+0,6 điểm phần trăm**, vượt mức chấp nhận **+0,2 điểm**. Hành động phù hợp là **không rollout đại trà phiên bản B hiện tại**, điều tra cơ chế lỗi, sửa và kiểm lại bằng thử nghiệm có thiết kế phù hợp.

**Không** suy rằng chỉ sửa lỗi mà **giữ nguyên uplift +1,5 điểm**: sửa luồng có thể thay đổi cả conversion, traffic và chi phí. Phiên bản mới là một can thiệp **khác**, cần xác nhận lại.

### 18.2. Economics không đạt

Giả định base case cho net **−9,5 triệu VND/10k B**. Có thể thương lượng giảm phí, tối ưu chi phí dịch vụ hoặc thay định nghĩa giá trị nếu có căn cứ, nhưng **không thay số giả định sau khi thấy kết quả chỉ để net dương**.

Nếu chi phí được giảm đủ, phải xác minh chất lượng sản phẩm và guardrail. Một kịch bản kinh tế dương **không tự cho phép bỏ qua rủi ro thanh toán**.

### 18.3. Bất định quá lớn

Nếu effect CI bao gồm âm và dương, hoặc guardrail CI vắt qua biên rủi ro, dữ liệu có thể chưa đủ để kết luận. Khi đó:

- Đánh giá power/cỡ mẫu theo biên thực tế, không chỉ primary.
- Xem lại độ đầy đủ của outcome.
- Không dừng/tăng mẫu tùy theo p-value nếu thiết kế là fixed-horizon; nếu làm sequential phải chốt phương pháp kiểm soát trước.
- Nếu cần thêm dữ liệu sau một test đã phân tích, xem xét **một thí nghiệm mới hoặc quy trình cập nhật thiết kế hợp lệ**.

### 18.4. Hiệu ứng không chuyển được tới quy mô lớn

Một lần test với traffic 5% có thể khác rollout 100% vì tải hệ thống, sự khan hiếm thiết bị hoặc đối tác thanh toán. Có thể cần **staged rollout** và theo dõi guardrail theo từng giai đoạn, nhưng staged rollout **không phải phép sửa cho guardrail đã có bằng chứng vượt biên**. Chỉ tiếp tục khi rủi ro đã được điều tra và đáp ứng quy định an toàn.

## 19. Scorecard và decision memo cho stakeholder

### 19.1. Scorecard một trang

| Hạng mục | Kết quả minh họa | Ngưỡng/ý nghĩa | Đánh giá |
|---|---|---|---|
| **Data validity** | Giả định gán user 1:1 và đủ nhãn | Cần kiểm trước quyết định thật | **Đạt theo giả định học tập** |
| **Primary: conversion 7 ngày** | A 10%, B 11,5%; **+1,5 điểm %** | Có bằng chứng khác 0; ngưỡng đáng giá cần so | **Có tăng thống kê** |
| **CI primary 95%** | **[+0,642; +2,358] điểm %** | Còn bất định về độ lớn thật | **Chưa chắc đạt +2 điểm %** |
| **Guardrail: payment error** | A 1,5%, B 2,1%; **+0,6 điểm %** | Biên tổn hại cho phép **+0,2 điểm %** | **Không đạt** |
| **CI guardrail 95%** | **[+0,232; +0,968] điểm %** | Khoảng nằm phía vượt biên +0,2 | **Bằng chứng rủi ro vượt ngưỡng** |
| **Economic net /10k B** | **−9,5 triệu VND** | Trước chi phí lỗi tăng thêm | **Âm theo base case** |
| **Break-even uplift** | **+2,56 điểm %** | Cao hơn uplift quan sát +1,5 | **Chưa đạt theo base case** |
| **Phạm vi khuyến nghị** | Không rollout đại trà phiên bản hiện tại | Điều tra lỗi, giảm cost, thử lại | **Không triển khai ngay** |

Một báo cáo tốt thể hiện **mẫu số, chiều tác động, CI, ngưỡng và đơn vị** trên cùng trang. Không chỉ gắn huy hiệu “WIN” vào primary rồi đẩy phần guardrail xuống phụ lục khó tìm.

### 19.2. Mẫu kết luận gửi nhóm ra quyết định

> **Kết luận trên dữ liệu giả định:** A/B test có 10.000 người mỗi nhóm với outcome đủ bảy ngày. Luồng B tăng tỷ lệ có đơn xác nhận từ 10% lên 11,5%, tương đương **+1,5 điểm phần trăm** (CI 95% **+0,642 đến +2,358 điểm**, p hai phía khoảng **0,000617**). Tuy nhiên, tỷ lệ người gặp lỗi thanh toán tăng **+0,6 điểm** (CI 95% **+0,232 đến +0,968 điểm**), vượt biên guardrail giả định **+0,2 điểm**. Theo giả định margin 90.000 VND/người chuyển đổi tăng thêm, chi phí dịch vụ 1.800 VND/người B và phân bổ chi phí một lần, net value ước tính **−9,5 triệu VND trên 10.000 người B**, chưa tính chi phí lỗi. **Không nên mở B đại trà ở trạng thái hiện tại**; cần đối soát instrumentation, điều tra/sửa lỗi thanh toán, xác minh chi phí–margin và đánh giá lại phiên bản sửa trong thiết kế thích hợp.

Bản kết luận này chỉ minh họa **cách trình bày**; không phải kết quả thử nghiệm của doanh nghiệp. Trong báo cáo thật cần thêm **ngày chạy, cách gán, power, metric contract, sample ratio, phân khúc, biến cố trong kỳ và người phê duyệt**.

## 20. Sai lầm thường gặp khi đọc kết quả A/B test

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| `p_primary < .05` nên rollout ngay | Bỏ qua safety và economics | Scorecard primary + guardrail + cost + validity |
| Báo “tăng 15 điểm %” khi chỉ tăng 15% tương đối | Phóng đại độ lớn | Luôn báo baseline, absolute pp, relative % |
| Chỉ báo lift tương đối mà không có CI | Che mức lợi ích thực có thể nhỏ | Báo effect tuyệt đối, CI và threshold |
| Cho rằng p-value nhỏ chứng minh hiệu quả đáng giá | Nhầm statistical/practical significance | So break-even và minimum worthwhile effect |
| `p_guardrail > .05` nên an toàn | Thiếu power vẫn có thể nguy hiểm | Dùng harm margin/NI CI đã chốt |
| Đổi biên guardrail sau khi thấy dữ liệu | Biến thiết kế thành hợp thức hóa hậu nghiệm | Chốt biên và severity trước thí nghiệm |
| Cộng tỷ lệ lỗi và conversion | Hai tập người có thể chồng lấn | Phân tích từng outcome theo đúng mẫu số |
| Lỗi theo attempt nhưng mẫu số lại là users | Đổi estimand không báo | Ghi rõ event/unit/denominator |
| Chỉ lấy user đã checkout để so ITT | Lọc sau randomization | Giữ user được gán và đủ nhãn |
| Đếm nhiều session là nhiều mẫu | SE quá nhỏ | Deduplicate theo randomization unit |
| CI tỷ lệ Wald dùng cho P95 latency | Phương pháp sai loại metric | CI cho quantile phù hợp |
| Chỉ có 20k user nhưng random theo 5 hub | Tính độc lập sai | Cluster-aware inference |
| Dùng test sau 3 ngày cho outcome 7 ngày | Nhãn chưa trưởng thành | Chờ đủ horizon và lag |
| Thử nhiều lần tới khi p nhỏ | Type I error tăng | Fixed horizon hoặc sequential hợp lệ |
| Giữ mỗi phân khúc có p tốt | Chọn hậu nghiệm | Test tương tác/replication, multiplicity |
| Dùng GMV thay margin | Lợi ích kinh tế bị thổi phồng | Dùng incremental contribution có định nghĩa |
| Quên cost cho mọi người B, chỉ tính người chuyển đổi | Underestimate cost | Cost × đúng đối tượng phát sinh |
| Trừ fixed cost toàn phần cho mỗi nhóm 10k khi đã phân bổ | Đếm trùng chi phí | Chọn phương pháp phân bổ theo decision horizon |
| Cộng lại cost đã tính trong margin | Double counting | Lập cost mapping/lineage |
| Bỏ qua chi phí lỗi chưa đo, gọi là 0 | Economics lạc quan giả | Báo chưa lượng hóa và sensitivity |
| Chuyển uplift thử nghiệm thẳng sang rollout 100% | Không xét scale và shift | Mô hình ngoại suy, staged verification |
| Guardrail fail nhưng “đổi tên thành diagnostic” | Phá kỷ luật quyết định | Giữ rule tiền định, thay đổi cần phê duyệt |
| Dữ liệu logging B tốt hơn nhưng vẫn kết luận causal chắc chắn | Measurement bias | Đối soát tracking trước suy diễn |
| Kết luận “mọi khách tốt hơn” từ effect trung bình | Có thể có hại ở subgroup | Theo dõi effect/guardrail theo nhóm đủ dữ liệu |
| Chi phí tính trong 12 tháng, hiệu ứng chỉ 7 ngày | Lệch horizon | Quy về cùng kỳ và nêu giả định |

## 21. Bài tập thực hành

### Đề bài

Tất cả số liệu dưới đây **giả định** và thuộc đúng tình huống gồm **10.000 A, 10.000 B**, conversion **1.000/1.150**, người gặp lỗi **150/210**, cửa sổ bảy ngày. Các mức chi phí và biên là giả định học tập, không phải chính sách thật.

1. Viết định nghĩa primary metric và guardrail metric sao cho rõ **đơn vị, tử số, mẫu số, horizon và hướng tốt/xấu**.
2. Tính rate conversion của A và B; chênh lệch **điểm phần trăm** và **% tương đối**.
3. Với 10.000 người được chuyển từ A sang B, hiệu ứng +1,5 điểm phần trăm tương ứng thêm bao nhiêu người chuyển đổi theo ước lượng điểm?
4. Từ công thức SE hai tỷ lệ độc lập, tính SE và CI 95% cho chênh lệch conversion.
5. Tính pooled rate, z-statistic và p-value hai phía kiểm định `p_A=p_B` cho conversion.
6. Nếu mức cải thiện tối thiểu đáng đầu tư là **+2 điểm phần trăm**, kết quả primary có chứng minh chắc chắn vượt ngưỡng +2 không?
7. Tính tỷ lệ lỗi thanh toán trên người ở A/B, hiệu tuyệt đối và tăng tương đối.
8. Tính CI 95% của chênh lệch tỷ lệ lỗi. Cận dưới của CI có lớn hơn **+0,2 điểm phần trăm** không?
9. Viết cặp giả thuyết non-inferiority khi lỗi thanh toán tăng là xấu, với biên \(\Delta_g=+0.002\).
10. Tính cận trên một phía 95% cho guardrail và quyết định **đạt/không đạt** biên +0,2 điểm phần trăm.
11. Giải thích vì sao “p-value kiểm định lỗi B−A=0 lớn” trong một test khác **không chứng minh guardrail an toàn**.
12. Với `90.000 VND` margin trên một người chuyển đổi thêm, tính gross incremental contribution trên **10.000 B users**.
13. Với `1.800 VND/người B`, fixed cost `60 triệu VND` phân bổ qua `120.000 B users`, tính variable cost, allocated fixed cost và total incremental cost trên 10.000 B.
14. Tính net value và ROI `(Benefit−Cost)/Cost` trong base case.
15. Tính uplift hòa vốn khi chi phí tăng thêm là `2.300 VND/người B` và margin `90.000 VND/người chuyển đổi thêm`.
16. Tính margin tối thiểu để hòa vốn nếu uplift giữ tại `0,015`.
17. Dùng CI primary để suy khoảng net value khi margin/cost là hằng số biết chắc. Vì sao khoảng này **chưa phải** đánh giá bất định tài chính đầy đủ?
18. Nếu giảm variable cost còn **500 VND/người B**, margin giữ 90.000 VND, allocated fixed 5 triệu trên 10.000 B, net value là bao nhiêu? Có đủ để bỏ qua guardrail không?
19. Nếu mỗi người có ba session, có thể biến **20.000 user** thành **60.000 quan sát độc lập** để tính CI không?
20. Giải thích rủi ro nếu chỉ phân tích những người **bấm checkout** ở hai nhóm, thay vì toàn bộ user được randomize.
21. Trong điều kiện nào cần chỉnh CI/test vì **cluster randomization**, nhiều guardrail hoặc nhiều lần xem kết quả?
22. Viết decision memo 5–7 câu gồm **effect, CI, guardrail, harm margin, net value, giả định, giới hạn và đề xuất**. Không suy số minh họa thành số thật.

### Gợi ý tự đối chiếu và đáp án

1. Primary: tỷ lệ unique assigned users có ≥1 đơn xác nhận hợp lệ trong 7 ngày; dương tốt. Guardrail: tỷ lệ unique assigned users gặp ≥1 lỗi thanh toán trong 7 ngày; dương xấu; cả hai dùng denominator ITT 10.000/nhóm, sau đủ nhãn.
2. `pA=0.10`, `pB=0.115`; **+1,5 điểm phần trăm**, tăng **15% tương đối**.
3. `10.000×0,015=150` người chuyển đổi tăng thêm **theo ước lượng kỳ vọng**, không xác định cá nhân.
4. SE `≈0.0043792`; CI 95% `[0.006417,0.023583]`, tương đương **[+0,642;+2,358] điểm phần trăm**.
5. Pooled `(1000+1150)/20000=.1075`; z `≈3.4243`, p hai phía `≈0.000617`.
6. **Chưa.** Ước lượng điểm +1,5 thấp hơn +2 và CI còn chứa cả hiệu ứng nhỏ/lớn hơn +2; không đủ cơ sở nói chắc vượt ngưỡng.
7. A **1,5%**, B **2,1%**, chênh **+0,6 điểm phần trăm**; tăng `0.6/1.5=40%` tương đối.
8. CI 95% **[+0,232;+0,968] điểm phần trăm**; cận dưới **0,232 >0,2**, cho bằng chứng mức tăng vượt biên theo xấp xỉ.
9. `H0:delta_error>=0.002`, `H1:delta_error<0.002`; cần bác bỏ `H0` để chứng minh không kém hơn biên.
10. Cận trên một phía 95% `≈0.009092` tức **+0,9092 điểm phần trăm**; **không đạt** `<0.002`.
11. Không bác bỏ `delta_error=0` có thể do thiếu power; kết luận an toàn cần kiểm định với **biên tổn hại**, đúng hướng và CI phù hợp.
12. `150×90.000=13.500.000 VND`.
13. Variable `10.000×1.800=18.000.000`; allocated fixed `60.000.000×10.000/120.000=5.000.000`; tổng **23.000.000 VND**.
14. Net `13,5−23=−9,5 triệu VND/10k B`; ROI `−9,5/23≈−41,3%` theo định nghĩa đã chọn.
15. `0.0255556≈+2,56 điểm phần trăm`, tức B cần lên khoảng **12,56%** từ nền A 10%, giữ nguyên các giả định.
16. `2300/0.015≈153.333 VND` trên một người chuyển đổi thêm.
17. Khoảng theo CI uplift, giữ cost/margin cố định: net **[−17,22;−1,78] triệu VND/10k B**. Chưa bao gồm bất định về margin, cost, scale, churn, lỗi, seasonality.
18. Cost `10.000×500+5.000.000=10 triệu`; net `13,5−10=+3,5 triệu VND`. **Không**: lỗi thanh toán vẫn vượt guardrail.
19. Không. Randomization và outcome theo **user**, nhiều session trong cùng người không là các quan sát độc lập cho estimand này.
20. Click/attempt là biến sau randomization, có thể chịu ảnh hưởng B. Lọc theo nó làm đổi quần thể, có thể tạo selection bias và không còn ITT.
21. Khi gán theo hub/cụm, cần variance theo cụm và đủ cụm; khi nhiều tuyên bố/metric hoặc nhiều lần nhìn, cần kế hoạch kiểm soát sai lầm và alpha phù hợp; không dùng công thức iid/one-look máy móc.
22. Ví dụ: “Dữ liệu giả định gồm 10.000 người mỗi nhánh và nhãn bảy ngày đầy đủ. B tăng tỷ lệ xác nhận từ 10% lên 11,5%, uplift +1,5 điểm (CI 95% +0,642 đến +2,358; p≈0,000617). Đồng thời lỗi thanh toán tăng từ 1,5% lên 2,1%, tức +0,6 điểm (CI 95% +0,232 đến +0,968), vượt biên cho phép +0,2. Theo giả định margin và chi phí đã chốt, net estimate −9,5 triệu VND trên 10.000 B users, chưa trừ thiệt hại lỗi. Chưa thể suy số liệu này là hiệu quả tài chính thật hoặc tác động ở mọi mùa/khu vực. Không nên rollout B đại trà; cần xác minh tracking, sửa lỗi, kiểm unit economics và thử lại phiên bản sửa theo kế hoạch.”

## 22. Checklist trước khi công bố kết quả và quyết định rollout

- [ ] Randomization và unit of analysis được xác định; mẫu số theo **unique assigned user** khi gán theo user.
- [ ] Các cohort đã qua đủ **outcome window** và thời gian đối soát log.
- [ ] Định nghĩa primary, guardrail, diagnostic và economic metric được chốt **trước khi mở kết quả**.
- [ ] Eligibility, ITT, cách xử lý missing, duplicate và crossover được ghi rõ.
- [ ] Đã kiểm SRM, tracking quality, thay đổi sản phẩm và sự kiện bất thường trong kỳ.
- [ ] Báo baseline A, rate B, hiệu **B−A**, chênh **điểm phần trăm**, relative lift và CI.
- [ ] Không dùng p-value primary thay cho **độ lớn lợi ích** hoặc ngưỡng đáng đầu tư.
- [ ] Đã phân biệt MDE power với **minimum worthwhile effect** của quyết định.
- [ ] Guardrail có chiều tốt/xấu, đơn vị, mẫu số và **biên tổn hại chấp nhận được**.
- [ ] Không kết luận “an toàn” chỉ vì p-value khác biệt guardrail lớn.
- [ ] Nếu cần non-inferiority, sử dụng **cận trên một phía** và mức alpha đã chốt.
- [ ] Các sự cố hard-stop có runbook riêng, không chờ tất cả p-value đủ nhỏ.
- [ ] Không kết luận toàn bộ trải nghiệm an toàn chỉ từ một metric lỗi bình quân.
- [ ] Đã xác định family of claims, nhiều endpoints/phân khúc và kế hoạch multiplicity.
- [ ] Không dừng theo p-value đang nhìn mỗi ngày nếu thử nghiệm thiết kế fixed-horizon.
- [ ] Số người tăng thêm theo uplift được tính trên **đúng population/denominator**.
- [ ] Chi phí và lợi ích dùng cùng kỳ, đơn vị và đúng **incremental perspective**.
- [ ] Dùng contribution margin chứ không tự thay bằng GMV/doanh thu gộp.
- [ ] Chi phí biến đổi nhân đúng số người phát sinh, không chỉ người chuyển đổi nếu mọi B user đều tốn phí.
- [ ] Fixed cost được phân bổ minh bạch; quy mô rollout và horizon được ghi là giả định.
- [ ] Tránh trừ hai lần cùng một khoản chi phí đã nằm trong margin hoặc cost khác.
- [ ] Có break-even uplift/margin và phân tích kịch bản giảm volume/tăng chi phí.
- [ ] Bất định kinh tế và chi phí guardrail **chưa đo** được ghi rõ, không gán 0 mặc định.
- [ ] Đã xét nhóm khách, phương thức thanh toán, thiết bị và rủi ro tập trung.
- [ ] Không suy rằng uplift thử nghiệm sẽ giữ nguyên khi rollout 100%.
- [ ] Có quyết định **ship/no-ship/retest** theo các điều kiện đã đặt, không đổi rule sau kết quả.
- [ ] Có kế hoạch theo dõi, rollback và đánh giá lại sau khi sửa phiên bản.
- [ ] Kết luận luôn tách **kết quả thống kê, đánh giá thực tế, giả định kinh tế và giới hạn nhận dạng/ngoại suy**.

**Ghi nhớ:** quyết định triển khai sau A/B test **không phải một phép kiểm p-value đơn độc**. Hãy đọc **hiệu ứng chính và CI**, so với **mức lợi ích đáng giá**, rồi kiểm **guardrail với biên tổn hại** và tính **giá trị ròng theo incremental unit economics**. Trong ví dụ tự chứa, B cho primary uplift có ý nghĩa thống kê nhưng **vượt biên lỗi thanh toán** và **net value âm theo giả định**, vì vậy **không nên rollout đại trà phiên bản hiện tại**. Một khuyến nghị kinh doanh có căn cứ phải giữ vững sự phân biệt giữa điều đã đo, điều đang giả định và rủi ro chưa được lượng hóa.
