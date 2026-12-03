# Phân bố đều, hoán vị ngẫu nhiên và lấy mẫu

Phân tích xác suất dùng một mô hình ngẫu nhiên để mô tả đầu vào, lựa chọn của thuật toán hoặc kết quả lấy mẫu. Ba khái niệm thường gặp là phân bố đều, hoán vị ngẫu nhiên và lấy mẫu. Chúng giúp trả lời những câu hỏi như: một chỉ số được chọn có cơ hội như nhau hay không, một phép xáo trộn có tạo ra mọi thứ tự với xác suất bằng nhau không, và một mẫu nhỏ có đại diện cho tập dữ liệu lớn như thế nào?

Cần phân biệt hai nguồn ngẫu nhiên. **Đầu vào ngẫu nhiên** nghĩa là thuật toán nhận dữ liệu được giả định sinh theo một phân bố. **Thuật toán ngẫu nhiên** nghĩa là thuật toán tự rút thăm trong khi chạy, chẳng hạn chọn pivot ngẫu nhiên trong quicksort. Phân tích trung bình chỉ có ý nghĩa khi phân bố được nêu rõ; không thể mặc nhiên coi mọi đầu vào thực tế là đồng xác suất.

Bài học này trình bày phân bố đều trên tập hữu hạn, cách tạo hoán vị đồng xác suất, lấy mẫu có và không hoàn lại, reservoir sampling, và cách dùng kỳ vọng để phân tích số phép toán của thuật toán.

## 1. Không gian mẫu và phân bố đều

Một thí nghiệm ngẫu nhiên có thể được mô tả bằng **không gian mẫu** \(\Omega\), là tập tất cả kết quả có thể xảy ra. Mỗi kết quả \(\omega\in\Omega\) được gán một xác suất \(P(\omega)\), thỏa:

\[
P(\omega)\geq 0,\qquad
\sum_{\omega\in\Omega}P(\omega)=1
\]

Nếu mọi kết quả có cùng xác suất, ta có phân bố đều rời rạc:

\[
P(\omega)=\frac{1}{|\Omega|}
\]

Ví dụ, khi chọn ngẫu nhiên một số nguyên trong tập \(\{0,1,2,3,4\}\), mỗi số có xác suất \(1/5\). Nếu chọn một số trong đoạn nguyên từ \(a\) đến \(b\), có \(m=b-a+1\) giá trị và:

\[
P(X=x)=\frac1m,\qquad a\leq x\leq b
\]

Kỳ vọng của biến ngẫu nhiên rời rạc \(X\) là:

\[
\mathbb E[X]=\sum_{\omega\in\Omega}X(\omega)P(\omega)
\]

Với phân bố đều trên các số nguyên \(a,\ldots,b\):

\[
\mathbb E[X]=\frac{a+b}{2}
\]

Điều quan trọng trong phân tích thuật toán là xác định đúng tập kết quả được chọn đều. Chọn đều một chỉ số, chọn đều một tập con và chọn đều một hoán vị là ba phép chọn khác nhau; một cách cài đặt có thể đều trong trường hợp này nhưng bị lệch trong trường hợp khác.

## 2. Phân bố đều trên các chỉ số

Giả sử mảng có \(n\) phần tử, đánh chỉ số từ 0 đến \(n-1\). Chọn một chỉ số đều nghĩa là:

\[
P(J=j)=\frac1n,\qquad 0\leq j<n
\]

Nếu cần chọn một số nguyên trong đoạn đóng \([L,R]\), số giá trị là \(R-L+1\), nên mỗi giá trị phải có xác suất:

\[
\frac{1}{R-L+1}
\]

Khi cài đặt, cần chú ý quy ước khoảng. Một hàm chọn ngẫu nhiên có thể nhận đoạn nửa mở \([L,R)\) hoặc đoạn đóng \([L,R]\). Nhầm hai quy ước dễ làm bỏ sót phần tử cuối hoặc tạo chỉ số vượt giới hạn.

Nếu dùng bộ sinh số giả ngẫu nhiên có miền đầu ra hữu hạn, biểu thức random() % m không phải lúc nào cũng tạo phân bố đều. Nếu số lượng giá trị của bộ sinh không chia hết cho \(m\), một số phần dư xuất hiện nhiều lần hơn các phần dư khác. Cần dùng hàm sinh số nguyên đều có sẵn hoặc kỹ thuật rejection sampling để loại phần dư thừa.

## 3. Hoán vị ngẫu nhiên là gì?

Với \(n\) phần tử phân biệt, có \(n!\) hoán vị khác nhau. Một hoán vị ngẫu nhiên đồng xác suất phải thỏa:

\[
P(\pi)=\frac1{n!}
\]

cho mọi hoán vị \(\pi\).

Ví dụ, với ba phần tử A, B, C có sáu hoán vị:

\[
ABC,\ ACB,\ BAC,\ BCA,\ CAB,\ CBA
\]

Một phép xáo trộn đúng phải tạo mỗi thứ tự với xác suất \(1/6\). Việc mỗi phần tử có vẻ xuất hiện ở nhiều vị trí khác nhau chưa đủ chứng minh phép xáo trộn không bị lệch; cần xét xác suất của toàn bộ hoán vị.

Hoán vị ngẫu nhiên thường được dùng để:

- Xáo trộn dữ liệu trước khi chạy thuật toán.
- Tạo đầu vào theo mô hình thứ tự ngẫu nhiên.
- Chọn pivot hoặc phần tử đại diện ngẫu nhiên.
- Lấy mẫu một số phần tử mà không lặp.
- Giảm khả năng thuật toán bị đầu vào có cấu trúc đặc biệt làm chậm.

## 4. Fisher–Yates tạo hoán vị đồng xác suất

Thuật toán Fisher–Yates xáo trộn mảng tại chỗ. Với mảng đánh chỉ số từ 0 đến \(n-1\), thực hiện:

    function shuffle(A):
        for i = n - 1 down to 1:
            j = uniformInteger(0, i)
            swap(A[i], A[j])

Ở bước \(i\), chọn đều một chỉ số trong \([0,i]\), rồi đổi phần tử ở vị trí đó với phần tử cuối của đoạn chưa cố định.

### 4.1. Chứng minh tính đồng xác suất

Ở bước đầu, có \(n\) lựa chọn cho vị trí cuối cùng. Bước tiếp theo có \(n-1\) lựa chọn cho vị trí kế cuối, rồi \(n-2\), tiếp tục cho đến khi chỉ còn một phần tử.

Mỗi chuỗi lựa chọn có xác suất:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac12
=\frac1{n!}
\]

Mỗi chuỗi lựa chọn xác định đúng một hoán vị cuối cùng, và mỗi hoán vị có đúng một chuỗi lựa chọn tương ứng. Vì vậy mọi hoán vị có xác suất \(1/n!\).

### 4.2. Độ phức tạp

Vòng lặp thực hiện \(n-1\) lần, mỗi lần sinh một số ngẫu nhiên và đổi hai phần tử. Nếu sinh số ngẫu nhiên và phép đổi có chi phí \(O(1)\), thời gian là:

\[
T(n)=\Theta(n)
\]

Thuật toán xáo trộn tại chỗ, nên bộ nhớ phụ là \(O(1)\), không tính bộ nhớ nội bộ của bộ sinh số ngẫu nhiên.

Có thể dùng biến thể duyệt từ trái sang phải: ở bước \(i\), chọn đều \(j\in[i,n-1]\) rồi đổi \(A[i]\) với \(A[j]\). Lập luận xác suất tương tự.

## 5. Vì sao cách xáo trộn ngây thơ bị lệch?

Một cách viết dễ mắc lỗi là:

    for i = 0 to n - 1:
        j = uniformInteger(0, n - 1)
        swap(A[i], A[j])

Mỗi vòng đều chọn một chỉ số trong toàn mảng. Tuy nhiên, thuật toán có \(n^n\) chuỗi lựa chọn, trong khi chỉ có \(n!\) hoán vị. Các chuỗi lựa chọn không phân bố đều giữa các hoán vị: nhiều chuỗi khác nhau có thể dẫn đến cùng một kết quả, và số chuỗi dẫn đến từng hoán vị không bằng nhau.

Với ba phần tử, có \(3^3=27\) chuỗi chọn chỉ số, nhưng chỉ có \(3!=6\) hoán vị. Không thể chia đều 27 chuỗi cho 6 kết quả. Vì thế phép đổi ngẫu nhiên kiểu này không tạo hoán vị đồng xác suất.

Một lỗi khác là sắp xếp phần tử theo khóa ngẫu nhiên. Nếu hai khóa ngẫu nhiên trùng nhau, thứ tự giữa các phần tử đó phụ thuộc vào cách sắp xếp và có thể gây thiên lệch. Ngay cả khi xác suất va chạm nhỏ, đây vẫn là một giả định cần được phân tích, không nên xem là phép xáo trộn hoàn hảo.

## 6. Lấy mẫu có hoàn lại

Lấy mẫu có hoàn lại nghĩa là sau mỗi lần chọn, phần tử được đưa trở lại tập lựa chọn. Vì vậy, một phần tử có thể được chọn nhiều lần.

Giả sử có \(n\) phần tử và thực hiện \(k\) lần rút độc lập, mỗi lần chọn đều một phần tử. Với mỗi lần rút:

\[
P(\text{chọn phần tử }x)=\frac1n
\]

Xác suất một phần tử cụ thể không được chọn trong cả \(k\) lần là:

\[
\left(1-\frac1n\right)^k
\]

Do đó xác suất nó xuất hiện ít nhất một lần là:

\[
1-\left(1-\frac1n\right)^k
\]

Số phần tử khác nhau kỳ vọng xuất hiện trong mẫu là:

\[
\mathbb E[D]
=n\left(1-\left(1-\frac1n\right)^k\right)
\]

Công thức này suy ra bằng cách cộng xác suất xuất hiện của từng phần tử. Khi \(k\) lớn hơn \(n\), số lượt rút có thể nhiều nhưng số phần tử khác nhau không vượt quá \(n\).

Lấy mẫu có hoàn lại phù hợp khi cần các phép thử độc lập, mô phỏng, bootstrap hoặc khi một phần tử được phép xuất hiện nhiều lần trong mẫu.

## 7. Lấy mẫu không hoàn lại

Lấy mẫu không hoàn lại nghĩa là mỗi phần tử chỉ có thể được chọn tối đa một lần. Khi chọn một phần tử, phần tử đó rời khỏi tập ứng viên.

Một mẫu ngẫu nhiên đơn giản kích thước \(k\) từ \(n\) phần tử phải làm cho mọi tập con có \(k\) phần tử có xác suất như nhau:

\[
P(S)=\frac1{\binom nk}
\]

với \(0\leq k\leq n\).

Một phần tử cụ thể có xác suất được đưa vào mẫu là:

\[
P(x\in S)=\frac{k}{n}
\]

Hai phần tử phân biệt \(x,y\) cùng xuất hiện có xác suất:

\[
P(x,y\in S)=\frac{k(k-1)}{n(n-1)}
\]

với \(n>1\). Các sự kiện chọn phần tử không độc lập vì số chỗ trong mẫu là cố định.

Lấy mẫu không hoàn lại phù hợp khi cần một tập con không trùng lặp, chẳng hạn chọn \(k\) bản ghi để kiểm tra thủ công hoặc chọn một nhóm người tham gia từ danh sách.

## 8. Lấy mẫu không hoàn lại bằng Fisher–Yates từng phần

Nếu dữ liệu nằm trong mảng và có thể thay đổi thứ tự, có thể dùng một phần của Fisher–Yates:

    function sampleK(A, k):
        for i = 0 to k - 1:
            j = uniformInteger(i, n - 1)
            swap(A[i], A[j])

        return A[0 : k]

Ở bước \(i\), thuật toán chọn đều một phần tử từ đoạn chưa chọn \([i,n-1]\) và đưa nó vào vị trí \(i\). Sau \(k\) bước, \(k\) phần tử đầu là mẫu không hoàn lại.

Mỗi chuỗi lựa chọn có xác suất:

\[
\frac1n\cdot\frac1{n-1}\cdots\frac1{n-k+1}
=\frac1{n(n-1)\cdots(n-k+1)}
\]

Mỗi tập con kích thước \(k\) có \(k!\) thứ tự có thể xuất hiện trong \(k\) vị trí đầu. Vì thế xác suất của mỗi tập con là:

\[
\frac{k!}{n(n-1)\cdots(n-k+1)}
=\frac1{\binom nk}
\]

Thời gian là \(O(k)\), bộ nhớ phụ \(O(1)\) nếu hoán đổi trực tiếp trong mảng. Nếu cần giữ nguyên mảng gốc, phải tính thêm chi phí sao chép hoặc dùng một cấu trúc chỉ mục phù hợp.

## 9. Reservoir sampling cho luồng dữ liệu

Có trường hợp dữ liệu quá lớn hoặc đến liên tục nên không thể lưu toàn bộ để xáo trộn. Reservoir sampling chọn \(k\) phần tử từ luồng gồm \(n\) phần tử mà không cần biết trước \(n\).

Thuật toán cơ bản:

Giả sử luồng có ít nhất \(k\) phần tử và \(0\leq k\leq n\). Nếu luồng kết thúc trước khi có đủ \(k\) phần tử, reservoir chỉ chứa toàn bộ những phần tử đã nhận.

    function reservoirSample(stream, k):
        reservoir = first k items from stream

        for i = k + 1 to n:
            j = uniformInteger(1, i)

            if j <= k:
                reservoir[j] = item[i]

        return reservoir

Ở đây đánh số phần tử trong luồng từ 1. Khi đọc phần tử thứ \(i\), chọn đều một số \(j\) từ 1 đến \(i\). Nếu \(j\leq k\), thay vị trí \(j\) trong reservoir bằng phần tử mới; nếu không, bỏ qua phần tử đó.

### 9.1. Chứng minh mẫu đồng xác suất

Sau khi đọc \(k\) phần tử đầu, reservoir chứa tập con duy nhất gồm \(k\) phần tử đó. Giả sử sau khi đọc \(i-1\) phần tử, mỗi tập con \(k\) phần tử trong \(i-1\) phần tử đã gặp có xác suất:

\[
\frac1{\binom{i-1}{k}}
\]

Khi đọc phần tử thứ \(i\), xét một tập con \(S\) kích thước \(k\) của \(i\) phần tử đầu. Có hai trường hợp:

- **S không chứa phần tử thứ i:** trước bước này reservoir phải đúng bằng \(S\), xác suất \(1/\binom{i-1}{k}\). Tập \(S\) sống sót nếu không vị trí nào trong \(k\) vị trí bị chọn để thay thế. Xác suất đó là \(1-k/i=(i-k)/i\). Vì vậy:

  \[
  P(S\text{ được giữ})=\frac1{\binom{i-1}{k}}\cdot\frac{i-k}{i}
  =\frac1{\binom{i}{k}}
  \]

- **S chứa phần tử thứ i:** gọi \(T\) là \(k-1\) phần tử cũ của \(S\). Reservoir trước bước này phải chứa \(T\) cùng đúng một phần tử cũ khác. Có \(i-k\) lựa chọn cho phần tử cũ thêm đó. Mỗi reservoir như vậy có xác suất \(1/\binom{i-1}{k}\), và phần tử thêm phải bị chọn thay thế, xác suất \(1/i\). Do đó:

  \[
  P(S\text{ được giữ})=\frac{i-k}{\binom{i-1}{k}}\cdot\frac1i
  =\frac1{\binom{i}{k}}
  \]

Trong cả hai trường hợp, xác suất của \(S\) đều bằng \(1/\binom{i}{k}\). Theo quy nạp, sau khi đọc hết luồng, mọi tập con \(k\) phần tử đều có xác suất như nhau.

### 9.2. Chi phí

Thuật toán giữ đúng \(k\) phần tử, nên bộ nhớ là \(O(k)\). Mỗi phần tử sau \(k\) được xử lý một lần, nên thời gian là \(O(n)\). Không cần lưu toàn bộ luồng và không cần biết trước số phần tử.

## 10. Kỳ vọng và biến chỉ thị trong phân tích thuật toán

Để tính số thao tác kỳ vọng, thường dùng **biến chỉ thị**. Với một sự kiện \(A_i\), định nghĩa:

\[
I_i=
\begin{cases}
1,&\text{nếu }A_i\text{ xảy ra}\\
0,&\text{nếu }A_i\text{ không xảy ra}
\end{cases}
\]

Khi đó:

\[
\mathbb E[I_i]=P(A_i)
\]

Nếu tổng số thao tác \(X\) bằng số sự kiện xảy ra:

\[
X=\sum_i I_i
\]

thì tính tuyến tính của kỳ vọng cho:

\[
\mathbb E[X]=\sum_i\mathbb E[I_i]
=\sum_iP(A_i)
\]

Tính chất này đúng ngay cả khi các biến chỉ thị không độc lập. Đây là công cụ rất hữu ích vì đôi khi tính xác suất của từng sự kiện dễ hơn mô tả toàn bộ phân bố của \(X\).

## 11. Ví dụ: số nghịch thế trong hoán vị ngẫu nhiên

Một nghịch thế là cặp chỉ số \(i<j\) nhưng \(A[i]>A[j]\). Giả sử mảng chứa \(n\) khóa phân biệt và được xáo trộn thành một hoán vị đồng xác suất.

Với mỗi cặp phần tử phân biệt \(\{x,y\}\), có hai thứ tự tương đối có thể xảy ra với xác suất bằng nhau. Do đó xác suất cặp này tạo thành nghịch thế là \(1/2\).

Có \(\binom n2\) cặp phần tử. Gọi \(I_{x,y}\) là biến chỉ thị cho sự kiện cặp đó là nghịch thế. Tổng số nghịch thế:

\[
X=\sum_{\{x,y\}}I_{x,y}
\]

Kỳ vọng:

\[
\begin{aligned}
\mathbb E[X]
&=\sum_{\{x,y\}}\mathbb E[I_{x,y}]\\
&=\binom n2\cdot\frac12\\
&=\frac{n(n-1)}4
\end{aligned}
\]

Vì vậy, số nghịch thế kỳ vọng trong một hoán vị ngẫu nhiên là \(\Theta(n^2)\). Điều này giải thích vì sao insertion sort có số lần dịch chuyển kỳ vọng bậc hai trên hoán vị ngẫu nhiên, dù thuật toán có thể chạy nhanh hơn nhiều khi dữ liệu gần được sắp xếp.

## 12. Ví dụ: số phép so sánh kỳ vọng của quicksort ngẫu nhiên

Xét quicksort trên \(n\) khóa phân biệt. Thuật toán chọn pivot ngẫu nhiên đều trong đoạn hiện tại, phân hoạch phần tử nhỏ hơn và lớn hơn pivot rồi đệ quy.

Đánh số khóa theo thứ tự đã sắp xếp là \(z_1<z_2<\cdots<z_n\). Với hai khóa \(z_i,z_j\), \(i<j\), chúng được so sánh với nhau khi và chỉ khi phần tử được chọn làm pivot đầu tiên trong đoạn \(z_i,\ldots,z_j\) là một trong hai đầu mút \(z_i\) hoặc \(z_j\).

Có \(j-i+1\) phần tử trong đoạn đó và mỗi phần tử có cơ hội như nhau được chọn đầu tiên. Vì vậy:

\[
P(z_i\text{ và }z_j\text{ được so sánh})
=\frac{2}{j-i+1}
\]

Dùng biến chỉ thị cho từng cặp, số phép so sánh kỳ vọng là:

\[
\begin{aligned}
\mathbb E[C_n]
&=\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}\\
&=2(n+1)H_n-4n
\end{aligned}
\]

Trong đó:

\[
H_n=\sum_{r=1}^{n}\frac1r=\Theta(\log n)
\]

Do đó:

\[
\mathbb E[C_n]=\Theta(n\log n)
\]

Kết quả này áp dụng cho khóa phân biệt và pivot được chọn đều độc lập ở mỗi đoạn, hoặc tương đương với việc xáo trộn đều trước rồi luôn chọn phần tử đầu làm pivot. Nó là kỳ vọng theo lựa chọn ngẫu nhiên; không có nghĩa mọi lần chạy đều thực hiện \(O(n\log n)\) phép so sánh.

## 13. Phân tích trung bình và thuật toán ngẫu nhiên

Hai mô hình sau thường bị nhầm lẫn:

- **Phân tích trung bình theo đầu vào:** thuật toán cố định, đầu vào được giả định theo một phân bố xác suất.
- **Phân tích kỳ vọng của thuật toán ngẫu nhiên:** đầu vào có thể cố định, nhưng thuật toán tự sinh ngẫu nhiên trong khi chạy.

Ví dụ, insertion sort trên một hoán vị ngẫu nhiên là phân tích theo đầu vào ngẫu nhiên. Quicksort chọn pivot ngẫu nhiên là phân tích theo lựa chọn ngẫu nhiên của thuật toán.

Một thuật toán ngẫu nhiên có thể thuộc hai dạng:

- **Las Vegas:** luôn trả kết quả đúng, nhưng thời gian chạy là biến ngẫu nhiên.
- **Monte Carlo:** thời gian chạy được giới hạn hoặc dễ kiểm soát, nhưng có xác suất trả kết quả sai.

Khi báo cáo độ phức tạp kỳ vọng, cần nói rõ kỳ vọng lấy theo nguồn ngẫu nhiên nào và điều kiện nào được giữ cố định.

## 14. Ước lượng bằng lấy mẫu và sai số

Lấy mẫu thường dùng để ước lượng một đại lượng của tập dữ liệu lớn. Giả sử tổng thể có \(n\) giá trị \(x_1,\ldots,x_n\), trung bình tổng thể là:

\[
\mu=\frac1n\sum_{i=1}^{n}x_i
\]

Chọn mẫu \(k\) phần tử và tính trung bình mẫu:

\[
\bar X=\frac1k\sum_{r=1}^{k}X_r
\]

Nếu lấy mẫu có hoàn lại và mỗi lần chọn đều, các \(X_r\) độc lập, có kỳ vọng \(\mu\). Do đó:

\[
\mathbb E[\bar X]=\mu
\]

Nếu lấy mẫu không hoàn lại theo mẫu ngẫu nhiên đơn giản, mỗi vị trí trong tổng thể có xác suất xuất hiện \(k/n\), nên trung bình mẫu cũng là một ước lượng không chệch của \(\mu\).

Lấy mẫu không hoàn lại thường có phương sai nhỏ hơn lấy mẫu có hoàn lại vì các phần tử không bị chọn lặp. Với phương sai tổng thể hữu hạn được định nghĩa là:

\[
S^2=\frac1{n-1}\sum_{i=1}^{n}(x_i-\mu)^2
\]

phương sai của trung bình mẫu không hoàn lại là:

\[
\operatorname{Var}(\bar X)
=\left(1-\frac kn\right)\frac{S^2}{k}
\]

Hệ số \(1-k/n\) được gọi là hiệu chỉnh tổng thể hữu hạn. Khi \(k=n\), phương sai bằng 0 vì mẫu chính là toàn bộ tổng thể.

## 15. Lỗi thường gặp khi dùng phân bố đều và lấy mẫu

**Nhầm chọn đều chỉ số với chọn đều hoán vị.** Mỗi lần chọn một chỉ số đều không bảo đảm kết quả cuối là hoán vị đồng xác suất. Cần chứng minh số chuỗi lựa chọn dẫn đến từng hoán vị như nhau.

**Dùng phép modulo gây thiên lệch.** Nếu miền đầu ra của bộ sinh không chia hết cho số lựa chọn, các phần dư có thể không đồng xác suất. Dùng hàm sinh số nguyên đều hoặc rejection sampling.

**Nhầm lấy mẫu có hoàn lại và không hoàn lại.** Hai mô hình có xác suất trùng lặp và phương sai khác nhau. Phải xác định yêu cầu trước khi chọn thuật toán.

**Sắp xếp theo khóa ngẫu nhiên mà bỏ qua va chạm.** Khóa trùng có thể làm thứ tự cuối không đồng xác suất.

**Coi các lần chọn không hoàn lại là độc lập.** Sau mỗi lần chọn, tập ứng viên thay đổi. Các sự kiện chọn phần tử vì vậy phụ thuộc nhau.

**Dùng giả định đầu vào ngẫu nhiên mà không nói rõ phân bố.** Kết quả trung bình phụ thuộc cách sinh dữ liệu. Nếu dữ liệu thực tế có cấu trúc, mô hình hoán vị đều có thể không phù hợp.

**Nhầm kỳ vọng với bảo đảm từng lần chạy.** Kỳ vọng thời gian \(O(n\log n)\) không loại trừ một số lần chạy chậm hơn đáng kể.

**Không đặt seed khi cần tái lập thực nghiệm.** Một seed cố định giúp lặp lại cùng chuỗi giả ngẫu nhiên trong thử nghiệm. Khi đo hiệu năng, nên lưu seed và kích thước dữ liệu để có thể tái hiện kết quả.

## 16. Quy trình phân tích một thuật toán có yếu tố ngẫu nhiên

1. **Xác định không gian mẫu.** Liệt kê những kết quả ngẫu nhiên có thể xảy ra.
2. **Nêu phân bố.** Xác nhận mỗi kết quả có xác suất bằng nhau hay có trọng số khác nhau.
3. **Xác định nguồn ngẫu nhiên.** Đầu vào được xáo trộn hay thuật toán tự rút thăm.
4. **Kiểm tra tính đồng xác suất.** Chứng minh thuật toán lấy mẫu hoặc xáo trộn tạo đúng phân bố yêu cầu.
5. **Định nghĩa biến ngẫu nhiên cần đo.** Ví dụ số phép so sánh, số nghịch thế, số lần thay thế trong reservoir.
6. **Dùng biến chỉ thị khi phù hợp.** Biểu diễn tổng thao tác thành tổng các sự kiện có xác suất dễ tính.
7. **Tính kỳ vọng.** Dùng tính tuyến tính của kỳ vọng; không cần giả định độc lập nếu chỉ tính kỳ vọng của tổng.
8. **Phân biệt kỳ vọng và trường hợp xấu nhất.** Ghi rõ kết quả là expected, average-case hay worst-case.
9. **Tính chi phí của bộ sinh ngẫu nhiên.** Nếu thao tác sinh số ngẫu nhiên không phải \(O(1)\), cộng chi phí tương ứng.
10. **Kiểm tra tính tái lập và chất lượng mẫu.** Ghi seed khi thử nghiệm và xác minh thuật toán lấy mẫu không bị lệch.

## 17. Bài tập tự luyện

1. Chọn đều một số nguyên từ 3 đến 12. Tính xác suất chọn được số chẵn và kỳ vọng của số được chọn.
2. Với \(n=4\), Fisher–Yates có bao nhiêu chuỗi lựa chọn và xác suất tạo ra mỗi hoán vị là bao nhiêu?
3. Vì sao đổi mỗi vị trí với một chỉ số ngẫu nhiên trong toàn mảng không tạo hoán vị đồng xác suất?
4. Lấy mẫu có hoàn lại \(k\) lần từ \(n\) phần tử. Tính xác suất một phần tử cụ thể không xuất hiện và xác suất nó xuất hiện ít nhất một lần.
5. Lấy mẫu không hoàn lại \(k\) phần tử từ \(n\). Chứng minh xác suất một phần tử cụ thể được chọn là \(k/n\).
6. Mô tả cách dùng Fisher–Yates từng phần để lấy 5 phần tử không trùng từ một mảng 100 phần tử. Phân tích thời gian và bộ nhớ.
7. Giải thích vì sao reservoir sampling vẫn tạo mẫu đồng xác suất khi không biết trước độ dài luồng.
8. Một hoán vị ngẫu nhiên gồm \(n\) khóa phân biệt. Hãy tính kỳ vọng số nghịch thế bằng biến chỉ thị.
9. Trong quicksort chọn pivot ngẫu nhiên, vì sao xác suất một cặp khóa được so sánh là \(2/(j-i+1)\)?
10. Nêu điểm khác nhau giữa phân tích trung bình theo đầu vào ngẫu nhiên và phân tích kỳ vọng của một thuật toán ngẫu nhiên.

Phân bố đều xác định mọi kết quả trong một tập hữu hạn có cùng xác suất. Fisher–Yates dùng lựa chọn đều trên đoạn chưa cố định để tạo hoán vị đồng xác suất; lấy mẫu có hoàn lại cho phép trùng lặp, còn lấy mẫu không hoàn lại chọn các tập con với xác suất bằng nhau. Khi phân tích thuật toán, biến chỉ thị và tính tuyến tính của kỳ vọng giúp tính số thao tác trung bình mà không cần mô tả toàn bộ phân bố. Mọi kết luận xác suất đều phải nêu rõ không gian mẫu, giả định phân bố và nguồn ngẫu nhiên.
