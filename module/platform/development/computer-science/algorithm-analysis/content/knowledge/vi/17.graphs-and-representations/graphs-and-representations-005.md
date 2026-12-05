# Đồ thị và biểu diễn

## Chi phí thêm, xóa và kiểm tra cạnh theo cấu trúc lưu trữ

Một đồ thị có thể được lưu bằng nhiều cấu trúc dữ liệu khác nhau. Cùng một thao tác như thêm cạnh, xóa cạnh hoặc kiểm tra hai đỉnh có nối với nhau hay không có thể mất thời gian hằng số, thời gian phụ thuộc bậc đỉnh hoặc thời gian phụ thuộc tổng số cạnh. Không có biểu diễn nào tối ưu cho mọi thao tác.

Bài học này phân tích chi phí cập nhật và truy vấn cạnh trong năm cách lưu phổ biến: ma trận kề, danh sách kề, tập kề dùng bảng băm, vector kề có thứ tự và danh sách cạnh. Ta sẽ tách chi phí tìm vị trí cạnh khỏi chi phí thay đổi cấu trúc, xét riêng đồ thị có hướng và vô hướng, đồng thời tính đến việc kiểm tra cạnh trùng, cập nhật trọng số và duy trì tính nhất quán.

Bài học thuộc chương **Đồ thị và biểu diễn** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Khi đánh giá cấu trúc lưu đồ thị, ta cần mô hình hóa số đỉnh, số cạnh, bậc đỉnh và kiểu thao tác mà ứng dụng thực hiện thường xuyên.

Sau bài học, người học có thể:

- Xác định các đại lượng V, E và bậc đỉnh dùng trong phân tích đồ thị.
- Phân biệt đồ thị có hướng, vô hướng, đơn đồ thị và đa đồ thị khi cập nhật cạnh.
- Phân tích chi phí thêm, xóa, kiểm tra và cập nhật trọng số của cạnh.
- So sánh ma trận kề, danh sách kề, tập kề băm, vector kề sắp xếp và danh sách cạnh.
- Giải thích vì sao chi phí của danh sách kề phụ thuộc bậc của đỉnh.
- Phân biệt chi phí kỳ vọng của bảng băm với cận xấu nhất.
- Tính chi phí khi một cạnh vô hướng được lưu ở hai đầu mút.
- Duy trì các bất biến của biểu diễn đồ thị sau thao tác cập nhật.
- Chọn cấu trúc phù hợp theo mật độ đồ thị, tần suất cập nhật và giới hạn bộ nhớ.
- Đánh giá ảnh hưởng của cấp phát, cache, truy cập bộ nhớ và cập nhật theo lô.

## 1. Mô hình đồ thị và ký hiệu

Đồ thị được biểu diễn bằng:

\[
G=(V,E)
\]

Trong đó V là tập đỉnh và E là tập cạnh. Để tránh nhầm tập đỉnh với số lượng đỉnh, trong bài này ta dùng:

- \(N=|V|\): số đỉnh.
- \(M=|E|\): số cạnh.
- \(deg(v)\): bậc của đỉnh v trong đồ thị vô hướng.
- \(outdeg(v)\): số cạnh đi ra khỏi v trong đồ thị có hướng.
- \(indeg(v)\): số cạnh đi vào v trong đồ thị có hướng.

Một số tài liệu dùng n và m thay cho N và M. Hai cách ký hiệu đều phổ biến; điều quan trọng là nêu rõ ý nghĩa trước khi phân tích.

### 1.1. Đồ thị vô hướng

Trong đồ thị vô hướng, cạnh giữa u và v không có chiều. Ta viết:

\[
\{u,v\}
\]

Nếu có cạnh giữa u và v thì u cũng kề với v và v cũng kề với u. Trong đồ thị vô hướng đơn, không có khuyên và không có nhiều cạnh trùng nhau giữa cùng một cặp đỉnh.

Tổng bậc của các đỉnh thỏa mãn định lý bắt tay:

\[
\sum_{v\in V}deg(v)=2M
\]

Mỗi cạnh đóng góp một đơn vị bậc cho mỗi đầu mút.

### 1.2. Đồ thị có hướng

Trong đồ thị có hướng, cạnh từ u đến v được ký hiệu:

\[
(u,v)
\]

Cạnh (u,v) không đồng nghĩa với cạnh (v,u). Tổng bậc vào và bậc ra thỏa:

\[
\sum_{v\in V}indeg(v)=M
\]

\[
\sum_{v\in V}outdeg(v)=M
\]

Nếu ứng dụng thường truy vấn cả cạnh đi ra và cạnh đi vào, một danh sách kề chỉ lưu cạnh đi ra có thể chưa đủ; ta có thể cần thêm danh sách cạnh đi vào.

### 1.3. Đơn đồ thị và đa đồ thị

Trong đơn đồ thị, một cặp đỉnh chỉ có tối đa một cạnh theo hướng tương ứng. Với đồ thị vô hướng đơn, một cặp {u,v} không thể xuất hiện hai lần.

Trong đa đồ thị, nhiều cạnh có thể nối cùng một cặp đỉnh. Mỗi cạnh có thể có mã định danh riêng và trọng số riêng. Khi đó, câu hỏi “có cạnh từ u đến v không?” khác với câu hỏi “có bao nhiêu cạnh từ u đến v?” hoặc “xóa cạnh nào trong số các cạnh song song?”.

Các phân tích trong bài sẽ ghi rõ giả định đơn đồ thị hay đa đồ thị. Một số cấu trúc cần thay đổi cách lưu nếu cho phép cạnh trùng.

## 2. Các thao tác cần phân tích

Xét bốn thao tác cơ bản:

- **Kiểm tra cạnh:** xác định có cạnh nối u và v hay không.
- **Thêm cạnh:** đưa cạnh mới vào biểu diễn.
- **Xóa cạnh:** loại bỏ cạnh đã tồn tại.
- **Cập nhật trọng số:** thay đổi thuộc tính của cạnh mà không thay đổi hai đầu mút.

Chi phí có thể gồm nhiều bước:

1. Xác thực đỉnh u và v.
2. Tìm vị trí cạnh hoặc vùng lưu trữ tương ứng.
3. Kiểm tra cạnh đã tồn tại hay chưa.
4. Thay đổi cấu trúc dữ liệu.
5. Cập nhật các metadata như số cạnh, bậc đỉnh hoặc chỉ mục phụ.

Khi phân tích một thao tác, không nên chỉ tính bước ghi dữ liệu cuối cùng. Nếu phải quét một danh sách để tìm cạnh trước khi xóa, toàn bộ thao tác vẫn chịu chi phí của lượt quét.

### 2.1. Chi phí tìm và chi phí sửa

Ví dụ, thêm một phần tử vào đầu danh sách liên kết có thể O(1). Nhưng nếu yêu cầu đồ thị đơn và cần kiểm tra cạnh đã tồn tại để tránh thêm trùng, ta phải tìm v trong danh sách kề của u trước. Khi đó chi phí thêm cạnh là O(deg(u)) với danh sách không có chỉ mục.

Tương tự, xóa một cạnh khỏi vector có thể chỉ cần bỏ phần tử sau khi đã tìm được vị trí. Nhưng nếu phải dịch chuyển các phần tử còn lại để giữ thứ tự, chi phí sửa cũng phụ thuộc số phần tử trong vector.

### 2.2. Chi phí trung bình, kỳ vọng và xấu nhất

Ba cách mô tả sau không thể thay thế tùy tiện:

- **Cận xấu nhất:** giới hạn cho mọi đầu vào hợp lệ.
- **Trung bình:** lấy trung bình theo một phân phối đầu vào được nêu rõ.
- **Kỳ vọng:** giá trị trung bình theo ngẫu nhiên, chẳng hạn hàm băm hoặc lựa chọn ngẫu nhiên.

Khi nói bảng băm tra cứu O(1), thường phải ghi rõ đó là thời gian kỳ vọng hoặc khấu hao dưới giả định hệ số tải và hàm băm phù hợp. Không nên biến kết quả kỳ vọng thành bảo đảm xấu nhất.

## 3. Ma trận kề

Ma trận kề là bảng hai chiều A kích thước N × N. Với đồ thị đơn không trọng số:

\[
A[u][v]=
\begin{cases}
1 & \text{nếu có cạnh từ u đến v}\\
0 & \text{nếu không có cạnh}
\end{cases}
\]

Với đồ thị vô hướng, ma trận đối xứng:

\[
A[u][v]=A[v][u]
\]

Với đồ thị có hướng, nói chung A[u][v] không nhất thiết bằng A[v][u].

### 3.1. Kiểm tra cạnh

Để kiểm tra có cạnh từ u đến v, đọc trực tiếp một ô:

    has_edge(u, v):
        return A[u][v] == 1

Nếu truy cập mảng hai chiều có chi phí hằng số, thao tác là:

\[
T_{\mathrm{check}}=O(1)
\]

Đây là ưu điểm rõ ràng của ma trận kề, đặc biệt khi ứng dụng thực hiện rất nhiều truy vấn kiểm tra cạnh.

### 3.2. Thêm cạnh

Với đồ thị có hướng đơn:

    add_edge(u, v):
        if A[u][v] == 1:
            return ALREADY_EXISTS

        A[u][v] = 1
        edge_count = edge_count + 1
        return ADDED

Việc kiểm tra và ghi một ô đều O(1), nên thêm cạnh là O(1).

Với đồ thị vô hướng đơn, cần cập nhật cả hai ô:

    add_undirected_edge(u, v):
        if A[u][v] == 1:
            return ALREADY_EXISTS

        A[u][v] = 1
        A[v][u] = 1
        edge_count = edge_count + 1
        return ADDED

Hai lần ghi vẫn là số thao tác hằng số, nên thời gian O(1).

Nếu cho phép khuyên u = v, thao tác cập nhật hai ô thực chất cùng một ô. Cài đặt nên tránh đếm hoặc ghi trùng không cần thiết. Nếu không cho phép khuyên, cần kiểm tra u khác v theo quy tắc của bài toán.

### 3.3. Xóa cạnh

Với đồ thị có hướng, kiểm tra A[u][v], sau đó đặt về 0. Với đồ thị vô hướng, đặt cả A[u][v] và A[v][u] về 0.

Các thao tác truy cập và ghi đều O(1), nên xóa cạnh là O(1).

Nếu cạnh không tồn tại, thao tác cũng kết thúc sau một lần kiểm tra. Việc duy trì edge_count cần giảm đúng một lần khi cạnh thực sự bị xóa.

### 3.4. Cập nhật trọng số

Nếu ma trận lưu trọng số và có một giá trị riêng biểu thị “không có cạnh”, cập nhật trọng số A[u][v] là O(1). Với đồ thị vô hướng, phải cập nhật hai ô đối xứng.

Không nên dùng trọng số 0 làm dấu không có cạnh nếu trọng số 0 là hợp lệ. Có thể dùng một giá trị sentinel không thuộc miền trọng số, hoặc lưu thêm ma trận hiện diện cạnh.

### 3.5. Chi phí bộ nhớ và khởi tạo

Ma trận có N² ô:

\[
S_{\mathrm{matrix}}=\Theta(N^2)
\]

Ngay cả khi chỉ có rất ít cạnh, ma trận vẫn dành chỗ cho mọi cặp đỉnh. Việc khởi tạo toàn bộ ma trận cũng tốn Θ(N²) thời gian trong cách cài đặt thông thường.

Ma trận phù hợp với đồ thị dày, khi số cạnh có cùng bậc với N², hoặc khi truy vấn cạnh cực kỳ thường xuyên và bộ nhớ cho phép.

### 3.6. Hạn chế khi thêm đỉnh

Nếu ma trận được cấp phát với kích thước cố định, thêm cạnh giữa các đỉnh hiện có là O(1). Nhưng thêm một đỉnh mới có thể cần tạo ma trận lớn hơn và sao chép dữ liệu cũ.

Nếu tăng từ N lên N+1 đỉnh bằng cách cấp phát ma trận mới, số ô mới là:

\[
(N+1)^2-N^2=2N+1
\]

Việc mở rộng và sao chép có thể tốn Θ(N²). Đây là chi phí quản lý tập đỉnh, khác với chi phí thêm một cạnh giữa hai đỉnh đã có.

## 4. Danh sách kề không sắp xếp

Danh sách kề lưu các láng giềng của mỗi đỉnh. Với đồ thị có hướng, danh sách của u thường chứa các đỉnh v sao cho có cạnh (u,v). Với đồ thị vô hướng, mỗi cạnh {u,v} được biểu diễn ở cả danh sách của u và danh sách của v.

Ví dụ, nếu có các cạnh vô hướng {0,1}, {0,2}, {1,2}, danh sách kề có thể là:

    0: 1 -> 2
    1: 0 -> 2
    2: 0 -> 1

Thứ tự láng giềng trong danh sách không mang ý nghĩa nếu ứng dụng không yêu cầu thứ tự cụ thể.

### 4.1. Kiểm tra cạnh

Để kiểm tra có cạnh (u,v), duyệt danh sách kề của u cho đến khi gặp v hoặc hết danh sách.

    has_edge(u, v):
        for x in adjacency[u]:
            if x == v:
                return true
        return false

Nếu danh sách có d láng giềng, thời gian là O(d). Với đồ thị có hướng, d = outdeg(u). Với đồ thị vô hướng, d = deg(u).

Cận xấu nhất:

\[
T_{\mathrm{check}}(u,v)=O(deg(u))
\]

Trong trường hợp phải duyệt hết danh sách, thời gian là Θ(deg(u)).

### 4.2. Thêm cạnh bằng cách chèn đầu danh sách

Nếu danh sách là danh sách liên kết và ta không cần giữ thứ tự láng giềng, có thể thêm phần tử vào đầu danh sách trong O(1):

    add_neighbor(u, v):
        new_node = Node(v)
        new_node.next = adjacency[u]
        adjacency[u] = new_node

Tuy nhiên, đoạn mã này chưa kiểm tra cạnh trùng. Nếu đồ thị đơn và thao tác phải từ chối cạnh đã tồn tại, cần gọi has_edge trước:

    add_edge(u, v):
        if has_edge(u, v):
            return ALREADY_EXISTS

        add_neighbor(u, v)

        if graph is undirected:
            add_neighbor(v, u)

        edge_count = edge_count + 1
        return ADDED

Với đồ thị có hướng, chi phí kiểm tra là O(outdeg(u)) và thêm đầu danh sách O(1). Với đồ thị vô hướng, cần kiểm tra và thêm hai bản sao; cận là:

\[
O(deg(u)+deg(v))
\]

Nếu cho phép cạnh song song và mỗi lần thêm luôn tạo một cạnh mới, không cần kiểm tra trùng. Khi đó chèn đầu danh sách là O(1) cho đồ thị có hướng và hai lần O(1) cho đồ thị vô hướng.

### 4.3. Xóa cạnh

Để xóa cạnh khỏi danh sách liên kết đơn, cần tìm nút chứa v và nút đứng trước nó để nối lại danh sách. Việc tìm kiếm mất O(deg(u)).

Với đồ thị vô hướng, phải xóa u khỏi danh sách của v và xóa v khỏi danh sách của u. Tổng chi phí:

\[
O(deg(u)+deg(v))
\]

Nếu một trong hai bản sao không được tìm thấy, biểu diễn có thể đã không nhất quán. Cài đặt nên xử lý lỗi này có chủ đích thay vì âm thầm cập nhật một phía.

Nếu đã có con trỏ trực tiếp đến nút cạnh và cấu trúc hỗ trợ xóa O(1), bước xóa nút có thể O(1). Nhưng việc tìm con trỏ vẫn có thể tốn O(deg(u)); không được bỏ qua chi phí tìm kiếm trong phân tích tổng.

### 4.4. Cập nhật trọng số

Nếu mỗi nút láng giềng lưu cả v và trọng số w, cập nhật trọng số cần tìm đúng nút cạnh trước. Với danh sách không sắp xếp, chi phí là O(deg(u)).

Với đồ thị vô hướng, trọng số của hai bản sao phải được cập nhật đồng nhất. Nếu chỉ cập nhật một phía, hai danh sách sẽ biểu diễn hai trọng số khác nhau cho cùng một cạnh vô hướng.

### 4.5. Bộ nhớ

Danh sách kề lưu một mục cho mỗi lần xuất hiện của cạnh trong cấu trúc.

- Đồ thị có hướng chỉ lưu cạnh đi ra: M mục cạnh.
- Đồ thị vô hướng lưu mỗi cạnh ở hai đầu: 2M mục.
- Mảng hoặc vector đầu danh sách có N vị trí.

Do đó, bộ nhớ là:

\[
S_{\mathrm{list}}=O(N+M)
\]

Hệ số của phần cạnh phụ thuộc đồ thị có hướng hay vô hướng và metadata của mỗi mục.

## 5. Tập kề dùng bảng băm

Thay vì danh sách tuyến tính, mỗi đỉnh có thể sở hữu một tập hoặc bảng băm chứa các láng giềng. Với một đỉnh u, tập này trả lời nhanh liệu v có nằm trong các láng giềng của u hay không.

### 5.1. Kiểm tra cạnh

    has_edge(u, v):
        return adjacency_set[u].contains(v)

Tra cứu bảng băm thường có thời gian kỳ vọng O(1), giả sử hàm băm phân bố tốt và hệ số tải được kiểm soát.

Với đồ thị vô hướng, kiểm tra một phía là đủ nếu bất biến hai chiều luôn được duy trì. Có thể kiểm tra cả hai phía trong chế độ kiểm tra nhất quán, nhưng đó là hai phép tra cứu kỳ vọng O(1).

### 5.2. Thêm cạnh

Với đồ thị có hướng đơn:

    add_edge(u, v):
        if adjacency_set[u].contains(v):
            return ALREADY_EXISTS

        adjacency_set[u].insert(v)
        edge_count = edge_count + 1
        return ADDED

Tra cứu và chèn đều O(1) kỳ vọng. Vì vậy, thêm cạnh là O(1) kỳ vọng.

Với đồ thị vô hướng, cần chèn v vào tập của u và u vào tập của v. Hai thao tác bảng băm vẫn có chi phí O(1) kỳ vọng. Tổng thời gian kỳ vọng vẫn O(1).

Tuy nhiên, hai lần chèn không tự động tạo thành một giao dịch nguyên tử. Nếu lần đầu thành công nhưng lần thứ hai thất bại do lỗi cấp phát, dữ liệu có thể chỉ được cập nhật một phía. Cài đặt cần có cách rollback hoặc bảo đảm cập nhật nhất quán.

### 5.3. Xóa cạnh

Xóa một khóa khỏi bảng băm có thời gian O(1) kỳ vọng dưới giả định tương tự. Với đồ thị vô hướng, xóa ở hai tập kề; tổng vẫn O(1) kỳ vọng.

Nếu cấu trúc băm dùng phương pháp xóa có đánh dấu tombstone, số lần xóa nhiều có thể làm hiệu năng tra cứu suy giảm nếu không có cơ chế dọn hoặc tái băm. Phân tích khấu hao và chính sách bảo trì bảng có thể cần thiết trong ứng dụng cập nhật liên tục.

### 5.4. Cận xấu nhất

Nếu nhiều khóa va chạm hoặc hàm băm bị chọn có chủ đích, tra cứu có thể suy giảm. Trong mô hình đơn giản, một thao tác có thể mất O(deg(u)) ở tập láng giềng của u.

Vì vậy, cách ghi chính xác là:

- Kiểm tra cạnh: O(1) kỳ vọng, O(deg(u)) trong cận xấu nhất của bảng băm đơn giản.
- Thêm cạnh: O(1) kỳ vọng, cộng chi phí tái băm nếu xét một thao tác riêng.
- Xóa cạnh: O(1) kỳ vọng, với cận xấu nhất phụ thuộc cách cài đặt.

Nếu bảng băm tự mở rộng theo hệ số tải, chèn thường có chi phí O(1) khấu hao. Một lần tái băm riêng lẻ có thể tốn O(deg(u)) để phân phối lại toàn bộ láng giềng.

### 5.5. Bộ nhớ

Tập kề băm lưu các láng giềng thực sự tồn tại, nên số mục là O(M) hoặc O(2M) với đồ thị vô hướng. Cộng N tập kề:

\[
S_{\mathrm{hash-adj}}=O(N+M)
\]

Trong thực tế, mỗi bảng băm có dung lượng dự phòng, bucket, metadata và có thể có overhead cho từng đối tượng. Với đồ thị rất thưa, việc tạo một bảng băm riêng cho mọi đỉnh, kể cả đỉnh cô lập, có thể tốn bộ nhớ đáng kể.

## 6. Vector kề có thứ tự

Mỗi đỉnh lưu danh sách láng giềng trong một vector đã sắp xếp theo mã đỉnh. Cấu trúc liên tục trong bộ nhớ và có thể tìm bằng tìm kiếm nhị phân.

Giả sử danh sách kề của u có d phần tử.

### 6.1. Kiểm tra cạnh

Dùng tìm kiếm nhị phân để tìm v:

    has_edge(u, v):
        return binary_search(adjacency[u], v)

Thời gian:

\[
O(\log(d+1))
\]

Nếu d = 0, thao tác vẫn có chi phí hằng số để xác định danh sách rỗng. Cách viết log(d+1) tránh biểu thức log 0.

### 6.2. Thêm cạnh

Để thêm cạnh và giữ thứ tự:

1. Tìm vị trí chèn bằng tìm kiếm nhị phân.
2. Nếu v đã tồn tại, từ chối hoặc cập nhật theo chính sách.
3. Nếu chưa có, chèn v vào vị trí thích hợp.

Tìm vị trí mất O(log(d+1)), nhưng dịch chuyển các phần tử phía sau có thể mất O(d). Vì vậy:

\[
T_{\mathrm{insert}}=O(d)
\]

trong cận xấu nhất của vector động đã sắp xếp.

Nếu vector còn dung lượng dự phòng, thao tác không cần cấp phát mới; nhưng việc dịch chuyển vẫn có thể O(d). Khi vector hết dung lượng, mở rộng có thể sao chép O(d) phần tử. Chi phí chèn cuối vector có thể O(1) khấu hao, nhưng chèn ở giữa vẫn cần dịch chuyển.

### 6.3. Xóa cạnh

Tìm v bằng tìm kiếm nhị phân O(log(d+1)), sau đó dịch các phần tử phía sau sang trái. Chi phí dịch chuyển O(d), nên tổng là O(d).

Nếu không cần giữ thứ tự, có thể thay phần tử bị xóa bằng phần tử cuối rồi giảm kích thước. Sau khi tìm được vị trí, thao tác thay và giảm kích thước là O(1). Nhưng tìm vị trí vẫn O(log(d+1)); nếu cấu trúc không có thứ tự, lần tìm tiếp theo phải dùng cách tìm tuyến tính hoặc một chỉ mục phụ.

### 6.4. Cập nhật trọng số

Nếu vector lưu cặp (v,w) và được sắp xếp theo v, tìm v bằng tìm kiếm nhị phân O(log(d+1)); sau đó cập nhật w tại vị trí tìm được trong O(1).

Với đồ thị vô hướng, phải tìm và cập nhật cả hai bản ghi (v,w) trong danh sách u và (u,w) trong danh sách v. Cận tổng là:

\[
O(\log(deg(u)+1)+\log(deg(v)+1))
\]

nếu chỉ cập nhật trọng số, không thay đổi thứ tự danh sách.

### 6.5. Khi nào vector có thứ tự phù hợp?

- Đồ thị ít cập nhật, nhiều truy vấn.
- Bậc đỉnh thường nhỏ hoặc vừa.
- Cần duyệt láng giềng theo thứ tự xác định.
- Muốn tận dụng vùng nhớ liên tục và cache.
- Muốn cận tra cứu xác định O(log d), không phụ thuộc kỳ vọng bảng băm.

Vector có thể chạy nhanh trong thực tế dù chèn/xóa O(d), vì thao tác trên vùng nhớ liên tục thường có hằng số thấp. Tuy nhiên, benchmark phải phản ánh đúng tỷ lệ đọc và cập nhật.

## 7. Danh sách cạnh

Danh sách cạnh lưu trực tiếp các bản ghi cạnh. Mỗi bản ghi có thể gồm:

- Đỉnh đầu u.
- Đỉnh cuối v.
- Trọng số w nếu đồ thị có trọng số.
- Mã định danh cạnh nếu cần phân biệt cạnh song song.

Ví dụ:

    edges:
        (0, 1, 5)
        (0, 3, 2)
        (2, 3, 7)

Danh sách cạnh thuận tiện khi thuật toán cần duyệt toàn bộ cạnh, chẳng hạn sắp xếp cạnh theo trọng số hoặc chạy một số thuật toán cây khung nhỏ nhất.

### 7.1. Kiểm tra cạnh

Nếu danh sách không có chỉ mục phụ, kiểm tra (u,v) cần quét tối đa M bản ghi:

    has_edge(u, v):
        for edge in edges:
            if edge.from == u and edge.to == v:
                return true
        return false

Cận xấu nhất là:

\[
O(M)
\]

Với đồ thị vô hướng, cần kiểm tra cả hai thứ tự đầu mút hoặc chuẩn hóa cặp (min(u,v), max(u,v)) khi lưu.

### 7.2. Thêm cạnh

Nếu không cần phát hiện cạnh trùng và danh sách là vector động, thêm bản ghi vào cuối có thời gian O(1) khấu hao. Một lần mở rộng dung lượng có thể sao chép O(M) phần tử, nhưng tổng chi phí của nhiều lần append được phân bổ thành O(1) khấu hao mỗi lần.

Nếu đồ thị đơn và phải kiểm tra cạnh trùng, cần quét danh sách trước. Khi đó tổng thời gian thêm là O(M), dù thao tác append cuối chỉ O(1) khấu hao.

### 7.3. Xóa cạnh

Không có chỉ mục, phải tìm cạnh cần xóa trong O(M). Nếu cần giữ nguyên thứ tự danh sách, xóa phần tử trong vector còn phải dịch chuyển các phần tử phía sau, cũng O(M).

Nếu không cần giữ thứ tự và đã tìm được vị trí, có thể thay phần tử cần xóa bằng phần tử cuối rồi giảm kích thước trong O(1). Tổng chi phí vẫn O(M) vì bước tìm.

### 7.4. Cập nhật trọng số

Tìm cạnh cần cập nhật trong O(M), sau đó sửa trường trọng số trong O(1). Tổng thời gian O(M) nếu không có chỉ mục.

### 7.5. Danh sách cạnh có chỉ mục phụ

Có thể kết hợp danh sách cạnh với bảng băm ánh xạ cặp đầu mút hoặc mã cạnh sang vị trí trong vector.

Khi đó:

- Kiểm tra cạnh có thể O(1) kỳ vọng.
- Tìm vị trí để cập nhật có thể O(1) kỳ vọng.
- Xóa bằng swap-delete có thể O(1) sau khi tìm vị trí.
- Append cạnh có thể O(1) khấu hao.

Nhưng chỉ mục phải được cập nhật mỗi khi phần tử di chuyển. Nếu swap phần tử cuối vào chỗ bị xóa, cần sửa vị trí của cạnh vừa di chuyển trong bảng băm. Bỏ qua bước này sẽ làm chỉ mục trỏ đến vị trí cũ và tạo lỗi logic.

Bộ nhớ tăng thêm O(M) cho chỉ mục. Đây là đánh đổi giữa tốc độ truy vấn và dung lượng lưu trữ.

## 8. Bảng so sánh chi phí thao tác

Bảng dưới đây giả định đồ thị đơn, các đỉnh đã tồn tại, danh sách kề không sắp xếp và không có chỉ mục phụ, bảng băm có giả định phân phối phù hợp.

| Biểu diễn | Kiểm tra cạnh u→v | Thêm cạnh mới | Xóa cạnh | Bộ nhớ |
|---|---:|---:|---:|---:|
| Ma trận kề | O(1) | O(1) | O(1) | O(N²) |
| Danh sách kề không sắp xếp | O(deg(u)) | O(deg(u)) | O(deg(u)) có hướng; O(deg(u)+deg(v)) vô hướng | O(N+M) |
| Tập kề băm | O(1) kỳ vọng | O(1) kỳ vọng | O(1) kỳ vọng | O(N+M), overhead băm |
| Vector kề có thứ tự | O(log(deg(u)+1)) | O(deg(u)) | O(deg(u)) | O(N+M) |
| Danh sách cạnh | O(M) | O(M) nếu phải kiểm tra trùng; O(1) khấu hao nếu không | O(M) | O(N+M) |

Các cột là chi phí cho một thao tác trên cạnh đã xác định. Với đồ thị vô hướng, biểu diễn danh sách kề và tập kề thường phải cập nhật hai danh sách hoặc hai tập. Số lần cập nhật tăng gấp đôi nhưng không làm thay đổi bậc tiệm cận nếu mỗi phía có cùng cận.

### 8.1. Vì sao bảng không đưa ra một đáp án duy nhất?

Chi phí phụ thuộc điều kiện:

- Đồ thị đơn hay đa đồ thị.
- Có phải từ chối cạnh trùng không.
- Có cần giữ thứ tự láng giềng không.
- Có lưu cạnh đi vào riêng không.
- Có chỉ mục phụ hay không.
- Có tính chi phí tái cấp phát hay chỉ tính khấu hao.
- Có yêu cầu cập nhật trọng số đồng thời ở hai đầu không.

Một bảng độ phức tạp hữu ích phải ghi rõ các giả định này.

## 9. Đồ thị vô hướng: cập nhật hai phía

Với danh sách kề hoặc tập kề, một cạnh vô hướng {u,v} thường được lưu hai lần:

- v nằm trong danh sách kề của u.
- u nằm trong danh sách kề của v.

Do đó, thêm cạnh cần cập nhật cả hai đầu mút. Xóa cạnh cũng phải loại bỏ cả hai bản sao.

### 9.1. Bất biến đối xứng

Bất biến quan trọng là:

\[
v\in Adj[u]\iff u\in Adj[v]
\]

Nếu một phía tồn tại mà phía còn lại không có, cấu trúc không còn biểu diễn đúng đồ thị vô hướng.

Với ma trận kề, bất biến tương ứng là:

\[
A[u][v]=A[v][u]
\]

### 9.2. Cập nhật có tính nguyên tử

Trong môi trường có lỗi cấp phát hoặc nhiều luồng, hai cập nhật có thể không cùng thành công. Ví dụ, thêm v vào danh sách của u thành công nhưng cấp phát nút cho danh sách của v thất bại.

Các chiến lược xử lý:

- Cấp phát trước cả hai mục rồi mới gắn vào cấu trúc.
- Nếu cập nhật phía thứ hai thất bại, rollback phía thứ nhất.
- Dùng khóa đồng bộ hoặc giao dịch nếu có nhiều luồng cập nhật.
- Kiểm tra bất biến sau các thao tác quan trọng trong chế độ debug.

Độ phức tạp tiệm cận không tự bảo đảm tính nhất quán. Thiết kế thao tác phải nêu rõ trạng thái trung gian có thể quan sát hay không.

### 9.3. Cập nhật bậc đỉnh

Khi thêm cạnh {u,v}:

\[
deg(u)\leftarrow deg(u)+1
\]

\[
deg(v)\leftarrow deg(v)+1
\]

Khi xóa cạnh, giảm bậc của cả hai đầu mút. Nếu duy trì mảng bậc riêng, hai cập nhật đều O(1).

Với khuyên {u,u}, quy ước bậc thường tính khuyên hai lần trong đồ thị vô hướng. Cần thống nhất quy ước và xử lý riêng để không cập nhật bậc sai.

## 10. Đồ thị có hướng: danh sách đi ra và đi vào

Danh sách kề chỉ lưu láng giềng đi ra của u:

\[
AdjOut[u]=\{v:(u,v)\in E\}
\]

Kiểm tra cạnh (u,v) chỉ cần tìm v trong AdjOut[u]. Nếu cần liệt kê các cạnh đi vào u, có thể phải quét tất cả danh sách đi ra, tốn O(N+M).

Để hỗ trợ cả hai hướng truy vấn, có thể lưu thêm:

\[
AdjIn[v]=\{u:(u,v)\in E\}
\]

Khi thêm cạnh (u,v), cập nhật AdjOut[u] và AdjIn[v]. Khi xóa, xóa khỏi cả hai.

### 10.1. Chi phí cập nhật hai chỉ mục

Nếu cả hai phía là danh sách không sắp xếp, thêm có thể O(1) khi không kiểm tra trùng; xóa cần tìm trong hai danh sách, chi phí O(outdeg(u)+indeg(v)).

Nếu cả hai là tập băm, thao tác thêm/xóa có thời gian O(1) kỳ vọng ở mỗi phía.

Nếu chỉ lưu AdjOut, thêm và xóa chỉ cập nhật một cấu trúc nhưng truy vấn cạnh đi vào hoặc duyệt predecessor sẽ đắt hơn.

### 10.2. Chọn chỉ mục theo truy vấn

Không nên lưu cả danh sách đi vào và đi ra một cách máy móc. Hãy xem thuật toán phía trên cần gì:

- Duyệt BFS/DFS theo cạnh đi ra: AdjOut là đủ.
- Tìm đỉnh tiền nhiệm hoặc thuật toán trên đồ thị đảo: AdjIn hữu ích.
- Cần cả hai loại truy vấn thường xuyên: lưu cả hai và chấp nhận chi phí cập nhật kép.
- Dữ liệu gần như bất biến: có thể xây dựng chỉ mục phụ sau khi nạp đồ thị.

## 11. Cạnh trùng, khuyên và đa đồ thị

Chính sách cạnh trùng làm thay đổi thao tác thêm và xóa.

### 11.1. Đồ thị đơn

Trong đồ thị đơn, thêm cạnh đã tồn tại phải có hành vi xác định: từ chối, trả trạng thái không thay đổi hoặc cập nhật trọng số theo quy tắc đã chọn.

Nếu biểu diễn không tự ngăn trùng, cần kiểm tra trước khi thêm. Đây là lý do chèn đầu danh sách O(1) có thể trở thành O(deg(u)) khi xét đầy đủ ngữ nghĩa đồ thị đơn.

### 11.2. Đa đồ thị

Trong đa đồ thị, mỗi lần thêm cạnh song song có thể tạo một bản ghi mới. Nếu chỉ lưu tập láng giềng, tập này không đủ để phân biệt số cạnh song song. Cần danh sách hoặc đa tập, hoặc lưu ánh xạ từ cặp đỉnh sang danh sách mã cạnh.

Xóa một cạnh phải xác định cạnh nào bị xóa:

- Xóa một cạnh bất kỳ giữa u và v.
- Xóa cạnh có mã định danh cụ thể.
- Xóa tất cả cạnh giữa u và v.

Các thao tác có chi phí khác nhau. Nếu có danh sách các cạnh song song với số lượng q, xóa một cạnh cụ thể cần tìm mã cạnh trong nhóm đó; xóa tất cả cần xử lý q bản ghi.

### 11.3. Khuyên

Khuyên là cạnh từ một đỉnh đến chính nó. Trong đồ thị có hướng, đó là (u,u). Trong đồ thị vô hướng, nó có thể được lưu một lần hay theo quy ước đặc biệt, tùy biểu diễn.

Ma trận kề có một ô đường chéo. Danh sách kề cần quyết định có thêm một mục hay hai mục. Bậc của khuyên trong đồ thị vô hướng thường đóng góp hai. Quy ước phải được ghi rõ để các phép cập nhật bậc và số cạnh nhất quán.

## 12. Cập nhật trọng số và thuộc tính cạnh

Trong đồ thị có trọng số, một cạnh thường lưu bộ ba (u,v,w). Các thao tác kiểm tra và tìm cạnh vẫn dựa trên hai đầu mút, còn cập nhật trọng số thay đổi w.

### 12.1. Ma trận trọng số

Nếu dùng ma trận W và ma trận present, kiểm tra cạnh đọc present[u][v], còn cập nhật trọng số ghi W[u][v]. Mỗi thao tác O(1).

Nếu dùng một sentinel cho “không có cạnh”, phải bảo đảm sentinel không thể là trọng số hợp lệ. Nếu trọng số có thể âm hoặc bằng 0, chọn một giá trị sentinel tùy tiện có thể làm mất dữ liệu.

### 12.2. Danh sách kề

Với danh sách không sắp xếp, tìm đúng láng giềng mất O(deg(u)); sau đó cập nhật trọng số O(1). Với vector có thứ tự, tìm bằng nhị phân O(log(deg(u)+1)) và sửa trọng số O(1). Với tập băm ánh xạ v sang w, cập nhật có thể O(1) kỳ vọng.

### 12.3. Nhiều thuộc tính

Nếu cạnh chứa thời gian, dung lượng, nhãn, trạng thái hoặc nhiều trường khác, chi phí tìm cạnh không đổi nhưng chi phí sao chép và ghi bản ghi có thể phụ thuộc kích thước thuộc tính.

Mô hình RAM thường coi bản ghi có kích thước cố định. Nếu payload có kích thước lớn hoặc nằm ngoài bộ nhớ, cần cộng chi phí đọc/ghi payload và I/O.

## 13. Ví dụ tính chi phí theo bậc đỉnh

Giả sử đồ thị vô hướng có N = 6 đỉnh và M = 5 cạnh:

\[
E=\{\{0,1\},\{0,2\},\{0,3\},\{2,4\},\{2,5\}\}
\]

Bậc các đỉnh:

| Đỉnh | Các láng giềng | Bậc |
|---:|---|---:|
| 0 | 1, 2, 3 | 3 |
| 1 | 0 | 1 |
| 2 | 0, 4, 5 | 3 |
| 3 | 0 | 1 |
| 4 | 2 | 1 |
| 5 | 2 | 1 |

### 13.1. Kiểm tra cạnh (0,3)

- Ma trận kề: đọc A[0][3], O(1).
- Danh sách kề không sắp xếp: quét tối đa 3 láng giềng, O(deg(0)).
- Tập kề băm: O(1) kỳ vọng.
- Vector kề có thứ tự: O(log(3+1)).
- Danh sách cạnh: quét tối đa 5 cạnh, O(M).

### 13.2. Xóa cạnh {0,3}

- Ma trận kề: đặt A[0][3] và A[3][0] về 0, O(1).
- Danh sách kề: tìm 3 trong danh sách 0 và tìm 0 trong danh sách 3; chi phí O(deg(0)+deg(3)).
- Tập kề băm: xóa hai khóa ở hai tập, O(1) kỳ vọng.
- Vector kề: tìm và dịch phần tử trong hai vector; cận O(deg(0)+deg(3)).
- Danh sách cạnh: tìm cạnh trong M bản ghi rồi xóa; O(M) nếu không có chỉ mục.

Sau khi xóa, bậc của 0 và 3 đều giảm một; số cạnh giảm một. Các metadata này phải được cập nhật cùng thao tác.

### 13.3. Thêm cạnh {1,4}

Nếu đồ thị đơn:

- Ma trận kề: kiểm tra hai ô đối xứng, sau đó ghi hai ô, O(1).
- Danh sách kề: kiểm tra danh sách của 1 và 4 rồi thêm hai mục; O(deg(1)+deg(4)).
- Tập băm: tra cứu và chèn hai phía, O(1) kỳ vọng.
- Vector kề: tìm vị trí và chèn vào hai vector, O(deg(1)+deg(4)) do dịch chuyển.
- Danh sách cạnh: kiểm tra toàn bộ danh sách để tránh trùng, O(M), rồi append O(1) khấu hao.

Nếu cho phép cạnh song song, có thể bỏ bước kiểm tra trùng; chi phí của danh sách kề và danh sách cạnh giảm tương ứng.

## 14. Mật độ đồ thị và lựa chọn biểu diễn

Mật độ đồ thị vô hướng đơn có thể được đo bằng tỷ lệ số cạnh trên số cạnh tối đa:

\[
\rho=\frac{2M}{N(N-1)}
\]

với N lớn hơn 1. Đối với đồ thị có hướng đơn không có khuyên, số cạnh tối đa là N(N-1), nên:

\[
\rho=\frac{M}{N(N-1)}
\]

Mật độ không quyết định tuyệt đối biểu diễn, nhưng là tín hiệu quan trọng.

### 14.1. Đồ thị thưa

Đồ thị thưa có M nhỏ hơn nhiều so với N². Danh sách kề, tập kề hoặc danh sách cạnh thường tiết kiệm bộ nhớ hơn ma trận.

Ví dụ, một đồ thị có hàng triệu đỉnh nhưng mỗi đỉnh chỉ có vài láng giềng có thể không phù hợp với ma trận N × N.

### 14.2. Đồ thị dày

Nếu M có cùng bậc với N², ma trận kề có thể phù hợp. Ma trận cho phép kiểm tra cạnh O(1), duyệt tất cả láng giềng của một đỉnh bằng cách quét một hàng O(N).

Danh sách kề cũng có thể lưu nhiều cạnh, nhưng việc duyệt láng giềng vẫn O(deg(u)); khi bậc gần N, hai cách có thể cùng bậc thời gian nhưng khác nhau về cache và overhead.

### 14.3. Đồ thị thay đổi thường xuyên

Nếu thêm và xóa cạnh liên tục, cấu trúc cần hỗ trợ cập nhật nhanh. Tập kề băm thường hấp dẫn khi cần kiểm tra và cập nhật theo cặp đỉnh. Ma trận cũng cập nhật nhanh nhưng có chi phí bộ nhớ lớn và mở rộng tập đỉnh khó hơn.

Nếu đồ thị hầu như bất biến sau khi nạp, vector kề có thứ tự có thể đem lại truy vấn nhanh, thứ tự xác định và bố cục bộ nhớ gọn.

## 15. Cận thời gian theo thao tác và cấu trúc

Đặt \(d_u=deg(u)\) cho đồ thị vô hướng, hoặc \(d_u=outdeg(u)\) cho danh sách đi ra của đồ thị có hướng.

| Cấu trúc | Kiểm tra cạnh | Thêm, không kiểm tra trùng | Thêm, có kiểm tra trùng | Xóa |
|---|---:|---:|---:|---:|
| Ma trận kề | O(1) | O(1) | O(1) | O(1) |
| Danh sách liên kết | O(d_u) | O(1) | O(d_u) | O(d_u) |
| Tập băm | O(1) kỳ vọng | O(1) kỳ vọng | O(1) kỳ vọng | O(1) kỳ vọng |
| Vector chưa sắp xếp | O(d_u) | O(1) khấu hao ở cuối | O(d_u) | O(d_u), hoặc O(1) sau khi có vị trí với swap-delete |
| Vector đã sắp xếp | O(log(d_u+1)) | O(d_u) | O(d_u) | O(d_u) |
| Danh sách cạnh | O(M) | O(1) khấu hao | O(M) | O(M), hoặc O(1) sau khi có chỉ mục |

Bảng này tập trung vào một danh sách đầu mút của cạnh có hướng. Với cạnh vô hướng lưu hai phía, phải cộng chi phí của hai đầu mút. Với danh sách cạnh, một lần quét có thể dừng sớm nếu tìm thấy, nhưng cận xấu nhất vẫn O(M).

### 15.1. Vector chưa sắp xếp và swap-delete

Một vector chưa sắp xếp có thể xóa phần tử ở vị trí i bằng cách:

1. Ghi đè phần tử i bằng phần tử cuối.
2. Giảm kích thước vector.

Sau khi biết i, thao tác là O(1). Tuy nhiên, nếu không có chỉ mục, tìm i vẫn O(d_u). Nếu dùng bảng băm ánh xạ láng giềng sang vị trí, tìm có thể O(1) kỳ vọng; nhưng mỗi lần swap phải cập nhật chỉ mục của phần tử bị chuyển.

### 15.2. Chi phí khấu hao khi vector mở rộng

Vector động thường tăng dung lượng theo cấp số nhân. Một lần append bình thường O(1); lần cần mở rộng có thể sao chép O(d) phần tử. Qua nhiều lần append, tổng số phần tử được sao chép có thể được chặn bởi một hằng số nhân tổng số lần thêm.

Do đó, append có chi phí O(1) khấu hao. Nhưng kết luận này chỉ áp dụng cho thêm cuối vector; chèn giữa một vector có thứ tự vẫn cần dịch chuyển phần tử.

## 16. Chi phí bộ nhớ chi tiết

Độ phức tạp bộ nhớ thường được mô tả bằng số đỉnh và cạnh, nhưng hệ số thực tế phụ thuộc biểu diễn.

| Biểu diễn | Số ô hoặc mục chính | Bộ nhớ tiệm cận |
|---|---|---:|
| Ma trận kề | N × N ô | Θ(N²) |
| Danh sách kề có hướng | N danh sách, M mục cạnh | Θ(N+M) |
| Danh sách kề vô hướng | N danh sách, 2M mục cạnh | Θ(N+M) |
| Tập kề băm | N tập, khoảng M hoặc 2M mục | Θ(N+M), overhead cao hơn |
| Danh sách cạnh | M bản ghi cạnh và N metadata đỉnh nếu cần | Θ(N+M) |
| Danh sách cạnh + chỉ mục băm | M bản ghi, chỉ mục O(M) | Θ(N+M) |

### 16.1. Bộ nhớ dự phòng

Bảng băm thường giữ dung lượng lớn hơn số phần tử hiện tại để duy trì hệ số tải. Vector cũng có thể có capacity lớn hơn size.

Vì vậy, O(N+M) không cho biết chính xác số byte. Khi giới hạn RAM quan trọng, cần đo dung lượng cấp phát thực tế, bao gồm:

- Con trỏ và metadata.
- Dung lượng bucket.
- Vùng trống do capacity.
- Bộ cấp phát và căn chỉnh.
- Chỉ mục phụ.
- Bản ghi trọng số hoặc payload.

### 16.2. Đỉnh cô lập

Danh sách kề thường có một vùng chứa cho mỗi đỉnh, kể cả đỉnh không có cạnh. Vì vậy phần N vẫn cần thiết khi M = 0.

Ma trận vẫn cần N² ô. Danh sách cạnh có thể chỉ có một mảng rỗng nếu không cần metadata đỉnh, nhưng các thuật toán khác vẫn cần biết tập đỉnh và nhãn đỉnh.

## 17. Duy trì bất biến khi cập nhật

Một biểu diễn đúng phải thỏa các bất biến sau.

### 17.1. Số cạnh

Nếu edge_count được lưu riêng:

- Chỉ tăng khi thêm cạnh thực sự thành công.
- Chỉ giảm khi xóa cạnh thực sự tồn tại.
- Không tăng khi thao tác thêm bị từ chối do cạnh trùng.
- Với cạnh vô hướng lưu hai bản sao, edge_count vẫn tăng một, không tăng hai.

### 17.2. Bậc đỉnh

Đồ thị vô hướng:

- Thêm {u,v}: tăng bậc u và v.
- Xóa {u,v}: giảm bậc u và v.
- Khuyên: áp dụng quy ước bậc của mô hình.

Đồ thị có hướng:

- Thêm (u,v): tăng outdeg(u), tăng indeg(v).
- Xóa (u,v): giảm outdeg(u), giảm indeg(v).

### 17.3. Đối xứng và chỉ mục phụ

- Ma trận vô hướng phải đối xứng.
- Danh sách kề vô hướng phải có hai bản sao.
- Tập kề vô hướng phải chứa hai chiều.
- Chỉ mục cạnh phải trỏ đến đúng bản ghi sau khi xóa hoặc di chuyển.
- Trọng số của hai bản sao cạnh vô hướng phải giống nhau.

Một thao tác cập nhật nên được xem là hoàn tất chỉ khi tất cả cấu trúc liên quan đã được cập nhật nhất quán.

## 18. Cài đặt thao tác cập nhật theo hợp đồng

Một giao diện rõ ràng giúp các biểu diễn khác nhau có cùng ngữ nghĩa. Ví dụ, add_edge có thể trả về một trong các trạng thái:

- ADDED: cạnh mới đã được thêm.
- ALREADY_EXISTS: cạnh đã có, không thay đổi.
- INVALID_VERTEX: một đầu mút không hợp lệ.
- REJECTED: thao tác vi phạm quy tắc của đồ thị.

Pseudocode tổng quát:

    add_edge(u, v, weight):
        if u or v is not a valid vertex:
            return INVALID_VERTEX

        if graph is simple and has_edge(u, v):
            return ALREADY_EXISTS

        update the selected representation
        update degree metadata
        update edge_count
        return ADDED

Xóa cạnh:

    remove_edge(u, v):
        if u or v is not a valid vertex:
            return INVALID_VERTEX

        if not has_edge(u, v):
            return NOT_FOUND

        remove edge from every required index or endpoint list
        update degree metadata
        update edge_count
        return REMOVED

Trong thực tế, thứ tự thao tác có thể cần điều chỉnh để tránh trạng thái trung gian không nhất quán. Ví dụ, cấp phát các nút mới trước khi sửa liên kết cũ, hoặc ghi lại thông tin cần thiết để rollback nếu một bước thất bại.

### 18.1. Cập nhật trọng số

Nếu cạnh đã tồn tại:

    set_weight(u, v, new_weight):
        locate edge (u, v)
        if edge does not exist:
            return NOT_FOUND

        update stored weight
        if undirected:
            update mirrored record
        return UPDATED

Nếu đồ thị đơn có quy tắc add_edge cập nhật trọng số khi cạnh tồn tại, cần đặt tên và hợp đồng rõ ràng. Không nên để thao tác “thêm” đôi khi tạo cạnh, đôi khi ghi đè trọng số mà không thông báo.

## 19. Cập nhật theo lô và xây dựng đồ thị

Nếu phải thêm M cạnh từ một tệp hoặc luồng dữ liệu, có thể xây dựng đồ thị theo lô thay vì gọi thao tác cập nhật riêng lẻ theo cách thiếu tối ưu.

### 19.1. Nạp ma trận

Cần khởi tạo N² ô rồi đọc M cạnh và đặt ô tương ứng. Thời gian thường là O(N²+M). Nếu N lớn và đồ thị thưa, khởi tạo ma trận đã là chi phí lớn.

### 19.2. Nạp danh sách kề

Khởi tạo N danh sách rồi thêm mỗi cạnh. Nếu cho phép cạnh trùng hoặc đầu vào bảo đảm không trùng, thêm đầu danh sách có thể O(1) mỗi phía, tổng O(N+M).

Nếu cần loại cạnh trùng bằng cách tìm tuyến tính trong danh sách hiện có, tổng chi phí phụ thuộc bậc các đỉnh và có thể tăng đáng kể. Có thể dùng bảng băm tạm hoặc sắp xếp các cặp cạnh để loại trùng theo lô.

### 19.3. Sắp xếp cạnh theo đầu mút

Một chiến lược là:

1. Đọc các cạnh vào một vector.
2. Chuẩn hóa cặp đầu mút nếu là đồ thị vô hướng.
3. Sắp xếp theo (u,v).
4. Loại hoặc gộp cạnh trùng theo chính sách.
5. Dựng các vùng láng giềng liên tục.

Bước sắp xếp thường O(M log M) theo so sánh. Sau khi sắp xếp, có thể xây dựng vector kề đã sắp xếp trong O(N+M) nếu đã có cách phân nhóm phù hợp.

Đây là ví dụ cho thấy cập nhật đơn lẻ và xây dựng theo lô có thể có chiến lược tối ưu khác nhau.

## 20. Tác động của cache và chi phí I/O

Hai cấu trúc có cùng độ phức tạp tiệm cận có thể khác nhau đáng kể về thời gian thực tế.

### 20.1. Truy cập liên tục

Vector kề và danh sách cạnh lưu phần tử liên tục hoặc gần liên tục. Duyệt chúng thường tận dụng cache tốt, giảm số lần truy cập bộ nhớ rời rạc.

Danh sách liên kết có thể phải lần theo con trỏ đến nhiều vùng nhớ khác nhau. Mỗi bước phụ thuộc vào địa chỉ của bước trước, nên khó tận dụng truy cập tuần tự.

### 20.2. Ma trận và locality

Ma trận có thể có locality tốt khi quét một hàng hoặc một khối. Tuy nhiên, kiểm tra cạnh ngẫu nhiên có thể truy cập các vị trí xa nhau. Bộ nhớ tổng N² có thể khiến working set vượt cache và RAM.

### 20.3. Bảng băm

Bảng băm giảm số bước tìm kiếm kỳ vọng nhưng có thể truy cập bucket và vùng nhớ không liên tục. Với đồ thị nhỏ hoặc bậc thấp, chi phí hash và cache miss có thể làm nó chậm hơn vector tuyến tính dù cận tiệm cận tốt hơn.

### 20.4. Đồ thị lớn hơn RAM

Nếu đồ thị không nằm trọn trong RAM, chi phí I/O có thể chi phối. Một thao tác kiểm tra cạnh O(1) trong mô hình RAM không nhất thiết là một lần đọc đĩa đơn giản nếu ma trận hoặc bảng băm nằm trên bộ nhớ ngoài.

Cần xem xét:

- Số block phải đọc để tìm cạnh.
- Cách sắp xếp dữ liệu theo đỉnh.
- Khả năng gom nhiều truy vấn vào một block.
- Cập nhật ngẫu nhiên hay tuần tự.
- Chi phí ghi lại chỉ mục sau cập nhật.

Khi đồ thị lớn hơn RAM, cấu trúc tối ưu trong mô hình RAM có thể không còn tối ưu về I/O.

## 21. Ví dụ lựa chọn theo kiểu ứng dụng

### 21.1. Mạng đường bộ

Đỉnh là giao lộ, cạnh là đoạn đường. Đồ thị thường thưa so với số cặp giao lộ có thể có. Danh sách kề có trọng số thường phù hợp để duyệt các đường đi ra từ một giao lộ.

Nếu dữ liệu được nạp theo lô và ít thay đổi, vector kề liên tục có thể hiệu quả. Nếu hệ thống cần cập nhật đường đóng/mở thường xuyên và truy vấn cạnh liên tục, tập kề băm hoặc chỉ mục phụ có thể hữu ích.

### 21.2. Mạng xã hội

Đỉnh là tài khoản, cạnh là quan hệ. Đồ thị có thể rất lớn và thưa, nhưng một số đỉnh có bậc cực cao.

Danh sách kề tiết kiệm bộ nhớ tổng thể. Tập băm hỗ trợ kiểm tra quan hệ nhanh kỳ vọng, nhưng các bảng băm của đỉnh có bậc thấp có thể có overhead. Một cấu trúc lai có thể dùng vector nhỏ cho bậc thấp và bảng băm cho đỉnh bậc cao.

### 21.3. Lưới nhỏ hoặc đồ thị dày

Nếu số đỉnh vừa phải và hầu hết cặp đỉnh có cạnh, ma trận kề cung cấp kiểm tra cạnh O(1), cấu trúc đơn giản và có thể tận dụng truy cập mảng.

### 21.4. Thuật toán xử lý toàn bộ cạnh

Nếu ứng dụng thường xuyên sắp xếp cạnh theo trọng số hoặc quét mọi cạnh, danh sách cạnh có thể là biểu diễn chính. Nếu đồng thời cần kiểm tra cạnh nhanh, thêm chỉ mục phụ theo cặp đầu mút.

### 21.5. Đồ thị có nhiều cập nhật nhưng ít truy vấn duyệt láng giềng

Tập kề băm có thể phù hợp vì thêm, xóa và kiểm tra cạnh có thời gian kỳ vọng hằng số. Nếu ứng dụng chủ yếu duyệt tất cả láng giềng theo thứ tự, vector kề có thể thuận tiện hơn.

## 22. Những lỗi phân tích thường gặp

1. **Nói thêm cạnh vào danh sách kề luôn O(1).** Chỉ đúng khi không phải kiểm tra trùng hoặc có chỉ mục phù hợp.
2. **Bỏ qua đầu mút thứ hai của cạnh vô hướng.** Danh sách kề phải cập nhật cả hai phía.
3. **Nhầm số bản sao cạnh với số cạnh của đồ thị.** Một cạnh vô hướng thường có hai mục trong danh sách nhưng chỉ là một cạnh logic.
4. **Ghi O(1) cho bảng băm mà không nêu kỳ vọng.** Cận xấu nhất có thể suy giảm khi va chạm.
5. **Cho rằng vector đã sắp xếp chèn O(log d).** Tìm vị trí O(log d), nhưng dịch phần tử có thể O(d).
6. **Cho rằng xóa khỏi danh sách liên kết luôn O(1).** Phải tìm nút và thường cả nút đứng trước.
7. **Quên chi phí kiểm tra cạnh trùng.** Ngữ nghĩa đơn đồ thị có thể làm thao tác thêm đắt hơn.
8. **Dùng ma trận cho đồ thị rất thưa mà không tính N² ô.** Bộ nhớ có thể vượt xa số cạnh thực tế.
9. **Không phân biệt thêm cạnh và thêm đỉnh.** Mở rộng ma trận khi thêm đỉnh có thể tốn Θ(N²).
10. **Xóa một phía của cạnh vô hướng.** Việc này phá vỡ bất biến đối xứng.
11. **Không cập nhật bậc và edge_count.** Metadata sai làm các thuật toán sau cho kết quả sai.
12. **Dùng trọng số 0 làm dấu không có cạnh trong khi 0 hợp lệ.** Cần sentinel an toàn hoặc cờ hiện diện riêng.
13. **Không xác định chính sách cạnh song song.** Một tập láng giềng đơn không biểu diễn được nhiều cạnh cùng cặp đỉnh.
14. **Không duy trì chỉ mục sau swap-delete.** Bảng ánh xạ có thể trỏ đến bản ghi sai.
15. **Bỏ qua chi phí tái băm hoặc mở rộng vector.** Cần phân biệt chi phí một lần và chi phí khấu hao.
16. **Chỉ dựa vào ký hiệu O để chọn cấu trúc.** Cache, cấp phát, locality và I/O có thể quyết định hiệu năng thực tế.

## 23. Bài tập tự kiểm tra

### Bài 1: Ma trận kề

Một đồ thị có 2.000 đỉnh. Ma trận kề không trọng số cần bao nhiêu ô?

**Đáp án:**

Ma trận có \(N^2=2.000^2=4.000.000\) ô. Số cạnh không làm thay đổi số ô đã cấp phát.

### Bài 2: Danh sách kề vô hướng

Một đồ thị vô hướng có M = 12.000 cạnh. Nếu mỗi cạnh được lưu trong danh sách kề của cả hai đầu mút, có bao nhiêu mục cạnh?

**Đáp án:**

Có \(2M=24.000\) mục láng giềng, chưa tính N đầu danh sách và metadata.

### Bài 3: Kiểm tra bằng danh sách kề

Đỉnh u có 80 láng giềng. Cận xấu nhất để kiểm tra v có kề với u bằng danh sách không sắp xếp là gì?

**Đáp án:**

Phải quét tối đa 80 mục, nên là O(deg(u)) = O(80), tức O(deg(u)) theo biến đầu vào.

### Bài 4: Thêm cạnh có kiểm tra trùng

Vì sao thêm cạnh vào danh sách liên kết đầu danh sách có thể là O(deg(u)) thay vì O(1)?

**Đáp án:**

Chèn đầu danh sách là O(1), nhưng nếu đồ thị đơn thì phải kiểm tra v đã có trong danh sách của u chưa. Việc kiểm tra tuyến tính tốn O(deg(u)), và chi phí đó chi phối tổng thao tác.

### Bài 5: Đồ thị vô hướng với tập băm

Thêm cạnh {u,v} bằng hai tập kề băm cần cập nhật những gì và có thời gian kỳ vọng nào?

**Đáp án:**

Chèn v vào tập của u và u vào tập của v. Mỗi thao tác kỳ vọng O(1), nên tổng thời gian kỳ vọng O(1), với điều kiện cập nhật cả hai phía thành công và giữ bất biến đối xứng.

### Bài 6: Vector kề sắp xếp

Một đỉnh có d = 1.024 láng giềng. Tìm một láng giềng bằng tìm kiếm nhị phân có cận nào? Chèn vào giữa vector có cận nào?

**Đáp án:**

Tìm kiếm là O(log d), xấp xỉ 10 bước so sánh. Chèn có thể phải dịch đến O(d) phần tử, nên là O(d).

### Bài 7: Danh sách cạnh

Một danh sách cạnh có M = 50.000 bản ghi và không có chỉ mục. Cận xấu nhất để kiểm tra một cạnh là gì?

**Đáp án:**

Phải quét tối đa 50.000 bản ghi, nên là O(M).

### Bài 8: Cập nhật bậc

Trong đồ thị vô hướng, thêm cạnh mới {u,v} với u khác v làm bậc hai đỉnh thay đổi thế nào?

**Đáp án:**

Tăng deg(u) và deg(v) mỗi giá trị một. Số cạnh logic tăng một.

### Bài 9: Đồ thị có hướng

Nếu chỉ lưu danh sách cạnh đi ra, muốn tìm tất cả đỉnh có cạnh đi vào v thì cận đơn giản là gì?

**Đáp án:**

Có thể phải quét tất cả N danh sách và M mục cạnh, nên O(N+M). Lưu thêm danh sách cạnh đi vào giúp truy vấn theo indeg(v).

### Bài 10: Bảng băm và cận xấu nhất

Một tập kề băm có thời gian kiểm tra cạnh O(1) kỳ vọng. Có thể khẳng định cận xấu nhất luôn O(1) không?

**Đáp án:**

Không. Va chạm xấu có thể khiến tra cứu phụ thuộc số mục trong tập, chẳng hạn O(deg(u)) với cách xử lý đơn giản. O(1) là cận kỳ vọng dưới giả định phù hợp.

### Bài 11: Ma trận và đồ thị thưa

Vì sao ma trận kề có thể lãng phí bộ nhớ khi N lớn nhưng M rất nhỏ?

**Đáp án:**

Ma trận luôn dành N² ô, kể cả các cặp không có cạnh. Danh sách kề chỉ lưu N đầu danh sách và số mục cạnh tỷ lệ với M, nên thường cần O(N+M) bộ nhớ.

### Bài 12: Chỉ mục phụ và swap-delete

Một cạnh ở vị trí i trong vector bị xóa bằng cách chuyển phần tử cuối vào i. Vì sao phải cập nhật bảng băm ánh xạ cạnh sang vị trí?

**Đáp án:**

Phần tử cuối đã chuyển sang vị trí i, nên chỉ mục cũ của nó không còn đúng. Nếu không sửa, lần truy vấn hoặc xóa tiếp theo có thể truy cập sai phần tử.

## 24. Quy trình chọn biểu diễn và phân tích thao tác

Khi thiết kế một đồ thị động, hãy đi theo các bước:

1. Xác định đồ thị có hướng hay vô hướng.
2. Xác định có cho phép khuyên hoặc cạnh song song không.
3. Ghi số đỉnh N, số cạnh M và phân bố bậc đỉnh.
4. Liệt kê thao tác thường xuyên: kiểm tra, thêm, xóa, cập nhật trọng số hay duyệt toàn bộ cạnh.
5. Xác định có cần truy vấn predecessor và successor hay không.
6. Chọn ma trận nếu đồ thị đủ dày hoặc kiểm tra cạnh O(1) là ưu tiên và bộ nhớ cho phép.
7. Chọn danh sách kề nếu đồ thị thưa và cần duyệt láng giềng.
8. Chọn tập kề băm nếu cần cập nhật và kiểm tra cạnh nhanh theo kỳ vọng.
9. Chọn vector kề có thứ tự nếu truy vấn nhiều, cập nhật ít và cần thứ tự xác định.
10. Chọn danh sách cạnh nếu thường xuyên xử lý toàn bộ cạnh; thêm chỉ mục nếu cần tra cứu theo cặp đỉnh.
11. Tính riêng chi phí kiểm tra trùng trước khi thêm cạnh.
12. Với đồ thị vô hướng, cộng chi phí cập nhật cả hai đầu mút.
13. Với đồ thị có hướng, quyết định có cần lưu cả danh sách đi ra và đi vào.
14. Duy trì edge_count, bậc đỉnh, trọng số và chỉ mục phụ nhất quán.
15. Đánh giá chi phí mở rộng, tái băm và dịch chuyển theo khấu hao khi phù hợp.
16. Đo bộ nhớ, cache miss, thời gian cập nhật và thời gian truy vấn trên dữ liệu gần với ứng dụng thật.

## 25. Kết luận về chi phí thêm, xóa và kiểm tra cạnh

Chi phí cập nhật cạnh phụ thuộc cách lưu đồ thị. Ma trận kề cung cấp kiểm tra, thêm và xóa cạnh O(1), đổi lại cần O(N²) bộ nhớ và chi phí mở rộng tập đỉnh có thể lớn. Danh sách kề tiết kiệm bộ nhớ O(N+M), nhưng tìm hoặc xóa một láng giềng thường phụ thuộc bậc đỉnh. Tập kề băm hỗ trợ kiểm tra, thêm và xóa O(1) kỳ vọng; vector có thứ tự cho tìm kiếm O(log d) nhưng chèn và xóa có thể O(d); danh sách cạnh thuận tiện cho duyệt toàn bộ cạnh nhưng tìm một cạnh thường O(M) nếu không có chỉ mục.

Phân tích phải tính cả ngữ nghĩa thao tác. Thêm vào đầu danh sách có thể O(1), nhưng thêm vào đơn đồ thị cần kiểm tra trùng. Cạnh vô hướng thường được lưu ở hai đầu nên phải cập nhật hai phía và giữ bất biến đối xứng. Đồ thị có hướng có thể cần cả danh sách đi ra và đi vào. Trọng số, cạnh song song, khuyên và chỉ mục phụ cũng ảnh hưởng cách cập nhật.

Khi lựa chọn, hãy kết hợp mật độ đồ thị, phân bố bậc, tỷ lệ truy vấn và cập nhật, bộ nhớ, cache và I/O. Ký hiệu tiệm cận mô tả xu hướng tăng theo N, M và bậc đỉnh; đo thực nghiệm cho biết chi phí cấp phát và truy cập bộ nhớ trong môi trường thực tế. Một biểu diễn tốt là biểu diễn đáp ứng đúng các thao tác quan trọng của ứng dụng với tổng chi phí phù hợp.

