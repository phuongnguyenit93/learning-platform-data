# Phân bố chiều cao nút và chi phí kỳ vọng của skip list

**Skip list** là cấu trúc dữ liệu có thứ tự dùng nhiều tầng danh sách liên kết. Tầng thấp nhất chứa mọi phần tử; các tầng cao hơn chứa một mẫu ngẫu nhiên ngày càng thưa của tầng ngay bên dưới. Khi tìm kiếm, ta đi ngang qua các nút ở tầng cao để bỏ qua nhiều phần tử, rồi đi xuống tầng thấp hơn khi sắp vượt quá khóa cần tìm.

Chiều cao của mỗi nút được chọn ngẫu nhiên bằng các lần tung đồng xu độc lập. Nếu xác suất một nút được thăng lên tầng tiếp theo là \(p\), xác suất nút xuất hiện ở tầng k giảm theo \(p^k\). Nhờ đó, số nút ở các tầng cao giảm theo cấp số nhân, chiều cao lớn nhất kỳ vọng chỉ ở mức logarit và các thao tác tìm, chèn, xóa có chi phí **O(log n) kỳ vọng**.

Đây là bảo đảm theo phân bố ngẫu nhiên, không phải worst-case O(log n) cho mọi cấu hình. Một skip list có thể suy biến thành danh sách liên kết dài nếu các nút không được thăng tầng phù hợp; khi đó một thao tác có thể tốn O(n). Với triển khai có giới hạn M tầng, cận worst-case tổng quát là O(n+M); nếu M=O(n), thường là O(n). Mô hình lý thuyết không giới hạn tầng có thể sinh một tower cao tùy ý với xác suất rất nhỏ, nên không có cận chiều cao cứng chỉ theo n.

Sau bài học, bạn có thể:

1. Mô tả cách skip list tổ chức các tầng và đường đi tìm kiếm.
2. Tính xác suất một nút xuất hiện ở tầng k.
3. Tính số nút kỳ vọng ở mỗi tầng và số con trỏ kỳ vọng.
4. Ước lượng chiều cao lớn nhất và xác suất cấu trúc quá cao/thấp.
5. Giải thích chi phí kỳ vọng của search, insert và delete.
6. Phân tích ảnh hưởng của xác suất promotion p.
7. Phân biệt expected complexity với worst-case complexity.
8. Đọc và cài đặt skip list có chọn chiều cao ngẫu nhiên.

## 1. Skip list gồm những tầng nào?

Skip list lưu các khóa theo thứ tự tăng dần. Tầng 0 là danh sách liên kết nền, chứa tất cả n phần tử. Một số nút được chọn ngẫu nhiên để xuất hiện thêm ở tầng 1; một tập con trong số đó tiếp tục xuất hiện ở tầng 2; quá trình lặp lại tạo các tầng cao hơn.

Ví dụ minh họa:

~~~text
Level 3:  HEAD ---------------------- 40 -------- NIL
Level 2:  HEAD -------- 20 ---------- 40 -------- NIL
Level 1:  HEAD -- 10 -- 20 ---------- 40 -- 50 -- NIL
Level 0:  HEAD -- 10 -- 15 -- 20 -- 30 -- 40 -- 50 -- 60 -- NIL
~~~

Khi tìm khóa 30:

1. Bắt đầu ở HEAD tại tầng cao nhất.
2. Đi ngang nếu nút kế tiếp vẫn nhỏ hơn 30.
3. Nếu bước tiếp theo vượt quá 30 hoặc là NIL, đi xuống một tầng.
4. Lặp lại đến tầng 0 để xác nhận khóa.

Tầng cao giúp bỏ qua các vùng dài; tầng thấp bảo đảm mọi phần tử đều có thể được tiếp cận.

### Quy ước chiều cao trong bài

Để công thức thống nhất:

- Tầng thấp nhất có chỉ số 0.
- Mọi nút đều xuất hiện ở tầng 0.
- \(L\) là tầng cao nhất mà một nút xuất hiện; số tầng/con trỏ của nút là \(L+1\).
- \(H=\max_i L_i\) là chỉ số tầng cao nhất của toàn skip list.
- Số tầng thực tế của cấu trúc là \(H+1\).

Một số tài liệu gọi \(L\) là chiều cao, tài liệu khác gọi \(L+1\) là chiều cao. Chênh lệch một đơn vị này không làm thay đổi các cận tiệm cận.

## 2. Quy tắc promotion với xác suất p

Khi tạo một nút, trước hết đặt nó ở tầng 0. Sau đó tung đồng xu:

- Với xác suất p, nút được thăng lên tầng tiếp theo.
- Với xác suất \(1-p\), dừng lại.
- Nếu được thăng, tiếp tục tung đồng xu độc lập cho tầng tiếp theo.

Ta có:

\[
0<p<1.
\]

Ví dụ với \(p=1/2\):

~~~text
Bắt đầu ở level 0
       |
       +-- tung đồng xu
              |
              +-- thất bại (1/2) --> dừng ở level 0
              |
              +-- thành công (1/2) --> lên level 1
                                         |
                                         +-- thất bại --> dừng ở level 1
                                         |
                                         +-- thành công --> lên level 2
                                                               ...
~~~

Một nút có thể cao 0, 1, 2, ... tầng. Để xuất hiện ở tầng k, nó phải vượt qua k lần promotion liên tiếp.

### Xác suất xuất hiện ở một tầng

Ký hiệu \(L\) là tầng cao nhất của một nút. Vì các lần promotion độc lập:

\[
P(L\ge k)=p^k.
\]

Đây là xác suất nút có con trỏ ở tầng k.

Xác suất nút dừng chính xác tại tầng k là:

\[
P(L=k)=p^k(1-p).
\]

Ví dụ với \(p=1/2\):

| Tầng cao nhất L | Xác suất dừng đúng tại tầng đó |
| ---: | ---: |
| 0 | 1/2 |
| 1 | 1/4 |
| 2 | 1/8 |
| 3 | 1/16 |
| 4 | 1/32 |

Nút ở tầng 3 cũng xuất hiện ở các tầng 0, 1 và 2; xác suất dừng đúng ở tầng 3 là 1/16.

## 3. Số nút kỳ vọng ở mỗi tầng

Giả sử skip list có n nút dữ liệu. Gọi \(X_k\) là số nút xuất hiện ở tầng k.

Mỗi nút có xác suất \(p^k\) xuất hiện ở tầng k. Tổng số nút ở tầng đó là tổng của n biến chỉ báo độc lập, nên:

\[
X_k\sim\operatorname{Binomial}(n,p^k).
\]

Kỳ vọng:

\[
E[X_k]=np^k.
\]

Phương sai:

\[
Var(X_k)=np^k(1-p^k).
\]

### Ví dụ với n = 1.024 và p = 1/2

| Tầng k | Xác suất một nút xuất hiện \(p^k\) | Số nút kỳ vọng \(np^k\) |
| ---: | ---: | ---: |
| 0 | 1 | 1.024 |
| 1 | 1/2 | 512 |
| 2 | 1/4 | 256 |
| 3 | 1/8 | 128 |
| 4 | 1/16 | 64 |
| 5 | 1/32 | 32 |
| 6 | 1/64 | 16 |
| 7 | 1/128 | 8 |
| 8 | 1/256 | 4 |
| 9 | 1/512 | 2 |
| 10 | 1/1.024 | 1 |

Số nút kỳ vọng giảm một nửa sau mỗi tầng. Tầng 0 dày đặc, tầng 10 chỉ có khoảng một nút kỳ vọng.

Lưu ý: kỳ vọng bằng 1 không có nghĩa tầng đó chắc chắn có đúng một nút. Có thể không có nút nào, có một nút hoặc có nhiều nút. Phân bố xác suất mới mô tả được độ dao động này.

## 4. Phân bố chiều cao lớn nhất

Chiều cao toàn cấu trúc quyết định số lần đi xuống khi tìm kiếm. Gọi H là tầng cao nhất xuất hiện trong n nút:

\[
H=\max(L_1,L_2,\ldots,L_n).
\]

Để H nhỏ hơn k, không nút nào được xuất hiện ở tầng k. Mỗi nút có xác suất \(1-p^k\) không xuất hiện ở tầng k; giả sử chiều cao các nút độc lập:

\[
P(H<k)=(1-p^k)^n.
\]

Do đó:

\[
P(H\ge k)=1-(1-p^k)^n.
\]

Do đó xác suất tầng cao nhất đúng bằng k là:

\[
P(H=k)=(1-p^{k+1})^n-(1-p^k)^n.
\]

Với bất đẳng thức \(1-(1-x)^n\le nx\), ta có cận trên:

\[
P(H\ge k)\le np^k.
\]

### Chiều cao lớn nhất ở mức logarit

Tầng k có khoảng một nút kỳ vọng khi:

\[
np^k\approx1.
\]

Suy ra:

\[
p^k\approx\frac1n
\]

và:

\[
k\approx\log_{1/p}n.
\]

Với p cố định trong khoảng (0,1):

\[
E[H]=\Theta(\log_{1/p}n).
\]

Số tầng thực tế \(H+1\) cũng có cùng bậc tăng trưởng.

### Ví dụ n = 1.000.000, p = 1/2

\[
\log_2(1.000.000)\approx19,93.
\]

Vì vậy, tầng cao nhất thường nằm gần tầng 20:

- Tầng 19 có khoảng \(1.000.000/2^{19}\approx1,91\) nút kỳ vọng.
- Tầng 20 có khoảng \(0,95\) nút kỳ vọng.
- Tầng 21 có khoảng \(0,48\) nút kỳ vọng.

Đây là giá trị điển hình, không phải giới hạn cứng. Một lần chạy có thể cao hơn hoặc thấp hơn.

### Xác suất cấu trúc vượt một ngưỡng

Chọn \(k=\lceil(1+\varepsilon)\log_{1/p}n\rceil\), với \(\varepsilon>0\). Khi đó:

\[
P(H\ge k)\le np^k\le n^{-\varepsilon}.
\]

Nghĩa là xác suất chiều cao vượt quá một bội logarit lớn hơn 1 giảm theo lũy thừa của n.

Ngược lại, với \(k=\lfloor(1-\varepsilon)\log_{1/p}n\rfloor\), ta có xấp xỉ \(np^k\ge n^\varepsilon\), nên:

\[
P(H<k)=(1-p^k)^n\le e^{-np^k}
\le e^{-n^\varepsilon}.
\]

Vì vậy, chiều cao cực đại tập trung quanh mức \(\log_{1/p}n\), với sai lệch tương đối lớn có xác suất rất nhỏ khi n lớn.

## 5. Số con trỏ và bộ nhớ kỳ vọng

Một nút có tầng cao nhất L sẽ lưu \(L+1\) con trỏ forward. Kỳ vọng số con trỏ của một nút có thể tính bằng tổng xác suất nó xuất hiện ở từng tầng:

\[
E[L+1]=\sum_{k=0}^{\infty}P(L\ge k)
=\sum_{k=0}^{\infty}p^k.
\]

Đây là cấp số nhân:

\[
E[L+1]=\frac{1}{1-p}.
\]

Với n nút, số con trỏ dữ liệu kỳ vọng:

\[
E[\text{pointers}]=\frac{n}{1-p}.
\]

Vì p là hằng số nhỏ hơn 1, bộ nhớ kỳ vọng là O(n).

### So sánh một vài giá trị p

| p | Số con trỏ kỳ vọng mỗi nút | Tổng con trỏ kỳ vọng |
| ---: | ---: | ---: |
| 1/4 | 4/3 ≈ 1,33 | khoảng 1,33n |
| 1/3 | 3/2 = 1,5 | khoảng 1,5n |
| 1/2 | 2 | khoảng 2n |
| 2/3 | 3 | khoảng 3n |
| 3/4 | 4 | khoảng 4n |

Số con trỏ ở đây là số liên kết forward mà các nút dữ liệu giữ, chưa tính header, khóa, giá trị, allocator và overhead của ngôn ngữ lập trình. Một triển khai Python thường tốn nhiều byte hơn con số con trỏ lý thuyết.

### Skip list có giới hạn tầng tối đa

Trong cài đặt, ta thường đặt tầng tối đa M để tránh cấp phát mảng con trỏ không giới hạn. Khi đó:

\[
E[\text{pointers per node}]
=\sum_{k=0}^{M-1}p^k
=\frac{1-p^M}{1-p}.
\]

Nếu M đủ lớn để xác suất chạm giới hạn rất nhỏ, công thức gần bằng \(1/(1-p)\). Nếu M quá thấp so với \(\log_{1/p}n\), tầng cao bị cắt cụt và đường tìm kiếm có thể phải đi ngang nhiều hơn.

## 6. Đường tìm kiếm và số bước kỳ vọng

Search bắt đầu ở tầng cao nhất, di chuyển sang phải khi khóa kế tiếp nhỏ hơn khóa cần tìm, rồi đi xuống khi không thể tiếp tục.

Ở tầng k, một nút cũng xuất hiện ở tầng k+1 với xác suất p. Khoảng cách giữa hai nút được thăng lên tầng k+1 gồm một số nút tầng k không được thăng tiếp. Số nút như vậy có phân bố hình học.

Với mỗi lần thử promotion:

- Xác suất dừng tại tầng hiện tại là \(1-p\).
- Xác suất tiếp tục lên tầng cao hơn là p.

Số lần thất bại kỳ vọng trước một lần thành công là:

\[
E[\text{horizontal steps per level}]
=\frac{1-p}{p}.
\]

Mỗi tầng còn có một bước đi xuống. Vì số tầng kỳ vọng là O(\(\log_{1/p}n\)), tổng số bước kỳ vọng được chặn theo bậc:

\[
E[\text{search steps}]
=O\left(\frac1p\log_{1/p}n\right).
\]

Với p là hằng số, đây là:

\[
E[\text{search}]=O(\log n).
\]

Biểu thức trên mô tả bậc và hằng số phụ thuộc p; số phép so sánh chính xác còn tùy cách tính bước xuống, sentinel và đường đi biên.

### Trực giác qua p = 1/2

Ở mỗi tầng:

- Khoảng một nút không được thăng lên tầng tiếp theo cần đi ngang trước khi gặp một nút cao hơn.
- Số tầng chỉ khoảng \(\log_2 n\).
- Tổng số bước ngang và bước xuống tăng theo logarit.

Tìm kiếm vì thế không phải quét qua n phần tử ở tầng 0.

## 7. Chi phí kỳ vọng của search, insert và delete

Với n phần tử và xác suất promotion p cố định:

| Thao tác | Chi phí kỳ vọng | Worst-case |
| --- | --- | --- |
| Search | O(log n) | O(n) |
| Insert | O(log n) | O(n) |
| Delete | O(log n) | O(n) |
| Tìm predecessor/successor | O(log n) | O(n) |
| Duyệt toàn bộ theo thứ tự | O(n) | O(n) |

Cột worst-case giả định cấu trúc được giới hạn ở M=O(n) tầng; với M cố định, cận cũng là O(n). Nếu giữ mô hình promotion không giới hạn tầng, cần tính thêm số tầng thực tế H vào cận đường đi, tức O(n+H).

### Search

Search đi theo một đường từ tầng cao xuống tầng 0. Chiều cao kỳ vọng O(log n) và số bước ngang kỳ vọng trên mỗi tầng bị chặn bởi hằng số phụ thuộc p. Vì vậy, search có O(log n) kỳ vọng.

### Insert

Insert gồm:

1. Search để tìm vị trí chèn và lưu nút predecessor ở mỗi tầng.
2. Sinh ngẫu nhiên tầng cao L cho nút mới.
3. Nối nút vào các tầng từ 0 đến L.

Chi phí search kỳ vọng O(log n). Số con trỏ cần nối có kỳ vọng \(1/(1-p)\), là hằng số nếu p cố định. Do đó insert kỳ vọng O(log n).

### Delete

Delete tìm nút cần xóa và predecessor ở mỗi tầng. Sau đó bỏ liên kết tới nút khỏi mọi tầng mà nó xuất hiện. Số tầng của một nút có kỳ vọng \(1/(1-p)\), còn chi phí tìm kiếm là O(log n) kỳ vọng. Vì vậy delete cũng có O(log n) kỳ vọng.

Skip list không cần xoay cây hoặc tái cân bằng sau khi xóa. Nếu tầng cao nhất không còn nút nào, ta hạ mức tầng hiện tại của header.

### Duyệt theo thứ tự

Để liệt kê mọi khóa tăng dần, chỉ cần đi qua tầng 0. Mỗi nút được thăm đúng một lần, nên thời gian O(n), không phụ thuộc chiều cao ngẫu nhiên.

## 8. Expected không phải worst-case

Đây là khác biệt quan trọng nhất khi đọc độ phức tạp của skip list.

- **Expected complexity:** lấy kỳ vọng theo các lần chọn chiều cao ngẫu nhiên.
- **Worst-case complexity:** chi phí lớn nhất trên một cấu hình hợp lệ, không phụ thuộc cấu hình đó có dễ xuất hiện hay không.

Một skip list có thể nhận mọi nút ở tầng 0 và không có nút nào ở tầng cao. Khi đó nó chỉ còn là danh sách liên kết có thứ tự:

~~~text
Level 0: HEAD -- 1 -- 2 -- 3 -- 4 -- 5 -- ... -- n -- NIL
~~~

Tìm khóa cuối có thể cần O(n) bước. Đây là cấu hình có xác suất \((1-p)^n\) trong mô hình promotion độc lập.

Ngược lại, một cấu hình có quá nhiều nút được thăng lên các tầng cao cũng có thể làm đường tìm kiếm tốn nhiều bước hơn mức điển hình.

### Xác suất tất cả nút chỉ ở tầng 0

Với mỗi nút, xác suất không được thăng lên tầng 1 là \(1-p\). Giả sử độc lập, xác suất cả n nút đều dừng ở tầng 0:

\[
P(H=0)=(1-p)^n.
\]

Xác suất này giảm nhanh khi n tăng, nhưng vẫn khác 0 với n hữu hạn. Vì vậy không thể khẳng định worst-case là O(log n).

### Một thao tác có thể chậm dù kỳ vọng tốt

O(log n) kỳ vọng không có nghĩa mọi truy vấn đều đi qua đúng khoảng log n bước. Một số truy vấn có thể chậm hơn; một số truy vấn khác nhanh hơn. Bảo đảm nói về trung bình theo ngẫu nhiên của cấu trúc, không phải thời gian cố định cho từng lần chạy.

## 9. Ảnh hưởng của xác suất promotion p

Thay đổi p làm thay đổi cả số tầng lẫn mật độ nút ở tầng cao.

### p nhỏ

- Ít nút được thăng lên tầng cao.
- Mỗi nút lưu ít con trỏ hơn.
- Số tầng kỳ vọng \(\log_{1/p}n\) nhỏ hơn.
- Khoảng cách giữa các nút cao hơn dài hơn, nên có thể cần nhiều bước ngang hơn ở mỗi tầng.

### p lớn

- Nhiều nút xuất hiện ở tầng cao.
- Khoảng cách ngang ở mỗi tầng ngắn hơn.
- Số tầng kỳ vọng tăng vì \(\log_{1/p}n\) lớn hơn khi p tiến gần 1.
- Mỗi nút lưu nhiều con trỏ hơn do \(1/(1-p)\) tăng.

### Bảng so sánh

| p | Số tầng cực đại điển hình | Con trỏ kỳ vọng mỗi nút | Khoảng cách ngang kỳ vọng giữa các nút tầng kế |
| ---: | --- | ---: | --- |
| 1/4 | \(\log_4 n\) | 1,33 | Khoảng 3 nút |
| 1/3 | \(\log_3 n\) | 1,5 | Khoảng 2 nút |
| 1/2 | \(\log_2 n\) | 2 | Khoảng 1 nút |
| 2/3 | \(\log_{3/2} n\) | 3 | Khoảng 0,5 nút |
| 3/4 | \(\log_{4/3} n\) | 4 | Khoảng 0,33 nút |

Các khoảng cách là trực giác theo số nút không được thăng tầng tiếp, không phải số bước chính xác cho mọi truy vấn.

### Chọn p như thế nào?

Các triển khai phổ biến thường chọn p = 1/2 hoặc p = 1/4. Lựa chọn phụ thuộc:

- Chi phí bộ nhớ cho con trỏ.
- Chi phí so sánh khóa và đi ngang.
- Chi phí truy cập bộ nhớ/cache.
- Kích thước dữ liệu dự kiến.
- Giới hạn tầng tối đa của cài đặt.

Không có một p tối ưu cho mọi phần cứng và mọi workload. Nên đo trên dữ liệu đại diện nếu hằng số hiệu năng quan trọng.

## 10. Ví dụ tính xác suất

Giả sử có n = 10.000 nút, p = 1/2.

### Xác suất một nút lên tầng 5

\[
P(L\ge5)=\left(\frac12\right)^5=\frac1{32}.
\]

### Số nút kỳ vọng ở tầng 5

\[
E[X_5]=10.000\times\frac1{32}=312,5.
\]

### Xác suất có ít nhất một nút ở tầng 14

\[
P(H\ge14)=1-\left(1-\frac1{2^{14}}\right)^{10.000}.
\]

Giá trị xấp xỉ:

\[
1-e^{-10.000/16.384}\approx0,457.
\]

Do đó xác suất có ít nhất một nút ở tầng 14 vào khoảng 45,7%. Số nút kỳ vọng ở tầng 14 chỉ khoảng 0,61; xác suất có ít nhất một nút không bằng số nút kỳ vọng.

### Số con trỏ kỳ vọng

\[
E[\text{pointers}]=\frac{10.000}{1-1/2}=20.000.
\]

Skip list có khoảng 20.000 liên kết forward dữ liệu kỳ vọng, chưa tính header và overhead.

## 11. Sinh chiều cao ngẫu nhiên

Mã giả:

~~~text
random_level():
    level = 0
    while random() < p:
        level = level + 1
    return level
~~~

Mỗi vòng lặp thành công thêm một tầng. Khi random() không còn nhỏ hơn p, thuật toán dừng.

Python:

~~~python
import random


def random_level(p=0.5, max_level=32, rng=None):
    if not 0 < p < 1:
        raise ValueError("p phải nằm trong khoảng (0, 1)")
    if max_level < 1:
        raise ValueError("max_level phải ít nhất là 1")

    if rng is None:
        rng = random

    level = 0
    while level < max_level - 1 and rng.random() < p:
        level += 1
    return level


rng = random.Random(7)
levels = [random_level(p=0.5, max_level=32, rng=rng)
          for _ in range(10)]
~~~

max_level là số tầng tối đa, không phải chỉ số tầng tối đa. Với max_level=32, các tầng có chỉ số từ 0 đến 31.

### Chọn max_level

Nếu n tối đa dự kiến và p đã biết, có thể chọn M lớn hơn một chút so với:

\[
\log_{1/p}n.
\]

Ví dụ p = 1/2 và n khoảng một triệu, tầng cao điển hình quanh 20; giới hạn 32 tạo khoảng dự phòng. Nếu M quá thấp, nhiều nút sẽ bị chặn ở tầng trên cùng và cấu trúc không còn tuân theo phân bố hình học không giới hạn.

## 12. Cài đặt skip list đơn giản

Ví dụ sau lưu các cặp key/value, duy trì thứ tự khóa tăng dần và cho phép cập nhật giá trị khi chèn một khóa đã tồn tại. max_level được giới hạn để mảng con trỏ của mỗi nút có kích thước hữu hạn.

~~~python
import random


class Node:
    def __init__(self, key, value, level):
        self.key = key
        self.value = value
        self.level = level
        self.forward = [None] * (level + 1)


class SkipList:
    def __init__(self, p=0.5, max_level=32, seed=None):
        if not 0 < p < 1:
            raise ValueError("p phải nằm trong khoảng (0, 1)")
        if max_level < 1:
            raise ValueError("max_level phải ít nhất là 1")

        self.p = p
        self.max_level = max_level
        self.level = 0
        self.size = 0
        self.rng = random.Random(seed)
        self.head = Node(None, None, max_level - 1)

    def _random_level(self):
        level = 0
        while (
            level < self.max_level - 1
            and self.rng.random() < self.p
        ):
            level += 1
        return level

    def find(self, key):
        current = self.head
        for level in range(self.level, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]

        current = current.forward[0]
        if current is not None and current.key == key:
            return True, current.value
        return False, None

    def insert(self, key, value):
        update = [self.head] * self.max_level
        current = self.head

        for level in range(self.level, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]
            update[level] = current

        current = current.forward[0]
        if current is not None and current.key == key:
            current.value = value
            return False

        new_level = self._random_level()
        if new_level > self.level:
            for level in range(self.level + 1, new_level + 1):
                update[level] = self.head
            self.level = new_level

        node = Node(key, value, new_level)
        for level in range(new_level + 1):
            node.forward[level] = update[level].forward[level]
            update[level].forward[level] = node

        self.size += 1
        return True

    def delete(self, key):
        update = [None] * self.max_level
        current = self.head

        for level in range(self.level, -1, -1):
            while (
                current.forward[level] is not None
                and current.forward[level].key < key
            ):
                current = current.forward[level]
            update[level] = current

        current = current.forward[0]
        if current is None or current.key != key:
            return False

        for level in range(current.level + 1):
            update[level].forward[level] = current.forward[level]

        while self.level > 0 and self.head.forward[self.level] is None:
            self.level -= 1

        self.size -= 1
        return True

    def __iter__(self):
        current = self.head.forward[0]
        while current is not None:
            yield current.key, current.value
            current = current.forward[0]


skip = SkipList(p=0.5, max_level=16, seed=7)
skip.insert(20, "twenty")
skip.insert(10, "ten")
skip.insert(30, "thirty")

assert skip.find(20) == (True, "twenty")
assert skip.find(15) == (False, None)
assert list(skip) == [
    (10, "ten"),
    (20, "twenty"),
    (30, "thirty"),
]

assert skip.delete(20)
assert not skip.delete(20)
assert list(skip) == [
    (10, "ten"),
    (30, "thirty"),
]
~~~

### Đọc các phần quan trọng

- forward[k] là con trỏ tới nút kế tiếp ở tầng k.
- level của một nút là tầng cao nhất mà nút đó tham gia; delete() dùng giá trị này để gỡ đúng các liên kết.
- level của skip list là tầng cao nhất hiện đang có nút dữ liệu.
- _random_level() tạo chiều cao theo xác suất p.
- find() đi từ tầng cao xuống tầng 0.
- insert() lưu predecessor trong mảng update, rồi nối nút vào các tầng từ 0 đến chiều cao mới.
- delete() bỏ nút khỏi mọi tầng nó tham gia và hạ level nếu tầng cao nhất trở nên rỗng.
- Khóa phải có thứ tự so sánh nhất quán; ví dụ giả định các khóa có thể dùng toán tử < và ==.

Mã minh họa dùng max_level=16 trong ví dụ để dễ đọc. Ứng dụng thực tế phải chọn giới hạn phù hợp với n tối đa và p. Cài đặt này cũng không đồng bộ luồng; nếu nhiều luồng cập nhật cùng lúc, cần cơ chế đồng bộ phù hợp.

## 13. Đo phân bố bằng mô phỏng

Mô phỏng giúp so sánh phân bố thực nghiệm với kỳ vọng. Không nên mong mỗi lần chạy khớp chính xác bảng kỳ vọng; sai khác ngẫu nhiên là bình thường.

~~~python
import random
from collections import Counter


def sample_level(p, rng):
    level = 0
    while rng.random() < p:
        level += 1
    return level


n = 100_000
p = 0.5
rng = random.Random(123)
levels = [sample_level(p, rng) for _ in range(n)]

counts = Counter(levels)

for level in range(8):
    observed = sum(
        count for sampled_level, count in counts.items()
        if sampled_level >= level
    )
    expected = n * (p ** level)
    print(level, observed, expected)

print("maximum level:", max(levels))
print("pointer count:", sum(level + 1 for level in levels))
print("expected pointers:", n / (1 - p))
~~~

Trong mô phỏng:

- observed là số nút thực tế xuất hiện ở tầng ít nhất bằng level.
- expected là \(np^{level}\).
- maximum level là H của lần chạy.
- pointer count là tổng số con trỏ dữ liệu được cấp.

Khi tăng n hoặc lặp lại nhiều lần, các số liệu trung bình thường tiến gần kỳ vọng lý thuyết; từng lần chạy riêng vẫn dao động.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nhầm xác suất dừng ở tầng k với xác suất đạt tầng k | Dùng sai công thức phân bố | \(P(L\ge k)=p^k\), còn \(P(L=k)=p^k(1-p)\) |
| Cho rằng số nút tầng k luôn bằng \(np^k\) | Nhầm kỳ vọng với giá trị chắc chắn | Đây là số nút kỳ vọng; thực tế dao động theo Binomial |
| Gọi \(\log_{1/p}n\) là chiều cao chính xác | Bỏ qua biến động ngẫu nhiên | Đây là mức điển hình/kỳ vọng theo bậc |
| Nói search luôn O(log n) | Nhầm expected với worst-case | Ghi rõ O(log n) kỳ vọng và O(n) worst-case |
| Bỏ qua chi phí con trỏ tầng cao | Ước lượng bộ nhớ quá thấp | Dùng kỳ vọng \(n/(1-p)\) con trỏ dữ liệu |
| Chọn p gần 1 mà không xét bộ nhớ | Mỗi nút có nhiều con trỏ và nhiều tầng | Đánh giá tradeoff p trước khi triển khai |
| Chọn p quá nhỏ | Ít tầng nhưng phải đi ngang nhiều hơn | Đo workload hoặc dùng p phổ biến làm mốc |
| Đặt max_level quá thấp | Tầng cao bị cắt, tìm kiếm có thể chậm | Chọn M cao hơn log cơ số \(1/p\) của n tối đa |
| Xóa nút nhưng bỏ sót một tầng | Danh sách liên kết bị hỏng | Lưu predecessor cho mọi tầng và gỡ đủ tầng nút tham gia |
| Quên hạ level sau khi xóa nút cao nhất | Search bắt đầu ở nhiều tầng rỗng | Giảm level khi header không còn forward ở tầng trên |
| Cho rằng skip list có worst-case như AVL | Bỏ qua cấu hình ngẫu nhiên xấu | Dùng balanced BST nếu cần worst-case O(log n) |
| Dùng random source có thể dự đoán trong môi trường đối kháng | Kẻ tấn công có thể tìm cách gây cấu hình bất lợi | Dùng nguồn ngẫu nhiên phù hợp và đánh giá mô hình đe dọa |

## 15. Bài tập tự kiểm tra

### Bài 1 — Xác suất đạt tầng

Với p = 1/2, xác suất một nút xuất hiện ở tầng 4 là bao nhiêu?

**Đáp án:** \(p^4=(1/2)^4=1/16\).

### Bài 2 — Xác suất dừng đúng tầng

Với p = 1/2, xác suất một nút có tầng cao nhất đúng bằng 3 là bao nhiêu?

**Đáp án:** \(p^3(1-p)=(1/2)^3(1/2)=1/16\).

### Bài 3 — Số nút kỳ vọng

Có n=800 nút, p=1/2. Số nút kỳ vọng ở tầng 3 là bao nhiêu?

**Đáp án:** \(800(1/2)^3=100\) nút.

### Bài 4 — Phương sai số nút

Với n=100 và p=1/2, phương sai số nút ở tầng 2 là bao nhiêu?

**Đáp án:** \(np^2(1-p^2)=100(1/4)(3/4)=18,75\).

### Bài 5 — Chiều cao điển hình

Với n=4.096 và p=1/2, tầng cao nhất điển hình ở gần mức nào?

**Đáp án:** \(\log_2(4.096)=12\), nên tầng cao nhất thường gần tầng 12.

### Bài 6 — Số con trỏ kỳ vọng

Với n=1.000 và p=1/4, tổng số con trỏ dữ liệu kỳ vọng là bao nhiêu?

**Đáp án:** \(1.000/(1-1/4)=1.000/(3/4)\approx1.333,33\) con trỏ.

### Bài 7 — So sánh bộ nhớ

Với cùng n, p=1/2 và p=3/4, lựa chọn nào có số con trỏ kỳ vọng mỗi nút nhiều hơn?

**Đáp án:** p=3/4 có \(1/(1-3/4)=4\) con trỏ kỳ vọng mỗi nút; p=1/2 có 2.

### Bài 8 — Worst-case

Nếu mọi nút đều chỉ xuất hiện ở tầng 0, chi phí tìm kiếm có thể là bao nhiêu?

**Đáp án:** O(n), vì skip list trở thành danh sách liên kết thông thường.

### Bài 9 — Chi phí insert

Vì sao insert có O(log n) kỳ vọng dù phải nối nút vào nhiều tầng?

**Đáp án:** Chi phí tìm vị trí là O(log n) kỳ vọng; số tầng/con trỏ của nút mới có kỳ vọng \(1/(1-p)\), là hằng số khi p cố định.

### Bài 10 — Xác suất có nút ở tầng k

Với n nút, p=1/2, xác suất có ít nhất một nút ở tầng 10 là biểu thức nào?

**Đáp án:** \(1-(1-(1/2)^{10})^n\).

### Bài 11 — Giới hạn tầng

Vì sao max_level không nên nhỏ hơn nhiều so với \(\log_{1/p}n\)?

**Đáp án:** Khi giới hạn thấp, nhiều nút có thể bị chặn ở tầng trên cùng; cấu trúc mất các tầng thưa cần thiết và phải đi ngang nhiều hơn.

### Bài 12 — Expected và worst-case

Phát biểu “skip list có search O(log n)” cần bổ sung điều gì để chính xác?

**Đáp án:** Search là O(log n) kỳ vọng theo phân bố chiều cao ngẫu nhiên với p cố định; worst-case vẫn là O(n).

---

**Ghi nhớ:** Với xác suất promotion p, một nút xuất hiện ở tầng k với xác suất \(p^k\), nên số nút kỳ vọng ở tầng đó là \(np^k\). Số con trỏ kỳ vọng mỗi nút là \(1/(1-p)\), còn tầng cao nhất điển hình ở mức \(\log_{1/p}n\). Vì đường tìm kiếm có số tầng logarit và số bước ngang kỳ vọng mỗi tầng bị chặn bởi hằng số phụ thuộc p, search, insert và delete đều O(log n) kỳ vọng khi p cố định. Worst-case vẫn O(n); p và max_level quyết định đánh đổi giữa số con trỏ, số tầng và số bước ngang.
