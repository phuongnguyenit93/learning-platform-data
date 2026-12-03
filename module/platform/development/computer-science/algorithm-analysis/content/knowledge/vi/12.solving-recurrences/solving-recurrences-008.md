# Chứng minh cận dưới và ghép thành cận Θ

Khi giải một hệ thức truy hồi, ta thường tìm được một biểu thức mô tả thời gian chạy, nhưng để kết luận tốc độ tăng trưởng chính xác cần chứng minh cả hai phía. **Cận trên** cho biết chi phí không tăng nhanh hơn một mức nào đó; **cận dưới** cho biết chi phí không thể nhỏ hơn một mức nào đó. Khi hai cận có cùng hàm tăng trưởng, ta thu được cận chặt \(\Theta\).

Trong phân tích thuật toán, cận dưới đặc biệt hữu ích khi muốn chứng minh một thành phần công việc xuất hiện ở mọi cách thực hiện, hoặc khi tổng chi phí ở nhiều mức của cây đệ quy không thể nhỏ hơn một đại lượng đã chọn. Bài này trình bày cách dùng cây đệ quy và quy nạp để chứng minh cận dưới, sau đó ghép cận dưới với cận trên trong cùng mô hình.

## 1. Ý nghĩa của Ω và Θ

Với hai hàm không âm \(T(n)\) và \(g(n)\), ta nói:

\[
T(n)\in O(g(n))
\]

nếu tồn tại các hằng số \(c_2>0\) và \(n_0\) sao cho:

\[
T(n)\le c_2g(n)\qquad\text{với mọi }n\ge n_0.
\]

Đây là cận trên tiệm cận: khi kích thước đủ lớn, chi phí không vượt quá một bội hằng số của \(g(n)\).

Ta nói:

\[
T(n)\in\Omega(g(n))
\]

nếu tồn tại các hằng số \(c_1>0\) và \(n_1\) sao cho:

\[
T(n)\ge c_1g(n)\qquad\text{với mọi }n\ge n_1.
\]

Đây là cận dưới tiệm cận: khi kích thước đủ lớn, chi phí ít nhất bằng một bội hằng số của \(g(n)\).

Nếu cả hai điều kiện cùng đúng:

\[
T(n)\in O(g(n))
\quad\text{và}\quad
T(n)\in\Omega(g(n)),
\]

thì:

\[
\boxed{T(n)\in\Theta(g(n))}
\]

Nói cách khác, tồn tại các hằng số \(c_1,c_2>0\) và một ngưỡng \(n_0\) sao cho:

\[
c_1g(n)\le T(n)\le c_2g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Hai ngưỡng ban đầu có thể khác nhau; khi ghép, chỉ cần chọn ngưỡng mới bằng giá trị lớn hơn trong hai ngưỡng. Các hằng số của cận dưới và cận trên cũng không cần bằng nhau.

## 2. Cận dưới của một truy hồi đến từ đâu?

Xét một truy hồi có chi phí không âm:

\[
T(n)=aT(n/b)+f(n)
\]

trong đó \(a\) là số nguyên dương, \(b>1\) là hằng số và \(f(n)\ge0\) là chi phí tại nút hiện tại. Cây đệ quy có:

- \(a^i\) nút ở mức \(i\).
- Mỗi nút ở mức \(i\) xử lý bài toán con có kích thước \(n/b^i\).
- Tổng chi phí tại mức \(i\) là \(a^if(n/b^i)\).

Vì mọi chi phí đều không âm, tổng chi phí của toàn bộ cây ít nhất bằng tổng chi phí ở bất kỳ tập mức nào được chọn. Đây là nguyên tắc cơ bản để chứng minh cận dưới: chỉ cần xác định một phần công việc chắc chắn phải thực hiện và chứng minh phần đó đã có kích thước ít nhất \(c g(n)\).

Nếu \(n=b^k\) và quá trình chia dừng ở kích thước 1, cây có \(a^k\) lá. Nếu mỗi lá có chi phí cơ sở ít nhất một hằng số dương \(d\), riêng các lá đã đóng góp:

\[
d\,a^k=d\,a^{\log_b n}
=d\,n^{\log_b a}.
\]

Do đó:

\[
T(n)\in\Omega\left(n^{\log_b a}\right).
\]

Cận từ lá chỉ là một phần của tổng. Chi phí ở các mức trong có thể lớn hơn và tạo ra cận dưới mạnh hơn.

## 3. Chứng minh cận dưới bằng cây đệ quy

Xét truy hồi:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

với \(n=2^k\). Mỗi lời gọi tạo hai bài toán con, mỗi bài toán có kích thước bằng một nửa. Ở mức \(i\):

- Có \(2^i\) nút.
- Mỗi nút có chi phí ngoài lời gọi con là \(n/2^i\).
- Tổng chi phí của mức đó là:

\[
2^i\cdot\frac{n}{2^i}=n.
\]

Chiều cao của cây là \(k=\log_2 n\). Vì vậy, có \(k\) mức nội bộ, mỗi mức đóng góp \(n\). Tổng chi phí các mức nội bộ là:

\[
n+n+\cdots+n
=n\log_2 n.
\]

Các lá còn đóng góp \(n\cdot T(1)=n\). Tổng chi phí chính xác là:

\[
T(n)=n\log_2 n+n.
\]

Do đó, riêng các mức nội bộ đã cho:

\[
T(n)\ge n\log_2 n,
\]

nên:

\[
T(n)\in\Omega(n\log n).
\]

Đồng thời, tổng của tất cả các mức là không quá một hằng số nhân với \(n\log n\), nên \(T(n)\in O(n\log n)\). Ghép hai phía:

\[
\boxed{T(n)\in\Theta(n\log n)}.
\]

**Cách đọc cây:** mỗi mức nội bộ có số nút tăng gấp đôi, nhưng chi phí tại mỗi nút giảm một nửa. Vì vậy tổng chi phí của mỗi mức luôn bằng \(n\); có \(\log_2 n\) mức như vậy.

## 4. Chứng minh cận dưới bằng quy nạp

Phương pháp thế (*substitution method*) bắt đầu bằng cách dự đoán một cận, sau đó chứng minh dự đoán đúng bằng quy nạp. Khi chứng minh cận dưới, giả thiết quy nạp thường có dạng:

\[
T(m)\ge c\,g(m)
\]

với mọi \(m<n\). Thay giả thiết này vào các lời gọi con của truy hồi, rồi kiểm tra phần chi phí còn lại có đủ để suy ra \(T(n)\ge c\,g(n)\) hay không.

Tiếp tục dùng:

\[
T(n)=2T(n/2)+n,\qquad T(1)=1
\]

với \(n\) là lũy thừa của 2. Ta muốn chứng minh:

\[
T(n)\ge n\log_2 n.
\]

**Cơ sở:** với \(n=1\):

\[
T(1)=1\ge1\cdot\log_2 1=0.
\]

**Bước quy nạp:** giả sử với \(n/2\):

\[
T(n/2)\ge\frac n2\log_2(n/2).
\]

Thay vào truy hồi:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\ge2\left(\frac n2\log_2(n/2)\right)+n\\
&=n(\log_2 n-1)+n\\
&=n\log_2 n.
\end{aligned}
\]

Vậy mệnh đề đúng với mọi \(n\) là lũy thừa của 2, và:

\[
T(n)\in\Omega(n\log n).
\]

Điểm cần chú ý là chi phí cộng thêm \(n\) bù đúng phần \(-n\) xuất hiện khi thay \(\log_2(n/2)=\log_2 n-1\). Nếu bỏ qua số hạng này, bước quy nạp có thể không đủ mạnh để chứng minh kết luận.

## 5. Khi giả thiết quy nạp chưa đủ mạnh

Không phải mọi dự đoán đều có thể chứng minh trực tiếp. Chẳng hạn, với truy hồi:

\[
T(n)=2T(n/2)+n
\]

Với \(n\ge2\) là lũy thừa của 2, ta có thể thử chứng minh cận trên \(T(n)\le C n\log_2 n\). Khi thay giả thiết quy nạp:

\[
T(n)\le 2C\frac n2\log_2(n/2)+n
=C n\log_2 n+(1-C)n.
\]

Với \(n=2\), ta có \(T(2)=4\), nên chọn \(C\ge2\) để điều kiện cơ sở được thỏa. Với bước quy nạp \(n\ge4\), chỉ cần \(C\ge1\) để biểu thức không vượt quá \(C n\log_2 n\). Nhưng ở một số truy hồi khác, phép thế có thể tạo ra một số hạng dư không kiểm soát được. Khi đó cần:

- Dự đoán một cận chặt hơn, có thêm số hạng phụ.
- Chọn ngưỡng \(n_0\) lớn hơn để tránh các trường hợp nhỏ.
- Dùng một giả thiết quy nạp mạnh hơn, chẳng hạn \(T(n)\ge c n\log n-dn\).
- Chứng minh một bất đẳng thức trung gian trước khi quay lại cận cần tìm.

Với cận dưới, cũng có thể chọn dạng \(T(n)\ge c g(n)-h(n)\) nếu phần hiệu chỉnh \(h(n)\) nhỏ hơn bậc của \(g(n)\), rồi từ đó suy ra \(\Omega(g(n))\) khi \(n\) đủ lớn. Cần nêu rõ vì sao số hạng hiệu chỉnh không làm mất cận dưới mong muốn.

## 6. Ví dụ ghép cận trong truy hồi khác

Xét:

\[
T(n)=T(n/2)+1,\qquad T(1)=1
\]

với \(n=2^k\). Mỗi mức chỉ có một nút và chi phí nội bộ bằng 1. Cây có \(k=\log_2 n\) mức nội bộ, rồi đến một lá. Vì vậy:

\[
T(n)=\log_2 n+1.
\]

Từ đây:

\[
T(n)\ge\log_2 n
\quad\Rightarrow\quad
T(n)\in\Omega(\log n),
\]

và:

\[
T(n)\le2\log_2 n
\quad\text{với }n\ge2,
\]

nên \(T(n)\in O(\log n)\). Suy ra:

\[
\boxed{T(n)\in\Theta(\log n)}.
\]

Một ví dụ khác:

\[
T(n)=2T(n/2)+1,\qquad T(1)=1.
\]

Cây có \(n\) lá, mỗi lá tốn 1; do đó \(T(n)\ge n\), tức \(T(n)\in\Omega(n)\). Mặt khác, tổng số nút của cây nhị phân đầy đủ có \(n\) lá là \(2n-1\), nên tổng chi phí là \(O(n)\). Vì vậy:

\[
\boxed{T(n)\in\Theta(n)}.
\]

Hai ví dụ này cho thấy cận dưới có thể đến từ số mức nội bộ hoặc từ số lá, tùy phần nào của cây tạo ra đóng góp lớn.

## 7. Ghép cận dưới và cận trên đúng cách

Để kết luận \(T(n)\in\Theta(g(n))\), phải chứng minh cả hai bất đẳng thức cho **cùng một hàm chi phí**, cùng biến kích thước, cùng miền đầu vào và cùng mô hình phân tích:

\[
c_1g(n)\le T(n)\le c_2g(n)
\]

với mọi \(n\) đủ lớn.

Ví dụ, nếu đã chứng minh:

\[
T(n)\in\Omega(n\log n)
\quad\text{và}\quad
T(n)\in O(n\log n),
\]

thì có thể kết luận \(T(n)\in\Theta(n\log n)\).

Nhưng nếu chỉ có:

\[
T(n)\in\Omega(n)
\quad\text{và}\quad
T(n)\in O(n^2),
\]

thì chưa thể kết luận \(\Theta(n)\) hay \(\Theta(n^2)\). Hàm thực tế có thể nằm ở bất kỳ tốc độ tăng trưởng nào tương thích với hai cận này, ví dụ \(n\log n\) hoặc \(n^{3/2}\).

Tương tự, không thể ghép cận trên cho trường hợp trung bình với cận dưới cho trường hợp xấu nhất rồi gọi kết quả là \(\Theta\) của một loại bảo đảm duy nhất. Phải thống nhất đang xét trường hợp tốt nhất, xấu nhất, trung bình theo phân bố nào, hoặc một hàm truy hồi trừu tượng đã được xác định.

## 8. Cận dưới chặt và cận dưới không chặt

Một cận dưới đúng chưa chắc là cận hữu ích nhất. Ví dụ, nếu:

\[
T(n)\in\Theta(n\log n),
\]

thì các phát biểu \(T(n)\in\Omega(n)\) và \(T(n)\in\Omega(\log n)\) đều đúng, nhưng chúng yếu hơn \(\Omega(n\log n)\).

Mục tiêu khi chứng minh cận dưới thường là tìm hàm \(g(n)\) có bậc lớn nhất mà vẫn bảo đảm:

\[
T(n)\in\Omega(g(n)).
\]

Khi cận dưới và cận trên khớp nhau, ta đã xác định được bậc tăng trưởng chặt của hàm chi phí. Nếu chúng chưa khớp, cần tìm thêm thông tin hoặc cải thiện một trong hai chứng minh.

## 9. Giới hạn miền và xử lý floor/ceiling

Nhiều phép giải truy hồi trước tiên giả sử \(n=b^k\) để cây đệ quy có các mức đều nhau. Điều này giúp viết số mức thành \(\log_b n\) và tránh ký hiệu làm tròn trong từng lời gọi.

Với kích thước bất kỳ, truy hồi có thể chứa:

\[
T(\lfloor n/b\rfloor),\qquad
T(\lceil n/b\rceil)
\]

Không nên tự bỏ floor hoặc ceiling mà không giải thích. Có thể:

- Chứng minh trực tiếp bằng các kích thước làm tròn.
- Chọn lũy thừa của \(b\) gần \(n\) và dùng tính đơn điệu của \(T\), nếu đã chứng minh được tính đơn điệu và các điều kiện so sánh cần thiết.
- Dùng các bất đẳng thức như \(\lfloor n/b\rfloor\ge n/b-1\) để kiểm soát sai khác và xử lý phần kích thước nhỏ riêng.

Khi mở rộng từ \(n=b^k\) sang mọi \(n\), cần giữ nguyên cận tiệm cận và xác định một ngưỡng \(n_0\) đủ lớn. Nếu truy hồi không đơn điệu, không thể mặc nhiên suy rộng chỉ bằng cách kẹp giữa hai lũy thừa gần nhau.

## 10. Quy trình chứng minh cận dưới và Θ

Khi giải một truy hồi, có thể dùng quy trình sau:

1. Viết rõ miền của \(n\), điều kiện cơ sở và giả thiết chi phí không âm nếu cần.
2. Dự đoán hàm \(g(n)\) từ cấu trúc truy hồi hoặc cây đệ quy.
3. Tìm phần công việc chắc chắn phải thực hiện: một tập mức, các lá, hoặc một nhóm lời gọi con.
4. Dùng cây đệ quy để cộng chi phí của phần đó và suy ra \(T(n)\ge c g(n)\).
5. Nếu cây chưa cho thấy cận chặt, dùng quy nạp để chứng minh cận dưới với hằng số và ngưỡng cụ thể.
6. Chứng minh cận trên \(T(n)\le Cg(n)\) bằng cây, quy nạp hoặc một kỹ thuật phù hợp.
7. Kiểm tra hai cận nói về cùng hàm, cùng loại bảo đảm và cùng mô hình chi phí.
8. Chọn ngưỡng lớn nhất trong các ngưỡng và kết luận \(T(n)\in\Theta(g(n))\).

Một bài chứng minh tốt cần chỉ ra rõ hằng số dương, ngưỡng kích thước và lý do bất đẳng thức đúng. Việc bỏ các hạng bậc thấp hoặc hệ số hằng chỉ nên thực hiện sau khi đã thiết lập được các bất đẳng thức cần thiết.

## 11. Những lỗi thường gặp

- **Chỉ chứng minh cận trên rồi kết luận Θ:** \(O(g(n))\) một mình không chứng minh được cận dưới.
- **Chọn một phần cây đệ quy không đủ lớn:** cần tính tổng chi phí của phần mức hoặc lá được chọn, không chỉ đếm số nút.
- **Bỏ qua chi phí cơ sở:** cận từ lá cần điều kiện chi phí ở mỗi lá có cận dưới dương.
- **Giả sử chi phí luôn không âm mà không nêu mô hình:** việc bỏ các phần của tổng để lấy cận dưới cần các thành phần bị bỏ không âm.
- **Dùng giả thiết quy nạp yếu:** phần dư sau khi thế có thể không đủ để suy ra bất đẳng thức mục tiêu.
- **Ghép cận của hai trường hợp khác nhau:** cận tốt nhất, xấu nhất và trung bình không thể thay thế cho nhau.
- **Khẳng định Θ khi hai hàm chưa khớp:** \(\Omega(n)\) cùng \(O(n^2)\) chỉ tạo ra một khoảng cận.
- **Bỏ qua floor/ceiling và miền cơ sở:** chứng minh trên lũy thừa của \(b\) cần được mở rộng có căn cứ sang kích thước bất kỳ.

Chứng minh cận dưới làm rõ lượng công việc mà thuật toán buộc phải thực hiện. Khi cận đó khớp với cận trên đã chứng minh cho cùng hàm truy hồi, ta có cận \(\Theta\), mô tả chính xác bậc tăng trưởng tiệm cận của chi phí.
