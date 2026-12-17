# Mô phỏng mẫu bằng NumPy với bộ sinh số ngẫu nhiên có thể tái lập

> **Thông điệp chính:** Mô phỏng thống kê là một thí nghiệm trên máy tính: ta phát sinh các mẫu ngẫu nhiên dưới **một mô hình xác suất đã nêu**, lặp nhiều lần, rồi phân tích phân phối của kết quả. Để có thể kiểm tra và tái lập, cần dùng bộ sinh số ngẫu nhiên `numpy.random.Generator` với seed được quản lý, đồng thời ghi lại **thuật toán sinh, thứ tự lời gọi, kích thước mẫu, số lần mô phỏng và môi trường NumPy**. Seed giúp tái hiện cùng một thí nghiệm; **seed không khiến mẫu bớt ngẫu nhiên về mặt thống kê, không bảo đảm các giả định mô hình đúng và không làm mọi phiên bản phần mềm trả ra cùng dãy số**.

Bài thuộc chương **Thực hành thống kê với Python** của module **DATA_ANALYTICS**. Theo phạm vi module, người học chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài tập trung vào cách **mô phỏng mẫu bằng NumPy để hiểu độ bất định, đánh giá phương pháp thống kê và kiểm tra quy trình phân tích**. Các trường hợp sản phẩm và dữ liệu đều là **ví dụ tổng hợp giả định**, không đại diện cho kết quả thực tế của doanh nghiệp.

## 1. Mục tiêu học tập và kết quả cần đạt

Sau bài này, bạn có thể:

1. Phân biệt **một lần lấy mẫu**, **một lần lặp mô phỏng**, **nhiều mẫu Monte Carlo**, **mô phỏng tham số**, **bootstrap** và **permutation**.
2. Dùng API mới `numpy.random.default_rng` / `Generator` thay cho trạng thái ngẫu nhiên toàn cục kiểu cũ.
3. Giải thích chính xác seed làm gì, những gì seed **không** bảo đảm, và khi nào cần chọn `PCG64` tường minh.
4. Tạo mẫu từ phân phối `binomial`, `normal`, `poisson`, `choice` và `multivariate_normal` với tham số, đơn vị, kích thước đúng.
5. Phân biệt **độ lệch chuẩn của giá trị quan sát**, **standard error của ước lượng**, **sai số Monte Carlo của kết quả mô phỏng** và **độ lệch do mô hình sai**.
6. Mô phỏng phân phối lấy mẫu, kiểm tra kỳ vọng/phương sai lý thuyết và hiện tượng trung bình của nhiều quan sát ổn định hơn quan sát đơn lẻ.
7. Tái lập các lần chạy bằng seed, code, package version, bit generator, cấu hình và provenance của dữ liệu.
8. Tách các luồng ngẫu nhiên khi mô phỏng nhiều kịch bản hoặc chạy song song bằng `SeedSequence`; tránh reset seed trong vòng lặp.
9. Dùng bootstrap/permutation và thử nghiệm A/B đơn giản một cách **đúng đơn vị ngẫu nhiên hóa**, không hứa hẹn kết luận vượt quá giả định.
10. Đọc kết quả mô phỏng để đưa ra **khuyến nghị kinh doanh có căn cứ**, gắn với giới hạn mô hình và rủi ro khi triển khai.

**Tiền đề:** biết Python cơ bản, NumPy array, trung bình, phương sai và xác suất Bernoulli. Có thể thực hành với Python 3 và NumPy; phần vẽ đồ thị dùng Matplotlib **nếu được cài đặt**. Các code block dưới đây là **mẫu thực hành, chưa được chạy trong bước biên soạn**; kết quả ngẫu nhiên chỉ được mô tả bằng kỳ vọng hoặc những khẳng định kiểm tra được từ chương trình, không bịa đầu ra của một lần chạy.

## 2. Đặt câu hỏi kinh doanh trước khi phát sinh số ngẫu nhiên

**Bối cảnh giả định:** Một ứng dụng kết nối người tìm chỗ thuê đo tỷ lệ **người truy cập đủ điều kiện phát sinh booking đã xác nhận** trong một cửa sổ quan sát chuẩn. Nhóm phân tích muốn ước lượng độ dao động tự nhiên của số booking khi mỗi kỳ có 100 lượt truy cập đủ điều kiện.

Để học mô phỏng, chốt mô hình đơn giản:

- Có **`n=100`** người truy cập đủ điều kiện trong mỗi kỳ.
- Mỗi người `i` có biến `X_i` bằng **1 nếu có booking confirmed**, 0 nếu không.
- Giả sử `X_i\sim\operatorname{Bernoulli}(p)` với **`p=0{,}12`** và các `X_i` **độc lập, cùng xác suất** trong cùng kỳ.
- Tổng số booking `Y=\sum_{i=1}^{100}X_i` có phân phối **`Y\sim\operatorname{Binomial}(100,0{,}12)`**.
- Mỗi lần mô phỏng một `Y` đại diện **một kỳ có 100 lượt truy cập**, không phải 100 kỳ khác nhau.
- Lặp **`R=20\,000`** kỳ giả lập để xem phân phối của `Y` và ước lượng các xác suất cần quan tâm.

Đây là **mô hình giáo khoa**, không được coi là sự thật: khách trong cùng chiến dịch hoặc địa bàn có thể có xác suất khác nhau và phụ thuộc lẫn nhau; người dùng có thể quay lại nhiều lần; attribution booking có thể bị trễ. Nếu các điều kiện đó có thật, **Binomial độc lập** có thể đánh giá quá thấp rủi ro.

### 2.1. Những số lý thuyết cần biết trước khi mô phỏng

Với `Y\sim\operatorname{Binomial}(n,p)`:

\[
E[Y]=np,\qquad \operatorname{Var}(Y)=np(1-p),\qquad
\operatorname{SD}(Y)=\sqrt{np(1-p)}.
\]

Thay `n=100, p=0{,}12`:

\[
\begin{aligned}
E[Y]&=100\times0{,}12=\boxed{12\ \text{booking/kỳ}},\\
\operatorname{Var}(Y)&=100\times0{,}12\times0{,}88
=\boxed{10{,}56\ \text{booking}^2},\\
\operatorname{SD}(Y)&=\sqrt{10{,}56}
\approx\boxed{3{,}25\ \text{booking/kỳ}}.
\end{aligned}
\]

Tỷ lệ chuyển đổi quan sát `\hat p=Y/100` có:

\[
E[\hat p]=0{,}12,\qquad
\operatorname{SE}(\hat p)=
\sqrt{\frac{p(1-p)}{100}}
=\sqrt{0{,}001056}\approx\boxed{0{,}03250}.
\]

`0{,}03250` tương đương **3,25 điểm phần trăm** (percentage points), không phải “3,25% tương đối”. Đây là **sampling standard error** của tỷ lệ trong **một kỳ 100 người** dưới mô hình đã nêu.

### 2.2. Sơ đồ thí nghiệm

```mermaid
flowchart TD
    A["Câu hỏi: rủi ro số booking mỗi kỳ 100 người?"] --> B["Mô hình: Y ~ Binomial(100, 0.12)"]
    B --> C["Chọn seed và Generator; lưu cấu hình"]
    C --> D["Sinh R=20.000 kỳ giả lập"]
    D --> E["Tính mean, SD, quantiles, Pr(Y>=k)"]
    E --> F["So với lý thuyết, kiểm Monte Carlo error"]
    F --> G{"Giả định i.i.d. hợp lý với dữ liệu thật?"}
    G -->|Chưa| H["Phân khúc, overdispersion, phụ thuộc, sensitivity"]
    G -->|Đủ cho câu hỏi| I["Báo cáo rủi ro kèm khoảng bất định"]
```

## 3. Khái niệm “ngẫu nhiên có thể tái lập”

Máy tính thường phát sinh **số giả ngẫu nhiên** (*pseudorandom numbers*): một **trạng thái nội bộ** và thuật toán xác định tạo dãy số trông có đặc tính thống kê tương tự ngẫu nhiên. Khi khởi tạo cùng seed và **cùng cách sử dụng** bộ sinh trong một môi trường tương thích, dãy số có thể được tái hiện.

**Seed** là đầu vào để khởi tạo trạng thái; nó không phải:
- “số ngẫu nhiên được rút ra”;
- bằng chứng dữ liệu thực được thu ngẫu nhiên;
- chỉ số chất lượng của mô hình;
- biện pháp che giấu danh tính hay bảo mật;
- bảo đảm kết quả giống nhau trên mọi NumPy version, mọi thuật toán/phân phối hoặc mọi lịch song song.

Phân biệt bốn loại “tái lập”:

| Mức | Điều cần giữ | Ý nghĩa |
|---|---|---|
| **Một tiến trình, cùng mã** | Generator khởi tạo cùng seed và thứ tự gọi | Sinh lại cùng dãy trong môi trường giống nhau |
| **Giữa các máy/chạy lại** | Thêm NumPy, Python, bit generator, dependency versions, dtype, platform | Cơ hội tái tạo **byte-for-byte** cao hơn; cần test |
| **Tái lập một kết luận thống kê** | Mô hình xác suất, `n,p,R`, cách ước lượng, seed/streams, tiêu chí | Dù khác chuỗi rút ngẫu nhiên, kết luận thống kê cần ổn định trong MC error |
| **Tái lập kết quả sản phẩm** | Thêm dữ liệu gốc, làm sạch, logic cohort, code, môi trường, version | Có thể kiểm toán toàn bộ quyết định phân tích |

**Quan trọng:** Reproducible draw ≠ valid inference. Hai nhà phân tích có thể tạo **chính xác cùng 20.000 lần mô phỏng**, nhưng nếu giả định người dùng độc lập sai thì kết luận rủi ro vẫn sai.

## 4. API nên dùng: `numpy.random.Generator`

NumPy hiện đại khuyến nghị dùng **Generator riêng cho từng thí nghiệm**, thông qua `np.random.default_rng(seed)`, thay vì điều khiển **legacy global RNG** bằng `np.random.seed(...)`.

```python
import numpy as np

SEED = 20261215
rng = np.random.default_rng(SEED)

uniform_draws = rng.random(size=5)            # [0,1)
dice = rng.integers(low=1, high=7, size=6)    # 1..6, high exclusive
coin = rng.binomial(n=1, p=0.5, size=10)     # 0/1
counts = rng.binomial(n=100, p=0.12, size=20_000)

print("Uniform shape:", uniform_draws.shape)
print("Dice shape:", dice.shape)
print("Binomial simulation shape:", counts.shape)

assert uniform_draws.shape == (5,)
assert np.all((uniform_draws >= 0) & (uniform_draws < 1))
assert np.all((dice >= 1) & (dice <= 6))
assert set(np.unique(coin)).issubset({0, 1})
assert counts.shape == (20_000,)
assert np.all((counts >= 0) & (counts <= 100))
```

**Không được bịa ra các giá trị cụ thể của `uniform_draws` hoặc `counts`.** Chúng được quyết định bởi thuật toán và môi trường khi chạy thực tế; trong bài, các `assert` chỉ kiểm tra **các điều kiện tất yếu**.

### 4.1. Chú ý `high` exclusive

`rng.integers(1,7)` rút trong **{1,2,3,4,5,6}**. Nếu dùng `rng.integers(1,6)`, mặt 6 **không bao giờ xuất hiện**. Ngược lại, `rng.random()` trả số trong **[0,1)**, khác `np.random.randint` legacy.

### 4.2. Tại sao tách Generator khỏi global state?

```python
def simulate_periods(seed: int, r: int = 20_000):
    local_rng = np.random.default_rng(seed)
    return local_rng.binomial(n=100, p=0.12, size=r)

a = simulate_periods(20261215)
b = simulate_periods(20261215)
c = simulate_periods(20261216)

assert np.array_equal(a, b)  # cùng môi trường, cùng đường đi lời gọi
# Không khẳng định a và c luôn khác ở MỌI phần tử:
# đây là hai stream được khởi tạo khác nhau.
print("Identical simulation replicated:", np.array_equal(a, b))
```

Cách này tránh việc một thư viện khác âm thầm gọi RNG toàn cục và làm thay đổi dãy số của thí nghiệm. Tuy nhiên nếu **một hàm** dùng `Generator` đã được truyền vào và ai đó gọi thêm trước nó, **trạng thái vẫn thay đổi**: phải quản lý ownership của Generator và số lần gọi.

## 5. Cùng seed có thể cho kết quả khác trong tình huống nào?

Xét hai cách sau:

```python
seed = 314159

r1 = np.random.default_rng(seed)
first = r1.integers(0, 100, size=5)
second = r1.integers(0, 100, size=5)

r2 = np.random.default_rng(seed)
replayed_first = r2.integers(0, 100, size=5)
replayed_second = r2.integers(0, 100, size=5)

assert np.array_equal(first, replayed_first)
assert np.array_equal(second, replayed_second)

# Nếu ở giữa một nhánh có lời gọi bổ sung, vị trí stream sẽ khác.
r3 = np.random.default_rng(seed)
_ = r3.integers(0, 100, size=5)
_ = r3.integers(0, 100, size=100)  # lời gọi thêm
after_extra_call = r3.integers(0, 100, size=5)
```

Hai lần lấy mẫu với **cùng một đối tượng `rng` không lặp lại cùng số**; trạng thái được tiến lên sau mỗi lần gọi. Hai đối tượng Generator **mới** với cùng seed, cùng bit generator, cùng API/distribution parameters và thứ tự gọi sẽ tái hiện dãy tương ứng **trong cùng điều kiện môi trường**.

Những thay đổi có thể phá byte-for-byte reproducibility:
- đổi **NumPy version** hoặc thuật toán dùng để biến raw bits thành mẫu của một phân phối;
- đổi `default_rng` sang một **BitGenerator** khác;
- chèn lời gọi ngẫu nhiên ở giữa, đổi số lần gọi/thứ tự;
- đổi kiểu phân phối/`size`/tham số;
- đổi lịch chạy song song, thứ tự task hoặc cách chia chunks;
- dùng một nguồn ngẫu nhiên thứ hai như module `random` của Python, PyTorch hay thư viện bên ngoài mà chưa quản lý seed của chính nguồn đó.

### 5.1. Muốn nêu rõ bit generator

Có thể chọn **`PCG64` tường minh**:

```python
import numpy as np

SEED = 314159
rng_a = np.random.Generator(np.random.PCG64(SEED))
rng_b = np.random.Generator(np.random.PCG64(SEED))

a = rng_a.integers(0, 1_000_000, size=100)
b = rng_b.integers(0, 1_000_000, size=100)
assert np.array_equal(a, b)
```

Việc chỉ định `PCG64` giúp xác định **thuật toán bit generator** thay vì phụ thuộc mặc định có thể thay đổi. Nhưng **không suy ra** rằng tất cả các hàm phân phối ở mức `Generator` có cam kết tương thích vĩnh viễn qua các bản NumPy. Muốn khả năng kiểm chứng cao: lưu **`numpy.__version__`, Python version, bit generator, seed, code revision, parameter config, platform** và có kiểm thử tái lập trên môi trường được pin.

**Hạt giống seed không phải password**. PRNG này **không dùng để sinh token bảo mật, mã OTP, khóa phiên hay dữ liệu nhạy cảm**; những nhiệm vụ đó cần nguồn ngẫu nhiên mật mã chuyên dụng (`secrets` hoặc thư viện bảo mật).

## 6. Bảng chọn phân phối và mẫu của NumPy

| Câu hỏi | Mô hình | Hàm `Generator` | Tham số cần giữ |
|---|---|---|---|
| Một người có chuyển đổi? | Bernoulli | `rng.binomial(1,p,size=...)` | `p` |
| Trong `n` người có bao nhiêu người chuyển đổi? | Binomial | `rng.binomial(n,p,size=...)` | `n,p`, giả định độc lập |
| Số yêu cầu đến theo một khoảng | Poisson | `rng.poisson(lam,size=...)` | `lam` kỳ vọng trên khoảng, giả định Poisson |
| Sai số đo lường gần đối xứng | Normal | `rng.normal(loc,scale,size=...)` | `loc=\mu`, `scale=\sigma` |
| Rút người từ danh sách dữ liệu | Sampling / bootstrap | `rng.choice(array,size,replace=...)` | Có/không hoàn lại, xác suất, unit |
| Thứ tự ngẫu nhiên hoán vị | Permutation | `rng.permutation(array)` | Đơn vị hoán vị đúng thiết kế |
| Hai đại lượng tương quan | Multivariate normal | `rng.multivariate_normal(mean,cov,size=...)` | Vector kỳ vọng và ma trận hiệp phương sai |
| Số lần chuyển đổi theo các loại loại trừ nhau | Multinomial | `rng.multinomial(n,pvals,size=...)` | Tổng xác suất =1, tổng count=n |

### 6.1. `size` là số lần rút, không phải quy mô người trong mỗi kỳ

```python
rng = np.random.default_rng(12345)

# 5 kỳ, mỗi kỳ có 100 người; mỗi phần tử là SỐ booking/kỳ.
by_period = rng.binomial(n=100, p=0.12, size=5)
assert by_period.shape == (5,)

# 5 kỳ × 100 người; mỗi phần tử là chuyển đổi 0/1 từng người.
by_person = rng.binomial(n=1, p=0.12, size=(5, 100))
totals_from_person = by_person.sum(axis=1)
assert totals_from_person.shape == (5,)
```

**Không kỳ vọng `by_period` và `totals_from_person` giống nhau từng giá trị:** hai cách dùng **các lời gọi/đường đi RNG khác nhau**, nhưng nếu mô hình độc lập đúng, chúng tạo cùng **phân phối lý thuyết** `Binomial(100,0.12)`.

### 6.2. Những tham số dễ bị hiểu sai

- `rng.normal(loc=100,scale=15)`: `scale=15` là **độ lệch chuẩn**, không phải phương sai 225.
- `rng.poisson(lam=8)`: `lam=8` là **số biến cố kỳ vọng trong mỗi khoảng đã chọn**, không phải “8%”.
- `rng.binomial(n=100,p=0.12)`: `p` là xác suất trong [0,1], không phải 12.
- `rng.choice(...,replace=False)`: không hoàn lại; nếu yêu cầu `size` lớn hơn tổng phần tử có sẵn sẽ lỗi khi không được phép rút trùng.
- `rng.multivariate_normal`: ma trận hiệp phương sai phải phù hợp cấu trúc biến, đối xứng và nửa xác định dương về lý thuyết.

## 7. Mô phỏng 20.000 kỳ từ mô hình Binomial

Lập một báo cáo có thể tái lập:

```python
import numpy as np

config = {
    "seed": 20261215,
    "n_visitors": 100,
    "conversion_probability": 0.12,
    "n_replications": 20_000,
}
rng = np.random.default_rng(config["seed"])
Y = rng.binomial(
    n=config["n_visitors"],
    p=config["conversion_probability"],
    size=config["n_replications"],
)

simulated_mean = Y.mean()
simulated_sd = Y.std(ddof=1)
simulated_variance = Y.var(ddof=1)
simulated_conversion_rate = simulated_mean / config["n_visitors"]

n = config["n_visitors"]
p = config["conversion_probability"]
theory_mean = n * p
theory_variance = n * p * (1 - p)
theory_sd = np.sqrt(theory_variance)

print({
    "sim_mean": simulated_mean,
    "theory_mean": theory_mean,
    "sim_sd": simulated_sd,
    "theory_sd": theory_sd,
    "sim_variance": simulated_variance,
    "theory_variance": theory_variance,
    "sim_rate": simulated_conversion_rate,
})

assert Y.shape == (20_000,)
assert Y.dtype.kind in ("i", "u")
assert np.all(Y >= 0) and np.all(Y <= 100)
assert theory_mean == 12.0
assert np.isclose(theory_variance, 10.56)
assert np.isclose(theory_sd, np.sqrt(10.56))
```

**Kết quả lý thuyết chính xác** là kỳ vọng 12, phương sai 10,56, SD xấp xỉ 3,25. **Không ghi “kết quả mô phỏng bằng đúng 12”**: trung bình `Y.mean()` sẽ dao động quanh 12, còn phương sai mẫu thay đổi theo seed và `R`.

### 7.1. Vì sao `ddof=1`?

`np.var(Y,ddof=0)` chia tổng bình phương lệch cho `R`, là phương sai của **tập 20.000 giá trị giả lập đang có**. `np.var(Y,ddof=1)` chia cho `R-1`, là ước lượng phương sai tổng thể **không chệch dưới i.i.d. và phương sai hữu hạn**. Với `R=20.000` khác biệt nhỏ, nhưng phân biệt đơn vị và ý nghĩa thống kê rất quan trọng. `np.std(...,ddof=1)` là căn phương sai mẫu; **bản thân sample SD không nói chung không chệch hoàn toàn** cho population SD.

### 7.2. Vẽ histogram đúng đơn vị

```python
import matplotlib.pyplot as plt

fig, ax = plt.subplots(figsize=(7, 4))
bins = np.arange(-0.5, 101.5, 1.0)
ax.hist(Y, bins=bins, density=True)
ax.axvline(theory_mean, linestyle="--",
           label="Lý thuyết E[Y] = 12")
ax.set_xlabel("Booking confirmed trong 100 lượt / kỳ")
ax.set_ylabel("Tần suất xác suất xấp xỉ")
ax.set_title("20.000 kỳ giả lập: Binomial(100, 0.12)")
ax.legend()
plt.show()
```

**Chú ý:** Histogram là phân phối **số booking `Y` qua nhiều kỳ**, không phải phân phối **trung bình của 20.000 kỳ**. Hình chỉ có ý nghĩa trong mô hình độc lập cùng `p` đã nêu; không chứng minh bộ dữ liệu thật có Binomial distribution.

## 8. Ba độ bất định khác nhau phải phân biệt

| Đại lượng | Công thức/ý nghĩa | Giá trị minh họa |
|---|---|---|
| **Biến động thực giữa các kỳ `Y`** | `SD(Y)=\sqrt{np(1-p)}` | **≈3,25 booking/kỳ** |
| **SE của tỷ lệ một kỳ `\hat p=Y/n`** | `\sqrt{p(1-p)/n}` | **≈0,03250 = 3,25 điểm phần trăm** |
| **Monte Carlo SE của trung bình 20.000 lần mô phỏng** | `SD(Y)/\sqrt R` | **≈3,25/√20.000 ≈ 0,023 booking** |

Monte Carlo SE nhỏ **không** có nghĩa mỗi kỳ kinh doanh “sai tối đa 0,023 booking”. Nó nói rằng **ước lượng trung bình kỳ vọng từ 20.000 mô phỏng** ít nhiễu ngẫu nhiên hơn một kỳ đơn lẻ.

\[
\underbrace{\operatorname{SD}(Y)}_{\text{độ dao động kỳ}}
\approx3{,}25,\qquad
\underbrace{\operatorname{MCSE}(\overline Y_R)}_{\text{độ dao động mean qua lần chạy mô phỏng}}
=\sqrt{\frac{10{,}56}{20\,000}}
\approx\boxed{0{,}02298}.
\]

**Monte Carlo SE** giảm khoảng `1/\sqrt R` nếu số lần mô phỏng độc lập hiệu dụng đủ lớn. Tăng `R` từ 20.000 lên 80.000 làm **MCSE của mean giảm xấp xỉ 2 lần**; nó **không sửa** giả định conversion probability sai, không tạo thêm quan sát khách thật và không giải quyết bias của dữ liệu thu thập.

### 8.1. Một phép kiểm chất lượng không nên quá chặt

```python
rng = np.random.default_rng(20261215)
draws = rng.binomial(100, 0.12, size=20_000)
theory_mcse = np.sqrt(10.56 / 20_000)
estimated_mcse = draws.std(ddof=1) / np.sqrt(draws.size)

print("Mean:", draws.mean())
print("Estimated MCSE:", estimated_mcse)
print("Theoretical MCSE:", theory_mcse)

# Chỉ là QA xác suất, KHÔNG assert draws.mean()==12.
# Một ngưỡng mềm (ví dụ |mean-12| <= 5*theory_mcse)
# vẫn có xác suất rất nhỏ bị vượt dù RNG đúng.
```

Một kiểm tra chất lượng thống kê dựa vào threshold `k\times MCSE` có **xác suất báo động giả**, không phải bất biến phần mềm. `assert np.array_equal` ở mục 4 là **bất biến tái lập trong cùng điều kiện**; `assert abs(draws.mean()-12)<...` là **kiểm định xác suất**, không nên dùng như một “định lý luôn đúng”.

## 9. Rút một mẫu người từ dữ liệu thật: hoàn lại và không hoàn lại

Giả sử có **6 người dùng giả định**, mỗi người có một giá trị spend (nghìn VND):

```python
import numpy as np

user_ids = np.array(["u1", "u2", "u3", "u4", "u5", "u6"])
spend_k = np.array([10, 12, 15, 20, 25, 30], dtype=float)
rng = np.random.default_rng(20261215)

# Chọn 3 người KHÔNG hoàn lại: ba người khác nhau.
selected_indices = rng.choice(
    len(user_ids), size=3, replace=False
)
assert len(np.unique(selected_indices)) == 3

# Chọn 6 quan sát CÓ hoàn lại (kiểu bootstrap):
bootstrap_indices = rng.choice(
    len(user_ids), size=len(user_ids), replace=True
)
bootstrap_sample = spend_k[bootstrap_indices]
assert bootstrap_sample.shape == (6,)
```

- **Không hoàn lại** phù hợp khi lấy người duy nhất từ một danh sách hữu hạn, giả định mỗi người có xác suất chọn theo thiết kế.
- **Có hoàn lại** là cơ chế của bootstrap phi tham số; một người/giá trị có thể xuất hiện nhiều lần trong một mẫu tái lấy.
- **Không được gọi** một mẫu bootstrap với lặp ID là “6 khách hàng độc lập mới”. Bootstrap mô phỏng sự bất định của một ước lượng từ **mẫu quan sát có sẵn**, không tạo thêm thông tin nghiệp vụ thật.
- Nếu sampling không đều, phải mô tả `p=weights`, phân tầng, cụm hoặc xác suất chọn; `rng.choice` với default uniform **không tự tái tạo** thiết kế khảo sát phức tạp.

**Lưu ý về dữ liệu:** 6 giá trị trên là ví dụ độc lập với cohort 100 người trong mục 2–8. Không cộng chúng vào tổng booking giả lập.

## 10. Bootstrap: mô phỏng độ bất định của ước lượng từ mẫu quan sát

**Bootstrap phi tham số** rút lại những quan sát đã có **với hoàn lại** để gần đúng **phân phối lấy mẫu của một thống kê**. Nó khác việc biết sẵn mô hình `Binomial(100,0.12)` rồi phát sinh dữ liệu từ phân phối đó.

Tiếp tục **ví dụ độc lập** ở mục 9 với sáu giá trị chi tiêu:

\[
x=(10,12,15,20,25,30)\quad(\text{nghìn VND}),
\qquad \bar x=\frac{112}{6}\approx18{,}67.
\]

Một lần bootstrap:
1. Từ mẫu sáu người, rút `n=6` quan sát **có hoàn lại**, người có thể xuất hiện nhiều lần.
2. Tính trung bình `\bar x^*`.
3. Lặp `B=10\,000` lần để tạo phân phối `\bar x^*`, tính bootstrap SE và phân vị.

```python
import numpy as np

x = np.array([10, 12, 15, 20, 25, 30], dtype=float)
B = 10_000
rng = np.random.default_rng(20261215)

bootstrap_samples = rng.choice(
    x, size=(B, len(x)), replace=True
)
bootstrap_means = bootstrap_samples.mean(axis=1)

point_estimate = x.mean()
bootstrap_se = bootstrap_means.std(ddof=1)
percentile_interval = np.quantile(
    bootstrap_means, [0.025, 0.975]
)

assert bootstrap_samples.shape == (10_000, 6)
assert bootstrap_means.shape == (10_000,)
assert np.isclose(point_estimate, 112 / 6)
assert percentile_interval[0] <= percentile_interval[1]

print("Sample mean:", point_estimate)
print("Bootstrap SE:", bootstrap_se)
print("Bootstrap percentile endpoints:", percentile_interval)
```

**Không bịa ra endpoints** khi chưa chạy code; chúng phụ thuộc dãy số đã sinh. Với **n=6**, percentile interval có thể thiếu độ bao phủ mong muốn nếu dữ liệu bị lệch, nhiều ngoại lệ hoặc không đại diện. Bootstrap **không tạo thêm sáu khách thật** và không tự sửa selection bias.

### 10.1. Kiểm tra kỳ vọng bootstrap bằng đại số

Lấy phân phối thực nghiệm đặt xác suất `1/6` trên mỗi quan sát. Điều kiện trên mẫu gốc:

\[
E_*(\bar X^*)=\bar x=\frac{112}{6}.
\]

Phương sai có điều kiện của bootstrap mean khi rút i.i.d. từ phân phối thực nghiệm:

\[
\operatorname{Var}_*(\bar X^*)=
\frac{1}{n}\left[
\frac{1}{n}\sum_{i=1}^n(x_i-\bar x)^2
\right].
\]

Dấu `*` thể hiện tính toán **có điều kiện trên dữ liệu đã quan sát**; nó **không phải** kỳ vọng của chi tiêu khách hàng toàn thị trường.

### 10.2. Không bootstrap từng dòng nếu đơn vị thực là cụm

Nếu dữ liệu gốc là nhiều giao dịch từ cùng một người, bootstrap từng giao dịch như i.i.d. sẽ làm SE quá nhỏ. Nên lấy mẫu **theo user_id** (cluster bootstrap) khi người dùng là đơn vị tương đối độc lập; dữ liệu chuỗi thời gian có tự tương quan có thể cần **block bootstrap** với độ dài block có lý do. Phương pháp resampling phải khớp **thiết kế lấy mẫu/đơn vị ngẫu nhiên hóa**, không chọn chỉ vì API tiện.

## 11. Mô phỏng xác suất vượt ngưỡng cho vận hành

Trở về **mô hình chính** `Y\sim Binomial(100,0.12)`. Giả sử quản lý muốn biết xác suất có **ít nhất 17 booking trong một kỳ 100 lượt** nếu mô hình đúng:

\[
q=P(Y\ge17),\qquad
\hat q_R=\frac1R\sum_{r=1}^{R}\mathbf1(Y_r\ge17).
\]

`\hat q_R` là ước lượng **xác suất theo mô hình**, không tự là xác suất quá tải thực tế.

```python
import math
import numpy as np

n, p, R = 100, 0.12, 20_000
cutoff = 17
rng = np.random.default_rng(20261215)

Y = rng.binomial(n=n, p=p, size=R)
tail = Y >= cutoff
q_hat = tail.mean()
mcse_q = np.sqrt(q_hat * (1 - q_hat) / R)

# Đối chiếu xác suất lý thuyết Binomial:
q_exact = sum(
    math.comb(n, k) * p**k * (1-p)**(n-k)
    for k in range(cutoff, n+1)
)
assert Y.shape == (R,)
assert 0 <= q_hat <= 1
assert 0 <= q_exact <= 1

print("Simulated probability:", q_hat)
print("Analytical probability:", q_exact)
print("Estimated Monte Carlo SE:", mcse_q)
```

Nếu `q` rất nhỏ, `R` lần mô phỏng có thể không gặp **một biến cố nào** và cho `q_hat=0` dù `q>0`. Khi đó `\sqrt{\hat q(1-\hat q)/R}=0` **không chứng minh ước lượng chính xác tuyệt đối**. Cần khoảng tỷ lệ nhị thức, tăng `R`, công thức phân phối hoặc mô phỏng biến cố hiếm. **Không** áp dụng khoảng chuẩn `q_hat ±1.96 MCSE` máy móc khi số biến cố rất ít.

### 11.1. Báo cáo đúng điều kiện

> “Theo **mô hình Binomial độc lập** với `n=100` và `p=0.12` đã giả định, xác suất một kỳ có ít nhất 17 booking được ước lượng bằng Monte Carlo hoặc tính từ xác suất nhị thức. Chỉ tiêu chưa bao gồm bất định của chính `p`, biến động lượng truy cập, tính mùa vụ, thay đổi kênh và tác động tương quan của chiến dịch.”

## 12. Luật số lớn và định lý giới hạn trung tâm trong mô phỏng

**Luật số lớn (LLN)**: Khi `Y_1,\ldots,Y_R` i.i.d. với `E[Y_r]=12`, trung bình `\overline Y_R` tiến gần 12 khi số lần mô phỏng `R` lớn.

**CLT của trung bình các replicate**, dưới điều kiện phương sai hữu hạn:

\[
\frac{\sqrt R(\overline Y_R-12)}{\sqrt{10.56}}
\overset{d}{\longrightarrow}N(0,1).
\]

Điều này cho `MCSE(\bar Y_R)\approx\sqrt{10.56/R}` và giải thích vì sao **tăng số lần mô phỏng** làm ước lượng trung bình ổn định hơn. **CLT không nói từng `Y` phải phân phối chuẩn**, cũng không nói chúng ta thu thêm khách thực tế.

```python
import numpy as np
import matplotlib.pyplot as plt

rng = np.random.default_rng(20261215)
Y = rng.binomial(n=100, p=0.12, size=20_000)
cumulative_mean = (
    np.cumsum(Y, dtype=np.float64)
    / np.arange(1, Y.size + 1)
)

fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(np.arange(1, Y.size + 1), cumulative_mean)
ax.axhline(12, linestyle="--", label="Theoretical mean 12")
ax.set_xscale("log")
ax.set_xlabel("Số lần mô phỏng đã tích lũy")
ax.set_ylabel("Trung bình booking/kỳ")
ax.set_title("Trung bình mô phỏng hội tụ trong nghĩa thống kê")
ax.legend()
plt.show()
```

**Không kỳ vọng đường trung bình sai số giảm đơn điệu** khi thêm từng replicate. LLN mô tả giới hạn xác suất, không bảo đảm mọi bước chạy đều “gần 12 hơn” bước trước.

### 12.1. Phân biệt tăng `n` và tăng `R`

- Tăng `n` từ 100 lên 400 **người trong một kỳ** giảm sampling SE của tỷ lệ `\hat p` khoảng **2 lần** trong mô hình i.i.d.
- Tăng `R` từ 20.000 lên 80.000 **kỳ mô phỏng** giảm MCSE của **ước lượng kỳ vọng** khoảng **2 lần**, nhưng **không giảm biến động của một kỳ `n=100`**.

Đây là **hai câu hỏi** về uncertainty khác nhau, không được dùng chung mẫu số.

## 13. Sampling distribution khi kích thước mẫu thay đổi

Với `X_i\sim Bernoulli(0.12)` độc lập, tỷ lệ `\hat p_n=Y/n` có:

\[
SE(\hat p_n)=\sqrt{\frac{0.12(1-0.12)}{n}}.
\]

| Số người `n`/kỳ | SE lý thuyết của `\hat p` | Quy đổi ra điểm phần trăm |
|---|---:|---:|
| **20** | **≈0,07266** | **≈7,27 điểm %** |
| **100** | **≈0,03250** | **≈3,25 điểm %** |
| **500** | **≈0,01453** | **≈1,45 điểm %** |

`n` lớn hơn giúp tỷ lệ từng mẫu tập trung hơn quanh `p` **nếu mô hình i.i.d. đúng**; không tự chữa bias do lựa chọn mẫu hoặc xác nhận booking sai.

```python
import numpy as np

rng = np.random.default_rng(20261215)
p, R = 0.12, 10_000
rate_draws = {}

for n in (20, 100, 500):
    rates = rng.binomial(n=n, p=p, size=R) / n
    rate_draws[n] = rates
    theoretical_se = np.sqrt(p * (1-p) / n)
    empirical_se = rates.std(ddof=1)
    print({
        "n": n, "theoretical_se": theoretical_se,
        "empirical_se": empirical_se,
        "mean_rate": rates.mean()
    })

assert all(x.shape == (R,) for x in rate_draws.values())
```

Vòng lặp dùng **một Generator liên tục** cho ba `n`, nghĩa mỗi scenario tiêu thụ một đoạn khác nhau của stream. Nếu cần các scenario có stream riêng **và không bị ảnh hưởng bởi thứ tự chạy**, dùng `SeedSequence` ở mục 16.

## 14. Mô hình không đồng nhất: mô phỏng phân khúc

**Kịch bản độc lập**, không thay mô hình chính `p=0.12`: Trong mỗi kỳ có 20 người nhóm A với `p_A=0.30` và 80 người nhóm B với `p_B=0.10`, kết quả độc lập giữa người dùng **có điều kiện trên nhóm**, số người mỗi nhóm cố định.

\[
Y_A\sim Binomial(20,0.30),\quad Y_B\sim Binomial(80,0.10),
\quad Y=Y_A+Y_B.
\]

\[
E[Y]=20(0.30)+80(0.10)=\boxed{14},
\]

\[
Var(Y)=20(0.30)(0.70)+80(0.10)(0.90)
=4.20+7.20=\boxed{11.40}.
\]

Tỷ lệ chuyển đổi chung là trung bình **theo quy mô nhóm**:

\[
p_{\mathrm{pooled}}=\frac{20(0.30)+80(0.10)}{100}
=\boxed{0.14}.
\]

Nhưng **không mặc nhiên coi `Y\sim Binomial(100,0.14)`**: mô hình đồng nhất này có phương sai `100(0.14)(0.86)=\boxed{12.04}`, trong khi mô hình **20/80 cố định** là `11.40`. Nếu composition biến động theo kỳ hoặc có chiến dịch tác động cùng lúc lên nhiều khách, phương sai lại khác. Cùng mean **không bảo đảm cùng phân phối**.

```python
import numpy as np

rng = np.random.default_rng(20261215)
R = 20_000

A = rng.binomial(n=20, p=0.30, size=R)
B = rng.binomial(n=80, p=0.10, size=R)
total = A + B

assert total.shape == (R,)
assert np.all(total >= 0) and np.all(total <= 100)

print({
    "theory_mean": 14.0,
    "theory_variance": 11.4,
    "sim_mean": total.mean(),
    "sim_variance": total.var(ddof=1)
})
```

**Không** dùng trung bình không trọng số `(0.30+0.10)/2=0.20` làm tỷ lệ chung của một cơ sở có 20/80 người. Và **không cộng 14 booking kỳ vọng của kịch bản này với 12 booking của mô hình chính**.

### 14.1. Ví dụ Poisson và kiểm tra overdispersion

Nếu số yêu cầu hỗ trợ mỗi giờ `K\sim Poisson(8)`:

\[
E[K]=Var(K)=8.
\]

```python
rng = np.random.default_rng(20261215)
arrivals = rng.poisson(lam=8, size=10_000)

assert arrivals.min() >= 0
print("Mean:", arrivals.mean())
print("Variance:", arrivals.var(ddof=1))
```

Nếu dữ liệu thật có `Var(K)>E[K]` rõ rệt vì khung giờ cao điểm hoặc shared shocks, Poisson đơn giản có thể đánh giá **thiếu overdispersion**. Cần kiểm tra negative-binomial, mixture hoặc mô hình theo giờ/địa bàn nếu phù hợp; không ép Poisson chỉ vì hàm sinh mẫu tiện. Đây là **ví dụ độc lập**, không trộn với booking từ 100 người.

## 15. Mô phỏng A/B: type I error và power của quy trình giả định

Mô phỏng dùng được để hỏi “phương pháp kiểm định sẽ bác bỏ bao nhiêu lần **nếu các giả định đúng**?”, không thay thế ngẫu nhiên hóa thật.

**Kịch bản độc lập:**
- Randomize theo **user**, hai nhóm độc lập, `n_A=n_B=1000`.
- Dưới null: `p_A=p_B=0.12`.
- Dưới alternative: `p_A=0.12` và `p_B=0.15`.
- Kiểm định z hai tỷ lệ, hai phía, ngưỡng danh nghĩa `|z|>1.96`.
- Một replicate tương ứng **một thí nghiệm hoàn chỉnh**.

\[
z=\frac{\hat p_B-\hat p_A}{
\sqrt{\hat p_{\mathrm{pool}}(1-\hat p_{\mathrm{pool}})
(1/n_A+1/n_B)}},
\qquad
\hat p_{\mathrm{pool}}=\frac{X_A+X_B}{n_A+n_B}.
\]

`Pr(\text{reject }H_0\mid H_0)` là **type I error**; `Pr(\text{reject }H_0\mid p_B=0.15)` là **power theo alternative giả định**.

```python
import numpy as np

ROOT = 20261215
null_seed, alt_seed = np.random.SeedSequence(ROOT).spawn(2)
null_rng = np.random.default_rng(null_seed)
alt_rng = np.random.default_rng(alt_seed)

R = 20_000
N_ARM = 1_000
Z_CUTOFF = 1.96

def two_prop_rejections(rng, p_a, p_b, R):
    a = rng.binomial(N_ARM, p_a, size=R)
    b = rng.binomial(N_ARM, p_b, size=R)
    rate_a, rate_b = a / N_ARM, b / N_ARM
    pooled = (a+b) / (2*N_ARM)
    se0 = np.sqrt(pooled*(1-pooled)*(2/N_ARM))

    # Nếu SE null bằng 0, dùng quy tắc phù hợp hơn trong
    # triển khai thực tế. Với p~0.12, n=1000 rất hiếm.
    valid = se0 > 0
    z = np.zeros(R, dtype=float)
    z[valid] = (
        (rate_b[valid]-rate_a[valid]) / se0[valid]
    )
    return valid & (np.abs(z) > Z_CUTOFF)

null_rejections = two_prop_rejections(
    null_rng, 0.12, 0.12, R
)
alt_rejections = two_prop_rejections(
    alt_rng, 0.12, 0.15, R
)

type1_estimate = null_rejections.mean()
power_estimate = alt_rejections.mean()
print("Estimated type I error:", type1_estimate)
print("Estimated power:", power_estimate)

assert null_rejections.shape == (R,)
assert alt_rejections.shape == (R,)
assert 0 <= type1_estimate <= 1
assert 0 <= power_estimate <= 1
```

**Không bịa các giá trị `type1_estimate` hoặc `power_estimate` khi chưa chạy code.** Type I error có thể **gần 5%** khi mô hình null và xấp xỉ z phù hợp, nhưng số mô phỏng hữu hạn vẫn dao động; power phụ thuộc giả định effect size, cỡ mẫu và thiết kế.

Nếu randomization theo **cửa hàng/cụm** nhưng code giả độc lập theo user, SE có thể quá nhỏ. Nếu xem p-value liên tục và dừng sớm khi `p<0.05`, phải mô phỏng/thiết kế **sequential test** chứ không dùng fixed horizon. Nhiều metric/segment cần kiểm soát multiplicity. Simulation `p_B=0.15` **không chứng minh** treatment sẽ đạt 15% trong thực địa.

## 16. Tách các luồng ngẫu nhiên với `SeedSequence`

Dùng **child seeds** từ một root seed cho các kịch bản thay vì để mọi thành phần tiêu thụ cùng global stream:

```python
import numpy as np

parent = np.random.SeedSequence(20261215)
children = parent.spawn(3)
rng_baseline = np.random.default_rng(children[0])
rng_stress = np.random.default_rng(children[1])
rng_bootstrap = np.random.default_rng(children[2])

base = rng_baseline.binomial(100, 0.12, size=10)
stress = rng_stress.binomial(100, 0.20, size=10)
idx = rng_bootstrap.integers(0, 6, size=10)

# Khởi tạo lại root seed và thứ tự spawn để replay.
again = np.random.SeedSequence(20261215).spawn(3)
base_again = np.random.default_rng(
    again[0]
).binomial(100, 0.12, size=10)

assert np.array_equal(base, base_again)
assert base.shape == stress.shape == idx.shape == (10,)
```

**Không** suy rằng hai stream độc lập toán học chỉ vì hai mảng có vẻ khác nhau. `SeedSequence` trộn entropy và thiết kế cho nhiều stream với xác suất trùng rất nhỏ; hãy sử dụng cơ chế spawn chính thức và version hóa mapping.

### 16.1. Thứ tự `spawn` cũng là một phần của cấu hình

Nếu ban đầu `children[0]` là baseline nhưng sau này developer chèn một scenario trước nó, baseline có thể nhận stream khác. Gắn **mã số scenario ổn định** giúp mapping bền hơn:

```python
def named_rng(root_seed, scenario_code):
    seq = np.random.SeedSequence([root_seed, scenario_code])
    return np.random.Generator(np.random.PCG64(seq))

a1 = named_rng(20261215, 101)
a2 = named_rng(20261215, 101)
b = named_rng(20261215, 202)

assert np.array_equal(
    a1.binomial(100, 0.12, size=100),
    a2.binomial(100, 0.12, size=100)
)
```

`101` và `202` là mã scenario **do người phân tích đặt trong ví dụ**, không phải mã chuẩn NumPy. Cần lưu danh sách mã, tránh dùng process ID/time system nếu cần chạy lại.

## 17. Tái lập khi chia mô phỏng thành nhiều block

Để chạy song song mà **không phụ thuộc worker nào xử lý trước**, cố định một `block_id` cho mỗi khối replicate. Mỗi block nhận `SeedSequence([master,experiment_code,block_id])`.

```python
import numpy as np

MASTER = 20261215
EXPERIMENT = 700
BLOCK_SIZE = 1_000
N_BLOCKS = 20

def draw_block(block_id):
    seq = np.random.SeedSequence(
        [MASTER, EXPERIMENT, block_id]
    )
    rng = np.random.Generator(np.random.PCG64(seq))
    return rng.binomial(100, 0.12, size=BLOCK_SIZE)

blocks = {i: draw_block(i) for i in range(N_BLOCKS)}
Y = np.concatenate([blocks[i] for i in range(N_BLOCKS)])
reverse_blocks = {
    i: draw_block(i) for i in reversed(range(N_BLOCKS))
}
replay = np.concatenate(
    [reverse_blocks[i] for i in range(N_BLOCKS)]
)

assert Y.shape == (20_000,)
assert np.array_equal(Y, replay)
```

**Đây là code chạy tuần tự để minh họa**; khi phân phối lên workers, gán `block_id` như một identity ổn định và tập hợp kết quả theo ID, không theo thứ tự scheduler. Nếu đổi **kích thước block, số block hoặc phép phát sinh**, dãy của từng replicate có thể thay đổi; ghi lại các thông số đó.

### 17.1. Khôi phục trạng thái giữa luồng

```python
import copy
import numpy as np

rng = np.random.Generator(np.random.PCG64(12345))
_ = rng.binomial(100, 0.12, size=50)

saved_state = copy.deepcopy(rng.bit_generator.state)
continued = rng.binomial(100, 0.12, size=100)

restored = np.random.Generator(np.random.PCG64())
restored.bit_generator.state = saved_state
replayed = restored.binomial(100, 0.12, size=100)

assert np.array_equal(continued, replayed)
```

Checkpoint state **khác** việc tạo lại seed đầu và bỏ qua 50 lượt; state phụ thuộc loại bit generator và môi trường tương thích. Không công khai checkpoint nếu code sử dụng nguồn/biến nhạy cảm.

### 17.2. Kết quả thống kê tổng hợp có thể lệch vài bit

Phép cộng `float64` có thể thay đổi chữ số cuối khi thứ tự reduction thay đổi trong môi trường song song, **ngay cả khi raw draws giống nhau**. Phân biệt:
- **Raw-draw reproducibility**;
- **Aggregation reproducibility**;
- **Statistical stability** của quyết định.

Với số dấu phẩy động, nên kiểm tra `np.isclose` và dung sai có lý do thay vì dựa vào `==` cho các số suy ra qua nhiều phép cộng; lưu cả cách gom khối, dtype và environment.

## 18. Common random numbers: giống nhau có chủ đích, không phải nhóm độc lập

Khi so **hai chính sách dưới cùng cú sốc giả định**, có thể dùng **common random numbers (CRN)** để giảm độ nhiễu của chênh lệch mô phỏng. Đây là **variance reduction có chủ đích**, khác với việc vô tình sử dụng chung seed và gọi hai mẫu là độc lập.

**Ví dụ độc lập:** Rút một `U\sim Uniform(0,1)` cho mỗi replicate; kịch bản A thành công nếu `U<0.12`, B thành công nếu `U<0.15`.

```python
import numpy as np

rng = np.random.default_rng(20261215)
u = rng.random(50_000)
a = (u < 0.12).astype(np.int8)
b = (u < 0.15).astype(np.int8)
delta = b - a

assert a.shape == b.shape == delta.shape == (50_000,)
assert np.all((delta == 0) | (delta == 1))
print("Estimated scenario difference:", delta.mean())
```

Với coupling này, `E[B-A]=0.15-0.12=\boxed{0.03}`, tức 3 điểm phần trăm, nhưng `delta.mean()` **không phải luôn bằng chính xác 0.03**.

CRN có thể giúp so scenario khi môi trường giả lập có **cú sốc chung hợp lý**. Nó **không chứng minh** một người trong A/B thật sẽ luôn hưởng lợi từ B; potential outcomes của cùng user không quan sát đồng thời. Nếu mục tiêu là mô phỏng **hai nhóm độc lập**, phải dùng thiết kế phát sinh hai nhóm thích hợp, không dùng cùng `U` rồi giả vờ độc lập.

## 19. Permutation test khác bootstrap

| Kỹ thuật | Cơ chế | Câu hỏi thường trả lời |
|---|---|---|
| **Parametric simulation** | Rút từ mô hình `P_\theta` đã giả định | Biến động của kết quả dưới model? |
| **Bootstrap** | Rút lại observations có hoàn lại | SE/interval của thống kê từ mẫu hiện có? |
| **Permutation** | Hoán đổi labels/assignments theo thiết kế | Kết quả quan sát bất thường cỡ nào dưới null? |

**Ví dụ độc lập:** Nhóm A có **3/10** user chuyển đổi, B có **6/10** user chuyển đổi. Chênh lệch quan sát `0.6-0.3=\boxed{0.30}`. Giả sử **randomization theo user** và labels exchangeable dưới sharp null.

```python
import numpy as np

a = np.array([1]*3 + [0]*7)
b = np.array([1]*6 + [0]*4)
observed = b.mean() - a.mean()
all_outcomes = np.concatenate([a, b])

R = 20_000
rng = np.random.default_rng(20261215)
extreme_count = 0

for _ in range(R):
    x = rng.permutation(all_outcomes)
    permuted_diff = x[10:].mean() - x[:10].mean()
    if abs(permuted_diff) >= abs(observed) - 1e-12:
        extreme_count += 1

# Monte Carlo correction; không báo p-value bằng 0
# chỉ vì R hoán vị không gặp trường hợp cực đoan.
p_value_mc = (extreme_count + 1) / (R + 1)

assert np.isclose(observed, 0.30)
assert 0 < p_value_mc <= 1
print("Monte Carlo permutation p-value:", p_value_mc)
```

**Không bịa p-value cụ thể khi chưa chạy code.** Randomization inference cần hoán vị **đúng đơn vị và ràng buộc phân bổ ban đầu**. Nếu thí nghiệm ngẫu nhiên hóa theo cửa hàng, phải hoán vị **cluster**, không từng giao dịch. Với dữ liệu nhóm quan sát tự chọn, permutation không tự loại bỏ confounding. Và p-value nhỏ **không** chứng minh effect size lớn hay có ý nghĩa kinh doanh.

## 20. Khoảng dự báo cho một kỳ khác khoảng Monte Carlo cho mean

Với mô hình `Y\sim Binomial(100,0.12)` và `R=20\,000`:

**Monte Carlo SE của mean mô phỏng**:

\[
MCSE(\bar Y_R)\approx\sqrt{10.56/20000}
\approx\boxed{0.02298\ \text{booking}}.
\]

Một khoảng **xấp xỉ mô tả độ nhiễu của mean mô phỏng** có half-width:

\[
1.96\times0.02298\approx\boxed{0.045\ \text{booking}}.
\]

**Không được nói** 95% các kỳ thực tế có số booking trong `12\pm0.045`. Đây là **độ chính xác của phương pháp ước lượng kỳ vọng bằng R lượt mô phỏng**, với model/p cố định, chứ không phải prediction interval của **một kỳ mới**.

**Prediction interval** cho một `Y_{\mathrm{new}}` phải lấy từ **phân phối Binomial của Y**, ví dụ các phân vị 2,5% và 97,5%:

```python
rng = np.random.default_rng(20261215)
future_periods = rng.binomial(100, 0.12, size=20_000)

prediction_quantiles = np.quantile(
    future_periods, [0.025, 0.975]
)
mean_mcse = future_periods.std(ddof=1) / np.sqrt(len(future_periods))

assert prediction_quantiles.shape == (2,)
assert prediction_quantiles[0] <= prediction_quantiles[1]
print("Empirical prediction quantiles:", prediction_quantiles)
print("Monte Carlo SE of mean:", mean_mcse)
```

Không ghi endpoints khi chưa chạy. Với dữ liệu số đếm rời rạc, khoảng phân vị có **coverage thực khác đúng 95%** vì phân phối có bậc nhảy.

### 20.1. Bất định của tham số p không biến mất khi tăng R

Ở ví dụ chính, `p=0.12` được **giả định biết trước**. Trên dữ liệu thật, p thường chỉ được ước lượng và có uncertainty riêng. Tăng R từ 20.000 lên 20 triệu làm MC error nhỏ, **không làm p_hat chính xác hơn** hay tự chữa measurement/selection bias. Nếu muốn đánh giá predictive uncertainty có tham số bất định, cân nhắc parametric bootstrap, Bayesian posterior predictive hoặc mô hình phân tầng; phải nêu giả định và phương pháp.

## 21. Hiệu năng và bộ nhớ khi mô phỏng

### 21.1. Vectorization

```python
import numpy as np

R = 20_000
rng = np.random.default_rng(20261215)

# Một lời gọi vectorized.
bulk = rng.binomial(n=100, p=0.12, size=R)

# Nhiều lời gọi scalar; cùng seed nhưng không ép exact array equality
# khi cách tiêu thụ stream/phiên bản API khác.
another_rng = np.random.default_rng(20261215)
looped = np.array([
    another_rng.binomial(n=100, p=0.12)
    for _ in range(R)
])

assert bulk.shape == looped.shape == (R,)
```

Vectorized `rng.binomial(n=100,p=.12,size=R)` tạo **R tổng counts**, không cần phát mảng `R×100` Bernoulli để rồi sum nếu chỉ quan tâm số booking mỗi kỳ. Với `R` lớn, cách này tiết kiệm bộ nhớ.

### 21.2. Chia block và streaming aggregate

Nếu cần hàng triệu replicate, xử lý thành **block** và chỉ giữ:
- `total_count`, `total_sum` khi cần mean;
- `n_exceed` khi cần `Pr(Y\ge17)`;
- các tóm tắt/histogram đủ cho thống kê mục tiêu.

Không giữ mọi ma trận bootstrap `R×n` nếu RAM không đủ; có thể xử lý chunks. Để replay **không phụ thuộc workers**, tạo block seed theo identity như mục 17. **Phương sai online** nên dùng thuật toán ổn định (ví dụ Welford) thay vì chỉ tính hiệu hai số lớn gây mất chính xác.

### 21.3. Chạy nhiều hơn không tự giải quyết lỗi thiết kế

Một triệu replicate từ mô hình conversion độc lập không sửa việc một user được tính nhiều lần, xác suất thay đổi theo mùa hoặc chiến dịch làm các kết quả tương quan. **Mô phỏng nhiều với mô hình sai có thể tạo ra kết quả sai rất ổn định**.

## 22. Manifest tối thiểu để tái lập thí nghiệm

| Thành phần | Ví dụ hoặc yêu cầu |
|---|---|
| `experiment_id` | `booking_binomial_sim_v1` |
| `seed` | 20261215, chỉ là ID ví dụ |
| `Generator` | `numpy.random.Generator` |
| `BitGenerator` | `PCG64` tường minh khi cần |
| `Python_version`, `NumPy_version` | Ghi phiên bản runtime thật |
| `model` | `Binomial(n=100,p=0.12)` |
| `R` | 20.000 replicates |
| `units` | booking/kỳ 100 người |
| `scenario/stream IDs` | Mã số và mapping cố định |
| `block_plan` | Kích thước, thứ tự ghép khối |
| `dtype/reduction_method` | integer samples, float64 aggregates |
| `data_provenance` | Snapshot nguồn nếu tham số ước lượng từ data |
| `code_revision` | Phiên bản mã/cấu hình |
| `assumptions` | i.i.d. Bernoulli và sample size cố định |

```python
import sys
import platform
import numpy as np

SEED = 20261215
rng = np.random.Generator(np.random.PCG64(SEED))

manifest = {
    "experiment_id": "booking_binomial_sim_v1",
    "seed": SEED,
    "numpy_version": np.__version__,
    "python_version": sys.version.split()[0],
    "platform": platform.platform(),
    "bit_generator": type(rng.bit_generator).__name__,
    "n": 100,
    "p": 0.12,
    "R": 20_000,
    "note": "synthetic tutorial, no real customer data"
}

draws = rng.binomial(
    n=manifest["n"], p=manifest["p"], size=manifest["R"]
)
assert manifest["bit_generator"] == "PCG64"
assert draws.shape == (20_000,)
print("Reproducibility manifest:", manifest)
```

Khi người học chạy code, manifest in ra sẽ chứa **versions của môi trường thật**; đây **không phải log đã được thu từ production**. Exact replay còn cần cùng thứ tự lời gọi, library builds, source data và state/checkpoint khi thích hợp.

**Lưu ý bảo mật:** PRNG dùng trong mô phỏng **không phải nguồn ngẫu nhiên mật mã**. Không dùng NumPy Generator để tạo OTP/token/khóa; dùng CSPRNG như Python `secrets` cho các tác vụ bảo mật.

## 23. Các lỗi điển hình cần phòng tránh

| Sai lầm | Hệ quả | Khắc phục |
|---|---|---|
| Reset `np.random.seed` hoặc `default_rng(seed)` trong **mỗi** loop iteration | Phát cùng draw lặp lại, có thể đánh giá thiếu variance | Khởi tạo một Generator ngoài loop, hoặc seed theo replicate ID có chủ đích |
| Không lưu seed/stream mapping | Không thể replay cùng draws | Manifest và version hóa cấu hình |
| Generator dùng chung bị gọi thêm từ hàm khác | Kết quả sau đổi | Ownership rõ, stream riêng cho scenario |
| Đổi NumPy/bit generator rồi kỳ vọng exact output | Draws có thể khác | Pin version/PCG64 và kiểm thử replay |
| Dùng `assert draws.mean() == theory_mean` | Test có thể thất bại dù mô phỏng đúng | Phân biệt invariant với kiểm tra thống kê có false alarm |
| Nhầm `ddof=0` là unbiased variance | Sai phương pháp báo cáo | Nêu `ddof` và đối tượng ước lượng |
| Gọi `n` và `R` đều là “cỡ mẫu” | Nhầm sampling SE/MCSE | Ghi người/kỳ và số replicate riêng |
| Chọn người unique bằng `choice(replace=True)` | Có ID trùng | Dùng `replace=False` nếu rút không hoàn lại |
| Bootstrap giao dịch thay vì cluster | SE quá thấp do phụ thuộc | Resample đúng unit/cụm |
| Permute user dù randomization theo cửa hàng | Null distribution sai | Permute ở cấp cửa hàng |
| Coi simulated p là conversion rate thực | Khuyến nghị thiếu dữ liệu | Gắn nhãn giả định, đối chiếu dữ liệu |
| Tăng R để “sửa” mẫu quan sát lệch | Mô phỏng chệch ổn định hơn | Sửa sampling/measurement/model |
| So floats từ parallel bằng `==` tuyệt đối | Lệch chữ số cuối | Tolerance có lý do, logging |
| Dùng statistical PRNG cho bảo mật | Rủi ro an ninh | Dùng CSPRNG |

**Nguyên tắc chốt:** Khi câu hỏi kinh doanh đổi mô hình, thời gian, đơn vị mẫu hoặc cách phân nhóm, sửa **thiết kế và hợp đồng dữ liệu trước**, rồi mới đổi seed hoặc tăng R.

## 24. Checklist kiểm tra một thí nghiệm NumPy trước khi công bố

### 24.1. Câu hỏi và mô hình

1. **Mục tiêu:** Kết quả là thống kê của **một mẫu**, phân phối qua **R mẫu**, hay độ chính xác của một ước lượng mô phỏng?
2. **Đơn vị:** Một người, booking, ngày, kỳ 100 người, cửa hàng hay cụm? Không trộn các grains.
3. **Giả định:** Bernoulli độc lập cùng `p`, Poisson mean=variance, hay phân phối nào? Có lý do nghiệp vụ?
4. **Tham số:** `n,p,R,loc,scale,lam` có ý nghĩa và đơn vị rõ ràng?
5. **Kịch bản:** Số liệu là **giả định minh họa**, được fit từ dữ liệu hay đúng một nguồn dữ liệu thực? Tách ca độc lập.
6. **Sensitivity:** Có thử biến thiên `p,n`, phân khúc, tỉ lệ thiếu dữ liệu và shared shocks?
7. **Đối chiếu:** Có kỳ vọng/phương sai lý thuyết để kiểm sanity nếu phân phối cho phép?
8. **Hợp lệ:** Có giữ `0≤p≤1`, `n≥0` và ma trận hiệp phương sai phù hợp?

### 24.2. RNG và tái lập

9. **API:** Đã dùng `np.random.default_rng` hoặc `Generator` với seed do pipeline quản lý?
10. **BitGenerator:** Có nêu `PCG64` hay bit generator thực tế khi cần replay?
11. **Môi trường:** Có ghi Python/NumPy/dependency versions, code revision và platform khi cần?
12. **Số lần gọi:** Có nguy cơ một hàm bên ngoài tiêu thụ chung Generator làm đổi stream không?
13. **Reset:** Có vô tình khởi tạo cùng seed **bên trong từng iteration** khiến lặp cùng mẫu không?
14. **Streams:** Multi-scenario và parallel workers có mapping SeedSequence/ID ổn định?
15. **Block plan:** Nếu chia khối, kích thước và thứ tự ghép kết quả có lưu không?
16. **Replay check:** Hai Generator mới cùng seed + cùng môi trường + cùng đường đi có `np.array_equal`?
17. **State checkpoint:** Nếu chạy tiếp từ giữa, có lưu state tương thích thay vì chỉ root seed?
18. **Security:** Không dùng NumPy PRNG cho khóa/token/OTP?

### 24.3. Thống kê và chất lượng phân tích

19. **MCSE:** Có phân biệt sampling variability, uncertainty của tham số và Monte Carlo error?
20. **`ddof`:** Có ghi phương sai population hay mẫu; không nhầm sample SD với unbiased population SD?
21. **Tail events:** Khi `q_hat=0` hoặc hiếm, có dùng khoảng phù hợp thay vì diễn giải zero là impossibility?
22. **Resampling:** Bootstrap dùng đúng user/cluster/block; permutation dùng đúng unit assignment?
23. **Multiple testing:** Sim A/B có khớp fixed/sequential horizon và có nhiều hypotheses không?
24. **CI khác PI:** Không gọi 95% Monte Carlo interval của mean là 95% prediction interval của một kỳ?
25. **Vectorization:** `size` tương ứng replicates hay units? Bộ nhớ có đủ khi tạo `R×n`?
26. **No exact numeric fabrication:** Kết quả ngẫu nhiên có được chạy thật hoặc ghi là kỳ vọng, không tự điền số “mẫu sinh ra”?
27. **Verification:** Deterministic asserts tách khỏi probabilistic QA (có xác suất báo động giả)?
28. **Business use:** Đã nêu rủi ro model misspecification, data bias, uncertainty và quyết định sẽ đổi như thế nào?

### 24.4. Mẫu báo cáo quyết định

> “Đây là **mô phỏng tổng hợp**, không phải quan sát thực tế. Giả sử 100 người đủ điều kiện mỗi kỳ chuyển đổi độc lập với xác suất 12%, tổng booking trong một kỳ tuân theo `Binomial(100,0.12)`, có kỳ vọng **12** và độ lệch chuẩn khoảng **3,25 booking**. Dùng NumPy Generator với seed và phiên bản môi trường được lưu để mô phỏng **20.000 kỳ**, ước lượng trung bình, phân vị và xác suất vượt ngưỡng. MCSE lý thuyết của mean mô phỏng khoảng **0,023 booking**, nhỏ hơn biến động của **một kỳ** rất nhiều; không diễn giải nó là rủi ro dự báo. Trước khi dùng để xếp ca, cần kiểm tra mô hình i.i.d., tỷ lệ thực theo phân khúc và trường hợp booking biến động đồng thời.”

## 25. Bài tập thực hành

Các câu dưới đây dựa trên **mô hình chính** `n=100,p=0.12,R=20\,000` hoặc **kịch bản độc lập được ghi rõ trong từng câu**; không gộp dữ liệu của các kịch bản khác nhau.

**Bài 1 — Mục tiêu mô phỏng.** Trong ví dụ chính, một replicate tương ứng một người hay một kỳ? `R` và `n` có vai trò gì?

**Bài 2 — Lý thuyết Binomial.** Tính `E[Y]`, `Var(Y)` và `SD(Y)` khi `n=100,p=0.12`.

**Bài 3 — Tỷ lệ mẫu.** Tính `SE(\hat p)` của conversion rate trong **một kỳ 100 người**, đổi ra **điểm phần trăm**.

**Bài 4 — Monte Carlo SE.** Tính `MCSE(\bar Y_R)` khi `R=20\,000` và cho biết có phải sai số dự báo một kỳ không.

**Bài 5 — Tăng R.** Nếu giữ `n,p` và tăng `R` từ 20.000 lên 80.000, MCSE của mean giảm khoảng bao nhiêu lần?

**Bài 6 — Tăng n.** Nếu tăng số người trong một kỳ từ 100 lên 400 (giữ p), sampling SE của tỷ lệ thay đổi thế nào? Khác bài 5 ở đâu?

**Bài 7 — Dice.** Để phát sinh mặt xúc xắc từ 1 tới 6, đặt `low,high` của `rng.integers` thế nào? Vì sao `high=6` sai?

**Bài 8 — Seed.** Hai Generator mới cùng seed, cùng môi trường, cùng lệnh phát sinh có kết quả thế nào? Cùng một Generator gọi liên tiếp có bắt buộc lặp lại y hệt không?

**Bài 9 — Generator và legacy global.** Vì sao nên truyền `rng` tường minh thay vì để các module gọi `np.random.seed` và `np.random.*` chung toàn cục?

**Bài 10 — Seed trong loop.** Điều gì có thể xảy ra khi mỗi vòng lặp lại chạy `np.random.default_rng(42).binomial(...)` rồi lưu một replicate?

**Bài 11 — Shape.** `rng.binomial(n=100,p=.12,size=20000)` trả array hình gì? `rng.binomial(n=1,p=.12,size=(20000,100))` mô hình hóa điều gì?

**Bài 12 — Thay đổi thư viện.** Ghi ít nhất bốn thứ ngoài seed cần lưu để có thể tái lập kết quả byte-for-byte.

**Bài 13 — `ddof`.** Khác biệt giữa `np.var(Y,ddof=0)` và `np.var(Y,ddof=1)`? Có được nói `std(ddof=1)` luôn unbiased cho population SD không?

**Bài 14 — Bootstrap.** Với sáu giá trị `10,12,15,20,25,30`, tính trung bình mẫu và nêu cách tạo một bootstrap replicate.

**Bài 15 — Không hoàn lại.** Nếu cần chọn ba `user_id` riêng biệt trong sáu người, dùng `replace=False` hay `True`? Vì sao bootstrap thường dùng lựa chọn ngược lại?

**Bài 16 — Bootstrap theo cụm.** Khi có 500 giao dịch thuộc 50 người, vì sao bootstrap theo giao dịch có thể cho SE quá nhỏ?

**Bài 17 — Tail probability.** Viết công thức `P(Y\ge17)` cho `Y\sim Binomial(100,0.12)` và ước lượng nó bằng `Y >=17` trong R draws.

**Bài 18 — Biến cố hiếm.** Nếu không có draw nào vượt 17, có thể kết luận `P(Y\ge17)=0` không? Vì sao MCSE plug-in bằng 0 không đủ?

**Bài 19 — Phân khúc (kịch bản độc lập).** Với 20 người nhóm A p=.30 và 80 người nhóm B p=.10, tính kỳ vọng và phương sai tổng booking.

**Bài 20 — Trung bình có trọng số (cùng kịch bản 19).** Tính tỷ lệ chung. Vì sao không lấy `(30\%+10\%)/2`?

**Bài 21 — Poisson (kịch bản độc lập).** Nếu số yêu cầu/giờ theo `Poisson(8)`, mean và variance là bao nhiêu? Nếu dữ liệu có variance rất lớn hơn mean, cần làm gì?

**Bài 22 — A/B (kịch bản độc lập).** Trong mô phỏng mục 15, `n_A,n_B,p_A,p_B` của null/alternative là gì? Type I error và power mô tả xác suất nào?

**Bài 23 — A/B cluster.** Nếu thực tế treatment được randomize theo thành phố, vì sao code ngẫu nhiên từng user có thể dẫn đến kết luận sai?

**Bài 24 — Permutation (kịch bản độc lập).** Hai nhóm 3/10 và 6/10 có chênh lệch quan sát bao nhiêu? Dùng `rng.permutation` trên đối tượng nào khi đơn vị randomization là user?

**Bài 25 — Monte Carlo p-value.** Với `R=20\,000` hoán vị, nếu không có trường hợp extreme nào thì p-value có correction `(k+1)/(R+1)` là bao nhiêu? Có được báo `p=0` không?

**Bài 26 — CRN (kịch bản độc lập).** Dùng chung `U∼Uniform(0,1)`, đặt A=1 nếu `U<.12`, B=1 nếu `U<.15`. Tính `E[B-A]` và giải thích vì sao đây không phải dữ liệu A/B thật.

**Bài 27 — Song song và replay.** Nêu quy tắc sinh stream để kết quả block số 7 không đổi khi worker chạy block 7 trước hay sau block 2. Khi đổi `BLOCK_SIZE` có thể đòi exact replay cũ không?

**Bài 28 — Báo cáo.** Viết 5–7 câu cho trưởng nhóm dữ liệu giải thích mô hình, seed, `n,R`, mean/SD lý thuyết, MCSE, phạm vi áp dụng và một rủi ro khi ra quyết định.

## 26. Đáp án và tự đối chiếu

1. **Một replicate = một kỳ có 100 người đủ điều kiện**. `n=100` là số người trong một kỳ; `R=20.000` là số kỳ giả lập, không phải 20.000 người quan sát thật.
2. `E[Y]=np=12` booking; `Var(Y)=np(1-p)=10.56` booking²; `SD(Y)=\sqrt{10.56}\approx3.25` booking/kỳ.
3. `SE(\hat p)=\sqrt{0.12(0.88)/100}≈0.03250`, tức **3,25 điểm phần trăm**. Đây là sampling SE của **một kỳ**, không phải MCSE của mean.
4. `MCSE=\sqrt{10.56/20000}\approx0.02298` booking cho **ước lượng mean qua các simulations**; không phải sai số số booking của một kỳ.
5. Tăng R gấp **4 lần** làm MCSE mean giảm `\sqrt4=2` lần, nếu các replicates độc lập hiệu dụng và các giả định không đổi.
6. Tăng n từ 100 lên 400 làm `SE(\hat p)` giảm khoảng **2 lần**; bài 5 chỉ tăng số **replicate giả lập**, không tăng số người của mỗi mẫu.
7. `rng.integers(low=1,high=7)` lấy 1–6; `high` exclusive nên `high=6` chỉ lấy 1–5.
8. Hai Generator mới cùng seed/cấu hình/thứ tự gọi **trong môi trường tương thích** cho draws trùng. Cùng một Generator gọi liên tiếp **tiến state**, không bắt buộc trùng.
9. Generator riêng giảm phụ thuộc vào thứ tự lời gọi của module khác, giúp kiểm soát state và kiểm thử tái lập; global RNG dễ bị sửa ngoài ý muốn.
10. Khởi tạo lại cùng seed trong mỗi iteration khiến **cùng lần rút đầu tiên lặp lại** nếu tham số giống nhau; biến động qua replicates bị sai nghiêm trọng.
11. Lệnh một trả shape **(20000,)** là 20.000 tổng booking/kỳ. Lệnh hai trả **(20000,100)** gồm 100 Bernoulli indicators mỗi kỳ; row sum có phân phối Binomial(100,.12) trong giả định độc lập.
12. Ví dụ: **NumPy version, Python version, BitGenerator, thứ tự/gọi RNG, parameter config, code revision, architecture, block mapping, input snapshot**. Seed một mình không đủ.
13. `ddof=0` chia cho `R` (variance của draws đang có), `ddof=1` chia `R-1` (sample variance unbiased khi i.i.d., phương sai hữu hạn). Lấy căn của unbiased variance không biến `sample SD` thành unbiased estimator trong mọi phân phối.
14. Trung bình `(10+12+15+20+25+30)/6=112/6≈18.67` nghìn VND. Bootstrap rút **6 quan sát có hoàn lại**, tính mean, lặp B lần để xem độ phân tán của mean.
15. Chọn **ba ID riêng biệt** → `replace=False`. Bootstrap → `replace=True`, một ID có thể xuất hiện nhiều lần, nhằm mô phỏng phân phối thống kê từ empirical distribution.
16. Giao dịch trong cùng user có thể tương quan. Resample 500 dòng như i.i.d. làm số đơn vị độc lập được phóng đại; resample **50 users/cluster** phù hợp hơn khi thiết kế cho phép.
17. `P(Y≥17)=\sum_{k=17}^{100}{100\choose k}(.12)^k(.88)^{100-k}`. Monte Carlo `\hat q=(1/R)\sum_r\mathbf1(Y_r≥17)`.
18. **Không**. Không quan sát được event trong R draws không có nghĩa xác suất thật của model bằng 0. Plug-in MCSE `\sqrt{\hat q(1-\hat q)/R}=0` là không đáng tin ở tail hiếm; cần nhiều draws, phân phối chính xác hoặc phương pháp khoảng/rare-event phù hợp.
19. `E[Y]=20(.30)+80(.10)=14`; `Var(Y)=20(.30)(.70)+80(.10)(.90)=11.40`. Đây là tổng hai Binomial độc lập khác p với **quy mô nhóm cố định**.
20. Tỷ lệ chung `(20*.30+80*.10)/100=.14=14\%`; không dùng 20% vì hai nhóm có kích thước khác nhau.
21. Poisson(8) có **mean=8, variance=8**. Nếu variance quan sát lớn hơn nhiều, kiểm tra overdispersion, phân tầng theo giờ, mixture/shared shocks hoặc negative-binomial nếu phù hợp.
22. `n_A=n_B=1000`; null `p_A=p_B=.12`, alternative `p_A=.12,p_B=.15`. Type I error là xác suất reject khi null đúng; power là xác suất reject khi alternative này đúng. Không khẳng định một số ước lượng trước khi chạy.
23. Randomization theo thành phố tạo **phụ thuộc trong cụm** và số đơn vị ngẫu nhiên hóa là thành phố, không phải user. Phải mô phỏng/analyze cluster-level assignment hoặc dùng phương pháp cluster-aware phù hợp.
24. Chênh `.6-.3=\boxed{.30}`. Với randomization user độc lập, hoán đổi **user labels** trong 20 outcomes; với randomized clusters phải permute clusters.
25. Khi `k=0` và `R=20000`, `(k+1)/(R+1)=1/20001≈0.00005`, không báo p=0.
26. `E[B-A]=.15-.12=.03` = **3 điểm phần trăm** theo coupling. Cùng U mô tả hai kịch bản giả lập, không quan sát đồng thời hai potential outcomes của cùng user ngoài thực tế.
27. Sinh seed từ `SeedSequence([master_seed,experiment_code,block_id])` với `block_id=7`, gom kết quả theo block ID. Đổi kích thước block hoặc mapping replicates→block là **thay cấu hình**, không đảm bảo từng draw khớp bản cũ.
28. Bài viết tốt nêu **100 người/kỳ, p=.12 i.i.d., R=20.000, seed và BitGenerator**, mean **12**, SD **≈3,25**, MCSE mean **≈0,023**, và nói rõ simulation không đo dữ liệu khách thật. Kết luận chỉ hợp lệ nếu mô hình phù hợp; trước khi xếp ca cần kiểm tra phân khúc, dependency, volumes, threshold và chi phí under/overforecast.

## 27. Ghi nhớ

- `numpy.random.default_rng(seed)` tạo **Generator** có state riêng; cùng seed/cùng môi trường/cùng đường đi lời gọi có thể replay, nhưng không bảo đảm kết quả bất biến mọi phiên bản NumPy hay mọi thuật toán.
- **Seed không tạo ra dữ liệu thực**. Muốn phân tích kinh doanh có căn cứ phải nêu mô hình, đơn vị lấy mẫu, `n,p,R`, nguồn tham số, thiết kế ngẫu nhiên hóa và giới hạn.
- Với `Y\sim Binomial(100,.12)`, kỳ vọng **12 booking**, phương sai **10,56**, SD **≈3,25 booking/kỳ**. `R=20.000` làm MCSE của **mean mô phỏng** chỉ **≈0,023 booking**; đó không phải prediction error của **một kỳ**.
- `rng.binomial(n,p,size=R)` tạo **R counts**, khác `rng.binomial(1,p,size=(R,n))` tạo **R×n indicators**. Chọn `size` đúng grain để không nhầm cỡ mẫu.
- Bootstrap lấy lại quan sát **có hoàn lại**, permutation hoán đổi **đúng đơn vị được gán ngẫu nhiên**, còn parametric simulation rút từ **mô hình giả định**. Mỗi phương pháp trả lời một câu hỏi khác nhau.
- Với nhiều kịch bản/parallel workers, dùng `SeedSequence`, stream/block IDs ổn định và lưu mapping; tránh reset seed từng vòng lặp hoặc dựa vào thứ tự scheduler.
- Đối chiếu phân phối lý thuyết và mô phỏng, dùng **MCSE**, test invariant cho reproducibility, kiểm tra giả định i.i.d./overdispersion/cluster và không biến xác suất mô hình thành một sự thật về khách hàng.
- Lưu manifest **seed, bit generator, NumPy/Python version, tham số, số replicates, source code/data version và phương pháp aggregation** khi cần tái lập; dùng NumPy PRNG cho thống kê, **không cho tác vụ mật mã**.
- Mô phỏng hữu ích nhất khi giúp **nêu độ bất định và kiểm tra độ nhạy trước quyết định**, không khi chỉ tạo một con số có nhiều chữ số thập phân.





