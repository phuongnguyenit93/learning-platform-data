# Phân biệt hệ số hồi quy với tác động nhân quả

## Mục tiêu học tập

Một mô hình hồi quy cho thấy người dùng **nhận thông báo nhắc hoàn tất yêu cầu thuê** có tỷ lệ đặt thuê cao hơn **20 điểm phần trăm** so với người không nhận. Có nên kết luận: **“Gửi thông báo giúp tăng tỷ lệ đặt thuê 20 điểm phần trăm”**?

**Không thể kết luận chỉ từ hệ số hồi quy.** Nhóm vận hành có thể ưu tiên gửi thông báo cho những người đã có ý định thuê cao, trong khi những người này vốn dĩ cũng dễ đặt thuê hơn. Khi đó hệ số có thể phản ánh đồng thời **tác động thực sự của thông báo (nếu có)** và **khác biệt sẵn có giữa hai nhóm**.

Ở một bộ dữ liệu giả định gồm **20 người dùng**, chúng ta sẽ thấy:

- Hồi quy chỉ có biến nhận nhắc nhở cho hệ số **+0,20**, tức chênh lệch quan sát **+20 điểm phần trăm**.
- Khi điều chỉnh biến **ý định thuê cao đã đo trước khi gửi nhắc**, hệ số cho biến nhắc nhở chuyển thành **−0,25**, tức chênh lệch có điều kiện **−25 điểm phần trăm**.
- **Cả hai hệ số đều có thể được tính đúng về số học. Không hệ số nào tự động là tác động nhân quả.**

Sau bài học, bạn có thể:

1. Phân biệt **hệ số hồi quy mô tả mối liên hệ**, **ước lượng dự báo** và **ước lượng tác động nhân quả**.
2. Viết **estimand** dưới dạng kết quả tiềm năng `Y(1),Y(0)`, giải thích **ATE**, **ATT** và giới hạn quan sát phản thực.
3. Nhận diện **confounder**, **mediator**, **collider**, **reverse causality**, **selection bias** và sự khác biệt giữa **biến trước/sau can thiệp**.
4. Tính chênh lệch gộp, chênh lệch theo tầng và hệ số hồi quy đã điều chỉnh; giải thích một ví dụ **đảo dấu kiểu Simpson**.
5. Dùng **DAG** và giả định **consistency, conditional exchangeability, positivity, no interference** để đánh giá khi nào một hiệu ứng có thể được nhận diện.
6. Chọn giữa **thử nghiệm ngẫu nhiên**, **điều chỉnh hồi quy**, **matching/weighting**, **difference-in-differences**, **regression discontinuity** hoặc **instrumental variables** theo thiết kế dữ liệu và câu hỏi.
7. Viết và kiểm tra mã **Python/pandas/statsmodels** và **R** để không lẫn **chênh lệch quan sát** với **kết luận nhân quả**.

Nội dung thuộc chương **Hồi quy cho phân tích** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

**Toàn bộ dữ liệu, hành vi người dùng và các mức hiệu ứng trong bài là giả định phục vụ học tập; không phải số liệu thực tế của Rental App hay bất kỳ doanh nghiệp nào.**

## 1. Ba câu hỏi khác nhau: mô tả, dự báo và nhân quả

### 1.1. Hồi quy mô tả mối liên hệ

Trong hồi quy tuyến tính đơn giản:

\[
Y_i=\beta_0+\beta_1 X_i+\varepsilon_i,
\]

`\beta_1` mô tả độ thay đổi của **giá trị kỳ vọng tuyến tính được mô hình hóa** khi `X` tăng một đơn vị. Trong OLS với một biến giải thích, nó là hệ số của **phép chiếu tuyến tính** tốt nhất theo tiêu chuẩn bình phương sai số trên tập dữ liệu/mô hình.

Nếu `X` là biến 0/1 và hồi quy có hệ số chặn:

\[
\widehat{\beta}_1
=\overline{Y}_{X=1}-\overline{Y}_{X=0}.
\]

Đây là **chênh lệch trung bình quan sát giữa hai nhóm**, không tự chứng minh điều gì sẽ xảy ra **nếu ta chủ động đổi một người từ `X=0` sang `X=1`**.

### 1.2. Hồi quy dự báo

Một mô hình dự báo trả lời:

> “Với thông tin hiện có, xác suất người dùng này đặt thuê trong bảy ngày là bao nhiêu?”

Mô hình có thể dùng thời gian hoạt động, số lần xem trang, lịch sử tìm kiếm và nguồn truy cập. Nếu được đánh giá đúng theo thời gian và không rò rỉ nhãn, các biến này có thể giúp **dự báo tốt**.

Tuy nhiên, **tính hữu ích cho dự báo** không biến chúng thành **đòn bẩy nhân quả**. Ví dụ “số lần nhấn vào nút hỗ trợ” có thể dự báo tỷ lệ hủy đơn, nhưng bắt người dùng nhấn nút hỗ trợ nhiều hơn không nhất thiết làm tỷ lệ hủy tăng.

### 1.3. Phân tích nhân quả

Câu hỏi nhân quả là:

> “Với cùng những người dùng đủ điều kiện, nếu **can thiệp để gửi thông báo** thay vì **không gửi**, xác suất họ đặt thuê trong bảy ngày sẽ thay đổi bao nhiêu?”

Đây là câu hỏi về **kết quả dưới hai thế giới can thiệp khác nhau**. Để ước lượng được, cần **thiết kế nghiên cứu** và **giả định nhận diện**, không chỉ chọn thuật toán hồi quy.

| Mục tiêu | Ví dụ câu hỏi | Đầu ra thường gặp | Ngôn ngữ báo cáo phù hợp |
|---|---|---|---|
| **Mô tả** | Người nhận thông báo có CVR cao hơn bao nhiêu? | Chênh lệch tỷ lệ, hệ số OLS | “Có liên hệ”, “cao hơn trong dữ liệu”. |
| **Dự báo** | Người nào có khả năng đặt thuê cao trong tuần tới? | Xác suất dự báo, AUC, log loss, calibration | “Mô hình dự báo”, “độ chính xác trên tập kiểm tra”. |
| **Nhân quả** | Nếu gửi thêm thông báo, CVR **sẽ đổi** bao nhiêu? | ATE/ATT hoặc hiệu ứng theo phân khúc | “Tác động ước lượng” **chỉ khi giả định nhận diện được bảo vệ**. |

**Điểm mấu chốt:** Một hệ số có thể **rất có ý nghĩa thống kê**, mô hình có thể có **`R^2` cao**, nhưng vẫn trả lời **sai câu hỏi nhân quả**.

## 2. Tình huống xuyên suốt: thông báo nhắc thuê không được phân ngẫu nhiên

### 2.1. Định nghĩa câu hỏi trước khi phân tích

Giả sử nhóm vận hành chọn một số người dùng để gửi thông báo nhắc trong một ngày:

| Thành phần | Quy ước minh họa |
|---|---|
| **Đơn vị** | Một `user_id` đủ điều kiện, một dòng/người. |
| **Mốc thời gian `t_0`** | Thời điểm xác định đủ điều kiện và quyết định gửi/không gửi thông báo. |
| **Treatment `T`** | `reminder=1` nếu người dùng được chỉ định **nhận thông báo** tại `t_0`; `0` nếu không. |
| **Outcome `Y`** | `booked_7d=1` nếu có ít nhất một đặt thuê hợp lệ trong bảy ngày sau `t_0`, ngược lại 0 khi đã đủ thời gian quan sát. |
| **Biến nền `H`** | `high_intent=1` nếu điểm ý định thuê **được đo trước `t_0`** đạt ngưỡng cao; ngược lại 0. |
| **Quy trình gán T** | Nhóm vận hành **ưu tiên người có ý định cao**, không dùng ngẫu nhiên. |
| **Dữ liệu** | 20 người, không thiếu và không trùng trong ví dụ. |
| **Câu hỏi chính** | Nếu gửi thay vì không gửi nhắc nhở, xác suất đặt thuê thay đổi bao nhiêu? |

**Lưu ý về xử lý thời gian:** Người không nhận thông báo vẫn phải có **mốc `t_0` tương đương** để đo cửa sổ bảy ngày. Nếu nhóm nhận thông báo được theo dõi từ ngày gửi còn nhóm không nhận từ ngày đăng ký, khác biệt đo lường có thể tạo sai lệch.

### 2.2. Bảng đầy đủ 20 người dùng giả định

`H=1` chỉ nhóm có **ý định thuê cao trước thông báo**, `T=1` chỉ nhóm **được gửi thông báo**, `Y=1` nếu có **đặt thuê hợp lệ trong bảy ngày**.

| user_id | `H` | `T` | `Y` |
|---|---:|---:|---:|
| H101 | 1 | 1 | 1 |
| H102 | 1 | 1 | 1 |
| H103 | 1 | 1 | 1 |
| H104 | 1 | 1 | 1 |
| H105 | 1 | 1 | 1 |
| H106 | 1 | 1 | 1 |
| H107 | 1 | 1 | 0 |
| H108 | 1 | 1 | 0 |
| H001 | 1 | 0 | 1 |
| H002 | 1 | 0 | 1 |
| L101 | 0 | 1 | 0 |
| L102 | 0 | 1 | 0 |
| L001 | 0 | 0 | 1 |
| L002 | 0 | 0 | 1 |
| L003 | 0 | 0 | 0 |
| L004 | 0 | 0 | 0 |
| L005 | 0 | 0 | 0 |
| L006 | 0 | 0 | 0 |
| L007 | 0 | 0 | 0 |
| L008 | 0 | 0 | 0 |

Bốn ô của bảng khi gộp theo `H,T`:

| Ý định trước `t_0` | Có nhắc `T=1` | Không nhắc `T=0` |
|---|---:|---:|
| **Cao `H=1`** | **6 đặt thuê / 8 người = 75%** | **2/2 = 100%** |
| **Thấp `H=0`** | **0/2 = 0%** | **2/8 = 25%** |

Kiểm tra số học:

- Tổng **20 người**, 10 người `H=1` và 10 người `H=0`.
- **10 người nhận nhắc**: 8 ý định cao, 2 ý định thấp; có **6** đặt thuê.
- **10 người không nhận nhắc**: 2 ý định cao, 8 ý định thấp; có **4** đặt thuê.
- Có tất cả **10 người đặt thuê**.
- Các ô nhỏ như `0/2` và `2/2` được cố ý dùng để làm rõ logic. Đây **không phải mẫu đủ mạnh** để kết luận một chính sách thực tế có tác động tốt/xấu.

## 3. Hồi quy gộp cho hệ số +20 điểm phần trăm

### 3.1. Tỷ lệ quan sát theo treatment

Bỏ qua `H`, ta thấy:

\[
P_{\mathrm{obs}}(Y=1\mid T=1)=\frac6{10}=0{,}60.
\]

\[
P_{\mathrm{obs}}(Y=1\mid T=0)=\frac4{10}=0{,}40.
\]

Chênh lệch gộp:

\[
\widehat\Delta_{\mathrm{crude}}
=0{,}60-0{,}40
=\mathbf{+0{,}20}
=\mathbf{+20\text{ điểm phần trăm}}.
\]

Một báo cáo mô tả đúng có thể viết:

> “Trong 20 người dùng quan sát, nhóm được gửi thông báo có tỷ lệ đặt thuê 60%, cao hơn nhóm không được gửi (40%) **20 điểm phần trăm**.”

Không được thay bằng:

> “Thông báo **làm tăng** tỷ lệ đặt thuê 20 điểm phần trăm.”

Vì thông báo **không được phân ngẫu nhiên**, hai nhóm có cấu trúc ý định mua ban đầu rất khác nhau.

### 3.2. Hồi quy tuyến tính xác suất đơn giản

Với `Y` và `T` đều là biến nhị phân:

\[
Y_i=\alpha+\beta_{\mathrm{crude}}T_i+\varepsilon_i.
\]

Trong OLS có hệ số chặn:

\[
\widehat\alpha=\overline Y_{T=0}=0{,}40,\quad
\widehat\beta_{\mathrm{crude}}
=\overline Y_{T=1}-\overline Y_{T=0}
=\mathbf{+0{,}20}.
\]

Đây là **linear probability model (LPM)**. Khi `T` nhị phân, hệ số `0{,}20` có thể diễn giải **+20 điểm phần trăm của xác suất dự đoán tuyến tính** hoặc **chênh lệch trung bình quan sát**, chứ không phải **+20% tương đối**.

**Điều LPM không giải quyết:** Hệ số OLS dù có p-value rất nhỏ vẫn có thể bị nhiễu do nhóm được chọn khác nhau. Sai số chuẩn robust có thể giúp xử lý **heteroskedasticity** trong suy luận mô hình phù hợp, nhưng **không loại bỏ confounding**.

## 4. Phân tầng theo biến trước điều trị: dấu hệ số đổi chiều

### 4.1. So trong nhóm ý định thuê cao

Chỉ nhìn 10 người có `H=1`:

\[
\widehat P(Y=1\mid T=1,H=1)=\frac68=75\%.
\]

\[
\widehat P(Y=1\mid T=0,H=1)=\frac22=100\%.
\]

Chênh lệch trong tầng:

\[
\widehat\Delta_{H=1}=0{,}75-1{,}00
=\mathbf{-0{,}25=-25\text{ pp}}.
\]

### 4.2. So trong nhóm ý định thuê thấp

Chỉ nhìn 10 người có `H=0`:

\[
\widehat P(Y=1\mid T=1,H=0)=\frac02=0\%.
\]

\[
\widehat P(Y=1\mid T=0,H=0)=\frac28=25\%.
\]

\[
\widehat\Delta_{H=0}=0-0{,}25
=\mathbf{-0{,}25=-25\text{ pp}}.
\]

**Cả hai tầng** đều có chênh lệch quan sát **−25 pp**, trong khi số liệu gộp cho **+20 pp**.

### 4.3. Vì sao có đảo chiều kiểu Simpson?

| Cơ cấu người dùng | Nhóm được nhắc | Nhóm không được nhắc |
|---|---:|---:|
| Ý định cao | **8/10 = 80%** | **2/10 = 20%** |
| Ý định thấp | **2/10 = 20%** | **8/10 = 80%** |

Nhóm được nhắc có **nhiều người ý định cao hơn hẳn**. Người ý định cao cũng có tỷ lệ đặt thuê cao hơn ở cả hai nhóm thông báo. Khi gộp, sự chênh lệch **cơ cấu** đủ lớn để làm chênh lệch thô đảo dấu so với chênh lệch trong từng tầng.

Đây là một ví dụ **Simpson's paradox / reversal**: một mối liên hệ gộp có thể khác dấu với các mối liên hệ theo nhóm. Không phải nghịch lý logic; mỗi con số có **mẫu số và cơ cấu trọng số khác nhau**.

### 4.4. Hồi quy có điều chỉnh `H`

Mô hình:

\[
Y_i
=\alpha+\beta_{\mathrm{adj}}T_i
+\gamma H_i+\varepsilon_i.
\]

Trong bộ dữ liệu được thiết kế để hai chênh lệch theo tầng bằng nhau:

\[
\widehat\alpha=0{,}25,\qquad
\widehat\beta_{\mathrm{adj}}=\mathbf{-0{,}25},\qquad
\widehat\gamma=\mathbf{+0{,}75}.
\]

Kiểm tra bốn dự đoán:

| `H` | `T` | Dự đoán `0,25−0,25T+0,75H` | Tỷ lệ thực trong ô |
|---:|---:|---:|---:|
| 0 | 0 | **0,25** | **2/8 = 0,25** |
| 0 | 1 | **0,00** | **0/2 = 0,00** |
| 1 | 0 | **1,00** | **2/2 = 1,00** |
| 1 | 1 | **0,75** | **6/8 = 0,75** |

Do đó mô hình có thể khớp chính xác **trung bình ở bốn ô**. Tuy nhiên, các kết quả thực tế ở cấp người dùng vẫn là 0/1 nên mô hình không “dự đoán chính xác từng người”.

**Điều có thể nói:** “Sau khi đưa `high_intent` đã đo trước vào hồi quy tuyến tính, hệ số của thông báo là **−0,25** trong bộ dữ liệu giả định.”

**Điều chưa được phép nói:** “Thông báo **gây giảm** chuyển đổi 25 pp.” Để gọi hệ số đã điều chỉnh là tác động, ta phải bảo vệ **các điều kiện nhận diện nhân quả**; điều chỉnh một biến có thể chưa xử lý tất cả khác biệt sẵn có.

### 4.5. Chuẩn hóa theo một cơ cấu đích giống nhau

Trong **tổng thể minh họa**, 10/20 người `H=1` và 10/20 người `H=0`. Nếu tính tỷ lệ của mỗi treatment theo **cùng cơ cấu 50% cao, 50% thấp**:

\[
\widehat p^{\mathrm{std}}_1
=0{,}5\times0{,}75
+0{,}5\times0
=\mathbf{0{,}375}.
\]

\[
\widehat p^{\mathrm{std}}_0
=0{,}5\times1
+0{,}5\times0{,}25
=\mathbf{0{,}625}.
\]

\[
\widehat\Delta_{\mathrm{std}}
=0{,}375-0{,}625
=\mathbf{-0{,}25}.
\]

Đây là **chênh lệch tỷ lệ đã chuẩn hóa trên cơ cấu H của 20 người**, trùng với hệ số hồi quy đã điều chỉnh vì **chênh lệch theo tầng bằng nhau**. Trong dữ liệu khác, mô hình tuyến tính không tương tác có thể không khớp hiệu ứng từng tầng, và việc chuẩn hóa cần cân nhắc **cơ cấu đích phù hợp**.

Việc chuẩn hóa giúp so các nhóm theo cùng cơ cấu `H`, nhưng **không tự bảo đảm đây là tác động nhân quả** nếu có yếu tố gây nhiễu chưa được đo.

## 5. Tách đại lượng toán học: công thức omitted-variable bias

### 5.1. Vì sao bỏ `H` làm hệ số đổi dấu?

Giả sử một mô hình tuyến tính mô tả các trung bình có điều kiện:

\[
E[Y\mid T,H]
=\alpha+\tau T+\gamma H.
\]

Nếu hồi quy `Y` chỉ theo `T`, hệ số tổng quát của phép chiếu tuyến tính đơn (khi các phương sai xác định) thỏa:

\[
\beta_{\mathrm{crude}}
=\tau
+\gamma\frac{\operatorname{Cov}(T,H)}
{\operatorname{Var}(T)}.
\]

Phần thứ hai thường được gọi là **omitted-variable bias term** trong bối cảnh mô hình hồi quy bỏ biến `H`. Trong bộ dữ liệu:

- `E[T]=10/20=0{,}5`.
- `E[H]=10/20=0{,}5`.
- `E[TH]=8/20=0{,}4`, vì có 8 người vừa `T=1` vừa `H=1`.
- `\operatorname{Cov}(T,H)=0{,}4-0{,}5\times0{,}5=0{,}15`.
- `\operatorname{Var}(T)=0{,}5(1-0{,}5)=0{,}25`.
- `\gamma=0{,}75` từ mô hình có `H`.

Suy ra:

\[
\beta_{\mathrm{crude}}
=-0{,}25+0{,}75\times
\frac{0{,}15}{0{,}25}
=-0{,}25+0{,}45
=\boxed{\mathbf{+0{,}20}}.
\]

**Phần chênh `+0,45` không phải tác động của thông báo**; đó là thành phần liên hệ do **cấu trúc ý định cao xuất hiện nhiều trong nhóm được nhắc** dưới mô hình hồi quy này.

### 5.2. Cẩn thận với tên gọi “bias”

Công thức trên là **đẳng thức đại số về hai hệ số của phép chiếu tuyến tính** trong các điều kiện đã nêu. Nó không tự xác nhận rằng `\tau=-0{,}25` là **tác động nhân quả**. Nếu `H` là một biến chưa đủ để xử lý nhiễu, hệ số `\tau` vẫn có thể chệch so với ATE.

**Định hướng đúng:** Công thức giải thích *vì sao hệ số thay đổi khi thêm biến*, còn **lập luận về nhân quả** cần dựa trên cơ chế gán treatment, kiến thức miền, DAG và giả định có thể biện minh.

### 5.3. “Giữ các biến khác không đổi” chưa phải “can thiệp”

Người học thường nghe: “Hệ số `\beta_T` biểu thị ảnh hưởng của `T` khi **giữ `H` không đổi**.” Trong hồi quy, câu này mô tả **so sánh điều kiện theo mô hình**. Nó không nói ta đã **thao tác gửi thông báo** cho cùng một người trong hai thế giới.

Nếu quyết định gửi thông báo còn phụ thuộc ngân sách, loại thuê, mức độ phản hồi nhân viên hoặc tín hiệu không ghi lại, “giữ `H` không đổi” vẫn **chưa giữ hết các nguyên nhân chung**.

## 6. Tác động nhân quả là gì? Khung kết quả tiềm năng

### 6.1. Hai kết quả tiềm năng

Với mỗi người dùng `i`, xét:

- `Y_i(1)`: kết quả đặt thuê trong 7 ngày **nếu người đó được gửi thông báo** tại `t_0`.
- `Y_i(0)`: kết quả **nếu người đó không được gửi thông báo**, trong cùng điều kiện nghiên cứu.

Tác động cá nhân:

\[
\tau_i=Y_i(1)-Y_i(0).
\]

Nếu outcome 0/1, `\tau_i` có thể là `-1`, `0` hoặc `+1` trong ví dụ potential outcomes nhị phân; không thể quan sát trực tiếp cả hai kết quả cho cùng người ở cùng thời điểm.

**Fundamental problem of causal inference:** Ta chỉ quan sát kết quả thuộc phương án thực nhận:

\[
Y_i=T_iY_i(1)+(1-T_i)Y_i(0),
\]

khi thỏa **consistency** và treatment được xác định rõ. Kết quả còn lại là **counterfactual** không được quan sát.

### 6.2. ATE, ATT và ATC

Các estimand phổ biến:

\[
\operatorname{ATE}
=E[Y(1)-Y(0)].
\]

\[
\operatorname{ATT}
=E[Y(1)-Y(0)\mid T=1].
\]

\[
\operatorname{ATC}
=E[Y(1)-Y(0)\mid T=0].
\]

**ATE**: tác động trung bình trên toàn population mục tiêu.

**ATT**: tác động trung bình trên nhóm đã nhận treatment.

**ATC**: tác động trung bình trên nhóm không nhận treatment.

Khi hiệu ứng khác nhau giữa những người ý định cao và thấp, ba estimand này có thể **khác nhau** vì trọng số thành phần khác nhau. Cần chọn estimand theo quyết định: gửi cho **tất cả người đủ điều kiện**, chỉ những người **đã nhận**, hay nhóm **chưa từng nhận**.

### 6.3. Ví dụ giả định để thấy phản thực không quan sát được

Để minh họa về mặt lý thuyết, giả sử một “người quan sát toàn tri” biết **cả hai potential outcomes** của bốn người sau:

| Người | `Y_i(0)` nếu không gửi | `Y_i(1)` nếu gửi | `\tau_i=Y_i(1)-Y_i(0)` |
|---|---:|---:|---:|
| C01 | 0 | 1 | +1 |
| C02 | 1 | 1 | 0 |
| C03 | 0 | 0 | 0 |
| C04 | 1 | 0 | −1 |
| **ATE của bốn người** | — | — | **(1+0+0−1)/4 = 0** |

Giả sử ngẫu nhiên một lần phân `C01,C02` vào gửi, `C03,C04` vào không gửi. Ta **chỉ quan sát**:

- Nhóm gửi: `Y(1)=(1,1)` → **100%** đặt thuê.
- Nhóm không gửi: `Y(0)=(0,1)` → **50%** đặt thuê.
- Chênh lệch quan sát **+50 pp**, dù **ATE thật của bốn người giả định là 0**.

**Không mâu thuẫn:** Trong một lần ngẫu nhiên hóa **với mẫu rất nhỏ**, chênh lệch ước lượng có thể khác tác động thật do **biến động phân nhóm ngẫu nhiên**. Thiết kế ngẫu nhiên giúp ước lượng có các thuộc tính tốt **qua các lần phân ngẫu nhiên**, không bảo đảm mỗi lần đều đúng chính xác.

Đây là **bộ bốn người lý thuyết độc lập** với bộ 20 người ở mục 2; **không cộng gộp** chúng vào cùng thống kê.

### 6.4. Vì sao hồi quy không tự nhìn thấy `Y(0)` của người đã nhận?

Dữ liệu chỉ có `Y_i` trong treatment mà người dùng thực nhận. Không một lệnh `lm()` hoặc `ols()` nào tự tái tạo hoàn toàn potential outcome chưa quan sát.

Một ước lượng có diễn giải nhân quả chỉ khi **phương pháp và giả định** cho phép dùng dữ liệu của nhóm khác để đại diện hợp lý cho phản thực bị thiếu.

## 7. DAG: khi nào nên và không nên điều chỉnh biến?

**Directed acyclic graph (DAG)** là sơ đồ mũi tên thể hiện những giả định nhân quả cần thảo luận. DAG không tự được suy ra từ dữ liệu; các mũi tên dựa vào hiểu biết quy trình sản phẩm và thời điểm đo.

### 7.1. Confounder trước treatment

Trong tình huống chính:

```mermaid
flowchart LR
    H["H: Ý định thuê trước t0"] --> T["T: Nhận thông báo"]
    H --> Y["Y: Đặt thuê trong 7 ngày"]
    T --> Y
    U["U: Yếu tố khác chưa đo"] -.-> T
    U -.-> Y
```

Đường:

\[
T\leftarrow H\rightarrow Y
\]

là **backdoor path**: `H` là **nguyên nhân chung** của việc nhận thông báo và việc đặt thuê. Nếu `H` được đo đúng trước treatment, điều chỉnh `H` có thể chặn **đường gây nhiễu qua H**.

Nhưng nếu có `U` là nguyên nhân chung chưa được đo, đường:

\[
T\leftarrow U\rightarrow Y
\]

vẫn còn mở. Vì vậy **hệ số −25 pp sau khi chỉnh H chưa phải bằng chứng rằng tác động nhân quả âm**.

### 7.2. Mediator là biến nằm trên đường tác động

Giả sử thông báo khiến người dùng **mở lại trang thuê**, rồi từ đó tăng booking:

```mermaid
flowchart LR
    T["T: Gửi thông báo"] --> M["M: Mở lại trang sau t0"]
    M --> Y["Y: Có đặt thuê"]
    T --> Y
```

Nếu muốn ước lượng **total effect** của thông báo, điều chỉnh `M` có thể **chặn một phần tác động gián tiếp `T→M→Y`**. Khi đó hệ số `T` trong hồi quy có `M` trả lời một câu hỏi **khác** hoặc bị sai lệch vì các yếu tố liên quan đến mediator.

Không được đưa mọi biến có tương quan với outcome vào hồi quy chỉ vì nó làm `R^2` cao hơn. Cần biết biến được đo **trước hay sau treatment** và nằm ở đâu trong cơ chế nhân quả.

### 7.3. Collider và thiên lệch do điều kiện hóa

Giả sử người dùng **gọi hỗ trợ sau thông báo** do:

- Có thông báo khiến họ chú ý hơn.
- Có một **vướng mắc phức tạp `U`** khiến họ phải nhờ hỗ trợ; `U` cũng ảnh hưởng booking.

```mermaid
flowchart LR
    T["T: Thông báo"] --> C["C: Liên hệ hỗ trợ sau t0"]
    U["U: Vướng mắc tiềm ẩn"] --> C
    U --> Y["Y: Đặt thuê"]
    T --> Y
```

`C` là **collider** trên đường `T→C←U`. Điều chỉnh `C`, hoặc chỉ phân tích người **đã gọi hỗ trợ**, có thể tạo **liên hệ giả giữa `T` và `U`** và làm hỏng suy luận nhân quả.

**Mẹo nhận diện:** Với mỗi biến dự định đưa vào hồi quy, hãy hỏi:

1. Biến xuất hiện **trước hay sau `t_0`**?
2. Nó có thể **ảnh hưởng cả treatment lẫn outcome** không?
3. Nó có thể là **hậu quả của treatment** không?
4. Nó có thể là **hậu quả chung của treatment và một nguyên nhân khác** không?
5. Điều chỉnh nó nhằm ước lượng **total effect** hay một hiệu ứng trực tiếp khác?

### 7.4. Reverse causality và selection bias

**Reverse causality:** Ví dụ người dùng đã có hành vi đặt thuê rồi mới được hệ thống đánh dấu “đã tiếp cận chiến dịch”. Nếu thời gian đo sai, outcome có thể xảy ra **trước treatment**. Khi đó một hệ số dương có thể phản ánh **đặt thuê dẫn đến ghi nhận tiếp cận**, không phải chiến dịch gây đặt thuê.

**Selection bias:** Nếu chỉ giữ người **mở email thông báo**, `open` có thể bị ảnh hưởng bởi treatment và mức quan tâm sẵn có. Việc loại những người không mở làm nhóm phân tích khác nhóm được phân ngẫu nhiên, dễ phát sinh **post-treatment selection**. Trong A/B test, phân tích theo **nhóm được gán (ITT)** thường là điểm khởi đầu rõ ràng cho hiệu ứng của **chính sách gán**.

## 8. Các điều kiện để điều chỉnh hồi quy có thể nhận diện tác động

Nếu không có phân ngẫu nhiên và muốn dùng dữ liệu quan sát để ước lượng ATE, phương pháp điều chỉnh theo tập biến nền `X` cần những giả định mạnh.

### 8.1. Consistency và treatment được định nghĩa rõ

`Y=Y(T)` nếu treatment thực nhận được xác định rõ và tương ứng với potential outcomes.

“Nhận thông báo” phải rõ **nội dung, thời điểm, kênh, tần suất và phiên bản**. Nếu nhóm `T=1` gồm những người nhận 10 loại thông báo khác nhau, câu hỏi “tác động của gửi một thông báo” có thể không có treatment thống nhất.

### 8.2. Conditional exchangeability — không còn nhiễu chưa đo sau khi chỉnh

Giả định:

\[
(Y(0),Y(1))\perp T\mid X.
\]

Nói đơn giản: sau khi điều chỉnh **đúng tập biến trước điều trị `X`**, việc người dùng nhận hay không nhận thông báo **không còn liên quan đến hai kết quả tiềm năng của họ**.

Trong tình huống 20 người, chỉnh `H` chỉ đủ nếu **không còn nguyên nhân chung quan trọng khác**, `H` được đo đúng và mô hình điều chỉnh phản ánh đúng quan hệ. Dữ liệu 20 dòng **không thể tự chứng minh** không có confounder chưa đo.

### 8.3. Positivity/overlap — cùng mức biến nền phải có cơ hội nhận cả hai phương án

Với mọi tổ hợp `X` có mặt trong population mục tiêu:

\[
0<P(T=1\mid X=x)<1.
\]

Trong bảng giả định:

\[
P_{\mathrm{obs}}(T=1\mid H=1)=8/10=0{,}8;
\]

\[
P_{\mathrm{obs}}(T=1\mid H=0)=2/10=0{,}2.
\]

Hai tầng đều **có cả treatment và control**, nên có overlap theo biến `H` trong bảng. Nhưng mỗi tầng có một ô chỉ **2 người**, gây **bất định lớn**; overlap theo một biến không chứng minh overlap theo **mọi yếu tố nền quan trọng**.

Nếu tất cả người ý định cao đều được nhắc, không có người ý định cao nào ở control để so. Hồi quy có thể vẫn trả số bằng **ngoại suy mô hình**, nhưng dữ liệu **không trực tiếp nhận diện** hiệu ứng của nhắc nhở cho nhóm đó theo cách so sánh cùng `H`.

### 8.4. Không ảnh hưởng chéo (no interference) hoặc phải mô hình hóa ảnh hưởng

Potential outcome `Y_i(t)` đơn giản giả định kết quả của người `i` không thay đổi tùy treatment của **người khác**. Trên sàn cho thuê, người dùng có thể **cạnh tranh cùng một nguồn cung**; gửi thông báo cho một người có thể khiến một người khác mất cơ hội đặt thuê.

Nếu có **interference**, cần định nghĩa lại estimand (chẳng hạn tác động ở mức thị trường/cụm) và thiết kế/mô hình thích hợp. Một OLS ở cấp người dùng có thể không mô tả tác động triển khai toàn diện.

### 8.5. Đặc tả mô hình và đo lường phù hợp

Ngay cả khi `X` đủ để chặn confounding, cần ước lượng đúng:

- Nếu `E[Y\mid T,X]` có quan hệ **phi tuyến**, hồi quy tuyến tính chỉ với các biến tuyến tính có thể sai đặc tả.
- Nếu hiệu ứng khác nhau theo `X`, mô hình không có **tương tác `T\times X`** có thể gộp không phù hợp.
- Đo sai confounder hoặc outcome có thể làm điều chỉnh còn nhiễu.
- Cần xử lý thiếu dữ liệu, censoring, sự kiện đến muộn và mẫu không đại diện.

**Nhận diện** là vấn đề thiết kế/giả định; **ước lượng** là vấn đề mô hình/thủ tục; **suy luận** là vấn đề uncertainty. Đừng dùng kết quả tốt ở một bước để coi như đã giải quyết hai bước còn lại.

## 9. Khi nào một hệ số hồi quy có thể mang diễn giải nhân quả?

### 9.1. Thử nghiệm ngẫu nhiên hợp lệ

Trong **randomized controlled trial/A-B test**, việc gán `T` ngẫu nhiên ở cấp đúng đơn vị có thể tạo:

\[
T\perp(Y(0),Y(1))
\]

**theo thiết kế** (trong quần thể và điều kiện thử nghiệm), thay vì giả định dựa hoàn toàn trên các biến nền đã đo.

Với một treatment 0/1, một hồi quy:

\[
Y_i=\alpha+\tau T_i+\varepsilon_i
\]

có hệ số treatment bằng **chênh lệch trung bình quan sát giữa hai nhóm**, là estimator tự nhiên cho **tác động trung bình của việc được phân nhóm** dưới randomization và các điều kiện thích hợp.

**Randomization không bảo đảm** chênh lệch quan sát bằng ATE chính xác ở một mẫu hữu hạn. Nó giúp ước lượng không chệch hoặc có tính chất tốt **theo cơ chế phân ngẫu nhiên**, kèm độ bất định cần báo.

### 9.2. Vẫn cần kiểm soát những gì trong A/B test?

| Nguy cơ | Câu hỏi kiểm tra |
|---|---|
| **Sample ratio mismatch (SRM)** | Số được gán A/B có đúng tỷ lệ thiết kế hay không, hoặc có vấn đề phân nhóm/tracking? |
| **Attrition/missing** | Có mất outcome có hệ thống khác nhau giữa A/B không? |
| **Post-treatment selection** | Có chỉ giữ người đã mở thông báo/đã truy cập không? |
| **Cửa sổ đo** | Các cohort đã có đủ 7 ngày và dữ liệu đến muộn chưa? |
| **Unit** | Random theo người nhưng phân tích mọi session như độc lập không? |
| **Interference** | Hai người cùng tranh một tài sản có làm nhiễu tác động không? |
| **Multiple testing/peeking** | Có dừng khi p-value vừa nhỏ hoặc thử nhiều phân khúc rồi chọn kết quả đẹp không? |
| **External validity** | Người trong test có đại diện cho population triển khai rộng không? |

Đưa covariate **đo trước treatment** vào hồi quy của một thử nghiệm ngẫu nhiên có thể giúp tăng độ chính xác nếu được đặc tả đúng, nhưng **không phải cách chữa lỗi phân nhóm hoặc missing**. Khi điều chỉnh dùng mô hình phi tuyến, cần xác định estimand và **marginalization** phù hợp.

### 9.3. Treatment được gán và treatment thực nhận khác nhau

Ví dụ:

- `Z`: được **gán** vào nhóm gửi.
- `D`: có **thực nhận/hiển thị** thông báo hay không.
- `Y`: outcome đặt thuê.

Nếu vài người được gán gửi nhưng không thấy thông báo, chênh lệch theo `Z` thường là **intention-to-treat (ITT) effect**, tác động của **chính sách phân nhóm**. Hồi quy `Y` theo `D` như quan sát thông thường có thể bị nhiễu vì người **thực nhận** khác người **không nhận**.

Muốn ước lượng **tác động treatment thực nhận**, có thể cần **instrumental variables** dựa trên `Z`, nhưng phải có thêm giả định như **relevance, exclusion restriction, independence và monotonicity** trong thiết lập thích hợp. Khi đó estimand có thể là **LATE cho compliers**, **khác ITT và ATE**.

## 10. Các phương pháp khác khi không thể chạy thử nghiệm ngẫu nhiên

Không có RCT không có nghĩa “không thể nghiên cứu nhân quả”, nhưng phải nhận diện rõ nguồn biến thiên gần như ngẫu nhiên và điều kiện của từng thiết kế.

| Thiết kế/phương pháp | Ý tưởng chính | Điều kiện hoặc giới hạn nổi bật |
|---|---|---|
| **Regression adjustment / g-computation** | Mô hình `E[Y\mid T,X]` rồi dự đoán `Y` ở `T=1` và `T=0` trên cùng population | **No unmeasured confounding**, positivity, consistency, đặc tả mô hình phù hợp. |
| **Matching** | So người nhận và không nhận có đặc điểm trước treatment tương tự | Không chỉnh được confounder chưa đo; cần overlap và kiểm tra balance. |
| **Propensity score weighting (IPW)** | Tái trọng số theo `P(T=1\mid X)` để tạo quần thể giả cân bằng | Cần propensity đúng, overlap và không còn nhiễu chưa đo; trọng số cực lớn gây bất ổn. |
| **Doubly robust/AIPW** | Kết hợp outcome model và propensity model | Có thể nhất quán nếu **ít nhất một mô hình nuisance đúng** dưới các giả định nhận diện; không giải quyết confounding chưa đo. |
| **Difference-in-differences (DiD)** | So sự thay đổi trước–sau ở nhóm chịu can thiệp và đối chứng | Cần **parallel trends** theo dạng phù hợp, không có can thiệp chồng, không anticipation và xử lý thay đổi cơ cấu. |
| **Regression discontinuity (RD)** | So sát hai phía ngưỡng quy định treatment | Tính liên tục quanh ngưỡng, không thao túng chính xác running variable; hiệu ứng **cục bộ quanh cutoff**. |
| **Instrumental variables (IV)** | Dùng biến thay đổi treatment nhưng không ảnh hưởng outcome qua đường khác | Relevance, exclusion, exogeneity; thường nhận diện estimand cục bộ, có thể có weak instruments. |
| **Fixed effects / panel regression** | Dùng thay đổi trong cùng đơn vị qua thời gian, loại thành phần bất biến theo thời gian | Không tự xử lý confounder **thay đổi theo thời gian**, reverse causality hay feedback. |
| **Interrupted time series** | Xem thay đổi mức/xu hướng sau can thiệp có thời điểm rõ | Cần kiểm soát xu hướng, mùa vụ, đồng can thiệp và tự tương quan thời gian. |

### 10.1. Vì sao thêm nhiều biến vào hồi quy chưa đủ?

Một cách tiếp cận phổ biến là đưa mọi cột sẵn có vào mô hình rồi gọi hệ số của treatment là causal effect. Cách này có ba rủi ro:

1. **Thiếu confounder** quan trọng không được ghi nhận.
2. **Thêm biến hậu điều trị** như click/open/chat sau thông báo có thể chặn mediator hoặc tạo collider bias.
3. **Sai đặc tả/overfitting** có thể khiến hệ số nhạy với cách biến đổi, tương tác, chọn mẫu hoặc regularization.

Lựa chọn biến cần dựa trên **DAG và mục tiêu nhân quả**, không chỉ `p-value`, AIC, stepwise selection hoặc tầm quan trọng feature trong mô hình dự báo.

### 10.2. So sánh điểm propensity cho bộ 20 người

Với `H` duy nhất, tỷ lệ nhận nhắc quan sát theo tầng:

\[
\hat e(H=1)=P_{\mathrm{obs}}(T=1\mid H=1)=0{,}8,
\]

\[
\hat e(H=0)=P_{\mathrm{obs}}(T=1\mid H=0)=0{,}2.
\]

Trọng số inverse probability mẫu để ước lượng một chênh lệch chuẩn hóa có dạng:

\[
w_i=
\frac{T_i}{\hat e(H_i)}
+\frac{1-T_i}{1-\hat e(H_i)}.
\]

Trong ví dụ:

- Người **H=1,T=1** có trọng số `1/0{,}8=1{,}25`.
- Người **H=0,T=1** có trọng số `1/0{,}2=5`.
- Người **H=1,T=0** có trọng số `1/(1-0{,}8)=5`.
- Người **H=0,T=0** có trọng số `1/(1-0{,}2)=1{,}25`.

Sau weighting, cơ cấu `H` của hai nhóm đều trở về **50% cao, 50% thấp** trong mẫu giả định, nên hiệu số tỷ lệ có trọng số là **−25 pp**.

**Không diễn giải rằng IPW chứng minh tác động âm.** Propensity ở đây được ước lượng trực tiếp từ **bảng rất nhỏ**, chỉ có một confounder đã biết và không có kiểm tra unmeasured confounding. Trong dữ liệu thật cần đánh giá propensity, balance, positivity, trọng số cực trị, sai số chuẩn thích hợp và sensitivity analysis.

## 11. Hệ số hồi quy thay đổi ý nghĩa theo dạng mô hình

### 11.1. LPM: hệ số có đơn vị điểm xác suất

Với outcome nhị phân:

\[
E[Y\mid T,X]\approx
\alpha+\beta_T T+\beta_X^\top X.
\]

Trong linear probability model:

- `\beta_T=0{,}03` có thể đọc như **+3 điểm phần trăm** cho chênh lệch có điều kiện theo mô hình.
- Dự đoán có thể **nhỏ hơn 0 hoặc lớn hơn 1** nếu ngoại suy.
- Sai số thường **không đồng nhất phương sai**; có thể cân nhắc robust/cluster-robust SE theo đúng thiết kế.
- Hệ số chỉ mang nghĩa causal nếu điều kiện nhận diện và mô hình phù hợp.

### 11.2. Logistic regression: hệ số là log-odds, không phải điểm phần trăm

Trong mô hình:

\[
\log\frac{P(Y=1\mid T,X)}{1-P(Y=1\mid T,X)}
=\alpha+\beta_TT+\beta_X^\top X,
\]

`\exp(\beta_T)` là **odds ratio có điều kiện**, không phải:

- Tăng `\beta_T\times100` điểm phần trăm.
- Tăng `(\exp(\beta_T)-1)\times100\%` **xác suất**.
- Average treatment effect trên thang risk difference.

Muốn diễn giải trên thang xác suất, cần **dự đoán `\hat p_i(1),\hat p_i(0)`** rồi chuẩn hóa trên **population mục tiêu**:

\[
\widehat{ATE}_{\mathrm{model}}
=\frac1N\sum_{i=1}^{N}
\left[\hat p_i(1)-\hat p_i(0)\right].
\]

Nếu dữ liệu quan sát, con số trên vẫn chỉ là **ước lượng nhân quả có điều kiện trên giả định no unmeasured confounding, positivity, consistency và mô hình phù hợp**.

**Cảnh báo:** Odds ratio của logistic có thể thay đổi khi thêm covariate **ngay cả khi không có confounding**, do tính **non-collapsibility** của odds ratio. Vì thế, không phải mọi thay đổi của hệ số logistic đều do omitted-variable bias.

### 11.3. Tương tác và hiệu ứng không đồng nhất

Nếu mô hình tuyến tính:

\[
Y_i=\alpha+\beta_T T_i
+\gamma H_i+\eta(T_iH_i)+\varepsilon_i,
\]

thì chênh lệch dự đoán theo treatment:

\[
\Delta(H=0)=\beta_T,
\]

\[
\Delta(H=1)=\beta_T+\eta.
\]

Khi có tương tác, **một hệ số `\beta_T` không còn là chênh lệch cho mọi người**. ATE theo cơ cấu mục tiêu:

\[
ATE_{\mathrm{std}}
=(1-w_H)\Delta(H=0)+w_H\Delta(H=1),
\]

với `w_H` là tỷ trọng người ý định cao trong **population đích**.

Trong bộ ví dụ của bài, chênh lệch cả hai tầng đều `−0{,}25`, nên `\eta=0` khi khớp các trung bình ô. Trong dữ liệu thực, hiệu ứng theo tầng hiếm khi giống hệt và cần cân nhắc uncertainty theo tầng.

### 11.4. Log-linear và log-log

Với outcome dương:

\[
\log Y=\alpha+\beta \log X+\varepsilon,
\]

`\beta` thường được diễn giải như **elasticity có điều kiện** trong mô hình trên thang log: thay đổi 1% của `X` gắn với khoảng `\beta`% thay đổi của `Y` (xấp xỉ cho thay đổi nhỏ). Nó **không tự là price elasticity nhân quả**.

Ví dụ giá thuê cao có thể gắn với listing đẹp, vị trí trung tâm, cầu cao hoặc cơ chế dynamic pricing. Hệ số hồi quy giữa giá và booking bị ảnh hưởng bởi các yếu tố đó; giảm giá một cách chủ động có thể tạo hiệu ứng khác hệ số quan sát.

### 11.5. Regularization và machine learning

Hệ số hồi quy **Ridge/Lasso** bị co theo penalty, phụ thuộc chuẩn hóa biến và tuning. Hệ số hay feature importance trong một mô hình dự báo tốt không tự là causal effect.

Nếu muốn ước lượng tác động với nhiều covariate và machine learning, có thể cân nhắc **cross-fitting, double/debiased machine learning, causal forests** hoặc phương pháp phù hợp. Nhưng mô hình phức tạp **không loại bỏ giả định nhận diện** và có thể càng dễ che khuất sai lệch nếu không ghi đúng treatment timing.

## 12. Độ bất định, kiểm định và rủi ro ngoại suy

### 12.1. P-value/CI không tự kiểm định được confounding

Một mô hình `Y\sim T+H` có thể trả:

- Estimate `\hat\beta_T`.
- Standard error.
- Confidence interval.
- P-value cho giả thuyết `\beta_T=0` theo mô hình.

Các con số này đánh giá **bất định thống kê của hệ số dưới giả định mô hình/thiết kế**. Chúng **không kiểm định trực tiếp** giả định:

\[
(Y(1),Y(0))\perp T\mid H.
\]

Một hệ số ước lượng rất “chắc” vẫn có thể là **liên hệ chệch** nếu có unmeasured confounding.

### 12.2. Mẫu 20 người không đủ để tự tin về hiệu ứng

Các ô `H=1,T=0` và `H=0,T=1` chỉ có **2 người**. Tỷ lệ `2/2=100\%` hoặc `0/2=0\%` rất bất định nếu muốn suy rộng sang population lớn.

Do đó:

- **Không** dùng ví dụ này để khẳng định một thông báo thực tế gây giảm chuyển đổi.
- **Không** bỏ qua CI/SE khi viết báo cáo chính thức.
- **Không** dùng CI robust như bằng chứng không còn bias.
- Nếu dữ liệu cụm theo nhân viên/cửa hàng, cần xem **cluster-robust** hoặc randomization inference phù hợp.

### 12.3. Ngoại suy và overlap

Nếu chỉ quan sát người thu nhập cao được treatment, dự báo phản thực cho người thu nhập thấp có thể dựa trên **cấu trúc hàm được áp đặt**, không có dữ liệu hỗ trợ trực tiếp.

Khi suy luận chính sách, báo cáo:

- Tỷ lệ treatment theo các nhóm nền.
- Số người ở từng ô.
- Phân phối propensity và vùng thiếu overlap.
- Estimand đang xét: **ATE toàn population**, **ATT**, hay **overlap population**.
- Phạm vi hỗ trợ dữ liệu, không tự tuyên bố hiệu ứng cho nhóm chưa quan sát.

### 12.4. Phân tích độ nhạy với yếu tố không đo

Nếu có nguy cơ `U` chưa đo:

- Nêu rõ **cơ chế gây nhiễu** có thể xảy ra.
- Ước lượng độ mạnh mà `U` cần có để thay đổi kết luận, theo phương pháp sensitivity analysis thích hợp.
- So kết quả dưới các tập biến nền và thiết kế khác nhau **đã có cơ sở**, không chọn kịch bản đẹp nhất.
- Nếu có thể, **chạy RCT** hoặc tìm nguồn biến thiên tự nhiên giúp nhận diện.

**Không đủ:** “Đã thêm 30 covariates nên hệ số là causal.” Số lượng biến không quan trọng bằng **vai trò nhân quả, thời điểm và chất lượng đo** của chúng.

## 13. Thực hành Python/pandas/statsmodels

Mã dưới đây tạo **đúng 20 dòng** ở mục 2, tính tỷ lệ theo nhóm, ước lượng OLS trước/sau điều chỉnh và kiểm tra trọng số. Cần `pandas`, `numpy` và `statsmodels`. Dữ liệu được tạo nội tuyến; không đọc nguồn dữ liệu doanh nghiệp.

### 13.1. Dựng bảng dữ liệu đúng grain và kiểm tra đếm

```python
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

# Mỗi block: (mức ý định cao, treatment, số người, số booking).
blocks = [
    (1, 1, 8, 6),  # H=1, T=1: 6/8
    (1, 0, 2, 2),  # H=1, T=0: 2/2
    (0, 1, 2, 0),  # H=0, T=1: 0/2
    (0, 0, 8, 2),  # H=0, T=0: 2/8
]

rows = []
for high_intent, reminder, n_users, n_booked in blocks:
    prefix = "H" if high_intent else "L"
    for i in range(1, n_users + 1):
        rows.append({
            "user_id": f"{prefix}{reminder}{i:02d}",
            "high_intent": high_intent,  # Đo TRƯỚC t0.
            "reminder": reminder,        # Gán không ngẫu nhiên.
            "booked_7d": int(i <= n_booked),
        })

df = pd.DataFrame(rows)

assert len(df) == 20
assert df["user_id"].is_unique
assert df[["high_intent", "reminder", "booked_7d"]].isin(
    [0, 1]
).all().all()
assert df["reminder"].sum() == 10
assert df["high_intent"].sum() == 10
assert df["booked_7d"].sum() == 10

cell_stats = (
    df.groupby(["high_intent", "reminder"])
      .agg(
          users=("user_id", "size"),
          bookings=("booked_7d", "sum"),
          conversion_rate=("booked_7d", "mean"),
      )
)
print(cell_stats)

assert cell_stats.loc[(1, 1), "users"] == 8
assert cell_stats.loc[(1, 1), "bookings"] == 6
assert cell_stats.loc[(1, 0), "bookings"] == 2
assert cell_stats.loc[(0, 1), "bookings"] == 0
assert cell_stats.loc[(0, 0), "bookings"] == 2
```

**Kỳ vọng theo bốn ô:** `H=1,T=1` → 6/8; `H=1,T=0` → 2/2; `H=0,T=1` → 0/2; `H=0,T=0` → 2/8.

### 13.2. Chênh lệch thô và theo tầng

```python
pooled = df.groupby("reminder")["booked_7d"].mean()
crude_diff = float(pooled.loc[1] - pooled.loc[0])

rates = df.groupby(
    ["high_intent", "reminder"]
)["booked_7d"].mean().unstack("reminder")

high_diff = float(rates.loc[1, 1] - rates.loc[1, 0])
low_diff = float(rates.loc[0, 1] - rates.loc[0, 0])

assert np.isclose(pooled.loc[1], 0.60)
assert np.isclose(pooled.loc[0], 0.40)
assert np.isclose(crude_diff, 0.20)
assert np.isclose(high_diff, -0.25)
assert np.isclose(low_diff, -0.25)

print({
    "crude_difference_pp": 100 * crude_diff,
    "high_intent_difference_pp": 100 * high_diff,
    "low_intent_difference_pp": 100 * low_diff,
})
```

Hai phép tính **không mâu thuẫn**: chênh lệch thô dùng cơ cấu H rất khác giữa T=1 và T=0; chênh lệch theo tầng giữ cùng mức H.

### 13.3. OLS không điều chỉnh và có điều chỉnh

```python
# HC3 giúp minh họa robust SE cho heteroskedasticity.
# Nó KHÔNG xử lý unmeasured confounding.
model_crude = smf.ols(
    "booked_7d ~ reminder", data=df
).fit(cov_type="HC3")

model_adjusted = smf.ols(
    "booked_7d ~ reminder + high_intent", data=df
).fit(cov_type="HC3")

assert np.isclose(model_crude.params["Intercept"], 0.40)
assert np.isclose(model_crude.params["reminder"], 0.20)

assert np.isclose(model_adjusted.params["Intercept"], 0.25)
assert np.isclose(model_adjusted.params["reminder"], -0.25)
assert np.isclose(model_adjusted.params["high_intent"], 0.75)

print("OLS gộp:")
print(model_crude.params)
print("OLS đã điều chỉnh ý định trước t0:")
print(model_adjusted.params)

print("CI hệ số reminder, mô tả theo HC3:")
print(model_crude.conf_int().loc["reminder"])
print(model_adjusted.conf_int().loc["reminder"])
```

**Không gắn nhãn causal cho kết quả `conf_int()` ở đây.** Một khoảng tin cậy OLS có thể phản ánh uncertainty của mối liên hệ trong mô hình, nhưng **không xác minh** điều kiện no unmeasured confounding.

### 13.4. Kiểm tra công thức omitted-variable bias

```python
t = df["reminder"].to_numpy(dtype=float)
h = df["high_intent"].to_numpy(dtype=float)

# Cov/Var cùng dùng mẫu số n (ddof=0): tỷ số không đổi
# nếu cùng dùng ddof=1 cho cả hai.
cov_t_h = np.mean((t-t.mean()) * (h-h.mean()))
var_t = np.mean((t-t.mean()) ** 2)
gamma = float(model_adjusted.params["high_intent"])
tau_adjusted = float(model_adjusted.params["reminder"])

bias_term = gamma * cov_t_h / var_t
reconstructed = tau_adjusted + bias_term

assert np.isclose(cov_t_h, 0.15)
assert np.isclose(var_t, 0.25)
assert np.isclose(bias_term, 0.45)
assert np.isclose(reconstructed, 0.20)
assert np.isclose(
    reconstructed, model_crude.params["reminder"]
)

print({
    "conditional_association": tau_adjusted,
    "composition_term": bias_term,
    "crude_association": reconstructed,
})
```

Con số `+0{,}45` là **thành phần đại số do bỏ biến H trong mô hình hồi quy**, không phải tác động của một thông báo hay bằng chứng `−0{,}25` là ATE.

### 13.5. Standardization/g-computation theo cùng cơ cấu H

```python
target_weights = (
    df["high_intent"]
    .value_counts(normalize=True)
    .sort_index()
)

# rates: index = H 0,1; columns = T 0,1.
standardized_control = sum(
    target_weights.loc[h] * rates.loc[h, 0]
    for h in target_weights.index
)
standardized_treat = sum(
    target_weights.loc[h] * rates.loc[h, 1]
    for h in target_weights.index
)
standardized_diff = (
    standardized_treat - standardized_control
)

assert np.isclose(target_weights.loc[0], 0.5)
assert np.isclose(target_weights.loc[1], 0.5)
assert np.isclose(standardized_control, 0.625)
assert np.isclose(standardized_treat, 0.375)
assert np.isclose(standardized_diff, -0.25)

print({
    "standardized_control_rate": standardized_control,
    "standardized_treat_rate": standardized_treat,
    "standardized_difference_pp": 100*standardized_diff,
})
```

**Chú ý quan trọng:** `0{,}625` và `0{,}375` là **các tỷ lệ đã chuẩn hóa theo mô hình/ô quan sát**, không phải hai tỷ lệ của các nhóm treatment thật đã quan sát. Chỉ dưới **giả định nhận diện phù hợp**, chênh lệch chuẩn hóa mới có thể diễn giải nhân quả.

### 13.6. IPW minh họa cùng một kết quả

```python
# Propensity theo H từ 20 dòng, chỉ dùng để minh họa.
propensity_by_h = df.groupby("high_intent")[
    "reminder"
].mean().to_dict()

df["propensity"] = df["high_intent"].map(propensity_by_h)
df["ipw_weight"] = np.where(
    df["reminder"].eq(1),
    1.0 / df["propensity"],
    1.0 / (1.0 - df["propensity"]),
)

weighted_treat = np.average(
    df.loc[df["reminder"].eq(1), "booked_7d"],
    weights=df.loc[df["reminder"].eq(1), "ipw_weight"],
)
weighted_control = np.average(
    df.loc[df["reminder"].eq(0), "booked_7d"],
    weights=df.loc[df["reminder"].eq(0), "ipw_weight"],
)

assert np.isclose(propensity_by_h[1], 0.8)
assert np.isclose(propensity_by_h[0], 0.2)
assert np.isclose(weighted_treat, 0.375)
assert np.isclose(weighted_control, 0.625)
assert np.isclose(weighted_treat-weighted_control, -0.25)

print({
    "ipw_treated_rate": weighted_treat,
    "ipw_control_rate": weighted_control,
    "ipw_difference_pp": 100*(weighted_treat-weighted_control),
})
```

Ở ví dụ này trọng số dựa vào đúng **một biến H và bốn ô nhỏ**, nên ra cùng kết quả với standardization. Trên dữ liệu thật, cần ước lượng propensity cẩn thận, cân bằng covariate, xử lý trọng số lớn và độ bất định theo thiết kế. Không dùng `IPW = causal` như một quy tắc máy móc.

### 13.7. Kiểm tra interaction thay vì áp đặt hiệu ứng không đổi

```python
model_with_interaction = smf.ols(
    "booked_7d ~ reminder * high_intent", data=df
).fit(cov_type="HC3")

# Trong dữ liệu minh họa, chênh lệch theo tầng đều -0.25,
# nên hệ số tương tác đúng bằng 0 về mặt điểm ước lượng.
assert np.isclose(
    model_with_interaction.params[
        "reminder:high_intent"
    ],
    0.0
)

pred = pd.DataFrame({
    "reminder": [0, 1, 0, 1],
    "high_intent": [0, 0, 1, 1],
})
pred["predicted_rate"] = model_with_interaction.predict(pred)

assert np.allclose(
    pred["predicted_rate"].to_numpy(),
    [0.25, 0.0, 1.0, 0.75]
)
print(pred)
```

**Không dùng hệ số interaction bằng 0 của 20 người để kết luận mọi nhóm có tác động bằng nhau**. Khi chỉ có 2 người ở một ô, độ bất định rất lớn và chưa có nhận diện nhân quả.

## 14. Thực hành tương đương bằng R

Đoạn mã sử dụng **base R**, tái tạo đúng bốn ô và kiểm tra hệ số. R có thể tính hồi quy mà không cần tải package; nếu cần robust SE trong dự án thực, chọn package/thủ tục phù hợp và ghi rõ phương pháp.

### 14.1. Tạo dữ liệu minh họa

```r
make_block <- function(prefix, h, t, n, n_booked) {
  idx <- seq_len(n)
  data.frame(
    user_id = sprintf("%s%d%02d", prefix, t, idx),
    high_intent = rep(h, n),
    reminder = rep(t, n),
    booked_7d = as.integer(idx <= n_booked),
    stringsAsFactors = FALSE
  )
}

dat <- rbind(
  make_block("H", 1L, 1L, 8L, 6L),
  make_block("H", 1L, 0L, 2L, 2L),
  make_block("L", 0L, 1L, 2L, 0L),
  make_block("L", 0L, 0L, 8L, 2L)
)

stopifnot(
  nrow(dat) == 20L,
  !anyDuplicated(dat$user_id),
  sum(dat$booked_7d) == 10L,
  sum(dat$reminder) == 10L,
  sum(dat$high_intent) == 10L
)

counts <- with(dat, table(high_intent, reminder))
successes <- with(
  dat, tapply(booked_7d,
              list(high_intent, reminder), sum)
)
rates <- successes / counts

stopifnot(
  counts["1", "1"] == 8L,
  counts["1", "0"] == 2L,
  counts["0", "1"] == 2L,
  counts["0", "0"] == 8L,
  rates["1", "1"] == 0.75,
  rates["1", "0"] == 1,
  rates["0", "1"] == 0,
  rates["0", "0"] == 0.25
)

print(counts)
print(rates)
```

### 14.2. Hệ số OLS gộp và đã điều chỉnh

```r
pooled <- tapply(dat$booked_7d, dat$reminder, mean)
crude_diff <- unname(pooled["1"] - pooled["0"])

mod_crude <- lm(booked_7d ~ reminder, data = dat)
mod_adjusted <- lm(
  booked_7d ~ reminder + high_intent, data = dat
)

stopifnot(
  isTRUE(all.equal(crude_diff, 0.2)),
  isTRUE(all.equal(
    unname(coef(mod_crude)["(Intercept)"]), 0.4
  )),
  isTRUE(all.equal(
    unname(coef(mod_crude)["reminder"]), 0.2
  )),
  isTRUE(all.equal(
    unname(coef(mod_adjusted)["(Intercept)"]), 0.25
  )),
  isTRUE(all.equal(
    unname(coef(mod_adjusted)["reminder"]), -0.25
  )),
  isTRUE(all.equal(
    unname(coef(mod_adjusted)["high_intent"]), 0.75
  ))
)

print(coef(mod_crude))
print(coef(mod_adjusted))
```

`lm()` thường in cả hệ số, standard error, t-value và p-value qua `summary()`. **Những p-value đó không kiểm tra được unmeasured confounding**. Trong LPM còn cần cân nhắc heteroskedasticity và cấu trúc lấy mẫu.

### 14.3. Omitted-variable bias, chuẩn hóa và trọng số

```r
T <- dat$reminder
H <- dat$high_intent

cov_th <- mean((T-mean(T))*(H-mean(H)))
var_t <- mean((T-mean(T))^2)
gamma <- unname(coef(mod_adjusted)["high_intent"])
tau_adjusted <- unname(coef(mod_adjusted)["reminder"])

bias_term <- gamma*cov_th/var_t
reconstructed_crude <- tau_adjusted+bias_term

stopifnot(
  isTRUE(all.equal(cov_th, 0.15)),
  isTRUE(all.equal(var_t, 0.25)),
  isTRUE(all.equal(bias_term, 0.45)),
  isTRUE(all.equal(reconstructed_crude, 0.2))
)

# Chuẩn hóa theo 50% H=0, 50% H=1.
target_weights <- c("0"=0.5, "1"=0.5)
std_control <- sum(target_weights * rates[, "0"])
std_treat <- sum(target_weights * rates[, "1"])

stopifnot(
  isTRUE(all.equal(std_control, 0.625)),
  isTRUE(all.equal(std_treat, 0.375)),
  isTRUE(all.equal(std_treat-std_control, -0.25))
)

# Propensity IPW chỉ minh họa cùng một biến nền H.
propensity <- ifelse(dat$high_intent == 1L, 0.8, 0.2)
weights <- ifelse(
  dat$reminder == 1L,
  1/propensity, 1/(1-propensity)
)

weighted_mean <- function(y, w) sum(y*w)/sum(w)

ipt <- weighted_mean(
  dat$booked_7d[dat$reminder==1L],
  weights[dat$reminder==1L]
)
ipc <- weighted_mean(
  dat$booked_7d[dat$reminder==0L],
  weights[dat$reminder==0L]
)

stopifnot(
  isTRUE(all.equal(ipt, 0.375)),
  isTRUE(all.equal(ipc, 0.625)),
  isTRUE(all.equal(ipt-ipc, -0.25))
)
```

Việc **OLS điều chỉnh, chuẩn hóa và IPW** cùng ra `−0{,}25` trong bảng này là **tính chất số học của cấu trúc minh họa**, không bảo đảm các phương pháp này luôn cho kết quả giống nhau trên dữ liệu khác.

### 14.4. Tương tác treatment × ý định

```r
mod_interaction <- lm(
  booked_7d ~ reminder*high_intent, data = dat
)

stopifnot(isTRUE(all.equal(
  unname(coef(mod_interaction)["reminder:high_intent"]),
  0
)))

new_users <- data.frame(
  reminder = c(0,1,0,1),
  high_intent = c(0,0,1,1)
)
new_users$predicted_rate <- predict(
  mod_interaction, newdata = new_users
)

stopifnot(isTRUE(all.equal(
  new_users$predicted_rate,
  c(0.25,0,1,0.75)
)))

print(new_users)
```

**Lưu ý kỹ thuật:** Nếu một mô hình logistic dùng cùng bộ 20 người có ô `0/2` và `2/2`, cần đặc biệt thận trọng với mẫu nhỏ và rủi ro **separation** hoặc ước lượng không ổn định. Bài dùng LPM để làm rõ hệ số **điểm phần trăm**, không phải để khẳng định LPM luôn tối ưu cho outcome nhị phân.

## 15. Từ phân tích tới báo cáo cho người ra quyết định

### 15.1. Một báo cáo dễ gây hiểu nhầm

> “Gửi thông báo làm tăng tỷ lệ đặt thuê 20 điểm phần trăm, nên cần gửi cho toàn bộ người dùng.”

**Vấn đề:** Nhầm **mối liên hệ thô** thành **tác động can thiệp**, bỏ qua việc nhóm được nhắc có 80% người ý định cao còn control chỉ 20% người ý định cao.

### 15.2. Một báo cáo được viết thận trọng

> “Trong **20 người dùng giả định**, nhóm được gửi nhắc có tỷ lệ đặt thuê **60% (6/10)**, nhóm không được gửi **40% (4/10)**; chênh lệch quan sát là **+20 điểm phần trăm**. Tuy nhiên, tỷ lệ người ý định cao trước xử lý là **80%** ở nhóm nhắc và **20%** ở nhóm không nhắc. Khi so sánh trong từng tầng ý định hoặc hồi quy có điều chỉnh biến nền này, chênh lệch quan sát là **−25 điểm phần trăm**. Vì quyết định gửi thông báo **không ngẫu nhiên** và có thể còn yếu tố nền chưa đo, **không thể kết luận tác động nhân quả là +20 hay −25 điểm phần trăm**. Đề xuất rà cơ chế gán, dữ liệu trước treatment, overlap và chất lượng booking; nếu khả thi, triển khai A/B test theo người dùng với outcome 7 ngày và guardrails đã chốt.”

### 15.3. Kết luận nên tách bốn tầng

| Tầng báo cáo | Câu trả lời có căn cứ trong ví dụ |
|---|---|
| **Mô tả** | CVR có nhắc = 60%; không nhắc = 40%; chênh gộp **+20 pp**. |
| **Điều chỉnh quan sát** | Ở cả H=1 và H=0 chênh **−25 pp**; hệ số OLS điều chỉnh H cũng **−0,25**. |
| **Nhận diện nhân quả** | **Chưa đủ căn cứ**: phân nhóm không ngẫu nhiên, nguy cơ confounder chưa đo, mẫu rất nhỏ. |
| **Quyết định** | **Không quyết định rollout chỉ từ hệ số**; ưu tiên thiết kế kiểm chứng, chất lượng dữ liệu, chi phí và guardrails. |

### 15.4. Những câu hỏi thực tế cần gửi về đội sản phẩm/vận hành

1. Thông báo được gán theo **luật gì**? Có thay đổi luật theo ngày hoặc kênh không?
2. `high_intent` được tính **trước `t_0`** hay sau khi người dùng nhận thông báo?
3. Có **bất kỳ yếu tố nào khác** ảnh hưởng cả gửi thông báo lẫn khả năng đặt thuê (nguồn, thiết bị, ngân sách, thời gian, loại tài sản)?
4. Có bao nhiêu người trong từng tổ hợp `X,T`? Có nhóm **không có overlap**?
5. Booking hợp lệ gồm những trạng thái nào? Đơn hủy, hoàn tiền và hành động sau cửa sổ được xử lý ra sao?
6. Có đo được **outcome của người không nhận** trong cửa sổ giống người nhận?
7. Có hiện tượng **cạnh tranh tài sản** giữa những người nhận và không nhận không?
8. Quyết định thực tế là tăng booking, giảm chi phí marketing, hay giảm hủy/hoàn? Những **guardrails** nào cần giữ?

Trong một bài toán công việc, **làm rõ thiết kế** trước thường có giá trị hơn việc chạy thêm nhiều biến thể hồi quy mà vẫn không biết cơ chế phân nhóm.

## 16. Các sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Gọi `\beta_T` là causal effect chỉ vì dùng `OLS` | Hệ số là mối liên hệ theo mô hình, có thể bị confounding | Xác định estimand, thiết kế, DAG và giả định nhận diện. |
| p-value nhỏ được hiểu là bằng chứng nhân quả | Kiểm định không phát hiện unmeasured confounding | Báo riêng độ bất định hệ số và tính hợp lệ nhân quả. |
| Thêm mọi covariate để tăng `R^2` | Có thể điều chỉnh mediator hoặc collider | Chọn biến theo vai trò nhân quả và thời điểm. |
| Dùng biến đo sau thông báo làm confounder | Biến có thể do treatment gây ra | Ưu tiên biến **pre-treatment** khi điều chỉnh total effect. |
| So nhóm đã mở thông báo với nhóm không mở | Người mở khác về ý định và hành vi | Khi có RCT, phân tích ITT theo nhóm được gán. |
| Nhầm `+0{,}20` LPM thành tăng 20% tương đối | Sai đơn vị | Với outcome 0/1, đọc **+20 điểm phần trăm** theo mô hình. |
| Đọc `\exp(\beta)` logistic là tăng phần trăm xác suất | Đó là odds ratio, không phải risk ratio | Dùng predicted probabilities và marginalization. |
| Không chuẩn hóa grain theo user | Người có nhiều phiên được nhân trọng số | Một dòng/user cho outcome người dùng. |
| Không chốt `t_0` cho nhóm control | Cửa sổ so sánh sai | Thiết lập mốc đủ điều kiện tương đương cho hai nhóm. |
| Coi điều chỉnh một biến là hết nhiễu | Có thể còn confounder chưa đo | DAG, hiểu quy trình, sensitivity analysis, thiết kế tốt hơn. |
| Không kiểm tra positivity | Có thể ngoại suy ở nhóm chưa có control/treatment | Kiểm tra overlap, giới hạn population suy luận. |
| Gộp các tầng có cơ cấu khác nhau | Có thể tạo Simpson reversal | Báo tỷ lệ theo tầng và chuẩn hóa cơ cấu đích. |
| Thay đổi hệ số sau chỉnh được coi là “bằng chứng đã sửa bias” | Hệ số mới vẫn có thể chệch | Giải thích thay đổi bằng đại số, không tự suy ra nhân quả. |
| Dùng `HC3` rồi khẳng định causal | Robust SE không sửa selection bias | Phân biệt uncertainty và identification. |
| Dùng fixed effects là đủ để loại mọi confounding | FE không loại yếu tố thay đổi theo thời gian | Kiểm tra time-varying confounding và feedback. |
| Chạy DiD mà bỏ qua parallel trends | Chênh lệch xu hướng có thể có từ trước | Đánh giá điều kiện xu hướng đối chứng. |
| Chạy A/B test nhưng chỉ giữ người đủ hoạt động | Post-treatment selection phá phân ngẫu nhiên | ITT với outcome định nghĩa đúng và xử lý missing minh bạch. |
| Model dự báo tốt được coi là chính sách can thiệp tốt | Predictive correlation không suy ra do-intervention | Thiết kế thử nghiệm hoặc causal identification riêng. |
| Ngoại suy hệ số từ phân khúc nhỏ sang toàn market | Hiệu ứng, baseline và cạnh tranh có thể khác | Xác định external validity, trọng số population và guardrails. |

## 17. Bài tập tự luyện

Các bài **1–9** dùng **duy nhất bảng 20 người** của mục 2. Bài 10 dùng một ví dụ potential outcomes **riêng**. Các bài còn lại là tình huống độc lập, **không cộng gộp** vào bảng 20 người.

### Bài 1 — Chênh lệch quan sát

Tính tỷ lệ đặt thuê của nhóm có nhắc và không nhắc trên toàn bộ 20 người. Chênh lệch theo **điểm phần trăm** là bao nhiêu? Viết một câu **mô tả** đúng và một câu **nhân quả** chưa có cơ sở.

### Bài 2 — Phân tầng ý định thuê

Trong nhóm `H=1`, tỷ lệ `Y=1` của `T=1` và `T=0` là bao nhiêu? Tính lại cho nhóm `H=0`. Vì sao kết quả theo tầng có thể mang dấu ngược so với kết quả gộp?

### Bài 3 — Hệ số OLS đơn và có điều chỉnh

Từ bảng 20 người, điền:

\[
\widehat Y=\alpha+\beta T
\]

và

\[
\widehat Y=\alpha+\beta T+\gamma H.
\]

Kiểm tra bốn dự đoán của mô hình thứ hai theo `(H,T)=(0,0),(0,1),(1,0),(1,1)`. Hệ số `\beta` thứ hai có thể được gọi ngay là ATE không?

### Bài 4 — Omitted-variable bias

Cho `E[T]=0,5`, `E[H]=0,5`, `E[TH]=0,4`, `Var(T)=0,25` và `\gamma=0,75`. Hãy tính `Cov(T,H)`, phần hệ số do bỏ `H` và tái tạo hệ số gộp từ hệ số điều chỉnh `−0,25`.

### Bài 5 — Standardization

Quần thể đích gồm 50% người ý định cao và 50% người ý định thấp. Tính tỷ lệ đã chuẩn hóa ở `T=1` và `T=0` từ bốn tỷ lệ theo tầng. Vì sao `−25 pp` vẫn chưa chắc là tác động nhân quả?

### Bài 6 — Positivity

Nếu một chính sách mới **luôn gửi** thông báo cho tất cả người `H=1`, trong dữ liệu không còn người `H=1,T=0`. Điều gì xảy ra với điều kiện positivity và khả năng ước lượng tác động cho tầng `H=1`?

### Bài 7 — Biến nên điều chỉnh

Phân loại các biến:

1. `high_intent` được tính **trước thông báo** và ảnh hưởng cả gửi thông báo lẫn booking.
2. `clicked_link` được đo **sau thông báo**, nằm trên đường từ nhắc nhở đến booking.
3. `support_contact` sau thông báo, bị ảnh hưởng bởi nhắc nhở và một khó khăn tiềm ẩn cũng ảnh hưởng booking.

Biến nào là confounder, mediator, collider trong các DAG tương ứng? Điều chỉnh tất cả khi ước lượng **total effect** có phù hợp không?

### Bài 8 — Hệ số logistic

Trong mô hình `logit(P(Y=1))=\alpha+\beta T+\gamma H`, nếu `\beta=0,3`, hãy viết `e^\beta` và giải thích đúng. Có thể nói “T làm tăng xác suất booking 30 điểm phần trăm” không? Muốn báo chênh lệch xác suất chuẩn hóa cần làm gì?

### Bài 9 — Dùng IPW

Với propensity `e(H=1)=0,8` và `e(H=0)=0,2`, tính trọng số cho bốn ô `(H,T)`. Kiểm tra rằng tỷ lệ sau IPW của treated là `0,375` và control `0,625`. Nêu hai giới hạn của cách này khi suy luận nhân quả.

### Bài 10 — Randomization và phản thực

Trong bảng bốn người ở mục 6.3, ATE giả định là **0**. Một lần phân ngẫu nhiên cho treated `C01,C02` và control `C03,C04` cho chênh lệch quan sát **+50 pp**. Vì sao điều này không chứng minh randomization “không có giá trị”?

### Bài 11 — Cùng hệ số, ba câu hỏi

Một mô hình dự báo cho thấy khách hàng mở app trên 10 lần có booking cao. Hãy viết:

- Một kết luận **mô tả** đúng.
- Một ứng dụng **dự báo** có thể hữu ích.
- Một phát biểu **nhân quả** không được phép nói nếu chưa có thiết kế.

### Bài 12 — Thiết kế kiểm chứng

Nhóm sản phẩm muốn biết gửi nhắc nhở **có gây tăng** booking hay không. Hãy phác thảo A/B test với randomization unit, treatment, outcome, thời gian quan sát, estimand, ITT và ba guardrails. Nêu ít nhất hai điều kiện cần kiểm tra trước khi kết luận.

### Bài 13 — DiD, RD hoặc IV?

Một nhóm không thể randomize toàn hệ thống nhưng có: (a) một ngưỡng điểm phân bổ thông báo rõ ràng; (b) thay đổi chính sách theo từng thị trường vào các thời điểm khác nhau; (c) một tình huống phân nhóm gần như ngẫu nhiên do hệ thống hàng đợi. Theo từng trường hợp, những thiết kế nào **có thể cân nhắc**, và các giả định nào phải kiểm tra? Không khẳng định một thiết kế “chắc chắn causal” chỉ vì tên của nó.

### Bài 14 — Viết đoạn báo cáo thận trọng

Viết đoạn 5–7 câu có: tỷ lệ gộp, chênh lệch theo tầng, vì sao hệ số đổi dấu, giới hạn nhân quả, rủi ro mẫu nhỏ và một kế hoạch kiểm chứng tiếp theo. Tránh dùng từ “gây ra” cho hệ số quan sát chưa nhận diện.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Nhóm `T=1` đặt thuê `6/10=60\%`, nhóm `T=0` đặt thuê `4/10=40\%`; chênh **+20 pp**. Mô tả đúng: “Nhóm được nhắc **có tỷ lệ** đặt thuê cao hơn 20 pp trong dữ liệu.” Chưa được nói “Nhắc nhở **làm tăng** booking 20 pp” khi không randomize và có confounding.

**Bài 2.** Với `H=1`: treated `6/8=75\%`, control `2/2=100\%` → **−25 pp**. Với `H=0`: treated `0/2=0\%`, control `2/8=25\%` → **−25 pp**. Nhóm treated có **80% ý định cao**, control chỉ **20%**, nên cơ cấu gộp khiến kết quả mang dấu khác.

**Bài 3.** Mô hình gộp: `\hat Y=0{,}40+0{,}20T`. Mô hình điều chỉnh: `\hat Y=0{,}25-0{,}25T+0{,}75H`. Bốn dự đoán theo `(H,T)=(0,0),(0,1),(1,0),(1,1)` là **0,25; 0; 1; 0,75**. Chưa thể gọi `−0,25` là ATE nếu chưa bảo vệ no unmeasured confounding và các giả định liên quan.

**Bài 4.** `Cov(T,H)=0{,}4-0{,}5\times0{,}5=0{,}15`. Omitted-variable term `0{,}75\times0{,}15/0{,}25=+0{,}45`. Hệ số gộp `-0{,}25+0{,}45=\mathbf{+0{,}20}`.

**Bài 5.** Standardized treated `0{,}5\times0{,}75+0{,}5\times0=0{,}375`. Standardized control `0{,}5\times1+0{,}5\times0{,}25=0{,}625`. Hiệu số **−0,25**. Vẫn có thể còn confounder chưa đo và mô hình/định nghĩa treatment chưa đủ.

**Bài 6.** Không còn người control cùng `H=1` → vi phạm positivity trong population/tầng đó theo chính sách gán; không trực tiếp so được `Y(1)` và `Y(0)` trong tầng, và hồi quy có thể phải **ngoại suy** nếu vẫn trả một hệ số.

**Bài 7.** (1) Confounder **trước treatment** `H`, nên xem xét điều chỉnh. (2) Mediator `T→clicked\_link→Y`, điều chỉnh có thể chặn một phần **total effect**. (3) Collider `T→support\_contact←U→Y`, điều kiện hóa có thể mở đường gây sai lệch. Không đưa mọi biến vào một cách máy móc.

**Bài 8.** `e^{0,3}\approx1{,}35` là **odds ratio có điều kiện** (nếu mô hình được xác định như vậy), không phải tăng 30 pp của xác suất. Muốn risk difference, dự đoán xác suất với `T=1` và `T=0` cho cùng population rồi lấy hiệu và chuẩn hóa; nhận diện causal còn cần điều kiện riêng.

**Bài 9.** `(H=1,T=1)`: `1/0{,}8=1{,}25`; `(H=1,T=0)`: `1/0{,}2=5`; `(H=0,T=1)`: `1/0{,}2=5`; `(H=0,T=0)`: `1/0{,}8=1{,}25`. Sau trọng số cùng cơ cấu H, treated 0,375, control 0,625. IPW vẫn phụ thuộc **đo đủ confounders, positivity**, đặc tả propensity và chất lượng dữ liệu.

**Bài 10.** ATE thật của bảng bốn người là 0 nhưng chênh một lần phân nhóm +50 pp do **biến động phân ngẫu nhiên ở mẫu rất nhỏ**. Randomization tạo tính chất tốt theo **cơ chế rút/phân ngẫu nhiên** và hỗ trợ nhận diện, không bảo đảm ước lượng một lần đúng chính xác.

**Bài 11.** Mô tả: “Người mở app trên 10 lần có tỷ lệ booking cao hơn trong mẫu.” Dự báo: “Số lần mở app có thể cải thiện phân loại người dùng có khả năng booking khi được kiểm tra ngoài mẫu và không bị leakage.” Không được nói: “Bắt người dùng mở app thêm lần sẽ làm booking tăng,” nếu chưa có thiết kế can thiệp.

**Bài 12.** Ví dụ: phân ngẫu nhiên **theo user_id** tại `t_0`; A không gửi, B gửi một loại thông báo chuẩn; outcome `booked_7d` đã đủ 7 ngày; estimand ITT `E[Y\mid Z=B]-E[Y\mid Z=A]` trong thử nghiệm; theo dõi hủy đơn, spam/unsubscribe, khiếu nại/hỗ trợ. Kiểm tra SRM, tracking/outcome đúng, cửa sổ trưởng thành, post-treatment missing và interference.

**Bài 13.** (a) Có thể xét **regression discontinuity** quanh ngưỡng điểm, cần tính liên tục quanh cutoff, không thao túng điểm và thường là **hiệu ứng cục bộ**. (b) Có thể xét **difference-in-differences/event study**, cần đánh giá parallel trends, thời điểm, anticipatory effects và đồng can thiệp. (c) Có thể nghiên cứu **natural experiment/instrumental variable** tùy cơ chế ngẫu nhiên của hàng đợi, nhưng cần chứng minh relevance, exclusion restriction, independence và estimand phù hợp.

**Bài 14.** Ví dụ: “Trong 20 người dùng giả định, nhóm được gửi nhắc có 6/10 booking (60%) so với 4/10 (40%) ở nhóm không nhắc, chênh quan sát +20 pp. Nhưng nhóm nhận nhắc có tới 80% người ý định cao, so với 20% ở nhóm không nhắc. Khi phân tầng theo ý định đã đo trước, chênh lệch ở cả tầng cao và thấp đều là −25 pp, và hồi quy điều chỉnh cũng cho hệ số −0,25. Việc hệ số đổi dấu thể hiện cơ cấu và confounding trong so sánh gộp; nó chưa xác nhận tác động thật của gửi nhắc là âm. Mẫu chỉ có 20 người, một số ô 2 người, và có thể còn yếu tố nền chưa đo. Nên kiểm chứng bằng A/B test theo người dùng với outcome bảy ngày, rà tracking và guardrails trước khi quyết định triển khai.”

</details>

## Checklist trước khi gọi một hệ số là tác động

- [ ] Đã phân biệt mục tiêu **mô tả**, **dự báo** hay **nhân quả**.
- [ ] Đã định nghĩa **treatment**, thời điểm `t_0`, population, outcome, cửa sổ và estimand.
- [ ] Dữ liệu có đúng **grain** (người, đơn, phiên) và không nhân bản outcome do join/event.
- [ ] Đã xác nhận **temporal ordering**: biến gây nhiễu đo trước treatment, outcome sau treatment.
- [ ] Đã giải thích cơ chế **gán treatment**: randomized, policy, self-selection hay quy tắc khác.
- [ ] Đã vẽ hoặc mô tả **DAG** để nhận diện confounder, mediator, collider và selection.
- [ ] Không đưa **post-treatment variable** vào mô hình total effect mà không có lập luận nhận diện phù hợp.
- [ ] Đã xem **chênh lệch gộp và theo tầng**, tránh diễn giải sai khi có Simpson reversal.
- [ ] Với dữ liệu quan sát, đã cân nhắc **consistency, exchangeability, positivity, interference**.
- [ ] Đã kiểm tra **overlap**, kích thước từng ô và rủi ro ngoại suy.
- [ ] Hệ số hồi quy có **đơn vị đúng**, phân biệt pp với % tương đối và log-odds với xác suất.
- [ ] Nếu có tương tác/phi tuyến, đã tính **marginal effect trên population đích**, không chỉ đọc một hệ số.
- [ ] Đã báo **uncertainty, mẫu số, giới hạn đo lường và confounding chưa đo**.
- [ ] Không dùng **p-value, `R^2`, feature importance** làm bằng chứng nhận diện nhân quả.
- [ ] Nếu có RCT, đã kiểm tra **SRM, ITT, missing, cửa sổ, interference và guardrails**.
- [ ] Khuyến nghị kinh doanh nêu **điều được hỗ trợ bởi dữ liệu** và **bước kiểm chứng**.

## Ghi nhớ

**Hệ số hồi quy đo mối liên hệ theo mô hình; tác động nhân quả hỏi điều gì sẽ thay đổi khi ta can thiệp.** Trong dữ liệu giả định 20 người, nhóm được gửi nhắc có tỷ lệ booking **60%**, nhóm không nhắc **40%**, nên hệ số OLS gộp là **+20 điểm phần trăm**. Nhưng do nhóm được gửi có nhiều người **ý định cao trước thông báo**, khi so cùng tầng ý định và điều chỉnh `H`, hệ số trở thành **−25 điểm phần trăm**. **Không có hệ số nào tự động là ATE**, bởi nhóm không được phân ngẫu nhiên và vẫn có thể còn nhiễu chưa đo. Muốn diễn giải nhân quả, hãy xác định **estimand, thời điểm, DAG, cơ chế treatment và giả định nhận diện**, sau đó chọn phương pháp và kiểm tra chất lượng dữ liệu phù hợp. Chính sự phân biệt này giúp **DATA_ANALYTICS** chuyển hồi quy, khám phá dữ liệu và phân tích thử nghiệm thành **khuyến nghị kinh doanh có căn cứ**, thay vì nhầm tương quan với nguyên nhân.
