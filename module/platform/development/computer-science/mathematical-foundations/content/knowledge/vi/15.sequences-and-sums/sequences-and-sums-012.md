# Kiểm tra công thức bằng trường hợp biên và quy nạp

Một công thức cho dãy hoặc tổng thường được dùng để thay một phép tính dài bằng một biểu thức ngắn. Ví dụ, thay vì cộng lần lượt `1 + 2 + ... + n`, chương trình có thể tính `n(n + 1)/2`. Để tin vào phép thay thế đó, ta cần biết công thức đúng trên miền nào, có xử lý đầu vào nhỏ nhất hay không và có tiếp tục đúng khi tăng kích thước bài toán hay không.

Bài học này kết hợp hai công cụ: **kiểm tra trường hợp biên** để phát hiện sai sót sớm và **quy nạp toán học** để chứng minh công thức đúng cho mọi chỉ số trong miền đã xác định. Đây là nền tảng để lập luận về tính đúng đắn của chương trình, đếm số thao tác và phân tích tăng trưởng thuật toán.

## 1. Một công thức cần được phát biểu đầy đủ

Xét khẳng định:

\[
1+2+\cdots+n=\frac{n(n+1)}2.
\]

Trước khi kiểm tra hay chứng minh, cần làm rõ ba điều:

1. **Đối tượng:** vế trái là tổng các số nguyên từ `1` đến `n`.
2. **Miền:** `n` là số nguyên không âm, tức \(n\in\mathbb N_0=\{0,1,2,\ldots\}\).
3. **Quy ước:** khi `n = 0`, tổng không có số hạng và bằng `0`.

Ta có thể viết rõ hơn bằng cách đặt:

\[
S_n=\sum_{k=1}^{n}k,\qquad n\in\mathbb N_0,
\]

và cần chứng minh mệnh đề:

\[
P(n):\quad S_n=\frac{n(n+1)}2.
\]

Khi đó:

\[
S_0=0,\qquad S_{n+1}=S_n+(n+1).
\]

Hai đẳng thức này đặc biệt hữu ích: đẳng thức đầu xác định điểm khởi đầu; đẳng thức sau mô tả cách tổng thay đổi khi thêm một số hạng.

### Miền xác định là một phần của kết luận

Một biểu thức có thể đúng về mặt biến đổi nhưng không được định nghĩa ở một điểm trong miền mong muốn. Chẳng hạn:

\[
\frac{n(n+1)}{2n}=\frac{n+1}{2}
\]

chỉ là phép rút gọn hợp lệ khi \(n\ne0\). Việc vế phải có giá trị tại `n = 0` không làm cho phân thức ban đầu trở nên xác định tại đó.

Vì vậy, với mỗi công thức dự đoán, hãy ghi lại điều kiện của chỉ số, mẫu số, căn, logarit hoặc các tham số khác trước khi thử số.

## 2. Kiểm tra trường hợp biên để tìm lỗi

Trường hợp biên là đầu vào nằm tại hoặc sát ranh giới của miền, nơi cách tính thường thay đổi. Với tổng hữu hạn và dãy số, những trường hợp thường đáng kiểm tra gồm:

| Trường hợp | Điều cần quan sát |
|---|---|
| Chỉ số nhỏ nhất | Tổng rỗng, phần tử đầu tiên, điều kiện khởi tạo |
| Một số hạng | Có bỏ sót hay đếm thừa phần tử đầu không? |
| Hai số hạng | Chỉ số cuối và số lượng số hạng có khớp không? |
| Giá trị làm mẫu số bằng `0` | Công thức có cần tách trường hợp không? |
| Tham số bằng `0`, `1`, `-1` nếu thuộc miền | Có đổi dạng tổng, đổi dấu hoặc triệt tiêu không? |
| Đầu vào vượt miền | Có phải từ chối thay vì áp dụng công thức không? |

Không phải bài toán nào cũng có tất cả các biên này. Chỉ chọn những trường hợp phù hợp với miền và cấu trúc của công thức.

### Ví dụ: phát hiện nhầm tổng từ `1` đến `n`

Giả sử ta dự đoán:

\[
\sum_{k=1}^{n}k=\frac{n(n-1)}2.
\]

Thử một vài giá trị:

| \(n\) | Tổng thực tế | Công thức dự đoán |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 1 | 0 |
| 2 | 3 | 1 |

Chỉ riêng `n = 1` đã bác bỏ khẳng định. Biểu thức \(n(n-1)/2\) thực ra là tổng các số từ `0` đến `n - 1`, nên lỗi nằm ở cận chỉ số.

Một phản ví dụ hợp lệ đủ để bác bỏ mệnh đề dạng “với mọi `n`”. Ngược lại, một vài giá trị đúng chưa đủ để chứng minh mệnh đề đó.

### Kiểm tra số lượng số hạng

Nếu \(a\le b\), các số nguyên từ `a` đến `b` có:

\[
b-a+1
\]

phần tử. Dấu `+1` là nguồn lỗi phổ biến khi chuyển giữa toán học và vòng lặp.

Ví dụ:

\[
\sum_{k=0}^{n}1=n+1,\qquad
\sum_{k=0}^{n-1}1=n\quad(n\ge0).
\]

Ở công thức thứ hai, trường hợp `n = 0` được hiểu là tổng rỗng. Kiểm tra `n = 0` và `n = 1` giúp phân biệt rõ hai kiểu cận.

## 3. Vì sao thử nhiều giá trị vẫn chưa phải chứng minh?

Xét tổng `n` số lẻ đầu tiên:

\[
O_n=\sum_{k=1}^{n}(2k-1).
\]

Ta dự đoán \(O_n=n^2\). Với `n = 0, 1, 2`, kết quả lần lượt là `0, 1, 4`.

Nhưng biểu thức khác:

\[
F(n)=n^2+n(n-1)(n-2)
\]

cũng cho đúng ba kết quả đó, bởi phần thêm vào bằng `0` tại `0`, `1`, `2`. Đến `n = 3`:

\[
O_3=1+3+5=9,\qquad F(3)=9+3\cdot2\cdot1=15.
\]

Đúng trên một tập hữu hạn đầu vào không bảo đảm đúng trên toàn bộ tập số tự nhiên. Với bất kỳ tập hữu hạn chỉ số đã thử, ta đều có thể tạo một phần hiệu chỉnh bằng `0` tại tất cả các chỉ số ấy nhưng khác `0` ở nơi khác.

Kiểm tra và chứng minh vì thế có vai trò khác nhau:

- **Kiểm tra** cung cấp phản ví dụ, phát hiện lỗi chỉ số và giúp hình thành dự đoán.
- **Chứng minh** giải thích vì sao không tồn tại phản ví dụ trong toàn bộ miền được phát biểu.

Trong lập trình, kiểm thử công thức ở nhiều đầu vào vẫn có ích, đặc biệt để phát hiện lỗi cài đặt. Nó không thay thế chứng minh tổng quát trên miền vô hạn.

## 4. Cấu trúc một chứng minh quy nạp

Giả sử cần chứng minh \(P(n)\) đúng với mọi số nguyên \(n\ge n_0\).

### Bước 1: trường hợp cơ sở

Chứng minh trực tiếp \(P(n_0)\). Điểm khởi đầu phải là giá trị nhỏ nhất trong miền đã phát biểu.

Nếu khẳng định nói về mọi \(n\ge0\) mà chỉ kiểm tra `n = 1`, ta chưa chứng minh trường hợp `n = 0`.

### Bước 2: giả thiết quy nạp

Lấy một số nguyên \(n\ge n_0\) tùy ý và **giả sử** \(P(n)\) đúng. Đây là giả thiết tạm thời để chứng minh một mệnh đề kéo theo, không phải kết luận rằng công thức đã đúng với mọi `n`.

### Bước 3: bước quy nạp

Dùng giả thiết \(P(n)\), định nghĩa đối tượng và các phép biến đổi hợp lệ để chứng minh \(P(n+1)\).

Điều cần thiết là:

\[
\forall n\ge n_0,\qquad P(n)\Rightarrow P(n+1).
\]

### Bước 4: kết luận

Từ trường hợp cơ sở và bước quy nạp, suy ra \(P(n)\) đúng với mọi số nguyên \(n\ge n_0\).

Có thể hình dung chuỗi suy luận:

\[
P(n_0)\Rightarrow P(n_0+1)\Rightarrow P(n_0+2)\Rightarrow\cdots
\]

Một bước quy nạp đúng nhưng thiếu điểm xuất phát không khởi động được chuỗi này. Một trường hợp cơ sở đúng nhưng thiếu bước quy nạp cũng không bảo đảm chuỗi tiếp tục.

## 5. Ví dụ đầy đủ: tổng các số nguyên liên tiếp

Cần chứng minh với mọi \(n\in\mathbb N_0\):

\[
\sum_{k=1}^{n}k=\frac{n(n+1)}2.
\]

### Kiểm tra biên

- `n = 0`: hai vế đều bằng `0`.
- `n = 1`: hai vế đều bằng `1`.
- `n = 2`: hai vế đều bằng `3`.

Các giá trị này giúp kiểm tra cận và điểm bắt đầu, nhưng phần chứng minh nằm ở bước quy nạp sau đây.

### Cơ sở

Với `n = 0`, tổng rỗng bằng `0` và:

\[
\frac{0(0+1)}2=0.
\]

Vậy \(P(0)\) đúng.

### Bước quy nạp

Giả sử với một \(n\ge0\) tùy ý:

\[
\sum_{k=1}^{n}k=\frac{n(n+1)}2.
\]

Ta có:

\[
\begin{aligned}
\sum_{k=1}^{n+1}k
&=\left(\sum_{k=1}^{n}k\right)+(n+1)\\
&=\frac{n(n+1)}2+(n+1)\\
&=\frac{n(n+1)+2(n+1)}2\\
&=\frac{(n+1)(n+2)}2.
\end{aligned}
\]

Dòng thứ nhất dùng định nghĩa tổng; dòng thứ hai dùng giả thiết quy nạp; các dòng còn lại là biến đổi đại số. Kết quả cuối chính là công thức cần có cho chỉ số `n + 1`.

Vậy công thức đúng với mọi \(n\in\mathbb N_0\).

### Vì sao không nên bắt đầu từ điều cần chứng minh?

Nếu viết ngay:

\[
\sum_{k=1}^{n+1}k=\frac{(n+1)(n+2)}2
\]

rồi biến đổi hai vế như thể đẳng thức đã đúng, bài làm có thể che giấu việc dùng chính kết luận làm tiền đề. Cách trình bày rõ ràng hơn là bắt đầu từ một vế đã được định nghĩa, thay bằng các biểu thức bằng nó và đi đến vế còn lại.

## 6. Biến tổng thành điều kiện về phần tăng thêm

Cho:

\[
S_n=\sum_{k=1}^{n}a_k,\qquad S_0=0.
\]

Một công thức dự đoán \(F(n)\) sẽ đúng cho mọi \(n\ge0\) nếu ta chứng minh được:

\[
F(0)=0
\]

và:

\[
F(n+1)-F(n)=a_{n+1}\qquad\text{với mọi }n\ge0.
\]

Thật vậy, nếu \(S_n=F(n)\), thì:

\[
S_{n+1}=S_n+a_{n+1}
=F(n)+\bigl(F(n+1)-F(n)\bigr)=F(n+1).
\]

Đây chính là chứng minh quy nạp dưới dạng kiểm tra “cùng giá trị đầu và cùng mức tăng”. Nó cũng giải thích cách bác bỏ nhanh một công thức đoán sai: nếu phần tăng của công thức không khớp số hạng mới, công thức không thể đúng với mọi chỉ số.

### Ví dụ: tổng các số lẻ

Với \(a_k=2k-1\), chọn \(F(n)=n^2\). Ta có:

\[
F(0)=0,
\]

và:

\[
F(n+1)-F(n)=(n+1)^2-n^2=2n+1=a_{n+1}.
\]

Do đó:

\[
1+3+\cdots+(2n-1)=n^2
\]

với mọi \(n\ge0\), theo quy ước tổng rỗng khi `n = 0`.

### Ví dụ: tổng các bình phương

Dự đoán:

\[
\sum_{k=1}^{n}k^2=F(n),\qquad
F(n)=\frac{n(n+1)(2n+1)}6.
\]

Kiểm tra `n = 0` cho \(F(0)=0\). Phần tăng là:

\[
\begin{aligned}
F(n+1)-F(n)
&=\frac{(n+1)(n+2)(2n+3)-n(n+1)(2n+1)}6\\
&=\frac{n+1}{6}\left((n+2)(2n+3)-n(2n+1)\right)\\
&=\frac{n+1}{6}(6n+6)\\
&=(n+1)^2.
\end{aligned}
\]

Đây đúng là số hạng cần thêm từ \(S_n\) sang \(S_{n+1}\), nên công thức được chứng minh.

Phương pháp này không nhất thiết chỉ ra cách tìm ra \(F(n)\). Nó cho một cách kiểm chứng chặt chẽ sau khi đã có dự đoán.

## 7. Tổng cấp số nhân: phải xử lý biên của tham số

Xét tổng có đúng `n` số hạng:

\[
G_n(q)=1+q+q^2+\cdots+q^{n-1}\qquad(n\ge1),
\]

và đặt \(G_0(q)=0\).

Trước hết giả sử \(q\ne0\), để các lũy thừa dùng trong chứng minh, kể cả khi `n = 0`, đều được hiểu theo định nghĩa thông thường. Với \(q\ne1\), công thức dự đoán là:

\[
G_n(q)=\frac{q^n-1}{q-1}.
\]

### Kiểm tra chỉ số và tham số

- `n = 0`: \((q^0-1)/(q-1)=0\), khớp tổng rỗng.
- `n = 1`: \((q-1)/(q-1)=1\), khớp một số hạng đầu tiên.
- `q = 1`: phân thức không xác định; tổng thực tế bằng `n`.
- `q = -1`: tổng luân phiên `1, -1, 1, -1, ...`; kết quả bằng `0` khi `n` chẵn và `1` khi `n` lẻ, khớp công thức.

### Chứng minh khi \(q\ne0,1\)

Cơ sở `n = 0` đã đúng. Giả sử công thức đúng với `n`. Do số hạng mới là \(q^n\):

\[
\begin{aligned}
G_{n+1}(q)
&=G_n(q)+q^n\\
&=\frac{q^n-1}{q-1}+q^n\\
&=\frac{q^n-1+q^n(q-1)}{q-1}\\
&=\frac{q^{n+1}-1}{q-1}.
\end{aligned}
\]

Mọi phép chia đều hợp lệ vì đã giả sử \(q\ne1\).

### Tách hai trường hợp còn lại

Khi `q = 1`, mọi số hạng đều bằng `1`, nên \(G_n(1)=n\), kể cả `n = 0`.

Khi `q = 0`, hiểu tổng trực tiếp là \(G_0(0)=0\), còn với \(n\ge1\), số hạng đầu bằng `1` và các số hạng còn lại bằng `0`, nên \(G_n(0)=1\). Cách tách này không cần dùng biểu thức \(0^0\).

Bài học quan trọng là công thức tổng quát thường cần đi kèm những nhánh riêng. Không được thay `q = 1` vào một phân thức có mẫu `q - 1` rồi coi kết quả là một giá trị xác định.

## 8. Chuyển lập luận sang kiểm tra chương trình

Giả sử chương trình có hai cách tính tổng từ `1` đến `n`: cộng trực tiếp và dùng công thức. Ta có thể đối chiếu chúng trên các đầu vào đại diện.

```java
public final class SumCheck {
    static long sumByLoop(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }

        long total = 0;
        for (long k = 1; k <= n; k++) {
            total += k;
        }
        return total;
    }

    static long sumByFormula(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }

        return (long) n * (n + 1L) / 2;
    }

    public static void main(String[] args) {
        int[] samples = {0, 1, 2, 3, 10, 100, 1_000};

        for (int n : samples) {
            long expected = sumByLoop(n);
            long actual = sumByFormula(n);
            if (expected != actual) {
                throw new AssertionError("Mismatch at n = " + n);
            }
        }

        long largest = sumByFormula(Integer.MAX_VALUE);
        if (largest != 2_305_843_008_139_952_128L) {
            throw new AssertionError("Mismatch at int upper bound");
        }

        System.out.println("All selected checks passed");
    }
}
```

Các kiểm tra nhỏ giúp phát hiện sai cận hoặc sai công thức. Kiểm tra riêng đầu vào lớn nhất giúp quan sát giới hạn kiểu dữ liệu mà không phải chạy hơn hai tỷ lượt cộng.

### Chứng minh toán học và giới hạn máy tính

Công thức đúng trên số nguyên toán học chưa bảo đảm mọi cách viết biểu thức đều cho kết quả đúng trên máy.

Ví dụ, trong Java:

```java
return n * (n + 1) / 2;
```

thực hiện các phép tính trên `int` nếu `n` là `int`. Tích hoặc phép cộng `n + 1` có thể tràn trước khi kết quả được trả về hay gán vào biến `long`.

Trong phiên bản đã dùng:

```java
return (long) n * (n + 1L) / 2;
```

các phép cộng và nhân được thực hiện bằng `long`. Với mọi `int n` không âm, tích trung gian không vượt quá:

\[
(2^{31}-1)\cdot2^{31}=2^{62}-2^{31}<2^{63}-1,
\]

nên nằm trong miền của `long`. Đây là lý do cụ thể để bản cài đặt này dùng được trên toàn bộ miền đầu vào đã công bố.

Nếu đổi đầu vào thành `long`, lập luận trên không còn đủ: phép nhân có thể tràn. Khi đó cần giới hạn miền, kiểm tra tràn hoặc dùng số nguyên tùy ý như `BigInteger`.

### Bất biến vòng lặp là một dạng quy nạp

Ở đầu mỗi lượt lặp với biến `k`, có thể phát biểu:

\[
\texttt{total}=\sum_{i=1}^{k-1}i.
\]

- Trước lượt đầu, `k = 1`, `total = 0`: bất biến đúng nhờ tổng rỗng.
- Sau khi cộng `k`, ta có tổng từ `1` đến `k`; khi tăng `k`, bất biến tiếp tục đúng cho lượt kế tiếp.
- Khi kết thúc, `k = n + 1`, nên `total` bằng tổng từ `1` đến `n`.

Với `n = 0`, vòng lặp không chạy; trạng thái ban đầu đồng thời là trạng thái kết thúc, và kết quả vẫn đúng. Trường hợp biên này cho thấy vì sao khởi tạo biến là một phần của chứng minh tính đúng đắn.

## 9. Những lỗi lập luận thường gặp

### Chỉ có trường hợp cơ sở

“Công thức đúng với `n = 1`, nên đúng với mọi `n`” thiếu hoàn toàn bước chuyển từ `n` sang `n + 1`.

### Chỉ có bước quy nạp

Một mệnh đề sai vẫn có thể thỏa mãn một quan hệ kéo theo nếu không có trường hợp cơ sở đúng để bắt đầu. Ví dụ, với \(P(n): n=n+1\), từ giả thiết sai đó cộng thêm `1` hai vế sẽ được \(P(n+1)\). Điều này không chứng minh bất kỳ \(P(n)\) nào đúng.

### Giả sử luôn điều cần chứng minh

Trong bước quy nạp, giả thiết được phép dùng là \(P(n)\), không phải \(P(n+1)\). Với tổng, nên tách riêng số hạng cuối rồi mới áp dụng giả thiết cho phần có `n` số hạng.

### Bước nhảy không bao phủ toàn miền

Nếu chỉ chứng minh \(P(n)\Rightarrow P(n+2)\) và cơ sở \(P(0)\), ta mới đi được qua các chỉ số chẵn. Muốn bao phủ mọi số nguyên không âm bằng bước nhảy `2`, cần thêm một cơ sở cho lớp chỉ số lẻ, chẳng hạn \(P(1)\).

### Chia cho một biểu thức có thể bằng `0`

Nếu bước quy nạp chia cho `n`, nó có thể không hợp lệ tại `n = 0`. Cần biến đổi theo cách khác hoặc xử lý riêng đoạn đầu và phát biểu rõ miền áp dụng của bước chuyển.

### Nhầm chỉ số cuối với số lượng số hạng

Tổng từ `0` đến `n` có `n + 1` số hạng. Tổng từ `1` đến `n` có `n` số hạng. Với cấp số nhân, tổng `n` số hạng bắt đầu từ \(q^0\) kết thúc ở \(q^{n-1}\), còn thêm \(q^n\) thì đã có `n + 1` số hạng.

### Dùng một kiểm tra số thực như đẳng thức chính xác

Nếu chương trình dùng số thực dấu phẩy động, làm tròn có thể khiến hai cách tính một tổng cho kết quả hơi khác nhau. Khi đó phép so sánh cần phù hợp với sai số và mục tiêu bài toán. Điều này khác với việc chứng minh một đẳng thức chính xác trên số nguyên hoặc số thực toán học.

## 10. Quy trình áp dụng cho một công thức mới

1. **Viết phát biểu:** xác định tổng hoặc dãy, miền chỉ số, tham số và quy ước tổng rỗng.
2. **Thử biên:** giá trị nhỏ nhất, một vài chỉ số kế tiếp và các tham số làm thay đổi dạng biểu thức.
3. **Dừng nếu có phản ví dụ:** tìm nguyên nhân ở công thức, cận tổng hoặc miền phát biểu trước khi tiếp tục chứng minh.
4. **Tìm quan hệ chuyển:** với tổng thường là \(S_{n+1}=S_n+a_{n+1}\); với dãy có thể là truy hồi đã cho.
5. **Chứng minh cơ sở và bước quy nạp:** kiểm tra từng phép biến đổi hợp lệ trong toàn bộ miền của bước chuyển.
6. **Kết luận đúng phạm vi:** nêu rõ mọi \(n\ge n_0\) và các điều kiện tham số đã dùng.
7. **Nếu cài đặt:** đối chiếu thêm kiểu dữ liệu, tràn số, sai số và quy tắc xử lý đầu vào ngoài miền.

Quy trình này giúp tách một dự đoán có vẻ hợp lý thành những nghĩa vụ cụ thể có thể kiểm tra và chứng minh.

## 11. Bài tập tự luyện

### Bài 1: sửa cận tổng

Một bạn viết:

\[
\sum_{k=0}^{n}k=\frac{n(n-1)}2,\qquad n\ge0.
\]

Hãy tìm phản ví dụ nhỏ nhất và sửa vế phải.

**Gợi ý:** kiểm tra `n = 0`, rồi `n = 1`. Cận dưới `0` không thêm giá trị vào tổng; cận trên vẫn là `n`.

### Bài 2: chứng minh qua phần tăng

Chứng minh:

\[
\sum_{k=1}^{n}(3k-1)=\frac{n(3n+1)}2,
\qquad n\ge0.
\]

**Gợi ý:** kiểm tra \(F(0)=0\), sau đó xác minh \(F(n+1)-F(n)=3n+2\).

### Bài 3: phát hiện bước quy nạp thiếu lớp chỉ số

Một chứng minh có cơ sở \(P(2)\) và bước \(P(n)\Rightarrow P(n+2)\) với mọi \(n\ge2\). Nó đã chứng minh được những chỉ số nào? Muốn kết luận cho mọi \(n\ge2\), cần bổ sung điều gì?

**Gợi ý:** viết chuỗi bắt đầu từ `2` và quan sát các số nguyên không xuất hiện trong chuỗi đó.

### Bài 4: kiểm tra giới hạn cài đặt

Với hàm tính \(n(n+1)/2\) trả về `long` nhưng thực hiện `n * (n + 1)` bằng `int`, vì sao chỉ kiểm tra `n = 0, 1, 2` không phát hiện được lỗi? Hãy giải thích vai trò khác nhau của kiểm tra biên toán học và biên kiểu dữ liệu.

## 12. Điều cần nắm vững

Kiểm tra trường hợp biên giúp phát hiện nhanh công thức sai, miền thiếu và lỗi cận. Quy nạp biến giá trị khởi đầu cùng quy luật chuyển thành một chứng minh bao phủ mọi chỉ số trong miền.

Với tổng hữu hạn, một cách làm đặc biệt hiệu quả là kiểm tra công thức có cùng giá trị đầu và cùng phần tăng với tổng hay không. Khi chuyển sang chương trình, cần tiếp tục chứng minh biểu diễn và phép tính của máy phù hợp với những điều kiện toán học đã dùng.