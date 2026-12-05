# Mô hình hóa sự phụ thuộc, kết nối và quyền truy cập

Trong hệ thống phần mềm, các đối tượng hiếm khi tồn tại độc lập. Một mô-đun cần mô-đun khác trước khi có thể biên dịch; hai máy chủ có thể được nối với nhau qua mạng; một người dùng được cấp quyền thông qua vai trò. Những tình huống này đều có thể mô hình hóa bằng **quan hệ** giữa các tập đối tượng. Khi chọn đúng tập nguồn, tập đích và chiều của quan hệ, ta có thể dùng đồ thị, ma trận và phép hợp thành để phân tích phụ thuộc, khả năng kết nối và quyền hiệu lực.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh và toán rời rạc. Mô hình hóa các quan hệ giúp mô tả cấu trúc của hệ thống, tìm đường đi, sắp xếp thứ tự thực hiện và xác định những quyền mà một người dùng có thể sử dụng.

## 1. Mô hình chung bằng quan hệ

Cho hai tập \(A\) và \(B\). Một quan hệ hai ngôi từ \(A\) đến \(B\) là tập con của tích Descartes:

\[
R\subseteq A\times B.
\]

Mỗi cặp \((a,b)\in R\) biểu diễn một liên kết từ đối tượng \(a\) đến đối tượng \(b\). Nếu \(A=B\), quan hệ được gọi là quan hệ trên \(A\). Tùy bài toán, cặp có thứ tự có thể biểu diễn “phụ thuộc vào”, “nối tới”, “theo dõi”, “được cấp quyền” hoặc “chuyển sang”.

Trước khi lập mô hình, cần trả lời ba câu hỏi:

1. Những loại đối tượng nào tham gia? Chúng thuộc tập nào?
2. Một cặp \((a,b)\) có nghĩa chính xác là gì?
3. Chiều của cặp được quy ước ra sao?

Chiều rất quan trọng. Nếu \((x,y)\) có nghĩa “\(x\) phụ thuộc vào \(y\)”, thì cạnh có thể được vẽ từ \(x\) đến \(y\). Nếu muốn đồ thị chỉ theo chiều thực hiện, ta thường vẽ từ đối tượng tiên quyết \(y\) đến đối tượng phụ thuộc \(x\). Cả hai quy ước đều có thể dùng, nhưng phải công bố và giữ nhất quán.

## 2. Mô hình hóa sự phụ thuộc bằng đồ thị có hướng

Một quan hệ phụ thuộc thường được biểu diễn bằng đồ thị có hướng \(G=(V,E)\):

- \(V\) là tập các thành phần, công việc hoặc mô-đun.
- \(E\subseteq V\times V\) là tập các cung phụ thuộc.
- Trong bài học này, quy ước \(u\to v\) nghĩa là **\(u\) phải được hoàn thành trước \(v\)**.

Ví dụ một ứng dụng có các công việc:

- \(D\): chuẩn bị cơ sở dữ liệu.
- \(A\): xây dựng API.
- \(U\): xây dựng giao diện.
- \(T\): kiểm thử tích hợp.

Các quan hệ phụ thuộc:

\[
E=\{(D,A),(A,U),(A,T),(D,T)\}.
\]

Nghĩa là cơ sở dữ liệu phải sẵn sàng trước API; API phải sẵn sàng trước giao diện và kiểm thử tích hợp; cơ sở dữ liệu cũng là điều kiện tiên quyết trực tiếp của kiểm thử tích hợp.

Danh sách cung thể hiện quan hệ trực tiếp. Nếu có đường đi \(D\to A\to U\), ta kết luận \(D\) cũng phải hoàn thành trước \(U\), dù \((D,U)\) không nhất thiết thuộc tập cung trực tiếp.

### Phụ thuộc trực tiếp và phụ thuộc gián tiếp

- **Phụ thuộc trực tiếp:** có cung \((u,v)\in E\), tức \(u\) được khai báo là điều kiện tiên quyết trực tiếp của \(v\).
- **Phụ thuộc gián tiếp:** tồn tại đường đi từ \(u\) đến \(v\) gồm nhiều cung.

Quan hệ “có đường đi từ \(u\) đến \(v\)” là quan hệ đạt tới (reachability). Bao đóng bắc cầu của \(E\) biểu diễn tất cả cặp có đường đi gồm ít nhất một cung. Nếu muốn tính cả đường đi độ dài \(0\), tức mỗi đỉnh đạt tới chính nó, ta dùng bao đóng phản xạ – bắc cầu.

Phân biệt hai loại phụ thuộc này giúp tránh hiểu nhầm rằng mọi cặp đạt tới đều là một liên kết được khai báo trực tiếp.

## 3. Đồ thị không chu trình và thứ tự thực hiện

Nếu quan hệ phụ thuộc không cho phép vòng lặp, đồ thị phải là **đồ thị có hướng không chu trình** (DAG – Directed Acyclic Graph). Trong DAG, không có đường đi có hướng nào bắt đầu và kết thúc tại cùng một đỉnh với ít nhất một cung.

Một thứ tự tuyến tính của các đỉnh được gọi là **thứ tự topo** nếu với mọi cung \(u\to v\), đỉnh \(u\) xuất hiện trước \(v\). Thứ tự này cho phép lập lịch các công việc mà không vi phạm phụ thuộc.

Với ví dụ \(D,A,U,T\), một thứ tự topo hợp lệ là:

\[
D,\ A,\ U,\ T.
\]

Một thứ tự khác cũng có thể hợp lệ:

\[
D,\ A,\ T,\ U.
\]

Vì \(U\) và \(T\) cùng phụ thuộc vào \(A\), thứ tự giữa hai công việc này không bị ràng buộc bởi các cung đã cho.

### Thuật toán sắp xếp topo Kahn

Thuật toán Kahn dùng bậc vào (indegree), tức số cung đi vào mỗi đỉnh:

1. Tính bậc vào của mọi đỉnh.
2. Đưa các đỉnh có bậc vào bằng \(0\) vào hàng đợi.
3. Lấy một đỉnh ra, thêm nó vào thứ tự kết quả.
4. Với mỗi cung đi từ đỉnh vừa lấy ra đến đỉnh kề, giảm bậc vào của đỉnh kề đi \(1\). Nếu bậc vào trở thành \(0\), đưa đỉnh đó vào hàng đợi.
5. Lặp đến khi hàng đợi rỗng.

~~~text
topologicalSort(V, E):
    indegree[v] := 0 for each v in V
    for each edge (u, v) in E:
        indegree[v] := indegree[v] + 1

    ready := queue of all v with indegree[v] = 0
    order := empty list

    while ready is not empty:
        u := ready.removeFront()
        order.append(u)

        for each v in outgoingNeighbors(u):
            indegree[v] := indegree[v] - 1
            if indegree[v] = 0:
                ready.addBack(v)

    if length(order) < length(V):
        report "dependency cycle"
    else:
        return order
~~~

Với biểu diễn danh sách kề, thuật toán chạy trong \(O(|V|+|E|)\): mỗi đỉnh được đưa ra khỏi hàng đợi nhiều nhất một lần và mỗi cung được xử lý một lần. Nếu kết quả chứa ít đỉnh hơn \(|V|\), phần còn lại có chu trình phụ thuộc nên không thể tạo thứ tự topo cho toàn bộ đồ thị.

### Chu trình phụ thuộc

Giả sử có các cung:

\[
A\to B,\quad B\to C,\quad C\to A.
\]

Khi đó \(A\) cần \(B\), \(B\) cần \(C\), còn \(C\) lại cần \(A\). Không có đỉnh nào có thể bắt đầu theo các ràng buộc này. Chu trình thường chỉ ra một đặc tả phụ thuộc không hợp lệ hoặc một nhóm công việc cần được thiết kế lại.

Trong một số mô hình, chu trình có thể mang ý nghĩa hợp lệ, chẳng hạn liên kết hai chiều hoặc quan hệ tương hỗ. Tuy nhiên, với quan hệ tiên quyết yêu cầu thứ tự thực hiện, chu trình ngăn cản việc lập lịch topo.

## 4. Mô hình hóa kết nối bằng đồ thị

Trong mạng máy tính, mạng giao thông hoặc mạng cộng tác, ta quan tâm đối tượng nào có thể liên lạc hoặc đi tới đối tượng nào. Mỗi đối tượng là một đỉnh; liên kết giữa hai đối tượng là một cạnh hoặc cung.

### Kết nối vô hướng

Nếu liên kết hai chiều, ta dùng đồ thị vô hướng \(G=(V,E)\), trong đó mỗi cạnh là một cặp không có thứ tự \(\{u,v\}\). Quan hệ kề có tính đối xứng:

\[
\{u,v\}\in E\iff\{v,u\}\in E.
\]

Hai đỉnh \(u,v\) được gọi là liên thông nếu tồn tại một đường đi nối chúng. Đồ thị là liên thông nếu mọi cặp đỉnh đều liên thông. Nếu đồ thị không liên thông, nó được chia thành các **thành phần liên thông** cực đại.

Ví dụ:

\[
V=\{A,B,C,D,E\},\quad
E=\{\{A,B\},\{B,C\},\{D,E\}\}.
\]

Đồ thị có hai thành phần liên thông: \(\{A,B,C\}\) và \(\{D,E\}\). Trong thành phần đầu, \(A\) và \(C\) liên thông qua đường đi \(A-B-C\), dù không có cạnh trực tiếp giữa chúng.

### Kết nối có hướng

Nếu liên kết có chiều, chẳng hạn một máy chủ gửi dữ liệu đến máy chủ khác hoặc một tài khoản theo dõi tài khoản khác, ta dùng đồ thị có hướng. Khi đó cần phân biệt:

- **Liên thông yếu:** đồ thị trở thành liên thông nếu bỏ hướng các cung.
- **Liên thông mạnh:** với mọi cặp đỉnh \(u,v\), có đường đi có hướng từ \(u\) đến \(v\) và từ \(v\) đến \(u\).

Một đồ thị có hướng có thể liên thông yếu nhưng không liên thông mạnh. Ví dụ các cung \(A\to B\) và \(B\to C\) tạo một đồ thị liên thông yếu, nhưng không có đường đi có hướng từ \(C\) về \(A\).

### Tìm thành phần liên thông bằng BFS hoặc DFS

Với đồ thị vô hướng, có thể tìm các thành phần liên thông bằng cách duyệt BFS hoặc DFS:

~~~text
components(G):
    mark every vertex as unvisited
    result := empty list

    for each vertex s in V:
        if s is unvisited:
            component := BFS_or_DFS(G, s)
            mark all visited vertices
            result.append(component)

    return result
~~~

Mỗi lần bắt đầu từ một đỉnh chưa thăm, thuật toán tìm toàn bộ đỉnh có thể đi tới từ đỉnh đó. Khi quá trình duyệt kết thúc, ta đã thu được một thành phần liên thông. Với danh sách kề, toàn bộ quá trình có độ phức tạp \(O(|V|+|E|)\).

Đối với đồ thị có hướng, BFS/DFS từ một đỉnh chỉ tìm các đỉnh đạt tới theo chiều cung. Để tìm thành phần liên thông mạnh, cần thuật toán chuyên biệt như Kosaraju hoặc Tarjan.

## 5. Mô hình hóa quyền truy cập bằng quan hệ

Hệ thống phân quyền thường có ít nhất ba loại đối tượng:

- \(U\): tập người dùng.
- \(R\): tập vai trò.
- \(P\): tập quyền hoặc hành động được phép.

Thay vì gán mọi quyền trực tiếp cho từng người dùng, ta có thể mô hình hóa hai quan hệ:

\[
Assigned\subseteq U\times R
\]

trong đó \((u,r)\in Assigned\) nghĩa là người dùng \(u\) được gán vai trò \(r\), và:

\[
Grants\subseteq R\times P
\]

trong đó \((r,p)\in Grants\) nghĩa là vai trò \(r\) có quyền \(p\).

Người dùng \(u\) có quyền hiệu lực \(p\) nếu tồn tại ít nhất một vai trò \(r\) mà người dùng được gán và vai trò đó cấp quyền:

\[
(u,p)\in Effective
\iff
\exists r\in R:
(u,r)\in Assigned\land(r,p)\in Grants.
\]

Do đó, quan hệ quyền hiệu lực là hợp thành:

\[
Effective=Grants\circ Assigned.
\]

Phép hợp thành giúp kết hợp hai quan hệ qua tập trung gian \(R\). Điều kiện tồn tại vai trò trung gian chính là phép OR trên các khả năng và phép AND trên hai liên kết cần thiết.

### Ví dụ phân quyền theo vai trò

Cho:

\[
U=\{An,Binh,Chi\},
\quad
R=\{Reader,Editor,Admin\},
\]

\[
P=\{View,Edit,Manage\}.
\]

Quan hệ gán vai trò:

| Người dùng | Vai trò |
|---|---|
| An | Reader |
| Bình | Reader, Editor |
| Chi | Admin |

Quan hệ cấp quyền:

| Vai trò | Quyền |
|---|---|
| Reader | View |
| Editor | View, Edit |
| Admin | View, Edit, Manage |

Từ hai quan hệ trên, ta suy ra:

| Người dùng | Quyền hiệu lực |
|---|---|
| An | View |
| Bình | View, Edit |
| Chi | View, Edit, Manage |

Bình có quyền View vì cả hai vai trò Reader và Editor đều cấp quyền này. Trong quan hệ hiệu lực, một cặp \((Binh,View)\) chỉ cần xuất hiện một lần dù có nhiều vai trò cùng cấp quyền.

## 6. Quyền hiệu lực bằng ma trận Boolean

Khi các tập \(U,R,P\) hữu hạn và có thứ tự, ta có thể biểu diễn hai quan hệ bằng ma trận:

- \(M_A\): ma trận gán vai trò, kích thước \(|U|\times|R|\).
- \(M_G\): ma trận cấp quyền, kích thước \(|R|\times|P|\).

Ma trận quyền hiệu lực được tính bằng tích Boolean:

\[
(M_E)_{ik}
=\bigvee_{j=1}^{|R|}
\big((M_A)_{ij}\land(M_G)_{jk}\big).
\]

Ô \((i,k)\) bằng \(1\) nếu tồn tại ít nhất một vai trò \(j\) được gán cho người dùng \(i\) và cấp quyền \(k\). Phép AND kết hợp hai liên kết qua vai trò; phép OR kiểm tra xem có vai trò phù hợp nào không.

Với thứ tự người dùng \((An,Binh,Chi)\), vai trò \((Reader,Editor,Admin)\), ma trận gán vai trò là:

\[
M_A=
\begin{bmatrix}
1&0&0\\
1&1&0\\
0&0&1
\end{bmatrix}.
\]

Theo thứ tự quyền \((View,Edit,Manage)\), ma trận cấp quyền là:

\[
M_G=
\begin{bmatrix}
1&0&0\\
1&1&0\\
1&1&1
\end{bmatrix}.
\]

Kết quả:

\[
M_E=M_A\odot M_G=
\begin{bmatrix}
1&0&0\\
1&1&0\\
1&1&1
\end{bmatrix},
\]

trong đó \(\odot\) là phép nhân Boolean. Mỗi hàng của \(M_E\) cho biết tập quyền hiệu lực của một người dùng.

## 7. Biểu diễn quyền bằng đồ thị hai phía và đồ thị nhiều tầng

Quan hệ gán vai trò \(Assigned\subseteq U\times R\) có thể được vẽ thành đồ thị hai phía với nhóm đỉnh người dùng và nhóm đỉnh vai trò. Quan hệ \(Grants\subseteq R\times P\) là một đồ thị hai phía khác giữa vai trò và quyền.

Ghép hai lớp quan hệ thành đồ thị nhiều tầng:

~~~text
Người dùng        Vai trò             Quyền

An  --------->  Reader  ---------->  View

Binh -------->  Reader  ---------->  View
  \---------->  Editor  ---------->  View
                         \-------->  Edit

Chi --------->  Admin   ---------->  View
                         \-------->  Edit
                         \-------->  Manage
~~~

Một đường đi từ người dùng đến quyền qua một vai trò cho biết quyền đó có hiệu lực theo mô hình đã định nghĩa. Cách nhìn nhiều tầng làm rõ quyền được kế thừa thông qua vai trò nào và giúp truy vết lý do một quyền xuất hiện.

Nếu hệ thống có thêm quan hệ vai trò kế thừa, chẳng hạn Admin kế thừa quyền của Editor, ta có thể thêm một lớp quan hệ giữa các vai trò. Khi đó cần xác định rõ chiều kế thừa và quy tắc tính bao đóng trước khi tính quyền hiệu lực; không nên tự suy ra quyền kế thừa chỉ từ tên vai trò.

## 8. Truy vấn quan hệ trong cơ sở dữ liệu

Hai quan hệ gán vai trò và cấp quyền có thể được lưu bằng hai bảng liên kết:

~~~sql
CREATE TABLE user_role (
    user_id BIGINT NOT NULL,
    role_id BIGINT NOT NULL,
    PRIMARY KEY (user_id, role_id)
);

CREATE TABLE role_permission (
    role_id BIGINT NOT NULL,
    permission_code VARCHAR(100) NOT NULL,
    PRIMARY KEY (role_id, permission_code)
);
~~~

Quyền hiệu lực của một người dùng có thể được truy vấn bằng phép nối:

~~~sql
SELECT DISTINCT rp.permission_code
FROM user_role AS ur
JOIN role_permission AS rp
  ON rp.role_id = ur.role_id
WHERE ur.user_id = :user_id;
~~~

Phép JOIN tìm vai trò chung giữa hai quan hệ; DISTINCT loại các quyền trùng khi nhiều vai trò cấp cùng một quyền. Truy vấn này là cách triển khai quan hệ hợp thành trong mô hình quan hệ của cơ sở dữ liệu.

Ví dụ trên chỉ mô tả quyền được cấp. Một hệ thống thực tế có thể có quy tắc từ chối rõ ràng, thời hạn quyền, phạm vi tài nguyên hoặc điều kiện theo ngữ cảnh. Khi thêm các quy tắc đó, phải mở rộng mô hình và xác định ưu tiên giữa cấp quyền và từ chối; không thể giả định rằng phép hợp thành đơn giản đã bao phủ mọi chính sách.

## 9. Kết hợp ba mô hình trong một hệ thống

Một nền tảng phần mềm có thể đồng thời chứa cả ba loại quan hệ:

| Nhu cầu | Đối tượng | Quan hệ phù hợp | Câu hỏi có thể trả lời |
|---|---|---|---|
| Phụ thuộc | Mô-đun hoặc công việc | Đồ thị có hướng | Thành phần nào phải hoàn thành trước? Có chu trình không? |
| Kết nối | Máy chủ, nút mạng hoặc địa điểm | Đồ thị vô hướng hoặc có hướng | Hai nút có đường đi không? Mạng có thành phần rời không? |
| Quyền truy cập | Người dùng, vai trò, quyền | Quan hệ hai phía và hợp thành | Người dùng nào có quyền nào? Quyền đến từ vai trò nào? |

Các mô hình có thể cùng tồn tại nhưng không nên gộp thành một quan hệ duy nhất nếu ý nghĩa của các cặp khác nhau. Ví dụ, cạnh “API phụ thuộc Database” không cùng ngữ nghĩa với cạnh “An được gán Reader”. Tách tập đỉnh và quan hệ theo ý nghĩa giúp tránh suy luận sai giữa các miền.

## 10. Quy trình xây dựng và phân tích mô hình

Khi chuyển một tình huống thực tế thành mô hình quan hệ, có thể áp dụng các bước:

1. Xác định các loại đối tượng và tạo tập cho từng loại.
2. Viết định nghĩa rõ ràng cho một cặp thuộc quan hệ.
3. Chọn chiều của cặp hoặc quy ước cạnh; ghi rõ ý nghĩa của mũi tên.
4. Liệt kê các cặp trực tiếp, sau đó chọn biểu diễn bằng danh sách kề, ma trận hoặc bảng.
5. Xác định câu hỏi cần trả lời: thứ tự, đường đi, thành phần liên thông hay quyền hiệu lực.
6. Dùng thuật toán phù hợp: sắp xếp topo cho DAG, BFS/DFS cho khả năng đạt tới, hoặc hợp thành quan hệ để kết hợp các lớp quyền.
7. Kiểm tra trường hợp biên: nút cô lập, tập rỗng, chu trình, người dùng chưa có vai trò hoặc vai trò chưa cấp quyền.
8. Đối chiếu kết quả với định nghĩa ban đầu để bảo đảm chiều và ngữ nghĩa không bị đảo.

## 11. Những nhầm lẫn thường gặp

- **Đảo chiều phụ thuộc:** nếu cung được quy ước từ điều kiện tiên quyết đến công việc cần thực hiện, \(u\to v\) nghĩa là làm \(u\) trước \(v\). Đảo chiều sẽ làm thứ tự topo sai ý nghĩa.
- **Nhầm phụ thuộc trực tiếp với gián tiếp:** có đường đi không có nghĩa là có cung trực tiếp.
- **Coi mọi đồ thị có hướng là DAG:** chỉ đồ thị không có chu trình có hướng mới có thứ tự topo.
- **Nhầm liên thông yếu với liên thông mạnh:** bỏ hướng cung có thể tạo một đồ thị liên thông, nhưng không bảo đảm có đường đi có hướng theo cả hai chiều.
- **Coi liên kết là hai chiều:** trong mạng theo dõi hoặc luồng dữ liệu, \(u\to v\) không tự động suy ra \(v\to u\).
- **Cộng quyền sai cách:** quyền hiệu lực trong mô hình nhiều vai trò cần xét sự tồn tại của vai trò trung gian. Nếu cùng một quyền được cấp qua nhiều vai trò, tập quyền kết quả chỉ chứa quyền đó một lần.
- **Không xác định chính sách từ chối:** mô hình hợp thành cấp quyền chưa tự mô tả cách xử lý các quy tắc từ chối hoặc điều kiện ngữ cảnh.

## 12. Bài tập tự kiểm tra

**Bài 1.** Một dự án có các công việc \(A,B,C,D\), với các phụ thuộc \(A\to B\), \(A\to C\), \(B\to D\), \(C\to D\). Hãy nêu một thứ tự topo hợp lệ.

**Bài 2.** Thêm cung \(D\to A\) vào đồ thị ở Bài 1. Đồ thị còn thứ tự topo không? Giải thích.

**Bài 3.** Một mạng vô hướng có các cạnh \(\{1,2\}\), \(\{2,3\}\), \(\{4,5\}\). Hãy xác định các thành phần liên thông.

**Bài 4.** Một đồ thị có hướng có các cung \(A\to B\) và \(B\to C\). Đồ thị có liên thông yếu không? Có liên thông mạnh không?

**Bài 5.** Có hai người dùng \(An,Binh\), hai vai trò \(Reader,Editor\), và hai quyền \(View,Edit\). An được gán Reader; Bình được gán cả Reader và Editor. Reader cấp View, Editor cấp View và Edit. Hãy xác định quyền hiệu lực của mỗi người dùng.

### Đáp án gợi ý

1. \(A,B,C,D\) là một thứ tự topo hợp lệ. \(A,C,B,D\) cũng hợp lệ vì \(B\) và \(C\) đều chỉ yêu cầu \(A\) hoàn thành trước.
2. Không. Các cung tạo chu trình \(A\to B\to D\to A\), đồng thời có chu trình \(A\to C\to D\to A\). Không thể có thứ tự tuyến tính thỏa mọi cung.
3. Có hai thành phần liên thông: \(\{1,2,3\}\) và \(\{4,5\}\).
4. Đồ thị liên thông yếu vì bỏ hướng ta có đường nối cả ba đỉnh. Nó không liên thông mạnh vì không có đường có hướng từ \(C\) về \(A\).
5. An có quyền View. Bình có quyền View và Edit; View chỉ xuất hiện một lần trong tập quyền hiệu lực dù được cấp bởi hai vai trò.

## Kết luận

Quan hệ cung cấp một mô hình thống nhất để mô tả sự phụ thuộc, kết nối và quyền truy cập. Đồ thị có hướng giúp biểu diễn chiều phụ thuộc và phát hiện chu trình; đồ thị vô hướng và các thuật toán duyệt giúp phân tích thành phần liên thông; quan hệ giữa người dùng, vai trò và quyền có thể kết hợp bằng phép hợp thành để tính quyền hiệu lực. Khi xác định rõ tập đối tượng, ý nghĩa cặp và chiều liên kết, ta có thể chuyển tình huống thực tế thành cấu trúc toán học có thể kiểm tra và xử lý bằng thuật toán.
