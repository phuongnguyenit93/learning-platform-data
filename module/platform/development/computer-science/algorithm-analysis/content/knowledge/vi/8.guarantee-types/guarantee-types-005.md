# Phân biệt trung bình theo đầu vào với kỳ vọng theo lựa chọn ngẫu nhiên

Khi phân tích thuật toán, ta thường gặp những phát biểu như “thời gian trung bình là \(O(n\log n)\)” hoặc “thời gian kỳ vọng là \(O(n\log n)\)”. Hai cách nói này đều dùng phép lấy trung bình, nhưng có thể đang lấy trung bình trên hai nguồn ngẫu nhiên khác nhau. Một cách lấy trung bình trên **các đầu vào có thể xuất hiện**; cách còn lại lấy trung bình trên **các lựa chọn ngẫu nhiên mà thuật toán tự thực hiện**.

Phân biệt hai nguồn này giúp ta hiểu đúng điều kiện của một bảo đảm hiệu năng. Một thuật toán xác định có thể nhanh trung bình vì các đầu vào thường gặp có cấu trúc thuận lợi. Một thuật toán ngẫu nhiên có thể có thời gian kỳ vọng thấp ngay cả khi đầu vào được cố định trước, vì các lần chạy khác nhau chọn những quyết định ngẫu nhiên khác nhau.

Sau bài học, người học có thể:

- Xác định đại lượng nào được lấy trung bình trong phân tích trường hợp trung bình và phân tích thời gian kỳ vọng.
- Viết mô hình xác suất cho đầu vào ngẫu nhiên và cho lựa chọn ngẫu nhiên nội bộ của thuật toán.
- Giải thích vì sao một thuật toán có thời gian kỳ vọng tốt vẫn có thể có lần chạy rất chậm.
- Đọc và trình bày một bảo đảm hiệu năng cùng với giả định phân phối hoặc giả định ngẫu nhiên tương ứng.

## 1. Hai nguồn ngẫu nhiên khác nhau

Để phân tích thời gian chạy, trước hết xác định kích thước đầu vào \(n\). Gọi \(x\) là một đầu vào cụ thể và \(T(x)\) là thời gian chạy của thuật toán trên đầu vào đó.

Với **thuật toán xác định**, cùng một đầu vào luôn dẫn đến cùng một quá trình thực thi (bỏ qua các yếu tố hệ thống bên ngoài). Vì vậy, thời gian chạy là hàm của đầu vào: \(T(x)\). Nếu đầu vào được chọn từ một phân phối xác suất \(D_n\), thời gian chạy trở thành một biến ngẫu nhiên do chính việc chọn đầu vào tạo ra. Giá trị trung bình là:

\[
\mathbb{E}_{X\sim D_n}[T(X)]
=\sum_{x} \Pr[X=x]\,T(x).
\]

Đây là **thời gian trường hợp trung bình theo đầu vào** (*average-case running time*). Phép lấy trung bình nằm trên không gian các đầu vào, với phân phối \(D_n\) đã chọn.

Với **thuật toán ngẫu nhiên**, cùng một đầu vào \(x\) có thể dẫn đến các lần chạy khác nhau vì thuật toán tung đồng xu, chọn pivot, lấy mẫu hoặc dùng hàm băm được chọn ngẫu nhiên. Gọi \(R\) là toàn bộ lựa chọn ngẫu nhiên nội bộ và \(T(x,R)\) là thời gian chạy. Khi cố định đầu vào \(x\), thời gian kỳ vọng là:

\[
\mathbb{E}_{R}[T(x,R)].
\]

Đây là **thời gian chạy kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán** (*expected running time*). Phép lấy trung bình nằm trên các kết quả ngẫu nhiên nội bộ, trong khi đầu vào \(x\) được giữ cố định.

Hai biểu thức có dạng kỳ vọng giống nhau, nhưng biến ngẫu nhiên khác nhau:

| Khía cạnh | Trung bình theo đầu vào | Kỳ vọng theo lựa chọn ngẫu nhiên |
|---|---|---|
| Điều được lấy ngẫu nhiên | Đầu vào \(X\) | Lựa chọn nội bộ \(R\) |
| Điều kiện được giữ cố định | Thuật toán xác định và mô hình phân phối đầu vào | Một đầu vào cụ thể \(x\) |
| Ký hiệu điển hình | \(\mathbb{E}_{X\sim D_n}[T(X)]\) | \(\mathbb{E}_{R}[T(x,R)]\) |
| Câu hỏi | Với phân phối đầu vào đã nêu, thuật toán chạy trung bình bao lâu? | Trên đầu vào này, qua các lựa chọn ngẫu nhiên, thuật toán chạy trung bình bao lâu? |

Vì vậy, từ “trung bình” hoặc “kỳ vọng” đứng riêng chưa đủ để mô tả một bảo đảm. Ta cần nói rõ trung bình trên đối tượng nào và theo phân phối nào.

## 2. Trung bình theo đầu vào: thuật toán xác định và phân phối dữ liệu

Phân tích trường hợp trung bình thường dùng khi thuật toán xác định nhưng ta có một mô hình về cách dữ liệu xuất hiện. Mô hình đó có thể là phân phối đều, phân phối theo tần suất quan sát, hoặc một phân phối được xây dựng để đại diện cho môi trường sử dụng.

### Ví dụ: tìm kiếm tuyến tính

Giả sử một mảng có \(n\) phần tử và thuật toán tìm kiếm tuyến tính kiểm tra lần lượt từ đầu mảng. Nếu khóa cần tìm chắc chắn có trong mảng và vị trí của nó phân bố đều trên \(n\) vị trí, số phép so sánh \(C\) có thể nhận các giá trị \(1,2,\ldots,n\), mỗi giá trị có xác suất \(1/n\). Khi đó:

\[
\mathbb{E}[C]
=\frac{1}{n}\sum_{i=1}^{n}i
=\frac{n+1}{2}
=\Theta(n).
\]

Đây là kết quả trung bình **do giả định vị trí khóa được phân bố đều**. Nếu khóa luôn nằm ở cuối mảng, thuật toán thực hiện \(n\) phép so sánh. Nếu khóa không có trong mảng, thuật toán cũng phải kiểm tra đủ \(n\) phần tử.

Phân phối khác có thể tạo ra kết quả khác. Nếu vị trí khóa là \(i\) với xác suất \(p_i\), trong đó \(\sum_{i=1}^{n}p_i=1\), thì:

\[
\mathbb{E}[C]=\sum_{i=1}^{n}i\,p_i.
\]

Chẳng hạn, nếu các phần tử ở đầu mảng được truy vấn thường xuyên hơn, số phép so sánh trung bình có thể nhỏ hơn đáng kể so với trường hợp phân phối đều. Một cấu trúc dữ liệu hoặc thuật toán được tối ưu cho phân phối truy vấn đó có thể đem lại lợi ích thực tế, nhưng lợi ích phụ thuộc vào việc phân phối đã mô tả có đại diện cho tải sử dụng hay không.

### Ví dụ: Quicksort với pivot cố định

Xét Quicksort luôn chọn phần tử đầu tiên làm pivot. Với một đầu vào đã sắp xếp, nếu pivot liên tục là phần tử nhỏ nhất hoặc lớn nhất, hai nhánh phân hoạch có kích thước gần \(0\) và \(n-1\). Tổng số phép so sánh khi đó có bậc \(\Theta(n^2)\).

Tuy nhiên, nếu đầu vào là một hoán vị được chọn đều trong tất cả \(n!\) hoán vị của cùng một tập khóa phân biệt, vị trí tương đối của phần tử đầu tiên là ngẫu nhiên. Thời gian trung bình trên phân phối hoán vị này có bậc \(\Theta(n\log n)\). Thuật toán vẫn là thuật toán xác định; sự ngẫu nhiên nằm trong giả định về đầu vào.

Kết quả trên không có nghĩa Quicksort pivot cố định chạy trong \(\Theta(n\log n)\) trên mọi đầu vào. Nếu dữ liệu thực tế thường đã gần được sắp xếp theo thứ tự bất lợi, phân phối đều trên các hoán vị có thể là mô hình không phù hợp.

## 3. Thời gian kỳ vọng: đầu vào cố định và quyết định ngẫu nhiên

Thuật toán ngẫu nhiên chủ động sử dụng ngẫu nhiên trong quá trình chạy. Khi phân tích thời gian kỳ vọng, ta có thể xem đầu vào \(x\) đã được đối thủ hoặc người dùng cố định; sau đó chỉ lấy trung bình trên các kết quả của bộ sinh số ngẫu nhiên.

Một bảo đảm thường được quan tâm có dạng:

\[
\forall x,\qquad \mathbb{E}_{R}[T(x,R)]\leq c\,f(n),
\]

trong đó \(c\) là hằng số và \(n\) là kích thước của \(x\). Lượng từ “với mọi \(x\)” cho biết đầu vào không cần tuân theo một phân phối thuận lợi nào. Kỳ vọng được tính riêng cho từng đầu vào cố định.

### Ví dụ: Quicksort chọn pivot ngẫu nhiên

Xét Quicksort chọn đều một phần tử trong đoạn hiện tại làm pivot ở mỗi bước. Với một mảng gồm \(n\) khóa phân biệt, thứ tự đầu vào có thể được cố định tùy ý. Các lựa chọn pivot ngẫu nhiên làm thay đổi cây đệ quy và số phép so sánh giữa những lần chạy.

Ta có thể tính kỳ vọng số phép so sánh bằng cách xét từng cặp khóa. Sau khi sắp xếp các khóa theo thứ tự tăng dần, gọi cặp đang xét là khóa ở hạng \(i\) và \(j\), với \(i<j\). Hai khóa này được so sánh khi và chỉ khi một trong hai trở thành pivot đầu tiên được chọn trong đoạn khóa có hạng từ \(i\) đến \(j\). Có \(j-i+1\) khóa trong đoạn đó và mỗi khóa có cơ hội như nhau được chọn đầu tiên, nên:

\[
\Pr[\text{cặp }(i,j)\text{ được so sánh}]
=\frac{2}{j-i+1}.
\]

Theo tính tuyến tính của kỳ vọng, tổng số phép so sánh kỳ vọng bằng tổng xác suất trên mọi cặp:

\[
\begin{aligned}
\mathbb{E}[C_n]
&=\sum_{1\leq i<j\leq n}\frac{2}{j-i+1}\\
&=2(n+1)H_n-4n\\
&=\Theta(n\log n),
\end{aligned}
\]

trong đó \(H_n=1+\frac12+\cdots+\frac1n\) là số điều hòa thứ \(n\), có giá trị xấp xỉ \(\ln n+\gamma\). Kết quả này đúng với từng đầu vào cố định gồm các khóa phân biệt; kỳ vọng đến từ việc chọn pivot.

Một lần chạy cụ thể vẫn có thể chọn pivot rất bất lợi và thực hiện \(\Theta(n^2)\) phép so sánh. Kết quả \(\Theta(n\log n)\) mô tả giá trị kỳ vọng qua các lần chạy, không khẳng định mọi lần chạy đều có thời gian đó.

## 4. Đặt hai cách phân tích cạnh nhau

Hai phiên bản Quicksort sau đây minh họa rõ sự khác nhau:

| Phiên bản | Thuật toán | Nguồn tạo ra phép lấy trung bình | Kết quả thường được nêu |
|---|---|---|---|
| Pivot đầu tiên | Xác định | Phân phối đầu vào, ví dụ hoán vị đều | Thời gian trung bình theo đầu vào là \(\Theta(n\log n)\) dưới giả định hoán vị đều |
| Pivot ngẫu nhiên | Ngẫu nhiên | Các lựa chọn pivot trong lúc chạy | Thời gian kỳ vọng là \(\Theta(n\log n)\) với mỗi đầu vào cố định |

Ở phiên bản pivot đầu tiên, nếu thay đổi thứ tự dữ liệu đầu vào thì thời gian chạy thay đổi; nhưng khi đã cố định đầu vào, thuật toán không còn quyết định ngẫu nhiên nào. Ở phiên bản pivot ngẫu nhiên, ngay cả khi giữ nguyên mảng, các lần chạy có thể chọn pivot khác nhau và có thời gian khác nhau.

Hai kết quả có cùng bậc tiệm cận nhưng mang ý nghĩa bảo đảm khác nhau. Bảo đảm trung bình theo đầu vào phụ thuộc vào phân phối dữ liệu. Bảo đảm kỳ vọng của thuật toán ngẫu nhiên phụ thuộc vào cách thuật toán chọn ngẫu nhiên và thường có thể phát biểu cho mọi đầu vào cố định.

## 5. Khi cả đầu vào và thuật toán đều ngẫu nhiên

Trong thực tế, cả hai nguồn ngẫu nhiên có thể cùng tồn tại. Đầu vào \(X\) được lấy từ phân phối \(D_n\), đồng thời thuật toán sử dụng lựa chọn ngẫu nhiên \(R\). Khi đó thời gian chạy là \(T(X,R)\).

Ta có thể phân tích theo hai bước:

\[
\mathbb{E}_{X\sim D_n}\left[\mathbb{E}_{R}[T(X,R)\mid X]\right]
=\mathbb{E}_{X,R}[T(X,R)].
\]

Vế trong lấy kỳ vọng trên các lựa chọn ngẫu nhiên của thuật toán khi đã biết đầu vào. Vế ngoài tiếp tục lấy trung bình trên phân phối đầu vào. Theo quy tắc kỳ vọng có điều kiện, biểu thức này bằng kỳ vọng chung trên cả hai nguồn ngẫu nhiên.

Không nên bỏ mất điều kiện khi viết kết quả. Hai phát biểu dưới đây khác nhau:

- \(\mathbb{E}_{X,R}[T(X,R)]=O(f(n))\): thời gian trung bình theo mô hình kết hợp của đầu vào và lựa chọn ngẫu nhiên.
- \(\max_x\mathbb{E}_{R}[T(x,R)]=O(f(n))\): với từng đầu vào cố định, thời gian kỳ vọng bị chặn bởi cùng một cận; đây là bảo đảm mạnh hơn về phạm vi đầu vào.

Nếu chỉ chứng minh được kỳ vọng theo một phân phối đầu vào, ta không thể tự động kết luận rằng cận đó đúng cho đầu vào xấu nhất. Ngược lại, nếu đã chứng minh được cận kỳ vọng cho mọi đầu vào cố định, lấy trung bình thêm theo bất kỳ phân phối đầu vào hợp lệ nào cũng vẫn giữ được cận đó.

## 6. Thời gian kỳ vọng không đồng nghĩa với thời gian của mọi lần chạy

Kỳ vọng là một đại lượng tổng hợp. Nó không cho biết trực tiếp xác suất một lần chạy vượt quá một ngưỡng cụ thể. Ví dụ, một thuật toán có thời gian kỳ vọng \(O(n\log n)\) vẫn có thể có một số lần chạy mất \(\Theta(n^2)\) thời gian.

Khi ứng dụng cần giới hạn rủi ro của lần chạy riêng lẻ, có thể cần thêm một bảo đảm xác suất cao. Một phát biểu xác suất cao có dạng:

\[
\Pr_R[T(x,R)\leq c f(n)]\geq 1-\delta,
\]

trong đó \(\delta\) là xác suất thất bại hoặc vượt ngưỡng được chấp nhận. Phát biểu này cho biết ít nhất một tỷ lệ xác suất cụ thể của các lần chạy nằm dưới ngưỡng. Nó khác với phát biểu chỉ về kỳ vọng.

Ngoài ra, với thuật toán ngẫu nhiên cần phân biệt thời gian chạy kỳ vọng với xác suất đúng của kết quả. Chẳng hạn, thuật toán Monte Carlo có thể chạy trong thời gian được kiểm soát nhưng trả lời sai với một xác suất nhỏ. Ngược lại, thuật toán Las Vegas luôn trả về kết quả đúng, còn thời gian chạy có thể là biến ngẫu nhiên. Hai thuộc tính “đúng đến mức nào” và “chạy nhanh đến mức nào” cần được phân tích riêng.

## 7. Quy trình đọc và xây dựng một bảo đảm

Khi gặp một phát biểu về thời gian trung bình hoặc thời gian kỳ vọng, hãy lần lượt trả lời các câu hỏi sau:

1. **Đối tượng nào thay đổi giữa các lần quan sát?** Đó là dữ liệu đầu vào, lựa chọn ngẫu nhiên của thuật toán, hay cả hai?
2. **Không gian mẫu là gì?** Liệt kê các đầu vào có thể có hoặc các kết quả ngẫu nhiên mà thuật toán có thể chọn.
3. **Phân phối nào được giả định?** Ví dụ, đầu vào có phân phối đều trên các hoán vị hay pivot được chọn đều từ đoạn hiện tại.
4. **Đầu vào có được cố định trước không?** Nếu bảo đảm được chứng minh cho mọi đầu vào cố định, cần ghi rõ lượng từ “với mọi đầu vào”.
5. **Đại lượng nào được đo?** Có thể là số phép so sánh, số bước, thời gian CPU, số lần truy cập bộ nhớ hoặc chi phí I/O. Không nên thay thế các đại lượng này cho nhau nếu chưa có mô hình phù hợp.
6. **Kết quả là loại bảo đảm nào?** Trường hợp trung bình, kỳ vọng, trường hợp xấu nhất hay xác suất cao?

Một cách trình bày rõ ràng nên có đủ bốn thành phần: thuật toán, đại lượng chi phí, nguồn ngẫu nhiên cùng phân phối của nó, và phạm vi đầu vào mà kết luận áp dụng.

## 8. Những nhầm lẫn thường gặp

**Coi đầu vào ngẫu nhiên như thuật toán ngẫu nhiên.** Một chương trình xác định chạy trên dữ liệu được lấy ngẫu nhiên vẫn là thuật toán xác định. Phép lấy trung bình khi đó mô tả phân phối dữ liệu.

**Tự giả định mọi đầu vào có xác suất như nhau.** Phân phối đều là một giả định cần được nêu và biện minh. Với miền đầu vào lớn hoặc vô hạn, việc chọn phân phối còn cần xác định rõ không gian mẫu và cách đo xác suất.

**Cho rằng thời gian kỳ vọng thấp loại bỏ trường hợp chạy chậm.** Kỳ vọng có thể thấp dù vẫn tồn tại các kết quả ngẫu nhiên rất tốn kém. Muốn kiểm soát xác suất vượt ngưỡng, cần một phân tích xác suất bổ sung.

**Bỏ qua điều kiện “đầu vào cố định”.** Một cận kỳ vọng theo lựa chọn ngẫu nhiên cho mọi đầu vào cố định có ý nghĩa khác với cận chỉ đúng sau khi lấy trung bình theo một phân phối dữ liệu.

**Dùng một kết quả tiệm cận mà không nêu mô hình.** Viết “Quicksort là \(O(n\log n)\)” mà không nói về pivot, đầu vào hoặc loại bảo đảm có thể che giấu trường hợp xấu nhất bậc \(\Theta(n^2)\).

## 9. Bài tập tự kiểm tra

### Bài 1. Tìm kiếm tuyến tính

Một mảng có \(n\) phần tử. Khóa cần tìm luôn tồn tại và vị trí của khóa được chọn đều. Hãy tính số phép so sánh kỳ vọng. Nếu khóa luôn ở vị trí cuối cùng, kết quả thay đổi thế nào?

**Gợi ý:** Gọi \(C\) là số phép so sánh. Trong mô hình phân phối đều, \(C\) nhận các giá trị từ \(1\) đến \(n\) với xác suất bằng nhau.

### Bài 2. Nhận diện nguồn ngẫu nhiên

Một chương trình luôn chọn phần tử đầu tiên làm pivot. Người phân tích lấy trung bình thời gian chạy trên mọi hoán vị đầu vào của cùng một tập khóa. Đây là phân tích trường hợp trung bình hay thời gian kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán? Giải thích.

**Gợi ý:** Xác định xem pivot có được chọn ngẫu nhiên trong chương trình hay không, rồi xác định biến ngẫu nhiên nằm ở đâu.

### Bài 3. Đầu vào cố định, pivot ngẫu nhiên

Một Quicksort chọn pivot đều ở mỗi bước. Mảng đầu vào được cố định trước khi thuật toán chạy. Vì sao thời gian chạy vẫn là biến ngẫu nhiên? Phát biểu “thời gian kỳ vọng là \(O(n\log n)\)” đang lấy trung bình trên điều gì?

**Gợi ý:** So sánh các lần chạy trên cùng mảng nhưng có chuỗi lựa chọn pivot khác nhau.

### Bài 4. Đọc đúng một bảo đảm

Một báo cáo nêu: “Số phép so sánh kỳ vọng không vượt quá \(5n\log_2 n\)”. Hãy liệt kê thông tin còn thiếu để xác định đây là một bảo đảm có ý nghĩa rõ ràng.

**Gợi ý:** Cần biết thuật toán, nguồn ngẫu nhiên, phân phối, phạm vi đầu vào và đại lượng chi phí được đếm.

## 10. Kết luận

Trung bình theo đầu vào và kỳ vọng theo lựa chọn ngẫu nhiên đều dùng xác suất để mô tả hiệu năng, nhưng trả lời hai câu hỏi khác nhau. Trường hợp trung bình đo hiệu năng của thuật toán trên một phân phối đầu vào. Thời gian kỳ vọng đo hiệu năng của thuật toán ngẫu nhiên trên các quyết định ngẫu nhiên của chính nó, thường khi đầu vào đã cố định.

Khi trình bày hoặc sử dụng một kết quả phân tích, hãy ghi rõ nguồn ngẫu nhiên, phân phối, điều kiện đầu vào và loại bảo đảm. Những thông tin đó quyết định kết quả có áp dụng cho dữ liệu thực tế và yêu cầu hiệu năng của hệ thống hay không.
