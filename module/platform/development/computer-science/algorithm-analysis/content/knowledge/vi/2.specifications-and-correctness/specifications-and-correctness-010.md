# Vai trò của phản ví dụ khi kiểm tra một lập luận

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao một phản ví dụ hợp lệ đủ để bác bỏ một mệnh đề phổ quát.
- Phân biệt phản ví dụ cho tính đúng đắn của thuật toán với ví dụ kiểm tra thông thường.
- Kiểm tra phản ví dụ dựa trên miền đầu vào, tiền điều kiện và hậu điều kiện của đặc tả.
- Dùng các trường hợp biên và đầu vào nhỏ để phát hiện lỗi trong vòng lặp, chỉ số và lập luận quy nạp.
- Thu nhỏ một đầu vào gây lỗi để tìm nguyên nhân cốt lõi.
- Nhận biết khi nào một trường hợp riêng lẻ chưa đủ bác bỏ bảo đảm tiệm cận, trung bình hoặc xác suất.
- Kết hợp phản ví dụ với chứng minh và kiểm thử để đánh giá thuật toán có hệ thống.

## 1. Phản ví dụ là gì?

Một lập luận thuật toán thường chứa các khẳng định như:

- Thuật toán trả về kết quả đúng với mọi đầu vào hợp lệ.
- Vòng lặp luôn kết thúc sau không quá \(n\) bước.
- Hai biểu thức luôn có cùng giá trị.
- Một thao tác luôn cần thời gian hằng số.
- Một thuật toán có thời gian chạy \(O(n\log n)\) trên mọi đầu vào có kích thước \(n\).

Một **phản ví dụ** là một trường hợp cụ thể thỏa mãn các giả định của khẳng định nhưng làm cho kết luận của khẳng định sai. Chỉ cần một trường hợp như vậy là đủ bác bỏ một mệnh đề có dạng “với mọi trường hợp”.

Ví dụ, mệnh đề “mọi số nguyên lẻ đều là số nguyên tố” bị bác bỏ bởi số 9: 9 là số lẻ nhưng không phải số nguyên tố. Không cần liệt kê tất cả số lẻ để chứng minh mệnh đề sai.

Trong phân tích thuật toán, phản ví dụ có vai trò tương tự. Nếu ta tuyên bố một thuật toán sắp xếp đúng với mọi dãy số nguyên, chỉ cần tìm một dãy hợp lệ mà thuật toán trả về kết quả không tăng dần hoặc làm mất một phần tử là đủ bác bỏ tuyên bố đó.

Phản ví dụ giúp ta:

1. Phát hiện giả định bị bỏ sót.
2. Tìm lỗi trong thuật toán hoặc trong chứng minh.
3. Phân biệt điều luôn đúng với điều chỉ đúng trong một số trường hợp.
4. Xác định phạm vi áp dụng thực sự của một phương pháp.
5. Xây dựng bộ kiểm thử tập trung vào những tình huống dễ thất bại.

Phản ví dụ không tự động cho biết cách sửa lỗi. Nó chỉ ra rằng lập luận hiện tại chưa đủ hoặc kết luận đang sai. Sau khi tìm được phản ví dụ, ta vẫn cần phân tích nguyên nhân và sửa thuật toán hoặc thu hẹp phát biểu.

## 2. Vì sao một trường hợp đủ bác bỏ mệnh đề phổ quát?

Xét một mệnh đề có dạng

\[
\forall x\in D,\quad P(x),
\]

nghĩa là tính chất \(P\) được cho là đúng với mọi phần tử trong miền \(D\).

Để bác bỏ mệnh đề này, ta chỉ cần tìm được \(x_0\) sao cho

\[
x_0\in D
\qquad\text{và}\qquad
P(x_0)=\text{sai}.
\]

Khi đó, \(x_0\) là phản ví dụ.

Điều kiện \(x_0\in D\) rất quan trọng. Một trường hợp nằm ngoài miền đầu vào được quy định không thể bác bỏ một bảo đảm chỉ áp dụng trong miền đó.

### Ví dụ về tiền điều kiện

Giả sử đặc tả của tìm kiếm nhị phân yêu cầu mảng được sắp xếp tăng dần. Mệnh đề đúng cần kiểm tra là:

> Với mọi mảng tăng dần và mọi giá trị cần tìm, thuật toán trả về một vị trí hợp lệ nếu giá trị xuất hiện, và báo không tìm thấy nếu giá trị không xuất hiện.

Mảng chưa sắp xếp không thỏa tiền điều kiện. Vì thế, đưa một mảng chưa sắp xếp vào rồi quan sát thuật toán thất bại chỉ chứng minh rằng thuật toán không phù hợp với miền đầu vào rộng hơn. Nó không bác bỏ đặc tả vốn chỉ yêu cầu xử lý mảng đã sắp xếp.

Ngược lại, nếu một cài đặt tìm kiếm nhị phân thất bại trên mảng tăng dần hợp lệ, ta đã có phản ví dụ thực sự cho tuyên bố đúng đắn.

### Phản ví dụ và mệnh đề tồn tại

Không phải mọi phát biểu đều có thể bị bác bỏ bằng một trường hợp đơn lẻ.

- Mệnh đề phổ quát: “Mọi đầu vào hợp lệ đều được xử lý đúng.” Một phản ví dụ bác bỏ được mệnh đề.
- Mệnh đề tồn tại: “Có ít nhất một đầu vào khiến thuật toán trả về 0.” Một đầu vào khác trả về 1 không bác bỏ được mệnh đề này.
- Mệnh đề phủ định phổ quát: “Không có đầu vào nào thỏa tính chất \(P\).” Muốn bác bỏ, ta chỉ cần tìm một đầu vào thỏa \(P\).

Trước khi tìm phản ví dụ, hãy xác định chính xác lượng từ của phát biểu: “mọi”, “một số”, “tồn tại”, “luôn”, “có thể” hay “với xác suất ít nhất”.

## 3. Phản ví dụ trong đặc tả và tính đúng đắn

Một thuật toán được xem là đúng khi nó đáp ứng đặc tả trên toàn bộ miền đầu vào được quy định. Có thể mô tả đặc tả bằng:

- **Tiền điều kiện** \(Pre(x)\): điều kiện mà đầu vào phải thỏa.
- **Thuật toán** \(A\): quy trình xử lý đầu vào.
- **Hậu điều kiện** \(Post(x,A(x))\): điều kiện kết quả phải thỏa.

Một tuyên bố về tính đúng đắn có dạng

\[
\forall x,\quad
Pre(x)\Rightarrow Post(x,A(x)).
\]

Phản ví dụ cho tính đúng đắn là một đầu vào \(x_0\) sao cho:

\[
Pre(x_0)=\text{đúng}
\quad\text{nhưng}\quad
Post(x_0,A(x_0))=\text{sai}.
\]

Kết quả sai là một dạng thất bại. Thuật toán cũng có thể thất bại nếu không kết thúc trong trường hợp đặc tả yêu cầu phải kết thúc, hoặc vi phạm một điều kiện an toàn khác đã được quy định.

### Ví dụ: vòng lặp tính tổng bị thiếu phần tử cuối

Ta muốn tính tổng các số nguyên từ 1 đến \(n\):

\[
S(n)=1+2+\cdots+n=\frac{n(n+1)}{2},
\qquad n\geq 1.
\]

Một cài đặt sai có thể viết:

~~~text
SUM-INCORRECT(n):
    total = 0
    for i = 1 to n - 1:
        total = total + i
    return total
~~~

Vòng lặp dừng ở \(n-1\), nên kết quả thực tế là

\[
0+1+\cdots+(n-1)
=\frac{n(n-1)}{2},
\]

không phải \(\frac{n(n+1)}{2}\).

Chọn \(n=1\):

- Tiền điều kiện \(n\geq 1\) được thỏa.
- Vòng lặp không chạy.
- Thuật toán trả về 0.
- Đặc tả yêu cầu trả về 1.

Do đó, \(n=1\) là một phản ví dụ hợp lệ. Ta không cần thử những giá trị rất lớn để phát hiện lỗi lệch một đơn vị ở giới hạn vòng lặp.

Nếu sửa điều kiện vòng lặp thành chạy từ 1 đến \(n\), kết quả sẽ phù hợp với công thức. Tuy nhiên, sau khi sửa vẫn cần chứng minh hoặc kiểm thử các trường hợp biên khác, chẳng hạn kiểu dữ liệu có đủ lớn để chứa tổng hay không.

## 4. Dùng phản ví dụ để kiểm tra lập luận quy nạp

Chứng minh quy nạp thường có hai phần:

1. **Cơ sở quy nạp:** chứng minh mệnh đề đúng tại giá trị bắt đầu.
2. **Bước quy nạp:** giả sử mệnh đề đúng tại \(n\), rồi chứng minh nó đúng tại \(n+1\).

Nếu bỏ sót cơ sở, chọn sai miền bắt đầu hoặc bước quy nạp không thực sự suy ra trường hợp kế tiếp, kết luận có thể không đúng.

### Một lập luận có vẻ hợp lý nhưng thiếu cơ sở

Xét mệnh đề

\[
P(n):\quad
1+2+\cdots+n=\frac{n(n+1)}{2}.
\]

Ta có thể chứng minh bước quy nạp:

Giả sử

\[
1+2+\cdots+n=\frac{n(n+1)}{2}.
\]

Khi đó,

\[
\begin{aligned}
1+2+\cdots+n+(n+1)
&=\frac{n(n+1)}{2}+(n+1)\\
&=\frac{(n+1)(n+2)}{2}.
\end{aligned}
\]

Đây là công thức đúng cho \(P(n+1)\). Nhưng riêng bước quy nạp chưa chứng minh mệnh đề đúng với mọi \(n\). Ta vẫn cần một cơ sở, chẳng hạn \(P(1)\):

\[
1=\frac{1(1+1)}{2}=1.
\]

Nếu ai đó chỉ chứng minh bước chuyển từ \(P(n)\) sang \(P(n+1)\) mà không chỉ ra một trường hợp đầu tiên đúng, lập luận vẫn thiếu một phần thiết yếu.

Phản ví dụ có thể giúp kiểm tra cơ sở. Nếu công thức được tuyên bố đúng với mọi số nguyên \(n\), hãy thử các giá trị nhỏ nhất trong miền. Nếu mệnh đề chỉ được tuyên bố với \(n\geq 1\), kiểm tra \(n=1\); nếu với \(n\geq 0\), kiểm tra \(n=0\).

### Không nhầm phản ví dụ với chứng minh quy nạp

Một vài giá trị nhỏ cho kết quả đúng không chứng minh công thức đúng với mọi số nguyên. Kiểm tra \(n=1,2,3,4\) chỉ xác nhận bốn trường hợp. Chứng minh quy nạp mới thiết lập được mệnh đề cho toàn bộ miền mà bước quy nạp và cơ sở bao phủ.

Ngược lại, một phản ví dụ hợp lệ có thể bác bỏ kết luận phổ quát ngay lập tức. Bất đối xứng này là lý do phản ví dụ rất hữu ích khi kiểm tra các lập luận toán học và thuật toán.

## 5. Phản ví dụ cho bất biến vòng lặp và điều kiện biên

Một chứng minh tính đúng đắn của vòng lặp thường dựa trên **bất biến vòng lặp**: một tính chất đúng trước vòng lặp và được duy trì sau mỗi lần lặp. Khi vòng lặp kết thúc, bất biến kết hợp với điều kiện dừng phải dẫn đến hậu điều kiện.

Có ba câu hỏi cần kiểm tra:

- Bất biến có đúng trước lần lặp đầu tiên không?
- Nếu bất biến đúng trước một lần lặp, nó có còn đúng sau lần lặp đó không?
- Khi vòng lặp dừng, bất biến và điều kiện dừng có đủ để suy ra kết quả cần có không?

Phản ví dụ có thể chỉ ra lỗi trong từng bước.

### Ví dụ: tìm kiếm nhị phân bỏ qua phần tử cuối cùng

Giả sử mảng được sắp xếp tăng dần. Một cài đặt dùng hai biên đóng \(lo\) và \(hi\), nhưng lại viết điều kiện vòng lặp sai:

~~~text
BINARY-SEARCH-INCORRECT(A, target):
    lo = 0
    hi = length(A) - 1

    while lo < hi:
        mid = floor((lo + hi) / 2)

        if A[mid] < target:
            lo = mid + 1
        else if A[mid] > target:
            hi = mid - 1
        else:
            return mid

    return NOT_FOUND
~~~

Khi \(lo=hi\), vẫn còn đúng một vị trí chưa được kiểm tra. Nhưng điều kiện \(lo<hi\) khiến vòng lặp kết thúc ngay lúc đó.

Xét đầu vào:

~~~text
A = [1]
target = 1
~~~

Đầu vào hợp lệ vì mảng tăng dần. Ban đầu \(lo=0\), \(hi=0\), nên vòng lặp không chạy và thuật toán trả về NOT_FOUND, dù giá trị cần tìm có trong mảng.

Đây là phản ví dụ nhỏ và hợp lệ. Nó chỉ ra rằng điều kiện dừng không xử lý ứng viên cuối cùng. Với cách dùng biên đóng, điều kiện thường phải là \(lo\leq hi\), kèm cập nhật biên phù hợp. Một cách khác là dùng khoảng nửa mở \([lo,hi)\), nhưng khi đó khởi tạo, điều kiện vòng lặp và phép cập nhật đều phải tuân theo cùng quy ước.

Ví dụ này cũng cho thấy một lỗi chỉ số có thể không xuất hiện trên mọi dữ liệu. Các trường hợp mảng một phần tử, phần tử đầu tiên, phần tử cuối cùng và giá trị không tồn tại thường là những ứng viên tốt để tìm phản ví dụ.

## 6. Cách tìm phản ví dụ một cách có hệ thống

Không nên chỉ thử dữ liệu ngẫu nhiên và hy vọng gặp lỗi. Một quy trình có chủ đích sẽ hiệu quả hơn.

### Bước 1: viết lại khẳng định thật chính xác

Tách rõ:

- Miền đầu vào.
- Tiền điều kiện.
- Kết quả hoặc tính chất được khẳng định.
- Điều kiện dừng.
- Bảo đảm về tài nguyên nếu có.

Ví dụ, thay vì viết “tìm kiếm nhị phân luôn đúng”, hãy viết: “Với mọi mảng tăng dần gồm \(n\) phần tử và mọi giá trị \(k\), thuật toán trả về chỉ số của một phần tử bằng \(k\) nếu tồn tại, nếu không thì trả về trạng thái không tìm thấy.”

Khẳng định càng rõ thì điều kiện để một trường hợp trở thành phản ví dụ càng rõ.

### Bước 2: xác định điểm dễ sai

Tập trung vào những chỗ lập luận thường dựa trên giả định ngầm:

- Giá trị nhỏ nhất và lớn nhất của miền.
- Mảng rỗng hoặc chỉ có một phần tử.
- Giá trị trùng lặp.
- Dữ liệu đã tăng, giảm hoặc gần có thứ tự.
- Phần tử ở đầu, giữa hoặc cuối.
- Nhánh điều kiện không thường xuyên được chạy.
- Lần lặp đầu tiên và lần lặp cuối cùng.
- Trường hợp thuật toán không tìm thấy kết quả.
- Giá trị lớn có nguy cơ tràn số hoặc vượt giới hạn kiểu dữ liệu.

Đây là các lớp đầu vào có khả năng làm lộ lỗi biên, lỗi nhánh và giả định sai.

### Bước 3: thử đầu vào nhỏ trước

Đầu vào nhỏ giúp ta tính kết quả mong đợi bằng tay và quan sát từng bước thực hiện.

Ví dụ, khi kiểm tra thuật toán sắp xếp, có thể thử:

~~~text
[]
[7]
[2, 1]
[1, 2]
[2, 2]
[3, 1, 2]
~~~

Các trường hợp này lần lượt kiểm tra dãy rỗng, một phần tử, thứ tự giảm, thứ tự tăng, phần tử trùng và thứ tự hỗn hợp. Nếu đặc tả không cho phép dãy rỗng thì không dùng trường hợp đó làm phản ví dụ; tuy nhiên, nó vẫn có thể hữu ích nếu đang kiểm tra hành vi ngoài miền được hỗ trợ.

### Bước 4: mô phỏng từng bước

Khi một trường hợp thất bại, ghi lại trạng thái quan trọng sau mỗi bước:

- Chỉ số đang xét.
- Giá trị các biến.
- Điều kiện vòng lặp.
- Các phần tử đã được xử lý.
- Vùng dữ liệu còn có thể chứa đáp án.
- Kết quả trung gian và kết quả cuối cùng.

Việc ghi trạng thái giúp phân biệt lỗi trong thuật toán với lỗi trong cách tính kết quả mong đợi.

### Bước 5: kiểm tra phản ví dụ có hợp lệ không

Một phản ví dụ chỉ có giá trị khi thỏa mọi giả định của tuyên bố đang kiểm tra. Hãy xác nhận:

1. Đầu vào thuộc đúng miền.
2. Tiền điều kiện được thỏa.
3. Kết quả mong đợi được tính theo đặc tả.
4. Kết quả thực tế thật sự vi phạm hậu điều kiện.
5. Sai lệch không phải do bộ kiểm thử, cách nhập dữ liệu hoặc cách diễn giải kết quả.

Nếu đầu vào không hợp lệ, hãy dùng nó để kiểm tra khả năng xử lý dữ liệu sai định dạng nếu đó là yêu cầu riêng. Không dùng nó để bác bỏ một bảo đảm chỉ dành cho đầu vào hợp lệ.

### Bước 6: thu nhỏ phản ví dụ

Sau khi tìm được một đầu vào lớn gây lỗi, hãy thử loại bỏ phần tử, giảm giá trị hoặc đơn giản hóa cấu trúc mà vẫn giữ được lỗi. Quá trình này thường được gọi là rút gọn (minimization) hoặc thu nhỏ phản ví dụ.

Ví dụ, một lỗi sắp xếp được phát hiện trên dãy 1.000 phần tử có thể vẫn xảy ra trên dãy chỉ gồm hai phần tử. Dãy nhỏ giúp nhận ra thuật toán đổi chỗ sai chiều hoặc bỏ qua một cặp kề nhau.

Phản ví dụ nhỏ thường có giá trị giải thích cao hơn vì ít yếu tố gây nhiễu. Tuy nhiên, thu nhỏ cần giữ nguyên các điều kiện của miền đầu vào. Không được loại bỏ một phần tử quan trọng đến mức đầu vào không còn đại diện cho tình huống lỗi ban đầu.

## 7. Phản ví dụ cho lập luận về độ phức tạp

Phản ví dụ không chỉ dùng để kiểm tra kết quả đầu ra. Nó còn giúp kiểm tra các tuyên bố về thời gian và bộ nhớ. Tuy nhiên, cần phân biệt cận xấu nhất, cận trung bình và cận tiệm cận.

### Bác bỏ tuyên bố về cận xấu nhất

Giả sử có người tuyên bố tìm kiếm tuyến tính có thời gian xấu nhất \(O(1)\) trên mảng có \(n\) phần tử.

Xét họ đầu vào gồm các mảng dài \(n\) không chứa giá trị cần tìm. Thuật toán phải kiểm tra tất cả \(n\) phần tử, nên thực hiện \(n\) phép so sánh.

Khi \(n\) tăng tùy ý, chi phí tăng tuyến tính. Vì vậy, họ đầu vào này bác bỏ tuyên bố cận xấu nhất \(O(1)\). Một dãy dài cụ thể chỉ cho thấy một trường hợp chạy nhiều bước; họ dãy theo \(n\) mới cho thấy hành vi tăng không phù hợp với cận tiệm cận được tuyên bố.

### Một trường hợp chậm chưa đủ bác bỏ cận trung bình

Giả sử một thuật toán tốn \(n^2\) phép toán trên đúng một đầu vào đặc biệt, nhưng tốn \(n\) phép toán trên mọi đầu vào còn lại. Nếu phân phối đầu vào đều trên một tập có \(2^n\) trường hợp, kỳ vọng có thể được chặn bởi

\[
\mathbb{E}[T(n)]
\leq n+\frac{n^2}{2^n}
=O(n).
\]

Do đó, sự tồn tại của một trường hợp chậm không tự động bác bỏ bảo đảm trung bình \(O(n)\). Ta cần xét xác suất của trường hợp đó và tính kỳ vọng theo phân phối đã nêu.

Nếu phân phối thực tế đặt xác suất lớn lên trường hợp đặc biệt, kết luận có thể khác. Một phân tích trung bình luôn gắn với mô hình đầu vào cụ thể.

### Bác bỏ cận tiệm cận cần xét quy mô tăng

Ký pháp \(O(g(n))\) cho phép bỏ qua một số trường hợp kích thước hữu hạn nhỏ. Vì thế, một đầu vào nhỏ chạy chậm hơn một ngưỡng tùy ý chưa đủ bác bỏ một cận tiệm cận.

Muốn bác bỏ tuyên bố \(T(n)=O(g(n))\), ta cần chỉ ra rằng không tồn tại các hằng số \(c>0\) và \(n_0\) sao cho

\[
T(n)\leq c\,g(n)
\qquad\text{với mọi }n\geq n_0.
\]

Một cách thường dùng là xây dựng một họ đầu vào \(x_n\) có chi phí tăng nhanh hơn \(g(n)\), nghĩa là tỷ số

\[
\frac{T_A(x_n)}{g(n)}
\]

không bị chặn trên khi \(n\) tăng.

### Phản ví dụ và thuật toán ngẫu nhiên

Nếu thuật toán được tuyên bố luôn đúng, một đầu vào cùng một kết quả ngẫu nhiên có thể làm nó trả về kết quả sai sẽ bác bỏ bảo đảm đúng tuyệt đối đó.

Nhưng với thuật toán Monte Carlo, đặc tả có thể cho phép xác suất sai nhỏ hơn một ngưỡng \(\delta\). Một lần chạy sai không tự động bác bỏ tuyên bố xác suất này; cần phân tích xác suất lỗi trên các lần chạy và trên miền đầu vào tương ứng.

Tương tự, một lần chạy vượt thời gian ngưỡng không bác bỏ bảo đảm xác suất cao nếu tuyên bố cho phép một tỷ lệ nhỏ lần chạy vượt ngưỡng. Cần kiểm tra đúng lượng từ xác suất trong phát biểu.

## 8. Phản ví dụ, kiểm thử và chứng minh bổ sung cho nhau

Ba hoạt động này có vai trò khác nhau:

| Hoạt động | Mục tiêu | Kết luận có thể rút ra |
|---|---|---|
| Kiểm thử | Chạy chương trình trên một tập đầu vào | Có thể phát hiện lỗi trên các trường hợp đã chạy |
| Tìm phản ví dụ | Tìm một trường hợp làm khẳng định sai | Bác bỏ được khẳng định phổ quát nếu phản ví dụ hợp lệ |
| Chứng minh | Lập luận cho toàn bộ miền được quy định | Xác lập tính đúng đắn hoặc bảo đảm theo giả định |

Kiểm thử có thể tìm thấy phản ví dụ, nhưng không bảo đảm rằng sẽ tìm thấy mọi lỗi. Một chương trình vượt qua hàng triệu trường hợp vẫn có thể sai trên một đầu vào hiếm.

Chứng minh cũng cần được kiểm tra cẩn thận. Một chứng minh có thể chứa giả định ngầm, bước suy luận không hợp lệ hoặc chỉ chứng minh cho một miền nhỏ hơn miền được tuyên bố. Phản ví dụ là cách kiểm tra hữu ích để tìm ra những điểm như vậy.

Một quy trình thực tế thường lặp lại:

1. Phát biểu đặc tả và lập luận cần kiểm tra.
2. Tìm các trường hợp biên hoặc đầu vào có cấu trúc đặc biệt.
3. Dùng phản ví dụ để bác bỏ hoặc điều chỉnh khẳng định sai.
4. Sửa thuật toán hoặc sửa phạm vi áp dụng của khẳng định.
5. Xây dựng chứng minh cho phiên bản đã sửa.
6. Chuyển phản ví dụ thành ca kiểm thử hồi quy để ngăn lỗi xuất hiện lại.

Phản ví dụ nên được lưu cùng mô tả ngắn về điều kiện gây lỗi. Nhờ vậy, người sửa mã và người đánh giá sau này hiểu được lỗi đã xảy ra trong tình huống nào.

## 9. Những lỗi thường gặp khi dùng phản ví dụ

- **Dùng đầu vào ngoài miền:** trường hợp không thỏa tiền điều kiện không bác bỏ được bảo đảm trong miền hợp lệ.
- **Nhầm một trường hợp đúng với chứng minh:** nhiều ví dụ chạy đúng không chứng minh mệnh đề đúng với mọi đầu vào.
- **Bỏ qua lượng từ:** một trường hợp riêng lẻ có thể bác bỏ mệnh đề phổ quát nhưng không bác bỏ mệnh đề tồn tại.
- **Nhầm phản ví dụ xấu nhất với phản ví dụ trung bình:** một đầu vào rất chậm chưa đủ xác định kỳ vọng dưới phân phối.
- **Dùng đầu vào hữu hạn để kết luận sai về tiệm cận:** cận \(O\), \(\Omega\), \(\Theta\) mô tả hành vi khi kích thước đủ lớn.
- **Không kiểm tra kết quả mong đợi:** đôi khi bộ kiểm thử hoặc người viết kiểm thử mới là thành phần sai.
- **Không thu nhỏ trường hợp lỗi:** đầu vào quá lớn có thể che khuất nguyên nhân thực sự.
- **Sửa theo đúng một trường hợp:** bản sửa có thể làm ví dụ vừa gặp chạy đúng nhưng vẫn vi phạm đặc tả ở một trường hợp biên khác.

## 10. Quy trình ngắn để đánh giá một lập luận

Khi được yêu cầu xem xét một phát biểu về tính đúng đắn hoặc chi phí thuật toán, hãy tự hỏi:

1. Chính xác phát biểu đang khẳng định điều gì?
2. Miền đầu vào và các tiền điều kiện là gì?
3. Kết luận là phổ quát, tồn tại, trung bình hay xác suất?
4. Trường hợp nhỏ nhất nào có thể làm lộ lỗi?
5. Nếu có phản ví dụ, nó có thực sự thuộc miền được xét không?
6. Với tuyên bố tiệm cận, có thể xây dựng một họ đầu vào theo kích thước không?
7. Với tuyên bố trung bình hoặc xác suất, phân phối và ngưỡng xác suất là gì?
8. Sau khi sửa, cần chứng minh điều gì và lưu ca kiểm thử nào?

Câu trả lời cho các câu hỏi này giúp tránh việc bác bỏ sai một lập luận hợp lệ hoặc chấp nhận một lập luận chưa được chứng minh.

## 11. Tự kiểm tra

### Câu 1

Một thuật toán được tuyên bố đúng với mọi mảng tăng dần. Bạn tìm thấy một mảng giảm dần khiến thuật toán trả về kết quả sai. Đây có phải phản ví dụ hợp lệ không?

**Đáp án:** Không, nếu tiền điều kiện yêu cầu mảng tăng dần. Mảng giảm dần nằm ngoài miền đầu vào được bảo đảm. Nó chỉ bác bỏ tuyên bố rộng hơn rằng thuật toán xử lý được mọi mảng.

### Câu 2

Một vòng lặp được cho là tính tổng từ 1 đến \(n\), nhưng thực tế bỏ qua phần tử \(n\). Hãy nêu một phản ví dụ nhỏ.

**Đáp án:** Chọn \(n=1\). Đặc tả yêu cầu kết quả 1, nhưng vòng lặp từ 1 đến \(n-1\) không chạy và trả về 0.

### Câu 3

Một thuật toán có một đầu vào kích thước \(n\) khiến nó chạy \(n^2\) bước. Điều đó có đủ bác bỏ tuyên bố thời gian trung bình \(O(n)\) không?

**Đáp án:** Không. Cần biết xác suất đầu vào đó theo phân phối đang xét và chi phí của các đầu vào còn lại. Một trường hợp rất chậm có thể có xác suất rất nhỏ nên kỳ vọng vẫn là \(O(n)\).

### Câu 4

Vì sao kiểm tra một công thức đúng với 100 giá trị đầu tiên không chứng minh công thức đúng với mọi số nguyên dương?

**Đáp án:** 100 trường hợp chỉ là một tập hữu hạn. Một phản ví dụ có thể xuất hiện ở giá trị lớn hơn. Muốn kết luận phổ quát cần một chứng minh bao phủ toàn bộ miền, chẳng hạn chứng minh quy nạp nếu phù hợp.

### Câu 5

Sau khi tìm được phản ví dụ trên một mảng dài 500 phần tử, vì sao nên thử thu nhỏ mảng?

**Đáp án:** Thu nhỏ giúp loại bỏ yếu tố không liên quan và làm rõ điều kiện tối thiểu gây lỗi. Đầu vào nhỏ thường dễ mô phỏng, giải thích và lưu thành ca kiểm thử hồi quy.

## Kết luận

Phản ví dụ là công cụ ngắn gọn và mạnh để kiểm tra lập luận: một trường hợp hợp lệ làm kết luận sai đủ bác bỏ mệnh đề phổ quát. Để sử dụng đúng, cần xác định miền đầu vào, tiền điều kiện, hậu điều kiện và lượng từ của phát biểu. Với bảo đảm tiệm cận, trung bình hoặc xác suất, phải kiểm tra đúng quy mô và phân phối được giả định; một trường hợp riêng lẻ không phải lúc nào cũng đủ. Kết hợp tìm phản ví dụ, thu nhỏ đầu vào, kiểm thử và chứng minh giúp đánh giá tính đúng đắn cũng như chi phí của thuật toán một cách chặt chẽ hơn.
