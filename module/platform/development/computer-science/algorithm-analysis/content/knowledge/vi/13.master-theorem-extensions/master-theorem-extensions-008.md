# Thừa số logarit và các phiên bản mở rộng của Master

Định lý Master giúp giải nhanh nhiều truy hồi chia để trị có dạng `T(n) = aT(n/b) + f(n)`. Tuy nhiên, khi chi phí ở mỗi lời gọi có thêm thừa số logarit, chẳng hạn `n log n` hoặc `n log² n`, ta cần đọc đúng mối quan hệ giữa số mũ đa thức và số mũ logarit. Trong trường hợp cân bằng, mỗi mức của cây đệ quy có thể đóng góp một lượng công việc gần như nhau; số mức tăng theo `log n`, vì vậy tổng chi phí có thêm một thừa số logarit.

> Các phiên bản mở rộng còn xử lý những trường hợp biên như `n/log n`, hoặc truy hồi có các bài toán con không cùng kích thước. Bài này trình bày Master theorem cơ bản, phiên bản có thừa số logarit, cách suy ra kết quả bằng cây đệ quy, điều kiện chính quy ở trường hợp chi phí lớn hơn, và công thức Akra–Bazzi cho phép chia không đều.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, các truy hồi này mô tả tổng thời gian của thuật toán đệ quy. Ta cần xác định đúng số bài toán con, kích thước từng bài toán và chi phí cục bộ trước khi áp dụng định lý. Một kết luận chỉ đúng khi các giả định của định lý tương ứng được thỏa mãn.

## 1. Nhắc lại định lý Master cơ bản

Xét truy hồi chia để trị:

\[
T(n)=aT\left(\frac{n}{b}\right)+f(n),
\]

trong đó `a ≥ 1` là số lời gọi con, `b > 1` là hệ số thu nhỏ kích thước, và `f(n)` là chi phí cục bộ của một lời gọi ngoài thời gian xử lý các lời gọi con. Giả sử trường hợp cơ sở có chi phí hằng số, kích thước được chia đều (có thể bỏ qua làm tròn trong phân tích tiệm cận), và `f(n)` không âm từ một ngưỡng đủ lớn.

Đặt:

\[
p=\log_b a,\qquad n^p=n^{\log_b a}.
\]

Đại lượng `n^p` là bậc tổng chi phí tại mức lá: cây có khoảng `a^{\log_b n}=n^p` lá, mỗi lá có chi phí hằng số. Master theorem so sánh chi phí cục bộ `f(n)` với bậc nền này:

| Trường hợp | Điều kiện | Kết quả |
|---|---|---|
| 1. Chi phí cục bộ nhỏ hơn | `f(n)=O(n^{p-ε})` với `ε>0` | `T(n)=Θ(n^p)` |
| 2. Cân bằng | `f(n)=Θ(n^p)` | `T(n)=Θ(n^p log n)` |
| 3. Chi phí cục bộ lớn hơn | `f(n)=Ω(n^{p+ε})` với `ε>0`, đồng thời thỏa điều kiện chính quy | `T(n)=Θ(f(n))` |

Điều kiện chính quy ở trường hợp 3 thường được viết:

\[
a f(n/b) \le c f(n)
\]

với một hằng số `c < 1` và mọi `n` đủ lớn. Điều kiện này bảo đảm tổng chi phí ở các mức thấp hơn giảm đủ nhanh khi đi xuống cây, để chi phí tại gốc chi phối.

## 2. Vì sao thừa số logarit làm xuất hiện thêm một logarit?

Xét trường hợp cân bằng tổng quát:

\[
T(n)=aT(n/b)+\Theta(n^p\log^k n),
\qquad p=\log_b a,
\]

với `k ≥ 0`. Ở mức thứ `i`, cây có `a^i` nút; kích thước mỗi bài toán xấp xỉ `n/b^i`. Tổng chi phí cục bộ ở mức đó là:

\[
\begin{aligned}
W_i
&=a^i\left(\frac{n}{b^i}\right)^p
  \log^k\left(\frac{n}{b^i}\right)\\
&=n^p\log^k\left(\frac{n}{b^i}\right),
\end{aligned}
\]

vì `a=b^p`, nên `a^i/b^{ip}=1`. Mỗi mức có phần đa thức `n^p` giống nhau; thừa số logarit giảm dần theo độ sâu.

Cây có khoảng `L=log_b n` mức. Khi cộng chi phí của các mức, ta thu được tổng cùng bậc với:

\[
n^p\sum_{j=1}^{L}j^k.
\]

Với `k ≥ 0`, tổng lũy thừa thỏa `Σ j^k = Θ(L^{k+1})`. Vì `L=Θ(log n)`, suy ra:

\[
\boxed{T(n)=\Theta(n^p\log^{k+1}n).}
\]

Do đó, khi chi phí cục bộ ở đúng ngưỡng `n^p` và có thêm `log^k n`, tổng thời gian nhận thêm một thừa số logarit so với chi phí cục bộ.

## 3. Phiên bản Master có thừa số logarit

Với truy hồi:

\[
T(n)=aT(n/b)+\Theta(n^d\log^k n),
\]

đặt `p=log_b a`, `d` là số mũ đa thức và giả sử `k ≥ 0` là hằng số. Ta có ba trường hợp:

| So sánh số mũ | Kết quả | Lý do |
|---|---|---|
| `d < p` | `Θ(n^p)` | Các lá chi phối; chi phí cục bộ nhỏ hơn một mức đa thức cố định |
| `d = p` | `Θ(n^p log^{k+1} n)` | Mỗi mức có chi phí đa thức nền như nhau; cộng các thừa số logarit qua `Θ(log n)` mức |
| `d > p` | `Θ(n^d log^k n)` | Chi phí ở các mức trên chi phối, nếu điều kiện chính quy được thỏa mãn |

Ở trường hợp `d < p`, với mọi `k` cố định, thừa số `log^k n` vẫn nhỏ hơn một lũy thừa dương thích hợp của `n`, nên có thể chọn `ε>0` để áp dụng trường hợp 1. Ở trường hợp `d > p`, hàm `n^d log^k n` thường thỏa điều kiện chính quy vì tỷ lệ `a f(n/b)/f(n)` tiến đến `a/b^d < 1`.

Phiên bản này đặc biệt hữu ích cho thuật toán có bước xử lý tuyến tính kèm sắp xếp, quét hoặc hợp nhất dữ liệu ở mỗi mức.

## 4. Ví dụ áp dụng

### 4.1. Merge sort: `T(n)=2T(n/2)+Θ(n)`

Ở đây `a=2`, `b=2`, do đó `p=log₂2=1`. Chi phí cục bộ là `f(n)=Θ(n)=Θ(n^p log^0 n)`, tức `d=p=1`, `k=0`.

Theo trường hợp cân bằng:

\[
T(n)=\Theta(n\log n).
\]

### 4.2. Mỗi mức làm `n log n` công việc

Xét:

\[
T(n)=2T(n/2)+\Theta(n\log n).
\]

Ta vẫn có `p=1`, nhưng `f(n)=Θ(n^1 log^1 n)`, tức `d=p=1`, `k=1`. Vì vậy:

\[
\boxed{T(n)=\Theta(n\log^2 n).}
\]

### 4.3. Chi phí cục bộ có số mũ đa thức lớn hơn

Chọn đại diện `f(n)=n^2 log n` cho chi phí cục bộ và xét:

\[
T(n)=2T(n/2)+\Theta(n^2\log n).
\]

Ta có `p=1`, `d=2>1`. Điều kiện chính quy đúng vì:

\[
2f(n/2)=\frac{n^2}{2}\log(n/2)
\le \frac12 f(n)
\]

với một hằng số `c<1` khi `n` đủ lớn. Do đó:

\[
T(n)=\Theta(n^2\log n).
\]

### 4.4. Chi phí cục bộ nhỏ hơn mức lá

Xét:

\[
T(n)=2T(n/2)+\Theta(\sqrt n\log n).
\]

Vẫn có `p=1`, trong khi `d=1/2<1`. Vì `√n log n = O(n^{1-ε})` với một `ε>0` thích hợp, trường hợp 1 cho:

\[
T(n)=\Theta(n).
\]

Các ví dụ cho thấy chỉ nhìn thấy một thừa số `log n` chưa đủ để kết luận `Θ(n log n)`. Cần so sánh cả số mũ đa thức `d` với `p=log_b a`.

## 5. Trường hợp biên với lũy thừa logarit âm

Phiên bản thường dùng trong giáo trình giả sử `k ≥ 0`. Có thể mở rộng phân tích cây đệ quy cho mọi số mũ logarit thực cố định `k` trong truy hồi cân bằng:

\[
T(n)=aT(n/b)+\Theta(n^p\log^k n),
\qquad p=\log_b a.
\]

Ở mức `i`, chi phí xấp xỉ `n^p(\log(n/b^i))^k`. Khi cộng các mức, ta gặp tổng `n^p Σ j^k`. Với các giả định đều đặn và tổng chi phí tại các lá có bậc `Θ(n^p)`, ta có:

| Số mũ logarit | Dạng chi phí cục bộ | Tổng chi phí tiệm cận |
|---|---|---|
| `k > -1` | `Θ(n^p log^k n)` | `Θ(n^p log^{k+1} n)` |
| `k = -1` | `Θ(n^p/log n)` | `Θ(n^p log log n)` |
| `k < -1` | `Θ(n^p/log^{-k} n)` | `Θ(n^p)` |

Ví dụ quan trọng:

\[
T(n)=2T(n/2)+\Theta\left(\frac{n}{\log n}\right)
\]

có `p=1` và số mũ logarit `k=-1`, nên:

\[
T(n)=\Theta(n\log\log n).
\]

Trong khi đó:

\[
T(n)=2T(n/2)+\Theta\left(\frac{n}{\log^2 n}\right)
\]

có tổng chi phí các mức nội bộ bị chặn bởi `Θ(n)`; chi phí lá cũng là `Θ(n)`, do đó `T(n)=Θ(n)`.

Các biểu thức có `log n` ở mẫu cần được hiểu từ một ngưỡng `n` đủ lớn (hoặc dùng `log(n+1)` để tránh vấn đề tại kích thước nhỏ). Kết quả biên này không nên áp dụng máy móc khi chi phí dao động mạnh hoặc không thỏa giả định đều đặn.

## 6. Điều kiện chính quy ở trường hợp chi phí lớn hơn

Trong trường hợp `d>p`, không chỉ cần `f(n)` lớn hơn `n^p` theo một lũy thừa dương. Ta còn cần bảo đảm chi phí không giảm bất thường giữa các mức. Điều kiện chính quy:

\[
a f(n/b)\le c f(n),\qquad 0<c<1,
\]

đảm bảo tổng chi phí ở mỗi mức thấp hơn bị giảm theo một tỷ lệ cố định so với mức phía trên. Tổng các mức khi đó giống một cấp số nhân hội tụ, và chi phí gốc `f(n)` chi phối.

Với `f(n)=n^d log^k n` và `d>p`, tỷ số có dạng:

\[
\frac{a f(n/b)}{f(n)}
=\frac{a}{b^d}\left(\frac{\log(n/b)}{\log n}\right)^k
\longrightarrow \frac{a}{b^d}<1.
\]

Do đó điều kiện chính quy được thỏa mãn từ một ngưỡng đủ lớn. Với một hàm `f(n)` bất thường hoặc dao động, không thể bỏ qua bước kiểm tra này.

## 7. Khi các bài toán con có kích thước không đều: Akra–Bazzi

Master theorem cơ bản giả sử mỗi lời gọi con có kích thước `n/b`. Một số thuật toán chia dữ liệu thành các phần không đều, chẳng hạn `n/3` và `2n/3`. Khi đó, công thức Akra–Bazzi là một công cụ tổng quát hơn.

Một dạng truy hồi được xét là:

\[
T(x)=\sum_{i=1}^{k}a_iT(b_ix+h_i(x))+g(x),
\]

trong đó `aᵢ>0`, `0<bᵢ<1`; các sai lệch `hᵢ(x)` nhỏ so với `x` (một điều kiện thường dùng là `hᵢ(x)=O(x/\log^2 x)`), và `g(x)` đáp ứng các điều kiện chính quy cần thiết của định lý. Tìm số `p` thỏa:

\[
\sum_{i=1}^{k}a_i b_i^p=1.
\]

Khi các giả định của Akra–Bazzi được thỏa mãn, nghiệm có dạng:

\[
\boxed{T(x)=\Theta\left(x^p\left(1+
\int_1^x\frac{g(u)}{u^{p+1}}\,du\right)\right).}
\]

### Ví dụ: chia thành hai phần `n/3` và `2n/3`

Xét:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n).
\]

Ta có `a₁=a₂=1`, `b₁=1/3`, `b₂=2/3`. Phương trình xác định `p` là:

\[
\left(\frac13\right)^p+\left(\frac23\right)^p=1.
\]

`p=1` là nghiệm vì `1/3+2/3=1`. Với `g(u)=Θ(u)`, tích phân là:

\[
\int_1^n\frac{u}{u^2}\,du
=\int_1^n\frac1u\,du
=\Theta(\log n).
\]

Vậy:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Định lý này hữu ích khi tỷ lệ chia không đồng đều hoặc có nhiều kích thước con khác nhau. Cần kiểm tra các giả định về hệ số, tỷ lệ co và sai lệch kích thước trước khi sử dụng công thức; không phải mọi truy hồi bất kỳ đều thuộc dạng Akra–Bazzi.

## 8. Khi nào các định lý Master không áp dụng trực tiếp?

| Dạng truy hồi | Vấn đề | Hướng phân tích phù hợp |
|---|---|---|
| `T(n)=T(n-1)+f(n)` | Kích thước con giảm một đơn vị, không phải `n/b` | Khai triển tổng hoặc dùng phương pháp thế |
| `T(n)=T(n/3)+T(2n/3)+f(n)` | Các bài toán con không cùng kích thước | Akra–Bazzi hoặc cây đệ quy |
| `T(n)=2T(n/2)+f(n)` với `f` dao động mạnh | Có thể không thỏa các giả định đều đặn của phiên bản định lý đang dùng | Cây đệ quy, phương pháp thế và kiểm tra cận trực tiếp |
| Số lời gọi con phụ thuộc dữ liệu | Cấu trúc cây khác nhau giữa các đầu vào | Phân tích trường hợp xấu nhất, tốt nhất hoặc kỳ vọng riêng |
| Các bài toán con chồng lấp và có ghi nhớ | Tổng lời gọi thực tế phụ thuộc số trạng thái phân biệt | Lập truy hồi hoặc đồ thị trạng thái cho phiên bản có memoization |

Không nên cố ép một truy hồi vào một trong ba trường hợp của Master theorem chỉ vì nó có vẻ giống dạng chia để trị. Trước tiên hãy kiểm tra số lời gọi, kích thước con, chi phí cục bộ và các điều kiện kỹ thuật của định lý.

## 9. Những nhầm lẫn thường gặp

**Thấy `n log n` rồi kết luận `Θ(n log n)`.** Nếu `p=1` (chẳng hạn `a=b`), thì `f(n)=Θ(n log n)` là trường hợp cân bằng với `k=1`, nên kết quả là `Θ(n log² n)`. Nếu `p=2`, cùng chi phí cục bộ `n log n` lại có `d=1<p=2`, nên các lá chi phối và kết quả là `Θ(n²)`.

**Quên tăng số mũ logarit thêm một đơn vị ở trường hợp cân bằng.** Với `f(n)=Θ(n^p log^k n)`, `k≥0`, kết quả là `Θ(n^p log^{k+1}n)`, không phải giữ nguyên `log^k n`.

**Bỏ qua điều kiện chính quy.** Trường hợp `f(n)` lớn hơn `n^p` cần kiểm tra `a f(n/b) ≤ c f(n)` với `c<1` hoặc một điều kiện đủ mạnh tương đương.

**Nhầm `p` với số mũ của chi phí cục bộ.** `p=log_b a` đến từ cấu trúc cây; `d` trong `f(n)=n^d log^k n` đến từ công việc ở mỗi lời gọi. Ta phải so sánh hai đại lượng này.

**Áp dụng phiên bản `k≥0` cho số mũ logarit âm.** Trường hợp `n^p/log n` có thể tạo `n^p log log n`; `n^p/log² n` có thể cho `Θ(n^p)`. Cần dùng phân tích tổng mức phù hợp.

**Dùng Master cơ bản cho các phần chia không đều.** Nếu kích thước con là `n/3` và `2n/3`, hãy dùng cây đệ quy hoặc Akra–Bazzi thay vì thay tùy ý bằng hai phần `n/2`.

## 10. Quy trình giải truy hồi có thừa số logarit

Khi gặp một truy hồi chia để trị, hãy làm theo thứ tự:

1. **Viết đúng dạng truy hồi:** xác định số lời gọi con, kích thước từng lời gọi và chi phí cục bộ `f(n)`.
2. **Tính số mũ nền:** với dạng `aT(n/b)`, tính `p=log_b a`.
3. **Phân rã chi phí cục bộ:** viết `f(n)` dưới dạng gần `n^d log^k n` nếu có thể.
4. **So sánh `d` với `p`:** nhỏ hơn, bằng hay lớn hơn sẽ dẫn đến trường hợp khác nhau.
5. **Xử lý thừa số logarit:** ở trường hợp cân bằng và `k≥0`, tăng số mũ logarit thêm 1; nếu `k` âm, kiểm tra các trường hợp biên bằng tổng chi phí từng mức.
6. **Kiểm tra điều kiện chính quy:** đặc biệt ở trường hợp `d>p`.
7. **Kiểm tra cấu trúc chia:** nếu kích thước con không đồng đều, cân nhắc Akra–Bazzi hoặc cây đệ quy.
8. **Xác nhận trường hợp cơ sở và làm tròn:** bảo đảm truy hồi dừng và các sai khác `⌊·⌋`, `⌈·⌉` không làm thay đổi bậc kết quả.
9. **Diễn giải kết quả:** nêu rõ đây là cận thời gian của thuật toán theo giả định đầu vào và mô hình chi phí đã chọn.

Thừa số logarit phản ánh việc cộng công việc qua nhiều mức của cây đệ quy. Ở ngưỡng cân bằng, mỗi mức đóng góp gần cùng một phần đa thức nên tổng có thêm một logarit; khi số mũ đa thức lớn hơn hoặc nhỏ hơn ngưỡng, các mức trên hoặc các lá sẽ chi phối. Với các bài toán con không đều, Akra–Bazzi mở rộng cách phân tích bằng cách tìm số mũ nền từ phương trình tỷ lệ co và tích phân hóa chi phí cục bộ.
