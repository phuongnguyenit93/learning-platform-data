# Lựa chọn phép kiểm định phù hợp với đơn vị ngẫu nhiên

> **Nguyên tắc cốt lõi:** Trong phân tích A/B test, phép kiểm định phải phản ánh **cơ chế phân nhóm ban đầu**, không chỉ kiểu dữ liệu của chỉ số. Nếu người dùng được randomize nhưng một người tạo nhiều phiên, không được coi từng phiên là một quan sát độc lập; nếu chủ nhà hoặc thành phố được randomize, không được dùng số booking hoặc số người để giả vờ có hàng nghìn lần phân nhóm độc lập. **Chọn sai cấp độ kiểm định có thể làm sai số chuẩn quá nhỏ, p-value quá lạc quan và quyết định triển khai sai.**

Bài học thuộc chương **Đọc kết quả A/B test** của module **DATA_ANALYTICS**. Phạm vi học tập là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Bài này tập trung vào một mắt xích dễ bị bỏ qua: **khi đọc kết quả thử nghiệm, phải chọn thủ tục suy luận thống kê phù hợp với đơn vị được gán ngẫu nhiên, đơn vị đo và sự phụ thuộc trong dữ liệu**.

**Sau bài học, bạn có thể:**

1. Phân biệt **đơn vị ngẫu nhiên hóa** (*randomization unit*), **đơn vị outcome**, **đơn vị phân tích** và **quần thể mục tiêu**.
2. Chọn đúng phép kiểm định cho kết quả **nhị phân**, **liên tục**, **cặp ghép**, **phân tầng**, **randomize theo cụm** và **switchback theo thời gian**.
3. Tính ví dụ hai tỷ lệ theo **người dùng** và giải thích ước lượng hiệu ứng, p-value, khoảng tin cậy và ý nghĩa kinh doanh.
4. Dùng **McNemar exact** cho các cặp nhị phân có phân bổ 1 treatment/1 control; phân biệt với kiểm định hai mẫu độc lập.
5. Thấy vì sao **tám cụm ngẫu nhiên** không thể được thay thế bằng 160 người dùng “độc lập” trong phép kiểm định.
6. Nhận diện sai lầm khi chọn mẫu theo **exposure** hoặc conversion sau can thiệp, khi tính metric tỷ số và khi dừng thử nghiệm nhiều lần.
7. Triển khai phép tính minh họa bằng **Python và R**, đồng thời báo cáo giới hạn nhận diện nhân quả và độ bất định.

## 1. Câu hỏi đầu tiên không phải “dùng t-test hay z-test?”

Giả sử ứng dụng cho thuê thử một giao diện mới ở bước xác nhận đặt chỗ. Kết quả chính là tỷ lệ có ít nhất một booking hợp lệ trong bảy ngày.

Trước khi mở `scipy.stats`, `statsmodels` hoặc `R::t.test()`, cần lập **hợp đồng phân tích**:

| Câu hỏi | Câu trả lời phải được ghi rõ |
|---|---|
| **Treatment và control** | Chính xác hai trải nghiệm nào được so sánh, có cùng giá, chính sách, logging và cửa sổ theo dõi không? |
| **Eligibility** | Người dùng nào đủ điều kiện **trước khi gán**, và mốc đủ điều kiện là gì? |
| **Đơn vị gán** | Người dùng, tài khoản, phiên, booking, chủ nhà, cửa hàng hay khung thời gian? |
| **Cơ chế randomize** | Bernoulli độc lập, số lượng treatment cố định, một treatment mỗi cặp, phân tầng theo thị trường hay gán cả cụm? |
| **Outcome** | Biến nhị phân, số liên tục, số đếm, tỷ số, kết quả theo thời gian hay sự kiện đến muộn? |
| **Đơn vị đo** | Một người có thể tạo bao nhiêu event hoặc booking? |
| **Estimand** | Tác động của **được gán** treatment (ITT), tác động khi thực nhận hay một estimand khác? |
| **Phụ thuộc** | Các dòng có thuộc cùng người, chủ nhà, thành phố hoặc ngày không? Có interference/carryover không? |
| **Kế hoạch thống kê** | Thống kê, độ bất định, hướng kiểm định, `\alpha`, cỡ mẫu, ngày chốt và multiplicity đã định trước chưa? |
| **Quyết định** | Hiệu ứng tối thiểu có giá trị kinh doanh và guardrail là gì? |

**Toàn bộ số liệu trong bài là giả định để học**, không phải dữ liệu công ty thật. Các ví dụ ở từng phần dùng **những thí nghiệm độc lập**, không cộng số người, cụm hoặc kết quả giữa các phần.

### 1.1. Bốn cấp độ phải tách biệt

Ví dụ một người dùng được gán treatment, mở bốn phiên, xem sáu lần màn hình xác nhận và hoàn tất hai booking.

| Khái niệm | Trong ví dụ | Có thể dùng trực tiếp làm `n` độc lập không? |
|---|---|---|
| **Đơn vị ngẫu nhiên hóa** | Một `user_id` nhận một nhãn ổn định | **Một** đơn vị được gán. |
| **Đơn vị quan sát thô** | Bốn phiên, sáu event, hai booking | **Không** được coi tất cả độc lập nếu cùng user. |
| **Đơn vị phân tích primary** | Một dòng/user, `converted_7d` bằng 0 hoặc 1 | Phù hợp để so tỷ lệ user giữa hai nhóm nếu điều kiện thiết kế đúng. |
| **Đơn vị đưa ra quyết định** | Người dùng đủ điều kiện trong quần thể rollout | Cần xác định cách ngoại suy từ mẫu thử nghiệm. |

Trong thiết kế **user-level randomization**, dù bảng event có một triệu dòng, số đơn vị được phân nhóm không thể tự biến thành một triệu. Ngược lại, trong thiết kế **host-level randomization**, có thể chỉ có vài chục **chủ nhà** độc lập dù mỗi chủ có hàng nghìn giao dịch.

### 1.2. ITT và dữ liệu hậu can thiệp

Nếu người dùng được gán treatment nhưng tính năng không render do lỗi mạng, họ vẫn thuộc **nhóm treatment** khi ước lượng *intention-to-treat* (ITT), nếu mục tiêu là tác động của chính sách **được gán**.

Không âm thầm lọc:

- Chỉ người đã nhìn thấy màn hình mới.
- Chỉ phiên có click.
- Chỉ booking thành công.
- Chỉ người có ít nhất một lần quay lại **sau** khi nhận treatment.

Những sự kiện này có thể bị treatment ảnh hưởng và đồng thời liên quan outcome, gây **selection/collider bias**. Nếu outcome chưa có do thiếu log thật sự, đó là vấn đề missingness riêng, không tự điền `0`.

## 2. Bản đồ chọn phép kiểm định theo cơ chế gán và outcome

| Thiết kế được xác nhận | Outcome/estimand chính | Phép kiểm định hoặc hướng suy luận hợp lý | Tránh sai lầm |
|---|---|---|---|
| **User-level**, hai nhóm độc lập | `converted_i\in\{0,1\}` trên một người | Kiểm định **hai tỷ lệ** (score/z hoặc cách thích hợp), chi-bình phương 2×2, hoặc randomization inference theo thiết kế; khoảng cho **chênh lệch tỷ lệ** | Dùng số `screen_view`/`booking` thay số người. |
| **User-level**, hai nhóm độc lập | Doanh thu, thời gian hoặc giá trị liên tục **trên người** | **Welch t-test** khi thích hợp, hồi quy với SE robust phù hợp, hoặc randomization inference | Thử t trên từng đơn hàng và loại những người không có đơn khi mục tiêu là revenue/user. |
| **Matched-pair randomization** | Giá trị liên tục cho hai đơn vị được ghép trước, một treatment/cặp | **Paired t-test** trên hiệu trong cặp, hoặc hoán vị đổi nhãn trong từng cặp | Dùng t-test độc lập rồi bỏ qua cấu trúc ghép cặp. |
| **Matched-pair randomization** | Outcome nhị phân, một treatment/cặp | **McNemar exact** dựa trên các cặp bất đồng, hoặc randomization inference theo cặp | Dùng kiểm định hai tỷ lệ độc lập trên 2K người. |
| **Cluster-level**, ví dụ gán theo chủ nhà | Metric tổng hợp của mỗi chủ nhà hoặc estimand theo người với cấu trúc cụm | So **metric cấp cụm**, randomization inference **đổi nhãn cả cụm**; mô hình cluster-robust/GEE có hiệu chỉnh khi đủ cụm | Tính p-value từ hàng nghìn booking như các lần gán độc lập. |
| **Blocked/stratified user-level** | Kết quả theo người và theo khối nền | Phân tích **trong từng khối rồi chuẩn hóa trọng số**, hồi quy có hiệu ứng khối, hoặc phép hoán vị giữ quota của từng khối | Hoán vị xuyên khối khi thiết kế giữ quota cố định. |
| **Switchback/time-block** | Outcome theo cửa hàng × khung thời gian | Phân tích tôn trọng **lịch randomize, block thời gian, tự tương quan và carryover**; randomization test theo lịch hợp lệ | Hoán vị nhãn từng event/ngày tùy ý và dùng t-test IID. |
| **Bernoulli với xác suất gán không đều** | Outcome theo đơn vị gán | Phép suy luận có **xác suất gán đúng**, chuẩn hóa/trọng số khi cần; mô phỏng cơ chế thật | Giả định mọi cách gán có xác suất bằng nhau hoặc tự xem tỷ lệ 50:50. |

**Không có một “test tốt nhất” cho mọi tỷ lệ chuyển đổi.** Cùng một `converted` nhị phân có thể cần kiểm định hai mẫu độc lập, McNemar hoặc randomization inference theo cụm tùy **đơn vị và cơ chế gán**.

### 2.1. Kiểm định theo randomization và kiểm định theo mô hình

Có hai nguồn suy luận cần phân biệt:

- **Design-based/randomization inference:** dựa vào **những cách gán nhóm đã có thể xảy ra** theo thiết kế; dưới *Fisher sharp null* (không tác động với từng đơn vị), có thể giữ outcome cố định rồi tính thống kê trên các phép gán hợp lệ. Tính chính xác phụ thuộc vào thiết kế, giả thuyết và cách định nghĩa thống kê.
- **Model-based sampling inference:** ví dụ z-test hai tỷ lệ, Welch t-test, hồi quy. Tính hợp lệ phụ thuộc thêm vào mô hình xấp xỉ phân phối, phụ thuộc dữ liệu, cách tính phương sai và điều kiện lấy mẫu.

Hai cách có thể cho kết quả gần nhau khi điều kiện thuận lợi, nhưng không phải hoán đổi máy móc. Một randomization test giữ outcome cố định **không tự là kiểm định chính xác cho mọi weak null về tác động trung bình** khi hiệu ứng cá thể dị biệt.

## 3. Ví dụ A — Gán theo người dùng: kiểm định hai tỷ lệ

Giả định một thí nghiệm **user-level** với hai nhóm được gán riêng biệt, một người chỉ nhận một nhãn và có đủ cửa sổ theo dõi bảy ngày.

| Nhóm | Số người được gán | Có ≥1 booking hợp lệ | Không chuyển đổi | Tỷ lệ |
|---|---:|---:|---:|---:|
| Control | **240** | **48** | **192** | **20%** |
| Treatment | **240** | **72** | **168** | **30%** |
| **Tổng** | **480** | **120** | **360** | **25%** |

**Định nghĩa metric:** `Y_i=1` nếu user `i` có ít nhất một booking hợp lệ trong bảy ngày kể từ `assigned_at_i`; ngược lại `0` nếu đã đủ bảy ngày quan sát và hệ thống ghi nhận outcome đáng tin. Mỗi người xuất hiện **một lần** trong mẫu primary.

### 3.1. Ước lượng hiệu ứng trước khi kiểm định

\[
\hat p_C=\frac{48}{240}=0{,}20,\qquad
\hat p_T=\frac{72}{240}=0{,}30.
\]

\[
\widehat{\Delta}=\hat p_T-\hat p_C
=0{,}10=\boxed{+10\ \text{điểm phần trăm}}.
\]

Tỷ lệ tăng tương đối là:

\[
\frac{0{,}30-0{,}20}{0{,}20}
=0{,}50=\boxed{+50\%}.
\]

**Không** diễn đạt +10 điểm phần trăm thành “tăng 10%” nếu muốn nói chênh lệch tuyệt đối.

### 3.2. Kiểm định z hai tỷ lệ độc lập, hai phía

Đặt trước:

\[
H_0:p_T=p_C,\qquad
H_1:p_T\ne p_C,\qquad \alpha=0{,}05.
\]

Khi giả sử `H_0` đúng, tỷ lệ gộp:

\[
\hat p_{\mathrm{pool}}
=\frac{72+48}{240+240}
=\frac{120}{480}=0{,}25.
\]

Sai số chuẩn **dưới null** cho chênh lệch:

\[
SE_0=
\sqrt{\hat p_{\mathrm{pool}}
(1-\hat p_{\mathrm{pool}})
\left(\frac1{n_T}+\frac1{n_C}\right)}.
\]

\[
SE_0=
\sqrt{0{,}25(0{,}75)
\left(\frac1{240}+\frac1{240}\right)}
=\sqrt{0{,}0015625}
\approx\boxed{0{,}03953}.
\]

\[
z=\frac{0{,}10}{0{,}03953}
\approx2{,}530,\qquad
p_{\text{hai phía}}=2P(Z\geq|z|)
\approx\boxed{0{,}0114}.
\]

Dưới điều kiện mẫu độc lập và xấp xỉ z phù hợp, tại `\alpha=0,05` ta **bác bỏ** `H_0` theo phép kiểm định được chọn. Điều đó **không** chứng minh khả năng treatment có lợi là 98,86% hay chứng minh nên triển khai ngay.

**P-value không phải xác suất `H_0` đúng:** nó đo mức cực đoan của thống kê **nếu null và các giả định đúng**.

### 3.3. Khoảng tin cậy cho hiệu số

Một **Wald CI xấp xỉ** cho chênh lệch hai tỷ lệ dùng phương sai **không gộp**:

\[
\widehat{SE}_{\Delta}=
\sqrt{\frac{0{,}30(0{,}70)}{240}
+\frac{0{,}20(0{,}80)}{240}}
=\sqrt{\frac{0{,}37}{240}}
\approx0{,}03926.
\]

\[
CI_{\mathrm{Wald},95\%}(\Delta)
\approx0{,}10\pm1{,}96(0{,}03926)
\approx\boxed{[0{,}0230;\ 0{,}1770]}.
\]

Tức khoảng **+2,3 đến +17,7 điểm phần trăm**. Khoảng còn **rộng**; nếu ngưỡng tối thiểu đáng triển khai đã được định trước là **+4 điểm phần trăm**, khoảng này vẫn chứa các mức tăng nhỏ hơn 4 điểm phần trăm.

**Chú ý phương pháp:** p-value ở mục 3.2 dùng `SE_0` **gộp theo null**, còn CI trên là **Wald không gộp**. Chúng là hai thủ tục xấp xỉ khác nhau, **không phải một cặp kiểm định–khoảng được đảo từ cùng công thức** trong mọi trường hợp. Với báo cáo thật, có thể ưu tiên score/Newcombe interval phù hợp và ghi rõ phương pháp.

### 3.4. Điều kiện trước khi dùng kết quả

- Gán nhóm là **theo người**, độc lập hoặc thiết kế được mô hình đúng; không có cụm/interference chưa xử lý.
- Mẫu số là **người được gán đủ điều kiện**, không phải số phiên hay số booking.
- Các user có đủ cửa sổ theo dõi và outcome không thiếu có hệ thống theo arm.
- Định nghĩa converted, sự kiện booking hợp lệ và cách loại hủy/đặt thử là **giống nhau** ở hai nhóm.
- Phép kiểm định hai phía, alpha, primary metric và quy tắc dừng **đã được định trước**.

Một p-value nhỏ không sửa được lỗi randomization, lệch tracking hay selection theo người đã nhấp vào treatment.

## 4. Khi có nhiều sự kiện của cùng người: không thay n bằng số dòng

Giả sử **vẫn 240 người control và 240 người treatment ở ví dụ A**, nhưng mỗi người tạo trung bình năm lần `screen_view`. Bảng event có thể có khoảng **2.400 dòng**.

**Sai:** Tính `n_C=1200`, `n_T=1200` trong z-test nhị phân conversion dựa trên user chỉ vì có 1.200 sự kiện mỗi nhóm.

**Đúng:** Dựng một bảng **một dòng/user được gán**, trong đó:

\[
converted_i=\mathbf 1\{
\text{ít nhất một booking hợp lệ của user }i
\text{ trong 7 ngày}
\}.
\]

Một người có năm screen views và ba booking hợp lệ vẫn đóng góp **một** converted = 1. Một người không có booking đóng góp converted = 0 **nếu** ghi nhận outcome đầy đủ.

### 4.1. Các cách tổng hợp khác nhau trả lời câu hỏi khác nhau

| Chỉ số | Định nghĩa | Đơn vị/điều cần xử lý |
|---|---|---|
| **User conversion rate** | Số user có ≥1 booking / số user được gán đủ điều kiện | Mỗi user một outcome nhị phân. |
| **Bookings per assigned user** | Tổng booking hợp lệ / số user được gán | Đơn vị theo user; một user có thể có 0, 1, 2... booking. |
| **Revenue per assigned user** | Tổng doanh thu hợp lệ trong cửa sổ / số user được gán | Dùng **0** cho user không có doanh thu khi dữ liệu đầy đủ; phân phối thường lệch và nhiều số 0. |
| **Conversion per session** | Số phiên đáp ứng tiêu chí / số phiên | Một metric khác; các phiên của cùng người phụ thuộc và lượng phiên có thể bị treatment ảnh hưởng. |
| **Average booking value (ABV)** | Tổng doanh thu / tổng booking | **Tỷ số có mẫu số hậu treatment**; không phải revenue/user và có thể chịu selection. |

Nếu mục tiêu rollout là **tác động lên doanh thu theo người dùng**, so doanh thu trên **những người đã đặt chỗ** có thể gây bias vì việc có booking vốn chịu tác động của treatment. Báo cáo phụ về khách đã chuyển đổi có thể hữu ích mô tả, nhưng không tự là ITT causal effect.

### 4.2. Đừng nhầm lỗi độc lập với lỗi đo lường

Có thể một người bị gán đúng nhóm nhưng có sự kiện booking bị join nhiều lần. Khi đó cần đồng thời giải quyết:

1. **Grain và duplicate:** chuẩn hóa về một dòng/user cho primary metric.
2. **Cấu trúc phụ thuộc:** nếu cần mô hình hóa event-level outcome, phải phản ánh tương quan giữa các event của cùng user (ví dụ cluster-robust theo user, mô hình nhiều mức), **không** mặc định các event độc lập.

Hồi quy nhiều dòng với sai số chuẩn robust **không tự chữa** việc estimand đã bị đổi từ “trên mỗi user” sang “trên mỗi event”. Chọn đúng trọng số và mục tiêu trước khi sửa SE.

## 5. Ví dụ B — Randomize theo cặp: kiểm định McNemar exact

Đây là **một thí nghiệm mới**, hoàn toàn độc lập với ví dụ 480 người ở mục 3.

Nhóm sản phẩm ghép trước **16 cặp người dùng** dựa trên một số đặc điểm nền đã chọn. Trong mỗi cặp, một người được ngẫu nhiên gán treatment và người kia control, **xác suất 1/2 cho mỗi lựa chọn**, không đổi nhãn qua cặp. Outcome của mỗi người là có booking trong 7 ngày (1/0).

### 5.1. Bảng kết quả 16 cặp

| Trong một cặp | Control chuyển đổi = 1 | Control chuyển đổi = 0 | Tổng |
|---|---:|---:|---:|
| **Treatment chuyển đổi = 1** | **3 cặp** | **7 cặp** | **10 cặp** |
| **Treatment chuyển đổi = 0** | **1 cặp** | **5 cặp** | **6 cặp** |
| **Tổng** | **4 cặp** | **12 cặp** | **16 cặp** |

Với mỗi cặp có một treatment và một control:

- **3 cặp**: cả hai chuyển đổi.
- **7 cặp**: chỉ người treatment chuyển đổi.
- **1 cặp**: chỉ người control chuyển đổi.
- **5 cặp**: không ai chuyển đổi.

Tỷ lệ chuyển đổi quan sát:

\[
\hat p_T=\frac{3+7}{16}
=\frac{10}{16}=62{,}5\%,
\qquad
\hat p_C=\frac{3+1}{16}
=\frac4{16}=25\%.
\]

Chênh lệch:

\[
\widehat\Delta=\frac{10-4}{16}
=\boxed{+37{,}5\ \text{điểm phần trăm}}.
\]

Đây là **ước lượng điểm trên 16 cặp**; hiệu ứng quan sát lớn **không** tự có nghĩa phép kiểm định đủ thông tin để kết luận.

### 5.2. Vì sao chỉ cặp bất đồng góp phần vào McNemar?

**McNemar** kiểm tra sự bất đối xứng giữa hai loại cặp **bất đồng**:

- `b=7`: treatment = 1, control = 0.
- `c=1`: treatment = 0, control = 1.

Hai loại cặp **đồng thuận** (3 và 5) không tạo thông tin về **hướng khác biệt** trong phép kiểm định này.

Trong trường hợp một treatment được chọn ngẫu nhiên **trong mỗi cặp**, dưới Fisher sharp null và các điều kiện hợp lệ, hướng của mỗi cặp bất đồng có xác suất 1/2; kiểm định chính xác có thể thực hiện bằng:

\[
B\mid(b+c=8)\sim\operatorname{Binomial}(8,0{,}5).
\]

Với `b=7,c=1`, p-value hai phía exact bằng:

\[
p_{\mathrm{McNemar,exact}}
=2P(B\leq1)
=2\frac{\binom80+\binom81}{2^8}
=\frac{18}{256}
=\boxed{0{,}0703125}.
\]

Tại `\alpha=0,05`, **không bác bỏ** null bằng thủ tục exact này, dù chênh lệch quan sát là +37,5 điểm phần trăm. Với chỉ **8 cặp bất đồng**, kết quả còn nhiều bất định.

**Không thay bằng** kiểm định z của hai tỷ lệ độc lập trên 16 treatment và 16 control: nó bỏ qua **cách ghép cặp và randomize**, làm mô hình phương sai và nguồn ngẫu nhiên không còn khớp thiết kế.

### 5.3. Nếu outcome liên tục trong cặp?

Nếu mỗi cặp có hai giá trị số (ví dụ số phút xác nhận), tính:

\[
d_k=Y_{T,k}-Y_{C,k},
\qquad k=1,\ldots,K.
\]

Có thể dùng:

\[
t=\frac{\bar d}{s_d/\sqrt K}
\]

với **paired t-test**, nếu các cặp độc lập và xấp xỉ phù hợp, hoặc dùng **hoán vị đổi nhãn trong cặp** đúng thiết kế để kiểm tra Fisher sharp null.

**Không nhầm matched-pair randomization với “trước/sau trên cùng một người”:** Dữ liệu trước/sau có cặp theo người nhưng **không tự có ngẫu nhiên hóa**. Suy luận tác động cần xử lý xu hướng thời gian, sự kiện đồng thời, carryover và giả định riêng.

## 6. Ví dụ C — Randomize theo chủ nhà: kiểm định phải ở cấp cụm

Đây là **một thí nghiệm độc lập thứ ba**. Tính năng mới là công cụ quản lý lịch trống được bật **theo chủ nhà**: một chủ có nhiều listing và người thuê. Toàn bộ listing của cùng chủ nhận **cùng nhóm**.

Giả sử có **8 chủ nhà**, chọn ngẫu nhiên đều đúng **4 chủ treatment** và **4 chủ control**. Mỗi chủ có đúng **20 booking opportunity đủ điều kiện** được đo trong một cửa sổ cố định. Mỗi booking opportunity có outcome nhị phân, nhưng **đơn vị phân nhóm là chủ nhà**.

| host_id | Nhóm được gán | Số opportunity | Chuyển đổi | Tỷ lệ theo chủ |
|---|---|---:|---:|---:|
| C1 | Control | 20 | 2 | **10%** |
| C2 | Control | 20 | 4 | **20%** |
| C3 | Control | 20 | 6 | **30%** |
| C4 | Control | 20 | 8 | **40%** |
| T1 | Treatment | 20 | 6 | **30%** |
| T2 | Treatment | 20 | 8 | **40%** |
| T3 | Treatment | 20 | 10 | **50%** |
| T4 | Treatment | 20 | 12 | **60%** |
| **Tổng** | | **160** | **56** | |

Bảng được dựng để **phơi bày sự khác nhau giữa kết quả tính theo 160 opportunity và suy luận từ 8 cụm**. Nó **không** khẳng định 8 chủ nhà đại diện cho một quần thể chủ nhà thực tế.

### 6.1. Ước lượng chênh lệch theo cụm

Bởi mọi cụm cùng có 20 opportunity, trung bình tỷ lệ theo **chủ nhà** trùng tỷ lệ gộp theo opportunity trong ví dụ này:

\[
\bar r_C=(0{,}10+0{,}20+0{,}30+0{,}40)/4
=0{,}25.
\]

\[
\bar r_T=(0{,}30+0{,}40+0{,}50+0{,}60)/4
=0{,}45.
\]

\[
\widehat\Delta_{\mathrm{cluster}}
=\bar r_T-\bar r_C
=\boxed{+20\ \text{điểm phần trăm}}.
\]

**Điểm khác biệt:** mỗi chủ nhà được randomize một lần. Các opportunity trong cùng chủ có thể chia sẻ đặc tính nền, nguồn cung, mức giá hoặc điều kiện vận hành, nên không được coi là 20 lần phân nhóm độc lập.

### 6.2. Cách làm sai: z-test trên 160 opportunity như IID

Nếu xem nhầm hai nhóm là **80 opportunity độc lập mỗi nhóm**:

\[
\hat p_C=20/80=0{,}25,\quad
\hat p_T=36/80=0{,}45,\quad
\hat p_{pool}=56/160=0{,}35.
\]

\[
SE_{0,\mathrm{naive}}=
\sqrt{0{,}35(0{,}65)(1/80+1/80)}
\approx0{,}0754.
\]

\[
z_{\mathrm{naive}}
=\frac{0{,}20}{0{,}0754}
\approx2{,}65,\quad
p_{\mathrm{naive,2s}}\approx0{,}008.
\]

**Con số `p\approx0,008` là kết quả của phép tính sai giả định độc lập**, không phải p-value hợp lệ cho thiết kế ngẫu nhiên hóa theo chủ nhà này. Nó minh họa cách bỏ qua cụm có thể làm kết luận trông chắc chắn giả tạo.

### 6.3. Một phân tích theo cụm để tham khảo

Lấy **8 tỷ lệ chủ nhà** làm đơn vị. Hai nhóm có vector:

\[
r_C=(0{,}1,0{,}2,0{,}3,0{,}4),
\quad
r_T=(0{,}3,0{,}4,0{,}5,0{,}6).
\]

Phương sai mẫu trong **mỗi nhóm cụm**:

\[
s_C^2=s_T^2
=\frac{(0{,}15)^2+(0{,}05)^2
+(0{,}05)^2+(0{,}15)^2}{4-1}
=\frac{0{,}05}{3}
\approx0{,}01667.
\]

Sai số chuẩn Welch cho chênh lệch hai trung bình tỷ lệ theo cụm:

\[
SE_{\mathrm{cluster}}
=\sqrt{\frac{s_T^2}{4}+\frac{s_C^2}{4}}
\approx\sqrt{0{,}008333}
=\boxed{0{,}0913}.
\]

\[
t\approx\frac{0{,}20}{0{,}0913}
=\boxed{2{,}19},
\qquad df_{\mathrm{Welch}}\approx6.
\]

P-value hai phía theo tham chiếu t với 6 bậc tự do khoảng **0,071**, **khác rõ** so với p-value IID sai `\approx0,008`. Với chỉ **4 cụm mỗi nhánh**, bản thân xấp xỉ t cũng rất nhạy và **không tự là lựa chọn đáng tin cho báo cáo sản xuất**.

Khoảng t minh họa dùng `t_{0.975,6}\approx2{,}447`:

\[
0{,}20\pm2{,}447(0{,}0913)
\approx[-0{,}023;\ 0{,}423],
\]

tức xấp xỉ **−2,3 đến +42,3 điểm phần trăm**. Khoảng rất rộng: thiết kế **ít cụm**, dù có 160 opportunity.

### 6.4. Randomization inference đổi nhãn **cả chủ nhà**

Với 8 chủ nhà, chọn đều 4 treatment theo **quota cố định**, số phương án:

\[
|\Omega|=\binom84=\boxed{70}.
\]

Dưới **Fisher sharp null** cho outcome các chủ nhà (và các điều kiện can thiệp không giao thoa), có thể giữ nguyên tám giá trị tỷ lệ theo chủ, liệt kê **70** cách chọn bốn chủ treatment, tính cùng một thống kê chênh lệch trung bình theo cụm, rồi lấy tỷ lệ phương án ít nhất cực đoan như quan sát.

**Không** hoán vị nhãn của 160 booking opportunity. Nếu gán theo host và mỗi host có 20 opportunity, chỉ có **8 thực thể được gán**, không phải 160.

**Điều kiện của phép hoán vị:** 70 cách phải thực sự **đồng xác suất** theo thiết kế giả định chọn 4/8; nếu gán theo khối chủ nhà hoặc xác suất không đều, không gian gán/trọng số phải đổi. Kiểm định giữ outcome cố định là exact cho **sharp null** trong điều kiện hợp lệ, không tự exact cho mọi giả thuyết về hiệu ứng trung bình có dị biệt.

### 6.5. Khi số cụm lớn hơn và kích thước cụm khác nhau

Cân nhắc theo thiết kế:

- **Tổng hợp tại cấp cụm** rồi so hai nhóm, nếu estimand đúng là **trung bình trên chủ nhà**.
- **Regression với cluster-robust SE** tại **đơn vị được gán**, có thể dùng CR2/Satterthwaite hoặc kiểm định t theo cụm phù hợp với số cụm.
- **GEE hoặc mô hình phân cấp** nếu mục tiêu, phân phối, số cụm và giả định thích hợp.
- **Cluster bootstrap** lấy mẫu lại **nguyên cụm**, không lấy các booking độc lập; với rất ít cụm, bootstrap thông thường có thể không đáng tin.
- **Randomization inference ở cấp cụm**, đặc biệt khi số phân bổ hợp lệ đủ nhỏ để liệt kê; luôn khớp cơ chế gán thực tế.

Nếu mục tiêu là **trung bình trên booking opportunities**, không mặc định trọng số mỗi chủ như nhau khi kích thước cụm khác nhau. Nếu số opportunity chịu ảnh hưởng của treatment, chính **mẫu số** cũng là biến hậu can thiệp; cần xác định estimand, cách chuẩn hóa và phương pháp phù hợp trước khi so tỷ lệ.

### 6.6. Design effect chỉ là định hướng, không thay kiểm định

Nếu mỗi cụm có `m` quan sát và **intra-cluster correlation `\rho`** dương, xấp xỉ trong điều kiện đơn giản:

\[
DE\approx1+(m-1)\rho.
\]

Với `m=20`, `\rho=0{,}10`:

\[
DE\approx1+19(0{,}10)=\boxed{2{,}9}.
\]

Nhiều quan sát trong cùng cụm có thể chỉ đem lại lượng thông tin độc lập tương đương **ít hơn nhiều** so với cùng số quan sát độc lập. Nhưng `DE` không tự giải quyết vấn đề **số cụm rất ít**, kích thước cụm không đều, interference hay thiết kế gán có ràng buộc.

## 7. Phân tầng theo thị trường: giữ nguyên thiết kế khi kiểm định

Một A/B test user-level có thể randomize **trong từng thị trường**, thay vì chọn treatment từ toàn bộ người dùng. Thị trường là **block/stratum**, nhưng người dùng vẫn là đơn vị gán.

Đây là **ví dụ mới, tách khỏi ba bộ dữ liệu A–C**:

| Khối tiền can thiệp | Nhóm | Người được gán | Chuyển đổi | Tỷ lệ |
|---|---|---:|---:|---:|
| Người mới | Control | 100 | 10 | 10% |
| Người mới | Treatment | 100 | 15 | 15% |
| Quay lại | Control | 50 | 20 | 40% |
| Quay lại | Treatment | 50 | 21 | 42% |

Thiết kế giả định **cố định đúng quota** 100/100 ở stratum người mới và 50/50 ở người quay lại. Tổng cộng 300 user; trọng số quần thể theo stratum:

\[
w_{\mathrm{mới}}=\frac{200}{300}=\frac23,
\qquad
w_{\mathrm{quay\ lại}}=\frac{100}{300}=\frac13.
\]

Chênh lệch chuẩn hóa:

\[
\widehat\Delta_{\mathrm{strat}}
=\frac23(0{,}15-0{,}10)
+\frac13(0{,}42-0{,}40)
=\frac23(0{,}05)+\frac13(0{,}02)
=\boxed{0{,}04},
\]

tức **+4 điểm phần trăm**.

### 7.1. Hai tầng là strata, không phải hai cụm được gán

- **Người dùng** được randomize trong mỗi stratum; có 300 đơn vị gán theo giả định.
- Nếu **cả thị trường** được gán một phiên bản, khi đó chỉ có số thị trường là số đơn vị gán — **khác hoàn toàn**.
- Khi xác định phương sai cho ước lượng chuẩn hóa, dùng cấu trúc trong từng khối, ví dụ dưới xấp xỉ độc lập theo user:

\[
\widehat{\operatorname{Var}}(\widehat\Delta_{\mathrm{strat}})
=\sum_s w_s^2\left[
\frac{\hat p_{T,s}(1-\hat p_{T,s})}{n_{T,s}}+
\frac{\hat p_{C,s}(1-\hat p_{C,s})}{n_{C,s}}
\right].
\]

Đây là **xấp xỉ Wald**; để suy luận nghiêm ngặt cần xem estimand, cơ chế phân bổ cố định, hữu hạn quần thể và phương pháp CI/test được chọn. Không gắn mác “exact” cho công thức xấp xỉ.

### 7.2. Hoán vị phải giữ quota trong từng stratum

Nếu dùng randomization inference dưới sharp null cho **cơ chế quota cố định**, mỗi lần tái gán cần:

1. Chọn đúng **100 treatment từ 200 user mới**.
2. Chọn đúng **50 treatment từ 100 user quay lại**.
3. Tính **cùng một thống kê đã định** (chẳng hạn chênh lệch chuẩn hóa).
4. So thống kê quan sát với phân phối các phân bổ hợp lệ.

Không chọn tùy ý 150 treatment từ toàn bộ 300 người, vì cách đó cho phép quota từng tầng không đúng thiết kế. Nếu ban đầu dùng Bernoulli theo từng tầng, cần dùng đúng xác suất của thiết kế Bernoulli hoặc một điều kiện hóa hợp lệ được biện hộ.

### 7.3. Khi hiệu ứng khác nhau theo tầng

Một phép kiểm định tổng thể khác với việc xem riêng từng tầng. Nếu thử nhiều subgroup rồi chỉ chọn subgroup `p<0,05`, nguy cơ false discovery tăng. Nên:

- Chốt **primary effect** và trọng số quần thể trước.
- Định trước phân tích heterogeneity nào là **xác nhận**, phân tích nào chỉ **khám phá**.
- Nếu cần kiểm định **interaction** giữa treatment và stratum, dùng phương pháp phù hợp với thiết kế và cỡ mẫu, thay vì kết luận “hai tầng khác nhau” chỉ vì một p dưới ngưỡng, một p trên ngưỡng.

## 8. Switchback: randomize theo khung thời gian

Một nền tảng cho thuê có thể thay đổi **quy tắc hiển thị nguồn cung** ở cấp thành phố, ảnh hưởng đồng thời người dùng và chủ nhà. Randomize từng user có thể gây **interference** do họ chia sẻ inventory; một phương án là **switchback**: thành phố luân phiên treatment/control theo các khung thời gian được ngẫu nhiên hóa có ràng buộc.

Ví dụ giả định: sáu ngày; mỗi ngày có hai khung cùng độ dài, một khung treatment và một khung control, **thứ tự được chọn ngẫu nhiên trong từng ngày**. Trước khi đo cần làm rõ hiệu ứng tồn dư giữa hai khung.

| Day (khối) | Kết quả khung treatment | Kết quả khung control | Hiệu `d=T-C` |
|---|---:|---:|---:|
| D1 | 18 | 15 | +3 |
| D2 | 14 | 13 | +1 |
| D3 | 12 | 13 | −1 |
| D4 | 17 | 15 | +2 |
| D5 | 11 | 11 | 0 |
| D6 | 19 | 15 | +4 |

Outcome là **một metric tổng hợp mỗi khung**, không phải tỷ lệ conversion người dùng của các ví dụ trước. Trung bình hiệu **theo ngày**:

\[
\bar d=(3+1-1+2+0+4)/6
=\boxed{+1{,}5\ \text{đơn vị metric/khung}}.
\]

Để kiểm định, phải xem **ngày có độc lập hợp lý không**, điều kiện về thời gian, thứ tự khung, mùa vụ và **carryover**. Có thể dùng kiểm định theo **hiệu trong từng block ngày**, hoặc randomization inference **đổi thứ tự treatment/control trong ngày** nếu đó đúng là những phép gán ban đầu có thể xảy ra và giả thuyết sharp null thích hợp.

**Không làm:** lấy mọi request trong 12 khung, xáo nhãn request, rồi chạy z-test hai tỷ lệ như thể request được randomize. Nếu lịch treatment bắt buộc luân phiên theo quy tắc khác (ví dụ chỉ được hai chuỗi luân phiên toàn tuần), **không** được flip từng ngày độc lập khi mô phỏng.

Với **sáu ngày**, một khoảng CI hay p-value có thể rất không chắc chắn; nếu các ngày có tự tương quan, cách xem sáu hiệu ngày là IID cũng không chắc hợp lệ. Muốn triển khai cần thiết kế nhiều khối thời gian, washout và phân tích thời gian phù hợp.

## 9. Chọn phương pháp cho metric liên tục, số đếm và tỷ số

### 9.1. Doanh thu trên mỗi người được gán

Khi randomize theo user và muốn đo tổng tác động lên **doanh thu mỗi eligible user**, tạo:

\[
R_i=\text{tổng doanh thu hợp lệ của user }i
\text{ trong cửa sổ cố định}.
\]

User không tạo doanh thu có `R_i=0` **khi dữ liệu đầy đủ**, chứ không bị loại. So trung bình `R_i` giữa hai nhóm:

- Có thể dùng **Welch t-test** hoặc hồi quy trên user-level outcome với SE phù hợp trong điều kiện mẫu đủ.
- Nếu phân phối lệch mạnh/nhiều số 0, cần đánh giá khả năng xấp xỉ, các quan sát ngoại lệ và robustness; không mặc định transform log rồi diễn giải như hiệu ứng trên trung bình doanh thu gốc.
- Với gán theo host, vẫn cần tính uncertainty theo **host**, không theo từng người hoặc giao dịch.
- Với phân tầng, cần phản ánh block/trọng số; với nhiều lần đo trên user, cần mô hình phụ thuộc.

**Không** dùng t-test chỉ trên booking có giá trị tiền rồi tuyên bố đó là tác động lên doanh thu/user: số booking và xác suất có booking có thể bị treatment thay đổi.

### 9.2. Số booking mỗi người

Số booking trong 7 ngày là biến đếm `0,1,2,\dots`. Có thể xem xét phương pháp cho **trung bình số booking/user**, hoặc mô hình Poisson/negative binomial nếu phù hợp, nhưng:

- Kiểm tra **overdispersion**, nhiều số 0 và phụ thuộc theo user/cluster.
- Nếu treatment gán theo user, dữ liệu có thể được tổng hợp số booking/user trước.
- Mô hình đếm không giải quyết **selection/collider bias** nếu loại người không có booking.

### 9.3. Metric tỷ số và mẫu số ngẫu nhiên

Ví dụ:

\[
ABV=\frac{\text{tổng doanh thu}}{\text{số booking}}.
\]

Nếu treatment làm đổi **số booking**, mẫu số này là **hậu can thiệp**. Chênh lệch ABV vẫn có thể là KPI mô tả nhưng **không đồng nghĩa** với tác động lên doanh thu trên mỗi eligible user.

Nếu muốn ước lượng **tỷ số tổng của hai đại lượng**, cần phương pháp độ bất định cho tỷ số (ví dụ **delta method** hoặc **bootstrap ở đơn vị ngẫu nhiên hóa** nếu phù hợp). Nếu lấy tỷ số riêng mỗi user rồi trung bình, ta có thể đang tính **một estimand khác** với tỷ số của hai tổng, nhất là khi nhiều user có 0 booking.

### 9.4. Chỉ số theo phiên khi treatment gán theo người

Nếu muốn số click hoặc latency **trên phiên**:

- Các phiên của cùng người có thể phụ thuộc; không thể dùng z/t IID trên phiên mà bỏ `user_id`.
- Tổng số phiên có thể **do treatment gây thay đổi**, nên estimand theo phiên chịu thay đổi thành phần mẫu.
- Cần quyết định mục tiêu là **mỗi user**, **mỗi phiên được tạo ra dưới chính sách** hay một dạng weighted outcome khác; sau đó dùng mô hình phương sai và cách chọn mẫu phù hợp.

## 10. Python: ba phép kiểm định từ ba thí nghiệm độc lập

Các đoạn mã dưới đây dùng Python 3, NumPy và SciPy, dữ liệu **tự chứa**, chỉ minh họa phương pháp. Ví dụ matched-pair, cluster và user-level **không dùng chung người hay outcome**. Không cần file bên ngoài.

### 10.1. Hai tỷ lệ theo user-level assignment

```python
import math
from scipy.stats import norm

# Ví dụ A: một user = một đơn vị đã gán.
n_control, converted_control = 240, 48
n_treat, converted_treat = 240, 72

p_control = converted_control / n_control
p_treat = converted_treat / n_treat
effect = p_treat - p_control

p_pool = (
    converted_control + converted_treat
) / (n_control + n_treat)

se_null = math.sqrt(
    p_pool * (1 - p_pool)
    * (1 / n_control + 1 / n_treat)
)
z_stat = effect / se_null
p_two_sided = 2 * norm.sf(abs(z_stat))

# Wald CI cho hiệu tỷ lệ (SE không gộp).
se_effect = math.sqrt(
    p_control * (1 - p_control) / n_control
    + p_treat * (1 - p_treat) / n_treat
)
critical = norm.ppf(0.975)
wald_ci_95 = (
    effect - critical * se_effect,
    effect + critical * se_effect
)

assert math.isclose(p_control, 0.20)
assert math.isclose(p_treat, 0.30)
assert math.isclose(effect, 0.10)
assert math.isclose(p_two_sided, 0.0114, abs_tol=0.001)
assert 0 < wald_ci_95[0] < 0.04
assert wald_ci_95[1] > 0.17

print("User-level absolute lift:", effect)
print("Two-sided pooled-z p-value:", p_two_sided)
print("Wald CI for risk difference:", wald_ci_95)
```

**Không dùng hàm này** với mỗi dòng là event/booking của một user đã được gán nhiều lần, với matched-pair assignment hoặc khi treatment randomize ở cấp host.

### 10.2. Exact McNemar theo matched pairs

```python
from scipy.stats import binomtest

# Ví dụ B: 16 cặp đã tạo TRƯỚC randomization,
# một treatment và một control trong mỗi cặp.
both_convert = 3
treatment_only = 7
control_only = 1
neither_convert = 5

n_pairs = (
    both_convert + treatment_only
    + control_only + neither_convert
)
discordant = treatment_only + control_only

p_exact_mcnemar = binomtest(
    k=min(treatment_only, control_only),
    n=discordant,
    p=0.5,
    alternative="two-sided"
).pvalue

paired_effect = (
    (both_convert + treatment_only)
    - (both_convert + control_only)
) / n_pairs

assert n_pairs == 16
assert discordant == 8
assert math.isclose(paired_effect, 0.375)
assert math.isclose(p_exact_mcnemar, 18 / 256)

print("Paired risk difference:", paired_effect)
print("Exact McNemar p-value:", p_exact_mcnemar)
```

Đây là phép kiểm định dựa vào **cặp bất đồng**, không phải `Fisher exact` cho hai mẫu độc lập. Với cặp tạo **sau khi nhìn treatment/outcome**, suy luận ngẫu nhiên hóa theo cặp như ví dụ **không còn được bảo đảm**.

### 10.3. Cluster-level Welch và randomization inference theo chủ nhà

```python
from itertools import combinations

import numpy as np
from scipy.stats import ttest_ind

# Ví dụ C: mỗi host là một đơn vị đã randomize,
# mỗi host có 20 opportunity nhưng không có 20 lần gán.
control_cluster_rates = np.array([0.10, 0.20, 0.30, 0.40])
treat_cluster_rates = np.array([0.30, 0.40, 0.50, 0.60])

effect_cluster = (
    treat_cluster_rates.mean() - control_cluster_rates.mean()
)

# Chỉ là một xấp xỉ khi cụm độc lập, không quá lệch, v.v.
welch = ttest_ind(
    treat_cluster_rates, control_cluster_rates,
    equal_var=False
)

assert np.isclose(effect_cluster, 0.20)
assert 0.05 < welch.pvalue < 0.10

# Randomization inference cho Fisher sharp null,
# giả sử chọn đều 4 treatment trong 8 host.
all_cluster_rates = np.concatenate(
    [control_cluster_rates, treat_cluster_rates]
)
n_hosts = len(all_cluster_rates)
n_treated_hosts = 4

permuted_differences = []

for treated_host_idx in combinations(range(n_hosts), n_treated_hosts):
    treatment_mask = np.zeros(n_hosts, dtype=bool)
    treatment_mask[list(treated_host_idx)] = True

    t_stat = (
        all_cluster_rates[treatment_mask].mean()
        - all_cluster_rates[~treatment_mask].mean()
    )
    permuted_differences.append(t_stat)

permuted_differences = np.asarray(permuted_differences)
p_exact_sharp_null = np.mean(
    np.abs(permuted_differences)
    >= abs(effect_cluster) - 1e-12
)

assert len(permuted_differences) == 70
assert 0 < p_exact_sharp_null <= 1

print("Cluster-level difference:", effect_cluster)
print("Welch p from only 8 cluster outcomes:", welch.pvalue)
print("Exact randomization p (sharp null):", p_exact_sharp_null)
```

**Điểm cần đối chiếu:** `ttest_ind` dùng xấp xỉ thống kê t trên **tám tỷ lệ cụm**; vòng `combinations` dùng **70 cách chọn 4 trong 8 cụm** theo cơ chế fixed quota. Hai phương pháp dựa trên những giả định tham chiếu khác nhau, nên không yêu cầu p-value trùng nhau.

### 10.4. Chứng minh “z-test ngây thơ” là sai cho thiết kế này

```python
# CHỈ TÍNH ĐỂ NHẬN DIỆN SAI LẦM; không dùng để báo cáo thật.
n_opportunities_per_arm = 4 * 20
p_c_naive = 20 / 80
p_t_naive = 36 / 80
p_pool_naive = (20 + 36) / (80 + 80)

se_null_naive = math.sqrt(
    p_pool_naive * (1 - p_pool_naive)
    * (1 / 80 + 1 / 80)
)
z_naive = (p_t_naive - p_c_naive) / se_null_naive
p_naive = 2 * norm.sf(abs(z_naive))

assert n_opportunities_per_arm == 80
assert p_naive < 0.01

print("KHÔNG DÙNG: user/opportunity-level IID p =", p_naive)
```

Kết quả p nhỏ ở đoạn **cố tình sai** không phải bằng chứng tốt hơn. Nó chứng minh **tăng giả số đơn vị độc lập** có thể cho ra một kết luận quá mạnh so với thiết kế chỉ có tám cụm được gán.

## 11. R: đối chiếu các phép kiểm định tương ứng

R cơ bản có `pnorm()`, `binom.test()`, `t.test()` và `combn()` để tự dựng ví dụ. Các bộ dữ liệu độc lập như mục 10.

### 11.1. User-level two-proportion z-test

```r
# Ví dụ A: 240 user/nhóm, 48 và 72 chuyển đổi.
n_c <- 240
n_t <- 240
x_c <- 48
x_t <- 72

p_c <- x_c / n_c
p_t <- x_t / n_t
diff <- p_t - p_c

p_pool <- (x_c + x_t) / (n_c + n_t)
se_null <- sqrt(
  p_pool * (1 - p_pool) * (1 / n_c + 1 / n_t)
)
z <- diff / se_null
p_two <- 2 * pnorm(-abs(z))

se_diff <- sqrt(
  p_c * (1 - p_c) / n_c + p_t * (1 - p_t) / n_t
)
ci_wald <- diff + c(-1, 1) * qnorm(0.975) * se_diff

stopifnot(
  isTRUE(all.equal(diff, 0.10)),
  abs(p_two - 0.0114) < 0.001,
  ci_wald[1] > 0,
  ci_wald[1] < 0.04
)

print(list(
  effect_absolute = diff,
  pooled_z_pvalue_two_sided = p_two,
  wald_risk_difference_ci_95 = ci_wald
))
```

`prop.test(x=c(48,72),n=c(240,240),correct=FALSE)` có thể cho kiểm định chi-bình phương tương đương bình phương thống kê z trong trường hợp hai tỷ lệ không hiệu chỉnh liên tục; chú ý **thứ tự nhóm và dấu của CI** do hàm trả về. CI `prop.test` không mặc định là **Wald CI không gộp** vừa tự tính.

### 11.2. Exact McNemar qua phân phối nhị thức

```r
# Ví dụ B: 16 cặp, hai dạng bất đồng 7 và 1.
both <- 3L
treatment_only <- 7L
control_only <- 1L
neither <- 5L

n_pairs <- both + treatment_only + control_only + neither
n_discordant <- treatment_only + control_only

paired_effect <- (
  (both + treatment_only) - (both + control_only)
) / n_pairs

p_mcnemar_exact <- binom.test(
  x = min(treatment_only, control_only),
  n = n_discordant,
  p = 0.5,
  alternative = "two.sided"
)$p.value

stopifnot(
  n_pairs == 16L,
  n_discordant == 8L,
  isTRUE(all.equal(paired_effect, 0.375)),
  isTRUE(all.equal(p_mcnemar_exact, 18 / 256))
)

print(list(
  paired_effect = paired_effect,
  mcnemar_exact_p = p_mcnemar_exact
))
```

Có thể dùng `mcnemar.test()` với bảng 2×2 trong các trường hợp phù hợp, nhưng bản cơ bản thường trả **xấp xỉ chi-bình phương**, có thể kèm continuity correction. Đoạn `binom.test()` ở trên thể hiện **conditional exact McNemar** cần cho ví dụ ít cặp bất đồng.

### 11.3. Cluster-level inference

```r
# Ví dụ C: 8 host độc lập theo thiết kế, 4 mỗi arm.
control_cluster <- c(0.1, 0.2, 0.3, 0.4)
treat_cluster <- c(0.3, 0.4, 0.5, 0.6)

cluster_effect <- mean(treat_cluster) - mean(control_cluster)

welch <- t.test(
  treat_cluster,
  control_cluster,
  alternative = "two.sided",
  var.equal = FALSE
)

stopifnot(
  isTRUE(all.equal(cluster_effect, 0.20)),
  welch$p.value > 0.05,
  welch$p.value < 0.10
)

# Fisher sharp-null randomization inference:
# chỉ chọn 4 HOST trong 8 host, không xáo opportunity.
all_rates <- c(control_cluster, treat_cluster)
assignments <- combn(seq_along(all_rates), 4L)

randomization_stats <- apply(
  assignments,
  2L,
  function(treated_idx) {
    mean(all_rates[treated_idx]) -
      mean(all_rates[-treated_idx])
  }
)

p_sharp_null <- mean(
  abs(randomization_stats) >= abs(cluster_effect) - 1e-12
)

stopifnot(
  ncol(assignments) == 70L,
  length(randomization_stats) == 70L,
  p_sharp_null > 0,
  p_sharp_null <= 1
)

print(list(
  cluster_effect = cluster_effect,
  welch_p = welch$p.value,
  randomization_p_sharp_null = p_sharp_null
))
```

**Không gộp** tám tỷ lệ cụm này với bảng user-level `48/240` và `72/240`: đó là **hai nghiên cứu khác**, có đơn vị gán và câu hỏi suy luận khác nhau.

## 12. Thủ tục chọn test: một cây quyết định nhỏ

```mermaid
flowchart TD
    A["Xác nhận đơn vị ngẫu nhiên hóa và quy tắc gán"] --> B{"Một nhãn mỗi user hay gán theo cụm/thời gian?"}
    B -->|User, hai nhóm độc lập| C{"Outcome một dòng/user?"}
    C -->|Nhị phân| D["Hai tỷ lệ / randomization theo user"]
    C -->|Liên tục / số đếm| E["Welch / model theo user / randomization phù hợp"]
    C -->|Nhiều event/user| F["Chốt estimand rồi tổng hợp theo user hoặc xử lý phụ thuộc"]
    B -->|Một treatment trong mỗi cặp| G{"Outcome cặp?"}
    G -->|Nhị phân| H["Exact McNemar / hoán vị trong cặp"]
    G -->|Liên tục| I["Paired t / hoán vị trong cặp"]
    B -->|Cluster| J["Cluster-level hoặc cluster-robust; gán lại cả cụm"]
    B -->|Switchback| K["Giữ khối thời gian, thứ tự và carryover"]
    D --> L["Báo effect, CI, test, assumptions và guardrails"]
    E --> L
    F --> L
    H --> L
    I --> L
    J --> L
    K --> L
```

### 12.1. Ba câu hỏi quyết định phương pháp trong vài phút đầu

1. **Đơn vị nào được gán một nhãn không thể thay đổi?** Xem tài liệu và log assignment, không suy từ số dòng.
2. **Những quan sát nào còn liên quan sau khi biết nhãn?** Cùng user, cùng cặp, host, trường/cửa hàng hoặc khung thời gian?
3. **Estimand và thiết kế phân bổ là gì?** Tỷ lệ người dùng, doanh thu trên người, hiệu số trong cặp, trung bình theo host hay hiệu ứng theo booking được chuẩn hóa? Số treatment cố định trong từng block hay Bernoulli?

Nếu chưa trả lời được ba câu này, **chưa nên kết luận từ p-value** do một thư viện mặc định trả về.

## 13. Kiểm tra chất lượng dữ liệu trước khi diễn giải thống kê

Dù đã chọn đúng test, kết quả vẫn có thể sai nếu bảng phân tích không phản ánh thí nghiệm.

### 13.1. Cần có khóa và log nào?

| Dữ liệu | Kiểm tra bắt buộc |
|---|---|
| **Assignment** | `experiment_id`, `randomization_unit_id`, `assigned_arm`, `assigned_at`, version; một đơn vị không bị gán hai nhóm. |
| **Eligibility** | Điều kiện đủ tiêu chuẩn được xác định **trước assignment/exposure**, cùng cách đo ở cả hai nhánh. |
| **Strata và clusters** | `market_at_assignment`, `pair_id` hoặc `host_id` tại thời điểm gán, quota và xác suất gán. |
| **Outcome** | Cửa sổ theo dõi đủ, event ID không trùng, thống nhất định nghĩa hoàn tất/hủy/hoàn tiền. |
| **Exposure** | Có thể dùng chẩn đoán delivery, **không thay nhóm assignment trong ITT**. |
| **Missingness** | Tỷ lệ outcome thiếu và nguyên nhân theo arm, app version, thị trường và ngày. |
| **Guardrails** | Lỗi thanh toán, hủy, hỗ trợ, độ trễ; cách tính theo đúng cấp ngẫu nhiên hóa. |

### 13.2. Sample-ratio mismatch (SRM)

**SRM** là lệch bất thường giữa số đơn vị được ghi nhận ở các nhóm và tỷ lệ dự kiến. Nó là dấu hiệu **cần điều tra**:

- Nếu assignment là **Bernoulli 50:50 độc lập theo user**, số user treatment có dao động nhị thức; một kiểm tra tỷ lệ theo cơ chế phù hợp có thể phát hiện bất thường.
- Nếu thiết kế là **quota cố định 4/8 host**, kiểm tra **đúng bốn host treatment**, không áp kiểm định Bernoulli như thể số host treatment được tạo tự do.
- Nếu randomize **trong từng stratum**, đối soát tỷ lệ theo từng stratum; **tổng 50:50** vẫn có thể che lỗi một stratum.
- Nếu đã phân bổ đúng nhưng người treatment bị mất log assignment/outcome nhiều hơn, bảng **sau lọc** có thể lệch SRM dù dịch vụ randomize không lỗi.

Không giải quyết SRM bằng cách **xóa bớt người của nhóm lớn** cho cân số. Cần điều tra identity, rule eligibility, hash/feature flag, logging, ngày gán và pipeline.

### 13.3. Missing outcome khác với zero outcome

Nếu user đã có **đủ bảy ngày quan sát**, không có booking hợp lệ thì converted=0. Nếu telemetry bị mất hoặc user mới chỉ được gán **hai ngày**, outcome 7 ngày có thể **chưa quan sát được**.

Một matured-cohort cutoff có thể dựa vào **ngày gán trước khi biết outcome**, áp dụng đối xứng cho hai nhóm. Nếu thiếu dữ liệu **phụ thuộc treatment**, phân tích complete case đơn giản có thể phá tính so sánh ngay cả trong một thí nghiệm ngẫu nhiên.

## 14. Nhiều thử nghiệm, nhiều lần xem và kiểm định giả thuyết phù hợp

### 14.1. P-value không tự động là quyết định triển khai

Trong ví dụ A, p xấp xỉ **0,0114** cho kiểm định hai tỷ lệ, nhưng CI minh họa còn chứa hiệu ứng nhỏ hơn ngưỡng kinh doanh **+4 điểm phần trăm**. Vì vậy báo cáo phải có:

- Tỷ lệ của từng nhóm, **tử số/mẫu số theo đúng đơn vị**.
- Hiệu ứng **tuyệt đối** và **tương đối**, với đơn vị rõ.
- CI hoặc dạng độ bất định thích hợp theo thiết kế.
- Test, giả thuyết, cách tính p, hướng kiểm định, mức ý nghĩa và các giả định.
- MDE/ngưỡng lợi ích thực tế, chi phí rollout, guardrails và tình trạng chất lượng dữ liệu.

“`p<0,05`” không có nghĩa một tính năng chắc chắn cải thiện KPI trong mọi thị trường, và “`p>0,05`” không chứng minh hai nhóm tương đương.

### 14.2. Đọc theo thiết kế tuần tự, không chỉ kiểm định cố định

Nếu nhóm phân tích xem dashboard mỗi giờ và dừng khi `p<0,05`, một **fixed-horizon test** thông thường có thể mất mức kiểm soát false positives nếu quy tắc dừng phụ thuộc kết quả.

Có thể dùng:

- Kế hoạch một **ngày chốt dữ liệu cố định** đã định trước, có đủ cửa sổ outcome.
- **Group-sequential / alpha-spending** hoặc phương pháp sequential thích hợp.
- Với một số mục tiêu, **confidence sequence** hay randomization-based sequential procedures có bảo đảm phù hợp.

Không được tự thay `\alpha`, phía kiểm định, cỡ mẫu hoặc ngày chốt sau khi nhìn p chỉ để tạo kết luận thuận lợi.

### 14.3. Nhiều chỉ số và nhóm con

Một thí nghiệm có thể đo primary conversion, revenue/user, cancellation, latency, NPS và hàng chục phân khúc. Nếu chạy kiểm định xác nhận trên tất cả và chỉ báo p nhỏ nhất, phải xử lý **multiplicity** (family-wise error rate hoặc FDR theo mục tiêu), hoặc coi đó là phân tích **khám phá** và xác nhận trên dữ liệu mới.

Các chỉ số guardrail cần quy tắc vận hành riêng: một uplift conversion không bù được rủi ro nghiêm trọng về thanh toán hoặc quyền lợi người dùng.

### 14.4. Khi câu hỏi là “không kém hơn” hoặc “tương đương”

Để khẳng định treatment **không kém control quá một biên** hoặc **tương đương trong một biên**, phải định trước biên trên thang đo có ý nghĩa và dùng **non-inferiority/equivalence test** hoặc khoảng theo thiết kế.

Việc **không bác bỏ** `H_0:\Delta=0` trong một test hai phía thông thường **không phải** bằng chứng hai trải nghiệm bằng nhau.

## 15. Các lỗi diễn giải và lựa chọn test thường gặp

| Cách làm sai | Vì sao sai? | Cách xử lý |
|---|---|---|
| “Outcome 0/1 nên luôn dùng z-test hai tỷ lệ.” | Đơn vị gán có thể là cặp, cụm hoặc thời gian. | Chọn test theo **thiết kế trước, loại outcome sau**. |
| “Có 10.000 booking nghĩa n=10.000.” | Có thể chỉ 100 host được gán. | Xác định `randomization_unit_id` và phụ thuộc. |
| “Mỗi user có năm phiên nên nhân n lên năm.” | Pseudoreplication làm SE sai. | Một outcome/user hoặc mô hình phụ thuộc đúng estimand. |
| “User-level conversion và booking-level conversion là cùng KPI.” | Mẫu số, trọng số và câu hỏi kinh doanh khác. | Ghi công thức, grain và cửa sổ. |
| “Randomize theo cặp nhưng dùng independent t-test vẫn ổn.” | Bỏ cấu trúc cặp và nguồn ngẫu nhiên. | Paired t, McNemar hoặc randomization trong cặp. |
| “McNemar dùng tất cả 16 cặp như 16 bất đồng.” | McNemar dựa **hướng của cặp bất đồng**, không phải mọi cặp. | Đếm đúng `b,c` và dùng exact binomial khi thích hợp. |
| “Fisher exact 2×2 thay được McNemar.” | Fisher 2×2 thường cho **hai mẫu độc lập**; matched pairs có cấu trúc khác. | Chọn thủ tục theo thiết kế cặp. |
| “Chủ nhà được randomize nhưng SE robust theo booking là đủ.” | Mức độc lập là chủ; cluster theo booking không phản ánh host. | Xem cluster-level inference hoặc SE theo host. |
| “Dữ liệu có 8 host, nhưng 160 opportunity thì sample lớn.” | Số cụm độc lập vẫn chỉ là 8. | Báo số cụm, uncertainty và giới hạn power. |
| “Hoán vị từng booking trong cluster test cho p chính xác.” | Những phân bổ đó **không thể xảy ra** trong thiết kế gán theo host. | Hoán vị **cả host**. |
| “Tổng nhóm 50:50 thì mọi stratification đều được giữ.” | Quota trong strata có thể sai. | Kiểm tra assignment theo từng khối và hoán vị đúng quota. |
| “Hai tầng có p=0,04 và p=0,08 nên hiệu ứng giữa tầng khác nhau.” | Chênh lệch significance **không phải** kiểm định interaction. | Ước lượng và kiểm định chênh hiệu ứng giữa tầng. |
| “Cluster robust SE là đủ dù chỉ có hai cụm.” | Xấp xỉ cluster có thể rất kém khi số cụm nhỏ. | Thiết kế thêm cụm hoặc dùng phương pháp phù hợp với số cụm. |
| “Điểm trung bình theo host và tỷ lệ gộp booking luôn giống.” | Khi kích thước host khác nhau, hai estimand khác. | Chọn trọng số và định nghĩa quần thể mục tiêu. |
| “T-test trên doanh thu của những người đã mua hàng đo revenue/user.” | Đã điều kiện hóa theo hành vi hậu treatment. | Giữ cả người không mua, nếu outcome đầy đủ. |
| “Đã dùng Welch nên không cần kiểm tra cluster.” | Welch xử lý phương sai hai nhóm khác nhau, **không tự sửa phụ thuộc nội cụm**. | Dùng đúng cấp/SE theo cụm. |
| “AUC, R² cao nên causal test hợp lệ.” | Dự báo và nhận diện nhân quả là hai vấn đề khác. | Xác minh randomization, outcome, selection và interference. |
| “p-value nhỏ hơn thì hiệu ứng chắc chắn lớn hơn.” | P phụ thuộc cỡ mẫu, phương sai và test. | Báo effect, CI và điều kiện áp dụng. |
| “Nếu không bác bỏ null thì tính năng đã tương đương.” | Thiếu power vẫn có thể không phát hiện khác biệt thật. | Non-inferiority/equivalence với biên và kế hoạch riêng. |

## 16. Quy trình báo cáo kết quả A/B theo đơn vị được gán

```mermaid
flowchart TD
    A["Đọc experiment contract và assignment log"] --> B["Xác định đơn vị gán, strata/cặp/cụm/thời gian"]
    B --> C["Chốt estimand và primary outcome ở đúng grain"]
    C --> D["Kiểm tra đủ cửa sổ, missingness, SRM, contamination"]
    D --> E{"Thiết kế nào đã được thực hiện?"}
    E -->|User độc lập| F["Hai tỷ lệ / Welch / suy luận theo user"]
    E -->|Cặp| G["Paired t / exact McNemar / flip trong cặp"]
    E -->|Cluster| H["Cluster-level / cluster-robust / đổi cả cụm"]
    E -->|Switchback| I["Khối thời gian, tự tương quan, carryover"]
    E -->|Blocked| J["Phân tích trong block, trọng số, hoán vị giữ quota"]
    F --> K["Ước lượng hiệu ứng + CI + test đúng thiết kế"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["Đối chiếu ngưỡng kinh doanh và guardrails"]
    L --> M["Báo giới hạn, khuyến nghị và bước tiếp theo"]
```

### 16.1. Checklist trước khi ký báo cáo

1. **Experiment ID, version, eligibility:** được định nghĩa trước gán và có log đối soát.
2. **Randomization unit:** `user_id`, `host_id`, `pair_id`, thị trường hay thời gian, **không suy từ số dòng**.
3. **Phân bổ:** Bernoulli, fixed quota, cặp, stratified, switchback; các ràng buộc có được giữ không?
4. **Đơn vị phân tích:** mỗi đơn vị được gán có một outcome primary phù hợp chưa? Nếu nhiều dòng, phụ thuộc được xử lý thế nào?
5. **Estimand:** ITT theo assignment, trung bình per-user, per-host, hay tỷ số? Mẫu số có hậu treatment không?
6. **Quần thể và thời gian:** có đủ theo dõi, biết user nào chưa trưởng thành, missing outcome hay event bị nhân dòng không?
7. **Phép kiểm định:** được chọn theo cấp gán và dạng outcome, giả thuyết một/hai phía, `\alpha` đã định trước?
8. **SE và CI:** xấp xỉ IID, paired, stratified, cluster, time-dependent có phù hợp? Số cụm/cặp có đủ không?
9. **Randomization inference:** mọi lần hoán vị có đúng ràng buộc và xác suất gán thực không?
10. **SRM, logging và guardrail:** có sự cố khiến kết quả chưa thể diễn giải không?
11. **Multiplicity và sequential:** có nhiều test, nhiều lần xem, thay đổi quy tắc sau nhìn dữ liệu không?
12. **Khuyến nghị:** so hiệu ứng/CI với ngưỡng kinh tế, chi phí và rủi ro, không chỉ nhãn significance.

### 16.2. Mẫu báo cáo đúng ngữ cảnh của ví dụ A

> “Trong bộ dữ liệu giả định **480 người dùng đủ điều kiện**, thí nghiệm được ngẫu nhiên hóa theo **`user_id`**, có **240 control và 240 treatment**. Primary metric là mỗi người có **ít nhất một booking hợp lệ trong bảy ngày**. Tỷ lệ chuyển đổi control **48/240=20%**, treatment **72/240=30%**, chênh lệch **+10 điểm phần trăm** (+50% tương đối). Kiểm định z hai tỷ lệ độc lập hai phía cho **p≈0,0114** theo các giả định mẫu người dùng độc lập; khoảng Wald minh họa của chênh lệch **+2,3 đến +17,7 điểm phần trăm**. Khoảng này vẫn bao gồm các hiệu ứng dưới ngưỡng kinh doanh giả định **+4 điểm phần trăm**; trước khi quyết định triển khai cần đối soát logging, SRM, tình trạng theo dõi, guardrails và khả năng interference.”

### 16.3. Mẫu báo cáo đúng ngữ cảnh của ví dụ C

> “Trong bộ số giả định gán theo **tám chủ nhà**, treatment có tỷ lệ chuyển đổi opportunity trung bình theo host **45%** so với **25%** ở control, chênh lệch **+20 điểm phần trăm**. Chỉ có **4 host được gán mỗi nhánh**, nên phép kiểm định coi **160 opportunity độc lập** là không phù hợp. Một phép so sánh Welch minh họa trên **tám tỷ lệ host** cho `t≈2,19`, `p≈0,071` và độ bất định lớn; cần ưu tiên suy luận phản ánh **cơ chế gán host** và xem xét thêm số cụm trước khi quyết định. Không dùng p-value IID giả `≈0,008` để tuyên bố kết quả có ý nghĩa.”

## 17. Bài tập tự kiểm tra

Mọi bài là **tình huống học tập**. Ba bộ dữ liệu gán theo user, cặp và host được trình bày tách biệt; không trộn số người/booking giữa chúng.

**Bài 1 — Xác định cấp gán.** Treatment là thông báo được gán theo `user_id`, mỗi user có nhiều phiên. Randomization unit là gì? Vì sao `session_id` không phải `n` độc lập của conversion/user?

**Bài 2 — Two-proportion test.** Với control 48/240 và treatment 72/240, tính `\hat p_C`, `\hat p_T`, hiệu tuyệt đối theo điểm phần trăm và uplift tương đối.

**Bài 3 — SE null.** Trong ví dụ A, vì sao kiểm định z dưới `H_0:p_T=p_C` sử dụng `\hat p_{pool}`? Tính `SE_0` và z xấp xỉ.

**Bài 4 — CI và ngưỡng.** CI Wald minh họa của hiệu ứng user-level là khoảng +2,3 đến +17,7 điểm phần trăm. Nếu ngưỡng triển khai là +4 điểm phần trăm, khoảng này đủ loại trừ mọi hiệu ứng dưới +4 chưa?

**Bài 5 — Event vs user.** Một người có năm screen views, ba booking nhưng được gán treatment một lần. `converted_7d` bằng mấy? Người này đóng góp mấy quan sát vào metric converted/user?

**Bài 6 — Chọn Welch.** A/B gán theo user, outcome là doanh thu 7 ngày trên mỗi người đủ điều kiện. Nên loại user không mua hàng và t-test trên booking, hay xây doanh thu/user và so hai nhóm? Nêu giới hạn của Welch.

**Bài 7 — Ghép cặp.** Có 16 cặp, gồm 3 cặp cùng chuyển đổi, 7 cặp chỉ treatment chuyển đổi, 1 cặp chỉ control chuyển đổi và 5 cặp không chuyển đổi. Tính chuyển đổi của hai nhóm, hiệu tuyệt đối và số cặp bất đồng.

**Bài 8 — McNemar exact.** Với `b=7` và `c=1`, tính p exact hai phía từ `B\sim Binomial(8,0,5)`. Kết luận ở `\alpha=0,05` là gì?

**Bài 9 — Hai mẫu độc lập hay paired?** Vì sao không nên dùng kiểm định z của hai tỷ lệ độc lập cho 16 cặp đã được ghép **trước khi gán**? Nếu outcome cặp là thời gian liên tục, thường cân nhắc phép kiểm định nào?

**Bài 10 — Cluster size.** Thử nghiệm có tám host, mỗi host 20 booking opportunity. Có bao nhiêu đơn vị được randomize? Vì sao n=160 trong z-test IID là không phù hợp?

**Bài 11 — Độ bất định theo host.** Control cluster rates `(0,1;0,2;0,3;0,4)` và treatment `(0,3;0,4;0,5;0,6)`. Tính mean từng nhóm, SE Welch khi phương sai mẫu mỗi nhóm ≈0,01667 và so với SE ngây thơ ≈0,0754.

**Bài 12 — Exact assignment cluster.** Nếu chọn đồng xác suất đúng 4 treatment trong 8 host, có bao nhiêu phép gán hợp lệ? Tại sao hoán vị nhãn của 160 opportunity là sai?

**Bài 13 — Block randomization.** Thử nghiệm gán đúng 100/100 user mới và 50/50 user quay lại; uplift lần lượt +5 và +2 điểm phần trăm. Với trọng số 2/3 và 1/3, uplift chuẩn hóa là bao nhiêu?

**Bài 14 — Switchback.** Trong mỗi ngày randomize thứ tự hai khung control/treatment. Vì sao không được hoán vị nhãn từng request? Những ảnh hưởng thời gian nào cần kiểm tra trước khi dùng paired test?

**Bài 15 — Tỷ số.** ABV = doanh thu/booking có tự bằng doanh thu trên mỗi người eligible không? Khi treatment thay đổi số booking, điều gì xảy ra với mẫu số của ABV?

**Bài 16 — SRM.** Thiết kế gán cố định bốn host treatment trong tám host, nhưng log assignment chỉ ghi ba host treatment. Nên chạy binomial test 50:50 để kết luận đó là dao động ngẫu nhiên hay kiểm tra log/quota?

**Bài 17 — Missing outcome.** Dashboard chốt khi một số user chưa đủ 7 ngày. Có được cho họ converted=0 hoặc chọn chỉ user đã chuyển đổi sớm không? Nêu phương án đúng hơn.

**Bài 18 — Multiple looks.** Nhóm xem p mỗi giờ và dừng lần đầu p dưới 0,05. Điều gì xảy ra với bảo đảm mức ý nghĩa của fixed-horizon test? Nêu một hướng thiết kế hợp lệ.

**Bài 19 — Khác biệt theo nhóm con.** Treatment có p=0,04 ở HCM và p=0,08 ở HN. Có được kết luận treatment hiệu quả khác nhau giữa thị trường không? Cần kiểm định hay ước lượng gì?

**Bài 20 — Viết báo cáo.** Chọn **một** trong ví dụ A, B hoặc C. Viết 4–5 câu với unit randomization, tử số/mẫu số hay số cụm, effect, phép kiểm định thích hợp, giới hạn và hành động tiếp theo.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** `user_id` là đơn vị gán; các phiên cùng user không độc lập trong thiết kế, phải tính outcome theo user hoặc xử lý phụ thuộc đúng.
- **Bài 2:** Control 20%, treatment 30%, uplift tuyệt đối **+10 điểm phần trăm**, tương đối **+50%**.
- **Bài 3:** Dưới null giả định cùng một tỷ lệ `p` nên dùng `\hat p_{pool}=120/480=0,25`; `SE_0\approx0,03953`; `z\approx2,53`.
- **Bài 4:** **Chưa.** Khoảng vẫn có những hiệu ứng +2,3 tới +4 điểm phần trăm, dù loại trừ 0 theo xấp xỉ này.
- **Bài 5:** Converted=1, và người này tạo **một** outcome primary cho user-level ITT.
- **Bài 6:** Giữ đủ người đã gán, tính **doanh thu/user** (0 khi có dữ liệu đầy đủ và không có doanh thu), so bằng Welch/hồi quy hoặc phương pháp thiết kế phù hợp. Welch không tự chữa cluster, lệch dữ liệu hay selection.
- **Bài 7:** Treatment `10/16=62,5\%`, control `4/16=25\%`, hiệu **+37,5 điểm phần trăm**; cặp bất đồng `7+1=8`.
- **Bài 8:** `p=2(\binom80+\binom81)/2^8=18/256=0,0703125`; **không bác bỏ null** ở 5% theo thủ tục exact.
- **Bài 9:** Hai outcome trong mỗi cặp có liên hệ do cách ghép trước gán; dùng **McNemar exact** với nhị phân hoặc **paired t** trên hiệu cặp cho liên tục nếu giả định phù hợp.
- **Bài 10:** **8 host** được gán, không phải 160 opportunity. Outcome trong cùng host có thể tương quan và được nhận cùng treatment.
- **Bài 11:** Control 25%, treatment 45%, hiệu +20 điểm phần trăm; `SE_{\mathrm{cluster}}=\sqrt{0,01667/4+0,01667/4}\approx0,0913`. Naive SE ≈0,0754 bỏ qua cụm và có mô hình tham chiếu khác; không dùng nó để ra quyết định.
- **Bài 12:** `\binom84=70` cách. Chỉ được hoán vị **nhãn host**, mọi opportunity của host giữ cùng nhóm.
- **Bài 13:** `(2/3)(0,05)+(1/3)(0,02)=0,04` = **+4 điểm phần trăm**.
- **Bài 14:** Request không phải đơn vị gán, còn chịu ảnh hưởng inventory và thời gian; phải giữ lịch block, xem mùa vụ, tự tương quan, thứ tự, carryover và khoảng washout.
- **Bài 15:** **Không.** ABV là tỷ số doanh thu/booking, mẫu số booking có thể bị treatment tác động; hiệu ứng ABV khác tác động revenue/user.
- **Bài 16:** Kiểm tra **quy tắc quota cố định, log mất, identity, gán và exposure**. Với quota 4/8, ba host được ghi không phải “dao động hợp lệ” của fixed quota.
- **Bài 17:** Không. Dùng cutoff **trước kết quả** dựa trên `assigned_at` để chọn matured cohort hoặc phương pháp xử lý dữ liệu chưa đủ cửa sổ thích hợp; nghiên cứu missingness.
- **Bài 18:** Dừng theo p ở nhiều lần xem có thể tăng false positives nếu tiếp tục dùng kiểm định fixed-horizon. Dùng ngày chốt cố định hoặc phương pháp sequential đã định trước.
- **Bài 19:** Không. Sự khác nhau giữa hai mức significance **không** là bằng chứng hiệu ứng khác nhau; cần ước lượng và kiểm định **interaction/heterogeneity**.
- **Bài 20:** Đáp án phải khớp **unit/estimand/test**. Ví dụ A: unit=user, 48/240 vs 72/240, +10pp, z hai tỷ lệ xấp xỉ p=0,0114, CI Wald minh họa +2,3 đến +17,7pp, kiểm tra dữ liệu và guardrail. Ví dụ C: unit=host, 4 cụm/nhóm, +20pp, không lấy p IID trên 160 opportunity, báo bất định lớn và giới hạn số cụm.

</details>

## Ghi nhớ

- **Chọn phép kiểm định bắt đầu từ đơn vị được randomize và cơ chế gán**, không chỉ từ tên KPI, kiểu dữ liệu hay số dòng.
- **User-level** với outcome nhị phân thường dùng kiểm định hai tỷ lệ trên **mỗi user**; với liên tục có thể dùng Welch/hồi quy hoặc randomization inference phù hợp. **Nhiều phiên của cùng người không tạo thêm đơn vị gán.**
- **Matched pairs:** nhị phân dùng **exact McNemar** trên cặp bất đồng; liên tục dùng **paired t** hoặc đổi nhãn trong cặp nếu đúng thiết kế.
- **Cluster randomization:** suy luận ở **cấp cụm**, với phương sai, bậc tự do hoặc hoán vị phản ánh đơn vị gán. **Tám chủ nhà vẫn là tám đơn vị randomize**, dù có 160 booking opportunity.
- **Blocked và switchback:** giữ đúng quota theo stratum, lịch khung thời gian, sự phụ thuộc và carryover; không hoán vị nhãn theo dòng một cách tùy ý.
- **ITT, đúng grain, đủ kỳ theo dõi, chất lượng assignment/logging và SRM** là điều kiện cần trước mọi p-value có ý nghĩa.
- Kết quả A/B phải bao gồm **ước lượng hiệu ứng, khoảng bất định, phép kiểm định có giả định rõ, ngưỡng kinh doanh và guardrails**. Một p-value nhỏ không tự bảo đảm triển khai là quyết định đúng.

