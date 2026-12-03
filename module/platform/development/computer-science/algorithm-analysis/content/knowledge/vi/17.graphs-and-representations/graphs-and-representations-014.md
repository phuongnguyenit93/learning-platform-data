# Chi phí khôi phục đường đi và xuất kết quả

Khi duyệt đồ thị, BFS hoặc DFS có thể xác định một đỉnh có đi tới được hay không, đồng thời lưu thông tin để khôi phục đường đi. Tuy nhiên, chi phí tìm kiếm và chi phí xuất đường đi là hai phần khác nhau. Một lần BFS trên đồ thị bằng danh sách kề có thể tốn \(O(V+E)\), còn việc dựng và in một đường đi cụ thể cần thêm thời gian tỷ lệ với số cạnh trên đường đi.

Sự khác biệt này trở nên rõ ràng khi một chương trình phải trả về nhiều đường đi. Mảng cha chỉ cần \(O(V)\) bộ nhớ để biểu diễn cây tìm kiếm, nhưng nếu sao chép riêng toàn bộ đường đi từ nguồn đến từng đỉnh, tổng dữ liệu có thể lên đến \(O(V^2)\). Khi phân tích thuật toán, cần tính cả chi phí dựng đường đi, định dạng kết quả và lượng dữ liệu thực sự được xuất.

Sau bài học, người học có thể:

- Giải thích vai trò của mảng cha trong việc khôi phục đường đi sau BFS hoặc DFS.
- Tính thời gian và bộ nhớ cần thiết để dựng một đường đi có độ dài \(L\).
- Phân biệt chi phí tìm kiếm, chi phí khôi phục và chi phí xuất kết quả.
- Phân tích tổng chi phí khi xuất đường đi đến nhiều đỉnh hoặc cho nhiều truy vấn.
- Nhận biết khi nào cần lưu một cha, nhiều tiền nhiệm hoặc toàn bộ đường đi.
- Chọn cách biểu diễn kết quả phù hợp với giới hạn thời gian, bộ nhớ và kích thước đầu ra.

## 1. Tìm thấy đỉnh chưa có nghĩa là đã xuất đường đi

Giả sử cần tìm đường đi từ đỉnh nguồn \(s\) đến đỉnh đích \(t\). Trong lúc duyệt, BFS hoặc DFS đánh dấu các đỉnh đã phát hiện. Nếu chỉ cần trả lời câu hỏi có tồn tại đường đi hay không, trạng thái đã thăm có thể là đủ.

Nếu cần trả về chuỗi đỉnh cụ thể, thuật toán phải lưu thêm thông tin về cách mỗi đỉnh được phát hiện. Một cách phổ biến là mảng parent:

    parent[v]

Trong đó parent[v] lưu đỉnh đứng ngay trước v trên cây tìm kiếm. Khi phát hiện v từ u, ta gán:

    parent[v] = u

Với một nguồn duy nhất, đặt:

    parent[source] = NIL

Mỗi đỉnh được phát hiện lần đầu có đúng một cha trong cây BFS hoặc DFS. Các con trỏ cha tạo thành một cây tìm kiếm nếu chỉ xét các đỉnh đạt được từ nguồn. Đường đi từ nguồn đến một đỉnh là chuỗi cha đảo ngược, bắt đầu từ chính đỉnh đó.

Mảng cha cần \(O(V)\) bộ nhớ. Nó lưu một cấu trúc gọn để đại diện cho nhiều đường đi mà không phải sao chép từng đường.

## 2. Khôi phục một đường đi từ mảng cha

Giả sử t đã được phát hiện. Ta đi ngược từ t qua các con trỏ cha cho đến khi gặp s:

    path = []
    v = target

    while v is not NIL:
        path.append(v)
        if v == source:
            break
        v = parent[v]

    if path is empty or path[last] != source:
        return NO_PATH

    reverse(path)
    return path

Trong quá trình lần ngược, danh sách có thứ tự:

    target, ..., predecessor, ..., source

Sau khi đảo ngược, kết quả có thứ tự từ nguồn đến đích:

    source, ..., predecessor, ..., target

Nếu đường đi có \(L\) cạnh thì nó có \(L+1\) đỉnh. Vòng lặp thêm mỗi đỉnh đúng một lần, và thao tác đảo danh sách cũng tuyến tính theo số phần tử. Do đó:

\[
T_{\mathrm{reconstruct}}(L)=O(L+1),
\]

và bộ nhớ cho danh sách đường đi là:

\[
S_{\mathrm{path}}(L)=O(L+1).
\]

Với \(L\geq 1\), thường viết gọn là \(O(L)\). Trường hợp \(s=t\), đường đi chỉ gồm một đỉnh, không có cạnh; thời gian và bộ nhớ đều là \(O(1)\).

Nếu t không đạt được từ s, mảng cha không tạo được chuỗi kết thúc ở s. Có thể kiểm tra dist[target] bằng vô cực trước khi khôi phục, hoặc kiểm tra xem lần lần ngược có thực sự gặp nguồn hay không.

## 3. Chi phí tìm kiếm và khôi phục là hai thành phần

Với BFS trên danh sách kề, thời gian duyệt toàn đồ thị là \(O(V+E)\). Nếu sau đó cần dựng một đường đi dài \(L\), tổng chi phí là:

\[
T(V,E,L)=O(V+E)+O(L)=O(V+E+L).
\]

Vì một đường đi đơn trong đồ thị có tối đa \(V-1\) cạnh, \(L=O(V)\). Trong trường hợp chỉ xét bậc tiệm cận của toàn bộ thao tác, \(O(V+E+L)\) có thể rút gọn thành \(O(V+E)\). Dù vậy, tách riêng \(L\) vẫn hữu ích khi cần ước lượng thời gian xuất kết quả hoặc so sánh nhiều truy vấn sau một lần duyệt.

Nếu BFS dừng ngay khi phát hiện đích, thuật toán có thể không cần duyệt toàn bộ đồ thị. Chi phí thực tế phụ thuộc số đỉnh và cạnh đã khám phá trước khi tìm thấy đích. Cận xấu nhất vẫn là \(O(V+E)\), sau đó cộng thêm \(O(L)\) để dựng đường đi.

Nếu chỉ cần khoảng cách ngắn nhất đã lưu trong dist[target], việc đọc giá trị là \(O(1)\). Nếu cần danh sách các đỉnh trên đường đi, phải lần theo mảng cha và xuất \(L+1\) đỉnh. Vì vậy, trả về khoảng cách và trả về đường đi có chi phí đầu ra khác nhau.

## 4. Độ dài đường đi và kích thước đầu ra

Gọi:

- \(L\): số cạnh trên đường đi.
- \(L+1\): số đỉnh trên đường đi.
- \(B\): số ký tự hoặc byte cần ghi sau khi định dạng đường đi.

Nếu mỗi mã đỉnh có độ dài cố định và dấu phân cách có độ dài hằng số, \(B=\Theta(L+1)\). Khi mã đỉnh có độ dài biến đổi, \(B\) có thể lớn hơn đáng kể so với \(L\).

Một thuật toán phải ghi \(B\) ký tự ra thiết bị hoặc luồng dữ liệu cần ít nhất \(\Omega(B)\) thời gian chỉ để tạo ra đầu ra. Vì vậy, chi phí xuất kết quả có cận dưới theo chính kích thước kết quả:

\[
T_{\mathrm{output}}(B)=\Omega(B).
\]

Nếu việc định dạng mỗi mã đỉnh và ghi từng ký tự có chi phí tuyến tính theo độ dài của nó, tổng thời gian định dạng và ghi thường là \(O(B)\). Với mô hình mã đỉnh có độ dài hằng số, có thể gộp thành \(O(L+1)\).

Đây là lý do không thể mô tả toàn bộ tác vụ trả về đường đi chỉ bằng chi phí tìm kiếm. Khi đường đi rất dài, thời gian ghi kết quả có thể chiếm phần đáng kể của tổng thời gian.

## 5. BFS và DFS tạo ra đường đi khác nhau

Mảng cha phụ thuộc vào cách duyệt và thứ tự hàng xóm. BFS và DFS có thể tạo ra những đường đi hợp lệ khác nhau giữa cùng một cặp đỉnh.

### Đường đi do BFS tạo ra

BFS xử lý các đỉnh theo từng lớp khoảng cách tính từ nguồn. Khi lần đầu phát hiện v từ u, nó gán:

    parent[v] = u
    dist[v] = dist[u] + 1

Đường đi khôi phục từ mảng cha có số cạnh ít nhất trong đồ thị không trọng số. Nếu có nhiều đường đi cùng ngắn nhất, mảng cha thường chỉ giữ một đường, tùy thứ tự hàng xóm.

### Đường đi do DFS tạo ra

DFS gán cha khi lần đầu đi sâu đến một đỉnh chưa thăm. Chuỗi cha tạo ra một đường đi hợp lệ từ nguồn đến đỉnh đó, nhưng không nhất thiết ngắn nhất.

Ví dụ, từ s đến t có một đường trực tiếp gồm hai cạnh và một nhánh khác dài hơn nhiều. Nếu DFS đi sâu vào nhánh dài trước, đường đi đầu tiên được lưu có thể dài hơn đường ngắn nhất. Khôi phục đường đi từ mảng cha vẫn tốn \(O(L)\), nhưng không thể suy ra L là khoảng cách nhỏ nhất.

Do đó, chi phí khôi phục có cùng dạng cho BFS và DFS, còn ý nghĩa của đường đi phụ thuộc thuật toán tạo ra mảng cha.

## 6. Ví dụ lần theo mảng cha

Xét đồ thị có các cạnh:

    A -- B
    |    |
    C -- E -- F

Giả sử BFS bắt đầu tại A và tạo mảng cha:

| Đỉnh | parent | dist |
|---|---|---:|
| A | NIL | 0 |
| B | A | 1 |
| C | A | 1 |
| E | B | 2 |
| F | E | 3 |

Muốn khôi phục đường đi từ A đến F:

1. Bắt đầu ở F, thêm F vào danh sách.
2. Theo parent[F], đến E; thêm E.
3. Theo parent[E], đến B; thêm B.
4. Theo parent[B], đến A; thêm A.
5. Gặp nguồn nên dừng; đảo danh sách.

Danh sách trước khi đảo là:

    [F, E, B, A]

Kết quả sau khi đảo là:

    [A, B, E, F]

Đường đi có \(L=3\) cạnh và 4 đỉnh. Khôi phục cần một số thao tác tỷ lệ với 4, không phải quét lại toàn bộ đồ thị.

## 7. Một cây cha có thể đại diện cho nhiều đường đi

Sau một lần BFS từ nguồn s, mảng parent lưu một cây BFS. Mỗi đỉnh đạt được có một chuỗi cha duy nhất trong cây, nên có thể khôi phục đường đi đến mọi đỉnh mà không cần chạy BFS lại.

Nếu cần xuất đường đi đến các đỉnh t1, t2, ..., tq, gọi Li là số cạnh trên đường đi từ nguồn đến ti. Sau một lần BFS:

\[
T=O(V+E)+\sum_{i=1}^{q}O(L_i+1).
\]

Nếu mỗi đường được xuất riêng, tổng số đỉnh được ghi là:

\[
S_{\mathrm{output}}=\sum_{i=1}^{q}(L_i+1).
\]

Ví dụ, xét một đường thẳng gồm V đỉnh, nguồn ở một đầu. Đường đi đến đỉnh thứ i có i-1 cạnh. Nếu xuất đường đi đến mọi đỉnh, tổng số đỉnh được ghi là:

\[
1+2+\cdots+V
=\frac{V(V+1)}{2}
=\Theta(V^2).
\]

Phần duyệt đồ thị chỉ tốn \(O(V+E)\), nhưng xuất tất cả các đường riêng lẻ có thể tốn \(\Theta(V^2)\). Đây là chi phí bắt buộc do kích thước đầu ra, không phải do BFS kém hiệu quả.

Nếu chỉ cần biểu diễn cây cha, có thể xuất mỗi cặp (đỉnh, cha) một lần. Kết quả này chỉ có \(O(V)\) cặp và đủ để khôi phục đường đi sau đó. Nó không tương đương với việc xuất đầy đủ mọi đường đi.

## 8. Tránh sao chép toàn bộ đường đi ở mỗi đỉnh

Một cách cài đặt dễ viết nhưng tốn kém là khi phát hiện một đỉnh v, sao chép toàn bộ đường đi đến cha của nó rồi nối thêm v:

    path[v] = copy(path[parent[v]])
    path[v].append(v)

Với đồ thị dạng đường thẳng, đường đi đến các đỉnh có độ dài lần lượt 1, 2, ..., V. Tổng số phần tử được sao chép là:

\[
\sum_{i=1}^{V}i=\Theta(V^2).
\]

Cách này có thể làm thời gian và bộ nhớ tăng lên bậc hai dù BFS chỉ cần \(O(V+E)\).

Lưu một con trỏ cha cho mỗi đỉnh chỉ tốn \(O(V)\) bộ nhớ. Khi có yêu cầu cụ thể, thuật toán mới lần theo chuỗi cha để dựng đường đi tương ứng. Đây là cách biểu diễn tiết kiệm khi nhiều đường đi có chung các tiền tố.

Tuy nhiên, nếu ứng dụng thực sự cần giữ đồng thời toàn bộ danh sách đường đi đã dựng, bộ nhớ phải ít nhất tỷ lệ với tổng kích thước các danh sách đó. Không có cách nén nào loại bỏ được chi phí lưu trữ nếu hợp đồng đầu ra yêu cầu mọi đường đi ở dạng tường minh.

## 9. Một đường ngắn nhất hay tất cả đường ngắn nhất?

Mảng cha đơn chỉ lưu một tiền nhiệm cho mỗi đỉnh. Nếu có nhiều đường đi ngắn nhất đến cùng một đỉnh, các đường khác không được giữ lại.

Nếu cần tìm tất cả đường đi ngắn nhất trong đồ thị không trọng số, BFS có thể lưu danh sách tiền nhiệm:

    if dist[v] is infinity:
        dist[v] = dist[u] + 1
        predecessors[v] = [u]
        enqueue(queue, v)
    elif dist[v] == dist[u] + 1:
        predecessors[v].append(u)

Các cạnh tiền nhiệm chỉ nối từ lớp khoảng cách d sang lớp d+1, vì vậy cấu trúc tiền nhiệm theo khoảng cách là một DAG. Số cạnh tiền nhiệm được lưu không vượt quá số cạnh đã xét, nên bộ nhớ có thể là \(O(V+E)\).

Tuy nhiên, số đường đi ngắn nhất có thể rất lớn, thậm chí tăng theo hàm mũ. Ví dụ, qua k tầng, mỗi tầng có hai lựa chọn độc lập và các cạnh nối mọi lựa chọn ở tầng trước với mọi lựa chọn ở tầng sau, số đường đi ngắn nhất có thể là \(2^k\). Việc lưu DAG tiền nhiệm vẫn gọn, nhưng liệt kê từng đường đi phải tốn ít nhất thời gian tỷ lệ với tổng kích thước các đường được xuất.

Nếu mục tiêu chỉ là đếm số đường ngắn nhất, có thể dùng quy hoạch động trên các lớp BFS thay vì liệt kê. Nếu chỉ cần một đường, mảng cha đơn là đủ và thường tiết kiệm hơn.

## 10. Nhiều truy vấn đường đi

Chi phí phụ thuộc vào cách truy vấn được tổ chức.

### Nhiều đích, cùng một nguồn

Nếu nguồn cố định và có nhiều đích, chạy BFS một lần để tạo parent và dist, sau đó khôi phục từng đường theo yêu cầu. Tổng chi phí cho q đường được xuất là:

\[
O(V+E)+O\left(\sum_{i=1}^{q}(L_i+1)\right).
\]

Nếu có nhiều truy vấn lặp lại cùng đích, có thể lưu kết quả đã dựng để tránh khôi phục lại, đổi lại bộ nhớ tăng theo tổng kích thước đường đã lưu.

### Nhiều cặp nguồn và đích khác nhau

Nếu mỗi truy vấn có nguồn khác nhau và không có cấu trúc tiền xử lý đặc biệt, có thể phải chạy BFS hoặc DFS mới cho từng truy vấn. Với q truy vấn BFS toàn đồ thị:

\[
T=O(q(V+E))+\text{chi phí xuất các đường đi}.
\]

Nếu đồ thị không thay đổi và số truy vấn lớn, có thể cân nhắc tiền xử lý tùy yêu cầu: lưu cây từ một số nguồn thường dùng, dùng thuật toán đường đi ngắn nhất mọi cặp, hoặc xây chỉ mục phù hợp. Mỗi lựa chọn làm thay đổi thời gian tiền xử lý và bộ nhớ.

### Xuất nhiều đường đi

Gọi Li là số cạnh của đường đi thứ i. Dù tìm kiếm được tiền xử lý nhanh đến đâu, tổng chi phí ghi các đường tường minh vẫn có cận dưới:

\[
\Omega\left(\sum_{i=1}^{q}(L_i+1)\right)
\]

với mô hình mỗi đỉnh xuất ra có kích thước hằng số. Khi mã đỉnh có độ dài thay đổi, thay tổng số đỉnh bằng tổng số byte đầu ra.

## 11. Bộ nhớ khi khôi phục đường đi

Một lần BFS/DFS thường dùng:

- Mảng visited: \(O(V)\).
- Mảng parent: \(O(V)\).
- Mảng dist nếu cần: \(O(V)\).
- Hàng đợi BFS hoặc ngăn xếp DFS: tối đa \(O(V)\).

Các mảng và cấu trúc điều khiển này cần \(O(V)\) bộ nhớ phụ, ngoài bộ nhớ lưu đồ thị.

Khi dựng một đường đi dài L:

- Danh sách kết quả cần \(O(L+1)\) bộ nhớ.
- Nếu dùng đệ quy để in từ nguồn đến đích theo chuỗi cha, ngăn xếp lời gọi có thể sâu \(O(L)\).
- Nếu dùng danh sách rồi đảo, cần vùng lưu \(O(L+1)\), nhưng không cần đệ quy.

Vì \(L\le V-1\) với đường đi đơn, bộ nhớ cho một đường không vượt \(O(V)\). Nếu xuất nhiều đường và giữ tất cả trong RAM, bộ nhớ phải tính theo tổng kích thước các đường được giữ, có thể lớn hơn \(O(V)\).

## 12. Định dạng và xuất kết quả

Chi phí xuất còn phụ thuộc cách biểu diễn kết quả:

| Dạng kết quả | Kích thước điển hình | Chi phí tạo và ghi |
|---|---:|---:|
| Chỉ khoảng cách | Một số nguyên | \(O(1)\) sau khi đã có dist |
| Một đường gồm các đỉnh | \(L+1\) mã đỉnh | \(O(B)\), thường \(O(L)\) nếu mã có độ dài hằng số |
| Danh sách cặp cha | Tối đa V cặp | \(O(V)\) cặp |
| Tất cả đường đến mọi đỉnh | \(\sum_v(L_v+1)\) đỉnh | Tỷ lệ với kích thước đầu ra |
| Tất cả đường ngắn nhất | Có thể tăng theo hàm mũ | Output-sensitive, ít nhất bằng kích thước đầu ra |

Nếu chương trình ghi kết quả vào tệp hoặc gửi qua mạng, bộ đệm I/O có thể làm thay đổi hằng số và cách phân bổ thời gian, nhưng không loại bỏ cận dưới theo số byte phải ghi. Có thể ghi theo khối để giảm số lần gọi hệ thống, trong khi tổng số byte vẫn giữ nguyên.

Khi đánh giá hiệu năng, cần phân biệt:

- Thời gian tính toán trong bộ nhớ.
- Thời gian tạo chuỗi hoặc chuyển đổi mã đỉnh thành văn bản.
- Thời gian ghi dữ liệu ra thiết bị hoặc truyền qua mạng.

Nếu đầu ra lớn, I/O có thể chi phối thời gian chạy dù phần tìm kiếm đã hoàn tất nhanh.

## 13. Đường đi có trọng số và dữ liệu tiền nhiệm

Với đồ thị không trọng số, BFS có thể lưu parent để khôi phục đường đi ít cạnh nhất. Với đồ thị có trọng số không âm, Dijkstra thường lưu đỉnh tiền nhiệm mỗi khi khoảng cách được cải thiện:

    if candidate < dist[v]:
        dist[v] = candidate
        parent[v] = u

Sau khi thuật toán kết thúc, lần theo parent từ đích về nguồn vẫn khôi phục một đường đi ngắn nhất. Nếu đường có L cạnh, chi phí khôi phục và xuất vẫn là \(O(L)\), ngoài chi phí tìm đường.

Với Bellman-Ford hoặc các thuật toán đường đi khác, nguyên tắc tương tự: phải cập nhật thông tin tiền nhiệm nhất quán với lần cải thiện khoảng cách. Nếu đồ thị có chu trình âm ảnh hưởng đến đích, có thể không tồn tại đường đi ngắn nhất hữu hạn; cần phát hiện trường hợp đó trước khi khôi phục.

Nếu trọng số bằng nhau hoặc có nhiều đường cùng tổng trọng số tối ưu, một mảng cha đơn chỉ lưu một lựa chọn. Muốn giữ mọi đường tối ưu, cần cấu trúc tiền nhiệm nhiều nhánh và phải tính đến khả năng số đường được liệt kê rất lớn.

## 14. Quy trình phân tích chi phí khôi phục và xuất

Khi bài toán yêu cầu trả về đường đi, hãy phân tích theo các bước:

1. **Xác định yêu cầu đầu ra.** Chỉ cần khoảng cách, một đường, cây cha hay tất cả đường?
2. **Xác định thuật toán tạo tiền nhiệm.** BFS, DFS, Dijkstra hay thuật toán khác? Đường được lưu có đảm bảo tối ưu theo tiêu chí cần thiết không?
3. **Kiểm tra khả năng đạt đích.** Dùng trạng thái thăm hoặc khoảng cách để phát hiện trường hợp không có đường.
4. **Đếm số đỉnh trên đường.** Nếu có L cạnh, kết quả chứa L+1 đỉnh.
5. **Đếm thao tác khôi phục.** Mỗi con trỏ cha được đi qua một lần; đảo danh sách hoặc dùng ngăn xếp cũng tuyến tính.
6. **Đếm kích thước đầu ra.** Dùng B byte nếu độ dài mã đỉnh thay đổi; không mặc định mỗi đỉnh chỉ tốn một đơn vị khi đang phân tích I/O.
7. **Cộng với chi phí tìm kiếm.** Ví dụ BFS danh sách kề là \(O(V+E)\), rồi cộng \(O(L+B)\) tùy mô hình định dạng và ghi.
8. **Xét số truy vấn.** Cộng chi phí từng đường được xuất; không chỉ nhân chi phí tìm kiếm nếu đã tái sử dụng một cây BFS.
9. **Tính bộ nhớ giữ kết quả.** Phân biệt mảng cha dùng chung với danh sách đường đi được sao chép và lưu đồng thời.

Một biểu thức tổng quát cho một lần tìm kiếm và xuất một đường là:

\[
T_{\mathrm{total}}
=T_{\mathrm{search}}+O(L)+O(B).
\]

Nếu mã đỉnh có độ dài hằng số, \(B=O(L+1)\), nên phần khôi phục và xuất là \(O(L+1)\).

## 15. Những lỗi phân tích thường gặp

**Cho rằng BFS đã tự tạo ra danh sách đường đi.** BFS thường chỉ lưu thứ tự phát hiện, khoảng cách và cha. Muốn có chuỗi đỉnh cụ thể, phải lần theo mảng cha.

**Bỏ qua chi phí đảo danh sách.** Lần ngược cha tạo thứ tự từ đích về nguồn. Để xuất theo chiều nguồn đến đích, cần đảo danh sách hoặc dùng một ngăn xếp/đệ quy; các thao tác này vẫn cần thời gian tuyến tính theo L.

**Báo chi phí tìm kiếm mà không tính đầu ra.** Nếu kết quả có L+1 đỉnh hoặc B byte, việc tạo và ghi chúng có chi phí ít nhất tỷ lệ với kích thước đầu ra.

**Sao chép đường đi đến từng đỉnh trong lúc duyệt.** Cách này có thể tạo tổng chi phí \(\Theta(V^2)\) trên đồ thị dạng đường. Lưu mảng cha gọn hơn khi chỉ cần khôi phục đường theo yêu cầu.

**Nhầm đường đi DFS với đường đi ngắn nhất.** DFS tạo đường đi theo cây khám phá; BFS mới đảm bảo ít cạnh nhất trong đồ thị không trọng số.

**Cho rằng một mảng cha lưu tất cả đường ngắn nhất.** Một cha cho mỗi đỉnh chỉ đại diện một đường. Muốn lưu tất cả đường ngắn nhất, cần nhiều tiền nhiệm và có thể phải xuất số đường tăng theo hàm mũ.

**Quên cộng chi phí của nhiều truy vấn.** Nếu một cây BFS được tái sử dụng, phần tìm kiếm chỉ tính một lần nhưng mỗi đường được yêu cầu vẫn cần khôi phục và xuất.

## 16. Bài tập tự kiểm tra

### Bài 1. Một đường đi

Một đường đi từ s đến t có 120 cạnh. Hãy xác định số đỉnh được lưu trong danh sách kết quả và thời gian khôi phục theo số cạnh.

**Gợi ý:** Đường đi có một đỉnh đầu và thêm một đỉnh sau mỗi cạnh.

### Bài 2. Tách chi phí

Một BFS trên danh sách kề có V=10.000, E=30.000. Sau khi tìm được đích, đường đi có L=500 cạnh. Hãy viết biểu thức chi phí tổng và giải thích phần nào là chi phí khôi phục.

**Gợi ý:** Cộng chi phí duyệt đồ thị với chi phí lần theo 500 con trỏ cha và đảo danh sách.

### Bài 3. Xuất đường đến mọi đỉnh

Một đồ thị là đường thẳng gồm V đỉnh, nguồn ở một đầu. Nếu xuất đường đi từ nguồn đến từng đỉnh, tổng số đỉnh phải ghi có bậc bao nhiêu?

**Gợi ý:** Cộng \(1+2+\cdots+V\).

### Bài 4. Một cha hay nhiều tiền nhiệm

Một đỉnh có ba đường đi ngắn nhất khác nhau từ nguồn. Mảng cha đơn lưu được bao nhiêu đường? Cần thay đổi cấu trúc dữ liệu thế nào nếu muốn liệt kê cả ba?

**Gợi ý:** Lưu danh sách các tiền nhiệm có khoảng cách nhỏ hơn đúng một đơn vị và xét khả năng có nhiều đường.

### Bài 5. Đầu ra lớn

Một dịch vụ đã tính sẵn đường đi nhưng phải gửi 5 MB dữ liệu đường đi qua mạng. Vì sao thời gian trả lời không thể chỉ được đánh giá bằng số thao tác trên đồ thị?

**Gợi ý:** Phân tích cận dưới theo số byte cần định dạng và truyền.

## 17. Kết luận

Khôi phục đường đi thường dựa trên mảng cha được tạo trong quá trình BFS, DFS hoặc thuật toán đường đi ngắn nhất. Với đường có L cạnh, cần lần theo L+1 đỉnh và đảo hoặc sắp xếp lại thứ tự, nên chi phí khôi phục là \(O(L+1)\). Xuất kết quả cần thêm thời gian tỷ lệ với số ký tự hoặc byte phải ghi.

Khi chỉ cần một đường, mảng cha dùng \(O(V)\) bộ nhớ và cho phép dựng đường theo yêu cầu. Khi xuất nhiều đường, phải cộng độ dài của từng đường; tổng đầu ra có thể lớn hơn nhiều chi phí duyệt ban đầu. Hãy luôn tách chi phí tìm kiếm, khôi phục, định dạng, truyền dữ liệu và bộ nhớ kết quả để đánh giá đúng toàn bộ tác vụ.
