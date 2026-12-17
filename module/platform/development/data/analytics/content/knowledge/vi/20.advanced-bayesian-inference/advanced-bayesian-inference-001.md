# Prior, likelihood, posterior và quy tắc cập nhật bằng chứng

## Mục tiêu học tập

Trong chương **Suy luận Bayes nâng cao** của module **DATA_ANALYTICS**, một câu hỏi kinh doanh thường có dạng: “Sau khi quan sát thêm người dùng, chúng ta nên thay đổi mức tin tưởng về tỷ lệ chuyển đổi như thế nào?” hoặc “Xác suất tỷ lệ chuyển đổi thực sự vượt ngưỡng mục tiêu là bao nhiêu?”.

**Suy luận Bayes** cung cấp một khuôn khổ để cập nhật phân phối xác suất của các tham số khi xuất hiện bằng chứng mới. Ba thành phần then chốt là:

- **Prior (phân phối tiên nghiệm):** điều được mô hình hóa là hợp lý **trước khi dùng dữ liệu hiện tại**.
- **Likelihood (hàm hợp lý):** mức độ dữ liệu quan sát phù hợp với từng giá trị của tham số theo một **mô hình sinh dữ liệu**.
- **Posterior (phân phối hậu nghiệm):** phân phối của tham số **sau khi kết hợp prior và likelihood** bằng quy tắc Bayes.

Đích đến không chỉ là viết một phương trình, mà còn là chuyển kết quả sang các đại lượng hữu ích cho quản lý sản phẩm: xác suất vượt KPI, số booking kỳ vọng ở kỳ tới, sự nhạy cảm với prior, độ bất định và điều kiện nào khiến việc cập nhật không đáng tin cậy.

Sau bài này, bạn có thể:

1. Định nghĩa **tham số, dữ liệu, prior, likelihood, evidence và posterior** mà không nhầm chúng với xác suất của giả thuyết trong kiểm định tần suất.
2. Dùng **mô hình Beta–Binomial** để cập nhật tỷ lệ chuyển đổi, tính posterior mean, mode, credible interval và xác suất vượt ngưỡng.
3. Cập nhật **theo từng lô dữ liệu**, đối chiếu kết quả với cập nhật một lần và nhận biết lỗi **đếm bằng chứng hai lần**.
4. Phân biệt **posterior của tham số** với **posterior predictive** cho một nhóm người dùng tương lai.
5. Thực hiện **sensitivity analysis** với nhiều prior, hiểu hạn chế của prior có tính chủ quan và quản trị việc chọn prior.
6. Diễn giải **posterior odds và Bayes factor** trong một ví dụ giả thuyết rời rạc, không nhầm với p-value.
7. Thực hành bằng **Python/SciPy** và **R**, kiểm tra dữ liệu đầu vào, giả định và cách phát biểu khuyến nghị có căn cứ.

> **Dữ liệu trong bài là giả lập.** Các tỷ lệ và kết luận chỉ dùng để học phương pháp. Bài không trình bày kết quả của Rental App hay bất kỳ thử nghiệm thực tế nào. Khi dùng dữ liệu thật, cần thêm kiểm soát về đơn vị người dùng, tính độc lập, thiết kế thử nghiệm, sai lệch chọn mẫu và chất lượng sự kiện.

## 1. Câu hỏi kinh doanh: tỷ lệ chuyển đổi sau một đợt quan sát

Một nền tảng cho thuê muốn ước lượng:

> “Trong quần thể người dùng đủ điều kiện của cùng một điều kiện vận hành, xác suất một người hoàn tất ít nhất một booking trong vòng bảy ngày là bao nhiêu?”

Chúng ta chốt hợp đồng phân tích trước khi mở dữ liệu:

| Thành phần | Định nghĩa trong bài |
| --- | --- |
| **Đơn vị** | Một **user_id** duy nhất, không phải booking hay lượt truy cập |
| **t0** | Lần truy cập đủ điều kiện đầu tiên trong kỳ |
| **Outcome Y** | **1** nếu có ít nhất một booking hoàn tất trong khoảng từ t0 đến trước t0 + 7 ngày; **0** nếu không |
| **Mẫu số** | Tất cả người dùng đủ điều kiện đã được theo dõi đủ bảy ngày |
| **Tham số p** | Xác suất chuyển đổi của một người trong **quần thể và điều kiện vận hành được mô hình hóa** |
| **Dữ liệu D** | Số người đủ điều kiện n và số người chuyển đổi k |
| **Giả định mô hình cơ sở** | Mỗi Y là Bernoulli với cùng p; các Y độc lập có điều kiện theo p |
| **Mục đích** | Ước lượng p, lượng hóa bất định và dự báo cho nhóm người mới cùng điều kiện |

Trong mô hình cơ sở:

\[
Y_i\mid p\sim Bernoulli(p),\qquad i=1,\ldots,n.
\]

Các quan sát được xem là **độc lập có điều kiện theo p**, với cùng xác suất chuyển đổi. Đây là **giả định của mô hình**, không phải sự thật tự động về hành vi người dùng.

Nếu một người xuất hiện nhiều lần, nếu một nhóm được chọn vì đã có booking, hoặc nếu sản phẩm thay đổi mạnh giữa các đợt quan sát, mô hình có thể không phù hợp.

### Dữ liệu minh họa

Giả sử trong cùng một phạm vi hợp lệ có **200 user_id**, trong đó **48** chuyển đổi:

\[
n=200,\qquad k=48,\qquad n-k=152.
\]

Tỷ lệ mẫu là:

\[
\widehat p=\frac{k}{n}=\frac{48}{200}=\boxed{0{,}24=24\%}.
\]

**24% là thống kê mô tả mẫu.** Để nói về tham số p chưa biết, ta cần nêu giả định mô hình và cách biểu diễn bất định. Suy luận Bayes dùng prior và likelihood để xây posterior.

## 2. Công thức Bayes: mỗi thành phần đóng vai trò gì?

Dạng chung cho một tham số liên tục \(\theta\) và dữ liệu \(D\):

\[
\pi(\theta\mid D)
=\frac{p(D\mid\theta)\,\pi(\theta)}
{p(D)}.
\]

Trong đó:

| Ký hiệu | Tên | Ý nghĩa |
| --- | --- | --- |
| \(\theta\) | Tham số | Đại lượng chưa biết, ví dụ xác suất chuyển đổi p |
| \(\pi(\theta)\) | **Prior** | Mật độ xác suất của tham số trước D |
| \(p(D\mid\theta)\) | **Likelihood** | Xác suất/mật độ của dữ liệu D theo tham số \(\theta\), được xem như hàm của \(\theta\) |
| \(p(D)\) | **Evidence / marginal likelihood** | Xác suất/mật độ biên của D, dùng để chuẩn hóa |
| \(\pi(\theta\mid D)\) | **Posterior** | Phân phối của tham số sau khi đã quan sát D |

Với tham số liên tục, evidence được tính bằng cách tích phân:

\[
p(D)=\int p(D\mid\theta)\pi(\theta)\,d\theta.
\]

Với một tập giả thuyết rời rạc, phép tích phân được thay bằng **tổng**.

Trong nhiều bài toán, ta chỉ cần nhận ra:

\[
\boxed{\pi(\theta\mid D)\propto
p(D\mid\theta)\pi(\theta)}.
\]

Dấu **tỷ lệ với** có nghĩa nhân prior với likelihood rồi **chuẩn hóa để tổng xác suất hoặc diện tích bằng 1**. Không được bỏ bước chuẩn hóa nếu muốn dùng các giá trị như một phân phối xác suất hoàn chỉnh.

### 2.1. Bayes không phải “cộng số phần trăm”

Không thể cập nhật bằng công thức “posterior = (prior + tỷ lệ mẫu)/2” trừ khi có một mô hình đặc biệt dẫn đến đúng phép tính ấy.

Prior và dữ liệu mới có **độ bất định và mức thông tin khác nhau**; mô hình phải quyết định cách hai nguồn được kết hợp. Trong ví dụ Beta–Binomial, phép cập nhật sử dụng **tham số của phân phối**, không lấy trung bình hai tỷ lệ theo ý thích.

### 2.2. Likelihood không phải posterior

Hàm \(p(D\mid p)\) hỏi:

> “Nếu xác suất chuyển đổi bằng p, dữ liệu 48/200 sẽ phù hợp tới mức nào?”

Posterior \(\pi(p\mid D)\) hỏi:

> “Sau khi dùng dữ liệu 48/200 và prior đã chọn, phân phối của p là gì?”

Đổi chiều điều kiện mà không dùng công thức Bayes là lỗi cơ bản. Riêng **likelihood** chưa phải “xác suất p đúng”, vì p là đối số của hàm hợp lý chứ không phải sự kiện ngẫu nhiên trong mô hình tần suất.

## 3. Prior: biểu diễn hiểu biết trước dữ liệu hiện tại

Ta chọn phân phối **Beta** cho p vì p chỉ có thể nằm trong khoảng từ 0 đến 1.

\[
p\sim Beta(\alpha,\beta).
\]

Với \(\alpha>0,\beta>0\), mật độ là:

\[
\pi(p)=
\frac{p^{\alpha-1}(1-p)^{\beta-1}}
{B(\alpha,\beta)},\qquad 0<p<1,
\]

trong đó \(B(\alpha,\beta)\) là **hàm Beta**, dùng để chuẩn hóa mật độ.

Kỳ vọng và phương sai prior:

\[
E[p]=\frac{\alpha}{\alpha+\beta},
\]

\[
Var(p)=
\frac{\alpha\beta}
{(\alpha+\beta)^2(\alpha+\beta+1)}.
\]

### 3.1. Prior giả lập Beta(2,8)

Giả sử trước khi dùng 200 người của kỳ hiện tại, nhóm phân tích đã chốt:

\[
\boxed{p\sim Beta(2,8)}.
\]

Kỳ vọng prior:

\[
E[p]=\frac{2}{2+8}=\boxed{20\%}.
\]

Tổng \(\alpha+\beta=10\) là một thước đo **độ tập trung** trong mô hình Beta–Binomial. Ta có thể hình dung hai tham số như các **pseudo-counts** khi cập nhật, nhưng không nên nói chúng luôn tương đương chính xác một mẫu ngẫu nhiên 10 người trong mọi phương pháp hay mọi mục đích dự báo.

**Điểm cần nhấn mạnh:** đây là **prior do người xây mô hình đặt ra để minh họa**; không được tự nhận nó là tỷ lệ chính thức từ kỳ trước hoặc prior do nghiệp vụ đã phê duyệt.

### 3.2. Prior có thông tin và prior ít thông tin hơn

| Prior | Kỳ vọng | Độ tập trung \(\alpha+\beta\) | Cách đọc |
| --- | ---: | ---: | --- |
| **Beta(1,1)** | 50% | 2 | Mật độ đều trên [0,1], tương đối ít tập trung |
| **Beta(2,8)** | 20% | 10 | Tập trung vừa phải quanh tỷ lệ thấp hơn |
| **Beta(20,80)** | 20% | 100 | Tập trung mạnh hơn quanh 20% |
| **Beta(0,5;0,5)** | 50% | 1 | Dạng chữ U, nhiều mật độ gần 0 và 1 |

**“Ít thông tin” phụ thuộc tham số hóa và ngữ cảnh.** Prior Beta(1,1) đều trên p nhưng không nhất thiết trung lập dưới mọi biến đổi tham số hoặc mọi câu hỏi. Beta(0,5;0,5) — thường được gọi là prior Jeffreys cho tham số Bernoulli — có hình dạng khác đáng kể Beta(1,1).

Không chọn prior chỉ để posterior tạo ra kết luận mong muốn. Prior nên được **chốt trước khi xem dữ liệu xác nhận**, giải thích nguồn, giả định và thực hiện kiểm tra độ nhạy.

### 3.3. Nguồn gốc prior trong thực tế

Prior có thể được xây từ:

- Các kỳ dữ liệu **trước đó**, nếu định nghĩa KPI và cơ chế tạo dữ liệu đủ tương thích.
- **Ý kiến chuyên gia** được lượng hóa một cách có quy trình và lưu lại giả định.
- Thông tin tổng quát từ nhiều phân khúc bằng **mô hình phân cấp** (*hierarchical model*).
- Một prior tương đối rộng để hạn chế áp đặt kết luận khi có ít bằng chứng.

Một prior lấy từ dữ liệu cũ đã gộp vào **likelihood hiện tại** sẽ gây nguy cơ **đếm hai lần**. Một prior trên nhóm returning không tự phù hợp cho toàn bộ người dùng nếu cơ cấu new/returning khác nhau.

## 4. Likelihood: mô hình dữ liệu 48/200

Nếu mỗi người là Bernoulli độc lập có điều kiện theo p và cùng xác suất p, tổng số người chuyển đổi:

\[
K\mid p\sim Binomial(n,p).
\]

Với \(K=k\), xác suất đếm được là:

\[
P(K=k\mid p)
=\binom{n}{k}p^k(1-p)^{n-k}.
\]

Ở dữ liệu minh họa:

\[
L(p;D)
=\binom{200}{48}p^{48}(1-p)^{152}.
\]

Hệ số tổ hợp \(\binom{200}{48}\) **không phụ thuộc p**. Khi tìm hình dạng posterior theo p, ta có:

\[
L(p;D)\propto p^{48}(1-p)^{152}.
\]

Nếu làm việc với **chuỗi 200 kết quả Bernoulli có thứ tự**, likelihood cho chính chuỗi cụ thể sẽ không có hệ số tổ hợp. Hai cách vẫn cho **posterior của p giống nhau**, vì hệ số tổ hợp không phụ thuộc p. Nhưng **marginal likelihood của sự kiện dữ liệu được định nghĩa** có thể khác nếu một bên là count và một bên là chuỗi có thứ tự; cần giữ đúng định nghĩa khi so evidence giữa mô hình.

### 4.1. Likelihood lớn nhất ở đâu?

Ước lượng cực đại hợp lý của p theo mô hình Binomial (với 0 < k < n) là:

\[
\hat p_{MLE}=\frac{k}{n}=0{,}24.
\]

MLE mô tả **giá trị p làm dữ liệu count đã quan sát có likelihood lớn nhất**. Nó **khác** posterior mean sau khi tích hợp prior.

### 4.2. Lỗi dễ gặp: xác suất của dữ liệu không phải xác suất giả thuyết đúng

Một likelihood tại p=0,20 hoặc p=0,30 là xác suất của **dữ liệu dưới giả định p đó**. Không được kết luận:

> “Vì dữ liệu có likelihood 0,04 dưới p=0,20 nên xác suất p=0,20 đúng là 4%.”

Xác suất **posterior của một giả thuyết** phải dùng **prior odds** và chuẩn hóa trên các giả thuyết cạnh tranh. Với một tham số liên tục, xác suất p chính xác bằng một giá trị cụ thể thường bằng 0; thay vào đó ta nói về **xác suất của khoảng giá trị** hoặc các ngưỡng.

## 5. Posterior Beta–Binomial: cập nhật đầy đủ một lần

Từ:

\[
\pi(p)\propto p^{\alpha-1}(1-p)^{\beta-1},
\]

và:

\[
L(p;D)\propto p^k(1-p)^{n-k},
\]

nhân hai biểu thức:

\[
\pi(p\mid D)
\propto
p^{\alpha+k-1}
(1-p)^{\beta+n-k-1}.
\]

Đây là dạng mật độ Beta, nên:

\[
\boxed{p\mid D\sim Beta(\alpha+k,\,\beta+n-k)}.
\]

Với prior Beta(2,8), 48 người chuyển đổi và 152 người không chuyển đổi:

\[
\alpha_{post}=2+48=50,
\]

\[
\beta_{post}=8+152=160.
\]

Do đó:

\[
\boxed{p\mid D\sim Beta(50,160)}.
\]

### 5.1. Posterior mean

\[
E[p\mid D]
=\frac{50}{50+160}
=\frac{50}{210}
\approx\boxed{0{,}2381=23{,}81\%}.
\]

Đối chiếu:

| Đại lượng | Kết quả |
| --- | ---: |
| Prior mean | **20,00%** |
| Tỷ lệ mẫu / MLE | **24,00%** |
| Posterior mean | **23,81%** |

Posterior mean nằm giữa prior mean và tỷ lệ mẫu, hơi gần tỷ lệ mẫu hơn vì **200 quan sát hiện tại** chứa nhiều thông tin so với prior đã chọn.

Có thể viết lại:

\[
E[p\mid D]
=
\frac{\alpha+\beta}{\alpha+\beta+n}
\frac{\alpha}{\alpha+\beta}
+
\frac{n}{\alpha+\beta+n}
\frac{k}{n}.
\]

Với ví dụ:

\[
=\frac{10}{210}\times0{,}20
+\frac{200}{210}\times0{,}24
\approx0{,}2381.
\]

Đây là **đẳng thức đặc biệt của posterior mean trong mô hình Beta–Binomial**. Không suy ra rằng mọi posterior đều là trung bình có trọng số của prior mean và MLE.

### 5.2. Posterior mode và độ phân tán

Nếu hai tham số posterior đều lớn hơn 1, mode của Beta là:

\[
Mode[p\mid D]
=\frac{\alpha_{post}-1}
{\alpha_{post}+\beta_{post}-2}.
\]

Trong bài:

\[
Mode[p\mid D]
=\frac{49}{208}\approx\boxed{23{,}56\%}.
\]

Phương sai:

\[
Var(p\mid D)
=\frac{50\times160}{210^2\times211}
\approx0{,}000860.
\]

Độ lệch chuẩn posterior:

\[
SD(p\mid D)\approx0{,}0293
=\boxed{2{,}93\text{ điểm phần trăm}}.
\]

**SD posterior của p** không phải SD của Bernoulli Y trên từng người. Trong mô hình, \(p\) là tham số chưa biết còn \(Y\) là kết quả 0/1 của một người.

### 5.3. Evidence chuẩn hóa trong ví dụ Beta–Binomial

Khi dữ liệu được biểu diễn bằng tổng count \(K=k\), marginal likelihood dưới prior Beta là:

\[
P(K=k)
=\binom{n}{k}
\frac{B(\alpha+k,\,\beta+n-k)}
{B(\alpha,\beta)}.
\]

Thay \(\alpha=2,\beta=8,k=48,n=200\):

\[
P(K=48)
=\binom{200}{48}\,
\frac{B(50,160)}{B(2,8)}.
\]

Không cần tính tay số rất nhỏ này để biết posterior thuộc họ Beta, nhưng cần hiểu **evidence là thành phần chuẩn hóa** và hữu ích khi so **mô hình đã được định nghĩa nhất quán**.

Về mặt số học, khi n lớn nên tính bằng **log-gamma/log-Beta** để tránh tràn số hoặc kết quả 0 do underflow, không tính giai thừa bằng số nguyên rồi chia trực tiếp.

## 6. Cập nhật bằng chứng tuần tự: hai lô và một lô phải nhất quán

Đây là phần cốt lõi của **quy tắc cập nhật bằng chứng**: thông tin đến theo từng đợt có thể được đưa vào posterior trước đó để tạo posterior mới.

Giả sử 200 người của bài được chia thành **hai lô không trùng user_id**, cùng định nghĩa chuyển đổi và điều kiện vận hành:

| Lô độc lập theo người | Người đủ điều kiện | Chuyển đổi | Không chuyển đổi |
| --- | ---: | ---: | ---: |
| **Lô 1** | 80 | 18 | 62 |
| **Lô 2** | 120 | 30 | 90 |
| **Tổng** | **200** | **48** | **152** |

### 6.1. Prior → posterior sau lô 1

Bắt đầu:

\[
p\sim Beta(2,8).
\]

Cập nhật lô 1:

\[
p\mid D_1\sim Beta(2+18,\,8+62)
=\boxed{Beta(20,70)}.
\]

Posterior mean sau lô 1:

\[
E[p\mid D_1]=\frac{20}{90}
\approx\boxed{22{,}22\%}.
\]

### 6.2. Posterior lô 1 trở thành prior trước lô 2

Với lô 2 có **30 chuyển đổi** và **90 không chuyển đổi**, cập nhật:

\[
p\mid D_1,D_2
\sim Beta(20+30,\,70+90)
=\boxed{Beta(50,160)}.
\]

Posterior mean cuối cùng vẫn là **23,81%**.

Nếu cập nhật thẳng từ toàn bộ k=48, n=200:

\[
Beta(2+48,8+152)=Beta(50,160).
\]

**Kết quả trùng nhau** vì likelihood của hai lô **nhân được với nhau** dưới giả định các quan sát độc lập có điều kiện theo **cùng một p** và prior ban đầu chỉ được dùng một lần.

### 6.3. Đổi thứ tự lô có ảnh hưởng không?

Với mô hình trên:

\[
\pi(p\mid D_1,D_2)
\propto \pi(p)L(D_1\mid p)L(D_2\mid p).
\]

Phép nhân có tính giao hoán, nên **cập nhật lô 2 rồi lô 1** cho posterior giống nhau.

Nhưng kết luận này **không còn nguyên** nếu:

- p có thể **thay đổi theo thời gian** và mô hình hóa sự thay đổi đó.
- Hai lô có user_id trùng nhau nhưng lại giả định độc lập.
- Lô 2 được chọn hoặc dừng thu thập theo một cơ chế cần mô hình hóa.
- Một lô thuộc App và một lô thuộc Web nhưng ta buộc dùng cùng p không hợp lý.
- Định nghĩa outcome hoặc quy tắc đủ bảy ngày theo dõi thay đổi giữa lô.

### 6.4. Tránh đếm hai lần dữ liệu

Sai lầm thường gặp:

1. Dùng dữ liệu lô 1 để ước lượng prior Beta(20,70).
2. Sau đó dùng **toàn bộ 200 người**, **bao gồm cả lô 1**, như likelihood mới.
3. Cập nhật thành Beta(68,222) thay vì Beta(50,160).

Như vậy lô 1 được tính **hai lần** trong mô hình. Posterior có thể bị kéo lệch và quá tự tin so với lượng thông tin độc lập thật.

Nếu đã dùng posterior sau lô 1 làm prior, likelihood tiếp theo **chỉ được chứa bằng chứng mới hợp lệ** của lô 2.

### 6.5. Mã đối chiếu tuần tự

~~~python
a_prior, b_prior = 2, 8

batches = [(18, 80), (30, 120)]  # (k, n)

a, b = a_prior, b_prior

for k, n in batches:
    if not (0 <= k <= n):
        raise ValueError("k phải từ 0 đến n")
    a += k
    b += n - k
    print(f"Posterior Beta({a}, {b}); mean={a/(a+b):.4%}")

assert (a, b) == (50, 160)

k_total = sum(k for k, n in batches)
n_total = sum(n for k, n in batches)

assert (a, b) == (
    a_prior + k_total,
    b_prior + n_total - k_total,
)
~~~

**Quy tắc lưu vết:** ghi **phiên bản prior**, ngày chốt, danh sách nguồn dữ liệu đã được đưa vào cập nhật, bộ lọc đủ điều kiện, thời gian và mã hash/phiên bản snapshot dữ liệu khi cần tái lập.

## 7. Credible interval và xác suất vượt ngưỡng KPI

Posterior không chỉ cho một điểm ước lượng. Nó còn cho phép tính các câu hỏi như:

> “Theo prior và mô hình đã chọn, xác suất p lớn hơn 20% là bao nhiêu?”

### 7.1. Equal-tailed credible interval

Với posterior \(p\mid D\sim Beta(50,160)\), khoảng **credible hai phía theo phân vị (equal-tailed) 95%** lấy:

\[
L=Q_{Beta(50,160)}(0{,}025),
\]

\[
U=Q_{Beta(50,160)}(0{,}975).
\]

Định nghĩa theo mô hình:

\[
P(L\le p\le U\mid D)=0{,}95.
\]

Trong ví dụ, khoảng ở mức **xấp xỉ 18%–30%**; mã Python/R sẽ cho đầu mút chính xác theo hàm phân vị của thư viện.

**Diễn giải đúng:** với prior Beta(2,8), likelihood Binomial, dữ liệu 48/200 và những giả định kèm theo, posterior đặt **95% khối xác suất lên khoảng này**.

**Không nên nói:** 95% người dùng có tỷ lệ chuyển đổi trong khoảng ấy. \(p\) là tham số **của quần thể**, không phải biến kết quả trên từng người.

### 7.2. Equal-tailed khác HPD/HDI

- **Equal-tailed interval:** mỗi đuôi posterior có khối xác suất \(\alpha/2\).
- **Highest posterior density / highest density interval (HPD/HDI):** chọn vùng chứa khối xác suất cần thiết có mật độ posterior cao, theo quy tắc thích hợp.

Với posterior bất đối xứng, hai khoảng **không nhất thiết có cùng đầu mút**. Khi trình bày dashboard, ghi rõ đã dùng **equal-tailed** hay **HDI**, tránh gọi mọi khoảng là cùng một phương pháp.

### 7.3. Xác suất vượt ngưỡng 20%

\[
P(p>0{,}20\mid D)
=
1-F_{Beta(50,160)}(0{,}20).
\]

Trong Python, dùng **survival function** hoặc **1 − CDF** để tính; trong R dùng **pbeta** với lower.tail=FALSE.

~~~python
from scipy.stats import beta

posterior_a, posterior_b = 50, 160

credible = beta.ppf(
    [0.025, 0.975],
    posterior_a, posterior_b,
)
prob_above_20 = beta.sf(
    0.20, posterior_a, posterior_b
)

print("Posterior mean:", posterior_a/(posterior_a+posterior_b))
print("Equal-tailed credible 95%:", credible)
print("P(p > 0.20 | D):", prob_above_20)

assert credible[0] < 0.2381 < credible[1]
assert 0 <= prob_above_20 <= 1
~~~

Đây là **xác suất có điều kiện theo mô hình Bayes**. Nó không chứng minh rằng nếu triển khai một tính năng, tỷ lệ chuyển đổi **sẽ** tăng tới trên 20%; đó là một câu hỏi can thiệp khác.

### 7.4. Credible interval không phải confidence interval

Một **credible interval** gán khối xác suất posterior cho tham số dựa trên prior, likelihood và dữ liệu.

Một **confidence interval** theo tần suất được đánh giá bằng **độ bao phủ của thủ tục** khi lặp lại lấy mẫu dưới những điều kiện nhất định.

Hai khoảng có thể gần nhau khi dữ liệu nhiều và điều kiện thuận lợi, nhưng **không đồng nhất về cách diễn giải, phương pháp và giả định**. Đừng dán nhãn “CI 95%” không rõ Bayesian hay frequentist trong báo cáo có yếu tố quyết định quan trọng.

## 8. Posterior predictive: dự báo cho người dùng mới

Posterior của p diễn tả **bất định về tham số**. Khi dự báo người dùng tiếp theo, ta còn có **biến thiên ngẫu nhiên của các kết quả 0/1**.

Nếu người tiếp theo theo cùng mô hình:

\[
Y_{new}\mid p\sim Bernoulli(p).
\]

Xác suất dự báo sau khi tích phân theo posterior:

\[
P(Y_{new}=1\mid D)
=\int_0^1 p\,\pi(p\mid D)\,dp
=E[p\mid D].
\]

Vì thế:

\[
\boxed{P(Y_{new}=1\mid D)=50/210\approx23{,}81\%}.
\]

**Đây là predictive probability cho một người mới**, không phải bảo đảm người đó sẽ chuyển đổi hoặc công bố tỷ lệ tương lai chắc chắn bằng 23,81%.

### 8.1. Dự báo số người chuyển đổi trong 10 người mới

Giả sử **10 user_id tương lai**, tất cả theo cùng điều kiện vận hành của mô hình. Đặt \(K_{new}\) = số người chuyển đổi trong m=10.

Nếu p đã biết:

\[
K_{new}\mid p\sim Binomial(m,p).
\]

Nhưng p chưa biết và có posterior Beta(50,160). Tích phân p đi:

\[
P(K_{new}=j\mid D)
=
\binom{m}{j}
\frac{B(50+j,\,160+m-j)}
{B(50,160)}.
\]

Đây là **phân phối Beta–Binomial hậu nghiệm dự báo**.

Kỳ vọng:

\[
E[K_{new}\mid D]
=mE[p\mid D]
=10\times\frac{50}{210}
\approx\boxed{2{,}38\text{ người}}.
\]

**2,38 người là kỳ vọng**, không phải một số đếm sẽ xuất hiện nguyên vẹn.

Xác suất ít nhất một người chuyển đổi:

\[
P(K_{new}\ge1\mid D)
=1-P(K_{new}=0\mid D)
\approx\boxed{92{,}97\%}.
\]

Kết quả này là **dự báo có điều kiện trên Beta–Binomial**; nếu 10 người cùng một nhóm marketing tương quan hoặc tỷ lệ p thay đổi, nó có thể không còn phù hợp.

### 8.2. Vì sao không chỉ dùng Binomial với posterior mean?

Một lựa chọn đơn giản là thay p bằng **0,2381** rồi dùng Binomial(10,0,2381). Cách đó bỏ qua **bất định về p**, trong khi Beta–Binomial đã tích phân bất định tham số.

Với các lần dự báo trên nhiều người, việc dùng chung p chưa biết tạo sự phụ thuộc trong **phân phối dự báo biên** của các kết quả tương lai: các kết quả độc lập **có điều kiện theo p**, nhưng không hoàn toàn độc lập khi đã tích phân p.

Do đó **phương sai dự báo Beta–Binomial** thường lớn hơn phương sai của Binomial chỉ thay p bằng posterior mean trong cùng cấu trúc.

### 8.3. Code dự báo hậu nghiệm

~~~python
from scipy.stats import beta, betabinom

a_post, b_post = 50, 160
m = 10

expected_converted = m * a_post / (a_post + b_post)
prob_at_least_one = 1 - betabinom.pmf(
    0, n=m, a=a_post, b=b_post
)

print(f"E[K_new | D] = {expected_converted:.4f}")
print(f"P(K_new >= 1 | D) = {prob_at_least_one:.4%}")

# Khoảng dự báo rời rạc cho số người chuyển đổi trong 10 người.
predictive_quantiles = betabinom.ppf(
    [0.025, 0.975],
    n=m, a=a_post, b=b_post
)
print("Phân vị 2,5% và 97,5% của K_new:", predictive_quantiles)

assert abs(expected_converted - 2.38095238) < 1e-6
assert abs(prob_at_least_one - 0.92967443) < 1e-6
~~~

**Phân vị dự báo** mô tả số chuyển đổi của **một nhóm 10 người tương lai** theo mô hình. Nó không phải credible interval của p, vì hai đại lượng và đơn vị khác nhau.

## 9. Sensitivity analysis: posterior thay đổi ra sao khi chọn prior khác?

Prior là một giả định có nội dung. Nếu quyết định kinh doanh thay đổi rất mạnh khi chọn prior hợp lý khác, kết luận phải được ghi là **nhạy với prior**, đặc biệt ở mẫu nhỏ.

Giữ nguyên dữ liệu **k=48, n=200** và so ba prior giả lập:

| Prior | Prior mean | Posterior | Posterior mean |
| --- | ---: | --- | ---: |
| **Beta(1,1)** | 50% | Beta(49,153) | **24,26%** |
| **Beta(2,8)** | 20% | Beta(50,160) | **23,81%** |
| **Beta(20,80)** | 20% | Beta(68,232) | **22,67%** |

Ở đây, Beta(20,80) tập trung mạnh hơn quanh 20%, nên posterior kéo về 20% nhiều hơn Beta(2,8). Dù cùng prior mean, **độ tập trung** có ảnh hưởng.

Nếu chỉ có **2 người và 1 chuyển đổi**, ảnh hưởng của prior thường còn lớn hơn. Vì vậy, với các phân khúc hiếm hoặc nhóm nhỏ, bắt buộc xem độ nhạy và trình bày rõ nguồn prior.

### 9.1. Code tính bảng sensitivity

~~~python
from scipy.stats import beta

k, n = 48, 200
prior_grid = [
    ("Beta(1,1)", 1.0, 1.0),
    ("Beta(2,8)", 2.0, 8.0),
    ("Beta(20,80)", 20.0, 80.0),
]

for label, a0, b0 in prior_grid:
    a_post = a0 + k
    b_post = b0 + n - k

    mean_post = a_post / (a_post+b_post)
    ci = beta.ppf([0.025, 0.975], a_post, b_post)

    print(
        label,
        "posterior=", (a_post, b_post),
        "mean=", round(mean_post, 4),
        "95% ETI=", ci
    )
~~~

**Không chọn prior sau khi xem dữ liệu rồi chỉ trình bày prior cho kết quả hấp dẫn nhất.** Trong quy trình nghiêm túc, cần định trước một prior chính, một hoặc vài prior nhạy cảm có lý do, và công khai sự khác biệt.

### 9.2. Prior predictive check: kiểm tra prior trước khi xem dữ liệu

Prior predictive là phân phối của dữ liệu **trước khi quan sát D**:

\[
p(D)=\int p(D\mid p)\pi(p)\,dp.
\]

Với k người chuyển đổi trong n người, prior predictive Beta–Binomial:

\[
P(K=k)
=\binom{n}{k}
\frac{B(\alpha+k,\beta+n-k)}{B(\alpha,\beta)}.
\]

Có thể mô phỏng số chuyển đổi dự kiến dưới prior trước khi xem dữ liệu và hỏi:

- Prior có thường dự báo tỷ lệ gần 0 hay gần 100% một cách phi lý không?
- Những giá trị KPI mà nghiệp vụ cho là khả dĩ có đủ xác suất trong prior predictive không?
- Prior có quá chặt hoặc quá rộng so với thông tin tiền kỳ được xác nhận không?

Một prior predictive **không phải xác nhận mô hình bằng dữ liệu hiện tại**. Nó là cách xem prior và likelihood khi chưa cập nhật dữ liệu.

### 9.3. Posterior predictive check: kiểm tra độ phù hợp của mô hình

Sau khi có posterior, mô phỏng **dữ liệu tái tạo** từ mô hình và so những đặc trưng với dữ liệu thực:

- Tỷ lệ chuyển đổi theo **new/returning**.
- Tỷ lệ theo **tuần, sản phẩm, khu vực**.
- Số người có nhiều booking.
- Hiện tượng chuyển đổi tụ tập trong một chiến dịch hay khung giờ.

Mô hình Bernoulli chung một p có thể tái hiện tỷ lệ gộp, nhưng **không tái hiện khác biệt phân khúc**. Khi ấy cần mô hình phong phú hơn chứ không chỉ báo một posterior gộp chính xác giả.

## 10. Bayes factor và posterior odds: bằng chứng cho giả thuyết rời rạc

Ngoài posterior của tham số liên tục, Bayes còn giúp so sánh **hai giả thuyết được xác định rõ**.

Giả sử một **bài toán minh họa riêng** dùng cùng bộ count k=48, n=200, nhưng thay prior Beta liên tục bằng **hai giả thuyết điểm**:

- **H20:** p đúng bằng 0,20.
- **H30:** p đúng bằng 0,30.

Đặt prior probability:

\[
P(H20)=P(H30)=0{,}5.
\]

**Bayes factor** ủng hộ H30 so với H20:

\[
BF_{30,20}
=\frac{P(D\mid H30)}{P(D\mid H20)}.
\]

Với cùng n,k, hệ số tổ hợp triệt tiêu:

\[
BF_{30,20}
=\frac{0{,}30^{48}\times0{,}70^{152}}
{0{,}20^{48}\times0{,}80^{152}}.
\]

Tính trên thang log:

\[
\log BF_{30,20}
=48\log(0{,}30/0{,}20)
+152\log(0{,}70/0{,}80)
\approx-0{,}8344.
\]

Vì vậy:

\[
\boxed{BF_{30,20}\approx0{,}434}.
\]

Dữ liệu **phù hợp với H20 hơn H30 khoảng 1/0,434 ≈ 2,30 lần theo likelihood**. Đây là so sánh **hai giả thuyết điểm cụ thể**, không nói rằng H20 chắc chắn đúng hay p không thể nằm ở 24%.

### 10.1. Posterior odds = prior odds × Bayes factor

\[
\frac{P(H30\mid D)}{P(H20\mid D)}
=
\frac{P(H30)}{P(H20)}
\times BF_{30,20}.
\]

Do prior odds là 1:

\[
\text{Posterior odds}_{30,20}\approx0{,}434.
\]

Với chỉ **hai giả thuyết cạnh tranh** và prior 50/50:

\[
P(H30\mid D)
=\frac{0{,}434}{1+0{,}434}
\approx\boxed{30{,}27\%}.
\]

Điểm quan trọng: **30,27% là xác suất posterior của H30 bên trong mô hình chỉ cho phép p=20% hoặc 30%**. Nó **không phải** xác suất “tỷ lệ lớn hơn 30%” trong mô hình Beta liên tục ở các mục trước.

### 10.2. Tác động của prior odds

Giả sử thay bằng:

\[
P(H30)=0{,}10,\quad P(H20)=0{,}90.
\]

Prior odds = 1/9, nên posterior odds = 0,434/9. Khi chuẩn hóa:

\[
P(H30\mid D)
=\frac{0{,}434/9}{1+0{,}434/9}
\approx\boxed{4{,}60\%}.
\]

**Cùng Bayes factor**, nhưng posterior probability khác vì **prior odds khác**. Bayes factor đo **mức độ dữ liệu làm thay đổi tương quan odds**; nó không tự là posterior probability.

### 10.3. Code tính Bayes factor an toàn số học

~~~python
import numpy as np

k, n = 48, 200
p20, p30 = 0.20, 0.30

log_bf_30_vs_20 = (
    k * np.log(p30/p20)
    + (n-k) * np.log((1-p30)/(1-p20))
)

bf = np.exp(log_bf_30_vs_20)

prior_odds = 1.0       # H30/H20 khi prior 50/50
posterior_odds = prior_odds * bf
post_h30 = posterior_odds / (1 + posterior_odds)

print("BF(H30 vs H20):", bf)
print("P(H30|D) trong mô hình hai điểm:", post_h30)

assert abs(bf - 0.4341147) < 1e-6
assert abs(post_h30 - 0.3027057) < 1e-6
~~~

**Đừng trộn các mô hình:** prior Beta(2,8) đặt xác suất lên **toàn bộ đoạn [0,1]**; bài toán H20/H30 đặt xác suất lên **hai giá trị điểm**. Hai cách có mục tiêu và hậu nghiệm khác nhau. Không lấy xác suất posterior của mô hình điểm để thay cho khoảng credible của Beta.

### 10.4. Bayes factor không phải p-value

| Khái niệm | Điều hỏi | Phụ thuộc vào |
| --- | --- | --- |
| **p-value** | Nếu H0 và giả định đúng, dữ liệu cực đoan tới mức nào theo thống kê kiểm định? | H0, thống kê, thiết kế, phía kiểm định |
| **Bayes factor** | Dữ liệu tương đối phù hợp với hai mô hình/giả thuyết cụ thể ra sao? | Likelihood, mô hình cạnh tranh và prior tham số nếu mô hình có tham số chưa biết |
| **Posterior probability** | Xác suất của giả thuyết theo posterior trong hệ mô hình đã chọn? | Prior model probabilities và Bayes factor |
| **Credible interval** | Vùng tham số chứa một khối xác suất posterior đã chỉ định? | Prior, likelihood và dữ liệu |

Không chuyển một p-value thành “xác suất H0 đúng” bằng cách lấy \(1-pvalue\). Hai hệ suy luận đặt câu hỏi khác nhau.

## 11. Mở rộng phân khúc: hai p và nguy cơ nhầm lẫn nhân quả

Giả sử cần so tỷ lệ chuyển đổi trong hai nhóm App/Web. Một mô hình Bayes đơn giản có thể đặt prior độc lập cho hai tham số:

\[
p_W\sim Beta(2,8),
\qquad
p_A\sim Beta(2,8).
\]

Với dữ liệu **ví dụ độc lập**:

- **Web:** 48 người chuyển đổi trên 200 user_id.
- **App:** 68 người chuyển đổi trên 200 user_id.

Hậu nghiệm:

\[
p_W\mid D\sim Beta(50,160),
\]

\[
p_A\mid D\sim Beta(70,140).
\]

Posterior mean:

\[
E[p_W\mid D]\approx23{,}81\%,
\qquad
E[p_A\mid D]=70/210\approx33{,}33\%.
\]

Chênh lệch posterior mean:

\[
E[p_A-p_W\mid D]\approx9{,}52\text{ điểm phần trăm}.
\]

Để hỏi **P(p_A>p_W\mid D)**, có thể mô phỏng cặp draw độc lập từ hai posterior và đếm tỷ lệ App cao hơn Web.

~~~python
import numpy as np

rng = np.random.default_rng(20261220)
draws = 100_000

samples_web = rng.beta(50, 160, size=draws)
samples_app = rng.beta(70, 140, size=draws)

difference = samples_app - samples_web

print("Mean difference (pp):", 100*difference.mean())
print("P(App > Web | D):", np.mean(difference > 0))
print(
    "Equal-tailed credible interval (pp):",
    100*np.quantile(difference, [0.025, 0.975])
)
~~~

**Lưu ý:** đây là **mô hình độc lập giữa hai nhóm tham số**, không tính tương quan phân khúc hay cấu trúc chia sẻ prior. Mỗi draw đại diện cho khả năng tham số theo posterior; **100.000 draw là số vòng Monte Carlo**, không phải số người dùng mới.

### 11.1. Posterior khác biệt không chứng minh tác động của kênh

Nếu người dùng **tự chọn App hoặc Web**, người dùng hai nhóm có thể khác nhau về lịch sử, sản phẩm, nhu cầu, khu vực, khả năng kết nối hoặc nguồn chiến dịch.

Ngay cả khi posterior đặt xác suất rất cao lên \(p_A>p_W\), điều đó **chỉ hỗ trợ sự khác biệt theo mô hình quan sát**, không chứng minh việc “chuyển một người từ Web sang App” sẽ làm người đó dễ chuyển đổi hơn.

Để nói về **tác động nhân quả**, cần một **can thiệp xác định**, thiết kế nhận dạng (ví dụ A/B ngẫu nhiên với phân nhóm đúng đơn vị), outcome và phân tích được chốt trước.

### 11.2. Khi mô hình phân cấp hữu ích

Nếu có nhiều vùng miền hoặc sản phẩm mà mỗi phân khúc chỉ có vài người, ước lượng riêng từng tỷ lệ có thể rất bất định. Một mô hình **hierarchical Bayesian** có thể mô tả các p của từng nhóm cùng đến từ một phân phối ở cấp cao hơn, dẫn đến **partial pooling**.

Lợi ích tiềm năng: các nhóm ít dữ liệu được hỗ trợ phần nào bởi thông tin chung, tránh ước lượng 0% hoặc 100% quá cực đoan chỉ vì một vài người. Nhưng cần kiểm tra giả định các nhóm đủ **trao đổi được (*exchangeable*)** theo cấp phân cấp.

**Không tự gộp các nhóm có chính sách hay cơ chế khác nhau** chỉ để CI/credible interval hẹp hơn. Phần này là định hướng mở rộng; bài hiện tại tập trung quy tắc prior–likelihood–posterior cơ bản và cập nhật đúng bằng chứng.

## 12. Những giả định có thể làm cập nhật Bayes sai lệch

Một posterior tính “đúng công thức” vẫn có thể **không đáng tin** nếu likelihood hoặc dữ liệu sai.

### 12.1. Đếm trùng người dùng hoặc sự kiện

Nếu cùng user_id xuất hiện ở ba phiên truy cập, nhưng ta tính cả ba phiên là ba phép thử Bernoulli độc lập trong mô hình tỷ lệ **theo người dùng**, số n bị phóng đại.

Hậu quả:

- Posterior trông quá **tập trung**.
- Kỳ vọng có thể lệch về những người truy cập nhiều.
- Người không hoàn tất booking bị bỏ khỏi một số bảng sự kiện.

Giải pháp: chốt grain **một dòng/user_id**, chọn t0 và chuyển outcome về 0/1 cho đúng cửa sổ 7 ngày; đối soát n và k trước cập nhật.

### 12.2. Không đủ thời gian theo dõi

Nếu người dùng mới được ghi nhận hôm qua, họ chưa có đủ bảy ngày để chuyển đổi. Gán 0 cho họ có thể làm tỷ lệ bị kéo xuống và posterior bị ảnh hưởng có hệ thống.

Cần:

- Chờ đủ thời gian theo dõi rồi mới chốt count; hoặc
- Dùng **mô hình thời gian tới sự kiện/censoring** phù hợp nếu bài toán thực sự yêu cầu.

Không dùng Beta–Binomial như thể mọi người đều quan sát đủ 7 ngày nếu sự thật khác.

### 12.3. Tỷ lệ p thay đổi theo thời gian

Cập nhật từ các tháng liên tiếp chỉ bằng cùng p là hợp lý nếu giả định **tham số không đổi** đủ tốt. Nhưng thực tế có:

- Thay đổi giá thuê.
- Thay đổi chính sách hủy.
- Mùa vụ.
- Chiến dịch khuyến mãi.
- Thay đổi định nghĩa completed hoặc nguồn đo.

Nếu cơ chế thay đổi, posterior quá khứ không nhất thiết là prior hợp lý cho kỳ mới. Có thể cần **dynamic Bayesian model**, phân tầng theo kỳ, discounting hoặc phân tích độ nhạy; mọi lựa chọn phải được giải thích thay vì âm thầm loại bớt dữ liệu lịch sử.

### 12.4. Khác biệt giữa các người dùng

Một p duy nhất có thể bỏ qua sự khác nhau giữa new/returning, App/Web, khu vực hoặc nhóm sản phẩm. Mô hình Bernoulli iid trong quần thể hỗn hợp có thể đánh giá sai độ phân tán hoặc dự báo từng phân khúc.

Kiểm tra posterior predictive theo nhóm và cân nhắc mô hình phân cấp hoặc hồi quy Bayesian, nhưng **không tự thêm hàng loạt biến đã biết sau outcome** gây rò rỉ dữ liệu (*data leakage*).

### 12.5. Prior được chọn để chứng minh kết quả

Nếu người phân tích thử nhiều prior rồi chỉ giữ prior có xác suất vượt KPI cao nhất, báo cáo gây hiểu nhầm về mức độ chắc chắn. Cần:

1. Ghi **prior chính trước khi mở outcome xác nhận**.
2. Ghi nguồn lịch sử hoặc cách chuyên gia cung cấp thông tin.
3. Thực hiện phân tích **prior sensitivity**.
4. Công bố điều kiện và giới hạn của likelihood.
5. Giữ báo cáo cả các kết quả không thuận lợi.

### 12.6. Dừng thu thập dữ liệu sau khi nhìn posterior

Một báo cáo Bayes có thể được cập nhật trong quá trình thu thập, nhưng việc tùy ý **dừng khi posterior vượt ngưỡng** rồi diễn giải như một thiết kế cố định cần xem kỹ mục đích và cơ chế.

- Với một mô hình Bayes được chỉ định đầy đủ, posterior được cập nhật theo likelihood của dữ liệu đã thấy.
- **Thuộc tính vận hành của quy tắc quyết định** như false-positive rate, tần suất kích hoạt hoặc tác hại khi giám sát liên tục vẫn cần được đánh giá theo thiết kế.
- Khi cơ chế chọn người, phân bổ can thiệp, censoring hoặc quy tắc quan sát mang thông tin về tham số, không thể giả định chúng luôn được bỏ qua trong likelihood.

Đừng dùng khẩu hiệu “Bayes cho phép nhìn dữ liệu bất cứ lúc nào” để bỏ qua đánh giá rủi ro kinh doanh, chất lượng dữ liệu hoặc điều kiện thiết kế.

## 13. Code Python đầy đủ: từ count đến posterior và dự báo

Khối code dưới đây chạy **độc lập** khi môi trường có **NumPy, pandas, SciPy và Matplotlib**. Không tải tệp bên ngoài; dữ liệu là số đếm tổng hợp giả lập, **không phải 200 dòng giả định là các quan sát độc lập chưa được kiểm tra**.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import beta, betabinom
from scipy.special import betaln, gammaln

# 1. Định nghĩa bài toán và dữ liệu count.
prior_a, prior_b = 2.0, 8.0

batches = pd.DataFrame({
    "batch_id": ["batch_1", "batch_2"],
    "eligible_users": [80, 120],
    "converted_users": [18, 30],
})

assert batches["batch_id"].is_unique
assert (batches["eligible_users"] > 0).all()
assert (batches["converted_users"] >= 0).all()
assert (
    batches["converted_users"] <= batches["eligible_users"]
).all()

n_total = int(batches["eligible_users"].sum())
k_total = int(batches["converted_users"].sum())

assert n_total == 200
assert k_total == 48

# 2. Cập nhật tuần tự; mỗi lô chỉ tính một lần.
a, b = prior_a, prior_b
history = []

for row in batches.itertuples(index=False):
    k = int(row.converted_users)
    n = int(row.eligible_users)

    a += k
    b += n - k

    history.append({
        "batch_id": row.batch_id,
        "posterior_a": a,
        "posterior_b": b,
        "posterior_mean": a/(a+b),
    })

updates = pd.DataFrame(history)
print(updates)

# 3. Đối soát với cập nhật một lần.
assert (a, b) == (
    prior_a + k_total,
    prior_b + n_total - k_total,
)
assert (a, b) == (50.0, 160.0)

# 4. Tóm tắt posterior.
posterior_mean = a/(a+b)
posterior_mode = (a-1)/(a+b-2)
credible_95 = beta.ppf([0.025, 0.975], a, b)
prob_above_20 = beta.sf(0.20, a, b)

print("Observed rate:", k_total/n_total)
print("Posterior mean:", posterior_mean)
print("Posterior mode:", posterior_mode)
print("95% equal-tailed credible:", credible_95)
print("P(p>0.20|D):", prob_above_20)

# 5. Posterior predictive cho 10 người mới.
m = 10
expected_converted = m*posterior_mean
p_at_least_one = 1-betabinom.pmf(0, n=m, a=a, b=b)

print("E[conversions among 10]:", expected_converted)
print("P(at least one conversion):", p_at_least_one)

# 6. Evidence của count dưới prior Beta-Binomial, log-scale.
log_choose = (
    gammaln(n_total+1)
    - gammaln(k_total+1)
    - gammaln(n_total-k_total+1)
)
log_evidence = (
    log_choose
    + betaln(prior_a+k_total, prior_b+n_total-k_total)
    - betaln(prior_a, prior_b)
)
print("Log marginal likelihood of aggregate count:", log_evidence)

# 7. Vẽ prior / posterior.
grid = np.linspace(0.001, 0.999, 800)

fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(grid, beta.pdf(grid, prior_a, prior_b), label="Prior Beta(2,8)")
ax.plot(grid, beta.pdf(grid, a, b), label="Posterior Beta(50,160)")
ax.axvline(k_total/n_total, linestyle="--", label="Observed rate = 24%")
ax.set(
    title="Cập nhật tỷ lệ chuyển đổi bằng Bayes",
    xlabel="p: xác suất chuyển đổi",
    ylabel="Mật độ của phân phối tham số",
)
ax.legend()
plt.show()

assert np.isclose(posterior_mean, 50/210)
assert np.isclose(posterior_mode, 49/208)
assert 0 <= credible_95[0] < credible_95[1] <= 1
assert abs(expected_converted-2.38095238) < 1e-6
assert abs(p_at_least_one-0.92967443) < 1e-6
~~~

**Vì sao dùng log evidence?** Những xác suất count hoặc tích nhiều likelihood có thể rất nhỏ. Lấy log và dùng **gammaln/betaln** tránh overflow/underflow, đồng thời dễ cộng log-likelihood khi cập nhật nhiều nguồn.

**Vì sao không gọi p-value?** Đoạn mã đang tính **posterior và posterior predictive** dưới mô hình Bayes; không có một kiểm định H0 theo tần suất được định nghĩa ở đây.

## 14. Code R đầy đủ: cập nhật và đối chiếu cùng tham số

Đoạn R sau dùng **base R**, không cần dữ liệu hoặc code Python trước đó.

~~~r
# 1. Prior và hai lô dữ liệu giả lập.
a_prior <- 2
b_prior <- 8

batches <- data.frame(
  batch_id = c("batch_1", "batch_2"),
  eligible_users = c(80L, 120L),
  converted_users = c(18L, 30L)
)

stopifnot(
  all(batches$eligible_users > 0),
  all(batches$converted_users >= 0),
  all(batches$converted_users <= batches$eligible_users),
  sum(batches$eligible_users) == 200,
  sum(batches$converted_users) == 48
)

# 2. Sequential updating.
a <- a_prior
b <- b_prior

for (i in seq_len(nrow(batches))) {
  k <- batches$converted_users[i]
  n <- batches$eligible_users[i]

  a <- a + k
  b <- b + n - k

  cat(
    batches$batch_id[i],
    "Beta(", a, ",", b, ")",
    "mean =", a/(a+b), "\n"
  )
}

stopifnot(a == 50, b == 160)

# 3. Posterior summaries.
posterior_mean <- a/(a+b)
posterior_mode <- (a-1)/(a+b-2)
credible_95 <- qbeta(c(0.025, 0.975), a, b)

prob_above_20 <- pbeta(
  0.20, shape1 = a, shape2 = b,
  lower.tail = FALSE
)

cat("Posterior mean:", posterior_mean, "\n")
cat("Posterior mode:", posterior_mode, "\n")
cat("95% credible:", credible_95, "\n")
cat("P(p>0.20|D):", prob_above_20, "\n")

# 4. Posterior predictive P(K_new=0), m=10.
m <- 10L
p_zero_new <- exp(
  lbeta(a, b+m) - lbeta(a, b)
)

p_at_least_one <- 1-p_zero_new
expected_converted <- m*posterior_mean

cat("E[K_new|D]:", expected_converted, "\n")
cat("P(K_new>=1|D):", p_at_least_one, "\n")

stopifnot(
  isTRUE(all.equal(posterior_mean, 50/210)),
  abs(p_at_least_one - 0.92967443) < 1e-6
)

# 5. Marginal likelihood of aggregate count.
n_total <- sum(batches$eligible_users)
k_total <- sum(batches$converted_users)

log_evidence <- (
  lchoose(n_total, k_total)
  + lbeta(a_prior+k_total, b_prior+n_total-k_total)
  - lbeta(a_prior, b_prior)
)

cat("Log marginal likelihood:", log_evidence, "\n")

# 6. Vẽ prior và posterior.
grid <- seq(0.001, 0.999, length.out = 800)

plot(
  grid, dbeta(grid, a_prior, b_prior),
  type = "l", lwd = 2, col = "black",
  xlab = "p: xác suất chuyển đổi",
  ylab = "Mật độ",
  main = "Bayesian updating: prior và posterior"
)

lines(
  grid, dbeta(grid, a, b),
  col = "blue", lwd = 2
)

abline(v = k_total/n_total, col = "red", lty = 2)
legend(
  "topright",
  legend = c("Prior Beta(2,8)", "Posterior Beta(50,160)",
             "Observed rate"),
  col = c("black", "blue", "red"),
  lwd = c(2, 2, 1),
  lty = c(1, 1, 2),
  bty = "n"
)
~~~

### 14.1. Mô phỏng posterior bằng R

Thay vì chỉ lấy trung bình của phân phối, có thể dùng **rbeta** để mô phỏng các giá trị p tương thích với posterior.

~~~r
set.seed(20261215)

p_draws <- rbeta(
  n = 20000,
  shape1 = 50,
  shape2 = 160
)

mean(p_draws)
quantile(p_draws, probs = c(0.025, 0.975))
mean(p_draws > 0.20)

# Các kết quả mô phỏng sẽ gần kết quả phân tích,
# nhưng không bắt buộc đúng tới từng chữ số cuối.
~~~

**20.000 draw không phải 20.000 người dùng**; đó là số lần lấy mẫu từ **phân phối hậu nghiệm đã được xác định bằng 200 người thật trong dữ liệu giả lập**.

### 14.2. Đối chiếu giữa Python và R

| Đại lượng | Python | R | Điều cần khớp |
| --- | --- | --- | --- |
| Prior Beta | scipy.stats.beta | dbeta/qbeta/pbeta/rbeta | Shape1=\(\alpha\), shape2=\(\beta\) |
| Posterior | Beta(50,160) | Beta(50,160) | Hai tham số cập nhật |
| Posterior mean | 50/210 | 50/210 | Khoảng 23,81% |
| Credible equal-tailed 95% | beta.ppf | qbeta | Hai phân vị 2,5% và 97,5% |
| P(p>0,2) | beta.sf | pbeta(lower.tail=FALSE) | Cùng xác suất posterior |
| Posterior predictive ít nhất 1/10 | betabinom.pmf | lbeta/exp | Khoảng 92,97% |
| Log evidence | gammaln/betaln | lchoose/lbeta | Cùng dữ liệu count và prior |

Không đòi **dãy số Monte Carlo giống nhau** giữa hai ngôn ngữ khi dùng cùng seed. Khác thuật toán sinh số ngẫu nhiên không làm khác các **tham số hay công thức giải tích**.

## 15. Chuyển posterior thành quyết định kinh doanh có căn cứ

Một báo cáo Bayesian đáng tin nên trả lời **ít nhất năm câu hỏi**:

1. **Đang ước lượng gì?** Tỷ lệ chuyển đổi của ai, trong thời gian nào, từ nguồn nào, theo đúng outcome nào?
2. **Prior đến từ đâu?** Có phù hợp với quần thể hiện tại không và đã được chốt khi nào?
3. **Likelihood có hợp lý?** Có lặp user_id, thay đổi định nghĩa, dữ liệu thiếu hay phụ thuộc không?
4. **Posterior nói gì?** Mean, credible interval, xác suất vượt ngưỡng, và kết quả nhạy ra sao theo prior?
5. **Hành động nào được hỗ trợ?** Nên theo dõi, thu thập thêm dữ liệu, làm sạch nguồn hay thử một can thiệp có kiểm soát?

### 15.1. Ví dụ báo cáo ngắn cho lãnh đạo sản phẩm

> Trong mẫu giả lập gồm **200 user_id đủ điều kiện**, có **48 người hoàn tất ít nhất một booking trong bảy ngày**, tương ứng tỷ lệ quan sát **24%**. Với prior Beta(2,8) đã định nghĩa và likelihood Binomial giả định người dùng độc lập cùng p, posterior là **Beta(50,160)**, có kỳ vọng **23,81%**. Khoảng credible equal-tailed 95% xấp xỉ **18%–30%**. Cần kiểm tra độ nhạy prior, khác biệt phân khúc và độ đầy đủ của sự kiện trước khi dùng xác suất vượt ngưỡng để quyết định đầu tư.

Đây là báo cáo **mô tả sự bất định của tham số**, không phải bằng chứng rằng một thay đổi sản phẩm cụ thể sẽ gây tăng chuyển đổi.

### 15.2. Xác suất đạt KPI chưa đủ để quyết định ngân sách

Giả sử ngưỡng kinh doanh quan tâm là **p > 20%**. Một xác suất posterior vượt ngưỡng cao có thể hỗ trợ mức tin tưởng rằng **tỷ lệ hiện tại của quần thể** cao hơn 20%, dưới mô hình.

Nhưng vẫn cần kiểm tra:

- **Độ tin cậy của dữ liệu:** có bỏ sót người chưa chuyển đổi không?
- **Mức lợi ích thực tiễn:** đạt 20% có đủ bù chi phí acquisition và vận hành không?
- **Thời gian:** tỷ lệ trong kỳ quan sát có còn áp dụng kỳ tới không?
- **Nguyên nhân:** có thật sự là tác động của một tính năng hay chỉ liên hệ mô tả?
- **Guardrail:** tỷ lệ hủy, chất lượng booking, khiếu nại, chi phí phục vụ có thay đổi không?

**Posterior probability là thông tin cho quyết định**, không phải toàn bộ hàm lợi ích/rủi ro của quyết định.

### 15.3. Khi cần một quy tắc ra quyết định Bayesian

Có thể định nghĩa các hành động \(a\) và một hàm lợi ích hoặc tổn thất \(U(a,\theta)\). Khi đó, hành động tối ưu theo mô hình có thể được chọn bằng:

\[
a^*=\arg\max_a E[U(a,\theta)\mid D].
\]

Điều này yêu cầu **xác định lợi ích, chi phí và hậu quả** của từng hành động, không chỉ chọn phương án có posterior mean cao nhất.

Ví dụ, hành động “mở rộng chiến dịch” có thể mang chi phí cố định lớn và rủi ro phần đuôi, nên cần **posterior predictive của lợi ích ròng**, không chỉ posterior của p. Với vấn đề ảnh hưởng trực tiếp đến khách hàng, guardrail và giới hạn đạo đức/vận hành vẫn cần áp dụng độc lập với công thức tối ưu kỳ vọng.

## 16. Bảng kiểm khi triển khai suy luận Bayes trong DATA_ANALYTICS

| Kiểm tra | Câu hỏi phải trả lời được |
| --- | --- |
| **KPI và grain** | p là tỷ lệ **người** chuyển đổi hay tỷ lệ **phiên truy cập**? |
| **Outcome** | Booking completed trong cửa sổ bảy ngày có đồng nhất giữa nguồn không? |
| **Mẫu số** | Có người không hoàn tất booking và đủ thời gian theo dõi không? |
| **Prior** | Phân phối, tham số, nguồn, ngày chốt và giả định có được lưu? |
| **Likelihood** | Có phù hợp với Bernoulli/Binomial iid, hay cần mô hình khác? |
| **Dữ liệu tuần tự** | Lô mới có trùng người với lô cũ hoặc đã tính trong prior không? |
| **Posterior** | Tham số hậu nghiệm, credible interval, xác suất ngưỡng được tính và gắn nhãn đúng? |
| **Predictive** | Có phân biệt uncertainty của p và số chuyển đổi tương lai? |
| **Độ nhạy** | Prior hợp lý khác có làm đổi khuyến nghị không? |
| **Kiểm tra mô hình** | Prior predictive/posterior predictive có nhận diện dữ liệu không phù hợp? |
| **Nhân quả** | Nếu đề xuất thay đổi sản phẩm, có can thiệp và thiết kế nhận dạng phù hợp không? |
| **Tái lập** | Mã nguồn, phiên bản dữ liệu, phạm vi lọc và tài liệu giả định đã lưu? |

## 17. Bài tập thực hành

Mọi bài tập dưới đây chỉ sử dụng **dữ liệu giả lập của chính bài này** hoặc các thông số riêng ghi trong đề. Các ví dụ về giả thuyết điểm hoặc hai kênh là **mô hình mở rộng**, không được âm thầm cộng số liệu vào một mẫu chung.

### Bài 1 — Phân biệt prior, likelihood, posterior

Một người viết: “Prior là tỷ lệ chuyển đổi trong 200 người, likelihood là xác suất prior đúng, còn posterior là trung bình tùy ý của hai tỷ lệ”.

Hãy chỉ ra ba lỗi và viết lại cách định nghĩa đúng cho bài toán p.

### Bài 2 — Posterior Beta–Binomial

Cho prior \(Beta(2,8)\), dữ liệu có 48 chuyển đổi trên 200 người đủ điều kiện.

1. Viết likelihood theo p.
2. Xác định posterior đầy đủ.
3. Tính posterior mean và so với tỷ lệ quan sát.
4. Phân biệt posterior mean với MLE.

### Bài 3 — Cập nhật tuần tự

Lô 1 có k=18, n=80; lô 2 có k=30, n=120; prior Beta(2,8).

1. Posterior sau lô 1 là gì?
2. Posterior sau lô 2 là gì?
3. Vì sao kết quả bằng cập nhật một lần trên 48/200?
4. Nếu lô 2 bị trùng 20 user_id với lô 1, bước nào cần thay đổi?

### Bài 4 — Đếm hai lần bằng chứng

Một nhà phân tích tính Beta(20,70) từ lô 1, rồi cập nhật thêm bằng **toàn bộ dữ liệu 200 người** gồm cả lô 1.

Hãy viết posterior sai nhận được và giải thích vì sao nó quá tự tin. Posterior đúng là gì?

### Bài 5 — Credible interval và xác suất ngưỡng

Với posterior Beta(50,160):

1. Viết công thức equal-tailed credible interval 95%.
2. Viết công thức tính \(P(p>0,2\mid D)\).
3. Giải thích khác nhau giữa credible interval và confidence interval.
4. Tại sao hai khoảng này không phải một khoảng dự báo số người chuyển đổi?

### Bài 6 — Dự báo 10 người mới

Với posterior Beta(50,160), giả sử 10 người mới đáp ứng cùng điều kiện mô hình.

1. Tính số người chuyển đổi kỳ vọng.
2. Viết phân phối hậu nghiệm dự báo của số người chuyển đổi.
3. Tính xấp xỉ xác suất ít nhất một người chuyển đổi.
4. Vì sao 2,38 không phải kết quả số người chuyển đổi chắc chắn sẽ quan sát?

### Bài 7 — Độ nhạy với prior

Giữ nguyên k=48, n=200. Với prior Beta(1,1), Beta(2,8), Beta(20,80), hãy tính posterior và posterior mean.

Giải thích vì sao hai prior cùng mean 20% vẫn cho posterior mean khác nhau.

### Bài 8 — Bayes factor giữa hai giả thuyết điểm

Xét mô hình **chỉ có** H20: p=0,20 và H30: p=0,30; prior 50/50; dữ liệu 48/200.

1. Viết công thức \(BF_{30,20}\).
2. Cho BF≈0,434, tính posterior probability của H30.
3. Nếu prior P(H30)=10%, P(H20)=90%, posterior thay đổi thế nào?
4. Vì sao kết quả không thể thay trực tiếp cho xác suất \(P(p>0,30\mid D)\) của mô hình Beta?

### Bài 9 — So sánh hai nhóm

Web có 48/200, App có 68/200 người chuyển đổi. Đặt prior độc lập Beta(2,8) cho từng p.

1. Tính posterior của p_Web và p_App.
2. Tính posterior mean của từng nhóm và hiệu posterior mean.
3. Nêu cách dùng Monte Carlo để tính \(P(p_{App}>p_{Web}\mid D)\).
4. Có đủ bằng chứng nói App **gây ra** tỷ lệ chuyển đổi cao hơn không?

### Bài 10 — Kiểm tra mô hình

Một phân tích gộp theo một p chung cho toàn bộ người dùng, nhưng dữ liệu thực tế cho thấy tỷ lệ rất khác nhau giữa new và returning, và trong một kỳ có nhiều người dùng chưa đủ bảy ngày theo dõi.

Nêu ít nhất bốn việc cần kiểm tra hoặc sửa trước khi công bố posterior.

### Bài 11 — Viết Python hoặc R có đối soát

Hãy tự viết một đoạn mã chạy độc lập để:

1. Nhập prior Beta(2,8).
2. Cập nhật lô 1 (18/80) và lô 2 (30/120).
3. Kiểm tra posterior cuối đúng Beta(50,160).
4. In posterior mean, credible interval 95%, xác suất p>0,20.
5. In số chuyển đổi kỳ vọng trong 10 người và xác suất ít nhất một người chuyển đổi.

### Bài 12 — Viết báo cáo cho người ra quyết định

Một người thấy tỷ lệ mẫu 24% và posterior mean 23,81%, rồi nói: “Chúng ta chắc chắn nên tăng ngân sách vì tỷ lệ tương lai sẽ là 23,81%.”

Hãy viết lại thành 3–5 câu, nói rõ điều posterior hỗ trợ, điều chưa thể kết luận và một bước kiểm chứng bổ sung trước quyết định ngân sách.

### Gợi ý tự đối chiếu

1. **Bài 1:** Prior là **phân phối của p trước dữ liệu hiện tại**, likelihood là **mô hình xác suất của dữ liệu theo p**, posterior là phân phối sau cập nhật **tỷ lệ với prior × likelihood, được chuẩn hóa**. Không đảo điều kiện hoặc lấy trung bình tùy ý.
2. **Bài 2:** Likelihood count \(\binom{200}{48}p^{48}(1-p)^{152}\); posterior **Beta(50,160)**; mean **50/210 ≈ 23,81%**; MLE **48/200 = 24%**.
3. **Bài 3:** Lô 1 **Beta(20,70)**, lô 2 **Beta(50,160)**. Trùng kết quả một lần vì likelihood các lô độc lập có điều kiện theo cùng p nhân được. Nếu trùng user_id cần xác định bản ghi lặp, khử trùng hoặc mô hình hóa phụ thuộc; không tính như dữ liệu mới độc lập.
4. **Bài 4:** Cập nhật sai từ Beta(20,70) bằng toàn bộ 48/200 cho **Beta(68,222)**, đã tính lại lô 1. Đúng phải dùng **chỉ lô 2** khi posterior lô 1 đã là prior, cho **Beta(50,160)**.
5. **Bài 5:** Equal-tailed: các phân vị Beta(50,160) ở **2,5% và 97,5%**; xác suất vượt 20% = \(1-F_{Beta(50,160)}(0,2)\). Credible là khối xác suất posterior có điều kiện theo prior/mô hình; confidence là độ bao phủ của thủ tục qua các mẫu lặp. Cả hai không trực tiếp là dự báo số người chuyển đổi.
6. **Bài 6:** \(E[K_{new}\mid D]=10\times50/210≈2,38\) người. \(K_{new}\mid D\) theo **Beta–Binomial(10,50,160)**. \(P(K_{new}\ge1\mid D)≈92,97\%\). Số chuyển đổi thực tế luôn là số nguyên 0–10.
7. **Bài 7:** Beta(1,1)→**Beta(49,153)**, mean **24,26%**; Beta(2,8)→**Beta(50,160)**, mean **23,81%**; Beta(20,80)→**Beta(68,232)**, mean **22,67%**. Độ tập trung prior khác nhau dẫn đến mức ảnh hưởng của prior khác nhau.
8. **Bài 8:** \(BF_{30,20}=(0,3/0,2)^{48}(0,7/0,8)^{152}\approx0,434\). Với prior odds 1, \(P(H30\mid D)=0,434/(1+0,434)≈30,27\%\). Với prior odds 1/9, xác suất posterior H30 khoảng **4,60%**. Đây là mô hình **hai điểm p=20%/30%**, khác prior Beta liên tục.
9. **Bài 9:** Web **Beta(50,160)**, App **Beta(70,140)**; posterior means khoảng **23,81%** và **33,33%**, hiệu khoảng **9,52 pp**. Mô phỏng draw từ mỗi posterior rồi đếm tỷ lệ App>Web. Không kết luận nhân quả khi nhóm kênh do người dùng tự chọn.
10. **Bài 10:** Kiểm tra **mẫu số gồm cả người chưa booking**, user_id duy nhất, quy tắc t0, đủ bảy ngày theo dõi, nhất quán định nghĩa completed, khác biệt new/returning, tính ổn định theo kỳ, missing và giả định independence. Nếu không đạt cần đổi mô hình hoặc sửa pipeline.
11. **Bài 11:** Đối chiếu khối Python mục 13 hoặc R mục 14: cập nhật lần lượt **Beta(20,70)** rồi **Beta(50,160)**; posterior mean **23,81%**, 95% credible khoảng **18%–30%**, predictive mean **2,38/10**, \(P(K_{new}\ge1)≈92,97\%\). Xác suất p>20% tính bằng beta.sf hoặc pbeta(lower.tail=FALSE).
12. **Bài 12:** Ví dụ: “Trong 200 người đủ điều kiện giả lập, 48 người chuyển đổi; tỷ lệ quan sát 24%. Với prior Beta(2,8) và likelihood Binomial, posterior mean khoảng 23,81% và còn bất định. Kết quả không bảo đảm tỷ lệ kỳ tới giữ nguyên hay chứng minh hiệu quả của một khoản chi ngân sách. Nên kiểm tra dữ liệu theo phân khúc, độ nhạy prior và thiết kế thử nghiệm cho thay đổi sản phẩm cụ thể trước quyết định lớn.”

## Kết luận

**Quy tắc cập nhật bằng chứng của Bayes là một quá trình có cấu trúc:** xác định tham số, chốt prior, mô hình hóa likelihood, nhân và chuẩn hóa để nhận posterior; khi có lô dữ liệu mới hợp lệ, dùng posterior hiện tại làm prior kế tiếp và **không tính lại bằng chứng đã dùng**.

Trong DATA_ANALYTICS, prior cho biết niềm tin hoặc giả định trước dữ liệu, likelihood cho biết dữ liệu liên hệ với tham số ra sao, còn posterior cho phép tính **credible interval, xác suất vượt ngưỡng và posterior predictive**. Nhưng kết quả luôn phụ thuộc vào **định nghĩa KPI, tính độc lập, cách lấy mẫu, sự ổn định theo thời gian, lựa chọn prior và chất lượng dữ liệu**. Chỉ khi các giả định được kiểm tra và giới hạn được công bố, suy luận Bayes bằng Python hoặc R mới giúp chuyển bằng chứng mới thành **khuyến nghị kinh doanh có căn cứ**.
