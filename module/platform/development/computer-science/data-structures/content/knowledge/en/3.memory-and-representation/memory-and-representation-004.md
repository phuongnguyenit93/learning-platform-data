# Tính cục bộ dữ liệu và ảnh hưởng của bộ nhớ đệm

Trong phân tích cấu trúc dữ liệu, hai cách cài đặt có thể cùng mất `O(n)` thời gian nhưng tốc độ thực tế vẫn chênh lệch đáng kể. Nguyên nhân không chỉ nằm ở số phép so sánh hay phép gán: **vị trí dữ liệu trong bộ nhớ** và **thứ tự chương trình truy cập dữ liệu** cũng quyết định CPU có phải chờ lấy dữ liệu hay không.

Bài học thuộc phần **Bộ nhớ và biểu diễn** của mô-đun cấu trúc dữ liệu. Hiểu tính cục bộ và bộ nhớ đệm giúp giải thích vì sao mảng thường duyệt nhanh, danh sách liên kết có thể tốn thời gian khi lần theo con trỏ, heap thường được lưu bằng mảng và cùng một đồ thị có thể phù hợp với nhiều biểu diễn. Đây là kiến thức bổ sung cho việc chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị theo **bất biến**, **phép toán**, **độ phức tạp thời gian** và **bộ nhớ**.

Sau bài này, bạn có thể:

1. Phân biệt **tính cục bộ theo không gian** và **tính cục bộ theo thời gian**.
2. Mô tả cache line, cache hit/miss, working set và vì sao cách duyệt ảnh hưởng hiệu năng.
3. Giải thích ảnh hưởng của cách bố trí phần tử đến mảng, danh sách liên kết, heap, bảng băm, cây và đồ thị.
4. Phân biệt chi phí Big-O với chi phí truy cập bộ nhớ thực tế.
5. Thiết kế phép đo công bằng và nhận biết những trường hợp tối ưu cục bộ không đáng đánh đổi tính đúng đắn hoặc độ đơn giản.

## 1. Vì sao CPU không đọc mọi dữ liệu với cùng tốc độ?

CPU thực hiện phép toán trên dữ liệu lấy từ thanh ghi và các tầng bộ nhớ. Nhưng bộ nhớ chính (RAM) thường có **độ trễ truy cập** cao hơn nhiều so với thanh ghi và các vùng bộ nhớ đệm (cache) gần lõi CPU. Để giảm thời gian chờ, phần cứng giữ lại những khối dữ liệu mới dùng hoặc có khả năng sắp được dùng.

Một mô hình đơn giản:

```mermaid
flowchart TD
    REG["Thanh ghi CPU"] --> L1["Cache L1"]
    L1 --> L2["Cache L2"]
    L2 --> L3["Cache L3 (nếu có)"]
    L3 --> RAM["RAM"]
    RAM --> DISK["Ổ đĩa / lưu trữ thứ cấp"]
```

Sơ đồ chỉ minh họa ý tưởng **phân cấp bộ nhớ**: càng gần CPU, khả năng truy cập càng nhanh nhưng dung lượng thường càng nhỏ. Cấu hình cụ thể tùy kiến trúc: không phải CPU nào cũng có L3, bộ đệm có thể được chia sẻ giữa nhiều lõi, và SSD/ổ đĩa không đóng vai trò như một tầng cache CPU tự động trong mọi truy cập. Thanh ghi, cache và RAM cũng không phải những "kho" độc lập mà lập trình viên thông thường phải tự chuyển từng biến giữa chúng.

**Cache hit** xảy ra khi dữ liệu cần đọc đã nằm trong tầng cache thích hợp. **Cache miss** xảy ra khi dữ liệu chưa có ở tầng đó; CPU phải tìm ở tầng tiếp theo hoặc tới RAM. Một miss ở L1 vẫn có thể được phục vụ từ L2/L3, nên không thể đồng nhất mọi miss với một lần đọc RAM.

### Cache line: đơn vị chuyển dữ liệu quan trọng

Cache thường lưu và trao đổi dữ liệu theo **khối**, gọi là *cache line*, thay vì chỉ một byte mà lệnh vừa yêu cầu. Trên nhiều CPU phổ biến, một line có kích thước **64 byte**, nhưng đây là ví dụ điển hình chứ không phải quy tắc cho mọi bộ xử lý.

Nếu một mảng số nguyên 32-bit chiếm 4 byte mỗi phần tử và bắt đầu ở địa chỉ căn chỉnh thuận lợi, một cache line 64 byte có thể chứa **16 phần tử liền kề**:

```text
Mảng số nguyên 32-bit liên tiếp trong bộ nhớ

Cache line giả định 64 B
┌────┬────┬────┬────┬────┬──────────┬────┐
│ a0 │ a1 │ a2 │ a3 │ a4 │   ...    │a15 │
└────┴────┴────┴────┴────┴──────────┴────┘
   4 B mỗi phần tử × 16 phần tử = 64 B
```

Đọc `a[0]` có thể đưa cả line chứa `a[0]` đến `a[15]` vào cache. Những lần đọc `a[1]`, `a[2]` ngay sau đó có cơ hội dùng dữ liệu đã được mang đến. Ngược lại, khi mỗi lần đọc nhảy tới một vùng nhớ xa, chương trình có thể mang về nhiều byte nhưng chỉ sử dụng rất ít byte trong mỗi line.

Các con số trong ví dụ giả định kiểu dữ liệu có kích thước 4 byte, các phần tử nằm liên tiếp và line kích thước 64 byte. Kích thước thật của kiểu, căn chỉnh và tổ chức cache phụ thuộc ngôn ngữ, trình biên dịch và phần cứng.

## 2. Hai dạng tính cục bộ dữ liệu

**Tính cục bộ (*locality*)** là xu hướng chương trình truy cập lại địa chỉ từng dùng hoặc truy cập những địa chỉ gần nhau trong một khoảng thời gian ngắn.

### Tính cục bộ theo không gian (spatial locality)

Nếu vừa đọc một địa chỉ, chương trình có khả năng sớm đọc các địa chỉ **gần địa chỉ đó**.

- Duyệt mảng từ `a[0]` đến `a[n-1]` thường có tính cục bộ không gian tốt vì các phần tử ở sát nhau trong bộ nhớ.
- Duyệt tuần tự các bản ghi nằm liên tiếp cũng có thể tận dụng line đã nạp và bộ phận dự đoán truy cập (*prefetcher*).
- Lần theo các nút được cấp phát ở những nơi rải rác có thể kém cục bộ hơn vì mỗi nút kế tiếp nằm ở line khác.

### Tính cục bộ theo thời gian (temporal locality)

Nếu vừa truy cập một địa chỉ, chương trình có khả năng **truy cập lại chính địa chỉ ấy sớm**.

- Cập nhật đi cập nhật lại một biến đếm hoặc một phần tử "nóng" có thể khai thác dữ liệu còn trong thanh ghi/cache.
- Tìm kiếm nhiều lần trên một cấu trúc đủ nhỏ để nằm trong cache có thể nhanh hơn nhiều so với lần đầu vừa phải nạp dữ liệu.
- Một phần tử được dùng lại sau khi đã duyệt khối dữ liệu quá lớn có thể đã bị đẩy khỏi cache, nên không chắc đạt hit.

Hai dạng cục bộ có thể xuất hiện cùng lúc. Ví dụ, lặp nhiều lượt trên một mảng nhỏ khai thác **không gian** trong mỗi lượt và **thời gian** giữa các lượt. Ngược lại, một mảng khổng lồ được duyệt đúng một lượt có thể có cục bộ không gian tốt nhưng rất ít tái sử dụng dữ liệu theo thời gian.

| Kiểu truy cập | Cục bộ không gian | Cục bộ thời gian | Lý do |
| --- | --- | --- | --- |
| Duyệt liên tiếp các phần tử mảng | Thường tốt | Có thể thấp nếu chỉ một lượt | Đọc được nhiều phần tử từ một cache line. |
| Lặp lại tính toán trên một nhóm phần tử nhỏ | Thường tốt | Thường tốt | Các dòng cache vừa nạp có cơ hội được dùng lại. |
| Đọc các địa chỉ ngẫu nhiên trong tập rất lớn | Thường kém | Thường kém | Ít khả năng dữ liệu cần đọc nằm trong line mới nạp hoặc còn trong cache. |
| Lần theo con trỏ trong danh sách liên kết rải rác | Thường kém | Tùy mức độ lặp lại | Địa chỉ nút tiếp theo chỉ biết sau khi đọc nút hiện tại. |

**Lưu ý:** "truy cập theo chỉ số" không đồng nghĩa với "truy cập theo thứ tự". Mảng cho phép lấy `a[i]` trong `O(1)`, nhưng nếu các `i` là những vị trí ngẫu nhiên thì mức độ cục bộ có thể kém hơn duyệt từ đầu đến cuối.

## 3. Working set, bước nhảy truy cập và cache miss

**Working set** là lượng dữ liệu thực sự được chương trình truy cập trong một giai đoạn xử lý. Một tập dữ liệu được lưu có thể rất lớn nhưng working set của một thao tác lại nhỏ, ví dụ chỉ đọc vài bản ghi được dùng thường xuyên.

Nếu working set được truy cập lặp lại và nằm vừa trong cache, chương trình có cơ hội tái sử dụng cache line. Nếu working set lớn hơn khả năng chứa hiệu quả của cache hoặc nhiều truy cập tranh chấp vị trí trong cache, các line bị thay thế trước khi được dùng lại. Kích thước cache danh nghĩa **không đủ** để bảo đảm hit: ánh xạ tập hợp (*set associativity*), dữ liệu từ luồng khác, chính sách thay thế và cách căn chỉnh cũng ảnh hưởng.

### Bước nhảy truy cập (*stride*)

*Stride* là khoảng cách giữa hai địa chỉ truy cập liên tiếp. Ví dụ với mảng số nguyên 4 byte:

```text
Stride 1 phần tử:  a[0], a[1], a[2], a[3], ...
Stride 16 phần tử: a[0], a[16], a[32], a[48], ...
```

Trong ví dụ line 64 byte chứa 16 phần tử, stride 1 có thể dùng đến 16 số nguyên từ cùng line, trong khi stride 16 có thể chỉ đọc một số nguyên từ mỗi line. Điều này làm giảm **hiệu quả sử dụng dữ liệu đã truyền**, dù cơ chế prefetch vẫn có thể giảm một phần độ trễ của kiểu truy cập có stride đều đặn.

Không thể suy ra tổng số cache miss chỉ từ stride: dữ liệu có thể còn trong cache, line có thể bị đẩy ra, truy cập ghi làm phát sinh lưu lượng bổ sung và các tầng cache có hành vi khác nhau. Tuy vậy, stride là một tín hiệu quan trọng khi phân tích chương trình duyệt mảng hoặc ma trận.

## 4. Ví dụ: cùng một ma trận, khác thứ tự duyệt

Trong C, mảng hai chiều khai báo `int a[ROWS][COLS]` dùng biểu diễn **row-major**: các phần tử trên cùng một hàng nằm sát nhau trong bộ nhớ. Vì thế, duyệt hết từng hàng thường thuận lợi hơn duyệt hết từng cột.

```c
#include <stddef.h>
#include <stdint.h>

#define ROWS 1024
#define COLS 1024

/* Mỗi phần tử int của ma trận được đặt liên tiếp theo hàng. */
int a[ROWS][COLS];

int64_t sum_by_row(void) {
    int64_t total = 0;
    for (size_t r = 0; r < ROWS; ++r) {
        for (size_t c = 0; c < COLS; ++c) {
            total += a[r][c];
        }
    }
    return total;
}

int64_t sum_by_column(void) {
    int64_t total = 0;
    for (size_t c = 0; c < COLS; ++c) {
        for (size_t r = 0; r < ROWS; ++r) {
            total += a[r][c];
        }
    }
    return total;
}
```

Hai hàm đều đọc `ROWS × COLS` phần tử, cộng chúng và có độ phức tạp **`Θ(ROWS × COLS)`**. Nhưng thứ tự địa chỉ rất khác:

```text
Ma trận 3 × 4 lưu theo hàng (row-major):

          c0   c1   c2   c3
Hàng r0:   0    1    2    3
Hàng r1:   4    5    6    7
Hàng r2:   8    9   10   11

Duyệt theo hàng:   0 → 1 → 2 → 3 → 4 → 5 → ...
Duyệt theo cột:   0 → 4 → 8 → 1 → 5 → 9 → ...
```

Đối với các hàng dài, duyệt theo cột tạo khoảng nhảy địa chỉ cỡ `COLS × sizeof(int)` byte, có thể làm giảm tỉ lệ dữ liệu hữu ích trên mỗi line được nạp và gây thêm miss. Với ma trận nhỏ nằm vừa trong cache, chênh lệch có thể rất ít; bộ biên dịch cũng có thể tối ưu hoặc biến đổi hai vòng lặp. Muốn đo hai hàm, phải khởi tạo ma trận, sử dụng kết quả để tránh bị tối ưu bỏ, chọn cờ biên dịch nhất quán và chạy nhiều lần trong cùng môi trường.

**Đừng áp dụng máy móc quy tắc row-major cho mọi ngôn ngữ.** Fortran và nhiều mảng theo cấu hình column-major lại ưu tiên chiều cột; `list` hai chiều trong Python thường là danh sách chứa tham chiếu tới các danh sách hàng, không phải một khối số nguyên hai chiều liên tục như khai báo C ở trên. Cần kiểm tra **biểu diễn thực tế** của dữ liệu.

## 5. Vì sao mảng thường khác danh sách liên kết dù cùng Big-O?

Mảng thông thường lưu các phần tử cùng kiểu **liên tiếp về mặt địa chỉ**, còn danh sách liên kết lưu các nút nối nhau qua tham chiếu/con trỏ. Duyệt toàn bộ hai cấu trúc đều mất `Θ(n)` phép ghé thăm nút/phần tử, nhưng số lần chờ bộ nhớ có thể khác.

```text
Mảng phần tử kích thước cố định:

  [10][20][30][40][50][60]  → gần nhau theo địa chỉ

Danh sách liên kết cấp phát rời rạc:

  [10|next] ──→ [20|next] ──→ [30|next] ──→ ...
    địa chỉ A      địa chỉ K      địa chỉ C
```

Lợi thế thường gặp của mảng khi duyệt liên tiếp:

- Nhiều phần tử có thể nằm trong cùng cache line; số byte kéo theo thường được dùng hiệu quả.
- Phần cứng dễ nhận ra dòng truy cập tuần tự để prefetch dữ liệu sắp cần.
- Phần tử liền kề có thể được truy cập độc lập; CPU có cơ hội tổ chức nhiều yêu cầu bộ nhớ chồng lấn.

Những bất lợi thường gặp của danh sách liên kết cấp phát rải rác:

- Mỗi nút tốn thêm dung lượng lưu con trỏ và có thể có phần căn chỉnh/metadata cấp phát.
- Con trỏ `next` của nút hiện tại cần được đọc trước khi biết địa chỉ nút sau, tạo **chuỗi phụ thuộc dữ liệu** khó che giấu độ trễ.
- Một cache line có thể chứa nhiều byte của nút không cần thiết cho thao tác đang xét.

Điều này **không làm cho danh sách liên kết vô dụng**. Nếu đã có tham chiếu tới nút và các liên kết cần chỉnh, thêm/xóa cục bộ có thể `O(1)` mà không cần dịch `O(n)` phần tử như mảng. Khi số phần tử nhỏ, các nút được cấp phát gần nhau, hoặc công việc chủ yếu là chèn/xóa tại vị trí đã biết, danh sách liên kết vẫn có thể hợp lý. Bất biến liên kết `next`/`prev` phải được giữ đúng bất kể lợi ích cache.

### Một ngoại lệ cần nhớ: mảng tham chiếu

Trong nhiều ngôn ngữ cấp cao, phần tử của "mảng" hoặc `list` là **tham chiếu đến đối tượng**, không nhất thiết là toàn bộ bản ghi nằm liên tiếp. Ví dụ, `list` của Python lưu các tham chiếu trong một vùng liên tiếp, trong khi các đối tượng Python nguyên/đối tượng người dùng có thể nằm ở những địa chỉ khác nhau. Vì vậy, không thể khẳng định mảng Python có tính cục bộ giống mảng `int` trong C. Mảng số kiểu xác định, buffer nhị phân hoặc cấu trúc dữ liệu cột có thể mang lại đặc điểm bộ nhớ khác.

## 6. Các cấu trúc dữ liệu được ảnh hưởng như thế nào?

| Cấu trúc | Biểu diễn thường gặp | Ảnh hưởng tới cục bộ và cache | Điều cần cân nhắc |
| --- | --- | --- | --- |
| **Mảng động** | Vùng phần tử liền nhau, có thể dư dung lượng | Duyệt liên tiếp thuận lợi; cấp phát lại phải sao chép | Truy cập theo chỉ số `O(1)`, chèn giữa `O(n)`. |
| **Danh sách liên kết** | Nút có con trỏ/ tham chiếu `next`, có thể có `prev` | Pointer chasing và phân tán nút có thể gây nhiều miss | Chèn/xóa tại vị trí đã biết nhanh, tìm kiếm thường `O(n)`. |
| **Stack / queue** | Mảng động, mảng vòng (*ring buffer*) hoặc nút liên kết | Mảng vòng giữ phần tử gần nhau, có thể duyệt tuần tự theo vòng | Giữ LIFO/FIFO; ring buffer cần xử lý chỉ số quấn vòng. |
| **Bảng băm** | Open addressing (mục trong bảng) hoặc separate chaining (bucket và nút) | Dò tuyến tính trong bảng có thể tận dụng không gian; nút liên kết dễ phân tán | Hệ số tải, va chạm, xóa và tái băm quyết định hiệu năng. |
| **Cây** | Nút có con trỏ hoặc dạng mảng theo thứ tự quy ước | Duyệt từ nút sang nút có thể phân tán; nhóm nhiều khóa trên một trang/nút giúp tận dụng cache | Bất biến thứ tự/cân bằng và kiểu truy vấn là yếu tố chính. |
| **Heap nhị phân** | Mảng lưu theo thứ tự mức | Các phần tử nằm trong một khối; `parent` và `child` tính bằng chỉ số | Xem cực trị `O(1)`, thêm/lấy gốc `O(log n)`. |
| **Đồ thị** | Danh sách kề, mảng kề nén (CSR), ma trận kề | Cách đặt các cạnh và thứ tự duyệt ảnh hưởng locality | `V`, `E`, đồ thị thưa/dày và dạng truy vấn quyết định lựa chọn. |

Các nhận xét là xu hướng, không phải quy luật tuyệt đối. Chẳng hạn, **linear probing** trong open addressing thường có cục bộ tốt khi xem vài ô kề nhau, nhưng nếu bảng quá đầy hoặc khóa phân bố xấu sẽ sinh chuỗi dò dài. Trong **separate chaining**, các nút được cấp phát phân tán có thể đắt hơn, nhưng chi phí và hành vi phụ thuộc kích thước bucket, kiểu lưu chuỗi va chạm và hàm băm.

### Heap: quan hệ logic và vị trí vật lý

Trong heap nhị phân lưu trên mảng, với chỉ số gốc `0`:

```text
          a[0]
        /      \
     a[1]     a[2]
     /  \     /  \
   a[3] a[4] a[5] a[6]

parent(i) = (i - 1) // 2   (với i > 0)
left(i)   = 2*i + 1
right(i)  = 2*i + 2
```

Không cần lưu hai con trỏ con ở mỗi nút; vị trí con được suy ra bằng chỉ số. Điều này giảm chi phí tham chiếu và thuận lợi cho cách bố trí dữ liệu. Tuy nhiên, khi *sift up* hoặc *sift down*, các chỉ số nhảy theo tầng cây nên truy cập không hoàn toàn tuần tự. Heap vẫn phải giữ **bất biến heap**: trong min-heap, khóa ở cha không lớn hơn khóa ở con.

### Cây tìm kiếm: tại sao có B-tree/B+ tree?

Cây nhị phân tìm kiếm liên kết các nút; mỗi bước tìm thường phải đọc một nút rồi mới biết hướng đi tiếp. Với tập khóa lớn, đây có thể là chuỗi truy cập phân tán. Họ cây **B-tree/B+ tree** giữ nhiều khóa và con trong một nút, giúp giảm số tầng và cải thiện số lần truy cập tới khối dữ liệu; đặc biệt hữu ích khi cấu trúc được thiết kế cho trang đĩa hoặc trang bộ nhớ. Hiệu quả thực tế vẫn phụ thuộc kích thước nút, kiểu truy vấn, sự cân bằng và cách bố trí.

Mục tiêu không phải tuyên bố mọi B-tree đều nhanh hơn mọi cây nhị phân, mà là hiểu **số nút đi qua và số khối dữ liệu phải nạp** cũng đáng tính bên cạnh `O(log n)`.

## 7. Biểu diễn đồ thị và tính cục bộ

Xét đồ thị có `V` đỉnh và `E` cạnh:

**Danh sách kề dạng danh sách các danh sách** lưu danh sách hàng xóm cho từng đỉnh. Bộ nhớ thường là `O(V + E)`. Nếu mỗi danh sách hàng xóm nằm liên tiếp, duyệt các cạnh của một đỉnh có thể tận dụng cục bộ không gian; nhưng các danh sách của những đỉnh khác nhau có thể nằm rải rác.

**Ma trận kề** lưu `V × V` ô. Khi kiểm tra cạnh `(u, v)`, có thể truy cập trực tiếp một ô trong `O(1)` (theo mô hình RAM); tuy nhiên, quét hàng xóm một đỉnh cần đọc `O(V)` ô, kể cả phần lớn không có cạnh. Ma trận tốn `O(V²)` bộ nhớ nên đắt với đồ thị thưa.

**CSR — Compressed Sparse Row** lưu các cạnh của các đỉnh thành một mảng liên tiếp cùng với mảng chỉ số ranh giới:

```text
Đồ thị có hướng:
0 → 1, 2
1 → 2
2 → 0
3 → (không có cạnh đi ra)

offsets   = [0, 2, 3, 4, 4]
neighbors = [1, 2, 2, 0]

Hàng xóm của đỉnh v:
neighbors[offsets[v] : offsets[v + 1]]

Ví dụ:
v = 0 → neighbors[0:2] = [1, 2]
v = 2 → neighbors[3:4] = [0]
```

CSR thường cần `O(V + E)` vị trí lưu chỉ số (chưa tính chi tiết kích thước kiểu và các thuộc tính khác), cho phép duyệt hàng xóm **liền mạch trong mảng**. Điểm đánh đổi: thêm/xóa một cạnh bất kỳ có thể phải dịch/thiết kế lại dữ liệu; cấu trúc phù hợp hơn với đồ thị ít thay đổi hoặc các lượt xử lý theo lô. Đây là ví dụ cụ thể cho việc **cùng một quan hệ đồ thị, biểu diễn vật lý khác nhau dẫn đến hành vi cache và chi phí cập nhật khác nhau**.

## 8. Bố trí bản ghi: Array of Structures và Structure of Arrays

Không chỉ lựa chọn giữa mảng và danh sách liên kết, **cách sắp các thuộc tính trong bộ nhớ** cũng quyết định chương trình mang về những byte nào.

Giả sử một ứng dụng lưu hàng nghìn điểm trên mặt phẳng, mỗi điểm có `x`, `y` và nhãn phân loại `type`.

**Array of Structures (AoS):** lưu từng bản ghi với các thuộc tính kề nhau.

```c
struct Point {
    float x;
    float y;
    int type;
};

struct Point points[1000];

/* Truy cập x, y, type của cùng một điểm thường thuận lợi. */
```

**Structure of Arrays (SoA):** gom mỗi loại thuộc tính vào một mảng riêng.

```c
struct PointColumns {
    float x[1000];
    float y[1000];
    int type[1000];
};

struct PointColumns points;

/* Một lượt chỉ cộng x có thể đọc liên tiếp các giá trị x. */
```

Nếu một thuật toán liên tục tính tổng `x` mà không sử dụng `y` hoặc `type`, SoA có thể giảm lượng dữ liệu không cần thiết được mang vào cache và giúp bộ biên dịch vector hóa thuận lợi. Nếu thường thao tác với **toàn bộ thuộc tính của từng điểm**, AoS có thể phù hợp hơn. Cần tính cả padding/căn chỉnh, kích thước bản ghi, độ dài mảng, số lần chuyển đổi dữ liệu và cách các hàm khác sử dụng dữ liệu.

**Ví dụ ra quyết định:** hệ thống đồ họa xử lý hàng triệu điểm qua nhiều lượt tính toán riêng tọa độ có thể cân nhắc SoA; ứng dụng quản lý vài trăm bản ghi cần đọc cùng lúc nhiều trường thường ưu tiên biểu diễn đơn giản và dễ bảo trì. Đo đạc phải dựa vào thao tác thật sự đang chiếm thời gian.

## 9. Khi tối ưu bộ nhớ đệm làm bài toán phức tạp hơn

### Big-O vẫn cần được đánh giá trước

Tính cục bộ không thay thế độ phức tạp tiệm cận. Ví dụ, một thuật toán quét mảng `Θ(n)` có thể chạy nhanh hơn cách lần theo nút trên dữ liệu vừa và nhỏ dù cả hai cùng `Θ(n)`. Nhưng một thuật toán `Θ(n²)` được tối ưu cache thường vẫn tăng chi phí nhanh hơn thuật toán `Θ(n log n)` khi `n` đủ lớn. Không thể suy ra điểm giao chỉ từ Big-O: cần biết kích thước đầu vào, hệ số hằng, khả năng vector hóa và phần cứng.

Ngược lại, cùng `O(1)` theo mô hình RAM, việc lấy `a[i]` ở địa chỉ đã có trong cache có thể rẻ hơn truy cập một ô bảng băm dẫn đến nhiều lần dò và cache miss. **`O(1)` nghĩa là lượng công việc không tăng theo `n` trong mô hình đã nêu, không phải mọi lần gọi đều mất bằng nhau hoặc mất đúng một chu kỳ CPU.**

### Tính đúng đắn và bất biến phải được giữ

Thay cấu trúc lưu trữ không được phá vỡ quy tắc nghiệp vụ:

- Đổi bảng băm từ separate chaining sang open addressing phải giữ khả năng tìm khóa sau va chạm và xóa.
- Đổi graph adjacency list sang CSR phải giữ đúng đỉnh, cạnh và hướng; khi đồ thị thay đổi phải cập nhật chỉ mục ranh giới thích hợp.
- Chuyển heap từ nút liên kết sang mảng phải giữ quan hệ thứ tự cha–con và bất biến ưu tiên.
- Thay AoS bằng SoA phải giữ các trường cùng chỉ số thuộc về **cùng một thực thể** khi thêm, xóa, sắp xếp hay lọc dữ liệu.

Một tối ưu giúp giảm cache miss nhưng làm kết quả sai hoặc gây khó khăn không cần thiết trong cập nhật không phải một thiết kế tốt.

### Một số ảnh hưởng khác cần phân biệt

- **Prefetch:** CPU có thể dự đoán truy cập tuần tự; không phải mọi cache hit đều do dữ liệu vừa được sử dụng trước đó.
- **TLB (*Translation Lookaside Buffer*):** bộ đệm ánh xạ địa chỉ ảo sang địa chỉ vật lý; duyệt dữ liệu trải trên nhiều trang có thể phát sinh thêm chi phí do TLB miss, tách biệt với cache dữ liệu.
- **Băng thông và độ trễ:** duyệt một luồng dữ liệu lớn có thể bị giới hạn bởi lượng byte truyền mỗi giây; lần theo con trỏ tuần tự có thể bị giới hạn bởi thời gian chờ từng địa chỉ kế tiếp.
- **False sharing trong đa luồng:** hai luồng sửa hai biến khác nhau nhưng cùng một cache line có thể gây luân chuyển quyền sở hữu line giữa các lõi. Tách dữ liệu/căn chỉnh phù hợp đôi khi giúp giảm tranh chấp, nhưng có thể tăng bộ nhớ.

Những yếu tố này giải thích vì sao kết quả đo trên máy đa lõi, dữ liệu lớn hay nhiều luồng có thể khác xa cách ước lượng chỉ bằng số phần tử.

## 10. Đo hiệu năng có ý nghĩa

Để đánh giá ảnh hưởng của locality, hãy đo **cùng một phép toán với cùng kết quả và điều kiện đầu vào**, thay đổi một đặc điểm biểu diễn hoặc thứ tự truy cập ở mỗi lượt so sánh.

Một quy trình đáng tin cậy:

1. **Nêu giả thuyết rõ ràng.** Ví dụ: "Duyệt theo hàng trên mảng C row-major nhanh hơn duyệt theo cột khi ma trận lớn".
2. **Ghi kích thước dữ liệu và cách biểu diễn.** Số phần tử, số byte mỗi phần tử, kích thước working set, loại ma trận hoặc bảng băm, mật độ đồ thị.
3. **Bảo đảm kết quả bằng nhau.** Khởi tạo dữ liệu giống nhau, kiểm tra tổng hoặc đầu ra; không để bộ biên dịch xóa một vòng lặp có kết quả không được dùng.
4. **Giữ môi trường đo nhất quán.** Cùng trình biên dịch/cờ tối ưu, CPU, cấu hình luồng; chạy nhiều lần để thấy dao động.
5. **Đo theo nhiều kích thước.** Quan sát sự thay đổi khi working set có thể vừa cache và khi lớn hơn cache; tránh kết luận từ một lần đo.
6. **Báo cả thời gian và tài nguyên.** Thời gian trung vị/phân bố, lượng bộ nhớ, và nếu có công cụ phù hợp thì cache miss/TLB miss/băng thông. Một con số "cache miss" đơn lẻ cần ghi rõ đang đếm ở tầng nào.
7. **Đánh giá toàn bộ workload.** Tính cả tạo dữ liệu, thêm/xóa/cập nhật và chi phí chuyển đổi biểu diễn, không chỉ một lượt đọc có lợi cho phương án mới.

### Những sai lầm thường gặp khi benchmark

| Sai lầm | Vì sao dễ sai? | Cách xử lý |
| --- | --- | --- |
| So sánh thời gian một lần chạy | JIT, khởi động, scheduling, nhiệt độ và xung nhịp có thể gây nhiễu | Lặp lại, ghi điều kiện và thống kê phù hợp. |
| So mảng C `int` với list Python object rồi quy hết chênh lệch cho cache | Chi phí interpreter, kiểu và cấp phát đối tượng cũng khác | So sánh trong cùng môi trường với biểu diễn và thao tác được kiểm soát. |
| Đo hai thuật toán trả kết quả khác nhau | Lượng công việc chưa tương đương | Xác nhận đầu ra và ngữ nghĩa trước khi đo. |
| Dùng tập dữ liệu luôn vừa cache để suy ra khả năng xử lý dữ liệu lớn | Không quan sát được khi cache không chứa đủ working set | Đo nhiều kích thước, kể cả lớn hơn cache. |
| Chỉ đo lượt duyệt sau khi dữ liệu đã được làm nóng | Che đi chi phí của lần dùng đầu tiên và dữ liệu lạnh | Phân biệt rõ mục tiêu đo *warm* hay *cold* cache. |
| Chỉ dựa vào Big-O hoặc chỉ dựa vào mili giây | Một bên bỏ qua phần cứng; bên kia bỏ qua xu hướng tăng trưởng | Kết hợp phân tích tiệm cận và phép đo thực nghiệm. |

## 11. Quy trình áp dụng vào lựa chọn cấu trúc dữ liệu

Khi thiết kế một tính năng mới, dùng checklist này:

| Câu hỏi | Cách trả lời | Ảnh hưởng đến lựa chọn |
| --- | --- | --- |
| Dữ liệu logic là gì? | Xác định thực thể, thuộc tính, quan hệ và bất biến | Quyết định có cần mảng, cây, heap, đồ thị hoặc nhiều cấu trúc phối hợp. |
| Quy mô và working set? | `n`, `V`, `E`, số byte/bản ghi, phần dữ liệu được dùng mỗi lần | Ước lượng bộ nhớ và cơ hội nằm trong cache. |
| Truy cập theo thứ tự nào? | Tuần tự, ngẫu nhiên, theo chỉ số, theo con trỏ, lặp lại cùng vùng | Gợi ý mảng liên tiếp, chỉ mục, bố trí theo cột hoặc cấu trúc nút. |
| Phép toán nào chiếm ưu thế? | Tìm, chèn, xóa, cập nhật, duyệt, min/max, duyệt hàng xóm | Ưu tiên chi phí phép toán thực tế và tần suất. |
| Chấp nhận chi phí thay đổi biểu diễn? | Dữ liệu thay đổi thường xuyên hay chủ yếu chỉ đọc? | CSR thuận lợi cho đọc nhiều, trong khi biểu diễn linh hoạt dễ cập nhật hơn. |
| Đã xác minh hiệu năng chưa? | Kiểm tra đầu ra, Big-O, bộ nhớ, benchmark đủ kích thước | Tránh tối ưu bằng trực giác khi không có lợi ích đo được. |

### Tình huống vận dụng

Một dịch vụ xử lý `100.000` công việc có hai nhu cầu: (1) tra cứu công việc theo ID hàng chục nghìn lần; (2) nhiều lần duyệt toàn bộ ID và trạng thái để lập báo cáo. Có thể dùng **bảng băm** cho tra cứu và một **mảng bản ghi hoặc mảng dữ liệu cột** để duyệt. Hai cấu trúc cho phép ưu tiên hai kiểu truy cập khác nhau, nhưng khi thêm/xóa/đổi trạng thái công việc cần **đồng bộ dữ liệu và chỉ mục**. Việc dùng hai biểu diễn chỉ đáng làm khi lợi ích đọc vượt chi phí RAM, ghi và độ phức tạp bảo trì.

Không nên nói "bảng băm luôn nhanh hơn mảng": quét một mảng có thể tận dụng các line liên tiếp và đạt băng thông tốt, còn truy vấn bảng băm ngẫu nhiên có thể chịu độ trễ cache miss. Hai cấu trúc phục vụ **hợp đồng thao tác khác nhau**: tra cứu theo khóa và duyệt nhiều phần tử.

### Tự kiểm tra hiểu bài

**Câu 1.** Hai chương trình đều duyệt `n` số nguyên, mỗi số đúng một lần. Chương trình A duyệt mảng C tuần tự; B duyệt các nút liên kết cấp phát rời rạc. Vì sao cùng `Θ(n)` nhưng tốc độ có thể khác?  
*Gợi ý:* cache line, cục bộ không gian, prefetch và phụ thuộc con trỏ.

**Câu 2.** Một thuật toán đọc lặp đi lặp lại một vùng dữ liệu nhỏ, trong khi thuật toán khác đọc các địa chỉ rất xa nhau. Dạng cục bộ nào giúp thuật toán thứ nhất?  
*Gợi ý:* xem dữ liệu vừa đọc có được dùng lại trong thời gian ngắn hay không.

**Câu 3.** Với ma trận C `int a[1000][1000]`, vòng lặp nào thường có lợi cho locality: `for (r) for (c) a[r][c]` hay `for (c) for (r) a[r][c]`? Hai vòng lặp có khác Big-O không?  
*Gợi ý:* biểu diễn row-major; cả hai vẫn ghé thăm một triệu phần tử.

**Câu 4.** Một đồ thị thưa có rất nhiều truy vấn duyệt hàng xóm và ít cập nhật cạnh. Vì sao CSR có thể phù hợp? Khi nào danh sách kề động dễ dùng hơn?  
*Gợi ý:* dữ liệu cạnh liền nhau và chi phí chèn/xóa cạnh.

**Câu 5.** Một thiết kế AoS chuyển sang SoA để tăng tốc cộng tổng tọa độ `x`. Điều gì phải đúng nếu sau đó hệ thống xóa phần tử thứ `i`?  
*Gợi ý:* các mảng `x`, `y`, `type` phải tiếp tục ghép đúng thuộc tính của từng thực thể.

**Câu 6.** Một benchmark cho thấy cải thiện `20%` khi chỉ duyệt dữ liệu, nhưng tốc độ cập nhật giảm mạnh. Có nên thay cấu trúc ngay?  
*Gợi ý:* cân nhắc tần suất đọc/ghi thực tế, bộ nhớ bổ sung, bất biến và chi phí đồng bộ.

---

**Ghi nhớ:** **Độ phức tạp** mô tả mức tăng chi phí khi quy mô dữ liệu thay đổi; **tính cục bộ** và **bộ nhớ đệm** giải thích một phần chi phí thực tế của từng lần truy cập. Khi chọn cấu trúc dữ liệu, hãy xác định phép toán, bất biến và cách biểu diễn trước, rồi dùng phân tích bộ nhớ cùng số đo thực nghiệm để kiểm chứng lựa chọn.
