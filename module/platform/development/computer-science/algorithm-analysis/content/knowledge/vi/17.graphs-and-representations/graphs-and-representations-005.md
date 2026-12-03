# Chi phí thêm, xóa và kiểm tra cạnh theo cấu trúc lưu trữ

Khi làm việc với đồ thị, ba thao tác thường xuyên xuất hiện là thêm một cạnh, xóa một cạnh và kiểm tra hai đỉnh có nối với nhau hay không. Cùng một đồ thị có thể được lưu bằng ma trận kề, danh sách kề, tập kề dùng bảng băm hoặc danh sách cạnh. Mỗi cách biểu diễn có chi phí cập nhật và truy vấn khác nhau.

Không có một cấu trúc luôn tốt nhất. Ma trận kề kiểm tra cạnh rất nhanh nhưng dùng nhiều bộ nhớ. Danh sách kề tiết kiệm bộ nhớ trên đồ thị thưa và thuận tiện khi duyệt láng giềng, nhưng việc tìm rồi xóa một cạnh có thể cần quét danh sách. Tập kề dùng bảng băm hỗ trợ thêm, xóa và kiểm tra nhanh theo kỳ vọng, còn danh sách cạnh phù hợp khi thường xuyên duyệt toàn bộ cạnh.

Bài học này phân tích chi phí của ba thao tác theo từng cấu trúc, làm rõ ảnh hưởng của đồ thị có hướng, vô hướng, cạnh trùng và cách cài đặt danh sách.

## 1. Mô hình và quy ước phân tích

Xét đồ thị \(G=(V,E)\), trong đó:

- \(V\) là tập đỉnh, có \(V=|V|\) đỉnh.
- \(E\) là tập cạnh, có \(E=|E|\) cạnh.
- \(u,v\) là hai đỉnh đã tồn tại trong đồ thị.
- Thêm cạnh là đưa quan hệ nối giữa \(u\) và \(v\) vào cấu trúc.
- Xóa cạnh là loại bỏ quan hệ đó.
- Kiểm tra cạnh là xác định cạnh \((u,v)\) có tồn tại hay không.

Để so sánh công bằng, trước hết giả sử đồ thị đơn: không có cạnh song song và không có khuyên, trừ khi nói rõ trường hợp khác. Với đồ thị có hướng, \((u,v)\) khác \((v,u)\). Với đồ thị vô hướng, hai ký hiệu này biểu diễn cùng một cạnh.

Ta cũng giả sử các đỉnh được ánh xạ thành chỉ số nguyên từ 0 đến \(V-1\). Nếu đỉnh được định danh bằng chuỗi hoặc khóa phức tạp, chi phí ánh xạ tên đỉnh sang chỉ số cần được tính riêng.

Ký hiệu \(\deg(u)\) là số láng giềng của \(u\). Với đồ thị có hướng, cần phân biệt bậc ra \(\deg^+(u)\) và bậc vào \(\deg^-(u)\). Khi phân tích danh sách kề, chi phí kiểm tra một cạnh đi ra từ \(u\) phụ thuộc vào độ dài danh sách láng giềng tương ứng.

## 2. Ma trận kề

Ma trận kề là mảng hai chiều \(A\) kích thước \(V\times V\). Với đồ thị đơn:

\[
A[u][v]=
\begin{cases}
1,&\text{nếu có cạnh }u\to v\\
0,&\text{nếu không có cạnh}
\end{cases}
\]

Với đồ thị vô hướng, ma trận đối xứng:

\[
A[u][v]=A[v][u]
\]

### 2.1. Thêm cạnh

Để thêm cạnh \(u\to v\), gán:

    A[u][v] = 1

Đây là một phép truy cập và gán theo chỉ số, nên thời gian \(O(1)\). Với đồ thị vô hướng, cập nhật thêm ô đối xứng \(A[v][u]\), vẫn chỉ là số thao tác hằng số:

\[
T_{\mathrm{add}}(V)=O(1)
\]

Nếu ma trận chưa được cấp phát, chi phí khởi tạo \(V^2\) ô là \(O(V^2)\). Chi phí khởi tạo này là chi phí xây dựng cấu trúc, không nên cộng nhầm vào mỗi lần thêm cạnh sau đó.

### 2.2. Xóa cạnh

Xóa cạnh bằng cách gán ô tương ứng về 0:

    A[u][v] = 0

Với đồ thị vô hướng, đồng thời đặt \(A[v][u]=0\). Số phép gán là hằng số:

\[
T_{\mathrm{remove}}(V)=O(1)
\]

Nếu cạnh không tồn tại, phép gán vẫn an toàn với biểu diễn đồ thị đơn; tuy nhiên, nếu chương trình cần báo cạnh có tồn tại trước khi xóa hay không, có thể kiểm tra ô đó với chi phí \(O(1)\).

### 2.3. Kiểm tra cạnh

Kiểm tra trực tiếp:

    exists = (A[u][v] == 1)

Chỉ cần một lần truy cập ma trận:

\[
T_{\mathrm{check}}(V)=O(1)
\]

Đây là ưu điểm lớn của ma trận kề khi thuật toán thực hiện nhiều truy vấn kiểm tra cạnh.

### 2.4. Bộ nhớ và hạn chế

Ma trận luôn lưu \(V^2\) ô, nên bộ nhớ là:

\[
S(V)=\Theta(V^2)
\]

Ngay cả khi đồ thị chỉ có vài cạnh, phần lớn ô vẫn phải được cấp phát. Ma trận phù hợp với đồ thị dày, nơi số cạnh có bậc gần \(V^2\), hoặc khi kiểm tra sự tồn tại của cạnh diễn ra rất thường xuyên.

Ma trận cũng có thể biểu diễn trọng số bằng cách lưu trọng số thay vì 0/1. Khi đó cần một giá trị riêng biểu diễn không có cạnh, chẳng hạn một cờ boolean hoặc sentinel phù hợp. Không nên mặc định trọng số 0 nghĩa là không có cạnh nếu đồ thị cho phép cạnh trọng số 0.

## 3. Danh sách kề bằng mảng hoặc vector

Danh sách kề lưu cho mỗi đỉnh \(u\) một danh sách các đỉnh kề. Với đồ thị có hướng, danh sách của \(u\) thường chứa các đỉnh \(v\) sao cho có cạnh \(u\to v\). Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) được ghi ở cả danh sách của \(u\) và \(v\).

### 3.1. Thêm cạnh

Với đồ thị có hướng, thêm \(v\) vào danh sách của \(u\):

    adj[u].append(v)

Nếu danh sách là vector động, append thường có chi phí \(O(1)\) khấu hao. Khi vector phải cấp phát lại và sao chép phần tử, một lần append riêng lẻ có thể tốn \(O(\deg(u))\), nhưng tổng chi phí của nhiều lần append vẫn tuyến tính theo số phần tử được thêm.

Với đồ thị vô hướng, phải thêm hai mục:

    adj[u].append(v)
    adj[v].append(u)

Vì số lần append là hằng số, thời gian thêm cạnh vẫn là \(O(1)\) khấu hao. Nếu cần bảo đảm không thêm cạnh trùng, chương trình phải tìm xem \(v\) đã có trong adj[u] chưa. Việc tìm này tốn \(O(\deg(u))\), và với đồ thị vô hướng còn cần kiểm tra hoặc duy trì tính nhất quán ở danh sách đầu kia.

### 3.2. Xóa cạnh

Danh sách không có chỉ số trực tiếp cho một cạnh cụ thể nếu chỉ lưu các đỉnh kề. Muốn xóa cạnh \(u\to v\), trước tiên phải tìm \(v\) trong adj[u].

Nếu danh sách được lưu bằng vector không có thứ tự, sau khi tìm thấy có thể thay phần tử đó bằng phần tử cuối rồi xóa phần tử cuối. Bước xóa sau khi tìm là \(O(1)\), nhưng tìm kiếm vẫn tốn \(O(\deg(u))\).

Nếu cần giữ thứ tự các láng giềng, xóa một phần tử giữa vector còn phải dịch chuyển các phần tử phía sau, cũng tốn \(O(\deg(u))\).

Với đồ thị vô hướng, phải tìm và xóa \(v\) khỏi adj[u], đồng thời tìm và xóa \(u\) khỏi adj[v]. Cận thời gian là:

\[
T_{\mathrm{remove}}=O(\deg(u)+\deg(v))
\]

Với đồ thị có hướng, nếu chỉ lưu danh sách cạnh đi ra, xóa cạnh \(u\to v\) chỉ cần tìm trong adj[u], nên là \(O(\deg^+(u))\).

### 3.3. Kiểm tra cạnh

Để kiểm tra \(u\to v\), duyệt danh sách adj[u] để xem có phần tử \(v\) hay không:

    exists = false
    for each w in adj[u]:
        if w == v:
            exists = true
            break

Thời gian xấu nhất:

\[
T_{\mathrm{check}}=O(\deg(u))
\]

Với đồ thị vô hướng, có thể tìm trong danh sách của một trong hai đầu mút; thông thường chọn danh sách ngắn hơn nếu có thể biết trước độ dài. Cận đơn giản vẫn là \(O(\deg(u))\) hoặc \(O(\deg(v))\) tùy đầu được chọn.

### 3.4. Bộ nhớ

Danh sách kề lưu một mục cho mỗi đầu mút của cạnh. Với đồ thị có hướng, có \(E\) mục; với đồ thị vô hướng, có \(2E\) mục nếu lưu cả hai chiều. Cộng thêm mảng chứa danh sách cho \(V\) đỉnh:

\[
S(V,E)=\Theta(V+E)
\]

Đây là biểu diễn tiết kiệm cho đồ thị thưa. Nó cũng cho phép duyệt tất cả láng giềng của một đỉnh trong \(O(\deg(u))\), thay vì phải quét cả hàng ma trận trong \(O(V)\).

## 4. Danh sách kề dùng danh sách liên kết

Thay vì vector, mỗi đỉnh có thể giữ một danh sách liên kết các láng giềng.

- Thêm vào đầu danh sách: \(O(1)\).
- Kiểm tra cạnh: \(O(\deg(u))\), vì phải đi qua các nút.
- Xóa cạnh: \(O(\deg(u))\) để tìm nút, sau đó nối lại con trỏ trong \(O(1)\).

Nếu đã có con trỏ trực tiếp tới nút cần xóa và biết nút trước nó, bước tháo nút là \(O(1)\). Nhưng nếu chỉ biết hai đỉnh \(u,v\), cấu trúc vẫn phải tìm nút biểu diễn \(v\) trong danh sách của \(u\). Vì vậy, không thể kết luận xóa cạnh \(O(1)\) chỉ từ việc dùng danh sách liên kết.

Danh sách liên kết có thể tránh chi phí dịch chuyển phần tử khi xóa, nhưng tốn thêm bộ nhớ cho con trỏ và có tính cục bộ bộ nhớ kém hơn vector. Lựa chọn này phụ thuộc mẫu cập nhật và yêu cầu lưu trữ.

## 5. Tập kề dùng bảng băm

Một biến thể của danh sách kề là lưu tập láng giềng cho mỗi đỉnh bằng hash set. Ví dụ, adj[u] là tập các đỉnh có cạnh đi ra từ \(u\).

### 5.1. Thêm cạnh

Thêm \(v\) vào adj[u]:

    adj[u].insert(v)

Thao tác chèn vào bảng băm có thời gian \(O(1)\) kỳ vọng hoặc khấu hao trong mô hình thông thường. Với đồ thị vô hướng, chèn vào cả adj[u] và adj[v], vẫn có chi phí kỳ vọng \(O(1)\).

Tập hợp tự loại bỏ phần tử trùng, nên thuận tiện khi đồ thị đơn và thao tác thêm cạnh có thể được gọi lặp lại. Tuy nhiên, nếu cần phát hiện xem cạnh đã tồn tại để báo trạng thái thay đổi, có thể dùng kết quả trả về từ insert.

### 5.2. Xóa cạnh

Xóa \(v\) khỏi adj[u] dùng thao tác erase theo khóa:

    adj[u].erase(v)

Thời gian kỳ vọng \(O(1)\). Với đồ thị vô hướng, xóa ở cả hai tập đầu mút, vẫn là \(O(1)\) kỳ vọng.

Trong trường hợp xấu nhất, nhiều khóa có thể va chạm hoặc bảng băm phải xử lý cụm dài; khi đó thao tác có thể lên tới \(O(\deg(u))\). Vì vậy, cần ghi rõ đây là cận kỳ vọng hoặc khấu hao, không phải cận xấu nhất tuyệt đối.

### 5.3. Kiểm tra cạnh

Kiểm tra thành viên:

    exists = adj[u].contains(v)

Thời gian kỳ vọng \(O(1)\), xấu nhất \(O(\deg(u))\). Đây là lựa chọn phù hợp khi chương trình thường xuyên hỏi một cạnh cụ thể có tồn tại hay không, nhưng vẫn muốn lưu đồ thị theo kiểu danh sách kề.

### 5.4. Bộ nhớ và thứ tự

Tập kề dùng \(O(V+E)\) bộ nhớ theo số phần tử lưu, nhưng bảng băm có thêm dung lượng dự phòng, bucket và metadata. Vì thế hằng số bộ nhớ thường lớn hơn vector.

Các phần tử trong hash set không có thứ tự duyệt ổn định. Nếu thuật toán yêu cầu láng giềng được duyệt theo thứ tự tăng, có thể phải sắp xếp khi duyệt hoặc dùng cấu trúc tập có thứ tự, đổi lại chi phí cập nhật và truy vấn thường là \(O(\log\deg(u))\).

## 6. Danh sách cạnh

Danh sách cạnh lưu toàn bộ cạnh dưới dạng các cặp \((u,v)\), hoặc bộ ba \((u,v,w)\) nếu có trọng số.

Ví dụ:

    edges = [
        (0, 2),
        (0, 4),
        (2, 3),
        (3, 4)
    ]

### 6.1. Thêm cạnh

Nếu dùng vector động, thêm một bản ghi cạnh vào cuối danh sách:

    edges.append((u, v))

Thời gian \(O(1)\) khấu hao. Nếu cần tránh cạnh trùng mà không có chỉ mục phụ, phải quét danh sách cạnh trước khi thêm, tốn \(O(E)\).

### 6.2. Xóa cạnh

Nếu chỉ có danh sách cạnh, muốn xóa \((u,v)\) phải tìm bản ghi tương ứng. Tìm kiếm tuyến tính tốn \(O(E)\). Sau khi tìm thấy, có thể thay bằng phần tử cuối và xóa cuối trong \(O(1)\) nếu thứ tự không quan trọng; nếu phải giữ thứ tự, dịch chuyển phần tử cũng tốn \(O(E)\).

Với đồ thị vô hướng, cần coi \((u,v)\) và \((v,u)\) là cùng một cạnh khi tìm. Nếu danh sách lưu một bản ghi cho mỗi cạnh vô hướng, phép kiểm tra phải xét hai thứ tự hoặc chuẩn hóa cặp đầu mút.

### 6.3. Kiểm tra cạnh

Không có chỉ mục phụ, kiểm tra một cạnh yêu cầu quét danh sách:

\[
T_{\mathrm{check}}=O(E)
\]

Danh sách cạnh phù hợp khi thuật toán thường xuyên duyệt toàn bộ cạnh, ví dụ sắp xếp cạnh theo trọng số trong Kruskal, hoặc khi dữ liệu chủ yếu được đọc tuần tự. Nó kém phù hợp khi có rất nhiều truy vấn kiểm tra cạnh riêng lẻ.

### 6.4. Bộ nhớ

Mỗi cạnh được lưu một lần, nên bộ nhớ là:

\[
S(E)=\Theta(E)
\]

Nếu cần lưu cả các đỉnh cô lập, phải lưu riêng danh sách hoặc số lượng đỉnh \(V\), vì danh sách cạnh không tự thể hiện những đỉnh không có cạnh.

## 7. Bảng so sánh chi phí

Bảng dưới đây giả sử đồ thị đơn, các đỉnh đã được ánh xạ sang chỉ số, danh sách kề không có chỉ mục phụ và danh sách cạnh không có bảng băm phụ. Với đồ thị vô hướng, thao tác thêm/xóa danh sách kề cần cập nhật cả hai đầu mút, nhưng hệ số hằng số không đổi bậc.

| Cấu trúc | Thêm cạnh | Xóa cạnh | Kiểm tra cạnh | Bộ nhớ |
|---|---:|---:|---:|---:|
| Ma trận kề | \(O(1)\) | \(O(1)\) | \(O(1)\) | \(\Theta(V^2)\) |
| Danh sách kề bằng vector | \(O(1)\) khấu hao | \(O(\deg(u))\), vô hướng \(O(\deg(u)+\deg(v))\) | \(O(\deg(u))\) | \(\Theta(V+E)\) |
| Danh sách kề liên kết | \(O(1)\) nếu thêm đầu | \(O(\deg(u))\) để tìm; vô hướng \(O(\deg(u)+\deg(v))\) | \(O(\deg(u))\) | \(\Theta(V+E)\), thêm con trỏ |
| Tập kề bằng hash set | \(O(1)\) kỳ vọng | \(O(1)\) kỳ vọng | \(O(1)\) kỳ vọng | \(\Theta(V+E)\), overhead lớn hơn |
| Danh sách cạnh | \(O(1)\) khấu hao | \(O(E)\) | \(O(E)\) | \(\Theta(E)\) |

Các cận trong bảng giả định một thao tác chỉ xử lý cạnh đã biết hai đầu mút. Nếu thao tác cần tìm đỉnh theo tên, kiểm tra tính hợp lệ của đỉnh hoặc duy trì thêm chỉ mục, phải cộng chi phí của những bước đó.

## 8. Ảnh hưởng của đồ thị có hướng và vô hướng

Với đồ thị có hướng, cạnh \(u\to v\) chỉ xuất hiện trong danh sách đi ra của \(u\), hoặc ô ma trận \(A[u][v]\). Thêm, xóa và kiểm tra đều phải giữ đúng thứ tự đầu mút.

Với đồ thị vô hướng:

- Ma trận kề phải cập nhật cả \(A[u][v]\) và \(A[v][u]\).
- Danh sách kề phải thêm hoặc xóa \(v\) ở adj[u] và \(u\) ở adj[v].
- Tập kề phải cập nhật hai tập tương ứng.
- Danh sách cạnh thường lưu một bản ghi cho mỗi cạnh, và khi so khớp phải coi hai thứ tự đầu mút là tương đương.

Việc cập nhật hai đầu mút chỉ nhân số thao tác với hằng số, nên không làm thay đổi bậc tiệm cận. Tuy nhiên, nếu chỉ cập nhật một phía, biểu diễn sẽ mất tính đối xứng và thuật toán duyệt đồ thị có thể cho kết quả sai.

## 9. Cạnh trùng và đồ thị đa cạnh

Cần xác định rõ đồ thị cho phép nhiều cạnh nối cùng một cặp đỉnh hay không.

- **Ma trận boolean:** không phân biệt được nhiều cạnh song song; thêm cạnh lần nữa không làm thay đổi ô.
- **Ma trận đếm:** lưu số cạnh song song trong ô, thêm tăng bộ đếm, xóa giảm bộ đếm; các thao tác vẫn \(O(1)\).
- **Danh sách kề:** có thể lưu lặp một đỉnh nhiều lần. Nếu cần biết số cạnh hoặc xóa đúng một cạnh, phải xác định quy tắc chọn bản ghi.
- **Tập kề:** tự loại bỏ phần tử trùng, nên phù hợp với đồ thị đơn; để biểu diễn đa cạnh phải lưu số lượng hoặc tập định danh cạnh.
- **Danh sách cạnh:** lưu mỗi cạnh thành một bản ghi riêng, tự nhiên biểu diễn được cạnh song song.

Nếu đồ thị có trọng số và cho phép hai cạnh giữa cùng cặp đỉnh với trọng số khác nhau, chỉ lưu một giá trị trong ma trận có thể làm mất thông tin. Có thể dùng ma trận chứa danh sách cạnh hoặc cấu trúc khác phù hợp.

## 10. Chỉ mục phụ có thể thay đổi chi phí

Các bảng chi phí trước giả sử cấu trúc chỉ lưu dữ liệu cơ bản. Có thể thêm chỉ mục để tăng tốc truy vấn:

- Danh sách kề kết hợp bảng băm ánh xạ đỉnh kề sang vị trí trong vector có thể hỗ trợ kiểm tra nhanh và xóa nhanh.
- Danh sách cạnh kết hợp bảng băm ánh xạ cặp đầu mút sang vị trí bản ghi có thể hỗ trợ kiểm tra nhanh.
- Với đồ thị vô hướng, chỉ mục phải ánh xạ cặp không thứ tự hoặc chuẩn hóa \((u,v)\) thành một khóa duy nhất.

Đổi lại, mỗi lần thêm hoặc xóa phải cập nhật cả cấu trúc chính và chỉ mục. Bộ nhớ tăng thêm \(O(E)\), và tính nhất quán giữa hai nơi phải được duy trì. Nếu một thao tác cập nhật cấu trúc chính thành công nhưng cập nhật chỉ mục thất bại, các truy vấn sau có thể trả kết quả sai.

Chỉ mục phụ hữu ích khi tần suất truy vấn cạnh cao và chi phí bộ nhớ bổ sung chấp nhận được. Khi chỉ cần duyệt láng giềng, vector danh sách kề đơn giản thường có lợi hơn.

## 11. Chọn biểu diễn theo mẫu thao tác

Có thể chọn cấu trúc dựa trên những thao tác xuất hiện nhiều nhất:

| Nhu cầu chính | Biểu diễn thường phù hợp | Lý do |
|---|---|---|
| Kiểm tra cạnh rất thường xuyên, đồ thị dày | Ma trận kề | Kiểm tra \(O(1)\), bộ nhớ không quá lãng phí khi \(E=\Theta(V^2)\) |
| Duyệt láng giềng thường xuyên, đồ thị thưa | Danh sách kề bằng vector | Duyệt \(O(\deg(u))\), bộ nhớ \(O(V+E)\) |
| Thêm/xóa/kiểm tra cạnh thường xuyên | Tập kề bằng hash set | Các thao tác kỳ vọng \(O(1)\) |
| Duyệt hoặc sắp xếp toàn bộ cạnh | Danh sách cạnh | Duyệt toàn bộ cạnh \(O(E)\), biểu diễn gọn |
| Cần thứ tự láng giềng ổn định | Danh sách đã sắp xếp hoặc tập có thứ tự | Duyệt theo thứ tự xác định, đổi lại cập nhật chậm hơn |

Đồ thị dày thường có \(E=\Theta(V^2)\), nên ma trận kề có thể phù hợp. Đồ thị thưa có \(E=O(V)\) hoặc \(E\) nhỏ hơn nhiều so với \(V^2\), nên danh sách kề thường tiết kiệm đáng kể bộ nhớ.

Không chỉ nhìn vào một thao tác riêng lẻ. Một chương trình có thể kiểm tra cạnh nhiều lần nhưng cũng duyệt toàn bộ láng giềng, cập nhật cạnh và lưu trọng số. Cần ước lượng tổng chi phí theo tần suất thực tế của từng thao tác.

## 12. Ví dụ so sánh trên một đồ thị thưa

Giả sử đồ thị có \(V=10\,000\) đỉnh và \(E=20\,000\) cạnh có hướng.

- Ma trận kề cần \(V^2=100\,000\,000\) ô. Thêm, xóa và kiểm tra cạnh đều \(O(1)\).
- Danh sách kề lưu \(20\,000\) mục láng giềng, cộng mảng danh sách cho 10.000 đỉnh. Thêm cạnh là \(O(1)\) khấu hao; kiểm tra hoặc xóa trong danh sách của \(u\) có thể cần tối đa \(O(\deg^+(u))\).
- Tập kề lưu khoảng 20.000 phần tử trong các bảng băm. Kiểm tra, thêm và xóa có thời gian \(O(1)\) kỳ vọng, nhưng mỗi phần tử có overhead bộ nhớ.
- Danh sách cạnh lưu 20.000 bản ghi. Thêm cuối là \(O(1)\) khấu hao; kiểm tra hoặc xóa một cạnh không có chỉ mục cần \(O(E)\).

Ví dụ cho thấy cùng một số đỉnh và cạnh nhưng lượng bộ nhớ và chi phí thao tác khác nhau đáng kể. Ma trận kề có thể không phù hợp nếu phần lớn ô trống, trong khi danh sách kề hoặc danh sách cạnh lưu đúng những cạnh đang tồn tại.

## 13. Quy trình phân tích chi phí cập nhật cạnh

Khi gặp một cấu trúc lưu đồ thị, hãy phân tích theo trình tự:

1. **Xác định loại đồ thị.** Có hướng hay vô hướng, đơn hay đa cạnh, có trọng số hay không.
2. **Xác định biểu diễn.** Ma trận kề, danh sách kề, hash set hay danh sách cạnh.
3. **Xác định thao tác chính xác.** Thêm cạnh mới, thêm có chống trùng, xóa cạnh đã biết, xóa nếu tồn tại hay chỉ kiểm tra.
4. **Đếm số vị trí phải cập nhật.** Đồ thị vô hướng thường cần cập nhật hai đầu mút.
5. **Tính chi phí tìm kiếm.** Có truy cập trực tiếp, quét danh sách, tìm trong bảng băm hay quét toàn bộ cạnh.
6. **Tính chi phí thay đổi cấu trúc.** Gồm append, xóa phần tử, dịch chuyển, cấp phát lại và cập nhật chỉ mục.
7. **Nêu loại cận.** Phân biệt worst-case, expected và amortized.
8. **Tính bộ nhớ.** Bao gồm dữ liệu chính, mảng đỉnh, metadata và chỉ mục phụ.
9. **Kiểm tra tính nhất quán.** Với cạnh vô hướng hoặc chỉ mục phụ, bảo đảm mọi bản sao đều được cập nhật.
10. **Đánh giá theo mẫu sử dụng.** Cân nhắc tần suất thêm, xóa, kiểm tra và duyệt láng giềng.

## 14. Bài tập tự luyện

1. Với đồ thị có hướng dùng ma trận kề, hãy nêu số ô phải cập nhật khi thêm hoặc xóa một cạnh.
2. Với đồ thị vô hướng dùng danh sách kề, vì sao xóa cạnh \(\{u,v\}\) có thể cần \(O(\deg(u)+\deg(v))\)?
3. Một đỉnh \(u\) có 500 láng giềng. Hãy giải thích chi phí xấu nhất để kiểm tra cạnh \(u\to v\) trong danh sách kề không có thứ tự.
4. Vì sao append vào vector có thể là \(O(1)\) khấu hao nhưng một lần append riêng lẻ vẫn có thể tốn \(O(\deg(u))\)?
5. Bảng băm cho cận kỳ vọng nào khi kiểm tra cạnh? Trường hợp xấu nhất có thể khác ra sao?
6. Một danh sách cạnh có \(E\) bản ghi. Hãy phân tích chi phí thêm, xóa và kiểm tra khi không có chỉ mục phụ.
7. Đồ thị vô hướng cho phép cạnh song song. Hãy đề xuất cách biểu diễn để phân biệt số lượng cạnh giữa hai đỉnh.
8. Một hệ thống thường xuyên kiểm tra cạnh nhưng ít duyệt láng giềng. Hãy so sánh ma trận kề với danh sách kề dùng hash set.
9. Vì sao danh sách kề cần cập nhật cả hai đầu mút khi thêm cạnh vô hướng?
10. Nếu thêm bảng băm phụ để ánh xạ cặp đỉnh sang vị trí cạnh, những thao tác nào phải cập nhật chỉ mục và bộ nhớ tăng thêm bao nhiêu bậc?

Chi phí thêm, xóa và kiểm tra cạnh phụ thuộc trực tiếp vào cách biểu diễn đồ thị và cách tìm vị trí cạnh cần thay đổi. Ma trận kề cho thao tác trực tiếp \(O(1)\) nhưng tốn \(\Theta(V^2)\) bộ nhớ; danh sách kề tiết kiệm bộ nhớ và duyệt láng giềng hiệu quả nhưng phải tìm trong danh sách; hash set tăng tốc cập nhật và kiểm tra theo kỳ vọng; danh sách cạnh thuận tiện khi xử lý toàn bộ cạnh. Chọn đúng biểu diễn cần dựa trên mật độ đồ thị, tần suất thao tác và yêu cầu về bộ nhớ.
