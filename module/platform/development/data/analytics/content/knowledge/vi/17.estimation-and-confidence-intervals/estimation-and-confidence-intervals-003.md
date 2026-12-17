# Lựa chọn khoảng tin cậy theo phân phối và cỡ mẫu

## Mục tiêu học tập

Trong chương **Ước lượng và khoảng tin cậy** của module **DATA_ANALYTICS**, một chỉ số được tính từ dữ liệu thường đi kèm **bất định**. Ví dụ, tỷ lệ chuyển đổi quan sát là 24% không có nghĩa tỷ lệ của quần thể mục tiêu chắc chắn bằng đúng 24%; trung bình giá trị booking 155 nghìn VND từ 12 booking cũng không đủ để kết luận mọi kỳ tương lai đều có mức đó.

**Khoảng tin cậy (confidence interval — CI)** dùng một phương pháp thống kê để lượng hóa phần bất định liên quan đến **ước lượng một tham số**. Tuy nhiên, không tồn tại một công thức CI phù hợp cho mọi dạng dữ liệu. Cách chọn phụ thuộc **đại lượng đích, phân phối, cỡ mẫu, ranh giới của tham số và thiết kế lấy mẫu** — không phải chỉ nhìn vào một con số n.

Sau bài này, người học có thể:

1. Phân biệt **ước lượng điểm**, **khoảng tin cậy**, **độ tin cậy danh nghĩa**, **độ bao phủ** và **khoảng dự đoán**.
2. Chọn giữa **Wilson**, **Clopper–Pearson** và các khoảng phù hợp khác cho tỷ lệ Bernoulli, nhất là khi số chuyển đổi ít hoặc bằng 0.
3. Chọn **khoảng t** hoặc **khoảng z** cho trung bình; giải thích ảnh hưởng của phân phối lệch, ngoại lệ và cỡ mẫu.
4. Chọn khoảng cho **chênh lệch hai tỷ lệ**, **chênh lệch hai trung bình độc lập**, **chênh lệch ghép cặp** và **tốc độ sự kiện Poisson**.
5. Biết khi nào cân nhắc **bootstrap**, biến đổi log, khoảng theo thiết kế phân tầng/cụm và các phương pháp chuyên biệt cho phân vị.
6. Viết mã Python và R để tính, kiểm tra và diễn giải CI cùng những giới hạn phục vụ khuyến nghị kinh doanh có căn cứ.

> **Dữ liệu trong bài đều giả lập để giảng dạy**, không phải thông tin nội bộ hay kết quả thực tế của doanh nghiệp. Mọi kết luận đi kèm điều kiện phương pháp đã nêu.

## 1. Phải xác định đại lượng cần ước lượng trước khi chọn công thức

Một nhóm sản phẩm hỏi: “Hiệu quả hoạt động trong tháng này ở mức nào?”. Câu hỏi còn quá rộng. Cần viết thành những đại lượng có **đơn vị quan sát và mẫu số** cụ thể.

| Câu hỏi kinh doanh | Đại lượng đích (*estimand*) | Dữ liệu và đơn vị |
| --- | --- | --- |
| Bao nhiêu người dùng hoàn tất booking? | Tỷ lệ người có ít nhất một booking hoàn tất trong 7 ngày | **Bernoulli 0/1 trên mỗi user_id đủ điều kiện** |
| Giá trị booking trung bình là bao nhiêu? | Trung bình giá trị **mỗi booking hoàn tất** | Một giá trị tiền trên mỗi booking |
| App và Web khác tỷ lệ chuyển đổi bao nhiêu? | \(p_{App}-p_{Web}\), đơn vị **điểm phần trăm** | Hai nhóm người đủ điều kiện |
| Luồng mới giúp giảm thời gian cho cùng người bao nhiêu? | Trung bình **chênh lệch trong từng cặp** | Một cặp đo trên một đối tượng |
| Có bao nhiêu sự kiện hỗ trợ trên một giờ theo dõi? | Cường độ sự kiện \(\lambda\) trên đơn vị thời gian | Số sự kiện và **exposure** |
| P90 giá trị booking ở đâu? | Phân vị 90% của phân phối giá trị booking | Nhiều giá trị, thường lệch và có ngoại lệ |

Đừng chọn công thức theo tên công cụ trước khi xác định mình đang ước lượng **trung bình, tỷ lệ, chênh lệch, tốc độ hay phân vị**.

**Thêm một bước bắt buộc:** xác định việc lấy mẫu có ngẫu nhiên, phân tầng, theo cụm hay là dữ liệu từ một tập người tự chọn. Một CI tính đúng theo công thức độc lập có thể **không đáng tin** nếu có người dùng lặp dòng, cửa sổ kết quả chưa đủ hoặc một nhóm không có cơ hội được đưa vào mẫu.

### 1.1. Ba tình huống giả lập dùng xuyên suốt

Các tình huống **độc lập nhau**, không cộng dồn dữ liệu giữa chúng.

**Tình huống A — tỷ lệ chuyển đổi:** 200 user_id đủ điều kiện, mỗi người xuất hiện đúng một lần; 48 người hoàn tất ít nhất một booking trong 7 ngày sau t0. Mỗi người đã đủ bảy ngày theo dõi. Tỷ lệ mẫu là **48/200 = 24%**.

**Tình huống B — trung bình giá trị booking:** 12 booking hoàn tất giả lập, giá trị tính bằng **nghìn VND**: 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200, 210. Mẫu chỉ gồm booking hoàn tất, nên mọi ước lượng đều **có điều kiện trên trạng thái completed**, không phải trung bình trên tất cả người dùng.

**Tình huống C — tốc độ sự kiện:** trong **600 giờ-người theo dõi** (*person-hours*), ghi nhận 18 sự kiện yêu cầu hỗ trợ. Đây là một tình huống độc lập để học CI của **tốc độ sự kiện**, không phải dữ liệu của 200 user_id ở tình huống A.

Những ràng buộc như đơn vị, kỳ quan sát, trạng thái, loại sự kiện, trùng khóa và mẫu số là **một phần của định nghĩa tham số**, không phải việc xử lý phụ sau khi tính xong.

## 2. Khoảng tin cậy 95% thực sự có nghĩa gì?

Giả sử có một tham số quần thể \(\theta\) cố định nhưng chưa biết. Ta lấy một mẫu ngẫu nhiên theo một thiết kế đã xác định và tính khoảng:

\[
CI(D)=[L(D),\,U(D)],
\]

trong đó \(D\) là dữ liệu mẫu, còn hai đầu mút thay đổi theo mẫu.

Một phương pháp có **độ bao phủ 95%** lý tưởng nghĩa là:

\[
P_{\text{lấy mẫu}}\!\left[L(D)\leq\theta\leq U(D)\right]
\approx0{,}95.
\]

**Diễn giải đúng:** nếu lặp đi lặp lại **cùng thiết kế lấy mẫu và cùng quy tắc xây khoảng** trong những điều kiện mô hình thích hợp, khoảng 95% của các lần lặp sẽ bao phủ tham số thật khoảng 95% theo mục tiêu danh nghĩa.

**Không nên diễn giải theo nghĩa tần suất:** “Sau khi đã thấy một khoảng cụ thể, có xác suất 95% tham số cố định nằm bên trong khoảng ấy”. Khoảng đã tính là cố định; tham số cũng được coi là cố định. Xác suất 95% là tính chất của **thủ tục lấy mẫu và xây khoảng trước khi quan sát**.

Trong phương pháp Bayes, có thể phát biểu xác suất hậu nghiệm về tham số với **credible interval**, nhưng phải chỉ rõ mô hình và tiên nghiệm. Không gọi credible interval và confidence interval là hoàn toàn tương đương.

### 2.1. Ước lượng điểm không thay thế khoảng

Với tình huống A:

\[
\hat p=\frac{48}{200}=0{,}24.
\]

Một CI tỷ lệ có thể cho thấy giá trị tham số hợp lý rộng hơn **24%**. Khoảng càng rộng thì bất định theo phương pháp được phản ánh càng lớn; **khoảng hẹp chưa chắc đúng** nếu lấy mẫu lệch hoặc định nghĩa dữ liệu sai.

### 2.2. Khoảng tin cậy không phải khoảng dự đoán

- **CI cho trung bình:** bất định của **trung bình quần thể**.
- **Prediction interval:** vùng dự đoán một **quan sát mới**, ví dụ giá trị của một booking tương lai.

Dù cùng mức 95%, khoảng dự đoán một booking thường **rộng hơn** CI của giá trị trung bình vì nó gồm cả biến thiên giữa các booking lẫn bất định ước lượng.

Nếu cần dự báo 95% thời gian xử lý một đơn, **không được lấy CI của trung bình thời gian** và gọi đó là khoảng bao phủ 95% các đơn hàng riêng lẻ.

### 2.3. Độ tin cậy, sai số chuẩn và độ chính xác

Sai số chuẩn **SE** đo độ phân tán của một **ước lượng khi lặp lại lấy mẫu**, không phải độ lệch chuẩn giữa các giao dịch.

Ở những mô hình có thể dùng xấp xỉ chuẩn:

\[
\text{Ước lượng}\ \pm\ \text{giá trị tới hạn}\times SE.
\]

Nhưng công thức đối xứng ấy **không phải nguyên tắc bắt buộc** cho mọi tham số. Với tỷ lệ gần 0 hoặc 1, số sự kiện ít và đại lượng dương lệch phải, CI thường nên **bất đối xứng**, theo cách phản ánh ranh giới tham số.

## 3. Bảng chọn nhanh: bắt đầu từ phân phối và thiết kế

| Đại lượng và bối cảnh | Phương pháp nên cân nhắc | Không nên làm |
| --- | --- | --- |
| **Một tỷ lệ nhị phân**, mẫu người độc lập, n vừa/lớn | **Wilson score**; Clopper–Pearson nếu cần thủ tục nhị thức có bao phủ không thấp hơn danh nghĩa | Mặc định dùng **Wald p ± 1,96SE** cho mọi tỷ lệ |
| **Tỷ lệ có 0 hoặc rất ít thành công** | Wilson hoặc **exact Clopper–Pearson**; cân nhắc khoảng một phía theo câu hỏi | Kết luận tỷ lệ thật bằng 0 |
| **Trung bình, sigma quần thể chưa biết**, mẫu gần chuẩn và độc lập | **Student t**, df = n−1 | Tự dùng z vì n≥30 như một quy tắc tuyệt đối |
| **Trung bình, sigma quần thể biết đáng tin**, mô hình chuẩn hoặc xấp xỉ phù hợp | **z CI** | Gọi SD mẫu là sigma quần thể đã biết |
| **Hai tỷ lệ ở nhóm độc lập** | **Newcombe–Wilson**, các khoảng score phù hợp | Trừ hai CI riêng rồi lấy hai đầu mút làm CI của hiệu |
| **Hai trung bình ở nhóm độc lập**, phương sai có thể khác | **Welch t CI** | Mặc định pooled t nếu chưa chứng minh phương sai bằng nhau |
| **Hai phép đo trên cùng đối tượng** | **Paired t** trên chênh lệch cặp; cách khác nếu phân phối chênh lệch không phù hợp | Coi hai bộ phép đo là độc lập |
| **Số sự kiện với exposure**, mô hình Poisson | **Exact Poisson rate CI** qua phân phối chi-bình phương | Dùng khoảng nhị thức cho số sự kiện lặp theo giờ |
| **Median, quantile hoặc thống kê không chuẩn** | Khoảng dựa trên **order statistics**, bootstrap thích hợp, phương pháp chuyên biệt | Dùng t CI của mean để báo CI cho median |
| **Mẫu phân tầng, cụm, có trọng số hoặc không hoàn lại đáng kể** | Phương sai/CI **theo thiết kế khảo sát** | Dùng công thức iid trên số dòng như thể mọi người độc lập |

**Đây là sơ đồ định hướng, không phải một hệ thống quyết định chỉ dựa trên ngưỡng n.** Cỡ mẫu, phân phối, độ lệch, số sự kiện, phụ thuộc và estimand phải được xem đồng thời.

~~~mermaid
flowchart TD
  A["Xác định estimand và đơn vị quan sát"] --> B{"Thiết kế mẫu phức tạp hoặc phụ thuộc?"}
  B -->|Có| C["Dùng phương pháp SE / CI theo thiết kế"]
  B -->|Không| D{"Biến kết quả và tham số?"}
  D -->|Tỷ lệ 0/1| E["Wilson / exact binomial"]
  D -->|Trung bình| F{"Biết sigma quần thể?"}
  F -->|Có, đáng tin| G["z CI nếu mô hình phù hợp"]
  F -->|Không| H["t CI; kiểm tra lệch, ngoại lệ, n"]
  D -->|Số sự kiện / exposure| I["Poisson rate CI, kiểm tra mô hình"]
  D -->|So hai nhóm| J["Independent / paired, Welch / Newcombe"]
  D -->|Median / quantile| K["Order-statistic / bootstrap phù hợp"]
  C --> L["Đối soát CI, giả định và phạm vi kết luận"]
  E --> L
  G --> L
  H --> L
  I --> L
  J --> L
  K --> L
~~~

## 4. Một tỷ lệ nhị phân: vì sao Wilson thường tốt hơn Wald?

Ở tình huống A, một người có **converted_7d = 1** hoặc **0**. Nếu người dùng là những phép thử độc lập với cùng xác suất \(p\) theo mô hình Bernoulli, số người chuyển đổi:

\[
K\sim Binomial(n,p).
\]

Ước lượng điểm:

\[
\hat p=\frac{k}{n}.
\]

Với \(k=48,n=200\):

\[
\hat p=0{,}24.
\]

### 4.1. Khoảng Wald thường gặp nhưng có giới hạn

Công thức Wald đối xứng:

\[
\hat p\pm z_{1-\alpha/2}
\sqrt{\frac{\hat p(1-\hat p)}{n}}.
\]

Với mức 95%, \(z_{0,975}\approx1{,}96\). Công thức dễ tính, nhưng có thể:

- Cho đầu mút **âm hoặc lớn hơn 1** khi tỷ lệ sát biên.
- Có độ bao phủ kém, nhất là với n nhỏ hoặc số thành công rất ít.
- Cho khoảng **[0,0] khi k=0**, một kết quả không hợp lý để diễn giải bất định của tỷ lệ chưa biết.

Không lấy quy tắc “n lớn hơn 30” làm giấy phép tự động dùng Wald: cần xét **số thành công và thất bại thực tế**, không chỉ tổng n.

### 4.2. Khoảng Wilson score

Với \(z=z_{1-\alpha/2}\), đặt:

\[
d=1+\frac{z^2}{n}.
\]

Tâm Wilson:

\[
c=\frac{\hat p+z^2/(2n)}{d}.
\]

Bán kính:

\[
h=\frac{z}{d}
\sqrt{\frac{\hat p(1-\hat p)}{n}+\frac{z^2}{4n^2}}.
\]

Khoảng:

\[
CI_{\mathrm{Wilson}}=[c-h,c+h].
\]

Với **48/200**, khoảng Wilson hai phía 95% xấp xỉ:

\[
\boxed{[18{,}61\%;\,30{,}37\%]}.
\]

Đây là khoảng cho **tỷ lệ chuyển đổi trong quần thể mà thiết kế iid giả định đại diện**, không phải khoảng dự đoán chính xác số người sẽ chuyển đổi trong một tháng khác.

~~~python
import numpy as np
from scipy.stats import norm

def wilson_interval(k: int, n: int, confidence=0.95):
    if not (isinstance(k, int) and isinstance(n, int)):
        raise TypeError("k và n phải là số nguyên")
    if not (0 <= k <= n and n > 0):
        raise ValueError("Yêu cầu 0 <= k <= n và n > 0")
    if not 0 < confidence < 1:
        raise ValueError("confidence phải thuộc (0, 1)")

    z = norm.ppf((1 + confidence) / 2)
    p = k / n
    d = 1 + z**2 / n
    center = (p + z**2 / (2*n)) / d
    halfwidth = (
        z / d *
        np.sqrt(p*(1-p)/n + z**2/(4*n*n))
    )
    return center - halfwidth, center + halfwidth

low, high = wilson_interval(48, 200)

print(f"p-hat = {48/200:.2%}")
print(f"Wilson 95% = [{low:.2%}; {high:.2%}]")
# Wilson 95% ~ [18.61%; 30.37%]

assert 0 <= low < 0.24 < high <= 1
~~~

Trong code, **confidence=0.95** là độ tin cậy mong muốn, không phải xác suất kết quả kinh doanh sẽ đạt KPI.

### 4.3. Rất ít chuyển đổi: 1/20 và 0/20

Hai ví dụ sau **độc lập** với tập 48/200; không cộng chúng vào 200 người.

| Kịch bản nhỏ | Ước lượng điểm | Wilson 95% (xấp xỉ) |
| --- | ---: | ---: |
| **1/20** chuyển đổi | 5% | **[0,89%; 23,61%]** |
| **0/20** chuyển đổi | 0% | **[0%; 16,11%]** |

~~~python
for k, n in [(1, 20), (0, 20)]:
    low, high = wilson_interval(k, n)
    print(k, n, f"[{low:.2%}; {high:.2%}]")
~~~

**Không được diễn giải 0/20 thành tỷ lệ thật chắc chắn bằng 0.** Dữ liệu chỉ cho biết chưa ghi nhận chuyển đổi trong 20 người mẫu. Khoảng Wilson vẫn cho phép một tỷ lệ thật dương đáng kể.

Nếu hệ thống cần ngưỡng an toàn **một phía** (ví dụ “với độ tin cậy 95%, tỷ lệ lỗi không vượt quá bao nhiêu?”), cần xây **upper confidence bound một phía**, không tự lấy đầu trên của CI hai phía 95% rồi đổi nhãn thành “một phía 95%”. Hai cách phân bổ mức alpha khác nhau.

### 4.4. Clopper–Pearson: khoảng nhị thức “exact”

**Clopper–Pearson** đảo phép kiểm định nhị thức để tạo CI có độ bao phủ **ít nhất** mức danh nghĩa trong mô hình Binomial, thường **bảo thủ** vì tính rời rạc. “Exact” không có nghĩa khoảng luôn ngắn nhất hoặc mỗi p đều có độ bao phủ chính xác bằng 95%.

Trong Python có thể dùng SciPy:

~~~python
from scipy.stats import binomtest

for k, n in [(48, 200), (1, 20), (0, 20)]:
    ci = binomtest(k, n).proportion_ci(
        confidence_level=0.95, method="exact"
    )
    print(k, n, f"[{ci.low:.4f}; {ci.high:.4f}]")
~~~

**Chọn phương pháp nào?** Wilson thường là lựa chọn thực dụng để báo cáo một tỷ lệ. Clopper–Pearson đáng cân nhắc khi quy trình yêu cầu bảo đảm độ bao phủ **không thấp hơn** mức danh nghĩa dưới mô hình nhị thức, nhất là với dữ liệu thưa; đổi lại khoảng thường rộng hơn. Với dữ liệu có cụm, trọng số hoặc phụ thuộc, cả hai cách iid đều cần được xem lại.

## 5. Khoảng tin cậy của trung bình: t hay z?

Ở tình huống B, 12 booking hoàn tất có giá trị (nghìn VND):

\[
100,110,120,130,140,150,160,170,180,190,200,210.
\]

Đây là **12 giá trị dương được tạo để minh họa công thức**, có hình dạng đối xứng trong mẫu. Việc đối xứng trong 12 giá trị quan sát không chứng minh phân phối quần thể là Normal.

Tổng là **1.860 nghìn VND**, nên trung bình mẫu:

\[
\bar x=\frac{1.860}{12}=\boxed{155\ \text{nghìn VND/booking}}.
\]

Độ lệch chuẩn mẫu dùng mẫu số n−1:

\[
s=\sqrt{\frac{\sum_{i=1}^{n}(x_i-\bar x)^2}{n-1}}
=\sqrt{1.300}\approx36{,}06\ \text{nghìn VND}.
\]

Sai số chuẩn ước lượng trung bình:

\[
SE(\bar x)=\frac{s}{\sqrt{n}}
=\sqrt{\frac{1.300}{12}}
\approx10{,}41\ \text{nghìn VND}.
\]

### 5.1. Sigma quần thể không biết: khoảng Student t

Với **các quan sát độc lập, cùng phân phối Normal**, phương sai quần thể chưa biết, thống kê:

\[
\frac{\bar X-\mu}{S/\sqrt{n}}
\]

có phân phối Student t với **n−1 bậc tự do**. Khoảng hai phía 95%:

\[
CI_{\mu}
=\bar x\pm t_{0,975;\,n-1}\frac{s}{\sqrt n}.
\]

Với n=12, \(t_{0,975;11}\approx2{,}201\). Khoảng xấp xỉ:

\[
155\pm2{,}201\times10{,}41
\approx\boxed{[132{,}09;\,177{,}91]\ \text{nghìn VND/booking}}.
\]

**Cẩn trọng:** khoảng t là **chính xác theo mô hình Normal iid**. Bộ 12 số được dựng cố ý nên chỉ minh họa cơ chế tính; nếu phân phối quần thể thật lệch mạnh hoặc có đuôi nặng, n=12 có thể không đủ để đạt độ bao phủ mong muốn.

~~~python
import numpy as np
from scipy.stats import t

amounts_thousand_vnd = np.array(
    [100, 110, 120, 130, 140, 150,
     160, 170, 180, 190, 200, 210],
    dtype=float,
)

n = amounts_thousand_vnd.size
mean = amounts_thousand_vnd.mean()
s = amounts_thousand_vnd.std(ddof=1)
se = s / np.sqrt(n)
critical = t.ppf(0.975, df=n-1)

ci_t = (mean - critical * se, mean + critical * se)

print("n, mean, s, SE:", n, mean, s, se)
print(f"t CI 95%: [{ci_t[0]:.2f}; {ci_t[1]:.2f}] nghìn VND")

assert n == 12
assert np.isclose(mean, 155)
assert np.isclose(s**2, 1300)
assert ci_t[0] < mean < ci_t[1]
~~~

Nếu mục tiêu là **giá trị booking trung bình**, không được thay dữ liệu booking bằng toàn bộ người dùng đủ điều kiện hoặc ngược lại. Người không tạo booking không có “giá trị của một booking hoàn tất”; đó là một estimand khác, như tổng giá trị trên người đủ điều kiện.

### 5.2. Khi nào dùng z?

Khoảng z cho trung bình có dạng:

\[
\bar x\pm z_{0,975}\frac{\sigma}{\sqrt n},
\]

trong đó **\(\sigma\) là độ lệch chuẩn quần thể thực sự biết hoặc được xem là biết theo mô hình**, không phải một chữ khác của s.

Nếu dữ liệu iid Normal và \(\sigma\) được biết đáng tin, z CI là phù hợp. Trong phân tích kinh doanh, sigma thường **không được biết**, vì vậy dùng t CI với s là một lựa chọn thông dụng cho trung bình.

Với n lớn, t và z có giá trị tới hạn gần nhau, nhưng điều đó **không sửa lỗi chọn mẫu**, phụ thuộc theo người dùng, sai đơn vị hoặc phân phối có phương sai vô hạn.

### 5.3. “n ≥ 30 thì dùng z” là quy tắc thiếu điều kiện

Định lý giới hạn trung tâm có thể làm **phân phối của trung bình mẫu** gần Normal khi n tăng, nhưng tốc độ hội tụ phụ thuộc hình dạng phân phối và điều kiện xác suất.

Với giá trị booking **lệch phải mạnh**, vài giao dịch cực lớn hoặc dữ liệu từ các nhóm rất khác nhau:

- n = 30 có thể **chưa đủ**.
- Cần xem histogram, quantile, max, độ phân tán và số quan sát cực đoan.
- Có thể xem phân phối trung bình bằng mô phỏng hoặc phương pháp thiết kế phù hợp.
- Cần làm rõ liệu mục tiêu là **mean** hay **median/P90**.
- Không tự loại outlier chỉ để “thỏa điều kiện dùng t”.

Độ phù hợp của t CI là vấn đề **mô hình và thiết kế**, không chỉ là một ngưỡng số dòng.

## 6. So sánh hai tỷ lệ: dùng CI cho chênh lệch, không trừ hai CI

Giả sử **một tình huống so sánh độc lập** giữa hai nhóm người dùng đủ điều kiện:

| Nhóm | Số người | Số chuyển đổi | Tỷ lệ mẫu |
| --- | ---: | ---: | ---: |
| **Web** | 200 | 48 | **24%** |
| **App** | 200 | 68 | **34%** |

Đại lượng đích:

\[
\Delta=p_{App}-p_{Web}.
\]

Ước lượng điểm:

\[
\hat\Delta=0{,}34-0{,}24
=\boxed{0{,}10=10\text{ điểm phần trăm}}.
\]

**10 điểm phần trăm (pp)** là chênh lệch tuyệt đối, không đồng nghĩa với “App tăng 10% tương đối so với Web”. Mức chênh tương đối lấy Web làm mẫu số là \(0,10/0,24\approx41,67\%\).

### 6.1. Khoảng Newcombe–Wilson

Một lựa chọn hữu ích cho chênh lệch **hai tỷ lệ độc lập** là phương pháp **Newcombe** kết hợp khoảng Wilson riêng của từng tỷ lệ nhưng dùng công thức ghép độ bất định cho **hiệu**.

Nếu \([L_A,U_A]\) và \([L_W,U_W]\) là khoảng Wilson của mỗi nhóm, đặt:

\[
\hat\Delta=\hat p_A-\hat p_W.
\]

Đầu dưới Newcombe:

\[
\hat\Delta-
\sqrt{(\hat p_A-L_A)^2+(U_W-\hat p_W)^2}.
\]

Đầu trên:

\[
\hat\Delta+
\sqrt{(U_A-\hat p_A)^2+(\hat p_W-L_W)^2}.
\]

Trong ví dụ, CI hai phía 95% xấp xỉ:

\[
\boxed{[1{,}10;\,18{,}69]\text{ điểm phần trăm}}.
\]

~~~python
# Sử dụng hàm wilson_interval của mục 4.
p_app, p_web = 68/200, 48/200

l_app, u_app = wilson_interval(68, 200)
l_web, u_web = wilson_interval(48, 200)

delta = p_app - p_web

lower = delta - np.hypot(
    p_app - l_app,
    u_web - p_web,
)
upper = delta + np.hypot(
    u_app - p_app,
    p_web - l_web,
)

print(f"Chênh lệch điểm: {100*delta:.2f} pp")
print(f"Newcombe 95%: [{100*lower:.2f}; {100*upper:.2f}] pp")

assert lower < delta < upper
~~~

**Đừng trừ hai khoảng độc lập bằng cách lấy \(L_A-U_W\) và \(U_A-L_W\) rồi mặc định gọi đó là CI 95% của hiệu.** Một khoảng cho hiệu có phương pháp độ bao phủ riêng, phải chọn và công bố rõ.

Nếu hai tỷ lệ được đo trên **cùng người**, chẳng hạn “trước và sau” hoặc hai lựa chọn ghép cặp, phương pháp hai nhóm độc lập **không phù hợp**. Khi đó cần dùng các đếm theo **cặp bất đồng** và phương pháp ghép cặp phù hợp, ví dụ khung phân tích McNemar cho kết quả nhị phân.

### 6.2. CI không tự tạo bằng chứng nhân quả

Ngay cả khi khoảng Newcombe **không chứa 0**, điều đó không chứng minh App *gây ra* chuyển đổi tốt hơn. Nếu kênh do người dùng tự chọn, App có thể có nhiều người quay lại, sản phẩm khác, khu vực khác hoặc chiến dịch khác.

- **Liên hệ mô tả có khoảng tin cậy:** khác biệt theo nhóm được quan sát trong thiết kế mẫu.
- **Tác động nhân quả:** yêu cầu một can thiệp được định nghĩa và một chiến lược nhận dạng phù hợp, thường là phân nhóm ngẫu nhiên ở cấp người dùng.

Nếu đây là A/B test ngẫu nhiên của **một luồng giao diện A và B**, cần kiểm tra randomization, cỡ mẫu, cửa sổ 7 ngày, guardrail và kết quả theo nhóm **được gán**; không được thay nhãn Web/App quan sát bằng A/B nếu không có can thiệp thực.

### 6.3. Điều chỉnh nhiều lần so sánh

Nếu khảo sát nhiều kênh, nhiều nhóm người dùng, nhiều KPI và nhiều cửa sổ, xác suất có kết quả dương tính giả tăng lên. Khoảng tin cậy **từng phép** ở mức 95% không tự bảo đảm độ bao phủ đồng thời cho **mọi phép so sánh**.

Cần xác định outcome/so sánh chính, công bố những phần đã chọn sau EDA, và cân nhắc khoảng đồng thời hoặc phương pháp kiểm soát nhiều phép thử khi mục tiêu là xác nhận.

## 7. So sánh trung bình: nhóm độc lập khác dữ liệu ghép cặp

### 7.1. Hai nhóm độc lập và phương sai không bằng nhau: Welch t

Khi so trung bình giá trị booking ở hai nhóm độc lập, không nên mặc định hai phương sai bằng nhau. **Welch t CI** thường là điểm khởi đầu hợp lý nếu quan sát độc lập và phân phối/trung bình có xấp xỉ phù hợp.

Với trung bình \(\bar x_1,\bar x_2\), phương sai mẫu \(s_1^2,s_2^2\), cỡ mẫu \(n_1,n_2\):

\[
\widehat\Delta_\mu=\bar x_1-\bar x_2,
\]

\[
SE_{\mathrm{Welch}}
=\sqrt{\frac{s_1^2}{n_1}+\frac{s_2^2}{n_2}}.
\]

Bậc tự do xấp xỉ Welch–Satterthwaite:

\[
\nu=
\frac{
(s_1^2/n_1+s_2^2/n_2)^2
}{
(s_1^2/n_1)^2/(n_1-1)
+
(s_2^2/n_2)^2/(n_2-1)
}.
\]

Khoảng hai phía:

\[
\widehat\Delta_\mu
\pm t_{1-\alpha/2;\nu}SE_{\mathrm{Welch}}.
\]

~~~python
import numpy as np
from scipy.stats import t

# Đây là ví dụ độc lập, giá trị bằng nghìn VND/booking.
web_amount = np.array([100, 120, 140, 160, 180, 200], dtype=float)
app_amount = np.array([110, 150, 170, 190, 210, 250], dtype=float)

n_a, n_w = len(app_amount), len(web_amount)
mean_diff = app_amount.mean() - web_amount.mean()

v_a = app_amount.var(ddof=1) / n_a
v_w = web_amount.var(ddof=1) / n_w

se = np.sqrt(v_a + v_w)
df_welch = (v_a + v_w)**2 / (
    v_a**2 / (n_a - 1) + v_w**2 / (n_w - 1)
)

q = t.ppf(0.975, df=df_welch)
ci = (mean_diff - q*se, mean_diff + q*se)

print("App - Web:", mean_diff, "nghìn VND/booking")
print("Welch CI:", ci, "df:", df_welch)
~~~

**Lưu ý:** số booking ở đây rất ít và mức giá trị bị chọn giả lập, nên đây là hướng dẫn cách tính, **không là một nghiên cứu xác nhận**. Nếu nhiều booking thuộc cùng khách, giả định độc lập giữa các dòng booking có thể thất bại; cần mô hình hóa cụm user_id hoặc đổi đơn vị phân tích.

### 7.2. Đo trước/sau trên cùng đối tượng: CI ghép cặp

Nếu đo thời gian thao tác của **cùng sáu người** trước và sau một thay đổi giao diện, hai phép đo trong mỗi cặp có tương quan. Đúng estimand là trung bình **hiệu thời gian trong cặp**:

\[
D_i=T_{\mathrm{before},i}-T_{\mathrm{after},i}.
\]

Nếu \(D_i>0\), thao tác sau nhanh hơn. Khoảng paired t:

\[
\bar D\pm t_{0,975;n-1}\frac{s_D}{\sqrt n}.
\]

~~~python
before_min = np.array([18, 22, 20, 17, 25, 19], dtype=float)
after_min  = np.array([15, 20, 18, 18, 21, 16], dtype=float)

diff = before_min - after_min

n = len(diff)
se_diff = diff.std(ddof=1) / np.sqrt(n)
q = t.ppf(0.975, df=n-1)
ci_paired = (
    diff.mean() - q*se_diff,
    diff.mean() + q*se_diff,
)

print("Chênh lệch mỗi cặp:", diff.tolist())
print("Mean trước - sau:", diff.mean(), "phút")
print("Paired t CI:", ci_paired)
~~~

Đây là **CI mô tả chênh lệch trước/sau**; nếu dữ liệu không có thiết kế đối chứng phù hợp, thay đổi theo thời gian hoặc hiệu ứng học thao tác có thể gây nhiễu. Ghép cặp không tự tạo bằng chứng nhân quả.

Nếu phân phối **chênh lệch D** lệch mạnh hoặc có ngoại lệ với cỡ mẫu rất nhỏ, CI t của mean D có thể không đạt độ bao phủ mong muốn. Phương pháp cho median difference hoặc bootstrap theo **cặp** có thể được cân nhắc tùy estimand. **Không bootstrap riêng hai cột trước và sau**, vì như vậy sẽ phá cặp.

## 8. Đếm sự kiện theo thời gian: khoảng Poisson rate

Tình huống C có **k = 18 sự kiện hỗ trợ** trên **T = 600 giờ-người theo dõi**. Đại lượng đích là **số sự kiện trên một đơn vị exposure**, không phải tỷ lệ phần trăm người có sự kiện.

Ước lượng tốc độ:

\[
\hat\lambda=\frac{k}{T}
=\frac{18}{600}
=0{,}03\ \text{sự kiện/giờ-người}.
\]

Tính trên **100 giờ-người**:

\[
100\hat\lambda=\boxed{3\ \text{sự kiện/100 giờ-người}}.
\]

Nếu số sự kiện theo exposure tuân **Poisson với cường độ không đổi**, có thể dùng khoảng exact qua phân phối chi-bình phương.

Với CI hai phía \(1-\alpha\):

\[
L=
\begin{cases}
0, & k=0,\\[2mm]
\frac{\chi^2_{\alpha/2;\,2k}}{2T}, & k>0,
\end{cases}
\]

\[
U=\frac{\chi^2_{1-\alpha/2;\,2(k+1)}}{2T}.
\]

Ký hiệu \(\chi^2_{q;d}\) là **phân vị q của phân phối chi-bình phương với d bậc tự do**. Kết quả luôn không âm.

Với **18 sự kiện / 600 giờ-người**, khoảng hai phía 95% xấp xỉ:

\[
\boxed{[1{,}78;\,4{,}74]\ \text{sự kiện/100 giờ-người}}.
\]

~~~python
from scipy.stats import chi2

events = 18
exposure_hours = 600.0
alpha = 0.05

rate_per_hour = events / exposure_hours

lower = (
    0.0 if events == 0
    else 0.5 * chi2.ppf(alpha/2, 2*events) / exposure_hours
)

upper = (
    0.5 * chi2.ppf(1-alpha/2, 2*(events+1))
    / exposure_hours
)

print(f"Rate: {100*rate_per_hour:.2f} sự kiện/100 giờ-người")
print(f"Poisson CI 95%: [{100*lower:.2f}; {100*upper:.2f}]")
~~~

### 8.1. Không có sự kiện vẫn không có nghĩa rủi ro bằng 0

Trong ví dụ độc lập **k=0** trên T=600 giờ-người:

- Ước lượng điểm của rate là 0.
- Khoảng Poisson **hai phía 95%** có đầu dưới 0 và đầu trên dương.
- Đầu trên hai phía khác đầu trên của **cận một phía 95%**.

Nếu chỉ quan tâm giới hạn trên với độ tin cậy một phía 95%, mô hình Poisson cho **k=0** có nghiệm:

\[
e^{-\lambda T}=0{,}05
\quad\Rightarrow\quad
\lambda_{\mathrm{upper,1side}}
=-\frac{\ln(0{,}05)}{T}.
\]

Ở T=600, cận trên một phía xấp xỉ **0,50 sự kiện/100 giờ-người**. Cận hai phía 95% là khoảng **0,61 sự kiện/100 giờ-người**. Không hoán đổi hai mức bảo đảm.

### 8.2. Giả định Poisson có thể không phù hợp

- Các yêu cầu hỗ trợ có thể **cụm theo người, thiết bị hoặc giờ cao điểm**.
- Cường độ có thể thay đổi theo ngày, loại sản phẩm hoặc chiến dịch.
- Một lỗi hệ thống có thể gây hàng loạt sự kiện liên quan nhau (**overdispersion**).

Khi các giả định không đạt, khoảng Poisson đơn giản có thể quá hẹp. Có thể cân nhắc Negative Binomial, mô hình hiệu ứng ngẫu nhiên, sai số chuẩn theo cụm hoặc phương pháp theo thời gian phù hợp. Đừng dùng rate CI trên số sự kiện nếu estimand là **tỷ lệ người có ít nhất một sự kiện**, vì đó là tham số khác.

## 9. Trung bình lệch phải, median và phân vị: bootstrap dùng ở đâu?

Giá trị booking, thời gian xử lý và số tiền hoàn trả có thể **lệch phải**, có giá trị 0 hoặc một vài quan sát rất lớn.

### 9.1. Mục tiêu là mean, median hay P90?

- **Mean:** trung bình có trọng số bằng nhau trên đơn vị quan sát; nhạy với đuôi lớn.
- **Median/P50:** mốc giữa phân phối.
- **P90:** mốc phân vị cao, thường cần nhiều dữ liệu để ổn định.
- **Rate hoặc tỷ lệ:** có mẫu số riêng, không thay bằng một phân vị.

Một **t CI cho mean** không phải CI cho **median**. Nếu KPI cần ngưỡng P90 trải nghiệm người dùng, phải chọn phương pháp CI cho **quantile** phù hợp.

### 9.2. Bootstrap phi tham số

Với một mẫu gồm n quan sát mà có thể xem là **độc lập và đại diện theo thiết kế**, bootstrap cơ bản:

1. Giữ mẫu gốc n quan sát.
2. Rút **n giá trị có hoàn lại từ mẫu gốc**.
3. Tính cùng một thống kê (mean, median, P90...) trên mẫu bootstrap.
4. Lặp B lần để có phân phối bootstrap của thống kê.
5. Xây CI theo một phương pháp được xác định: percentile, basic, BCa hoặc phương pháp khác.

Ví dụ minh họa CI percentile bootstrap của **median**:

~~~python
import numpy as np

sample_amount = np.array(
    [80, 100, 120, 130, 145, 160,
     180, 200, 220, 260, 300, 500],
    dtype=float,
)

rng = np.random.default_rng(20261215)
B = 5000

bootstrap_medians = np.empty(B)

for b in range(B):
    resample = rng.choice(
        sample_amount, size=len(sample_amount), replace=True
    )
    bootstrap_medians[b] = np.median(resample)

point_median = np.median(sample_amount)
ci_percentile = np.quantile(
    bootstrap_medians, [0.025, 0.975]
)

print("Median mẫu:", point_median, "nghìn VND")
print("Percentile bootstrap CI:", ci_percentile)
~~~

Đây là **ví dụ riêng**, không cộng dữ liệu vào 12 booking tình huống B. Với n chỉ 12, median bootstrap là thống kê rời rạc theo các giá trị có sẵn; khoảng percentile có thể thiếu ổn định và **không bảo đảm 95% độ bao phủ**.

### 9.3. Những giới hạn của bootstrap

- Bootstrap **không sinh ra các giá trị mới ngoài những giá trị đã quan sát** trong resampling phi tham số thông thường.
- Với **sự kiện cực hiếm** hoặc P99 trong mẫu nhỏ, bootstrap có thể không thấy đuôi thật.
- Bootstrap từng dòng **không giữ cấu trúc phụ thuộc** của nhiều booking trong một người.
- Bootstrap trên mẫu bị lệch chọn **không sửa được thiên lệch khung mẫu**.
- Bootstrap percentile không luôn đạt độ bao phủ tốt; BCa hoặc các phương pháp khác đôi khi phù hợp hơn, nhưng cần kiểm tra điều kiện áp dụng.
- Khi estimand là mean trên dữ liệu có **đuôi nặng và phương sai rất lớn**, bootstrap thường không phải giải pháp kỳ diệu; có thể cần mô hình đuôi, robust inference hoặc thu thêm dữ liệu.

**Nếu muốn CI cho một phân vị**, ngoài bootstrap, có thể dùng khoảng từ **order statistics** dựa trên phân phối Binomial dưới giả định mẫu iid liên tục. Với P90/P95 ở n rất nhỏ, khả năng chọn một khoảng hữu hạn và hẹp với bao phủ tốt có thể bị hạn chế.

## 10. Cỡ mẫu: điều gì cần kiểm tra ngoài con số n?

Không có quy tắc duy nhất “n nhỏ dùng t, n lớn dùng z” áp dụng cho mọi estimand.

### 10.1. Đối với một tỷ lệ

Hãy nhìn cả:

- n người đủ điều kiện.
- k người chuyển đổi và n−k người không chuyển đổi.
- Tỷ lệ có gần 0 hoặc 1 không.
- Có người xuất hiện nhiều lần không.
- Dữ liệu có trọng số hoặc lấy mẫu theo cụm không.

**200 người có 1 sự kiện** khác rất nhiều **200 người có 100 sự kiện** về thông tin ở gần ranh giới, dù n bằng nhau. Khoảng Wilson/exact xử lý nhiều vấn đề tại biên tốt hơn Wald, nhưng vẫn cần đúng giả định mẫu.

### 10.2. Đối với trung bình

Hãy nhìn:

- n quan sát **độc lập thực sự**.
- Độ lệch, ngoại lệ, độ nặng của đuôi.
- Phân phối trung bình lấy mẫu hoặc khả năng áp dụng CLT.
- Sự khác biệt về phương sai giữa các nhóm.
- Mục tiêu mean hay một chỉ số khác.

Nếu giá trị tiền rất lệch, một vài đơn cực lớn có thể quyết định trung bình. Có thể báo cả mean, median, P90 và CI của chỉ số được chỉ định, không được tự thay mean bằng median rồi giữ nguyên định nghĩa KPI.

### 10.3. Đối với sự kiện hiếm

- Đếm **số sự kiện**, không chỉ exposure.
- Nếu k=0 hoặc rất nhỏ, xấp xỉ chuẩn đơn giản thường không đáng tin.
- Dùng khoảng exact hoặc phương pháp chuyên biệt.
- Dữ liệu không có sự kiện **không chứng minh rate thật bằng 0**.

### 10.4. Đối với thiết kế khảo sát phức tạp

Mẫu n=1.000 từ **10 cụm gồm những người có hành vi giống nhau** có thể chứa ít thông tin độc lập hơn n=1.000 chọn SRS. Với trọng số rất không đều, **cỡ mẫu hiệu quả** cũng có thể thấp hơn số hàng.

Không lấy một ngưỡng n để bỏ qua **design effect (DEFF)**, autocorrelation hoặc trọng số.

## 11. Hiệu chỉnh quần thể hữu hạn, phân tầng và cụm

### 11.1. Lấy mẫu không hoàn lại từ một quần thể hữu hạn

Nếu rút ngẫu nhiên **n người khác nhau từ N người cố định**, phương sai ước lượng trung bình theo thiết kế SRSWOR là:

\[
\operatorname{Var}(\bar Y)
=\left(1-\frac nN\right)\frac{S^2}{n},
\]

với \(S^2\) là phương sai của **quần thể hữu hạn có mẫu số N−1**. Với dữ liệu mẫu, thay S² bằng **s² có mẫu số n−1** để ước lượng.

Thừa số \(1-n/N\) là **finite population correction** trong dạng công thức này. Nếu n/N đáng kể, không nên dùng CI iid có hoàn lại mà bỏ qua thiết kế. Khi n=N và đo lường chính xác, **sai số chọn mẫu đối với chính quần thể hữu hạn bằng 0**; sai số đo lường và bất định về người dùng tương lai vẫn có thể tồn tại.

### 11.2. Lấy mẫu phân tầng

Nếu quần thể gồm 80% người mới và 20% người quay lại nhưng mẫu tuyển **50% mỗi nhóm**, tỷ lệ tổng hợp thô có thể không đại diện cho quần thể mục tiêu.

Ước lượng có trọng số:

\[
\hat p_{\mathrm{strat}}
=\sum_h W_h\hat p_h,\qquad
W_h=\frac{N_h}{N}.
\]

Phương sai/CI phải phản ánh **cỡ mẫu riêng trong mỗi tầng**, tỷ trọng quần thể và việc lấy mẫu trong tầng có hoàn lại hay không. Không tính Wilson trên tỷ lệ gộp đã trọng số như thể nó có một cặp k/n nguyên và mẫu iid đơn giản.

### 11.3. Lấy mẫu cụm và nhiều booking/người

Nếu cùng một user_id tạo nhiều booking, biến kết quả ở các dòng **không độc lập** như các user_id khác nhau. Nếu đơn vị cần phân tích là người, có thể **tổng hợp về một dòng/user_id** trước khi ước lượng.

Khi cần giữ nhiều giao dịch/người, dùng mô hình, **cluster-robust SE** hoặc bootstrap theo cụm phù hợp. Trong thử nghiệm phân nhóm ngẫu nhiên ở **cấp cửa hàng**, không dùng số khách trong cửa hàng làm số đơn vị random hóa độc lập.

Các phương pháp survey-weighted, cluster-robust hoặc phân cấp cần biết cụ thể **thiết kế nghiên cứu**. Đừng chọn phương pháp một cách tự động chỉ từ tên cột hoặc số dòng.

## 12. Kiểm tra độ bao phủ bằng mô phỏng

Một CI tốt cần được đánh giá qua **nhiều mẫu có thể xảy ra** theo giả định đã chọn. Mô phỏng giúp phân biệt:

- **Cỡ mẫu n:** số người trong một lần lấy mẫu.
- **Số lần mô phỏng B:** số lần xây CI, dùng để xấp xỉ độ bao phủ.
- **Tham số thật p:** cố định trong mô phỏng.
- **Coverage:** tỷ lệ trong B khoảng chứa p.

Ví dụ so sánh Wilson và Wald khi **n=20, p thật = 0,05**, một trường hợp rủi ro gần biên:

~~~python
import numpy as np

rng = np.random.default_rng(20261216)

p_true = 0.05
n = 20
B = 5000

counts = rng.binomial(n=n, p=p_true, size=B)
p_hats = counts / n

# Wald CI có cắt về [0,1]; việc cắt không tự sửa coverage.
wald_se = np.sqrt(p_hats * (1-p_hats) / n)
wald_lower = np.maximum(0.0, p_hats - 1.96*wald_se)
wald_upper = np.minimum(1.0, p_hats + 1.96*wald_se)

wilson_bounds = [
    wilson_interval(int(k), n) for k in counts
]
wilson_lower = np.array([a for a, b in wilson_bounds])
wilson_upper = np.array([b for a, b in wilson_bounds])

wald_covered = (
    (wald_lower <= p_true) & (p_true <= wald_upper)
)
wilson_covered = (
    (wilson_lower <= p_true) & (p_true <= wilson_upper)
)

print("Wald coverage mô phỏng:", wald_covered.mean())
print("Wilson coverage mô phỏng:", wilson_covered.mean())
~~~

Chạy thêm nhiều hạt giống hoặc tăng B để giảm **nhiễu Monte Carlo**. **Độ bao phủ thực** còn chịu ảnh hưởng bởi tính rời rạc và phương pháp; không đòi kết quả bằng chính xác 95% trong 5.000 lần mô phỏng.

Việc tăng **B** không làm mẫu n=20 có nhiều thông tin hơn. Muốn cải thiện độ chính xác ước lượng thực tế cần cải thiện n, thiết kế lấy mẫu hoặc chất lượng dữ liệu, không phải chỉ chạy nhiều vòng mô phỏng.

## 13. Thực hành R: tính lại các khoảng từ cùng dữ liệu

Ví dụ dùng **base R**, chạy riêng được. Không cần tệp dữ liệu hoặc mã Python.

### 13.1. Tỷ lệ nhị thức: exact và Wilson

~~~r
# Tình huống A: 48/200 người chuyển đổi.
result_exact <- binom.test(
  x = 48, n = 200, conf.level = 0.95
)
print(result_exact$estimate)
print(result_exact$conf.int)

# Wilson do mình triển khai để đối chiếu với Python.
wilson_interval <- function(k, n, confidence = 0.95) {
  stopifnot(
    length(k) == 1L, length(n) == 1L,
    n > 0, k >= 0, k <= n,
    confidence > 0, confidence < 1
  )

  z <- qnorm((1 + confidence) / 2)
  p <- k / n
  d <- 1 + z^2 / n
  center <- (p + z^2 / (2*n)) / d

  halfwidth <- (
    z / d *
    sqrt(p*(1-p)/n + z^2/(4*n^2))
  )

  c(lower = center - halfwidth, upper = center + halfwidth)
}

wilson_interval(48, 200)
wilson_interval(1, 20)
wilson_interval(0, 20)
~~~

Hàm **binom.test** cho khoảng nhị thức exact; hàm Wilson tự viết có thể đối chiếu với mã Python. Cả hai dùng mức 95% hai phía mặc định trong các ví dụ này.

### 13.2. Trung bình: t CI

~~~r
# Tình huống B, đơn vị nghìn VND/booking.
amounts <- seq(100, 210, by = 10)

stopifnot(length(amounts) == 12L)
stopifnot(mean(amounts) == 155)

mean(amounts)   # 155
sd(amounts)     # ~36.06

result_t <- t.test(
  amounts, conf.level = 0.95
)

print(result_t$conf.int)
# Khoảng xấp xỉ [132.09; 177.91] nghìn VND.
~~~

Trong R, **sd()** dùng mẫu số n−1. Đối chiếu số liệu không nên dùng giá trị std với mẫu số n (NumPy ddof=0) rồi kết luận hai ngôn ngữ cho khoảng khác nhau một cách không giải thích được.

### 13.3. Hai trung bình độc lập và ghép cặp

~~~r
web_amount <- c(100, 120, 140, 160, 180, 200)
app_amount <- c(110, 150, 170, 190, 210, 250)

# Welch t: nhóm độc lập, không giả định phương sai bằng nhau.
welch <- t.test(
  app_amount, web_amount,
  var.equal = FALSE,
  conf.level = 0.95
)

print(welch$estimate)
print(welch$conf.int)

before_min <- c(18, 22, 20, 17, 25, 19)
after_min  <- c(15, 20, 18, 18, 21, 16)

# Paired t: cùng một người ở mỗi cặp trước/sau.
paired <- t.test(
  before_min, after_min,
  paired = TRUE,
  conf.level = 0.95
)

print(paired$estimate)
print(paired$conf.int)
~~~

Hàm **t.test(x, y, paired=TRUE)** tính chênh lệch theo thứ tự **x−y**; phải đối chiếu thứ tự người giữa hai vector để tránh ghép sai.

### 13.4. Rate Poisson

~~~r
# Tình huống C, độc lập với những tập dữ liệu khác.
events <- 18
exposure_hours <- 600

result_poisson <- poisson.test(
  x = events,
  T = exposure_hours,
  conf.level = 0.95
)

cat("Rate theo giờ:", events / exposure_hours, "\n")
cat(
  "Rate theo 100 giờ:", 100 * events / exposure_hours,
  "\n"
)

print(100 * result_poisson$conf.int)
# Khoảng 95% xấp xỉ [1.78; 4.74] sự kiện/100 giờ.
~~~

Nếu mã hoặc tệp import ghi thời gian bằng **phút** nhưng biến mang tên **hours**, rate sẽ sai 60 lần. Một CI được tính chính xác về mặt toán học vẫn sai **đơn vị nghiệp vụ** nếu exposure không được chuẩn hóa.

## 14. Bản kiểm cho người phân tích trước khi giao báo cáo

| Câu hỏi | Phải trả lời được trước khi tin CI |
| --- | --- |
| **Estimand là gì?** | Trung bình, tỷ lệ, chênh lệch, tốc độ, phân vị hay tác động can thiệp? |
| **Đơn vị quan sát?** | Người dùng, booking, cửa hàng, ngày hoặc cặp đo? |
| **Quần thể mục tiêu?** | Ai có cơ hội vào mẫu, phạm vi thời gian và trạng thái dữ liệu nào? |
| **Mẫu số và exposure?** | Người đủ điều kiện, booking completed, người-giờ hay số khác? |
| **Sự kiện hiếm?** | k, n−k hoặc số count có đủ để dùng xấp xỉ mong muốn? |
| **Phân phối và ngoại lệ?** | Normal, lệch phải, zero-inflated, có nhiều giá trị cực đoan? |
| **Thiết kế phụ thuộc?** | Độc lập, ghép cặp, phân tầng, cụm, trọng số hoặc không hoàn lại? |
| **Phương pháp được nêu rõ?** | Wilson, exact, t, z, Welch, Newcombe, Poisson, bootstrap hay survey CI? |
| **Khoảng hai phía hay một phía?** | Mức alpha được phân bổ đúng theo câu hỏi quyết định? |
| **Mức bất định thực tế?** | CI rộng bao nhiêu so với ngưỡng chênh lệch đáng quan tâm? |
| **Dữ liệu đã đối soát?** | Khóa trùng, missing, chuyển đổi đủ ngày, đơn vị tiền/thời gian? |
| **Bằng chứng và kết luận?** | CI mô tả liên hệ, mô hình dự báo hay hiệu ứng nhân quả có thiết kế? |

Một báo cáo ngắn nên ghi kèm **đơn vị, n, số sự kiện (nếu có), phương pháp CI, mức tin cậy, cửa sổ dữ liệu và giới hạn**. Không chỉ đặt hai đầu mút vào một ô dashboard mà không có thông tin phương pháp.

## 15. Chuyển kết quả CI thành khuyến nghị có căn cứ

### 15.1. Ba cách kết luận thường gặp

**Một — Ước lượng mô tả còn bất định:**

> Trong 200 người dùng đủ điều kiện giả lập, có 48 người hoàn tất booking trong bảy ngày, tương ứng tỷ lệ mẫu 24%. Khoảng Wilson hai phía 95% xấp xỉ 18,61%–30,37% dưới mô hình người dùng độc lập. Cần theo dõi thêm để thu hẹp bất định nếu mục tiêu vận hành đòi mức chính xác cao.

**Hai — Khác biệt nhóm nhưng chưa kết luận nguyên nhân:**

> App có tỷ lệ mẫu 34% so với 24% của Web trong hai nhóm độc lập giả lập. Chênh lệch 10 điểm phần trăm, CI Newcombe xấp xỉ 1,10–18,69 điểm phần trăm. Điều này chỉ cho thấy khác biệt quan sát dưới giả định thiết kế; cần kiểm soát cơ cấu người dùng hoặc thiết kế thử nghiệm ngẫu nhiên trước khi quy kết nguyên nhân cho kênh.

**Ba — Không có sự kiện không đồng nghĩa không có rủi ro:**

> Trong một khoảng theo dõi không có sự kiện hỗ trợ, ước lượng tốc độ bằng 0. Tuy nhiên, cận trên tin cậy còn dương; cần xem exposure và chọn đúng cận một phía hay CI hai phía trước khi tuyên bố mức rủi ro đã được khống chế.

### 15.2. Ý nghĩa thống kê khác ý nghĩa kinh doanh

Một khoảng chênh lệch có thể loại 0 nhưng vẫn chứa nhiều mức hiệu quả từ nhỏ tới lớn. Để quyết định:

1. Đặt trước **ngưỡng thay đổi đáng quan tâm** (ví dụ tối thiểu 3 điểm phần trăm).
2. Xem **toàn bộ CI** so với ngưỡng, không chỉ p-value.
3. Cân nhắc **chi phí, guardrail, độ bền qua kỳ, sai lệch mẫu**.
4. Nêu rõ mức độ hỗ trợ của dữ liệu: mô tả, dự báo hay tác động.
5. Nếu khoảng rộng tới mức cho phép cả lợi ích và thiệt hại lớn, **chưa đủ độ chính xác để quyết định** dù điểm ước lượng hấp dẫn.

Khi người phân tích cần “chứng minh hai cách làm tương đương”, không được dùng kiểm định khác biệt có p-value lớn. Cần một **thiết kế tương đương / không thua kém** với biên đã chốt và CI phù hợp.

## 16. Bài tập thực hành

Các bài sau sử dụng **dữ kiện riêng trong chính đề**. Những tình huống độc lập được giữ tách biệt, không tự cộng các mẫu với nhau.

### Bài 1 — Chọn phương pháp cho một tỷ lệ

Có **48 người chuyển đổi trong 200 người đủ điều kiện**. Tỷ lệ mẫu là bao nhiêu? Nên chọn Wilson hay Wald làm mặc định để báo cáo CI 95%, và tại sao? Nêu điều kiện về user_id và cửa sổ theo dõi.

### Bài 2 — Số sự kiện rất ít

Một nhóm độc lập có **1 người chuyển đổi trong 20 người**; nhóm khác không có ai chuyển đổi trong 20 người. Hãy tìm các khoảng Wilson 95% trong bài và giải thích vì sao không được kết luận tỷ lệ quần thể của nhóm thứ hai chắc chắn bằng 0.

### Bài 3 — Trung bình và t

Mẫu 12 giá trị booking (nghìn VND) là 100, 110, ..., 210.

1. Tính mean, s và SE.
2. Với \(t_{0,975;11}\approx2,201\), tính CI hai phía 95%.
3. Vì sao không được coi khoảng này là khoảng dự đoán giá trị của một booking mới?

### Bài 4 — Trung bình lệch phải

Một nhóm có 12 booking, trong đó 11 booking khoảng 100–200 nghìn VND nhưng một booking tới 5 triệu VND. Người phân tích lấy ngay t CI của mean và nói khoảng chắc chắn có bao phủ đúng 95%. Điều gì thiếu trong lập luận? Có nên tự xóa booking lớn không?

### Bài 5 — Chênh lệch hai tỷ lệ

App có 68/200 người chuyển đổi, Web có 48/200. Tính chênh lệch tuyệt đối và tương đối. Với CI Newcombe xấp xỉ [1,10; 18,69] điểm phần trăm, liệu có đủ căn cứ khẳng định App **gây tăng** chuyển đổi không? Cần điều kiện hoặc thiết kế bổ sung nào?

### Bài 6 — Independent và paired

Hai nhóm độc lập có giá trị booking khác nhau; một nghiên cứu khác đo thời gian trước/sau trên cùng sáu người. Nên cân nhắc CI nào cho mỗi nghiên cứu? Vì sao không thể bootstrap từng cột trước/sau một cách độc lập rồi gọi là bootstrap ghép cặp?

### Bài 7 — Poisson và exposure

Có 18 sự kiện trong 600 giờ-người theo dõi.

1. Tính rate trên một giờ và 100 giờ.
2. Nêu loại CI phù hợp nếu cơ chế Poisson đủ hợp lý.
3. Kể hai tình huống khiến khoảng Poisson đơn giản có thể quá hẹp.

### Bài 8 — Bootstrap và phân vị

Một mẫu có 12 giá trị booking và nhóm muốn báo P90. Vì sao không sử dụng t CI của mean? Bootstrap percentile có đủ để bảo đảm độ bao phủ 95% hay không? Nêu một phương pháp hoặc kiểm tra bổ sung.

### Bài 9 — Lấy mẫu không hoàn lại

Lấy n=100 người ngẫu nhiên từ N=1.000 người đã định nghĩa cố định. Khi nào cần cân nhắc FPC? Nếu lấy hết N người và tất cả kết quả đều đo đúng, sai số chọn mẫu đối với chính quần thể N còn bao nhiêu? Sai số về tương lai có nhất thiết hết không?

### Bài 10 — Phân tầng và cụm

Quần thể có 80% người new, 20% returning; mẫu lại có 50% mỗi nhóm. Một nhà phân tích tính Wilson CI trực tiếp trên tỷ lệ gộp thô và báo cho toàn quần thể. Vấn đề là gì? Nếu nhiều booking cùng user_id hoặc nhiều người cùng cụm, cần thay đổi cách ước lượng bất định ra sao?

### Bài 11 — Diễn giải khoảng tin cậy

Chọn phát biểu hợp lý:

- (a) “Khoảng 95% của trung bình nghĩa là 95% booking sẽ nằm trong khoảng.”
- (b) “Nếu lập cùng loại CI trên nhiều mẫu dưới cùng giả định, phương pháp hướng tới bao phủ tham số thật khoảng 95% số lần.”
- (c) “CI hẹp chứng minh dữ liệu không có thiên lệch.”
- (d) “p-value > 0,05 chứng minh hai nhóm giống nhau.”

### Bài 12 — Viết khuyến nghị

Một nhóm báo tỷ lệ chuyển đổi 24%, Wilson 95% khoảng 18,61–30,37% từ 200 người, rồi đề xuất “chi 100% ngân sách vì tỷ lệ chắc chắn trên 20%”. Hãy viết lại thành một khuyến nghị cân bằng, nhấn mạnh khoảng tin cậy bao gồm giá trị dưới 20%, cỡ mẫu và nhu cầu xác nhận hiệu quả thực tế.

### Gợi ý tự đối chiếu

1. **Bài 1:** \(\hat p=48/200=24\%\). Wilson 95% **[18,61%;30,37%]** xấp xỉ; thường ưu tiên hơn Wald vì có độ bao phủ tốt hơn ở nhiều trường hợp, đặc biệt sát biên. Mỗi user_id một dòng; tất cả người đã đủ 7 ngày theo dõi.
2. **Bài 2:** 1/20: Wilson khoảng **[0,89%;23,61%]**. 0/20: khoảng **[0%;16,11%]**. Không có thành công trong mẫu nhỏ không chứng minh tham số bằng 0.
3. **Bài 3:** Mean **155**, phương sai mẫu **1.300**, \(s=\sqrt{1300}\approx36,06\), \(SE\approx10,41\) nghìn VND. CI t **[132,09;177,91] nghìn VND/booking**. Đây là CI cho **trung bình**, không phải khoảng dự đoán một booking riêng lẻ.
4. **Bài 4:** Với n=12 và đuôi rất nặng, khoảng t không tự bảo đảm đúng 95% nếu phân phối quần thể không Normal. Cần kiểm tra nguồn của booking lớn, shape, độ nhạy và phương pháp phù hợp; không xóa một giao dịch hợp lệ chỉ để cải thiện biểu đồ.
5. **Bài 5:** Chênh lệch **34%−24%=10 pp**; tương đối **10/24≈41,67%** nếu lấy Web làm nền. Khoảng Newcombe không chứa 0 trong mô hình nhóm độc lập, nhưng **không chứng minh nhân quả**. Cần kiểm tra cơ cấu và, nếu mục tiêu là tác động, dùng một can thiệp xác định cùng thiết kế nhận dạng như A/B ngẫu nhiên phù hợp.
6. **Bài 6:** Nhóm độc lập: cân nhắc **Welch t**; trước/sau trên cùng người: **paired t trên các hiệu trong cặp** nếu phù hợp. Bootstrap phải rút **các cặp đối tượng**, giữ liên hệ giữa hai lần đo.
7. **Bài 7:** Rate **18/600=0,03 sự kiện/giờ-người**, hay **3 sự kiện/100 giờ-người**. Dùng **Poisson exact rate CI** nếu giả định phù hợp, khoảng 95% **[1,78;4,74] sự kiện/100 giờ-người**. Dữ liệu cụm theo người hoặc giờ cao điểm, rate thay đổi/overdispersion có thể làm mô hình Poisson đơn giản sai.
8. **Bài 8:** P90 là **phân vị**, không phải mean. Bootstrap percentile ở n=12 có thể không ổn định hoặc không đạt độ bao phủ danh nghĩa; xem **order-statistic CI**, tăng n hoặc phương pháp quantile phù hợp cùng kiểm tra độ nhạy.
9. **Bài 9:** Cân nhắc FPC khi n/N đáng kể và mục tiêu là **quần thể hữu hạn** lấy mẫu không hoàn lại. Với n=N, sai số **do chọn mẫu** bằng 0 nếu mọi giá trị đều biết đúng, nhưng không xóa lỗi đo và bất định với kỳ tương lai.
10. **Bài 10:** Tỷ trọng mẫu 50/50 không giống quần thể 80/20, nên tỷ lệ thô và CI iid không đại diện trực tiếp toàn quần thể; cần **ước lượng có trọng số/phân tầng và phương sai theo thiết kế**. Nếu cùng user_id/cụm lặp, dùng phương pháp xử lý phụ thuộc.
11. **Bài 11:** Đáp án **(b)**. Các câu (a), (c), (d) lần lượt nhầm CI mean với prediction interval, nhầm độ chính xác với thiếu thiên lệch, và nhầm không bác bỏ H0 với bằng chứng tương đương.
12. **Bài 12:** Ví dụ hợp lệ: “Tỷ lệ mẫu 24% từ 200 người; Wilson 95% khoảng 18,61–30,37%, còn chứa cả mức dưới 20%. Chưa đủ cơ sở nói tỷ lệ chắc chắn vượt 20% hoặc bảo đảm hiệu quả của chi ngân sách. Cần xác nhận cơ cấu người dùng, kỳ theo dõi, chi phí/guardrail và thu thập thêm bằng chứng hoặc thử nghiệm can thiệp trước quyết định lớn.”

## Kết luận

**Chọn khoảng tin cậy là chọn một phương pháp phù hợp với đại lượng đích và cách dữ liệu được sinh ra**, không phải điền mọi KPI vào cùng công thức “ước lượng ± 1,96×SE”. Với tỷ lệ nhị phân, hãy cân nhắc **Wilson hoặc exact nhị thức**; với trung bình, phân biệt **t và z** theo kiến thức về phương sai và phân phối; với hai nhóm, xác định **độc lập hay ghép cặp**; với số sự kiện theo thời gian, chọn **rate Poisson** khi cơ chế phù hợp; với phân vị và dữ liệu lệch, xem **phương pháp chuyên biệt/ bootstrap** cùng giới hạn của chúng.

Trong DATA_ANALYTICS, cần kiểm tra **cỡ mẫu, số sự kiện, ranh giới tham số, quần thể, đơn vị quan sát, trọng số, cụm, dữ liệu thiếu và giả định thiết kế** trước khi diễn giải CI. Một khoảng được tính đúng kỹ thuật chỉ có giá trị kinh doanh khi nó đi kèm **định nghĩa KPI, mức độ bất định, giới hạn suy luận và ngưỡng quyết định**. Đó là nền tảng để khám phá, kiểm định, phân tích thử nghiệm, phân khúc và dự báo bằng Python hoặc R, cuối cùng đưa ra **khuyến nghị có căn cứ**.
