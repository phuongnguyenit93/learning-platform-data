# Bellman–Ford và số lượt quét cạnh

Bellman–Ford tìm đường đi ngắn nhất từ một đỉnh nguồn đến các đỉnh còn lại trong đồ thị có trọng số, kể cả khi một số cạnh có trọng số âm. Thuật toán lặp việc quét toàn bộ danh sách cạnh và cải thiện khoảng cách tạm thời. Nếu không có chu trình âm đi tới được từ nguồn, sau tối đa \(V-1\) lượt quét đầy đủ, các khoảng cách ngắn nhất đã được xác định; một lượt kiểm tra bổ sung có thể phát hiện chu trình âm có thể đi tới.

Với \(V\) đỉnh và \(E\) cạnh, mỗi lượt quét xử lý \(E\) cạnh. Vì vậy, cận thời gian worst-case là \(O(VE)\), cộng chi phí khởi tạo \(O(V)\). Muốn hiểu cận này, cần phân biệt số lần quét cạnh với số lần một khoảng cách thực sự được cập nhật: một lượt vẫn có thể kiểm tra mọi cạnh dù không có cập nhật nào.

## 1. Bài toán đường đi ngắn nhất một nguồn

Cho đồ thị có hướng có trọng số \(G=(V,E)\). Mỗi cạnh có dạng \(u\rightarrow v\) và trọng số \(w(u,v)\), có thể dương, bằng 0 hoặc âm. Cho đỉnh nguồn \(s\). Mục tiêu là tìm chi phí nhỏ nhất của một đường đi từ \(s\) đến từng đỉnh \(v\).

Ký hiệu:

\[
\delta(s,v)=\text{chi phí đường đi ngắn nhất từ }s\text{ đến }v
\]

Nếu không tồn tại đường đi từ \(s\) đến \(v\), khoảng cách được xem là \(+\infty\).

Một chu trình âm là chu trình có tổng trọng số cạnh âm. Đi vòng thêm một lần làm chi phí đường đi giảm tiếp, nên không tồn tại giá trị nhỏ nhất hữu hạn cho các đỉnh nằm trên chu trình và các đỉnh đi tới được từ chu trình. Bellman–Ford phát hiện được chu trình âm có thể đi tới từ nguồn.

## 2. Nới lỏng cạnh

Gọi \(d[v]\) là ước lượng hiện tại của khoảng cách từ nguồn đến \(v\). Với cạnh \(u\rightarrow v\) có trọng số \(w\), nếu đã biết đường đi đến \(u\), ta có thể tạo một ứng viên đi đến \(v\) với chi phí \(d[u]+w\).

Nếu ứng viên tốt hơn khoảng cách hiện tại, cập nhật:

\[
\text{nếu }d[u]+w<d[v]\text{ thì }d[v]\leftarrow d[u]+w
\]

Khi cập nhật, có thể lưu thêm \(parent[v]\leftarrow u\) để khôi phục đường đi sau này. Nới lỏng một cạnh không nhất thiết làm thay đổi khoảng cách; thuật toán vẫn phải kiểm tra điều kiện.

## 3. Khởi tạo

Ban đầu:

\[
d[s]=0,\qquad d[v]=+\infty\quad(v\ne s)
\]

Mọi giá trị cha được đặt là NIL. Khoảng cách của nguồn bằng 0 vì đường đi rỗng từ nguồn đến chính nó không dùng cạnh nào.

Khi xử lý cạnh \(u\rightarrow v\), chỉ được tính \(d[u]+w(u,v)\) nếu \(d[u]\ne+\infty\). Nếu \(u\) chưa thể đi tới từ nguồn, cạnh đó chưa tạo ra đường đi hợp lệ từ nguồn.

## 4. Thuật toán Bellman–Ford

    function bellman_ford(V, edges, source):
        for each vertex v in V:
            dist[v] = INFINITY
            parent[v] = NIL

        dist[source] = 0

        for pass = 1 to |V| - 1:
            changed = false

            for each edge (u, v, weight) in edges:
                if dist[u] != INFINITY:
                    candidate = dist[u] + weight
                    if candidate < dist[v]:
                        dist[v] = candidate
                        parent[v] = u
                        changed = true

            if not changed:
                break

        for each edge (u, v, weight) in edges:
            if dist[u] != INFINITY and dist[u] + weight < dist[v]:
                return NEGATIVE_CYCLE_REACHABLE

        return (dist, parent)

Danh sách cạnh được lưu dưới dạng các bộ ba \((u,v,w)\). Mỗi lượt quét duyệt qua toàn bộ danh sách một lần. Biến changed cho biết có ít nhất một khoảng cách được cải thiện trong lượt đó.

Nếu một lượt đầy đủ không có cập nhật, các khoảng cách đã ổn định đối với mọi cạnh đi ra từ các đỉnh đã tới được. Thuật toán có thể dừng sớm. Phần kiểm tra cuối cùng duyệt cạnh thêm một lần để phát hiện chu trình âm có thể đi tới.

## 5. Vì sao cần tối đa V−1 lượt?

Một đường đi đơn (simple path) không lặp đỉnh. Trong đồ thị có \(V\) đỉnh, một đường đi đơn có nhiều nhất \(V-1\) cạnh.

Nếu không có chu trình âm đi tới được từ nguồn, một đường đi ngắn nhất có thể chọn là đường đi đơn. Nếu một đường đi lặp lại một đỉnh, phần giữa hai lần xuất hiện tạo thành một chu trình. Chu trình có trọng số không âm có thể bỏ đi mà không làm tăng tổng chi phí. Chu trình âm đi tới được khiến khoảng cách không có giá trị nhỏ nhất hữu hạn và được kiểm tra riêng.

Do đó, khi không có chu trình âm liên quan, luôn tồn tại một đường đi ngắn nhất dùng tối đa \(V-1\) cạnh. Mỗi lượt quét toàn bộ cạnh thực hiện các phép nới lỏng để lan truyền thông tin khoảng cách dọc theo đường đi. Sau \(V-1\) lượt, mọi đường đi đơn từ nguồn đã được xét đủ.

## 6. Mô hình theo số cạnh trên đường đi

Định nghĩa \(D_k(v)\) là chi phí nhỏ nhất của một đường đi từ nguồn \(s\) đến \(v\) dùng không quá \(k\) cạnh.

Trường hợp cơ sở:

\[
D_0(s)=0,\qquad D_0(v)=+\infty\quad(v\ne s)
\]

Với \(k\geq1\):

\[
D_k(v)=\min\left(
D_{k-1}(v),
\min_{(u,v)\in E}\{D_{k-1}(u)+w(u,v)\}
\right)
\]

Nhánh thứ nhất giữ đường đi có không quá \(k-1\) cạnh. Nhánh thứ hai xét đường đi kết thúc bằng một cạnh đi vào \(v\), trong đó phần đường đi trước cạnh cuối có không quá \(k-1\) cạnh.

Triển khai bằng hai mảng cũ và mới sẽ cho chính xác khoảng cách tốt nhất với giới hạn số cạnh tăng thêm một sau mỗi vòng. Đây là phiên bản quy hoạch động đồng bộ.

Bellman–Ford thông dụng cập nhật trực tiếp trên cùng một mảng dist. Vì vậy, một lượt quét có thể truyền thông tin qua nhiều cạnh nếu thứ tự cạnh thuận lợi. Kết quả sau một lượt khi đó có thể tốt hơn \(D_1\); tuy nhiên, cận \(V-1\) lượt vẫn đủ trong mọi thứ tự cạnh.

## 7. Ví dụ: đường đi ngắn nhất cần ba cạnh

Xét đồ thị có bốn đỉnh \(S,A,B,C\) và năm cạnh:

| Cạnh | Trọng số |
|---|---:|
| \(S\rightarrow A\) | 4 |
| \(S\rightarrow B\) | 5 |
| \(A\rightarrow B\) | -2 |
| \(A\rightarrow C\) | 4 |
| \(B\rightarrow C\) | 3 |

Nguồn là \(S\). Đường đi ngắn nhất đến \(C\) là \(S\rightarrow A\rightarrow B\rightarrow C\), có tổng trọng số \(4-2+3=5\). Đường đến \(C\) qua \(A\) hoặc qua \(B\) trực tiếp đều có chi phí 8.

Bảng sau minh họa công thức \(D_k\), với cập nhật đồng bộ từ hàng trước:

| Số cạnh tối đa \(k\) | \(D_k(S)\) | \(D_k(A)\) | \(D_k(B)\) | \(D_k(C)\) |
|---:|---:|---:|---:|---:|
| 0 | 0 | \(\infty\) | \(\infty\) | \(\infty\) |
| 1 | 0 | 4 | 5 | \(\infty\) |
| 2 | 0 | 4 | 2 | 8 |
| 3 | 0 | 4 | 2 | 5 |

Có \(V=4\), nên tối đa \(V-1=3\) cạnh là đủ. Sau hàng \(k=3\), ta có khoảng cách ngắn nhất đến tất cả đỉnh.

## 8. Thứ tự cạnh ảnh hưởng số lượt cập nhật

Với thuật toán cập nhật tại chỗ, thứ tự duyệt cạnh ảnh hưởng việc một đường đi dài được lan truyền nhanh hay chậm.

Nếu thứ tự cạnh là:

    S -> A
    A -> B
    B -> C
    S -> B
    A -> C

thông tin có thể đi từ \(S\) qua \(A\), \(B\), rồi \(C\) ngay trong một lượt quét. Khi đến cạnh \(A\rightarrow B\), khoảng cách của \(A\) đã được cập nhật; khi đến cạnh \(B\rightarrow C\), khoảng cách của \(B\) cũng đã được cải thiện.

Nếu duyệt theo thứ tự:

    B -> C
    A -> C
    A -> B
    S -> B
    S -> A

thì ở lượt đầu, các cạnh đầu danh sách chưa có đầu mút hữu hạn. Chỉ gần cuối lượt, khoảng cách của \(B\) và \(A\) mới được khởi tạo. Lượt tiếp theo mới có thể lan truyền đến \(C\) qua các cạnh đầu danh sách.

Vì thế, số lượt thực tế có thể ít hơn \(V-1\); một lượt có thể tạo nhiều cập nhật hoặc không tạo cập nhật nào. Không thể suy ra số lượt chính xác chỉ từ \(V\) và \(E\); thứ tự cạnh và cấu trúc đồ thị cũng ảnh hưởng. Cận worst-case vẫn là \(V-1\) lượt quét đầy đủ, cộng lượt kiểm tra chu trình âm.

Phiên bản đồng bộ dùng hai mảng không lan truyền qua nhiều cạnh trong cùng một vòng, vì mọi ứng viên của vòng \(k\) chỉ đọc dữ liệu của vòng \(k-1\). Phiên bản tại chỗ thường tiết kiệm một mảng và có thể chạy nhanh hơn trên một số thứ tự cạnh.

## 9. Đếm số lần quét cạnh

Gọi \(E=|E|\) là số cạnh và \(V=|V|\) là số đỉnh. Trong mỗi lượt Bellman–Ford, vòng lặp trong kiểm tra từng cạnh đúng một lần:

\[
\text{Số lần kiểm tra cạnh trong một lượt}=E
\]

Nếu thuật toán chạy đủ \(V-1\) lượt:

\[
\text{Số lần kiểm tra cạnh ở giai đoạn nới lỏng}=(V-1)E
\]

Sau đó, lượt kiểm tra chu trình âm có thể duyệt thêm tối đa \(E\) cạnh. Tổng số lần kiểm tra cạnh bị chặn bởi:

\[
(V-1)E+E=VE
\]

Do đó:

\[
T(V,E)=O(V+E+VE)
\]

Với đồ thị có ít nhất một cạnh, thường viết gọn:

\[
\boxed{T(V,E)=O(VE)}
\]

Điều quan trọng là số lần **kiểm tra** cạnh khác số lần **cập nhật** khoảng cách. Ngay cả khi không có cạnh nào được nới lỏng thành công, một lượt đầy đủ vẫn kiểm tra \(E\) cạnh trước khi kết luận rằng không còn thay đổi.

## 10. Dừng sớm khi không có cập nhật

Biến changed cho phép kết thúc trước khi đủ \(V-1\) lượt. Nếu ít nhất một cạnh cải thiện khoảng cách, tiếp tục lượt sau; nếu không cạnh nào cải thiện, trạng thái đã ổn định và có thể dừng.

Gọi \(r\) là số lượt quét thực tế của giai đoạn nới lỏng. Khi dùng cờ dừng sớm:

\[
T=O(V+rE+E)
\]

Trong đó \(E\) cuối cùng là lượt kiểm tra chu trình âm. Vì \(r\leq V-1\), worst-case vẫn là \(O(VE)\).

Dừng sớm hữu ích khi đồ thị có đường đi ngắn nhất ngắn theo số cạnh, thứ tự cạnh giúp thông tin lan truyền nhanh hoặc khoảng cách ổn định sau ít lượt. Nó không cải thiện cận worst-case: một thứ tự cạnh bất lợi có thể cần gần đủ \(V-1\) lượt.

Nếu một lượt không có cập nhật, không tồn tại cạnh đi ra từ một đỉnh đã tới được có thể tiếp tục cải thiện khoảng cách. Lượt kiểm tra chu trình âm sau đó là bước xác nhận tường minh và có thể giữ nguyên để mã dễ kiểm tra.

## 11. Phát hiện chu trình âm đi tới được từ nguồn

Sau \(V-1\) lượt, nếu vẫn còn cạnh \(u\rightarrow v\) thỏa:

\[
d[u]\ne+\infty
\quad\text{và}\quad
d[u]+w(u,v)<d[v]
\]

thì có thể đi tới một chu trình âm từ nguồn.

Nếu không có chu trình âm đi tới được, mọi khoảng cách ngắn nhất đã có thể đạt được bằng đường đi đơn tối đa \(V-1\) cạnh. Không còn cạnh nào có thể cải thiện một khoảng cách sau số lượt đó. Một cạnh vẫn nới lỏng được chứng tỏ còn một đường đi có thể giảm chi phí bằng cách đi vòng thêm; điều này chỉ có thể xảy ra khi một chu trình âm nằm trên vùng có thể đi tới.

Điều kiện \(d[u]\ne+\infty\) rất quan trọng. Một chu trình âm nằm ở thành phần không thể đi tới từ nguồn không ảnh hưởng đến bài toán đường đi ngắn nhất từ nguồn và không được báo là chu trình âm có thể đi tới.

Nếu phát hiện chu trình âm có thể đi tới, không thể báo khoảng cách ngắn nhất hữu hạn cho các đỉnh nằm trên chu trình và các đỉnh đi tới được từ chu trình. Những đỉnh không bị ảnh hưởng vẫn có thể có khoảng cách hữu hạn. Có thể trả về thông báo có chu trình âm hoặc tiếp tục truy vết nếu ứng dụng cần xác định chu trình cụ thể.

Để tìm một chu trình âm cụ thể, trong lượt kiểm tra bổ sung có thể tiếp tục thực hiện phép nới lỏng, cập nhật mảng cha và ghi nhận đỉnh đích cuối cùng được cải thiện. Từ đỉnh đó, đi ngược theo mảng cha \(V\) lần để chắc chắn vào chu trình, rồi tiếp tục lần theo cha cho đến khi quay lại đỉnh ban đầu. Cách truy vết cần được cài đặt cẩn thận để xử lý trường hợp nhiều cập nhật và chu trình.

## 12. Chu trình âm trong đồ thị không liên quan đến nguồn

Bellman–Ford với một nguồn chỉ phát hiện chu trình âm có thể đi tới từ nguồn. Nếu mục tiêu là phát hiện bất kỳ chu trình âm nào trong toàn đồ thị, có thể thêm một siêu nguồn \(s'\) với cạnh trọng số 0 đến mọi đỉnh rồi chạy Bellman–Ford từ \(s'\). Khi đó mọi thành phần đều có thể đi tới từ siêu nguồn; một chu trình âm ở bất kỳ thành phần nào cũng có thể được phát hiện.

| Mục tiêu | Cách kiểm tra |
|---|---|
| Chu trình âm có thể đi tới từ nguồn \(s\) | Chỉ xét cạnh có đầu \(u\) với \(d[u]\ne\infty\) |
| Chu trình âm ở bất kỳ đâu trong đồ thị | Dùng siêu nguồn nối đến mọi đỉnh hoặc cách tương đương |

Với đồ thị vô hướng, mỗi cạnh thường được biểu diễn thành hai cung ngược chiều. Một cạnh âm khi đó tạo thành chu trình hai cung có tổng trọng số âm, nên bài toán cần được diễn giải theo mô hình cung có hướng tương ứng.

## 13. Độ phức tạp bộ nhớ

Bellman–Ford cần lưu:

- Mảng khoảng cách \(d\): \(O(V)\).
- Mảng cha parent: \(O(V)\), nếu cần khôi phục đường đi.
- Danh sách cạnh: \(O(E)\).
- Một số biến điều khiển vòng lặp: \(O(1)\).

Nếu đồ thị đã được lưu sẵn dưới dạng danh sách cạnh và không tính lại bộ nhớ biểu diễn đầu vào, bộ nhớ phụ của thuật toán là \(O(V)\). Nếu tính cả danh sách cạnh trong tổng bộ nhớ của chương trình, tổng là \(O(V+E)\). Phiên bản đồng bộ theo công thức \(D_k\) dùng thêm một mảng khoảng cách mới, vẫn có bộ nhớ \(O(V)\) ngoài danh sách cạnh.

## 14. Khôi phục đường đi

Khi một cạnh \(u\rightarrow v\) cải thiện \(d[v]\), gán \(parent[v]=u\). Sau khi thuật toán kết thúc mà không phát hiện chu trình âm ảnh hưởng đến đích, có thể lần ngược từ đích:

    function reconstruct_path(parent, source, target):
        path = empty_list()
        current = target

        while current != NIL:
            append(path, current)

            if current == source:
                reverse(path)
                return path

            current = parent[current]

        return NO_PATH

Nếu không có đường đi, chuỗi cha sẽ kết thúc mà không đến nguồn. Nếu đích bị ảnh hưởng bởi chu trình âm có thể đi tới, không tồn tại đường đi ngắn nhất hữu hạn để khôi phục; cần kiểm tra trạng thái chu trình âm trước khi coi mảng cha là một đường đi ngắn nhất hợp lệ.

## 15. Bellman–Ford và Dijkstra

| Tiêu chí | Bellman–Ford | Dijkstra |
|---|---|---|
| Trọng số âm | Hỗ trợ | Không bảo đảm đúng với cạnh âm |
| Chu trình âm đi tới được | Phát hiện được | Không xử lý như kết quả khoảng cách hữu hạn |
| Cơ chế chính | Quét toàn bộ cạnh nhiều lượt | Chọn đỉnh có khoảng cách tạm thời nhỏ nhất |
| Thời gian điển hình | \(O(VE)\) | \(O((V+E)\log V)\) với heap nhị phân và danh sách kề |
| Phát hiện chu trình âm | Có, trong vùng tới được từ nguồn | Không |

Nếu tất cả trọng số không âm, Dijkstra thường hiệu quả hơn. Nếu có cạnh âm hoặc cần kiểm tra chu trình âm có thể đi tới, Bellman–Ford là lựa chọn phù hợp. Không nên chọn thuật toán chỉ dựa trên cận thời gian mà bỏ qua điều kiện trọng số.

## 16. Các tình huống biên cần kiểm tra

- **Đồ thị không có cạnh:** nguồn có khoảng cách 0, các đỉnh khác không tới được.
- **Chỉ có một đỉnh:** không cần lượt nới lỏng; không có cạnh để kiểm tra chu trình.
- **Đỉnh không tới được:** giữ khoảng cách \(+\infty\); không cộng trọng số từ giá trị vô cùng.
- **Cạnh âm nhưng không có chu trình âm:** Bellman–Ford vẫn tìm được khoảng cách ngắn nhất.
- **Chu trình âm không tới được:** không ảnh hưởng kết quả từ nguồn.
- **Chu trình âm tới được:** phát hiện ở lượt kiểm tra sau \(V-1\) lượt; khoảng cách của vùng bị ảnh hưởng không có giá trị hữu hạn nhỏ nhất.
- **Nhiều đường đi cùng chi phí:** phép so sánh nghiêm ngặt nhỏ hơn giữ lại một đường cha đã biết; dùng nhỏ hơn hoặc bằng có thể thay cha liên tục khi có các đường bằng nhau.
- **Tràn số:** kiểu số phải đủ rộng cho tổng trọng số trên đường đi; cần chọn giá trị vô cùng an toàn và kiểm tra trước phép cộng.

## 17. Những lỗi thường gặp khi đếm lượt quét cạnh

**Đếm số cập nhật thay cho số lần kiểm tra.** Một lượt quét kiểm tra mọi cạnh, kể cả khi không có cạnh nào làm thay đổi khoảng cách.

**Cho rằng mỗi lượt chỉ có thể cập nhật đúng một đỉnh.** Một lượt có thể cập nhật nhiều đỉnh; với cập nhật tại chỗ, thông tin còn có thể lan truyền qua nhiều cạnh trong cùng lượt.

**Dùng \(E\) thay cho \(VE\) làm thời gian worst-case.** Thuật toán có thể cần đến \(V-1\) lượt đầy đủ, mỗi lượt kiểm tra \(E\) cạnh.

**Cho rằng luôn phải chạy đủ \(V-1\) lượt.** Cờ changed cho phép dừng khi một lượt đầy đủ không có cập nhật.

**Bỏ qua lượt kiểm tra chu trình âm.** Nếu cần xác định có chu trình âm tới được hay không, phải kiểm tra xem còn cạnh nào nới lỏng được sau giai đoạn chính.

**Báo chu trình âm ở thành phần không tới được từ nguồn.** Kiểm tra một nguồn phải bỏ qua cạnh có đầu \(u\) với \(d[u]=+\infty\).

**Nhầm số lượt với số cạnh trên một đường đi.** \(V-1\) là giới hạn số cạnh của một đường đi đơn; một lượt quét là một lần duyệt danh sách \(E\) cạnh.

**Dùng Bellman–Ford nhưng không kiểm tra tràn số.** Trọng số âm và tổng đường đi lớn có thể làm phép cộng vượt miền biểu diễn.

## 18. Quy trình phân tích Bellman–Ford

1. **Xác định mô hình:** đồ thị có hướng, số đỉnh \(V\), số cạnh \(E\), nguồn \(s\), trọng số có thể âm hay không.
2. **Khởi tạo:** \(d[s]=0\), các đỉnh khác bằng vô cùng, cha bằng NIL.
3. **Nêu thao tác chính:** mỗi cạnh được kiểm tra bằng phép nới lỏng.
4. **Đếm một lượt:** một lượt đầy đủ kiểm tra \(E\) cạnh.
5. **Giải thích giới hạn lượt:** đường đi ngắn nhất đơn có nhiều nhất \(V-1\) cạnh nếu không có chu trình âm liên quan.
6. **Tính chi phí giai đoạn chính:** tối đa \((V-1)E\) lần kiểm tra cạnh.
7. **Xét dừng sớm:** nếu không có cập nhật trong một lượt, có thể kết thúc.
8. **Kiểm tra chu trình âm:** quét cạnh thêm một lần và chỉ xét đầu cạnh đã tới được.
9. **Cộng chi phí:** \(O(V+VE)\), thường viết \(O(VE)\).
10. **Phân tích bộ nhớ:** \(O(V)\) phụ trợ ngoài danh sách cạnh; \(O(V+E)\) nếu tính cả biểu diễn đồ thị.
11. **Kiểm tra trường hợp biên:** đỉnh không tới được, cạnh âm, chu trình âm, đồ thị rỗng và tràn số.

## 19. Bài tập tự kiểm tra

**Bài 1.** Với \(V=6\) đỉnh và \(E=10\) cạnh, số lần kiểm tra cạnh tối đa trong \(V-1\) lượt nới lỏng là bao nhiêu?

Đáp án:

\[
(V-1)E=5\cdot10=50
\]

Chưa tính lượt kiểm tra chu trình âm bổ sung.

**Bài 2.** Nếu tính cả lượt kiểm tra chu trình âm, tổng số lần kiểm tra cạnh tối đa là bao nhiêu trong ví dụ trên?

Đáp án:

\[
(V-1)E+E=VE=6\cdot10=60
\]

**Bài 3.** Vì sao chỉ cần \(V-1\) lượt quét đầy đủ khi không có chu trình âm đi tới được?

Đáp án: Một đường đi ngắn nhất có thể chọn là đường đi đơn; đường đi đơn trên \(V\) đỉnh có tối đa \(V-1\) cạnh.

**Bài 4.** Một cạnh \(u\rightarrow v\) có thể nới lỏng được nhưng \(d[u]=+\infty\). Có được xem đây là bằng chứng của chu trình âm tới được không?

Đáp án: Không. \(u\) chưa tới được từ nguồn nên cạnh đó không thuộc một đường đi bắt đầu tại nguồn; phải bỏ qua.

**Bài 5.** Nếu một lượt quét không có cập nhật, điều đó nói lên điều gì?

Đáp án: Các khoảng cách đã ổn định đối với mọi cạnh từ các đỉnh tới được; những lượt tiếp theo không thể cải thiện thêm. Thuật toán có thể dừng sớm.

**Bài 6.** Vì sao một lượt quét có thể lan truyền qua nhiều cạnh khi dùng mảng cập nhật tại chỗ?

Đáp án: Nếu cạnh tiếp theo trong danh sách sử dụng đỉnh vừa được cập nhật, giá trị mới được dùng ngay trong cùng lượt. Kết quả phụ thuộc thứ tự cạnh, nhưng cận tối đa \(V-1\) lượt vẫn giữ.

## 20. Kết luận

Bellman–Ford giải bài toán đường đi ngắn nhất một nguồn trong đồ thị có trọng số âm, miễn là không có chu trình âm đi tới được làm cho khoảng cách cần tìm không bị chặn dưới. Thuật toán khởi tạo khoảng cách, quét toàn bộ \(E\) cạnh tối đa \(V-1\) lượt và kiểm tra thêm một lượt để phát hiện chu trình âm.

Mỗi lượt quét kiểm tra \(E\) cạnh, nên giai đoạn chính có tối đa \((V-1)E\) lần kiểm tra; lượt phát hiện chu trình âm thêm tối đa \(E\). Tổng thời gian worst-case là \(O(VE)\), còn bộ nhớ phụ là \(O(V)\) ngoài danh sách cạnh. Cờ dừng sớm có thể giảm số lượt thực tế, nhưng không thay đổi cận worst-case. Khi phân tích, cần phân biệt rõ số lượt quét, số lần cập nhật và số cạnh trên đường đi để tránh nhầm lẫn giữa \(E\), \(V-1\) và \(VE\).
