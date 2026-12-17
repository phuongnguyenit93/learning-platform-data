# Mô phỏng quá trình lấy mẫu để hiểu biến thiên thống kê

## Mục tiêu học tập

Trong chương **Xác suất và lấy mẫu** của module **DATA_ANALYTICS**, một con số trên dashboard thường được tính từ **một mẫu** chứ không phải từ mọi người dùng trong quần thể quan tâm. Nếu chọn một mẫu khác, tỷ lệ chuyển đổi, phí trung bình hoặc tỷ lệ hoàn tiền có thể thay đổi dù hoạt động kinh doanh cơ bản không đổi. Sự thay đổi do chọn mẫu là **biến thiên lấy mẫu** (*sampling variability*).

Mô phỏng cho phép lặp lại quá trình chọn mẫu hàng trăm hoặc hàng nghìn lần trên một quần thể giả lập đã biết. Nhờ vậy, người phân tích có thể quan sát trực tiếp **phân phối của ước lượng**, hiểu **sai số chuẩn (standard error)**, đánh giá ảnh hưởng của **cỡ mẫu**, **thiết kế lấy mẫu**, **thiên lệch chọn mẫu** và **khoảng tin cậy** trước khi dùng Python hoặc R để phân tích, kiểm định giả thuyết, phân khúc hay dự báo.

Sau bài học, bạn có thể:

1. Phân biệt **quần thể**, **khung lấy mẫu**, **mẫu quan sát**, **tham số quần thể**, **ước lượng** và **phân phối lấy mẫu**.
2. Xây một mô phỏng **lấy mẫu ngẫu nhiên đơn giản không hoàn lại (SRSWOR)** có hạt giống ngẫu nhiên để có thể tái lập.
3. Giải thích vì sao các ước lượng khác nhau giữa các lần lấy mẫu, và phân biệt **độ lệch chuẩn của dữ liệu cá thể** với **sai số chuẩn của ước lượng**.
4. So sánh tác động của **n = 25, 100, 400**, xác định khi nào dùng **hiệu chỉnh quần thể hữu hạn (FPC)**.
5. Mô phỏng **lấy mẫu phân tầng**, hiểu cách dùng **trọng số quần thể**, phát hiện trường hợp mẫu lớn nhưng vẫn sai vì lệch cơ cấu.
6. Phân biệt **lấy mẫu lặp từ quần thể**, **bootstrap từ một mẫu**, và **kiểm tra độ bao phủ của khoảng tin cậy**.
7. Viết kết luận kinh doanh có giới hạn rõ ràng về sai số ngẫu nhiên, thiên lệch, đơn vị quan sát và giả định thiết kế.

> **Phạm vi:** Tất cả dữ liệu và tỷ lệ trong bài là **giả lập để giảng dạy**. Bài không giả định có dữ liệu thực của doanh nghiệp. Các câu lệnh mô phỏng không phải một phép kiểm định được thực hiện trên dữ liệu vận hành.

## 1. Tình huống kinh doanh: một tỷ lệ có thật, nhiều mẫu khác nhau

Một nền tảng cho thuê muốn biết:

> “Trong các người dùng đủ điều kiện của kỳ báo cáo, bao nhiêu phần trăm hoàn tất ít nhất một booking trong vòng bảy ngày sau lần truy cập đủ điều kiện đầu tiên?”

Trước khi tính tỷ lệ, cần chốt **đơn vị và mẫu số**:

- **Đơn vị:** một **user_id** duy nhất; người có nhiều booking chỉ được tính là **một người chuyển đổi**.
- **Thời điểm gốc t0:** lần truy cập đủ điều kiện đầu tiên trong kỳ của người dùng.
- **Cửa sổ kết quả:** từ t0 đến trước t0 + 7 ngày, đã đủ thời gian theo dõi.
- **Biến kết quả Y:** **1** nếu hoàn tất ít nhất một booking; **0** nếu không.
- **Mẫu số mục tiêu:** tất cả người dùng đủ điều kiện, gồm cả người không tạo booking.
- **Biến phân khúc G:** **new** hoặc **returning**, được xác định bằng dữ liệu có trước t0.
- **Tham số cần ước lượng:** tỷ lệ \(p\) người có Y = 1 trong **quần thể mục tiêu**.

Nếu chỉ lấy bảng booking thành công, người có Y = 0 sẽ biến mất. Không thể lấy tỷ lệ chuyển đổi đúng khi mẫu số thiếu toàn bộ người chưa chuyển đổi. Một mô phỏng rất chính xác trên một khung lấy mẫu sai vẫn cho kết luận sai.

### 1.1. Quần thể hữu hạn giả lập đã biết

Để kiểm tra được các phép tính, tưởng tượng có đúng **N = 1.000 người đủ điều kiện**, toàn bộ kết quả chuyển đổi đều đã được biết. Đây là **quần thể hữu hạn của bài toán mô phỏng**.

| Phân khúc | Tổng người | Y = 1 | Y = 0 | Tỷ lệ chuyển đổi |
| --- | ---: | ---: | ---: | ---: |
| **New** | 800 | 160 | 640 | **20,00%** |
| **Returning** | 200 | 100 | 100 | **50,00%** |
| **Toàn quần thể** | **1.000** | **260** | **740** | **26,00%** |

Đối soát:

\[
N=800+200=1.000,\quad
N_1=160+100=260,
\]

\[
p=\frac{260}{1.000}=\boxed{0{,}26=26\%}.
\]

**26% là “đáp án thật” chỉ vì quần thể giả lập đã được định nghĩa đầy đủ.** Trong phân tích ngoài đời, ta thường không biết tỷ lệ thật của quần thể, nên mới cần lấy mẫu và suy luận.

Sự khác biệt giữa hai phân khúc là điều quan trọng: người new chiếm **80%** quần thể và có tỷ lệ 20%; người returning chiếm **20%** quần thể và có tỷ lệ 50%. Tỷ lệ gộp là:

\[
p=0{,}8\times0{,}2+0{,}2\times0{,}5
=0{,}16+0{,}10
=\boxed{0{,}26}.
\]

Một mẫu có tỷ trọng returning quá cao sẽ dễ cho tỷ lệ chuyển đổi cao hơn quần thể, ngay cả khi **xác suất trong mỗi phân khúc không thay đổi**.

### 1.2. Từ một mẫu đến một ước lượng

Nếu chưa biết cả 1.000 người và chỉ chọn ngẫu nhiên **n = 100** người, tỷ lệ mẫu là:

\[
\hat p=\frac{1}{n}\sum_{i\in S}Y_i.
\]

Ở đây **S** là tập các user_id đã được lấy mẫu. Trong một mẫu giả sử có 23 người chuyển đổi, \(\hat p=23/100=23\%\); trong một mẫu khác có 29 người chuyển đổi, \(\hat p=29\%\). Hai mẫu không nhất thiết có cùng kết quả vì những người được chọn khác nhau.

**23% và 29% là hai kết quả minh họa**, không phải số sẽ luôn xuất hiện khi chạy chương trình. Với một hạt giống cụ thể, code sẽ cho một dãy số tái lập được; đổi hạt giống hoặc thiết kế lấy mẫu, dãy có thể khác.

## 2. Sáu khái niệm cần phân biệt trước khi mô phỏng

| Khái niệm | Ví dụ trong bài | Điều dễ nhầm |
| --- | --- | --- |
| **Quần thể mục tiêu** | 1.000 người đủ điều kiện | Không phải chỉ người đã hoàn tất booking |
| **Khung lấy mẫu** | Danh sách 1.000 user_id có thể chọn | Nếu thiếu một phân khúc, mẫu không đại diện đầy đủ |
| **Mẫu (sample)** | Một tập 100 user_id được rút | Kết quả một mẫu không phải kết quả mọi mẫu |
| **Tham số \(p\)** | 260/1.000 = 26% | Là tỷ lệ thật của quần thể giả lập |
| **Ước lượng \(\hat p\)** | Số người chuyển đổi trong mẫu / n | Thay đổi theo mẫu |
| **Phân phối lấy mẫu** | Phân phối của \(\hat p\) qua rất nhiều lần rút mẫu | Không phải phân phối của Y trên từng người |

Biến Y của từng người chỉ nhận **0 hoặc 1**. Nhưng ước lượng \(\hat p\) từ mẫu 100 người có thể nhận **0%, 1%, 2%, ... 100%** tùy kết quả chọn mẫu.

**Độ lệch chuẩn của Y** mô tả sự khác nhau giữa các cá thể. **Sai số chuẩn của \(\hat p\)** mô tả sự thay đổi giữa các **ước lượng tỷ lệ mẫu** khi lặp lại cùng một quy trình lấy mẫu.

Đây là hai phân phối khác nhau:

~~~mermaid
flowchart TD
  P["Quần thể giả lập N = 1.000, p = 26%"]
  P --> S1["Mẫu ngẫu nhiên 1, n = 100"]
  P --> S2["Mẫu ngẫu nhiên 2, n = 100"]
  P --> S3["Mẫu ngẫu nhiên 3, n = 100"]
  P --> Sk["... Mẫu thứ B, n = 100"]
  S1 --> E1["Tỷ lệ mẫu p-hat 1"]
  S2 --> E2["Tỷ lệ mẫu p-hat 2"]
  S3 --> E3["Tỷ lệ mẫu p-hat 3"]
  Sk --> Ek["Tỷ lệ mẫu p-hat B"]
  E1 --> D["Phân phối lấy mẫu của p-hat"]
  E2 --> D
  E3 --> D
  Ek --> D
~~~

## 3. Tạo quần thể 1.000 người bằng Python

Đoạn mã dùng **NumPy, pandas và Matplotlib**, không cần tệp bên ngoài. Các ID được tạo duy nhất để việc rút mẫu diễn ra ở **cấp người dùng** chứ không theo dòng booking.

~~~python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

population = pd.DataFrame({
    "user_id": [f"U{i:04d}" for i in range(1, 1001)],
    "segment": ["new"] * 800 + ["returning"] * 200,
    "converted_7d": np.concatenate([
        np.ones(160, dtype=np.int64),
        np.zeros(640, dtype=np.int64),
        np.ones(100, dtype=np.int64),
        np.zeros(100, dtype=np.int64),
    ]),
})

N = len(population)
p_true = float(population["converted_7d"].mean())

assert N == 1000
assert population["user_id"].is_unique
assert set(population["converted_7d"].unique()) == {0, 1}
assert population["converted_7d"].sum() == 260
assert np.isclose(p_true, 0.26)

summary = (
    population.groupby("segment")
    .agg(
        users=("user_id", "size"),
        converted=("converted_7d", "sum"),
    )
)
summary["rate"] = summary["converted"] / summary["users"]

print(summary)
print(f"Tỷ lệ quần thể: {100 * p_true:.2f}%")
~~~

Các dòng được sắp theo phân khúc và kết quả để dễ tạo dữ liệu, nhưng khi lấy mẫu phải **chọn ngẫu nhiên trên đủ 1.000 user_id**. Nếu lấy 100 dòng đầu thay cho rút ngẫu nhiên, toàn bộ mẫu thuộc nhóm new và có Y = 1 theo cách sắp ở trên: tỷ lệ 100% đó không phản ánh quần thể.

**Quy tắc quan trọng:** chọn ngẫu nhiên không có nghĩa gọi một hàm tên “sample” lên một bảng đã lọc sai. Phải xác định khung lấy mẫu trước.

## 4. Lấy mẫu ngẫu nhiên đơn giản không hoàn lại

**Simple random sampling without replacement (SRSWOR)** nghĩa là từ N người hữu hạn, chọn n người sao cho mọi tập con có kích thước n có **xác suất được chọn bằng nhau**, và **mỗi người chỉ xuất hiện một lần** trong một mẫu.

Chẳng hạn, rút n = 100 từ N = 1.000:

- Mỗi user_id có xác suất được chọn **100/1.000 = 10%**.
- Trong **một mẫu**, không có user_id nào xuất hiện hai lần.
- Khi bắt đầu **lần mô phỏng tiếp theo**, rút một mẫu mới từ toàn bộ quần thể gốc; một user_id có thể xuất hiện ở cả hai lần mô phỏng khác nhau.

### 4.1. Rút một mẫu và tính tỷ lệ

~~~python
rng = np.random.default_rng(20261215)

sample_indices = rng.choice(
    N, size=100, replace=False
)

one_sample = population.iloc[sample_indices].copy()

p_hat = one_sample["converted_7d"].mean()

assert len(one_sample) == 100
assert one_sample["user_id"].is_unique
assert 0 <= p_hat <= 1

print("Số người chuyển đổi:", one_sample["converted_7d"].sum())
print(f"Tỷ lệ mẫu: {100 * p_hat:.2f}%")
print(f"Sai lệch so với 26%: {100 * (p_hat - p_true):+.2f} pp")
~~~

**Hạt giống 20261215** làm cho quá trình ngẫu nhiên có thể lặp lại trong cùng môi trường với cách gọi thuật toán tương đương. Đổi seed để xem một mẫu khác; không chọn seed chỉ vì một mẫu cho kết quả “đẹp” hơn.

Nếu người dùng chạy lại với phiên bản thư viện hay trình tạo số ngẫu nhiên khác, kết quả cụ thể có thể khác. **Tính đúng đắn của kết luận không phụ thuộc một con số ngẫu nhiên đơn lẻ**.

### 4.2. Mô phỏng B lần rút mẫu

Để hiểu biến thiên thống kê, phải làm lại **cả quy trình chọn mẫu** nhiều lần.

~~~python
def simulate_srs(population_df, n, repetitions, rng):
    """Lặp lại SRS không hoàn lại từ cùng quần thể hữu hạn."""
    y = population_df["converted_7d"].to_numpy()
    N = y.size

    if not 1 <= n <= N:
        raise ValueError("Cỡ mẫu phải từ 1 đến N")
    if repetitions < 1:
        raise ValueError("Số lần lặp phải dương")

    estimates = np.empty(repetitions, dtype=float)

    for b in range(repetitions):
        idx = rng.choice(N, size=n, replace=False)
        estimates[b] = y[idx].mean()

    return estimates


rng = np.random.default_rng(20261215)
B = 3000

estimates_100 = simulate_srs(
    population, n=100, repetitions=B, rng=rng
)

print(f"Giá trị trung bình của các p-hat: {estimates_100.mean():.4f}")
print(f"Độ lệch chuẩn qua mô phỏng: {estimates_100.std(ddof=1):.4f}")
print(f"Tỷ lệ quần thể thật: {p_true:.4f}")
~~~

Ở đây:

- Mỗi giá trị trong **estimates_100** là **một tỷ lệ chuyển đổi mẫu**.
- Trung bình của 3.000 ước lượng **nên gần 0,26**, nhưng không nhất thiết **bằng chính xác 0,26**.
- Độ lệch chuẩn của 3.000 giá trị xấp xỉ **sai số chuẩn lấy mẫu** theo thiết kế.
- **B = 3.000** là số lần chạy mô phỏng, **không phải 3.000 người trong một mẫu**.

Việc tăng B chủ yếu giảm **nhiễu Monte Carlo** khi ta ước lượng đặc điểm của phân phối lấy mẫu; nó **không làm mỗi mẫu n=100 trở nên chính xác như mẫu n=3.000**.

### 4.3. Vẽ phân phối của tỷ lệ ước lượng

~~~python
fig, ax = plt.subplots(figsize=(9, 4.5))

ax.hist(
    100 * estimates_100,
    bins=np.arange(-0.5, 60.5, 1),
    edgecolor="black",
    alpha=0.8,
)

ax.axvline(
    100 * p_true, color="red",
    linestyle="--", linewidth=2,
    label="Tham số quần thể: 26%"
)

ax.set(
    title="Phân phối lấy mẫu của tỷ lệ chuyển đổi, n=100",
    xlabel="Tỷ lệ mẫu (%)",
    ylabel="Số lần mô phỏng",
)
ax.legend()
plt.show()
~~~

Những cột tập trung quanh 26% minh họa **ước lượng biến thiên vì người được chọn thay đổi**. Hình có thể gần hình chuông với n=100 trong ví dụ, nhưng không phải mọi thống kê và mọi cỡ mẫu đều có phân phối chuẩn.

Đồ thị này không phải histogram của **từng người dùng**. Dữ liệu gốc của mỗi người chỉ là 0/1; trục x ở đây là **tỷ lệ được tính từ từng mẫu 100 người**.

## 5. Sai số chuẩn: độ phân tán của các ước lượng

Với biến Bernoulli Y có tỷ lệ quần thể \(p\):

\[
\operatorname{Var}(Y)=p(1-p).
\]

Vì \(p=0,26\), ta có:

\[
\operatorname{Var}(Y)=0,26(1-0,26)=0,1924.
\]

Độ lệch chuẩn của **biến Y trên người đơn lẻ** dưới phân phối 0/1 là:

\[
SD(Y)=\sqrt{0,1924}\approx0,4386.
\]

Nhưng với trung bình mẫu \(\hat p\), điều quan trọng là **độ phân tán của trung bình**, không phải trực tiếp 0,4386.

### 5.1. Lấy mẫu độc lập có hoàn lại: công thức cơ sở

Nếu mỗi lần chọn người được thực hiện **độc lập có hoàn lại**, mọi lượt rút có xác suất chuyển đổi bằng \(p\), và mỗi mẫu có n lượt rút, thì:

\[
E[\hat p]=p,
\qquad
\operatorname{Var}(\hat p)=\frac{p(1-p)}{n}.
\]

Với n = 100:

\[
SE_{\mathrm{WR}}(\hat p)
=\sqrt{\frac{0,1924}{100}}
\approx\boxed{0,04386=4,39\text{ pp}}.
\]

Ở trường hợp **có hoàn lại**, cùng một user_id có thể được chọn nhiều lần trong một mẫu; đây là **mô hình kỹ thuật** nhằm minh họa phép thử Bernoulli độc lập. Không nên coi các bản sao của cùng một người là những người thật độc lập khi phân tích dữ liệu hành vi.

### 5.2. Không hoàn lại từ quần thể hữu hạn: FPC

Trong ví dụ chính, mỗi mẫu gồm n user_id **khác nhau** từ N = 1.000. Khi đó, các lựa chọn trong mẫu không còn độc lập hoàn toàn vì một người đã được chọn sẽ không thể được chọn lại.

Phương sai thiết kế **chính xác cho tỷ lệ quần thể cố định của biến 0/1** là:

\[
\operatorname{Var}_{SRSWOR}(\hat p)
=
\frac{p(1-p)}{n}
\frac{N-n}{N-1}.
\]

Do đó:

\[
SE_{SRSWOR}(\hat p)
=
\sqrt{
\frac{0,26\times0,74}{100}
\frac{1.000-100}{1.000-1}
}
\approx\boxed{0,04164=4,16\text{ pp}}.
\]

Thừa số \(\frac{N-n}{N-1}\) là **hiệu chỉnh quần thể hữu hạn** theo cách biểu diễn dùng \(p(1-p)\). Cách viết tương đương trong lý thuyết khảo sát là:

\[
\operatorname{Var}(\hat p)
=
\left(1-\frac nN\right)\frac{S_Y^2}{n},
\]

với \(S_Y^2=\frac{1}{N-1}\sum_{i=1}^N(Y_i-p)^2\) là **phương sai quần thể hữu hạn với mẫu số N−1**.

Hai công thức trên cho cùng giá trị. Cần tránh lấy một cách định nghĩa phương sai từ công thức này rồi nhân thêm FPC của công thức kia một lần nữa.

### 5.3. Khi nào hiệu chỉnh hữu hạn có ý nghĩa?

- Nếu n/N rất nhỏ, tác dụng FPC thường không đáng kể.
- Nếu lấy 10% quần thể như ví dụ, SE có giảm nhẹ so với mô hình có hoàn lại.
- Nếu lấy hết N người **và mọi giá trị đều chính xác**, tỷ lệ của quần thể hữu hạn được biết đúng, **sai số lấy mẫu bằng 0**.
- Sai số lấy mẫu bằng 0 **không đồng nghĩa không còn lỗi đo lường, định nghĩa dữ liệu hoặc chênh lệch với quần thể tương lai**.

Với bài toán dự báo người dùng tương lai từ dữ liệu lịch sử, việc đã lấy hết người dùng của một tháng không có nghĩa bất định về tháng tiếp theo bằng 0: **quần thể mục tiêu đã thay đổi**.

## 6. Cỡ mẫu làm phân phối lấy mẫu hẹp ra sao?

Lặp lại cùng thiết kế SRSWOR từ N=1.000 với n=25, 100 và 400.

| Cỡ mẫu n | Tỷ lệ lấy mẫu n/N | SE lý thuyết xấp xỉ | Ý nghĩa |
| --- | ---: | ---: | --- |
| **25** | 2,5% | **8,67 pp** | Các tỷ lệ mẫu dao động khá rộng |
| **100** | 10% | **4,16 pp** | Dao động nhỏ hơn |
| **400** | 40% | **1,70 pp** | Tỷ lệ mẫu tập trung gần 26% hơn |

Các giá trị dùng công thức **SRSWOR + FPC** ở mục 5. Cỡ mẫu tăng làm sai số chuẩn giảm, nhưng mức giảm **không tỷ lệ nghịch tuyến tính** với n.

~~~python
sample_sizes = [25, 100, 400]
rng = np.random.default_rng(20261216)

results = {}

for n in sample_sizes:
    estimates = simulate_srs(
        population, n=n, repetitions=3000, rng=rng
    )
    theoretical_se = np.sqrt(
        p_true * (1 - p_true) / n * (N - n) / (N - 1)
    )

    results[n] = estimates

    print(
        f"n={n:3d}",
        f"mean_sim={estimates.mean():.4f}",
        f"SE_sim={estimates.std(ddof=1):.4f}",
        f"SE_theory={theoretical_se:.4f}",
    )

fig, axes = plt.subplots(1, 3, figsize=(14, 3.6), sharex=True)

for ax, n in zip(axes, sample_sizes):
    ax.hist(
        100 * results[n], bins=np.arange(-0.5, 80.5, 2),
        edgecolor="black", alpha=0.8
    )
    ax.axvline(26, color="red", linestyle="--")
    ax.set(title=f"n={n}", xlabel="Tỷ lệ mẫu (%)")

axes[0].set_ylabel("Số lần mô phỏng")
plt.tight_layout()
plt.show()
~~~

Các con số mô phỏng có thể khác lý thuyết một chút vì chỉ chạy 3.000 lần. Nếu muốn kiểm chứng, hãy **tăng B**, so sánh nhiều hạt giống và giữ **n cố định** khi nghiên cứu tác động của B.

### 6.1. Hiểu đúng quy tắc căn bậc hai

Nếu bỏ qua FPC cho một quần thể rất lớn, công thức gần đúng:

\[
SE(\hat p)\propto\frac{1}{\sqrt{n}}.
\]

Muốn giảm SE **xấp xỉ một nửa**, thường phải tăng cỡ mẫu **khoảng bốn lần**, chứ không phải hai lần. Với quần thể hữu hạn, FPC còn làm mức giảm phụ thuộc n/N.

Điều này không có nghĩa “càng lớn càng tốt bằng mọi giá”. Một mẫu rất lớn nhưng thiếu người dùng không truy cập được hoặc nghiêng mạnh về một nhóm vẫn có thể **sai lệch hệ thống**.

### 6.2. Quy mô quần thể không phải yếu tố duy nhất

Khi quần thể rất lớn và thiết kế đơn giản, độ chính xác của một tỷ lệ thường phụ thuộc mạnh vào **n**, mức tỷ lệ **p** và cách lấy mẫu, không chỉ vào N. Nhưng với mẫu theo cụm, trọng số không đều, dữ liệu theo thời gian hoặc nhiều người cùng một hộ/tổ chức, **cỡ mẫu hiệu quả** có thể nhỏ hơn số dòng.

Đừng lấy trực tiếp công thức SRS cho một tập người tự nguyện trả lời khảo sát mà không xác nhận cơ chế chọn mẫu.

## 7. Ước lượng không chệch và thiên lệch chọn mẫu

Một ước lượng \(\hat\theta\) được gọi là **không chệch theo thiết kế** khi:

\[
E_{\mathrm{sampling}}[\hat\theta]=\theta,
\]

nghĩa là **trung bình trên mọi mẫu có thể được chọn theo thiết kế** bằng tham số mục tiêu. Điều này không đòi hỏi **mỗi mẫu riêng lẻ đều đúng**.

Với SRSWOR của biến 0/1, \(\hat p\) có kỳ vọng đúng **26%**. Một mẫu riêng lẻ có thể cho 19%, 27% hoặc 35%.

### 7.1. Một mẫu lớn nhưng sai khung chọn

Giả sử người phân tích chỉ lấy **người returning** để ước lượng tỷ lệ chuyển đổi của **toàn bộ 1.000 người**:

- Trong returning, tỷ lệ thực là **100/200 = 50%**.
- Tỷ lệ của toàn bộ quần thể là **26%**.
- Chênh lệch hệ thống là **+24 điểm phần trăm**.

Dù lấy hết **200 người returning**, ước lượng theo thiết kế đó sẽ là **50%**, vẫn sai mục tiêu **26%**.

Đây là **selection bias / coverage bias** do khung lấy mẫu không đại diện cho quần thể cần ước lượng. Tăng số người trong nhóm returning không sửa được việc thiếu 800 người new.

### 7.2. Sai số ngẫu nhiên và thiên lệch không triệt tiêu nhau

Phân biệt:

| Vấn đề | Biểu hiện | Cách cải thiện chủ yếu |
| --- | --- | --- |
| **Sai số ngẫu nhiên** | Rút mẫu khác cho tỷ lệ khác | Tăng n theo thiết kế, lấy mẫu hiệu quả hơn |
| **Thiên lệch khung mẫu** | Một nhóm không có cơ hội được chọn | Sửa sampling frame và thiết kế tuyển mẫu |
| **Thiên lệch không phản hồi** | Những người không trả lời khác người trả lời | Phân tích cơ chế thiếu, điều chỉnh phù hợp, khảo sát bổ sung |
| **Sai số đo lường** | Sự kiện chuyển đổi bị ghi sai | Đối soát nguồn và định nghĩa sự kiện |
| **Trôi theo thời gian** | Kỳ tương lai khác kỳ đã lấy mẫu | Theo dõi drift, cập nhật mô hình và thiết kế xác nhận |

Mô phỏng theo **một mô hình đã sai** có thể cho biểu đồ rất mượt và SE rất nhỏ mà vẫn không phát hiện được nguồn thiên lệch ngoài mô hình. **Mô phỏng chỉ kiểm tra các giả định được đưa vào nó.**

## 8. Lấy mẫu phân tầng: tận dụng thông tin new/returning

**Stratified sampling** là chia quần thể thành các **tầng (strata)** trước khi rút mẫu, sau đó lấy mẫu theo một quy tắc trong từng tầng. Ở đây, hai tầng là **new** và **returning**, không chồng lấn và bao phủ đủ quần thể.

Lợi ích có thể là bảo đảm có đủ người ở nhóm quan trọng và giảm phương sai khi biến kết quả khác biệt rõ giữa các tầng.

### 8.1. Phân tầng theo đúng tỷ trọng quần thể

Nếu cần tổng n=100, có thể chọn:

- **80 người new** từ N_new=800.
- **20 người returning** từ N_returning=200.

Khi đó mẫu có cơ cấu đúng **80% / 20%**.

Tỷ lệ tổng hợp phải dùng:

\[
\hat p_{\mathrm{strat}}
=W_{new}\hat p_{new}
+W_{returning}\hat p_{returning},
\]

với:

\[
W_{new}=\frac{800}{1000}=0{,}8,\quad
W_{returning}=\frac{200}{1000}=0{,}2.
\]

Nếu phân bổ theo đúng tỷ trọng, tỷ lệ không trọng số trên toàn mẫu tương đương công thức có trọng số này, nhưng đây là **kết quả của phân bổ tỷ lệ**, không phải tính chất của mọi thiết kế phân tầng.

### 8.2. Phân tầng không theo tỷ trọng: vì sao phải dùng trọng số?

Giả sử cần phân tích riêng nhóm returning nên lấy:

- **50 new** trên tổng 800 new.
- **50 returning** trên tổng 200 returning.

Hai nhóm được đại diện bằng nhau **trong mẫu**, nhưng **không bằng nhau trong quần thể**.

Hãy tưởng tượng mẫu đó có:

| Tầng | Số người mẫu | Số chuyển đổi | Tỷ lệ mẫu |
| --- | ---: | ---: | ---: |
| New | 50 | 10 | 20% |
| Returning | 50 | 25 | 50% |
| **Tổng** | **100** | **35** | **35% nếu tính thô** |

Cả hai tỷ lệ trong nhóm tình cờ bằng đúng tỷ lệ quần thể. Nhưng nếu lấy **35/100 = 35%**, ta đang ước lượng tỷ lệ cho một quần thể **50% new / 50% returning**, không phải cho quần thể mục tiêu **80% new / 20% returning**.

Ước lượng có trọng số đúng:

\[
\hat p_{\mathrm{strat}}
=0{,}8\times0{,}2+0{,}2\times0{,}5
=\boxed{26\%}.
\]

**35% là kết quả mô tả mẫu 50/50; 26% là kết quả đã chuẩn hóa theo tỷ trọng quần thể mục tiêu.** Nếu dùng cùng một mẫu phân tầng không tương xứng để dự báo toàn bộ người dùng mà không áp trọng số, kết quả dễ bị lệch.

### 8.3. Mô phỏng hai cách ước lượng

~~~python
rng = np.random.default_rng(20261217)
new_y = population.loc[
    population["segment"] == "new", "converted_7d"
].to_numpy()

returning_y = population.loc[
    population["segment"] == "returning", "converted_7d"
].to_numpy()

B = 3000
raw_estimates = np.empty(B)
weighted_estimates = np.empty(B)

for b in range(B):
    sample_new = rng.choice(new_y, size=50, replace=False)
    sample_returning = rng.choice(
        returning_y, size=50, replace=False
    )

    p_new = sample_new.mean()
    p_returning = sample_returning.mean()

    # Sai mục tiêu nếu muốn tỷ lệ của quần thể 80%/20%.
    raw_estimates[b] = (
        0.5 * p_new + 0.5 * p_returning
    )

    # Đúng cơ cấu của quần thể mục tiêu.
    weighted_estimates[b] = (
        0.8 * p_new + 0.2 * p_returning
    )

print("Trung bình tỷ lệ thô ~", raw_estimates.mean())
print("Trung bình tỷ lệ có trọng số ~", weighted_estimates.mean())

# Kỳ vọng lý thuyết: 35% và 26%.
~~~

Khi chạy đủ số lần lặp, đường phân phối của **raw_estimates** sẽ tập trung quanh khoảng **35%**, còn **weighted_estimates** sẽ tập trung quanh **26%**. Tăng B chỉ làm hai trung bình mô phỏng gần kỳ vọng của **hai phương pháp** hơn; nó không thể biến một ước lượng có trọng số sai thành đúng.

### 8.4. Phương sai của ước lượng phân tầng

Với lấy mẫu ngẫu nhiên đơn giản **không hoàn lại trong từng tầng** và các lần rút giữa tầng độc lập, phương sai thiết kế của tỷ lệ phân tầng là:

\[
\operatorname{Var}(\hat p_{\mathrm{strat}})
=
\sum_{h=1}^{H}
W_h^2
\left(1-\frac{n_h}{N_h}\right)
\frac{S_h^2}{n_h},
\]

trong đó:

- \(N_h\): số người trong tầng h.
- \(n_h\): số người được lấy mẫu trong tầng h.
- \(W_h=N_h/N\): tỷ trọng quần thể.
- \(S_h^2\): phương sai hữu hạn trong tầng dùng mẫu số \(N_h-1\).

Nếu không biết \(S_h^2\), có thể thay bằng phương sai mẫu thích hợp trong từng tầng để ước lượng sai số chuẩn.

**Lưu ý:** Phân tầng có thể giảm biến thiên khi tầng giải thích được khác biệt trong kết quả, nhưng lợi ích phụ thuộc cách phân tầng, cỡ mẫu và phân bổ. Không khẳng định rằng mọi thiết kế phân tầng luôn chính xác hơn SRS cùng n.

### 8.5. Khi trọng số rất không đều

Lấy mẫu quá ít trong một tầng nhưng gán trọng số rất lớn cho tầng đó có thể làm sai số chuẩn tăng. Khi phân tích khảo sát thực tế, cần báo rõ trọng số, xác suất chọn và **cỡ mẫu hiệu quả**; không coi 100 người có trọng số rất lệch là tương đương 100 người độc lập có trọng số bằng nhau.

## 9. Lấy mẫu theo cụm và các quan sát phụ thuộc

Một số sản phẩm phân tích có nhiều người trong **cùng cửa hàng, khu vực, công ty hoặc nhóm marketing**. Nếu chọn theo cụm và các thành viên trong cụm hành xử giống nhau, số dòng không phản ánh đầy đủ số thông tin độc lập.

Ví dụ:

- Có 100 người dùng nhưng họ nằm trong 10 cụm, mỗi cụm 10 người.
- Nếu chuyển đổi trong cùng cụm có **tương quan nội cụm** (*intraclass correlation, ICC*) \(\rho=0,10\), một xấp xỉ đơn giản cho **design effect** với kích thước cụm bằng nhau là:

\[
DEFF\approx1+(m-1)\rho
=1+9\times0{,}10
=\boxed{1{,}9}.
\]

Cỡ mẫu hiệu quả xấp xỉ:

\[
n_{\mathrm{eff}}\approx\frac{100}{1{,}9}
\approx52{,}6.
\]

Đây chỉ là **ví dụ lý thuyết** của mô hình cụm cân bằng với ICC đã giả định, không phải công thức tổng quát cho mọi trọng số, cụm có kích thước khác nhau hoặc thiết kế phức tạp.

Một tính toán sai số chuẩn **iid** như thể có đủ 100 người độc lập có thể đánh giá thấp bất định. Khi cần phân tích theo cụm, hãy dùng thiết kế mẫu và phương pháp ước lượng sai số chuẩn phù hợp, ví dụ phương sai dựa trên cụm hoặc bootstrap theo **đơn vị cụm** thay vì rút lại từng dòng một cách ngây thơ.

Đừng coi việc **một người có 10 booking** là 10 người độc lập. Đơn vị random hóa, đơn vị lấy mẫu và đơn vị phân tích cần được ghi rõ từ đầu.

## 10. Mô phỏng không giống bootstrap

Có hai công việc dễ bị gọi chung là “lấy mẫu lại”, nhưng chúng trả lời các câu hỏi khác nhau.

### 10.1. Repeated sampling từ quần thể đã biết

Trong bài, ta có toàn bộ 1.000 người giả lập. Ta chọn rất nhiều mẫu **mới trực tiếp từ quần thể gốc** rồi tính \(\hat p\). Điều đó giúp quan sát **phân phối lấy mẫu thực** theo thiết kế đã định vì **tham số 26% được biết**.

Ngoài đời, thông thường **không có toàn bộ quần thể đã biết** để lặp lại như vậy. Mô phỏng này là một **thí nghiệm tư duy có thể chạy bằng code**.

### 10.2. Bootstrap từ một mẫu quan sát

Trong **nonparametric bootstrap**, người phân tích chỉ có **một mẫu quan sát** rồi rút lại các quan sát **có hoàn lại từ chính mẫu đó**. Mỗi mẫu bootstrap có cùng kích thước n ban đầu, nhưng một số quan sát xuất hiện lặp và một số không được chọn.

~~~python
rng = np.random.default_rng(20261218)

# Một mẫu SRSWOR từ quần thể giả lập.
original_idx = rng.choice(N, size=100, replace=False)
observed = population.iloc[original_idx]["converted_7d"].to_numpy()

observed_rate = observed.mean()
B = 3000

bootstrap_rates = np.empty(B)

for b in range(B):
    boot = rng.choice(
        observed, size=observed.size, replace=True
    )
    bootstrap_rates[b] = boot.mean()

print("Tỷ lệ của mẫu gốc:", observed_rate)
print("Trung bình bootstrap:", bootstrap_rates.mean())
print("SD bootstrap:", bootstrap_rates.std(ddof=1))
print(
    "Khoảng phần vị bootstrap:",
    np.quantile(bootstrap_rates, [0.025, 0.975])
)
~~~

Các bootstrap_rates thường tập trung quanh **observed_rate**, không nhất thiết quanh tỷ lệ quần thể thật **0,26**. Bootstrap không biết những người nào không được chọn vào mẫu gốc.

**Không được kết luận bootstrap có thể sửa mọi sai lệch.** Nếu mẫu gốc chỉ gồm người returning, bootstrap sẽ tiếp tục rút lại **chỉ người returning**. Nó không tạo ra thông tin về 800 người new đã bị bỏ khỏi khung mẫu.

### 10.3. Cẩn thận với FPC, trọng số và cụm

Bootstrap thông thường rút từng quan sát có hoàn lại từ mẫu gốc thường phù hợp như **xấp xỉ trong mô hình iid hoặc quần thể rất lớn**, nhưng **không tự tái hiện chính xác thiết kế SRSWOR với tỷ lệ lấy mẫu lớn**, vốn có FPC.

Với khảo sát phân tầng, có trọng số hoặc theo cụm, cần áp dụng **phương pháp resampling theo thiết kế** hoặc ước lượng phương sai khảo sát tương ứng. Không sử dụng bootstrap từng dòng rồi coi số lần lặp B là cỡ mẫu độc lập.

### 10.4. Monte Carlo error khác sampling error

Mỗi vòng bootstrap hoặc mô phỏng lại dùng máy tính để xấp xỉ một phân phối. Khi tăng B:

- **Sai số mô phỏng Monte Carlo** của những thống kê lấy trên B lần lặp thường giảm.
- **Sai số lấy mẫu** do chỉ có n quan sát gốc **không biến mất**.
- **Thiên lệch chọn mẫu** do quần thể sai cũng không được sửa.

Một biểu đồ rất mượt vì B=100.000 chỉ có nghĩa mô phỏng đủ mịn, không có nghĩa dữ liệu gốc đủ đại diện.

## 11. Khoảng tin cậy và độ bao phủ qua nhiều lần lấy mẫu

Một **khoảng tin cậy 95%** được xây bằng một phương pháp có mục tiêu **bao phủ tham số thật trong khoảng 95% các mẫu lặp lại**, dưới các giả định thích hợp. Nó **không nói rằng trong một mẫu đã quan sát, tham số cố định có xác suất 95% nằm trong khoảng**, trừ khi đang dùng một diễn giải xác suất khác như khoảng tin cậy Bayes có mô hình tiên nghiệm.

Để thấy điều này, phải chạy mô phỏng **cả quy trình dựng khoảng** nhiều lần rồi đếm có bao nhiêu khoảng chứa tham số đã biết.

### 11.1. Tách hai thiết kế để không áp sai công thức

Trong phần trên, mẫu SRSWOR có FPC. Để minh họa một **khoảng Wilson cho tỷ lệ Binomial iid**, ta tạo **một mô hình độc lập khác**:

- Một mẫu gồm **n = 100 phép thử Bernoulli độc lập cùng p=0,26**.
- Mỗi lần lặp, số chuyển đổi **K ~ Binomial(100, 0,26)**.
- Đây tương đương rút **có hoàn lại** từ quần thể nhị phân giả lập theo tỷ lệ cố định, nếu mỗi lượt rút được xem là độc lập.
- **Không dùng FPC** trong mô hình iid này.

Với mẫu SRSWOR hữu hạn, phải dùng khoảng/phương sai **theo thiết kế**, không mặc định cùng độ bao phủ với khoảng Binomial iid.

### 11.2. Dựng nhiều khoảng Wilson bằng Python

Khoảng Wilson cho tỷ lệ nhị phân được dùng vì khoảng Wald đơn giản có thể có độ bao phủ kém, nhất là khi n nhỏ hoặc p gần 0 và 1.

Với \(\hat p=k/n\) và \(z\) là phân vị chuẩn, tâm và bán kính Wilson:

\[
d=1+\frac{z^2}{n},
\]

\[
\text{center}
=\frac{\hat p+z^2/(2n)}{d},
\]

\[
\text{halfwidth}
=\frac{z}{d}
\sqrt{\frac{\hat p(1-\hat p)}{n}
+\frac{z^2}{4n^2}}.
\]

Khoảng là **center ± halfwidth**.

~~~python
import numpy as np

rng = np.random.default_rng(20261219)

p_model = 0.26
n = 100
B = 5000
z = 1.959963984540054  # Phân vị chuẩn 97,5%

# Các mẫu iid Bernoulli, khác SRSWOR ở mục 4-6.
counts = rng.binomial(n=n, p=p_model, size=B)
p_hats = counts / n

d = 1 + z**2 / n

center = (
    p_hats + z**2 / (2 * n)
) / d

halfwidth = (
    z / d *
    np.sqrt(
        p_hats * (1 - p_hats) / n +
        z**2 / (4 * n**2)
    )
)

lower = center - halfwidth
upper = center + halfwidth

covered = (lower <= p_model) & (p_model <= upper)

print("Độ bao phủ mô phỏng:", covered.mean())
print("Độ dài khoảng trung bình:", (upper - lower).mean())
~~~

Độ bao phủ quan sát **thường gần** mức danh nghĩa 95%, nhưng **không nhất thiết đúng 95%** vì phân phối Binomial rời rạc, phương pháp khoảng có độ bao phủ thực thay đổi theo p/n và B hữu hạn gây nhiễu Monte Carlo.

Chỉ một khoảng đơn lẻ có thể **chứa** hoặc **không chứa** tham số 26%. Trước khi lấy mẫu, việc khoảng sắp được xây chứa tham số là một biến cố ngẫu nhiên của **phương pháp**; sau khi đã thấy dữ liệu, khoảng cố định và tham số cố định theo diễn giải tần suất.

### 11.3. Khoảng xấp xỉ cho mẫu SRSWOR

Với mẫu gồm n người khác nhau từ N=1.000, một xấp xỉ thường dùng (khi n đủ lớn, p không sát 0/1, không có vấn đề thiết kế khác) là:

\[
\hat p\ \pm\ 1,96
\sqrt{
\left(1-\frac nN\right)\frac{s_Y^2}{n}
},
\]

trong đó \(s_Y^2\) là **phương sai mẫu** dùng mẫu số n−1.

Ví dụ code:

~~~python
rng = np.random.default_rng(20261220)

n = 100
idx = rng.choice(N, size=n, replace=False)

y_sample = (
    population.iloc[idx]["converted_7d"].to_numpy()
)

p_hat = y_sample.mean()
s_squared = y_sample.var(ddof=1)

se_design = np.sqrt(
    (1 - n / N) * s_squared / n
)

lower = max(0.0, p_hat - 1.96 * se_design)
upper = min(1.0, p_hat + 1.96 * se_design)

print(f"Tỷ lệ mẫu: {100 * p_hat:.2f}%")
print(f"SE thiết kế xấp xỉ: {100 * se_design:.2f} pp")
print(f"Khoảng xấp xỉ: [{100 * lower:.2f}; {100 * upper:.2f}]%")
~~~

Phép **cắt khoảng về [0,1]** trong ví dụ chỉ bảo vệ miền hợp lệ; nó không biến khoảng Wald thành Wilson hay bảo đảm độ bao phủ danh nghĩa. Khi n nhỏ hoặc p sát ranh giới, cần dùng phương pháp phù hợp hơn với **thiết kế hữu hạn**, và khi dùng trọng số/cụm phải điều chỉnh phương sai tương ứng.

## 12. Kiểm tra bằng R: mô phỏng chạy độc lập

Đoạn **base R** này tự tạo đúng quần thể 1.000 người, có thể chạy riêng mà không cần dữ liệu hoặc mã Python ở trên.

~~~r
population <- data.frame(
  user_id = sprintf("U%04d", 1:1000),
  segment = c(rep("new", 800), rep("returning", 200)),
  converted_7d = c(
    rep(1L, 160), rep(0L, 640),
    rep(1L, 100), rep(0L, 100)
  )
)

stopifnot(
  nrow(population) == 1000L,
  anyDuplicated(population$user_id) == 0L,
  sum(population$converted_7d) == 260L
)

p_true <- mean(population$converted_7d)
N <- nrow(population)

set.seed(20261215)

simulate_srs <- function(y, n, B) {
  if (n < 1L || n > length(y) || B < 1L) {
    stop("n hoặc B không hợp lệ")
  }
  replicate(
    B,
    mean(sample(y, size = n, replace = FALSE))
  )
}

estimates <- simulate_srs(
  population$converted_7d, n = 100, B = 3000
)

se_theory <- sqrt(
  p_true * (1 - p_true) / 100 *
  (N - 100) / (N - 1)
)

cat("Tỷ lệ quần thể:", p_true, "\n")
cat("Mean của các ước lượng:", mean(estimates), "\n")
cat("SE mô phỏng:", sd(estimates), "\n")
cat("SE lý thuyết SRSWOR:", se_theory, "\n")

hist(
  100 * estimates,
  breaks = 25,
  main = "Phân phối lấy mẫu của tỷ lệ chuyển đổi",
  xlab = "Tỷ lệ mẫu (%)"
)
abline(v = 100 * p_true, col = "red", lwd = 2, lty = 2)
~~~

### 12.1. So sánh cỡ mẫu bằng R

~~~r
set.seed(20261216)

sample_sizes <- c(25L, 100L, 400L)
B <- 2000L

simulation_summary <- data.frame(
  n = sample_sizes,
  simulated_mean = NA_real_,
  simulated_se = NA_real_,
  theoretical_se = NA_real_
)

for (i in seq_along(sample_sizes)) {
  n <- sample_sizes[i]
  e <- simulate_srs(population$converted_7d, n = n, B = B)

  simulation_summary$simulated_mean[i] <- mean(e)
  simulation_summary$simulated_se[i] <- sd(e)
  simulation_summary$theoretical_se[i] <- sqrt(
    p_true * (1 - p_true) / n *
    (N - n) / (N - 1)
  )
}

print(simulation_summary)
~~~

Không kiểm tra bằng điều kiện **mean(estimates) == 0.26**, vì kết quả mô phỏng có nhiễu. Nếu muốn đặt một kiểm tra kỹ thuật, nên kiểm tra kích thước, miền hợp lệ và sự phù hợp trong một **dung sai có lý do**, thay vì đòi bình đẳng chính xác giữa Monte Carlo và giá trị lý thuyết.

### 12.2. Ước lượng phân tầng với trọng số bằng R

~~~r
set.seed(20261217)

new_y <- population$converted_7d[
  population$segment == "new"
]

returning_y <- population$converted_7d[
  population$segment == "returning"
]

B <- 2000L
raw_rates <- numeric(B)
weighted_rates <- numeric(B)

for (b in seq_len(B)) {
  p_new <- mean(sample(new_y, 50, replace = FALSE))
  p_returning <- mean(
    sample(returning_y, 50, replace = FALSE)
  )

  raw_rates[b] <- (p_new + p_returning) / 2
  weighted_rates[b] <- 0.8 * p_new + 0.2 * p_returning
}

cat("Mean không trọng số:", mean(raw_rates), "\n")
cat("Mean có trọng số:", mean(weighted_rates), "\n")
# Kỳ vọng: khoảng 0.35 và 0.26.
~~~

R và Python có thể cho **dãy số ngẫu nhiên khác nhau** dù dùng cùng số seed, vì thuật toán tạo số và cách rút mẫu không giống nhau. Điều cần đối chiếu là **các quy tắc, thống kê lý thuyết, xu hướng phân phối và kết luận**, không phải từng dòng mô phỏng.

## 13. Kết nối lấy mẫu với EDA, kiểm định, thử nghiệm và dự báo

Trong DATA_ANALYTICS, mô phỏng lấy mẫu không chỉ là một bài tập xác suất. Nó giúp dự đoán những rủi ro khi đưa một thống kê vào quyết định thực tế.

### 13.1. Khám phá dữ liệu (EDA)

Khi EDA báo “người returning chuyển đổi cao hơn new”, cần xác định:

- Nhóm đó có bao nhiêu người?
- Có đủ dữ liệu của **những người không chuyển đổi** không?
- Các nhóm có cùng kỳ quan sát và quy tắc hoàn tất booking không?
- Giá trị tỷ lệ có thể dao động bao nhiêu khi mẫu nhỏ?
- Có nhóm nào bị mất khỏi sampling frame hoặc có tỷ lệ dữ liệu thiếu cao không?

Nếu phát hiện chỉ xuất hiện trong một mẫu nhỏ, nên coi nó là **gợi ý giả thuyết**, chưa phải bằng chứng xác nhận trên quần thể.

### 13.2. Kiểm định giả thuyết và khoảng tin cậy

Phân phối lấy mẫu là nền tảng để hiểu **standard error**, giá trị p và khoảng tin cậy. Một phép kiểm định đòi hỏi:

- Xác định rõ **tham số** và H0/H1.
- Đúng **đơn vị lấy mẫu**, tính độc lập hoặc thiết kế phụ thuộc tương ứng.
- Phương pháp ước lượng phương sai phù hợp với **SRS, phân tầng, cụm hoặc trọng số**.
- Cách xử lý **kiểm định nhiều lần** và kết quả đã xem trong EDA.

Giá trị p nhỏ không sửa được một khung lấy mẫu sai. Khoảng tin cậy hẹp không biến một mối liên hệ quan sát thành quan hệ nhân quả.

### 13.3. Thử nghiệm A/B

Trong thử nghiệm, **phân nhóm ngẫu nhiên** và **lấy mẫu người tham gia** là hai bước khác nhau:

- **Randomization** giúp so sánh can thiệp A/B trong nhóm người đã được đưa vào thử nghiệm dưới các giả định thiết kế.
- **Sampling/eligibility** quyết định kết quả có áp dụng cho ai ngoài nhóm thử nghiệm hay không.

Một thử nghiệm chỉ chạy trên nhóm returning có thể ước lượng tốt tác động **trong returning**, nhưng không tự cho biết tác động trên **toàn bộ 1.000 người** có cơ cấu 80% new / 20% returning.

Đối với số người phân nhóm theo cụm hoặc có nhiều phiên truy cập/người, phải xác định đúng **đơn vị random hóa và phương sai phù hợp**. Không dùng số booking như số đơn vị độc lập nếu một người tạo nhiều booking.

### 13.4. Dự báo và đánh giá mô hình

Nếu mô hình dự báo chuyển đổi được đánh giá trên một test set gồm chủ yếu returning, accuracy hoặc conversion rate trong test set có thể khác so với khi triển khai trên 80% new.

Có thể cần:

- Một **test set** phản ánh quần thể triển khai.
- Đánh giá riêng theo new/returning để phát hiện khác biệt.
- Trọng số phù hợp khi thiết kế mẫu test không tương xứng.
- Phương pháp chia theo thời gian khi dự báo kỳ tương lai, tránh rò rỉ dữ liệu.

**Bootstrap** giúp đánh giá một dạng bất định trên mẫu đã có dưới những giả định phù hợp, nhưng không thay thế được một **test set độc lập** hoặc xử lý dịch chuyển phân phối theo thời gian.

## 14. Những bẫy mô phỏng thường gặp

| Bẫy | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Nhầm **B=3.000** là cỡ mẫu 3.000 | B chỉ là số lần lặp, mỗi mẫu vẫn n=100 | Ghi rõ **n**, **B**, **N** trong mọi hình |
| Rút mẫu có hoàn lại nhưng áp FPC | Hai thiết kế có phương sai khác | Viết rõ **replace=True/False** và dùng công thức đúng |
| Rút n hàng thay vì n user_id | Có người lặp nhiều dòng | Chốt grain một user_id trước lấy mẫu |
| Chọn 100 dòng đầu | Dữ liệu có thể đã sắp theo phân khúc/kết quả | Rút ngẫu nhiên từ khung đầy đủ |
| Mô phỏng chỉ trên returning | Ước lượng sai quần thể 80% new | Sửa khung lấy mẫu hoặc dùng thiết kế/trọng số đúng |
| Lấy mẫu 50/50 nhưng báo tỷ lệ thô | Mẫu không theo tỷ trọng quần thể | Dùng trọng số 0,8/0,2 |
| Coi SD của Y là SE của \(\hat p\) | Hai phân phối khác nhau | Phân biệt giữa cá thể và giữa ước lượng |
| Tăng B rồi báo bất định giảm | Chỉ giảm Monte Carlo error, không tăng dữ liệu gốc | Muốn giảm sampling error cần thiết kế/n phù hợp |
| Dùng bootstrap trên mẫu bị thiên lệch | Bootstrap tái tạo thành phần của mẫu gốc | Kiểm tra coverage và cơ chế chọn mẫu |
| Bootstrap từng dòng trong dữ liệu cụm | Phá vỡ cấu trúc phụ thuộc | Resampling theo đơn vị cụm/thiết kế |
| Dùng khoảng iid cho SRSWOR tỷ lệ lấy mẫu cao | Bỏ qua FPC | Dùng phương sai/khoảng theo thiết kế hữu hạn |
| Gọi khoảng tin cậy 95% là xác suất 95% cho tham số sau quan sát | Nhầm diễn giải frequentist | Nói về độ bao phủ dài hạn của phương pháp |
| Một seed cho kết quả lạ rồi sửa seed | Chọn mẫu theo kết quả | Seed để tái lập, báo tính ổn định qua nhiều lần |
| CLT được dùng để chữa sai lệch chọn mẫu | CLT không sửa coverage bias | Chốt sampling frame và giả định trước |
| Cộng tỷ lệ của các nhóm không dùng trọng số | Mẫu số khác nhau | Tổng tử/tổng mẫu hoặc trọng số quần thể |
| Lấy mẫu tháng trước rồi kết luận tháng sau chắc chắn giống | Quần thể tương lai có thể thay đổi | Kiểm tra drift và xác nhận ngoài kỳ |
| Gán mọi bản ghi thiếu conversion thành 0 | Chưa rõ chưa chuyển đổi hay chưa đủ theo dõi | Làm rõ thời gian quan sát và tình trạng missing |

### Bảng kiểm khi bàn giao một nghiên cứu mô phỏng

1. **Quần thể/khung mẫu** được mô tả rõ chưa? Người nào có và không có cơ hội được chọn?
2. **Grain** là user_id, booking hay cụm? Có dòng trùng làm sai xác suất chọn không?
3. **Tham số** muốn ước lượng là tỷ lệ, trung bình, chênh lệch hay tổng?
4. **Thiết kế** là có hoàn lại, không hoàn lại, phân tầng hay theo cụm?
5. **N, n, B và random seed** đã được ghi rõ và kiểm tra chưa?
6. **Phương sai và SE** dùng đúng giả định độc lập, FPC và trọng số chưa?
7. **Ước lượng có thiên lệch?** Nếu một nhóm bị bỏ khỏi khung, đã báo giới hạn chưa?
8. **Độ bao phủ CI** được đánh giá dưới thiết kế nào? Có nhầm khoảng Wilson iid với SRSWOR không?
9. **Dữ liệu đầu vào có đủ điều kiện?** Theo dõi bảy ngày, user_id duy nhất và trạng thái completed có đúng không?
10. **Kết luận có nêu giới hạn?** Mô phỏng giả định điều gì và không chứng minh điều gì?

## 15. Bài tập thực hành

Các bài tập chỉ dùng **quần thể 1.000 người giả lập** và các thiết kế ghi trong bài, trừ khi có tình huống độc lập được nêu cụ thể.

### Bài 1 — Tham số và ước lượng

Trong quần thể có 1.000 người, 260 người chuyển đổi; một mẫu ngẫu nhiên 100 người có 30 người chuyển đổi.

1. \(p\) và \(\hat p\) bằng bao nhiêu?
2. Vì sao không kết luận ước lượng 30% “sai phép tính” chỉ vì khác 26%?
3. Một mẫu khác có 21 người chuyển đổi sẽ có \(\hat p\) bao nhiêu?

### Bài 2 — Mô phỏng nhiều lần

Viết Python hoặc R để rút **2.000 mẫu SRSWOR**, mỗi mẫu n=100 từ quần thể 1.000 người. Tính trung bình và độ lệch chuẩn các tỷ lệ mẫu. Giải thích vì sao **B=2.000** không tương đương một mẫu có n=2.000 người.

### Bài 3 — Sai số chuẩn có FPC

Tính SE lý thuyết khi n=100 cho:

- (a) 100 lượt rút Bernoulli độc lập **có hoàn lại** với p=0,26.
- (b) SRS **không hoàn lại** từ N=1.000 có 260 người chuyển đổi.

Vì sao kết quả (b) nhỏ hơn (a)?

### Bài 4 — Cỡ mẫu

Theo công thức SRSWOR, cho biết SE xấp xỉ với n=25, 100, 400. Nếu giảm SE khoảng một nửa trong mô hình quần thể rất lớn và có hoàn lại, cần thay n theo tỷ lệ nào?

### Bài 5 — Thiên lệch do khung mẫu

Một người chỉ lấy **200 người returning** trong quần thể, tính được tỷ lệ chuyển đổi 50%, rồi dùng số đó để dự báo chuyển đổi toàn quần thể.

Sai lệch so với quần thể thật là bao nhiêu điểm phần trăm? Tại sao việc lấy thêm mẫu trong returning không sửa được bài toán?

### Bài 6 — Lấy mẫu phân tầng 50/50

Một mẫu có 50 new, trong đó 10 chuyển đổi; và 50 returning, trong đó 25 chuyển đổi. Quần thể mục tiêu có cơ cấu 80% new và 20% returning.

1. Tỷ lệ mẫu thô là bao nhiêu?
2. Ước lượng theo trọng số quần thể là bao nhiêu?
3. Nếu muốn một KPI mô tả **chính mẫu 50/50**, có nên gọi 35% là sai hay cần nói rõ mục tiêu?

### Bài 7 — Bootstrap và repeated sampling

Phân biệt nguồn rút của:

- (a) 3.000 lần SRSWOR trực tiếp từ 1.000 người giả lập.
- (b) 3.000 lần bootstrap có hoàn lại từ **một mẫu n=100** đã rút.

Nếu mẫu gốc chỉ có returning, bootstrap có tự tạo thông tin về new không?

### Bài 8 — Khoảng tin cậy

Một người dựng khoảng Wilson 95% cho các mẫu Binomial iid với n=100, p thật 0,26, lặp lại 5.000 lần.

1. “Độ bao phủ 95%” có nghĩa gì?
2. Vì sao độ bao phủ mô phỏng không nhất thiết đúng chính xác 95%?
3. Có thể mang nguyên kết quả này sang thiết kế SRSWOR n=400/N=1.000 mà không điều chỉnh không?

### Bài 9 — Mẫu cụm

Một mẫu có 100 người ở 10 cụm, mỗi cụm m=10. Giả sử ICC=0,1 và các điều kiện của xấp xỉ thiết kế cụm cân bằng được đáp ứng. Tính DEFF và cỡ mẫu hiệu quả gần đúng. Vì sao 100 dòng không nhất thiết tương đương 100 người độc lập?

### Bài 10 — Viết khuyến nghị có căn cứ

Một báo cáo dùng mẫu n=25 cho tỷ lệ chuyển đổi 32% và tuyên bố: “Tỷ lệ toàn bộ nền tảng chắc chắn đã tăng từ 26% lên 32%.”

Hãy viết lại thành một thông điệp phân tích hợp lệ: nêu đó là **ước lượng mẫu**, biến thiên cỡ mẫu nhỏ, các thông tin cần xác minh và một bước thu thập bằng chứng tiếp theo. Không dùng một p-value tự phát khi chưa có thiết kế kiểm định.

### Gợi ý tự đối chiếu

1. **Bài 1:** \(p=260/1000=26\%\); \(\hat p=30/100=30\%\); khác biệt **4 pp** có thể do chọn mẫu. Mẫu 21 người chuyển đổi có \(\hat p=21\%\). Cả hai là phép tính đúng với tập dữ liệu mẫu của mình.
2. **Bài 2:** Chọn lặp **không hoàn lại trong mỗi mẫu**, làm mới mẫu ở mỗi lần lặp. Mean của các \(\hat p\) gần **0,26**; SD mô phỏng gần **0,0416**. B chỉ giảm sai số ước lượng Monte Carlo của phân phối, không tăng số người trong một mẫu.
3. **Bài 3:** Có hoàn lại **\(\sqrt{0,26\times0,74/100}\approx4,39\) pp**. Không hoàn lại **\(\sqrt{(0,26\times0,74/100)(900/999)}\approx4,16\) pp**. Không hoàn lại có FPC làm giảm biến thiên khi chọn tỷ lệ đáng kể của quần thể hữu hạn.
4. **Bài 4:** n=25: **8,67 pp**; n=100: **4,16 pp**; n=400: **1,70 pp**. Trong xấp xỉ iid và quần thể lớn, cần tăng n **khoảng bốn lần** để giảm SE một nửa.
5. **Bài 5:** Returning 50% so với mục tiêu 26%, lệch **+24 pp**. Mẫu không bao phủ nhóm new nên kể cả lấy đủ returning cũng không suy ra tỷ lệ toàn quần thể.
6. **Bài 6:** Tỷ lệ thô **(10+25)/100=35%**. Tỷ lệ theo cơ cấu quần thể **0,8×20%+0,2×50%=26%**. **35% đúng để mô tả chính mẫu 50/50**, nhưng sai mục tiêu nếu được gắn nhãn “tỷ lệ của quần thể 80/20”.
7. **Bài 7:** Repeated sampling rút mẫu mới từ **quần thể gốc**; bootstrap rút lại từ **một mẫu đã quan sát**. Mẫu chỉ có returning không chứa thông tin về new; bootstrap không sửa được thiên lệch khung mẫu.
8. **Bài 8:** Trong nhiều lần lặp cùng mô hình iid, phương pháp khoảng bao phủ p thật khoảng 95% (mức danh nghĩa, độ bao phủ thực còn phụ thuộc n và p). Monte Carlo hữu hạn và tính rời rạc làm tỷ lệ mô phỏng dao động. **Không**, SRSWOR với n/N lớn cần xem FPC và phương pháp khoảng theo thiết kế.
9. **Bài 9:** \(DEFF=1+(10-1)0,1=1,9\); \(n_{eff}\approx100/1,9\approx52,6\). Các người cùng cụm có thể giống nhau nên thông tin độc lập ít hơn 100 dòng.
10. **Bài 10:** Ví dụ hợp lệ: “Tỷ lệ chuyển đổi quan sát trong một mẫu 25 người là 32%; mẫu nhỏ có SE đáng kể và chưa đủ căn cứ nói quần thể đã tăng. Cần xác minh khung mẫu, kỳ, định nghĩa chuyển đổi, dữ liệu theo dõi và đối chiếu mẫu mới/thiết kế xác nhận định trước với khoảng bất định phù hợp.”

## Kết luận

**Mô phỏng lấy mẫu giúp nhìn thấy sự khác nhau giữa “tham số của quần thể” và “ước lượng từ một mẫu”.** Khi lặp lại việc rút mẫu từ một quần thể cố định, tỷ lệ quan sát sẽ dao động; độ phân tán của các tỷ lệ ấy là **sai số chuẩn**. Tăng **cỡ mẫu n** và chọn thiết kế thích hợp có thể cải thiện độ chính xác, nhưng tăng **số lần mô phỏng B** không thay thế dữ liệu thật và không sửa được khung lấy mẫu lệch.

Trong DATA_ANALYTICS, hãy phân biệt **SRS có hoàn lại/không hoàn lại, phân tầng, trọng số, cụm, bootstrap, FPC và độ bao phủ khoảng tin cậy**, đồng thời chốt **đơn vị user_id, định nghĩa converted_7d, kỳ theo dõi và quần thể mục tiêu**. Đó là cơ sở để dùng Python hoặc R trong khám phá dữ liệu, kiểm định, thử nghiệm, phân khúc và dự báo, rồi đưa ra **khuyến nghị kinh doanh có căn cứ** thay vì kết luận quá mức từ một mẫu đơn lẻ.
