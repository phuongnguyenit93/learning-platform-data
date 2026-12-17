# Chọn bằng chứng mạnh và thể hiện cách kiểm chứng

## Mục tiêu và bối cảnh học tập

Một báo cáo kinh doanh viết: **“Thiết kế checkout mới tăng conversion 12,7%; hãy triển khai ngay.”** Câu ấy nghe dứt khoát, nhưng người ra quyết định còn phải hỏi: **12,7% là tăng tương đối hay 12,7 điểm phần trăm? Có nhóm so sánh không? Thử nghiệm có được phân nhóm ngẫu nhiên đúng cách không? Mẫu đủ lớn không? Có kết quả nào bất lợi không? Nếu đo lại sau một tuần, câu chuyện còn đúng không?**

Chủ đề **“Chọn bằng chứng mạnh và thể hiện cách kiểm chứng”** nằm trong chương **Kể chuyện bằng dữ liệu**, thuộc phạm vi **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích; dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc, dự báo rồi đưa ra khuyến nghị có căn cứ. Kể chuyện bằng dữ liệu không phải làm cho kết quả “thuyết phục” bằng mọi giá. Mục tiêu là giúp đúng người **hiểu mức độ chắc chắn, giới hạn và bước kiểm chứng** trước khi quyết định.

Sau bài học, người đọc có thể:

1. Phân biệt **dữ kiện, thống kê mô tả, giả thuyết, bằng chứng nhân quả, dự báo và đề xuất hành động**.
2. Xây một **claim–evidence–reasoning–caveat–verification map**: một thông điệp chính có nguồn, phép tính, điều kiện suy luận và phép kiểm độc lập.
3. Đánh giá độ mạnh của bằng chứng theo **mức độ phù hợp câu hỏi, độ tin cậy phép đo, thiết kế so sánh, kích thước hiệu ứng, độ bất định, tính nhất quán và khả năng tái tạo**.
4. Giải thích đúng **chênh điểm phần trăm** với **mức tăng tương đối**, và vì sao một kết quả point estimate dương vẫn chưa đủ chắc để khẳng định hiệu quả.
5. Tự tính từ một thí nghiệm A/B giả định **800 người dùng**: control **110/400 = 27,5%**, treatment **124/400 = 31%**, chênh **+3,5 điểm phần trăm**, tăng tương đối **≈12,73%**.
6. Trình bày **khoảng tin cậy xấp xỉ 95% của chênh tỷ lệ** có cả giá trị âm và dương; không biến “không có ý nghĩa thống kê” thành “không có tác dụng”.
7. Đưa guardrail vào câu chuyện: nhóm control có **23/400** người dùng gửi yêu cầu hỗ trợ, treatment **27/400**; chênh **+1 điểm phần trăm**, không tự tuyên bố an toàn hay rủi ro đã chứng minh.
8. Phân biệt **ngẫu nhiên hóa có kiểm soát**, so sánh trước–sau quan sát, correlation và bằng chứng đã được xác nhận ngoài mẫu.
9. Thiết kế biểu đồ và chú thích **không che mẫu số, ẩn uncertainty, cắt trục gây hiểu sai hoặc chọn lọc nhóm thắng**.
10. Dùng SQL PostgreSQL, Python/pandas và R base để tái tạo bảng chứng cứ, kiểm bất biến, tính các hiệu ứng và tạo **evidence packet** có thể đối soát.
11. Viết executive summary, slide hoặc memo **trung thực về điều biết, điều chưa biết và điều kiện để ra quyết định**.
12. Xây kế hoạch kiểm chứng: metric contract, quality gate, power/precision plan, thiết kế thống kê, kiểm sự khác biệt phân khúc, holdout, guardrails và người phê duyệt.

**Tất cả dữ liệu, thời gian, tên chỉ số, chi phí và các ngưỡng trong bài đều do bài học giả lập để rèn tư duy.** Không có dữ liệu sản xuất hay tuyên bố hiệu năng của một công ty thật. Không có `SPECIAL_NOTE` hoặc `PRACTICE_CONTEXT` bổ sung; mọi quyết định được trình bày chỉ là lựa chọn minh họa, không phải chỉ thị áp dụng một tính năng thật.

## 1. Bằng chứng mạnh là bằng chứng trả lời đúng câu hỏi

### 1.1. Câu chuyện hay nhưng bằng chứng yếu

Một slide nói:

> “Số booking tăng trong tháng ra mắt giao diện mới, vì vậy giao diện mới đã mang lại tăng trưởng.”

Từ ngữ **“vì vậy”** đang nối hai quan sát thành một khẳng định nhân quả. Đó là một bước nhảy logic: có thể đồng thời tăng traffic, campaign, thay đổi hành vi khách, mùa vụ hoặc chất lượng ghi nhận sự kiện. Một biểu đồ tăng sau release **chưa đủ để phân biệt các nguyên nhân này**.

Phiên bản phản ánh đúng bằng chứng:

> “Booking được ghi nhận tăng trong giai đoạn sau release. Đây là một **quan sát về thời gian**, chưa chứng minh do release. Chúng tôi cần nhóm so sánh hợp lệ, kiểm volume/mix, định nghĩa booking và kiểm dữ liệu trước khi ước lượng tác động.”

**Kể chuyện tốt không làm yếu lập luận; nó chỉ không nói mạnh hơn điều bằng chứng cho phép.**

### 1.2. Sáu tầng trong một thông điệp phân tích

| Tầng | Câu hỏi | Ví dụ với checkout |
|---|---|---|
| **Dữ kiện** | Đã ghi nhận gì, ở đơn vị nào? | 124 booking được xác nhận trên 400 người được phân vào B |
| **Thống kê mô tả** | Tỷ lệ và chênh lệch là bao nhiêu? | B 31%, A 27,5%, chênh +3,5 pp |
| **Suy luận** | Nếu lặp lấy mẫu/thiết kế, độ bất định thế nào? | Khoảng xấp xỉ của chênh vẫn bao gồm 0 |
| **Diễn giải nhân quả có điều kiện** | Thiết kế và giả định cho phép gọi đó là effect không? | Phân nhóm ngẫu nhiên hợp lệ, không mất nhãn, đo ITT đúng |
| **Ý nghĩa kinh doanh** | Hiệu ứng có đáng hành động sau chi phí và rủi ro? | Chưa có margin, rollout cost và chi phí ticket support |
| **Quyết định và kiểm chứng** | Ai quyết, khi nào, cần kiểm gì tiếp? | Chưa rollout toàn bộ; kiểm dữ liệu, độ chính xác, guardrails và thử nghiệm bổ sung theo kế hoạch |

Hai tầng cuối không thể suy tự động từ ba tầng đầu. **Một hiệu ứng thống kê có thể nhỏ đến mức không đáng triển khai**; ngược lại một ước lượng có khả năng tác động lớn nhưng quá bất định có thể đáng **thu thêm dữ liệu** chứ chưa đáng rollout.

### 1.3. Khung Claim–Evidence–Reasoning–Caveat–Verification

| Thành phần | Phải ghi gì? | Câu hỏi kiểm |
|---|---|---|
| **Claim** | Một mệnh đề cụ thể có đối tượng, kỳ và metric | Có vượt quá thiết kế bằng chứng không? |
| **Evidence** | Count, rate, plot, mẫu số, nguồn và timestamp | Người khác có tính lại từ dữ liệu được không? |
| **Reasoning** | Vì sao phép đo/so sánh hỗ trợ claim | Có lẫn correlation và causation không? |
| **Caveat** | Giới hạn, uncertainty, selection, độ trễ, confounders | Nếu điều này sai thì kết luận thay đổi thế nào? |
| **Verification** | Kiểm dữ liệu, phân tích thay thế, test/holdout, owner | Có thể chứng minh claim sai trong điều kiện nào? |

Một bản trình bày đạt yêu cầu khi **người phản biện chỉ ra được con số nào cần đối soát và phép thử nào có thể thay đổi kết luận**.

### 1.4. Quy trình tạo và phản biện bằng chứng

```mermaid
flowchart TD
    A["Câu hỏi quyết định"] --> B["Viết claim kiểm chứng được"]
    B --> C["Chốt population, grain, metric, as-of"]
    C --> D["Kiểm chất lượng dữ liệu"]
    D --> E["Chọn thiết kế so sánh hợp lệ"]
    E --> F["Tính counts, effect, uncertainty"]
    F --> G["Kiểm guardrails, segments, robustness"]
    G --> H{"Claim có được hỗ trợ đủ?"}
    H -->|Có, trong giới hạn| I["Kết luận có điều kiện"]
    H -->|Chưa| J["Nêu điều chưa biết + phép kiểm tiếp"]
    I --> K["Quyết định, owner, follow-up"]
    J --> K
```

**Bước `D` phải đến trước khi làm đẹp biểu đồ**. Một câu chuyện với số liệu trùng ID hoặc nhãn chưa trưởng thành không mạnh chỉ vì mẫu rất lớn.

## 2. Đặt đúng câu hỏi và chọn loại bằng chứng

### 2.1. Từ lời đề nghị đến phép kiểm

| Câu nói ban đầu | Vấn đề | Viết lại có thể kiểm |
|---|---|---|
| “Checkout mới tốt hơn” | “Tốt” chưa có metric | Với người dùng đủ điều kiện được phân nhóm ngẫu nhiên, B có tăng tỷ lệ booking xác nhận trong 7 ngày so với A không? |
| “Ứng dụng lỗi nhiều hơn web” | Không có mẫu số | Tỷ lệ phiên ghi payment failure theo kênh trên cùng khoảng thời gian, version và eligibility khác nhau bao nhiêu? |
| “Khách quay lại nhiều hơn sau campaign” | Chưa có counterfactual | Tỷ lệ retained cohort trong nhóm được tiếp cận campaign so với nhóm đối chứng hợp lệ là bao nhiêu? |
| “Nhân viên Support quá tải” | Chưa định nghĩa tải công việc | Open cases, tuổi queue, review minutes và staffing capacity theo ca ra sao? |
| “Cần rollout” | Đã nhảy tới quyết định | Tác động, uncertainty, guardrails, economics và rủi ro rollout đã đáp ứng điều kiện phê duyệt chưa? |

Để xây câu chuyện, cần ghi ngay **population**, **đơn vị quan sát**, **khoảng thời gian**, **công thức metric**, **thiết kế so sánh**, **giới hạn suy luận**, **quyết định và người chịu trách nhiệm**.

### 2.2. Không có thang “bằng chứng mạnh” đúng cho mọi câu hỏi

Với câu hỏi **“trong tuần có bao nhiêu booking được xác nhận?”**, nguồn event chuẩn, phép đếm đúng grain và kiểm reconciliation là bằng chứng trực tiếp; thí nghiệm ngẫu nhiên không cần thiết.

Với câu hỏi **“phiên bản B có làm tăng booking?”**, một A/B test có phân nhóm đúng, không contamination, định nghĩa outcome trước và nhãn trưởng thành thường hỗ trợ nhân quả tốt hơn biểu đồ trước–sau. Nhưng một thí nghiệm bị mất dữ liệu hoặc đo sai metric có thể **yếu hơn** một phân tích quan sát được thiết kế cẩn thận.

Với câu hỏi **“tháng tới cần bao nhiêu nhân sự?”**, ta cần lịch sử workload, seasonal patterns, uncertainty của forecast, ca làm và target service levels; p-value của conversion không trả lời câu này.

**Độ mạnh luôn xét theo claim đang được kiểm**, không theo tên công cụ “AI”, “machine learning”, “causal”, “dashboard” hay “experiment”.

### 2.3. Ba mức độ phát biểu

- **Mô tả:** “Trong mẫu, B có 124/400 booking; A có 110/400.”
- **Ước lượng có độ bất định:** “Chênh quan sát là +3,5 pp; khoảng tin cậy xấp xỉ còn bao gồm cả mức B kém hơn A.”
- **Hành động có điều kiện:** “Chưa đủ bằng chứng hiệu quả để khuyến nghị triển khai toàn bộ; cần đối soát assignment/nhãn, kiểm guardrail và kế hoạch bổ sung dữ liệu theo tác động kinh doanh.”

**Không ghi “B đã tăng booking 12,73%” ở tiêu đề** nếu khán giả dễ hiểu đó là kết quả tăng có ý nghĩa chắc chắn, hoặc coi relative lift là phần trăm điểm tăng.

## 3. Bộ dữ liệu học tập: A/B checkout giả định, phân tầng cân bằng

### 3.1. Bài toán kinh doanh

Một nhóm Product giả định thử **giao diện checkout B** so với **A**. Người dùng đủ điều kiện được **ngẫu nhiên hóa ở cấp user, một user xuất hiện tối đa một lần trong bài tập**, với allocation **100 A và 100 B** ở từng nhóm `channel×customer_type`.

**Các trường được định nghĩa trước khi xem kết quả:**

- **Population:** người dùng đủ điều kiện bước vào thử nghiệm checkout từ **01/09/2026 00:00+07** đến trước **15/09/2026 00:00+07**.
- **Unit of randomization/analysis:** `eligible_user_id` duy nhất; assignment A hoặc B giữ cố định, không cross-over.
- **Strata trước assignment:** `channel ∈ {app,web}` và `customer_type ∈ {new,returning}`, được đo **trước randomization**.
- **Primary outcome:** `confirmed_7d` = user có **ít nhất một booking xác nhận trong vòng 7 ngày sau assignment**; trong toy tối đa một booking/user.
- **Support guardrail:** `support_user_7d` = user có **ít nhất một yêu cầu hỗ trợ trong 7 ngày**, kể cả khi sau đó ticket đã đóng; không đồng nghĩa số tickets.
- **Analysis:** intention-to-treat (ITT), gồm tất cả user đã được phân hợp lệ, **không chỉ người thật sự xem đủ giao diện B**.
- **Time basis:** ngày và thời hạn theo `Asia/Ho_Chi_Minh`, sự kiện đủ tuổi và ingestion hoàn thiện.
- **Snapshot:** giả định chốt **25/09/2026 00:00+07**, sau 7 ngày kể từ lượt assignment cuối và thời gian ingestion dự kiến; dữ liệu học tập được coi là mature.

Không có `PRACTICE_CONTEXT` được Prime cung cấp. Bài dùng đúng **một ca toy được định nghĩa tại đây**; các kịch bản đối chứng khác sẽ được gắn nhãn **độc lập** và không cộng vào số liệu A/B.

### 3.2. Tám hàng dữ liệu aggregate

| Channel | Customer type | Nhánh | Assigned users | Confirmed ≤7d | Users with support ≤7d |
|---|---|---|---:|---:|---:|
| app | new | **A** | **100** | **20** | **8** |
| app | new | **B** | **100** | **27** | **9** |
| app | returning | **A** | **100** | **40** | **6** |
| app | returning | **B** | **100** | **45** | **7** |
| web | new | **A** | **100** | **15** | **5** |
| web | new | **B** | **100** | **16** | **6** |
| web | returning | **A** | **100** | **35** | **4** |
| web | returning | **B** | **100** | **36** | **5** |

Các số là **số người dùng khác nhau**, không phải số lần click hoặc số booking event. Giả định mỗi user chỉ có một enrollment và đã quan sát đủ 7 ngày. Khi một người gửi hai tickets, guardrail vẫn chỉ tính **1 user**.

### 3.3. Các bất biến số học của bộ toy

Mỗi hàng phải thỏa:

\[
0\le \text{confirmed}_i\le\text{assigned}_i,
\quad
0\le \text{support}_i\le\text{assigned}_i.
\]

Tổng control:

\[
n_A=100+100+100+100=\boxed{400},
\]

\[
x_A=20+40+15+35=\boxed{110},
\]

\[
s_A=8+6+5+4=\boxed{23}.
\]

Tổng treatment:

\[
n_B=\boxed{400},\qquad
x_B=27+45+16+36=\boxed{124},
\]

\[
s_B=9+7+6+5=\boxed{27}.
\]

Toàn thí nghiệm:

\[
\boxed{n_A+n_B=800},
\qquad
\boxed{x_A+x_B=234},
\qquad
\boxed{s_A+s_B=50}.
\]

**`234` người có confirmed và `50` người có support request không phải hai tập tách biệt**. Một người có thể vừa booking thành công vừa gửi yêu cầu hỗ trợ; không được cộng `234+50` để suy ra 284 người khác nhau.

### 3.4. Balance của assignment không tự chứng minh mọi thứ đã đúng

Mỗi stratum có **100 A và 100 B**, nên số được phân vào hai nhánh là:

| Stratum | A | B |
|---|---:|---:|
| app/new | 100 | 100 |
| app/returning | 100 | 100 |
| web/new | 100 | 100 |
| web/returning | 100 | 100 |
| **Tổng** | **400** | **400** |

**Không thấy sample-ratio mismatch (SRM) trong các count này**; nhưng đó không chứng minh randomization engine, traffic logging, exposure timing, bot filtering và independence đã đúng. SRM test thật cần assignment expected proportions, unit-level logs và quy tắc loại trừ trước assignment. Bảng aggregate không cho phép kiểm mọi rủi ro ấy.

### 3.5. Một câu chuyện trung thực phải bắt đầu từ định nghĩa outcome

Trong toy, `confirmed_7d` đo **người dùng có ít nhất một booking xác nhận**. Nó không tự đo:

- Số booking từ cùng một người nếu một user có nhiều booking.
- Doanh thu, margin hay chất lượng booking sau hủy.
- Completion của tất cả session visits.
- Tỷ lệ checkout success trên mỗi payment attempt.
- LTV hoặc retention trong các tháng sau.

Nếu slide ghi “doanh thu tăng” từ số confirmed, đó là **sai đối tượng bằng chứng**. Muốn nói revenue phải có giá trị giao dịch, refunds, margin và contract thích hợp.

## 4. Tính effect: từ con số đúng tới phát biểu đúng

### 4.1. Tỷ lệ của hai nhánh

\[
\hat p_A=\frac{110}{400}
=\boxed{0{,}275=27{,}5\%},
\]

\[
\hat p_B=\frac{124}{400}
=\boxed{0{,}31=31\%}.
\]

**Chênh tuyệt đối (risk difference) B−A:**

\[
\widehat\Delta=\hat p_B-\hat p_A
=0{,}31-0{,}275
=\boxed{0{,}035=+3{,}5\text{ pp}}.
\]

**Mức tăng tương đối so với A (relative lift):**

\[
\operatorname{RelativeLift}
=\frac{\hat p_B-\hat p_A}{\hat p_A}
=\frac{0{,}035}{0{,}275}
=\boxed{12{,}73\%\text{ (xấp xỉ)}}.
\]

**`+3,5 pp` không phải `+3,5%`; `+12,73% relative lift` không phải `+12,73 pp`.**

### 4.2. Số confirmed chênh quan sát

Ở hai nhóm có cùng 400 user:

\[
124-110=\boxed{14}\text{ confirmed users}.
\]

Đây là **chênh số quan sát giữa hai nhánh đã randomize trong một lần thử**. Không viết ngay “B gây ra thêm chắc chắn 14 booking” vì mỗi người chỉ được quan sát dưới một nhánh và kết quả ngẫu nhiên còn có độ bất định. **Ước lượng causal ITT chỉ được diễn giải có điều kiện** khi randomization, logging và outcome measurement hợp lệ.

### 4.3. Xấp xỉ standard error của risk difference

Để minh họa thống kê hai tỷ lệ nhị phân độc lập, một standard error **không điều chỉnh stratum**:

\[
\widehat{SE}(\hat p_B-\hat p_A)
=\sqrt{
\frac{\hat p_B(1-\hat p_B)}{n_B}
+\frac{\hat p_A(1-\hat p_A)}{n_A}
}.
\]

Thay số:

\[
=\sqrt{
\frac{0{,}31\times0{,}69}{400}
+\frac{0{,}275\times0{,}725}{400}
}
\approx\boxed{0{,}03214}.
\]

Một khoảng tin cậy **Wald xấp xỉ 95%** dùng hệ số `1,96`:

\[
\widehat\Delta\pm1{,}96\widehat{SE}
\approx0{,}035\pm0{,}0630.
\]

\[
\boxed{
CI_{95\%}\approx[-0{,}028;\ 0{,}098]
=[-2{,}8;\ +9{,}8]\text{ pp}.
}
\]

Đây là **minh họa xấp xỉ, không phải báo cáo kiểm định chính thức của thiết kế phân tầng**. Vì assignment cân bằng trong từng `channel×customer_type`, khi phân tích production nên sử dụng **ước lượng và standard error phù hợp với stratified randomization**, và quy tắc đã chốt trong analysis plan. Các phép kiểm có thể khác chút về khoảng, nhưng lesson chính vẫn là **không thể bỏ uncertainty chỉ vì point estimate dương**.

### 4.4. Khoảng bao gồm 0 nghĩa là gì?

Khoảng minh họa cho thấy dữ liệu này **còn tương thích với một mức tác động âm vừa phải, gần không, hoặc dương đáng kể** dưới mô hình xấp xỉ đã nêu. Điều đó **không đồng nghĩa**:

- Xác suất tác động dương bằng 95%.
- Tác động thật chắc chắn nằm trong khoảng này với xác suất 95% theo diễn giải frequentist của một lần thực hiện.
- Nhóm B chắc chắn không khác A.
- Mô hình B hoàn toàn an toàn hoặc đã chứng minh tốt hơn.

Diễn giải frequentist đúng là: với các giả định và quy trình lấy mẫu tương tự, **quy trình tạo khoảng** có mức bao phủ dài hạn xấp xỉ 95% cho tham số mục tiêu. Kết quả một lần đo nên dùng để đánh giá **mức độ không chắc của quyết định**, không để tạo xác suất hậu nghiệm nếu chưa có mô hình Bayesian.

### 4.5. Một kiểm định hai tỷ lệ minh họa

Theo unpooled normal approximation:

\[
z\approx\frac{0{,}035}{0{,}03214}
\approx1{,}09,
\]

giá trị p hai phía theo phân phối chuẩn xấp xỉ khoảng **0,28**. Đây là **tính gần đúng mang tính giảng dạy**, không thay quy trình suy luận phù hợp thiết kế stratified experiment hay randomization inference.

**Không đủ căn cứ để tuyên bố B chắc chắn cải thiện primary outcome ở ngưỡng kiểm định thông thường 5%.** Nhưng cũng không được nói đã **chứng minh B không có hiệu quả**. Muốn kết luận non-inferiority/equivalence phải định trước biên tương đương và làm phép kiểm riêng, không dựa vào p lớn.

### 4.6. Kiểm support guardrail

Số user có ít nhất một ticket hỗ trợ trong 7 ngày:

\[
\hat q_A=\frac{23}{400}
=\boxed{5{,}75\%},
\]

\[
\hat q_B=\frac{27}{400}
=\boxed{6{,}75\%}.
\]

\[
\hat q_B-\hat q_A
=\boxed{+1\text{ pp}}.
\]

Số người dùng hỗ trợ chênh `27-23=4` trong hai nhóm 400 người. **Quan sát này không đủ để khẳng định B làm tăng gánh nặng hỗ trợ**; tương tự, vì chưa có khoảng guardrail và mức rủi ro chấp nhận được, **không thể nói B đã “pass safety” chỉ do không thấy p-value nhỏ**. Cần guardrail analysis plan, maturity, power/precision và kinh tế vận hành.

### 4.7. Bốn phân tầng: quan sát có nhất quán hướng không?

| Stratum | A confirmed / n | B confirmed / n | Chênh B−A |
|---|---:|---:|---:|
| app/new | 20/100 = **20%** | 27/100 = **27%** | **+7 pp** |
| app/returning | 40/100 = **40%** | 45/100 = **45%** | **+5 pp** |
| web/new | 15/100 = **15%** | 16/100 = **16%** | **+1 pp** |
| web/returning | 35/100 = **35%** | 36/100 = **36%** | **+1 pp** |
| **Toàn bộ** | **110/400 = 27,5%** | **124/400 = 31%** | **+3,5 pp** |

Tất cả **point estimates của bốn strata dương**; điều này có thể làm câu chuyện trông nhất quán hơn, nhưng **mỗi stratum chỉ có 100 user/arm**. Không kiểm định đủ mạnh cho tương tác subgroup và không thể suy “B cải thiện mọi nhóm người dùng” ở population.

Đặc biệt, việc **quan sát app lớn hơn web** chưa đủ để kết luận treatment effect dị biệt theo channel; cần **kiểm interaction** hoặc mô hình phân tầng đã được tiền đăng ký, cộng bất định và điều chỉnh multiple testing khi khám phá nhiều nhóm.

### 4.8. Tổng hợp theo channel và customer type

**Theo channel:**

- App: A `(20+40)/200=60/200=30\%`; B `(27+45)/200=72/200=36\%` → **+6 pp**.
- Web: A `(15+35)/200=50/200=25\%`; B `(16+36)/200=52/200=26\%` → **+1 pp**.

**Theo customer type:**

- New: A `(20+15)/200=35/200=17{,}5\%`; B `(27+16)/200=43/200=21{,}5\%` → **+4 pp**.
- Returning: A `(40+35)/200=75/200=37{,}5\%`; B `(45+36)/200=81/200=40{,}5\%` → **+3 pp**.

Toàn bộ hai nhánh đều có cơ cấu stratum **giống nhau theo thiết kế**. Vì thế rate tổng bằng average các **stratum effects có trọng số** theo 100 user/stratum mỗi nhánh. Nhưng với dữ liệu không cân bằng thật, phải dùng **tổng success/tổng eligible** hoặc estimator điều chỉnh phù hợp, không lấy average mù quáng của bốn percentage đã làm tròn.

## 5. Chọn bằng chứng đủ mạnh: một bộ tiêu chí có thể kiểm tra

### 5.1. Bảy tiêu chí trước khi đặt bằng chứng lên slide chính

| Tiêu chí | Câu hỏi cho người phân tích | Dấu hiệu đáng tin | Rủi ro |
|---|---|---|---|
| **Relevance** | Dữ liệu có đo đúng câu hỏi quyết định? | Confirmed user/assigned user cho ITT | Dùng click hoặc session làm đại diện cho booking |
| **Measurement validity** | Đơn vị và trạng thái có hợp lệ? | Unique eligible users, booking confirmed có log đối soát | Retry nhân đôi event, mất callback |
| **Comparison design** | Điều gì làm A và B so được? | Assignment random có audit, pre-specified strata | Tự chọn nhóm B, drift traffic |
| **Precision** | Effect estimate bất định thế nào? | Rate, counts, CI, power/precision plan | Chỉ hiện +12,73% mà không có CI |
| **Robustness** | Kết quả còn khi thay giả định hợp lý? | Kết quả nhất quán khi audit definitions, version, eligibility | Kết luận đổi chỉ vì xóa một cohort |
| **Reproducibility** | Người khác tái tạo được không? | Query + parameters + snapshot + metric dictionary | Screenshot thiếu nguồn và version |
| **Decision relevance** | Nếu đúng, tác động có đủ lớn và guardrails chấp nhận được? | Cost/value, action owner và threshold được duyệt | Đo được hiệu ứng nhưng không biết nên làm gì |

**Không cần biến bảy tiêu chí thành điểm số 0–100** rồi xếp hạng bằng chứng bằng một công thức giả chính xác. Hãy dùng như **checklist cổng chất lượng**: một lỗi đo outcome nghiêm trọng có thể làm hỏng kết luận dù sáu mục khác rất tốt.

### 5.2. Tách evidence of change khỏi evidence of cause

Trong bộ toy:

- **Evidence of observed difference:** B 31%, A 27,5%.
- **Evidence on uncertainty:** CI xấp xỉ chứa 0.
- **Evidence of design intent:** bảng được xây theo random assignment 100/100 trong bốn strata.
- **Evidence of execution integrity:** **chưa thể kiểm hết** từ tám hàng aggregate; cần assignment logs, enrollment eligibility, event timing và mẫu user-level.
- **Evidence of economic value:** **chưa có**, vì không có margin/chi phí triển khai và guardrail value.

Mệnh đề đúng không phải “thử nghiệm B thắng” mà là **“ước lượng điểm có hướng tích cực, nhưng bằng chứng hiện tại chưa đủ để khẳng định mức cải thiện và duyệt rollout dựa riêng vào metric này.”**

### 5.3. Nguồn bằng chứng nên dùng theo từng claim

| Claim muốn viết | Bằng chứng cần ưu tiên | Điều phải tránh |
|---|---|---|
| “B được assigned tới 400 user” | Assignment table unique user, immutable logs | Đếm page views giao diện B |
| “31% B có confirmed” | Canonical bookings mapped to eligible user, 7d maturity | Tự tính từ click success callback chưa đối soát |
| “B tạo effect dương” | Randomization audit, ITT estimate, CI theo design | Chỉ nhìn điểm B>A |
| “B hiệu quả hơn ở app” | Pre-specified channel interaction, uncertainty | So p-value của app với p-value web |
| “B không làm hại support” | Predefined guardrail margin, power, time-to-ticket | P-value lớn nên tuyên bố an toàn |
| “Rollout B có ROI dương” | Margins, costs, expected effect distribution và rollout risks | Nhân chênh 14 booking với một giá tiền tùy ý |
| “Kết quả sẽ giữ tháng tới” | External validity, seasonality, follow-up replication | Xem kết quả 14 ngày như dự báo chắc chắn |

**Một nguồn đáng tin về đếm không tự là nguồn đáng tin về nguyên nhân**. Data lineage và causal identification trả lời hai lớp câu hỏi khác nhau.

### 5.4. Bằng chứng phản biện có giá trị hơn một biểu đồ cùng chiều

Khi chuẩn bị storytelling, không chỉ tìm slide hỗ trợ claim. Chủ động tìm:

- **Opposing evidence:** Guardrail tăng ticket support ở B.
- **Null/uncertain evidence:** CI main effect cắt 0.
- **Quality countercheck:** Có missing assignment/user IDs không?
- **Alternative explanation:** App/web mix, new/returning, campaign, bug logging.
- **Temporal stability:** Effect có đổi giữa tuần đầu và tuần sau không? (Bộ aggregate hiện tại chưa trả lời.)
- **Sensitivity:** Nếu dùng định nghĩa confirmed trong 1 ngày thay vì 7 ngày, kết luận có đổi không? (Phải xác định **trước** hoặc gắn nhãn exploratory.)

**Một báo cáo mạnh cho người quyết định biết rõ bằng chứng nào có thể làm kết luận không còn đúng**, thay vì che chứng cứ bất lợi ở cuối tài liệu.

### 5.5. Kiểm “chọn điều thuận lợi để kể”

Các mẫu cherry-picking:

1. Chọn app/new **+7 pp** làm headline nhưng bỏ web **+1 pp**.
2. Chỉ báo tỷ lệ booking, ẩn support guardrail **+1 pp**.
3. Chọn khoảng thời gian đẹp nhất sau khi xem kết quả, không nêu thay đổi.
4. Bỏ những users không nhìn thấy B nhưng vẫn được assigned (vi phạm ITT).
5. Thử nhiều metrics và chỉ công bố metric có p-value nhỏ nhất.

Giải pháp:

- Xác định **primary metric, guardrails và analysis windows trước khi xem kết quả**.
- Đặt result tổng thể và CI ở phần chính, subgroup chỉ để chẩn đoán và gắn nhãn nếu exploratory.
- Báo số nhóm và số thử nghiệm đã xem.
- Ghi rõ mọi deviation từ analysis plan.

### 5.6. “Bằng chứng mạnh” còn phải có tính liên quan thực tế

Giả sử một thí nghiệm với cỡ mẫu cực lớn cho ra **+0,05 pp** chính xác đến ±0,01 pp. Đây có thể là bằng chứng thống kê khá chính xác về **mức hiệu ứng nhỏ**, nhưng vẫn phải hỏi **triển khai có đáng công, có rủi ro, chi phí và tác động công bằng không?**

Ngược lại, với toy **+3,5 pp** nhưng uncertainty rộng, có thể có business upside đáng điều tra, chứ chưa phải chiến thắng chắc chắn. **Effect size, precision, cost và decision threshold là bốn phần khác nhau của câu chuyện.**

## 6. Thiết kế kế hoạch kiểm chứng trước khi hoàn thiện câu chuyện

### 6.1. Kế hoạch kiểm chứng theo thứ tự

1. **Khóa câu hỏi và metric contract:** `confirmed_7d` là user-level binary, một assignment/user.
2. **Kiểm assignment integrity:** unique IDs, allocation target, SRM by strata, no cross-over.
3. **Kiểm eligibility và exposure timing:** tất cả người thuộc ITT, không điều kiện hóa hậu treatment.
4. **Kiểm outcome source:** booking status canonical, attribution user, no duplicate/callback gaps.
5. **Kiểm maturity:** cả nhãn booking và support được quan sát trọn 7 ngày.
6. **Ước lượng effect và CI theo stratified design:** chốt estimator và randomization inference/variance.
7. **Kiểm guardrails:** support users, severity/outcomes khác nếu được định nghĩa trước.
8. **Phân tích robustness:** channel/type, temporal slices, missingness, logging anomalies.
9. **Kiểm multiple testing và monitoring:** tránh xem nhiều lần rồi dừng vì p nhỏ mà không điều chỉnh.
10. **Gắn decision rule + economics:** điều kiện rollout/tiếp tục/thu thêm dữ liệu và chủ sở hữu.
11. **Độc lập rà soát:** analyst hoặc data steward khác tái lập query/kết quả.
12. **Đóng gói evidence packet:** nguồn, snapshot, code, limitations, quyết định và follow-up.

**Không bắt đầu bước 10 chỉ vì thấy chênh +12,73% tương đối.** Một phép chia đúng không thay được audit thiết kế và dữ liệu.

### 6.2. Kiểm SRM nhưng không coi SRM pass là kiểm chứng hoàn chỉnh

Với allocation dự kiến 50/50 trong từng stratum:

| Stratum | Observed A | Observed B | Expected A | Expected B |
|---|---:|---:|---:|---:|
| app/new | 100 | 100 | 100 | 100 |
| app/returning | 100 | 100 | 100 | 100 |
| web/new | 100 | 100 | 100 | 100 |
| web/returning | 100 | 100 | 100 | 100 |

Mỗi stratum cân bằng hoàn hảo về count. Tuy nhiên, với **block randomization chủ động**, cân bằng là đặc tính thiết kế, không phải bằng chứng exposure và logging không lỗi. Phải kiểm:

- Có user được assigned hai lần hoặc cùng lúc vào A/B không?
- Có lọc loại user **sau khi nhìn thấy treatment** không?
- Có user B được giao diện A do cache/bug không?
- Có nhóm device/version bị ghi thiếu conversion không?
- Có traffic bot, multiple identities hoặc spillover giữa user không?

Nếu phát hiện lỗi, **không chỉnh mẫu sau khi nhìn kết quả để giữ headline**; lập kế hoạch analysis và báo limitation/những phân tích sensitivity được phê duyệt.

### 6.3. Maturity đúng cho từng nhãn

Một user được assigned ngày 14/09 lúc 23:50+07 có thời gian để đạt outcome đến **21/09 lúc 23:50+07**. Snapshot ngày **25/09 00:00+07** trong toy là sau hạn này, **nếu pipeline ingestion đã đầy đủ**.

Với production:

- Ghi `assigned_at`, `booking_confirmed_at`, `support_created_at`, `ingested_at`.
- Xác định rõ **7 ngày = 168 giờ** hay **ngày lịch**, timezone và late-arrival policy.
- Không gọi user chưa đủ 7 ngày là negative.
- Dữ liệu thiếu không được tự biến thành 0 chỉ vì SQL `COALESCE`.
- Dùng cùng as-of và maturity rule cho A/B.

Một story chỉ có “7-day success rate” mà không biết **ngày chốt nhãn** có thể đang so hai mức độ đầy đủ khác nhau.

### 6.4. Guardrail không phải phần trang trí

Giả sử chủ sở hữu quy định:

> “Chỉ cân nhắc rollout khi primary effect có độ chính xác đủ để loại rủi ro suy giảm quan trọng, support harm không vượt biên an toàn được xác định trước, và economics có lợi.”

Nếu một guardrail có point estimate tăng **+1 pp**, ta cần:

- Ngưỡng **mức tăng support chấp nhận được**.
- Độ bất định và mức power để phát hiện harm.
- Chi phí thật của từng support user/ticket, severity.
- Thời gian dài hơn nếu support response trễ.
- Các **critical safety outcomes** không được gộp vào support ticket count.

**Không thể tuyên bố “B an toàn” chỉ vì thấy chênh support nhỏ**; và cũng không thể kết luận gây hại từ một tỷ lệ tăng chưa được kiểm xác nhận.

### 6.5. Kiểm độ nhạy của việc chọn population

Trong toy, mọi user đều đủ điều kiện trước assignment. Trong production, câu hỏi:

- Có loại user không đủ điều kiện **trước randomization** không?
- Có chỉ giữ những người đã hoàn tất tải trang B không?
- Có drop các user hủy sớm hoặc lỗi event callback không?
- Có lọc theo “đã hoàn thành checkout” rồi tính confirmation rate không?
- Có user ở cả channel app/web và tính hai lần không?

Chỉ **phân tích người thật sự nhìn thấy B** sau assignment có thể gây **selection/post-treatment bias**, đặc biệt nếu khả năng hiển thị B liên quan lỗi client hoặc tình trạng mạng. ITT là điểm xuất phát để bảo vệ randomization; những phân tích khác cần phương pháp và giả định riêng.

### 6.6. Không xác định chiến thắng bằng p-value duy nhất

Một số tình huống:

| Tình huống | Đọc bằng chứng | Hành động phù hợp |
|---|---|---|
| Effect point dương, CI rộng cắt 0 | Kết quả chưa đủ chính xác | Thu thêm dữ liệu nếu đáng giá và còn bảo đảm tính toàn vẹn |
| Effect CI toàn dương nhưng rất nhỏ | Có thể có hiệu ứng nhỏ, cần economics | So lợi ích với rollout cost/guardrails |
| Effect chính dương nhưng critical guardrail xấu | Trade-off chưa được chấp nhận | Tạm không rollout, điều tra mức độ rủi ro |
| Dữ liệu có duplicate logging | Số không đáng tin | Sửa data, rerun với audit trace |
| Stratum app dương, web gần 0 | Có giả thuyết heterogeneity | Test interaction; không chọn chỉ “nhóm thắng” |
| Kết quả không giống ở tuần/đợt khác | Stability/external validity chưa rõ | Kiểm population, seasonality và replication |

**Một quyết định tốt không nhất thiết là “rollout”**. Nó có thể là tạm dừng, chạy lại một phép đo hoặc chọn một thử nghiệm giảm thiểu rủi ro có ngưỡng dừng định trước.

### 6.7. Kế hoạch chính thức khác phân tích khám phá

**Pre-specified** trước khi thấy dữ liệu:

- Primary outcome `confirmed_7d`.
- ITT unit = eligible user.
- Stratification = channel × customer type.
- Analysis window = 7 ngày, kỳ enrollment đã khóa.
- Mức ý nghĩa/CI, estimator, multiple-testing policy, power target.
- Guardrail support and critical incident policy.
- Quy tắc missingness, SRM, stopping và rollout owner.

**Exploratory** sau khi nhìn kết quả:

- Hiệu ứng khác giữa app và web?
- Hiệu ứng tăng ở returning users?
- Những lỗi support phổ biến hơn ở B?

Exploratory findings **có thể quan trọng** nhưng cần **gắn nhãn và xác nhận độc lập** trước khi biến thành claim quyết định.

## 7. Chọn biểu đồ để lộ bằng chứng, không che nó

### 7.1. Hai tỷ lệ A/B: khi nào dùng bar, dot hay interval?

Nếu mục đích chỉ **so hai tỷ lệ** `27,5\%` và `31\%`:

- **Bar chart bắt đầu tại 0** có thể minh bạch về quy mô tỷ lệ, kèm mẫu số.
- **Dot plot** thường gọn cho hai tỷ lệ với trục rõ.
- **Effect plot** `B−A` kèm khoảng tin cậy và đường 0 nói trực tiếp về **sự không chắc của chênh lệch**, phù hợp khi quyết định là có rollout hay không.

Không chỉ đăng một bar chart màu xanh cao hơn màu xám và viết “B thắng 12,7%” mà không có CI hoặc phân biệt relative lift.

### 7.2. Biểu đồ trung tâm của ca A/B nên là chênh lệch và uncertainty

Một wireframe:

```text
BOOKING CONFIRMATION WITHIN 7 DAYS — SYNTHETIC A/B

A (control)      110 / 400  = 27.5%
B (treatment)    124 / 400  = 31.0%

Observed difference:  B − A = +3.5 percentage points
Relative difference:            +12.73% vs control

Approximate 95% CI for difference:
   -2.8 pp -------- 0 -------- +9.8 pp
               [---------*---------]
                         +3.5 pp

Interpretation: interval includes zero; effect uncertain.
This is an illustrative unadjusted Wald CI.
Use stratified analysis for formal inference.

Guardrail: support users
A 23/400 = 5.75%; B 27/400 = 6.75% (+1.0 pp)
No claim of proven safety or harm.
```

**Không cần chèn ảnh vào mỗi slide** nếu một bảng có chú thích và interval đọc dễ hơn. Khi vẽ thật, đặt điểm đúng vị trí trục số, tránh coi các dấu trong wireframe ký tự là đồ thị chuẩn tỷ lệ.

### 7.3. Nguyên tắc trục đồ thị

- **Bar length** thường nên có baseline 0, vì chiều dài thanh mã hóa magnitude.
- Với **time-series line**, có thể dùng trục không bắt đầu 0 nếu mục tiêu là nhận ra thay đổi nhỏ, nhưng phải gắn thang rõ và không cố tạo drama.
- Trục % phải ghi **%** hoặc **pp**, không trộn 0,31 với 31 trên cùng trục.
- Trục effect B−A cần **vạch 0**, vì đó là ranh giới “không khác biệt”.
- Đừng chọn phạm vi [-1%,+4%] rồi giấu CI +9,8%; toàn bộ uncertainty phải được hiển thị.
- Không dùng dual-axis khiến hai chuỗi khác đơn vị trông tương quan do cách chọn thang.

Một biểu đồ trung thực phải cho người xem **đọc được từ dữ liệu đúng điều slide đang kết luận**.

### 7.4. Annotation cần trả lời “vì sao nên quan tâm”

Chú thích tốt:

> “Treatment cao hơn control **3,5 pp quan sát**, nhưng khoảng 95% xấp xỉ vẫn bao gồm 0; chưa đủ bằng chứng thống kê rõ để tuyên bố cải thiện.”

Chú thích thiếu:

> “Conversion +12,73% 🚀”

Chú thích không nên biến **relative lift** thành một định nghĩa chính của effect mà không hiện tỷ lệ gốc và mẫu số.

### 7.5. Một biểu đồ subgroup cần có cỡ mẫu và giới hạn

Nếu vẽ app new/returning và web new/returning:

| Nhóm | A | B | B−A |
|---|---:|---:|---:|
| app/new | 20/100 | 27/100 | +7 pp |
| app/returning | 40/100 | 45/100 | +5 pp |
| web/new | 15/100 | 16/100 | +1 pp |
| web/returning | 35/100 | 36/100 | +1 pp |

Hãy ghi **n=100/arm/stratum**. Nếu dữ liệu này chỉ được đào sau khi thấy kết quả, ghi **exploratory**. Không đặt nhãn “app chiến thắng, web thất bại”: sự khác nhau giữa hai estimates chưa được kiểm với uncertainty phù hợp.

### 7.6. Tránh biểu đồ gây đảo nghĩa

Ví dụ biểu đồ sai:

- Chỉ vẽ control ở 27,5% và treatment 31% với trục Y 27–31,5% như cột lớn gấp nhiều lần, nhưng không có baseline.
- Chỉ vẽ phiên “clicked purchase”, không cho biết user assignment.
- Bỏ guardrail support để người xem nghĩ tất cả metrics cùng cải thiện.
- Vẽ tỷ lệ nhóm `app/new +7 pp` như kết quả toàn bộ.
- Cắt CI trước 0 nhưng vẫn đặt nhãn “significant”.

**Sửa:** biểu đồ effect có CI và reference 0; bảng numerator/denominator; biểu đồ phụ về guardrails; ghi trạng thái evidence và mẫu số cho phân nhóm.

### 7.7. Chú thích trung thực cho slide executive

Một khung có thể dùng:

```text
Observation: B 31.0% vs A 27.5% confirmed users
Effect estimate: +3.5 pp (+12.73% relative)
Uncertainty: approximate 95% CI -2.8 to +9.8 pp
Quality: aggregate design balanced; unit-level audit pending
Guardrail: 6.75% vs 5.75% support users (+1.0 pp)
What this supports: further validation / decision discussion
What it does not support: guaranteed improvement or ROI
Next verification: stratified analysis, data audit,
                   predefined economics & safety gates
```

Đó là một narrative đủ ngắn để đọc được nhưng vẫn cho người quyết định **thấy rủi ro của kết luận**.

## 8. Phản ví dụ: tổng tăng không chứng minh nguyên nhân

### 8.1. Một ca *khác* minh họa mix shift (không gộp vào A/B)

Giả sử hai tháng có app/web conversion **không đổi trong từng kênh**:

| Kỳ | Kênh | Eligible sessions | Confirmed | Conversion |
|---|---|---:|---:|---:|
| Trước | app | 100 | 60 | 60% |
| Trước | web | 900 | 90 | 10% |
| Sau | app | 900 | 540 | 60% |
| Sau | web | 100 | 10 | 10% |

Tổng trước:

\[
\frac{60+90}{100+900}
=\boxed{150/1000=15\%}.
\]

Tổng sau:

\[
\frac{540+10}{900+100}
=\boxed{550/1000=55\%}.
\]

**Tổng tăng 40 pp** dù app vẫn **60%**, web vẫn **10%**. Tỷ lệ app trong tổng sessions đổi từ **10% lên 90%**. Đây là **composition/mix shift**, không phải bằng chứng tác động của tính năng mới trong từng kênh.

### 8.2. Bài học từ phản ví dụ

Nếu chỉ hiển thị hai cột **15% → 55%**, người đọc có thể nghĩ sản phẩm cải thiện rất lớn. Một **breakdown theo channel** lại cho thấy không có thay đổi nào ở tỷ lệ nội bộ nhóm. Khi chuẩn bị slide:

1. Kiểm volume/mix theo nhóm quan trọng.
2. Không dùng trung bình không trọng số của các rates khác denominator.
3. Nếu muốn tác động causal, cần nhóm/thiết kế so sánh phù hợp.
4. Ghi rõ dữ liệu quan sát hay random assignment.

**Đây là ca mô tả độc lập với A/B 800 users**. Không lấy 1.000 sessions trong ví dụ mix shift cộng vào sample của thử nghiệm, và không coi 55% là kết quả treatment.

## 9. Biến phân tích thành câu chuyện có luận điểm và đường kiểm chứng

### 9.1. Cấu trúc câu chuyện: quyết định → phát hiện → bằng chứng → giới hạn → hành động

Một cấu trúc có thể dùng cho deck ngắn:

1. **Decision needed:** Cần quyết gì và trước khi nào?
2. **Answer-first summary:** Kết quả quan sát và mức độ chắc chắn.
3. **Primary evidence:** Tỷ lệ/counts, chênh, CI và thiết kế.
4. **Cross-checks/contradictions:** Guardrails, strata, dữ liệu chất lượng.
5. **Limitations:** Điều chưa thể kết luận và dữ liệu còn thiếu.
6. **Recommendation:** Hành động hợp lệ có điều kiện, owner và kỳ kiểm lại.

**Đừng xây tình tiết kịch tính rồi để người nghe phát hiện uncertainty ở slide phụ.** Với quyết định có rủi ro, uncertainty nên xuất hiện gần headline.

### 9.2. Viết headline đúng mức bằng chứng

| Loại | Headline | Nhận xét |
|---|---|---|
| **Sai, khẳng định quá mức** | “Checkout B tăng chắc chắn 12,73% conversion” | Relative lift là ước lượng mẫu; CI vẫn có 0 |
| **Sai, lẫn đơn vị** | “B tăng 12,73 điểm phần trăm” | Chênh thật là **3,5 pp**, không phải 12,73 pp |
| **Sai, chuyển sang tài chính** | “B giúp doanh thu tăng 12,73%” | Không có revenue/margin |
| **Chỉ mô tả, còn thiếu** | “B 31%, A 27,5%” | Đúng nhưng chưa có uncertainty |
| **Khuyến nghị** | “B cao hơn A +3,5 pp quan sát, nhưng CI xấp xỉ cắt 0; cần xác minh trước khi quyết rollout” | Có effect estimate, giới hạn và next step |

Headline cuối không yếu vì có chữ “cần”; nó chỉ phản ánh **quyết định hiện được bằng chứng hỗ trợ tốt nhất**.

### 9.3. Cùng dữ liệu, ba cách kể cho ba đối tượng

**Executive — quyết định mức độ ưu tiên.** “Giao diện B cho ước lượng booking confirmation cao hơn **+3,5 pp**, nhưng khoảng xấp xỉ **−2,8 đến +9,8 pp** chưa loại trừ khả năng không có lợi ích. Support-user rate của B cũng cao hơn **+1 pp** trong mẫu. Chưa đủ để xác nhận ROI hoặc an toàn; cần xác minh và đánh giá giá trị của thêm một đợt thử nghiệm.”

**Product/Growth — giả thuyết điều tra.** “B tăng point estimate ở cả bốn strata, mạnh nhất về mặt quan sát ở app/new (+7 pp), nhưng mỗi stratum chỉ **100 user/arm**. Xác minh assignment, checkout event logging, user experience, support reasons và phép kiểm interaction; chưa chuyển app/new thành kết luận thắng riêng.”

**Analyst/Experimentation — bằng chứng kỹ thuật.** “ITT primary `confirmed_7d`: A `110/400`, B `124/400`; unadjusted RD `+0,035`, illustrative Wald 95% CI `[−0,028;0,098]`. Enrollment strata balanced by construction, raw assignment integrity không thể xác nhận từ aggregate. Support guardrail: A `23/400`, B `27/400`; chưa có formal non-inferiority/guardrail safety analysis. Cần estimator theo stratified randomization, data QA và business margin.”

**Giữ cùng số và cùng giới hạn** trong cả ba phiên bản; khác nhau ở mức chi tiết và hành động người đọc có thể thực hiện.

### 9.4. Khuôn một trang “Evidence-to-decision memo”

```text
Decision: Có nên mở rộng checkout B?
Scope: eligible users, Sep 01–14 2026, 7d outcome
Unit: unique assigned user, ITT
Owner: Product/Experiment decision owner (illustrative)

Primary:
  A 110/400=27.50%; B 124/400=31.00%
  Observed RD +3.50 pp; relative lift +12.73%
  Approx. unadjusted 95% CI -2.8 to +9.8 pp
  Formal design-adjusted inference: pending verification

Guardrail:
  Support users A 23/400=5.75%
  Support users B 27/400=6.75%, +1.0 pp
  No claim of proven safety/harm

Design / data:
  Stratified 100 A and 100 B in each of four cells
  Final snapshot assumed: Sep 25 2026 00:00 +07
  Assignment and canonical event audit not available in toy

Interpretation:
  Encouraging point estimate, insufficient precision
  Cannot claim guaranteed lift, ROI or universal segment effect

Next verification:
  audit randomization, duplicates, missing outcomes, maturity;
  analyze stratified ITT CI, guardrails and relevant economics;
  preregister additional study if needed

Recommended next decision:
  Do not label experiment a proven win yet.
  Product owner reviews whether further testing is worthwhile.
```

**Memo tốt có thể được đối soát mà không cần xem người thuyết trình.** Với báo cáo thật, các placeholder owner, code version, nguồn data và query link cần được điền theo quy trình quyền truy cập phù hợp.

### 9.5. Dùng câu “vì … nên …” đúng quy tắc logic

Ba ví dụ:

1. **Hợp lệ về số học:** “Vì treatment có 124 confirmed trên 400 assigned, nên tỷ lệ quan sát của treatment là 31%.”
2. **Có điều kiện về suy luận:** “Vì thử nghiệm được phân nhóm ngẫu nhiên và dữ liệu đầy đủ **nếu các điều kiện triển khai ấy thật sự được xác minh**, nên chênh outcome giữa A/B có thể là ước lượng ITT causal effect, kèm uncertainty.”
3. **Không hợp lệ:** “Vì B có 31% so với A 27,5%, nên B chắc chắn làm tăng booking và phải rollout.”

**Từ “vì vậy” cần một bước suy luận được chứng minh**, không được dùng như chất kết dính kể chuyện.

### 9.6. Chọn ví dụ nguyên văn có trung thực không?

Trong phân tích ticket hoặc khảo sát, trích dẫn một câu mạnh có thể giúp người nghe hiểu trải nghiệm. Tuy nhiên, **một câu trích không chứng minh prevalence**. Cần:

- Chỉ ra phương pháp lấy mẫu trích dẫn: đại diện, ngoại lệ, hay câu minh họa.
- Che PII và thông tin cá nhân; chỉ dùng nội dung được phép.
- Không chọn chỉ câu cực đoan để ám chỉ mọi người dùng đều gặp vấn đề.
- Đặt trích dẫn cạnh **tỷ lệ/numerator/denominator** nếu có.
- Không xem bằng chứng định tính là “yếu” khi câu hỏi là **cách người dùng diễn giải trải nghiệm**; nó chỉ không trả lời được câu hỏi tần suất population nếu không có thiết kế phù hợp.

**Bằng chứng định lượng và định tính có chức năng khác nhau**, có thể bổ trợ nhưng không thay mẫu số của nhau.

### 9.7. Sắp xếp slide và phụ lục

**Trang chính:** decision, main effect, CI, guardrail, câu tiếp theo.

**Phụ lục:** metric dictionary, exact cohort window, allocation by stratum, denominators, robustness tests, assumptions, data lineage, query/code, SRM checks và handling of missingness.

**Không giấu số phản biện duy nhất trong phụ lục**. Kết quả bất lợi có thể thay quyết định phải xuất hiện ở phần chính hoặc được dẫn rõ từ đó.

### 9.8. Một slide tốt phải trả lời được bốn câu hỏi

Trước khi xuất slide, hỏi người chưa biết dự án:

1. “Đơn vị được đếm là gì và mẫu số ở đâu?”
2. “Kết quả này là mô tả hay bằng chứng causal có điều kiện?”
3. “Độ bất định và guardrail ảnh hưởng kết luận ra sao?”
4. “Người nghe nên làm gì tiếp, và cần kiểm gì trước?”

Nếu người đọc chỉ trả lời được “B cao hơn”, slide vẫn thiếu phần **cách kiểm chứng**.

## 10. Đưa việc kiểm chứng vào đề xuất quyết định

### 10.1. Quyết định không chỉ có “ship” hoặc “fail”

Với bằng chứng hiện tại, các phương án hợp lệ có thể là:

- **Continue/extend study** nếu giá trị của thông tin bổ sung đáng chi phí, có kế hoạch power và tránh optional stopping không kiểm soát.
- **Fix measurement** trước khi kết luận nếu logging/assignment bất thường.
- **Investigate guardrail** khi có tín hiệu hỗ trợ tăng hoặc critical safety issues.
- **Run a targeted new experiment** nếu heterogeneity theo channel là giả thuyết có giá trị, phải tiền đăng ký.
- **Decide no rollout for now** nếu điều kiện lợi ích, uncertainty, an toàn hoặc economics chưa đạt.
- **Roll out conditionally** chỉ khi các owner phê duyệt và evidence/guardrail/economics thực tế đủ; cần monitoring và rollback.

Không nên đặt quy tắc “p<0,05 thì chắc chắn triển khai” hay “p≥0,05 thì B không có tác dụng”.

### 10.2. Decision threshold phải có lý do nghiệp vụ

Một chính sách **giả định riêng để luyện tập**, không phải policy của tổ chức:

| Điều kiện | Cách hiểu |
|---|---|
| **Minimum practically valuable primary uplift**: +2 pp | Nếu hiệu ứng đủ chính xác trên +2 pp, có thể đáng cân nhắc economics |
| **Support guardrail margin**: không tăng quá +0,5 pp | Cần bằng chứng đủ mạnh loại trừ harm lớn hơn biên theo phương pháp đã duyệt |
| **Assignment/data integrity**: PASS | Không tiếp tục ra quyết định từ nguồn bị lỗi |
| **No critical harm** | Critical safety outcomes được xác minh riêng |
| **Economics**: net contribution dương | Dựa chi phí thực, không suy từ booking count |

Trong toy:

- Primary point estimate **+3,5 pp >+2 pp**, nhưng CI **[−2,8;+9,8] pp** không chứng minh đạt tối thiểu +2 pp.
- Support point estimate **+1 pp**, lớn hơn biên +0,5 pp; tuy vậy **chưa có phân tích độ bất định đủ để khẳng định đã vượt biên population**.
- Quality/assignment ở unit level và economics **chưa được xác minh**.

**Không đạt điều kiện để gọi B là “đã chứng minh đủ lợi ích và an toàn”.** Kết quả này cũng **không chứng minh B gây hại hoặc vô ích**; nó cho thấy cần thêm bằng chứng hoặc điều chỉnh quyết định theo rủi ro.

### 10.3. Một phép “giá trị kỳ vọng” chỉ dùng cho sensitivity, không phải ROI thật

Giả sử trong **một kịch bản tài chính độc lập được dán nhãn rõ**:

- Giá trị đóng góp biên ròng mỗi confirmed user là **100 đơn vị quy ước**.
- Chi phí hỗ trợ của **mỗi support user bổ sung** là **10 đơn vị quy ước**.
- Tất cả chi phí khác tạm được giả định bằng 0, chưa có rollout cost.

Nếu *tạm* dùng chênh quan sát như point estimate cho **400 user B thay vì 400 user A**:

\[
\text{Booking contribution proxy}
=14\times100=\boxed{1.400}.
\]

\[
\text{Extra support proxy}
=(27-23)\times10=\boxed{40}.
\]

\[
\text{Point-estimate net proxy}
=1.400-40=\boxed{1.360\text{ đơn vị}}.
\]

**Không được gọi 1.360 là lợi nhuận thực hoặc causal uplift đã xác nhận.** Đây là **bài sensitivity có đơn vị giả định**, phụ thuộc vào point estimates không chắc, giả định giá trị mỗi user đồng nhất, chi phí support tuyến tính, không có spillovers và rollout cost bằng 0. Nó **không bổ sung bằng chứng causal**; nó chỉ cho thấy dữ liệu nào cần thu để tính quyết định kinh tế.

Nếu muốn mở rộng từ 400 user lên hàng trăm nghìn user, phải xét **uncertainty, biến động population, năng lực hỗ trợ, rủi ro hiếm và giới hạn ngoại suy**. Nhân thẳng 1.360 với traffic scale có thể tạo ROI đẹp giả.

### 10.4. Giá trị của thu thêm dữ liệu

Trong toy, khoảng effect tương đối rộng. Trước khi tăng cỡ mẫu, trả lời:

- Chênh bao nhiêu pp mới thay đổi quyết định thực tế?
- Chi phí chạy tiếp và delay rollout là bao nhiêu?
- Một kết quả bất lợi có thể làm mất bao nhiêu?
- Guardrail có đủ power để loại tác động xấu quan trọng không?
- Thử nghiệm có thể tiếp tục ngẫu nhiên hóa mà không vi phạm quyền và trải nghiệm người dùng không?
- Có thể dùng variance reduction pre-specified (covariates trước assignment) và stratified estimator phù hợp không?

**Không hứa “chạy thêm 200 người là chắc chắn significant”**. Cỡ mẫu phải dựa vào baseline, target effect, α/power, design và variance/correlation, không dựa đơn thuần vào độ lớn p-value hiện tại.

### 10.5. Kiểm tác động qua nhiều lần xem kết quả

Nếu nhóm xem p-value mỗi ngày và dừng đúng hôm p<0,05, xác suất false positive tăng so với thiết kế fixed-horizon naïve. Cần:

- Predefine **fixed-horizon** và số lần phân tích, hoặc
- Dùng **sequential design/alpha spending/always-valid inference** được triển khai đúng.

Một slide nên cho biết **thử nghiệm kết thúc theo kế hoạch hay dừng sớm theo rule**, để người phản biện hiểu độ tin cậy của inferential statistics.

### 10.6. Trường hợp không thể chạy thí nghiệm

Khi không thể randomize vì pháp lý, đạo đức hoặc rollout hệ thống, vẫn có thể:

- Dùng matched cohorts cùng time basis và quy tắc chọn mẫu trước.
- Difference-in-differences khi parallel trends assumptions có cơ sở.
- Interrupted time series với nhiều điểm và kiểm seasonality/can thiệp đồng thời.
- Regression discontinuity nếu thực sự có cutoff assignment ngoại sinh và điều kiện continuity phù hợp.
- Đối chiếu nhiều nguồn và negative controls nếu có.

**Không gọi các phương pháp quan sát là “đã chứng minh nhân quả” chỉ vì có mô hình phức tạp**. Mỗi phương pháp cần assumptions, placebo/falsification checks và đánh giá giới hạn riêng.

### 10.7. Khi cần dừng để sửa measurement

Một số red flags bắt buộc viết vào story:

- Assignment count không đúng allocation kỳ vọng hoặc có duplicates.
- Confirmed bookings không khớp hệ thống chuẩn.
- Tỷ lệ missing outcome khác nhau giữa A/B.
- Định nghĩa `confirmed_7d` đổi trong thử nghiệm.
- Một channel bị lỗi event logging sau release.
- Snapshot ở B trẻ hơn A hoặc label chưa mature.
- Phân tầng được định nghĩa bằng thuộc tính **sau treatment**.

Nếu một red flag xảy ra, có thể cần báo **“kết luận chưa sử dụng được”**, kể cả point estimate rất lớn. **Không nên xem kiểm chất lượng là thủ tục trang trí ở slide appendix.**

## 11. SQL PostgreSQL: tái tạo “evidence packet” từ đúng tám hàng

### 11.1. Vai trò SQL trong storytelling

SQL thích hợp để:

- Định nghĩa **nguồn của numerator và denominator** theo cùng population.
- Đảm bảo phép tổng hợp đúng grain và đủ nhãn.
- Tính effect, guardrails, phân tầng và các quality checks có thể chạy lại.
- Lưu câu truy vấn cùng `source_version, snapshot_as_of, filter, metric_definition_version`.

**PostgreSQL không tự cung cấp bằng chứng ngẫu nhiên hóa hợp lệ từ một bảng counts**. SQL ở đây xử lý dữ liệu toy đã khai báo; một hệ thống thật cần thêm unit-level assignment, event, booking và support tables có kiểm soát quyền truy cập.

### 11.2. Tạo tám hàng bằng TEMP TABLE

Chạy các phần SQL theo thứ tự trong **một PostgreSQL session**. Các bảng tạm không truy cập sản xuất và chỉ có dữ liệu tưởng tượng.

```sql
CREATE TEMP TABLE toy_story_experiment (
    channel TEXT NOT NULL
      CHECK (channel IN ('app','web')),
    customer_type TEXT NOT NULL
      CHECK (customer_type IN ('new','returning')),
    arm TEXT NOT NULL
      CHECK (arm IN ('A','B')),
    assigned_users INTEGER NOT NULL
      CHECK (assigned_users>0),
    confirmed_7d INTEGER NOT NULL
      CHECK (confirmed_7d>=0),
    support_users_7d INTEGER NOT NULL
      CHECK (support_users_7d>=0),
    PRIMARY KEY (channel,customer_type,arm),
    CHECK (confirmed_7d<=assigned_users),
    CHECK (support_users_7d<=assigned_users)
);

INSERT INTO toy_story_experiment
  (channel,customer_type,arm,
   assigned_users,confirmed_7d,support_users_7d)
VALUES
 ('app','new','A',100,20,8),
 ('app','new','B',100,27,9),
 ('app','returning','A',100,40,6),
 ('app','returning','B',100,45,7),
 ('web','new','A',100,15,5),
 ('web','new','B',100,16,6),
 ('web','returning','A',100,35,4),
 ('web','returning','B',100,36,5);

SELECT
  COUNT(*) AS n_cells,
  SUM(assigned_users) AS all_assigned,
  SUM(confirmed_7d) AS all_confirmed,
  SUM(support_users_7d) AS all_support_users
FROM toy_story_experiment;
-- Kỳ vọng: 8 cells, 800 assigned,
-- 234 confirmed users, 50 support users.
```

**`support_users_7d` là count user có ít nhất một ticket**, không phải số tickets. Không cộng `all_confirmed+all_support_users` để suy unique people vì hai tập có thể chồng nhau.

### 11.3. Bảng nhánh A/B: tử số, mẫu số và tỷ lệ

```sql
CREATE TEMP VIEW toy_story_by_arm AS
SELECT
    arm,
    SUM(assigned_users)::numeric AS n,
    SUM(confirmed_7d)::numeric AS confirmed,
    SUM(support_users_7d)::numeric AS support_users,
    SUM(confirmed_7d)::numeric
      /NULLIF(SUM(assigned_users),0) AS p_confirmed,
    SUM(support_users_7d)::numeric
      /NULLIF(SUM(assigned_users),0) AS p_support
FROM toy_story_experiment
GROUP BY arm;

SELECT
  arm,n,confirmed,support_users,
  ROUND(100*p_confirmed,2) AS confirmed_pct,
  ROUND(100*p_support,2) AS support_pct
FROM toy_story_by_arm
ORDER BY arm;
-- A: 400,110,23,27.50%,5.75%
-- B: 400,124,27,31.00%,6.75%.
```

**Rate phải được tính từ `SUM(confirmed)/SUM(assigned)`**, không lấy trung bình tỷ lệ của các cell nếu số assigned khác nhau trong dữ liệu thực.

### 11.4. Effect, relative lift, Wald CI và guardrail

```sql
CREATE TEMP VIEW toy_story_effect AS
WITH
  a AS (
    SELECT *
    FROM toy_story_by_arm
    WHERE arm='A'
  ),
  b AS (
    SELECT *
    FROM toy_story_by_arm
    WHERE arm='B'
  )
SELECT
    a.n AS n_a,
    b.n AS n_b,
    a.confirmed AS x_a,
    b.confirmed AS x_b,
    a.p_confirmed AS p_a,
    b.p_confirmed AS p_b,
    (b.p_confirmed-a.p_confirmed) AS delta,
    (b.p_confirmed-a.p_confirmed)
       /NULLIF(a.p_confirmed,0) AS relative_lift,
    SQRT(
       b.p_confirmed*(1-b.p_confirmed)/b.n
      +a.p_confirmed*(1-a.p_confirmed)/a.n
    ) AS se_unadjusted,
    a.p_support AS q_a,
    b.p_support AS q_b,
    (b.p_support-a.p_support) AS guardrail_delta
FROM a CROSS JOIN b;

SELECT
    n_a,n_b,x_a,x_b,
    ROUND(100*p_a,2) AS control_pct,
    ROUND(100*p_b,2) AS treatment_pct,
    ROUND(100*delta,2) AS effect_pp,
    ROUND(100*relative_lift,2) AS relative_lift_pct,
    ROUND(100*(delta-1.96*se_unadjusted),2)
      AS ci_lower_pp,
    ROUND(100*(delta+1.96*se_unadjusted),2)
      AS ci_upper_pp,
    ROUND(100*q_a,2) AS support_a_pct,
    ROUND(100*q_b,2) AS support_b_pct,
    ROUND(100*guardrail_delta,2)
      AS support_difference_pp
FROM toy_story_effect;
-- nA=400, nB=400, xA=110, xB=124
-- A 27.50%, B 31.00%, effect +3.50pp
-- relative +12.73%, CI about [-2.80,+9.80]pp
-- support A 5.75%, B 6.75%, delta +1.00pp.
```

**CI ở đây là phép Wald xấp xỉ, không điều chỉnh phân tầng**, để người học nhìn rõ uncertainty. Để công bố kết luận formal, cần estimator và variance phù hợp thiết kế randomization, cùng analysis plan đã khóa.

### 11.5. Guardrail CI để tránh “không significant = an toàn”

```sql
SELECT
    ROUND(100*guardrail_delta,2)
      AS observed_support_difference_pp,
    ROUND(
      100*(
        guardrail_delta
        -1.96*SQRT(q_b*(1-q_b)/n_b
                    +q_a*(1-q_a)/n_a)
      ),2
    ) AS ci_lower_pp,
    ROUND(
      100*(
        guardrail_delta
        +1.96*SQRT(q_b*(1-q_b)/n_b
                    +q_a*(1-q_a)/n_a)
      ),2
    ) AS ci_upper_pp
FROM toy_story_effect;
-- Xấp xỉ +1.00pp; CI khoảng [-2.35,+4.35]pp.
```

**Khoảng guardrail rộng và cắt cả 0, đồng thời chứa những mức tăng support vượt biên giả định +0,5 pp.** Nó không chứng minh harm, và càng **không chứng minh safety**. Muốn kết luận non-inferiority/safety phải thiết kế ngưỡng margin và kiểm định một phía thích hợp, không dùng “p lớn”.

### 11.6. Kiểm assignment balance theo stratum

```sql
SELECT
    channel,
    customer_type,
    SUM(assigned_users) FILTER (WHERE arm='A')
      AS assigned_a,
    SUM(assigned_users) FILTER (WHERE arm='B')
      AS assigned_b,
    SUM(confirmed_7d) FILTER (WHERE arm='A')
      AS confirmed_a,
    SUM(confirmed_7d) FILTER (WHERE arm='B')
      AS confirmed_b
FROM toy_story_experiment
GROUP BY channel,customer_type
ORDER BY channel,customer_type;
-- Mỗi row có 100 A và 100 B.
```

Đếm 100/100 **không cho biết user IDs có độc nhất**. Ở production cần validate hash/assignment mapping theo khóa user, cross-over, exposure, missingness và SRM theo đúng unit.

### 11.7. Subgroup effects và ngưỡng suy luận

```sql
WITH per_stratum AS (
  SELECT
    channel,customer_type,
    SUM(assigned_users) FILTER (WHERE arm='A')
      AS n_a,
    SUM(assigned_users) FILTER (WHERE arm='B')
      AS n_b,
    SUM(confirmed_7d) FILTER (WHERE arm='A')
      AS x_a,
    SUM(confirmed_7d) FILTER (WHERE arm='B')
      AS x_b
  FROM toy_story_experiment
  GROUP BY channel,customer_type
)
SELECT
    channel,customer_type,
    n_a,n_b,x_a,x_b,
    ROUND(
      100*(x_b::numeric/NULLIF(n_b,0)
          -x_a::numeric/NULLIF(n_a,0)),2
    ) AS observed_difference_pp
FROM per_stratum
ORDER BY channel,customer_type;
-- app/new +7.00pp
-- app/returning +5.00pp
-- web/new +1.00pp
-- web/returning +1.00pp.
```

Đây là **ước lượng descriptive theo stratum**. Không dùng chúng để báo phân nhóm thắng thua chắc chắn khi chưa kiểm uncertainty, interaction và multiple comparisons.

### 11.8. Kiểm toàn vẹn tỷ lệ và dấu effect

```sql
SELECT
    COUNT(*) AS n_rows,
    COUNT(DISTINCT
      (channel,customer_type,arm)
    ) AS distinct_stratum_arm,
    COUNT(*) FILTER (
      WHERE confirmed_7d>assigned_users
         OR support_users_7d>assigned_users
         OR assigned_users<=0
    ) AS invalid_rows,
    COUNT(*) FILTER (
      WHERE assigned_users<>100
    ) AS imbalance_vs_toy_design
FROM toy_story_experiment;
-- Kỳ vọng: 8,8,0,0.
```

Đây là **quality test cục bộ** của toy, không bao gồm event source accuracy. Khi thiếu canonical user IDs và event timestamps, SQL aggregate **không thể** xác minh randomization, attribution hoặc nhãn mature của từng user.

### 11.9. Skeleton cho nguồn user-level ở hệ thống thật

Ví dụ khung tư duy, **không xác nhận bất kỳ schema thực nào**:

```sql
-- Logical illustration only.
WITH eligible_assignments AS (
  SELECT
      eligible_user_id,
      arm,
      channel,
      customer_type,
      assigned_at
  FROM experiment_assignments_snapshot
  WHERE experiment_key=:experiment_key
    AND assigned_at>=:enrollment_start
    AND assigned_at<:enrollment_end
    AND snapshot_as_of=:snapshot_as_of
    AND pre_assignment_eligible=TRUE
),
user_outcomes AS (
  SELECT
      a.eligible_user_id,
      a.arm,
      a.channel,
      a.customer_type,
      CASE WHEN EXISTS (
        SELECT 1
        FROM canonical_booking_events b
        WHERE b.eligible_user_id=a.eligible_user_id
          AND b.confirmed_at>=a.assigned_at
          AND b.confirmed_at<a.assigned_at+INTERVAL '7 days'
          AND b.available_at<=:snapshot_as_of
          AND b.is_canonical_confirmation=TRUE
      ) THEN 1 ELSE 0 END AS confirmed_7d
  FROM eligible_assignments a
)
SELECT
    arm,channel,customer_type,
    COUNT(*) AS n_assigned,
    SUM(confirmed_7d) AS n_confirmed
FROM user_outcomes
GROUP BY arm,channel,customer_type;
```

**Cảnh báo:** query skeleton trên **chưa đủ làm production estimator**. Cần:

- Dedupe **một assignment/user** và xử lý cross-over.
- Xác minh tất cả eligible users có cùng maturity window và watermark của booking logs.
- Kiểm attribution theo booking canonical, các thay đổi phiên bản dữ liệu.
- Lưu row-level coverage và treatment-specific missingness.
- Dùng phương pháp inference phù hợp với randomization design.
- Kiểm quyền truy cập và privacy; không phát hành user IDs vào storytelling deck.

**Không dùng `EXISTS` với event table chưa đầy đủ rồi xem mọi user không tìm thấy là negative**. Khi source bị mất nhãn, non-match có thể nghĩa là **unknown**, cần data-quality gate và cách xử lý missingness được định nghĩa trước.

### 11.10. Một query có thể tái tạo không thay cho analysis plan

Kèm truy vấn chính cần:

```text
evidence_id: checkout_ab_2026_sep_main
population: eligible unique users
assignment_unit: eligible_user_id
strata: channel x customer_type (pre-assignment)
arms: A control, B treatment
enrollment: [2026-09-01, 2026-09-15) +07
outcome: confirmed booking within 168 hours
outcome_window: 7d after assignment
snapshot_as_of: 2026-09-25T00:00:00+07:00
primary_metric: confirmed_7d / assigned users
guardrail: user has >=1 support request within 7d
estimated_difference: B - A
inference: unadjusted CI shown for illustration;
           stratified randomization method required formally
owner: <assigned experiment owner>
query_commit: <source control reference>
quality_audit: <not verified in synthetic aggregate>
decision_record: <filled after stakeholder review>
```

**Không được coi các trường trong dấu `<...>` là đã điền xong.** Một evidence packet tốt giúp người đọc biết **cần kiểm ở đâu** và **điểm nào chưa được xác minh**.

## 12. Python/pandas: tính lại và kiểm chứng thông điệp từng bước

### 12.1. Yêu cầu môi trường

Các đoạn sau dùng **Python 3, pandas, NumPy và thư viện chuẩn math**. Matplotlib chỉ cần cho biểu đồ ở cuối. **Không cần file ngoài**. Chạy chúng theo thứ tự trong môi trường thực hành.

**Worker biên soạn bài không thực thi Python, không xác nhận các assertions đã chạy.** Người học sử dụng chúng để tái tạo kết quả; các xấp xỉ thống kê là minh họa và cần phương pháp phù hợp thiết kế phân tầng khi sử dụng thật.

### 12.2. Khởi tạo đúng tám cell

```python
import math
import numpy as np
import pandas as pd

ROWS = [
    # channel, customer_type, arm, assigned,
    # confirmed_7d, support_users_7d
    ("app","new","A",100,20,8),
    ("app","new","B",100,27,9),
    ("app","returning","A",100,40,6),
    ("app","returning","B",100,45,7),
    ("web","new","A",100,15,5),
    ("web","new","B",100,16,6),
    ("web","returning","A",100,35,4),
    ("web","returning","B",100,36,5),
]

df=pd.DataFrame(
    ROWS,
    columns=[
        "channel","customer_type","arm",
        "assigned_users","confirmed_7d",
        "support_users_7d",
    ]
)

assert len(df)==8
assert not df[
    ["channel","customer_type","arm"]
].duplicated().any()
assert df["assigned_users"].eq(100).all()
assert df["confirmed_7d"].ge(0).all()
assert df["confirmed_7d"].le(
    df["assigned_users"]
).all()
assert df["support_users_7d"].ge(0).all()
assert df["support_users_7d"].le(
    df["assigned_users"]
).all()
assert df["assigned_users"].sum()==800
assert df["confirmed_7d"].sum()==234
assert df["support_users_7d"].sum()==50

print(df)
```

Trong thực tế, một aggregate table **không đảm bảo user ID duy nhất**. Tạo bảng này để học phép tính, không xem nó là kiểm chứng randomization engine.

### 12.3. Tổng nhánh A/B, xác minh numerators và denominators

```python
COUNT_COLUMNS=[
    "assigned_users",
    "confirmed_7d",
    "support_users_7d",
]

by_arm=(
    df.groupby("arm",sort=True)[COUNT_COLUMNS]
      .sum()
)
assert by_arm.loc["A"].to_dict()=={
    "assigned_users":400,
    "confirmed_7d":110,
    "support_users_7d":23,
}
assert by_arm.loc["B"].to_dict()=={
    "assigned_users":400,
    "confirmed_7d":124,
    "support_users_7d":27,
}

by_arm["p_confirmed"]=(
    by_arm["confirmed_7d"]
    /by_arm["assigned_users"]
)
by_arm["p_support"]=(
    by_arm["support_users_7d"]
    /by_arm["assigned_users"]
)

assert np.isclose(by_arm.loc["A","p_confirmed"],.275)
assert np.isclose(by_arm.loc["B","p_confirmed"],.31)
assert np.isclose(by_arm.loc["A","p_support"],.0575)
assert np.isclose(by_arm.loc["B","p_support"],.0675)
print(by_arm)
```

**Đếm từ bảng đủ điều kiện assignment**, không chỉ người dùng đã có outcome. Nếu lấy denominator bằng số user có booking, mọi conversion rate đều thành 100% giả.

### 12.4. Tính risk difference và relative lift

```python
p_a=float(by_arm.loc["A","p_confirmed"])
p_b=float(by_arm.loc["B","p_confirmed"])
n_a=int(by_arm.loc["A","assigned_users"])
n_b=int(by_arm.loc["B","assigned_users"])
x_a=int(by_arm.loc["A","confirmed_7d"])
x_b=int(by_arm.loc["B","confirmed_7d"])

delta=p_b-p_a
relative_lift=delta/p_a
observed_count_difference=x_b-x_a

assert np.isclose(delta,.035)
assert np.isclose(relative_lift,.035/.275)
assert observed_count_difference==14

print({
    "control_rate":p_a,
    "treatment_rate":p_b,
    "risk_difference_pp":100*delta,
    "relative_lift_pct":100*relative_lift,
    "observed_difference_in_confirmed_users":
        observed_count_difference,
})
```

**Mỗi tỷ lệ phải có nhánh, mẫu số và horizon.** Sự khác nhau 14 confirmed users là một quan sát giữa hai groups có 400 người mỗi group, không phải bằng chứng số booking “được tạo thêm chắc chắn” bởi treatment.

### 12.5. Hàm khoảng Wald minh họa

```python
def approximate_independent_risk_difference(
    positive_a,n_a,positive_b,n_b,z=1.96
):
    if n_a<=0 or n_b<=0:
        raise ValueError("denominator must be >0")
    if not (
        0<=positive_a<=n_a
        and 0<=positive_b<=n_b
    ):
        raise ValueError("invalid outcome counts")

    p_a=positive_a/n_a
    p_b=positive_b/n_b
    delta=p_b-p_a
    se=math.sqrt(
        p_a*(1-p_a)/n_a+
        p_b*(1-p_b)/n_b
    )
    low=delta-z*se
    high=delta+z*se
    z_score=delta/se if se>0 else math.nan
    p_two_sided=(
        math.erfc(abs(z_score)/math.sqrt(2))
        if math.isfinite(z_score)
        else math.nan
    )
    return {
        "p_a":p_a,
        "p_b":p_b,
        "delta":delta,
        "se":se,
        "ci_low":low,
        "ci_high":high,
        "z":z_score,
        "p_approx_two_sided":p_two_sided,
    }

primary=approximate_independent_risk_difference(
    110,400,124,400
)
assert np.isclose(primary["delta"],.035)
assert .032<primary["se"]<.033
assert -.029<primary["ci_low"]<-.027
assert .097<primary["ci_high"]<.099
assert 1.08<primary["z"]<1.10
assert .27<primary["p_approx_two_sided"]<.29

print("Illustrative primary estimate:",primary)
```

**Giới hạn:** đây là **normal/Wald approximation không điều chỉnh phân tầng**, chỉ giúp tái hiện logic thống kê cơ bản. Thiết kế randomization có bốn strata nên một báo cáo chính thức nên dùng **stratified ITT estimator + variance/inference tương ứng**, kết hợp plan về multiple testing và stopping. Không trình bày p-value này như kết quả chính thức đã được thẩm định.

### 12.6. Tính guardrail và khoảng bất định

```python
support=approximate_independent_risk_difference(
    23,400,27,400
)

assert np.isclose(support["p_a"],.0575)
assert np.isclose(support["p_b"],.0675)
assert np.isclose(support["delta"],.01)
assert -.024<support["ci_low"]<-.023
assert .043<support["ci_high"]<.044

print("Illustrative support estimate:",support)
```

Kết quả xấp xỉ guardrail `+1,0\text{ pp}`, CI khoảng **−2,35 đến +4,35 pp**. Mức bất định này không thể loại trừ **support harm vượt +0,5 pp** nếu đó là biên policy đã được phê duyệt. **Không dùng p-value không nhỏ làm bằng chứng an toàn**.

### 12.7. Tỷ lệ theo bốn strata

```python
df["cell_conversion"]=(
    df["confirmed_7d"]
    /df["assigned_users"]
)
subgroup=df.pivot_table(
    index=["channel","customer_type"],
    columns="arm",
    values="cell_conversion",
    aggfunc="first",
)
subgroup["difference_pp"]=(
    subgroup["B"]-subgroup["A"]
)*100

assert np.allclose(
    subgroup["difference_pp"].sort_index().to_numpy(),
    [7.,5.,1.,1.]
)

print(subgroup.sort_index())
```

**Chỉ là descriptive estimates.** Không chạy hàng chục subgroup tests sau khi nhìn dữ liệu rồi chọn nhóm có chênh lớn nhất làm headline mà không báo exploratory/multiple comparisons.

### 12.8. Kiểm cơ cấu nhóm và tổng hợp có trọng số

```python
by_channel=(
    df.groupby(["channel","arm"])[COUNT_COLUMNS]
      .sum()
)
by_channel["rate"]=(
    by_channel["confirmed_7d"]
    /by_channel["assigned_users"]
)

assert np.isclose(
    by_channel.loc[("app","A"),"rate"],.30
)
assert np.isclose(
    by_channel.loc[("app","B"),"rate"],.36
)
assert np.isclose(
    by_channel.loc[("web","A"),"rate"],.25
)
assert np.isclose(
    by_channel.loc[("web","B"),"rate"],.26
)

balance=(
    df.pivot_table(
        index=["channel","customer_type"],
        columns="arm",
        values="assigned_users",
        aggfunc="sum"
    )
)
assert (balance["A"]==100).all()
assert (balance["B"]==100).all()

print("By channel:")
print(by_channel)
print("Assigned counts:")
print(balance)
```

**Mẫu cân bằng by design không chứng minh ngẫu nhiên hóa không lỗi**. Muốn xác nhận identity/missing outcomes phải có unit-level assignment/exposure/canonical event logs.

### 12.9. Vẽ effect plot có đường 0

```python
import matplotlib.pyplot as plt

effect_pp=100*primary["delta"]
low_pp=100*primary["ci_low"]
high_pp=100*primary["ci_high"]

left_err=effect_pp-low_pp
right_err=high_pp-effect_pp

fig,ax=plt.subplots(figsize=(8,3))
ax.errorbar(
    [effect_pp],[0],
    xerr=np.array([[left_err],[right_err]]),
    fmt="o",capsize=5,
    label="B − A, approximate 95% CI",
)
ax.axvline(0,linestyle="--",label="No difference")
ax.set(
    xlabel="Difference in confirmation rate (percentage points)",
    title="Illustrative A/B ITT risk difference",
    xlim=(-5,12),
    ylim=(-1,1),
)
ax.set_yticks([0])
ax.set_yticklabels(["All assigned users"])
ax.legend()
plt.tight_layout()
plt.show()
```

**Trục X phải chứa cả hai đầu CI**, cùng đường reference 0. Trong bài thuyết trình cần ghi “unadjusted illustrative CI” và n=400/arm ngay cạnh plot, không chỉ ở phụ lục.

### 12.10. Tạo evidence table có cấu trúc

```python
evidence_rows=[
    {
        "claim":"B has higher observed conversion",
        "observed":"31.0% vs 27.5%",
        "difference_pp":3.5,
        "claim_strength":"descriptive only",
        "validation_required":
            "assignment audit; stratified inference",
    },
    {
        "claim":"B does not harm support",
        "observed":"6.75% vs 5.75%",
        "difference_pp":1.0,
        "claim_strength":"not established",
        "validation_required":
            "predefined margin, enough precision, safety audit",
    },
    {
        "claim":"B has positive ROI",
        "observed":"no verified revenue/cost data",
        "difference_pp":np.nan,
        "claim_strength":"unassessed",
        "validation_required":
            "net margin, support costs, rollout costs",
    },
]
evidence_table=pd.DataFrame(evidence_rows)

assert evidence_table.shape[0]==3
assert evidence_table.loc[
    evidence_table["claim"]=="B has positive ROI",
    "difference_pp"
].isna().all()
print(evidence_table.to_string(index=False))
```

**`NaN` cho ROI là chủ ý**, bởi không có dữ liệu; không tự gán 0, dương hoặc âm chỉ để dashboard xuất một con số.

### 12.11. Không dùng kết quả sample làm “mô phỏng đã chứng minh”

Nếu muốn chạy randomization simulations/bootstraps trên dữ liệu thật:

1. Cần unit-level outcomes, không chỉ eight aggregate cells.
2. Phải tôn trọng strata và cách assignment thực.
3. Phải dùng plan cố định khi phân tích.
4. Kiểm repeated peeking/optional stopping.
5. Phân biệt confidence interval từ thiết kế với mô phỏng scenario kinh doanh.

**Bài không tạo sẵn các kết quả bootstrap giả** và không tuyên bố đã chạy simulations. Một báo cáo production chỉ công bố kết quả inferential sau khi chạy, kiểm tra và lưu provenance.

## 13. R base: tái tạo effect, uncertainty và bằng chứng phản biện

Các đoạn R bên dưới dùng **base R**, không đọc file hoặc kết nối hệ thống. Chạy theo thứ tự trong cùng một R session. **Worker không chạy R trong bước soạn bài này**, và đoạn `stopifnot` chỉ là bộ kiểm giúp người học tự xác minh sau khi thực thi.

### 13.1. Tạo bảng đúng tám cell

```r
toy_r <- data.frame(
  channel=c(
    "app","app","app","app",
    "web","web","web","web"
  ),
  customer_type=c(
    "new","new","returning","returning",
    "new","new","returning","returning"
  ),
  arm=rep(c("A","B"),4),
  assigned_users=rep(100L,8),
  confirmed_7d=c(
    20L,27L,40L,45L,15L,16L,35L,36L
  ),
  support_users_7d=c(
    8L,9L,6L,7L,5L,6L,4L,5L
  ),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(toy_r)==8L,
  !anyDuplicated(
    toy_r[c("channel","customer_type","arm")]
  ),
  all(toy_r$assigned_users==100L),
  all(toy_r$confirmed_7d>=0L),
  all(toy_r$support_users_7d>=0L),
  all(toy_r$confirmed_7d<=toy_r$assigned_users),
  all(toy_r$support_users_7d<=toy_r$assigned_users),
  sum(toy_r$assigned_users)==800L,
  sum(toy_r$confirmed_7d)==234L,
  sum(toy_r$support_users_7d)==50L
)
print(toy_r)
```

### 13.2. Tổng A/B từ cùng bảng

```r
totals_r <- aggregate(
  toy_r[c(
    "assigned_users",
    "confirmed_7d",
    "support_users_7d"
  )],
  by=list(arm=toy_r$arm),
  FUN=sum
)

rownames(totals_r) <- totals_r$arm
stopifnot(
  totals_r["A","assigned_users"]==400,
  totals_r["B","assigned_users"]==400,
  totals_r["A","confirmed_7d"]==110,
  totals_r["B","confirmed_7d"]==124,
  totals_r["A","support_users_7d"]==23,
  totals_r["B","support_users_7d"]==27
)

totals_r$p_confirmed <- (
  totals_r$confirmed_7d/
  totals_r$assigned_users
)
totals_r$p_support <- (
  totals_r$support_users_7d/
  totals_r$assigned_users
)
print(totals_r)
```

### 13.3. Risk difference, relative lift và chênh support

```r
p_a <- totals_r["A","p_confirmed"]
p_b <- totals_r["B","p_confirmed"]
q_a <- totals_r["A","p_support"]
q_b <- totals_r["B","p_support"]

delta_r <- p_b-p_a
relative_r <- delta_r/p_a
support_delta_r <- q_b-q_a

stopifnot(
  isTRUE(all.equal(unname(p_a),.275)),
  isTRUE(all.equal(unname(p_b),.31)),
  isTRUE(all.equal(unname(delta_r),.035)),
  isTRUE(all.equal(unname(relative_r),.035/.275)),
  isTRUE(all.equal(unname(q_a),.0575)),
  isTRUE(all.equal(unname(q_b),.0675)),
  isTRUE(all.equal(unname(support_delta_r),.01))
)

cat("Primary delta pp:",100*delta_r,"\n")
cat("Relative lift %:",100*relative_r,"\n")
cat("Support delta pp:",100*support_delta_r,"\n")
```

**Kết quả định lượng là +3,5 pp primary và +1,0 pp support**. Không được gọi hai số này là hai thành phần cộng được của một “business uplift %”, vì outcome và ý nghĩa của chúng khác nhau.

### 13.4. Wald interval xấp xỉ trong R base

```r
rd_wald_r <- function(x_a,n_a,x_b,n_b,z=1.96) {
  stopifnot(
    n_a>0,n_b>0,
    x_a>=0,x_a<=n_a,
    x_b>=0,x_b<=n_b
  )
  pa <- x_a/n_a
  pb <- x_b/n_b
  delta <- pb-pa
  se <- sqrt(
    pa*(1-pa)/n_a+
    pb*(1-pb)/n_b
  )
  low <- delta-z*se
  high <- delta+z*se
  zscore <- if (se>0) delta/se else NA_real_
  p_two <- if (!is.na(zscore)) {
    2*pnorm(-abs(zscore))
  } else NA_real_
  c(
    p_a=pa,p_b=pb,delta=delta,se=se,
    lower=low,upper=high,z=zscore,p_two=p_two
  )
}

primary_r <- rd_wald_r(110,400,124,400)
guardrail_r <- rd_wald_r(23,400,27,400)

stopifnot(
  abs(primary_r[["delta"]]-.035)<1e-12,
  primary_r[["lower"]]<0,
  primary_r[["upper"]]>0,
  primary_r[["lower"]]>-.029,
  primary_r[["upper"]]<.099,
  primary_r[["p_two"]]>.27,
  primary_r[["p_two"]]<.29,
  abs(guardrail_r[["delta"]]-.01)<1e-12,
  guardrail_r[["lower"]]<0,
  guardrail_r[["upper"]]>0.005
)

print(primary_r)
print(guardrail_r)
```

**Cùng phép xấp xỉ unadjusted** như Python, không phải phương pháp chính thức của một stratified experiment. Không chuyển kết quả của đoạn code này thành “p-value đã được kiểm chứng sản xuất”.

### 13.5. Kiểm subgroup differences

```r
by_cell_r <- aggregate(
  cbind(assigned_users,confirmed_7d)~
    channel+customer_type+arm,
  data=toy_r,
  FUN=sum
)

a_cell <- by_cell_r[
  by_cell_r$arm=="A",
  c("channel","customer_type",
    "assigned_users","confirmed_7d")
]
b_cell <- by_cell_r[
  by_cell_r$arm=="B",
  c("channel","customer_type",
    "assigned_users","confirmed_7d")
]
names(a_cell)[3:4] <- c("n_a","x_a")
names(b_cell)[3:4] <- c("n_b","x_b")

subgroups_r <- merge(
  a_cell,b_cell,
  by=c("channel","customer_type")
)
subgroups_r$delta_pp <- 100*(
  subgroups_r$x_b/subgroups_r$n_b-
  subgroups_r$x_a/subgroups_r$n_a
)
subgroups_r <- subgroups_r[
  order(
    subgroups_r$channel,
    subgroups_r$customer_type
  ),,drop=FALSE
]

stopifnot(
  all(subgroups_r$n_a==100),
  all(subgroups_r$n_b==100),
  isTRUE(all.equal(
    unname(subgroups_r$delta_pp),
    c(7,5,1,1)
  ))
)
print(subgroups_r)
```

**Mỗi stratum có khoảng không chắc riêng**, dù point estimates đều dương. Không tuyên bố “app tăng hiệu quả hơn web một cách chắc chắn” dựa vào việc đọc cột `delta_pp`.

### 13.6. Vẽ effect plot base R

```r
plot(
  primary_r[["delta"]]*100,
  1,
  xlim=c(-5,12),
  ylim=c(.5,1.5),
  pch=16,
  yaxt="n",
  xlab="Risk difference B-A (percentage points)",
  ylab="",
  main="A/B effect with illustrative 95% CI"
)
axis(2,at=1,labels="All users",las=1)
segments(
  primary_r[["lower"]]*100,1,
  primary_r[["upper"]]*100,1
)
abline(v=0,lty=2)
```

Biểu đồ giữ cả CI và reference 0, nhưng **một plot đẹp chưa thay được điều kiện suy luận**. Phải ghi n=400/arm, unadjusted approximation, maturity và assignment audit status trong figure caption.

### 13.7. Viết bảng nhận định thay vì tự phóng đại kết quả

```r
evidence_r <- data.frame(
  claim=c(
    "Observed B-A positive",
    "Proven primary improvement",
    "Proven support safety",
    "Proven ROI"
  ),
  support_status=c(
    "Descriptive PASS",
    "NOT ESTABLISHED",
    "NOT ESTABLISHED",
    "NO DATA"
  ),
  needed=c(
    "Audit numerator and denominator",
    "Stratified ITT inference and precision",
    "Safety margin and adequate power",
    "Verified cost and marginal contribution"
  ),
  stringsAsFactors=FALSE
)
print(evidence_r)
```

**Báo cáo đúng có thể có nhiều hàng “NOT ESTABLISHED/NO DATA”**; không nên sửa câu chuyện để biến mọi claim thành PASS.

## 14. Peer review và “đường phản chứng” trước khi xuất bản

### 14.1. Bắt đầu review bằng cách viết điều có thể làm mình sai

Trước khi phát hành headline, người phân tích tự hỏi:

> “Nếu claim của tôi sai, **dấu hiệu đầu tiên sẽ là gì**, và tôi có cố tìm dấu hiệu ấy chưa?”

Ví dụ với ca A/B:

- Booking confirmations bên B bị ghi trùng do callback retry?
- Người dùng không đủ điều kiện được lọc khỏi A nhưng không khỏi B?
- Một số người B chỉ có 2 ngày quan sát thay vì 7 ngày?
- Support guardrail chưa gắn tất cả ticket sources?
- Có network failure khiến web B không hiển thị bản mới?
- Kết quả bị chọn sau khi xem nhiều time windows?

**Falsification không phải tìm lỗi bằng mọi giá**, mà là thử những giải thích có thể làm claim trở nên không đáng tin.

### 14.2. Bản review của người thứ hai

Một reviewer nên tự làm ít nhất:

1. Đọc **một câu hỏi kinh doanh** và metric dictionary trước khi đọc headline.
2. Đối chiếu unit/grain và tiêu chí eligible trước assignment.
3. Tính lại `110/400`, `124/400`, `23/400`, `27/400` từ nguồn.
4. Tính độc lập effect `+3,5 pp` và relative `+12,73%`.
5. Tính CI hoặc phương pháp đã tiền đăng ký, xem interval có cắt 0 không.
6. Kiểm sample sizes/strata/balance, source coverage và maturity.
7. Đối chiếu support guardrail và subgroup analysis.
8. Đọc narrative xem câu nào **đi xa hơn phép đo**.
9. Kiểm decision recommendation có vượt quyền hoặc dựa trên economics thiếu không.
10. Ghi feedback và xác nhận phiên bản sửa.

Một reviewer **không cần viết lại câu chuyện theo phong cách riêng**; nhiệm vụ là làm rõ khả năng tái tạo, tính chính xác và ngưỡng bằng chứng của claim.

### 14.3. Ma trận Claim–Evidence–Verification–Decision

| Claim | Bằng chứng trong toy | Có thể xác minh ngay bằng aggregate? | Kết luận cho slide |
|---|---|---|---|
| B có observed rate cao hơn A | 124/400 so 110/400 | **Có** | Mô tả đúng, +3,5 pp |
| Relative lift quan sát ~12,73% | `(0,31−0,275)/0,275` | **Có** | Chỉ nói *relative* |
| B cải thiện population rate chắc chắn | CI xấp xỉ cắt 0 | **Không đủ** | Không khẳng định |
| Randomization không bị lỗi | Counts 100/100 trong 4 strata | **Không** | Cần unit-level audit |
| B giúp mọi nhóm khách hàng | Bốn point estimates dương | **Không đủ** | Gắn nhãn exploratory và uncertainty |
| B không tăng support burden | 27/400 so 23/400 | **Không đủ** | Cần margin và precision |
| B tạo doanh thu/lợi nhuận tăng | Không có revenue/margin | **Không** | Không có bằng chứng |
| B nên được triển khai ngay | Chưa có formal inference/economics/safety | **Không** | Cần quyết định có điều kiện |

**Ma trận này có thể trình bày ở cuối slide chính hoặc phụ lục**; nó ràng buộc câu chuyện với kết quả kiểm thay vì ý kiến người trình bày.

### 14.4. Những câu hỏi phản biện từ các vai trò

**CEO/Finance:** “Tác động có đáng tiền không? Có trường hợp xấu nhất nào cần cân nhắc? Nguồn margin đâu?”

**Product:** “Có cải thiện ở journey nào? Nhóm nào được phân trước assignment? Lỗi UX nào có thể giải thích?”

**Data Engineering:** “Event booking có duplicate không? Cutoff, timezone và backfill được khóa như thế nào?”

**Experimentation Analyst:** “Randomization, ITT, power, sequential monitoring và stratified variance được xử lý sao?”

**Support/Ops:** “Guardrail tickets có tăng không? Khối lượng và mức độ nghiêm trọng của tickets thế nào?”

**Risk/Privacy:** “Có tiếp xúc người dùng ở nhánh B với rủi ro không phù hợp? Đã giới hạn user-level data trong deck chưa?”

Không vai trò nào chỉ cần một headline “B thắng” để trả lời các câu hỏi riêng của mình.

### 14.5. Quy ước mức độ chắc chắn trong lời viết

| Mức | Từ ngữ nên dùng | Không nên dùng |
|---|---|---|
| **Đếm chắc trong dataset đã kiểm** | “Dữ liệu snapshot ghi nhận…” | “Tất cả khách hàng đều…” |
| **Quan sát mô tả** | “Trong mẫu, cao hơn…” | “Đã làm tăng…” |
| **Ước lượng nhiều bất định** | “Ước lượng điểm là…; khoảng…; chưa thể loại trừ…” | “Chắc chắn hiệu quả…” |
| **Bằng chứng nhân quả có điều kiện** | “Dưới giả định thiết kế X và kiểm Y…” | “Vì cùng lúc xảy ra nên là nguyên nhân…” |
| **Dự báo** | “Theo giả định và khoảng dự báo…” | “Tháng tới sẽ chắc chắn…” |
| **Đề xuất** | “Đề xuất điều tra/đo lại trước…; owner…” | “Buộc phải…” khi economics chưa có |

**Không cố làm giọng văn hùng hồn nếu chứng cứ chưa trưởng thành.** Độ chính xác của ngôn ngữ là một phần chất lượng phân tích.

### 14.6. Một phản ví dụ về slide “bằng chứng chọn lọc”

Slide A:

```text
RESULT: CHECKOUT B WINS!
+12.73% CONVERSION
APP NEW USERS +7 pp
NEXT: SHIP TO ALL USERS
```

Vấn đề:

- Không có sample sizes và công thức.
- Không phân biệt relative lift với pp.
- Chỉ chọn subgroup có chênh lớn.
- Không có khoảng bất định.
- Bỏ support guardrail.
- Không có data audit, cost hoặc quyết định owner.

Slide B sửa lại:

```text
CHECKOUT B — POSITIVE POINT ESTIMATE, NOT CONFIRMED WIN

A: 110/400 = 27.50%    B: 124/400 = 31.00%
Difference: +3.50 pp (+12.73% relative)
Approximate 95% CI: -2.8 to +9.8 pp (includes 0)

Support users:
A: 23/400 = 5.75%    B: 27/400 = 6.75%
Observed difference +1.0 pp; safety not established

Evidence integrity:
aggregate balanced; unit-level audit pending

Next:
complete stratified ITT/guardrail analysis,
data-quality verification and economics review
```

**Slide B có thể ít “kịch tính” hơn nhưng hỗ trợ quyết định tốt hơn**. Người xem biết điều gì đã đo, điều gì còn phải kiểm và vì sao chưa rollout.

### 14.7. Không thay đổi claim sau khi thấy kết quả chỉ để có câu chuyện đẹp

Đổi primary metric `confirmed_7d` thành “click vào nút thanh toán” vì click có p-value nhỏ là một hình thức **outcome switching**. Một metric mới có thể dùng để **khám phá cơ chế**, nhưng không tự thành phép kiểm primary đã được đăng ký. Nếu cần thay:

- Lưu **original primary outcome** và kết quả.
- Giải thích lý do thay đổi và thời điểm.
- Đánh dấu phân tích mới là exploratory.
- Tiền đăng ký/đánh giá độc lập ở nghiên cứu tiếp theo.

**Tính minh bạch về những phân tích không ủng hộ claim là thành phần của bằng chứng mạnh**, không phải “kể xấu” sản phẩm.

## 15. Những sai lầm thường gặp khi chọn bằng chứng và kể chuyện

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Bắt đầu từ thông điệp muốn bán, rồi chọn số ủng hộ | Confirmation bias | Khóa câu hỏi/metric trước, chủ động tìm phản chứng |
| Dùng từ “vì vậy gây ra” sau một biểu đồ trước–sau | Nhầm correlation và causation | Thiết kế counterfactual hoặc nói “quan sát tăng” |
| Đếm booking events như unique users | Fan-out numerator và sai conversion | Dedupe theo đúng business unit |
| Lấy denominator là user đã có booking | Tỷ lệ thành 100% giả | Dùng tất cả eligible assigned users theo ITT |
| Chỉ giữ những người B thấy trang hoàn chỉnh | Selection sau treatment | Phân tích ITT; các phân tích khác cần giả định riêng |
| Không lưu `snapshot_as_of` | Backfill đổi số không giải thích | Khóa snapshot và version |
| Gọi user chưa đủ 7 ngày là negative | Underestimate outcomes | Maturity window và available-at checks |
| Cộng `confirmed users` và `support users` thành unique users | Hai tập có thể overlap | Định nghĩa các set và distinct entities |
| B 31% vs A 27,5% rồi ghi +12,73 pp | Nhầm pp với relative percent | Ghi +3,5 pp (+12,73% relative) |
| Giấu counts, chỉ hiện percentages | Không biết cỡ mẫu/độ bất định | Ghi `124/400` và `110/400` |
| Giấu CI/p-value khi estimate dương | Người dùng tưởng chắc chắn | Effect plot kèm interval |
| Hiểu CI 95% là P(effect∈CI)=95% cho lần đã tính | Sai diễn giải frequentist | Giải thích coverage của quy trình |
| CI bao gồm 0 rồi tuyên bố không có tác dụng | Absence of evidence ≠ equivalence | Báo chưa đủ chính xác, thiết kế equivalence riêng |
| P lớn ở support nên tuyên bố an toàn | Underpowered guardrail | Predefine harm margin và CI/test một phía |
| Point estimate support +1 pp rồi tuyên bố gây hại | Chưa xét uncertainty | Đo precision và mức rủi ro |
| Lấy confidence interval unadjusted làm inferential plan stratified | Không khớp randomization design | Dùng stratified variance/inference |
| Thấy 100/100 ở strata và tuyên bố SRM/data integrity hoàn hảo | Aggregate không thấy duplicate/cross-over | Audit unit-level assignment |
| Tối ưu subgroup sau khi xem dữ liệu | Winner's curse, multiple testing | Pre-specify và validate independently |
| Chọn app/new +7 pp làm headline toàn bộ | Kết luận không đại diện 800 users | Dùng overall ITT trước, subgroup có nhãn |
| So p-value app với web để nói interaction | “Significant vs not significant” không là test interaction | Kiểm difference-in-effects thích hợp |
| Chỉ báo primary outcome, ẩn guardrail | Biased business picture | Guardrail ở cùng tầng story |
| Gọi confirmed user là doanh thu | Thiếu giá/margin/refund | Dùng tên outcome đúng, thêm economics khi có |
| Dùng chi phí giả định thành ROI có thật | Business model không được xác nhận | Gắn nhãn scenario/sensitivity |
| Nhân point estimate với traffic scale như bảo đảm | Ngoại suy bỏ qua uncertainty và drift | Forecast/scenario ranges, rollout validation |
| Thêm mẫu tự phát tới khi p<0,05 | Optional stopping bias | Fixed-horizon hoặc sequential plan đúng |
| Thử nhiều metrics rồi chuyển primary metric sang cái thắng | Outcome switching/p-hacking | Giữ pre-specified primary, exploratory riêng |
| Có randomization nhưng outcome logging không đối soát | Measurement bias | Canonical source, event coverage & QA |
| Dùng row count làm “số khách” khi một user nhiều devices | Sai randomization unit | Canonical user identity và dedup |
| Tự loại outliers theo treatment khi nhìn kết quả | Selection bias | Quy tắc eligibility/outlier pre-specified |
| Không kiểm assignment/exposure timing | Có thể chấm outcome trước assignment | Kiểm timestamp và exposure logs |
| Không chốt timezone/168h vs ngày lịch | Hai nhánh có horizon khác | Cùng time basis/maturity contract |
| Chọn kỳ đẹp nhất không nêu | Cherry-picked time window | Predefine analysis horizon, disclose deviations |
| Dùng trục cột từ 27% để tăng cảm giác khác biệt | Phóng đại hình ảnh | Baseline 0 hoặc effect plot |
| Cắt một đầu CI khỏi trục effect | Giấu uncertainty | Hiện toàn bộ CI và reference 0 |
| Dùng màu “xanh tốt” khi CI cắt 0 | Gán trạng thái sai | Nhãn trạng thái bằng chữ và số |
| Dùng độ tương quan giữa chart và campaign làm causal story | Confounding và mix shift | So đúng population/controls |
| Không tách count và tỷ lệ khi traffic đổi | Bị composition bias | Counts + denominators + stratified views |
| Cho subgroup nhỏ diễn giải như kết quả đáng tin | Overprecision | Sample sizes và uncertainty |
| Chọn “mẫu trích dẫn điển hình” mà không nêu cách chọn | Anecdote bias | Sampling method + anonymized context |
| Không nêu data gaps | Người đọc tưởng mọi điều kiện đã kiểm | Claim–evidence–gap matrix |
| Đưa caveat vào appendix khó tìm | Người quyết định không thấy rủi ro | Đặt caveat tác động lớn cạnh headline |
| Reviewer chỉ kiểm chính tả, không tính lại số | Không phát hiện lỗi logic | Independent calculation + lineage audit |
| Slide không nêu owner/next step | Kết luận đúng nhưng không tạo hành động | Decision log và verification assignment |
| Dựa vào page views để đo chất lượng narrative | Đo exposure, không đo hiểu đúng | Test comprehension, decision accuracy |
| Báo kết quả toy như hiệu năng của sản phẩm thật | Thông tin thiếu căn cứ | Gắn nhãn synthetic xuyên suốt |

### 15.1. Ba câu kiểm tra chất lượng văn bản sau khi tính xong

1. **“Nếu người đọc chỉ đọc headline, họ có bị hiểu sai mức độ chắc chắn không?”**
2. **“Nếu người đọc muốn bác bỏ claim, họ có biết cần kiểm bản ghi/giả định nào không?”**
3. **“Nếu dữ liệu mới đi theo chiều bất lợi, báo cáo có nêu trước điều kiện đổi quyết định không?”**

Trả lời “không” cho bất kỳ câu nào thường là dấu hiệu cần sửa **logic câu chuyện**, không phải sửa theme hoặc typography.

### 15.2. Cách dùng ngôn ngữ để giữ mức độ chắc chắn

Một số biến thể:

- **Tránh:** “Chúng tôi đã chứng minh B tốt hơn.”
- **Nên:** “Điểm ước lượng có hướng tích cực, song chưa loại trừ chênh lệch bằng 0 và rủi ro giảm.”
- **Tránh:** “Support không có vấn đề.”
- **Nên:** “Support users ở B cao hơn trong mẫu; độ bất định chưa cho phép kết luận về mức độ harm hay an toàn.”
- **Tránh:** “B tạo thêm 14 booking chắc chắn.”
- **Nên:** “Trong lần thử này, nhóm B có thêm 14 người được ghi nhận booking so với nhóm A có cùng 400 người; ước lượng population effect còn bất định.”
- **Tránh:** “ROI +1.360.”
- **Nên:** “Trong một kịch bản chi phí giả định, phép tính point-estimate cho ra 1.360 đơn vị; không phải lợi nhuận hoặc tác động được xác nhận.”

**Diễn đạt chuẩn là cách bảo vệ chất lượng quyết định**, không phải làm câu chuyện khó hiểu.

### 15.3. Làm thế nào để phản hồi khi stakeholder chỉ muốn “câu chuyện tích cực”?

Một phản hồi chuyên nghiệp:

> “Chúng ta có thể nhấn mạnh tín hiệu tích cực là B cao hơn 3,5 điểm phần trăm trong mẫu, nhưng cần trình bày ngay khoảng bất định và các phép kiểm đang chờ. Nếu chỉ công bố relative lift mà không nói phần này, người ra quyết định sẽ hiểu mạnh hơn bằng chứng đang có. Tôi đề xuất slide chính hiển thị điểm ước lượng, khoảng và điều kiện kiểm chứng, rồi slide tiếp theo trình bày cơ hội kinh doanh nếu hiệu ứng được xác nhận.”

Mục tiêu là **giữ khả năng ra quyết định**, không tranh luận phong cách. Bằng chứng bất lợi hoặc chưa rõ **không phải thứ cần giấu để báo cáo trông nhất quán**.

## 16. Bài tập tự luyện

**Bài 1–14, 17–19** dùng đúng ca A/B **800 eligible users** ở mục 3, trừ khi đề bài ghi rõ khác. **Bài 15–16** là các bài về kịch bản giả định **độc lập**: không cộng số liệu của chúng vào ca A/B. **Bài 20** yêu cầu viết một memo từ dữ kiện toy. Người học nên tự giải trước khi mở phần đáp án ở mục 17.

### Bài 1 — Phân biệt mệnh đề và loại bằng chứng

Phân loại các câu dưới thành **dữ kiện đếm, mô tả, ước lượng có bất định, nhân quả hoặc khuyến nghị**:

1. “B có 124 confirmed users trong 400 assigned.”
2. “B cao hơn A 3,5 điểm phần trăm trong dữ liệu quan sát.”
3. “Checkout B chắc chắn gây tăng conversion.”
4. “Khoảng 95% xấp xỉ của chênh là từ −2,8 đến +9,8 pp.”
5. “Cần kiểm assignment integrity trước khi quyết rollout.”

Câu nào vượt mức bằng chứng hiện tại?

### Bài 2 — Tái tạo tổng A/B

Từ tám hàng ở mục 3, tính tổng **assigned users**, **confirmed_7d** và **support_users_7d** riêng cho A và B. Kiểm tổng toàn thí nghiệm. Vì sao **234 confirmed users + 50 support users** không mặc nhiên bằng 284 unique users?

### Bài 3 — Điểm phần trăm và mức tăng tương đối

Tính:

- `p_A` và `p_B`.
- Chênh B−A bằng đơn vị **pp**.
- Relative lift của B so với A bằng **%**.
- Chênh **số confirmed users quan sát** khi mỗi nhánh có 400 người.

Viết một headline đúng không khiến người đọc nhầm **12,73%** với **12,73 pp**.

### Bài 4 — Tính standard error và khoảng tin cậy

Dùng xấp xỉ hai tỷ lệ độc lập:

\[
\widehat{SE}=
\sqrt{
\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}
}.
\]

Tính `SE` và `\widehat\Delta\pm1{,}96\,SE`. Khoảng có cắt 0 không? Giải thích vì sao bài dùng nó **để minh họa**, không thay thế inference theo thiết kế stratified.

### Bài 5 — Đọc giá trị p khoảng 0,28

Từ `\Delta≈0,035`, `SE≈0,03214`, tính `z` và diễn giải p-value hai phía xấp xỉ **0,28**. Có thể kết luận **B không có hiệu quả** không? Có thể kết luận **B đã chứng minh hiệu quả** không?

### Bài 6 — Support guardrail

Tính support user rates A/B và chênh pp. Dùng công thức tương tự bài 4 để tính khoảng xấp xỉ của chênh. Nếu giả định owner đặt **biên support harm tối đa +0,5 pp**, bảng này đã **chứng minh B nằm trong biên an toàn** chưa?

### Bài 7 — Phân tích bốn strata

Tính conversion rate A và B ở `app/new`, `app/returning`, `web/new`, `web/returning`. Tính chênh pp từng stratum. Vì sao bốn point estimates dương **không** chứng minh B có lợi ở mọi phân khúc population?

### Bài 8 — Tổng theo channel và customer type

Tính `app` và `web` A/B overall; tính `new` và `returning` A/B overall. Vì sao không nên chọn chênh **+7 pp ở app/new** làm kết quả toàn bộ thí nghiệm?

### Bài 9 — Kiểm assignment và SRM

Từ tám hàng, có thể xác minh những gì về **allocation ratio**? Có thể xác minh user IDs không bị trùng, không cross-over, không mất event và không có treatment contamination không? Liệt kê ít nhất năm kiểm tra cần dữ liệu user-level.

### Bài 10 — Đúng mẫu số theo ITT

Một analyst chỉ giữ users đã nhìn thấy toàn bộ giao diện B, loại những người lỗi tải trang và tính conversion B trên phần còn lại. Điều đó có thể làm sai estimate ra sao? Muốn phân tích theo exposure cần gì thêm?

### Bài 11 — Kiểm maturity của nhãn

Enrollment diễn ra từ 01/09 đến hết 14/09/2026 (+07); outcome là booking xác nhận trong **168 giờ** sau assignment. Snapshot học tập được khóa **25/09 00:00+07**. Tại sao ngày 15/09 chưa đủ để tính final conversion của mọi user? Những timestamp/metadata nào phải lưu trong thực tế?

### Bài 12 — Chọn bằng chứng cho sáu claim

Với các claim sau, ghi **bằng chứng cần**, **điều kiện giới hạn** và **nếu chưa có thì phải viết gì**:

1. B có higher observed rate.
2. B cải thiện booking ở population.
3. B không tăng support burden.
4. B cải thiện riêng app nhiều hơn web.
5. B tăng doanh thu thuần.
6. B nên rollout ngay.

### Bài 13 — Thiết kế biểu đồ không gây sai

Đề xuất **một figure chính** cho quyết định “có nên rollout B?”: trục, điểm, CI, đường tham chiếu, mẫu số và chú thích. Vì sao một cột chỉ kéo từ 27% lên 31% và ghi “B thắng” là không đạt?

### Bài 14 — Chuyển một câu storytelling sai thành đúng

Viết lại:

> “A/B chứng minh checkout mới tăng doanh thu 12,73%; đặc biệt app/new tăng 7 điểm phần trăm, vì vậy triển khai ngay.”

Yêu cầu có **primary outcome thật**, effect + uncertainty, guardrail, nguồn/thiết kế và hành động tiếp theo.

### Bài 15 — Composition shift là phản ví dụ độc lập

Với kịch bản riêng ở mục 8: trước có app 100 sessions @60% và web 900 @10%; sau app 900 @60% và web 100 @10%. Tính tổng conversion trước/sau, chênh pp và giải thích vì sao **không có chứng cứ thay đổi conversion trong từng kênh**.

### Bài 16 — Sensitivity kinh tế, không phải ROI

**Kịch bản chi phí độc lập** có giá trị biên mỗi confirmed user = **100 đơn vị** và chi phí hỗ trợ mỗi support user bổ sung = **10 đơn vị**. Dùng chênh **14 confirmed users** và **4 support users** trong hai nhánh 400 người. Tính contribution proxy, cost proxy và net point-estimate proxy. Vì sao chưa được gọi là ROI thật?

### Bài 17 — Không có ý nghĩa thống kê và equivalence

Khoảng hiệu ứng xấp xỉ **[−2,8;+9,8] pp** chứa 0. Chỉ ra ba kết luận **không được phép** và một kế hoạch phù hợp nếu doanh nghiệp muốn **chứng minh B không kém A quá 1 pp**.

### Bài 18 — Optional stopping và chọn nhóm thắng

Đội phân tích xem p-value mỗi ngày rồi dừng hôm đầu tiên nhỏ hơn 0,05. Sau đó thử hàng chục subgroup và chọn app/new để công bố. Có hai loại rủi ro thống kê nào? Đề xuất cách khắc phục cho nghiên cứu tiếp theo.

### Bài 19 — Checklist phản biện một slide

Đề xuất ít nhất **10 câu kiểm** trước khi báo cáo A/B cho lãnh đạo. Phải bao gồm:

- Câu hỏi/metric/grain, tử số/mẫu số.
- Thiết kế counterfactual và ITT.
- Maturity, assignment và event-quality.
- Effect, CI/uncertainty và guardrail.
- Tương tác nhóm/multiple testing.
- Economics, hành động, owner và phép kiểm tiếp.

### Bài 20 — Executive memo 8–10 câu

Viết một memo ngắn cho Product/Executive từ dữ liệu toy có đủ: A/B sample sizes, `confirmed_7d`, **+3,5 pp** và **+12,73% relative**, approximate CI, support guardrail, giới hạn formal inference, economics còn thiếu và quyết định **có điều kiện kiểm chứng**. Không gọi đây là số của công ty thật, không tuyên bố chắc chắn có hiệu quả hoặc ROI.

## 17. Đáp án và phương pháp tự kiểm

<details>
<summary>Mở lời giải sau khi tự làm, so mẫu số và ghi điều chưa được chứng minh</summary>

**Bài 1 — Phân loại mệnh đề.**

1. **Dữ kiện đếm:** 124 confirmed / 400 assigned trong nhánh B.
2. **Mô tả:** B hơn A **3,5 pp** trong mẫu.
3. **Claim nhân quả khẳng định quá mức:** “chắc chắn gây tăng” **chưa có bằng chứng đủ mạnh**. Aggregate không kiểm được toàn bộ assignment integrity; uncertainty còn cắt 0.
4. **Ước lượng có bất định:** CI 95% gần đúng của effect; chỉ đúng dưới assumptions của phép xấp xỉ.
5. **Đề xuất quy trình kiểm chứng:** kiểm randomization/data quality trước rollout.

Câu **3** vượt mức bằng chứng; câu **4** cần nhãn “illustrative unadjusted Wald CI”. Không dùng một claim thuộc loại mô tả làm bằng chứng trực tiếp cho causal hoặc ROI.

**Bài 2 — Tổng A/B.**

\[
\begin{aligned}
n_A&=100+100+100+100=\boxed{400},\\
x_A&=20+40+15+35=\boxed{110},\\
s_A&=8+6+5+4=\boxed{23},\\
n_B&=100+100+100+100=\boxed{400},\\
x_B&=27+45+16+36=\boxed{124},\\
s_B&=9+7+6+5=\boxed{27}.
\end{aligned}
\]

Toàn bộ có **800 assigned**, **234 users confirmed**, **50 users có support request**. Không cộng `234+50` thành unique total vì một user có thể vừa confirmed vừa gửi yêu cầu hỗ trợ; cần tập user IDs và phép **set union/dedup** nếu thực sự muốn thống kê số người thuộc ít nhất một trong hai nhóm outcome.

**Bài 3 — Effect và relative lift.**

\[
p_A=110/400=\boxed{27{,}5\%},\qquad
p_B=124/400=\boxed{31\%}.
\]

\[
\widehat\Delta=p_B-p_A
=\boxed{+3{,}5\text{ pp}}.
\]

\[
\text{Relative lift}
=\frac{0{,}31-0{,}275}{0{,}275}
=\boxed{+12{,}73\%}.
\]

Chênh counts là **124−110=14 confirmed users quan sát**. Headline đúng: **“Trong thử nghiệm giả định, B có tỷ lệ xác nhận cao hơn A +3,5 pp (+12,73% tương đối); cần xem uncertainty trước khi kết luận hiệu quả.”**

**Bài 4 — Standard error và CI.**

\[
\widehat{SE}
=\sqrt{
\frac{0{,}275(1-0{,}275)}{400}
+\frac{0{,}31(1-0{,}31)}{400}
}
=\sqrt{0{,}0010331875}
\approx\boxed{0{,}03214}.
\]

\[
\widehat\Delta\pm1{,}96\widehat{SE}
\approx0{,}035\pm0{,}063
=\boxed{[-0{,}028;\ 0{,}098]}.
\]

Tính theo pp là **[−2,8;+9,8] pp**; **có cắt 0**. Đây là xấp xỉ hai tỷ lệ độc lập không điều chỉnh stratum để dạy khái niệm. Formal inference cần phù hợp cách randomization bị block trong bốn strata, cộng kiểm assignment/logging và plan về multiple comparisons.

**Bài 5 — Giá trị p.**

\[
z\approx0{,}035/0{,}03214
\approx\boxed{1{,}09}.
\]

p-value hai phía xấp xỉ **0,28** (từ normal tail). Ở ngưỡng 5% thông dụng, chưa đủ bằng chứng để bác bỏ null bằng phép xấp xỉ này. **Không được nói** “B chắc chắn bằng A” hoặc “B có effect 0”, bởi khoảng chứa cả effect âm và dương đáng kể. **Cũng không được nói** “B đã chứng minh cải thiện”. Kiểm định formal phải theo thiết kế ngẫu nhiên và plan thực.

**Bài 6 — Support guardrail.**

\[
q_A=23/400=\boxed{5{,}75\%},\quad
q_B=27/400=\boxed{6{,}75\%},
\]

\[
\Delta_q=\boxed{+1{,}0\text{ pp}}.
\]

\[
SE_q=
\sqrt{
\frac{0{,}0575(1-0{,}0575)}{400}
+\frac{0{,}0675(1-0{,}0675)}{400}
}
\approx0{,}01711.
\]

\[
CI_{95\%}^{\mathrm{approx}}
\approx0{,}01\pm1{,}96\times0{,}01711
\approx\boxed{[-2{,}35;\ +4{,}35]\text{ pp}}.
\]

Biên policy **+0,5 pp** nằm trong vùng chưa loại trừ; CI upper lớn hơn +0,5 pp. Chưa chứng minh B nằm trong mức tăng hỗ trợ chấp nhận được. Cũng không thể khẳng định B **thật sự** gây tăng support với bằng chứng chưa chính xác. Muốn kiểm safety/non-inferiority cần giả thuyết, một phía CI/test và power được thiết kế riêng.

**Bài 7 — Stratum effects.**

| Stratum | A confirmed | B confirmed | Observed difference |
|---|---:|---:|---:|
| app/new | 20/100=20% | 27/100=27% | **+7 pp** |
| app/returning | 40/100=40% | 45/100=45% | **+5 pp** |
| web/new | 15/100=15% | 16/100=16% | **+1 pp** |
| web/returning | 35/100=35% | 36/100=36% | **+1 pp** |

Tất cả point estimates dương, nhưng mỗi stratum chỉ **100 mỗi nhánh**, độ bất định cao hơn effect toàn mẫu. Không kết luận population effect dương ở cả bốn strata từ việc thấy **4/4 điểm dương**, đặc biệt nếu các nhóm được khám phá sau khi đọc kết quả.

**Bài 8 — Tổng theo kênh và loại khách.**

Theo channel: app A `60/200=30\%`, B `72/200=36\%` → **+6 pp**; web A `50/200=25\%`, B `52/200=26\%` → **+1 pp**. Theo customer type: new A `35/200=17,5\%`, B `43/200=21,5\%` → **+4 pp**; returning A `75/200=37,5\%`, B `81/200=40,5\%` → **+3 pp**. App/new **+7 pp** là một **subgroup result**, không đại diện cho effect tổng **+3,5 pp**. Muốn nói interaction theo channel cần thiết kế và kiểm tương tác, không chỉ so con số hoặc p-value riêng từng kênh.

**Bài 9 — Assignment và SRM.** Từ aggregate có thể xác minh 8 cell, mỗi cell **100 assigned**, mỗi stratum có **100 A/100 B**, toàn bộ **400/400**. Nhưng không xác minh được unique `eligible_user_id`; assignment retries; user cross-over; eligibility trước randomization; logging coverage theo arm; timestamp outcome có sau assignment; bot/fraud/device duplicates; treatment contamination; user bị drop sau assignment; nguồn canonical booking có đủ nhãn. Cần **unit-level logs, timestamps, immutable assignment mapping, source reconciliation và eligibility audit**. “Cân bằng count” không đồng nghĩa “randomization không lỗi”.

**Bài 10 — ITT và selection.** Nếu chỉ phân tích người **xem B thành công**, ta điều kiện hóa một sự kiện **sau treatment** có thể phụ thuộc chất lượng client/network và bản thân treatment. Những người gặp lỗi tải trang có thể vừa không được ghi exposure vừa không booking, khiến B trông tốt hơn thực tế hoặc bias theo hướng khác. ITT giữ tất cả eligible randomized users theo nhánh assigned, kể cả người chưa nhìn thấy UI; muốn ước lượng effect của exposure thực cần thiết kế/giả định bổ sung (ví dụ noncompliance framework), không chỉ đổi denominator.

**Bài 11 — Maturity.** Một user được assigned ngày **14/09 lúc 23:50+07** có cơ hội confirmed trong **168 giờ**, đến **21/09 lúc 23:50+07**. Snapshot **15/09** chưa đủ cho toàn cohort; thiếu event chưa có chưa phải negative. Snapshot học tập **25/09** đủ về thời gian nếu ingestion watermark đạt. Production cần `assigned_at`, `confirmed_at`, `support_created_at`, `ingested_at`, `available_at`, `snapshot_as_of`, rule timezone, maturity, event de-dup và kiểm coverage theo arm.

**Bài 12 — Bằng chứng cho sáu claim.**

| Claim | Bằng chứng hiện có | Thiếu / kết luận phù hợp |
|---|---|---|
| B higher observed rate | B 124/400, A 110/400 | **Đúng trong toy**, +3,5 pp |
| B cải thiện population rate | Randomization giả định, CI cắt 0 | **Chưa đủ**, cần design QA và stratified inference |
| B không tăng support | B 27/400 vs A 23/400 | **Chưa chứng minh**, cần safety margin, CI/power |
| App effect lớn hơn web | +6 vs +1 pp theo channel | **Quan sát**, chưa có interaction inference |
| B tăng doanh thu | Không có revenue | **Không có dữ liệu**, không suy từ confirmed |
| B rollout ngay | Chưa kiểm economics/data/guardrails | **Chưa có căn cứ phê duyệt**, đề xuất xác minh |

Điều mạnh nhất có thể trình bày trực tiếp là **độ chênh quan sát và uncertainty minh họa**, không phải causal ROI hay universal subgroup benefits.

**Bài 13 — Figure tốt.** Dùng **effect plot** với X = `B−A` tính **điểm phần trăm**, điểm ở **+3,5**, interval từ **−2,8 tới +9,8**, đường dọc **0**; ghi `A=110/400=27,5\%`, `B=124/400=31\%`, nhãn “approximate unadjusted 95% CI” và “formal stratified inference pending”. Gắn guardrail support ở cùng trang. Cột với baseline 27% dễ phóng đại chiều cao dù mức chênh chỉ 3,5 pp và không cho thấy CI; headline “B thắng” bỏ qua uncertainty.

**Bài 14 — Sửa câu quá mức.** Ví dụ: “Trong bộ A/B giả định, tỷ lệ **user có booking xác nhận trong 7 ngày** ở treatment là **124/400=31%**, so với **110/400=27,5%** ở control, chênh **+3,5 điểm phần trăm** (**+12,73% tương đối**). Tuy nhiên, khoảng tin cậy 95% **xấp xỉ không điều chỉnh phân tầng** khoảng **−2,8 đến +9,8 pp**, nên hiệu quả cải thiện chưa được xác nhận chắc chắn. Support-user rate ở treatment là **27/400=6,75%** so với control **23/400=5,75%** và chưa đủ kiểm safety. Cần audit assignment/logging, đánh giá stratified ITT, guardrails, economics và các phiên bản dữ liệu trước khi đề xuất rollout.” Câu sửa **không gọi confirmed users là revenue** và không lấy app/new làm effect tổng.

**Bài 15 — Mix shift độc lập.** Trước: `(60+90)/(100+900)=150/1000=\boxed{15\%}`. Sau: `(540+10)/(900+100)=550/1000=\boxed{55\%}`. Tổng tăng **+40 pp**. Tuy nhiên, app giữ **60%**, web giữ **10%** trong hai kỳ. Tỷ trọng app tăng từ **10% lên 90%** làm tổng tăng; đây là **composition effect**, không tự chứng minh release làm tăng conversion trong từng kênh. **Không cộng 1.000 sessions của ví dụ này vào 800 users A/B.**

**Bài 16 — Kịch bản sensitivity.**

\[
\text{Contribution proxy}=14\times100
=\boxed{1.400\text{ đơn vị}},
\]

\[
\text{Support cost proxy}=4\times10
=\boxed{40\text{ đơn vị}},
\]

\[
\text{Net point proxy}=1.400-40
=\boxed{1.360\text{ đơn vị}}.
\]

**Không phải ROI thật** vì giá trị và chi phí được giả định, effect estimate không chắc, chưa có rollout cost, refund/margin, severity, scale effects hoặc validated counterfactual economics. Có thể dùng để hỏi **dữ liệu nào cần thu**, không dùng làm bằng chứng duyệt ngân sách.

**Bài 17 — Equivalence và non-inferiority.** Ba kết luận không được phép: (1) “B chắc chắn bằng A”; (2) “B chắc chắn không có tác dụng”; (3) “B chắc chắn tốt hơn A vì point estimate dương”. Nếu muốn chứng minh **B không kém A quá 1 pp**, đặt biên non-inferiority `-\delta=-1\text{ pp}` **trước** thử nghiệm, chốt estimator/design, alpha một phía và power. Chứng minh bằng cách **loại trừ các effect ≤−1 pp**, ví dụ lower confidence bound phù hợp phải lớn hơn −1 pp. Với khoảng toy lower **−2,8 pp**, điều kiện này **chưa đạt**; p-value lớn của test equality không đủ.

**Bài 18 — Optional stopping và subgroup selection.** Xem p-value liên tục rồi dừng hôm đầu dưới 0,05 gây **inflation false-positive risk** nếu dùng kiểm định fixed-horizon không điều chỉnh. Chọn subgroup mạnh nhất sau khi thử nhiều nhóm gây **multiple-comparisons/selection bias** và winner's curse. Khắc phục: đăng ký trước stopping/analysis windows hoặc dùng sequential/alpha-spending/always-valid method đúng; định nghĩa primary, guardrails, subgroups có ưu tiên; điều chỉnh multiple testing hoặc xác nhận nhóm mới trên holdout/experiment khác.

**Bài 19 — Checklist peer review.** Có thể dùng 12 câu:

1. Claim được xác định theo **đối tượng, metric, khoảng thời gian** nào?
2. Tử số/mẫu số và **unique user grain** đúng chưa?
3. Đơn vị phân nhóm có được randomize trước các hành vi outcome không?
4. Có cross-over, eligibility changes hay contamination?
5. Đã chốt `confirmed_7d` 168 giờ và **snapshot maturity**?
6. Event booking và support có duplicate hoặc missingness theo arm?
7. Đã tính lại **110/400, 124/400, 23/400, 27/400**?
8. Đã ghi **+3,5 pp** và **+12,73% relative** đúng đơn vị?
9. CI/inference có đúng với randomization design; có cắt 0 không?
10. Guardrails và tác động âm quan trọng có được nêu?
11. Có exploratory subgroup tests/multiple comparisons hoặc stopping sớm?
12. Đã ghi **data gaps, economics, owner và bước kiểm tiếp** trước khi rollout?

**Bài 20 — Memo 9 câu.** “Chúng tôi đánh giá một thử nghiệm A/B **giả định** với **800 người dùng đủ điều kiện**, được phân cân bằng thành **400 control A và 400 treatment B** trong bốn phân tầng app/web × new/returning. Outcome chính là **người dùng có booking được xác nhận trong vòng 7 ngày sau assignment**, được phân tích theo intention-to-treat. Kết quả quan sát là **110/400=27,5%** ở A và **124/400=31%** ở B, chênh **+3,5 điểm phần trăm** hoặc **+12,73% tương đối**. Khoảng tin cậy 95% **xấp xỉ, không điều chỉnh phân tầng** cho chênh là khoảng **−2,8 đến +9,8 pp**, vì vậy hiện chưa loại trừ cả trường hợp B không cải thiện. Ở guardrail hỗ trợ, A có **23/400=5,75%** người gửi yêu cầu còn B có **27/400=6,75%**, chênh **+1 pp** với uncertainty chưa cho phép kết luận về an toàn hoặc gây hại. Bốn subgroup đều có point estimates dương, nhưng mẫu nhỏ và chưa có kiểm interaction phù hợp nên không được khẳng định treatment mang lại lợi ích ở mọi nhóm. Các phép tính chỉ mô phỏng một thiết kế phân nhóm; bảng aggregate chưa đủ để audit assignment IDs, missing outcomes, logging và maturity ở user level. Chúng tôi cũng chưa có **doanh thu biên, chi phí rollout và chi phí hỗ trợ đã xác minh**, nên chưa thể chứng minh ROI. Đề xuất chưa gọi đây là một chiến thắng hay rollout tự động; Product/Experiment owner cần hoàn tất dữ liệu, stratified inference, guardrails và đánh giá giá trị của việc thu thêm bằng chứng trước khi ra quyết định.”

</details>

## Checklist trước khi công bố một data story

### A. Claim và mức độ suy luận

- [ ] Đã viết rõ **một quyết định** hoặc câu hỏi kinh doanh mà câu chuyện phải giúp trả lời.
- [ ] Mỗi headline nêu đúng **đối tượng, metric, thời gian** và loại claim.
- [ ] Phân biệt dữ kiện đếm, mô tả, inference, causal interpretation và recommendation.
- [ ] Không dùng “gây ra” chỉ vì hai hiện tượng diễn ra gần nhau.
- [ ] Không gọi point estimate dương là “đã chứng minh thắng”.
- [ ] Không gọi p-value lớn hay CI chứa 0 là “đã chứng minh không có tác dụng”.
- [ ] Nếu muốn non-inferiority/equivalence, đã đặt **biên**, phương pháp, power và test đúng từ trước.
- [ ] Các tác động kinh doanh được ghi đúng đơn vị và nguồn dữ liệu; không đổi booking thành revenue.
- [ ] Claim có **điều kiện phản chứng** hoặc bước kiểm độc lập rõ.

### B. Source, population và integrity

- [ ] Có định nghĩa unique eligible user/booking/session phù hợp câu hỏi.
- [ ] Có phân biệt **randomization unit** với đơn vị event trong logs.
- [ ] Có dữ liệu assignment, eligibility trước assignment và chính sách cross-over.
- [ ] Có đúng numerator/denominator thuộc cùng cohort và time basis.
- [ ] Có rule xử lý duplicate booking events và support tickets.
- [ ] Có kiểm assignment ratio, nhưng không dùng **SRM pass** thay toàn bộ QA.
- [ ] Có kiểm exposure/missing outcomes theo arm và các strata chính.
- [ ] Có kiểm sự kiện xảy ra **sau assignment**, không trước.
- [ ] Có khóa `snapshot_as_of`, timezone, metric_version và query/code reference.
- [ ] Có maturity policy (7 ngày/168 giờ và ingestion watermark).
- [ ] Khi thiếu nhãn/cần backfill, không tự xem là outcome 0.
- [ ] Thông tin cá nhân được hạn chế và không đưa vào slide phổ biến rộng.

### C. Effect và uncertainty

- [ ] Báo **raw counts và sample sizes**, không chỉ %.
- [ ] Ghi rõ chênh **điểm phần trăm** khác relative lift.
- [ ] Có effect estimate và CI/uncertainty ở ngay phần chính.
- [ ] Biểu đồ effect có đường **0** và đầy đủ hai đầu khoảng.
- [ ] Phương pháp inference khớp randomization/stratification design.
- [ ] Các giả định independence, missingness, clustering được xem xét.
- [ ] Có kế hoạch xử lý multiple testing và repeated peeking.
- [ ] Không chọn subgroup sau khi nhìn kết quả rồi trình bày như confirmatory.
- [ ] Chênh trong subgroup có sample sizes và kiểm interaction khi cần.
- [ ] Không ngoại suy estimate sang population/traffic khác mà không kiểm validity.
- [ ] Khi đánh giá tính quan trọng thực tế, có threshold do business owner phê duyệt.

### D. Guardrails, economics và phản chứng

- [ ] Guardrail được đặt cạnh primary metric và có denominator riêng.
- [ ] Không dùng “không significant” làm giấy chứng nhận an toàn.
- [ ] Có biên harm, power và critical-risk policy thích hợp.
- [ ] Có xem xét bằng chứng bất lợi hoặc null/uncertain evidence.
- [ ] Có kiểm change in channel mix và seasonality với observational time-series.
- [ ] Không gọi chi phí/margin giả định là ROI đã xác minh.
- [ ] Khi thiếu revenue/cost, báo rõ **NO DATA** thay vì suy từ booking.
- [ ] Có tối thiểu một reviewer độc lập tính lại số và đọc narrative.
- [ ] Các phân tích thay đổi sau khi nhìn outcome được công bố là exploratory.

### E. Storytelling và hành động

- [ ] Slide chính ghi **decision, observed effect, uncertainty, guardrail, next step**.
- [ ] Cỡ mẫu và unit hiện cạnh plot; không bị chôn trong appendix.
- [ ] Trục chart không gây phóng đại hoặc cắt CI.
- [ ] Màu sắc không là phương tiện duy nhất báo trạng thái.
- [ ] Câu chữ tránh chắc chắn hóa kết quả chưa đủ evidence.
- [ ] Có evidence packet hoặc phụ lục để audit nguồn/query/version.
- [ ] Có decision owner, điều kiện phê duyệt, action owner và thời điểm kiểm lại.
- [ ] Khán giả Executive/Product/Analyst được dùng cùng số và giới hạn, chỉ khác độ sâu giải thích.
- [ ] Có đường xử lý **chưa đủ chứng cứ** thay vì ép “rollout” hoặc “fail”.
- [ ] Bước tiếp theo có thể thay đổi claim nếu quan sát mới mâu thuẫn.

### F. Đối soát chính xác số liệu học tập

- [ ] Bộ A/B có **8 hàng** từ **4 strata × 2 arms**, mỗi hàng **100 assigned users**.
- [ ] Total assignment **800**, gồm **400 A và 400 B**.
- [ ] A confirmed **110/400=27,5%**, B confirmed **124/400=31%**.
- [ ] Chênh observed **14 confirmed users**, effect **+3,5 pp**.
- [ ] Relative lift **+12,73%**, không gọi là +12,73 pp.
- [ ] SE không điều chỉnh stratum khoảng **0,03214**.
- [ ] CI Wald minh họa **[−2,8;+9,8] pp**, có cắt 0.
- [ ] Giá trị p xấp xỉ khoảng **0,28**, không kết luận equivalence.
- [ ] Support A **23/400=5,75%**, B **27/400=6,75%**, chênh **+1 pp**.
- [ ] Support CI minh họa khoảng **[−2,35;+4,35] pp**, không chứng minh safety/harm.
- [ ] App/new +7 pp, app/returning +5 pp, web/new +1 pp, web/returning +1 pp.
- [ ] App gộp A **30%**, B **36%**; web gộp A **25%**, B **26%**.
- [ ] New gộp A **17,5%**, B **21,5%**; returning A **37,5%**, B **40,5%**.
- [ ] Các con số chỉ là **dữ liệu synthetic**, không phải bằng chứng thực tế của một nền tảng.
- [ ] Kịch bản mix shift **15%→55%** là **ca độc lập**, không cộng vào 800 users.
- [ ] Kịch bản economics **1.360 đơn vị** chỉ là point-estimate sensitivity giả định, không phải ROI thật.
- [ ] Bài được đánh dấu hoàn tất **viết Knowledge STEP 4**, **chưa trải qua Content QA STEP 6**.

## Ghi nhớ

**Bằng chứng mạnh không phải bằng chứng được trình bày tự tin nhất; đó là bằng chứng đúng câu hỏi, có thể tái tạo, được kiểm chất lượng, có thiết kế so sánh hợp lệ, công bố độ bất định và cho biết phải kiểm chứng điều gì tiếp.** Trong thí nghiệm giả định **800 người dùng**, giao diện B có tỷ lệ booking xác nhận trong 7 ngày **124/400=31%**, cao hơn control A **110/400=27,5%**. Chênh quan sát **+3,5 điểm phần trăm** tương đương **+12,73% tương đối**, nhưng **khoảng Wald xấp xỉ 95% [−2,8;+9,8] pp còn bao gồm 0**; không có cơ sở để gọi B chắc chắn cải thiện. Guardrail hỗ trợ ở B **27/400=6,75%** so A **23/400=5,75%** cũng chưa đủ chứng cứ để xác nhận an toàn hay gây hại. Một bài kể chuyện tốt sẽ **đặt counts, denominator, effect, uncertainty, guardrail, source/assignment audit và giới hạn causal ngay cạnh headline**. Nó phân biệt điều **đã đo**, điều **có thể suy dưới giả định** và điều **chưa có dữ liệu**, không đổi conversion thành doanh thu hoặc scenario thành ROI. Trong **DATA_ANALYTICS**, kết luận đáng tin luôn gắn với **người ra quyết định, phép kiểm có thể bác bỏ claim, điều kiện hành động và kế hoạch đo lại** — thay vì lời tuyên bố chiến thắng chỉ từ một điểm ước lượng.








