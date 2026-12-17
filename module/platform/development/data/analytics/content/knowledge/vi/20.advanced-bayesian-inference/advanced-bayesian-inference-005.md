# So sánh hai phương án qua phân phối chênh lệch tác động

## Mục tiêu học tập

Giả sử một nền tảng cho thuê thử nghiệm hai phiên bản biểu mẫu: **A** (hiện tại) và **B** (mới). Trong dữ liệu thử nghiệm, tỷ lệ người dùng đặt thuê trong bảy ngày là **10% ở A** và **13% ở B**. Mức chênh lệch quan sát **+3 điểm phần trăm** có đáng tin không? Nếu triển khai B cần tăng ít nhất **+2,5 điểm phần trăm** mới hòa vốn, xác suất tác động **vượt ngưỡng kinh tế** là bao nhiêu?

**Suy luận Bayes** trả lời bằng một **phân phối hậu nghiệm (posterior distribution)** cho các tham số chưa biết, rồi suy ra phân phối của **chênh lệch tác động**:

\[
\Delta=p_B-p_A.
\]

Thay vì chỉ nói “B thắng” dựa vào một ước lượng điểm, ta có thể tính:

- `P(\Delta>0\mid D)`: xác suất hậu nghiệm B có tỷ lệ đặt thuê cao hơn A.
- `P(\Delta>\delta_{\min}\mid D)`: xác suất hậu nghiệm lợi ích vượt **ngưỡng thực tế**.
- Khoảng **credible interval** cho `\Delta`.
- Phân phối của **lợi ích ròng** dưới các giả định kinh tế.
- **Tổn thất kỳ vọng** nếu triển khai B hoặc chưa triển khai.

Trong các biểu thức trên, `D` là dữ liệu thử nghiệm, còn xác suất luôn được hiểu là **có điều kiện trên dữ liệu, mô hình, prior và các giả định được nêu**.

Sau bài học, bạn có thể:

1. Xác định **estimand**, hướng có lợi, đơn vị đo và các giả định cần thiết để so sánh hai phương án.
2. Cập nhật **Beta–Binomial** cho xác suất thành công ở A và B từ prior sang posterior.
3. Tạo **phân phối hậu nghiệm của hiệu ứng tuyệt đối** `\Delta=p_B-p_A` bằng lấy mẫu Monte Carlo; không so hai khoảng marginal rồi suy đoán hiệu ứng.
4. Tính posterior mean, median, equal-tailed credible interval, `P(\Delta>0\mid D)` và `P(\Delta>\delta_{\min}\mid D)`.
5. Phân biệt **thắng về xác suất**, **vượt ngưỡng kinh tế** và **quyết định triển khai tối ưu theo hàm lợi ích/tổn thất**.
6. Làm **sensitivity analysis theo prior, định nghĩa outcome, quần thể và cơ chế thiếu dữ liệu**, đồng thời phân biệt bất định về tham số với bất định dự báo người dùng tương lai.
7. Viết mã tái lập bằng **Python** hoặc **R**, kiểm tra công thức và trình bày kết luận thận trọng.

Bài thuộc chương **Suy luận Bayes nâng cao** của **DATA_ANALYTICS**: chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. **Tất cả số liệu, chi phí và thử nghiệm dưới đây là giả định phục vụ học tập, không phải kết quả thực của doanh nghiệp.**

## 1. Định nghĩa đúng đối tượng so sánh trước khi tính posterior

### 1.1. Đơn vị ngẫu nhiên hóa và outcome

Ta giả định:

| Thành phần | Quy ước trong bài |
|---|---|
| **Population mục tiêu** | Người dùng đủ điều kiện sử dụng biểu mẫu thuê trong phạm vi sản phẩm và kỳ đã chốt. |
| **Đơn vị phân ngẫu nhiên** | **Người dùng**, không phải phiên truy cập hoặc sự kiện nhấp nút. |
| **Nhóm A** | Được phân vào biểu mẫu hiện tại. |
| **Nhóm B** | Được phân vào biểu mẫu mới. |
| **Outcome** | `booked_7d=1` nếu người dùng có **ít nhất một lượt đặt thuê hợp lệ trong 7 ngày kể từ khi được phân nhóm**; nếu theo dõi đủ 7 ngày mà không có thì bằng 0. |
| **Grain bảng phân tích** | **Một dòng trên `user_id`**, chứa nhóm được gán và outcome 0/1. |
| **Estimand** | Chênh lệch xác suất đặt thuê 7 ngày **B trừ A**, `\Delta=p_B-p_A`, trên population đã định nghĩa. |
| **Chiều có lợi** | `\Delta>0` là tăng tỷ lệ đặt thuê; `\Delta<0` là giảm. |
| **Cửa sổ kết quả** | Mọi người dùng trong ví dụ đã đủ 7 ngày và độ trễ ghi nhận; kết quả không thiếu. |
| **Nguyên tắc phân tích** | Theo nhóm **được phân ngẫu nhiên (intention-to-treat, ITT)**. |

Nếu một người mở 10 phiên rồi mới đặt thuê, người đó vẫn chỉ đóng góp **một quan sát Bernoulli**. Dùng mọi phiên như các quan sát độc lập có thể đổi estimand và làm mức bất định bị đánh giá sai.

### 1.2. Tại sao phải nói rõ thiết kế?

Chênh lệch `p_B-p_A` chỉ có ý nghĩa **nhân quả** dưới thiết kế và giả định phù hợp, ví dụ phân nhóm ngẫu nhiên hợp lệ, không có ảnh hưởng chéo đáng kể giữa người dùng, theo dõi kết quả tương đương, không có lỗi đo lớn và quần thể triển khai tương thích.

Nếu A và B là **hai nhóm tự chọn** trong dữ liệu quan sát, posterior của `p_B-p_A` vẫn mô tả **chênh lệch tỷ lệ theo mô hình**, nhưng không tự biến nó thành **tác động nhân quả**. Một posterior sắc nét không thể khử confounding hoặc thiếu nhóm mà mô hình không xử lý.

### 1.3. Mô hình là biểu diễn của bất định, không phải bằng chứng mọi giả định đều đúng

Ở bài này, `p_A` và `p_B` là **xác suất thành công chưa biết** của từng nhóm trong phạm vi nghiên cứu. Ta giả định mỗi người trong cùng nhóm là một phép thử Bernoulli có xác suất chung, và các kết quả độc lập có điều kiện theo tham số nhóm.

Trong dữ liệu thật, xác suất có thể khác theo kênh, quốc gia, thiết bị, người mới/cũ hoặc thời gian. Nếu sự khác biệt đó đủ lớn, mô hình xác suất chung cho toàn nhóm chỉ là **một mô hình giản lược**. Việc mở rộng sang mô hình phân cấp hoặc hồi quy Bayes sẽ được nêu ở phần sau.

## 2. Bộ dữ liệu A/B giả định

| Đại lượng | A — hiện tại | B — mới |
|---|---:|---:|
| Người dùng đủ điều kiện, đã được phân nhóm | **1.000** | **1.000** |
| Người dùng đặt thuê hợp lệ trong 7 ngày | **100** | **130** |
| Người dùng không đặt thuê hợp lệ trong 7 ngày | **900** | **870** |
| Tỷ lệ thành công quan sát | **10,0%** | **13,0%** |

Gọi `n_A=1000`, `s_A=100`, `n_B=1000`, `s_B=130`.

\[
\widehat p_A=\frac{100}{1000}=0{,}10,\qquad
\widehat p_B=\frac{130}{1000}=0{,}13.
\]

\[
\widehat\Delta_{\text{quan sát}}
=\widehat p_B-\widehat p_A
=0{,}03
=\mathbf{+3{,}0\text{ điểm phần trăm}}.
\]

Chênh lệch tương đối dựa trên **tỷ lệ quan sát**:

\[
\frac{\widehat p_B-\widehat p_A}{\widehat p_A}
=\frac{0{,}03}{0{,}10}
=\mathbf{+30\%}.
\]

**+3 điểm phần trăm** và **+30% tương đối** không phải cùng một đơn vị. Trong bài, estimand chính là **chênh lệch tuyệt đối `\Delta`**, vì nó dễ liên hệ số người dùng chuyển đổi tăng thêm và chi phí triển khai.

**Lưu ý:** Chênh lệch 30 người có booking giữa hai nhóm là kết quả số đếm trên hai mẫu cùng quy mô. Nếu mẫu số hai nhóm khác nhau, cần so tỷ lệ hoặc dùng mô hình phù hợp thay vì chỉ trừ số người thành công.

## 3. Bayes cho hai tỷ lệ: prior, likelihood và posterior

### 3.1. Posterior theo định lý Bayes

Ý tưởng tổng quát:

\[
p(\theta\mid D)
=\frac{p(D\mid\theta)p(\theta)}{p(D)}
\propto p(D\mid\theta)p(\theta),
\]

trong đó:

- `p(\theta)` là **prior**: mô hình về tham số trước khi xem dữ liệu của thử nghiệm này.
- `p(D\mid\theta)` là **likelihood**: mô hình xác suất dữ liệu nếu tham số nhận giá trị `\theta`.
- `p(\theta\mid D)` là **posterior**: phân phối tham số sau khi kết hợp prior và dữ liệu.
- `p(D)` là hằng số chuẩn hóa, còn được gọi là marginal likelihood/evidence.

Với outcome nhị phân, `\theta=(p_A,p_B)`.

### 3.2. Likelihood Binomial

Nếu `s` là số người thành công trong `n` người độc lập có cùng xác suất thành công `p`:

\[
S\mid p\sim\operatorname{Binomial}(n,p).
\]

\[
P(S=s\mid p)
=\binom ns p^s(1-p)^{n-s}.
\]

Hệ số tổ hợp không phụ thuộc `p` nên trong cập nhật posterior:

\[
L(p;s,n)\propto p^s(1-p)^{n-s}.
\]

Với hai nhóm và giả định độc lập có điều kiện:

\[
L(p_A,p_B\mid D)
\propto p_A^{s_A}(1-p_A)^{n_A-s_A}
\;p_B^{s_B}(1-p_B)^{n_B-s_B}.
\]

**Không được coi Bernoulli độc lập nếu một người có nhiều dòng event** mà chưa làm dữ liệu về đúng grain user. Nếu thử nghiệm được phân theo cửa hàng hoặc cụm, thiết kế/mô hình phải xét phụ thuộc trong cụm.

### 3.3. Prior Beta

Phân phối Beta có miền giá trị `(0,1)`, phù hợp biểu diễn bất định về xác suất:

\[
p\sim\operatorname{Beta}(\alpha,\beta),\qquad
\alpha>0,\;\beta>0.
\]

Mật độ tỉ lệ với:

\[
p^{\alpha-1}(1-p)^{\beta-1}.
\]

Trung bình prior:

\[
E[p]=\frac{\alpha}{\alpha+\beta}.
\]

Trong ví dụ chính, chọn **hai prior độc lập**:

\[
p_A\sim\operatorname{Beta}(1,1),\qquad
p_B\sim\operatorname{Beta}(1,1).
\]

`\operatorname{Beta}(1,1)` là phân phối **đều trên `(0,1)`** cho từng tỷ lệ. Đây là lựa chọn đơn giản để học và tương đối yếu trước mỗi nhóm 1.000 quan sát, **không phải prior “không có giả định”**. Prior đều trên từng `p` cũng **không đồng nghĩa prior đều trên `\Delta`**.

### 3.4. Cập nhật liên hợp Beta–Binomial

Nếu:

\[
p\sim\operatorname{Beta}(\alpha_0,\beta_0),
\quad
S\mid p\sim\operatorname{Binomial}(n,p),
\]

thì:

\[
p\mid S=s
\sim\operatorname{Beta}(
\underbrace{\alpha_0+s}_{\alpha_{\mathrm{post}}},
\underbrace{\beta_0+n-s}_{\beta_{\mathrm{post}}}
).
\]

Có thể hình dung các tham số prior như những **trọng số thành công/thất bại** trong cập nhật này; đó là cách diễn giải tiện dụng của mô hình, **không phải sự kiện thật được quan sát**.

Áp dụng:

| Nhóm | Prior | Thành công | Không thành công | Posterior |
|---|---|---:|---:|---|
| A | `Beta(1,1)` | 100 | 900 | **`Beta(101,901)`** |
| B | `Beta(1,1)` | 130 | 870 | **`Beta(131,871)`** |

Do likelihood tách theo nhóm và **prior độc lập**, posterior ở mô hình đơn giản này cũng độc lập có điều kiện trên dữ liệu:

\[
p(p_A,p_B\mid D)
=p(p_A\mid D)\,p(p_B\mid D).
\]

**Giới hạn quan trọng:** Nếu ta dùng **prior phân cấp có hyperparameter chung**, hoặc hai outcome đo **theo cặp trên cùng đơn vị**, posterior của hai tham số có thể **phụ thuộc nhau**. Khi đó phải lấy mẫu từ **joint posterior**, không tự ghép hai tập mẫu marginal như thể độc lập.

### 3.5. Posterior mean của từng tỷ lệ

Với `p\mid D\sim\operatorname{Beta}(\alpha,\beta)`:

\[
E[p\mid D]=\frac{\alpha}{\alpha+\beta}.
\]

Do đó:

\[
E[p_A\mid D]
=\frac{101}{1002}
\approx0{,}10080
=10{,}08\%.
\]

\[
E[p_B\mid D]
=\frac{131}{1002}
\approx0{,}13074
=13{,}07\%.
\]

Posterior mean khác một chút so với tỷ lệ quan sát 10% và 13% vì có prior. Khi `n` tăng, với prior cố định phù hợp và dữ liệu ổn định, ảnh hưởng của prior lên mean thường giảm.

## 4. Trọng tâm: phân phối hậu nghiệm của chênh lệch

### 4.1. Chênh lệch là một đại lượng suy ra từ hai tham số

Định nghĩa:

\[
\Delta=p_B-p_A.
\]

Vì `p_A,p_B\in[0,1]`:

\[
\Delta\in[-1,1].
\]

Ta không có một phân phối Beta trực tiếp cho `\Delta`, vì Beta có miền `(0,1)` còn chênh lệch có thể **âm**. Cách đơn giản, chính xác theo mô hình và dễ lập trình là:

1. Rút `p_A^{(m)}` từ `Beta(101,901)`.
2. Rút `p_B^{(m)}` từ `Beta(131,871)`.
3. Tính `\Delta^{(m)}=p_B^{(m)}-p_A^{(m)}`.
4. Lặp `m=1,\ldots,M` để có mẫu từ phân phối hậu nghiệm của `\Delta`.

Với prior độc lập và likelihood độc lập của bài, cách rút độc lập hai posterior là hợp lệ. Khi có **posterior phụ thuộc**, bước 1–2 phải trở thành **một lần rút cặp tham số cùng chỉ số từ joint posterior**, rồi mới trừ.

### 4.2. Sơ đồ luồng suy luận

```mermaid
flowchart TD
    A["Dữ liệu A: 100/1000"] --> C["Posterior pA: Beta(101,901)"]
    B["Dữ liệu B: 130/1000"] --> D["Posterior pB: Beta(131,871)"]
    P["Prior: Beta(1,1) riêng cho mỗi nhóm"] --> C
    P --> D
    C --> E["Rút pA và pB theo joint posterior"]
    D --> E
    E --> F["Từng draw: Δ = pB − pA"]
    F --> G["Posterior mean, median, credible interval"]
    F --> H["P(Δ > 0), P(Δ > ngưỡng kinh tế)"]
    F --> I["Lợi ích/tổn thất và độ nhạy quyết định"]
```

### 4.3. Posterior mean của chênh lệch

Nhờ tính tuyến tính của kỳ vọng, **không cần giả định độc lập** để tính mean của hiệu:

\[
E[\Delta\mid D]
=E[p_B\mid D]-E[p_A\mid D].
\]

Với hai posterior:

\[
E[\Delta\mid D]
=\frac{131}{1002}-\frac{101}{1002}
=\frac{30}{1002}
\approx0{,}02994.
\]

Vậy **posterior mean của tác động là khoảng +2,994 điểm phần trăm**. Giá trị này gần chênh lệch quan sát +3,000 pp.

**Không nhầm:**

- Chênh lệch tỷ lệ quan sát: **+3,000 pp**.
- Posterior mean của chênh lệch dưới `Beta(1,1)`: **+2,994 pp**.
- Xác suất B tốt hơn: một **diện tích của phân phối hậu nghiệm**, không phải +2,994% hay +3,000%.

### 4.4. Phương sai và độ bất định hậu nghiệm

Với `X\sim\operatorname{Beta}(\alpha,\beta)`:

\[
\operatorname{Var}(X)
=\frac{\alpha\beta}
{(\alpha+\beta)^2(\alpha+\beta+1)}.
\]

Do posterior `p_A`, `p_B` độc lập **trong mô hình đang dùng**:

\[
\operatorname{Var}(\Delta\mid D)
=\operatorname{Var}(p_B\mid D)
+\operatorname{Var}(p_A\mid D).
\]

\[
=\frac{131\times871+101\times901}
{1002^2\times1003}
\approx0{,}0002037.
\]

\[
\operatorname{SD}(\Delta\mid D)
\approx0{,}01427,
\]

tức khoảng **1,427 điểm phần trăm**.

**Nếu hai tham số phụ thuộc**, công thức tổng quát phải là:

\[
\operatorname{Var}(p_B-p_A\mid D)
=\operatorname{Var}(p_B\mid D)
+\operatorname{Var}(p_A\mid D)
-2\operatorname{Cov}(p_A,p_B\mid D).
\]

Không tự bỏ hạng hiệp phương sai khi mô hình chứa **liên kết theo cặp** hoặc **hyperparameter chung**.

### 4.5. Từ mẫu posterior tới các câu hỏi quyết định

Với các draw `\Delta^{(1)},\ldots,\Delta^{(M)}`:

\[
\widehat{P}(\Delta>0\mid D)
=\frac1M\sum_{m=1}^{M}
\mathbf{1}\{\Delta^{(m)}>0\}.
\]

\[
\widehat{P}(\Delta>\delta_{\min}\mid D)
=\frac1M\sum_{m=1}^{M}
\mathbf{1}\{\Delta^{(m)}>\delta_{\min}\}.
\]

**Ưu điểm:** Có thể đặt **nhiều ngưỡng kinh doanh** trên cùng posterior draws đã tính, miễn là các ngưỡng phản ánh câu hỏi đã được xác định minh bạch. Không phải tính một kiểm định giả thuyết mới cho mỗi cách diễn giải ngưỡng.

**Giới hạn:** Việc chọn một ngưỡng sau khi thấy dữ liệu chỉ để có con số hấp dẫn vẫn là **cherry-picking ở cấp quyết định**. Ngưỡng nên xuất phát từ giá trị người dùng, chi phí, rủi ro hoặc một kế hoạch đã chốt trước.

## 5. Xác suất B tốt hơn khác xác suất B đủ đáng triển khai

### 5.1. Hai mốc cần đặt trên cùng phân phối

Giả sử nhóm sản phẩm muốn phân biệt:

- **Mốc không hiệu ứng:** `\Delta=0`.
- **Mốc tối thiểu đáng làm:** `\delta_{\min}=0{,}025`, tức **+2,5 điểm phần trăm**.

Với posterior `Beta(101,901)` và `Beta(131,871)`, mô phỏng nhiều lần sẽ cho kết quả xấp xỉ:

| Đại lượng hậu nghiệm | Giá trị minh họa | Cách đọc |
|---|---:|---|
| `E[\Delta\mid D]` | **+2,994 pp** | Trung bình của phân phối chênh lệch |
| `SD(\Delta\mid D)` | **≈1,427 pp** | Độ phân tán hậu nghiệm của hiệu ứng |
| `P(\Delta>0\mid D)` | **≈98%** | Trong mô hình và prior này, B nhiều khả năng tốt hơn A |
| `P(\Delta>2{,}5\text{ pp}\mid D)` | **≈64%** | Xác suất hiệu ứng vượt mức tối thiểu đáng làm thấp hơn nhiều |
| Equal-tailed credible interval 95% của `\Delta` | **xấp xỉ +0,2 đến +5,8 pp** | Khoảng hậu nghiệm giữa phân vị 2,5% và 97,5% |

Các xác suất và phân vị làm tròn là **xấp xỉ**, được kiểm tra bằng mô phỏng ở các mục Python/R; chúng có thể chênh nhẹ theo seed/số draw. Giá trị mean và phương sai ở phần trước có **công thức giải tích**.

Điều quan trọng nhất: **“Xác suất B tốt hơn ≈98%” không có nghĩa “xác suất B đáng triển khai ≈98%”.** Khi chi phí yêu cầu ít nhất +2,5 pp, xác suất hậu nghiệm vượt ngưỡng chỉ khoảng **64%**.

### 5.2. Kiểm tra trực giác bằng xấp xỉ chuẩn

Để kiểm tra nhanh phép tính, giả sử phân phối hậu nghiệm của `\Delta` gần chuẩn với:

\[
\mu_\Delta\approx0{,}02994,\qquad
\sigma_\Delta\approx0{,}01427.
\]

Khi đó:

\[
P(\Delta>0\mid D)
\approx\Phi\!\left(
\frac{0{,}02994}{0{,}01427}
\right)
\approx98{,}2\%.
\]

\[
P(\Delta>0{,}025\mid D)
\approx\Phi\!\left(
\frac{0{,}02994-0{,}025}{0{,}01427}
\right)
\approx63{,}5\%.
\]

Khoảng chuẩn `\mu_\Delta\pm1{,}96\sigma_\Delta` vào khoảng:

\[
[0{,}0020;\,0{,}0579]
\quad\text{hay}\quad
[+0{,}20;\,+5{,}79]\text{ pp}.
\]

**Đây chỉ là kiểm tra xấp xỉ**, không phải thay cho credible interval thực lấy từ posterior. Phân phối chênh lệch của hai Beta không nhất thiết chuẩn, nhất là khi mẫu nhỏ, sự kiện hiếm hoặc posterior sát 0/1.

### 5.3. Chia vùng hiệu ứng thành ba khoảng không chồng lặp

Với ngưỡng `\delta_{\min}=0{,}025`:

1. `\Delta\le0`: B không cải thiện (hoặc kém hơn) A.
2. `0<\Delta\le0{,}025`: B cải thiện nhưng **chưa đủ ngưỡng kinh tế** theo giả định.
3. `\Delta>0{,}025`: B cải thiện và **vượt ngưỡng**.

Ba xác suất posterior tương ứng **cộng bằng 1**. Bởi xác suất ở vùng đầu khoảng 2% và vùng cuối khoảng 64%, vùng giữa khoảng **34%** theo cách làm tròn.

Đây là cách truyền đạt giàu thông tin hơn chỉ ghi **“B thắng”**: phần lớn xác suất hậu nghiệm là hiệu ứng dương, nhưng một phần đáng kể nằm trong vùng **cải thiện chưa đủ đáng làm**.

### 5.4. ROPE và ý nghĩa thực tế

**Region of Practical Equivalence (ROPE)** là một khoảng hiệu ứng được xem là **gần như không đáng kể về mặt thực tế**, ví dụ `[-0{,}005;\,+0{,}005]` (±0,5 pp) nếu do bài toán quy định.

Có thể tính:

\[
P(-0{,}005\le\Delta\le0{,}005\mid D).
\]

Nhưng ROPE **khác** ngưỡng hòa vốn chỉ một phía `\Delta>0{,}025`:

- ROPE trả lời “hiệu ứng có gần như bằng 0 về mặt thực tế không?”.
- Ngưỡng hòa vốn trả lời “mức cải thiện có đủ bù chi phí không?”.

Không được chọn ROPE/threshold tùy ý sau khi thấy kết quả nhằm đạt một nhãn “significant”. Cần ghi nguồn gốc của ngưỡng, hướng có lợi và bối cảnh quyết định.

## 6. Credible interval và cách diễn giải đúng

### 6.1. Equal-tailed credible interval

**Equal-tailed credible interval (ETI)** 95% lấy phân vị 2,5% và 97,5% của phân phối hậu nghiệm:

\[
CI_{\mathrm{cred},95\%}
=\left[
Q_{0{,}025}(\Delta\mid D),
Q_{0{,}975}(\Delta\mid D)
\right].
\]

Vì được xây trực tiếp từ hậu nghiệm, theo mô hình:

\[
P\!\left(
\Delta\in CI_{\mathrm{cred},95\%}
\mid D
\right)=0{,}95.
\]

**Cách đọc phù hợp:** “Với prior, likelihood và dữ liệu đã nêu, xác suất hậu nghiệm 95% nằm giữa hai đầu mút được báo.”

Nó **khác** với định nghĩa lặp lại của **frequentist confidence interval**. Hai loại khoảng có thể **gần nhau về con số** trong ví dụ mẫu lớn, nhưng cách xây dựng và diễn giải xác suất không giống nhau.

### 6.2. Equal-tailed khác highest density interval

**Highest density interval (HDI/HPD)** được xây để chứa một lượng xác suất hậu nghiệm cho trước và ưu tiên vùng có mật độ cao, theo định nghĩa/thủ tục cụ thể. Khi posterior **đối xứng và một đỉnh**, ETI và HDI thường gần nhau; khi posterior **lệch, nhiều đỉnh hoặc bị chặn**, chúng có thể khác đáng kể.

Trong bài, dùng **ETI** vì có thể tính minh bạch từ các phân vị của posterior draws. Đừng gắn nhãn “HDI” lên kết quả của `np.quantile(draws,[0.025,0.975])`.

### 6.3. Không so khoảng credible marginal của A/B để kết luận hiệu ứng

Hai khoảng 95% riêng:

\[
CI(p_A\mid D),\qquad CI(p_B\mid D)
\]

không phải là khoảng của **`p_B-p_A`**. Dùng quy tắc “hai khoảng có chồng lấp hay không” có thể dẫn tới kết luận sai về chênh lệch và bỏ qua tương quan posterior.

**Làm đúng:** Với từng draw của **joint posterior**, tính `\Delta^{(m)}=p_B^{(m)}-p_A^{(m)}`, rồi tính xác suất và phân vị của **chính tập `\Delta^{(m)}`**.

### 6.4. Credible interval không giải quyết mọi rủi ro

Khoảng posterior hẹp có thể do:

- Có nhiều dữ liệu hợp lệ, đại diện và mô hình hợp lý.
- Prior mạnh.
- Mô hình quá cứng, bỏ qua sự khác biệt giữa nhóm/quần thể.
- Đếm các quan sát phụ thuộc như thể độc lập.
- Không tính dữ liệu thiếu, thay đổi tracking hoặc event đến muộn.

Do đó, credible interval **đúng theo mô hình** chưa chắc có **độ tin cậy thực tế cao** nếu mô hình hoặc dữ liệu không khớp bài toán.

## 7. Quyết định kinh doanh bằng phân phối lợi ích ròng

### 7.1. Chuyển chênh lệch tỷ lệ thành giá trị tiền

Giả sử có những **giả định kinh tế hoàn toàn giả định**:

| Tham số kinh tế cho một tháng triển khai | Giá trị |
|---|---:|
| Người dùng đủ điều kiện dự kiến `N_{\mathrm{rollout}}` | **50.000** |
| Lãi đóng góp thêm mỗi người **chuyển đổi bổ sung** `m` | **200.000 VND** |
| Chi phí cố định triển khai và vận hành trong tháng `C` | **250.000.000 VND** |
| Các yếu tố khác | Chưa xét drift, cannibalization, hoàn/hủy, biến động số người hoặc chi phí phát sinh |

Với `\Delta` là hiệu ứng thật về xác suất chuyển đổi:

\[
\operatorname{NetBenefit}(\Delta)
=N_{\mathrm{rollout}}\;m\;\Delta-C.
\]

Điểm hòa vốn:

\[
\delta_{\min}
=\frac{C}{N_{\mathrm{rollout}}\;m}
=\frac{250\,000\,000}{50\,000\times200\,000}
=\mathbf{0{,}025=+2{,}5\text{ pp}}.
\]

Khi mọi giả định kinh tế được giữ cố định:

\[
\operatorname{NetBenefit}>0
\Longleftrightarrow
\Delta>0{,}025.
\]

Vì vậy:

\[
P(\operatorname{NetBenefit}>0\mid D)
=P(\Delta>0{,}025\mid D)
\approx\mathbf{64\%}.
\]

**Đây là xác suất lợi ích kỳ vọng theo tham số vượt 0 trong mô hình kinh tế cố định**, không phải phân phối dự báo đầy đủ cho **lợi nhuận thực tế tháng sau**: số người, margin, chi phí, đối thủ, thị trường và biến động kết quả từng người vẫn chưa được mô hình hóa.

### 7.2. Lợi ích ròng kỳ vọng hậu nghiệm

Do công thức lợi ích tuyến tính:

\[
E[\operatorname{NetBenefit}\mid D]
=N_{\mathrm{rollout}}\;m\;E[\Delta\mid D]-C.
\]

Thay `E[\Delta\mid D]=30/1002`:

\[
=50\,000\times200\,000\times\frac{30}{1002}
-250\,000\,000.
\]

\[
\approx\mathbf{+49{,}4\text{ triệu VND/tháng}}.
\]

**Điểm ước lượng lợi ích ròng dương khoảng 49,4 triệu**, nhưng vẫn có khoảng **36% xác suất hậu nghiệm** `\Delta` không vượt ngưỡng hòa vốn dưới mô hình. Hai điều này **không mâu thuẫn**: trung bình dương có thể cùng tồn tại với rủi ro thua lỗ đáng kể.

### 7.3. Expected regret: chi phí chọn sai phương án

Giả định đơn giản có **hai quyết định**:

- **Deploy B**: nhận `V(\Delta)=N_{\mathrm{rollout}}m\Delta-C` so với giữ A.
- **Keep A**: nhận giá trị tăng thêm bằng **0** so với baseline.

Nếu biết chính xác `\Delta`:

- Chọn B khi `V(\Delta)>0`.
- Giữ A khi `V(\Delta)\le0`.

Nhưng khi chưa biết `\Delta`, có thể đo **regret (tổn thất cơ hội so với lựa chọn tối ưu nếu biết hiệu ứng thật)**:

\[
R_{\mathrm{deploy}}(\Delta)=\max(-V(\Delta),0).
\]

\[
R_{\mathrm{keep}}(\Delta)=\max(V(\Delta),0).
\]

Trên mỗi posterior draw, tính hai giá trị rồi lấy trung bình để có **expected regret** của mỗi lựa chọn. Quy tắc chọn theo **expected monetary value** trong mô hình tuyến tính và trung lập rủi ro:

\[
\text{Deploy B nếu }E[V(\Delta)\mid D]>0.
\]

Theo giả định ví dụ, quyết định trung lập rủi ro có thể **nghiêng về triển khai B** vì lợi ích kỳ vọng dương, **dù xác suất vượt hòa vốn chỉ khoảng 64%**. Một doanh nghiệp **ngại rủi ro**, có ngân sách giới hạn hoặc guardrail chưa đạt có thể chọn **thu thập thêm bằng chứng**.

**Không có quy tắc phổ quát “posterior probability > 95% thì luôn deploy”**. Ngưỡng quyết định phụ thuộc **hàm lợi ích, chi phí của sai lầm, ràng buộc an toàn và thời điểm quyết định**.

### 7.4. Giá trị của thông tin bổ sung

Với hàm lợi ích đã xác định, **Expected Value of Perfect Information (EVPI)**:

\[
\operatorname{EVPI}
=E[\max(V(\Delta),0)\mid D]
-\max(E[V(\Delta)\mid D],0).
\]

EVPI là **giới hạn trên** của lợi ích kỳ vọng từ việc biết **hoàn hảo `\Delta`** trước quyết định, **theo mô hình và kỳ lợi ích này**. Nó **không phải** giá trị của một thử nghiệm thực tế có cỡ mẫu hữu hạn, vì thử nghiệm chỉ mang thông tin không hoàn hảo, có chi phí và mất thời gian.

Muốn biết thử nghiệm bổ sung có đáng làm, cần **Expected Value of Sample Information (EVSI)** hoặc phân tích quyết định tương đương, bao gồm **quy tắc thu thập dữ liệu, chi phí thử nghiệm và chi phí chờ triển khai**. Không chỉ so EVPI với chi phí khảo sát rồi kết luận chắc chắn.

### 7.5. Guardrails và bất định chưa mô hình hóa

Trước khi quyết định, cần đo:

- Hủy/hoàn tiền, thanh toán thất bại, khiếu nại, hỗ trợ và chi phí phát sinh.
- Chất lượng đặt thuê, nguồn cung, tỷ lệ phản hồi và phân phối theo kênh.
- Thay đổi theo thị trường, thiết bị, người mới/cũ và thời điểm.
- Khả năng **hiệu ứng giảm khi rollout rộng**, khác population thử nghiệm.

Trong dữ liệu bài học **không có số guardrail**. Không được tự đánh dấu chúng là **PASS** chỉ vì posterior của conversion tăng.

## 8. Kiểm tra độ nhạy với prior

### 8.1. Prior là giả định cần minh bạch

Kết luận Bayes có dạng:

\[
p(\Delta\mid D,\text{prior},\text{model}).
\]

Nếu thay prior hoặc mô hình, posterior có thể thay đổi. Khi prior được xây từ **dữ liệu lịch sử độc lập**, nghiên cứu trước hoặc hiểu biết chuyên môn, cần nêu **nguồn gốc và phạm vi áp dụng**. Không được thử nhiều prior rồi chỉ công bố prior làm `P(\Delta>0)` cao nhất.

**Đặc biệt:** Prior `Beta(1,1)` là đều trên xác suất của từng nhóm, không phải “prior phi thông tin tuyệt đối” hay chứng minh hai nhóm không có hiệu ứng trước thử nghiệm.

### 8.2. Ba prior minh họa

Để xem độ nhạy, thử ba lựa chọn prior **giống nhau và độc lập cho A/B**, đều được xác định **trước khi sử dụng dữ liệu thử nghiệm** trong kịch bản giả định:

| Kịch bản prior mỗi nhóm | Prior mean | Tổng `\alpha+\beta` | Ý nghĩa |
|---|---:|---:|---|
| **Yếu**: `Beta(1,1)` | 50% | 2 | Gần như không tập trung vào mức nền 10%; dùng để học. |
| **Tập trung vừa**: `Beta(10,90)` | 10% | 100 | Prior giả định quanh mức chuyển đổi lịch sử 10%. |
| **Tập trung mạnh hơn**: `Beta(20,180)` | 10% | 200 | Coi mức nền lịch sử 10% có sức nặng lớn hơn. |

Posterior mean có thể tính **chính xác**:

| Prior | `E[p_A\mid D]` | `E[p_B\mid D]` | `E[\Delta\mid D]` |
|---|---:|---:|---:|
| `Beta(1,1)` | `101/1002≈10{,}08\%` | `131/1002≈13{,}07\%` | **≈+2,994 pp** |
| `Beta(10,90)` | `110/1100=10\%` | `140/1100≈12{,}73\%` | **≈+2,727 pp** |
| `Beta(20,180)` | `120/1200=10\%` | `150/1200=12{,}50\%` | **+2,500 pp** |

Với prior tập trung về tỷ lệ 10% cho **cả B**, hậu nghiệm của B sẽ bị kéo về 10%, làm hiệu ứng kỳ vọng nhỏ hơn so với prior yếu. Như vậy **xác suất vượt ngưỡng +2,5 pp** có thể thay đổi khá nhiều theo prior, dù xác suất cải thiện `\Delta>0` vẫn cao.

**Giải thích thận trọng:** Dùng cùng prior mạnh 10% cho cả hai nhóm có thể phản ánh niềm tin rằng biểu mẫu B khó làm thay đổi conversion lớn; nhưng nếu B thực sự mới hoàn toàn, giả định prior này cần được biện minh. Không nên xem mức `\alpha+\beta` là số người dùng thật từ thử nghiệm hiện tại hoặc tái dùng dữ liệu A để tạo prior cho B mà không mô hình hóa sự chia sẻ thông tin đúng cách.

### 8.3. Tại sao phải báo nhiều thứ, không chỉ P(B tốt hơn)?

Một bộ sensitivity analysis nên bao gồm:

- Posterior mean/median của `\Delta`.
- Equal-tailed credible interval của `\Delta`.
- `P(\Delta>0\mid D)`.
- `P(\Delta>0{,}025\mid D)`.
- Lợi ích kỳ vọng và xác suất lợi ích vượt 0 theo giả định kinh tế.
- Độ nhạy với dữ liệu thiếu, hủy booking, quần thể hoặc tracking.

Nếu kết luận “B có khả năng cải thiện” khá ổn định nhưng “B chắc đủ hòa vốn” rất nhạy với prior, báo cáo phải nhấn mạnh **sự khác biệt đó**.

## 9. Posterior predictive: tham số tốt hơn chưa chắc kết quả kỳ tiếp theo chắc chắn tốt hơn

### 9.1. Bất định tham số và bất định kết quả tương lai

Posterior `p(\Delta\mid D)` nói về **chênh lệch xác suất thành công chưa biết** theo mô hình. Nếu một đợt mới có **1.000 người A và 1.000 người B**, số người đặt thuê trong đợt mới còn có **biến động ngẫu nhiên Bernoulli** ngay cả khi `p_A` và `p_B` đã được biết.

Một **posterior predictive simulation** dưới mô hình giả định:

1. Rút `p_A^{(m)},p_B^{(m)}` từ joint posterior.
2. Rút `Y_A^{(m)}\sim Binomial(1000,p_A^{(m)})`.
3. Rút `Y_B^{(m)}\sim Binomial(1000,p_B^{(m)})`.
4. Tính `(Y_B^{(m)}-Y_A^{(m)})/1000`.

Phân phối của chênh lệch **tỷ lệ quan sát trong đợt mới** thường rộng hơn phân phối của `\Delta`, vì có thêm nhiễu lấy mẫu ở các nhóm tương lai.

**Không đồng nhất**:

- `P(p_B>p_A\mid D)`: xác suất chênh lệch **tham số** dương.
- `P(Y_B>Y_A\mid D,\text{thiết kế đợt mới})`: xác suất đợt **mẫu mới** có nhiều người thành công hơn ở B.

Hai xác suất dùng hai không gian bất định khác nhau.

### 9.2. Giới hạn của dự báo

Mô phỏng trên giả định:

- Một đợt mới có người dùng **tương đương population thử nghiệm**.
- Conversion không thay đổi theo thời gian, chiến dịch, giá hoặc nguồn cung.
- Người dùng mới độc lập có điều kiện theo xác suất nhóm.
- Không có ảnh hưởng chéo hoặc kiểm duyệt kết quả.

Nếu triển khai B **cho cùng một tập người dùng vốn đã quan sát A**, việc mô phỏng **hai tập người dùng độc lập** không cung cấp trực tiếp phân phối của **hiệu ứng cá nhân đối chứng chưa quan sát**. Muốn suy luận cho cùng đơn vị tiềm năng dưới cả A/B phải xác định mô hình potential outcomes và quan hệ phụ thuộc phù hợp; trong thử nghiệm thông thường mỗi người chỉ nhận **một** phương án.

### 9.3. Kiểm tra hậu nghiệm dự báo (posterior predictive check)

Trong mô hình Bayes phức tạp, cần so dữ liệu mô phỏng từ posterior predictive với dữ liệu quan sát:

- Tổng tỷ lệ chuyển đổi và mức biến động theo ngày.
- Tỷ lệ theo kênh, khu vực, người mới/cũ.
- Số người chuyển đổi 0/1 hoặc tần suất sự kiện ở từng nhóm.
- Các biến cố hiếm, đuôi phân phối, tỷ lệ hủy.

Nếu mô hình dự báo ra các dữ liệu không giống đặc trưng quan sát, giả định likelihood/hierarchy có thể chưa phù hợp. **Posterior predictive check không bảo đảm tính nhân quả hoặc tính đại diện**, nhưng giúp phát hiện mô hình mô tả dữ liệu chưa tốt.

## 10. Khi Beta–Binomial hai nhóm là quá đơn giản

### 10.1. Nhiều phiên hoặc nhiều đơn trên mỗi người

Nếu outcome là **số booking/người** có thể vượt 1, nó không còn là Bernoulli. Có thể cần mô hình **Poisson/negative binomial**, zero-inflation hoặc mô hình số đếm phù hợp. Nếu metric vẫn là **người có ≥1 booking**, có thể tạo cờ 0/1 theo người, nhưng phải giữ quy tắc cửa sổ và tính độc lập theo thiết kế.

### 10.2. Phân cấp theo kênh hoặc khu vực

Khi conversion thay đổi theo thị trường/kênh:

- Mô hình **hồi quy logistic Bayes** với covariates có thể ước lượng xác suất nhóm.
- Mô hình **phân cấp (hierarchical)** cho nhóm nhỏ có thể chia sẻ thông tin và partial pooling.
- Hiệu ứng có thể là tương tác treatment × kênh, thị trường hoặc thiết bị.

**Estimand tổng thể** cần tích phân/trung bình theo **cơ cấu population mục tiêu**, không phải chỉ lấy hiệu ứng của một phân khúc thuận lợi hoặc trung bình đều các phân khúc có quy mô khác nhau.

### 10.3. Mô hình có sự phụ thuộc

Nếu phân ngẫu nhiên theo cửa hàng, các user cùng cửa hàng có thể phụ thuộc. Nếu dùng prior chung cho nhiều treatment, các tham số posterior có thể có tương quan.

Trong các tình huống đó:

\[
p(\theta\mid D)\text{ là một joint posterior}.
\]

Muốn có phân phối tác động `\Delta=g(\theta)`, phải lấy **từng draw \(\theta^{(m)}\)** rồi áp dụng `g` trong draw đó. Không lấy độc lập một mảng `p_A` và `p_B` từ các marginal posterior khi chúng vốn có phụ thuộc.

### 10.4. Khi cần MCMC

Beta–Binomial liên hợp tính posterior trực tiếp, **không cần MCMC**. Với mô hình logistic phân cấp, nhiều loại outcome hoặc cấu trúc phụ thuộc, có thể dùng **MCMC** hay phương pháp Bayes khác.

Khi dùng MCMC, cần kiểm tra:

- **Số chuỗi, warm-up, hội tụ `\widehat R`**.
- **Effective sample size (ESS)** và autocorrelation.
- Divergences và hình học posterior của sampler.
- Kiểm tra prior predictive/posterior predictive.
- Monte Carlo standard error của đại lượng như `P(\Delta>\delta_{\min})` và các phân vị.

**Nhiều draw chưa chắc đủ** nếu chuỗi chưa hội tụ, model sai hoặc dữ liệu không đại diện. Tỷ lệ draw vượt 0 chỉ là ước lượng đáng tin của xác suất posterior khi các draw **thực sự đại diện cho joint posterior**.

## 11. Thực hành Python: posterior của chênh lệch và quyết định

Đoạn mã **tự chứa** dùng `numpy`, `pandas` và `scipy`, không cần dữ liệu nội bộ. Bài chỉ xây **mô hình phân tích với bảng tổng hợp**, còn trong thực tế cần kiểm tra log phân nhóm ở **grain user** trước khi tin các số đếm.

### 11.1. Tạo dữ liệu, prior và posterior giải tích

```python
import numpy as np
import pandas as pd
from scipy.stats import norm

ab = pd.DataFrame({
    "variant": ["A", "B"],
    "n_users": [1000, 1000],
    "successes": [100, 130],
}).set_index("variant")

assert set(ab.index) == {"A", "B"}
assert (ab["n_users"] > 0).all()
assert ab["successes"].between(
    0, ab["n_users"]
).all()

alpha0, beta0 = 1, 1  # Beta(1,1) độc lập cho A/B.

posterior = ab.assign(
    alpha=lambda d: alpha0 + d["successes"],
    beta=lambda d: beta0 + d["n_users"] - d["successes"],
)
posterior["mean_p"] = (
    posterior["alpha"]
    / (posterior["alpha"] + posterior["beta"])
)
posterior["variance_p"] = (
    posterior["alpha"] * posterior["beta"]
    / (
        (posterior["alpha"] + posterior["beta"])**2
        * (posterior["alpha"] + posterior["beta"] + 1)
    )
)

assert tuple(posterior.loc["A", ["alpha", "beta"]]) == (101, 901)
assert tuple(posterior.loc["B", ["alpha", "beta"]]) == (131, 871)

expected_delta = (
    posterior.loc["B", "mean_p"]
    - posterior.loc["A", "mean_p"]
)
variance_delta = posterior["variance_p"].sum()
sd_delta = np.sqrt(variance_delta)

assert np.isclose(expected_delta, 30/1002)
assert np.isclose(sd_delta, 0.01427, atol=0.0001)
print(posterior)
print({
    "posterior_mean_delta_pp": 100 * expected_delta,
    "posterior_sd_delta_pp": 100 * sd_delta,
})
```

**Tại sao dùng `assign` rồi tạo các cột riêng?** Việc giữ `alpha`, `beta` và các thống kê trong một bảng giúp kiểm tra xem **đã cộng đúng số thành công và thất bại** ở từng nhóm hay chưa, tránh nhầm success/failure.

### 11.2. Mô phỏng joint posterior và chênh lệch

```python
rng = np.random.default_rng(2026)
M = 200_000

a = posterior.loc["A"]
b = posterior.loc["B"]

# Độc lập do giả định prior và likelihood của mô hình này.
p_a_draw = rng.beta(a["alpha"], a["beta"], size=M)
p_b_draw = rng.beta(b["alpha"], b["beta"], size=M)
delta_draw = p_b_draw - p_a_draw

assert len(delta_draw) == M
assert np.all((-1 <= delta_draw) & (delta_draw <= 1))
assert abs(delta_draw.mean() - expected_delta) < 0.001
assert abs(delta_draw.std() - sd_delta) < 0.001

p_positive = float(np.mean(delta_draw > 0))
ci_equal_tailed = np.quantile(delta_draw, [0.025, 0.975])
posterior_median = float(np.median(delta_draw))

print({
    "posterior_mean_delta_pp": round(100*delta_draw.mean(), 3),
    "posterior_median_delta_pp": round(100*posterior_median, 3),
    "P_B_better": round(p_positive, 4),
    "ETI_95_percent_pp": tuple(
        round(100*v, 3) for v in ci_equal_tailed
    ),
})

# Kiểm tra dải hợp lý cho ví dụ, không ép số Monte Carlo cố định.
assert 0.96 < p_positive < 0.995
assert ci_equal_tailed[0] > -0.002
assert ci_equal_tailed[1] < 0.065
```

**Không nhớ cứng đầu mút ETI:** seed, số draw, thuật toán lấy mẫu và cách tính quantile có thể tạo khác biệt nhỏ. Kết quả quan trọng là **quy trình suy ra phân phối Δ đúng joint posterior**.

### 11.3. Chia posterior theo mốc 0, ROPE và ngưỡng kinh tế

```python
delta_min = 0.025  # +2,5 điểm phần trăm.
rope_low, rope_high = -0.005, 0.005

p_nonpositive = float(np.mean(delta_draw <= 0))
p_below_break_even_but_positive = float(
    np.mean((delta_draw > 0) & (delta_draw <= delta_min))
)
p_above_break_even = float(np.mean(delta_draw > delta_min))
p_in_rope = float(np.mean(
    (delta_draw >= rope_low) & (delta_draw <= rope_high)
))

assert np.isclose(
    p_nonpositive
    + p_below_break_even_but_positive
    + p_above_break_even,
    1.0,
)
assert 0.55 < p_above_break_even < 0.75

print({
    "P_delta_le_0": p_nonpositive,
    "P_0_lt_delta_le_2p5pp": p_below_break_even_but_positive,
    "P_delta_gt_2p5pp": p_above_break_even,
    "P_inside_ROPE_pm_0p5pp": p_in_rope,
})
```

Đọc bảng ba vùng trước khi ra quyết định: **mức cải thiện dương** không đồng nhất với **mức cải thiện đủ mang lại lợi ích ròng**.

### 11.4. Phân phối lợi ích ròng và expected regret

```python
eligible_month = 50_000
margin_per_extra_conversion = 200_000  # VND.
fixed_cost = 250_000_000                 # VND/tháng.

break_even_delta = (
    fixed_cost
    / (eligible_month * margin_per_extra_conversion)
)
assert np.isclose(break_even_delta, delta_min)

net_draw = (
    eligible_month * margin_per_extra_conversion
    * delta_draw - fixed_cost
)

expected_net_analytic = (
    eligible_month * margin_per_extra_conversion
    * expected_delta - fixed_cost
)

assert np.isclose(expected_net_analytic,
                  10_000_000_000*30/1002 - 250_000_000)
assert abs(net_draw.mean() - expected_net_analytic) < 2_000_000
assert np.mean(net_draw > 0) == p_above_break_even

# Regret nếu biết được V(delta) chính xác:
regret_deploy = np.maximum(-net_draw, 0.0)
regret_keep_a = np.maximum(net_draw, 0.0)

expected_regret_deploy = regret_deploy.mean()
expected_regret_keep_a = regret_keep_a.mean()

# EVPI theo hàm lợi ích đã định.
evpi = expected_regret_keep_a - max(net_draw.mean(), 0)

assert expected_regret_deploy >= 0
assert expected_regret_keep_a >= 0
assert evpi >= -1e-6
assert np.isclose(
    expected_regret_keep_a - expected_regret_deploy,
    net_draw.mean(),
    atol=1e-4,
)

print({
    "expected_net_vnd": expected_net_analytic,
    "P_net_positive": float(np.mean(net_draw > 0)),
    "regret_deploy_vnd": expected_regret_deploy,
    "regret_keep_a_vnd": expected_regret_keep_a,
    "EVPI_vnd": evpi,
})
```

**Phân biệt hai lớp số tiền:**

- `expected_net_analytic` là lợi ích ròng **kỳ vọng** nếu tác động từ thử nghiệm giữ nguyên và các giả định kinh tế đúng.
- `net_draw` là phân phối lợi ích ròng do **bất định về Δ**, chưa chứa ngẫu nhiên về **số người thật chuyển đổi tháng sau**, margin hoặc chi phí.

`EVPI` là một **giá trị thông tin lý tưởng** theo mô hình, không phải một khoản tiền chắc chắn thu được từ việc chạy thêm khảo sát.

### 11.5. Đánh giá prior sensitivity

```python
def summarize_prior(alpha0, beta0, rng, draws=100_000):
    # Dữ liệu A=100/1000, B=130/1000.
    a_alpha, a_beta = alpha0 + 100, beta0 + 900
    b_alpha, b_beta = alpha0 + 130, beta0 + 870

    pa = rng.beta(a_alpha, a_beta, size=draws)
    pb = rng.beta(b_alpha, b_beta, size=draws)
    d = pb - pa

    analytic_mean = (
        b_alpha/(b_alpha+b_beta)
        - a_alpha/(a_alpha+a_beta)
    )

    return {
        "prior": f"Beta({alpha0},{beta0})",
        "analytic_E_delta_pp": 100*analytic_mean,
        "P_delta_gt_0": float(np.mean(d > 0)),
        "P_delta_gt_2p5pp": float(np.mean(d > 0.025)),
        "ETI_low_pp": 100*np.quantile(d, 0.025),
        "ETI_high_pp": 100*np.quantile(d, 0.975),
    }

sensitivity = pd.DataFrame([
    summarize_prior(1, 1, rng),
    summarize_prior(10, 90, rng),
    summarize_prior(20, 180, rng),
])

assert np.isclose(
    sensitivity.loc[0, "analytic_E_delta_pp"],
    100*30/1002
)
assert np.isclose(
    sensitivity.loc[1, "analytic_E_delta_pp"],
    100*30/1100
)
assert np.isclose(
    sensitivity.loc[2, "analytic_E_delta_pp"],
    2.5
)

print(sensitivity.round(4))
```

Đây là **ba giả định prior khác nhau** cho **cùng dữ liệu**; không gộp draws giữa các prior thành một posterior rồi báo xác suất trung bình nếu không có **mô hình trọng số prior** được xác định rõ.

### 11.6. Posterior predictive cho hai nhóm tương lai độc lập

```python
future_n_per_arm = 1_000

# Dùng lại cùng draw pA,pB để bảo toàn mô hình posterior.
future_success_a = rng.binomial(
    future_n_per_arm, p_a_draw
)
future_success_b = rng.binomial(
    future_n_per_arm, p_b_draw
)

future_observed_diff = (
    future_success_b/future_n_per_arm
    - future_success_a/future_n_per_arm
)

print({
    "P_true_effect_positive": p_positive,
    "P_future_arm_B_more_successes": float(
        np.mean(future_success_b > future_success_a)
    ),
    "predictive_ETI_95_pp": tuple(
        100*v for v in np.quantile(
            future_observed_diff, [0.025, 0.975]
        )
    ),
})
```

Kết quả `P_future_arm_B_more_successes` **không nhất thiết bằng** `P_true_effect_positive`, vì đợt mới có thêm nhiễu kết quả ở từng người. Mô hình này giả định **hai cohort tương lai độc lập** cùng quy mô và không thay đổi cơ cấu. Không dùng nó như dự báo đầy đủ lợi nhuận rollout 50.000 người.

### 11.7. Vẽ phân phối chênh lệch

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(9, 4))
ax.hist(
    100*delta_draw, bins=80, density=True,
    alpha=0.6, label="Posterior Δ = pB − pA"
)
ax.axvline(0, linestyle="--", label="Không hiệu ứng")
ax.axvline(
    100*delta_min, linestyle=":",
    label="Ngưỡng hòa vốn +2,5 pp"
)
ax.axvline(
    100*expected_delta, linestyle="-",
    label="Posterior mean"
)
ax.set(
    xlabel="Chênh lệch xác suất đặt thuê B − A (điểm phần trăm)",
    ylabel="Mật độ hậu nghiệm",
    title="Posterior của tác động tuyệt đối (dữ liệu giả định)"
)
ax.legend()
plt.tight_layout()
plt.show()
```

Đồ thị cho thấy ba mốc quan trọng: **0**, **ngưỡng có ý nghĩa thực tế** và **posterior mean**. Không làm biểu đồ chỉ tô phần `\Delta>0` rồi giấu phần chưa đạt hòa vốn.

## 12. Thực hành R: tính cùng hậu nghiệm và quyết định

Ví dụ dưới dùng **base R**, có thể chạy độc lập. R và NumPy thường sử dụng **bộ sinh số ngẫu nhiên khác nhau** nên cùng seed không bảo đảm từng draw giống nhau; so sánh thống kê tổng hợp và công thức.

### 12.1. Cập nhật Beta và kiểm tra mean/variance

```r
n_a <- 1000L
n_b <- 1000L
s_a <- 100L
s_b <- 130L
alpha0 <- 1
beta0 <- 1

aa <- alpha0 + s_a
ba <- beta0 + n_a - s_a
ab <- alpha0 + s_b
bb <- beta0 + n_b - s_b

beta_var <- function(alpha, beta) {
  alpha*beta/((alpha+beta)^2*(alpha+beta+1))
}

expected_pa <- aa/(aa+ba)
expected_pb <- ab/(ab+bb)
expected_delta <- expected_pb - expected_pa
sd_delta <- sqrt(
  beta_var(aa,ba) + beta_var(ab,bb)
)

stopifnot(
  aa == 101, ba == 901,
  ab == 131, bb == 871,
  isTRUE(all.equal(expected_delta,30/1002)),
  abs(sd_delta-0.01427) < 1e-4
)

print(list(
  posterior_A=c(aa,ba),
  posterior_B=c(ab,bb),
  E_delta_pp=100*expected_delta,
  SD_delta_pp=100*sd_delta
))
```

### 12.2. Mô phỏng phân phối hiệu ứng và credible interval

```r
set.seed(2026)
M <- 200000L

pa_draw <- rbeta(M, aa, ba)
pb_draw <- rbeta(M, ab, bb)
delta_draw <- pb_draw-pa_draw

delta_min <- 0.025
prob_positive <- mean(delta_draw > 0)
prob_break_even <- mean(delta_draw > delta_min)
eti <- quantile(delta_draw,c(0.025,0.975))

stopifnot(
  length(delta_draw)==M,
  abs(mean(delta_draw)-expected_delta) < 0.001,
  prob_positive > 0.96, prob_positive < 0.995,
  prob_break_even > 0.55, prob_break_even < 0.75
)

print(list(
  E_delta_pp=100*mean(delta_draw),
  median_delta_pp=100*median(delta_draw),
  P_B_better=prob_positive,
  P_delta_above_2p5pp=prob_break_even,
  ETI_95_pp=100*eti
))
```

### 12.3. Lợi ích kỳ vọng và expected regret

```r
eligible_month <- 50000
margin <- 200000
fixed_cost <- 250000000

break_even <- fixed_cost/(eligible_month*margin)
net_draw <- eligible_month*margin*delta_draw-fixed_cost
expected_net <- eligible_month*margin*expected_delta-fixed_cost

regret_deploy <- pmax(-net_draw,0)
regret_keep <- pmax(net_draw,0)
evpi <- mean(regret_keep)-max(mean(net_draw),0)

stopifnot(
  isTRUE(all.equal(break_even,0.025)),
  abs(expected_net-(1e10*30/1002-2.5e8)) < 1,
  abs(mean(net_draw)-expected_net) < 2000000,
  mean(net_draw>0)==prob_break_even,
  evpi >= -1e-6
)

print(list(
  break_even_pp=100*break_even,
  expected_net_vnd=expected_net,
  P_net_positive=mean(net_draw>0),
  regret_deploy_vnd=mean(regret_deploy),
  regret_keep_vnd=mean(regret_keep),
  EVPI_vnd=evpi
))
```

### 12.4. Độ nhạy của posterior theo prior

```r
prior_sensitivity <- function(a0,b0,B=100000L) {
  aa <- a0+100; ba <- b0+900
  ab <- a0+130; bb <- b0+870
  d <- rbeta(B,ab,bb)-rbeta(B,aa,ba)
  c(
    E_delta=(ab/(ab+bb)-aa/(aa+ba)),
    P_positive=mean(d>0),
    P_break_even=mean(d>0.025),
    ETI_low=unname(quantile(d,0.025)),
    ETI_high=unname(quantile(d,0.975))
  )
}

priors <- rbind(
  Beta_1_1=prior_sensitivity(1,1),
  Beta_10_90=prior_sensitivity(10,90),
  Beta_20_180=prior_sensitivity(20,180)
)

stopifnot(
  isTRUE(all.equal(priors["Beta_1_1","E_delta"],30/1002)),
  isTRUE(all.equal(priors["Beta_10_90","E_delta"],30/1100)),
  isTRUE(all.equal(priors["Beta_20_180","E_delta"],0.025))
)

print(round(priors,4))
```

**Không dùng `rbind` của các posterior đã mô phỏng từ ba prior để tạo một “posterior tổng hợp”**, bởi đó là ba **mô hình giả định khác nhau** chứ không phải ba nhóm dữ liệu độc lập.

### 12.5. Posterior predictive cho một đợt A/B mới

```r
future_n <- 1000L

future_a <- rbinom(M, size=future_n, prob=pa_draw)
future_b <- rbinom(M, size=future_n, prob=pb_draw)
future_delta <- future_b/future_n-future_a/future_n

print(list(
  P_true_delta_positive=prob_positive,
  P_future_B_observed_higher=mean(future_b>future_a),
  predictive_ETI=quantile(future_delta,c(0.025,0.975))
))
```

Mẫu `future_a` và `future_b` bổ sung biến động của **kết quả trong cohort mới**. Không đọc khoảng predictive như credible interval của chính tham số `\Delta`.

## 13. Đánh giá độ tin cậy của kết luận trước khi báo Prime/điều hành

### 13.1. Các lỗi dữ liệu có thể làm posterior nhìn “tự tin” sai

| Vấn đề | Hậu quả | Kiểm tra |
|---|---|---|
| Một user có nhiều dòng phiên | Tăng mẫu số ảo; coi quan sát phụ thuộc là độc lập | Một dòng/user; `user_id` duy nhất, booking được tổng hợp đúng. |
| Outcome 7 ngày chưa trưởng thành | Người đến muộn bị gán 0 và làm sai tỷ lệ | Chỉ dùng cohort đã đủ 7 ngày và ingestion lag. |
| Đơn hủy vẫn được đếm là booking hợp lệ | Tử số cao giả | Định nghĩa trạng thái đặt thuê/hoàn/hủy và audit log. |
| Một số người không thể thấy B dù được gán B | Sai diễn giải nếu tự bỏ khỏi B | Phân tích ITT theo nhóm được gán; xem thêm compliance. |
| SRM hoặc lỗi phân nhóm | Nhóm A/B không còn tương đương theo thiết kế | Kiểm tra sample ratio mismatch và log randomization. |
| Conversion thay đổi theo kênh/khu vực | Mô hình chung bỏ qua dị biệt | Phân khúc, posterior predictive check, mô hình phân cấp. |
| Gộp hai nhóm với prior/data không độc lập rồi vẫn lấy mẫu riêng | Đánh giá sai variance của `\Delta` | Rút cặp từ joint posterior, không tự phá covariance. |
| Mẫu chọn thuận tiện/thiếu population | Posterior tự tin về quần thể sai | Xác định frame/population, điều chỉnh thiết kế khi phù hợp. |
| Nhiều lần nhìn kết quả rồi chọn thời điểm đẹp | Quyết định có thể bị lệch bởi quy trình chọn lọc | Chốt quy tắc dừng, chi phí quan sát, utility và giám sát từ trước. |

### 13.2. Hiệu chỉnh lỗi outcome là phân tích riêng, không phải “prior sensitivity”

Giả sử kiểm toán có **bằng chứng thật** rằng **10 người B bị đếm nhầm** là chuyển đổi do booking đã hủy. Khi đó dữ liệu hợp lệ mới là:

\[
s_B=120,\quad n_B=1000,
\quad p_B\mid D_{\mathrm{corrected}}
\sim\operatorname{Beta}(121,881).
\]

Với A giữ nguyên `Beta(101,901)`:

\[
E[\Delta\mid D_{\mathrm{corrected}}]
=\frac{121-101}{1002}
=\frac{20}{1002}
\approx\mathbf{+1{,}996\text{ pp}}.
\]

Nó **thấp hơn ngưỡng hòa vốn +2,5 pp** của ví dụ. Đó là **một kịch bản sửa số liệu đã có bằng chứng**, **không phải dữ liệu bổ sung** để cộng vào A/B ban đầu và cũng không phải lý do tự đổi outcome nhằm có kết luận mong muốn.

Nếu chưa có log xác minh, chỉ được trình bày đây là **scenario analysis** và không ghi đè tử số 130 của dữ liệu gốc.

### 13.3. Bayes factor và `P(\Delta>0)` không đồng nghĩa

`P(\Delta>0\mid D)` là xác suất posterior của **một vùng tham số** dưới prior liên tục. Nó **không tự là Bayes factor** so sánh:

\[
H_0:\Delta=0
\quad\text{và}\quad
H_1:\Delta\ne0.
\]

Với hai prior Beta liên tục độc lập, điểm chính xác `\Delta=0` có **xác suất prior bằng 0**, nên posterior probability của một **point-null** cũng bằng 0 trong mô hình liên tục đó. Muốn so xác suất mô hình `H_0` và `H_1`, phải định nghĩa **prior mass cho từng mô hình**, mô hình/likelihood tương ứng và tính **marginal likelihood/Bayes factor** phù hợp.

Đừng viết “`P(\Delta>0)=98\%` nên H0 đúng 2%” trong một kiểm định point-null không được mô hình hóa.

### 13.4. Thử nghiệm Bayes có được nhìn dữ liệu liên tục không?

Một posterior có thể được **cập nhật khi dữ liệu mới đến**, miễn cơ chế mô hình hóa và điều kiện thu thập phù hợp. Nhưng điều đó **không bảo đảm mọi quy tắc dừng/triển khai có rủi ro tốt**, đặc biệt nếu:

- Nhiều biến thể và metric được thử rồi chỉ giữ kết quả thuận lợi.
- Quy tắc dừng hoặc prior bị sửa sau khi xem dữ liệu.
- Cửa sổ outcome chưa đủ trưởng thành.
- Có sự thay đổi phân phối người dùng/seasonality theo thời gian.
- Quyết định liên tục có chi phí và guardrails chưa tính.

Nếu hệ thống muốn chạy Bayesian sequential testing, cần chốt **prior, likelihood, hướng lợi ích, ngưỡng hành động, guardrail, chi phí và quy tắc theo dõi**; đánh giá đặc tính vận hành bằng mô phỏng theo các kịch bản thực tế. Đừng thay “peeking luôn an toàn” cho một kế hoạch thiết kế thí nghiệm nghiêm túc.

## 14. Cách viết một báo cáo Bayes có thể ra quyết định

Một báo cáo không nên chỉ in hình posterior và viết “B thắng”. Có thể dùng cấu trúc sau.

### 14.1. Câu hỏi và mô hình

> “Chúng tôi so sánh biểu mẫu thuê A và B trên 1.000 người dùng được phân nhóm mỗi nhánh. Outcome chính là có ít nhất một đặt thuê hợp lệ trong bảy ngày kể từ lúc phân nhóm. Mỗi người đóng góp một outcome 0/1; dữ liệu giả định đã đủ cửa sổ. Mô hình Beta–Binomial dùng prior độc lập `Beta(1,1)` cho xác suất thành công của từng nhánh.”

### 14.2. Hiệu ứng và mức bất định

> “Tỷ lệ quan sát là 100/1.000 = 10% ở A và 130/1.000 = 13% ở B. Posterior tương ứng là `Beta(101,901)` và `Beta(131,871)`. Posterior mean của chênh lệch B−A khoảng **+2,994 điểm phần trăm**; credible interval ETI 95% xấp xỉ **+0,2 đến +5,8 pp**. Xác suất posterior `P(\Delta>0\mid D)` khoảng **98%** dưới mô hình đã nêu.”

### 14.3. Ý nghĩa kinh tế

> “Theo các giả định kinh tế 50.000 người/tháng, margin 200.000 VND trên chuyển đổi bổ sung và chi phí cố định 250 triệu VND, ngưỡng hòa vốn là **+2,5 pp**. Xác suất posterior vượt ngưỡng này chỉ khoảng **64%**, thấp hơn xác suất hiệu ứng dương. Lợi ích kỳ vọng theo mô hình cố định khoảng **+49,4 triệu VND/tháng**, nhưng có rủi ro không đạt hòa vốn và chưa tính guardrails hoặc biến động tương lai.”

### 14.4. Giới hạn và bước tiếp theo

> “Kết quả phụ thuộc prior, likelihood và điều kiện thử nghiệm; cần đối soát booking/hủy, SRM, dữ liệu đến muộn, khác biệt phân khúc và khả năng mở rộng sang toàn bộ population. Đề nghị đánh giá guardrails, thử độ nhạy theo prior và chi phí rồi chọn rollout có kiểm soát hoặc thu thập thêm dữ liệu dựa trên chính sách rủi ro.”

**Thông điệp chính:** Bayes giúp biểu diễn **sự bất định về tác động và giá trị quyết định**, không thay thế thiết kế thực nghiệm, kiểm tra chất lượng dữ liệu hoặc trách nhiệm chọn ngưỡng kinh tế.

## 15. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Hướng sửa |
|---|---|---|
| Lấy `p_B-p_A=3\%` rồi gọi là +3% tương đối | 13%−10%=**3 điểm phần trăm**, không phải 3% tương đối | Báo **+3 pp**, tương đương **+30% tương đối**. |
| So chồng lấp CI của A và B thay vì tính CI của `\Delta` | Không đại diện cho phân phối của hiệu | Tạo draw cặp rồi trừ, tính CI trực tiếp của `\Delta`. |
| Dùng prior đều rồi gọi là hoàn toàn không giả định | Prior vẫn ảnh hưởng posterior | Ghi prior và sensitivity analysis. |
| Gọi posterior mean 2,994 pp là xác suất B thắng | Trộn kỳ vọng hiệu ứng với xác suất biến cố | Báo `E[\Delta]` và `P(\Delta>0)` riêng. |
| Gọi `P(\Delta>0)=98\%` là xác suất ROI dương 98% | Ngưỡng hòa vốn là +2,5 pp, không phải 0 | Tính `P(\Delta>0{,}025)` và mô hình lợi ích. |
| Gọi credible interval là confidence interval theo cách diễn giải lặp lại | Hai thủ tục có cách diễn giải khác nhau | Ghi rõ **credible interval**, prior/model và mức posterior mass. |
| Tính CI của RR bằng trừ hai phân vị xác suất | RR là tỷ số; biến đổi phi tuyến | Tính RR **trong từng posterior draw**, rồi lấy phân vị RR. |
| Dùng `E[p_B]/E[p_A]` như `E[p_B/p_A]` | Kỳ vọng của tỷ số không nói chung bằng tỷ số kỳ vọng | Tính ratio từ từng draw nếu cần posterior của RR. |
| Tự ghép hai posterior độc lập khi mô hình có phụ thuộc | Làm mất hiệp phương sai và sai uncertainty của `\Delta` | Dùng joint posterior draws theo đúng chỉ số. |
| Đếm nhiều phiên như các Bernoulli độc lập dù random theo user | Sai grain, sai độ bất định và estimand | Tổng hợp outcome theo user hoặc dùng mô hình cụm phù hợp. |
| Cho booking chưa đủ 7 ngày bằng 0 | Thiên lệch tỷ lệ chuyển đổi | Chỉ phân tích cohort đủ trưởng thành hoặc mô hình censoring. |
| Không kiểm tra hủy/hoàn | Tử số outcome sai | Chốt data contract và audit. |
| Chỉ báo prior cho kết quả đẹp nhất | Cherry-picking mô hình | Báo các prior có cơ sở, kết luận nhạy/không nhạy. |
| Gọi posterior predictive là posterior parameter | Lẫn biến động người mới với bất định tham số | Báo phân phối `\Delta` và phân phối outcome tương lai riêng. |
| Tăng số Monte Carlo draw rồi tưởng đã có thêm người dùng | Không tăng thông tin dữ liệu gốc | Tách **sai số Monte Carlo** khỏi **bất định thống kê**. |
| Gọi lợi ích ròng quy đổi từ CI là dự báo tài chính đầy đủ | Chưa mô hình hóa chi phí, lượng người, drift | Ghi đây là kịch bản có điều kiện, bổ sung nguồn bất định. |
| Gọi posterior sign probability là Bayes factor | Hai khái niệm khác nhau | Xác định mô hình point-null, prior odds và evidence nếu cần BF. |
| Quyết định chỉ bằng threshold xác suất, không có loss/guardrails | Không phản ánh chi phí sai lầm và an toàn | Định nghĩa utility/loss và kiểm tra guardrails. |

## 16. Bài tập tự luyện

Các bài **1–9** dùng thử nghiệm giả định **A: 100/1.000**, **B: 130/1.000**, với prior độc lập `Beta(1,1)`. Các tình huống sửa dữ liệu hoặc đổi prior được ghi rõ và **không được cộng gộp** vào mẫu gốc.

### Bài 1 — Posterior Beta–Binomial

Với `p_A,p_B` có prior độc lập `Beta(1,1)`, hãy tính posterior của A và B từ `s_A=100`, `s_B=130`, `n_A=n_B=1000`. Tại sao cộng `1` vào số thành công và `1` vào số không thành công?

### Bài 2 — Effect size và posterior mean

Tính chênh lệch tỷ lệ quan sát `\hat p_B-\hat p_A` theo điểm phần trăm và posterior mean `E[\Delta\mid D]`. Tại sao hai kết quả gần nhau nhưng không hoàn toàn bằng nhau?

### Bài 3 — Phân phối của hiệu ứng

Một người đề xuất “Lấy trung bình khoảng credible của A trừ trung bình khoảng credible của B để xây CI chênh lệch.” Vì sao quy trình đó không đúng? Hãy viết pseudocode lấy mẫu posterior của `\Delta=p_B-p_A`.

### Bài 4 — Xác suất vượt hai ngưỡng

Giả sử mô phỏng cho `P(\Delta>0)\approx98\%` và `P(\Delta>0{,}025)\approx64\%`. Khoảng bao nhiêu phần trăm posterior nằm ở `0<\Delta\le0{,}025`? Điều này gợi ý gì về câu “B có khả năng tốt hơn nên chắc đáng triển khai”?

### Bài 5 — Xác định ngưỡng hòa vốn

Với 50.000 người/tháng, lãi thêm 200.000 VND trên mỗi người chuyển đổi tăng thêm và chi phí cố định 250 triệu VND, hãy tính `\delta_{\min}`. Dùng posterior mean `30/1002` để tính lợi ích ròng kỳ vọng. Đây có phải lợi nhuận **chắc chắn** tháng tới không?

### Bài 6 — Xác suất và expected utility

Giả sử xác suất hậu nghiệm vượt hòa vốn chỉ 64%, nhưng lợi ích ròng kỳ vọng dương 49,4 triệu. Một doanh nghiệp trung lập rủi ro dùng hàm utility tuyến tính có thể nghiêng về phương án nào? Vì sao một doanh nghiệp rất ngại rủi ro có thể quyết định khác?

### Bài 7 — Prior sensitivity

Thay prior mỗi nhóm bằng `Beta(10,90)`. Tính hậu nghiệm A và B cùng posterior mean `E[\Delta]`. Sau đó thay bằng `Beta(20,180)` và làm tương tự. Tại sao không nên chỉ báo posterior từ prior làm xác suất vượt ngưỡng đẹp nhất?

### Bài 8 — Độc lập hậu nghiệm

Giả sử hai phương án thuộc cùng một mô hình phân cấp với hyperparameter chung. Có được lấy `p_A` và `p_B` từ hai marginal posterior một cách độc lập rồi tính `\Delta` không? Hãy viết công thức phương sai của hiệu có xét covariance.

### Bài 9 — Credible interval và predictive interval

Giải thích khác nhau giữa:

1. `P(p_B>p_A\mid D)`.
2. `P(Y_B>Y_A\mid D)` cho hai nhóm **1.000 người mới mỗi nhóm**.
3. ETI 95% cho tham số `\Delta`.

Vì sao các đại lượng này không nhất thiết cho cùng kết luận?

### Bài 10 — Sửa outcome có bằng chứng

Nếu 10 booking của B được xác minh không hợp lệ và phải loại khỏi tử số, posterior của B trở thành gì với prior `Beta(1,1)`? Posterior mean chênh lệch mới bằng bao nhiêu pp? Có được âm thầm thay số gốc trong báo cáo mà không ghi lý do không?

### Bài 11 — Posterior RR

Hãy viết công thức cho **risk ratio** `RR=p_B/p_A` và relative lift `RR-1`. Khi có posterior draws `p_A^{(m)},p_B^{(m)}`, làm sao tạo credible interval cho RR? Vì sao `E[p_B/p_A]` không nói chung bằng `E[p_B]/E[p_A]`?

### Bài 12 — Kết luận cho ban điều hành

Viết sáu câu gồm: (i) số liệu A/B và định nghĩa outcome; (ii) posterior mean của effect; (iii) credible interval và `P(\Delta>0)`; (iv) xác suất vượt ngưỡng +2,5 pp; (v) lợi ích kỳ vọng/giả định; (vi) guardrails và bước tiếp theo. Không dùng câu “B chắc chắn thắng” hoặc “98% cơ hội sinh lời”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1.** Posterior A `Beta(1+100,1+900)=\mathbf{Beta(101,901)}`; B `Beta(1+130,1+870)=\mathbf{Beta(131,871)}`. Vì prior Beta cập nhật theo likelihood Binomial: tham số thứ nhất cộng thành công, tham số thứ hai cộng thất bại. Hai “1” là **tham số prior**, không phải hai người dùng quan sát thật.

**Bài 2.** Chênh lệch quan sát `13\%-10\%=+3\text{ pp}`. Posterior mean `131/1002-101/1002=30/1002\approx0{,}02994`, tức **+2,994 pp**. Chúng hơi khác vì prior Beta(1,1) đóng góp vào hậu nghiệm.

**Bài 3.** Khoảng marginal của A/B không mang trực tiếp phân phối của hiệu; quy tắc cộng/trừ các đầu mút không cho ETI đúng và có thể bỏ qua covariance. Đúng: rút **từng cặp** `(p_A^{(m)},p_B^{(m)})` từ joint posterior, tính `\Delta^{(m)}=p_B^{(m)}-p_A^{(m)}`, rồi lấy quantile 2,5%/97,5% của dãy Δ.

**Bài 4.** `P(0<\Delta\le0{,}025)\approx98\%-64\%=\mathbf{34\%}`. Một xác suất cao cho hiệu ứng dương **không** là xác suất cao tương đương để vượt chi phí hòa vốn.

**Bài 5.** `\delta_{\min}=250.000.000/(50.000\times200.000)=0{,}025`, tức **+2,5 pp**. Kỳ vọng lợi ích ròng `50.000\times200.000\times(30/1002)-250.000.000\approx\mathbf{+49{,}4\text{ triệu VND}}`. Chỉ là kỳ vọng dưới các giả định, **không phải lợi nhuận đã chắc chắn thực hiện**.

**Bài 6.** Nếu expected net dương và utility tuyến tính, doanh nghiệp **trung lập rủi ro** có thể chọn B. Doanh nghiệp ngại rủi ro có thể ưu tiên thử nghiệm thêm/rollout từng phần vì còn xác suất đáng kể không đạt hòa vốn, giới hạn dòng tiền hoặc guardrails chưa biết. Quyết định phụ thuộc hàm utility và ràng buộc cụ thể.

**Bài 7.** Với `Beta(10,90)`: A `Beta(110,990)` và B `Beta(140,960)`; `E[\Delta]=140/1100-110/1100=30/1100\approx\mathbf{+2{,}727\text{ pp}}`. Với `Beta(20,180)`: A `Beta(120,1080)` và B `Beta(150,1050)`; `E[\Delta]=30/1200=+2{,}5\text{ pp}`. Chọn prior cần lý do trước khi xem kết quả; báo sensitivity thay vì cherry-pick.

**Bài 8.** **Không** mặc định độc lập nếu dùng hyperparameter chung. Cần rút **joint posterior draws**. Công thức `Var(\Delta)=Var(p_B)+Var(p_A)-2Cov(p_A,p_B)` (tất cả có điều kiện trên dữ liệu), không được bỏ covariance khi khác 0.

**Bài 9.** (1) Xác suất **tham số B tốt hơn A**. (2) Xác suất **mẫu tương lai có số thành công B lớn hơn** với cả nhiễu Binomial mới. (3) Khoảng chứa 95% **khối lượng hậu nghiệm của tham số Δ** theo prior/model. Chúng đánh giá **các đại lượng và nguồn bất định khác nhau**.

**Bài 10.** Nếu B hợp lệ có 120 thành công/880 thất bại, posterior B `Beta(121,881)`. Posterior mean chênh `121/1002-101/1002=20/1002\approx\mathbf{+1{,}996\text{ pp}}`, thấp hơn hòa vốn. Phải có bằng chứng, lịch sử hiệu chỉnh và báo quy tắc; không thay dữ liệu âm thầm.

**Bài 11.** `RR=p_B/p_A`, relative lift `RR-1`. Từ mỗi cặp draw, tính `RR^{(m)}=p_B^{(m)}/p_A^{(m)}` rồi lấy phân vị. Vì phép chia phi tuyến, `E[p_B/p_A]\ne E[p_B]/E[p_A]` nói chung; đặc biệt khi `p_A` gần 0, posterior RR có thể có đuôi dài.

**Bài 12.** Ví dụ: “Trên 1.000 người dùng mỗi nhánh, A có 100 và B có 130 người đặt thuê hợp lệ trong 7 ngày. Với prior độc lập Beta(1,1), posterior mean của B−A là **+2,994 pp**. ETI 95% xấp xỉ **[+0,2;+5,8] pp**, và xác suất hậu nghiệm B tốt hơn A khoảng **98%**. Nhưng xác suất vượt ngưỡng hòa vốn **+2,5 pp** chỉ khoảng **64%**. Kỳ vọng lợi ích ròng theo mô hình kinh tế cố định khoảng **+49,4 triệu VND/tháng**, không phải lợi nhuận chắc chắn. Cần kiểm tra guardrails, tính đại diện và độ nhạy prior/dữ liệu trước khi quyết định rollout.”

</details>

## Checklist trước khi báo cáo Bayesian A/B

- [ ] Đã định nghĩa rõ **population, randomization unit, analysis grain, outcome và cửa sổ đo**.
- [ ] Xác định **estimand `\Delta`, chiều có lợi và đơn vị pp**, không trộn pp với phần trăm tương đối.
- [ ] Ghi **likelihood, prior, posterior** và nguồn prior.
- [ ] Kiểm tra số thành công/thất bại trong từng nhóm; không nhầm người dùng với phiên/sự kiện.
- [ ] Tạo phân phối hiệu ứng từ **joint posterior draws**; không suy từ việc CI marginal A/B chồng lấp.
- [ ] Báo **posterior mean/median, ETI hoặc HDI có nhãn đúng, `P(\Delta>0)`**.
- [ ] Nếu có ngưỡng kinh tế, báo riêng **`P(\Delta>\delta_{\min})`** và phương pháp chọn ngưỡng.
- [ ] Phân biệt **parameter posterior**, **posterior predictive** và **lợi ích kinh tế có điều kiện**.
- [ ] Kiểm tra **prior sensitivity, chất lượng outcome, dữ liệu đến muộn, SRM, phân khúc**.
- [ ] Nếu mô hình có phụ thuộc/cụm, mô phỏng từ đúng **joint posterior**, không phá tương quan.
- [ ] Khi dùng MCMC, kiểm tra **hội tụ, ESS, divergences và Monte Carlo error**.
- [ ] Xác định **utility/loss, guardrails và mức rủi ro chấp nhận**, không chỉ dùng xác suất B tốt hơn.
- [ ] Ghi rõ **những gì chưa có dữ liệu**, không tự đánh dấu guardrail an toàn.
- [ ] Không gọi posterior sign probability là **Bayes factor** hay xác suất point-null sai.
- [ ] Không coi kết quả của một population lịch sử là bảo đảm cho rollout tương lai.

## Ghi nhớ

**So sánh hai phương án bằng Bayes là so sánh cả phân phối của tác động, không chỉ hai tỷ lệ quan sát.** Với dữ liệu giả định **A=100/1.000**, **B=130/1.000** và prior độc lập `Beta(1,1)`, posterior của hai tỷ lệ là `Beta(101,901)` và `Beta(131,871)`. Rút từng cặp tham số rồi tính `\Delta=p_B-p_A` cho **posterior mean khoảng +2,994 điểm phần trăm**, **credible interval 95% xấp xỉ +0,2 đến +5,8 pp** và **`P(\Delta>0)\approx98\%`**. Tuy nhiên, xác suất vượt **ngưỡng hòa vốn +2,5 pp chỉ khoảng 64%**, nên “B nhiều khả năng tốt hơn” **không đồng nghĩa** “B chắc chắn đáng triển khai”. Hãy kiểm tra prior, dữ liệu, mô hình và quần thể, kết hợp phân phối hậu nghiệm với **lợi ích, tổn thất, guardrails và bất định thực tế** trước khi đưa ra khuyến nghị trong **DATA_ANALYTICS**.
