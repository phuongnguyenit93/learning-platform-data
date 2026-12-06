# Ghép cặp trong đồ thị hai phía và điều kiện Hall

## 1. Bài toán ghép cặp

Nhiều bài toán phân công có hai nhóm đối tượng. Chẳng hạn, một nhóm sinh viên cần được ghép với các đề tài, nhân viên cần được phân vào ca làm, hoặc tác vụ cần được gán cho máy có đủ khả năng xử lý. Không phải cặp nào cũng hợp lệ: một sinh viên chỉ phù hợp với một số đề tài, một nhân viên chỉ làm được một số ca, và một máy chỉ xử lý được một số loại tác vụ.

Ta mô hình hóa tình huống bằng **đồ thị hai phía**. Một phía chứa các đối tượng cần ghép, phía còn lại chứa các đối tượng được ghép cùng. Một cạnh biểu diễn một cặp có thể ghép. Mục tiêu thường là chọn nhiều cạnh nhất sao cho không có hai cạnh được chọn dùng chung một đỉnh.

Tập cạnh được chọn như vậy gọi là một **matching** (ghép cặp). Điều kiện để ghép được tất cả các đối tượng ở một phía được mô tả chính xác bằng **định lý Hall**.

## 2. Đồ thị hai phía và matching

### 2.1. Đồ thị hai phía

Một đồ thị vô hướng \(G=(X\cup Y,E)\) là **đồ thị hai phía** nếu tập đỉnh được chia thành hai tập rời nhau \(X\) và \(Y\), và mọi cạnh đều nối một đỉnh thuộc \(X\) với một đỉnh thuộc \(Y\). Không có cạnh nối hai đỉnh cùng thuộc \(X\), cũng không có cạnh nối hai đỉnh cùng thuộc \(Y\).

Ta có thể viết tập cạnh dưới dạng các cặp:

\[
E\subseteq X\times Y.
\]

Ví dụ, nếu \(X=\{a,b,c\}\) là ba sinh viên và \(Y=\{1,2,3\}\) là ba đề tài, cạnh \(a1\) nghĩa là sinh viên \(a\) có thể nhận đề tài 1.

### 2.2. Matching

Một tập cạnh \(M\subseteq E\) được gọi là **matching** nếu không có hai cạnh trong \(M\) chung đầu mút. Một đỉnh nằm trên một cạnh được chọn gọi là đỉnh đã được ghép; đỉnh không nằm trên cạnh nào của \(M\) gọi là đỉnh chưa được ghép.

Kích thước của matching là số cạnh được chọn, ký hiệu \(|M|\). Matching có kích thước lớn nhất trong tất cả matching của đồ thị được gọi là **matching cực đại về kích thước** (*maximum matching*). Kích thước lớn nhất đó được ký hiệu \(\nu(G)\).

Cần phân biệt hai khái niệm:

- **Matching tối đại theo quan hệ bao hàm** (*maximal matching*): không thể thêm cạnh nào vào matching hiện tại mà vẫn giữ điều kiện matching.
- **Matching lớn nhất** (*maximum matching*): có số cạnh lớn nhất trong mọi matching của đồ thị.

Mọi matching lớn nhất đều tối đại, nhưng matching tối đại chưa chắc lớn nhất. Ví dụ, trên đường đi ba cạnh \(v_1-v_2-v_3-v_4\), chọn cạnh \(v_2v_3\) tạo matching tối đại có một cạnh; matching \(\{v_1v_2,v_3v_4\}\) có hai cạnh nên lớn hơn.

### 2.3. Matching bão hòa và matching hoàn hảo

Matching \(M\) được gọi là **bão hòa tập \(X\)** nếu mọi đỉnh của \(X\) đều là đầu mút của một cạnh thuộc \(M\). Khi đó mỗi đỉnh \(x\in X\) được ghép với một đỉnh khác nhau của \(Y\), nên cần có \(|M|=|X|\).

Nếu một matching bão hòa cả \(X\) và \(Y\), nó được gọi là **matching hoàn hảo**. Matching hoàn hảo chỉ có thể tồn tại khi \(|X|=|Y|\).

Một matching bão hòa \(X\) đã đủ để giải bài toán phân công tất cả đối tượng ở phía \(X\), ngay cả khi phía \(Y\) có nhiều đỉnh hơn.

## 3. Lân cận của một tập đỉnh và điều kiện Hall

Với tập con \(S\subseteq X\), **tập lân cận** của \(S\), ký hiệu \(N(S)\), là tập tất cả đỉnh ở phía \(Y\) có ít nhất một cạnh nối với một đỉnh trong \(S\):

\[
N(S)=\{y\in Y:\ \exists x\in S,\ xy\in E\}.
\]

Điều kiện Hall phát biểu rằng mỗi nhóm \(S\) ở phía cần ghép phải có đủ số lựa chọn khác nhau ở phía đối diện:

\[
\boxed{|N(S)|\ge |S|\quad\text{với mọi }S\subseteq X.}
\]

Đây là điều kiện kiểm tra toàn cục. Việc mỗi đỉnh riêng lẻ có ít nhất một láng giềng là chưa đủ; nhiều đỉnh có thể cùng chỉ có một lựa chọn và tranh nhau lựa chọn đó.

### 3.1. Định lý Hall

**Định lý Hall.** Cho đồ thị hai phía hữu hạn \(G=(X\cup Y,E)\). Tồn tại một matching bão hòa mọi đỉnh của \(X\) khi và chỉ khi

\[
\boxed{|N(S)|\ge |S|\quad\text{với mọi }S\subseteq X.}
\]

Nếu \(|X|=|Y|\), điều kiện này tương đương với việc đồ thị có matching hoàn hảo.

### 3.2. Vì sao điều kiện là cần thiết?

Giả sử đã có matching bão hòa \(X\). Lấy một tập bất kỳ \(S\subseteq X\). Mỗi đỉnh trong \(S\) được ghép với một đỉnh của \(N(S)\). Do matching không có hai cạnh chung đầu mút, các đỉnh ở \(S\) phải được ghép với các đỉnh khác nhau trong \(N(S)\).

Vì vậy \(N(S)\) phải có ít nhất \(|S|\) đỉnh:

\[
|N(S)|\ge |S|.
\]

Lập luận đúng với mọi tập \(S\), nên điều kiện Hall là cần thiết.

### 3.3. Vì sao điều kiện cũng là đủ?

Ta chứng minh bằng cách xét một matching lớn nhất \(M\). Giả sử điều kiện Hall đúng nhưng \(M\) chưa bão hòa \(X\). Khi đó có một đỉnh \(x_0\in X\) chưa được ghép.

Bắt đầu từ \(x_0\), đi theo các đường xen kẽ: từ phía \(X\) sang phía \(Y\) qua cạnh không thuộc \(M\), rồi từ phía \(Y\) trở lại \(X\) qua cạnh thuộc \(M\). Gọi \(S\) là tập các đỉnh phía \(X\) có thể đến được và \(T\) là tập các đỉnh phía \(Y\) có thể đến được theo quy tắc đó.

Vì \(M\) là matching lớn nhất, không thể có đỉnh chưa ghép nào ở \(T\). Nếu có, đường đi xen kẽ từ \(x_0\) đến đỉnh đó sẽ là một đường tăng (*augmenting path*); đổi trạng thái các cạnh trên đường đi sẽ tăng kích thước matching, mâu thuẫn với tính lớn nhất của \(M\).

Mọi láng giềng của một đỉnh trong \(S\) đều thuộc \(T\). Thật vậy, cạnh không thuộc \(M\) có thể được dùng để đi từ \(S\) sang \(T\); nếu cạnh thuộc \(M\), đầu mút phía \(Y\) chính là đỉnh đã đưa đỉnh phía \(X\) đó vào \(S\). Do đó \(N(S)=T\).

Mỗi đỉnh trong \(T\) đã được ghép và cạnh ghép của nó dẫn đến đúng một đỉnh trong \(S\). Ngược lại, mọi đỉnh trong \(S\) trừ \(x_0\) đều được đi tới từ một đỉnh trong \(T\) qua cạnh ghép. Vì \(x_0\) chưa được ghép, ta có

\[
|S|=|T|+1=|N(S)|+1.
\]

Điều này trái với điều kiện Hall \(|N(S)|\ge |S|\). Mâu thuẫn chứng minh rằng matching lớn nhất phải bão hòa \(X\). Vậy điều kiện Hall là đủ.

## 4. Ví dụ kiểm tra điều kiện Hall

### 4.1. Trường hợp ghép được tất cả

Giả sử \(X=\{a,b,c\}\), \(Y=\{1,2,3\}\), với các tập lân cận:

\[
N(\{a\})=\{1,2\},\quad
N(\{b\})=\{2\},\quad
N(\{c\})=\{2,3\}.
\]

Ta có thể chọn matching

\[
M=\{a1,b2,c3\}.
\]

Matching này bão hòa cả hai phía. Kiểm tra theo điều kiện Hall: tập một đỉnh có ít nhất một láng giềng; các tập hai đỉnh có ít nhất hai láng giềng; tập \(X\) có \(N(X)=\{1,2,3\}\), nên \(|N(X)|=|X|=3\). Điều kiện Hall được thỏa mãn.

### 4.2. Trường hợp không thể ghép tất cả

Giả sử \(X=\{a,b,c\}\), \(Y=\{1,2,3\}\), và

\[
N(\{a\})=\{1\},\quad
N(\{b\})=\{1\},\quad
N(\{c\})=\{2,3\}.
\]

Mỗi đỉnh ở \(X\) đều có ít nhất một láng giềng, nhưng xét tập \(S=\{a,b\}\):

\[
N(S)=\{1\},\qquad |N(S)|=1<2=|S|.
\]

Hai đỉnh \(a,b\) chỉ có chung một lựa chọn là đỉnh 1. Vì vậy không thể ghép cả hai với các đỉnh khác nhau, và không tồn tại matching bão hòa \(X\). Điều kiện Hall phát hiện đúng điểm nghẽn này.

## 5. Đường tăng và thuật toán tìm matching lớn nhất

### 5.1. Đường tăng

Với matching \(M\), một đường đi được gọi là **đường tăng** nếu:

1. Các cạnh trên đường đi luân phiên không thuộc \(M\) và thuộc \(M\).
2. Hai đầu mút của đường đi chưa được ghép.
3. Cạnh đầu tiên và cạnh cuối cùng không thuộc \(M\).

Đường tăng có số cạnh lẻ. Nếu ta bỏ khỏi \(M\) các cạnh thuộc \(M\) trên đường tăng và thêm vào \(M\) các cạnh chưa thuộc \(M\), các đỉnh trên đường đi vẫn chỉ được ghép tối đa một lần, còn số cạnh của matching tăng đúng một.

Ví dụ, trên đường đi \(x_1-y_1-x_2-y_2\), giả sử \(x_2y_1\) là cạnh duy nhất đang thuộc matching. Hai đầu mút \(x_1,y_2\) chưa được ghép. Đổi trạng thái các cạnh trên đường đi sẽ bỏ \(x_2y_1\) và thêm \(x_1y_1,x_2y_2\), làm kích thước matching tăng từ 1 lên 2.

**Bổ đề Berge** cho biết một matching là lớn nhất khi và chỉ khi không còn đường tăng đối với matching đó. Chiều thuận theo lập luận đổi cạnh vừa nêu. Chiều ngược có thể thấy bằng cách xét hiệu đối xứng giữa một matching lớn hơn và matching hiện tại: các thành phần của hợp hai tập cạnh là những đường đi hoặc chu trình xen kẽ; nếu matching mới có nhiều cạnh hơn, phải có ít nhất một thành phần là đường tăng đối với matching hiện tại.

### 5.2. Thuật toán đường tăng

Ý tưởng cơ bản là bắt đầu với matching rỗng. Với mỗi đỉnh \(x\in X\) chưa được ghép, tìm một đường tăng bắt đầu từ \(x\). Nếu tìm thấy, đảo trạng thái các cạnh trên đường đi. Lặp lại cho đến khi không còn đường tăng.

Mã giả dùng mảng **matchY** để lưu đỉnh phía \(X\) đang ghép với từng đỉnh phía \(Y\):

~~~text
augment(x):
    for each y in neighbors[x]:
        if y has not been visited in this search:
            mark y as visited
            if matchY[y] is empty or augment(matchY[y]):
                matchY[y] = x
                return true
    return false

maximumMatching(G):
    matchY[y] = empty for every y in Y
    size = 0

    for each x in X:
        clear visitedY
        if augment(x):
            size = size + 1

    return matchY, size
~~~

Mỗi lần gọi augment(x) cố gắng tìm một đường tăng bắt đầu từ x. Nếu đỉnh y đã được ghép với một đỉnh x', thuật toán thử tìm đường khác để ghép x'; nếu thành công, y được giải phóng để ghép với x. Mảng visitedY phải được làm mới cho mỗi lần tìm đường tăng để tránh lặp vô hạn trong một lượt tìm kiếm.

Với cách cài đặt DFS đơn giản này, mỗi lượt tìm kiếm có thể duyệt \(O(|E|)\) cạnh và có tối đa \(|X|\) lượt thành công hoặc thất bại. Độ phức tạp tổng quát là

\[
O(|X|\cdot |E|).
\]

Thuật toán Hopcroft–Karp cải thiện hiệu năng bằng cách tìm đồng thời nhiều đường tăng ngắn nhất trong mỗi pha, đạt độ phức tạp \(O(|E|\sqrt{|V|})\) cho đồ thị hai phía. Trong bài toán vừa và nhỏ, thuật toán DFS đường tăng thường đủ dễ triển khai và giải thích.

### 5.3. Dùng kết quả matching để kiểm tra Hall

Định lý Hall lượng hóa một điều kiện cho mọi tập con \(S\subseteq X\), nên việc liệt kê tất cả tập con có thể tốn thời gian theo cấp số mũ. Trong thực hành, ta thường tìm matching lớn nhất:

- Nếu kích thước matching bằng \(|X|\), matching bão hòa \(X\) tồn tại và điều kiện Hall được thỏa mãn.
- Nếu kích thước matching nhỏ hơn \(|X|\), không có matching bão hòa \(X\), nên theo định lý Hall tồn tại một tập \(S\subseteq X\) vi phạm điều kiện.

Thuật toán đường tăng có thể được mở rộng để truy vết các đỉnh đạt được sau khi kết thúc. Từ một đỉnh chưa ghép ở phía \(X\), đi theo các cạnh xen kẽ để tìm tập \(S\) và \(N(S)\) làm chứng cho sự vi phạm Hall.

## 6. Ứng dụng trong phân công

### 6.1. Phân công nhân viên vào ca

Giả sử \(X\) là tập nhân viên, \(Y\) là tập ca làm. Nối nhân viên với ca mà họ có thể làm. Một matching bão hòa \(X\) phân mỗi nhân viên vào một ca phù hợp và không phân hai nhân viên vào cùng một ca nếu mô hình yêu cầu mỗi ca chỉ nhận tối đa một người.

Nếu một nhóm \(S\) nhân viên chỉ có thể làm trong một tập ca \(N(S)\) nhỏ hơn số người trong nhóm, không thể phân công tất cả. Điều kiện Hall giúp phát hiện nhóm gây thiếu ca.

### 6.2. Ghép sinh viên với đề tài

Cho mỗi sinh viên một đỉnh ở phía \(X\), mỗi đề tài một đỉnh ở phía \(Y\). Cạnh biểu diễn sinh viên có đủ điều kiện hoặc mong muốn nhận đề tài đó. Nếu cần mỗi sinh viên nhận đúng một đề tài và mỗi đề tài chỉ giao cho tối đa một sinh viên, ta cần matching bão hòa \(X\).

Nếu số đề tài bằng số sinh viên, matching bão hòa \(X\) cũng là matching hoàn hảo. Nếu số đề tài nhiều hơn, có thể còn đề tài chưa được giao.

### 6.3. Ghép việc với máy

Trong hệ thống xử lý, \(X\) có thể là tập tác vụ và \(Y\) là tập máy. Một cạnh nối tác vụ với máy có thể chạy tác vụ đó. Matching bão hòa \(X\) cho biết mọi tác vụ đều có thể được gán cho một máy riêng biệt theo các khả năng đã mô hình hóa.

Điều kiện Hall đặc biệt hữu ích khi cần kiểm tra xem có một nhóm tác vụ cùng bị giới hạn vào quá ít máy hay không. Tuy nhiên, matching cơ bản chỉ mô hình hóa ràng buộc một tác vụ trên mỗi máy trong một lượt; nếu máy có nhiều lõi, tác vụ có thời lượng khác nhau hoặc có yêu cầu tải, cần mở rộng mô hình.

## 7. Các biến thể và giới hạn của điều kiện Hall

### 7.1. Khi hai phía có kích thước khác nhau

Nếu \(|X|<|Y|\), Hall vẫn kiểm tra được khả năng ghép bão hòa toàn bộ \(X\). Không cần mọi đỉnh của \(Y\) phải được ghép. Nếu \(|X|>|Y|\), không thể có matching bão hòa \(X\), vì một matching không thể dùng nhiều hơn \(|Y|\) đỉnh ở phía \(Y\).

Nếu mục tiêu là ghép bão hòa \(Y\), ta áp dụng điều kiện Hall với vai trò hai phía đổi cho nhau: với mọi \(R\subseteq Y\), cần \(|N(R)|\ge|R|\).

### 7.2. Matching có trọng số

Trong một số bài toán, nhiều matching cùng bão hòa \(X\) nhưng có chi phí hoặc điểm phù hợp khác nhau. Khi đó ta cần **matching trọng số**: gán trọng số cho cạnh và tìm matching bão hòa \(X\) có tổng trọng số nhỏ nhất hoặc lớn nhất.

Điều kiện Hall chỉ trả lời có tồn tại matching bão hòa hay không. Nó không chọn matching có chi phí tối ưu. Các bài toán tối ưu này thường được giải bằng thuật toán Hungarian cho bài toán phân công cân bằng hoặc các thuật toán luồng chi phí nhỏ nhất trong mô hình tổng quát.

### 7.3. Ghép nhiều đối tượng cho một đối tượng

Matching cơ bản giới hạn mỗi đỉnh xuất hiện trong nhiều nhất một cạnh được chọn. Nếu một máy có thể nhận tối đa \(b\) tác vụ, ta cần mô hình sức chứa (capacity) hoặc mạng luồng. Không thể áp dụng nguyên xi định lý Hall cho matching một-một nếu chưa chuyển đổi mô hình.

## 8. Quy trình giải bài toán ghép cặp

Khi gặp một bài toán ghép cặp, hãy thực hiện theo các bước:

1. Chia đối tượng thành hai phía \(X\) và \(Y\); xác định rõ một cạnh biểu diễn cặp nào được phép ghép.
2. Xác định mục tiêu là tìm matching lớn nhất, matching bão hòa \(X\), matching hoàn hảo hay matching có tổng trọng số tối ưu.
3. Nếu cần kiểm tra khả năng bão hòa \(X\), viết điều kiện Hall \(|N(S)|\ge|S|\) cho mọi \(S\subseteq X\).
4. Với đồ thị nhỏ, có thể tìm một tập \(S\) vi phạm Hall để chứng minh không thể ghép tất cả.
5. Với đồ thị lớn, dùng thuật toán đường tăng hoặc Hopcroft–Karp để tìm matching lớn nhất.
6. Kiểm tra kích thước matching: bằng \(|X|\) nghĩa là đã ghép được mọi đỉnh phía \(X\); nhỏ hơn \(|X|\) nghĩa là không thể.
7. Nếu có trọng số, sức chứa hoặc ràng buộc nhiều lượt, chọn mô hình tối ưu hoặc luồng phù hợp thay cho matching cơ bản.

## 9. Bài tập tự kiểm tra

**Bài 1.** Cho \(X=\{a,b,c\}\), \(Y=\{1,2,3,4\}\), với \(N(a)=\{1,2\}\), \(N(b)=\{2,3\}\), \(N(c)=\{3,4\}\). Có matching bão hòa \(X\) không?

Có. Chẳng hạn

\[
M=\{a1,b2,c3\}
\]

là matching bão hòa \(X\). Đỉnh 4 ở phía \(Y\) có thể chưa được ghép.

**Bài 2.** Cho \(X=\{p,q,r\}\), \(Y=\{1,2,3\}\), với \(N(p)=\{1\}\), \(N(q)=\{1\}\), \(N(r)=\{2,3\}\). Hãy chỉ ra tập vi phạm Hall.

Chọn \(S=\{p,q\}\). Khi đó \(N(S)=\{1\}\), nên \(|N(S)|=1<2=|S|\). Không tồn tại matching bão hòa \(X\).

**Bài 3.** Một matching có 4 cạnh trong đồ thị hai phía với \(|X|=5\). Có thể kết luận gì về khả năng ghép bão hòa \(X\)?

Matching này chưa bão hòa \(X\), nhưng chưa đủ để kết luận không tồn tại matching bão hòa khác. Cần tìm matching lớn nhất. Nếu matching lớn nhất vẫn chỉ có 4 cạnh thì không thể bão hòa \(X\), và định lý Hall bảo đảm tồn tại tập con vi phạm điều kiện.

**Bài 4.** Vì sao chỉ kiểm tra mỗi đỉnh của \(X\) có ít nhất một láng giềng vẫn chưa đủ để kết luận có matching bão hòa \(X\)?

Nhiều đỉnh có thể cùng phụ thuộc vào một số lựa chọn quá ít. Điều kiện Hall kiểm tra mọi tập con \(S\), bảo đảm nhóm đó có ít nhất \(|S|\) láng giềng khác nhau để ghép.

Các bài tập lần lượt kiểm tra cách dựng matching, nhận diện tập vi phạm Hall, phân biệt matching bất kỳ với matching lớn nhất và hiểu lý do cần điều kiện cho mọi tập con.
