# Đảo chiều câu hỏi phủ định và kiểm tra lại hai đầu thang điểm

## Mục tiêu học tập

Một bảng khảo sát có thể ghi người trả lời chọn **5 = Hoàn toàn đồng ý** cho cả hai phát biểu:

- “**Quy trình gửi yêu cầu thuê dễ hiểu.**”
- “**Tôi thấy khó tìm được lựa chọn thuê phù hợp.**”

Hai câu trả lời cùng là **5**, nhưng mang ý nghĩa **ngược nhau** nếu mục tiêu của phép đo là “**trải nghiệm thuê thuận lợi**”. Nếu cộng trực tiếp cả hai, điểm tổng hợp có thể làm người gặp nhiều khó khăn trông giống người có trải nghiệm tốt. Kỹ thuật **đảo chiều điểm (reverse coding/reverse scoring)** giúp chuyển các mục hỏi được diễn đạt theo hướng bất lợi về **cùng chiều đo lường** với các mục hỏi thuận lợi.

Tuy nhiên, đảo chiều không chỉ là dùng công thức `6 - x`. Phải kiểm tra **ý nghĩa phát biểu, hướng nhãn trả lời, hai đầu thang, giá trị thiếu, phạm vi điểm hợp lệ và số lần đảo chiều**. Khi dữ liệu đã đúng, việc đảo hai lần hoặc đảo nhầm câu có chữ “không” cũng có thể tạo sai số âm thầm.

Sau bài học, bạn có thể:

1. Phân biệt **câu hỏi thuận chiều** và **câu hỏi nghịch chiều** theo *khái niệm muốn đo*, không dựa máy móc vào sự xuất hiện của từ phủ định.
2. Kiểm tra **nhãn của điểm thấp nhất và cao nhất** trên thang Likert trước khi xác định mục nào cần đảo.
3. Dùng công thức tổng quát `x_rev = min + max - x` cho thang số cách đều, đặc biệt là thang **1–5** với `x_rev = 6 - x`.
4. Chứng minh và kiểm thử ánh xạ **1 ↔ 5, 2 ↔ 4, 3 ↔ 3**, tính chất đảo hai lần trả lại giá trị gốc, và cách giữ nguyên giá trị thiếu.
5. Xây quy trình mã hóa đảo chiều bằng **Python/pandas** và **R**, lưu riêng cột nguyên gốc và cột điểm đã cùng chiều.
6. Tạo điểm minh họa từ các mục hỏi, nêu rõ quy tắc xử lý thiếu, và không tự đồng nhất điểm tổng hợp với một thang đo tâm lý đã được kiểm định.

Bài học thuộc chương **Đo lường trong khảo sát** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. Nếu đảo chiều sai, một biểu đồ “mức hài lòng tăng” có thể thực chất phản ánh **mức đồng ý với phát biểu tiêu cực tăng**.

## 1. Đảo chiều điểm để làm gì?

### 1.1. Phát biểu, phản hồi và điểm phân tích là ba thứ khác nhau

Một khảo sát thường có ba lớp:

| Lớp | Ví dụ | Câu hỏi cần xác minh |
|---|---|---|
| **Nội dung câu hỏi** | “Tôi thấy khó tìm lựa chọn thuê phù hợp.” | Đồng ý nghĩa là **trải nghiệm thuận lợi hay không thuận lợi**? |
| **Đáp án gốc** | `5 = Hoàn toàn đồng ý` | Biểu mẫu đã mã hóa `1` và `5` theo hướng **nào**? |
| **Điểm đã quy về cùng chiều** | `1` sau đảo chiều | Điểm **cao hơn** có luôn biểu thị trải nghiệm thuận lợi hơn không? |

Kỹ thuật đảo chiều **không thay đổi điều người dùng đã trả lời**. Nó thay đổi **mã điểm phục vụ phân tích** theo một quy tắc đã được định nghĩa. Vì vậy, nên giữ cả `raw_response` và `scored_value` để truy vết; đừng ghi đè dữ liệu gốc rồi không còn biết người trả lời đã chọn gì.

### 1.2. Định nghĩa trước: “Điểm cao” có nghĩa gì?

Trong ví dụ xuyên suốt, ta muốn thang điểm minh họa **Trải nghiệm thuê thuận lợi**, với quy ước:

> **Điểm cao hơn = đánh giá thuận lợi hơn** về trải nghiệm tìm kiếm và thông tin thuê.

Theo quy ước này:

- Đồng ý với “Quy trình dễ hiểu” → **thuận lợi hơn** → giữ chiều điểm.
- Đồng ý với “Tôi thấy khó tìm lựa chọn phù hợp” → **kém thuận lợi hơn** → cần đảo chiều điểm nếu nhãn trả lời tăng cùng mức độ đồng ý.
- Đồng ý với “Tôi lo ngại có chi phí không rõ ràng” → **kém thuận lợi hơn** → cần đảo chiều.

Nếu câu hỏi nghiên cứu đổi thành “**Mức khó khăn/rủi ro mà người thuê cảm nhận**”, hướng của điểm mục tiêu cũng có thể đảo lại. Không tồn tại một danh sách câu hỏi “phải đảo” độc lập với **construct (khái niệm tiềm ẩn) đang đo**.

### 1.3. “Phủ định” về ngữ pháp chưa chắc là “nghịch chiều” về đo lường

| Phát biểu | Nếu **đồng ý**, trải nghiệm thuận lợi hơn hay kém đi? | Hướng so với construct thuận lợi |
|---|---|---|
| “Tôi dễ dàng hiểu thông tin thuê.” | Thuận lợi hơn | **Thuận chiều** |
| “Tôi thấy thông tin thuê **không rõ ràng**.” | Kém thuận lợi hơn | **Nghịch chiều** |
| “Tôi **không gặp khó khăn** khi tìm lựa chọn.” | Thuận lợi hơn | **Thuận chiều** |
| “Tôi **không hài lòng** với cách hiển thị giá.” | Kém thuận lợi hơn | **Nghịch chiều** |
| “Tôi **không đồng ý rằng không có khó khăn**.” | Mơ hồ, nhiều lớp phủ định | **Cần viết lại**, không tự gán mã |

Không nên viết thuật toán “nếu chứa `không` thì đảo điểm”. Hai câu “không gặp khó khăn” và “không hài lòng” cùng chứa `không` nhưng có **hướng ý nghĩa ngược nhau**.

## 2. Luôn đọc hai đầu thang điểm trước khi viết công thức

### 2.1. Thang Likert minh họa từ 1 đến 5

Trong phần chính của bài học, **cả bốn câu hỏi** dùng cùng bộ nhãn:

| Điểm gốc | Nhãn người trả lời nhìn thấy |
|---:|---|
| **1** | **Hoàn toàn không đồng ý** |
| 2 | Không đồng ý |
| 3 | Trung lập / không nghiêng về bên nào |
| 4 | Đồng ý |
| **5** | **Hoàn toàn đồng ý** |

Đây là thang **mức độ đồng ý tăng dần theo số**. Khi chọn `5` ở câu “Tôi thấy khó tìm lựa chọn thuê”, người trả lời **đồng ý mạnh** với trải nghiệm khó khăn. Vì construct đích là thuận lợi, điểm phân tích phải **thấp**.

**Điểm chốt đầu 1 và đầu 5** không chỉ để trình bày: chúng quyết định hướng đảo mã. Cần đối soát nhãn trong **bản biểu mẫu mà người dùng đã thấy**, cấu hình khảo sát, ngôn ngữ và mã thực được xuất ra file dữ liệu. Không nên suy đoán nhãn theo thói quen của người phân tích.

### 2.2. Cùng phát biểu nhưng đảo nhãn trả lời thì quy tắc cũng đổi

Giả sử một biểu mẫu khác mã hóa:

| Điểm | Nhãn trên biểu mẫu khác |
|---:|---|
| **1** | **Hoàn toàn đồng ý** |
| 2 | Đồng ý |
| 3 | Trung lập |
| 4 | Không đồng ý |
| **5** | **Hoàn toàn không đồng ý** |

Khi **1 = đồng ý mạnh**, **5 = không đồng ý mạnh**, hướng ý nghĩa gốc đảo lại. Bảng quyết định đối với construct “thuận lợi hơn khi điểm cao” là:

| Hướng phát biểu | Biểu mẫu A: `1` không đồng ý → `5` đồng ý | Biểu mẫu B: `1` đồng ý → `5` không đồng ý |
|---|---|---|
| **Thuận chiều** (đồng ý = thuận lợi) | **Giữ nguyên** | **Đảo** |
| **Nghịch chiều** (đồng ý = bất lợi) | **Đảo** | **Giữ nguyên** |

Vì thế, câu hỏi “**Câu nào là câu phủ định?**” **chưa đủ** để quyết định mã. Phải hỏi thêm “**Điểm 1 và 5 trên chính form này nghĩa là gì?**”.

Nếu các phiên bản khảo sát hoặc ngôn ngữ dùng thứ tự lựa chọn khác nhau, cần **chuẩn hóa theo từng phiên bản trước khi gộp**. Một bảng chứa `5` từ hai biểu mẫu có nhãn đảo nhau không thể được cộng gộp như thể có cùng ý nghĩa.

### 2.3. Hai kiểm tra đầu mút trước khi triển khai

Với câu **nghịch chiều** ở biểu mẫu A:

- Người chọn **1 = Hoàn toàn không đồng ý** với phát biểu tiêu cực → trải nghiệm thuận lợi → **điểm đã đảo = 5**.
- Người chọn **5 = Hoàn toàn đồng ý** với phát biểu tiêu cực → trải nghiệm bất lợi → **điểm đã đảo = 1**.

Nếu code của bạn cho kết quả ngược lại ở **một trong hai đầu**, hãy dừng việc tính điểm tổng hợp. Kiểm tra cả **điểm 2, 3, 4** và chiều nhãn của form; một kiểm tra duy nhất với đầu 1 không đủ bảo vệ trước bảng mã bị lệch.

## 3. Công thức đảo chiều: chứng minh và bảng ánh xạ

### 3.1. Công thức tổng quát

Với thang số có **các mức nguyên liên tiếp** từ điểm thấp nhất `a` đến điểm cao nhất `b`, và mục tiêu đảo tuyến tính, định nghĩa:

\[
x_{\text{rev}}=a+b-x.
\]

Với thang `1,2,3,4,5`:

\[
x_{\text{rev}}=1+5-x=6-x.
\]

| Điểm gốc `x` | Mức đồng ý với phát biểu nghịch chiều | Điểm sau đảo `6-x` | Ý nghĩa trong construct “thuận lợi” |
|---:|---|---:|---|
| **1** | Hoàn toàn không đồng ý | **5** | Rất thuận lợi |
| 2 | Không đồng ý | 4 | Khá thuận lợi |
| **3** | Trung lập | **3** | Ở giữa |
| 4 | Đồng ý | 2 | Khá bất lợi |
| **5** | Hoàn toàn đồng ý | **1** | Rất bất lợi |

**Nhớ cặp đầu mút:** `1\leftrightarrow5`; **nhớ cặp gần đầu:** `2\leftrightarrow4`; **điểm giữa:** `3\leftrightarrow3`.

### 3.2. Các tính chất nên kiểm thử

**Giữ miền giá trị:** Nếu `x` thuộc `[a,b]` thì `a+b-x` vẫn thuộc `[a,b]`.

**Đảo hai lần trở về ban đầu:**

\[
\operatorname{reverse}(\operatorname{reverse}(x))
=a+b-(a+b-x)=x.
\]

**Tổng cặp điểm bằng hằng số:** Với thang 1–5, `x+x_{\text{rev}}=6` cho mỗi câu trả lời hợp lệ.

**Giữ thứ tự ngược:** Nếu hai người cho câu tiêu cực các điểm `x_1<x_2`, thì điểm đã đảo thỏa `x_{\text{rev},1}>x_{\text{rev},2}`.

**Giữ giá trị thiếu:** Với `NA`/`NaN` thật, điểm đã đảo vẫn là **thiếu**, không được tự biến thành 0, 3, 5 hoặc giá trị khác.

### 3.3. Công thức cho thang khác

| Thang gốc | Công thức đảo | Hai đầu cần đối soát | Điểm giữa |
|---|---|---|---|
| `1–5` | `6 - x` | `1↔5` | `3↔3` |
| `1–7` | `8 - x` | `1↔7` | `4↔4` |
| `0–4` | `4 - x` | `0↔4` | `2↔2` |
| `0–10` | `10 - x` | `0↔10` | `5↔5` |

**Không dùng `6-x` cho mọi thang.** Nếu thang là `0–4`, điểm 0 hợp lệ phải được đổi thành 4, không phải 6. Nếu `0` là mã “Không trả lời” của **thang 1–5**, điểm 0 **không** thuộc miền hợp lệ và phải được chuẩn hóa thành missing theo hợp đồng dữ liệu, không được đưa vào công thức.

Công thức này dành cho **thang số được mã hóa tuần tự và đối xứng về mã**. Với các mức không liên tiếp, nhãn danh mục phi số hoặc thang có khoảng cách không đồng đều, cần định nghĩa **bảng ánh xạ rõ ràng** thay vì áp đặt công thức số học.

### 3.4. Đảo mã không sửa được câu hỏi mơ hồ

Nếu phát biểu là “Tôi hiếm khi không thể tìm thấy thông tin không đầy đủ”, dù có biết cách ánh xạ 1↔5, người trả lời vẫn có thể hiểu khác nhau. Trong đo lường khảo sát, **chất lượng câu hỏi và sự hiểu của người trả lời** phải được kiểm tra bằng rà soát nội dung, phỏng vấn nhận thức (*cognitive interview*) hoặc thử nghiệm biểu mẫu; công thức đảo mã không thể cứu một câu viết khó hiểu.

## 4. Bộ khảo sát giả định gồm 8 người trả lời

Ta xây một thang minh họa **Trải nghiệm thuê thuận lợi**, gồm bốn phát biểu. **Tất cả dữ liệu là giả định để học tập**, không phải dữ liệu khách hàng thực tế, và chưa được xác nhận là một thang đo tâm lý đơn hướng.

| Mã mục | Câu hỏi | Chiều ý nghĩa so với “thuận lợi” | Cách mã hóa với biểu mẫu A |
|---|---|---|---|
| **P1** | Quy trình gửi yêu cầu thuê dễ hiểu. | Thuận chiều | **Giữ nguyên** |
| **P2** | Thông tin giá và phí được trình bày rõ ràng. | Thuận chiều | **Giữ nguyên** |
| **N1** | Tôi thấy khó tìm lựa chọn thuê phù hợp. | Nghịch chiều | **Đảo: `6-x`** |
| **N2** | Tôi lo ngại sẽ có chi phí không rõ ràng. | Nghịch chiều | **Đảo: `6-x`** |

Mọi mục sử dụng đúng các nhãn `1 = Hoàn toàn không đồng ý`, `5 = Hoàn toàn đồng ý`, với `3` là trung lập. Dữ liệu gốc:

| respondent_id | P1 | P2 | N1 | N2 | Giải thích ngắn |
|---|---:|---:|---:|---:|---|
| R01 | 5 | 4 | 1 | 2 | Đồng ý với điểm tốt, không đồng ý với điểm bất lợi |
| R02 | 4 | 4 | 2 | 2 | Đánh giá chủ yếu tích cực |
| R03 | 2 | 3 | 4 | 5 | Nghiêng về trải nghiệm bất lợi |
| R04 | 3 | 2 | 3 | 4 | Trung gian, lo ngại chi phí |
| R05 | 5 | 5 | 1 | 1 | Thuận lợi cao ở cả bốn nội dung |
| R06 | 1 | 2 | 5 | 4 | Đánh giá trải nghiệm bất lợi |
| R07 | 4 | 5 | 2 | 1 | Đánh giá tích cực |
| R08 | 3 | 4 | **thiếu** | 3 | Không trả lời N1 |

Trong bài:

- `respondent_id` là khóa duy nhất **một dòng/người trả lời**. Một người có thể trả lời nhiều lần trong hệ thống thật, nhưng dữ liệu ví dụ đã có một bản phản hồi duy nhất/người.
- `NA` tại N1 của R08 là **không có câu trả lời hợp lệ**, không phải `0`, không phải phản đối phát biểu và cũng không tự mang nghĩa trung lập.
- Không có mã không hợp lệ khác như `-1`, `0`, `6`, `99`; các mã này sẽ được bàn riêng ở phần kiểm soát dữ liệu.
- Với P1/P2 giữ nguyên; với N1/N2 phải **đảo một lần**, sau đó điểm cao của tất cả bốn mục mới cùng hướng “thuận lợi hơn”.

### 4.1. Biến đổi từng người và đối soát bằng tay

Áp dụng `N1_score=6-N1` và `N2_score=6-N2`:

| Người | P1_score | P2_score | N1_score | N2_score | Trung bình 4 mục khi đủ trả lời |
|---|---:|---:|---:|---:|---:|
| R01 | 5 | 4 | **5** | **4** | **4,50** |
| R02 | 4 | 4 | **4** | **4** | **4,00** |
| R03 | 2 | 3 | **2** | **1** | **2,00** |
| R04 | 3 | 2 | **3** | **2** | **2,50** |
| R05 | 5 | 5 | **5** | **5** | **5,00** |
| R06 | 1 | 2 | **1** | **2** | **1,50** |
| R07 | 4 | 5 | **4** | **5** | **4,50** |
| R08 | 3 | 4 | **thiếu** | **3** | **thiếu** theo quy tắc đủ 4/4 |

Ví dụ chi tiết:

- **R01:** N1=1 → 5; N2=2 → 4; `(5+4+5+4)/4=4{,}50`.
- **R03:** N1=4 → 2; N2=5 → 1; `(2+3+2+1)/4=2{,}00`.
- **R05:** N1=N2=1 → đều 5; cả bốn mục sau cùng chiều đều 5 → điểm **5,00**.
- **R06:** N1=5 → 1, N2=4 → 2; `(1+2+1+2)/4=1{,}50`.
- **R08:** N1 không có câu trả lời; **không thể tính điểm đủ 4 mục** nếu quy tắc yêu cầu tất cả bốn mục hợp lệ.

### 4.2. Điều gì xảy ra nếu quên đảo?

Người R05, người đánh giá thuận lợi nhất, có điểm gộp thô:

\[
\frac{5+5+1+1}{4}=3{,}00,
\]

nhưng sau đảo đúng:

\[
\frac{5+5+5+5}{4}=5{,}00.
\]

Người R06, người đánh giá bất lợi, có điểm gộp thô:

\[
\frac{1+2+5+4}{4}=3{,}00,
\]

nhưng sau đảo đúng:

\[
\frac{1+2+1+2}{4}=1{,}50.
\]

**Cả R05 và R06 cùng nhận điểm 3,00 nếu gộp thô**, dù phản hồi của họ trái ngược. Đây là bằng chứng ngay trong bộ ví dụ rằng **tính trung bình trước khi thống nhất chiều điểm có thể xóa mất tín hiệu phân tích**.

### 4.3. Trung bình từng mục sau đảo

| Mục | Số câu trả lời hợp lệ | Trung bình điểm gốc | Trung bình điểm đã cùng chiều |
|---|---:|---:|---:|
| P1 | 8 | **3,375** | **3,375** |
| P2 | 8 | **3,625** | **3,625** |
| N1 | **7** | **18/7 ≈ 2,571** | **24/7 ≈ 3,429** |
| N2 | 8 | **2,750** | **3,250** |

Khi đảo trên thang 1–5, với cùng tập quan sát hợp lệ:

\[
\operatorname{mean}(X_{\mathrm{rev}})
=6-\operatorname{mean}(X).
\]

Ví dụ N1 có trung bình điểm gốc `18/7`, nên trung bình sau đảo `6-18/7=24/7`. **Không** tính N1 trên mẫu số 8 khi R08 không trả lời.

## 5. Điểm tổng hợp, quy tắc thiếu và ý nghĩa thống kê

### 5.1. Quy tắc A: phải trả lời đủ cả bốn mục

Nếu quy ước **mỗi người phải có đủ P1, P2, N1, N2** mới nhận điểm tổng hợp, ta có **7 người đủ dữ liệu**; R08 có điểm tổng hợp `NA`.

Trung bình điểm của bảy người đủ:

\[
\bar S_{\mathrm{complete}}
=\frac{4{,}5+4+2+2{,}5+5+1{,}5+4{,}5}{7}
=\frac{24}{7}\approx3{,}429.
\]

**Mẫu số của phép trung bình là 7 người**, không phải 8. Báo cáo cần ghi **7/8 phản hồi có đủ bốn mục (87,5%)**, và xác nhận nhóm thiếu có khác nhóm đủ dữ liệu hay không trước khi suy luận.

### 5.2. Quy tắc B: cho phép ít nhất ba mục hợp lệ

Một quy tắc khác (chỉ khi được **định nghĩa và chấp thuận trước**) là lấy trung bình các mục có mặt khi người đó trả lời **ít nhất 3/4 mục**:

\[
S_{\mathrm{R08,partial}}
=\frac{3+4+3}{3}
=\frac{10}{3}\approx3{,}333.
\]

Khi đó cả tám người có điểm:

\[
\bar S_{\mathrm{min3}}
=\frac{24+\frac{10}{3}}8
=\frac{41}{12}\approx3{,}417.
\]

Hai số **3,429** và **3,417** khác nhau bởi **chính sách xử lý thiếu**, không phải lỗi công thức. Nhưng quy tắc B **không mặc nhiên tốt hơn**: khi các câu bị thiếu đo một nội dung khác, trung bình ba câu có thể không còn tương đương trung bình bốn câu.

**Không coi imputation là câu trả lời thật.** Điền N1 của R08 bằng `3` (trung lập) sẽ tạo điểm `(3+4+3+3)/4=3{,}25`, là một kết quả từ **giả định bổ sung**, không phải ý kiến người đó đã cung cấp. Nếu cần điền thiếu, phải có phương pháp và đánh giá độ nhạy phù hợp.

### 5.3. Likert là thang thứ bậc, không tự chứng minh khoảng cách bằng nhau

Các lựa chọn “Hoàn toàn không đồng ý” đến “Hoàn toàn đồng ý” có **thứ tự**, nhưng không bảo đảm khoảng cách cảm nhận giữa 1→2 bằng 4→5. Trung bình điểm Likert và điểm gộp nhiều mục **thường được dùng** trong phân tích mô tả, song cần ghi rõ giả định mã số gần giống thang khoảng.

Khi mục tiêu chỉ là diễn giải từng câu, có thể trình bày:

- **Phân phối 1–5** và tần suất các mức đồng ý.
- **Trung vị** hoặc tỷ lệ **4–5** (top-two-box), với quy tắc sau đảo rõ ràng.
- Tỷ lệ thiếu, số câu trả lời hợp lệ và biểu đồ từng mục.

Nếu cần một thang đo chung thực sự, phải kiểm tra **tính hợp lệ nội dung**, cấu trúc chiều đo, tính nhất quán giữa các mục, khả năng hiểu câu hỏi và sự ổn định giữa nhóm người trả lời. Việc bốn cột cùng chiều số học **không chứng minh** chúng đo cùng một nhân tố.

### 5.4. Mục tiêu quyết định cách tính

Nếu mục tiêu là “người dùng có **lo ngại chi phí** ở mức nào”, có thể báo **phân phối điểm gốc N2** hoặc tỷ lệ đồng ý mức 4–5 để phản ánh mức lo ngại **cao hơn**. Không cần đảo nếu đang cố ý đo **mức độ lo ngại**.

Nếu mục tiêu là “trải nghiệm thuê thuận lợi tổng hợp”, có thể dùng **N2_score** sau đảo, với điểm cao nghĩa là **ít lo ngại hơn**. Đặt tên biến và nhãn biểu đồ phải cho biết rõ đang đo **mức lo ngại** hay **điểm thuận lợi sau đảo**.

## 6. Quy trình mã hóa an toàn: từ bản câu hỏi đến dữ liệu đã chấm điểm

### 6.1. Ghi metadata theo mục hỏi, không suy đoán từ tên cột

Một bảng **scoring key** nên có:

| Trường metadata | Giá trị minh họa | Tại sao cần |
|---|---|---|
| `instrument_version` | `v1-vi` | Biết phiên bản và ngôn ngữ câu hỏi đã sử dụng. |
| `item_id` | `N1` | Khóa mục ổn định, không dựa vào thứ tự xuất CSV. |
| `item_text` | “Tôi thấy khó tìm lựa chọn thuê phù hợp.” | Xác minh chiều ý nghĩa thật của phát biểu. |
| `response_min / response_max` | `1 / 5` | Đúng miền hợp lệ và công thức. |
| `anchor_at_min` | Hoàn toàn không đồng ý | Kiểm tra **đầu 1**. |
| `anchor_at_max` | Hoàn toàn đồng ý | Kiểm tra **đầu 5**. |
| `construct` | Trải nghiệm thuê thuận lợi | Biết **điểm cao nên có nghĩa gì**. |
| `reverse_required` | `TRUE` | Quy tắc mã hóa đã duyệt, không đoán từ chữ “không”. |
| `missing_codes` | Trống/NA; mã `99` nếu được xác nhận | Không đảo các mã thiếu như thể điểm thật. |
| `scoring_version` | `score-v1` | Truy nguyên các lần thay đổi công thức. |

Nếu khảo sát có nhiều ngôn ngữ hoặc nhiều phiên bản, nên có scoring key riêng hoặc metadata chứng minh **hai đầu thang và chiều nội dung tương đương**. Không áp dụng cùng một danh sách cột phải đảo cho mọi phiên bản nếu chưa kiểm tra.

### 6.2. Trình tự xử lý

1. **Đọc bản form và data contract.** Xác nhận nội dung từng câu, nhãn 1/5, kiểu lưu (số, chuỗi, mã lựa chọn) và các phiên bản.
2. **Đối soát grain.** Một người có một lần trả lời hay nhiều lần? Đã xử lý bản lưu nháp, trùng gửi và bản cập nhật chưa?
3. **Chuẩn hóa missing/sentinel theo nguồn.** Trống, `NA` và mã “bỏ qua” được xử lý riêng; không tự coi `0`, `99` là mức Likert.
4. **Kiểm tra miền 1–5.** Bản ghi ngoài miền phải báo lỗi hoặc cách ly, không âm thầm biến thành điểm hợp lệ.
5. **Giữ cột gốc.** Sinh các cột `P1_score`, `N1_score`... theo scoring key đã duyệt.
6. **Đảo đúng một lần**, chỉ trên những mục cần đảo và giá trị hợp lệ.
7. **Kiểm tra hai đầu mút và giá trị giữa**, tính chất đảo hai lần, tổng cặp điểm, bảo toàn missing và số dòng.
8. **Tính điểm gộp** nếu có cơ sở đo lường và quy tắc thiếu đã thống nhất.
9. **Báo kết quả và giới hạn:** số đáp án hợp lệ, tỷ lệ thiếu, scoring version, phân phối và cách tính.

```mermaid
flowchart TD
    A["Form khảo sát + nhãn 1/5 + construct"] --> B["Scoring key theo item và phiên bản"]
    B --> C["Giữ dữ liệu raw, xác minh grain"]
    C --> D["Chuẩn hóa missing, phát hiện mã ngoài miền"]
    D --> E["Giữ item thuận / đảo item nghịch đúng một lần"]
    E --> F["Test 1↔5, 2↔4, 3↔3, NA và đảo hai lần"]
    F --> G["Tính điểm theo quy tắc thiếu, đối soát"]
    G --> H["Báo phân phối, độ bao phủ và giới hạn"]
```

### 6.3. Vì sao phải xử lý mã ngoài miền trước khi đảo?

Nếu mã `99` có nghĩa là “Bỏ qua câu hỏi”, công thức `6-99=-93` tạo một số có thể bị đưa vào trung bình và làm điểm âm bất thường. Tương tự, `6-0=6` nằm ngoài thang 1–5.

**Sai:** `scored = 6 - raw` với mọi giá trị chưa xác minh, sau đó lọc bỏ giá trị âm. Việc này có thể che lỗi nhập liệu và đánh mất lý do thiếu.

**Đúng:** đọc metadata của câu hỏi, phân biệt **mã thiếu hợp lệ** với **giá trị thực ngoài miền**, chuẩn hóa có truy vết, **assert** mọi câu trả lời còn lại nằm trong `[1,5]`, rồi mới đảo điểm.

Nếu `1` và `5` được lưu dưới dạng nhãn chữ, phải chuyển dựa trên **mapping cụ thể của form**. Không giả định thứ tự chữ cái, thứ tự hiện trên file hay kiểu factor của R trùng với thứ tự mức độ đồng ý.

## 7. Thực hành Python/pandas: tạo score và kiểm thử hai đầu mút

Đoạn mã tự chứa dưới đây dùng đúng tám người R01–R08 và bốn mục P1/P2/N1/N2 ở mục 4. Thực hành yêu cầu `pandas`, `numpy`; không cần truy cập dữ liệu khảo sát thực.

### 7.1. Khởi tạo dữ liệu gốc, không sửa nội dung ban đầu

```python
import pandas as pd
import numpy as np

df = pd.DataFrame({
    "respondent_id": [
        "R01", "R02", "R03", "R04",
        "R05", "R06", "R07", "R08"
    ],
    "P1": [5, 4, 2, 3, 5, 1, 4, 3],
    "P2": [4, 4, 3, 2, 5, 2, 5, 4],
    "N1": [1, 2, 4, 3, 1, 5, 2, pd.NA],
    "N2": [2, 2, 5, 4, 1, 4, 1, 3],
})

raw_items = ["P1", "P2", "N1", "N2"]
positive_items = ["P1", "P2"]
reverse_items = ["N1", "N2"]

assert len(df) == 8
assert df["respondent_id"].is_unique

# Dùng nullable integer: dữ liệu thiếu giữ nguyên pd.NA.
df[raw_items] = df[raw_items].astype("Int64")

# Chỉ số 1..5 là câu trả lời hợp lệ.
invalid = (
    df[raw_items].notna()
    & ~df[raw_items].isin([1, 2, 3, 4, 5])
)
assert not invalid.any().any()
assert int(df["N1"].isna().sum()) == 1

raw_before_scoring = df[raw_items].copy(deep=True)
```

**Điểm kỹ thuật:** Kiểu `Int64` của pandas (chữ I viết hoa) hỗ trợ `pd.NA`. Trong bộ dữ liệu có giá trị thiếu, tránh ép mọi cột thành kiểu `int64` thông thường vì kiểu đó không biểu diễn `pd.NA` như một giá trị số nguyên.

Trong dữ liệu CSV thật, nên **kiểm tra chuỗi gốc** như `""`, `"99"`, `"Bỏ qua"` trước khi chuyển kiểu. Không dùng `pd.to_numeric(errors="coerce")` mà không ghi nhận các giá trị nào bị chuyển thành missing, vì điều đó có thể biến **lỗi nhập** thành **thiếu dữ liệu hợp lệ**.

### 7.2. Sinh cột score riêng theo scoring key

```python
for item in positive_items:
    df[f"{item}_score"] = df[item]

for item in reverse_items:
    df[f"{item}_score"] = 6 - df[item]

score_cols = [f"{item}_score" for item in raw_items]

print(df[["respondent_id", *raw_items, *score_cols]])

# Cột gốc vẫn nguyên vẹn sau khi sinh các cột score.
pd.testing.assert_frame_equal(
    df[raw_items], raw_before_scoring
)
```

Ở đoạn này, cột `N1_score` và `N2_score` là **đầu ra đã đảo**. Nếu chạy lại công thức `6 - df["N1_score"]` trên chính cột score, ta sẽ đảo **lần thứ hai** và trả về hướng gốc; vì vậy không nên dùng lại cột score như nguồn raw trong các lần chạy pipeline sau.

**Thiết kế để có thể chạy lại:** Luôn tạo score từ **cột raw bất biến**, không tạo từ score của lần chạy trước. Khi thay đổi scoring key, ghi version và tái tính từ raw.

### 7.3. Unit test riêng cho hai đầu và toàn bộ năm mức

```python
mapping = pd.DataFrame({"raw": [1, 2, 3, 4, 5]})
mapping["reversed"] = 6 - mapping["raw"]

assert mapping["reversed"].tolist() == [5, 4, 3, 2, 1]

# BẮT BUỘC test hai đầu: 1 -> 5 và 5 -> 1.
assert int(mapping.loc[mapping["raw"].eq(1), "reversed"].iloc[0]) == 5
assert int(mapping.loc[mapping["raw"].eq(5), "reversed"].iloc[0]) == 1

# Mốc gần hai đầu và trung điểm.
assert int(mapping.loc[mapping["raw"].eq(2), "reversed"].iloc[0]) == 4
assert int(mapping.loc[mapping["raw"].eq(4), "reversed"].iloc[0]) == 2
assert int(mapping.loc[mapping["raw"].eq(3), "reversed"].iloc[0]) == 3

# Đảo hai lần không đổi điểm gốc.
assert (6 - mapping["reversed"]).equals(mapping["raw"])

print(mapping)
```

Bảng `mapping` cần in ra:

```text
raw    1  2  3  4  5
rev    5  4  3  2  1
```

**Không chỉ test bằng dữ liệu thực:** Nếu không ai chọn mức 1 hoặc 5 trong tập khảo sát hiện tại, kiểm tra dữ liệu thực sẽ không bao phủ đầu mút. Tạo **bảng mapping 1..5 độc lập** như trên để tránh bỏ sót lỗi triển khai.

### 7.4. Unit test trên dữ liệu thật của bộ ví dụ

```python
for item in reverse_items:
    observed = df[item].notna()

    # Từng cặp raw + scored phải = 6.
    assert (
        df.loc[observed, item]
        + df.loc[observed, f"{item}_score"]
    ).eq(6).all()

    # Các giá trị thiếu vẫn thiếu.
    assert df[item].isna().equals(
        df[f"{item}_score"].isna()
    )

    # Mọi điểm sau đảo phải thuộc miền 1..5 hoặc NA.
    assert df[f"{item}_score"].dropna().between(1, 5).all()

scores = df.set_index("respondent_id")
assert scores.loc["R01", "N1_score"] == 5
assert scores.loc["R03", "N2_score"] == 1
assert scores.loc["R05", "N1_score"] == 5
assert scores.loc["R06", "N1_score"] == 1
assert pd.isna(scores.loc["R08", "N1_score"])
```

**Tính nhất quán hướng:** R05 đồng ý mạnh với P1/P2, phản đối mạnh N1/N2 nên các score đều cao; R06 làm ngược lại nên các score đều thấp. Đây là **sanity check theo tình huống**: hữu ích để bắt đảo nhầm cột, nhưng không thay thế kiểm định tâm trắc trên dữ liệu khảo sát thật.

### 7.5. Tạo điểm gộp với hai chính sách thiếu khác nhau

```python
df["n_answered"] = df[score_cols].notna().sum(axis=1)

# Chính sách A: chỉ có điểm nếu đủ cả 4 mục.
df["score_complete"] = df[score_cols].mean(
    axis=1, skipna=False
)

# Chính sách B: yêu cầu tối thiểu 3/4 mục.
df["score_min3"] = (
    df[score_cols].mean(axis=1, skipna=True)
    .where(df["n_answered"].ge(3))
)

result = df.set_index("respondent_id")

assert result["score_complete"].notna().sum() == 7
assert result.loc["R05", "score_complete"] == 5.0
assert result.loc["R06", "score_complete"] == 1.5
assert result.loc["R01", "score_complete"] == 4.5
assert result.loc["R03", "score_complete"] == 2.0
assert pd.isna(result.loc["R08", "score_complete"])

assert np.isclose(
    result["score_complete"].mean(), 24 / 7
)
assert np.isclose(
    result.loc["R08", "score_min3"], 10 / 3
)
assert np.isclose(
    result["score_min3"].mean(), 41 / 12
)

print(result[[
    *score_cols, "n_answered",
    "score_complete", "score_min3"
]])
```

**Các giá trị được đối soát**: R01=4,50; R02=4,00; R03=2,00; R04=2,50; R05=5,00; R06=1,50; R07=4,50. Với R08, quy tắc đủ bốn mục cho `NA`, còn quy tắc ít nhất ba mục cho `10/3≈3,33`. Phép trung bình cuối của bảy người đủ là `24/7≈3,429`.

Khi dùng cho một báo cáo chính thức, phải **ghi quy tắc thiếu trong đặc tả thang đo**, không để hàm mặc định `skipna=True` tự quyết định mà người đọc không biết.

### 7.6. Kiểm tra phân phối hai đầu thang sau đảo

```python
# N1 có 7 phản hồi hợp lệ; mức 1/5 phải hoán đổi tần số.
raw_counts = df["N1"].value_counts(dropna=True).reindex(
    [1, 2, 3, 4, 5], fill_value=0
)
scored_counts = df["N1_score"].value_counts(
    dropna=True
).reindex([1, 2, 3, 4, 5], fill_value=0)

for k in [1, 2, 3, 4, 5]:
    assert scored_counts.loc[k] == raw_counts.loc[6 - k]

assert int(raw_counts.sum()) == 7
assert int(scored_counts.sum()) == 7
assert df["N1"].isna().sum() == df["N1_score"].isna().sum()

print(pd.DataFrame({
    "raw_frequency": raw_counts,
    "scored_frequency": scored_counts
}))
```

Bảng phân phối bị **soi gương** qua mức giữa 3. Số người trả lời hợp lệ vẫn là **7**, không tự tăng lên 8 sau đảo; tỷ lệ thiếu phải được báo riêng.

## 8. Thực hành tương đương bằng R

R có thể thực hiện đảo chiều bằng phép trừ số học và giữ giá trị `NA`. Ví dụ dưới tự chứa và tái tạo đúng bộ tám người.

### 8.1. Dữ liệu và kiểm tra miền

```r
survey <- data.frame(
  respondent_id = sprintf("R%02d", 1:8),
  P1 = c(5L, 4L, 2L, 3L, 5L, 1L, 4L, 3L),
  P2 = c(4L, 4L, 3L, 2L, 5L, 2L, 5L, 4L),
  N1 = c(1L, 2L, 4L, 3L, 1L, 5L, 2L, NA_integer_),
  N2 = c(2L, 2L, 5L, 4L, 1L, 4L, 1L, 3L),
  stringsAsFactors = FALSE
)

raw_items <- c("P1", "P2", "N1", "N2")
stopifnot(
  nrow(survey) == 8L,
  !anyDuplicated(survey$respondent_id)
)

raw_values <- unlist(
  survey[raw_items], use.names = FALSE
)
stopifnot(all(
  is.na(raw_values) | raw_values %in% 1:5
))

raw_before <- survey[raw_items]
```

R phân biệt `NA` (thiếu), `NaN` (không phải một số trong một số phép toán) và `NULL` (không có đối tượng/thành phần) theo ngữ cảnh. Nếu `N1` bị thiếu, `6 - NA_integer_` cho `NA`, **không** biến thành 6 hay 3. Không đưa chuỗi `"Bỏ qua"` vào công thức trừ số học.

### 8.2. Tạo các cột điểm đã thống nhất chiều

```r
survey$P1_score <- survey$P1
survey$P2_score <- survey$P2
survey$N1_score <- 6L - survey$N1
survey$N2_score <- 6L - survey$N2

score_cols <- paste0(raw_items, "_score")

# Không thay đổi cột nguồn.
stopifnot(identical(survey[raw_items], raw_before))
stopifnot(sum(is.na(survey$N1_score)) == 1L)

print(survey[c("respondent_id", score_cols)])
```

### 8.3. Kiểm tra đủ hai đầu và trung điểm

```r
mapping <- data.frame(
  raw = 1:5,
  reversed = 6L - (1:5)
)

stopifnot(
  identical(mapping$reversed, 5:1),
  mapping$reversed[mapping$raw == 1L] == 5L,
  mapping$reversed[mapping$raw == 5L] == 1L,
  mapping$reversed[mapping$raw == 2L] == 4L,
  mapping$reversed[mapping$raw == 4L] == 2L,
  mapping$reversed[mapping$raw == 3L] == 3L,
  all(6L - mapping$reversed == mapping$raw)
)

for (item in c("N1", "N2")) {
  scored <- paste0(item, "_score")
  observed <- !is.na(survey[[item]])

  stopifnot(
    all(
      survey[[item]][observed]
      + survey[[scored]][observed] == 6L
    ),
    identical(
      is.na(survey[[item]]),
      is.na(survey[[scored]])
    )
  )
}

print(mapping)
```

### 8.4. Tính điểm với hai chính sách thiếu

```r
score_matrix <- as.matrix(survey[score_cols])
survey$n_answered <- rowSums(!is.na(score_matrix))

# Đủ bốn mục mới cho điểm:
survey$score_complete <- rowMeans(
  score_matrix, na.rm = FALSE
)

# Cho phép ít nhất 3/4 mục:
survey$score_min3 <- ifelse(
  survey$n_answered >= 3L,
  rowMeans(score_matrix, na.rm = TRUE),
  NA_real_
)

stopifnot(
  sum(!is.na(survey$score_complete)) == 7L,
  survey$score_complete[5] == 5,
  survey$score_complete[6] == 1.5,
  is.na(survey$score_complete[8]),
  isTRUE(all.equal(
    mean(survey$score_complete, na.rm = TRUE), 24/7
  )),
  isTRUE(all.equal(survey$score_min3[8], 10/3)),
  isTRUE(all.equal(mean(survey$score_min3), 41/12))
)

print(survey[c(
  "respondent_id", "n_answered",
  "score_complete", "score_min3"
)])
```

**Lưu ý so sánh hai ngôn ngữ:** Với R, `rowMeans(..., na.rm=FALSE)` giữ `NA` nếu có mục thiếu. Với pandas, `DataFrame.mean(axis=1, skipna=False)` làm điều tương đương. Khi bỏ qua thiếu (`na.rm=TRUE`/`skipna=True`), phải kiểm tra **số mục hợp lệ** trước khi cho ra điểm.

## 9. Kiểm tra chéo đầu thang, giá trị thiếu và scoring version

Một bộ kiểm thử tốt không chỉ có `assert` công thức, mà phải xác minh cả **ý nghĩa**.

| Ca kiểm thử | Dữ liệu vào | Kết quả phải có | Lỗi có thể bắt |
|---|---|---|---|
| **Nghịch chiều, đầu thấp** | N1=1, 1=Hoàn toàn không đồng ý | N1_score=**5** | Quên đảo hoặc hiểu sai nhãn 1. |
| **Nghịch chiều, đầu cao** | N1=5, 5=Hoàn toàn đồng ý | N1_score=**1** | Quên đảo hoặc hiểu sai nhãn 5. |
| **Nghịch chiều, điểm gần đầu** | N1=2 và N1=4 | 4 và 2 | Công thức lệch một đơn vị. |
| **Điểm trung lập** | N1=3 | N1_score=**3** | Chuyển trung lập thành cực trị. |
| **Thuận chiều** | P1=5 | P1_score=**5** | Đảo nhầm cả cột thuận chiều. |
| **Thiếu thật** | N1=NA | N1_score=**NA** | Điền hoặc đảo nhầm missing. |
| **Mã ngoài miền** | N1=99 trong form 1–5 | Báo lỗi/cách ly trước khi đảo | Tạo `-93` vô nghĩa. |
| **Hai lần đảo** | reverse(reverse(2)) | **2** | Phát hiện bước xử lý trùng hoặc thiếu version. |
| **Bảo toàn hàng** | 8 người trước xử lý | 8 người sau xử lý | JOIN/lọc làm mất hoặc nhân bản người. |
| **Phân phối đảo chiều** | Tần số điểm 1 ở N1 | Bằng tần số điểm 5 ở N1_score | Đảo sai chỉ một phần dữ liệu. |
| **Hai đầu nhãn đảo ngược** | `1` đồng ý, `5` không đồng ý | Dùng scoring key khác | Mã hóa theo thói quen, không theo form. |

### 9.1. Không được đảo hai lần trong pipeline

Một lỗi dễ xảy ra khi upstream đã xuất `N1_score` nhưng downstream tưởng đó là điểm gốc và tiếp tục tính `6 - N1_score`. Khi đó cột sau cùng trở về **chiều tiêu cực**, dù vẫn nằm trong 1–5 và vẫn qua được kiểm tra miền giá trị.

Để phòng tránh:

- Đặt tên cột có hậu tố `_raw` và `_score` hoặc lưu cấu trúc metadata phân biệt rõ.
- Ghi `scoring_version`, `instrument_version` và danh sách item phải đảo.
- Bước xử lý chỉ lấy dữ liệu **raw bất biến** làm đầu vào, không tái xử lý cột đã score.
- Kiểm tra các **tình huống ý nghĩa** như R05/R06; chỉ kiểm tra mọi điểm từ 1–5 **không đủ** phát hiện đảo hai lần.

### 9.2. Những lỗi không thể bắt bằng mỗi công thức

Công thức `6-x` có thể chạy chính xác về số học nhưng **sai về đo lường** nếu:

- Mục hỏi đã được viết theo hướng thuận lợi, nhưng lại gắn nhãn “negative” vì có chữ “không”.
- Biểu mẫu thật dùng `1 = Hoàn toàn đồng ý`, `5 = Hoàn toàn không đồng ý`.
- Người dùng thấy **các nhãn riêng cho từng câu**, không cùng một thang chuẩn như metadata dự kiến.
- File dữ liệu chứa **giá trị đã đảo sẵn** từ nhà cung cấp khảo sát.
- Bản dịch thay đổi chiều ý nghĩa, hoặc một câu có **hai phủ định** dễ hiểu sai.
- Người trả lời gặp câu hỏi dạng “Không áp dụng”, nhưng mã được xem như mức Likert hợp lệ.

Các trường hợp này cần kiểm tra **mẫu biểu, cấu hình xuất dữ liệu, phiên bản và sự hiểu của người trả lời**. Một unit test trên bảng số chỉ xác minh phần **mã hóa đã triển khai**, không tự xác minh sự phù hợp giữa mã và ngữ nghĩa khảo sát.

## 10. Đảo điểm trong bối cảnh phân tích khảo sát thật

### 10.1. Mục hỏi nghịch chiều có thể tạo “hiệu ứng phương pháp”

Câu hỏi nghịch chiều đôi khi được đưa vào để phát hiện **thói quen đồng ý mọi câu (acquiescence)** hoặc trả lời máy móc, nhưng chúng cũng có thể:

- Làm người trả lời đọc nhầm câu do phủ định.
- Tạo nhóm phản hồi mang đặc trưng **cách diễn đạt**, thay vì khác biệt về trải nghiệm.
- Làm giảm độ nhất quán giữa các mục hỏi vì người dùng hiểu một số câu khác hướng dự kiến.
- Ảnh hưởng khác nhau theo ngôn ngữ, trình độ đọc hiểu hoặc thiết bị.

Không được tuyên bố rằng thêm vài câu nghịch chiều sẽ tự động **khử thiên lệch trả lời**. Nên khảo sát thử, kiểm tra thống kê theo từng item, và xem các mục nghịch chiều có tạo nhân tố phương pháp riêng hay không.

### 10.2. Phát hiện trả lời mâu thuẫn không đồng nghĩa phát hiện gian lận

Ví dụ, một người đồng ý mạnh cả:

- “Tôi dễ dàng tìm lựa chọn thuê phù hợp.”
- “Tôi thấy rất khó tìm lựa chọn thuê phù hợp.”

Đó là dấu hiệu **cần kiểm tra** nếu hai mục cùng đo một trải nghiệm và đặt trong cùng bối cảnh. Nhưng không nên tự kết luận người đó cố tình trả lời sai; họ có thể hiểu hai câu theo các giai đoạn hoặc loại phòng khác nhau, hoặc câu hỏi mơ hồ.

Nếu muốn gắn cờ **response inconsistency**, cần quy tắc rõ ràng, cân nhắc câu chữ, thời điểm, sự nhầm lẫn và quyền riêng tư. Đảo điểm hỗ trợ so sánh cùng chiều nhưng **không thay thế quy trình đánh giá chất lượng phản hồi**.

### 10.3. Điểm gộp không tự có tính hợp lệ

Bốn câu P1/P2/N1/N2 được chọn để minh họa. Một thang đo vận hành chính thức nên xem:

1. **Nội dung:** Các câu có thực sự cùng đo “trải nghiệm thuê thuận lợi” không?
2. **Chiều đo:** Có một chiều chung hay nhiều chiều (dễ sử dụng, giá, minh bạch, rủi ro)?
3. **Độ nhất quán:** Các câu đã cùng chiều có tương quan phù hợp không?
4. **Tính ổn định:** Kết quả có nhất quán theo thời gian, kênh, quốc gia, ngôn ngữ?
5. **Phân phối:** Có hiệu ứng sàn/trần, nhiều giá trị thiếu hoặc câu rất dễ/khó đồng ý?
6. **Độ tin cậy và hiệu lực:** Có đánh giá phù hợp với mục tiêu đo lường, cỡ mẫu và giả định dữ liệu không?

**Không tính Cronbach's alpha trên tám người giả định rồi tuyên bố thang đo đã đạt chuẩn.** Việc chọn hệ số tin cậy hoặc mô hình nhân tố phụ thuộc thiết kế thang, mức dữ liệu và chất lượng mẫu; mẫu tám người là để luyện mã hóa, không đủ để khẳng định tính chất tâm trắc.

### 10.4. Khi so sánh nhóm hoặc theo thời gian

Nếu kết quả khảo sát phục vụ so sánh kênh `organic` và `paid` hoặc trước/sau thay đổi sản phẩm:

- Bảo đảm **cùng văn bản câu hỏi, cùng nhãn đầu thang và cùng công thức score**, hoặc có quy trình liên kết thang hợp lệ.
- Kiểm tra tỷ lệ không phản hồi và cơ cấu người trả lời; mẫu khảo sát tự nguyện có thể không đại diện cho toàn bộ người dùng.
- Ghi số mẫu `n` và độ bất định, không chỉ báo trung bình đã làm tròn.
- Không biến chênh lệch điểm sau chiến dịch thành **tác động nhân quả** nếu chưa có thiết kế kiểm chứng.
- Nếu một phiên bản form đã đảo sẵn điểm xuất kho, không đảo lại khi hợp nhất.

Kết quả đo lường có thể đưa tiếp vào **khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo**, nhưng phải có metadata đo lường để người phân tích biết **điểm cao có nghĩa gì**.

## 11. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| Đảo mọi câu có từ “không” | “Không gặp khó khăn” có thể là câu **thuận chiều**. | Xác định chiều nghĩa theo construct, rà văn bản từng câu. |
| Chỉ biết mã 1–5, không biết nhãn ở hai đầu | Có biểu mẫu 1=đồng ý, 5=không đồng ý. | Đối chiếu form thật, kiểm tra cả đầu 1 và đầu 5. |
| Mặc định mọi mục hỏi có thang giống nhau | Có câu dùng 0–10, câu dùng 1–5 hoặc nhãn riêng. | Metadata theo item, xác minh `min`/`max`. |
| Dùng `6-x` cho thang 0–4 | Điểm gốc 0 thành 6 ngoài miền. | Dùng `min+max-x`, với 0–4 là `4-x`. |
| Đảo cả mã bỏ qua `99` | Tạo điểm `-93` không có nghĩa. | Chuẩn hóa missing trước; bắt lỗi ngoài miền. |
| Điền `NA` bằng 3 trước khi tạo score | Tự giả định người trả lời trung lập. | Giữ missing; chỉ impute nếu có phương pháp được duyệt. |
| Đảo hai lần | Trở lại hướng gốc nhưng vẫn 1–5 nên khó phát hiện. | Sinh từ raw bất biến, version hóa, kiểm tra tình huống ý nghĩa. |
| Sửa cột raw trực tiếp | Mất khả năng kiểm chứng người dùng chọn gì. | Lưu `*_raw` và `*_score` riêng. |
| Gộp P1/P2/N1/N2 trước khi đảo | Người tích cực và tiêu cực có thể cùng điểm thô. | Đảo đúng một lần rồi mới cân nhắc điểm gộp. |
| `mean(skipna=True)` mà không báo số mục | Người trả lời 3 mục được so ngang 4 mục một cách ngầm định. | Định nghĩa số mục tối thiểu, báo `n_answered`. |
| Điểm tổng hợp từ nhiều chiều được gọi là thang đã xác thực | Không chứng minh các mục đo cùng construct. | Kiểm tra nội dung, cấu trúc và độ tin cậy ở mẫu phù hợp. |
| So phiên bản survey mà không đối soát nhãn | Một phiên bản đảo thứ tự đáp án, làm điểm ngược chiều. | Dùng scoring key theo phiên bản/ngôn ngữ và kiểm thử endpoint. |
| Thấy điểm cao là kết luận “người dùng hài lòng” | Điểm có thể từ mẫu nhỏ, thiên lệch hoặc định nghĩa chưa được kiểm định. | Báo định nghĩa, phân phối, n và giới hạn suy luận. |

## 12. Bài tập tự luyện

### Bài 1 — Bảng ánh xạ đảo chiều thang 1–5

Với phát biểu nghịch chiều và nhãn `1=Hoàn toàn không đồng ý`, `5=Hoàn toàn đồng ý`, hãy viết điểm sau đảo tương ứng với năm giá trị `1,2,3,4,5`. Giải thích **vì sao hai đầu 1 và 5 phải đổi chỗ** còn mức giữa 3 không đổi.

### Bài 2 — Câu có chữ phủ định nhưng không cần đảo

Một khảo sát muốn đo **mức thuận lợi khi sử dụng sản phẩm**. Biểu mẫu dùng `1=Hoàn toàn không đồng ý`, `5=Hoàn toàn đồng ý`. Đối với mỗi câu sau, hãy cho biết cần giữ hay đảo điểm:

1. “Tôi **không gặp trở ngại** khi gửi yêu cầu thuê.”
2. “Tôi cảm thấy quy trình thanh toán **không rõ ràng**.”
3. “Tôi dễ tìm thông tin về giá.”
4. “Tôi **không hài lòng** với thời gian phản hồi.”

### Bài 3 — Kiểm tra hai đầu khi biểu mẫu đảo nhãn

Cùng một câu “Tôi thấy khó tìm lựa chọn thuê”, nhưng form mới dùng `1=Hoàn toàn đồng ý` và `5=Hoàn toàn không đồng ý`. Với construct “thuận lợi cao hơn là tốt hơn”, câu này còn phải dùng `6-x` hay không? Một người chọn 1 thì điểm nên thấp hay cao?

### Bài 4 — Tính score cho hai người

Người R05 chọn `P1=5,P2=5,N1=1,N2=1`; R06 chọn `P1=1,P2=2,N1=5,N2=4`. Tính trung bình thô và trung bình sau đảo đúng hai mục N1/N2. Việc hai người cùng có điểm thô `3,00` cho thấy điều gì?

### Bài 5 — Miền điểm khác

Viết công thức và đối soát hai đầu cho các thang: (a) `1–7`, (b) `0–4`, (c) `0–10`. Nếu một nguồn mã hóa câu trả lời “bỏ qua” bằng `0` trong **thang hợp lệ 1–5**, có được dùng `6-0` không?

### Bài 6 — Giá trị thiếu và điểm tổng hợp

R08 trả lời P1=3, P2=4, N1 thiếu, N2=3. Tính điểm nếu yêu cầu **đủ 4/4 mục**, và nếu cho phép **ít nhất 3/4 mục** với trung bình các mục có mặt. Giải thích vì sao điểm của R08 không tự động bằng `3,25`.

### Bài 7 — Đối soát item và điểm trung bình

Tính trung bình **N1 gốc** trên bảy người trả lời, trung bình **N1 đã đảo** trên đúng bảy người đó và trung bình **N2 đã đảo** trên tám người. Nêu công thức liên hệ giữa trung bình raw và trung bình score của một mục nghịch chiều khi tập quan sát giống nhau.

### Bài 8 — Phát hiện đảo hai lần

Pipeline A tạo `N1_score=6-N1_raw`. Pipeline B sau đó lấy `N1_score` làm đầu vào và tính `6-N1_score`, đồng thời đặt tên đầu ra là `N1_score_final`. Các giá trị có còn nằm trong 1–5 không? Vì sao kiểm tra miền điểm không đủ và bạn sẽ bổ sung kiểm tra nào?

### Bài 9 — Viết unit test trên dữ liệu không có hai đầu

Một mẫu khảo sát thực chỉ có câu trả lời mức 2, 3, 4 ở mục N1. Làm sao kiểm tra chắc chắn code vẫn xử lý đúng **1→5** và **5→1**, dù không có người trả lời ở hai mức đó?

### Bài 10 — Rà soát bộ câu hỏi trước phân tích

Nhóm muốn gộp điểm “dễ dùng”, “giá rõ ràng”, “ít lo ngại chi phí”, “tìm kiếm thuận tiện” thành một chỉ số. Ngoài đảo chiều đúng, cần kiểm tra những yếu tố gì trước khi tuyên bố chỉ số đã đo được một construct nhất quán?

### Bài 11 — Từ mã gốc đến quyết định kinh doanh

Một người quản lý thấy điểm N2 **gốc** tăng từ 2,4 lên 3,8 qua hai đợt khảo sát, với phát biểu “Tôi lo ngại sẽ có chi phí không rõ ràng”. Nếu hai đợt đều dùng **1=Hoàn toàn không đồng ý** và **5=Hoàn toàn đồng ý**, điểm “thuận lợi sau đảo” tương ứng đổi thế nào? Có được kết luận ngay chính sách mới **gây ra** thay đổi không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** `6-x` cho các giá trị `1,2,3,4,5` lần lượt là **5,4,3,2,1**. Mức 1 là không đồng ý mạnh với phát biểu bất lợi nên thuận lợi cao (5); mức 5 đồng ý mạnh với bất lợi nên thuận lợi thấp (1); trung lập 3 giữ nguyên.

**Bài 2.** (1) **Giữ**: không gặp trở ngại là thuận lợi. (2) **Đảo**: đồng ý rằng không rõ ràng là bất lợi. (3) **Giữ**: dễ tìm thông tin là thuận lợi. (4) **Đảo**: không hài lòng là bất lợi. Quy tắc dựa vào **ý nghĩa khi đồng ý**, không dựa vào chữ “không”.

**Bài 3.** Với form có `1=đồng ý`, `5=không đồng ý`, câu nghịch chiều “khó tìm” **đã có điểm cao là ít khó khăn** nên **giữ nguyên**, không đảo. Người chọn 1 đồng ý mạnh với khó khăn, điểm thuận lợi phải **thấp**. Nếu form khác có nhãn/ý nghĩa đặc biệt, cần kiểm tra lại thay vì áp dụng công thức máy móc.

**Bài 4.** R05 trung bình thô `(5+5+1+1)/4=3{,}00`, sau đảo `(5+5+5+5)/4=5{,}00`. R06 trung bình thô `(1+2+5+4)/4=3{,}00`, sau đảo `(1+2+1+2)/4=1{,}50`. Gộp thô làm mất sự khác biệt trái chiều của phản hồi.

**Bài 5.** Thang 1–7: `8-x`, **1↔7**, giữa 4 giữ nguyên. Thang 0–4: `4-x`, **0↔4**, giữa 2 giữ nguyên. Thang 0–10: `10-x`, **0↔10**, giữa 5 giữ nguyên. `0` là mã bỏ qua của thang 1–5 phải được chuẩn hóa thành missing theo hợp đồng, **không** tính `6-0=6`.

**Bài 6.** Đủ bốn mục → **NA**, vì N1 thiếu. Cho phép ba mục: N2_score=3, nên `(3+4+3)/3=10/3≈3{,}333`. Giá trị `3,25` chỉ xuất hiện khi **tự điền N1=3** rồi chia bốn; đó là giả định mới, không phải câu trả lời quan sát.

**Bài 7.** N1 gốc có tổng 18 trên 7 người → `18/7≈2{,}571`; N1 đảo có tổng `7×6-18=24` → `24/7≈3{,}429`. N2 gốc có tổng 22 trên 8 người → N2 đảo `(8×6-22)/8=26/8=3{,}25`. Với cùng tập quan sát: `mean(6-X)=6-mean(X)`.

**Bài 8.** Các giá trị cuối vẫn thuộc **1–5**, nhưng trở lại điểm raw (`6-(6-x)=x`), nên hướng sai. Cần scoring key/version, cột raw bất biến, kiểm tra `raw + score = 6` và các ca ý nghĩa như R05, R06; không chỉ kiểm tra khoảng giá trị.

**Bài 9.** Tạo **bảng test độc lập** với đủ năm điểm raw `1,2,3,4,5`, tính `6-x`, assert kết quả `5,4,3,2,1`, kiểm tra riêng hai đầu và trung điểm. Không phụ thuộc phân phối có trong dữ liệu khảo sát thật.

**Bài 10.** Cần kiểm tra nội dung câu hỏi, tính dễ hiểu và bản dịch, chiều đo chung, cấu trúc nhân tố, tính nhất quán nội bộ, phân phối sàn/trần, tỷ lệ thiếu, số lượng người tham gia và sự ổn định giữa các nhóm/đợt. Đảo chiều chỉ chuẩn hóa mã, **không chứng minh hiệu lực của thang đo**.

**Bài 11.** N2 gốc tăng từ 2,4 lên 3,8 nghĩa là **mức đồng ý với lo ngại tăng** theo thang đã nêu. Điểm thuận lợi đảo từ `6-2{,}4=3{,}6` xuống `6-3{,}8=2{,}2`. Chưa thể kết luận chính sách gây ra thay đổi vì cần kiểm tra mẫu, cách đo, thời gian, nhóm người trả lời và các yếu tố đồng thời.

</details>

## 13. Checklist trước khi công bố điểm khảo sát

- [ ] Đã ghi rõ **construct** cần đo và “điểm cao hơn” có nghĩa gì.
- [ ] Đã đọc **nội dung từng mục** để xác định thuận/nghịch, không chỉ dò từ phủ định.
- [ ] Đã kiểm tra **nhãn ở hai đầu thang** trên chính phiên bản form/ngôn ngữ được sử dụng.
- [ ] Mã gốc đúng miền điểm, xử lý riêng **NA, bỏ qua, không áp dụng, mã 0/99** theo data contract.
- [ ] Cột raw được giữ nguyên; cột score được sinh từ raw theo scoring key có version.
- [ ] Các mục nghịch chiều được đảo **đúng một lần**, mục thuận chiều được giữ nguyên.
- [ ] Unit test có **1→5, 5→1, 2→4, 4→2, 3→3**, và đảo hai lần trả về gốc.
- [ ] Số người, số câu trả lời hợp lệ và số giá trị thiếu được bảo toàn/giải thích.
- [ ] Đã kiểm tra phân phối phản hồi, các tình huống ý nghĩa trái chiều và tên cột score.
- [ ] Quy tắc tính điểm gộp, số mục tối thiểu và cách xử lý thiếu được ghi trước khi phân tích.
- [ ] Không tự coi phép đảo điểm là kiểm định tính hợp lệ/độ tin cậy của thang đo.
- [ ] Báo cáo nêu **số người trả lời, hướng điểm, phiên bản khảo sát và giới hạn suy luận**.

## Ghi nhớ

**Đảo chiều câu hỏi phủ định là chuẩn hóa hướng điểm, không phải đổi ý kiến của người trả lời.** Bắt đầu từ **construct**, đọc nội dung từng câu và kiểm tra **hai đầu nhãn trả lời**. Với thang 1–5 có `1=Hoàn toàn không đồng ý` và `5=Hoàn toàn đồng ý`, một mục nghịch chiều cần `x_{\mathrm{rev}}=6-x`: **1↔5, 2↔4, 3↔3**; missing giữ nguyên. Giữ riêng dữ liệu gốc, kiểm tra miền điểm, tránh đảo hai lần, xác định quy tắc điểm gộp và giới hạn tâm trắc trước khi so sánh nhóm hoặc thời gian. Nhờ đó, các kết quả khảo sát đưa vào khám phá dữ liệu, kiểm định, phân khúc và dự báo trong **DATA_ANALYTICS** mới có hướng diễn giải nhất quán và có căn cứ.
