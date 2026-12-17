# Mức ý nghĩa, p-value và các cách diễn giải sai thường gặp

> **Nguyên tắc cốt lõi:** `p-value` là xác suất, **giả sử giả thuyết không và các giả định của phép kiểm định đúng**, quan sát được một thống kê kiểm định ít nhất cực đoan như đã thấy theo quy tắc kiểm định đã chọn. `p-value` **không phải** xác suất giả thuyết không đúng, không phải kích thước hiệu ứng và không phải xác suất quyết định triển khai sẽ thành công. **Mức ý nghĩa** `\alpha` là ngưỡng kiểm soát rủi ro bác bỏ nhầm giả thuyết không theo thiết kế kiểm định; nó nên được xác định **trước khi xem kết quả**.

Trong chương **Kiểm định giả thuyết cơ bản** của module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu: dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đề xuất khuyến nghị có căn cứ. Bài học này tập trung vào ba việc thường bị nhầm lẫn: **mức ý nghĩa**, **p-value** và **kết luận thực sự được phép rút ra** từ một phép kiểm định.

**Sau bài học, bạn có thể:**

1. Chuyển một câu hỏi kinh doanh thành `H_0`, `H_1`, tham số, đơn vị quan sát và phép kiểm định có lý do.
2. Đọc đúng `p-value`, `\alpha`, lỗi loại I, lỗi loại II và **power**.
3. Giải thích tại sao `p < 0,05` không chứng minh tác động quan trọng, còn `p > 0,05` không chứng minh không có tác động.
4. Nhận diện chọn lọc kết quả, kiểm định nhiều lần, dừng sớm, kiểm định một phía chọn sau và sai đơn vị độc lập.
5. Tính ví dụ kiểm định **hai tỷ lệ chuyển đổi** bằng công thức, Python và R; đặt kết quả bên cạnh **chênh lệch thực tế** và **khoảng tin cậy**.
6. Trình bày một kết luận có ích cho người quyết định sản phẩm mà không khẳng định nhân quả quá mức.

## 1. Bắt đầu từ quyết định kinh doanh

Giả sử một ứng dụng cho thuê muốn kiểm tra liệu **quy trình đặt chỗ mới** có làm thay đổi tỷ lệ hoàn tất đặt chỗ so với quy trình hiện tại. Nhóm sản phẩm hỏi:

> “Chúng ta có đủ bằng chứng để cân nhắc triển khai giao diện mới không? Nếu có khác biệt, khác biệt đó **lớn đến mức nào**, có đáp ứng lợi ích kinh tế và guardrail không?”

Trước khi chạy một hàm thống kê, cần xác định hợp đồng đo lường:

| Thành phần | Định nghĩa trong ví dụ |
|---|---|
| **Đơn vị được gán thử nghiệm** | Một `user_id` đủ điều kiện; mỗi người chỉ thuộc một nhóm. |
| **Nhóm** | `control` (giao diện cũ), `treatment` (giao diện mới). |
| **Biến kết quả** | `converted` = 1 nếu hoàn tất ít nhất một đặt chỗ hợp lệ trong cửa sổ 7 ngày kể từ mốc được gán; ngược lại bằng 0. |
| **Mẫu số** | Số người đủ điều kiện đã được gán nhóm theo quy tắc đo lường; không dùng số phiên hoặc số sự kiện làm số người. |
| **Tham số** | `p_C` và `p_T`: xác suất chuyển đổi trong hai nhóm/quần thể mục tiêu theo thiết kế. |
| **Hiệu ứng cần báo** | `\Delta=p_T-p_C`, đơn vị **điểm phần trăm** khi nhân 100. |
| **Giả thuyết không** | `H_0:\Delta=0`: hai tỷ lệ quần thể bằng nhau. |
| **Giả thuyết đối** | `H_1:\Delta\ne0`: hai tỷ lệ khác nhau, **hai phía**. |
| **Mức ý nghĩa** | `\alpha=0,05`, chọn trước khi xem kết quả thử nghiệm. |
| **Ngưỡng kinh doanh** | Giả sử tăng ít nhất **+3 điểm phần trăm** mới đáng cân nhắc triển khai, sau khi tính chi phí và guardrail. Đây là ngưỡng minh họa, **không** phải hệ quả của `\alpha=0,05`. |

Tất cả dữ liệu trong bài đều là **giả định để học**, không phải dữ liệu doanh nghiệp thật. Kết quả kiểm định giả định chỉ có ý nghĩa suy luận khi cách phân nhóm, ghi nhận chuyển đổi, cửa sổ theo dõi và các giả định được bảo đảm. Bài **không** tự chứng minh rằng một thay đổi giao diện gây ra hiệu ứng.

### Câu hỏi trước khi tính p-value

- Một người có thể tạo nhiều lượt truy cập hay đặt chỗ? Nếu có, **grain** phân tích vẫn là người được gán ngẫu nhiên hay không?
- Hai nhóm có được **gán ngẫu nhiên** trước khi phát sinh kết quả không, hay người dùng tự chọn giao diện?
- Hai nhóm có được theo dõi **đủ cùng một cửa sổ 7 ngày** và cùng định nghĩa chuyển đổi không?
- Có thay đổi đồng thời về giá, quảng cáo, nguồn cung, thiết bị hoặc thời điểm ra mắt không?
- Chỉ số chính, phép kiểm định một/hai phía và thời điểm chốt dữ liệu đã được ghi trước chưa?

Nếu các yếu tố này không rõ, `p-value` có thể được máy tính tính chính xác nhưng vẫn **không trả lời câu hỏi kinh doanh**.

## 2. Giả thuyết không, giả thuyết đối và thống kê kiểm định

**Giả thuyết không** (*null hypothesis*, `H_0`) là mô hình/giá trị làm điểm tham chiếu cho phép kiểm định. **Giả thuyết đối** (*alternative hypothesis*, `H_1`) mô tả sự khác biệt muốn có khả năng phát hiện.

Trong ví dụ tỷ lệ:

\[
H_0:p_T-p_C=0,\qquad H_1:p_T-p_C\ne0.
\]

Ta lấy mẫu, tính tỷ lệ quan sát `\hat p_C,\hat p_T` và một **thống kê kiểm định** (ví dụ z). Dưới `H_0` và các giả định, thống kê ấy có phân phối tham chiếu. P-value được tính từ mức cực đoan của giá trị thống kê quan sát theo **hướng/phạm vi `H_1` đã quy định**.

### Một phía hay hai phía?

| Cách kiểm định | Giả thuyết đối | Câu hỏi được kiểm tra | Lưu ý |
|---|---|---|---|
| **Hai phía** | `H_1:\Delta\ne0` | Có khác biệt theo **bất kỳ hướng nào**? | Phù hợp khi cả tăng và giảm đều quan trọng. |
| **Một phía hướng tăng** | `H_1:\Delta>0` | Có bằng chứng về **tăng** theo hướng đã chọn? | Phải chọn trước khi nhìn dữ liệu; một hiệu ứng giảm có thể rất quan trọng với an toàn sản phẩm. |
| **Một phía hướng giảm** | `H_1:\Delta<0` | Có bằng chứng về **giảm**? | Không được đảo hướng vì mẫu vừa cho ra dấu ngược kỳ vọng. |

Với cùng thống kê z dương và phân phối tham chiếu đối xứng, p-value một phía hướng tăng có thể xấp xỉ **một nửa** p-value hai phía. **Không** được nhìn dấu kết quả trước rồi chọn một phía để biến `p > 0,05` thành `p < 0,05`.

**Cần phân biệt:** `H_0:\Delta=0` là một giả thuyết kiểm định. Nó không tự mô tả một “thế giới không có bất kỳ nhiễu nào”; mô hình `H_0` vẫn bao gồm biến thiên ngẫu nhiên giữa các mẫu.

## 3. P-value thật sự là gì?

Một diễn giải kỹ thuật cho kiểm định hai phía dựa trên thống kê `T`:

\[
p
=P_{H_0}\!\left(|T|\geq|T_{\mathrm{obs}}|\right),
\]

nếu thống kê và phân phối tham chiếu đối xứng phù hợp với định nghĩa này. **Công thức tổng quát** là xác suất, dưới `H_0` và các giả định, thu được **thống kê ít nhất cực đoan như quan sát theo quy tắc kiểm định**. Với thống kê không đối xứng hoặc kiểm định chính xác, tập “cực đoan” có thể được quy định khác; không áp máy móc dấu giá trị tuyệt đối.

Ví dụ, nếu `p=0,074` cho kiểm định hai phía:

> “**Giả sử** tỷ lệ chuyển đổi quần thể của hai nhóm thật sự bằng nhau, thiết kế lấy mẫu và kiểm định đang dùng đúng, thì xác suất thu được một chênh lệch/thống kê kiểm định **ít nhất cực đoan như dữ liệu vừa thấy** theo quy tắc hai phía xấp xỉ **7,4%**.”

### P-value không phải điều gì?

- **Không phải** xác suất `H_0` đúng: `P(H_0\mid\text{dữ liệu})`.
- **Không phải** xác suất `H_1` đúng, hay xác suất thay đổi sản phẩm có tác dụng.
- **Không phải** xác suất dữ liệu “chỉ do ngẫu nhiên” hoặc “không do ngẫu nhiên”.
- **Không phải** độ lớn chênh lệch: `p=0,01` không có nghĩa cải thiện 1%.
- **Không phải** xác suất nghiên cứu sẽ lặp lại được hay xác suất kết luận triển khai đúng.
- **Không phải** thước đo trực tiếp về chất lượng dữ liệu, tính đại diện hoặc tính nhân quả.

P-value là **một xác suất có điều kiện theo giả thuyết và mô hình**, không phải bằng chứng đứng một mình. Một thống kê có `p` nhỏ có thể do dữ liệu rất nhiều, do hiệu ứng thật, do sai mô hình, do thiên lệch chọn lọc hoặc do cách phân tích đã được điều chỉnh sau khi thấy dữ liệu.

## 4. Mức ý nghĩa alpha và hai loại sai lầm

**Mức ý nghĩa** `\alpha` là rủi ro **lỗi loại I** tối đa/danh nghĩa mà phương pháp kiểm định được thiết kế kiểm soát **khi `H_0` đúng và các giả định phù hợp**.

Ví dụ chọn `\alpha=0,05` nghĩa là: nếu `H_0` đúng và ta **lặp toàn bộ quy trình thử nghiệm/kiểm định như đã định trước**, xác suất bác bỏ nhầm `H_0` của phép kiểm định có thể được kiểm soát ở khoảng hoặc không quá 5% (tùy phép kiểm định và tính rời rạc). Đây là **tần suất dài hạn của hành vi ra quyết định**, không phải xác suất “kết luận được công bố này sai là 5%”.

### Ma trận quyết định thống kê

| Thực trạng quần thể | **Bác bỏ `H_0`** | **Không bác bỏ `H_0`** |
|---|---|---|
| **`H_0` đúng** | **Lỗi loại I** (*false positive*): tuyên bố có khác biệt khi hai tỷ lệ quần thể thực sự bằng nhau. Xác suất được kiểm soát theo `\alpha`. | Quyết định kiểm định đúng về việc không bác bỏ `H_0`. |
| **`H_0` sai, tại một hiệu ứng cụ thể** | Phát hiện được khác biệt. Xác suất là **power** của phép kiểm định tại hiệu ứng đó. | **Lỗi loại II** (*false negative*): không phát hiện khác biệt. Xác suất ký hiệu `\beta` tại hiệu ứng đó. |

\[
\mathrm{Power}=1-\beta.
\]

**Alpha và beta trả lời câu hỏi khác nhau:**

- `\alpha`: trong những thế giới mà `H_0` đúng, bao lâu ta **báo động nhầm**?
- `\beta`: trong những thế giới có một **hiệu ứng cụ thể** khác 0, bao lâu ta **không phát hiện được**?
- **Power**: với hiệu ứng cụ thể, cỡ mẫu, độ biến thiên và thiết kế đã nêu, bao lâu quy trình kiểm định **bác bỏ `H_0`**?

Lỗi loại II và power **phụ thuộc độ lớn hiệu ứng cần phát hiện**, không có một giá trị cố định chung cho mọi `H_1`. Nếu tác động thật cực nhỏ, một mẫu vừa phải có thể khó phát hiện; nếu tác động lớn, cùng mẫu đó có thể có power cao.

### Ngưỡng 0,05 có phải quy luật tự nhiên?

**Không.** 0,05 là lựa chọn quy ước phổ biến, không phải ranh giới định tính sắc nét giữa “có tác động” và “không có tác động”. Với những quyết định có hậu quả lớn, nhóm phân tích có thể chọn mức `\alpha` khác theo chính sách và chi phí các loại sai lầm, có điều chỉnh khi kiểm định nhiều kết quả.

Quan trọng nhất là **chọn trước và nói rõ**. Không nên đổi `\alpha=0,05` thành 0,10 sau khi thấy `p=0,074` chỉ để tuyên bố “đã có ý nghĩa”.

## 5. Ví dụ tính tay: tỷ lệ chuyển đổi 20% so với 30%

Bộ dữ liệu minh họa có **240 người dùng độc lập theo giả định**, 120 trong mỗi nhóm:

| Nhóm | Người dùng đủ điều kiện | Đã chuyển đổi | Không chuyển đổi | Tỷ lệ |
|---|---:|---:|---:|---:|
| Control | 120 | 24 | 96 | **20%** |
| Treatment | 120 | 36 | 84 | **30%** |
| Tổng | **240** | **60** | **180** | **25%** |

### 5.1. Kích thước hiệu ứng quan sát

\[
\hat p_C=\frac{24}{120}=0{,}20,\qquad
\hat p_T=\frac{36}{120}=0{,}30.
\]

\[
\widehat{\Delta}=\hat p_T-\hat p_C
=0{,}10=\boxed{+10\ \text{điểm phần trăm}}.
\]

Mức tăng **tương đối** so với control là:

\[
\frac{0{,}30-0{,}20}{0{,}20}=0{,}50=+50\%.
\]

**Không nói “tăng 10%” khi muốn diễn đạt chênh lệch 10 điểm phần trăm.** Và +50% tương đối không phải xác suất `H_1` đúng.

### 5.2. Kiểm định z hai tỷ lệ: giả sử `H_0` đúng

Dùng kiểm định hai phía với `H_0:p_T=p_C`. Khi giả định một xác suất chung, ước lượng **tỷ lệ gộp** là:

\[
\hat p_{\mathrm{pool}}
=\frac{24+36}{120+120}
=\frac{60}{240}=0{,}25.
\]

**Sai số chuẩn dưới `H_0`** cho chênh lệch tỷ lệ, khi hai nhóm độc lập và xấp xỉ mẫu lớn thích hợp:

\[
SE_0=\sqrt{
\hat p_{\mathrm{pool}}(1-\hat p_{\mathrm{pool}})
\left(\frac1{n_T}+\frac1{n_C}\right)
}.
\]

Thay số:

\[
SE_0=\sqrt{0{,}25(0{,}75)
\left(\frac1{120}+\frac1{120}\right)}
=\sqrt{0{,}003125}
\approx0{,}05590.
\]

Thống kê z:

\[
z=\frac{\hat p_T-\hat p_C}{SE_0}
=\frac{0{,}10}{0{,}05590}
\approx1{,}789.
\]

Với kiểm định hai phía chuẩn xấp xỉ:

\[
p=2P(Z\geq|1{,}789|)
\approx\boxed{0{,}0736}.
\]

**Diễn giải tại mức `\alpha=0,05`:** `0,0736>0,05` nên **không bác bỏ `H_0`** theo phép kiểm định đã chọn. Điều đó **không** có nghĩa hai tỷ lệ bằng nhau, treatment vô tác dụng hoặc xác suất treatment có hiệu quả chỉ là 7,36%.

### 5.3. Báo độ bất định của hiệu ứng, không chỉ p

Một **khoảng Wald xấp xỉ** minh họa cho chênh lệch hai tỷ lệ dùng **SE không gộp**:

\[
\widehat{SE}(\widehat{\Delta})=
\sqrt{\frac{0{,}3(0{,}7)}{120}
+\frac{0{,}2(0{,}8)}{120}}
=\sqrt{0{,}0030833}
\approx0{,}05553.
\]

\[
CI_{\mathrm{Wald},95\%}
\approx0{,}10\pm1{,}96(0{,}05553)
\approx\boxed{[-0{,}0088;\ 0{,}2088]},
\]

tức khoảng **−0,9 đến +20,9 điểm phần trăm**. Đây là khoảng **ước lượng cho chênh lệch**, không phải dự đoán cho từng người.

Khoảng còn chứa 0, hiệu ứng nhỏ hơn ngưỡng kinh doanh **+3 điểm phần trăm**, thậm chí cả hiệu ứng bất lợi. Vì vậy, dữ liệu **chưa đủ chính xác để khẳng định** mức tăng vượt +3 điểm phần trăm.

**Lưu ý phương pháp:** P-value ở mục 5.2 đến từ **kiểm định z dùng phương sai gộp theo `H_0`**, còn CI này là **Wald không gộp** để minh họa cách đọc hiệu ứng và độ bất định. Hai thủ tục **không phải cùng một phép đảo kiểm định**, nên không được coi quan hệ giữa p-value và CI này là đồng nhất chính xác trong mọi bộ dữ liệu. Với báo cáo thật, nên chọn phương pháp CI cho chênh lệch phù hợp, nhất quán với thiết kế và mức độ tin cậy yêu cầu (ví dụ score/Newcombe khi thích hợp).

### 5.4. Kết luận có trách nhiệm

> “Trong **240 người dùng giả định**, tỷ lệ chuyển đổi quan sát của treatment là **30% (36/120)**, so với **20% (24/120)** ở control, chênh lệch **+10 điểm phần trăm**. Với kiểm định hai phía z hai tỷ lệ không hiệu chỉnh liên tục, `p≈0,074`; tại `\alpha=0,05`, **chưa bác bỏ giả thuyết hai tỷ lệ bằng nhau**. Khoảng Wald minh họa cho chênh lệch còn rộng khoảng **−0,9 đến +20,9 điểm phần trăm**. Cần thêm bằng chứng và kiểm tra thiết kế, độ đầy đủ dữ liệu, guardrail trước khi quyết định triển khai.”

## 6. Vì sao p-value thay đổi khi tăng cỡ mẫu?

Giả sử một **kịch bản thứ hai độc lập** có cùng tỷ lệ quan sát 20% và 30%, nhưng **200 người mỗi nhóm**. Đây không phải bổ sung người dùng vào mẫu trước mà là một ví dụ riêng với cỡ mẫu khác:

| Nhóm | Người dùng | Chuyển đổi | Tỷ lệ |
|---|---:|---:|---:|
| Control | 200 | 40 | **20%** |
| Treatment | 200 | 60 | **30%** |

Chênh lệch quan sát vẫn **+10 điểm phần trăm**, nhưng phương sai của ước lượng thấp hơn:

\[
\hat p_{\mathrm{pool}}=0{,}25,\quad
SE_0=\sqrt{0{,}25(0{,}75)
\left(\frac1{200}+\frac1{200}\right)}
=\sqrt{0{,}001875}\approx0{,}04330.
\]

\[
z=\frac{0{,}10}{0{,}04330}\approx2{,}309,\qquad
p_{\mathrm{hai\ phía}}\approx\boxed{0{,}0209}.
\]

| Kịch bản | Chênh lệch quan sát | p-value hai phía | Quyết định ở `\alpha=0,05` |
|---|---:|---:|---|
| **120 người/nhóm** | +10 điểm phần trăm | **≈0,0736** | Không bác bỏ `H_0`. |
| **200 người/nhóm** | +10 điểm phần trăm | **≈0,0209** | Bác bỏ `H_0` theo kiểm định. |

**Cùng hiệu ứng quan sát không có nghĩa cùng p-value.** Khi tăng thông tin độc lập và giữ tỷ lệ tương tự, chênh lệch có thể nổi bật hơn so với độ biến thiên lấy mẫu dưới `H_0`.

### Nhưng có “ý nghĩa thống kê” đã đủ để triển khai chưa?

Trong kịch bản 200 người/nhóm, dùng Wald không gộp để minh họa:

\[
SE_{\Delta}=\sqrt{\frac{0{,}3(0{,}7)}{200}
+\frac{0{,}2(0{,}8)}{200}}
=\sqrt{0{,}00185}\approx0{,}04301.
\]

\[
CI_{\mathrm{Wald},95\%}
\approx0{,}10\pm1{,}96(0{,}04301)
\approx[0{,}0157;\ 0{,}1843].
\]

Khoảng xấp xỉ **+1,6 đến +18,4 điểm phần trăm** **không chứa 0**, nhưng vẫn chứa các hiệu ứng **nhỏ hơn ngưỡng kinh doanh +3 điểm phần trăm**. Vì vậy:

- Kết quả **có ý nghĩa thống kê** theo kiểm định hai phía `\alpha=0,05` đã đặt.
- Dữ liệu **chưa chứng minh chắc chắn** hiệu ứng thực **đạt hoặc vượt +3 điểm phần trăm** theo mức suy luận này.
- Không được suy rằng xác suất triển khai thành công là **97,91%** từ `1-p`.
- Nếu mẫu bị thiên lệch, đơn vị quan sát sai hoặc thay đổi đồng thời, p nhỏ **không chữa** những vấn đề đó.

**Ý nghĩa thống kê**, **độ lớn hiệu ứng** và **giá trị triển khai** là ba điều phải đánh giá riêng.

## 7. Các cách diễn giải sai thường gặp

| Câu nói dễ gặp | Vì sao sai? | Cách nói đúng hơn |
|---|---|---|
| “`p=0,03` nghĩa là chỉ 3% khả năng `H_0` đúng.” | P-value không phải xác suất hậu nghiệm của giả thuyết. | “Nếu `H_0` và giả định đúng, dữ liệu/thống kê ít nhất cực đoan như quan sát có p-value 0,03 theo phép thử này.” |
| “`p=0,03` nghĩa là hiệu ứng do ngẫu nhiên với xác suất 3%.” | Không có đối tượng xác suất được định nghĩa như vậy; cần phân biệt cơ chế, thiết kế và điều kiện dưới `H_0`. | Mô tả p-value dưới giả thuyết không, không gán xác suất cho nguyên nhân. |
| “`p<0,05` chứng minh `H_1` đúng.” | Mọi phép kiểm định có lỗi loại I; sai mô hình/thiên lệch có thể làm p sai. | “Bác bỏ `H_0` theo mức ý nghĩa và giả định đã định.” |
| “`p>0,05` nghĩa là hai nhóm bằng nhau.” | Không bác bỏ không phải chấp nhận/khẳng định `H_0`. | “Chưa đủ bằng chứng bác bỏ `H_0`; xem CI và power.” |
| “`p=0,049` là có tác động, `p=0,051` là không có.” | Hai số gần nhau không biểu thị thay đổi định tính đột ngột của bằng chứng. | Báo p chính xác, hiệu ứng và CI; không chia thế giới thành hai nhãn tuyệt đối. |
| “`p=0,001` nghĩa là hiệu ứng rất lớn.” | Mẫu lớn có thể phát hiện chênh lệch rất nhỏ. | Báo đơn vị và kích thước hiệu ứng riêng. |
| “`p=0,20` nghĩa là không có gì đáng nghiên cứu.” | Có thể cỡ mẫu nhỏ, phép đo nhiễu hoặc CI rộng. | Cân nhắc độ bất định, dữ liệu và mức hiệu ứng quan trọng. |
| “`\alpha=0,05` nghĩa là 95% kết luận bác bỏ là đúng.” | Alpha là xác suất lỗi loại I **khi `H_0` đúng**, không phải false discovery probability trong các kết luận đã chọn. | Nêu tần suất loại I dưới `H_0` và thiết kế. |
| “CI 95% nghĩa là 95% khả năng tham số nằm trong khoảng đã tính.” | Không phải diễn giải frequentist chuẩn sau khi đã quan sát khoảng. | Diễn giải mức bao phủ dài hạn của phương pháp khi giả định đúng. |
| “Hai CI của control và treatment có chồng lấn nên chênh lệch không đáng kể.” | Quy tắc chồng lấn CI riêng không tương đương kiểm định/CI của **hiệu số**. | Ước lượng trực tiếp `\Delta` và CI của nó. |
| “`p<0,05` nên chắc chắn nên triển khai.” | Không xét mức lợi ích, chi phí, guardrail, nhân quả hoặc tính đại diện. | So hiệu ứng và CI với ngưỡng kinh doanh đã xác định trước. |
| “Đổi sang kiểm định một phía sau khi thấy treatment tốt lên là hợp lệ.” | Lựa chọn phía sau nhìn dữ liệu thay đổi quy trình suy luận và mức lỗi. | Định trước phía kiểm định, nêu rõ lý do nghiệp vụ. |
| “Thử đến khi p nhỏ rồi dừng vẫn giữ `\alpha=0,05`.” | Dừng thích ứng với kết quả có thể làm tăng false positives. | Lập kế hoạch thử nghiệm tuần tự hoặc thời điểm chốt cố định. |
| “Đã điều chỉnh hồi quy nên đây là tác động nhân quả.” | Hồi quy không tự loại bỏ confounding chưa đo hoặc selection bias. | Chỉ suy nhân quả khi thiết kế và giả định nhận diện phù hợp. |
| “Một phần mềm cho p-value thì dữ liệu chắc chắn hợp lệ.” | Kiểm định số học không kiểm tra định nghĩa KPI, khóa, phân nhóm, thiếu dữ liệu. | Thực hiện kiểm tra chất lượng và thiết kế trước. |

P-value càng nhỏ **có thể** biểu thị dữ liệu càng không phù hợp với mô hình `H_0` theo một thống kê cụ thể, nhưng không phải “điểm chất lượng” so được vô điều kiện giữa các bài toán có cỡ mẫu, giả định, phép kiểm định và cách chọn chỉ số khác nhau.

## 8. Alpha, power và tính toán cỡ mẫu

Nếu mục tiêu triển khai đòi hỏi ít nhất **+3 điểm phần trăm**, nhóm phân tích cần xác định **mức hiệu ứng tối thiểu quan trọng** (*minimum effect of interest*) và ước lượng cỡ mẫu để có power mong muốn khi hiệu ứng đó là thật.

Các đầu vào thông dụng cho kế hoạch gồm:

- **Tỷ lệ nền** dự kiến của control (ví dụ 20%) và tỷ lệ treatment trong kịch bản cần phát hiện.
- **Mức ý nghĩa `\alpha`**, kiểm định một hay hai phía, và quy tắc cho nhiều metric nếu có.
- **Power mục tiêu**, thường được chọn theo rủi ro bỏ sót hiệu ứng có ý nghĩa.
- **Tỷ lệ phân bổ** số người giữa control và treatment.
- **Đơn vị gán nhóm** và tương quan nội cụm nếu gán theo khách, chủ nhà, thành phố hoặc phiên.
- **Mất dữ liệu, không tuân thủ nhóm và thời gian theo dõi**, thay đổi theo kỳ hoặc tỷ lệ chuyển đổi hiếm.

Không có một “cỡ mẫu chuẩn” đúng cho mọi sản phẩm. Cỡ mẫu cần được tính theo **estimand, phương pháp và thiết kế**, không dựa vào quy tắc rằng “mỗi nhóm 100 người là đủ”.

**Trade-off:** Giữ mọi yếu tố khác tương đương, chọn `\alpha` nhỏ hơn làm khó bác bỏ `H_0`, thường tăng nguy cơ bỏ sót hiệu ứng nếu không tăng `n`; tăng `n` giúp phát hiện những hiệu ứng nhỏ hơn nhưng vẫn không sửa **bias** hoặc thiết kế sai.

### Một kết quả không có ý nghĩa thống kê có thể do thiếu power

Trong mẫu **120 người/nhóm**, chênh lệch quan sát +10 điểm phần trăm nhưng `p≈0,074`. Nếu kết quả không vượt ngưỡng, ta **không được** nói “giao diện mới không có tác dụng”; khoảng chênh lệch còn phù hợp với nhiều giá trị, kể cả tác động âm hoặc dương đáng kể.

Muốn kết luận **tương đương** hoặc **không kém hơn**, cần xác định từ trước **biên tương đương/non-inferiority**, thiết kế kiểm định hoặc CI tương ứng. “Không bác bỏ `H_0:\Delta=0`” **không** thay thế một thử nghiệm tương đương.

## 9. Nhiều phép kiểm định: vì sao dễ xuất hiện p nhỏ?

Giả sử một nhóm thử **20 metric không liên quan** và dưới giả định mỗi phép kiểm định đều có `H_0` đúng, mỗi phép có rủi ro loại I đúng `5%`, **và 20 phép thử độc lập**. Xác suất xuất hiện ít nhất một false positive là:

\[
P(\text{ít nhất một lỗi loại I})
=1-(1-0{,}05)^{20}
=1-0{,}95^{20}
\approx\boxed{64{,}2\%}.
\]

**Chỉ số 64,2% là ví dụ có điều kiện độc lập.** Trong thực tế, metric có thể tương quan, kiểm định có thể bảo thủ và một số `H_0` có thể sai; không được dùng 64,2% như tỷ lệ false positive thực tế của mọi dashboard. Điều chắc chắn cần nhớ là **thử nhiều giả thuyết rồi chỉ báo kết quả thuận lợi** có thể làm các tuyên bố sau chọn không giữ ý nghĩa `\alpha=0,05` như một phép kiểm định đơn được định trước.

### Giảm rủi ro như thế nào?

1. **Khóa metric chính và `H_1` trước khi xem kết quả.** Phân biệt phân tích **xác nhận** và phân tích **khám phá**.
2. **Báo đầy đủ các kiểm tra quan trọng**, không chỉ p-value nhỏ nhất.
3. Khi có nhiều giả thuyết xác nhận, chọn phương pháp kiểm soát **family-wise error rate** (ví dụ Bonferroni/Holm) hoặc **false discovery rate** (ví dụ Benjamini–Hochberg) **theo mục đích**.
4. Một cách Bonferroni với 20 phép kiểm định và `\alpha_{\text{family}}=0,05` là dùng ngưỡng khoảng `0,05/20=0,0025` cho từng kiểm định. Phương pháp có thể bảo thủ nhưng không yêu cầu các phép kiểm định độc lập để kiểm soát theo bất đẳng thức tổng.
5. Nếu chọn phân khúc dựa trên dữ liệu, hãy xem đó là **giả thuyết mới** và đánh giá trên dữ liệu khác hoặc áp dụng phương pháp suy luận sau chọn phù hợp.

**Cẩn thận với FDR:** “FDR = 5%” không đồng nghĩa từng phát hiện có xác suất sai chính xác 5%; đó là một đại lượng kỳ vọng về **tỷ lệ phát hiện sai trong tập các phát hiện bị bác bỏ** theo điều kiện phương pháp.

## 10. Nhìn kết quả nhiều lần và dừng sớm

Kịch bản dễ gặp: đội sản phẩm mở dashboard mỗi giờ, chạy lại kiểm định, thấy `p<0,05` thì dừng thử nghiệm và công bố chiến thắng.

Nếu vẫn dùng phép kiểm định dành cho **một thời điểm chốt cố định**, hành vi dừng dựa trên kết quả có thể làm tăng xác suất bác bỏ sai `H_0`. Việc xem thông tin **không phải bản thân lỗi**; vấn đề là **quy tắc ra quyết định và lấy mẫu phụ thuộc kết quả** nhưng phương pháp suy luận không tính đến điều đó.

Có các phương pháp được thiết kế cho dữ liệu tuần tự:

- Định trước những **lần phân tích trung gian** và dùng `alpha-spending`/group-sequential design thích hợp.
- Dùng kiểm định tuần tự được thiết kế với tính chất kiểm soát sai lầm phù hợp.
- Với câu hỏi khoảng ước lượng, xem xét **confidence sequence** có tính bao phủ đồng thời qua thời gian theo điều kiện xây dựng.
- Đặt thời điểm chốt, cửa sổ theo dõi và các quy tắc dừng khác theo kế hoạch; không tự đổi sau khi thấy số.

Không chỉ tăng `n` sau một kết quả gần ngưỡng rồi kiểm lại bằng phương pháp cố định thông thường mà không có kế hoạch thích hợp. Việc “thu thập thêm và phân tích lại” có thể hợp lệ **nếu được thiết kế đúng**; vấn đề là điều chỉnh thích ứng không được phản ánh trong kiểm định.

## 11. Một p-value hợp lệ cần dữ liệu và phép kiểm định hợp lệ

### 11.1. Đúng đơn vị quan sát và ngẫu nhiên hóa

Một người có 10 phiên truy cập không trở thành 10 người dùng độc lập. Nếu người dùng là đơn vị gán thử nghiệm, việc đưa 10 phiên của người đó vào kiểm định như 10 quan sát độc lập có thể làm SE nhỏ giả và p-value nhỏ bất thường.

Nếu thử nghiệm gán theo **chủ nhà hoặc thành phố**, phải phản ánh cấu trúc **cụm** và số cụm; không giả định mọi giao dịch trong cụm độc lập. Nếu mỗi người xuất hiện ở cả hai thời điểm, đây có thể là **dữ liệu ghép cặp**, không phải hai mẫu độc lập.

### 11.2. Đúng cửa sổ theo dõi và mẫu số

- Kiểm tra người dùng mỗi nhóm có **đủ bảy ngày** quan sát chuyển đổi sau mốc gán không.
- Phân biệt **ngày gán**, **ngày nhận dữ liệu** và **ngày phát sinh giao dịch**.
- Dữ liệu thiếu, kết quả đến muộn hoặc lọc người dùng có hoạt động sau can thiệp có thể làm mẫu số không còn tương đương.
- Xác nhận `user_id` duy nhất trong tập phân tích ở grain đã chốt, không nhân dòng do join một–nhiều.
- Kiểm tra **sample-ratio mismatch**: tỷ lệ phân nhóm thực tế có lệch so với thiết kế không, và có nguyên nhân kỹ thuật hay nghiệp vụ nào?

**Không** xóa tùy tiện người không chuyển đổi để báo tỷ lệ trên những người đã mở ứng dụng sau can thiệp; việc điều kiện hóa theo hành vi sau can thiệp có thể thay đổi estimand hoặc tạo selection bias.

### 11.3. Đúng thiết kế cho câu hỏi

| Tình huống | Hướng tiếp cận thường phù hợp | Điều phải xác minh |
|---|---|---|
| Hai nhóm độc lập, outcome 0/1 | Kiểm định hai tỷ lệ, `prop.test()` hoặc phương pháp tương ứng. | Số người/nhóm, xấp xỉ mẫu lớn, cách định nghĩa outcome. |
| Bảng 2×2 có số đếm nhỏ | `fisher.test()` hoặc phương pháp chính xác phù hợp. | Thiết kế và điều kiện hóa bảng, cách xác định kiểm định hai phía. |
| Trung bình kết quả số liên tục giữa hai nhóm độc lập | Welch `t.test()` thường là điểm khởi đầu. | Độc lập, ngoại lệ, dạng phân phối và mục tiêu mean. |
| Hai đo lường của cùng đối tượng | Paired t-test, hoặc phương pháp ghép cặp cho outcome phù hợp. | Ghép cặp đúng ID, độc lập giữa các cặp. |
| Outcome nhị phân **ghép cặp** | Kiểm định McNemar trong điều kiện phù hợp. | Bảng cặp bất đồng, không dùng kiểm định hai tỷ lệ độc lập. |
| Nhiều giao dịch mỗi người hoặc theo cụm | SE/test theo cụm, mô hình phân cấp hoặc phương pháp thiết kế thích hợp. | Đơn vị phân bổ và số cụm. |
| KPI theo ngày có tự tương quan | Phân tích chuỗi thời gian/can thiệp có mô hình phụ thuộc. | Mùa vụ, thay đổi đồng thời, xu hướng và dữ liệu đến muộn. |
| Phân tích quan sát, không ngẫu nhiên | EDA và mô hình hóa có kiểm soát thiên lệch; thiết kế nhân quả khi cần. | Confounding, selection bias, biến sau can thiệp. |

Một kiểm định có thể trả p rất nhỏ trong phân tích quan sát, nhưng **không tự xác định tác động nhân quả**. Muốn nói “tính năng mới gây ra tăng chuyển đổi”, cần thiết kế ngẫu nhiên hóa đáng tin hoặc một chiến lược nhận diện nhân quả có giả định được biện hộ.

## 12. Python: tính p-value và hiệu ứng từ số đếm tự chứa

Ví dụ dùng **Python 3**, `math` và `scipy.stats.norm`. Hai kịch bản **120/nhóm** và **200/nhóm** được tính **riêng**, không cộng gộp.

```python
import math
from scipy.stats import norm


def compare_independent_proportions(
    converted_control: int, n_control: int,
    converted_treatment: int, n_treatment: int,
) -> dict:
    """Kiểm định z 2 phía hai tỷ lệ độc lập và Wald CI minh họa."""
    for x, n in [
        (converted_control, n_control),
        (converted_treatment, n_treatment),
    ]:
        if not (0 <= x <= n and n > 0):
            raise ValueError("Số đếm chuyển đổi không hợp lệ")

    p_c = converted_control / n_control
    p_t = converted_treatment / n_treatment
    diff = p_t - p_c

    pooled = (
        (converted_control + converted_treatment)
        / (n_control + n_treatment)
    )
    se_under_null = math.sqrt(
        pooled * (1 - pooled)
        * (1 / n_control + 1 / n_treatment)
    )
    if se_under_null == 0:
        raise ValueError(
            "Xấp xỉ z không phù hợp khi phương sai gộp bằng 0"
        )

    z_stat = diff / se_under_null
    p_value_two_sided = 2 * norm.sf(abs(z_stat))

    # CI Wald (không gộp): riêng cho khoảng mô tả hiệu số,
    # không phải CI score tạo bằng đảo kiểm định z ở trên.
    se_diff_unpooled = math.sqrt(
        p_t * (1 - p_t) / n_treatment
        + p_c * (1 - p_c) / n_control
    )
    z_crit = norm.ppf(0.975)
    ci = (
        diff - z_crit * se_diff_unpooled,
        diff + z_crit * se_diff_unpooled,
    )
    return {
        "control_rate": p_c,
        "treatment_rate": p_t,
        "difference": diff,
        "z": z_stat,
        "p_value_two_sided": p_value_two_sided,
        "wald_ci_95": ci,
    }


small = compare_independent_proportions(24, 120, 36, 120)
large = compare_independent_proportions(40, 200, 60, 200)

assert math.isclose(small["control_rate"], 0.20)
assert math.isclose(small["treatment_rate"], 0.30)
assert math.isclose(small["difference"], 0.10)
assert math.isclose(small["p_value_two_sided"], 0.0736, abs_tol=0.001)
assert small["p_value_two_sided"] > 0.05
assert small["wald_ci_95"][0] < 0 < small["wald_ci_95"][1]

assert math.isclose(large["difference"], 0.10)
assert math.isclose(large["p_value_two_sided"], 0.0209, abs_tol=0.001)
assert large["p_value_two_sided"] < 0.05
assert large["wald_ci_95"][0] > 0
assert large["wald_ci_95"][0] < 0.03  # Chưa loại trừ +3pp trở xuống.

print("120 người mỗi nhóm:", small)
print("200 người mỗi nhóm:", large)
```

### Những gì đoạn mã chứng minh — và không chứng minh

- Chứng minh **phép tính số học** về tỷ lệ, z, p-value và Wald CI đối với bộ dữ liệu giả định đã nêu.
- Chỉ rõ `H_0` hai tỷ lệ bằng nhau được tính với **phương sai gộp**; không dùng `p_t` và `p_c` riêng rẽ để tính SE dưới null.
- Chỉ rõ **CI Wald không gộp** để tránh nhầm nó với công thức p-value hoặc CI score đảo kiểm định.
- Không chứng minh dữ liệu đã được **gán ngẫu nhiên, đủ cửa sổ theo dõi, không trùng ID hoặc không có confounder**; những điều đó cần kiểm tra với dữ liệu và thiết kế thật.
- Nếu dữ liệu rất ít, tỷ lệ sát 0/1, dữ liệu ghép cặp hoặc có phân cụm, cần dùng **phương pháp phù hợp khác**, không bê nguyên hàm trên vào sản xuất.

## 13. R: cùng kiểm định bằng prop.test()

R có hàm `prop.test()` trong gói `stats`. Để kết quả ví dụ đối chiếu với kiểm định z **không hiệu chỉnh liên tục**, đặt `correct = FALSE`.

```r
# Kịch bản 1: 120 người/nhóm.
success_120 <- c(control = 24L, treatment = 36L)
total_120 <- c(control = 120L, treatment = 120L)

result_120 <- prop.test(
  x = success_120,
  n = total_120,
  alternative = "two.sided",
  correct = FALSE
)
print(result_120)
print(result_120$p.value)

p_control <- success_120[["control"]] / total_120[["control"]]
p_treatment <- success_120[["treatment"]] /
  total_120[["treatment"]]
difference <- p_treatment - p_control

stopifnot(
  isTRUE(all.equal(difference, 0.10)),
  abs(result_120$p.value - 0.0736) < 0.001,
  result_120$p.value > 0.05
)

# Kịch bản 2 độc lập: 200 người/nhóm.
result_200 <- prop.test(
  x = c(control = 40L, treatment = 60L),
  n = c(control = 200L, treatment = 200L),
  alternative = "two.sided",
  correct = FALSE
)

stopifnot(
  abs(result_200$p.value - 0.0209) < 0.001,
  result_200$p.value < 0.05
)

print(result_200)
```

**Chú ý quan trọng về chiều khoảng tin cậy:** Khi `prop.test()` nhận hai nhóm theo thứ tự `control` rồi `treatment`, khoảng cho **hiệu số tỷ lệ** (khi được cung cấp) được thể hiện theo hướng **tỷ lệ nhóm thứ nhất trừ nhóm thứ hai**. Kết quả kinh doanh trong bài lại báo **treatment trừ control**, nên **đừng chép đầu mút CI từ R rồi gắn nhãn sai dấu**. Nếu muốn đổi chiều, phải đổi dấu **và đảo thứ tự hai đầu mút**.

Ngoài ra, CI do `prop.test()` xây dựng có thể khác **Wald CI tự tính** ở mục 5 vì quy tắc phương pháp khác nhau. Không coi khác biệt đó là lỗi của R; hãy nêu **phương pháp, thứ tự nhóm và lựa chọn hiệu chỉnh** trong báo cáo.

### 13.1. Khi outcome là thời gian liên tục: Welch t-test

Nếu thay biến nhị phân bằng **thời gian xử lý** và hai nhóm là độc lập, có thể dùng Welch t-test:

```r
# Bộ số mới, độc lập với hai ví dụ tỷ lệ chuyển đổi.
control_minutes <- c(12, 14, 13, 15, 11, 16, 14, 13)
treatment_minutes <- c(10, 11, 12, 9, 13, 11, 10, 12)

welch <- t.test(
  treatment_minutes, control_minutes,
  alternative = "two.sided"
)
print(welch$p.value)
print(welch$conf.int)
```

Trong lệnh này, hiệu số trung bình được báo theo **treatment trừ control**, vì ta truyền vector treatment trước. Không gộp bộ thời gian mới vào dữ liệu A/B chuyển đổi, cũng không kết luận tự động về nhân quả chỉ từ p của t-test.

## 14. Quy trình phân tích từ câu hỏi tới quyết định

```mermaid
flowchart TD
    A["Quyết định kinh doanh và ngưỡng hiệu ứng quan trọng"] --> B["Chốt metric, H0/H1, phía kiểm định, alpha"]
    B --> C["Thiết kế gán nhóm/lấy mẫu, power và cỡ mẫu"]
    C --> D["Kiểm tra grain, thời gian, mẫu số, dữ liệu thiếu"]
    D --> E["Ước lượng điểm và kiểm tra phân phối/dữ liệu"]
    E --> F["Chọn phép kiểm định đúng giả định"]
    F --> G["Tính p-value, CI và kích thước hiệu ứng"]
    G --> H["Kiểm tra nhiều test, lần xem, phân cụm, độ nhạy"]
    H --> I["Đối chiếu ngưỡng kinh tế và guardrail"]
    I --> J["Báo kết luận có điều kiện và bước tiếp theo"]
```

### Checklist trước khi công bố kết quả

| Cần công bố | Câu hỏi tự kiểm tra |
|---|---|
| **Mục tiêu** | Quyết định gì sẽ thay đổi khi kết quả đủ mạnh? |
| **Estimand** | Đang đo tỷ lệ, hiệu số tỷ lệ, trung bình, odds ratio hay tác động nhân quả nào? |
| **Grain và nguồn** | Một dòng/đơn vị nào, có retry, trùng khóa, dữ liệu thiếu hoặc join nhân dòng không? |
| **Nhóm/quần thể** | Có ngẫu nhiên hóa, mẫu số và cửa sổ đo tương đương không? |
| **Giả thuyết** | `H_0`, `H_1` và một/hai phía đã chọn trước chưa? |
| **Alpha và power** | Mức ý nghĩa, hiệu ứng quan trọng tối thiểu, cỡ mẫu và quy tắc dừng được định trước chưa? |
| **Phép kiểm định** | Giả định độc lập, phân phối, cluster, số đếm có phù hợp không? |
| **Kết quả số** | Tử số/mẫu số, ước lượng điểm, đơn vị hiệu ứng, CI, p-value có rõ không? |
| **Nhiều phép thử** | Có chọn metric, phân khúc hoặc thời điểm xem sau khi nhìn kết quả không? |
| **Guardrail** | Rủi ro hủy, khiếu nại, độ trễ, chất lượng trải nghiệm đã được xem chưa? |
| **Hành động** | Triển khai, thử nghiệm tiếp, tăng cỡ mẫu hay sửa dữ liệu dựa trên những tiêu chuẩn nào? |

**Mẫu báo cáo ngắn:**

> “Bộ dữ liệu giả định có **36/120** người treatment chuyển đổi và **24/120** người control chuyển đổi: mức chênh lệch là **+10 điểm phần trăm**. Kiểm định hai tỷ lệ độc lập hai phía, không hiệu chỉnh liên tục, cho `p≈0,074`. Với ngưỡng `\alpha=0,05` định trước, **chưa bác bỏ `H_0`**. Dữ liệu hiện chưa loại trừ được cả hiệu ứng nhỏ hoặc bất lợi theo khoảng Wald minh họa **−0,9 đến +20,9 điểm phần trăm**. Chúng tôi đề xuất xác minh chất lượng gán nhóm và kỳ theo dõi, sau đó bổ sung thông tin theo thiết kế đã định; **không** diễn giải kết quả này là ‘giao diện không có tác dụng’.”

## 15. Bài tập tự kiểm tra

Tất cả ví dụ là **tình huống học tập giả định**. Tách rõ kịch bản 120 người/nhóm, 200 người/nhóm và bộ số thời gian; không cộng chúng vào nhau.

**Bài 1 — Định nghĩa `p-value`.** Nếu phép kiểm định hai phía cho `p=0,074`, hãy viết một câu đúng về xác suất **dưới `H_0`**, rồi nêu vì sao câu “có 7,4% xác suất `H_0` đúng” là sai.

**Bài 2 — Alpha và kết luận.** Trước thử nghiệm đã chọn `\alpha=0,05`. Nếu `p=0,074`, quyết định theo kiểm định là gì? Nếu `p=0,049`, quyết định sẽ khác thế nào? Hai con số gần ngưỡng có cho thấy chất lượng bằng chứng khác nhau đột ngột không?

**Bài 3 — Tính hiệu ứng.** Control 24/120, treatment 36/120. Tính chênh lệch tuyệt đối bằng **điểm phần trăm** và mức tăng tương đối. Vì sao gọi đây là “tăng 10%” dễ gây hiểu nhầm?

**Bài 4 — p thay đổi với n.** Kịch bản 120 người/nhóm có `p≈0,0736`; kịch bản khác 200 người/nhóm có `p≈0,0209`. Cả hai cùng chênh lệch quan sát +10 điểm phần trăm. Vì sao p khác nhau?

**Bài 5 — Độ bất định và kinh tế.** Với 200 người/nhóm, CI Wald minh họa cho chênh lệch là **+1,6 đến +18,4 điểm phần trăm**. Nó có loại trừ 0 không? Có đủ khẳng định hiệu ứng thực vượt ngưỡng triển khai **+3 điểm phần trăm** không?

**Bài 6 — Hai loại lỗi.** Mô tả lỗi loại I và lỗi loại II trong bối cảnh triển khai giao diện mới. Power là gì? Alpha 5% có nghĩa 95% quyết định triển khai sẽ đúng không?

**Bài 7 — Kiểm định một phía.** Người phân tích đã định trước kiểm định hai phía; thấy treatment tăng và `p=0,074`, sau đó đổi sang kiểm định một phía để có p nhỏ hơn. Vì sao không hợp lệ?

**Bài 8 — Nhiều metric.** Dưới giả định có 20 kiểm định **độc lập**, mỗi `H_0` đều đúng và lỗi loại I là 5%, xác suất có **ít nhất một** false positive xấp xỉ bao nhiêu? Khi các phép kiểm định phụ thuộc thì có thể dùng y nguyên con số đó không?

**Bài 9 — Xem dashboard nhiều lần.** Một nhóm kiểm tra p-value mỗi ngày và dừng lần đầu khi p nhỏ hơn 0,05. Nguy cơ là gì và cần thay đổi thiết kế phân tích ra sao?

**Bài 10 — Thiếu power.** Một phép kiểm định không bác bỏ `H_0` với CI hiệu ứng rất rộng. Có thể kết luận hai giao diện tương đương không? Muốn kết luận tương đương cần thêm điều gì?

**Bài 11 — Grain và nhân quả.** Mỗi người dùng tạo nhiều phiên truy cập, nhưng tính năng được gán theo người dùng. Điều gì xảy ra khi kiểm định coi mỗi phiên là một người độc lập? P nhỏ có tự chứng minh giao diện gây ra tác động không?

**Bài 12 — Đọc phát biểu.** Hãy sửa hai câu:
(a) “`p=0,02` chứng minh 98% giao diện mới tốt hơn.”
(b) “`p=0,06` nghĩa là không có sự khác biệt cần quan tâm.”

**Bài 13 — Viết đoạn báo cáo.** Dùng số liệu 24/120 và 36/120, `p≈0,074`, `\alpha=0,05` và CI Wald minh họa khoảng −0,9 đến +20,9 điểm phần trăm. Viết ba câu cho lãnh đạo: số đo, kết quả kiểm định, khuyến nghị tiếp theo.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** “Nếu `H_0` và giả định đúng, p-value 0,074 là xác suất thu được thống kê ít nhất cực đoan như đã quan sát theo kiểm định hai phía.” Nó **không phải** `P(H_0\mid\text{dữ liệu})`.
- **Bài 2:** `p=0,074`: **không bác bỏ `H_0`** ở 5%; `p=0,049`: **bác bỏ `H_0`** theo quy tắc đã định. 0,049 và 0,051 không khác nhau đột ngột về độ lớn hiệu ứng hoặc chất lượng tổng thể của bằng chứng.
- **Bài 3:** `30\%-20\%=+10` điểm phần trăm; tương đối `(30-20)/20=+50\%`. “10%” không xác định rõ đơn vị và dễ bị hiểu thành tăng tương đối.
- **Bài 4:** Tỷ lệ tương tự nhưng **cỡ mẫu độc lập lớn hơn** làm SE dưới `H_0` nhỏ hơn, nên thống kê z lớn hơn và p nhỏ hơn.
- **Bài 5:** CI của kịch bản 200/nhóm **loại trừ 0** nhưng **vẫn chứa +1,6 đến +3 điểm phần trăm**, nên không đủ loại trừ những hiệu ứng dương nhỏ hơn ngưỡng +3.
- **Bài 6:** Lỗi loại I: bác bỏ khi hai tỷ lệ thật bằng nhau; lỗi loại II: không bác bỏ khi có hiệu ứng cụ thể thật. `Power=1-\beta` tại hiệu ứng đó. Alpha không phải xác suất một quyết định đang được công bố là sai.
- **Bài 7:** Lựa chọn một phía phải có lý do và được cố định trước; đổi sau khi xem dấu làm thay đổi mức sai lầm của quy trình. Mọi rủi ro tác động bất lợi vẫn cần theo dõi.
- **Bài 8:** `1-0,95^{20}\approx64,2\%` với **20 `H_0` đúng, kiểm định độc lập và mức loại I 5% mỗi phép**; nếu có phụ thuộc thì không được khẳng định đúng cùng con số.
- **Bài 9:** Dừng theo p thông thường có thể tăng false positives. Chọn thời điểm chốt cố định hoặc thiết kế tuần tự với `alpha-spending`/confidence sequence thích hợp.
- **Bài 10:** **Không**. Không bác bỏ `H_0` không đồng nghĩa tương đương. Cần **biên tương đương** và phép kiểm định/CI được thiết kế riêng, đủ cỡ mẫu.
- **Bài 11:** Phiên trong cùng người không độc lập, SE có thể bị đánh giá thấp và p nhỏ giả tạo. Cần phân tích ở grain người được gán hoặc mô hình phụ thuộc phù hợp. Suy luận nhân quả cần thiết kế gán nhóm và giả định đáng tin.
- **Bài 12:** (a) “Kiểm định cho p=0,02 dưới giả thuyết không; cần báo chênh lệch, CI, thiết kế và điều kiện áp dụng để đánh giá.” (b) “Ở mức ý nghĩa đã chọn, chưa đủ bằng chứng bác bỏ giả thuyết không; CI và power sẽ cho biết những hiệu ứng nào còn phù hợp với dữ liệu.”
- **Bài 13:** Ví dụ: “Treatment chuyển đổi **30% (36/120)** so với control **20% (24/120)**, chênh lệch quan sát **+10 điểm phần trăm**. Với kiểm định hai phía cho `p≈0,074` và `\alpha=0,05`, **chưa bác bỏ `H_0`**; CI Wald minh họa **−0,9 đến +20,9 điểm phần trăm** còn rộng. Cần kiểm tra chất lượng thử nghiệm, guardrail và bổ sung bằng chứng theo kế hoạch, không kết luận hai nhóm bằng nhau.”

</details>

## Ghi nhớ

- **P-value là xác suất của thống kê kiểm định ít nhất cực đoan như quan sát, có điều kiện `H_0` và các giả định đúng**; nó **không** phải xác suất `H_0` đúng.
- **`\alpha` kiểm soát lỗi loại I theo thiết kế**, còn power mô tả khả năng phát hiện một hiệu ứng cụ thể. Chọn quy tắc kiểm định và ngưỡng **trước khi nhìn dữ liệu**.
- **`p<0,05` không chứng minh hiệu ứng lớn hay đáng triển khai**; **`p>0,05` không chứng minh hiệu ứng bằng 0 hoặc hai nhóm tương đương**.
- Để quyết định có căn cứ, cần đọc cùng **ước lượng điểm, đơn vị, CI, mức hiệu ứng kinh tế tối thiểu, guardrail và chất lượng dữ liệu**.
- **Nhiều phép thử, dừng sớm, kiểm định chọn sau, sai grain và sai giả định** có thể làm kết luận dựa trên p-value không đáng tin, dù công thức tính không sai.

