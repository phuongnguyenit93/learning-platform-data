# One-sample, independent-sample và paired t-test

## Mục tiêu học tập

Trong chương **Kiểm định giả thuyết cơ bản** của module **DATA_ANALYTICS**, câu hỏi kinh doanh thường bắt đầu bằng một so sánh: thời gian xử lý booking có thấp hơn một mốc vận hành không, thời gian trung bình của App có khác Web không, hoặc cùng một nhóm nhân viên có thao tác nhanh hơn sau khi thay đổi quy trình không.

Ba tình huống này đều liên quan đến **trung bình**, nhưng cấu trúc dữ liệu khác nhau nên cần ba kiểu kiểm định:

1. **One-sample t-test:** so sánh **trung bình của một quần thể** với một mốc giả thuyết cố định.
2. **Independent-sample t-test:** so sánh **trung bình của hai nhóm quan sát độc lập**; thường ưu tiên phiên bản **Welch** khi chưa biết phương sai bằng nhau.
3. **Paired t-test:** so sánh **trung bình của chênh lệch trong từng cặp quan sát liên quan** như cùng người trước/sau.

Sau bài học, bạn có thể:

- Viết rõ **quần thể, đơn vị quan sát, biến kết quả, hướng chênh lệch, H0/H1** và mức ý nghĩa \(\alpha\) trước khi chạy code.
- Tính và diễn giải **trung bình, độ lệch chuẩn, sai số chuẩn, thống kê t, bậc tự do, p-value và khoảng tin cậy**.
- Chọn đúng one-sample, Welch independent hoặc paired t-test từ thiết kế thu thập dữ liệu, **không chọn theo p-value mong muốn**.
- Nhận biết giả định **độc lập, hình dạng phân phối, ngoại lệ và cấu trúc cặp**, đồng thời xử lý những trường hợp cần phương pháp khác.
- Thực hành các phép tính bằng **Python/SciPy** và **R** trên dữ liệu tự chứa, sau đó viết khuyến nghị có căn cứ, tách **ý nghĩa thống kê** khỏi **tác động kinh doanh**.

> **Phạm vi:** Tất cả số liệu là **giả lập để học cách phân tích**, không phải dữ liệu của một doanh nghiệp thực. Một t-test cho thấy bằng chứng về một tham số theo mô hình và thiết kế; bản thân nó **không chứng minh quan hệ nhân quả**.

## 1. Chọn đúng kiểm định từ câu hỏi và đơn vị dữ liệu

Trước khi mở Python hoặc R, hãy nhận diện **một dòng dữ liệu đại diện cho gì** và **các dòng có liên quan nhau không**.

| Câu hỏi | Đơn vị quan sát | Cấu trúc dữ liệu | Kiểm định phù hợp để cân nhắc |
| --- | --- | --- | --- |
| Thời gian trung bình của một nhóm tác vụ có khác mốc 11 phút không? | Một tác vụ đủ điều kiện | Một mẫu số đo liên tục | **One-sample t-test** |
| Thời gian trung bình của người dùng App và Web khác nhau không? | Một user_id thuộc đúng một kênh | Hai nhóm người độc lập | **Welch independent-sample t-test** |
| Cùng nhân viên có giảm thời gian sau thay đổi quy trình không? | Một nhân viên với hai lần đo được ghép | Các cặp before/after | **Paired t-test** |
| Tỷ lệ người dùng hoàn tất booking khác 20% không? | Một user_id, kết quả 0/1 | Biến nhị phân | **Kiểm định tỷ lệ**, không mặc định t-test |
| Một người có 10 booking, người khác có 1 booking | Booking lặp trong user_id | Dữ liệu cụm/phụ thuộc | Xem lại **grain**, hoặc dùng phương pháp cho dữ liệu phụ thuộc |
| Cùng người được đo ba lần ở nhiều thời điểm | Một user_id với ba phép đo | Đo lặp trên nhiều mốc | Phương pháp **repeated measures/mixed model** phù hợp, không thay bằng loạt paired t-test không kiểm soát |

Ba t-test trong bài đều tập trung vào **kỳ vọng/trung bình**, không trực tiếp trả lời về **median, P90, tỷ lệ chuyển đổi hoặc phân phối đầy đủ**.

### 1.1. Ba ca giả lập độc lập

Bài sẽ dùng **ba bộ dữ liệu riêng**, với biến kết quả đều là **thời gian hoàn tất một tác vụ**, đơn vị **phút**. Không được cộng các ca độc lập vào cùng một phép kiểm định.

**Ca A — một mẫu so với mốc 11 phút:** 10 tác vụ khác nhau, thời gian lần lượt là:

\[
8,\ 10,\ 9,\ 11,\ 12,\ 9,\ 10,\ 11,\ 10,\ 10.
\]

**Ca B — hai nhóm Web và App độc lập:** mỗi nhóm gồm 8 người dùng khác nhau; mỗi người chỉ có một tác vụ đủ điều kiện.

| Web (phút) | App (phút) |
| ---: | ---: |
| 14 | 12 |
| 16 | 14 |
| 15 | 13 |
| 17 | 15 |
| 13 | 11 |
| 18 | 16 |
| 15 | 12 |
| 16 | 13 |

**Ca C — đo trước/sau theo cùng nhân viên:** 8 nhân viên, mỗi người có một cặp đo.

| user_id | Trước (phút) | Sau (phút) | Trước − Sau (phút) |
| --- | ---: | ---: | ---: |
| U01 | 18 | 16 | 2 |
| U02 | 24 | 23 | 1 |
| U03 | 15 | 13 | 2 |
| U04 | 30 | 28 | 2 |
| U05 | 22 | 20 | 2 |
| U06 | 27 | 25 | 2 |
| U07 | 20 | 20 | 0 |
| U08 | 26 | 24 | 2 |

**Tại sao dùng các ví dụ khác nhau?** Để thấy sự lựa chọn kiểm định nằm ở **thiết kế lấy mẫu và cấu trúc cặp**, không phải ở tên cột là “thời gian” hay số lượng dòng.

## 2. Khung chung của một t-test

### 2.1. H0, H1 và mức ý nghĩa

Một phép kiểm định cần phân biệt:

- **H0 (giả thuyết không):** khẳng định tham số bằng giá trị tham chiếu, chẳng hạn \(\mu=11\) phút hoặc \(\mu_{App}-\mu_{Web}=0\).
- **H1 (giả thuyết đối):** tham số khác, lớn hơn hoặc nhỏ hơn mốc tham chiếu.
- **\(\alpha\):** mức sai lầm loại I đã chọn trước, ví dụ **0,05**, trong những điều kiện giả định phương pháp đúng.
- **Thống kê t:** chênh lệch giữa ước lượng và giá trị theo H0, đo bằng **đơn vị sai số chuẩn**.
- **p-value:** xác suất, **nếu H0 và mô hình đúng**, nhận được thống kê kiểm định **ít nhất cực đoan như đã quan sát** theo định nghĩa phía kiểm định.

Với kiểm định **hai phía**, H1 nói tham số **khác**, không định sẵn dấu. Kiểm định **một phía** chỉ phù hợp khi hướng đã được quyết định theo câu hỏi trước khi xem dữ liệu.

Không giải thích p-value = 0,02 là “xác suất H0 đúng bằng 2%”. Nó không trực tiếp cho xác suất giả thuyết đúng hoặc hiệu quả can thiệp trong tương lai.

### 2.2. Trung bình, SD và SE là những đại lượng khác nhau

Với \(n\) quan sát \(x_1,\ldots,x_n\):

\[
\bar x=\frac{1}{n}\sum_{i=1}^n x_i,
\]

\[
s^2=\frac{\sum_{i=1}^n(x_i-\bar x)^2}{n-1},
\qquad
s=\sqrt{s^2}.
\]

Trong tình huống một mẫu độc lập có phương sai hữu hạn, sai số chuẩn ước lượng trung bình thường được ước tính bằng:

\[
SE(\bar x)=\frac{s}{\sqrt{n}}.
\]

- **SD** mô tả mức phân tán của **từng tác vụ**.
- **SE** mô tả mức bất định của **ước lượng trung bình** trong những lần lấy mẫu phù hợp.
- **SE nhỏ** không bảo đảm mẫu đại diện, dữ liệu chính xác hoặc tác động có ý nghĩa kinh doanh.

### 2.3. Khoảng tin cậy 95% và kiểm định hai phía

Khi một khoảng tin cậy hai phía 95% được tính **nhất quán với cùng một t-test** và điều kiện áp dụng của phương pháp được thỏa, kiểm định hai phía ở mức 5% sẽ bác bỏ H0: tham số = giá trị mốc khi khoảng ấy **không chứa giá trị mốc**.

Điều này giúp báo cáo nhất quán, nhưng **không thể tùy ý lấy khoảng từ phương pháp A rồi ghép với p-value của phương pháp B** và kỳ vọng kết luận luôn tương ứng.

**Cách viết tốt:** nêu **chênh lệch ước lượng, khoảng tin cậy, p-value và giới hạn phương pháp**; không chỉ ghi một nhãn “significant”.

## 3. One-sample t-test: một trung bình so với một mốc

### 3.1. Câu hỏi và giả thuyết

Ở **ca A**, giả sử doanh nghiệp có một **mốc tham chiếu giả lập 11 phút** cho trung bình thời gian xử lý. Nhóm phân tích muốn đánh giá trung bình quần thể có **khác 11 phút** hay không.

Đại lượng đích: \(\mu\) = **trung bình thời gian của các tác vụ đủ điều kiện** trong quần thể quan tâm.

Chọn trước kiểm định hai phía:

\[
H_0:\mu=11\ \text{phút},
\]

\[
H_1:\mu\ne11\ \text{phút}.
\]

Mốc 11 phải được xác định **trước khi xem 10 quan sát**. Nếu mốc được chọn sau khi nhìn dữ liệu để tạo p-value nhỏ, đó là chọn giả thuyết theo kết quả.

### 3.2. Tính tay từng bước

Dữ liệu:

\[
x=(8,10,9,11,12,9,10,11,10,10).
\]

Số tác vụ \(n=10\); tổng thời gian \(100\) phút.

\[
\bar x=\frac{100}{10}=\boxed{10\ \text{phút}}.
\]

Tổng bình phương độ lệch khỏi trung bình:

\[
\sum_{i=1}^{10}(x_i-10)^2
=4+0+1+1+4+1+0+1+0+0
=12.
\]

Phương sai và SD mẫu:

\[
s^2=\frac{12}{9}\approx1{,}3333\ \text{phút}^2,
\]

\[
s\approx1{,}1547\ \text{phút}.
\]

Sai số chuẩn:

\[
SE=\frac{1{,}1547}{\sqrt{10}}
\approx0{,}3651\ \text{phút}.
\]

Thống kê one-sample t:

\[
t=\frac{\bar x-\mu_0}{s/\sqrt n}
=\frac{10-11}{0{,}3651}
\approx\boxed{-2{,}739}.
\]

Bậc tự do:

\[
df=n-1=\boxed{9}.
\]

Theo phân phối t với df=9, **p-value hai phía khoảng 0,023**. Với \(\alpha=0,05\), kết quả có đủ bằng chứng theo mô hình để **bác bỏ H0: \(\mu=11\)**.

### 3.3. Khoảng tin cậy cho trung bình

Khoảng t hai phía 95% là:

\[
\bar x\pm t_{0{,}975;\,n-1}\frac{s}{\sqrt n}.
\]

Với \(t_{0,975;9}\approx2{,}262\):

\[
10\pm2{,}262\times0{,}3651
\approx\boxed{[9{,}17;\ 10{,}83]\text{ phút}}.
\]

Khoảng **không chứa 11 phút**, nhất quán với kiểm định hai phía 5%.

Nếu muốn báo hiệu số so với mốc:

\[
\bar x-11=-1{,}00\ \text{phút},
\]

\[
CI_{\mu-11}\approx[-1{,}83;\,-0{,}17]\text{ phút}.
\]

**Diễn giải đúng:** trong 10 tác vụ giả lập, thời gian trung bình là 10 phút, thấp hơn mốc 11 phút **1 phút**. Nếu các giả định one-sample t-test hợp lý, dữ liệu ủng hộ trung bình quần thể khác mốc 11 phút ở mức kiểm định hai phía 5%.

**Không nên nói:** “95% tác vụ hoàn thành trong 9,17–10,83 phút”. Đây là **CI cho trung bình**, không phải **khoảng dự đoán của từng tác vụ** hay một percentile SLA. Nếu mục tiêu là 95% tác vụ dưới 11 phút, phải định nghĩa và ước lượng **tỷ lệ/phân vị**, không dùng t-test của mean.

### 3.4. Code Python độc lập

~~~python
import numpy as np
from scipy import stats

minutes = np.array(
    [8, 10, 9, 11, 12, 9, 10, 11, 10, 10],
    dtype=float
)
mu0 = 11.0

n = minutes.size
mean = minutes.mean()
sd = minutes.std(ddof=1)
se = sd / np.sqrt(n)

# Kiểm định hai phía H0: mu = 11.
result = stats.ttest_1samp(
    minutes, popmean=mu0, alternative="two-sided"
)

q = stats.t.ppf(0.975, df=n-1)
ci = (mean - q*se, mean + q*se)

print(f"n={n}, mean={mean:.3f}, SD={sd:.3f}, SE={se:.3f}")
print(f"t={result.statistic:.3f}, df={n-1}")
print(f"p-value hai phía={result.pvalue:.4f}")
print(f"CI 95% cho mean: [{ci[0]:.3f}; {ci[1]:.3f}] phút")
print(f"Chênh lệch mean - mu0 = {mean-mu0:.3f} phút")

assert n == 10
assert np.isclose(mean, 10)
assert np.isclose(sd**2, 12/9)
assert ci[1] < mu0
~~~

Trong SciPy, **alternative="two-sided"** làm rõ hướng kiểm định; nó không tự chứng minh giả định độc lập hoặc phân phối phù hợp.

### 3.5. Nếu giả thuyết được đặt trước là “nhanh hơn”

Một câu hỏi kinh doanh khác là:

\[
H_0:\mu\ge11,\qquad H_1:\mu<11.
\]

Đây là kiểm định **một phía**. Trong mô hình t chuẩn, thống kê biên được đánh giá ở \(\mu=11\), với đuôi trái của phân phối t.

~~~python
from scipy import stats

one_sided = stats.ttest_1samp(
    minutes, popmean=11,
    alternative="less"
)

print(one_sided.pvalue)
~~~

**Chỉ dùng kiểm định một phía nếu hướng \(\mu<11\) đã có căn cứ và được khóa trước khi xem kết quả.** Không được chạy hai phía, thấy mean thấp rồi đổi sang một phía để p-value nhỏ hơn. Cũng không suy từ p-value một phía rằng mọi rủi ro về thời gian tăng đã được kiểm tra.

## 4. Independent-sample t-test: hai nhóm quan sát độc lập

### 4.1. Khi nào hai nhóm được coi là độc lập?

Ở **ca B**, có 8 người dùng Web và **8 người dùng App khác hẳn nhau**, mỗi người xuất hiện đúng một lần, không ghép theo ID. Thời gian tác vụ là biến liên tục tính bằng phút.

Định nghĩa:

\[
\mu_A=E[T\mid channel=App],
\qquad
\mu_W=E[T\mid channel=Web].
\]

Chọn dấu chênh lệch cố định:

\[
\Delta=\mu_A-\mu_W.
\]

Vì **thời gian càng thấp càng nhanh**, \(\Delta<0\) mô tả App có thời gian trung bình thấp hơn Web.

Giả thuyết hai phía:

\[
H_0:\Delta=0,
\qquad
H_1:\Delta\ne0.
\]

Việc hai tập có cùng 8 dòng **không có nghĩa các dòng ở cùng vị trí là một cặp**. Không có cấu trúc paired trừ khi thiết kế và ID cho phép ghép các quan sát liên quan.

### 4.2. Tính trung bình và phương sai từng nhóm

Web:

\[
W=(14,16,15,17,13,18,15,16).
\]

App:

\[
A=(12,14,13,15,11,16,12,13).
\]

Bảng mô tả:

| Chỉ số | App | Web |
| --- | ---: | ---: |
| n | **8** | **8** |
| Tổng phút | **106** | **124** |
| Mean | **13,25** | **15,50** |
| Phương sai mẫu \(s^2\) | **2,7857** | **2,5714** |
| SD mẫu | **≈1,669** | **≈1,604** |

Ước lượng chênh lệch:

\[
\widehat\Delta=\bar A-\bar W
=13{,}25-15{,}50
=\boxed{-2{,}25\ \text{phút}}.
\]

Dấu âm nhất quán với định nghĩa **App − Web**, tức App nhanh hơn trong mẫu.

### 4.3. Vì sao thường dùng Welch thay vì pooled t-test?

Kiểm định **Student pooled t-test** cổ điển sử dụng **một ước lượng phương sai chung** và giả định hai quần thể có phương sai bằng nhau.

**Welch t-test** không cần giả định hai phương sai quần thể bằng nhau. Nó thường là lựa chọn khởi đầu an toàn cho **hai nhóm độc lập**, nhất là khi cỡ mẫu hoặc phương sai khác nhau.

Sai số chuẩn Welch:

\[
SE_{\Delta}
=\sqrt{\frac{s_A^2}{n_A}+\frac{s_W^2}{n_W}}.
\]

Thay dữ liệu:

\[
SE_\Delta
=\sqrt{\frac{2{,}7857}{8}+\frac{2{,}5714}{8}}
\approx\boxed{0{,}8183\ \text{phút}}.
\]

Thống kê:

\[
t=\frac{\widehat\Delta}{SE_\Delta}
=\frac{-2{,}25}{0{,}8183}
\approx\boxed{-2{,}750}.
\]

Bậc tự do Welch–Satterthwaite:

\[
\nu=
\frac{
\left(s_A^2/n_A+s_W^2/n_W\right)^2
}{
\frac{(s_A^2/n_A)^2}{n_A-1}
+
\frac{(s_W^2/n_W)^2}{n_W-1}
}.
\]

Ở bộ số liệu này, \(\nu\approx13{,}98\), **không cần làm tròn thành 14** khi phần mềm tính p-value. p-value hai phía xấp xỉ **0,016**.

Khoảng tin cậy hai phía 95% của hiệu hai trung bình:

\[
\widehat\Delta
\pm t_{0{,}975;\nu}SE_{\Delta}
\approx\boxed{[-4{,}01;\,-0{,}49]\ \text{phút}}.
\]

Khoảng không chứa 0; dưới giả định phù hợp, phép kiểm định cho bằng chứng khác biệt trung bình App/Web trong quần thể tương ứng.

### 4.4. Code Python độc lập với equal_var=False

~~~python
import numpy as np
from scipy import stats

web = np.array(
    [14, 16, 15, 17, 13, 18, 15, 16],
    dtype=float
)
app = np.array(
    [12, 14, 13, 15, 11, 16, 12, 13],
    dtype=float
)

n_a, n_w = len(app), len(web)
mean_diff = app.mean() - web.mean()  # App - Web

# Welch t-test hai phía: không giả định phương sai bằng nhau.
test = stats.ttest_ind(
    app, web, equal_var=False, alternative="two-sided"
)

v_a = app.var(ddof=1) / n_a
v_w = web.var(ddof=1) / n_w

se = np.sqrt(v_a + v_w)

df_welch = (v_a + v_w)**2 / (
    v_a**2 / (n_a - 1) +
    v_w**2 / (n_w - 1)
)

critical = stats.t.ppf(0.975, df=df_welch)
ci = (
    mean_diff - critical*se,
    mean_diff + critical*se
)

print(f"Mean App: {app.mean():.2f} phút")
print(f"Mean Web: {web.mean():.2f} phút")
print(f"App - Web: {mean_diff:.2f} phút")
print(f"Welch t={test.statistic:.3f}, df≈{df_welch:.2f}")
print(f"p-value={test.pvalue:.4f}")
print(f"CI 95% cho App-Web: [{ci[0]:.2f}; {ci[1]:.2f}]")

assert n_a == n_w == 8
assert np.isclose(mean_diff, -2.25)
assert ci[1] < 0
~~~

### 4.5. Những điều không được kết luận

Dù chênh lệch có ý nghĩa thống kê trong **ví dụ giả lập**, không được tuyên bố:

- **“App gây ra giảm thời gian 2,25 phút”** nếu kênh do người dùng tự chọn.
- **“Mọi người trên App nhanh hơn mọi người trên Web”**: đây là **trung bình**, không phải từng cá nhân.
- **“Cần chuyển ngân sách sang App”** chỉ từ thời gian thao tác, khi chưa biết chuyển đổi, chi phí, giá trị booking và guardrail.

Nếu App có nhiều người dùng quen thuộc hơn, loại sản phẩm khác hoặc mức kết nối mạng khác, chênh lệch có thể bị **nhiễu**. Một phép kiểm định trả lời về **khác biệt quan sát theo thiết kế**, không giải quyết hết vấn đề nhân quả.

## 5. Paired t-test: cùng một đối tượng, so trung bình hiệu trong cặp

### 5.1. Một cặp là gì?

Ở **ca C**, mỗi nhân viên U01–U08 thực hiện một tác vụ đủ điều kiện **trước** và **sau** thay đổi quy trình. Hai phép đo trong cùng user_id liên quan nhau, vì người có tốc độ cơ bản nhanh hoặc chậm thường giữ phần nào đặc điểm đó ở cả hai lần.

Đại lượng đích được xác định trên **hiệu trong từng cặp**:

\[
D_i=T_{before,i}-T_{after,i}.
\]

Chọn dấu **trước − sau**, nên:

- \(D_i>0\): thời gian giảm, tương ứng nhanh hơn sau thay đổi.
- \(D_i=0\): thời gian không đổi.
- \(D_i<0\): thời gian tăng.

Chỉ khi ghép đúng **cùng đối tượng**, dãy \(D_i\) mới có ý nghĩa.

Giả thuyết:

\[
H_0:\mu_D=0,
\qquad
H_1:\mu_D\ne0.
\]

**Paired t-test chính là one-sample t-test trên dãy hiệu \(D_i\) so với 0.** Nó không phải phép kiểm định riêng lẻ trung bình before và trung bình after như hai nhóm độc lập.

### 5.2. Tính tay với tám cặp

Dãy hiệu từ bảng ca C:

\[
D=(2,1,2,2,2,2,0,2).
\]

Số cặp \(n=8\), tổng hiệu bằng 13 phút:

\[
\bar D=\frac{13}{8}
=\boxed{1{,}625\ \text{phút}}.
\]

Tổng bình phương hiệu là 25:

\[
\sum D_i^2=25.
\]

Phương sai mẫu:

\[
s_D^2
=\frac{\sum D_i^2-n\bar D^2}{n-1}
=\frac{25-8(1{,}625)^2}{7}
\approx\boxed{0{,}5536\ \text{phút}^2}.
\]

Do đó:

\[
s_D\approx0{,}7440\ \text{phút},
\quad
SE_D=\frac{0{,}7440}{\sqrt8}
\approx0{,}2631\ \text{phút}.
\]

Thống kê t:

\[
t=\frac{\bar D-0}{SE_D}
=\frac{1{,}625}{0{,}2631}
\approx\boxed{6{,}177}.
\]

Bậc tự do:

\[
df=n-1=7.
\]

p-value hai phía khoảng **0,0005**. Khoảng t hai phía 95% của **trung bình mức giảm thời gian**:

\[
1{,}625\pm t_{0{,}975;7}\times0{,}2631.
\]

Với \(t_{0,975;7}\approx2{,}365\):

\[
CI_{\mu_D}
\approx\boxed{[1{,}00;\,2{,}25]\ \text{phút}}.
\]

**Diễn giải đúng:** 8 cặp giả lập có trung bình trước − sau = 1,625 phút, với khoảng t giả định cho trung bình hiệu xấp xỉ 1,00–2,25 phút. Theo giả định phép kiểm định, có bằng chứng trung bình hiệu khác 0.

**Không kết luận:** quy trình mới chắc chắn gây ra toàn bộ mức giảm. Nếu tất cả nhân viên được đo **sau khi đã luyện tập**, có thể có **hiệu ứng học hỏi, xu hướng thời gian hoặc thay đổi loại tác vụ**. Paired t-test tận dụng cặp nhưng không tự thay thế một nhóm đối chứng hoặc thiết kế ngẫu nhiên.

### 5.3. Ghép theo ID, không theo vị trí dòng

Một lỗi dữ liệu thực tế là có bảng before và bảng after được sắp theo **thứ tự khác nhau**. Việc lấy dòng thứ nhất bảng before trừ dòng thứ nhất bảng after có thể ghép **hai người khác nhau** mà code vẫn chạy.

Code Python dưới đây chủ động **đảo thứ tự dữ liệu after**, sau đó ghép bằng **user_id** để bảo vệ cặp:

~~~python
import numpy as np
import pandas as pd
from scipy import stats

ids = [f"U{i:02d}" for i in range(1, 9)]

before = pd.DataFrame({
    "user_id": ids,
    "before_min": [18, 24, 15, 30, 22, 27, 20, 26],
})

after = pd.DataFrame({
    "user_id": ids,
    "after_min": [16, 23, 13, 28, 20, 25, 20, 24],
})

# Cố ý đảo thứ tự bảng after để kiểm tra logic ghép.
after = after.iloc[::-1].reset_index(drop=True)

assert before["user_id"].is_unique
assert after["user_id"].is_unique

pairs = before.merge(
    after,
    on="user_id",
    how="inner",
    validate="one_to_one",
)

assert len(pairs) == len(before) == len(after) == 8

pairs["diff_min"] = (
    pairs["before_min"] - pairs["after_min"]
)

# Paired t-test và one-sample t-test trên hiệu là tương đương.
paired = stats.ttest_rel(
    pairs["before_min"],
    pairs["after_min"],
    alternative="two-sided",
)

on_differences = stats.ttest_1samp(
    pairs["diff_min"], popmean=0
)

d = pairs["diff_min"].to_numpy(dtype=float)
n = len(d)
mean_diff = d.mean()
se_diff = d.std(ddof=1) / np.sqrt(n)
q = stats.t.ppf(0.975, df=n-1)
ci = (mean_diff-q*se_diff, mean_diff+q*se_diff)

print(pairs[["user_id", "diff_min"]])
print(f"Trước - Sau: {mean_diff:.3f} phút")
print(f"Paired t={paired.statistic:.3f}, p={paired.pvalue:.5f}")
print(f"CI 95%: [{ci[0]:.3f}; {ci[1]:.3f}] phút")

assert np.isclose(mean_diff, 1.625)
assert np.isclose(paired.statistic, on_differences.statistic)
assert np.isclose(paired.pvalue, on_differences.pvalue)
assert ci[0] > 0
~~~

Khi ghép, cần kiểm tra:

1. **user_id trước và sau có duy nhất không?**
2. **Có ID chỉ xuất hiện ở một bên không?** Nếu có, số cặp hoàn chỉnh giảm; phải báo tình trạng thiếu.
3. **Cùng loại tác vụ và đơn vị đo chưa?**
4. **Thứ tự before/after có bị đảo không?**
5. **Từng cặp có được xác định trước bằng thiết kế**, không ghép theo người có thời gian gần nhau để làm hiệu nhỏ?

Nếu người không có phép đo after là người thao tác chậm nhất, phân tích chỉ các **cặp đủ dữ liệu** có thể bị **thiên lệch do thiếu không ngẫu nhiên**. Paired t-test không tự khắc phục được vấn đề này.

### 5.4. Tại sao ghép cặp có thể tăng độ chính xác?

Giả sử một số người luôn thao tác chậm hơn người khác. Với cùng một người, phần chậm/nhanh nền tảng ấy có thể xuất hiện ở cả hai lần đo và **triệt tiêu phần nào trong hiệu**:

\[
D_i=T_{before,i}-T_{after,i}.
\]

Phương sai hiệu:

\[
\operatorname{Var}(D)
=\operatorname{Var}(T_{before})
+\operatorname{Var}(T_{after})
-2\operatorname{Cov}(T_{before},T_{after}).
\]

Khi hai phép đo tương quan dương mạnh, phương sai của \(D\) có thể nhỏ hơn mức tính bằng cách coi before và after là độc lập.

Nhưng **ghép cặp không luôn làm SE nhỏ hơn**: nếu hiệp phương sai âm hoặc các hiệu rất biến động, lợi ích không chắc chắn. Và nếu các cặp chia sẻ cùng một đội/cửa hàng, các hiệu **giữa cặp** vẫn có thể phụ thuộc.

## 6. Bảng đối chiếu ba t-test

| Tiêu chí | One-sample | Independent-sample (Welch) | Paired |
| --- | --- | --- | --- |
| Estimand | \(\mu-\mu_0\) | \(\mu_A-\mu_W\) | \(E[T_{before}-T_{after}]\) |
| Dữ liệu | Một mẫu định lượng | Hai nhóm độc lập | Các cặp có liên hệ theo ID |
| H0 | \(\mu=\mu_0\) | \(\mu_A-\mu_W=0\) | \(E[D]=0\) |
| Thống kê | \((\bar x-\mu_0)/(s/\sqrt n)\) | \((\bar x_A-\bar x_W)/\sqrt{s_A^2/n_A+s_W^2/n_W}\) | \(\bar D/(s_D/\sqrt{n_{pair}})\) |
| Bậc tự do | n−1 | Welch–Satterthwaite, có thể không nguyên | \(n_{pair}-1\) |
| Giả định hình dạng quan trọng khi n nhỏ | Phân phối biến gốc gần Normal | Phân phối trong từng nhóm đủ phù hợp | Phân phối **hiệu trong cặp** đủ gần Normal |
| Độc lập giữa đơn vị | Các quan sát độc lập | Giữa người và giữa nhóm độc lập | Các cặp độc lập **với nhau**, trong cặp được phép phụ thuộc |
| Python | **stats.ttest_1samp** | **stats.ttest_ind(equal_var=False)** | **stats.ttest_rel** |
| R | **t.test(x, mu=...)** | **t.test(x, y, var.equal=FALSE)** | **t.test(before, after, paired=TRUE)** |

**Lưu ý thuật ngữ:** “independent-sample t-test” có thể chỉ cả phiên bản **pooled Student** và **Welch**. Trong bài, khi không có lý do chuyên môn để giả định phương sai bằng nhau, ta dùng **Welch** và ghi rõ lựa chọn.

## 7. Kiểm tra giả định trước khi diễn giải p-value

### 7.1. Độc lập là vấn đề thiết kế, không chỉ là hình dạng biểu đồ

Các ví dụ vi phạm độc lập:

- Một người tạo nhiều booking, nhưng mỗi booking được dùng như một người khác.
- Một cửa hàng có nhiều nhân viên cùng chịu ảnh hưởng của lịch làm việc.
- Dữ liệu theo phút liên tiếp có **tự tương quan** theo thời gian.
- Hai nhóm App/Web chứa trùng user_id.
- Nhân viên trong ca paired cùng thuộc một đội với các biến động chung.

T-test thông thường không sửa được các vi phạm đó chỉ bằng cách tăng n. Có thể cần **đổi đơn vị phân tích**, **cluster-robust SE**, mô hình phân cấp, mô hình thời gian hoặc thiết kế lấy mẫu khác.

### 7.2. Điều kiện Normal áp dụng cho biến nào?

- **One-sample:** khi n nhỏ, cần kiểm tra hình dạng **biến số đo** trong quần thể được lấy mẫu.
- **Independent-sample:** xem hình dạng **số đo trong từng nhóm**, không chỉ hình dạng của tất cả dòng gộp.
- **Paired:** kiểm tra hình dạng của **dãy hiệu \(D\)**, không yêu cầu riêng mỗi cột before và after phải Normal nếu hiệu đáp ứng điều kiện t.

Các t-test của mean có thể **khá vững** trước lệch chuẩn vừa phải khi cỡ mẫu phù hợp, nhưng n=8 hoặc n=10 rất nhỏ; một giá trị cực đoan có thể làm thay đổi mean, SD, SE và p-value đáng kể.

### 7.3. Biểu đồ và kiểm tra bổ sung

Với dữ liệu giả lập trong ca A, có thể xem:

~~~python
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats

minutes = np.array(
    [8, 10, 9, 11, 12, 9, 10, 11, 10, 10],
    dtype=float
)

fig, axes = plt.subplots(1, 2, figsize=(10, 4))

axes[0].hist(minutes, bins=np.arange(7.5, 13, 1))
axes[0].set(
    title="Phân phối thời gian tác vụ",
    xlabel="Phút",
    ylabel="Số tác vụ"
)

stats.probplot(minutes, dist="norm", plot=axes[1])
axes[1].set_title("Q-Q plot tham khảo")

plt.tight_layout()
plt.show()
~~~

- **Histogram** cho thấy hình dạng và các giá trị lặp.
- **Q-Q plot** giúp nhìn mức lệch khỏi hình dạng Normal, nhưng với mẫu ít điểm khó kết luận chắc chắn.
- **Shapiro–Wilk** hoặc kiểm định chuẩn tính có thể hữu ích, nhưng **p-value không nhỏ của kiểm định chuẩn tính không chứng minh dữ liệu Normal** (đặc biệt khi n nhỏ).
- **Levene/Brown–Forsythe** kiểm tra phương sai có thể là thông tin mô tả, nhưng không nên dùng việc “không bác bỏ phương sai bằng nhau” làm điều kiện bắt buộc để chuyển từ Welch sang pooled t.

### 7.4. Ngoại lệ: kiểm tra trước khi xóa

Nếu một tác vụ mất 120 phút thay vì 12, có thể do:

- Lỗi ghi thời gian hoặc sai đơn vị.
- Một tác vụ thật sự khó hơn.
- Tắc nghẽn hệ thống, thiết bị hoặc nguồn lực.
- Mẫu được chọn sai tiêu chuẩn.

**Không tự loại dữ liệu chỉ vì kết quả kiểm định trở nên “không có ý nghĩa”.** Ghi rõ quy tắc làm sạch được xác lập trước, kiểm tra dữ liệu nguồn và có thể báo **phân tích độ nhạy** có/không có giá trị bất thường, kèm giải thích.

### 7.5. Khi n nhỏ hoặc phân phối lệch mạnh

Nếu dữ liệu không hỗ trợ giả định t-test của mean, cân nhắc:

- **Lấy thêm mẫu** theo một kế hoạch đã định và kiểm soát chất lượng.
- **Phép kiểm định hoán vị/permutation** theo đúng cơ chế hoán đổi và thiết kế. Nó không tự khắc phục chọn mẫu lệch hoặc phụ thuộc.
- **Bootstrap theo đơn vị phù hợp** để khảo sát phân phối ước lượng hoặc CI; n cực nhỏ, dữ liệu cụm và phần đuôi rất nặng cần đặc biệt thận trọng.
- **Phương pháp robust** hoặc biến đổi biến kết quả với estimand được nêu rõ.
- **Kiểm định khác cho mục tiêu khác**, chẳng hạn Wilcoxon signed-rank hoặc Mann–Whitney U, nhưng không được gọi chúng tự động là kiểm định **hiệu số trung bình** tương đương t-test.

Đặc biệt, **Mann–Whitney U** thường liên quan đến thứ hạng/phân phối hai nhóm; chỉ trong những điều kiện bổ sung mới diễn giải phù hợp như chênh lệch vị trí hoặc median. **Wilcoxon signed-rank** áp dụng cho hiệu ghép cặp và có những giả định riêng, chẳng hạn tính đối xứng cho một số diễn giải về vị trí.

**Thay đổi phép kiểm định sau khi xem dữ liệu** cần được ghi rõ là điều chỉnh phân tích hoặc phân tích nhạy cảm, không trình bày như thể kế hoạch đã được chốt từ đầu.

## 8. P-value, khoảng tin cậy và ngưỡng kinh doanh

### 8.1. “Có ý nghĩa thống kê” không đồng nghĩa “đáng triển khai”

Ở ca B, hiệu trung bình App − Web là **−2,25 phút**, CI khoảng **[−4,01; −0,49] phút**. Vì không chứa 0, một kiểm định hai phía theo mô hình đưa ra bằng chứng về **khác biệt trung bình**.

Nhưng giả sử nghiệp vụ yêu cầu phải giảm **ít nhất 2 phút** mới đáng chi phí triển khai. Khoảng **cho phép mức giảm chỉ 0,49 phút**, nhỏ hơn ngưỡng 2 phút. Vì vậy **chưa thể nói toàn bộ khoảng tương thích đều đạt mức lợi ích tối thiểu**.

Ở ca C, CI của giảm thời gian trung bình khoảng **[1,00; 2,25] phút**. Nếu mức giảm kinh doanh quan tâm là **2 phút**, khoảng vẫn chứa các mức giảm dưới 2. Kết luận “t-test có ý nghĩa” không đủ để bảo đảm ngưỡng 2 phút.

### 8.2. Không bác bỏ H0 không chứng minh hai nhóm giống nhau

Nếu p > 0,05:

- Có thể hiệu thực sự nhỏ.
- Có thể cỡ mẫu quá ít hoặc SD quá lớn.
- Có thể vi phạm thiết kế làm kết quả khó diễn giải.

Không dùng câu **“không có hiệu ứng”** nếu chỉ biết chưa đủ bằng chứng để bác bỏ H0. Muốn chứng minh hiệu nằm trong một vùng đủ nhỏ về thực tiễn, cần một **thiết kế kiểm định tương đương hoặc không thua kém** với biên đã định trước.

### 8.3. Đừng quên kích thước hiệu ứng

Ngoài chênh lệch tính bằng **phút**, có thể báo kích thước hiệu ứng chuẩn hóa để hỗ trợ so sánh giữa những phép đo cùng ý nghĩa.

Với one-sample:

\[
d=\frac{\bar x-\mu_0}{s}.
\]

Với paired, một phiên bản thường gọi là **\(d_z\)**:

\[
d_z=\frac{\bar D}{s_D}.
\]

Với hai nhóm độc lập, các chuẩn hóa như **Cohen's d** hoặc **Hedges' g** dùng một độ lệch chuẩn tham chiếu thích hợp và cần mô tả cách tính. Đừng dùng một chỉ số d không giải thích rồi quy đổi tùy ý thành **số phút giảm**.

**Ưu tiên báo hiệu ứng theo đơn vị nghiệp vụ (phút, VND, điểm phần trăm) và CI**; kích thước hiệu ứng chuẩn hóa chỉ là thông tin bổ sung.

### 8.4. Kiểm định nhiều lần làm tăng xác suất phát hiện ngẫu nhiên

Nếu thử 20 giả thuyết độc lập đều có H0 đúng với \(\alpha=0,05\), xác suất có ít nhất một kết quả được gọi là “significant” chỉ do dao động ngẫu nhiên là:

\[
1-(1-0{,}05)^{20}\approx64{,}2\%.
\]

Đây là minh họa dưới **giả định các phép thử độc lập và H0 đều đúng**, không phải con số cố định cho mọi dashboard. Khi thử nhiều kênh, chỉ số và phân khúc, hãy chốt một outcome chính và xem xét **điều chỉnh multiple testing** hoặc xác nhận bằng mẫu độc lập.

## 9. Thực hành R: ba kiểu t-test trên các bộ số liệu độc lập

Các khối code R dùng **base R**, tự chứa và có thể chạy riêng. R sử dụng **t.test()** với đối số khác nhau theo thiết kế.

### 9.1. One-sample t-test trong R

~~~r
minutes <- c(8, 10, 9, 11, 12, 9, 10, 11, 10, 10)

one <- t.test(
  minutes,
  mu = 11,
  alternative = "two.sided",
  conf.level = 0.95
)

print(one$estimate)
print(one$statistic)
print(one$parameter)
print(one$p.value)
print(one$conf.int)

stopifnot(
  length(minutes) == 10,
  isTRUE(all.equal(mean(minutes), 10)),
  one$conf.int[2] < 11
)
~~~

R dùng **sd()** với mẫu số n−1; trong NumPy phải dùng **ddof=1** nếu muốn đối chiếu chính xác.

### 9.2. Hai nhóm độc lập: Welch là mặc định của t.test()

~~~r
web <- c(14, 16, 15, 17, 13, 18, 15, 16)
app <- c(12, 14, 13, 15, 11, 16, 12, 13)

welch <- t.test(
  app,
  web,
  alternative = "two.sided",
  var.equal = FALSE,
  conf.level = 0.95
)

print(welch$estimate)
print(welch$statistic)
print(welch$parameter)
print(welch$p.value)
print(welch$conf.int)

cat("App - Web:", mean(app) - mean(web), "phút\n")

stopifnot(
  isTRUE(all.equal(mean(app) - mean(web), -2.25)),
  welch$conf.int[2] < 0
)
~~~

**R t.test(x, y)** với hai vector độc lập dùng Welch khi **var.equal = FALSE**, là giá trị mặc định. Python **SciPy stats.ttest_ind** cần chỉ định rõ **equal_var=False** để tránh phụ thuộc phiên bản hoặc mặc định thư viện.

### 9.3. Paired t-test ghép đúng theo user_id

~~~r
before <- data.frame(
  user_id = sprintf("U%02d", 1:8),
  before_min = c(18, 24, 15, 30, 22, 27, 20, 26)
)

after <- data.frame(
  user_id = sprintf("U%02d", 1:8),
  after_min = c(16, 23, 13, 28, 20, 25, 20, 24)
)

# Đảo dòng để chứng minh không ghép theo vị trí tình cờ.
after <- after[8:1, , drop = FALSE]

stopifnot(
  anyDuplicated(before$user_id) == 0,
  anyDuplicated(after$user_id) == 0
)

pairs <- merge(
  before, after,
  by = "user_id",
  all = FALSE,
  sort = FALSE
)

stopifnot(nrow(pairs) == 8)

diff <- pairs$before_min - pairs$after_min

paired <- t.test(
  pairs$before_min,
  pairs$after_min,
  paired = TRUE,
  alternative = "two.sided"
)

one_on_diff <- t.test(diff, mu = 0)

print(paired$statistic)
print(paired$p.value)
print(paired$conf.int)

stopifnot(
  isTRUE(all.equal(mean(diff), 1.625)),
  isTRUE(all.equal(unname(paired$statistic),
                   unname(one_on_diff$statistic)))
)
~~~

Nếu thiếu một bản ghi before/after, không ghép ngẫu nhiên với user khác cho đủ n. Phải thống kê **số cặp đủ điều kiện**, kiểm tra nguyên nhân thiếu và quyết định phương pháp theo kế hoạch phân tích.

## 10. Một pipeline Python đọc dữ liệu thực cần kiểm tra gì?

Trong thực tế, dữ liệu có thể được lấy từ **bảng SQL, CSV, Excel hoặc event logs**. Người phân tích không chỉ nhận một mảng sạch như ví dụ.

Giả sử dữ liệu thời gian của một nhóm có các cột:

- **user_id:** định danh, lưu dạng chuỗi, giữ số 0 đầu nếu có.
- **channel:** tên kênh tại thời điểm quy định.
- **duration_min:** thời gian tính bằng phút, là số hữu hạn trong phạm vi hợp lý.
- **is_eligible:** có thuộc phạm vi nghiên cứu không.
- **event_time:** thời điểm theo múi giờ đã chốt.

Một bước tiền xử lý cần kiểm tra:

~~~python
import pandas as pd
import numpy as np

# DataFrame minh họa, không phải truy vấn dữ liệu sản xuất.
raw = pd.DataFrame({
    "user_id": ["0001", "0002", "0003", "0004"],
    "channel": ["Web", "App", "Web", "App"],
    "duration_min": [14.0, 12.0, None, 15.0],
    "is_eligible": [True, True, True, False],
})

eligible = raw.loc[raw["is_eligible"]].copy()

print("Số người đủ điều kiện:", len(eligible))
print("Số thời gian thiếu:", eligible["duration_min"].isna().sum())

# Minh họa việc chốt tập hợp lệ cho biến kết quả;
# không được coi missing là thời gian 0 phút.
valid = eligible.loc[
    eligible["duration_min"].notna()
].copy()

valid["duration_min"] = pd.to_numeric(
    valid["duration_min"], errors="raise"
)

assert np.isfinite(valid["duration_min"]).all()
assert (valid["duration_min"] >= 0).all()

print("Số quan sát phân tích:", len(valid))
~~~

Ở ví dụ này, có **3 người đủ điều kiện**, nhưng chỉ **2 người có duration_min**. Nếu giá trị thiếu liên quan đến tác vụ rất lâu hoặc bị lỗi, việc chỉ lấy 2 người còn lại có thể tạo **selection bias**.

**Đừng chạy t-test chỉ vì đã dropna thành công.** Với 2 dòng còn lại thuộc hai nhóm khác nhau, không đủ thông tin để ước lượng SD trong từng nhóm cho một Welch t-test thông thường. Phải báo **thiếu dữ liệu và cỡ mẫu không đủ**, không cố tạo p-value.

Với phân tích đã xác nhận, nên ghi rõ:

1. **Số user_id ban đầu, số loại do bộ lọc, số có missing và số còn lại theo nhóm.**
2. **Có trùng user_id trong cùng đơn vị phân tích không?**
3. **Có nhóm chỉ có một quan sát hoặc SD bằng 0 không?**
4. **Các phép đo có đúng đơn vị phút hay có lẫn giây?**
5. **Một user có thể ở cả App/Web trong cửa sổ không?**
6. **Trường hợp paired có đủ cả before lẫn after, giữ đúng ID và thời gian không?**
7. **Có chọn kết quả, hướng kiểm định hay mốc dựa trên chính dữ liệu đang test không?**

Nếu không đáp ứng điều kiện, trả về trạng thái **chưa thể kiểm định hợp lệ** thay vì suy diễn số liệu.

## 11. Quy trình quyết định từ câu hỏi đến kết luận

Một quy trình áp dụng cho DATA_ANALYTICS có thể theo các bước:

~~~mermaid
flowchart TD
  A["Chốt câu hỏi, quần thể và biến số đo"] --> B{"Dữ liệu một nhóm hay hai nhóm?"}
  B -->|Một nhóm so với mốc| C["One-sample t-test"]
  B -->|Hai nhóm| D{"Có ghép đúng đối tượng?"}
  D -->|Có| E["Paired t-test trên hiệu trong cặp"]
  D -->|Không| F["Welch independent-sample t-test"]
  C --> G["Kiểm tra độc lập, phân phối và ngoại lệ"]
  E --> G
  F --> G
  G --> H["Chốt H0, H1, alpha, hướng và ngưỡng thực tiễn"]
  H --> I["Tính ước lượng, SE, df, t, p, CI"]
  I --> J["Diễn giải giới hạn và khuyến nghị"]
~~~

**Trình tự thực tế:** H0/H1, hướng kiểm định và ngưỡng thực tiễn cần được xác định **trước khi mở dữ liệu kết quả**. Sơ đồ trên dùng để chọn cấu trúc t-test, không có nghĩa có thể xem phân phối hoặc p-value rồi mới khóa kế hoạch.

### Checklist ngắn

| Mục kiểm tra | Điều cần xác minh |
| --- | --- |
| **Mục tiêu** | Mean một nhóm, hiệu hai nhóm độc lập, hay mean hiệu ghép cặp? |
| **Đơn vị** | Người, tác vụ hay booking? Một người có nhiều dòng không? |
| **Giả thuyết** | H0/H1 và hướng đã chốt trước khi xem kết quả? |
| **Thiết kế** | Các quan sát độc lập; nếu paired, ID có ghép chính xác? |
| **Phân phối** | Nhìn hình dạng theo nhóm/hiệu, ngoại lệ và cỡ mẫu thực? |
| **Phương sai** | Hai nhóm độc lập dùng Welch nếu chưa có lý do dùng pooled? |
| **Missing** | Có bao nhiêu dòng/cặp bị loại, thiếu có liên quan kết quả? |
| **Thống kê** | Mean, SD, n, SE, df, t, p và CI đầy đủ? |
| **Kinh doanh** | Chênh lệch bao nhiêu phút/VND? Có đạt mức đáng quan tâm không? |
| **Suy luận** | Kết luận mô tả, kiểm định thống kê hay quan hệ nhân quả? |
| **Đa kiểm định** | Có nhiều KPI/nhóm đã thử và chỉ báo cáo kết quả nổi bật không? |
| **Tái lập** | Nguồn, kỳ, code, phiên bản gói, quy tắc lọc và seed (nếu mô phỏng) có lưu? |

## 12. Các lỗi phổ biến cần tránh

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng paired t-test cho hai nhóm có cùng n nhưng khác người | Ghép giả, SD của hiệu không có nghĩa | Paired chỉ khi có đối tượng/cặp tương ứng |
| Dùng Welch cho before/after trên cùng user_id | Bỏ qua tương quan trong cặp | Tạo hiệu theo ID và dùng paired nếu thiết kế thích hợp |
| Dùng t-test với converted_7d 0/1 rồi giải thích như mean thời gian | Sai estimand và đơn vị | Với tỷ lệ chuyển đổi, cân nhắc kiểm định tỷ lệ/mô hình nhị phân |
| Coi nhiều booking của một người là độc lập | SE quá nhỏ, p-value lạc quan | Tổng hợp về user hoặc dùng phương pháp phụ thuộc |
| Coi kiểm định chuẩn tính p>0,05 là chứng minh Normal | Có thể bỏ qua phân phối lệch với n nhỏ | Xem đồ thị, thiết kế, ngữ cảnh và độ nhạy |
| Luôn dùng pooled t-test dù phương sai khác nhau | SE/df có thể không phù hợp | Mặc định cân nhắc Welch cho nhóm độc lập |
| Đổi sang kiểm định một phía sau khi thấy dấu hiệu ứng | Tăng nguy cơ phát hiện giả | Chốt trước hướng và báo trung thực |
| Xóa ngoại lệ chỉ để p<0,05 | Thiên lệch do chọn dữ liệu | Kiểm tra nguồn, quy tắc loại được định trước, báo độ nhạy |
| Đổi mốc one-sample sau khi nhìn mean | Chọn H0 dựa trên dữ liệu | Dùng mốc nghiệp vụ xác định trước |
| Báo p-value nhưng không báo hiệu ứng | Không biết thay đổi lớn nhỏ ra sao | Báo chênh lệch theo đơn vị và CI |
| Báo CI mean như 95% quan sát cá thể | Nhầm CI với prediction interval | Chọn phương pháp đúng đại lượng |
| P-value >0,05 nên kết luận “hai nhóm bằng nhau” | Nhầm thiếu bằng chứng với bằng chứng tương đương | Cân nhắc thiết kế equivalence/non-inferiority |
| Kết quả Welch có df không nguyên nên tự làm tròn trước khi tính | Có thể thay đổi p-value/CI | Dùng df theo công thức và phần mềm |
| Coi khác biệt App/Web là tác động kênh | Confounding/chọn nhóm | Chỉ kết luận liên hệ; muốn nhân quả cần thiết kế phù hợp |
| Dùng mean trước/sau nhưng bỏ cặp thiếu không báo | Missingness có thể lệch chọn mẫu | Đối soát matched/unmatched và phân tích nhạy cảm |

## 13. Bài tập thực hành

Mỗi bài sử dụng **dữ kiện được nêu trong bài tập hoặc một trong ba ca độc lập của mục 1**. Không cộng số liệu của ca A, B và C với nhau.

### Bài 1 — Nhận diện đúng phép kiểm định

Hãy chọn một trong ba t-test (hoặc nêu rằng t-test không phù hợp):

1. So mean thời gian tác vụ của 10 đối tượng với mốc 11 phút.
2. So mean thời gian App/Web với hai nhóm user_id không giao nhau.
3. So thời gian trước/sau của cùng 8 người có mã ghép chính xác.
4. So tỷ lệ converted_7d nhị phân giữa hai kênh.
5. So ba thời điểm trước, giữa và sau trên cùng người.

Giải thích ngắn gọn theo **đơn vị** và **cấu trúc phụ thuộc**.

### Bài 2 — One-sample tính tay

Dùng ca A: 8, 10, 9, 11, 12, 9, 10, 11, 10, 10.

1. Tính n, mean, SD mẫu và SE.
2. Đặt H0: \(\mu=11\) và H1 hai phía.
3. Tính t, df.
4. Với \(t_{0,975;9}\approx2,262\), tính CI 95% cho mean.

### Bài 3 — Chọn hướng kiểm định

Một người phân tích thấy mean bằng 10 phút rồi đề xuất đổi H1 từ \(\mu\ne11\) thành \(\mu<11\) để p-value nhỏ hơn.

Sai ở đâu? Nếu mục tiêu “mean thấp hơn 11 phút” đã được chốt **trước khi thu thập dữ liệu**, nên kiểm định hướng nào? Điều này có chứng minh 95% tác vụ đạt dưới 11 phút không?

### Bài 4 — Independent-sample và hiệu trung bình

Dùng ca B: App mean 13,25; Web mean 15,50 phút.

1. Tính hiệu **App − Web** và giải thích dấu.
2. Dùng phương sai mẫu App khoảng 2,7857 và Web khoảng 2,5714 (n=8 mỗi nhóm), tính SE Welch và t.
3. Khoảng Welch 95% xấp xỉ [−4,01; −0,49] phút nói điều gì?
4. Vì sao kết quả chưa chứng minh chuyển người dùng từ Web sang App sẽ làm họ nhanh hơn?

### Bài 5 — Paired t-test theo ID

Dùng các cặp U01–U08 của ca C.

1. Viết dãy \(D=before-after\).
2. Tính mean hiệu, SD hiệu, SE hiệu và thống kê t với H0: mean hiệu=0.
3. Với \(df=7\), CI 95% của mean hiệu xấp xỉ bằng bao nhiêu?
4. Nếu xáo trộn thứ tự bảng after, cách ghép dữ liệu nào giữ được kết quả?

### Bài 6 — Vì sao paired và independent khác nhau?

Cùng một người được đo hai lần với tốc độ nền khác nhau nhiều giữa các người, nhưng hiệu trước/sau ít biến động.

Giải thích theo **covariance** vì sao paired t-test có thể có SE thấp hơn. Trong tình huống nào lợi ích này không chắc xảy ra?

### Bài 7 — P-value và ý nghĩa thực tiễn

Một nghiên cứu giả lập cho chênh lệch App − Web = −2,25 phút, CI 95% [−4,01; −0,49] phút, p≈0,016. Doanh nghiệp coi giảm ít nhất **2 phút** là đáng triển khai.

- Có bằng chứng khác 0 theo phương pháp đã chọn không?
- Có đủ cơ sở khẳng định hiệu cải thiện **tối thiểu 2 phút** không?
- Còn thiếu dữ liệu gì trước khi quyết định đầu tư sản phẩm?

### Bài 8 — Ngoại lệ và phân phối lệch

Một trong 8 người Web có thời gian 180 phút, còn đa số khoảng 12–18 phút. Hãy nêu các bước kiểm tra trước khi chạy hoặc diễn giải Welch t-test. Có được xóa giá trị 180 chỉ vì p-value khác đi không?

### Bài 9 — Thiếu dữ liệu ghép cặp

Một nhóm có 12 người với giá trị before nhưng chỉ 8 người có after.

- Có thể ghép 8 giá trị after với 8 dòng đầu của before không?
- Có thể chỉ dùng 8 cặp đầy đủ và khẳng định đại diện cho cả 12 người không?
- Cần báo những chỉ số chất lượng và giới hạn nào?

### Bài 10 — Thay phương pháp khi đổi estimand

Người quản lý hỏi “90% tác vụ xử lý trong bao lâu?” nhưng người phân tích trả lời bằng CI cho **mean thời gian** từ one-sample t-test.

Tại sao không đúng câu hỏi? Nên chuyển sang đại lượng và phương pháp nào?

### Bài 11 — Viết code kiểm tra

Dùng một ngôn ngữ Python hoặc R để:

1. Chạy one-sample t-test ca A.
2. Chạy Welch independent-sample t-test ca B.
3. Ghép ca C theo user_id và chạy paired t-test.
4. In mean/hiệu, n, p-value và CI; kiểm tra dấu nhất quán với định nghĩa.

### Bài 12 — Viết báo cáo cho người ra quyết định

Viết ba câu kết luận ngắn cho ca A, B, C, sao cho mỗi câu gồm: số liệu hiệu ứng, khoảng tin cậy, mức ý nghĩa thống kê và một giới hạn cần lưu ý. Tránh dùng câu “chắc chắn gây ra cải thiện”.

### Gợi ý tự đối chiếu

1. **Bài 1:** (1) **One-sample**; (2) **Welch independent-sample**; (3) **Paired**; (4) kiểm định tỷ lệ/nhị thức hoặc mô hình nhị phân phù hợp; (5) phương pháp đo lặp với trên hai thời điểm, có kiểm soát đa so sánh nếu cần.
2. **Bài 2:** n=10, mean=**10 phút**, \(s^2=12/9\), \(s≈1,1547\), \(SE≈0,3651\); \(t≈-2,739\), df=9; CI mean 95% **[9,17;10,83] phút**.
3. **Bài 3:** Hướng kiểm định phải chốt **trước khi xem kết quả**. Nếu đã chốt “nhỏ hơn” thì dùng H1: \(\mu<11\). T-test mean **không chứng minh percentile/tỷ lệ đạt SLA**; cần đo tỷ lệ tác vụ đúng hạn hoặc phân vị tương ứng.
4. **Bài 4:** App − Web = **−2,25 phút**; \(SE≈0,8183\), \(t≈-2,750\), df≈13,98; CI **[−4,01;−0,49]**. Chênh lệch quan sát có thể bị nhiễu do cơ cấu người dùng/loại tác vụ, không phải hiệu ứng nhân quả xác định.
5. **Bài 5:** \(D=(2,1,2,2,2,2,0,2)\); \(\bar D=1,625\), \(s_D≈0,7440\), \(SE≈0,2631\), \(t≈6,177\), df=7; CI **[1,00;2,25] phút**. **Ghép theo user_id** và kiểm tra một-một, không theo số dòng.
6. **Bài 6:** \(\operatorname{Var}(before-after)=\operatorname{Var}(before)+\operatorname{Var}(after)-2\operatorname{Cov}(before,after)\). Hiệp phương sai dương giúp giảm phương sai hiệu; nếu âm, cặp thiếu hoặc hiệu biến động mạnh thì lợi ích có thể không có.
7. **Bài 7:** CI không chứa 0, p≈0,016 nên có bằng chứng khác biệt trung bình **theo mô hình**; nhưng CI còn mức giảm **0,49 phút** dưới ngưỡng 2, chưa thể khẳng định mức giảm tối thiểu 2 phút. Cần dữ liệu chi phí, chuyển đổi, guardrail, cơ cấu nhóm và thiết kế can thiệp phù hợp.
8. **Bài 8:** Kiểm tra đơn vị, log nguồn, tình trạng gián đoạn, đúng điều kiện mẫu, histogram/Q-Q, độ nhạy của mean và SD; không tự xóa một tác vụ hợp lệ chỉ để đổi kết quả. Cân nhắc phương pháp/ước lượng robust nếu phân phối không phù hợp.
9. **Bài 9:** Không ghép theo dòng; phải ghép **ID đúng cặp**. Phân tích 8 complete cases có thể lệch nếu 4 người thiếu after khác có hệ thống; báo số cặp đầy đủ, lý do missing và độ nhạy hoặc phương pháp xử lý phù hợp.
10. **Bài 10:** Đây là câu hỏi về **P90 thời gian tác vụ**, không phải trung bình. Dùng ước lượng **phân vị 90%** và CI phân vị phù hợp, kèm n, phân phối và quy tắc tính; không dùng CI của mean thay thế.
11. **Bài 11:** Đối chiếu ba bộ mã mục 3, 4 và 5 hoặc các lệnh t.test của mục 9. Kết quả trung tâm: one-sample **t≈−2,739**, Welch **t≈−2,750**, paired **t≈6,177**; dấu hiệu ứng theo thứ tự **10−11**, **App−Web**, **before−after**.
12. **Bài 12:** Một câu hợp lệ cho từng ca: **A** — mean 10 phút so với mốc 11, CI 95% [9,17;10,83], p≈0,023; chưa phản ánh tỷ lệ tác vụ đạt SLA. **B** — App thấp hơn Web trung bình 2,25 phút, CI của App−Web [−4,01;−0,49], p≈0,016; chưa chứng minh nhân quả do chọn kênh. **C** — mean before−after=1,625 phút, CI [1,00;2,25], p≈0,0005; có thể chịu ảnh hưởng học hỏi hoặc thay đổi tác vụ.

## Kết luận

**One-sample, independent-sample và paired t-test đều kiểm tra giả thuyết về trung bình, nhưng khác nhau ở cấu trúc dữ liệu và sai số chuẩn.** One-sample so một trung bình với mốc đã xác định; independent-sample dùng hai nhóm độc lập và thường ưu tiên **Welch** khi không có lý do giả định phương sai bằng nhau; paired t-test dùng **hiệu trong từng cặp được ghép đúng theo ID**.

Trước khi báo p-value, hãy chốt **đơn vị quan sát, H0/H1, hướng kiểm định, ý nghĩa kinh doanh, điều kiện độc lập, phân phối, ngoại lệ và dữ liệu thiếu**. Luôn đi kèm **ước lượng bằng đơn vị gốc, khoảng tin cậy và giới hạn suy luận**; đặc biệt, một kết quả thống kê có ý nghĩa không tự xác nhận tác động nhân quả hoặc lợi ích đủ lớn để triển khai. Đó là cách DATA_ANALYTICS dùng Python hoặc R để chuyển câu hỏi kinh doanh thành kiểm định và **khuyến nghị có căn cứ**.
