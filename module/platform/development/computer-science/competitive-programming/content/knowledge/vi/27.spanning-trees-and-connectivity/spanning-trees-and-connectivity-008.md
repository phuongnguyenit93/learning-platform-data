# Xử lý truy vấn kết nối theo ngưỡng bằng sắp xếp offline

Cho một đồ thị có trọng số và nhiều câu hỏi: “Nếu chỉ được dùng các cạnh có trọng số không vượt quá L, hai đỉnh u và v có nối được với nhau không?”. Mỗi ngưỡng tạo một đồ thị con khác nhau. Chạy BFS hoặc DFS lại cho từng câu hỏi là cách trực tiếp, nhưng có thể quá chậm khi cả số đỉnh, số cạnh và số truy vấn đều lớn.

Điểm có thể tái sử dụng nằm ở thứ tự các ngưỡng. Khi L tăng, các cạnh đã được phép vẫn được phép; chỉ có thêm cạnh mới. Nếu biết toàn bộ truy vấn từ đầu, ta có thể sắp chúng theo L, thêm cạnh dần vào DSU và trả lời trên trạng thái đã tích lũy.

Bài học xây dựng cách xử lý đó cho đồ thị **vô hướng tĩnh**, từ mô hình truy vấn, chứng minh bất biến đến cài đặt C++17. Các ví dụ và dữ liệu dưới đây được đặt riêng để minh họa.

## 1. Xác định chính xác câu hỏi về đường đi

Gọi G = (V, E) có n đỉnh, m cạnh. Mỗi cạnh e có trọng số w(e). Với một ngưỡng L, định nghĩa:

~~~text
E_<=L = { e thuộc E | w(e) <= L }
G_<=L = (V, E_<=L)
~~~

Một truy vấn (u, v, L) hỏi liệu u và v có cùng thành phần liên thông trong G_<=L hay không.

Tương đương, có tồn tại đường đi từ u đến v sao cho **mọi cạnh trên đường** đều có trọng số không quá L hay không.

### 1.1. Giới hạn từng cạnh khác giới hạn tổng đường đi

Giả sử chỉ có:

~~~text
1–2: 4
2–3: 4
~~~

Với L = 5:

- Có đường 1 → 2 → 3 mà mỗi cạnh đều không quá 5.
- Tổng trọng số đường đó bằng 8, lớn hơn 5.

Truy vấn giới hạn **từng cạnh** trả lời YES. Truy vấn “có đường đi tổng không quá 5” trả lời NO.

DSU theo ngưỡng trả lời câu thứ nhất. Nó không lưu khoảng cách và không giải bài đường đi ngắn nhất theo tổng trọng số.

Một câu chuyện thực tế có thể diễn tả ngưỡng bằng chi phí tối đa của một tuyến, ngày tuyến bắt đầu sử dụng được, độ cao nước cho phép đi qua hoặc mức tin cậy tối thiểu. Trước khi chọn hướng sắp xếp, phải viết lại điều kiện trên **một cạnh** bằng dấu so sánh cụ thể.

### 1.2. Các dạng truy vấn trên cùng trạng thái

Khi đã có phân hoạch liên thông của G_<=L, DSU có thể trả lời:

| Dạng câu hỏi | Thông tin cần duy trì |
|---|---|
| u có nối được với v không? | Đại diện của hai đỉnh |
| Có bao nhiêu đỉnh nối được với u, tính cả u? | Kích thước thành phần của u |
| Có bao nhiêu đỉnh khác nối được với u? | Kích thước thành phần trừ 1 |
| Toàn bộ đồ thị có bao nhiêu thành phần? | Biến đếm thành phần |
| Có bao nhiêu cặp đỉnh phân biệt cùng thành phần? | Tổng số cặp trong các thành phần |

Các truy vấn có thể dùng cùng một lần quét nếu cùng điều kiện kích hoạt cạnh. Không cần duyệt lại đồ thị chỉ để đếm kích thước của thành phần đã được DSU duy trì.

DSU cơ bản không cho biết đường đi cụ thể, số chặng, tổng trọng số đường đi hay số đường đi khác nhau.

## 2. Vì sao xét từng truy vấn độc lập có thể quá chậm?

Cách trực tiếp cho truy vấn (u, v, L):

1. Bắt đầu BFS hoặc DFS từ u.
2. Khi gặp cạnh, chỉ đi qua nếu trọng số thỏa ngưỡng.
3. Trả lời theo việc có đến được v hay không.

Mỗi truy vấn có thể mất O(n + m), nên q truy vấn có thể mất O(q(n + m)). Nếu cả ba đại lượng đều cỡ hàng trăm nghìn, cách làm này không phù hợp.

Có thể xây một DSU mới cho từng ngưỡng, ghép mọi cạnh đủ điều kiện rồi trả lời. Nhưng nó vẫn phải khởi tạo lại và quét lại nhiều cạnh cho từng truy vấn, nên chưa tận dụng được sự lặp lại giữa các ngưỡng.

Ví dụ ngưỡng lần lượt là:

~~~text
10, 3, 8, 3, 15
~~~

Nếu xử lý đúng thứ tự này bằng một DSU, sau khi đã thêm cạnh đến 10 thì không thể quay về trạng thái ngưỡng 3 chỉ bằng thao tác unite. DSU thông thường hỗ trợ ghép thành phần, không hỗ trợ tách thành phần tùy ý.

Nếu đổi thứ tự xử lý thành:

~~~text
3, 3, 8, 10, 15
~~~

ta chỉ cần thêm cạnh. Không có bước nào phải xóa cạnh đã thêm.

## 3. Khi nào được sắp xếp truy vấn offline?

“Offline” ở đây có nghĩa là biết dữ liệu của toàn bộ truy vấn trước khi trả lời, được phép tính chúng theo một thứ tự khác rồi xuất lại theo thứ tự yêu cầu.

Ba điều kiện thường cần:

- Đồ thị dùng để trả lời là tĩnh trong toàn bộ tập truy vấn.
- Mỗi truy vấn đã xác định đầy đủ, không cần biết đáp án trước đó để giải mã.
- Đề chỉ yêu cầu kết quả cuối cùng đúng thứ tự, không yêu cầu trao đổi tương tác từng câu.

Một truy vấn có thể phụ thuộc đỉnh và ngưỡng khác nhau, nhưng vẫn xử lý offline được nếu các giá trị đó đều biết trước.

### 3.1. Thứ tự tính và thứ tự xuất khác nhau

Đọc truy vấn thứ i, gắn cho nó ID = i. Sau khi sắp xếp và trả lời, ghi kết quả vào:

~~~text
answer[ID gốc] = kết quả
~~~

Cuối cùng in answer[0], answer[1], ..., answer[q − 1].

Việc sắp xếp là lựa chọn của thuật toán, không phải thay đổi ý nghĩa của các dòng đầu vào.

### 3.2. Những tình huống chưa thể sắp xếp trực tiếp

Nếu truy vấn sau có tham số được XOR với đáp án trước, ta chưa biết truy vấn thật trước khi trả lời câu trước. Không thể lấy các số mã hóa đó làm ngưỡng thật rồi sắp xếp.

Nếu có thao tác thêm hoặc xóa cạnh xen kẽ với truy vấn, đồ thị tại mỗi thời điểm khác nhau. Chỉ sắp theo trọng số có thể trộn lẫn các trạng thái thời gian.

Những bài đó có thể cần kỹ thuật khác, nhưng không nằm trong mô hình quét ngưỡng đơn giản đang xét.

## 4. Tính đơn điệu tạo ra một lần quét

Với L1 <= L2:

~~~text
E_<=L1 là tập con của E_<=L2
~~~

Do đó một đường đi hợp lệ tại L1 vẫn hợp lệ tại L2. Khi tăng ngưỡng:

- Một cặp chưa nối được có thể trở thành nối được.
- Một cặp đã nối được không trở lại trạng thái mất kết nối.
- Kích thước thành phần chứa một đỉnh không giảm.
- Tổng số thành phần không tăng.

Đây là tính đơn điệu của tập cạnh và phân hoạch liên thông.

### 4.1. Hướng quét cho điều kiện không vượt quá ngưỡng

Đối với w <= L:

1. Sắp cạnh theo w tăng dần.
2. Sắp truy vấn theo L tăng dần.
3. Giữ con trỏ p tới cạnh chưa xử lý đầu tiên.
4. Trước khi trả lời ngưỡng L, ghép mọi cạnh tiếp theo có w <= L.
5. Trả lời bằng DSU.

Mã giả:

~~~text
sắp edges theo trọng số tăng dần
sắp queries theo ngưỡng tăng dần
DSU ban đầu có n thành phần một đỉnh
p = 0

với mỗi truy vấn query theo thứ tự đã sắp:
    trong khi p < m và edges[p].w <= query.L:
        unite(edges[p].u, edges[p].v)
        p tăng 1

    answer[query.id] = same(query.u, query.v)
~~~

Con trỏ p không quay lại đầu. Mỗi cạnh được xét để kích hoạt nhiều nhất một lần trong toàn bộ quá trình.

### 4.2. DSU duy trì điều gì?

DSU, còn gọi là Union-Find, có các thao tác chính:

- find(u): trả một đại diện của thành phần chứa u.
- unite(u, v): ghép hai thành phần nếu chúng khác nhau.
- same(u, v): kiểm tra hai đại diện có bằng nhau không.

Nén đường đi và ghép theo kích thước giúp chuỗi thao tác có chi phí khấu hao rất nhỏ, thường ký hiệu O(alpha(n)) mỗi thao tác. Có thể đọc cách cài đặt tại [CP-Algorithms — Disjoint Set Union](https://cp-algorithms.com/data_structures/disjoint_set_union.html).

DSU không cần giữ mọi cạnh thành công như một danh sách kề. Đối với câu hỏi liên thông, chỉ cần giữ quan hệ các đỉnh đang thuộc cùng nhóm.

### 4.3. Không cần đồ thị ban đầu là cây

Kỹ thuật này áp dụng cho đồ thị vô hướng tổng quát. Cạnh chu trình, cạnh song song và cạnh tự nối đều có thể xuất hiện.

Một cạnh đủ điều kiện nhưng có hai đầu đã cùng thành phần không làm thay đổi phân hoạch. unite trả false và DSU giữ nguyên.

Không vì có chu trình mà thuật toán phải dùng thêm một kỹ thuật tìm chu trình. DSU đã xử lý đúng tác dụng của cạnh đối với liên thông.

## 5. Ví dụ xuyên suốt có ngưỡng bằng trọng số và đỉnh cô lập

Có bảy đỉnh với các cạnh:

| ID cạnh | Hai đầu | Trọng số |
|---:|---|---:|
| 1 | 1–2 | 4 |
| 2 | 2–3 | 7 |
| 3 | 1–3 | 5 |
| 4 | 3–4 | 7 |
| 5 | 4–5 | 2 |
| 6 | 5–6 | 9 |
| 7 | 2–2 | −1 |

Đỉnh 7 cô lập. Cạnh 2–2 chỉ là cạnh tự nối.

Tất cả truy vấn trong ví dụ dùng điều kiện **w <= L**.

### 5.1. Danh sách truy vấn theo thứ tự đầu vào

Để thấy nhiều câu hỏi dùng chung một trạng thái, xét ba loại:

- CONNECT(u, v, L): có kết nối không?
- SIZE(u, L): kích thước thành phần chứa u, tính cả u.
- COUNT(L): số thành phần của toàn đồ thị.

| ID truy vấn | Câu hỏi | Đáp án dự kiến |
|---:|---|---|
| 0 | CONNECT(1, 5, 7) | YES |
| 1 | CONNECT(1, 3, 4) | NO |
| 2 | SIZE(4, 2) | 2 |
| 3 | CONNECT(1, 3, 5) | YES |
| 4 | COUNT(7) | 3 |
| 5 | SIZE(7, 100) | 1 |
| 6 | CONNECT(6, 1, 8) | NO |
| 7 | CONNECT(6, 1, 9) | YES |

Đáp án cuối cùng phải được in theo ID từ 0 đến 7, dù thuật toán tính ngưỡng 2 trước ngưỡng 7.

### 5.2. Sắp cạnh để quét

Thứ tự trọng số tăng dần là:

~~~text
ID 7: -1
ID 5:  2
ID 1:  4
ID 3:  5
ID 2:  7
ID 4:  7
ID 6:  9
~~~

Khi có hai cạnh trọng số 7, chúng đều phải được ghép trước khi trả lời bất kỳ truy vấn nào ngưỡng 7.

Thứ tự riêng giữa hai cạnh này không ảnh hưởng đáp án sau khi đã thêm đủ nhóm.

### 5.3. Trạng thái ở từng ngưỡng cần trả lời

| Ngưỡng L | Thành phần liên thông sau khi thêm đủ cạnh |
|---:|---|
| 2 | {1}, {2}, {3}, {4,5}, {6}, {7} |
| 4 | {1,2}, {3}, {4,5}, {6}, {7} |
| 5 | {1,2,3}, {4,5}, {6}, {7} |
| 7 | {1,2,3,4,5}, {6}, {7} |
| 8 | {1,2,3,4,5}, {6}, {7} |
| 9 | {1,2,3,4,5,6}, {7} |
| 100 | {1,2,3,4,5,6}, {7} |

Cạnh tự nối −1 đã được xử lý trước ngưỡng 2 nhưng không giảm số thành phần.

Không có cạnh có trọng số trong khoảng (7, 8], nên trạng thái ngưỡng 8 giống ngưỡng 7.

### 5.4. Lần vết các truy vấn sau khi sắp

| Thứ tự tính | ID gốc | Ngưỡng | Thao tác đọc đáp án |
|---:|---:|---:|---|
| 1 | 2 | 2 | SIZE(4) = 2 |
| 2 | 1 | 4 | 1 và 3 khác đại diện |
| 3 | 3 | 5 | 1 và 3 cùng đại diện |
| 4 | 0 | 7 | 1 và 5 cùng đại diện |
| 5 | 4 | 7 | DSU đang có 3 thành phần |
| 6 | 6 | 8 | 6 chưa vào thành phần của 1 |
| 7 | 7 | 9 | 6 đã nối vào thành phần của 1 |
| 8 | 5 | 100 | Đỉnh 7 vẫn có kích thước 1 |

Hai truy vấn ngưỡng 7 dùng đúng cùng phân hoạch. Không cần tạo lại DSU hay ghép thêm cạnh giữa chúng.

## 6. Chứng minh đúng bằng bất biến tại truy vấn

Xét trường hợp w <= L, cạnh và truy vấn đều sắp tăng dần.

Bất biến cần chứng minh:

> Ngay trước khi trả lời một truy vấn ngưỡng L, phân hoạch DSU trùng với các thành phần liên thông của G_<=L.

### 6.1. Mọi cạnh hợp lệ đã được xử lý

Các cạnh sắp theo trọng số tăng dần. Vòng while tiếp tục chừng nào cạnh đầu tiên chưa xử lý có trọng số <= L.

Khi vòng lặp dừng:

- Hoặc đã hết cạnh.
- Hoặc cạnh chưa xử lý đầu tiên có trọng số > L, nên mọi cạnh sau nó cũng > L.

Vậy không còn cạnh hợp lệ nào chưa xử lý.

### 6.2. Không có cạnh không hợp lệ nào bị thêm

Con trỏ chỉ tiến qua cạnh thỏa w <= L tại thời điểm xử lý.

Ngưỡng truy vấn không giảm, nên một cạnh đã hợp lệ ở truy vấn trước vẫn hợp lệ tại truy vấn hiện tại. Không có cạnh đã thêm nào cần bị xóa.

Vì thế các cạnh đã xử lý đúng bằng tập E_<=L.

### 6.3. DSU biểu diễn đúng liên thông của tập cạnh đã xử lý

Ban đầu chưa có cạnh: mỗi đỉnh là một thành phần, đúng với DSU ban đầu.

Khi thêm cạnh u–v:

- Nếu hai đầu ở hai thành phần khác nhau, cạnh tạo kết nối giữa chúng và unite ghép đúng hai nhóm.
- Nếu hai đầu đã cùng thành phần, cạnh không thay đổi khả năng kết nối và DSU cũng không đổi.

Bằng quy nạp, DSU luôn trùng phân hoạch liên thông của tập cạnh đã xử lý.

Kết hợp ba phần, bất biến tại truy vấn đúng. Vì u và v có đường đi khi và chỉ khi cùng thành phần, thao tác so sánh đại diện trả đúng đáp án.

Kích thước thành phần và biến đếm thành phần cũng đúng nếu được cập nhật đúng trong mỗi lần ghép thành công.

## 7. Bốn loại bất đẳng thức và hướng sắp xếp

Không suy hướng sắp xếp từ chữ “ngưỡng” một cách chung chung. Viết điều kiện rồi chọn hướng khiến tập cạnh chỉ tăng.

| Điều kiện cạnh được phép | Sắp cạnh | Sắp ngưỡng truy vấn | Điều kiện thêm cạnh |
|---|---|---|---|
| w <= L | Tăng dần | Tăng dần | w <= L |
| w < L | Tăng dần | Tăng dần | w < L |
| w >= K | Giảm dần | Giảm dần | w >= K |
| w > K | Giảm dần | Giảm dần | w > K |

Với điều kiện tối thiểu w >= K, bắt đầu từ K lớn rồi giảm K. Khi ngưỡng giảm, các cạnh đủ lớn trước đây vẫn đủ lớn, và có thêm cạnh nhỏ hơn được phép.

Cách sắp giảm và duy trì kích thước thành phần được dùng trong [phân tích chính thức bài MooTube của USACO](https://usaco.org/current/data/sol_mootube_gold_jan18.html).

### 7.1. Ý nghĩa của trọng số quyết định chiều

Nếu trọng số là “chi phí không được vượt quá”, ngưỡng thường có dạng <=.

Nếu trọng số là “độ tin cậy phải đạt ít nhất”, ngưỡng thường có dạng >=.

Nếu trọng số là “bề rộng đủ cho xe rộng K”, các cạnh có bề rộng >= K mới hợp lệ.

Không đổi tất cả thành điều kiện <= chỉ để giữ nguyên mẫu code. Việc đổi dấu hoặc đổi trọng số phải bảo toàn nghĩa và không gây tràn số.

### 7.2. Không cần biến đổi L thành L − 1

Với số nguyên, đôi khi người viết đổi w < L thành w <= L − 1. Điều này có thể đúng về toán học trên miền không bị chặn, nhưng trừ 1 ở giá trị nhỏ nhất của kiểu số có thể tràn.

So sánh trực tiếp w < L rõ ràng hơn, giữ đúng nghĩa và tránh phép biến đổi không cần thiết.

Tương tự, không cần đổi w > K thành w >= K + 1.

Với số thực, phép cộng hoặc trừ 1 lại càng không biểu diễn điều kiện nghiêm ngặt. Hãy giữ dấu so sánh đúng theo đề.

## 8. Các cạnh bằng ngưỡng phải được xử lý ở phía nào?

Sai một dấu so sánh thường chỉ lộ ở ca có w đúng bằng ngưỡng truy vấn.

Xét đồ thị hai đỉnh với một cạnh trọng số 5:

| Câu hỏi | Kết quả |
|---|---|
| Có đường dùng mọi cạnh w <= 5? | YES |
| Có đường dùng mọi cạnh w < 5? | NO |
| Có đường dùng mọi cạnh w >= 5? | YES |
| Có đường dùng mọi cạnh w > 5? | NO |

Cần đưa ca kiểu này vào kiểm thử, thay vì chỉ dùng ngưỡng nằm giữa các trọng số.

### 8.1. Vòng while xử lý đúng cả nhóm

Trong cách dùng hai mảng cạnh và truy vấn, với điều kiện <=:

~~~cpp
while (p < edges.size() && edges[p].w <= query.limit) {
    dsu.unite(edges[p].u, edges[p].v);
    ++p;
}
~~~

Nếu nhiều cạnh cùng trọng số bằng limit, vòng while thêm hết chúng trước khi trả lời.

Không thay while bằng if. Một ngưỡng có thể cần thêm rất nhiều cạnh, không chỉ cạnh đầu tiên.

Không dừng nhóm ngay khi u và v của một truy vấn đã nối được nếu điều đó làm bỏ dở trạng thái cần cho SIZE, COUNT hoặc truy vấn khác cùng ngưỡng. Cách đơn giản và dễ chứng minh là luôn thêm đủ mọi cạnh hợp lệ trước khi trả lời.

### 8.2. Nếu trộn cạnh và truy vấn thành một danh sách sự kiện

Có thể tạo hai loại sự kiện: thêm cạnh và trả lời truy vấn. Khi giá trị trọng số bằng ngưỡng, thứ tự loại sự kiện phải phản ánh dấu so sánh:

| Chiều quét | Điều kiện | Thứ tự khi cùng giá trị |
|---|---|---|
| Tăng | w <= L | Thêm cạnh trước, trả lời sau |
| Tăng | w < L | Trả lời trước, thêm cạnh sau |
| Giảm | w >= K | Thêm cạnh trước, trả lời sau |
| Giảm | w > K | Trả lời trước, thêm cạnh sau |

Chỉ sắp theo giá trị rồi để thứ tự hai loại sự kiện không xác định là chưa đủ.

Cách dùng con trỏ trên hai mảng riêng thường làm điều kiện rõ hơn, vì dấu so sánh nằm ngay trong vòng while.

### 8.3. Nhiều truy vấn cùng ngưỡng

Nếu chúng cùng dùng điều kiện <=, mọi truy vấn ngưỡng L phải nhìn thấy cùng G_<=L. Thứ tự giữa chúng không ảnh hưởng đáp án.

Nếu một truy vấn dùng < L còn truy vấn khác dùng <= L, chúng cần hai trạng thái khác nhau:

~~~text
trả lời mọi truy vấn < L
thêm mọi cạnh có trọng số đúng L
trả lời mọi truy vấn <= L
~~~

Không thể xem chúng là cùng một nhóm chỉ vì số L giống nhau.

Nếu xử lý hai loại này trong một danh sách truy vấn tăng dần, phải đặt truy vấn nghiêm ngặt trước truy vấn không nghiêm ngặt khi cùng ngưỡng. Cách thiết kế theo ba nhóm sự kiện trên giúp tránh đưa cạnh bằng L vào quá sớm.

Một hướng triển khai khác là tách thành hai lần quét độc lập. Điều đó tăng một hằng số thời gian nhưng có thể đơn giản hơn nếu đề không quá chặt.

## 9. Cài đặt đầy đủ cho ba loại truy vấn không vượt quá ngưỡng

Chương trình sau xử lý đồ thị tĩnh vô hướng, dùng điều kiện **w <= L** cho mọi truy vấn.

### 9.1. Định dạng đầu vào

Dòng đầu:

~~~text
n m q
~~~

Sau đó có m dòng cạnh:

~~~text
u v w
~~~

Cuối cùng có q truy vấn thuộc một trong ba loại:

~~~text
1 u v L    -> u và v có kết nối trong G_<=L không?
2 u L      -> kích thước thành phần của u trong G_<=L, tính cả u
3 L        -> số thành phần liên thông của G_<=L
~~~

Giới hạn minh họa:

- 1 <= n <= 200000.
- 0 <= m <= 400000.
- 0 <= q <= 400000.
- Đỉnh đánh số 1 đến n.
- Trọng số và ngưỡng là số nguyên trong khoảng từ −10^18 đến 10^18.
- Có thể có cạnh song song, cạnh tự nối và nhiều thành phần.
- Các truy vấn đã biết đầy đủ ngay từ đầu.

Với loại 1, in YES hoặc NO. Với loại 2 và 3, in số nguyên tương ứng. Mỗi truy vấn một dòng, đúng thứ tự đầu vào.

### 9.2. Mã nguồn C++17

~~~cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <string>
#include <vector>

using namespace std;

class DSU {
private:
    vector<int> parent;
    vector<int> size_;
    int components_;

public:
    explicit DSU(int n)
        : parent(n), size_(n, 1), components_(n) {
        iota(parent.begin(), parent.end(), 0);
    }

    int find(int x) {
        if (parent[x] == x) {
            return x;
        }
        return parent[x] = find(parent[x]);
    }

    bool unite(int a, int b) {
        a = find(a);
        b = find(b);

        if (a == b) {
            return false;
        }

        if (size_[a] < size_[b]) {
            swap(a, b);
        }

        parent[b] = a;
        size_[a] += size_[b];
        --components_;
        return true;
    }

    bool same(int a, int b) {
        return find(a) == find(b);
    }

    int componentSize(int x) {
        return size_[find(x)];
    }

    int componentCount() const {
        return components_;
    }
};

struct Edge {
    int u;
    int v;
    long long w;
};

struct Query {
    int type;
    int u;
    int v;
    long long limit;
    int id;
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    if (!(cin >> n >> m >> q)) {
        return 0;
    }

    vector<Edge> edges;
    edges.reserve(m);

    for (int i = 0; i < m; ++i) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        --u;
        --v;
        edges.push_back({u, v, w});
    }

    vector<Query> queries;
    queries.reserve(q);

    for (int id = 0; id < q; ++id) {
        int type;
        cin >> type;

        int u = -1;
        int v = -1;
        long long limit;

        if (type == 1) {
            cin >> u >> v >> limit;
            --u;
            --v;
        } else if (type == 2) {
            cin >> u >> limit;
            --u;
        } else {
            cin >> limit;
        }

        queries.push_back({type, u, v, limit, id});
    }

    sort(edges.begin(), edges.end(),
         [](const Edge& a, const Edge& b) {
             return a.w < b.w;
         });

    sort(queries.begin(), queries.end(),
         [](const Query& a, const Query& b) {
             if (a.limit != b.limit) {
                 return a.limit < b.limit;
             }
             return a.id < b.id;
         });

    DSU dsu(n);
    vector<string> answer(q);
    size_t p = 0;

    for (const Query& query : queries) {
        while (p < edges.size() &&
               edges[p].w <= query.limit) {
            dsu.unite(edges[p].u, edges[p].v);
            ++p;
        }

        if (query.type == 1) {
            answer[query.id] =
                dsu.same(query.u, query.v) ? "YES" : "NO";
        } else if (query.type == 2) {
            answer[query.id] =
                to_string(dsu.componentSize(query.u));
        } else {
            answer[query.id] =
                to_string(dsu.componentCount());
        }
    }

    for (const string& value : answer) {
        cout << value << '\n';
    }

    return 0;
}
~~~

Các loại truy vấn được giả định thuộc đúng tập {1,2,3}, như hợp đồng đầu vào. Với một đề cụ thể chỉ có truy vấn cặp đỉnh, có thể bỏ hai loại còn lại và lưu đáp án boolean hoặc số nguyên để gọn hơn.

### 9.3. Đầu vào của ví dụ xuyên suốt

~~~text
7 7 8
1 2 4
2 3 7
1 3 5
3 4 7
4 5 2
5 6 9
2 2 -1
1 1 5 7
1 1 3 4
2 4 2
1 1 3 5
3 7
2 7 100
1 6 1 8
1 6 1 9
~~~

Đầu ra dự kiến:

~~~text
YES
NO
2
YES
3
1
NO
YES
~~~

Các dòng theo thứ tự truy vấn đầu vào, không theo ngưỡng tăng dần.

### 9.4. Những chi tiết cài đặt gắn với bất biến

**Đủ n phần tử trong DSU.** Mọi đỉnh đã khai báo tồn tại ở mọi ngưỡng, kể cả đỉnh không có cạnh.

**Con trỏ p khai báo ngoài vòng truy vấn.** Nó giữ tiến độ quét chung. Đặt p = 0 bên trong vòng lặp làm quét lại cạnh và mất lợi ích chính của thuật toán.

**Điều kiện p < edges.size() đặt trước truy cập edges[p].** Toán tử && đánh giá ngắn mạch, nên khi hết cạnh sẽ không đọc ngoài mảng.

**Chuyển nhãn 1..n về 0..n−1.** Cạnh và truy vấn phải dùng cùng hệ chỉ số. Không chỉ chuyển nhãn ở một trong hai phía.

**size_ chỉ có ý nghĩa đầy đủ tại đại diện.** Đọc size_[find(u)], không đọc trực tiếp size_[u] khi u có thể không còn là gốc.

**Số thành phần chỉ giảm khi ghép thành công.** Cạnh tự nối, cạnh song song dư thừa hoặc cạnh khép chu trình không giảm biến đếm.

**answer ghi theo query.id.** Vị trí hiện tại của truy vấn sau sort không phải thứ tự đầu vào.

**Không cộng trọng số cạnh.** Câu hỏi là kết nối theo bộ lọc, không hỏi chi phí cây. Có thể có trọng số âm mà không gặp vấn đề tổng chi phí.

### 9.5. Vì sao code không cần nhóm riêng các cạnh bằng trọng số?

Đối với truy vấn <= L, chỉ cần DSU ở trạng thái sau khi thêm **hết** các cạnh trọng số <= L. Vòng while đã làm điều đó.

Không có truy vấn được trả lời giữa hai cạnh bằng ngưỡng khi cạnh thứ hai còn đủ điều kiện. Vì vậy thứ tự nội bộ của cạnh bằng nhau không ảnh hưởng.

Nếu đang phân tích cạnh nào thuộc mọi MST, lại cần nhìn trạng thái trước cả nhóm để tránh nhầm các lựa chọn đồng trọng số. Đó là một câu hỏi khác; không đưa thêm pha phân tích nhóm vào đây nếu chỉ cần phân hoạch sau ngưỡng.

## 10. Phân tích thời gian và bộ nhớ

Sắp m cạnh mất O(m log m), sắp q truy vấn mất O(q log q).

Trong toàn bộ vòng quét:

- Con trỏ p tăng không quá m lần.
- Có không quá m lần unite.
- Có O(q) thao tác đọc thông tin DSU.
- Mỗi đáp án được lưu và xuất một lần.

Với DSU nén đường đi và ghép theo kích thước, có thể viết đầy đủ:

~~~text
Thời gian:
O(n + m log(m + 1) + q log(q + 1) + (m + q) alpha(n))

Bộ nhớ:
O(n + m + q)
~~~

Dạng log(m + 1) và log(q + 1) giúp biểu thức áp dụng gọn cho trường hợp m hoặc q bằng 0. Khởi tạo DSU vẫn mất O(n), ngay cả khi không có cạnh.

### 10.1. Vòng while lồng trong vòng for không có nghĩa O(mq)

Một cạnh chỉ được p vượt qua một lần. Các lần while chạy ở từng truy vấn chia nhau cùng một danh sách cạnh, thay vì mỗi truy vấn quét lại toàn bộ.

Ví dụ truy vấn đầu thêm 100 cạnh, truy vấn sau thêm 0, truy vấn tiếp thêm 20: tổng số lần thêm là 120, không phải số truy vấn nhân 120.

Đây là phân tích theo tổng số lần con trỏ tiến, thường gặp trong các thuật toán quét.

### 10.2. Không cần danh sách kề

DSU chỉ cần danh sách cạnh để sắp xếp và ghép. Nếu chỉ trả lời các loại truy vấn trong chương trình, không cần lưu thêm đồ thị hai chiều trong danh sách kề.

Một lời giải tham chiếu BFS để kiểm thử có thể cần danh sách kề, nhưng không bắt buộc đưa cấu trúc đó vào lời giải chính.

### 10.3. Không cần nén giá trị trọng số

Trọng số và ngưỡng có thể rất lớn, âm hoặc thưa. Thuật toán chỉ cần so sánh và sắp xếp, không dùng trọng số làm chỉ số mảng.

Vì vậy không cần tạo mảng kích thước bằng giá trị ngưỡng lớn nhất. Nén tọa độ chỉ hữu ích nếu một kỹ thuật khác của bài cần chỉ số rời rạc.

Nhãn đỉnh có thể cần nén nếu là tên hoặc số rất lớn, nhưng phải bao gồm đủ các đỉnh mà đề định nghĩa. Đây là vấn đề khác với nén trọng số.

### 10.4. Bộ so sánh và tràn số

Dùng a.w < b.w, không trả về a.w − b.w làm kết quả so sánh. Với các giá trị gần biên, phép trừ có thể tràn dù mỗi trọng số riêng lẻ hợp lệ.

Tương tự, so sánh ngưỡng trực tiếp thay vì trừ ngưỡng. Trong mã, long long đủ cho miền giá trị minh họa từ −10^18 đến 10^18 và không có phép cộng trọng số.

Không dùng <= làm bộ so sánh sort. Với hai giá trị bằng nhau, quan hệ so sánh chặt phải trả false theo cả hai chiều.

## 11. Biến thể ngưỡng tối thiểu: chỉ dùng cạnh đủ lớn

Giả sử truy vấn (u, v, K) yêu cầu một đường đi mà mọi cạnh có trọng số **ít nhất K**.

Định nghĩa:

~~~text
G_>=K chứa tất cả đỉnh và các cạnh có w >= K
~~~

Với K giảm, đồ thị chỉ có thêm cạnh. Vì vậy:

- Sắp cạnh giảm dần theo w.
- Sắp truy vấn giảm dần theo K.
- Trước khi trả lời, ghép mọi cạnh còn lại thỏa w >= K.

Phần quét:

~~~cpp
sort(edges.begin(), edges.end(),
     [](const Edge& a, const Edge& b) {
         return a.w > b.w;
     });

sort(queries.begin(), queries.end(),
     [](const Query& a, const Query& b) {
         if (a.limit != b.limit) {
             return a.limit > b.limit;
         }
         return a.id < b.id;
     });

DSU dsu(n);
size_t p = 0;

for (const Query& query : queries) {
    while (p < edges.size() &&
           edges[p].w >= query.limit) {
        dsu.unite(edges[p].u, edges[p].v);
        ++p;
    }

    // Read the answer from this DSU state.
}
~~~

Đây là đoạn thay thế cho cách sắp và quét trong chương trình trước, không phải bước chạy tiếp trên DSU đã chứa mọi cạnh của lần quét tăng.

Nếu cần trả lời cả nhóm truy vấn <= và nhóm >= trên cùng đồ thị, có thể tách thành hai lần quét với hai DSU được khởi tạo độc lập.

### 11.1. Ví dụ chất lượng tối thiểu

Có các cạnh:

~~~text
1–2: 9
2–3: 6
1–3: 4
3–4: 8
~~~

Diễn giải trọng số là chất lượng tuyến, tuyến chỉ được dùng nếu chất lượng >= K.

| K | Thành phần liên thông |
|---:|---|
| 10 | {1}, {2}, {3}, {4} |
| 9 | {1,2}, {3}, {4} |
| 8 | {1,2}, {3,4} |
| 6 | {1,2,3,4} |
| 4 | {1,2,3,4} |

Từ 1 đến 4 ở ngưỡng 7 chưa được, vì tuyến 2–3 có chất lượng 6 chưa hợp lệ. Ở ngưỡng 6 thì được qua 1 → 2 → 3 → 4.

Tuyến trực tiếp 1–3 chất lượng 4 không phải lựa chọn tốt nhất cho yêu cầu chất lượng tối thiểu. DSU xét khả năng tồn tại một đường bất kỳ, không ưu tiên cạnh trực tiếp.

### 11.2. Kích thước thành phần và việc loại chính đỉnh hỏi

Nếu câu hỏi là “có bao nhiêu đỉnh khác có thể đến được từ u?”, đáp án là:

~~~text
componentSize(u) - 1
~~~

Nếu hỏi “thành phần chứa u có bao nhiêu đỉnh?”, không trừ 1.

Một đỉnh cô lập vì thế trả 0 cho câu hỏi đỉnh khác, nhưng trả 1 cho câu hỏi kích thước thành phần. Hãy đặt tên biến theo đúng đại lượng để tránh nhầm.

## 12. Mở rộng thống kê khi ghép thành phần

Đôi khi truy vấn hỏi nhiều hơn một cặp đỉnh nhưng vẫn chỉ phụ thuộc vào phân hoạch.

### 12.1. Đếm số cặp đỉnh cùng thành phần

Một thành phần k đỉnh có k(k − 1)/2 cặp đỉnh phân biệt không xét thứ tự.

Khi ghép hai thành phần kích thước a và b:

~~~text
số cặp tăng thêm
= (a+b)(a+b-1)/2 - a(a-1)/2 - b(b-1)/2
= a*b
~~~

Ta có thể duy trì một biến long long connectedPairs, ban đầu bằng 0. Mỗi lần ghép thành công, đọc kích thước hai gốc trước khi ghép rồi cộng 1LL * a * b.

Nếu hai đầu đã cùng thành phần, số cặp không tăng.

Với n = 200000, số cặp có thể bằng 19999900000, vượt int 32 bit. Phải mở rộng kiểu **trước phép nhân**.

### 12.2. Tổng thuộc tính đỉnh trong thành phần

Nếu mỗi đỉnh có giá trị cố định value[u], có thể lưu tổng thành phần tại gốc. Khi ghép hai gốc, cộng hai tổng.

Truy vấn “tổng giá trị của các đỉnh nối được với u tại ngưỡng L” đọc tổng ở find(u).

Tương tự có thể lưu số đỉnh mang một thuộc tính, giá trị nhỏ nhất hoặc lớn nhất nếu phép ghép phù hợp.

Giá trị đại diện DSU không cần là đỉnh nhỏ nhất, đỉnh có giá trị lớn nhất hay một đỉnh có ý nghĩa trong đề. Nếu cần thông tin như vậy, lưu nó thành dữ liệu riêng của thành phần.

### 12.3. Cẩn thận với thống kê về cạnh

Đối với liên thông, cạnh có hai đầu đã cùng thành phần không đổi trạng thái. Nhưng nếu truy vấn hỏi số cạnh hợp lệ trong thành phần, cạnh đó vẫn có thể phải được đếm.

Ví dụ tam giác có ba cạnh hợp lệ. DSU chỉ cần hai lần ghép để nối ba đỉnh, nhưng số cạnh là 3.

Do đó không suy “unite thất bại thì bỏ qua mọi thông tin của cạnh” cho mọi bài mở rộng. Phần cập nhật phải phản ánh đại lượng cần thống kê, đặc biệt với cạnh tự nối và cạnh song song.

## 13. Liên hệ với Kruskal và cây khung

Kruskal cũng sắp cạnh theo trọng số tăng dần rồi ghép các thành phần. Tuy nhiên, mục tiêu của hai bài toán khác nhau:

| Bài toán | Cần giữ thông tin gì? |
|---|---|
| Tìm MST hoặc MSF | Những cạnh được nhận và tổng trọng số của chúng |
| Truy vấn liên thông theo ngưỡng | Phân hoạch sau khi thêm đủ cạnh thỏa ngưỡng |
| Truy vấn kích thước theo ngưỡng | Phân hoạch và kích thước tại gốc |
| Truy vấn số thành phần theo ngưỡng | Phân hoạch và biến đếm thành phần |

Trong truy vấn offline cơ bản, không cần xây hoặc xuất một cây khung trước. Quét trực tiếp cạnh đủ để tạo phân hoạch cần dùng.

### 13.1. MSF giữ nguyên liên thông ở mọi ngưỡng trên

Giả sử đã chọn một rừng khung nhỏ nhất F của đồ thị gốc. Với một ngưỡng L, giữ trong F chỉ những cạnh trọng số <= L.

Phân hoạch nhận được trùng với phân hoạch của G_<=L.

Một chiều hiển nhiên: cạnh của F đều là cạnh gốc, nên đường đi trong F với trọng số <= L cũng là đường đi trong G_<=L.

Để xét chiều ngược lại, giả sử u và v nối được trong G_<=L nhưng không nối được bằng các cạnh <= L trong F. Vì F nối đủ trong thành phần gốc, đường từ u đến v trong cây F phải có một cạnh f trọng số > L.

Bỏ f chia cây thành hai phía. Đường u–v trong G_<=L phải có cạnh e qua hai phía. Ta có:

~~~text
w(e) <= L < w(f)
~~~

Thay f bằng e tạo một cây rẻ hơn, trái với tính nhỏ nhất của F.

Vì vậy MSF là một cấu trúc thưa bảo toàn mọi câu hỏi liên thông theo ngưỡng trên.

### 13.2. Đường trên MST và giá trị nút thắt

Với hai đỉnh phân biệt u, v cùng thành phần, gọi B là trọng số lớn nhất trên đường duy nhất giữa chúng trong một MST của thành phần đó.

Khi dùng điều kiện w <= L:

~~~text
u và v kết nối được khi và chỉ khi B <= L
~~~

B cũng là giá trị nhỏ nhất có thể của cạnh lớn nhất trên một đường u–v trong đồ thị gốc.

Nếu đã có MSF và cấu trúc truy vấn đường đi như LCA kèm giá trị lớn nhất, có thể trả lời từng truy vấn ngưỡng sau tiền xử lý mà không cần sắp lại truy vấn. Cách đó hữu ích khi cần nhiều loại truy vấn trên đường hoặc phải trả lời theo thứ tự trực tuyến.

Với bài chỉ có toàn bộ truy vấn ngưỡng biết trước, quét offline DSU thường dễ cài đặt hơn vì không cần xây bảng tổ tiên.

Nếu hai đỉnh nằm ở hai thành phần gốc khác nhau, không có đường để lấy B. Phải kiểm tra thành phần trước.

Với u = v, câu hỏi liên thông thông thường trả YES nhờ đường đi rỗng. Không cần tìm giá trị lớn nhất trên một đường không có cạnh.

### 13.3. Ngưỡng dưới và rừng khung lớn nhất

Đối với điều kiện w >= K, có thể dùng lập luận đối xứng trên rừng khung lớn nhất.

Trên đường giữa hai đỉnh trong cây tương ứng, lấy giá trị nhỏ nhất B. Khi đó có đường trong đồ thị gốc mà mọi cạnh >= K khi và chỉ khi B >= K.

Đây là bài toán làm lớn nhất cạnh yếu nhất trên đường, khác với làm nhỏ nhất tổng trọng số đường đi.

Cùng một trọng số có thể mang nghĩa “chi phí” trong bài này và “chất lượng” trong bài khác. Điều kiện của truy vấn quyết định việc xét min hay max, tăng hay giảm.

### 13.4. Không dừng chỉ vì đã có một cây

Trong lần quét trực tiếp, nếu đồ thị đã liên thông ở một ngưỡng nào đó, mọi ngưỡng lớn hơn trong bài <= đều giữ liên thông. Khi đó các truy vấn cặp đỉnh đều YES, SIZE đều n và COUNT đều 1.

Tuy nhiên, không giả định điều này khi đồ thị gốc không liên thông. Và nếu mở rộng truy vấn sang số cạnh, chu trình hoặc thống kê khác, thêm những cạnh nặng hơn vẫn có thể làm thay đổi đáp án dù phân hoạch không đổi.

Một tối ưu dừng sớm phải dựa vào đầy đủ loại câu hỏi đang hỗ trợ.

## 14. Giới hạn của cách quét một ngưỡng

DSU theo thứ tự sắp xếp rất hiệu quả khi tập cạnh hợp lệ lồng nhau. Không phải mọi bộ lọc trọng số đều có tính chất đó.

### 14.1. Truy vấn khoảng hai đầu [A, B]

Nếu một truy vấn chỉ cho dùng cạnh có:

~~~text
A <= w <= B
~~~

thì tăng B có thể thêm cạnh, nhưng tăng A lại có thể loại cạnh. Khi cả hai đầu thay đổi tùy ý giữa các truy vấn, không có ngay một thứ tự chỉ dùng thao tác thêm.

Không thể lấy “kết nối với w <= B” trừ đi “kết nối với w < A”.

Ví dụ:

~~~text
1–2: 1
2–3: 3
~~~

Với khoảng [2,3], chỉ cạnh 2–3 hợp lệ, nên 1 không nối được với 3.

Nhưng trong G_<=3, 1 nối được với 3; trong G_<2, 1 chưa nối được với 3. Hai trạng thái boolean đó không thể được trừ theo cách của tổng tiền tố để suy ra kết nối trong khoảng.

Tính liên thông không có phép trừ thành phần tương ứng với phép trừ số lượng độc lập.

Một bài truy vấn khoảng có thể cần kỹ thuật chia khối, chia để trị hoặc cấu trúc khác tùy ràng buộc. Cần phân tích riêng, không chỉ sửa vòng while.

### 14.2. Thêm và xóa cạnh theo thời gian

DSU thông thường không lưu đủ thông tin để tách thành phần khi xóa một cạnh. Việc cạnh bị xóa có làm mất liên thông hay không còn phụ thuộc những đường đi khác.

Ví dụ một tam giác và một đường đi ba đỉnh đều có cùng ba đỉnh nối chung trong DSU. Xóa một cạnh ở tam giác có thể vẫn liên thông, trong khi xóa cạnh của đường đi làm tách nhóm.

Phân hoạch hiện tại không chứa đủ thông tin để phân biệt hai trường hợp này.

Một số bài động có thể đảo thời gian, dùng DSU rollback hoặc những cấu trúc chuyên biệt, nhưng phải có thiết kế phù hợp với lịch cập nhật. Chỉ sắp các truy vấn theo L sẽ bỏ mất ý nghĩa thời gian của đồ thị.

### 14.3. Đồ thị có hướng

Trong đồ thị có hướng, việc có cạnh u → v không đồng nghĩa u và v đi được hai chiều. Thao tác unite làm mất hướng, nên không mô hình đúng khả năng đi theo cung.

Ví dụ chỉ có cung 1 → 2. DSU ghép hai đỉnh và sẽ trả rằng 2 nối đến 1, trong khi đường đi có hướng đó không tồn tại.

Vì vậy kỹ thuật đang học là cho liên thông vô hướng. Các câu hỏi có hướng cần phân tích đường đi, thành phần liên thông mạnh hoặc cấu trúc khác theo yêu cầu.

### 14.4. Đường đi với nhiều điều kiện

Nếu mỗi cạnh có cả thời gian và giá tiền, truy vấn yêu cầu thời gian <= T và giá <= C, tập cạnh hợp lệ phụ thuộc hai tham số. Sắp theo một tham số chưa chắc làm tham số còn lại đơn điệu.

Tương tự, yêu cầu tổng độ dài, giới hạn số chặng, công suất luồng hoặc các ràng buộc màu cạnh không tự biến thành liên thông DSU.

Trước khi áp dụng mẫu code, phải viết được tập cạnh hợp lệ và chứng minh chúng lồng nhau theo thứ tự xử lý dự kiến.

## 15. Những tình huống biên có ý nghĩa rõ ràng

### 15.1. Hai đỉnh trong truy vấn giống nhau

Theo định nghĩa liên thông thông thường, u nối được với chính nó bằng đường đi rỗng, nên trả YES ở mọi ngưỡng.

Ngay cả khi không có cạnh nào hợp lệ, find(u) = find(u) vẫn đúng.

Nếu đề yêu cầu một đường đi có ít nhất một cạnh hoặc một chu trình, đó không còn là cùng câu hỏi. Không dùng kết luận đường đi rỗng khi đề đã quy định khác.

### 15.2. Ngưỡng nhỏ hơn mọi trọng số

Với bài <=, không có cạnh nào hợp lệ. Mỗi đỉnh là một thành phần:

~~~text
CONNECT(u,v): YES khi u = v, ngược lại NO
SIZE(u): 1
COUNT: n
~~~

Không cần có một cạnh giả nhỏ nhất để khởi tạo.

### 15.3. Ngưỡng lớn hơn hoặc bằng mọi trọng số

DSU phản ánh đồ thị gốc đầy đủ. Nếu đồ thị gốc không liên thông, kết quả vẫn có nhiều thành phần.

“Đã xử lý hết cạnh” khác “đã nối hết đỉnh”.

### 15.4. Nhiều truy vấn có cùng ngưỡng

Không khởi tạo lại DSU giữa chúng. Tất cả đọc cùng trạng thái.

Nếu muốn gom thành một nhóm truy vấn, có thể thêm cạnh một lần rồi trả lời hết nhóm. Cách vòng while cho từng truy vấn trong mã cũng làm tương tự: truy vấn thứ hai không thêm gì nếu không còn cạnh hợp lệ chưa xử lý.

### 15.5. Cạnh song song và tự nối

Cạnh song song có thể được phép ở các ngưỡng khác nhau. Cạnh nhẹ hơn có thể đã ghép hai đầu trước khi cạnh nặng hơn được xét.

Cạnh tự nối không đổi phân hoạch. Trong thống kê SIZE và COUNT, bỏ tác dụng của nó là đúng.

Không loại cạnh theo một quy tắc làm sai điều kiện ngưỡng. Ví dụ với bài >=, giữ cạnh nhẹ nhất giữa một cặp rồi bỏ cạnh nặng hơn có thể làm mất kết nối ở ngưỡng lớn.

### 15.6. Trọng số âm và bằng 0

Đối với liên thông theo điều kiện so sánh, các giá trị âm không đòi hỏi một thuật toán đường đi âm. Không có phép tối ưu tổng hay tìm chu trình âm ở đây.

Một cạnh trọng số −3 đơn giản được thêm trước cạnh 0 trong quét tăng. Cạnh 0 vẫn là cạnh thật nếu đề định nghĩa nó như vậy, không đồng nghĩa “không có cạnh”.

### 15.7. Không có truy vấn

Nếu q = 0, không có dòng đáp án nào cần in. Không tự in chi phí MST, số thành phần cuối cùng hoặc một dòng 0 nếu đề không yêu cầu.

Chương trình minh họa chấp nhận q = 0 và vòng xuất không in gì.

## 16. Bộ ca kiểm thử có mục đích

Những ca sau là gợi ý để người học kiểm tra lời giải. Kết quả dự kiến được suy ra bằng tay; bài học không khẳng định mã đã được chạy hay đã được hệ thống chấm chấp nhận.

Mỗi ca độc lập theo định dạng ba loại truy vấn của chương trình.

### Ca A: ngưỡng đúng bằng trọng số

~~~text
2 1 4
1 2 5
1 1 2 4
1 1 2 5
2 1 5
3 4
~~~

Kỳ vọng:

~~~text
NO
YES
2
2
~~~

Ca này phát hiện việc dùng < thay vì <= và việc trả đáp án theo thứ tự đã sắp.

### Ca B: phải thêm nhiều cạnh cùng ngưỡng

~~~text
4 3 3
1 2 6
2 3 6
3 4 6
1 1 4 6
2 1 6
3 6
~~~

Kỳ vọng:

~~~text
YES
4
1
~~~

Nếu chỉ thêm một cạnh bằng if thay vì thêm hết bằng while, truy vấn đầu sẽ sai.

### Ca C: ngưỡng đầu vào lên xuống

~~~text
3 2 4
1 2 3
2 3 8
1 1 3 8
1 1 3 2
1 1 2 3
1 1 3 7
~~~

Kỳ vọng:

~~~text
YES
NO
YES
NO
~~~

Ca này phát hiện việc xử lý trực tiếp theo đầu vào rồi cố dùng DSU đã thêm quá nhiều cạnh cho ngưỡng thấp hơn.

### Ca D: đỉnh cô lập và tự truy vấn

~~~text
3 0 5
1 1 1 -10
1 1 2 100
2 3 100
3 100
1 3 3 0
~~~

Kỳ vọng:

~~~text
YES
NO
1
3
YES
~~~

Ngưỡng lớn không tự tạo cạnh và không làm đỉnh cô lập biến mất.

### Ca E: trọng số âm, 0 và cạnh tự nối

~~~text
4 3 5
1 2 -3
2 3 0
3 3 -10
3 -4
1 1 2 -3
1 1 3 -1
2 1 0
3 0
~~~

Kỳ vọng:

~~~text
4
YES
NO
3
2
~~~

Ở ngưỡng −4, cạnh tự nối −10 được xử lý nhưng số thành phần vẫn là 4. Ở ngưỡng 0, nhóm {1,2,3} có kích thước 3, đỉnh 4 đứng riêng.

### Ca F: cạnh chu trình không được giảm thành phần lần nữa

~~~text
3 3 2
1 2 2
2 3 2
1 3 2
3 2
2 2 2
~~~

Kỳ vọng:

~~~text
1
3
~~~

Có ba cạnh nhưng chỉ hai lần ghép thành công. Nếu giảm components ở mọi cạnh, có thể nhận số thành phần 0 sai.

### Ca G: trọng số và ngưỡng lớn

~~~text
2 1 2
1 2 1000000000000000000
1 1 2 999999999999999999
1 1 2 1000000000000000000
~~~

Kỳ vọng:

~~~text
NO
YES
~~~

Ca này phát hiện việc dùng int cho trọng số, ngưỡng hoặc đọc đầu vào sai kiểu.

### Ca H: phân biệt giới hạn cạnh với tổng đường

~~~text
3 2 1
1 2 4
2 3 4
1 1 3 5
~~~

Kỳ vọng:

~~~text
YES
~~~

Nếu trả NO vì 4 + 4 > 5, lời giải đang giải một câu hỏi khác.

### Ca I: hai vùng rời dù mọi cạnh đều hợp lệ

~~~text
4 2 3
1 2 1
3 4 1
1 1 4 100
2 1 100
3 100
~~~

Kỳ vọng:

~~~text
NO
2
2
~~~

Ca này kiểm tra việc không suy “con trỏ đã hết cạnh nên mọi đỉnh đã nối”.

### Ca J: hướng ngưỡng tối thiểu

Với biến thể chỉ cho dùng cạnh w >= K, lấy:

~~~text
1–2: 9
2–3: 6
~~~

Các truy vấn cặp 1,3:

| K | Kết quả |
|---:|---|
| 10 | NO |
| 7 | NO |
| 6 | YES |
| 5 | YES |

Nếu sắp K tăng dần mà vẫn chỉ thêm cạnh, DSU có thể chứa cạnh trọng số 6 khi trả lời K = 7 và cho YES sai.

Đây là ca cho biến thể >=, không phải đầu vào để chạy nguyên chương trình <= mà không thay điều kiện.

## 17. Đối chiếu bằng BFS trên đồ thị nhỏ

Khi tự luyện, một lời giải chậm nhưng rõ ràng giúp tìm lỗi trong dấu so sánh, ID và cập nhật DSU.

Với mỗi truy vấn CONNECT(u,v,L):

~~~text
đánh dấu mọi đỉnh chưa thăm
đưa u vào hàng đợi
đánh dấu u

trong khi hàng đợi chưa rỗng:
    lấy x ở đầu
    với mỗi cạnh x–y:
        nếu trọng số thỏa ngưỡng và y chưa thăm:
            đánh dấu y
            đưa y vào hàng đợi

đáp án là trạng thái đã thăm của v
~~~

Với SIZE(u,L), đếm số đỉnh được thăm từ u.

Với COUNT(L), bắt đầu một BFS mới từ mỗi đỉnh chưa thăm, vẫn chỉ đi qua cạnh thỏa ngưỡng. Số lần bắt đầu là số thành phần.

Cách này mất O(q(n + m)) nhưng phù hợp để đối chiếu khi n, m, q nhỏ.

### 17.1. Dữ liệu ngẫu nhiên nên ưu tiên ca nào?

Để chạm vào lỗi dấu bằng, sinh trọng số và ngưỡng từ một miền hẹp, chẳng hạn −3 đến 3, thay vì mọi giá trị ngẫu nhiên rất lớn và hiếm khi trùng nhau.

Có thể dùng n từ 1 đến khoảng 8, tạo một số cạnh ngẫu nhiên, cho phép:

- Cạnh tự nối.
- Cạnh song song.
- Đỉnh cô lập.
- Chu trình.
- Truy vấn cùng đỉnh.
- Truy vấn ngưỡng giống nhau.
- Truy vấn ngưỡng đầu vào theo thứ tự lên xuống.

So sánh từng đáp án theo **ID gốc**. Nếu hai lời giải đang xuất theo hai thứ tự khác nhau, phải sửa cách đối chiếu trước khi phân tích thuật toán.

### 17.2. Dùng biến đổi giữ kết quả để kiểm tra thêm

Một số thay đổi đầu vào phải giữ nguyên kết quả liên thông:

- Đảo thứ tự các cạnh.
- Thêm một bản sao của cạnh đã có.
- Thêm cạnh tự nối nếu chỉ hỏi liên thông, kích thước và số thành phần.
- Đổi tên đỉnh bằng một hoán vị, đồng thời đổi cả truy vấn.
- Đổi thứ tự truy vấn, rồi đưa đáp án về đúng thứ tự tương ứng.

Nếu một thay đổi như vậy làm sai kết quả, có thể đang có lỗi phụ thuộc thứ tự hoặc chỉ số.

Việc thêm một cạnh thật mới giữa hai nhóm có thể thay đổi đáp án và không thuộc loại biến đổi giữ kết quả.

### 17.3. Kiểm tra các quan hệ đơn điệu

Với bài <=, giữ nguyên u, v và tăng L:

- CONNECT không được chuyển từ YES về NO.
- SIZE(u,L) không được giảm.
- COUNT(L) không được tăng.

Với bài >=, những quan hệ tương tự đúng khi **giảm** K.

Các tính chất này không thay thế lời giải tham chiếu, nhưng giúp phát hiện sớm trạng thái DSU bị dùng sai hướng hoặc đáp án bị gán nhầm ID.

## 18. Đọc kết quả chấm và khoanh vùng lỗi

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Sai khi ngưỡng bằng trọng số cạnh | Dấu <, <=, >, >= và thứ tự sự kiện khi bằng nhau |
| Sai khi truy vấn đầu vào có ngưỡng giảm | Đã sắp truy vấn và giữ ID gốc chưa? |
| Sai ở nhiều cạnh cùng trọng số | Có dùng while để thêm hết cạnh không? |
| SIZE sai nhưng CONNECT đúng | Có đọc size tại find(u), và chỉ cộng khi ghép hai gốc khác nhau không? |
| COUNT nhỏ hơn thực tế | Có giảm ở cạnh chu trình, tự nối hoặc bỏ đỉnh cô lập không? |
| Mọi truy vấn sau cùng đều YES | Có thêm cạnh quá sớm hoặc dùng lại DSU từ một lần quét khác không? |
| Kết quả đúng nhưng sai vị trí dòng | Có lưu answer[query.id] thay vì vị trí đã sắp không? |
| Sai ở nhãn 1 hoặc n | Có thống nhất cách chuyển chỉ số giữa cạnh và truy vấn không? |
| Runtime Error khi ngưỡng lớn | Có kiểm tra p < m trước khi đọc cạnh và xử lý khi đã hết cạnh không? |
| Time Limit Exceeded | Có khởi tạo DSU hoặc quét lại từ đầu ở mỗi truy vấn không? |
| Memory Limit Exceeded | Có tạo mảng theo giá trị ngưỡng hoặc giữ nhiều bản sao đồ thị không cần thiết không? |

Khi một ca sai được tìm thấy, rút gọn đến vài đỉnh và ghi lại phân hoạch DSU ngay trước truy vấn sai. So sánh nó với đồ thị gồm đúng các cạnh được phép.

Nếu phân hoạch đã chứa một kết nối không hợp lệ, thường có cạnh được thêm quá sớm hoặc ngưỡng xử lý đi sai chiều. Nếu phân hoạch thiếu kết nối hợp lệ, thường có cạnh chưa được thêm, dấu nghiêm ngặt bị nhầm hoặc chỉ thêm một phần nhóm.

Không thay DSU bằng cấu trúc phức tạp hơn trước khi kiểm tra những bất biến này.

## 19. Ba tình huống tự luyện

Các tình huống dưới đây độc lập. Hãy tự viết điều kiện cạnh và hướng sắp xếp trước khi xem phần đối chiếu.

### Tình huống 1: đường mở theo ngày

Có bốn địa điểm. Tuyến 1–2 bắt đầu sử dụng ở ngày 3, tuyến 2–3 ở ngày 8, tuyến 3–4 ở ngày 5. Một tuyến đã mở sẽ tiếp tục được sử dụng ở mọi ngày sau.

Các câu hỏi là:

1. Ngày 6, đi từ 1 đến 4 được không?
2. Ngày 8, đi từ 1 đến 4 được không?
3. Ngày 4, thành phần chứa 1 có bao nhiêu địa điểm?

Xác định điều kiện kích hoạt cạnh, hướng sắp ngày truy vấn và đáp án.

### Tình huống 2: độ rộng tối thiểu của tuyến

Có bốn điểm và các tuyến với độ rộng:

~~~text
1–2: 10
2–3: 7
3–4: 9
1–4: 4
~~~

Xe cần tuyến rộng ít nhất K. Hỏi từ 1 đi đến được bao nhiêu điểm **khác** với K lần lượt là 8, 7 và 11.

Không cộng độ rộng trên đường. Đường hợp lệ phải bảo đảm mọi tuyến đều đủ rộng.

### Tình huống 3: hai câu hỏi cùng giá trị nhưng khác dấu

Có ba đỉnh:

~~~text
1–2: 5
2–3: 5
~~~

Có hai truy vấn:

1. Từ 1 đến 3 bằng các cạnh có w < 5?
2. Từ 1 đến 3 bằng các cạnh có w <= 5?

Nếu dùng một danh sách sự kiện tăng dần, thứ tự của truy vấn và hai cạnh ở giá trị 5 phải như thế nào?

## 20. Tự đối chiếu

### Tình huống 1

Trọng số cạnh là ngày mở. Ở ngày D, dùng cạnh nếu:

~~~text
ngày_mở <= D
~~~

Sắp ngày tăng dần, lần lượt thêm các tuyến đã mở.

- Ngày 6 có 1–2 và 3–4, nhưng chưa có 2–3, nên 1 không đến 4.
- Ngày 8 có đủ ba tuyến, nên 1 đến 4.
- Ngày 4 chỉ có tuyến 1–2, nên thành phần của 1 có 2 địa điểm.

Thứ tự tính nên là ngày 4, 6, 8; thứ tự xuất vẫn theo ba câu hỏi ban đầu.

### Tình huống 2

Dùng cạnh nếu w >= K. Sắp K giảm dần: 11, 8, 7.

- K = 11: không có tuyến hợp lệ, từ 1 đến 0 điểm khác.
- K = 8: có 1–2 và 3–4, từ 1 đến 1 điểm khác là 2.
- K = 7: có thêm 2–3, cả bốn điểm nối chung, từ 1 đến 3 điểm khác.

Theo thứ tự câu hỏi K = 8, 7, 11, đáp án là:

~~~text
1
3
0
~~~

Tuyến 1–4 độ rộng 4 chưa được dùng ở bất kỳ ngưỡng nào trong ba câu, nhưng không cần nó để đạt kết nối ở K = 7.

### Tình huống 3

Trước khi thêm cạnh trọng số 5, trả truy vấn w < 5: NO.

Sau đó thêm **cả hai** cạnh trọng số 5. Ba đỉnh nối chung, nên truy vấn w <= 5 trả YES.

Thứ tự sự kiện là:

~~~text
truy vấn nghiêm ngặt tại 5
các cạnh trọng số 5
truy vấn không nghiêm ngặt tại 5
~~~

Nếu sắp truy vấn chỉ theo ngưỡng rồi tùy ý xử lý hai dấu, một DSU đã ghép cạnh 5 không thể tự quay lại trạng thái trước nhóm để trả lời truy vấn < 5.

## 21. Cách trình bày lời giải khi nộp

Một phần giải thích đủ rõ có thể đi theo trình tự:

1. **Mô hình đồ thị ngưỡng:** nêu chính xác điều kiện một cạnh được phép dùng.
2. **Tính đơn điệu:** chứng minh khi ngưỡng đi theo hướng đã chọn, cạnh chỉ được thêm.
3. **Xử lý offline:** lưu ID truy vấn, sắp ngưỡng và khôi phục thứ tự đáp án.
4. **Duy trì trạng thái:** DSU ghép mọi cạnh hợp lệ trước truy vấn.
5. **Bất biến:** ngay lúc trả lời, DSU trùng phân hoạch của đồ thị ngưỡng.
6. **Đọc đáp án:** so đại diện, đọc kích thước hoặc biến đếm đúng nghĩa.
7. **Độ phức tạp:** tính hai lần sắp xếp, số lần con trỏ tiến và bộ nhớ lưu truy vấn.

Không cần dẫn chứng minh MST nếu thuật toán không xây MST. Cốt lõi là phân hoạch liên thông của tập cạnh hợp lệ, và việc sắp xếp khiến tập cạnh đó được duy trì bằng thao tác ghép.

Nếu đề dùng điều kiện nghiêm ngặt, hãy viết rõ dấu đó trong cả mô hình, vòng lặp và chứng minh. Một lời giải nói “nhỏ hơn” nhưng code dùng <= chưa mô tả cùng một bài toán.

## 22. Tài liệu đọc thêm

- [CP-Algorithms — Disjoint Set Union](https://cp-algorithms.com/data_structures/disjoint_set_union.html): các thao tác find, unite, nén đường đi và ghép theo kích thước hoặc hạng.
- [USACO — phân tích chính thức MooTube Gold, January 2018](https://usaco.org/current/data/sol_mootube_gold_jan18.html): ví dụ quét ngưỡng giảm dần và duy trì kích thước thành phần.
- [USACO Guide — MooTube Gold](https://usaco.guide/problems/usaco-789-mootube/solution): phần luyện tập tiếp theo về sắp truy vấn và cạnh theo cùng hướng.
- [LeetCode — Checking Existence of Edge Length Limited Paths](https://leetcode.com/problems/checking-existence-of-edge-length-limited-paths/): bài luyện truy vấn giới hạn trọng số từng cạnh.

Khi tập cạnh hợp lệ thay đổi đơn điệu theo một ngưỡng, sắp xếp offline biến nhiều lần dựng lại đồ thị thành một lần quét chung. Giữ đúng dấu so sánh, trạng thái trước mỗi truy vấn và ID đầu vào là ba điểm quyết định tính đúng của cách làm.
