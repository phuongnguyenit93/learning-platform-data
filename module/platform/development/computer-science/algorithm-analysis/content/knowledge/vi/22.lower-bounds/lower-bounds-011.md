# Cận thời gian–không gian và các dạng đánh đổi

Khi phân tích một thuật toán, thời gian chạy và bộ nhớ thường được xem như hai tài nguyên cần tối ưu đồng thời. Một giải pháp có thể dùng thêm bộ nhớ để lưu kết quả trung gian, từ đó tránh tính lại; một giải pháp khác có thể giảm bộ nhớ bằng cách xử lý từng phần hoặc tính lại những giá trị đã bỏ. Những lựa chọn này tạo ra các **đánh đổi thời gian–không gian** (time–space tradeoffs).

Tuy nhiên, không có một quy luật chung rằng giảm một nửa bộ nhớ thì thời gian phải tăng gấp đôi, hoặc tích thời gian nhân bộ nhớ luôn có một cận cố định. Quan hệ cụ thể phụ thuộc bài toán, mô hình tính toán, cách đo bộ nhớ và các giả định về truy cập dữ liệu. Một cận dưới chỉ có ý nghĩa khi phát biểu rõ mô hình và chứng minh mọi thuật toán thuộc mô hình đó đều phải trả ít nhất chi phí đã nêu.

Bài học này xây dựng cách đọc và chứng minh cận dưới thời gian–không gian; phân biệt bộ nhớ phụ với bộ nhớ đầu vào, đầu ra; sử dụng cây quyết định và đếm trạng thái để suy ra cận; rồi khảo sát các lựa chọn lưu trữ, tính lại, tiền xử lý, streaming, quy hoạch động, pebbling và I/O ngoài bộ nhớ. Các ví dụ cũng cho thấy khi nào tăng bộ nhớ thật sự giảm thời gian và khi nào hai thuật toán có bộ nhớ khác nhau nhưng cùng bậc thời gian.

Bài học thuộc chương **Cận dưới** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời nghiên cứu cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Vì vậy, mọi kết luận ở đây cần gắn với kích thước đầu vào, mô hình thao tác và tài nguyên đang được đo.

## 1. Hai tài nguyên và cách đo

Giả sử đầu vào có kích thước \(n\). Ta thường ký hiệu:

- \(T(n)\): số bước tính toán hoặc thời gian chạy theo mô hình đã chọn.
- \(S(n)\): lượng bộ nhớ cần dùng theo mô hình đã chọn.

Hai hàm này mô tả hai khía cạnh khác nhau của cùng một thuật toán.

### 1.1. Thời gian chạy

Trong mô hình RAM, một số thao tác cơ bản như đọc một từ máy, so sánh hai khóa có độ dài cố định hoặc thực hiện phép toán số học trên từ máy được tính là một bước. Khi đó \(T(n)\) là số thao tác theo mô hình.

Trong thực tế, thời gian đồng hồ còn phụ thuộc:

- Tốc độ CPU và số lõi.
- Cache, bộ nhớ chính và độ trễ truy cập.
- Hệ điều hành, lập lịch và tải hệ thống.
- Kích thước dữ liệu, phân bố dữ liệu và hành vi nhánh.
- Chi phí đọc ghi đĩa hoặc truyền dữ liệu qua mạng.

Vì vậy, cận trong mô hình RAM không phải lúc nào cũng dự đoán chính xác số giây trên máy cụ thể. Nó giúp so sánh mức tăng trưởng khi \(n\) lớn.

### 1.2. Bộ nhớ phụ

Bộ nhớ phụ (auxiliary space) là phần bộ nhớ thuật toán sử dụng ngoài vùng chứa đầu vào, theo quy ước của bài toán.

Cần nêu rõ có tính các phần sau hay không:

- Mảng hoặc cấu trúc dữ liệu phụ.
- Ngăn xếp lời gọi đệ quy.
- Bộ đệm I/O.
- Bộ nhớ để lưu kết quả trung gian.
- Bộ nhớ đầu ra.
- Bộ nhớ do thư viện hoặc runtime cấp phát.

Ví dụ, thuật toán sắp xếp tại chỗ thường không tính vùng chứa mảng đầu vào vào bộ nhớ phụ. Nhưng nếu một hàm tạo bản sao của mảng trước khi sắp xếp, bản sao đó phải được tính.

### 1.3. Bits, words và số phần tử

Bộ nhớ có thể được đo bằng:

- **Bit:** đơn vị thông tin cơ bản.
- **Word:** từ máy có \(w\) bit.
- **Số ô hoặc số phần tử:** thường dùng khi mỗi phần tử có kích thước cố định.

Nếu thuật toán lưu \(n\) số nguyên có độ rộng \(w\) bit, lượng lưu trữ là \(nw\) bit, tương đương \(n\) words nếu một word chứa một số nguyên đó.

Khi \(w\) phụ thuộc \(n\), không nên đồng nhất \(O(n)\) words với \(O(n)\) bits. Ví dụ, một chỉ số trong miền \(0,\ldots,n\) cần \(\Theta(\log n)\) bit, nên \(n\) chỉ số cần \(\Theta(n\log n)\) bit.

### 1.4. Trường hợp xấu nhất, trung bình và kỳ vọng

Một phát biểu về thời gian hoặc không gian phải nêu loại bảo đảm:

- **Worst-case:** lớn nhất trên mọi đầu vào có kích thước \(n\).
- **Average-case:** trung bình theo một phân phối đầu vào được chỉ rõ.
- **Expected:** kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán, có thể với đầu vào cố định.
- **High-probability:** cận đúng với xác suất ít nhất \(1-\delta\) theo mô hình ngẫu nhiên.

Không thể so sánh trực tiếp cận worst-case của một thuật toán với kỳ vọng của thuật toán khác mà không giải thích khác biệt.

## 2. Cận dưới là phát biểu về một mô hình

Cận dưới thời gian có dạng:

\[
T(n)=\Omega(f(n)).
\]

Nó nói rằng mọi thuật toán giải đúng bài toán trong mô hình đã nêu cần ít nhất một lượng công việc tỷ lệ với \(f(n)\), khi \(n\) đủ lớn.

Cận dưới bộ nhớ có dạng:

\[
S(n)=\Omega(g(n)).
\]

Nó nói rằng mọi thuật toán thuộc mô hình phải giữ ít nhất lượng thông tin tương ứng với \(g(n)\) trong quá trình tính toán hoặc tại một giai đoạn bắt buộc.

### 2.1. Những câu hỏi phải trả lời trước khi chứng minh

Một chứng minh cận dưới cần làm rõ:

1. **Bài toán:** cần trả lời chính xác điều gì?
2. **Mô hình:** comparison tree, RAM, streaming, external memory, branching program hay mô hình khác?
3. **Đầu vào:** kích thước \(n\) đo bằng số phần tử, số bit hay số từ?
4. **Đầu ra:** có tính bộ nhớ đầu ra vào \(S(n)\) không?
5. **Thuật toán:** tất định hay ngẫu nhiên?
6. **Bảo đảm:** worst-case, average-case hay expected?
7. **Tài nguyên:** số phép so sánh, số bước RAM, số bit nhớ, số lần I/O hay số lần truy cập bộ nhớ?

Nếu thay đổi mô hình, cận dưới có thể thay đổi. Một cận trong mô hình so sánh không nhất thiết áp dụng cho thuật toán dùng phép toán số học trực tiếp trên khóa nguyên.

### 2.2. Cận dưới không phải thời gian của một cài đặt

Nếu một chương trình chạy mất \(5n\log n\) thao tác, đó là một cận trên cho chương trình đó trong mô hình đo. Nó không chứng minh mọi thuật toán đều cần \(\Omega(n\log n)\).

Ngược lại, chứng minh \(\Omega(n\log n)\) cho bài toán trong mô hình so sánh không có nghĩa mọi chương trình cụ thể đều chạy đúng \(n\log n\) bước. Nó chỉ loại trừ các thuật toán có bậc nhỏ hơn trong mô hình đó.

### 2.3. Cận dưới và cận trên tạo khoảng

Nếu ta có:

\[
T(n)=\Omega(f(n))
\]

cho mọi thuật toán trong mô hình và xây dựng được một thuật toán có:

\[
T(n)=O(f(n)),
\]

thì cận đã khớp:

\[
T(n)=\Theta(f(n)).
\]

Lập luận tương tự áp dụng cho không gian. Một đánh đổi thời gian–không gian thường được hiểu là tập các cặp \((T,S)\) khả thi, trong đó cải thiện một tài nguyên có thể làm tài nguyên kia tăng lên.

## 3. Đường biên Pareto của các thuật toán

Mỗi thuật toán cho một cặp chi phí:

\[
(T(n),S(n)).
\]

Một thuật toán bị trội nếu có một thuật toán khác dùng không nhiều thời gian hơn và không nhiều bộ nhớ hơn, đồng thời tốt hơn ở ít nhất một tài nguyên.

Các thuật toán không bị trội tạo thành đường biên Pareto. Không có một thuật toán tốt nhất cho mọi mục tiêu nếu các cặp chi phí đánh đổi với nhau.

Ví dụ, với một bài toán truy vấn tĩnh:

| Phương án | Tiền xử lý | Bộ nhớ chỉ mục | Chi phí mỗi truy vấn |
|---|---:|---:|---:|
| Quét tuần tự | Không đáng kể | \(O(1)\) phụ | \(O(n)\) |
| Mảng đã sắp xếp | \(O(n\log n)\) | \(O(n)\) | \(O(\log n)\) |
| Bảng băm | \(O(n)\) kỳ vọng | \(O(n)\) | \(O(1)\) kỳ vọng |
| Bảng trực tiếp trên miền nhỏ | \(O(U+n)\) | \(O(U)\) | \(O(1)\) worst-case |

Ở đây \(U\) là kích thước miền khóa. Phương án nào phù hợp phụ thuộc số lượng truy vấn, miền khóa, giới hạn bộ nhớ và yêu cầu worst-case hay expected.

### 3.1. Phân biệt chi phí một lần và chi phí lặp lại

Nếu có \(q\) truy vấn sau khi xây dựng chỉ mục, tổng chi phí có dạng:

\[
T_{\text{total}}(n,q)
=
T_{\text{preprocess}}(n)
+
q\,T_{\text{query}}(n).
\]

Một chỉ mục tốn thêm bộ nhớ và tiền xử lý có thể có lợi khi \(q\) lớn. Nếu chỉ có một truy vấn, chi phí xây dựng chỉ mục có thể không được bù lại.

Do đó, đánh đổi cần xét toàn bộ vòng đời sử dụng dữ liệu, không chỉ một thao tác riêng.

## 4. Cận dưới sắp xếp bằng cây quyết định

Một ví dụ kinh điển về cận dưới thời gian là sắp xếp bằng so sánh.

Giả sử có \(n\) khóa phân biệt và thuật toán chỉ được học quan hệ thứ tự thông qua phép so sánh hai khóa.

### 4.1. Mỗi phép so sánh có tối đa ba kết quả

Một phép so sánh giữa \(a_i\) và \(a_j\) có thể cho:

- \(a_i<a_j\).
- \(a_i>a_j\).
- \(a_i=a_j\).

Với các khóa phân biệt, nhánh bằng không xảy ra. Mỗi nút của cây quyết định có tối đa hai nhánh hữu ích.

### 4.2. Số lá phải đủ lớn

Có \(n!\) thứ tự khác nhau của \(n\) khóa phân biệt. Một thuật toán sắp xếp đúng phải phân biệt được mọi thứ tự này, vì mỗi thứ tự dẫn đến một hoán vị đầu ra khác nhau.

Do đó, cây quyết định cần ít nhất \(n!\) lá.

Một cây nhị phân có chiều cao \(h\) có nhiều nhất \(2^h\) lá. Vì vậy:

\[
2^h\ge n!.
\]

Lấy logarit:

\[
h\ge\log_2(n!).
\]

Theo công thức Stirling:

\[
\log_2(n!)
=
n\log_2 n-\Theta(n).
\]

Suy ra:

\[
\boxed{
T(n)=\Omega(n\log n)
}
\]

phép so sánh trong trường hợp xấu nhất.

### 4.3. Cận dưới này nói gì về bộ nhớ?

Chứng minh cây quyết định vừa rồi là cận dưới số phép so sánh. Nó không tự động cho cận dưới bộ nhớ phụ.

Một thuật toán có thể dùng rất ít bộ nhớ mà vẫn cần \(\Omega(n\log n)\) phép so sánh. Ví dụ, heapsort dùng \(O(1)\) bộ nhớ phụ trong mô hình sắp xếp tại chỗ và có thời gian \(O(n\log n)\).

Merge sort thường dùng \(O(n)\) bộ nhớ phụ và có thời gian \(O(n\log n)\).

Hai thuật toán có bộ nhớ khác nhau nhưng cùng bậc thời gian. Đây là ví dụ cho thấy không phải mọi khác biệt về không gian đều tạo ra khác biệt về bậc thời gian.

### 4.4. Khi nào cận so sánh không áp dụng?

Nếu khóa là số nguyên trong miền nhỏ, thuật toán có thể dùng giá trị khóa làm chỉ số hoặc khai thác biểu diễn bit. Counting sort có thời gian \(O(n+U)\) và bộ nhớ \(O(U)\), với \(U\) là kích thước miền giá trị.

Điều này không mâu thuẫn với \(\Omega(n\log n)\), vì counting sort không thuộc mô hình chỉ được biết thứ tự qua phép so sánh.

## 5. Cận dưới không gian bằng đếm trạng thái

Một cách chứng minh cận dưới bộ nhớ là đếm số trạng thái mà thuật toán phải phân biệt.

Giả sử thuật toán chỉ có \(s\) bit bộ nhớ làm việc. Khi đó nó có tối đa:

\[
2^s
\]

trạng thái bộ nhớ khác nhau.

Nếu bài toán yêu cầu phân biệt \(N\) trường hợp mà không thể gộp hai trường hợp vào cùng trạng thái, ta phải có:

\[
2^s\ge N.
\]

Suy ra:

\[
\boxed{s\ge\log_2N.}
\]

Đây là nguyên lý đếm trạng thái. Nó thường được dùng cho streaming, truyền thông, cấu trúc dữ liệu và các bài toán cần lưu đủ thông tin để trả lời truy vấn sau này.

### 5.1. Ví dụ: lưu một tập để trả lời truy vấn thành viên

Xét miền khóa:

\[
[U]=\{1,2,\ldots,U\}.
\]

Thuật toán đọc một luồng chứa một tập \(A\) gồm đúng \(n\) phần tử phân biệt. Sau khi đọc xong, thuật toán nhận một truy vấn \(x\) và phải trả lời chính xác:

\[
x\in A\;?
\]

Giả sử thuật toán chỉ được đọc luồng một lần trước khi nhận truy vấn; sau đó nó phải trả lời từ trạng thái bộ nhớ đang giữ.

Có:

\[
\binom Un
\]

tập con kích thước \(n\) có thể là đầu vào.

### 5.2. Vì sao hai tập khác nhau cần hai trạng thái khác nhau?

Lấy hai tập khác nhau \(A\ne B\). Khi đó tồn tại một phần tử \(x\) thuộc hiệu đối xứng:

\[
x\in A\triangle B.
\]

Không mất tính tổng quát, giả sử \(x\in A\) nhưng \(x\notin B\).

Nếu thuật toán ở cuối giai đoạn đọc luồng có cùng trạng thái bộ nhớ cho \(A\) và \(B\), khi nhận cùng truy vấn \(x\), nó phải thực hiện cùng hành vi và trả cùng câu trả lời.

Nhưng câu trả lời đúng phải khác nhau:

- Với \(A\), đáp án là có.
- Với \(B\), đáp án là không.

Mâu thuẫn với yêu cầu chính xác. Vì thế mỗi tập phải dẫn đến một trạng thái riêng.

### 5.3. Suy ra cận dưới số bit

Số trạng thái cần ít nhất \(\binom Un\), nên:

\[
2^s\ge\binom Un.
\]

Do đó:

\[
\boxed{
s\ge\log_2\binom Un
}
\]

bit.

Khi \(U\) lớn hơn đáng kể so với \(n\), có thể dùng cận:

\[
\log_2\binom Un
=
\Omega\left(n\log\frac Un\right).
\]

Đây là cận dưới cho thuật toán một lượt, tất định, chính xác, phải trả lời truy vấn thành viên bất kỳ sau khi đọc tập.

### 5.4. Giới hạn của kết luận

Cận này dựa vào mô hình cụ thể:

- Tập được đọc trước truy vấn.
- Thuật toán chỉ có một lượt đọc.
- Truy vấn có thể là bất kỳ phần tử nào trong miền.
- Câu trả lời phải chính xác.
- Bộ nhớ trạng thái là nơi duy nhất mang thông tin từ giai đoạn đọc sang giai đoạn truy vấn.

Nếu cho phép đọc lại đầu vào, lưu dữ liệu ở bộ nhớ ngoài, trả lời với xác suất lỗi, hoặc giới hạn tập truy vấn, bài toán thay đổi và cận cần được chứng minh lại.

Không được lấy cận của mô hình streaming chính xác rồi áp dụng nguyên xi cho thuật toán có nhiều lượt hoặc bộ nhớ ngoài.

## 6. Đánh đổi lưu trữ với tính lại

Một trong những cơ chế đánh đổi cơ bản nhất là lưu kết quả trung gian để tránh tính lại.

### 6.1. Tính lại

Nếu một giá trị có thể được tính từ dữ liệu đầu vào với chi phí \(c\), thuật toán có thể không lưu nó. Mỗi khi cần, thuật toán thực hiện lại phép tính.

Ưu điểm:

- Giảm bộ nhớ lưu trữ.
- Giảm chi phí quản lý trạng thái.
- Có thể cải thiện tính đơn giản của triển khai.

Nhược điểm:

- Tăng số phép tính.
- Có thể lặp lại cùng một công việc nhiều lần.
- Có thể làm tăng truy cập dữ liệu đầu vào.

### 6.2. Lưu kết quả

Nếu lưu giá trị đã tính, lần truy cập sau có thể dùng trực tiếp.

Ưu điểm:

- Tránh tính lại.
- Giảm thời gian cho truy vấn lặp.
- Có thể giảm I/O nếu dữ liệu đã nằm trong bộ nhớ nhanh.

Nhược điểm:

- Tốn bộ nhớ.
- Có chi phí ghi và tra cứu.
- Cần quản lý tính hợp lệ của kết quả khi đầu vào thay đổi.
- Có thể làm tăng áp lực cache hoặc gây phân mảnh bộ nhớ.

### 6.3. Bộ nhớ đệm (memoization)

Memoization lưu kết quả của một hàm theo khóa đầu vào. Khi gọi lại cùng khóa, thuật toán trả kết quả đã lưu.

~~~text
MEMOIZED_FIB(n):
    if n <= 1:
        return n

    if memo[n] exists:
        return memo[n]

    memo[n] = MEMOIZED_FIB(n - 1) + MEMOIZED_FIB(n - 2)
    return memo[n]
~~~

Với Fibonacci, đệ quy trực tiếp tính lại nhiều giá trị con. Memoization chỉ tính mỗi \(F(i)\) một lần:

- Thời gian: \(O(n)\).
- Bộ nhớ bảng: \(O(n)\).
- Ngăn xếp đệ quy: \(O(n)\).

Đây là ví dụ rõ ràng về dùng thêm không gian để giảm thời gian từ tăng trưởng mũ xuống tuyến tính.

### 6.4. Tính lặp không dùng bảng

Có thể tính Fibonacci bằng hai biến:

~~~text
FIB_ITERATIVE(n):
    if n <= 1:
        return n

    prev = 0
    curr = 1

    for i = 2 to n:
        next = prev + curr
        prev = curr
        curr = next

    return curr
~~~

Thuật toán này có:

- Thời gian: \(O(n)\) phép cộng số học.
- Bộ nhớ phụ: \(O(1)\) số nguyên.

Nếu tính độ dài bit của kết quả, số nguyên Fibonacci thứ \(n\) có \(\Theta(n)\) bit. Khi đó mô hình bit-complexity cần tính chi phí số học trên số lớn; ký hiệu \(O(n)\) phép cộng từ máy không còn mô tả đầy đủ thời gian thực tế. Bộ nhớ để chứa hai số lớn cũng là \(\Theta(n)\) bit, dù chỉ có hai biến.

Đây là ví dụ cho thấy kết luận không gian phụ thuộc đơn vị đo.

## 7. Quy hoạch động: giảm thời gian và tối ưu bộ nhớ

Quy hoạch động thường lưu các bài toán con đã giải. Bảng DP giúp tránh tính lặp, nhưng có thể chiếm nhiều bộ nhớ.

### 7.1. Bài toán dãy con chung dài nhất

Cho hai chuỗi có độ dài \(m\) và \(n\). Gọi \(L[i][j]\) là độ dài dãy con chung dài nhất của hai tiền tố có độ dài \(i\) và \(j\).

Công thức:

\[
L[i][j]=
\begin{cases}
0,&i=0\text{ hoặc }j=0,\\
L[i-1][j-1]+1,&x_i=y_j,\\
\max(L[i-1][j],L[i][j-1]),&x_i\ne y_j.
\end{cases}
\]

Bảng có \((m+1)(n+1)\) ô. Tính từng ô một lần cho:

- Thời gian: \(O(mn)\).
- Bộ nhớ bảng: \(O(mn)\).

### 7.2. Chỉ cần độ dài: dùng hai hàng

Để tính hàng \(i\), ta chỉ cần:

- Hàng trước \(i-1\).
- Giá trị vừa tính bên trái trong hàng hiện tại.

Vì vậy có thể giữ hai hàng:

~~~text
LCS_LENGTH(x, y):
    if length(x) < length(y):
        swap(x, y)

    prev[0..length(y)] = 0
    curr[0..length(y)] = 0

    for i = 1 to length(x):
        curr[0] = 0

        for j = 1 to length(y):
            if x[i] == y[j]:
                curr[j] = prev[j - 1] + 1
            else:
                curr[j] = max(prev[j], curr[j - 1])

        swap(prev, curr)

    return prev[length(y)]
~~~

Thời gian vẫn là:

\[
O(mn),
\]

nhưng bộ nhớ phụ giảm xuống:

\[
O(\min(m,n)).
\]

Ta đã khai thác cấu trúc phụ thuộc của công thức truy hồi để bỏ các hàng cũ không còn cần thiết.

### 7.3. Vì sao không thể luôn bỏ bảng mà vẫn truy vết?

Nếu cần trả về chính dãy con chung dài nhất, ta phải biết các lựa chọn dẫn đến nghiệm. Bảng đầy đủ hoặc thông tin truy vết có thể cần thêm bộ nhớ.

Có thể dùng thuật toán Hirschberg để khôi phục một LCS trong:

- Thời gian \(O(mn)\).
- Bộ nhớ phụ \(O(\min(m,n))\), không tính chuỗi đầu ra và chi phí ngăn xếp đệ quy ở mức phù hợp.

Ý tưởng là chia để trị, tính các hàng giữa và tái tạo nghiệm qua các bài toán con. Ta tiết kiệm bộ nhớ bằng cách tính lại một số thông tin ở các mức đệ quy thay vì giữ toàn bộ bảng.

### 7.4. Bảng so sánh

| Mục tiêu | Thời gian | Bộ nhớ phụ |
|---|---:|---:|
| Tính độ dài LCS bằng bảng đầy đủ | \(O(mn)\) | \(O(mn)\) |
| Tính độ dài bằng hai hàng | \(O(mn)\) | \(O(\min(m,n))\) |
| Khôi phục một LCS bằng Hirschberg | \(O(mn)\) | \(O(\min(m,n))\) phụ, ngoài đầu ra |

Đây là một đánh đổi có cấu trúc: biết công thức truy hồi cần những trạng thái nào cho phép loại bỏ phần lớn bộ nhớ mà vẫn giữ bậc thời gian.

## 8. Tiền xử lý và chỉ mục: đổi bộ nhớ để giảm thời gian truy vấn

Khi dữ liệu được truy vấn nhiều lần, có thể dùng bộ nhớ để lưu một cấu trúc giúp truy vấn nhanh hơn.

### 8.1. Quét tuần tự

Cho một mảng chưa sắp xếp gồm \(n\) phần tử. Tìm xem khóa \(x\) có tồn tại hay không bằng quét tuần tự:

- Thời gian mỗi truy vấn: \(O(n)\).
- Bộ nhớ phụ: \(O(1)\).

Nếu có \(q\) truy vấn độc lập:

\[
T_{\text{total}}=O(qn).
\]

### 8.2. Sắp xếp và tìm kiếm nhị phân

Sắp xếp mảng một lần:

- Tiền xử lý: \(O(n\log n)\).
- Bộ nhớ phụ: tùy thuật toán sắp xếp.
- Mỗi truy vấn: \(O(\log n)\).

Tổng thời gian:

\[
O(n\log n+q\log n).
\]

Mảng sắp xếp dùng \(O(n)\) bộ nhớ cho dữ liệu, nhưng nếu tính riêng bộ nhớ phụ thì phụ thuộc cách sắp xếp.

### 8.3. Bảng băm

Một bảng băm có thể cho thời gian truy vấn kỳ vọng \(O(1)\) với giả định phù hợp về hàm băm và tải bảng.

- Xây dựng: \(O(n)\) kỳ vọng trong mô hình thông thường.
- Bộ nhớ: \(O(n)\).
- Truy vấn: \(O(1)\) kỳ vọng.
- Worst-case: có thể là \(O(n)\) nếu nhiều khóa rơi vào cùng vùng va chạm.

Bộ nhớ bổ sung được dùng để giảm thời gian truy vấn, nhưng bảo đảm expected khác với worst-case.

### 8.4. Bảng địa chỉ trực tiếp

Nếu khóa là số nguyên trong miền \(0,\ldots,U-1\), ta có thể dùng mảng đánh dấu:

- Khởi tạo: \(O(U)\).
- Chèn các khóa: \(O(n)\).
- Truy vấn: \(O(1)\) worst-case.
- Bộ nhớ: \(O(U)\).

Khi \(U\) nhỏ, đây là lựa chọn hiệu quả. Khi \(U\) rất lớn so với \(n\), bộ nhớ có thể lãng phí.

Đánh đổi ở đây phụ thuộc mật độ:

\[
\text{mật độ}=\frac nU.
\]

Không có phương án nào tốt nhất nếu chưa biết \(n\), \(U\) và số truy vấn.

## 9. Streaming: bộ nhớ nhỏ và số lượt đọc

Trong mô hình streaming, đầu vào đến theo thứ tự và thuật toán thường chỉ được giữ một lượng trạng thái nhỏ.

Các lựa chọn chính:

- Một lượt đọc, bộ nhớ nhỏ.
- Nhiều lượt đọc, bộ nhớ nhỏ nhưng tốn thời gian I/O.
- Một lượt đọc, lưu nhiều trạng thái để trả lời nhiều truy vấn.
- Lưu dữ liệu ra bộ nhớ ngoài để có thể xử lý sau.

### 9.1. Một lượt và nhiều lượt

Một thuật toán một lượt phải quyết định trạng thái nào cần giữ khi dữ liệu cũ không thể đọc lại.

Một thuật toán nhiều lượt có thể dùng lần đọc đầu để tính thông tin tổng quát, lần sau để xác minh hoặc tính chi tiết. Đổi lại, nó phải quét dữ liệu nhiều lần.

Nếu kích thước đầu vào là \(N\) phần tử và mỗi lượt đọc toàn bộ dữ liệu, \(p\) lượt tạo ít nhất \(pN\) lần đọc phần tử, chưa tính chi phí xử lý.

### 9.2. Xấp xỉ có thể giảm bộ nhớ

Một số bài toán không cần kết quả chính xác tuyệt đối. Ví dụ:

- Đếm số phần tử phân biệt gần đúng.
- Ước lượng tần suất.
- Ước lượng số lượng hoặc moment.
- Tìm phần tử gần trung vị.

Thuật toán có thể dùng sketch hoặc cấu trúc xác suất nhỏ hơn dữ liệu gốc. Đổi lại, kết quả có sai số hoặc xác suất lỗi được kiểm soát.

Khi so sánh một thuật toán xấp xỉ với thuật toán chính xác, cần đưa chất lượng kết quả vào tiêu chí, không chỉ thời gian và bộ nhớ.

### 9.3. Cận dưới streaming và điều kiện mô hình

Cận đếm trạng thái ở phần trước cho thấy một thuật toán streaming chính xác, một lượt cho bài toán thành viên có thể cần:

\[
\Omega\left(\log\binom Un\right)
\]

bit.

Nếu cho phép nhiều lượt, truy vấn bị giới hạn, hoặc chấp nhận lỗi xác suất, số trạng thái cần thiết có thể thay đổi. Cận dưới phải khớp đúng mô hình mà ứng dụng thực sự sử dụng.

## 10. Pebble game: mô hình hóa lưu trữ và tính lại

Một cách trừu tượng để phân tích đánh đổi thời gian–không gian là xem thuật toán như một đồ thị phụ thuộc tính toán.

- Mỗi nút là một giá trị trung gian cần tính.
- Cạnh \(u\to v\) nghĩa là cần giá trị \(u\) để tính \(v\).
- Một viên sỏi trên nút biểu thị giá trị đang được giữ trong bộ nhớ.
- Đặt viên sỏi lên nút khi tính giá trị đó.
- Bỏ viên sỏi tương ứng với giải phóng bộ nhớ.

Trong pebble game, số viên sỏi tối đa mô hình hóa lượng bộ nhớ; số lần đặt hoặc thao tác có thể phản ánh công việc tính toán, tùy biến thể trò chơi.

### 10.1. Lưu giá trị hay tính lại?

Nếu một nút có nhiều nút con dùng nó, ta có hai lựa chọn:

1. Giữ giá trị sau khi tính để tái sử dụng.
2. Bỏ giá trị để tiết kiệm bộ nhớ, rồi tính lại khi một nhánh khác cần.

Lựa chọn thứ nhất tăng không gian đỉnh; lựa chọn thứ hai có thể tăng số phép tính.

### 10.2. Ví dụ DAG có nút dùng chung

~~~text
       a
      / \
     b   c
      \ /
       d
~~~

Nếu \(b\) và \(c\) cùng cần \(a\), ta có thể tính \(a\) một lần và giữ nó cho đến khi cả hai nhánh dùng xong. Nếu bỏ \(a\) sau nhánh đầu, nhánh sau phải tính lại.

Với đồ thị phụ thuộc lớn, quyết định thời điểm lưu và giải phóng các giá trị trung gian có thể ảnh hưởng đáng kể đến cả bộ nhớ đỉnh và tổng công việc.

### 10.3. Pebbling không phải một công thức chung

Các biến thể pebble game có quy tắc khác nhau, chẳng hạn:

- Pebble thường.
- Pebble đen hoặc trắng.
- Quy tắc đặt và xóa viên sỏi.
- Cho phép hoặc không cho phép tính lại.
- Mục tiêu là đạt một nút đầu ra hay tính toàn bộ đồ thị.

Một cận pebbling phải nêu biến thể cụ thể. Không thể chuyển số viên sỏi của một mô hình thành byte bộ nhớ của mọi chương trình mà không ánh xạ trạng thái rõ ràng.

## 11. Đánh đổi trong tính toán đệ quy

Đệ quy thường sử dụng ngăn xếp để lưu trạng thái của các lời gọi chưa hoàn thành. Có thể giảm bộ nhớ bằng cách chuyển sang vòng lặp hoặc dùng kỹ thuật tái sử dụng vùng nhớ.

### 11.1. Độ sâu đệ quy

Nếu mỗi lời gọi tạo một lời gọi con và độ sâu tối đa là \(n\), ngăn xếp có thể dùng \(O(n)\) bộ nhớ.

Ví dụ, Fibonacci đệ quy trực tiếp có độ sâu \(O(n)\), dù số lời gọi là tăng theo hàm mũ.

### 11.2. Chuyển đệ quy thành vòng lặp

Nếu bài toán có thể biểu diễn bằng trạng thái cập nhật tuần tự, vòng lặp có thể giữ ít biến hơn.

Fibonacci là ví dụ:

- Đệ quy trực tiếp: thời gian tăng theo hàm mũ, ngăn xếp \(O(n)\).
- Memoization: thời gian \(O(n)\), bảng \(O(n)\), ngăn xếp \(O(n)\).
- Vòng lặp: \(O(n)\) phép cộng, \(O(1)\) số biến phụ.

Chuyển đổi này thay đổi cả thời gian và bộ nhớ vì tránh các lời gọi lặp và giảm trạng thái cần giữ.

### 11.3. Tail recursion

Một số ngôn ngữ hoặc trình biên dịch hỗ trợ tối ưu lời gọi đuôi, cho phép tái sử dụng khung ngăn xếp. Không phải môi trường nào cũng bảo đảm tối ưu này.

Khi phân tích không gian, cần biết ngôn ngữ và runtime có tối ưu lời gọi đuôi hay không. Không nên mặc định mọi hàm đệ quy đuôi đều dùng \(O(1)\) stack.

## 12. Đánh đổi trong sắp xếp

Sắp xếp là ví dụ tốt để thấy mô hình dữ liệu và loại khóa ảnh hưởng cận dưới.

### 12.1. Heapsort và merge sort

| Thuật toán | Thời gian worst-case | Bộ nhớ phụ điển hình |
|---|---:|---:|
| Heapsort | \(O(n\log n)\) | \(O(1)\) |
| Merge sort trên mảng | \(O(n\log n)\) | \(O(n)\) |
| Quicksort | \(O(n^2)\) worst-case, \(O(n\log n)\) expected với mô hình chọn pivot phù hợp | Thường \(O(\log n)\) stack kỳ vọng, có thể \(O(n)\) worst-case nếu không kiểm soát |

Trong mô hình so sánh, mọi thuật toán sắp xếp chính xác worst-case cần \(\Omega(n\log n)\) phép so sánh. Heapsort và merge sort đạt cận này nhưng có mức dùng bộ nhớ khác nhau.

### 12.2. Counting sort

Nếu khóa nguyên thuộc miền \(0,\ldots,U-1\), counting sort có thể đếm số lần xuất hiện của mỗi khóa:

- Thời gian: \(O(n+U)\).
- Bộ nhớ phụ: \(O(U)\), hoặc thêm vùng đầu ra tùy biến thể.

Khi \(U=O(n)\), thời gian có thể là \(O(n)\). Đây không phải cách vượt cận dưới comparison sorting; thuật toán dùng thông tin về miền khóa và thao tác truy cập trực tiếp.

### 12.3. Bài học

Không nên nói “dùng thêm bộ nhớ luôn làm sắp xếp nhanh hơn”. Cần hỏi:

- Mô hình so sánh hay mô hình số nguyên?
- Khóa có miền nhỏ không?
- Đầu vào có cần giữ nguyên không?
- Bộ nhớ phụ có tính vùng đầu ra không?
- Bảo đảm thời gian là worst-case hay expected?

## 13. Bộ nhớ đệm và hệ phân cấp bộ nhớ

Trong máy tính hiện đại, không phải mọi byte bộ nhớ có cùng chi phí truy cập.

Một chương trình có thể có cùng số thao tác RAM nhưng thời gian thực khác nhau do cache miss, truy cập không tuần tự hoặc áp lực bộ nhớ.

### 13.1. Lưu nhiều hơn có thể làm chậm

Một bảng tra cứu lớn có thể giảm số phép tính nhưng làm việc truy cập dữ liệu kém cục bộ. Nếu bảng không vừa cache, thời gian truy cập bộ nhớ chính có thể chi phối.

Một cấu trúc dữ liệu nhỏ hơn có thể tính lại một phần nhưng có locality tốt hơn và chạy nhanh hơn trên máy thật.

### 13.2. Cache và block

Trong mô hình cache đơn giản, dữ liệu được chuyển theo khối gồm \(B\) phần tử. Thuật toán có locality tốt có thể giảm số lần chuyển khối.

Vì vậy, phân tích thời gian chỉ đếm phép toán có thể bỏ qua chi phí di chuyển dữ liệu. Với dữ liệu lớn, cần xem xét thêm I/O hoặc cache complexity.

### 13.3. Đổi bộ nhớ để giảm I/O

Một buffer lớn hơn có thể gom nhiều thao tác nhỏ thành một thao tác đọc ghi theo khối. Nó tăng bộ nhớ đệm nhưng giảm số lần I/O.

Tuy nhiên, buffer quá lớn có thể chiếm bộ nhớ của các tiến trình khác hoặc làm giảm không gian dành cho cache. Lựa chọn kích thước buffer là một bài toán tối ưu theo môi trường.

## 14. External memory: thời gian I/O và bộ nhớ trong

Khi dữ liệu lớn hơn RAM, chi phí đọc ghi đĩa thường quan trọng hơn phép toán CPU.

Mô hình external memory thường dùng:

- \(N\): số phần tử dữ liệu.
- \(M\): số phần tử có thể chứa trong bộ nhớ trong.
- \(B\): số phần tử chuyển trong một block I/O.
- \(M/B\): số block có thể giữ trong bộ nhớ trong.

Một thao tác I/O chuyển một block giữa bộ nhớ ngoài và bộ nhớ trong.

### 14.1. Quét tuần tự

Đọc toàn bộ \(N\) phần tử theo block cần:

\[
\Theta\left(\frac NB\right)
\]

lần I/O, giả sử \(N\) chia hết cho \(B\) để đơn giản.

### 14.2. Sắp xếp ngoài

Trong mô hình comparison-based external memory chuẩn, khi bộ nhớ trong chứa \(M\) phần tử và mỗi block có \(B\) phần tử, số I/O để sắp xếp \(N\) phần tử có cận tối ưu theo bậc:

\[
\boxed{
\Theta\left(
\frac NB
\log_{M/B}\frac NB
\right)
}
\]

trong miền tham số chuẩn, khi các tỷ số có ý nghĩa và \(M\) đủ lớn so với \(B\).

Thuật toán external merge sort đạt bậc này bằng cách:

1. Đọc các đoạn vừa bộ nhớ trong và sắp xếp chúng.
2. Ghi các đoạn đã sắp xếp ra đĩa.
3. Trộn nhiều đoạn trong mỗi lượt bằng buffer.
4. Lặp đến khi còn một dãy đã sắp xếp.

Tăng bộ nhớ trong \(M\) cho phép trộn nhiều đoạn hơn trong một lượt, giảm số lượt và số I/O. Đây là một đánh đổi thời gian–không gian thể hiện rõ trong mô hình I/O.

### 14.3. Vì sao cần tách I/O khỏi CPU time?

Một thuật toán có ít phép so sánh nhưng đọc dữ liệu ngẫu nhiên trên đĩa có thể chậm hơn thuật toán thực hiện nhiều phép so sánh hơn nhưng quét tuần tự.

Với dữ liệu lớn, báo cáo cả số phép toán và số lần I/O giúp giải thích hiệu năng chính xác hơn.

## 15. Thuật toán song song: bộ nhớ và thời gian

Trong thuật toán song song, thời gian chạy phụ thuộc số bộ xử lý và khả năng chia sẻ dữ liệu.

Một số đại lượng thường dùng:

- \(W\): tổng công việc (work), tức số thao tác nếu cộng tất cả bộ xử lý.
- \(D\): độ sâu hoặc span, tức độ dài đường phụ thuộc dài nhất.
- \(P\): số bộ xử lý.
- \(T_P\): thời gian chạy trên \(P\) bộ xử lý.

Một cận cơ bản:

\[
T_P\ge\max\left(\frac WP,D\right).
\]

Bộ nhớ có thể tăng khi nhiều tác vụ chạy đồng thời vì mỗi tác vụ cần trạng thái và buffer riêng.

### 15.1. Chia nhỏ công việc

Nếu tăng \(P\), thời gian có thể giảm đến giới hạn span, nhưng số vùng nhớ tạm hoặc dữ liệu đang hoạt động có thể tăng.

### 15.2. Chia sẻ hay sao chép dữ liệu

- Chia sẻ cấu trúc chung giảm bộ nhớ tổng nhưng có thể gây tranh chấp đồng bộ.
- Sao chép dữ liệu cho từng tác vụ tăng bộ nhớ nhưng giảm tranh chấp và cải thiện locality.
- Chia sẻ không đồng bộ có thể gây lỗi dữ liệu nếu không kiểm soát quyền ghi.

Đánh đổi cần xét cả work, span, bộ nhớ, đồng bộ và chi phí truyền dữ liệu.

## 16. Cận dưới thời gian và không gian có thể độc lập

Một bài toán có thể có cận dưới thời gian mạnh mà không có cận dưới không gian tương ứng, hoặc ngược lại.

Ví dụ:

- Comparison sorting có cận dưới \(\Omega(n\log n)\) phép so sánh, nhưng heapsort chỉ dùng \(O(1)\) bộ nhớ phụ.
- Bài toán thành viên streaming chính xác có cận dưới bộ nhớ theo số trạng thái, dù số bước CPU mỗi phần tử có thể nhỏ.
- Một phép tính có thể dùng ít bộ nhớ bằng cách quét lại đầu vào nhiều lần, nhưng tăng thời gian hoặc I/O.

Do đó, cần chứng minh từng cận bằng lập luận phù hợp. Không suy ra cận không gian từ cận thời gian nếu không có định lý liên hệ.

## 17. Không có tích thời gian–không gian phổ quát

Đôi khi ta thấy các phát biểu dạng:

\[
T(n)\cdot S(n)\ge f(n).
\]

Đây là **cận tích thời gian–không gian**. Một cận như vậy có thể đúng cho một bài toán và mô hình cụ thể, nhưng không phải quy luật tổng quát của mọi thuật toán.

### 17.1. Vì sao không thể có một tích chung cho mọi bài toán?

Xét bài toán tính tổng \(n\) số nguyên có độ rộng cố định:

~~~text
SUM(A):
    total = 0

    for x in A:
        total = total + x

    return total
~~~

Trong mô hình RAM với từ máy đủ chứa tổng theo giả định đơn giản, thuật toán dùng:

- Thời gian \(O(n)\).
- Bộ nhớ phụ \(O(1)\).

Nếu khẳng định mọi bài toán đều cần \(T(n)S(n)=\Omega(n^2)\), ví dụ này bác bỏ phát biểu đó.

Một tích cận dưới chỉ có thể áp dụng sau khi xác định bài toán cụ thể, mô hình và cách đo.

### 17.2. Cận tích phụ thuộc mô hình

Một định lý time-space có thể phụ thuộc vào:

- Branching program hoặc decision graph.
- Độ rộng của chương trình.
- Số lần đọc đầu vào.
- Mức truy cập ngẫu nhiên hay tuần tự.
- Số bit trạng thái.
- Bảo đảm tất định hay ngẫu nhiên.
- Độ chính xác của kết quả.

Nếu một bài báo nêu \(T\cdot S=\Omega(f(n))\), hãy tìm phần định nghĩa mô hình trước khi áp dụng kết quả.

### 17.3. Tách số bit và số từ

Một cận dạng:

\[
T\cdot S=\Omega(n^2)
\]

có thể dùng \(S\) tính bằng bit, trong khi một tài liệu khác tính \(S\) bằng words. Nếu một word có \(\Theta(\log n)\) bit, hai phát biểu khác nhau một hệ số \(\log n\), có thể ảnh hưởng đến bậc tiệm cận.

Không so sánh cận khi đơn vị bộ nhớ chưa thống nhất.

## 18. Các kỹ thuật chứng minh cận dưới

### 18.1. Đếm kết quả hoặc trạng thái

Đếm số trường hợp đầu vào hoặc kết quả mà thuật toán phải phân biệt. Nếu mỗi trạng thái chỉ phân biệt được một số hữu hạn trường hợp, suy ra số bit tối thiểu.

### 18.2. Cây quyết định

Dùng số nhánh của mỗi phép kiểm tra và số lá cần có để phân biệt các đầu vào. Cận chiều cao cây cho cận thời gian.

### 18.3. Lập luận đối thủ (adversary)

Đối thủ trả lời truy vấn theo cách khiến thuật toán chưa thể loại trừ nhiều khả năng. Ta chứng minh thuật toán buộc phải hỏi đủ số câu hỏi hoặc đọc đủ thông tin.

### 18.4. Giảm bài toán

Nếu bài toán \(A\) có thể giải bằng cách gọi thuật toán cho bài toán \(B\) với chi phí phụ nhỏ, cận dưới của \(A\) có thể suy ra cận dưới cho \(B\) theo hướng phù hợp.

Cần mô tả rõ phép biến đổi đầu vào, số lần gọi và chi phí bổ sung.

### 18.5. Thông tin và entropy

Nếu thuật toán phải phân biệt \(N\) trường hợp đồng khả năng, cần ít nhất:

\[
\log_2N
\]

bit thông tin trong một trạng thái có khả năng phân biệt các trường hợp đó.

Lập luận entropy có thể mở rộng cho phân phối không đều, nhưng cần xác định biến ngẫu nhiên và loại thông tin được đo.

### 18.6. Pebbling và đồ thị phụ thuộc

Nếu đầu ra phụ thuộc vào nhiều giá trị trung gian, đồ thị phụ thuộc có thể giúp chứng minh số lượng trạng thái đồng thời cần giữ hoặc số lần tính lại tối thiểu.

## 19. Đánh đổi trong thiết kế thuật toán: cách ra quyết định

Khi có nhiều phương án, hãy xác định mục tiêu trước:

- Thời gian đáp ứng của một truy vấn?
- Tổng thời gian cho nhiều truy vấn?
- Bộ nhớ đỉnh?
- Bộ nhớ trung bình?
- Chi phí I/O?
- Độ trễ hay thông lượng?
- Độ chính xác hay sai số cho phép?

Sau đó lập bảng chi phí theo cùng một mô hình.

### 19.1. Ví dụ lựa chọn theo số truy vấn

Giả sử có mảng \(n\) phần tử và \(q\) truy vấn tìm kiếm.

Quét tuần tự:

\[
T_1(n,q)=O(qn),\qquad S_1(n)=O(1).
\]

Sắp xếp rồi tìm kiếm nhị phân:

\[
T_2(n,q)=O(n\log n+q\log n),
\]

với bộ nhớ phụ tùy thuật toán sắp xếp.

Nếu \(q\) nhỏ, quét tuần tự có thể đủ tốt. Nếu \(q\) lớn, tiền xử lý có thể giảm tổng thời gian đáng kể.

Điểm hòa vốn phụ thuộc hằng số, chi phí sắp xếp, phân bố truy vấn và việc dữ liệu có thay đổi hay không.

### 19.2. Dữ liệu thay đổi thường xuyên

Nếu mảng thay đổi sau mỗi truy vấn, chỉ mục có thể phải cập nhật. Khi đó chi phí không chỉ là xây dựng một lần:

\[
T_{\text{total}}
=
T_{\text{build}}
+
qT_{\text{query}}
+
uT_{\text{update}},
\]

trong đó \(u\) là số lần cập nhật dữ liệu.

Một cấu trúc dùng nhiều bộ nhớ và truy vấn nhanh có thể đắt nếu cập nhật liên tục.

### 19.3. Bộ nhớ bị giới hạn cứng

Nếu ứng dụng có giới hạn bộ nhớ, phương án vượt giới hạn không khả thi dù thời gian lý thuyết tốt hơn.

Khi đó có thể:

- Dùng cấu trúc dữ liệu nén.
- Xử lý theo block.
- Chia dữ liệu thành nhiều lượt.
- Tính lại thay vì lưu toàn bộ.
- Dùng xấp xỉ nếu yêu cầu cho phép.
- Đưa dữ liệu sang bộ nhớ ngoài.

Mỗi lựa chọn phải ghi rõ tác động lên thời gian, I/O và chất lượng kết quả.

## 20. Đo thực nghiệm và giới hạn của phép đo

Đo thời gian và bộ nhớ trên máy thật là cần thiết để chọn triển khai, nhưng không thay thế chứng minh cận dưới.

### 20.1. Những gì cần đo

- Thời gian wall-clock và CPU time.
- Bộ nhớ đỉnh (peak resident memory).
- Bộ nhớ phụ do thuật toán cấp phát.
- Số lần cấp phát và giải phóng.
- Cache miss hoặc số lần truy cập bộ nhớ nếu công cụ hỗ trợ.
- Số block I/O.
- Thời gian tiền xử lý và thời gian truy vấn riêng biệt.

### 20.2. Kiểm soát thực nghiệm

- Dùng cùng dữ liệu và cùng điều kiện máy.
- Thử nhiều kích thước đầu vào.
- Lặp lại để giảm ảnh hưởng nhiễu.
- Ghi rõ phân phối đầu vào.
- Tách thời gian khởi động khỏi thời gian xử lý nếu cần.
- Không loại bỏ kết quả chậm nếu không có lý do kỹ thuật.
- Ghi rõ phiên bản trình biên dịch và cấu hình chạy.

### 20.3. Không suy ra cận dưới từ vài phép đo

Nếu một chương trình chạy gần \(n\log n\) trên các kích thước đã thử, điều đó không chứng minh bài toán có cận dưới \(\Omega(n\log n)\).

Ngược lại, một triển khai có vẻ tuyến tính trên dữ liệu nhỏ không chứng minh nó có thời gian \(O(n)\) cho mọi đầu vào lớn.

Thực nghiệm giúp phát hiện hằng số, cache và điểm nghẽn; cận dưới cần chứng minh theo mô hình.

## 21. Bảng tổng hợp các dạng đánh đổi

| Kỹ thuật | Bộ nhớ | Thời gian | Điều kiện hoặc giới hạn |
|---|---|---|---|
| Memoization | Tăng | Giảm tính lặp | Cần trạng thái có thể lưu và tái sử dụng |
| Tính lại | Giảm | Có thể tăng | Phải còn cách tái tạo giá trị |
| DP hai hàng | Giảm mạnh | Giữ cùng bậc | Chỉ khi công thức cần một số hàng gần |
| Chỉ mục tìm kiếm | Tăng | Giảm truy vấn | Có chi phí xây dựng và cập nhật |
| Bảng địa chỉ trực tiếp | Có thể lớn \(O(U)\) | Truy vấn \(O(1)\) | Miền khóa hữu hạn, đủ nhỏ |
| Streaming nhiều lượt | Có thể thấp | Tăng lượt đọc/I/O | Đầu vào có thể được đọc lại |
| Sketch xấp xỉ | Giảm | Thường nhanh | Chấp nhận sai số có kiểm soát |
| Pebbling/tính lại | Có thể giảm bộ nhớ đỉnh | Có thể tăng công việc | Phụ thuộc đồ thị tính toán |
| Buffer I/O lớn | Tăng buffer | Giảm số lần I/O nhỏ | Phải phù hợp RAM và block |
| Sao chép dữ liệu song song | Tăng | Có thể giảm tranh chấp | Phải cân đối đồng bộ và băng thông |

## 22. Quy trình phân tích một bài toán thời gian–không gian

1. Xác định đầu vào và kích thước \(n\).
2. Chọn mô hình tính toán và đơn vị bộ nhớ.
3. Tách đầu vào, đầu ra và bộ nhớ phụ.
4. Xác định mục tiêu: thời gian, bộ nhớ, I/O hay nhiều tài nguyên.
5. Liệt kê các thuật toán khả thi và cặp \((T,S)\).
6. Chứng minh cận dưới thời gian trong mô hình.
7. Chứng minh cận dưới không gian nếu bài toán yêu cầu.
8. Kiểm tra có định lý time-space tradeoff cụ thể không.
9. Xem xét các phương án lưu trữ, tính lại, tiền xử lý hoặc xấp xỉ.
10. Tính chi phí tổng cho số truy vấn và số lần cập nhật thực tế.
11. Đo triển khai trên dữ liệu đại diện.
12. Báo cáo giả định, bảo đảm và giới hạn.

## 23. Những lỗi thường gặp

- **Nói cận dưới mà không nêu mô hình.** Cận trong mô hình so sánh không nhất thiết áp dụng cho mô hình số nguyên.
- **Nhầm bộ nhớ phụ với tổng bộ nhớ.** Cần nói rõ có tính đầu vào và đầu ra không.
- **Đồng nhất bit với word.** Một word có thể chứa \(\Theta(\log n)\) bit.
- **Suy ra cận không gian từ cận thời gian.** Hai tài nguyên cần lập luận riêng.
- **Cho rằng giảm bộ nhớ luôn làm thời gian tăng theo một tỷ lệ cố định.** Không có quy luật tuyến tính phổ quát.
- **Khẳng định tích \(T(n)S(n)\) có cận chung.** Cận tích chỉ đúng trong mô hình và bài toán cụ thể.
- **Dùng cận comparison sorting cho counting sort.** Hai thuật toán dùng mô hình thao tác khác nhau.
- **Quên chi phí tiền xử lý.** Chỉ mục nhanh có thể đắt khi số truy vấn ít.
- **Quên chi phí cập nhật chỉ mục.** Dữ liệu thay đổi làm thay đổi điểm hòa vốn.
- **Nói DP giảm bộ nhớ mà không kiểm tra truy vết.** Tính giá trị và khôi phục nghiệm có thể cần lượng thông tin khác nhau.
- **Bỏ qua ngăn xếp đệ quy.** Stack là bộ nhớ phụ nếu không được loại trừ theo quy ước.
- **Bỏ qua độ dài bit của số lớn.** Một số biến có thể chứa ngày càng nhiều bit.
- **Nhầm số lần so sánh với thời gian thực.** Cache, I/O và băng thông có thể chi phối.
- **Dùng cận streaming cho mô hình nhiều lượt.** Số lượt và quyền truy cập đầu vào làm thay đổi bài toán.
- **Chuyển kết quả pebbling sang byte mà không ánh xạ mô hình.** Số viên sỏi chỉ là đại diện trừu tượng cho trạng thái.
- **Dùng số đo thực nghiệm làm chứng minh cận dưới.** Đo hiệu năng không chứng minh giới hạn cho mọi thuật toán.

## 24. Bài tập tự kiểm tra

1. Phân biệt \(T(n)\) và \(S(n)\).
2. Bộ nhớ phụ có nhất thiết bao gồm vùng đầu vào không?
3. Vì sao cận dưới phải nêu rõ mô hình tính toán?
4. Chứng minh comparison sorting cần ít nhất \(\log_2(n!)\) phép so sánh trong trường hợp xấu nhất.
5. Vì sao cận \(\Omega(n\log n)\) của sắp xếp so sánh không mâu thuẫn với counting sort?
6. Phát biểu nguyên lý đếm trạng thái để suy ra cận dưới số bit.
7. Trong bài toán thành viên một lượt, vì sao hai tập khác nhau cần hai trạng thái khác nhau?
8. Nêu cận dưới số bit cho tập kích thước \(n\) trên miền \(U\) trong mô hình đã nêu.
9. So sánh memoization Fibonacci với tính lặp bằng hai biến.
10. Vì sao LCS chỉ cần hai hàng khi chỉ tính độ dài?
11. Khi nào chỉ mục tìm kiếm có lợi hơn quét tuần tự?
12. Phân biệt một lượt và nhiều lượt trong streaming.
13. Pebble game mô hình hóa điều gì?
14. Nêu một trường hợp tăng bộ nhớ trong có thể giảm số lần I/O.
15. Công thức external-memory sorting phụ thuộc vào những tham số nào?
16. Vì sao không có tích \(T(n)S(n)\) phổ quát cho mọi bài toán?
17. Nêu hai cách chứng minh cận dưới ngoài đếm trạng thái.
18. Vì sao số đo trên một máy không thay thế chứng minh cận dưới?

**Đáp án gợi ý**

1. \(T(n)\) đo công việc hoặc thời gian theo mô hình; \(S(n)\) đo lượng bộ nhớ theo quy ước.
2. Không. Thường tách bộ nhớ phụ khỏi đầu vào, nhưng phải nêu quy ước.
3. Vì phép toán được phép và chi phí của chúng thay đổi giữa các mô hình.
4. Cây quyết định cần ít nhất \(n!\) lá; cây nhị phân chiều cao \(h\) có tối đa \(2^h\) lá, nên \(h\ge\log_2(n!)=\Omega(n\log n)\).
5. Counting sort khai thác miền khóa và truy cập trực tiếp, không thuộc mô hình chỉ so sánh.
6. Nếu có \(N\) trường hợp phải phân biệt, cần ít nhất \(N\) trạng thái; với \(s\) bit có tối đa \(2^s\) trạng thái, nên \(s\ge\log_2N\).
7. Có phần tử thuộc hiệu đối xứng; truy vấn phần tử đó phải cho hai câu trả lời khác nhau.
8. Ít nhất \(\log_2\binom Un\) bit.
9. Memoization dùng \(O(n)\) thời gian và \(O(n)\) bộ nhớ; vòng lặp dùng \(O(n)\) phép cộng và \(O(1)\) số biến phụ.
10. Mỗi hàng chỉ cần hàng trước và giá trị bên trái trong hàng hiện tại.
11. Khi có đủ nhiều truy vấn để bù chi phí tiền xử lý và bộ nhớ chỉ mục.
12. Một lượt không thể quay lại dữ liệu cũ; nhiều lượt có thể quét lại nhưng tăng thời gian và I/O.
13. Lưu trữ và giải phóng giá trị trung gian trên đồ thị phụ thuộc, cùng chi phí tính lại.
14. Dùng buffer lớn để gom nhiều thao tác nhỏ thành các block I/O.
15. \(N\), \(M\), \(B\) và mô hình comparison-based external memory.
16. Bài toán tổng \(n\) số có thể dùng \(O(n)\) thời gian và \(O(1)\) bộ nhớ phụ; các cận tích chỉ đúng cho mô hình cụ thể.
17. Cây quyết định, lập luận đối thủ, giảm bài toán, entropy hoặc pebbling.
18. Thực nghiệm chỉ quan sát một số đầu vào và triển khai; cận dưới là phát biểu cho mọi thuật toán trong mô hình.

## 25. Ghi nhớ

Đánh đổi thời gian–không gian mô tả cách thuật toán dùng bộ nhớ để giảm tính lại, hoặc chấp nhận tính lại và nhiều lượt đọc để tiết kiệm bộ nhớ. Các ví dụ tiêu biểu gồm memoization, quy hoạch động tối ưu hàng, chỉ mục tìm kiếm, streaming và pebbling.

Một cận dưới phải nêu rõ bài toán, mô hình, đơn vị bộ nhớ và loại bảo đảm. Cây quyết định cho cận \(\Omega(n\log n)\) của sắp xếp so sánh; đếm trạng thái cho cận số bit trong các bài toán streaming và cấu trúc dữ liệu. Không có công thức tích thời gian–không gian áp dụng cho mọi bài toán. Khi lựa chọn thuật toán, hãy so sánh toàn bộ chi phí tiền xử lý, truy vấn, cập nhật, bộ nhớ phụ, I/O và chất lượng kết quả trong cùng một mô hình.
