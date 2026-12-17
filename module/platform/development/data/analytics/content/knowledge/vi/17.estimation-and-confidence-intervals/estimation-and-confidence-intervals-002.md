# Hiểu ý nghĩa và giới hạn diễn giải confidence interval

> **Nguyên tắc:** Khoảng tin cậy (*confidence interval*, viết tắt **CI**) thể hiện **độ bất định của một ước lượng dưới một quy trình lấy mẫu và một tập giả định cụ thể**. Với cách diễn giải tần suất (*frequentist*), “CI 95%” không có nghĩa là sau khi tính khoảng, tham số quần thể có xác suất 95% nằm trong khoảng ấy. Nó có nghĩa là **phương pháp tạo khoảng có mức bao phủ 95% qua nhiều lần lấy mẫu lặp lại**, nếu giả định của phương pháp phù hợp.

Trong chương **Ước lượng và khoảng tin cậy** thuộc module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. CI giúp chuyển cách báo cáo từ “ước lượng của tôi là một con số” sang “dữ liệu hỗ trợ một **khoảng giá trị có độ bất định**”, nhưng CI không tự sửa được dữ liệu sai, chọn mẫu lệch hay giả định mô hình không phù hợp.

**Sau bài học, bạn có thể:**

1. Phân biệt **ước lượng điểm**, **tham số quần thể**, **standard error (SE)**, **CI**, **khoảng dự đoán** và **khoảng tin cậy Bayesian**.
2. Diễn giải đúng ý nghĩa **mức tin cậy 95%** theo cách tiếp cận tần suất, tránh những câu nói sai thường gặp.
3. Tính CI cho **trung bình**, **tỷ lệ nhị phân** và **chênh lệch hai tỷ lệ** bằng các phương pháp đã nêu rõ.
4. Giải thích vì sao CI rộng/hẹp, vì sao CI có thể thay đổi theo cách chọn mẫu hoặc phương pháp.
5. Kiểm tra các giới hạn do cỡ mẫu, cụm phụ thuộc, giá trị thiếu, chọn mẫu, dừng sớm và thử nhiều giả thuyết.
6. Trình bày **ước lượng, CI, kích thước mẫu, giả định và ngưỡng ra quyết định kinh doanh** trong một báo cáo dễ hiểu.

## 1. Câu hỏi kinh doanh cần một khoảng, không chỉ một điểm

Giả sử một nền tảng cho thuê muốn biết **thời gian xác nhận đặt chỗ trung bình** của toàn bộ đơn hợp lệ trong một giai đoạn, để quyết định có cần cải thiện vận hành không.

Nếu một mẫu chỉ ra trung bình **10 phút**, riêng số 10 chưa trả lời:

- Đây là số trung bình của **mười** đặt chỗ hay **một triệu** đặt chỗ?
- Mẫu có được chọn từ **toàn bộ** đơn đủ điều kiện hay chỉ đơn hoàn tất nhanh?
- Người dùng và đơn có độc lập không, hay nhiều đơn thuộc cùng một chủ nhà?
- Độ phân tán của thời gian xử lý là bao nhiêu?
- Với phương pháp lấy mẫu đã chọn, trung bình quần thể có thể được ước lượng **chính xác tới mức nào**?
- Nếu mục tiêu là “thời gian trung bình thấp hơn 12 phút”, dữ liệu đã đủ hỗ trợ quyết định hay chưa?

Để suy luận có ý nghĩa, trước hết phải xác định:

| Thành phần | Định nghĩa cho ví dụ |
|---|---|
| **Quần thể mục tiêu** | Tất cả đặt chỗ hợp lệ trong kỳ, theo chính sách ghi nhận đã duyệt. |
| **Đơn vị quan sát** | Một `booking_id`, không phải một dòng sự kiện/log. |
| **Biến kết quả** | `confirmation_minutes` — số phút từ mốc bắt đầu đến lúc xác nhận. |
| **Tham số muốn biết** | `\mu` — trung bình thời gian xác nhận của quần thể mục tiêu. |
| **Ước lượng điểm** | `\bar{x}` — trung bình từ mẫu đã thu thập. |
| **Độ bất định** | Sai số chuẩn của ước lượng và CI được xây theo thiết kế mẫu. |
| **Điều kiện suy luận minh họa** | Mẫu độc lập, cùng phân phối, không bị chọn lọc hoặc thiếu dữ liệu có hệ thống; các giả định bổ sung tùy phương pháp. |

**Dữ liệu giả định để học** trong bài này không phải kết quả thực tế của bất kỳ doanh nghiệp nào. Bài còn có ví dụ **tỷ lệ chuyển đổi** và **A/B** riêng biệt; không cộng các bộ dữ liệu độc lập đó vào cùng một mẫu.

## 2. Ước lượng điểm, tham số và phân phối lấy mẫu

Một **tham số** như trung bình quần thể `\mu` là đại lượng ta muốn biết. Một **ước lượng** như `\bar{X}` là công thức được áp dụng lên mẫu; **ước lượng điểm** `\bar{x}` là giá trị cụ thể sau khi quan sát một mẫu.

Nếu lặp lại cách chọn mẫu nhiều lần, ta có thể nhận các trung bình mẫu khác nhau:

```text
Quần thể mục tiêu (trung bình thật mu chưa biết)
        |
        +--> Mẫu 1  --> mean_1 --> CI_1
        +--> Mẫu 2  --> mean_2 --> CI_2
        +--> Mẫu 3  --> mean_3 --> CI_3
        ...
        +--> Mẫu K  --> mean_K --> CI_K
```

**Phân phối lấy mẫu** (*sampling distribution*) mô tả những kết quả ước lượng có thể xuất hiện khi lặp quy trình lấy mẫu; **standard error (SE)** là độ lệch chuẩn của phân phối đó, hoặc ước lượng của độ lệch chuẩn ấy trong thực hành.

Với `X_1,\ldots,X_n` độc lập, cùng phân phối, có phương sai hữu hạn `\sigma^2`:

\[
\operatorname{Var}(\bar X)=\frac{\sigma^2}{n},
\qquad
\operatorname{SE}(\bar X)=\frac{\sigma}{\sqrt n}.
\]

Khi `\sigma` chưa biết, thường ước lượng `SE` của trung bình bằng:

\[
\widehat{\operatorname{SE}}(\bar x)=\frac{s}{\sqrt n},
\]

trong đó `s` là độ lệch chuẩn mẫu theo mẫu số `n-1`.

**SD và SE không thể thay thế nhau:** SD mô tả khác biệt giữa các đặt chỗ; SE mô tả độ dao động của **trung bình mẫu** nếu quy trình lấy mẫu được lặp lại. Số khách tăng có thể khiến SE giảm mà không làm trải nghiệm của từng khách đồng đều hơn.

## 3. Ý nghĩa chuẩn xác của “95% confidence”

### 3.1. Câu diễn giải đúng theo frequentist

Giả sử có một quy trình xây CI, chẳng hạn khoảng theo phân phối t khi muốn ước lượng trung bình và các giả định phù hợp.

Ta lấy nhiều mẫu độc lập, **mỗi lần lại tính một khoảng mới**. Nếu quy trình có mức bao phủ danh nghĩa 95% và điều kiện lý thuyết đúng, thì về dài hạn **khoảng 95% số khoảng được tạo** sẽ chứa tham số quần thể thật.

\[
P_\mu\!\left(L(X_1,\ldots,X_n)\leq\mu
\leq U(X_1,\ldots,X_n)\right)\approx0{,}95.
\]

Trong ký hiệu này, `L(X)` và `U(X)` thay đổi theo **mẫu ngẫu nhiên**, còn `\mu` là **tham số cố định** trong mô hình tần suất.

Khi đã quan sát một mẫu và tính được khoảng, ví dụ `[8{,}93;11{,}07]`, khoảng đó là hai giá trị cố định; tham số thật **hoặc nằm trong, hoặc nằm ngoài**. Ta **không biết** trường hợp nào đã xảy ra chỉ từ dữ liệu đó.

**Cách nói phù hợp khi báo cáo:** “Theo phương pháp CI 95% đã chọn, dữ liệu cho một khoảng từ 8,93 đến 11,07 phút cho trung bình quần thể, **với điều kiện giả định lấy mẫu và mô hình phù hợp**.”

### 3.2. Minh họa bằng 100 khoảng

Hãy hình dung quy trình được thực hiện 100 lần, mỗi lần lấy một mẫu mới, dựng một CI 95%. **Trung bình qua các lần mô phỏng** có thể có khoảng 95 khoảng chứa trung bình quần thể, 5 khoảng không chứa. Trong một lần mô phỏng cụ thể, con số có thể là 92, 97 hoặc một giá trị khác — **95% là tính chất dài hạn của thủ tục**, không phải bảo đảm “đúng 95 trong mỗi 100 lần”.

CI có thể **rộng hoặc hẹp khác nhau giữa các mẫu**, vì `s` và các giá trị quan sát thay đổi. Không được lấy một khoảng CI 95% duy nhất rồi gán “95% các lần sau trung bình cũng nằm trong khoảng này”.

### 3.3. Những diễn giải cần tránh

| Câu nói | Đánh giá | Vì sao? |
|---|---|---|
| “Đây là CI 95% được lập cho **trung bình quần thể**, theo thiết kế lấy mẫu đã nêu.” | **Phù hợp** | Nêu đúng mục tiêu và điều kiện của khoảng. |
| “Nếu lặp việc lấy mẫu và dựng khoảng tương tự, khoảng 95% số CI sẽ chứa tham số thật khi giả định đúng.” | **Đúng theo frequentist** | Định nghĩa tính bao phủ của thủ tục. |
| “Có 95% xác suất tham số thật nằm trong khoảng đã tính.” | **Không phải diễn giải frequentist chuẩn** | Tham số là hằng số; khoảng đã quan sát cũng cố định. |
| “95% các đặt chỗ sẽ mất số phút nằm trong CI này.” | **Sai** | CI cho **trung bình**, không phải khoảng chứa các quan sát cá thể. |
| “95% trung bình mẫu tương lai sẽ nằm trong CI hiện tại.” | **Không được suy ra** | Khoảng hiện tại không phải khoảng dự đoán cho trung bình mẫu mới. |
| “CI hẹp chứng minh phương pháp đo không có bias.” | **Sai** | CI phản ánh bất định theo mô hình, không bảo đảm không thiên lệch. |
| “CI chứa 0 nghĩa là hiệu ứng bằng 0.” | **Sai** | Dữ liệu chưa loại trừ được 0, không chứng minh 0 đúng. |
| “CI loại trừ 0 nghĩa là tác động có ý nghĩa kinh doanh.” | **Không nhất thiết** | Khác biệt có thể rất nhỏ so với ngưỡng lợi ích/chi phí. |
| “CI 95% là vùng chứa 95% dữ liệu mẫu.” | **Sai** | Đó là câu hỏi về phân phối/percentile, không phải CI của tham số. |

**Phân biệt Bayesian:** Một *credible interval* 95% có thể được diễn giải như xác suất hậu nghiệm 95% tham số nằm trong khoảng, **có điều kiện theo mô hình, prior và dữ liệu**. Credible interval không đồng nghĩa CI tần suất; mỗi phương pháp có quy tắc tính và giả định riêng.

## 4. Ví dụ tính tay: CI 95% của thời gian xác nhận trung bình

Bộ dữ liệu sau hoàn toàn tự tạo, mỗi dòng là một đặt chỗ:

| booking_id | confirmation_minutes |
|---|---:|
| B01 | 8 |
| B02 | 9 |
| B03 | 10 |
| B04 | 11 |
| B05 | 12 |
| B06 | 8 |
| B07 | 9 |
| B08 | 10 |
| B09 | 11 |
| B10 | 12 |
| **Tổng** | **100** |

Giả định học tập: **mười đặt chỗ là mẫu IID** từ quần thể muốn suy luận; phân phối thời gian trong quần thể đủ phù hợp với mô hình chuẩn dùng cho t interval. Mẫu này được dựng đối xứng để dễ tính; không nên suy ra mọi dữ liệu thời gian xử lý trong thực tế phân phối chuẩn.

### Bước 1 — Trung bình điểm

\[
n=10,\qquad \bar x=\frac{100}{10}=\boxed{10\ \text{phút}}.
\]

### Bước 2 — SD mẫu

Dãy đã sắp tăng dần:

```text
8, 8, 9, 9, 10, 10, 11, 11, 12, 12
```

Tổng bình phương độ lệch so với trung bình:

\[
\sum_{i=1}^{10}(x_i-\bar x)^2
=2(8-10)^2+2(9-10)^2+2(10-10)^2
+2(11-10)^2+2(12-10)^2=20.
\]

Phương sai và SD mẫu theo `n-1`:

\[
s^2=\frac{20}{9}\approx2{,}2222,\qquad
s=\sqrt{\frac{20}{9}}\approx\boxed{1{,}491\ \text{phút}}.
\]

### Bước 3 — SE của trung bình

\[
\widehat{\operatorname{SE}}(\bar x)
=\frac{s}{\sqrt{10}}
=\sqrt{\frac{2}{9}}
\approx\boxed{0{,}4714\ \text{phút}}.
\]

### Bước 4 — Chọn hệ số tới hạn cho CI

Khi `\sigma` chưa biết và mô hình t phù hợp:

\[
CI_{1-\alpha}
=\bar x\ \pm\ t_{1-\alpha/2,\ n-1}\frac{s}{\sqrt n}.
\]

Với mức tin cậy 95%: `\alpha=0{,}05`, bậc tự do `n-1=9`, `t_{0.975,9}\approx2{,}262`.

\[
\begin{aligned}
CI_{95\%}
&\approx10\pm2{,}262\times0{,}4714\\
&\approx10\pm1{,}066\\
&\approx\boxed{[8{,}93;\ 11{,}07]\ \text{phút}}.
\end{aligned}
\]

**Diễn giải:** Trên giả định đã nêu, phương pháp cho khoảng 95% từ khoảng **8,93 đến 11,07 phút** đối với **trung bình quần thể**. Khoảng này không nói rằng “95% khách chỉ mất 8,93–11,07 phút” và không chứng minh mọi quy trình đều có trung bình trong khoảng đó.

### Mean ± SD, mean ± SE và CI

| Cách biểu diễn | Kết quả | Ý nghĩa |
|---|---|---|
| `mean \pm SD` | `10\pm1{,}491` → **[8,509; 11,491] phút** | Mô tả sự phân tán của **thời lượng cá thể**; không phải CI 95%. |
| `mean \pm 1SE` | `10\pm0{,}4714` → **[9,529; 10,471] phút** | Một sai số chuẩn quanh trung bình; **không tự là CI 95%**. |
| `mean \pm t^*\times SE` | `10\pm1{,}066` → **[8,93; 11,07] phút** | CI cho **trung bình quần thể** khi giả định phù hợp. |

Không được “chọn khoảng hẹp nhất” để làm báo cáo trông chính xác hơn. Ba khoảng trên trả lời các câu hỏi và dùng hệ số khác nhau.

## 5. Confidence level 90%, 95% và 99%: đổi độ rộng lấy mức bao phủ

Với **cùng một mẫu**, cùng loại CI hai phía theo t và giữ nguyên các giả định, tăng mức tin cậy sẽ tăng hệ số tới hạn nên thường làm **khoảng rộng hơn**.

| Confidence level | Hệ số t với df = 9 (xấp xỉ) | Biên sai số | CI của mean (phút) |
|---|---:|---:|---|
| **90%** | 1,833 | 0,864 | **[9,14; 10,86]** |
| **95%** | 2,262 | 1,066 | **[8,93; 11,07]** |
| **99%** | 3,250 | 1,532 | **[8,47; 11,53]** |

- **90%**: khoảng hẹp hơn, nhưng thủ tục có mức bao phủ danh nghĩa thấp hơn.
- **95%**: lựa chọn thường gặp, **không phải** chân lý bắt buộc trong mọi tình huống.
- **99%**: khoảng rộng hơn, đổi lấy mức bao phủ danh nghĩa cao hơn dưới cùng giả định.

Không nên thử cả 90%, 95%, 99% rồi chỉ công bố mức giúp kết luận “đẹp” nhất. Mức tin cậy phải phù hợp với chi phí quyết định, rủi ro và kế hoạch phân tích **trước khi xem kết quả chính**.

### Vì sao tăng cỡ mẫu thường thu hẹp CI?

Trong tình huống IID và SD nền gần như không đổi, `SE\propto1/\sqrt n`. Tăng `n` từ 10 lên 40 (gấp bốn), giữ SD xấp xỉ 1,491 phút thì SE giảm từ khoảng **0,471** xuống **0,236** phút. Tuy nhiên, hệ số t cũng phụ thuộc bậc tự do; biên CI không giảm **chính xác** một nửa với mẫu nhỏ chỉ từ tỷ số `\sqrt n`.

**Tăng dòng bằng cách sao chép giao dịch** không tạo thêm quan sát độc lập. Nếu 1.000 dòng đến từ 100 người dùng với hành vi trong người tương quan, không thể mặc định `n=1000` là cỡ mẫu độc lập để làm CI hẹp.

## 6. CI cho tỷ lệ chuyển đổi: vì sao phương pháp cũng quan trọng?

Một bài toán khác là đo tỷ lệ người dùng hoàn tất đặt chỗ. **Bộ dữ liệu này độc lập với mười thời lượng ở mục 4**.

Giả sử có **200 người dùng đủ điều kiện**, trong đó **50 người chuyển đổi** trong cửa sổ theo dõi đã chốt, mỗi người được đếm một lần.

\[
\hat p=\frac{50}{200}=\boxed{0{,}25=25\%}.
\]

### 6.1. Sai số chuẩn của tỷ lệ

Trong mô hình Bernoulli độc lập, cùng xác suất `p`:

\[
\widehat{\operatorname{SE}}(\hat p)
=\sqrt{\frac{\hat p(1-\hat p)}{n}}
=\sqrt{\frac{0{,}25(0{,}75)}{200}}
\approx\boxed{0{,}03062},
\]

tức khoảng **3,06 điểm phần trăm**. Đây là SE của **ước lượng tỷ lệ**, không phải SD của thời gian xử lý hay mức biến động hành vi từng người.

### 6.2. Wald CI: dễ tính nhưng không luôn phù hợp

Một xấp xỉ trực tiếp:

\[
CI_{\text{Wald}}
=\hat p\pm z_{0.975}
\sqrt{\frac{\hat p(1-\hat p)}n}.
\]

Với `z_{0.975}\approx1{,}96`:

\[
0{,}25\pm1{,}96(0{,}03062)
\approx[0{,}190;\ 0{,}310].
\]

Đây là **khoảng Wald xấp xỉ 95%**; không nên mặc định nó có độ bao phủ phù hợp ở mọi cỡ mẫu và tỷ lệ. Đặc biệt khi `n` nhỏ hoặc `\hat p` gần 0/1, Wald có thể cho khoảng kém hiệu quả hoặc thậm chí vượt ngoài miền [0,1].

### 6.3. Wilson score interval: lựa chọn đáng cân nhắc

Một phương pháp thường dùng cho tỷ lệ nhị phân là **Wilson score interval**, với:

\[
\begin{aligned}
d &=1+\frac{z^2}{n},\\
c &=\frac{\hat p+\frac{z^2}{2n}}{d},\\
h &=\frac{z}{d}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}},\\
CI_{\text{Wilson}}&=[c-h;\ c+h].
\end{aligned}
\]

Thay `n=200`, `\hat p=0{,}25`, `z\approx1{,}96`:

\[
CI_{\text{Wilson},95\%}
\approx\boxed{[0{,}195;\ 0{,}314]},
\]

tức khoảng **19,5% đến 31,4%**. Wilson và Wald cho kết quả **khác nhau có thể giải thích được** vì cách xây khoảng khác nhau; không lấy trung bình hai khoảng hay chọn khoảng thuận lợi nhất sau khi xem dữ liệu.

### 6.4. Cách đọc cho nhóm kinh doanh

> “Trong 200 người dùng đủ điều kiện, 50 người đã chuyển đổi, tỷ lệ quan sát là **25%**. Với mô hình Bernoulli độc lập và phương pháp Wilson score, CI 95% cho tỷ lệ quần thể xấp xỉ **19,5%–31,4%**. Khoảng phản ánh độ bất định lấy mẫu theo mô hình, không khẳng định nhóm 200 người đại diện hoàn hảo cho mọi khách hàng.”

Cần kiểm tra người dùng có được chọn đại diện không, các người bị thiếu outcome được xử lý thế nào, và mỗi người có được đếm đúng một lần không. Nếu không, CI tính đúng công thức vẫn có thể **sai mục tiêu kinh doanh**.

## 7. CI của hiệu ứng A/B: hãy báo chênh lệch, không chỉ hai CI riêng lẻ

Trong một ví dụ A/B **giả định độc lập** với các mẫu ở mục 4 và 6, có hai nhóm người dùng được phân bổ:

| Nhóm | Người dùng đủ điều kiện | Chuyển đổi | Tỷ lệ |
|---|---:|---:|---:|
| Control | 100 | 20 | **20%** |
| Treatment | 100 | 30 | **30%** |

Ước lượng chênh lệch trên thang **treatment trừ control**:

\[
\widehat{\Delta}=\hat p_T-\hat p_C
=0{,}30-0{,}20=\boxed{+0{,}10}
\quad\text{(tức +10 điểm phần trăm)}.
\]

Đừng gọi +10 điểm phần trăm là “tăng 10%”. Tăng **tương đối** từ 20% lên 30% là **50%**.

Nếu các người dùng giữa hai nhóm độc lập và xấp xỉ mẫu lớn phù hợp, SE **không gộp** cho chênh lệch là:

\[
\begin{aligned}
\widehat{SE}(\widehat{\Delta})
&=\sqrt{\frac{\hat p_T(1-\hat p_T)}{n_T}
+\frac{\hat p_C(1-\hat p_C)}{n_C}}\\
&=\sqrt{\frac{0{,}3(0{,}7)}{100}
+\frac{0{,}2(0{,}8)}{100}}\\
&=\sqrt{0{,}0037}\approx0{,}0608.
\end{aligned}
\]

Ví dụ một **Wald CI hai phía** 95% cho chênh lệch:

\[
\widehat{\Delta}\pm1{,}96\,\widehat{SE}
=0{,}10\pm1{,}96(0{,}0608)
\approx\boxed{[-0{,}019;\ 0{,}219]},
\]

tức **khoảng −1,9 đến +21,9 điểm phần trăm**.

### Những điều được và chưa được nói

**Có thể nói:** Dữ liệu mẫu có chênh lệch quan sát **+10 điểm phần trăm**, nhưng CI xấp xỉ còn rộng và **chứa cả 0 lẫn một số hiệu ứng âm và dương**. Vì vậy chưa đủ bằng chứng chắc chắn về **hướng** chênh lệch theo mức suy luận/thiết kế đang dùng.

**Không nên nói:**

- “Không có sự khác biệt giữa hai nhóm” chỉ vì CI chứa 0.
- “Treatment chắc chắn tăng chuyển đổi 10 điểm phần trăm” chỉ vì ước lượng điểm là +10.
- “Khoảng tin cậy là 95% xác suất mức tăng thực nằm từ −1,9 đến +21,9 điểm phần trăm” theo diễn giải frequentist.
- “Hai CI 95% của từng nhóm có chồng lấn nên chắc chắn chênh lệch không có ý nghĩa thống kê.” **Độ chồng lấn của hai CI riêng** không phải quy tắc chung để kết luận về **CI của hiệu số**.

**Phương pháp:** CI Wald cho chênh lệch chỉ phục vụ phép tính minh họa. Với tỷ lệ gần 0/1, mẫu nhỏ hoặc yêu cầu chất lượng nghiêm ngặt, cần cân nhắc score/Newcombe, phương pháp chính xác hoặc công cụ thống kê phù hợp; cách phân bổ, đơn vị thử nghiệm và quy tắc theo dõi cũng ảnh hưởng suy luận.

### CI và câu hỏi “đã đủ để triển khai chưa?”

Giả sử mức cải thiện tối thiểu đáng triển khai là **+3 điểm phần trăm**, được nhóm kinh doanh ấn định trước dựa trên chi phí và guardrail. Khoảng `[-1,9; +21,9]` còn chứa cả hiệu ứng âm, hiệu ứng nhỏ hơn +3 và hiệu ứng rất lớn. Vì vậy khoảng này **chưa đủ để khẳng định hiệu ứng vượt ngưỡng kinh tế +3 điểm phần trăm**.

Ngay cả một CI hoàn toàn **trên 0** cũng không tự nói hiệu ứng **đủ lớn** so với chi phí triển khai. Ngược lại, một CI nằm chủ yếu dưới 0 có thể là tín hiệu rủi ro cần kiểm tra, không chỉ “không đạt ý nghĩa”.

## 8. CI và kiểm định giả thuyết: liên quan nhưng không đồng nhất

Với **cùng mô hình, cùng phương pháp kiểm định và khoảng, cùng giả thuyết hai phía**, việc CI 95% loại trừ giá trị không `0` thường tương ứng với kiểm định hai phía ở mức ý nghĩa 5% bác bỏ `H_0:\Delta=0`. Tuy nhiên, không nên biến điều này thành quy tắc máy móc cho **mọi phương pháp**:

- CI một phía khác CI hai phía.
- Phương pháp dựng CI (Wald, Wilson, t, bootstrap, exact...) và phương pháp `p` có thể không tương thích một-một.
- Phân tích nhiều chỉ số, xem số liệu nhiều lần hoặc chọn mẫu có chủ đích sau khi xem kết quả làm thay đổi mức bao phủ/lỗi loại I nếu không hiệu chỉnh.
- Một khoảng chứa 0 **không chứng minh tương đương**. Nghiên cứu tương đương cần xác định trước **biên tương đương** và phương pháp tương ứng.
- Một CI rất hẹp nhưng lệch một lượng nhỏ khỏi 0 có thể cho `p` nhỏ mà **tác động kinh tế không đủ lớn**.

### Phân biệt ba ngưỡng

| Khái niệm | Ví dụ | Dùng để làm gì? |
|---|---|---|
| **Giá trị không** (*null value*) | `\Delta=0` | Mốc của giả thuyết “không khác biệt”. |
| **Ngưỡng ý nghĩa thống kê** | `\alpha=0{,}05` | Kiểm soát xác suất bác bỏ sai dưới giả định phương pháp. |
| **Hiệu ứng tối thiểu đáng triển khai** | `+3` điểm phần trăm | Quyết định kinh doanh theo lợi ích, chi phí, guardrail. |

Một báo cáo tốt nêu **cả ba** khi phù hợp, không thay “hiệu ứng kinh tế tối thiểu” bằng `p < 0,05`.

## 9. CI không phải khoảng dự đoán hoặc khoảng chứa dữ liệu

Giả sử từ bộ dữ liệu ở mục 4 ta có:

- Mean = **10 phút**.
- Sample SD = **1,491 phút**.
- CI 95% cho **trung bình quần thể** = **[8,93; 11,07] phút**.

Nếu câu hỏi là “**một đặt chỗ mới** có thể mất bao lâu?”, CI cho trung bình **không trả lời trực tiếp**. Cần mô hình hóa **biến thiên giữa các đơn** và **bất định của ước lượng**.

Trong mô hình chuẩn IID với `\sigma` chưa biết, **khoảng dự đoán hai phía** (*prediction interval*) cho một quan sát mới:

\[
\bar x\ \pm\ t_{0.975,n-1}\,s\sqrt{1+\frac1n}.
\]

Với dữ liệu này:

\[
10\pm2{,}262\times1{,}491\times\sqrt{1{,}1}
\approx\boxed{[6{,}46;\ 13{,}54]\ \text{phút}}.
\]

**Prediction interval** thường rộng hơn CI của mean trong cùng mô hình vì phải bao gồm sự khác biệt vốn có **giữa các quan sát cá thể**.

Một **khoảng chứa 95% phân phối quần thể** (*population coverage interval*) và một **tolerance interval** lại là các đối tượng khác. Tolerance interval có thể được thiết kế để với một mức tin cậy xác định, bao phủ ít nhất một tỷ lệ được chỉ định của quần thể. Đừng gọi CI của trung bình, prediction interval và tolerance interval bằng cùng một tên.

Đối với trải nghiệm thực tế có đuôi dài, ca chưa hoàn tất, hỗn hợp phân khúc hoặc mùa vụ, **các khoảng dựa trên mô hình chuẩn ở trên cũng có thể không phù hợp**. Nếu mục tiêu là SLA, thường cần thêm P90/P95, tỷ lệ quá ngưỡng và phân phối thực tế, không chỉ CI của mean.

## 10. Các giới hạn lớn của CI trong phân tích kinh doanh

CI có thể tính **đúng công thức** nhưng vẫn **không bao phủ tham số kinh doanh quan tâm** nếu dữ liệu hoặc mô hình không phù hợp.

### 10.1. Thiên lệch chọn mẫu và thiếu dữ liệu

Nếu chỉ lấy đơn **đã xác nhận** mà bỏ đơn chưa xác nhận hoặc mất kết nối, trung bình thời gian xác nhận có thể mô tả một tập con nhanh hơn tổng thể. SE nhỏ và CI hẹp chỉ làm rõ **ước lượng cho tập đã được quan sát**, không bảo đảm đúng quần thể mong muốn.

Dữ liệu thiếu có thể phụ thuộc vào kết quả hoặc nhóm người dùng. Không `dropna()` hoặc lọc mẫu rồi dùng CI của phần còn lại như thể đã lấy mẫu ngẫu nhiên từ quần thể đầy đủ. Cần báo **số bị loại, lý do, tỷ lệ thiếu theo nhóm** và đánh giá thiên lệch.

### 10.2. Quan sát phụ thuộc: người dùng, chủ nhà, thành phố

Nếu một người dùng tạo nhiều giao dịch, các giao dịch đó có thể tương quan. Công thức SE IID coi mỗi dòng là một nguồn thông tin độc lập, thường khiến CI **hẹp giả tạo** khi bỏ qua sự phụ thuộc dương.

Nếu thử nghiệm gán tính năng **theo thành phố** nhưng đo hàng nghìn người, đơn vị phân bổ là thành phố. Phân tích cần phản ánh cấu trúc cụm/nhóm và số cụm thực sự có; không thể “sửa” bằng cách chỉ tăng `n` người dùng trong công thức IID.

Tùy thiết kế, có thể dùng **cluster-robust SE**, mô hình phân cấp hoặc bootstrap theo cụm; **số cụm rất ít** cũng làm các phương pháp xấp xỉ khó tin cậy.

### 10.3. Dữ liệu chuỗi thời gian và tính mùa vụ

KPI theo ngày thường có tự tương quan và thay đổi cấu trúc theo ngày lễ, chiến dịch, số lượng nguồn cung hoặc chính sách. CI tính từ việc coi 365 ngày là 365 quan sát IID có thể đánh giá sai mức bất định. Cần kiểm tra xu hướng, chu kỳ, dữ liệu đến muộn và áp dụng phương pháp chuỗi thời gian phù hợp.

### 10.4. Cỡ mẫu nhỏ, phân phối lệch và cực trị

CI t cho mean được bảo đảm theo mô hình chuẩn IID; với mẫu nhỏ và phân phối rất lệch, tính bao phủ có thể khác mức danh nghĩa. **Định lý giới hạn trung tâm** giúp trong nhiều bối cảnh khi n đủ lớn, nhưng không tạo ra quy tắc tuyệt đối “`n\geq30` là luôn đúng”.

Với tỷ lệ hiếm hoặc mẫu rất nhỏ, Wald CI có thể cho độ bao phủ kém. Với phân vị cao như P99, cần nhiều quan sát và phương pháp chuyên biệt.

**Bootstrap** có thể hữu ích, nhưng lấy mẫu lại từ bộ dữ liệu đã sai grain hoặc không đại diện không tự sửa thiên lệch. Với dữ liệu phân cụm/chuỗi thời gian, bootstrap cần tái lấy mẫu theo **đơn vị độc lập hoặc khối thích hợp**.

### 10.5. Lấy mẫu có trọng số và quần thể hữu hạn

Nếu lấy mẫu phân tầng theo thành phố với xác suất chọn khác nhau hoặc phải cân trọng số để đại diện cho khách hàng, ước lượng và SE phải phản ánh thiết kế khảo sát. Không mặc định lấy `s/\sqrt{\text{số dòng}}`.

Khi lấy mẫu ngẫu nhiên **không hoàn lại** một phần lớn của một quần thể hữu hạn, có thể cần **finite population correction**, nếu mục tiêu là tham số của chính quần thể hữu hạn đó. Việc quan sát hết quần thể không loại bỏ **lỗi đo** hoặc bất định khi dự đoán tương lai.

### 10.6. Sai mô hình, sai đơn vị và thay đổi định nghĩa KPI

Một trường `amount` ghi VND ở nguồn này nhưng USD ở nguồn khác sẽ tạo ước lượng sai ý nghĩa dù phần mềm tính CI chính xác. Tương tự, một phép join một–nhiều làm nhân bản giao dịch có thể làm sai cả ước lượng và `n`.

Kiểm tra đầu vào phải gồm **grain, khóa, đơn vị, timezone, quy tắc xử lý refund/hủy, cửa sổ đo và mức đầy đủ dữ liệu** trước khi báo CI.

## 11. CI 95% không còn đúng mức bao phủ nếu “nhìn rồi mới chọn”

Một tính chất bao phủ danh nghĩa là kết quả của **toàn bộ thủ tục**, không chỉ riêng dòng mã gọi `confint()`.

### 11.1. Chọn chỉ số tốt nhất trong hàng chục chỉ số

Nếu kiểm tra 30 KPI rồi chỉ công bố KPI có chênh lệch dương và CI 95% vừa loại trừ 0, bạn đã thêm một bước **chọn kết quả dựa trên dữ liệu**. CI được báo sau chọn lựa thường không còn giữ ý nghĩa danh nghĩa như một CI độc lập đã xác định trước cho câu hỏi đó.

Cần chỉ rõ **metric chính**, ngưỡng quyết định, quy tắc kiểm soát nhiều phép kiểm định hoặc khoảng đồng thời khi phù hợp, và minh bạch các kết quả không thuận lợi.

### 11.2. Dừng thử nghiệm ngay khi CI loại trừ 0

Kiểm tra kết quả mỗi giờ và dừng khi `p < 0,05` hoặc CI 95% lần đầu loại trừ 0 có thể làm tăng xác suất kết luận dương tính giả nếu vẫn dùng phương pháp chỉ dành cho một lần phân tích cố định.

Nếu cần **đọc kết quả tuần tự**, nên thiết kế trước các thời điểm xem, `alpha spending`, khoảng tin cậy điều chỉnh theo phân tích tuần tự hoặc **confidence sequence** phù hợp. Không phải mọi “CI 95% ở thời điểm này” đều có tính bao phủ đúng khi người dùng được phép dừng thích ứng tùy ý.

### 11.3. Thay đổi cách chia nhóm sau khi thấy số liệu

Một kết quả chỉ đẹp trong phân khúc rất nhỏ được chọn sau khi xem dữ liệu là **giả thuyết khám phá**, không nên trình bày như bằng chứng xác nhận từ một kiểm định đã định trước. Nếu dữ liệu thật có nhiều phân khúc, cần cân nhắc phân tích tương tác, kích thước mẫu, độ bất định và nhân quả một cách nhất quán.

## 12. Python: tính lại các khoảng bằng mã tự chứa

Đoạn mã dùng **Python 3**, `NumPy`, `pandas` và `SciPy`. Không cần tệp hoặc dữ liệu ngoài. Ba ví dụ (**10 thời lượng**, **50/200 người**, **A/B 20/100 và 30/100**) độc lập về nghiệp vụ, chỉ phục vụ minh họa.

```python
import math

import numpy as np
import pandas as pd
from scipy.stats import norm, t

# A. Khoảng t 95% cho trung bình từ 10 đặt chỗ giả định.
df = pd.DataFrame({
    "booking_id": [f"B{i:02d}" for i in range(1, 11)],
    "confirmation_minutes": [8, 9, 10, 11, 12, 8, 9, 10, 11, 12],
})
assert df["booking_id"].is_unique
assert df["confirmation_minutes"].notna().all()

n = len(df)
mean_x = df["confirmation_minutes"].mean()
sd_x = df["confirmation_minutes"].std(ddof=1)
se_x = sd_x / math.sqrt(n)
critical_t = t.ppf(0.975, df=n - 1)
ci_mean = (
    mean_x - critical_t * se_x,
    mean_x + critical_t * se_x,
)

assert n == 10 and math.isclose(mean_x, 10.0)
assert math.isclose(sd_x ** 2, 20 / 9)
assert math.isclose(se_x, math.sqrt(2 / 9))
assert math.isclose(ci_mean[0], 8.93, abs_tol=0.01)
assert math.isclose(ci_mean[1], 11.07, abs_tol=0.01)

# B. Wilson score 95% cho tỷ lệ 50/200 người.
successes, total = 50, 200
p_hat = successes / total
z = norm.ppf(0.975)

denom = 1 + z**2 / total
center = (p_hat + z**2 / (2 * total)) / denom
half = (
    z / denom
    * math.sqrt(p_hat * (1 - p_hat) / total
                + z**2 / (4 * total**2))
)
ci_wilson = (center - half, center + half)

assert math.isclose(p_hat, 0.25)
assert math.isclose(ci_wilson[0], 0.195, abs_tol=0.001)
assert math.isclose(ci_wilson[1], 0.314, abs_tol=0.001)

# C. CI Wald minh họa cho chênh lệch hai tỷ lệ độc lập.
p_control, n_control = 20 / 100, 100
p_treatment, n_treatment = 30 / 100, 100
difference = p_treatment - p_control
se_diff = math.sqrt(
    p_treatment * (1 - p_treatment) / n_treatment
    + p_control * (1 - p_control) / n_control
)
ci_diff_wald = (
    difference - z * se_diff,
    difference + z * se_diff,
)
assert math.isclose(difference, 0.10)
assert math.isclose(se_diff, math.sqrt(0.0037))
assert math.isclose(ci_diff_wald[0], -0.019, abs_tol=0.002)
assert math.isclose(ci_diff_wald[1], 0.219, abs_tol=0.002)

print(f"Mean = {mean_x:.3f} phút")
print(f"SD = {sd_x:.3f}, SE(mean) = {se_x:.3f} phút")
print(f"CI t 95% for mean = {ci_mean}")
print(f"Conversion = {p_hat:.1%}, Wilson CI = {ci_wilson}")
print(f"A/B difference = {difference:.1%}, "
      f"SE = {se_diff:.3f}, Wald CI = {ci_diff_wald}")
```

**Nhận xét kỹ thuật:**

- `pandas.Series.std(ddof=1)` tính SD mẫu, còn `numpy.std()` mặc định `ddof=0`; cần chỉ rõ nếu so hai thư viện.
- `t.ppf(0.975, 9)` cho hệ số t; `norm.ppf(0.975)` cho hệ số z chuẩn.
- Mục B tự tính Wilson để người học nhìn rõ công thức; kết quả gần **[19,5%; 31,4%]**.
- Mục C dùng Wald chỉ để minh họa một phép tính CI của hiệu số; **không khuyên dùng Wald vô điều kiện** với mọi cỡ mẫu/tỷ lệ.
- Các `assert` chỉ kiểm tra số học và cấu trúc ví dụ, **không** xác nhận dữ liệu thực thỏa giả định ngẫu nhiên, độc lập hoặc đầy đủ.

## 13. R: dựng các CI tương ứng

R có các hàm `t.test()` và `prop.test()` trong gói `stats` đi kèm cài đặt thông thường. Ví dụ dùng cùng dữ liệu và cùng mục đích với Python:

```r
# A. Khoảng t cho trung bình.
minutes <- c(8, 9, 10, 11, 12, 8, 9, 10, 11, 12)
n <- length(minutes)
mean_x <- mean(minutes)
sd_x <- sd(minutes)
se_x <- sd_x / sqrt(n)
crit_t <- qt(0.975, df = n - 1)

ci_mean <- mean_x + c(-1, 1) * crit_t * se_x
ci_ttest <- t.test(minutes, conf.level = 0.95)$conf.int

stopifnot(
  n == 10L,
  isTRUE(all.equal(mean_x, 10)),
  isTRUE(all.equal(sd_x^2, 20 / 9)),
  isTRUE(all.equal(as.numeric(ci_ttest),
                   as.numeric(ci_mean), tolerance = 1e-12))
)
print(ci_mean)

# B. Wilson/score CI cho một tỷ lệ, không hiệu chỉnh liên tục.
ci_prop <- prop.test(
  x = 50, n = 200,
  correct = FALSE, conf.level = 0.95
)$conf.int
print(ci_prop)

stopifnot(
  isTRUE(all.equal(unname(ci_prop[[1]]), 0.195,
                   tolerance = 0.005)),
  isTRUE(all.equal(unname(ci_prop[[2]]), 0.314,
                   tolerance = 0.005))
)

# C. Chênh lệch tỷ lệ treatment - control: Wald minh họa.
p_t <- 30 / 100
p_c <- 20 / 100
difference <- p_t - p_c
se_diff <- sqrt(p_t * (1 - p_t) / 100
                + p_c * (1 - p_c) / 100)
z <- qnorm(0.975)
ci_diff_wald <- difference + c(-1, 1) * z * se_diff

print(list(
  difference = difference,
  se = se_diff,
  ci_wald = ci_diff_wald
))
```

**Cẩn thận khi so các hàm:** `prop.test()` cho hai nhóm có thể kiểm định theo cách và hiệu chỉnh liên tục khác phép Wald thủ công ở ví dụ C; nếu so CI giữa R/Python, phải bảo đảm **cùng estimand, cùng thứ tự nhóm, cùng kiểu khoảng và cùng các tùy chọn**, thay vì kết luận hai thư viện mâu thuẫn chỉ vì giá trị khác.

## 14. Mô phỏng để “thấy” tính bao phủ 95%

CI là khái niệm về **quy trình lặp lại**, nên mô phỏng một quần thể biết trước rất hữu ích. Đoạn mã sau **không phải minh chứng dữ liệu kinh doanh có phân phối chuẩn**. Ta cố ý đặt `\mu=10`, `\sigma=1{,}5`, lấy 5.000 mẫu độc lập cỡ `n=20` từ phân phối chuẩn và tính CI t 95% ở mỗi mẫu:

```python
import numpy as np
from scipy.stats import t

rng = np.random.default_rng(2026)

true_mu = 10.0
true_sigma = 1.5
n = 20
repetitions = 5_000

samples = rng.normal(
    loc=true_mu,
    scale=true_sigma,
    size=(repetitions, n),
)

means = samples.mean(axis=1)
sample_sds = samples.std(axis=1, ddof=1)
ses = sample_sds / np.sqrt(n)
critical = t.ppf(0.975, df=n - 1)

lower = means - critical * ses
upper = means + critical * ses

contains_true_mu = (lower <= true_mu) & (true_mu <= upper)
empirical_coverage = contains_true_mu.mean()

print("Tỷ lệ CI chứa mu thật trong mô phỏng:", empirical_coverage)
print("Độ rộng CI trung bình:", (upper - lower).mean())
```

**Cách diễn giải kết quả:**

- Tỷ lệ bao phủ thực nghiệm thường **gần 0,95**, chứ không phải bắt buộc đúng 0,9500 trong 5.000 lần.
- Mỗi CI được tính từ **một mẫu mới** và có hai đầu mút riêng.
- `true_mu` không thay đổi trong mô phỏng; **các khoảng thay đổi**.
- Kết quả đúng với mô hình chuẩn đã mô phỏng **không chứng minh** CI đó bao phủ 95% trong dữ liệu có chọn mẫu lệch, tự tương quan, phân cụm hoặc phân phối khác.

Nếu muốn thử **khi giả định thất bại**, có thể dựng quần thể rất lệch/đuôi dày hoặc mẫu phụ thuộc và đánh giá tỷ lệ bao phủ; đó là một **kiểm tra độ nhạy theo mô hình**, không phải chứng minh dữ liệu thật tuân theo mô hình mô phỏng.

## 15. Cách báo cáo CI để hỗ trợ quyết định

Một báo cáo có ích phải tách **điều đo được**, **điều suy luận có điều kiện** và **điều chưa thể kết luận**.

### 15.1. Mẫu câu cho KPI trung bình

> “Trong **10 đặt chỗ giả định** có thời gian xác nhận hoàn chỉnh, trung bình mẫu là **10,0 phút**, SD mẫu **1,49 phút**. Nếu giả định các đặt chỗ được lấy độc lập từ quần thể mục tiêu và mô hình t phù hợp, CI 95% cho **trung bình quần thể** xấp xỉ **8,93–11,07 phút**. Đây không phải khoảng chứa 95% thời gian xác nhận của từng đơn. Trước khi dùng kết quả để điều chỉnh SLA, cần kiểm tra dữ liệu còn thiếu, ca chưa xác nhận và độ đại diện của mẫu.”

### 15.2. Mẫu câu cho thử nghiệm A/B

> “Trong dữ liệu mẫu, treatment đạt **30% (30/100)** so với control **20% (20/100)**, chênh lệch quan sát **+10 điểm phần trăm**. CI Wald 95% xấp xỉ cho chênh lệch là **−1,9 đến +21,9 điểm phần trăm**, còn chứa hiệu ứng bất lợi hoặc bằng 0. Chưa đủ cơ sở để kết luận mức tăng vượt **ngưỡng kinh tế +3 điểm phần trăm**. Cần kiểm tra thiết kế ngẫu nhiên, guardrail và độ đầy đủ dữ liệu trước khi quyết định.”

### 15.3. Checklist khi xem một CI trên dashboard

| Điều cần ghi | Câu hỏi kiểm tra |
|---|---|
| **Estimand** | CI đang nhắm tới trung bình, tỷ lệ, chênh lệch, odds ratio, phân vị hay tham số nào? |
| **Định nghĩa KPI** | Tử số, mẫu số, thời điểm, currency, đơn vị và điều kiện hợp lệ có thống nhất không? |
| **Mẫu/quần thể** | Ai được chọn, ai bị loại, `n` là số người hay số sự kiện? |
| **Ước lượng điểm** | Giá trị quan sát, chiều của hiệu ứng và đơn vị rõ chưa? |
| **Phương pháp CI** | Mức tin cậy, t/Wilson/Wald/bootstrap, hai phía hay một phía, giả định nào? |
| **Dạng phụ thuộc** | IID, ghép cặp, cụm, dữ liệu theo ngày hay trọng số thiết kế? |
| **Khoảng** | Hai đầu mút, độ rộng, có bao gồm giá trị không/ngưỡng kinh tế không? |
| **Chất lượng** | Thiếu dữ liệu, chọn mẫu lệch, dữ liệu đến muộn, join trùng, thay đổi định nghĩa? |
| **Nhiều lần phân tích** | Có chọn metric, chọn phân khúc hoặc dừng sớm theo kết quả không? |
| **Quyết định** | Cần thêm mẫu, cải thiện đo lường, thử nghiệm lại hay có đủ bằng chứng hành động? |

**Đừng suy diễn “chính xác” thành “đúng”.** Một ước lượng có CI hẹp vẫn có thể sai quần thể, sai KPI hoặc sai thời điểm. CI là một phần của lập luận bằng chứng, không phải chứng nhận tuyệt đối của kết luận.

## 16. Bài tập tự kiểm tra

Hãy dùng đúng **bộ dữ liệu độc lập** được nêu trong từng câu. Tự giải trước khi mở phần gợi ý.

**Bài 1 — Ý nghĩa CI.** Một phân tích báo CI 95% cho trung bình thời gian xác nhận là `[8,93; 11,07]` phút. Hãy viết một câu diễn giải **đúng theo frequentist**, và một câu diễn giải **sai** dễ gặp.

**Bài 2 — Mean và CI.** Với `8,9,10,11,12,8,9,10,11,12`, hãy tính `n`, `\bar x`, SD mẫu, SE của mean và CI t 95% với `t_{0.975,9}=2,262`. Nêu một giả định cần kiểm tra khi dùng trong thực tế.

**Bài 3 — Đổi mức tin cậy.** Với cùng mẫu và cùng phương pháp, CI 99% thường rộng hơn hay hẹp hơn CI 95%? Vì sao? Có thể chọn mức tin cậy sau khi nhìn đầu mút để thay đổi kết luận không?

**Bài 4 — Tỷ lệ chuyển đổi.** Có `50/200` người chuyển đổi. Tính tỷ lệ điểm và SE xấp xỉ; khoảng Wald 95% xấp xỉ là bao nhiêu? Vì sao Wilson có thể cho khoảng khác?

**Bài 5 — A/B.** Control `20/100`, treatment `30/100`. Tính chênh lệch treatment trừ control, SE không gộp và CI Wald 95%. Khoảng này có loại trừ 0 không? Có đủ chứng minh hiệu ứng vượt +3 điểm phần trăm không?

**Bài 6 — Ba loại khoảng.** Phân biệt: (a) CI 95% cho trung bình, (b) prediction interval cho một đơn mới, và (c) khoảng chứa 95% quan sát trong quần thể. Vì sao không thể dùng chúng thay thế nhau?

**Bài 7 — Độ rộng.** Giữ nguyên SD nền và các điều kiện IID, tăng n từ 25 lên 100 làm SE của mean thay đổi khoảng bao nhiêu? Nếu chỉ sao chép mỗi dòng bốn lần thì sao?

**Bài 8 — Nhân bản dữ liệu.** Một người có 10 giao dịch, dữ liệu chứa 1.000 giao dịch của 100 người. Vì sao CI tính như thể có 1.000 người IID có thể hẹp giả tạo?

**Bài 9 — Chọn mẫu lệch.** Hệ thống chỉ ghi thời gian xử lý của những ca đã xác nhận thành công. CI rất hẹp có chứng minh thời gian trung bình của **mọi yêu cầu** được ước lượng đúng không?

**Bài 10 — Chọn kết quả và dừng sớm.** Nhóm sản phẩm thử 20 metric, kiểm tra dashboard mỗi ngày, công bố metric đầu tiên có CI 95% loại trừ 0. Những bước nào có thể làm tính bao phủ danh nghĩa không còn đúng? Cần thiết kế lại ra sao?

**Bài 11 — Bayesian và frequentist.** Khác biệt chính trong diễn giải CI 95% tần suất với credible interval 95% Bayesian là gì? Hai loại khoảng có tự động giống nhau không?

**Bài 12 — Soạn khuyến nghị.** Với thử nghiệm A/B cho chênh lệch +10 điểm phần trăm và CI `[-1,9;21,9]` điểm phần trăm, ngưỡng lợi ích tối thiểu +3 điểm phần trăm, hãy viết hai câu ngắn cho người ra quyết định, vừa chính xác vừa không kết luận quá mức.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Đúng: “Phương pháp dựng CI 95% sẽ tạo khoảng chứa trung bình quần thể trong khoảng 95% lần lấy mẫu lặp lại khi giả định phù hợp; mẫu này cho [8,93; 11,07].” Sai trong diễn giải frequentist: “Có 95% xác suất tham số thật nằm trong khoảng đã quan sát.”
- **Bài 2:** `n=10`, mean `10`, SD mẫu `\sqrt{20/9}\approx1,491`, SE `\sqrt{2/9}\approx0,471`, CI `10\pm2,262\times0,4714\approx[8,93;11,07]` phút. Giả định: mẫu IID/đại diện, mô hình t phù hợp; không có loại trừ ca có hệ thống.
- **Bài 3:** **Rộng hơn**, vì hệ số tới hạn lớn hơn. Mức tin cậy và quy trình cần được chọn trước theo mục tiêu và rủi ro, không chọn sau để “đạt” một kết luận.
- **Bài 4:** `\hat p=25\%`, SE `\sqrt{0,25\times0,75/200}\approx0,03062`. Wald khoảng **[19,0%; 31,0%]**; Wilson khoảng **[19,5%; 31,4%]**, do phương pháp dựng khoảng khác nhau.
- **Bài 5:** `\widehat\Delta=+0,10`, SE `\sqrt{0,0037}\approx0,0608`, CI Wald khoảng **[−1,9; +21,9] điểm phần trăm**. Khoảng **có chứa 0** và **chưa khẳng định vượt +3 điểm phần trăm**.
- **Bài 6:** CI nhắm tới **trung bình quần thể**, prediction interval nhắm tới **quan sát tương lai**, còn khoảng chứa phân phối quần thể nhắm tới **tỷ lệ cá thể**. Mục tiêu và cách tính khác nhau.
- **Bài 7:** `n` gấp bốn nên `SE\propto1/\sqrt n` còn khoảng **một nửa**. Sao chép dữ liệu **không** tạo thông tin độc lập mới.
- **Bài 8:** Các giao dịch trong cùng người phụ thuộc; số độc lập hiệu dụng có thể thấp hơn 1.000. Cần phương pháp SE theo cụm/thiết kế.
- **Bài 9:** **Không.** CI có thể hẹp cho mẫu ca thành công nhưng không đại diện cho ca chưa hoàn tất/hủy; selection bias và dữ liệu thiếu vẫn tồn tại.
- **Bài 10:** Chọn metric thuận lợi, xem lặp lại và dừng theo kết quả có thể tăng kết luận sai nếu vẫn dùng CI cố định thông thường. Định trước metric chính, cửa sổ và thời điểm đọc; dùng phương pháp tuần tự và điều chỉnh nhiều so sánh phù hợp nếu cần.
- **Bài 11:** Frequentist CI có ý nghĩa **bao phủ dài hạn của quy trình**; Bayesian credible interval có thể mang diễn giải **xác suất hậu nghiệm** dưới mô hình/prior đã nêu. Hai khoảng **không tự động giống nhau**.
- **Bài 12:** Ví dụ: “Treatment cao hơn control **10 điểm phần trăm trong mẫu**, nhưng CI 95% còn rộng, từ −1,9 đến +21,9 điểm phần trăm, bao gồm cả khả năng bất lợi. Chưa đủ cơ sở khẳng định mức tăng vượt **ngưỡng +3 điểm phần trăm**; cần kiểm tra chất lượng thử nghiệm và thu thập thêm bằng chứng theo kế hoạch.”

</details>

## Ghi nhớ

- **CI 95% theo frequentist là tính chất bao phủ của một quy trình lấy mẫu lặp lại**, không phải xác suất hậu nghiệm 95% cho tham số khi khoảng đã quan sát.
- **Khoảng tin cậy chỉ có ý nghĩa với một tham số/ước lượng cụ thể**, một phương pháp và các giả định được công bố.
- **CI của mean khác khoảng dự đoán cho một quan sát mới**, cũng khác SD, SE và vùng chứa tỷ lệ quan sát.
- **CI hẹp không bảo đảm kết quả không thiên lệch**; thiếu dữ liệu, sai grain, chọn mẫu, phụ thuộc, dừng sớm và nhiều so sánh có thể làm kết luận sai.
- **CI chứa 0 không chứng minh hiệu ứng bằng 0**; CI loại trừ 0 chưa chắc hiệu ứng có giá trị kinh tế.
- Báo cáo đúng phải gồm **estimand, ước lượng điểm, mức tin cậy, phương pháp, cỡ mẫu, khoảng, ngưỡng quyết định và giới hạn áp dụng**, gắn kết quả với câu hỏi kinh doanh thay vì chỉ tìm một con số “đẹp”.

