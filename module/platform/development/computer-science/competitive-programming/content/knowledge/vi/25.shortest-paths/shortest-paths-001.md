# Lựa chọn thuật toán theo trọng số, số đỉnh và số truy vấn

Một bài hỏi “đường đi ngắn nhất” chưa xác định ngay thuật toán. BFS, 0-1 BFS, Dijkstra, Bellman–Ford và Floyd–Warshall đều giải những phạm vi khác nhau. Chọn sai giả thiết có thể cho đáp án sai; chọn đúng giả thiết nhưng bỏ qua kích thước hoặc mẫu truy vấn vẫn có thể vượt thời gian, bộ nhớ.

Trước khi cài đặt, cần trả lời ba nhóm câu hỏi:

1. **Chi phí của cạnh có cấu trúc gì?** Không trọng số, 0 hoặc 1, không âm, có cạnh âm, hay đồ thị có thứ tự tô-pô?
2. **Có bao nhiêu dữ liệu cần xử lý?** Số đỉnh n, số cạnh m, độ thưa hoặc dày và giới hạn bộ nhớ.
3. **Cần trả lời những khoảng cách nào?** Một cặp, một nguồn tới nhiều đích, nhiều nguồn tới một đích, hay nhiều cặp gần như độc lập?

Bài học xây dựng một quy trình chọn có kiểm tra chi phí, rồi triển khai đầy đủ trường hợp đồ thị trọng số không âm với nhiều truy vấn. Lời giải minh họa tận dụng việc có ít nguồn hoặc ít đích phân biệt, thay vì mặc định mỗi truy vấn phải chạy một lần Dijkstra hay mọi truy vấn đều cần ma trận khoảng cách.

## 1. Đọc đúng đại lượng cần tối ưu

Với đường gồm các cạnh e1,e2,...,ek, chi phí thông thường là:

\[
\operatorname{cost}=\sum_{i=1}^{k}w(e_i).
\]

“Ngắn nhất” trong bài có thể có nghĩa là ít cạnh, tổng thời gian nhỏ nhất hoặc tổng chi phí nhỏ nhất. Hãy viết công thức trước khi chọn thuật toán.

Nếu tất cả cạnh có trọng số 1, tổng bằng số cạnh. BFS phù hợp.

Nếu có cạnh trọng số 0 và 1, một đường có nhiều cạnh vẫn có thể rẻ hơn. BFS thông thường theo số lớp không còn tối ưu tổng trọng số; dùng 0-1 BFS.

Nếu chi phí của đường là giá trị lớn nhất trên các cạnh, tích xác suất hoặc nhiều tiêu chí theo thứ tự ưu tiên, đó không tự là bài tổng trọng số như trên. Cần xác định phép biến đổi hoặc thuật toán phù hợp, không chỉ chọn theo tên “đường đi ngắn nhất”.

### Hướng cạnh và trạng thái cũng là một phần của mô hình

Trên đồ thị có hướng, u->v không cho phép đi v->u. Đồ thị vô hướng thường được lưu bằng hai mục kề; khi phân tích, m có thể được hiểu là số cạnh gốc, còn số mục kề là 2m, cùng bậc O(m).

Nếu việc đi tiếp phụ thuộc cả vị trí và một chế độ, đỉnh của bài toán phải gồm đủ thông tin, chẳng hạn `(vi_tri, che_do)`. Các giới hạn n và m dùng để chọn thuật toán phải tính trên đồ thị trạng thái sau khi mô hình hóa, không chỉ trên số vị trí ban đầu.

## 2. Phân loại theo trọng số và cấu trúc

Bảng sau giả định đã dựng đúng đồ thị và yêu cầu tổng trọng số nhỏ nhất.

| Điều kiện | Phương pháp thường phù hợp | Thời gian cho một nguồn | Điểm phải kiểm tra |
|---|---|---|---|
| Mọi cạnh bằng 1 | BFS | O(n+m) | Khoảng cách đo bằng số cạnh |
| Mọi cạnh bằng cùng c>0 | BFS rồi nhân c | O(n+m) | Kiểu số đủ chứa kết quả nhân |
| Mọi cạnh thuộc {0,1} | 0-1 BFS | O(n+m) | Không chốt đỉnh ngay lần phát hiện |
| Mọi cạnh thuộc {0,c}, c>0 | Chuẩn hóa về {0,1}, dùng 0-1 BFS | O(n+m) | Chia cùng một hệ số dương giữ nguyên thứ tự đường |
| Đồ thị có hướng không chu trình, trọng số tùy ý | Nới lỏng theo thứ tự tô-pô | O(n+m) | Phải thực sự là DAG |
| Trọng số không âm tổng quát | Dijkstra | Phụ thuộc cấu trúc ưu tiên, xem phần sau | Cạnh 0 được phép, cạnh âm không thuộc bảo đảm chuẩn |
| Có cạnh âm trên đồ thị tổng quát | Bellman–Ford trong phạm vi kích thước cho phép | O(nm) | Phát hiện và diễn giải chu trình âm |
| Cần nhiều cặp, n đủ nhỏ | Floyd–Warshall | O(n^3) cho mọi cặp | Bộ nhớ O(n^2), xử lý cặp bị ảnh hưởng chu trình âm |

Bảng là điểm bắt đầu, không phải một thứ tự ưu tiên tuyệt đối. Ví dụ một DAG có cạnh âm vẫn có thể xử lý trong O(n+m); không cần chọn Bellman–Ford chỉ vì nhìn thấy dấu âm. Ngược lại, trọng số không âm không có nghĩa phải dùng Dijkstra nếu tất cả cạnh đều bằng 1.

### Hai trọng số bất kỳ không tự biến thành 0 và 1

Giả sử trọng số là 1 và 2:

- Đường A gồm một cạnh trọng số 2, tổng 2.
- Đường B gồm ba cạnh trọng số 1, tổng 3.

Trừ 1 cho mỗi cạnh biến A thành tổng 1, B thành tổng 0. Đường tối ưu bị đổi vì các đường có số cạnh khác nhau.

Nhân hoặc chia toàn bộ trọng số cho cùng một hệ số dương giữ nguyên thứ tự tổng đường. Cộng hoặc trừ một hằng số trên **mỗi cạnh** không có tính chất đó khi số cạnh thay đổi.

Nếu mọi cạnh đều bằng 0, bất kỳ đường hợp lệ nào cũng có chi phí 0. Có thể dùng duyệt khả năng tới được; đây là trường hợp đặc biệt đơn giản hơn, không cần heap.

## 3. Vì sao Dijkstra cần trọng số không âm?

Dijkstra lấy đỉnh có khoảng cách tạm thời nhỏ nhất để xử lý, rồi dựa vào việc các cạnh còn lại không thể làm một đường vòng qua đỉnh xa hơn trở nên rẻ hơn khoảng cách đã chốt.

Ví dụ:

```text
s -> a, trong so 2
s -> b, trong so 5
b -> a, trong so -10
```

Khoảng cách tối ưu tới a là -5 qua b. Nếu dùng quy tắc chốt a với 2 trước khi xử lý b, hoặc dừng khi lấy a ra như một đích, kết luận sẽ sai.

Một số mã cho phép xử lý lại đỉnh có thể tình cờ ra đúng ở ví dụ có cạnh âm. Điều đó không làm nó trở thành Dijkstra có các bảo đảm chuẩn. Khi đã phá giả thiết không âm, không còn được dùng nguyên chứng minh chốt đỉnh và cận thời gian của Dijkstra.

Cạnh trọng số 0 thì hợp lệ: nó không làm tổng chi phí giảm khi nối thêm cạnh. Nhiều đỉnh có thể có cùng khoảng cách và được xử lý theo một thứ tự tùy ý trong số những đỉnh cùng mức.

## 4. Cạnh âm và chu trình âm khác nhau

Một cạnh âm không nhất thiết khiến bài toán không có đáp án hữu hạn. Trên một DAG, không thể đi quanh chu trình, nên có thể nới lỏng cạnh theo thứ tự tô-pô dù cạnh âm.

Một chu trình có tổng trọng số âm lại cho phép giảm chi phí mỗi lần đi thêm một vòng, nếu bài cho phép hành trình lặp cạnh, lặp đỉnh. Với truy vấn s tới t, không có giá trị nhỏ nhất hữu hạn nếu đồng thời:

1. Từ s tới được chu trình âm.
2. Từ chu trình âm tới được t.

Nếu chu trình âm nằm ngoài vùng tới được từ s, nó không ảnh hưởng các khoảng cách từ s. Nếu tới được chu trình âm nhưng từ đó không tới được t, khoảng cách riêng tới t vẫn có thể hữu hạn.

Cần phân biệt ba trạng thái của một truy vấn:

- Không có đường.
- Có khoảng cách tối ưu hữu hạn.
- Chi phí không bị chặn dưới do chu trình âm liên quan.

Không dùng một giá trị -1 cho cả ba nếu đề cần phân biệt chúng. Trên đồ thị có cạnh âm, -1 cũng có thể là một khoảng cách hữu hạn hợp lệ.

### Đồ thị vô hướng có cạnh âm

Nếu một cạnh vô hướng âm được phép đi qua lại, có thể đi qua cạnh rồi quay về, tạo một hành trình khép kín tổng âm. Trong mô hình đường đi ngắn nhất thông thường cho phép hành trình lặp, đây là nguồn gây chi phí không bị chặn dưới ở các cặp liên quan.

Nếu đề yêu cầu đường đơn và có cạnh âm, không tự áp dụng nguyên cách diễn giải của bài đường đi ngắn nhất thông thường. Ràng buộc không được lặp đỉnh có thể thay đổi bản chất bài toán. Phải đọc định nghĩa thay vì cố ép một thuật toán quen thuộc.

## 5. Ước lượng theo n, m và cách lưu đồ thị

### Đồ thị thưa và đồ thị dày

Khi m gần O(n), danh sách kề thường giúp BFS, 0-1 BFS hoặc Dijkstra chỉ xét các cạnh có thật.

Khi m gần n^2, mọi thuật toán đọc toàn bộ cạnh cũng đã cần công việc theo n^2. Dijkstra chọn đỉnh bằng quét mảng có thời gian O(n^2+m), có thể phù hợp trên đồ thị dày với n vừa phải. Không mặc định dùng heap luôn có lợi hơn ở mọi cấu trúc dữ liệu và kích thước.

Dijkstra với heap nhị phân có nhiều cách cài:

- Heap hỗ trợ giảm khóa, giữ một mục cho mỗi đỉnh: cận thường viết O((n+m)log n).
- Cách phổ biến trong C++ thêm bản ghi mới và bỏ bản ghi cũ khi lấy ra: có thể có O(m) bản ghi, với một cận tổng quát an toàn là O((n+m)log(n+m+2)).

Trong đồ thị đơn, log m và log n cùng bậc khi có cạnh; vì vậy thường gặp cách viết O((n+m)log n) cho cả mã heap lười. Nếu cho phép rất nhiều cạnh song song, nên diễn giải cận theo số bản ghi thực sự, thay vì ngầm giả sử m<=n^2.

### Ma trận khoảng cách có thể vượt bộ nhớ trước khi chạy

Nếu lưu mỗi khoảng cách bằng số nguyên 64 bit, phần dữ liệu thuần của một ma trận n*n cần khoảng 8n^2 byte:

| n | Bộ nhớ dữ liệu khoảng cách theo đơn vị thập phân | Số bộ ba của ba vòng Floyd–Warshall |
|---:|---:|---:|
| 500 | 2 MB | 125 triệu |
| 2000 | 32 MB | 8 tỷ |
| 10000 | 800 MB | 1 nghìn tỷ |
| 200000 | 320 GB | 8 triệu tỷ |

Bộ nhớ thực tế còn có cấu trúc lưu trữ, các mảng khác và chi phí chương trình. Nếu lưu thêm ma trận truy vết, phải cộng phần đó.

Số phép lặp không chuyển trực tiếp thành một số giây cố định: ngôn ngữ, cách cài, phần cứng và giới hạn hệ thống chấm đều ảnh hưởng. Nhưng 8 tỷ lượt cập nhật là một dấu hiệu rất khác với 125 triệu; không chọn Floyd–Warshall chỉ vì q lớn.

## 6. Hình dạng truy vấn quyết định lượng tiền xử lý

Gọi q là số truy vấn, ks là số nguồn phân biệt, kt là số đích phân biệt.

| Mẫu truy vấn | Cách tận dụng |
|---|---|
| Chỉ một nguồn s, nhiều đích | Chạy thuật toán một nguồn một lần |
| Nhiều nguồn, cùng một đích t | Đảo hướng cạnh và chạy một lần từ t |
| Nhiều cặp nhưng ít nguồn phân biệt | Nhóm theo nguồn, chạy một lần cho mỗi nguồn |
| Nhiều cặp nhưng ít đích phân biệt | Đảo cạnh, nhóm theo đích |
| Cần khoảng cách gần như mọi cặp, n nhỏ | Cân nhắc Floyd–Warshall hoặc chạy thuật toán một nguồn nhiều lần |
| Cần in đường dài | Tính thêm tổng kích thước đầu ra và dữ liệu truy vết |

Trên đồ thị có hướng, đảo mọi cạnh giữ nguyên trọng số. Mỗi đường u tới v trong đồ thị gốc tương ứng một đường v tới u trong đồ thị đảo với cùng tổng trọng số. Vì vậy:

\[
\operatorname{dist}_{G}(u,v)
=
\operatorname{dist}_{G^{R}}(v,u).
\]

Với các truy vấn khoảng cách đã biết trước, có thể chọn nhóm theo phía có ít đỉnh phân biệt hơn:

\[
K=\min(k_s,k_t).
\]

Đây là một cách đơn giản giảm số lần chạy. Nó không khẳng định là chiến lược tối ưu tuyệt đối cho mọi tập truy vấn và mọi cấu trúc đồ thị.

### Một số truy vấn lớn vẫn chỉ cần một lần chạy

Giả sử q=200000 nhưng tất cả câu hỏi đều là khoảng cách từ một nguồn s. Chạy Dijkstra q lần lãng phí, còn lưu ma trận mọi cặp cũng không cần thiết. Chỉ một vector dist từ s đủ trả lời mỗi câu O(1).

Ngược lại, q=200000 với gần như từng truy vấn dùng một nguồn và một đích mới có thể vẫn rất khó trên đồ thị lớn. Số truy vấn một mình chưa cho biết có bao nhiêu công việc dùng chung.
## 7. Quy trình chọn trước khi viết mã

Có thể dùng thứ tự suy xét sau:

1. Xác định đồ thị trạng thái và công thức chi phí của một đường.
2. Kiểm tra cấu trúc đặc biệt: cây, DAG, mọi cạnh bằng nhau, hoặc trọng số 0-1.
3. Nếu không có cấu trúc đơn giản hơn, xét trọng số không âm hay có âm.
4. Xác định nguồn, đích và số nguồn, đích phân biệt trong các truy vấn.
5. Ước lượng số lần chạy thuật toán, số cạnh cần xét và bộ nhớ cần lưu.
6. Xác định kiểu số, cách biểu diễn không tới được và chu trình âm nếu liên quan.
7. Chỉ sau đó chọn cấu trúc dữ liệu và cài đặt.

Ví dụ, không nên đi thẳng từ “q rất lớn” tới Floyd–Warshall. Có thể q lớn nhưng ks=1. Cũng không nên đi thẳng từ “n rất lớn” tới Dijkstra: nếu tất cả cạnh là 1, BFS có cận tốt hơn và đơn giản hơn.

### Bốn tình huống đối chiếu

| Tình huống | Phân tích | Lựa chọn hợp lý để bắt đầu |
|---|---|---|
| n=200000, m=400000, cạnh đều bằng 1, một nguồn | Duyệt tuyến tính, không cần heap | Một BFS, lưu dist |
| n=200000, m=400000, trọng số không âm, q lớn nhưng chỉ 3 nguồn | Không lưu được ma trận, số lần chạy ít | Nhóm theo nguồn, 3 lần Dijkstra |
| n=400, q hỏi nhiều cặp khác nhau, ma trận vừa bộ nhớ | n^3=64 triệu lượt, cần so với giới hạn và độ dày | Cân nhắc Floyd–Warshall; so với chạy nhiều Dijkstra nếu thưa |
| n=100000, m=200000, DAG có cạnh âm | Thứ tự tô-pô loại nhu cầu lặp n lần | Một lần xử lý theo tô-pô cho mỗi nguồn cần thiết |

Những lựa chọn này còn phải đối chiếu với thời gian, bộ nhớ cụ thể. Chúng minh họa cách kết hợp các yếu tố thay vì chọn chỉ bằng một con số.

## 8. Bài toán hoàn chỉnh: nhiều truy vấn nhưng ít đầu mút phân biệt

Cho đồ thị có hướng n đỉnh, m cạnh. Mỗi cạnh có trọng số không âm. Có q truy vấn, mỗi truy vấn hỏi tổng trọng số nhỏ nhất từ u tới v. Đồ thị không thay đổi giữa các truy vấn.

Ràng buộc:

\[
1\le n\le200000,\qquad
0\le m\le400000,\qquad
1\le q\le200000,
\]

\[
0\le w\le10^9.
\]

Cho phép cạnh song song và cạnh tự nối. Gọi ks là số đỉnh khác nhau ở vị trí nguồn của các truy vấn, kt là số đỉnh khác nhau ở vị trí đích. Đề bảo đảm:

\[
\min(k_s,k_t)\le20.
\]

Điều kiện cuối là một ràng buộc quan trọng của bài, không phải chi tiết có thể bỏ qua. Nó làm cho phương án chạy thuật toán một nguồn K lần có phạm vi công việc được giới hạn.

### Dữ liệu vào

Dòng đầu chứa n, m, q. Mỗi dòng trong m dòng tiếp theo chứa u, v, w, biểu diễn cạnh có hướng u->v trọng số w. Tiếp theo là q dòng, mỗi dòng chứa hai đỉnh nguồn và đích của một truy vấn.

### Dữ liệu ra

Với mỗi truy vấn theo đúng thứ tự đầu vào:

- In khoảng cách ngắn nhất nếu có đường.
- In -1 nếu không có đường.

Vì trọng số không âm, -1 không thể là một khoảng cách hợp lệ nên không gây nhập nhằng. Khoảng cách từ một đỉnh tới chính nó là 0.

### Ví dụ

Dữ liệu vào:

```text
6 6 6
1 2 4
1 3 1
3 2 1
2 4 2
3 4 7
4 5 3
1 5
2 5
3 5
4 5
5 5
6 5
```

Kết quả:

```text
7
5
6
3
0
-1
```

Có sáu nguồn khác nhau nhưng chỉ một đích là 5. Đảo hướng cạnh rồi chạy Dijkstra một lần từ 5 đủ trả lời mọi truy vấn.

Khoảng cách 1 tới 5 đạt bằng đường `1->3->2->4->5`, tổng 1+1+2+3=7. Đỉnh 6 không có đường tới 5.

## 9. Thiết kế lời giải và lượng dữ liệu cần giữ

Thực hiện theo các bước:

1. Lưu danh sách kề của đồ thị gốc và đồ thị đảo.
2. Đọc toàn bộ truy vấn, đếm nguồn và đích phân biệt.
3. Nếu kt<ks, dùng đồ thị đảo và nhóm các truy vấn theo đích gốc. Ngược lại, dùng đồ thị gốc và nhóm theo nguồn.
4. Chạy Dijkstra một lần cho mỗi nhóm có truy vấn.
5. Chỉ lấy những khoảng cách mà nhóm đang hỏi, ghi vào mảng answers theo id truy vấn.
6. Bỏ vector khoảng cách của lần chạy đó khi chuyển nhóm, rồi in answers theo thứ tự đầu vào.

Không cần giữ một ma trận K*n khoảng cách nếu mỗi nhóm đã có thể trả lời xong ngay sau lần chạy của mình. Cần giữ q đáp án, một vector dist hiện tại và các cấu trúc đồ thị.

### Dijkstra dùng bản ghi lười

Heap lưu cặp `(khoang_cach_luc_them, dinh)`. Khi một khoảng cách giảm, thêm một bản ghi mới. Bản ghi cũ không bị xóa ngay.

Khi lấy `(du,u)` ra:

```cpp
if (du != dist[u]) {
    continue;
}
```

Chỉ bản ghi đang khớp khoảng cách tốt nhất mới được duyệt danh sách cạnh. Điều này tránh quét lại cạnh từ một khóa đã cũ.

Không đánh dấu cố định u ngay lần đầu thêm vào heap. Một đỉnh được tìm thấy bằng đường chi phí 10 vẫn có thể được cải thiện thành 2 trước khi đến lượt xử lý tối ưu.

### Lựa chọn INF theo giới hạn

Do trọng số không âm, nếu có đường tối ưu thì có thể chọn một đường đơn bằng cách bỏ các chu trình không làm giảm tổng. Đường đó có nhiều nhất n-1 cạnh.

Với giới hạn bài này, khoảng cách hữu hạn không vượt:

\[
(n-1)\cdot10^9<2\cdot10^{14}.
\]

Dùng số nguyên 64 bit. Một giá trị INF bằng 4*10^18 lớn hơn mọi đáp án hữu hạn và nằm trong phạm vi long long. Mã chỉ cộng trọng số vào khoảng cách hữu hạn được lấy từ heap; theo giới hạn này phép cộng an toàn.

Nếu đổi ràng buộc, phải tính lại cận. Chỉ khai báo long long không bảo đảm mọi phép cộng đều an toàn với mọi đề.

## 10. Cài đặt C++17

```cpp
#include <functional>
#include <iostream>
#include <queue>
#include <utility>
#include <vector>
using namespace std;

using ll = long long;
const ll INF = 4'000'000'000'000'000'000LL;

struct Edge {
    int to;
    ll weight;
};

struct Query {
    int from;
    int to;
};

vector<ll> dijkstra(int source,
                    const vector<vector<Edge>>& graph) {
    vector<ll> dist(graph.size(), INF);
    using State = pair<ll, int>;
    priority_queue<State, vector<State>, greater<State>> pending;

    dist[source] = 0;
    pending.push({0, source});

    while (!pending.empty()) {
        auto [du, u] = pending.top();
        pending.pop();

        if (du != dist[u]) {
            continue;
        }

        for (const Edge& edge : graph[u]) {
            ll candidate = du + edge.weight;
            if (candidate >= dist[edge.to]) {
                continue;
            }

            dist[edge.to] = candidate;
            pending.push({candidate, edge.to});
        }
    }

    return dist;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n, m, q;
    cin >> n >> m >> q;

    vector<vector<Edge>> graph(n + 1);
    vector<vector<Edge>> reverseGraph(n + 1);

    for (int i = 0; i < m; ++i) {
        int u, v;
        ll w;
        cin >> u >> v >> w;
        graph[u].push_back({v, w});
        reverseGraph[v].push_back({u, w});
    }

    vector<Query> queries(q);
    vector<char> sourceSeen(n + 1, false);
    vector<char> targetSeen(n + 1, false);
    int sourceCount = 0;
    int targetCount = 0;

    for (int i = 0; i < q; ++i) {
        cin >> queries[i].from >> queries[i].to;
        int u = queries[i].from;
        int v = queries[i].to;

        if (!sourceSeen[u]) {
            sourceSeen[u] = true;
            ++sourceCount;
        }
        if (!targetSeen[v]) {
            targetSeen[v] = true;
            ++targetCount;
        }
    }

    bool useReverse = targetCount < sourceCount;
    const auto& activeGraph = useReverse ? reverseGraph : graph;

    vector<vector<int>> groups(n + 1);
    for (int i = 0; i < q; ++i) {
        int groupSource = useReverse
            ? queries[i].to
            : queries[i].from;
        groups[groupSource].push_back(i);
    }

    vector<ll> answers(q, -1);

    for (int source = 1; source <= n; ++source) {
        if (groups[source].empty()) {
            continue;
        }

        vector<ll> dist = dijkstra(source, activeGraph);
        for (int queryId : groups[source]) {
            int destination = useReverse
                ? queries[queryId].from
                : queries[queryId].to;

            if (dist[destination] != INF) {
                answers[queryId] = dist[destination];
            }
        }
    }

    for (ll answer : answers) {
        cout << answer << '\n';
    }
    return 0;
}
```

Mã dựa trên bảo đảm mọi cạnh không âm và min(ks,kt)<=20. Nó không tự chuyển sang Bellman–Ford nếu đầu vào có cạnh âm, cũng không biến các trường hợp K rất lớn thành rẻ. Ràng buộc của đề là một phần của lựa chọn thuật toán.

### Vì sao chạy đầy đủ mỗi nhóm?

Mỗi nhóm có thể hỏi nhiều đích. Chạy đầy đủ cho kết quả rõ ràng đối với mọi đích của nhóm, gồm cả các đích không tới được.

Có thể thiết kế tối ưu dừng khi mọi đích phân biệt trong nhóm đã được lấy ra hợp lệ. Không dừng ngay khi lần đầu phát hiện một đích vì khoảng cách có thể còn giảm. Nếu còn đích không tới được, heap phải rỗng mới kết luận đầy đủ cho chúng. Bản mã giữ cách chạy đầy đủ để phần cài đặt và cận tổng quát dễ kiểm tra.

## 11. Vì sao lời giải nhiều truy vấn đúng?

### Một lần Dijkstra trả đúng khoảng cách một nguồn

Mỗi dist hữu hạn là chi phí của một đường thực đã tìm thấy, nên không thể thấp hơn khoảng cách tối ưu.

Khi lấy một bản ghi hợp lệ `(du,u)` có khóa nhỏ nhất, giả sử có một đường tới u rẻ hơn du. Trên đường đó, xét đỉnh đầu tiên chưa được xử lý tối ưu. Đỉnh trước nó đã được xử lý và đã nới lỏng cạnh đi tiếp, tạo một khóa không lớn hơn chi phí đoạn đường này.

Vì các cạnh còn lại không âm, khóa đó nhỏ hơn du và phải được lấy trước, mâu thuẫn với tính nhỏ nhất của heap. Do đó lần xử lý hợp lệ của u có khoảng cách tối ưu. Các bản ghi cũ không khớp dist không ảnh hưởng kết luận vì bị bỏ trước khi xét cạnh.

### Đảo cạnh giữ đúng khoảng cách truy vấn

Với mỗi truy vấn u tới v, đảo thứ tự các cạnh trên một đường và dùng các cạnh đảo tạo đường v tới u có cùng tổng trọng số. Phép tương ứng đi được cả hai chiều, nên giá trị nhỏ nhất và tính không tới được được giữ nguyên.

Vì vậy nếu nhóm theo đích gốc v và chạy từ v trên đồ thị đảo, dist[u] chính là đáp án cần tìm trong đồ thị gốc.

### Nhóm không làm đổi truy vấn

Trong nhánh dùng đồ thị gốc, mỗi nhóm chứa đúng những truy vấn có cùng nguồn. Trong nhánh đảo, mỗi nhóm chứa đúng những truy vấn có cùng đích gốc. Mỗi truy vấn xuất hiện trong một nhóm duy nhất.

Sau lần chạy của nhóm, mã lấy đúng đầu mút còn lại làm destination và lưu theo queryId. Khi in theo thứ tự answers, đáp án vẫn khớp thứ tự đầu vào dù các nhóm được xử lý theo số hiệu đỉnh.

## 12. Độ phức tạp của phương án đã chọn

Có K=min(ks,kt) nhóm không rỗng. Một lần Dijkstra heap lười xét mỗi cạnh đi ra của các đỉnh xử lý tối ưu một lần và có O(m+1) bản ghi heap trong toàn bộ quá trình.

Dùng cận tổng quát cho cách cài này, tổng thời gian là:

\[
O\left(n+m+q+K(n+m)\log(n+m+2)\right).
\]

Cận này bao gồm khởi tạo dist cho mỗi nguồn. Trong trường hợp đồ thị không có cạnh, phần khởi tạo vẫn có thể mất O(Kn), dù rất ít đỉnh được lấy ra từ heap.

Bộ nhớ là:

\[
O(n+m+q).
\]

Hai danh sách kề gốc và đảo chỉ làm tăng hệ số hằng. Mỗi lần chỉ giữ một dist và một heap; không lưu K vector dist sau khi đã lấy các đáp án của nhóm.

Giới hạn K<=20 khiến số lần chạy được kiểm soát. Việc có phù hợp với một giới hạn thời gian cụ thể vẫn phải đối chiếu chi phí và cách cài trên môi trường chấm; không thể suy một thời gian chạy chính xác chỉ từ ký hiệu O.
## 13. Khi nào cân nhắc Floyd–Warshall?

Floyd–Warshall tiền xử lý mọi cặp, phù hợp khi n đủ nhỏ để cả thời gian O(n^3) lẫn bộ nhớ O(n^2) đều chấp nhận được. Sau tiền xử lý, một truy vấn khoảng cách hữu hạn có thể trả lời O(1).

Khởi tạo ma trận:

- d[i][i]=0 cho đường rỗng.
- Với mỗi cạnh u->v trọng số w, gán d[u][v]=min(d[u][v],w).
- Các ô còn lại là INF.

Dùng min cho cạnh song song. Giữ min với phần tử đường chéo cũng cần thiết: một cạnh tự nối dương không thay thế đường rỗng chi phí 0, còn cạnh tự nối âm là thông tin phát hiện chu trình âm.

Công thức cập nhật:

\[
d[i][j]
=\min\bigl(d[i][j],d[i][k]+d[k][j]\bigr).
\]

Vòng k phải là vòng ngoài trong cách cài động tại chỗ chuẩn. Sau khi xử lý k, ma trận cho phép dùng các đỉnh trung gian trong tập đã xét. Đổi tùy tiện thứ tự ba vòng làm mất bất biến đó.

Không cộng nếu d[i][k] hoặc d[k][j] là INF. Khi có trọng số âm, phép cộng giả `INF + so_am` có thể tạo một số nhỏ hơn INF và làm xuất hiện một đường không tồn tại; khi số lớn, còn có rủi ro tràn số.

### Truy vấn bị ảnh hưởng chu trình âm

Sau quá trình, nếu có d[k][k]<0, k thuộc vùng có chu trình âm theo quan hệ tới được. Một truy vấn i tới j không có khoảng cách nhỏ nhất hữu hạn khi tồn tại k thỏa:

\[
d[i][k]\ne\mathrm{INF},\qquad
 d[k][k]<0,\qquad
 d[k][j]\ne\mathrm{INF}.
\]

Nếu đề cần phân biệt trạng thái này trong O(1) mỗi truy vấn, phải tiền xử lý thêm cờ ảnh hưởng cho từng cặp thích hợp. Chỉ thấy một d[k][k] âm rồi kết luận mọi cặp đều không xác định là sai.

Các giá trị số trong vùng có chu trình âm sau Floyd–Warshall không được dùng như khoảng cách tối ưu hữu hạn. Cần trả lời theo trạng thái của cặp, với cách biểu diễn mà đề quy định.

### So với chạy Dijkstra nhiều lần

Trên đồ thị không âm, thưa, có ít nguồn phân biệt, nhóm và chạy Dijkstra có thể rẻ hơn Floyd–Warshall dù n đủ nhỏ để lưu ma trận.

Trên đồ thị dày, n vừa phải và gần như mọi nguồn đều cần, Floyd–Warshall có cấu trúc lặp đơn giản và trả lời mọi cặp. Dijkstra quét mảng chạy n lần cũng có cận gần O(n^3) trên đồ thị dày. Cần so thời gian, bộ nhớ và yêu cầu truy vết thực tế, không chỉ nhìn tên thuật toán.

Nếu chỉ lưu ma trận dist, truy vấn khoảng cách là trực tiếp. Nếu cần in đường, thường phải lưu thêm thông tin bước kế tiếp hoặc tách đường, và chi phí in vẫn theo độ dài kết quả. Không coi tiền xử lý mọi cặp là lý do mọi truy vấn xuất đường đều O(1).

## 14. Khi nào chọn Bellman–Ford hoặc thứ tự tô-pô?

### Bellman–Ford trên đồ thị tổng quát có cạnh âm

Bellman–Ford thực hiện tối đa n-1 lượt nới lỏng toàn bộ các cạnh từ các đỉnh có khoảng cách hữu hạn. Nếu không có chu trình âm tới được ảnh hưởng kết quả, một đường tối ưu có thể chọn đơn và dùng nhiều nhất n-1 cạnh.

Một lượt không có cập nhật có thể cho phép dừng sớm. Tuy nhiên cận xấu nhất vẫn là O(nm). Với n=200000 và m=400000, tích n*m là 80 tỷ lượt xét cạnh; không chọn thuật toán này chỉ vì nó xử lý được cạnh âm về mặt tính đúng.

Muốn phát hiện vùng không có cận dưới từ một nguồn s, sau n-1 lượt có thể xét các đỉnh còn nhận được cải thiện ở lượt tiếp theo. Từ những đỉnh bị ảnh hưởng đó, duyệt tiếp theo cạnh để đánh dấu mọi đích có thể đạt tới sau chu trình âm liên quan.

Chỉ nới lỏng từ một đỉnh hữu hạn, nếu không INF cộng trọng số âm có thể tạo đường giả. Cũng phải kiểm soát tràn số: khi có chu trình âm, các giá trị tạm thời có thể giảm nhiều lần, không còn được chặn bằng chi phí của một đường đơn như trường hợp không âm trong bài chính.

Một cài đặt dùng queue để chỉ xét lại những đỉnh vừa thay đổi có thể nhanh trên một số dữ liệu, nhưng không tạo một bảo đảm nhanh cho mọi đồ thị chỉ nhờ thay vòng lặp bằng queue. Khi chọn thuật toán cho hệ thống chấm, cần dùng cận xấu nhất hoặc một lập luận cụ thể cho cấu trúc đầu vào.

### DAG: một thứ tự xử lý loại bỏ sự lặp

Nếu đồ thị có hướng không chu trình, lấy một thứ tự tô-pô. Đặt dist[s]=0, các đỉnh khác là INF. Duyệt đỉnh theo thứ tự đó và nới lỏng cạnh đi ra chỉ khi dist[u] hữu hạn.

Mọi cạnh u->v đều đi từ trước tới sau trong thứ tự tô-pô. Khi tới u, mọi đường từ nguồn có thể đưa chi phí tới u đã được xử lý từ các đỉnh trước đó. Không có cạnh quay về khiến u cần tính lại.

Thời gian gồm tìm thứ tự và nới lỏng là O(n+m), kể cả khi có cạnh âm. Không có chu trình nên cũng không có chu trình âm.

Nếu đề chỉ nói “đồ thị có hướng” thì chưa đủ. Phải có bảo đảm DAG hoặc kiểm tra bằng một thuật toán tìm thứ tự tô-pô đầy đủ. Nếu Kahn xử lý ít hơn n đỉnh, không được lấy phần thứ tự còn thiếu rồi dùng như kết quả hợp lệ cho toàn đồ thị.

## 15. Một số cấu trúc làm thay đổi lựa chọn

### Cây có trọng số không âm

Trên cây, mỗi cặp đỉnh có duy nhất một đường đơn. Với một nguồn, DFS hoặc BFS có thể cộng trọng số dọc cây mà không cần heap, vì không có hai đường đơn cạnh tranh để nới lỏng.

Với nhiều truy vấn giữa các cặp đỉnh, chọn gốc, lưu tổng trọng số từ gốc là rootDist và tiền xử lý tổ tiên chung gần nhất LCA. Nếu a=LCA(u,v), khoảng cách là:

\[
\operatorname{rootDist}[u]
+\operatorname{rootDist}[v]
-2\operatorname{rootDist}[a].
\]

Cách tính này dựa vào đường duy nhất trên cây. Nếu thêm một cạnh ngoài cây, công thức vẫn cho độ dài trên cây được chọn nhưng có thể bỏ lỡ lối tắt trong đồ thị gốc.

Với rừng, trước hết phải kiểm tra u, v cùng thành phần. LCA giữa hai cây riêng biệt không đại diện một đường tồn tại.

### Nhiều nguồn đồng thời khác nhiều truy vấn riêng

Khởi tạo dist bằng 0 cho một tập nguồn rồi chạy BFS hoặc Dijkstra đa nguồn trả về:

\[
\operatorname{dist}[v]
=\min_{s\in S}\operatorname{dist}(s,v).
\]

Nó trả lời nguồn gần nhất trong tập, không cho riêng dist(s1,v), dist(s2,v),... cho từng nguồn. Vì vậy không dùng một lần chạy đa nguồn để thay mọi nhóm truy vấn trong bài chính; thông tin danh tính nguồn đã được lấy min và không còn đầy đủ cho từng cặp.

### Đồ thị tĩnh và đồ thị thay đổi

Một vector dist hoặc ma trận mọi cặp là kết quả cho tập cạnh tại thời điểm tiền xử lý. Thêm cạnh có thể làm khoảng cách ngắn hơn; xóa cạnh có thể làm đường cũ mất hiệu lực.

Nếu truy vấn xen kẽ cập nhật, phải xét lại cách duy trì hoặc xây dựng lại dữ liệu theo ràng buộc. Không áp dụng nguyên phương án nhóm các truy vấn trên đồ thị tĩnh nếu giữa các nhóm cạnh đã thay đổi.

### Truy vấn chỉ cần một cặp

Một lần Dijkstra có thể dừng khi lấy đích ra bằng bản ghi hợp lệ. Một lần BFS không trọng số đã biết khoảng cách đích khi phát hiện theo lớp. Điều kiện dừng phải khớp thuật toán.

Dừng sớm có thể tiết kiệm công việc thực tế, nhưng cận xấu nhất vẫn có thể phải xử lý gần toàn bộ vùng tới được. Không đổi một lựa chọn vượt giới hạn thành có bảo đảm chỉ bằng việc thêm lệnh dừng ở đích.

Nếu sau đó còn hỏi các đích khác, các đỉnh chưa xử lý không được mặc định là không tới được. Phải dùng phần kết quả đã được bảo đảm hoặc tiếp tục phép tìm kiếm đúng hợp đồng.

## 16. Những lỗi lựa chọn thường gặp

| Quyết định vội | Vấn đề | Điều cần kiểm tra |
|---|---|---|
| Thấy “ngắn nhất” là dùng BFS | Có thể có chi phí khác nhau | Công thức tổng trọng số và các giá trị cạnh |
| Có hai trọng số là đổi thành 0 và 1 | Trừ theo từng cạnh có thể đổi thứ tự đường | Phép chuẩn hóa có giữ nguyên mục tiêu không |
| Có cạnh âm là dùng Bellman–Ford ngay | Có thể là DAG hoặc kích thước vượt O(nm) | Cấu trúc và tích n*m |
| Trọng số không âm là luôn dùng heap | BFS, 0-1 BFS hoặc cây có thể đơn giản hơn | Cấu trúc đặc biệt trước thuật toán tổng quát |
| q lớn là dùng Floyd–Warshall | n^2 bộ nhớ hoặc n^3 thời gian có thể quá lớn | Số nguồn, đích phân biệt và giới hạn n |
| Mỗi truy vấn chạy một lần | Bỏ qua phần công việc chung | Nhóm nguồn hoặc đảo cạnh nhóm đích |
| Một lần chạy đa nguồn trả mọi khoảng cách từng nguồn | Chỉ giữ khoảng cách nhỏ nhất trong tập | Cần min theo nguồn hay câu trả lời từng cặp |
| Chốt đỉnh lúc thêm heap | Khoảng cách đầu tiên có thể chưa tối ưu | Chỉ xử lý bản ghi nhỏ nhất hợp lệ |
| Dừng khi vừa nới lỏng tới đích | Một đường rẻ hơn có thể tới sau | Điều kiện chốt khoảng cách của thuật toán |
| Lưu mọi dist của mọi nhóm | Có thể tốn K*n không cần thiết | Trả lời nhóm rồi giải phóng dist |
| Dùng int vì trọng số từng cạnh vừa int | Tổng nhiều cạnh có thể vượt int | Cận tổng chi phí |
| Có một chu trình âm nên mọi truy vấn vô hiệu | Chu trình có thể không liên quan cặp đang hỏi | Tới được từ nguồn và đi tiếp được tới đích |
| Trả -1 cho không tới được trên đồ thị có cạnh âm mà không xét đề | -1 có thể là đáp án hữu hạn | Quy ước đầu ra và trạng thái cần phân biệt |

Khi một lời giải bị quá thời gian, trước hết kiểm tra số lần chạy thuật toán và lượng dữ liệu lưu. Thay cách tổ chức truy vấn có thể giảm từ q lần xuống K lần, tác động lớn hơn một thay đổi nhỏ trong vòng lặp. Khi lời giải sai, kiểm tra giả thiết trọng số, hướng cạnh, INF và điều kiện dừng trước khi chỉ tối ưu cấu trúc dữ liệu.

## 17. Tự kiểm thử lời giải nhóm truy vấn

### Các ca cho mã hoàn chỉnh

| Ca | Dữ liệu cần có | Điều được kiểm tra |
|---|---|---|
| Một đỉnh, không cạnh | Truy vấn (1,1) | Đường rỗng có chi phí 0 |
| Không có đường | Hai đỉnh, không cạnh, truy vấn (1,2) | In -1 |
| Chỉ có cạnh một chiều | 1->2 trọng số 3, hỏi cả (1,2) và (2,1) | Không tự thêm cạnh ngược |
| Nhiều nguồn, cùng một đích | Dùng ví dụ bài chính | Chọn đồ thị đảo, một nhóm |
| Một nguồn, nhiều đích | Nhiều truy vấn bắt đầu ở 1 | Chọn đồ thị gốc, một nhóm |
| Hai phía có số phân biệt bằng nhau | Ít nhất hai nguồn, hai đích | Nhánh chọn khi hòa vẫn đúng |
| Cạnh song song | 1->2 trọng số 8 và 1->2 trọng số 2 | Chọn cạnh rẻ hơn |
| Chu trình trọng số 0 | 1->2 trọng số 0, 2->1 trọng số 0 | Không cập nhật vô hạn theo dấu bằng |
| Bản ghi heap cũ | 1->2 trọng số 10, 1->3 trọng số 1, 3->2 trọng số 1 | dist[2]=2, bỏ bản ghi khóa 10 |
| Tổng lớn | Chuỗi ít nhất bốn cạnh, mỗi cạnh 10^9 | Tổng vượt int 32 bit, long long đúng |
| Truy vấn lặp | Cùng một cặp xuất hiện nhiều lần xen các nhóm khác | Đáp án đúng theo thứ tự đầu vào |
| Đỉnh cô lập hỏi chính nó | v không có cạnh, truy vấn (v,v) | Vẫn là 0, không phải -1 |

Ca bản ghi cũ có đầu vào đầy đủ:

```text
3 3 3
1 2 10
1 3 1
3 2 1
1 2
1 3
2 1
```

Kết quả:

```text
2
1
-1
```

Ở đây có hai nguồn phân biệt và ba đích phân biệt, nên mã dùng đồ thị gốc và chạy từ hai nguồn. Cùng logic truy vấn phải đúng dù thay thứ tự cạnh hoặc thứ tự các dòng truy vấn.

### Đối chiếu độc lập trên đồ thị nhỏ

Trên các đồ thị nhỏ có trọng số không âm, có thể dùng Floyd–Warshall làm tham chiếu rồi so từng truy vấn với lời giải nhóm Dijkstra.

Nên tự tạo cả dữ liệu mà ks<kt, kt<ks và ks=kt để đi qua hai hướng xử lý. Đồ thị tham chiếu cần giữ min với cạnh song song và khởi tạo đường chéo bằng 0. So khoảng cách và trạng thái không tới được, không so thứ tự heap hoặc đường cha.

Có thể dùng thêm các quan hệ để phát hiện lỗi:

- Đảo đồ thị và đảo hai đầu mọi truy vấn phải giữ nguyên đáp án tương ứng.
- Nếu nhân mọi trọng số với cùng số nguyên dương c, mọi khoảng cách hữu hạn được nhân c, miễn kiểu số đủ chứa.
- Thêm một cạnh song song đắt hơn cạnh đã có cùng hướng không làm thay đổi khoảng cách tối ưu.
- Với mọi truy vấn (u,u) trong bài trọng số không âm, kết quả là 0.

Các quan hệ này hỗ trợ kiểm tra nhưng không thay thế một đối chiếu đầy đủ khi cần xác nhận tính tối ưu.

### Kiểm tra lựa chọn thuật toán bằng phản ví dụ

Ngoài mã của bài chính, nên tự phân tích ba dữ liệu:

1. Cạnh 0-1 với đường hai cạnh miễn phí tốt hơn một cạnh trọng số 1: làm lộ việc dùng BFS thường.
2. Đồ thị có cạnh âm `s->a=2`, `s->b=5`, `b->a=-10`: làm lộ việc chốt Dijkstra ngoài giả thiết.
3. Một chu trình âm nằm tách khỏi nguồn, hoặc tới được từ nguồn nhưng không đi được tới đích: làm lộ kết luận quá rộng về ảnh hưởng chu trình âm.

Không đưa các ca có cạnh âm vào mã Dijkstra rồi coi một kết quả tình cờ đúng là bảo đảm. Những ca này dùng để kiểm tra lựa chọn và hiểu phạm vi, không mở rộng hợp đồng đầu vào của lời giải.

Trong bước biên soạn này, mã được trình bày để học và tự kiểm thử; không kèm khẳng định đã chạy hoặc đã được hệ thống chấm chấp nhận.

## 18. Câu hỏi tự kiểm tra

### Câu 1. Vì sao q=200000 chưa đủ để quyết định dùng Floyd–Warshall?

Vì chi phí Floyd phụ thuộc n^3 và n^2, trong khi các truy vấn có thể chỉ dùng một nguồn. Khi đó một lần BFS hoặc Dijkstra đã đủ cho nhiều đích. Cần biết n, m và số nguồn, đích phân biệt.

### Câu 2. Khi nào đảo đồ thị giúp giảm số lần chạy?

Khi nhiều truy vấn có ít đích phân biệt hơn nguồn phân biệt. Chạy từ đích trên đồ thị đảo trả khoảng cách từ các nguồn gốc tới đích đó, nhờ đẳng thức distG(u,v)=distGR(v,u).

### Câu 3. Dijkstra có cho phép cạnh trọng số 0 không?

Có. Điều kiện chuẩn là trọng số không âm. Cạnh 0 giữ tổng không giảm khi nối đường; nó không phá chứng minh như cạnh âm.

### Câu 4. Vì sao đồ thị DAG có cạnh âm không bắt buộc Bellman–Ford?

Thứ tự tô-pô bảo đảm mọi cạnh đi từ trước tới sau. Mỗi đỉnh nhận đủ cập nhật cần thiết trước khi được xử lý, nên một lần nới lỏng theo thứ tự đạt O(n+m), không cần lặp n-1 lượt.

### Câu 5. Hai trọng số 0 và 9 dùng 0-1 BFS thế nào?

Chia mọi trọng số cho 9 để được 0 và 1, tìm khoảng cách chuẩn hóa rồi nhân 9. Hệ số dương chung giữ nguyên đường tối ưu. Cần dùng kiểu số đủ chứa chi phí gốc.

### Câu 6. Vì sao không làm tương tự bằng trừ 3 với trọng số 3 và 4?

Vì mỗi đường bị trừ 3 nhân số cạnh của chính nó. Các đường có số cạnh khác nhau có thể đổi thứ tự tổng chi phí, nên không giữ nguyên mục tiêu trong trường hợp tổng quát.

### Câu 7. Một chu trình âm có làm mọi khoảng cách từ s không hữu hạn không?

Không. Nó phải tới được từ s; sau đó chỉ các đích tới được từ vùng chu trình âm bị ảnh hưởng. Những đích không nằm sau vùng đó vẫn có thể có khoảng cách hữu hạn hoặc không có đường.

### Câu 8. Chạy đa nguồn có trả riêng khoảng cách từ từng nguồn không?

Không. Nó lấy khoảng cách nhỏ nhất từ cả tập nguồn. Muốn trả từng truy vấn nguồn-đích riêng phải giữ thông tin khác hoặc chạy theo nhóm như bài chính.

### Câu 9. Tại sao không cần giữ K vector dist trong lời giải?

Mọi truy vấn đã biết trước và được chia nhóm. Sau mỗi lần chạy, có thể lấy ngay những giá trị mà nhóm cần rồi chỉ lưu q đáp án. Vector dist cũ không còn cần cho các nhóm khác.

### Câu 10. Một truy vấn yêu cầu in đường có luôn O(1) sau tiền xử lý không?

Không. Dù biết khoảng cách ngay, in đường chứa k đỉnh vẫn cần thời gian theo k và cần dữ liệu truy vết thích hợp. Phải tính tổng đầu ra nếu có nhiều đường dài.

Chọn thuật toán đường đi ngắn nhất bắt đầu từ mô hình và các giới hạn thực sự: trọng số quyết định tính đúng, cấu trúc đồ thị có thể cho cách xử lý đơn giản hơn, còn hình dạng truy vấn quyết định bao nhiêu lần cần tính lại. Khi viết được cả cận thời gian, bộ nhớ và trạng thái đầu ra trước khi cài, lựa chọn thuật toán mới đủ cụ thể để đối chiếu với hệ thống chấm.