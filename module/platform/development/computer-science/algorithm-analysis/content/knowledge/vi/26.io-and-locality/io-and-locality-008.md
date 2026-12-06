# Bố trí dữ liệu liên tiếp, theo khối và theo cấu trúc đệ quy

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **I/O và tính cục bộ**. Một thuật toán có thể thực hiện ít phép toán nhưng vẫn chạy chậm nếu liên tục truy cập những vùng nhớ xa nhau, bỏ phí dữ liệu đã được nạp vào cache hoặc đọc từng phần nhỏ từ bộ nhớ ngoài. Cách bố trí dữ liệu quyết định những phần tử nào nằm gần nhau, bao nhiêu phần tử có thể được đưa vào cache trong một lần và liệu thứ tự duyệt có tận dụng được dữ liệu đã nạp hay không.

Ta xem xét ba kiểu bố trí:

- **Liên tiếp (contiguous):** các phần tử được lưu sát nhau theo một thứ tự tuyến tính, chẳng hạn mảng.
- **Theo khối (blocked hoặc tiled):** dữ liệu được chia thành các khối có kích thước phù hợp với cache, trang nhớ hoặc block I/O.
- **Theo cấu trúc đệ quy (recursive layout):** dữ liệu được sắp xếp bằng cách chia bài toán thành các vùng con, rồi bố trí đệ quy từng vùng để giữ các phần liên quan gần nhau ở nhiều thang kích thước.

Ba cách này không loại trừ nhau. Một ma trận có thể được chia thành tile, mỗi tile lưu liên tiếp; một cây có thể dùng các node liên tiếp bên trong từng block; một layout đệ quy có thể đặt các vùng con liên tiếp trong một mảng.

Mục tiêu là hiểu mối quan hệ giữa biểu diễn dữ liệu, mẫu truy cập và chi phí I/O. Khi phân tích, cần tách số phép toán CPU khỏi số cache miss, số lần chuyển block và chi phí bộ nhớ phụ.

## 1. Mô hình bộ nhớ và chi phí I/O

### 1.1. Vì sao mô hình RAM chưa đủ?

Trong mô hình RAM đơn giản, truy cập một phần tử mảng theo chỉ số thường được tính O(1). Mô hình này hữu ích để phân tích số phép toán, nhưng không mô tả đầy đủ sự khác biệt giữa:

- Đọc hai phần tử nằm cạnh nhau trong cùng một cache line.
- Đọc hai phần tử nằm ở hai trang nhớ khác nhau.
- Theo con trỏ đến một node được cấp phát rải rác.
- Đọc tuần tự một file lớn từ SSD hoặc đĩa.

Phần cứng di chuyển dữ liệu theo đơn vị block hoặc cache line. Khi một địa chỉ được truy cập, hệ thống thường nạp cả vùng chứa địa chỉ đó. Nếu thuật toán tiếp tục dùng các phần tử lân cận, những lần đọc sau có thể được phục vụ từ cache. Nếu thuật toán nhảy đến vùng xa, dữ liệu vừa nạp có thể không được dùng.

### 1.2. Mô hình I/O ngoài bộ nhớ

Một mô hình lý thuyết thường dùng có hai tham số:

- M: dung lượng bộ nhớ trong, tính bằng số từ máy hoặc số phần tử có thể giữ cùng lúc.
- b: số từ máy trong một block chuyển giữa bộ nhớ ngoài và bộ nhớ trong.

Một lần chuyển block có chi phí một I/O. CPU có thể thực hiện các phép toán trên dữ liệu đã nằm trong bộ nhớ trong; mô hình tập trung đếm số block phải chuyển.

Nếu dữ liệu có N phần tử được lưu liên tiếp và thuật toán đọc tuần tự, số block cần đọc xấp xỉ:

\[
\left\lceil\frac{N}{b}\right\rceil
\]

Vì vậy, chi phí quét toàn bộ dữ liệu là:

\[
\boxed{\Theta\left(1+\frac{N}{b}\right)\text{ I/O}}
\]

Số hạng 1 xử lý trường hợp N nhỏ hơn b và biểu thức không bằng 0. Đây là cận cho một lượt quét tuần tự khi dữ liệu đã được lưu liên tiếp và không cần chuyển đổi định dạng.

### 1.3. Truy cập ngẫu nhiên

Nếu thuật toán đọc N phần tử ở N vị trí rải rác, mỗi lần có thể cần một block khác nhau. Trong trường hợp xấu, số I/O có thể là Θ(N), dù số phép đọc phần tử vẫn là N và mỗi phép đọc được xem O(1) trong mô hình RAM.

Nếu các truy cập ngẫu nhiên trùng vào cùng block hoặc block vẫn còn trong cache, số I/O thực tế có thể thấp hơn. Phân tích worst-case không được giả định điều đó nếu chưa có ràng buộc về mẫu truy cập.

### 1.4. Cache line, trang nhớ và block I/O

Các tầng bộ nhớ có đơn vị truyền dữ liệu khác nhau:

| Tầng | Đơn vị thường được nạp | Điều cần quan tâm |
|---|---|---|
| Cache CPU | Cache line | Spatial locality, temporal locality |
| Bộ nhớ ảo | Trang nhớ | TLB miss, page fault |
| Bộ nhớ ngoài | Block hoặc page I/O | Số lần đọc/ghi và kích thước chuyển |
| Mạng hoặc lưu trữ phân tán | Chunk hoặc message | Số lần truyền và kích thước payload |

Một layout tốt ở cache CPU chưa chắc tối ưu cho file format hoặc truy cập phân tán. Cần xác định tầng bộ nhớ mà thuật toán đang bị giới hạn.

### 1.5. Tính cục bộ không gian và thời gian

- **Spatial locality:** sau khi truy cập một địa chỉ, thuật toán sớm truy cập các địa chỉ gần nó.
- **Temporal locality:** thuật toán sớm sử dụng lại một dữ liệu vừa được truy cập.

Mảng liên tiếp thường hỗ trợ spatial locality. Một tile vừa cache có thể hỗ trợ cả hai loại locality nếu thuật toán tái sử dụng các phần tử nhiều lần trước khi chuyển sang tile khác.

Cấu trúc con trỏ rải rác thường làm spatial locality kém. Tuy nhiên, nếu một node hoặc một nhóm node được đặt gần nhau, layout theo block có thể giảm số block phải nạp.

## 2. Bố trí dữ liệu liên tiếp

Mảng liên tiếp lưu các phần tử theo thứ tự chỉ số. Nếu mỗi phần tử có kích thước s byte và địa chỉ phần tử đầu là base, địa chỉ phần tử i có dạng:

\[
addr(A[i])=base+i\cdot s
\]

Do đó, các phần tử kề nhau có địa chỉ cách nhau s byte.

### 2.1. Quét tuần tự

~~~text
SUM(A, n):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total
~~~

Vòng lặp đọc từng phần tử đúng một lần. Trong mô hình RAM, thời gian Θ(n). Nếu mỗi block chứa b phần tử, số I/O là:

\[
\Theta\left(1+\frac{n}{b}\right)
\]

Thuật toán tận dụng toàn bộ phần tử trong block trước khi chuyển sang block tiếp theo. Đây là một mẫu truy cập hiệu quả cho mảng liên tiếp.

### 2.2. Truy cập theo bước nhảy

~~~text
SUM-STRIDED(A, n, stride):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i * stride]
    return total
~~~

Trong RAM, vòng lặp vẫn có n lần đọc nên thời gian CPU có thể là Θ(n). Nhưng khi stride lớn, mỗi lần đọc có thể chạm một cache line hoặc một trang khác nhau.

Nếu mỗi lần đọc rơi vào block mới và block không được tái sử dụng, số I/O có thể tiến gần Θ(n) thay vì Θ(n/b). Vì vậy, cùng số phép đọc phần tử nhưng layout và thứ tự truy cập có thể tạo số lần chuyển block rất khác nhau.

### 2.3. Lợi ích của mảng liên tiếp

- Địa chỉ phần tử tính trực tiếp bằng phép cộng và nhân.
- Dễ đọc tuần tự và tận dụng prefetching.
- Ít metadata hơn cấu trúc con trỏ.
- Dễ cấp phát một vùng nhớ và chuyển dữ liệu theo block.
- Thường có hiệu quả cache tốt với phép toán duyệt tuyến tính.

### 2.4. Hạn chế

- Chèn hoặc xóa giữa mảng có thể phải dịch chuyển nhiều phần tử.
- Một vùng lớn có thể khó cấp phát liên tục trong một số môi trường.
- Nếu chỉ dùng một phần nhỏ của mỗi record, tải cả record có thể lãng phí băng thông.
- Truy cập theo nhiều chiều có thể không phù hợp với thứ tự lưu mặc định.

Mảng liên tiếp là lựa chọn mạnh cho quét tuần tự, nhưng không phải layout tối ưu cho mọi mẫu truy cập.

## 3. Bố trí trường dữ liệu: AoS và SoA

Với dữ liệu dạng bản ghi, ta có thể lưu các trường của mỗi bản ghi cạnh nhau hoặc lưu từng trường thành một mảng riêng.

### 3.1. Array of Structures (AoS)

AoS lưu các bản ghi liên tiếp, mỗi bản ghi chứa nhiều trường:

~~~text
records = [
    {x, y, weight},
    {x, y, weight},
    {x, y, weight},
    ...
]
~~~

Nếu thuật toán thường dùng tất cả trường của cùng một bản ghi, AoS có thể có locality tốt. Đọc một record có thể đưa các trường liên quan vào cùng cache line.

Nhưng nếu một vòng lặp chỉ cần trường x, CPU vẫn có thể phải nạp cache line chứa y và weight. Với record lớn, phần dữ liệu không dùng làm giảm số record hữu ích trên mỗi cache line.

### 3.2. Structure of Arrays (SoA)

SoA lưu mỗi trường thành một mảng riêng:

~~~text
x = [x0, x1, x2, ...]
y = [y0, y1, y2, ...]
weight = [w0, w1, w2, ...]
~~~

Nếu vòng lặp chỉ xử lý x, SoA cho phép đọc mảng x liên tiếp mà không nạp các trường khác. Cách này thường thuận lợi cho vectorization và quét theo từng trường.

Nếu thuật toán cần x, y và weight của từng record cùng lúc, SoA phải truy cập nhiều mảng riêng. Tùy cache, các mảng có thể nằm ở các vùng khác nhau, nhưng mỗi luồng truy cập vẫn liên tiếp.

### 3.3. AoS và SoA không có lựa chọn tốt nhất chung

| Mẫu truy cập | AoS thường phù hợp khi | SoA thường phù hợp khi |
|---|---|---|
| Dùng mọi trường của một record | Các trường cần cùng lúc | Chấp nhận đọc nhiều mảng |
| Chỉ quét một trường | Có thể lãng phí cache line | Chỉ đọc mảng trường cần dùng |
| Vector hóa theo trường | Có thể cần gather hoặc shuffle | Dữ liệu trường liên tiếp |
| Cập nhật một record | Các trường ở gần nhau | Cập nhật nhiều vùng mảng |
| Truyền dữ liệu theo trường | Có thể phải tách record | Có thể truyền riêng từng mảng |

Có thể dùng layout lai: lưu một nhóm trường thường được dùng cùng nhau thành một cấu trúc nhỏ, rồi lưu các nhóm đó trong mảng liên tiếp. Điều quan trọng là layout phản ánh workload thực tế.

## 4. Bố trí ma trận theo hàng và theo cột

Ma trận hai chiều cần một thứ tự tuyến tính trong bộ nhớ. Hai cách phổ biến là row-major và column-major.

### 4.1. Row-major

Trong row-major, các phần tử trên cùng một hàng nằm liên tiếp. Với ma trận m hàng, n cột:

\[
addr(A[i][j])=base+(i\cdot n+j)\cdot s
\]

Trong đó s là kích thước mỗi phần tử.

Quét theo hàng:

~~~text
for i = 0 to m - 1:
    for j = 0 to n - 1:
        process(A[i][j])
~~~

đọc các phần tử liên tiếp. Nếu mỗi block chứa b phần tử, số I/O gần với số block của toàn ma trận:

\[
\Theta\left(1+\frac{mn}{b}\right)
\]

### 4.2. Column-major

Trong column-major, các phần tử trên cùng một cột nằm liên tiếp:

\[
addr(A[i][j])=base+(j\cdot m+i)\cdot s
\]

Quét theo cột có locality tốt:

~~~text
for j = 0 to n - 1:
    for i = 0 to m - 1:
        process(A[i][j])
~~~

Nếu dùng column-major nhưng quét theo hàng, các truy cập cách nhau m phần tử. Khi m lớn, mỗi lần truy cập có thể chạm block khác.

### 4.3. Cùng thuật toán, khác thứ tự vòng lặp

Với row-major:

- Vòng lặp ngoài thường chạy theo hàng i.
- Vòng lặp trong thường chạy theo cột j.

Đổi hai vòng lặp có thể giữ nguyên số phép toán nhưng thay đổi locality. Đây là ví dụ rõ ràng cho thấy phân tích Θ(mn) theo RAM chưa phản ánh số cache miss hoặc I/O.

### 4.4. Chuyển vị ma trận

Chuyển vị cần đọc A[i][j] và ghi B[j][i]. Nếu cả A và B đều row-major, một trong hai luồng có thể truy cập theo hàng còn luồng kia truy cập theo cột.

Một thuật toán chuyển vị đơn giản có thể gây nhiều cache miss khi ma trận lớn. Blocking chia ma trận thành tile; trong mỗi tile, đọc một vùng nhỏ của A và ghi vùng tương ứng của B. Tile được chọn để dữ liệu cần thiết có cơ hội nằm trong cache trong suốt quá trình chuyển vị.

## 5. Bố trí dữ liệu theo khối (blocking và tiling)

Blocking chia dữ liệu thành các khối nhỏ, xử lý trọn một khối trước khi chuyển sang khối khác. Mục tiêu là giữ dữ liệu đang dùng trong cache hoặc bộ nhớ trong đủ lâu để tái sử dụng.

### 5.1. Chọn kích thước khối

Giả sử cache hoặc bộ nhớ trong có thể giữ M phần tử, còn mỗi block I/O chứa b phần tử. Một tile gồm t×t phần tử của ma trận cần:

\[
t^2\leq M
\]

nếu chỉ một tile cần nằm trong vùng nhớ được xét. Nếu thao tác đồng thời trên hai hoặc ba tile, cần dành chỗ cho tất cả chúng và các dữ liệu phụ.

Trong ma trận, một điều kiện thường dùng là tổng kích thước các tile hoạt động phải vừa cache. Ví dụ, phép nhân ma trận có thể cần tile từ A, B và C; do đó t cần đủ nhỏ để ba tile cùng tồn tại.

Kích thước block cũng phải phù hợp với băng thông và độ rộng cache line. Tile quá nhỏ tạo nhiều vòng lặp và overhead; tile quá lớn gây eviction và mất locality.

### 5.2. Quét ma trận theo tile

~~~text
for ii = 0 to m - 1 step t:
    for jj = 0 to n - 1 step t:
        for i = ii to min(ii + t, m) - 1:
            for j = jj to min(jj + t, n) - 1:
                process(A[i][j])
~~~

Vòng lặp ngoài chọn tile; vòng lặp trong xử lý phần tử bên trong tile. Nếu mỗi tile được đọc và xử lý liên tiếp, thuật toán có thể tận dụng spatial locality và giảm việc quay lại các block đã bị đẩy khỏi cache.

Cần xử lý tile biên khi m hoặc n không chia hết cho t.

### 5.3. Chuyển vị theo tile

~~~text
TRANSPOSE-BLOCKED(A, B, n, t):
    for ii = 0 to n - 1 step t:
        for jj = 0 to n - 1 step t:
            for i = ii to min(ii + t, n) - 1:
                for j = jj to min(jj + t, n) - 1:
                    B[j][i] = A[i][j]
~~~

Trong một tile, thuật toán làm việc trên vùng nhỏ của A và vùng tương ứng của B. Nếu tile đủ nhỏ, cả hai vùng có thể được giữ trong cache trong thời gian xử lý tile.

Blocking không làm giảm số phần tử phải đọc và ghi; nó thay đổi thứ tự để giảm cache miss hoặc I/O.

### 5.4. Phép nhân ma trận

Phép nhân C = A×B có ba vòng lặp cơ bản:

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        for k = 0 to n - 1:
            C[i][j] += A[i][k] * B[k][j]
~~~

Với row-major, truy cập A[i][k] liên tiếp theo k, nhưng B[k][j] nhảy theo hàng. Nếu ma trận lớn hơn cache, cách bố trí và thứ tự vòng lặp có thể tạo nhiều lần nạp block.

Thuật toán tiled xử lý các tile của A, B và C:

~~~text
for ii = 0 to n - 1 step t:
    for jj = 0 to n - 1 step t:
        for kk = 0 to n - 1 step t:
            multiply the corresponding tiles
~~~

Một tile của C được cập nhật qua các tile tương ứng của A và B. Nếu ba tile hoạt động vừa cache, dữ liệu có thể được tái sử dụng nhiều lần trước khi bị thay thế.

Trong mô hình I/O lý tưởng, với ma trận vuông n×n, bộ nhớ trong M từ và block b từ, thuật toán nhân ma trận cổ điển có thể đạt cận I/O:

\[
O\left(\frac{n^3}{b\sqrt M}+\frac{n^2}{b}\right)
\]

với giả định phù hợp về kích thước và thuật toán blocked. Số hạng \(n^2/b\) phản ánh việc đọc/ghi dữ liệu ma trận. Cận này cho thấy tăng tái sử dụng trong cache giúp giảm chuyển block so với cách truy cập kém locality.

### 5.5. Blocking có chi phí gì?

- Cần chọn kích thước tile hoặc điều chỉnh theo cache.
- Có thêm vòng lặp và xử lý biên.
- Tile quá lớn có thể làm cache thrashing.
- Tile quá nhỏ làm tăng overhead và giảm khả năng vector hóa.
- Nếu workload thay đổi hoặc cache khác nhau, kích thước cố định có thể không còn phù hợp.

Blocking phù hợp khi thuật toán tái sử dụng dữ liệu trong một vùng nhỏ trước khi chuyển đi. Nó ít giúp ích nếu mỗi phần tử chỉ được đọc đúng một lần và không có truy cập lân cận để tận dụng.

## 6. Bố trí dữ liệu theo cấu trúc đệ quy

Layout đệ quy sắp xếp dữ liệu theo các vùng con được chia lặp lại. Ý tưởng là các phần tử thường được truy cập cùng nhau ở một lời gọi đệ quy sẽ nằm gần nhau trong bộ nhớ.

### 6.1. Đệ quy theo hình học của dữ liệu

Với ma trận vuông, có thể chia thành bốn phần tư:

\[
A=
\begin{bmatrix}
A_{00}&A_{01}\\
A_{10}&A_{11}
\end{bmatrix}
\]

Sau đó bố trí đệ quy từng phần tư theo cùng quy tắc. Thứ tự lưu có thể là:

1. Phần tư trên trái.
2. Phần tư trên phải.
3. Phần tư dưới trái.
4. Phần tư dưới phải.

Mỗi phần tư lại được chia thành bốn phần nhỏ cho đến khi đạt kích thước cơ sở.

Layout này khác row-major. Trong row-major, toàn bộ một hàng nằm liên tiếp; trong layout đệ quy, một vùng vuông có thể được lưu thành một đoạn liên tiếp hoặc các đoạn gần nhau, tùy quy tắc triển khai.

### 6.2. Ví dụ chia ma trận 4×4

Chia ma trận thành bốn tile 2×2, rồi liệt kê các phần tử trong từng tile:

~~~text
A00: a00, a01, a10, a11
A01: a02, a03, a12, a13
A10: a20, a21, a30, a31
A11: a22, a23, a32, a33
~~~

Một vùng con 2×2 được lưu liên tiếp. Nếu thuật toán đệ quy xử lý trọn vùng con đó, nó có thể đọc một đoạn nhỏ liên tiếp thay vì nhảy qua các hàng của ma trận gốc.

### 6.3. Layout đệ quy cho cây

Cây nhị phân thường được biểu diễn bằng các node liên kết con trỏ. Nếu node được cấp phát rải rác, một phép duyệt có thể tạo pointer chasing: mỗi lần đọc node tiếp theo phụ thuộc vào địa chỉ được đọc từ node hiện tại.

Một layout đệ quy có thể lưu cây con liên tiếp theo thứ tự duyệt hoặc theo các cụm. Khi thuật toán truy cập một cây con, các node của cây con có cơ hội nằm trong ít block hơn.

Tuy nhiên, thứ tự lưu tối ưu phụ thuộc thao tác:
- Duyệt theo chiều sâu có thể hưởng lợi khi cây con được lưu gần nhau.
- Duyệt theo chiều rộng có thể hưởng lợi khi các node cùng mức nằm gần nhau.
- Tìm kiếm theo một nhánh có thể chỉ dùng một phần nhỏ của block đã nạp.

Không có một thứ tự duy nhất tối ưu cho mọi kiểu truy vấn trên cây.

### 6.4. Cache-oblivious layout

Một thuật toán cache-oblivious được thiết kế mà không dùng trực tiếp giá trị M và b của cache trong mã. Nó dựa vào chia để trị và locality đệ quy để hoạt động tốt trên nhiều kích thước block và dung lượng cache.

Điều này khác với blocking truyền thống:
- Blocking cache-aware chọn tile dựa trên kích thước cache hoặc benchmark.
- Cache-oblivious dùng cấu trúc đệ quy để tạo các vùng làm việc ở nhiều kích thước, hy vọng một mức đệ quy phù hợp với mỗi tầng cache.

Cache-oblivious không có nghĩa là không cần quan tâm đến cache. Phân tích vẫn dùng M và b để chứng minh số I/O; chỉ có thuật toán không cần biết trước các tham số đó khi chạy.

### 6.5. Layout van Emde Boas cho cây

Một ví dụ nổi tiếng là bố trí cây tìm kiếm theo kiểu van Emde Boas (vEB). Ý tưởng là chia cây theo chiều cao thành các cụm cây con, lưu cụm gốc và các cụm con theo một thứ tự đệ quy.

Mục tiêu là giảm số block phải nạp khi đi theo một đường tìm kiếm. Một đường đi qua cây có thể chạm ít block hơn so với cách lưu node rải rác hoặc theo một thứ tự không phù hợp.

Cần phân biệt layout vEB với cây B:
- Cây B thay đổi cấu trúc cây để mỗi node chứa nhiều khóa và phù hợp block.
- Layout vEB có thể giữ cây nhị phân logic nhưng thay đổi thứ tự lưu node.
- Cả hai đều nhằm giảm I/O, nhưng thay đổi ở hai lớp khác nhau: cấu trúc dữ liệu và bố trí bộ nhớ.

## 7. So sánh bố trí liên tiếp, theo khối và đệ quy

| Tiêu chí | Liên tiếp | Theo khối | Đệ quy |
|---|---|---|---|
| Nguyên tắc | Lưu theo thứ tự tuyến tính | Chia dữ liệu thành tile/block | Chia vùng con nhiều cấp |
| Locality mạnh | Quét tuần tự | Tái sử dụng trong tile | Truy cập theo vùng đệ quy |
| Tham số cấu hình | Thứ tự lưu, kích thước phần tử | Kích thước tile, block | Quy tắc chia và kích thước cơ sở |
| Ưu điểm | Đơn giản, prefetch tốt | Kiểm soát working set | Có thể thích nghi nhiều tầng cache |
| Hạn chế | Kém cho một số truy cập đa chiều | Phải chọn tile | Cài đặt và ánh xạ chỉ số phức tạp |
| Ví dụ | Mảng, vector, file tuần tự | Ma trận tiled, B-tree node | vEB tree, ma trận recursive |

### 7.1. Chọn theo mẫu truy cập

- Quét toàn bộ mảng một lần: bố trí liên tiếp thường đủ tốt.
- Quét một trường trong record lớn: SoA có thể giảm dữ liệu không cần đọc.
- Tính toán trên vùng ma trận nhỏ: blocking có thể giữ tile trong cache.
- Truy cập đệ quy vào các vùng con: layout đệ quy có thể giữ vùng làm việc gần nhau ở nhiều kích thước.
- Tìm kiếm trên đĩa: cấu trúc theo block như B-tree thường phù hợp hơn cây nhị phân con trỏ thông thường.

### 7.2. Kết hợp nhiều kiểu layout

Một cấu trúc có thể dùng:
- Mảng liên tiếp để lưu các node trong một block.
- Các block liên tiếp theo thứ tự đệ quy.
- Tile bên trong mỗi vùng con.
- Chỉ mục nhỏ để tìm nhanh block cần truy cập.

Phân tích cần mô tả đúng các tầng bố trí. Chỉ nói “dữ liệu lưu liên tiếp” là chưa đủ nếu thực tế chỉ các phần tử trong mỗi block liên tiếp còn các block nằm rải rác.

## 8. Tính toán chi phí I/O cho các cách bố trí

Giả sử N phần tử, block chứa b phần tử, bộ nhớ trong chứa M phần tử.

### 8.1. Quét mảng liên tiếp

Một lượt quét đọc mỗi block một lần:

\[
Q_{\mathrm{scan}}(N)=\Theta\left(1+\frac Nb\right)
\]

Nếu phải ghi kết quả cùng kích thước, số I/O vẫn cùng bậc, thường là khoảng hai lượt dữ liệu nếu đọc và ghi tuần tự.

### 8.2. Truy cập rải rác

Nếu mỗi phần tử được truy cập ở một block khác và không có tái sử dụng, cận trên có thể là:

\[
Q_{\mathrm{random}}(N)=O(N)
\]

Trong trường hợp mọi truy cập đều chạm block mới, số I/O là Θ(N). Nếu nhiều phần tử cùng block, số I/O giảm theo số block phân biệt được truy cập.

### 8.3. Quét theo tile

Nếu dữ liệu là ma trận n×n và tile t×t, số tile là xấp xỉ:

\[
\left\lceil\frac nt\right\rceil^2
\]

Mỗi tile có t² phần tử. Nếu thuật toán đọc mỗi tile một lần và xử lý trọn tile, tổng dữ liệu đọc vẫn n² phần tử; số I/O lý tưởng gần:

\[
\Theta\left(\frac{n^2}{b}\right)
\]

Blocking có giá trị lớn hơn khi mỗi tile được tái sử dụng nhiều lần, như nhân ma trận hoặc xử lý stencil, vì nó giảm việc nạp lại dữ liệu.

### 8.4. Working set và cache capacity

Working set là tập dữ liệu mà thuật toán cần sử dụng trong một khoảng thời gian. Nếu working set vừa cache, các lần truy cập lặp có thể được phục vụ mà không cần đọc lại từ bộ nhớ chậm hơn.

Nếu working set lớn hơn cache đáng kể, dữ liệu có thể bị đẩy ra trước khi được dùng lại. Điều này gây cache thrashing hoặc tăng số lần chuyển block.

Một quy tắc thiết kế là chọn tile sao cho tổng kích thước các vùng dữ liệu đang hoạt động không vượt quá phần cache dành cho chúng. Không nên chỉ xét kích thước một tile nếu thuật toán đồng thời giữ nhiều tile và buffer.

### 8.5. Cận I/O và cận thời gian CPU

Tổng thời gian thực tế có thể được mô hình hóa khái quát:

\[
T\approx T_{\mathrm{CPU}}+Q\cdot t_{\mathrm{transfer}}
\]

Trong đó Q là số lần chuyển block và t_transfer là chi phí trung bình một lần chuyển ở tầng đang xét. Đây là mô hình đơn giản; hệ thống hiện đại có thể chồng lấp tính toán và I/O, nên không phải lúc nào hai thành phần cộng tuyến tính.

Dù vậy, mô hình giúp xác định nguyên nhân chậm: CPU-bound, memory-bandwidth-bound hay I/O-bound.

## 9. Ví dụ thực tế: duyệt ma trận và xử lý ảnh

Giả sử một ảnh xám có chiều cao h, chiều rộng w và mỗi pixel chiếm một byte. Dữ liệu được lưu row-major.

### 9.1. Bộ lọc cục bộ

Một bộ lọc 3×3 tính pixel đầu ra từ vùng lân cận. Nếu duyệt từng pixel theo hàng và đọc các hàng lân cận, dữ liệu được truy cập trong các vùng gần nhau. Một số hàng có thể được tái sử dụng cho nhiều pixel liên tiếp.

Nếu mỗi pixel được xử lý bằng cách đọc lại chín pixel từ bộ nhớ mà không có cache, số lần đọc logic là khoảng 9hw. Nhưng số I/O thực tế có thể thấp hơn nhiều vì các pixel lân cận nằm trong cùng cache line và được tái sử dụng.

### 9.2. Tiling ảnh

Chia ảnh thành tile t×t. Để xử lý tile, cần thêm vùng halo ở biên có độ rộng bằng bán kính bộ lọc. Với bộ lọc 3×3, tile t×t cần vùng đầu vào xấp xỉ (t+2)×(t+2).

Nếu tile và vùng halo vừa cache, thuật toán xử lý các pixel trong tile trước khi chuyển sang tile khác. Điều này tăng tái sử dụng dữ liệu và giảm số lần đọc lặp.

### 9.3. Tile biên và tính đúng đắn

Ở biên ảnh, vùng lân cận có thể vượt phạm vi. Cần định nghĩa chính sách:
- Bỏ qua pixel biên.
- Đệm bằng 0.
- Lặp lại pixel biên.
- Phản chiếu vùng ảnh.

Tối ưu layout không được thay đổi ngữ nghĩa của thuật toán. Mỗi tile phải tạo đúng phần đầu ra tương ứng và xử lý vùng halo nhất quán.

## 10. Các yếu tố phần cứng ảnh hưởng đến locality

### 10.1. Cache line và prefetch

CPU thường nạp cache line có kích thước cố định. Truy cập tuần tự giúp phần cứng dự đoán địa chỉ tiếp theo và nạp trước dữ liệu. Truy cập theo con trỏ khó dự đoán hơn vì địa chỉ tiếp theo phụ thuộc giá trị node hiện tại.

### 10.2. TLB và trang nhớ

TLB lưu ánh xạ địa chỉ ảo sang địa chỉ vật lý cho các trang đã dùng gần đây. Truy cập rải rác qua nhiều trang có thể gây TLB miss ngay cả khi cache line của một số trang vẫn còn dữ liệu hữu ích.

Một layout compact có thể giảm số trang cần chạm, nhưng kích thước trang, huge pages và hệ điều hành cũng ảnh hưởng kết quả.

### 10.3. False sharing

Trong chương trình đa luồng, hai luồng có thể cập nhật các biến khác nhau nhưng nằm trên cùng cache line. Cache coherence có thể khiến line bị chuyển qua lại giữa các lõi; hiện tượng này gọi là false sharing.

Padding hoặc bố trí vùng dữ liệu riêng cho từng luồng có thể giảm false sharing, nhưng làm tăng bộ nhớ và có thể giảm mật độ dữ liệu.

### 10.4. Alignment

Căn chỉnh dữ liệu theo ranh giới cache line hoặc vector có thể giảm số lần truy cập vượt ranh giới và hỗ trợ vectorization. Tuy nhiên, padding quá nhiều làm tăng footprint và có thể khiến ít phần tử hơn nằm trong cache.

### 10.5. NUMA

Trên hệ thống NUMA, thời gian truy cập bộ nhớ phụ thuộc node xử lý và node chứa trang vật lý. Một layout tốt cần quan tâm cả locality trong cache và locality theo socket hoặc node. Phân bổ dữ liệu gần luồng sử dụng thường giúp giảm truy cập bộ nhớ từ xa.

## 11. Quy trình chọn và đánh giá layout

Khi thiết kế layout cho một thuật toán, có thể làm theo các bước:

1. **Xác định workload:** thao tác nào thường xuyên nhất và truy cập trường hoặc vùng dữ liệu nào?
2. **Xác định kích thước:** số phần tử, kích thước record, số chiều và tổng footprint.
3. **Chọn mô hình bộ nhớ:** cache line, trang nhớ, block I/O hay bộ nhớ phân tán.
4. **Mô tả mẫu truy cập:** tuần tự, stride, ngẫu nhiên, theo cây hay theo vùng.
5. **Đo locality:** cache miss, TLB miss, block I/O, working set và mức tái sử dụng.
6. **Chọn layout cơ sở:** mảng liên tiếp, AoS, SoA hoặc cấu trúc con trỏ.
7. **Thử blocking:** chọn tile để các vùng hoạt động cùng tồn tại trong cache.
8. **Thử layout đệ quy:** khi workload chia thành các vùng con ở nhiều kích thước.
9. **Giữ nguyên tính đúng đắn:** kiểm tra biên tile, thứ tự, aliasing và cập nhật đồng thời.
10. **Tách chi phí chuyển đổi:** nếu phải đổi từ layout nguồn sang layout đích, tính cả thời gian và bộ nhớ chuyển đổi.
11. **Benchmark đại diện:** dùng dữ liệu và mẫu truy cập gần workload thật, không chỉ dữ liệu tuần tự dễ dàng.
12. **Báo cáo nhiều chỉ số:** thời gian, I/O, cache miss, băng thông, bộ nhớ và kích thước tile.

### 11.1. Chi phí chuyển đổi layout

Chuyển từ row-major sang layout tile hoặc SoA có thể cần đọc và ghi toàn bộ dữ liệu. Với N phần tử lưu liên tiếp, chuyển đổi thường có cận thời gian Ω(N) và số I/O Θ(N/b) nếu đọc/ghi tuần tự.

Nếu chỉ chạy một lần, chi phí chuyển đổi có thể lớn hơn lợi ích. Nếu layout mới được dùng cho nhiều lượt xử lý, chi phí chuyển đổi có thể được phân bổ qua nhiều lần chạy.

Gọi C_convert là chi phí chuyển đổi, C_old là chi phí mỗi lượt với layout cũ và C_new là chi phí mỗi lượt với layout mới. Sau r lượt, đổi layout có lợi khi:

\[
C_{\mathrm{convert}}+rC_{\mathrm{new}}<rC_{\mathrm{old}}
\]

Nếu C_old > C_new, số lượt hòa vốn là:

\[
r>\frac{C_{\mathrm{convert}}}{C_{\mathrm{old}}-C_{\mathrm{new}}}
\]

Công thức này giả định workload và chi phí mỗi lượt ổn định. Nó giúp quyết định có nên tiền xử lý dữ liệu hay không.

### 11.2. Benchmark công bằng

- Dùng cùng dữ liệu đầu vào và cùng kết quả cần tạo.
- Đo riêng thời gian chuyển đổi và thời gian xử lý.
- Chạy nhiều lần và báo cáo trung vị hoặc phân vị.
- Giữ cùng compiler, flags, runtime và phần cứng.
- Warm-up hoặc flush cache theo đúng mục tiêu đo.
- Không so sánh một bản đã nằm trong cache với một bản vừa đọc từ đĩa nếu không ghi rõ.
- Ghi kích thước cache, block, tile và cách phân bổ dữ liệu khi có thể.

## 12. Những lỗi thường gặp

**Chỉ đếm phép toán CPU.** Hai thuật toán cùng Θ(n) có thể có số cache miss và I/O khác nhau rất lớn.

**Cho rằng mọi truy cập chỉ số đều O(1) trong thực tế.** O(1) trong mô hình RAM không nói số block phải nạp.

**Dùng row-major nhưng duyệt theo cột.** Bước nhảy lớn có thể làm giảm locality.

**Chọn tile chỉ theo một mảng.** Thuật toán có thể đồng thời cần tile của A, B, C và buffer; tổng working set mới quyết định tile có vừa cache không.

**Cho rằng blocking luôn cải thiện hiệu năng.** Nếu dữ liệu chỉ đọc một lần tuần tự, tile có thể chỉ thêm overhead.

**Nhầm cache-aware và cache-oblivious.** Blocking truyền thống dùng kích thước tile được chọn theo cache; layout đệ quy cache-oblivious không cần biết M và b lúc chạy.

**Cho rằng layout đệ quy luôn tốt hơn row-major.** Truy cập theo hàng có thể tốt hơn row-major; layout đệ quy phù hợp với workload chia vùng và tái sử dụng theo nhiều kích thước.

**Không tính chi phí chuyển đổi.** Layout mới có thể nhanh hơn mỗi lượt nhưng cần một lần chuyển đổi O(N).

**Bỏ qua false sharing và NUMA.** Locality giữa các luồng và socket có thể ảnh hưởng mạnh đến hiệu năng.

**Bỏ qua tile biên và halo.** Tối ưu vùng nhớ không được làm sai kết quả ở biên.

**Benchmark không đại diện.** Một layout có thể tốt trên quét tuần tự nhưng tệ trên truy vấn ngẫu nhiên hoặc cập nhật.

**Chỉ báo cáo thời gian tổng.** Thiếu cache miss, I/O và băng thông khiến khó xác định layout cải thiện nhờ đâu.

## 13. Bài tập tự kiểm tra

**Bài 1.** Trong mô hình I/O, bộ nhớ trong chứa M phần tử và một block chứa b phần tử. Một lượt quét N phần tử liên tiếp cần bao nhiêu I/O?

**Bài 2.** Vì sao truy cập mảng theo stride lớn có thể có số I/O cao hơn quét tuần tự dù số lần đọc phần tử bằng nhau?

**Bài 3.** Phân biệt AoS và SoA. Mỗi kiểu phù hợp với workload nào?

**Bài 4.** Với ma trận row-major, thứ tự vòng lặp nào cho locality tốt khi quét toàn bộ ma trận?

**Bài 5.** Vì sao chuyển vị ma trận có thể hưởng lợi từ blocking?

**Bài 6.** Nếu một thuật toán đồng thời cần ba tile t×t trong cache có dung lượng M phần tử, điều kiện đơn giản nào cần xét khi chọn t?

**Bài 7.** Phân biệt cache-aware blocking và cache-oblivious layout.

**Bài 8.** Layout đệ quy cho cây nhằm giảm chi phí nào?

**Bài 9.** Vì sao layout van Emde Boas và B-tree không phải cùng một khái niệm?

**Bài 10.** Khi nào chi phí chuyển đổi layout có thể được bù lại bởi các lượt xử lý sau?

**Bài 11.** False sharing là gì và một cách giảm nó?

**Bài 12.** Kể bốn chỉ số nên ghi khi benchmark một layout bộ nhớ.

### Gợi ý đáp án

1. \(\Theta(1+N/b)\) I/O khi đọc tuần tự.
2. Vì mỗi lần truy cập có thể chạm block hoặc trang khác nhau, làm giảm số phần tử hữu ích trên mỗi lần nạp.
3. AoS đặt các trường của một record cạnh nhau, phù hợp khi dùng nhiều trường cùng lúc; SoA đặt từng trường thành mảng riêng, phù hợp khi quét một trường hoặc vector hóa theo trường.
4. Với row-major, vòng lặp hàng ở ngoài và cột ở trong để đọc các phần tử liên tiếp.
5. Tile giữ vùng nhỏ của ma trận nguồn và đích gần nhau trong cache, giảm truy cập theo stride lớn và tái sử dụng block.
6. Tổng dung lượng ba tile xấp xỉ \(3t^2\) phần tử cộng buffer phải không vượt phần M dành cho chúng; cần xét kích thước các dữ liệu phụ.
7. Cache-aware chọn tile dựa trên kích thước cache; cache-oblivious dùng chia đệ quy mà không cần biết M,b khi chạy.
8. Giảm số block phải nạp khi truy cập một cây con hoặc đi theo một đường tìm kiếm.
9. vEB chủ yếu thay đổi thứ tự lưu node của cây; B-tree thay đổi cấu trúc node để chứa nhiều khóa và giảm chiều cao.
10. Khi số lượt sử dụng layout mới đủ lớn để tổng tiết kiệm mỗi lượt vượt chi phí chuyển đổi ban đầu.
11. Hai luồng cập nhật biến khác nhau nhưng cùng cache line làm line bị chuyển qua lại; padding hoặc tách vùng dữ liệu theo luồng có thể giảm hiện tượng.
12. Thời gian, cache miss, TLB miss, số I/O, băng thông, bộ nhớ đỉnh hoặc số lần cấp phát.

## Kết luận

Bố trí dữ liệu quyết định cách thuật toán khai thác cache, trang nhớ và block I/O. Mảng liên tiếp hỗ trợ quét tuần tự; AoS và SoA phù hợp với các kiểu truy cập trường khác nhau; blocking giữ các vùng làm việc nhỏ trong cache; layout đệ quy có thể duy trì locality ở nhiều kích thước và hỗ trợ các thuật toán chia vùng hoặc truy cập cây.

Không có layout tối ưu cho mọi workload. Hãy xác định mẫu truy cập, kích thước working set và tầng bộ nhớ cần tối ưu; sau đó chọn thứ tự liên tiếp, tile hoặc cấu trúc đệ quy phù hợp. Khi đánh giá, tách số phép toán CPU khỏi số cache miss và I/O, tính cả chi phí chuyển đổi layout, và dùng benchmark đại diện để xác nhận lợi ích trên hệ thống thực tế.
