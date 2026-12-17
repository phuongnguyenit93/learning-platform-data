# Forward-backward và ước lượng phân phối trạng thái

Trong nhiều bài toán, dữ liệu quan sát được nhưng trạng thái sinh ra dữ liệu lại không quan sát trực tiếp. Ví dụ, ta thấy chuỗi tín hiệu cảm biến nhưng không biết chính xác thiết bị đang ở chế độ nào; ta nghe âm thanh nhưng không trực tiếp nhìn thấy trạng thái âm vị; hoặc ta quan sát các lần giao dịch nhưng muốn suy ra trạng thái ẩn của một quy trình. **Hidden Markov Model (HMM)** mô tả loại bài toán này bằng một chuỗi trạng thái ẩn và một chuỗi quan sát.

Thuật toán **forward-backward** tính xác suất của các trạng thái ẩn sau khi đã xét chuỗi quan sát. Phần *forward* tích lũy bằng chứng từ đầu chuỗi đến thời điểm hiện tại; phần *backward* bổ sung bằng chứng từ phần còn lại của chuỗi. Kết hợp hai phần, ta thu được phân phối hậu nghiệm của trạng thái tại từng thời điểm và xác suất của các cặp trạng thái liên tiếp. Những đại lượng này vừa hữu ích cho suy luận, vừa là thành phần cốt lõi của thuật toán Baum-Welch dùng để ước lượng tham số HMM.

Bài học thuộc chương **Mô hình chuỗi** của module **AI_MACHINE_LEARNING**. Nội dung đi từ cấu trúc HMM, truy hồi forward và backward, đến posterior state probabilities, ví dụ tính tay, xử lý sai số số học và thực hành bằng NumPy.

Các số liệu trong ví dụ là dữ liệu giả lập để minh họa phép tính.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả HMM bằng phân phối trạng thái ban đầu, ma trận chuyển trạng thái và mô hình phát xạ.
2. Phân biệt xác suất forward, xác suất backward và likelihood của toàn chuỗi.
3. Tính phân phối trạng thái hậu nghiệm tại từng thời điểm bằng forward-backward.
4. Tính xác suất hậu nghiệm của một chuyển trạng thái liên tiếp.
5. Phân biệt filtering, smoothing và decoding bằng Viterbi.
6. Giải thích cách dùng các phân phối hậu nghiệm trong bước E của Baum-Welch.
7. Xử lý underflow bằng scaling hoặc tính toán trong miền log.
8. Cài đặt forward-backward cho HMM rời rạc và kiểm tra các bất biến xác suất.

## 1. HMM và ký hiệu

### 1.1. Hai chuỗi: trạng thái ẩn và quan sát

Xét chuỗi thời gian có độ dài \(T\):

- \(z_t\): trạng thái ẩn tại thời điểm \(t\), nhận một trong \(K\) trạng thái \(1,\ldots,K\).
- \(o_t\): quan sát tại thời điểm \(t\).
- \(O=(o_1,\ldots,o_T)\): toàn bộ chuỗi quan sát.
- \(Z=(z_1,\ldots,z_T)\): một chuỗi trạng thái ẩn có thể có.

HMM giả định trạng thái tiếp theo chỉ phụ thuộc trạng thái hiện tại:

\[
P(z_t\mid z_1,\ldots,z_{t-1})
=P(z_t\mid z_{t-1}).
\]

Quan sát tại thời điểm \(t\) chỉ phụ thuộc trạng thái ẩn tại thời điểm đó:

\[
P(o_t\mid z_1,\ldots,z_T,o_1,\ldots,o_{t-1})
=P(o_t\mid z_t).
\]

Đây là các giả định Markov bậc một và độc lập có điều kiện của HMM cơ bản. Chúng giúp mô hình có cấu trúc xác suất gọn, nhưng cũng giới hạn loại phụ thuộc mà mô hình biểu diễn được.

### 1.2. Ba nhóm tham số

Một HMM được ký hiệu \(\lambda=(\pi,A,B)\):

| Ký hiệu | Ý nghĩa | Điều kiện |
| --- | --- | --- |
| \(\pi_i\) | \(P(z_1=i)\), xác suất trạng thái đầu tiên là \(i\) | \(\sum_i\pi_i=1\) |
| \(a_{ij}\) | \(P(z_{t+1}=j\mid z_t=i)\), xác suất chuyển từ \(i\) sang \(j\) | \(\sum_j a_{ij}=1\) với từng \(i\) |
| \(b_j(o)\) | \(P(o_t=o\mid z_t=j)\), xác suất phát ra quan sát \(o\) ở trạng thái \(j\) | Tổng xác suất trên miền quan sát bằng 1 |

Với quan sát rời rạc có \(V\) ký hiệu, \(B\) có thể lưu dưới dạng ma trận \(K\times V\), trong đó \(b_j(v)\) là xác suất phát ra ký hiệu \(v\) khi ở trạng thái \(j\). Với quan sát liên tục, \(b_j(o)\) là mật độ xác suất, chẳng hạn mật độ Gaussian; khi đó không yêu cầu tổng các giá trị mật độ bằng 1.

### 1.3. Xác suất của một chuỗi trạng thái và quan sát

Theo các giả định của HMM:

\[
P(Z,O\mid\lambda)
=\pi_{z_1}b_{z_1}(o_1)
\prod_{t=2}^{T}
a_{z_{t-1},z_t}b_{z_t}(o_t).
\]

Ta thường cần ba loại kết quả khác nhau:

- **Đánh giá chuỗi:** tính \(P(O\mid\lambda)\), tức likelihood của chuỗi quan sát dưới mô hình.
- **Suy luận trạng thái:** tính \(P(z_t=i\mid O,\lambda)\) cho mỗi thời điểm và trạng thái.
- **Giải mã đường đi:** tìm chuỗi trạng thái có xác suất đồng thời lớn nhất.

Forward-backward giải quyết hai mục đầu. Viterbi giải quyết mục thứ ba.

## 2. Forward: tích lũy bằng chứng từ đầu chuỗi

### 2.1. Định nghĩa

Đặt:

\[
\boxed{
\alpha_t(i)=P(o_1,\ldots,o_t,z_t=i\mid\lambda).
}
\]

\(\alpha_t(i)\) là xác suất đồng thời của hai sự kiện: đã quan sát đúng phần đầu chuỗi đến \(t\), và trạng thái tại \(t\) là \(i\). Đây chưa phải xác suất trạng thái đã chuẩn hóa vì nó còn chứa likelihood của phần quan sát.

### 2.2. Khởi tạo

Ở thời điểm đầu:

\[
\boxed{\alpha_1(i)=\pi_i b_i(o_1).}
\]

Ta nhân xác suất bắt đầu ở trạng thái \(i\) với xác suất trạng thái đó phát ra quan sát đầu tiên.

### 2.3. Truy hồi

Để kết thúc ở trạng thái \(j\) tại thời điểm \(t\), mô hình có thể đã ở bất kỳ trạng thái \(i\) nào tại \(t-1\), sau đó chuyển từ \(i\) sang \(j\). Cộng tất cả khả năng trước khi nhân xác suất phát xạ:

\[
\boxed{
\alpha_t(j)
=b_j(o_t)\sum_{i=1}^{K}\alpha_{t-1}(i)a_{ij}.
}
\]

Thứ tự thao tác có ý nghĩa:

1. Dùng ma trận chuyển trạng thái để dự đoán xác suất đến từng trạng thái ở thời điểm mới.
2. Nhân với xác suất trạng thái đó phát ra quan sát vừa nhận.
3. Giữ kết quả để dùng cho bước tiếp theo.

### 2.4. Kết thúc: likelihood của chuỗi

Ở thời điểm \(T\), trạng thái cuối có thể là bất kỳ trạng thái nào. Vì vậy:

\[
\boxed{
P(O\mid\lambda)=\sum_{i=1}^{K}\alpha_T(i).
}
\]

Tổng này là likelihood của toàn bộ chuỗi quan sát. Ta không cần liệt kê mọi chuỗi trạng thái có thể có.

## 3. Backward: tích lũy bằng chứng từ cuối chuỗi

### 3.1. Định nghĩa

Đặt:

\[
\boxed{
\beta_t(i)=P(o_{t+1},\ldots,o_T\mid z_t=i,\lambda).
}
\]

\(\beta_t(i)\) là xác suất quan sát phần **sau** thời điểm \(t\), với điều kiện trạng thái hiện tại là \(i\). Định nghĩa không bao gồm \(o_t\), vì vậy công thức truy hồi sẽ dùng quan sát ở thời điểm \(t+1\).

### 3.2. Khởi tạo tại cuối chuỗi

Khi đã ở thời điểm cuối, không còn quan sát nào phía sau cần giải thích:

\[
\boxed{\beta_T(i)=1,\quad i=1,\ldots,K.}
\]

Giá trị 1 biểu thị xác suất của chuỗi rỗng phía sau bằng 1.

### 3.3. Truy hồi ngược

Nếu trạng thái hiện tại là \(i\), trạng thái kế tiếp có thể là bất kỳ \(j\). Với mỗi khả năng, nhân xác suất chuyển, xác suất phát ra quan sát kế tiếp và xác suất giải thích được phần còn lại:

\[
\boxed{
\beta_t(i)
=\sum_{j=1}^{K}
a_{ij}b_j(o_{t+1})\beta_{t+1}(j).
}
\]

Ta tính từ \(t=T-1\) lùi về \(t=1\). Backward không cần biết trạng thái thực tế nào đã xảy ra; nó cộng xác suất trên mọi trạng thái tiếp theo có thể.

## 4. Kết hợp forward và backward để suy ra trạng thái

### 4.1. Xác suất hậu nghiệm của một trạng thái

Muốn biết trạng thái ở thời điểm \(t\) là \(i\) sau khi đã quan sát **toàn bộ** chuỗi, ta kết hợp:

- \(\alpha_t(i)\): bằng chứng từ đầu chuỗi đến \(t\), đồng thời trạng thái \(t\) là \(i\).
- \(\beta_t(i)\): bằng chứng từ sau \(t\) đến cuối chuỗi, với điều kiện trạng thái \(t\) là \(i\).

Do đó:

\[
P(z_t=i,O\mid\lambda)=\alpha_t(i)\beta_t(i).
\]

Chuẩn hóa theo likelihood toàn chuỗi:

\[
\boxed{
\gamma_t(i)
=P(z_t=i\mid O,\lambda)
=\frac{\alpha_t(i)\beta_t(i)}
{P(O\mid\lambda)}.
}
\]

\(\gamma_t(i)\) thường được gọi là *state posterior* hoặc xác suất trạng thái hậu nghiệm. Với mỗi thời điểm:

\[
\sum_{i=1}^{K}\gamma_t(i)=1.
\]

Nếu cần một dự đoán trạng thái riêng tại thời điểm \(t\), có thể chọn:

\[
\hat z_t=\arg\max_i\gamma_t(i).
\]

Đây là lựa chọn tốt nhất theo từng thời điểm và mất mát 0-1 riêng lẻ, không nhất thiết là đường đi hợp lệ có xác suất đồng thời lớn nhất.

### 4.2. Xác suất hậu nghiệm của một chuyển trạng thái

Trong huấn luyện, ta còn cần biết xác suất mô hình đã chuyển từ \(i\) ở thời điểm \(t\) sang \(j\) ở thời điểm \(t+1\), sau khi đã xét toàn bộ quan sát:

\[
\boxed{
\xi_t(i,j)
=P(z_t=i,z_{t+1}=j\mid O,\lambda)
=\frac{
\alpha_t(i)a_{ij}b_j(o_{t+1})\beta_{t+1}(j)
}{
P(O\mid\lambda)
}.
}
\]

Với mỗi cặp thời điểm liên tiếp:

\[
\sum_i\sum_j\xi_t(i,j)=1.
\]

Hai phép cộng biên phải nhất quán:

\[
\sum_j\xi_t(i,j)=\gamma_t(i),
\qquad
\sum_i\xi_t(i,j)=\gamma_{t+1}(j).
\]

Ý nghĩa thực tế: \(\gamma_t(i)\) là mức tin cậy rằng mô hình ở trạng thái \(i\) tại một thời điểm; \(\xi_t(i,j)\) là mức tin cậy rằng một chuyển tiếp cụ thể \(i\rightarrow j\) đã xảy ra giữa hai thời điểm.

### 4.3. Filtering và smoothing

Nếu chỉ dùng quan sát đến thời điểm \(t\), phân phối trạng thái là:

\[
P(z_t=i\mid o_1,\ldots,o_t,\lambda)
=\frac{\alpha_t(i)}{\sum_j\alpha_t(j)}.
\]

Đây là **filtering**: suy luận trực tuyến, chỉ dùng dữ liệu đã có.

Nếu dùng cả quan sát trước và sau thời điểm \(t\), ta có \(\gamma_t(i)\). Đây là **smoothing**: suy luận hồi cứu, có thể dùng thông tin tương lai để điều chỉnh đánh giá về trạng thái quá khứ.

Trong hệ thống giám sát trực tuyến, filtering thường phù hợp để ra quyết định ngay. Khi phân tích lại một chuỗi đã hoàn tất, smoothing thường cho ước lượng trạng thái tốt hơn vì tận dụng toàn bộ quan sát.

## 5. Ví dụ tính tay với HMM hai trạng thái

### 5.1. Thiết lập

Giả sử một cảm biến có hai trạng thái ẩn:

- \(R\): chế độ R.
- \(S\): chế độ S.

Mỗi thời điểm cảm biến phát ra một trong hai ký hiệu quan sát \(0\) hoặc \(1\). Tham số giả lập:

\[
\pi=
\begin{bmatrix}
0.6 & 0.4
\end{bmatrix},
\qquad
A=
\begin{bmatrix}
0.7 & 0.3\\
0.4 & 0.6
\end{bmatrix}.
\]

Ma trận phát xạ, với cột đầu là ký hiệu 0 và cột sau là ký hiệu 1:

\[
B=
\begin{bmatrix}
0.8 & 0.2\\
0.3 & 0.7
\end{bmatrix}.
\]

Chuỗi quan sát là:

\[
O=(0,1).
\]

### 5.2. Tính forward

Tại thời điểm 1, quan sát là 0:

\[
\alpha_1(R)=0.6\times0.8=0.48,
\]
\[
\alpha_1(S)=0.4\times0.3=0.12.
\]

Tại thời điểm 2, quan sát là 1:

\[
\begin{aligned}
\alpha_2(R)
&=0.2(0.48\times0.7+0.12\times0.4)\\
&=0.0768,
\end{aligned}
\]

\[
\begin{aligned}
\alpha_2(S)
&=0.7(0.48\times0.3+0.12\times0.6)\\
&=0.1512.
\end{aligned}
\]

Likelihood của chuỗi:

\[
P(O\mid\lambda)=0.0768+0.1512=\boxed{0.228}.
\]

### 5.3. Tính backward

Ở thời điểm cuối:

\[
\beta_2(R)=\beta_2(S)=1.
\]

Lùi về thời điểm 1, dùng xác suất phát ra ký hiệu 1:

\[
\beta_1(R)=0.7\times0.2+0.3\times0.7=0.35,
\]
\[
\beta_1(S)=0.4\times0.2+0.6\times0.7=0.50.
\]

### 5.4. Tính phân phối trạng thái hậu nghiệm

Tại thời điểm 1:

\[
\gamma_1(R)=\frac{0.48\times0.35}{0.228}
\approx0.7368,
\]
\[
\gamma_1(S)=\frac{0.12\times0.50}{0.228}
\approx0.2632.
\]

Tại thời điểm 2:

\[
\gamma_2(R)=\frac{0.0768}{0.228}
\approx0.3368,
\]
\[
\gamma_2(S)=\frac{0.1512}{0.228}
\approx0.6632.
\]

| Thời điểm | \(P(R\mid O,\lambda)\) | \(P(S\mid O,\lambda)\) |
| ---: | ---: | ---: |
| 1 | 0.7368 | 0.2632 |
| 2 | 0.3368 | 0.6632 |

Ở thời điểm 1, trạng thái R có xác suất hậu nghiệm cao hơn. Ở thời điểm 2, trạng thái S có xác suất hậu nghiệm cao hơn. Đây là hai quyết định theo từng thời điểm dựa trên toàn bộ chuỗi quan sát.

### 5.5. Tính phân phối chuyển trạng thái hậu nghiệm

Với hai thời điểm, \(\beta_2(j)=1\), nên:

\[
\xi_1(i,j)
=\frac{\alpha_1(i)a_{ij}b_j(o_2)}{0.228}.
\]

Tính từng trường hợp:

| Chuyển trạng thái | Tử số | \(\xi_1(i,j)\) |
| --- | ---: | ---: |
| \(R\rightarrow R\) | \(0.48\times0.7\times0.2=0.0672\) | 0.2947 |
| \(R\rightarrow S\) | \(0.48\times0.3\times0.7=0.1008\) | 0.4421 |
| \(S\rightarrow R\) | \(0.12\times0.4\times0.2=0.0096\) | 0.0421 |
| \(S\rightarrow S\) | \(0.12\times0.6\times0.7=0.0504\) | 0.2211 |

Tổng bốn xác suất xấp xỉ 1. Tổng theo hàng lần lượt bằng \(\gamma_1(R)\) và \(\gamma_1(S)\); tổng theo cột lần lượt bằng \(\gamma_2(R)\) và \(\gamma_2(S)\). Đây là cách kiểm tra nhanh phép tính.

## 8. Phân biệt forward-backward, Viterbi và các cách suy luận

| Phương pháp | Kết quả | Câu hỏi trả lời |
| --- | --- | --- |
| Forward | \(P(O\mid\lambda)\) và các giá trị tích lũy \(\alpha_t\) | Chuỗi quan sát có khả năng xảy ra đến mức nào? |
| Backward | Các giá trị \(\beta_t\) | Từ trạng thái hiện tại, phần quan sát tương lai có khả năng đến mức nào? |
| Forward-backward | \(\gamma_t(i)\), \(\xi_t(i,j)\) | Trạng thái/chuyển tiếp nào có xác suất hậu nghiệm bao nhiêu? |
| Viterbi | Một chuỗi trạng thái tối ưu \(Z^*\) | Đường đi trạng thái ẩn nào có xác suất đồng thời lớn nhất? |

Viterbi thay phép cộng trong truy hồi bằng phép lấy cực đại và lưu trạng thái tiền nhiệm. Nó tối ưu:

\[
Z^*=\arg\max_Z P(Z\mid O,\lambda).
\]

Ngược lại, forward-backward cộng xác suất trên tất cả đường đi phù hợp để lấy posterior biên tại từng thời điểm. Vì vậy, chuỗi gồm các trạng thái \(\arg\max_i\gamma_t(i)\) ở từng thời điểm có thể khác chuỗi Viterbi; thậm chí chuỗi chọn độc lập theo thời điểm có thể chứa một chuyển tiếp bị cấm trong ma trận \(A\).

## 9. Thực hành Python với NumPy

Ví dụ sau cài đặt forward-backward cho HMM có trạng thái và quan sát rời rạc. Các xác suất phát xạ được lưu theo thứ tự `emissionprob[state, symbol]`; quan sát là các số nguyên từ 0 đến \(V-1\).

### 9.1. Cài đặt

~~~bash
pip install numpy
~~~

### 9.2. Cài đặt forward-backward có scaling

~~~python
import numpy as np


def forward_backward(startprob, transmat, emissionprob, observations):
    """Return log-likelihood, state posteriors and transition posteriors."""
    startprob = np.asarray(startprob, dtype=float)
    transmat = np.asarray(transmat, dtype=float)
    emissionprob = np.asarray(emissionprob, dtype=float)
    observations = np.asarray(observations, dtype=int)

    if observations.ndim != 1 or observations.size == 0:
        raise ValueError("observations must be a non-empty 1D sequence")

    n_states = startprob.size
    if startprob.ndim != 1 or n_states == 0:
        raise ValueError("startprob must be a non-empty 1D vector")
    if transmat.shape != (n_states, n_states):
        raise ValueError("transmat must have shape (K, K)")
    if emissionprob.ndim != 2 or emissionprob.shape[0] != n_states:
        raise ValueError("emissionprob must have shape (K, V)")
    if np.any(startprob < 0) or not np.isclose(startprob.sum(), 1.0):
        raise ValueError("startprob must be a probability vector")
    if np.any(transmat < 0) or not np.allclose(
        transmat.sum(axis=1), 1.0
    ):
        raise ValueError("each transmat row must be a probability vector")
    if np.any(emissionprob < 0) or not np.allclose(
        emissionprob.sum(axis=1), 1.0
    ):
        raise ValueError("each emissionprob row must be a probability vector")
    if np.any(observations < 0) or np.any(
        observations >= emissionprob.shape[1]
    ):
        raise ValueError("observation symbol is outside the emission table")

    # Forward pass: normalize each time step and save its scale.
    T = observations.size
    alpha = np.zeros((T, n_states))
    scales = np.zeros(T)

    raw = startprob * emissionprob[:, observations[0]]
    scales[0] = raw.sum()
    if scales[0] <= 0:
        raise ValueError("the sequence has zero probability under this HMM")
    alpha[0] = raw / scales[0]

    for t in range(1, T):
        raw = (alpha[t - 1] @ transmat) * emissionprob[:, observations[t]]
        scales[t] = raw.sum()
        if scales[t] <= 0:
            raise ValueError("the sequence has zero probability under this HMM")
        alpha[t] = raw / scales[t]

    # Backward pass: use the same scaling convention as the forward pass.
    beta = np.ones((T, n_states))
    for t in range(T - 2, -1, -1):
        beta[t] = transmat @ (
            emissionprob[:, observations[t + 1]] * beta[t + 1]
        )
        beta[t] /= scales[t + 1]

    # Smoothed state posterior.
    gamma = alpha * beta
    gamma /= gamma.sum(axis=1, keepdims=True)

    # Posterior of each adjacent state pair.
    xi = np.zeros((max(T - 1, 0), n_states, n_states))
    for t in range(T - 1):
        next_factor = emissionprob[:, observations[t + 1]] * beta[t + 1]
        xi[t] = (
            alpha[t, :, None] * transmat * next_factor[None, :]
        ) / scales[t + 1]
        xi[t] /= xi[t].sum()

    log_likelihood = np.log(scales).sum()
    return log_likelihood, gamma, xi
~~~

`alpha` và `beta` trong đoạn mã là các giá trị đã scaling. Vì thế log-likelihood được tính bằng tổng log của các hệ số scaling; không lấy tổng trực tiếp của `alpha[-1]` như trong công thức chưa scaling.

### 9.3. Chạy ví dụ hai trạng thái

~~~python
startprob = np.array([0.6, 0.4])

transmat = np.array([
    [0.7, 0.3],
    [0.4, 0.6],
])

# Row 0: state R; row 1: state S.
# Column 0: observation 0; column 1: observation 1.
emissionprob = np.array([
    [0.8, 0.2],
    [0.3, 0.7],
])

observations = np.array([0, 1])

log_likelihood, gamma, xi = forward_backward(
    startprob,
    transmat,
    emissionprob,
    observations,
)

print("Log-likelihood:", log_likelihood)
print("Likelihood:", np.exp(log_likelihood))
print("State posterior by time:")
print(gamma)
print("Transition posterior:")
print(xi)
~~~

Kết quả xấp xỉ:

~~~text
Likelihood: 0.228
State posterior by time:
[[0.7368 0.2632]
 [0.3368 0.6632]]
Transition posterior:
[[[0.2947 0.4421]
  [0.0421 0.2211]]]
~~~

Thứ tự cột trong `gamma` và hai trục cuối của `xi` theo thứ tự trạng thái `[R, S]`. Sai khác nhỏ ở chữ số cuối có thể xuất hiện do làm tròn dấu phẩy động.

### 9.4. Kiểm tra bất biến

Khi triển khai thuật toán, không chỉ nhìn vài giá trị đầu ra. Hãy kiểm tra các tổng xác suất:

~~~python
assert np.allclose(gamma.sum(axis=1), 1.0)
assert np.allclose(xi.sum(axis=(1, 2)), 1.0)
assert np.allclose(xi.sum(axis=2), gamma[:-1])
assert np.allclose(xi.sum(axis=1), gamma[1:])
assert np.isfinite(log_likelihood)
~~~

Với chuỗi chỉ có một quan sát, `xi` có hình dạng `(0, K, K)` vì không có cặp thời điểm liên tiếp. `gamma` vẫn có một hàng và tổng xác suất bằng 1.

### 9.5. Liên hệ với bước M của Baum-Welch

Sau khi có `gamma` và `xi`, ta có thể tính các số đếm mềm cho một chuỗi:

~~~python
# Expected initial-state counts.
initial_counts = gamma[0]

# Expected transition counts from state i to state j.
transition_counts = xi.sum(axis=0)

# Expected number of departures from each state.
departure_counts = gamma[:-1].sum(axis=0)

# Expected emission counts for each state and discrete symbol.
n_states = gamma.shape[1]
n_symbols = emissionprob.shape[1]
emission_counts = np.zeros((n_states, n_symbols))
for symbol in range(n_symbols):
    emission_counts[:, symbol] = gamma[observations == symbol].sum(axis=0)

print("Initial counts:", initial_counts)
print("Transition counts:\n", transition_counts)
print("Departure counts:", departure_counts)
print("Emission counts:\n", emission_counts)
~~~

Các số đếm này là đầu vào cho M-step. Để cập nhật xác suất chuyển, chia từng hàng `transition_counts` cho `departure_counts` tương ứng. Để cập nhật phát xạ rời rạc, chia từng hàng `emission_counts` cho tổng số lần kỳ vọng ở trạng thái đó. Trong dữ liệu thực, cần xử lý hàng có tổng bằng 0 theo prior hoặc chính sách tham số đã chọn.

## 10. Độ phức tạp và giới hạn

Với \(T\) thời điểm và \(K\) trạng thái, nếu ma trận chuyển trạng thái đầy đủ:

- Mỗi bước forward cần xét các cặp trạng thái trước-sau, chi phí \(O(K^2)\).
- Mỗi bước backward cũng có chi phí \(O(K^2)\).
- Tổng thời gian là \(O(TK^2)\).
- Lưu toàn bộ forward để chạy backward và tính posterior cần \(O(TK)\) bộ nhớ; lưu cả \(\xi\) tường minh cần thêm \(O(TK^2)\).

Nếu ma trận chuyển thưa, chỉ duyệt các cạnh có xác suất chuyển khác 0 có thể giảm chi phí. Nếu chỉ cần likelihood, có thể tính forward mà không lưu toàn bộ bảng. Nếu cần posterior cho mọi thời điểm, backward cần thông tin forward tương ứng hoặc phải tính lại theo một chiến lược bộ nhớ phù hợp.

Forward-backward không loại bỏ các giới hạn mô hình HMM. Nếu dữ liệu có phụ thuộc dài hạn, thời lượng trạng thái không theo phân phối hình học, hoặc quan sát phụ thuộc mạnh vào lịch sử ngoài trạng thái hiện tại, HMM cơ bản có thể không đủ. Khi đó có thể cân nhắc hidden semi-Markov model, mô hình bậc cao hoặc các mô hình chuỗi khác.

## 11. Lỗi thường gặp và cách kiểm tra

| Lỗi | Hệ quả | Cách kiểm tra hoặc khắc phục |
| --- | --- | --- |
| Định nghĩa \(\beta_t\) bao gồm cả \(o_t\), nhưng truy hồi lại dùng \(o_{t+1}\) | Bị đếm lặp hoặc lệch một thời điểm. | Dùng nhất quán định nghĩa \(\beta_t=P(o_{t+1:T}\mid z_t)\). |
| Khởi tạo \(\beta_T(i)=b_i(o_T)\) | Quan sát cuối bị tính hai lần khi kết hợp với forward. | Theo định nghĩa trên, đặt \(\beta_T(i)=1\). |
| Quên nhân emission ở truy hồi forward | Mô hình bỏ qua bằng chứng quan sát tại thời điểm mới. | Kiểm tra thừa số \(b_j(o_t)\). |
| Nhầm likelihood với posterior | Giá trị không có tổng bằng 1 theo trạng thái. | Likelihood là \(\sum_i\alpha_T(i)\); posterior trạng thái là \(\gamma_t(i)\). |
| Cộng trực tiếp xác suất rất nhỏ trên chuỗi dài | Underflow làm likelihood hoặc posterior thành 0. | Dùng scaling nhất quán hoặc log-sum-exp. |
| Chỉ dùng \(\alpha_t\) nhưng gọi là smoothing | Bỏ qua quan sát tương lai. | \(\alpha_t\) cho filtering; \(\alpha_t\beta_t\) cho smoothing. |
| Chọn trạng thái argmax từng thời điểm rồi gọi là Viterbi | Đường đi có thể không phải chuỗi xác suất cao nhất hoặc chứa chuyển tiếp bị cấm. | Dùng thuật toán Viterbi để tìm đường đi tối ưu toàn cục. |
| Nối nhiều chuỗi độc lập thành một chuỗi dài | Tạo chuyển tiếp giả giữa cuối chuỗi này và đầu chuỗi khác. | Chạy forward-backward riêng từng chuỗi; cộng số đếm ở M-step. |
| Chia cho số đếm kỳ vọng bằng 0 trong M-step | Tạo NaN hoặc hàng xác suất không hợp lệ. | Dùng prior/pseudocount hoặc chính sách giữ tham số cũ được nêu rõ. |
| Dùng trạng thái ẩn như nhãn có ý nghĩa cố định | Diễn giải sai thứ tự hoặc tên trạng thái giữa các lần fit. | Kiểm tra phát xạ và hành vi của từng trạng thái; nhãn trạng thái có thể hoán đổi. |

## 12. Bài tập tự luyện

### Đề bài

**Bài 1 — Ký hiệu HMM.** Nêu ý nghĩa của \(\pi_i\), \(a_{ij}\) và \(b_j(o)\). Viết hai giả định độc lập có điều kiện cơ bản của HMM.

**Bài 2 — Forward.** Cho \(\pi=(0.6,0.4)\), xác suất phát xạ quan sát đầu tiên là \(b_R(0)=0.8\), \(b_S(0)=0.3\). Tính \(\alpha_1(R)\) và \(\alpha_1(S)\).

**Bài 3 — Likelihood.** Nếu \(\alpha_T=(0.0768,0.1512)\), tính likelihood của chuỗi.

**Bài 4 — Backward.** Với \(A=\begin{bmatrix}0.7&0.3\\0.4&0.6\end{bmatrix}\) và xác suất phát ra quan sát kế tiếp là \(b_R(1)=0.2\), \(b_S(1)=0.7\), tính \(\beta_1(R)\) và \(\beta_1(S)\) khi \(\beta_2=(1,1)\).

**Bài 5 — State posterior.** Dùng \(\alpha_1=(0.48,0.12)\), \(\beta_1=(0.35,0.50)\), \(P(O)=0.228\). Tính \(\gamma_1(R)\) và \(\gamma_1(S)\).

**Bài 6 — Transition posterior.** Giải thích vì sao tổng tất cả phần tử của \(\xi_t\) phải bằng 1 và tổng theo hàng phải bằng \(\gamma_t\).

**Bài 7 — Filtering và smoothing.** Hệ thống cần ước lượng trạng thái ngay khi nhận từng quan sát. Nên dùng filtering hay smoothing? Khi đã có toàn bộ chuỗi và muốn phân tích hồi cứu thì chọn cách nào?

**Bài 8 — Baum-Welch.** Trong M-step, vì sao mẫu số cập nhật \(a_{ij}\) là tổng \(\gamma_t(i)\) trên các thời điểm có chuyển tiếp, thay vì tổng trên cả \(T\) thời điểm?

**Bài 9 — Numerical stability.** Chuỗi dài làm tất cả giá trị forward trở thành 0. Nêu hai cách xử lý và giải thích vai trò của hệ số scaling.

**Bài 10 — Viterbi.** Vì sao chuỗi trạng thái tạo bằng cách chọn \(\arg\max_i\gamma_t(i)\) ở từng thời điểm có thể khác đường đi Viterbi?

### Gợi ý đối chiếu

1. \(\pi_i\) là xác suất trạng thái đầu; \(a_{ij}\) là xác suất chuyển từ \(i\) sang \(j\); \(b_j(o)\) là xác suất/mật độ phát xạ. Trạng thái tuân theo Markov bậc một; quan sát độc lập có điều kiện theo trạng thái tương ứng.
2. \(\alpha_1(R)=0.6\times0.8=0.48\); \(\alpha_1(S)=0.4\times0.3=0.12\).
3. \(P(O)=0.0768+0.1512=0.228\).
4. \(\beta_1(R)=0.7\times0.2+0.3\times0.7=0.35\); \(\beta_1(S)=0.4\times0.2+0.6\times0.7=0.50\).
5. \(\gamma_1(R)=0.168/0.228\approx0.7368\); \(\gamma_1(S)=0.06/0.228\approx0.2632\).
6. \(\xi_t\) phân phối xác suất trên mọi cặp trạng thái liên tiếp; cộng mọi cặp phải bằng 1. Cộng theo hàng cố định trạng thái trước nên thu lại posterior của trạng thái trước, tức \(\gamma_t\).
7. Dùng filtering cho quyết định trực tuyến vì chỉ cần quan sát đã nhận; dùng smoothing khi đã có toàn chuỗi và muốn tận dụng quan sát tương lai để suy luận trạng thái quá khứ.
8. Chỉ có \(T-1\) cơ hội chuyển tiếp trong chuỗi độ dài \(T\). Tổng \(\gamma_t(i)\) từ \(t=1\) đến \(T-1\) là số lần kỳ vọng rời trạng thái \(i\), phù hợp với số lần kỳ vọng chuyển đi từ trạng thái đó.
9. Dùng scaling chuẩn hóa forward ở từng thời điểm và cộng log hệ số scaling để lấy log-likelihood; hoặc dùng log-domain với log-sum-exp. Scaling giữ vector ở miền số có thể biểu diễn và phải được đưa nhất quán vào backward.
10. Argmax từng thời điểm tối ưu posterior biên riêng lẻ; Viterbi tối ưu xác suất của toàn bộ chuỗi trạng thái có xét các chuyển tiếp. Hai mục tiêu khác nhau nên kết quả không nhất thiết trùng nhau.

## Ghi nhớ

- HMM mô tả chuỗi trạng thái ẩn bằng phân phối ban đầu, ma trận chuyển trạng thái và mô hình phát xạ.
- Forward tính xác suất quan sát phần đầu chuỗi và kết thúc ở từng trạng thái; tổng forward cuối chuỗi là likelihood.
- Backward tính xác suất phần quan sát tương lai với điều kiện trạng thái hiện tại.
- \(\gamma_t(i)\) là posterior của trạng thái; \(\xi_t(i,j)\) là posterior của chuyển tiếp giữa hai thời điểm.
- Forward-backward cung cấp số đếm mềm cho bước E của Baum-Welch; M-step dùng chúng để cập nhật tham số HMM.
- Filtering dùng quan sát đến hiện tại; smoothing dùng toàn bộ chuỗi; Viterbi tìm đường đi có xác suất đồng thời lớn nhất.
- Với chuỗi dài, dùng scaling hoặc log-sum-exp để tránh underflow và kiểm tra các tổng posterior bằng 1.

## 6. Dùng forward-backward để ước lượng tham số: Baum-Welch

### 6.1. Vì sao cần ước lượng?

Trong nhiều bài toán, ta biết chuỗi quan sát nhưng không biết trạng thái ẩn thực tế. Do đó không thể đếm trực tiếp số lần trạng thái \(i\) chuyển sang \(j\). Baum-Welch giải quyết việc này bằng **Expectation-Maximization (EM)**: dùng phân phối hậu nghiệm để tính số lần kỳ vọng, sau đó cập nhật tham số sao cho likelihood dữ liệu tăng hoặc giữ nguyên.

Forward-backward là bước E vì nó tính \(\gamma\) và \(\xi\) dưới bộ tham số hiện tại. Bước M dùng các đại lượng đó để cập nhật \(\pi,A,B\).

### 6.2. Bước E: tính kỳ vọng dưới tham số hiện tại

Với mỗi chuỗi quan sát, chạy forward-backward để lấy:

- \(\gamma_t(i)\): xác suất hậu nghiệm của trạng thái \(i\) tại thời điểm \(t\).
- \(\xi_t(i,j)\): xác suất hậu nghiệm của chuyển tiếp \(i\rightarrow j\) giữa \(t\) và \(t+1\).

Các giá trị này là **số đếm mềm**. Chẳng hạn, nếu \(\gamma_t(i)=0.8\), ta đóng góp 0.8 vào số lần kỳ vọng ở trạng thái \(i\), thay vì gán cứng thời điểm đó vào một trạng thái duy nhất.

### 6.3. Bước M: cập nhật tham số

Với một chuỗi có độ dài \(T\), cập nhật xác suất ban đầu:

\[
\boxed{\pi_i^{\text{new}}=\gamma_1(i).}
\]

Với nhiều chuỗi độc lập, lấy trung bình posterior tại thời điểm đầu:

\[
\pi_i^{\text{new}}
=\frac{1}{N}\sum_{n=1}^{N}\gamma_1^{(n)}(i).
\]

Ma trận chuyển trạng thái được cập nhật bằng số lần kỳ vọng chuyển từ \(i\) sang \(j\), chia cho số lần kỳ vọng rời trạng thái \(i\):

\[
\boxed{
a_{ij}^{\text{new}}
=
\frac{\sum_{t=1}^{T-1}\xi_t(i,j)}
{\sum_{t=1}^{T-1}\gamma_t(i)}.
}
\]

Với nhiều chuỗi, cộng tử số và mẫu số qua tất cả chuỗi trước khi chia. Không tính chuyển tiếp từ cuối một chuỗi sang đầu chuỗi kế tiếp nếu chúng là các chuỗi độc lập.

Với phát xạ rời rạc, xác suất phát ra ký hiệu \(v\) từ trạng thái \(j\):

\[
\boxed{
b_j^{\text{new}}(v)
=
\frac{\sum_{t=1}^{T}\gamma_t(j)\mathbf 1[o_t=v]}
{\sum_{t=1}^{T}\gamma_t(j)}.
}
\]

\(\mathbf 1[o_t=v]\) bằng 1 nếu quan sát tại \(t\) là \(v\), bằng 0 trong trường hợp còn lại. Với nhiều chuỗi, tiếp tục cộng các số đếm mềm qua từng chuỗi.

Với phát xạ Gaussian, cập nhật trung bình và hiệp phương sai theo trung bình có trọng số \(\gamma_t(j)\). Cụ thể:

\[
\mu_j^{\text{new}}
=\frac{\sum_t\gamma_t(j)o_t}{\sum_t\gamma_t(j)},
\]

\[
\Sigma_j^{\text{new}}
=\frac{\sum_t\gamma_t(j)
(o_t-\mu_j^{\text{new}})(o_t-\mu_j^{\text{new}})^\top}
{\sum_t\gamma_t(j)}.
\]

### 6.4. Lặp EM và điều kiện dừng

Quy trình Baum-Welch:

1. Khởi tạo \(\pi,A,B\) hợp lệ.
2. Chạy forward-backward trên mỗi chuỗi để tính likelihood, \(\gamma\) và \(\xi\).
3. Dùng các số đếm mềm để cập nhật \(\pi,A,B\).
4. Tính lại log-likelihood với tham số mới.
5. Lặp đến khi mức tăng log-likelihood nhỏ hơn ngưỡng, đạt số vòng tối đa hoặc thỏa tiêu chí dừng đã đặt.

Với mô hình và giả định chuẩn, mỗi vòng EM không làm likelihood dữ liệu huấn luyện giảm, nhưng **không bảo đảm tìm được cực đại toàn cục**. Kết quả có thể phụ thuộc khởi tạo; nên thử nhiều lần khởi tạo và so sánh likelihood trên validation.

Nếu một trạng thái không có số đếm kỳ vọng hoặc một hàng chuyển tiếp có mẫu số bằng 0, công thức M-step không xác định. Có thể dùng prior/pseudocount, ràng buộc tham số hoặc giữ hàng tham số trước đó theo chính sách được xác định rõ. Không tự chia cho 0 hoặc âm thầm thay bằng một phân phối tùy ý.

## 7. Ổn định số học: scaling và log-domain

### 7.1. Vấn đề underflow

Forward nhân nhiều xác suất nhỏ. Khi \(T\) dài, \(\alpha_t(i)\) có thể nhỏ hơn khả năng biểu diễn của số thực dấu phẩy động và bị làm tròn thành 0. Đây là **underflow**. Khi đó likelihood và posterior tính trực tiếp có thể sai hoặc không còn tính được.

Không nên khắc phục bằng cách cộng một hằng số tùy tiện vào mọi xác suất ở từng bước, vì cách đó thay đổi mô hình xác suất.

### 7.2. Scaling theo từng thời điểm

Một cách phổ biến là chuẩn hóa vector forward sau mỗi thời điểm. Đặt:

\[
\tilde\alpha_1(i)=\pi_i b_i(o_1),\qquad
c_1=\sum_i\tilde\alpha_1(i),
\]

\[
\alpha_1(i)=\frac{\tilde\alpha_1(i)}{c_1}.
\]

Với \(t\ge2\):

\[
\tilde\alpha_t(j)
=b_j(o_t)\sum_i\alpha_{t-1}(i)a_{ij},
\]

\[
c_t=\sum_j\tilde\alpha_t(j),
\qquad
\alpha_t(j)=\frac{\tilde\alpha_t(j)}{c_t}.
\]

Với quy ước scaling này:

\[
\boxed{
\log P(O\mid\lambda)=\sum_{t=1}^{T}\log c_t.
}
\]

Backward cần dùng cùng hệ số scaling:

\[
\beta_T(i)=1,
\]

\[
\boxed{
\beta_t(i)=
\frac{\sum_j a_{ij}b_j(o_{t+1})\beta_{t+1}(j)}
c_{t+1}.
}
\]

Khi dùng cùng quy ước, posterior có thể tính bằng:

\[
\gamma_t(i)\propto\alpha_t(i)\beta_t(i),
\]

sau đó chuẩn hóa tổng theo trạng thái bằng 1 để chống sai số làm tròn. Tương tự, \(\xi_t(i,j)\) được tính từ tích forward, transition, emission và backward rồi chuẩn hóa.

### 7.3. Tính trong miền log

Một lựa chọn khác là lưu log-probability:

\[
\ell_t(i)=\log\alpha_t(i).
\]

Phép cộng các khả năng trong miền xác suất trở thành phép `logsumexp`:

\[
\log\sum_i e^{u_i}
=m+\log\sum_i e^{u_i-m},
\qquad m=\max_i u_i.
\]

Trừ đi \(m\) trước khi lấy hàm mũ giúp tránh underflow/overflow. Log-domain đặc biệt hữu ích khi xác suất rất nhỏ hoặc mô hình có nhiều trạng thái. Scaling thường dễ cài đặt và nhanh cho HMM rời rạc; cả hai cách đều cần được áp dụng nhất quán ở forward và backward.

## 4. Kết hợp forward và backward để suy ra trạng thái

### 4.1. Xác suất hậu nghiệm của một trạng thái

Muốn biết trạng thái ở thời điểm \(t\) là \(i\) sau khi đã quan sát **toàn bộ** chuỗi, ta kết hợp:

- \(\alpha_t(i)\): bằng chứng từ đầu chuỗi đến \(t\), đồng thời trạng thái \(t\) là \(i\).
- \(\beta_t(i)\): bằng chứng từ sau \(t\) đến cuối chuỗi, với điều kiện trạng thái \(t\) là \(i\).

Do đó:

\[
P(z_t=i,O\mid\lambda)=\alpha_t(i)\beta_t(i).
\]

Chuẩn hóa theo likelihood toàn chuỗi:

\[
\boxed{
\gamma_t(i)
=P(z_t=i\mid O,\lambda)
=\frac{\alpha_t(i)\beta_t(i)}
{P(O\mid\lambda)}.
}
\]

\(\gamma_t(i)\) thường được gọi là *state posterior* hoặc xác suất trạng thái hậu nghiệm. Với mỗi thời điểm:

\[
\sum_{i=1}^{K}\gamma_t(i)=1.
\]

Nếu cần một dự đoán trạng thái riêng tại thời điểm \(t\), có thể chọn:

\[
\hat z_t=\arg\max_i\gamma_t(i).
\]

Đây là lựa chọn tốt nhất theo từng thời điểm và mất mát 0-1 riêng lẻ, không nhất thiết là đường đi hợp lệ có xác suất đồng thời lớn nhất.

### 4.2. Xác suất hậu nghiệm của một chuyển trạng thái

Trong huấn luyện, ta còn cần biết xác suất mô hình đã chuyển từ \(i\) ở thời điểm \(t\) sang \(j\) ở thời điểm \(t+1\), sau khi đã xét toàn bộ quan sát:

\[
\boxed{
\xi_t(i,j)
=P(z_t=i,z_{t+1}=j\mid O,\lambda)
=\frac{
\alpha_t(i)a_{ij}b_j(o_{t+1})\beta_{t+1}(j)
}{
P(O\mid\lambda)
}.
}
\]

Với mỗi cặp thời điểm liên tiếp:

\[
\sum_i\sum_j\xi_t(i,j)=1.
\]

Hai phép cộng biên phải nhất quán:

\[
\sum_j\xi_t(i,j)=\gamma_t(i),
\qquad
\sum_i\xi_t(i,j)=\gamma_{t+1}(j).
\]

Ý nghĩa thực tế: \(\gamma_t(i)\) là mức tin cậy rằng mô hình ở trạng thái \(i\) tại một thời điểm; \(\xi_t(i,j)\) là mức tin cậy rằng một chuyển tiếp cụ thể \(i\rightarrow j\) đã xảy ra giữa hai thời điểm.

### 4.3. Ví dụ về filtering và smoothing

Nếu chỉ dùng quan sát đến thời điểm \(t\), phân phối trạng thái là:

\[
P(z_t=i\mid o_1,\ldots,o_t,\lambda)
=\frac{\alpha_t(i)}{\sum_j\alpha_t(j)}.
\]

Đây là **filtering**: suy luận trực tuyến, chỉ dùng dữ liệu đã có.

Nếu dùng cả quan sát trước và sau thời điểm \(t\), ta có \(\gamma_t(i)\). Đây là **smoothing**: suy luận hồi cứu, có thể dùng thông tin tương lai để điều chỉnh đánh giá về trạng thái quá khứ.

Trong hệ thống giám sát trực tuyến, filtering thường phù hợp để ra quyết định ngay. Khi phân tích lại một chuỗi đã hoàn tất, smoothing thường cho ước lượng trạng thái tốt hơn vì tận dụng toàn bộ quan sát.

## 5. Ví dụ tính tay với HMM hai trạng thái

### 5.1. Thiết lập

Giả sử một cảm biến có hai trạng thái ẩn:

- \(R\): chế độ R.
- \(S\): chế độ S.

Mỗi thời điểm cảm biến phát ra một trong hai ký hiệu quan sát \(0\) hoặc \(1\). Tham số giả lập:

\[
\pi=
\begin{bmatrix}
0.6 & 0.4
\end{bmatrix},
\qquad
A=
\begin{bmatrix}
0.7 & 0.3\\
0.4 & 0.6
\end{bmatrix}.
\]

Ma trận phát xạ, với cột đầu là ký hiệu 0 và cột sau là ký hiệu 1:

\[
B=
\begin{bmatrix}
0.8 & 0.2\\
0.3 & 0.7
\end{bmatrix}.
\]

Chuỗi quan sát là:

\[
O=(0,1).
\]

### 5.2. Tính forward

Tại thời điểm 1, quan sát là 0:

\[
\alpha_1(R)=0.6\times0.8=0.48,
\]
\[
\alpha_1(S)=0.4\times0.3=0.12.
\]

Tại thời điểm 2, quan sát là 1:

\[
\begin{aligned}
\alpha_2(R)
&=0.2(0.48\times0.7+0.12\times0.4)\\
&=0.0768,
\end{aligned}
\]

\[
\begin{aligned}
\alpha_2(S)
&=0.7(0.48\times0.3+0.12\times0.6)\\
&=0.1512.
\end{aligned}
\]

Likelihood của chuỗi:

\[
P(O\mid\lambda)=0.0768+0.1512=\boxed{0.228}.
\]

### 5.3. Tính backward

Ở thời điểm cuối:

\[
\beta_2(R)=\beta_2(S)=1.
\]

Lùi về thời điểm 1, dùng xác suất phát ra ký hiệu 1:

\[
\beta_1(R)=0.7\times0.2+0.3\times0.7=0.35,
\]
\[
\beta_1(S)=0.4\times0.2+0.6\times0.7=0.50.
\]

### 5.4. Tính phân phối trạng thái hậu nghiệm

Tại thời điểm 1:

\[
\gamma_1(R)=\frac{0.48\times0.35}{0.228}
\approx0.7368,
\]
\[
\gamma_1(S)=\frac{0.12\times0.50}{0.228}
\approx0.2632.
\]

Tại thời điểm 2:

\[
\gamma_2(R)=\frac{0.0768}{0.228}
\approx0.3368,
\]
\[
\gamma_2(S)=\frac{0.1512}{0.228}
\approx0.6632.
\]

| Thời điểm | \(P(R\mid O,\lambda)\) | \(P(S\mid O,\lambda)\) |
| ---: | ---: | ---: |
| 1 | 0.7368 | 0.2632 |
| 2 | 0.3368 | 0.6632 |

Ở thời điểm 1, trạng thái R có xác suất hậu nghiệm cao hơn. Ở thời điểm 2, trạng thái S có xác suất hậu nghiệm cao hơn. Đây là hai quyết định theo từng thời điểm dựa trên toàn bộ chuỗi quan sát.

### 5.5. Tính phân phối chuyển trạng thái hậu nghiệm

Với hai thời điểm, \(\beta_2(j)=1\), nên:

\[
\xi_1(i,j)
=\frac{\alpha_1(i)a_{ij}b_j(o_2)}{0.228}.
\]

Tính từng trường hợp:

| Chuyển trạng thái | Tử số | \(\xi_1(i,j)\) |
| --- | ---: | ---: |
| \(R\rightarrow R\) | \(0.48\times0.7\times0.2=0.0672\) | 0.2947 |
| \(R\rightarrow S\) | \(0.48\times0.3\times0.7=0.1008\) | 0.4421 |
| \(S\rightarrow R\) | \(0.12\times0.4\times0.2=0.0096\) | 0.0421 |
| \(S\rightarrow S\) | \(0.12\times0.6\times0.7=0.0504\) | 0.2211 |

Tổng bốn xác suất xấp xỉ 1. Tổng theo hàng lần lượt bằng \(\gamma_1(R)\) và \(\gamma_1(S)\); tổng theo cột lần lượt bằng \(\gamma_2(R)\) và \(\gamma_2(S)\). Đây là cách kiểm tra nhanh phép tính.

## 6. Dùng forward-backward để ước lượng tham số: Baum-Welch

### 6.1. Vì sao cần ước lượng?

Trong nhiều bài toán, ta biết chuỗi quan sát nhưng không biết trạng thái ẩn thực tế. Do đó không thể đếm trực tiếp số lần trạng thái \(i\) chuyển sang \(j\). Baum-Welch giải quyết việc này bằng **Expectation-Maximization (EM)**: dùng phân phối hậu nghiệm để tính số lần kỳ vọng, sau đó cập nhật tham số sao cho likelihood dữ liệu tăng hoặc giữ nguyên.

Forward-backward là bước E vì nó tính \(\gamma\) và \(\xi\) dưới bộ tham số hiện tại. Bước M dùng các đại lượng đó để cập nhật \(\pi,A,B\).

### 6.2. Bước E: tính kỳ vọng dưới tham số hiện tại

Với mỗi chuỗi quan sát, chạy forward-backward để lấy:

- \(\gamma_t(i)\): xác suất hậu nghiệm của trạng thái \(i\) tại thời điểm \(t\).
- \(\xi_t(i,j)\): xác suất hậu nghiệm của chuyển tiếp \(i\rightarrow j\) giữa \(t\) và \(t+1\).

Các giá trị này là **số đếm mềm**. Chẳng hạn, nếu \(\gamma_t(i)=0.8\), ta đóng góp 0.8 vào số lần kỳ vọng ở trạng thái \(i\), thay vì gán cứng thời điểm đó vào một trạng thái duy nhất.

### 6.3. Bước M: cập nhật tham số

Với một chuỗi có độ dài \(T\), cập nhật xác suất ban đầu:

\[
\boxed{\pi_i^{\text{new}}=\gamma_1(i).}
\]

Với nhiều chuỗi độc lập, lấy trung bình posterior tại thời điểm đầu:

\[
\pi_i^{\text{new}}
=\frac{1}{N}\sum_{n=1}^{N}\gamma_1^{(n)}(i).
\]

Ma trận chuyển trạng thái được cập nhật bằng số lần kỳ vọng chuyển từ \(i\) sang \(j\), chia cho số lần kỳ vọng rời trạng thái \(i\):

\[
\boxed{
a_{ij}^{\text{new}}
=
\frac{\sum_{t=1}^{T-1}\xi_t(i,j)}
{\sum_{t=1}^{T-1}\gamma_t(i)}.
}
\]

Với nhiều chuỗi, cộng tử số và mẫu số qua tất cả chuỗi trước khi chia. Không tính chuyển tiếp từ cuối một chuỗi sang đầu chuỗi kế tiếp nếu chúng là các chuỗi độc lập.

Với phát xạ rời rạc, xác suất phát ra ký hiệu \(v\) từ trạng thái \(j\):

\[
\boxed{
b_j^{\text{new}}(v)
=
\frac{\sum_{t=1}^{T}\gamma_t(j)\mathbf 1[o_t=v]}
{\sum_{t=1}^{T}\gamma_t(j)}.
}
\]

\(\mathbf 1[o_t=v]\) bằng 1 nếu quan sát tại \(t\) là \(v\), bằng 0 trong trường hợp còn lại. Với nhiều chuỗi, tiếp tục cộng các số đếm mềm qua từng chuỗi.

Với phát xạ Gaussian, cập nhật trung bình và hiệp phương sai theo trung bình có trọng số \(\gamma_t(j)\). Cụ thể:

\[
\mu_j^{\text{new}}
=\frac{\sum_t\gamma_t(j)o_t}{\sum_t\gamma_t(j)},
\]

\[
\Sigma_j^{\text{new}}
=\frac{\sum_t\gamma_t(j)
(o_t-\mu_j^{\text{new}})(o_t-\mu_j^{\text{new}})^\top}
{\sum_t\gamma_t(j)}.
\]

### 6.4. Lặp EM và điều kiện dừng

Quy trình Baum-Welch:

1. Khởi tạo \(\pi,A,B\) hợp lệ.
2. Chạy forward-backward trên mỗi chuỗi để tính likelihood, \(\gamma\) và \(\xi\).
3. Dùng các số đếm mềm để cập nhật \(\pi,A,B\).
4. Tính lại log-likelihood với tham số mới.
5. Lặp đến khi mức tăng log-likelihood nhỏ hơn ngưỡng, đạt số vòng tối đa hoặc thỏa tiêu chí dừng đã đặt.

Với mô hình và giả định chuẩn, mỗi vòng EM không làm likelihood dữ liệu huấn luyện giảm, nhưng **không bảo đảm tìm được cực đại toàn cục**. Kết quả có thể phụ thuộc khởi tạo; nên thử nhiều lần khởi tạo và so sánh likelihood trên validation.

Nếu một trạng thái không có số đếm kỳ vọng hoặc một hàng chuyển tiếp có mẫu số bằng 0, công thức M-step không xác định. Có thể dùng prior/pseudocount, ràng buộc tham số hoặc giữ hàng tham số trước đó theo chính sách được xác định rõ. Không tự chia cho 0 hoặc âm thầm thay bằng một phân phối tùy ý.

## 7. Ổn định số học: scaling và log-domain

### 7.1. Vấn đề underflow

Forward nhân nhiều xác suất nhỏ. Khi \(T\) dài, \(\alpha_t(i)\) có thể nhỏ hơn khả năng biểu diễn của số thực dấu phẩy động và bị làm tròn thành 0. Đây là **underflow**. Khi đó likelihood và posterior tính trực tiếp có thể sai hoặc không còn tính được.

Không nên khắc phục bằng cách cộng một hằng số tùy tiện vào mọi xác suất ở từng bước, vì cách đó thay đổi mô hình xác suất.

### 7.2. Scaling theo từng thời điểm

Một cách phổ biến là chuẩn hóa vector forward sau mỗi thời điểm. Đặt:

\[
\tilde\alpha_1(i)=\pi_i b_i(o_1),\qquad
c_1=\sum_i\tilde\alpha_1(i),
\]

\[
\alpha_1(i)=\frac{\tilde\alpha_1(i)}{c_1}.
\]

Với \(t\ge2\):

\[
\tilde\alpha_t(j)
=b_j(o_t)\sum_i\alpha_{t-1}(i)a_{ij},
\]

\[
c_t=\sum_j\tilde\alpha_t(j),
\qquad
\alpha_t(j)=\frac{\tilde\alpha_t(j)}{c_t}.
\]

Với quy ước scaling này:

\[
\boxed{
\log P(O\mid\lambda)=\sum_{t=1}^{T}\log c_t.
}
\]

Backward cần dùng cùng hệ số scaling:

\[
\beta_T(i)=1,
\]

\[
\boxed{
\beta_t(i)=
\frac{\sum_j a_{ij}b_j(o_{t+1})\beta_{t+1}(j)}
c_{t+1}.
}
\]

Khi dùng cùng quy ước, posterior có thể tính bằng:

\[
\gamma_t(i)\propto\alpha_t(i)\beta_t(i),
\]

sau đó chuẩn hóa tổng theo trạng thái bằng 1 để chống sai số làm tròn. Tương tự, \(\xi_t(i,j)\) được tính từ tích forward, transition, emission và backward rồi chuẩn hóa.

### 7.3. Tính trong miền log

Một lựa chọn khác là lưu log-probability:

\[
\ell_t(i)=\log\alpha_t(i).
\]

Phép cộng các khả năng trong miền xác suất trở thành phép logsumexp:

\[
\log\sum_i e^{u_i}
=m+\log\sum_i e^{u_i-m},
\qquad m=\max_i u_i.
\]

Trừ đi \(m\) trước khi lấy hàm mũ giúp tránh underflow/overflow. Log-domain đặc biệt hữu ích khi xác suất rất nhỏ hoặc mô hình có nhiều trạng thái. Scaling thường dễ cài đặt và nhanh cho HMM rời rạc; cả hai cách đều cần được áp dụng nhất quán ở forward và backward.

## 8. Phân biệt forward-backward, Viterbi và các cách suy luận

| Phương pháp | Kết quả | Câu hỏi trả lời |
| --- | --- | --- |
| Forward | \(P(O\mid\lambda)\) và các giá trị tích lũy \(\alpha_t\) | Chuỗi quan sát có khả năng xảy ra đến mức nào? |
| Backward | Các giá trị \(\beta_t\) | Từ trạng thái hiện tại, phần quan sát tương lai có khả năng đến mức nào? |
| Forward-backward | \(\gamma_t(i)\), \(\xi_t(i,j)\) | Trạng thái/chuyển tiếp nào có xác suất hậu nghiệm bao nhiêu? |
| Viterbi | Một chuỗi trạng thái tối ưu \(Z^*\) | Đường đi trạng thái ẩn nào có xác suất đồng thời lớn nhất? |

Viterbi thay phép cộng trong truy hồi bằng phép lấy cực đại và lưu trạng thái tiền nhiệm. Nó tối ưu:

\[
Z^*=\arg\max_Z P(Z\mid O,\lambda).
\]

Ngược lại, forward-backward cộng xác suất trên tất cả đường đi phù hợp để lấy posterior biên tại từng thời điểm. Vì vậy, chuỗi gồm các trạng thái \(\arg\max_i\gamma_t(i)\) ở từng thời điểm có thể khác chuỗi Viterbi; thậm chí chuỗi chọn độc lập theo thời điểm có thể chứa một chuyển tiếp bị cấm trong ma trận \(A\).
