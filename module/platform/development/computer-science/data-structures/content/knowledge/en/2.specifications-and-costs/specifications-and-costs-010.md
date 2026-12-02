# Bộ nhớ trên mỗi phần tử và chi phí do cấp phát

## 1. Vì sao hai cấu trúc cùng `O(n)` bộ nhớ vẫn có thể tốn RAM rất khác nhau?

Trong chương **Đặc tả và chi phí**, khi nói một cấu trúc dữ liệu chiếm `O(n)` bộ nhớ, ta mới mô tả **cách nhu cầu bộ nhớ tăng theo số phần tử**. Ký hiệu này chưa cho biết cần bao nhiêu byte cho một phần tử, có bao nhiêu ô dự phòng, mỗi nút có thêm những con trỏ nào và chi phí phát sinh khi xin hoặc giải phóng vùng nhớ.

Ví dụ, để lưu `100.000` số nguyên 64-bit:

- Một **mảng giá trị liên tục** cần `100.000 × 8 = 800.000` byte cho phần dữ liệu, trước khi tính thông tin quản lý mảng.
- Một **danh sách liên kết đơn** mà mỗi nút chứa giá trị 8 byte và con trỏ `next` 8 byte cần ít nhất `100.000 × 16 = 1.600.000` byte cho các trường của nút; còn chưa tính chi phí cấp phát từng nút.
- Một **danh sách liên kết đôi** có thêm con trỏ `prev` cần ít nhất `100.000 × 24 = 2.400.000` byte cho các trường của nút trong cùng mô hình.

Cả ba đều dùng `O(n)` bộ nhớ nhưng hệ số chi phí khác nhau. Trên thực tế, phần đệm căn chỉnh, header đối tượng, bộ cấp phát và cách ngôn ngữ biểu diễn dữ liệu có thể khiến chênh lệch lớn hơn.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, cách phân tích này áp dụng cho **mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị**. Học cách tính bộ nhớ trên mỗi phần tử giúp ta chọn cấu trúc đáp ứng đồng thời bất biến, thao tác, thời gian và giới hạn RAM của bài toán.

**Sau bài học, bạn cần có thể:**

1. Tách bộ nhớ chứa dữ liệu khỏi chi phí con trỏ, metadata, căn chỉnh và ô dự phòng.
2. Ước lượng chi phí mỗi phần tử của các cấu trúc điển hình dưới những giả định được nêu rõ.
3. Giải thích ảnh hưởng của cấp phát rời rạc, mở rộng mảng, phân mảnh và bộ nhớ đỉnh.
4. Đo và so sánh bộ nhớ thực tế mà không nhầm số đo của một đối tượng với toàn bộ dữ liệu nó tham chiếu.

## 2. Mô hình tính bộ nhớ thực tế

Giả sử cấu trúc có `n` phần tử hợp lệ và có thể giữ sức chứa `c ≥ n`. Một mô hình ước lượng là:

\[
M_{\text{total}} \approx M_{\text{container}} + M_{\text{payload}} + M_{\text{links/index}} + M_{\text{reserved}} + M_{\text{allocator}} + M_{\text{temporary}}
\]

Trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `M_container` | Thông tin quản lý cấu trúc | Số phần tử, con trỏ đầu/cuối, capacity, bảng bucket |
| `M_payload` | Dữ liệu nghiệp vụ thực sự | Số nguyên, bản ghi, khóa và giá trị |
| `M_links/index` | Liên kết, chỉ mục, metadata mỗi nút | `next`, `prev`, `left`, `right`, chỉ số hash, thông tin cân bằng |
| `M_reserved` | Vùng đã cấp phát nhưng chưa dùng để chứa phần tử hợp lệ | Các ô còn trống của mảng động hoặc bảng băm |
| `M_allocator` | Header khối cấp phát, căn chỉnh và tổn thất do phân mảnh | Padding hoặc phần trống không tái sử dụng được |
| `M_temporary` | Bộ nhớ xuất hiện trong lúc thực hiện thao tác | Mảng mới khi resize, queue khi BFS, bộ đệm sắp xếp |

Đây là **mô hình để kiểm kê**, không phải công thức bắt buộc mỗi runtime phải tuân theo. Tránh **đếm hai lần**: nếu `M_payload` đã tính toàn bộ một đối tượng, không cộng lại các trường của nó vào `M_links/index`; nếu kích thước bucket đã bao gồm metadata, không cộng metadata ấy lần nữa.

Hai đại lượng hay bị nhầm:

- **Bộ nhớ trên mỗi phần tử hợp lệ:** `M_total / n` khi `n > 0`. Chỉ số này tăng khi nhiều ô dự phòng hoặc nhiều nút nhỏ có header riêng.
- **Bộ nhớ bổ sung cho một thao tác:** lượng RAM tăng thêm trong lúc chèn, xóa, mở rộng hoặc duyệt. Giá trị này có thể lớn hơn phần RAM cấu trúc giữ ở trạng thái ổn định.

### Giả định về byte và con trỏ

Trong các ví dụ tính tay ở bài này, dùng **mô hình đơn giản trên máy 64-bit**: một số nguyên hoặc con trỏ có độ rộng 8 byte, không tính header, padding và chi phí của thư viện trừ khi được nêu rõ. Đây **không phải số đo cố định** của Python, Java, C++ hay mọi hệ thống 64-bit. Kích thước đối tượng phụ thuộc ABI, kiểu dữ liệu, chế độ nén con trỏ, quy tắc căn chỉnh, trình biên dịch, bộ cấp phát và runtime.

Chẳng hạn, trong C, một mảng `uint64_t` có thể lưu giá trị trực tiếp thành các ô 8 byte liên tục. Trong Python, `list` thường giữ **tham chiếu** đến các đối tượng, còn mỗi đối tượng `int` có bộ nhớ và header riêng; vì vậy lấy `n × 8` làm tổng RAM của một `list[int]` là không chính xác.

## 3. Chi phí mỗi phần tử ở những cấu trúc thường gặp

### 3.1. Mảng tĩnh và mảng động

Một mảng chứa trực tiếp `n` giá trị, mỗi giá trị rộng `s` byte, có phần dữ liệu:

\[
M_{\text{array-data}} = n \times s
\]

Nếu là **mảng động** đã cấp phát sức chứa `c` phần tử thì phần vùng chứa có kích thước `c × s`; trong đó `(c - n) × s` byte nằm ở các ô chưa dùng. Cộng thêm kích thước, sức chứa và metadata của container để ra tổng ước lượng.

Ví dụ một mảng động lưu trực tiếp `100.000` khóa 8 byte, với `capacity = 125.000`:

| Hạng mục | Phép tính | Kết quả |
| --- | --- | --- |
| Ô đang chứa khóa | `100.000 × 8` | `800.000` byte |
| Ô được cấp phát tổng cộng | `125.000 × 8` | `1.000.000` byte |
| Ô dự phòng | `25.000 × 8` | `200.000` byte |
| Chi phí vùng chứa trên mỗi phần tử hợp lệ | `1.000.000 / 100.000` | `10` byte/phần tử |

Tức một phần tử 8 byte có thể **gánh 10 byte vùng chứa** do dự phòng 25% theo ví dụ. Đổi lại, thêm phần tử cuối mảng thường không phải cấp phát ngay khi vẫn còn chỗ.

Mảng còn có lợi thế thực tế: dữ liệu nằm tương đối liên tục, thường thuận lợi cho cache và CPU prefetch khi duyệt. Tuy nhiên, nếu mảng chứa con trỏ đến đối tượng nằm rải rác, chỉ các **con trỏ** là liên tục; đối tượng được tham chiếu chưa chắc nằm cạnh nhau.

### 3.2. Danh sách liên kết: con trỏ và số lần cấp phát

Một nút danh sách liên kết đơn điển hình chứa:

```text
┌─────────────────┬─────────────────┐
│ Giá trị: 8 byte │ next: 8 byte    │
└─────────────────┴─────────────────┘
          16 byte trường dữ liệu của nút
```

Với danh sách liên kết đôi, mỗi nút còn có `prev`:

```text
┌─────────────────┬─────────────────┬─────────────────┐
│ prev: 8 byte    │ Giá trị: 8 byte │ next: 8 byte    │
└─────────────────┴─────────────────┴─────────────────┘
                24 byte trường dữ liệu của nút
```

Các con số trên là **kích thước trường theo mô hình**, không phải lượng RAM cuối cùng. Mỗi lần cấp phát riêng có thể thêm header, đệm căn chỉnh và chi phí quản lý của allocator. Các nút còn có thể phân tán trên heap, khiến CPU phải theo con trỏ để lấy nút tiếp theo.

Danh sách liên kết có lợi khi thao tác chèn/xóa tại vị trí đã biết có thể đổi một số liên kết thay vì dời cả dãy. Nhưng nếu phải tìm nút trước, bước tìm kiếm vẫn có thể là `O(n)`; bộ nhớ con trỏ và chi phí cấp phát vì vậy chỉ đáng đổi khi kiểu thao tác thực sự cần.

### 3.3. Stack, queue và heap: nhìn vào *cách cài đặt*

**Stack** (LIFO) và **queue** (FIFO) là các kiểu dữ liệu trừu tượng; chúng không mặc nhiên có một bố cục bộ nhớ cố định:

| Cấu trúc/cách cài | Bộ nhớ vùng chứa | Cấp phát và chi phí đặc trưng |
| --- | --- | --- |
| Stack dùng mảng động | `O(c)` ô | Thường cấp phát theo lô khi tăng capacity; `push` cuối có chi phí amortized `O(1)` |
| Stack dùng danh sách liên kết | `O(n)` nút và liên kết | Có thể cấp phát một nút mỗi lần `push`, trừ khi có node pool |
| Queue vòng dùng mảng | `O(c)` ô | Tận dụng lại ô đầu sau khi dequeue; ít phải dời phần tử |
| Queue dùng danh sách liên kết | `O(n)` nút và liên kết | Thao tác tại đầu/cuối hiệu quả, đổi lại nhiều nút và cấp phát rời rạc |
| Binary heap dùng mảng | `O(c)` ô | Ít overhead liên kết; thêm/lấy phần tử ưu tiên thường `O(log n)` |

Binary heap lưu bằng mảng thường không cần con trỏ `left/right` ở từng phần tử; với cách đánh chỉ số từ `0`, con trái và phải của phần tử `i` ở `2i + 1`, `2i + 2`. Đây là **đánh đổi bố cục để tiết kiệm bộ nhớ** trong khi vẫn duy trì bất biến heap.

> **Phân biệt hai nghĩa của “stack” và “heap”:** *stack* và *heap* ở đây là cấu trúc dữ liệu. “Call stack” và “heap memory” lại là khái niệm về vùng nhớ/quản lý cấp phát của chương trình. Một stack dữ liệu vẫn có thể được cài bằng mảng được cấp phát trên heap memory; một binary heap cũng chỉ là cách tổ chức dữ liệu, không phải bộ cấp phát bộ nhớ.

### 3.4. Bảng băm: chi phí của ô trống

Một bảng băm thường cần giữ khoảng trống để giảm va chạm. Gọi `m` là số ô (bucket/slot), `n` là số phần tử, **hệ số tải**:

\[
\alpha = \frac{n}{m}
\]

Nếu mỗi ô chiếm `b` byte và tất cả ô được cấp phát từ đầu thì phần bảng là `m × b` byte, tương ứng khoảng `b / α` byte trên một phần tử đang lưu. Ví dụ giả định một bucket chỉ chiếm 8 byte, `n = 1.000`, `m = 2.000` (`α = 0,5`):

- Bộ nhớ các bucket: `2.000 × 8 = 16.000` byte.
- Chi phí bucket trung bình cho phần tử hợp lệ: `16` byte, dù giá trị giả định chỉ 8 byte.
- Số liệu **chưa tính** cờ trạng thái, giá trị đi kèm khóa, đối tượng khóa, metadata hay cấu trúc liên kết chống va chạm.

Với bảng băm **open addressing**, hệ số tải tăng thường tiết kiệm vùng trống nhưng có thể khiến việc dò tìm khi va chạm tốn nhiều bước hơn. Với **separate chaining**, ngoài mảng bucket còn có node/liên kết của các phần tử trong mỗi bucket. Cả hai có thể mất thêm bộ nhớ tạm trong lúc **rehash** để mở rộng bảng.

Không nên coi bảng băm là “đắt bộ nhớ” trong mọi trường hợp: với yêu cầu tra cứu theo khóa rất thường xuyên, chi phí bộ nhớ thêm có thể đổi lấy thời gian tra cứu kỳ vọng `O(1)`; lựa chọn còn phụ thuộc hệ số tải, phân bố khóa và cách cài đặt.

### 3.5. Cây: các liên kết và metadata duy trì bất biến

Một nút cây nhị phân chứa giá trị 8 byte cùng `left` và `right` 8 byte mỗi con trỏ: ít nhất 24 byte trường cơ bản trong mô hình. Cây có con trỏ `parent`, chiều cao, màu hoặc thông tin cân bằng có thể cần thêm bộ nhớ. Cấu trúc cụ thể và căn chỉnh quyết định kích thước thực tế.

Ví dụ:

| Cấu trúc | Vì sao dùng thêm bộ nhớ? | Đổi lại |
| --- | --- | --- |
| Cây tìm kiếm nhị phân | Liên kết hai nhánh | Duy trì quan hệ thứ tự giữa khóa |
| Cây AVL/red-black | Liên kết và thông tin hỗ trợ cân bằng | Tìm, thêm, xóa có giới hạn `O(log n)` khi duy trì đúng bất biến |
| Binary heap lưu mảng | Thường chỉ dự phòng capacity của mảng | Lấy min/max nhanh mà không cần liên kết nút |

Cây tìm kiếm cân bằng hỗ trợ truy vấn theo khoảng và duyệt thứ tự mà bảng băm thông thường không cung cấp trực tiếp. Độ phức tạp triển khai và metadata vì thế có thể là chi phí hợp lý khi **thứ tự khóa** là yêu cầu bắt buộc.

### 3.6. Đồ thị: bộ nhớ phụ thuộc `V`, `E` và cách biểu diễn

Với `V` đỉnh, `E` cạnh:

| Cách biểu diễn | Mức bộ nhớ tiệm cận | Chi phí nổi bật |
| --- | --- | --- |
| Danh sách kề | `O(V + E)` | Thông tin đầu danh sách mỗi đỉnh và các mục biểu diễn cạnh |
| Ma trận kề | `O(V²)` | Dành ô cho mọi cặp đỉnh, kể cả khi không có cạnh |
| Danh sách cạnh | `O(V + E)` nếu tính cả thông tin đỉnh | Các cặp đầu-cuối cạnh, không hỗ trợ tra hàng xóm trực tiếp hiệu quả nếu chưa có chỉ mục |

Ví dụ đồ thị **có hướng** có `V = 10.000`, `E = 30.000`:

- Một ma trận kề lưu **mỗi cặp đỉnh bằng 1 bit** cần tối thiểu `10.000² / 8 = 12.500.000` byte chỉ cho các bit; nếu lưu **1 byte mỗi ô**, cần `100.000.000` byte. Hai cách lưu ma trận có cùng `O(V²)` nhưng chi phí thực khác nhau.
- Một biểu diễn kề giả định sử dụng một tham chiếu 8 byte cho mỗi cạnh và một đầu danh sách 8 byte cho mỗi đỉnh cần `30.000 × 8 + 10.000 × 8 = 320.000` byte cho các mục được đếm, **chưa gồm** overhead container, cấp phát và đối tượng.

Như vậy, đồ thị thưa thường có lợi khi dùng danh sách kề. Nhưng khi cần kiểm tra “có cạnh từ `u` sang `v` không?” với tần suất cao, ma trận kề có thể cho truy cập `O(1)` và phù hợp nếu đủ RAM. Trong đồ thị vô hướng, mỗi cạnh có thể được ghi ở cả hai danh sách kề; số mục kề xấp xỉ `2E`.

## 4. Chi phí của thao tác cấp phát và giải phóng

### 4.1. Một lần cấp phát có thể tốn những gì?

Khi yêu cầu tạo thêm vùng nhớ, ngoài số byte mong muốn có thể phát sinh:

1. **Thời gian của allocator:** tìm khối phù hợp, cập nhật thông tin quản lý, đồng bộ trong một số môi trường và tương tác với hệ điều hành khi cần.
2. **Metadata và căn chỉnh:** allocator có thể dành thêm byte cho quản lý khối hoặc làm tròn kích thước để phù hợp ranh giới căn chỉnh.
3. **Phân mảnh:** tổng RAM còn trống có thể đủ, nhưng được chia thành các khoảng khó dùng cho yêu cầu cấp phát liên tục cụ thể; hoặc khối cấp phát lớn hơn dữ liệu thực.
4. **Tính cục bộ bộ nhớ:** các nút nằm rời rạc có thể tạo nhiều lần cache miss khi duyệt, ngay cả khi Big-O thời gian bằng với giải pháp dùng mảng.
5. **Công việc của bộ quản lý bộ nhớ:** môi trường có garbage collector hoặc đếm tham chiếu có thể tạo thêm công theo dõi và thu hồi đối tượng.

Vì vậy, **cấp phát một khối lớn** và **cấp phát hàng chục nghìn khối nhỏ** có thể cùng chứa số byte dữ liệu nhưng khác nhau về tốc độ, số byte phụ trợ và hành vi cache.

### 4.2. Phân mảnh nội bộ và bên ngoài

**Phân mảnh nội bộ** là phần diện tích trong khối đã được cấp phát mà dữ liệu không sử dụng, chẳng hạn khối 32 byte được dùng để lưu đối tượng thực sự cần 25 byte. Ô trống dự phòng của mảng cũng là phần sức chứa chưa dùng, nhưng nên thống kê riêng với phần làm tròn kích thước của allocator để dễ xác định nguyên nhân.

**Phân mảnh bên ngoài** xuất hiện khi các vùng đã giải phóng xen kẽ với vùng còn sống, tạo các khoảng trống rời nhau. Mức ảnh hưởng tùy allocator, cơ chế di chuyển đối tượng và bố cục cấp phát; không thể kết luận cứ dùng danh sách liên kết là chắc chắn bị phân mảnh nặng.

Ví dụ, hệ thống tạo và xóa nhiều nút nhỏ với tuổi thọ rất khác nhau có thể khiến bộ cấp phát giữ nhiều vùng nhớ chưa tận dụng tốt. Ngược lại, cấp phát từ **pool/arena** theo khối có thể giảm overhead và cải thiện locality nếu nhiều đối tượng cùng kích cỡ hoặc có vòng đời tương tự nhau.

### 4.3. Pool, arena và cấp phát theo lô

Một **pool** dành trước vùng chứa nhiều nút cùng kích cỡ và phát từng nút khi cần. Lợi ích có thể gồm giảm số lần gọi allocator tổng quát, giảm metadata trên mỗi nút và kiểm soát thời gian cấp phát. Đổi lại, pool có thể giữ bộ nhớ chưa dùng và khó thu hồi từng phần nếu vòng đời đối tượng không phù hợp.

**Arena** thường nhóm nhiều đối tượng và giải phóng chung theo vòng đời. Cách này phù hợp khi tạo hàng loạt nút cho một pha xử lý rồi bỏ cả tập. Nó kém phù hợp nếu cần giải phóng chọn lọc những đối tượng sống lâu/ngắn xen kẽ.

Khi sử dụng ngôn ngữ có bộ quản lý bộ nhớ tự động, runtime hoặc thư viện có thể đã dùng những kỹ thuật tương tự; không nên tự thiết kế bộ cấp phát trước khi đo rõ điểm nghẽn.

## 5. Mở rộng vùng chứa: nhanh trung bình nhưng có đỉnh bộ nhớ

Một mảng động thường cấp phát **nhiều hơn số ô đang dùng**. Khi hết sức chứa, nó có thể xin mảng lớn hơn, sao chép hoặc di chuyển các phần tử sang mảng mới, rồi giải phóng mảng cũ.

```mermaid
flowchart TD
    A[Thêm một phần tử] --> B{Còn ô trống?}
    B -->|Có| C[Ghi vào ô kế tiếp]
    B -->|Không| D[Cấp phát vùng chứa lớn hơn]
    D --> E[Sao chép hoặc di chuyển phần tử]
    E --> F[Thu hồi vùng cũ]
    F --> C
```

Việc thêm cuối khi còn chỗ thường `O(1)`; lần mở rộng có thể mất `O(n)` để di chuyển `n` phần tử. Nếu capacity tăng theo hệ số cố định lớn hơn 1, chi phí nhiều lần mở rộng được phân bổ trên chuỗi thao tác, nên **thêm cuối có thời gian amortized `O(1)`**. Điều này không có nghĩa mọi lần thêm đều tốn cùng một số bước.

Với vùng chứa cũ `c_old` ô và vùng mới `c_new` ô, một số cách mở rộng tạm thời phải giữ cả hai vùng:

\[
M_{\text{peak-storage}} \approx (c_{old} + c_{new}) \times s
\]

Ví dụ, mảng chứa giá trị 8 byte vừa đầy ở `100.000` ô và chuyển sang `150.000` ô:

| Giai đoạn | Vùng chứa được cấp phát |
| --- | --- |
| Trước resize | `100.000 × 8 = 800.000` byte |
| Sau resize, đã bỏ vùng cũ | `150.000 × 8 = 1.200.000` byte |
| Đỉnh nếu cả hai cùng tồn tại trong lúc chuyển | `(100.000 + 150.000) × 8 = 2.000.000` byte |

Đây chỉ là **đỉnh bộ nhớ của hai vùng chứa**, chưa tính header, đối tượng được trỏ đến hoặc bộ đệm khác. Một số thư viện/allocator có thể mở rộng tại chỗ; một số cần di chuyển toàn bộ vùng. Không được giả định sẽ luôn có hay luôn không có bản sao cùng lúc.

### Chọn hệ số tăng capacity

| Chiến lược | Lợi ích tiềm năng | Chi phí tiềm năng |
| --- | --- | --- |
| Tăng từng lượng cố định | Ít ô trống dư khi dữ liệu nhỏ | Có thể phải cấp phát và sao chép quá nhiều khi số phần tử lớn |
| Tăng theo hệ số vừa phải, chẳng hạn `1,5×` | Cân bằng dự phòng và số lần mở rộng | Vẫn có lần sao chép và đỉnh RAM khi resize |
| Tăng mạnh, chẳng hạn `2×` | Ít lần mở rộng hơn trong nhiều kịch bản | Có thể giữ nhiều sức chứa chưa dùng ngay sau khi mở rộng |
| Biết trước nhu cầu rồi `reserve` | Giảm mở rộng trong giai đoạn nạp dữ liệu | Có thể cấp phát dư nếu dự đoán quá cao |

Hệ số và công thức tăng thực tế là **chi tiết triển khai** của từng container. Ngoài ra, thu hẹp capacity sau khi xóa liên tục cũng có thể gây cấp phát lặp đi lặp lại nếu chính sách thu hẹp quá nhạy.

## 6. Đo bộ nhớ trong chương trình thực tế

### 6.1. Phân biệt số đo *shallow* và *deep*

- **Shallow size**: kích thước trực tiếp của một đối tượng/container, thường bao gồm phần lưu tham chiếu của chính container nhưng chưa tính toàn bộ đối tượng mà nó trỏ tới.
- **Deep/retained size**: chi phí đối tượng và phần dữ liệu liên quan theo một quy tắc sở hữu rõ ràng. Phải tránh đếm hai lần nếu nhiều container cùng trỏ đến một đối tượng.
- **Peak memory**: mức cao nhất trong khoảng đo; hữu ích khi xây bảng băm, resize hoặc tạo chỉ mục tạm.
- **RSS/process memory**: bộ nhớ resident của quá trình theo hệ điều hành; có thể bao gồm dữ liệu và vùng runtime khác mà phép đo từng đối tượng không phản ánh.

Một phép đo đáng tin cần nêu **ngôn ngữ, runtime/phiên bản, kiến trúc, kích cỡ phần tử và kiểu dữ liệu**, và sử dụng cùng khối lượng công việc cho các phương án.

### 6.2. Ví dụ Python: quan sát vùng nhớ của `list`

Trong CPython, `sys.getsizeof()` thường cho thấy kích thước trực tiếp của đối tượng `list`, kể cả phần lưu các tham chiếu đến phần tử, **nhưng không tự cộng toàn bộ kích thước các đối tượng `int`** bên trong:

```python
import sys

values = []
previous_size = sys.getsizeof(values)

for number in range(1, 101):
    values.append(number)
    current_size = sys.getsizeof(values)
    if current_size != previous_size:
        print(f"so_phan_tu={len(values):3d}; shallow_bytes={current_size}")
        previous_size = current_size

print("Shallow size cuoi:", sys.getsizeof(values))
```

Bạn sẽ thường thấy kích thước thay đổi theo **bậc** thay vì tăng đúng một lượng cố định mỗi lần thêm, do runtime có chính sách cấp phát dự phòng. Không nên ghi cứng kết quả byte vì chúng có thể thay đổi theo phiên bản Python và nền tảng.

Để quan sát lượng cấp phát trong một đoạn chương trình Python, có thể dùng `tracemalloc`:

```python
import sys
import tracemalloc

def measure(builder):
    tracemalloc.start()
    data = builder()
    current, peak = tracemalloc.get_traced_memory()
    shallow = sys.getsizeof(data)
    tracemalloc.stop()
    return {"shallow_bytes": shallow, "current_bytes": current, "peak_bytes": peak}

print("list:", measure(lambda: list(range(10_000))))
print("set: ", measure(lambda: set(range(10_000))))
```

`tracemalloc` chỉ phản ánh các cấp phát được cơ chế theo dõi của Python ghi nhận trong phạm vi đo; **không đồng nghĩa với tổng RAM resident của toàn bộ tiến trình**. `sys.getsizeof` và `tracemalloc` có mục đích đo khác nhau, vì vậy không thể cộng các kết quả lại để suy ra tổng bộ nhớ.

Muốn so sánh khách quan, hãy chạy nhiều lần với đầu vào tương đương, đo cả trạng thái ổn định và đỉnh cấp phát, và ghi rõ liệu cấu trúc mới có giữ tham chiếu đến dữ liệu đã tồn tại từ trước hay không.

## 7. Tình huống lựa chọn: khi byte và thời gian cùng quan trọng

**Tình huống A — Lưu hàng triệu mã định danh, đọc theo chỉ số thường xuyên.** Nếu định danh có kích cỡ cố định, mảng giá trị liên tục hoặc container chuyên biệt có thể tiết kiệm RAM và thuận lợi cho việc duyệt. Danh sách liên kết thêm con trỏ và thường tạo nhiều lần cấp phát; lợi ích chèn/xóa tại nút đã biết có thể không bù được chi phí này.

**Tình huống B — Hệ thống cần tra khóa cực nhanh.** Bảng băm dùng các ô dự phòng và có thể cần rehash, nhưng hỗ trợ tra cứu kỳ vọng `O(1)`. Nếu số khóa tăng mạnh, phải tính thêm **bộ nhớ đỉnh khi mở rộng**. Nếu việc duy trì thứ tự khóa cũng bắt buộc, cây tìm kiếm cân bằng có thể phù hợp hơn dù dùng con trỏ và metadata mỗi nút.

**Tình huống C — Hàng đợi xử lý tác vụ liên tục.** Queue vòng trên mảng tận dụng lại các ô khi lấy tác vụ ra, tránh cấp phát một nút riêng cho mỗi phần tử trong các cách cài đặt thông thường. Nếu cần **ưu tiên theo độ quan trọng** thay vì FIFO, binary heap lưu trên mảng có thể phù hợp dù thao tác thêm/lấy là `O(log n)`.

**Tình huống D — Duyệt đồ thị nhiều đỉnh, ít cạnh.** Danh sách kề dùng bộ nhớ tăng theo `V + E` và cho BFS/DFS hiệu quả. Tuy nhiên, ngoài cấu trúc lưu cạnh còn có `visited`, queue/stack và các chỉ mục tạm, có thể chiếm `O(V)` bộ nhớ bổ sung. Đo lượng RAM cuối cùng phải tính cả các phần ấy.

### Checklist trước khi chọn cấu trúc

1. **Bất biến và thao tác:** cần truy cập bằng chỉ số, tra khóa, FIFO/LIFO, lấy min/max, giữ thứ tự hay duyệt cạnh?
2. **Kiểu phần tử:** lưu giá trị trực tiếp hay tham chiếu đến đối tượng? Có chia sẻ đối tượng giữa nhiều container không?
3. **Dung lượng thật:** số phần tử tối đa `n`, sức chứa `c`, số đỉnh `V`, số cạnh `E`, hệ số tải `α` là bao nhiêu?
4. **Chi phí phụ:** mỗi nút/bucket phải có bao nhiêu con trỏ, header, cờ trạng thái và byte căn chỉnh?
5. **Mẫu cấp phát:** cấp phát theo lô hay theo từng nút? Có resize, rehash, sao chép hoặc giữ bộ nhớ pool dư không?
6. **Giới hạn hệ thống:** RAM ổn định và **RAM đỉnh** có cùng đạt yêu cầu không? Có vấn đề độ trễ do allocator, cache miss hoặc GC không?
7. **Đo lại:** sử dụng dữ liệu và tải đại diện để kiểm tra dự đoán trước khi tối ưu quá sớm.

## 8. Các sai lầm cần tránh

- **Đọc `O(n)` thành `n` byte:** ký hiệu tiệm cận không cho biết số byte trên phần tử.
- **Nhầm capacity với size:** mảng có `size = 100` vẫn có thể đã cấp phát nhiều hơn 100 ô.
- **Chỉ đếm payload:** bỏ quên liên kết, header, padding, bucket trống và metadata cân bằng cây.
- **Cho rằng một đối tượng là một lần cấp phát:** container có thể cấp phát theo lô, đối tượng có thể dùng chung vùng nhớ, hoặc runtime có cơ chế riêng.
- **Bỏ qua bộ nhớ đỉnh:** cấu trúc đã ổn định có thể vừa đủ RAM nhưng thất bại khi resize/rehash.
- **Dùng `sys.getsizeof(list)` làm tổng RAM của `list[int]`:** phép đo nông không tính toàn bộ đối tượng được tham chiếu.
- **Tối ưu chỉ theo số byte:** một cấu trúc tiết kiệm RAM nhưng truy cập chậm hoặc phức tạp khi giữ bất biến có thể không phù hợp toàn hệ thống.

## 9. Tự kiểm tra kiến thức

1. Trong mô hình giá trị và con trỏ đều 8 byte, một nút danh sách liên kết đôi chứa giá trị, `prev` và `next` có ít nhất bao nhiêu byte trường? Vì sao số này chưa phải chi phí thực tế khi chạy?
2. Mảng động có `size = 80.000`, `capacity = 100.000`, mỗi ô 8 byte. Hãy tính số byte vùng chứa, số byte cho ô dự phòng và byte vùng chứa trên mỗi phần tử hợp lệ.
3. Bảng băm có `n = 600`, `m = 1.200`. Hệ số tải `α` bằng bao nhiêu? Tăng `α` có thể ảnh hưởng gì đến bộ nhớ và tra cứu?
4. Khi một mảng đầy 10.000 ô và cần tạo vùng mới 15.000 ô, vì sao mức RAM đỉnh có thể lớn hơn tổng bộ nhớ sau khi resize?
5. Một đội phát triển dùng Python `list[int]` và muốn biết toàn bộ RAM đã dùng. Vì sao kết quả `sys.getsizeof(list)` chưa đủ? Nên kết hợp những quan sát nào?
6. Với đồ thị thưa, danh sách kề thường tiết kiệm RAM hơn ma trận kề. Khi nào ma trận kề vẫn có thể là lựa chọn hợp lý?

**Điểm cần nhớ:** đánh giá bộ nhớ của cấu trúc dữ liệu phải đi từ **byte của dữ liệu**, đến **byte quản lý trên mỗi phần tử**, **sức chứa dự phòng**, **chi phí cấp phát**, rồi đến **bộ nhớ đỉnh** lúc thao tác. Kết hợp những ước lượng đó với bất biến, thời gian thao tác và phép đo thực tế để lựa chọn cấu trúc phù hợp.
