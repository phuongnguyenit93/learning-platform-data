# Độ phức tạp nhạy theo chứng chỉ hoặc mức khó của từng trường hợp

*Chương: Tham số và dữ liệu*

Hai đầu vào có cùng kích thước vẫn có thể khác nhau rất nhiều về độ khó. Một đầu vào có thể có chứng cứ ngắn, cấu trúc dễ nhận ra hoặc nhanh chóng dẫn đến kết luận; đầu vào khác có thể buộc thuật toán kiểm tra nhiều khả năng trước khi biết đáp án. Phân tích chỉ theo kích thước \(n\) thường gom tất cả các trường hợp vào một cận worst-case và bỏ qua khác biệt đó.

**Độ phức tạp nhạy theo chứng chỉ hoặc theo từng trường hợp** đưa thêm thông tin về đầu vào vào mô hình. Thông tin đó có thể là độ dài chứng cứ, số bước cần để xác minh, một tham số cấu trúc, số nhánh tìm kiếm hoặc khoảng cách của trường hợp hiện tại đến một trường hợp đơn giản. Thay vì chỉ viết \(T(n)\), ta có thể viết:

\[
T(x)=T(n,c(x),k(x),\ldots),
\]

trong đó \(c(x)\), \(k(x)\) là các đại lượng mô tả trường hợp cụ thể.

Một chứng chỉ (certificate hoặc witness) là dữ liệu phụ mà một bộ kiểm tra có thể dùng để xác minh một khẳng định về đầu vào. Ví dụ, với bài toán SAT, một phép gán biến làm công thức đúng là chứng chỉ YES. Với bài toán đường đi, danh sách đỉnh trên một đường đi là chứng chỉ cho việc tồn tại đường đi. Chứng chỉ ngắn có thể giúp xác minh nhanh, nhưng không tự động cho ta cách tìm chứng chỉ nhanh; đây là khác biệt quan trọng giữa **xác minh** và **tìm kiếm**.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Các tham số theo từng trường hợp giúp giải thích vì sao cùng một thuật toán có thể xử lý nhanh một số đầu vào nhưng chậm trên những đầu vào khác.

## 1. Vì sao cần mô tả độ khó của từng trường hợp?

Phân tích worst-case thường xét:

\[
T_{\mathrm{worst}}(n)
=\max_{|x|=n}T(x).
\]

Đây là bảo đảm quan trọng, nhưng nó không mô tả chi phí của từng đầu vào cụ thể.

Ví dụ:

- Tìm kiếm tuyến tính có thể dừng ngay ở phần tử đầu tiên, nhưng phải quét cả mảng nếu phần tử cần tìm nằm cuối hoặc không tồn tại.
- Một công thức SAT có thể được xác minh nhanh nếu được đưa sẵn phép gán thỏa mãn; công thức khác có thể khiến việc tìm phép gán khó.
- Một đồ thị có thể có đường đi rất ngắn giữa hai đỉnh, trong khi đồ thị khác buộc thuật toán khám phá gần như toàn bộ cấu trúc.
- Một bài toán tối ưu có thể có nghiệm hiển nhiên đạt cận dưới, trong khi trường hợp khác cần tìm kiếm nhiều phương án.

Ta muốn một mô hình cho biết chi phí phụ thuộc vào đặc điểm nào của đầu vào. Mô hình đó hữu ích khi:

1. Các trường hợp cùng kích thước có cấu trúc khác nhau.
2. Có một chứng cứ hoặc lời giải ngắn có thể kiểm tra.
3. Một tham số nhỏ chi phối số nhánh hoặc kích thước phần khó.
4. Hệ thống cần dự đoán latency theo từng yêu cầu thay vì chỉ biết worst-case.
5. Muốn so sánh thuật toán trên các lớp đầu vào có cấu trúc.

## 2. Chứng chỉ và bộ kiểm tra

Với một bài toán quyết định \(L\), một bộ kiểm tra chứng chỉ là thuật toán \(V\) nhận đầu vào \(x\) và một chuỗi phụ \(w\), rồi trả YES hoặc NO:

\[
V(x,w)\in\{\mathrm{YES},\mathrm{NO}\}.
\]

Đối với trường hợp YES, chứng chỉ phải thỏa:

\[
x\in L
\iff
\exists w:\ V(x,w)=\mathrm{YES}.
\]

Ta thường yêu cầu:

- Độ dài chứng chỉ \(|w|\) bị chặn bởi một đa thức theo \(|x|\).
- Bộ kiểm tra \(V\) chạy trong thời gian đa thức theo tổng kích thước \(|x|+|w|\).

Định nghĩa này là nền tảng của lớp NP. Chứng chỉ không cần là lời giải duy nhất; chỉ cần tồn tại ít nhất một chứng chỉ hợp lệ cho đầu vào YES.

Với đầu vào NO, điều kiện trên yêu cầu không có chứng chỉ nào khiến bộ kiểm tra chấp nhận. Không phải bài toán nào cũng có một chứng chỉ NO ngắn với bộ kiểm tra đa thức tương ứng. Nếu cả YES và NO đều có chứng cứ ngắn, cấu trúc bài toán có thể có tính chất mạnh hơn.

## 3. Độ dài chứng chỉ như một tham số

Gọi \(c(x)\) là độ dài của một chứng chỉ hợp lệ ngắn nhất cho đầu vào YES \(x\):

\[
c(x)=\min\{|w|:V(x,w)=\mathrm{YES}\}.
\]

Nếu chứng chỉ được biểu diễn bằng bit, \(c(x)\) đo số bit cần để mã hóa chứng cứ. Nếu dùng một mô hình khác, cần nêu đơn vị và cách mã hóa.

Một bộ kiểm tra có thể có thời gian:

\[
T_V(x,w)=O(|x|+|w|).
\]

Khi dùng chứng chỉ ngắn nhất:

\[
T_V(x,w)=O(n+c(x)),
\]

với \(n=|x|\), trong mô hình mà việc đọc đầu vào và chứng chỉ có chi phí tuyến tính.

Đây là cận cho **xác minh sau khi đã có chứng chỉ**. Nó không phải cận cho việc tìm chứng chỉ. Nếu chứng chỉ chỉ có thể tìm bằng cách thử một số mũ khả năng, thời gian tìm vẫn có thể rất lớn dù \(c(x)\) nhỏ.

Ngoài độ dài, có thể dùng các tham số khác:

- Số bước xác minh cần thiết trên đầu vào cụ thể.
- Kích thước của một tập con làm chứng cứ.
- Số mâu thuẫn hoặc số ràng buộc chưa thỏa.
- Kích thước cấu trúc con cần khám phá.
- Số nhánh còn lại sau các quy tắc suy luận.

Tham số phải được định nghĩa chính xác và gắn với một cận đã chứng minh.

## 4. Chứng chỉ YES và chứng chỉ NO

Một chứng chỉ YES chứng minh rằng đầu vào thuộc bài toán:

\[
x\in L.
\]

Một chứng chỉ NO, nếu tồn tại theo mô hình tương ứng, chứng minh:

\[
x\notin L.
\]

Hai loại chứng chỉ có thể có độ dài và chi phí xác minh khác nhau.

Ví dụ:

- Với bài toán có đường đi từ \(s\) đến \(t\), một đường đi là chứng chỉ YES.
- Với đồ thị không có đường đi từ \(s\) đến \(t\), tập các đỉnh reachable từ \(s\) có thể làm chứng cứ NO: chứa \(s\), không chứa \(t\), và không có cạnh đi từ tập đó ra ngoài.
- Với SAT, phép gán thỏa mãn là chứng chỉ YES. Một chứng minh rằng công thức không thỏa mãn có thể dài hơn nhiều; không có yêu cầu chung rằng mọi công thức UNSAT đều có chứng minh ngắn trong một hệ chứng minh cố định.

Khi nói “chứng chỉ ngắn”, phải nêu rõ đang nói về YES, NO hay cả hai. Không được suy ra rằng chứng chỉ ngắn của một phía tự động tồn tại cho phía còn lại.

## 5. Ví dụ: chứng chỉ cho bài toán SAT

Cho công thức Boolean \(\varphi\) có \(n\) biến và \(m\) mệnh đề. Bài toán SAT hỏi có phép gán giá trị TRUE/FALSE cho các biến làm \(\varphi\) đúng hay không.

Một chứng chỉ YES là phép gán:

\[
w=(b_1,b_2,\ldots,b_n),\qquad b_i\in\{0,1\}.
\]

Độ dài chứng chỉ là \(n\) bit. Bộ kiểm tra thay các giá trị vào từng literal và kiểm tra mọi mệnh đề. Với biểu diễn 3-CNF có \(m\) mệnh đề, thời gian xác minh là:

\[
O(n+m)
\]

hoặc \(O(m)\) nếu phép gán được truy cập trực tiếp và chi phí khởi tạo đã được tính riêng.

Vì vậy, nếu ai đó cung cấp phép gán thỏa mãn, ta có thể xác minh trong thời gian đa thức.

Nhưng điều đó không chứng minh rằng ta có thể tìm phép gán trong thời gian đa thức cho mọi công thức. Tìm kiếm có thể phải xem xét đến \(2^n\) phép gán trong cách vét cạn. Chứng chỉ ngắn giải thích vì sao SAT thuộc NP; nó không giải quyết câu hỏi \(P\) có bằng \(NP\) hay không.

## 6. Ví dụ: chứng chỉ cho đường đi trong đồ thị

Cho đồ thị có hướng \(G=(V,E)\) và hai đỉnh \(s,t\). Bài toán Reachability hỏi có đường đi từ \(s\) đến \(t\) hay không.

Nếu câu trả lời là YES, một chứng chỉ có thể là dãy:

\[
w=(v_0,v_1,\ldots,v_r)
\]

với:

\[
v_0=s,\qquad v_r=t,
\]

và mỗi cặp liên tiếp có cạnh:

\[
(v_{i-1},v_i)\in E.
\]

Nếu có đường đi, luôn tồn tại đường đi đơn không lặp đỉnh, nên có thể chọn \(r\le |V|-1\). Chứng chỉ gồm tối đa \(|V|\) đỉnh; mỗi đỉnh cần \(O(\log |V|)\) bit để mã hóa, do đó độ dài bit là:

\[
O(|V|\log |V|).
\]

Bộ kiểm tra xác minh đỉnh đầu/cuối và sự tồn tại của từng cạnh. Với cấu trúc tra cứu cạnh phù hợp, thời gian kiểm tra là đa thức, chẳng hạn \(O(|V|+|E|)\) nếu cần xây hoặc tra cứu biểu diễn.

Nếu không có đường đi, ta có thể dùng tập \(R\) gồm mọi đỉnh reachable từ \(s\). Chứng cứ NO phải thỏa:

1. \(s\in R\).
2. \(t\notin R\).
3. Không có cạnh \((u,v)\in E\) với \(u\in R\), \(v\notin R\).

Điều kiện thứ ba bảo đảm không thể đi từ vùng reachable sang một đỉnh bên ngoài. Bộ kiểm tra có thể kiểm tra các điều kiện này trong thời gian đa thức.

Ví dụ này cho thấy một số bài toán có chứng cứ ngắn cho cả YES và NO, nhưng phải chứng minh riêng tính đúng đắn của từng loại.

## 7. Certificate complexity của hàm Boolean

Trong lý thuyết độ phức tạp truy vấn, **certificate complexity** có một định nghĩa cụ thể cho hàm Boolean:

\[
f:\{0,1\}^n\to\{0,1\}.
\]

Với đầu vào \(x\), một chứng chỉ là một tập vị trí \(S\subseteq\{1,\ldots,n\}\) sao cho mọi đầu vào \(y\) trùng với \(x\) trên các vị trí trong \(S\) đều có cùng giá trị hàm:

\[
\forall y,\quad
\left(y_i=x_i\ \forall i\in S\right)
\Rightarrow f(y)=f(x).
\]

Certificate complexity tại \(x\) là kích thước nhỏ nhất của tập vị trí như vậy:

\[
\boxed{
C(f,x)=\min\{|S|:S\text{ chứng minh giá trị }f(x)\}.
}
\]

Certificate complexity worst-case của hàm:

\[
C(f)=\max_{x\in\{0,1\}^n}C(f,x).
\]

Đây là khái niệm khác với độ dài witness trong định nghĩa NP. Ở đây chứng chỉ là một tập bit đầu vào đã biết đủ để xác định giá trị hàm, không phải một chuỗi phụ tùy ý.

## 8. Ví dụ certificate complexity: hàm OR

Xét:

\[
OR(x_1,\ldots,x_n)=x_1\lor\cdots\lor x_n.
\]

Nếu \(OR(x)=1\), chỉ cần chỉ ra một vị trí \(i\) có \(x_i=1\). Khi đã biết bit đó bằng 1, mọi cách gán các bit còn lại đều cho OR bằng 1. Do đó:

\[
C(OR,x)=1
\]

cho mọi đầu vào có ít nhất một bit 1.

Nếu \(OR(x)=0\), tất cả bit đều bằng 0. Để chứng minh giá trị 0, phải cố định cả \(n\) vị trí; nếu bỏ một vị trí, có thể đổi bit đó thành 1 và làm OR đổi giá trị. Vì vậy:

\[
C(OR,0^n)=n.
\]

Kết luận:

\[
C(OR)=n.
\]

Đây là ví dụ rõ ràng về độ khó phụ thuộc đầu vào: chứng chỉ cho trường hợp YES có kích thước 1, trong khi chứng chỉ cho trường hợp NO cần \(n\) bit.

## 9. Ví dụ certificate complexity: hàm AND

Với:

\[
AND(x_1,\ldots,x_n)=x_1\land\cdots\land x_n,
\]

đầu vào có giá trị 0 chỉ cần một bit 0 để chứng minh kết quả:

\[
C(AND,x)=1
\]

khi \(AND(x)=0\).

Đối với đầu vào \(1^n\), phải xác định tất cả \(n\) bit đều bằng 1 mới chứng minh được AND bằng 1:

\[
C(AND,1^n)=n.
\]

Do đó \(C(AND)=n\), nhưng độ dài chứng chỉ nhỏ nhất phụ thuộc vào giá trị đầu ra và đầu vào cụ thể.

## 10. Chứng chỉ ngắn không tự động tạo thuật toán tìm nhanh

Giả sử mỗi đầu vào YES có chứng chỉ dài tối đa \(c(n)\), và bộ kiểm tra chạy trong thời gian \(V(n,c)\).

Nếu đã có chứng chỉ \(w\), ta có thể xác minh trong \(V(n,c)\). Nhưng để tìm một chứng chỉ, thuật toán có thể phải thử nhiều chuỗi:

\[
\sum_{i=0}^{c}2^i=2^{c+1}-1
\]

ứng viên nếu chứng chỉ là chuỗi bit có độ dài tối đa \(c\).

Vét cạn vì vậy có thể cần:

\[
O(2^c V(n,c))
\]

thời gian, chưa kể chi phí sinh ứng viên.

Nếu \(c=O(\log n)\), vét cạn trên mọi chuỗi dài không quá \(c\) có số ứng viên đa thức theo \(n\), nên cách tìm này có thể hiệu quả. Nếu \(c=\Theta(n)\), số ứng viên có thể là hàm mũ.

Tuy nhiên, đây chỉ là cận của chiến lược vét cạn chứng chỉ. Một thuật toán chuyên biệt có thể tìm được chứng chỉ nhanh hơn nhờ cấu trúc của bài toán. Ngược lại, độ dài chứng chỉ nhỏ cũng không đảm bảo việc tìm nó dễ nếu không có cách định hướng tìm kiếm.

## 11. Độ phức tạp nhạy theo chứng chỉ

Một thuật toán có thể có thời gian phụ thuộc vào kích thước chứng cứ hoặc cấu trúc chứng cứ:

\[
T(n,c)=O(f(n)+g(c)).
\]

Ví dụ, nếu thuật toán duyệt \(n\) mục để xây dữ liệu kiểm tra và sau đó xử lý chứng chỉ dài \(c\), thời gian có thể là:

\[
T(n,c)=O(n+c).
\]

Nếu thuật toán thử mọi chứng chỉ có độ dài không quá \(c\), một cận vét cạn có thể là:

\[
T(n,c)=O(2^c\operatorname{poly}(n,c)).
\]

Hai biểu thức mô tả hai công việc khác nhau: xác minh một chứng chỉ đã cho và tìm chứng chỉ bằng vét cạn.

Khi báo cáo \(T(n,c)\), cần nói rõ:

- \(c\) là độ dài chứng chỉ được cung cấp, độ dài ngắn nhất hay cận trên.
- Thuật toán có được cấp chứng chỉ như đầu vào hay phải tự tìm.
- Cận là worst-case theo mọi đầu vào có tham số \(c\), hay chỉ đúng trên một lớp trường hợp.
- Chi phí đọc và giải mã chứng chỉ có được tính hay không.

## 12. Tham số cấu trúc như một thước đo độ khó

Không phải tham số nhạy theo từng trường hợp nào cũng là độ dài chứng chỉ. Nhiều bài toán có một tham số cấu trúc nhỏ giúp thuật toán nhanh hơn.

Ví dụ:

- \(k\): kích thước nghiệm cần tìm.
- \(h\): số đỉnh trên bao lồi.
- \(m\): số cạnh của đồ thị.
- \(d\): số lượng xung đột hoặc vi phạm.
- \(w\): treewidth của đồ thị.
- \(K\): số kết quả cần liệt kê.

Một cận có thể có dạng:

\[
T(n,k)=O(2^k n^c)
\]

hoặc:

\[
T(n,w)=O(nw^2)
\]

với \(c\) là hằng số.

Các tham số này mô tả những khía cạnh khác nhau. Không nên gọi tất cả là “độ dài chứng chỉ”. Hãy đặt tên đúng cho đại lượng và giải thích vì sao nó kiểm soát số phép toán hoặc số trạng thái.

## 13. Liên hệ với phân tích tham số hóa

Một bài toán tham số hóa có đầu vào \((x,k)\), trong đó \(k\) là tham số được kỳ vọng nhỏ trên những trường hợp quan tâm.

Thuật toán là fixed-parameter tractable (FPT) nếu thời gian có dạng:

\[
\boxed{T(x,k)=f(k)\cdot |x|^{O(1)}}
\]

với \(f\) là một hàm chỉ phụ thuộc \(k\), và số mũ của \(|x|\) là hằng số độc lập với \(k\).

Ví dụ:

\[
T(n,k)=O(2^k n^3)
\]

là FPT theo \(k\). Khi \(k\) nhỏ, thuật toán có thể chạy tốt dù worst-case theo \(n\) không phải đa thức nếu \(k\) được phép tăng theo \(n\).

Một thuật toán có thời gian:

\[
T(n,k)=O(n^k)
\]

thường thuộc XP theo \(k\), nhưng không được xem là FPT vì số mũ của \(n\) phụ thuộc \(k\).

Phân tích tham số hóa và phân tích theo chứng chỉ có thể giao nhau nếu \(k\) đo kích thước chứng cứ hoặc nghiệm, nhưng chúng không đồng nhất. Một tham số cấu trúc không nhất thiết là chứng chỉ; nó chỉ cần kiểm soát độ phức tạp theo định nghĩa.

## 14. Ví dụ: Vertex Cover theo kích thước nghiệm

Cho đồ thị \(G=(V,E)\) và tham số \(k\). Bài toán Vertex Cover hỏi có tập đỉnh \(C\) kích thước không quá \(k\) phủ mọi cạnh hay không.

Một cách tìm là chọn một cạnh chưa được phủ, rồi phân nhánh: mọi vertex cover phải chứa ít nhất một trong hai đầu mút của cạnh đó.

Mỗi nhánh chọn một đầu mút và giảm ngân sách \(k\) đi 1. Cây tìm kiếm có độ sâu tối đa \(k\), và mỗi nút có tối đa 2 nhánh. Số nút bị chặn bởi:

\[
1+2+\cdots+2^k=O(2^k).
\]

Ở mỗi nút, ta có thể tìm một cạnh chưa phủ bằng cách quét đồ thị trong \(O(n+m)\). Một cận đơn giản:

\[
T(n,m,k)=O(2^k(n+m)).
\]

Đây là FPT theo \(k\). Tham số \(k\) là giới hạn kích thước nghiệm, không phải độ dài chứng chỉ được cung cấp. Khi tìm thấy tập \(C\), tập đó là witness YES và có thể được xác minh bằng cách kiểm tra mọi cạnh.

## 15. Chứng chỉ cho nghiệm tối ưu

Với bài toán tối ưu, một nghiệm khả thi không nhất thiết chứng minh nó là tối ưu.

Ví dụ, trong bài toán đường đi ngắn nhất:

- Một đường đi có độ dài \(L\) chứng minh tồn tại đường đi với chi phí \(L\), nên giá trị tối ưu không lớn hơn \(L\).
- Để chứng minh đường đi đó tối ưu, còn cần chứng minh không có đường đi nào rẻ hơn.

Trong một số bài toán, cận dưới đối ngẫu hoặc một chứng cứ bổ sung có thể ghép với nghiệm khả thi để chứng minh tối ưu. Nếu cận trên và cận dưới trùng nhau, ta có chứng minh tối ưu.

Vì vậy, phải phân biệt:

- **Feasibility certificate:** chứng minh nghiệm thỏa các ràng buộc.
- **Optimality certificate:** chứng minh nghiệm khả thi đạt giá trị tối ưu.
- **Approximation certificate:** chứng minh nghiệm có chất lượng nằm trong một tỷ lệ hoặc khoảng sai số.

Độ dài và chi phí kiểm tra của ba loại chứng cứ có thể khác nhau.

## 16. Chứng chỉ và thuật toán nhánh cận

Branch-and-bound dùng nghiệm tốt đã biết để cắt bỏ những nhánh không thể cải thiện nghiệm hiện tại.

Một nghiệm khả thi đóng vai trò chứng cứ cho một cận trên của bài toán tối thiểu hóa. Một cận dưới trên mỗi nhánh giúp quyết định nhánh đó có còn tiềm năng hay không.

Nếu cận dưới của nhánh không nhỏ hơn giá trị nghiệm tốt nhất, nhánh có thể bị loại. Khi nghiệm ban đầu tốt, nhiều nhánh có thể bị cắt sớm. Khi nghiệm ban đầu kém hoặc cận dưới yếu, thuật toán có thể phải khám phá nhiều nhánh.

Điều này tạo độ nhạy theo từng instance:

- Chất lượng nghiệm khả thi ban đầu.
- Độ mạnh của cận dưới.
- Số nhánh còn sống.
- Độ sâu tìm kiếm.
- Kích thước chứng cứ cho việc loại bỏ nhánh.

Một mô hình thực nghiệm có thể ghi số nút đã mở rộng \(N_{\mathrm{nodes}}(x)\), số nhánh bị cắt và thời gian xác minh cận. Các đại lượng này giúp giải thích vì sao cùng kích thước đầu vào nhưng thời gian chạy khác nhau.

## 17. Phân biệt độ dài chứng chỉ với độ khó tìm kiếm

Một số khái niệm dễ bị nhầm:

| Khái niệm | Đo điều gì? |
|---|---|
| Witness length | Số bit cần để biểu diễn một chứng cứ hợp lệ |
| Verification time | Thời gian kiểm tra chứng cứ đã cho |
| Search time | Thời gian tìm một chứng cứ hoặc xác định không tồn tại |
| Certificate complexity \(C(f,x)\) | Số bit đầu vào tối thiểu cần cố định để xác định giá trị hàm Boolean tại \(x\) |
| Parameter \(k\) | Một đại lượng cấu trúc kiểm soát cận thời gian |
| Proof length | Độ dài chứng minh trong một hệ chứng minh cụ thể |
| Instance-specific runtime | Thời gian thực tế hoặc cận thời gian cho một đầu vào cụ thể |

Một chứng minh toán học có thể dài dù chứng cứ nghiệm ngắn; một nghiệm có thể ngắn nhưng khó tìm; một tham số nhỏ có thể giúp thuật toán FPT dù không phải chứng chỉ. Luôn xác định đúng đối tượng đang được đo.

## 18. Cận trên theo từng trường hợp và worst-case

Giả sử một thuật toán có cận:

\[
T(x)\le a(n+c(x))+b
\]

cho mọi đầu vào YES có chứng chỉ được cung cấp. Cận này không tự động áp dụng cho đầu vào NO, vì có thể không có chứng chỉ YES để kiểm tra.

Để mô tả mọi đầu vào, ta có thể dùng:

- Một tham số \(c_+(x)\) cho chứng cứ YES.
- Một tham số \(c_-(x)\) cho chứng cứ NO nếu có loại chứng cứ phù hợp.
- Một đại lượng cấu trúc \(k(x)\) kiểm soát thuật toán tìm kiếm.

Worst-case theo kích thước \(n\) là cực đại trên mọi trường hợp hợp lệ:

\[
T_{\mathrm{worst}}(n)=
\max_{|x|=n}T(x).
\]

Nếu \(c(x)\le n^d\), cận theo \(c(x)\) có thể suy ra một cận theo \(n\), nhưng cận theo \(n\) có thể lỏng hơn đáng kể trên những đầu vào có \(c(x)\) nhỏ.

## 19. Đầu vào dễ và khó trong cùng một kích thước

Một thuật toán tìm kiếm có thể dùng thông tin cấu trúc để kết thúc sớm:

- Một ràng buộc mâu thuẫn ngay từ đầu có thể chứng minh đầu vào không hợp lệ.
- Một chứng cứ YES nhỏ có thể xác minh nhanh.
- Một đồ thị có thành phần liên thông nhỏ có thể giới hạn vùng tìm kiếm.
- Một bài toán tối ưu có nghiệm đạt cận dưới đơn giản có thể kết thúc ngay khi tìm thấy nghiệm đó.

Nhưng để tuyên bố cận nhạy theo từng trường hợp, cần định nghĩa đại lượng giải thích sự dễ/khó và chứng minh thời gian bị chặn theo đại lượng đó.

Không nên chỉ gắn nhãn “đầu vào dễ” hoặc “đầu vào khó” dựa trên cảm giác hay một benchmark nhỏ. Hãy dùng tham số đo được và mô tả cách nó ảnh hưởng đến số bước.

## 20. Thực nghiệm độ khó theo từng trường hợp

Khi đo một thuật toán trên nhiều đầu vào cùng kích thước, có thể ghi:

- Kích thước mã hóa \(n\).
- Độ dài chứng chỉ hoặc witness \(c(x)\), nếu biết.
- Tham số cấu trúc \(k(x)\).
- Số nút tìm kiếm đã mở rộng.
- Số nhánh bị cắt.
- Thời gian xác minh và thời gian tìm kiếm riêng.
- Bộ nhớ cực đại.
- Số lần đọc/ghi hoặc byte I/O.

Sau đó nhóm các đầu vào theo tham số và so sánh thời gian. Ví dụ, vẽ thời gian theo \(k\) với \(n\) cố định có thể cho thấy liệu cận \(f(k)n^c\) có phù hợp với quan sát hay không.

Thực nghiệm không thay thế chứng minh. Nó giúp kiểm tra mô hình, phát hiện tham số chưa đủ giải thích độ khó và đánh giá hằng số trong miền dữ liệu thực tế.

## 21. Những giới hạn khi dùng chứng chỉ làm tham số

Một chứng chỉ có thể:

- Không duy nhất.
- Có nhiều độ dài khác nhau.
- Khó tìm dù dễ kiểm tra.
- Không tồn tại cho một phía của bài toán.
- Có biểu diễn nén hoặc có cấu trúc mà bộ kiểm tra khai thác được.

Nếu định nghĩa \(c(x)\) là độ dài chứng chỉ ngắn nhất, việc tính chính xác \(c(x)\) cũng có thể là một bài toán khó. Vì vậy, một thuật toán có thể được phân tích theo một cận trên \(c(x)\) mà người dùng cung cấp, hoặc theo một tham số dễ tính hơn.

Nếu người dùng phải cung cấp chứng chỉ, cần tính chi phí truyền và xác thực chứng chỉ. Nếu thuật toán phải tự tìm chứng chỉ, cần tính cả search cost.

## 22. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Đồng nhất chứng chỉ ngắn với tìm kiếm nhanh | Xác minh và tìm kiếm là hai bài toán khác nhau | Báo riêng verification time và search time |
| Gọi mọi tham số cấu trúc là độ dài chứng chỉ | Chúng đo các đại lượng khác nhau | Định nghĩa từng tham số và vai trò của nó |
| Chỉ xét chứng chỉ YES | Đầu vào NO có thể không có witness YES | Nêu rõ loại chứng cứ và phạm vi đầu vào |
| Nhầm certificate complexity với witness length của NP | Hai định nghĩa khác nhau | Dùng đúng định nghĩa theo mô hình |
| Từ cận theo chứng chỉ suy ra cận worst-case mà không lấy cực đại | Tham số có thể lớn trên một số trường hợp | Chặn tham số theo \(n\) rồi mới suy ra |
| Không tính chi phí đọc chứng chỉ | Chứng chỉ dài vẫn tốn I/O và thời gian | Tính theo số bit/byte của chứng cứ |
| Dùng FPT cho \(n^{k}\) | Số mũ của \(n\) phụ thuộc \(k\) | Phân biệt FPT với XP |
| Xem nghiệm khả thi là chứng minh tối ưu | Nghiệm tốt chưa loại trừ nghiệm tốt hơn | Cần optimality certificate hoặc cận dưới khớp |
| Dùng benchmark để khẳng định cận toán học | Quan sát hữu hạn không chứng minh mọi đầu vào | Kết hợp thực nghiệm với chứng minh |
| Bỏ chi phí tìm tham số | Tham số có thể khó tính chính xác | Nêu tham số được cung cấp, tính trước hay chỉ có cận trên |

## 23. Quy trình xây dựng phân tích nhạy theo từng trường hợp

Khi phân tích một bài toán:

1. **Định nghĩa đầu vào và kích thước \(n\).** Nêu rõ đơn vị bit, từ, phần tử hoặc bản ghi.
2. **Xác định chứng cứ.** Nếu có witness, mô tả cấu trúc và điều kiện hợp lệ.
3. **Định nghĩa tham số.** Chọn độ dài chứng chỉ, certificate complexity, kích thước nghiệm hoặc tham số cấu trúc.
4. **Tách xác minh và tìm kiếm.** Chỉ rõ thuật toán nhận chứng cứ hay phải tự tạo chứng cứ.
5. **Tính chi phí kiểm tra.** Bao gồm đọc đầu vào, đọc chứng cứ và kiểm tra điều kiện.
6. **Tìm cận theo tham số.** Chứng minh thời gian dạng \(T(n,k)\), không chỉ đo thực nghiệm.
7. **Kiểm tra cả trường hợp NO.** Xem có chứng chỉ NO hoặc cách kết thúc khác không.
8. **Suy ra worst-case nếu cần.** Dùng cận \(k\le g(n)\) để lấy cực đại theo \(n\).
9. **Phân biệt FPT và XP.** Kiểm tra số mũ của \(n\) có độc lập với \(k\) không.
10. **Tính bộ nhớ và I/O.** Chứng cứ và trạng thái tìm kiếm có thể chiếm nhiều bộ nhớ.
11. **Đo trên nhiều lớp instance.** Ghi tham số cùng thời gian để kiểm tra mức giải thích.
12. **Công bố giới hạn.** Nêu giả định về chứng cứ được cung cấp, cách mã hóa và loại bảo đảm.

## 24. Bài tập tự kiểm tra

### Bài 1

Với SAT có \(n\) biến, một chứng chỉ YES tự nhiên là gì và dài bao nhiêu bit?

**Đáp án:** Một phép gán giá trị cho \(n\) biến, dài \(n\) bit.

### Bài 2

Vì sao chứng chỉ YES ngắn cho SAT không chứng minh rằng SAT có thể được giải trong thời gian đa thức?

**Đáp án:** Chứng chỉ cho phép xác minh một phép gán đã được cung cấp. Tìm phép gán hoặc xác định không tồn tại phép gán là công việc khác và có thể cần tìm kiếm rất lớn.

### Bài 3

Với hàm OR trên \(n\) bit, certificate complexity của đầu vào toàn 0 là bao nhiêu?

**Đáp án:** \(n\), vì phải cố định tất cả bit bằng 0 để loại trừ khả năng có bit 1 ở vị trí chưa biết.

### Bài 4

Với hàm OR, nếu đầu vào có ít nhất một bit 1, certificate complexity là bao nhiêu?

**Đáp án:** 1, chỉ cần chỉ ra một vị trí có bit 1.

### Bài 5

Thời gian \(O(2^k n^3)\) là FPT theo \(k\) hay XP theo \(k\)?

**Đáp án:** FPT, vì số mũ của \(n\) là hằng số 3 độc lập với \(k\).

### Bài 6

Thời gian \(O(n^k)\) có phải FPT theo \(k\) không?

**Đáp án:** Không theo định nghĩa chuẩn. Đây là dạng XP vì số mũ của \(n\) phụ thuộc \(k\).

### Bài 7

Một đường đi từ \(s\) đến \(t\) có thể được xác minh nhanh. Điều đó có chứng minh việc tìm đường đi nhanh trong mọi trường hợp không?

**Đáp án:** Không. Đường đi đã cho là chứng chỉ YES và có thể kiểm tra trong thời gian đa thức. Tìm đường đi hoặc chứng minh không tồn tại là bài toán tìm kiếm/giải quyết riêng.

## 25. Kết luận

Phân tích nhạy theo chứng chỉ hoặc mức khó của từng trường hợp bổ sung thông tin mà cận chỉ theo \(n\) không thể hiện. Chứng chỉ là dữ liệu giúp xác minh một khẳng định; độ dài chứng chỉ và thời gian kiểm tra có thể tạo ra cận \(T(n,c)\). Certificate complexity \(C(f,x)\) đo số bit đầu vào tối thiểu cần cố định để xác định giá trị của một hàm Boolean tại một trường hợp cụ thể. Các tham số cấu trúc như kích thước nghiệm, treewidth hoặc số nhánh còn lại có thể kiểm soát thời gian theo cách khác và dẫn đến phân tích tham số hóa.

Điều quan trọng là không đồng nhất xác minh với tìm kiếm, chứng chỉ với tham số cấu trúc, hay cận theo từng trường hợp với worst-case. Một chứng chỉ ngắn không tự động làm cho việc tìm nó nhanh; một nghiệm khả thi không tự động chứng minh tối ưu; và một cận thực nghiệm không thay thế chứng minh. Khi định nghĩa rõ tham số, đơn vị mã hóa, phạm vi đầu vào và phần chi phí được tính, ta có thể mô tả chính xác hơn vì sao những đầu vào cùng kích thước lại có độ khó khác nhau.
