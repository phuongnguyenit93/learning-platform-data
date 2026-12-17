# Phân biệt standard deviation với standard error

> **Điểm cần nhớ:** **Standard deviation (SD — độ lệch chuẩn)** mô tả mức độ phân tán của **các giá trị quan sát**; **standard error (SE — sai số chuẩn)** mô tả mức độ dao động của **một ước lượng** nếu lặp lại quy trình lấy mẫu. Với trung bình của những quan sát độc lập, cùng phân phối, `SE(\bar x)=s/\sqrt n` là ước lượng thông dụng; ngoài điều kiện đó, công thức phải được xem xét lại. **SD lớn không đồng nghĩa kết quả ước lượng kém chính xác**, và **SE nhỏ không bảo đảm dữ liệu không thiên lệch**.

Trong chương **Xác suất và lấy mẫu** của module **DATA_ANALYTICS**, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, rồi đưa ra khuyến nghị có căn cứ. SD và SE là hai đại lượng liên quan nhưng trả lời **hai câu hỏi khác nhau**: mức trải nghiệm khác nhau giữa người dùng, hay mức bất định khi suy từ một mẫu sang quần thể mục tiêu.

**Sau bài học, bạn có thể:**

1. Chọn SD, SE hoặc khoảng tin cậy (confidence interval — CI) theo câu hỏi kinh doanh.
2. Tính SD mẫu đúng mẫu số `n−1`; tính SE của trung bình theo `s/\sqrt n` khi giả định phù hợp.
3. Giải thích vì sao tăng số quan sát **độc lập** làm SE giảm, nhưng không nhất thiết làm SD giảm.
4. Phân biệt **SE của trung bình, SE của tỷ lệ, SE của chênh lệch** và SE khi dữ liệu ghép cặp hoặc phân cụm.
5. Dùng Python/pandas và R kiểm tra các kết quả bằng ví dụ số tự chứa.
6. Trình bày CI, giả định lấy mẫu và thiên lệch, không nhầm `mean ± SD`, `mean ± SE` với CI 95%.

## 1. Hai câu hỏi kinh doanh, hai thước đo

Giả sử một nền tảng cho thuê đo **thời gian xác nhận đặt chỗ** theo phút.

- **Câu hỏi A — Khách hàng trải nghiệm khác nhau đến mức nào?** Một số đặt chỗ mất 8 phút, một số mất 12 phút. Ta cần mô tả **phân bố thời gian giữa các đặt chỗ**: SD, trung vị, IQR hoặc các phân vị.
- **Câu hỏi B — Chúng ta ước lượng thời gian xác nhận trung bình của toàn bộ đặt chỗ chính xác tới đâu?** Ta chỉ quan sát một mẫu và muốn suy ra trung bình của **quần thể mục tiêu**. Ta cần **SE của trung bình**, rồi kết hợp phương pháp suy luận phù hợp để lập CI.
- **Câu hỏi C — Một đặt chỗ mới có thể mất bao lâu?** Ta cần **phân phối dự đoán cho một quan sát mới**, không phải chỉ dùng SE của trung bình. Khoảng dự đoán thường rộng hơn CI cho trung bình trong cùng mô hình.

Hai khái niệm đầu cần được phân biệt:

| | Standard deviation (SD) | Standard error (SE) |
|---|---|---|
| **Đại lượng mô tả** | Sự phân tán của **các quan sát** quanh một tâm, thường là trung bình. | Sự phân tán của **một thống kê/ước lượng** giữa các mẫu giả định được lấy lặp lại theo cùng thiết kế. |
| **Trả lời** | “Các đặt chỗ khác nhau bao nhiêu phút?” | “Ước lượng trung bình từ mẫu này bất định bao nhiêu?” |
| **Đơn vị** | Cùng đơn vị với dữ liệu, ví dụ **phút**. | Cùng đơn vị với **ước lượng**, ví dụ phút cho trung bình, hoặc đơn vị tỷ lệ cho tỷ lệ chuyển đổi. |
| **Phụ thuộc cỡ mẫu** | SD của phân phối nền không tự giảm khi tăng cỡ mẫu; SD mẫu dao động quanh đại lượng đó. | SE của trung bình IID thường giảm xấp xỉ theo `1/\sqrt n`. |
| **Công thức thường dùng** | `s=\sqrt{\sum(x_i-\bar x)^2/(n-1)}`. | `\widehat{SE}(\bar x)=s/\sqrt n` khi dữ liệu độc lập, cùng phân phối. |
| **Dùng để** | Mô tả độ khác biệt, phần đuôi, vận hành, chất lượng trải nghiệm. | Đánh giá độ chính xác của ước lượng, lập CI, kiểm định thống kê. |
| **Không nên diễn giải** | Không phải “sai số đo” của trung bình. | Không phải “độ lệch trải nghiệm của từng người” hoặc bằng chứng không có bias. |

**Phân biệt:** “Sai số chuẩn” **không phải** là mức độ nhập liệu sai, độ lệch giữa dự báo và dữ liệu, hay sai số đo của thiết bị. Nó là một đại lượng có định nghĩa thống kê gắn với **ước lượng và thiết kế lấy mẫu**.

## 2. Dữ liệu giả định: 10 đặt chỗ, đo theo phút

Bài dùng một bộ dữ liệu nhỏ **hoàn toàn giả định**. Mỗi hàng đại diện cho **một đặt chỗ duy nhất** đã được xác nhận; `duration_minutes` là thời gian từ mốc bắt đầu đến khi xác nhận, đã chuẩn hóa theo phút.

| booking_id | duration_minutes |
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

Dãy giá trị sau sắp xếp:

```text
8, 8, 9, 9, 10, 10, 11, 11, 12, 12
```

Để minh họa suy luận, **giả định** đây là **mẫu ngẫu nhiên độc lập** từ quần thể các đặt chỗ cùng phạm vi và cơ chế vận hành, trong một kỳ đo đã đủ dữ liệu. Đây là **giả định học tập**, không phải điều ta có thể chứng minh chỉ bằng mười giá trị; mẫu thực có thể chọn lọc theo thành phố, khách hoặc ngày.

**Hợp đồng phân tích trước khi tính:**

- **Grain:** một `booking_id`, không phải một dòng log trạng thái hay một lần cập nhật.
- **Kỳ đo:** các đặt chỗ có đủ cửa sổ theo dõi và cùng định nghĩa bắt đầu/kết thúc.
- **Đơn vị:** phút; không trộn giây và phút, không coi bản ghi thiếu là 0.
- **Đại lượng cần suy luận:** trung bình thời gian xác nhận của quần thể mục tiêu, ký hiệu `\mu`.
- **Độc lập:** trong bài giả định các đặt chỗ độc lập; nếu nhiều đặt chỗ thuộc cùng khách hoặc cùng chủ nhà, giả định này cần kiểm tra.
- **Phạm vi:** nếu dữ liệu chỉ gồm ca đã xác nhận, kết quả **không tự đại diện** cho ca bị hủy hoặc chưa hoàn tất.

## 3. Tính SD mẫu: mức phân tán của các đặt chỗ

### 3.1. Trung bình mẫu

Với `n=10` quan sát:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^n x_i
=\frac{100}{10}=\boxed{10\ \text{phút}}.
\]

Trung bình 10 phút mô tả trung tâm của **mẫu**. Muốn dùng nó để suy ra trung bình **quần thể**, cần giả định về quá trình chọn mẫu và tính đại diện.

### 3.2. SD mẫu

Công thức SD mẫu thông dụng:

\[
s=\sqrt{\frac{1}{n-1}\sum_{i=1}^n(x_i-\bar x)^2}.
\]

Bảng tính tay:

| Giá trị `x_i` | Số lần xuất hiện | `x_i−10` | `(x_i−10)^2` | Tổng bình phương có trọng số |
|---:|---:|---:|---:|---:|
| 8 | 2 | −2 | 4 | 8 |
| 9 | 2 | −1 | 1 | 2 |
| 10 | 2 | 0 | 0 | 0 |
| 11 | 2 | +1 | 1 | 2 |
| 12 | 2 | +2 | 4 | 8 |
| **Tổng** | **10** | | | **20** |

Suy ra:

\[
s^2=\frac{20}{10-1}=\frac{20}{9}\approx2{,}2222\ \text{phút}^2,
\]

\[
s=\sqrt{\frac{20}{9}}
\approx\boxed{1{,}491\ \text{phút}}.
\]

**Đọc kết quả:** Các thời lượng quan sát nằm phân tán quanh trung bình 10 phút, với SD mẫu khoảng 1,49 phút. SD được tính **trên chính các giá trị thời gian**, chứ không phải độ bất định của ước lượng trung bình.

### 3.3. Vì sao mẫu số là n−1?

Khi đã ước lượng `\bar x` từ chính mẫu, các độ lệch `x_i-\bar x` có tổng bằng 0 nên chỉ còn `n−1` bậc tự do. Với mẫu IID có phương sai hữu hạn, chia tổng bình phương cho `n−1` tạo **ước lượng không chệch của phương sai quần thể** `\sigma^2`.

**Chú ý:** Điều này **không** đồng nghĩa `s` là một ước lượng không chệch chính xác của `\sigma`, vì phép lấy căn bậc hai là phi tuyến.

Trong Python/NumPy:

- `pandas.Series.std()` mặc định dùng `ddof=1`.
- `numpy.std()` mặc định dùng `ddof=0`, nên với cùng dữ liệu **không ra cùng số** nếu chưa chỉ rõ.
- `ddof=0` chia cho `n`, mô tả SD kiểu quần thể thực nghiệm trên tập đã cho hoặc phương sai theo quy ước khác; nó **không phải** mặc định tốt cho ước lượng phương sai quần thể từ mẫu.
- Nếu dữ liệu là **toàn bộ quần thể hữu hạn cần mô tả**, việc dùng mẫu số `n` có thể phù hợp với SD của toàn bộ tập đó. Cần xác định estimand, không chỉ thuộc một quy tắc.

## 4. Tính SE của trung bình: sự bất định của ước lượng

Ta không chỉ hỏi “10 đặt chỗ này khác nhau bao nhiêu”, mà còn hỏi “nếu chọn **một mẫu 10 đặt chỗ khác** từ cùng quần thể theo cùng thiết kế, trung bình tính được có thể lệch bao nhiêu?”.

Gọi `\bar X` là trung bình mẫu **ngẫu nhiên**. Nếu `X_1,\dots,X_n` độc lập, cùng phân phối với kỳ vọng `\mu`, phương sai `\sigma^2` hữu hạn:

\[
\operatorname{Var}(\bar X)=\frac{\sigma^2}{n},
\qquad
\operatorname{SD}(\bar X)=\frac{\sigma}{\sqrt n}.
\]

**Standard error** của trung bình là SD của **phân phối lấy mẫu của trung bình**, và được ước lượng bằng:

\[
\widehat{\operatorname{SE}}(\bar x)=\frac{s}{\sqrt n}
=\frac{\sqrt{20/9}}{\sqrt{10}}
=\sqrt{\frac{2}{9}}
\approx\boxed{0{,}471\ \text{phút}}.
\]

Hai con số đến từ cùng dữ liệu nhưng có ý nghĩa khác nhau:

| Đại lượng | Giá trị | Ý nghĩa |
|---|---:|---|
| `n` | 10 đặt chỗ | Số đơn vị **độc lập được giả định** trong mẫu. |
| `\bar x` | 10,000 phút | Trung bình quan sát. |
| `s` (SD mẫu) | **1,491 phút** | Mức phân tán giữa **các đặt chỗ**. |
| `\widehat{SE}(\bar x)` | **0,471 phút** | Mức bất định lấy mẫu được ước lượng cho **trung bình** theo giả định IID. |

**Không có mâu thuẫn:** Một quần thể vẫn có sự khác biệt đáng kể giữa các đặt chỗ (SD) trong khi trung bình của nhiều đặt chỗ có thể được ước lượng tương đối chính xác (SE).

### 4.1. Không có “một SE duy nhất” cho toàn bộ bảng

SE luôn gắn với **một thống kê/ước lượng cụ thể**. Cùng một bảng giao dịch có thể có:

- `SE(\bar x)` cho **trung bình** thời gian xác nhận.
- `SE(\hat p)` cho **tỷ lệ** xác nhận.
- `SE(\hat p_T-\hat p_C)` cho **chênh lệch hai tỷ lệ**.
- `SE(\hat\beta)` cho **hệ số hồi quy**.
- SE của **trung vị** hoặc **phân vị cao**, cần phương pháp phù hợp chứ không lấy mặc định `s/\sqrt n`.

Vì vậy, trong báo cáo phải viết “**SE của ước lượng nào**”, không chỉ “SE dữ liệu = 0,47”.

## 5. Tăng cỡ mẫu làm gì với SD và SE?

Với phân phối/quần thể không đổi, phương sai hữu hạn và các quan sát **thực sự độc lập**, SD mẫu `s` thường dao động quanh cùng mức SD nền khi `n` tăng, trong khi:

\[
\widehat{SE}(\bar x)\approx\frac{s}{\sqrt n}.
\]

Nếu giữ SD **xấp xỉ 1,491 phút** như một giả định minh họa:

| Số đặt chỗ độc lập `n` | SD giả định | SE ước tính = SD/√n |
|---:|---:|---:|
| 10 | 1,491 phút | 0,471 phút |
| 40 | 1,491 phút | 0,236 phút |
| 160 | 1,491 phút | 0,118 phút |

Bảng này là **kịch bản lý thuyết khi SD giữ gần như không đổi**, **không phải** kết quả thực nghiệm từ 40 hoặc 160 đặt chỗ mới. Quan hệ quan trọng: muốn SE của trung bình giảm còn **một nửa**, cần khoảng **bốn lần** số quan sát độc lập, nếu các điều kiện khác giữ nguyên.

**Không tăng cỡ mẫu bằng cách sao chép dữ liệu.** Nếu sao chép mỗi giao dịch thành bốn dòng và coi là 40 quan sát độc lập, bạn sẽ làm SE trông nhỏ đi **mà không thu thêm thông tin**. Số dòng `DataFrame` không tự bằng số quan sát độc lập.

### 5.1. SE nhỏ không sửa được thiên lệch

Giả sử chỉ lấy mẫu các đặt chỗ xử lý bằng luồng tự động, loại hoàn toàn đặt chỗ cần xét duyệt thủ công. Khi thu 100.000 ca tự động, SE trung bình có thể rất nhỏ, nhưng ước lượng vẫn **không đại diện cho toàn bộ đặt chỗ**. Đây là **selection bias**/sai quần thể đích; tăng n không tự sửa.

Tương tự, nếu đồng hồ đo luôn chậm hơn thực tế 2 phút, SE nhỏ chỉ nói ước lượng ổn định quanh **mức bị lệch**, không khắc phục sai số hệ thống.

## 6. Mean ± SD, mean ± SE và khoảng tin cậy không giống nhau

Các cách trình bày sau dễ bị nhầm lẫn:

1. **`\bar x \pm s`**: trung bình ± **SD của các quan sát**. Đây là một mô tả độ phân tán, **không phải CI 95%** cho trung bình.
2. **`\bar x \pm SE`**: trung bình ± **một sai số chuẩn**. Đây cũng **không phải** công thức CI 95% nói chung.
3. **`\bar x \pm t_{1-\alpha/2,n-1}\times SE`**: CI hai phía cho **trung bình quần thể** trong mô hình t thích hợp khi phương sai quần thể chưa biết và các giả định áp dụng được.

### 6.1. Ví dụ CI 95% cho trung bình

Với `n=10`, `\bar x=10`, `s≈1,491`, `SE≈0,4714`, nếu giả định các quan sát IID từ một phân phối **chuẩn** (hoặc có cơ sở áp dụng suy luận t thích hợp):

\[
CI_{95\%}
=\bar x\pm t_{0.975,9}\frac{s}{\sqrt n}.
\]

Với `t_{0.975,9}\approx2{,}262`:

\[
CI_{95\%}\approx10\pm2{,}262(0{,}4714)
\approx10\pm1{,}07
\approx\boxed{[8{,}93;\ 11{,}07]\ \text{phút}}.
\]

### So sánh ba cách trình bày

| Cách ghi | Khoảng số minh họa | Ý nghĩa |
|---|---|---|
| Mean ± 1 SD | `10 ± 1,491` → [8,509; 11,491] phút | Mức phân tán đặc trưng **giữa các giá trị quan sát**, không phải CI. |
| Mean ± 1 SE | `10 ± 0,471` → [9,529; 10,471] phút | Khoảng ±1 sai số chuẩn của **ước lượng trung bình**, không phải CI 95%. |
| CI 95% theo t | `10 ± 1,07` → **[8,93; 11,07] phút** | Khoảng được xây theo quy trình suy luận có mức bao phủ danh nghĩa 95% **khi giả định phù hợp**. |

Nếu dùng phép `1,96 × SE` của chuẩn hóa z thay vì t cho mẫu nhỏ có `\sigma` chưa biết, khoảng sẽ hẹp hơn và không đúng với quy tắc suy luận t đang giả định. Không dùng mặc định “95% = hai SE” trong mọi mẫu, nhất là khi `n` nhỏ hoặc dữ liệu phụ thuộc/lệch mạnh.

### 6.2. CI 95% nên được diễn giải thế nào?

Trong cách nhìn **tần suất (frequentist)**: nếu lặp lại **quy trình lấy mẫu và dựng CI theo cùng phương pháp** nhiều lần dưới giả định đúng, **khoảng 95% số CI** dự kiến chứa tham số quần thể cố định `\mu`. Sau khi đã quan sát dữ liệu, `\mu` không phải một biến ngẫu nhiên trong mô hình tần suất, nên không diễn giải nguyên văn “xác suất `\mu` nằm trong khoảng vừa tính là 95%” theo nghĩa xác suất hậu nghiệm.

Quan trọng hơn, CI trên không bảo đảm **95% đặt chỗ cá nhân** mất từ 8,93 tới 11,07 phút. Nó tập trung vào **trung bình quần thể**, không phải phân phối từng đặt chỗ.

### 6.3. Khoảng dự đoán cho ca mới khác CI của trung bình

Trong mô hình chuẩn IID, khoảng dự đoán hai phía cho **một quan sát mới** có dạng:

\[
\bar x\pm t_{0.975,n-1}\,s\sqrt{1+\frac{1}{n}}.
\]

Nó thường **rộng hơn** CI của trung bình vì phải bao gồm **cả khác biệt giữa các cá thể** lẫn **bất định của trung bình**. Công thức này có giả định mô hình riêng, không phải bảo đảm SLA trong dữ liệu vận hành có phần đuôi lệch hoặc ngoại lệ.

## 7. Python: tính SD, SE và CI trên dữ liệu gốc

Đoạn mã dưới đây **tự chứa**, dùng Python với `pandas`, `NumPy` và `SciPy`. Cần giả định lấy mẫu đã nêu ở mục 2 để **diễn giải CI**, dù phép tính số học luôn tái lập được.

```python
import numpy as np
import pandas as pd
from scipy import stats

bookings = pd.DataFrame({
    "booking_id": [f"B{i:02d}" for i in range(1, 11)],
    "duration_minutes": [8, 9, 10, 11, 12, 8, 9, 10, 11, 12],
})

# Kiểm tra grain và chất lượng dữ liệu.
assert len(bookings) == 10
assert bookings["booking_id"].is_unique
assert bookings["booking_id"].notna().all()
assert bookings["duration_minutes"].notna().all()
assert (bookings["duration_minutes"] >= 0).all()

minutes = bookings["duration_minutes"]
n = len(minutes)
mean_min = minutes.mean()

# SD của MẪU: ddof=1, chia tổng bình phương cho n-1.
sd_sample = minutes.std(ddof=1)
se_mean = sd_sample / np.sqrt(n)

# So sánh với NumPy: phải chỉ rõ ddof, vì mặc định NumPy là 0.
sd_numpy_sample = np.std(minutes.to_numpy(dtype=float), ddof=1)
sd_numpy_ddof0 = np.std(minutes.to_numpy(dtype=float), ddof=0)

alpha = 0.05
t_critical = stats.t.ppf(1 - alpha / 2, df=n - 1)
ci_low = mean_min - t_critical * se_mean
ci_high = mean_min + t_critical * se_mean

assert np.isclose(mean_min, 10.0)
assert np.isclose(sd_sample ** 2, 20 / 9)
assert np.isclose(sd_sample, np.sqrt(20 / 9))
assert np.isclose(sd_numpy_sample, sd_sample)
assert np.isclose(sd_numpy_ddof0, np.sqrt(2.0))
assert np.isclose(se_mean, np.sqrt(2 / 9))
assert np.isclose(t_critical, 2.262157, atol=1e-5)
assert np.isclose(ci_low, 8.93, atol=0.01)
assert np.isclose(ci_high, 11.07, atol=0.01)

print(f"n = {n}")
print(f"Mean = {mean_min:.3f} phút")
print(f"Sample SD = {sd_sample:.3f} phút")
print(f"Estimated SE(mean) = {se_mean:.3f} phút")
print(f"95% t CI for mean = [{ci_low:.3f}, {ci_high:.3f}] phút")
```

**Điểm cần chú ý:**

- `sd_sample` và `se_mean` đều là **ước lượng từ mẫu**; `sd_sample` ước lượng độ phân tán cá thể, còn `se_mean` ước lượng độ phân tán giữa các **trung bình mẫu**.
- `ddof=1` được công bố để người đọc đối chiếu pandas với NumPy.
- `stats.t.ppf(0.975, df=9)` cung cấp hệ số t cho **CI hai phía 95%** với 9 bậc tự do.
- Các `assert` giúp đối chiếu bộ dữ liệu mẫu. **Kiểm thử số học không xác minh tính đại diện hoặc độc lập của dữ liệu thật.**
- Không bỏ các dòng thời gian xử lý lớn chỉ vì chúng làm `s` tăng; cần điều tra nguồn và đánh giá phần đuôi của trải nghiệm.

### 7.1. Có thể tính cùng kết quả bằng stats.sem()

`SciPy` có hàm `stats.sem()` cho sai số chuẩn của trung bình, mặc định với `ddof=1`:

```python
se_scipy = stats.sem(minutes.to_numpy(dtype=float), ddof=1)
assert np.isclose(se_scipy, se_mean)
```

Tên hàm thuận tiện **không thay thế giả định**: một mẫu có nhiều quan sát trùng/ghép cặp/chuỗi thời gian cần cách tính SE theo thiết kế chứ không dùng `stats.sem` mặc định rồi coi là đúng.

## 8. R: tính SD, SE và khoảng tin cậy

Cùng bộ dữ liệu, `sd()` trong R dùng mẫu số `n−1`. Hàm `t.test()` mặc định có thể tạo CI cho trung bình khi cung cấp một vector số:

```r
minutes <- c(8, 9, 10, 11, 12, 8, 9, 10, 11, 12)

n <- length(minutes)
mean_min <- mean(minutes)
sd_sample <- sd(minutes)
se_mean <- sd_sample / sqrt(n)
t_critical <- qt(0.975, df = n - 1)

ci_manual <- mean_min + c(-1, 1) * t_critical * se_mean
result_t <- t.test(minutes, conf.level = 0.95)

stopifnot(
  n == 10L,
  sum(minutes) == 100,
  isTRUE(all.equal(mean_min, 10)),
  isTRUE(all.equal(sd_sample^2, 20 / 9)),
  isTRUE(all.equal(se_mean, sqrt(2 / 9))),
  isTRUE(all.equal(
    unname(ci_manual),
    as.numeric(result_t$conf.int),
    tolerance = 1e-12
  ))
)

print(list(
  n = n,
  mean = mean_min,
  sd_sample = sd_sample,
  se_mean = se_mean,
  ci_95 = ci_manual
))
print(result_t)
```

`t.test(minutes)` kiểm định mặc định **H0: trung bình bằng 0** đồng thời cung cấp CI cho trung bình. Trong tình huống này, phần **CI** mới là nội dung đang minh họa; giá trị `p` khi so thời gian xử lý với 0 **không phải** câu hỏi kinh doanh có ích. Nếu cần kiểm định một mốc SLA 12 phút, phải định nghĩa trước **đối tượng, giả thuyết, kiểm định một/hai phía và điều kiện** phù hợp, thay vì đọc `p` mặc định.

R và Python có thể cho kết quả gần trùng nhau khi cùng dữ liệu, cùng định nghĩa SD và cùng phương pháp CI. Nếu không trùng, kiểm tra `ddof`, lựa chọn xử lý `NA`, kiểu số, trọng số và phương pháp t trước khi kết luận thư viện có lỗi.

## 9. Hình dung phân phối quan sát và phân phối lấy mẫu

**Phân phối quan sát** là hình ảnh của các thời lượng riêng lẻ: 8, 9, 10, 11, 12 phút. **Phân phối lấy mẫu của trung bình** là phân phối của những giá trị `\bar X` có thể nhận được nếu lấy nhiều mẫu **độc lập** cùng kích thước `n` từ cùng quần thể.

Hai phân phối này **không giống nhau**:

- Một đặt chỗ bất kỳ có độ phân tán gắn với `\sigma`.
- Trung bình của 10 đặt chỗ độc lập có độ phân tán gắn với `\sigma/\sqrt{10}`.
- Tăng kích thước mẫu lên 40 trong cùng điều kiện làm SD của **trung bình mẫu** nhỏ hơn, dù các thời lượng cá nhân không cần sát nhau hơn.

### Minh họa mô phỏng với giả định đã cho

Mã dưới đây minh họa **một quần thể mô hình giả định chuẩn**, có `\mu=10` và `\sigma=1,5`. Đây **không phải** cách chứng minh dữ liệu thực tuân theo chuẩn; chỉ cho thấy cơ chế toán học khi các giả định được đặt đúng.

```python
import numpy as np

rng = np.random.default_rng(2026)
replicates = 20_000

# Mỗi hàng là một mẫu IID mới từ cùng phân phối mô hình.
samples_n10 = rng.normal(
    loc=10.0, scale=1.5, size=(replicates, 10)
)
samples_n40 = rng.normal(
    loc=10.0, scale=1.5, size=(replicates, 40)
)

means_n10 = samples_n10.mean(axis=1)
means_n40 = samples_n40.mean(axis=1)

print("SD lý thuyết của một quan sát:", 1.5)
print("SE lý thuyết với n=10:", 1.5 / np.sqrt(10))
print("SE lý thuyết với n=40:", 1.5 / np.sqrt(40))
print("SD thực nghiệm của các mean khi n=10:",
      np.std(means_n10, ddof=1))
print("SD thực nghiệm của các mean khi n=40:",
      np.std(means_n40, ddof=1))
```

Kỳ vọng của ví dụ mô phỏng: độ phân tán các giá trị trung bình khi `n=40` khoảng **một nửa** so với khi `n=10`; **không** có yêu cầu mỗi lần chạy phải ra đúng giá trị lý thuyết vì ngẫu nhiên mô phỏng.

Điểm dễ nhầm: lặp ngẫu nhiên từ **một mô hình quần thể được chỉ định trước** có thể giúp kiểm tra cơ chế SE, nhưng nó **không thay thế chứng cứ** rằng mẫu đặt chỗ thực sự được lấy ngẫu nhiên và độc lập từ quần thể đó.

## 10. Sai số chuẩn của tỷ lệ chuyển đổi khác SD của thời gian

Một KPI nhị phân như `converted` (0 hoặc 1) cần công thức SE tương ứng.

Giả sử có một **bộ dữ liệu minh họa độc lập với mười thời lượng**: 200 người dùng đủ điều kiện được quan sát đủ cửa sổ, 50 người chuyển đổi. Đây là dữ liệu giả định, **không cộng gộp** với ví dụ đặt chỗ ở mục 2.

Tỷ lệ quan sát:

\[
\hat p=\frac{50}{200}=0{,}25=25\%.
\]

Nếu mỗi người cho một kết quả Bernoulli độc lập với xác suất chung `p`, SD lý thuyết của **kết quả 0/1 ở cấp người dùng** là:

\[
SD(Y)=\sqrt{p(1-p)}.
\]

Dùng `\hat p=0,25` làm giá trị thay thế:

\[
\widehat{SD}(Y)\approx\sqrt{0{,}25\times0{,}75}
\approx0{,}433.
\]

Đây là độ phân tán **của biến 0/1**, không phải “43,3 điểm phần trăm sai số” của tỷ lệ ước lượng.

SE của **tỷ lệ mẫu**:

\[
\widehat{SE}(\hat p)
\approx\sqrt{\frac{\hat p(1-\hat p)}{n}}
=\sqrt{\frac{0{,}25\times0{,}75}{200}}
\approx0{,}0306,
\]

tức khoảng **3,06 điểm phần trăm** trên thang tỷ lệ.

**Chú ý về SD mẫu Bernoulli:** Nếu tính `sd()` hay `std(ddof=1)` trực tiếp trên 200 giá trị 0/1, kết quả bằng `\sqrt{n\hat p(1-\hat p)/(n-1)}`, hơi khác 0,433 do hiệu chỉnh mẫu số. Hai công thức không mâu thuẫn: một bên là giá trị thay thế cho SD quần thể Bernoulli, một bên là SD mẫu theo `n−1`.

### 10.1. Vì sao không luôn dùng p ± 1,96 SE?

Xấp xỉ chuẩn `\hat p\pm1{,}96\widehat{SE}(\hat p)` cho ví dụ ra khoảng gần `25\%\pm6\%`, tức xấp xỉ **19% đến 31%**. Đây là **khoảng Wald** minh họa và có thể có độ bao phủ kém, đặc biệt khi `n` nhỏ hoặc tỷ lệ gần 0/1.

Khi báo CI cho tỷ lệ nhị phân, cân nhắc **Wilson score interval**, các phương pháp chính xác hoặc lựa chọn đã định trước phù hợp thiết kế. Không dùng SE của trung bình thời gian để tính bất định của tỷ lệ chuyển đổi.

Ví dụ tính SE riêng với Python và R:

```python
import math

n_users = 200
converted_users = 50
p_hat = converted_users / n_users
se_prop = math.sqrt(p_hat * (1 - p_hat) / n_users)

assert math.isclose(p_hat, 0.25)
assert math.isclose(se_prop, 0.0306186218, rel_tol=1e-7)
print("Tỷ lệ:", p_hat)
print("SE của tỷ lệ:", se_prop)
```

```r
n_users <- 200L
converted_users <- 50L
p_hat <- converted_users / n_users
se_prop <- sqrt(p_hat * (1 - p_hat) / n_users)

stopifnot(isTRUE(all.equal(p_hat, 0.25)))
print(se_prop)

# CI score cho tỷ lệ: không mặc định đồng nhất với Wald CI.
print(prop.test(
  x = converted_users,
  n = n_users,
  correct = FALSE
)$conf.int)
```

## 11. SE của chênh lệch hai nhóm trong phân tích thử nghiệm

Trong một thử nghiệm A/B, thường không chỉ quan tâm từng tỷ lệ mà muốn ước lượng **chênh lệch**.

Ví dụ **giả định độc lập** với hai bộ dữ liệu trước:

| Nhóm | Chuyển đổi | Tổng người | Tỷ lệ |
|---|---:|---:|---:|
| Control | 20 | 100 | 20% |
| Treatment | 30 | 100 | 30% |

Hiệu ứng quan sát trên thang tỷ lệ:

\[
\widehat{\Delta}=\hat p_T-\hat p_C
=0{,}30-0{,}20=0{,}10,
\]

tức **+10 điểm phần trăm**.

Nếu hai nhóm gồm những người độc lập, có phân bổ và quy trình quan sát thích hợp, ước lượng SE **không gộp** cho chênh lệch hai tỷ lệ thường là:

\[
\widehat{SE}(\widehat{\Delta})
=\sqrt{\frac{\hat p_T(1-\hat p_T)}{n_T}
+\frac{\hat p_C(1-\hat p_C)}{n_C}}.
\]

Thay số:

\[
\widehat{SE}(\widehat{\Delta})
=\sqrt{\frac{0{,}3(0{,}7)}{100}
+\frac{0{,}2(0{,}8)}{100}}
=\sqrt{0{,}0037}\approx0{,}0608.
\]

Đây là **6,08 điểm phần trăm** độ bất định xấp xỉ của **chênh lệch**, không phải SD của nhóm treatment hoặc control.

Một khoảng Wald chuẩn xấp xỉ hai phía:

\[
0{,}10\pm1{,}96(0{,}0608)
\approx[-0{,}019;\ 0{,}219],
\]

tức khoảng **−1,9 đến +21,9 điểm phần trăm**, **bao gồm 0**. Với dữ liệu và phương pháp này, chưa đủ bằng chứng để khẳng định tỷ lệ treatment cao hơn control ở mức 5% bằng phép kiểm tra hai phía tương ứng; **không** chứng minh hai nhóm bằng nhau.

**Hai lưu ý quan trọng:**

- SE dùng để dựng CI cho chênh lệch hai tỷ lệ **không gộp** có thể khác SE **gộp theo giả thuyết `H_0:p_T=p_C`** trong một kiểm định z tỷ lệ. Không hoán đổi hai công thức mà không giải thích mục đích.
- Hai nhóm **không độc lập** (cùng khách được đo hai lần, phân nhóm theo cửa hàng/chủ nhà, người dùng ảnh hưởng lẫn nhau) cần thiết kế phương sai và kiểm định khác. Việc có 100 dòng mỗi nhóm không đủ để khẳng định 100 đơn vị độc lập.

### 11.1. SE của chênh lệch trung bình khi độc lập

Với hai mẫu trung bình độc lập, công thức ước lượng quen thuộc dưới dạng Welch:

\[
\widehat{SE}(\bar X_T-\bar X_C)
=\sqrt{\frac{s_T^2}{n_T}+\frac{s_C^2}{n_C}}.
\]

SE của chênh lệch không phải `SE_T-SE_C`, cũng không bằng trung bình cộng của hai SE. Các điều kiện và bậc tự do của Welch t-test phải được tính phù hợp, nhất là khi cỡ mẫu nhỏ hoặc phương sai hai nhóm khác nhau.

### 11.2. Nếu cùng người được đo trước–sau

Với các cặp đo đúng cùng người/đơn vị, trước tiên tính **hiệu số trong cặp**:

\[
D_i=Y_{i,\text{sau}}-Y_{i,\text{trước}},
\qquad
\widehat{SE}(\bar D)=\frac{s_D}{\sqrt{n_{\text{cặp}}}}.
\]

Phương sai của hiệu số phụ thuộc cả phương sai hai thời điểm và **hiệp phương sai trong từng cặp**; không dùng công thức cho **hai mẫu độc lập** nếu dữ liệu ghép cặp.

Ví dụ R:

```r
before <- c(12, 14, 13, 15)
after  <- c(10, 13, 11, 14)

differences <- after - before
se_paired <- sd(differences) / sqrt(length(differences))

stopifnot(length(differences) == 4L)
print(se_paired)
print(t.test(after, before, paired = TRUE))
```

Đây là **bộ số minh họa độc lập** để làm rõ paired SE; không gộp nó vào dữ liệu 10 đặt chỗ hoặc các tỷ lệ chuyển đổi bên trên. So sánh trước–sau cũng **không tự chứng minh nhân quả**, vì có thể chịu ảnh hưởng mùa vụ hoặc thay đổi đồng thời.

## 12. Khi nào s/√n không còn đúng?

Công thức quen thuộc `s/\sqrt n` dựa trên cấu trúc phương sai của **trung bình IID**. Dữ liệu phân tích thực tế thường có sự phụ thuộc hoặc trọng số, nên SE phải phản ánh **thiết kế lấy mẫu và cách tạo ước lượng**.

### 12.1. Một khách có nhiều giao dịch: dữ liệu theo cụm

Nếu lấy 1.000 dòng sự kiện nhưng chỉ có 100 khách và hành vi trong cùng khách tương quan, **1.000 sự kiện không tương đương 1.000 khách độc lập**.

Một công thức minh họa cho **design effect** khi các cụm có cùng kích thước `m` và tương quan nội cụm `\rho`:

\[
DEFF\approx1+(m-1)\rho.
\]

Ví dụ nếu `m=10` và `\rho=0,20`:

\[
DEFF\approx1+9\times0{,}20=2{,}8.
\]

Trong tình huống mô hình hóa đơn giản này, phương sai của trung bình có thể lớn gấp khoảng **2,8 lần** phương sai dự kiến nếu giả định mọi dòng độc lập; SE tăng theo hệ số `\sqrt{2,8}\approx1,67`. **Đây chỉ là minh họa**, không phải hệ số có thể áp cho mọi dữ liệu phân cụm.

Cần xác định đơn vị phân bổ/đơn vị độc lập, rồi dùng **cluster-robust standard error**, mô hình phân cấp, hoặc **bootstrap theo cụm** khi phương pháp phù hợp. Với số cụm ít, các xấp xỉ cluster-robust thông thường cũng có thể kém tin cậy và cần hiệu chỉnh chuyên biệt.

### 12.2. Dữ liệu theo thời gian

Ngày hôm nay thường có liên hệ với ngày hôm qua. Nếu tính trung bình KPI mỗi ngày trên chuỗi có tự tương quan rồi coi các ngày là IID, `s/\sqrt n` có thể đánh giá thấp hoặc khác sai số thật.

Các lựa chọn như SE vững với tự tương quan theo thời gian (chẳng hạn HAC/Newey–West trong mô hình phù hợp), block bootstrap hoặc mô hình chuỗi thời gian cần được đánh giá theo cấu trúc dữ liệu. Đừng mặc định mọi cách đều sửa được seasonality, thay đổi định nghĩa KPI hay dữ liệu đến muộn.

### 12.3. Lấy mẫu không hoàn lại từ quần thể hữu hạn

Nếu rút `n` đơn vị bằng **lấy mẫu ngẫu nhiên đơn giản không hoàn lại** từ quần thể hữu hạn có `N` đơn vị, SE có thể cần **finite population correction (FPC)**.

Với `S^2` là phương sai quần thể hữu hạn dùng mẫu số `N−1`, phương sai chính xác của trung bình mẫu là:

\[
\operatorname{Var}(\bar X)=\frac{S^2}{n}\left(1-\frac nN\right).
\]

Khi dùng `s^2` ước lượng `S^2`, dạng SE ước lượng tương ứng:

\[
\widehat{SE}(\bar x)
=\frac{s}{\sqrt n}\sqrt{1-\frac nN}.
\]

**Phân biệt quy ước:** Nếu định nghĩa phương sai quần thể bằng mẫu số `N` thay vì `N−1`, biểu thức FPC và hệ số hữu hạn có thể được viết khác nhưng phải đồng nhất với định nghĩa phương sai được dùng. Không lấy tùy tiện `\sqrt{(N-n)/(N-1)}` rồi ghép với công thức vốn dùng `s^2` mẫu số `n−1` mà không kiểm tra quy ước.

Khi `n=N` và ta quan sát toàn bộ quần thể hữu hạn một cách hoàn chỉnh, **không còn bất định do lấy mẫu ngẫu nhiên đơn giản** cho chính trung bình quần thể hữu hạn đó; tuy vậy vẫn có thể có lỗi đo, dữ liệu thiếu hoặc câu hỏi suy luận sang một quần thể/quy trình rộng hơn.

### 12.4. Mẫu trọng số và xác suất chọn khác nhau

Khảo sát có tầng, cụm, trọng số phản hồi hoặc xác suất chọn khác nhau cần SE theo **thiết kế khảo sát** (design-based), phương pháp tuyến tính hóa hoặc replicate weights phù hợp. Thay `n` bằng số dòng rồi dùng `s/\sqrt n` có thể sai cả ước lượng trung bình lẫn SE.

Cũng không có một `n_{\text{effective}}` duy nhất đúng cho mọi ước lượng. Các công thức “effective sample size” phản ánh những giả định khác nhau và không thay thế phân tích thiết kế.

## 13. Outlier, dữ liệu lệch và phân phối không chuẩn

SD mẫu nhạy với điểm cực trị vì nó bình phương khoảng cách đến trung bình; SE trung bình `s/\sqrt n` cũng tăng khi `s` tăng. Điều này **không có nghĩa chỉ số SE bị “sai”**: một sự cố kéo dài thật sự có thể làm trung bình quần thể và độ bất định của nó thay đổi.

Nếu phần lớn đơn chỉ mất 8–12 phút nhưng một số ít kéo dài hàng giờ:

- **Mean + SD** cho biết mức trung tâm và độ phân tán có tính đến đuôi.
- **Median, IQR, MAD** mô tả trải nghiệm điển hình và độ phân tán bền vững hơn trước một số cực trị.
- **P90/P95 hoặc tỷ lệ vượt SLA** cho biết trải nghiệm đuôi, nhưng cũng cần đủ mẫu.
- **SE của median/percentile** phải được ước lượng riêng bằng lý thuyết thích hợp, bootstrap theo đơn vị độc lập hoặc phương pháp khác. **Không** lấy `SD/\sqrt n` của thời lượng rồi gắn nhãn “SE của median”.
- Nếu dữ liệu bị **right-censoring** (nhiều ca chưa hoàn tất), chỉ tính SD/SE trên ca đã hoàn tất có thể gây thiên lệch; cần xác định lại quần thể và cách xử lý thời gian chưa hoàn tất.

Với mẫu `n=10` ở bài này, CI t minh họa phù hợp nhất khi các giả định về mẫu và dạng phân phối được làm rõ. Trong dữ liệu lệch mạnh, có phụ thuộc hoặc ngoại lệ nhiều, cần cân nhắc phương pháp suy luận khác và báo giới hạn thay vì giả định t luôn có độ bao phủ đúng.

## 14. Sai lầm thường gặp khi báo cáo SD, SE và CI

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Gọi SD là “sai số của trung bình” | SD là phân tán giữa **các quan sát**, không phải sampling uncertainty của trung bình. | Ghi rõ “SD giữa đặt chỗ” và “SE của mean”. |
| Gọi `mean ± SE` là CI 95% | Một SE không tương đương hệ số t/z cho CI 95%. | Nêu phương pháp, hệ số tới hạn, bậc tự do và CI. |
| Gọi `mean ± SD` là khoảng chứa 95% khách | Không đúng cho mọi phân phối; SD không tự định nghĩa khoảng phủ 95%. | Sử dụng phân vị thực nghiệm/khoảng dự đoán theo mục tiêu. |
| Nhân số dòng bằng sao chép hoặc join một-nhiều | SE bị giảm giả vì các dòng không phải quan sát độc lập mới. | Kiểm tra grain, ID duy nhất, số đơn vị độc lập. |
| Dùng SE rất nhỏ để tuyên bố không thiên lệch | SE phản ánh biến thiên lấy mẫu, không đo selection/measurement bias. | Kiểm tra thiết kế lấy mẫu, nguồn và độ phủ. |
| Chia SD cho √n nhưng n là số phiên của cùng người | Bỏ qua phụ thuộc trong cụm, thường khiến bất định bị đánh giá sai. | Dùng thiết kế cluster/paired phù hợp. |
| Dùng `np.std()` rồi so với `pd.Series.std()` mà không đặt `ddof` | Hai hàm có mẫu số mặc định khác nhau. | Ghi `ddof=1` hoặc `ddof=0` có chủ đích. |
| Dùng SE trung bình cho tỷ lệ hoặc trung vị | SE gắn với **ước lượng** chứ không chỉ dataset. | Chọn công thức/phương pháp đúng với estimand. |
| Kết luận `p > 0,05` chứng minh hai nhóm bằng nhau | Có thể thiếu lực kiểm định hoặc CI còn rộng. | Đọc CI và ngưỡng kinh doanh; dùng thiết kế tương đương khi thật sự cần. |
| Đếm các ngày liên tiếp là IID | Có tự tương quan, mùa vụ và thay đổi chính sách theo thời gian. | Kiểm tra chuỗi thời gian, dùng cách tính SE theo thiết kế. |
| Chỉ lấy ca hoàn tất để suy về mọi yêu cầu | Selection bias và ca chưa hoàn tất bị bỏ. | Xác định quần thể mục tiêu, theo dõi censoring/attrition. |
| Đơn vị tiền/thời gian lẫn lộn | SD và SE cũng bị nhân chia sai theo đơn vị. | Chốt kiểu dữ liệu, đơn vị và tỷ giá nếu có. |
| Báo mỗi CI mà không báo mean, SD, n | Người đọc không biết mức trải nghiệm cá thể hoặc cỡ mẫu. | Báo cả **n, mean, SD, SE/CI và định nghĩa** khi phù hợp. |

## 15. Cách lựa chọn chỉ số cho từng quyết định

| Mục tiêu kinh doanh | Chỉ số ưu tiên | Cần bổ sung |
|---|---|---|
| Mô tả độ phân tán thời gian xử lý giữa các đặt chỗ | **SD**, IQR, histogram/boxplot | Mean/median, số ca và phần đuôi. |
| Ước lượng **trung bình quần thể** từ mẫu | Mean + **SE(mean)** và **CI** | Phương pháp lấy mẫu, độ độc lập, độ đại diện. |
| So sánh tác động A/B lên tỷ lệ chuyển đổi | Chênh lệch tỷ lệ + **SE của chênh lệch**, CI | Ngẫu nhiên hóa, đơn vị phân bổ, guardrail, kiểm tra dữ liệu. |
| Đo trải nghiệm chậm của khách hàng | P90/P95, tỷ lệ vượt SLA | Số lượng quan sát, uncertainty của phân vị, ca chưa hoàn tất. |
| Dự toán tổng thời gian xử lý | Tổng thời gian và mean thật | Phần đuôi, cơ cấu loại đơn, tăng trưởng lưu lượng. |
| Đánh giá tỷ lệ chuyển đổi toàn quần thể | Tỷ lệ + SE/CI theo thiết kế | Mẫu số người đủ điều kiện, khách lặp lại, missing outcome. |
| Báo cáo toàn bộ dữ liệu của một kỳ đã hoàn chỉnh | SD để mô tả chính quần thể đã quan sát, nếu phù hợp | Không tự áp SE lấy mẫu nếu không lấy mẫu; kiểm tra lỗi đo và thiếu dữ liệu. |

**Nguyên tắc thực hành:** Đừng chọn SE vì nó nhỏ hơn SD và giúp kết quả trông “ổn định”; đừng chọn SD vì nó lớn hơn và làm báo cáo “thận trọng” hơn. Mỗi chỉ số có chức năng khác nhau.

## 16. Quy trình từ dữ liệu tới khuyến nghị có căn cứ

```mermaid
flowchart TD
    A["Câu hỏi và quyết định kinh doanh"] --> B["Chốt estimand, quần thể, grain và kỳ đo"]
    B --> C["Kiểm tra dữ liệu: ID, thiếu, đơn vị, thiên lệch"]
    C --> D{"Cần mô tả cá thể hay suy ra tham số?"}
    D -->|Mô tả độ phân tán| E["Tính SD, median, IQR, phân vị"]
    D -->|Ước lượng trung bình / tỷ lệ| F["Chọn SE đúng với thống kê và thiết kế"]
    F --> G["Kiểm tra IID, phân cụm, trọng số, thời gian"]
    G --> H["Lập CI/kiểm định với giả định phù hợp"]
    E --> I["Báo mức trải nghiệm và rủi ro đuôi"]
    H --> J["Báo hiệu ứng, CI, cỡ mẫu và giới hạn"]
    I --> K["Đề xuất hành động và theo dõi"]
    J --> K
```

**Checklist giao báo cáo phân tích:**

1. **Đơn vị và phạm vi:** mỗi dòng là đặt chỗ, người dùng, phiên hay ngày? Có bản ghi trùng, ca chưa hoàn tất hoặc phân khúc thiếu không?
2. **Mục tiêu:** mô tả phân phối của từng đơn vị, hay ước lượng tham số quần thể, chênh lệch hai nhóm hoặc dự đoán ca mới?
3. **Thống kê:** báo rõ mean, SD, median hoặc phân vị; nếu dùng SE, ghi “SE của estimand nào”.
4. **Thiết kế:** mẫu ngẫu nhiên hay tự chọn? Quan sát độc lập, ghép cặp, phân cụm, có trọng số hoặc có tự tương quan không?
5. **Công thức:** `ddof`, SE, t/z/CI hoặc bootstrap/thiết kế mẫu nào được sử dụng?
6. **Đối soát:** số dòng = số đơn vị đúng grain? Tổng và mẫu số có thống nhất giữa nhóm/kỳ không?
7. **Giới hạn:** sai số lấy mẫu, thiên lệch chọn mẫu, lỗi đo, dữ liệu đến muộn, giả định phân phối và uncertainty từ mô hình?
8. **Quyết định:** mức khác biệt có quan trọng về tiền, trải nghiệm hoặc SLA không? Có cần lấy thêm mẫu/thử nghiệm/điều tra dữ liệu trước khi triển khai?

### Mẫu đoạn báo cáo cho người quản lý

> “Trong **10 đặt chỗ giả định**, thời gian xác nhận trung bình là **10,0 phút**, với **SD mẫu 1,49 phút** mô tả sự khác nhau giữa các đặt chỗ. Nếu xem đây là mẫu IID đại diện và dùng suy luận t phù hợp, **SE ước lượng cho trung bình là 0,47 phút**; CI 95% xấp xỉ **8,93–11,07 phút**. Khoảng đó phản ánh độ bất định của **trung bình quần thể**, không phải khoảng thời gian của 95% khách. Trước khi dùng con số làm căn cứ điều chỉnh SLA, cần kiểm tra tính đại diện, các ca chưa hoàn tất và phần đuôi trải nghiệm.”

Đoạn báo cáo tách rõ **đặc điểm dữ liệu**, **suy luận có điều kiện** và **việc cần kiểm tra thêm**, tránh biến SE thành thước đo chất lượng trải nghiệm.

## 17. Bài tập tự kiểm tra

Hãy dùng dãy **10 thời gian xác nhận** ở mục 2, trừ khi câu hỏi nêu rõ một bộ số giả định khác. Tự tính trước khi mở gợi ý.

**Bài 1 — Tách hai mục tiêu.** Nếu muốn mô tả thời gian xác nhận giữa các đặt chỗ, dùng SD hay SE? Nếu muốn biết độ chính xác của **trung bình quần thể** từ một mẫu, dùng đại lượng nào?

**Bài 2 — Tính SD mẫu.** Cho dãy `8, 9, 10, 11, 12, 8, 9, 10, 11, 12`. Tính `n`, `\bar x`, tổng bình phương độ lệch và SD mẫu với `n−1`.

**Bài 3 — Tính SE của mean.** Dùng kết quả bài 2 tính `\widehat{SE}(\bar x)`. Vì sao giá trị đó nhỏ hơn SD?

**Bài 4 — Tăng cỡ mẫu.** Giả sử SD nền và điều kiện độc lập giữ gần như không đổi, SE của mean sẽ thay đổi theo tỷ lệ nào nếu n từ 10 tăng lên 40? Nếu chỉ sao chép 10 dòng bốn lần thì có thể áp dụng tỷ lệ đó không?

**Bài 5 — CI 95%.** Với `n=10`, mean = 10, SE ≈ 0,4714 và `t_{0.975,9}≈2,262`, tính CI t 95% cho trung bình. Giải thích vì sao đây không phải khoảng của 95% đặt chỗ riêng lẻ.

**Bài 6 — Chọn đúng ddof.** `np.std(x)` và `pd.Series(x).std()` dùng mẫu số nào theo mặc định? Khi muốn SD mẫu theo `n−1` trong NumPy, phải truyền tham số nào?

**Bài 7 — SE của tỷ lệ.** Có 50/200 người chuyển đổi. Tính `\hat p` và SE xấp xỉ của tỷ lệ. Vì sao không dùng SD thời gian 1,491 phút để tính SE này?

**Bài 8 — Hai nhóm A/B.** Control có 20/100 người chuyển đổi, treatment có 30/100. Tính chênh lệch tỷ lệ và SE xấp xỉ không gộp của chênh lệch. Nếu CI xấp xỉ chứa 0, kết luận nào là không hợp lệ?

**Bài 9 — Tương quan trong cùng khách.** Có 1.000 sự kiện từ 100 khách, mỗi khách tạo trung bình 10 sự kiện. Vì sao lấy `n=1000` vào `s/\sqrt n` có thể làm SE bị đánh giá thấp?

**Bài 10 — Mẫu bị chọn lọc.** Nhóm phân tích thu 10.000 đặt chỗ từ luồng tự động nhưng báo kết quả cho **mọi luồng xử lý**. SE rất nhỏ có giải quyết vấn đề gì? Vấn đề nào vẫn còn?

**Bài 11 — Mẫu hữu hạn.** Một cuộc khảo sát lấy mẫu ngẫu nhiên đơn giản không hoàn lại `n=80` trong quần thể có `N=100` đơn vị. Theo quy ước `S^2` chia `N−1`, FPC của SE trung bình là gì và vì sao nó có tác dụng?

**Bài 12 — Báo cáo ngắn.** Viết hai câu phân biệt “SD = 1,491 phút” và “SE(mean) = 0,471 phút”, kèm một giả định cần xác minh trước khi báo CI.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **Bài 1:** Mô tả khác biệt **giữa đặt chỗ** → **SD**; độ bất định ước lượng **trung bình quần thể** → **SE(mean)** và CI theo phương pháp phù hợp.
- **Bài 2:** `n=10`, `\bar x=10`, tổng bình phương độ lệch = **20**; `s=\sqrt{20/9}\approx1,491` phút.
- **Bài 3:** `SE=s/\sqrt{10}=\sqrt{2/9}\approx0,471` phút. Trung bình của nhiều đơn vị độc lập dao động ít hơn mỗi giá trị cá thể.
- **Bài 4:** Khi n gấp bốn và SD gần không đổi, `SE` giảm còn **1/2**. Sao chép dữ liệu không tạo thêm quan sát độc lập, nên **không** có cơ sở giảm SE.
- **Bài 5:** `10±2,262×0,4714≈10±1,07`, CI khoảng **[8,93; 11,07] phút**. Nó hướng tới trung bình quần thể, không phải phân bố cá thể.
- **Bài 6:** NumPy mặc định `ddof=0`, pandas `Series.std()` mặc định `ddof=1`. Muốn SD mẫu trong NumPy: `np.std(x, ddof=1)`.
- **Bài 7:** `\hat p=0,25` và `SE(\hat p)\approx\sqrt{0,25×0,75/200}=0,0306`, tức **3,06 điểm phần trăm**. Thời gian (phút) khác đơn vị và khác estimand với tỷ lệ (0–1).
- **Bài 8:** `\widehat\Delta=0,10=10 điểm phần trăm`; `SE\approx\sqrt{0,21/100+0,16/100}=\sqrt{0,0037}\approx0,0608`. CI Wald 95% khoảng **[−1,9; +21,9] điểm phần trăm**; không được khẳng định treatment chắc chắn tốt hơn hay hai nhóm bằng nhau.
- **Bài 9:** Các sự kiện của cùng khách có thể tương quan; số đơn vị độc lập hiệu dụng thấp hơn số dòng. Cần kiểm tra thiết kế và tính SE theo cụm/đơn vị ngẫu nhiên hóa.
- **Bài 10:** SE nhỏ có thể nói trung bình của **luồng tự động** được ước lượng ổn định theo giả định; vẫn còn **thiên lệch chọn mẫu** nếu suy ra mọi loại đặt chỗ, và không tự sửa lỗi đo.
- **Bài 11:** FPC trên SE là `\sqrt{1-n/N}=\sqrt{0,2}\approx0,447` khi dùng phương sai quần thể theo `N−1` trong công thức tương ứng. Lấy phần lớn quần thể mà không hoàn lại làm giảm bất định lấy mẫu cho trung bình hữu hạn; không dùng FPC này cho mẫu tự chọn.
- **Bài 12:** Ví dụ: “SD mẫu 1,491 phút mô tả mức phân tán **thời gian giữa các đặt chỗ**. SE(mean) 0,471 phút ước lượng mức bất định của **trung bình mẫu**; CI suy ra cần giả định mẫu đại diện, có đơn vị độc lập và phương pháp phù hợp.”

</details>

## Ghi nhớ

- **SD của dữ liệu** trả lời “các quan sát khác nhau bao nhiêu”; **SE của ước lượng** trả lời “ước lượng từ mẫu dao động bao nhiêu nếu lấy mẫu lặp”.
- Với trung bình IID, `\widehat{SE}(\bar x)=s/\sqrt n`. Tăng **số quan sát độc lập** thường giảm SE, không tự giảm SD hoặc khắc phục bias.
- **Mean ± SD**, **mean ± SE** và **CI 95%** là ba khái niệm khác nhau; CI phải gắn với phương pháp và giả định thống kê.
- Mỗi estimand có SE riêng: mean, tỷ lệ, chênh lệch, hồi quy, trung vị, phân vị. Không áp công thức SE của trung bình cho mọi KPI.
- Với dữ liệu ghép cặp, phân cụm, chuỗi thời gian, có trọng số hoặc lấy mẫu hữu hạn, **tính SE theo thiết kế** thay vì chỉ chia cho `\sqrt{\text{số dòng}}`.
- Kết luận kinh doanh cần báo **n, đơn vị, trung bình, SD, SE/CI, chất lượng dữ liệu, tính đại diện và độ bất định**, đồng thời phân biệt **độ chính xác của ước lượng** với **mức đa dạng trải nghiệm của khách hàng**.

