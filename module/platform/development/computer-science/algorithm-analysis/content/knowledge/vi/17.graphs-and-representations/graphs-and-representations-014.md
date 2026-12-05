# Chi phí khôi phục đường đi và xuất kết quả

Nhiều thuật toán trên đồ thị không chỉ cần xác định một đích có thể đạt tới hay tính khoảng cách đến đích. Chúng còn phải trả về **đường đi cụ thể**: danh sách đỉnh, danh sách cạnh hoặc các trọng số trên đường đi từ nguồn đến đích. Phần tìm đường và phần khôi phục, xuất đường đi có chi phí khác nhau và cần được phân tích riêng.

Trong DFS, BFS, Dijkstra và các thuật toán đường đi ngắn nhất, ta thường lưu mảng **parent** (đỉnh trước) hoặc **predecessor** (đỉnh tiền nhiệm). Khi thuật toán phát hiện một đỉnh v qua u hoặc tìm được cách đi tốt hơn đến v qua u, nó ghi nhận u là predecessor của v. Sau khi tìm kiếm kết thúc, ta lần ngược từ đích theo các con trỏ này để dựng lại đường đi.

Nếu đường đi có L cạnh thì có L+1 đỉnh. Chỉ riêng việc tạo và xuất danh sách đỉnh đã cần thời gian tỉ lệ với kích thước đầu ra, tức \(\Omega(L+1)\) trong mô hình mỗi đỉnh được ghi như một đơn vị. Vì vậy, khi đánh giá thuật toán, cần tách chi phí tìm kiếm, khôi phục đường đi, định dạng kết quả và I/O. Một thuật toán có thể tìm được đường đi nhanh nhưng vẫn phải tốn thời gian tuyến tính theo số phần tử cần xuất.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Đồ thị và biểu diễn** và tập trung vào cách lưu tiền nhiệm, khôi phục đường đi, tính chi phí theo kích thước đầu ra và lựa chọn cách xuất kết quả phù hợp.

Sau bài học, bạn có thể:

- Phân biệt chi phí tìm kiếm đường đi với chi phí khôi phục và xuất đường đi.
- Sử dụng mảng parent hoặc predecessor để lưu cấu trúc đường đi.
- Khôi phục đường đi từ đích về nguồn rồi đảo thứ tự.
- Xử lý trường hợp không có đường đi, nguồn trùng đích và chuỗi tiền nhiệm không hợp lệ.
- Phân tích thời gian khôi phục một đường đi theo số cạnh hoặc số đỉnh trên đường.
- Tính tổng chi phí khi xuất đường đi đến nhiều đích.
- Giải thích vì sao lưu toàn bộ đường đi cho từng đỉnh có thể làm bộ nhớ tăng lên bậc hai.
- Tách chi phí định dạng, truyền dữ liệu và I/O khỏi chi phí thuật toán cốt lõi.

## 1. Đường đi và kích thước đầu ra

Cho đồ thị \(G=(V,E)\). Một đường đi từ nguồn s đến đích t là dãy đỉnh:

\[
P=(v_0,v_1,\ldots,v_L)
\]

trong đó \(v_0=s\), \(v_L=t\), và mỗi cặp liên tiếp được nối bởi một cạnh hoặc cung đúng hướng.

Nếu đường đi có L cạnh thì nó có L+1 đỉnh. Cần nói rõ đang đo độ dài theo số cạnh hay số đỉnh để tránh sai lệch một đơn vị trong công thức.

### 1.1. Nguồn trùng đích

Nếu \(s=t\), đường đi có 0 cạnh nhưng danh sách đỉnh thường chứa một phần tử:

\[
P=(s)
\]

Vì vậy, chi phí xuất đường đi nên được biểu diễn theo L+1 thay vì chỉ L.

### 1.2. Không có đường đi

Nếu không tồn tại đường từ s đến t, thuật toán phải biểu diễn rõ trạng thái không đạt tới, chẳng hạn trả về NOT_FOUND hoặc một kết quả tùy chọn không chứa đường đi. Không nên trả về danh sách rỗng mà không định nghĩa ý nghĩa, vì danh sách rỗng có thể bị hiểu nhầm là dữ liệu chưa khởi tạo hoặc đường đi hợp lệ có 0 đỉnh.

### 1.3. Đầu ra gồm đỉnh, cạnh hay cả hai

Tùy yêu cầu, đường đi có thể được biểu diễn bằng danh sách đỉnh, danh sách mã cạnh, danh sách cặp đỉnh-cạnh hoặc danh sách đỉnh kèm trọng số. Nếu đồ thị có cạnh song song, chỉ lưu predecessor vertex có thể không xác định chính xác cạnh được chọn. Khi cần xuất cạnh cụ thể, lưu thêm parent_edge[v].

Với nhãn đỉnh hoặc cạnh có độ dài biến đổi, số phần tử chưa phản ánh đầy đủ kích thước đầu ra. Cần xét tổng byte hoặc ký tự được ghi.

## 2. Lưu đường đi bằng predecessor

Thay vì lưu toàn bộ đường đi khi phát hiện từng đỉnh, thuật toán thường chỉ lưu đỉnh đứng ngay trước nó trên đường đi đã chọn:

\[
parent[v]=u
\]

Đối với nguồn s, thường đặt \(parent[s]=NONE\). Nếu v chưa được phát hiện hoặc không đạt tới, parent[v] cũng có thể là NONE; do đó cần một trạng thái reached hoặc khoảng cách vô cực để phân biệt nguồn với đỉnh chưa đạt tới.

### 2.1. Ví dụ

Giả sử đường đi được chọn là:

\[
A\rightarrow C\rightarrow D\rightarrow F
\]

| Đỉnh | parent |
|---|---|
| A | NONE |
| C | A |
| D | C |
| F | D |

Muốn khôi phục đường từ A đến F, ta bắt đầu tại F rồi lần theo F, D, C, A. Đây là thứ tự ngược. Đảo danh sách ta nhận được A, C, D, F.

### 2.2. Vì sao predecessor tiết kiệm bộ nhớ?

Với V đỉnh, mảng parent cần O(V) ô nhớ. Mỗi đỉnh đạt tới chỉ cần lưu một liên kết về đỉnh trước.

Nếu lưu đầy đủ đường đi từ nguồn đến từng đỉnh, một đỉnh ở độ sâu d cần d+1 phần tử. Tổng độ dài các đường có thể lên đến bậc hai. Lưu parent trì hoãn việc tạo danh sách đầy đủ cho đến khi có truy vấn.

### 2.3. Cấu trúc parent phải hợp lệ

Với một nguồn cố định, các con trỏ parent thường tạo thành một cây gốc tại nguồn trên tập đỉnh đạt tới. Mỗi đỉnh khác nguồn có một cha. Chuỗi parent từ đỉnh bất kỳ phải kết thúc ở nguồn và không chứa chu trình.

Trong BFS, parent[v] thường được gán khi v được phát hiện lần đầu. Trong Dijkstra, parent[v] được cập nhật khi tìm được đường đi tốt hơn qua u. Quy tắc cập nhật phải phù hợp với tính đúng đắn của thuật toán.

Nếu parent có chu trình hoặc trỏ đến đỉnh không thuộc đường đi từ nguồn, thủ tục khôi phục phải phát hiện dữ liệu không hợp lệ thay vì lặp vô hạn.

## 3. Khôi phục một đường đi

Cách phổ biến là lần theo parent từ đích về nguồn, lưu các đỉnh vào danh sách tạm rồi đảo danh sách.

    function reconstruct_path(source, target, parent, reached, V):
        if source == target:
            return [source]

        if not reached[target]:
            return NOT_FOUND

        reversed_path = empty list
        current = target

        for step = 0 to |V| - 1:
            if current == NONE:
                return INVALID_PARENT_CHAIN

            reversed_path.append(current)

            if current == source:
                reverse(reversed_path)
                return reversed_path

            current = parent[current]

        return INVALID_PARENT_CHAIN

Giới hạn \(|V|\) bước ngăn vòng lặp vô hạn nếu parent bị lỗi hoặc chứa chu trình. Một đường đi đơn trong đồ thị V đỉnh có tối đa V-1 cạnh, nên chuỗi hợp lệ luôn kết thúc ở nguồn trong giới hạn này.

Nếu không có mảng reached riêng, có thể dùng khoảng cách vô cực hoặc trạng thái tương đương để kiểm tra đích đã được phát hiện hay chưa.

### 3.1. Vì sao lần ngược rồi đảo là đúng?

Giả sử parent[v] luôn là đỉnh ngay trước v trên đường đi từ nguồn s. Khi bắt đầu tại t và liên tục đi đến parent[current], ta thu được:

\[
t,\ldots,v_2,v_1,s
\]

Đảo danh sách cho:

\[
s,v_1,v_2,\ldots,t
\]

Mỗi cặp liên tiếp trong danh sách sau đảo có quan hệ predecessor theo chiều từ nguồn đến đích, nên là một cạnh hoặc cung hợp lệ.

### 3.2. Dùng ngăn xếp

Có thể đẩy các đỉnh lần ngược vào stack. Khi lấy ra khỏi stack, thứ tự sẽ là nguồn đến đích. Cách này vẫn cần O(L+1) bộ nhớ. Đảo mảng tại chỗ và dùng stack có cùng bậc thời gian và bộ nhớ.

### 3.3. Dùng đệ quy để xuất

    function print_path_to(v, source, parent):
        if v == source:
            print(source)
            return

        if parent[v] == NONE:
            report_not_found()
            return

        print_path_to(parent[v], source, parent)
        print(v)

Cách này xuất theo thứ tự nguồn đến đích mà không cần mảng đảo riêng, nhưng ngăn xếp lời gọi có độ sâu L+1. Đường rất dài có thể gây tràn ngăn xếp. Nếu parent không được bảo đảm hợp lệ, cần thêm kiểm tra chu trình hoặc giới hạn độ sâu.

## 4. Chi phí khôi phục một đường đi

Gọi L là số cạnh trên đường đi. Danh sách đỉnh có L+1 phần tử. Lần theo parent thăm mỗi đỉnh trên đường đúng một lần; thêm phần tử vào danh sách tạm có chi phí O(1) khấu hao mỗi lần, còn đảo danh sách cần O(L+1) thao tác.

Do đó:

\[
T_{\text{reconstruct}}(L)=O(L+1)
\]

Nếu phải trả về danh sách đỉnh tường minh:

\[
T_{\text{output}}(L)=\Omega(L+1)
\]

Đây là cận dưới theo kích thước đầu ra: thuật toán phải ghi ít nhất từng phần tử cần trả về.

Vì vậy, chi phí khôi phục và xuất một đường đi là:

\[
\boxed{\Theta(L+1)}
\]

trong mô hình mỗi lần đọc parent, thêm phần tử, đảo và ghi một đỉnh có chi phí hằng số.

### 4.1. Tách tìm kiếm và khôi phục

Với BFS trên đồ thị không trọng số dùng danh sách kề:

- BFS từ nguồn có cận tổng quát O(V+E).
- Khôi phục một đường đi có chi phí O(L+1).
- Xuất danh sách đỉnh cần ít nhất \(\Omega(L+1)\).

Nếu chỉ xuất một đường:

\[
T=O(V+E+L)
\]

Vì đường đi đơn trong cây BFS có L không vượt V-1, phần khôi phục không làm tăng bậc tổng thể. Tuy nhiên, vẫn cần tách riêng khi một kết quả tìm kiếm được dùng để khôi phục nhiều lần, nhãn dài hoặc I/O chi phối.

### 4.2. Đường đi dài nhất có thể gần V

Với đường đi đơn trong đồ thị V đỉnh:

\[
0\leq L\leq V-1
\]

Trong đồ thị là một đường thẳng, đường từ đầu này đến đầu kia có V-1 cạnh. Vì vậy, khôi phục có thể tốn O(V); không nên giả định mọi đường đi đều ngắn.

### 4.3. Đường có trọng số

Trọng số không làm thay đổi số bước lần theo parent. Nếu đường có L cạnh, vẫn cần L lần chuyển predecessor và L+1 đỉnh để xuất. Nếu xuất thêm trọng số từng cạnh, cần thêm một lần đọc trọng số cho mỗi cạnh; chi phí vẫn O(L) khi thao tác số học và đọc trọng số có chi phí hằng số.

## 5. Khôi phục sau BFS và Dijkstra

Mảng parent thường được tạo trong quá trình tìm kiếm, nhưng quy tắc gán parent phụ thuộc thuật toán.

### 5.1. BFS

Khi BFS phát hiện v lần đầu từ u:

    visited[v] = true
    parent[v] = u
    distance[v] = distance[u] + 1
    enqueue(v)

BFS xử lý theo lớp khoảng cách tăng dần, nên lần đầu phát hiện v cho khoảng cách ngắn nhất theo số cạnh từ nguồn. Chuỗi parent khôi phục một đường đi ngắn nhất theo số cạnh.

Nếu có nhiều đường đi ngắn nhất, thứ tự láng giềng quyết định đường nào được chọn đầu tiên. Khoảng cách không đổi nhưng danh sách đỉnh có thể khác.

### 5.2. Dijkstra

Với trọng số cạnh không âm, Dijkstra cập nhật khoảng cách và predecessor khi tìm được đường đi tốt hơn:

    if dist[u] + weight(u, v) < dist[v]:
        dist[v] = dist[u] + weight(u, v)
        parent[v] = u
        push_or_decrease_key(v)

Sau khi thuật toán kết thúc, lần theo parent từ t về s khôi phục một đường đi ngắn nhất theo tổng trọng số. Dijkstra thông thường yêu cầu trọng số không âm; với cạnh âm, không thể áp dụng kết luận đúng đắn này.

Nếu có nhiều đường cùng trọng số, cần quy định quy tắc phá hòa nếu muốn kết quả xác định. Cài đặt cũng phải bảo đảm quy tắc cập nhật parent không tạo chu trình.

### 5.3. Bellman-Ford và chu trình âm

Bellman-Ford xử lý được cạnh âm và tìm khoảng cách ngắn nhất hữu hạn khi không có chu trình âm có thể đạt tới làm khoảng cách không bị chặn dưới.

Parent được cập nhật khi phép nới lỏng cải thiện khoảng cách. Nếu có chu trình âm ảnh hưởng đến đích, không tồn tại đường đi ngắn nhất hữu hạn theo nghĩa thông thường. Phải xử lý trạng thái chu trình âm trước khi khôi phục và xuất kết quả.

### 5.4. Cạnh song song

Nếu có nhiều cạnh giữa u và v, parent[v]=u chỉ xác định đỉnh trước, không xác định cạnh cụ thể. Khi cần xuất cạnh đã chọn, lưu cả:

    parent_vertex[v] = u
    parent_edge[v] = edge_id

Điều này quan trọng khi các cạnh song song có trọng số hoặc nhãn khác nhau.

## 6. Khôi phục đường đi đến nhiều đích

Sau một lần tìm kiếm từ nguồn s, ta có thể có parent cho mọi đỉnh đạt tới. Gọi \(L_t\) là số cạnh trên đường được khôi phục đến đích t. Với tập đích Q:

\[
T_{\text{paths}}=O\left(\sum_{t\in Q}(L_t+1)\right)
\]

Công thức tính riêng mỗi lần tạo danh sách đường đi. Nếu các đường có tiền tố chung, việc khôi phục độc lập sẽ lần lại cùng tiền tố nhiều lần.

### 6.1. Ví dụ cây đường thẳng

Xét cây:

\[
v_0-v_1-v_2-\cdots-v_{n-1}
\]

Lấy \(v_0\) làm nguồn. Đường đến \(v_i\) có i cạnh và i+1 đỉnh. Nếu xuất đường đi đến mọi đỉnh, tổng số đỉnh được ghi là:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

Riêng đầu ra đã có kích thước \(\Theta(n^2)\). Dù BFS tạo parent trong O(V+E)=O(n), xuất mọi đường đi tường minh vẫn cần \(\Theta(n^2)\) thời gian.

### 6.2. Xuất cây predecessor

Nếu người dùng cần truy vấn đường đi về sau, có thể lưu hoặc xuất cây predecessor thay vì mọi đường:

- Một parent cho mỗi đỉnh đạt tới.
- Mã gốc hoặc mã thành phần nếu cần.
- Khoảng cách nếu cần.

Cây có tối đa V-1 cạnh nên kích thước O(V). Đường đến một đích cụ thể được khôi phục sau đó với chi phí O(L+1).

### 6.3. Truy vấn lặp lại

Nếu cùng một đường đi được yêu cầu nhiều lần, có thể cache danh sách đã khôi phục để giảm thời gian lần theo parent. Đổi lại, bộ nhớ tăng theo tổng kích thước các đường đã lưu.

Nếu parent hoặc đồ thị thay đổi, đường đã cache có thể không còn hợp lệ. Cache cần gắn với phiên bản dữ liệu hoặc được vô hiệu hóa khi cập nhật.

## 7. Không lưu toàn bộ đường đi cho mọi đỉnh một cách tùy tiện

Một cách cài đặt đơn giản là khi phát hiện v, sao chép đường của u rồi nối v:

    path[v] = copy(path[u])
    path[v].append(v)

Cách này tiện vì có thể trả đường đi ngay, nhưng sao chép tiền tố nhiều lần.

Trong cây đường thẳng có n đỉnh, đường từ nguồn đến đỉnh thứ i có i+1 phần tử. Tổng số phần tử được lưu là:

\[
\sum_{i=0}^{n-1}(i+1)=\frac{n(n+1)}2
\]

Bộ nhớ tăng thành \(\Theta(n^2)\), trong khi mảng parent chỉ cần O(n).

### 7.1. Chi phí sao chép

Nếu tạo path[v] bằng cách sao chép path[u], công việc tỷ lệ với độ sâu của v trong cây predecessor. Tổng thời gian là:

\[
O\left(\sum_{v\in R}(depth(v)+1)\right)
\]

với R là tập đỉnh đạt tới từ nguồn. Trên cây đường thẳng, tổng này là \(\Theta(V^2)\). Với cây cân bằng, tổng độ sâu có thể gần \(O(V\log V)\).

### 7.2. Khi lưu path đầy đủ có thể hợp lý

Cách này có thể phù hợp nếu số đích nhỏ, đường đi ngắn, truy vấn lặp lại thường xuyên và bộ nhớ đủ, hoặc API cần giữ bản sao độc lập. Cần so sánh chi phí xây dựng một lần với chi phí truy vấn và bộ nhớ trong toàn bộ vòng đời dữ liệu.

## 8. Cận dưới do kích thước đầu ra

Giả sử đầu ra cần liệt kê q đỉnh. Nếu mỗi đỉnh được ghi như một đơn vị, thuật toán cần ít nhất q thao tác ghi:

\[
T_{\text{emit}}=\Omega(q)
\]

Với đường đi có L cạnh, q=L+1:

\[
T_{\text{emit}}=\Omega(L+1)
\]

Không thể xuất một danh sách tường minh có nhiều phần tử trong thời gian hằng số nếu mỗi phần tử phải được ghi.

### 8.1. Nhãn có độ dài biến đổi

Nếu tên đỉnh là chuỗi, gọi \(b_i\) là số byte của nhãn đỉnh thứ i và \(d_i\) là số byte phân cách/cú pháp. Tổng số byte:

\[
B=\sum_{i=0}^{L}b_i+\sum_i d_i
\]

Chi phí ghi ít nhất là \(\Omega(B)\). Nếu thao tác parent có chi phí hằng số, thời gian tạo và ghi có cận theo O(L+1+B). Khi nhãn có độ dài thay đổi, B phản ánh kích thước đầu ra tốt hơn số đỉnh.

### 8.2. Tính toán và truyền tải

Dựng danh sách trong RAM có thể nhanh hơn thời gian gửi nó qua mạng hoặc ghi vào tệp. Chi phí truyền phụ thuộc số byte, thông lượng kênh và độ trễ. Không nên gộp tất cả vào độ phức tạp của BFS mà không nêu rõ mô hình đang đo.

## 9. Định dạng và xuất kết quả

Sau khi khôi phục đường đi, chương trình có thể chuyển dữ liệu thành chuỗi văn bản, mảng JSON, danh sách mã cạnh, bản ghi có trọng số hoặc dữ liệu nhị phân. Việc định dạng cũng có chi phí.

### 9.1. Ghép chuỗi

Nếu mỗi lần nối tạo chuỗi mới và sao chép toàn bộ nội dung cũ, tổng chi phí sao chép có thể lớn hơn tuyến tính theo số byte cuối cùng. Nên dùng StringBuilder, bộ đệm tăng dung lượng, danh sách mảnh rồi ghép một lần hoặc bộ ghi dạng luồng.

Phân tích theo tổng byte cuối cùng và số lần cấp phát/copy, không chỉ số phần tử.

### 9.2. Xuất theo luồng

Ghi từng phần vào bộ đệm hoặc luồng giúp giảm bộ nhớ dành cho chuỗi kết quả và có thể bắt đầu truyền trước khi toàn bộ văn bản được tạo.

Tuy nhiên, parent chỉ cho phép lần ngược từ đích về nguồn. Muốn xuất theo thứ tự nguồn đến đích, vẫn cần danh sách hoặc stack để đảo thứ tự, trừ khi giao thức cho phép xuất ngược.

### 9.3. Bộ đệm I/O

Ghi từng ký tự bằng một lệnh I/O nhỏ có thể gây nhiều lời gọi hệ thống. Bộ đệm gom nhiều phần tử thành khối lớn hơn, giảm số lần ghi. Bộ đệm không làm giảm tổng số byte nhưng có thể tăng thông lượng.

### 9.4. JSON và định dạng có cấu trúc

JSON có dấu ngoặc, dấu phẩy, dấu nháy và ký tự escape. Nhãn chứa ký tự đặc biệt cần được escape, với chi phí tỷ lệ số byte xử lý.

API nên quy định rõ có trả đỉnh/cạnh/trọng số không, thứ tự đỉnh, cách biểu diễn không có đường đi, giới hạn kích thước phản hồi và cách phân trang hoặc streaming.

## 10. Chi phí I/O và giới hạn kết quả

Một mô hình đơn giản cho toàn tác vụ là:

\[
T_{\text{total}}=
T_{\text{search}}+
T_{\text{reconstruct}}+
T_{\text{format}}+
T_{\text{I/O}}
\]

Trong đó các thành phần lần lượt là tìm đường, khôi phục, định dạng và ghi/truyền dữ liệu. Nếu dùng streaming bất đồng bộ, một số phần có thể chồng lấp, nhưng mô hình cộng là điểm bắt đầu hữu ích.

### 10.1. Thời gian truyền tối thiểu

Nếu cần truyền B byte qua kênh có thông lượng hữu ích R byte/giây, thời gian truyền lý tưởng không thể nhỏ hơn xấp xỉ:

\[
T_{\text{transfer}}\geq\frac{B}{R}
\]

Thực tế còn có độ trễ, giao thức, mã hóa, nén và tranh chấp tài nguyên. Nén giảm số byte nhưng thêm chi phí CPU và bộ nhớ.

### 10.2. Giới hạn đầu ra

Một API có thể giới hạn số đỉnh hoặc số byte trong một phản hồi. Nếu kết quả vượt giới hạn, cần chọn hành vi rõ ràng: báo lỗi, phân trang, streaming, trả tham chiếu tệp hoặc trả cây predecessor để client truy vấn từng đường.

Không nên âm thầm cắt đường đi mà vẫn báo thành công, vì kết quả bị cắt không còn là một đường đi đầy đủ.

### 10.3. Liệt kê mọi đường đi

Một cặp nguồn-đích có thể có nhiều đường. Nếu chỉ cần một đường đi ngắn nhất, predecessor tree có thể cung cấp một đại diện. Nếu yêu cầu liệt kê mọi đường đi đơn, số đường có thể tăng theo hàm mũ theo V.

Thời gian xuất ít nhất tỷ lệ với tổng kích thước của mọi đường được xuất:

\[
\Omega(\text{tổng số phần tử của mọi đường được xuất})
\]

Không có cách nào xuất tường minh một đầu ra hàm mũ trong thời gian đa thức theo V. Cần giới hạn số kết quả hoặc sinh theo luồng.

## 11. Khôi phục nhiều đường từ cùng một cây

Một lần BFS tạo cây predecessor; mỗi đỉnh đạt tới có một đường duy nhất trong cây từ nguồn. Nếu xuất đường đến nhiều đích, các đường có thể dùng chung tiền tố. Khôi phục độc lập từng đường sẽ lần lại tiền tố chung nhiều lần.

Các lựa chọn:

- Khôi phục độc lập: đơn giản, chi phí theo tổng độ dài đường.
- Cache các đường đã yêu cầu: truy vấn lặp nhanh hơn nhưng tốn bộ nhớ.
- Xuất cây predecessor một lần: O(V) dữ liệu, client tự dựng đường.
- Duyệt cây và tái sử dụng tiền tố trong bộ đệm: cần thiết kế thứ tự xuất.

Gọi depth(v) là số cạnh từ gốc đến v. Nếu xuất đường đến mọi đỉnh đạt tới R, tổng số đỉnh đầu ra là:

\[
\sum_{v\in R}(depth(v)+1)
\]

Vì depth(v) không vượt V-1 và có tối đa V đỉnh, tổng có cận O(V²), đạt được trên cây đường thẳng. Trên cây hình sao, mỗi đường chỉ có một cạnh nên tổng số phần tử là O(V).

Do đó, nếu BFS tạo predecessor trong O(V+E) nhưng sau đó xuất đường đến mọi đỉnh, thời gian đầy đủ cần tính:

\[
O\left(V+E+\sum_{v\in R}(depth(v)+1)\right)
\]

Không nên chỉ báo cáo O(V+E) khi đầu ra có thể lớn hơn.

## 12. Tính đúng đắn của chuỗi predecessor

Để khôi phục đúng, cần các điều kiện:

1. Nguồn có parent bằng NONE.
2. Mỗi đỉnh đạt tới khác nguồn có predecessor hợp lệ.
3. Predecessor nối với đỉnh hiện tại bằng cạnh/cung đúng hướng.
4. Lần theo parent từ đỉnh đạt tới cuối cùng sẽ đến nguồn.
5. Chuỗi parent không chứa chu trình.

Với BFS, parent được gán khi phát hiện đỉnh lần đầu; mỗi parent đã được phát hiện trước, nên chuỗi đi ngược về nguồn.

Với Dijkstra, cần cập nhật predecessor nhất quán với việc chốt khoảng cách. Nếu dùng quy tắc phá hòa, phải bảo đảm không tạo chu trình parent.

### 12.1. Phát hiện chuỗi lỗi

Nếu đã đi qua V đỉnh mà chưa gặp nguồn, chuỗi có thể chứa chu trình hoặc dữ liệu parent bị lỗi. Có thể dùng mảng local_seen để phát hiện đỉnh lặp, tốn O(V) bộ nhớ; hoặc đặt giới hạn bước để tránh vòng lặp vô hạn mà không cần mảng phụ.

Nếu parent chain kết thúc ở NONE trước khi gặp nguồn, không được trả về danh sách đảo ngược một phần như đường đi hoàn chỉnh.

### 12.2. Kiểm tra cạnh

Nếu dữ liệu parent có thể bị thay đổi hoặc đến từ nguồn không tin cậy, có thể kiểm tra mỗi cặp parent[v], v có cạnh hợp lệ không. Nếu lưu parent_edge, xác minh mã cạnh có hai đầu mút và hướng đúng.

Kiểm tra thêm tốn O(L) lần tra cứu cạnh; chi phí tra cứu cụ thể phụ thuộc cấu trúc dữ liệu.

## 13. Bộ nhớ

- Mảng parent: O(V).
- Mảng parent_edge nếu cần: O(V).
- Mảng khoảng cách: O(V).
- Danh sách một đường đã khôi phục: O(L+1).
- Stack hoặc ngăn xếp đệ quy: O(L+1).
- Danh sách nhiều đường: tổng số phần tử của mọi đường đã lưu.
- Chuỗi JSON/văn bản hoàn chỉnh: O(B) byte với B là kích thước đầu ra.

Nếu dùng streaming, bộ đệm có thể được giới hạn ở dung lượng cấu hình C, nhưng nếu vẫn giữ danh sách đường đi trong RAM thì bộ nhớ của danh sách vẫn phải tính riêng.

Khi báo cáo bộ nhớ, hãy nói rõ có tính đồ thị đầu vào, parent, đường đã dựng và bộ đệm xuất hay không.

## 14. Đo thực nghiệm chi phí khôi phục và xuất

Nên đo riêng:

- Thời gian tìm kiếm.
- Thời gian lần theo predecessor.
- Thời gian đảo hoặc tạo danh sách.
- Thời gian định dạng chuỗi/JSON.
- Thời gian ghi tệp hoặc truyền mạng.
- Số đỉnh, cạnh và byte được xuất.

Một con số thời gian tổng không cho biết nút thắt nằm ở BFS/Dijkstra hay ở đầu ra.

### 14.1. Bộ dữ liệu thử

Có thể dùng đường thẳng dài, hình sao, cây cân bằng, đồ thị nhiều thành phần, đồ thị có nhiều đường đi ngắn bằng nhau và đồ thị có cạnh song song. Các cấu trúc này tạo các quan hệ khác nhau giữa V, L và tổng độ dài đầu ra.

### 14.2. Bộ đếm

Ghi nhận số lần đọc parent, số phần tử thêm vào danh sách, số thao tác đảo, số byte định dạng, số lần ghi và dung lượng bộ đệm. Với một đường đơn có L cạnh, số lần đọc predecessor không vượt quá L nếu tính các bước chuyển từ đích về nguồn; danh sách có L+1 đỉnh.

Nếu số bước vượt V mà chưa đến nguồn, cần kiểm tra chu trình hoặc lỗi dữ liệu.

### 14.3. So sánh parent và path đầy đủ

Dùng cùng một cây predecessor để so sánh:

- Cách A: lưu parent và chỉ khôi phục đường được truy vấn.
- Cách B: lưu path đầy đủ cho mọi đỉnh ngay khi phát hiện.

Đo thời gian xây dựng, bộ nhớ đỉnh và thời gian truy vấn. Trên cây đường thẳng, cách B có thể tăng bậc hai do sao chép tiền tố; cách A giữ O(V) bộ nhớ và trả O(L) khi có truy vấn.

## 15. Quy trình thiết kế khôi phục và xuất đường đi

1. **Xác định đầu ra:** danh sách đỉnh, cạnh, trọng số hay tất cả.
2. **Chọn thuật toán tìm đường:** BFS cho đồ thị không trọng số; Dijkstra cho trọng số không âm; thuật toán phù hợp khác khi có cạnh âm.
3. **Lưu predecessor đúng lúc:** theo quy tắc của thuật toán.
4. **Phân biệt chưa đạt tới:** dùng reached hoặc khoảng cách vô cực.
5. **Khôi phục từ đích:** lần theo parent với giới hạn số bước hoặc kiểm tra chu trình.
6. **Đảo thứ tự:** đưa danh sách từ nguồn đến đích.
7. **Kiểm tra hợp lệ:** chuỗi phải kết thúc ở nguồn và các cặp liên tiếp phải là cạnh đúng hướng.
8. **Tính kích thước:** L cạnh có L+1 đỉnh; nhãn biến độ dài cần tính tổng byte.
9. **Chọn cách xuất:** JSON, văn bản, bộ đệm hoặc streaming.
10. **Tách chi phí:** tìm kiếm, khôi phục, định dạng và I/O.
11. **Xét nhiều truy vấn:** tính tổng độ dài các đường, không chỉ số đích.
12. **Xét vòng đời:** nếu đồ thị hoặc parent thay đổi, vô hiệu hóa kết quả cũ.

## 16. Bài tập tự kiểm tra

### Bài 1: Số đỉnh trên đường đi

Một đường đi có 7 cạnh. Nếu xuất danh sách đỉnh, cần bao nhiêu phần tử?

**Đáp án tham khảo:** 8 đỉnh, vì đường có L cạnh thì có L+1 đỉnh.

### Bài 2: Lần ngược predecessor

Cho parent[B]=A, parent[C]=B và parent[D]=C. Khôi phục đường từ A đến D cần lần theo thứ tự nào trước khi đảo?

**Đáp án tham khảo:** D, C, B, A. Đảo danh sách để nhận A, B, C, D.

### Bài 3: Đích không đạt tới

Nếu đích t chưa được phát hiện trong BFS, thủ tục khôi phục nên trả về điều gì?

**Đáp án tham khảo:** NOT_FOUND hoặc trạng thái không có đường đi đã định nghĩa; không xuất chuỗi parent chưa hoàn chỉnh.

### Bài 4: Nguồn bằng đích

Nếu s=t, đường đi có bao nhiêu cạnh và danh sách đỉnh có bao nhiêu phần tử?

**Đáp án tham khảo:** 0 cạnh và một đỉnh là s.

### Bài 5: Cận dưới đầu ra

Vì sao xuất đường gồm L+1 đỉnh cần ít nhất \(\Omega(L+1)\) thời gian?

**Đáp án tham khảo:** Mỗi đỉnh phải được biểu diễn trong đầu ra, nên thuật toán phải ghi ít nhất từng phần tử.

### Bài 6: Nhiều đích trên đường thẳng

Một cây predecessor là đường thẳng gồm n đỉnh, gốc ở một đầu. Tổng số phần tử nếu xuất đường từ gốc đến mọi đỉnh là bao nhiêu theo bậc tiệm cận?

**Đáp án tham khảo:** \(1+2+\cdots+n=n(n+1)/2=\Theta(n^2)\).

### Bài 7: Lưu parent hay path?

Vì sao mảng parent thường tiết kiệm bộ nhớ hơn lưu đầy đủ đường đi đến mọi đỉnh?

**Đáp án tham khảo:** Parent chỉ lưu một liên kết cho mỗi đỉnh, cần O(V). Path đầy đủ sao chép tiền tố và có thể chiếm \(\Theta(V^2)\).

### Bài 8: Cạnh song song

Nếu có hai cạnh song song giữa u và v với trọng số khác nhau, parent[v]=u có đủ xác định cạnh được chọn không?

**Đáp án tham khảo:** Không. Cần lưu parent_edge[v] để xác định chính xác cạnh.

### Bài 9: Dijkstra

Dijkstra có thể dùng parent để khôi phục đường đi khi nào?

**Đáp án tham khảo:** Khi trọng số cạnh không âm và thuật toán được cài đặt đúng. Parent được cập nhật khi tìm đường tốt hơn; lần theo parent dựng đường ngắn nhất.

### Bài 10: Đầu ra và I/O

Một chương trình tìm đường nhanh nhưng phải truyền hàng triệu byte kết quả. Vì sao thời gian tổng vẫn có thể lớn?

**Đáp án tham khảo:** Định dạng và truyền dữ liệu tỷ lệ với kích thước đầu ra; thông lượng kênh đặt ra giới hạn dưới cho thời gian truyền.

## 17. Ghi nhớ

Đường đi có L cạnh chứa L+1 đỉnh. Thuật toán tìm đường thường lưu predecessor để tránh sao chép toàn bộ đường đi cho mọi đỉnh. Khi cần kết quả, ta lần theo parent từ đích về nguồn, lưu các đỉnh rồi đảo thứ tự. Với một đường đơn, chi phí khôi phục là O(L+1), còn xuất tường minh cần ít nhất \(\Omega(L+1)\) thời gian trong mô hình mỗi đỉnh là một đơn vị.

Nếu chỉ lưu parent, bộ nhớ thường là O(V). Nếu lưu đường đi đầy đủ cho mọi đỉnh, tổng số phần tử có thể tăng lên \(\Theta(V^2)\), chẳng hạn trên cây đường thẳng. Khi xuất nhiều đích, phải tính tổng độ dài các đường được trả về; khi xuất mọi đường đi, kích thước đầu ra có thể tăng theo hàm mũ.

Hãy tách riêng chi phí tìm kiếm, khôi phục, định dạng và I/O. Kiểm tra đích có đạt tới, bảo đảm chuỗi parent kết thúc ở nguồn, lưu mã cạnh nếu có cạnh song song và chọn cách xuất phù hợp với kích thước kết quả. Độ phức tạp của một thuật toán hoàn chỉnh phải tính cả dữ liệu mà người dùng yêu cầu nhận được.
