# Xử lý đồ thị không liên thông và các cạnh cùng trọng số

Một chương trình Kruskal có thể cộng được một tổng chi phí dù không hề nối được toàn bộ đồ thị. Nó cũng có thể chọn một tập cạnh ổn định qua mọi lần chạy, trong khi bài toán vẫn có nhiều cây khung nhỏ nhất. Hai tình huống này cần được nhận diện bằng cấu trúc đồ thị, thay vì suy từ tổng trọng số hoặc thứ tự sắp xếp.

Bài học xét đồ thị **vô hướng có trọng số**, có thể có nhiều thành phần liên thông, cạnh song song và cạnh tự nối. Mục tiêu là xử lý đúng kết quả của thuật toán cây khung, hiểu ảnh hưởng của các cạnh cùng trọng số và biết khi nào phải xét chúng thành một nhóm.

## 1. Những câu hỏi phải tách riêng

Sau khi tìm một tập cạnh không có chu trình, cần trả lời các câu hỏi khác nhau:

1. Tập cạnh đó có nối được tất cả n đỉnh không?
2. Nếu không, nó có nối tối ưu bên trong từng thành phần liên thông ban đầu không?
3. Tổng chi phí tối ưu là bao nhiêu?
4. Có bao nhiêu phương án tối ưu, hoặc ít nhất có phải duy nhất không?
5. Một cạnh cụ thể thuộc mọi phương án tối ưu, chỉ một số phương án hay không thuộc phương án nào?

Một lần chạy Kruskal thông thường trả về **một** phương án tối ưu theo mục tiêu phù hợp. Nó không tự trả lời đầy đủ các câu hỏi về tất cả phương án tối ưu.

Trong lập trình thi đấu, sự khác nhau này ảnh hưởng trực tiếp đến điều kiện báo không thể, cách kiểm tra đáp án và thời điểm cập nhật DSU.

## 2. Cây khung và rừng khung cần giữ đúng yêu cầu kết nối

Gọi G = (V, E) có n đỉnh, m cạnh và c thành phần liên thông. Giả sử n >= 1.

### 2.1. Khi nào tồn tại cây khung?

Cây khung chứa toàn bộ n đỉnh, liên thông và không có chu trình. Với n đỉnh, nó có đúng n − 1 cạnh.

Một đồ thị vô hướng có cây khung khi và chỉ khi nó liên thông:

- Nếu có cây khung, mọi cặp đỉnh nối được bằng các cạnh của cây, nên cũng nối được trong đồ thị gốc.
- Nếu đồ thị liên thông, có thể duyệt từ một đỉnh và nhận các cạnh dẫn đến đỉnh chưa thăm; kết quả tạo được một cây phủ toàn bộ đỉnh.

Vì vậy:

~~~text
c = 1  -> tồn tại cây khung
c > 1  -> không tồn tại cây khung phủ toàn bộ đồ thị
~~~

Điều này phụ thuộc vào cạnh nào tồn tại, không phụ thuộc cạnh đó rẻ hay đắt. Một thuật toán không thể tự vượt qua khoảng trống giữa hai thành phần nếu đầu vào không cho phép xây cạnh nào nối chúng.

### 2.2. Rừng khung nhỏ nhất là gì?

Khi đồ thị không liên thông, ta có thể tìm một cây khung nhỏ nhất trong **mỗi thành phần liên thông ban đầu**. Hợp của các cây đó gọi là rừng khung nhỏ nhất, viết tắt MSF từ minimum spanning forest.

Mỗi đỉnh cô lập đóng góp một cây chỉ có một đỉnh, không có cạnh và chi phí 0. Cách mở rộng từ MST sang MSF được mô tả trong [tài liệu KruskalMST của Princeton](https://algs4.cs.princeton.edu/code/javadoc/edu/princeton/cs/algs4/KruskalMST.html).

Định nghĩa này có yêu cầu kết nối rõ ràng: mọi cặp đỉnh vốn nối được trong đồ thị gốc vẫn phải nối được trong rừng kết quả.

Không hiểu MSF là “chọn một tập cạnh bất kỳ không chu trình rồi làm tổng nhỏ nhất”. Nếu mọi trọng số dương, cách hiểu sai đó cho phép chọn tập rỗng và tổng 0, nhưng tập rỗng thường không kết nối đủ bên trong các thành phần.

| Đề yêu cầu | Nếu đồ thị có nhiều thành phần |
|---|---|
| Nối tất cả n đỉnh bằng các cạnh đã cho | Báo không thể |
| Nối tối ưu bên trong từng thành phần ban đầu | Trả về MSF |
| Tạo đúng k thành phần | Là một yêu cầu khác, cần xét điều kiện k và mục tiêu cụ thể |
| Được xây thêm cạnh chưa có trong đầu vào | Phải đưa các lựa chọn mới và chi phí của chúng vào mô hình |

Một MSF không phải lời giải thay thế hợp lệ cho đề yêu cầu kết nối tất cả đỉnh.

### 2.3. Vì sao MSF có n − c cạnh?

Giả sử các thành phần có số đỉnh lần lượt là n1, n2, ..., nc. Mỗi cây khung thành phần có ni − 1 cạnh. Vì tổng ni bằng n:

~~~text
số cạnh trong MSF
= (n1 - 1) + (n2 - 1) + ... + (nc - 1)
= n - c
~~~

Cũng có thể nhìn bằng DSU: bắt đầu với n thành phần, mỗi cạnh được nhận làm giảm số thành phần đúng 1, và kết thúc ở c thành phần.

Công thức là một bất biến kiểm tra hữu ích:

~~~text
số_cạnh_đã_nhận + số_thành_phần_hiện_tại = n
~~~

Nó đúng ở mọi thời điểm của Kruskal nếu chỉ tăng số cạnh khi ghép hai thành phần khác nhau.

### 2.4. Trọng số âm và phạm vi của bài toán

MST và MSF theo định nghĩa cây vẫn xử lý được trọng số âm, bằng 0 hoặc dương.

Tuy nhiên, nếu đề chỉ yêu cầu một mạng liên thông bất kỳ và cho phép giữ thêm cạnh âm, phương án tối ưu có thể chứa chu trình. Ví dụ tam giác có cả ba trọng số bằng −1:

- Cây khung có hai cạnh, tổng −2.
- Mạng chọn cả ba cạnh vẫn liên thông và có tổng −3.

Do đó, bài học đang tối ưu trên các cây khung hoặc rừng khung phủ đúng từng thành phần. Khi quy một câu chuyện chi phí thực tế về mô hình đó, cần kiểm tra riêng rằng yêu cầu và giả định chi phí cho phép phép quy.

## 3. Kruskal không cần đồ thị ban đầu liên thông để chạy

Kruskal xét các cạnh theo trọng số không giảm. Ban đầu mỗi đỉnh là một thành phần. Với cạnh u–v:

- Nếu hai đầu ở hai thành phần khác nhau, nhận cạnh và ghép hai thành phần.
- Nếu hai đầu đã ở cùng một thành phần, bỏ cạnh để tránh chu trình.

Sau khi xét hết cạnh, kết quả là MST nếu đồ thị liên thông, và là MSF nếu đồ thị không liên thông. [CP-Algorithms trình bày hai trường hợp của Kruskal](https://cp-algorithms.com/graph/mst_kruskal.html).

### 3.1. Thành phần cuối cùng của DSU chính là thành phần đồ thị gốc

Có hai chiều cần kiểm tra.

**Không ghép sai hai thành phần gốc.** Mọi lần ghép đều dùng một cạnh thật của đồ thị. Vì thế DSU không thể ghép hai đỉnh vốn không có đường đi trong đồ thị gốc.

**Không bỏ sót kết nối trong cùng thành phần gốc.** Với mọi cạnh u–v, sau khi cạnh đó được xử lý thì hai đầu cùng thành phần DSU: hoặc chúng đã cùng nhóm từ trước, hoặc được ghép lúc xét cạnh. Các phép ghép sau không tách chúng ra.

Nếu hai đỉnh có một đường đi trong đồ thị gốc, áp dụng nhận xét trên cho từng cạnh của đường đi cho thấy sau khi xử lý hết cạnh, chúng cùng nhóm DSU.

Vậy phân hoạch DSU cuối cùng trùng với phân hoạch liên thông của đồ thị gốc.

### 3.2. Dừng thuật toán theo mục tiêu

Nếu chỉ cần tìm một MST và đã nhận n − 1 cạnh, có thể dừng vì đã có cây khung.

Nếu muốn tìm MSF mà chưa biết trước c, cách đơn giản là xét hết cạnh. Đồ thị không liên thông sẽ không bao giờ đạt n − 1 cạnh, nhưng vòng lặp vẫn kết thúc khi danh sách cạnh hết.

Không viết một vòng lặp chỉ dừng khi đủ n − 1 cạnh mà không kiểm tra còn cạnh để đọc hay không.

Khi phân tích tính duy nhất hoặc phân loại mọi cạnh, còn phải xét đủ các cạnh trong cùng nhóm trọng số đang quan tâm. Dừng ngay sau một cạnh được chọn có thể làm mất thông tin về các lựa chọn đồng tối ưu.

## 4. Ví dụ có cả thành phần rời và trọng số bằng nhau

Xét đồ thị bảy đỉnh, các cạnh có ID theo bảng:

| ID | Hai đầu | Trọng số |
|---:|---|---:|
| 1 | 1–2 | 2 |
| 2 | 2–3 | 2 |
| 3 | 1–3 | 2 |
| 4 | 4–5 | 1 |
| 5 | 5–6 | 3 |
| 6 | 4–6 | 8 |
| 7 | 2–2 | 0 |

Đỉnh 7 không xuất hiện trong cạnh nào nhưng vẫn là một đỉnh bắt buộc của đồ thị.

Ba thành phần liên thông gốc là:

~~~text
{1, 2, 3}     {4, 5, 6}     {7}
~~~

Cạnh tự nối 2–2 không tạo thêm khả năng đi đến đỉnh khác.

### 4.1. Lần vết chọn cạnh

Giả sử sắp theo trọng số, rồi theo ID tăng dần khi bằng trọng số.

| Cạnh đang xét | Quyết định | Số thành phần | Tổng đã chọn |
|---|---|---:|---:|
| Ban đầu | Chưa có cạnh | 7 | 0 |
| ID 7, trọng số 0 | Bỏ cạnh tự nối | 7 | 0 |
| ID 4, trọng số 1 | Nhận 4–5 | 6 | 1 |
| ID 1, trọng số 2 | Nhận 1–2 | 5 | 3 |
| ID 2, trọng số 2 | Nhận 2–3 | 4 | 5 |
| ID 3, trọng số 2 | Bỏ vì tạo chu trình | 4 | 5 |
| ID 5, trọng số 3 | Nhận 5–6 | 3 | 8 |
| ID 6, trọng số 8 | Bỏ vì tạo chu trình | 3 | 8 |

Kết quả có bốn cạnh, đúng bằng n − c = 7 − 3.

Nếu đề hỏi tổng chi phí rừng khung nhỏ nhất, đáp án là 8. Nếu đề hỏi nối toàn bộ bảy đỉnh, kết quả là không thể.

### 4.2. MSF có nhiều phương án

Trong thành phần {1,2,3}, bất kỳ hai cạnh nào của tam giác trọng số 2 đều tạo một cây có tổng 4.

Trong thành phần {4,5,6}, cây rẻ nhất chọn 4–5 giá 1 và 5–6 giá 3, tổng 4. Cạnh 4–6 giá 8 không được chọn trong một cây tối ưu.

Vì vậy MSF có ba lựa chọn khác nhau về tập ID, cùng tổng 8. Đỉnh cô lập 7 không tạo thêm lựa chọn cạnh.

Việc đồ thị không có MST toàn cục và việc MSF không duy nhất là hai nhận xét độc lập. Không nên trả lời “MST có nhiều phương án” cho một đồ thị chưa hề có cây khung.

### 4.3. Không tự thêm cạnh để làm đủ số lượng

Cần ít nhất c − 1 cạnh mới để ghép c thành phần thành một, nếu được phép thêm cạnh tùy ý. Nhưng đây mới là cận về **số lượng**, chưa xác định tuyến nào được xây hoặc tổng tiền tối ưu.

Trong ví dụ, việc cần ít nhất hai cạnh nối giữa ba thành phần không cho phép kết luận chi phí bổ sung là 2. Trọng số và khả năng xây những cạnh mới chưa được cung cấp.

Tự nối các đại diện DSU bằng cạnh trọng số 0 là thay đổi đề bài.

## 5. Cạnh cùng trọng số không làm Kruskal mất tính đúng

Kruskal chỉ cần thứ tự trọng số không giảm. Các cạnh cùng trọng số có thể được xét theo một thứ tự bất kỳ nếu mục tiêu là tìm **một** MST hoặc MSF.

Lý do cốt lõi nằm ở phép đổi cạnh: khi có hai lựa chọn có thể thay thế nhau mà cùng trọng số, thay cạnh này bằng cạnh kia không làm đổi tổng. Phép chứng minh không cần mọi so sánh đều là bất đẳng thức nghiêm ngặt.

### 5.1. Lập luận an toàn khi có hòa

Giả sử các cạnh F đã nhận nằm trong một phương án MSF tối ưu T. Xét cạnh e nối hai thành phần hiện tại khác nhau của F.

Nếu T chứa e, việc nhận e không cần thay đổi T.

Nếu T chưa chứa e, hai đầu e vẫn thuộc cùng một thành phần liên thông gốc. Trong cây tương ứng của T có một đường đi nối chúng. Thêm e tạo một chu trình.

Lấy S là thành phần của F chứa một đầu e. Đường đi nói trên phải có cạnh f đi ra khỏi S. Cạnh f không thuộc F.

Do Kruskal đã xét cạnh theo trọng số không giảm, w(e) <= w(f). Nếu f rẻ hơn e, nó đã phải được xét trước và nhận khi hai đầu còn ở các nhóm khác nhau, trái với việc hiện nó vẫn đi qua ranh giới S.

Thay f bằng e trong T vẫn cho một rừng khung phủ đúng các thành phần gốc, chứa F và có tổng không lớn hơn. Vì T tối ưu, phương án mới cũng tối ưu.

Trường hợp w(e) = w(f) chính là điều cho phép có nhiều phương án tối ưu. Nó không làm hỏng lựa chọn tham lam.

### 5.2. Phá hòa dùng để chọn một kết quả cụ thể

Một bộ so sánh thường dùng:

~~~cpp
if (a.w != b.w) {
    return a.w < b.w;
}
return a.id < b.id;
~~~

Thứ tự ID phụ giúp đầu ra xác định khi ID được gán cố định. Nó chỉ chọn một trong các cách xử lý hòa.

Cần phân biệt:

| Nhận xét | Có đúng không? |
|---|---|
| Cùng đầu vào và cách phá hòa cố định thường cho cùng tập cạnh | Đúng |
| Tập cạnh được xuất ra ổn định nên bài toán có đáp án duy nhất | Sai |
| Có hai cạnh bằng trọng số nên chắc chắn có nhiều MST | Sai |
| Mọi trọng số đôi một khác nhau thì MST, nếu tồn tại, là duy nhất | Đúng |
| Cạnh bị bỏ trong lần chạy này không nằm trong bất kỳ MST nào | Sai |

Các trọng số khác nhau là điều kiện đủ cho tính duy nhất; khi có trọng số bằng nhau, MST có thể duy nhất hoặc không. [Tham khảo tính chất về tính duy nhất của MST](https://cp-algorithms.com/graph/mst_kruskal.html#properties-of-the-minimum-spanning-tree).

Không dùng so sánh <= trong sort. Khi a và b bằng nhau, bộ so sánh phải trả false theo cả hai chiều; dùng <= vi phạm yêu cầu thứ tự chặt của thuật toán sắp xếp.

## 6. Ba ví dụ phân biệt “bằng nhau” và “nhiều phương án”

### 6.1. Bằng nhau nhưng vẫn duy nhất

Đồ thị chỉ có:

~~~text
1–2: 5
2–3: 5
~~~

Đây đã là một cây. Cả hai cạnh đều cần để kết nối toàn bộ, nên chỉ có một cây khung dù trọng số bằng nhau.

Một ví dụ có chu trình:

~~~text
1–2: 1
2–3: 1
1–3: 2
~~~

MST duy nhất gồm hai cạnh trọng số 1. Sự có mặt của hai cạnh bằng nhau không tạo lựa chọn thay thế với cùng tổng.

### 6.2. Bằng nhau và có nhiều cây

Tam giác có ba cạnh đều trọng số 5. Mỗi cây khung phải bỏ một cạnh, nên có ba tập cạnh tối ưu, mỗi tập có tổng 10.

Nếu Kruskal nhận hai cạnh đầu tiên rồi bỏ cạnh thứ ba, cạnh bị bỏ vẫn có thể xuất hiện trong một MST khác.

Câu “cạnh này tạo chu trình” chỉ mô tả trạng thái của tập cạnh đang chọn. Nó chưa phân loại cạnh đó trên toàn bộ các MST.

### 6.3. Một cạnh lớn nhất trên chu trình chưa chắc bị loại khỏi mọi MST

Xét tam giác:

~~~text
1–2: 1
1–3: 2
2–3: 2
~~~

MST phải lấy cạnh trọng số 1 và lấy một trong hai cạnh trọng số 2. Tổng tối ưu bằng 3.

Mỗi cạnh trọng số 2 đều là một cạnh có trọng số lớn nhất trên chu trình, nhưng vẫn xuất hiện trong một MST. Điều kiện loại cạnh chắc chắn là **lớn hơn nghiêm ngặt mọi cạnh còn lại trên một chu trình**, không chỉ đồng hạng lớn nhất.

Ngược lại, nếu một cạnh là cạnh rẻ nhất duy nhất qua một lát cắt, nó bắt buộc có trong mọi MST. Nếu nhiều cạnh đồng hạng rẻ nhất qua lát cắt, mỗi cạnh có thể là một lựa chọn an toàn, nhưng không thể kết luận tất cả đều bắt buộc.

## 7. Khi nào phải xử lý theo cả nhóm trọng số?

Có hai cách dùng DSU khác nhau.

### 7.1. Chỉ cần một phương án tối ưu

Có thể xét từng cạnh và ghép ngay sau khi nhận. Cách này chính là Kruskal thông thường.

Tại một thời điểm trong nhóm trọng số w, DSU có thể đã chứa một số cạnh trọng số w được nhận trước đó. Đây là trạng thái đúng để tránh chu trình trong phương án cụ thể đang xây.

### 7.2. Cần thông tin về mọi phương án tối ưu

Nếu cần kiểm tra tính duy nhất, đếm phương án hoặc phân loại từng cạnh, phải phân biệt:

- Hai đỉnh đã nối được bằng các cạnh **nhỏ hơn w**.
- Hai đỉnh chỉ mới nối được nhờ một vài cạnh **bằng w** mà lần chạy này vừa chọn.

Trường hợp thứ nhất cho thấy cạnh trọng số w là dư thừa đối với mọi phương án tối ưu. Trường hợp thứ hai có thể chỉ phản ánh lựa chọn phá hòa của lần chạy hiện tại.

Vì vậy ta thường xử lý theo hai pha cho mỗi nhóm trọng số:

~~~text
Pha phân tích:
    Giữ nguyên phân hoạch tạo bởi mọi cạnh nhỏ hơn w.
    Xét toàn bộ cạnh trọng số w trên phân hoạch đó.

Pha cập nhật:
    Sau khi phân tích xong nhóm, mới ghép các cạnh trọng số w
    vào DSU toàn cục.
~~~

Điểm cần giữ nguyên là **phân hoạch**, không phải hình dạng mảng parent. Gọi find có nén đường đi trong pha phân tích vẫn được vì nó không ghép hai thành phần khác nhau.

Nếu vừa phân tích cạnh đầu tiên vừa unite ngay trong DSU toàn cục, những cạnh sau của cùng nhóm có thể bị gắn nhãn sai.

### 7.3. Phản ví dụ cho việc vừa kiểm tra vừa ghép

Tam giác ba cạnh cùng trọng số 1:

~~~text
1–2
2–3
1–3
~~~

Nếu ghép 1–2 rồi 2–3, cạnh 1–3 có hai đầu cùng nhóm. Nếu lúc đó kết luận “không nằm trong MST nào”, ta sai: nó có thể thay 1–2 hoặc 2–3.

Trước khi cả nhóm bắt đầu, ba đỉnh vẫn là ba nhóm riêng. Đồ thị của cả nhóm là một tam giác, thể hiện chính xác rằng có nhiều cách chọn hai cạnh.

## 8. Co các cạnh nhẹ hơn: đồ thị tạm của một nhóm

Xét một giá trị trọng số w.

Đầu nhóm, DSU toàn cục biểu diễn các thành phần của đồ thị chỉ chứa những cạnh có trọng số **nhỏ hơn w**. Co mỗi thành phần này thành một đỉnh tạm.

Với từng cạnh e = (u, v) có trọng số w:

1. Tìm a = find(u), b = find(v) trong DSU toàn cục.
2. Nếu a = b, cạnh không cần đưa vào đồ thị tạm.
3. Nếu a khác b, thêm một cạnh tạm giữa đại diện a và b, giữ lại ID gốc.

Gọi đồ thị tạm là H_w. Nó có thể không liên thông và có thể có cạnh song song, ngay cả khi đồ thị gốc là đồ thị đơn.

### 8.1. Vì sao loại cạnh có hai đầu cùng đại diện?

Hai đầu đã có một đường đi chỉ dùng cạnh trọng số nhỏ hơn w. Nếu một cây khung chứa cạnh e, bỏ e tách cây thành hai phía. Đường đi nhẹ hơn đó phải có ít nhất một cạnh f băng qua hai phía.

Thêm f nối lại cây, và w(f) < w(e), làm tổng giảm. Vì vậy e không thể thuộc một MST của thành phần gốc; kết luận tương tự cho MSF.

Lập luận này dùng đường đi bằng **cạnh nhẹ hơn nghiêm ngặt**, nên không bị ảnh hưởng bởi cách phá hòa trong nhóm w.

### 8.2. Co thành phần có thể tạo cạnh song song

Đồ thị gốc có các cạnh:

~~~text
1–2: 1
3–4: 1
2–3: 5
1–4: 5
~~~

Trước nhóm trọng số 5, hai thành phần là:

~~~text
A = {1,2}
B = {3,4}
~~~

Hai cạnh trọng số 5 đều nối A với B. Sau khi co, chúng là hai cạnh song song.

Chỉ cần chọn một trong hai để nối bốn đỉnh. Hai phương án đều có tổng:

~~~text
1 + 1 + 5 = 7
~~~

Trong đồ thị gốc, các cạnh trọng số 5 không tự tạo thành một chu trình nếu xét riêng. Nhưng sau khi co những kết nối rẻ hơn, chúng tạo lựa chọn thay thế rõ ràng.

Vì thế “tìm chu trình chỉ trong đồ thị các cạnh có trọng số w trên các đỉnh gốc” chưa đủ để kiểm tra tính duy nhất.

### 8.3. Không gộp mất ID các cạnh song song

Nếu chỉ cần tổng chi phí của một MSF, đôi khi có thể giữ một đại diện của những cạnh song song đồng trọng số.

Nếu kiểm tra tính duy nhất theo tập ID, phải giữ chúng là các lựa chọn riêng. Với hai đỉnh và hai cạnh trọng số 4, có hai cây khung khác nhau về cạnh được chọn.

Gộp hai cạnh thành một sẽ làm kết quả “duy nhất” sai. Trong đa đồ thị vô hướng, hai cạnh song song tạo một chu trình có hai cạnh; đây chính là cấu trúc cho phép đổi lựa chọn mà không đổi chi phí.

## 9. Số cạnh lấy ở mỗi mức trọng số không phụ thuộc phá hòa

Ký hiệu:

- G_<w là đồ thị chứa toàn bộ n đỉnh và chỉ những cạnh trọng số nhỏ hơn w.
- G_<=w là đồ thị chứa toàn bộ n đỉnh và những cạnh trọng số không lớn hơn w.
- c_<w và c_<=w là số thành phần liên thông của hai đồ thị tương ứng.

Sau khi xử lý hết nhóm trọng số w, Kruskal làm số thành phần giảm từ c_<w xuống c_<=w. Vì mỗi lần nhận cạnh giảm đúng một thành phần, số cạnh nhận có trọng số w là:

~~~text
r_w = c_<w - c_<=w
~~~

Hai số thành phần này do đồ thị đầu vào quyết định, không do thứ tự ID trong nhóm. Vì vậy mọi thứ tự phá hòa hợp lệ nhận cùng số cạnh ở mỗi trọng số.

Chi phí MSF có thể viết:

~~~text
MSF_cost = tổng trên các trọng số w của w * r_w
~~~

Đây là một cách nhìn khác về việc tổng tối ưu không đổi dù tập cạnh thay đổi.

### 9.1. Tại sao phải nối hết khả năng trong nhóm?

Trong H_w, mỗi thành phần liên thông gồm một số thành phần nhẹ hơn có thể nối với nhau bằng cạnh trọng số w.

Nếu sau nhóm còn để hai nhóm trong cùng thành phần của H_w chưa được ghép, nghĩa là vẫn có một cạnh trọng số w nối hai nhóm. Kruskal sẽ nhận một cạnh như vậy khi xét đến nó; do đó sau khi xét đủ nhóm, các đỉnh trong mỗi thành phần của H_w phải được ghép chung.

Với một thành phần của H_w có k đỉnh tạm, ta nhận đúng k − 1 cạnh trọng số w. Không cần chọn tất cả cạnh của thành phần đó.

### 9.2. Vì sao mọi MSF cũng phải có cùng số lượng theo mức?

Xét một cây tối ưu trong một thành phần gốc. Với một ngưỡng w, nếu các cạnh được chọn có trọng số không lớn hơn w chưa nối đủ bên trong một thành phần của G_<=w, tồn tại một cạnh e trọng số <= w nối hai nhóm còn tách trong rừng ngưỡng đó.

Đường đi giữa hai đầu e trong cây tối ưu phải có cạnh f trọng số > w. Nếu mọi cạnh trên đường đều <= w, hai đầu e đã phải nối được trong rừng ngưỡng.

Thay f bằng e làm chi phí giảm, trái với tối ưu.

Vì vậy ở mỗi ngưỡng, một MSF có cùng phân hoạch liên thông với đồ thị gốc bị giới hạn theo ngưỡng. Số cạnh không lớn hơn w bằng n − c_<=w. Lấy hiệu giữa hai ngưỡng liên tiếp cho công thức r_w.

Kết luận này mạnh hơn việc chỉ nói hai tổng bằng nhau: các MSF có cùng số cạnh ở từng trọng số, nhưng có thể khác ID của những cạnh đó.

### 9.3. Ví dụ tính theo số thành phần

Trở lại đồ thị bảy đỉnh:

| Mức trọng số | Thành phần trước nhóm | Thành phần sau nhóm | Số cạnh nhận | Chi phí đóng góp |
|---:|---:|---:|---:|---:|
| 0 | 7 | 7 | 0 | 0 |
| 1 | 7 | 6 | 1 | 1 |
| 2 | 6 | 4 | 2 | 4 |
| 3 | 4 | 3 | 1 | 3 |
| 8 | 3 | 3 | 0 | 0 |

Tổng số cạnh là 4 và tổng trọng số là 8. Các mức 0 và 8 không làm tăng kết nối, dù có cạnh ở những mức đó.

## 10. Kiểm tra tính duy nhất bằng chu trình trong đồ thị tạm

Trong một thành phần liên thông của H_w, mọi cạnh có cùng trọng số w. Việc cần làm là chọn một cây khung trên các đỉnh tạm của thành phần đó.

- Nếu thành phần H_w là cây, phải lấy toàn bộ cạnh của nó.
- Nếu thành phần H_w có chu trình, có ít nhất hai cây khung khác nhau với cùng số cạnh và cùng tổng trọng số.

Vì vậy:

~~~text
MSF duy nhất
khi và chỉ khi
mọi H_w đều không có chu trình,
sau khi bỏ các cạnh có hai đầu cùng thành phần nhẹ hơn.
~~~

Điều kiện này tính cả chu trình hai cạnh do cạnh song song. Nó không tính cạnh tự nối đã bị loại.

### 10.1. Có chu trình thì có hai phương án tối ưu

Giả sử H_w có chu trình. Chọn một cây khung trong thành phần chứa chu trình. Vì thành phần có chu trình, có ít nhất một cạnh e không thuộc cây.

Thêm e vào cây sẽ tạo chu trình. Bỏ một cạnh khác f trên chu trình, ta có cây khung khác. Vì cả e và f đều trọng số w, tổng không đổi.

Giữ cùng các lựa chọn ở những nhóm nhẹ hơn. Sau nhóm w, cả hai lựa chọn nối cùng các tập đỉnh tạm thành cùng các thành phần. Do đó ta có thể tiếp tục xử lý những nhóm nặng hơn theo cùng cách, tạo hai MSF khác nhau với tổng bằng nhau.

Nếu đồ thị gốc liên thông, hai phương án đó là hai MST. Nếu đồ thị gốc không liên thông, chúng là hai MSF.

### 10.2. Không có chu trình ở mọi nhóm thì phương án là duy nhất

Nếu H_w không có chu trình, mọi cạnh của nó đều cần để nối các đỉnh trong thành phần tương ứng. Không có cạnh đồng trọng số nào có thể thay thế một cạnh khác.

Các cạnh bị loại trước khi dựng H_w nối hai đầu bằng đường nhẹ hơn, nên không thuộc phương án tối ưu nào.

Xét lần lượt từ trọng số nhỏ đến lớn: ở mỗi nhóm, tập cạnh tối ưu cần chọn được xác định duy nhất. Hợp các nhóm cho một MSF duy nhất.

### 10.3. Dùng một DSU tạm để phát hiện chu trình

Không cần chạy DFS nếu chỉ hỏi có duy nhất hay không.

Với nhóm w:

1. Dựng các cặp đại diện khác nhau bằng DSU toàn cục.
2. Nén những đại diện xuất hiện trong nhóm thành chỉ số 0, 1, ..., k − 1.
3. Tạo DSU tạm với k đỉnh.
4. Xét mọi cạnh của H_w:
   - Nếu ghép thành công, tiếp tục.
   - Nếu hai đầu đã cùng nhóm tạm, H_w có chu trình, nên MSF không duy nhất.
5. Sau khi phân tích đủ nhóm, mới cập nhật DSU toàn cục.

DSU tạm chỉ theo dõi cấu trúc của **một nhóm trọng số**. DSU toàn cục theo dõi kết nối bằng mọi nhóm đã hoàn tất.

Hai DSU có vai trò khác nhau. Nếu dùng DSU toàn cục để thực hiện bước 4 trước khi phân tích đủ nhóm, thông tin “nhẹ hơn nghiêm ngặt” bị mất.

### 10.4. Trọng số bằng nhau trong các phần độc lập

Giả sử H_w gồm hai đường đi rời nhau. Hai đường đi có thể có rất nhiều cạnh cùng trọng số, nhưng không có chu trình. Mọi cạnh đều cần để nối các đỉnh trong từng phần, nên nhóm này không tạo thêm phương án.

Cần phát hiện lựa chọn thay thế trong cùng cấu trúc liên thông; không chỉ đếm số cạnh có cùng số w.

Nếu mỗi thành phần gốc có một MST duy nhất, toàn bộ MSF cũng duy nhất. Nếu ít nhất một thành phần có nhiều MST, MSF không duy nhất. Đỉnh cô lập có đúng một cây rỗng và không gây mơ hồ.

## 11. Chương trình C++17: MSF, trạng thái kết nối và tính duy nhất

Chương trình sau minh họa trọn quy trình nhóm trọng số. Nó trả về một MSF, số thành phần và việc MSF có duy nhất theo **tập ID cạnh** hay không.

Nếu chỉ cần một MST hoặc MSF, có thể bỏ toàn bộ DSU tạm và xét từng cạnh theo Kruskal thông thường. Phần phân tích nhóm cần thiết ở đây vì chương trình còn trả lời tính duy nhất.

### 11.1. Đầu vào

~~~text
n m
u1 v1 w1
...
um vm wm
~~~

Giả định cho ví dụ cài đặt:

- 1 <= n <= 200000.
- 0 <= m <= 400000.
- Đỉnh đầu vào đánh số 1 đến n.
- −10^9 <= w <= 10^9.
- Đồ thị vô hướng.
- Cạnh song song và cạnh tự nối được phép.
- ID cạnh là thứ tự đầu vào, bắt đầu từ 1.

Những trọng số âm ở đây được hiểu trong bài toán **rừng khung**, không phải bài chọn một mạng tùy ý có thể chứa chu trình âm.

### 11.2. Đầu ra minh họa

Chương trình in các dòng có nhãn:

~~~text
COMPONENTS c
MSF_COST tổng_chi_phí
MSF_EDGES số_cạnh
IDS các_ID_được_chọn
MSF_UNIQUENESS UNIQUE_hoặc_MULTIPLE
MST trạng_thái
~~~

Dòng cuối in MST EXISTS khi c = 1, ngược lại in MST IMPOSSIBLE.

Đây là giao diện minh họa cho nhiều thông tin cùng lúc. Khi nộp bài, phải đổi phần in thành đúng yêu cầu của đề, chẳng hạn chỉ một tổng hoặc một thông báo không thể.

### 11.3. Mã nguồn

~~~cpp
#include <algorithm>
#include <iostream>
#include <numeric>
#include <utility>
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

    int components() const {
        return components_;
    }
};

struct Edge {
    int u;
    int v;
    long long w;
    int id;
};

struct ForestResult {
    long long cost;
    int components;
    bool unique;
    vector<int> chosenIds;
};

ForestResult minimumSpanningForest(int n, vector<Edge> edges) {
    sort(edges.begin(), edges.end(),
         [](const Edge& a, const Edge& b) {
             if (a.w != b.w) {
                 return a.w < b.w;
             }
             return a.id < b.id;
         });

    DSU global(n);
    vector<int> localIndex(n, -1);

    long long totalCost = 0;
    bool uniqueForest = true;
    vector<int> chosen;
    chosen.reserve(n - 1);

    int m = static_cast<int>(edges.size());

    for (int left = 0; left < m; ) {
        int right = left + 1;
        while (right < m && edges[right].w == edges[left].w) {
            ++right;
        }

        vector<int> touchedRoots;
        vector<pair<int, int>> candidates;

        auto getLocalIndex = [&](int root) -> int {
            if (localIndex[root] == -1) {
                localIndex[root] =
                    static_cast<int>(touchedRoots.size());
                touchedRoots.push_back(root);
            }
            return localIndex[root];
        };

        // Analyze the entire weight group before global unions.
        for (int i = left; i < right; ++i) {
            int a = global.find(edges[i].u);
            int b = global.find(edges[i].v);

            if (a == b) {
                continue;
            }

            int x = getLocalIndex(a);
            int y = getLocalIndex(b);
            candidates.push_back({x, y});
        }

        DSU temporary(static_cast<int>(touchedRoots.size()));

        for (const auto& candidate : candidates) {
            if (!temporary.unite(candidate.first,
                                 candidate.second)) {
                uniqueForest = false;
            }
        }

        // Now choose one optimal forest and update global DSU.
        for (int i = left; i < right; ++i) {
            if (global.unite(edges[i].u, edges[i].v)) {
                totalCost += edges[i].w;
                chosen.push_back(edges[i].id);
            }
        }

        for (int root : touchedRoots) {
            localIndex[root] = -1;
        }

        left = right;
    }

    return {
        totalCost,
        global.components(),
        uniqueForest,
        std::move(chosen)
    };
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m;
    if (!(cin >> n >> m)) {
        return 0;
    }

    vector<Edge> edges;
    edges.reserve(m);

    for (int id = 1; id <= m; ++id) {
        int u, v;
        long long w;
        cin >> u >> v >> w;
        --u;
        --v;
        edges.push_back({u, v, w, id});
    }

    ForestResult result =
        minimumSpanningForest(n, std::move(edges));

    cout << "COMPONENTS " << result.components << '\n';
    cout << "MSF_COST " << result.cost << '\n';
    cout << "MSF_EDGES " << result.chosenIds.size() << '\n';

    cout << "IDS";
    for (int id : result.chosenIds) {
        cout << ' ' << id;
    }
    cout << '\n';

    cout << "MSF_UNIQUENESS "
         << (result.unique ? "UNIQUE" : "MULTIPLE")
         << '\n';

    cout << "MST "
         << (result.components == 1 ? "EXISTS" : "IMPOSSIBLE")
         << '\n';

    return 0;
}
~~~

### 11.4. Các chi tiết dễ bỏ sót

**Chuyển về chỉ số 0.** DSU trong chương trình có các phần tử từ 0 đến n − 1. Vì vậy đọc nhãn đầu vào rồi trừ 1 đúng một lần.

**Khởi tạo đủ n đỉnh.** Không suy số đỉnh từ danh sách cạnh; những đỉnh cô lập phải được tính vào components.

**Cận nhóm là đoạn nửa mở [left, right).** Mọi cạnh trong đoạn có cùng trọng số và phải được phân tích trước pha ghép toàn cục.

**Không đưa cạnh a = b vào DSU tạm.** Nếu đưa vào, nó làm unite thất bại và có thể gây kết luận không duy nhất sai. Cạnh này đã bị loại bởi kết nối nhẹ hơn, hoặc là cạnh tự nối; nó không phải một lựa chọn trong đồ thị tạm.

**Giữ từng cạnh song song.** Hai bản ghi cùng cặp đại diện và trọng số vẫn được đưa vào candidates riêng. Cạnh thứ hai có thể phát hiện một chu trình hai cạnh.

**Đặt lại localIndex cho đúng các đại diện đã dùng.** Sau mỗi nhóm, những vị trí đó trở lại −1. Không cần quét toàn bộ n vị trí ở từng nhóm.

**Chỉ DSU toàn cục quyết định cạnh xuất ra.** DSU tạm phục vụ phân tích tính duy nhất. Những lần ghép tạm không được cộng vào totalCost và không được giảm số thành phần của bài gốc.

**Không trả lời UNIQUE cho MST khi MST không tồn tại.** Biến uniqueForest mô tả MSF. Dòng MST có trạng thái riêng.

**Không dùng tổng chi phí làm cờ tồn tại.** Tổng có thể bằng 0 hoặc âm trong một phương án hợp lệ. Số thành phần là tiêu chí phù hợp để xác định có MST.

### 11.5. Chạy tay trên ví dụ bảy đỉnh

Đầu vào:

~~~text
7 7
1 2 2
2 3 2
1 3 2
4 5 1
5 6 3
4 6 8
2 2 0
~~~

Đầu ra dự kiến theo quy tắc ID:

~~~text
COMPONENTS 3
MSF_COST 8
MSF_EDGES 4
IDS 4 1 2 5
MSF_UNIQUENESS MULTIPLE
MST IMPOSSIBLE
~~~

Trong nhóm trọng số 2, candidates tạo tam giác trên ba đại diện. DSU tạm ghép hai cạnh đầu, cạnh thứ ba làm unite thất bại, nên phát hiện MULTIPLE.

Trong nhóm trọng số 8, hai đầu 4–6 đã cùng đại diện nhờ cạnh trọng số 1 và 3. Cạnh này không được đưa vào candidates và không tạo thêm phương án tối ưu.

## 12. Độ phức tạp và các kiểu triển khai gây chậm

Có tối đa m nhóm trọng số. Tuy nhiên, không cần trả chi phí O(n) cho mỗi nhóm.

Mỗi cạnh:

- Được sắp xếp một lần trong toàn bộ danh sách.
- Được xét một lần trong pha phân tích nhóm.
- Có thể được thêm một lần vào candidates.
- Được xét một lần trong pha cập nhật toàn cục.

Một nhóm có k cạnh thì có nhiều nhất 2k đại diện xuất hiện ở các cạnh ứng viên. Tổng số lượt đại diện được khởi tạo, dùng và đặt lại trên mọi nhóm là O(m), dù một đại diện có thể xuất hiện lại ở nhiều nhóm khác nhau.

Với DSU nén đường đi và ghép theo kích thước:

~~~text
Thời gian:
O(n + m log(m + 1) + m alpha(n))

Bộ nhớ:
O(n + m)
~~~

Trong cách viết thường dùng với m đủ lớn, hạng chính là O(m log m).

DSU tạm có thể có 0 đỉnh nếu cả nhóm chỉ gồm cạnh bị loại. Điều đó hợp lệ vì không có thao tác find nào được gọi trên DSU tạm rỗng.

### 12.1. Không tạo DSU kích thước n cho mọi nhóm

Nếu có m trọng số khác nhau và mỗi nhóm tạo lại mảng n phần tử, riêng bước khởi tạo có thể mất O(nm), dù phần xử lý cạnh rất ít.

Nén chỉ các đại diện được dùng trong nhóm giúp tránh chi phí này.

Một cách khác là dùng cấu trúc có dấu thời gian hoặc khởi tạo lười, nhưng phải giữ cùng bất biến và không để dữ liệu nhóm trước rò sang nhóm sau.

### 12.2. Không xóa cả mảng localIndex sau mỗi nhóm

Mảng localIndex được tạo một lần O(n). Chỉ đặt lại những vị trí trong touchedRoots.

Nếu gọi fill(localIndex.begin(), localIndex.end(), -1) cho mọi nhóm, thuật toán lại có thể bị O(nm).

### 12.3. Tính số và tổng chi phí

Với n <= 200000 và |w| <= 10^9, số cạnh MSF không quá n − 1, nên trị tuyệt đối tổng không quá:

~~~text
199999 * 1000000000 = 199999000000000
~~~

long long đủ cho giới hạn minh họa này; int 32 bit không đủ cho tổng.

Khi dùng công thức w * r_w, phải bảo đảm phép nhân thực hiện ở kiểu đủ rộng. Nếu w là int và r_w cũng là int, phép nhân có thể tràn trước khi được gán vào long long.

Không cần cộng một số rất lớn để biểu diễn IMPOSSIBLE. Tách trạng thái tồn tại khỏi giá trị chi phí giúp tránh nhầm lẫn khi có trọng số âm hoặc bằng 0.

## 13. Vì sao giữ cạnh cùng trọng số thành nhóm không có nghĩa phải nhận tất cả?

Giả sử H_w có k đỉnh trong một thành phần và t cạnh. Một cây của phần đó cần k − 1 cạnh.

Nếu t > k − 1, nhận tất cả t cạnh sẽ tạo chu trình. “Xử lý cả nhóm” nghĩa là **phân tích chung trên cùng phân hoạch nhẹ hơn**, không phải bỏ kiểm tra chu trình.

Có ba thời điểm khác nhau:

| Thời điểm | DSU toàn cục chứa gì? | Việc đang làm |
|---|---|---|
| Đầu nhóm | Kết nối bởi cạnh nhỏ hơn w | Đọc các đại diện |
| Pha phân tích | Phân hoạch vẫn giữ nguyên | Xét cấu trúc H_w và các lựa chọn |
| Pha cập nhật | Dần có thêm cạnh bằng w | Chọn một rừng trong nhóm |
| Cuối nhóm | Kết nối bởi cạnh không lớn hơn w | Chuyển sang trọng số tiếp theo |

Ở pha cập nhật, có thể ghép toàn bộ cạnh lần lượt; DSU sẽ chỉ nhận một rừng. Như trong mã, chỉ những lần unite thành công mới đóng góp cạnh và trọng số.

Nếu mục tiêu chỉ cần cập nhật phân hoạch cho nhóm tiếp theo, gọi unite cho mọi cạnh trong nhóm vẫn tạo đúng phân hoạch cuối nhóm. Nhưng khi xuất cây và cộng tiền, phải giữ điều kiện chỉ tính cạnh thật sự được nhận.

## 14. Chọn một phương án, kiểm tra duy nhất và đếm phương án là ba mức khác nhau

### 14.1. Chọn một MSF

Dùng Kruskal thông thường. Thời gian chủ yếu là sắp xếp. Không cần DSU tạm.

### 14.2. Kiểm tra MSF có duy nhất không

Dùng đồ thị tạm theo nhóm và phát hiện chu trình như chương trình trên. Chỉ cần biết có chu trình hay không, không cần đếm số chu trình hoặc liệt kê mọi cây.

### 14.3. Đếm số MSF

Phát hiện một chu trình chỉ cho biết có nhiều hơn một phương án. Nó không cho biết có chính xác bao nhiêu phương án.

Ví dụ:

- Tam giác cùng trọng số có 3 cây khung.
- Hai đỉnh có 4 cạnh song song cùng trọng số có 4 cây khung theo ID.
- Một chu trình đơn 4 cạnh cùng trọng số có 4 cây khung.

Số cạnh thừa so với cây bằng 1 trong các trường hợp trên, nhưng số phương án khác nhau.

Về mặt cấu trúc, số MSF bằng tích số cây khung của từng thành phần liên thông trong mỗi H_w. Lý do là mỗi phần của mỗi nhóm cần chọn một cây, và sau nhóm, phân hoạch đầu vào cho các nhóm nặng hơn không phụ thuộc cây cụ thể đã chọn.

Để tính số cây của một đa đồ thị tổng quát cần kỹ thuật bổ sung, chẳng hạn định lý ma trận–cây và phép tính định thức. Đó là bài toán khác với kiểm tra tính duy nhất.

Nếu các thành phần gốc có lần lượt a1, a2, ..., ac cây khung nhỏ nhất, số MSF là:

~~~text
a1 * a2 * ... * ac
~~~

Không cộng số phương án giữa các thành phần, vì một MSF phải chọn đồng thời một cây cho **mỗi** thành phần.

Nếu đề đếm theo một môđun, phải phân biệt “số lượng đồng dư 1” và “chỉ có đúng một phương án”. Nhiều phương án vẫn có thể cho số dư 1; kết quả tính theo môđun không tự chứng minh tính duy nhất.

## 15. Mở rộng: cạnh thuộc mọi, một số hay không thuộc MSF nào?

Đây là câu hỏi sâu hơn việc kiểm tra tính duy nhất. Với mỗi cạnh, ta muốn phân loại theo ba nhãn:

| Nhãn trong bài học | Ý nghĩa |
|---|---|
| ALL | Cạnh có trong mọi MSF |
| SOME | Cạnh có trong ít nhất một MSF nhưng không có trong tất cả |
| NONE | Cạnh không có trong bất kỳ MSF nào |

Nếu đồ thị liên thông, có thể thay “MSF” bằng “MST”. Nếu đề chỉ định nghĩa phân loại trên đồ thị liên thông, phải kiểm tra hoặc sử dụng đúng bảo đảm đầu vào đó.

Cách xử lý theo nhóm trọng số và tìm cầu trên đồ thị đã co là một hướng giải tiêu biểu cho dạng phân loại cạnh, được trình bày trong [phân tích bài Edges in MST trên Codeforces](https://codeforces.com/blog/entry/4108).

### 15.1. Hai đầu cùng thành phần nhẹ hơn: NONE

Nếu find(u) = find(v) trước nhóm w, hai đầu có đường đi chỉ dùng cạnh nhỏ hơn w. Như đã chứng minh, thay cạnh trọng số w bằng một cạnh nhẹ hơn qua lát cắt tương ứng làm giảm tổng.

Vì vậy cạnh không thuộc MSF nào.

Một cạnh tự nối luôn nằm trong trường hợp này, kể cả khi có trọng số âm: cây không thể chứa cạnh tự nối.

### 15.2. Cạnh là cầu trong H_w: ALL

Cầu là cạnh mà khi bỏ đi, số thành phần liên thông của đồ thị tăng lên. Có thể tìm cầu trong thời gian tuyến tính bằng DFS và thông tin low-link. [CP-Algorithms giải thích thuật toán tìm cầu](https://cp-algorithms.com/graph/bridge-searching.html).

Nếu một cạnh là cầu trong một thành phần H_w, mọi cây khung của thành phần đó đều cần cạnh này để nối hai phía.

Một MSF phải nối đủ thành phần H_w bằng các cạnh trọng số w. Dùng một cạnh nặng hơn để tránh cầu sẽ không còn tối ưu. Vì vậy cạnh là ALL.

Lưu ý đây là cầu trong **đồ thị tạm của nhóm**, không nhất thiết là cầu trong đồ thị gốc.

### 15.3. Cạnh không phải cầu trong H_w: SOME

Một cạnh của H_w có hai đầu khác nhau luôn có thể thuộc một cây khung của thành phần chứa nó: bắt đầu với cạnh đó rồi thêm các cạnh nối các thành phần khác nhau cho đến khi phủ đủ.

Nếu nó không phải cầu, xóa nó vẫn giữ liên thông trong thành phần đó, nên cũng có một cây khung không dùng nó.

Vì mọi cạnh trong nhóm có cùng trọng số và số cạnh cần chọn cố định, cả hai lựa chọn có cùng chi phí. Ghép với các nhóm khác tạo ra các MSF có và không có cạnh này.

Vì vậy nhãn là SOME.

### 15.4. Mã giả giữ đúng ranh giới nhóm

~~~text
answer[id] = NONE cho mọi cạnh
DSU toàn cục có n đỉnh

với từng nhóm cạnh có cùng trọng số w:
    tạo đồ thị tạm rỗng H_w

    với mỗi cạnh e = (u, v, w) trong nhóm:
        a = find(u)
        b = find(v)

        nếu a khác b:
            đưa cạnh a–b vào H_w, giữ ID gốc
            answer[e.id] = SOME

    tìm mọi cầu của H_w
    với mỗi cạnh tạm là cầu:
        answer[ID gốc] = ALL

    sau khi đã phân loại xong nhóm:
        unite(u, v) cho mọi cạnh trong nhóm
~~~

Không phân loại chỉ bằng việc cạnh được nhận hay bị bỏ trong một lần Kruskal. Hai quá trình có mục tiêu khác nhau.

### 15.5. Cầu của đồ thị gốc và cạnh ALL khác nhau ra sao?

Mọi cầu của đồ thị gốc bắt buộc thuộc mọi rừng khung phủ đúng các thành phần gốc, vì không có cách nối hai phía khác.

Chiều ngược lại không đúng: một cạnh ALL có thể nằm trên chu trình của đồ thị gốc.

Ví dụ tam giác có các trọng số 1, 2, 3. Cạnh trọng số 1 và 2 đều có trong MST duy nhất, nhưng không cạnh nào là cầu trong tam giác gốc.

Sau khi xét theo nhóm trọng số và co những kết nối rẻ hơn, các cạnh này mới xuất hiện với vai trò bắt buộc ở nhóm tương ứng.

### 15.6. Hai cạnh song song không được nhận nhầm là cầu

Giả sử H_w có đúng hai đỉnh tạm và hai cạnh song song giữa chúng. Bỏ một cạnh vẫn còn cạnh kia nối hai đỉnh, nên không cạnh nào là cầu. Cả hai có nhãn SOME.

Trong DFS tìm cầu, không bỏ qua mọi cạnh dẫn đến đỉnh cha. Chỉ bỏ qua đúng **ID cạnh** đã dùng để đi xuống. Cạnh song song còn lại phải được xử lý như một cạnh quay về.

Điều kiện cầu trên cạnh cây DFS từ u xuống v là:

~~~text
low[v] > tin[u]
~~~

Nếu bỏ nhầm cả hai cạnh về cha, low[v] có thể không được cập nhật và chương trình sẽ gắn nhãn ALL sai.

Cần bắt đầu DFS từ mọi đỉnh tạm chưa thăm vì H_w cũng có thể không liên thông. Khi giới hạn đỉnh lớn, cân nhắc DFS dùng ngăn xếp tường minh hoặc điều kiện ngăn xếp của môi trường; đệ quy sâu là một vấn đề triển khai riêng.

### 15.7. “Mỗi cạnh có thể chọn” không có nghĩa “chọn đồng thời tất cả”

Trong tam giác cùng trọng số, cả ba cạnh đều là SOME. Mỗi cạnh có trong một MST nào đó, nhưng ba cạnh không thể cùng nằm trong một cây.

Nếu đề cho một **tập** cạnh và hỏi có MST chứa đồng thời toàn bộ tập đó hay không, không đủ để kiểm tra từng cạnh có nhãn khác NONE.

Cần xét các cạnh được yêu cầu cùng nhau. Trong từng nhóm trọng số, sau khi co kết nối nhẹ hơn, tập cạnh bắt buộc của nhóm phải không tạo chu trình và không chứa cạnh đã bị loại bởi đường nhẹ hơn. Đây là một bài kiểm tra khả năng mở rộng một tập cạnh, khác với phân loại từng cạnh độc lập.

## 16. Cách nhìn theo ngưỡng cho các truy vấn liên thông

Phân hoạch trước và sau nhóm trọng số còn hữu ích khi đề hỏi liên thông theo ngưỡng.

Giả sử một truy vấn hỏi liệu u và v có nối được bằng các cạnh trọng số không quá W hay không. Có thể sắp xếp cạnh và truy vấn theo ngưỡng, rồi dùng DSU ngoại tuyến:

~~~text
trước khi trả lời truy vấn ngưỡng W:
    ghép tất cả cạnh có trọng số <= W
~~~

Nếu truy vấn hỏi cạnh có trọng số **nhỏ hơn W**, phải dùng < W.

Sự khác nhau giữa < và <= đặc biệt quan trọng khi có nhiều cạnh bằng đúng ngưỡng. Với cạnh 1–2 trọng số 5:

- Ngưỡng cho phép < 5: hai đỉnh chưa được nối nhờ cạnh đó.
- Ngưỡng cho phép <= 5: hai đỉnh được nối.

Khi xử lý nhóm để phân loại MST, trạng thái dùng phân tích là < w. Khi vừa kết thúc nhóm, trạng thái là <= w.

Không dùng cùng một vị trí cập nhật cho cả hai loại câu hỏi rồi chỉ thay lời giải thích.

### 16.1. Đỉnh cô lập vẫn tồn tại ở mọi ngưỡng

Một đỉnh không có cạnh đủ nhẹ vẫn là một thành phần một đỉnh. Các công thức c_<w và c_<=w luôn tính toàn bộ n đỉnh.

Nếu nén chỉ các đỉnh xuất hiện trong cạnh nhẹ, số thành phần sẽ bị tính thiếu và công thức số cạnh theo mức có thể sai.

### 16.2. MST giữ đúng liên thông theo ngưỡng

Trong một MST hoặc MSF, lấy riêng các cạnh có trọng số <= W. Chúng tạo cùng phân hoạch liên thông với đồ thị gốc lấy các cạnh <= W, như lập luận ở phần số lượng theo mức.

Điều này giải thích vì sao những lựa chọn hòa khác nhau có thể thay đường đi cụ thể nhưng không thay khả năng kết nối theo ngưỡng.

Tuy vậy, ngưỡng W không phải tổng chi phí MST. Một cây có nhiều cạnh trọng số nhỏ vẫn có tổng lớn; cần trả đúng đại lượng mà truy vấn yêu cầu.

## 17. Nếu dùng Prim trên đồ thị không liên thông

Kruskal xử lý mọi thành phần bằng một danh sách cạnh chung. Prim thông thường bắt đầu từ một đỉnh chỉ xây cây bên trong thành phần chứa đỉnh đó.

Nếu hàng đợi ưu tiên hết mà vẫn có đỉnh chưa thăm, có hai cách xử lý theo đề:

- Đề yêu cầu một MST toàn đồ thị: kết luận không thể.
- Đề yêu cầu MSF: bắt đầu Prim lại từ một đỉnh chưa thăm và tiếp tục đến khi mọi đỉnh đều được xét.

Mã giả cho MSF:

~~~text
visited = false cho mọi đỉnh
components = 0
total = 0

với mỗi đỉnh s:
    nếu visited[s]:
        tiếp tục

    components tăng 1
    bắt đầu một lần Prim từ s
    thêm trọng số các cạnh thật được nhận vào total
~~~

Đỉnh gốc của mỗi lần chạy không cần một cạnh thật để nối vào cây. Nếu dùng một phần tử giả trọng số 0 cho gốc, giá trị 0 đó chỉ hỗ trợ khởi động và không được xuất như một cạnh xây dựng.

Không gọi tổng thu được từ một lần Prim là tổng MSF nếu chưa duyệt những thành phần còn lại.

Khi có trọng số bằng nhau, Prim cũng có thể chọn các cây tối ưu khác nhau. Phá hòa trong hàng đợi ưu tiên không chứng minh tính duy nhất, giống như phá hòa trong Kruskal.

Nếu chỉ cần tính tổng và kiểm tra tồn tại, không cần chuyển sang thuật toán nhóm trọng số. Chọn cách triển khai ít phức tạp nhất đáp ứng đủ câu hỏi của đề.

## 18. Những trường hợp đặc biệt cần quyết định rõ

### 18.1. Một đỉnh, không có cạnh

Với n = 1 và m = 0:

~~~text
c = 1
MSF có 0 cạnh, chi phí 0
MST tồn tại và là cây rỗng
MSF duy nhất
~~~

Không cần một cạnh tự nối để tạo cây.

### 18.2. Nhiều đỉnh, không có cạnh

Với n > 1 và m = 0:

~~~text
c = n
MSF có 0 cạnh, chi phí 0
MST không tồn tại
MSF duy nhất
~~~

Tập cạnh rỗng là rừng khung của n thành phần một đỉnh. Nó duy nhất, nhưng không kết nối toàn bộ n đỉnh.

Ca này tách rõ ba ý: chi phí bằng 0, rừng duy nhất và không có MST có thể cùng đúng.

### 18.3. Chỉ có cạnh tự nối

Cạnh tự nối không thay đổi thành phần và không thuộc cây. Kết luận về MSF giống trường hợp bỏ hết những cạnh tự nối đó.

Một cạnh tự nối âm vẫn không thuộc MSF. Nếu mục tiêu gốc cho phép mạng có chu trình và muốn tận dụng chi phí âm, đó là một mô hình khác.

### 18.4. Nhiều cạnh song song khác trọng số

Giữa hai đỉnh, nếu chỉ có hai cạnh trọng số 3 và 7, MST chọn cạnh 3 và là duy nhất theo ID.

Ở nhóm 7, hai đầu đã cùng thành phần qua cạnh nhẹ hơn, nên cạnh 7 là NONE. Không được suy “có cạnh song song thì không duy nhất” mà bỏ qua trọng số.

### 18.5. Toàn bộ cạnh có cùng trọng số

Nếu đồ thị liên thông và mọi cạnh trọng số w, mọi cây khung đều có chi phí (n − 1)w.

Nếu có c thành phần, mọi rừng khung phủ đúng các thành phần có chi phí (n − c)w.

Tính duy nhất khi đó trở thành câu hỏi cấu trúc: sau khi bỏ cạnh tự nối, mỗi thành phần gốc có phải là cây hay không, tính cả việc tồn tại cạnh song song.

Một đồ thị nhiều cạnh cùng trọng số nhưng vốn là rừng vẫn có MSF duy nhất.

### 18.6. Trọng số số thực

Bài cài đặt dùng số nguyên, nên kiểm tra cùng trọng số bằng phép == có ý nghĩa đúng với dữ liệu đó.

Nếu đề dùng số thập phân có số chữ số cố định, có thể cân nhắc quy đổi sang đơn vị nguyên khi bảo toàn chính xác được ý nghĩa đầu vào và không làm tràn.

Nếu chi phí tính bằng số thực, cần đọc kỹ sai số và ý nghĩa “bằng nhau” của đề. Không tùy tiện dùng quan hệ abs(a.w - b.w) < eps trong bộ so sánh sort, vì quan hệ gần nhau có thể không bắc cầu, dẫn đến bộ so sánh không hợp lệ.

Việc xác định tính duy nhất toán học từ dữ liệu số thực còn nhạy hơn việc chỉ tìm một tổng có sai số cho phép. Hãy tách vấn đề biểu diễn số khỏi lập luận nhóm trọng số.

## 19. Bộ ca nhỏ để tự kiểm tra lời giải

Các ca sau phục vụ người học thiết kế kiểm thử. Những kết quả dự kiến được suy ra bằng tay; bài học không khẳng định chương trình đã được chạy hoặc được hệ thống chấm chấp nhận.

### Ca A: không có cạnh

~~~text
4 0
~~~

Kỳ vọng:

- 4 thành phần.
- MSF có 0 cạnh, chi phí 0, duy nhất.
- Không có MST.

Lỗi thường lộ ra là bỏ đỉnh cô lập hoặc dùng tổng 0 làm dấu hiệu đã nối được.

### Ca B: cùng trọng số nhưng chỉ có một cây

~~~text
3 2
1 2 5
2 3 5
~~~

Kỳ vọng:

- 1 thành phần.
- MST có 2 cạnh, chi phí 10.
- Duy nhất.

Ca này bác bỏ điều kiện “có trọng số trùng là nhiều đáp án”.

### Ca C: tam giác đồng trọng số

~~~text
3 3
1 2 5
2 3 5
1 3 5
~~~

Kỳ vọng:

- 1 thành phần.
- MST có 2 cạnh, chi phí 10.
- Nhiều phương án.
- Cả ba cạnh đều là SOME nếu phân loại.

Với quy tắc ID của mã, xuất ID 1 và 2. Cạnh ID 3 bị bỏ trong lần chạy đó nhưng vẫn thuộc MST khác.

### Ca D: co thành phần tạo cạnh song song

~~~text
4 4
1 2 1
3 4 1
2 3 5
1 4 5
~~~

Kỳ vọng:

- 1 thành phần.
- Chi phí MST bằng 7.
- Hai MST theo ID: {1,2,3} và {1,2,4}.
- ID 1 và 2 là ALL.
- ID 3 và 4 là SOME.

Ca này phát hiện cách kiểm tra chu trình trên các đỉnh gốc mà quên co kết nối nhẹ hơn.

### Ca E: song song đồng trọng số và tự nối

~~~text
2 3
1 1 -5
1 2 4
1 2 4
~~~

Kỳ vọng:

- Cạnh tự nối bị bỏ.
- MST có một cạnh, chi phí 4.
- Hai phương án theo ID.
- ID 1 là NONE, ID 2 và 3 là SOME.

Nếu đưa cạnh tự nối vào đồ thị tạm hoặc tính tiền cho nó, kết quả sẽ sai mô hình cây.

### Ca F: trọng số bằng nhau không tham gia lựa chọn tối ưu

~~~text
3 4
1 2 1
2 3 2
1 3 9
1 3 9
~~~

Kỳ vọng:

- MST duy nhất gồm ID 1 và 2.
- Tổng bằng 3.
- Hai cạnh trọng số 9 đều là NONE.

Đếm trùng trọng số trên toàn bộ danh sách sẽ kết luận sai.

### Ca G: một thành phần có nhiều cây, một đỉnh cô lập

~~~text
4 3
1 2 2
2 3 2
1 3 2
~~~

Kỳ vọng:

- 2 thành phần.
- MSF có 2 cạnh, tổng 4, không duy nhất.
- Không có MST phủ cả bốn đỉnh.

Ca này phát hiện việc trả nhãn nhiều MST cho bài không tồn tại MST.

### Ca H: hai phần độc lập có cùng trọng số

~~~text
4 2
1 2 7
3 4 7
~~~

Kỳ vọng:

- 2 thành phần.
- MSF có 2 cạnh, tổng 14, duy nhất.
- Không có MST.

Hai cạnh cùng trọng số không thể thay thế nhau vì phục vụ hai thành phần khác nhau.

### Ca I: tổng lớn và nhiều cạnh hòa

~~~text
4 3
1 2 1000000000
2 3 1000000000
3 4 1000000000
~~~

Kỳ vọng:

- MST duy nhất.
- Tổng bằng 3000000000.
- Không thể lưu tổng bằng int có dấu 32 bit.

### Ca J: trọng số âm tạo hòa

~~~text
3 3
1 2 -2
2 3 -2
1 3 -2
~~~

Kỳ vọng trong bài toán cây:

- MST có 2 cạnh, tổng −4.
- Có 3 phương án.
- Không chọn cả ba cạnh để lấy tổng −6, vì như vậy không còn là cây.

Ca này kiểm tra cả hỗ trợ số âm và giới hạn của hàm mục tiêu.

## 20. Đối chiếu bằng vét cạn trên đồ thị rất nhỏ

Khi tự luyện, có thể viết một chương trình tham chiếu để so sánh tổng, số phương án và nhãn cạnh. Giữ n và m nhỏ để liệt kê được các tập con; chẳng hạn n không quá 6 và m không quá 12.

### 20.1. Xác định điều kiện hợp lệ của một MSF

Trước tiên tính c, số thành phần của đồ thị gốc, bằng cách ghép mọi cạnh.

Với mỗi tập con S gồm đúng n − c cạnh:

1. Tạo DSU mới trên đủ n đỉnh.
2. Thử nhận từng cạnh của S.
3. Nếu bất kỳ lần ghép nào thất bại, S có chu trình và không hợp lệ.
4. Sau cùng kiểm tra rừng giữ đúng khả năng kết nối trong từng thành phần gốc.
5. Tính tổng trọng số và cập nhật giá trị nhỏ nhất.

Ở bước 4, có thể kiểm tra trực tiếp mọi cặp đỉnh theo hai phân hoạch. Cũng có thể dùng số thành phần: vì mọi cạnh của S thuộc đồ thị gốc nên không thể ghép chéo thành phần gốc; nếu rừng kết quả còn đúng c thành phần thì các phân hoạch trùng nhau.

Tập con rỗng cần được xét khi n − c = 0. Khi đó nó có tổng 0 và có thể là một MSF hợp lệ.

### 20.2. Thu thập thông tin từ mọi phương án tối ưu

Với mỗi tập hợp hợp lệ có tổng nhỏ nhất:

- Tăng bộ đếm số phương án.
- Ghi lại các ID có mặt.
- Đếm số lần xuất hiện của mỗi cạnh trong các phương án tối ưu.

Sau khi liệt kê:

~~~text
số lần xuất hiện = 0                 -> NONE
số lần xuất hiện = số phương án      -> ALL
các trường hợp còn lại               -> SOME
~~~

Tính duy nhất đúng khi số phương án bằng 1.

Vì các cạnh song song có ID khác nhau, mỗi tập ID khác nhau là một phương án khác nhau. Chỉ so sánh cặp đầu mút sẽ làm mất thông tin cần thiết cho việc đếm.

### 20.3. So sánh lời giải nhanh đúng đại lượng

Khi đối chiếu, không yêu cầu hai chương trình xuất cùng ID nếu có nhiều phương án tối ưu.

Nên kiểm tra:

- Cùng số thành phần gốc.
- Cùng trạng thái tồn tại MST.
- Cùng tổng MSF.
- Tập cạnh lời giải nhanh xuất là rừng khung hợp lệ.
- Cùng kết luận duy nhất hoặc nhiều phương án.
- Cùng nhãn từng cạnh nếu có phần phân loại.

Cách đối chiếu này kiểm tra hành vi cần có. Nếu chỉ so chuỗi đầu ra, một MST hợp lệ khác lời giải tham chiếu có thể bị kết luận sai.

### 20.4. Dữ liệu ngẫu nhiên nên có gì?

Khi tự tạo đồ thị nhỏ, chủ động sinh:

- Nhiều cạnh từ một miền trọng số hẹp để thường xuyên có hòa.
- Một số đỉnh không có cạnh.
- Các thành phần rời rõ ràng.
- Cạnh song song cả cùng và khác trọng số.
- Cạnh tự nối.
- Giá trị âm, 0 và dương nếu đề cho phép.

Nếu chỉ sinh trọng số rất lớn trong miền rộng, xác suất trùng trọng số thấp và lỗi xử lý nhóm có thể không được chạm tới.

Một bộ kiểm thử vượt qua không thay thế chứng minh. Nó giúp tìm phản ví dụ cho những bất biến hoặc cách triển khai bị viết sai.

## 21. Những lỗi thường gặp và cách giải thích bằng ca nhỏ

| Biểu hiện | Nguyên nhân cần kiểm tra | Ca nhỏ giúp nhận ra |
|---|---|---|
| Trả một tổng dù đề yêu cầu nối tất cả nhưng không nối được | Không kiểm tra components = 1 | Hai đỉnh, không cạnh |
| Cho rằng đủ n − 1 cạnh đầu vào là có cây | Đếm cạnh đầu vào thay vì nhận rừng không chu trình | Một tam giác và một đỉnh cô lập |
| Dừng ở thành phần đầu tiên | Prim chỉ chạy từ một gốc | Hai cặp đỉnh rời nhau |
| Có trọng số trùng thì báo MULTIPLE | Dùng điều kiện không đủ | Một đường đi hai cạnh cùng trọng số |
| Luôn báo UNIQUE vì dùng ID phá hòa | Nhầm cách xuất với cấu trúc các nghiệm | Tam giác đồng trọng số |
| Cạnh bị bỏ bị đánh nhãn NONE | Phân loại từ một lần Kruskal | Cạnh thứ ba của tam giác đồng trọng số |
| Cạnh song song bị đánh nhãn ALL | Gộp cạnh hoặc bỏ mọi cạnh về cha khi tìm cầu | Hai đỉnh, hai cạnh đồng trọng số |
| Không thấy nhiều phương án sau co | Dựng nhóm trên đỉnh gốc | Hai cặp nối rẻ, hai tuyến nối chéo đồng trọng số |
| Nhiều nhóm làm chạy rất chậm | Khởi tạo hoặc xóa mảng n phần tử ở mỗi nhóm | Nhiều trọng số khác nhau, mỗi nhóm rất ít cạnh |
| Tổng âm bị hiểu là thất bại | Dùng −1 hoặc một giá trị chi phí làm cờ tùy tiện | Một cạnh trọng số −1 nối hai đỉnh |
| Số thành phần bị thấp hơn thực tế | Bỏ đỉnh cô lập khi nén nhãn | Đỉnh đã khai báo nhưng không xuất hiện trong cạnh |
| Số cạnh tăng nhưng số thành phần không giảm | Tính cả cạnh tạo chu trình | Một cạnh tự nối hoặc tam giác |

Khi nhận Wrong Answer, ưu tiên xác định lỗi nằm ở yêu cầu kết nối, cách xử lý hòa hay cách cài đặt. Sửa bộ so sánh không chữa được việc trả MSF cho đề cần MST, và thêm kiểm tra số cạnh không đủ để phân loại mọi phương án tối ưu.

Khi nhận Time Limit Exceeded, xem lại chi phí mỗi nhóm thay vì chỉ nhìn số lần gọi unite. Một thao tác fill hoặc khởi tạo O(n) lặp lại m lần có thể lấn át toàn bộ thuật toán DSU.

## 22. Bài tự luyện về trạng thái và trọng số hòa

Ba tình huống sau độc lập. Hãy xác định số thành phần, chi phí MSF, có MST hay không và tính duy nhất theo tập ID.

### Tình huống 1

Có năm đỉnh:

| ID | Cạnh | Trọng số |
|---:|---|---:|
| 1 | 1–2 | 1 |
| 2 | 2–3 | 1 |
| 3 | 1–3 | 2 |
| 4 | 4–5 | 1 |

Đừng kết luận về số phương án chỉ từ việc có ba cạnh cùng trọng số 1.

### Tình huống 2

Có bốn đỉnh:

| ID | Cạnh | Trọng số |
|---:|---|---:|
| 1 | 1–2 | 0 |
| 2 | 2–3 | 4 |
| 3 | 1–3 | 4 |
| 4 | 3–4 | 6 |

Hãy dựng H_4 và phân loại từng cạnh thành ALL, SOME hoặc NONE.

### Tình huống 3

Có ba đỉnh:

| ID | Cạnh | Trọng số |
|---:|---|---:|
| 1 | 1–2 | 2 |
| 2 | 1–2 | 2 |
| 3 | 2–3 | 3 |
| 4 | 1–3 | 10 |

Một lần Kruskal theo ID chọn cạnh 1 và 3. Có thể kết luận cạnh 2 không thuộc MST nào hay không?

## 23. Tự đối chiếu

### Tình huống 1

Có hai thành phần {1,2,3} và {4,5}.

MSF chọn ID 1, 2, 4, có ba cạnh và tổng:

~~~text
1 + 1 + 1 = 3
~~~

MSF duy nhất. ID 3 trọng số 2 bị thay thế bởi đường đi chỉ có trọng số 1 nên không thuộc phương án tối ưu nào.

Không có MST trên toàn bộ năm đỉnh.

Các cạnh cùng trọng số 1 trong hai phần độc lập đều cần để nối phần của mình; không có chu trình lựa chọn trong đồ thị tạm.

### Tình huống 2

Trước nhóm 4, cạnh ID 1 ghép {1,2} thành một đại diện A. Đỉnh 3 là B, đỉnh 4 là C.

Trong H_4, ID 2 và 3 là hai cạnh song song A–B. Mỗi cây chỉ cần một trong hai.

Ở nhóm 6, ID 4 là lựa chọn duy nhất nối đỉnh 4 vào phần còn lại. Vì vậy:

~~~text
ID 1: ALL
ID 2: SOME
ID 3: SOME
ID 4: ALL
~~~

Đồ thị liên thông, có hai MST, mỗi cây có tổng 0 + 4 + 6 = 10.

Không được xem các cạnh 4 có hai đầu khác nhau trong đồ thị gốc là hai lựa chọn độc lập bắt buộc phải nhận.

### Tình huống 3

Có hai MST:

~~~text
{ID 1, ID 3}: tổng 5
{ID 2, ID 3}: tổng 5
~~~

Cạnh ID 2 bị bỏ trong lần chạy theo ID nhưng có nhãn SOME. ID 1 cũng là SOME. ID 3 là ALL, ID 4 là NONE.

Trong nhóm trọng số 2, DSU tạm phải giữ cả hai cạnh song song. Nếu chỉ giữ một cặp đầu mút, sẽ báo duy nhất sai.

## 24. Ghi lời giải và kiểm tra trước khi nộp

Một lời giải cho chủ đề này nên nêu đủ các điểm mà đề thực sự hỏi:

- Cần một cây phủ toàn bộ hay một cây trong mỗi thành phần?
- Có tính đủ đỉnh cô lập và xác định trạng thái tồn tại bằng số thành phần không?
- Kết quả có n − c cạnh và đúng các cạnh gốc không?
- Nếu chỉ chọn một phương án, cách phá hòa có tuân theo yêu cầu đầu ra không?
- Nếu xét mọi phương án, các cạnh cùng trọng số có được phân tích trên cùng phân hoạch nhẹ hơn không?
- Có giữ cạnh song song và ID riêng khi thông tin đó ảnh hưởng tính duy nhất hoặc nhãn cạnh không?
- Độ phức tạp có tính cả khởi tạo, nén và đặt lại dữ liệu của từng nhóm không?
- Tổng trọng số có nằm trong miền kiểu số sử dụng không?

Trong phần chứng minh, tách tính hợp lệ khỏi tính tối ưu. “Không tạo chu trình” giải thích tập cạnh là rừng; thứ tự trọng số và phép đổi cạnh giải thích vì sao rừng đó nhỏ nhất. Tính duy nhất lại cần thêm lập luận về lựa chọn thay thế trong các nhóm.

## 25. Tài liệu tham khảo

- [CP-Algorithms — Minimum Spanning Tree: Kruskal](https://cp-algorithms.com/graph/mst_kruskal.html): nền tảng thuật toán và các tính chất MST.
- [CP-Algorithms — Kruskal with Disjoint Set Union](https://cp-algorithms.com/graph/mst_kruskal_with_dsu.html): tổ chức DSU khi chọn cạnh.
- [Princeton — KruskalMST](https://algs4.cs.princeton.edu/code/javadoc/edu/princeton/cs/algs4/KruskalMST.html): cách hiểu kết quả trên đồ thị không liên thông và trọng số không phân biệt.
- [CP-Algorithms — Finding Bridges](https://cp-algorithms.com/graph/bridge-searching.html): thuật toán tìm cầu, bao gồm lưu ý về cạnh song song.
- [Codeforces — phân tích bài 160D, Edges in MST](https://codeforces.com/blog/entry/4108): hướng phân loại cạnh bằng nhóm trọng số và cầu trên đồ thị co; đây là bài phân tích cộng đồng, không phải editorial chính thức.

Giữ riêng trạng thái kết nối và cấu trúc các lựa chọn hòa giúp lời giải trả đúng điều đề hỏi: một MST khi có thể, một MSF khi được yêu cầu, hoặc thông tin về toàn bộ các phương án tối ưu.
