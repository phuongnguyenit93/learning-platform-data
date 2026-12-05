# Quy dẫn như cách chuyển một bài toán thành bài toán khác

*Chương: Quy dẫn và độ khó*

Một bài toán mới có thể khó phân tích vì ta chưa biết thuật toán hiệu quả nào giải nó. Thay vì bắt đầu từ đầu, ta có thể chuyển mỗi trường hợp của bài toán mới thành một trường hợp của một bài toán đã hiểu rõ. Nếu phép chuyển đổi bảo toàn câu trả lời và chạy đủ nhanh, một thuật toán giải bài toán đích sẽ trở thành thuật toán giải bài toán ban đầu.

Phép biến đổi đó được gọi là **quy dẫn** (reduction). Với hai bài toán quyết định \(A\) và \(B\), một quy dẫn many-one trong thời gian đa thức từ \(A\) sang \(B\), ký hiệu:

\[
A\le_p B,
\]

là một hàm \(f\) tính được trong thời gian đa thức sao cho với mọi đầu vào hợp lệ \(x\):

\[
\boxed{x\in A\iff f(x)\in B.}
\]

Điều kiện hai chiều bảo đảm phép biến đổi giữ nguyên câu trả lời YES/NO. Nếu có thuật toán hiệu quả cho \(B\), ta có thể giải \(A\) bằng cách tính \(f(x)\), gọi thuật toán giải \(B\), rồi dùng kết quả đó làm câu trả lời cho \(A\).

Chiều quy dẫn rất quan trọng. Từ \(A\le_p B\), ta suy ra \(B\) khó ít nhất bằng \(A\) theo nghĩa thích hợp: nếu \(A\) đã khó, \(B\) cũng phải khó. Ngược lại, nếu \(B\) dễ thì \(A\) cũng dễ. Đảo chiều quy dẫn sẽ làm đảo ngược kết luận về độ khó.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Quy dẫn kết nối việc xây dựng thuật toán với chứng minh cận dưới và phân loại độ khó của bài toán.

## 1. Bài toán như một tập các trường hợp YES

Một bài toán quyết định có thể được mô hình hóa bằng một tập \(L\) gồm các mã hóa đầu vào mà câu trả lời là YES:

\[
L=\{x\mid \text{đáp án của đầu vào }x\text{ là YES}\}.
\]

Ví dụ, bài toán Vertex Cover:

- Đầu vào: đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\).
- Câu hỏi: có tập đỉnh \(C\subseteq V\), \(|C|\le k\), sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(C\) hay không?

Tập tất cả các cặp \((G,k)\) có câu trả lời YES chính là ngôn ngữ của bài toán.

Quy dẫn biến một mã hóa \(x\) của bài toán \(A\) thành mã hóa \(f(x)\) của bài toán \(B\). Để là quy dẫn many-one đúng, phép biến đổi phải bảo toàn việc thuộc/nghịch thuộc ngôn ngữ:

\[
x\in L_A\iff f(x)\in L_B.
\]

Không đủ nếu chỉ bảo toàn một chiều. Cả hai chiều đều cần thiết để kết quả của bài toán \(B\) trả lời chính xác bài toán \(A\).

## 2. Quy dẫn many-one trong thời gian đa thức

Một quy dẫn many-one đa thức từ \(A\) sang \(B\) gồm:

1. Một hàm biến đổi \(f\) nhận đầu vào của \(A\).
2. Thuật toán tính \(f(x)\) trong thời gian đa thức theo kích thước mã hóa của \(x\).
3. Một chứng minh rằng:

\[
x\in A\iff f(x)\in B.
\]

Ký hiệu:

\[
A\le_p B.
\]

“Many-one” có nghĩa là mỗi đầu vào của \(A\) được chuyển thành đúng một đầu vào của \(B\). Sau đó chỉ cần giải một trường hợp của \(B\).

Nếu \(f\) có thời gian \(T_f(n)\), đầu ra có kích thước \(m(n)\), và thuật toán giải \(B\) có thời gian \(T_B(m)\), thuật toán thu được cho \(A\) có thời gian:

\[
T_A(n)=T_f(n)+T_B(m(n))+T_{\mathrm{decode}}(n).
\]

Với quy dẫn đa thức, \(T_f(n)\), \(m(n)\) và chi phí giải mã đều bị chặn bởi đa thức theo \(n\). Nếu \(B\) có thuật toán đa thức, \(A\) cũng có thuật toán đa thức.

## 3. Cấu trúc của một thuật toán dùng quy dẫn

Giả sử cần giải \(A\) và đã có bộ giải cho \(B\). Ta xây dựng:

~~~text
solve_A(x):
    y = reduce_A_to_B(x)
    answer_B = solve_B(y)
    return answer_B
~~~

Mã giả ngắn này dựa trên ba nghĩa vụ:

- Hàm reduce_A_to_B phải luôn tạo một đầu vào hợp lệ của \(B\).
- Kết quả YES/NO của \(y\) phải tương đương với kết quả của \(x\).
- Tổng thời gian của bước biến đổi và lời gọi bộ giải phải nằm trong giới hạn mong muốn.

Nếu quy dẫn tạo đầu ra có kích thước tăng theo hàm mũ của \(n\), một bộ giải \(B\) chạy đa thức theo kích thước đầu ra chưa chắc tạo thuật toán đa thức theo kích thước đầu vào ban đầu. Vì vậy, phải chặn cả thời gian biến đổi lẫn độ lớn của đầu ra.

## 4. Chứng minh quy dẫn cần hai chiều

Với quy dẫn \(A\le_p B\), ta thường chứng minh hai mệnh đề:

**Chiều thuận:**

\[
x\in A\Rightarrow f(x)\in B.
\]

Nếu đầu vào gốc là YES, đầu vào sau biến đổi cũng phải là YES.

**Chiều ngược:**

\[
f(x)\in B\Rightarrow x\in A.
\]

Nếu đầu vào sau biến đổi là YES, đầu vào gốc cũng phải là YES.

Hai chiều kết hợp thành:

\[
x\in A\iff f(x)\in B.
\]

Đối với bài toán có chứng cứ, một cách chứng minh phổ biến là:

- Từ chứng cứ hợp lệ cho \(x\), xây dựng chứng cứ hợp lệ cho \(f(x)\).
- Từ bất kỳ chứng cứ hợp lệ nào cho \(f(x)\), suy ra một chứng cứ hợp lệ cho \(x\).

Chiều ngược thường là phần khó hơn vì cần loại trừ khả năng đầu vào sau biến đổi có một nghiệm “giả” không tương ứng với nghiệm của bài toán ban đầu.

## 5. Ví dụ 1: Independent Set quy dẫn về Vertex Cover

Ta định nghĩa hai bài toán:

**Independent Set**

- Đầu vào: đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\).
- Câu hỏi: có tập \(S\subseteq V\), \(|S|\ge k\), sao cho không có cạnh nào nối hai đỉnh trong \(S\) hay không?

**Vertex Cover**

- Đầu vào: đồ thị vô hướng \(G=(V,E)\) và số nguyên \(t\).
- Câu hỏi: có tập \(C\subseteq V\), \(|C|\le t\), sao cho mỗi cạnh có ít nhất một đầu mút thuộc \(C\) hay không?

Giả sử đầu vào hợp lệ có \(0\le k\le|V|\). Ta biến đổi:

\[
f(G,k)=(G,|V|-k).
\]

Đồ thị giữ nguyên; chỉ thay ngưỡng kích thước.

### 5.1. Bổ đề về phần bù

Với mọi tập \(S\subseteq V\):

\[
\boxed{
S\text{ là Independent Set}
\iff
V\setminus S\text{ là Vertex Cover}.
}
\]

**Chiều thứ nhất.** Giả sử \(S\) là tập độc lập. Không có cạnh nào có cả hai đầu mút trong \(S\). Do đó, với mọi cạnh, ít nhất một đầu mút nằm ngoài \(S\), tức thuộc \(V\setminus S\). Vì vậy \(V\setminus S\) phủ mọi cạnh và là vertex cover.

**Chiều thứ hai.** Giả sử \(V\setminus S\) là vertex cover. Nếu có cạnh nối hai đỉnh đều thuộc \(S\), cạnh đó không có đầu mút nào trong \(V\setminus S\), trái với việc \(V\setminus S\) phủ mọi cạnh. Vì vậy không có cạnh nào nối hai đỉnh trong \(S\), nên \(S\) là independent set.

### 5.2. Bảo toàn ngưỡng

Ta có:

\[
|S|\ge k
\]

khi và chỉ khi:

\[
|V\setminus S|=|V|-|S|\le|V|-k.
\]

Kết hợp với bổ đề:

\[
\begin{aligned}
&(G,k)\text{ là YES của Independent Set}\\
\iff{}&(G,|V|-k)\text{ là YES của Vertex Cover}.
\end{aligned}
\]

Do đó:

\[
\boxed{\text{Independent Set}\le_p\text{Vertex Cover}.}
\]

### 5.3. Chi phí biến đổi

Ta chỉ cần lấy số đỉnh và thay giá trị ngưỡng \(k\) bằng \(|V|-k\). Phép trừ trên số nguyên cần thời gian đa thức theo độ dài bit của các số. Nếu đầu ra tham chiếu cùng biểu diễn đồ thị, phần biến đổi ngoài phép trừ rất nhỏ; nếu phải sao chép đồ thị, chi phí là \(O(|V|+|E|)\) với danh sách kề. Trong cả hai cách, kích thước đầu ra và thời gian biến đổi đều đa thức theo kích thước đầu vào.

Nếu cần tạo bản sao đồ thị thay vì truyền tham chiếu, chi phí sao chép là \(O(|V|+|E|)\) với danh sách kề hoặc theo kích thước biểu diễn đang dùng. Trong cả hai cách, kích thước đầu ra chỉ tăng đa thức.

## 6. Ví dụ số cho Independent Set và Vertex Cover

Xét đồ thị có:

\[
V=\{a,b,c,d\}
\]

và:

\[
E=\{\{a,b\},\{b,c\},\{c,d\}\}.
\]

Tập:

\[
S=\{a,c\}
\]

là independent set kích thước 2 vì không có cạnh nối \(a\) với \(c\).

Phần bù:

\[
C=V\setminus S=\{b,d\}
\]

là vertex cover kích thước 2:

- Cạnh \(\{a,b\}\) được phủ bởi \(b\).
- Cạnh \(\{b,c\}\) được phủ bởi \(b\).
- Cạnh \(\{c,d\}\) được phủ bởi \(d\).

Với \(k=2\), quy dẫn tạo ngưỡng:

\[
t=|V|-k=4-2=2.
\]

Hai câu trả lời cùng là YES. Nếu một thuật toán giải Vertex Cover trả lời YES cho \((G,2)\), ta có thể kết luận Independent Set trả lời YES cho \((G,2)\).

## 7. Ví dụ 2: 3SAT quy dẫn về Independent Set

Ví dụ này minh họa quy dẫn tạo ra một đồ thị mới có cấu trúc từ công thức logic.

Cho công thức 3-CNF:

\[
\varphi=C_1\land C_2\land\cdots\land C_m,
\]

trong đó mỗi mệnh đề \(C_i\) là phép OR của đúng ba lần xuất hiện literal. Literal là biến \(x\) hoặc phủ định \(\neg x\).

Ta muốn quyết định công thức có thỏa mãn được hay không.

### 7.1. Xây dựng đồ thị

Với mỗi lần xuất hiện literal trong mỗi mệnh đề, tạo một đỉnh. Vì có \(m\) mệnh đề, mỗi mệnh đề có ba literal, đồ thị có \(3m\) đỉnh.

Thêm cạnh theo hai quy tắc:

1. Nối ba đỉnh thuộc cùng một mệnh đề thành một clique, để một independent set không thể chọn hơn một literal từ cùng mệnh đề.
2. Nối hai đỉnh nếu chúng biểu diễn hai literal đối nhau, chẳng hạn \(x\) và \(\neg x\), để independent set không thể chọn hai literal mâu thuẫn.

Đặt ngưỡng:

\[
k=m.
\]

Quy dẫn tạo đầu vào \((G,m)\) của Independent Set.

### 7.2. Nếu công thức thỏa mãn thì đồ thị có independent set kích thước m

Giả sử có một phép gán làm mọi mệnh đề đều đúng. Trong mỗi mệnh đề, chọn một literal có giá trị TRUE.

Ta chọn đúng một đỉnh cho mỗi mệnh đề, tổng cộng \(m\) đỉnh.

- Không có hai đỉnh được chọn thuộc cùng mệnh đề vì chỉ chọn một đỉnh mỗi mệnh đề.
- Không có hai literal được chọn đối nhau vì một phép gán không thể làm cả \(x\) và \(\neg x\) cùng TRUE.

Vì vậy không có cạnh nào nối hai đỉnh được chọn. Chúng tạo thành independent set kích thước \(m\).

### 7.3. Nếu đồ thị có independent set kích thước m thì công thức thỏa mãn

Giả sử đồ thị có independent set \(S\) với \(|S|\ge m\).

Trong mỗi mệnh đề, ba đỉnh tạo thành clique nên \(S\) chọn nhiều nhất một đỉnh từ mệnh đề đó. Có \(m\) mệnh đề, nên:

\[
|S|\le m.
\]

Kết hợp với \(|S|\ge m\), suy ra \(|S|=m\) và \(S\) chọn đúng một literal từ mỗi mệnh đề.

Các đỉnh trong independent set không có cạnh nối giữa các literal đối nhau. Vì vậy các literal được chọn không mâu thuẫn. Ta có thể gán các biến sao cho mọi literal được chọn đều TRUE; những biến chưa được quy định có thể gán tùy ý.

Mỗi mệnh đề có một literal được chọn và literal đó TRUE, nên mọi mệnh đề đều TRUE. Do đó công thức thỏa mãn.

Ta đã chứng minh:

\[
\boxed{
\varphi\in3SAT
\iff
(G,m)\in IndependentSet.
}
\]

### 7.4. Thời gian xây dựng

Có \(3m\) đỉnh. Mỗi mệnh đề tạo ba cạnh nội bộ. Các cạnh nối literal đối nhau có thể được tạo bằng cách lập chỉ mục theo biến và dấu của literal; số cặp xuất hiện không vượt bình phương số lần xuất hiện, nên vẫn là đa thức theo kích thước công thức.

Vì đồ thị được xây trong thời gian đa thức và điều kiện YES được bảo toàn:

\[
3SAT\le_p IndependentSet.
\]

## 8. Vì sao hướng quy dẫn quyết định kết luận độ khó?

Giả sử:

\[
A\le_p B.
\]

Ta có thể giải \(A\) bằng cách:

1. Biến đổi đầu vào \(x\) thành \(f(x)\).
2. Giải \(B\) trên \(f(x)\).
3. Trả kết quả của \(B\).

Do đó, nếu \(B\) có thuật toán đa thức thì \(A\) cũng có thuật toán đa thức:

\[
B\in P\Rightarrow A\in P.
\]

Lấy phản đảo theo logic:

\[
A\notin P\Rightarrow B\notin P,
\]

nếu dùng phát biểu dưới dạng giả định rằng \(A\) không có thuật toán đa thức.

Trong lý thuyết độ phức tạp, kết luận phổ biến hơn là:

\[
A\text{ NP-hard và }A\le_p B
\Rightarrow B\text{ NP-hard}.
\]

Nếu \(B\) còn thuộc NP, ta kết luận \(B\) là NP-complete.

Không thể đảo quy dẫn tùy ý. Từ \(A\le_p B\) và \(B\) NP-hard không suy ra \(A\) NP-hard. Hướng đúng để chứng minh \(B\) khó là bắt đầu từ một bài toán \(A\) đã biết khó và quy dẫn \(A\) sang \(B\).

## 9. Chuỗi quy dẫn

Quy dẫn có tính bắc cầu:

\[
A\le_p B,\qquad B\le_p C
\]

suy ra:

\[
A\le_p C.
\]

Ta có thể ghép hai phép biến đổi:

\[
f:A\to B,\qquad g:B\to C.
\]

Hàm hợp:

\[
h(x)=g(f(x))
\]

là phép quy dẫn từ \(A\) sang \(C\).

Nếu \(f\) và \(g\) đều tính được trong thời gian đa thức và kích thước trung gian tăng đa thức, phép hợp vẫn tính được trong thời gian đa thức.

Chuỗi quy dẫn cho phép dùng một số bài toán chuẩn làm mốc để chứng minh độ khó cho nhiều bài toán khác.

## 10. Many-one reduction và Turing reduction

Không phải mọi quy dẫn đều có cùng quyền truy vấn bài toán đích.

**Many-one reduction (Karp reduction):**

- Tính một đầu vào \(f(x)\) duy nhất.
- Gọi bộ giải \(B\) một lần.
- Kết quả YES/NO của \(B\) trực tiếp cho đáp án \(A\).

**Turing reduction (Cook reduction):**

- Thuật toán giải \(A\) được phép gọi một oracle giải \(B\) nhiều lần.
- Các truy vấn sau có thể phụ thuộc câu trả lời trước.
- Số truy vấn và công việc ngoài oracle phải bị chặn theo mô hình quy dẫn.

Many-one reduction là một trường hợp đặc biệt của Turing reduction. Khi nói \(A\le_p B\) trong bài học này, ta đang dùng quy dẫn many-one đa thức, trừ khi ghi rõ loại khác.

Turing reduction linh hoạt hơn, nhưng nhiều chứng minh NP-hardness cơ bản thường dùng many-one reduction vì phép biến đổi một lần dễ kiểm tra và dễ truyền độ khó.

## 11. Quy dẫn giữa bài toán quyết định và bài toán tối ưu

Một bài toán tối ưu yêu cầu tìm nghiệm tốt nhất, chẳng hạn vertex cover nhỏ nhất. Bài toán quyết định tương ứng hỏi có nghiệm với giá trị không vượt ngưỡng \(k\) hay không.

Ví dụ:

- Tối ưu: tìm vertex cover có kích thước nhỏ nhất.
- Quyết định: có vertex cover kích thước không quá \(k\) hay không?

Nếu có thuật toán tối ưu chính xác, ta có thể trả lời bài toán quyết định bằng cách chạy thuật toán tối ưu rồi so sánh giá trị với \(k\).

Chiều ngược có thể cần nhiều truy vấn quyết định. Ví dụ, nếu biết cận trên và cận dưới của giá trị tối ưu, ta có thể tìm ngưỡng nhỏ nhất còn trả lời YES bằng tìm kiếm nhị phân, sau đó cần thêm kỹ thuật dựng nghiệm nếu muốn xuất tập đỉnh cụ thể.

Khi quy dẫn bài toán tối ưu, cần chỉ rõ:

- Giá trị mục tiêu được biến đổi thế nào.
- Nghiệm của bài toán đích có thể chuyển ngược thành nghiệm của bài toán gốc không.
- Giá trị tối ưu có được bảo toàn hay chỉ có quan hệ bất đẳng thức.
- Tỷ lệ xấp xỉ có được bảo toàn không.

Một quy dẫn quyết định bảo toàn YES/NO không tự động bảo toàn chất lượng nghiệm xấp xỉ.

## 12. Quy dẫn bảo toàn nghiệm và quy dẫn bảo toàn xấp xỉ

Với bài toán quyết định, điều kiện chính là:

\[
x\in A\iff f(x)\in B.
\]

Với bài toán tìm nghiệm, ta thường cần thêm một hàm chuyển nghiệm \(g\):

\[
y\text{ là nghiệm của }f(x)
\Rightarrow g(y)\text{ là nghiệm của }x.
\]

Với bài toán xấp xỉ, cần quan hệ định lượng giữa giá trị nghiệm:

\[
\operatorname{value}_A(g(y))
\quad\text{và}\quad
\operatorname{value}_B(y).
\]

Một phép biến đổi chỉ giữ việc tồn tại nghiệm có thể làm thay đổi mạnh tỷ lệ xấp xỉ. Vì vậy, khi nghiên cứu độ khó xấp xỉ, cần dùng loại quy dẫn có tính chất bảo toàn xấp xỉ phù hợp, không chỉ dùng many-one reduction cho phiên bản quyết định.

## 13. Quy dẫn và lớp P, NP

Lớp \(P\) gồm các bài toán quyết định giải được bằng thuật toán xác định trong thời gian đa thức theo kích thước đầu vào.

Lớp \(NP\) gồm các bài toán quyết định mà với trường hợp YES, tồn tại chứng cứ có thể kiểm tra trong thời gian đa thức. Tương đương, chúng có thể được giải bởi máy không tất định trong thời gian đa thức.

Một bài toán \(B\) là NP-hard nếu mọi bài toán trong NP đều quy dẫn đa thức về \(B\). Bài toán \(B\) là NP-complete nếu vừa NP-hard vừa thuộc NP.

Để chứng minh một bài toán \(B\) NP-complete, quy trình chuẩn:

1. Chọn bài toán \(A\) đã biết là NP-complete.
2. Xây dựng quy dẫn đa thức \(A\le_p B\).
3. Chứng minh phép biến đổi bảo toàn YES/NO.
4. Chứng minh thời gian và kích thước đầu ra là đa thức.
5. Chứng minh \(B\in NP\), thường bằng cách mô tả chứng cứ và bộ kiểm tra đa thức.

Việc chứng minh \(A\le_p B\) với \(A\) NP-complete cho ta \(B\) NP-hard. Bước chứng minh \(B\in NP\) là cần thiết để kết luận NP-complete.

## 14. Chứng cứ và bộ kiểm tra trong quy dẫn

Một cách tổ chức chứng minh là theo dõi chứng cứ:

- Nếu \(x\) là YES của \(A\), chứng cứ \(w\) cho \(x\) có thể được biến thành chứng cứ \(w'\) cho \(f(x)\) của \(B\).
- Nếu \(f(x)\) có chứng cứ \(w'\) hợp lệ, phải suy ra một chứng cứ hợp lệ cho \(x\).

Ví dụ Independent Set:

- Chứng cứ cho \((G,k)\) là tập \(S\) gồm ít nhất \(k\) đỉnh, không có cạnh nội bộ.
- Chứng cứ tương ứng cho Vertex Cover là \(C=V\setminus S\).
- Bộ kiểm tra có thể kiểm tra kích thước tập và duyệt cạnh để xác minh tính chất trong thời gian đa thức.

Việc chuyển chứng cứ rõ ràng giúp kiểm tra cả tính đúng đắn lẫn kích thước biểu diễn.

## 15. Quy dẫn không được làm đầu ra phình quá mức

Một hàm biến đổi có thể đúng về logic nhưng không phải quy dẫn đa thức nếu tạo ra đầu vào quá lớn.

Ví dụ, nếu đầu vào \(x\) có độ dài \(n\) nhưng phép biến đổi tạo một chuỗi dài \(2^n\), thì chỉ riêng việc ghi chuỗi đó đã tốn thời gian mũ.

Để xác nhận quy dẫn đa thức, cần chứng minh:

\[
T_f(n)\le n^{O(1)}
\]

và:

\[
|f(x)|\le n^{O(1)}.
\]

Trong thực tế, kích thước đầu ra thường được chặn bằng số đỉnh, số cạnh, số biến, số mệnh đề hoặc số ràng buộc được tạo ra.

Không được chỉ nói “có thể xây dựng đồ thị” mà bỏ qua số đỉnh/cạnh và thời gian tạo chúng.

## 16. Quy dẫn và cận dưới thuật toán

Giả sử \(A\le_p B\) và ta biết \(A\) cần ít nhất \(L(n)\) thời gian trong một mô hình tính toán phù hợp. Một thuật toán cho \(B\) có thể được dùng để giải \(A\), cộng với chi phí quy dẫn. Vì thế, cận dưới của \(A\) có thể truyền sang \(B\), với điều kiện kiểm soát kích thước biến đổi và chi phí chuyển đổi.

Nếu có thuật toán \(B\) chạy trong thời gian \(T_B(m)\), wrapper cho \(A\) chạy trong:

\[
T_A(n)=T_f(n)+T_B(m(n))+T_g(n).
\]

Nếu \(T_f,T_g\) là đa thức thấp và \(m(n)\) có quan hệ được kiểm soát với \(n\), một cận dưới mạnh cho \(A\) có thể loại trừ các thuật toán quá nhanh cho \(B\).

Tuy nhiên, không thể truyền nguyên xi một cận số học giữa hai bài toán nếu phép biến đổi làm thay đổi kích thước quá lớn. Cần thay \(m(n)\) vào biểu thức chi phí của bộ giải \(B\) và so sánh với cận của \(A\).

## 17. Quy dẫn và tính hiệu quả thực tế

Một quy dẫn đa thức chỉ bảo đảm mức tăng kích thước là đa thức. Nó không bảo đảm thuật toán thu được hữu ích trong thực tế.

Ví dụ:

- Phép biến đổi có thể tạo đồ thị với số đỉnh rất lớn.
- Hệ số đa thức có thể lớn.
- Bộ giải bài toán đích có thể có hằng số thời gian cao.
- Cấu trúc đầu ra có thể gây áp lực bộ nhớ hoặc I/O.
- Việc giải mã nghiệm có thể tốn đáng kể.

Do đó, có hai câu hỏi riêng:

1. **Câu hỏi độ phức tạp:** phép quy dẫn có chạy đa thức và bảo toàn đáp án không?
2. **Câu hỏi kỹ thuật:** kích thước và hằng số có cho phép dùng cách chuyển đổi trong ứng dụng không?

Một quy dẫn có thể rất quan trọng về lý thuyết dù không phải là cách giải thực tế nhanh nhất.

## 18. Các loại quy dẫn khác

Ngoài many-one reduction, còn có một số dạng:

- **Turing reduction:** dùng oracle của bài toán đích nhiều lần, có thể thích nghi.
- **Log-space reduction:** hàm biến đổi được tính với bộ nhớ làm việc \(O(\log n)\), trong khi vẫn có thể ghi đầu ra theo luồng.
- **Parsimonious reduction:** bảo toàn chính xác số lượng nghiệm, không chỉ bảo toàn tồn tại nghiệm.
- **Approximation-preserving reduction:** giữ quan hệ chất lượng nghiệm xấp xỉ theo một định nghĩa cụ thể.

Mỗi loại phù hợp với một mục tiêu. Khi chứng minh độ khó, cần nêu rõ loại quy dẫn vì các kết luận được phép suy ra có thể khác nhau.

## 19. Những lỗi thường gặp khi xây dựng quy dẫn

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Quy dẫn ngược chiều | Không truyền được độ khó theo hướng mong muốn | Bắt đầu từ bài toán đã biết khó và chuyển sang bài toán cần chứng minh khó |
| Chỉ chứng minh chiều YES | Có thể tạo YES giả ở bài toán đích | Chứng minh cả hai chiều tương đương |
| Chỉ mô tả ý tưởng biến đổi | Chưa chứng minh hàm tính được đa thức | Đếm số đỉnh, cạnh, biến, ràng buộc và thời gian tạo |
| Đầu ra có kích thước mũ | Quy dẫn không còn đa thức | Chặn kích thước mã hóa đầu ra |
| Không bảo đảm đầu ra hợp lệ | Bộ giải bài toán đích có thể không áp dụng | Chứng minh mọi đầu vào gốc tạo đầu vào đích hợp lệ |
| Nhầm NP-hard với NP-complete | Thiếu điều kiện thuộc NP | Chứng minh thêm bộ kiểm tra chứng cứ đa thức |
| Cho rằng \(A\le_p B\) và \(B\) khó suy ra \(A\) khó | Chiều suy luận bị đảo | Muốn chứng minh \(B\) khó, cần quy dẫn \(A\) đã khó sang \(B\) |
| Dùng quy dẫn quyết định cho kết luận xấp xỉ | Có thể không giữ tỷ lệ nghiệm | Dùng quy dẫn bảo toàn xấp xỉ |
| Bỏ chi phí giải mã nghiệm | Wrapper có thể không đạt cận đã tuyên bố | Tính cả biến đổi đầu vào, bộ giải và chuyển nghiệm |
| Không nêu mô hình mã hóa | Kích thước đầu vào không rõ | Dùng kích thước bit hoặc một mô hình mã hóa chuẩn được nêu rõ |

## 20. Quy trình chứng minh một quy dẫn

Khi cần chứng minh \(A\le_p B\), hãy làm theo thứ tự:

1. **Nêu hai bài toán.** Ghi rõ đầu vào và điều kiện YES của \(A\) và \(B\).
2. **Xác định hướng.** Viết \(A\le_p B\) trước khi thiết kế phép biến đổi.
3. **Định nghĩa hàm \(f\).** Mô tả chính xác cách tạo đầu vào \(B\) từ đầu vào \(A\).
4. **Kiểm tra tính hợp lệ.** Chứng minh \(f(x)\) luôn là một trường hợp hợp lệ của \(B\).
5. **Chứng minh chiều thuận.** Từ nghiệm/YES của \(A\), tạo nghiệm/YES của \(B\).
6. **Chứng minh chiều ngược.** Từ nghiệm/YES của \(B\), suy ra nghiệm/YES của \(A\).
7. **Chặn kích thước.** Tính số đối tượng được tạo và độ dài mã hóa.
8. **Chặn thời gian.** Chứng minh tính \(f(x)\) trong thời gian đa thức.
9. **Phân tích wrapper.** Cộng chi phí biến đổi, gọi bộ giải và chuyển kết quả.
10. **Rút ra kết luận.** Chỉ truyền khả năng giải hoặc độ khó theo đúng chiều.
11. **Kiểm tra loại quy dẫn.** Many-one, Turing, log-space hay approximation-preserving.
12. **Nêu giới hạn.** Phân biệt kết luận lý thuyết với hiệu quả triển khai thực tế.

## 21. Bài tập tự kiểm tra

### Bài 1

Nếu \(A\le_p B\) và \(B\in P\), có thể kết luận gì?

**Đáp án:** \(A\in P\), vì có thể biến đổi đầu vào của \(A\) trong thời gian đa thức rồi giải đầu vào tương ứng của \(B\).

### Bài 2

Muốn chứng minh \(B\) NP-hard từ một bài toán \(A\) đã biết NP-complete, cần quy dẫn theo hướng nào?

**Đáp án:** Cần chứng minh \(A\le_p B\).

### Bài 3

Trong phép quy dẫn Independent Set sang Vertex Cover, ngưỡng mới là bao nhiêu nếu đồ thị có \(N\) đỉnh và ngưỡng Independent Set là \(k\)?

**Đáp án:** \(N-k\), vì phần bù của tập độc lập kích thước ít nhất \(k\) là vertex cover kích thước không quá \(N-k\).

### Bài 4

Vì sao cần chứng minh cả hai chiều \(x\in A\Rightarrow f(x)\in B\) và \(f(x)\in B\Rightarrow x\in A\)?

**Đáp án:** Để bảo đảm câu trả lời YES/NO được giữ nguyên. Thiếu một chiều có thể tạo trường hợp YES giả hoặc bỏ sót nghiệm.

### Bài 5

Một phép biến đổi tạo đầu ra dài \(2^n\) dù tính toán công thức đầu ra chỉ mất ít bước. Nó có phải quy dẫn đa thức không?

**Đáp án:** Không. Ghi toàn bộ đầu ra đã cần thời gian ít nhất theo độ dài \(2^n\), nên phép biến đổi không chạy trong thời gian đa thức theo \(n\).

### Bài 6

Nếu \(A\le_p B\) và \(A\) NP-hard, kết luận nào đúng?

**Đáp án:** \(B\) NP-hard. Nếu \(B\) còn thuộc NP thì \(B\) NP-complete.

### Bài 7

Quy dẫn many-one và Turing reduction khác nhau thế nào?

**Đáp án:** Many-one biến mỗi đầu vào thành một đầu vào duy nhất của bài toán đích và gọi bộ giải một lần. Turing reduction có thể gọi oracle nhiều lần, các truy vấn sau có thể phụ thuộc kết quả trước.

## 22. Kết luận

Quy dẫn là phép chuyển đổi đầu vào của một bài toán thành đầu vào của bài toán khác sao cho câu trả lời được bảo toàn. Với quy dẫn many-one đa thức \(A\le_p B\), ta có một hàm \(f\) tính được trong thời gian đa thức và thỏa:

\[
x\in A\iff f(x)\in B.
\]

Nhờ đó, thuật toán giải \(B\) tạo thành một thuật toán giải \(A\) bằng cách biến đổi, gọi bộ giải và chuyển kết quả. Chiều quy dẫn quyết định cách truyền độ khó: để chứng minh \(B\) khó, hãy quy dẫn một bài toán \(A\) đã biết khó sang \(B\). Các ví dụ Independent Set sang Vertex Cover và 3SAT sang Independent Set minh họa cách bảo toàn nghiệm bằng cấu trúc tập đỉnh, phần bù và đồ thị xung đột.

Một chứng minh hoàn chỉnh phải có định nghĩa phép biến đổi, hai chiều tương đương, cận thời gian và kích thước đầu ra, cùng phân tích chi phí của wrapper. Cũng cần phân biệt many-one với Turing reduction và quy dẫn quyết định với quy dẫn bảo toàn xấp xỉ. Những điều kiện này giúp dùng quy dẫn đúng để xây dựng thuật toán, chứng minh cận dưới và phân loại độ khó.
