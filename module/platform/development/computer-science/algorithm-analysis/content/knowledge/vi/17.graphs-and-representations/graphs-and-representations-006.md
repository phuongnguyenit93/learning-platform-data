# Sắp xếp tôpô bằng bậc vào và hàng đợi

*Chương: Đồ thị và biểu diễn*

Một đồ thị có hướng không chu trình (DAG — directed acyclic graph) thường biểu diễn các quan hệ phụ thuộc: một công việc phải hoàn thành trước công việc khác, một môn học cần được học trước môn tiếp theo, hoặc một tác vụ cần dữ liệu từ tác vụ khác. Ta muốn tìm một thứ tự tuyến tính sao cho mọi quan hệ phụ thuộc đều được tôn trọng. Thứ tự như vậy gọi là **sắp xếp tôpô** (topological ordering).

Thuật toán Kahn giải bài toán bằng cách đếm **bậc vào** của mỗi đỉnh và duy trì một hàng đợi chứa các đỉnh hiện chưa có cạnh đi vào từ những đỉnh còn lại. Mỗi lần lấy một đỉnh khỏi hàng đợi, ta đưa nó vào kết quả rồi xóa ảnh hưởng của các cạnh đi ra. Những đỉnh vừa trở thành có bậc vào bằng 0 được đưa vào hàng đợi.

Với biểu diễn danh sách kề, thuật toán chạy trong:

\[
\boxed{O(V+E)}
\]

trong đó \(V\) là số đỉnh và \(E\) là số cạnh. Nếu xử lý hết \(V\) đỉnh, đồ thị là DAG và danh sách kết quả là một thứ tự tôpô. Nếu hàng đợi rỗng khi vẫn còn đỉnh chưa xử lý, đồ thị có chu trình nên không tồn tại thứ tự tôpô cho toàn đồ thị.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Sắp xếp tôpô là ví dụ về việc phân tích thuật toán đồ thị theo số đỉnh, số cạnh và cách biểu diễn đồ thị.

## 1. Đồ thị có hướng và quan hệ phụ thuộc

Đồ thị có hướng được viết:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập đỉnh.
- \(E\) là tập cạnh có hướng.
- Cạnh \((u,v)\) biểu diễn quan hệ từ \(u\) đến \(v\), thường được hiểu là phải xử lý \(u\) trước \(v\).

Ví dụ, nếu tác vụ \(A\) phải hoàn thành trước tác vụ \(B\), ta thêm cạnh:

\[
A\to B.
\]

Một thứ tự tôpô là một hoán vị:

\[
v_1,v_2,\ldots,v_{|V|}
\]

sao cho với mọi cạnh \(u\to v\), đỉnh \(u\) xuất hiện trước \(v\) trong hoán vị.

Sắp xếp tôpô chỉ được định nghĩa cho DAG. Nếu đồ thị có chu trình có hướng, các quan hệ phụ thuộc tạo thành vòng lặp: một đỉnh phải đứng trước chính nó thông qua một chuỗi cạnh. Không có thứ tự tuyến tính nào thỏa tất cả các quan hệ đó.

## 2. Bậc vào và bậc ra

Với một đỉnh \(v\):

- **Bậc vào** \(indegree(v)\) là số cạnh đi vào \(v\).
- **Bậc ra** \(outdegree(v)\) là số cạnh đi ra khỏi \(v\).

Ví dụ, nếu có các cạnh:

\[
A\to C,\quad B\to C,\quad B\to D,
\]

thì:

- \(indegree(A)=0\).
- \(indegree(B)=0\).
- \(indegree(C)=2\).
- \(indegree(D)=1\).

Một đỉnh có bậc vào bằng 0 không phụ thuộc vào đỉnh nào khác trong đồ thị hiện tại. Vì vậy, nó có thể được đặt ở đầu một thứ tự tôpô còn lại.

Khi ta đã xử lý một đỉnh \(u\), mọi cạnh đi ra \(u\to v\) không còn là ràng buộc giữa các đỉnh chưa xử lý nữa. Ta giảm bậc vào còn lại của \(v\) đi 1. Nếu bậc vào mới bằng 0, tất cả tiền nhiệm của \(v\) đã được xử lý, nên \(v\) sẵn sàng được chọn.

## 3. Ý tưởng của thuật toán Kahn

Thuật toán Kahn duy trì hai cấu trúc:

1. Mảng hoặc bảng bậc vào, lưu số cạnh đi vào từ các đỉnh chưa xử lý.
2. Hàng đợi FIFO, chứa các đỉnh chưa xử lý có bậc vào bằng 0.

Các bước:

1. Tính bậc vào ban đầu của mọi đỉnh.
2. Đưa tất cả đỉnh có bậc vào bằng 0 vào hàng đợi.
3. Trong khi hàng đợi chưa rỗng:
   - Lấy một đỉnh \(u\) ra khỏi hàng đợi.
   - Thêm \(u\) vào danh sách kết quả.
   - Với mỗi cạnh \(u\to v\), giảm bậc vào còn lại của \(v\) đi 1.
   - Nếu bậc vào của \(v\) trở thành 0, đưa \(v\) vào hàng đợi.
4. Nếu kết quả chứa đủ \(V\) đỉnh, trả về thứ tự tôpô.
5. Nếu kết quả có ít hơn \(V\) đỉnh, đồ thị có chu trình và không có thứ tự tôpô toàn phần.

Hàng đợi có thể là FIFO. Bất kỳ đỉnh nào có bậc vào bằng 0 cũng hợp lệ để chọn tiếp. Vì thế, nếu không yêu cầu thứ tự ưu tiên đặc biệt, việc dùng hàng đợi FIFO là đủ.

## 4. Mã giả

~~~text
topological_sort_Kahn(G):
    for each vertex v in V:
        indegree[v] = 0

    for each directed edge (u, v) in E:
        indegree[v] = indegree[v] + 1

    queue = empty queue
    for each vertex v in V:
        if indegree[v] == 0:
            queue.push_back(v)

    order = empty list

    while queue is not empty:
        u = queue.pop_front()
        order.append(u)

        for each v in Adj[u]:
            indegree[v] = indegree[v] - 1
            if indegree[v] == 0:
                queue.push_back(v)

    if length(order) == |V|:
        return order
    else:
        report that G contains a directed cycle
~~~

Ở đây **Adj[u]** là danh sách các đỉnh \(v\) sao cho có cạnh \(u\to v\). Việc tính bậc vào và duyệt danh sách kề đều xử lý từng đỉnh hoặc từng cạnh một số lần hằng số.

## 5. Ví dụ từng bước

Xét đồ thị có các đỉnh:

\[
V=\{A,B,C,D,E,F\}
\]

và các cạnh:

\[
E=\{A\to C,\ B\to C,\ B\to D,\ C\to E,\ D\to E,\ E\to F\}.
\]

Bậc vào ban đầu:

| Đỉnh | Các tiền nhiệm | Bậc vào |
|---|---|---:|
| A | Không có | 0 |
| B | Không có | 0 |
| C | A, B | 2 |
| D | B | 1 |
| E | C, D | 2 |
| F | E | 1 |

Ban đầu hàng đợi chứa \(A,B\). Ta xử lý lần lượt:

| Bước | Đỉnh lấy ra | Thay đổi bậc vào | Hàng đợi sau bước | Kết quả |
|---:|---|---|---|---|
| 0 | — | Tính ban đầu | [A, B] | [] |
| 1 | A | C: 2 → 1 | [B] | [A] |
| 2 | B | C: 1 → 0; D: 1 → 0 | [C, D] | [A, B] |
| 3 | C | E: 2 → 1 | [D] | [A, B, C] |
| 4 | D | E: 1 → 0 | [E] | [A, B, C, D] |
| 5 | E | F: 1 → 0 | [F] | [A, B, C, D, E] |
| 6 | F | Không có cạnh đi ra | [] | [A, B, C, D, E, F] |

Kết quả:

\[
A,B,C,D,E,F.
\]

Thứ tự này hợp lệ vì mọi cạnh đều đi từ một đỉnh xuất hiện sớm hơn đến một đỉnh xuất hiện muộn hơn.

Đây không phải thứ tự duy nhất. Chẳng hạn, có thể lấy \(B\) trước \(A\), miễn là vẫn xử lý \(A\) và \(B\) trước \(C\), xử lý \(C\) và \(D\) trước \(E\), rồi xử lý \(E\) trước \(F\).

## 6. Bất biến của hàng đợi và tập kết quả

Trong quá trình chạy, ta duy trì các bất biến:

1. Mỗi đỉnh trong danh sách kết quả đã được xử lý đúng một lần.
2. Danh sách kết quả luôn tôn trọng mọi cạnh có đỉnh đích đã được xử lý: nếu \(u\to v\) và \(v\) đã được xử lý, \(u\) cũng phải được xử lý trước \(v\).
3. Với mỗi đỉnh chưa xử lý, bậc vào còn lại bằng số cạnh đi vào nó từ các đỉnh chưa xử lý.
4. Hàng đợi chứa các đỉnh chưa xử lý có bậc vào còn lại bằng 0; một đỉnh chỉ được đưa vào khi bậc vào chuyển từ 1 xuống 0.

Bất biến thứ ba rất quan trọng. Nếu bậc vào không được cập nhật chính xác, thuật toán có thể chọn một đỉnh trước khi tất cả tiền nhiệm của nó được xử lý, làm kết quả sai.

## 7. Chứng minh tính đúng đắn

Ta chứng minh hai tính chất: nếu thuật toán xử lý đủ đỉnh thì kết quả là thứ tự tôpô; nếu thuật toán dừng khi còn đỉnh chưa xử lý thì đồ thị có chu trình.

### 7.1. Mỗi đỉnh được chọn đều có thể đứng tiếp theo

Khi lấy \(u\) khỏi hàng đợi, bậc vào còn lại của \(u\) bằng 0. Theo bất biến, không còn cạnh nào từ một đỉnh chưa xử lý đi vào \(u\).

Vì vậy, mọi tiền nhiệm của \(u\) đã được xử lý và xuất hiện trước \(u\) trong danh sách kết quả. Việc thêm \(u\) vào cuối danh sách không vi phạm cạnh nào.

Theo quy nạp qua các lần lấy khỏi hàng đợi, mọi cạnh có cả hai đầu đã được xử lý đều có đầu cạnh xuất hiện trước cuối cạnh.

### 7.2. Nếu xử lý hết đỉnh, kết quả là thứ tự tôpô

Nếu danh sách kết quả có đúng \(|V|\) đỉnh, mỗi đỉnh xuất hiện đúng một lần. Theo lập luận trên, với mọi cạnh \(u\to v\), \(u\) phải được xử lý trước \(v\). Do đó danh sách kết quả là một thứ tự tôpô.

### 7.3. Nếu thuật toán bị kẹt, đồ thị có chu trình

Giả sử hàng đợi rỗng nhưng còn ít nhất một đỉnh chưa xử lý. Mỗi đỉnh chưa xử lý phải có bậc vào còn lại lớn hơn 0; nếu có bậc vào bằng 0, nó đã nằm trong hàng đợi.

Vì vậy, trong đồ thị con tạo bởi các đỉnh chưa xử lý, mỗi đỉnh có ít nhất một cạnh đi vào từ một đỉnh cũng chưa xử lý.

Bắt đầu từ một đỉnh chưa xử lý và liên tục đi ngược theo một cạnh vào. Đồ thị có hữu hạn đỉnh, nên cuối cùng ta phải gặp lại một đỉnh đã đi qua. Đoạn đường khép kín đó tạo thành một chu trình có hướng.

Suy ra đồ thị có chu trình và không tồn tại thứ tự tôpô.

Kết hợp các phần trên, thuật toán Kahn trả về một thứ tự tôpô khi và chỉ khi đồ thị là DAG.

## 8. Phát hiện chu trình bằng số đỉnh đã xử lý

Gọi \(processed\) là số đỉnh được lấy khỏi hàng đợi. Sau khi thuật toán dừng:

- Nếu \(processed=V\), mọi đỉnh đã được xử lý và đồ thị là DAG.
- Nếu \(processed<V\), còn đỉnh chưa xử lý; đồ thị chứa ít nhất một chu trình có hướng.

Ta không cần chạy một thuật toán phát hiện chu trình riêng để biết có chu trình hay không. Điều kiện này được thu nhận ngay trong quá trình sắp xếp tôpô.

Tuy nhiên, tập đỉnh còn lại không nhất thiết chỉ gồm các đỉnh nằm trên chu trình. Nó còn có thể chứa các đỉnh ở phía sau chu trình, vì các đỉnh đó bị chặn bởi những tiền nhiệm không bao giờ được xử lý.

Ví dụ:

\[
A\to B,\quad B\to C,\quad C\to A,\quad C\to D.
\]

Ba đỉnh \(A,B,C\) tạo thành chu trình. Đỉnh \(D\) không nằm trên chu trình, nhưng cũng không thể được xử lý vì nó còn cạnh đi vào từ \(C\). Kahn sẽ để lại cả bốn đỉnh.

Nếu cần liệt kê chính xác các đỉnh thuộc chu trình hoặc tìm một chu trình cụ thể, có thể chạy DFS với màu trạng thái hoặc thuật toán thành phần liên thông mạnh trên phần còn lại.

## 9. Đồ thị không liên thông và đỉnh cô lập

Đồ thị có thể gồm nhiều thành phần không liên thông. Thuật toán vẫn đúng nếu ban đầu đưa **tất cả** đỉnh có bậc vào bằng 0 vào hàng đợi.

Một đỉnh cô lập không có cạnh vào và cũng không có cạnh ra, nên bậc vào bằng 0. Nó được đưa vào hàng đợi và xuất hiện ở một vị trí nào đó trong kết quả.

Không được chỉ khởi tạo hàng đợi từ một đỉnh nguồn tùy ý. Một DAG có thể có nhiều nguồn thuộc các thành phần khác nhau; bỏ sót nguồn sẽ khiến kết quả thiếu đỉnh dù đồ thị không có chu trình.

Ví dụ, nếu đồ thị gồm hai chuỗi độc lập:

\[
A\to B,\qquad X\to Y,
\]

cả \(A\) và \(X\) đều phải được đưa vào hàng đợi ban đầu. Các thứ tự \(A,B,X,Y\), \(X,A,Y,B\) hoặc \(A,X,B,Y\) đều hợp lệ.

## 10. Vì sao thứ tự tôpô có thể không duy nhất?

Tại một thời điểm, nếu có nhiều đỉnh chưa xử lý cùng có bậc vào bằng 0, ta có thể chọn bất kỳ đỉnh nào trong số đó. Mỗi lựa chọn có thể dẫn đến một thứ tự tôpô khác.

Với đồ thị ví dụ ở phần 5, \(A\) và \(B\) đều là nguồn. Có thể chọn \(A\) trước hoặc \(B\) trước. Quan hệ phụ thuộc không quy định thứ tự giữa chúng.

Một DAG có thứ tự tôpô duy nhất khi và chỉ khi trong quá trình Kahn, tại mỗi bước trước khi lấy một đỉnh, hàng đợi chỉ có đúng một đỉnh để chọn.

- Nếu có lúc hàng đợi chứa từ hai đỉnh trở lên, có thể chọn hai đỉnh đó theo hai thứ tự khác nhau; cả hai lựa chọn đều hợp lệ tại thời điểm ấy, nên thứ tự tôpô không duy nhất.
- Nếu ở mọi bước hàng đợi chỉ có một đỉnh, lựa chọn tiếp theo luôn bị ép buộc; vì vậy chỉ có một thứ tự tôpô.

Tiêu chuẩn này áp dụng cho DAG và không yêu cầu phải liệt kê tất cả các thứ tự tôpô.

## 11. Dùng hàng đợi ưu tiên để tạo thứ tự nhỏ nhất từ điển

Hàng đợi FIFO tạo ra một thứ tự tôpô hợp lệ nhưng không nhất thiết là thứ tự nhỏ nhất theo từ điển.

Nếu các đỉnh có thể so sánh và cần thứ tự nhỏ nhất từ điển, thay hàng đợi FIFO bằng hàng đợi ưu tiên min-heap:

1. Đưa tất cả đỉnh bậc vào 0 vào min-heap.
2. Mỗi bước lấy đỉnh nhỏ nhất.
3. Giảm bậc vào các đỉnh kề và thêm đỉnh vừa đạt 0 vào heap.

Mỗi đỉnh được thêm và lấy khỏi heap tối đa một lần. Mỗi thao tác heap tốn \(O(\log V)\), nên tổng thời gian với danh sách kề là:

\[
O(E+V\log V).
\]

Không dùng min-heap nếu chỉ cần một thứ tự tôpô bất kỳ, vì hàng đợi FIFO có chi phí \(O(V+E)\) và đơn giản hơn.

## 12. Phân tích thời gian với danh sách kề

Giả sử đồ thị được lưu bằng danh sách kề.

### 12.1. Tính bậc vào

Khởi tạo mảng bậc vào gồm \(V\) phần tử, tốn \(O(V)\). Sau đó duyệt mỗi danh sách kề đúng một lần để đếm cạnh đi vào:

\[
T_{\mathrm{indegree}}=O(V+E).
\]

### 12.2. Khởi tạo hàng đợi

Ta duyệt \(V\) đỉnh và đưa các đỉnh có bậc vào bằng 0 vào hàng đợi:

\[
T_{\mathrm{queue-init}}=O(V).
\]

### 12.3. Xử lý các đỉnh

Mỗi đỉnh được đưa vào hàng đợi tối đa một lần và lấy ra tối đa một lần, nên tổng chi phí thao tác hàng đợi là \(O(V)\).

Khi xử lý đỉnh \(u\), ta duyệt danh sách kề của \(u\). Tổng số phần tử trong mọi danh sách kề bằng \(E\), nên mọi cạnh được xét đúng một lần:

\[
T_{\mathrm{edges}}=O(E).
\]

### 12.4. Tổng thời gian

Cộng các thành phần:

\[
T(V,E)=O(V)+O(E)+O(V)+O(V)+O(E).
\]

Suy ra:

\[
\boxed{T(V,E)=O(V+E).}
\]

Đây là cận chặt cho cách cài đặt tổng quát phải khởi tạo và xử lý các đỉnh, cạnh. Với đồ thị rỗng hoặc các trường hợp đặc biệt, số thao tác thực tế có thể thấp hơn, nhưng biểu thức \(O(V+E)\) mô tả đúng chi phí theo kích thước biểu diễn.

## 13. Phân tích bộ nhớ

Với danh sách kề, đồ thị cần \(O(V+E)\) bộ nhớ. Ngoài đồ thị, Kahn dùng:

- Mảng bậc vào: \(O(V)\).
- Hàng đợi: tối đa \(O(V)\).
- Danh sách kết quả: \(O(V)\).

Do đó bộ nhớ phụ trợ ngoài biểu diễn đồ thị là:

\[
O(V).
\]

Nếu tính cả đồ thị đầu vào, tổng bộ nhớ là:

\[
O(V+E).
\]

Thuật toán có thể giải phóng hàng đợi và mảng bậc vào sau khi có kết quả nếu ứng dụng không cần giữ chúng.

## 14. Danh sách kề và ma trận kề

Độ phức tạp phụ thuộc cách lưu đồ thị.

| Công việc | Danh sách kề | Ma trận kề |
|---|---:|---:|
| Lưu đồ thị | \(O(V+E)\) | \(O(V^2)\) |
| Tính bậc vào | \(O(V+E)\) | \(O(V^2)\) |
| Duyệt cạnh đi ra của một đỉnh | \(O(outdegree(v))\) | \(O(V)\) |
| Tổng thời gian Kahn | \(O(V+E)\) | \(O(V^2)\) |
| Bộ nhớ đồ thị | \(O(V+E)\) | \(O(V^2)\) |

Với đồ thị thưa, danh sách kề thường tiết kiệm thời gian và bộ nhớ. Với đồ thị dày, \(E=\Theta(V^2)\), hai cách có thể cùng bậc thời gian, nhưng ma trận có thể thuận tiện cho kiểm tra cạnh trong \(O(1)\).

Khi dùng ma trận kề, sau khi lấy một đỉnh \(u\), ta phải quét cả hàng \(u\) để tìm các cạnh đi ra. Có \(V\) hàng và mỗi hàng có \(V\) cột, nên tổng thời gian là \(O(V^2)\).

## 15. Cạnh trùng và tự khuyên

Nếu biểu diễn cho phép nhiều cạnh cùng hướng giữa hai đỉnh, cần nhất quán giữa cách tính bậc vào và cách giảm bậc vào:

- Mỗi cạnh được tính một lần vào bậc vào đích.
- Mỗi cạnh tương ứng được giảm đúng một lần khi xử lý đỉnh nguồn.

Nếu có hai cạnh song song \(u\to v\), bậc vào của \(v\) tăng 2. Khi xử lý \(u\), cả hai cạnh được duyệt và bậc vào giảm 2. Đỉnh \(v\) chỉ được đưa vào hàng đợi khi giá trị về 0.

Một tự khuyên \(u\to u\) làm bậc vào của \(u\) ít nhất bằng 1. \(u\) không thể được chọn nếu chưa có cách xóa cạnh đi vào nó; vì cạnh chỉ được xóa khi xử lý \(u\), thuật toán bị kẹt. Điều này đúng vì tự khuyên là chu trình có độ dài 1.

Nếu bài toán định nghĩa đồ thị đơn và không cho phép cạnh trùng, dữ liệu đầu vào nên được chuẩn hóa theo định nghĩa đó. Không được tính trùng ở bước đầu nhưng lại bỏ trùng khi xử lý cạnh, hoặc ngược lại.

## 16. Mã Python hoàn chỉnh

Đoạn mã dưới đây dùng các đỉnh là số nguyên từ 0 đến \(n-1\), danh sách kề và hàng đợi hai đầu:

~~~python
from collections import deque

def topological_sort(n, edges):
    adj = [[] for _ in range(n)]
    indegree = [0] * n

    for u, v in edges:
        adj[u].append(v)
        indegree[v] += 1

    queue = deque(
        v for v in range(n)
        if indegree[v] == 0
    )

    order = []

    while queue:
        u = queue.popleft()
        order.append(u)

        for v in adj[u]:
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)

    if len(order) != n:
        return None

    return order
~~~

Ví dụ:

~~~python
edges = [
    (0, 2),
    (1, 2),
    (1, 3),
    (2, 4),
    (3, 4),
    (4, 5),
]

order = topological_sort(6, edges)
print(order)
~~~

Một kết quả hợp lệ là:

~~~text
[0, 1, 2, 3, 4, 5]
~~~

Nếu đầu vào chứa chu trình, hàm trả về **None**. Trong ứng dụng thực tế, có thể thay giá trị này bằng ngoại lệ hoặc một cấu trúc kết quả gồm cả trạng thái thành công/thất bại.

## 17. Dùng thứ tự tôpô để tính đường đi dài nhất trên DAG

Một ứng dụng quan trọng của sắp xếp tôpô là tính toán quy hoạch động trên DAG. Vì mọi cạnh đi từ đỉnh đứng trước đến đỉnh đứng sau, ta có thể xử lý các trạng thái theo thứ tự mà không cần lặp lại để giải quyết chu trình.

Ví dụ, tìm đường đi dài nhất từ nguồn \(s\) trong DAG có trọng số cạnh. Đặt:

\[
dist[s]=0,
\]

và các đỉnh khác ban đầu là \(-\infty\). Duyệt các đỉnh theo thứ tự tôpô; với mỗi cạnh \(u\to v\) có trọng số \(w(u,v)\), cập nhật:

\[
dist[v]=\max(dist[v],dist[u]+w(u,v)).
\]

Vì mọi tiền nhiệm của \(v\) đã được xử lý trước \(v\), khi đến lượt \(v\), mọi ứng viên từ các đường đi có thể đến \(v\) đều đã được xét. Mỗi cạnh được thư giãn một lần, nên thời gian là:

\[
O(V+E).
\]

Trên đồ thị có chu trình, công thức đường đi dài nhất tổng quát có thể khó hơn nhiều; DAG cho phép dùng thứ tự tôpô để giải hiệu quả.

## 18. Thứ tự tôpô theo từng lớp

Nếu thay vì lấy từng đỉnh, ta lấy toàn bộ các đỉnh có bậc vào bằng 0 tại đầu một vòng thành một lớp, rồi xử lý lớp đó trước khi chuyển sang lớp tiếp theo, ta thu được các lớp theo mức phụ thuộc.

Đặt:

\[
level(v)=
\begin{cases}
0,&indegree(v)=0\text{ ban đầu},\\
1+\max_{u\to v}level(u),&\text{nếu }v\text{ có tiền nhiệm}.
\end{cases}
\]

Khi xử lý cạnh \(u\to v\), ta có thể cập nhật:

\[
level(v)=\max(level(v),level(u)+1).
\]

Sau khi xử lý xong, các đỉnh cùng lớp không phụ thuộc trực tiếp vào nhau theo đường đi dài hơn 0. Những lớp này có thể gợi ý các công việc chạy song song, nếu bản thân tác vụ không có tài nguyên dùng chung gây xung đột.

Độ sâu lớn nhất của lớp là độ dài tính theo số cạnh của đường đi dài nhất trong DAG. Kahn vẫn xét mỗi đỉnh và cạnh một số lần hằng số, nên việc tính lớp có thể giữ thời gian \(O(V+E)\).

## 19. Những lưu ý khi triển khai

- **Khởi tạo tất cả đỉnh:** kể cả đỉnh cô lập và đỉnh không nằm trong thành phần có cạnh.
- **Dùng đúng chiều cạnh:** nếu \(u\) phải trước \(v\), lưu \(u\to v\), không đảo ngược.
- **Tính bậc vào từ cạnh:** không nhầm với bậc ra.
- **Giảm bậc vào đúng một lần cho mỗi cạnh:** bảo đảm nhất quán với cách đếm ban đầu.
- **Chỉ đưa vào hàng đợi khi bậc vào bằng 0:** không đưa lại đỉnh đã được xử lý.
- **Không yêu cầu kết quả duy nhất:** nhiều thứ tự khác nhau có thể cùng hợp lệ.
- **Kiểm tra số đỉnh kết quả:** độ dài nhỏ hơn \(V\) nghĩa là có chu trình.
- **Giữ nguyên ý nghĩa chỉ số:** nếu dùng nhãn tùy ý, ánh xạ nhãn sang chỉ số hoặc dùng cấu trúc dữ liệu phù hợp.
- **Xử lý dữ liệu lỗi:** kiểm tra đỉnh đầu/cuối cạnh nằm trong miền hợp lệ trước khi truy cập mảng.

## 20. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Dùng bậc ra thay cho bậc vào để tìm nguồn | Nguồn trong Kahn là đỉnh không có tiền nhiệm | Đếm số cạnh đi vào |
| Chỉ đưa một nguồn vào hàng đợi | Có thể bỏ sót thành phần khác hoặc đỉnh cô lập | Đưa tất cả đỉnh bậc vào 0 vào hàng đợi ban đầu |
| Giảm bậc vào của đỉnh nguồn thay vì đỉnh đích | Làm sai số cạnh còn lại của các đỉnh | Với cạnh \(u\to v\), giảm bậc vào của \(v\) |
| Giảm bậc vào hai lần | Đỉnh có thể được đưa vào hàng đợi quá sớm | Duyệt mỗi cạnh đúng một lần khi xử lý nguồn |
| Nghĩ thứ tự tôpô là duy nhất | Các đỉnh độc lập có thể đổi vị trí | Chấp nhận mọi thứ tự thỏa tất cả cạnh |
| Xem mọi đỉnh còn lại là đỉnh thuộc chu trình | Có thể có đỉnh hậu duệ bị chặn bởi chu trình | Dùng DFS/SCC nếu cần xác định chính xác đỉnh chu trình |
| Dùng Kahn cho đồ thị vô hướng | Khái niệm bậc vào và thứ tự phụ thuộc có hướng không áp dụng theo cách này | Chỉ dùng trên đồ thị có hướng |
| Viết \(O(V+E)\) khi dùng ma trận kề | Mỗi lần xử lý phải quét một hàng \(V\) ô | Ghi \(O(V^2)\) cho ma trận |
| Không xử lý tự khuyên | Tự khuyên là chu trình độ dài 1 | Để bậc vào phản ánh cạnh đó và phát hiện thuật toán bị kẹt |

## 21. Bài tập tự kiểm tra

### Bài 1

Một đồ thị có cạnh \(A\to B\), \(A\to C\), \(B\to D\), \(C\to D\). Những đỉnh nào có bậc vào bằng 0 ban đầu?

**Đáp án:** \(A\) là đỉnh duy nhất có bậc vào bằng 0.

### Bài 2

Với đồ thị ở Bài 1, liệt kê một thứ tự tôpô hợp lệ.

**Đáp án:** \(A,B,C,D\) hoặc \(A,C,B,D\).

### Bài 3

Nếu hàng đợi Kahn rỗng nhưng kết quả mới có \(V-2\) đỉnh, ta kết luận gì?

**Đáp án:** Đồ thị có ít nhất một chu trình có hướng; không tồn tại thứ tự tôpô cho toàn đồ thị.

### Bài 4

Vì sao một đỉnh nằm sau chu trình có thể vẫn còn trong danh sách chưa xử lý dù bản thân nó không thuộc chu trình?

**Đáp án:** Vì nó có thể có cạnh đi vào từ một đỉnh trong chu trình. Tiền nhiệm đó không được xử lý nên bậc vào còn lại của đỉnh hậu duệ không thể về 0.

### Bài 5

Với danh sách kề, vì sao tổng số lần duyệt danh sách kề của tất cả đỉnh là \(O(E)\)?

**Đáp án:** Mỗi cạnh có hướng \(u\to v\) xuất hiện đúng một lần trong danh sách kề của \(u\), nên tổng số phần tử của tất cả danh sách kề bằng \(E\).

### Bài 6

Muốn tạo thứ tự tôpô nhỏ nhất từ điển, cần thay cấu trúc nào và thời gian là bao nhiêu?

**Đáp án:** Dùng min-heap thay hàng đợi FIFO. Với danh sách kề, thời gian là \(O(E+V\log V)\).

### Bài 7

Nếu trong quá trình Kahn có lúc hàng đợi chứa hai đỉnh khác nhau cùng có bậc vào bằng 0, điều đó cho biết gì về tính duy nhất của thứ tự tôpô?

**Đáp án:** Thứ tự tôpô không duy nhất, vì có thể chọn hai đỉnh đó theo hai thứ tự khác nhau và cả hai lựa chọn đều hợp lệ tại thời điểm ấy.

## 22. Kết luận

Sắp xếp tôpô đặt các đỉnh của DAG vào một thứ tự tuyến tính sao cho mọi cạnh \(u\to v\) đều có \(u\) đứng trước \(v\). Thuật toán Kahn thực hiện điều này bằng cách liên tục chọn một đỉnh có bậc vào còn lại bằng 0, thêm nó vào kết quả và giảm bậc vào của các đỉnh kề.

Với danh sách kề, mỗi đỉnh được đưa vào và lấy khỏi hàng đợi tối đa một lần, mỗi cạnh được xử lý đúng một lần, nên thời gian là \(O(V+E)\) và bộ nhớ phụ trợ là \(O(V)\). Nếu xử lý đủ \(V\) đỉnh, kết quả là một thứ tự tôpô; nếu còn đỉnh chưa xử lý khi hàng đợi rỗng, đồ thị có chu trình và không thể sắp xếp tôpô toàn phần. Hàng đợi FIFO tạo một thứ tự hợp lệ bất kỳ; min-heap có thể tạo thứ tự nhỏ nhất từ điển với chi phí cao hơn.
