# Trường hợp tốt nhất, xấu nhất và trung bình

Một thuật toán có thể thực hiện số thao tác rất khác nhau trên những đầu vào có cùng kích thước. Chẳng hạn, tìm một giá trị ở đầu dãy có thể kết thúc ngay, trong khi tìm một giá trị ở cuối dãy hoặc không có trong dãy có thể buộc thuật toán phải kiểm tra tất cả phần tử. Vì vậy, khi phân tích thuật toán, ta cần xác định chi phí được tổng hợp trên các đầu vào cùng kích thước như thế nào.

Ba cách phân tích thường gặp là **trường hợp tốt nhất (best case)**, **trường hợp xấu nhất (worst case)** và **trường hợp trung bình (average case)**. Chúng không phải ba ký hiệu tiệm cận. Chúng xác định ba hàm chi phí khác nhau từ hành vi của thuật toán trên tập đầu vào. Sau khi xây dựng hàm chi phí, ta mới dùng \(O\), \(\Omega\) hoặc \(\Theta\) để mô tả tốc độ tăng của hàm đó.

## 1. Bắt đầu từ chi phí trên từng đầu vào

Giả sử \(A\) là một thuật toán, \(x\) là một đầu vào hợp lệ và \(C_A(x)\) là chi phí khi chạy \(A\) trên \(x\). Chi phí có thể là:

- Số phép so sánh giữa các khóa.
- Số phép toán cơ bản trong mô hình RAM.
- Số lần truy cập bộ nhớ hoặc số khối I/O.
- Thời gian chạy theo một mô hình hoặc môi trường đã xác định.
- Lượng bộ nhớ phụ mà thuật toán sử dụng.

Phải chọn đại lượng đo trước khi kết luận thuật toán nhanh hay chậm. Ví dụ, một thuật toán có thể thực hiện ít phép so sánh nhưng lại di chuyển nhiều dữ liệu. Hai loại chi phí này không thể thay thế cho nhau nếu chưa nêu mô hình.

Với mỗi kích thước đầu vào \(n\), gọi \(I_n\) là tập tất cả đầu vào hợp lệ có kích thước \(n\). Ta xây dựng ba hàm chi phí:

**Trường hợp tốt nhất:**

\[
T_{\mathrm{best}}(n)=\min_{x\in I_n} C_A(x).
\]

Đây là chi phí nhỏ nhất thuật toán có thể đạt trên một đầu vào kích thước \(n\).

**Trường hợp xấu nhất:**

\[
T_{\mathrm{worst}}(n)=\max_{x\in I_n} C_A(x).
\]

Đây là chi phí lớn nhất trong tất cả đầu vào hợp lệ có kích thước \(n\).

**Trường hợp trung bình:**

Nếu đã xác định một phân phối xác suất \(p_n(x)\) trên \(I_n\), chi phí trung bình là:

\[
T_{\mathrm{avg}}(n)
=\sum_{x\in I_n}p_n(x)C_A(x).
\]

Nếu mọi đầu vào trong \(I_n\) có xác suất bằng nhau và tập này hữu hạn, công thức trở thành:

\[
T_{\mathrm{avg}}(n)
=\frac{1}{|I_n|}\sum_{x\in I_n}C_A(x).
\]

Ba hàm đều mô tả cùng một thuật toán, nhưng tổng hợp chi phí theo những cách khác nhau. Trường hợp trung bình cần có phân phối đầu vào; nếu không nêu phân phối, kết quả trung bình chưa được xác định đầy đủ.

## 2. Trường hợp tốt nhất: đầu vào thuận lợi nhất

Trường hợp tốt nhất xét đầu vào có chi phí nhỏ nhất trong tập đầu vào hợp lệ cùng kích thước. Nó cho biết thuật toán có thể làm tốt đến mức nào khi dữ liệu thuận lợi.

Ví dụ, tìm kiếm tuyến tính kiểm tra lần lượt các phần tử của dãy cho đến khi tìm thấy khóa \(x\), hoặc đến khi hết dãy.

~~~python
def linear_search(a, x):
    for i, value in enumerate(a):
        if value == x:
            return i
    return -1
~~~

Giả sử dãy có \(n\) phần tử và ta đếm phép so sánh khóa.

Nếu \(x\) nằm ở phần tử đầu tiên, thuật toán chỉ cần một phép so sánh. Với \(n\ge1\):

\[
T_{\mathrm{best}}(n)=1=\Theta(1).
\]

Đây là trường hợp tốt nhất vì không thể tìm thấy phần tử bằng ít hơn một phép so sánh trong thuật toán này.

Trường hợp tốt nhất hữu ích khi đánh giá lợi ích tối đa của dữ liệu thuận lợi hoặc khả năng tận dụng một điều kiện đặc biệt. Tuy nhiên, nó không bảo đảm rằng các đầu vào thông thường sẽ có chi phí thấp như vậy. Nếu chỉ công bố trường hợp tốt nhất, người đọc có thể đánh giá quá lạc quan về hiệu năng.

## 3. Trường hợp xấu nhất: đầu vào tốn kém nhất

Trường hợp xấu nhất lấy chi phí lớn nhất trên tất cả đầu vào hợp lệ có cùng kích thước. Đây là cách phân tích quan trọng khi cần một bảo đảm không phụ thuộc vào việc đầu vào có thuận lợi hay không.

Với tìm kiếm tuyến tính, trường hợp xấu nhất xảy ra khi:

- \(x\) nằm ở phần tử cuối cùng; hoặc
- \(x\) không xuất hiện trong dãy.

Trong cả hai tình huống, thuật toán phải kiểm tra đủ \(n\) phần tử. Do đó:

\[
T_{\mathrm{worst}}(n)=n=\Theta(n).
\]

Cận xấu nhất cho biết số phép so sánh không vượt quá \(n\) trên mọi dãy có \(n\) phần tử. Nó cung cấp một bảo đảm về mức chi phí tối đa của thuật toán trong miền đầu vào đã định nghĩa.

Trường hợp xấu nhất thường được dùng khi:

- Hệ thống cần giới hạn thời gian hoặc tài nguyên trong mọi tình huống hợp lệ.
- Đầu vào có thể do người dùng hoặc đối thủ lựa chọn.
- Ta cần đánh giá nguy cơ suy giảm hiệu năng khi dữ liệu có cấu trúc bất lợi.
- Muốn chứng minh một giới hạn trên độc lập với phân phối dữ liệu.

Cận xấu nhất có thể bảo thủ so với hành vi thường gặp, nhưng nó không cần giả định đầu vào xuất hiện theo một phân phối cụ thể.

## 4. Trường hợp trung bình: cần nêu phân phối đầu vào

Trường hợp trung bình tính kỳ vọng chi phí khi đầu vào được chọn theo một phân phối xác suất. Nó trả lời câu hỏi: nếu dữ liệu xuất hiện theo mô hình đã giả định, chi phí trung bình của thuật toán theo mô hình đó là bao nhiêu?

Xét lại tìm kiếm tuyến tính. Giả sử:

- Dãy có \(n\) phần tử.
- Khóa cần tìm chắc chắn xuất hiện.
- Vị trí xuất hiện của khóa có xác suất bằng nhau ở mọi vị trí.

Nếu khóa ở vị trí thứ \(i\), thuật toán cần \(i\) phép so sánh. Vì mỗi vị trí có xác suất \(1/n\):

\[
\begin{aligned}
T_{\mathrm{avg}}(n)
&=\frac{1}{n}(1+2+\cdots+n)\\
&=\frac{1}{n}\cdot\frac{n(n+1)}{2}\\
&=\frac{n+1}{2}\\
&=\Theta(n).
\end{aligned}
\]

Nếu khóa không xuất hiện với một xác suất nhất định, ta phải bổ sung trường hợp không tìm thấy vào phân phối. Khi không tìm thấy, thuật toán cần \(n\) phép so sánh. Giá trị trung bình mới phụ thuộc vào xác suất có mặt và xác suất của từng vị trí.

Ví dụ này cho thấy không thể nói “trường hợp trung bình của tìm kiếm tuyến tính là \((n+1)/2\)” mà không nêu giả định khóa chắc chắn có mặt và vị trí xuất hiện đồng xác suất.

### Phân phối có ảnh hưởng đến kết luận

Giả sử khóa thường xuất hiện gần đầu dãy. Khi xác suất của các vị trí đầu lớn hơn, chi phí trung bình có thể nhỏ hơn trường hợp phân phối đều. Nếu khóa thường nằm cuối dãy hoặc thường không xuất hiện, chi phí trung bình có thể tiến gần \(n\).

Vì vậy, trường hợp trung bình không phải một thuộc tính duy nhất của thuật toán. Nó là kết quả của thuật toán kết hợp với mô hình xác suất của đầu vào.

## 5. Ví dụ: ba trường hợp của Insertion Sort

Insertion Sort duy trì một đoạn đầu đã sắp xếp. Ở mỗi lượt, thuật toán lấy phần tử kế tiếp và chèn nó vào đúng vị trí trong đoạn đã sắp xếp bằng cách dịch các phần tử lớn hơn sang phải.

~~~python
def insertion_sort(a):
    for i in range(1, len(a)):
        key = a[i]
        j = i - 1

        while j >= 0 and a[j] > key:
            a[j + 1] = a[j]
            j -= 1

        a[j + 1] = key
~~~

Ta đếm số phép so sánh giữa các khóa và giả sử các khóa phân biệt.

**Trường hợp tốt nhất:** dãy đã được sắp xếp tăng dần. Ở mỗi lượt, phép so sánh với phần tử đứng trước thất bại ngay. Có \(n-1\) phép so sánh:

\[
T_{\mathrm{best}}(n)=n-1=\Theta(n).
\]

**Trường hợp xấu nhất:** dãy được sắp xếp giảm dần. Khi chèn phần tử ở vị trí \(i\), thuật toán so sánh nó với toàn bộ \(i\) phần tử đứng trước. Tổng số phép so sánh là:

\[
\begin{aligned}
T_{\mathrm{worst}}(n)
&=1+2+\cdots+(n-1)\\
&=\frac{n(n-1)}2\\
&=\Theta(n^2).
\end{aligned}
\]

**Trường hợp trung bình:** giả sử mọi hoán vị của \(n\) khóa phân biệt đều có xác suất như nhau. Số nghịch thế của một hoán vị là số cặp vị trí \(i<j\) mà phần tử ở vị trí \(i\) lớn hơn phần tử ở vị trí \(j\). Mỗi cặp có xác suất \(1/2\) tạo thành nghịch thế, nên số nghịch thế kỳ vọng là:

\[
\mathbb{E}[\mathrm{Inv}]
=\frac12\binom{n}{2}
=\frac{n(n-1)}4.
\]

Insertion Sort dịch một phần tử qua mỗi nghịch thế. Do đó số lần dịch kỳ vọng có bậc \(\Theta(n^2)\); số phép so sánh cũng có bậc \(\Theta(n^2)\). Ta kết luận:

\[
T_{\mathrm{avg}}(n)=\Theta(n^2)
\]

theo phân phối hoán vị đồng xác suất.

Tổng hợp:

| Trường hợp | Giả định đầu vào | Số phép so sánh |
|---|---|---|
| Tốt nhất | Dãy đã tăng dần | \(\Theta(n)\) |
| Xấu nhất | Dãy giảm dần, khóa phân biệt | \(\Theta(n^2)\) |
| Trung bình | Hoán vị đồng xác suất của các khóa phân biệt | \(\Theta(n^2)\) |

Cùng một thuật toán có thể có các tốc độ tăng khác nhau tùy cách chọn đầu vào. Trong ví dụ này, trường hợp trung bình có cùng bậc với trường hợp xấu nhất, nhưng điều đó không đúng với mọi thuật toán.

## 6. Trường hợp trung bình và kỳ vọng của thuật toán ngẫu nhiên

Cần phân biệt hai tình huống:

**Thuật toán xác định, đầu vào ngẫu nhiên:** thuật toán không tự tung đồng xu, nhưng dữ liệu được lấy theo một phân phối xác suất. Ta lấy kỳ vọng theo đầu vào.

**Thuật toán ngẫu nhiên, đầu vào cố định:** thuật toán tự đưa ra lựa chọn ngẫu nhiên, ví dụ chọn pivot ngẫu nhiên. Ta lấy kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán.

Với thuật toán ngẫu nhiên, có thể ký hiệu chi phí là \(C_A(x,r)\), trong đó \(x\) là đầu vào và \(r\) là kết quả ngẫu nhiên. Kỳ vọng trên một đầu vào cố định là:

\[
\mathbb{E}_{r}[C_A(x,r)].
\]

Nếu cần bảo đảm kỳ vọng cho mọi đầu vào kích thước \(n\), ta xét:

\[
\max_{x\in I_n}\mathbb{E}_{r}[C_A(x,r)].
\]

Quick Sort chọn pivot ngẫu nhiên có số phép so sánh kỳ vọng \(O(n\log n)\) trên mọi đầu vào cố định gồm các khóa phân biệt, theo cách phân hoạch chuẩn. Nhưng một chuỗi lựa chọn pivot bất lợi vẫn có thể dẫn đến \(\Theta(n^2)\) phép so sánh. Vì vậy, kỳ vọng thấp không đồng nghĩa mọi lần chạy đều có chi phí thấp.

Khi trình bày kết quả, cần nói rõ kỳ vọng được lấy theo đầu vào, theo lựa chọn ngẫu nhiên của thuật toán hay theo cả hai.

## 7. So sánh ba cách phân tích

| Tiêu chí | Tốt nhất | Xấu nhất | Trung bình |
|---|---|---|---|
| Cách chọn chi phí | Lấy giá trị nhỏ nhất | Lấy giá trị lớn nhất | Lấy kỳ vọng theo phân phối đầu vào |
| Câu hỏi trả lời | Đầu vào thuận lợi nhất tốn bao nhiêu? | Đầu vào bất lợi nhất tốn bao nhiêu? | Theo phân phối giả định, chi phí trung bình là bao nhiêu? |
| Cần phân phối xác suất? | Không | Không | Có |
| Mức bảo đảm | Không đại diện cho mọi đầu vào | Bảo đảm trên mọi đầu vào hợp lệ | Phụ thuộc phân phối đã chọn |
| Dùng khi | Đánh giá lợi ích tối đa của dữ liệu thuận lợi | Đặt giới hạn tài nguyên và đánh giá rủi ro | Mô hình đầu vào có cơ sở và cần dự báo hành vi trung bình |

Không có cách phân tích nào thay thế hoàn toàn hai cách còn lại. Một đánh giá tốt thường xem xét nhiều trường hợp nếu chúng trả lời những câu hỏi khác nhau.

## 8. Liên hệ với Big O, Ω và Θ

Sau khi xác định hàm chi phí, ta mới mô tả tốc độ tăng của nó bằng ký hiệu tiệm cận.

- \(O(g(n))\) là cận trên tiệm cận của hàm đang xét.
- \(\Omega(g(n))\) là cận dưới tiệm cận.
- \(\Theta(g(n))\) là cận chặt, nghĩa là đồng thời có cận trên và cận dưới cùng bậc.

Ví dụ với Insertion Sort:

\[
T_{\mathrm{best}}(n)=\Theta(n),
\qquad
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

Ta cũng có thể viết \(T_{\mathrm{best}}(n)=O(n^2)\), nhưng đây là cận trên lỏng. Big O không tự cho biết hàm bên trái là best case hay worst case.

Tương tự, một phát biểu như “Quick Sort có \(O(n\log n)\)” chưa đủ rõ. Cần nói đó là số phép so sánh kỳ vọng của phiên bản chọn pivot ngẫu nhiên, hay cận trên của một hàm chi phí khác.

## 9. Phân biệt phân tích trung bình với phân tích khấu hao

Trường hợp trung bình dựa trên phân phối xác suất của đầu vào. Phân tích khấu hao (amortized analysis) lại xem xét tổng chi phí của một chuỗi thao tác và phân bổ chi phí đó cho từng thao tác, thường không cần giả định xác suất.

Ví dụ, mảng động đôi khi phải cấp phát vùng nhớ mới và sao chép các phần tử khi dung lượng đầy. Một lần thêm phần tử có thể tốn \(O(n)\), nhưng với chiến lược tăng dung lượng theo hệ số cố định, chi phí khấu hao của thao tác thêm là \(O(1)\) trên chuỗi thao tác.

Kết luận khấu hao không có nghĩa “mỗi thao tác thường chạy trong hằng số thời gian theo xác suất”. Nó là một bảo đảm về tổng chi phí trên mọi chuỗi thao tác được xét trong chứng minh. Trường hợp trung bình và khấu hao có thể cùng cho ra một chi phí trung bình theo cách nói thông thường, nhưng nền tảng lập luận khác nhau.

## 10. Cách chọn trường hợp phân tích trong thực tế

Khi phân tích một thuật toán, có thể đi theo các bước:

1. **Xác định miền đầu vào:** đầu vào hợp lệ gồm những gì, kích thước \(n\) được đo như thế nào?
2. **Chọn đại lượng chi phí:** phép so sánh, thao tác RAM, thời gian, bộ nhớ hay I/O?
3. **Viết chi phí theo từng đầu vào:** xác định \(C_A(x)\) trước khi tổng hợp.
4. **Chọn câu hỏi cần trả lời:** quan tâm mức chi phí tối đa, mức tốt nhất hay hành vi trung bình theo một mô hình dữ liệu?
5. **Nếu xét trung bình, nêu phân phối:** giải thích vì sao phân phối đó đại diện cho môi trường sử dụng.
6. **Phân tích hàm đã chọn:** dùng đếm thao tác, tổng, hệ thức truy hồi hoặc xác suất để tìm hàm chi phí.
7. **Dùng ký hiệu tiệm cận:** ghi rõ \(O\), \(\Omega\) hay \(\Theta\), và gắn với đúng hàm best, worst hoặc average.
8. **Nêu giới hạn:** chỉ ra kết luận có phụ thuộc vào thứ tự dữ liệu, phân phối, giả định ngẫu nhiên hay mô hình tính toán nào.

Ví dụ, nếu đang xây dựng dịch vụ tìm kiếm trực tuyến, cận xấu nhất giúp đặt giới hạn cho truy vấn tốn kém. Nếu biết dữ liệu và vị trí truy vấn có phân phối ổn định, trường hợp trung bình có thể giúp dự báo tải thường gặp. Nếu đầu vào có thể do người dùng không tin cậy kiểm soát, chỉ dựa vào trung bình có thể bỏ qua những tình huống gây quá tải.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Trường hợp tốt nhất là Big O, trường hợp xấu nhất là Big Omega. | Best/worst là cách định nghĩa hàm chi phí; \(O\) và \(\Omega\) là các quan hệ cận áp dụng cho hàm đó. |
| Trường hợp trung bình luôn là trung bình cộng của mọi đầu vào. | Chỉ đúng khi mọi đầu vào trong tập đang xét đồng xác suất; nói chung phải dùng phân phối đã nêu. |
| Trường hợp xấu nhất là tình huống hiếm nhất. | Worst case là đầu vào có chi phí lớn nhất, không phụ thuộc xác suất xuất hiện. |
| Kết quả trung bình thấp nghĩa là mọi đầu vào đều nhanh. | Một số đầu vào vẫn có thể rất tốn kém dù kỳ vọng thấp. |
| Kỳ vọng của thuật toán ngẫu nhiên giống trường hợp trung bình của dữ liệu. | Một bên lấy kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán; bên kia lấy theo phân phối đầu vào. |
| Chi phí khấu hao là chi phí kỳ vọng. | Khấu hao phân bổ tổng chi phí của chuỗi thao tác bằng lập luận tất định hoặc thế năng, không cần phân phối xác suất. |
| Một thuật toán chỉ có một độ phức tạp duy nhất. | Thuật toán có thể có nhiều hàm chi phí theo đại lượng đo và cách chọn trường hợp phân tích. |

Khi đọc một kết quả phân tích, hãy hỏi trước hàm chi phí được xây dựng từ những đầu vào nào và có dùng phân phối xác suất hay không. Sau đó mới diễn giải ký hiệu tiệm cận. Việc tách rõ trường hợp tốt nhất, xấu nhất và trung bình giúp đánh giá thuật toán đúng với yêu cầu: khả năng đạt được khi thuận lợi, giới hạn phải chịu trong tình huống bất lợi và chi phí dự kiến dưới những giả định dữ liệu cụ thể.
