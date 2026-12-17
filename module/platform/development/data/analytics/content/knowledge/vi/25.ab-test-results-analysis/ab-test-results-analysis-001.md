# Kiểm tra dữ liệu phân nhóm, exposure và sample ratio mismatch

> **Chương:** Đọc kết quả A/B test  
> **Học phần:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.  
> **Mục tiêu:** kiểm tra dữ liệu ngẫu nhiên hóa trước khi xem hiệu quả của biến thể; phân biệt **đủ điều kiện, được phân nhóm, thực sự exposure và đã có kết quả đầy đủ**; phát hiện **sample ratio mismatch (SRM)** theo thiết kế; đối soát khóa và trình tự sự kiện; lý giải vì sao lọc theo exposure có thể làm sai phép so sánh nhân quả; xây checklist chất lượng dữ liệu và báo cáo bằng Python hoặc R.

## 1. Đọc kết quả A/B test phải bắt đầu từ chất lượng phân nhóm

Nhóm sản phẩm muốn biết **giao diện thanh toán B** có làm tăng tỷ lệ người hoàn tất mua so với **giao diện A** không. Hệ thống đã gán ngẫu nhiên người dùng vào hai arm. Dashboard cho thấy người **có log nhìn thấy B** mua nhiều hơn người **có log nhìn thấy A**, và đội phát triển muốn công bố thử nghiệm thành công.

Nhưng trước khi so các tỷ lệ chuyển đổi, người phân tích cần trả lời:

- Có **đúng số người được gán A và B** theo tỷ lệ randomization dự kiến không?
- Một người được gán **mấy lần** và có bị gán cả A lẫn B không?
- Người được gán B có **thực thấy** B hay không? Sự kiện exposure có đầy đủ và được ghi nhận nhất quán ở hai arm không?
- Ai không có exposure log? Họ thực sự không xem giao diện hay hệ thống chỉ **không ghi được sự kiện**?
- Kết quả mua đã **đủ thời gian theo dõi** ở cả hai arm chưa?
- Dashboard đang chia theo **variant_assigned** hay **variant_exposed**? Mẫu số có vô tình loại người bỏ dở không?

**Nguyên tắc của bài:** một p-value nhỏ hoặc uplift đẹp không thể cứu một mẫu dữ liệu có lỗi phân nhóm, nhân dòng, mất log khác nhau giữa hai arm hoặc lọc sau can thiệp. Bước đầu của phân tích A/B là **kiểm toán dữ liệu và xác nhận thiết kế được thực thi đúng**.

```mermaid
flowchart TD
    A["Tập người đủ điều kiện trước can thiệp"] --> B["Assignment: A/B từ randomizer"]
    B --> C["Kiểm tra khóa, SRM, phân bổ/strata"]
    C --> D["Exposure: người có log thấy biến thể"]
    D --> E["Đối chiếu exposure rate, variant, thời gian và log thiếu"]
    E --> F["Outcome: chờ đủ cửa sổ theo dõi"]
    F --> G["Phân tích ITT theo arm ĐƯỢC GÁN"]
    G --> H["Ước lượng uplift, CI và kiểm tra guardrail"]
```

Sơ đồ không có nghĩa chỉ những người có exposure mới được đi tiếp tới phép tính ITT: **mọi người đủ điều kiện đã được phân bổ** vẫn thuộc mẫu phân tích ITT khi dữ liệu outcome được đo đầy đủ. Exposure là **bước chẩn đoán việc nhận can thiệp**, không tự động là bộ lọc mẫu.

## 2. Bốn tập dữ liệu phải được phân biệt rõ

### 2.1. Eligibility — ai lẽ ra được tham gia?

**Eligibility** là quy tắc xác định người đủ điều kiện, ví dụ “người dùng bắt đầu thanh toán lần đầu trong kỳ, không phải tài khoản thử nghiệm nội bộ và không thuộc thử nghiệm xung đột”. Quy tắc này phải được định nghĩa **trước khi biết người đó chuyển đổi hay không**.

Nếu chỉ chọn những người đã nhấp nút thanh toán sau khi xem A/B, ta đã thay đổi tập mục tiêu bằng **hành vi có thể do A/B gây ra**. Đây có thể là *selection bias*, không còn cùng câu hỏi nhân quả ban đầu.

### 2.2. Assignment — hệ thống gán A/B cho ai?

`variant_assigned` do randomizer cấp, phải có **một gán ổn định trên đúng đơn vị phân bổ**. Trong ví dụ, đơn vị là một `user_id` duy nhất; nhiều phiên của cùng người **không** được tính thành nhiều người phân bổ độc lập.

**Assignment** là nguồn dữ liệu chính để kiểm tra **SRM của ngẫu nhiên hóa** và thường là mẫu số phân tích **intention-to-treat (ITT)**.

### 2.3. Exposure — người đó có bằng chứng nhìn thấy gì?

`variant_exposed` là biến thể mà hệ thống ghi nhận đã được **hiển thị/nhận can thiệp thực tế**. Exposure có thể khác assignment:

- Người được gán B **không tải được** giao diện.
- Client mất mạng hoặc bị chặn tracking: không có log, dù người dùng có thể đã nhìn thấy B.
- Front-end dùng cache sai và hiển thị A cho người được gán B.
- Người có nhiều phiên phát sinh **nhiều exposure event**, đôi khi có cả hai biến thể.

Vì vậy cần đo riêng:

1. **Có log exposure hay không?**
2. **Log ghi biến thể nào?** Có khớp assignment?
3. **Exposure xảy ra lúc nào?** Trước hay sau timestamp kết quả?
4. **Exposure là một sự kiện, một phiên hay một người duy nhất?**

**Không có exposure log không đồng nghĩa chắc chắn không nhận can thiệp**. Phải điều tra nguồn log và cơ chế gửi sự kiện trước khi gán nguyên nhân.

### 2.4. Outcome — ai có nhãn kết quả hoàn tất?

Biến kết quả của bài là `converted_7d=1` nếu người dùng có ít nhất một đơn hoàn tất hợp lệ trong **bảy ngày từ thời điểm đủ điều kiện**, ngược lại bằng 0 **khi đã kết thúc đủ thời gian theo dõi**.

Người vừa được gán hôm qua **chưa có đơn** không thể bị coi là “không chuyển đổi trong bảy ngày” nếu dữ liệu mới chỉ có một ngày. Cần tách:

- **Outcome = 1**: có chuyển đổi trong cửa sổ theo dõi.
- **Outcome = 0**: đã đủ cửa sổ theo dõi và không chuyển đổi.
- **Outcome pending/missing**: chưa đủ thời gian hoặc nguồn dữ liệu không hoàn tất.

Nếu missing khác nhau giữa hai arm, phép so theo assignment cũng có thể lệch. **ITT không có nghĩa bỏ qua chất lượng đo outcome.**

### 2.5. Từ ngữ cần báo đúng

| Khái niệm | Câu hỏi | Mẫu số thích hợp |
|:--|:--|:--|
| **Assignment count** | Có bao nhiêu người đủ điều kiện được gán A/B? | Người đủ điều kiện có bản ghi gán hợp lệ theo thiết kế. |
| **Exposure logging rate** | Bao nhiêu người được gán arm có log exposure? | **Người được gán** arm đó. |
| **Variant-consistency rate** | Bao nhiêu người có exposure ghi đúng arm? | Phải nêu mẫu số: người có exposure, hay tất cả người được gán. |
| **Outcome completeness** | Bao nhiêu người đã có kết quả 7 ngày đáng tin? | **Người được gán**, theo cohort đủ thời gian theo dõi. |
| **ITT conversion rate** | Trong tất cả người được gán A/B, bao nhiêu người mua? | Mẫu số mục tiêu là **toàn bộ người được gán A/B**; nếu outcome thiếu, cần xử lý theo kế hoạch đã chốt, không âm thầm loại người thiếu khỏi mẫu số. |
| **Exposed-only conversion rate** | Trong người có log exposure A/B, bao nhiêu người mua? | **Người có log exposure**, là tập sau gán. |

Mẫu số khác nhau có thể tạo hai chỉ số **đúng về số học** nhưng trả lời **hai câu hỏi khác nhau**. Đừng gắn nhãn cả hai là “conversion rate của A/B” mà không nói quần thể.

## 3. Grain, khóa và thứ tự thời gian của dữ liệu

### 3.1. Một người phân bổ — nhiều sự kiện kỹ thuật

Một hệ thống có thể lưu:

- Bảng `assignment_events`: mỗi lần randomizer trả phương án.
- Bảng `exposure_events`: mỗi lần UI được hiển thị hoặc có trigger ghi nhận.
- Bảng `orders`: nhiều dòng theo đơn, trạng thái thanh toán, cập nhật hoàn tiền.

Nếu join trực tiếp ba bảng `user_id` theo kiểu nhiều–nhiều, một người có 3 exposure event và 2 đơn có thể thành **6 dòng**. Sau đó `COUNT(*)`, `SUM(converted)` hoặc `AVG(converted)` tính trên dữ liệu đã nhân dòng sẽ gây sai lệch.

**Bảng phân tích khuyến nghị:** một dòng cho **một `user_id` đủ điều kiện** trong một thử nghiệm, chứa:

| Trường | Ý nghĩa | Kiểm tra |
|:--|:--|:--|
| `experiment_id` | Mã thử nghiệm | Không trộn nhiều thí nghiệm. |
| `user_id` | Đơn vị phân bổ | Duy nhất trong experiment ở mẫu ITT. |
| `eligible_at` | Thời điểm đủ điều kiện | Không phụ thuộc kết quả sau can thiệp. |
| `assigned_at` | Thời điểm randomizer gán | Trong khoảng tuyển mẫu; hợp lệ theo thứ tự sự kiện. |
| `variant_assigned` | A hoặc B | Không trống, không có giá trị thứ ba ngoài kế hoạch. |
| `exposure_count` | Số exposure event của người đó | Có thể 0, 1 hoặc lớn hơn 1; không biến thành nhiều người. |
| `first_exposed_at` | Exposure đầu tiên có thể đối soát | So với assignment và outcome. |
| `exposed_variants` | Tập biến thể từng được ghi hiển thị | Phát hiện cross-over A↔B. |
| `exposure_matches_assignment` | Log có đúng arm được gán? | Phân biệt có log với đúng can thiệp. |
| `outcome_mature` | Đã đủ 7 ngày và dữ liệu ổn định? | Không ép pending thành 0. |
| `converted_7d` | Kết quả mua 0/1 hoặc thiếu có kiểm soát | Từ order có trạng thái hợp lệ, không đếm nhiều lần. |
| `platform_at_assignment` | Thiết bị/nền tảng trước can thiệp | Phục vụ kiểm tra phân tầng và debugging. |

Chọn **bản ghi assignment chuẩn** theo hợp đồng thử nghiệm (ví dụ lần gán đầu hợp lệ); nhưng **không được im lặng bỏ qua** các lần gán mâu thuẫn. Phải lưu số lượng người bị gán cả hai arm và điều tra nguyên nhân, vì lấy “lần mới nhất” có thể che lỗi.

### 3.2. Những quan hệ thời gian cần kiểm tra

```text
eligible_at ≤ assigned_at ≤ first_valid_exposed_at
eligible_at ≤ completed_order_at < eligible_at + 7 ngày
outcome_finalized_at ≥ eligible_at + 7 ngày
```

Đây là **quy tắc thời gian của ví dụ**, không phải hợp đồng chung cho mọi sản phẩm. Có hệ thống randomize ở bước mở ứng dụng trước eligibility, hoặc có exposure được ghi trễ do mạng; khi đó cần định nghĩa quan hệ thời gian thích hợp dựa trên log kỹ thuật. **Exposure timestamp sau outcome** có thể là log tới trễ, đồng hồ sai hoặc sự kiện hậu nghiệm; không được xem đó là exposure có trước tác động nếu chưa đối soát.

### 3.3. Kiểm tra nhất quán ở mức người

1. Đếm người duy nhất theo **assignment**, không theo số exposure event.
2. Tìm `user_id` có từ hai `variant_assigned` khác nhau.
3. Tìm exposure của cùng người có cả A và B; số crossover là **số người**, không chỉ số sự kiện.
4. Tìm exposure xảy ra trước assignment hoặc sau outcome theo hợp đồng thời gian.
5. Tìm người có đơn hợp lệ nhưng **không có exposure log** — dấu hiệu cần xem chẩn đoán tracking.
6. Phân nhóm missing theo arm, thiết bị, app version, ngày phân bổ và source để phát hiện thiếu có hệ thống.

## 4. SRM là gì và kiểm tra đúng trên đối tượng nào?

**Sample ratio mismatch (SRM)** là sự lệch bất thường giữa **số đơn vị được phân bổ thực tế** vào các arm và **tỷ lệ randomization theo kế hoạch**. Đây là kiểm tra **hệ thống phân bổ và pipeline dữ liệu**, không phải kiểm định xem B có hiệu quả.

Giả sử trong bài thử nghiệm này tỷ lệ gán **A:B = 50:50**, với `N` người đủ điều kiện đã được random:

\[
E_A=0,5N,\qquad E_B=0,5N.
\]

Kiểm định goodness-of-fit Pearson:

\[
\chi^2=\sum_{g\in\{A,B\}}
\frac{(O_g-E_g)^2}{E_g},
\]

trong đó `O_g` là **số người được gán** arm `g`, `E_g` là số kỳ vọng. Với hai arm và tỷ lệ mục tiêu cố định, dùng xấp xỉ `\chi^2` với **1 bậc tự do** nếu điều kiện về số đếm phù hợp.

Một lựa chọn khác khi tỷ lệ hai arm cố định và cần kiểm tra **chính xác** số lượng A ở `N` người là **binomial test hai phía**. Ở mẫu lớn, chi-square và binomial thường cho kết luận gần nhau; p-value không nhất thiết trùng hoàn toàn.

**Giả thuyết của SRM không phải giả thuyết hiệu quả:**

- `H_0^{\mathrm{SRM}}`: assignment tạo số đếm theo đúng tỷ lệ đã định, trong mô hình phân bổ được kiểm tra.
- `H_1^{\mathrm{SRM}}`: số đếm **không phù hợp** tỷ lệ đó.

Mức cảnh báo SRM có thể được chốt khá nghiêm, ví dụ **`p_{\mathrm{SRM}}<0,001`** trong bài, để giảm cảnh báo giả do dao động ngẫu nhiên khi cần chạy nhiều đối soát. Đây là **ngưỡng kiểm tra chất lượng**, khác `\alpha=0,05` dùng cho kiểm định KPI chính; tổ chức phải xác định mức cảnh báo phù hợp hệ thống và số lần giám sát.

### 4.1. Trường hợp phân bổ đúng 50/50

Trong nghiên cứu giả định chính, randomizer đã gán:

| Arm | Số người được gán | Số kỳ vọng 50/50 | Chênh |
|:--|--:|--:|--:|
| A | **5.000** | **5.000** | 0 |
| B | **5.000** | **5.000** | 0 |
| **Tổng** | **10.000** | **10.000** | — |

```text
χ² = (5.000−5.000)²/5.000 + (5.000−5.000)²/5.000
   = 0.
p_SRM = 1 (theo chi-square).
```

**Kết quả:** không phát hiện dấu hiệu bất thường về **tỷ lệ số người được gán** trong bảng này. Nhưng **SRM PASS không chứng minh** từng người được ngẫu nhiên hóa thật, khóa ổn định, exposure đúng, baseline cân bằng hay outcome đo đầy đủ.

### 4.2. Trường hợp SRM thất bại (bộ dữ liệu khác, không cộng gộp)

Giả sử một phiên kiểm toán kỹ thuật **độc lập** khác có **10.000 người** theo kế hoạch 50/50 nhưng assignment log cho:

| Arm | Quan sát | Kỳ vọng |
|:--|--:|--:|
| A | **5.200** | **5.000** |
| B | **4.800** | **5.000** |

```text
χ² = (5.200−5.000)²/5.000 + (4.800−5.000)²/5.000
   = 40.000/5.000 + 40.000/5.000
   = 8 + 8 = 16.

df = 1, p_SRM ≈ 0,0000633 (≈ 6,33 × 10^−5).
```

Vì `p_{\mathrm{SRM}}<0,001`, đây là **cảnh báo SRM rõ rệt** theo ngưỡng bài học. Nhóm phải điều tra **nguồn sai lệch** trước khi dùng dữ liệu này để công bố kết quả xác nhận. **Không** “sửa” bằng cách xóa 200 người khỏi A hoặc tự thêm 200 người vào B cho đẹp.

**Lưu ý:** lệch tỷ lệ assignment không tự chứng minh randomizer sai; lỗi **ghi log**, bản ghi gán bị mất, lọc sau assignment, định danh trùng hoặc eligibility áp dụng khác nhau theo arm cũng có thể tạo SRM trên dữ liệu quan sát. Cần lần ngược từ nguồn gán gốc, không chỉ nhìn dashboard.

## 5. Ví dụ xuyên suốt: assignment cân bằng, exposure lệch

Quay lại **nghiên cứu giả định chính 10.000 người**, được phân A/B 5.000/5.000. Đây là một dataset độc lập với ví dụ lỗi SRM 5.200/4.800 ở mục 4.2.

Giả định:

- Người đủ điều kiện được phân ngẫu nhiên theo `user_id`, tỷ lệ 50/50.
- Một người chỉ có **một assignment** hợp lệ.
- Sự kiện exposure trong bảng là **bằng chứng có log exposure đúng arm đã gán**; trong ví dụ không có cross-over A/B, nhưng một số người **không có log exposure**.
- Outcome chuyển đổi trong bảy ngày được xác nhận **đầy đủ cho cả 10.000 người**, kể cả người không có exposure log.
- Một người có kết quả nhị phân 0 hoặc 1; không cộng nhiều giao dịch thành nhiều người.

### 5.1. Bảng phân rã theo arm và trạng thái log exposure

| Arm được gán | Có log exposure đúng arm? | Số người | Chuyển đổi | Không chuyển đổi |
|:--|:--|--:|--:|--:|
| A | **Có** | **4.800** | **485** | **4.315** |
| A | **Không có log** | **200** | **15** | **185** |
| B | **Có** | **4.500** | **540** | **3.960** |
| B | **Không có log** | **500** | **10** | **490** |
| **Tổng** | — | **10.000** | **1.050** | **8.950** |

Đối soát:

```text
A: 4.800 + 200 = 5.000 người; 485 + 15 = 500 chuyển đổi.
B: 4.500 + 500 = 5.000 người; 540 + 10 = 550 chuyển đổi.
Tổng assignment = 10.000, tổng chuyển đổi = 1.050.
Có log exposure = 4.800 + 4.500 = 9.300.
Không có log exposure = 200 + 500 = 700.
```

**Không có log exposure không có nghĩa chắc chắn không thấy UI.** Người có thể mở giao diện nhưng thiết bị không gửi sự kiện, hoặc có trải nghiệm A/B một phần. Cột này mô tả **khả năng quan sát exposure**, không gán nguyên nhân.

### 5.2. Tỷ lệ có log exposure khác nhau giữa arm

```text
Exposure logging rate của A = 4.800/5.000 = 96%.
Exposure logging rate của B = 4.500/5.000 = 90%.

Chênh tỷ lệ có log (B − A) = 90% − 96% = −6 pp.

Không có log:
  A = 200/5.000 = 4%.
  B = 500/5.000 = 10%.
```

**Đây là cảnh báo cần điều tra**, dù SRM trên assignment **hoàn toàn đạt**. Có thể B chặn render, luồng B không bắn event, trình duyệt/phiên bản cũ dùng A không ghi chính xác hoặc nhóm người B đang dùng thiết bị khác một cách tình cờ.

Phần chênh `−6` pp là **chênh tỷ lệ có log**, **không đủ để kết luận B có tỷ lệ thực thấy thấp hơn 6 pp**, và càng không đủ để kết luận B “gây giảm conversion”.

### 5.3. Vì sao không dùng exposure log để tuyên bố SRM của randomizer?

Nếu ai đó lấy **9.300 người có exposure log** làm mẫu và so số log A/B với 50/50:

```text
Observed exposure: A = 4.800, B = 4.500, tổng 9.300.
Expected theo 50/50: A = 4.650, B = 4.650.

χ² exposure-only = (4.800−4.650)²/4.650
                  + (4.500−4.650)²/4.650
                 ≈ 9,677.
p chi-square ≈ 0,00187.
```

**Quan trọng:** đây là phép kiểm tra **cân bằng số log exposure trong tập đã bị lọc sau assignment**, **không phải SRM của phân bổ ngẫu nhiên gốc**. Nó không chứng minh randomizer sai; phần chênh có thể do **độ hoàn tất exposure khác nhau**. Nên báo riêng:

- **SRM trên assignment:** PASS ở ví dụ chính, 5.000/5.000.
- **Exposure completeness theo assignment:** **WARN**, 96% so 90%.
- **Cơ chế mất exposure:** **CHƯA XÁC ĐỊNH**, cần đối soát log, thiết bị, app version và thứ tự sự kiện.

Trong một số thiết kế *triggered experiment*, chỉ những người thỏa điều kiện **có trước phân bổ hoặc được định nghĩa đối xứng và không bị treatment ảnh hưởng** mới là mẫu được random/đủ điều kiện. Khi đó mẫu SRM hợp lệ phải theo **hợp đồng randomization thực tế**. Không tự coi mọi “người có exposure event sau gán” là một tập được random hóa.

## 6. ITT theo assignment và phân tích lọc exposure khác nhau thế nào?

### 6.1. Phân tích ITT — giữ mẫu theo gán ngẫu nhiên

Vì outcome của **cả 10.000 người** đã đầy đủ, tỷ lệ chuyển đổi theo arm được gán:

```text
A (assigned) = 500/5.000 = 10,00%.
B (assigned) = 550/5.000 = 11,00%.

Chênh ITT quan sát (B−A)
  = 11,00% − 10,00%
  = +1,00 điểm phần trăm.
```

**ITT trả lời:** “Việc **phân bổ** trải nghiệm B thay A cho người đủ điều kiện có liên quan tới chênh lệch chuyển đổi trung bình bao nhiêu trong nghiên cứu ngẫu nhiên hóa hợp lệ?”

Nếu một số người B không thực nhận B, **ITT phản ánh tác động của chính sách phân bổ B trong điều kiện thực thi đã xảy ra**, bao gồm vấn đề tuân thủ, thay vì tác động của một giao diện B hoàn hảo trong điều kiện tưởng tượng.

### 6.2. Exposed-only — chênh giữa người có log

Nếu dashboard **chỉ giữ người có exposure log**, số liệu trở thành:

```text
A có log exposure: 485/4.800 ≈ 10,1042%.
B có log exposure: 540/4.500 = 12,0000%.

Chênh exposed-only (B−A)
  ≈ 12,0000% − 10,1042%
  ≈ +1,8958 điểm phần trăm.
```

**So sánh:**

| Cách tính | Tỷ lệ A | Tỷ lệ B | Chênh B−A | Ý nghĩa |
|:--|--:|--:|--:|:--|
| **ITT theo assignment** | **10,00%** | **11,00%** | **+1,00 pp** | So sánh theo gán ngẫu nhiên, không lọc theo log exposure. |
| **Chỉ có exposure log** | **10,10%** | **12,00%** | **+1,90 pp** | Mô tả nhóm có log, **không tự giữ bảo đảm randomization**. |

Hai cách tính trả lời **hai câu hỏi khác nhau**. Không thể nói “B tăng gần gấp đôi hiệu quả khi phân tích chính xác hơn trên exposed” chỉ vì uplift từ +1 pp thành +1,90 pp. Việc lọc theo exposure **sau phân bổ** có thể chọn các nhóm khác nhau về mức quan tâm mua, thiết bị, kết nối mạng và khả năng ghi log.

### 6.3. Người không có exposure log vẫn có chuyển đổi

```text
A không có exposure log: 15/200 = 7,50% chuyển đổi.
B không có exposure log: 10/500 = 2,00% chuyển đổi.
```

Sự khác biệt này minh họa **nguy cơ selection hoặc lỗi log**. Nó không chứng minh người “không exposure” thực sự không nhìn thấy UI, cũng không chứng minh B làm những người đó ít mua hơn.

**Khi nào xét phân tích theo người thực nhận (*per-protocol/as-treated*)?** Chỉ khi estimand, giả định về tuân thủ/selection, kế hoạch phân tích và phương pháp nhân quả phù hợp được nêu rõ. Một phép lọc exposure đơn giản **không tự là tác động nhân quả của thực nhận B**.

## 7. Sau khi dữ liệu đạt chất lượng, mới đọc hiệu quả và độ bất định

Theo dataset chính, giả sử ngẫu nhiên hóa, theo dõi và đo lường outcome **đã được xác minh** là phù hợp; dù vậy, chênh lệch exposure logging vẫn cần điều tra trước khi đưa ra kết luận rollout.

### 7.1. Một phép tính minh họa trên ITT

Gọi `p_A=500/5000=0,10`, `p_B=550/5000=0,11`. Chênh quan sát `\hat\Delta=0,01`.

Sai số chuẩn **không gộp** của hai tỷ lệ độc lập:

\[
SE(\hat\Delta)=
\sqrt{\frac{\hat p_A(1-\hat p_A)}{n_A}
+\frac{\hat p_B(1-\hat p_B)}{n_B}}.
\]

```text
SE = sqrt(0,10×0,90/5.000 + 0,11×0,89/5.000)
   = sqrt(0,00003758)
   ≈ 0,006130 = 0,6130 pp.

CI Wald hai phía 95%:
  0,01 ± 1,96×0,006130
  ≈ [−0,00202; +0,02202]
  ≈ [−0,20; +2,20] pp.
```

Với kiểm định hai tỷ lệ hai phía `H_0:p_A=p_B`, tỷ lệ gộp:

```text
p_pool = (500+550)/(5.000+5.000) = 0,105.
SE_H0 = sqrt(0,105×0,895×(1/5.000+1/5.000))
      ≈ 0,006131.
z = (0,11−0,10)/0,006131 ≈ 1,631.
p hai phía ≈ 0,103.
```

Nếu đã chốt `\alpha=0,05`, **không bác bỏ `H_0`** trong phép kiểm định minh họa; CI hai phía cũng chứa 0. Không được kết luận A và B “tương đương” hoặc “không có tác động”. Cỡ mẫu, phương pháp, mục tiêu kinh doanh và dữ liệu đo cần được đánh giá trước khi quyết định.

**Đặc biệt:** phép tính thống kê này chỉ là **bước sau điều kiện dữ liệu**. Nếu exposure logging lệch do B hoạt động lỗi, chính lỗi vận hành có thể là một phần của trải nghiệm được phân B. Nếu lệch vì pipeline mất dữ liệu outcome ở arm B, phân tích ITT có thể đã sai — cần xác định cơ chế lỗi trước khi dùng CI/p-value.

### 7.2. Một thứ tự báo cáo nên tuân thủ

1. **Assignment & SRM:** số người gán A/B, kỳ vọng và kết quả kiểm tra.
2. **Exposure:** tỷ lệ có log, khớp arm, cross-over, thời điểm và lỗi tracking.
3. **Outcome:** tỷ lệ dữ liệu đã chín/mất, nguồn server, khử trùng và thời hạn quan sát.
4. **Primary ITT:** tỷ lệ theo nhóm gán, chênh, CI và p-value theo kế hoạch.
5. **Guardrail:** lỗi thanh toán, mất giao dịch, độ trễ, hoàn tiền và tác động bất lợi.
6. **Kết luận:** có đủ bằng chứng, chất lượng dữ liệu và ý nghĩa kinh doanh để mở rộng hay không.

Nếu bước **1–3** có lỗi nghiêm trọng, kết luận nên ở trạng thái **cần điều tra/chưa thể tin cậy**, chứ không lấy một p-value đẹp ở bước 4 để che vấn đề.

## 8. Python/pandas: kiểm tra assignment, exposure và SRM

Đoạn code tạo chính xác **bốn dòng tổng hợp** của dataset chính và **một trường hợp SRM lỗi độc lập**. Dữ liệu cố ý ở dạng bảng tổng hợp nhóm, không phải sự kiện thật. Người học cần chạy bằng môi trường có `pandas`, `numpy` và `scipy`; **mã chưa được thực thi trong quá trình viết bài**.

```python
import numpy as np
import pandas as pd
from math import isclose, sqrt
from scipy.stats import chisquare, binomtest, norm

# Một dòng cho arm được GÁN x trạng thái CÓ LOG EXPOSURE.
# Đây là dữ liệu tổng hợp: không đếm mỗi dòng như một người.
data = pd.DataFrame(
    [
        ("A", True, 4800, 485),
        ("A", False, 200, 15),
        ("B", True, 4500, 540),
        ("B", False, 500, 10),
    ],
    columns=["variant_assigned", "exposure_logged", "n", "converted"],
)

assert not data.duplicated(
    ["variant_assigned", "exposure_logged"]
).any()
assert data["n"].gt(0).all()
assert data["converted"].between(0, data["n"]).all()
assert int(data["n"].sum()) == 10_000
assert int(data["converted"].sum()) == 1_050

# 1. Kiểm tra assignment SRM từ CẢ tập đã random, không lọc exposure.
assignment = data.groupby(
    "variant_assigned"
)[["n", "converted"]].sum().reindex(["A", "B"])

assert assignment["n"].tolist() == [5000, 5000]
assert assignment["converted"].tolist() == [500, 550]

observed = assignment["n"].to_numpy()
expected_prob = np.array([0.5, 0.5])
expected = observed.sum() * expected_prob
srm = chisquare(f_obs=observed, f_exp=expected)
assert isclose(float(srm.statistic), 0.0)
assert isclose(float(srm.pvalue), 1.0)

# Binomial exact test có thể hữu ích cho thiết kế hai arm cố định.
srm_exact = binomtest(
    k=int(observed[0]), n=int(observed.sum()),
    p=0.5, alternative="two-sided"
)
assert isclose(float(srm_exact.pvalue), 1.0)

# 2. Kiểm tra completeness của exposure theo arm ĐƯỢC GÁN.
exposed = (
    data[data["exposure_logged"]]
    .set_index("variant_assigned")[["n", "converted"]]
    .reindex(["A", "B"])
)
not_logged = (
    data[~data["exposure_logged"]]
    .set_index("variant_assigned")[["n", "converted"]]
    .reindex(["A", "B"])
)
exposure_rate = exposed["n"] / assignment["n"]
assert np.allclose(exposure_rate.to_numpy(), [0.96, 0.90])
assert np.allclose(
    (1 - exposure_rate).to_numpy(), [0.04, 0.10]
)
assert int(not_logged["n"].sum()) == 700
assert int(not_logged["converted"].sum()) == 25

# 3. Tính chênh lệch ITT. Chỉ khi outcome 7 ngày của toàn bộ
# 10.000 người đã hợp lệ mới dùng mẫu số assignment này.
itt_rate = assignment["converted"] / assignment["n"]
itt_lift = float(itt_rate["B"] - itt_rate["A"])
assert np.allclose(itt_rate.to_numpy(), [0.10, 0.11])
assert isclose(itt_lift, 0.01)

# 4. Chênh exposed-only CHỈ LÀ MÔ TẢ trên tập có log.
exposed_rate = exposed["converted"] / exposed["n"]
exposed_only_lift = float(exposed_rate["B"] - exposed_rate["A"])
assert isclose(exposed_rate["A"], 485/4800)
assert isclose(exposed_rate["B"], 0.12)
assert isclose(exposed_only_lift, 0.01895833333333333)
assert exposed_only_lift > itt_lift

# 5. Nếu kiểm tra tỷ lệ 50/50 TRÊN EXPOSURE-ONLY,
# kết quả KHÔNG PHẢI SRM randomization.
obs_exposure = exposed["n"].to_numpy()
expected_exposure = obs_exposure.sum() * expected_prob
exposure_balance = chisquare(
    f_obs=obs_exposure, f_exp=expected_exposure
)
assert isclose(
    exposure_balance.statistic, 9.6774193548,
    rel_tol=1e-6
)
assert 0.0018 < exposure_balance.pvalue < 0.0020

# 6. Thử nghiệm chất lượng kỹ thuật KHÁC: assignment thực 5200/4800.
# KHÔNG cộng vào số liệu 10.000 người phía trên.
bad_assignment = np.array([5200, 4800])
bad_expected = np.array([5000, 5000])
bad_srm = chisquare(
    f_obs=bad_assignment, f_exp=bad_expected
)
assert isclose(float(bad_srm.statistic), 16.0)
assert 0.00006 < bad_srm.pvalue < 0.00007
srm_alert_threshold = 0.001   # Tiêu chuẩn QA của bài học.
assert bad_srm.pvalue < srm_alert_threshold

# 7. Kiểm định hiệu quả ITT là bước SAU kiểm tra dữ liệu.
p_a, p_b = itt_rate.loc["A"], itt_rate.loc["B"]
n_a, n_b = assignment.loc["A", "n"], assignment.loc["B", "n"]
se = sqrt(p_a*(1-p_a)/n_a + p_b*(1-p_b)/n_b)
ci_wald = (
    itt_lift - norm.ppf(0.975)*se,
    itt_lift + norm.ppf(0.975)*se,
)
p_pool = assignment["converted"].sum()/assignment["n"].sum()
se_h0 = sqrt(p_pool*(1-p_pool)*(1/n_a + 1/n_b))
z = itt_lift/se_h0
p_two = 2*norm.sf(abs(z))
assert 1.62 < z < 1.64
assert 0.102 < p_two < 0.104
assert -0.0021 < ci_wald[0] < -0.0019
assert 0.0219 < ci_wald[1] < 0.0221

print("Assignment counts, SRM:", observed, srm)
print("Exposure logging rate:", exposure_rate.to_dict())
print("Exposed-only chi-square — không gọi là SRM assignment:",
      exposure_balance)
print("ITT uplift:", f"{100*itt_lift:.2f} pp")
print("Exposed-only difference:",
      f"{100*exposed_only_lift:.2f} pp")
print("ITT CI 95% (pp):", np.array(ci_wald)*100)
print("ITT p hai phía:", p_two)
print("SRM lỗi độc lập:", bad_srm)
```

### 8.1. Kết quả mã nên được hiểu thế nào?

| Kiểm tra | Kết quả theo ví dụ | Cách hành động |
|:--|:--|:--|
| **Assignment count** | A=5.000, B=5.000 | Đạt kỳ vọng 50/50, nhưng vẫn đối soát raw log và khóa. |
| **SRM trên assignment** | `\chi^2=0, p=1` | **PASS** theo ngưỡng cảnh báo của bài. |
| **Exposure logging rate** | A=96%, B=90% | **WARN**: chênh −6 pp, cần điều tra. |
| **Chênh ITT** | **+1,00 pp** | Phân tích chính theo assignment nếu outcome đủ và thiết kế hợp lệ. |
| **Chênh exposed-only** | **+1,90 pp** | Chỉ mô tả; không tự thay ITT. |
| **Tình huống SRM lỗi riêng** | `\chi^2=16, p≈0,0000633` | **BLOCK** kết luận xác nhận đến khi hiểu nguyên nhân. |

**Không chạy `chisquare` trên từng dòng sự kiện exposure thô** nếu một người có nhiều log: số sự kiện không phải số người được random. Phải khử trùng về **đơn vị phân bổ** rồi mới tính tỷ lệ.

## 9. Python/pandas: kiểm tra khóa người và log trùng ở dữ liệu sự kiện

Bảng tổng hợp ở mục 8 đủ để học số học, nhưng hệ thống thực cần kiểm tra **dữ liệu sự kiện thô**. Ví dụ mã dưới đây chỉ là một **mẫu kiểm toán logic**, không thay bộ 10.000 người đã cho. Nó tạo một tập nhỏ **sáu assignment event giả định** để phát hiện người được gán mâu thuẫn:

```python
import pandas as pd

assignment_events = pd.DataFrame(
    [
        ("U01", "A", "2026-11-01 09:00:00"),
        ("U01", "A", "2026-11-01 09:03:00"),  # log lặp cùng arm
        ("U02", "B", "2026-11-01 09:05:00"),
        ("U03", "A", "2026-11-01 09:07:00"),
        ("U03", "B", "2026-11-01 09:12:00"),  # VI PHẠM gán ổn định
        ("U04", "B", "2026-11-01 09:15:00"),
    ],
    columns=["user_id", "variant_assigned", "assigned_at"],
)
assignment_events["assigned_at"] = pd.to_datetime(
    assignment_events["assigned_at"], utc=True
)

raw_events = len(assignment_events)
unique_users = assignment_events["user_id"].nunique()
distinct_variants = (
    assignment_events.groupby("user_id")["variant_assigned"]
    .nunique()
)
conflicting_users = distinct_variants[distinct_variants > 1].index.tolist()
assert raw_events == 6
assert unique_users == 4
assert conflicting_users == ["U03"]

# Bảng sau chỉ để NHÌN tình trạng, chưa được coi là tập sạch.
first_assignment = (
    assignment_events.sort_values(["user_id", "assigned_at"])
    .drop_duplicates("user_id", keep="first")
)
assert first_assignment["user_id"].is_unique

print("Sự kiện assignment:", raw_events)
print("Người duy nhất:", unique_users)
print("Người bị đổi arm:", conflicting_users)
print("Assignment đầu tiên:\n", first_assignment)

# Không dùng first_assignment làm dữ liệu sản xuất
# trước khi điều tra nguyên nhân U03 bị gán cả A và B.
```

**Hai kiểm tra khác nhau:**

- **Log lặp cùng arm:** `U01` được ghi A hai lần, cần dedup theo hợp đồng nhưng chưa chứng minh treatment bị nhiễm chéo.
- **Assignment mâu thuẫn:** `U03` được gán cả A và B, phải xác định lỗi randomizer, định danh hoặc dữ liệu. Chỉ giữ dòng đầu rồi quên lỗi sẽ tạo một dataset “trông có vẻ hợp lệ” nhưng có thể bỏ sót vấn đề thiết kế.

Với exposure event, cũng cần gom **tập biến thể đã thấy theo mỗi người** và thời điểm đầu/cuối, thay vì lấy một `exposure_variant` bất kỳ từ join nhiều–nhiều. Kiểm tra số người có log ở cả A và B, exposure trước assignment, exposure sau outcome, và người mua **không có log exposure**.

## 10. R cơ bản: đối chiếu SRM và phân tích theo assignment

Đoạn R dưới dùng **base R**, dữ liệu tổng hợp giống ví dụ chính, không cần truy cập hệ thống thật:

```r
df <- data.frame(
  arm = c("A", "A", "B", "B"),
  exposure_logged = c(TRUE, FALSE, TRUE, FALSE),
  n = c(4800, 200, 4500, 500),
  converted = c(485, 15, 540, 10)
)
stopifnot(
  sum(df$n) == 10000,
  sum(df$converted) == 1050,
  all(df$n > 0),
  all(df$converted <= df$n)
)

# 1. Tổng theo ASSIGNED arm.
arm_n <- tapply(df$n, df$arm, sum)
arm_x <- tapply(df$converted, df$arm, sum)
stopifnot(
  identical(as.numeric(arm_n), c(5000, 5000)),
  identical(as.numeric(arm_x), c(500, 550))
)

srm <- chisq.test(x = arm_n, p = c(0.5, 0.5))
stopifnot(
  abs(unname(srm$statistic)) < 1e-12,
  abs(srm$p.value - 1) < 1e-12
)

# 2. Exposure logging theo arm được gán.
logged <- subset(df, exposure_logged)
exposed_n <- setNames(logged$n, logged$arm)
exposed_x <- setNames(logged$converted, logged$arm)
exposure_rate <- exposed_n / arm_n
stopifnot(
  abs(exposure_rate["A"] - 0.96) < 1e-12,
  abs(exposure_rate["B"] - 0.90) < 1e-12
)

# 3. Chênh ITT và chênh chỉ exposed.
itt_rate <- arm_x / arm_n
exposed_rate <- exposed_x / exposed_n
itt_diff <- itt_rate["B"] - itt_rate["A"]
exposed_diff <- exposed_rate["B"] - exposed_rate["A"]
stopifnot(
  abs(itt_diff - 0.01) < 1e-12,
  abs(exposed_diff - 0.01895833333333333) < 1e-12
)

# 4. CI Wald và kiểm định hai tỷ lệ (không hiệu chỉnh liên tục).
se <- sqrt(
  itt_rate["A"]*(1-itt_rate["A"])/arm_n["A"] +
  itt_rate["B"]*(1-itt_rate["B"])/arm_n["B"]
)
ci <- c(itt_diff - qnorm(0.975)*se,
        itt_diff + qnorm(0.975)*se)

p_pool <- sum(arm_x)/sum(arm_n)
se_h0 <- sqrt(p_pool*(1-p_pool) *
              (1/arm_n["A"]+1/arm_n["B"]))
z <- itt_diff/se_h0
p_two <- 2*pnorm(-abs(z))
stopifnot(
  z > 1.62, z < 1.64,
  p_two > 0.102, p_two < 0.104,
  ci[1] < 0, ci[2] > 0
)

# 5. Tình huống khác: 5200/4800 assignment dưới 50/50.
bad_srm <- chisq.test(c(A=5200, B=4800), p=c(0.5, 0.5))
stopifnot(
  abs(unname(bad_srm$statistic) - 16) < 1e-12,
  bad_srm$p.value < 0.001
)

cat("Assignment SRM p:", srm$p.value, "\n")
cat("Exposure logging rate:", exposure_rate, "\n")
cat("ITT uplift pp:", 100*itt_diff, "\n")
cat("Exposed-only difference pp:", 100*exposed_diff, "\n")
cat("ITT CI Wald pp:", 100*ci, "\n")
cat("ITT p hai phía:", p_two, "\n")
cat("SRM lỗi (bộ khác):", bad_srm$p.value, "\n")
```

**Quan trọng:** `chisq.test(x=...)` trên **vector hai arm** ở đây là phép goodness-of-fit, không phải phép kiểm định tỷ lệ chuyển đổi A/B. Mã kiểm định KPI nằm riêng ở phần `p_two`. Đừng nhầm `p_{\mathrm{SRM}}` với p-value của uplift.

## 11. Điều tra khi SRM hoặc exposure bất thường

Khi xuất hiện cảnh báo, hãy phân biệt **sự cố ở giai đoạn nào**. Một bảng triệu dòng không giúp trả lời nếu không lần theo đường đi của một đơn vị phân bổ.

| Biểu hiện | Khả năng cần kiểm tra | Nguồn đối soát | Hành động phù hợp |
|:--|:--|:--|:--|
| **Assignment SRM** trên dữ liệu gốc | Randomizer sai trọng số, seed/hash, quota, eligibility không nhất quán. | Log randomizer, lịch cấu hình, phiên bản SDK, thời điểm gán. | **Tạm dừng kết luận xác nhận**, xác định tập ảnh hưởng và nguyên nhân. |
| **SRM chỉ trên bảng phân tích** | Join nhân dòng, lọc outcome, mất assignment log theo arm. | Assignment raw so với bảng sau ETL, counts qua từng bước. | Sửa pipeline có version và tái tính từ gốc, không tự cân số. |
| Assignment PASS nhưng **exposure B thấp** | B lỗi render, logging khác biệt, thiết bị không tương thích. | Client/server exposure, crash, latency, app version, platform. | Kiểm tra nguyên nhân; giữ ITT làm góc nhìn chính nếu outcome hợp lệ. |
| Nhiều người có **hai assignment** | Định danh đổi, reset cookie, xung đột thí nghiệm. | ID mapping, assignment history, randomization service. | Đếm số người/cross-over và đánh giá tính hợp lệ của thiết kế. |
| Exposure **trước assignment** | Log trễ, clock skew, sai timezone, join nhầm experiment. | Event time vs ingest time, server clock. | Xác minh thời gian nguồn, không tự ép thứ tự để che lỗi. |
| Conversion có nhưng không có exposure | Log mất hoặc exposure không phải điều kiện cần mua. | Order server, gateway, exposure client. | Phân biệt **không ghi nhận** với **không nhìn thấy**. |
| Outcome pending tập trung ở B | Delay, pipeline hoặc theo dõi không đủ. | Maturity/cohort, trạng thái đơn theo arm. | Chờ đủ cửa sổ/khắc phục đo; báo missing riêng, phân tích độ nhạy. |
| SRM chỉ ở một thiết bị hoặc quốc gia | Routing, biến thể SDK, randomization phân tầng, lọc theo nền tảng. | Tỷ lệ mục tiêu **theo strata**, pre-treatment covariates. | Đối soát kế hoạch gán từng nhóm và phân tích đúng đơn vị. |

### 11.1. Trình tự tìm lỗi thực tế

1. **Ghi nhận cảnh báo** và lưu bản snapshot không chỉnh sửa.
2. Xác nhận **đúng experiment_id, thời gian tuyển và cohort đủ điều kiện**.
3. Đếm từ **randomization source of truth** trước bất kỳ join exposure/outcome nào.
4. Kiểm tra **đúng tổng số đơn vị duy nhất**, số bản ghi lặp và số đơn vị có cả hai arm.
5. So counts qua từng bước ETL: raw → chuẩn hóa ID → eligibility → assignment → exposure → outcome.
6. Cắt theo **ngày gán, platform, app version, vùng, source** là những biến phù hợp có trước can thiệp.
7. Phân biệt **lỗi phân bổ thật**, **lỗi tracking**, **lỗi join/lọc**, hoặc **dao động ngẫu nhiên**.
8. Ghi **mức độ ảnh hưởng và phiên bản xử lý**, chạy lại audit. Không xóa các dấu vết ban đầu.

**Một “bản sửa” có thể làm mọi chỉ số trông bình thường nhưng vẫn sai:** ví dụ bỏ các người không có exposure ở B cho mẫu số cân bằng, hoặc đổi điều kiện đủ mẫu sau khi thấy chuyển đổi. Mọi quy tắc sửa cần có căn cứ kỹ thuật và kiểm tra không phụ thuộc outcome.

## 12. SRM khi tỷ lệ phân bổ không bằng nhau, nhiều arm hoặc có phân tầng

### 12.1. Phân bổ 70/30 không được kiểm bằng 50/50

Giả sử thử nghiệm **khác** lên kế hoạch 70% A, 30% B trên 10.000 người:

```text
Số kỳ vọng đúng: E_A=7.000, E_B=3.000.

Nếu quan sát A=7.000, B=3.000:
  χ² theo kỳ vọng 70/30 = 0, p=1.

So cùng số đếm ấy với 50/50 sẽ đưa ra “SRM”
giả do dùng sai tỷ lệ mục tiêu.
```

Tỷ lệ dùng trong kiểm tra phải là **tỷ lệ randomizer thực sự được thiết kế để áp dụng cho tập đang kiểm toán**, không lấy mặc định 50/50 từ một thử nghiệm trước.

### 12.2. Nhiều arm

Với `K` arm có xác suất mục tiêu `q_1,\ldots,q_K` (tổng bằng 1), kiểm tra:

\[
E_k=Nq_k,\qquad
\chi^2=\sum_{k=1}^K\frac{(O_k-E_k)^2}{E_k}.
\]

Thường dùng xấp xỉ `\chi^2` với **`K-1` bậc tự do** nếu thiết kế phù hợp và kỳ vọng mỗi ô đủ lớn. Cỡ đếm kỳ vọng quá nhỏ hoặc ràng buộc quota đặc biệt có thể cần kiểm định chính xác/mô phỏng theo đúng cơ chế randomization.

### 12.3. Phân tầng và tỷ lệ thay đổi theo thời gian

Nếu randomizer đặt tỷ lệ khác nhau theo vùng/thiết bị hoặc từng giai đoạn, phải xác định:

\[
E_g=\sum_s N_s q_{g\mid s}.
\]

Trong đó `N_s` là số người đủ điều kiện thuộc tầng `s` và `q_{g\mid s}` là xác suất gán arm `g` **theo kế hoạch của tầng**. Cần kiểm tra từng tầng/từng giai đoạn theo thiết kế thay vì so toàn tập với một tỷ lệ bịa ra.

**Ví dụ:** nếu trong tháng đầu dùng 50/50 và tháng sau dùng 90/10, số đếm toàn kỳ không nên bị kiểm như một cohort duy nhất 50/50. Gộp thời gian còn có thể che lỗi ở một giai đoạn dù tổng toàn kỳ trông cân bằng.

Nếu thiết kế **phân bổ quota cố định chính xác** hoặc random theo **cụm**, phương sai số đếm assignment khác random Bernoulli độc lập theo người; phép SRM thích hợp phải phản ánh **cơ chế phân bổ thực**, không coi mỗi người là một phép Bernoulli độc lập nếu họ được gán chung cụm.

### 12.4. Cẩn trọng khi kiểm tra SRM ở nhiều phân khúc

Xem SRM trên 50 nền tảng × vùng × ngày có thể phát sinh cảnh báo nhỏ do thử rất nhiều lần. Điều này không có nghĩa được bỏ qua một lỗi thật; nhóm cần định nghĩa:

- **Điểm kiểm tra chính** trên tập assignment theo thiết kế;
- **Nhóm chẩn đoán** dựa trên cơ chế phát sinh lỗi;
- Ngưỡng cảnh báo và mức ưu tiên theo cỡ mẫu/ảnh hưởng;
- Cách kiểm soát nhiều so sánh hoặc xác minh kỹ thuật bổ sung khi cần.

Đừng chỉ trình bày phân khúc có p-value SRM nhỏ nhất mà bỏ những nhóm khác. Đồng thời, **một tỷ lệ toàn tập đúng không đảm bảo randomizer không có lỗi ở một phân khúc quan trọng**.

## 13. Exposure không bằng điều kiện chọn mẫu nhân quả

### 13.1. Vì sao lọc exposure sau phân nhóm có thể gây selection bias?

Giả sử khả năng có log exposure phụ thuộc **mức hoạt động của người dùng**. Người tích cực vừa dễ xem trang, vừa dễ mua; hoặc B gây độ trễ khiến một số người thoát trước khi ghi log. Khi đó:

```mermaid
flowchart LR
    T["T: variant_assigned"] --> E["E: có exposure log"]
    U["U: mức hoạt động / mạng / thiết bị"] --> E
    U --> Y["Y: mua hàng"]
    T --> Y
```

Nếu chỉ giữ `E=1`, ta điều kiện hóa lên một biến **sau phân bổ** chịu ảnh hưởng từ T và U. Điều đó có thể làm nhóm A và B được giữ lại **không còn so sánh được như khi randomization ban đầu**. Lọc theo exposure một cách thiếu cơ sở có nguy cơ **collider/selection bias**.

**Không phải mọi phân tích exposure đều vô giá trị.** Có thể dùng exposure để:

- Đo **compliance/implementation health**;
- Chẩn đoán nguyên nhân SRM ở funnel;
- Lập giả thuyết trải nghiệm nào không tải được;
- Làm phân tích khám phá có nhãn, hoặc phân tích nhân quả về **tác động thực nhận** theo phương pháp phù hợp.

Nhưng **không được gọi exposed-only lift là ITT**. Nếu chỉ số tác động dựa trên những người có trigger được xác định **độc lập và trước phân bổ**, thiết kế có thể hợp lệ với một estimand giới hạn; phải chứng minh đúng cơ chế, không suy từ tên event “exposure”.

### 13.2. Crossover và noncompliance không phải một lỗi đếm đơn giản

Nếu người được gán A nhìn thấy B, cần phân biệt:

- **Không tuân thủ can thiệp (noncompliance)**: assignment hợp lệ nhưng người dùng không nhận đúng phương án.
- **Contamination/crossover**: người dùng thấy cả hai phương án, ví dụ giữa hai phiên hoặc thiết bị.
- **Instrumentation error**: log exposed_variant sai hoặc không có, dù thực tế UI đúng.

Các tình huống có thể ảnh hưởng khác nhau tới **ước lượng ITT và khả năng vận hành**. Không tự loại những người đó khỏi arm; phải ghi số lượng, đối soát pipeline và quyết định có cần phân tích bổ sung hay không.

## 14. Báo cáo kết quả kiểm toán trước khi công bố uplift

Một báo cáo A/B nên có một bảng **dữ liệu trước**, rồi mới đến **hiệu quả sau**. Ví dụ trên dataset 10.000 người:

| Chặng | Chỉ số | A | B | Nhận định |
|:--|:--|--:|--:|:--|
| **Assignment** | Người được gán | **5.000** | **5.000** | SRM assignment PASS, chi-square p=1. |
| Exposure | Có log đúng arm | **4.800** | **4.500** | **WARN:** completeness 96% so 90%. |
| Exposure | Không có log | **200** | **500** | Cần tìm nguyên nhân, không tự gọi “không thấy UI”. |
| Outcome | Người có nhãn 7 ngày hoàn tất | **5.000** | **5.000** | Đủ theo giả định dữ liệu học tập. |
| Outcome | Chuyển đổi theo assignment | **500** | **550** | Tử số ITT, không phụ thuộc số exposure log. |
| **ITT KPI** | Conversion rate | **10,00%** | **11,00%** | Chênh B−A **+1,00 pp**. |
| **ITT KPI** | CI Wald 95% của chênh | — | — | **[−0,20; +2,20] pp**; p hai phía ≈0,103. |

### 14.1. Một đoạn kết luận có thể gửi người ra quyết định

> Trên **10.000 người dùng giả định** được phân ngẫu nhiên 50/50, số người được gán A/B cân bằng (5.000/5.000), không thấy dấu hiệu SRM ở mức assignment. Tuy nhiên, tỷ lệ có **log exposure đúng arm** của B chỉ 90%, thấp hơn A 96%; cần đối soát tracking/hiển thị trước khi kết luận triển khai. Theo phân tích **intention-to-treat**, chuyển đổi B là 11% và A là 10%, chênh **+1,00 điểm phần trăm**, CI Wald 95% xấp xỉ **[−0,20; +2,20] pp**, p hai phía khoảng **0,103**. Chênh **+1,90 pp** nếu chỉ nhìn người có exposure log là mô tả trên tập đã lọc và **không thay thế** ước lượng ITT. Hiện chưa đủ bằng chứng để khẳng định B cải thiện ở mức 5% theo kiểm định hai phía, đồng thời còn cảnh báo exposure cần xử lý.

Với dữ liệu thật, báo cáo còn cần **kết quả guardrail, thời điểm chốt, phiên bản giao diện, trạng thái xử lý lỗi và tác động kinh doanh**. Không tuyên bố “không có tác động” chỉ vì `p>0,05`; một khoảng còn chứa cả giảm nhỏ và tăng đáng kể không chứng minh hai biến thể tương đương.

### 14.2. Khi nào phải giữ kết quả ở trạng thái chưa thể kết luận?

- SRM nghiêm trọng trên assignment **chưa xác định nguyên nhân**;
- Có nhiều assignment mâu thuẫn hoặc dữ liệu bị nhân dòng **chưa sửa có căn cứ**;
- Outcome thiếu hoặc đến muộn khác nhau theo arm, **chưa có phân tích thích hợp**;
- Một phần lớn B không nhận đúng trải nghiệm nhưng đội ngũ không biết do UI hay do tracking;
- Việc chọn mẫu theo exposure sau phân bổ đang được dùng làm **KPI xác nhận duy nhất**;
- Thử nghiệm thay đổi tỷ lệ randomization/thiết kế giữa kỳ nhưng số đếm chưa được tính lại đúng cấu hình.

**Không phải cứ phát hiện cảnh báo là phải vứt toàn bộ thử nghiệm.** Quyết định giữ, sửa, tiếp tục hay chạy lại phụ thuộc nguyên nhân, mức ảnh hưởng và khả năng phục hồi dữ liệu **không dựa trên outcome**. Điều không được làm là che cảnh báo rồi báo kết quả xác nhận như chưa có vấn đề.

## 15. Bài tập tự kiểm tra

**Tình huống A — Một nghiên cứu mới, độc lập với ví dụ 10.000 người:** nền tảng đăng ký tài khoản phân ngẫu nhiên **6.000 người**, tỷ lệ A:B dự kiến **50:50**, theo `user_id`. Mỗi người có kết quả đăng ký trong bảy ngày được chốt đầy đủ. Dữ liệu tổng hợp:

| Arm được gán | Có log exposure đúng arm? | Số người | Số đăng ký |
|:--|:--|--:|--:|
| A | Có | **2.850** | **235** |
| A | Không có log | **150** | **5** |
| B | Có | **2.700** | **265** |
| B | Không có log | **300** | **5** |

**Yêu cầu tình huống A:**

1. Tính số người được gán A và B. Có **assignment SRM** theo số đếm không?
2. Tính **exposure logging rate** của mỗi arm và chênh B−A.
3. Tính tỷ lệ đăng ký **ITT** theo arm được gán và chênh B−A (điểm phần trăm).
4. Nếu chỉ lọc người có exposure log, tỷ lệ đăng ký mỗi arm và chênh khác ITT ra sao? Có được gọi là tác động nhân quả theo ngẫu nhiên hóa không?
5. Giải thích vì sao việc có đăng ký trong nhóm **không có exposure log** là thông tin cần điều tra.

**Tình huống B — Một kiểm toán kỹ thuật riêng, không cộng vào A:** randomizer kỳ vọng 50/50 trên **6.000 người**, nhưng dữ liệu assignment nguồn báo A=**3.200**, B=**2.800**. Dùng kiểm tra chi-square với `df=1` và ngưỡng cảnh báo `p_{\mathrm{SRM}}<0,001`.

**Yêu cầu tình huống B:**

6. Tính `E_A,E_B`, thống kê `\chi^2` và kết luận có cần mở điều tra SRM không.
7. Nêu **ba nguồn lỗi** có thể gây SRM này và **hai hành động sai** không nên làm chỉ để cho tỷ lệ A/B trở lại 50/50.
8. Nếu nhóm muốn dùng exposed-only làm KPI chính ở lần thử nghiệm tới, cần điều kiện thiết kế nào để tránh việc lọc một biến sau treatment?

### 15.1. Đáp án tự đối chiếu — tình huống A

**1. Assignment:**

```text
A = 2.850 + 150 = 3.000.
B = 2.700 + 300 = 3.000.
Tổng N=6.000, kỳ vọng 3.000/arm.
χ² = 0, p_SRM = 1.
⇒ Không phát hiện SRM trên assignment theo tỷ lệ 50/50.
```

**2. Exposure logging:**

```text
A = 2.850/3.000 = 95%.
B = 2.700/3.000 = 90%.
B−A = −5 điểm phần trăm.
```

**3. ITT:**

```text
A đăng ký = 235 + 5 = 240.
B đăng ký = 265 + 5 = 270.

Tỷ lệ A = 240/3.000 = 8%.
Tỷ lệ B = 270/3.000 = 9%.
Chênh ITT (B−A) = +1 điểm phần trăm.
```

**4. Exposed-only:**

```text
A có log: 235/2.850 ≈ 8,2456%.
B có log: 265/2.700 ≈ 9,8148%.
Chênh exposed-only ≈ +1,5692 điểm phần trăm.
```

Giá trị exposed-only **khác** ITT +1 pp, vì mẫu số và tập người đã thay đổi sau phân bổ. Không tự gọi chênh +1,57 pp là tác động nhân quả của ngẫu nhiên hóa; cần kiểm tra exposure được xác định thế nào và điều kiện chọn mẫu có chịu tác động của B/A hay không.

**5. Đăng ký ở người không có exposure log:** A vẫn có **5/150**, B có **5/300** đăng ký, nên có thể có **thiếu tracking, khác nguồn ghi nhận, exposure trước đó chưa đối soát hoặc một con đường đăng ký không đòi hỏi exposure event**. Không tự suy diễn “người không thấy giao diện vẫn mua vì lý do X” khi chưa có bằng chứng.

### 15.2. Đáp án tự đối chiếu — tình huống B

**6. SRM:**

```text
Kỳ vọng A = kỳ vọng B = 6.000×0,5 = 3.000.

χ² = (3.200−3.000)²/3.000
   + (2.800−3.000)²/3.000
   = 40.000/3.000 + 40.000/3.000
   ≈ 26,6667.

df=1, p_SRM ≈ 2,42 × 10^−7.
⇒ p<0,001; phải điều tra SRM theo ngưỡng đã chốt.
```

**7. Ba nguyên nhân có thể:** randomizer đang cấu hình sai trọng số; pipeline mất assignment log của một arm; eligibility/ETL lọc người sau assignment theo arm; hoặc cùng người bị nhân dòng ở một arm. **Hai hành động sai:** xóa bớt người của A chỉ để cân 50/50; thêm bản ghi B không tồn tại hoặc đổi arm thủ công nhằm đạt kỳ vọng. Cần đối soát nguồn gán và pipeline, lưu snapshot gốc và tài liệu hóa sửa lỗi.

**8. Thiết kế lần tới:** nếu có *triggered analysis*, tập được đưa vào thử nghiệm cần được xác định bằng **điều kiện có trước randomization** hoặc một cơ chế trigger được chứng minh **không chịu ảnh hưởng khác nhau bởi A/B** và được chốt trước, cùng định nghĩa estimand, phương pháp randomization/đo lường hợp lệ. Nếu exposure là biến **sau treatment**, không thể lọc giản đơn rồi tự nhận bảo đảm nhân quả; dùng ITT làm phân tích xác nhận hoặc phương pháp nhân quả xử lý tuân thủ với giả định riêng.

### 15.3. Python ngắn để tự kiểm tra bài tập

```python
from scipy.stats import chisquare

# Tình huống A, chỉ các số đếm đã cho.
assigned_A, assigned_B = 2850+150, 2700+300
conv_A, conv_B = 235+5, 265+5

assert (assigned_A, assigned_B) == (3000, 3000)
assert chisquare([assigned_A, assigned_B], [3000, 3000]).pvalue == 1
assert abs(2850/assigned_A - 0.95) < 1e-12
assert abs(2700/assigned_B - 0.90) < 1e-12

itt_lift = conv_B/assigned_B - conv_A/assigned_A
exposed_lift = 265/2700 - 235/2850
assert abs(itt_lift - 0.01) < 1e-12
assert abs(exposed_lift - 0.01569200779727095) < 1e-12

# Tình huống B, KHÔNG cộng vào A.
bad = chisquare([3200, 2800], [3000, 3000])
assert abs(bad.statistic - 26.666666666666668) < 1e-8
assert bad.pvalue < 0.001

print("ITT lift A:", f"{100*itt_lift:.2f} pp")
print("Exposed-only A:", f"{100*exposed_lift:.2f} pp")
print("SRM B:", bad.statistic, bad.pvalue)
```

## 16. Checklist trước khi đọc uplift và ra quyết định

- [ ] Đã xác định **experiment_id, cohort đủ điều kiện, đơn vị ngẫu nhiên hóa, tỷ lệ mục tiêu theo arm và theo giai đoạn/tầng**.
- [ ] Đã chốt **grain một người/đơn vị được phân bổ**, khử trùng sự kiện và ghi lại mọi assignment mâu thuẫn.
- [ ] Đã kiểm tra **assignment count và SRM từ source of truth**, không lấy số exposure event làm số phân ngẫu nhiên.
- [ ] Đã biết ngưỡng cảnh báo `p_{\mathrm{SRM}}` và **không nhầm** với p-value kiểm định hiệu quả.
- [ ] Đã xác nhận không có **lệch phân bổ nghiêm trọng chưa điều tra**; nếu có thì giữ kết luận ở trạng thái chưa xác nhận.
- [ ] Đã báo **exposure logging rate theo arm được gán**, số người không có log và tỷ lệ log sai biến thể.
- [ ] Đã kiểm tra **crossover, exposure trễ/trước assignment, mất log theo app version, thiết bị và thời gian**.
- [ ] Đã kiểm tra **outcome có đủ cửa sổ theo dõi**, dữ liệu server, đơn hoàn tất và missing theo arm.
- [ ] Đã phân tích **ITT theo assignment** và không dùng lọc exposed-only làm tác động nhân quả chính một cách tùy tiện.
- [ ] Đã tách **cảnh báo chất lượng, chẩn đoán exposure và kiểm định KPI** thành các phần riêng.
- [ ] Đã báo **mẫu số, ước lượng điểm, CI, p-value, guardrail và ý nghĩa kinh doanh** theo thiết kế đã chốt.
- [ ] Đã lưu **raw snapshot, điều kiện lọc, phiên bản randomizer/ETL, lịch điều tra, mã và kết luận QA** để tái chạy.

**Ghi nhớ:** Trong A/B test, **assignment là nguồn đánh giá phân bổ ngẫu nhiên**, **exposure là bằng chứng việc hiển thị/nhận can thiệp**, còn **outcome là kết quả phải được đo đủ thời gian**. SRM cần được kiểm trên **đơn vị được gán theo đúng tỷ lệ kế hoạch**; exposure thấp hoặc mất log khác nhau giữa các arm là **cảnh báo riêng** và không được tự biến thành phép SRM của randomizer. Một phân tích DATA_ANALYTICS đáng tin chỉ công bố kết luận về tác động sau khi đã **đối soát khóa, mẫu số, exposure, SRM và tính hoàn tất của outcome**, rồi diễn giải uplift, độ bất định và rủi ro quyết định theo đúng thiết kế.
