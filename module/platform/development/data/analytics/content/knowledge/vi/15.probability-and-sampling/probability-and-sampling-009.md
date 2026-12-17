# Sampling distribution và định lý giới hạn trung tâm

Trong **Data Analytics**, doanh nghiệp thường muốn biết **giá trị trung bình, tỷ lệ chuyển đổi hoặc mức chênh lệch** của một tập người dùng rất lớn, nhưng chỉ quan sát được một mẫu. Chẳng hạn, từ 100 khách được chọn để khảo sát, nhóm phân tích tính chi tiêu trung bình là **103 nghìn VND/người**. Con số 103 là một **ước lượng**, không nhất thiết bằng trung bình thật của toàn bộ khách hàng. Nếu chọn một mẫu 100 người khác theo cùng quy tắc, kết quả có thể thành 97, 108 hoặc một mức khác.

Các giá trị ước lượng có thể nhận được qua **nhiều mẫu được rút lặp lại** tạo thành **sampling distribution** (*phân phối lấy mẫu của một thống kê*). **Định lý giới hạn trung tâm** (*Central Limit Theorem, CLT*) giải thích vì sao **trung bình mẫu đã chuẩn hóa** thường tiến gần phân phối chuẩn khi cỡ mẫu tăng, **ngay cả khi dữ liệu từng người không có phân phối chuẩn**, với những điều kiện quan trọng.

Bài thuộc chương **Xác suất và lấy mẫu** này kết nối xác suất với câu hỏi kinh doanh: **một KPI tính từ mẫu đáng tin đến mức nào, cần lấy bao nhiêu quan sát, và sai số nào mà tăng cỡ mẫu cũng không sửa được?** Ví dụ dùng Python/NumPy để mô phỏng, kiểm tra kết quả bằng công thức và diễn giải cho phân tích, kiểm định giả thuyết và dự báo.

> **Dữ liệu học tập:** Toàn bộ chi tiêu và xác suất trong bài là **giả định**. Đơn vị của biến chính là **nghìn VND chi tiêu trong một tuần trên mỗi người dùng đủ điều kiện**; giá trị 0 là **không chi tiêu thật**, không phải bản ghi thiếu. Mô hình lấy mẫu ban đầu giả định các lượt chọn **độc lập, cùng phân phối** từ một tổng thể lý thuyết (*superpopulation*), tương đương lấy mẫu có hoàn lại. Những điều kiện khác trong dữ liệu thực phải được kiểm tra riêng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **phân phối của dữ liệu gốc**, **phân phối lấy mẫu của trung bình**, **phân phối của một tỷ lệ mẫu** và **phân phối chuẩn**.
2. Giải thích tại sao trung bình mẫu là một biến ngẫu nhiên, phân biệt **độ lệch chuẩn (SD)** và **sai số chuẩn (SE)**.
3. Phát biểu điều kiện chính của CLT và dùng công thức \(\sigma/\sqrt{n}\) cho trung bình của mẫu độc lập.
4. Tính tay phân phối lấy mẫu cho \(n=2\) và mô phỏng sự thay đổi khi \(n=5,25,100\).
5. Xây dựng khoảng tin cậy xấp xỉ, diễn giải **độ bao phủ** và ước tính cỡ mẫu từ sai số mong muốn.
6. Nhận biết các trường hợp CLT không giải quyết được: **lấy mẫu thiên lệch, quan sát phụ thuộc, dữ liệu thiếu, phương sai không hữu hạn, tỷ lệ hiếm và thiết kế mẫu phức tạp**.

## 2. Những khái niệm không được đánh đồng

| Khái niệm | Ký hiệu ví dụ | Đối tượng đang biến thiên | Câu hỏi trả lời |
| --- | --- | --- | --- |
| **Tổng thể (population)** | Mọi người dùng đủ điều kiện trong tuần | Tập đối tượng được định nghĩa | Ta muốn kết luận cho ai? |
| **Biến ngẫu nhiên của một cá thể** | \(X\): chi tiêu của một người | Người được chọn | Chi tiêu của từng người phân bố thế nào? |
| **Tham số tổng thể** | \(\mu=E[X]\) | Được coi là cố định trong mô hình | Chi tiêu trung bình thật là bao nhiêu? |
| **Một mẫu** | \(X_1,\ldots,X_n\) | Các người được chọn trong một lần lấy mẫu | Dữ liệu lần quan sát này là gì? |
| **Thống kê mẫu** | \(\bar X=\sum_i X_i/n\) | Thay đổi khi lấy mẫu lại | Ước lượng trung bình từ mẫu nào? |
| **Sampling distribution của \(\bar X\)** | Phân phối của \(\bar X\) | **Giữa các mẫu có cùng cách lấy** | Nếu lấy lại nhiều mẫu, trung bình mẫu dao động ra sao? |
| **Sai số chuẩn** | \(SE(\bar X)\) | Độ phân tán của thống kê giữa các mẫu | Độ chính xác do lấy mẫu khoảng bao nhiêu? |

**Một histogram chi tiêu của 100 người** mô tả **phân phối dữ liệu cá thể trong một mẫu**. Ngược lại, **một histogram của 10.000 trung bình**, mỗi trung bình được tính từ một mẫu gồm 100 người, mô phỏng **phân phối lấy mẫu của trung bình**. Hai biểu đồ có đối tượng khác nhau và không nên dùng chung nhãn “phân phối dữ liệu”.

Phân phối lấy mẫu cũng **không phải** phân phối hậu nghiệm Bayesian của tham số \(\mu\). Trong cách diễn giải tần suất của bài này, \(\mu\) là tham số cố định và \(\bar X\) thay đổi khi lặp quy trình lấy mẫu; trong suy luận Bayesian, việc mô tả bất định của tham số cần mô hình và tiên nghiệm riêng.

## 3. Ví dụ xuyên suốt: chi tiêu người dùng có nhiều số 0

Giả sử tổng thể lý thuyết có ba mức chi tiêu trong một tuần:

| Giá trị \(X\) (nghìn VND/người) | Xác suất | Ý nghĩa |
| ---: | ---: | --- |
| **0** | **50%** | Người dùng không mua trong tuần. |
| **100** | **25%** | Người dùng chi 100 nghìn VND. |
| **300** | **25%** | Người dùng chi 300 nghìn VND. |
| **Tổng xác suất** | **100%** | Ba trường hợp loại trừ nhau. |

Phân phối này **không phải chuẩn**: nó chỉ có ba mức rời rạc, một nửa số người có 0 và có đuôi chi tiêu cao ở mức 300. Đây là tình huống thích hợp để phân biệt hình dạng dữ liệu gốc với hình dạng của **trung bình mẫu**.

### 3.1. Kỳ vọng và phương sai của dữ liệu một người

Trung bình tổng thể là:

\[
\mu=E[X]
=0(0{,}50)+100(0{,}25)+300(0{,}25)
=\boxed{100\text{ nghìn VND/người}}.
\]

Bình phương kỳ vọng:

\[
E[X^2]
=0^2(0{,}50)+100^2(0{,}25)+300^2(0{,}25)
=\boxed{25.000}.
\]

Phương sai tổng thể:

\[
\sigma^2=\operatorname{Var}(X)
=E[X^2]-\mu^2
=25.000-10.000
=\boxed{15.000\ (\text{nghìn VND})^2}.
\]

Độ lệch chuẩn:

\[
\sigma=\sqrt{15.000}
\approx\boxed{122{,}47\text{ nghìn VND/người}}.
\]

Độ lệch chuẩn **122,47** lớn hơn trung bình **100** vì chi tiêu từng người rất khác nhau. Nó mô tả **độ phân tán giữa người dùng**, không phải độ chính xác của trung bình tính từ một mẫu 100 người.

### 3.2. Kiểm tra giả định nguồn trước khi suy luận

Trong bài, xác suất **0,50/0,25/0,25** và giá trị chi tiêu là dữ kiện đã cho; mẫu được rút độc lập từ chính phân phối này. Trong kinh doanh thực tế, nhóm phân tích thường **không biết phân phối tổng thể**, phải xác định quần thể bằng quy tắc nghiệp vụ và ước tính từ mẫu.

Những câu hỏi bắt buộc gồm: “Người dùng đủ điều kiện” là ai? Chi tiêu trong tuần đã ghi nhận đủ chưa? Một người có bị xuất hiện hai lần không? Có chỉ khảo sát người đã mua hàng không? Nếu thiếu người chi tiêu 0 vì bảng chỉ chứa giao dịch, mọi phép SE đúng công thức vẫn ước lượng **sai quần thể**.

## 4. Tại sao trung bình mẫu lại có một phân phối riêng?

Lấy một mẫu kích thước \(n\) từ tổng thể trên, đặt:

\[
\bar X_n=\frac{X_1+X_2+\cdots+X_n}{n}.
\]

**Một lần rút mẫu** cho một con số cụ thể \(\bar x\). **Lặp lại cùng quy trình lấy mẫu rất nhiều lần** cho một tập các con số \(\bar x^{(1)},\bar x^{(2)},\ldots\). Phân phối xác suất của những con số này chính là **sampling distribution** của \(\bar X_n\).

### 4.1. Liệt kê chính xác với mẫu hai người

Khi \(n=2\), các lượt lấy là **độc lập và có hoàn lại**. Chẳng hạn, lấy 0 và 100 (theo bất kỳ thứ tự nào) cho \(\bar X=50\); xác suất của hai thứ tự cộng lại là \(2\times0{,}50\times0{,}25=0{,}25\).

| Hai giá trị có thể rút (không xét thứ tự) | Trung bình \(\bar X_2\) | Xác suất |
| --- | ---: | ---: |
| 0 và 0 | 0 | 0,2500 |
| 0 và 100 | 50 | 0,2500 |
| 100 và 100 | 100 | 0,0625 |
| 0 và 300 | 150 | 0,2500 |
| 100 và 300 | 200 | 0,1250 |
| 300 và 300 | 300 | 0,0625 |
| **Tổng** | | **1,0000** |

Đây là **phân phối lấy mẫu chính xác** của trung bình hai người, không phải bảng quan sát của một mẫu cụ thể. Kỳ vọng của nó là:

\[
E[\bar X_2]
=0(0{,}25)+50(0{,}25)+100(0{,}0625)
+150(0{,}25)+200(0{,}125)+300(0{,}0625)
=\boxed{100}.
\]

Ta cũng có:

\[
E[\bar X_2^2]=17.500,\qquad
\operatorname{Var}(\bar X_2)=17.500-100^2=7.500.
\]

Sai số chuẩn chính xác khi \(n=2\) là:

\[
SE(\bar X_2)=\sqrt{7.500}\approx\boxed{86{,}60}.
\]

Phân phối này **chưa có dạng chuẩn**: nó chỉ nhận sáu giá trị. Vì vậy, CLT **không có nghĩa mọi trung bình mẫu đều phân phối chuẩn với bất kỳ cỡ mẫu nào**.

## 5. Kỳ vọng, phương sai và sai số chuẩn của trung bình mẫu

Với \(X_1,\ldots,X_n\) **độc lập**, cùng phân phối, có trung bình hữu hạn \(\mu\) và phương sai hữu hạn \(\sigma^2\), ta có:

\[
\boxed{E[\bar X_n]=\mu},
\qquad
\boxed{\operatorname{Var}(\bar X_n)=\frac{\sigma^2}{n}},
\qquad
\boxed{SE(\bar X_n)=\frac{\sigma}{\sqrt{n}}}.
\]

**Ba ý nghĩa cần tách biệt:**

1. **Không lệch về kỳ vọng:** trung bình của **rất nhiều trung bình mẫu** bằng \(\mu\), không có nghĩa **mỗi mẫu** đều bằng \(\mu\).
2. **SE giảm khi n tăng:** cỡ mẫu càng lớn, trung bình mẫu thường dao động ít hơn giữa các lần lấy.
3. **SD của một cá thể không giảm:** phân phối chi tiêu của **từng người** vẫn có \(\sigma\approx122,47\); việc lấy nhiều người chỉ khiến **trung bình** được ước lượng ổn định hơn.

Với ví dụ đang xét:

| Cỡ mẫu \(n\) | SD chi tiêu cá thể \(\sigma\) | SE lý thuyết \(\sigma/\sqrt n\) | Đơn vị của SE |
| ---: | ---: | ---: | --- |
| 2 | 122,47 | **86,60** | Nghìn VND/người |
| 5 | 122,47 | **54,77** | Nghìn VND/người |
| 25 | 122,47 | **24,49** | Nghìn VND/người |
| 100 | 122,47 | **12,25** | Nghìn VND/người |

Tăng từ **25 lên 100 người**, tức **gấp bốn lần** cỡ mẫu, làm SE **giảm một nửa** (24,49 → 12,25), **không giảm bốn lần**. Muốn giảm SE khoảng một nửa cần tăng số quan sát độc lập **gấp bốn lần**, nếu các giả định còn giữ nguyên.

### 5.1. Độ lệch chuẩn ước lượng từ một mẫu

Trong thực tế thường không biết \(\sigma\). Với một mẫu đã quan sát, người phân tích dùng độ lệch chuẩn mẫu:

\[
s=\sqrt{
\frac{\sum_{i=1}^{n}(x_i-\bar x)^2}{n-1}
},
\qquad
\widehat{SE}(\bar X)=\frac{s}{\sqrt n}.
\]

Quy ước **\(n-1\)** tương ứng `ddof=1` trong NumPy/pandas. Nó khác với \(\sigma\) thật của tổng thể, và \(\widehat{SE}\) cũng có sai số ước lượng. Với mẫu rất nhỏ hoặc phân phối lệch mạnh, dùng \(s/\sqrt n\) cộng xấp xỉ chuẩn mà không kiểm tra điều kiện có thể gây khoảng tin cậy kém chính xác.

## 6. Định lý giới hạn trung tâm nói gì — và không nói gì?

Một dạng CLT quen thuộc phát biểu: nếu \(X_1,X_2,\ldots\) là các biến **độc lập, cùng phân phối**, có trung bình \(\mu\) và **phương sai hữu hạn, dương** \(\sigma^2\), thì khi \(n\) tăng:

\[
\boxed{
\frac{\sqrt n(\bar X_n-\mu)}{\sigma}
\xrightarrow{d}N(0,1)
}.
\]

Tương đương, với \(n\) đủ lớn trong bối cảnh thích hợp:

\[
\bar X_n\ \dot\sim\
N\!\left(\mu,\frac{\sigma^2}{n}\right),
\]

trong đó đối số thứ hai của phân phối chuẩn là **phương sai**, không phải SE.

### 6.1. Điều CLT giúp ta làm được

- Ước lượng **xác suất trung bình mẫu rơi trong một khoảng** quanh \(\mu\).
- Tạo các phép kiểm định và **khoảng tin cậy xấp xỉ** cho trung bình mẫu, khi thiết kế lấy mẫu và điều kiện thích hợp.
- Lý giải vì sao một thống kê trung bình trên nhiều người có thể có phân phối gần chuẩn **dù chi tiêu cá thể rời rạc, lệch và nhiều số 0**.

### 6.2. Điều CLT không hứa

- **Không làm phân phối dữ liệu cá thể thành chuẩn**; biến \(X\) vẫn nhận 0, 100 hoặc 300.
- **Không bảo đảm n = 30 là đủ**. Mức gần chuẩn phụ thuộc độ lệch, đuôi phân phối, độ nặng của giá trị cực trị và cấu trúc phụ thuộc.
- **Không xóa thiên lệch chọn mẫu**: mẫu chỉ chứa khách mua hàng sẽ không phản ánh người không mua.
- **Không tự áp dụng** cùng công thức cho trung vị, phân vị, tỷ số AOV hay mọi chỉ số phi tuyến mà không kiểm tra lý thuyết riêng.
- **Không bảo đảm** các quan sát độc lập nếu một khách xuất hiện nhiều lần, dữ liệu theo cửa hàng có tương quan hoặc chuỗi thời gian có tự tương quan.
- **Không cho một phân phối chuẩn hữu ích theo công thức trên** khi phương sai tổng thể không hữu hạn; những giả định đó cần được xem lại.

Với chuỗi phụ thuộc, mẫu phân tầng, mẫu cụm hoặc dữ liệu không cùng phân phối, vẫn có các định lý giới hạn/ước lượng sai số thích hợp **dưới điều kiện khác**, nhưng không được mặc định dùng \(\sigma/\sqrt n\) của mẫu IID.

## 7. Mô phỏng sampling distribution bằng NumPy

Ta có thể **mô phỏng tư duy lấy mẫu lặp lại**: mỗi lần chọn \(n\) người độc lập từ phân phối đã biết, tính một trung bình; thực hiện **10.000 lần** để xem các trung bình mẫu phân tán thế nào. Đây là mô phỏng **10.000 mẫu**, không phải lấy một mẫu 10.000 người để tính một trung bình.

~~~python
import numpy as np
import pandas as pd

rng = np.random.default_rng(2026)

# Giá trị chi tiêu theo nghìn VND / người / tuần.
values = np.array([0.0, 100.0, 300.0])
probs = np.array([0.50, 0.25, 0.25])
assert np.isclose(probs.sum(), 1)

mu = float(np.sum(values * probs))               # 100
ex2 = float(np.sum(values**2 * probs))           # 25000
variance = ex2 - mu**2                           # 15000
sigma = np.sqrt(variance)

assert np.isclose(mu, 100)
assert np.isclose(variance, 15000)
assert np.isclose(sigma, np.sqrt(15000))

B = 10_000  # Số lần lặp rút mẫu.
rows = []
sampling_means = {}

for n in [2, 5, 25, 100]:
    # Mỗi HÀNG là một mẫu gồm n người; các lượt là độc lập.
    draws = rng.choice(values, size=(B, n), p=probs)
    means = draws.mean(axis=1)  # B trung bình mẫu.
    sampling_means[n] = means
    theoretical_se = sigma / np.sqrt(n)

    rows.append({
        "n": n,
        "simulated_mean_of_means": means.mean(),
        "simulated_se": means.std(ddof=1),
        "theoretical_se": theoretical_se,
        "normal_band_coverage_simulated": (
            np.abs(means - mu) <= 1.96 * theoretical_se
        ).mean(),
    })

summary = pd.DataFrame(rows)
print(summary.round(3))

# Đây là các bất biến lý thuyết, không phụ thuộc seed.
assert np.isclose(sigma / np.sqrt(2), np.sqrt(7500))
assert np.isclose(sigma / np.sqrt(25), np.sqrt(600))
assert np.isclose(sigma / np.sqrt(100), np.sqrt(150))

# Giá trị mô phỏng dao động theo seed và số lần lặp;
# không assert rằng kết quả phải bằng chính xác 100 hoặc 95%.
~~~

**Dự kiến khi đọc kết quả:** trung bình của 10.000 trung bình mẫu ở mỗi cỡ mẫu **gần 100**, còn `simulated_se` **gần** các SE lý thuyết **86,60; 54,77; 24,49; 12,25**. Chúng không nhất thiết khớp tuyệt đối. Với \(n=2\), phân phối lấy mẫu vẫn rất rời rạc nên độ bao phủ của dải chuẩn đối xứng 1,96 SE **không cần bằng 95%**; thực tế từ bảng xác suất chính xác ở mục 4, dải này chứa tất cả các giá trị trừ 300, nên xác suất bao phủ là **93,75%**.

### 7.1. Vẽ phân phối dữ liệu gốc và phân phối trung bình mẫu

Đoạn mã sau tạo hai hình riêng: một hình dữ liệu từng người và một hình trung bình của nhiều mẫu \(n=100\). **Không dùng cùng đơn vị quan sát để diễn giải hai hình**.

~~~python
import matplotlib.pyplot as plt

# Chỉ minh họa: một tập 10.000 lượt rút của biến X.
individual_draws = rng.choice(
    values, size=10_000, p=probs
)

plt.figure()
plt.hist(individual_draws, bins=[-25, 50, 200, 350])
plt.xlabel("Chi tiêu của một người (nghìn VND)")
plt.ylabel("Số lượt rút mô phỏng")
plt.title("Phân phối dữ liệu cá thể: 0, 100, 300")
plt.show()

plt.figure()
plt.hist(sampling_means[100], bins=30)
plt.axvline(mu, linestyle="--")
plt.xlabel("Trung bình của mẫu 100 người (nghìn VND/người)")
plt.ylabel("Số lần lấy mẫu mô phỏng")
plt.title("Phân phối lấy mẫu của trung bình, n = 100")
plt.show()
~~~

Đối với mẫu cá thể, ba cột chi tiêu vẫn tập trung ở **0, 100, 300**; đối với trung bình của mẫu 100 người, các giá trị thường tập trung gần **100** và có dạng gần hình chuông hơn. Đây là hiện tượng CLT dự đoán, **không phải việc mọi khách hàng bắt đầu chi tiêu gần 100**.

## 8. Một mẫu đã thu được: ước lượng SE và khoảng tin cậy

Giả sử nhóm phân tích thu được một **mẫu minh họa riêng gồm 100 người**, với số lượng:

| Chi tiêu (nghìn VND) | Số người trong mẫu |
| ---: | ---: |
| 0 | 47 |
| 100 | 28 |
| 300 | 25 |
| **Tổng** | **100** |

Trung bình quan sát:

\[
\bar x=\frac{47(0)+28(100)+25(300)}{100}
=\frac{10.300}{100}
=\boxed{103\text{ nghìn VND/người}}.
\]

Trong tình huống học tập, ta **biết** \(\sigma=\sqrt{15.000}\). Vì vậy, SE lý thuyết cho \(n=100\) là:

\[
SE(\bar X)=\frac{\sqrt{15.000}}{\sqrt{100}}
=\sqrt{150}\approx12{,}25.
\]

### 8.1. Khoảng tin cậy chuẩn xấp xỉ với sigma đã biết

Theo xấp xỉ chuẩn của CLT, một khoảng tin cậy danh nghĩa **95%** là:

\[
\bar x\ \pm\ 1{,}96\frac{\sigma}{\sqrt n}.
\]

Thay số:

\[
103\pm1{,}96(12{,}2474)
\approx103\pm24{,}00
\approx\boxed{[79{,}0;\ 127{,}0]}
\text{ nghìn VND/người}.
\]

**Cách diễn giải đúng theo tần suất:** nếu lặp quy trình lấy mẫu và dựng khoảng cùng một cách rất nhiều lần **trong điều kiện áp dụng**, khoảng **95% số khoảng** sẽ chứa \(\mu\) cố định, **xấp xỉ** do dùng CLT. **Không diễn giải** “sau khi nhìn thấy mẫu này, xác suất \(\mu\) nằm trong khoảng cụ thể là 95%” như thể \(\mu\) là biến ngẫu nhiên trong mô hình tần suất.

Trong ví dụ tổng thể giả định, \(\mu=100\) thực sự nằm trong khoảng này, nhưng **một khoảng trúng** không chứng minh mức bao phủ của phương pháp. Khoảng 95% cũng **không phải** cam kết rằng 95% người dùng cá thể sẽ chi trong khoảng 79–127 nghìn VND.

### 8.2. Khi sigma chưa biết

Trong thực tế, \(\sigma\) thường không được cho trước. Với mẫu 100 người trên, độ lệch chuẩn mẫu tính bằng `ddof=1` là:

\[
s^2=
\frac{47(0-103)^2+28(100-103)^2+25(300-103)^2}{99}
=\frac{1.469.100}{99}
\approx14.839{,}39.
\]

\[
s\approx121{,}82,\qquad
\widehat{SE}=\frac{s}{10}\approx12{,}18.
\]

Khoảng 95% dùng xấp xỉ \(z=1{,}96\) và SE ước lượng là khoảng **[79,1; 126,9] nghìn VND/người**. Với mẫu nhỏ và tổng thể có dạng chuẩn, phân phối **t** với \(n-1\) bậc tự do thường phù hợp khi sigma chưa biết; với phân phối lệch, số 0 nhiều hoặc phụ thuộc, không được chỉ dựa vào việc gọi phân phối t mà bỏ qua giả định. Với \(n=100\), cách dùng z kèm SE ước lượng ở đây là **một minh họa xấp xỉ**.

~~~python
import numpy as np

values = np.array([0.0, 100.0, 300.0])
counts = np.array([47, 28, 25])
n = int(counts.sum())

observed_mean = float(np.dot(values, counts) / n)
sample_var = float(
    np.dot(counts, (values - observed_mean)**2) / (n - 1)
)
sample_se = np.sqrt(sample_var / n)

ci_low = observed_mean - 1.96 * sample_se
ci_high = observed_mean + 1.96 * sample_se

assert n == 100
assert observed_mean == 103
assert np.isclose(sample_var, 1469100 / 99)
assert np.isclose(sample_se, 12.1817, atol=0.01)
print(round(ci_low, 1), round(ci_high, 1))
# Xấp xỉ: 79.1 126.9 (nghìn VND/người).
~~~

## 9. CLT với tỷ lệ: trung bình của biến Bernoulli

Một chỉ số kinh doanh phổ biến khác là **tỷ lệ người dùng có chi tiêu lớn hơn 0**. Đặt \(A_i=1\) nếu người dùng \(i\) có chi tiêu dương, và \(A_i=0\) nếu không. Khi đó:

\[
\hat p=\frac{1}{n}\sum_i A_i
\]

chính là **trung bình mẫu của một biến Bernoulli**. Với mẫu độc lập và xác suất tổng thể \(p\), ta có:

\[
E[\hat p]=p,\qquad
SE(\hat p)=\sqrt{\frac{p(1-p)}{n}}.
\]

Trong **tổng thể giả định**, \(p=P(X>0)=0{,}25+0{,}25=0{,}50\). Trong **mẫu 100 người ở mục 8**, có \(28+25=53\) người chi tiêu dương:

\[
\hat p=\frac{53}{100}=\boxed{53\%}.
\]

Nếu dùng xác suất ước lượng trong công thức SE:

\[
\widehat{SE}(\hat p)
=\sqrt{\frac{0{,}53(0{,}47)}{100}}
\approx0{,}0499.
\]

Khoảng Wald xấp xỉ 95% là:

\[
0{,}53\pm1{,}96(0{,}0499)
\approx\boxed{[43{,}2\%;\ 62{,}8\%]}.
\]

Với mẫu này, \(n\hat p=53\) và \(n(1-\hat p)=47\), nên xấp xỉ chuẩn cho tỷ lệ có nền tảng tương đối thuận lợi. **Không dùng khoảng Wald một cách máy móc cho tỷ lệ rất thấp, rất cao hoặc cỡ mẫu nhỏ**. Khi đó khoảng Wilson hoặc phương pháp phù hợp với nhị thức thường đáng cân nhắc; với dữ liệu phân cụm/không độc lập phải dùng SE theo thiết kế mẫu.

**Lưu ý định nghĩa KPI:** 53% ở đây là **tỷ lệ người dùng trong mẫu có chi tiêu dương**, không phải tỷ lệ chuyển đổi phiên truy cập hoặc tỷ lệ đơn hàng. Tử số, mẫu số và đơn vị quan sát phải khớp câu hỏi kinh doanh.

## 10. Cỡ mẫu cần thiết để đạt độ chính xác mong muốn

Nếu muốn khoảng tin cậy cho trung bình có **nửa độ rộng mục tiêu** \(E\) trên thang đo gốc, với \(z_{0{,}975}\approx1{,}96\), sigma đã biết hoặc có ước lượng đáng tin và giả định IID phù hợp:

\[
1{,}96\frac{\sigma}{\sqrt n}\le E
\quad\Longrightarrow\quad
\boxed{n\ge\left(\frac{1{,}96\sigma}{E}\right)^2}.
\]

Giả sử doanh nghiệp muốn sai số biên **không quá 20 nghìn VND/người** quanh trung bình và dùng \(\sigma^2=15.000\) từ bài học:

\[
n\ge
\frac{1{,}96^2(15.000)}{20^2}
=\frac{57.624}{400}
=144{,}06.
\]

Làm tròn lên: **ít nhất 145 lượt quan sát độc lập** theo xấp xỉ này. Đây là số dự kiến theo **phương sai và mức tin cậy giả định**, không phải cam kết độ chính xác cho mọi lần lấy mẫu. Nếu chi phí thu thập cao, có thể khảo sát thí điểm để ước lượng phương sai rồi lập kế hoạch lại.

### 10.1. Tăng cỡ mẫu không sửa mọi loại sai số

| Vấn đề | Tăng \(n\) có giúp? | Vì sao |
| --- | --- | --- |
| **Dao động chọn mẫu ngẫu nhiên IID** | Có, thường giảm SE theo \(1/\sqrt n\). | Nhiều thông tin độc lập hơn. |
| **Chỉ chọn khách đã mua** | **Không sửa được thiên lệch bao phủ.** | Người không mua bị loại khỏi khung chọn mẫu. |
| **Không trả lời khảo sát có hệ thống** | Không tự sửa. | Người trả lời có thể khác người không trả lời. |
| **Một người xuất hiện nhiều lần** | Không theo công thức IID đơn giản. | Các quan sát phụ thuộc, thông tin hiệu dụng ít hơn số dòng. |
| **Thiếu giao dịch do hệ thống** | Không tự sửa. | Thêm dữ liệu lỗi có thể làm ước lượng càng ổn định quanh giá trị sai. |
| **Chuỗi thời gian đổi xu hướng** | Chưa chắc. | Quan sát qua nhiều chế độ có thể không cùng phân phối. |

**Độ chính xác không đồng nghĩa độ đúng.** Một mẫu rất lớn nhưng bị lệch có thể cho khoảng tin cậy rất hẹp **quanh ước lượng sai**.

## 11. Khi giả định IID không đúng: thiết kế mẫu mới quyết định SE

### 11.1. Lấy mẫu không hoàn lại từ tổng thể hữu hạn

Nếu có **N người dùng xác định** và rút ngẫu nhiên đơn giản **n người khác nhau, không hoàn lại**, các lượt lấy không độc lập hoàn toàn. Với phương sai tổng thể hữu hạn được định nghĩa là:

\[
\sigma_{\mathrm{pop}}^2=
\frac{1}{N}\sum_{i=1}^{N}(x_i-\mu)^2,
\]

sai số chuẩn chính xác của **trung bình theo thiết kế lấy mẫu ngẫu nhiên đơn giản không hoàn lại** là:

\[
\boxed{
SE(\bar X)=
\frac{\sigma_{\mathrm{pop}}}{\sqrt n}
\sqrt{\frac{N-n}{N-1}}
}.
\]

Thừa số cuối là **hiệu chỉnh tổng thể hữu hạn** (*finite population correction, FPC*) theo quy ước phương sai mẫu số **N** trên. Nếu dùng phương sai tổng thể hữu hạn với mẫu số **N−1** (thường ký hiệu \(S^2\)), cùng công thức được viết thành \(SE=\sqrt{(1-n/N)S^2/n}\). Hai cách **tương đương khi nhất quán quy ước**, không được trộn mẫu số.

Ví dụ riêng: nếu \(N=1.000\), \(n=200\), FPC theo công thức trên là \(\sqrt{800/999}\approx0{,}895\). Nó làm SE nhỏ hơn so với mô hình rút có hoàn lại từ tổng thể lớn; khi lấy toàn bộ **N người** thì sai số chọn mẫu cho trung bình tổng thể hữu hạn bằng 0. Điều này **không bảo đảm** dữ liệu đã đo không có lỗi.

### 11.2. Phân tầng, lấy mẫu cụm và trọng số

- **Mẫu phân tầng:** chọn riêng theo vùng, kênh hoặc nhóm khách; nếu tỷ lệ lấy mẫu giữa các tầng khác nhau, **không lấy trung bình thô của tất cả dòng** mà bỏ qua trọng số thiết kế khi muốn ước lượng cho tổng thể.
- **Mẫu cụm:** nếu chọn 20 cửa hàng rồi khảo sát nhiều khách trong mỗi cửa hàng, hành vi của khách cùng cửa hàng có thể tương quan. **200 dòng không tương đương 200 đơn vị độc lập**; cần SE theo cụm hoặc thiết kế tương ứng.
- **Mẫu có trọng số:** cần tính ước lượng và phương sai phù hợp với xác suất chọn, nonresponse và phân tầng. Công thức \(s/\sqrt n\) thuần túy thường không đủ.
- **Chuỗi thời gian:** doanh thu/phiên theo ngày có thể tự tương quan và mùa vụ. CLT cho IID không thể được áp trực tiếp chỉ vì có 365 ngày; có thể cần block bootstrap, SE theo chuỗi hoặc mô hình thời gian phù hợp.

Nhóm phân tích nên ghi **cách chọn mẫu, tỷ lệ lấy mẫu, đơn vị cụm/tầng, trọng số, tỷ lệ phản hồi và quy tắc thời gian** cùng với kết quả. Không chọn phương pháp SE theo hình dạng bảng mà bỏ qua thiết kế tạo dữ liệu.

### 11.3. Lấy mẫu lệch: SE nhỏ vẫn có thể đưa ra quyết định sai

Trong ví dụ, nếu chỉ lấy người có chi tiêu dương, dữ liệu sẽ có 50% ở mức 100 và 50% ở mức 300 trong **quần thể có mua**, nên trung bình của **nhóm có mua** là:

\[
E[X\mid X>0]
=\frac{100(0{,}25)+300(0{,}25)}{0{,}50}
=\boxed{200}.
\]

Nhưng trung bình của **toàn bộ người dùng đủ điều kiện** là **100**. Tăng số người chỉ từ nhóm có mua giúp ước lượng 200 chính xác hơn **cho đúng nhóm có mua**, chứ không làm nó trở thành ước lượng không lệch cho toàn bộ người dùng. CLT không thể thay thế việc chọn **đúng quần thể mục tiêu**.

## 12. Bootstrap khác gì sampling distribution theo CLT?

Trong thực tế, không thể rút lại hàng chục nghìn mẫu độc lập từ tổng thể như trong thí nghiệm tưởng tượng. Một phương pháp tính toán thường dùng là **bootstrap**: từ **một mẫu đã quan sát**, rút lại có hoàn lại nhiều mẫu con **cùng kích thước n**, tính lại thống kê và xem phân phối của các thống kê bootstrap.

Sự khác biệt:

| Cách tiếp cận | Rút mẫu từ đâu? | Ta có được gì? | Điều kiện/giới hạn |
| --- | --- | --- | --- |
| **Sampling distribution thật** | Tổng thể/thiết kế tạo dữ liệu | Phân phối của thống kê qua mọi lần lấy mẫu lặp lại | Thường không thể quan sát trực tiếp đầy đủ. |
| **Mô phỏng ở mục 7** | Phân phối tổng thể giả định **đã biết** | Xấp xỉ bằng máy tính phân phối lấy mẫu dưới mô hình đó | Chỉ đúng với mô hình được giả định. |
| **Bootstrap thông thường** | Mẫu đang có | Xấp xỉ độ biến thiên lấy mẫu nếu mẫu đại diện và cơ chế bootstrap phù hợp | Không tự sửa sai lệch chọn mẫu, tương quan hoặc bản ghi lỗi. |
| **CLT với SE** | Công thức lý thuyết và tham số/ước lượng SE | Xấp xỉ chuẩn cho một số thống kê khi đủ điều kiện | Phụ thuộc giả định về độc lập, phương sai, cỡ mẫu và loại thống kê. |

Bootstrap thông thường cho **dữ liệu IID** có thể viết:

~~~python
import numpy as np

observed = np.repeat(
    np.array([0.0, 100.0, 300.0]),
    repeats=[47, 28, 25]
)
assert len(observed) == 100
assert np.isclose(observed.mean(), 103)

rng = np.random.default_rng(2026)
B = 10_000
indices = rng.integers(
    low=0, high=len(observed),
    size=(B, len(observed))
)
bootstrap_means = observed[indices].mean(axis=1)

print(
    "SE bootstrap:", bootstrap_means.std(ddof=1),
    "SE analytic sample:", observed.std(ddof=1) / np.sqrt(len(observed))
)

# Mục tiêu là so sánh xấp xỉ; hai con số không nhất thiết bằng nhau.
~~~

Nếu mẫu lấy theo **cụm người dùng**, theo **ngày/tuần có phụ thuộc** hoặc có **trọng số chọn mẫu**, bootstrap từng dòng độc lập không còn phản ánh đúng thiết kế. Cần bootstrap theo cụm, theo block hoặc một phương pháp suy luận có thiết kế tương ứng. **Không gắn nhãn “95% chính xác” cho mọi khoảng bootstrap chỉ vì đã chạy 10.000 vòng.**

## 13. Checklist trước khi dùng CLT cho câu hỏi kinh doanh

| Kiểm tra | Câu hỏi xác minh | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| **Tổng thể mục tiêu** | Tất cả người dùng đủ điều kiện hay chỉ người đã mua? | Ước lượng đúng nhóm sai mục tiêu. |
| **Đơn vị quan sát** | Một người, một phiên, một đơn hay một cửa hàng? | Nhân dòng, đánh giá sai số độc lập. |
| **Khung chọn mẫu** | Mọi đối tượng có cơ hội được chọn phù hợp không? | Thiên lệch bao phủ/không phản hồi. |
| **Thiết kế mẫu** | IID, không hoàn lại, phân tầng, cụm hay chuỗi thời gian? | SE và khoảng tin cậy bị tính sai. |
| **Dữ liệu hoàn tất** | Có khách 0 chi tiêu thật, NA hay thiếu ngày/chuyến nạp? | Trung bình và phương sai méo. |
| **Độ lệch/phương sai** | Dữ liệu cực trị, nặng đuôi, phương sai hữu hạn không? | Xấp xỉ chuẩn có thể kém hoặc không áp dụng. |
| **Cỡ mẫu hữu hiệu** | Bao nhiêu người/cụm thực sự độc lập? | Nhầm số dòng với thông tin độc lập. |
| **Thống kê mục tiêu** | Trung bình, tỷ lệ, trung vị hay tỷ số? | Dùng sai CLT/SE cho đại lượng khác. |
| **Đơn vị và kỳ** | Nghìn VND/người/tuần có nhất quán không? | Đổi thang/chu kỳ gây sai diễn giải. |
| **Cách đọc bất định** | SE, CI và mức tin cậy đã được gọi đúng tên chưa? | Kết luận quá chắc chắn từ một mẫu. |

**Một báo cáo tốt đưa cả ước lượng lẫn bối cảnh tạo mẫu**, không chỉ ghi “trung bình = 103”. Với ví dụ trên, phải nêu rằng 103 đến từ **100 người được chọn theo quy tắc nào**, có bao nhiêu số 0 hợp lệ, SE ước lượng ra sao và khoảng tin cậy chỉ có ý nghĩa dưới những giả định nào.

## 14. Bài tập vận dụng

Sử dụng **đúng tổng thể giả định 0/100/300 nghìn VND với xác suất 50%/25%/25% ở mục 3**, cùng mẫu 100 người ở mục 8 khi được nhắc đến. Hãy tự giải trước khi xem phần đối chiếu.

1. Tính \(E[X]\), \(E[X^2]\), phương sai và độ lệch chuẩn của chi tiêu một người. Chúng đo đặc điểm của **dữ liệu cá thể** hay **trung bình mẫu**?
2. Với mẫu gồm **hai người độc lập, rút có hoàn lại**, tính xác suất \(\bar X_2=50\), \(\bar X_2=150\) và \(\bar X_2=300\). Vì sao phân phối này không chuẩn?
3. Tính \(E[\bar X_2]\), \(\operatorname{Var}(\bar X_2)\) và \(SE(\bar X_2)\). So với \(\mu\), \(\sigma^2\), \(\sigma\).
4. Tính SE lý thuyết cho \(n=5,25,100\). Muốn SE của mẫu \(n=25\) giảm một nửa phải tăng n lên bao nhiêu dưới cùng giả định?
5. Với mẫu gồm **47 người chi 0**, **28 người chi 100**, **25 người chi 300** nghìn VND, tính trung bình mẫu và khoảng tin cậy chuẩn xấp xỉ 95% khi **biết** \(\sigma=\sqrt{15.000}\).
6. Giải thích tại sao “95% người dùng chi trong khoảng 79–127 nghìn VND” **không phải** diễn giải đúng của khoảng tin cậy cho trung bình.
7. Có bao nhiêu người **chi tiêu dương** trong mẫu 100 người? Tính tỷ lệ và SE ước lượng theo công thức Bernoulli. Nếu chỉ lấy mẫu người đã mua, tỷ lệ này có còn ước lượng cho toàn bộ người dùng không?
8. Với mục tiêu nửa độ rộng khoảng 95% khoảng **20 nghìn VND/người** và phương sai giả định 15.000, ước tính n tối thiểu theo công thức cỡ mẫu IID.
9. Một bộ dữ liệu có 10.000 giao dịch nhưng chỉ từ 500 khách, mỗi khách có thể có nhiều giao dịch. Vì sao không được mặc nhiên dùng `n=10000` để tính SE chi tiêu **trên mỗi khách**?
10. Nếu rút mẫu đơn giản **không hoàn lại** từ \(N=1.000\) người, \(n=200\), yếu tố hiệu chỉnh tổng thể hữu hạn theo định nghĩa phương sai mẫu số \(N\) xấp xỉ bao nhiêu?
11. Phân biệt **10.000 trung bình của các mẫu 100 người** và **một trung bình của mẫu 10.000 người**.
12. Nêu ba điều CLT **không bảo đảm** khi dữ liệu bị thiên lệch chọn mẫu hoặc có tự tương quan; đề xuất bước kiểm tra tiếp theo trước khi báo cáo KPI.

### Tự đối chiếu

1. \(\mu=100\) nghìn VND; \(E[X^2]=25.000\); \(\sigma^2=15.000\) \((\text{nghìn VND})^2\); \(\sigma\approx122{,}47\) nghìn VND. Đây là **tham số của biến cá thể**, không phải SE của trung bình mẫu.
2. \(P(\bar X_2=50)=2(0{,}5)(0{,}25)=0{,}25\). \(P(\bar X_2=150)=2(0{,}5)(0{,}25)=0{,}25\). \(P(\bar X_2=300)=0{,}25^2=0{,}0625\). Phân phối chỉ có **sáu giá trị rời rạc**, không thể là chuẩn liên tục.
3. \(E[\bar X_2]=100\); \(\operatorname{Var}(\bar X_2)=15.000/2=7.500\); \(SE=\sqrt{7.500}\approx86{,}60\), nhỏ hơn SD cá thể 122,47.
4. SE của \(n=5\): **54,77**; \(n=25\): **24,49**; \(n=100\): **12,25** nghìn VND/người. Cần tăng từ **25 lên 100** người (gấp bốn) để giảm SE một nửa.
5. Trung bình \( (47\cdot0+28\cdot100+25\cdot300)/100=\mathbf{103}\). Với sigma đã biết, SE \(\sqrt{150}\approx12{,}25\); khoảng chuẩn 95% xấp xỉ **[79,0; 127,0] nghìn VND/người**.
6. Khoảng này được dựng để ước lượng **trung bình cố định của tổng thể**, không mô tả 95% giá trị **từng người**. Theo suy luận tần suất, khoảng 95% là **mức bao phủ dài hạn của quy trình tạo khoảng**, không phải xác suất hậu nghiệm của một tham số cố định.
7. Có **28+25=53** người chi dương, tỷ lệ **53%**; SE ước lượng \(\sqrt{0{,}53\cdot0{,}47/100}\approx0{,}0499\) (4,99 điểm phần trăm). Chỉ lấy người đã mua sẽ **loại mọi số 0** và không đại diện cho tất cả người đủ điều kiện.
8. \(n\ge1{,}96^2(15.000)/20^2=144{,}06\), làm tròn lên **145** quan sát độc lập theo mô hình.
9. Chi tiêu người dùng có **khóa người**, không phải khóa giao dịch. Các giao dịch của cùng khách tương quan và có thể bị đếm nhiều lần khi tính mean/SE trên người. Cần tổng hợp về đúng người hoặc dùng SE theo đơn vị cụm/thiết kế thích hợp.
10. FPC \(\sqrt{(N-n)/(N-1)}=\sqrt{800/999}\approx\mathbf{0{,}895}\) với phương sai tổng thể hữu hạn có mẫu số \(N\). Không lẫn với biểu thức dùng \(S^2\) có mẫu số \(N-1\).
11. **10.000 trung bình mẫu** mô phỏng sự biến thiên của thống kê khi lặp lấy mẫu cỡ 100; **một trung bình của 10.000 người** chỉ cho **một ước lượng** với cỡ mẫu lớn, không trực tiếp tạo histogram của phân phối lấy mẫu.
12. CLT không khắc phục **thiên lệch bao phủ**, không bảo đảm quan sát **độc lập** và không tự sửa **dữ liệu thiếu/sai hoặc đuôi vô hạn phương sai**. Cần kiểm tra khung chọn mẫu, grain người dùng, tính đầy đủ, nguồn sai lệch, tương quan cụm/thời gian và phương pháp SE theo thiết kế.

## Ghi nhớ

**Sampling distribution là phân phối của một thống kê qua những lần lấy mẫu lặp lại, không phải phân phối của từng quan sát trong mẫu.** Với trung bình từ các lượt chọn IID có phương sai hữu hạn, \(E[\bar X]=\mu\), \(SE(\bar X)=\sigma/\sqrt n\), và CLT cho phép **xấp xỉ chuẩn** khi cỡ mẫu đủ phù hợp. Tăng cỡ mẫu làm trung bình ổn định hơn nhưng **không biến dữ liệu cá thể thành chuẩn, không xóa thiên lệch chọn mẫu và không tự tạo các quan sát độc lập**. Khi chuyển từ xác suất sang quyết định kinh doanh, luôn xác minh **tổng thể mục tiêu, phương pháp lấy mẫu, grain, độ đầy đủ, độ phụ thuộc, SE và cách diễn giải khoảng tin cậy** trước khi đưa ra khuyến nghị.
