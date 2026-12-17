# Phân tích kích thước mạng và độ phức tạp trước khi cài đặt

Một mô hình luồng đúng vẫn có thể không nộp được nếu tạo quá nhiều cung, dùng ma trận dung lượng quá lớn hoặc chọn thuật toán có số vòng lặp phụ thuộc vào một giá trị luồng rất lớn. Trong lập trình thi đấu, việc phân tích cần diễn ra **trước khi viết vòng lặp dựng mạng và thuật toán tìm luồng**.

Bài học này hướng dẫn chuyển ràng buộc đề thành số đỉnh, số cung, số bản ghi cung dư, ngân sách bộ nhớ và chi phí thời gian. Mục tiêu là có một quyết định cài đặt có căn cứ: giữ mô hình hiện tại, dùng thuật toán chuyên biệt, nén quan hệ hay phải tìm một mô hình khác.

## 1. Đầu ra của bước phân tích là gì?

Trước khi cài đặt, hãy lập một phiếu ngắn:

~~~text
Mô hình:
    Mỗi đỉnh biểu diễn gì?
    Mỗi loại cung biểu diễn gì?
    Một đơn vị luồng biểu diễn gì?

Kích thước:
    V = số đỉnh sau mọi biến đổi, kể cả nguồn và đích
    M = số cung có hướng được thêm vào mô hình
    R = số bản ghi cung dư thực sự lưu
    F = giá trị luồng hoặc lượng luồng cần gửi, nếu liên quan

Thuật toán:
    Điều kiện cấu trúc nào cho phép dùng nó?
    Chặn thời gian dùng V, M, F nào?
    Một bài kiểm tra khả thi được gọi bao nhiêu lần?

Bộ nhớ và số học:
    Biểu diễn cạnh, kích thước bản ghi
    Các mảng theo đỉnh, hàng đợi, heap và dữ liệu đầu vào giữ lại
    Kiểu dữ liệu cho chỉ số, dung lượng, tổng luồng và chi phí

Quyết định:
    Phương án khả thi nào được chọn?
    Giả định nào còn phải đo trên môi trường tương đương hệ thống chấm?
~~~

Không cần biến phiếu này thành một tài liệu dài trong lúc thi. Vài dòng công thức đúng thường giúp tránh hàng chục phút sửa một mô hình vốn không thể vừa giới hạn.

Phân tích cũng phải bao gồm các bước nằm ngoài hàm maxFlow: sinh cạnh, sắp xếp trọng số, dựng lại mạng cho mỗi ngưỡng, khôi phục lời giải và xuất kết quả. Một thuật toán tìm luồng nhanh không bù được cho bước tạo hàng tỷ cặp ứng viên.

## 2. Phân biệt dữ liệu gốc, mạng mô hình và mạng dư

### 2.1. Ba lớp kích thước khác nhau

Giả sử đề cho n đối tượng và q quan hệ. Điều đó chưa có nghĩa mạng sẽ có n đỉnh và q cung:

- Một đối tượng có thể tách thành hai đỉnh để giới hạn năng lực qua đỉnh.
- Một trạng thái có thể được nhân lên theo thời gian.
- Một quan hệ vô hướng có thể sinh hai cung có hướng.
- Một quan hệ giữa hai tập có thể sinh rất nhiều cặp.
- Nguồn, đích và các đỉnh phụ phải được cộng thêm.

Trong bài này:

| Ký hiệu | Ý nghĩa |
|---|---|
| n, q và các tham số đề bài | Quy mô dữ liệu trước khi xây mô hình |
| V | Số đỉnh của mạng cuối cùng, kể cả đỉnh phụ |
| M | Số cung mô hình có hướng; tương ứng số lần gọi addEdge nếu mỗi lần thêm một cung có hướng |
| R | Số bản ghi cạnh/cung lưu cho mạng dư |
| F | Giá trị luồng tối ưu hoặc lượng luồng mục tiêu tùy bài toán |
| A | Số lần tăng luồng thực tế của một thuật toán tăng đường |

Đây là quy ước để tránh dùng cùng chữ E cho nhiều đối tượng. Trong tài liệu thuật toán, E thường chỉ số cạnh hoặc cung của đồ thị đang xét; khi áp dụng công thức, hãy chuyển E về M của mạng đã dựng, không về số quan hệ q của đề.

### 2.2. Một cung mô hình thường cần hai bản ghi

Với mỗi cung u → v có dung lượng c, cách cài đặt mạng dư phổ biến lưu:

~~~text
bản ghi thuận: u -> v, dung lượng dư ban đầu c
bản ghi ngược: v -> u, dung lượng dư ban đầu 0
~~~

Khi gửi x đơn vị qua cung thuận, dung lượng dư thuận giảm x, còn dung lượng dư ngược tăng x. Bản ghi ngược cho phép thu hồi một quyết định gửi luồng trước đó.

Nếu mỗi lần addEdge thêm đúng hai bản ghi thì:

~~~text
R = 2M
~~~

Bản ghi ngược vẫn chiếm bộ nhớ ngay cả khi dung lượng dư hiện tại bằng 0. Vì vậy, đếm riêng những cung đang có dung lượng dương không đủ để tính dung lượng mảng lưu cạnh.

Một cặp cung mô hình u → v và v → u là hai cung độc lập. Với kiểu thêm cạnh trên, chúng sinh **bốn** bản ghi, không phải hai. Cung ngược của u → v không thay thế cho cung mô hình v → u, vì hai cung có vai trò và dung lượng ban đầu khác nhau.

Hệ số 2 không đổi bậc O(M), nhưng có thể quyết định việc một mảng cạnh vừa hay vượt bộ nhớ. Nếu thư viện dùng biểu diễn khác, phải đếm theo thư viện đó; không suy R = 2M cho mọi chương trình.

### 2.3. Quan hệ vô hướng cần diễn giải theo đề

Một đường nối cho phép truyền theo hai chiều với năng lực c cho mỗi chiều có thể được mô hình bằng hai cung dung lượng c:

~~~text
addEdge(u, v, c)
addEdge(v, u, c)
~~~

Nếu có q đường như vậy, riêng nhóm này tạo M = 2q và R = 4q.

Tuy nhiên, “dung lượng c của một đường vô hướng” có thể là ràng buộc khác tùy đề, đặc biệt khi hai chiều chia sẻ tài nguyên hoặc có chi phí. Phải chứng minh mô hình trước rồi mới đếm. Không chọn số lần addEdge chỉ vì dữ liệu được gọi là đường vô hướng.

## 3. Đếm theo từng loại đỉnh và cung

Cách ít bỏ sót nhất là lập bảng cho từng vòng lặp xây mạng. Mỗi hàng phải tương ứng một nhóm đỉnh hoặc một nhóm lần gọi addEdge.

### 3.1. Ghép cặp hai phía thông thường

Có a đối tượng trái, b đối tượng phải và k cặp hợp lệ. Mỗi đối tượng được dùng tối đa một lần. Mạng gồm:

~~~text
s -> Li              a cung
Li -> Rj             k cung hợp lệ
Rj -> t              b cung
~~~

Tất cả các cung trên có dung lượng 1. Khi đó:

~~~text
V = a + b + 2
M = a + b + k
R = 2(a + b + k)
F <= min(a, b)
~~~

Ví dụ a = b = 50 000, k = 400 000:

~~~text
V = 100 002
M = 500 000
R = 1 000 000
F <= 50 000
~~~

Dù input có 400 000 cặp, chương trình luồng cần một triệu bản ghi dư. Ngược lại, nếu dùng Hopcroft–Karp trực tiếp, có thể chỉ lưu k láng giềng từ trái sang phải cùng các mảng ghép cặp và phân lớp. Hai cách giải cùng bài toán có ngân sách lưu trữ khác nhau.

Nếu quan hệ hợp lệ không được cho sẵn mà phải xét mọi cặp trái–phải, riêng việc sinh quan hệ có thể cần a × b lần kiểm tra. Với a = b = 50 000, con số đó là 2 500 000 000, ngay cả khi số cặp hợp lệ cuối cùng ít. Phải tính chi phí sinh cạnh riêng với chi phí giải trên k cạnh đã có.

### 3.2. Tách đỉnh để giới hạn năng lực qua đỉnh

Cho đồ thị có n đỉnh và q cung có hướng. Giả sử tách **mọi đỉnh** v thành vin, vout, thêm cung:

~~~text
vin -> vout
~~~

với dung lượng là năng lực của v. Mỗi cung gốc u → v chuyển thành:

~~~text
uout -> vin
~~~

Nếu dùng nguồn là sin và đích là tout, không thêm nguồn/đích ngoài, và năng lực qua s, t cũng thuộc ràng buộc, ta có:

~~~text
V = 2n
M = n + q
R = 2(n + q)
~~~

Nếu chỉ tách p đỉnh trong n đỉnh, không thêm cung nối nguồn/đích khác:

~~~text
V = n + p
M = q + p
~~~

Công thức phải khớp với cách đánh số và cách nối thật. Nhiều đề không giới hạn năng lực của nguồn và đích; khi đó có thể không tách hai đỉnh ấy hoặc nối khác. Không dùng máy móc công thức 2n, n + q cho một cài đặt có thêm siêu nguồn, siêu đích và các cung nối ngoài.

Với dữ liệu vô hướng được biến thành hai cung mỗi quan hệ, q trong công thức phải là **số cung có hướng sau chuyển đổi**, hoặc viết rõ M = n + 2q nếu q vẫn là số quan hệ vô hướng.

### 3.3. Mở rộng theo thời gian

Có n vị trí, các thời điểm 0, 1, ..., H và q chuyển động có hướng được phép trong một bước. Tạo đỉnh (v, h) cho vị trí v tại thời điểm h.

Giả sử:

- Mỗi chuyển động u → v được lặp ở tất cả H khoảng thời gian, từ (u, h) sang (v, h + 1).
- Mỗi vị trí có cung chờ từ (v, h) sang (v, h + 1).
- Thêm nguồn s, đích t.
- Có p cung từ s tới các vị trí xuất phát tại thời điểm 0.
- Có d cung từ các vị trí kết thúc tại thời điểm H tới t.
- Chưa tách đỉnh theo năng lực chiếm chỗ.

Khi đó:

~~~text
V = n(H + 1) + 2
M = Hq + Hn + p + d
  = H(q + n) + p + d
R = 2M
~~~

H là số khoảng thời gian; H + 1 là số lớp trạng thái. Nhầm hai con số này làm sai cả chỉ số lẫn số cung.

Ví dụ n = 1 000, q = 4 000, H = 100, p = d = 10:

~~~text
V = 101 002
M = 500 020
R = 1 000 040
~~~

Nếu H tăng từ 100 lên 10 000, số đỉnh và cung tăng gần 100 lần. Input gốc chỉ có vài nghìn quan hệ không có nghĩa mạng mở rộng sẽ nhỏ.

Nếu cho phép thoát ở mọi thời điểm và mỗi lớp có d vị trí đích, nhóm cung tới t có thể là d(H + 1), thay cho d. Nếu còn tách mỗi trạng thái thành vào/ra để giới hạn số người cùng ở một vị trí, cần cộng thêm n(H + 1) đỉnh và cùng số cung tách. Hãy đếm từ mô hình cụ thể, không dùng một công thức “mạng thời gian” duy nhất cho mọi đề.

### 3.4. Đồ thị lưới

Lưới r hàng, c cột có n = rc ô. Nếu nối hai chiều giữa các ô kề cạnh và không có ô bị chặn, số quan hệ vô hướng là:

~~~text
q = r(c - 1) + (r - 1)c
~~~

Số cung có hướng của nhóm kề là 2q. Thêm các cung nguồn, đích hoặc cung tách đỉnh sau đó.

Ví dụ lưới 1 000 × 1 000 có một triệu ô và:

~~~text
q = 1 998 000
2q = 3 996 000 cung có hướng
~~~

Nếu mỗi ô còn có một cung tách, riêng các nhóm này tạo gần năm triệu cung mô hình, tương ứng gần mười triệu bản ghi dư. “Mỗi ô chỉ có bốn láng giềng” đúng về bậc, nhưng số lượng thực vẫn lớn.

### 3.5. Các đỉnh và cung phụ khác

Một số phép biến đổi làm tăng mạng ở mức tuyến tính nhưng vẫn cần ghi vào bảng:

| Biến đổi | Phần tăng cần đếm |
|---|---|
| Thêm siêu nguồn nối p nguồn gốc | +1 đỉnh, +p cung |
| Thêm siêu đích nối d đích gốc | +1 đỉnh, +d cung |
| Tách p đỉnh | +p đỉnh, +p cung nội bộ |
| Thêm cặp cung cho q quan hệ hai chiều | +2q cung mô hình |
| Chạy bài toán với cận dưới bằng cân bằng đỉnh | Thường thêm hai đỉnh phụ và các cung bù theo mất cân bằng; đếm đúng số cung thực sự thêm |
| Thêm một cung từ đích về nguồn trong biến đổi circulation | +1 cung mô hình, do đó +2 bản ghi nếu dùng cặp thuận/ngược |

Không cần học thuộc mọi biến đổi để đếm. Chỉ cần mỗi lần tạo một đối tượng trong mô hình đều xuất hiện trong phiếu kích thước.

## 4. Độ phức tạp phải tính trên mạng sau biến đổi

### 4.1. Các chặn thông dụng và điều kiện áp dụng

Bảng dưới dùng M cho số cung mô hình của mạng luồng. Với đồ thị matching trực tiếp, dùng k cạnh hợp lệ và Vb = a + b.

| Thuật toán | Chặn thời gian thường dùng | Điểm phải kiểm tra |
|---|---|---|
| Ford–Fulkerson tìm một đường mỗi lần, dung lượng nguyên | O(MF) trong cách viết quen thuộc khi chi phí duyệt mỗi đường là O(M) | F có thể rất lớn so với độ dài biểu diễn input |
| Edmonds–Karp | O(VM²) | BFS tìm đường ngắn nhất theo số cung; không phụ thuộc giá trị số của dung lượng |
| Dinic tổng quát | O(V²M) | Có BFS phân lớp và cơ chế cung hiện hành đúng |
| Dinic trên unit network | O(M√V) | Phải thỏa cấu trúc unit network, không chỉ thấy vài cung dung lượng 1 |
| Hopcroft–Karp | O((Vb + k)√(Vb + 1)) là cách ghi an toàn kể cả nhiều đỉnh cô lập | Chỉ giải matching hai phía không trọng số, mỗi đỉnh dùng tối đa một lần |
| Tăng đường ngắn nhất cho luồng chi phí nhỏ nhất, dùng thế năng và Dijkstra | Chi phí khởi tạo thế năng + chi phí mỗi lần tìm đường nhân số lần tăng A | Cần thỏa điều kiện của thuật toán về thế năng và chu trình chi phí âm |

Các chặn Edmonds–Karp và Ford–Fulkerson được trình bày trong [CP-Algorithms — Maximum flow](https://cp-algorithms.com/graph/edmonds_karp.html). Chặn Dinic tổng quát và unit network được trình bày trong [CP-Algorithms — Dinic](https://cp-algorithms.com/graph/dinic.html). Với matching, [Princeton — HopcroftKarp](https://algs4.cs.princeton.edu/code/javadoc/edu/princeton/cs/algs4/HopcroftKarp.html) ghi cả phần V + E trong chặn thời gian.

Các công thức thường bỏ qua chi phí khởi tạo, xóa mảng theo V khi mạng có nhiều đỉnh cô lập. Nếu một lượt tìm đường dùng O(V + M), hãy giữ phần V khi tính ngân sách cụ thể. Không kết luận thời gian bằng 0 khi M = 0 chỉ vì biểu thức rút gọn chứa M.

Đây là chặn tiệm cận, không phải phép đổi trực tiếp ra giây. Một biểu thức lớn báo cần xem xét kỹ; một biểu thức nhỏ vẫn cần đối chiếu cấu trúc dữ liệu, kiểu số và môi trường chạy.

### 4.2. Unit network khác với mọi cung có dung lượng 1

Trong định nghĩa dùng cho chặn Dinic O(M√V), mỗi đỉnh ngoài s, t có **một cung vào duy nhất dung lượng 1 hoặc một cung ra duy nhất dung lượng 1**.

Mạng matching hai phía chuẩn có tính chất này:

- Mỗi đỉnh trái chỉ có một cung vào từ s, dung lượng 1.
- Mỗi đỉnh phải chỉ có một cung ra tới t, dung lượng 1.

Một mạng có tất cả cung dung lượng 1 nhưng mỗi đỉnh đều có nhiều cung vào và nhiều cung ra không tự động là unit network theo định nghĩa đó. Với mạng mọi dung lượng bằng 1, còn có các chặn chuyên biệt như O(M√M) và O(MV^(2/3)); không thay chúng bằng O(M√V) khi chưa chứng minh điều kiện mạnh hơn. [Phân biệt hai trường hợp trong tài liệu Dinic](https://cp-algorithms.com/graph/dinic.html).

Sau một phép nén đồ thị, các đỉnh trung gian mới có thể phá điều kiện cấu trúc từng dùng. Do đó phải xác nhận lại chặn chuyên biệt trên **mạng mới**, dù bài toán ban đầu trông giống matching.

### 4.3. Giá trị luồng không phải số vòng lặp của mọi thuật toán

Nếu F = 10^12, Ford–Fulkerson có chặn O(MF) quá yếu để bảo đảm nhanh. Nhưng điều đó không có nghĩa mọi thuật toán đều phải thực hiện 10^12 vòng lặp.

Một đường có nút thắt 10^12 có thể nhận toàn bộ lượng ấy trong một lần tăng. Edmonds–Karp và Dinic có các chặn tổng quát không chứa F. Ngược lại, một mạng có rất nhiều đường với nút thắt 1 có thể buộc phương pháp tăng từng đường phải thực hiện nhiều lần.

Phân biệt:

~~~text
F: tổng lượng luồng
A: số lần tìm và tăng một đường
x_i: lượng tăng lần thứ i

F = tổng x_i, nếu bắt đầu từ luồng 0 và chỉ tăng giá trị s-t
~~~

Với dung lượng nguyên và mỗi lần tăng ít nhất 1, A <= F; nhưng A không nhất thiết bằng F. Trong mạng matching, mỗi đường tăng chỉ thêm một cặp, nên cách tìm từng đường có thể cần đến F lần thành công.

### 4.4. Chi phí của luồng chi phí nhỏ nhất

Với một thuật toán tăng đường ngắn nhất dùng heap nhị phân và thế năng hợp lệ, một cách ghi ngân sách là:

~~~text
T = T_khởi_tạo + A × O((V + M) log V)
~~~

Nếu cần Bellman–Ford để tính thế năng ban đầu, phần khởi tạo có thể là O(VM). Nếu mọi chi phí cung có dung lượng dương ban đầu không âm, thế năng 0 có thể là khởi tạo hợp lệ cho biến thể tương ứng. Phải xem đúng cài đặt và giả định về chu trình chi phí âm; bảng ngân sách không thay thế điều kiện đúng của thuật toán.

Với luồng nguyên, A <= F cho cách tăng đường tiêu chuẩn, dẫn tới chặn thường gặp O(VM + FM log V) khi bỏ qua các hạng theo V không chi phối. Chính sự phụ thuộc F khiến việc dùng thuật toán này cho nhu cầu cực lớn cần được xem xét kỹ. [CP-Algorithms — Minimum-cost flow](https://cp-algorithms.com/graph/min_cost_flow.html).

Không thay Dijkstra bằng SPFA rồi coi mỗi lượt chắc chắn tuyến tính. SPFA không có bảo đảm thời gian O(M) cho mọi input. Nếu cần một bảo đảm, phải phân tích thuật toán tìm đường thực sự được dùng.

## 5. Đọc Big-O thành một quyết định thực tế

### 5.1. Thay tham số sau biến đổi

Giả sử mạng cuối có V = 2 000, M = 20 000:

~~~text
VM²  = 8 × 10^11
V²M  = 8 × 10^10
M√V  ≈ 8,94 × 10^5
~~~

Các giá trị trên chỉ là **độ lớn của biểu thức chặn**, không phải số lệnh hoặc thời gian đã đo. Đặc biệt, hàng M√V chỉ được dùng nếu mạng thỏa điều kiện tương ứng; không được chọn hàng nhỏ nhất rồi gán cho một mạng bất kỳ.

Dinic thường chạy tốt hơn chặn xấu nhất trên nhiều loại dữ liệu, nhưng “thường nhanh” không chứng minh một giới hạn chặt. Nếu mạng quá lớn và không có cấu trúc thuận lợi, cần tìm mô hình khác hoặc một phân tích mạnh hơn; không mặc định đổi tên thuật toán là đủ.

### 5.2. Tính cả số lần gọi thuật toán

Một bài kiểm tra khả thi giá Tsolve chưa phải lời giải hoàn chỉnh nếu cần gọi B lần:

~~~text
Ttotal = Ttiền_xử_lý + Σ(Tdựng_i + Tsolve_i) + Tkhôi_phục
~~~

Với tìm kiếm nhị phân trên W giá trị phân biệt, B có bậc O(log W). Nếu mỗi lần dựng lại cùng quy mô mạng:

~~~text
Ttotal = O(Ttiền_xử_lý + log W × (Tdựng + Tsolve))
~~~

Nếu các mạng có kích thước khác nhau theo ngưỡng, có thể dùng kích thước lớn nhất để có chặn trên an toàn; khi cần ước lượng sát hơn, cộng riêng từng lượt dự kiến.

Không nhân bộ nhớ với B nếu xử lý từng mạng rồi hủy hoàn toàn trước mạng sau. Tuy nhiên, nếu giữ nhiều bản sao hoặc luồng còn sống qua các vòng lặp, bộ nhớ đỉnh có thể tăng theo số bản lưu.

### 5.3. Nhiều bộ test

Giới hạn thường có thể ở dạng:

~~~text
T <= ...
Σn <= ...
Σm <= ...
~~~

Phải tận dụng đúng tổng được đề cho. Nếu chỉ có tổng số cung bị chặn mà số đỉnh mỗi test vẫn lớn, khởi tạo một mảng kích thước cực đại cho mọi test có thể tốn đáng kể.

Với hàm chi phí phi tuyến như V²M, không chỉ thay tổng V và tổng M rồi coi đó là chi phí chính xác. Cần cộng chi phí các test hoặc lập chặn trên hợp lệ từ các giới hạn. Đồng thời tính chi phí dọn mạng, xóa mảng và đọc input.

## 6. Ước lượng bộ nhớ từ biểu diễn thật

### 6.1. Không lấy O(V + M) làm đáp án cuối cùng

Hai chương trình đều dùng O(V + M) nhưng có thể chênh nhau nhiều lần về bộ nhớ. Một bản ghi có thể lưu:

- Đỉnh đến.
- Chỉ số bản ghi ngược hoặc chỉ số liên kết kế tiếp.
- Dung lượng dư, hoặc cả dung lượng ban đầu và luồng.
- Chi phí, mã cạnh input, cờ phụ.

Dung lượng từng trường, padding, capacity của container và các bản sao input đều cần được tính.

Một biểu diễn thường gặp là danh sách bản ghi toàn cục, với hai bản ghi thuận/ngược đặt liên tiếp:

~~~cpp
#include <cstdint>
#include <vector>
using namespace std;

struct Edge {
    int to;
    int64_t residual;
};

vector<Edge> edges;       // Hai ban ghi lien tiep tao thanh mot cap.
vector<vector<int>> adj; // Moi phan tu la chi so vao edges.
~~~

Với cách đặt chỉ số bắt đầu từ 0, bản ghi ngược của id có thể là id xor 1. Mỗi bản ghi edges xuất hiện một lần trong một danh sách adj, nên tổng số chỉ số kề bằng R.

Đây chỉ là một biểu diễn để tính ngân sách; một lớp dùng vector<Edge> riêng tại mỗi đỉnh và lưu rev có công thức khác. Không cộng cả hai cách lưu vào cùng một ngân sách trừ khi chương trình thực sự giữ cả hai.

### 6.2. Công thức cho danh sách cạnh toàn cục

Gọi:

~~~text
Sedge = sizeof(Edge)
Sint = sizeof(int)
Svec = sizeof(vector<int>)
Cedge = edges.capacity()
Cadj = tổng adj[v].capacity()
~~~

Nếu có ba mảng int theo đỉnh cho level, ptr và hàng đợi BFS dạng mảng, phần lưu trữ chính có thể ước lượng bằng:

~~~text
B ≈ Cedge × Sedge
  + Cadj × Sint
  + V × Svec
  + 3V × Sint
  + bộ nhớ input giữ lại
  + các cấu trúc phụ khác
~~~

Các đối tượng vector bên ngoài và một số biến có kích thước hằng số cũng tồn tại, nhưng thường không chi phối. Công thức chưa bao gồm đầy đủ overhead của bộ cấp phát và bộ nhớ runtime.

Nếu capacity được cấp vừa dữ liệu, thay Cedge = R và Cadj = R để có **mốc dữ liệu tối thiểu theo biểu diễn này**. Nếu chưa biết capacity, con số đó chưa phải đỉnh bộ nhớ chắc chắn của chương trình.

sizeof của struct có thể bao gồm padding, nên không cộng nhẩm 4 + 8 rồi khẳng định Edge luôn có 12 byte. Hãy dùng sizeof trên trình biên dịch tương ứng; chuẩn C++ không cố định kích thước vector bằng một con số chung cho mọi nền tảng. [cppreference — sizeof](https://en.cppreference.com/cpp/language/sizeof%C2%A0).

### 6.3. Ví dụ số với giả định công khai

Trở lại mạng matching:

~~~text
V = 100 002
M = 500 000
R = 1 000 000
~~~

Giả sử môi trường đang xét có:

~~~text
sizeof(int) = 4
sizeof(Edge) = 16
sizeof(vector<int>) = 24
~~~

Và giả sử các vùng chứa có capacity đúng bằng số phần tử cần:

| Thành phần | Phép tính | Byte |
|---|---:|---:|
| Bản ghi cạnh | 1 000 000 × 16 | 16 000 000 |
| Chỉ số trong adj | 1 000 000 × 4 | 4 000 000 |
| Đối tượng danh sách kề | 100 002 × 24 | 2 400 048 |
| Ba mảng int theo đỉnh | 100 002 × 12 | 1 200 024 |
| Tổng các hàng trên | | 23 600 072 |

~~~text
23 600 072 / 1 048 576 ≈ 22,51 MiB
~~~

Nếu còn giữ 400 000 cặp input, mỗi cặp chiếm 8 byte theo môi trường giả định, cộng thêm 3 200 000 byte. Tổng các phần đã đếm trở thành khoảng 25,56 MiB.

Đây **chưa phải số bộ nhớ tiến trình đã đo**. Còn capacity thừa, bộ cấp phát cho nhiều danh sách nhỏ, stack, thư viện, buffer input/output và phần tạm khi tăng vùng chứa. Với giới hạn 32 MiB, khoảng còn lại đủ hẹp để phải xem xét cẩn thận; với giới hạn lớn hơn, vẫn phải đối chiếu cách cài đặt thực tế.

Nếu thêm một trường chi phí hoặc lưu cả cap và flow làm sizeof(Edge) tăng từ 16 lên 24, riêng một triệu bản ghi đã tăng thêm 8 000 000 byte. Không mang nguyên một template đầy trường sang bài chỉ cần dung lượng dư mà không kiểm tra chi phí lưu trữ.


### 6.4. Capacity, bộ nhớ tạm và thời điểm đạt đỉnh

size() là số phần tử đang dùng; capacity() là số phần tử vùng nhớ hiện cấp có thể chứa. Sau nhiều lần push_back, capacity có thể lớn hơn size. Khi phải cấp vùng mới, vùng cũ và mới có thể cùng tồn tại trong quá trình di chuyển, làm đỉnh bộ nhớ cao hơn kích thước dữ liệu cuối.

reserve giúp tránh các lần tăng vùng chứa khi biết số lượng cần, nhưng không làm size tăng và không cho phép truy cập phần tử chưa được tạo. Không có một hệ số tăng capacity chung được bảo đảm cho mọi thư viện C++. [cppreference — vector](https://en.cppreference.com/cpp/container/vector), [vector::reserve](https://en.cppreference.com/cpp/container/vector/reserve).

Với danh sách cạnh toàn cục, có thể dự kiến:

~~~cpp
edges.reserve(2 * expectedModelArcs);
~~~

Nhưng phép nhân phải dùng kiểu đủ rộng và expectedModelArcs phải hợp lệ; reserve một con số đã tràn không khắc phục được lỗi đếm.

Để reserve riêng adj[v], cần biết bậc lưu của từng đỉnh. Mỗi cung mô hình u → v thêm một chỉ số vào adj[u] và một chỉ số vào adj[v]. Vì vậy, bậc cần cấp cho danh sách dư gồm cả cung thuận lẫn cung ngược, không chỉ bậc ra của đồ thị mô hình.

Nếu phải lưu input để đếm bậc trước rồi mới dựng mạng, phần input ấy cũng có mặt tại thời điểm dựng mạng. Nếu quan hệ có thể sinh lại từ dữ liệu gọn, có thể duyệt hai lần thay cho lưu toàn bộ cạnh; lúc đó đổi thêm thời gian sinh cạnh để giảm bộ nhớ.

Hãy vẽ thời điểm tồn tại của các cấu trúc khi ngân sách hẹp:

~~~text
đọc input:
    dữ liệu gốc

dựng mạng:
    dữ liệu gốc + cạnh dư + danh sách kề + bộ đếm bậc

chạy thuật toán:
    mạng + level/ptr/queue + các cấu trúc còn giữ

khôi phục:
    mạng + ánh xạ cạnh gốc + kết quả
~~~

Giải phóng một vector bằng clear() không có nghĩa capacity đã được trả lại. Nếu cần hạ đỉnh bộ nhớ, phải thiết kế vòng đời dữ liệu và kiểm tra hành vi giải phóng thực tế; không chỉ nhìn số phần tử sau clear.

### 6.5. Biểu diễn mảng phẳng

Một lựa chọn khác là danh sách liên kết bằng chỉ số trong các mảng:

~~~text
head[V]
to[R]
next[R]
residual[R]
~~~

Với int 4 byte và int64_t 8 byte, phần cạnh chiếm:

~~~text
R × (4 + 4 + 8) = 16R byte
~~~

Thêm head và ba mảng int level, ptr, queue:

~~~text
B_chính ≈ 16R + 16V byte
~~~

Theo cùng giả định V = 100 002, R = 1 000 000, mốc này là 17 600 032 byte, khoảng 16,78 MiB. Nó tránh các đối tượng vector con và một mảng chỉ số kề riêng, nhưng dùng trường next trong mỗi bản ghi. Đây là một phép so sánh cho **hai biểu diễn cụ thể**, không phải kết luận mảng phẳng luôn tốt hơn về mọi mặt.

Cách lưu liên tiếp theo đoạn kề cũng có thể phù hợp nếu cấu trúc mạng được biết trước. Khi đổi cách lưu, phải giữ đúng liên kết bản ghi ngược và cách con trỏ cung hiện hành hoạt động. Tối ưu bộ nhớ chỉ hữu ích khi không làm sai cấu trúc mạng dư.

### 6.6. Ma trận dung lượng có thể là nút thắt

Ma trận V × V với mỗi phần tử 8 byte cần:

~~~text
B_matrix = 8V²
~~~

Ví dụ V = 10 000:

~~~text
8 × 10 000² = 800 000 000 byte ≈ 762,94 MiB
~~~

Đây mới chỉ là một ma trận. Nếu lưu thêm ma trận chi phí, luồng hoặc truy vết theo cặp, bộ nhớ còn tăng.

Ma trận có thể hợp lý với mạng nhỏ, dày và thuật toán được thiết kế tương ứng. Với mạng thưa hàng chục nghìn đỉnh, lưu theo số cung thường phù hợp hơn. Không thay danh sách kề bằng ma trận chỉ để việc truy cập capacity[u][v] thuận tiện.

Một ma trận cũng dễ làm mất thông tin cung song song khi ghi đè thay vì cộng đúng dung lượng. Nếu cần khôi phục cạnh riêng hoặc chi phí mỗi cung khác nhau, việc gộp theo cặp đỉnh còn có thể làm sai bài toán.

## 7. Chọn kiểu số từ chặn của toàn mạng

### 7.1. Dung lượng một cung khác tổng luồng

Giả sử mỗi cung có dung lượng không vượt C. Trong mạng chuẩn với nguồn s, một chặn trên cho giá trị luồng cực đại là tổng dung lượng các cung rời s. Tương tự, tổng dung lượng các cung vào t cũng là một chặn trên. Có thể lấy chặn nhỏ hơn:

~~~text
U = min(tổng dung lượng cung rời s,
        tổng dung lượng cung vào t)
F <= U
~~~

Đây là chặn trên, không khẳng định luôn có đủ đường để đạt U. Trong matching, có chặn mạnh hơn F <= min(a, b).

Ví dụ có 100 000 cung rời nguồn, mỗi cung dung lượng 10^9:

~~~text
U <= 10^14
~~~

Mỗi dung lượng riêng vừa kiểu số nguyên có dấu 32 bit thông dụng, nhưng biến tổng luồng cần kiểu rộng hơn. Các tổng trung gian khi tính chặn cũng phải dùng kiểu đủ rộng ngay từ đầu.

Không viết một phép nhân ở kiểu nhỏ rồi ép kết quả sang kiểu lớn sau đó:

~~~cpp
// Sai neu n va capacity deu la int va tich vuot mien int:
// int64_t bound = n * capacity;

// Khi cac toan hang da duoc xac nhan trong mien phu hop:
int64_t bound = int64_t(n) * capacity;
~~~

Việc ép sớm chỉ đủ nếu tích cuối cùng vẫn nằm trong miền int64_t. Với giới hạn lớn hơn, phải kiểm tra trước phép nhân hoặc dùng kiểu rộng hơn được môi trường hỗ trợ.

### 7.2. Giá trị “vô hạn” cần có căn cứ

Một cung “không giới hạn” trong mô hình thường chỉ cần không cản trở bất kỳ lượng luồng hữu ích nào. Nếu đã chứng minh F <= U, có thể đặt dung lượng cung đó bằng U cho mục đích truyền luồng.

Nếu cung lớn được dùng để mã hóa ràng buộc cấm cắt, cần phân tích thêm mục tiêu:

- Để chỉ bảo toàn **giá trị** min-cut khi đã có một lát cắt hợp lệ giá không quá U, dung lượng U có thể vẫn cho cùng giá trị tối ưu.
- Để bảo đảm **mọi lát cắt tối ưu được chọn** không cắt cung ràng buộc ấy, cần giá trị lớn hơn chặn của một phương án hợp lệ, chẳng hạn U + 1 khi U nguyên.

Phải bảo đảm U + 1 không tràn và một phương án hợp lệ hữu hạn thực sự tồn tại theo lập luận. Không chọn 10^18 chỉ vì nhiều template dùng số đó.

Dùng INF gần giá trị lớn nhất của kiểu rồi cộng khoảng cách hoặc chi phí có thể gây tràn. Với thuật toán đường đi ngắn, cần bỏ qua trạng thái khoảng cách INF trước khi cộng cạnh và có chặn cho khoảng cách hữu hạn.

### 7.3. Chi phí tích lũy và thế năng

Trong luồng chi phí nhỏ nhất, các đại lượng có thể bao gồm:

~~~text
cost[e]
distance[v]
potential[v]
deltaFlow × pathCost
totalCost
~~~

Ngay cả khi từng cost[e] vừa int32, khoảng cách của một đường và tổng chi phí có thể cần int64.

Ví dụ:

~~~text
F = 10^9
số cung trên một đường không quá 100
giá trị tuyệt đối mỗi chi phí không quá 10^6
~~~

Một phép ước lượng theo đường cho:

~~~text
|pathCost| <= 10^8
F × |pathCost| <= 10^17
~~~

Con số thứ hai vẫn vừa int64 có dấu thông dụng. Nếu đổi F thành 10^12, tích lên 10^20 và không còn vừa. Chặn theo đường chỉ dùng khi cấu trúc lời giải và cách thuật toán xử lý chu trình đã cho phép lập luận đó; nếu cần chặn rộng theo mọi cung, có thể xét tổng cap[e] × |cost[e]| của các cung mô hình hữu hạn.

Thế năng và chi phí giảm có thể tạo các tổng, hiệu trung gian lớn hơn một trường chi phí đơn lẻ. Do đó cần xem cả biểu thức thực hiện trong code, không chỉ miền giá trị input.

### 7.4. Chỉ số cũng có thể tràn

Nếu lưu id của từng bản ghi trong int, phải bảo đảm R và phép tính id nằm trong miền biểu diễn. Với cặp bản ghi dùng id xor 1, cả hai chỉ số đều phải hợp lệ.

Các biểu thức dễ bị bỏ sót:

~~~text
2M
n(H + 1)
a × b
row × numberOfColumns + column
offset + localIndex
capacity × sizeof(Edge)
~~~

Dùng size_t để chỉ số hóa vùng chứa không tự động chứng minh bộ nhớ có thể cấp. Một số lượng có thể vừa miền size_t nhưng lớn hơn rất nhiều giới hạn bộ nhớ của hệ thống chấm.

## 8. Một công cụ nhỏ để tính ngân sách trước khi cấp phát

Đoạn C++17 dưới đây **chỉ tính kích thước** cho mạng matching a bên trái, b bên phải và k cặp hợp lệ. Nó không dựng cạnh và không giải matching.

Chương trình dùng cùng biểu diễn Edge toàn cục ở phần bộ nhớ. Các phép cộng và nhân trên uint64_t được kiểm tra tràn. Kết quả bytes là mốc bộ nhớ cho các phần liệt kê, với giả định capacity vừa số phần tử; không phải cam kết về RSS của tiến trình.

~~~cpp
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <vector>
using namespace std;

struct Edge {
    int to;
    int64_t residual;
};

bool checkedAdd(uint64_t x, uint64_t y, uint64_t& out) {
    if (y > numeric_limits<uint64_t>::max() - x) {
        return false;
    }
    out = x + y;
    return true;
}

bool checkedMultiply(uint64_t x, uint64_t y, uint64_t& out) {
    if (x != 0 && y > numeric_limits<uint64_t>::max() / x) {
        return false;
    }
    out = x * y;
    return true;
}

int main() {
    // Tien dieu kien: input la ba so nguyen khong am hop le.
    uint64_t a, b, k;
    if (!(cin >> a >> b >> k)) {
        return 0;
    }

    uint64_t sides, vertices, modelArcs, residualRecords;
    bool countOk = checkedAdd(a, b, sides);
    if (countOk) {
        countOk = checkedAdd(sides, 2, vertices);
    }
    if (countOk) {
        countOk = checkedAdd(sides, k, modelArcs);
    }
    if (countOk) {
        countOk = checkedMultiply(modelArcs, 2, residualRecords);
    }

    if (!countOk) {
        cout << "COUNT_OVERFLOW\n";
        return 0;
    }

    uint64_t bytes = 0;
    auto includeArray = [&](uint64_t count,
                            uint64_t elementSize) -> bool {
        uint64_t term, newTotal;
        if (!checkedMultiply(count, elementSize, term)) {
            return false;
        }
        if (!checkedAdd(bytes, term, newTotal)) {
            return false;
        }
        bytes = newTotal;
        return true;
    };

    bool memoryOk = includeArray(residualRecords, sizeof(Edge));
    if (memoryOk) {
        memoryOk = includeArray(residualRecords, sizeof(int));
    }
    if (memoryOk) {
        memoryOk = includeArray(vertices, sizeof(vector<int>));
    }
    for (int i = 0; i < 3 && memoryOk; ++i) {
        memoryOk = includeArray(vertices, sizeof(int));
    }

    cout << "V " << vertices << '\n';
    cout << "M " << modelArcs << '\n';
    cout << "R " << residualRecords << '\n';
    cout << "sizeof_Edge " << sizeof(Edge) << '\n';
    cout << "sizeof_int " << sizeof(int) << '\n';
    cout << "sizeof_vector_int " << sizeof(vector<int>) << '\n';

    // Quy uoc bao thu: so dinh va so ban ghi deu phai vua int.
    uint64_t indexLimit =
        static_cast<uint64_t>(numeric_limits<int>::max());

    bool intIndexBudgetOk =
        vertices <= indexLimit && residualRecords <= indexLimit;

    cout << "int_index_budget "
         << (intIndexBudgetOk ? "OK" : "REVIEW") << '\n';

    if (!memoryOk) {
        cout << "BYTE_COUNT_OVERFLOW\n";
        return 0;
    }

    cout << "listed_bytes " << bytes << '\n';
    cout << fixed << setprecision(2)
         << "listed_MiB "
         << static_cast<long double>(bytes) / 1048576.0L
         << '\n';
}
~~~

Với input 50 000, 50 000, 400 000 và các sizeof giả định trước đó, kết quả kỳ vọng có V = 100 002, M = 500 000, R = 1 000 000 và listed_bytes = 23 600 072. Đó là phép đối chiếu theo công thức; không phải báo cáo đã chạy đoạn code.

Cờ int_index_budget chỉ là kiểm tra bảo thủ theo số lượng. Một cài đặt cụ thể còn có biểu thức đánh số riêng, chẳng hạn dùng id bắt đầu từ 1, cộng offset hoặc dùng sentinel; phải kiểm tra các biểu thức ấy. Chương trình cũng chưa đếm input giữ lại, overhead cấp phát, capacity dư, stack hay heap của thuật toán chi phí nhỏ nhất.

Điểm hữu ích của một công cụ như vậy là phát hiện quy mô bất khả thi **trước khi cấp phát**. Không cần cố dựng một đồ thị vài tỷ cung chỉ để biết rằng nó vượt ngân sách.

## 9. Khi số cung quá lớn: thay đổi cách biểu diễn quan hệ

### 9.1. Đừng tạo mọi cặp nếu dữ liệu có cấu trúc

Giả sử a = b = 100 000 và mỗi đối tượng trái nối tới gần như mọi đối tượng phải:

~~~text
k ≈ a × b = 10^10
R ≈ 2 × 10^10
~~~

Chỉ 16 byte cho mỗi bản ghi dư đã cần khoảng 320 tỷ byte, chưa tính danh sách kề. Đây là vấn đề quy mô mô hình; đổi từ vector sang mảng phẳng không thể giảm vài trăm GB xuống một ngân sách vài trăm MiB.

Cần xem quan hệ có được mô tả gọn hay không:

- Một đối tượng nối tới một đoạn liên tiếp.
- Nhiều đối tượng có cùng tập lựa chọn và có thể gộp mà vẫn giữ đúng ràng buộc.
- Tính tương thích được quyết định bằng thứ tự, khoảng cách hoặc một phép quét.
- Bài toán có lời giải tham lam, cấu trúc dữ liệu hoặc thuật toán matching chuyên biệt.

Mọi phép gộp phải bảo toàn điều kiện khả thi và mục tiêu. Cùng số cung ít hơn không đủ chứng minh mô hình tương đương.

### 9.2. Dùng dung lượng thay cho nhân bản đối tượng

Nếu một máy nhận tối đa c việc, thường chỉ cần một đỉnh máy với cung ra đích dung lượng c. Tạo c bản sao của máy có thể làm số đỉnh và các cạnh tương thích tăng theo c.

Ví dụ có b máy, máy j có hạn mức cj. Nếu mỗi việc được làm tối đa một lần và có k quan hệ việc–máy:

~~~text
V = a + b + 2
M = a + b + k
F <= min(a, tổng cj)
~~~

Không cần V tăng thành a + tổng cj + 2.

Tuy nhiên, các hạn mức lớn làm mạng không còn tự động là mạng matching đơn vị chuẩn. Không áp dụng Hopcroft–Karp nguyên bản rồi cho một đỉnh phải có nhiều bạn ghép trong cùng mảng mate. Cần thuật toán hoặc mô hình hỗ trợ hạn mức.

### 9.3. Nén kết nối theo đoạn bằng cây phân đoạn

Xét bài toán cụ thể:

- Có a công việc, mỗi việc cần một vị trí.
- Có b vị trí theo thứ tự 1..b, mỗi vị trí dùng tối đa một lần.
- Công việc i được chọn bất kỳ vị trí nào trong đoạn [li, ri].
- Chỉ cần tối đa số việc được bố trí, chưa có chi phí phụ thuộc từng cặp.

Cách trực tiếp thêm ri − li + 1 cung cho mỗi việc. Tổng k có thể bằng Θ(ab).

Một mạng nén có thể dùng cây nhị phân trên b lá:

1. Mỗi công việc là một đỉnh, nhận cung dung lượng 1 từ nguồn.
2. Mỗi nút cây biểu diễn một đoạn; cung đi từ nút cha xuống hai nút con.
3. Nối công việc tới các nút của phân hoạch chuẩn cho đoạn [li, ri].
4. Mỗi lá nối tới đích bằng cung dung lượng 1.
5. Cung nội bộ cây và cung nối công việc–đoạn có dung lượng đủ lớn, chẳng hạn a; cung nguồn–công việc vẫn giới hạn một đơn vị.

Một công việc chỉ có đường tới các lá thuộc đoạn cho phép. Chiều ngược lại, mỗi lựa chọn vị trí hợp lệ có thể đi qua nút đoạn chứa vị trí đó. Luồng nguyên vì thế mã hóa được việc bố trí; các cung nội bộ không làm nghẽn do đã có chặn tổng luồng a.

Với một cây đầy đủ theo nghĩa mỗi nút trong có đúng hai con và có b lá, cây có 2b − 1 nút và 2b − 2 cung cha–con. Gọi Q là tổng số cung từ các công việc tới các nút phân hoạch chuẩn:

~~~text
V = a + (2b - 1) + 2
  = a + 2b + 1

M = a + Q + (2b - 2) + b
  = a + Q + 3b - 2

Q = O(a log b) khi b >= 2
~~~

Đây là số **nút thực sự có trong đồ thị**. Một mảng cài cây kích thước 4b là vùng cấp phát phục vụ đánh chỉ số; nếu chương trình cũng cấp level và adj cho mọi chỉ số 0..4b, bộ nhớ theo đỉnh phải tính trên miền chỉ số đã cấp, không chỉ 2b − 1 nút được dùng.

Với a = b = 100 000, chiều cao cây không quá 17 cho cách chia cân bằng. Dùng chặn bảo thủ mỗi đoạn được phân thành không quá 2 × 17 + 1 = 35 nút:

~~~text
Q <= 3 500 000
V = 300 001
M <= 3 899 998
R <= 7 799 996
~~~

So với 10^10 quan hệ trực tiếp, quy mô đã giảm mạnh; nhưng gần 7,8 triệu bản ghi vẫn đáng kể. Theo biểu diễn toàn cục có 16 byte/bản ghi và 4 byte/chỉ số kề, riêng hai nhóm đó đã gần 156 triệu byte. Phải tiếp tục tính bộ nhớ và thời gian; “đã nén” chưa có nghĩa chắc chắn chạy vừa.

Các lưu ý quyết định:

- Cung cây hướng xuống để công việc chọn được lá trong đoạn. Đảo hoặc thêm cung tùy ý có thể mở đường tới vị trí không hợp lệ.
- Mạng nén có các đỉnh trung gian chia sẻ và cung dung lượng lớn; không mặc nhiên có chặn unit network của mạng matching ban đầu.
- Nếu chi phí phụ thuộc riêng vào từng cặp công việc–vị trí, việc cho mọi đường qua cây cùng chi phí có thể không còn tương đương.
- Khôi phục từng cặp cần phân rã luồng hoặc theo dõi đường tới lá; chỉ đếm giá trị luồng thì chưa có danh sách phân công.
- Một thuật toán riêng cho cấu trúc đoạn có thể phù hợp hơn luồng; nên xem xét trước khi chốt thiết kế.

### 9.4. Gộp cung song song có điều kiện

Với luồng cực đại không chi phí, các cung cùng hướng u → v có thể được gộp bằng cách cộng dung lượng nếu không cần phân biệt từng cung để phục vụ ràng buộc khác.

Nếu cần xuất lượng luồng trên từng cạnh input, phải có cách phân phối lại giá trị trên cung gộp sao cho không vượt dung lượng mỗi cạnh. Nếu có cận dưới, chi phí khác nhau, danh tính cạnh hoặc điều kiện riêng, không được gộp chỉ vì hai đầu mút giống nhau.

Tổng dung lượng khi gộp cũng có thể lớn hơn từng dung lượng gốc nhiều lần; kiểm tra kiểu số trước khi cộng.

### 9.5. Cắt bỏ phần không thể tham gia

Trong mạng s–t thông thường với dung lượng không âm, không yêu cầu cận dưới hay circulation riêng, có thể xét các cung dung lượng dương để tìm:

- Đỉnh tới được từ s.
- Đỉnh có đường tới t, bằng duyệt trên đồ thị đảo.

Đỉnh ngoài giao hai tập không nằm trên đường truyền s–t hữu ích trong mạng ban đầu. Bỏ phần đó có thể giảm mạng trong những bài phù hợp. Chi phí tiền xử lý là O(V + M) nếu đã có danh sách cần thiết.

Không mở rộng quy tắc này sang bài có cận dưới, yêu cầu tuần hoàn hoặc tối ưu chi phí qua chu trình mà chưa chứng minh. Một cung không truyền luồng s–t vẫn có thể liên quan đến ràng buộc khác của bài toán.


## 10. Ba tình huống phân tích trước khi cài đặt

### 10.1. Ghép cặp thưa: dùng thuật toán chuyên biệt

Đề cho:

~~~text
a <= 2 000
b <= 3 000
k <= 120 000
mỗi đối tượng chỉ xuất hiện trong tối đa một cặp
không có trọng số
bộ nhớ 64 MiB
~~~

Phân tích mạng luồng:

~~~text
V <= 5 002
M <= 125 000
R <= 250 000
F <= 2 000
~~~

Với các giả định sizeof ở ví dụ trước, mốc bộ nhớ của bản lưu cạnh toàn cục, chỉ số kề, đối tượng vector con và ba mảng int là:

~~~text
20R + 36V
= 5 000 000 + 180 072
= 5 180 072 byte
≈ 4,94 MiB
~~~

Bộ nhớ dữ liệu chính có vẻ phù hợp, nhưng không nên chọn ma trận:

~~~text
8V² = 8 × 5 002²
     = 200 160 032 byte
     ≈ 190,89 MiB
~~~

Một ma trận dung lượng đã vượt 64 MiB.

Về thời gian, bài toán đúng là matching hai phía không trọng số. Có thể dùng Hopcroft–Karp trực tiếp, không cần lớp nguồn và đích trong dữ liệu lưu. Cách này giảm các bản ghi dành cho mạng dư tổng quát và có chặn phù hợp với cấu trúc matching.

Quyết định hợp lý: danh sách kề thưa, thuật toán matching chuyên biệt, mảng mate riêng hai phía. Nếu chọn Dinic vì đã có cài đặt tin cậy, ghi rõ mạng matching thỏa điều kiện unit network; không lấy chặn tổng quát O(V²M) làm dự báo số phép toán thực tế rồi kết luận mọi cách dùng Dinic đều không thể chạy.

### 10.2. Mạng thời gian: nhỏ ở input, lớn sau nhân lớp

Đề cho n = 1 000 vị trí, q = 4 000 chuyển động có hướng; cần kiểm tra khả thi với tối đa H = 3 000 bước. Mỗi bước đều có các chuyển động ấy và có thể chờ tại mọi vị trí. Có 10 cung cấp người tại lớp 0, 10 cung nhận người tại lớp H.

Theo mô hình chưa tách trạng thái:

~~~text
V = 1 000 × 3 001 + 2
  = 3 001 002

M = 3 000 × (4 000 + 1 000) + 20
  = 15 000 020

R = 30 000 040
~~~

Với cùng giả định biểu diễn toàn cục:

~~~text
20R + 36V
= 600 000 800 + 108 036 072
= 708 036 872 byte
≈ 675,24 MiB
~~~

Chưa tính input và overhead, phần đã đếm vượt 256 MiB. Chuyển sang mảng phẳng với mốc 16R + 16V cũng cần hơn 500 triệu byte, nên không đủ giải quyết vấn đề trong ngân sách này.

Cần dừng trước khi dựng mạng lớn nhất và xem lại:

- Có chứng minh được một chặn H nhỏ hơn không?
- Có thật sự phải biểu diễn mọi vị trí ở mọi thời điểm không?
- Có thể bỏ trạng thái không thể tới theo điều kiện đề không?
- Cấu trúc di chuyển có cho một thuật toán khác không?
- Nếu kiểm tra nhiều H, chi phí dựng lại và giải từng mạng là bao nhiêu?

Việc đồ thị mô hình chỉ đi từ lớp thời gian h tới h + 1 không cho phép bỏ cung dư ngược trong thuật toán luồng. Sau khi gửi luồng, mạng dư vẫn cần cho phép đổi các quyết định cũ. Cũng không được coi một lượt quy hoạch động trên DAG là lời giải luồng tổng quát khi các đường cùng tranh dung lượng.

Nếu đề cho phép kết thúc sớm và chờ tới H, tính khả thi theo H có thể đơn điệu. Nếu tài nguyên hoặc tập cung thay đổi theo thời điểm, phải chứng minh lại trước khi tìm kiếm nhị phân; không suy đơn điệu chỉ từ tên bài “lập lịch”.

### 10.3. Ít đỉnh, dung lượng lớn: tránh chặn theo F

Đề cho một mạng có V = 200, M = 2 000, dung lượng nguyên có thể đến 10^12. Cần luồng cực đại không chi phí.

Điểm quan trọng không phải chỉ số đỉnh: các cung lớn làm F có thể lớn. Phương pháp tìm đường tùy ý có chặn O(MF), nên không có bảo đảm phù hợp nếu chỉ dựa vào việc V nhỏ.

Dinic hoặc Edmonds–Karp có chặn không phụ thuộc trực tiếp giá trị số của dung lượng. So sánh chặn tổng quát:

~~~text
V²M = 8 × 10^7
VM² = 8 × 10^8
~~~

Đó là hai biểu thức chặn, không phải hai số thời gian đo. Với quy mô này, Dinic là một ứng viên cần xem xét; phân tích tiếp biểu diễn và cấu trúc thay vì lấy F làm số vòng bắt buộc.

Biến tổng luồng vẫn cần kiểu đủ rộng. Nếu có tối đa M cung rời nguồn, một chặn thô là:

~~~text
M × 10^12 = 2 × 10^15
~~~

Chặn này vừa int64 có dấu thông dụng, nhưng không vừa int32. Khi cộng dung lượng nguồn để có chặn sát hơn, phép cộng phải thực hiện ở kiểu rộng.

Nếu bài chuyển sang tối thiểu chi phí của một lượng luồng lớn, không được giữ nguyên kết luận thời gian: phương pháp tăng đường chi phí nhỏ nhất còn phải phân tích A và cách tìm đường mỗi lượt.

## 11. Đánh giá thời gian bằng đo đạc có mục đích

Phân tích lý thuyết giúp loại phương án rõ ràng quá lớn. Đo đạc trên môi trường phù hợp giúp so sánh các phương án còn lại. Không có một quy tắc chung kiểu “10^8 phép toán luôn chạy trong một giây” cho mọi ngôn ngữ, máy và dạng truy cập bộ nhớ.

### 11.1. Tách các giai đoạn

Khi người học tự chạy thử, nên đo riêng:

~~~text
đọc và tiền xử lý
sinh quan hệ hợp lệ
dựng mạng
chạy thuật toán
khôi phục và xuất kết quả
~~~

Nếu phần sinh cạnh chiếm chủ yếu, tối ưu DFS của Dinic không giải quyết nút thắt. Nếu bộ nhớ đỉnh xuất hiện khi dựng mạng, việc giảm một mảng trong giai đoạn khôi phục có thể không đủ.

Với nhiều lần kiểm tra khả thi, cộng thời gian tất cả lần chạy. Đo một mạng nhỏ ở một ngưỡng thuận lợi không đại diện cho toàn bộ tìm kiếm nhị phân.

### 11.2. Các bộ đếm có ích

Các bộ đếm sau giúp giải thích một lần chạy chậm:

| Bộ đếm | Điều nó cho biết |
|---|---|
| Số đỉnh và số cung mô hình thực tế | Có đúng công thức và không thêm lặp ngoài ý muốn không |
| Số bản ghi dư | Có đúng hai bản ghi cho mỗi lần thêm cung theo thiết kế không |
| Tổng capacity của vùng cạnh và danh sách kề | Bộ nhớ cấp phát chênh bao nhiêu so với số phần tử dùng |
| Số pha BFS của Dinic | Đang có nhiều lần xây đồ thị phân lớp hay không |
| Số bản ghi được xét trong BFS và DFS | Có quét lặp quá mức hoặc thiếu con trỏ cung hiện hành không |
| Số lần tăng đường và lượng tăng mỗi lần | Có đang tăng nhiều lần với nút thắt rất nhỏ không |
| Độ dài đường hoặc độ sâu tìm kiếm lớn nhất | Có rủi ro vượt stack của bản đệ quy không |
| Số lần gọi kiểm tra khả thi | Chi phí bên ngoài solver có bị bỏ sót không |

Một bộ đếm giúp chẩn đoán, không tạo ra một chứng minh độ phức tạp mới. Ví dụ chạy nhanh trên một mạng ngẫu nhiên không chứng minh số pha luôn ít trên mọi mạng hợp lệ.

Nếu thêm instrumentation để học, đừng để việc in từng cạnh hoặc từng bước chi phối thời gian đo. Gom số liệu rồi in ra luồng chẩn đoán khi kết thúc; định dạng nộp bài phải đúng yêu cầu hệ thống chấm.

### 11.3. Chọn dữ liệu sát rủi ro

Các nhóm dữ liệu nên phản ánh phần phân tích còn chưa chắc:

- Mạng thưa với rất nhiều đỉnh: kiểm tra chi phí khởi tạo theo V.
- Mạng dày: kiểm tra việc dựng cạnh và băng thông bộ nhớ.
- Đường dư rất dài: kiểm tra stack và cập nhật ngược.
- Nhiều cung song song: kiểm tra số bản ghi và khả năng gộp.
- Nguồn hoặc đích có tổng năng lực nhỏ: xem chặn F có giúp được thuật toán đang chọn không.
- Nhiều test hoặc nhiều ngưỡng: kiểm tra vòng đời container và tổng thời gian.
- Dung lượng lớn, chi phí lớn: kiểm tra số học ở những biểu thức cộng và nhân lớn nhất.

Các mục trên hướng dẫn người học thiết kế kiểm thử. Bài học không khẳng định đã chạy benchmark hay kiểm thử mã nguồn kèm theo.

### 11.4. Dành khoảng trống cho độ không chắc chắn

Một phép đếm chỉ gồm dữ liệu chính đúng sát giới hạn bộ nhớ chưa đủ để kết luận an toàn. Cần phần trống cho những thành phần đã xác định nhưng chưa đo chính xác: allocator, stack, buffer, heap tạm và thời điểm tăng vùng chứa.

Không có một tỷ lệ dự phòng cố định phù hợp mọi bài. Cách tốt hơn là liệt kê thành phần còn thiếu, chọn biểu diễn có mức cấp phát dễ dự đoán và đo bộ nhớ đỉnh ở môi trường gần hệ thống chấm nếu có điều kiện.

Nếu chặn lý thuyết quá yếu nhưng thực nghiệm có vẻ tốt, hãy ghi nhận giới hạn của bằng chứng. Trong kỳ thi, một quyết định dựa trên cấu trúc có thể chấp nhận được; trong phân tích lời giải, không trình bày quan sát ấy như bảo đảm xấu nhất.

## 12. Quy trình quyết định trước khi bắt đầu viết solver

Có thể thực hiện theo thứ tự sau:

1. **Khóa mô hình.** Nêu một đơn vị luồng là gì, ý nghĩa dung lượng và mục tiêu.
2. **Đếm sau biến đổi.** Viết V, M cho từng nhóm; suy R theo biểu diễn cụ thể.
3. **Tính chi phí sinh quan hệ.** Xem có phải duyệt mọi cặp, mọi thời điểm hoặc mọi đoạn không.
4. **Tìm chặn số học.** Chặn tổng luồng, tổng chi phí, chỉ số và giá trị INF.
5. **Chọn ứng viên thuật toán.** Kiểm tra điều kiện, không chọn chỉ dựa vào tên bài toán.
6. **Nhân số lần gọi.** Tính cả binary search, nhiều test và khôi phục.
7. **Tính bộ nhớ đỉnh.** Cộng dữ liệu cùng tồn tại, capacity và phần phụ.
8. **Loại phương án không vừa.** Thử thuật toán chuyên biệt, biểu diễn khác hoặc mô hình gọn hơn.
9. **Viết các giả định còn lại.** Phần nào có chứng minh, phần nào cần đo.
10. **Mới triển khai và kiểm thử.** Dùng các ca nhắm đúng rủi ro đã phát hiện.

Một mẫu ghi nhanh cho bài matching có ngưỡng:

~~~text
Bài toán:
    Chọn tối đa một cặp cho mỗi đầu; kiểm tra có đủ a cặp.

Đồ thị mỗi ngưỡng:
    a + b đỉnh, tối đa k cạnh hợp lệ.
    Chi phí lọc cạnh O(k), nếu duyệt lại danh sách đã có.

Thuật toán:
    Hopcroft–Karp.
    Tsolve = O((a + b + k) sqrt(a + b + 1)).

Số lần:
    O(log W) với W là số trọng số phân biệt.
    Cộng O(k log k) để sắp xếp nếu cần.

Bộ nhớ:
    Một đồ thị tại một thời điểm.
    O(a + b + k), tính byte theo danh sách kề thực tế.
    Có giữ lại danh sách cạnh có trọng số để dựng lại.

Điều kiện:
    Tập cạnh được phép tăng đơn điệu theo ngưỡng.
    Matching được khởi tạo đúng cho từng lần kiểm tra.
~~~

Dòng “có giữ danh sách cạnh có trọng số” thường là phần bị quên: bài dùng matching không trọng số ở mỗi lần kiểm tra vẫn có thể phải lưu trọng số của dữ liệu gốc cho vòng ngoài.

## 13. Những lỗi phân tích dễ dẫn tới TLE, MLE hoặc tràn số

| Lỗi | Hệ quả | Cách kiểm tra lại |
|---|---|---|
| Dùng n, q của input trong công thức thuật toán | Bỏ sót đỉnh tách, lớp thời gian và cung phụ | Thay bằng V, M sau mọi biến đổi |
| Tính M bản ghi nhưng cài thuận/ngược | Mảng cạnh thiếu gần một nửa | Đếm số bản ghi do một lần addEdge tạo |
| Dùng cung ngược dư làm cung hai chiều của đề | Sai dung lượng và ý nghĩa cung | Tách cung mô hình độc lập khỏi bản ghi đảo |
| Chỉ tính sizeof(Edge) × R | Bỏ quên adj, vector con và các mảng theo V | Lập bảng cấu trúc còn sống đồng thời |
| Dùng size thay cho capacity để báo bộ nhớ cấp | Ước lượng thấp | Tính capacity hoặc thiết kế cấp phát có dự kiến |
| Nhân số lần binary search vào thời gian nhưng quên dựng lại | Tổng thời gian bị đánh giá thấp | Cộng cả lọc cạnh, dựng và reset |
| Nhân bộ nhớ với số lần chạy dù chỉ giữ một mạng | Đánh giá quá cao | Xem vòng đời thực tế của dữ liệu |
| Thấy dung lượng 1 nên dùng chặn unit network | Áp dụng sai giả thiết | Kiểm tra điều kiện bậc vào/ra cho từng đỉnh |
| Gán A = F cho mọi thuật toán | Có thể đánh giá sai nhiều bậc | Phân biệt tổng lượng và số lần tăng |
| Chọn INF trước khi có chặn hữu hạn | Tràn số hoặc cấm cắt không đủ mạnh | Suy từ chặn phương án hợp lệ và mục đích dùng |
| Ép int64 sau phép nhân int | Giá trị đã tràn trước khi được mở rộng | Mở rộng toán hạng trước và kiểm tra tích cuối |
| Dựng tất cả cặp rồi mới lọc | Có thể TLE/MLE ngay ở bước tạo mạng | Tính số cặp ứng viên và tìm cách sinh gọn |
| Nén mạng rồi giữ nguyên chặn chuyên biệt cũ | Mạng mới có cấu trúc khác | Phân tích lại trên đồ thị đã nén |
| “O(V + M) nên chắc ít bộ nhớ” | Hệ số lưu trữ lớn có thể vượt giới hạn | Đổi số phần tử thành byte theo cấu trúc thật |

TLE không nhất thiết nằm trong hàm tìm luồng. MLE không nhất thiết nằm ở mảng cạnh lớn nhất. Một bản phân tích đủ các giai đoạn giúp khoanh đúng nguyên nhân khi đọc kết quả chấm.

## 14. Bài tập thực hành

### 14.1. Đề bài

**Bài 1 — Đếm mạng hai phía.**

Có a = 1 200, b = 800 và k = 50 000 cặp hợp lệ. Mỗi đỉnh được dùng tối đa một lần.

1. Tính V, M, R của mạng luồng chuẩn.
2. Cho chặn trên của F.
3. Nếu dùng biểu diễn toàn cục, giả sử Sedge = 16, Sint = 4, Svec = 24 và ba mảng int theo V, tính mốc byte với capacity vừa dữ liệu.
4. Nếu dùng ma trận int64 dung lượng, ma trận chiếm bao nhiêu byte?

**Bài 2 — Tách đỉnh và đường hai chiều.**

Có n = 5 000 đỉnh và q = 12 000 đường, mỗi đường cho một cung có hướng riêng ở mỗi chiều. Tách mọi đỉnh thành vào/ra, có một cung năng lực nội bộ cho mỗi đỉnh. Không thêm đỉnh hay cung nguồn/đích ngoài; nguồn và đích là các đỉnh đã tách theo quy ước ở phần 3.

Tính V, M, R. Chỉ ra lỗi nếu dùng M = n + q.

**Bài 3 — Mở rộng thời gian có hai cách thoát.**

Có n = 200 vị trí, q = 800 chuyển động có hướng mỗi bước, H = 50. Cho phép chờ tại mọi vị trí. Có p = 3 cung nguồn tại thời điểm 0 và d = 4 vị trí đích.

1. Tính V, M, R nếu chỉ được thoát tại thời điểm H.
2. Tính lại nếu được thoát ở cả H + 1 lớp thời gian, mỗi vị trí đích tại mỗi lớp có một cung tới t.
3. Chưa tách trạng thái theo năng lực chiếm chỗ trong cả hai ý.

**Bài 4 — Chọn kiểu số và giải thích chặn.**

Nguồn có 80 000 cung đi ra, mỗi cung dung lượng không quá 10^9. Mạng chỉ cần max flow.

1. Cho một chặn thô U của F.
2. Dung lượng từng cung vừa int32 có dấu thông dụng có đủ để dùng int32 cho tổng luồng không?
3. Có thể kết luận thuật toán bắt buộc tăng đúng U lần không?
4. Nếu cần cung “không giới hạn truyền”, có bắt buộc dùng số lớn nhất của int64 không?

**Bài 5 — Nhiều lần kiểm tra.**

Có W = 1 000 000 trọng số phân biệt, mỗi lần kiểm tra ngưỡng lọc tối đa k cạnh rồi giải matching trên a + b đỉnh. Cần tìm ngưỡng nhỏ nhất đủ ghép hết a đỉnh trái.

Hãy viết công thức tổng thời gian gồm sắp xếp, lọc và giải. Giải thích vì sao bộ nhớ không nhất thiết nhân với số lần kiểm tra, và dữ liệu nào vẫn cần giữ để dựng lại.

**Bài 6 — Phát hiện phương án vượt bộ nhớ.**

Một mạng đã có V = 300 000, M = 5 000 000. Cài đặt lưu R = 2M bản ghi toàn cục, Sedge = 24, một chỉ số kề int 4 byte cho mỗi bản ghi, đối tượng vector kề 24 byte cho mỗi đỉnh và ba mảng int. Giả sử capacity vừa dữ liệu.

Tính mốc bộ nhớ theo byte và MiB. Nó có vừa giới hạn 256 MiB không, ngay trước khi cộng overhead? Nêu ít nhất hai hướng xem xét tiếp có thể thay đổi thiết kế.

### 14.2. Phần tự đối chiếu

**Bài 1.**

~~~text
V = 1 200 + 800 + 2 = 2 002
M = 1 200 + 800 + 50 000 = 52 000
R = 104 000
F <= 800
~~~

Bộ nhớ đã liệt kê:

~~~text
20R + 36V
= 2 080 000 + 72 072
= 2 152 072 byte
≈ 2,05 MiB
~~~

Ma trận dung lượng:

~~~text
8 × 2 002² = 32 064 032 byte ≈ 30,58 MiB
~~~

Hai con số chưa bao gồm cùng mọi phần phụ; mục đích là thấy chênh lệch của biểu diễn thưa và ma trận cho dữ kiện này.

**Bài 2.**

~~~text
V = 2n = 10 000
M = n + 2q = 5 000 + 24 000 = 29 000
R = 58 000
~~~

M = n + q đã đếm mỗi đường chỉ thành một cung mô hình, trong khi đề quy định có cả hai chiều. Bản ghi dư ngược của một chiều không thay cho cung mô hình chiều còn lại.

**Bài 3.**

Số đỉnh ở cả hai ý:

~~~text
V = 200 × 51 + 2 = 10 202
~~~

Chỉ thoát ở lớp H:

~~~text
M = 50 × (800 + 200) + 3 + 4 = 50 007
R = 100 014
~~~

Thoát ở mọi lớp:

~~~text
M = 50 × (800 + 200) + 3 + 4 × 51 = 50 207
R = 100 414
~~~

Khác biệt nằm ở số cung tới đích, không nằm ở số trạng thái vị trí–thời gian.

**Bài 4.**

~~~text
U = 80 000 × 10^9 = 8 × 10^13
~~~

Tổng luồng cần kiểu rộng hơn int32. U là chặn trên của giá trị tối ưu, không khẳng định mạng đạt U và không phải số vòng bắt buộc. Một lần tăng có thể gửi nhiều đơn vị. Nếu chỉ cần cung không cản truyền luồng, giá trị U là đủ theo chặn ấy; không cần chọn cực đại int64.

**Bài 5.**

Gọi Vb = a + b. Một cách viết chặn tổng:

~~~text
O(k log k
  + log W × [k + (Vb + k) sqrt(Vb + 1)])
~~~

Hạng k log k là sắp xếp danh sách trọng số/cạnh khi có tối đa k cạnh đầu vào. Nếu số trọng số phân biệt W được cung cấp riêng hoặc cần bước khác để tạo chúng, cộng đúng chi phí bước đó.

Tìm kiếm nhị phân thường cần khoảng 20 lượt với W cỡ một triệu; con số cụ thể tùy cách tổ chức hai biên và kiểm tra khả thi ban đầu. Có thể chỉ giữ một mạng của lượt hiện tại, nhưng vẫn cần danh sách cạnh có trọng số và dữ liệu ánh xạ. Việc tái sử dụng bộ nhớ không tự động cho phép tái sử dụng matching của một ngưỡng khác.

**Bài 6.**

~~~text
R = 10 000 000

B = 24R + 4R + 24V + 12V
  = 28R + 36V
  = 280 000 000 + 10 800 000
  = 290 800 000 byte
  ≈ 277,33 MiB
~~~

Mốc dữ liệu đã vượt 256 MiB, chưa cộng overhead. Các hướng xem xét gồm giảm trường lưu trong mỗi cạnh, đổi biểu diễn, gộp cung khi hợp lệ, loại phần không liên quan hoặc thay mô hình để giảm M. Chỉ giải phóng vài mảng nhỏ chưa chắc đủ; phải tính lại phương án cụ thể.

## 15. Tài liệu đọc thêm

- [CP-Algorithms — Ford–Fulkerson và Edmonds–Karp](https://cp-algorithms.com/graph/edmonds_karp.html): quan hệ giữa giá trị luồng, cách chọn đường và chặn thời gian.
- [CP-Algorithms — Dinic](https://cp-algorithms.com/graph/dinic.html): phân lớp, cung hiện hành và các chặn theo cấu trúc mạng.
- [Princeton — HopcroftKarp](https://algs4.cs.princeton.edu/code/javadoc/edu/princeton/cs/algs4/HopcroftKarp.html): bài toán matching hai phía và chặn theo số đỉnh, số cạnh.
- [CP-Algorithms — Minimum-cost flow](https://cp-algorithms.com/graph/min_cost_flow.html): ảnh hưởng của số lần tăng luồng và thuật toán tìm đường chi phí nhỏ nhất.
- [cppreference — vector](https://en.cppreference.com/cpp/container/vector): vùng lưu trữ liên tiếp, size, capacity và cấp phát.
- [cppreference — reserve](https://en.cppreference.com/cpp/container/vector/reserve): ý nghĩa của việc dự trữ vùng chứa trước khi thêm phần tử.

Trước khi viết solver, cần biết mạng cuối có bao nhiêu đỉnh, bao nhiêu cung mô hình và bao nhiêu bản ghi thực sự được lưu; thuật toán sẽ chạy bao nhiêu lần và các giá trị tổng có vừa kiểu số hay không. Khi những con số ấy không phù hợp giới hạn, thay đổi thiết kế ngay ở bước mô hình thường đem lại hiệu quả lớn hơn tối ưu từng câu lệnh sau khi đã cài đặt.
