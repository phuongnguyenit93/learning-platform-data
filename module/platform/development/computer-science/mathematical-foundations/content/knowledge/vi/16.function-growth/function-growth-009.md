# Xấp xỉ giai thừa bằng công thức Stirling

Giai thừa xuất hiện khi đếm số cách sắp xếp, phân tích hoán vị, tính xác suất và ước lượng số trạng thái của một bài toán. Giá trị \(n!\) tăng rất nhanh, nên việc khai triển trực tiếp tích \(1\cdot2\cdots n\) sớm trở nên bất tiện. **Công thức Stirling** cho một xấp xỉ rất chính xác của giai thừa khi \(n\) lớn, đồng thời cho ta cách hiểu rõ hơn về tốc độ tăng trưởng của nó.

Trong nền tảng toán học cho khoa học máy tính, công thức này đặc biệt hữu ích khi phân tích thuật toán vét cạn, số hoán vị, hệ số nhị thức, xác suất rời rạc và các biểu thức có giai thừa. Ta sẽ học dạng chính, dạng logarit, cách đọc sai số và những lưu ý khi dùng xấp xỉ trong tính toán.

## 1. Ôn lại giai thừa

Với số nguyên không âm \(n\), **giai thừa** của \(n\), ký hiệu \(n!\), được định nghĩa:

\[
n!=1\cdot2\cdot3\cdots n\qquad(n\ge1),
\]

và theo quy ước:

\[
0!=1.
\]

Giai thừa cũng có thể được định nghĩa đệ quy:

\[
n!=n\cdot(n-1)!,\qquad n\ge1.
\]

Một vài giá trị đầu:

| \(n\) | \(n!\) |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 4 | 24 |
| 5 | 120 |
| 6 | 720 |
| 10 | 3.628.800 |

Giai thừa tăng nhanh vì khi chuyển từ \(n!\) sang \((n+1)!\), ta nhân thêm \(n+1\):

\[
(n+1)!=(n+1)n!.
\]

Với \(n\) lớn, giá trị có thể vượt xa miền của các kiểu số nguyên có kích thước cố định.

## 2. Công thức Stirling

Với \(n\) là số nguyên dương và \(n\) tiến tới vô hạn, công thức Stirling cơ bản là:

\[
\boxed{n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n}
\]

Trong đó:

- \(e\approx2.718281828\) là cơ số của logarit tự nhiên.
- \(\pi\approx3.141592654\).
- \(\sqrt{2\pi n}\) là thừa số căn bậc hai.
- \((n/e)^n\) là thành phần tăng trưởng chính.

Ký hiệu \(\sim\) có nghĩa hai vế tương đương tiệm cận:

\[
\lim_{n\to\infty}
\frac{n!}{\sqrt{2\pi n}(n/e)^n}=1.
\]

Vì vậy, với \(n\) đủ lớn, có thể dùng:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Đây là một xấp xỉ, không phải đẳng thức chính xác cho mọi \(n\).

### 2.1. Dạng viết tương đương

Ta có thể biến đổi:

\[
\sqrt{2\pi n}\left(\frac ne\right)^n
=\sqrt{2\pi n}\,\frac{n^n}{e^n}.
\]

Do đó cũng thường gặp dạng:

\[
n!\sim\sqrt{2\pi n}\,n^n e^{-n}.
\]

Hoặc viết gọn theo bậc tăng trưởng:

\[
n!=\Theta\left(\sqrt n\left(\frac ne\right)^n\right).
\]

Biểu thức Big-Theta bỏ qua hằng số \(\sqrt{2\pi}\), nhưng vẫn giữ đúng bậc tăng trưởng.

## 3. Ví dụ sử dụng công thức

Xấp xỉ \(10!\) bằng công thức Stirling:

\[
10!\approx\sqrt{2\pi\cdot10}\left(\frac{10}{e}\right)^{10}.
\]

Giá trị gần đúng là:

\[
10!\approx3.598.696.
\]

Trong khi giá trị chính xác:

\[
10!=3.628.800.
\]

Hai giá trị đã khá gần nhau; sai số tương đối của xấp xỉ cơ bản vào khoảng \(0,83\%\).

Khi \(n\) tăng, tỷ số giữa giá trị xấp xỉ và giai thừa thật tiến dần tới 1. Công thức đặc biệt hữu ích khi không cần giá trị nguyên chính xác, mà chỉ cần ước lượng quy mô hoặc tốc độ tăng.

## 4. Dạng logarit của công thức Stirling

Với các biểu thức rất lớn, tính trực tiếp \(n!\) hoặc \((n/e)^n\) có thể gây tràn số. Lấy logarit tự nhiên của công thức Stirling:

\[
\ln(n!)\approx
\ln\left(\sqrt{2\pi n}\left(\frac ne\right)^n\right).
\]

Dùng quy tắc logarit:

\[
\boxed{
\ln(n!)\approx
n\ln n-n+\frac12\ln(2\pi n)
}
\]

Hay khai triển phần logarit của căn:

\[
\ln(n!)\approx
n\ln n-n+\frac12\ln n+\frac12\ln(2\pi).
\]

Khi chỉ cần bậc tăng trưởng chính, ta thường viết:

\[
\boxed{\ln(n!)=n\ln n-n+O(\ln n)}.
\]

Nếu dùng logarit cơ số 2:

\[
\log_2(n!)=
n\log_2 n-(\log_2 e)n+O(\log n).
\]

Dạng logarit cho phép so sánh các giai thừa và tích lớn mà không cần tạo ra giá trị khổng lồ.

## 5. Vì sao công thức có dạng đó?

Ta có thể nhìn thấy nguồn gốc của công thức bằng cách lấy logarit:

\[
\ln(n!)=\ln1+\ln2+\cdots+\ln n
=\sum_{k=1}^{n}\ln k.
\]

Tổng này có thể được ước lượng bằng diện tích dưới đồ thị \(y=\ln x\). Vì \(\ln x\) tăng trên miền \(x>0\), tích phân:

\[
\int_1^n\ln x\,dx
=n\ln n-n+1
\]

cho biết phần tăng trưởng chính của tổng.

Tuy nhiên, chỉ dùng tích phân chưa đủ để xác định chính xác thừa số \(\sqrt{2\pi n}\). Các phương pháp tinh hơn như công thức Euler–Maclaurin hoặc tích Wallis bổ sung phần hiệu chỉnh và hằng số, dẫn đến:

\[
\ln(n!)=
n\ln n-n+\frac12\ln(2\pi n)+o(1).
\]

Lấy hàm mũ hai vế thu được công thức Stirling. Phần quan trọng cần nhớ là: tích phân giải thích thành phần \(n\ln n-n\), còn phân tích chính xác hơn xác định hệ số căn và hằng số \(2\pi\).

## 6. Sai số và cận của công thức Stirling

Ký hiệu tương đương tiệm cận cho biết sai số tương đối tiến về 0, nhưng không tự cho biết sai số ở một giá trị \(n\) cụ thể.

Một dạng cận chặt hơn là bất đẳng thức Robbins. Với mọi số nguyên \(n\ge1\):

\[
\sqrt{2\pi n}\left(\frac ne\right)^n
<n!
<
\sqrt{2\pi n}\left(\frac ne\right)^n
e^{1/(12n)}.
\]

Do đó, xấp xỉ cơ bản:

\[
S_n=\sqrt{2\pi n}\left(\frac ne\right)^n
\]

luôn là cận dưới của \(n!\), và hệ số hiệu chỉnh phía trên không vượt quá \(e^{1/(12n)}\).

Sai số tương đối của cận trên so với xấp xỉ cơ bản bị chặn bởi:

\[
e^{1/(12n)}-1.
\]

Khi \(n\) lớn, \(1/(12n)\) nhỏ và:

\[
e^{1/(12n)}-1\approx\frac1{12n}.
\]

Vì vậy sai số tương đối của xấp xỉ cơ bản giảm theo cỡ \(1/n\).

## 7. Các số hạng hiệu chỉnh

Nếu cần chính xác hơn, có thể dùng khai triển Stirling:

\[
n!=\sqrt{2\pi n}\left(\frac ne\right)^n
\left(1+\frac1{12n}+O\left(\frac1{n^2}\right)\right).
\]

Số hạng \(1/(12n)\) là hiệu chỉnh đầu tiên. Nó cho thấy xấp xỉ cơ bản thường thấp hơn giá trị thật một lượng tương đối khoảng \(1/(12n)\) khi \(n\) lớn.

Ở dạng logarit:

\[
\ln(n!)=
n\ln n-n+\frac12\ln(2\pi n)
+\frac1{12n}+O\left(\frac1{n^3}\right).
\]

Thêm số hạng hiệu chỉnh giúp cải thiện độ chính xác, nhưng với các ứng dụng tính toán thực tế cần dùng đủ số hạng phù hợp và kiểm soát phần dư. Không nên xem một khai triển tiệm cận như công thức chính xác hữu hạn.

## 8. So sánh tốc độ tăng của giai thừa

Từ công thức Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Lấy logarit:

\[
\ln(n!)=n\ln n-n+O(\ln n).
\]

Do đó:

\[
\boxed{\log(n!)=\Theta(n\log n)}.
\]

Đây là một kết quả rất quan trọng khi phân tích số cách sắp xếp \(n\) phần tử.

Giai thừa tăng nhanh hơn mọi hàm mũ \(c^n\) với \(c>0\) cố định, vì:

\[
\ln\left(\frac{n!}{c^n}\right)
=n\ln n-n-n\ln c+O(\ln n)
\rightarrow\infty.
\]

Nhưng giai thừa nhỏ hơn \(n^n\), vì:

\[
n!=1\cdot2\cdots n<n\cdot n\cdots n=n^n
\]

với \(n>1\). Vì vậy, về quy mô, giai thừa nằm giữa các hàm mũ cơ số cố định và \(n^n\).

## 9. Ứng dụng: đếm hoán vị

Số cách sắp xếp \(n\) phần tử phân biệt là:

\[
P(n)=n!.
\]

Lý do: vị trí đầu tiên có \(n\) lựa chọn, vị trí thứ hai còn \(n-1\) lựa chọn, tiếp tục cho đến vị trí cuối cùng chỉ còn một lựa chọn:

\[
P(n)=n(n-1)\cdots2\cdot1=n!.
\]

Nếu thuật toán phải tạo ra hoặc kiểm tra tất cả hoán vị, số trường hợp cần xét tăng theo \(n!\). Dùng Stirling:

\[
n!\approx\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Ta thấy không gian tìm kiếm tăng rất nhanh. Ngay cả khi \(n\) chỉ tăng thêm một, số hoán vị tăng theo:

\[
\frac{(n+1)!}{n!}=n+1.
\]

Đây là lý do thuật toán vét cạn trên mọi thứ tự thường chỉ khả thi với đầu vào nhỏ.

## 10. Ứng dụng: xấp xỉ hệ số nhị thức

Hệ số nhị thức:

\[
\binom nk=\frac{n!}{k!(n-k)!}
\]

đếm số cách chọn \(k\) phần tử từ \(n\) phần tử. Khi các số lớn, có thể áp dụng Stirling cho cả ba giai thừa.

Với \(0<k<n\), xấp xỉ thu được:

\[
\binom nk\approx
\sqrt{\frac{n}{2\pi k(n-k)}}
\frac{n^n}{k^k(n-k)^{n-k}}.
\]

Trường hợp đặc biệt \(k=n/2\), với \(n\) chẵn:

\[
\boxed{\binom n{n/2}\approx
\frac{2^n}{\sqrt{\pi n/2}}}.
\]

Ví dụ thường gặp là hệ số trung tâm:

\[
\binom{2m}{m}\approx\frac{4^m}{\sqrt{\pi m}}.
\]

Các xấp xỉ này hữu ích trong tổ hợp, xác suất và phân tích số trạng thái. Khi \(k\) ở gần 0 hoặc \(n\), cần chú ý điều kiện áp dụng và độ chính xác của từng thừa số; với \(k=0\) hoặc \(k=n\), hệ số nhị thức chính xác bằng 1 và nên xử lý trực tiếp.

## 11. Ứng dụng trong tính toán số lớn

### 11.1. Tính logarit giai thừa

Nếu chỉ cần \(\ln(n!)\), không cần tính \(n!\) trước. Với \(n\) lớn, dùng:

\[
\ln(n!)\approx n\ln n-n+\frac12\ln(2\pi n).
\]

Cách này tránh tràn số do giai thừa vượt miền biểu diễn.

### 11.2. So sánh hai biểu thức giai thừa

Để so sánh \(a!\) và \(b!\) với giá trị lớn, có thể so sánh logarit:

\[
\ln(a!)\quad\text{và}\quad\ln(b!).
\]

Vì logarit tự nhiên là hàm tăng nghiêm ngặt trên số dương, thứ tự của hai giá trị được bảo toàn. Nếu hai logarit rất gần nhau và cần quyết định chính xác, phải dùng độ chính xác số học phù hợp hoặc phép so sánh chính xác thay vì dựa vào xấp xỉ.

### 11.3. Xác suất rất nhỏ

Trong các công thức xác suất có giai thừa ở tử và mẫu, tính trực tiếp có thể tạo ra các số rất lớn rồi chia cho nhau. Lấy logarit giúp chuyển tích thành tổng và giảm nguy cơ tràn:

\[
\ln\left(\frac{n!}{k!(n-k)!}\right)
=\ln(n!)-\ln(k!)-\ln((n-k)!).
\]

Sau khi tính logarit, chỉ lấy hàm mũ nếu cần giá trị xác suất cuối cùng và miền số học cho phép.

## 12. Cách dùng công thức Stirling trong phân tích thuật toán

Khi một thuật toán có số trường hợp hoặc số phép toán chứa \(n!\), hãy thực hiện:

1. Xác định chính xác biểu thức giai thừa, ví dụ \(n!\), \((n-1)!\) hoặc \(\binom nk\).
2. Dùng công thức Stirling để thay từng giai thừa khi cần ước lượng cho \(n\) lớn.
3. Nếu so sánh tốc độ tăng, lấy logarit để chuyển tích và lũy thừa thành tổng.
4. Giữ các số hạng chính để xác định bậc tăng trưởng.
5. Nếu cần ước lượng số lượng cụ thể, giữ cả thừa số \(\sqrt{2\pi n}\) và cân nhắc số hạng hiệu chỉnh.

Ví dụ:

\[
\ln(n!)=n\ln n-n+O(\ln n)
\]

cho biết:

\[
n!=\exp(n\ln n-n+O(\ln n))
=2^{\Theta(n\log_2 n)}.
\]

Hai cách viết ở trên tương đương về lớp tăng trưởng vì đổi cơ số hàm mũ chỉ tạo một hằng số nhân trong số mũ. Khi cần so sánh chính xác hơn, hãy giữ các số hạng \(n\ln n-n\) và phần hiệu chỉnh thay vì chỉ dùng ký hiệu Theta.

## 13. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách khắc phục |
|---|---|---|
| Dùng dấu bằng thay cho \(\sim\) | Stirling là xấp xỉ tiệm cận, không phải đẳng thức | Viết \(n!\sim\sqrt{2\pi n}(n/e)^n\) |
| Bỏ thừa số \(\sqrt{2\pi n}\) khi cần xấp xỉ chính xác | Phần căn cải thiện đáng kể độ chính xác | Giữ đầy đủ thừa số trong công thức cơ bản |
| Quên điều kiện \(n\) lớn | Xấp xỉ không chính xác như nhau ở mọi \(n\) | Dùng giá trị chính xác khi \(n\) nhỏ |
| Nhầm \(\log(n!)\) với \((\log n)!\) | Logarit của giai thừa khác giai thừa của logarit | Dùng ngoặc để xác định biểu thức |
| Tính giai thừa trước rồi mới lấy log | Giá trị có thể tràn trước khi lấy log | Dùng công thức logarit Stirling trực tiếp |
| Xem số hạng hiệu chỉnh là đẳng thức chính xác | Khai triển có phần dư | Giữ ký hiệu \(O(\cdot)\) hoặc dùng cận sai số |
| Áp dụng công thức hệ số nhị thức tại biên mà không kiểm tra | Một số biểu thức chứa \(0^0\) hoặc không phù hợp dạng xấp xỉ | Xử lý riêng \(k=0,n\) |
| Bỏ qua sai số dấu phẩy động | Giá trị xấp xỉ có thể mất độ chính xác khi so sánh gần nhau | Dùng log-gamma, độ chính xác cao hoặc số học chính xác khi cần |

## 14. Bài tập tự kiểm tra

**Câu 1.** Viết công thức Stirling cơ bản và giải thích ý nghĩa của ký hiệu \(\sim\).

**Câu 2.** Viết dạng logarit của công thức Stirling đến số hạng \(\frac12\ln(2\pi n)\).

**Câu 3.** Dùng Stirling để ước lượng \(5!\). Vì sao kết quả không nhất thiết bằng chính xác 120?

**Câu 4.** Chứng minh \(\log(n!)=\Theta(n\log n)\) từ dạng logarit Stirling.

**Câu 5.** Có bao nhiêu cách sắp xếp 8 phần tử phân biệt? Viết biểu thức và cho biết thuật toán duyệt mọi cách sắp xếp có số trường hợp thuộc dạng tăng trưởng nào.

**Câu 6.** Với \(m\) lớn, viết xấp xỉ Stirling cho \(\binom{2m}{m}\).

**Câu 7.** Vì sao tính \(\ln(n!)\) trực tiếp từ tổng \(\sum_{k=1}^n\ln k\) hoặc công thức Stirling có thể an toàn hơn tính \(n!\) rồi lấy logarit?

### Gợi ý đáp án

1. \(n!\sim\sqrt{2\pi n}(n/e)^n\); ký hiệu này nghĩa là tỷ số giữa hai vế tiến đến 1 khi \(n\to\infty\).
2. \(\ln(n!)\approx n\ln n-n+\frac12\ln(2\pi n)\).
3. \(5!\approx\sqrt{10\pi}(5/e)^5\). Đây là xấp xỉ nên có sai số; giá trị chính xác vẫn là 120.
4. Từ Stirling, \(\ln(n!)=n\ln n-n+O(\ln n)\). Số hạng chính có bậc \(n\ln n\), nên \(\ln(n!)=\Theta(n\ln n)\); đổi cơ số logarit chỉ nhân một hằng số.
5. Có \(8!=40.320\) cách. Số trường hợp tăng theo giai thừa. Nếu xử lý mỗi hoán vị với chi phí hằng số thì phần xử lý là \(O(n!)\); nếu phải xuất đầy đủ \(n\) phần tử của từng hoán vị thì riêng chi phí đầu ra là \(\Theta(n\cdot n!)\).
6. \(\binom{2m}{m}\approx4^m/\sqrt{\pi m}\).
7. Vì \(n!\) có thể vượt miền biểu diễn số, còn tổng logarit hoặc công thức logarit chỉ cộng các giá trị có quy mô nhỏ hơn và tránh tạo tích khổng lồ.

## Kết luận

Công thức Stirling xấp xỉ giai thừa bằng \(n!\sim\sqrt{2\pi n}(n/e)^n\), và dạng logarit là \(\ln(n!)=n\ln n-n+\frac12\ln(2\pi n)+o(1)\). Nó cho biết \(\log(n!)=\Theta(n\log n)\), giúp ước lượng số hoán vị, hệ số nhị thức và chi phí thuật toán có chứa giai thừa. Khi tính toán, cần phân biệt xấp xỉ với đẳng thức, dùng dạng logarit để tránh tràn số và bổ sung cận hoặc số hạng hiệu chỉnh khi cần kiểm soát sai số.
