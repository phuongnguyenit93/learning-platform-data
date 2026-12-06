# I/O và tính cục bộ

## Thuật toán nhận biết bộ nhớ đệm và thuật toán cache-oblivious

Thuật toán **nhận biết bộ nhớ đệm** (cache-aware) sử dụng thông tin về dung lượng và kích thước khối của tầng bộ nhớ nhanh để chọn cách chia dữ liệu, kích thước tile hoặc số luồng xử lý. Thuật toán **cache-oblivious** được thiết kế mà không cần biết trước các tham số đó; nó thường dùng đệ quy và phân rã dữ liệu để tự tạo ra các vùng làm việc có kích thước phù hợp với nhiều tầng bộ nhớ.

Hai cách tiếp cận cùng hướng đến một mục tiêu: giảm số lần dữ liệu phải được chuyển giữa các tầng bộ nhớ. Trong mô hình ideal-cache, dung lượng cache là \(M\) phần tử, mỗi cache line chứa \(B\) phần tử và chi phí được đo bằng số lần cache miss. Một thuật toán tốt cần khai thác tính cục bộ không gian và thời gian để mỗi khối được nạp có thể phục vụ nhiều thao tác.

Ví dụ, phép nhân hai ma trận kích thước n có \(O(n^3)\) phép toán số học. Nếu thực hiện theo thứ tự truy cập không phù hợp, chương trình có thể nạp lại nhiều cache line. Chia ma trận thành các tile vừa cache giúp giảm số lần chuyển dữ liệu. Một thuật toán cache-aware chọn kích thước tile dựa trên M; một thuật toán cache-oblivious có thể chia ma trận đệ quy mà không dùng M hay B trong mã.

Bài học thuộc chương **I/O và tính cục bộ** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Tối ưu cache là phần nối giữa phân tích thuật toán và cách dữ liệu thực sự di chuyển qua thanh ghi, cache, RAM và bộ nhớ ngoài.

Sau bài học, người học có thể:

- Phân biệt thuật toán cache-aware và cache-oblivious.
- Mô tả mô hình ideal-cache với dung lượng M và khối B.
- Giải thích cache miss và cache complexity.
- Phân tích tính cục bộ không gian và thời gian.
- Chọn kích thước tile cho thuật toán cache-aware.
- Giải thích cách đệ quy tạo các vùng làm việc phù hợp trong thuật toán cache-oblivious.
- Phân tích phép nhân ma trận và chuyển vị ma trận bằng cách chia khối.
- Hiểu cận cache miss của các thuật toán ma trận cơ bản.
- Nhận biết giả định tall-cache và vai trò của chính sách thay thế.
- So sánh ưu điểm, hạn chế và chi phí triển khai của hai cách tiếp cận.
- Đánh giá hiệu năng trên nhiều tầng cache bằng phân tích và đo thực nghiệm.

## 1. Vì sao phải quan tâm đến cache?

Bộ xử lý thường nhanh hơn nhiều so với bộ nhớ chính. Để giảm khoảng cách tốc độ, máy tính dùng nhiều tầng cache giữ các khối dữ liệu được truy cập gần đây hoặc có khả năng sớm được dùng lại.

Khi chương trình yêu cầu một địa chỉ:

- Nếu dữ liệu đã có trong cache, đó là cache hit.
- Nếu dữ liệu chưa có, đó là cache miss; hệ thống phải nạp cache line chứa địa chỉ đó từ tầng thấp hơn.
- Khi cache đầy, một line có thể bị thay thế để nhường chỗ cho line mới.

Một phép toán số học có thể chỉ mất vài chu kỳ, trong khi một lần truy cập tầng bộ nhớ thấp hơn tốn nhiều thời gian hơn. Vì vậy, thứ tự truy cập và cách tổ chức dữ liệu có ảnh hưởng lớn đến thời gian chạy.

### 1.1. Ví dụ duyệt mảng

Giả sử mảng A có N phần tử liên tiếp trong bộ nhớ và mỗi cache line chứa B phần tử. Duyệt theo thứ tự chỉ số:

    for i = 0 .. N-1:
        process(A[i])

Khi nạp một cache line, chương trình có thể xử lý B phần tử liên tiếp trước khi cần line tiếp theo. Số cache miss do đọc dữ liệu xấp xỉ:

\[
Q(N)=\Theta(1+N/B)
\]

Nếu chương trình truy cập một phần tử ở mỗi cache line theo thứ tự ngẫu nhiên, mỗi lần có thể gây một miss. Khi đó số miss có thể tăng lên \(\Theta(N)\), dù số lần truy cập phần tử vẫn là N.

### 1.2. Tính cục bộ không gian

Tính cục bộ không gian có nghĩa là các địa chỉ gần nhau có xu hướng được truy cập trong một khoảng thời gian gần nhau.

Cache line tận dụng tính chất này bằng cách nạp cả một nhóm B phần tử khi chương trình chỉ yêu cầu một địa chỉ. Quét mảng, duyệt hàng liên tiếp trong ma trận lưu theo hàng và xử lý các bản ghi liền nhau thường có cục bộ không gian tốt.

### 1.3. Tính cục bộ thời gian

Tính cục bộ thời gian là khả năng tái sử dụng dữ liệu vừa được truy cập. Nếu một khối được đọc rồi dùng lại nhiều lần trước khi bị thay thế, các lần dùng sau có thể là cache hit.

Ví dụ, trong phép nhân ma trận, một tile của ma trận A có thể được dùng cho nhiều phép nhân với các tile của B. Giữ tile đó trong cache trong suốt một đoạn tính toán giúp tránh nạp lại.

### 1.4. Cache miss khác với phép toán CPU

Hai chương trình có thể thực hiện cùng \(O(n^3)\) phép nhân và cộng nhưng có số cache miss khác nhau. Phân tích thời gian đầy đủ cần xem xét ít nhất:

- Số phép toán CPU.
- Số lần chuyển khối hoặc cache miss.
- Chi phí của mỗi tầng bộ nhớ.
- Bộ nhớ phụ và dữ liệu tạm.
- Mức độ song song và tranh chấp tài nguyên.

## 2. Mô hình ideal-cache

Mô hình ideal-cache (còn gọi là mô hình cache lý tưởng) trừu tượng hóa một tầng cache và bộ nhớ thấp hơn.

Ta dùng hai tham số:

- \(M\): dung lượng cache, tính bằng số phần tử hoặc từ máy.
- \(B\): số phần tử trong một cache line.

Giả sử cache chứa tối đa M phần tử. Khi một cache miss xảy ra, hệ thống nạp một line B phần tử. Một lần chuyển line được tính là một cache miss trong mô hình.

### 2.1. Cache complexity

Ký hiệu:

\[
Q(N;M,B)
\]

là số cache miss của thuật toán trên đầu vào kích thước N khi cache có dung lượng M và line có kích thước B.

Điểm quan trọng: \(Q\) là hàm của cả thuật toán lẫn tham số bộ nhớ. Một thuật toán cache-oblivious không dùng M và B trong mã, nhưng ta vẫn phân tích Q theo các tham số đó để dự đoán hành vi khi chạy trên cache thực.

### 2.2. Chính sách thay thế lý tưởng

Mô hình ideal-cache thường giả sử:

- Cache có tính kết hợp hoàn toàn (fully associative): một line dữ liệu có thể được đặt vào bất kỳ vị trí cache nào.
- Khi cần thay thế, chính sách lý tưởng chọn line mà việc loại bỏ gây ít miss tương lai nhất.
- Dữ liệu được chuyển theo khối B phần tử.
- CPU chỉ thao tác trực tiếp trên dữ liệu hiện đang ở cache.

Giả định thay thế tối ưu làm mô hình thuận tiện cho phân tích. Cache thực có thể dùng LRU, pseudo-LRU hoặc chính sách khác, có cấu trúc set và giới hạn ánh xạ. Vì vậy, một cận trong ideal-cache cần được hiểu trong đúng mô hình trước khi áp dụng cho phần cứng cụ thể.

### 2.3. Điều kiện tall-cache

Nhiều kết quả cache-oblivious dùng giả định:

\[
\boxed{M=\Omega(B^2)}
\]

Điều kiện này gọi là tall-cache. Nó nói rằng cache đủ lớn so với bình phương kích thước cache line.

Một cách diễn giải là:

\[
\sqrt M=\Omega(B)
\]

Do đó, một tile có cạnh cỡ \(\sqrt M\) đủ lớn để chứa ít nhất một số lượng line đáng kể theo mỗi chiều. Giả định tall-cache giúp các chứng minh chia khối cho ma trận và sắp xếp đạt cận I/O mong muốn.

Không phải mọi thuật toán hay mọi định lý đều cần tall-cache. Khi dùng một cận cụ thể, cần nêu rõ điều kiện đi kèm.

### 2.4. Cache complexity và thời gian chạy

Nếu một thuật toán có W phép toán CPU và Q cache miss, một mô hình thời gian đơn giản có dạng:

\[
T\approx \alpha W+\beta Q
\]

trong đó \(\alpha\) biểu diễn chi phí tính toán trung bình và \(\beta\) biểu diễn chi phí chuyển khối. Trên máy thực, \(\alpha\) và \(\beta\) không phải hằng số hoàn toàn cố định: chúng phụ thuộc loại lệnh, mức cache, song song, prefetch và các yếu tố hệ thống.

Công thức chỉ giúp phân biệt hai nguồn chi phí. Nó không thay thế đo đạc trên phần cứng.

## 3. Thuật toán cache-aware và cache-oblivious

### 3.1. Cache-aware

Thuật toán cache-aware biết hoặc được cấu hình theo các tham số như:

- Dung lượng cache M.
- Kích thước cache line B.
- Số tầng cache.
- Kích thước bộ đệm có thể sử dụng.
- Kích thước dữ liệu và kiểu biểu diễn.

Nó chọn kích thước khối, tile hoặc số luồng sao cho dữ liệu đang cần được giữ trong tầng bộ nhớ nhanh.

Ví dụ: chọn tile cạnh t sao cho ba tile ma trận \(t\times t\) có thể cùng nằm trong cache:

\[
3t^2\le M
\]

Từ đó chọn:

\[
t=\Theta(\sqrt M)
\]

với hệ số an toàn để dành chỗ cho stack, dữ liệu khác và các cấu trúc phụ.

### 3.2. Cache-oblivious

Thuật toán cache-oblivious không cần biết M hoặc B trong mã. Nó thường:

- Chia bài toán thành các bài toán con nhỏ hơn.
- Xử lý đệ quy theo thứ tự có tính cục bộ.
- Tiếp tục chia cho đến trường hợp cơ sở.
- Để cache tự giữ các vùng dữ liệu đang được dùng nhiều.

Khi kích thước bài toán con giảm xuống đủ nhỏ để vừa cache, toàn bộ dữ liệu của bài toán con có thể được tái sử dụng mà không cần nạp lại từ tầng thấp hơn.

Một thuật toán cache-oblivious tốt có thể thích nghi với nhiều kích thước cache khác nhau mà không cần biên dịch lại với một tile size riêng cho từng máy.

### 3.3. So sánh trực tiếp

| Tiêu chí | Cache-aware | Cache-oblivious |
|---|---|---|
| Biết M và B | Có hoặc dùng cấu hình tương ứng | Không dùng trực tiếp trong thuật toán |
| Chọn kích thước tile | Tính từ tham số cache | Phát sinh tự nhiên qua đệ quy |
| Tối ưu phần cứng cụ thể | Có thể tinh chỉnh rất sát | Thường ít phụ thuộc cấu hình |
| Nhiều tầng cache | Có thể cần nhiều mức tile | Đệ quy có thể tự tạo nhiều mức kích thước |
| Độ phức tạp triển khai | Có thể đơn giản nếu dùng vòng lặp khối | Đệ quy và thứ tự xử lý có thể phức tạp |
| Rủi ro | Cấu hình không phù hợp khi đổi máy | Hằng số và overhead đệ quy có thể lớn |

Cache-oblivious không có nghĩa là thuật toán không quan tâm đến bộ nhớ. Nó có nghĩa là mã thuật toán không cần biết các tham số M và B. Phân tích hiệu năng vẫn phụ thuộc vào chúng.

### 3.4. Quan hệ với thuật toán bộ nhớ ngoài

Thuật toán bộ nhớ ngoài thường được thiết kế rõ ràng theo M và B, vì chúng cần tối ưu số lần chuyển khối giữa RAM và đĩa. Đây là hướng cache-aware ở cấp tầng lưu trữ.

Cache-oblivious mở rộng ý tưởng tối ưu theo khối sang thuật toán không được cung cấp tham số của từng tầng. Cùng một thuật toán có thể được phân tích ở cache L1, L2, L3 hoặc RAM bằng cách thay M và B tương ứng.

## 4. Chia khối trong phép nhân ma trận

Phép nhân hai ma trận vuông A và B kích thước n tạo ma trận C:

\[
C_{ij}=\sum_{k=0}^{n-1}A_{ik}B_{kj}
\]

Số phép toán số học là \(\Theta(n^3)\). Tuy nhiên, cách duyệt ba vòng lặp ảnh hưởng lớn đến số cache miss.

### 4.1. Truy cập theo hàng và cột

Nếu ma trận được lưu theo hàng (row-major), các phần tử liên tiếp trong một hàng nằm gần nhau trong bộ nhớ.

Khi duyệt một hàng của A, ta truy cập tuần tự. Nhưng trong biểu thức \(B_{kj}\), nếu j cố định và k tăng, ta đi qua một cột của B. Các phần tử liên tiếp theo k cách nhau một hàng, nên có thể gây nhiều cache miss.

Một thứ tự vòng lặp không phù hợp có thể nạp một line chỉ để dùng một phần tử rồi bỏ đi.

### 4.2. Ý tưởng tiling

Chia A, B và C thành các tile kích thước \(t\times t\). Mỗi tile là một vùng con liên tiếp theo hàng và cột.

Thay vì tính từng phần tử C bằng cách liên tục truy cập các ma trận lớn, ta xử lý một tile của C bằng các tile tương ứng của A và B. Nếu các tile cần thiết cùng nằm trong cache, nhiều phép toán có thể tái sử dụng dữ liệu trước khi bị thay thế.

### 4.3. Chọn kích thước tile cache-aware

Một bước cập nhật tile cần ba vùng:

- Tile A: \(t^2\) phần tử.
- Tile B: \(t^2\) phần tử.
- Tile C: \(t^2\) phần tử.

Để cả ba vùng có thể nằm trong cache, dùng điều kiện:

\[
3t^2\le M
\]

Suy ra:

\[
t\le \sqrt{M/3}
\]

Trong thực tế, ta thường chọn t là bội số của B hoặc kích thước phù hợp với cache line, SIMD và bố cục dữ liệu, đồng thời để lại một phần cache cho stack và các dữ liệu khác.

### 4.4. Giả mã nhân ma trận theo tile

    blocked-multiply(A, B, C, n, t):
        khởi tạo C bằng 0

        for ii = 0; ii < n; ii += t:
            for jj = 0; jj < n; jj += t:
                giữ tile C[ii:ii+t, jj:jj+t] trong cache

                for kk = 0; kk < n; kk += t:
                    nạp tile A[ii:ii+t, kk:kk+t]
                    nạp tile B[kk:kk+t, jj:jj+t]
                    cập nhật tile C:
                        C_tile += A_tile * B_tile

                ghi tile C ra bộ nhớ thấp hơn

    Các tile ở biên dùng kích thước nhỏ hơn nếu n không chia hết cho t.

### 4.5. Phân tích cache miss

Chọn \(t=\Theta(\sqrt M)\). Một tile có \(\Theta(t^2)\) phần tử và cần \(\Theta(t^2/B)\) cache line để nạp.

Với phép nhân cổ điển, tổng số cache miss có cận:

\[
\boxed{
Q(n;M,B)=
O\left(
\frac{n^3}{B\sqrt M}+\frac{n^2}{B}
\right)
}
\]

Số hạng \(n^2/B\) phản ánh chi phí đọc và ghi dữ liệu đầu vào, đầu ra ít nhất theo kích thước ma trận. Số hạng \(n^3/(B\sqrt M)\) phản ánh việc dữ liệu phải được nạp lại qua nhiều tile của phép nhân.

Cận này giả sử ma trận dày, các phần tử có kích thước cố định và cache đủ lớn theo các giả định chuẩn, thường bao gồm tall-cache. Nó mô tả cache miss, không phải số phép toán CPU; công việc số học vẫn là \(\Theta(n^3)\).

## 5. Chuyển vị ma trận và tính cục bộ

Chuyển vị ma trận A thành B có:

\[
B_{ji}=A_{ij}
\]

Mỗi phần tử chỉ cần được đọc và ghi một lần. Về số thao tác, thuật toán có thể là \(\Theta(n^2)\). Nhưng thứ tự ghi có thể tạo ra nhiều cache miss.

### 5.1. Chuyển vị trực tiếp

Với ma trận row-major, vòng lặp:

    for i = 0 .. n-1:
        for j = 0 .. n-1:
            B[j][i] = A[i][j]

đọc A theo hàng, khá tuần tự. Nhưng ghi B theo cột: khi j tăng, các địa chỉ B[j][i] cách nhau một hàng. Nếu n lớn, mỗi lần ghi có thể chạm một cache line khác nhau.

### 5.2. Chuyển vị theo tile cache-aware

Chia ma trận thành các tile \(t\times t\). Với mỗi tile đầu vào, đọc các phần tử của tile theo thứ tự liên tiếp và ghi chúng vào tile tương ứng trong B.

Nếu tile đầu vào và tile đầu ra cùng nằm trong cache, thao tác chuyển vị nội bộ không cần nạp lại các line từ tầng thấp hơn.

Chọn t sao cho hai tile cùng vừa cache:

\[
2t^2\le M
\]

vì vậy có thể chọn \(t=\Theta(\sqrt M)\), với hệ số phù hợp.

### 5.3. Cận cache miss

Mỗi phần tử được đọc và ghi một lần, nên cận dưới là \(\Omega(n^2/B)\). Tiling cho phép đạt:

\[
\boxed{Q(n;M,B)=\Theta(1+n^2/B)}
\]

trong mô hình cache lý tưởng và điều kiện phù hợp. Đây là cận tối ưu theo lượng dữ liệu đầu vào và đầu ra phải chuyển.

### 5.4. Khi nào tiling hữu ích?

Tiling đặc biệt hữu ích khi:

- Dữ liệu lớn hơn cache.
- Truy cập một chiều tuần tự nhưng chiều còn lại có stride lớn.
- Một tile được dùng nhiều lần trước khi chuyển sang tile khác.
- Các tile vừa cache và giảm xung đột truy cập.
- Thuật toán có thể xử lý một vùng dữ liệu cục bộ hoàn chỉnh.

## 6. Đệ quy trong thuật toán cache-oblivious

Đệ quy có thể tạo ra các vùng làm việc giảm dần mà không cần chọn M và B.

Ý tưởng tổng quát:

1. Chia bài toán kích thước n thành các bài toán con.
2. Sắp xếp thứ tự lời gọi để xử lý trọn một vùng dữ liệu trước khi chuyển sang vùng khác.
3. Tiếp tục chia cho đến trường hợp cơ sở.
4. Khi một bài toán con đủ nhỏ để vừa cache, các thao tác bên trong nó có thể tái sử dụng dữ liệu.

Điểm quan trọng là thứ tự xử lý đệ quy. Chỉ chia bài toán thành các phần nhỏ chưa bảo đảm cache-oblivious; phải tổ chức truy cập sao cho các phần dữ liệu cần dùng cùng nhau được xử lý gần nhau.

### 6.1. Chọn trường hợp cơ sở

Một cài đặt có thể dừng ở kích thước cố định để giảm overhead đệ quy. Ngưỡng này không nên được chọn bằng cách đọc M hoặc B nếu muốn giữ tính cache-oblivious theo định nghĩa chặt.

Có thể tiếp tục đệ quy đến kích thước rất nhỏ hoặc dùng một hằng số độc lập với cấu hình cache. Trong thực tế, thư viện có thể dùng nhiều ngưỡng tối ưu; khi đó cần mô tả rõ phần nào của cài đặt còn cache-oblivious và phần nào đã được tinh chỉnh theo phần cứng.

### 6.2. Phân tích theo kích thước cache dù thuật toán không biết cache

Khi phân tích, ta vẫn đặt M và B. Xét kích thước bài toán con s tại đó dữ liệu cần thiết vừa cache. Ta chia cây đệ quy thành:

- Các nút lớn hơn ngưỡng vừa cache.
- Các nút con có vùng làm việc đủ nhỏ để được xử lý mà ít phải nạp lại dữ liệu.

Cách đệ quy tạo ra những vùng ở nhiều kích thước. Vì vậy, một lần chạy có thể tận dụng cache ở nhiều tầng mà không cần biết trước kích thước từng tầng.

## 7. Chuyển vị ma trận cache-oblivious

Xét ma trận vuông A kích thước n và ma trận đích B. Thuật toán đệ quy chia ma trận thành bốn phần:

\[
A=
\begin{bmatrix}
A_{11}&A_{12}\\
A_{21}&A_{22}
\end{bmatrix}
\]

Ta cần tạo:

\[
B=
\begin{bmatrix}
A_{11}^{T}&A_{21}^{T}\\
A_{12}^{T}&A_{22}^{T}
\end{bmatrix}
\]

Do đó:

- Chuyển vị \(A_{11}\) vào \(B_{11}\).
- Chuyển vị \(A_{12}\) vào \(B_{21}\).
- Chuyển vị \(A_{21}\) vào \(B_{12}\).
- Chuyển vị \(A_{22}\) vào \(B_{22}\).

### 7.1. Giả mã

    transpose-recursive(A, B, rowA, colA, rowB, colB, n):
        nếu n đủ nhỏ:
            chuyển vị trực tiếp vùng con
            trả về

        chia vùng A và B thành bốn phần

        transpose-recursive(A11, B11)
        transpose-recursive(A12, B21)
        transpose-recursive(A21, B12)
        transpose-recursive(A22, B22)

Kích thước vùng con giảm khoảng một nửa mỗi chiều. Thuật toán không cần đọc M hay B để chọn kích thước tile.

### 7.2. Phân tích cache miss

Khi một vùng con có cạnh cỡ \(\sqrt M\), dữ liệu nguồn và vùng đích tương ứng có thể cùng vừa cache nếu chọn hằng số đủ nhỏ.

Một vùng như vậy chứa \(\Theta(M)\) phần tử và cần \(\Theta(M/B)\) lần chuyển khối. Số vùng cơ sở có bậc \(\Theta(n^2/M)\).

Nhân hai đại lượng:

\[
\frac{n^2}{M}\cdot\frac MB
=\frac{n^2}{B}
\]

Vì vậy, dưới giả định tall-cache và mô hình ideal-cache, thuật toán chuyển vị đệ quy có:

\[
\boxed{Q(n;M,B)=O(1+n^2/B)}
\]

Đây là cận tối ưu theo lượng dữ liệu phải đọc và ghi.

### 7.3. Ý nghĩa

Thuật toán đệ quy không biết M nhưng khi một vùng con đủ nhỏ, nó tự trở thành một tile vừa cache. Khi chuyển sang cache khác có M hoặc B khác, kích thước vùng phù hợp cũng thay đổi tự nhiên trong cây đệ quy.

## 8. Nhân ma trận cache-oblivious

Phép nhân ma trận có thể được chia đệ quy theo bốn phần tư. Với ma trận kích thước n, chia A, B và C thành các khối có cạnh n/2.

Mỗi khối của C được tính bằng tổng của hai phép nhân ma trận con. Ví dụ:

\[
C_{11}=A_{11}B_{11}+A_{12}B_{21}
\]

Tương tự cho ba khối còn lại. Tổng cộng có tám phép nhân ma trận kích thước n/2 và các phép cộng ma trận.

### 8.1. Truy hồi công việc

Số phép toán thỏa:

\[
W(n)=8W(n/2)+\Theta(n^2)
\]

Theo định lý Master:

\[
W(n)=\Theta(n^3)
\]

Đây vẫn là thuật toán nhân ma trận cổ điển về số phép toán, chỉ thay đổi thứ tự truy cập dữ liệu.

### 8.2. Phân tích cache miss

Khi kích thước khối con giảm đến cỡ \(\sqrt M\), ba khối cần cho một phép nhân con có thể vừa cache. Mỗi phép nhân con ở mức này cần xử lý dữ liệu cỡ M và có chi phí I/O cỡ \(M/B\).

Số bài toán con ở mức cạnh \(\sqrt M\) có bậc:

\[
\left(\frac{n}{\sqrt M}\right)^3
\]

Do đó, phần cache miss có bậc:

\[
\left(\frac{n}{\sqrt M}\right)^3\frac MB
=
\frac{n^3}{B\sqrt M}
\]

Cộng chi phí đọc và ghi ma trận:

\[
\boxed{
Q(n;M,B)=
O\left(
\frac{n^3}{B\sqrt M}+\frac{n^2}{B}
\right)
}
\]

Kết quả này được hiểu trong mô hình ideal-cache với giả định chuẩn, gồm điều kiện tall-cache. Thuật toán không cần biết M hoặc B; các tham số chỉ xuất hiện trong chứng minh.

### 8.3. So sánh với nhân ma trận không chia khối

Cùng số phép toán \(\Theta(n^3)\), nhưng thuật toán đệ quy có thể giảm số lần nạp dữ liệu bằng cách hoàn tất các bài toán con có vùng làm việc vừa cache. Đây là ví dụ rõ ràng cho thấy cache complexity và work complexity là hai đại lượng khác nhau.

## 9. Cache-oblivious sorting

Sắp xếp cache-oblivious là một ứng dụng khác của phân rã đệ quy. Một thuật toán đơn giản như mergesort đệ quy chia dữ liệu thành hai nửa và trộn lại. Nó có tính cục bộ tốt hơn nhiều cách sắp xếp truy cập ngẫu nhiên, nhưng cận I/O không nhất thiết tối ưu theo M/B nếu chỉ dùng phép trộn hai đường thông thường.

**Funnel sort** là một thiết kế cache-oblivious dùng các cấu trúc trộn đệ quy có bộ đệm để trộn nhiều dãy mà không cần mã hóa trực tiếp M và B.

Trong mô hình ideal-cache và các giả định chuẩn, funnel sort đạt cận:

\[
\boxed{
Q(N;M,B)=
O\left(
\frac NB\log_{M/B}\frac NB
\right)
}
\]

Cận này trùng bậc với cận tối ưu của sắp xếp so sánh ngoài bộ nhớ.

Không nên suy ra rằng mọi thuật toán mergesort đệ quy đều đạt cận đó. Cấu trúc trộn nhiều đường và cách tổ chức bộ đệm là phần quan trọng trong thiết kế funnel sort.

## 10. Bố trí dữ liệu cũng quan trọng

Cache-oblivious không chỉ là dùng đệ quy trong thuật toán. Cách bố trí dữ liệu trong bộ nhớ có thể quyết định những phần tử nào được nạp cùng một cache line.

### 10.1. Row-major và column-major

Với ma trận row-major, các phần tử cùng hàng nằm liên tiếp. Với column-major, các phần tử cùng cột nằm liên tiếp.

Một thuật toán duyệt theo hàng có thể tốt trong row-major nhưng kém hơn trong column-major. Do đó, khi phân tích cache miss, cần xác định rõ bố trí dữ liệu.

### 10.2. Bố trí van Emde Boas

Một cây tìm kiếm cân bằng có thể được lưu theo thứ tự đệ quy kiểu van Emde Boas: chia cây thành phần trên và các cây con, rồi lưu các phần theo thứ tự đệ quy.

Cách bố trí này giúp các vùng cây con có khả năng nằm gần nhau trong bộ nhớ ở nhiều kích thước khối. Nó là một ví dụ về cách bố trí cache-oblivious cho cấu trúc cây tĩnh.

### 10.3. Mảng, con trỏ và cấu trúc liên kết

Một danh sách liên kết có thể phải đi theo con trỏ đến các nút phân tán. Mỗi lần đi tiếp có thể gây cache miss nếu nút tiếp theo không ở gần.

Mảng liên tục thường có cục bộ không gian tốt hơn khi duyệt tuần tự. Tuy nhiên, cấu trúc liên kết có thể phù hợp nếu thao tác cập nhật hoặc chèn/xóa là trọng tâm. Phải đánh giá cả chi phí cập nhật, kích thước nút và mẫu truy cập.

## 11. Nhiều tầng cache

Máy tính hiện đại có nhiều tầng cache, mỗi tầng có dung lượng và kích thước line khác nhau:

    Thanh ghi
       |
    Cache L1
       |
    Cache L2
       |
    Cache L3
       |
    RAM
       |
    SSD / đĩa

Có thể mô hình hóa mỗi tầng bằng một cặp tham số \((M_i,B_i)\).

### 11.1. Thuật toán cache-aware nhiều tầng

Một thuật toán cache-aware có thể chọn nhiều mức tile:

- Tile nhỏ để vừa L1.
- Tile lớn hơn để vừa L2.
- Khối lớn hơn để tận dụng L3 hoặc RAM.

Việc chọn kích thước phải tính cả dữ liệu đầu vào, đầu ra, bộ đệm và các luồng khác đang chạy.

### 11.2. Thuật toán cache-oblivious nhiều tầng

Một thuật toán cache-oblivious có thể dùng cùng một phép phân rã đệ quy cho tất cả các tầng. Khi bài toán con đủ nhỏ đối với L1, nó tận dụng L1; khi vùng lớn hơn nhưng vừa L2, nó tận dụng L2; và tương tự với các tầng thấp hơn.

Đây là một lợi thế quan trọng: không cần viết riêng một phiên bản cho mỗi dung lượng cache.

### 11.3. Điều kiện để có bảo đảm

Các kết quả tối ưu cache-oblivious thường dựa trên ideal-cache và tall-cache ở tầng được phân tích. Phần cứng thực tế có cache set-associative, chính sách thay thế, prefetch và chia sẻ cache giữa lõi. Vì vậy, cận lý thuyết cần được kiểm chứng bằng đo đạc.

## 12. So sánh trade-off khi triển khai

### 12.1. Khi nên dùng cache-aware

Cache-aware phù hợp khi:

- Phần cứng đích đã biết và tương đối ổn định.
- Có thể đo M, B và cấu hình cache.
- Một kernel tính toán chiếm phần lớn thời gian.
- Cần kiểm soát chính xác tile, vectorization hoặc bộ đệm.
- Có khả năng tinh chỉnh và kiểm thử trên từng nền tảng.

### 12.2. Khi nên dùng cache-oblivious

Cache-oblivious phù hợp khi:

- Phần mềm cần chạy trên nhiều máy khác nhau.
- Có nhiều tầng bộ nhớ với kích thước khác nhau.
- Muốn tránh phụ thuộc vào một tile size cố định.
- Bài toán có thể phân rã đệ quy tự nhiên.
- Có thể chấp nhận overhead đệ quy hoặc tối ưu nó bằng kỹ thuật cài đặt.

### 12.3. Không có lựa chọn luôn tốt hơn

Cache-aware có thể nhanh hơn nhờ tối ưu cụ thể cho máy. Cache-oblivious có thể thích nghi tốt hơn khi chuyển sang máy khác. Nhưng một thuật toán cache-oblivious có thể có hằng số lớn, trong khi một thuật toán cache-aware được tinh chỉnh tốt có thể đạt hiệu năng thực tế cao hơn.

Cần đo trên workload và phần cứng đích, đồng thời giữ nguyên điều kiện so sánh.

## 13. Đo thực nghiệm cache

Phân tích tiệm cận cho biết xu hướng khi dữ liệu tăng, nhưng không mô tả hết các chi tiết phần cứng. Một thí nghiệm tốt nên đo cả thời gian và hành vi bộ nhớ.

### 13.1. Các đại lượng cần đo

- Thời gian wall-clock.
- Thời gian CPU.
- Số cache miss ở L1, L2 và LLC nếu bộ đếm phần cứng hỗ trợ.
- Số cache line hoặc byte được đọc và ghi.
- Tỷ lệ cache hit.
- Số lần cấp phát và lượng bộ nhớ tạm.
- Kích thước đầu vào và bố trí dữ liệu.
- Số luồng và mức độ tranh chấp cache.

### 13.2. Thiết kế benchmark

Để so sánh cache-aware và cache-oblivious:

1. Dùng cùng dữ liệu đầu vào và cùng kết quả cần tính.
2. Kiểm tra tính đúng đắn của đầu ra.
3. Chạy trên cùng máy và cùng cấu hình.
4. Thử nhiều kích thước đầu vào, cả nhỏ hơn và lớn hơn từng tầng cache.
5. Làm nóng dữ liệu hoặc kiểm soát cache state theo một quy trình thống nhất.
6. Chạy lặp lại nhiều lần và báo cáo trung vị hoặc phân vị.
7. Đo riêng chi phí khởi tạo, cấp phát và sao chép nếu chúng có ảnh hưởng.
8. Báo cáo compiler, flags, kiến trúc và số luồng.

### 13.3. Nhận biết working set

Working set là tập dữ liệu mà một đoạn tính toán cần truy cập thường xuyên. Nếu working set vừa cache, số miss có thể giảm mạnh. Nếu nó vượt dung lượng cache, dữ liệu có thể bị thay thế trước khi được dùng lại.

Tiling cố gắng làm cho working set của một vòng lặp vừa cache. Đệ quy cache-oblivious cố gắng tạo ra các bài toán con có working set giảm dần.

### 13.4. Cẩn thận với cache warm-up

Nếu lần chạy đầu đọc dữ liệu từ RAM hoặc đĩa, còn các lần sau dùng cache, thời gian có thể khác đáng kể. Cần quyết định benchmark đang đo:

- Cold-cache: dữ liệu chưa nằm trong cache.
- Warm-cache: dữ liệu đã được truy cập trước đó.
- Steady-state: hệ thống chạy lặp trong trạng thái ổn định.

Không được trộn kết quả của các trạng thái khác nhau mà không ghi rõ.

## 14. Giới hạn của mô hình ideal-cache

Mô hình lý tưởng hữu ích cho chứng minh, nhưng không phản ánh mọi yếu tố:

- Cache thực có thể không fully associative.
- Chính sách thay thế không phải tối ưu tuyệt đối.
- Cache line có thể bị nạp do prefetch.
- Ghi có thể gây write allocate hoặc write-back.
- Nhiều lõi có thể chia sẻ cache.
- TLB miss và page fault là chi phí riêng.
- Dữ liệu có thể bị phân mảnh hoặc không thẳng hàng.
- Compiler có thể đổi thứ tự truy cập hoặc vectorize vòng lặp.
- Phần cứng có thể có NUMA và chi phí truy cập bộ nhớ khác nhau theo vị trí.

Do đó, một thuật toán có cận cache miss tốt vẫn cần được benchmark. Ngược lại, một kết quả benchmark nhanh trên một máy không tự chứng minh cận lý thuyết tốt.

## 15. Thuật toán cache-oblivious song song

Khi chạy song song, các luồng có thể chia sẻ cache hoặc dùng cache riêng. Vì vậy, cache miss không chỉ phụ thuộc cách chia dữ liệu mà còn phụ thuộc cách phân công công việc.

Một thiết kế song song cần xét:

- Work: tổng số phép toán.
- Span: độ dài đường phụ thuộc dài nhất.
- Cache misses: số lần chuyển khối.
- False sharing: hai luồng sửa các biến khác nhau nhưng nằm cùng cache line.
- Cân bằng tải và chi phí đồng bộ.

Cache-oblivious không tự động giải quyết false sharing hoặc tranh chấp cache. Khi phân vùng dữ liệu cho các luồng, nên tránh để nhiều luồng ghi vào các vùng khác nhau nhưng cùng một cache line nếu có thể.

## 16. Quy trình thiết kế và đánh giá

Khi chọn giữa cache-aware và cache-oblivious, có thể theo quy trình:

1. **Xác định tầng bộ nhớ cần tối ưu.** Cache CPU, RAM/đĩa hay cả hai.
2. **Xác định đơn vị dữ liệu.** Số phần tử trong M và B phải cùng đơn vị.
3. **Mô tả mẫu truy cập.** Tuần tự, theo hàng, theo cột, ngẫu nhiên hay tái sử dụng.
4. **Ước lượng working set.** Xác định dữ liệu cần cùng tồn tại trong cache.
5. **Chọn chiến lược.** Dùng tile theo M,B hoặc chia đệ quy không tham số.
6. **Viết cận work và cache miss riêng.** Không nhầm số phép toán với số lần chuyển khối.
7. **Kiểm tra giả định.** Nêu ideal-cache, tall-cache và bố trí dữ liệu.
8. **Xử lý kích thước biên.** Đảm bảo các tile cuối và kích thước không phải lũy thừa hai được xử lý đúng.
9. **Benchmark nhiều kích thước.** Đo cả dưới và trên dung lượng cache.
10. **Kiểm tra tính đúng đắn.** So sánh kết quả với cách tính chuẩn.
11. **Đánh giá nhiều nền tảng.** Đặc biệt khi tuyên bố thuật toán có tính di động.
12. **Báo cáo trade-off.** Gồm thời gian, cache miss, bộ nhớ phụ và độ phức tạp cài đặt.

## 17. Những lỗi thường gặp

1. **Đồng nhất cache-aware với cache-oblivious.** Một thuật toán cache-aware chọn tham số từ M,B; cache-oblivious không dùng chúng trong mã.
2. **Cho rằng cache-oblivious không cần mô hình bộ nhớ.** Phân tích của nó vẫn dùng M và B.
3. **Chỉ đếm phép toán CPU.** Cần phân tích thêm cache miss hoặc I/O.
4. **Chọn tile quá lớn.** Các tile và dữ liệu tạm không cùng vừa cache, làm tăng thay thế.
5. **Chọn tile quá nhỏ.** Overhead vòng lặp, chỉ số và số lần chuyển tile tăng.
6. **Không xét bố trí ma trận.** Row-major và column-major có mẫu truy cập khác nhau.
7. **Nghĩ mọi thuật toán đệ quy đều cache-oblivious tối ưu.** Thứ tự truy cập và cấu trúc bài toán con mới quyết định cache complexity.
8. **Quên dữ liệu đầu ra.** Chuyển vị hoặc nhân ma trận cần tính cả ghi.
9. **Dùng cận ideal-cache như thời gian thực tế.** Cần benchmark trên cache set-associative và chính sách thay thế thật.
10. **Bỏ qua tall-cache.** Một số cận cần \(M=\Omega(B^2)\); phải nêu giả định.
11. **Nhầm cache miss với page fault.** Đây là các sự kiện ở những tầng khác nhau.
12. **Bỏ qua false sharing.** Nhiều luồng có thể tranh chấp cùng cache line dù ghi biến khác nhau.
13. **Không kiểm soát trạng thái cache khi benchmark.** Cold-cache và warm-cache có thể cho kết quả khác nhau.
14. **Chỉ thử một kích thước đầu vào.** Cần thử nhiều kích thước để thấy thời điểm working set vượt cache.
15. **Cho rằng cache-oblivious luôn nhanh hơn.** Hằng số và overhead đệ quy có thể làm nó chậm hơn một cài đặt cache-aware được tinh chỉnh.

## 18. Bài tập tự kiểm tra

### Bài 1: Định nghĩa cache-aware

Điều gì làm một thuật toán được gọi là cache-aware?

**Đáp án:**

Thuật toán biết hoặc được cấu hình theo các tham số bộ nhớ như dung lượng M và kích thước khối B, rồi dùng chúng để chọn tile, block hoặc số luồng xử lý.

### Bài 2: Định nghĩa cache-oblivious

Một thuật toán cache-oblivious có dùng M và B trong mã để chọn kích thước chia không?

**Đáp án:**

Không. Nó được thiết kế mà không cần biết trước M và B, thường dùng đệ quy để tạo các vùng làm việc ở nhiều kích thước. Phân tích vẫn biểu diễn cache miss theo M và B.

### Bài 3: Cache miss

Nếu cache line chứa B phần tử và chương trình duyệt tuần tự N phần tử, số miss đọc có bậc bao nhiêu?

**Đáp án:**

\[
\Theta(1+N/B)
\]

vì mỗi line cung cấp khoảng B phần tử liên tiếp.

### Bài 4: Tall-cache

Điều kiện tall-cache thường dùng là gì?

**Đáp án:**

\[
M=\Omega(B^2)
\]

Điều kiện này giúp các chứng minh chia khối có đủ dung lượng để giữ các vùng dữ liệu cần thiết.

### Bài 5: Tile cho phép nhân ma trận

Nếu cần giữ ba tile \(t\times t\) cùng cache, điều kiện đơn giản là gì?

**Đáp án:**

\[
3t^2\le M
\]

nên có thể chọn \(t=\Theta(\sqrt M)\) với hệ số phù hợp.

### Bài 6: Work và cache miss

Phép nhân ma trận cổ điển có bao nhiêu phép toán số học theo bậc?

**Đáp án:**

\[
\Theta(n^3)
\]

Số phép toán này khác với số cache miss.

### Bài 7: Cache miss của nhân ma trận

Nêu cận cache miss điển hình của nhân ma trận cổ điển theo tile hoặc đệ quy trong ideal-cache.

**Đáp án:**

\[
O\left(\frac{n^3}{B\sqrt M}+\frac{n^2}{B}\right)
\]

với các giả định chuẩn, gồm tall-cache.

### Bài 8: Chuyển vị trực tiếp

Với ma trận row-major, vì sao vòng lặp đọc A theo hàng nhưng ghi B theo cột có thể kém hiệu quả?

**Đáp án:**

Các lần ghi B cách nhau một stride bằng độ dài hàng. Mỗi lần có thể chạm cache line khác nhau và không tận dụng được nhiều phần tử trên mỗi line.

### Bài 9: Chuyển vị theo tile

Nếu tile nguồn và tile đích cùng cần nằm cache, điều kiện đơn giản là gì?

**Đáp án:**

\[
2t^2\le M
\]

do cần giữ hai tile \(t\times t\), bỏ qua vùng phụ.

### Bài 10: Cận chuyển vị

Chuyển vị ma trận n×n theo tile có thể đạt cận cache miss nào?

**Đáp án:**

\[
\Theta(1+n^2/B)
\]

trong mô hình và giả định phù hợp, vì mỗi phần tử cần được đọc và ghi một lần.

### Bài 11: Đệ quy cache-oblivious

Vì sao chia đệ quy có thể tự thích nghi với nhiều tầng cache?

**Đáp án:**

Cây đệ quy tạo các bài toán con ở nhiều kích thước. Khi một vùng con đủ nhỏ để vừa một tầng cache, các thao tác của nó có thể tái sử dụng dữ liệu trong tầng đó mà không cần thuật toán biết kích thước cache.

### Bài 12: Không phải mọi mergesort đều tối ưu I/O

Vì sao không thể kết luận mọi mergesort đệ quy đều đạt cận sắp xếp ngoài tối ưu?

**Đáp án:**

Cách trộn và cấu trúc bộ đệm quyết định số lần chuyển khối. Funnel sort dùng cấu trúc trộn nhiều đường đệ quy đặc biệt; mergesort hai đường thông thường không tự động đạt cùng cận theo M/B.

### Bài 13: Nhiều tầng cache

Một thuật toán cache-oblivious cần viết tile riêng cho L1, L2 và L3 không?

**Đáp án:**

Không. Một phép phân rã đệ quy phù hợp có thể tạo vùng làm việc ở nhiều kích thước; phân tích thay M và B của từng tầng để đánh giá.

### Bài 14: False sharing

Hai luồng ghi vào hai biến khác nhau nhưng cùng cache line có thể gây vấn đề gì?

**Đáp án:**

False sharing: cache coherence có thể liên tục chuyển quyền sở hữu cache line giữa các lõi, làm giảm hiệu năng dù hai luồng không ghi cùng biến.

### Bài 15: Đo thực nghiệm

Vì sao cần đo cả cache miss và thời gian chạy?

**Đáp án:**

Cache miss giúp giải thích hành vi chuyển dữ liệu; thời gian chạy phản ánh thêm CPU, prefetch, chính sách cache, đồng bộ và các chi phí phần cứng khác. Một đại lượng không thay thế hoàn toàn đại lượng kia.

### Bài 16: Chọn cách tiếp cận

Khi phần mềm chỉ chạy trên một nền tảng phần cứng cố định và có thể tinh chỉnh theo cache, cách tiếp cận nào có thể phù hợp?

**Đáp án:**

Cache-aware có thể phù hợp vì có thể chọn tile và bộ đệm theo M, B thực tế. Tuy nhiên vẫn cần benchmark và kiểm tra tính đúng đắn.

## 19. Kết luận về thuật toán nhận biết bộ nhớ đệm và thuật toán cache-oblivious

Thuật toán cache-aware sử dụng thông tin về dung lượng cache M và kích thước line B để chọn tile, block hoặc fan-in phù hợp. Thuật toán cache-oblivious không dùng trực tiếp các tham số này trong mã, thường dựa trên phân rã đệ quy để tạo các vùng làm việc ở nhiều kích thước. Cả hai đều nhằm giảm số lần chuyển khối bằng cách khai thác tính cục bộ không gian và thời gian.

Trong phép nhân ma trận, chia khối cho phép giữ ba tile trong cache với điều kiện \(3t^2\le M\), dẫn đến cận cache miss điển hình \(O(n^3/(B\sqrt M)+n^2/B)\). Chuyển vị theo tile đạt cận \(\Theta(1+n^2/B)\). Các thuật toán đệ quy cache-oblivious có thể đạt những cận tương ứng trong mô hình ideal-cache và điều kiện như tall-cache. Funnel sort là ví dụ về thiết kế sắp xếp cache-oblivious đạt cận I/O tối ưu.

Mô hình lý thuyết không thay thế đo đạc. Cache thực có chính sách thay thế, prefetch, nhiều lõi, TLB và nhiều tầng bộ nhớ. Khi đánh giá, cần báo cáo riêng work, cache miss, thời gian, bộ nhớ phụ và điều kiện benchmark. Lựa chọn cache-aware hay cache-oblivious phụ thuộc cấu hình triển khai, khả năng tinh chỉnh và mức độ cần di động giữa các nền tảng.

