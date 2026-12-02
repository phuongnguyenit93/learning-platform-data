# Ảnh hưởng của bố trí bộ nhớ, tính cục bộ và chi phí quản lý phần tử

Hai cấu trúc dữ liệu cùng lưu một triệu số nguyên và cùng hỗ trợ duyệt tất cả phần tử với độ phức tạp `O(n)`. Nhưng một cấu trúc đặt các giá trị gần nhau trong bộ nhớ; cấu trúc còn lại phân tán thành một triệu đối tượng, mỗi đối tượng có thêm thông tin liên kết. Khi chạy thực tế, thời gian duyệt và lượng RAM có thể khác xa nhau dù **số phần tử và bậc độ phức tạp giống nhau**.

Vì sao? CPU không đọc dữ liệu bằng cách “nhìn” vào ý nghĩa trừu tượng của List, Stack hay Map. Nó đọc từ những địa chỉ bộ nhớ cụ thể, qua hệ phân cấp cache, RAM và những cơ chế quản lý bộ nhớ của phần cứng, hệ điều hành và ngôn ngữ lập trình. **Dữ liệu nằm ở đâu, nằm sát nhau đến mức nào và phải mang thêm bao nhiêu thông tin phụ** đều ảnh hưởng đến hiệu năng.

Trong chương *Cấu trúc dữ liệu* của nền tảng khoa học máy tính, bài này kết nối mô hình dữ liệu với kiến trúc máy tính, phân tích thuật toán, hệ điều hành, mạng và cơ sở dữ liệu. Mục tiêu không phải học thuộc một “bảng tốc độ” cố định, mà biết **giải thích, ước lượng và đo** sự khác nhau giữa các cách bố trí dữ liệu.

## 1. Ba lớp suy luận khi phân tích một cấu trúc dữ liệu

Khi chọn cấu trúc dữ liệu, cần tách ba tầng:

1. **Tầng trừu tượng:** cấu trúc phải biểu diễn gì, hỗ trợ thao tác nào, và hợp đồng hành vi ra sao?
2. **Tầng cài đặt:** dữ liệu được lưu thành mảng liên tiếp, các nút liên kết, bảng băm, cây, trang dữ liệu hay vùng cấp phát riêng?
3. **Tầng máy tính:** bộ xử lý lấy dữ liệu theo cache line, truy cập RAM, dịch địa chỉ qua TLB, dùng bộ cấp phát và các cơ chế đồng bộ như thế nào?

Ví dụ, ADT Queue quy định FIFO (vào trước ra trước), nhưng có thể cài bằng mảng vòng hoặc danh sách liên kết. Cả hai có thể có `enqueue` và `dequeue` `O(1)` theo mô hình thao tác đơn vị, song **lượng byte phụ**, số lần cấp phát và độ cục bộ có thể khác.

### Bốn loại chi phí cần theo dõi

| Chi phí | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thời gian tính toán** | Bao nhiêu phép so sánh, cộng, gán, phép băm? | Duyệt `n` phần tử: `O(n)` |
| **Lưu lượng bộ nhớ** | Cần đọc/ghi bao nhiêu byte, ở tầng nào? | Quét 100 MB dữ liệu liên tiếp |
| **Chi phí truy cập** | Có phải chờ cache miss, RAM hoặc dịch địa chỉ? | Đi theo con trỏ của danh sách liên kết |
| **Chi phí quản lý** | Cần bao nhiêu metadata, dung lượng dự phòng, cấp phát, thu hồi? | Nút mang `next`, object header, bảng con trỏ |

Big O là công cụ quan trọng nhưng **chưa nêu đủ các loại chi phí này**. Hai thuật toán cùng `O(n)` có thể khác nhau vì chi phí mỗi bước rất khác hoặc vì một thuật toán tạo ra nhiều dữ liệu trung gian.

### Một định luật tư duy

> Đừng chỉ đếm số phần tử được xử lý; hãy hỏi mỗi phần tử cần bao nhiêu lần truy cập, phải di chuyển bao nhiêu byte và cần những cấu trúc phụ nào để duy trì.

## 2. Bộ nhớ có cấu trúc phân cấp

Phần cứng hiện đại thường tổ chức nơi lưu dữ liệu thành nhiều tầng với đặc tính khác nhau. Một hình dung đơn giản:

```text
Gần lõi CPU                                    Xa lõi CPU
┌────────────┐  ┌──────────────┐  ┌───────────┐  ┌─────────────┐
│ Thanh ghi  │→ │ Cache L1/L2  │→ │ Cache LLC │→ │     RAM     │
└────────────┘  └──────────────┘  └───────────┘  └─────────────┘
                                                       │
                                                       v
                                            SSD / lưu trữ / mạng
```

Đây là sơ đồ **khái niệm**, không phải cấu hình bắt buộc của mọi CPU: có bộ xử lý dùng nhiều cấp cache, có bộ xử lý có cache chung giữa các lõi, và thứ tự truy cập thực tế phụ thuộc kiến trúc, trạng thái dữ liệu và cơ chế phần cứng.

Thông thường:

- **Thanh ghi** được dùng trực tiếp bởi các phép toán CPU.
- **Cache** giữ các bản sao của vùng dữ liệu gần đây hoặc có khả năng sắp được sử dụng lại.
- **RAM** chứa dữ liệu chính của tiến trình và hệ điều hành.
- **SSD, HDD và lưu trữ từ xa** cần cơ chế I/O khác và có đặc tính độ trễ/băng thông riêng.

Một phép truy cập có thể thấy dữ liệu ngay trong cache (**cache hit**) hoặc phải lấy từ tầng xa hơn (**cache miss**). Cache miss có thể làm tăng độ trễ và lưu lượng; tuy nhiên nhiều miss có thể được xử lý chồng lấp, nên không được nhân máy móc “số miss × một độ trễ cố định” để suy ra thời gian chạy trong mọi trường hợp.

### Cache line: đơn vị di chuyển, không chỉ một biến

Cache phần cứng thường trao đổi dữ liệu theo **cache line** có kích thước nhất định. Nhiều CPU phổ biến dùng cache line 64 byte, nhưng đây **không phải hằng số của mọi kiến trúc**.

Giả sử một dãy có các phần tử 8 byte, được căn chỉnh thuận lợi và lưu liên tiếp:

\[
\frac{64\ \text{byte/cache line}}{8\ \text{byte/phần tử}}
=8\ \text{phần tử/cache line}.
\]

Trong mô hình minh họa, một lần nạp cache line có thể mang theo **tám phần tử liên tiếp**. Nếu vòng lặp sắp đọc các phần tử đó, nhiều lần truy cập sau có thể trúng cache mà không phải lấy một line riêng từ RAM.

Ngược lại, nếu tám phần tử nằm ở tám vị trí cách xa nhau, quá trình có thể phải nạp nhiều line khác nhau — mang theo những byte **không được sử dụng**.

Kết luận “8 phần tử/line” chỉ đúng với giả định 8 byte/phần tử và cách bố trí phù hợp; object header, con trỏ, padding và line alignment có thể thay đổi kết quả thực tế.

## 3. Tính cục bộ không gian và thời gian

**Tính cục bộ (locality)** mô tả cách chương trình thường sử dụng một số vùng dữ liệu gần nhau hoặc lặp lại việc truy cập chúng trong một khoảng thời gian.

### Cục bộ không gian (spatial locality)

Một lần truy cập tới địa chỉ `p` làm các byte gần `p` có khả năng được dùng trong những thao tác tiếp theo. Duyệt một mảng liên tiếp từ đầu đến cuối là ví dụ điển hình.

```text
Mảng liên tiếp, mỗi ô 8 byte:

Địa chỉ tăng dần →
[a0][a1][a2][a3][a4][a5][a6][a7] | [a8][a9]...
└──────── cache line giả định 64 B ───────┘

Duyệt a0, a1, a2, ... có thể tận dụng dữ liệu đã nạp.
```

### Cục bộ thời gian (temporal locality)

Nếu vừa dùng một phần tử, chương trình có thể cần dùng lại nó sớm. Ví dụ, thực hiện nhiều phép tính trên một block ma trận trước khi chuyển sang block tiếp theo có thể giữ dữ liệu trong cache lâu hơn so với đi qua toàn bộ ma trận nhiều lần.

### Cục bộ tốt không có nghĩa mọi truy cập đều “miễn phí”

Một vòng lặp tuyến tính vẫn cần truyền dữ liệu vào cache và thực hiện phép toán. Nếu dữ liệu lớn hơn cache, mỗi dòng cache có thể bị loại rồi nạp lại ở lượt khác. Một bộ nhớ có cục bộ tốt còn có thể gặp **giới hạn băng thông** thay vì giới hạn độ trễ.

Tính cục bộ cần được đánh giá cùng:

- **Working set:** tập dữ liệu được dùng trong một khoảng thời gian.
- **Kích thước cache và mức cache chia sẻ:** working set có thực sự nằm vừa không?
- **Mẫu truy cập:** tuyến tính, có bước nhảy, ngẫu nhiên hay truy cập lặp lại một vùng nhỏ?
- **Mật độ dữ liệu có ích:** mỗi cache line mang bao nhiêu byte chương trình thực sự cần?

### Ví dụ với mẫu truy cập

Giả sử có mảng `A` gồm một triệu số nguyên 8 byte. Hai phép duyệt đều ghé mỗi phần tử đúng một lần:

```python
def sum_in_order(a):
    total = 0
    for value in a:
        total += value
    return total


def sum_in_index_order(a, indices):
    total = 0
    for i in indices:
        total += a[i]
    return total
```

Nếu `indices` là hoán vị ngẫu nhiên của mọi vị trí, cả hai đều cần `n` lần cộng và `O(n)` thời gian trong mô hình RAM đơn giản. Nhưng truy cập ngẫu nhiên có thể khiến cache line được tái sử dụng kém hơn, hardware prefetch khó dự đoán hơn và có nhiều lần chờ bộ nhớ hơn.

**Giới hạn ví dụ:** trong Python, `list` chứa các **tham chiếu tới đối tượng**, không phải một mảng nguyên 8 byte kiểu C. Vì vậy, đoạn mã minh họa **thứ tự truy cập**, chứ không chứng minh chính xác số cache line chứa giá trị Python `int`. Muốn phân tích layout vật lý, phải xem kiểu phần tử và môi trường triển khai.

## 4. Liên tiếp và liên kết: mảng khác danh sách liên kết như thế nào?

Hai cấu trúc cùng biểu diễn một dãy có thứ tự:

**Mảng liên tiếp:**

```text
base ──> [A][B][C][D][E]
          0  1  2  3  4
```

**Danh sách liên kết đơn:**

```text
head ──> [A | next] ──> [B | next] ──> [C | next] ──> ...
           nút 1         nút 2         nút 3
        (có thể ở những vùng nhớ xa nhau)
```

### Đọc phần tử thứ `i`

Với mảng có các phần tử kích thước cố định và địa chỉ liên tiếp:

\[
\operatorname{addr}(A[i])=\operatorname{base}+i\times\operatorname{sizeof}(T).
\]

Tính địa chỉ theo chỉ số có `O(1)` phép toán trong mô hình địa chỉ ngẫu nhiên. Đối với danh sách liên kết đơn không có cấu trúc phụ, muốn tới phần tử thứ `i` phải theo chuỗi `next` qua `i` nút, nên `O(i)`.

### Chèn ở giữa

Mảng liên tiếp thường phải dịch những phần tử sau vị trí chèn để giữ thứ tự, chi phí `O(n)` trong trường hợp xấu.

Danh sách liên kết có thể nối một nút vào giữa bằng vài cập nhật con trỏ `O(1)` **nếu đã có con trỏ hợp lệ tới vị trí chèn**. Nhưng nếu phải tìm vị trí đó theo chỉ số trước, chi phí tìm kiếm vẫn là `O(n)`.

### Duyệt toàn bộ

Cả hai đều có thời gian duyệt `O(n)`, nhưng:

- Mảng có thể tận dụng cục bộ không gian và hardware prefetch.
- Danh sách liên kết phải đi theo địa chỉ `next` của từng nút, thường có **phụ thuộc dữ liệu**: chưa đọc xong nút hiện tại thì chưa biết địa chỉ nút tiếp theo.
- Nút liên kết có thể bị phân tán qua nhiều cache line, tạo thêm lượt nạp dữ liệu không cần cho giá trị.

Không nên khẳng định “danh sách liên kết **luôn** chậm hơn mảng”: nếu dữ liệu nhỏ, cache nóng, hoặc thao tác chủ yếu là nối/xóa khi đã có vị trí, đánh đổi có thể khác. Độ phức tạp, layout vật lý, bộ cấp phát và tải thực tế đều quan trọng.

### Bảng so sánh tổng quan

| Thao tác / thuộc tính | Mảng động | Danh sách liên kết đơn |
| --- | --- | --- |
| Truy cập phần tử theo chỉ số | `O(1)` | `O(n)` |
| Duyệt toàn bộ | `O(n)`, thường có cục bộ tốt ở vùng tham chiếu/giá trị liên tiếp | `O(n)`, có chi phí đi theo con trỏ |
| Thêm cuối | `O(1)` phân bổ nếu mảng động mở rộng theo tỷ lệ | `O(1)` nếu lưu `tail`, ngược lại có thể phải duyệt |
| Xóa đầu | `O(n)` nếu phải dịch các phần tử | `O(1)` nếu có `head` |
| Chèn sau vị trí đã có | `O(n)` trong trường hợp phải dịch | `O(1)` cho thao tác liên kết |
| Bộ nhớ quản lý | Dung lượng dự phòng khi mở rộng | Con trỏ `next` và thường cả overhead nút/cấp phát |
| Cục bộ khi duyệt | Thường thuận lợi | Phụ thuộc cách cấp phát các nút |

Các cận trên giả định thao tác trên phần tử có chi phí phù hợp; với đối tượng có hàm sao chép hoặc hủy tốn kém, chi phí chèn/xóa có thể phụ thuộc thêm vào loại phần tử.

## 5. “Mảng” ở các ngôn ngữ không nhất thiết có cùng layout

Một câu dễ gây hiểu nhầm là: “`list` trong Python giống mảng các số nguyên trong C”. Chúng giống nhau ở việc có chỉ số và thứ tự, nhưng **không giống nhau về kiểu phần tử trong vùng nhớ**.

### Mảng nguyên cố định trong C

```c
#include <stdint.h>

int64_t values[4] = {10, 20, 30, 40};
```

Với các giả định chuẩn của kiểu `int64_t`, bốn giá trị nằm liên tiếp trong mảng, mỗi giá trị có độ rộng 64 bit (8 byte). Phần **dữ liệu phần tử** của mảng này có kích thước 32 byte, chưa tính mọi ngữ cảnh khác như stack frame hoặc metadata của bộ cấp phát nếu có.

### Python `list` chứa tham chiếu

```python
values = [10, 20, 30, 40]
```

Trong một cài đặt Python phổ biến như CPython, `list` lưu **một mảng tham chiếu tới các đối tượng Python**. Các đối tượng `int` thường có header và phần giá trị riêng; chúng không được bảo đảm nằm sát nhau trong RAM.

```text
Python list:  [ref] [ref] [ref] [ref]
                |     |     |     |
                v     v     v     v
             int10  int20  int30  int40
             (các đối tượng, có thể ở những địa chỉ riêng)
```

Các đối tượng số nguyên nhỏ trong CPython còn có thể được **dùng chung/cached**; vì vậy tính “mỗi phần tử một object mới” không đúng tuyệt đối trong mọi trường hợp. Cách tính bộ nhớ phải tránh **đếm trùng đối tượng chia sẻ** và phải gắn với phiên bản triển khai.

### Dãy số đồng nhất kiểu

Nếu ứng dụng cần lưu nhiều số 32 hoặc 64 bit và tính toán vector, những định dạng dày đặc như `array.array`, bộ đệm nhị phân, mảng của NumPy hoặc kiểu mảng của ngôn ngữ biên dịch có thể giảm overhead trên mỗi phần tử. Ví dụ:

```python
from array import array

values = array("q", [10, 20, 30, 40])
print(values[2])  # 30
```

`array("q")` dùng kiểu signed long long theo quy ước của module `array`. Độ rộng cụ thể phải được kiểm tra bằng `values.itemsize` trên nền tảng sử dụng; không nên mặc định mọi mã kiểu và mọi kiến trúc có cùng kích thước. Với nền tảng mà `"q"` rộng 8 byte, phần payload của bốn phần tử là 32 byte, bên ngoài còn overhead của container.

**Bài học:** cùng một ADT dãy có chỉ số nhưng **biểu diễn phần tử, kích thước, cách lưu tham chiếu và chi phí cấp phát** khác nhau giữa ngôn ngữ và thư viện. Muốn đo RAM hoặc cache traffic, phải biết kiểu dữ liệu cụ thể, không suy từ ký hiệu `O(n)`.

## 6. Chi phí quản lý phần tử: payload chỉ là một phần

**Payload** là dữ liệu nghiệp vụ thật cần lưu: số nguyên, tọa độ, khóa, giá trị hoặc nội dung chuỗi. Nhưng một phần tử trong cấu trúc dữ liệu có thể còn mang thêm:

- **Con trỏ/tham chiếu** tới phần tử kế tiếp, phần tử trước hoặc các nút con.
- **Object header** chứa thông tin kiểu hoặc quản lý đối tượng, tùy runtime.
- **Metadata của bộ cấp phát** và cơ chế quản lý vùng nhớ.
- **Padding và alignment** do yêu cầu căn chỉnh trường dữ liệu.
- **Dung lượng dự phòng** của mảng động, bảng băm, vector, heap.
- **Thông tin trạng thái** như độ dài, capacity, cờ, hash đã lưu hoặc số tham chiếu.

Một mô hình ước lượng khái niệm:

\[
M_{\mathrm{total}} \approx
M_{\mathrm{payload}}+
M_{\mathrm{links}}+
M_{\mathrm{headers}}+
M_{\mathrm{padding}}+
M_{\mathrm{unused\ capacity}}+
M_{\mathrm{allocator}}.
\]

Những thành phần có thể **chồng lấp trong cách hệ thống cấp phát**; đây là mô hình phân loại chi phí, không phải lời hứa mọi runtime đều báo cáo chính xác những khoản đó thành các cột riêng.

### Ví dụ: một triệu số nguyên trong hai bố trí

Giả sử một hệ thống 64 bit với:

- mỗi số nguyên có payload đúng 8 byte;
- mỗi con trỏ `next` rộng 8 byte;
- mọi phần tử nằm trong cùng một vùng có thể lưu liên tiếp nếu chọn mảng;
- chưa tính header, alignment, allocator và dung lượng dự phòng.

**Mảng giá trị liên tiếp** có payload tối thiểu:

\[
1\,000\,000\times8=8\,000\,000\ \text{byte}
\approx8\ \text{MB thập phân}.
\]

**Danh sách liên kết đơn**, nếu mỗi nút giữ đúng 8 byte giá trị và một con trỏ 8 byte, đã cần phần giá trị + liên kết tối thiểu:

\[
1\,000\,000\times(8+8)
=16\,000\,000\ \text{byte}.
\]

Như vậy ngay trong mô hình rất đơn giản, lưu một triệu nút cần **gấp đôi số byte thành phần** trước khi cộng metadata, padding và bộ cấp phát. Trong chương trình thật, tỷ lệ có thể khác đáng kể; không được lấy 16 MB như số RAM đo được chính xác của mọi danh sách liên kết.

### Metadata trên mỗi phần tử có thể áp đảo payload nhỏ

Giả sử một bản ghi nghiệp vụ chỉ có 1 byte trạng thái nhưng mỗi bản ghi cần một con trỏ 8 byte, một header 16 byte và 7 byte padding trong một mô hình cấp phát giả định. Tổng thành phần theo mô hình là 32 byte để lưu **1 byte hữu ích**.

Tỷ lệ dữ liệu hữu ích:

\[
\frac{1}{32}=3{,}125\%.
\]

Các số 16 và 7 ở đây **chỉ là giả định minh họa**, không phải thông số mọi runtime. Ý nghĩa: nếu payload rất nhỏ, **chi phí cố định trên mỗi object** có thể lớn hơn nhiều lần payload và làm RAM, cache cùng GC/allocator chịu tải.

Trong bài toán lưu cờ Boolean cho hàng triệu phần tử, có thể cân nhắc bitmap lưu 1 bit/phần tử thay vì một object hoặc một byte cho mỗi cờ, nếu hợp đồng thao tác và chi phí truy cập cho phép.

## 7. Alignment và padding: thêm byte để phần cứng truy cập phù hợp

**Alignment (căn chỉnh)** là yêu cầu một số kiểu dữ liệu được đặt tại địa chỉ chia hết cho mức căn chỉnh tương ứng. **Padding** là những byte đệm được thêm giữa các trường hoặc cuối cấu trúc để đáp ứng yêu cầu bố trí.

Xét mã C:

```c
#include <stdint.h>

struct Record {
    char active;
    int32_t count;
};
```

Nếu `char` rộng 1 byte, `int32_t` rộng 4 byte và yêu cầu căn chỉnh của `int32_t` là 4, một layout phổ biến:

```text
Offset byte:   0       1  2  3       4  5  6  7
             [active][ padding ]   [   count  ]

sizeof(Record) có thể là 8 byte trên ABI điển hình.
```

Không được tính `sizeof(struct Record) = 1+4 = 5` rồi giả định đúng trên mọi nền tảng. Cần xem **ABI, `sizeof`, `alignof`/`_Alignof` và chính sách compiler**. Padding có thể khác ở các kiến trúc hoặc cách đóng gói cấu trúc khác nhau.

### Đổi thứ tự trường có ích không?

Nếu một `struct` có trường 1, 8, 1 và 4 byte, sắp trường theo một số thứ tự có thể tạo nhiều khoảng padding. Việc nhóm các trường có alignment tương đồng đôi khi giúp giảm `sizeof` mà **không thay đổi nội dung dữ liệu**.

Tuy nhiên:

- Đổi thứ tự trường có thể **phá ABI** nếu cấu trúc được truyền qua ranh giới thư viện nhị phân.
- Layout truyền qua mạng/ghi vào tệp không nên dựa vào padding ngầm định của C.
- Tối ưu tiết kiệm byte phải cân bằng với tính tương thích, khả năng đọc hiểu và mẫu truy cập.

Đối với chương trình có dữ liệu nhị phân giao tiếp giữa nhiều nền tảng, nên dùng **định dạng tuần tự hóa rõ ràng** với thứ tự byte, kích thước trường và phiên bản schema đã xác định, thay vì ghi thẳng bộ nhớ của `struct` rồi giả định mọi nơi giải mã giống nhau.

### Căn chỉnh quá mạnh cũng có đánh đổi

Đặt mỗi phần tử ở một cache line riêng có thể tránh một số hiện tượng tranh chấp giữa luồng, nhưng làm tăng dung lượng và giảm số phần tử hữu ích trên một line. Căn chỉnh không phải “càng nhiều càng tốt”; phải gắn với mẫu truy cập.

## 8. Cấp phát động, phân mảnh và quản lý vòng đời

Trong chương trình quản lý dữ liệu, một cách cài đặt có thể tạo **một vùng nhớ lớn**, trong khi cách khác gọi bộ cấp phát cho **từng nút**.

### Một lần cấp phát lớn và nhiều lần cấp phát nhỏ

Ví dụ cần tạo `n` điểm dữ liệu:

- **Mảng liên tiếp:** có thể cấp phát một vùng đủ chứa `n` giá trị, hoặc một số vùng lớn khi container phát triển.
- **Danh sách liên kết:** thường cần `n` nút; mỗi nút có thể là một lần cấp phát độc lập, trừ khi dùng pool hoặc arena.

Nhiều lần cấp phát nhỏ có thể tạo thêm:

1. Chi phí gọi allocator và cập nhật metadata.
2. Khả năng **phân mảnh bộ nhớ**.
3. Chi phí thu hồi hoặc dọn dẹp về sau.
4. Mẫu địa chỉ phân tán làm giảm cục bộ.

**Phân mảnh trong (internal fragmentation)** xảy ra khi vùng được cấp phát hoặc căn chỉnh lớn hơn payload sử dụng. **Phân mảnh ngoài (external fragmentation)** mô tả các khoảng trống tách rời làm việc tìm vùng liên tục lớn khó hơn trong một mô hình cấp phát.

Không phải mọi allocator đều xử lý giống nhau: runtime có thể dùng slab, size class, arena, pool hoặc cấp phát theo vùng. Một danh sách liên kết tạo trong một arena liên tiếp có thể có cục bộ **tốt hơn đáng kể** so với danh sách tạo từng nút ở các thời điểm rải rác.

### Pool và arena

**Object pool** giữ các ô có thể tái sử dụng cho cùng loại nút. **Arena allocator** thường cấp phát các đối tượng theo vùng và giải phóng cả vùng khi hết vòng đời.

Ví dụ, một parser tạo hàng trăm nghìn nút trung gian rồi bỏ tất cả sau khi hoàn tất một tài liệu. Arena có thể:

- giảm overhead cấp phát từng nút;
- làm các nút gần nhau trong bộ nhớ hơn;
- giải phóng toàn bộ ở cuối xử lý.

Nhưng nó cũng có thể giữ RAM lâu hơn, khó giải phóng một nút riêng lẻ và đòi hỏi kiểm soát **quyền sở hữu/vòng đời** chặt chẽ. Không nên áp dụng pool/arena cho mọi bài toán chỉ vì nó có vẻ “tối ưu bộ nhớ”.

### Quản lý bộ nhớ tự động cũng có chi phí

Ở runtime có garbage collector hoặc reference counting, các đối tượng có thể mang thêm metadata, chi phí cập nhật tham chiếu, truy vết hoặc dọn dẹp:

- **Garbage collector** có thể cần quét hoặc ghi nhận những tham chiếu giữa các đối tượng, dùng thêm CPU và đôi khi có độ trễ tạm dừng tùy bộ thu gom.
- **Reference counting** tăng/giảm bộ đếm khi tham chiếu thay đổi; vòng tham chiếu có thể cần cơ chế xử lý riêng.
- **Bộ thu gom di chuyển đối tượng (moving GC)** đôi khi giúp giảm phân mảnh, nhưng làm thay đổi địa chỉ thực của object và có chi phí di chuyển.

Cấu trúc có nhiều object riêng lẻ có thể tạo nhiều việc hơn cho hệ thống quản lý bộ nhớ so với một mảng payload dày đặc. Tuy nhiên, con số phụ thuộc rất mạnh vào runtime và môi trường đo.

## 9. Mảng động và chi phí dung lượng dự phòng

Mảng động như `vector` trong C++ hay `list` trong Python thường phân biệt:

- **`size`:** số phần tử đang có.
- **`capacity`:** số phần tử có thể chứa trong vùng hiện tại trước khi phải cấp vùng lớn hơn.

Một mảng động tăng capacity theo chính sách nào đó để tránh phải cấp phát lại sau **mỗi** lần thêm.

```text
size = 5, capacity = 8

[A][B][C][D][E][ ][ ][ ]
             ^         ^
       phần tử dùng    chỗ dự phòng
```

Khi chỗ dự phòng hết, container có thể cấp vùng lớn hơn, chép hoặc di chuyển các phần tử rồi giải phóng vùng cũ. Lúc đó một lần thêm có thể tốn `O(n)`; nhưng nếu capacity tăng theo tỷ lệ lớn hơn 1, **nhiều lần thêm liên tiếp** có chi phí tổng `O(n)` theo các giả định tiêu chuẩn, tức `O(1)` **phân bổ (amortized)** cho mỗi lần thêm.

### Minh họa tăng gấp đôi

Giả sử capacity tăng lần lượt `1, 2, 4, 8, 16,\ldots`. Khi thêm `n` phần tử:

- tổng số phần tử được **chuyển do các lần mở rộng** bị chặn bởi cấp số nhân:

\[
1+2+4+\cdots < 2n;
\]

- cộng `n` lần ghi phần tử mới, tổng chi phí thao tác cấp cao `O(n)`.

Đây là phân tích cho mô hình **tăng gấp đôi**, không khẳng định CPython hoặc mọi thư viện dùng đúng hệ số 2 ở mọi phiên bản. Chính sách mở rộng thường là chi tiết cài đặt.

### Vì sao mảng động đôi khi cần RAM đỉnh cao?

Ở thời điểm mở rộng, container có thể phải giữ **cả vùng cũ và vùng mới** trong lúc chuyển dữ liệu, làm tăng nhu cầu bộ nhớ đỉnh. Tùy allocator, có trường hợp vùng được mở rộng tại chỗ.

Nếu đã biết gần đúng số phần tử đầu ra, một ngôn ngữ hỗ trợ `reserve` có thể cấp trước capacity phù hợp để giảm số lần mở rộng. Nhưng cấp quá dư lại gây **lãng phí bộ nhớ**. Cần phân biệt **`reserve` thay đổi capacity** với **`resize` thay đổi số phần tử đang tồn tại** trong những API có hai thao tác này.

### Gắn độ phức tạp với cấu trúc cụ thể

Nếu một thuật toán tạo danh sách kết quả bằng cách `append` `n` lần, thường có `O(n)` thời gian phân bổ. Nếu nó liên tục tạo **bản sao mới của toàn bộ danh sách** rồi nối một phần tử, tổng số phần tử được sao chép có thể là:

\[
1+2+\cdots+n=\Theta(n^2).
\]

Vì vậy, khác biệt giữa **mở rộng một container có capacity** và **tạo container mới mỗi lượt** rất quan trọng, dù cả hai đều có vẻ chỉ là “thêm một phần tử”.

## 10. Array of Structures và Structure of Arrays

Khi mỗi phần tử có nhiều trường, ta không chỉ lựa chọn **mảng hay danh sách liên kết**, mà còn lựa chọn **cách sắp xếp các trường trong nhiều bản ghi**.

Giả sử một hệ thống mô phỏng lưu `n` hạt; mỗi hạt có tọa độ `x, y, z` và mã định danh `id`.

### Array of Structures (AoS): mảng các bản ghi

```c
#include <stdint.h>

struct Particle {
    double x;
    double y;
    double z;
    uint32_t id;
};

/* Biểu diễn dạng AoS: */
struct Particle particles[1000];
```

Layout khái niệm:

```text
Particle 0         Particle 1         Particle 2
[x y z id padding] [x y z id padding] [x y z id padding] ...
```

Các trường của cùng một hạt nằm gần nhau. Nếu thuật toán xử lý **đồng thời nhiều thuộc tính của một hạt**, việc truy cập AoS có thể thuận tiện và có tính cục bộ tốt.

Với một ABI phổ biến nơi `double` có alignment 8 byte và `uint32_t` rộng 4 byte, `struct Particle` có thể chiếm **32 byte**, gồm 24 byte của ba tọa độ, 4 byte ID và 4 byte padding. **Kích thước thực tế phải kiểm tra bằng `sizeof`**, không coi 32 là hằng số phổ quát.

### Structure of Arrays (SoA): mảng riêng cho từng trường

```c
struct Particles {
    double *x;
    double *y;
    double *z;
    uint32_t *id;
    /* length, capacity và quyền sở hữu các vùng cấp phát cần quản lý riêng */
};
```

Layout khái niệm:

```text
x:  [x0][x1][x2][x3] ...
y:  [y0][y1][y2][y3] ...
z:  [z0][z1][z2][z3] ...
id: [id0][id1][id2][id3] ...
```

Nếu một phép tính chỉ cần tất cả tọa độ `x`, SoA cho phép duyệt một dãy `x` dày đặc mà không nạp `y`, `z` và `id` của mọi bản ghi chỉ để bỏ qua chúng.

### Ví dụ ước lượng lưu lượng

Giả định `n=1\,000\,000`, trường `x` rộng 8 byte, mỗi `Particle` theo AoS chiếm 32 byte và dữ liệu lớn hơn cache:

- Duyệt `x` ở SoA: vùng `x` cần đọc khoảng `8\,000\,000` byte payload.
- Duyệt `x` trong AoS: các cache line chứa `x` còn mang theo những trường khác; nếu mỗi bản ghi thật sự phải được đọc qua các line tương ứng, tổng lượng dữ liệu cần nạp từ vùng bản ghi có thể gần `32\,000\,000` byte.

Tỷ lệ lý tưởng hóa là **4:1** về lượng byte mang theo ở vùng dữ liệu chính. **Không được kết luận SoA luôn chạy nhanh hơn đúng bốn lần**: thời gian còn phụ thuộc cache hit, prefetch, SIMD, chi phí tạo mảng, băng thông, phép tính và khả năng tái sử dụng các trường còn lại.

### Đổi lại, SoA cần quản lý tính nhất quán

Với AoS, một hạt được biểu diễn thành một bản ghi. Với SoA, phần tử `x[i]`, `y[i]`, `z[i]` và `id[i]` **phải luôn thuộc cùng hạt**. Nếu xóa một hạt ở vị trí `i`, phải cập nhật mọi mảng một cách nhất quán.

Nếu có nhiều trường kích thước khác nhau, một số thuật toán có thể đạt hiệu năng tốt nhất với **Array of Small Structures** hoặc bố trí **AoSoA** (các block AoS nhỏ được nhóm trong mảng) để cân bằng xử lý từng bản ghi và vector hóa. Không có một layout tốt nhất cho mọi kiểu truy cập.

### Cách chọn theo workload

| Mẫu thao tác chủ yếu | Layout thường đáng cân nhắc |
| --- | --- |
| Xử lý đủ `x, y, z, id` cho từng hạt | AoS |
| Tính min/max/average cho toàn bộ `x` | SoA |
| Tính toán vector song song trên từng thuộc tính | SoA hoặc bố trí theo block |
| Thêm/xóa thường xuyên theo từng hạt | AoS có thể đơn giản hơn về quản lý |
| Xử lý nhiều thuộc tính theo từng block nhỏ | AoSoA hoặc bố trí block |

**Tối ưu layout dựa trên mẫu truy cập thực tế** là một ví dụ của thiết kế hướng dữ liệu (*data-oriented design*): không chỉ mô hình hóa “một hạt là một đối tượng”, mà còn hỏi thuật toán thường cần **những trường nào, cùng lúc hay riêng lẻ**.

## 11. Duyệt ma trận: cùng `O(RC)`, khác cách lấy dữ liệu

Trong C, một mảng hai chiều khai báo kiểu `double a[R][C]` thường được bố trí **row-major**: các phần tử cùng hàng nằm liên tiếp.

Địa chỉ logic của `a[i][j]` tính từ đầu dữ liệu có vị trí tuyến tính:

\[
\operatorname{index}(i,j)=i\cdot C+j.
\]

Vì thế, với `0\le i<R` và `0\le j<C`, duyệt **hàng trước, cột sau** đọc các phần tử theo thứ tự liên tiếp.

### Hai thứ tự vòng lặp

```c
/* a là một mảng R x C hợp lệ, tổng biến sum đã được khởi tạo. */
for (size_t i = 0; i < R; ++i) {
    for (size_t j = 0; j < C; ++j) {
        sum += a[i][j];
    }
}
```

So với:

```c
for (size_t j = 0; j < C; ++j) {
    for (size_t i = 0; i < R; ++i) {
        sum += a[i][j];
    }
}
```

Cả hai đều thực hiện `R\times C` phép cộng, nên là `O(RC)` trong mô hình thao tác đơn vị. Nhưng:

- Vòng **hàng–cột** truy cập các ô liên tiếp theo row-major.
- Vòng **cột–hàng** có bước nhảy trong bộ nhớ khoảng `C` phần tử giữa hai lần đọc liên tiếp ở vòng trong.

Với ma trận đủ lớn và `C` lớn, cách thứ hai có thể tận dụng cache line kém hơn, gây thêm cache/TLB miss và khó đạt băng thông tốt.

**Chú ý:** trong thư viện dùng **column-major** như một số cấu hình và ngôn ngữ tính toán, thứ tự thuận lợi có thể **đảo lại**. Với `list` chứa các `list` con của Python, các hàng là đối tượng riêng, nên không thể áp nguyên xi layout C row-major mà không xét cài đặt cụ thể.

### Blocking/tiling: làm việc theo khối vừa cache

Thay vì quét một chiều của ma trận quá lớn rồi cần dùng lại dữ liệu ở nơi xa, một thuật toán có thể chia ma trận thành **các ô khối (tile)**.

```text
Ma trận lớn:

[ A A | B B | C C ]
[ A A | B B | C C ]
-------------------
[ D D | E E | F F ]
[ D D | E E | F F ]

Xử lý đủ một khối A trước khi chuyển sang B hoặc D,
nếu thuật toán tái sử dụng những giá trị trong từng khối.
```

Ví dụ nhân ma trận, chuyển vị hoặc tính toán stencil có thể hưởng lợi từ việc xử lý tile phù hợp cache. **Không phải mọi phép duyệt một lượt đều được tăng tốc nhờ tiling**: nếu chỉ đọc mỗi phần tử đúng một lần và không tái sử dụng, chia block có thể chỉ tạo thêm điều khiển vòng lặp.

### Thứ tự phép cộng số thực cũng có thể thay đổi kết quả

Với `double`, cộng các phần tử theo thứ tự khác nhau có thể cho kết quả lệch ở các bit cuối, vì phép cộng dấu phẩy động **không bảo đảm tính kết hợp chính xác**.

Do đó, khi đổi thứ tự vòng lặp để cải thiện locality, cần xem:

1. Kết quả chỉ yêu cầu gần đúng theo dung sai hay phải tái lập từng bit?
2. Có giá trị NaN/vô cực hoặc tràn số không?
3. Có phép cập nhật/tác dụng phụ khác khiến thứ tự trở thành một phần hợp đồng không?

Tối ưu truy cập bộ nhớ không được âm thầm phá điều kiện đúng của thuật toán.

## 12. Bộ nhớ ảo, trang nhớ và TLB

Chương trình thường truy cập **địa chỉ ảo**; bộ xử lý và hệ điều hành phối hợp ánh xạ chúng thành địa chỉ vật lý, với những cấu trúc như **bảng trang (page table)**.

**TLB (Translation Lookaside Buffer)** là cache cho thông tin dịch địa chỉ, giúp tránh phải tra bảng trang đầy đủ ở mỗi lần truy cập.

```text
CPU cần địa chỉ ảo
          |
          v
    Tra cứu TLB
       /     \
      /       \
   TLB hit   TLB miss
      |         |
      |      Dịch qua cấu trúc bảng trang
      |         |
      +----+----+
           |
      Địa chỉ vật lý
           |
        Cache / RAM
```

Nhiều môi trường có kích thước trang cơ bản **4 KiB**, nhưng kiến trúc và hệ điều hành cũng có các kích thước khác hoặc **huge pages**. Không được coi 4 KiB là chuẩn duy nhất.

### Vì sao mẫu truy cập ảnh hưởng TLB?

Nếu dữ liệu nằm trên 10.000 trang khác nhau và thuật toán nhảy liên tục giữa các trang, số mục dịch địa chỉ đang cần có thể vượt khả năng giữ của TLB. Khi đó phát sinh nhiều **TLB miss**, bổ sung việc dịch địa chỉ và tăng độ trễ.

Quét một vùng liên tiếp thường sử dụng nhiều phần tử trong cùng trang trước khi sang trang tiếp theo, thuận lợi cho việc sử dụng TLB.

### Ví dụ stride theo trang

Giả định trang 4.096 byte và phần tử 8 byte:

\[
\frac{4096}{8}=512\ \text{phần tử/trang}.
\]

Nếu chương trình đọc `a[0],a[512],a[1024],\ldots` trong một mảng số 8 byte liên tiếp, nó đang có **bước nhảy cỡ một trang** mỗi lần. So với đọc `a[0],a[1],a[2],\ldots`, nó thường sử dụng ít byte hữu ích hơn từ mỗi trang và có thể tăng áp lực TLB.

Sự khác biệt phụ thuộc cache, prefetch, số trang, số lượt quét và đặc tính TLB; không thể suy tốc độ chỉ từ con số stride.

### TLB miss không đồng nghĩa page fault

- **TLB miss:** CPU không tìm được bản dịch địa chỉ trong TLB; thông tin ánh xạ có thể vẫn tồn tại trong bảng trang và truy cập có thể tiếp tục sau khi dịch địa chỉ.
- **Page fault:** xảy ra khi phần cứng/hệ điều hành cần xử lý một điều kiện liên quan trang, có thể do trang chưa được ánh xạ tới vùng nhớ cần thiết, quyền truy cập hoặc các lý do khác. **Không phải mọi page fault đều đọc dữ liệu từ ổ đĩa**.

Để phân tích hiệu năng, cần phân biệt cache miss, TLB miss, minor/major page fault và I/O vật lý; chúng là các lớp sự kiện khác nhau.

## 13. Bảng băm: chi phí của các ô trống và dữ liệu quản lý

Một **hash table** có thể thực hiện tra cứu khóa theo kỳ vọng `O(1)` dưới các giả định về hàm băm, hệ số tải và chiến lược xử lý va chạm. Nhưng những bảo đảm thời gian thường đổi lấy **dung lượng bảng và metadata**.

### Hệ số tải

Gọi:

- `n` là số phần tử đang lưu;
- `m` là số ô/bucket được sử dụng trong một mô hình bảng băm;
- `\alpha=n/m` là **hệ số tải**.

Ví dụ, nếu bảng địa chỉ mở lưu `700\,000` phần tử trong `1\,000\,000` ô:

\[
\alpha=0{,}7.
\]

Khi đó 30% **số ô** chưa chứa phần tử theo ví dụ, chưa xét các cờ trạng thái, phần tử đã bị xóa (tombstone) và bố trí bảng. Điều này **không có nghĩa đúng 30% tổng RAM** bị bỏ trống: mỗi ô còn có thể có kích thước khác nhau, và cấu trúc dùng thêm metadata.

### Open addressing và separate chaining

**Địa chỉ mở (open addressing):**

- Phần tử thường nằm trong vùng bảng ô tương đối liên tiếp.
- Có thể có tính cục bộ tốt khi chuỗi thăm dò đi qua những ô gần nhau.
- Cần xử lý ô trống, ô đã xóa và quy tắc thăm dò.
- Khi tải tăng, độ dài thăm dò có thể tăng rất nhanh; bảng cần chính sách mở rộng/rehash.

**Liên kết theo bucket (separate chaining):**

- Mỗi bucket trỏ tới danh sách/nút hoặc một cấu trúc lưu các phần tử có cùng bucket.
- Có overhead cho liên kết và cấp phát từng nút tùy cài đặt.
- Truy cập trong bucket có thể phải **đi theo con trỏ**, làm giảm locality.

### Khi nào một cấu trúc ít phần tử nhưng nhiều bucket lại tốn RAM?

Nếu bảng có hàng triệu bucket nhưng chỉ vài nghìn phần tử, việc giữ một mảng bucket lớn có thể chiếm nhiều bộ nhớ hơn payload. Một map dạng cây hoặc danh sách đã sắp có thể phù hợp hơn trong một số trường hợp rất thưa, tùy yêu cầu truy cập.

Ngược lại, ép bảng băm có quá ít bucket để tiết kiệm RAM có thể dẫn đến **va chạm hoặc thăm dò nhiều**, khiến CPU và truy cập cache tăng. Đây là một **đánh đổi bộ nhớ–thời gian**.

### Tính đúng của bảng băm còn phụ thuộc khóa

Nếu hai khóa được xem là bằng nhau thì hàm băm của chúng phải **tương thích** với quan hệ bằng nhau. Khi khóa thay đổi theo cách làm mã băm đổi sau khi đưa vào bảng, chương trình có thể không tìm lại được mục đúng.

Tối ưu locality không cứu được một cấu trúc vi phạm hợp đồng về **bằng nhau, xử lý va chạm hoặc trạng thái sau thao tác xóa**. Phân tích đúng phải bao gồm cả **ngữ nghĩa ADT** và **chi phí cài đặt**.

## 14. Cây và cấu trúc theo trang: giảm số tầng và tăng mật độ dữ liệu

Cây tìm kiếm nhị phân cân bằng thường có chiều cao `O(\log n)`. Nhưng mỗi nút có thể mang nhiều thông tin ngoài khóa và giá trị:

```text
Nút cây nhị phân khái niệm:

[key | value | left | right | parent? | balance/color?]
```

Nếu mỗi nút được cấp phát riêng, tìm kiếm phải đi từ nút này sang nút khác bằng con trỏ. Dù chỉ có `O(\log n)` bước, nhiều bước có thể chịu **cache miss** và chi phí dịch địa chỉ nếu các nút phân tán.

### B-tree/B+tree: nhiều khóa trong một nút/trang

Cây nhiều nhánh như **B-tree/B+tree** được thiết kế để giữ nhiều khóa hoặc phần tử trong một nút. Trong một hệ thống lưu trữ, một nút có thể tương ứng với một trang dữ liệu, giúp tận dụng việc đọc theo khối.

Ví dụ minh họa:

```text
       [k10 | k20 | k30]       <- nhiều khóa trong một nút
        /     |     |   \
     [..]   [..]   [..]  [..]
```

Một nút chứa nhiều khóa thường có **fan-out** lớn hơn cây nhị phân. Vì vậy chiều cao có thể thấp hơn đáng kể khi `n` lớn, làm giảm số nút/trang phải đi qua.

Trong mô hình I/O khối, một truy vấn tìm kiếm có thể cần số lần đọc trang gần `O(\log_B n)` với các giả định phù hợp về số khóa/nút, kích thước trang và trạng thái cache. Nhưng biểu thức này **không trực tiếp bằng số cache miss CPU**: B-tree còn có chi phí tìm trong từng nút, khóa biến độ dài, cập nhật và chia/tách trang.

### Cây theo nút nhỏ hay cây theo khối?

| Bố trí | Ưu thế có thể có | Chi phí/giới hạn |
| --- | --- | --- |
| Cây nhị phân, nút riêng | Dễ thêm/xóa theo cấu trúc cân bằng, xử lý khóa linh hoạt | Nhiều pointer, metadata, cache miss |
| Cây nhiều nhánh, nút dày | Fan-out lớn, tận dụng cache line/trang lưu trữ | Tìm trong nút, tách/ghép nút, dung lượng trống |
| Mảng đã sắp | Quét và tìm nhị phân tốt, lưu dày đặc | Chèn/xóa giữa mảng thường phải dịch nhiều phần tử |

Nếu hệ thống **đọc nhiều, sửa ít**, một mảng đã sắp hoặc cấu trúc đóng gói chặt có thể tốt. Nếu **chèn/xóa liên tục** và cần giữ thứ tự theo khóa, cây có thể phù hợp hơn. Nếu dữ liệu nằm trên ổ đĩa, đơn vị trang và hiệu năng I/O có thể quan trọng hơn vài phép so sánh CPU.

## 15. Nhiều luồng và false sharing

Tính cục bộ có thể tốt cho một luồng nhưng gây vấn đề khi **nhiều lõi CPU cùng ghi vào các biến nằm trên một cache line**.

Giả sử hai bộ đếm `A` và `B` thuộc về hai luồng khác nhau; chúng là các biến logic độc lập. Nếu chúng nằm trên cùng một cache line, khi lõi thứ nhất cập nhật `A` và lõi thứ hai cập nhật `B`, giao thức nhất quán cache có thể liên tục chuyển quyền sở hữu line giữa các lõi.

Hiện tượng này gọi là **false sharing**: các luồng không chia sẻ cùng một **biến logic**, nhưng các biến được bố trí trên cùng đơn vị cache coherence.

```text
Cache line giả định 64 byte:

┌──────────┬──────────┬────────────────────────┐
│ counterA │ counterB │ các byte khác          │
└──────────┴──────────┴────────────────────────┘
   Lõi 1      Lõi 2

Hai lõi cập nhật hai biến khác nhau,
nhưng cache coherence làm cả line bị tranh chấp.
```

### Vì sao điều này quan trọng?

Một thuật toán có thể chia công việc rất đều trên 8 luồng, mỗi luồng `O(n/8)` thao tác, nhưng hiệu năng tăng kém vì các luồng liên tục ghi các vùng nhớ sát nhau.

Những hướng xử lý:

- Để mỗi luồng **tích lũy cục bộ** rồi gộp kết quả theo bước đồng bộ được kiểm soát.
- **Căn chỉnh hoặc padding** các bộ đếm được ghi thường xuyên để giảm chia sẻ cache line.
- Giảm tần suất ghi vào cấu trúc trạng thái chung.
- Chọn bố trí dữ liệu phù hợp với mô hình **read-mostly** hoặc **write-heavy**.

Padding giúp giảm false sharing trong một số điều kiện nhưng **làm tăng RAM và có thể giảm locality của các lượt đọc**, nên không phải lúc nào cũng tốt.

### False sharing khác race condition

- **Data race** là vấn đề đồng thời khi truy cập xung đột không được đồng bộ đúng theo quy tắc của ngôn ngữ, có thể làm kết quả không đúng hoặc hành vi không xác định.
- **False sharing** chủ yếu là vấn đề **hiệu năng** do nhiều biến khác nhau cùng nằm trên cache line.

Các biến có thể được cập nhật bằng thao tác nguyên tử đúng về mặt đồng bộ nhưng vẫn bị false sharing. Ngược lại, bố trí các biến ở hai line khác nhau **không thay thế** việc đồng bộ khi hai luồng thật sự cập nhật cùng một biến.

### Cách đo

Khi nghi false sharing, cần đo throughput, số lần chuyển sở hữu cache line hoặc các chỉ số hiệu năng phần cứng có hỗ trợ, đồng thời thử phiên bản thay bố trí. Kết luận dựa trên tên biến “đứng cạnh nhau” trong mã nguồn là chưa đủ: compiler, allocator, alignment và layout runtime quyết định chúng có thực sự chia sẻ line hay không.

## 16. Bộ nhớ, ổ lưu trữ và dữ liệu truyền qua mạng

Tối ưu bố trí trong RAM còn có hệ quả khi dữ liệu đi qua **file, cơ sở dữ liệu hoặc mạng**.

### Bản ghi theo hàng và theo cột trong cơ sở dữ liệu

Một cơ sở dữ liệu dạng hàng (**row-oriented**) tổ chức các trường của cùng bản ghi gần nhau, thường phù hợp truy xuất/cập nhật một bản ghi đầy đủ. Một kho phân tích dạng cột (**column-oriented**) tổ chức dữ liệu theo cột, thường thuận lợi cho truy vấn đọc một vài trường của nhiều bản ghi và cho việc nén các giá trị cùng kiểu.

Ví dụ SQL:

```sql
SELECT AVG(temperature)
FROM sensor_readings
WHERE captured_at >= :from_time;
```

Nếu dữ liệu được lưu theo cột và truy vấn chỉ cần `temperature` cùng thông tin lọc `captured_at`, hệ thống có thể tránh đọc các cột lớn không liên quan, tùy layout và kế hoạch thực thi. Nếu ứng dụng thường cập nhật nguyên một bản ghi với nhiều trường, layout theo hàng có thể thuận lợi hơn.

Không thể suy rằng column store luôn nhanh hơn mọi row store. Còn có chỉ mục, phân vùng, cache, nén, cách lưu các cột, mức chọn lọc và đặc điểm workload.

### Truyền con trỏ thô qua mạng không giữ được cấu trúc

Một danh sách liên kết trong RAM chứa các **địa chỉ ảo của tiến trình hiện tại**. Nếu chương trình ghi thẳng những địa chỉ ấy vào gói tin rồi gửi cho máy khác, chúng thường **không có ý nghĩa** trong không gian địa chỉ của máy nhận.

Muốn truyền một cấu trúc dữ liệu, phải **tuần tự hóa** thành định dạng có ý nghĩa độc lập với địa chỉ, chẳng hạn dãy giá trị, cặp khóa–giá trị hoặc đồ thị có mã định danh nút và cạnh.

Một định dạng truyền phù hợp cần làm rõ:

1. Kiểu và độ rộng của trường.
2. Thứ tự byte và cách mã hóa.
3. Cách biểu diễn `null`, chuỗi, mảng và object lồng nhau.
4. Tương thích phiên bản schema.
5. Giới hạn kích thước, độ sâu và xác thực đầu vào không đáng tin.

Một bản ghi trong RAM có thể chứa nhiều padding; một định dạng mạng được thiết kế tốt có thể chỉ gửi **byte hữu ích và metadata cần thiết**. Nhưng các định dạng khác nhau cũng có overhead riêng, và nén/giải nén thêm chi phí CPU.

### Giảm byte khi dữ liệu lớn

Nếu thuật toán chỉ cần một trường của 10 triệu bản ghi, việc đẩy **lọc hoặc tổng hợp đến gần nguồn dữ liệu** có thể giảm lượng byte truyền. Đây là cùng trực giác với SoA và dữ liệu cột: **chỉ chuyển những trường sẽ được sử dụng**.

Tuy nhiên, không được giảm dữ liệu bằng cách làm mất những trường bắt buộc cho tính đúng, quyền truy cập, đối soát hoặc tái lập kết quả. Tối ưu layout và I/O phải giữ nguyên hợp đồng dữ liệu.

## 17. Case study: chọn bố trí dữ liệu cho hai triệu sự kiện

Giả sử một dịch vụ ghi lại **2 triệu sự kiện**. Mỗi sự kiện có:

- `event_id`: số nguyên 64 bit;
- `timestamp`: số nguyên 64 bit biểu diễn thời gian theo một đơn vị đã quy ước;
- `status`: một mã trạng thái nhỏ;
- `value`: số thực 64 bit.

Hệ thống có hai loại công việc:

**Công việc A — thống kê:** liên tục đếm số sự kiện có `status` bằng một mã cho trước và tính trung bình của `value` trên các sự kiện tương ứng.

**Công việc B — tra cứu:** đôi khi cần lấy toàn bộ bốn trường của **một `event_id` cụ thể**.

### Phương án 1: danh sách các đối tượng

```python
events = [
    {"event_id": 1, "timestamp": 1000, "status": 1, "value": 4.5},
    {"event_id": 2, "timestamp": 1010, "status": 0, "value": 5.0},
]
```

Biểu diễn này dễ đọc và thuận tiện cho dữ liệu linh hoạt, nhưng một **`list` các `dict`** thường có nhiều overhead container, hash table và tham chiếu. Khi duyệt hàng triệu bản ghi để lấy một trường, chương trình còn thực hiện tra cứu khóa trong từng đối tượng.

**Không thể suy ra số RAM chỉ bằng** `4 trường × kích thước kiểu số`: mỗi `dict` và object số có layout riêng, các tên khóa có thể được dùng chung, và các đối tượng được cấp phát/cached theo chính sách runtime.

### Phương án 2: cấu trúc bản ghi dày đặc (AoS)

Một mảng các bản ghi kiểu cố định có thể lưu nhiều trường cùng sự kiện gần nhau. Thao tác lấy một sự kiện đầy đủ thuận lợi, nhưng khi chỉ cần `status` và `value`, các trường khác có thể vẫn đi qua cache line.

Giả định mỗi bản ghi AoS có kích thước **32 byte** sau căn chỉnh (chỉ minh họa một ABI và cách khai báo). Phần dữ liệu mảng là:

\[
2\,000\,000\times32=64\,000\,000\ \text{byte}
=64\ \text{MB thập phân}.
\]

### Phương án 3: tách trường thành các mảng dày đặc (SoA)

Nếu cần `event_id` 8 byte, `timestamp` 8 byte, `status` 1 byte và `value` 8 byte, tổng payload riêng các mảng là:

\[
2\,000\,000\times(8+8+1+8)
=50\,000\,000\ \text{byte},
\]

tức **50 MB thập phân** trước overhead container, metadata và căn chỉnh. Với truy vấn chỉ cần `status` và `value`, phần dữ liệu hữu ích tối thiểu của hai cột là:

\[
2\,000\,000\times(1+8)
=18\,000\,000\ \text{byte}.
\]

Nếu các mảng được lưu liên tiếp và truy cập tuần tự, SoA có thể tránh chuyển phần lớn byte của `event_id` và `timestamp` ở workload thống kê.

**Chú ý:** 18 MB chỉ là **lượng payload được yêu cầu**, không phải phép đo toàn bộ lưu lượng RAM; line fill, cache, metadata và tính toán cũng đóng góp.

### Tra cứu `event_id` cần cấu trúc khác

Nếu công việc B yêu cầu tìm một `event_id` bất kỳ nhanh, việc quét mảng 2 triệu mục cho mỗi yêu cầu có thể không phù hợp. Có thể tạo một **Map từ `event_id` đến chỉ số** của các mảng:

```text
Map:
  event_id -> row_index

SoA:
  event_id[row_index]
  timestamp[row_index]
  status[row_index]
  value[row_index]
```

Map làm tra cứu thuận lợi nhưng tiêu tốn thêm RAM cho bucket, khóa, chỉ số và metadata. Nếu các mảng thay đổi thứ tự hoặc xóa phần tử, các chỉ số lưu trong Map phải được cập nhật phù hợp.

**Tư duy tổng hợp:** không nhất thiết chọn một cấu trúc duy nhất cho mọi thao tác. Có thể lưu payload dày đặc để thống kê và dùng cấu trúc chỉ mục phụ để tìm kiếm. Giá phải trả là **chi phí đồng bộ giữa các biểu diễn** và tăng lượng bộ nhớ.

### Nếu dữ liệu không nằm hết trong RAM?

Khi dữ liệu có quy mô vượt bộ nhớ, cần xét thêm:

- đọc theo khối và thứ tự lưu trên ổ đĩa;
- đẩy điều kiện lọc gần nguồn dữ liệu;
- nén cột trạng thái có giá trị lặp lại nhiều;
- chỉ mục hoặc phân vùng theo `event_id`/`timestamp`;
- chi phí chuyển dữ liệu từ database tới dịch vụ.

Một thay đổi layout tốt trong RAM có thể bị lấn át bởi **nhiều lượt truy vấn mạng** nếu cách lấy dữ liệu không được thiết kế lại.

## 18. Đo bộ nhớ và hiệu năng thay vì chỉ suy đoán

Mô hình bộ nhớ cho phép **đặt giả thuyết**: “SoA sẽ giảm byte đọc ở thao tác thống kê”, “nhiều nút riêng lẻ làm tăng allocator overhead” hoặc “quét ngẫu nhiên tạo nhiều cache miss”. Để kết luận trên một phần mềm thật, cần đo.

### Đo bộ nhớ trong Python: hiểu đúng giới hạn

`sys.getsizeof(obj)` báo kích thước một đối tượng **ở mức nông** theo cài đặt hiện tại; nó không tự duyệt toàn bộ cây tham chiếu để cộng kích thước các object con.

```python
import sys
from array import array

plain = list(range(1000))
packed = array("q", range(1000))

print(sys.getsizeof(plain))
print(sys.getsizeof(packed))
print(packed.itemsize)
```

Không được lấy `sys.getsizeof(plain)` rồi kết luận đó là tổng RAM của 1.000 object số nguyên bên trong danh sách. Để phân tích một đồ thị đối tượng, cần biết **quy tắc chia sẻ tham chiếu**, cách tránh đếm trùng và công cụ đo thích hợp.

`tracemalloc` có thể theo dõi một nhóm phân bổ bộ nhớ do Python quản lý, nhưng không bao gồm **mọi cấp phát native** của thư viện bên ngoài. RSS của tiến trình cũng bao gồm những vùng khác ngoài các object đang nghiên cứu. Mỗi công cụ trả lời một câu hỏi khác nhau.

### Đo thời gian đầu–cuối

```python
from time import perf_counter


def elapsed_seconds(task):
    start = perf_counter()
    result = task()
    return result, perf_counter() - start
```

Đây là một khung đo đơn giản, không phải benchmark hoàn chỉnh. Nếu việc cần đo rất ngắn, overhead của Python, scheduler hoặc các yếu tố ngoại cảnh có thể chi phối kết quả. Nên:

1. **Chạy nhiều lần** và báo cáo phân bố, không chỉ một số.
2. **Kiểm tra kết quả đúng** của mọi phương án trước khi so tốc độ.
3. **Giữ đầu vào tương đương** về kích thước và phân bố giá trị.
4. **Làm rõ trạng thái cache**: lần đầu đọc dữ liệu và lần sau có thể khác.
5. **Đo cả thời gian xây dựng cấu trúc** nếu ứng dụng phải xây cấu trúc mỗi lần.
6. **Quan sát RAM đỉnh**, số lần cấp phát và lượng byte thực sự phải di chuyển nếu công cụ hỗ trợ.

Ví dụ, một mảng được chuẩn bị sẵn có thể duyệt nhanh hơn một danh sách liên kết được tạo trong vòng lặp đo. Nhưng nếu bỏ qua **chi phí chuyển đổi dữ liệu từ nguồn vào mảng**, phép so sánh có thể không phản ánh toàn bộ công việc cần làm.

### Một số chỉ số phần cứng hữu ích

Khi môi trường có công cụ hỗ trợ, có thể xem:

| Chỉ số | Gợi ý ý nghĩa | Cần lưu ý |
| --- | --- | --- |
| Cache misses theo cấp | Có nhiều lần lấy dữ liệu từ tầng xa hơn không? | Miss có thể chồng lấp; số lượng không trực tiếp là thời gian |
| Bytes read/write qua RAM | Workload có thiên về băng thông không? | Phạm vi và cách đếm phụ thuộc nền tảng |
| TLB misses | Mẫu truy cập có gây áp lực dịch địa chỉ không? | Không đồng nghĩa page fault |
| Cycles và instructions | Chi phí CPU và hiệu suất chỉ thị | Cần xét clock, SMT, turbo, microarchitecture |
| Branch misses | Rẽ nhánh có khó dự đoán không? | Không phải mọi thuật toán pointer-heavy đều bị nhánh miss |
| Allocations / GC | Tạo và thu hồi nhiều object không? | Số lượt cấp phát không đủ để suy độ trễ |

Trong môi trường có profiling/tracing, nên kết hợp chỉ số phần cứng với **vị trí thời gian thực sự bị tiêu tốn**. Một chỉ số tăng chưa chắc là nguyên nhân chính của wall-clock time.

### Đo đúng điều cần tối ưu

Nếu mục tiêu là xử lý 100.000 yêu cầu/giây, cần đo **throughput và tail latency** dưới tải đại diện. Nếu mục tiêu giảm RAM của thiết bị nhỏ, cần đo **RAM đỉnh và số byte cấp phát**, không chỉ thời gian. Nếu mục tiêu duyệt mảng trên CPU, cần đo **mẫu cache/NUMA** khi phù hợp.

Những phép đo này không thay thế lập luận độ phức tạp; chúng bổ sung các hằng số, yếu tố hệ thống và đặc tính dữ liệu mà Big O không thể hiện.

## 19. Các ngộ nhận thường gặp

### “Cùng `O(n)` thì phải chạy nhanh gần nhau”

Không. Mảng liên tiếp và danh sách liên kết đều duyệt `O(n)` nhưng khác mật độ dữ liệu, số con trỏ, cache miss và allocator overhead.

### “Danh sách liên kết chèn `O(1)` nên luôn tốt hơn mảng”

Chỉ `O(1)` nếu đã có vị trí thích hợp. Tìm vị trí vẫn có thể `O(n)`, và mỗi nút còn có overhead bộ nhớ/cấp phát.

### “Một `list` Python là dãy số nguyên 64 bit liên tiếp”

Không đúng với triển khai CPython phổ biến. `list` là vùng tham chiếu; `int` là object có biểu diễn riêng. Muốn payload số nguyên dày đặc, cần chọn kiểu container phù hợp.

### “Cứ giảm số lượng đối tượng là chắc chắn nhanh hơn”

Giảm object thường giúp giảm overhead, nhưng cách truy cập, chi phí chuyển đổi, thao tác cập nhật, cache, thuật toán và hệ thống kiểu cũng quan trọng. Một mảng dày đặc vẫn có thể chậm nếu phải quét toàn bộ để tìm khóa trong khi Map có chỉ mục phù hợp.

### “Sắp trường trong struct không ảnh hưởng gì”

Alignment và padding có thể làm `sizeof` lớn hơn tổng kích thước trường. Nhưng tối ưu sắp trường phải cân nhắc ABI và tương thích dữ liệu.

### “SoA luôn tốt hơn AoS”

SoA thường thuận lợi nếu xử lý một vài trường trên nhiều phần tử; AoS có thể phù hợp khi liên tục xử lý toàn bộ một bản ghi. Cần xem workload.

### “Cache line là đơn vị dữ liệu duy nhất cần quan tâm”

Ngoài cache line còn có TLB, trang nhớ, prefetch, layout NUMA, băng thông RAM và giới hạn I/O. Cần biết nút cổ chai thực tế của bài toán.

### “Nhiều padding luôn là lãng phí”

Padding có thể cần cho alignment và đôi khi tránh false sharing. Không thể chỉ dựa trên số byte mà đánh giá tác động toàn hệ thống.

### “Bảng băm chỉ giữ đúng các khóa hiện có”

Nhiều cách cài đặt cần ô trống, tombstone, bucket và metadata. Hệ số tải ảnh hưởng cả RAM và thời gian.

### “Thêm thread giúp cải thiện hiệu năng tuyến tính”

Không. Tranh chấp cache line, đồng bộ, băng thông bộ nhớ và hàng đợi có thể hạn chế khả năng mở rộng.

### “Bộ nhớ đo bởi `sys.getsizeof` là tổng RAM của mọi thứ”

Không. Nó là kích thước nông của một đối tượng, không tự cộng mọi object con, vùng native và những đối tượng chia sẻ.

### “Tối ưu cục bộ không thể làm sai kết quả”

Đổi thứ tự cộng số thực có thể gây sai khác làm tròn; thay đổi bố trí SoA có thể tạo lỗi lệch chỉ số giữa các trường; xử lý nhiều luồng không đồng bộ có thể làm hỏng bất biến. **Tính đúng vẫn là điều kiện tiên quyết**.

## 20. Bài tập tự đánh giá

Hãy tự giải các bài trước khi xem đáp án. Đối với những phép tính bộ nhớ, **ghi rõ giả định** về kích thước phần tử, con trỏ, căn chỉnh và những thành phần overhead được bỏ qua. Đối với bài chọn cấu trúc, nêu cả **mẫu truy cập** và **đánh đổi**.

**Bài 1 — Payload và đơn vị.** Một triệu số nguyên có kích thước chính xác 8 byte/phần tử được lưu liên tiếp. Phần payload chiếm bao nhiêu byte và bao nhiêu MB thập phân, chưa tính metadata?

**Bài 2 — Overhead của nút.** Một danh sách liên kết đơn gồm một triệu nút; mỗi nút có 8 byte dữ liệu và con trỏ `next` rộng 8 byte. Bỏ qua header, padding, allocator. Cần bao nhiêu byte cho hai thành phần này và bằng bao nhiêu lần payload thuần của Bài 1?

**Bài 3 — Cache line.** Giả sử cache line 64 byte và mảng các phần tử 8 byte được căn chỉnh theo line, có 1.024 phần tử nằm liên tiếp. Mỗi line giữ được bao nhiêu phần tử? Cần bao nhiêu line để chứa dữ liệu?

**Bài 4 — Chèn vào danh sách.** Cần chèn vào vị trí có chỉ số 900.000 trong danh sách liên kết đơn có một triệu phần tử, chỉ được cung cấp con trỏ tới `head`. Vì sao không thể kết luận toàn thao tác là `O(1)` dù việc sửa con trỏ liên kết tại vị trí đã biết là `O(1)`?

**Bài 5 — Dung lượng dự phòng.** Một mảng động có `size=11` và `capacity=16`. Có bao nhiêu ô dự phòng và tỷ lệ ô dự phòng so với toàn bộ capacity là bao nhiêu? Có thể coi đó là tỷ lệ tổng RAM bị lãng phí không?

**Bài 6 — AoS và SoA.** Với hai triệu sự kiện, giả định AoS dùng 32 byte/bản ghi; SoA có các cột `event_id` 8 byte, `timestamp` 8 byte, `status` 1 byte, `value` 8 byte. Tính payload của cả hai. Nếu chỉ truy vấn `status` và `value`, SoA có thể cần đọc tối thiểu bao nhiêu byte payload?

**Bài 7 — Ma trận.** Một mảng C `double a[1000][1000]` được lưu row-major, mỗi `double` 8 byte. Nếu duyệt cột bằng vòng `j` ngoài và `i` trong, bước nhảy giữa `a[i][j]` và `a[i+1][j]` theo địa chỉ là bao nhiêu byte? Vì sao thứ tự này có thể kém locality?

**Bài 8 — Alignment.** Xét `struct Record { char flag; int32_t count; };`. Nếu `char` 1 byte, `int32_t` 4 byte với alignment 4, vì sao `sizeof(Record)` có thể là 8 byte thay vì 5 byte? Có thể khẳng định chính xác `sizeof` trên mọi nền tảng không?

**Bài 9 — TLB.** Trong ví dụ trang 4 KiB, phần tử 8 byte, đọc các vị trí `a[0], a[512], a[1024], ...` khác gì đọc `a[0], a[1], a[2], ...`? TLB miss có đồng nghĩa page fault không?

**Bài 10 — Hash table.** Bảng băm địa chỉ mở có một triệu ô, đang chứa 750.000 phần tử. Tính hệ số tải và số ô chưa dùng. Vì sao số ô trống **không** bằng tỷ lệ RAM lãng phí chính xác?

**Bài 11 — False sharing.** Hai luồng cập nhật hai bộ đếm nguyên tử độc lập nhưng được đặt cùng một cache line. Đây là data race hay có thể là false sharing? Nêu hai cách giảm tác động cùng một đánh đổi.

**Bài 12 — Cache và thời gian chạy.** Hai thuật toán cùng duyệt `n` phần tử trong `O(n)`. Một thuật toán truy cập liên tiếp, một thuật toán đi theo con trỏ. Có thể kết luận thời gian chính xác từ Big O không? Nêu ít nhất ba yếu tố cần đo thêm.

**Bài 13 — Cấp phát.** Một parser tạo 200.000 nút tạm thời rồi giải phóng tất cả khi xử lý xong một tệp. Khi nào có thể cân nhắc arena allocator? Những rủi ro nào còn lại?

**Bài 14 — Chọn cấu trúc.** Cần (a) quét tất cả giá trị `temperature` của 5 triệu bản ghi, (b) tra cứu nhanh một bản ghi theo `event_id`, (c) truy vấn mọi khóa trong một khoảng có thứ tự. Đề xuất các bố trí/cấu trúc đáng cân nhắc và giải thích tại sao một cấu trúc đơn lẻ chưa chắc tối ưu cả ba.

**Bài 15 — Bộ nhớ Python.** `sys.getsizeof(list_of_ints)` báo kích thước một đối tượng `list`. Vì sao con số đó không nhất thiết là tổng RAM được dùng bởi toàn bộ các số nguyên trong danh sách?

**Bài 16 — Độ đúng khi đổi layout.** Trong SoA, các mảng `x`, `y`, `z` cùng dùng chỉ số để chỉ một hạt. Nếu xóa phần tử thứ 10 chỉ khỏi `x`, điều gì xảy ra? Đề xuất một bất biến giúp phát hiện lỗi.

**Bài 17 — Băng thông hay tính toán?** Một vòng lặp thực hiện rất ít phép toán nhưng đọc tuần tự hàng trăm GB dữ liệu. Nếu CPU có nhiều đơn vị tính toán còn trống mà RAM đã ở gần tốc độ truyền tối đa, tăng tốc phép cộng trong vòng lặp có chắc cải thiện nhiều không? Vì sao?

**Bài 18 — Đo hiệu năng.** Một benchmark chạy lần đầu mất 500 ms, lần sau 90 ms. Có thể kết luận thuật toán đã được tối ưu giữa hai lần chạy không? Nêu cách xây dựng phép đo công bằng hơn.

### Đáp án và gợi ý

**Bài 1.** `1\,000\,000\times8=8\,000\,000` byte, tương đương **8 MB thập phân**. Chưa tính metadata của container hoặc hệ thống.

**Bài 2.** `1\,000\,000\times(8+8)=16\,000\,000` byte, gấp **2 lần** payload số nguyên thuần của Bài 1, trước các khoản overhead khác.

**Bài 3.** `64/8=8` phần tử/cache line; `1024/8=128` line nếu vùng dữ liệu thật sự căn chỉnh và không có phần đệm giữa các phần tử. Nếu không căn chỉnh, có thể cần thêm line ở biên.

**Bài 4.** Muốn chèn tại chỉ số 900.000 phải **đi theo gần 900.000 nút** để đến vị trí trước khi chèn; tổng thao tác tìm vị trí là `O(n)` trong trường hợp tổng quát. Chỉ bước nối con trỏ khi đã có vị trí là `O(1)`.

**Bài 5.** Có `16-11=5` ô dự phòng, chiếm `5/16=31{,}25\%` capacity. Không thể kết luận 31,25% tổng RAM bị lãng phí vì còn header, object phần tử, allocator và các vùng lưu khác.

**Bài 6.** AoS: `2\,000\,000\times32=64\,000\,000` byte. SoA toàn bộ payload: `2\,000\,000\times(8+8+1+8)=50\,000\,000` byte. Hai cột `status` và `value`: `2\,000\,000\times(1+8)=18\,000\,000` byte payload hữu ích tối thiểu.

**Bài 7.** Hai phần tử cùng cột ở hai hàng liên tiếp cách nhau `1000\times8=8000` byte trong layout row-major. Bước nhảy có thể làm nhiều cache line mang ít dữ liệu hữu ích và tăng áp lực cache/TLB khi ma trận đủ lớn.

**Bài 8.** Sau `flag` ở offset 0 có thể cần 3 byte padding để `count` bắt đầu ở offset 4; tổng `sizeof` thường là **8 byte** ở ABI giả định. Không được khẳng định đúng cho mọi compiler và kiến trúc.

**Bài 9.** Stride 512 phần tử × 8 byte = 4.096 byte, tức xấp xỉ một trang giữa các lần đọc; có thể tăng áp lực TLB và giảm sử dụng dữ liệu đã nạp. **TLB miss không đồng nghĩa page fault**.

**Bài 10.** `\alpha=750\,000/1\,000\,000=0{,}75`; có 250.000 ô chưa chứa phần tử theo mô hình. RAM còn chứa metadata, phần tử và có thể tombstone/overhead khác.

**Bài 11.** Với hai biến nguyên tử khác nhau, hiện tượng có thể là **false sharing** mà không nhất thiết là data race. Có thể dùng bộ đếm cục bộ theo luồng rồi gộp hoặc căn chỉnh/padding tách line. Đổi lại tăng RAM, có thể thêm bước gộp và làm việc đọc dữ liệu kém cục bộ hơn.

**Bài 12.** Không thể dự báo thời gian chính xác từ `O(n)`. Nên đo hoặc xem cache miss, TLB miss, bytes transferred, số lần cấp phát, CPU cycles, locality, working set, môi trường phần cứng và kích thước dữ liệu.

**Bài 13.** Arena phù hợp khi nhiều object có **vòng đời chung** và không cần giải phóng riêng từng nút. Cần quản lý quyền sở hữu, không dùng con trỏ sau khi arena bị hủy và cân nhắc RAM bị giữ đến cuối phiên xử lý.

**Bài 14.** (a) SoA hoặc dữ liệu cột dày đặc cho `temperature`; (b) Map hoặc chỉ mục `event_id -> vị trí`; (c) cây tìm kiếm cân bằng hoặc cấu trúc có thứ tự phù hợp, chẳng hạn B-tree theo môi trường lưu trữ. Một bố trí có thể cần chỉ mục phụ hoặc bản sao dữ liệu, gây tăng chi phí đồng bộ và RAM.

**Bài 15.** `sys.getsizeof` trả kích thước nông của `list`, không tự đi theo mọi tham chiếu và cộng object `int`. Các giá trị có thể còn dùng chung/cached; phải tránh đếm trùng và xét cài đặt runtime khi đo tổng bộ nhớ.

**Bài 16.** `x[10]` sau khi xóa có thể trỏ sang hạt kế tiếp trong khi `y[10]` và `z[10]` vẫn thuộc hạt cũ; dữ liệu của các hạt bị **lệch chỉ số**. Bất biến tối thiểu: mọi mảng cùng độ dài, và **các trường ở cùng chỉ số luôn thuộc cùng thực thể**. Chỉ kiểm tra độ dài chưa chứng minh tính đồng nhất thực thể.

**Bài 17.** Không chắc. Nếu vòng lặp **memory-bound**, thời gian chủ yếu do chuyển byte từ RAM; tăng sức tính toán không làm băng thông RAM tăng. Cần giảm byte truyền, tăng tái sử dụng cache hoặc thay bố trí/mẫu truy cập khi phù hợp.

**Bài 18.** Chưa thể kết luận. Cache nóng, JIT/warm-up, bộ cấp phát, tần số CPU, tải nền và dữ liệu đầu vào có thể khác nhau. Cần chạy nhiều lần trong điều kiện kiểm soát, thống nhất đầu vào, đo cả cache lạnh/nóng khi có ý nghĩa, kiểm tra đầu ra đúng và báo cáo phân bố thời gian.

## 21. Checklist khi chọn bố trí bộ nhớ và cấu trúc dữ liệu

Trước khi chọn hoặc tối ưu cấu trúc dữ liệu, hãy trả lời:

1. **Hợp đồng thao tác là gì?** Có cần truy cập chỉ số, chèn/xóa, tra cứu khóa, duyệt thứ tự hay cập nhật đồng thời?
2. **Dữ liệu có bao nhiêu phần tử và payload mỗi phần tử rộng bao nhiêu?** Có ước lượng byte trước overhead không?
3. **Dữ liệu lưu theo giá trị hay theo tham chiếu?** Có object riêng, header, con trỏ và thông tin chia sẻ không?
4. **Các phần tử có nằm liên tiếp không?** Cache line chứa bao nhiêu byte hữu ích trong kiểu truy cập chủ yếu?
5. **Truy cập theo thứ tự nào?** Tuyến tính, ngẫu nhiên, stride lớn, lặp một vùng nhỏ hay theo con trỏ?
6. **Working set có vừa cache/RAM không?** Có nhiều cache miss, TLB miss hoặc page fault bất thường không?
7. **Đã xem alignment, padding và ABI chưa?** Có đang dùng `sizeof` thực thay vì tự cộng kích thước các trường?
8. **Cấu trúc có bao nhiêu chi phí quản lý?** Con trỏ, nút, metadata, tombstone, capacity dự phòng, cấp phát và thu gom?
9. **Workload dùng một trường hay toàn bộ bản ghi?** AoS, SoA hay bố trí theo block có phù hợp hơn?
10. **Có chỉ mục phụ không?** Nó giảm thời gian tìm kiếm nhưng tăng RAM và chi phí đồng bộ như thế nào?
11. **Có nhiều luồng cùng đọc/ghi không?** False sharing, data race, khóa và NUMA cần được xem riêng thế nào?
12. **Dữ liệu có vượt RAM không?** Cách lưu theo trang, đọc theo khối và lọc gần nguồn ảnh hưởng I/O ra sao?
13. **Tối ưu layout có giữ đúng kết quả không?** Thứ tự số thực, bất biến liên kết, quan hệ giữa các cột và quyền sở hữu đối tượng?
14. **Đang tối ưu đại lượng nào?** Wall-clock, CPU, throughput, tail latency, RAM đỉnh, số cấp phát hay byte truyền?
15. **Đã đo trên dữ liệu và môi trường đại diện chưa?** Có kiểm soát trạng thái cache, tải nền, phân bố dữ liệu và số lần đo không?

### Bảng tóm lược những đánh đổi tiêu biểu

| Lựa chọn | Điều có thể cải thiện | Giá phải trả hoặc giới hạn |
| --- | --- | --- |
| Mảng dày đặc | Locality, lưu lượng byte, duyệt/vector hóa | Chèn/xóa giữa mảng có thể tốn kém |
| Danh sách liên kết | Nối/xóa nút tại vị trí đã biết | Metadata, cấp phát, pointer chasing |
| Mảng động có dự phòng | `append` `O(1)` phân bổ, ít lần mở rộng | Dung lượng chưa dùng và RAM đỉnh khi mở rộng |
| AoS | Truy cập toàn bộ một bản ghi gần nhau | Có thể mang theo trường không cần cho xử lý theo cột |
| SoA | Quét một vài trường dày đặc | Phải quản lý chỉ số đồng bộ giữa các mảng |
| Bảng băm | Tra cứu khóa trung bình/kỳ vọng tốt | Bucket trống, metadata, rehash và va chạm |
| Cây nút riêng | Thao tác có thứ tự, cập nhật linh hoạt | Pointer, metadata, cache miss |
| B-tree/B+tree | Tận dụng nhiều khóa trên nút/trang | Chi phí quản lý/tách trang và cấu trúc phức tạp |
| Pool/arena | Giảm overhead cấp phát và đôi khi tăng locality | Vòng đời/quyền sở hữu và RAM giữ lại |
| Padding theo cache line | Có thể giảm false sharing khi ghi đồng thời | Tăng footprint, giảm mật độ dữ liệu |

**Bố trí bộ nhớ** không phải một chi tiết chỉ dành cho người viết hệ điều hành. Nó ảnh hưởng tới tốc độ quét mảng, hiệu năng bảng băm, cách Queue sử dụng RAM, việc CPU phải chờ con trỏ, số trang cơ sở dữ liệu cần đọc và lượng dữ liệu phải truyền qua mạng. **Tính cục bộ** giúp giảm chi phí đưa byte cần thiết đến nơi tính toán; **chi phí quản lý phần tử** quyết định có bao nhiêu byte và thao tác phụ phải trả thêm. Phân tích cấu trúc dữ liệu tốt phải kết hợp **hợp đồng đúng, độ phức tạp thuật toán, layout thực tế và phép đo trên workload đại diện**. Khi đó, lựa chọn cấu trúc không chỉ “đúng Big O”, mà còn phù hợp với bộ nhớ, phần cứng và yêu cầu vận hành của hệ thống.
