# Sắp xếp tôpô bằng bậc vào và hàng đợi

Khi một công việc chỉ được bắt đầu sau khi một số công việc khác hoàn tất, ta có thể biểu diễn các quan hệ phụ thuộc bằng đồ thị có hướng. Sắp xếp tôpô tạo ra một thứ tự thực hiện sao cho mọi công việc đứng trước các công việc phụ thuộc vào nó.

Một cách xây dựng thứ tự này là thuật toán Kahn. Thuật toán duy trì bậc vào của từng đỉnh và dùng hàng đợi để xử lý các đỉnh chưa còn phụ thuộc. Mỗi đỉnh được đưa vào hàng đợi khi tất cả các đỉnh đi trước nó đã được xử lý. Cách làm này vừa tạo ra thứ tự tôpô, vừa phát hiện được đồ thị có chu trình hay không.

## 1. Bài toán sắp xếp tôpô

Cho đồ thị có hướng \(G=(V,E)\). Một thứ tự các đỉnh là một hoán vị:

\[
v_1, v_2, \ldots, v_{|V|}
\]

Thứ tự đó là **thứ tự tôpô** nếu với mọi cạnh có hướng \(u \rightarrow v\), đỉnh u xuất hiện trước đỉnh v trong hoán vị.

Nếu cạnh \(u \rightarrow v\) biểu diễn rằng công việc u phải hoàn tất trước công việc v, thứ tự tôpô là một lịch thực hiện hợp lệ.

Chỉ đồ thị có hướng không chu trình (DAG — Directed Acyclic Graph) mới có thứ tự tôpô. Một DAG có thể có nhiều thứ tự tôpô khác nhau vì một số đỉnh không phụ thuộc trực tiếp hoặc gián tiếp vào nhau.

Ví dụ, nếu có các cạnh A → C và B → C, thì A và B đều phải đứng trước C, nhưng A và B có thể xuất hiện theo một trong hai thứ tự.

## 2. Bậc vào và ý nghĩa của đỉnh sẵn sàng

**Bậc vào** của đỉnh v, ký hiệu indegree(v), là số cạnh đi vào v:

\[
indegree(v) = |\{e \in E : đích(e)=v\}|
\]

Trong mô hình phụ thuộc, mỗi cạnh đi vào v đại diện cho một điều kiện tiên quyết chưa được hoàn tất. Vì thế:

Trong lúc thuật toán chạy, indegree[v] được cập nhật để biểu thị số cạnh đi vào v còn lại từ các đỉnh chưa được xử lý.

- Nếu indegree(v) > 0, vẫn còn ít nhất một đỉnh tiền nhiệm chưa được xử lý.
- Nếu indegree(v) = 0, không còn tiền nhiệm nào chưa được xử lý; v có thể được chọn tiếp theo.

Khi xử lý một đỉnh u, thuật toán xem từng cạnh \(u \rightarrow v\) và giảm bậc vào còn lại của v đi một đơn vị. Khi bậc vào của v giảm về 0, tất cả tiền nhiệm của v đã được xử lý và v trở thành đỉnh sẵn sàng.

Cần phân biệt bậc vào ban đầu với bậc vào còn lại trong quá trình chạy. Thuật toán thường tạo một mảng indegree từ đồ thị ban đầu, sau đó cập nhật mảng này khi xử lý từng cạnh.

## 3. Ý tưởng thuật toán Kahn

Thuật toán Kahn sử dụng hàng đợi Q chứa các đỉnh hiện có bậc vào còn lại bằng 0.

Quy trình gồm bốn bước:

1. Tính bậc vào ban đầu cho mọi đỉnh.
2. Đưa tất cả đỉnh có bậc vào bằng 0 vào hàng đợi.
3. Lặp khi hàng đợi chưa rỗng: lấy một đỉnh u ra, thêm u vào kết quả, rồi duyệt các cạnh đi ra từ u để giảm bậc vào của các đỉnh kề.
4. Khi bậc vào của một đỉnh kề giảm về 0, đưa đỉnh đó vào hàng đợi.

Sau khi hàng đợi rỗng, nếu kết quả chứa đủ \(|V|\) đỉnh thì đó là một thứ tự tôpô. Nếu còn đỉnh chưa được đưa vào kết quả, đồ thị có chu trình.

Điều quan trọng là thuật toán chỉ đưa một đỉnh vào hàng đợi đúng thời điểm mọi tiền nhiệm của nó đã được xử lý.

## 4. Giả mã và cài đặt

Với biểu diễn danh sách kề, có thể viết thuật toán như sau:

~~~text
topologicalSort(G):
    for mỗi đỉnh v:
        indegree[v] = 0

    for mỗi cạnh u -> v:
        indegree[v] = indegree[v] + 1

    Q = hàng đợi rỗng

    for mỗi đỉnh v:
        if indegree[v] == 0:
            enqueue(Q, v)

    order = danh sách rỗng

    while Q không rỗng:
        u = dequeue(Q)
        thêm u vào order

        for mỗi v trong adjacency[u]:
            indegree[v] = indegree[v] - 1

            if indegree[v] == 0:
                enqueue(Q, v)

    if length(order) == số đỉnh:
        return order
    else:
        báo đồ thị có chu trình
~~~

Một cài đặt Python minh họa:

~~~python
from collections import deque

def topological_sort(vertices, edges):
    vertices = list(vertices)
    adjacency = {v: [] for v in vertices}
    indegree = {v: 0 for v in vertices}

    for u, v in edges:
        adjacency[u].append(v)
        indegree[v] += 1

    queue = deque(
        v for v in vertices
        if indegree[v] == 0
    )
    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adjacency[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)

    if len(order) != len(vertices):
        return None

    return order
~~~

Hàm trả về một thứ tự tôpô nếu đồ thị là DAG và trả về None nếu đồ thị có chu trình. Danh sách vertices phải chứa đầy đủ các đỉnh, không trùng lặp, kể cả đỉnh không có cạnh vào hoặc cạnh ra; các nhãn đỉnh cần có thể dùng làm khóa của từ điển. Chuyển vertices thành list giúp hàm dùng được cả khi đầu vào ban đầu là một iterator. Mỗi cạnh trong edges được tính đúng một lần khi xây dựng bậc vào và được xử lý đúng một lần khi duyệt danh sách kề.

Trong cài đặt thực tế, nên xác thực rằng hai đầu mút của mỗi cạnh đều thuộc tập vertices. Nếu đầu vào có cạnh song song, mỗi cạnh phải được tính vào bậc vào và được giảm tương ứng khi duyệt; cách xử lý này vẫn đúng vì mỗi bản sao cạnh đại diện cho một quan hệ được ghi nhận. Một cạnh tự nối \(v \rightarrow v\) tạo chu trình và khiến v không thể có bậc vào còn lại bằng 0 nếu chưa có cách loại bỏ cạnh đó.

## 5. Ví dụ chạy từng bước

Xét đồ thị gồm sáu đỉnh:

\[
V=\{A,B,C,D,E,F\}
\]

và các cạnh:

\[
E=\{A\rightarrow C,\ B\rightarrow C,\ B\rightarrow D,\
C\rightarrow E,\ D\rightarrow E,\ E\rightarrow F\}
\]

Bậc vào ban đầu:

| Đỉnh | Các đỉnh đi vào | Bậc vào |
|---|---|---:|
| A | Không có | 0 |
| B | Không có | 0 |
| C | A, B | 2 |
| D | B | 1 |
| E | C, D | 2 |
| F | E | 1 |

Ban đầu hàng đợi có thể là Q = [A, B]. Giả sử dùng hàng đợi FIFO và thứ tự thêm các đỉnh ban đầu là A rồi B.

| Bước | Đỉnh lấy ra | Thay đổi bậc vào | Hàng đợi sau bước | Kết quả |
|---:|---|---|---|---|
| 1 | A | C: 2 → 1 | [B] | A |
| 2 | B | C: 1 → 0; D: 1 → 0 | [C, D] | A, B |
| 3 | C | E: 2 → 1 | [D] | A, B, C |
| 4 | D | E: 1 → 0 | [E] | A, B, C, D |
| 5 | E | F: 1 → 0 | [F] | A, B, C, D, E |
| 6 | F | Không có cạnh đi ra | [] | A, B, C, D, E, F |

Thuật toán xử lý đủ sáu đỉnh, nên một thứ tự tôpô thu được là:

\[
A,\ B,\ C,\ D,\ E,\ F
\]

Kiểm tra các cạnh: A và B đứng trước C; B đứng trước D; C và D đứng trước E; E đứng trước F. Vì vậy mọi quan hệ phụ thuộc đều được tôn trọng.

Nếu ban đầu hàng đợi chứa B trước A, hoặc thuật toán chọn D trước C khi cả hai đã sẵn sàng, kết quả có thể khác nhưng vẫn hợp lệ. Thứ tự tôpô không nhất thiết duy nhất.

## 6. Vì sao thuật toán đúng?

Có thể chứng minh bằng bất biến và hai nhận xét về DAG.

**Bất biến của hàng đợi:** mọi đỉnh trong Q có bậc vào còn lại bằng 0. Bậc vào còn lại đếm số cạnh đi vào từ các đỉnh chưa được xử lý. Do đó, khi lấy u ra khỏi Q, mọi đỉnh có cạnh đi vào u đều đã xuất hiện trong kết quả.

Khi thêm u vào order, mọi tiền nhiệm của u đã đứng trước u. Vì vậy việc chọn u không vi phạm bất kỳ cạnh nào đi vào u.

Sau khi xử lý u, thuật toán giảm bậc vào của từng đỉnh v có cạnh \(u \rightarrow v\). Nếu bậc vào của v trở thành 0, tất cả tiền nhiệm của v đã được xử lý, nên việc đưa v vào Q bảo toàn bất biến.

**Nếu thuật toán xử lý đủ đỉnh:** với mỗi cạnh \(u \rightarrow v\), bậc vào của v chỉ giảm do xử lý các đỉnh có cạnh đi vào v. v chỉ được đưa vào Q khi tất cả các cạnh đi vào đã được xử lý. Vì vậy u phải được xử lý trước khi v được lấy ra. Mọi cạnh đều có đầu nguồn đứng trước đầu đích, nên order là thứ tự tôpô.

**Nếu đồ thị là DAG:** mọi đồ thị có hướng hữu hạn, không rỗng và không chu trình đều có ít nhất một đỉnh bậc vào bằng 0. Nếu mọi đỉnh đều có bậc vào dương, ta có thể lần ngược theo một cạnh đi vào từ mỗi đỉnh. Vì số đỉnh hữu hạn, một đỉnh sẽ lặp lại, tạo thành chu trình, mâu thuẫn với giả thiết DAG.

Sau khi loại bỏ một đỉnh bậc vào 0 và các cạnh đi ra từ nó, phần đồ thị còn lại vẫn không có chu trình. Lặp lại lập luận này cho đến khi không còn đỉnh, ta thấy thuật toán có thể xử lý toàn bộ đỉnh của DAG.

Hai nhận xét trên cho ta kết luận: Kahn trả về thứ tự tôpô khi và chỉ khi đồ thị không có chu trình.

## 7. Phát hiện chu trình và diễn giải phần còn lại

Khi hàng đợi rỗng, có hai khả năng:

- Nếu đã xử lý \(|V|\) đỉnh, đồ thị là DAG và order là thứ tự tôpô.
- Nếu đã xử lý ít hơn \(|V|\) đỉnh, đồ thị có chu trình.

Tại thời điểm dừng, mọi đỉnh chưa xử lý có bậc vào còn lại lớn hơn 0. Mỗi đỉnh trong phần đồ thị còn lại có ít nhất một tiền nhiệm cũng chưa được xử lý. Nếu lần theo các cạnh đi vào trong phần còn lại, vì số đỉnh hữu hạn nên cuối cùng sẽ gặp lại một đỉnh đã đi qua. Đoạn đường đó chứa một chu trình có hướng.

Không nên kết luận rằng mọi đỉnh còn lại đều nằm trên chu trình. Một đỉnh có thể không thuộc chu trình nhưng phụ thuộc vào một đỉnh nằm trên chu trình, nên nó cũng không bao giờ đạt bậc vào bằng 0. Ví dụ, nếu có chu trình A → B → A và thêm cạnh B → C, cả A, B và C đều có thể còn lại sau khi Kahn dừng, dù C không nằm trên chu trình.

Kahn cho biết có chu trình nhưng không nhất thiết trả về đường đi cụ thể tạo thành chu trình. Nếu cần thông báo một chu trình để gỡ lỗi, có thể chạy DFS hoặc thuật toán tìm thành phần liên thông mạnh trên phần đỉnh còn lại để truy vết.

## 8. Phân tích thời gian và bộ nhớ

Giả sử đồ thị được lưu bằng danh sách kề.

- Khởi tạo bậc vào cho V đỉnh tốn O(V).
- Duyệt E cạnh để tính bậc vào tốn O(E).
- Duyệt V đỉnh để đưa các nguồn ban đầu vào hàng đợi tốn O(V).
- Mỗi đỉnh được đưa vào hàng đợi tối đa một lần và lấy ra tối đa một lần, nên tổng thao tác hàng đợi là O(V).
- Mỗi cạnh được xét đúng một lần khi xử lý danh sách kề của đỉnh nguồn, nên tổng số lần giảm bậc vào là O(E).

Do đó:

\[
T(V,E) = O(V+E)
\]

Bộ nhớ phụ gồm mảng hoặc ánh xạ bậc vào O(V), hàng đợi O(V) và danh sách kết quả O(V). Nếu tính cả biểu diễn danh sách kề của đồ thị, tổng bộ nhớ là O(V+E); nếu đồ thị đã được lưu sẵn và chỉ tính phần phụ trợ, bộ nhớ thêm là O(V).

Nếu dùng ma trận kề, việc tìm các đỉnh kề của một đỉnh có thể cần quét cả một hàng gồm V ô. Quét tất cả V hàng tốn O(V²), vì vậy thời gian có thể là O(V²), kể cả khi đồ thị thưa. Với đồ thị thưa, danh sách kề thường phù hợp hơn.

## 9. Các trường hợp cần xử lý cẩn thận

**Đồ thị có nhiều thành phần.** Thuật toán phải đưa tất cả đỉnh có bậc vào 0 vào hàng đợi ban đầu, không chỉ một đỉnh nguồn. Nhờ đó, các thành phần độc lập đều được xử lý.

**Đỉnh cô lập.** Một đỉnh không có cạnh vào lẫn cạnh ra có bậc vào 0 và được đưa vào hàng đợi. Nó có thể xuất hiện ở bất kỳ vị trí nào trong thứ tự hợp lệ.

**Cạnh song song.** Nếu có hai cạnh cùng hướng từ u đến v, bậc vào của v tăng hai lần. Khi xử lý u, cả hai cạnh đều được duyệt và bậc vào giảm hai lần. Không được gộp một phía mà giữ nguyên phía còn lại.

**Khuyên tự nối.** Cạnh \(v \rightarrow v\) là một chu trình độ dài một. Đỉnh v không thể được xử lý trước khi cạnh tự nối được loại bỏ, nhưng thuật toán không thể tự loại bỏ cạnh đó vì cần xử lý v trước. Kết quả cuối cùng sẽ thiếu ít nhất v.

**Nhiều thứ tự hợp lệ.** Khi hàng đợi có nhiều đỉnh, bất kỳ đỉnh nào cũng có thể được chọn tiếp theo. Lựa chọn này ảnh hưởng thứ tự kết quả nhưng không ảnh hưởng tính hợp lệ.

## 10. Chọn hàng đợi hay hàng đợi ưu tiên?

Hàng đợi FIFO tạo ra một thứ tự tôpô hợp lệ với thời gian O(V+E). Nếu bài toán yêu cầu thứ tự nhỏ nhất theo nhãn từ điển trong số tất cả thứ tự tôpô, có thể dùng hàng đợi ưu tiên min-heap thay cho FIFO.

Ở mỗi bước, min-heap chọn đỉnh sẵn sàng có nhãn nhỏ nhất. Mỗi đỉnh được đưa vào và lấy ra khỏi heap tối đa một lần, mỗi thao tác heap tốn O(log V), còn mỗi cạnh vẫn được xét một lần. Vì vậy thời gian là:

\[
O(E + V\log V)
\]

Lựa chọn này tạo ra thứ tự tôpô nhỏ nhất theo quy tắc so sánh nhãn đã xác định, nhưng chi phí cao hơn hàng đợi FIFO. Nếu bài toán chỉ yêu cầu một thứ tự hợp lệ, hàng đợi thường là lựa chọn đơn giản và hiệu quả hơn.

## 11. Ứng dụng thực tế

Sắp xếp tôpô hữu ích khi các đối tượng có quan hệ phụ thuộc có hướng:

- **Lập lịch công việc:** một công việc chỉ bắt đầu sau khi các công việc tiền nhiệm hoàn tất.
- **Biên dịch phần mềm:** mô-đun phụ thuộc vào mô-đun khác cần được xây dựng theo thứ tự phù hợp.
- **Quản lý gói:** thư viện phụ thuộc phải được cài đặt hoặc chuẩn bị trước gói sử dụng nó.
- **Chương trình học:** học phần tiên quyết phải được hoàn thành trước học phần tiếp theo.
- **Pipeline xử lý dữ liệu:** bước chuẩn hóa, lọc và tổng hợp phải chạy theo quan hệ đầu vào/đầu ra.
- **Tính toán biểu thức:** các nút phụ thuộc trong đồ thị tính toán phải được đánh giá sau khi các đầu vào đã sẵn sàng.

Nếu hệ thống phát hiện chu trình, thường có nghĩa là các ràng buộc phụ thuộc mâu thuẫn. Chẳng hạn, gói A yêu cầu B, B yêu cầu C và C lại yêu cầu A. Không tồn tại thứ tự cài đặt tuyến tính thỏa mãn tất cả các quan hệ này nếu không thay đổi ràng buộc hoặc xử lý chu trình theo một cơ chế riêng.

## 12. Quy trình giải bài toán bằng Kahn

Khi áp dụng thuật toán, hãy thực hiện lần lượt:

1. Xác định mỗi đỉnh đại diện cho đối tượng hoặc công việc nào.
2. Xác định chiều cạnh: \(u \rightarrow v\) phải có nghĩa u cần được xử lý trước v.
3. Chọn biểu diễn đồ thị; dùng danh sách kề nếu cần duyệt cạnh hiệu quả.
4. Tính bậc vào từ toàn bộ cạnh, kể cả cạnh song song nếu chúng được biểu diễn riêng.
5. Đưa tất cả đỉnh có bậc vào 0 vào hàng đợi.
6. Lấy từng đỉnh ra, ghi vào kết quả và giảm bậc vào của mọi đỉnh kề.
7. Chỉ đưa đỉnh kề vào hàng đợi tại thời điểm bậc vào giảm về 0.
8. So sánh số đỉnh đã xử lý với tổng số đỉnh để phát hiện chu trình.
9. Nếu cần tìm chu trình cụ thể, tiếp tục phân tích phần đỉnh còn lại bằng DFS hoặc thuật toán phù hợp.
10. Kiểm tra lại thứ tự: với mọi cạnh \(u \rightarrow v\), vị trí của u phải nhỏ hơn vị trí của v.

## 13. Những lỗi thường gặp

- **Đảo chiều cạnh:** nếu cạnh biểu diễn tiền nhiệm nhưng nhập theo chiều ngược, kết quả có thể hợp lệ với đồ thị sai.
- **Chỉ đưa một nguồn vào hàng đợi:** phải đưa tất cả đỉnh có bậc vào ban đầu bằng 0.
- **Đưa đỉnh vào hàng đợi quá sớm:** chỉ enqueue khi bậc vào còn lại bằng 0, không phải ngay khi một tiền nhiệm được xử lý.
- **Quên giảm bậc vào:** mỗi cạnh đi ra từ đỉnh vừa xử lý phải làm giảm bậc vào của đỉnh đích.
- **Đưa một đỉnh vào hàng đợi nhiều lần:** chỉ enqueue ở thời điểm bậc vào chuyển từ 1 xuống 0.
- **Chỉ kiểm tra hàng đợi rỗng:** hàng đợi rỗng là trạng thái kết thúc bình thường; phải so sánh số đỉnh đã xử lý với V để kết luận có chu trình hay không.
- **Coi mọi đỉnh còn lại là đỉnh thuộc chu trình:** phần còn lại còn có thể chứa các đỉnh phụ thuộc vào chu trình.
- **Dùng ma trận kề nhưng vẫn khẳng định O(V+E):** chi phí quét ma trận thường là O(V²).
- **Cho rằng thứ tự kết quả là duy nhất:** khi có nhiều đỉnh sẵn sàng, nhiều lựa chọn đều có thể đúng.

## 14. Ghi nhớ

Kahn xây dựng thứ tự tôpô bằng cách liên tục chọn một đỉnh có bậc vào còn lại bằng 0. Sau khi xử lý đỉnh đó, thuật toán loại bỏ ảnh hưởng của các cạnh đi ra bằng cách giảm bậc vào của các đỉnh kề. Khi một đỉnh không còn tiền nhiệm chưa xử lý, nó trở thành ứng viên tiếp theo trong hàng đợi.

Với danh sách kề, mỗi đỉnh và mỗi cạnh được xử lý một số lần bị chặn, nên thời gian là O(V+E). Nếu thuật toán xử lý đủ V đỉnh, thứ tự tạo ra tôn trọng mọi cạnh. Nếu còn đỉnh chưa xử lý, đồ thị có chu trình và không có thứ tự tôpô.
