# Phân phối Bernoulli, nhị thức, Poisson và Gaussian

Một nền tảng cho thuê thiết bị muốn trả lời ba câu hỏi: **“Một lượt truy cập có đặt thuê hay không?”**, **“Trong một giờ có bao nhiêu yêu cầu hỗ trợ?”**, và **“Thời gian giao thiết bị dao động ra sao?”**. Ba biến này không giống nhau: biến đầu chỉ có **0 hoặc 1**, biến thứ hai là **số lần sự kiện xảy ra**, biến thứ ba là **thời lượng liên tục**. Nếu chọn cùng một phân phối xác suất cho cả ba, người phân tích có thể dự báo những giá trị vô nghĩa, đánh giá sai rủi ro hoặc đưa ra ngưỡng cảnh báo không phù hợp.

Bài học thuộc chương **Xác suất và lấy mẫu** trong học phần **DATA_ANALYTICS**. Mục tiêu chung của học phần là chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài này tập trung vào **bốn phân phối nền tảng**: **Bernoulli**, **nhị thức (binomial)**, **Poisson** và **Gaussian (normal)**; cách chọn theo đơn vị quan sát, tính xác suất bằng công thức/Python và kiểm tra những giả định thường bị bỏ qua.

**Quy tắc trước tiên:** *xác định biến ngẫu nhiên, đơn vị quan sát, tập giá trị có thể xảy ra và cơ chế tạo dữ liệu rồi mới chọn tên phân phối*. Phân phối là mô hình cho sự bất định, không phải nhãn tự động gắn vào một cột chỉ vì cột đó có dtype số nguyên hay float.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **biến ngẫu nhiên rời rạc** và **liên tục**, xác suất một giá trị cụ thể và xác suất trong một khoảng.
2. Mô hình hóa một kết quả **thành công/thất bại** bằng Bernoulli, với tham số xác suất `p`.
3. Mô hình hóa **số lần thành công trong `n` phép thử** bằng phân phối nhị thức; tính `P(X=k)`, `P(X≥k)`, kỳ vọng và phương sai.
4. Mô hình hóa **số sự kiện trong một khoảng thời gian/không gian cố định** bằng Poisson với cường độ `λ` phù hợp đơn vị tiếp xúc (*exposure*).
5. Diễn giải Gaussian bằng trung bình `μ` và độ lệch chuẩn `σ`, chuẩn hóa **z-score** và nhận biết giới hạn của mô hình liên tục đối xứng.
6. Dùng **pandas, NumPy và SciPy** để tính xác suất lý thuyết, ước lượng sơ bộ từ dữ liệu và mô phỏng có seed.
7. Nhận diện vi phạm giả định: các lượt thử không độc lập, xác suất thay đổi, cường độ sự kiện không ổn định, phương sai lớn hơn trung bình, dữ liệu thiếu và thiên lệch lấy mẫu.
8. Viết nhận xét nghiệp vụ có phân biệt rõ **thống kê quan sát được**, **giả định mô hình**, **độ bất định** và **quyết định cần kiểm tra thêm**.

## 2. Biến ngẫu nhiên và xác suất: ngôn ngữ chung

**Biến ngẫu nhiên** (*random variable*) là đại lượng số mà giá trị phụ thuộc vào một kết quả chưa biết trước. Một số biến có thể nhận **một tập giá trị đếm được** (*rời rạc*); số khác được mô hình hóa trên **một khoảng liên tục**.

| Ví dụ | Biến ngẫu nhiên | Tập giá trị phù hợp | Loại |
|---|---|---|---|
| Một lượt truy cập đủ điều kiện có tạo đơn trong 24 giờ không? | `Y=1` nếu có, `Y=0` nếu không | `{0, 1}` | Rời rạc nhị phân |
| Có bao nhiêu lượt trong 20 lượt đủ điều kiện tạo đơn? | `K` | `{0,1,...,20}` | Rời rạc, có giới hạn trên |
| Số yêu cầu hỗ trợ trong một giờ | `N` | `{0,1,2,...}` | Rời rạc, không có mức trần cố định trong mô hình |
| Thời gian giao thiết bị, tính bằng phút | `T` | Số thực dương trong thực tế | Liên tục |

Với biến rời rạc, ta có thể tính **xác suất tại một giá trị**, ví dụ `P(K=3)`. Với phân phối liên tục có mật độ, xác suất ở một **điểm duy nhất** bằng 0: `P(T=40)=0`. Khi đó cần hỏi `P(T<40)`, `P(T>50)` hoặc `P(30≤T≤50)`.

**PMF** (*probability mass function*) cho xác suất trên từng giá trị rời rạc. **PDF** (*probability density function*) là mật độ của biến liên tục: giá trị PDF tại một điểm **không phải xác suất** tại chính điểm đó. **CDF** (*cumulative distribution function*) cho `P(X≤x)`; với biến liên tục có thể lấy xác suất khoảng bằng hiệu hai giá trị CDF.

### 2.1. Kỳ vọng và phương sai đo gì?

- **Kỳ vọng** `E[X]` là trung bình lý thuyết theo mô hình phân phối; không nhất thiết là giá trị mà một lần quan sát sẽ nhận.
- **Phương sai** `Var(X)` mô tả độ phân tán quanh kỳ vọng; đơn vị là **bình phương đơn vị gốc**.
- **Độ lệch chuẩn** `SD(X)=sqrt(Var(X))` có cùng đơn vị với biến.

Ví dụ, “kỳ vọng có 3 đơn trên 20 lượt” **không** có nghĩa chắc chắn sẽ có đúng 3 đơn. Xác suất được đúng 3 là một câu hỏi riêng.

### 2.2. Nhìn nhanh mối liên hệ giữa bốn phân phối

~~~mermaid
flowchart TD
    A["Xác định câu hỏi và một đơn vị quan sát"] --> B{"Biến nhận những giá trị nào?"}
    B -- "0 hoặc 1" --> C["Bernoulli(p)"]
    B -- "Số thành công trong n lượt thử" --> D["Binomial(n,p)"]
    B -- "Số sự kiện theo thời gian/exposure" --> E["Poisson(λ)"]
    B -- "Đại lượng liên tục, gần đối xứng" --> F["Gaussian(μ,σ²)"]
    C --> G["Kiểm tra p và tính độc lập"]
    D --> G
    E --> H["Kiểm tra cường độ, exposure, phân tán"]
    F --> I["Kiểm tra hình dạng, miền hợp lệ, đuôi"]
    G --> J["Đối soát dữ liệu và đánh giá mô hình"]
    H --> J
    I --> J
~~~

Sơ đồ là **bước chọn ứng viên**, không bảo đảm dữ liệu thực sự tuân theo phân phối. Một biến đếm vẫn có thể không phù hợp Poisson; một biến thời gian vẫn có thể lệch phải và không phù hợp Gaussian.

## 3. Tình huống dữ liệu giả định xuyên suốt

Giả sử một nền tảng cho thuê có ba luồng ghi nhận khác nhau. **Tất cả dữ liệu và tham số trong bài đều giả định nhằm học tập**, không phải số liệu công ty hoặc dự báo đã được kiểm định.

### 3.1. Luồng A: chuyển đổi từ lượt truy cập sang đơn

Xét **20 lượt truy cập đủ điều kiện** trong một cửa sổ quan sát đã khép lại. Mỗi lượt thuộc một người dùng khác nhau trong ví dụ để tránh trùng lặp, và được gắn:

- `converted=1` nếu có ít nhất một đơn thuê hợp lệ trong **24 giờ kể từ lượt truy cập**.
- `converted=0` nếu không có đơn trong cùng 24 giờ, sau khi đã đủ thời gian theo dõi.

Dãy nhị phân theo thứ tự lượt:

~~~text
1, 0, 0, 0, 0, 0, 1, 0, 0, 0,
0, 0, 1, 0, 0, 0, 0, 0, 0, 0
~~~

Có **3 lượt chuyển đổi trên 20 lượt**, nên tỷ lệ quan sát được là:

\[
\widehat{p}=\frac{3}{20}=0{,}15=15\%.
\]

Trong những phần tính xác suất tiếp theo, dùng **`p=0.15` làm tham số mô hình minh họa**. `p` là xác suất thật giả định của cơ chế; `\widehat{p}` là **ước lượng từ dữ liệu hữu hạn**. Việc cả hai đều có giá trị 0,15 trong ví dụ **không có nghĩa ta đã biết chính xác xác suất thật**. Mẫu 20 lượt là rất nhỏ.

### 3.2. Luồng B: yêu cầu hỗ trợ trong 12 khoảng một giờ

Giả sử quan sát 12 giờ UTC liên tiếp, mỗi giờ đủ dữ liệu, không bị mất log:

| Giờ thứ | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Số yêu cầu | 2 | 3 | 1 | 4 | 0 | 5 | 3 | 2 | 4 | 1 | 2 | **9** |

Tổng **36 yêu cầu trong 12 giờ**; trung bình quan sát là **3 yêu cầu/giờ**. Ta dùng mô hình **Poisson có `λ=3` sự kiện/giờ** làm giả định để minh họa công thức. Cần kiểm tra tính phù hợp, vì phương sai số yêu cầu trong 12 giờ **không bằng** 3.

### 3.3. Luồng C: thời gian giao thiết bị

Để minh họa một biến liên tục, **giả định** thời gian giao `T` (phút) gần phân phối Gaussian với:

\[
T\sim\mathcal N(\mu=40,\ \sigma^2=100).
\]

Nghĩa là trung bình mô hình **40 phút**, độ lệch chuẩn **10 phút**. **Đây là tham số giả định**, không ước lượng từ 20 lượt truy cập hoặc 12 giờ yêu cầu hỗ trợ ở trên; ba luồng dữ liệu khác đơn vị và không thể cộng dồn thành một mẫu.

Thời gian giao thực tế không thể âm và thường bị lệch phải do sự cố kéo dài, nên Gaussian chỉ là **ứng viên cần kiểm định**. Trong ví dụ, nó được dùng để học phép tính CDF và z-score, không phải tuyên bố phân phối thời gian giao trong vận hành đã được xác minh.

## 4. Bernoulli: một phép thử, hai kết quả

### 4.1. Định nghĩa và công thức

Một biến `Y` tuân theo **Bernoulli(p)** nếu:

\[
P(Y=1)=p,\qquad P(Y=0)=1-p,\qquad 0\le p\le1.
\]

Hàm xác suất có thể viết:

\[
P(Y=y)=p^y(1-p)^{1-y},
\qquad y\in\{0,1\}.
\]

Kỳ vọng và phương sai là:

\[
E[Y]=p,\qquad \operatorname{Var}(Y)=p(1-p).
\]

Với `p=0.15`:

| Giá trị `Y` | Diễn giải | Xác suất |
|---|---|---:|
| `0` | Lượt truy cập không chuyển đổi trong cửa sổ xác định | **0,85** |
| `1` | Lượt truy cập chuyển đổi | **0,15** |

- `E[Y]=0.15`: trung bình lý thuyết của mã nhị phân 0/1 là 0,15.
- `Var(Y)=0.15×0.85=0.1275`.
- Độ lệch chuẩn Bernoulli là `\sqrt{0.1275}≈0.3571` trên thang 0/1.

**Đơn vị quan sát** là “một lượt đủ điều kiện”, không phải toàn bộ người dùng nền tảng. Nếu một người truy cập năm lần, năm lượt có thể tương quan; khi đó không thể tự coi năm phép thử là độc lập.

### 4.2. Bernoulli có phù hợp mọi biến nhị phân?

Chỉ khi định nghĩa kết quả và cửa sổ quan sát nhất quán. Ví dụ:

- “Đã thanh toán trong 24 giờ” khác “đã tạo đơn trong 24 giờ”.
- “Đã từng đặt thuê” khác “đặt thuê từ lượt truy cập hiện tại”.
- “Chưa có đơn vì **chưa đủ 24 giờ theo dõi**” khác thất bại `0`.
- Người dùng mất tracking, bot, giao dịch bị huỷ hoặc attribution không chắc chắn không được tự biến thành `0`.

Hồ sơ dữ liệu phải đếm số kết quả **0, 1, thiếu/chưa đủ thời gian theo dõi**. Bernoulli mô hình hóa kết quả sau khi **quy tắc phân loại** đã được làm rõ.

### 4.3. Ước lượng xác suất từ mẫu

Với `n` kết quả Bernoulli quan sát độc lập, cùng xác suất, một ước lượng phổ biến là tỷ lệ thành công:

\[
\widehat{p}=\frac{\sum_{i=1}^nY_i}{n}.
\]

Ở mẫu minh họa `3/20=0.15`. Nhưng **0,15 không chắc chắn là xác suất của mọi người dùng hoặc mọi thời điểm**. Chưa biết mẫu có đại diện hay không, xác suất có ổn định theo kênh/ngày/khách hay không và sai số lấy mẫu lớn đến đâu.

Ví dụ, khoảng tin cậy **Wilson hai phía 95%** theo công thức thường dùng cho 3/20 (giả sử lấy mẫu Bernoulli độc lập phù hợp) xấp xỉ **5,2%–36,0%**. Khoảng rất rộng; nó nhắc rằng mẫu nhỏ không hỗ trợ kết luận chính xác tới vài điểm phần trăm. Khoảng này mô tả **độ bất định của ước lượng trong các giả định lấy mẫu**, không chữa được thiên lệch chọn mẫu hoặc tracking thiếu.

## 5. Nhị thức (binomial): đếm thành công trong `n` phép thử

### 5.1. Từ Bernoulli sang binomial

Nếu `Y_1,...,Y_n` là **n phép thử Bernoulli độc lập**, mỗi phép có **cùng xác suất `p`**, thì số lần thành công:

\[
K=\sum_{i=1}^{n}Y_i
\]

có phân phối:

\[
K\sim\operatorname{Binomial}(n,p).
\]

Công thức xác suất:

\[
P(K=k)=\binom{n}{k}p^k(1-p)^{n-k},
\quad k=0,1,\ldots,n.
\]

Hệ số tổ hợp:

\[
\binom{n}{k}=\frac{n!}{k!(n-k)!}
\]

đếm số cách chọn `k` thành công trong `n` phép thử khi thứ tự không quan trọng.

### 5.2. Điều kiện áp dụng

| Điều kiện | Ví dụ phù hợp | Dấu hiệu không phù hợp |
|---|---|---|
| `n` phép thử cố định | 20 lượt truy cập đã chọn trước khi theo dõi | Dừng thu thập ngay khi đạt 3 đơn rồi vẫn dùng Binomial(20, p) |
| Mỗi thử có 0/1 | Có/không có đặt đơn hợp lệ trong 24 giờ | Một lượt có thể được tính 3 đơn và lưu `3` |
| Cùng `p` | Các lượt có thể xem tương đương trong phạm vi mô hình | Kênh app/web khác xác suất, p đổi theo giờ |
| Độc lập | Mỗi người một lượt, không ảnh hưởng trực tiếp | Cùng người nhiều phiên, nhóm bạn ảnh hưởng nhau, thay đổi theo chiến dịch |
| Quan sát đầy đủ | Mọi lượt đã qua đủ 24 giờ để gắn 0/1 | Nhiều lượt mới chưa đủ thời gian chuyển đổi |

Nếu xác suất khác nhau giữa phép thử nhưng vẫn độc lập, tổng có thể theo **Poisson-binomial** chứ không phải binomial với một `p` chung. Nếu các phép thử tương quan, phương sai cũng khác công thức binomial đơn giản.

### 5.3. Ví dụ: trong 20 lượt có bao nhiêu lượt đặt đơn?

Giả định `n=20`, `p=0.15`:

\[
K\sim\operatorname{Binomial}(20,0.15).
\]

Kỳ vọng và phương sai:

\[
E[K]=np=20\times0.15=\boxed{3},
\]

\[
\operatorname{Var}(K)=np(1-p)
=20\times0.15\times0.85=\boxed{2.55},
\]

\[
SD(K)=\sqrt{2.55}\approx\boxed{1.60\ \text{lượt}}.
\]

**Kỳ vọng 3 lượt không đồng nghĩa chắc chắn đúng 3 lượt.** Những xác suất cụ thể là:

| Câu hỏi | Biểu thức | Xác suất (xấp xỉ) |
|---|---|---:|
| Không lượt nào chuyển đổi | `P(K=0)=(0.85)^20` | **3,88%** |
| Có đúng 3 lượt chuyển đổi | `P(K=3)=C(20,3)×0.15³×0.85¹⁷` | **24,28%** |
| Có **ít nhất 4** lượt chuyển đổi | `P(K≥4)=1−P(K≤3)` | **35,23%** |

Cách tính `P(K≥4)` là cộng các xác suất từ 4 tới 20 hoặc lấy **1 trừ CDF tại 3**:

\[
P(K\ge4)=1-\sum_{k=0}^{3}
\binom{20}{k}(0.15)^k(0.85)^{20-k}
\approx0.35227.
\]

Con số 35,23% là **xác suất trong mô hình giả định**, không chứng minh rằng lần triển khai chiến dịch tiếp theo có đúng xác suất này nếu p thay đổi, chiến dịch chọn khách khác hoặc tracking chưa đủ.

### 5.4. Tỷ lệ `K/n` và độ biến thiên

Khi báo tỷ lệ chuyển đổi `R=K/n` với `n` cố định:

\[
E[R]=p,\qquad \operatorname{Var}(R)=\frac{p(1-p)}{n}
\]

theo giả định Bernoulli độc lập cùng xác suất. Với n lớn hơn, độ biến thiên do lấy mẫu của tỷ lệ thường nhỏ hơn. Nhưng **thêm nhiều lượt từ cùng người dùng hoặc chỉ thêm lượt từ một phân khúc đặc biệt** không nhất thiết cải thiện khả năng suy rộng đến toàn bộ khách.

## 6. Poisson: đếm sự kiện theo một khoảng thời gian hoặc exposure

### 6.1. Định nghĩa và công thức

Poisson thường được dùng làm mô hình cơ sở cho **số sự kiện xảy ra trong một khoảng** với cường độ ổn định, khi các sự kiện xuất hiện theo cơ chế thích hợp.

Nếu `N` là số sự kiện trong một khoảng với tham số `λ>0`:

\[
N\sim\operatorname{Poisson}(\lambda).
\]

Hàm xác suất:

\[
P(N=k)=\frac{e^{-\lambda}\lambda^k}{k!},
\qquad k=0,1,2,\ldots
\]

Với Poisson:

\[
E[N]=\lambda,\qquad
\operatorname{Var}(N)=\lambda,\qquad
SD(N)=\sqrt{\lambda}.
\]

**Điểm nhận diện:** mô hình Poisson cơ bản có **kỳ vọng bằng phương sai** trên những khoảng tiếp xúc tương đương và cùng cường độ. Đây là giả định mạnh, có thể bị vi phạm trong dữ liệu kinh doanh.

### 6.2. Cường độ theo giờ khác tham số cho cả khoảng

Giả sử cường độ `r=3` yêu cầu hỗ trợ **mỗi giờ**. Với `t` giờ và giả định cường độ không đổi:

\[
\lambda_t=r\times t.
\]

| Độ dài khoảng | `λ_t` tương ứng | Diễn giải |
|---|---:|---|
| 1 giờ | **3** | Kỳ vọng 3 yêu cầu trong một giờ |
| 2 giờ | **6** | Kỳ vọng 6 yêu cầu trong hai giờ |
| 30 phút | **1,5** | Kỳ vọng 1,5 yêu cầu trong nửa giờ |

**Kỳ vọng 1,5 yêu cầu không có nghĩa sẽ quan sát 1,5 yêu cầu**: số sự kiện thực tế vẫn là một số nguyên.

Không so một giờ với hai giờ bằng cách dùng cùng `λ=3`. Khi thời lượng, số điểm bán hoặc số khách đang hoạt động khác nhau, phải đưa **exposure** vào mô hình. Trong mô hình hồi quy Poisson, exposure thường được biểu diễn bằng **offset log(exposure)** khi giả định tốc độ cố định theo mỗi đơn vị exposure.

### 6.3. Ví dụ tính xác suất trên một giờ

Với `λ=3` yêu cầu/giờ:

\[
P(N=0)=e^{-3}\approx\boxed{0.04979=4.98\%}.
\]

Muốn xác suất **ít nhất 5 yêu cầu**:

\[
P(N\ge5)
=1-\sum_{k=0}^{4}\frac{e^{-3}3^k}{k!}
\approx\boxed{0.18474=18.47\%}.
\]

Nếu đếm yêu cầu trong **hai giờ liên tiếp** và cường độ không đổi, tham số là `λ=6`; xác suất không có yêu cầu nào:

\[
P(N_{2h}=0)=e^{-6}\approx0.00248
\quad (\text{khoảng }0.25\%).
\]

Các xác suất trên chỉ đúng cho **mô hình Poisson(λ) đã giả định**. Không thể suy trực tiếp từ bảng 12 giờ nhỏ rằng các sự kiện ngoài đời chắc chắn tuân theo Poisson.

### 6.4. Điều kiện cần cân nhắc

Mô hình quá trình Poisson đồng nhất cơ bản thường dựa trên:

- **Cường độ ổn định** trong khoảng được xét.
- Số sự kiện trong các khoảng **không chồng lấn độc lập** theo mô hình.
- Sự kiện không đến thành từng **cụm** do nguyên nhân chung; xác suất nhiều sự kiện trong khoảng rất ngắn đủ nhỏ theo mô hình thời gian liên tục.
- Cùng một định nghĩa sự kiện và **độ phủ theo dõi đủ**.
- Exposure được đo nhất quán.

Trong hoạt động thuê thiết bị, các yêu cầu hỗ trợ có thể tập trung sau một sự cố hệ thống hoặc vào giờ cao điểm. Khi đó cường độ không ổn định và sự kiện có thể phụ thuộc nhau, làm Poisson đồng nhất không phù hợp.

### 6.5. Kiểm tra sơ bộ bằng dữ liệu 12 giờ

Dãy minh họa:

\[
(2,3,1,4,0,5,3,2,4,1,2,9).
\]

- Số giờ quan sát: **12**.
- Tổng yêu cầu: **36**.
- Trung bình mẫu: **36/12 = 3 yêu cầu/giờ**.
- Tổng bình phương độ lệch quanh mean 3 là **62**.
- **Phương sai mẫu**: `62/(12−1)=62/11≈5.64` (yêu cầu²).

Tỷ số phân tán mẫu (*dispersion index* sơ bộ):

\[
\frac{s^2}{\bar{x}}
=\frac{62/11}{3}
=\frac{62}{33}\approx1.88.
\]

Phương sai mẫu cao hơn trung bình quan sát; đây là **dấu hiệu cần kiểm tra overdispersion**, nhưng **không phải kết luận kiểm định** từ 12 giờ nhỏ. Sự khác nhau cũng chịu sai số lấy mẫu, và một giờ có 9 yêu cầu có ảnh hưởng lớn.

Trước khi thay mô hình, nên đối chiếu:

1. Có giờ cao điểm, cuối tuần hoặc sự cố chung không?
2. Có những giờ `0` thực sự đã được đưa vào dữ liệu chưa?
3. Các giờ có **cùng exposure** không, hay số khách và đại lý hoạt động khác nhau?
4. Một người có gửi nhiều yêu cầu liên quan trong cùng giờ không?
5. Có cần phân đoạn cường độ theo giờ, hồi quy Poisson với covariates, **negative binomial** cho overdispersion hoặc mô hình zero-inflated khi cơ chế tạo nhiều số 0 thật sự phù hợp không?

Không chọn negative binomial chỉ vì thấy một tỷ số lớn trong mẫu nhỏ. Việc thay thế phải dựa trên cơ chế nghiệp vụ, chẩn đoán và đánh giá dữ liệu ngoài mẫu.

## 7. Gaussian (Normal): biến liên tục gần đối xứng

### 7.1. Định nghĩa

Một biến liên tục `T` theo phân phối chuẩn:

\[
T\sim\mathcal N(\mu,\sigma^2),
\]

trong đó `\mu` là kỳ vọng và `\sigma>0` là **độ lệch chuẩn**, còn `\sigma^2` là phương sai.

Hàm mật độ:

\[
f(t)=\frac{1}{\sigma\sqrt{2\pi}}
\exp\left(-\frac{(t-\mu)^2}{2\sigma^2}\right).
\]

Đồ thị có dạng chuông, **đối xứng quanh `μ`**, và phân phối liên tục trên **toàn trục số thực**. Đặc điểm sau là lý do phải cẩn thận khi mô hình hóa **thời gian, giá tiền, khoảng cách** vốn không được âm.

### 7.2. Chuẩn hóa thành z-score

Với giả định thời gian giao:

\[
T\sim\mathcal N(40,10^2)
\quad \text{(đơn vị phút)}.
\]

Chuẩn hóa:

\[
Z=\frac{T-\mu}{\sigma}
=\frac{T-40}{10}
\sim\mathcal N(0,1).
\]

Để tìm xác suất giao **trễ hơn 50 phút**:

\[
P(T>50)=P\left(Z>\frac{50-40}{10}\right)
=P(Z>1)\approx\boxed{0.1587=15.87\%}.
\]

Xác suất giao từ **30 đến 50 phút**:

\[
P(30\le T\le50)
=P(-1\le Z\le1)
\approx\boxed{0.6827=68.27\%}.
\]

Mô hình liên tục có:

\[
P(T=40)=0.
\]

Con số `f(40)` của PDF nếu tính ra **không** phải `P(T=40)`. Với thời gian thực đo đến từng phút, một giá trị được hiển thị “40 phút” có thể đại diện một khoảng làm tròn, nên phải định nghĩa **khoảng đo** trước khi gán xác suất.

### 7.3. Vấn đề thời gian giao không thể âm

Phân phối chuẩn cho xác suất dương cả ở vùng thời gian âm. Trong ví dụ:

\[
P(T<0)=P(Z<-4)\approx0.0000317
\]

tức **khoảng 0,00317%**, rất nhỏ nhưng không bằng 0. Nếu trung bình chỉ 5 phút và SD 3 phút, xác suất âm theo Gaussian sẽ lớn hơn đáng kể, làm mô hình kém hợp lý hơn.

**Gaussian không mặc định là mô hình tốt cho mọi thời gian giao.** Dữ liệu thời gian chờ thường có đuôi phải do sự cố hiếm, có thể phù hợp hơn với **lognormal, gamma** hoặc mô hình khác sau khi kiểm tra. Nếu có SLA, nên đặc biệt kiểm tra khả năng dự báo **đuôi phải**, không chỉ mean và SD.

### 7.4. Khi nào Gaussian xuất hiện trong thống kê?

Ngoài mô hình biến đo liên tục gần đối xứng, Gaussian còn xuất hiện qua **định lý giới hạn trung tâm** (*central limit theorem*, CLT): trong các điều kiện thích hợp, phân phối của **trung bình/tổng đã chuẩn hóa** của nhiều quan sát có thể xấp xỉ chuẩn.

Nhưng cần phân biệt:

- **Dữ liệu từng đơn** có phân phối chuẩn?
- Hay **ước lượng trung bình của nhiều đơn** gần chuẩn dưới điều kiện lấy mẫu?

Hai câu không giống nhau. CLT không làm mọi thời lượng thuê cá nhân trở thành Gaussian, cũng không tự khắc phục lệch mẫu, phụ thuộc giữa đơn hoặc phương sai vô hạn.

## 8. Bảng so sánh bốn phân phối

| Thuộc tính | Bernoulli | Binomial (nhị thức) | Poisson | Gaussian |
|---|---|---|---|---|
| Biến | Một kết quả 0/1 | Số thành công trong `n` phép thử | Số sự kiện trong một exposure | Đại lượng liên tục |
| Miền | `0,1` | `0,...,n` | `0,1,2,...` | Số thực `(-∞,+∞)` |
| Tham số | `p` | `n,p` | `λ` cho đúng khoảng | `μ,σ` hoặc `μ,σ²` |
| Kỳ vọng | `p` | `np` | `λ` | `μ` |
| Phương sai | `p(1−p)` | `np(1−p)` | `λ` | `σ²` |
| Ví dụ | Lượt có đặt đơn không | Số lượt đặt trong 20 lượt | Số yêu cầu trong 1 giờ | Thời gian giao tính phút |
| Nguy cơ mô hình | Trạng thái 0/1 chưa đủ theo dõi | Lượt không độc lập hoặc `p` đổi | Cường độ đổi, nhiều cụm sự kiện | Lệch phải, cận 0, nhiều đỉnh |

**Lưu ý thuật ngữ:** trong Python, một lệnh `poisson.pmf(5, 3)` tính xác suất **đúng 5** sự kiện. Để tính **ít nhất 5**, cần `poisson.sf(4, 3)`; `sf` là **survival function** bằng `P(X>4)`, giúp tránh nhầm `≥` với `>`.

## 9. Python thực hành: tính xác suất và đối soát ví dụ

Đoạn mã dưới đây có thể chạy độc lập sau khi cài **NumPy, pandas và SciPy** phù hợp với môi trường Python. Bài không yêu cầu đọc file hoặc kết nối mạng. Mã minh họa **tính toán**; nó không thay thế việc kiểm định dữ liệu thật phù hợp phân phối.

### 9.1. Dữ liệu mô phỏng quan sát ban đầu

~~~python
import math
import numpy as np
import pandas as pd
from scipy.stats import bernoulli, binom, poisson, norm

# 20 lượt truy cập đủ điều kiện, 3 chuyển đổi.
converted = pd.Series([
    1, 0, 0, 0, 0, 0, 1, 0, 0, 0,
    0, 0, 1, 0, 0, 0, 0, 0, 0, 0,
], dtype="Int64")

# 12 giờ đủ dữ liệu, tổng 36 yêu cầu hỗ trợ.
hourly_requests = pd.Series([
    2, 3, 1, 4, 0, 5, 3, 2, 4, 1, 2, 9
], dtype="Int64")

assert len(converted) == 20
assert int(converted.sum()) == 3
assert len(hourly_requests) == 12
assert int(hourly_requests.sum()) == 36

p_hat = float(converted.mean())
lambda_hat = float(hourly_requests.mean())
sample_variance_requests = float(hourly_requests.var(ddof=1))

print("p_hat:", p_hat)                    # 0.15
print("lambda_hat (yêu cầu/giờ):", lambda_hat)  # 3.0
print("Sample variance giờ:", sample_variance_requests)
# 62/11 ≈ 5.63636
~~~

Ở đây `p_hat` và `lambda_hat` là **ước lượng điểm từ quan sát**. Trong các bước sau, ta dùng `p=0.15` và `λ=3` như tham số mô hình **minh họa**, không tuyên bố các ước lượng nhỏ này đã được kiểm định.

### 9.2. Bernoulli và nhị thức

~~~python
p = 0.15
n = 20

# Bernoulli: một lượt chuyển đổi hoặc không.
p_failure = bernoulli.pmf(0, p)
p_success = bernoulli.pmf(1, p)

# Nhị thức: số chuyển đổi trong n=20 lượt.
p_exactly_3 = binom.pmf(3, n, p)
p_at_least_4 = binom.sf(3, n, p)   # P(K > 3) = P(K >= 4)
p_zero = binom.pmf(0, n, p)

theoretical_mean = binom.mean(n, p)
theoretical_var = binom.var(n, p)
theoretical_std = binom.std(n, p)

print("Bernoulli P(0), P(1):", p_failure, p_success)
# 0.85, 0.15

print("Binomial P(K=0):", p_zero)          # ≈ 0.03876
print("Binomial P(K=3):", p_exactly_3)     # ≈ 0.24283
print("Binomial P(K>=4):", p_at_least_4)  # ≈ 0.35227
print("E, Var, SD:", theoretical_mean, theoretical_var,
      theoretical_std)
# 3.0, 2.55, ≈ 1.59687

# Đối soát bằng công thức, không phụ thuộc cài đặt PMF.
manual_p3 = math.comb(n, 3) * p**3 * (1-p)**(n-3)
manual_p_ge4 = 1 - sum(
    math.comb(n, k) * p**k * (1-p)**(n-k)
    for k in range(4)
)

assert np.isclose(manual_p3, p_exactly_3)
assert np.isclose(manual_p_ge4, p_at_least_4)
assert np.isclose(theoretical_var, n*p*(1-p))
~~~

**Vì sao dùng `sf`?** Với các xác suất đuôi rất nhỏ, hàm survival chuyên dụng có thể ổn định số hơn so với phép tính `1-cdf` đơn giản. Với ngưỡng nguyên, nhớ rằng `sf(k)` trả xác suất **lớn hơn `k`**, không phải **lớn hơn hoặc bằng `k`**.

### 9.3. Poisson theo một và hai giờ

~~~python
lambda_per_hour = 3.0

p_zero_1h = poisson.pmf(0, mu=lambda_per_hour)
p_at_least_5_1h = poisson.sf(4, mu=lambda_per_hour)

lambda_2h = lambda_per_hour * 2
p_zero_2h = poisson.pmf(0, mu=lambda_2h)

print("P(0 yêu cầu trong 1h):", p_zero_1h)
# ≈ 0.049787
print("P(>=5 yêu cầu trong 1h):", p_at_least_5_1h)
# ≈ 0.184737
print("P(0 yêu cầu trong 2h):", p_zero_2h)
# ≈ 0.002479

print("Var/Mean mẫu:", sample_variance_requests/lambda_hat)
# ≈ 1.879; dấu hiệu cần xem overdispersion, chưa là kết luận.
~~~

Nếu giờ có khác nhau về **độ dài hoặc số nhân viên/khách đủ điều kiện**, không nên coi mỗi dòng là cùng exposure. Phải chuẩn hóa tốc độ và dùng tham số phù hợp với từng hàng.

### 9.4. Gaussian: tính xác suất khoảng và đuôi

~~~python
mu_minutes = 40.0
sigma_minutes = 10.0

p_later_than_50 = norm.sf(
    50, loc=mu_minutes, scale=sigma_minutes
)
p_between_30_and_50 = (
    norm.cdf(50, loc=mu_minutes, scale=sigma_minutes)
    - norm.cdf(30, loc=mu_minutes, scale=sigma_minutes)
)
p_negative_time = norm.cdf(
    0, loc=mu_minutes, scale=sigma_minutes
)

z_50 = (50 - mu_minutes) / sigma_minutes

print("z của 50 phút:", z_50)         # 1.0
print("P(T>50):", p_later_than_50)   # ≈ 0.158655
print("P(30<=T<=50):", p_between_30_and_50)  # ≈ 0.682689
print("P(T<0):", p_negative_time)    # ≈ 0.00003167

assert np.isclose(z_50, 1.0)
assert np.isclose(p_later_than_50, norm.sf(1))
~~~

Khác với các phân phối đếm, Gaussian mô hình hóa biến **liên tục**, nên biểu thức “đúng 50 phút” không có cùng ý nghĩa với “đúng 5 yêu cầu”. Nếu dữ liệu được làm tròn tới phút, có thể cần xác suất **một khoảng** quanh 50.

### 9.5. Kiểm tra tần suất bằng mô phỏng với seed

Mô phỏng giúp kiểm tra trực giác xác suất và hỗ trợ minh họa biến thiên; nó **không** chứng minh phân phối đúng với dữ liệu thật.

~~~python
rng = np.random.default_rng(42)
n_simulations = 100_000

# Nhị thức: 100.000 nhóm, mỗi nhóm 20 lượt với p=0.15.
sim_conversions = rng.binomial(
    n=20, p=0.15, size=n_simulations
)

# Poisson: 100.000 khoảng một giờ với lambda=3.
sim_requests = rng.poisson(
    lam=3.0, size=n_simulations
)

# Gaussian: 100.000 thời gian giao theo giả định N(40, 10^2).
sim_delivery = rng.normal(
    loc=40.0, scale=10.0, size=n_simulations
)

print("Mô phỏng P(K>=4):", np.mean(sim_conversions >= 4))
print("Lý thuyết:", binom.sf(3, 20, 0.15))

print("Mô phỏng P(N>=5):", np.mean(sim_requests >= 5))
print("Lý thuyết:", poisson.sf(4, 3.0))

print("Mô phỏng P(T>50):", np.mean(sim_delivery > 50))
print("Lý thuyết:", norm.sf(50, loc=40, scale=10))
~~~

Kết quả mô phỏng phải **gần** giá trị lý thuyết khi số lần lặp đủ lớn; không buộc chúng bằng nhau tuyệt đối. Seed giúp tái lập trong môi trường phù hợp, nhưng kết luận xác suất đến từ **mô hình**, không phải may rủi của một lần mô phỏng.

## 10. Vì sao phải kiểm tra cơ chế dữ liệu trước khi chọn mô hình?

### 10.1. Bernoulli và binomial: độc lập, cùng xác suất

Trong ứng dụng thật:

- Một người có thể có **nhiều phiên**, làm các kết quả 0/1 phụ thuộc nhau.
- Tỷ lệ chuyển đổi có thể khác rõ giữa **app, web, khách mới, khách quay lại**.
- Chiến dịch đang chạy có thể đổi xác suất trong ngày.
- Lượt mới ở cuối kỳ chưa có đủ **24 giờ theo dõi**.

Khi những điều trên tồn tại, một Binomial(n, p) duy nhất có thể đánh giá sai phương sai. Những hướng phân tích khác gồm **phân tầng theo nhóm**, mô hình hồi quy logistic có đặc trưng phù hợp, mô hình hiệu ứng ngẫu nhiên hoặc mô hình hóa theo người dùng, tùy câu hỏi và cấu trúc phụ thuộc. Đừng tự kết luận biến 0/1 phải có cùng xác suất ở mọi nhóm.

### 10.2. Poisson: phương sai không phải luôn bằng trung bình trong dữ liệu

Nếu số yêu cầu theo giờ có nhiều cụm do sự cố hoặc giờ cao điểm, một Poisson đồng nhất có thể **dự báo thiếu các giờ cực tải**. Ngược lại, quá trình được điều tiết chặt có thể có **underdispersion** (phương sai nhỏ hơn trung bình).

Hãy thử vẽ **histogram số sự kiện mỗi giờ**, so mean/variance theo khung giờ, kiểm tra tự tương quan, giờ không phát sinh và exposure. Nếu có thời điểm nguồn bị mất log, **đếm 0 sự kiện** ở những giờ đó là sai: cần phân biệt không có yêu cầu với **không có dữ liệu**.

### 10.3. Gaussian: hình dạng và miền giá trị

Nếu thời gian giao có đuôi phải dài, một mô hình Gaussian có thể:

- Ước lượng xác suất trễ SLA không chính xác.
- Cho giá trị âm không thể xảy ra.
- Bỏ qua nhiều nhóm thời gian khác nhau, ví dụ nội thành và ngoại thành.

Nên xem **histogram, Q–Q plot, phân vị, đuôi và kết quả dự báo ngoài mẫu**. Không nên chọn Gaussian chỉ vì mean/SD dễ tính hoặc vì phân phối có vài điểm nhìn giống hình chuông.

### 10.4. Cỡ mẫu và độ không chắc chắn

Tỷ lệ 3/20 là **15%**, nhưng khoảng Wilson 95% theo giả định lấy mẫu phù hợp rất rộng. Tương tự, trung bình 3 yêu cầu/giờ từ **12 giờ** có thể không đại diện giờ cao điểm hoặc ngày cuối tuần. Nếu chỉ có vài thời gian giao, việc ước lượng `μ` và `σ` cũng có sai số lớn.

Khi phát biểu kết quả, tách:

1. **Thống kê quan sát:** 3 chuyển đổi/20 lượt; 36 yêu cầu/12 giờ.
2. **Tham số mô hình giả định/ước lượng:** p = 0,15; λ = 3/h; Gaussian (40, 10²).
3. **Xác suất dự báo có điều kiện:** những giá trị tính bởi phân phối.
4. **Độ không chắc chắn và giới hạn:** lấy mẫu, tracking, sai giả định, thời điểm dữ liệu.

## 11. Bernoulli, binomial và Poisson liên quan nhau ra sao?

### 11.1. Nhị thức là tổng Bernoulli

Đây là quan hệ **chính xác khi đủ giả định**:

\[
Y_i\sim\operatorname{Bernoulli}(p)
\quad \text{độc lập}
\Longrightarrow
\sum_{i=1}^{n}Y_i\sim\operatorname{Binomial}(n,p).
\]

Không cần dùng Poisson nếu số lượt thử `n` nhỏ và đã biết, còn xác suất chuyển đổi không phải sự kiện rất hiếm; nhị thức mô tả trực tiếp **số thành công tối đa không thể vượt n**.

### 11.2. Poisson xấp xỉ binomial cho sự kiện hiếm

Trong một giới hạn khi:

\[
n\to\infty,\qquad p\to0,\qquad np=\lambda
\]

giữ ở mức cố định, Binomial(n,p) tiến tới Poisson(λ). Đây là lý do Poisson đôi khi dùng để xấp xỉ số lần xảy ra một sự kiện rất hiếm trong **rất nhiều phép thử**.

Nhưng trong ví dụ `n=20, p=0.15`, kỳ vọng `np=3`, xác suất 15% không quá nhỏ và `n` không lớn. Không nên mặc định xấp xỉ Poisson sẽ tốt chỉ vì thấy `np=3`; khi có công cụ tính nhị thức chính xác, hãy ưu tiên dùng nhị thức cho số thành công trong 20 lượt.

### 11.3. Gaussian có thể xấp xỉ tổng nhị thức khi điều kiện phù hợp

Với `n` đủ lớn và cả `np`, `n(1-p)` đủ lớn, Binomial(n,p) có thể xấp xỉ bằng:

\[
K\approx\mathcal N\bigl(np,\ np(1-p)\bigr).
\]

Một quy tắc kinh nghiệm là kiểm tra `np≥5` và `n(1−p)≥5`, nhưng đây **không phải bảo đảm sai số nhỏ trong mọi tình huống**. Khi chuyển từ biến nguyên `K` sang Gaussian liên tục, có thể dùng **hiệu chỉnh liên tục**. Với `n=20,p=0.15`, `np=3<5`, do đó trong bài ưu tiên **nhị thức chính xác**, không dùng xấp xỉ chuẩn.

Tổng và **trung bình** của nhiều biến khác nhau cũng có thể gần Gaussian theo CLT nếu những điều kiện thích hợp được đáp ứng. Tuy nhiên, cần xét đúng **biến được xấp xỉ**, không suy Gaussian cho từng sự kiện chỉ vì số dòng lớn.

## 12. Lấy mẫu: phân phối đúng vẫn không sửa được mẫu bị lệch

### 12.1. Tổng thể, khung chọn mẫu và mẫu quan sát

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Tổng thể mục tiêu** | Muốn nói về ai, trong thời kỳ nào? | Mọi lượt truy cập đủ điều kiện trong tháng |
| **Khung chọn mẫu** | Những đơn vị nào có khả năng được chọn/ghi nhận? | Lượt có tracking hợp lệ trên app/web |
| **Mẫu quan sát** | Thực tế có dữ liệu cho những đơn vị nào? | 20 lượt đã qua đủ 24 giờ theo dõi |
| **Tham số tổng thể** | Giá trị chưa biết muốn ước lượng? | Xác suất chuyển đổi thật `p` |
| **Thống kê mẫu** | Tính từ dữ liệu có được | `p_hat=3/20` |

Nếu hệ thống chỉ ghi nhận thành công các phiên từ app, tỷ lệ `p_hat` không thể tự đại diện cho cả web, dù công thức Bernoulli/binomial đúng. Thiên lệch chọn mẫu hoặc mất dữ liệu không được chữa bằng tăng số lần mô phỏng.

### 12.2. Lấy mẫu độc lập khác dữ liệu thực tế có cụm

Ví dụ một nhóm người dùng quay lại nhiều lần, hoặc các yêu cầu hỗ trợ đến hàng loạt từ một lỗi chung. Các phép thử có thể **không độc lập**; phương sai của tổng có thêm các hạng **hiệp phương sai**:

\[
\operatorname{Var}\left(\sum_i Y_i\right)
=\sum_i\operatorname{Var}(Y_i)
+2\sum_{i<j}\operatorname{Cov}(Y_i,Y_j).
\]

Công thức binomial `np(1-p)` đã **ngầm cho các hiệp phương sai bằng 0** và mỗi thử có cùng p. Nếu tương quan dương, độ biến thiên của tổng thường **lớn hơn** mức dự báo bởi mô hình độc lập đơn giản.

### 12.3. Thời gian quan sát và dữ liệu chưa trưởng thành

Để phân loại “đặt đơn trong 24 giờ từ lượt truy cập”, một lượt vừa mới xảy ra chưa đủ 24 giờ **không phải thất bại**. Cần:

- Chốt **thời điểm nhận lượt** và cửa sổ chuyển đổi.
- Chỉ gán 0 khi **đủ thời gian theo dõi**, hoặc dùng phương pháp xử lý dữ liệu bị kiểm duyệt phù hợp.
- Theo dõi dữ liệu đến trễ, giao dịch huỷ và cách gắn đơn cho lượt.
- Ghi tỷ lệ mẫu có kết quả không xác định; không tự loại mà không đánh giá thiên lệch.

Đối với yêu cầu theo giờ, phải bảo đảm mọi giờ được tính có **đủ dữ liệu**. Đối với thời gian giao, chỉ dùng đơn đã giao có thể tạo **thiên lệch chọn mẫu** nếu những đơn giao rất lâu vẫn đang xử lý và bị loại khỏi mẫu.

## 13. Ứng dụng vào kế hoạch phân tích kinh doanh

### 13.1. Ước lượng số lượt đặt thuê trong chiến dịch

Nếu 20 lượt đủ điều kiện có xác suất chuyển đổi thật bằng 0,15 và độc lập, số lượt chuyển đổi có kỳ vọng 3 và SD khoảng 1,60. Đây là thông tin cho **kế hoạch năng lực** hoặc kịch bản, nhưng phải cập nhật p theo đối tượng và điều kiện chiến dịch.

Đừng lấy “trung bình 3” làm bảo đảm đạt KPI 3. Theo mô hình, xác suất **ít nhất 4** chỉ khoảng **35,23%**; kết quả thực tế có thể thấp hoặc cao hơn.

### 13.2. Bố trí năng lực hỗ trợ

Với Poisson(3/h), khả năng có **ít nhất 5 yêu cầu trong một giờ** khoảng 18,47%. Nếu nhân viên chỉ xử lý được 4 yêu cầu/giờ, đây là một **tín hiệu giả định** về nguy cơ quá tải, không phải xác suất chính xác hệ thống bị nghẽn: còn phải tính năng lực xử lý, tồn đọng, thời gian phục vụ và phân phối thời gian đến của yêu cầu.

Dữ liệu 12 giờ có phương sai mẫu lớn hơn trung bình nên cần kiểm tra **giờ cao điểm và cụm sự cố** trước khi sử dụng Poisson đồng nhất cho quyết định nhân sự.

### 13.3. Đánh giá SLA giao thiết bị

Gaussian (40 phút, SD 10 phút) cho xác suất mô hình **giao trễ hơn 50 phút** khoảng 15,87%. Nếu quyết định có ảnh hưởng lớn tới cam kết SLA, phải **đo phân phối thực tế và kiểm tra phần đuôi**, không chỉ dùng tham số giả định hay nhìn trung bình.

Đặc biệt, đơn chưa giao xong không tự có thời gian giao bằng 0 hoặc bị xóa khỏi mẫu. Có thể cần phương pháp thời gian đến sự kiện khi nhiều đơn chưa hoàn tất.

### 13.4. Kiểm định tác động của thay đổi sản phẩm

Nếu giao diện mới có tỷ lệ chuyển đổi cao hơn giao diện cũ, việc biểu diễn mỗi lượt bằng Bernoulli giúp xác định **tử số và mẫu số**. Nhưng để hỏi “giao diện mới **gây** cải thiện không?”, cần thiết kế thử nghiệm ngẫu nhiên hoặc phương pháp so sánh có giả định rõ. Phân phối xác suất đúng **không tự loại nhiễu và thiên lệch phân bổ**.

## 14. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Cách sửa |
|---|---|---|
| Dùng Bernoulli cho số đơn trên một người có thể đặt nhiều đơn | Kết quả không chỉ 0/1 | Định nghĩa biến nhị phân rõ hoặc đổi đơn vị/kiểu mô hình |
| Dùng binomial khi mỗi lượt có p khác nhau rõ | Vi phạm giả định cùng p | Phân tầng hoặc mô hình xác suất theo đặc trưng |
| Gộp nhiều lượt của cùng người như độc lập | Phương sai dự báo bị sai | Xem người dùng là cụm, thiết kế mô hình phù hợp |
| Coi lượt chưa đủ thời gian theo dõi là 0 | Hạ tỷ lệ chuyển đổi giả tạo | Chốt cửa sổ, xử lý chưa trưởng thành |
| Gọi `p_hat=0.15` là xác suất thật đã biết | Bỏ qua bất định từ mẫu | Báo n, khoảng tin cậy và kiểm tra đại diện |
| Dùng Poisson λ=3 cho cả khoảng hai giờ | Đếm sai exposure | Dùng λ=r×t, kiểm tra đơn vị thời gian |
| Chỉ lưu các giờ có yêu cầu, bỏ giờ 0 | Ước lượng λ quá cao | Tạo trục giờ và xác minh giờ không có sự kiện |
| Bỏ qua phương sai cao hơn mean của đếm | Có thể đánh giá thiếu đuôi lớn | Kiểm tra overdispersion, giờ cao điểm và phụ thuộc |
| Coi mọi dữ liệu đếm đều Poisson | Nhiều biến đếm có giới hạn hoặc nhiều cụm | Chọn theo cơ chế tạo sự kiện |
| Dùng Gaussian cho biến số lần đặt thuê và nhận giá trị âm | Gaussian liên tục, không giới hạn | Dùng mô hình đếm hoặc xấp xỉ hợp lệ |
| Chọn Gaussian cho thời gian giao rất lệch phải | Sai xác suất trễ/SLA | Kiểm tra phân phối và đuôi, xét mô hình khác |
| Gọi PDF tại x là xác suất X=x | Sai với biến liên tục | Tính xác suất khoảng bằng CDF |
| Nhầm `sf(5)` với `P(X≥5)` ở biến đếm | `sf(5)=P(X>5)` | Dùng `sf(4)` cho `P(X≥5)` |
| Coi `E[K]=3` nghĩa là chắc chắn có 3 | Kỳ vọng khác giá trị chắc chắn | Tính PMF/CDF để biết xác suất |
| Xấp xỉ Gaussian cho binomial khi np nhỏ | Sai lệch ở đuôi và biên | Dùng binomial chính xác |
| Mô phỏng 100.000 lần rồi nghĩ đã kiểm định mô hình | Mô phỏng chỉ phản ánh giả định đã nhập | Đối soát dữ liệu thực và đánh giá ngoài mẫu |
| Dùng kết quả của 12 giờ để kết luận cả mùa | Mẫu nhỏ, không đại diện khung giờ | Lấy dữ liệu nhiều kỳ, phân tầng và báo bất định |
| Dùng thống kê tương quan để kết luận nguyên nhân | Phân phối không giải quyết gây nhiễu | Thiết kế kiểm định/thử nghiệm phù hợp |

## 15. Bài tập thực hành

### Đề bài

Sử dụng **đúng dữ liệu và giả định trong mục 3**, không cần tải thêm tệp. Phân biệt **tham số mô hình** với **thống kê quan sát**.

1. Xác định loại biến và phân phối ứng viên cho: (a) một lượt có tạo đơn; (b) số lượt tạo đơn trong 20 lượt; (c) số yêu cầu hỗ trợ một giờ; (d) thời gian giao thiết bị.
2. Với Bernoulli(p=0,15), tính `P(Y=0)`, `P(Y=1)`, kỳ vọng và phương sai.
3. Vì sao 20 lượt có 3 chuyển đổi chỉ cho `\widehat{p}=0.15`, không chứng minh `p` thật đúng bằng 0,15?
4. Với `K~Binomial(20,0.15)`, tính kỳ vọng, phương sai và SD; giải thích vì sao kỳ vọng 3 không đảm bảo có đúng 3 lượt.
5. Tính `P(K=3)`, `P(K=0)` và `P(K≥4)`. Trong SciPy, dùng hàm nào cho xác suất cuối?
6. Nếu một người có năm phiên và tất cả phiên đó có xác suất chuyển đổi tương quan, điều kiện nào của mô hình nhị thức bị vi phạm?
7. Với dữ liệu 12 giờ, tính **tổng số yêu cầu**, **trung bình giờ** và **phương sai mẫu**. Tỷ số phân tán xấp xỉ bao nhiêu?
8. Với `N~Poisson(3)`, tính `P(N=0)` và `P(N≥5)`. Vì sao `poisson.sf(5,3)` không trả kết quả của yêu cầu thứ hai?
9. Nếu cường độ là 3 yêu cầu/giờ và cùng cơ chế trong **hai giờ**, tham số Poisson và `P(0 yêu cầu)` là bao nhiêu?
10. Nêu hai lý do mô hình Poisson đồng nhất có thể **không phù hợp** với số yêu cầu hỗ trợ thực tế.
11. Với `T~Normal(40,10²)` phút, tính z-score của 50 phút và `P(T>50)`.
12. Tính `P(30≤T≤50)`. Vì sao `P(T=40)=0` không có nghĩa việc giao đúng 40 phút là “bất khả thi” trong dữ liệu đã làm tròn?
13. Nêu vì sao cần kiểm tra **miền thời gian không âm** và **đuôi phải** trước khi dùng Gaussian cho SLA.
14. Giải thích khi nào Poisson có thể xấp xỉ binomial; tại sao bài này không mặc định xấp xỉ Binomial(20,0.15) bằng Poisson(3)?
15. Nêu ít nhất ba kiểm tra về **sampling/tracking** trước khi công bố tỷ lệ chuyển đổi từ tập 20 lượt.
16. Nếu mục tiêu là dự báo số nhân viên hỗ trợ vào cuối tuần, bạn sẽ yêu cầu thêm dữ liệu gì thay vì dùng duy nhất 12 giờ quan sát?
17. Viết các câu lệnh SciPy tính `binom.sf(3,20,0.15)`, `poisson.sf(4,3)` và `norm.sf(50,loc=40,scale=10)`.
18. Viết một đoạn kết luận ngắn gồm **quan sát**, **mô hình dự kiến**, **giới hạn** và **hành động kiểm chứng**.

### Gợi ý tự đối chiếu

1. (a) Bernoulli, biến 0/1; (b) Binomial, số thành công có trần 20; (c) Poisson như mô hình đếm sự kiện theo giờ; (d) Gaussian như ứng viên cho thời gian liên tục gần đối xứng. Chọn phân phối chỉ là giả định cần kiểm tra.
2. `P(0)=0.85`, `P(1)=0.15`, `E[Y]=0.15`, `Var(Y)=0.15×0.85=0.1275`.
3. Mẫu n=20 có sai số lấy mẫu và có thể thiếu tính đại diện; `p_hat` là **ước lượng**, không phải tham số đã biết.
4. `E[K]=3`, `Var(K)=2.55`, `SD≈1.60` lượt. Số thành công thực tế thay đổi từ 0 tới 20.
5. `P(K=3)≈0.24283`; `P(K=0)≈0.03876`; `P(K≥4)≈0.35227`. Dùng `binom.sf(3,20,0.15)`.
6. **Tính độc lập** giữa các phép thử có thể bị vi phạm; cũng cần kiểm tra p có thực sự chung không.
7. Tổng **36**, mean **3 yêu cầu/giờ**, phương sai mẫu **62/11≈5.64**, tỷ số **(62/11)/3≈1.88**. Đây là dấu hiệu cần kiểm tra, không kết luận chắc chắn mô hình sai.
8. `P(N=0)=e^-3≈0.04979`; `P(N≥5)≈0.18474`. `poisson.sf(5,3)` là `P(N>5)=P(N≥6)`, nên phải dùng `sf(4)`.
9. Tham số hai giờ `λ=6`; `P(0)=e^-6≈0.00248`.
10. Ví dụ: cường độ thay đổi theo giờ/ngày; sự cố tạo cụm yêu cầu; giờ bị mất log; exposure giữa các giờ khác nhau; các yêu cầu từ cùng khách phụ thuộc nhau.
11. `z=(50−40)/10=1`; `P(T>50)≈0.1587=15.87%`.
12. `P(30≤T≤50)≈0.6827`; biến liên tục có xác suất một điểm bằng 0, còn số phút ghi trên hệ thống thường là **khoảng được làm tròn**.
13. Gaussian đặt khối xác suất trên giá trị âm và có thể ước lượng sai đuôi phải khi thời gian giao lệch. Cần xem histogram, phân vị, đuôi và đánh giá dự báo thực tế.
14. Khi n lớn, p rất nhỏ và np≈λ ổn định, Poisson có thể xấp xỉ nhị thức. `n=20, p=0.15` chưa phải bối cảnh hiếm/rất nhiều thử; nhị thức tính được chính xác.
15. Ví dụ: lượt thuộc đúng tổng thể mục tiêu, một người có nhiều phiên hay không, đủ 24 giờ quan sát, tracking mất/lặp, chính sách gán đơn, khung thời gian và kênh, missing theo phân khúc.
16. Cần số yêu cầu nhiều tuần/cuối tuần, giờ cao điểm, số khách/đơn đang hoạt động, sự cố, độ dài xử lý mỗi yêu cầu và dữ liệu tồn đọng để lập mô hình công suất.
17. `binom.sf(3, 20, 0.15)`, `poisson.sf(4, 3)`, `norm.sf(50, loc=40, scale=10)`.
18. Ví dụ: “Mẫu có 3/20 lượt đặt đơn và 36 yêu cầu/12 giờ”; “dùng Bernoulli/binomial cho chuyển đổi, Poisson làm mô hình đếm sơ bộ”; “mẫu nhỏ và yêu cầu theo giờ có phương sai mẫu cao hơn mean”; “mở rộng dữ liệu, kiểm tracking/exposure và đánh giá độ phù hợp trước khi dùng cho KPI hay dự báo”.

## 16. Checklist trước khi dùng phân phối xác suất trong báo cáo

- [ ] Đã nêu **biến ngẫu nhiên**, đơn vị bản ghi và tập giá trị hợp lệ.
- [ ] Đã phân biệt biến **nhị phân**, **số thành công có trần**, **số sự kiện theo exposure** và **đại lượng liên tục**.
- [ ] Với Bernoulli, đã định nghĩa rõ `0`, `1`, **missing/chưa đủ thời gian theo dõi** và `p`.
- [ ] Với binomial, đã xác nhận hoặc ghi rõ giả định về `n`, **độc lập** và **cùng p**.
- [ ] Với Poisson, đã thống nhất **cửa sổ, exposure, λ, độ phủ dữ liệu** và so mean/variance.
- [ ] Với Gaussian, đã xem **độ đối xứng, miền giá trị, giá trị âm, ngoại lệ và đuôi**.
- [ ] Đã ghi **tham số là giả định hay ước lượng từ mẫu**, không đồng nhất `p` với `p_hat`.
- [ ] Có cỡ mẫu, thời kỳ, dữ liệu thiếu, nhóm phân khúc và giới hạn tính đại diện.
- [ ] Đã chọn PMF/PDF/CDF/**SF** phù hợp; kiểm tra đúng dấu `≥` và `>`.
- [ ] Đã biết **kỳ vọng khác giá trị chắc chắn** và xác suất mô hình khác sự thật đã đo.
- [ ] Có đối soát công thức với SciPy và có ví dụ tính tay một vài xác suất.
- [ ] Với dữ liệu theo thời gian, đã xử lý **đến trễ, mất log, trùng sự kiện và khoảng chưa đầy đủ**.
- [ ] Không xấp xỉ Poisson/Gaussian cho phân phối khác khi điều kiện xấp xỉ chưa được xét.
- [ ] Đã kiểm tra phân phối có phù hợp mục tiêu **tính trung bình, dự báo đuôi, SLA hay công suất** hay không.
- [ ] Nếu cần suy luận nhân quả, đã dùng thiết kế thử nghiệm hoặc phương pháp phù hợp, không chỉ tính phân phối.
- [ ] Có khả năng tái lập từ **data contract, mẫu, mã, tham số và phiên bản phân tích**.
- [ ] Đã tách **quan sát**, **giả định**, **độ bất định** và **hành động kiểm chứng** trong kết luận.

**Ghi nhớ:** **Bernoulli** dùng cho **một kết quả 0/1**; **binomial** đếm **số thành công trong n phép thử Bernoulli độc lập có cùng p**; **Poisson** là mô hình cơ sở cho **số sự kiện theo một khoảng/exposure** với tham số cường độ thích hợp; **Gaussian** mô hình hóa **biến liên tục gần đối xứng** bằng trung bình và độ lệch chuẩn. Công thức xác suất chỉ hữu ích khi câu hỏi, đơn vị, dữ liệu, thời gian quan sát và giả định mô hình khớp nhau. Trong phân tích kinh doanh, trách nhiệm quan trọng nhất không phải chọn một đường cong đẹp mà là biết **khi nào có thể tin mô hình, giới hạn nằm ở đâu và cần xác minh điều gì tiếp theo**.
