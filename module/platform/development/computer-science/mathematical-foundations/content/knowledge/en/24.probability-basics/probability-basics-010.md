# Độc lập giữa hai biến cố và độc lập đồng thời

Khi tính xác suất hai máy chủ cùng hỏng, có thể nhân hai xác suất hỏng riêng lẻ không? Khi ba phép kiểm tra độc lập từng đôi, có thể nhân cả ba xác suất để tính khả năng tất cả cùng đạt không? Cả hai câu hỏi đều đòi hỏi hiểu chính xác **độc lập** là điều kiện gì và điều kiện đó áp dụng cho những biến cố nào.

Độc lập là một quan hệ toán học giữa xác suất các biến cố. Nó cho phép phân tích một sự kiện phức tạp thành những phần đơn giản, nhưng dùng sai giả định này có thể làm thay đổi mạnh kết quả. Với nhiều biến cố, độc lập từng đôi và độc lập đồng thời là hai mức yêu cầu khác nhau.

## 1. Định nghĩa độc lập của hai biến cố

Trong cùng một không gian xác suất, hai biến cố A và B **độc lập** khi và chỉ khi:

\[
\boxed{P(A\cap B)=P(A)P(B).}
\]

Nếu đẳng thức không đúng, chúng phụ thuộc.

Định nghĩa dùng xác suất chung của giao, nên vẫn có nghĩa khi một trong hai biến cố có xác suất 0. Đây là ưu điểm so với việc chỉ định nghĩa bằng một xác suất có điều kiện.

### 1.1. Cách hiểu qua xác suất có điều kiện

Nếu \(P(A)>0\), ta có:

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

Do đó:

\[
\boxed{
A,B\text{ độc lập}
\iff P(B\mid A)=P(B)
\quad\text{khi }P(A)>0.
}
\]

Biết A đã xảy ra không làm thay đổi xác suất B. Tương tự, nếu \(P(B)>0\):

\[
A,B\text{ độc lập}
\iff P(A\mid B)=P(A).
\]

Tính độc lập là đối xứng. Tuy nhiên, các biểu thức xác suất có điều kiện chỉ được dùng khi biến cố ở phần điều kiện có xác suất dương.

### 1.2. Độc lập là một tính chất của mô hình

Hai biến cố không được coi là độc lập chỉ vì:

- Chúng xảy ra ở hai thời điểm khác nhau.
- Chúng được xử lý bởi hai đoạn mã khác nhau.
- Chúng có tên hoặc nội dung khác nhau.
- Ta chưa biết một cơ chế liên hệ giữa chúng.

Một nguồn đầu vào, trạng thái hệ thống hoặc điều kiện môi trường chung vẫn có thể làm chúng phụ thuộc. Muốn dùng công thức tích, cần có giả định được nêu rõ hoặc một chứng minh từ mô hình xác suất.

## 2. Ví dụ hữu hạn: độc lập ngay trong một lần gieo

Gieo một xúc xắc cân bằng sáu mặt, với:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Đặt:

\[
A=\{2,4,6\}\quad\text{(ra mặt chẵn)},
\]

\[
B=\{3,6\}\quad\text{(ra số chia hết cho 3)}.
\]

Ta có:

\[
P(A)=\frac12,\qquad P(B)=\frac13,
\qquad P(A\cap B)=P(\{6\})=\frac16.
\]

Vì:

\[
\frac16=\frac12\cdot\frac13,
\]

A và B độc lập.

Cả hai biến cố đều được xác định từ **cùng một kết quả gieo**, nhưng vẫn độc lập theo định nghĩa. Độc lập không bắt buộc hai biến cố phải thuộc hai thao tác vật lý riêng biệt.

Xét thêm:

\[
C=\{1,2,3\}\quad\text{(ra số không quá 3)}.
\]

Khi đó:

\[
P(A\cap C)=P(\{2\})=\frac16,
\]

nhưng:

\[
P(A)P(C)=\frac12\cdot\frac12=\frac14.
\]

Vậy A và C phụ thuộc. Thật vậy, nếu biết kết quả không quá 3 thì khả năng mặt chẵn chỉ còn \(1/3\), thay vì \(1/2\).

### 2.1. Kiểm tra bằng số phần tử

Trong không gian hữu hạn có các kết quả đồng khả năng:

\[
P(A)=\frac{|A|}{|\Omega|}.
\]

Điều kiện độc lập tương đương:

\[
\boxed{|A\cap B|\,|\Omega|=|A|\,|B|.}
\]

Công thức đếm này chỉ áp dụng khi các kết quả sơ cấp đồng khả năng. Nếu chúng có trọng số khác nhau, phải cộng đúng các trọng số để tính xác suất rồi mới kiểm tra đẳng thức độc lập.

## 3. Độc lập khác với xung khắc

Hai biến cố xung khắc nếu:

\[
A\cap B=\varnothing.
\]

Điều đó nói rằng chúng không thể cùng xảy ra. Độc lập lại yêu cầu xác suất của giao bằng tích hai xác suất.

Nếu A, B xung khắc và đều có xác suất dương thì:

\[
P(A\cap B)=0,
\qquad P(A)P(B)>0.
\]

Vì vậy chúng **không độc lập**.

Ví dụ, trong một lần gieo xúc xắc, biến cố mặt chẵn và biến cố mặt lẻ xung khắc. Biết mặt chẵn đã xuất hiện làm xác suất mặt lẻ trở thành 0, nên thông tin này thay đổi hoàn toàn khả năng của biến cố còn lại.

| Khái niệm | Điều kiện | Ý nghĩa |
|---|---|---|
| Xung khắc | \(A\cap B=\varnothing\) | Không có kết quả làm cả hai cùng xảy ra |
| Độc lập | \(P(A\cap B)=P(A)P(B)\) | Xác suất chung phân tích được thành tích |

Hai biến cố có thể vừa xung khắc vừa độc lập nếu ít nhất một biến cố có xác suất 0. Do đó, phát biểu “xung khắc thì luôn phụ thuộc” cần bổ sung điều kiện hai xác suất đều dương.

## 4. Những trường hợp biên: xác suất 0 và 1

### 4.1. Biến cố xác suất 0 độc lập với mọi biến cố

Nếu \(P(A)=0\), vì \(A\cap B\subseteq A\):

\[
0\le P(A\cap B)\le P(A)=0.
\]

Suy ra:

\[
P(A\cap B)=0=P(A)P(B).
\]

A độc lập với mọi B. Tuy nhiên, \(P(B\mid A)\) không xác định theo công thức tỉ số, nên không được dùng nó để giải thích trường hợp này.

### 4.2. Biến cố xác suất 1 cũng độc lập với mọi biến cố

Nếu \(P(A)=1\), thì \(P(A^c)=0\). Do:

\[
B=(A\cap B)\cup(A^c\cap B)
\]

là một hợp rời nhau, và phần thứ hai có xác suất 0:

\[
P(A\cap B)=P(B)=P(A)P(B).
\]

Độc lập trong những trường hợp biên là hệ quả của định nghĩa, dù cách nói “không có thông tin gì về nhau” có thể kém trực quan.

Một biến cố độc lập với chính nó khi và chỉ khi:

\[
P(A)=P(A)^2,
\]

tức \(P(A)\in\{0,1\}\). Với \(0<P(A)<1\), biết A xảy ra chắc chắn làm thay đổi xác suất A, nên nó không độc lập với chính nó.

## 5. Độc lập được bảo toàn khi lấy phần bù

Giả sử A và B độc lập. Ta có:

\[
A=(A\cap B)\cup(A\cap B^c)
\]

là hợp rời nhau, nên:

\[
\begin{aligned}
P(A\cap B^c)
&=P(A)-P(A\cap B)\\
&=P(A)-P(A)P(B)\\
&=P(A)P(B^c).
\end{aligned}
\]

Vậy A và \(B^c\) độc lập. Đổi vai hai biến cố và lặp lại lập luận, suy ra cả ba cặp sau đều độc lập:

\[
(A,B^c),\qquad(A^c,B),\qquad(A^c,B^c).
\]

Nếu đặt \(p=P(A)\), \(q=P(B)\), bảng xác suất của hai biến cố độc lập có dạng:

| | B | \(B^c\) | Tổng |
|---|---:|---:|---:|
| A | \(pq\) | \(p(1-q)\) | p |
| \(A^c\) | \((1-p)q\) | \((1-p)(1-q)\) | \(1-p\) |
| Tổng | q | \(1-q\) | 1 |

Bảng này biểu diễn đầy đủ bốn mẫu xảy ra/không xảy ra của A và B. Khi đã biết hai xác suất biên p, q, tính độc lập xác định cách phân bố xác suất giữa bốn ô.

## 6. Độc lập từng đôi và độc lập đồng thời

Với ba biến cố trở lên, việc nói “độc lập” cần xác định rõ mức yêu cầu.

### 6.1. Độc lập từng đôi

Họ \(A_1,\ldots,A_n\) độc lập từng đôi nếu mọi cặp chỉ số khác nhau đều thỏa:

\[
P(A_i\cap A_j)=P(A_i)P(A_j).
\]

Điều kiện này chỉ kiểm soát các giao của hai biến cố.

### 6.2. Độc lập đồng thời

Họ \(A_1,\ldots,A_n\) độc lập đồng thời nếu với **mọi tập chỉ số** \(I\subseteq\{1,\ldots,n\}\) có ít nhất hai phần tử:

\[
\boxed{
P\left(\bigcap_{i\in I}A_i\right)
=\prod_{i\in I}P(A_i).
}
\]

Nói cách khác, điều kiện tích phải đúng cho mọi nhóm con có ít nhất hai biến cố, không chỉ các cặp và cũng không chỉ giao của toàn bộ họ.

Với ba biến cố A, B, C, phải có đủ bốn đẳng thức:

\[
P(A\cap B)=P(A)P(B),
\]

\[
P(A\cap C)=P(A)P(C),
\]

\[
P(B\cap C)=P(B)P(C),
\]

\[
P(A\cap B\cap C)=P(A)P(B)P(C).
\]

Độc lập đồng thời kéo theo độc lập từng đôi vì các cặp là những nhóm con đặc biệt. Chiều ngược lại không đúng.

Với n biến cố, định nghĩa yêu cầu đẳng thức cho \(2^n-n-1\) tập chỉ số có ít nhất hai phần tử. Trong các mô hình lớn, người ta thường chứng minh độc lập từ cấu trúc sinh dữ liệu thay vì kiểm tra từng đẳng thức riêng lẻ.

## 7. Phản ví dụ: độc lập từng đôi nhưng không đồng thời

Có bốn thẻ được chọn đều. Mỗi thẻ in ba bit:

\[
\Omega=\{000,011,101,110\}.
\]

Đặt:

- A: bit thứ nhất bằng 1.
- B: bit thứ hai bằng 1.
- C: bit thứ ba bằng 1.

Bảng thành viên là:

| Thẻ | A xảy ra | B xảy ra | C xảy ra |
|---|---|---|---|
| 000 | Không | Không | Không |
| 011 | Không | Có | Có |
| 101 | Có | Không | Có |
| 110 | Có | Có | Không |

Mỗi biến cố chứa hai trong bốn kết quả:

\[
P(A)=P(B)=P(C)=\frac12.
\]

Các giao đôi là:

\[
A\cap B=\{110\},\quad
A\cap C=\{101\},\quad
B\cap C=\{011\}.
\]

Mỗi giao có xác suất \(1/4=(1/2)(1/2)\), nên ba biến cố độc lập từng đôi.

Nhưng không có thẻ `111`, do đó:

\[
A\cap B\cap C=\varnothing,
\qquad P(A\cap B\cap C)=0.
\]

Trong khi tích các xác suất riêng là:

\[
P(A)P(B)P(C)=\frac18.
\]

Vậy chúng không độc lập đồng thời.

Thông tin kết hợp có vai trò quyết định: biết A và B cùng xảy ra buộc kết quả là `110`, nên:

\[
P(C\mid A\cap B)=0,
\]

dù biết riêng A hoặc riêng B vẫn cho xác suất C bằng \(1/2\). Một phụ thuộc chỉ xuất hiện khi xét đồng thời nhiều thông tin có thể bị mọi kiểm tra từng đôi bỏ sót.

## 8. Vì sao chỉ kiểm tra giao của toàn bộ họ cũng chưa đủ?

Đẳng thức:

\[
P(A\cap B\cap C)=P(A)P(B)P(C)
\]

riêng lẻ không bảo đảm ba biến cố độc lập đồng thời, vì những đẳng thức cho các cặp có thể sai.

Ví dụ, lấy đều một số từ \(\Omega=\{1,2,\ldots,8\}\), đặt:

\[
A=B=\{1,2,3,4\},
\qquad C=\{1,5,6,7\}.
\]

Mỗi biến cố có xác suất \(1/2\), và:

\[
A\cap B\cap C=\{1\},
\]

nên:

\[
P(A\cap B\cap C)=\frac18
=P(A)P(B)P(C).
\]

Tuy nhiên:

\[
P(A\cap B)=P(A)=\frac12\ne\frac14=P(A)P(B).
\]

A và B thậm chí là cùng một biến cố có xác suất nằm giữa 0 và 1, nên không độc lập. Muốn có độc lập đồng thời, phải kiểm tra đúng yêu cầu cho **mọi nhóm con**.

## 9. Liên hệ với quy tắc chuỗi

Khi các giao tiền tố có xác suất dương, quy tắc chuỗi cho:

\[
\begin{aligned}
P(A_1\cap\cdots\cap A_n)
={}&P(A_1)P(A_2\mid A_1)\\
&\cdot P(A_3\mid A_1\cap A_2)\cdots
P(A_n\mid A_1\cap\cdots\cap A_{n-1}).
\end{aligned}
\]

Nếu các biến cố độc lập đồng thời, với mỗi k:

\[
P(A_k\mid A_1\cap\cdots\cap A_{k-1})=P(A_k).
\]

Thật vậy, tử số là tích của k xác suất, còn mẫu số là tích của \(k-1\) xác suất đầu. Chia hai biểu thức thu được \(P(A_k)\).

Khi đó giao toàn bộ có xác suất:

\[
P(A_1\cap\cdots\cap A_n)=\prod_{i=1}^{n}P(A_i).
\]

Nếu một biến cố có xác suất 0, giao đầy đủ cũng có xác suất 0; định nghĩa độc lập bằng tích vẫn áp dụng mà không cần chia cho tiền tố bằng 0.

Độc lập từng đôi chỉ bảo đảm việc biết **một biến cố khác** không làm đổi xác suất, khi điều kiện có xác suất dương. Nó không bảo đảm việc biết cả một giao tiền tố cũng không làm đổi xác suất. Phản ví dụ ba bit cho thấy chính xác chỗ rút gọn này có thể thất bại.

## 10. Các mẫu xảy ra và không xảy ra trong một họ độc lập

Nếu \(A_1,\ldots,A_n\) độc lập đồng thời, việc thay một số biến cố bằng phần bù vẫn giữ tính độc lập đồng thời.

Để thấy ý tưởng, gọi B là giao của một nhóm biến cố khác. Khi họ ban đầu độc lập đồng thời:

\[
P(A_1\cap B)=P(A_1)P(B).
\]

Vì:

\[
P(A_1^c\cap B)=P(B)-P(A_1\cap B),
\]

ta có:

\[
P(A_1^c\cap B)=P(A_1^c)P(B).
\]

Lập luận áp dụng cho mọi nhóm con cần xét; lặp lại khi thay những biến cố khác bằng phần bù.

Đặt \(p_i=P(A_i)\). Với hai tập chỉ số rời nhau I và J:

\[
\boxed{
P\left(
\bigcap_{i\in I}A_i
\cap
\bigcap_{j\in J}A_j^c
\right)
=\prod_{i\in I}p_i\prod_{j\in J}(1-p_j).
}
\]

Đặc biệt:

\[
P(\text{không biến cố nào xảy ra})
=\prod_{i=1}^{n}(1-p_i),
\]

\[
\boxed{
P(\text{ít nhất một biến cố xảy ra})
=1-\prod_{i=1}^{n}(1-p_i).
}
\]

Các công thức này cần giả định độc lập đồng thời của họ đang xét. Không được suy ra chúng chỉ từ độc lập từng đôi khi \(n\ge3\).

## 11. Ví dụ mô hình hóa hai máy chủ dự phòng

Một dịch vụ hoạt động nếu ít nhất một trong hai máy chủ hoạt động. Gọi A là biến cố máy chủ thứ nhất hỏng, B là biến cố máy chủ thứ hai hỏng. Giả sử:

\[
P(A)=0.01,\qquad P(B)=0.02.
\]

Nếu A và B độc lập:

\[
P(\text{dịch vụ ngừng})=P(A\cap B)=0.01\cdot0.02=0.0002.
\]

Do đó:

\[
P(\text{dịch vụ hoạt động})=1-0.0002=0.9998.
\]

Nhưng cùng hai xác suất biên đó cũng phù hợp với mô hình sau:

| Tình trạng | Xác suất |
|---|---:|
| Cả hai máy chủ hỏng | 0.005 |
| Chỉ máy chủ thứ nhất hỏng | 0.005 |
| Chỉ máy chủ thứ hai hỏng | 0.015 |
| Cả hai hoạt động | 0.975 |

Tổng bằng 1, và:

\[
P(A)=0.005+0.005=0.01,
\]

\[
P(B)=0.005+0.015=0.02.
\]

Tuy nhiên:

\[
P(A\cap B)=0.005\ne0.0002.
\]

Xác suất dịch vụ hoạt động trong mô hình này chỉ là \(1-0.005=0.995\). Hai xác suất hỏng riêng lẻ không đủ để xác định xác suất hỏng đồng thời.

Một nguyên nhân chung như nguồn điện hoặc thành phần mạng dùng chung có thể tạo kiểu phụ thuộc như vậy. Khi đánh giá phương án dự phòng, điều cần kiểm tra là cơ sở của giả định độc lập, thay vì chỉ nhìn số lượng máy chủ.

## 12. Độc lập có thể mất đi khi thêm điều kiện

Ngay cả khi A và B độc lập trong toàn bộ không gian mẫu, chúng có thể không độc lập trong một nhóm kết quả đã được chọn.

Quay lại xúc xắc cân bằng:

\[
A=\{2,4,6\},\qquad B=\{3,6\}.
\]

Ta đã chứng minh A và B độc lập. Bây giờ biết thêm:

\[
H=\{1,2,3\}.
\]

Trong phạm vi H:

\[
P(A\mid H)=\frac13,
\qquad P(B\mid H)=\frac13,
\]

nhưng:

\[
P(A\cap B\mid H)=0,
\]

vì phần giao ban đầu chỉ chứa 6 và 6 không thuộc H. Do đó:

\[
P(A\cap B\mid H)
\ne P(A\mid H)P(B\mid H).
\]

A và B không độc lập khi điều kiện theo H.

Khái niệm độc lập có điều kiện theo H được kiểm tra bằng chính đẳng thức cuối với dấu bằng, khi \(P(H)>0\). Nó là một yêu cầu khác với độc lập vô điều kiện. Khi lọc dữ liệu theo một điều kiện, phải xem lại quan hệ độc lập trong phạm vi mới.

## 13. Cách kiểm tra và sử dụng giả định độc lập

Một quy trình lập luận phù hợp gồm:

1. **Xác định biến cố:** chúng nói về kết quả nào, trong cùng một phép thử hay mô hình nào?
2. **Xác định phạm vi:** đang xét toàn bộ không gian mẫu hay một nhóm được điều kiện hóa?
3. **Tính các xác suất cần thiết:** với hai biến cố là \(P(A)\), \(P(B)\), \(P(A\cap B)\).
4. **So sánh bằng định nghĩa:** kiểm tra đẳng thức tích, không dựa vào trực giác về tên biến cố.
5. **Với nhiều biến cố, kiểm tra mức yêu cầu:** từng đôi hay đồng thời; công thức dự định dùng cần mức nào?
6. **Sau đó mới rút gọn:** thay các xác suất có điều kiện hoặc áp dụng công thức tích khi đã có căn cứ.

Nếu bài toán đã nêu các phép thử được thực hiện độc lập, có thể dùng giả định đó để xây dựng mô hình chung. Không cần kiểm tra lại bằng một thí nghiệm riêng chỉ để sử dụng giả thiết của đề.

Ngược lại, trong dữ liệu hữu hạn, tần suất quan sát thường không thỏa một đẳng thức xác suất chính xác vì có dao động lấy mẫu. So sánh tần suất là bằng chứng thực nghiệm cần được diễn giải bằng phương pháp thống kê thích hợp; nó không tự trở thành một chứng minh tuyệt đối về độc lập của cơ chế sinh dữ liệu.

## 14. Bài tập tự kiểm tra

### Bài 1: Kiểm tra hai biến cố

Cho \(P(A)=0.4\), \(P(B)=0.3\), \(P(A\cap B)=0.12\). Hai biến cố có độc lập không? Tính \(P(A\cap B^c)\).

**Lời giải:** Có, vì \(0.12=0.4\cdot0.3\). Do tính độc lập với phần bù:

\[
P(A\cap B^c)=0.4\cdot0.7=0.28.
\]

### Bài 2: Xung khắc và độc lập

A và B xung khắc, \(P(A)=0.2\), \(P(B)=0.5\). Chúng có độc lập không?

**Lời giải:** Không. \(P(A\cap B)=0\), trong khi \(P(A)P(B)=0.1\).

### Bài 3: Một biến cố độc lập với chính nó

Một biến cố A có xác suất 0.6. Có thể nói A độc lập với A không?

**Lời giải:** Không, vì \(P(A\cap A)=0.6\), còn \(P(A)^2=0.36\). Chỉ các biến cố có xác suất 0 hoặc 1 mới độc lập với chính nó.

### Bài 4: Ba biến cố độc lập đồng thời

Ba biến cố độc lập đồng thời có xác suất lần lượt là 0.2, 0.3, 0.4. Tính xác suất cả ba xảy ra và xác suất ít nhất một xảy ra.

**Lời giải:**

\[
P(\text{cả ba})=0.2\cdot0.3\cdot0.4=0.024,
\]

\[
P(\text{ít nhất một})=1-0.8\cdot0.7\cdot0.6=0.664.
\]

### Bài 5: Từng đôi chưa đủ

Trong mô hình bốn thẻ `000`, `011`, `101`, `110`, một người tính xác suất cả ba bit bằng 1 là \((1/2)^3\) vì các biến cố độc lập từng đôi. Sai ở đâu?

**Lời giải:** Độc lập từng đôi không cho phép nhân ba xác suất. Không có thẻ `111`, nên xác suất thật bằng 0. Cần độc lập đồng thời để dùng công thức tích cho cả ba theo cách đó.

### Bài 6: Chỉ biết các xác suất biên

Hai biến cố hỏng có xác suất 0.1 và 0.2. Không có giả định về độc lập. Có thể kết luận xác suất cùng hỏng bằng 0.02 không?

**Lời giải:** Không. Ta chỉ suy ra từ các cận cơ bản:

\[
0\le P(A\cap B)\le0.1.
\]

Giá trị 0.02 phù hợp với trường hợp độc lập nhưng không được xác định chỉ từ hai xác suất biên.

## 15. Các điểm cần ghi nhớ

Hai biến cố độc lập khi xác suất của giao bằng tích các xác suất riêng. Khi điều kiện có xác suất dương, định nghĩa tương đương với việc biết một biến cố không làm thay đổi xác suất biến cố còn lại. Độc lập khác xung khắc và được bảo toàn khi lấy phần bù.

Với nhiều biến cố, độc lập đồng thời yêu cầu đẳng thức tích cho mọi nhóm con. Độc lập từng đôi là điều kiện yếu hơn, không đủ để tính giao của ba biến cố trở lên bằng cách nhân tất cả xác suất riêng.

Các mô hình thuật toán, thử nghiệm và hệ thống dự phòng thường dùng độc lập để đơn giản hóa phép tính. Mỗi lần rút gọn cần gắn với một giả định hoặc chứng minh cụ thể, đồng thời phải giữ đúng phạm vi điều kiện đang xét.