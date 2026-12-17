# Giới thiệu Markov Chain Monte Carlo và kiểm tra chất lượng mẫu

Một mô hình xác suất có thể trả lời không chỉ “giá trị dự đoán là bao nhiêu?” mà còn “**chúng ta chưa chắc chắn đến mức nào?**”. Chẳng hạn, quan sát 10 học viên, trong đó 7 người hoàn thành một hoạt động, ta muốn ước lượng **tỷ lệ hoàn thành thực** của nhóm học viên tương tự. Một con số `7/10=0,7` là tỷ lệ quan sát, nhưng không cho thấy đầy đủ độ bất định do dữ liệu còn ít.

Trong suy luận Bayes, ta muốn tìm **phân phối hậu nghiệm (posterior)** của tham số sau khi xem dữ liệu. Với mô hình đơn giản, có thể tính phân phối bằng công thức; với mô hình nhiều tham số, có biến ẩn hoặc cấu trúc phân cấp, việc tính chuẩn hóa và tích phân có thể rất khó. **Markov Chain Monte Carlo (MCMC)** cung cấp cách tạo mẫu từ một phân phối xác suất khó lấy mẫu trực tiếp, rồi dùng mẫu để xấp xỉ kỳ vọng, khoảng xác suất và những đại lượng cần cho quyết định.

Trong module **AI_MACHINE_LEARNING**, MCMC thuộc phần **mô hình xác suất**, bổ sung một hướng suy luận bên cạnh tìm kiếm và học máy cổ điển. Kiến thức này giúp phân biệt **ước lượng tham số** với **độ bất định**, hiểu cách dùng mô phỏng để suy luận và kiểm chứng chất lượng kết quả trước khi đem một mô hình vào đánh giá lỗi, khả năng khái quát hóa hay hỗ trợ quyết định thực tế.

**Mục tiêu học tập:** Sau bài này, người học có thể:

- Giải thích MCMC, chuỗi Markov, phân phối mục tiêu, tính dừng và lý do các mẫu MCMC có phụ thuộc.
- Mô tả thuật toán **Metropolis–Hastings**, xác suất chấp nhận và tác động của phân phối đề xuất.
- Cài đặt thử nghiệm **random-walk Metropolis** trên hậu nghiệm Beta–Bernoulli bằng Python thuần.
- Đối chiếu ước lượng mẫu với nghiệm giải tích để kiểm tra cách triển khai.
- Đọc biểu đồ trace, nhận biết tự tương quan, hiểu **effective sample size (ESS)**, **R-hat**, **Monte Carlo standard error (MCSE)** và các giới hạn của từng chỉ số.
- Xác định khi nào cần chạy lại, điều chỉnh cách lấy mẫu, sửa mô hình hoặc báo kết quả chưa đáng tin cậy.

## 1. MCMC giải quyết vấn đề gì?

### 1.1. Phân phối hậu nghiệm trong suy luận Bayes

Cho dữ liệu quan sát `y` và tham số chưa biết \(\theta\), định lý Bayes cho:

\[
p(\theta\mid y)
=\frac{p(y\mid\theta)p(\theta)}{p(y)}
\propto p(y\mid\theta)p(\theta).
\]

Trong đó:

- \(p(\theta)\) là **prior**: phân phối giả định ban đầu của tham số.
- \(p(y\mid\theta)\) là **likelihood**: mức độ phù hợp của dữ liệu với giá trị tham số.
- \(p(\theta\mid y)\) là **posterior**: phân phối tham số khi đã biết dữ liệu.
- \(p(y)=\int p(y\mid\theta)p(\theta)\,d\theta\) là hằng số chuẩn hóa (với tham số liên tục).

Thách thức nằm ở việc tính tích phân `p(y)` hoặc lấy trực tiếp các mẫu độc lập từ posterior. Trong nhiều mô hình phức tạp, **chỉ cần biết mật độ posterior tới một hằng số nhân** đã đủ để dùng một số thuật toán MCMC như Metropolis–Hastings.

Giả sử cần tính giá trị trung bình hậu nghiệm của một hàm `g`:

\[
\mathbb{E}[g(\theta)\mid y]
=\int g(\theta)p(\theta\mid y)\,d\theta.
\]

Nếu có các mẫu hậu nghiệm phù hợp \(\theta^{(1)},\ldots,\theta^{(S)}\), ta có thể xấp xỉ:

\[
\widehat{\mathbb{E}}[g(\theta)\mid y]
=\frac{1}{S}\sum_{s=1}^{S}g(\theta^{(s)}).
\]

Tương tự, các phân vị của mẫu mô phỏng giúp xấp xỉ **khoảng khả tín hậu nghiệm (credible interval)**, còn tỷ lệ mẫu thỏa một điều kiện giúp xấp xỉ xác suất sự kiện đó dưới posterior.

**Điểm then chốt:** Các mẫu MCMC **không mặc định độc lập**. Công thức trung bình vẫn có thể nhất quán khi chuỗi thỏa điều kiện ergodic phù hợp, nhưng độ chính xác phụ thuộc mức tương quan giữa các mẫu; không nên tính độ bất định Monte Carlo như thể có `S` mẫu độc lập.

### 1.2. MCMC không phải các khái niệm sau

| Khái niệm | Đối tượng được tạo/lấy mẫu | Khác MCMC ở đâu? |
| --- | --- | --- |
| Chia train/test | Các bản ghi trong tập dữ liệu | Đánh giá khả năng khái quát hóa, không lấy mẫu posterior tham số |
| Bootstrap | Các tập dữ liệu tái lấy mẫu | Ước lượng độ bất định theo cơ chế tái lấy mẫu dữ liệu, không nhất thiết là Bayes |
| Monte Carlo độc lập | Mẫu độc lập từ phân phối đã biết cách lấy | Không cần xây dựng chuỗi Markov tương quan |
| Tối ưu hóa MAP/MLE | Một điểm ước lượng tham số | Không mô tả đầy đủ posterior |
| **MCMC** | Các trạng thái liên tiếp của một chuỗi Markov | Nhắm tới phân phối mục tiêu qua quá trình chuyển trạng thái |

MCMC là **một họ phương pháp**: Metropolis–Hastings, Gibbs sampling, Hamiltonian Monte Carlo (HMC) và các biến thể là những ví dụ có cách tạo chuyển tiếp khác nhau. Bài này cài đặt Metropolis để minh họa nguyên lý, không coi đó là lựa chọn tốt nhất cho mọi mô hình.

## 2. Chuỗi Markov và phân phối dừng

**Chuỗi Markov** là dãy biến ngẫu nhiên \(\theta^{(0)},\theta^{(1)},\ldots\) có tính chất Markov:

\[
P\bigl(\theta^{(t+1)}\mid
\theta^{(0)},\ldots,\theta^{(t)}\bigr)
=
P\bigl(\theta^{(t+1)}\mid\theta^{(t)}\bigr).
\]

Nghĩa là: khi biết trạng thái hiện tại, quy tắc sinh trạng thái tiếp theo không cần dùng trực tiếp toàn bộ lịch sử trước đó. Một **transition kernel** \(K(\theta,\theta')\) mô tả xác suất hoặc mật độ chuyển tiếp giữa các trạng thái.

Mục tiêu của MCMC là xây dựng `K` sao cho phân phối cần lấy mẫu \(\pi(\theta)\) là **phân phối dừng (stationary distribution)**:

\[
\pi(\theta')
=\int \pi(\theta)K(\theta,\theta')\,d\theta
\]

đối với trường hợp liên tục (có biểu thức tổng tương ứng khi rời rạc).

Trực giác: nếu trạng thái hiện tại đã có phân phối \(\pi\), một bước chuyển tiếp cũng giữ phân phối đó. Nhưng việc **tồn tại phân phối dừng chưa đủ** để khẳng định một chuỗi khởi tạo tùy ý sẽ tiến tới \(\pi\). Còn cần những điều kiện như khả năng đi tới các vùng có xác suất dương, tránh bị kẹt ở lớp trạng thái riêng và các tính chất hội tụ/ergodicity thích hợp.

### 2.1. Detailed balance là điều kiện đủ hữu ích

Nhiều thuật toán MCMC xây dựng `K` để thỏa **detailed balance**:

\[
\pi(\theta)K(\theta,\theta')
=
\pi(\theta')K(\theta',\theta).
\]

Quan hệ này nói luồng xác suất giữa hai trạng thái cân bằng theo cả hai chiều. Nó là **một điều kiện đủ** cho tính dừng, không phải điều kiện cần cho mọi thuật toán MCMC.

Metropolis–Hastings sử dụng quy tắc **đề xuất → chấp nhận/từ chối** để tạo một kernel thỏa detailed balance đối với phân phối mục tiêu khi các điều kiện của thuật toán được đáp ứng.

### 2.2. Vì sao các mẫu có tương quan?

Nếu trạng thái hiện tại là \(\theta^{(t)}=0,60\) và bước đề xuất chỉ thay đổi một lượng nhỏ, trạng thái tiếp theo thường ở gần `0,60`. Khi đề xuất bị từ chối, chuỗi còn giữ nguyên đúng giá trị cũ. Vì vậy hai phần tử liên tiếp thường **không độc lập**.

Một chuỗi đi qua các vùng posterior chậm sẽ cho rất nhiều con số nhưng có thể cung cấp ít thông tin hơn một chuỗi có ít mẫu hơn nhưng trộn tốt. Đó là lý do phải kiểm tra **chất lượng mẫu**, thay vì chỉ đếm `S`.

## 3. Thuật toán Metropolis–Hastings

Cho phân phối mục tiêu \(\pi(\theta)\), trong nhiều trường hợp chỉ biết hàm không chuẩn hóa \(\widetilde{\pi}(\theta)\propto\pi(\theta)\). Một lượt Metropolis–Hastings:

1. Tại trạng thái hiện tại \(\theta\), đề xuất \(\theta'\sim q(\theta'\mid\theta)\).
2. Tính tỷ số:

\[
r=
\frac{\widetilde{\pi}(\theta')\,q(\theta\mid\theta')}
{\widetilde{\pi}(\theta)\,q(\theta'\mid\theta)}.
\]

3. Chấp nhận đề xuất với xác suất \(\alpha(\theta,\theta')=\min(1,r)\).
4. Nếu chấp nhận, đặt trạng thái mới bằng \(\theta'\); nếu từ chối, **lặp lại trạng thái cũ** làm mẫu tiếp theo.

Trong thực hành số, thường tính **log của hàm mục tiêu** để tránh tích nhiều xác suất nhỏ gây tràn/thiếu độ chính xác. Với proposal đối xứng \(q(\theta'\mid\theta)=q(\theta\mid\theta')\), hai nhân tử proposal triệt tiêu:

\[
\alpha(\theta,\theta')
=\min\left(1,\frac{\widetilde{\pi}(\theta')}
{\widetilde{\pi}(\theta)}\right).
\]

Đó là **random-walk Metropolis** nếu đề xuất có dạng:

\[
\theta'=\theta+\varepsilon,\quad
\varepsilon\sim \mathcal{N}(0,\sigma_q^2).
\]

### 3.1. Vì sao tỷ lệ chấp nhận không phải “độ chính xác mô hình”?

- Nếu đề xuất đi vào vùng posterior có mật độ cao hơn, thường được chấp nhận.
- Nếu đề xuất đi vào vùng ít được ưu tiên hơn, vẫn **có thể** được chấp nhận để chuỗi khám phá không gian.
- Nếu bước \(\sigma_q\) quá nhỏ, tỷ lệ chấp nhận có thể **rất cao**, nhưng chuỗi di chuyển ít nên tự tương quan cao.
- Nếu bước quá lớn, nhiều đề xuất rơi vào vùng rất ít xác suất hoặc ngoài miền, tỷ lệ chấp nhận thấp, chuỗi lại giữ nguyên trạng thái nhiều lần.

Không có một “tỷ lệ chấp nhận chuẩn” áp dụng cho mọi thuật toán và mọi số chiều. Giá trị hữu ích phụ thuộc proposal, số chiều và cấu trúc posterior. Tỷ lệ chấp nhận **chỉ là tín hiệu hỗ trợ điều chỉnh**, không chứng minh chuỗi đã hội tụ.

### 3.2. Những lỗi triển khai dễ làm sai phân phối mục tiêu

| Lỗi | Hệ quả |
| --- | --- |
| Quên tỷ số \(q(\theta\mid\theta')/q(\theta'\mid\theta)\) khi proposal **không đối xứng** | Chuỗi có thể không còn nhắm tới \(\pi\) |
| Từ chối proposal nhưng không ghi lại trạng thái cũ | Phân phối mẫu bị sai lệch vì bỏ các lần “đứng yên” |
| Cắt/nghiền proposal về biên bằng phép `clip` rồi vẫn dùng tỷ số đối xứng đơn giản | Proposal thực tế thay đổi; tính đối xứng có thể mất |
| Dùng giá trị likelihood thô cực nhỏ thay vì log likelihood | Dễ underflow số học |
| Điều chỉnh proposal liên tục dựa trên các mẫu đã giữ mà không kiểm tra điều kiện adaptive MCMC | Có thể phá giả định dừng của cách lấy mẫu |
| Chọn nhiều điểm khởi tạo nhưng tất cả mắc kẹt ở cùng một vùng | Các chỉ số kiểm tra có thể tạo cảm giác tốt giả |

Trong mã phía dưới, nếu đề xuất nằm ngoài miền `(0,1)`, ta **từ chối** và giữ nguyên trạng thái, không ép proposal về 0 hay 1. Vì proposal được sinh đối xứng trên **trục số thực** và mật độ mục tiêu ngoài `(0,1)` được xem bằng 0, quy tắc Metropolis đối xứng vẫn phù hợp.

## 4. Ví dụ có nghiệm giải tích: Beta–Bernoulli

Giả sử từ **10 học viên độc lập có cùng xác suất hoàn thành**, có **7 người hoàn thành** (`y=1`) và **3 người không hoàn thành** (`y=0`). Mô hình hóa:

\[
Y_i\mid\theta\sim \operatorname{Bernoulli}(\theta),
\qquad 0<\theta<1,
\]

trong đó \(\theta\) là xác suất hoàn thành của **một học viên ngẫu nhiên thuộc quần thể được mô hình giả định**. Giả định các quan sát độc lập, cùng phân phối có thể không đúng trong dữ liệu thật nếu học viên thuộc các nhóm khác nhau hoặc nhiều quan sát đến từ cùng một người; ví dụ này tạm coi đó là giả định để luyện kỹ thuật.

Ta chọn prior:

\[
\theta\sim \operatorname{Beta}(2,2).
\]

Mật độ \(\operatorname{Beta}(a,b)\) tỷ lệ với \(\theta^{a-1}(1-\theta)^{b-1}\) trên `(0,1)`. Likelihood cho 7 thành công và 3 thất bại, bỏ qua hằng số tổ hợp không phụ thuộc \(\theta\):

\[
p(y\mid\theta)\propto \theta^7(1-\theta)^3.
\]

Nhân với prior:

\[
p(\theta\mid y)
\propto \theta^{7+2-1}(1-\theta)^{3+2-1}
=\theta^8(1-\theta)^4.
\]

Đây là phân phối:

\[
\boxed{\theta\mid y\sim \operatorname{Beta}(9,5)}.
\]

### 4.1. Các đại lượng để đối chiếu MCMC

Với \(\theta\sim\operatorname{Beta}(a,b)\):

\[
\mathbb{E}[\theta]=\frac{a}{a+b},\qquad
\operatorname{Var}(\theta)
=\frac{ab}{(a+b)^2(a+b+1)}.
\]

Áp dụng `a=9,b=5`:

\[
\mathbb{E}[\theta\mid y]
=\frac{9}{14}
\approx 0{,}642857,
\]

\[
\operatorname{Var}(\theta\mid y)
=\frac{9\cdot5}{14^2\cdot15}
=\frac{45}{2940}
\approx0{,}015306,
\]

\[
\operatorname{SD}(\theta\mid y)\approx0{,}12372.
\]

| Đại lượng | Giá trị | Diễn giải |
| --- | ---: | --- |
| Tỷ lệ quan sát | `7/10=0,70` | Trung bình thực nghiệm của 10 quan sát |
| Prior | \(\operatorname{Beta}(2,2)\) | Mô tả hiểu biết trước khi quan sát theo giả định |
| Posterior | \(\operatorname{Beta}(9,5)\) | Phân phối \(\theta\) sau khi kết hợp prior và likelihood |
| Trung bình posterior | \(9/14\approx0,643\) | Ước lượng điểm theo trung bình hậu nghiệm |
| Độ lệch chuẩn posterior | \(\approx0,124\) | Mức phân tán bất định của tham số trong posterior |

Posterior không “lỗi” khi trung bình khác `0,70`; khác biệt đến từ prior và số quan sát còn ít. Với prior đều \(\operatorname{Beta}(1,1)\), posterior sẽ là \(\operatorname{Beta}(8,4)\), có trung bình \(8/12\approx0,667\). Đây là ví dụ nhỏ cho thấy **nhạy cảm với giả định prior** cần được xem xét.

### 4.2. Tại sao dùng MCMC cho bài toán đã có công thức?

**Chúng ta không cần MCMC để giải bài toán Beta–Bernoulli này.** Chính vì đã biết đáp án \(\operatorname{Beta}(9,5)\), ví dụ trở thành một **bài kiểm tra** tốt: nếu chương trình MCMC tạo ước lượng cách xa `0,643` sau khi chạy và có đủ ESS, cần xem lại mã, tham số lấy mẫu hoặc chẩn đoán hội tụ.

Trong mô hình thực tế có nhiều tham số, cấu trúc phân cấp, hiệu ứng nhóm hoặc liên hệ phi tuyến, hậu nghiệm có thể không thuộc họ phân phối có công thức đơn giản. Khi đó giá trị của MCMC rõ hơn.

## 5. Cài đặt random-walk Metropolis bằng Python thuần

Để lấy mẫu từ \(\operatorname{Beta}(9,5)\), ta chỉ cần **log density không chuẩn hóa**:

\[
\log\widetilde{\pi}(\theta)
=8\log\theta+4\log(1-\theta),\qquad 0<\theta<1.
\]

Cài đặt dưới đây có các điểm quan trọng:

- Chỉ dùng thư viện chuẩn `math`, `random` và `statistics`.
- Chạy **4 chuỗi độc lập** với các giá trị ban đầu và seed khác nhau.
- Với mỗi chuỗi, chạy \(12\,000\) bước, loại \(2\,000\) bước warmup đầu, giữ \(10\,000\) mẫu sau warmup.
- Sinh proposal đối xứng trên trục số; đề xuất nằm ngoài `(0,1)` tự động bị từ chối.
- **Không bỏ những bước bị từ chối**: trạng thái giữ nguyên vẫn được lưu làm mẫu.
- In trung bình hậu nghiệm và tỷ lệ chấp nhận từng chuỗi, tính **split R-hat dạng cổ điển** nhằm minh họa (chưa phải chẩn đoán rank-normalized hiện đại).

```python
from math import exp, inf, log, log1p, sqrt
from random import Random
from statistics import mean, variance


def log_target(theta):
    """Log mật độ không chuẩn hóa của Beta(9, 5)."""
    if not 0.0 < theta < 1.0:
        return -inf
    return 8.0 * log(theta) + 4.0 * log1p(-theta)


def random_walk_metropolis(
    initial, seed, draws=12_000, warmup=2_000, proposal_sd=0.12
):
    if not 0.0 < initial < 1.0:
        raise ValueError("Initial phải nằm trong (0, 1)")
    if not (0 <= warmup < draws and proposal_sd > 0):
        raise ValueError("Cấu hình draws/warmup/proposal_sd không hợp lệ")

    rng = Random(seed)
    current = initial
    log_current = log_target(current)
    samples = []
    accepted = 0

    for step in range(draws):
        proposal = current + rng.gauss(0.0, proposal_sd)
        log_proposal = log_target(proposal)

        # MH với proposal Gaussian đối xứng:
        # alpha = min(1, exp(log_proposal - log_current)).
        # So sánh theo log để tránh underflow không cần thiết.
        log_alpha = min(0.0, log_proposal - log_current)

        if log_alpha >= 0.0 or rng.random() < exp(log_alpha):
            current = proposal
            log_current = log_proposal
            accepted += 1

        # Nếu đề xuất bị từ chối, vẫn lưu lại current (trạng thái cũ).
        if step >= warmup:
            samples.append(current)

    return samples, accepted / draws


def classical_split_rhat(chains):
    """
    R-hat minh họa: chia mỗi chain thành hai nửa và dùng
    giữa-chain/trong-chain variance; chưa rank-normalize.
    """
    lengths = {len(chain) for chain in chains}
    if len(chains) < 2 or len(lengths) != 1:
        raise ValueError("Cần >= 2 chuỗi có cùng độ dài")
    length = len(chains[0])
    half = length // 2
    if half < 2:
        raise ValueError("Mỗi nửa chuỗi phải có >= 2 mẫu")

    # Bỏ điểm cuối nếu độ dài lẻ, để hai nửa bằng nhau.
    pieces = []
    for chain in chains:
        pieces.append(chain[:half])
        pieces.append(chain[half:2 * half])

    m = len(pieces)
    n = half
    within = mean(variance(piece) for piece in pieces)  # W
    if within == 0.0:
        return inf

    between = n * variance([mean(piece) for piece in pieces])  # B
    var_hat = ((n - 1) / n) * within + between / n
    return sqrt(var_hat / within)


def quantile(data, probability):
    """Phân vị thực nghiệm: nội suy tuyến tính giữa các bậc."""
    if not data or not 0.0 <= probability <= 1.0:
        raise ValueError("Data hoặc probability không hợp lệ")
    ordered = sorted(data)
    position = probability * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    ratio = position - lower
    return ordered[lower] * (1.0 - ratio) + ordered[upper] * ratio


starting_values = (0.10, 0.35, 0.65, 0.90)
seeds = (11, 22, 33, 44)

chains = []
acceptance_rates = []
for start, seed in zip(starting_values, seeds):
    chain, rate = random_walk_metropolis(start, seed)
    chains.append(chain)
    acceptance_rates.append(rate)

all_samples = [value for chain in chains for value in chain]
posterior_mean_estimate = mean(all_samples)

print("Số chuỗi:", len(chains))
print("Số mẫu mỗi chuỗi sau warmup:", len(chains[0]))
print("Mean từ MCMC:", round(posterior_mean_estimate, 4))
print("Mean giải tích:", round(9 / 14, 4))
print("Khoảng khả tín 95% xấp xỉ:",
      round(quantile(all_samples, 0.025), 4),
      round(quantile(all_samples, 0.975), 4))
print("Tỷ lệ chấp nhận từng chuỗi:",
      [round(rate, 3) for rate in acceptance_rates])
print("Split R-hat (cổ điển):", round(classical_split_rhat(chains), 4))

# Kiểm tra điều kiện hình thức, không thay thế chẩn đoán MCMC:
assert len(chains) == 4
assert all(len(chain) == 10_000 for chain in chains)
assert all(0.0 < value < 1.0 for value in all_samples)
```

**Đọc kết quả:** Trung bình mô phỏng `posterior_mean_estimate` nên **gần `9/14`** khi chuỗi đã khám phá posterior đủ tốt và sai số Monte Carlo nhỏ. Không có phép lấy mẫu ngẫu nhiên nào buộc con số phải bằng chính xác `0,642857` đến mọi chữ số. Khoảng 95% từ `quantile` là **khoảng khả tín hậu nghiệm xấp xỉ** theo mẫu; không phải khoảng tin cậy tần suất (*frequentist confidence interval*).

### 5.1. Tại sao không ép `theta` về `[0,1]` bằng `clip`?

Giả sử proposal sinh `1,08`, ngoài miền tham số. Mã đặt `log_target(1.08)=-inf`, nên đề xuất bị từ chối và giữ trạng thái cũ. Đó là một bước hợp lệ của random-walk Metropolis với **target bằng 0 ngoài miền**.

Nếu thay bằng `proposal = min(1, max(0, proposal))`, phân phối proposal đã bị thay đổi (và có thể tích lũy khối xác suất ở biên). Khi đó **không thể tự động dùng công thức tỷ lệ chấp nhận cho Gaussian đối xứng trên trục số**. Một cách khác là lấy mẫu biến đổi \(z=\operatorname{logit}(\theta)\) và nhớ cộng **Jacobian** vào log density trên `z`; đó là một kỹ thuật khác cần chứng minh và kiểm thử riêng.

### 5.2. Vì sao gọi nhiều chuỗi độc lập?

Bốn chuỗi có điểm đầu `0,10;0,35;0,65;0,90` giúp kiểm tra khả năng các chuỗi **đi về cùng vùng phân phối** thay vì chỉ đi gần nơi khởi đầu. Các chuỗi sử dụng seed khác nhau; sau khi tách dữ liệu và chọn mô hình, mỗi chuỗi cần chạy độc lập theo quy tắc MCMC đã định.

Việc các chuỗi có **giá trị trung bình tương tự** là tín hiệu tích cực, không phải chứng minh đã hội tụ. Với posterior nhiều đỉnh (multimodal), các chuỗi có thể cùng bị kẹt ở một đỉnh nếu khởi tạo kém; cần kiểm tra kiến thức mô hình, các vùng xác suất cao và thiết kế phép lấy mẫu.

### 5.3. Warmup/burn-in không phải nút “xóa lỗi”

Các mẫu rất sớm có thể phản ánh mạnh điểm khởi tạo trước khi chuỗi khám phá phân phối mục tiêu. Vì thế thường bỏ một phần **warmup** ban đầu.

Nhưng:

- Không tồn tại số warmup cố định phù hợp mọi bài toán.
- Bỏ 2.000 mẫu đầu **không bảo đảm** các mẫu còn lại đã tới phân phối dừng.
- Nếu chuỗi bị kẹt, kéo dài warmup hoặc lấy thêm thật nhiều mẫu chưa chắc giải quyết nguyên nhân.
- Một số thuật toán hiện đại dùng warmup để **điều chỉnh tham số proposal**; khi đã lấy mẫu để suy luận, không nên tiếp tục điều chỉnh tùy tiện mà không kiểm chứng điều kiện bảo đảm của thuật toán.

Mã trên dùng proposal cố định và chỉ bỏ các bước đầu để minh họa nguyên lý; thời lượng warmup cần được đánh giá, không phải mặc định `2.000` là “đúng”.

## 6. Chẩn đoán chất lượng mẫu: đừng chỉ nhìn số lượng

Một kết quả MCMC đáng tin cần ít nhất ba loại kiểm tra:

1. **Chuỗi có di chuyển giữa các vùng quan trọng của posterior không?** Quan sát trace, tính trộn (*mixing*) và sự ổn định giữa các chuỗi.
2. **Mức độ phụ thuộc giữa các mẫu lớn đến đâu?** Quan sát tự tương quan và ước lượng **ESS**.
3. **Ước lượng đại lượng quan tâm chính xác đến mức nào?** Xem **MCSE**, đặc biệt với mean, quantile hoặc xác suất ở vùng đuôi.

Một “điểm xanh” của một chỉ số **không tự bảo đảm** tính đúng đắn của posterior, vì hội tụ của sampler và **đúng mô hình** là hai vấn đề riêng.

### 6.1. Trace plot: nhìn lịch sử từng chuỗi

Vẽ trục ngang là số bước MCMC sau warmup, trục dọc là giá trị \(\theta^{(t)}\), dùng màu/đường riêng cho mỗi chuỗi.

**Dấu hiệu tích cực:** Các chuỗi liên tục di chuyển quanh một vùng phân phối tương tự, không bị kẹt dài ở một giá trị, không còn xu hướng tăng/giảm kéo dài và các chuỗi được khởi tạo khác nhau tạo dấu vết chồng lấp đáng kể.

**Dấu hiệu cảnh báo:**

- Chuỗi 1 chỉ quanh `0,2`, chuỗi 2 chỉ quanh `0,8` dù cùng nhắm một posterior.
- Chuỗi tăng dần hoặc giảm dần qua hầu hết thời gian giữ mẫu.
- Nhiều đoạn dài có giá trị lặp gần như không đổi vì đề xuất bị từ chối.
- Chuỗi chỉ qua lại trong một vùng nhỏ, chưa thăm vùng khác có xác suất đáng kể.

Có thể tạo trace plot với thư viện Matplotlib **nếu đã cài đặt**, sau khi chạy mã mục 5:

```python
# Đoạn tùy chọn, yêu cầu matplotlib.
import matplotlib.pyplot as plt

fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
for index, chain in enumerate(chains):
    axes[0].plot(chain, alpha=0.55, linewidth=0.6,
                 label=f"Chain {index + 1}")
    axes[1].hist(chain, bins=45, alpha=0.35, density=True,
                 label=f"Chain {index + 1}")

axes[0].set_ylabel("theta")
axes[0].set_title("Trace sau warmup")
axes[0].legend()
axes[1].set_xlabel("Giá trị theta")
axes[1].set_ylabel("Mật độ xấp xỉ")
axes[1].legend()
plt.tight_layout()
plt.show()
```

Hai biểu đồ ở trên là **trace theo thời gian** và **histogram hậu nghiệm theo từng chuỗi**. Phân phối biên trông giống nhau là hữu ích, nhưng histogram **làm mất thứ tự theo thời gian**, nên không thay được trace hoặc chẩn đoán tự tương quan.

### 6.2. Autocorrelation: mẫu liên tiếp phụ thuộc tới mức nào?

Với chuỗi dừng có phương sai hữu hạn, tự tương quan tại độ trễ `k` là:

\[
\rho_k =
\operatorname{Corr}(\theta^{(t)},\theta^{(t+k)}).
\]

- \(\rho_1\) lớn dương: hai bước liên tiếp thường giống nhau; chuỗi có thể trộn chậm.
- \(\rho_k\) vẫn đáng kể tại nhiều độ trễ: các mẫu cách nhau nhiều bước vẫn chứa thông tin trùng lặp.
- Tự tương quan nhỏ có thể cho biết trộn tốt hơn, nhưng **không bảo đảm** chuỗi đã khám phá tất cả các mode.

Autocorrelation cũng có thể **âm** tùy thuật toán và bài toán; không được mặc định mọi tương quan theo độ trễ đều dương. Đo \(\rho_k\) trên mẫu hữu hạn có nhiễu và phụ thuộc vào việc chuỗi có dừng/ổn định hay không.

### 6.3. Effective sample size (ESS)

Giả sử có `S` mẫu MCMC nhưng các mẫu tương quan nhau. Với một đại lượng vô hướng có chuỗi tự tương quan thỏa điều kiện phù hợp, ta viết gần đúng:

\[
\operatorname{ESS}
\approx
\frac{S}{1+2\sum_{k=1}^{\infty}\rho_k}.
\]

Định nghĩa theo hiệu quả phương sai này giúp diễn giải: `S=40.000` mẫu có thể chỉ đem lại lượng thông tin về **trung bình** tương đương một số ít mẫu độc lập nếu sự phụ thuộc lớn. Việc ước lượng tổng vô hạn cần cách **cắt/truncation** ổn định và xử lý tự tương quan; không nên tự cộng mọi lag ồn ào.

**ESS là đại lượng phụ thuộc hàm đang ước lượng.** Các phần mềm hiện đại thường cung cấp:

- **Bulk ESS:** thông tin hiệu quả đối với vùng trung tâm của phân phối.
- **Tail ESS:** thông tin hiệu quả liên quan các vùng đuôi và phân vị.

Không có con số ESS “đạt” tuyệt đối cho mọi mục tiêu. Ví dụ, khi cần đánh giá xác suất sự kiện rất hiếm ở đuôi, số lượng mẫu hữu hiệu tại đuôi quan trọng hơn riêng độ chính xác của trung bình. ESS chỉ nên được diễn giải **khi các chuỗi đủ ổn định để việc ước lượng tự tương quan có ý nghĩa**.

### 6.4. R-hat: so sánh biến thiên giữa và trong các chuỗi

R-hat (\(\widehat{R}\)) thường so sánh sự phân tán **giữa các chuỗi** với sự phân tán **bên trong chuỗi**. Trực giác: nếu chuỗi bắt đầu khác nhau nhưng đã khám phá cùng phân phối, các ước lượng giữa-trong sẽ tương thích hơn.

Với `m` chuỗi có độ dài `n`, gọi:

- `W` là trung bình phương sai mẫu trong từng chuỗi.
- \(B=n\operatorname{Var}(\overline{\theta}_1,\ldots,\overline{\theta}_m)\) là thành phần biến thiên giữa các trung bình chuỗi.

Một dạng R-hat **cổ điển** dùng:

\[
\widehat{V}
=\frac{n-1}{n}W+\frac{B}{n},
\qquad
\widehat{R}=\sqrt{\frac{\widehat{V}}{W}}.
\]

Khi `W=0`, công thức không dùng được để chứng minh hội tụ (có thể báo không xác định/vô hạn). **Split R-hat** chia mỗi chuỗi thành hai nửa để nhận biết một số dạng thay đổi trong chính chuỗi. Mã mục 5 triển khai ý tưởng split cổ điển này để học phép tính, **không thay thế** các chẩn đoán hiện đại.

Trong thực tế nên ưu tiên **rank-normalized, split và folded R-hat** từ thư viện MCMC chuyên dụng, vì R-hat cổ điển có thể bỏ sót vấn đề khi phân phối lệch, đuôi nặng hoặc các chuỗi cùng hình dạng trung bình nhưng khác độ phân tán.

Giá trị \(\widehat{R}\) **gần 1** là mong muốn; nhiều quy trình dùng mức `1,01` như **ngưỡng cảnh báo tham khảo**, chứ không phải định lý rằng \(\widehat{R}\le1,01\) bảo đảm hội tụ. Một mô hình có \(\widehat{R}=1,00\) vẫn có thể sai do sampler bị kẹt cùng một mode hoặc do mô hình sai. Nếu \(\widehat{R}\) lớn, cần kiểm tra trace, khởi tạo, tham số proposal và thời gian lấy mẫu.

### 6.5. Monte Carlo standard error (MCSE)

**Độ lệch chuẩn hậu nghiệm** thể hiện độ bất định về \(\theta\) khi đã biết dữ liệu và mô hình. **MCSE** lại đo **sai số số học do dùng lượng mẫu Monte Carlo hữu hạn** để ước lượng một đại lượng của posterior.

Đối với **trung bình** trong điều kiện chuỗi đủ ổn định và ESS được ước lượng phù hợp:

\[
\operatorname{MCSE}(\widehat{\mu})
\approx
\frac{\operatorname{SD}_{\mathrm{posterior}}(\theta)}
{\sqrt{\operatorname{ESS}_{\mathrm{mean}}}}.
\]

Ví dụ dùng SD hậu nghiệm \(\approx0,124\) và **giả sử** ESS cho trung bình chỉ bằng 100:

\[
\operatorname{MCSE}(\widehat{\mu})\approx0,124/\sqrt{100}=0,0124.
\]

Nếu ESS tăng lên 10.000 trong cùng điều kiện, MCSE xấp xỉ `0,00124`. Những số ESS 100 và 10.000 ở đây **chỉ là giả định minh họa**, không phải kết quả đã chạy mã.

**Không nhầm:** Posterior SD `0,124` có thể vẫn lớn dù MCSE nhỏ; lấy thêm mẫu MCMC làm ta **tính posterior chính xác hơn**, chứ không làm **dữ liệu lịch sử chứa nhiều thông tin hơn**. Để giảm bất định thống kê về \(\theta\) cần thêm dữ liệu phù hợp, thông tin prior hợp lệ hoặc mô hình tốt hơn, chứ không chỉ kéo dài chuỗi.

## 7. Quy trình chẩn đoán và quyết định có dùng kết quả hay không

Một quy trình kiểm tra kết quả MCMC trước khi đưa vào báo cáo:

| Bước | Hành động | Câu hỏi cần trả lời |
| --- | --- | --- |
| 1. Kiểm tra mô hình | Rà soát likelihood, prior, dữ liệu, miền tham số | Posterior mục tiêu được định nghĩa đúng không? |
| 2. Chạy nhiều chuỗi | Khởi tạo hợp lệ ở các vùng khác nhau, seed khác nhau | Kết quả có phụ thuộc điểm xuất phát không? |
| 3. Kiểm tra trace | Xem xu thế, đoạn đứng yên, vùng chưa được thăm | Chuỗi có đang di chuyển đủ giữa vùng quan trọng không? |
| 4. Kiểm tra chẩn đoán | Rank-normalized split/folded R-hat, bulk/tail ESS | Có cảnh báo không hội tụ hoặc lượng mẫu hữu hiệu thấp không? |
| 5. Kiểm tra MCSE | Tính MCSE cho mean, quantiles, xác suất cần báo | Sai số Monte Carlo có nhỏ so với mức chính xác cần không? |
| 6. Kiểm tra phân phối | So các chain histogram, mật độ, phân vị, benchmark | Có chuỗi nào bị lệch hoặc thiếu mode không? |
| 7. Kiểm tra mô hình | Posterior predictive checks, sensitivity prior | Mô hình có mô tả dữ liệu và câu hỏi thực tế hợp lý không? |
| 8. Báo kết quả | Nêu posterior summary và giới hạn chẩn đoán | Người đọc có hiểu độ bất định và điều kiện áp dụng không? |

### 7.1. Nếu trace đứng yên lâu

Có thể do proposal quá lớn khiến hầu hết bước bị từ chối, hoặc sampler bị kẹt trong một vùng xác suất cao khó thoát. Hãy xem tỷ lệ chấp nhận, trace và histogram; điều chỉnh proposal **trước khi chạy lại**. Nếu posterior nhiều đỉnh cách xa nhau, random-walk Metropolis địa phương có thể rất kém; cần xem xét các phương pháp lấy mẫu phù hợp hơn.

### 7.2. Nếu trace di chuyển nhưng ESS thấp

Các bước có thể quá gần nhau và tự tương quan cao. Có thể thử proposal thích hợp hơn, tái tham số hóa mô hình hoặc dùng thuật toán hiệu quả hơn. **Lấy thêm mẫu** giúp giảm MCSE nếu sampler đang đúng và ổn định, nhưng khi ESS tăng rất chậm thì cần giải quyết nguyên nhân thay vì chỉ tăng số bước.

### 7.3. Nếu R-hat lớn dù có rất nhiều mẫu

Có thể các chuỗi chưa trộn đều, khác vùng phân phối hoặc có thay đổi theo thời gian. Tăng số lượng chuỗi không tự khắc phục được vấn đề. Nên kiểm tra khởi tạo, mô hình, posterior khó nhận diện, mức tương quan và lựa chọn thuật toán.

### 7.4. Nếu các chỉ số tốt nhưng kết quả phi lý

Chẩn đoán MCMC đánh giá khả năng **đã lấy mẫu từ target của chương trình** chứ không chứng minh target đúng với thế giới. Hãy kiểm tra:

- Dữ liệu có bị đếm trùng hoặc phân nhóm không?
- Prior có quá mạnh hay sai miền hỗ trợ không?
- Likelihood có giả định độc lập sai hoặc bỏ biến quan trọng không?
- Mô hình có tạo được dữ liệu tương tự dữ liệu quan sát qua **posterior predictive checks** không?
- Khi đổi prior hợp lý, kết luận có thay đổi mạnh không?

**Một chuỗi hội tụ về phân phối sai vẫn cho kết quả sai.**

## 8. Cách dùng công cụ chẩn đoán MCMC chuyên biệt

Trong ví dụ Python thuần, ta tự tính **split R-hat cổ điển** để hiểu công thức. Với công việc thực tế, hãy dùng phần mềm hỗ trợ chẩn đoán đã được kiểm thử và chú ý **đúng hình dạng đầu vào**.

Ví dụ sau dùng thư viện **ArviZ** nếu môi trường đã cài; `chains` là danh sách được tạo ở mục 5, mỗi phần tử có cùng `10.000` mẫu hậu warmup:

```python
# Đoạn tùy chọn; yêu cầu arviz và numpy đã cài.
import arviz as az
import numpy as np

draws = np.asarray(chains)  # shape = (chains=4, draws=10_000)
idata = az.from_dict(posterior={"theta": draws})

print(az.summary(idata, var_names=["theta"]))
print("R-hat hiện đại:", az.rhat(idata))
print("Bulk ESS:", az.ess(idata, method="bulk"))
print("Tail ESS:", az.ess(idata, method="tail"))
print("MCSE trung bình:", az.mcse(idata, method="mean"))
```

Ở đây, hai trục `(chain, draw)` là bắt buộc. Nếu vô tình đưa vào mảng `(draw, chain)`, phần mềm có thể hiểu sai dữ liệu và báo chẩn đoán vô nghĩa. Hãy kiểm tra phiên bản thư viện, API và định nghĩa chẩn đoán khi đưa mã vào dự án thật.

Trong mô hình HMC/NUTS hiện đại, ngoài R-hat và ESS cần xem thêm **divergent transitions**, năng lượng, độ sâu cây hoặc các chỉ báo được chính phần mềm lấy mẫu cung cấp. Những cảnh báo đó thường liên quan hình học posterior và việc tích phân quỹ đạo; thuật toán random-walk Metropolis trong bài này **không có** chẩn đoán “divergence HMC” theo cùng nghĩa.

## 9. Trích xuất kết quả hậu nghiệm để ra quyết định

Một báo cáo không nên chỉ đưa `posterior_mean`. Tùy câu hỏi, có thể báo:

- **Trung bình/trung vị posterior:** điểm đại diện của tham số.
- **Độ lệch chuẩn posterior:** độ bất định về tham số theo mô hình.
- **Khoảng khả tín 95%:** khoảng chứa 95% khối xác suất hậu nghiệm theo cách chọn khoảng cụ thể (ví dụ khoảng equal-tail).
- **Xác suất vượt ngưỡng:** \(P(\theta>t\mid y)\), xấp xỉ bằng tỷ lệ mẫu MCMC thỏa \(\theta^{(s)}>t\).
- **Chẩn đoán MCMC:** R-hat, ESS, MCSE và các cảnh báo để người đọc hiểu độ đáng tin của xấp xỉ.

Ví dụ muốn tính xác suất posterior rằng tỷ lệ hoàn thành lớn hơn 60%:

```python
threshold = 0.60
prob_above_threshold = sum(
    theta > threshold for theta in all_samples
) / len(all_samples)
print("Ước lượng P(theta > 0.60 | y):",
      round(prob_above_threshold, 4))
```

Đây là xác suất **trong mô hình** rằng \(\theta\) lớn hơn 0,60 sau khi biết dữ liệu. Nó **không đồng nghĩa** xác suất một học viên cụ thể sẽ hoàn thành, và cũng không chứng minh một hành động hỗ trợ sẽ gây ra thay đổi tỷ lệ.

Với bài toán dự đoán thực tế, nên phân biệt:

\[
p(\theta\mid y)
\quad\text{và}\quad
p(y_{\mathrm{new}}\mid y)
=\int p(y_{\mathrm{new}}\mid\theta)p(\theta\mid y)\,d\theta.
\]

Đại lượng thứ nhất là posterior **tham số**; đại lượng thứ hai là **posterior predictive distribution** cho dữ liệu mới. Dự đoán có thể chứa cả bất định tham số và tính ngẫu nhiên của quan sát mới. Với Bernoulli một quan sát mới trong ví dụ:

\[
P(Y_{\mathrm{new}}=1\mid y)
=\mathbb{E}[\theta\mid y]
=\frac{9}{14}.
\]

Phép đồng nhất cuối chỉ đúng theo mô hình Bernoulli với cùng \(\theta\) cho người học mới; không tự suy rộng sang nhóm khác hoặc giai đoạn dữ liệu thay đổi.

## 10. Chi phí tính toán, khả năng khái quát hóa và các lựa chọn thay thế

### 10.1. MCMC có thể tốn kém

Mỗi bước MCMC thường phải tính log posterior hoặc một phần chi phí tương tự. Với mô hình có nhiều hàng dữ liệu, nhiều tham số hoặc likelihood phức tạp, **số lượt tính target** và chi phí mỗi lượt có thể rất lớn. Các chuỗi độc lập có thể chạy song song về mặt thiết kế hệ thống, nhưng không được giả định mọi môi trường đều có đủ tài nguyên.

Để so sánh cách lấy mẫu, cần nhìn **ESS trên một đơn vị thời gian** cho đại lượng quan tâm, chứ không chỉ số bước/giây. Chuỗi sinh nhiều mẫu nhưng gần như giống nhau có thể kém hiệu quả hơn chuỗi có ít mẫu mà ESS cao.

### 10.2. MCMC, tối ưu và suy luận xấp xỉ khác nhau

| Phương pháp | Kết quả chính | Khi nào phù hợp? |
| --- | --- | --- |
| Nghiệm hậu nghiệm giải tích | Phân phối/đại lượng tính được bằng công thức | Mô hình liên hợp đơn giản, đủ điều kiện |
| MAP/MLE | Điểm ước lượng tối ưu | Khi chủ yếu cần giá trị điểm và độ bất định đầy đủ không phải mục tiêu |
| Variational inference (VI) | Phân phối xấp xỉ được tối ưu trong một họ chọn trước | Bài toán lớn cần tốc độ; cần kiểm tra sai lệch xấp xỉ |
| MCMC | Mẫu phụ thuộc nhằm đại diện posterior | Khi cần mô tả độ bất định và có thể chi trả chi phí lấy mẫu |
| Monte Carlo trực tiếp | Mẫu độc lập từ một phân phối có thể lấy trực tiếp | Khi có sampler đúng và thuận tiện |

**MCMC không phải luôn là lựa chọn tối ưu.** Với Beta–Bernoulli đã có \(\operatorname{Beta}(9,5)\), dùng công thức hoặc sampler Beta trực tiếp nhanh và đơn giản hơn. Với mô hình thực tế, lựa chọn phụ thuộc kích thước dữ liệu, độ khó posterior, yêu cầu chất lượng ước lượng và năng lực vận hành.

### 10.3. Lấy mẫu tốt chưa đủ để khái quát hóa

Một posterior phù hợp với dữ liệu quá khứ không mặc nhiên dự đoán tốt dữ liệu tương lai. Khi mục tiêu là dự báo tình trạng học viên hoặc chất lượng mô hình cổ điển, vẫn cần:

1. Chọn cách chia dữ liệu train/validation/test không rò rỉ, theo người học hoặc theo thời gian khi phù hợp.
2. Xây dựng likelihood, prior và đặc trưng chỉ dựa trên thông tin hợp lệ ở thời điểm dự đoán.
3. Kiểm tra **posterior predictive performance** trên dữ liệu chưa tham gia fitting.
4. Phân tích sai số theo nhóm, calibration khi dự báo xác suất và phân phối dữ liệu thay đổi.
5. Theo dõi độ bất định mô hình riêng với **sai số Monte Carlo**.

Kết quả \(\widehat{R}\) tốt và ESS cao chỉ hỗ trợ nhận xét rằng **thuật toán đã xấp xỉ posterior theo mô hình**, không chứng minh dự báo ngoài mẫu chính xác hoặc quyết định nghiệp vụ có hiệu quả nhân quả.

## 11. Các ngộ nhận thường gặp

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “Chạy càng nhiều bước thì chắc chắn đúng” | Nếu sampler bị kẹt, mô hình sai hoặc cách cài đặt sai, thêm bước không bảo đảm sửa được |
| “Mẫu sau warmup luôn độc lập” | Chuỗi vẫn là Markov, thường có tự tương quan |
| “Acceptance rate rất cao nghĩa là tốt” | Bước quá nhỏ có thể chấp nhận nhiều nhưng trộn rất chậm |
| “R-hat bằng 1 chứng minh hội tụ” | R-hat là chẩn đoán, không phải chứng minh toán học hoàn chỉnh |
| “ESS bằng số mẫu lưu” | ESS phụ thuộc mức tương quan và đại lượng quan tâm |
| “Tăng số mẫu làm posterior hẹp lại” | Chỉ giảm MCSE; posterior SD do dữ liệu và mô hình quyết định |
| “Khoảng credible 95% là confidence interval 95%” | Hai khái niệm có cách diễn giải xác suất khác nhau |
| “Từ chối proposal thì bỏ luôn điểm đó” | Cần giữ trạng thái cũ như một bước của Markov chain |
| “R-hat/ESS tốt là mô hình đúng” | Vẫn phải kiểm tra prior, likelihood, dữ liệu và posterior predictive checks |
| “Dùng test để chỉnh tham số MCMC nhằm làm điểm dự báo đẹp hơn không sao” | Nếu test ảnh hưởng việc chọn mô hình/quy tắc, đánh giá ngoài mẫu có thể bị lạc quan |

## 12. Bài tập tự luyện

### Bài 1 — Tính posterior bằng tay

Quan sát `8` thành công và `2` thất bại theo mô hình Bernoulli với prior \(\operatorname{Beta}(3,2)\).

**Yêu cầu:** Viết posterior, trung bình posterior và giải thích vì sao khác tỷ lệ quan sát `8/10`.

### Bài 2 — Một bước Metropolis

Giả sử target có mật độ không chuẩn hóa \(\widetilde{\pi}(\theta)\) với:

\[
\widetilde{\pi}(a)=0{,}4,\qquad
\widetilde{\pi}(b)=0{,}1,
\]

và proposal giữa `a` và `b` **đối xứng**.

**Yêu cầu:** Tính xác suất chấp nhận khi đề xuất chuyển \(a\to b\) và khi đề xuất \(b\to a\). Nếu từ chối, mẫu tiếp theo là gì?

### Bài 3 — Phân biệt độ bất định

Một báo cáo có SD posterior của \(\theta\) bằng `0,15` và MCSE của posterior mean bằng `0,003`. Người đọc yêu cầu “chạy MCMC thêm để SD posterior giảm xuống 0,05”.

**Yêu cầu:** Giải thích vì sao yêu cầu này nhầm lẫn hai loại độ bất định; muốn giảm bất định về \(\theta\) cần thay đổi điều gì?

### Bài 4 — Chẩn đoán chuỗi

Hai chuỗi sau warmup cùng có 10.000 bước, nhưng:

- Chuỗi A chuyển quanh `0,3` với nhiều giá trị lặp lại dài.
- Chuỗi B chuyển quanh `0,8`; cả hai có rất ít lần sang vùng còn lại.

**Yêu cầu:** Những dấu hiệu cảnh báo nào xuất hiện? Có nên gộp 20.000 điểm và báo trung bình làm kết quả cuối ngay không? Nêu ít nhất ba việc nên kiểm tra tiếp.

### Bài 5 — Phân loại báo cáo

Một hệ thống cần ước lượng \(P(\theta>0,6\mid y)\). Đã có `40.000` mẫu MCMC sau warmup, `25.000` điểm thỏa \(\theta>0,6\).

**Yêu cầu:** Ước lượng xác suất là bao nhiêu? Có thể lấy \(\sqrt{\hat p(1-\hat p)/40.000}\) làm MCSE một cách chắc chắn không, nếu các mẫu có tự tương quan mạnh? Vì sao?

<details>
<summary>Đáp án và gợi ý tự đối chiếu</summary>

**Bài 1:** Posterior là \(\operatorname{Beta}(3+8,2+2)=\operatorname{Beta}(11,4)\). Trung bình bằng \(11/(11+4)=11/15\approx0,7333\). Tỷ lệ mẫu là `0,8`; prior có ảnh hưởng khi số quan sát nhỏ.

**Bài 2:** Đề xuất \(a\to b\) có xác suất chấp nhận \(\min\left(1,\frac{0{,}1}{0{,}4}\right)=0{,}25\). Đề xuất \(b\to a\) có xác suất chấp nhận \(\min\left(1,\frac{0{,}4}{0{,}1}\right)=1\). Khi đề xuất bị từ chối, chuỗi **giữ trạng thái hiện tại** làm mẫu tiếp theo.

**Bài 3:** `0,15` mô tả độ rộng posterior theo dữ liệu và prior; `0,003` là sai số xấp xỉ trung bình posterior do mẫu hữu hạn. Lấy thêm mẫu có thể làm **MCSE giảm**, không làm phân phối posterior thật hẹp hơn. Muốn giảm bất định tham số cần thêm dữ liệu thích hợp, bổ sung thông tin có cơ sở hoặc cải thiện mô hình.

**Bài 4:** Cảnh báo về **mixing kém**, khả năng nhiều mode và/hoặc proposal không phù hợp; các chuỗi chưa khám phá cùng posterior. Không nên gộp và báo kết quả như đã hội tụ. Nên xem trace/histogram, R-hat, bulk/tail ESS, tỷ lệ chấp nhận, thử khởi tạo/thuật toán khác và kiểm tra cấu trúc posterior.

**Bài 5:** Ước lượng xác suất `25.000/40.000=0,625`. Công thức sai số chuẩn Bernoulli với mẫu **độc lập** không đủ khi các mẫu chỉ báo \(\mathbf{1}[\theta>0,6]\) tương quan theo chuỗi Markov. Cần MCSE hoặc ESS phù hợp cho **xác suất sự kiện**, có xét tự tương quan và độ ổn định giữa các chuỗi.

</details>

## 13. Bảng kiểm khi sử dụng MCMC

- [ ] Đã viết rõ biến ngẫu nhiên, tham số, likelihood, prior, posterior mục tiêu.
- [ ] Đã kiểm tra miền tham số và mật độ mục tiêu, tránh đề xuất/bước biến đổi sai.
- [ ] Đã xác định thuật toán MCMC và điều kiện áp dụng, không mặc định mọi phương pháp đều như random-walk Metropolis.
- [ ] Đã chạy nhiều chuỗi độc lập với khởi tạo và seed phù hợp.
- [ ] Đã phân biệt warmup với mẫu giữ lại, không xem warmup cố định là chứng minh hội tụ.
- [ ] Đã xem trace, so sánh từng chuỗi và kiểm tra tự tương quan.
- [ ] Đã xem rank-normalized split/folded R-hat cùng bulk/tail ESS bằng công cụ phù hợp.
- [ ] Đã đánh giá MCSE của **đại lượng thực sự cần báo cáo**.
- [ ] Đã kiểm tra posterior predictive và độ nhạy prior; không coi hội tụ là bằng chứng mô hình đúng.
- [ ] Đã đối chiếu nghiệm giải tích hoặc ví dụ nhỏ khi có thể.
- [ ] Đã báo cả ước lượng, khoảng bất định, chất lượng chẩn đoán và giới hạn suy luận.
- [ ] Nếu dùng kết quả để dự đoán, đã đánh giá ngoài mẫu và ngăn rò rỉ dữ liệu.

**Ghi nhớ:** MCMC tạo **chuỗi mẫu phụ thuộc** nhằm xấp xỉ một phân phối xác suất khó lấy mẫu trực tiếp. Việc đếm được nhiều mẫu không đủ: cần kiểm tra **chuỗi có trộn không (trace và R-hat)**, **bao nhiêu thông tin hữu hiệu (ESS)** và **ước lượng cần báo chính xác tới đâu (MCSE)**. Đồng thời, một thuật toán lấy mẫu tốt chỉ có ý nghĩa khi **mô hình xác suất, dữ liệu và mục tiêu suy luận cũng được xác định đúng**.

