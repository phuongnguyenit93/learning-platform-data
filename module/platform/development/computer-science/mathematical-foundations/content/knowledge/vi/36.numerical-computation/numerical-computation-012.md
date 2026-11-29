# Monte Carlo và đánh giá độ bất định của ước lượng

Monte Carlo là nhóm phương pháp dùng lấy mẫu ngẫu nhiên để tính gần đúng một đại lượng toán học. Đại lượng đó có thể là xác suất lỗi, kỳ vọng chi phí, tích phân nhiều chiều hoặc đặc trưng của một mô hình mô phỏng.

Kết quả Monte Carlo không chỉ là một số. Một báo cáo có ý nghĩa cần cho biết số đó ước lượng đại lượng nào, được lấy từ bao nhiêu mẫu, có độ bất định ra sao và các giả thiết nào làm cho đánh giá độ bất định hợp lệ.

Trong chương **Tính toán số**, Monte Carlo minh họa sự kết hợp giữa xác suất, thuật toán và sai số tính toán. Chạy lâu hơn thường làm giảm dao động lấy mẫu, nhưng không tự sửa được mô hình sai, bộ sinh mẫu sai hoặc ước lượng bị thiên lệch.

## 1. Biến bài toán thành một kỳ vọng

Giả sử cần tính:

\[
\mu=E[Y],
\]

và có thể sinh các mẫu \(Y_1,\ldots,Y_N\) độc lập, cùng phân phối với `Y`. Ước lượng trung bình mẫu là:

\[
\boxed{\widehat\mu_N=\frac1N\sum_{i=1}^{N}Y_i}.
\]

Khi kỳ vọng tồn tại:

\[
E[\widehat\mu_N]=\mu.
\]

Do đó, trung bình mẫu là ước lượng không chệch của kỳ vọng trong mô hình này. Nếu phương sai \(\sigma^2=\operatorname{Var}(Y)\) hữu hạn, tính độc lập cho:

\[
\operatorname{Var}(\widehat\mu_N)=\frac{\sigma^2}{N}.
\]

Hai giả thiết cần phân biệt:

- **Cùng phân phối:** các mẫu đều được sinh theo phân phối mục tiêu.
- **Độc lập:** kết quả mẫu này không cung cấp thông tin làm đổi phân phối của mẫu khác theo mô hình.

Một chuỗi giá trị trông có vẻ ngẫu nhiên chưa đủ để xác nhận cả hai. Trong chương trình, số giả ngẫu nhiên được dùng để hiện thực hóa cơ chế lấy mẫu; tính đúng của cách ánh xạ từ số giả ngẫu nhiên đến biến cần mô phỏng vẫn phải được kiểm tra.

## 2. Hai ứng dụng cơ bản

### 2.1. Ước lượng xác suất bằng biến chỉ báo

Với biến cố `A`, đặt:

\[
Y=\mathbf1_A=
\begin{cases}
1,&A\text{ xảy ra},\\
0,&A\text{ không xảy ra}.
\end{cases}
\]

Khi đó \(E[Y]=P(A)=p\). Tần suất thực nghiệm:

\[
\widehat p=\frac{\text{số lần biến cố xảy ra}}{N}
\]

ước lượng xác suất `p`, với:

\[
\operatorname{Var}(\widehat p)=\frac{p(1-p)}{N}.
\]

Ví dụ, một lần thử có thể là sinh một lô mã định danh rồi kiểm tra có va chạm không. Cần xác định rõ “một lần thử” là cả lô, thay vì coi từng cặp mã trong cùng lô là các phép thử độc lập.

### 2.2. Ước lượng tích phân

Nếu \(X\sim\operatorname{Uniform}(a,b)\), thì:

\[
I=\int_a^b g(x)\,dx=(b-a)E[g(X)].
\]

Lấy mẫu \(X_i\) đều và độc lập trên `[a, b]`, ta có:

\[
\widehat I_N=(b-a)\frac1N\sum_{i=1}^{N}g(X_i).
\]

Phương sai là:

\[
\operatorname{Var}(\widehat I_N)
=(b-a)^2\frac{\operatorname{Var}(g(X))}{N}.
\]

Với miền nhiều chiều có thể tích `V` và có thể lấy mẫu đều trên miền đó:

\[
\int_D g(x)\,dx=V E[g(X)].
\]

Khó khăn có thể nằm ở việc lấy mẫu đều từ miền `D`, không chỉ ở phép cộng các giá trị hàm. Nếu mẫu không thực sự đều, công thức trung bình đơn giản cần được thay bằng một công thức phù hợp với phân phối lấy mẫu.

## 3. Ví dụ tham chiếu có thể tính chính xác

Xét:

\[
I=\int_0^1x^2\,dx=\frac13.
\]

Với \(X\sim\operatorname{Uniform}(0,1)\), đặt \(Y=X^2\). Ta biết:

\[
E[Y]=\frac13,
\qquad E[Y^2]=E[X^4]=\frac15,
\]

nên:

\[
\sigma^2=\frac15-\frac19=\frac4{45}.
\]

Do đó, sai số chuẩn lý thuyết của trung bình mẫu là:

\[
\operatorname{SE}(\widehat I_N)
=\sqrt{\frac4{45N}}.
\]

Với `N = 10000`, sai số chuẩn khoảng `0.002981`. Một biên xấp xỉ 95% theo phân phối chuẩn là:

\[
1.96\times0.002981\approx0.005844.
\]

Đây là bài toán nhỏ dùng để học và kiểm tra chương trình, vì đã có giá trị tham chiếu `1/3`. Không có lợi ích thực tế khi thay phép tính tích phân đơn giản này bằng hàng nghìn mẫu ngẫu nhiên. Monte Carlo có vai trò rõ hơn khi tích phân hoặc mô hình phức tạp khiến công thức chính xác khó sử dụng.

## 4. Sai số chuẩn đo độ dao động nào?

Sai số thực của một lần chạy là:

\[
e_N=\widehat\mu_N-\mu.
\]

Nói chung, không biết `μ` nên không tính trực tiếp được `eN`. Sai số chuẩn là độ lệch chuẩn của ước lượng **qua các lần lặp lại thí nghiệm**:

\[
\operatorname{SE}(\widehat\mu_N)=\frac{\sigma}{\sqrt N}.
\]

Nó khác với độ lệch chuẩn `σ` của từng mẫu. Các giá trị riêng lẻ có thể dao động mạnh, trong khi trung bình của nhiều giá trị ổn định hơn.

Nếu `σ` chưa biết, dùng phương sai mẫu với `N ≥ 2`:

\[
s^2=\frac1{N-1}\sum_{i=1}^{N}(Y_i-\widehat\mu_N)^2,
\]

và ước lượng sai số chuẩn:

\[
\widehat{\operatorname{SE}}=\frac{s}{\sqrt N}.
\]

Mẫu số `N - 1` làm `s²` trở thành ước lượng không chệch của phương sai khi các mẫu độc lập, cùng phân phối và có phương sai hữu hạn. Điều đó không có nghĩa mọi biểu thức tạo từ `s²`, như căn bậc hai của nó, cũng không chệch.

Nếu tất cả mẫu quan sát bằng nhau, `s = 0`. Kết quả này không tự chứng minh phân phối thật có phương sai bằng 0: có thể dữ liệu ít hoặc chưa gặp vùng hiếm nhưng quan trọng.

## 5. Hội tụ và khoảng tin cậy

### 5.1. Luật số lớn

Với các mẫu độc lập cùng phân phối và điều kiện khả tích thích hợp, chẳng hạn \(E[|Y|]<\infty\), trung bình mẫu hội tụ về kỳ vọng khi số mẫu tăng.

Luật số lớn cho cơ sở của phương pháp, nhưng không nói rằng sai số phải giảm đơn điệu sau từng mẫu. Một ước lượng sau 10001 mẫu có thể xa đáp án hơn ước lượng sau 10000 mẫu.

### 5.2. Định lý giới hạn trung tâm

Với các mẫu độc lập cùng phân phối, \(0<\sigma^2<\infty\):

\[
\frac{\sqrt N(\widehat\mu_N-\mu)}{\sigma}
\xrightarrow{d}\mathcal N(0,1).
\]

Khi xấp xỉ chuẩn phù hợp, khoảng tin cậy 95% thường dùng là:

\[
\boxed{
\widehat\mu_N\pm1.96\frac{s}{\sqrt N}
}.
\]

Với dữ liệu có phân phối chuẩn và phương sai chưa biết, có thể dùng phân phối Student với `N - 1` bậc tự do để có khoảng chính xác theo mô hình chuẩn. Với dữ liệu không chuẩn, việc thay `1.96` bằng một phân vị Student không tự tạo bảo đảm chính xác cho mọi cỡ mẫu.

### 5.3. Diễn giải đúng mức tin cậy

Nếu lặp lại toàn bộ thủ tục lấy mẫu và dựng khoảng nhiều lần, khoảng 95% các khoảng sẽ chứa tham số cố định `μ`, trong những điều kiện làm thủ tục có mức phủ tương ứng.

Không nên hiểu khoảng đó là nơi chứa 95% các giá trị mẫu. Đây là khoảng cho **kỳ vọng**, không phải khoảng dự đoán một quan sát mới.

Cũng không được gọi biên `1.96 s/√N` là cận chắc chắn cho sai số thực. Ngay cả khi mọi giả thiết đúng, một phần các khoảng vẫn có thể không chứa `μ`.

### Khi xấp xỉ chuẩn cần thận trọng

- Dữ liệu rất lệch hoặc có các giá trị cực lớn hiếm gặp.
- Phương sai vô hạn hoặc chưa có căn cứ cho tính hữu hạn.
- Cỡ mẫu quá nhỏ để phản ánh phần đuôi phân phối.
- Mẫu phụ thuộc mạnh.
- Ước lượng là hàm phi tuyến phức tạp của các trung bình, không phải trực tiếp một trung bình mẫu.

Cỡ mẫu “lớn” không có một ngưỡng cố định phù hợp cho mọi phân phối.

## 6. Số mẫu cần tăng nhanh đến mức nào?

Quan hệ:

\[
\operatorname{SE}\propto\frac1{\sqrt N}
\]

có hệ quả trực tiếp:

| Mục tiêu | Hệ số tăng số mẫu |
| --- | --- |
| Giảm sai số chuẩn còn một nửa | Khoảng 4 lần |
| Giảm còn một phần ba | Khoảng 9 lần |
| Giảm còn một phần mười | Khoảng 100 lần |

Nếu biết hoặc đã có ước lượng đáng tin về `σ`, một tính toán cỡ mẫu theo xấp xỉ chuẩn là:

\[
N\approx\frac{z_{1-\alpha/2}^2\sigma^2}{\varepsilon^2},
\]

trong đó `ε` là nửa độ rộng khoảng mong muốn và \(1-\alpha\) là mức tin cậy. Làm tròn `N` lên và kiểm tra lại các giả thiết trước khi dùng.

Với ước lượng xác suất Bernoulli, \(p(1-p)\le1/4\). Dùng cận này trong công thức chuẩn với mức 95% và `ε = 0.01` cho khoảng `9604` mẫu. Đây vẫn là thiết kế dựa vào xấp xỉ chuẩn, không phải bảo đảm hữu hạn mẫu cho mọi `p`.

Nếu `σ` chưa biết, có thể chạy một mẫu thăm dò để ước lượng độ biến thiên rồi thiết kế giai đoạn lấy mẫu chính. Cần ghi rõ cách sử dụng dữ liệu thăm dò và quy tắc dừng.

## 7. Cận hữu hạn mẫu khi biến bị chặn

Nếu các mẫu độc lập và luôn nằm trong `[a, b]`, bất đẳng thức Hoeffding cho:

\[
P(|\widehat\mu_N-\mu|\ge\varepsilon)
\le2\exp\left(-\frac{2N\varepsilon^2}{(b-a)^2}\right).
\]

Muốn vế phải không quá `α`, chọn:

\[
\boxed{
N\ge\frac{(b-a)^2}{2\varepsilon^2}\log\frac2\alpha
}.
\]

Với `Y ∈ [0, 1]`, `ε = 0.01`, `α = 0.05`, lấy `N ≥ 18445` là đủ theo cận này.

Cận Hoeffding không cần xấp xỉ chuẩn và áp dụng hữu hạn mẫu trong các giả thiết đã nêu. Đổi lại, nó có thể bảo thủ vì chỉ dùng miền giá trị mà chưa khai thác phương sai cụ thể.

Cần phân biệt ba cách báo sai số:

- Sai số chuẩn mô tả độ dao động của ước lượng.
- Khoảng tin cậy chuẩn là thủ tục xấp xỉ dựa vào hành vi phân phối.
- Cận tập trung như Hoeffding cho một bảo đảm xác suất với các giả thiết cụ thể.

Không nên gọi cả ba bằng một cụm “sai số khoảng vài phần trăm” mà không nói rõ ý nghĩa.

## 8. Ví dụ Java: tính trung bình và phương sai ổn định

Có thể tính phương sai bằng hiệu:

\[
\frac1N\sum Y_i^2-\widehat\mu_N^2,
\]

nhưng nếu hai số gần nhau và lớn, phép trừ có thể mất độ chính xác. Thuật toán Welford cập nhật trung bình và tổng bình phương độ lệch mà không cần lưu mọi mẫu.

```java
import java.util.SplittableRandom;

public class MonteCarloSquare {
    public static void main(String[] args) {
        int samples = 100_000;
        long seed = 20261128L;
        SplittableRandom random = new SplittableRandom(seed);

        double mean = 0.0;
        double m2 = 0.0;

        for (int i = 0; i < samples; i++) {
            double x = random.nextDouble();
            double y = x * x;
            int count = i + 1;

            double delta = y - mean;
            mean += delta / count;
            double deltaAfterUpdate = y - mean;
            m2 += delta * deltaAfterUpdate;
        }

        double sampleVariance = m2 / (samples - 1);
        double standardError = Math.sqrt(sampleVariance / samples);
        double margin95 = 1.96 * standardError;

        System.out.printf("Samples: %d, seed: %d%n", samples, seed);
        System.out.printf("Estimate: %.8f%n", mean);
        System.out.printf("Estimated standard error: %.8f%n", standardError);
        System.out.printf("Approximate 95%% interval: [%.8f, %.8f]%n",
                mean - margin95, mean + margin95);
        System.out.printf("Absolute error against 1/3: %.8f%n",
                Math.abs(mean - 1.0 / 3.0));
    }
}
```

Trong ví dụ, số mẫu đã cố định lớn hơn 1. Nếu viết thành hàm nhận `samples` từ ngoài, phải kiểm tra điều kiện này trước khi tính phương sai mẫu.

Các lưu ý khi đọc kết quả:

- `mean` ước lượng `1/3`; không kỳ vọng bằng chính xác `1/3` sau một số mẫu hữu hạn.
- Khoảng in ra dùng xấp xỉ chuẩn, không phải cận chắc chắn.
- Sai số tuyệt đối chỉ tính được ở đây vì bài toán có giá trị tham chiếu đã biết.
- Seed cố định giúp tái lập chuỗi trong cùng thiết lập sinh mẫu. Không nên lấy cùng một seed cho nhiều lần chạy rồi coi chúng là các phép lặp độc lập.
- Welford cải thiện cách tính thống kê trên máy, nhưng không khắc phục mẫu sai phân phối hoặc phụ thuộc.

Thuật toán dùng `O(N)` thời gian và `O(1)` bộ nhớ phụ, nếu coi việc sinh một mẫu và tính `x²` là chi phí hằng số. Với mô phỏng phức tạp, chi phí của mỗi mẫu phải được tính riêng.

## 9. Biến cố hiếm: sai số tuyệt đối nhỏ vẫn có thể chưa đủ

Với xác suất nhỏ `p`, sai số chuẩn tương đối của tần suất thực nghiệm xấp xỉ:

\[
\frac{\operatorname{SE}(\widehat p)}{p}
=\sqrt{\frac{1-p}{Np}}
\approx\frac1{\sqrt{Np}}.
\]

Độ chính xác phụ thuộc số lần biến cố dự kiến được nhìn thấy, `Np`, chứ không chỉ số mẫu `N`.

Nếu `p = 10^-6` và `N = 100000`, số lần biến cố kỳ vọng là `0.1`. Xác suất không thấy lần nào là:

\[
P(K=0)=(1-p)^N\approx e^{-Np}\approx0.905.
\]

Vì vậy, phần lớn các lần chạy sẽ trả tần suất 0. Điều này không cho phép kết luận biến cố không thể xảy ra.

Nếu không thấy thành công nào trong `N` phép thử Bernoulli độc lập, một cận trên một phía 95% cho `p` là:

\[
p_{\mathrm{upper}}=1-0.05^{1/N}\approx\frac3N.
\]

Cận này vẫn dương, khác với khoảng chuẩn ngây thơ có sai số chuẩn ước lượng bằng 0 khi \(\widehat p=0\). Với dữ liệu nhị thức gần biên, có thể dùng phương pháp như Wilson hoặc khoảng nhị thức chính xác tùy yêu cầu.

Để đạt sai số chuẩn tương đối khoảng 10% khi `p` rất nhỏ, cần `Np` khoảng 100, tức `N ≈ 100/p`. Đây là yêu cầu về một sai số chuẩn, không phải tự động là biên tin cậy 95% bằng 10%.

## 10. Khi mẫu phụ thuộc, công thức sai số chuẩn thay đổi

Với chuỗi dừng có cùng phương sai `σ²` và tự tương quan \(\rho_k\) ở độ trễ `k`:

\[
\operatorname{Var}(\widehat\mu_N)
=\frac{\sigma^2}{N}
\left[1+2\sum_{k=1}^{N-1}\left(1-\frac{k}{N}\right)\rho_k\right].
\]

Nếu các tương quan dương kéo dài, trung bình có thể dao động nhiều hơn công thức `σ²/N` dự đoán. Dùng `s/√N` như thể mọi mẫu độc lập sẽ báo độ bất định quá nhỏ.

Trong điều kiện tổng tự tương quan hội tụ và `N` đủ lớn, đôi khi diễn đạt bằng cỡ mẫu hiệu dụng:

\[
N_{\mathrm{eff}}\approx
\frac{N}{1+2\sum_{k\ge1}\rho_k}.
\]

Đây là một công cụ xấp xỉ theo cấu trúc phụ thuộc, không phải định nghĩa luôn áp dụng được cho mọi chuỗi. Các trường hợp tương quan âm cũng cần được xử lý theo mô hình thay vì mặc nhiên ép cỡ mẫu hiệu dụng nhỏ hơn `N`.

Các nguồn phụ thuộc thường gặp:

- Nhiều quan sát đến từ cùng một sự cố hoặc cùng một khách hàng.
- Chuỗi mô phỏng giữ trạng thái qua các bước.
- Các mẫu lấy từ một chuỗi Markov.
- Nhiều luồng vô tình dùng các chuỗi giả ngẫu nhiên trùng hoặc chồng lấn.

Tùy bài toán, có thể cần trung bình theo lô, ước lượng theo khối, phân tích chuỗi hoặc phương pháp dành riêng cho mô phỏng Markov. Không thể sửa mọi trường hợp chỉ bằng cách tăng `N` trong công thức cho mẫu độc lập.

## 11. Giảm phương sai thay vì chỉ tăng số mẫu

Nếu chi phí mỗi mẫu cao, thiết kế ước lượng tốt hơn có thể hiệu quả hơn chạy thêm.

### Lấy mẫu đối ngẫu

Với `X` đều trên `[0, 1]`, cả `X` và `1 - X` đều có cùng phân phối. Có thể dùng:

\[
Z=\frac{g(X)+g(1-X)}2.
\]

Kỳ vọng vẫn bằng \(E[g(X)]\). Nếu hai giá trị hàm có tương quan âm, phương sai có thể giảm.

Với `g(x) = x²`:

\[
Z=X^2-X+\frac12,
\qquad\operatorname{Var}(Z)=\frac1{180}.
\]

Nếu dùng `n` cặp độc lập, phương sai của trung bình là `1/(180n)`. Monte Carlo thông thường với cùng `2n` lần đánh giá hàm có phương sai:

\[
\frac{4/45}{2n}=\frac{2}{45n},
\]

lớn hơn tám lần trong ví dụ này. Khi đánh giá độ bất định, phải coi mỗi **trung bình cặp** là một đơn vị mẫu; không coi hai phần tử trong cặp là độc lập.

### Biến kiểm soát

Nếu biết kỳ vọng của một biến `H` tương quan với `Y`, dùng:

\[
Y_{\mathrm{new}}=Y-\beta(H-E[H]).
\]

Kỳ vọng không đổi với `β` cố định, nhưng chọn `β` thích hợp có thể giảm phương sai. Nếu ước lượng `β` từ dữ liệu, cần đánh giá thủ tục đầy đủ thay vì bỏ qua bước ước lượng đó.

### Lấy mẫu phân tầng

Chia miền thành các vùng, lấy mẫu ở mỗi vùng và ghép bằng trọng số đúng. Cách này có thể tránh tình trạng một vùng quan trọng tình cờ không được quan sát.

### Lấy mẫu quan trọng

Lấy mẫu ở những vùng đóng góp nhiều hơn rồi hiệu chỉnh bằng trọng số. Nếu phân phối mục tiêu có mật độ `p` và lấy mẫu theo `q`:

\[
E_p[g(X)]=E_q\left[g(X)\frac{p(X)}{q(X)}\right],
\]

khi điều kiện về hỗ trợ và khả tích được đáp ứng. Phải có `q > 0` ở những vùng cần đóng góp vào tích phân. Trọng số quá biến thiên có thể làm phương sai lớn, thậm chí vô hạn; lấy mẫu quan trọng không tự động tốt hơn.

## 12. Độ bất định lấy mẫu không bao gồm mọi sai số

| Nguồn sai khác | Ví dụ | Tăng số mẫu có tự giải quyết không? |
| --- | --- | --- |
| Dao động lấy mẫu | Trung bình hữu hạn lệch khỏi kỳ vọng | Thường có, theo tốc độ của phương pháp |
| Thiên lệch ước lượng | Cắt bỏ các giá trị lớn hoặc dùng một biến đổi phi tuyến | Không nói chung |
| Sai mô hình | Mô phỏng thời gian xử lý theo sai phân phối | Không |
| Sai số tham số | Dùng tỷ lệ lỗi được ước lượng từ dữ liệu ít | Không, nếu giữ nguyên tham số đầu vào |
| Sai số số học | Làm tròn hoặc phép tính thống kê thiếu ổn định | Không chỉ bằng tăng mẫu |
| Lỗi chương trình | Lấy mẫu sai miền, dùng lại dữ liệu không đúng | Không |

Với một ước lượng bất kỳ \(\widehat\theta\), sai số bình phương trung bình phân rã thành:

\[
E[(\widehat\theta-\theta)^2]
=\operatorname{Var}(\widehat\theta)
+\bigl(E[\widehat\theta]-\theta\bigr)^2.
\]

Giảm phương sai không tự làm thiên lệch biến mất. Một mô phỏng có thể cho khoảng tin cậy rất hẹp quanh một giá trị sai vì đang ước lượng chính xác kỳ vọng của một mô hình không phù hợp.

## 13. Quy tắc dừng và báo cáo có thể tái lập

Một thiết kế đơn giản là chọn trước số mẫu `N`, chạy đủ và báo cáo kết quả. Nếu liên tục kiểm tra khoảng tin cậy rồi dừng ngay khi kết quả thuận lợi, mức phủ của khoảng dành cho cỡ mẫu cố định có thể không còn giữ nguyên.

Nếu cần dừng thích nghi, nên dùng một quy tắc tuần tự có cơ sở, hoặc thiết kế giai đoạn thăm dò và giai đoạn chính rõ ràng. Không mặc nhiên diễn giải khoảng chuẩn cuối cùng như thể cỡ mẫu đã được cố định từ đầu.

Một báo cáo Monte Carlo nên chứa:

- Đại lượng đích và mô hình sinh mẫu.
- Công thức ước lượng, số mẫu và đơn vị mẫu độc lập.
- Bộ sinh giả ngẫu nhiên, seed hoặc cách phân luồng có thể tái lập.
- Ước lượng điểm, sai số chuẩn và loại khoảng hoặc cận sử dụng.
- Quy tắc dừng và phương pháp giảm phương sai nếu có.
- Những nguồn sai số chưa được khoảng thống kê phản ánh.

Để kiểm tra cài đặt, có thể dùng bài toán có đáp án biết trước như tích phân `x²`, các trường hợp biên và nhiều phép chạy được thiết kế độc lập. Một khoảng 95% có thể bỏ lỡ đáp án trong một lần chạy đúng; một lần khớp đáp án cũng chưa chứng minh chương trình đúng.

Tốc độ `1/√N` không có số chiều trong số mũ là một ưu điểm của Monte Carlo so với nhiều lưới tích phân đều. Tuy vậy, chi phí mỗi mẫu, phương sai và xác suất gặp vùng quan trọng có thể tăng mạnh theo số chiều. Không nên diễn giải ưu điểm đó thành “Monte Carlo không gặp khó khăn khi số chiều tăng”.

## 14. Bài tập tự kiểm tra

1. Tự tính \(E[X^2]\), \(E[X^4]\) và phương sai của `X²` với `X` đều trên `[0, 1]`.
2. Nếu sai số chuẩn ước lượng là `0.004` với 25000 mẫu, dự kiến cần bao nhiêu mẫu để giảm còn `0.001`, giả sử phương sai và cơ chế lấy mẫu giữ nguyên?
3. Với biến chỉ báo, tại sao trường hợp `p = 0.5` có phương sai lớn nhất? Vì sao điều đó không có nghĩa mọi xác suất nhỏ đều dễ ước lượng chính xác theo tỷ lệ tương đối?
4. Dùng Hoeffding tính số mẫu cho sai số tuyệt đối `0.005` và mức thất bại tối đa `0.01` khi biến nằm trong `[0, 1]`.
5. Nếu một triệu quan sát đến từ mười đợt sự cố gần như đồng nhất bên trong từng đợt, vì sao không nên tự dùng `s/√1000000`?
6. Kiểm tra công thức phương sai `1/180` của lấy mẫu đối ngẫu trong ví dụ. Vì sao cần so theo cùng số lần đánh giá hàm?
7. Một mô phỏng báo khoảng rất hẹp nhưng dùng thời gian xử lý đầu vào bị ước lượng thấp. Khoảng đó phản ánh nguồn bất định nào và bỏ sót nguồn nào?

Monte Carlo biến sự không chắc chắn thành một phép tính có thể phân tích. Chất lượng của kết quả phụ thuộc đồng thời vào cách lấy mẫu, cấu trúc ước lượng và cách lượng hóa độ bất định. Số mẫu lớn chỉ có ý nghĩa khi những thành phần đó phù hợp với đại lượng cần tính.