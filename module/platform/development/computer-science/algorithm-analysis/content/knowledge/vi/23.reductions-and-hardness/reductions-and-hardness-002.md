# Chiều quy dẫn khi chứng minh cận dưới hoặc độ khó

Khi muốn chứng minh một bài toán khó, ta thường bắt đầu từ một bài toán đã biết là khó rồi biến đổi nó thành bài toán đang xét. Chiều của phép biến đổi quyết định kết luận có đúng hay không. Nếu biến bài toán nguồn \(A\) thành bài toán đích \(B\), ký hiệu \(A\leq_p B\), thì một bộ giải cho \(B\) cũng có thể giải \(A\) sau phần tiền xử lý đa thức. Vì vậy, \(B\) khó ít nhất như \(A\).

Nguyên tắc này là nền tảng của các chứng minh NP-hard và NP-complete. Nó cũng có thể dùng để chuyển cận dưới về thời gian hoặc tài nguyên, nhưng khi đó cần kiểm soát chi phí quy dẫn và quan hệ giữa kích thước đầu vào hai bài toán.

## 1. Đọc mũi tên từ bài toán nguồn đến bài toán đích

Xét hai bài toán quyết định \(A\) và \(B\). Một quy dẫn many-one đa thức từ \(A\) sang \(B\), ký hiệu:

\[
A\leq_p B,
\]

là một hàm \(f\) có thể tính trong thời gian đa thức sao cho với mọi đầu vào \(x\):

\[
x\in A\iff f(x)\in B.
\]

Trong ký hiệu này:

- \(A\) là **bài toán nguồn**: đầu vào ban đầu cần giải.
- \(B\) là **bài toán đích**: bài toán nhận đầu vào sau biến đổi và được gọi như một bộ giải phụ.
- \(f\) là phép biến đổi: nó phải chạy trong thời gian đa thức và bảo toàn đáp án YES/NO.

Hãy đọc \(A\leq_p B\) thành: “Có thể giải \(A\) bằng cách biến đổi đầu vào rồi giải \(B\).” Nếu có một thuật toán cho \(B\), ta xây dựng thuật toán cho \(A\) bằng ba bước:

1. Tính \(y=f(x)\).
2. Chạy thuật toán giải \(B\) trên \(y\).
3. Trả lại đáp án của \(B\), vì đáp án đó bằng đáp án của \(A\).

Do đó, mũi tên hướng từ bài toán cần giải sang bài toán được dùng làm công cụ. Bài toán ở bên phải có thể khó hơn bài toán ở bên trái.

## 2. Vì sao chiều này chuyển được độ khó?

Giả sử \(A\leq_p B\). Nếu \(B\) có thuật toán thời gian đa thức, ta có thể ghép thuật toán đó với phép biến đổi \(f\) để giải \(A\) trong thời gian đa thức. Suy ra:

\[
B\in P\Longrightarrow A\in P.
\]

Phát biểu tương đương hữu ích hơn khi chứng minh độ khó:

\[
A\notin P\Longrightarrow B\notin P,
\]

nếu ta đang xét các bài toán và mô hình tính toán mà mệnh đề \(A\notin P\) đã được chứng minh. Trong thực tế, với các bài toán NP-hard, ta thường không có chứng minh vô điều kiện rằng chúng không thuộc P; vì vậy kết luận được diễn đạt bằng quan hệ NP-hard.

Nếu \(A\) là NP-hard và \(A\leq_p B\), thì \(B\) là NP-hard. Thật vậy, mọi bài toán trong NP đều quy dẫn đa thức về \(A\); ghép phép quy dẫn đó với \(A\leq_p B\), ta có thể quy dẫn mọi bài toán trong NP về \(B\).

Nếu thêm \(B\in NP\), ta kết luận \(B\) là NP-complete. Hai điều kiện cần được chứng minh riêng:

- **NP-hard:** lấy một bài toán NP-hard đã biết \(A\), rồi chứng minh \(A\leq_p B\).
- **Thuộc NP:** đưa ra chứng cứ cho trường hợp YES và chỉ ra chứng cứ có thể được kiểm tra trong thời gian đa thức.

## 3. Chọn đúng chiều khi chứng minh bài toán đích khó

Giả sử mục tiêu là chứng minh bài toán mới \(B\) khó. Quy trình chuẩn là:

1. Chọn một bài toán \(A\) đã biết là NP-hard hoặc NP-complete.
2. Nhận một đầu vào tùy ý \(x\) của \(A\).
3. Xây dựng đầu vào \(f(x)\) hợp lệ của \(B\).
4. Chứng minh \(x\) là YES của \(A\) khi và chỉ khi \(f(x)\) là YES của \(B\).
5. Chứng minh \(f\) tính được trong thời gian đa thức.
6. Kết luận \(A\leq_p B\), do đó \(B\) NP-hard; nếu \(B\in NP\), thì \(B\) NP-complete.

Điểm cần giữ cố định là bài toán đã biết độ khó phải nằm ở bên trái mũi tên. Ta cần cho thấy bộ giải của bài toán mới, nếu tồn tại, sẽ giải được bài toán khó đã biết.

### Hai chiều suy luận cần phân biệt

| Quan hệ đã chứng minh | Điều có thể kết luận |
|---|---|
| \(A\leq_p B\), \(A\) NP-hard | \(B\) NP-hard |
| \(A\leq_p B\), \(B\in P\) | \(A\in P\) |
| \(A\leq_p B\), \(B\in NP\), \(A\) NP-complete | \(B\) NP-complete |
| \(B\leq_p A\), \(A\) NP-hard | Chưa thể kết luận \(B\) NP-hard |
| \(A\leq_p B\), \(A\in P\) | Chưa thể kết luận \(B\in P\) |

Trường hợp \(B\leq_p A\) chỉ cho biết có thể dùng bộ giải \(A\) để giải \(B\). Nếu \(A\) khó, điều đó không buộc \(B\) cũng khó: một bài toán dễ vẫn có thể quy dẫn về một bài toán khó.

## 4. Ví dụ: quy dẫn từ 3-SAT sang CLIQUE

Ta minh họa cách chọn chiều bằng hai bài toán quyết định:

- **3-SAT:** đầu vào là công thức logic dạng hội của các mệnh đề, mỗi mệnh đề có ba literal; hỏi có phép gán biến làm công thức đúng hay không.
- **CLIQUE:** đầu vào là đồ thị vô hướng \(G\) và số nguyên \(k\); hỏi đồ thị có một clique gồm ít nhất \(k\) đỉnh hay không. Clique là tập đỉnh mà mọi cặp đỉnh phân biệt đều được nối bởi một cạnh.

3-SAT là bài toán NP-complete đã biết. Ta sẽ chứng minh:

\[
3SAT\leq_p CLIQUE.
\]

### 4.1. Xây dựng đồ thị

Giả sử công thức có \(m\) mệnh đề:

\[
\varphi=C_1\land C_2\land\cdots\land C_m,
\]

và mỗi mệnh đề có ba literal. Ta tạo đồ thị như sau:

1. Với mỗi lần xuất hiện của một literal trong một mệnh đề, tạo một đỉnh. Đỉnh ghi nhận cả literal và mệnh đề chứa nó.
2. Không nối hai đỉnh thuộc cùng một mệnh đề.
3. Với hai đỉnh thuộc hai mệnh đề khác nhau, nối chúng nếu hai literal tương ứng không mâu thuẫn với nhau. Cụ thể, không nối \(x\) với \(\neg x\).
4. Đặt ngưỡng clique \(k=m\).

Mỗi mệnh đề có ba literal nên đồ thị có \(3m\) đỉnh. Có thể kiểm tra từng cặp đỉnh để tạo cạnh, vì vậy số thao tác và kích thước đồ thị đều bị chặn bởi đa thức theo kích thước công thức.

### 4.2. Chứng minh bảo toàn đáp án

**Nếu công thức thỏa mãn, đồ thị có clique kích thước \(m\).** Với mỗi mệnh đề, chọn một literal đang nhận giá trị đúng theo phép gán thỏa mãn. Các literal được chọn đến từ những mệnh đề khác nhau. Không có hai literal được chọn nào mâu thuẫn, vì một phép gán không thể làm cả \(x\) và \(\neg x\) cùng đúng. Theo cách xây dựng, mọi cặp đỉnh được chọn đều có cạnh nối. Do đó chúng tạo thành clique gồm \(m\) đỉnh.

**Nếu đồ thị có clique kích thước \(m\), công thức thỏa mãn.** Không có cạnh nào nối hai đỉnh cùng mệnh đề, nên clique chứa nhiều nhất một đỉnh của mỗi mệnh đề. Vì có đúng \(m\) mệnh đề và clique có \(m\) đỉnh, clique phải chọn đúng một literal từ mỗi mệnh đề. Các đỉnh trong clique đôi một không mâu thuẫn. Ta có thể gán các biến để mọi literal được chọn đều đúng; các biến chưa được ràng buộc có thể nhận giá trị tùy ý. Mỗi mệnh đề có một literal được chọn đúng, nên toàn bộ công thức đúng.

Vậy:

\[
\varphi\in 3SAT
\iff
(G,m)\in CLIQUE.
\]

Phép dựng đồ thị chạy trong thời gian đa thức, do đó \(3SAT\leq_p CLIQUE\). Vì 3-SAT là NP-hard, CLIQUE cũng NP-hard. Kết hợp với việc CLIQUE thuộc NP vì một tập \(m\) đỉnh có thể được kiểm tra trong thời gian đa thức, ta kết luận CLIQUE là NP-complete.

Ví dụ này cho thấy hướng quy dẫn có ý nghĩa trực tiếp: ta biến công thức 3-SAT thành đồ thị CLIQUE để dùng một bộ giải CLIQUE giải được 3-SAT.

## 5. Chiều quy dẫn khi chuyển cận dưới thời gian

Quy dẫn cũng có thể chuyển một cận dưới tài nguyên tính toán, nhưng cần phân tích chi phí của chính phép biến đổi. Giả sử:

- Đầu vào của \(A\) có kích thước \(n\).
- Phép quy dẫn tạo đầu vào \(B\) có kích thước \(m(n)\).
- Thời gian tính phép quy dẫn là \(R(n)\).
- Một thuật toán giải \(B\) chạy trong thời gian \(T_B(m)\).

Từ quy dẫn \(A\leq_p B\), ta có thuật toán giải \(A\) với thời gian:

\[
T_A(n)\leq R(n)+T_B(m(n)).
\]

Nếu mọi thuật toán giải \(A\) đều cần ít nhất \(L(n)\) thời gian, thì thuật toán ghép ở trên cũng phải thỏa mãn:

\[
R(n)+T_B(m(n))\geq L(n).
\]

Suy ra:

\[
T_B(m(n))\geq L(n)-R(n).
\]

Đây là điểm cần chú ý: chi phí quy dẫn có thể tự nó tiêu thụ phần lớn cận dưới của bài toán nguồn. Chỉ khi \(R(n)\) nhỏ hơn đáng kể so với \(L(n)\), ta mới thu được cận dưới có ý nghĩa cho bộ giải \(B\) từ bất đẳng thức này.

Ngoài ra, phải chuyển cận theo đúng kích thước đầu vào. Nếu \(m(n)=\Theta(n)\), cận theo \(n\) có thể được viết lại trực tiếp theo kích thước đầu vào của \(B\). Nếu \(m(n)=\Theta(n^a)\), cần thay \(n\) bằng đại lượng tương ứng theo \(m\); không được tự động giữ nguyên số mũ của cận.

### Ví dụ về yêu cầu kiểm soát chi phí

Giả sử tồn tại hằng số \(c>0\) sao cho mọi thuật toán giải bài toán nguồn cần ít nhất \(c n^2\) bước với \(n\) đủ lớn. Phép quy dẫn sang \(B\) chạy trong không quá \(C n\) bước với một hằng số \(C\), đồng thời tạo đầu vào có kích thước \(m(n)=\Theta(n)\). Khi đó:

\[
T_B(m(n))\geq c n^2-Cn
=\Omega(n^2)
=\Omega(m(n)^2).
\]

Trong trường hợp này, phần chi phí quy dẫn thấp hơn bậc tăng của cận dưới nguồn, nên thuật toán cho \(B\) phải gánh phần chi phí bậc hai.

Ngược lại, nếu phép quy dẫn đã tốn \(\Theta(n^2)\), chi phí biến đổi có thể tự nó đã đáp ứng cận dưới bậc hai của bài toán nguồn. Bất đẳng thức

\[
T_B(m(n))\geq L(n)-R(n),
\]

không nhất thiết tạo ra một cận dưới dương hữu ích cho \(T_B\). Không thể dùng cận dưới của \(A\) để kết luận \(B\) cần thời gian bậc hai trong trường hợp đó.

## 6. Cận dưới vô điều kiện và kết luận có điều kiện

Các chứng minh NP-hard cho biết bài toán có quan hệ độ khó với mọi bài toán trong NP. Chúng không tự động chứng minh rằng mọi thuật toán phải chạy trong thời gian mũ. Nếu chưa biết \(P\ne NP\), ta cũng chưa thể kết luận một bài toán NP-complete không có thuật toán đa thức.

Muốn phát biểu một cận dưới cụ thể như \(2^{\Omega(n)}\), cần thêm giả thiết hoặc một định lý cận dưới phù hợp. Chẳng hạn, giả thiết Exponential Time Hypothesis (ETH) đưa ra một giới hạn về khả năng giải 3-SAT trong thời gian dưới mũ theo số biến. Khi dùng quy dẫn để chuyển cận kiểu này, cần kiểm tra:

- Phép quy dẫn có chạy trong thời gian đủ nhỏ so với cận đang xét hay không.
- Số biến, số mệnh đề hoặc tham số của đầu vào đích tăng theo hàm nào của kích thước nguồn.
- Phép quy dẫn có bảo toàn cấu trúc cần thiết để giả thiết cận dưới áp dụng hay không.

Vì vậy, cần phân biệt ba phát biểu:

1. **NP-hard:** mọi bài toán trong NP có thể quy dẫn đa thức về bài toán đang xét.
2. **Không có thuật toán đa thức:** một kết luận thường cần giả thiết \(P\ne NP\) khi áp dụng cho bài toán NP-complete.
3. **Cận dưới định lượng:** ví dụ thời gian \(2^{\Omega(n)}\), thường cần giả thiết mạnh hơn và quy dẫn kiểm soát tốt kích thước tham số.

## 7. Quy dẫn giữa bài toán quyết định và bài toán tối ưu

Nhiều bài toán thực tế yêu cầu tìm giá trị tối ưu, chẳng hạn tìm clique lớn nhất hoặc phủ đỉnh nhỏ nhất. Chứng minh NP-hard thường bắt đầu bằng phiên bản quyết định có ngưỡng:

- Clique: có clique kích thước ít nhất \(k\) không?
- Vertex Cover: có phủ đỉnh kích thước không quá \(c\) không?

Nếu một thuật toán tối ưu giải được bài toán tìm nghiệm tối ưu, ta có thể dùng nó để trả lời phiên bản quyết định bằng cách so sánh giá trị tối ưu với ngưỡng. Vì vậy, một quy dẫn chứng minh phiên bản quyết định khó cũng cung cấp thông tin về độ khó của bài toán tối ưu tương ứng, với điều kiện quan hệ giữa hai phiên bản được nêu rõ.

Khi chuyển một quy dẫn sang bài toán tối ưu, cần xác định liệu thuật toán đích phải trả về một nghiệm, giá trị tối ưu hay chỉ câu trả lời YES/NO. Không nên coi ba dạng đầu ra này là giống nhau nếu chưa chứng minh được cách chuyển đổi.

## 8. Kiểm tra chiều quy dẫn trước khi kết luận

Trước khi hoàn tất chứng minh, hãy tự kiểm tra các câu hỏi sau:

1. Bài toán nào đã biết là khó? Nó có nằm bên trái dấu \(\leq_p\) không?
2. Một đầu vào tùy ý của bài toán nguồn được biến thành đầu vào hợp lệ nào của bài toán đích?
3. Đã chứng minh đủ hai chiều tương đương YES/NO chưa?
4. Phép biến đổi có chạy trong thời gian đa thức và tạo đầu vào có kích thước đa thức không?
5. Nếu chuyển cận dưới thời gian, chi phí quy dẫn \(R(n)\) có nhỏ hơn cận dưới nguồn không?
6. Kích thước đầu vào hoặc tham số đích \(m(n)\) liên hệ với \(n\) như thế nào?
7. Kết luận đang nói về NP-hard, NP-complete, không có thuật toán đa thức hay một cận dưới định lượng? Các giả thiết cần thiết đã được nêu chưa?

Một phép quy dẫn đúng hướng phải biến bài toán khó đã biết thành bài toán cần chứng minh khó. Khi muốn chuyển một cận dưới thời gian cụ thể, cần thêm phép tính chi phí biến đổi và quan hệ kích thước đầu vào. Hai bước kiểm tra này giúp tránh nhầm lẫn giữa chứng minh độ khó theo lớp và chứng minh một cận dưới định lượng.
