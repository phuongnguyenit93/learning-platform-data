# Cài đặt Dijkstra với heap và bỏ trạng thái khoảng cách cũ

Dijkstra tìm đường đi có tổng trọng số nhỏ nhất từ một nguồn khi các trọng số cạnh không âm. Với đồ thị thưa, min-heap giúp lấy nhanh đỉnh có khoảng cách tạm nhỏ nhất, thay vì quét toàn bộ tập đỉnh ở mỗi bước.

Trong C++17, priority_queue không cung cấp trực tiếp thao tác giảm khóa của một phần tử đã nằm trong heap. Một cài đặt phổ biến giữ nguyên bản ghi cũ, rồi thêm bản ghi mới mỗi khi khoảng cách được cải thiện. Vì vậy, cùng một đỉnh có thể xuất hiện nhiều lần trong heap với các khoảng cách khác nhau.

Dòng kiểm tra sau là phần cốt lõi của cách cài đặt ấy:

~~~cpp
if (du != distance[u]) {
    continue;
}
~~~

Bài học giải thích vì sao bản ghi cũ xuất hiện, vì sao cần bỏ nó trước khi duyệt cạnh, và cách giữ đúng kiểu số, mã cạnh, đường truy vết cùng cận thời gian. Chương trình hoàn chỉnh xử lý đồ thị có hướng hoặc vô hướng, cạnh trọng số 0, cạnh song song, đỉnh không tới được và nhiều truy vấn từ cùng một nguồn.

## 1. Điều kiện và mô hình bài toán

Cho đồ thị có n đỉnh, m cạnh và một nguồn s. Mỗi cạnh có trọng số w thỏa:

~~~text
w >= 0
~~~

Cần tính:

~~~text
distance[v] = tổng trọng số nhỏ nhất của một đường từ s tới v
~~~

Nếu không có đường, giữ một giá trị đánh dấu INF trong cài đặt và in trạng thái không tới được khi trả kết quả.

Các cạnh có thể có hướng hoặc vô hướng, nhưng phải được lưu đúng hướng. Đối với cạnh vô hướng, thêm hai bản ghi kề cùng trọng số. Hai bản ghi vẫn mô tả một cạnh logic nếu ta cần giữ mã cạnh.

Dijkstra cho phép trọng số bằng 0. Nó không yêu cầu mọi trọng số dương. Khuyên hoặc cạnh song song cũng không làm mất tính đúng nếu các trọng số vẫn không âm và biểu diễn giữ đúng chúng.

### 1.1. Vì sao BFS không thay thế được?

Với các cạnh:

~~~text
s -> t, trọng số 10
s -> a, trọng số 1
a -> t, trọng số 1
~~~

Đường một cạnh s→t có tổng 10. Đường hai cạnh s→a→t có tổng 2.

BFS thông thường tối thiểu số cạnh nên có thể chọn đường tổng 10. Dijkstra phải chọn theo tổng trọng số tạm thời, không theo số cạnh đã đi.

Nếu mọi cạnh có cùng chi phí đơn vị, BFS là một lựa chọn đơn giản hơn. Nếu chỉ có trọng số 0 và 1, có thể dùng 0-1 BFS. Khi trọng số không âm tổng quát, Dijkstra với heap là một hướng trực tiếp.

### 1.2. Cạnh âm phá vỡ bước chốt khoảng cách

Xét:

~~~text
s -> a, trọng số 2
s -> b, trọng số 5
b -> a, trọng số -10
~~~

Dijkstra có thể lấy a với khoảng cách 2 trước b. Nhưng sau khi đi qua b, đường s→b→a có tổng −5.

Việc a có khoảng cách tạm nhỏ nhất lúc lấy ra không đủ để chốt nó khi còn cạnh âm ở phần sau của một đường. Điều kiện không âm chính là điều cho phép lập luận chốt khoảng cách.

Một biến thể liên tục mở lại đỉnh có thể tình cờ sửa được một số đồ thị có cạnh âm, nhưng đó không còn là bảo đảm đúng và hiệu quả của Dijkstra trong bài này. Cần chọn một thuật toán có giả thiết phù hợp thay vì thử một vài ví dụ rồi nới điều kiện.

## 2. Ba đối tượng phải phân biệt

### 2.1. Khoảng cách thật

Gọi δ(v) là tổng trọng số ngắn nhất thật sự từ s tới v. Đây là đáp án cần tìm, chưa biết khi thuật toán bắt đầu.

Với đỉnh không tới được, có thể hiểu δ(v) là vô cực.

### 2.2. Nhãn khoảng cách đang lưu

distance[v] là độ dài tốt nhất đã tìm được bằng các lần nới lỏng:

~~~text
distance[s] = 0
distance[v] = INF với v khác s
~~~

Một nhãn hữu hạn được tạo từ một đường đi thật. Vì vậy, nó không nhỏ hơn đáp án thật:

~~~text
distance[v] >= δ(v)
~~~

Trong quá trình chạy, distance[v] có thể giảm nhiều lần. Một lần giảm nghĩa là vừa tìm được một đường tốt hơn, chưa có nghĩa đây là thời điểm chốt đỉnh.

### 2.3. Bản ghi trong heap

Một phần tử heap là cặp:

~~~text
(du, u)
~~~

Nó có nghĩa: “tại lúc đưa vào heap, nhãn của u vừa được đặt thành du”.

Đây là một ảnh chụp bằng giá trị. Sau khi distance[u] giảm, phần tử (du,u) cũ không tự thay đổi.

Ví dụ heap đã chứa (10,u), rồi tìm được đường dài 3:

~~~text
distance[u] = 3
thêm (3,u) vào heap
(10,u) vẫn còn trong heap
~~~

Mảng distance là nơi giữ nhãn hiện tại. Heap giữ các đề nghị cần xét, bao gồm cả những đề nghị đã lỗi thời.

Không dùng một bản ghi lấy khỏi heap làm bằng chứng rằng nó vẫn là khoảng cách mới nhất. Phải đối chiếu với distance[u].

## 3. Nới lỏng và thêm một bản ghi mới

Khi lấy một trạng thái hợp lệ (du,u), xét cạnh u→v có trọng số w:

~~~text
candidate = du + w
~~~

Nếu:

~~~text
candidate < distance[v]
~~~

thì tìm được đường tốt hơn:

~~~text
distance[v] = candidate
parent[v] = u
thêm (candidate,v) vào heap
~~~

Nếu candidate bằng distance[v], không có cải thiện khoảng cách. Chương trình chính không thay parent và không đẩy thêm một bản ghi vì trường hợp bằng nhau.

### 3.1. Vì sao dùng dấu nhỏ hơn nghiêm ngặt?

Nếu dùng:

~~~cpp
if (candidate <= distance[v]) {
    distance[v] = candidate;
    heap.push({candidate, v});
}
~~~

một chu trình trọng số 0 có thể sinh vô hạn các bản ghi bằng nhau:

~~~text
u -> v, w=0
v -> u, w=0
~~~

Mỗi lần đi qua chu trình, khoảng cách không đổi nhưng code vẫn đẩy tiếp. Những bản ghi ấy đều có thể vượt qua kiểm tra du == distance[u], nên bộ lọc trạng thái cũ không ngăn được vòng lặp này.

Dấu < bảo đảm mỗi push sau khởi tạo gắn với một lần giảm thực sự. Nó cũng tránh việc thay parent tùy tiện qua các cạnh bằng khoảng cách.

Nếu đề yêu cầu thống kê tất cả đường ngắn nhất hoặc một quy tắc phá hòa, cần xử lý riêng trường hợp bằng nhau theo đúng bài toán. Không đổi < thành <= rồi coi mọi yêu cầu phụ đã được giải quyết.

### 3.2. Có cần xóa bản ghi cũ ngay không?

Một heap có hỗ trợ decrease-key và vị trí của từng đỉnh có thể cập nhật khóa tại chỗ. Nhưng std::priority_queue không cung cấp giao diện đó.

Cách lưu nhiều bản ghi cho phép:

- Không cần tìm phần tử cũ trong heap.
- Mỗi cải thiện chỉ push một cặp mới.
- Mỗi lần pop kiểm tra tính hợp lệ trong O(1).
- Bỏ các cặp lỗi thời khi chúng tự nổi lên đầu.

Đây là cách loại bỏ lười theo phiên bản nhãn khoảng cách. Nó làm heap có thể chứa O(m) trạng thái, thay vì chỉ tối đa n đỉnh như một cấu trúc giảm khóa tại chỗ.

Cách giữ nhiều cặp rồi bỏ cặp không còn bằng nhãn hiện tại được mô tả trong [cp-algorithms: Dijkstra on sparse graphs](https://cp-algorithms.com/graph/dijkstra_sparse.html#priority_queue). Phần quan trọng không chỉ là thêm heap, mà còn là tránh xử lý lại danh sách cạnh từ những cặp đã lỗi thời.

## 4. Tạo min-heap trong C++17

priority_queue mặc định đưa phần tử lớn nhất lên top. Dijkstra cần khoảng cách nhỏ nhất.

Khai báo:

~~~cpp
using State = pair<long long, int>;

priority_queue<
    State,
    vector<State>,
    greater<State>
> heap;
~~~

Cặp được so theo thứ tự từ điển:

1. So khoảng cách ở trường first.
2. Nếu bằng nhau, so mã đỉnh ở trường second.

Vì vậy, lưu:

~~~cpp
heap.push({distance[v], v});
~~~

Không đảo thành {v,distance[v]} rồi mong heap ưu tiên khoảng cách. Khi đỉnh đứng trước, thứ tự ưu tiên trở thành theo mã đỉnh.

### 4.1. Lấy top trước rồi pop

~~~cpp
auto [du, u] = heap.top();
heap.pop();
~~~

Structured binding ở đây lấy các giá trị để dùng sau pop. Không giữ một tham chiếu tới heap.top() rồi pop trước khi đọc, vì phần tử top cũ đã bị loại và vùng chứa có thể thay đổi.

Phải kiểm tra heap không rỗng trước top và pop, thường qua điều kiện:

~~~cpp
while (!heap.empty()) {
    // ...
}
~~~

Theo [cppreference: std::priority_queue](https://en.cppreference.com/cpp/container/priority_queue), greater làm phần tử nhỏ nhất xuất hiện ở top; đọc top có chi phí hằng và các thao tác heap thêm/lấy có chi phí logarit theo kích thước heap.

### 4.2. Tránh comparator đọc trực tiếp mảng distance đang đổi

Một ý tưởng dễ sai là chỉ lưu mã đỉnh trong heap và để comparator so:

~~~text
distance[a] với distance[b]
~~~

Khi distance của một đỉnh thay đổi, các phần tử đã nằm trong heap không tự được sắp lại. Thứ tự tương đối mà comparator sử dụng có thể đã đổi trong khi cấu trúc heap vẫn giữ bố trí cũ.

Cách lưu cặp (distanceSnapshot,vertex) tránh vấn đề này: khóa của từng phần tử heap không đổi sau khi thêm. Đổi nhãn tạo một phần tử mới.

Một heap có thao tác cập nhật khóa được thiết kế đúng là câu chuyện khác. Không biến một priority_queue thường thành heap giảm khóa chỉ bằng comparator truy cập dữ liệu ngoài.

## 5. Bỏ trạng thái cũ trước khi duyệt cạnh

Lõi vòng lặp:

~~~cpp
auto [du, u] = heap.top();
heap.pop();

if (du != distance[u]) {
    continue;
}

for (const auto& arc : adjacency[u]) {
    // Thu noi long.
}
~~~

Nếu du không bằng nhãn hiện tại, một đường tốt hơn tới u đã được tìm ra sau khi bản ghi ấy được thêm. Không cần quét các cạnh đi ra của u cho đường cũ nữa.

### 5.1. Ví dụ nhỏ nhất tạo trạng thái cũ

~~~text
s -> u, w=10
s -> a, w=1
a -> u, w=1
~~~

Diễn biến:

~~~text
bắt đầu: heap có (0,s)

lấy (0,s):
    distance[u] = 10, push (10,u)
    distance[a] = 1,  push (1,a)

lấy (1,a):
    distance[u] = 2, push (2,u)

lấy (2,u):
    2 == distance[u] -> xử lý u

lấy (10,u):
    10 != distance[u] -> bỏ
~~~

Heap không hỏng khi chứa cả (2,u) và (10,u). Đó là trạng thái dự kiến của cách cài đặt.

### 5.2. Vì sao kiểm tra trước vòng cạnh?

Nếu một đỉnh có nhiều bản ghi cũ và nhiều cạnh đi ra, quét danh sách cạnh của nó sau mỗi lần pop có thể lặp lại lượng công việc rất lớn.

Khi có kiểm tra, mọi bản ghi cũ chỉ tốn một lần pop và một phép so sánh. Danh sách kề chỉ được quét ở lần xử lý hợp lệ để chốt đỉnh.

Nếu bỏ kiểm tra nhưng vẫn nới lỏng bằng dấu <, một số cài đặt vẫn có thể cho đúng khoảng cách trên đầu vào không âm. Điều đó không bảo toàn phân tích hiệu năng của phiên bản chuẩn. Không dùng vài ca đúng để kết luận bộ lọc không cần thiết.

Dùng distance[u] thay du trong vòng cạnh cũng không giải quyết việc quét lại danh sách kề. Nhãn có thể đúng, nhưng cùng những cạnh ấy vẫn bị xét nhiều lần bởi các bản ghi cũ.

### 5.3. Dùng du > distance[u] hay du != distance[u]?

Với nhãn chỉ giảm và mỗi bản ghi được push từ nhãn lúc ấy, một trạng thái cũ có:

~~~text
du > distance[u]
~~~

Trạng thái có du < distance[u] không xuất hiện nếu bất biến được giữ đúng. Vì vậy, hai cách kiểm tra có thể tương đương trong mô hình này.

Code dùng != vì nó thể hiện trực tiếp: chỉ xử lý ảnh chụp khớp nhãn hiện tại. Nếu sau khi sửa chương trình có du < distance[u], cần tìm lỗi bất biến thay vì im lặng xử lý nó như bình thường.

So sánh này là so sánh số nguyên chính xác. Với trọng số dấu phẩy động, cần thiết kế riêng cách xử lý sai số; không thay bằng một epsilon tùy ý rồi giả định toàn bộ chứng minh vẫn giữ nguyên.

### 5.4. Không cần đánh dấu visited khi push

Đưa một đỉnh vào heap chỉ có nghĩa đã tìm được một đường tạm. Chưa chốt được nó.

Nếu đánh dấu visited[v] = true ngay lúc push (10,v) rồi cấm cải thiện sau đó, đường dài 2 trong ví dụ sẽ bị bỏ và đáp án sai.

Có thể dùng một phiên bản đánh dấu settled khi lấy đỉnh hợp lệ nhỏ nhất ra. Tuy nhiên, trong code lưu nhiều cặp và chỉ push khi giảm nghiêm ngặt, kiểm tra du == distance[u] đã đủ để bỏ những trạng thái cũ; không cần thêm một mảng settled chỉ cho mục tiêu ấy.

“Đã thấy”, “đang có một nhãn hữu hạn” và “đã chốt khoảng cách” là ba trạng thái khác nhau. Không dùng quy tắc visited của BFS ngay khi thêm vào queue cho Dijkstra mà không xét khác biệt này.

## 6. Lần theo một đồ thị có nhiều lần cải thiện

Dùng nhãn 1..6 và nguồn 1. Các cạnh có hướng theo thứ tự:

| Mã cạnh | Từ | Đến | Trọng số |
|---:|---:|---:|---:|
| 1 | 1 | 2 | 10 |
| 2 | 1 | 3 | 1 |
| 3 | 3 | 2 | 1 |
| 4 | 2 | 4 | 2 |
| 5 | 3 | 4 | 10 |
| 6 | 1 | 4 | 100 |
| 7 | 4 | 5 | 0 |
| 8 | 2 | 5 | 8 |

Đỉnh 6 không có đường từ nguồn.

Các lần pop được liệt kê theo thứ tự min-heap của cặp (khoảng cách, nhãn đỉnh):

| Pop | Đối chiếu nhãn | Xử lý chính |
|---|---|---|
| (0,1) | Hợp lệ | Tạo nhãn 2=10, 3=1, 4=100 |
| (1,3) | Hợp lệ | Giảm nhãn 2 xuống 2, nhãn 4 xuống 11 |
| (2,2) | Hợp lệ | Giảm nhãn 4 xuống 4, tạo nhãn 5=10 |
| (4,4) | Hợp lệ | Giảm nhãn 5 xuống 4 qua cạnh trọng số 0 |
| (4,5) | Hợp lệ | Không có cạnh đi ra |
| (10,2) | Cũ, nhãn 2 đang là 2 | Bỏ |
| (10,5) | Cũ, nhãn 5 đang là 4 | Bỏ |
| (11,4) | Cũ, nhãn 4 đang là 4 | Bỏ |
| (100,4) | Cũ, nhãn 4 đang là 4 | Bỏ |

Khoảng cách cuối:

~~~text
đỉnh:      1  2  3  4  5   6
distance:  0  2  1  4  4  INF
~~~

Đường tới 5:

~~~text
1 -> 3 -> 2 -> 4 -> 5
tổng = 1 + 1 + 2 + 0 = 4
mã cạnh = [2, 3, 4, 7]
~~~

Các trạng thái hợp lệ có khoảng cách không giảm, nhưng có thể bằng nhau vì cạnh 0. Parent của 5 là 4 dù distance[5] bằng distance[4].

Những cặp cũ không làm thay đổi nhãn. Sau khi heap rỗng, distance[6] vẫn INF, khác hoàn toàn một đỉnh tới được với khoảng cách 0.

## 7. Chốt khoảng cách: vì sao trọng số không âm là đủ?

Khi một bản ghi hợp lệ (du,u) được lấy ra nhỏ nhất, nó đại diện cho nhãn hiện tại distance[u].

Ta chứng minh nhãn ấy đã bằng δ(u). Giả sử ngược lại còn một đường ngắn hơn từ nguồn tới u.

Trên một đường ngắn nhất ấy, xét đỉnh y đầu tiên chưa được chốt và đỉnh x ngay trước nó đã được chốt. Nếu u là nguồn thì khoảng cách 0 đã đúng; với trường hợp còn lại, đoạn đầu như vậy tồn tại.

Khi x được xử lý, cạnh x→y được nới lỏng. Vì khoảng cách của x đã đúng, nhãn y không lớn hơn độ dài tiền tố ngắn nhất tới y.

Mọi cạnh phía sau y đều không âm, nên:

~~~text
distance[y] <= δ(y) <= δ(u)
~~~

Mặt khác, nhãn hữu hạn là độ dài một đường thật, nên distance[y] không thể nhỏ hơn δ(y); nhãn của y đạt đúng δ(y) trong lập luận này.

Bản ghi hiện tại cho y hoặc một bản ghi còn tốt hơn phải đang chờ xử lý. Do heap lấy nhãn hợp lệ nhỏ nhất:

~~~text
distance[u] <= distance[y] <= δ(u)
~~~

Nhưng distance[u] ≥ δ(u), nên phải bằng nhau. Mâu thuẫn với giả thiết u có nhãn quá lớn.

Điều kiện không âm được dùng ở bước tiền tố không dài hơn toàn đường. Cạnh âm có thể làm phần sau giảm tổng và phá bước suy luận ấy.

Bản ghi cũ không ảnh hưởng lựa chọn này: chúng bị loại trước khi chốt. Sau khi một đỉnh đã được xử lý hợp lệ, không thể có một lần giảm nghiêm ngặt về sau theo chính lập luận Dijkstra.

Nhờ đó, với cách push chỉ khi giảm:

- Mỗi đỉnh tới được có một lần xử lý hợp lệ.
- Mọi lần pop khác của nó là trạng thái cũ.
- Các cạnh đi ra của nó chỉ được quét một lần trong lượt chạy.


## 8. Chọn kiểu số và INF từ ràng buộc

Một lời giải đúng về thuật toán vẫn có thể sai nếu tổng khoảng cách tràn kiểu số hoặc giá trị INF quá nhỏ.

Bài minh họa dùng:

~~~text
1 <= n <= 200000
0 <= m <= 400000
0 <= w <= 10^12
~~~

Khoảng cách phải dùng long long. Một cạnh tới 10^12 đã vượt miền int có dấu 32 bit.

### 8.1. Cận cho khoảng cách ngắn nhất hữu hạn

Khi mọi trọng số không âm, nếu có đường từ s tới v thì có một đường ngắn nhất không lặp đỉnh: loại một chu trình không âm không làm tổng tăng.

Đường đơn có nhiều nhất n−1 cạnh, nên có cận:

~~~text
δ(v) <= (n-1) * Wmax
     <= 199999 * 10^12
     = 199999000000000000
     < 2 * 10^17
~~~

Chọn:

~~~cpp
constexpr long long INF =
    numeric_limits<long long>::max() / 4;
~~~

Trong môi trường long long 64 bit thông thường, INF xấp xỉ 2,3*10^18, lớn hơn mọi đáp án hữu hạn của bài và có khoảng đệm so với giới hạn kiểu.

Mã đỉnh, mã cạnh và số lượng phần tử vẫn có thể dùng int theo các cận trên. Không cần đổi mọi biến thành long long chỉ vì khoảng cách cần kiểu ấy.

### 8.2. Không cộng INF như một khoảng cách thật

Chỉ nguồn được đưa vào heap lúc đầu. Mỗi bản ghi mới được push từ một khoảng cách hữu hạn sau khi nới lỏng thành công. Không đưa mọi đỉnh với nhãn INF vào heap.

Vì vậy, một trạng thái hợp lệ lấy ra có du < INF. Trước phép cộng, chương trình còn kiểm tra:

~~~cpp
if (arc.weight > INF - du) {
    continue;
}
~~~

Sau khi biết du < INF và trọng số không âm, INF−du không tràn. Điều kiện loại những ứng viên không nằm dưới mức trần được biểu diễn bằng INF.

Nếu tổng bằng INF, nó không cải thiện nhãn INF. Trong phạm vi ràng buộc đã cho, đáp án hữu hạn thật sự nhỏ hơn INF rất xa, nên việc không giữ các ứng viên chạm mức trần không làm mất lời giải cần trả.

Bộ bảo vệ phép cộng không thay cho việc chọn INF đủ lớn. Nếu bài cho một đáp án hữu hạn ≥ INF, code sẽ không biểu diễn đúng nó và có thể trả UNREACHABLE. Phải đổi cận hoặc cách biểu diễn, không chỉ thêm một if chống tràn.

### 8.3. Kiểu của các toán hạng quan trọng trước phép gán

Sai thường gặp:

~~~cpp
int du, w;
long long candidate = du + w;
~~~

Phép cộng được thực hiện bằng int trước, có thể đã tràn rồi mới chuyển sang long long.

Trong code chính, du, distance, weight và candidate đều có kiểu i64. Nếu một công thức cận dùng n và Wmax kiểu hẹp, cần nâng kiểu trước phép nhân, chẳng hạn:

~~~cpp
long long bound = 1LL * (n - 1) * maxWeight;
~~~

Giá trị maxWeight cũng phải vừa kiểu đã dùng để đọc nó.

### 8.4. Trọng số số thực là một thiết kế khác

Nếu đề dùng độ dài thực, việc so du != distance[u] dựa trên ảnh chụp cùng giá trị đã push thường vẫn có một ý nghĩa cụ thể, nhưng nới lỏng và kiểm chứng kết quả chịu sai số làm tròn.

Không thay mọi long long bằng double rồi giữ nguyên tuyên bố về so sánh chính xác, INF, tổng đường và quy tắc hòa. Bài học này giới hạn ở trọng số nguyên để tách rõ vấn đề heap và trạng thái cũ.

## 9. Chương trình C++17 hoàn chỉnh

Chương trình tính toàn bộ khoảng cách từ một nguồn rồi trả lời nhiều truy vấn DIST hoặc PATH.

Đầu vào:

~~~text
n m q directed source
m dòng u v w
q dòng DIST target hoặc PATH target
~~~

Quy ước:

- Các đỉnh và mã cạnh đầu vào dùng từ 1.
- directed = 1: cạnh có hướng u→v.
- directed = 0: cạnh vô hướng.
- Cạnh đầu tiên có mã 1, cạnh sau có mã 2, …
- 1 ≤ n ≤ 200 000; 0 ≤ m ≤ 400 000; 0 ≤ q ≤ 200 000.
- 0 ≤ w ≤ 10^12.
- Có thể có cạnh song song và khuyên.
- Đồ thị giữ nguyên sau khi dựng.
- Chỉ cần một đường có tổng trọng số nhỏ nhất, không yêu cầu đường có ít cạnh nhất trong các đường cùng tổng.

DIST in khoảng cách hoặc UNREACHABLE.

PATH tới đỉnh tới được in ba dòng:

~~~text
tổng trọng số
các đỉnh của đường từ nguồn tới đích
các mã cạnh tương ứng
~~~

PATH tới nguồn có tổng 0, dòng đỉnh chứa nguồn, dòng mã cạnh rỗng. PATH tới đỉnh không tới được chỉ in UNREACHABLE.

~~~cpp
#include <algorithm>
#include <cassert>
#include <functional>
#include <iostream>
#include <limits>
#include <queue>
#include <string>
#include <utility>
#include <vector>

using namespace std;
using i64 = long long;

constexpr i64 INF = numeric_limits<i64>::max() / 4;

struct Edge {
    int from;
    int to;
    i64 weight;
};

struct Arc {
    int to;
    i64 weight;
    int edgeId;
};

struct DijkstraResult {
    vector<i64> distance;
    vector<int> parentVertex;
    vector<int> parentEdge;
};

DijkstraResult dijkstra(
    const vector<vector<Arc>>& adjacency,
    int source
) {
    int n = static_cast<int>(adjacency.size());
    assert(0 <= source && source < n);

    DijkstraResult result{
        vector<i64>(n, INF),
        vector<int>(n, -1),
        vector<int>(n, -1)
    };

    using State = pair<i64, int>;
    priority_queue<State, vector<State>, greater<State>> heap;

    result.distance[source] = 0;
    heap.push({0, source});

    while (!heap.empty()) {
        auto [du, u] = heap.top();
        heap.pop();

        // Anh chup nay khong con la nhan moi nhat cua u.
        if (du != result.distance[u]) {
            continue;
        }

        for (const Arc& arc : adjacency[u]) {
            assert(arc.weight >= 0);

            // Giu phep cong trong mien duoc bieu dien duoi INF.
            if (arc.weight > INF - du) {
                continue;
            }

            i64 candidate = du + arc.weight;
            int v = arc.to;

            if (candidate < result.distance[v]) {
                result.distance[v] = candidate;
                result.parentVertex[v] = u;
                result.parentEdge[v] = arc.edgeId;
                heap.push({candidate, v});
            }
        }
    }

    return result;
}

template <typename T>
void printLine(const vector<T>& values) {
    for (int i = 0; i < static_cast<int>(values.size()); ++i) {
        if (i > 0) {
            cout << ' ';
        }
        cout << values[i];
    }
    cout << '\n';
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q, directedInput, source;
    if (!(cin >> n >> m >> q >> directedInput >> source)) {
        return 0;
    }
    --source;

    assert(1 <= n && n <= 200000);
    assert(0 <= m && m <= 400000);
    assert(0 <= q && q <= 200000);
    assert(directedInput == 0 || directedInput == 1);
    assert(0 <= source && source < n);

    bool directed = directedInput == 1;

    vector<Edge> edges;
    edges.reserve(m);
    vector<vector<Arc>> adjacency(n);

    for (int edgeId = 0; edgeId < m; ++edgeId) {
        int u, v;
        i64 w;
        cin >> u >> v >> w;
        --u;
        --v;

        assert(0 <= u && u < n);
        assert(0 <= v && v < n);
        assert(0 <= w && w <= 1000000000000LL);

        edges.push_back({u, v, w});
        adjacency[u].push_back({v, w, edgeId});

        if (!directed) {
            adjacency[v].push_back({u, w, edgeId});
        }
    }

    DijkstraResult result = dijkstra(adjacency, source);

    for (int queryIndex = 0; queryIndex < q; ++queryIndex) {
        string command;
        int target;
        cin >> command >> target;
        --target;

        assert(command == "DIST" || command == "PATH");
        assert(0 <= target && target < n);

        if (result.distance[target] == INF) {
            cout << "UNREACHABLE\n";
            continue;
        }

        if (command == "DIST") {
            cout << result.distance[target] << '\n';
            continue;
        }

        vector<int> vertexPath;
        vector<int> edgePath;

        for (int v = target; v != source;
             v = result.parentVertex[v]) {
            int u = result.parentVertex[v];
            int edgeId = result.parentEdge[v];
            assert(u != -1 && edgeId != -1);

            const Edge& edge = edges[edgeId];
            bool forward = edge.from == u && edge.to == v;
            bool backward = !directed
                         && edge.from == v && edge.to == u;
            assert(forward || backward);
            assert(result.distance[u] + edge.weight
                   == result.distance[v]);

            vertexPath.push_back(v + 1);
            edgePath.push_back(edgeId + 1);
        }

        vertexPath.push_back(source + 1);
        reverse(vertexPath.begin(), vertexPath.end());
        reverse(edgePath.begin(), edgePath.end());

        cout << result.distance[target] << '\n';
        printLine(vertexPath);
        printLine(edgePath);
    }

    return 0;
}
~~~

### 9.1. Ví dụ

Đầu vào:

~~~text
6 8 4 1 1
1 2 10
1 3 1
3 2 1
2 4 2
3 4 10
1 4 100
4 5 0
2 5 8
DIST 5
PATH 5
DIST 6
DIST 1
~~~

Đầu ra:

~~~text
4
4
1 3 2 4 5
2 3 4 7
UNREACHABLE
0
~~~

Dòng 4 đầu tiên là đáp án DIST 5. Ba dòng tiếp theo thuộc PATH 5.

Code tính hết các đỉnh trước khi trả lời, nên DIST tới mọi đỉnh có thể dùng cùng bảng. Đỉnh 6 không tới được vẫn giữ INF và không bị đưa vào heap.

### 9.2. Lưu mã cạnh khi có cạnh song song

Nếu hai cạnh cùng nối u tới v có trọng số khác nhau, parentVertex[v] = u chưa cho biết cạnh nào đã tạo đường ngắn nhất. parentEdge lưu đúng id ở lần giảm nhãn.

edges giữ mỗi cạnh logic một lần để truy vết. Với vô hướng, hai bản ghi trong adjacency dùng cùng id và trọng số.

Không sort lại edges theo trọng số sau khi đã gán id mà không cập nhật các liên kết. Vị trí edges[id] cần tiếp tục chứa cạnh đúng mà parentEdge và adjacency tham chiếu.

Việc lưu cả trọng số trong Arc và Edge tạo một bản sao phục vụ truy cập và kiểm chứng rõ ràng. Nếu bộ nhớ chặt, có thể chỉ giữ edgeId trong Arc rồi tra trọng số từ edges; cần tính hệ số bộ nhớ và chi phí truy cập của cách mình chọn.

### 9.3. Parent không bắt buộc giảm khoảng cách nghiêm ngặt

Với cạnh trọng số 0:

~~~text
distance[parent[v]] = distance[v]
~~~

nên không chứng minh đường parent không có chu trình chỉ bằng câu “khoảng cách giảm sau mỗi bước”.

Lập luận đúng dựa trên thứ tự xử lý hợp lệ:

- Một lần gán parent[v] = u xảy ra khi u đang được xử lý hợp lệ.
- Khi ấy u đã có khoảng cách được chốt.
- Một đỉnh v đã được chốt không thể còn được giảm nghiêm ngặt.
- Vì chỉ đổi parent khi giảm nghiêm ngặt, cha cuối cùng của mỗi đỉnh khác nguồn được xử lý trước đỉnh ấy.

Lần theo parent đi ngược thứ tự chốt, nên không tạo chu trình. Nguồn không được cải thiện xuống dưới 0 vì mọi trọng số không âm, nên parent của nguồn giữ −1.

Nếu tùy ý cập nhật parent trong trường hợp khoảng cách bằng nhau, lập luận này có thể không giữ. Một chu trình cạnh 0 có thể làm parent trỏ vòng nếu không có quy tắc bổ sung.

### 9.4. Các assert không thay cho giả thiết bài toán

Các assert kiểm tra một số miền dữ liệu và quan hệ trong đường khôi phục. Khi biên dịch với NDEBUG, chúng có thể bị tắt.

Chương trình dựa trên cam kết đầu vào không âm và giới hạn đã nêu; nó không phải một bộ xử lý tự chọn thuật toán khi thấy cạnh âm. Nếu bài có thể có cạnh âm, phải chọn lời giải khác ngay từ bước phân tích.

Các kiểm tra đường chỉ chạy khi có truy vấn PATH. Không dùng việc chưa thấy assertion thất bại để kết luận mọi khoảng cách đúng trên dữ liệu ngoài giả thiết.

## 10. Độ phức tạp chính xác của heap giữ nhiều bản ghi

Để tránh nhầm hệ số hai của đồ thị vô hướng, gọi M là tổng số bản ghi cạnh đi ra trong adjacency:

~~~text
có hướng: M = m
vô hướng: M = 2m theo cách lưu của bài
~~~

### 10.1. Số lần quét cạnh

Theo tính đúng Dijkstra, mỗi đỉnh tới được có một lần pop hợp lệ. Các lần pop khác của cùng đỉnh có khoảng cách cũ và bị bỏ trước vòng cạnh.

Vì vậy, mỗi bản ghi kề có đỉnh xuất phát tới được được xét một lần. Tổng số lần thử nới lỏng không vượt M.

### 10.2. Số lần push và pop

Mỗi lần nới lỏng thành công được tạo bởi một bản ghi cạnh đang được xét. Một bản ghi được xét một lần, nên có tối đa M lần cải thiện thành công.

Cộng trạng thái nguồn:

~~~text
số push <= M + 1
số pop <= M + 1 nếu chạy tới heap rỗng
kích thước heap lớn nhất = O(M+1)
~~~

Heap có thể giữ nhiều hơn n phần tử. Không dùng cận bộ nhớ O(n) riêng cho heap lưu nhiều ảnh chụp.

### 10.3. Cận tổng

Với thao tác heap có chi phí O(log kích thước heap):

~~~text
thời gian:
O(n + M + (M+1)*log(M+2))
~~~

Có thể rút gọn thành O(n + (M+1) log(M+2)). Cách viết có +2 trong log giữ ý nghĩa cả khi m = 0.

Bộ nhớ gồm adjacency, dữ liệu cạnh, distance, parent và heap:

~~~text
O(n+M)
~~~

với M cùng bậc m trong cả hai loại đồ thị đã nêu.

### 10.4. Khi nào thường viết O((n+m) log n)?

Trong đồ thị đơn, m bị chặn bởi một đa thức bậc hai theo n. Khi n đủ lớn và m ≥ 1:

~~~text
log m = O(log n)
~~~

Vì vậy, cận heap thường được trình bày là O((n+m) log n), hoặc O(m log n) trong bối cảnh số đỉnh và cạnh tới được có quan hệ thích hợp.

Với đa đồ thị có số cạnh song song độc lập với n, giữ log(m+2) phản ánh trực tiếp kích thước heap hơn. Một đỉnh có thể được cải thiện qua nhiều cạnh song song trước khi được lấy ra.

Không bỏ thành phần O(n) nếu có nhiều đỉnh cô lập: khởi tạo các mảng vẫn cần thời gian tuyến tính theo n, dù nguồn không có cạnh.

### 10.5. Nếu không bỏ trạng thái cũ

Mỗi lần pop một ảnh chụp cũ có thể lại quét toàn bộ d_out(u) bản ghi của u. Tổng công việc khi ấy có dạng:

~~~text
tổng theo u của
số_bản_ghi_được_pop_cho_u * d_out(u)
~~~

Nó không còn bị chặn đơn giản bởi M. Một đỉnh có nhiều lần cải thiện và bậc ra lớn có thể làm số lượt xét cạnh tăng mạnh.

Bỏ trạng thái cũ không xóa chi phí pop các bản ghi ấy, nhưng giảm phần làm việc sau pop xuống O(1). Đây là điều giữ tổng số lần quét danh sách kề tuyến tính theo M.

### 10.6. Chọn heap hay bản quét n²

Với đồ thị thưa lớn, quét n đỉnh để chọn min lặp lại n lần thường quá tốn so với heap.

Với đồ thị dày và n vừa, bản Dijkstra chọn min bằng một vòng quét có cận O(n²+m), có thể phù hợp và đơn giản hơn về dữ liệu ưu tiên. Heap không tự tốt hơn trên mọi mật độ hoặc môi trường.

Nếu đầu vào là ma trận, riêng đọc n² ô đã tốn O(n²). Nếu đầu vào là danh sách cạnh thưa, chuyển sang ma trận có thể làm bộ nhớ tăng quá mức.

Chọn theo cả n, m, biểu diễn đầu vào và thao tác của bài. Bài này tập trung vào cài đặt heap cho danh sách kề thưa, không khẳng định mọi bài Dijkstra đều phải dùng heap.


## 11. Dừng sớm đúng thời điểm

Chương trình chính tính mọi khoảng cách vì có nhiều truy vấn đích. Nếu chỉ cần một đích t, có thể dừng sớm khi t được lấy ra bằng một trạng thái hợp lệ.

Luồng nên viết:

~~~cpp
auto [du, u] = heap.top();
heap.pop();

if (du != distance[u]) {
    continue;
}

if (u == target) {
    break;
}

for (const Arc& arc : adjacency[u]) {
    // Noi long.
}
~~~

Lúc này distance[t] đã được chốt theo chứng minh Dijkstra. Không cần duyệt các cạnh đi ra của t nếu chỉ hỏi khoảng cách và một đường từ nguồn tới t.

### 11.1. Không dừng khi lần đầu phát hiện đích

Với:

~~~text
s -> t, w=10
s -> a, w=1
a -> t, w=1
~~~

Sau khi xử lý s, t đã có nhãn 10 nhưng còn đường dài 2 chưa được phát hiện. Dừng khi push t sẽ trả sai.

BFS đơn vị có thể chốt khoảng cách khi phát hiện lần đầu nhờ cấu trúc các lớp. Dijkstra trên trọng số không âm tổng quát chốt khi lấy nhãn hợp lệ nhỏ nhất ra, không phải khi tìm được một nhãn hữu hạn.

### 11.2. Kết quả tới các đỉnh khác sau khi dừng

Nếu dừng ở t, một số đỉnh khác có thể:

- Đã được chốt.
- Có nhãn hữu hạn nhưng còn là tạm.
- Giữ INF dù thực tế có đường đi.

Không dùng cả bảng ấy để trả mọi truy vấn DIST như thể đã chạy tới heap rỗng.

Cần xác định giao diện của hàm: trả riêng đáp án cho một đích, trả tập đỉnh đã chốt, hay chạy đủ để bảo đảm toàn bộ distance. Tránh tối ưu dừng sớm bên trong rồi giữ nguyên hợp đồng “mọi khoảng cách đã đúng”.

### 11.3. Nhiều đích cần hỏi

Nếu đã biết một tập đích, có thể theo dõi số đích phân biệt còn chưa được chốt và dừng khi tất cả đã được xử lý hợp lệ.

Không giảm bộ đếm khi một đích chỉ vừa được push. Không đếm cùng một đích nhiều lần nếu danh sách truy vấn có bản sao.

Nếu một đích không tới được, heap có thể rỗng trước khi bộ đếm về 0. Khi ấy kết luận các đích chưa chốt là không tới được trong lượt chạy đầy đủ ấy.

### 11.4. Chỉ cần các đỉnh trong bán kính R

Nếu chỉ quan tâm các đỉnh có khoảng cách không quá R, có thể dừng sau khi lấy một trạng thái hợp lệ nhỏ nhất với du > R.

Các trạng thái còn lại không thể tạo ra đỉnh có khoảng cách nhỏ hơn qua cạnh không âm. Nhưng bảng distance của các đỉnh ngoài bán kính chưa phải tập đáp án đầy đủ cho một bài khác.

Mỗi điều kiện dừng phải gắn với kết quả thật sự cần tính. Một tối ưu hợp lệ cho câu hỏi bán kính không đồng nghĩa hợp lệ cho tổng khoảng cách tới tất cả đỉnh.

## 12. Đường bằng nhau và những yêu cầu phụ

### 12.1. Một đường ngắn nhất bất kỳ

Chương trình chỉ đổi parent khi candidate < distance[v]. Nếu tìm được đường khác cùng tổng, giữ đường đang có.

Thứ tự cạnh và quy tắc so sánh cặp trong heap có thể ảnh hưởng đường cụ thể được giữ. Tổng trọng số vẫn đúng.

Không cần sort mọi danh sách kề nếu đề chấp nhận bất kỳ đường ngắn nhất. Sort tăng tiền xử lý và không tự tạo được mọi loại ưu tiên đường mà đề có thể yêu cầu.

### 12.2. Ít cạnh nhất trong các đường cùng tổng

Câu hỏi này tối ưu một cặp:

~~~text
(tổng trọng số, số cạnh)
~~~

So sánh tổng trước, nếu bằng thì so số cạnh. Có thể thiết kế nhãn và trạng thái heap theo cặp mục tiêu ấy, chẳng hạn trạng thái gồm:

~~~text
(totalWeight, edgeCount, vertex)
~~~

Khi nới lỏng, một cạnh cộng (w,1) vào mục tiêu. Nếu cập nhật cả hai thành phần của nhãn, bộ lọc trạng thái cũ cũng phải kiểm tra cả hai, không chỉ tổng trọng số.

Đây là một thay đổi nhất quán về mục tiêu, không phải chỉ thêm if sửa parent khi cùng tổng. Với cạnh 0, đường ít cạnh hơn vẫn là một ưu tiên có ý nghĩa và cần được truyền tới các đỉnh phía sau.

Phải kiểm tra kiểu cho tổng và số cạnh theo ràng buộc. Chương trình chính chưa cài đặt mục tiêu phụ này.

### 12.3. Đường nhỏ nhất theo thứ tự từ điển

So mã đỉnh trong pair khi hai khoảng cách bằng nhau chỉ quyết định trạng thái nào được lấy trước. Nó không tự chứng minh toàn bộ dãy đỉnh của đường tới đích nhỏ nhất theo thứ tự từ điển.

Ưu tiên cha có mã nhỏ hơn cũng không luôn tương đương ưu tiên cả đường từ nguồn. Hai đường có thể khác nhau ở một đỉnh rất sớm, trước khi tới cha cuối.

Nếu đề yêu cầu thứ tự từ điển, cần một lập luận riêng trên đường ngắn nhất và cách so hoặc khôi phục đường. Không quảng cáo quy tắc pair mặc định là lời giải cho mục tiêu ấy.

### 12.4. Đếm số đường ngắn nhất

Một công thức đếm khi bằng khoảng cách có thể phù hợp với một số giả thiết, nhưng không được sao chép vô điều kiện vào mọi đồ thị không âm.

Các cạnh 0 có thể nối những đỉnh cùng khoảng cách và tạo phụ thuộc chưa được truyền xong theo thứ tự pop. Chu trình tổng 0 còn làm số hành trình ngắn nhất cho phép lặp cạnh hoặc đỉnh có thể vô hạn.

Cần xác định đề đếm:

- Đường đơn, không lặp đỉnh.
- Hành trình có thể lặp.
- Dãy cạnh, có phân biệt cạnh song song.
- Kết quả theo modulo nào.
- Trọng số có dương nghiêm ngặt hay cho phép 0.

Bài này chỉ trả một đường ngắn nhất và khoảng cách. Nó không suy số lượng đường từ việc heap đã xử lý mỗi đỉnh một lần.

## 13. Các mẫu mở rộng vẫn giữ bộ lọc trạng thái cũ

### 13.1. Dijkstra nhiều nguồn

Nếu cần min khoảng cách từ một tập nguồn có chi phí ban đầu 0:

~~~text
với mỗi nguồn s chưa khởi tạo:
    distance[s] = 0
    push (0,s)
~~~

Sau khi thêm mọi nguồn, chạy cùng vòng heap và cùng kiểm tra du != distance[u].

Nếu danh sách nguồn trùng, không push lặp cùng một nguồn với cùng nhãn 0. Những bản ghi bằng nhau không bị bộ lọc != loại vì đều khớp distance. Mỗi bản sao có thể làm quét lại cạnh nguồn.

Nguồn trùng là một ví dụ cho thấy điều kiện stale hoạt động cùng quy tắc push: chỉ tạo một bản ghi cho mỗi lần giảm và khởi tạo không lặp.

Nếu nguồn có chi phí ban đầu khác nhau, gán các nhãn ban đầu tương ứng và dùng heap để xử lý theo chi phí. Cần xác định kết quả là min của “chi phí khởi đầu + độ dài đường”, không còn chỉ khoảng cách hình học tới nguồn gần nhất.

### 13.2. Đồ thị trạng thái

Một đỉnh có thể là:

~~~text
(u, đã_dùng_vé_giảm_giá)
(row, col, có_chìa_khóa)
(u, số_lần_hành_động_đặc_biệt)
~~~

Mã hóa đầy đủ trạng thái thành id và chạy Dijkstra trên các bước chuyển có chi phí không âm.

distance và bản ghi heap phải cùng tham chiếu toàn bộ trạng thái. Nếu chỉ giữ distance[u] trong khi khả năng đi tiếp phụ thuộc đã dùng vé hay chưa, hai trạng thái khác nhau bị gộp và có thể mất lời giải.

Cận thời gian phụ thuộc số trạng thái N và số bước chuyển M của mô hình mới, không chỉ số đỉnh đồ thị gốc. Bộ lọc trạng thái cũ giữ nguyên ý nghĩa: ảnh chụp phải khớp nhãn của đúng stateId.

### 13.3. Tới đích gần nhất trong đồ thị có hướng

Nếu cần khoảng cách từ mỗi đỉnh tới một đích t, có thể đảo cạnh rồi chạy từ t. Với nhiều đích, đảo cạnh rồi khởi tạo tất cả đích như nhiều nguồn.

Một đường u→…→t trong đồ thị gốc tương ứng một đường t→…→u trên đồ thị đảo, có cùng tổng trọng số. Điều kiện không âm vẫn phải giữ.

Chạy từ t trên đồ thị có hướng gốc thường tính một câu hỏi khác: khoảng cách từ t tới các đỉnh.

### 13.4. Dữ liệu thay đổi sau lượt chạy

distance mô tả một phiên bản đồ thị cụ thể. Nếu thay trọng số hoặc thêm/xóa cạnh, kết quả cũ không tự được sửa chỉ vì còn heap hoặc parent.

Một heap rỗng sau khi hoàn tất không lưu đủ lịch sử để xử lý mọi thay đổi động. Có thể chạy lại hoặc dùng kỹ thuật chuyên biệt theo số lần thay đổi và tính chất bài.

Không cập nhật một weight trong adjacency rồi tiếp tục trả bảng distance cũ.

## 14. Tự tạo ca kiểm thử

Các ca dưới đây giúp người học kiểm tra cài đặt. Nên đối chiếu kết quả và đếm hành vi heap để phân biệt lỗi đúng/sai với lỗi hiệu năng.

### 14.1. Nguồn duy nhất, không có cạnh

Với n = 1, m = 0:

~~~text
distance[source] = 0
parent[source] = -1
~~~

PATH tới nguồn chứa một đỉnh và không có mã cạnh.

Với n > 1, m = 0, mọi đỉnh khác nguồn phải UNREACHABLE. Ca này bắt lỗi khởi tạo khoảng cách mặc định bằng 0 hoặc INF quá mơ hồ khi in.

### 14.2. Một lần cải thiện tạo bản ghi cũ

Dùng:

~~~text
s -> u, w=10
s -> a, w=1
a -> u, w=1
~~~

Kết quả:

~~~text
distance[a] = 1
distance[u] = 2
~~~

Có thể ghi dấu vết pop:

~~~text
(0,s): hợp lệ
(1,a): hợp lệ
(2,u): hợp lệ
(10,u): cũ
~~~

Mục tiêu của ca không chỉ là đáp án 2. Kiểm tra bản ghi (10,u) không quét lại các cạnh đi ra của u.

### 14.3. Cạnh song song

~~~text
s -> v, w=9
s -> v, w=4
s -> v, w=7
~~~

Nếu duyệt theo thứ tự trên, nhãn của v giảm từ INF xuống 9 rồi 4. Cạnh 7 không cải thiện.

Khoảng cách đúng là 4 và parentEdge phải chỉ tới cạnh trọng số 4. Heap có thể còn bản ghi 9 cần bỏ.

Đổi thứ tự đầu vào làm số lần cải thiện tạm có thể đổi, nhưng đáp án cuối và tính hợp lệ đường không đổi.

### 14.4. Cạnh 0, khuyên 0 và chu trình 0

Thử:

~~~text
s -> a, w=0
a -> b, w=0
b -> a, w=0
b -> t, w=5
s -> s, w=0
~~~

Kết quả:

~~~text
distance[s] = 0
distance[a] = 0
distance[b] = 0
distance[t] = 5
~~~

Thuật toán phải kết thúc. Nếu dùng <= khi push, khuyên hoặc chu trình 0 có thể làm queue tăng mãi.

Kiểm tra đường parent không đi vòng và không giả định distance phải giảm nghiêm ngặt khi lần về nguồn.

### 14.5. Hòa khoảng cách

~~~text
s -> a, w=1
s -> b, w=1
a -> t, w=1
b -> t, w=1
~~~

Khoảng cách tới t bằng 2. Cả hai đường qua a hoặc b đều hợp lệ nếu chỉ cần một đường ngắn nhất.

Không coi code sai vì chọn đường khác mẫu trong một bài cho phép nhiều đáp án. Nếu đề có quy tắc phụ, bộ kiểm tra phải đánh giá đúng quy tắc đó.

### 14.6. Có hướng và không liên thông

Dùng:

~~~text
0 -> 1, w=3
2 -> 1, w=1
~~~

Từ nguồn 0, khoảng cách tới 1 bằng 3, còn 2 không tới được. Nếu code thêm cạnh ngược vô điều kiện, nó có thể tạo đường 0→1→2 không thuộc đồ thị.

Thử thêm một thành phần có chu trình trọng số 0 nhưng không nối nguồn. Nó không được đưa vào heap hoặc làm thay đổi kết quả của thành phần nguồn.

### 14.7. Khoảng cách vượt int

Dùng một dây gồm ba cạnh trọng số 10^12. Khoảng cách tới cuối dây bằng:

~~~text
3 * 10^12
~~~

Kiểm tra từ lúc đọc trọng số, cộng candidate, lưu heap tới in kết quả đều dùng kiểu đủ rộng.

Một biến distance kiểu long long không cứu được phép đọc vào int hoặc phép cộng int đã tràn ở bước trước.

### 14.8. Dừng sớm

Dùng lại ca s→t=10, s→a=1, a→t=1. Một hàm dừng khi phát hiện t sẽ trả 10; hàm dừng khi pop hợp lệ t phải trả 2.

Nếu kiểm tra hàm trả cả bảng sau dừng, xác nhận những đỉnh khác chưa được hứa đã hoàn tất. Đừng dùng đầu ra một phần để đối chiếu như một lượt Dijkstra đầy đủ.

### 14.9. Đối chiếu với lời giải khác trên đồ thị nhỏ

Với n nhỏ, chẳng hạn 1..8:

1. Sinh cạnh có hướng hoặc vô hướng theo đúng mô hình.
2. Cho trọng số trong 0..20, thêm các trường hợp cạnh song song và khuyên.
3. Chạy Dijkstra từ từng nguồn.
4. So sánh với Bellman–Ford hoặc Floyd–Warshall được cài đặt đúng trên dữ liệu nhỏ.
5. So sánh riêng trạng thái tới được và khoảng cách.

Với Floyd–Warshall làm chuẩn, ma trận phải giữ trọng số nhỏ nhất giữa các cạnh song song và xử lý ô vắng cạnh đúng. Trước khi cộng hai khoảng cách, kiểm tra cả hai hữu hạn để tránh cộng INF.

Lời giải chuẩn cũng có thể sai; dùng các mẫu tính tay trước khi dựa vào bộ sinh ngẫu nhiên.

Không cần đòi các đường parent trùng nhau giữa hai thuật toán. Chỉ cần đường trả ra hợp lệ và tổng trọng số bằng khoảng cách ngắn nhất.

### 14.10. Kiểm tra các quan hệ sau khi chạy đầy đủ

Nguồn:

~~~text
distance[source] = 0
parentVertex[source] = -1
~~~

Với mọi cạnh u→v có u tới được và tổng được biểu diễn an toàn:

~~~text
distance[v] <= distance[u] + w
~~~

Với mỗi đỉnh v khác nguồn có khoảng cách hữu hạn:

~~~text
parentVertex[v] là đỉnh hợp lệ
parentEdge[v] là cạnh đúng hướng nối cha tới v
distance[parentVertex[v]] + weight[parentEdge[v]]
    = distance[v]
~~~

Khi lần parent, phải tới nguồn trong tối đa n−1 cạnh. Quan hệ số học trên từng cạnh một mình chưa loại được chu trình parent trọng số 0 nếu code đã sửa parent sai ở trường hợp bằng nhau.

Các kiểm tra này là dấu hiệu cần thiết, không thay cho đối chiếu đầy đủ và chứng minh thuật toán.

## 15. Tạo dữ liệu để thấy tác dụng của stale check

Một bộ chỉ có ít bản ghi cũ có thể không làm lộ lỗi hiệu năng. Ta cần một đỉnh vừa được cải thiện nhiều lần vừa có nhiều cạnh đi ra.

Dựng đồ thị có hướng gồm:

~~~text
nguồn s
các đỉnh p1, p2, ..., pk
một đỉnh u
các đỉnh lá z1, z2, ..., zL
~~~

Các cạnh:

~~~text
s -> pi có trọng số i
pi -> u có trọng số 2k-2i
u -> zj có trọng số 0
~~~

với 1 ≤ i ≤ k và 1 ≤ j ≤ L. Mọi trọng số đều không âm.

### 15.1. Các nhãn tới u giảm dần

Khi pi được xử lý, ứng viên tới u là:

~~~text
i + (2k-2i) = 2k-i
~~~

Nó giảm theo i:

~~~text
2k-1, 2k-2, ..., k
~~~

Các pi có khoảng cách 1..k và được xử lý trước lần chốt u với khoảng cách k. Mỗi pi tạo một cải thiện và thêm một bản ghi cho u.

Sau đó, u có một trạng thái hợp lệ k và k−1 trạng thái cũ lớn hơn.

### 15.2. Có và không có bộ lọc

Với stale check:

~~~text
các cạnh u -> zj chỉ được quét một lần
~~~

Không có stale check, mỗi bản ghi u bị pop lại quét L cạnh đi ra, tạo khoảng k*L lượt xét chỉ riêng danh sách của u.

Đồ thị có O(k+L) cạnh. Nếu k và L cùng lớn, phần quét lặp có thể tăng bậc hai theo quy mô ấy, dù không có thêm cải thiện hữu ích nào ở các lần pop cũ.

Bộ lọc không làm biến mất k−1 lần pop, nhưng mỗi lần ấy dừng ngay sau một so sánh. Đây là khác biệt cần đo bằng số cạnh được xét, không chỉ số trạng thái heap.

### 15.3. Các bộ đếm khi gỡ lỗi

Có thể thêm các biến thống kê trong bản kiểm tra:

~~~text
pushCount
popCount
validPopCount
stalePopCount
edgeScanCount
maximumHeapSize
~~~

Với chương trình chính trên đồ thị không âm:

~~~text
validPopCount <= n
pushCount <= M+1
edgeScanCount <= M
stalePopCount + validPopCount = popCount
~~~

Nếu chạy tới heap rỗng, pushCount bằng popCount. Nếu dừng sớm, heap có thể còn phần tử nên hai số không cần bằng nhau.

Các bộ đếm giúp phân biệt heap phình vì nhiều cải thiện hợp lệ với quét cạnh lặp vì thiếu bộ lọc. Không in chúng vào đầu ra nộp bài khi đề chỉ yêu cầu khoảng cách hoặc đường.

## 16. Đọc kết quả từ hệ thống chấm

| Biểu hiện | Điểm cần kiểm tra |
|---|---|
| Đường ít cạnh được chọn nhưng tổng quá lớn | Đã dùng BFS thay vì chọn theo tổng trọng số |
| Đáp án bị chốt quá sớm | Đánh dấu khi push hoặc dừng ngay khi phát hiện đích |
| Trạng thái khoảng cách lớn được lấy trước | priority_queue mặc định là max-heap hoặc cặp bị đảo |
| Khoảng cách đúng ở dữ liệu nhỏ nhưng TLE | Thiếu stale check trước vòng cạnh |
| Lặp mãi với cạnh 0 | Dùng <= rồi push cả ứng viên bằng nhau |
| Chỉ sai với tổng lớn | Trọng số, candidate hoặc heap dùng int; INF quá nhỏ |
| Giá trị âm xuất hiện dù mọi w không âm | Tràn phép cộng hoặc đọc dữ liệu sai kiểu |
| Đỉnh không tới được lại có khoảng cách 0 | Khởi tạo distance sai |
| Cạnh có hướng cho đường đi ngược | Thêm hai chiều không đúng mô hình |
| Parent đi vòng qua các cạnh 0 | Cập nhật parent ở nhánh bằng nhau không có quy tắc |
| Tổng đúng nhưng mã cạnh sai | Chỉ lưu cha hoặc edgeId bị thay vị trí sau sort |
| Một số khoảng cách còn là tạm | Đã dừng ở một đích nhưng dùng cả bảng làm kết quả cuối |
| Heap chứa đỉnh bị so theo nhãn thay đổi ngoài heap | Comparator đọc distance thay vì giữ ảnh chụp khóa |

Với một ca nhỏ sai, ghi mỗi bước:

~~~text
cặp vừa pop
distance hiện tại của đỉnh ấy
cặp bị bỏ hay được xử lý
cạnh đang xét
candidate và nhãn cũ của đỉnh đến
bản ghi được push nếu có
~~~

Nếu thấy du > distance[u], đó thường là một trạng thái cũ bình thường, không phải bằng chứng heap sai. Điều cần kiểm tra là nó có bị bỏ trước vòng cạnh không.

Nếu thấy du < distance[u] trong cài đặt chỉ giảm nhãn, kiểm tra biến nào đã tăng distance, dữ liệu heap có bị đọc sai trường hoặc kết quả có bị khởi tạo lại giữa lượt chạy không.

### 16.1. Kiểm tra code trước khi tối ưu nhập xuất

Nhập xuất nhanh hữu ích với nhiều cạnh, nhưng không cứu được số lượt quét cạnh tăng từ O(m) lên O(m²).

Thứ tự kiểm tra hợp lý:

1. Điều kiện không âm và mô hình cạnh.
2. Min-heap, đúng thứ tự trường.
3. Nới lỏng bằng <.
4. Stale check trước vòng cạnh.
5. Kiểu số và INF.
6. Tổng số bước thực tế.
7. Nhập xuất, cấp phát và chi tiết hệ số.

Không thêm một mảng visited để che vấn đề mà chưa xác định nó đánh dấu ở push hay pop. Hai thời điểm có ý nghĩa khác nhau.

### 16.2. So sánh set và heap theo hợp đồng

Một phiên bản dùng set có thể xóa cặp (distance[v],v) cũ trước khi sửa nhãn rồi thêm cặp mới. Khi được cài đúng, nó giữ số phần tử theo đỉnh nhỏ hơn.

Phiên bản priority_queue giữ các cặp cũ và bỏ khi pop. Đổi container mà không đổi quy trình xóa/cập nhật tương ứng có thể phá cả tính đúng lẫn chi phí.

Không tìm cách xóa tùy ý một phần tử bên trong priority_queue bằng cách sửa cấu trúc lưu trữ không được giao diện cung cấp. Nếu cần decrease-key thật sự, dùng hoặc xây một heap có chỉ mục vị trí với các bất biến được duy trì đúng.

## 17. Bài tập tự luyện

Các ví dụ dùng đồ thị có hướng trừ khi nói khác. Hãy tự làm trước khi đọc phần đối chiếu.

### Bài 1. Theo dõi bản ghi cũ

Nguồn là 0, các cạnh theo thứ tự:

~~~text
0 -> 1, w=8
0 -> 2, w=2
2 -> 1, w=1
1 -> 3, w=4
2 -> 3, w=10
~~~

Liệt kê khoảng cách cuối, các cặp được push và những cặp bị bỏ khi pop.

### Bài 2. Push không phải chốt

Với:

~~~text
0 -> 1, w=20
0 -> 2, w=3
2 -> 1, w=2
~~~

Một code đặt visited[1] = true ngay lúc push nhãn 20 rồi cấm cập nhật visited. Nó trả khoảng cách nào và đáp án đúng là gì?

### Bài 3. Chu trình 0

Các cạnh:

~~~text
0 -> 1, w=0
1 -> 0, w=0
~~~

Vì sao stale check không ngăn được lặp nếu dùng candidate <= distance[v] rồi luôn push?

### Bài 4. Chọn kiểu và INF

Đề cho n ≤ 100 000, mọi trọng số từ 0 tới 10^9. Đưa ra một cận trên khoảng cách ngắn nhất hữu hạn. INF = 10^9 có đủ không? Kiểu int 32 bit có đủ cho khoảng cách không?

### Bài 5. Dừng sớm và bảng kết quả

Một hàm dừng ngay khi đích t được pop hợp lệ. Có thể dùng mọi distance[v] của nó để trả truy vấn khác mà không chạy tiếp không? Nêu những trạng thái mà một đỉnh khác t có thể đang có.

### Bài 6. Truy vết khi có cạnh song song

Có hai cạnh mã 1 và 2 từ 0 tới 1, trọng số lần lượt 7 và 3. Vì sao parentVertex[1] = 0 chưa đủ để in chính xác mã cạnh? Cần lưu dữ liệu nào và cập nhật lúc nào?

### Bài 7. Bộ nhớ heap

Một đa đồ thị có n nhỏ nhưng rất nhiều cạnh song song từ nguồn tới cùng một đỉnh, được đọc theo trọng số giảm dần.

Trước khi đỉnh ấy được pop, heap có thể giữ bao nhiêu bản ghi theo số cạnh? Vì sao cận heap O(n) không phù hợp với cách thêm ảnh chụp?

## 18. Phần tự đối chiếu

### Bài 1

Các lần push:

~~~text
(0,0)

sau khi xử lý 0:
    (8,1), (2,2)

sau khi xử lý 2:
    (3,1), (12,3)

sau khi xử lý 1 ở khoảng cách 3:
    (7,3)
~~~

Khoảng cách cuối:

~~~text
[0,3,2,7]
~~~

Thứ tự pop gồm:

~~~text
(0,0): hợp lệ
(2,2): hợp lệ
(3,1): hợp lệ
(7,3): hợp lệ
(8,1): cũ
(12,3): cũ
~~~

Hai cặp cũ không được quét cạnh.

### Bài 2

Code có thể giữ 20 cho đỉnh 1 và từ chối ứng viên 3+2 = 5 vì đã đánh dấu từ lúc push.

Đáp án đúng là 5. Đỉnh chỉ được chốt theo Dijkstra khi được lấy ra bằng nhãn nhỏ nhất hợp lệ, không phải ngay lần đầu có đường tới nó.

### Bài 3

Mỗi lần đi qua một cạnh 0, candidate bằng đúng nhãn hiện tại. Nếu dùng <=, code vẫn push một cặp mới có cùng khoảng cách.

Khi pop, cặp ấy khớp distance, nên không bị coi là cũ. Hai đỉnh tiếp tục đẩy nhau. Dấu < ngăn các lần push không cải thiện này.

### Bài 4

Một đường ngắn nhất đơn có nhiều nhất n−1 cạnh:

~~~text
δ(v) <= 99999 * 10^9
     = 99999000000000
     < 10^14
~~~

INF = 10^9 quá nhỏ và int 32 bit không đủ cho khoảng cách. Cần kiểu 64 bit và INF lớn hơn cận hữu hạn, đồng thời bảo vệ phép cộng theo biểu diễn đã chọn.

### Bài 5

Không thể mặc định cả bảng đã hoàn tất.

Một đỉnh khác có thể đã được chốt, có nhãn hữu hạn còn tạm, hoặc còn INF dù có đường sẽ được tìm ra nếu chạy tiếp. Hàm phải nêu rõ chỉ bảo đảm đích và các trạng thái đã chốt, hoặc chạy đủ trước khi trả mọi khoảng cách.

### Bài 6

Hai cạnh có cùng hai đầu nên chỉ lưu đỉnh cha không phân biệt được cạnh đã chọn.

Lưu parentEdge[1] = 2 khi ứng viên qua cạnh mã 2 làm khoảng cách giảm xuống 3. Cập nhật parentVertex và parentEdge cùng lúc với distance trong nhánh giảm nghiêm ngặt.

### Bài 7

Mỗi cạnh có trọng số nhỏ hơn cạnh trước có thể làm nhãn giảm và tạo thêm một bản ghi. Với k cạnh song song kiểu đó, heap có thể giữ k bản ghi cho cùng một đỉnh trước khi lấy chúng ra.

Số đỉnh nhỏ không chặn số ảnh chụp. Cận heap theo số lần cải thiện là O(m), còn mỗi pop cũ được lọc để không quét lại cạnh.

## 19. Các điểm cần giữ nhất quán

Một cài đặt Dijkstra với heap lưu nhiều bản ghi cần duy trì cùng lúc:

1. Trọng số cạnh không âm.
2. Nhãn distance giữ độ dài tốt nhất đã tìm được.
3. Heap ưu tiên khoảng cách nhỏ nhất và lưu khóa bằng giá trị.
4. Mỗi cải thiện nghiêm ngặt tạo một bản ghi mới.
5. Pop cũ bị bỏ trước khi duyệt cạnh.
6. INF lớn hơn mọi đáp án hữu hạn cần biểu diễn.
7. Phép cộng không tràn trước khi được so sánh.
8. Parent và mã cạnh chỉ được sửa theo một lần cải thiện được chấp nhận.
9. Dừng sớm chỉ cung cấp những kết quả đã được chứng minh hoàn tất.

Cặp trong heap là lịch sử đề nghị, còn distance là nhãn hiện tại. So khớp hai dữ liệu ấy trước khi xử lý cạnh cho phép giữ cài đặt ngắn, chấp nhận các bản ghi cũ một cách có kiểm soát và bảo toàn chi phí của Dijkstra trên đồ thị thưa.
