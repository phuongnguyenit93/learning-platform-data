# Đối chiếu lời giải chính xác, lời giải số và mô phỏng

Khi giải một bài toán trong khoa học máy tính, ta có thể chứng minh một công thức, tính ra một giá trị gần đúng hoặc xây dựng chương trình tái hiện quá trình. Ba cách này trả lời những câu hỏi khác nhau. Một công thức đúng có thể được tính thiếu ổn định; một chương trình mô phỏng chạy nhiều lần có thể đang mô phỏng sai mô hình; một kết quả gần với đáp án tham chiếu có thể chỉ là sự trùng hợp.

Trong chương **Mô hình và thực hành**, đối chiếu ba cách giải giúp nối lập luận toán học với hành vi của chương trình. Mục tiêu là xác định rõ đại lượng cần tìm, điều kiện áp dụng, nguồn sai số và bằng chứng đủ để tin kết quả. Đây là nền tảng để đánh giá thuật toán xác suất, mô hình hiệu năng, hàng đợi, hệ phân tán và các phép tính khoa học.

## 1. Ba cách giải và những điểm giao nhau

| Cách tiếp cận | Kết quả điển hình | Cơ sở đánh giá | Giới hạn thường gặp |
| --- | --- | --- | --- |
| Lời giải chính xác | Công thức ký hiệu, số nguyên, phân số, nghiệm đại số hoặc thuật toán tính đúng hữu hạn | Chứng minh, bất biến, đếm đầy đủ, suy luận tương đương | Biểu thức lớn, chi phí tính cao, khó tìm dạng tường minh |
| Lời giải số | Xấp xỉ bằng số dấu phẩy động hoặc một biểu diễn có sai số được kiểm soát | Phân tích sai số, hội tụ, ổn định, điều kiện bài toán | Làm tròn, rời rạc hóa, tiêu chuẩn dừng không đủ mạnh |
| Mô phỏng | Quỹ đạo, thời gian chờ, tần suất biến cố, trung bình hoặc phân phối thực nghiệm | Tính đúng của mô hình sinh dữ liệu, kiểm chứng chương trình, thiết kế thí nghiệm | Sai mô hình, thiên lệch khởi tạo, sai số lấy mẫu, chi phí lớn |

Các nhãn này không tạo thành ba tập rời nhau:

- Mô phỏng chuyển động tất định có thể dùng một phương pháp số để giải phương trình vi phân.
- Mô phỏng ngẫu nhiên thường dùng số dấu phẩy động để tính trung bình và phương sai.
- Một thuật toán quy hoạch động có thể tính xác suất bằng phân số chính xác hoặc bằng số thực gần đúng.
- Một tổng hữu hạn được viết dưới dạng ký hiệu là lời giải chính xác dù chưa được rút thành một công thức ngắn.

Vì vậy, khi nói “tôi dùng mô phỏng”, vẫn cần chỉ rõ mô phỏng cái gì, phần tính toán bên trong là chính xác hay gần đúng, và kết quả nào có tính ngẫu nhiên.

## 2. Trước khi tính, cố định hợp đồng của mô hình

Giả sử hệ thống sinh `n` mã định danh, mỗi mã thuộc một không gian gồm `m` giá trị. Ta muốn biết xác suất có ít nhất hai mã trùng nhau.

Mô hình đơn giản gồm các biến ngẫu nhiên:

\[
X_1,\ldots,X_n\in\{0,1,\ldots,m-1\}.
\]

Các giả thiết là:

1. Mỗi \(X_i\) phân phối đều trên `m` giá trị.
2. Các lần sinh độc lập theo mô hình toán học.
3. Một va chạm xảy ra khi tồn tại \(i<j\) với \(X_i=X_j\).
4. Ta xét một lô gồm đúng `n` mã; không xét cơ chế thử lại sau va chạm.

Đại lượng đích là:

\[
p(n,m)=\Pr(\exists i<j:X_i=X_j).
\]

Đây là xác suất của **ít nhất một va chạm**, không phải số cặp va chạm kỳ vọng và cũng không phải xác suất một mã cụ thể bị trùng.

Hợp đồng đầu vào: `n` là số nguyên không âm, `m` là số nguyên dương. Các trường hợp biên phải được giải quyết trước:

\[
p(0,m)=p(1,m)=0,
\qquad n>m\Rightarrow p(n,m)=1.
\]

Mệnh đề thứ hai theo nguyên lý Dirichlet: đặt nhiều hơn `m` mã vào `m` giá trị thì ít nhất một giá trị được dùng hai lần.

Nếu chương trình thật sinh mã có thiên lệch, dùng chung trạng thái giữa các luồng hoặc bị giới hạn bởi cách khởi tạo, kết quả của mô hình đều độc lập chưa đủ để kết luận về chương trình đó. Cần phân biệt tính đúng **trong mô hình** với mức độ mô hình mô tả đúng hệ thống.

## 3. Lời giải chính xác: dùng biến cố bù và phép đếm

Với \(0\le n\le m\), có \(m^n\) dãy mã có thứ tự, đồng khả năng theo các giả thiết đã nêu. Số dãy không có va chạm là:

\[
(m)_n=m(m-1)\cdots(m-n+1).
\]

Quy ước tích rỗng bằng 1 khi `n = 0`. Do đó:

\[
\boxed{
 p(n,m)=1-\frac{(m)_n}{m^n}
       =1-\prod_{i=0}^{n-1}\left(1-\frac{i}{m}\right)
}
\]

Đây là một kết quả chính xác dưới giả thiết của mô hình. Có thể suy ra bằng xác suất có điều kiện: sau `i` mã không trùng nhau, mã tiếp theo có `m - i` giá trị an toàn trên tổng `m` giá trị. Nhân các xác suất có điều kiện này cho xác suất không va chạm.

### Một ví dụ có thể kiểm tra thủ công

Với `n = 3`, `m = 4`:

\[
p(3,4)=1-\frac{4\cdot3\cdot2}{4^3}
      =1-\frac{24}{64}=\frac58.
\]

Phân số \(5/8\) là kết quả chính xác. Viết `0.625` cũng chính xác trong trường hợp này vì số đó có biểu diễn hữu hạn cả trong hệ thập phân và hệ nhị phân.

Ngược lại, một phân số như \(1/3\) vẫn chính xác dù không có biểu diễn thập phân hữu hạn. Một chuỗi thập phân dài không tự động trở thành kết quả chính xác.

### Thuật toán chính xác không nhất thiết có công thức đóng

Ta có thể dùng số nguyên độ dài tùy ý để tính:

\[
A=m^n-(m)_n,\qquad B=m^n,
\]

rồi rút gọn \(A/B\) bằng \(\gcd(A,B)\). Trong Java, `BigInteger` phù hợp với nhiệm vụ này. Nếu sau đó chia bằng `double` hoặc `BigDecimal` với số chữ số hữu hạn, phần thập phân thu được lại là một phép xấp xỉ nói chung.

“Chính xác” cũng không có nghĩa là “rẻ”. Các số nguyên có thể dài hàng nghìn chữ số. Chi phí phép nhân không còn là hằng số khi kích thước số tăng, nên không thể chỉ đếm số vòng lặp rồi bỏ qua số bit của dữ liệu.

## 4. Lời giải số: đúng công thức chưa đủ

### 4.1. Cách tính trực tiếp

Một cách tự nhiên là tính:

```text
q = 1.0
for i from 0 to n - 1:
    q = q * (1.0 - i / m)
p = 1.0 - q
```

Ở đây `i / m` phải là phép chia số thực. Nếu cả hai toán hạng là số nguyên trong Java, kết quả bị chia nguyên trước khi đưa vào biểu thức số thực.

Ngay cả khi tránh lỗi đó, cách tính trực tiếp vẫn có các rủi ro:

- Mỗi phép chia và phép nhân có thể bị làm tròn.
- Khi xác suất va chạm rất nhỏ, `q` gần 1; phép trừ `1 - q` có thể làm mất nhiều chữ số có nghĩa của kết quả.
- Tích xác suất không va chạm có thể nhỏ đến mức bị làm tròn về 0. Khi đó kết quả va chạm có thể vẫn làm tròn hợp lý về 1, nhưng thông tin về xác suất không va chạm đã mất.

### 4.2. Biến đổi để tính ổn định hơn

Đặt:

\[
\ell=\log\Pr(\text{không va chạm})
     =\sum_{i=0}^{n-1}\log\left(1-\frac{i}{m}\right).
\]

Khi đó:

\[
p(n,m)=1-e^{\ell}.
\]

Hai hàm số hữu ích là:

- `log1p(x)` tính \(\log(1+x)\) với độ chính xác tốt khi `x` gần 0.
- `expm1(x)` tính \(e^x-1\) với độ chính xác tốt khi `x` gần 0.

Ta tính:

```text
ell = sum(log1p(-i / m))
p = -expm1(ell)
```

Biến đổi này giữ nguyên biểu thức toán học, đồng thời giảm mất độ chính xác ở các phép trừ nhạy cảm. Nó vẫn dùng số dấu phẩy động, nên chưa phải phép tính chính xác tuyệt đối. Với tổng rất dài, sai số cộng dồn cũng cần được xem xét.

### 4.3. Công thức xấp xỉ là một nguồn sai số khác

Từ khai triển:

\[
\log(1-x)=-x-\frac{x^2}{2}-\frac{x^3}{3}-\cdots,
\]

giữ lại hạng bậc nhất cho ta:

\[
\ell\approx-\sum_{i=0}^{n-1}\frac{i}{m}
          =-\frac{n(n-1)}{2m}.
\]

Suy ra công thức xấp xỉ quen thuộc:

\[
p(n,m)\approx1-\exp\left(-\frac{n(n-1)}{2m}\right).
\]

Đây là **xấp xỉ giải tích**, không chỉ là sai số làm tròn của máy tính. Các hạng bị bỏ qua nhỏ khi các tỷ số `i/m` nhỏ và tổng ảnh hưởng của chúng đủ nhỏ cho yêu cầu đang xét. Hạng sai khác tiếp theo trong log xác suất có độ lớn:

\[
\frac{1}{2m^2}\sum_{i=0}^{n-1}i^2
=\frac{n(n-1)(2n-1)}{12m^2}.
\]

Biểu thức này giúp đánh giá chất lượng xấp xỉ trước khi dùng; chỉ nói “`m` lớn” là chưa đủ nếu `n` cũng tăng nhanh.

Với \(0\le x<1\), có \(\log(1-x)\le-x\), nên:

\[
p(n,m)\ge 1-\exp\left(-\frac{n(n-1)}{2m}\right)
\quad(0\le n\le m).
\]

Như vậy, trong miền này, công thức xấp xỉ trên còn là một cận dưới. Đây là thông tin chặt chẽ hơn việc chỉ thấy hai số thập phân khá gần nhau.

## 5. Mô phỏng Monte Carlo: ước lượng cùng một xác suất

Trong một lần thử:

1. Sinh lần lượt tối đa `n` giá trị đều từ `0` đến `m - 1`.
2. Ghi nhớ các giá trị đã xuất hiện.
3. Nếu gặp giá trị đã có, ghi nhận va chạm và kết thúc lần thử.
4. Nếu sinh đủ `n` giá trị mà không lặp, ghi nhận không va chạm.

Gọi \(Y_t\) là biến chỉ báo của lần thử thứ `t`:

\[
Y_t=\begin{cases}
1,&\text{có va chạm},\\
0,&\text{không có va chạm}.
\end{cases}
\]

Với `N` lần thử độc lập theo mô hình lý tưởng:

\[
\widehat p=\frac1N\sum_{t=1}^{N}Y_t,
\qquad
\mathbb E[\widehat p]=p,
\qquad
\operatorname{Var}(\widehat p)=\frac{p(1-p)}{N}.
\]

Ước lượng sai số chuẩn thường dùng là:

\[
\widehat{\operatorname{SE}}
=\sqrt{\frac{\widehat p(1-\widehat p)}{N}}.
\]

Khi số lần thành công và thất bại đều đủ lớn, khoảng tin cậy chuẩn xấp xỉ 95% là:

\[
\widehat p\pm1.96\widehat{\operatorname{SE}}.
\]

Trong cách diễn giải tần suất, nếu lặp lại toàn bộ thí nghiệm nhiều lần và mỗi lần dựng một khoảng theo cùng thủ tục, khoảng 95% các khoảng đó sẽ chứa tham số cố định `p`, trong điều kiện xấp xỉ hoạt động tốt. Không nên diễn giải thành “95% các lần sinh mã sẽ không va chạm” hoặc coi đây là một bảo đảm tuyệt đối.

Nếu kết quả gần 0 hoặc 1, khoảng chuẩn có thể kém tin cậy; có thể dùng khoảng Wilson hoặc khoảng nhị thức chính xác. Đặc biệt, không quan sát thấy va chạm không chứng minh xác suất va chạm bằng 0. Trong trường hợp không có thành công sau `N` phép thử Bernoulli độc lập, cận trên một phía 95% thỏa:

\[
p_{\text{upper}}=1-0.05^{1/N}\approx\frac3N.
\]

### Chi phí để tăng độ chính xác

Sai số chuẩn giảm theo \(1/\sqrt N\), không phải \(1/N\). Muốn giảm sai số chuẩn còn một nửa cần khoảng bốn lần số mẫu; muốn giảm còn một phần mười cần khoảng một trăm lần số mẫu.

Với `p` gần 0.5 và `N = 100000`:

\[
\operatorname{SE}\approx\sqrt{\frac{0.25}{100000}}
\approx0.00158.
\]

Biên 95% xấp xỉ là `0.00310`. Do đó, việc mô phỏng lệch một vài phần nghìn so với lời giải số có thể hoàn toàn bình thường. Đòi hỏi mọi chữ số thập phân khớp nhau sẽ tạo ra tiêu chí kiểm tra sai.

## 6. Ví dụ Java: công thức số và mô phỏng cùng một mô hình

Chương trình sau tính xác suất cho `n = 23`, `m = 365`. Đây chỉ là mô hình mã đều độc lập trên 365 giá trị; nếu diễn giải thành ngày sinh thật, cần đánh giá thêm tính phù hợp của giả thiết phân phối đều.

```java
import java.util.SplittableRandom;

public class CollisionComparison {
    static void validate(int n, int m) {
        if (n < 0 || m <= 0) {
            throw new IllegalArgumentException("Require n >= 0 and m > 0");
        }
    }

    static double numericalProbability(int n, int m) {
        validate(n, m);
        if (n <= 1) return 0.0;
        if (n > m) return 1.0;

        double logNoCollision = 0.0;
        for (int i = 1; i < n; i++) {
            logNoCollision += Math.log1p(-((double) i / m));
        }
        return -Math.expm1(logNoCollision);
    }

    static double simulatedProbability(int n, int m, int trials, long seed) {
        validate(n, m);
        if (trials <= 0) {
            throw new IllegalArgumentException("Require trials > 0");
        }
        if (n <= 1) return 0.0;
        if (n > m) return 1.0;

        SplittableRandom random = new SplittableRandom(seed);
        int collisionTrials = 0;

        for (int t = 0; t < trials; t++) {
            boolean[] seen = new boolean[m];
            boolean collision = false;
            for (int i = 0; i < n; i++) {
                int value = random.nextInt(m);
                if (seen[value]) {
                    collision = true;
                    break;
                }
                seen[value] = true;
            }
            if (collision) collisionTrials++;
        }
        return (double) collisionTrials / trials;
    }

    public static void main(String[] args) {
        int n = 23;
        int m = 365;
        int trials = 100_000;
        long seed = 20261128L;

        double reference = numericalProbability(n, m);
        double estimate = simulatedProbability(n, m, trials, seed);
        double standardError = Math.sqrt(estimate * (1.0 - estimate) / trials);
        double margin = 1.96 * standardError;

        System.out.printf("Numerical value: %.10f%n", reference);
        System.out.printf("Simulation estimate: %.6f%n", estimate);
        System.out.printf("Estimated standard error: %.6f%n", standardError);
        System.out.printf("Approximate 95%% interval: [%.6f, %.6f]%n",
                estimate - margin, estimate + margin);
    }
}
```

Giá trị của công thức là khoảng `0.5072972343`; kết quả mô phỏng cụ thể phụ thuộc chuỗi số giả ngẫu nhiên và cấu hình thí nghiệm. Không cần ghi cứng một đầu ra mô phỏng rồi xem đó là đáp án chuẩn.

Một số quyết định trong ví dụ có ý nghĩa toán học và kỹ thuật:

- `nextInt(m)` sinh giá trị trong miền yêu cầu; không tự lấy phần dư từ một số nguyên ngẫu nhiên nếu chưa đánh giá thiên lệch do phép ánh xạ.
- `seen` được tạo mới ở mỗi lần thử, tương ứng với một lô mã mới. Dùng lại trạng thái mà không xóa sẽ đổi mô hình.
- Dừng sớm sau va chạm không đổi giá trị chỉ báo: biến cố “ít nhất một va chạm” đã được xác định.
- Seed cố định giúp tái lập kết quả và tìm lỗi. Nó không chứng minh tính độc lập hay chất lượng thống kê của bộ sinh.
- Mảng có kích thước `m` chỉ phù hợp khi `m` vừa bộ nhớ. Với không gian mã rất lớn, có thể dùng tập hợp các giá trị đã gặp; khi đó cần phân tích lại chi phí bộ nhớ và tra cứu.

Với cách cài đặt trên, cấp phát và khởi tạo mảng mỗi lần thử tốn công theo `m`, nên thời gian có thể tới \(O(N(m+n))\); bộ nhớ sống cần thiết cho một lần thử là \(O(m)\). Không nên chỉ nhìn vòng sinh mã rồi kết luận toàn chương trình tốn \(O(Nn)\).

## 7. Một quy trình đối chiếu có ý nghĩa

### Bước 1: So sánh đúng đại lượng

Công thức trên và mô phỏng phải cùng trả lời xác suất có ít nhất một va chạm trong một lô. Nếu chương trình đếm tổng số cặp bằng nhau rồi chia cho số lần thử, nó đang ước lượng:

\[
\mathbb E[C]=\frac{\binom n2}{m},
\]

với \(C=\sum_{i<j}\mathbf 1[X_i=X_j]\), chứ không phải `p`.

Ta có \(p\le\mathbb E[C]\) vì chỉ báo “có ít nhất một cặp” không vượt quá số cặp. Giá trị kỳ vọng có thể lớn hơn 1, còn xác suất thì không. Đây là dấu hiệu mạnh để phát hiện nhầm đại lượng.

### Bước 2: Dùng các trường hợp nhỏ và biên làm chuẩn

| Đầu vào | Kết quả phải có | Lý do |
| --- | --- | --- |
| `n = 0` hoặc `n = 1` | `0` | Không có hai mã để trùng |
| `n = 2, m = 4` | `1/4` | Mã thứ hai bằng mã đầu với xác suất `1/4` |
| `n = 3, m = 4` | `5/8` | Phép đếm trực tiếp ở trên |
| `n = m + 1` | `1` | Nguyên lý Dirichlet |
| `m = 1, n >= 2` | `1` | Chỉ có một giá trị khả dụng |

Có thể liệt kê toàn bộ \(m^n\) dãy với các đầu vào nhỏ để tạo một bộ kiểm tra độc lập. Liệt kê vẫn có thể là lời giải chính xác, nhưng chi phí tăng theo cấp số mũ theo `n` khi `m > 1` cố định.

### Bước 3: Kiểm tra các tính chất cấu trúc

Với `m` cố định, tăng `n` không làm xác suất va chạm giảm. Với `n` cố định, tăng số lượng giá trị `m` không làm xác suất va chạm tăng trong mô hình đều này. Mọi kết quả xác suất phải thuộc `[0, 1]`.

Các tính chất đó kiểm tra được nhiều đầu vào mà không cần biết từng đáp án. Tuy nhiên, một mô phỏng hữu hạn có thể vi phạm tính đơn điệu ở các ước lượng nếu dùng các mẫu độc lập: dao động thống kê có thể che khuất khác biệt nhỏ. Tính chất đơn điệu áp dụng trực tiếp cho xác suất thật và công thức, không phải mọi cặp số thực nghiệm.

### Bước 4: Dùng thước đo sai khác phù hợp

Với giá trị tham chiếu \(p_*\) đủ chính xác:

\[
e_{\text{abs}}=|\widehat p-p_*|.
\]

Sai số tương đối \(e_{\text{abs}}/|p_*|\) chỉ hữu ích khi \(p_*\ne0\) và không quá nhỏ so với yêu cầu. Gần 0, một sai số tuyệt đối nhỏ có thể là sai số tương đối lớn; cần chọn tiêu chí theo mục đích sử dụng.

Đối với mô phỏng Bernoulli, có thể chuẩn hóa sai khác bằng:

\[
z=\frac{\widehat p-p_*}{\sqrt{p_*(1-p_*)/N}},
\qquad 0<p_*<1.
\]

Nếu các giả thiết thống kê phù hợp và số mẫu đủ lớn, `z` có hành vi gần phân phối chuẩn chuẩn hóa. Một độ lệch lớn là tín hiệu cần điều tra, nhưng một lần nằm ngoài khoảng 95% chưa tự chứng minh chương trình sai. Ngược lại, một lần nằm trong khoảng cũng chưa chứng minh chương trình đúng.

### Bước 5: Thay đổi đúng thứ cần kiểm tra

- Tăng `N` để đánh giá ảnh hưởng của sai số lấy mẫu.
- Dùng nhiều seed được chọn trước để quan sát độ ổn định của thí nghiệm; tránh chọn seed sau khi nhìn thấy đáp án thuận mắt.
- Tăng độ chính xác số học hoặc thay biểu thức tương đương để đánh giá sai số làm tròn.
- So công thức xấp xỉ với công thức gốc để đánh giá sai số xấp xỉ giải tích.
- Thay giả thiết mô hình khi có dữ liệu hoặc yêu cầu thực tế mới; đây là thay bài toán mô hình, không phải một cách tăng độ chính xác tính toán.

Không nên thay nhiều yếu tố cùng lúc rồi quy mọi cải thiện cho một nguyên nhân duy nhất.

## 8. Các nguồn sai khác cần tách riêng

| Nguồn sai khác | Ví dụ | Tăng số lần mô phỏng có giải quyết không? |
| --- | --- | --- |
| Sai mô hình | Mã thực tế không phân phối đều | Không |
| Sai đặc tả đại lượng | Đếm số cặp thay vì biến cố có va chạm | Không |
| Lỗi cài đặt | Không xóa dữ liệu giữa hai lần thử | Không |
| Sai số giải tích | Bỏ các hạng bậc hai trở lên của log | Không |
| Sai số số học | Chia nguyên, làm tròn, triệt tiêu chữ số | Không, nếu chỉ tăng số mẫu |
| Sai số lấy mẫu | Tần suất thực nghiệm dao động quanh xác suất | Có, theo mức giảm thường là \(1/\sqrt N\) |

Có thể hình dung sai khác cuối cùng gồm ảnh hưởng của mô hình, phương pháp và việc thực thi. Tuy nhiên, không được tùy ý cộng các “sai số” này như các đại lượng độc lập: chúng có thể tương tác, mang dấu khác nhau hoặc triệt tiêu tình cờ. Muốn lập cận tổng cần định nghĩa từng sai số và dùng lập luận thích hợp, chẳng hạn bất đẳng thức tam giác.

Một trường hợp thường gặp là hai lỗi bù nhau: mô hình làm xác suất quá cao nhưng cài đặt làm tần suất quá thấp, khiến một số đầu ra trông gần đáp án tham chiếu. Vì vậy, đối chiếu cần nhiều trường hợp có cấu trúc, không chỉ một giá trị nổi tiếng.

## 9. Chọn cách giải theo mục tiêu

Ưu tiên lời giải chính xác khi cần một định lý, một cận bảo đảm, kết quả đếm rời rạc hoặc đối chiếu các trường hợp nhỏ. Tính chính xác về mặt ký hiệu đặc biệt hữu ích để thấy điều kiện và tính chất mà một bảng số không thể hiện rõ.

Ưu tiên phương pháp số khi mô hình đã rõ, biểu thức hoặc hệ phương trình có thể đánh giá hiệu quả, và ta biết cách kiểm soát độ chính xác. Khi giải hệ tuyến tính hoặc tối ưu hóa, cần phân biệt phần dư nhỏ với sai số nghiệm nhỏ: bài toán nhạy cảm có thể khuếch đại sai số đầu vào hoặc sai số tính toán.

Ưu tiên mô phỏng khi cần quan sát quỹ đạo, phân phối, tương tác phức tạp hoặc khi lời giải giải tích quá khó. Với biến cố rất hiếm, mô phỏng trực tiếp có thể cần số mẫu khổng lồ; khi đó nên cân nhắc phép tính chính xác, cận xác suất hoặc phương pháp lấy mẫu chuyên biệt với cơ sở toán học phù hợp.

Trong thực hành, một kết hợp hữu ích là: chứng minh các tính chất quan trọng, tính một giá trị tham chiếu đủ chính xác, rồi mô phỏng để kiểm tra cách mô hình được hiện thực hóa. Ba cách tiếp cận cung cấp các loại bằng chứng bổ sung cho nhau.

## 10. Bài tập tự kiểm tra

1. Tự liệt kê 16 dãy có thứ tự khi `n = 2`, `m = 4`. Có bao nhiêu dãy va chạm? Tại sao không thể dùng số tập con hai phần tử làm mẫu số?
2. Chứng minh \(\mathbb E[C]=\binom n2/m\) bằng tính tuyến tính của kỳ vọng. Có cần các chỉ báo của mọi cặp phải độc lập với nhau không?
3. Với `p` gần 0.5, muốn biên sai số chuẩn xấp xỉ 95% không quá `0.001`, hãy giải bất đẳng thức \(1.96\sqrt{0.25/N}\le0.001\). Kết quả có bảo đảm tuyệt đối sai số thực tế không?
4. Nếu chương trình không ghi nhận va chạm trong 100000 lần thử, cận trên một phía 95% xấp xỉ bằng bao nhiêu? Vì sao báo cáo “xác suất bằng 0” là quá mạnh?
5. Tạo một lỗi chia nguyên trong hàm tính số. Chọn trường hợp biên hoặc trường hợp nhỏ nào để phát hiện lỗi nhanh nhất?
6. Giải thích vì sao cố định seed hữu ích cho tái lập nhưng không thay cho kiểm tra giả thiết của mô hình.

Khi trình bày lời giải, hãy ghi đủ mô hình, đại lượng đích, công thức hoặc thuật toán, nguồn sai số và tiêu chí đối chiếu. Một số thập phân chỉ trở thành kết quả có ý nghĩa khi người đọc biết nó được tạo ra như thế nào và có thể tin đến mức nào.