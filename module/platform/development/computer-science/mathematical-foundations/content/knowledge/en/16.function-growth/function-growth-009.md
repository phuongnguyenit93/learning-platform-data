# Xấp xỉ giai thừa bằng công thức Stirling

Giai thừa xuất hiện khi đếm hoán vị, tính hệ số nhị thức và phân tích thuật toán duyệt mọi thứ tự của một tập phần tử. Tuy nhiên, giá trị \(n!\) tăng rất nhanh: tính tích trực tiếp có thể tốn công, vượt miền kiểu số hoặc tạo ra một con số quá lớn để so sánh thuận tiện.

Công thức Stirling thay giai thừa bằng một biểu thức gồm lũy thừa, hàm mũ và căn bậc hai. Công thức này đặc biệt hữu ích để hiểu tốc độ tăng trưởng, ước lượng số chữ số và chuyển những biểu thức tổ hợp phức tạp thành dạng dễ phân tích hơn.

## 1. Giai thừa và bài toán xấp xỉ

Với số nguyên \(n\ge1\):

\[
n!=1\cdot2\cdot3\cdots n,
\]

và theo quy ước:

\[
0!=1.
\]

Ví dụ, số cách sắp xếp `n` phần tử phân biệt theo một hàng là \(n!\). Với `10` phần tử đã có:

\[
10!=3\,628\,800
\]

thứ tự khác nhau.

Để đánh giá một thuật toán xét mọi hoán vị, ta cần biết \(n!\) lớn đến mức nào khi `n` tăng. Các cận đơn giản như:

\[
n!\le n^n
\]

đúng nhưng còn khá rộng. Stirling cho một mô tả chính xác hơn nhiều.

## 2. Công thức Stirling

Với \(n\to\infty\) qua các số nguyên dương:

\[
\boxed{
 n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n
}
\]

Trong đó:

- \(e\) là cơ số của logarit tự nhiên.
- \(\pi\) là hằng số pi.
- Ký hiệu \(f(n)\sim g(n)\) nghĩa là \(f(n)/g(n)\to1\).

Đặt:

\[
A_n=\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Công thức Stirling khẳng định:

\[
\lim_{n\to\infty}\frac{n!}{A_n}=1.
\]

Đây là **xấp xỉ theo tỉ số**, không phải một đẳng thức chính xác tại mọi `n`. Không nên viết \(n!=A_n\) khi đang thực hiện phép biến đổi chính xác.

### So sánh ký hiệu ≈, ∼ và Θ

| Ký hiệu | Cách hiểu |
|---|---|
| \(f(n)\approx g(n)\) | Xấp xỉ; cần ngữ cảnh để biết mức sai số |
| \(f(n)\sim g(n)\) | Tỉ số tiến tới `1` |
| \(f(n)=\Theta(g(n))\) | Tỉ số được chặn trên và chặn dưới bởi các hằng số dương khi `n` đủ lớn |

Từ \(f\sim g\), với các hàm dương, suy ra \(f=\Theta(g)\). Chiều ngược lại không đúng: \(2n=\Theta(n)\), nhưng \(2n\not\sim n\) vì tỉ số luôn bằng `2`.

## 3. Vì sao xuất hiện biểu thức (n/e)^n?

Một cách tiếp cận tự nhiên là lấy logarit để biến tích thành tổng:

\[
\ln(n!)=\sum_{k=1}^{n}\ln k.
\]

Vì \(\ln x\) tăng trên miền dương, ta có các cận tích phân:

\[
\int_1^n\ln x\,dx
\le\ln(n!)
\le\int_1^n\ln x\,dx+\ln n.
\]

Để thấy cận dưới, trên mỗi đoạn \([k-1,k]\) với \(k\ge2\), ta có \(\ln x\le\ln k\). Để thấy cận trên, tổng từ \(\ln1\) đến \(\ln(n-1)\) không vượt quá tích phân trên \([1,n]\), sau đó cộng thêm \(\ln n\).

Tính tích phân:

\[
\int_1^n\ln x\,dx=n\ln n-n+1.
\]

Suy ra:

\[
n\ln n-n+1
\le\ln(n!)
\le n\ln n-n+1+\ln n.
\]

Do đó:

\[
\ln(n!)=n\ln n-n+O(\ln n).
\]

Lấy hàm mũ cho phần chính:

\[
e^{n\ln n-n}=\left(\frac ne\right)^n.
\]

Điều này giải thích nguồn gốc của \((n/e)^n\). Tuy nhiên, lập luận tích phân trên chưa xác định được chính xác hệ số \(\sqrt{2\pi n}\). Stirling là kết quả tinh hơn, cung cấp cả hệ số đó và khả năng kiểm soát sai số.

Không nên coi phép so sánh với tích phân ở đây là chứng minh đầy đủ công thức Stirling.

## 4. Sai số có thể được chặn cụ thể

Với mọi số nguyên \(n\ge1\), có bất đẳng thức:

\[
A_n\,e^{1/(12n+1)}
<n!
<A_n\,e^{1/(12n)}.
\]

Ta dùng kết quả này như một dạng có kiểm soát sai số của công thức Stirling. Nó cho biết không chỉ tỉ số tiến tới `1`, mà còn tỉ số nằm trong khoảng nào ở từng `n`.

Viết tương đương:

\[
n!=A_ne^{r_n},
\qquad
\frac1{12n+1}<r_n<\frac1{12n}.
\]

### Xấp xỉ cơ bản luôn thấp hơn giá trị thật

Do \(r_n>0\):

\[
A_n<n!\qquad(n\ge1).
\]

Vì thế công thức cơ bản cho một giá trị thấp hơn giai thừa thật. Đây là tính chất của dạng xấp xỉ cụ thể này; không nên suy rộng rằng mọi công thức xấp xỉ đều lệch cùng một phía.

### Sai số tương đối so với giá trị thật

Định nghĩa:

\[
\delta_n=\frac{n!-A_n}{n!}.
\]

Từ \(n!=A_ne^{r_n}\):

\[
\delta_n=1-e^{-r_n}.
\]

Dùng \(1-e^{-x}<x\) với \(x>0\), suy ra:

\[
0<\delta_n<\frac1{12n}.
\]

Một số mức bảo đảm:

| \(n\) | Cận trên cho sai số tương đối của \(A_n\) |
|---:|---:|
| 1 | nhỏ hơn 8,334% |
| 5 | nhỏ hơn 1,667% |
| 10 | nhỏ hơn 0,834% |
| 100 | nhỏ hơn 0,084% |
| 1 000 | nhỏ hơn 0,009% |

Các tỷ lệ trong bảng là cận bảo đảm đã làm tròn lên, không phải sai số thực tế được đo. Khi cần một dung sai cho trước, nên dùng trực tiếp bất đẳng thức thay vì các tỷ lệ đã làm tròn.

Ví dụ, muốn bảo đảm \(\delta_n<0{,}001\), tức `0,1%`, chỉ cần:

\[
\frac1{12n}\le0{,}001,
\]

nên \(n\ge84\) là đủ. Đây là điều kiện đủ, không khẳng định `84` là ngưỡng nhỏ nhất có thể.

### Sai số tương đối nhỏ không có nghĩa sai số tuyệt đối nhỏ

Ta có:

\[
|n!-A_n|=\delta_n\,n!.
\]

Vì \(n!\) rất lớn, sai số tuyệt đối vẫn có thể lớn dù sai số tương đối rất nhỏ. Do đó không được mặc nhiên làm tròn \(A_n\) để thu được đúng số nguyên \(n!\).

## 5. Ví dụ với 10!

Ta biết:

\[
10!=3\,628\,800.
\]

Công thức Stirling cơ bản cho:

\[
A_{10}=\sqrt{20\pi}\left(\frac{10}{e}\right)^{10}
\approx3\,598\,695{,}62.
\]

Sai số tuyệt đối khoảng:

\[
30\,104{,}38,
\]

còn sai số tương đối khoảng `0,83%`.

Ví dụ này cho thấy công thức có thể rất hữu ích để ước lượng quy mô nhưng chưa đủ nếu yêu cầu kết quả nguyên chính xác. Nếu cần đếm đúng số hoán vị của `10` phần tử, ta dùng phép tính giai thừa chính xác; nếu cần nhận biết quy mô tăng trưởng khi `n` lớn, Stirling thường phù hợp hơn.

## 6. Dạng logarit thường hữu ích hơn dạng trực tiếp

Từ công thức có sai số:

\[
\ln(n!)
=n\ln n-n+\frac12\ln(2\pi n)+r_n,
\]

trong đó:

\[
\frac1{12n+1}<r_n<\frac1{12n}.
\]

Đặt:

\[
L_n=n\ln n-n+\frac12\ln(2\pi n).
\]

Ta có:

\[
L_n+\frac1{12n+1}
<\ln(n!)
<L_n+\frac1{12n}.
\]

Dạng logarit giúp:

- Tránh tạo trực tiếp một số cực lớn.
- So sánh các giai thừa bằng cách so sánh logarit.
- Chuyển tích và thương thành tổng và hiệu.
- Ước lượng số bit hoặc số chữ số cần để biểu diễn kết quả.

### Đổi sang logarit cơ số 2 hoặc 10

Với cơ số cố định \(b>1\):

\[
\log_b(n!)
=n\log_b n-n\log_b e
+\frac12\log_b(2\pi n)
+\frac{r_n}{\ln b}.
\]

Cần giữ hệ số đổi cơ số ở cả phần sai số. Sai số trong logarit tự nhiên và sai số trong logarit cơ số `10` không phải cùng một giá trị số.

## 7. Ước lượng số chữ số của n!

Với một số nguyên dương `M`, số chữ số thập phân là:

\[
D(M)=\lfloor\log_{10}M\rfloor+1.
\]

Do đó số chữ số của \(n!\):

\[
D(n!)=\lfloor\log_{10}(n!)\rfloor+1.
\]

Dùng Stirling, đặt:

\[
B_n=n\log_{10}n-n\log_{10}e
+\frac12\log_{10}(2\pi n).
\]

Khi đó:

\[
B_n+\frac1{(12n+1)\ln10}
<\log_{10}(n!)
<B_n+\frac1{12n\ln10}.
\]

### Phải kiểm tra khoảng có vượt qua số nguyên không

Không thể luôn lấy \(\lfloor B_n\rfloor+1\) rồi khẳng định đó là kết quả chính xác. Phép lấy phần nguyên nhạy với việc sai số đẩy giá trị qua một số nguyên.

Nếu hai đầu của khoảng bảo đảm nằm trong cùng một khoảng \([k,k+1)\), thì \(\log_{10}(n!)\) cũng nằm trong khoảng đó và số chữ số chắc chắn là \(k+1\).

Nếu khoảng cắt qua một số nguyên, cần tính chính xác hơn hoặc dùng phương pháp khác.

Với \(n=1000\), công thức cơ bản cho:

\[
B_{1000}\approx2567{,}604608.
\]

Phần hiệu chỉnh trong logarit cơ số `10` nhỏ hơn khoảng \(0{,}0000362\). Toàn bộ khoảng vẫn nằm giữa `2567` và `2568`, nên:

\[
D(1000!)=2568.
\]

Không cần tạo toàn bộ số nguyên có `2568` chữ số để biết độ dài biểu diễn của nó. Trong tính toán số thực thực tế, cần dành thêm khoảng đệm cho sai số làm tròn của các phép tính, ngoài sai số toán học của công thức.

## 8. Stirling cho biết n! tăng nhanh đến mức nào?

### Cận chặt tự nhiên của giai thừa

Từ công thức Stirling:

\[
n!=\Theta\left(\sqrt n\left(\frac ne\right)^n\right).
\]

Hệ số \(\sqrt{2\pi}\) được hấp thụ vào hằng số của ký hiệu \(\Theta\), nhưng \(\sqrt n\) thì không, vì nó phụ thuộc vào `n` và tăng không bị chặn.

Vì vậy:

\[
n!\ne\Theta\left(\left(\frac ne\right)^n\right).
\]

Thật vậy:

\[
\frac{n!}{(n/e)^n}\sim\sqrt{2\pi n}\longrightarrow\infty.
\]

### Logarit của giai thừa có bậc n log n

Từ dạng logarit:

\[
\ln(n!)=n\ln n-n+O(\ln n),
\]

suy ra:

\[
\ln(n!)=\Theta(n\ln n).
\]

Do đổi cơ số chỉ nhân với một hằng số:

\[
\log_2(n!)=\Theta(n\log_2 n).
\]

Cách viết tương ứng cho giai thừa là:

\[
n!=2^{\Theta(n\log_2 n)}.
\]

Ký hiệu này không đồng nghĩa với:

\[
n!=\Theta\left(2^{n\log_2 n}\right)=\Theta(n^n).
\]

Thực tế, Stirling cho:

\[
\frac{n!}{n^n}\sim\sqrt{2\pi n}\,e^{-n}\longrightarrow0,
\]

nên \(n!\) không cùng bậc với \(n^n\).

Việc lược bỏ một số hạng trong số mũ có thể tạo ra một hệ số nhân tăng hoặc giảm theo hàm mũ ở biểu thức ban đầu. Cần đặc biệt cẩn thận khi chuyển từ logarit trở lại hàm mũ.

### Nhanh hơn mọi hàm mũ có cơ số cố định

Với mỗi hằng số cố định \(a>1\), ta có:

\[
\frac{n!}{a^n}
\sim\sqrt{2\pi n}\left(\frac{n}{ae}\right)^n
\longrightarrow\infty.
\]

Vì \(n/(ae)\) cuối cùng lớn hơn một hằng số lớn hơn `1`, giai thừa vượt qua mọi \(a^n\) với cơ số cố định.

Điều này giải thích vì sao duyệt mọi hoán vị trở nên không khả thi rất nhanh. Dù vậy, cần biết thuật toán thật sự làm bao nhiêu công việc trên mỗi hoán vị trước khi kết luận chi phí đầy đủ.

## 9. Ứng dụng: hệ số nhị thức trung tâm

Hệ số nhị thức:

\[
\binom{2n}{n}=\frac{(2n)!}{(n!)^2}
\]

đếm số cách chọn `n` phần tử từ `2n` phần tử.

Thay các giai thừa bằng dạng tương đương Stirling:

\[
\binom{2n}{n}
\sim
\frac{\sqrt{4\pi n}(2n/e)^{2n}}
{2\pi n\,(n/e)^{2n}}.
\]

Rút gọn phần lũy thừa:

\[
\frac{(2n/e)^{2n}}{(n/e)^{2n}}=2^{2n}=4^n.
\]

Rút gọn phần căn và hệ số:

\[
\frac{\sqrt{4\pi n}}{2\pi n}
=\frac1{\sqrt{\pi n}}.
\]

Do đó:

\[
\boxed{
\binom{2n}{n}\sim\frac{4^n}{\sqrt{\pi n}}
}.
\]

Suy ra:

\[
\binom{2n}{n}=\Theta\left(\frac{4^n}{\sqrt n}\right).
\]

Không được bỏ \(\sqrt n\) ở mẫu nếu mục tiêu là một cận chặt. Với số lượng hữu hạn các thừa số như trong ví dụ này, các tỉ số xấp xỉ đều tiến về `1`, nên việc nhân và chia các tương đương là hợp lệ.

## 10. Ứng dụng: lượng thông tin để phân biệt hoán vị

Nếu cần phân biệt \(n!\) khả năng khác nhau bằng chuỗi bit có cùng độ dài, số bit tối thiểu `b` phải thỏa mãn:

\[
2^b\ge n!.
\]

Do đó:

\[
b\ge\lceil\log_2(n!)\rceil.
\]

Stirling cho:

\[
\log_2(n!)
=n\log_2 n-n\log_2 e
+\frac12\log_2(2\pi n)+O(1/n).
\]

Vì vậy số bit cần thiết có bậc \(n\log n\).

Một lập luận tương tự xuất hiện khi phân tích cây quyết định nhị phân: cây có độ sâu `h` có nhiều nhất \(2^h\) lá. Nếu mỗi thứ tự đầu vào khác nhau cần được phân biệt trong một mô hình sắp xếp bằng so sánh với các khóa phân biệt, số lá cần ít nhất \(n!\), dẫn đến cận dưới bậc \(n\log n\) cho số so sánh trong trường hợp xấu nhất.

Kết luận này phụ thuộc mô hình dùng phép so sánh và yêu cầu phân biệt các thứ tự. Nó không phải khẳng định rằng mọi thuật toán sắp xếp trong mọi mô hình đều chịu cùng cận dưới.

## 11. Gợi ý cài đặt bằng logarit

Để ước lượng logarit của giai thừa, có thể dùng dạng sau:

```java
public final class StirlingEstimate {
    static double logFactorialApprox(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }
        if (n == 0) {
            return 0.0; // log(0!) = log(1) = 0
        }

        double x = n;
        return x * Math.log(x) - x
                + 0.5 * Math.log(2.0 * Math.PI * x);
    }

    static double logFactorialRemainderUpperBound(int n) {
        if (n < 1) {
            throw new IllegalArgumentException("n must be positive");
        }
        return 1.0 / (12.0 * n);
    }
}
```

Hàm thứ nhất trả về logarit tự nhiên xấp xỉ, không trả về \(n!\). Với `n ≥ 1`, sai số toán học do bỏ phần dư nhỏ hơn giá trị mà hàm thứ hai biểu diễn trong số học thực chính xác.

Các phép tính `double` còn có sai số làm tròn riêng. Vì vậy cận toán học trên không tự động trở thành một chứng nhận khoảng số học nghiêm ngặt cho mọi kết quả máy tính. Nếu cần bảo đảm việc lấy phần nguyên, hãy dùng tính toán có kiểm soát sai số hoặc phương pháp chính xác phù hợp.

### Chọn công cụ theo mục tiêu

| Mục tiêu | Cách tiếp cận phù hợp |
|---|---|
| Cần chính xác toàn bộ giá trị nguyên \(n!\) | Tính tích với số nguyên đủ lớn, chẳng hạn `BigInteger` |
| Cần so sánh độ lớn hoặc tránh tràn | Làm việc với logarit |
| Cần phân tích tăng trưởng | Dùng Stirling và ký hiệu tiệm cận |
| Cần số chữ số chính xác | Dùng khoảng sai số, kiểm tra ranh giới số nguyên |
| Cần xác suất có các giai thừa lớn | Chuyển sang logarit, đồng thời xem xét sai số và sự triệt tiêu |

Nếu tính một hiệu giữa các logarit rất lớn để thu được một kết quả nhỏ, sai số làm tròn tương đối của kết quả có thể tăng. Chuyển sang logarit tránh tràn không có nghĩa mọi vấn đề số học đều biến mất.

## 12. Những lỗi thường gặp

### Áp dụng công thức trực tiếp ở n = 0

Biểu thức \((n/e)^n\) và dạng logarit có vấn đề nếu thay `n = 0` mà không có quy ước bổ sung. Định lý và cận sai số trong bài được phát biểu cho \(n\ge1\). Xử lý riêng \(0!=1\).

### Nhầm xấp xỉ với giá trị nguyên chính xác

Công thức cơ bản không đủ để làm tròn ra đúng giai thừa ở mọi `n`. Sai số tương đối nhỏ vẫn có thể tương ứng sai số tuyệt đối rất lớn.

### Bỏ hệ số căn khi kết luận Θ

Hệ số \(\sqrt{2\pi}\) là hằng số, còn \(\sqrt n\) không phải hằng số. Chỉ phần thứ nhất được bỏ khỏi cận chặt mà không thay đổi lớp tăng trưởng.

### Nhầm logarit tự nhiên với logarit cơ số 10

Biểu thức \(n\ln n-n\) dùng logarit tự nhiên. Khi đổi sang cơ số `10`, số hạng \(-n\) phải trở thành \(-n\log_{10}e\), không giữ nguyên một cách máy móc.

### Nhân nhiều xấp xỉ mà không xét sai số tích lũy

Tương đương tiệm cận của từng thừa số cho phép xử lý một số lượng hữu hạn thừa số theo quy tắc thông thường. Nếu số thừa số cũng tăng theo `n`, các sai số nhỏ có thể tích lũy và cần được phân tích riêng.

## 13. Bài tập tự luyện

### Bài 1: đọc đúng công thức

Giải thích vì sao:

\[
n!=\Theta\left(\sqrt n(n/e)^n\right)
\]

đúng, nhưng:

\[
n!=\Theta\left((n/e)^n\right)
\]

không đúng.

**Gợi ý:** xét tỉ số với \((n/e)^n\).

### Bài 2: chọn n theo dung sai

Dùng cận \(\delta_n<1/(12n)\) để tìm một điều kiện đủ cho sai số tương đối nhỏ hơn `0,01%`.

**Gợi ý:** đổi `0,01%` thành \(10^{-4}\), rồi giải bất đẳng thức đối với `n`.

### Bài 3: phân biệt sai số tuyệt đối và tương đối

Một ước lượng có sai số tương đối \(10^{-6}\) cho một số cỡ \(10^{100}\). Sai số tuyệt đối có thể có quy mô bao nhiêu? Vì sao không thể chỉ dựa vào sai số tương đối để làm tròn ra đúng số nguyên?

### Bài 4: số bit của giai thừa

Từ Stirling, viết xấp xỉ cho \(\log_2(n!)\), rồi giải thích vì sao đại lượng này có bậc \(n\log n\).

### Bài 5: rút gọn biểu thức tổ hợp

Dùng Stirling để tìm tương đương tiệm cận của:

\[
\frac{(2n)!}{(n!)^2}.
\]

Hãy giữ đầy đủ hệ số căn trước khi rút gọn. So sánh kết luận của bạn với một cận trên đơn giản \(4^n\).

## 14. Điều cần nắm vững

Stirling cho tương đương:

\[
n!\sim\sqrt{2\pi n}(n/e)^n,
\]

với sai số tương đối tiến về `0`. Dạng logarit cho phép làm việc với các giai thừa rất lớn mà không phải tạo trực tiếp giá trị của chúng.

Khi áp dụng, hãy chọn rõ mục tiêu: giá trị chính xác, xấp xỉ số, số chữ số hay bậc tăng trưởng. Giữ những thừa số phụ thuộc vào `n` khi cần cận chặt, và dùng cận sai số nếu kết quả phải quyết định một phép làm tròn hoặc một ranh giới nguyên.