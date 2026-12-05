# Cận so sánh cho sắp xếp các khóa phân biệt từ \(n!\) hoán vị

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao \(n\) khóa phân biệt có \(n!\) thứ tự đầu vào cần được phân biệt.
- Mô hình hóa một thuật toán sắp xếp dựa trên so sánh bằng cây quyết định nhị phân.
- Chứng minh cây quyết định phải có ít nhất \(n!\) lá.
- Suy ra cận dưới worst-case \(\lceil\log_2(n!)\rceil\) phép so sánh.
- Dùng công thức Stirling để chứng minh cận dưới là \(\Omega(n\log n)\).
- Phân biệt cận dưới worst-case với cận dưới trung bình trên hoán vị đều.
- Hiểu vì sao ngẫu nhiên hóa không loại bỏ cận dưới trong mô hình so sánh chính xác.
- Xác định phạm vi áp dụng và những trường hợp thuật toán không dựa trên so sánh có thể đạt thời gian tuyến tính.

## 1. Bài toán sắp xếp các khóa phân biệt

Cho \(n\) phần tử có khóa đôi một khác nhau:

\[
x_1,x_2,\ldots,x_n.
\]

Mục tiêu là xuất các phần tử theo thứ tự khóa tăng dần. Ta giả sử thuật toán chỉ được biết quan hệ giữa các khóa thông qua phép so sánh hai phần tử, chẳng hạn:

\[
compare(x_i,x_j).
\]

Vì các khóa phân biệt, kết quả so sánh chỉ có hai khả năng:

\[
x_i<x_j
\qquad\text{hoặc}\qquad
x_i>x_j.
\]

Không có trường hợp bằng nhau.

Mô hình này được gọi là **mô hình sắp xếp dựa trên so sánh** (comparison sorting). Các thuật toán như mergesort, heapsort, insertion sort và Quicksort đều thuộc mô hình này.

Cận dưới của mô hình trả lời câu hỏi: bất kể ta thiết kế thuật toán khéo đến đâu, số phép so sánh cần thiết ít nhất là bao nhiêu trong trường hợp xấu nhất?

Kết quả trung tâm là:

\[
\boxed{
C_{\text{worst}}(n)\geq
\left\lceil\log_2(n!)\right\rceil
}
\]

và từ đó:

\[
\boxed{
C_{\text{worst}}(n)=\Omega(n\log n).
}
\]

Cận dưới này không phụ thuộc vào cách tổ chức mã nguồn hay cấu trúc dữ liệu phụ. Nó xuất phát từ số khả năng đầu vào mà thuật toán phải phân biệt.

## 2. Vì sao có \(n!\) thứ tự đầu vào?

Hãy xem các phần tử là những đối tượng có nhãn riêng biệt. Trước khi biết thứ tự khóa, mỗi phần tử có thể xuất hiện ở bất kỳ vị trí nào trong thứ tự tăng dần.

Số cách sắp xếp \(n\) phần tử phân biệt là:

\[
n!=n(n-1)(n-2)\cdots2\cdot1.
\]

Có thể đếm theo từng vị trí:

- Vị trí đầu tiên có \(n\) lựa chọn.
- Vị trí thứ hai còn \(n-1\) lựa chọn.
- Vị trí thứ ba còn \(n-2\) lựa chọn.
- Tiếp tục cho đến vị trí cuối cùng còn một lựa chọn.

Theo quy tắc nhân, tổng số hoán vị là \(n!\).

Ví dụ với ba phần tử \(a,b,c\), sáu thứ tự đầu vào có thể có là:

\[
abc,\ acb,\ bac,\ bca,\ cab,\ cba.
\]

Mỗi thứ tự biểu diễn một quan hệ thứ tự khác nhau giữa các phần tử. Một thuật toán sắp xếp đúng phải xác định được hoán vị nào đang xảy ra để xuất đúng thứ tự tăng dần.

Điều quan trọng là thuật toán không nhất thiết phải kiểm tra mọi cặp phần tử. Nó chỉ cần thực hiện đủ phép so sánh để xác định một trong \(n!\) khả năng.

## 3. Cây quyết định so sánh

Ta biểu diễn quá trình thực thi của một thuật toán sắp xếp dựa trên so sánh bằng một cây quyết định.

- Mỗi nút trong biểu diễn một phép so sánh giữa hai khóa.
- Mỗi cạnh đi ra biểu diễn một kết quả của phép so sánh.
- Mỗi lá biểu diễn một kết quả thực thi đã xác định được thứ tự và xuất kết quả.

Với khóa phân biệt, mỗi phép so sánh có hai kết quả, vì vậy mỗi nút có tối đa hai nhánh.

Một cây trừu tượng có thể được minh họa như sau:

~~~text
                    compare(a, b)
                    /           \
                 a < b           a > b
                  /                 \
           compare(a, c)        compare(b, c)
             /      \              /      \
           ...      ...          ...      ...
            \        |            |       /
                 các lá kết quả
~~~

Đây là sơ đồ khái niệm. Cây thật phụ thuộc vào thuật toán và các kết quả so sánh trước đó.

Cây có thể không cân bằng:

- Một số đầu vào dẫn đến lá ở độ sâu nhỏ.
- Một số đầu vào cần nhiều phép so sánh hơn và dẫn đến lá sâu.
- Độ sâu của một lá bằng số phép so sánh đã thực hiện trên đường đi từ gốc đến lá.

Vì vậy, chiều cao cây chính là số phép so sánh lớn nhất của thuật toán trên các đầu vào được biểu diễn bởi cây.

## 4. Mỗi lá chỉ có thể đại diện cho một hoán vị

Đây là bước then chốt của chứng minh.

Giả sử hai đầu vào có thứ tự tương đối khác nhau nhưng thuật toán đi đến cùng một lá. Khi đó, toàn bộ chuỗi kết quả so sánh trên hai đầu vào giống nhau.

Tại lá, thuật toán có cùng thông tin quan sát được và do đó phải đưa ra cùng một thứ tự xuất.

Nhưng hai đầu vào có thứ tự tương đối khác nhau đòi hỏi hai thứ tự xuất khác nhau. Một kết quả xuất cố định không thể sắp xếp đúng cả hai thứ tự đó.

Điều này mâu thuẫn với yêu cầu thuật toán phải đúng trên mọi đầu vào.

Do đó, mỗi hoán vị đầu vào cần được phân biệt bởi một lá riêng. Nếu có \(n!\) hoán vị, cây quyết định phải có ít nhất:

\[
L\geq n!
\]

lá có thể đạt tới.

Một lá có thể tương ứng với một đường đi so sánh cụ thể. Thuật toán không cần biết giá trị số chính xác của từng khóa; nó phải biết đủ quan hệ thứ tự để xác định thứ tự đầu ra.

## 5. Cây nhị phân có bao nhiêu lá?

Một cây nhị phân có chiều cao \(h\) có tối đa:

\[
2^h
\]

lá.

Lý do là ở mức sâu \(d\), số nút tối đa là \(2^d\). Nếu mọi lá đều ở mức \(h\), số lá tối đa đạt \(2^h\). Nếu cây không đầy đủ, số lá không thể vượt quá giới hạn đó.

Vì cây quyết định cần ít nhất \(n!\) lá:

\[
2^h\geq n!.
\]

Lấy logarit cơ số 2 hai vế:

\[
h\geq\log_2(n!).
\]

Số phép so sánh là số nguyên, nên:

\[
\boxed{
h\geq\left\lceil\log_2(n!)\right\rceil.
}
\]

Đây là cận dưới worst-case cho mọi thuật toán sắp xếp dựa trên so sánh các khóa phân biệt.

Cận này không nói rằng mọi đầu vào đều cần nhiều phép so sánh như vậy. Nó nói rằng phải tồn tại ít nhất một đầu vào có đường đi dài ít nhất bằng cận đó.

## 6. Ví dụ với ba và bốn phần tử

### Ba phần tử

Với \(n=3\):

\[
3!=6.
\]

Do đó:

\[
C_{\text{worst}}(3)
\geq\lceil\log_2 6\rceil
=3.
\]

Một thuật toán sắp xếp ba phần tử không thể bảo đảm luôn hoàn thành chỉ bằng hai phép so sánh, vì cây nhị phân có chiều cao 2 chỉ có tối đa bốn lá, ít hơn sáu hoán vị cần phân biệt.

### Bốn phần tử

Với \(n=4\):

\[
4!=24.
\]

Ta có:

\[
2^4=16<24\leq32=2^5.
\]

Vì vậy:

\[
C_{\text{worst}}(4)\geq5.
\]

Một cây có chiều cao 4 không thể có đủ 24 lá; cần chiều cao ít nhất 5.

### Một số giá trị nhỏ

| Số phần tử \(n\) | Số hoán vị \(n!\) | \(\lceil\log_2(n!)\rceil\) |
|---:|---:|---:|
| 1 | 1 | 0 |
| 2 | 2 | 1 |
| 3 | 6 | 3 |
| 4 | 24 | 5 |
| 5 | 120 | 7 |
| 6 | 720 | 10 |
| 7 | 5.040 | 13 |
| 8 | 40.320 | 16 |

Bảng cho thấy số phép so sánh tối thiểu tăng nhanh theo \(n\). Đây mới chỉ là cận dưới; số phép so sánh của một thuật toán cụ thể có thể lớn hơn.

## 7. Từ \(\log_2(n!)\) đến \(n\log n\)

Để hiểu tốc độ tăng tiệm cận, ta dùng công thức Stirling:

\[
n!\sim\sqrt{2\pi n}\left(\frac ne\right)^n.
\]

Lấy logarit cơ số 2:

\[
\begin{aligned}
\log_2(n!)
&=\log_2\left(
\sqrt{2\pi n}\left(\frac ne\right)^n
\right)+o(1)\\
&=\frac12\log_2(2\pi n)
+n\log_2 n
-n\log_2 e
+o(1).
\end{aligned}
\]

Vì vậy:

\[
\log_2(n!)
=
n\log_2n
-(\log_2e)n
+\frac12\log_2(2\pi n)
+O(1/n).
\]

Số hạng chi phối là:

\[
n\log_2n.
\]

Các số hạng còn lại có tốc độ tăng nhỏ hơn. Do đó:

\[
\log_2(n!)=\Theta(n\log n).
\]

Kết hợp với cận cây quyết định:

\[
\boxed{
C_{\text{worst}}(n)=\Omega(n\log n).
}
\]

Nói cách khác, mọi thuật toán sắp xếp dựa trên so sánh đều cần ít nhất một số phép so sánh tỷ lệ với \(n\log n\) trong trường hợp xấu nhất.

## 8. Ý nghĩa của ký hiệu \(\Omega\)

Ký hiệu:

\[
C(n)=\Omega(n\log n)
\]

nghĩa là tồn tại các hằng số \(c>0\) và \(n_0\) sao cho với mọi \(n\geq n_0\):

\[
C(n)\geq c\,n\log n.
\]

Đây là một cận dưới tiệm cận. Nó không khẳng định số phép so sánh đúng bằng \(n\log n\), cũng không chỉ ra một thuật toán cụ thể.

Cần phân biệt:

- **Cận dưới:** mọi thuật toán thuộc mô hình đang xét phải tốn ít nhất mức này trong trường hợp được nêu.
- **Cận trên:** một thuật toán cụ thể có thể hoàn thành với không quá mức này.
- **Cận chặt:** cận dưới và cận trên có cùng bậc tăng trưởng.

Đối với sắp xếp dựa trên so sánh, cận dưới \(\Omega(n\log n)\) kết hợp với các thuật toán như mergesort hoặc heapsort có cận trên \(O(n\log n)\), cho thấy bậc thời gian worst-case tối ưu là:

\[
\Theta(n\log n).
\]

## 9. Cận dưới trung bình trên các hoán vị đều

Cận cây quyết định không chỉ giới hạn đường đi dài nhất. Nó còn cho một cận dưới về số phép so sánh trung bình nếu mọi hoán vị đầu vào có xác suất như nhau.

Với một cây quyết định xác định trong mô hình so sánh, mỗi hoán vị đầu vào tạo ra đúng một đường đi vì mọi kết quả so sánh đã được xác định bởi thứ tự tương đối của các khóa. Hai hoán vị khác nhau phải đến hai lá khác nhau. Do đó, khi chỉ đếm các lá có thể đạt tới, cây có đúng \(n!\) lá. Gọi độ sâu của lá ứng với hoán vị \(\pi\) là \(d_\pi\).

Định lý Kraft cho cây nhị phân:

\[
\sum_{\pi}2^{-d_\pi}\leq1.
\]

Nếu đầu vào phân bố đều trên các hoán vị, kỳ vọng số phép so sánh là:

\[
E[C]=\frac1{n!}\sum_{\pi}d_\pi
\]

vì mỗi hoán vị có xác suất \(1/n!\).

Hàm \(f(x)=2^{-x}\) là hàm lồi. Theo bất đẳng thức Jensen:

\[
2^{-E[C]}
\leq
\frac1{n!}\sum_{\pi}2^{-d_\pi}
\leq\frac1{n!}.
\]

Suy ra:

\[
E[C]\geq\log_2(n!).
\]

Vì vậy, với phân bố đều trên \(n!\) hoán vị:

\[
\boxed{
E[C]\geq\log_2(n!)=\Omega(n\log n).
}
\]

Cận trung bình này áp dụng cho phân bố đều. Nếu đầu vào đến từ một phân bố khác, số phép so sánh trung bình có thể khác; khi đó cần xét entropy của phân bố thứ tự đầu vào.

## 10. Cách hiểu bằng lượng thông tin

Có một cách giải thích trực quan cho cùng chứng minh.

Ban đầu, thuật toán phải phân biệt \(n!\) khả năng. Nếu các hoán vị có xác suất bằng nhau, lượng thông tin cần xác định là:

\[
H=\log_2(n!)\text{ bit}.
\]

Một phép so sánh giữa hai khóa phân biệt có tối đa hai kết quả. Vì thế, nó cung cấp tối đa một bit thông tin.

Để xác định đầy đủ thứ tự, thuật toán cần thu thập ít nhất \(\log_2(n!)\) bit thông tin. Do đó, nó cần ít nhất \(\log_2(n!)\) phép so sánh trong cận thông tin.

Cách diễn giải này hữu ích khi phân tích các bài toán khác: hãy xác định số trạng thái hoặc đáp án có thể có, rồi tính lượng thông tin tối thiểu cần thu thập để phân biệt chúng.

Tuy nhiên, cần nhớ rằng một phép so sánh có thể không cung cấp đủ một bit trong một trạng thái cụ thể. “Tối đa một bit” chỉ là giới hạn trên cho lượng thông tin mỗi phép so sánh có thể tiết lộ.

## 11. Cây quyết định không nhất thiết cân bằng

Một thuật toán có thể thực hiện ít phép so sánh trên nhiều đầu vào và nhiều hơn trên một số đầu vào khác.

Ví dụ, nếu cây có 8 lá, một cây cân bằng có thể có mọi lá ở độ sâu 3. Một cây lệch có thể có các lá ở độ sâu 1, 2, 3 hoặc lớn hơn.

Đối với cận worst-case, ta quan tâm đến độ sâu lớn nhất:

\[
h=\max_i d_i.
\]

Đối với cận trung bình đều, ta quan tâm đến:

\[
\frac1{n!}\sum_{\pi} d_{\pi}.
\]

Cây lệch có thể tối ưu cho một số đầu vào xuất hiện thường xuyên, nhưng không thể làm giảm cận trung bình dưới \(\log_2(n!)\) nếu mọi hoán vị có xác suất bằng nhau.

Điều này giải thích vì sao một thuật toán thích nghi có thể nhanh hơn trên dữ liệu đã gần sắp xếp, nhưng vẫn không tránh được cận dưới \(\Omega(n\log n)\) trong worst-case trên mọi hoán vị.

## 12. Vì sao ngẫu nhiên hóa không loại bỏ cận dưới?

Một thuật toán sắp xếp ngẫu nhiên có thể dùng bit ngẫu nhiên để chọn pivot, xáo trộn dữ liệu hoặc quyết định thứ tự so sánh.

Ngẫu nhiên hóa có thể thay đổi đường đi của thuật toán, nhưng bản thân bit ngẫu nhiên không cho biết thứ tự thật của các khóa. Thông tin về thứ tự vẫn phải đến từ các phép so sánh.

Với thuật toán Las Vegas, kết quả luôn đúng và chỉ thời gian chạy là ngẫu nhiên. Nếu cố định chuỗi lựa chọn ngẫu nhiên, ta thu được một thuật toán so sánh xác định. Cây quyết định của nó vẫn phải phân biệt mọi hoán vị đầu vào.

Với phân bố đều trên các hoán vị, lấy trung bình theo đầu vào và theo ngẫu nhiên nội bộ vẫn cho cận:

\[
E[C]\geq\log_2(n!).
\]

Do đó, tồn tại ít nhất một đầu vào có số phép so sánh kỳ vọng không nhỏ hơn cận này.

Ngẫu nhiên hóa có thể cải thiện thời gian kỳ vọng so với một thuật toán xác định kém, hoặc đơn giản hóa thiết kế, nhưng không thể biến sắp xếp so sánh chính xác thành thuật toán tuyến tính cho mọi hoán vị.

Nếu thuật toán được phép trả lời sai với xác suất dương (Monte Carlo), chứng minh đếm lá chính xác cần được điều chỉnh theo mức lỗi. Không nên áp dụng nguyên xi lập luận của thuật toán luôn đúng mà không xét xác suất lỗi.

## 13. So sánh với các thuật toán sắp xếp

Cận dưới cho biết giới hạn của toàn bộ mô hình. Ta có thể so sánh các thuật toán quen thuộc với giới hạn đó:

| Thuật toán | Bảo đảm số phép so sánh | So với cận dưới |
|---|---:|---|
| Insertion sort | \(\Theta(n^2)\) | Lớn hơn cận dưới |
| Selection sort | \(\Theta(n^2)\) | Lớn hơn cận dưới |
| Mergesort | \(\Theta(n\log n)\) | Đạt tối ưu tiệm cận |
| Heapsort | \(O(n\log n)\) | Đạt tối ưu tiệm cận |
| Quicksort với pivot xấu liên tục | \(\Theta(n^2)\) | Worst-case không đạt cận chặt |
| Quicksort ngẫu nhiên | \(O(n\log n)\) kỳ vọng; \(O(n^2)\) worst-case | Tối ưu tiệm cận theo kỳ vọng |

Cận dưới không yêu cầu mọi thuật toán phải có cùng số phép so sánh. Nó chỉ cho biết không thuật toán so sánh nào có thể có worst-case \(o(n\log n)\) trên tất cả các hoán vị phân biệt.

Mergesort và heapsort đạt cận trên \(O(n\log n)\), nên kết hợp với cận dưới ta có bậc tối ưu \(\Theta(n\log n)\).

## 14. Cận dưới không phải số phép so sánh chính xác cho mọi \(n\)

Công thức:

\[
\left\lceil\log_2(n!)\right\rceil
\]

là cận dưới thông tin. Nó không nhất thiết là số phép so sánh tối thiểu có thể đạt được cho từng giá trị \(n\).

Một cây quyết định sắp xếp thực tế phải tôn trọng cấu trúc của các phép so sánh giữa các khóa. Không phải mọi cây nhị phân có \(n!\) lá đều tương ứng với một thuật toán sắp xếp hợp lệ.

Vì vậy:

- Cận dưới cho biết số phép so sánh không thể thấp hơn.
- Thiết kế thuật toán cho biết có thể tiến gần cận dưới đến mức nào.
- Phân tích thuật toán cụ thể cho biết chi phí thật của cách cài đặt.

Không nên kết luận rằng một thuật toán đạt chính xác \(\lceil\log_2(n!)\rceil\) phép so sánh chỉ từ chứng minh số lá.

## 15. Phạm vi của mô hình so sánh

Cận \(\Omega(n\log n)\) dựa trên giả định thuật toán chỉ thu thập thông tin về khóa thông qua so sánh từng cặp.

Nếu khóa có cấu trúc đặc biệt, ta có thể dùng thao tác khác để khai thác cấu trúc đó.

Ví dụ:

### Counting sort

Nếu khóa là số nguyên trong miền nhỏ \(0,\ldots,K\), counting sort đếm số lần xuất hiện của từng giá trị. Thời gian thường là:

\[
O(n+K).
\]

Khi \(K=O(n)\), thời gian có thể là \(O(n)\).

### Radix sort

Nếu khóa có biểu diễn gồm \(d\) chữ số hoặc ký tự trong một cơ số cố định, radix sort xử lý từng vị trí bằng một thuật toán ổn định. Thời gian có thể là:

\[
O(d(n+K))
\]

với \(K\) là kích thước miền chữ số.

Các thuật toán này không mâu thuẫn với cận so sánh, vì chúng sử dụng thông tin về miền giá trị và biểu diễn khóa ngoài kết quả so sánh từng cặp.

Nếu khóa là số nguyên có độ rộng cố định, phép truy cập trực tiếp vào chữ số hoặc bảng đếm có thể tiết lộ thông tin mà mô hình so sánh không cho phép.

## 16. Khóa trùng và số thứ tự cần phân biệt

Bài học này xét các khóa phân biệt. Nếu có khóa trùng, số thứ tự giá trị khác nhau có thể ít hơn \(n!\).

Ví dụ, nếu có \(n\) phần tử nhưng tất cả khóa bằng nhau, chỉ có một thứ tự giá trị. Nếu có các nhóm khóa trùng với số lượng \(m_1,m_2,\ldots,m_r\), số hoán vị phân biệt về giá trị là:

\[
\frac{n!}{m_1!m_2!\cdots m_r!}.
\]

Tuy nhiên, nếu các phần tử có nhãn riêng và thuật toán phải bảo toàn thứ tự tương đối của các phần tử bằng nhau (stable sort), yêu cầu đầu ra còn phụ thuộc vào tính ổn định.

Đối với cận dưới \(\Omega(n\log n)\) của mô hình so sánh tổng quát, chỉ cần xét trường hợp đặc biệt mà mọi khóa đều phân biệt. Mọi thuật toán tổng quát đúng cho cả dữ liệu trùng cũng phải xử lý được trường hợp phân biệt này.

## 17. Số phép so sánh và thời gian chạy

Cận dưới được phát biểu trước hết theo số phép so sánh.

Nếu mỗi phép so sánh có chi phí \(O(1)\), số phép so sánh là một thành phần của thời gian chạy. Khi đó:

\[
T(n)=\Omega(n\log n)
\]

trong mô hình so sánh worst-case.

Nếu phép so sánh có chi phí không hằng số, chẳng hạn so sánh hai chuỗi dài hoặc hai số nguyên lớn tùy độ dài biểu diễn, thời gian thực tế còn phụ thuộc chi phí của từng phép so sánh.

Ta có thể mô hình hóa:

\[
T(n)=C(n)\cdot c_{\text{compare}}+T_{\text{other}}(n),
\]

trong đó \(C(n)\) là số phép so sánh, \(c_{\text{compare}}\) là chi phí trung bình hoặc cận chi phí cho một phép so sánh, còn \(T_{\text{other}}\) là chi phí di chuyển, cấp phát và quản lý dữ liệu.

Cận dưới số phép so sánh vẫn đúng, nhưng để suy ra cận thời gian cụ thể cần nêu mô hình chi phí.

## 18. Cận dưới cho thuật toán thích nghi

Một số thuật toán có thể chạy nhanh hơn trên đầu vào đã có cấu trúc, ví dụ mảng gần sắp xếp.

Cận \(\Omega(n\log n)\) worst-case không có nghĩa mọi đầu vào đều cần \(n\log n\) phép so sánh. Nó nói rằng trong toàn bộ tập hoán vị, vẫn tồn tại đầu vào cần nhiều phép so sánh.

Nếu đầu vào được giới hạn bởi một tập con có \(M\) thứ tự khả dĩ, lập luận cây quyết định cho cận:

\[
C_{\text{worst}}\geq\lceil\log_2 M\rceil.
\]

Nếu biết trước đầu vào chỉ có ít nghịch thế hoặc thuộc một lớp cấu trúc hẹp, số thứ tự khả dĩ có thể nhỏ hơn \(n!\). Một thuật toán thích nghi có thể khai thác thông tin đó.

Đây là cách tổng quát hóa quan trọng: cận dưới đến từ số trạng thái đầu vào mà thuật toán thực sự phải phân biệt, không nhất thiết luôn là \(n!\).

## 19. Tổng quát hóa bằng số khả năng và entropy

Giả sử một bài toán có \(M\) trường hợp đầu vào cần phân biệt, và mỗi phép truy vấn có tối đa \(b\) kết quả.

Một cây quyết định có chiều cao \(h\) có tối đa:

\[
b^h
\]

lá. Do đó:

\[
b^h\geq M
\]

và:

\[
\boxed{
h\geq\lceil\log_b M\rceil.
}
\]

Đối với sắp xếp so sánh các khóa phân biệt:

- Số trường hợp cần phân biệt: \(M=n!\).
- Số kết quả mỗi phép so sánh: \(b=2\).

Suy ra:

\[
h\geq\lceil\log_2(n!)\rceil.
\]

Nếu các trường hợp có xác suất không đều, cận trung bình thường được diễn đạt bằng entropy:

\[
H=-\sum_{i=1}^{M}p_i\log_2p_i.
\]

Một phép so sánh nhị phân cung cấp tối đa một bit thông tin, nên số phép so sánh trung bình cần ít nhất bằng entropy của phân bố thứ tự đầu vào trong mô hình quyết định tương ứng.

Với phân bố đều trên \(n!\) hoán vị:

\[
H=\log_2(n!).
\]

## 20. Quy trình chứng minh cận dưới bằng cây quyết định

Khi cần chứng minh một cận dưới cho thuật toán dựa trên so sánh, hãy làm theo các bước:

1. Xác định chính xác mô hình tính toán và loại phép so sánh được phép.
2. Liệt kê các trường hợp đầu vào cần phân biệt.
3. Chứng minh hai trường hợp khác nhau không thể đi đến cùng một lá nếu thuật toán phải luôn đúng.
4. Suy ra số lá tối thiểu của cây quyết định.
5. Xác định số nhánh tối đa của mỗi nút.
6. Dùng giới hạn số lá theo chiều cao để suy ra số phép so sánh worst-case.
7. Nếu cần cận tiệm cận, dùng Stirling hoặc một cận đơn giản cho \(n!\).
8. Nếu cần cận trung bình, xét độ sâu lá và phân bố xác suất đầu vào.
9. Kiểm tra thuật toán có dùng thông tin ngoài phép so sánh hay không.
10. So sánh cận dưới với thuật toán có cận trên tốt để xác định tính tối ưu.

Điều quan trọng nhất là bước 3: phải chứng minh các trường hợp đầu vào thật sự cần được phân biệt. Nếu một lá có thể trả lời đúng cho nhiều trường hợp, số lá cần thiết có thể thấp hơn số trường hợp ban đầu.

## 21. Những lỗi thường gặp

- **Đếm \(n\) phần tử thay vì \(n!\) thứ tự.** Cần phân biệt các hoán vị đầu vào, không chỉ số phần tử.
- **Quên giả định khóa phân biệt.** Nếu có khóa trùng, số thứ tự giá trị cần phân biệt có thể thay đổi.
- **Cho rằng mỗi phép so sánh có ba kết quả.** Với hai khóa phân biệt, kết quả bằng nhau không thể xảy ra.
- **Dùng \(2^h\) làm số lá chính xác.** Đây là số lá tối đa của cây nhị phân chiều cao \(h\).
- **Nhầm chiều cao với độ sâu trung bình.** Worst-case dùng độ sâu lớn nhất; average-case dùng kỳ vọng độ sâu.
- **Kết luận cận chính xác từ cận thông tin.** \(\lceil\log_2(n!)\rceil\) là cận dưới, không tự chứng minh thuật toán đạt đúng số đó.
- **Bỏ qua công thức Stirling.** Cần chuyển \(\log_2(n!)\) thành \(\Theta(n\log n)\) để có kết luận tiệm cận.
- **Cho rằng ngẫu nhiên hóa phá được cận dưới.** Bit ngẫu nhiên không tiết lộ thứ tự khóa.
- **Áp dụng cận cho counting sort hoặc radix sort.** Các thuật toán này khai thác miền giá trị và không thuộc mô hình so sánh thuần túy.
- **Nhầm cận số phép so sánh với cận thời gian thực tế.** Cần xét chi phí mỗi phép so sánh và các thao tác khác.
- **Dùng số trường hợp không khả thi.** Chỉ đếm những đầu vào thực sự có thể xảy ra theo mô hình bài toán.

## 22. Tự kiểm tra

### Câu 1

Vì sao có \(n!\) thứ tự đầu vào khi sắp xếp \(n\) khóa phân biệt?

**Đáp án:** Vì phần tử đầu tiên có \(n\) lựa chọn, phần tử thứ hai có \(n-1\) lựa chọn và tiếp tục như vậy. Theo quy tắc nhân, số hoán vị là \(n!\).

### Câu 2

Vì sao cây quyết định của thuật toán sắp xếp so sánh cần ít nhất \(n!\) lá?

**Đáp án:** Mỗi lá đưa ra một thứ tự xuất cố định. Hai hoán vị đầu vào khác nhau cần hai thứ tự xuất khác nhau; nếu đi đến cùng một lá, thuật toán không thể phân biệt chúng và sẽ sai trên ít nhất một đầu vào.

### Câu 3

Nếu cây quyết định nhị phân có chiều cao \(h\), số lá tối đa là bao nhiêu?

**Đáp án:**

\[
2^h.
\]

### Câu 4

Cận dưới worst-case cho số phép so sánh là gì?

**Đáp án:**

\[
\left\lceil\log_2(n!)\right\rceil.
\]

### Câu 5

Vì sao cận này tương đương \(\Omega(n\log n)\)?

**Đáp án:** Theo công thức Stirling, \(\log_2(n!)=n\log_2n-(\log_2e)n+O(\log n)\), trong đó số hạng chi phối là \(n\log n\).

### Câu 6

Counting sort có mâu thuẫn với cận \(\Omega(n\log n)\) không?

**Đáp án:** Không. Cận chỉ áp dụng cho thuật toán thu thập thông tin về khóa bằng so sánh từng cặp. Counting sort dùng miền giá trị nguyên bị giới hạn và thao tác đếm trực tiếp.

## Kết luận

Với \(n\) khóa phân biệt, có \(n!\) thứ tự đầu vào cần được nhận diện. Một thuật toán sắp xếp dựa trên so sánh có thể được biểu diễn bằng cây quyết định nhị phân, trong đó mỗi lá xác định một thứ tự đầu ra. Vì mỗi hoán vị cần một lá riêng và cây cao \(h\) chỉ có tối đa \(2^h\) lá, ta suy ra cận dưới worst-case \(\lceil\log_2(n!)\rceil\). Công thức Stirling chuyển cận này thành \(\Omega(n\log n)\). Cận dưới cũng áp dụng cho số phép so sánh trung bình trên phân bố đều các hoán vị, và ngẫu nhiên hóa không loại bỏ giới hạn thông tin của mô hình chính xác. Các thuật toán như mergesort và heapsort đạt \(O(n\log n)\), nên sắp xếp so sánh có bậc thời gian worst-case tối ưu \(\Theta(n\log n)\). Counting sort và radix sort không mâu thuẫn với kết quả vì chúng khai thác cấu trúc miền khóa ngoài phép so sánh.
