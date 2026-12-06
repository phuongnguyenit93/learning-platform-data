# Tô màu đỉnh, tô màu cạnh và các bài toán xung đột

## 1. Mô hình hóa xung đột bằng đồ thị

Trong lập lịch, phân bổ tài nguyên và thiết kế mạng, ta thường phải đặt các công việc vào những nhóm sao cho hai công việc xung đột không được xếp chung. Ví dụ, hai kỳ thi có sinh viên đăng ký trùng nhau không thể diễn ra cùng giờ; hai tác vụ cần dùng chung một thiết bị không thể chạy đồng thời; hai kênh truyền có chung một đầu cuối có thể phải dùng các khe thời gian khác nhau.

Đồ thị cung cấp một mô hình gọn cho loại ràng buộc này. Mỗi đối tượng được biểu diễn bằng một đỉnh, còn một cạnh nối hai đỉnh nếu hai đối tượng tương ứng xung đột. Gán màu cho các đỉnh sao cho hai đỉnh kề nhau nhận màu khác nhau chính là chia các đối tượng thành những nhóm không có xung đột bên trong.

Trong các bài toán khác, đối tượng cần phân lịch có thể nằm trên cạnh của đồ thị. Khi hai công việc tương ứng với hai cạnh có chung một đầu mút không được thực hiện cùng lúc, ta cần tô màu cạnh: hai cạnh kề nhau phải nhận màu khác nhau.

Hai mô hình này dẫn đến hai bài toán cơ bản của lý thuyết đồ thị: **tô màu đỉnh** và **tô màu cạnh**.

## 2. Tô màu đỉnh

### 2.1. Định nghĩa

Cho đồ thị vô hướng \(G=(V,E)\). Một phép tô màu đỉnh là một hàm

\[
c:V\rightarrow\{1,2,\ldots,k\}.
\]

Phép tô màu được gọi là **hợp lệ** nếu với mọi cạnh \(uv\in E\), ta có

\[
c(u)\ne c(v).
\]

Nói cách khác, hai đầu mút của mỗi cạnh phải có màu khác nhau. Một lớp màu là tập các đỉnh cùng nhận một màu; điều kiện tô màu hợp lệ bảo đảm mỗi lớp màu là một tập độc lập, tức không chứa hai đỉnh kề nhau.

Số màu ít nhất cần để tô hợp lệ đồ thị \(G\) được gọi là **số sắc** (*chromatic number*), ký hiệu \(\chi(G)\):

\[
\boxed{\chi(G)=\min\{k:\ G\text{ có phép tô màu đỉnh hợp lệ bằng }k\text{ màu}\}}.
\]

Ta quy ước đồ thị rỗng không có đỉnh có số sắc bằng 0. Với đồ thị có ít nhất một đỉnh và không có cạnh, số sắc bằng 1.

### 2.2. Ví dụ

**Đường đi và chu trình.** Một đường đi có ít nhất một đỉnh có thể tô bằng hai màu luân phiên; nếu đường đi có cạnh thì cần đúng hai màu. Với chu trình \(C_n\):

- Nếu \(n\) chẵn, ta tô luân phiên hai màu và màu ở đỉnh cuối khác màu ở đỉnh đầu, nên \(\chi(C_n)=2\).
- Nếu \(n\) lẻ, tô luân phiên hai màu sẽ khiến hai đỉnh cuối và đầu của chu trình cần cùng màu dù chúng kề nhau. Do đó cần ba màu, và ba màu là đủ: \(\chi(C_n)=3\).

**Đồ thị đầy đủ.** Trong đồ thị đầy đủ \(K_n\), mọi cặp đỉnh phân biệt đều kề nhau. Vì vậy không có hai đỉnh nào được dùng chung màu, suy ra

\[
\chi(K_n)=n.
\]

**Đồ thị hai phía.** Đồ thị hai phía là đồ thị mà tập đỉnh có thể chia thành hai tập \(U,W\) sao cho mọi cạnh đều nối một đỉnh của \(U\) với một đỉnh của \(W\). Tô toàn bộ \(U\) một màu và \(W\) màu còn lại cho ta phép tô hợp lệ. Nếu đồ thị có ít nhất một cạnh thì số sắc bằng 2; nếu không có cạnh và có đỉnh thì số sắc bằng 1.

### 2.3. Liên hệ giữa tô màu hai màu và chu trình lẻ

Một đồ thị vô hướng là hai phía khi và chỉ khi nó không chứa chu trình lẻ. Vì thế, kiểm tra một đồ thị có tô được bằng hai màu hay không tương đương với kiểm tra xem nó có chu trình lẻ hay không.

Có thể hiểu chiều cần thiết như sau: nếu ta tô hai màu hợp lệ, khi đi dọc theo một chu trình, màu phải đổi sau mỗi cạnh. Để quay về đỉnh xuất phát với cùng màu, số lần đổi màu phải chẵn; do đó chu trình phải có độ dài chẵn.

Ngược lại, nếu đồ thị không có chu trình lẻ, ta có thể chọn một đỉnh làm gốc trong mỗi thành phần liên thông và tô màu theo tính chẵn lẻ của khoảng cách từ gốc. Nếu có một cạnh nối hai đỉnh cùng tính chẵn lẻ, hai đường đi ngắn nhất từ gốc đến chúng cùng cạnh đó sẽ tạo ra một chu trình lẻ, mâu thuẫn với giả thiết. Vì vậy cách tô theo chẵn lẻ là hợp lệ.

## 3. Các cận cho số sắc

Việc tìm số sắc chính xác có thể khó, nhưng nhiều cận giúp kiểm tra hoặc giới hạn số màu cần thử.

### 3.1. Cận dưới

Nếu đồ thị chứa một đồ thị đầy đủ \(K_r\) như đồ thị con, thì \(r\) đỉnh của nó đôi một kề nhau và cần \(r\) màu khác nhau. Do đó

\[
\chi(G)\ge \omega(G),
\]

trong đó \(\omega(G)\) là kích thước clique lớn nhất của \(G\).

Một cận dưới khác dựa trên tập độc lập lớn nhất. Nếu \(\alpha(G)\) là số đỉnh lớn nhất của một tập độc lập, mỗi màu chỉ có thể phủ nhiều nhất \(\alpha(G)\) đỉnh. Với \(n=|V|\), ta có

\[
\chi(G)\ge \left\lceil\frac{n}{\alpha(G)}\right\rceil.
\]

### 3.2. Cận trên từ thuật toán tham lam

Gọi \(\Delta(G)\) là bậc lớn nhất của một đỉnh. Xét một thứ tự bất kỳ của các đỉnh và lần lượt tô từng đỉnh bằng màu có chỉ số nhỏ nhất chưa được dùng bởi các láng giềng đã tô. Một đỉnh có nhiều nhất \(\Delta(G)\) láng giềng, nên tại thời điểm tô nó có nhiều nhất \(\Delta(G)\) màu bị cấm. Trong số \(\Delta(G)+1\) màu, luôn còn ít nhất một màu dùng được.

Vì thế thuật toán tham lam luôn tạo được phép tô hợp lệ với không quá

\[
\boxed{\Delta(G)+1}
\]

màu. Đây là cận trên; kết quả thực tế có thể dùng ít màu hơn và phụ thuộc vào thứ tự xử lý đỉnh.

### 3.3. Ví dụ về thứ tự tham lam

Xét đường đi \(v_1-v_2-v_3-v_4\). Nếu xử lý theo thứ tự \(v_1,v_2,v_3,v_4\), thuật toán tham lam có thể dùng hai màu luân phiên:

| Đỉnh | Màu được gán |
|---|---|
| \(v_1\) | 1 |
| \(v_2\) | 2 |
| \(v_3\) | 1 |
| \(v_4\) | 2 |

Với đồ thị này, hai màu là tối ưu vì có cạnh và hai đầu cạnh phải khác màu. Trên đồ thị tổng quát, một thứ tự kém thuận lợi có thể làm thuật toán tham lam dùng nhiều màu hơn số sắc.

## 4. Tô màu cạnh

### 4.1. Định nghĩa

Cho đồ thị vô hướng \(G=(V,E)\). Một phép tô màu cạnh là một hàm

\[
c_E:E\rightarrow\{1,2,\ldots,k\}.
\]

Phép tô màu cạnh hợp lệ nếu mọi cặp cạnh phân biệt có chung đầu mút đều nhận màu khác nhau. Tập các cạnh cùng màu được gọi là một **matching** (tập cạnh đôi một không kề nhau).

Số màu ít nhất cần để tô hợp lệ tất cả các cạnh được gọi là **chỉ số sắc** (*chromatic index*), ký hiệu \(\chi'(G)\):

\[
\boxed{\chi'(G)=\min\{k:\ G\text{ có phép tô màu cạnh hợp lệ bằng }k\text{ màu}\}}.
\]

### 4.2. Cận dưới từ bậc đỉnh

Nếu một đỉnh có bậc \(d\), tất cả \(d\) cạnh kề với đỉnh đó đôi một kề nhau. Chúng phải nhận \(d\) màu khác nhau. Áp dụng cho đỉnh có bậc lớn nhất:

\[
\boxed{\chi'(G)\ge\Delta(G)}.
\]

Một cách hiểu thực tế là tại một đầu mút, không thể có hai công việc gắn với đầu mút đó dùng cùng một khe thời gian nếu chúng xung đột tại tài nguyên ấy.

### 4.3. Các định lý quan trọng

Với đồ thị đơn hữu hạn (không có khuyên và không có cạnh song song), **định lý Vizing** cho biết

\[
\boxed{\Delta(G)\le\chi'(G)\le\Delta(G)+1}.
\]

Vì vậy số màu cạnh của một đồ thị đơn chỉ có thể bằng bậc lớn nhất hoặc lớn hơn đúng một đơn vị. Định lý này không tự cho biết đồ thị cụ thể thuộc trường hợp nào; việc xác định chính xác vẫn có thể cần phân tích thêm.

Với đồ thị hai phía, **định lý tô màu cạnh của Kőnig** cho kết quả mạnh hơn:

\[
\boxed{\chi'(G)=\Delta(G)}.
\]

Kết quả này áp dụng cả cho đồ thị hai phía có cạnh song song nếu không có khuyên. Trong phần lớn mô hình cơ bản, ta làm việc với đồ thị đơn và có thể dùng trực tiếp các định lý nêu trên.

### 4.4. Ví dụ

**Đồ thị sao \(K_{1,3}\).** Đỉnh trung tâm có ba cạnh kề nhau, nên cần ít nhất ba màu. Gán một màu riêng cho mỗi cạnh là đủ, do đó \(\chi'(K_{1,3})=3=\Delta\).

**Chu trình.** Với chu trình chẵn, tô hai màu cạnh luân phiên quanh chu trình là hợp lệ, nên \(\chi'(C_{2r})=2\). Với chu trình lẻ, hai màu luân phiên sẽ khiến cạnh cuối và cạnh đầu cùng màu dù chúng kề nhau; cần ba màu và ba màu là đủ, nên \(\chi'(C_{2r+1})=3\).

**Đồ thị đầy đủ.** Trong \(K_n\), mỗi đỉnh có bậc \(n-1\), nên \(\chi'(K_n)\ge n-1\). Nếu \(n\) chẵn, có thể phân rã các cạnh thành \(n-1\) matching hoàn hảo, vì vậy \(\chi'(K_n)=n-1\). Nếu \(n\) lẻ, mỗi matching có nhiều nhất \((n-1)/2\) cạnh trong khi \(K_n\) có \(n(n-1)/2\) cạnh; do đó cần ít nhất \(n\) màu. Định lý Vizing cho cận trên \(n\), nên \(\chi'(K_n)=n\).

## 5. Phân biệt tô màu đỉnh và tô màu cạnh

| Nội dung | Tô màu đỉnh | Tô màu cạnh |
|---|---|---|
| Đối tượng nhận màu | Đỉnh | Cạnh |
| Khi nào xung đột? | Hai đỉnh có cạnh nối trực tiếp | Hai cạnh có chung đầu mút |
| Một lớp màu hợp lệ là | Tập độc lập | Matching |
| Đại lượng tối thiểu | Số sắc \(\chi(G)\) | Chỉ số sắc \(\chi'(G)\) |
| Cận cơ bản | \(\chi(G)\le\Delta(G)+1\) | \(\chi'(G)\ge\Delta(G)\) |

Có thể chuyển bài toán tô màu cạnh thành bài toán tô màu đỉnh trên **đồ thị đường** \(L(G)\). Mỗi đỉnh của \(L(G)\) đại diện cho một cạnh của \(G\); hai đỉnh trong \(L(G)\) được nối nếu hai cạnh tương ứng của \(G\) có chung đầu mút. Khi đó

\[
\chi'(G)=\chi(L(G)).
\]

Phép chuyển đổi này hữu ích để dùng các thuật toán tô màu đỉnh cho bài toán cạnh, nhưng đồ thị đường có thể có kích thước lớn hơn đồ thị ban đầu.

## 6. Mô hình hóa các bài toán xung đột

### 6.1. Xếp lịch thi

Giả sử có một tập môn thi. Tạo một đỉnh cho mỗi môn. Nối hai môn nếu có ít nhất một sinh viên phải thi cả hai môn. Một màu tương ứng với một ca thi. Tô màu đỉnh hợp lệ bảo đảm không có sinh viên nào phải tham gia hai kỳ thi trong cùng ca.

Ví dụ, có bốn môn \(A,B,C,D\), với các xung đột \(AB, AC, BC, CD\). Đồ thị chứa tam giác \(A,B,C\), nên cần ít nhất ba ca. Ta có thể gán:

| Môn | Ca thi |
|---|---|
| \(A\) | 1 |
| \(B\) | 2 |
| \(C\) | 3 |
| \(D\) | 1 |

Môn \(D\) chỉ xung đột với \(C\), nên có thể xếp cùng ca với \(A\). Lịch dùng ba ca và đạt cận dưới từ tam giác, do đó là tối ưu theo mô hình xung đột đã cho.

### 6.2. Phân bổ tần số

Mỗi máy phát hoặc vùng phủ sóng được biểu diễn bằng một đỉnh. Nối hai đỉnh nếu hai máy phát đủ gần để gây nhiễu khi dùng cùng tần số. Một phép tô màu đỉnh hợp lệ gán các tần số sao cho hai máy phát xung đột dùng tần số khác nhau.

Số sắc là số tần số tối thiểu trong mô hình. Trong hệ thống thật, có thể còn các ràng buộc về băng thông, công suất, vùng phủ hoặc khoảng cách tần số; các điều kiện đó cần được mô hình hóa thêm nếu bài toán yêu cầu.

### 6.3. Lập lịch công việc trên các tài nguyên có chung đầu mút

Giả sử các đỉnh biểu diễn tài nguyên hoặc thiết bị, mỗi cạnh biểu diễn một công việc cần đồng thời hai tài nguyên ở hai đầu mút. Nếu hai công việc dùng chung một tài nguyên không thể chạy cùng lúc, các cạnh chung đầu mút xung đột. Tô màu cạnh gán khe thời gian cho từng công việc.

Ví dụ, trong mạng hình sao có một bộ điều khiển trung tâm nối với ba thiết bị ngoại vi, ba công việc trên ba liên kết đều cần bộ điều khiển. Chúng đôi một xung đột tại đỉnh trung tâm, nên cần ba khe thời gian khác nhau. Điều này đúng với \(\Delta=3\) và \(\chi'=3\).

## 7. Thuật toán kiểm tra và tìm phép tô màu

### 7.1. Kiểm tra tô màu hai màu bằng BFS

Để kiểm tra đồ thị có phải đồ thị hai phía hay không, ta có thể dùng duyệt theo chiều rộng (BFS). Mỗi đỉnh chưa tô được gán màu 0 khi bắt đầu một thành phần liên thông. Khi xét cạnh \(uv\):

- Nếu \(v\) chưa được tô, gán cho \(v\) màu đối lập với \(u\).
- Nếu \(v\) đã có cùng màu với \(u\), phát hiện mâu thuẫn; đồ thị không tô được bằng hai màu.

Phải khởi động BFS từ mọi đỉnh chưa thăm để xử lý cả đồ thị không liên thông. Với danh sách kề, thuật toán chạy trong \(O(|V|+|E|)\) thời gian và \(O(|V|)\) bộ nhớ.

Mã giả:

    twoColor(G):
        color[v] = UNCOLORED for every vertex v

        for each vertex s:
            if color[s] is UNCOLORED:
                color[s] = 0
                enqueue(s)

                while queue is not empty:
                    u = dequeue()
                    for each neighbor v of u:
                        if color[v] is UNCOLORED:
                            color[v] = 1 - color[u]
                            enqueue(v)
                        else if color[v] == color[u]:
                            return false

        return true

Nếu thuật toán trả về true, mảng color là một phép tô hợp lệ bằng tối đa hai màu. Nếu trả về false, đã tồn tại một cạnh có hai đầu mút cùng màu trong quá trình lan truyền, tương ứng với sự tồn tại của chu trình lẻ trong thành phần đang xét.

### 7.2. Tô màu tham lam với nhiều màu

Khi cần một phép tô hợp lệ tổng quát, có thể dùng thuật toán tham lam:

    greedyColor(G, order):
        for each vertex v in order:
            used = colors assigned to already-colored neighbors of v
            color[v] = smallest positive integer not in used
        return color

Thuật toán luôn hợp lệ vì trước khi gán màu cho \(v\), nó loại tất cả màu đang xuất hiện ở các láng giềng đã tô. Cận trên \(\Delta(G)+1\) bảo đảm luôn tìm được màu. Tuy nhiên, thuật toán tham lam không đảm bảo dùng số màu ít nhất.

### 7.3. Độ khó tính toán

Kiểm tra đồ thị có tô được bằng hai màu hay không giải được trong thời gian tuyến tính bằng BFS hoặc DFS. Với \(k\ge3\) là hằng số, bài toán quyết định một đồ thị tổng quát có tô được bằng tối đa \(k\) màu hay không là NP-đầy đủ. Vì vậy, tìm số sắc chính xác cho đồ thị tổng quát có thể rất tốn thời gian khi kích thước đầu vào lớn.

Trong thực tế, người thiết kế thuật toán thường dùng cận dưới, cận trên, thuật toán tham lam, quay lui có cắt tỉa hoặc các thuật toán gần đúng tùy theo yêu cầu về chất lượng lời giải và kích thước đồ thị.

## 8. Quy trình giải bài toán tô màu

Khi chuyển một bài toán xung đột thành bài toán tô màu, hãy kiểm tra theo trình tự:

1. Xác định đối tượng nào là đỉnh và đối tượng nào là cạnh.
2. Viết rõ điều kiện tạo cạnh hoặc điều kiện hai cạnh được xem là kề nhau.
3. Xác định mỗi màu đại diện cho điều gì: ca thi, tần số, máy, kênh hay nhóm tài nguyên.
4. Kiểm tra phép tô có hợp lệ không bằng cách duyệt từng cạnh (với tô màu đỉnh) hoặc từng cặp cạnh kề (với tô màu cạnh).
5. Tìm cận dưới từ clique hoặc bậc đỉnh; tìm cận trên bằng thuật toán tham lam hoặc định lý phù hợp.
6. Nếu cận dưới và cận trên bằng nhau, ta đã chứng minh được số màu tối thiểu. Nếu chưa, cần lập luận hoặc thuật toán bổ sung để xác định tối ưu.
7. Xem xét các ràng buộc thực tế chưa được mô hình hóa, chẳng hạn thời lượng công việc, số lượng tài nguyên hoặc điều kiện ưu tiên.

## 9. Bài tập tự kiểm tra

**Bài 1.** Một chu trình \(C_7\) cần ít nhất bao nhiêu màu để tô đỉnh hợp lệ?

Vì chu trình có độ dài lẻ, hai màu luân phiên không thể khép kín mà vẫn hợp lệ. Ba màu là đủ, nên

\[
\chi(C_7)=3.
\]

**Bài 2.** Một đồ thị hai phía có ít nhất một cạnh và bậc lớn nhất bằng 4. Chỉ số sắc của nó bằng bao nhiêu?

Theo định lý tô màu cạnh của Kőnig cho đồ thị hai phía,

\[
\chi'(G)=\Delta(G)=4.
\]

**Bài 3.** Một đồ thị có clique gồm 5 đỉnh và bậc lớn nhất bằng 6. Ta suy ra được những cận nào cho số sắc?

Clique cho cận dưới \(\chi(G)\ge5\). Thuật toán tham lam cho cận trên \(\chi(G)\le6+1=7\). Do đó

\[
5\le\chi(G)\le7.
\]

Chỉ từ hai dữ kiện này chưa thể kết luận số sắc bằng 5, 6 hay 7.

**Bài 4.** Một mạng hình sao có 6 lá. Nếu mỗi liên kết là một công việc và hai công việc dùng chung bộ điều khiển trung tâm không thể chạy cùng lúc, cần ít nhất bao nhiêu khe thời gian?

Sáu cạnh cùng kề tại đỉnh trung tâm, nên chúng phải có sáu màu khác nhau. Do đó \(\chi'(K_{1,6})=6\), và cần 6 khe thời gian.

Các bài tập lần lượt kiểm tra chu trình lẻ, định lý tô màu cạnh cho đồ thị hai phía, việc kết hợp cận dưới với cận trên và cách diễn giải tô màu cạnh thành lịch tài nguyên.
