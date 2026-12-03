# Các lớp P, NP và bộ kiểm chứng có chứng chỉ

P và NP là hai lớp độ phức tạp mô tả những bài toán quyết định có thể giải hoặc kiểm chứng trong thời gian đa thức theo kích thước đầu vào. Điểm khác biệt cốt lõi nằm ở cách chứng minh một câu trả lời YES: với P, có thuật toán tất định tự tìm câu trả lời; với NP, nếu câu trả lời là YES thì tồn tại một chứng chỉ ngắn mà bộ kiểm chứng tất định có thể xác nhận nhanh.

Chứng chỉ thường được gọi là nhân chứng (witness). Nó không nhất thiết là lời giải mà thuật toán phải tìm ra trong thời gian đa thức. Định nghĩa NP chỉ yêu cầu rằng khi một đầu vào có câu trả lời YES, phải tồn tại ít nhất một chứng chỉ có độ dài đa thức giúp bộ kiểm chứng chấp nhận; với đầu vào NO, không có chứng chỉ hợp lệ nào được chấp nhận.

Bài học này trình bày bài toán quyết định, định nghĩa hình thức của P và NP, mối liên hệ giữa máy không định định và bộ kiểm chứng, các ví dụ chứng chỉ, quan hệ \(P\subseteq NP\), và những hiểu nhầm thường gặp khi diễn giải hai lớp.

## 1. Bài toán quyết định và kích thước đầu vào

Một bài toán quyết định chỉ có hai câu trả lời: YES hoặc NO. Về hình thức, ta biểu diễn bài toán bằng một ngôn ngữ \(L\), là tập các chuỗi mã hóa những đầu vào có câu trả lời YES.

Ví dụ, bài toán CLIQUE:

- Đầu vào: đồ thị vô hướng \(G=(V,E)\) và số nguyên \(k\).
- Câu hỏi: đồ thị có chứa một clique gồm ít nhất \(k\) đỉnh không?
- Nếu có, đầu vào thuộc ngôn ngữ CLIQUE; nếu không, đầu vào không thuộc ngôn ngữ đó.

Để đo thời gian, cần xác định kích thước đầu vào là số bit của biểu diễn được cung cấp cho thuật toán. Ký hiệu thường dùng là:

\[
n=|x|
\]

với \(x\) là chuỗi đầu vào. Một thuật toán chạy trong thời gian đa thức nếu tồn tại hằng số \(c\) sao cho thời gian chạy không vượt quá \(O(n^c)\).

Không nên đồng nhất giá trị số học với kích thước biểu diễn. Số nguyên \(N\) có giá trị rất lớn nhưng được mã hóa nhị phân bằng khoảng \(\lfloor\log_2 N\rfloor+1\) bit. Vì thế, một vòng lặp chạy \(N\) lần là đa thức theo giá trị \(N\), nhưng có thể là thời gian mũ theo số bit đầu vào.

## 2. Lớp P: giải được trong thời gian đa thức

P (Polynomial Time) là lớp các bài toán quyết định có thể được giải bởi một thuật toán tất định trong thời gian đa thức theo độ dài đầu vào.

Với ngôn ngữ \(L\), ta có:

\[
L\in P
\]

nếu tồn tại máy Turing tất định \(M\) và đa thức \(p\) sao cho với mọi đầu vào \(x\):

- \(M\) dừng trong không quá \(p(|x|)\) bước.
- \(M\) chấp nhận khi và chỉ khi \(x\in L\).

Ví dụ các bài toán quyết định thuộc P:

- Kiểm tra một số nguyên có chia hết cho một số nguyên khác hay không.
- Kiểm tra đồ thị có đường đi từ đỉnh \(s\) đến đỉnh \(t\) hay không bằng BFS hoặc DFS.
- Kiểm tra một đồ thị có liên thông hay không.
- Kiểm tra một dãy có được sắp xếp theo thứ tự không.

Một thuật toán đa thức không nhất thiết phải nhanh trong thực tế. \(O(n^{100})\) vẫn là đa thức, dù thường không khả thi. P là một phân loại tiệm cận, không phải chứng nhận rằng mọi bài toán trong lớp đều dễ chạy với kích thước thực tế.

## 3. Lớp NP: chứng chỉ có thể kiểm chứng trong thời gian đa thức

NP (Nondeterministic Polynomial Time) là lớp các bài toán quyết định có thể được chấp nhận bởi máy Turing không định định trong thời gian đa thức. Một cách tương đương và thường dễ dùng hơn là định nghĩa bằng bộ kiểm chứng và chứng chỉ.

Ngôn ngữ \(L\) thuộc NP nếu tồn tại:

- Một bộ kiểm chứng tất định \(V(x,c)\).
- Một đa thức \(p\) giới hạn độ dài chứng chỉ.
- Một đa thức \(q\) giới hạn thời gian chạy của bộ kiểm chứng.

Sao cho:

\[
x\in L
\iff
\exists c,\ |c|\leq p(|x|):
V(x,c)=1
\]

và \(V\) chạy trong thời gian không quá \(q(|x|+|c|)\).

Trong biểu thức trên:

- \(x\) là đầu vào của bài toán.
- \(c\) là chứng chỉ hoặc nhân chứng được cung cấp thêm.
- \(V(x,c)=1\) nghĩa là bộ kiểm chứng chấp nhận chứng chỉ.
- \(|c|\) phải bị chặn bởi một đa thức theo \(|x|\).
- Bộ kiểm chứng phải chạy trong thời gian đa thức theo tổng kích thước dữ liệu nhận vào.

Điều kiện tương đương có thể diễn đạt bằng hai yêu cầu:

1. **Tính đầy đủ (completeness):** nếu \(x\) là đầu vào YES, tồn tại ít nhất một chứng chỉ \(c\) khiến bộ kiểm chứng chấp nhận.
2. **Tính đúng đắn (soundness):** nếu \(x\) là đầu vào NO, mọi chứng chỉ hợp lệ về độ dài đều bị bộ kiểm chứng từ chối.

Bộ kiểm chứng không cần tìm chứng chỉ. Nó chỉ cần xác minh một chứng chỉ đã được đưa cho nó.

## 4. Vì sao độ dài chứng chỉ phải là đa thức?

Nếu cho phép chứng chỉ dài tùy ý, một đầu vào ngắn có thể đi kèm một chuỗi cực dài. Khi đó, chỉ riêng việc đọc chứng chỉ đã có thể tốn thời gian vượt quá đa thức theo kích thước đầu vào.

Vì vậy, định nghĩa NP yêu cầu tồn tại một đa thức \(p\) sao cho:

\[
|c|\leq p(|x|)
\]

Bộ kiểm chứng cũng phải chạy trong thời gian đa thức theo kích thước đầu vào và chứng chỉ. Vì chứng chỉ đã có độ dài đa thức, thời gian này cũng là đa thức theo \(|x|\).

Chứng chỉ không cần có độ dài cố định. Nó có thể ngắn hơn giới hạn đa thức và cách mã hóa phụ thuộc vào bài toán. Điều cần bảo đảm là mọi trường hợp YES đều có ít nhất một chứng chỉ đủ ngắn.

Ví dụ, với đồ thị có \(V\) đỉnh, một tập con đỉnh có thể được mã hóa bằng danh sách tối đa \(V\) chỉ số đỉnh. Mỗi chỉ số cần \(O(\log V)\) bit, nên chứng chỉ có kích thước \(O(V\log V)\), là đa thức theo kích thước biểu diễn đồ thị thông thường.

## 5. Ví dụ: chứng chỉ cho bài toán CLIQUE

Bài toán CLIQUE hỏi đồ thị \(G=(V,E)\) có chứa một tập \(k\) đỉnh mà mọi cặp đỉnh trong tập đều có cạnh nối hay không.

Chứng chỉ cho câu trả lời YES là danh sách \(k\) đỉnh:

\[
c=(v_1,v_2,\ldots,v_k)
\]

Bộ kiểm chứng thực hiện:

1. Kiểm tra mỗi \(v_i\) là một đỉnh hợp lệ của đồ thị.
2. Kiểm tra các đỉnh trong danh sách đôi một khác nhau.
3. Với mọi cặp \(i<j\), kiểm tra cạnh \(\{v_i,v_j\}\) có tồn tại.
4. Chấp nhận nếu tất cả điều kiện đều đúng.

Pseudocode:

    function verifyClique(G, k, certificate):
        if k < 0 or k > numberOfVertices(G):
            return false

        if length(certificate) != k:
            return false

        if certificate contains invalid or duplicate vertices:
            return false

        for i = 0 to k - 1:
            for j = i + 1 to k - 1:
                if edge(certificate[i], certificate[j]) does not exist:
                    return false

        return true

Có \(\binom{k}{2}=O(k^2)\) cặp cần kiểm tra. Nếu kiểm tra cạnh bằng ma trận kề, mỗi truy vấn là \(O(1)\); nếu dùng danh sách kề, có thể cần thêm chi phí tìm cạnh. Dù dùng biểu diễn nào có chi phí đa thức, bộ kiểm chứng vẫn chạy trong thời gian đa thức.

Nếu đồ thị thực sự có clique kích thước ít nhất \(k\), chọn bất kỳ \(k\) đỉnh trong clique làm chứng chỉ. Nếu bộ kiểm chứng chấp nhận, các đỉnh đó tạo thành clique, nên đầu vào chắc chắn là YES. Vì vậy CLIQUE thuộc NP.

## 6. Ví dụ: chứng chỉ cho bài toán SAT

Bài toán SAT nhận một công thức logic mệnh đề và hỏi có phép gán giá trị TRUE/FALSE cho các biến khiến toàn bộ công thức đúng hay không.

Chứng chỉ cho câu trả lời YES là một phép gán cho các biến. Nếu công thức có \(m\) biến, chứng chỉ chỉ cần \(m\) bit.

Bộ kiểm chứng:

1. Đọc giá trị được gán cho từng biến.
2. Thay giá trị vào các literal.
3. Tính giá trị từng mệnh đề và toàn công thức.
4. Chấp nhận nếu công thức nhận giá trị TRUE.

Với công thức ở dạng CNF có tổng số lần xuất hiện literal là \(L\), bộ kiểm chứng có thể đánh giá công thức trong \(O(L+m)\) thời gian. Chứng chỉ có \(m\) bit, nên cả độ dài chứng chỉ và thời gian kiểm chứng đều là đa thức theo kích thước công thức.

Nếu công thức thỏa được, tồn tại phép gán làm nó đúng. Nếu bộ kiểm chứng chấp nhận một phép gán, phép gán đó chứng minh công thức thỏa được. Vì vậy SAT thuộc NP.

## 7. Ví dụ: chứng chỉ cho chu trình Hamilton

Bài toán chu trình Hamilton hỏi đồ thị có một chu trình đi qua mỗi đỉnh đúng một lần rồi quay lại đỉnh xuất phát hay không.

Chứng chỉ là một thứ tự các đỉnh:

\[
(v_1,v_2,\ldots,v_V)
\]

Bộ kiểm chứng xác nhận:

- Danh sách chứa đúng \(V\) đỉnh hợp lệ.
- Mỗi đỉnh xuất hiện đúng một lần.
- Có cạnh \(\{v_i,v_{i+1}\}\) với mọi \(1\leq i<V\).
- Có cạnh \(\{v_V,v_1\}\) để khép kín chu trình.

Việc kiểm tra tính hoán vị có thể thực hiện bằng mảng đánh dấu hoặc cấu trúc tập trong thời gian đa thức. Việc kiểm tra các cạnh cũng có thời gian đa thức. Chứng chỉ có \(O(V\log V)\) bit nếu lưu chỉ số đỉnh.

Nếu bộ kiểm chứng chấp nhận, danh sách thực sự mô tả một chu trình Hamilton. Nếu đồ thị có chu trình Hamilton, có thể cung cấp thứ tự các đỉnh trên chu trình làm chứng chỉ. Do đó bài toán chu trình Hamilton thuộc NP.

## 8. Từ máy không định định đến bộ kiểm chứng

Tên gọi Nondeterministic Polynomial Time xuất phát từ mô hình máy Turing không định định.

Có thể hình dung máy không định định thực hiện hai giai đoạn:

1. **Đoán:** chọn một chuỗi chứng chỉ \(c\) có độ dài bị chặn bởi đa thức theo \(|x|\).
2. **Kiểm tra:** chạy thuật toán tất định để xác minh \(V(x,c)\).

Máy chấp nhận \(x\) nếu tồn tại ít nhất một nhánh đoán dẫn đến chứng chỉ được chấp nhận. Nếu mọi nhánh đều bị từ chối, máy từ chối \(x\).

Điều này không có nghĩa máy tính thông thường có thể thử tất cả chứng chỉ cùng lúc trong một lần chạy vật lý. Đây là mô hình toán học dùng để định nghĩa lớp độ phức tạp. Một máy tất định mô phỏng tất cả các lựa chọn có thể phải xét số lượng nhánh theo cấp số nhân.

Hai cách mô tả NP là tương đương:

- Máy không định định có thể đoán chứng chỉ và kiểm tra trong thời gian đa thức.
- Bộ kiểm chứng tất định nhận đầu vào cùng chứng chỉ có độ dài đa thức và chạy trong thời gian đa thức.

Cách dùng bộ kiểm chứng thường thuận tiện hơn khi chứng minh một bài toán thuộc NP.

## 9. Vì sao P nằm trong NP?

Mọi bài toán giải được trong thời gian đa thức cũng có chứng chỉ kiểm chứng được trong thời gian đa thức.

Giả sử \(L\in P\). Khi đó có thuật toán tất định \(A(x)\) quyết định chính xác xem \(x\) có thuộc \(L\) hay không trong thời gian đa thức.

Ta xây dựng bộ kiểm chứng \(V\) không cần chứng chỉ:

\[
V(x,c)=A(x)
\]

Bộ kiểm chứng bỏ qua \(c\) và tự chạy thuật toán quyết định. Có thể dùng chứng chỉ rỗng cho mọi đầu vào. Nếu \(x\in L\), bộ kiểm chứng chấp nhận; nếu \(x\notin L\), bộ kiểm chứng từ chối.

Vì \(A\) chạy đa thức, \(V\) cũng chạy đa thức. Do đó:

\[
\boxed{P\subseteq NP}
\]

Quan hệ này cho biết mọi bài toán thuộc P đều thuộc NP. Chiều ngược lại, liệu \(NP\subseteq P\) có đúng hay không là câu hỏi mở nổi tiếng \(P\) có bằng \(NP\) hay không.

## 10. P có bằng NP không?

Câu hỏi \(P=NP\) hỏi liệu mọi bài toán có chứng chỉ YES kiểm chứng được trong thời gian đa thức có thể được giải từ đầu trong thời gian đa thức hay không.

Có hai khả năng:

- **Nếu \(P=NP\):** mọi bài toán trong NP đều có thuật toán tất định thời gian đa thức để tìm câu trả lời.
- **Nếu \(P\ne NP\):** tồn tại những bài toán có thể kiểm chứng chứng chỉ YES nhanh, nhưng chưa thể giải chúng trong thời gian đa thức bằng thuật toán tất định.

Hiện chưa có chứng minh được chấp nhận rộng rãi cho \(P=NP\) hoặc \(P\ne NP\). Không nên trình bày một trong hai khả năng như sự thật đã được chứng minh.

Cũng cần tránh suy luận rằng vì một bài toán chưa có thuật toán đa thức được biết đến nên nó chắc chắn nằm ngoài P. Việc chưa tìm thấy thuật toán không phải là chứng minh không tồn tại thuật toán.

## 11. NP không có nghĩa là “không đa thức”

Tên NP dễ gây hiểu nhầm. NP không phải viết tắt của “Non-Polynomial”. NP là “Nondeterministic Polynomial Time”.

Một bài toán thuộc NP có thể đồng thời thuộc P. Ví dụ, kiểm tra đồ thị có đường đi giữa hai đỉnh thuộc P, và vì \(P\subseteq NP\), nó cũng thuộc NP.

Định nghĩa NP nói về khả năng kiểm chứng chứng chỉ trong thời gian đa thức, không nói rằng bài toán chắc chắn cần thời gian siêu đa thức để giải. Muốn chứng minh một bài toán không thuộc P, cần một cận dưới đủ mạnh; hiện việc chứng minh \(P\ne NP\) vẫn chưa được giải quyết.

## 12. Chứng chỉ YES và câu trả lời NO

Định nghĩa NP bảo đảm rằng mọi đầu vào YES có ít nhất một chứng chỉ được chấp nhận. Với đầu vào NO, bộ kiểm chứng phải từ chối mọi chứng chỉ có độ dài trong giới hạn.

Điều này khác với việc có một chứng chỉ ngắn chứng minh câu trả lời NO. Lớp các bài toán có chứng chỉ đa thức cho các trường hợp NO được gọi là coNP.

Ví dụ, với bài toán SAT:

- Một phép gán thỏa mãn là chứng chỉ ngắn cho câu trả lời YES.
- Một công thức không thỏa được không nhất thiết có một chứng chỉ NO ngắn mà bộ kiểm chứng tất định có thể kiểm tra nhanh theo định nghĩa tương tự.

Không biết liệu \(NP=coNP\) hay không. Ta có \(P\subseteq NP\cap coNP\), vì nếu giải được bài toán trong P thì có thể kiểm chứng cả YES và NO bằng cách tự chạy thuật toán quyết định.

Không nên yêu cầu một bài toán thuộc NP phải có chứng chỉ cho cả hai loại câu trả lời. Chứng chỉ trong định nghĩa NP chỉ được yêu cầu cho trường hợp YES.

## 13. Bộ kiểm chứng phải kiểm tra điều gì?

Một bộ kiểm chứng đúng cần bảo đảm hai chiều:

- Nếu đầu vào YES, tồn tại ít nhất một chứng chỉ làm bộ kiểm chứng chấp nhận.
- Nếu bộ kiểm chứng chấp nhận một chứng chỉ, đầu vào thực sự là YES.

Ví dụ với CLIQUE, chỉ kiểm tra rằng có \(k\) số nguyên trong chứng chỉ là chưa đủ. Bộ kiểm chứng còn phải kiểm tra:

- Các số là chỉ số đỉnh hợp lệ.
- Không có đỉnh bị lặp.
- Mọi cặp đỉnh đều có cạnh nối.

Nếu bỏ một điều kiện, bộ kiểm chứng có thể chấp nhận chứng chỉ không hợp lệ, làm mất tính đúng đắn.

Bộ kiểm chứng cũng không được chạy quá lâu. Nếu nó thử mọi tập con để xác minh chứng chỉ, thời gian có thể là mũ và không đáp ứng định nghĩa NP.

### 13.1. Bộ kiểm chứng không phải thuật toán tìm lời giải

Với CLIQUE, bộ kiểm chứng nhận một danh sách \(k\) đỉnh và kiểm tra danh sách đó có phải clique không. Nó không cần tự tìm danh sách này.

Một thuật toán tìm clique có thể phải xem xét rất nhiều tập đỉnh. Nhưng nếu ai đó đưa ra một clique hợp lệ, việc xác minh nó nhanh hơn nhiều.

Sự khác biệt giữa tìm và kiểm chứng là nền tảng của NP:

- Tìm: phải tạo ra một chứng chỉ hợp lệ khi nó tồn tại.
- Kiểm chứng: chỉ xác nhận một chứng chỉ đã được cung cấp.

Một lời giải có thể dễ kiểm tra nhưng khó tìm; NP mô tả chính xác cấu trúc này.

## 14. Từ bài toán tối ưu sang bài toán quyết định

Nhiều bài toán thực tế yêu cầu tìm một lời giải tốt nhất, chẳng hạn tìm clique lớn nhất hoặc chu trình Hamilton có tổng trọng số nhỏ nhất. P và NP được định nghĩa trực tiếp cho bài toán quyết định, nên ta thường xét phiên bản quyết định tương ứng.

Ví dụ, phiên bản tối ưu của CLIQUE hỏi kích thước clique lớn nhất là bao nhiêu. Phiên bản quyết định hỏi:

> Có clique kích thước ít nhất \(k\) hay không?

Nếu có thuật toán đa thức giải bài toán tối ưu chính xác, ta có thể trả lời phiên bản quyết định bằng cách so sánh giá trị tối ưu với \(k\). Vì vậy thuật toán tối ưu đa thức kéo theo phiên bản quyết định thuộc P.

Ngược lại, một thuật toán quyết định đa thức cho mọi ngưỡng \(k\) có thể được dùng để tìm kích thước clique lớn nhất bằng tìm kiếm nhị phân trên khoảng \(0,\ldots,V\). Tuy nhiên, tìm được giá trị tối ưu không tự động cho ra tập đỉnh đạt giá trị đó; cần thêm cách khôi phục chứng chỉ, thường bằng cách cố định lựa chọn từng bước và gọi bộ quyết định trên các trường hợp còn lại.

## 15. Bảng so sánh P và NP

| Khía cạnh | P | NP |
|---|---|---|
| Ý nghĩa | Giải quyết định trong thời gian đa thức | Kiểm chứng chứng chỉ YES trong thời gian đa thức |
| Mô hình đặc trưng | Máy Turing tất định | Máy Turing không định định hoặc verifier tất định |
| Chứng chỉ | Không cần chứng chỉ ngoài | Có chứng chỉ YES độ dài đa thức |
| Thao tác chính | Tự tìm câu trả lời | Xác minh một chứng chỉ được cung cấp |
| Quan hệ | \(P\subseteq NP\) | Có chứa P; quan hệ \(P=NP\) chưa biết |
| Ví dụ | Reachability, connectivity | SAT, CLIQUE, Hamiltonian Cycle |

Bảng này mô tả định nghĩa của hai lớp, không phải bảng phân loại độ khó thực nghiệm. Một bài toán NP có thể rất nhỏ hoặc có thuật toán thực tế tốt trên nhiều đầu vào; điều đó không tự thay đổi định nghĩa lớp.

## 16. Quy trình chứng minh một bài toán thuộc NP

Khi muốn chứng minh bài toán quyết định \(L\) thuộc NP, hãy thực hiện:

1. **Viết dạng YES/NO.** Xác định chính xác đầu vào nào được xem là YES.
2. **Đề xuất chứng chỉ.** Chứng chỉ phải thể hiện đủ thông tin để xác minh câu trả lời YES.
3. **Giới hạn độ dài.** Chứng minh chứng chỉ có kích thước đa thức theo độ dài đầu vào.
4. **Viết bộ kiểm chứng.** Nêu các bước kiểm tra một chứng chỉ.
5. **Chứng minh completeness.** Với mọi đầu vào YES, tồn tại ít nhất một chứng chỉ được bộ kiểm chứng chấp nhận.
6. **Chứng minh soundness.** Nếu bộ kiểm chứng chấp nhận chứng chỉ, đầu vào phải thực sự là YES.
7. **Phân tích thời gian.** Chứng minh mọi bước kiểm tra chạy trong thời gian đa thức theo kích thước đầu vào và chứng chỉ.
8. **Kiểm tra cách mã hóa.** Bảo đảm chỉ số, số nguyên, danh sách và cấu trúc chứng chỉ được biểu diễn bằng số bit đa thức.
9. **Phân biệt tìm và kiểm chứng.** Không dùng một thuật toán tìm lời giải có thời gian mũ làm bộ kiểm chứng.
10. **Kết luận đúng phạm vi.** Khi các điều kiện trên được thỏa mãn, kết luận \(L\in NP\); điều này chưa chứng minh \(L\) NP-hard hay NP-complete.

## 17. Những lỗi thường gặp

**Hiểu NP là “không đa thức”.** NP là Nondeterministic Polynomial Time; lớp này bao gồm P.

**Nêu chứng chỉ nhưng không giới hạn độ dài.** Chứng chỉ có thể quá dài để đọc trong thời gian đa thức. Phải chứng minh cận đa thức theo kích thước đầu vào.

**Chỉ nói kiểm chứng nhanh mà không viết bộ kiểm chứng.** Cần nêu rõ bộ kiểm chứng nhận gì, kiểm tra điều kiện nào và chạy trong bao lâu.

**Chỉ chứng minh completeness.** Có một chứng chỉ đúng cho đầu vào YES là chưa đủ; cần chứng minh bộ kiểm chứng không chấp nhận nhầm đầu vào NO.

**Nhầm bộ kiểm chứng với thuật toán tìm lời giải.** Bộ kiểm chứng nhận chứng chỉ có sẵn. Nó không phải tự tìm chứng chỉ.

**Cho rằng chứng chỉ phải duy nhất.** Một đầu vào YES có thể có rất nhiều chứng chỉ hợp lệ. Định nghĩa chỉ cần tồn tại ít nhất một chứng chỉ.

**Cho rằng mọi đầu vào NP đều khó.** NP là lớp được định nghĩa bằng khả năng kiểm chứng, không phải nhãn “khó”. P nằm trong NP.

**Dùng kích thước giá trị thay cho số bit.** Một vòng lặp theo giá trị số nguyên có thể là mũ theo độ dài biểu diễn nhị phân.

**Cho rằng NP yêu cầu chứng chỉ cho NO.** Chứng chỉ của NP chỉ được yêu cầu cho đầu vào YES; chứng chỉ NO liên quan đến coNP.

**Kết luận P khác NP vì chưa tìm được thuật toán.** Chưa biết thuật toán đa thức không đồng nghĩa đã chứng minh không tồn tại thuật toán như vậy.

## 18. Bài tập tự luyện

1. Phát biểu định nghĩa P bằng máy Turing tất định và thời gian đa thức.
2. Viết định nghĩa NP bằng bộ kiểm chứng \(V(x,c)\), giới hạn độ dài chứng chỉ và thời gian chạy.
3. Với bài toán CLIQUE, hãy nêu chứng chỉ và chứng minh bộ kiểm chứng chạy trong thời gian đa thức.
4. Với SAT, vì sao một phép gán biến là chứng chỉ cho câu trả lời YES?
5. Với chu trình Hamilton, bộ kiểm chứng phải xác nhận những điều kiện nào?
6. Giải thích vì sao \(P\subseteq NP\) bằng cách xây dựng bộ kiểm chứng cho một bài toán thuộc P.
7. Vì sao NP không có nghĩa là “không đa thức”?
8. Nêu sự khác nhau giữa chứng chỉ YES trong NP và chứng chỉ NO trong coNP.
9. Một chứng chỉ dài \(2^n\) bit nhưng kiểm tra mỗi bit trong thời gian hằng số có đáp ứng định nghĩa NP không? Vì sao?
10. Một thuật toán tìm chứng chỉ mất \(O(2^n)\), nhưng kiểm tra chứng chỉ mất \(O(n^3)\). Bài toán có thể thuộc NP không? Giải thích.
11. Với bài toán tối ưu clique, hãy viết phiên bản quyết định và giải thích mối liên hệ giữa hai phiên bản.
12. Hãy chọn một bài toán quyết định khác, đề xuất chứng chỉ, viết bộ kiểm chứng và chứng minh completeness, soundness cùng thời gian đa thức.

P mô tả các bài toán quyết định có thể giải trong thời gian đa thức; NP mô tả các bài toán mà mọi trường hợp YES đều có chứng chỉ độ dài đa thức được kiểm chứng nhanh. Chứng chỉ làm rõ sự khác biệt giữa tìm lời giải và xác minh lời giải. Quan hệ \(P\subseteq NP\) đã biết, còn câu hỏi liệu \(P=NP\) vẫn mở. Khi chứng minh một bài toán thuộc NP, phải nêu chứng chỉ, giới hạn độ dài, bộ kiểm chứng, tính đầy đủ, tính đúng đắn và thời gian đa thức.
