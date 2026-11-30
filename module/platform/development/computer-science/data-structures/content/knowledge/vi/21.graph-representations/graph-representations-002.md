# Đồ thị có hướng, vô hướng, trọng số và không trọng số

**Đồ thị** (*graph*) mô hình hóa các đối tượng và mối quan hệ giữa chúng. Đối tượng được biểu diễn bằng **đỉnh** (*vertex*), quan hệ được biểu diễn bằng **cạnh** (*edge*). Ví dụ, trong mạng xã hội, người dùng là đỉnh và quan hệ theo dõi là cạnh; trong bản đồ, giao lộ là đỉnh và đoạn đường là cạnh.

Có hai câu hỏi độc lập khi mô tả một đồ thị:

1. **Cạnh có hướng hay không?** Nếu có hướng, quan hệ từ u tới v không nhất thiết cho phép đi ngược từ v tới u.
2. **Cạnh có trọng số hay không?** Nếu có trọng số, mỗi cạnh mang một giá trị như khoảng cách, thời gian, chi phí hoặc dung lượng.

Hai câu hỏi này tạo ra bốn loại kết hợp: có hướng không trọng số, có hướng có trọng số, vô hướng không trọng số và vô hướng có trọng số. Hiểu đúng loại đồ thị là bước đầu để chọn cách lưu, tính bậc đỉnh, duyệt và áp dụng thuật toán.

Bài thuộc chương **Biểu diễn đồ thị** của học phần cấu trúc dữ liệu. Ta sẽ xây dựng định nghĩa, phân biệt các loại cạnh, xét self-loop và cạnh song song, rồi so sánh danh sách kề, ma trận kề và danh sách cạnh qua ví dụ Python và phân tích độ phức tạp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Mô tả đồ thị bằng tập đỉnh V và tập cạnh E.
- Phân biệt cạnh có hướng với cạnh vô hướng.
- Phân biệt đồ thị có trọng số với đồ thị không trọng số.
- Nhận diện cả bốn tổ hợp hướng/trọng số và chọn ví dụ đúng cho từng loại.
- Tính bậc, bán bậc vào và bán bậc ra.
- Giải thích cách lưu một đồ thị bằng danh sách kề, ma trận kề và danh sách cạnh.
- Hiểu ảnh hưởng của self-loop, cạnh song song và trọng số bằng 0.
- So sánh chi phí bộ nhớ, kiểm tra cạnh và duyệt láng giềng.
- Chọn biểu diễn và thuật toán phù hợp với cấu trúc dữ liệu cùng bài toán.

## 1. Đồ thị gồm những thành phần nào?

Một đồ thị thường được ký hiệu:

\[
G=(V,E)
\]

Trong đó:

- V là tập các đỉnh.
- E là tập các cạnh nối các đỉnh.
- Nếu có trọng số, ta bổ sung hàm trọng số w gán một giá trị cho mỗi cạnh.

Ví dụ:

~~~text
V = {A, B, C, D}
E = {(A, B), (A, C), (B, D)}
~~~

Có thể hình dung:

~~~mermaid
flowchart LR
    A((A)) --- B((B))
    A --- C((C))
    B --- D((D))
~~~

Hình này chỉ minh họa quan hệ kết nối; để biết cạnh có hướng hay không, ta phải xác định rõ loại đồ thị. Đường nối không có mũi tên thường được dùng để minh họa cạnh vô hướng.

### Đỉnh kề và láng giềng

Hai đỉnh được gọi là kề nhau nếu có cạnh nối giữa chúng. Với đồ thị có hướng, cần nói rõ quan hệ đi ra hay đi vào:

- v là láng giềng đi ra của u nếu có cạnh u → v.
- v là láng giềng đi vào của u nếu có cạnh v → u.

### Đồ thị đơn, self-loop và cạnh song song

Một **self-loop** là cạnh nối một đỉnh với chính nó, ví dụ (A, A). **Cạnh song song** là nhiều cạnh riêng biệt cùng nối một cặp đỉnh; trong đồ thị có hướng, chúng có thể cùng chiều hoặc ngược chiều.

Đồ thị đơn (*simple graph*) thường không có self-loop và không có cạnh song song. Nhiều bài toán nhập môn mặc định đồ thị đơn, nhưng hệ thống thực tế có thể cần multigraph để lưu nhiều chuyến xe, nhiều giao dịch hoặc nhiều tuyến đường giữa cùng hai địa điểm.

## 2. Hai trục phân loại độc lập

Hướng và trọng số mô tả hai thuộc tính khác nhau. Có hướng không đồng nghĩa có trọng số; vô hướng cũng không đồng nghĩa không trọng số.

| Loại | Hướng cạnh | Trọng số | Ví dụ |
|---|---|---|---|
| Có hướng, không trọng số | u → v | Không lưu giá trị cạnh | Quan hệ theo dõi, liên kết một chiều |
| Có hướng, có trọng số | u → v | Mỗi cạnh có giá trị | Thời gian bay, phí gửi dữ liệu, dung lượng |
| Vô hướng, không trọng số | u — v | Không lưu giá trị cạnh | Quan hệ bạn bè hai chiều |
| Vô hướng, có trọng số | u — v | Mỗi cạnh có giá trị | Khoảng cách giữa hai điểm, chi phí nối cáp |

Ví dụ, một tuyến đường có thể là vô hướng nếu xe đi được cả hai chiều, nhưng có trọng số là độ dài hoặc thời gian. Một quan hệ theo dõi có thể là có hướng nhưng không có trọng số.

### Bảng quyết định nhanh

- Cần biết u có thể đi tới v nhưng chưa chắc đi ngược lại? Dùng cạnh có hướng.
- Quan hệ giữa u và v luôn hai chiều? Dùng cạnh vô hướng.
- Mọi cạnh chỉ được xem như một bước kết nối? Đồ thị không trọng số là đủ.
- Cần phân biệt đường dài/ngắn, đắt/rẻ hoặc nhanh/chậm? Dùng đồ thị có trọng số.

## 3. Đồ thị có hướng (directed graph)

Trong đồ thị có hướng, mỗi cạnh là một **cặp có thứ tự**:

\[
(u,v)
\]

Cạnh u → v cho biết có quan hệ hoặc khả năng di chuyển từ u sang v. Nó không tự động tạo cạnh v → u.

Ví dụ mạng theo dõi:

~~~mermaid
flowchart LR
    A((An)) --> B((Bình))
    B --> C((Chi))
    C --> A
    D((Dũng)) --> B
~~~

An theo dõi Bình không có nghĩa Bình theo dõi An. Vì vậy cạnh A → B và B → A là hai quan hệ khác nhau.

### Đặc điểm

- Thứ tự hai đầu cạnh có ý nghĩa.
- Có thể đi từ u tới v nhưng không đi được từ v tới u.
- Một đỉnh có thể có nhiều cạnh đi ra hoặc đi vào.
- Đường đi phải tuân theo chiều mũi tên.
- Ma trận kề của đồ thị có hướng thường không đối xứng.

### Ví dụ khác

- Đồ thị phụ thuộc công việc: công việc B chỉ bắt đầu sau A, biểu diễn A → B.
- Liên kết trang web: trang A trỏ tới B không có nghĩa B trỏ lại A.
- Mạng giao thông: đường một chiều từ u tới v.
- Luồng dữ liệu: gói tin được chuyển từ thiết bị này sang thiết bị khác theo hướng xác định.

### Đường đi và chu trình

Một đường đi có hướng là dãy đỉnh mà mỗi cặp liên tiếp có cạnh theo đúng chiều. Chu trình có hướng bắt đầu và kết thúc tại cùng một đỉnh. Đồ thị có hướng không nhất thiết có chu trình; nếu không có chu trình, nó là DAG (*directed acyclic graph*).

## 4. Đồ thị vô hướng (undirected graph)

Trong đồ thị vô hướng, cạnh nối hai đỉnh không có chiều. Ta biểu diễn cạnh bằng tập không thứ tự:

\[
\{u,v\}=\{v,u\}.
\]

Nếu A nối với B, ta có thể đi từ A tới B và từ B tới A theo cùng cạnh.

Ví dụ quan hệ bạn bè hai chiều:

~~~mermaid
flowchart LR
    A((An)) --- B((Bình))
    B --- C((Chi))
    A --- D((Dũng))
~~~

### Đặc điểm

- Hai đầu cạnh không có thứ tự.
- Một cạnh {u,v} biểu diễn quan hệ hai chiều.
- Khi lưu bằng danh sách kề, thường ghi v trong danh sách của u và u trong danh sách của v.
- Ma trận kề của đồ thị vô hướng đối xứng.
- Đường đi có thể đi qua cạnh theo cả hai chiều.

### Ví dụ

- Quan hệ bạn bè hai chiều.
- Kết nối cáp giữa hai máy mà dữ liệu truyền được theo hai hướng.
- Đường đi hai chiều giữa hai giao lộ.
- Quan hệ tương thích hoặc kết nối vật lý giữa các thành phần.

Một quan hệ có vẻ hai chiều ở mức nghiệp vụ vẫn cần xác nhận quy tắc thực tế. Chẳng hạn, một con đường có thể có hai chiều nhưng tốc độ, phí hoặc thời gian đi mỗi chiều khác nhau; khi đó mô hình có hướng với hai cạnh ngược chiều và hai trọng số riêng có thể chính xác hơn.

## 5. Đồ thị có trọng số (weighted graph)

Trong đồ thị có trọng số, mỗi cạnh e có một giá trị:

\[
w:E\rightarrow \mathbb{R}
\]

Miền giá trị thực tế có thể là số nguyên, số thực hoặc kiểu dữ liệu khác theo bài toán. Trọng số có thể mô tả:

- Khoảng cách hoặc thời gian di chuyển.
- Chi phí, giá vé hoặc mức tiêu thụ năng lượng.
- Dung lượng hoặc băng thông.
- Độ tương đồng hoặc điểm số.
- Độ trễ giữa hai dịch vụ.

Ví dụ mạng đường có trọng số khoảng cách:

~~~mermaid
flowchart LR
    A((A)) ---|5 km| B((B))
    A ---|2 km| C((C))
    C ---|4 km| B
    B ---|3 km| D((D))
~~~

Trọng số của một đường đi thường được tính bằng tổng trọng số các cạnh nếu bài toán định nghĩa chi phí cộng dồn. Khi đó đường có ít cạnh nhất chưa chắc có tổng chi phí nhỏ nhất.

### Trọng số không nhất thiết phải dương

Tùy ý nghĩa bài toán, trọng số có thể:

- Dương: khoảng cách, thời gian hoặc chi phí thông thường.
- Bằng 0: kết nối không phát sinh chi phí.
- Âm: phần thưởng, lợi ích ròng hoặc mô hình tài chính có điều chỉnh.

Không được tự giả định mọi trọng số đều dương nếu dữ liệu không bảo đảm. Thuật toán cần chọn phải phù hợp với miền trọng số: ví dụ Dijkstra yêu cầu trọng số cạnh không âm; Bellman–Ford có thể xử lý cạnh âm và phát hiện chu trình âm có thể đi tới.

### Tổng trọng số đường đi

Với đường đi P gồm các cạnh e_1, ..., e_k:

\[
W(P)=\sum_{i=1}^{k}w(e_i).
\]

Định nghĩa này phù hợp với chi phí cộng dồn. Nếu trọng số biểu diễn xác suất, năng lực cực đại hoặc một đại lượng cần phép kết hợp khác, bài toán có thể cần hàm tổng hợp khác thay cho phép cộng.

## 6. Đồ thị không trọng số (unweighted graph)

Trong đồ thị không trọng số, cạnh chỉ biểu diễn sự tồn tại của quan hệ hoặc kết nối; không lưu giá trị chi phí riêng cho cạnh.

Ví dụ mạng kết bạn:

~~~mermaid
flowchart LR
    A((A)) --- B((B))
    A --- C((C))
    C --- D((D))
~~~

Nếu cần tính số bước trên một đường đi, ta có thể xem mỗi cạnh có chi phí bằng 1. Khi đó độ dài đường đi là số cạnh:

\[
length(P)=|E(P)|.
\]

### Không trọng số không có nghĩa là trọng số bằng 0

Hai khái niệm này khác nhau:

- **Không trọng số:** mô hình không gán giá trị cho từng cạnh.
- **Có trọng số bằng 0:** cạnh có tồn tại và mang giá trị số 0.

Điểm khác biệt quan trọng khi dùng ma trận kề: nếu dùng số 0 để biểu thị “không có cạnh”, ta sẽ không thể biểu diễn đúng một cạnh có trọng số 0. Nên dùng sentinel riêng như `None`, hoặc một cấu trúc lưu trạng thái tồn tại độc lập với trọng số.

### Khi nào có thể xem đồ thị không trọng số là đồ thị trọng số đơn vị?

Khi mục tiêu chỉ là đếm số cạnh trên đường đi, ta có thể quy ước mỗi cạnh có trọng số 1. Cách chuyển này giúp áp dụng một số công thức chung, nhưng không có nghĩa dữ liệu ban đầu đã lưu trọng số 1.

## 7. Bốn tổ hợp với ví dụ cụ thể

Hãy xét bốn cách mô hình hóa cùng một nhóm địa điểm A, B, C.

### Có hướng, không trọng số

~~~text
A -> B
B -> C
A -> C
~~~

Mô tả các tuyến một chiều; chỉ cần biết có thể đi từ đâu tới đâu, không cần phân biệt chi phí.

### Có hướng, có trọng số

~~~text
A -5-> B
B -2-> C
A -9-> C
~~~

Mỗi tuyến một chiều có thời gian hoặc chi phí riêng. Đường A → B → C có tổng chi phí 7, nhỏ hơn cạnh trực tiếp A → C có chi phí 9.

### Vô hướng, không trọng số

~~~text
A --- B
|     |
C ---+
~~~

Các cạnh biểu diễn kết nối hai chiều, không gắn chi phí. Nếu tìm đường ít bước nhất, ta đếm số cạnh.

### Vô hướng, có trọng số

~~~text
A --5-- B
A --2-- C
C --4-- B
~~~

Mỗi kết nối dùng được cả hai chiều và có một trọng số chung cho cạnh đó. Nếu chi phí hai chiều khác nhau, mô hình vô hướng với một trọng số chung không còn phù hợp; hãy dùng hai cạnh có hướng riêng.

### Không chọn loại đồ thị chỉ dựa vào hình vẽ

Cùng một hình gồm các điểm và đường nối có thể mô tả nhiều mô hình. Mũi tên quyết định hướng; con số hoặc nhãn chi phí quyết định trọng số. Luôn đọc quy tắc nghiệp vụ trước khi chọn cấu trúc.

## 8. Bậc của đỉnh

**Bậc** (*degree*) đo số cạnh liên quan đến một đỉnh. Cách tính phụ thuộc đồ thị có hướng hay vô hướng.

### Đồ thị vô hướng

Bậc của đỉnh v, ký hiệu deg(v), là số cạnh kề với v. Một cạnh thông thường nối v với một đỉnh khác đóng góp 1 vào bậc của v.

Với đồ thị vô hướng:

\[
\sum_{v\in V}deg(v)=2|E|.
\]

Mỗi cạnh có hai đầu, nên được tính một lần ở mỗi đầu.

Nếu có self-loop, theo quy ước bậc của đỉnh mà loop gắn vào tăng 2 vì hai đầu cạnh đều là cùng đỉnh đó.

### Đồ thị có hướng

Mỗi đỉnh có hai đại lượng:

- **Bán bậc ra** (*out-degree*): số cạnh đi ra từ v, ký hiệu outdeg(v).
- **Bán bậc vào** (*in-degree*): số cạnh đi vào v, ký hiệu indeg(v).

Với đồ thị có hướng:

\[
\sum_{v\in V}outdeg(v)=|E|
\]

và

\[
\sum_{v\in V}indeg(v)=|E|.
\]

Mỗi cạnh có đúng một đỉnh đầu và một đỉnh cuối. Self-loop tại v đóng góp 1 vào indegree và 1 vào outdegree của v.

### Ví dụ

~~~text
A -> B
A -> C
C -> B
~~~

| Đỉnh | Out-degree | In-degree |
|---|---:|---:|
| A | 2 | 0 |
| B | 0 | 2 |
| C | 1 | 1 |

Tổng out-degree = 3 và tổng in-degree = 3, bằng số cạnh.

### Bậc có trọng số

Một số lĩnh vực định nghĩa *strength* là tổng trọng số các cạnh đi vào/đi ra hoặc kề với một đỉnh. Đây là đại lượng bổ sung, không nên nhầm với degree cơ bản là số cạnh. Nếu cạnh song song được phép, mỗi cạnh riêng biệt được tính riêng theo quy ước của multigraph.

## 9. Danh sách kề (adjacency list)

Danh sách kề lưu tập láng giềng của mỗi đỉnh. Với mỗi đỉnh u, ta có danh sách các đỉnh v có cạnh đi từ u tới v; trong đồ thị vô hướng, danh sách hai đầu được cập nhật đối xứng.

Ví dụ vô hướng:

~~~text
A --- B
|     |
C --- D
~~~

Danh sách kề:

~~~text
A: [B, C]
B: [A, D]
C: [A, D]
D: [B, C]
~~~

Với đồ thị có hướng, chỉ lưu láng giềng đi ra:

~~~text
A -> B
A -> C
C -> B

A: [B, C]
B: []
C: [B]
~~~

### Đồ thị có trọng số

Mỗi láng giềng lưu cặp `(neighbor, weight)`:

~~~text
A: [(B, 5), (C, 2)]
B: [(C, 4)]
C: []
~~~

Nếu đồ thị vô hướng, cạnh A—B trọng số 5 xuất hiện trong cả danh sách A và danh sách B.

### Chi phí

Với V đỉnh và E cạnh:

- Bộ nhớ: O(V+E).
- Duyệt mọi đỉnh và cạnh: O(V+E).
- Liệt kê láng giềng của u: O(deg(u)) hoặc O(outdeg(u)).
- Kiểm tra u có cạnh tới v: O(deg(u)) nếu danh sách là list; có thể O(1) kỳ vọng nếu dùng set/hash map cho láng giềng.
- Thêm cạnh: O(1) amortized nếu append vào list và không cần kiểm tra trùng.

Đồ thị vô hướng lưu mỗi cạnh thông thường hai lần trong các danh sách kề, nên có khoảng 2E entry láng giềng; đồ thị có hướng lưu E entry đi ra.

## 10. Ma trận kề (adjacency matrix)

Ma trận kề dùng ma trận V×V. Ô A[u][v] biểu diễn cạnh từ u tới v:

- Đồ thị không trọng số: giá trị Boolean hoặc 0/1.
- Đồ thị có trọng số: lưu trọng số nếu cạnh tồn tại và sentinel nếu không có cạnh.

Ví dụ đồ thị có hướng không trọng số:

~~~text
A -> B
A -> C
C -> B
~~~

Ma trận theo thứ tự đỉnh A, B, C:

|   | A | B | C |
|---|---:|---:|---:|
| A | 0 | 1 | 1 |
| B | 0 | 0 | 0 |
| C | 0 | 1 | 0 |

Đồ thị vô hướng có ma trận đối xứng:

\[
A[u][v]=A[v][u].
\]

Đồ thị có hướng không bắt buộc đối xứng.

### Ma trận trọng số

Với đồ thị có trọng số, không nên dùng 0 để đánh dấu không có cạnh nếu trọng số 0 hợp lệ. Dùng `None` hoặc một sentinel riêng:

~~~text
      A     B     C
A   None    5     2
B   None  None    4
C   None  None  None
~~~

Ma trận này biểu diễn đồ thị có hướng: A → B có trọng số 5, A → C có trọng số 2, B → C có trọng số 4.

### Chi phí

- Bộ nhớ: O(V²), kể cả khi đồ thị rất thưa.
- Kiểm tra có cạnh u → v: O(1).
- Đọc trọng số u → v: O(1).
- Liệt kê láng giềng của u: O(V) vì phải quét cả hàng.
- Thêm/xóa cạnh: O(1) nếu chỉ thay ô tương ứng.
- Duyệt toàn bộ ma trận: O(V²).

Ma trận phù hợp với đồ thị dày hoặc bài toán thường xuyên kiểm tra kết nối giữa các cặp đỉnh. Với đồ thị thưa lớn, phần lớn ô không có cạnh nên danh sách kề thường tiết kiệm hơn.

## 11. Danh sách cạnh (edge list)

Danh sách cạnh lưu trực tiếp mọi cạnh:

- Đồ thị không trọng số: `(u, v)`.
- Đồ thị có trọng số: `(u, v, weight)`.

Ví dụ:

~~~python
edges = [
    ("A", "B", 5),
    ("A", "C", 2),
    ("C", "B", 4),
]
~~~

Với đồ thị có hướng, mỗi tuple giữ đúng thứ tự nguồn và đích. Với đồ thị vô hướng, `(A, B, 5)` và `(B, A, 5)` biểu diễn cùng một cạnh theo quy ước chuẩn; chỉ cần một entry trong edge list cho mỗi cạnh.

### Chi phí

- Bộ nhớ: O(E).
- Duyệt tất cả cạnh: O(E).
- Tìm một cạnh cụ thể nếu không có chỉ mục bổ sung: O(E).
- Sắp xếp cạnh theo trọng số: O(E log E).

Edge list hữu ích khi thuật toán xử lý cạnh theo thứ tự, ví dụ Kruskal tìm cây khung nhỏ nhất. Nếu cần liệt kê láng giềng của nhiều đỉnh liên tục, edge list thường phải quét nhiều cạnh hoặc xây thêm chỉ mục.

## 12. So sánh ba biểu diễn

| Tiêu chí | Danh sách kề | Ma trận kề | Danh sách cạnh |
|---|---:|---:|---:|
| Bộ nhớ | O(V+E) | O(V²) | O(E) |
| Kiểm tra cạnh u → v | O(deg(u)) với list; O(1) kỳ vọng với set | O(1) | O(E) |
| Liệt kê láng giềng u | O(deg(u)) | O(V) | O(E) nếu không có index |
| Duyệt tất cả cạnh | O(V+E) | O(V²) | O(E) |
| Thêm một cạnh | O(1) amortized khi append | O(1) | O(1) amortized khi append |
| Hợp với | Đồ thị thưa, BFS/DFS | Đồ thị dày, kiểm tra cạnh liên tục | Xử lý/sắp xếp cạnh |

### Đồ thị thưa và đồ thị dày

- **Đồ thị thưa** (*sparse graph*): số cạnh E nhỏ so với V²; thường gần O(V) hoặc O(V log V). Danh sách kề thường tiết kiệm bộ nhớ.
- **Đồ thị dày** (*dense graph*): E gần V²; ma trận kề có thể thuận tiện và chi phí bộ nhớ O(V²) không quá chênh lệch so với số cạnh.

Không có một ngưỡng mật độ duy nhất áp dụng cho mọi hệ thống. Kích thước phần tử, cache, ngôn ngữ, kiểu truy vấn và cách cài đặt cũng ảnh hưởng lựa chọn.

## 13. Cài đặt danh sách kề bằng Python

Ví dụ dưới đây hỗ trợ cả đồ thị có hướng/vô hướng và có trọng số/không trọng số. Đỉnh được đánh số từ 0 tới n−1.

~~~python
def build_adjacency_list(n, edges, *, directed=False, weighted=False):
    adj = [[] for _ in range(n)]

    for edge in edges:
        if weighted:
            u, v, weight = edge
            adj[u].append((v, weight))
            if not directed:
                adj[v].append((u, weight))
        else:
            u, v = edge
            adj[u].append(v)
            if not directed:
                adj[v].append(u)

    return adj


# Directed, unweighted:
directed_unweighted = build_adjacency_list(
    3,
    [(0, 1), (0, 2), (2, 1)],
    directed=True,
    weighted=False,
)
assert directed_unweighted == [[1, 2], [], [1]]


# Undirected, unweighted:
undirected_unweighted = build_adjacency_list(
    3,
    [(0, 1), (0, 2)],
)
assert undirected_unweighted == [[1, 2], [0], [0]]


# Directed, weighted:
directed_weighted = build_adjacency_list(
    3,
    [(0, 1, 5), (0, 2, 2), (2, 1, 4)],
    directed=True,
    weighted=True,
)
assert directed_weighted[0] == [(1, 5), (2, 2)]


# Undirected, weighted:
undirected_weighted = build_adjacency_list(
    3,
    [(0, 1, 5), (0, 2, 2)],
    weighted=True,
)
assert undirected_weighted[1] == [(0, 5)]
assert undirected_weighted[0] == [(1, 5), (2, 2)]
~~~

### Đọc mã theo quy tắc cạnh

- Với đồ thị có hướng, chỉ thêm v vào danh sách của u.
- Với đồ thị vô hướng, thêm cả v vào danh sách u và u vào danh sách v.
- Với đồ thị có trọng số, mỗi entry là cặp `(neighbor, weight)`.
- Với đồ thị không trọng số, mỗi entry chỉ là neighbor.

Hàm giả định đầu vào hợp lệ và không tự loại bỏ cạnh trùng. Nếu cần đồ thị đơn, hãy kiểm tra duplicate khi thêm cạnh. Nếu cần multigraph, giữ các entry trùng để phân biệt nhiều cạnh.

## 14. Cài đặt ma trận kề bằng Python

Với ma trận không trọng số, dùng Boolean để thể hiện có/không có cạnh:

~~~python
def build_unweighted_matrix(n, edges, *, directed=False):
    matrix = [[False] * n for _ in range(n)]

    for u, v in edges:
        matrix[u][v] = True
        if not directed:
            matrix[v][u] = True

    return matrix


matrix = build_unweighted_matrix(
    3,
    [(0, 1), (0, 2), (2, 1)],
    directed=True,
)
assert matrix[0][1] is True
assert matrix[1][0] is False
~~~

Với ma trận trọng số, dùng `None` để biểu diễn không có cạnh:

~~~python
def build_weighted_matrix(n, edges, *, directed=False):
    matrix = [[None] * n for _ in range(n)]

    for u, v, weight in edges:
        matrix[u][v] = weight
        if not directed:
            matrix[v][u] = weight

    return matrix


weighted_matrix = build_weighted_matrix(
    3,
    [(0, 1, 5), (0, 2, 0)],
    directed=True,
)
assert weighted_matrix[0][1] == 5
assert weighted_matrix[0][2] == 0
assert weighted_matrix[1][0] is None
~~~

Đoạn mã ma trận giả định đồ thị đơn hoặc mỗi cặp đỉnh chỉ có một trọng số cần lưu. Nếu có cạnh song song, cần quyết định lưu danh sách trọng số trong mỗi ô hay gộp theo quy tắc nghiệp vụ như min, max hoặc tổng. Không được ghi đè tùy tiện nếu mỗi cạnh là một đối tượng riêng.

## 15. Chọn thuật toán theo loại đồ thị

Cách phân loại đồ thị ảnh hưởng trực tiếp tới thuật toán:

| Bài toán | Đồ thị/điều kiện | Thuật toán thường dùng |
|---|---|---|
| Duyệt thành phần/kết nối | Có hướng hoặc vô hướng | BFS hoặc DFS |
| Đường đi ít cạnh nhất | Không trọng số | BFS |
| Đường đi chi phí nhỏ nhất | Có trọng số không âm | Dijkstra |
| Đường đi có cạnh âm | Có trọng số có thể âm | Bellman–Ford |
| Thứ tự công việc phụ thuộc | DAG có hướng | Topological sort |
| Cây khung nhỏ nhất | Đồ thị vô hướng có trọng số | Kruskal hoặc Prim |

### Vì sao BFS phù hợp với đồ thị không trọng số?

BFS duyệt theo từng lớp số cạnh tính từ nguồn. Vì mọi cạnh được xem là một bước có chi phí bằng nhau, đỉnh được gặp đầu tiên có số cạnh ít nhất. Với danh sách kề, BFS có thời gian O(V+E).

### Vì sao Dijkstra cần trọng số không âm?

Dijkstra chốt dần khoảng cách ngắn nhất của đỉnh có khoảng cách tạm thời nhỏ nhất. Lập luận này dựa trên việc đi thêm cạnh không làm tổng chi phí giảm. Cạnh âm có thể phá giả định đó; dùng Bellman–Ford hoặc thuật toán phù hợp khác khi có trọng số âm.

### Hướng cạnh thay đổi cách duyệt

Trong đồ thị có hướng, BFS/DFS chỉ đi theo cạnh ra từ đỉnh hiện tại. Nếu cần tìm các đỉnh có thể đi tới u, cần đồ thị đảo cạnh hoặc danh sách cạnh vào. Trong đồ thị vô hướng, danh sách kề thường đã chứa cả hai chiều.

## 16. Các lỗi thường gặp

1. **Cho rằng có hướng đồng nghĩa có trọng số:** hướng và trọng số là hai thuộc tính độc lập.
2. **Đảo cạnh có hướng:** u → v không tự tạo v → u.
3. **Lưu cạnh vô hướng một chiều:** danh sách kề thường phải cập nhật cả hai đầu.
4. **Nhầm không trọng số với trọng số 0:** cạnh có trọng số 0 vẫn tồn tại.
5. **Dùng 0 để biểu diễn không có cạnh trong weighted matrix:** có thể làm mất cạnh trọng số 0; dùng sentinel riêng.
6. **Coi ma trận có hướng là đối xứng:** chỉ ma trận của đồ thị vô hướng mới đối xứng theo quy ước chuẩn.
7. **Đếm bậc có hướng như bậc vô hướng:** cần phân biệt indegree và outdegree.
8. **Quên self-loop:** loop đóng góp 2 vào degree vô hướng, 1 vào indegree và 1 vào outdegree có hướng.
9. **Bỏ cạnh song song:** nếu mô hình là multigraph, không được tự loại duplicate.
10. **Ghi đè cạnh song song trong ma trận:** cần quy tắc lưu hoặc gộp rõ ràng.
11. **Dùng adjacency matrix cho đồ thị thưa lớn mà không cân nhắc bộ nhớ:** cần O(V²) ô.
12. **Dùng edge list để liệt kê láng giềng lặp lại:** có thể phải quét O(E) mỗi lần.
13. **Nói hash map lookup luôn O(1) worst-case:** thường là O(1) kỳ vọng, tùy implementation.
14. **Dùng BFS để tìm tổng trọng số nhỏ nhất trong weighted graph:** BFS tối ưu số cạnh, không tối ưu tổng trọng số tùy ý.
15. **Dùng Dijkstra với cạnh âm:** điều kiện không âm bị vi phạm.
16. **Cho rằng đường hai chiều luôn có cùng chi phí:** nếu chi phí khác theo chiều, mô hình bằng hai cạnh có hướng.

## 17. Bài tập tự kiểm tra

**Câu 1.** Phân biệt cạnh có hướng và cạnh vô hướng bằng ký hiệu tập hợp/cặp có thứ tự.

**Câu 2.** Một mạng xã hội lưu quan hệ “A theo dõi B”. Nên dùng đồ thị loại nào nếu không có điểm số cho quan hệ?

**Câu 3.** Một tuyến đường hai chiều có độ dài 8 km. Đồ thị nên là loại nào? Nếu thời gian đi A→B và B→A khác nhau thì nên thay đổi mô hình ra sao?

**Câu 4.** Đồ thị có hướng có 12 cạnh. Tổng indegree và tổng outdegree lần lượt bằng bao nhiêu?

**Câu 5.** Đồ thị vô hướng có 9 cạnh. Tổng bậc của tất cả đỉnh bằng bao nhiêu nếu tính self-loop theo quy ước chuẩn?

**Câu 6.** Một đỉnh có 3 cạnh đi vào, 2 cạnh đi ra và một self-loop. Indegree và outdegree của nó là bao nhiêu?

**Câu 7.** Vì sao weighted adjacency matrix nên dùng `None` thay vì 0 để biểu diễn không có cạnh?

**Câu 8.** Với đồ thị vô hướng có 5 đỉnh và 4 cạnh, danh sách kề lưu bao nhiêu entry láng giềng nếu không có self-loop và cạnh song song?

**Câu 9.** So sánh bộ nhớ adjacency list và adjacency matrix khi E=O(V).

**Câu 10.** Khi nào edge list là biểu diễn phù hợp hơn adjacency list?

**Câu 11.** Đồ thị không trọng số có thể dùng BFS để tìm đường đi ít cạnh nhất vì sao?

**Câu 12.** Vì sao Dijkstra không phù hợp khi có cạnh âm?

**Câu 13.** Một ma trận kề của đồ thị có hướng có bắt buộc đối xứng không? Nêu phản ví dụ.

**Câu 14.** Trong multigraph vô hướng, hai cạnh song song giữa u và v được tính thế nào vào degree của u và v?

### Gợi ý đáp án

1. Cạnh có hướng là cặp có thứ tự (u,v), không đồng nhất với (v,u); cạnh vô hướng là cặp không thứ tự {u,v}={v,u}.
2. Đồ thị có hướng, không trọng số: cạnh A→B biểu diễn việc A theo dõi B.
3. Đồ thị vô hướng, có trọng số. Nếu thời gian khác theo chiều, dùng hai cạnh có hướng A→B và B→A với trọng số riêng.
4. Tổng indegree = 12 và tổng outdegree = 12; mỗi cạnh đóng góp một lần vào mỗi tổng.
5. Tổng bậc = 2×9 = **18**; self-loop đóng góp hai vào bậc của đỉnh gắn loop.
6. Self-loop đóng góp một vào mỗi bán bậc: indegree = 4, outdegree = 3.
7. Vì 0 có thể là trọng số hợp lệ; `None` tách trạng thái “không có cạnh” khỏi cạnh có trọng số 0.
8. Mỗi cạnh vô hướng tạo hai entry, nên có **8 entry**.
9. Adjacency list O(V+E)=O(V) khi E=O(V); adjacency matrix O(V²).
10. Khi thuật toán xử lý toàn bộ cạnh hoặc sắp xếp cạnh, chẳng hạn Kruskal; edge list dùng O(E) bộ nhớ.
11. BFS duyệt theo số cạnh từ nguồn; mọi cạnh tương đương một bước nên lần đầu tới đỉnh cho đường ít cạnh nhất.
12. Cạnh âm có thể làm một đường đi mới giảm khoảng cách tới đỉnh đã được chốt, phá giả định tham lam của Dijkstra.
13. Không. Ví dụ có cạnh A→B nhưng không có B→A, khi đó A[A][B]=1 còn A[B][A]=0.
14. Mỗi cạnh song song được tính riêng; hai cạnh u—v đóng góp 2 vào degree(u) và 2 vào degree(v).

## Ghi nhớ

Đồ thị được mô tả bởi **G=(V,E)**. Hai trục phân loại độc lập: cạnh **có hướng/vô hướng** và **có trọng số/không trọng số**, tạo thành bốn tổ hợp. Cạnh có hướng là cặp có thứ tự; cạnh vô hướng là cặp không thứ tự. Trọng số biểu diễn chi phí hoặc thuộc tính cạnh; không trọng số không đồng nghĩa trọng số bằng 0.

Với đồ thị có hướng, dùng indegree và outdegree; tổng mỗi loại đều bằng |E|. Với đồ thị vô hướng, tổng degree bằng 2|E|. Self-loop và cạnh song song cần được xử lý theo quy ước rõ ràng.

Danh sách kề thường dùng O(V+E) bộ nhớ và phù hợp đồ thị thưa; ma trận kề dùng O(V²), kiểm tra cạnh O(1) và phù hợp đồ thị dày; danh sách cạnh dùng O(E), thuận tiện khi xử lý toàn bộ cạnh. Hãy chọn biểu diễn theo mật độ đồ thị và thao tác thường gặp. Đồng thời chọn thuật toán theo hướng cạnh và miền trọng số: BFS cho đường ít cạnh trên đồ thị không trọng số, Dijkstra cho trọng số không âm, và thuật toán khác khi có cạnh âm.
