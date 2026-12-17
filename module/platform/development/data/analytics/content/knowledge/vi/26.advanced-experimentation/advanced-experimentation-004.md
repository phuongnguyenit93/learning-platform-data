# Giảm phương sai bằng CUPED với dữ liệu đo trước can thiệp

## Mục tiêu học tập

Trong một A/B test, hai nhóm người dùng được phân ngẫu nhiên có thể vẫn khác nhau **do may rủi** về mức độ hoạt động trước thử nghiệm. Nếu người vốn hoạt động nhiều có xu hướng tiếp tục hoạt động nhiều, sự khác biệt sẵn có đó làm cho so sánh chỉ số sau thử nghiệm **nhiễu hơn**. Chúng ta muốn ước lượng tác động của phiên bản B mà không để biến động lịch sử che lấp hiệu ứng.

**CUPED** (*Controlled-experiment Using Pre-Experiment Data*) là một kỹ thuật **giảm phương sai** của ước lượng trong thử nghiệm bằng cách dùng những thông tin được đo **trước khi người dùng có thể chịu tác động của treatment**. CUPED không “sửa” một thiết kế không ngẫu nhiên, không tự khử bias do thiếu dữ liệu, và cũng không bảo đảm mọi chỉ số đều giảm phương sai.

Bài học sẽ trả lời:

1. Vì sao biến đo trước treatment có tương quan với outcome sau treatment giúp **giảm phương sai**?
2. Công thức `Y_i^*=Y_i-\theta(X_i-\mu_X)` có ý nghĩa gì; chọn `\theta` như thế nào?
3. Vì sao cần dùng **cùng một quy tắc điều chỉnh** cho A và B, và giữ nhất quán **estimand, population, grain và cửa sổ**?
4. Khi nào CUPED có thể diễn giải như điều chỉnh hồi quy **ANCOVA**, khi nào hai cách thực hiện khác nhau?
5. Cần tính **standard error** thế nào nếu `\theta` được ước lượng từ chính dữ liệu thử nghiệm?
6. Phải xử lý thế nào với **biến nền thiếu dữ liệu**, **biến sau điều trị**, **triggered analysis**, **metric dạng tỷ lệ**, **cluster randomization** và dị biệt hiệu ứng?
7. Tái tạo toàn bộ phép tính bằng **Python** và **R**, kèm bài tập có đáp án.

Bài thuộc chương **Thử nghiệm nâng cao** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. **Mọi tình huống và con số bên dưới đều là dữ liệu giả định để học**, không phải kết quả thực nghiệm của doanh nghiệp.

## 1. Chốt mục tiêu và đơn vị phân tích trước khi điều chỉnh

### 1.1. Một thử nghiệm sản phẩm minh họa

Giả sử đội sản phẩm cho thuê kiểm tra giao diện B có giúp tăng **số phiên hoạt động trên mỗi người dùng trong bảy ngày** hay không.

| Thành phần | Định nghĩa trong bài |
|---|---|
| **Population mục tiêu** | Người dùng đã đủ điều kiện tham gia A/B test tại thời điểm phân nhóm `t_0`. |
| **Đơn vị phân ngẫu nhiên** | `user_id` ổn định; mỗi người chỉ ở A hoặc B. |
| **A/B** | A là trải nghiệm hiện tại; B là phiên bản thử nghiệm. |
| **Outcome `Y_i`** | Số phiên hoạt động của người dùng `i` trong **7 ngày sau `t_0`**; có thể bằng 0. |
| **Covariate `X_i`** | Số phiên hoạt động trong **7 ngày ngay trước `t_0`**, không chứa sự kiện hậu treatment. |
| **Mục tiêu kinh doanh** | Tác động trung bình B−A lên **số phiên/người trong 7 ngày**, đơn vị là phiên/người. |
| **Phân tích chính** | **Intention-to-treat (ITT)** theo nhánh được phân, kể cả người không mở lại ứng dụng sau `t_0`. |
| **Data grain** | Một hàng mỗi `user_id`/experiment/version; hai biến `X` và `Y` tính trên cùng người. |

Giả sử randomization theo người dùng hợp lệ, các cửa sổ đo đã đủ trưởng thành và không có chênh lệch tracking giữa A/B. Chúng ta sẽ nói rõ phần nào là **tính toán số học**, phần nào cần các **giả định suy luận nhân quả**.

Nếu một người có 20 lượt event, đó vẫn là **một người dùng** trong phép so sánh này. Không biến 20 event thành 20 quan sát độc lập rồi báo standard error sai.

### 1.2. Estimand vẫn là tác động B trừ A

Gọi `Y_i(1)` là số phiên nếu người dùng được gán B, `Y_i(0)` nếu được gán A. Estimand mục tiêu:

\[
\tau=E[Y(1)-Y(0)].
\]

Trong một thử nghiệm ngẫu nhiên hợp lệ, chênh lệch trung bình sau treatment:

\[
\widehat\tau_{\mathrm{raw}}
=\overline Y_B-\overline Y_A
\]

là một estimator tự nhiên của tác động trung bình đối với population đã định nghĩa. **CUPED thay cách ước lượng để tăng độ chính xác, không đổi estimand thành “tác động lên residual”** nếu thực hiện đúng với cùng tập người dùng và covariate trước điều trị.

### 1.3. Tại sao mức hoạt động trước thử nghiệm có ích?

Người có nhiều phiên trong bảy ngày trước phân nhóm thường có nhiều phiên hơn trong tuần tiếp theo. Vì vậy `X` chứa thông tin giúp dự đoán biến động tự nhiên của `Y` **không do B tạo ra**.

Ví dụ: A tình cờ có ít người hoạt động sẵn hơn B. Chênh lệch `\bar Y_B-\bar Y_A` khi đó gồm cả **hiệu ứng B (nếu có)** và **biến động do phân nhóm vô tình mất cân đối về `X`**. Trừ đi thành phần `\theta(\bar X_B-\bar X_A)` có thể khiến phép so sánh ít nhiễu hơn.

**Không nhầm:**

- **Hiệu quả dự báo `Y` bằng `X`** là một yếu tố quyết định khả năng giảm phương sai.
- **Cân bằng `X` giữa A/B** là một hệ quả trong kỳ vọng của randomization, **không đòi hỏi trung bình `X` của hai nhánh phải bằng chính xác ở mẫu hữu hạn**.
- **CUPED không chữa confounding** của một so sánh A/B vốn không được phân ngẫu nhiên; trường hợp quan sát cần một thiết kế nhận diện riêng.

## 2. Công thức CUPED từ ý tưởng control variates

### 2.1. Điều chỉnh outcome theo biến nền đo trước

Với outcome sau treatment `Y_i`, covariate trước treatment `X_i` và hằng số trung tâm `\mu_X`, định nghĩa:

\[
\boxed{
Y_i^*=Y_i-\theta(X_i-\mu_X)
}
\]

Ở đây:

- `Y_i^*` là **outcome đã điều chỉnh** dùng để tính trung bình nhóm và uncertainty.
- `\theta` là hệ số biểu diễn bao nhiêu đơn vị `Y` được điều chỉnh trên một đơn vị `X`.
- `\mu_X` là hằng số trung tâm **giống nhau ở A và B**; có thể là trung bình `X` của toàn tập đủ điều kiện, hoặc một giá trị tham chiếu được chốt từ trước.

Với hai nhóm dùng **cùng `\theta` và cùng `\mu_X`**:

\[
\begin{aligned}
\widehat\tau_{\mathrm{CUPED}}
&=\overline{Y^*}_B-\overline{Y^*}_A\\
&=(\overline Y_B-\overline Y_A)
 -\theta(\overline X_B-\overline X_A).
\end{aligned}
\]

**Hằng số `\mu_X` triệt tiêu** trong phép lấy chênh lệch hai trung bình. Do đó chọn `\mu_X=0`, `\bar X_{\mathrm{pooled}}` hay một giá trị chung khác **không thay đổi chênh lệch điểm** khi `\theta` giữ nguyên. Tuy nhiên centering giúp diễn giải và kiểm tra implementation.

### 2.2. Tại sao trừ một biến trước điều trị không tự thay đổi hiệu ứng?

Trong một thiết kế randomization đúng, `X` đã được đo trước khi `T` xảy ra, nên:

\[
E[X\mid T=B]=E[X\mid T=A]
\]

**trong kỳ vọng theo cơ chế phân ngẫu nhiên**. Với một `\theta` cố định, hoặc được chốt từ dữ liệu độc lập trước thử nghiệm:

\[
E[\widehat\tau_{\mathrm{CUPED}}]
=E[\bar Y_B-\bar Y_A]
-\theta E[\bar X_B-\bar X_A]
=\tau
\]

theo các giả định/định nghĩa của thiết kế tương ứng. Trừ đi chênh lệch baseline trung bình **bằng 0 trong kỳ vọng**, nên không làm biến mất hiệu ứng cần ước lượng.

**Hạn chế:** Một `\hat\theta` **ước lượng từ chính dữ liệu hậu treatment** là đại lượng ngẫu nhiên; không nên lấy công thức `\theta` cố định ở trên làm chứng minh **unbiased chính xác ở mọi mẫu hữu hạn**. Cần tính uncertainty phù hợp, hoặc dùng hệ số được ước lượng độc lập, ANCOVA hay thủ tục randomization/splitting thích hợp.

### 2.3. Phương sai outcome sau điều chỉnh

Xét một population, một `\theta` cố định:

\[
\operatorname{Var}(Y-\theta X)
=\operatorname{Var}(Y)
+\theta^2\operatorname{Var}(X)
-2\theta\operatorname{Cov}(Y,X).
\]

Lấy đạo hàm theo `\theta` và cho bằng 0:

\[
2\theta\operatorname{Var}(X)
-2\operatorname{Cov}(Y,X)=0.
\]

Nếu `\operatorname{Var}(X)>0`:

\[
\boxed{
\theta_{\mathrm{opt}}
=\frac{\operatorname{Cov}(Y,X)}
{\operatorname{Var}(X)}
}
\]

Đây là hệ số dốc trong phép hồi quy tuyến tính `Y` theo `X` có intercept, khi mục tiêu tối thiểu hóa **phương sai của residual `Y-\theta X`** trong population xem xét.

Thay `\theta_{\mathrm{opt}}` vào công thức:

\[
\operatorname{Var}(Y^*)
=\operatorname{Var}(Y)
-\frac{\operatorname{Cov}(Y,X)^2}
{\operatorname{Var}(X)}.
\]

Đặt `\rho=\operatorname{Corr}(Y,X)`:

\[
\boxed{
\frac{\operatorname{Var}(Y^*)}
{\operatorname{Var}(Y)}
=1-\rho^2
}
\]

khi dùng `\theta_{\mathrm{opt}}` và các phương sai/tương quan được tính **trên cùng một population**, với `\operatorname{Var}(X),\operatorname{Var}(Y)>0`.

**Điều kiện quan trọng:** `1-\rho^2` là công thức của **phương sai outcome đã điều chỉnh** theo mô hình một biến và `\theta` tối ưu ở population đó; **không mặc nhiên chính xác cho phương sai của hiệu trung bình A/B** nếu hai nhóm khác phương sai, cỡ mẫu, tương quan hoặc estimator `\hat\theta` được fit theo cách khác.

### 2.4. Điều gì xảy ra khi tương quan bằng 0?

Nếu `\operatorname{Cov}(Y,X)=0` thì `\theta_{\mathrm{opt}}=0`. Không có tín hiệu tuyến tính hữu ích để loại bỏ, và CUPED lý tưởng không giảm phương sai.

Nếu chọn sai dấu hoặc chọn `\theta` quá lớn, phương sai của `Y^*` có thể **tăng**. Tương quan **âm** vẫn có thể hữu ích: `\theta_{\mathrm{opt}}` sẽ âm, điều chỉnh đúng hướng vẫn có thể giảm phương sai.

### 2.5. Vật lý trực giác về mô hình

```mermaid
flowchart LR
    X["X: Phiên 7 ngày trước t0"] --> Y["Y: Phiên 7 ngày sau t0"]
    T["T: Random A/B tại t0"] --> Y
    X --> C["Ước lượng phần Y dự đoán từ X"]
    Y --> R["Y* = Y - θ(X - μX)"]
    C --> R
    R --> D["So E[Y*|B] - E[Y*|A]"]
```

Biến `X` đo **trước khi treatment có tác động**, nên giúp giảm nhiễu nền; ta không cố loại phần biến thiên **do chính treatment tạo ra**. Nếu lấy số phiên **sau khi người dùng thấy B** để làm `X`, ta có nguy cơ trừ đi **một phần tác động thật**.

## 3. Bộ dữ liệu đầy đủ 16 người dùng giả định

### 3.1. Định nghĩa cụ thể

Giả sử 16 người được phân ngẫu nhiên vào A hoặc B, **8 người mỗi nhánh**, một người một dòng. `X` là số phiên trong tuần **trước** `t_0`, còn `Y` là số phiên trong tuần **sau** `t_0`. Để dễ kiểm tra số học, người học được cung cấp thêm cột `e` chỉ là phần biến động trong **cách dựng số liệu**:

\[
Y_i=2X_i+2T_i+e_i,\quad
T_i=\begin{cases}0,&A\\1,&B.\end{cases}
\]

**Lưu ý:** Công thức dựng dữ liệu chỉ phục vụ kiểm tra phép tính; trong thử nghiệm thật, analyst **không biết trước công thức tạo outcome hay tác động nhân quả**. Cũng không coi `e` là biến đo được trong pipeline.

### 3.2. Bảng 16 quan sát

| user_id | Nhánh | `T` | `X` trước | `e` dựng dữ liệu | `Y` sau |
|---|---|---:|---:|---:|---:|
| A01 | A | 0 | 1 | +1 | **3** |
| A02 | A | 0 | 2 | −1 | **3** |
| A03 | A | 0 | 3 | −1 | **5** |
| A04 | A | 0 | 4 | +1 | **9** |
| A05 | A | 0 | 5 | +1 | **11** |
| A06 | A | 0 | 6 | −1 | **11** |
| A07 | A | 0 | 7 | −1 | **13** |
| A08 | A | 0 | 8 | +1 | **17** |
| B01 | B | 1 | 2 | +1 | **7** |
| B02 | B | 1 | 3 | −1 | **7** |
| B03 | B | 1 | 4 | −1 | **9** |
| B04 | B | 1 | 5 | +1 | **13** |
| B05 | B | 1 | 6 | +1 | **15** |
| B06 | B | 1 | 7 | −1 | **15** |
| B07 | B | 1 | 8 | −1 | **17** |
| B08 | B | 1 | 9 | +1 | **21** |

Các kiểm tra:

- A có `X=1,\dots,8`; B có `X=2,\dots,9`.
- Vector `e` giống nhau theo **thứ tự dòng trong từng nhánh**: `(1,-1,-1,1,1,-1,-1,1)`; tổng bằng **0** và tích tổng với `X-\bar X` bằng **0** trong từng nhánh.
- Cả 16 giá trị `Y` là **số nguyên không âm**.
- `\bar X_A=4{,}5`, `\bar X_B=5{,}5`; trung bình pooled `\bar X=5`.
- `\bar Y_A=9`, `\bar Y_B=13`.

### 3.3. Tại sao baseline lại mất cân bằng trong mẫu đã random?

Chênh lệch baseline quan sát:

\[
\bar X_B-\bar X_A=5{,}5-4{,}5=\boxed{+1\text{ phiên/người}}.
\]

Trong một phép phân ngẫu nhiên hợp lệ, việc `\bar X_B\ne\bar X_A` **không đồng nghĩa randomization bị lỗi**. Các nhóm thường không giống nhau chính xác về mọi đặc điểm trước can thiệp trong **một lần random hữu hạn**.

Nếu dữ liệu có dấu hiệu **sample ratio mismatch**, đổi nhánh, hoặc phân nhóm theo vùng/thời gian không đúng thiết kế, phải xử lý **integrity** trước; CUPED **không sửa những lỗi đó**.

## 4. Ước lượng thô so với CUPED với hệ số đã cố định

### 4.1. Chênh lệch trung bình chưa điều chỉnh

Từ bảng:

\[
\bar Y_A
=\frac{3+3+5+9+11+11+13+17}{8}
=\frac{72}{8}
=\boxed{9}.
\]

\[
\bar Y_B
=\frac{7+7+9+13+15+15+17+21}{8}
=\frac{104}{8}
=\boxed{13}.
\]

\[
\widehat\tau_{\mathrm{raw}}
=13-9
=\boxed{\mathbf{+4\text{ phiên/người}}}.
\]

Đây là kết quả quan sát của một mẫu nhỏ, **không phải bằng chứng rằng tác động nhân quả trong population đúng bằng 4**.

### 4.2. Giả sử đã chốt `\theta=2` từ một mô hình/thông tin độc lập

Để minh họa **hệ số CUPED cố định** không bị ước lượng từ outcome của thử nghiệm hiện tại, giả sử quy trình trước thử nghiệm đã chốt:

\[
\theta=2,\qquad \mu_X=5.
\]

Khi đó:

\[
Y_i^*
=Y_i-2(X_i-5).
\]

Do cách dựng toy `Y_i=2X_i+2T_i+e_i`:

\[
Y_i^*=10+2T_i+e_i.
\]

Sau điều chỉnh, các giá trị cụ thể:

| Nhánh | `Y^*` của 8 người | Trung bình |
|---|---|---:|
| **A** | 11, 9, 9, 11, 11, 9, 9, 11 | **10** |
| **B** | 13, 11, 11, 13, 13, 11, 11, 13 | **12** |

\[
\widehat\tau_{\mathrm{CUPED,\,fixed}}
=12-10
=\boxed{\mathbf{+2\text{ phiên/người}}}.
\]

Hoặc dùng công thức hiệu chỉnh trực tiếp:

\[
\widehat\tau_{\mathrm{CUPED}}
=\underbrace{(13-9)}_{+4}
-\underbrace{2(5{,}5-4{,}5)}_{-2}
=\boxed{+2}.
\]

**Diễn giải:** Chênh lệch sau treatment +4 bao gồm +2 đơn vị do **chênh lệch mức hoạt động trước treatment** ở mẫu này theo hệ số đã chốt. CUPED loại thành phần baseline được dự đoán đó để cho chênh lệch +2.

Không được lấy việc `+4` đổi thành `+2` để nói **“CUPED làm giảm hiệu quả B đi một nửa”**. CUPED thay **estimator**, không biến tính năng B thành yếu hơn.

### 4.3. Kiểm tra phương sai bằng tay

Trong từng nhánh, các giá trị `X` là 8 số nguyên liên tiếp. Phương sai mẫu của `X`:

\[
s_X^2=\frac{42}{7}=\boxed{6}.
\]

Vector `e` có 4 giá trị `+1` và 4 giá trị `-1`:

\[
\bar e=0,\qquad
s_e^2=\frac{8}{7}
\approx1{,}142857.
\]

Vì `e` không tương quan mẫu với `X` trong **mỗi nhánh**:

\[
s_Y^2
=4s_X^2+s_e^2
=4(6)+\frac87
=\frac{176}{7}
\approx25{,}142857
\]

ở **mỗi nhóm A và B**.

Sau CUPED với `\theta=2`, `Y^*` chỉ còn hằng số theo nhóm và `e`, nên:

\[
s_{Y^*}^2=\frac87\approx1{,}142857
\]

ở **mỗi nhóm**.

Trong phép minh họa dùng sai số chuẩn chênh lệch hai trung bình:

\[
SE_{\mathrm{raw}}
=\sqrt{\frac{s_{Y,A}^2}{8}
+\frac{s_{Y,B}^2}{8}}
=\sqrt{\frac{44}{7}}
\approx\boxed{2{,}507}.
\]

\[
SE_{\mathrm{fixed\ CUPED}}
=\sqrt{\frac{s_{Y^*,A}^2}{8}
+\frac{s_{Y^*,B}^2}{8}}
=\sqrt{\frac27}
\approx\boxed{0{,}535}.
\]

Tỷ số phương sai của hai phép so trung bình theo công thức minh họa là:

\[
\frac{SE_{\mathrm{fixed\ CUPED}}^2}
{SE_{\mathrm{raw}}^2}
=\frac{2/7}{44/7}
=\boxed{\frac1{22}}
\approx4{,}55\%.
\]

Mức giảm phương sai:

\[
1-\frac1{22}
=\frac{21}{22}
\approx\boxed{\mathbf{95{,}45\%}}.
\]

Tỷ số standard error:

\[
\frac{SE_{\mathrm{fixed\ CUPED}}}{SE_{\mathrm{raw}}}
=\sqrt{\frac1{22}}\approx0{,}2132.
\]

**Tại sao giảm lớn bất thường?** Bộ toy được **cố ý thiết kế** với `Y` gần như bằng `2X` cộng nhiễu nhỏ và một phần chênh treatment. Trong thực tế, mức giảm phương sai thường phụ thuộc metric, quần thể và cửa sổ pre/post; **không kỳ vọng 95% là mức phổ biến**.

**Lưu ý thống kê:** Các SE trên chỉ là **phép tính minh họa** cho `\theta` được cố định bên ngoài; 16 người quá ít để đưa ra khẳng định mạnh. Cần phương pháp suy luận hợp với cơ chế phân ngẫu nhiên, cụm và cách ước lượng `\theta` trong phân tích thật.

### 4.4. Biểu đồ khái niệm

```mermaid
flowchart TD
    A["Chênh Y thô: +4 phiên/người"] --> C["Baseline B − A: +1 phiên/người"]
    C --> D["θ cố định: 2"]
    D --> E["Trừ thành phần: 2 × 1 = 2"]
    A --> F["Chênh CUPED: +2 phiên/người"]
    E --> F
    G["Y phụ thuộc mạnh X trước treatment"] --> H["Phương sai residual thấp hơn"]
    H --> I["SE giảm trong ví dụ toy"]
```

## 5. Khi `\theta` phải ước lượng: CUPED và ANCOVA có thể khác nhau

### 5.1. Ước lượng dốc gộp mà không đưa treatment vào hồi quy

Một cách triển khai CUPED phổ biến là:

\[
\hat\theta_{\mathrm{pool}}
=\frac{\widehat{\operatorname{Cov}}(Y,X)}
{\widehat{\operatorname{Var}}(X)}
\]

trên tất cả người dùng A+B. Cách này nhằm tìm hệ số giảm phương sai outcome theo thông tin baseline; **không phải ước lượng causal effect**.

Trong bộ toy, có công thức dựng:

\[
Y=2X+2T+e.
\]

Khi tính trên cả 16 người:

\[
\bar X=5,\qquad \bar T=0{,}5,
\]

\[
\operatorname{Var}_{\mathrm{pool}}(X)
=\frac{1}{16}\sum(X_i-5)^2
=5{,}5,
\]

\[
\operatorname{Cov}_{\mathrm{pool}}(X,T)
=0{,}25,\qquad
\operatorname{Cov}_{\mathrm{pool}}(X,e)=0.
\]

Do đó:

\[
\begin{aligned}
\hat\theta_{\mathrm{pool}}
&=2+2\frac{\operatorname{Cov}(X,T)}
{\operatorname{Var}(X)}\\
&=2+2\frac{0{,}25}{5{,}5}\\
&=\frac{23}{11}
\approx\boxed{2{,}090909}.
\end{aligned}
\]

Chênh lệch CUPED theo hệ số gộp:

\[
\widehat\tau_{\mathrm{pool\ CUPED}}
=4-\frac{23}{11}(1)
=\boxed{\frac{21}{11}}
\approx\boxed{+1{,}9091}.
\]

**Kết quả khác `+2`** vì trong mẫu toy, treatment `T` tình cờ tương quan với `X`, và phép hồi quy **gộp không kiểm soát `T`** làm dốc `\hat\theta` bị ảnh hưởng bởi chênh treatment trong dữ liệu.

Trong các mẫu A/B lớn ngẫu nhiên, ảnh hưởng này có thể nhỏ; nhưng về mặt **finite-sample** phải phân biệt các cách tính. Không ghi một công thức `\theta` rồi mặc định mọi thư viện/thiết kế luôn trả cùng ước lượng.

### 5.2. ANCOVA: hồi quy outcome có treatment và covariate nền

Một phương pháp liên quan là **ANCOVA (analysis of covariance)**:

\[
Y_i=\alpha+\tau_{\mathrm{ancova}}T_i+\gamma X_i+\varepsilon_i.
\]

Trong một hồi quy OLS có intercept, khi dùng **hệ số dốc `\hat\gamma` chung ở cả hai nhánh**:

\[
\widehat\tau_{\mathrm{ancova}}
=\bar Y_B-\bar Y_A
-\hat\gamma(\bar X_B-\bar X_A).
\]

Đây là đẳng thức từ các phương trình chuẩn OLS trong mô hình một covariate và treatment nhị phân.

Với bộ toy, vì `e` có trung bình 0 và không tương quan mẫu với `X` trong từng nhóm:

\[
\widehat\gamma=2,\qquad
\widehat\tau_{\mathrm{ancova}}=\boxed{+2}.
\]

**Vì vậy có ba con số hợp lệ về mặt tính toán nhưng đến từ ba estimator khác nhau:**

| Estimator | Công thức trên bộ toy | Chênh B−A |
|---|---|---:|
| **Chưa điều chỉnh** | `\bar Y_B-\bar Y_A` | **+4,0000** |
| **CUPED `\theta=2` đã chốt** | `4-2\times1` | **+2,0000** |
| **CUPED dốc `Y\sim X` gộp** | `4-(23/11)\times1` | **≈+1,9091** |
| **ANCOVA `Y\sim T+X`** | `4-2\times1` | **+2,0000** |

### 5.3. Nên chọn cách nào?

Đối với A/B test, cách lựa chọn cần được **quy định trước** trong kế hoạch phân tích:

- Nếu có nguồn **lịch sử độc lập** và đủ phù hợp để chốt `\theta`, công thức CUPED với hệ số cố định minh bạch và dễ kiểm tra.
- Nếu `\theta` được ước lượng trên chính dữ liệu thử nghiệm, dùng **ANCOVA có biến treatment** và suy luận phù hợp thường là phương pháp thực tế để tránh coi `\hat\theta` như hằng số bên ngoài.
- Nếu dùng dốc gộp `Y\sim X` của CUPED truyền thống, phải tính uncertainty phù hợp với cách fit và diễn giải điểm ước lượng đúng theo implementation.
- Nếu hiệu ứng `T` hoặc dốc `X\to Y` khác nhau giữa hai nhóm, có thể cần mô hình có **interaction `T\times X`** và chuẩn hóa theo population mục tiêu.

**Không nói ANCOVA và CUPED luôn khác hoặc luôn giống.** Khi cả hai dùng **cùng `\theta`**, chúng cho cùng hiệu chênh lệch. Khi một phương pháp fit `\theta` có điều kiện theo treatment và phương pháp kia fit gộp không điều kiện, chúng có thể khác trong mẫu hữu hạn.

### 5.4. Standard error của mô hình hồi quy

Nếu `\hat\theta` được ước lượng từ chính outcome `Y`:

- Không được lấy `Y^*` được tạo từ `\hat\theta` rồi **mặc định dùng công thức SE hai mẫu như thể hệ số là cố định** mà không xem xét tính hợp lệ.
- Có thể dùng regression `Y\sim T+X` và lấy **robust HC2/HC3 standard error** hoặc randomization-based inference theo thiết kế.
- Với randomization theo **cửa hàng, hộ gia đình hoặc thị trường**, uncertainty phải tính **theo cụm gán**, không coi từng người dùng độc lập.
- Với các chỉ số đuôi dài, số đếm nhiều 0 hoặc sample nhỏ, kiểm tra độ nhạy, mô hình và phương pháp suy luận thích hợp.
- Nếu dùng ước lượng nuisance phức tạp, sample-splitting/cross-fitting có thể hữu ích nhưng phải bảo đảm công thức inference đúng đối với estimand; **cross-fitting không tự chữa randomization hoặc tracking sai**.

**Sai số chuẩn robust xử lý một số dạng heteroskedasticity, không loại bỏ selection bias, post-treatment bias hoặc lỗi dữ liệu.**

## 6. Trường hợp tổng quát: giảm phương sai của hiệu trung bình

### 6.1. Một `\theta` chung cho cả hai nhóm

Với cỡ mẫu `n_A,n_B` và **giả định các quan sát giữa hai nhóm độc lập**, dùng `\theta` cố định:

\[
\operatorname{Var}(\bar Y_B^*-\bar Y_A^*)
=\frac{\operatorname{Var}(Y_B-\theta X_B)}{n_B}
+\frac{\operatorname{Var}(Y_A-\theta X_A)}{n_A}.
\]

Nếu các moment ở hai nhóm khác nhau, hệ số tối ưu cho **phương sai của hiệu** là:

\[
\boxed{
\theta_{\mathrm{diff}}
=\frac{
\operatorname{Cov}_B(Y,X)/n_B
+\operatorname{Cov}_A(Y,X)/n_A
}{
\operatorname{Var}_B(X)/n_B
+\operatorname{Var}_A(X)/n_A
}
}
\]

khi mẫu số dương và mục tiêu/phương sai được định nghĩa như trên. Đây là công thức tối ưu cho **một hệ số chung** nhằm giảm variance của chênh lệch theo mô hình lấy mẫu độc lập, **không yêu cầu hai nhánh có cùng phân phối post-treatment**.

Nếu phương sai/covariance bằng nhau giữa nhóm và cỡ mẫu tương đương, công thức đơn giản thành `\operatorname{Cov}(Y,X)/\operatorname{Var}(X)`. Nếu các moment rất khác nhau, một dốc gộp không nhất thiết tối ưu cho hiệu trung bình.

### 6.2. Baseline được đo trước nhưng vẫn là biến ngẫu nhiên

`X_i` cố định **đối với treatment của người `i` tại thời điểm phân**, nhưng phân phối `X` giữa A và B là kết quả ngẫu nhiên của việc **ai được gán nhánh nào**. Chính `\bar X_B-\bar X_A` trong mẫu có thể khác 0.

**CUPED loại biến thiên do `X` tương quan với `Y`**, không yêu cầu bỏ những người có `X=0` hoặc chỉ giữ người có lịch sử hoạt động.

### 6.3. Tương quan không đủ để quyết định toàn bộ mô hình

Khả năng giảm variance phụ thuộc:

- Độ ổn định của `X` qua các tuần và mức tương quan với `Y`.
- Số người mới có `X=0` và mức độ thiếu dữ liệu pre-period.
- Tác động treatment có làm thay đổi quan hệ `Y\sim X` không.
- Cơ chế lấy mẫu theo người/cụm, mục tiêu ATE/ITT và đặc trưng outcome.
- Việc ước lượng `\theta` có overfit hoặc sai đặc tả không.

**Không xây một chính sách rollout chỉ vì báo cáo “variance reduction 35%” mà chưa kiểm tra SRM, sample size, guardrails và tác động kinh doanh.**

## 7. Dữ liệu đo trước treatment: điều kiện bắt buộc

### 7.1. Data contract cho `X`

Giả sử `t_0` là `assigned_at` ở thời điểm user được phân nhóm:

\[
X_i
=\#\{\text{sessions của user }i
\text{ trong }[t_{0,i}-7d,t_{0,i})\}.
\]

\[
Y_i
=\#\{\text{sessions trong }[t_{0,i},t_{0,i}+7d)\}.
\]

Các đặc điểm:

- Hai cửa sổ **không chồng nhau**.
- Event ở đúng mốc `t_0` thuộc post-period khi chọn quy ước nửa mở.
- Tất cả sự kiện được quy về cùng timezone và timestamp ngữ nghĩa trước khi lọc.
- Dùng `event_time` cho cửa sổ hành vi, `ingested_at` để quyết định completeness/late arrivals.
- `X` được đo **trước treatment**, không chọn từ những feature đã bị thay đổi sau khi người dùng thấy B.
- Tính `X` cho **mọi người được gán**, kể cả không hoạt động trước `t_0`, với cách phân biệt **0 thật** và **thiếu log**.
- Tính `Y` chỉ khi người dùng **đủ bảy ngày quan sát** hoặc dùng phương pháp xử lý censoring phù hợp.

### 7.2. Vì sao biến “mở thông báo sau can thiệp” không được dùng?

Một DAG đơn giản:

```mermaid
flowchart LR
    T["Treatment B"] --> M["M: click/open sau t0"]
    M --> Y["Y: sessions/booking sau t0"]
    T --> Y
    X["X: sessions trước t0"] --> Y
    X --> M
```

`M` là biến có thể **nằm trên đường tác động `T\to M\to Y`**. Nếu đưa `M` vào CUPED, ta có thể trừ đi biến động **do chính treatment tạo ra**, dẫn đến ước lượng total effect không phù hợp.

**Quy tắc:** Chỉ gọi một biến là *pre-experiment covariate* khi có thể chứng minh bằng **dữ liệu thời gian và logic nghiệp vụ** rằng treatment không thể làm thay đổi giá trị của biến.

### 7.3. Pre-experiment không có nghĩa là một người luôn có dữ liệu

Người mới đăng ký chưa tồn tại bảy ngày trước `t_0`. Nếu không có phiên:

- `X=0` có thể là giá trị đúng cho “số phiên của người trong 7 ngày trước”.
- Hoặc người dùng chưa có đủ **cửa sổ quan sát**; `0` có thể che một cấu trúc cohort khác.

Các lựa chọn cần được chốt:

1. Dùng `X=0` kèm `pre_history_available`/`account_age` đo trước, nếu `0` có ý nghĩa thống nhất.
2. Thêm biến nền **người dùng mới/cũ** trong mô hình điều chỉnh.
3. Ước lượng khác nhau theo phân khúc, hoặc định nghĩa estimand chỉ trên cohort có lịch sử nếu có lý do.
4. Xử lý missing pre-period một cách **đối xứng theo nhánh** và phù hợp cơ chế missing.

**Không được tự loại mọi người mới chỉ để nâng tương quan `X,Y`**, vì như vậy thay population mục tiêu và có thể không còn là ITT của toàn bộ người đủ điều kiện.

### 7.4. Cẩn thận với triggered-only analysis

Nếu metric chỉ tính trên người **đã tới màn hình B** sau phân nhóm, việc chỉ giữ họ có thể tạo **post-treatment selection**. B có thể làm thay đổi khả năng truy cập màn hình, do đó:

\[
P(\text{triggered}\mid T=B)
\ne P(\text{triggered}\mid T=A).
\]

CUPED có thể giúp **giảm variance** trên một tập quan sát hợp lệ, nhưng **không khôi phục được counterfactual** của những người bị chọn lọc sau treatment.

Muốn phân tích triggered, cần một thiết kế rõ ràng về **trigger condition**, thời điểm randomization, estimand và cơ sở để coi subset tương đương hai nhóm. Với ITT, nên giữ toàn bộ người được gán trong denominator nếu outcome định nghĩa trên họ.

## 8. CUPED với nhiều covariate trước treatment

### 8.1. Dạng vector

Nếu có nhiều biến nền `X_i=(X_{i1},\dots,X_{ip})^\top` như số phiên trước test, số trang listing đã xem, lịch sử booking và tuổi tài khoản trước `t_0`:

\[
Y_i^*
=Y_i-\boldsymbol\theta^\top
(\boldsymbol X_i-\boldsymbol\mu_X).
\]

Để tối thiểu hóa phương sai của `Y_i^*` trong một population với ma trận hiệp phương sai khả nghịch:

\[
\boxed{
\boldsymbol\theta_{\mathrm{opt}}
=\operatorname{Var}(\boldsymbol X)^{-1}
\operatorname{Cov}(\boldsymbol X,Y)
}
\]

trong đó:

- `\operatorname{Var}(\boldsymbol X)` là ma trận hiệp phương sai `p\times p`.
- `\operatorname{Cov}(\boldsymbol X,Y)` là vector `p\times1`.
- Cần các giả định/moment thích hợp; nếu ma trận không khả nghịch, phải xử lý biến phụ thuộc tuyến tính, regularization hoặc dùng thuật toán hồi quy thích hợp.

Với hệ số tối ưu cố định:

\[
\operatorname{Var}(Y^*)
=\operatorname{Var}(Y)
-\operatorname{Cov}(Y,\boldsymbol X)
\operatorname{Var}(\boldsymbol X)^{-1}
\operatorname{Cov}(\boldsymbol X,Y).
\]

Trong hồi quy tuyến tính có intercept, mức giảm phương sai của outcome tương ứng với **`R^2` của phép dự báo tuyến tính `Y` từ `X`** trên population ấy, nếu các điều kiện của phép chiếu được thỏa.

**Đừng biến “thêm nhiều biến nền” thành mục tiêu tự thân.** Biến thừa, sai thời điểm, thiếu dữ liệu hoặc quá linh hoạt có thể tăng nhiễu ước lượng, tạo overfitting hoặc mất khả năng giải thích.

### 8.2. Chọn biến theo hai điều kiện

Một biến lý tưởng cho CUPED cần:

1. **Được xác định trước treatment** và không thể bị treatment làm thay đổi.
2. **Dự báo được biến thiên của outcome `Y`** trong population đang phân tích.

Các biến có tương quan với treatment do randomization **trong mẫu** không phải bằng chứng chúng là confounder; nhưng cần bảo đảm chúng không do điều kiện hậu treatment được chọn lọc.

Ví dụ:

| Biến | Trước treatment? | Có thể dùng CUPED? | Lưu ý |
|---|---|---|---|
| Sessions 7 ngày trước `t_0` | Có | **Có**, nếu đo đầy đủ | Cần chốt cửa sổ và 0 vs missing. |
| Booking hợp lệ trước `t_0` | Có | **Có thể** | Sự kiện hiếm, nhiều 0; kiểm tra tương quan thật. |
| Device được ghi tại thời điểm assignment | Có | **Có thể** | Có thể dùng dummy/strata phù hợp. |
| Số lần click tính năng B sau `t_0` | Không | **Không** cho total ITT | Biến có thể là mediator. |
| Thời lượng dùng màn hình mới sau `t_0` | Không | **Không** cho total ITT | Có thể bị B làm thay đổi. |
| Số phiên trong 7 ngày sau `t_0` | Không | **Không** làm `X` | Đây chính là outcome hoặc hậu quả treatment. |
| Trạng thái “đã mở email nhắc” sau `t_0` | Không | **Không** như covariate nền | Nguy cơ post-treatment selection/collider. |

### 8.3. Hồi quy đa biến và tính toán dự báo

Một triển khai có thể fit:

\[
Y_i=\alpha+\tau T_i+
\boldsymbol\gamma^\top\boldsymbol X_i+\varepsilon_i.
\]

Hệ số `\hat\tau` là **chênh lệch sau điều chỉnh**, với thiết kế randomized, cách fit và inference phù hợp. Khi `\boldsymbol X` được đo trước và dùng đúng, ANCOVA có thể tăng độ chính xác so với không điều chỉnh.

Nếu dùng regularization/machine learning để dự báo outcome, cần xác định:

- Cách fit/cross-fit biến nuisance.
- Quy tắc chọn hyperparameter mà không chọn theo hiệu ứng mong muốn.
- Phương pháp tính treatment effect và standard error tương thích.
- Mức độ ổn định của kết quả theo nhóm và theo thời gian.

**Một model dự báo `Y` rất chính xác có thể vẫn sai bài toán nhân quả nếu được train với biến sau treatment.**

## 9. Từ giảm phương sai tới power, MDE và cỡ mẫu

### 9.1. Ví dụ giả định thực tế hơn

Giả sử trên một cohort lớn, `X` trước experiment có tương quan với `Y` sau experiment:

\[
\rho=0{,}6.
\]

Nếu dùng một covariate và hệ số CUPED tối ưu trong trường hợp các điều kiện công thức `1-\rho^2` phù hợp:

\[
\frac{\operatorname{Var}(Y^*)}{\operatorname{Var}(Y)}
=1-0{,}6^2
=\boxed{0{,}64}.
\]

Nghĩa là **giảm khoảng 36% phương sai** của outcome hoặc estimator trong tình huống đối xứng thích hợp; và:

\[
\frac{SE_{\mathrm{CUPED}}}{SE_{\mathrm{raw}}}
\approx\sqrt{0{,}64}
=\boxed{0{,}8}.
\]

**Standard error giảm khoảng 20%**, không phải 36%. Độ rộng CI và MDE ở fixed `n` thường tỷ lệ theo SE dưới xấp xỉ thiết kế quen thuộc.

### 9.2. Cỡ mẫu để giữ cùng MDE

Với điều kiện các yếu tố khác không đổi và công thức power xấp xỉ `n\propto\sigma^2/\delta^2` áp dụng, để đạt cùng độ chính xác:

\[
\frac{n_{\mathrm{CUPED}}}{n_{\mathrm{raw}}}
\approx0{,}64.
\]

Ví dụ một thiết kế cần **10.000 người mỗi nhánh** nếu phân tích thô, khi điều kiện lý tưởng trên thỏa có thể chỉ cần **khoảng 6.400 người mỗi nhánh** để đạt MDE tương đương.

Đây là **quy đổi minh họa**, không phải cam kết tiết kiệm mẫu:

- `\rho` có thể thay đổi theo cohort hoặc tuần đo.
- CUPED có thể có overhead do fit hệ số/missing history.
- Outcome phân phối lệch hoặc ratio metrics có phương sai không đơn giản.
- Cấu trúc cụm, nhiều lần nhìn kết quả, nhiều metric hoặc guardrails làm thay đổi power.
- Các thử nghiệm có hiệu ứng theo phân khúc có thể cần mẫu lớn hơn để đo hiệu ứng dị biệt.

### 9.3. Không dùng `R^2` in-sample như mức tiết kiệm chắc chắn

Nếu fit một model rất nhiều biến và đo `R^2` ngay trên cùng dữ liệu huấn luyện, có thể **lạc quan quá mức** về variance reduction kỳ triển khai tương lai.

Nên:

1. Kiểm tra độ tương quan dự báo trên **giai đoạn hoặc cohort độc lập trước treatment** khi có thể.
2. So các estimate và uncertainty từ **raw vs CUPED** trên cùng quần thể.
3. Ghi rõ **sample variance reduction thực đo** và cách tính.
4. Tránh tối ưu cấu hình CUPED bằng cách chọn mô hình cho p-value treatment đẹp nhất.

**Mục tiêu của CUPED là tăng precision đúng, không phải chỉ làm p-value nhỏ.** Nếu precision tăng nhưng treatment effect vẫn gần 0 và CI còn bao trùm cả lợi/hại đáng kể, quyết định cần dựa vào ngưỡng kinh tế và guardrails.

## 10. CUPED cho conversion, ratio metrics và outcome khó

### 10.1. Outcome nhị phân

Nếu KPI là `Y_i=\mathbf{1}\{\text{có booking trong 7 ngày}\}`, `Y_i` chỉ nhận 0/1 nhưng:

\[
Y_i^*=Y_i-\theta(X_i-\mu_X)
\]

có thể **nhỏ hơn 0 hoặc lớn hơn 1**. Điều này **không làm CUPED vô hiệu** nếu dùng `Y_i^*` như một **biến điều chỉnh trong estimator trung bình**, không diễn giải `Y_i^*` của một người là xác suất booking cá nhân.

Ví dụ, với `Y` nhị phân và `X` là số phiên trước treatment, có thể dùng một **linear probability ANCOVA** để ước lượng **chênh lệch xác suất theo điểm phần trăm** và robust inference thích hợp. Cần kiểm tra đặc tả, positivity, sample và cách phân nhóm; không nhất thiết mọi KPI nhị phân đều giảm phương sai tốt.

### 10.2. Ratio metrics không phải lúc nào cũng là mean of user ratios

Giả sử KPI là:

\[
R=\frac{\text{tổng booking}}
{\text{tổng sessions}}.
\]

Đây là **ratio of totals**:

\[
R=\frac{\sum_i B_i}{\sum_i S_i},
\]

khác với:

\[
\frac1n\sum_i \frac{B_i}{S_i}.
\]

Biểu thức thứ hai có thể **không xác định** khi `S_i=0` và đặt trọng số người dùng khác ratio gốc.

Đối với ratio metrics, cần một phương pháp **linearization/delta method**, regression/cluster-aware hoặc phương pháp chuyên dụng phù hợp để dùng CUPED mà vẫn giữ **estimand**. Không đơn giản lấy “sessions trước” trừ khỏi **một ratio đã gộp** rồi coi như kết quả.

### 10.3. Một linearization đơn giản để hiểu ý tưởng

Với `B_i` là tử số và `S_i` là mẫu số ở người `i`, giả sử `E[S_i]>0` và mọi điều kiện moment thích hợp:

\[
R=\frac{E[B]}{E[S]}.
\]

Ảnh hưởng bậc một của từng đơn vị lên estimator ratio gắn với:

\[
L_i=B_i-RS_i.
\]

Ở một số triển khai, có thể **tuyến tính hóa metric** rồi áp dụng điều chỉnh pre-experiment với covariate tương ứng, sau đó chuyển lại về đơn vị ratio đúng cách. Nhưng việc chọn `R` tham chiếu, scale theo mẫu số và uncertainty phải **được định nghĩa theo estimator**.

**Không coi công thức `L_i` là một công thức thay thế hoàn chỉnh cho mọi ratio KPI**; nó chỉ diễn giải ý tưởng của delta method và cần các bước chuẩn hóa, estimation, inference thích hợp.

### 10.4. Metric đuôi dài, có nhiều số 0 hoặc có outlier

Nếu outcome là **doanh thu/GMV mỗi người**:

- Một số người chiếm tỷ lệ lớn tổng doanh thu; sample variance có thể rất lớn.
- Winsorization/capping có thể giúp ổn định nhưng có thể **đổi estimand** nếu không được quy định trước.
- CUPED dựa trên covariate lịch sử có thể không đủ nếu các sự kiện mua lớn hiếm/không dự báo được.
- Cần xét robust/cluster-aware SE, phân phối tail và phương pháp inference phù hợp.

**Không hứa rằng CUPED luôn làm “metric nào cũng giảm phương sai”**; hiệu quả phụ thuộc dự báo được nhiễu nền của metric đó.

### 10.5. Multiple metrics và guardrails

Một CUPED cho **sessions/user** không bảo đảm hiệu quả cho **booking CVR, hủy đơn, khiếu nại hoặc thời gian phản hồi**. Mỗi metric có:

- Grain và window riêng.
- Hệ số `\theta` thích hợp riêng.
- Biến nền dự báo riêng.
- Kế hoạch uncertainty và multiple-testing riêng.

**Không chọn một KPI CUPED có p-value thấp để bỏ qua guardrail bất lợi**. Việc giảm phương sai có thể giúp thấy cả **tác động không mong muốn** rõ hơn.

## 11. Chẩn đoán trước khi tính CUPED

### 11.1. A/A và phân nhóm

Trước khi báo variance reduction, kiểm tra:

1. **Randomization:** phân bổ và sticky assignment đúng cấp `user_id`; không có sample ratio mismatch chưa giải thích.
2. **Định nghĩa exposure:** nhãn gán, nhãn thực nhận và cách phân tích ITT rõ ràng.
3. **Outcome tracking:** event completeness, log duplicates, ingestion lag và booking/source-of-truth nếu cần.
4. **Pre-period:** `X` đo trước `t_0`, không chứa sự kiện sau treatment.
5. **Missing history:** số người mới, số người không có log và chính sách gán 0/missing.
6. **Không conditioning trên post-treatment event** khi xác định cohort phân tích.
7. **Cửa sổ outcome đủ trưởng thành** và cùng ngữ nghĩa A/B.

Một **A/A test** với cùng trải nghiệm có thể kiểm tra pipeline CUPED: chênh lệch pre-treatment trung bình có kỳ vọng 0, point estimates sau điều chỉnh có hành vi phù hợp, tỷ lệ false alarms được hiệu chuẩn qua nhiều lần test. **Một lần A/A p-value lớn không chứng minh hệ thống chính xác**, và một p-value nhỏ có thể là false alarm ngẫu nhiên hoặc bug.

### 11.2. Các dấu hiệu CUPED implementation sai

| Dấu hiệu | Nguyên nhân cần xem |
|---|---|
| CUPED làm mean mỗi nhóm thay đổi nhưng chênh không đổi | Có thể baseline vốn cân hoặc centering/`\theta` đúng; không phải lỗi tự thân. |
| Chênh CUPED khác rất nhiều raw | Có thể do baseline imbalance lớn, `\theta` lớn, cohort chọn lọc hoặc đo sai. |
| `\hat\theta` thay đổi mạnh khi đổi thời gian lấy dữ liệu | Pre/post drift, cohort maturity, outlier hoặc fit không ổn định. |
| `\theta` B và A khác nhau nhiều | Hiệu ứng/quan hệ X–Y dị biệt; cân nhắc mô hình interaction và estimand. |
| SE giảm “quá tốt” gần bằng 0 | Kiểm tra **data leakage**: `X` có dùng event hậu treatment hay outcome copy không? |
| Có người dùng `X` sau treatment nhưng không ai phát hiện | Sai ranh giới thời gian/timestamp/identity join. |
| Số người trước/sau CUPED khác nhau | Rơi người do missing, inner join, chọn lọc post-treatment. |
| Tất cả covariates rỗng/`Var(X)=0` | Không thể tính `\hat\theta=\operatorname{Cov}/\operatorname{Var}`; cần fallback. |
| Hệ số làm một số `Y^*` âm | Có thể hoàn toàn hợp lệ cho estimator; **không** diễn giải như số phiên thật. |
| SE hai mẫu được dùng sau fit `\hat\theta` mà không kiểm tra | Có nguy cơ inference không khớp estimator đã fit. |

### 11.3. Công bố mức giảm variance thế nào?

Nên ghi:

- Variance reduction tính trên **outcome `Y`**, trên **chênh lệch A/B**, hay **regression SE/SE²**?
- Các phương sai **ddof=1** hay population moment?
- Cùng population và cùng cỡ mẫu trước/sau không?
- `\theta` cố định từ lịch sử, gộp không điều kiện, hay fit ANCOVA?
- Có bootstrap/cluster design và cách tính uncertainty nào?
- Dải bất định cho **variance reduction** có được đo trên cohort độc lập không?

Ví dụ trên bộ toy:

> “Trong dữ liệu dựng có `\theta=2` cố định, phương sai mẫu trong mỗi nhánh giảm từ `176/7≈25,143` xuống `8/7≈1,143`; tỷ số SE² của hai trung bình hai nhóm giảm xuống `1/22`, tương đương giảm **95,45%**. Đây là một ví dụ cố ý cho tương quan pre/post rất cao, **không phải mức cải thiện dự kiến cho hệ thống thật**.”

## 12. SQL minh họa tạo covariate trước treatment

SQL sau chỉ minh họa **PostgreSQL** với bảng giả định; không chạy trên dữ liệu công ty. Tên trường phải thay bằng schema thực, và `:snapshot_at` là tham số bên ngoài SQL.

### 12.1. Xác minh user không đổi nhóm trước khi dedup

```sql
SELECT
    experiment_id,
    user_id,
    COUNT(DISTINCT variant) AS n_variants,
    COUNT(*) AS assignment_events
FROM experiment_assignments
WHERE experiment_id = 'aa_or_ab_demo_001'
GROUP BY experiment_id, user_id
HAVING COUNT(DISTINCT variant) > 1;
```

Nếu kết quả không rỗng mà thiết kế yêu cầu sticky assignment, cần điều tra **trước** khi tạo CUPED dataset. Không giải quyết bằng cách tùy chọn `MIN(variant)` rồi bỏ qua lỗi.

### 12.2. Tính `X` và `Y` trên cùng một `user_id`

```sql
WITH assigned AS (
    SELECT
        experiment_id,
        user_id,
        MIN(assigned_at) AS t0,
        MIN(variant) AS variant
    FROM experiment_assignments
    WHERE experiment_id = 'aa_or_ab_demo_001'
      AND eligible_flag = TRUE
      AND user_id IS NOT NULL
    GROUP BY experiment_id, user_id
    HAVING COUNT(DISTINCT variant) = 1
),
-- Yêu cầu đủ 7 ngày sau t0 và 1 ngày ingest
-- chỉ là chính sách snapshot giả định của ví dụ này.
matured AS (
    SELECT *
    FROM assigned
    WHERE t0 + INTERVAL '8 days' <= :snapshot_at
),
session_counts AS (
    SELECT
        a.experiment_id,
        a.user_id,
        COUNT(DISTINCT s.session_id) FILTER (
            WHERE s.started_at >= a.t0 - INTERVAL '7 days'
              AND s.started_at < a.t0
        ) AS x_pre,
        COUNT(DISTINCT s.session_id) FILTER (
            WHERE s.started_at >= a.t0
              AND s.started_at < a.t0 + INTERVAL '7 days'
        ) AS y_post
    FROM matured AS a
    LEFT JOIN sessions AS s
      ON s.user_id = a.user_id
     AND s.started_at >= a.t0 - INTERVAL '7 days'
     AND s.started_at < a.t0 + INTERVAL '7 days'
     AND s.ingested_at <= :snapshot_at
    GROUP BY a.experiment_id, a.user_id
)
SELECT
    a.experiment_id,
    a.user_id,
    a.variant,
    a.t0,
    COALESCE(c.x_pre,0) AS x_pre_sessions_7d,
    COALESCE(c.y_post,0) AS y_post_sessions_7d
FROM matured a
LEFT JOIN session_counts c
  ON c.experiment_id = a.experiment_id
 AND c.user_id = a.user_id;
```

**Điểm cần kiểm tra trên dữ liệu thật:**

1. `COALESCE(...,0)` chỉ có nghĩa “không có phiên ghi nhận” khi log đầy đủ; nếu thiếu nguồn dữ liệu, 0 không còn là giá trị đã xác minh.
2. Một `session_id` có thể xuất hiện nhiều event; `COUNT(DISTINCT)` giúp tránh đếm trùng nhưng cần đảm bảo ID có ý nghĩa và ổn định.
3. Nếu client dùng clock sai hoặc event đến muộn, cần đối soát `started_at` và `ingested_at` theo data contract.
4. Cửa sổ được xác định theo `assigned_at=t_0`, không phải theo “ngày lịch cố định” khác nhau tùy nhóm.
5. Cần kiểm tra người có **nhiều assignment** hoặc experiment version; query chỉ chấp nhận người có một variant trong experiment.
6. **Inner join** vào sessions sẽ làm rơi người không có phiên; do đó dùng `LEFT JOIN` để giữ ITT cohort.
7. Nếu random theo cụm, bảng user-level có thể vẫn dùng để tính outcome nhưng **standard error phải phản ánh cụm**.
8. Kết quả SQL này chưa chứng minh việc ghi `sessions` là đầy đủ; cần đối soát tracking và dữ liệu thiếu.

### 12.3. Tại sao không dùng phiên trước toàn bộ cho tất cả người?

Nếu chạy A/B nhiều ngày, mỗi người có `t_0` khác nhau. Lấy một tuần lịch **cố định** cho mọi người có thể khiến “pre-period” của một số người thực chất là **sau khi họ đã nhận B**.

Quy tắc đúng trong ví dụ là:

\[
\forall i:\quad
X_i=\operatorname{countSessions}
([t_{0,i}-7d,t_{0,i})).
\]

**Cửa sổ pre phải bám mốc assignment của từng người**, hoặc dùng một cửa sổ có thể chứng minh được là **trước treatment cho tất cả người được đưa vào phân tích**.

## 13. Thực hành Python: CUPED bằng số học và ANCOVA

Đoạn mã dưới đây tự chứa với `numpy`, `pandas` và `statsmodels`. Các phép assert xác nhận kết quả của bộ toy 16 người. Đây là **mã học tập**, không phải quy trình triển khai production đã được chạy hoặc QA.

### 13.1. Tạo đúng 16 người

```python
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

x_a = np.arange(1, 9, dtype=float)
x_b = np.arange(2, 10, dtype=float)
noise = np.array([1, -1, -1, 1, 1, -1, -1, 1], dtype=float)

y_a = 2*x_a + noise
y_b = 2*x_b + 2 + noise

df = pd.DataFrame({
    "user_id": (
        [f"A{i:02d}" for i in range(1, 9)]
        + [f"B{i:02d}" for i in range(1, 9)]
    ),
    "treat": [0]*8 + [1]*8,
    "x_pre": np.r_[x_a, x_b],
    "y_post": np.r_[y_a, y_b],
})

assert len(df) == 16
assert df["user_id"].is_unique
assert df["treat"].isin([0, 1]).all()
assert (df["x_pre"] >= 0).all()
assert (df["y_post"] >= 0).all()
assert np.allclose(y_a, [3,3,5,9,11,11,13,17])
assert np.allclose(y_b, [7,7,9,13,15,15,17,21])

group_means = df.groupby("treat")[
    ["x_pre", "y_post"]
].mean()
print(group_means)

assert np.allclose(
    group_means["x_pre"].to_numpy(), [4.5, 5.5]
)
assert np.allclose(
    group_means["y_post"].to_numpy(), [9.0, 13.0]
)
```

### 13.2. Chênh lệch thô và CUPED với `\theta` cố định

```python
raw_diff = (
    group_means.loc[1, "y_post"]
    - group_means.loc[0, "y_post"]
)
baseline_diff = (
    group_means.loc[1, "x_pre"]
    - group_means.loc[0, "x_pre"]
)

# Giá trị theta = 2 đã chốt từ thông tin ngoài trial,
# trong ví dụ là một hằng số do bài học giả định.
theta_fixed = 2.0
mu_x = float(df["x_pre"].mean())  # Bằng 5; center chung.

df["y_cuped_fixed"] = (
    df["y_post"] - theta_fixed*(df["x_pre"] - mu_x)
)

adj_means = df.groupby("treat")["y_cuped_fixed"].mean()
cuped_fixed_diff = adj_means.loc[1] - adj_means.loc[0]

assert np.isclose(raw_diff, 4.0)
assert np.isclose(baseline_diff, 1.0)
assert np.isclose(mu_x, 5.0)
assert np.allclose(adj_means.to_numpy(), [10.0, 12.0])
assert np.isclose(cuped_fixed_diff, 2.0)
assert np.isclose(
    cuped_fixed_diff,
    raw_diff - theta_fixed*baseline_diff
)

print({
    "raw_diff_sessions_per_user": raw_diff,
    "baseline_diff": baseline_diff,
    "fixed_theta": theta_fixed,
    "cuped_diff": cuped_fixed_diff,
})
```

Không đọc `y_cuped_fixed` như số phiên thực tế mà từng người đã sử dụng. Nó là **đại lượng điều chỉnh phục vụ phép ước lượng**, có thể không nguyên hoặc âm trong các dữ liệu khác.

### 13.3. Kiểm tra sample variance và SE minh họa

```python
def two_mean_se(data, outcome):
    a = data.loc[data["treat"].eq(0), outcome].to_numpy()
    b = data.loc[data["treat"].eq(1), outcome].to_numpy()
    return np.sqrt(
        a.var(ddof=1)/len(a) + b.var(ddof=1)/len(b)
    )

raw_var = (
    df.groupby("treat")["y_post"]
      .var(ddof=1)
)
cuped_var = (
    df.groupby("treat")["y_cuped_fixed"]
      .var(ddof=1)
)

raw_se = two_mean_se(df, "y_post")
cuped_se = two_mean_se(df, "y_cuped_fixed")
variance_ratio = (cuped_se/raw_se)**2
variance_reduction = 1-variance_ratio

assert np.allclose(raw_var.to_numpy(), [176/7, 176/7])
assert np.allclose(cuped_var.to_numpy(), [8/7, 8/7])
assert np.isclose(raw_se, np.sqrt(44/7))
assert np.isclose(cuped_se, np.sqrt(2/7))
assert np.isclose(variance_ratio, 1/22)
assert np.isclose(variance_reduction, 21/22)

print({
    "SE_raw_illustrative": raw_se,
    "SE_fixed_CUPED_illustrative": cuped_se,
    "variance_reduction_pct": 100*variance_reduction,
})
```

**Giới hạn:** Ở đây `\theta` giả định được chốt từ nguồn độc lập. Nếu `\theta` được fit từ trial, phải xem inference phù hợp thay vì mặc định hàm `two_mean_se` là standard error cuối cùng đúng trong mọi thiết kế.

### 13.4. Fit hệ số gộp `Y\sim X` từ trial

```python
x = df["x_pre"].to_numpy()
y = df["y_post"].to_numpy()

x_centered = x-x.mean()
y_centered = y-y.mean()

theta_pooled = (
    np.sum(x_centered*y_centered)
    / np.sum(x_centered**2)
)

df["y_cuped_pooled"] = (
    df["y_post"]
    - theta_pooled*(df["x_pre"]-mu_x)
)

pooled_means = df.groupby("treat")[
    "y_cuped_pooled"
].mean()
pooled_diff = pooled_means.loc[1] - pooled_means.loc[0]

assert np.isclose(theta_pooled, 23/11)
assert np.isclose(pooled_diff, 21/11)
assert np.isclose(
    pooled_diff,
    raw_diff-theta_pooled*baseline_diff
)

print({
    "theta_pooled_no_treat": theta_pooled,
    "cuped_pooled_diff": pooled_diff,
})
```

`\hat\theta_{\mathrm{pool}}=23/11` khác `2` vì slope gộp đã hấp thụ một chút chênh treatment và baseline imbalance của toy. Đây là lý do cần **ghi rõ cách estimate `\theta`**.

### 13.5. ANCOVA có treatment và covariate nền

```python
# fit slope có kiểm soát nhánh, HC3 là robust SE minh họa.
fit = smf.ols(
    "y_post ~ treat + x_pre",
    data=df
).fit(cov_type="HC3")

theta_ancova = float(fit.params["x_pre"])
effect_ancova = float(fit.params["treat"])

assert np.isclose(theta_ancova, 2.0)
assert np.isclose(effect_ancova, 2.0)

# Tính slope within-arm bằng cách center trong mỗi nhánh.
within_x = (
    df["x_pre"] -
    df.groupby("treat")["x_pre"].transform("mean")
)
within_y = (
    df["y_post"] -
    df.groupby("treat")["y_post"].transform("mean")
)
theta_within = (
    (within_x*within_y).sum()/(within_x**2).sum()
)

assert np.isclose(theta_within, theta_ancova)
assert np.isclose(
    raw_diff-theta_within*baseline_diff,
    effect_ancova
)

print({
    "ANCOVA_treatment_effect": effect_ancova,
    "ANCOVA_slope_pre": theta_ancova,
    "ANCOVA_HC3_SE": float(fit.bse["treat"]),
    "ANCOVA_HC3_CI": fit.conf_int().loc["treat"].tolist(),
})
```

**Chỉ báo HC3 SE/CI là diễn giải dưới mô hình/hồi quy và thiết kế đang xét.** Với 16 người toy, không kết luận chính sách thật có tác động +2 phiên/người với độ chắc chắn như một nghiên cứu đủ power. Nếu random theo cụm, phải thay cơ chế inference.

### 13.6. Vẽ scatter trước/sau và outcome điều chỉnh

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(8, 4.5))
for t, marker in [(0, "o"), (1, "s")]:
    subset = df.loc[df["treat"].eq(t)]
    ax.scatter(
        subset["x_pre"], subset["y_post"],
        marker=marker, label=f"Nhóm {'B' if t else 'A'}"
    )

ax.set(
    xlabel="Sessions trước t0, 7 ngày",
    ylabel="Sessions sau t0, 7 ngày",
    title="X trước treatment dự báo Y sau treatment (toy)"
)
ax.legend()
plt.tight_layout()
plt.show()

fig, ax = plt.subplots(figsize=(8, 4.5))
ax.boxplot([
    df.loc[df["treat"].eq(0), "y_cuped_fixed"],
    df.loc[df["treat"].eq(1), "y_cuped_fixed"],
], tick_labels=["A sau CUPED", "B sau CUPED"])
ax.set(
    ylabel="Outcome điều chỉnh (đơn vị tương đương sessions)",
    title="CUPED cố định θ=2: giảm nhiễu do X trước test"
)
plt.tight_layout()
plt.show()
```

**Lưu ý tương thích:** Tham số `tick_labels` của Matplotlib mới có thể khác ở phiên bản cũ. Nếu thư viện dùng tên `labels` cũ, thay tên tương ứng; việc thay API đồ thị **không ảnh hưởng các phép tính CUPED**.

### 13.7. Một ví dụ power độc lập `\rho=0,6`

```python
rho = 0.6
variance_ratio_example = 1-rho**2
se_ratio_example = np.sqrt(variance_ratio_example)

assert np.isclose(variance_ratio_example, 0.64)
assert np.isclose(se_ratio_example, 0.80)

print({
    "variance_reduction_pct": 100*(1-variance_ratio_example),
    "SE_reduction_pct": 100*(1-se_ratio_example),
    "n_per_arm_from_10000_approx": 10000*variance_ratio_example,
})
```

Đây là **mô phỏng ý tưởng bằng công thức**, không phải số liệu thứ 17–... của bộ toy. **Không cộng hai tình huống** khi báo kết quả.

## 14. Thực hành R base: cùng phép điều chỉnh

Các đoạn mã dưới dùng **base R**; người học có thể chạy độc lập để đối chiếu với Python. Kết quả điểm ước lượng do công thức xác định, không phụ thuộc seed.

### 14.1. Tạo dữ liệu toy và chênh lệch thô

```r
x_a <- 1:8
x_b <- 2:9
noise <- c(1, -1, -1, 1, 1, -1, -1, 1)

y_a <- 2*x_a + noise
y_b <- 2*x_b + 2 + noise

dat <- data.frame(
  user_id=c(
    sprintf("A%02d",1:8),
    sprintf("B%02d",1:8)
  ),
  treat=c(rep(0L,8),rep(1L,8)),
  x_pre=c(x_a,x_b),
  y_post=c(y_a,y_b),
  stringsAsFactors=FALSE
)

stopifnot(
  nrow(dat)==16L,
  !anyDuplicated(dat$user_id),
  identical(as.numeric(y_a),c(3,3,5,9,11,11,13,17)),
  identical(as.numeric(y_b),c(7,7,9,13,15,15,17,21))
)

mean_by_treat <- function(value) {
  tapply(value, dat$treat, mean)
}

baseline_mean <- mean_by_treat(dat$x_pre)
post_mean <- mean_by_treat(dat$y_post)

baseline_diff <- unname(baseline_mean["1"]-baseline_mean["0"])
raw_diff <- unname(post_mean["1"]-post_mean["0"])

stopifnot(
  isTRUE(all.equal(baseline_diff,1)),
  isTRUE(all.equal(raw_diff,4))
)
print(list(
  baseline_mean=baseline_mean,
  post_mean=post_mean,
  raw_diff=raw_diff
))
```

### 14.2. CUPED với `\theta=2` cố định

```r
theta_fixed <- 2
mu_x <- mean(dat$x_pre)
dat$y_cuped_fixed <- (
  dat$y_post-theta_fixed*(dat$x_pre-mu_x)
)

adj_means <- mean_by_treat(dat$y_cuped_fixed)
cuped_diff <- unname(adj_means["1"]-adj_means["0"])

stopifnot(
  isTRUE(all.equal(mu_x,5)),
  isTRUE(all.equal(adj_means["0"],10)),
  isTRUE(all.equal(adj_means["1"],12)),
  isTRUE(all.equal(cuped_diff,2)),
  isTRUE(all.equal(cuped_diff,
                   raw_diff-theta_fixed*baseline_diff))
)

print(list(
  theta_fixed=theta_fixed,
  cuped_adjusted_group_means=adj_means,
  cuped_diff=cuped_diff
))
```

### 14.3. Phương sai và standard error của hai trung bình

```r
two_mean_se <- function(outcome) {
  a <- outcome[dat$treat==0L]
  b <- outcome[dat$treat==1L]
  sqrt(var(a)/length(a)+var(b)/length(b))
}

raw_var_a <- var(dat$y_post[dat$treat==0L])
raw_var_b <- var(dat$y_post[dat$treat==1L])
adj_var_a <- var(dat$y_cuped_fixed[dat$treat==0L])
adj_var_b <- var(dat$y_cuped_fixed[dat$treat==1L])

raw_se <- two_mean_se(dat$y_post)
cuped_se <- two_mean_se(dat$y_cuped_fixed)
variance_reduction <- 1-(cuped_se/raw_se)^2

stopifnot(
  isTRUE(all.equal(raw_var_a,176/7)),
  isTRUE(all.equal(raw_var_b,176/7)),
  isTRUE(all.equal(adj_var_a,8/7)),
  isTRUE(all.equal(adj_var_b,8/7)),
  isTRUE(all.equal(raw_se,sqrt(44/7))),
  isTRUE(all.equal(cuped_se,sqrt(2/7))),
  isTRUE(all.equal(variance_reduction,21/22))
)

print(list(
  SE_raw=raw_se,
  SE_CUPED_fixed=cuped_se,
  variance_reduction_pct=100*variance_reduction
))
```

### 14.4. `\theta` gộp và ANCOVA

```r
theta_pooled <- (
  cov(dat$x_pre,dat$y_post)
  /var(dat$x_pre)
)

dat$y_cuped_pooled <- dat$y_post-(
  theta_pooled*(dat$x_pre-mu_x)
)

pooled_means <- mean_by_treat(dat$y_cuped_pooled)
pooled_diff <- unname(
  pooled_means["1"]-pooled_means["0"]
)

fit <- lm(y_post ~ treat + x_pre, data=dat)
theta_ancova <- unname(coef(fit)["x_pre"])
effect_ancova <- unname(coef(fit)["treat"])

stopifnot(
  isTRUE(all.equal(theta_pooled,23/11)),
  isTRUE(all.equal(pooled_diff,21/11)),
  isTRUE(all.equal(theta_ancova,2)),
  isTRUE(all.equal(effect_ancova,2))
)

print(list(
  pooled_theta=theta_pooled,
  pooled_CUPED_diff=pooled_diff,
  ANCOVA_theta=theta_ancova,
  ANCOVA_effect=effect_ancova
))
```

**Không lẫn:** `lm(y_post ~ x_pre)` và `lm(y_post ~ treat + x_pre)` ước lượng dốc `X` theo **hai phép chiếu khác nhau**. Khi baseline bị lệch do ngẫu nhiên trong mẫu hữu hạn, hệ số có thể khác và tạo CUPED point estimate khác.

### 14.5. Tùy chọn mô hình có interaction

```r
fit_interaction <- lm(
  y_post ~ treat*x_pre, data=dat
)
print(coef(fit_interaction))

# Trong bộ toy, slope thật được dựng giống nhau ở A/B,
# nên hệ số interaction có điểm ước lượng bằng 0.
stopifnot(abs(
  unname(coef(fit_interaction)["treat:x_pre"])
) < 1e-10)
```

Với dữ liệu thật, hệ số interaction ≠ 0 có thể phản ánh **dị biệt quan hệ giữa baseline và outcome/treatment effect**. Đừng chỉ đọc hệ số `treat` của mô hình tương tác như một ATE toàn population; cần **chuẩn hóa hiệu ứng theo `X` trên population đích** và tính uncertainty phù hợp.

## 15. Quy trình phân tích thực tế: từ thiết kế đến khuyến nghị

### 15.1. Trước khi mở kết quả A/B

Một kế hoạch phân tích có thể gồm:

| Thành phần | Nội dung cần chốt |
|---|---|
| **Câu hỏi** | B có tăng số phiên/người trong 7 ngày so với A không? |
| **Estimand** | ITT: `E[Y(1)-Y(0)]` trên toàn population được phân nhóm đúng điều kiện. |
| **Randomization** | `user_id` ổn định, chia A/B theo tỷ lệ cấu hình, theo dõi SRM. |
| **Primary metric** | `Y`: sessions/user trong `[t_0,t_0+7d)`; cờ đầy đủ cửa sổ. |
| **CUPED covariate** | `X`: sessions/user trong `[t_0-7d,t_0)`; trước can thiệp. |
| **Nguồn dữ liệu** | Assignment ledger và session events, với ID/UTC/timestamp rõ ràng. |
| **Mẫu số** | Tất cả user eligible đã được gán và đủ theo dõi; không chỉ active-after-treatment. |
| **Cách điều chỉnh** | `\theta` lịch sử cố định hoặc ANCOVA `Y\sim T+X`; định nghĩa rõ trước. |
| **Inference** | Standard error phù hợp randomization unit, robust/cluster-aware khi cần. |
| **Decision rule** | Ước lượng, CI, MDE, ngưỡng kinh tế, các guardrails và độ nhạy. |

**CUPED là một thành phần của kế hoạch đo lường**, không phải thủ tục thay thế kiểm tra tính hợp lệ của A/B.

### 15.2. Sau khi dữ liệu trưởng thành

Trình tự thực hành nên là:

1. **Đối soát assignment**: eligibility, variant switching, SRM, salt/hash và số user.
2. **Kiểm tra tracking/cửa sổ**: `X` thật sự trước `t_0`; `Y` hoàn tất 7 ngày; không duplicate sessions.
3. **Kiểm tra coverage**: tỷ lệ có dữ liệu `X` trước, số user mới/cũ và missing theo nhánh.
4. **Báo raw KPI**: trung bình, variance và chênh lệch B−A theo **mẫu gốc**.
5. **Fit hoặc dùng `\theta` đã chốt**: ghi chính xác phương pháp; không tối ưu theo p-value.
6. **Báo adjusted KPI/CUPED**: effect B−A, standard error và CI phù hợp.
7. **Báo variance reduction**: công thức, mẫu dùng, kèm kiểm tra độ nhạy/diễn giải.
8. **Kiểm tra tính ổn định**: theo app version, region, người mới/cũ và độ dài pre-period nếu đã có kế hoạch.
9. **Kiểm tra guardrails**: hủy, booking hợp lệ, tải hệ thống, phản hồi chậm, lỗi client.
10. **Viết khuyến nghị**: quyết định dựa vào effect, uncertainty và tác động kinh tế; nêu những gì chưa biết.

### 15.3. Khi chênh lệch raw và adjusted khác nhau mạnh

Không tự gắn nhãn raw là “sai” và adjusted là “đúng”. Hãy điều tra:

- Baseline imbalance `\bar X_B-\bar X_A` có đủ giải thích chênh lệch `\theta\Delta X` không?
- Covariate có được đo **trước treatment** không?
- Tập user trước/sau điều chỉnh có **đúng một population** không?
- `\theta` được fit từ nguồn nào, có chứa outcome hoặc treatment coding không?
- Có outlier, missing, client version hoặc event join bất thường không?
- Liệu kết quả khác do **đổi estimator**, do sai tracking hay do cả hai?

**Điểm điều chỉnh lớn không tự là lỗi**, nhưng cần truy nguyên và ghi rõ để người ra quyết định không nhầm thay đổi estimator với thay đổi tính năng.

### 15.4. Không bỏ qua dị biệt theo cohort

Ví dụ biến nền hoạt động trước test có thể dự báo:

- Rất tốt ở **người dùng thường xuyên**.
- Kém ở **người mới chưa có lịch sử**.
- Khác theo market vì cầu/nguồn cung biến động.

Nếu `X` chỉ hữu ích ở một cohort, vẫn có thể dùng CUPED trên toàn population với quy tắc chung hoặc cách điều chỉnh phân tầng được chốt. Nhưng phải cân nhắc **estimand tổng thể**, cỡ mẫu và uncertainty; đừng chỉ giữ cohort CUPED hoạt động tốt nhất để báo một “hiệu ứng toàn bộ người dùng”.

## 16. Mẫu báo cáo kết quả CUPED

### 16.1. Báo kết quả của bộ toy đúng cách

> “Trong bộ dữ liệu giả định gồm **16 người dùng**, A và B có mỗi nhánh **8 người**. Số phiên hoạt động trung bình trong 7 ngày sau phân nhóm lần lượt là **9** và **13**, cho chênh lệch thô B−A **+4 phiên/người**. Trung bình hoạt động trước thử nghiệm là **4,5 ở A** và **5,5 ở B**. Với hệ số CUPED **`\theta=2` cố định từ giả định ngoài thử nghiệm**, chênh lệch sau điều chỉnh là **+2 phiên/người**. Phương sai mẫu của outcome trong mỗi nhóm giảm từ **`176/7` xuống `8/7`**; trong phép tính minh họa fixed-`\theta` này, tỷ số phương sai của chênh lệch hai trung bình giảm xuống **`1/22`**, tức mức giảm **95,45%**. Mẫu và quan hệ pre/post được thiết kế để minh họa; kết quả **không đại diện cho một thử nghiệm production**.”

### 16.2. Phải ghi rõ hệ số ước lượng theo phương pháp nào

Với cùng bộ toy:

> “Nếu `\theta` được fit bằng hồi quy gộp `Y\sim X` trên dữ liệu test, `\hat\theta=23/11\approx2,0909` và chênh CUPED là **`21/11\approx+1,9091`**. Nếu fit ANCOVA `Y\sim T+X`, slope `X` bằng **2** và treatment coefficient bằng **+2**. Những kết quả khác nhau vì các thủ tục fit slope khác nhau trong mẫu hữu hạn có baseline imbalance; không được thay thế số liệu giữa hai phương pháp mà không ghi cách tính.”

Trong báo cáo thật, cần thêm **SE/CI đúng phương pháp fit**, không chỉ những con số điểm như trên.

### 16.3. Câu khuyến nghị nên kết thúc bằng quyết định có căn cứ

Không nên viết:

> “CUPED giảm variance 95%, vì vậy chắc chắn phải triển khai B.”

Nên viết:

> “CUPED đã giảm nhiễu theo pre-period trong dữ liệu được kiểm tra. Để quyết định rollout B, cần đánh giá **chênh lệch effect đã điều chỉnh, CI, MDE/ngưỡng lợi ích thực tế, chất lượng tracking, tính đại diện và guardrails**. Mức giảm variance là thông tin về **độ chính xác ước lượng**, không phải bản thân lợi ích của tính năng.”

### 16.4. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Câu hỏi ITT + metric + pre-period X"] --> B["Kiểm tra randomization, SRM, tracking"]
    B --> C{"Dữ liệu và cửa sổ hợp lệ?"}
    C -->|Không| D["Sửa dữ liệu/thiết kế; không công bố effect"]
    C -->|Có| E["CUPED/ANCOVA đã chốt trước"]
    E --> F["Raw vs adjusted effect + SE + CI"]
    F --> G{"Có improvement đủ kinh tế, guardrails đạt?"}
    G -->|Chưa rõ| H["Thu thêm evidence / tiếp tục thí nghiệm"]
    G -->|Không| I["Không rollout theo bằng chứng hiện tại"]
    G -->|Có| J["Cân nhắc rollout có giám sát"]
```

## 17. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách phòng tránh |
|---|---|---|
| Dùng biến hoạt động **sau treatment** làm `X` | Có thể trừ đi chính hiệu ứng treatment hoặc tạo collider bias | Dựa vào `t_0` và data contract pre-period. |
| Dùng `X` tính trong cùng tuần lịch cho mọi người | Một số người có event sau lúc phân nhóm | Tính cửa sổ pre theo **`t_{0,i}` của từng user**. |
| Tưởng CUPED sửa mọi confounding | Giảm phương sai không đồng nghĩa nhận diện nhân quả | Giữ thiết kế randomization hợp lệ, kiểm tra assignment. |
| Chọn `\theta` làm p-value của B nhỏ nhất | Hậu kiểm lựa chọn estimator theo outcome có thể tạo overfitting/cherry-picking | Chốt phương pháp dựa trên precision và tính hợp lệ, không p-value treatment. |
| Fit `\theta` trên trial rồi coi như đã cố định bên ngoài | Inference có thể không tương thích | Dùng ANCOVA/SE phù hợp hoặc sample split/lịch sử độc lập. |
| Đọc CUPED dốc gộp và ANCOVA là hai cách luôn giống nhau | Fit có/không điều kiện treatment có thể khác khi baseline mất cân trong mẫu | Ghi đầy đủ mô hình/hệ số, đối chiếu các công thức. |
| Dùng `\theta_A` và `\theta_B` khác nhau mà chỉ trừ hai mean | Không còn điều chỉnh chung; estimand và inference cần biện minh | Dùng một hệ số chung hoặc mô hình tương tác/standardization đúng. |
| CUPED giảm variance 36% nên SE giảm 36% | SE là căn bậc hai của variance | Với ratio variance 0,64 thì ratio SE là 0,8. |
| Cỡ mẫu thật được bảo đảm giảm 36% | Giả định tương quan/thiết kế có thể sai | Dùng pilot, pre-period đánh giá và power thực tế. |
| Thấy adjusted effect khác raw rồi cho rằng treatment thay đổi | Estimator khác, không phải trải nghiệm thay đổi | Phân rã `\Delta Y-\theta\Delta X` và nguồn biến nền. |
| Dùng `X` chỉ cho active users rồi loại người mới | Thay population/ITT estimand | Xử lý missing/zero rõ ràng, giữ eligibility đúng. |
| `Var(X)=0` vẫn tính `Cov/Var` | Chia cho 0, không có thông tin dự báo | Fallback `\theta=0` hoặc bỏ covariate hằng. |
| Dùng outcome `Y^*<0` rồi kết luận số phiên âm | CUPED pseudo-outcome không phải giá trị quan sát | Chỉ diễn giải trung bình/chênh và uncertainty của estimator. |
| Áp CUPED user-level nhưng random theo cửa hàng | SE user độc lập không hợp lệ | Xem cluster randomization/inference. |
| Chạy CUPED trên ratio bằng mean of user ratios | Thay estimand, nhất là `S_i=0` | Linearization/delta method và định nghĩa ratio chính xác. |
| Một lần A/A cho p>0,05 được xem là bảo đảm CUPED đúng | Kiểm định null thiếu power và không phát hiện lỗi đối xứng | Data QA, A/A nhiều cohort, source-of-truth, kiểm tra precision. |
| Mở app sau treatment để xác định triggered cohort | Có thể tạo post-treatment selection | Chốt triggered design/ITT theo estimand. |
| Chỉ báo adjusted p-value không báo effect/CI | Dễ thổi phồng ý nghĩa thực tế | Báo effect, CI, ngưỡng kinh tế và guardrails. |
| Dùng `R^2` overfit làm variance reduction tương lai | In-sample có thể quá lạc quan | Đánh giá trên cohort/period độc lập. |

## 18. Bài tập tự luyện

Các bài **1–11** dùng **duy nhất bộ 16 người ở mục 3**. Những câu có giả định riêng (power/ratio/thiết kế khác) được đánh dấu rõ và **không cộng dữ liệu** vào bộ 16 người.

### Bài 1 — Estimand và biến trước treatment

Giải thích vì sao số phiên trong bảy ngày **trước** `t_0` có thể làm covariate CUPED, trong khi số click vào giao diện B **sau** `t_0` thường không phù hợp khi ước lượng **total ITT effect**.

### Bài 2 — Mean nhóm và chênh lệch thô

Tính `\bar X_A,\bar X_B,\bar Y_A,\bar Y_B` từ bảng 16 người. Chênh lệch B−A chưa điều chỉnh và chênh baseline bằng bao nhiêu?

### Bài 3 — Công thức điều chỉnh

Cho `\theta=2` cố định và `\mu_X=5`. Viết công thức `Y_i^*`, tính `Y^*` của A01, A08, B01 và B08. Từ đó suy ra hai trung bình đã điều chỉnh.

### Bài 4 — Vì sao centering không đổi chênh lệch?

Chứng minh với hai nhánh dùng **cùng `\theta` và cùng `\mu_X`**:

\[
\bar Y_B^*-\bar Y_A^*
=(\bar Y_B-\bar Y_A)-\theta(\bar X_B-\bar X_A).
\]

Chênh lệch CUPED có đổi khi thay `\mu_X=5` thành `\mu_X=0` không?

### Bài 5 — Phương sai và SE

Tính phương sai mẫu `s_X^2`, `s_Y^2` và `s_{Y^*}^2` trong mỗi nhánh với `\theta=2`. Tính SE của chênh lệch hai mean theo công thức hai mẫu độc lập, tỷ số phương sai và phần trăm giảm phương sai.

### Bài 6 — Hệ số CUPED gộp từ trial

Tính `\operatorname{Var}_{pool}(X)=5,5`, `\operatorname{Cov}_{pool}(X,T)=0,25` và `\hat\theta_{\mathrm{pool}}`. Chênh CUPED khi dùng `\hat\theta_{\mathrm{pool}}` bằng bao nhiêu? Nó có bắt buộc bằng kết quả `\theta=2` cố định không?

### Bài 7 — ANCOVA so với CUPED gộp

Fit về mặt đại số mô hình `Y=\alpha+\tau T+\gamma X+\varepsilon` cho bộ toy. Hệ số `\gamma` và `\tau` là bao nhiêu? Tại sao ANCOVA khác một chút với CUPED dốc gộp không có `T`?

### Bài 8 — Diễn giải biến ngẫu nhiên của `\hat\theta`

Một đồng nghiệp fit `\hat\theta` từ chính `(X,Y)` của trial rồi tính `Y^*` và dùng hai-sample t-test như hệ số đã được chốt từ năm trước. Nêu ít nhất **hai điều** cần kiểm tra hoặc thay đổi trong inference.

### Bài 9 — Ý nghĩa thực tế của giảm phương sai

Trong một **tình huống độc lập**, `\rho=0,6` giữa pre và post và giả định công thức `1-\rho^2` áp dụng. Tính tỷ lệ phương sai còn lại, mức giảm SE và số mẫu mỗi nhánh tương đương nếu raw design dự kiến cần 10.000 người/nhánh. Nêu hai giới hạn của quy đổi.

### Bài 10 — Khi `X` không có tín hiệu

Nếu `\operatorname{Cov}(X,Y)=0` và `\operatorname{Var}(X)>0`, hệ số tối ưu bằng bao nhiêu? Nếu `\operatorname{Var}(X)=0` thì xử lý ra sao?

### Bài 11 — Phân biệt kết quả và tác động

Trong bộ toy, raw B−A là +4, CUPED cố định là +2, CUPED dốc gộp ≈+1,909. Câu nào là mô tả đúng:

1. “B đã đổi khả năng hoạt động của người dùng từ +4 xuống +1,909 vì CUPED.”
2. “Ba con số là các ước lượng của **cùng estimand**, được tạo bởi các thủ tục điều chỉnh khác nhau.”

Giải thích.

### Bài 12 — Ratio KPI độc lập

Một thị trường dùng KPI `R=\text{tổng booking}/\text{tổng sessions}`. Một người không có session nên `B_i/S_i` không xác định. Tại sao lấy trung bình các tỷ lệ theo user là khác `R`? Nếu muốn điều chỉnh bằng pre-period, cần xem phương pháp nào?

### Bài 13 — Thiết kế chống leakage

Một analyst tạo `X` bằng “sessions trong 7 ngày lịch trước ngày query”, dù người dùng có thể đã được phân nhóm B từ năm ngày trước. Hãy xác định lỗi và viết khoảng thời gian `X_i` đúng theo `t_{0,i}`.

### Bài 14 — Trường hợp cluster randomization

Giả sử A/B được phân ngẫu nhiên **theo cửa hàng**, nhưng mỗi cửa hàng có 100 người dùng. Vì sao không nên dùng standard error như thể mỗi người là một randomization unit độc lập? CUPED có giúp sửa vấn đề đó không?

### Bài 15 — Viết kết luận cho nhóm sản phẩm

Viết đoạn 5–7 câu trình bày dữ liệu toy: 8/8 người mỗi nhánh, chênh thô, chênh CUPED với `\theta=2`, phương sai, giới hạn mẫu nhỏ và đề xuất cần kiểm tra thêm gì trong dữ liệu thật. Tránh kết luận “B chắc chắn làm tăng 2 phiên/người” chỉ dựa vào toy.

## 19. Gợi ý tự đối chiếu

<details>
<summary>Mở đáp án và cách lập luận</summary>

**Bài 1.** `X` sessions trước `t_0` không thể do treatment sau `t_0` gây ra, nên có thể là control variate nếu dự báo `Y`. Click vào giao diện B sau `t_0` có thể là **mediator** `T\to M\to Y`; điều chỉnh nó có thể loại mất một phần total effect hoặc tạo selection bias.

**Bài 2.** `\bar X_A=4,5`, `\bar X_B=5,5`, `\bar Y_A=9`, `\bar Y_B=13`. Chênh raw `13-9=\mathbf{+4}` phiên/người; baseline difference `5,5-4,5=\mathbf{+1}` phiên/người.

**Bài 3.** `Y_i^*=Y_i-2(X_i-5)`. A01: `3-2(1-5)=11`; A08: `17-2(8-5)=11`; B01: `7-2(2-5)=13`; B08: `21-2(9-5)=13`. Toàn bộ adjusted A là `(11,9,9,11,11,9,9,11)`, mean **10**; adjusted B là `(13,11,11,13,13,11,11,13)`, mean **12**. Chênh **+2**.

**Bài 4.** `\bar Y_B^*=\bar Y_B-\theta(\bar X_B-\mu_X)` và `\bar Y_A^*=\bar Y_A-\theta(\bar X_A-\mu_X)`. Khi lấy hiệu, hai phần `\theta\mu_X` triệt tiêu. Do đó đổi `\mu_X` **chung cho hai nhánh** không đổi treatment difference nếu `\theta` không đổi.

**Bài 5.** Trong từng nhánh `s_X^2=6`; `s_Y^2=176/7≈25,142857`; `s_{Y^*}^2=8/7≈1,142857`. `SE_{\mathrm{raw}}=\sqrt{44/7}≈2,507`; `SE_{\mathrm{CUPED}}=\sqrt{2/7}≈0,535`. Tỷ số phương sai chênh lệch bằng `1/22≈4,55\%`, nghĩa là giảm **21/22≈95,45%**. Đây chỉ là tính toán minh họa với `\theta` cố định bên ngoài.

**Bài 6.** Vì `Y=2X+2T+e` và `Cov(X,e)=0` trong bảng, `\hat\theta_{\mathrm{pool}}=2+2(0,25/5,5)=2+1/11=23/11≈2,0909`. Chênh CUPED `4-(23/11)\cdot1=21/11≈\mathbf{+1,9091}`. Không bắt buộc bằng `+2` khi hệ số fit theo phương pháp khác.

**Bài 7.** Hồi quy `Y\sim T+X` cho `\hat\gamma=2` và `\hat\tau=2`. Hồi quy gộp `Y\sim X` không kiểm soát `T`, nên trong mẫu có `Cov(X,T)>0`, dốc có thêm `1/11`. Đây là khác biệt estimator finite-sample, không chứng minh phương pháp nào đã đo tác động sản phẩm thật ở population.

**Bài 8.** Cần (i) kiểm tra cách fit `\hat\theta` và có bị dùng outcome post-treatment để chọn mô hình nhằm tối đa significance không; (ii) tính **SE/CI đúng** khi hệ số được ước lượng từ trial, chẳng hạn ANCOVA với SE phù hợp; (iii) cân nhắc randomization unit/cluster và sample size; (iv) dùng dữ liệu độc lập hoặc sample-splitting nếu thiết kế yêu cầu.

**Bài 9.** `1-\rho^2=1-0,36=0,64`: còn **64% variance**, giảm **36% variance**. `SE` còn `\sqrt{0,64}=0,8`, giảm **20% SE**. Số người tương đương `10.000\times0,64=\mathbf{6.400}` mỗi nhánh dưới điều kiện lý tưởng. Giới hạn gồm drift của correlation, chi phí fit/missing pre-period, cluster effects và các metric có phân phối khác mô hình đơn giản.

**Bài 10.** Nếu `Cov=0` và `Var(X)>0`, `\theta_{\mathrm{opt}}=0`, không có giảm variance tuyến tính. Nếu `Var(X)=0`, không tính được tỷ số; có thể bỏ covariate hằng và dùng `\theta=0`, không tự chia cho 0.

**Bài 11.** Câu **(2)** đúng: raw, CUPED fixed và CUPED pooled là **ba estimator khác nhau cho cùng mục tiêu treatment effect** dưới thiết kế thích hợp. CUPED không làm B yếu hơn; nó trừ phần chênh có thể dự đoán từ baseline. Với `\hat\theta` fit từ trial cần xử lý uncertainty riêng.

**Bài 12.** `\sum_i B_i/\sum_i S_i` là ratio of totals, trọng số theo sessions khác `(1/n)\sum_i B_i/S_i`, và nhiều user có `S_i=0`. Cần xác định estimator, có thể **linearization/delta method**, CUPED trên đại lượng đã tuyến tính hóa và inference đúng design.

**Bài 13.** Analyst đã đưa event có thể **sau treatment** vào `X`. Cửa sổ đúng ví dụ: `[t_{0,i}-7\text{ ngày},t_{0,i})` theo từng user, không dùng “7 ngày trước query” nếu query sau assignment.

**Bài 14.** Random theo cửa hàng tạo phụ thuộc giữa những người cùng cửa hàng; `n=100\times\#\text{cửa hàng}` không đồng nghĩa có `n` đơn vị random độc lập. Cần **cluster-aware SE/design**; CUPED chỉ giảm một số biến thiên dự báo được, không biến user thành đơn vị randomization mới.

**Bài 15.** Ví dụ: “Bộ dữ liệu toy có 8 người dùng A và 8 người B, mỗi người một outcome phiên sau bảy ngày. Trung bình post là 9 ở A và 13 ở B, chênh thô +4 phiên/người. Trung bình pre là 4,5 ở A và 5,5 ở B; với CUPED `\theta=2` cố định và center 5, chênh đã điều chỉnh là +2 phiên/người. Phương sai mẫu trong từng nhánh giảm từ `176/7` xuống `8/7`, tương ứng giảm 95,45% variance theo phép tính SE minh họa. Tuy nhiên mẫu chỉ có 16 người và được dựng có quan hệ pre/post rất mạnh, nên đây không phải dự báo hiệu quả CUPED của một hệ thống thật. Trước khi đưa khuyến nghị rollout, cần kiểm tra randomization, tracking, tính trưởng thành của outcome, phương pháp fit hệ số, SE/CI và guardrails trên dữ liệu thử nghiệm thật.”

</details>

## Checklist trước khi triển khai CUPED

- [ ] Đã định nghĩa **estimand ITT**, population, treatment, randomization unit và chiều tác động mong muốn.
- [ ] Cả `X` và `Y` được xây trên **cùng đơn vị user/cụm**, không join nhân bản.
- [ ] `X` chỉ chứa sự kiện **trước `t_0`**; đã kiểm tra timestamp và ranh giới nửa mở.
- [ ] `Y` được tính trong cửa sổ **sau `t_0`** và đã đủ thời gian theo dõi/ingestion lag.
- [ ] Có chính sách rõ cho `X=0`, missing pre-history, người mới và data outages.
- [ ] Đã kiểm tra **assignment integrity**, SRM, sticky variant và sample count A/B.
- [ ] Mẫu phân tích không loại người theo **hành vi sau treatment** một cách không phù hợp với estimand.
- [ ] Đã chốt công thức `Y^*=Y-\theta(X-\mu_X)`, thang đo, centering và cách estimate `\theta`.
- [ ] Nếu `\operatorname{Var}(X)=0` hoặc `X` không hữu ích, có fallback hợp lệ.
- [ ] Đã phân biệt **`\theta` fixed**, **`\hat\theta` pooled** và **ANCOVA có treatment**.
- [ ] Khi `\theta` fit từ trial, **uncertainty của treatment estimator** được tính theo phương pháp phù hợp.
- [ ] Nếu random theo cụm, **cluster-aware inference** được áp dụng.
- [ ] Báo cả **raw effect** và **adjusted effect** cùng định nghĩa population.
- [ ] Báo **SE, CI, variance reduction**, n và chính xác cách tính các đại lượng.
- [ ] Không diễn giải pseudo-outcome `Y^*` như booking/sessions thật ở từng người.
- [ ] Với conversion/ratio KPI, đã giữ đúng **metric definition** và phương pháp ước lượng.
- [ ] Có kiểm tra stability theo cohort/app version/market và không chọn model theo p-value treatment đẹp nhất.
- [ ] Không coi giảm variance là bằng chứng tính năng B có **tác động thực tế đủ lớn**.
- [ ] Đã kiểm tra **guardrails, lợi ích kinh tế và giả định nhân quả**, và ghi giới hạn của phân tích.

## Ghi nhớ

**CUPED dùng dữ liệu đo trước treatment để giảm nhiễu trong ước lượng tác động A/B**, thông qua `Y_i^*=Y_i-\theta(X_i-\mu_X)` và hiệu ứng `\hat\tau=\bar Y_B-\bar Y_A-\theta(\bar X_B-\bar X_A)`. Với một covariate, hệ số tối ưu cho phương sai outcome theo phép chiếu tuyến tính là `\theta_{\mathrm{opt}}=\operatorname{Cov}(Y,X)/\operatorname{Var}(X)` và tỷ lệ phương sai còn lại bằng `1-\rho^2` dưới những điều kiện phù hợp. Trong bộ toy 16 người, chênh raw là **+4 phiên/người**, nhưng CUPED với `\theta=2` cố định và chênh baseline **+1** cho **+2 phiên/người**; phương sai của hai trung bình theo phép tính minh họa giảm **95,45%** vì dữ liệu được cố ý dựng có tương quan rất mạnh. Khi hệ số được fit gộp từ trial, chênh có thể khác (**≈+1,9091**); ANCOVA `Y\sim T+X` cho **+2** trong cùng bảng. **Giảm phương sai không tự làm thử nghiệm hợp lệ, không sửa confounding hay post-treatment selection, và không chứng minh B có ý nghĩa kinh doanh.** Trong **DATA_ANALYTICS**, hãy xác minh thời điểm biến nền, randomization, độ đầy đủ dữ liệu, estimator/SE thích hợp, CI và guardrails trước khi ra khuyến nghị có căn cứ.


