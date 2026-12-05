# Các lớp P, NP và bộ kiểm chứng có chứng chỉ

Lý thuyết độ phức tạp phân loại bài toán theo lượng tài nguyên cần thiết để giải chúng khi kích thước đầu vào tăng. Hai lớp nền tảng là **P** và **NP**. Lớp P gồm các bài toán quyết định có thể giải bằng thuật toán xác định trong thời gian đa thức. Lớp NP gồm các bài toán quyết định mà mọi câu trả lời YES đều có thể được xác nhận trong thời gian đa thức khi được cung cấp một chứng chỉ phù hợp.

Một cách hiểu thực dụng về NP là: nếu câu trả lời của bài toán là YES, có thể tồn tại một bằng chứng ngắn để một bộ kiểm chứng chạy nhanh xác nhận câu trả lời đó. Chứng chỉ không cần giúp ta tìm ra lời giải; nó chỉ cần đủ để kiểm tra một lời giải đã được đề xuất. Với câu trả lời NO, định nghĩa NP không yêu cầu phải có một chứng chỉ ngắn tương tự để xác nhận rằng không tồn tại lời giải.

Đối với một ngôn ngữ \(L\), ta có:

\[
L\in P
\]

nếu tồn tại máy Turing xác định giải quyết \(L\) trong thời gian đa thức theo độ dài đầu vào. Ta có:

\[
L\in NP
\]

nếu tồn tại một bộ kiểm chứng \(V(x,c)\) chạy trong thời gian đa thức và một đa thức chặn độ dài chứng chỉ, sao cho:

\[
\boxed{
x\in L
\iff
\exists c,\ |c|\leq p(|x|):
V(x,c)=1.
}
\]

Ở đây \(x\) là đầu vào, \(c\) là chứng chỉ, \(p\) là một đa thức và \(V\) trả về chấp nhận hoặc từ chối.

Bài học thuộc môn **Computer Science Algorithm Analysis**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán, đồng thời đặt các cận dưới và bài toán khó trong bối cảnh mô hình tính toán. Ta sẽ xác định cách đo kích thước đầu vào, định nghĩa P và NP, xây dựng bộ kiểm chứng, xem các ví dụ SAT, CLIQUE và đường đi, rồi phân tích quan hệ giữa hai lớp cùng câu hỏi mở \(P\) có bằng \(NP\) hay không.

Sau bài học, bạn có thể:

- Phân biệt bài toán quyết định với bài toán tối ưu.
- Giải thích vì sao độ phức tạp được đo theo độ dài mã hóa đầu vào.
- Phát biểu định nghĩa lớp P bằng thời gian đa thức.
- Phát biểu định nghĩa NP bằng chứng chỉ và bộ kiểm chứng đa thức.
- Phân biệt tính đúng đắn của chứng chỉ với việc tìm chứng chỉ.
- Chứng minh một bài toán thuộc NP bằng cách chỉ rõ chứng chỉ, bộ kiểm chứng và hai chiều đúng đắn.
- Giải thích cách máy Turing không tất định mô tả NP.
- Xây dựng bộ kiểm chứng cho SAT, CLIQUE và bài toán đường đi.
- Chứng minh \(P\subseteq NP\).
- Nhận diện các khẳng định chưa được biết về quan hệ \(P\) và \(NP\).
- Phân biệt NP với NP-hard, NP-complete và coNP ở mức khái niệm.
- Tránh các lỗi thường gặp khi lập luận về chứng chỉ và thời gian đa thức.

## 1. Bài toán quyết định và kích thước đầu vào

P và NP được định nghĩa trước hết cho **bài toán quyết định**. Một bài toán quyết định nhận đầu vào và trả lời YES hoặc NO.

Ví dụ:

- Đồ thị \(G\) có đường đi từ \(s\) đến \(t\) dài không quá \(K\) không?
- Công thức Boolean \(F\) có phép gán làm cho công thức đúng không?
- Đồ thị \(G\) có một clique chứa ít nhất \(k\) đỉnh không?
- Có tập con các số có tổng bằng \(K\) không?

Ta có thể biểu diễn một bài toán quyết định bằng một ngôn ngữ \(L\), là tập các chuỗi mã hóa những đầu vào có câu trả lời YES:

\[
L=\{x\mid x\text{ là thể hiện YES của bài toán}\}.
\]

Một thuật toán quyết định \(L\) phải chấp nhận đúng các chuỗi thuộc \(L\) và từ chối mọi chuỗi không thuộc \(L\).

### Độ dài đầu vào

Ký hiệu:

\[
n=|x|
\]

là số ký hiệu hoặc số bit trong cách mã hóa đầu vào \(x\). Độ phức tạp thời gian được đo theo \(n\), không nhất thiết theo giá trị số học của các số xuất hiện trong đầu vào.

Ví dụ, số nguyên \(N\) viết ở hệ nhị phân cần khoảng:

\[
\lfloor\log_2 N\rfloor+1
\]

bit. Một thuật toán chạy \(O(N)\) không phải là đa thức theo độ dài mã hóa \(\log N\). Nếu \(N\) có thể rất lớn so với số bit dùng để biểu diễn nó, \(O(N)\) có thể là thời gian mũ theo kích thước đầu vào.

### Vì sao cách mã hóa quan trọng?

Cùng một đối tượng có thể có nhiều cách mã hóa. Khi phân tích độ phức tạp, phải nêu hoặc ngầm dùng một cách mã hóa chuẩn và hợp lý. Các mã hóa chuẩn thường phải cho phép đọc, kiểm tra và chuyển đổi giữa nhau với chi phí đa thức.

Đối với đồ thị có \(V\) đỉnh và \(E\) cạnh:

- Danh sách kề có kích thước tỷ lệ với \(V+E\), cộng chi phí mã hóa nhãn đỉnh.
- Ma trận kề có kích thước tỷ lệ với \(V^2\).
- Một chứng chỉ liệt kê các đỉnh hoặc cạnh cũng phải được tính theo số bit cần ghi.

Khi nói một bộ kiểm chứng chạy đa thức, đa thức đó được tính theo tổng độ dài mã hóa đầu vào và chứng chỉ, hoặc theo một giới hạn đa thức của độ dài đầu vào đã được nêu rõ.

## 2. Thời gian đa thức và lớp P

Lớp **P** (polynomial time) là tập các bài toán quyết định có thể được giải bằng một thuật toán xác định trong thời gian đa thức.

Một bài toán \(L\) thuộc P nếu tồn tại thuật toán \(A\) và hằng số \(k\) sao cho với mọi đầu vào \(x\):

\[
T_A(|x|)=O(|x|^k).
\]

Có thể dùng tổng quát một đa thức \(p(n)\) để chặn thời gian:

\[
T_A(n)\leq p(n).
\]

### Thuật toán xác định là gì?

Trong mô hình xác định, tại mỗi bước, trạng thái hiện tại và ký hiệu đang đọc quyết định duy nhất bước tiếp theo. Cùng một đầu vào luôn tạo cùng một quá trình tính toán.

Ví dụ, tìm đường đi ngắn nhất bằng Dijkstra với trọng số không âm, sắp xếp bằng mergesort và kiểm tra tính liên thông bằng BFS đều có thuật toán thời gian đa thức theo kích thước biểu diễn chuẩn.

### Một số bài toán thuộc P

| Bài toán quyết định | Ý tưởng thuật toán | Cận thời gian điển hình |
|---|---|---:|
| Kiểm tra đường đi trong đồ thị | BFS hoặc DFS | \(O(V+E)\) |
| Kiểm tra một số có phải số nguyên tố | Thuật toán kiểm tra nguyên tố đa thức theo số bit | Đa thức theo \(\log N\) |
| Sắp xếp rồi kiểm tra phần tử ở vị trí yêu cầu | Sắp xếp | \(O(n\log n)\) phép so sánh |
| Tìm cây khung nhỏ nhất có trọng số không vượt \(K\) | Kruskal hoặc Prim | Đa thức |
| Kiểm tra ghép cặp hoàn hảo trong đồ thị hai phía | Thuật toán ghép cặp đa thức | Đa thức |

Một thuật toán có thời gian \(O(n^{100})\) vẫn là đa thức theo định nghĩa. Trong thực tế, bậc cao và hằng số lớn có thể khiến nó không hữu dụng, nhưng phân loại P chỉ quan tâm tính đa thức, không đặt một ngưỡng thực tiễn cụ thể.

### P là lớp bài toán, không phải một thuật toán

Khi nói một bài toán thuộc P, ta khẳng định tồn tại ít nhất một thuật toán xác định chạy trong thời gian đa thức. Điều đó không có nghĩa mọi thuật toán giải bài toán đều nhanh. Một cài đặt vét cạn có thể mất thời gian mũ dù bài toán vẫn thuộc P vì tồn tại một thuật toán tốt hơn.

## 3. Chứng chỉ và bộ kiểm chứng

Một **chứng chỉ** (certificate hoặc witness) là thông tin bổ sung giúp xác nhận rằng đầu vào thuộc ngôn ngữ cần xét.

Một **bộ kiểm chứng** (verifier) nhận đầu vào \(x\) và chứng chỉ \(c\), sau đó chấp nhận hoặc từ chối:

\[
V(x,c)\in\{0,1\}.
\]

Trong đó:

- \(V(x,c)=1\): chứng chỉ được chấp nhận.
- \(V(x,c)=0\): chứng chỉ không chứng minh được đầu vào là YES.

Để chứng minh \(L\in NP\), cần tồn tại một bộ kiểm chứng chạy thời gian đa thức và một đa thức \(p\) sao cho:

\[
\boxed{
x\in L
\iff
\exists c,\ |c|\leq p(|x|),\ V(x,c)=1.
}
\]

Điều kiện này có hai chiều và cả hai đều quan trọng.

### Tính đầy đủ (completeness)

Nếu \(x\) là đầu vào YES, phải tồn tại ít nhất một chứng chỉ hợp lệ khiến bộ kiểm chứng chấp nhận:

\[
x\in L
\Rightarrow
\exists c:V(x,c)=1.
\]

Bộ kiểm chứng không được bỏ sót mọi chứng chỉ đúng của một đầu vào YES.

### Tính đúng âm (soundness)

Nếu bộ kiểm chứng chấp nhận một chứng chỉ, đầu vào phải thật sự là YES:

\[
V(x,c)=1
\Rightarrow
x\in L.
\]

Không được có chứng chỉ giả làm bộ kiểm chứng chấp nhận một đầu vào NO.

### Chứng chỉ phải có độ dài đa thức

Nếu chứng chỉ có thể dài tùy ý hoặc cần \(2^{|x|}\) bit, việc kiểm tra nhanh sau khi nhận chứng chỉ không đủ để chứng minh bài toán thuộc NP. Định nghĩa yêu cầu tồn tại chứng chỉ có độ dài bị chặn bởi một đa thức theo kích thước đầu vào.

Ví dụ, với bài toán clique, chứng chỉ chỉ cần liệt kê tối đa \(V\) đỉnh. Ta không cần liệt kê mọi tập con của đồ thị.

### Bộ kiểm chứng không cần tìm chứng chỉ

Định nghĩa NP không yêu cầu bộ kiểm chứng tự tìm \(c\). Nó chỉ nhận một ứng viên và kiểm tra ứng viên đó. Việc tìm chứng chỉ có thể khó hơn rất nhiều so với kiểm tra một chứng chỉ đã được cung cấp.

## 4. Quy trình chứng minh một bài toán thuộc NP

Khi muốn chứng minh bài toán quyết định \(L\) thuộc NP, hãy mô tả bốn thành phần:

1. **Đầu vào:** một thể hiện \(x\) và kích thước mã hóa \(n=|x|\).
2. **Chứng chỉ:** thông tin \(c\) mà một đầu vào YES có thể cung cấp.
3. **Bộ kiểm chứng:** thuật toán \(V(x,c)\) kiểm tra chứng chỉ.
4. **Chứng minh và chi phí:** chứng minh tính đầy đủ, tính đúng âm, độ dài chứng chỉ và thời gian kiểm chứng đều bị chặn đa thức.

### Mẫu lập luận

“Với thể hiện \(x\), chọn chứng chỉ \(c\) là một cấu trúc ứng viên. Bộ kiểm chứng kiểm tra rằng \(c\) có định dạng hợp lệ, thỏa các ràng buộc của bài toán và có giá trị mục tiêu đạt ngưỡng yêu cầu. Nếu \(x\) là YES thì tồn tại một lời giải hợp lệ có thể dùng làm \(c\), nên bộ kiểm chứng chấp nhận. Ngược lại, nếu bộ kiểm chứng chấp nhận \(c\), các kiểm tra đã bảo đảm \(c\) là lời giải hợp lệ, nên \(x\) là YES. Chứng chỉ có độ dài đa thức và mọi phép kiểm tra chạy trong thời gian đa thức; do đó \(L\in NP\).”

### Kiểm tra độ dài chứng chỉ

Không chỉ đếm số mục trong chứng chỉ. Phải tính cả số bit để mã hóa từng mục. Ví dụ, một danh sách \(k\) số nguyên có thể cần \(O(k\log M)\) bit nếu mỗi số nằm trong khoảng đến \(M\).

Nếu chứng chỉ liệt kê các đỉnh của đồ thị, mỗi đỉnh có thể mã hóa bằng \(O(\log V)\) bit. Một danh sách tối đa \(V\) đỉnh cần \(O(V\log V)\) bit, là đa thức theo kích thước biểu diễn đồ thị.

## 5. Ví dụ 1 — SAT và phép gán thỏa mãn

Bài toán SAT nhận một công thức Boolean \(F\) và hỏi liệu có phép gán giá trị TRUE/FALSE cho các biến làm cho \(F\) đúng hay không.

Ví dụ:

\[
F=(x_1\lor\neg x_2)\land(x_2\lor x_3).
\]

Một chứng chỉ có thể là phép gán:

\[
c=(x_1=1,\ x_2=0,\ x_3=1).
\]

Bộ kiểm chứng thay các giá trị vào công thức và đánh giá từng phép toán Boolean.

### Bộ kiểm chứng

~~~text
VERIFY-SAT(F, assignment):
    if assignment does not assign every variable:
        reject

    evaluate every literal under assignment
    evaluate every clause and connective

    if F evaluates to TRUE:
        accept
    else:
        reject
~~~

Với công thức có kích thước \(n\), phép gán cần tối đa một bit cho mỗi biến, nên độ dài chứng chỉ \(O(n)\). Đánh giá công thức có thể thực hiện trong \(O(n)\) thời gian theo biểu diễn công thức thông thường.

### Chứng minh

- Nếu \(F\) thỏa được, tồn tại một phép gán làm \(F\) đúng. Cung cấp phép gán đó, bộ kiểm chứng chấp nhận.
- Nếu bộ kiểm chứng chấp nhận, nó đã đánh giá \(F\) thành TRUE dưới phép gán được cung cấp. Vì vậy \(F\) thỏa được.

Chứng chỉ có độ dài đa thức và kiểm chứng đa thức. Do đó:

\[
\boxed{SAT\in NP.}
\]

Lập luận này chỉ chứng minh SAT thuộc NP. Nó không chứng minh SAT thuộc P hay không thuộc P.

## 6. Ví dụ 2 — CLIQUE

Cho đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\). Bài toán CLIQUE hỏi liệu có tập con \(S\subseteq V\) gồm ít nhất \(k\) đỉnh sao cho mọi cặp đỉnh phân biệt trong \(S\) đều được nối bởi một cạnh hay không.

Một tập như vậy được gọi là clique.

### Chứng chỉ

Chứng chỉ là danh sách \(k\) đỉnh:

\[
c=(v_1,v_2,\ldots,v_k).
\]

### Bộ kiểm chứng

~~~text
VERIFY-CLIQUE(G, k, certificate):
    check that certificate contains k distinct vertices
    check that every listed vertex belongs to V

    for every pair i < j:
        if edge (v_i, v_j) is not in E:
            reject

    accept
~~~

Có \(\binom{k}{2}=O(k^2)\) cặp cần kiểm tra. Với ma trận kề, mỗi lần kiểm tra cạnh là \(O(1)\). Với danh sách kề, có thể dùng cấu trúc tra cứu hoặc sắp xếp/đánh dấu để thực hiện tổng thời gian đa thức. Chứng chỉ có \(k\leq V\) đỉnh, cần \(O(k\log V)\) bit.

### Chứng minh

- Nếu \(G\) có clique kích thước ít nhất \(k\), lấy bất kỳ \(k\) đỉnh trong clique làm chứng chỉ. Mọi cặp đều có cạnh, nên bộ kiểm chứng chấp nhận.
- Nếu bộ kiểm chứng chấp nhận, danh sách có \(k\) đỉnh phân biệt và mọi cặp đều kề nhau. Chúng tạo thành clique kích thước \(k\), nên đầu vào là YES.

Suy ra:

\[
\boxed{CLIQUE\in NP.}
\]

Bộ kiểm chứng chỉ xác nhận một clique được đề xuất. Nó không cần tìm clique trong đồ thị.

## 7. Ví dụ 3 — Đường đi có độ dài bị chặn

Cho đồ thị \(G=(V,E)\), hai đỉnh \(s,t\) và số nguyên \(K\). Bài toán hỏi có tồn tại một đường đi từ \(s\) đến \(t\) dùng không quá \(K\) cạnh hay không.

### Chứng chỉ

Chứng chỉ là dãy đỉnh:

\[
c=(v_0,v_1,\ldots,v_\ell)
\]

với \(v_0=s\), \(v_\ell=t\) và \(\ell\leq K\).

Nếu bài toán yêu cầu đường đi đơn, chứng chỉ còn phải không lặp đỉnh. Nếu chỉ yêu cầu một walk, có thể cho phép lặp đỉnh; với \(K\) được mã hóa nhị phân rất lớn, ta vẫn có thể chọn một đường đi đơn khi tồn tại đường đi, nên chứng chỉ có thể giới hạn tối đa \(V\) đỉnh trong đồ thị hữu hạn không trọng số.

### Bộ kiểm chứng

~~~text
VERIFY-BOUNDED-PATH(G, s, t, K, path):
    check first(path) == s
    check last(path) == t
    check number_of_edges(path) <= K

    for each consecutive pair (u, v) in path:
        if (u, v) is not an edge of G:
            reject

    if a simple path is required:
        reject if a vertex is repeated

    accept
~~~

Chứng chỉ có độ dài đa thức: một đường đi đơn có tối đa \(V-1\) cạnh. Bộ kiểm chứng duyệt dãy và tra cứu cạnh trong thời gian đa thức.

### Chứng minh

- Nếu tồn tại đường đi thỏa giới hạn, chứng chỉ liệt kê các đỉnh theo thứ tự trên đường đi; bộ kiểm chứng chấp nhận.
- Nếu bộ kiểm chứng chấp nhận, mọi cặp liên tiếp là cạnh hợp lệ, điểm đầu và cuối đúng, và số cạnh không vượt \(K\). Do đó có đường đi được yêu cầu.

Vì vậy bài toán quyết định này thuộc NP. Trường hợp đường đi không trọng số với giới hạn \(K\) cũng có thể giải trực tiếp bằng BFS, nên thực tế nó còn thuộc P. Một bài toán có chứng chỉ đa thức không nhất thiết phải khó.

## 8. Chứng chỉ cho phiên bản quyết định của bài toán tối ưu

Nhiều bài toán thuật toán tự nhiên là bài toán tối ưu: tìm nghiệm tốt nhất, nhỏ nhất hoặc lớn nhất. P và NP được định nghĩa trực tiếp cho bài toán quyết định, vì vậy thường ta xét một phiên bản quyết định tương ứng.

Ví dụ, bài toán người du lịch (TSP) tối ưu yêu cầu tìm chu trình Hamilton có tổng trọng số nhỏ nhất. Phiên bản quyết định hỏi:

“Có chu trình Hamilton có tổng trọng số không vượt quá \(K\) hay không?”

### Chứng chỉ cho TSP quyết định

Chứng chỉ là một thứ tự đi qua tất cả thành phố, chẳng hạn:

\[
(v_1,v_2,\ldots,v_n).
\]

Bộ kiểm chứng:

- Xác nhận mỗi thành phố xuất hiện đúng một lần.
- Kiểm tra có cạnh giữa các thành phố liên tiếp và cạnh quay về điểm đầu.
- Cộng trọng số các cạnh.
- Kiểm tra tổng không vượt \(K\).

Nếu trọng số được mã hóa bằng số bit hữu hạn, phép cộng và so sánh các số này vẫn có thể thực hiện trong thời gian đa thức theo tổng độ dài mã hóa.

Vì vậy, phiên bản quyết định của TSP thuộc NP.

### Kiểm tra nghiệm và chứng minh tối ưu khác nhau

Một tour có chi phí không vượt \(K\) là chứng chỉ cho câu trả lời YES của phiên bản quyết định. Nhưng nếu được yêu cầu chứng minh một tour là tối ưu tuyệt đối, chỉ đưa tour ra chưa đủ. Ta còn phải chứng minh không có tour nào tốt hơn.

Bộ kiểm chứng NP chỉ cần chứng chỉ cho câu trả lời YES. Không có yêu cầu chung rằng mọi câu trả lời NO cũng phải có chứng chỉ ngắn được kiểm tra nhanh.

## 9. Máy Turing không tất định và cách nhìn tương đương về NP

Có một định nghĩa cổ điển khác của NP: lớp bài toán quyết định có thể được giải bởi máy Turing không tất định trong thời gian đa thức.

Máy không tất định có thể có nhiều lựa chọn ở một bước. Ta hình dung quá trình tính toán như một cây gồm nhiều nhánh.

Máy chấp nhận đầu vào nếu **ít nhất một nhánh** kết thúc ở trạng thái chấp nhận. Máy từ chối nếu mọi nhánh đều từ chối hoặc không chấp nhận.

### Hai giai đoạn: đoán và kiểm tra

Có thể hình dung máy không tất định giải bài toán NP bằng hai giai đoạn:

1. Đoán một chứng chỉ \(c\) có độ dài đa thức.
2. Chạy bộ kiểm chứng xác định \(V(x,c)\) trong thời gian đa thức.

Nếu tồn tại ít nhất một chứng chỉ khiến bộ kiểm chứng chấp nhận, có một nhánh đoán dẫn đến chấp nhận. Nếu không có chứng chỉ nào đúng, mọi nhánh đều bị từ chối.

### Vì sao hai định nghĩa tương đương?

Nếu có bộ kiểm chứng đa thức, máy không tất định có thể đoán chứng chỉ đa thức rồi chạy bộ kiểm chứng. Toàn bộ thời gian trên mỗi nhánh là đa thức.

Ngược lại, nếu máy không tất định chạy trong thời gian đa thức, một nhánh tính toán chấp nhận có thể được mô tả bằng chuỗi lựa chọn ở các bước không tất định. Chuỗi lựa chọn này có độ dài đa thức và đóng vai trò chứng chỉ. Bộ kiểm chứng xác định mô phỏng nhánh đó và xác nhận nó chấp nhận.

Do đó, hai cách mô tả xác định cùng một lớp NP.

### Không nhầm “không tất định” với ngẫu nhiên

Máy không tất định không chọn một nhánh theo xác suất rồi hy vọng gặp nhánh tốt. Điều kiện chấp nhận là có ít nhất một nhánh chấp nhận. Đây là một khái niệm tính toán lý thuyết, khác với thuật toán ngẫu nhiên có xác suất thành công.

Một thuật toán ngẫu nhiên có thể chọn nhánh tốt với xác suất nhỏ hoặc lớn; máy không tất định chỉ cần nhánh đó tồn tại.

## 10. Vì sao \(P\subseteq NP\)?

Mọi bài toán thuộc P cũng thuộc NP.

Giả sử \(L\in P\). Khi đó tồn tại thuật toán xác định \(A(x)\) chạy trong thời gian đa thức và trả lời đúng YES hoặc NO.

Ta xây dựng bộ kiểm chứng \(V\) như sau:

~~~text
VERIFY-L(x, certificate):
    ignore certificate
    run deterministic algorithm A(x)

    if A accepts:
        accept
    else:
        reject
~~~

Bộ kiểm chứng không cần chứng chỉ có nội dung; có thể dùng chứng chỉ rỗng. Nó chạy trong thời gian đa thức vì chỉ mô phỏng \(A\).

- Nếu \(x\in L\), thuật toán \(A\) chấp nhận, nên bộ kiểm chứng chấp nhận với chứng chỉ rỗng.
- Nếu \(x\notin L\), thuật toán \(A\) từ chối, nên không chứng chỉ nào làm bộ kiểm chứng chấp nhận.

Vì vậy:

\[
\boxed{P\subseteq NP.}
\]

Điều này không cho biết hai lớp có bằng nhau hay không.

## 11. Câu hỏi \(P\) có bằng \(NP\) không?

Câu hỏi nổi tiếng:

\[
\boxed{P\stackrel{?}{=}NP}
\]

hỏi liệu mọi bài toán có thể kiểm chứng chứng chỉ trong thời gian đa thức có đồng thời có thuật toán tìm lời giải trong thời gian đa thức hay không.

Hai khả năng:

- Nếu \(P=NP\), mọi bài toán trong NP đều có thuật toán xác định thời gian đa thức.
- Nếu \(P\neq NP\), tồn tại ít nhất một bài toán thuộc NP không thuộc P.

Đến nay, câu hỏi này vẫn chưa được giải quyết.

### Vì sao câu hỏi quan trọng?

Nhiều bài toán tối ưu và tìm kiếm có phiên bản quyết định thuộc NP. Nếu \(P=NP\), về nguyên tắc ta có thể giải các bài toán quyết định này trong thời gian đa thức; với điều kiện thích hợp, có thể dùng các truy vấn quyết định để khôi phục nghiệm.

Nếu \(P\neq NP\), sẽ có những bài toán mà lời giải có thể được kiểm tra nhanh nhưng không có thuật toán xác định thời gian đa thức cho mọi đầu vào.

### Kiểm chứng nhanh không đồng nghĩa tìm nhanh

Một người có thể đưa ra một tour du lịch, một phép gán thỏa mãn hay một clique. Ta kiểm tra ứng viên đó trong thời gian đa thức. Nhưng việc tự tìm ra ứng viên có thể đòi hỏi xem xét rất nhiều khả năng.

Đây là khoảng cách cốt lõi mà câu hỏi \(P\) so với \(NP\) muốn làm rõ.

## 12. NP, NP-hard và NP-complete

Các thuật ngữ này liên quan nhưng không đồng nghĩa.

### NP

Một bài toán quyết định thuộc NP nếu có chứng chỉ độ dài đa thức và bộ kiểm chứng xác định thời gian đa thức.

### NP-hard

Một bài toán là NP-hard nếu mọi bài toán trong NP có thể quy dẫn về nó theo loại quy dẫn đa thức đang xét. Bài toán NP-hard không nhất thiết thuộc NP; nó thậm chí có thể không phải bài toán quyết định hoặc không có chứng chỉ được kiểm tra đa thức.

### NP-complete

Một bài toán quyết định là NP-complete nếu:

1. Nó thuộc NP.
2. Nó là NP-hard.

Do đó, NP-complete là những bài toán vừa có thể kiểm chứng chứng chỉ trong thời gian đa thức, vừa đại diện cho độ khó của toàn bộ NP theo phép quy dẫn đa thức.

### Ý nghĩa của một bài toán NP-complete

Nếu tìm được thuật toán thời gian đa thức cho một bài toán NP-complete, mọi bài toán trong NP đều có thuật toán thời gian đa thức nhờ các phép quy dẫn. Khi đó \(P=NP\).

Ngược lại, nếu chứng minh một bài toán NP-complete không thuộc P, ta suy ra \(P\neq NP\).

### Bảng phân biệt

| Lớp | Ý nghĩa |
|---|---|
| P | Giải được trong thời gian đa thức bằng thuật toán xác định |
| NP | Chứng chỉ YES được kiểm tra trong thời gian đa thức |
| NP-hard | Mọi bài toán NP quy dẫn đa thức về bài toán này |
| NP-complete | Vừa thuộc NP vừa NP-hard |
| coNP | Bài toán có phần bù thuộc NP |

Các quan hệ giữa một số lớp vẫn chưa được biết. Không nên suy ra NP-hard đồng nghĩa với “không thể giải nhanh”; thuật ngữ này mô tả khả năng quy dẫn và độ khó tương đối, không tự chứng minh một cận dưới siêu đa thức.

## 13. Vì sao chứng chỉ cho YES không tự tạo chứng chỉ cho NO?

Định nghĩa NP yêu cầu:

\[
x\in L
\iff
\exists c:V(x,c)=1.
\]

Nếu \(x\notin L\), điều này chỉ nói rằng không tồn tại chứng chỉ nào được bộ kiểm chứng chấp nhận. Nó không cung cấp một chứng chỉ ngắn để chứng minh sự không tồn tại đó.

Lớp coNP mô tả các bài toán mà phần bù của chúng thuộc NP. Một bài toán \(L\) thuộc coNP nếu có bộ kiểm chứng đa thức cho các trường hợp NO của \(L\), theo cách diễn đạt tương ứng.

### Ví dụ trực giác

- SAT hỏi có phép gán thỏa mãn hay không. Một phép gán thỏa mãn là chứng chỉ YES.
- UNSAT hỏi công thức có vô nghiệm hay không. Việc kiểm tra một phép gán bất kỳ không thể chứng minh công thức vô nghiệm; cần một dạng chứng minh khác.

SAT thuộc NP. UNSAT thuộc coNP theo định nghĩa vì phần bù của UNSAT là SAT. Không biết liệu NP có bằng coNP hay không; đây là một câu hỏi mở khác.

### Không được suy luận từ việc “chưa tìm thấy chứng chỉ”

Một thuật toán thử nhiều phép gán mà chưa tìm được phép gán thỏa mãn không chứng minh công thức vô nghiệm. Có thể nó chưa thử đúng phép gán. Để xác nhận NO trong một bài toán NP, ta cần một lập luận hoặc chứng chỉ phù hợp với lớp coNP, nếu có.

## 14. Bộ kiểm chứng có thể chạy đa thức nhưng vẫn không thực tế

Định nghĩa đa thức là một phân loại tiệm cận. Nó không đảm bảo bộ kiểm chứng có hằng số nhỏ, bộ nhớ thấp hay dễ triển khai.

Ví dụ, một bộ kiểm chứng có thời gian \(O(n^{20})\) vẫn là đa thức nhưng có thể không dùng được với dữ liệu lớn. Ngược lại, một thuật toán tìm kiếm có thời gian \(O(2^n)\) có thể chạy tốt trên những đầu vào nhỏ hoặc có cấu trúc đặc biệt.

Khi đánh giá một bộ kiểm chứng, hãy xem:

- Độ dài chứng chỉ.
- Chi phí đọc và phân tích chứng chỉ.
- Số phép kiểm tra ràng buộc.
- Chi phí số học theo độ dài bit.
- Bộ nhớ phụ.
- Khả năng phát hiện chứng chỉ sai sớm.

### Chứng chỉ lớn nhưng kiểm tra nhanh?

Nếu chứng chỉ dài theo hàm mũ của đầu vào, nó không thỏa định nghĩa NP tiêu chuẩn. Bộ kiểm chứng có thể chạy đa thức theo tổng chiều dài \(x,c\), nhưng tổng đó có thể đã là hàm mũ theo \(|x|\). Vì vậy, giới hạn độ dài chứng chỉ là điều kiện độc lập và bắt buộc.

## 15. Từ bộ kiểm chứng đến thuật toán tìm kiếm

Bộ kiểm chứng nhận chứng chỉ có sẵn. Một thuật toán tìm kiếm phải tạo ra chứng chỉ.

Với một bài toán NP, ta có thể thử mọi chứng chỉ có độ dài tối đa \(p(n)\). Nếu mỗi bit chứng chỉ có hai khả năng, số ứng viên có thể lên đến:

\[
2^{p(n)}.
\]

Mỗi ứng viên được kiểm tra trong thời gian đa thức, nhưng tổng thời gian vét cạn có thể là hàm mũ.

Đây là một thuật toán tổng quát để tìm chứng chỉ, nhưng không chứng minh rằng mọi bài toán NP cần thời gian mũ. Một thuật toán thông minh có thể khai thác cấu trúc để tránh thử tất cả ứng viên.

### Ví dụ SAT

Với \(n\) biến Boolean, có \(2^n\) phép gán. Ta có thể:

1. Liệt kê từng phép gán.
2. Đánh giá công thức.
3. Dừng khi tìm được phép gán thỏa mãn.

Mỗi phép gán được kiểm tra nhanh, nhưng số phép gán có thể là \(2^n\). SAT thuộc NP vì chứng chỉ là một phép gán, không phải vì thuật toán vét cạn chạy đa thức.

### Tìm kiếm và kiểm chứng là hai bài toán liên quan

Một bài toán tìm kiếm yêu cầu trả về một lời giải nếu có. Phiên bản quyết định hỏi liệu lời giải có tồn tại hay không. Trong nhiều bài toán có cấu trúc, nếu có bộ giải quyết định đa thức cho các truy vấn phụ phù hợp, có thể xây dựng lời giải bằng cách hỏi nhiều câu hỏi quyết định. Nhưng điều này cần chứng minh cho từng bài toán và phải tính số lần truy vấn.

## 16. Các bước chứng minh một bài toán thuộc P hoặc NP

### Khi chứng minh thuộc P

- Xác định rõ đầu vào và cách mã hóa.
- Mô tả thuật toán xác định giải quyết YES/NO.
- Chứng minh thuật toán đúng cho cả trường hợp YES và NO.
- Đếm thời gian theo độ dài mã hóa.
- Chứng minh cận thời gian là đa thức.

### Khi chứng minh thuộc NP

- Xác định chứng chỉ cho đầu vào YES.
- Chứng minh độ dài chứng chỉ bị chặn đa thức.
- Mô tả bộ kiểm chứng xác định.
- Chứng minh tính đầy đủ: mọi đầu vào YES có chứng chỉ được chấp nhận.
- Chứng minh tính đúng âm: bộ kiểm chứng chỉ chấp nhận chứng chỉ cho đầu vào YES.
- Đếm thời gian kiểm chứng theo tổng kích thước đầu vào và chứng chỉ.
- Kiểm tra các phép toán số học có chi phí đa thức theo số bit.

### Bảng kiểm chứng nhanh

| Câu hỏi | Nếu câu trả lời là “không” |
|---|---|
| Bài toán có được mô tả thành quyết định YES/NO không? | Cần xác định phiên bản quyết định phù hợp |
| Chứng chỉ có độ dài đa thức không? | Chưa chứng minh được thuộc NP |
| Bộ kiểm chứng có chạy đa thức không? | Chưa chứng minh được thuộc NP |
| Mọi đầu vào YES có chứng chỉ không? | Thiếu tính đầy đủ |
| Chứng chỉ được chấp nhận có bảo đảm đầu vào YES không? | Thiếu tính đúng âm |
| Thuật toán quyết định có chạy đa thức không? | Chưa chứng minh được thuộc P |

## 17. Những lỗi thường gặp

**Nói NP là “không đa thức”.** NP có nghĩa là thời gian đa thức trên máy không tất định, tương đương có chứng chỉ được kiểm tra đa thức. Không có định nghĩa nào nói mọi bài toán NP đều không thể giải trong thời gian đa thức.

**Đồng nhất NP với bài toán khó.** P nằm trong NP. Một bài toán có thể vừa thuộc P vừa thuộc NP.

**Cho rằng bộ kiểm chứng phải tìm chứng chỉ.** Bộ kiểm chứng chỉ xác nhận chứng chỉ được cung cấp. Tìm chứng chỉ là nhiệm vụ khác.

**Không giới hạn độ dài chứng chỉ.** Kiểm tra nhanh một chuỗi dài theo hàm mũ không đủ để chứng minh thuộc NP.

**Chỉ chứng minh một chiều.** Cần cả tính đầy đủ và tính đúng âm để điều kiện tương đương được thỏa mãn.

**Chỉ kiểm tra một số ràng buộc.** Chứng chỉ phải được xác nhận là một lời giải hợp lệ cho toàn bộ bài toán.

**Quên kích thước bit của số nguyên.** Phép cộng, nhân và so sánh số lớn phải được tính theo độ dài mã hóa nếu dùng mô hình bit.

**Cho rằng chứng chỉ YES cũng xác nhận NO.** Không tồn tại chứng chỉ được chấp nhận là một phát biểu về mọi ứng viên, không phải một chứng chỉ NO ngắn.

**Nhầm máy không tất định với máy ngẫu nhiên.** Máy không tất định chấp nhận nếu có một nhánh chấp nhận; máy ngẫu nhiên có phân bố xác suất trên các lần chạy.

**Cho rằng mọi bài toán tối ưu tự động là một bài toán NP.** Cần xét phiên bản quyết định hoặc định nghĩa một mô hình phù hợp cho bài toán hàm/tối ưu.

**Kết luận \(P=NP\) hoặc \(P\neq NP\) từ ví dụ.** Việc một bài toán cụ thể có bộ kiểm chứng hoặc thuật toán nhanh không giải quyết câu hỏi tổng quát.

**Đồng nhất NP-hard với NP-complete.** NP-complete phải vừa thuộc NP vừa NP-hard. NP-hard không bắt buộc có bộ kiểm chứng đa thức.

## 18. Bài tập tự kiểm tra

### Bài 1 — Định nghĩa P

Một bài toán quyết định thuộc P khi nào?

**Đáp án:** Khi tồn tại thuật toán xác định giải quyết mọi đầu vào trong thời gian đa thức theo độ dài mã hóa đầu vào.

### Bài 2 — Định nghĩa NP

Một bài toán quyết định thuộc NP khi nào theo cách nhìn chứng chỉ?

**Đáp án:** Khi tồn tại chứng chỉ có độ dài đa thức và bộ kiểm chứng xác định chạy thời gian đa thức sao cho đầu vào là YES khi và chỉ khi tồn tại chứng chỉ được chấp nhận.

### Bài 3 — Hai điều kiện của bộ kiểm chứng

Tính đầy đủ và tính đúng âm có ý nghĩa gì?

**Đáp án:** Tính đầy đủ bảo đảm đầu vào YES có ít nhất một chứng chỉ được chấp nhận. Tính đúng âm bảo đảm chứng chỉ được chấp nhận không thể biến đầu vào NO thành YES.

### Bài 4 — SAT

Chứng chỉ tự nhiên cho SAT là gì và kiểm tra nó như thế nào?

**Đáp án:** Một phép gán giá trị cho mọi biến. Thay phép gán vào công thức và đánh giá công thức trong thời gian đa thức.

### Bài 5 — CLIQUE

Chứng chỉ cho CLIQUE với tham số \(k\) là gì?

**Đáp án:** Danh sách \(k\) đỉnh phân biệt. Bộ kiểm chứng kiểm tra mọi cặp trong danh sách có cạnh nối.

### Bài 6 — Đường đi

Chứng chỉ cho bài toán có đường đi từ \(s\) đến \(t\) dài không quá \(K\) là gì?

**Đáp án:** Dãy đỉnh bắt đầu ở \(s\), kết thúc ở \(t\), có không quá \(K\) cạnh; bộ kiểm chứng kiểm tra từng cạnh và độ dài.

### Bài 7 — Quan hệ giữa P và NP

Vì sao \(P\subseteq NP\)?

**Đáp án:** Bộ kiểm chứng có thể bỏ qua chứng chỉ và chạy thuật toán đa thức của bài toán. Có thể dùng chứng chỉ rỗng.

### Bài 8 — Máy không tất định

Máy không tất định chấp nhận đầu vào nếu điều gì xảy ra?

**Đáp án:** Ít nhất một nhánh tính toán kết thúc ở trạng thái chấp nhận.

### Bài 9 — Độ dài chứng chỉ

Một bộ kiểm chứng chạy đa thức theo \(|x|+|c|\), nhưng chứng chỉ có thể dài \(2^{|x|}\). Điều này có đủ để chứng minh bài toán thuộc NP không?

**Đáp án:** Không. Độ dài chứng chỉ phải bị chặn bởi một đa thức theo \(|x|\).

### Bài 10 — Tìm và kiểm tra

Vì sao kiểm tra một phép gán SAT có thể nhanh trong khi tìm phép gán vẫn có thể tốn thời gian mũ?

**Đáp án:** Kiểm tra chỉ đánh giá một phép gán đã cho; tìm kiếm có thể phải xét một số lượng mũ các phép gán.

### Bài 11 — NP-complete

Một bài toán NP-complete cần thỏa những điều kiện nào?

**Đáp án:** Bài toán thuộc NP và mọi bài toán trong NP quy dẫn đa thức về nó; tương đương nó là NP-hard và thuộc NP.

### Bài 12 — Chứng minh NO

Một chứng chỉ SAT không thỏa mãn công thức có chứng minh công thức UNSAT không?

**Đáp án:** Không. Nó chỉ cho thấy một phép gán cụ thể không thỏa mãn. Để chứng minh UNSAT cần loại trừ mọi phép gán hoặc có một dạng chứng minh phù hợp.

## 19. Tiêu chí hoàn thành bài học

Bạn đã nắm được các lớp P, NP và bộ kiểm chứng có chứng chỉ khi có thể:

- Định nghĩa bài toán quyết định như một ngôn ngữ trên các chuỗi mã hóa.
- Đo kích thước đầu vào bằng độ dài mã hóa, kể cả số nguyên lớn.
- Phát biểu P bằng thuật toán xác định thời gian đa thức.
- Phát biểu NP bằng chứng chỉ đa thức và bộ kiểm chứng đa thức.
- Giải thích đầy đủ hai chiều của điều kiện chứng chỉ.
- Xây dựng bộ kiểm chứng cho SAT, CLIQUE và bài toán đường đi.
- Phân biệt kiểm tra một lời giải với tìm kiếm lời giải.
- Giải thích tương đương giữa chứng chỉ và máy Turing không tất định.
- Chứng minh \(P\subseteq NP\).
- Phân biệt NP, NP-hard, NP-complete và coNP.
- Giải thích vì sao chứng chỉ cho YES không tự động chứng minh NO.
- Nêu đúng trạng thái chưa được giải quyết của câu hỏi \(P\) so với \(NP\).

P và NP phân loại khả năng giải và kiểm tra bài toán quyết định theo thời gian đa thức. P yêu cầu một thuật toán xác định tìm được câu trả lời nhanh; NP yêu cầu một câu trả lời YES có thể được xác nhận nhanh khi đã có chứng chỉ ngắn. Bộ kiểm chứng không phải bộ tìm kiếm, và chứng chỉ cho YES không tự động cung cấp bằng chứng cho NO. Khi chứng minh một bài toán thuộc NP, hãy nêu chính xác chứng chỉ, giới hạn độ dài, thuật toán kiểm tra, tính đầy đủ, tính đúng âm và chi phí theo độ dài mã hóa.