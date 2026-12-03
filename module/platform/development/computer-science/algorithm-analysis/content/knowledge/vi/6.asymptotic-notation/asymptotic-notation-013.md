# Vì sao Big O không đồng nghĩa với trường hợp xấu nhất

Khi đọc một phân tích thuật toán, ta thường gặp câu “thuật toán có độ phức tạp \(O(n^2)\) trong trường hợp xấu nhất”. Cách nói này dễ khiến người học nghĩ rằng Big O chính là ký hiệu của trường hợp xấu nhất. Thực ra, hai khái niệm trả lời hai câu hỏi khác nhau:

- **Trường hợp xấu nhất (worst case)** cho biết ta chọn hàm chi phí nào: chi phí lớn nhất trong tất cả đầu vào hợp lệ có cùng kích thước.
- **Big O** mô tả một quan hệ cận trên tiệm cận của hàm chi phí đã chọn.

Vì vậy, ta có thể dùng Big O để mô tả hàm chi phí trường hợp tốt nhất, xấu nhất, trung bình hoặc kỳ vọng. Muốn hiểu một kết luận như \(O(n^2)\), trước tiên phải biết hàm nào đang được phân tích.

## 1. Hai câu hỏi cần tách biệt

Giả sử \(A\) là một thuật toán và \(x\) là một đầu vào hợp lệ. Gọi:

\[
C_A(x)=\text{chi phí khi chạy thuật toán }A\text{ trên đầu vào }x.
\]

Chi phí có thể là số phép toán, số phép so sánh, thời gian chạy trong một mô hình, số lần truy cập bộ nhớ hoặc một đại lượng khác. Ta phải xác định đại lượng đang đếm trước khi phân tích.

Với mỗi kích thước \(n\), gọi \(I_n\) là tập các đầu vào hợp lệ có kích thước \(n\). Từ hàm chi phí theo từng đầu vào, ta có thể định nghĩa nhiều hàm khác nhau:

**Trường hợp tốt nhất:**

\[
T_{\mathrm{best}}(n)=\min_{x\in I_n} C_A(x).
\]

Đây là chi phí nhỏ nhất mà thuật toán có thể đạt trên một đầu vào kích thước \(n\).

**Trường hợp xấu nhất:**

\[
T_{\mathrm{worst}}(n)=\max_{x\in I_n} C_A(x).
\]

Đây là chi phí lớn nhất trên mọi đầu vào hợp lệ có kích thước \(n\). Nó cung cấp một bảo đảm về chi phí cho mọi đầu vào thuộc miền đang xét.

**Trường hợp trung bình:**

Nếu có một phân phối xác suất \(p(x)\) trên các đầu vào kích thước \(n\), chi phí trung bình là:

\[
T_{\mathrm{avg}}(n)=
\sum_{x\in I_n}p(x)C_A(x).
\]

Trường hợp trung bình phụ thuộc vào phân phối đã chọn. Nếu chưa nói rõ đầu vào được lấy theo phân phối nào, cụm từ “trường hợp trung bình” chưa xác định đầy đủ một hàm chi phí.

Ba hàm trên đều xuất phát từ cùng một thuật toán, nhưng chúng tổng hợp chi phí theo những cách khác nhau. Big O chỉ được áp dụng sau khi ta xác định hàm cần phân tích.

## 2. Big O là quan hệ cận trên tiệm cận

Cho hai hàm không âm \(f(n)\) và \(g(n)\), trong đó \(g(n)>0\) khi \(n\) đủ lớn. Ta nói:

\[
f(n)=O(g(n))
\]

nếu tồn tại hằng số \(c>0\) và ngưỡng \(n_0\) sao cho:

\[
0\le f(n)\le c\,g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Nói cách khác, từ một kích thước đầu vào đủ lớn, \(f(n)\) không vượt quá \(g(n)\) nhân với một hằng số cố định.

Định nghĩa này không nhắc đến đầu vào tốt nhất, xấu nhất hay trung bình. Nó chỉ xét quan hệ giữa hai hàm. Do đó, có thể viết:

\[
T_{\mathrm{worst}}(n)=O(g(n)),
\]

hoặc:

\[
T_{\mathrm{best}}(n)=O(g(n)),
\]

hoặc:

\[
T_{\mathrm{avg}}(n)=O(g(n)).
\]

Mỗi biểu thức đều hợp lệ nếu hàm ở vế trái thỏa định nghĩa cận trên.

Trong nhiều giáo trình, người viết mặc định phân tích hàm chi phí trường hợp xấu nhất nếu không nói thêm. Đó là một quy ước trình bày phổ biến, không phải ý nghĩa nằm trong ký hiệu \(O\). Khi đề bài hoặc tài liệu không nêu rõ quy ước, cần tìm phần định nghĩa hàm chi phí thay vì tự suy ra từ Big O.

### Big O không nhất thiết là cận chặt

Big O chỉ yêu cầu một cận trên. Nó không yêu cầu hàm phải tăng cùng bậc với \(g(n)\).

Ví dụ:

\[
f(n)=n.
\]

Ta có \(n\le n^2\) với mọi \(n\ge1\), nên:

\[
n=O(n^2).
\]

Nhưng cận này không chặt. Vì \(n^2\) tăng nhanh hơn \(n\), không tồn tại hằng số \(c_1>0\) để \(c_1n^2\le n\) với mọi \(n\) đủ lớn. Do đó:

\[
n\ne\Theta(n^2).
\]

Cận chặt được biểu diễn bằng \(\Theta\), tức là cần cả cận trên và cận dưới:

\[
f(n)=\Theta(g(n))
\iff
f(n)=O(g(n))\text{ và }f(n)=\Omega(g(n)).
\]

Vì thế, ngay cả khi đã biết hàm chi phí thuộc trường hợp nào, kết luận Big O vẫn có thể là một cận lỏng.

## 3. Ví dụ: Insertion Sort có nhiều hàm chi phí

Insertion Sort xây dựng dần một đoạn đầu đã được sắp xếp. Ở mỗi bước, thuật toán lấy phần tử tiếp theo và dịch các phần tử lớn hơn sang phải để chèn phần tử đó vào vị trí thích hợp.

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

Ta xét số phép so sánh giữa các khóa. Đặt \(n\) là số phần tử.

**Trường hợp tốt nhất:** dãy đã được sắp xếp tăng dần. Ở mỗi lượt của vòng ngoài, điều kiện so sánh a[j] > key thất bại ngay lần đầu. Có \(n-1\) phép so sánh khóa, do đó:

\[
T_{\mathrm{best}}(n)=n-1=\Theta(n).
\]

**Trường hợp xấu nhất:** dãy được sắp xếp giảm dần và các khóa phân biệt. Khi chèn phần tử ở vị trí \(i\), thuật toán phải so sánh nó với tất cả \(i\) phần tử đứng trước. Tổng số phép so sánh là:

\[
T_{\mathrm{worst}}(n)
=1+2+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2).
\]

Ta có hai kết luận khác nhau:

\[
T_{\mathrm{best}}(n)=\Theta(n),
\qquad
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

Bây giờ áp dụng Big O cho từng hàm:

\[
T_{\mathrm{best}}(n)=O(n),
\qquad
T_{\mathrm{worst}}(n)=O(n^2).
\]

Ta cũng có thể viết \(T_{\mathrm{best}}(n)=O(n^2)\), vì \(n\le n^2\) với \(n\ge1\). Phát biểu đó đúng nhưng lỏng, không cho biết cận tăng trưởng sát nhất của trường hợp tốt nhất.

Ví dụ này cho thấy “trường hợp tốt nhất/xấu nhất” xác định hàm chi phí, còn \(O\) hoặc \(\Theta\) mô tả tốc độ tăng của hàm đó.

## 4. Ví dụ: tìm kiếm nhị phân và cận Big O lỏng

Tìm kiếm nhị phân tìm một giá trị trong dãy đã sắp xếp bằng cách liên tục loại bỏ một nửa vùng tìm kiếm.

Với \(n\) phần tử:

- **Trường hợp tốt nhất:** phần tử cần tìm nằm ngay giữa dãy ở lần so sánh đầu tiên. Số phép so sánh là hằng số, nên \(T_{\mathrm{best}}(n)=\Theta(1)\).
- **Trường hợp xấu nhất:** thuật toán tiếp tục chia đôi cho đến khi tìm thấy phần tử hoặc vùng tìm kiếm rỗng. Số phép so sánh tăng theo \(\log_2 n\), nên \(T_{\mathrm{worst}}(n)=\Theta(\log n)\).

Vì \(\Theta(1)\) cũng thuộc \(O(\log n)\) khi \(n\) đủ lớn, phát biểu:

\[
T_{\mathrm{best}}(n)=O(\log n)
\]

là đúng, nhưng kém chặt hơn kết luận \(T_{\mathrm{best}}(n)=\Theta(1)\).

Tương tự, kết luận:

\[
T_{\mathrm{worst}}(n)=O(\log n)
\]

là một cận trên chặt cho trường hợp xấu nhất của tìm kiếm nhị phân. Chỉ nhìn vào biểu thức \(O(\log n)\) mà không có định nghĩa của hàm \(T\), ta không thể biết đó là best case hay worst case.

## 5. Trường hợp trung bình và kỳ vọng cũng dùng được Big O

Trường hợp trung bình và kỳ vọng thường bị nhầm với trường hợp xấu nhất. Chúng có thể liên quan đến xác suất, nhưng vẫn là những hàm chi phí riêng.

### Trường hợp trung bình của đầu vào

Với thuật toán xác định và phân phối đầu vào \(p(x)\), ta lấy trung bình chi phí qua các đầu vào cùng kích thước:

\[
T_{\mathrm{avg}}(n)
=\mathbb{E}_{x}[C_A(x)].
\]

Ví dụ, nếu các hoán vị của một dãy \(n\) khóa phân biệt được xem là đồng xác suất, có thể phân tích số phép so sánh trung bình của Insertion Sort theo phân phối đó. Kết quả có bậc \(\Theta(n^2)\). Kết luận này dựa trên giả định về phân phối hoán vị; nó không có nghĩa mọi đầu vào riêng lẻ đều cần bậc \(n^2\).

### Kỳ vọng của thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên, cùng một đầu vào có thể dẫn đến các đường chạy khác nhau do các lựa chọn ngẫu nhiên. Gọi \(r\) là kết quả của các lựa chọn ngẫu nhiên, ta có thể xét:

\[
\mathbb{E}_{r}[C_A(x,r)]
\]

cho một đầu vào cố định \(x\). Nếu muốn một bảo đảm kỳ vọng trên mọi đầu vào, ta xét:

\[
T_{\mathrm{exp,worst}}(n)
=
\max_{x\in I_n}\mathbb{E}_{r}[C_A(x,r)].
\]

Với các khóa phân biệt và cách phân hoạch chuẩn, Quick Sort chọn pivot ngẫu nhiên có số phép so sánh kỳ vọng \(O(n\log n)\) cho mọi đầu vào cố định kích thước \(n\). Tuy nhiên, vẫn tồn tại chuỗi lựa chọn pivot dẫn đến chi phí \(\Theta(n^2)\). Vì vậy, ta có thể đồng thời nói:

- Chi phí kỳ vọng theo lựa chọn pivot là \(O(n\log n)\).
- Cận xấu nhất trên cả đầu vào và các kết quả lựa chọn pivot là \(O(n^2)\), và có trường hợp đạt bậc \(\Theta(n^2)\).

Hai phát biểu không mâu thuẫn vì chúng đo hai hàm chi phí khác nhau.

## 6. Cách đọc chính xác một phát biểu Big O

Khi gặp phát biểu như:

> Thuật toán \(A\) có thời gian \(O(n\log n)\).

Hãy đặt các câu hỏi sau:

1. **Hàm chi phí là gì?** Đang đếm thời gian, phép so sánh, số phép toán, bộ nhớ hay số lần I/O?
2. **Hàm chi phí được xác định theo cách nào?** Best case, worst case, average case hay expected cost?
3. **Đầu vào thuộc miền nào?** Có điều kiện về thứ tự, miền khóa, kích thước dữ liệu hay phân phối xác suất không?
4. **Cận Big O có chặt không?** Có thể chứng minh thêm cận dưới để kết luận \(\Theta(n\log n)\) không?
5. **Mô hình tính toán là gì?** RAM, phép so sánh, I/O hay mô hình khác?

Một phát biểu rõ ràng hơn sẽ có dạng:

> Với mọi đầu vào hợp lệ gồm \(n\) phần tử, số phép so sánh trong trường hợp xấu nhất của thuật toán \(A\) không vượt quá \(c\,n\log n\) khi \(n\ge n_0\). Do đó, \(T_{\mathrm{worst}}(n)=O(n\log n)\).

Cách viết này xác định rõ hàm chi phí, trường hợp phân tích và cận đang được khẳng định.

## 7. Những cách nói dễ gây hiểu nhầm

| Cách nói | Vấn đề | Cách diễn đạt rõ hơn |
|---|---|---|
| “Big O là độ phức tạp trường hợp xấu nhất.” | Nhầm quan hệ cận trên với cách chọn hàm chi phí. | “Big O mô tả cận trên; ở đây ta áp dụng nó cho hàm chi phí trường hợp xấu nhất.” |
| “Thuật toán chạy \(O(n^2)\).” | Chưa rõ đang đếm tài nguyên nào và xét trường hợp nào. | “Số phép so sánh trường hợp xấu nhất là \(O(n^2)\) trong mô hình phép so sánh.” |
| “Trường hợp tốt nhất là \(O(n)\), trường hợp xấu nhất là \(\Theta(n^2)\).” | Có thể đúng, nhưng nên nêu hai hàm chi phí để tránh hiểu \(O\) là tên gọi của best case. | “\(T_{\mathrm{best}}(n)=\Theta(n)\) và \(T_{\mathrm{worst}}(n)=\Theta(n^2)\).” |
| “Đã có \(O(n^2)\) nên đã có cận chặt.” | Cận trên không cung cấp cận dưới. | Chứng minh thêm \(\Omega(n^2)\) nếu muốn kết luận \(\Theta(n^2)\). |
| “Trung bình là trường hợp xấu nhất thường gặp.” | Trung bình cần phân phối xác suất; worst case lấy cực đại trên các đầu vào. | Nêu phân phối đầu vào hoặc xác định rõ phép lấy kỳ vọng. |

## 8. Quy trình phân tích để tránh nhầm lẫn

Khi đánh giá một thuật toán, hãy thực hiện theo thứ tự:

1. Xác định đầu vào hợp lệ và kích thước \(n\).
2. Chọn đại lượng cần đo, ví dụ số phép so sánh hoặc thời gian theo mô hình RAM.
3. Định nghĩa hàm chi phí theo từng đầu vào \(C_A(x)\).
4. Nếu cần, xây dựng các hàm \(T_{\mathrm{best}}(n)\), \(T_{\mathrm{worst}}(n)\), \(T_{\mathrm{avg}}(n)\) hoặc hàm chi phí kỳ vọng.
5. Phân tích hàm đã chọn và tìm cận trên bằng \(O\).
6. Nếu cần cận chặt, chứng minh thêm cận dưới bằng \(\Omega\), rồi kết luận \(\Theta\).
7. Ghi rõ giả định về dữ liệu, phân phối và mô hình tính toán trong kết quả.

Thứ tự này giữ riêng việc chọn hàm chi phí và việc mô tả tốc độ tăng. Nó cũng giúp so sánh các thuật toán công bằng: hai kết quả chỉ có thể so sánh trực tiếp khi chúng đo cùng loại tài nguyên, cùng trường hợp phân tích và cùng giả định về đầu vào.

Big O không tự nói thuật toán đang được xét ở trường hợp tốt nhất, xấu nhất hay trung bình. Nó chỉ nói hàm được đặt ở vế trái có một cận trên tiệm cận theo hàm ở vế phải. Muốn đọc đúng một kết luận độ phức tạp, hãy tìm định nghĩa của hàm chi phí trước, rồi mới diễn giải ký hiệu tiệm cận.
