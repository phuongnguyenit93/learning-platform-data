# Bố trí dữ liệu nhận biết bộ nhớ đệm và hướng cache-oblivious

> **Chương:** Dữ liệu ngoài bộ nhớ
> **Học phần:** `COMPUTER_SCIENCE_DATA_STRUCTURES`

Một thuật toán có thể thực hiện ít phép tính nhưng vẫn chạy chậm nếu liên tục lấy dữ liệu từ RAM hoặc thiết bị lưu trữ. CPU truy cập dữ liệu trong cache nhanh hơn nhiều so với RAM; RAM lại nhanh hơn SSD hoặc ổ đĩa. Vì vậy, khi dữ liệu lớn, cách bố trí phần tử trong bộ nhớ và thứ tự truy cập có thể quan trọng ngang với số phép toán.

**Bố trí nhận biết cache** (*cache-aware layout*) chọn kích thước khối, node hoặc tile dựa trên thông số phần cứng như dung lượng cache và kích thước cache line. **Thiết kế cache-oblivious** tổ chức dữ liệu và thuật toán sao cho tận dụng được nhiều cấp bộ nhớ mà không cần biết trước các thông số đó. Cả hai hướng đều tìm cách giảm số lần chuyển dữ liệu giữa các cấp bộ nhớ.

Mô tả học phần: Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán. Bài này tập trung vào cách đặt các cấu trúc đó trong bộ nhớ để giảm cache miss và I/O.

## 1. Vì sao bố trí dữ liệu ảnh hưởng hiệu năng?

Máy tính có nhiều cấp lưu trữ với dung lượng, độ trễ và đơn vị truyền dữ liệu khác nhau:

```text
CPU registers
     |
L1 cache  -> nhỏ, rất nhanh
     |
L2 cache  -> lớn hơn, chậm hơn
     |
L3 / shared cache
     |
Main memory (RAM)
     |
SSD / disk / remote storage
     -> dung lượng lớn, chi phí truy cập cao hơn
```

Khi CPU cần một địa chỉ chưa có trong cache, phần cứng thường nạp cả một cache line chứa địa chỉ đó. Nếu chương trình tiếp tục dùng các phần tử gần nhau, một lần nạp có thể phục vụ nhiều lần đọc. Nếu chương trình nhảy ngẫu nhiên giữa các vùng nhớ xa nhau, mỗi lần truy cập có thể gây thêm cache miss.

Với dữ liệu vượt quá RAM, hệ thống lưu trữ thường đọc/ghi theo block hoặc page. Đọc một record nhỏ có thể khiến cả block được chuyển vào bộ nhớ. Thuật toán nên tận dụng block đó trước khi chuyển sang block khác.

### 1.1. Hai dạng locality

**Temporal locality** (*tính cục bộ theo thời gian*): dữ liệu vừa được truy cập có khả năng được truy cập lại sớm. Ví dụ, một vòng lặp cập nhật cùng tile ma trận nhiều lần.

**Spatial locality** (*tính cục bộ theo không gian*): dữ liệu gần địa chỉ vừa truy cập có khả năng cũng sẽ được dùng. Ví dụ, duyệt mảng tuần tự.

Bố trí dữ liệu tốt giúp cả hai dạng locality:

- Đặt các trường thường được dùng cùng nhau gần nhau.
- Đặt các phần tử được duyệt tuần tự trong vùng nhớ liên tục.
- Chia dữ liệu lớn thành block vừa với cache hoặc page.
- Tái sử dụng block trước khi chuyển sang vùng dữ liệu khác.

### 1.2. Cache hit, cache miss và cache line

- **Cache hit:** dữ liệu đã có trong cache cần dùng.
- **Cache miss:** phải lấy dữ liệu từ cấp bộ nhớ thấp hơn.
- **Cache line:** đơn vị phần cứng thường được nạp hoặc ghi trả giữa các cấp cache.

Kích thước cache line phụ thuộc kiến trúc; 64 byte là giá trị thường gặp trên CPU hiện đại nhưng không phải quy luật cho mọi máy. Nếu một line có 64 byte và phần tử là int 4 byte, một line có thể chứa 16 phần tử liên tiếp.

Một lần đọc phần tử có thể kéo theo các phần tử lân cận. Bố trí tuần tự khai thác điều này; truy cập ngẫu nhiên khó tận dụng hơn.

## 2. Mô hình I/O và ký hiệu M, B

Để phân tích dữ liệu lớn, mô hình I/O (*external-memory model* hoặc *block-transfer model*) tách chi phí tính toán trong RAM khỏi chi phí chuyển block.

- `N`: số phần tử của dữ liệu.
- `M`: số phần tử có thể chứa trong bộ nhớ nhanh đang xét.
- `B`: số phần tử được truyền trong một block giữa bộ nhớ nhanh và bộ nhớ chậm.
- `N/B`: số block cần để quét tuần tự toàn bộ dữ liệu, bỏ qua phần dư.

Trong mô hình này, đọc hoặc ghi một block tính là một I/O. Một thuật toán có thể làm nhiều phép tính CPU trong lúc block đã nằm trong RAM mà không phát sinh I/O mới.

Lưu ý về đơn vị: M và B phải dùng cùng đơn vị phần tử. Nếu phần tử có kích thước khác nhau, có thể định nghĩa M và B theo byte rồi quy đổi sang số phần tử tương ứng.

### 2.1. Các chi phí cơ bản

| Công việc | Số lần chuyển block điển hình |
|---|---:|
| Đọc một phần tử ngẫu nhiên trong dữ liệu đã lưu | Thường 1 block nếu block chưa ở cache |
| Quét N phần tử liên tục | `O(1+N/B)` |
| Ghi N phần tử tuần tự | `O(1+N/B)` |
| Sắp xếp so sánh ngoài bộ nhớ tối ưu | `O((N/B) log_(M/B)(N/B))` trong miền tham số chuẩn |

Một phép truy cập ngẫu nhiên có thể chỉ lấy một phần tử nhưng vẫn kéo theo cả block. Ngược lại, quét tuần tự tận dụng gần như toàn bộ phần tử của mỗi block.

### 2.2. Tall-cache assumption

Nhiều kết quả cache-oblivious dùng giả định *tall cache*:

`M = Ω(B^2)`.

Ý nghĩa trực quan là bộ nhớ nhanh đủ lớn so với bình phương kích thước block. Giả định này giúp các bài toán con được chia đệ quy có thể tận dụng cache hiệu quả. Khi áp dụng một định lý I/O, cần kiểm tra giả định của định lý đó thay vì mặc định mọi kết quả đều đúng với mọi tỷ lệ M/B.

### 2.3. I/O complexity khác CPU complexity

Một thuật toán có thể làm `O(N log N)` phép so sánh nhưng chỉ cần số block transfer thấp nếu truy cập dữ liệu có locality. Ngược lại, một thuật toán có ít phép tính có thể chậm do hàng triệu lần truy cập ngẫu nhiên.

Khi thiết kế cho dữ liệu ngoài bộ nhớ, nên phân tích cả:

1. Số phép tính CPU.
2. Số block transfer hoặc cache miss.
3. Bộ nhớ phụ và số lần cấp phát.
4. Kích thước dữ liệu thực tế so với cache, RAM và page.

## 3. Bố trí cache-aware

Cache-aware layout biết hoặc đo được thông số của máy đích. Thiết kế có thể chọn kích thước tile, block, node hoặc fanout dựa trên dung lượng cache và cache line.

Ưu điểm là có thể điều chỉnh sát phần cứng. Nhược điểm là tham số tối ưu trên máy này có thể không tối ưu trên máy khác; khi chạy ở cấp cache khác, kích thước đã chọn có thể không còn phù hợp.

### 3.1. Blocking và tiling

Blocking chia dữ liệu thành các khối nhỏ. Tiling thường dùng cho ma trận và tensor, trong đó một tile là vùng con có các phần tử gần nhau.

Ví dụ ma trận N x N được chia thành các tile b x b:

```text
+---------+---------+---------+
| tile    | tile    | tile    |
| 0,0     | 0,1     | 0,2     |
+---------+---------+---------+
| tile    | tile    | tile    |
| 1,0     | 1,1     | 1,2     |
+---------+---------+---------+
| tile    | tile    | tile    |
| 2,0     | 2,1     | 2,2     |
+---------+---------+---------+
```

Thay vì quét toàn bộ một chiều rồi quay lại dữ liệu đã bị đẩy khỏi cache, thuật toán xử lý một tile hoặc một nhóm tile để tái sử dụng dữ liệu đang nằm trong cache.

### 3.2. Chọn kích thước tile

Giả sử phép nhân ma trận cần đồng thời làm việc với một tile của A, một tile của B và một tile của C. Nếu mỗi phần tử chiếm e byte, working set gần đúng là:

`3 b^2 e` byte.

Nếu dung lượng cache mục tiêu là `C` byte, có thể chọn b sao cho:

`3 b^2 e ≤ α C`

với `α<1` là hệ số dự phòng cho stack, metadata, associativity, các dữ liệu khác và cache line bị lãng phí.

Đây là ước lượng khởi đầu. Kích thước tile tốt nhất còn phụ thuộc cache associativity, TLB, compiler, vectorization và thứ tự vòng lặp. Nên benchmark trên workload thật.

### 3.3. Ví dụ C: nhân ma trận có blocking

Đoạn mã dưới đây dùng ma trận row-major, lưu liên tục theo hàng. Tham số tile do người triển khai chọn theo máy đích. Các vòng lặp giới hạn ở biên để xử lý kích thước không chia hết cho tile.

```c
#include <stddef.h>

void matmul_blocked(
    size_t n,
    size_t tile,
    const double *A,
    const double *B,
    double *C
) {
    if (tile == 0) {
        return;
    }

    for (size_t ii = 0; ii < n; ii += tile) {
        size_t i_end = (ii + tile < n) ? ii + tile : n;

        for (size_t jj = 0; jj < n; jj += tile) {
            size_t j_end = (jj + tile < n) ? jj + tile : n;

            for (size_t kk = 0; kk < n; kk += tile) {
                size_t k_end = (kk + tile < n) ? kk + tile : n;

                for (size_t i = ii; i < i_end; ++i) {
                    for (size_t k = kk; k < k_end; ++k) {
                        double aik = A[i * n + k];

                        for (size_t j = jj; j < j_end; ++j) {
                            C[i * n + j] += aik * B[k * n + j];
                        }
                    }
                }
            }
        }
    }
}
```

Để dùng hàm này, C phải được khởi tạo về 0 trước nếu cần tích ma trận thông thường. Với row-major, vòng lặp trong cùng chạy theo j, nên đọc liên tiếp các phần tử của hàng B và C. Giá trị aik được giữ trong biến scalar khi cập nhật một đoạn hàng C.

Blocking không thay đổi kết quả toán học của phép nhân, nhưng thay đổi thứ tự truy cập bộ nhớ. Trong mô hình lý tưởng, nếu ba tile vừa cache thì dữ liệu được tái sử dụng nhiều lần trước khi bị thay ra.

### 3.4. Bố trí node cho B-tree và B+ tree

Với dữ liệu lớn nằm trên SSD hoặc disk, B-tree/B+ tree giảm số tầng phải truy cập bằng cách đặt nhiều khóa và con trỏ trong một node.

Một node thường được thiết kế để vừa một block hoặc page. Nếu block có thể chứa khoảng B khóa/con trỏ theo mô hình đơn giản, fanout của cây là Θ(B). Chiều cao giảm còn khoảng:

`O(log_B N)`.

B+ tree thường lưu record hoặc con trỏ record ở các leaf; leaf nối với nhau theo thứ tự khóa để hỗ trợ range scan. Một truy vấn tìm điểm cần khoảng `O(log_B N)` lần đọc node, sau đó quét k kết quả liên tiếp cần thêm khoảng `O(k/B)` block.

Trong thực tế, node size phải tính cả header, key, child pointer, record pointer, alignment và phần trống dành cho insert. Node không nên chỉ được chọn bằng cách lấy kích thước page chia cho kích thước khóa.

### 3.5. AoS và SoA

Với nhiều bản ghi có nhiều trường, hai bố trí phổ biến là:

**Array of Structures (AoS):** mỗi record chứa tất cả trường, các record đặt liên tiếp.

```c
struct Particle {
    float x, y, z;
    float mass;
};

struct Particle particles[N];
```

**Structure of Arrays (SoA):** mỗi trường có một mảng riêng.

```c
float x[N];
float y[N];
float z[N];
float mass[N];
```

AoS thuận tiện khi mỗi thao tác cần hầu hết trường của một record. SoA hiệu quả khi một vòng lặp chỉ xử lý một vài trường trên rất nhiều record; các giá trị cùng trường nằm liên tục, thuận lợi cho vectorization và giảm tải cache không cần thiết.

Không có bố trí tốt nhất cho mọi workload. Hãy đo các thao tác đọc/ghi phổ biến và chọn layout phù hợp.

## 4. Cache-oblivious: không gắn với một kích thước cache cụ thể

Cache-oblivious design không nhận M hoặc B làm tham số của thuật toán. Thay vào đó, thuật toán dùng đệ quy hoặc layout phân cấp để dữ liệu được chia thành các bài toán con ngày càng nhỏ.

Khi một bài toán con vừa cache, các thao tác tiếp theo trên nó được phục vụ từ cache. Thuật toán không cần biết chính xác thời điểm đó xảy ra ở kích thước nào. Cùng một cách tổ chức có thể tận dụng L1, L2, L3 và bộ nhớ ngoài.

### 4.1. Mô hình ideal cache

Phân tích cache-oblivious thường dùng mô hình ideal-cache:

- Cache có dung lượng M và line/block size B.
- Cache thay thế theo chính sách tối ưu (ideal replacement).
- Thuật toán không biết M và B.
- Kết quả thường được nêu dưới tall-cache assumption.

Đây là mô hình phân tích, không phải mô tả chính xác mọi CPU. Cache thật có associativity hữu hạn, prefetch, coherence, TLB và chính sách thay thế khác nhau. Vì vậy, cache-oblivious là cách thiết kế có bảo đảm mô hình, không phải cam kết luôn nhanh nhất trên mọi máy.

### 4.2. Đệ quy phân rã bài toán

Một thuật toán cache-oblivious thường:

1. Chia bài toán thành các bài toán con theo cấu trúc dữ liệu.
2. Giải từng bài toán con đệ quy.
3. Kết hợp kết quả.
4. Không dùng ngưỡng dừng phụ thuộc dung lượng cache trong phần phân tích chính.

Khi kích thước bài toán con giảm đủ nhỏ, working set tự nằm trong một cấp cache. Các bài toán con tiếp tục nhỏ hơn cũng phù hợp với các cấp cache nhỏ hơn.

### 4.3. Cache-aware và cache-oblivious khác nhau thế nào?

| Tiêu chí | Cache-aware | Cache-oblivious |
|---|---|---|
| Biết M, B hoặc cache line | Có hoặc được đo/ước lượng | Không |
| Chọn tile/node size | Tham số phần cứng | Không gắn với một cache cụ thể |
| Khả năng điều chỉnh máy đích | Có thể tinh chỉnh sát máy | Một thiết kế có thể thích nghi nhiều cấp |
| Tính di động | Có thể cần tune lại | Ít phụ thuộc thông số máy |
| Phân tích | Dựa trên tham số đã biết | Chứng minh theo M, B dù thuật toán không nhận chúng |
| Chi phí triển khai | Có thể đơn giản nhưng cần tune | Thường cần đệ quy/layout phức tạp hơn |

Cache-aware không có nghĩa là thuật toán kém tổng quát; nó là lựa chọn hợp lý khi biết rõ máy đích và có thể benchmark. Cache-oblivious hữu ích khi muốn một thuật toán thích nghi nhiều cấp bộ nhớ mà không phải cung cấp tham số cache.

## 5. Layout van Emde Boas cho cây tìm kiếm tĩnh

Một cây tìm kiếm nhị phân cân bằng có thể được lưu theo thứ tự heap trong mảng: root ở chỉ số 0, hai con ở `2i+1` và `2i+2`. Cách này đơn giản, nhưng đường tìm kiếm root-to-leaf có thể nhảy giữa các vùng mảng lớn, làm locality không tốt khi cây rất lớn.

Layout van Emde Boas (*vEB layout*) sắp xếp cây theo cách đệ quy để các đoạn của đường tìm kiếm có xu hướng nằm gần nhau trong bộ nhớ.

### 5.1. Ý tưởng chia theo chiều cao

Với cây nhị phân hoàn chỉnh có chiều cao h:

1. Chia cây thành phần trên và các cây con phía dưới tại độ cao xấp xỉ h/2.
2. Đặt phần trên liên tục trong vùng nhớ.
3. Đặt lần lượt các cây con phía dưới, mỗi cây cũng theo vEB layout.
4. Áp dụng đệ quy cho đến node lá.

Như vậy, một đường tìm kiếm được gom thành các cụm ở nhiều thang kích thước. Cụm đủ nhỏ có thể nằm trong một block; khi đi sâu hơn, cụm tiếp theo cũng có cơ hội nằm trong block khác mà không cần biết B khi tạo layout.

### 5.2. Hình dung

```text
Cây logic:                   Bố trí vEB (minh họa):

             r                         [top]
          /     \                      [root + upper levels]
         a       b
       /  \    /  \                    [left lower subtree]
      c    d  e    f                   [right lower subtree]

Mỗi phần con tiếp tục được bố trí đệ quy.
```

Hình chỉ minh họa nguyên tắc gom các tầng trên và các cây con dưới; layout cụ thể phụ thuộc quy ước chiều cao, kích thước cây và cách đánh chỉ số.

### 5.3. Chi phí tìm kiếm

Với cây tìm kiếm nhị phân tĩnh cân bằng có N nút, vEB layout hỗ trợ tìm kiếm trong:

`O(log_B N)` block transfers

dưới các giả định chuẩn của mô hình cache-oblivious, đặc biệt tall cache `M=Ω(B^2)`. Dung lượng lưu trữ vẫn là `O(N)`.

Đây là kết quả cho layout tĩnh và truy vấn tìm kiếm. Cập nhật động cần cơ chế bổ sung để xử lý node được thêm/xóa; không thể suy ra rằng chỉ cần chèn một node vào mảng vEB là giữ nguyên bảo đảm.

### 5.4. Khi nào dùng vEB layout?

- Cây lớn, tương đối tĩnh hoặc cập nhật ít.
- Truy vấn tìm kiếm đi theo đường root-to-leaf.
- Muốn tận dụng locality ở nhiều cấp cache.
- Có thể chấp nhận việc tính toán vị trí con và duy trì layout phức tạp hơn.

Nếu cây cần insert/delete thường xuyên, B-tree/B+ tree hoặc một cấu trúc cache-oblivious động chuyên dụng có thể phù hợp hơn.

## 6. Thuật toán ma trận cache-oblivious

Ma trận là ví dụ rõ ràng cho thấy đệ quy có thể tạo locality mà không cần chọn tile size theo cache.

### 6.1. Chuyển vị ma trận

Chuyển vị ma trận A sang B nghĩa là:

`B[j,i]=A[i,j]`.

Nếu duyệt A theo hàng và ghi B theo cột, một trong hai luồng truy cập sẽ có bước nhảy lớn. Với ma trận lớn, điều này gây nhiều cache miss.

Một cách cache-oblivious là chia ma trận thành các phần tư, chuyển vị từng phần đệ quy, rồi đặt các phần vào đúng vị trí trong B. Đệ quy tiếp tục cho tới phần tử đơn hoặc kích thước cơ sở nhỏ cố định không phụ thuộc cache.

### 6.2. Pseudocode chuyển vị đệ quy

```text
TRANSPOSE(A, B, ar, ac, br, bc, rows, cols):
    # A[ar:ar+rows, ac:ac+cols] maps to
    # B[br:br+cols, bc:bc+rows].
    if rows == 1 and cols == 1:
        B[br, bc] = A[ar, ac]
        return

    if rows >= cols and rows > 1:
        mid = rows // 2
        TRANSPOSE(A, B, ar, ac, br, bc, mid, cols)
        TRANSPOSE(A, B, ar + mid, ac, br, bc + mid,
                  rows - mid, cols)
    else if cols > 1:
        mid = cols // 2
        TRANSPOSE(A, B, ar, ac, br, bc, rows, mid)
        TRANSPOSE(A, B, ar, ac + mid, br + mid, bc,
                  rows, cols - mid)
```

Việc luôn chia chiều lớn hơn giúp các bài toán con giảm kích thước. Pseudocode giả định A và B là hai vùng không chồng lấp, và vùng đích được cấp đủ kích thước. Với bố trí row-major và mô hình ideal-cache, thuật toán chuyển vị đệ quy có thể đạt số block transfer tuyến tính theo kích thước dữ liệu, khoảng `O(1+N^2/B)` cho ma trận vuông N x N, dưới các giả định phù hợp.

### 6.3. Nhân ma trận đệ quy

Nhân ma trận vuông có thể chia A, B, C thành các phần tư. Mỗi phép nhân ma trận lớn được biểu diễn bằng các phép nhân ma trận con và phép cộng ma trận con. Đệ quy tiếp tục tới kích thước cơ sở.

Trong mô hình ideal-cache và tall-cache, thuật toán nhân ma trận cache-oblivious chuẩn đạt số block transfer:

`O(N^3/(B sqrt(M)) + N^2/B)`

với ma trận dày N x N, bỏ qua hằng số và giả định phép toán số học tiêu chuẩn. Thành phần đầu là chi phí tính toán bị giới hạn bởi khả năng tái sử dụng tile trong cache; thành phần thứ hai là chi phí đọc/ghi dữ liệu đầu vào/đầu ra.

Kết quả này là một cận I/O cho thiết kế đệ quy phù hợp, không phải mọi cách viết đệ quy nhân ma trận đều tự động đạt được. Thứ tự phân rã, cách kết hợp kết quả và kích thước cơ sở có ảnh hưởng.

## 7. Bố trí cache cho các cấu trúc dữ liệu khác

### 7.1. Mảng và vector

Mảng liên tục có locality không gian tốt khi duyệt tuần tự. Vector động có thể cấp phát vùng nhớ lớn hơn kích thước hiện tại để giảm số lần cấp phát lại, nhưng khi resize phải sao chép phần tử sang vùng mới.

Nếu truy vấn chủ yếu quét, mảng liên tục thường có lợi thế hơn linked list vì mỗi cache line chứa nhiều phần tử liên tiếp. Linked list có thể có chi phí `O(1)` khi đã có node cần chèn/xóa, nhưng việc tìm node và đi theo con trỏ thường tạo truy cập ngẫu nhiên.

### 7.2. Linked list và pool allocation

Linked list truyền thống cấp phát node rải rác trong heap. Mỗi lần đi tới node tiếp theo có thể phụ thuộc vào con trỏ vừa đọc, khiến CPU khó prefetch và tăng cache miss.

Có thể cải thiện locality bằng:

- Cấp phát node từ arena hoặc pool theo lô.
- Lưu node trong mảng và dùng index thay vì con trỏ.
- Gom các node thường được truy cập cùng nhau.
- Dùng unrolled linked list, mỗi node chứa nhiều phần tử liên tiếp.

Các kỹ thuật này không đổi bản chất liên kết logic nhưng thay đổi vị trí vật lý.

### 7.3. Hash table

Hash table có thể có lookup kỳ vọng `O(1)`, nhưng hiệu năng thực tế phụ thuộc cách bucket và slot nằm trong cache.

- Open addressing thường giữ slot trong mảng liên tục, giúp locality tốt khi probe gần nhau.
- Chaining bằng linked list có thể gây pointer chasing và cache miss.
- Bucket lớn hoặc group probing có thể kiểm tra nhiều slot trong một cache line.
- Load factor quá cao làm số lần probe tăng; quá thấp lại tốn bộ nhớ và cache footprint.

Hash table cache-friendly thường ưu tiên kiểm tra nhiều metadata/slot liên tục trong một lần nạp line.

### 7.4. Heap

Binary heap lưu trong mảng có locality tốt hơn cây node cấp phát rời rạc. Cha và con có chỉ số tính được trực tiếp; heapify và duyệt tầng thường tận dụng mảng liên tục.

Với heap lớn hơn cache, một số biến thể d-ary heap giảm chiều cao bằng cách tăng số con mỗi node. Đổi lại, mỗi lần sift-down phải so sánh nhiều con hơn. Chọn d theo workload và cache line có thể cải thiện hiệu năng, nhưng không có một d tối ưu cho mọi máy.

### 7.5. Đồ thị

Adjacency list lưu các danh sách kề theo từng đỉnh. Nó tiết kiệm bộ nhớ cho đồ thị thưa, nhưng các danh sách có thể phân tán. CSR (*compressed sparse row*) lưu:

- Mảng `offset` cho điểm bắt đầu danh sách kề của mỗi đỉnh.
- Mảng `neighbor` liên tục chứa tất cả đỉnh kề.

CSR thường có locality tốt khi quét cạnh của nhiều đỉnh theo thứ tự. Nó phù hợp với workload đọc/duyệt lớn; thêm cạnh động khó hơn vì có thể cần rebuild hoặc cấu trúc phụ.

## 8. Phân tích và đo lường thực tế

Một layout có cận I/O tốt vẫn có thể chậm trên máy cụ thể nếu gặp cache conflict, TLB miss, false sharing hoặc chi phí tính chỉ số. Vì vậy, phân tích mô hình cần đi cùng đo lường.

### 8.1. Những đại lượng nên đo

- Thời gian chạy trên workload đại diện.
- L1/L2/L3 cache miss hoặc cache reference nếu công cụ phần cứng hỗ trợ.
- TLB miss và page fault.
- Băng thông bộ nhớ.
- Số lần cấp phát và lượng bộ nhớ thực tế.
- Tỷ lệ hit/miss theo kích thước dữ liệu.

So sánh cùng dữ liệu, cùng compiler/runtime và cùng điều kiện máy. Chạy nhiều lần, kiểm soát warm-up và báo cả median hoặc phân phối thay vì chỉ một kết quả.

### 8.2. Microbenchmark có thể đánh lừa

Một mảng nhỏ vừa L1 có thể làm thuật toán trông rất nhanh. Khi tăng kích thước vượt L2/L3, kết quả có thể đổi rõ rệt. Ngược lại, benchmark chạy đi chạy lại trên cùng dữ liệu có thể đo cache nóng thay vì workload thực tế.

Nên thử nhiều kích thước: nhỏ hơn L1, gần L2, gần L3, lớn hơn cache cuối và nếu liên quan thì lớn hơn RAM. Dữ liệu và thứ tự truy cập phải phản ánh cách ứng dụng thật hoạt động.

### 8.3. Không tối ưu cache bằng mọi giá

Blocking và layout đệ quy có thể tăng số nhánh, phép tính chỉ số, code size và độ phức tạp bảo trì. Nếu dữ liệu nhỏ hoặc workload hiếm, chi phí này có thể lớn hơn lợi ích cache.

Bắt đầu từ layout rõ ràng, đo bottleneck, rồi mới thay đổi. Cache-aware tuning phù hợp khi máy đích ổn định; cache-oblivious phù hợp khi muốn một cách phân rã đa cấp và có thể chấp nhận chi phí triển khai.

## 9. Hướng dẫn chọn thiết kế

| Workload | Hướng bố trí nên thử | Lý do |
|---|---|---|
| Quét mảng lớn | Mảng liên tục, tuần tự | Tận dụng mỗi cache line |
| Nhân ma trận trên máy cố định | Blocking/tiling cache-aware | Chọn tile theo cache |
| Nhân ma trận trên nhiều cấp cache | Phân rã cache-oblivious | Đệ quy tạo working set nhiều kích thước |
| Tìm kiếm cây tĩnh lớn | vEB layout | Gom các đoạn đường tìm kiếm |
| Index dữ liệu trên disk | B-tree/B+ tree node theo page | Giảm số block transfer |
| Quét record chỉ dùng vài trường | SoA | Tránh nạp trường không cần |
| Xử lý gần như toàn bộ record | AoS | Các trường liên quan nằm cùng nhau |
| Duyệt đồ thị thưa theo batch | CSR | Danh sách cạnh liên tục |
| Cập nhật hash set thường xuyên | Open addressing hoặc bucket grouping | Giảm pointer chasing |

Quy trình thực tế:

1. Xác định dữ liệu và thao tác nóng.
2. Xác định working set so với cache, RAM và storage.
3. Ước lượng block transfer hoặc cache miss.
4. Chọn layout đơn giản phù hợp workload.
5. Đo trên nhiều kích thước dữ liệu.
6. Chỉ thêm blocking, recursion hoặc layout chuyên biệt khi đo cho thấy lợi ích.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần hiểu |
|---|---|
| Cache-aware và cache-oblivious là một | Một hướng dùng thông số cache; hướng kia không dùng chúng làm tham số |
| Cache-oblivious nghĩa là không dùng cache | Thuật toán chủ động tận dụng cache qua locality và phân rã |
| Một lần truy cập một phần tử chỉ tốn một phần tử dữ liệu | Phần cứng thường truyền cả cache line hoặc block |
| O(1) lookup đồng nghĩa luôn nhanh | Hash lookup có thể gây cache miss và pointer chasing |
| Linked list luôn tốt vì insert/delete O(1) | Tìm node và duyệt thường kém locality |
| Tile càng lớn càng tốt | Tile quá lớn không vừa cache; quá nhỏ tăng overhead |
| vEB layout tự hỗ trợ update động hiệu quả | Kết quả tìm kiếm chuẩn nói về layout tĩnh; update cần thiết kế riêng |
| B-tree chỉ là BST có nhiều con | Node được thiết kế theo block/page để giảm I/O |
| Cache-oblivious luôn nhanh hơn cache-aware | Còn phụ thuộc phần cứng, compiler, workload và overhead đệ quy |
| Cache miss và disk I/O là một | Cache line và storage page/block có kích thước, chi phí khác nhau |

## 11. Bài tập tự luyện và gợi ý

**Bài 1 — Locality.** Phân biệt temporal locality và spatial locality bằng một ví dụ cho mỗi loại.

*Gợi ý:* Đọc lại cùng một tile nhiều lần là temporal; duyệt các phần tử liên tiếp trong mảng là spatial.

**Bài 2 — Cache line.** Cache line 64 byte chứa được bao nhiêu số nguyên 4 byte?

*Gợi ý:* 64/4 = 16 phần tử.

**Bài 3 — Mô hình I/O.** Quét N phần tử với block chứa B phần tử cần bao nhiêu block transfer?

*Gợi ý:* `O(1+N/B)`.

**Bài 4 — Tall cache.** Giả định M=Ω(B²) dùng để làm gì?

*Gợi ý:* Đảm bảo cache đủ lớn so với block để các phân tích cache-oblivious chuẩn có thể áp dụng.

**Bài 5 — Blocking.** Nhân ma trận cần ba tile b x b, mỗi phần tử e byte. Viết điều kiện working set vừa cache C.

*Gợi ý:* `3b²e≤αC` với hệ số dự phòng α nhỏ hơn 1.

**Bài 6 — Row-major.** Trong ma trận row-major, vòng lặp nào nên nằm trong cùng khi duyệt một hàng?

*Gợi ý:* Chỉ số cột tăng trong vòng lặp trong cùng.

**Bài 7 — B+ tree.** Vì sao node B+ tree thường được chọn gần kích thước page?

*Gợi ý:* Một lần đọc node lấy được nhiều khóa/con trỏ trong một block, giảm chiều cao và số I/O.

**Bài 8 — Range scan.** Tìm vị trí đầu tiên trong B+ tree có chi phí khoảng log_B N I/O; đọc thêm k kết quả liên tiếp tốn thêm khoảng bao nhiêu?

*Gợi ý:* Khoảng O(k/B) block nếu leaf nối theo thứ tự.

**Bài 9 — AoS/SoA.** Một vòng lặp chỉ đọc trường x của hàng triệu particle. Bố trí nào có thể giảm dữ liệu không cần nạp?

*Gợi ý:* SoA đặt toàn bộ x liên tục.

**Bài 10 — vEB layout.** vEB layout chia cây theo ý tưởng nào?

*Gợi ý:* Chia phần trên và các cây con dưới theo chiều cao xấp xỉ một nửa, rồi bố trí đệ quy.

**Bài 11 — Cache-oblivious.** Vì sao thuật toán đệ quy có thể thích nghi nhiều cấp cache dù không biết dung lượng cache?

*Gợi ý:* Các bài toán con xuất hiện ở nhiều kích thước; khi một bài toán con vừa một cấp cache, dữ liệu của nó được tái sử dụng tại đó.

**Bài 12 — Linked list.** Vì sao linked list có thể chậm hơn mảng khi duyệt toàn bộ dù cả hai đều O(N)?

*Gợi ý:* Node phân tán và pointer chasing gây nhiều cache miss; mảng đọc tuần tự tận dụng cache line.

**Bài 13 — CSR.** CSR gồm hai mảng chính nào?

*Gợi ý:* Offset và neighbor; offset chỉ vị trí bắt đầu danh sách kề, neighbor lưu các cạnh liên tục.

**Bài 14 — Đo benchmark.** Vì sao cần thử dữ liệu nhỏ hơn và lớn hơn cache cuối?

*Gợi ý:* Working set thay đổi khi vượt dung lượng cache; một benchmark chỉ chạy trên cache nóng có thể gây kết luận sai.

**Bài 15 — Chọn hướng.** Một ứng dụng triển khai trên một loại máy cố định, biết cache line và cache capacity, cần nhân ma trận lớn. Nên thử hướng nào trước?

*Gợi ý:* Cache-aware blocking/tiling, chọn tile theo working set rồi benchmark.

**Bài 16 — Nhiều máy.** Một thư viện chạy trên nhiều kiến trúc và muốn tận dụng nhiều cấp cache mà không yêu cầu người dùng cấu hình tile. Hướng nào đáng cân nhắc?

*Gợi ý:* Cache-oblivious recursion/layout, nhưng vẫn cần đo overhead trên các nền tảng mục tiêu.

---

**Điểm cần nắm:** Bố trí dữ liệu quyết định mức locality và số lần chuyển block giữa cache, RAM và storage. Mô hình I/O dùng M cho dung lượng bộ nhớ nhanh và B cho số phần tử mỗi block; quét tuần tự cần O(N/B) I/O. Cache-aware chọn tile hoặc node size theo phần cứng, như blocking ma trận và B+ tree theo page. Cache-oblivious dùng đệ quy hoặc layout phân cấp để thích nghi nhiều cấp bộ nhớ mà không nhận M, B làm tham số; vEB layout là ví dụ cho cây tìm kiếm tĩnh. Không có layout tối ưu cho mọi workload: hãy xét thao tác nóng, kích thước dữ liệu, locality, chi phí cập nhật và benchmark trên máy thật.
