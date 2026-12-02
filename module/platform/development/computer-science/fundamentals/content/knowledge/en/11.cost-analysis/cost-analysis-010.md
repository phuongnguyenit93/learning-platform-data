# Chi phí I/O, truyền dữ liệu và giới hạn của mô hình chỉ đếm CPU

Hai chương trình đều có độ phức tạp thời gian `O(n)` không có nghĩa chúng chạy nhanh như nhau. Một chương trình quét một triệu phần tử trong bộ nhớ có thể hoàn tất tương đối nhanh; chương trình khác cũng xử lý một triệu phần tử nhưng phải gọi cơ sở dữ liệu hoặc gửi yêu cầu mạng cho từng phần tử có thể tốn thời gian lớn hơn rất nhiều. Trong trường hợp thứ hai, phép cộng hay so sánh trên CPU có thể chỉ chiếm một phần rất nhỏ tổng thời gian.

Đó là lý do khi *phân tích chi phí* của thuật toán, ta phải nhìn vượt ra ngoài số phép toán CPU. Chương trình còn phải **đọc, ghi, di chuyển, chờ và đồng bộ dữ liệu** giữa các tầng: cache, RAM, ổ lưu trữ, hệ điều hành, cơ sở dữ liệu, mạng nội bộ, Internet và dịch vụ từ xa.

Trong nền tảng khoa học máy tính, bài này nối phân tích thuật toán và cấu trúc dữ liệu với cách chương trình vận hành trên hệ điều hành, mạng và cơ sở dữ liệu. Mục tiêu là hiểu **khi nào mô hình `O(n)` chưa đủ để dự đoán thời gian**, biết xây dựng một mô hình chi phí phù hợp, ước lượng độ lớn và chọn giải pháp dựa trên phép đo thay vì trực giác.

## 1. Mô hình chỉ đếm CPU nói gì — và chưa nói gì?

Trong phân tích thuật toán nhập môn, ta thường chọn một kích thước đầu vào `n` rồi đếm các phép toán cơ bản. Ví dụ:

```python
def sum_values(values: list[int]) -> int:
    total = 0
    for value in values:
        total += value
    return total
```

Nếu mỗi phép đọc phần tử và cộng được xem là chi phí hằng số, hàm có:

\[
T_{\mathrm{CPU}}(n)=\Theta(n).
\]

Mô hình này trả lời một câu hỏi hữu ích: **số bước xử lý tăng theo kích thước đầu vào thế nào?** Nó giúp phân biệt thuật toán tuyến tính với thuật toán bình phương, logarit hoặc các dạng tăng trưởng khác.

Tuy nhiên, nó không tự trả lời:

- Dữ liệu đã nằm trong RAM, trong cache hay phải đọc từ ổ đĩa?
- Có bao nhiêu yêu cầu I/O riêng lẻ và chúng mất bao lâu để phản hồi?
- Truyền bao nhiêu byte qua mạng, với bao nhiêu lượt yêu cầu–phản hồi?
- Chương trình có phải đợi khóa, đợi cơ sở dữ liệu hoặc xếp hàng trước một dịch vụ?
- CPU và I/O có thể chạy chồng lấp hay bắt buộc chờ tuần tự?
- Bộ nhớ có đủ chứa dữ liệu hay hệ điều hành phải hoán trang?

Độ phức tạp tiệm cận như `O(n)` còn **ẩn hệ số và các chi phí phụ thuộc môi trường**. Một thao tác đọc từ RAM và một truy vấn từ xa đều có thể bị xem là “một bước” trong những mô hình quá đơn giản, nhưng thời gian thực của chúng không cùng quy mô.

### Cần phân biệt ba đại lượng

| Đại lượng | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **CPU time** | CPU đã thực sự chạy chỉ thị trong bao lâu? | Thời gian tính tổng, mã hóa, giải nén |
| **Elapsed / wall-clock time** | Từ lúc bắt đầu đến lúc hoàn thành, người dùng chờ bao lâu? | Có cả chờ I/O, khóa, mạng và hàng đợi |
| **Resource usage** | Dùng bao nhiêu tài nguyên? | Số byte đọc/ghi, lưu lượng mạng, số truy vấn, RAM, CPU-seconds |

Một tác vụ có thể dùng rất ít CPU nhưng wall-clock time lớn vì thường xuyên chờ thiết bị hoặc dịch vụ khác. Ngược lại, tác vụ chạy song song trên nhiều lõi có thể sử dụng tổng CPU time lớn hơn wall-clock time.

**Kết luận quan trọng:** ký hiệu Big O không sai. Vấn đề là phải **chọn mô hình chi phí phù hợp với câu hỏi và môi trường**, thay vì áp dụng mô hình thao tác CPU như thể mọi phép truy cập dữ liệu đều có giá như nhau.

## 2. I/O là gì và vì sao nó có chi phí riêng?

**Input/Output (I/O)** bao gồm các hoạt động lấy dữ liệu từ hoặc đưa dữ liệu tới những thành phần ngoài bộ xử lý đang thực hiện phép tính. Trong các ứng dụng thường gặp:

- **File I/O:** đọc/ghi tệp qua hệ điều hành và hệ thống tệp.
- **Storage I/O:** truy cập SSD, HDD hoặc các thiết bị lưu trữ khác.
- **Network I/O:** gửi và nhận dữ liệu qua socket, HTTP, RPC hay giao thức khác.
- **Database I/O:** thực hiện truy vấn, đọc trang dữ liệu và chuyển kết quả giữa database và ứng dụng.
- **Device I/O:** nhận dữ liệu cảm biến, thiết bị ngoại vi hoặc giao tiếp phần cứng.

Ở mức hệ thống, một lời gọi `read()` không nhất thiết tạo một lần đọc vật lý từ ổ đĩa: dữ liệu có thể đã ở **page cache** của hệ điều hành. Tương tự, gửi dữ liệu qua socket có thể chỉ là đưa vào bộ đệm mạng, còn việc truyền và được bên nhận xử lý diễn ra sau đó.

### Mô hình chi phí đơn giản của một thao tác truyền

Một ước lượng ban đầu cho một đợt đọc hoặc truyền dữ liệu có thể viết:

\[
T_{\mathrm{transfer}}\approx L+\frac{S}{R},
\]

trong đó:

- `L`: độ trễ cố định hoặc thời gian khởi động của thao tác (giây);
- `S`: số byte cần truyền;
- `R`: tốc độ truyền hữu ích (byte/giây).

Đây là **mô hình giản lược**, hữu ích để nhìn ra hai thành phần khác nhau: **chi phí mỗi lần yêu cầu** và **chi phí theo lượng dữ liệu**. Trong thực tế, độ trễ có thể biến thiên, hiệu năng thay đổi theo kích thước khối, tranh chấp tài nguyên và đặc tính thiết bị.

Ví dụ minh họa giả định một thao tác truyền có độ trễ khởi động 5 ms và tốc độ hữu ích 100 MB/s. Với 1 MB thập phân:

\[
T\approx0{,}005+\frac{1\,000\,000}{100\,000\,000}
=0{,}015\ \mathrm{s}.
\]

Tức khoảng **15 ms** theo mô hình giả định. Nếu cùng 1 MB được chia thành **1.000 lần truyền tuần tự** và lần nào cũng chịu 5 ms khởi động, riêng phần độ trễ đã là khoảng **5 giây**, dù tổng số byte không đổi. Không nên áp dụng các số giả định này như thông số cam kết của một thiết bị cụ thể.

### Độ trễ và băng thông không phải một

| Khái niệm | Đơn vị | Đo điều gì? |
| --- | --- | --- |
| **Latency** | ms hoặc s | Thời gian chờ để một thao tác bắt đầu có kết quả hoặc hoàn thành |
| **Bandwidth / throughput theo byte** | MB/s, GB/s | Lượng dữ liệu truyền được trên một đơn vị thời gian |
| **IOPS** | thao tác I/O/giây | Số thao tác I/O hoàn tất mỗi giây theo loại tải |
| **Request rate** | request/giây | Số yêu cầu được phục vụ mỗi giây |
| **CPU utilization** | % | Tỷ lệ thời gian tài nguyên CPU bận, theo cách đo cụ thể |

Một hệ thống có băng thông cao nhưng độ trễ của mỗi yêu cầu cũng có thể cao; một thiết bị có IOPS cao với khối nhỏ chưa chắc truyền tệp lớn nhanh hơn thiết bị tối ưu cho khối tuần tự.

## 3. Chi phí chờ đợi, truyền dữ liệu và xử lý có thể chồng lấp

Một phép cộng sơ bộ thường được dùng khi các công đoạn **nối tiếp hoàn toàn**:

\[
T_{\mathrm{total}}\approx
T_{\mathrm{read}}+
T_{\mathrm{CPU}}+
T_{\mathrm{write}}.
\]

Nếu chương trình đọc một tệp, chờ hoàn toàn, rồi xử lý xong, rồi mới ghi kết quả, mô hình tổng này có thể khá sát.

Nhưng khi có **pipeline**, CPU có thể xử lý khối dữ liệu thứ nhất trong lúc thiết bị đọc khối thứ hai. Khi đó không được cộng mọi thời gian riêng lẻ như thể chúng diễn ra tuần tự.

```mermaid
flowchart LR
    A["Đọc khối 1"] --> B["Xử lý khối 1"] --> C["Ghi kết quả khối 1"]
    D["Đọc khối 2"] --> E["Xử lý khối 2"] --> F["Ghi kết quả khối 2"]
    G["Đọc khối 3"] --> H["Xử lý khối 3"] --> I["Ghi kết quả khối 3"]
```

Sơ đồ thể hiện các bước logic của từng khối; với pipeline thực tế, các bước thuộc **những khối khác nhau** có thể chồng lấp theo thời gian nếu thiết bị, bộ đệm và chương trình cho phép.

Nếu phải xử lý `D` byte, tốc độ đầu vào hữu ích là `R_{\mathrm{in}}`, tốc độ xử lý CPU tương đương `R_{\mathrm{CPU}}` và tốc độ đầu ra `R_{\mathrm{out}}`, thì trong mô hình pipeline liên tục lý tưởng, tốc độ thông lượng ổn định thường bị giới hạn bởi **công đoạn chậm nhất**:

\[
R_{\mathrm{pipeline}}\lesssim
\min(R_{\mathrm{in}},R_{\mathrm{CPU}},R_{\mathrm{out}}).
\]

Giới hạn này chưa tính thời gian làm đầy/xả pipeline và chi phí điều phối. Nếu tài nguyên bị chia sẻ hoặc các công đoạn không thể chồng lấp, thông lượng thực còn thấp hơn.

**Phân biệt:** Tổng lượng **CPU-seconds** và **I/O-seconds** có thể có ích để tính chi phí tài nguyên, nhưng không được dùng phép cộng máy móc đó để dự báo **thời gian người dùng chờ** khi có nhiều thao tác chạy đồng thời.

## 4. Tầng bộ nhớ và tính cục bộ của truy cập

Một chương trình thường thao tác với dữ liệu qua nhiều tầng:

```text
Thanh ghi CPU
    ↓
Cache CPU (L1 / L2 / L3 theo kiến trúc)
    ↓
RAM
    ↓
Page cache / bộ đệm hệ điều hành và tầng lưu trữ
    ↓
SSD / HDD / lưu trữ từ xa
    ↓
Dịch vụ hoặc cơ sở dữ liệu qua mạng
```

Đây là sơ đồ khái niệm, không phải mọi hệ thống đều có cùng thứ tự hay cấu hình tầng. Khi dữ liệu không sẵn ở một tầng gần CPU, chương trình có thể phải lấy từ tầng xa hơn, chịu thêm **độ trễ và lưu lượng**.

### Tính cục bộ không gian và thời gian

- **Spatial locality (cục bộ không gian):** truy cập các vị trí gần nhau. Ví dụ duyệt mảng liên tiếp có thể sử dụng hiệu quả cache line hoặc đọc tệp theo khối.
- **Temporal locality (cục bộ thời gian):** truy cập lại dữ liệu vừa dùng. Ví dụ một bảng tra cứu nhỏ được gọi nhiều lần có thể thường xuyên nằm trong cache.

Xét hai thuật toán cùng đọc `n` phần tử nhưng theo thứ tự khác:

```python
def sequential_sum(values):
    total = 0
    for value in values:
        total += value
    return total


def indexed_sum(values, indices):
    total = 0
    for i in indices:
        total += values[i]
    return total
```

Nếu `indices` chứa mọi vị trí đúng một lần nhưng theo thứ tự rất phân tán, cả hai hàm đều có `\Theta(n)` phép cộng và đọc theo mô hình RAM đơn giản. Tuy nhiên, hàm thứ hai có thể gây **nhiều cache miss hơn** trên dữ liệu đủ lớn và quy mô truy cập phù hợp, làm thời gian thực lớn hơn.

Không phải mọi truy cập ngẫu nhiên đều chậm: dữ liệu nhỏ nằm trọn trong cache có thể ít khác biệt. Vì vậy, muốn so sánh phải xét **kích thước dữ liệu, cách bố trí bộ nhớ, kiểu thiết bị và phép đo**.

### Cấu trúc dữ liệu ảnh hưởng đến số lần di chuyển

Mảng liên tiếp thuận tiện cho duyệt tuyến tính; danh sách liên kết phải đi qua con trỏ và có thể kém cục bộ hơn nếu các nút rải rác. Một thuật toán có ít phép so sánh hơn chưa chắc nhanh hơn nếu đổi lại phải thực hiện nhiều truy cập bộ nhớ phân tán.

Trong cơ sở dữ liệu, chỉ mục giúp giảm lượng dữ liệu cần xét về mặt logic, nhưng một lượng lớn lần truy cập ngẫu nhiên vẫn có thể tốn kém hơn quét tuần tự trong một số tải và khi cần trả về tỷ lệ lớn các bản ghi.

## 5. Mô hình I/O theo khối và phân tích dữ liệu lớn

Khi dữ liệu lớn hơn bộ nhớ khả dụng, một mô hình hữu ích là **external-memory / I/O model**. Thay vì coi mỗi lần đọc một phần tử là một chi phí như nhau, mô hình chú ý:

- `N`: số phần tử cần xử lý;
- `B`: số phần tử chứa trong một **khối truyền** giữa bộ nhớ chậm và nhanh;
- `M`: số phần tử có thể chứa trong bộ nhớ nhanh;
- chi phí chính: **số lần truyền khối (block transfers)**.

Với các giả định tiêu chuẩn như dữ liệu ban đầu ở bộ nhớ chậm, một lần đọc khối đem tối đa `B` phần tử vào bộ nhớ nhanh. Quét tuần tự `N` phần tử cần ít nhất cỡ:

\[
\boxed{\Theta\left(\left\lceil\frac{N}{B}\right\rceil\right)}
\]

lượt đọc khối trong một lần quét mà không có dữ liệu sẵn trong cache. Ký hiệu này không trực tiếp cho biết số mili giây, vì thời gian của một khối còn phụ thuộc thiết bị và hình thức truy cập.

### Ví dụ tính số khối

Giả sử 1.000.000 bản ghi, mỗi bản ghi 100 byte, được lưu liên tục và khối truyền hữu ích chứa đúng 100 bản ghi. Khi quét toàn bộ:

\[
\frac{1\,000\,000}{100}=10\,000\ \text{khối}.
\]

Nếu mỗi bản ghi lại được đọc bằng một thao tác độc lập không tận dụng khối hoặc cache, hệ thống có thể phát sinh nhiều thao tác hơn đáng kể. Trong thực tế, một trang cơ sở dữ liệu hoặc khối hệ thống tệp còn chứa metadata, bản ghi có độ dài biến đổi và các yếu tố khác; ví dụ trên chỉ nhằm phân biệt **số bản ghi** với **số khối I/O**.

### Tìm kiếm và sắp xếp trong bộ nhớ ngoài

Trong RAM, tìm kiếm nhị phân trên mảng `N` phần tử có `O(\log N)` lần so sánh. Nhưng nếu phần tử phải đọc từ các khối lưu trữ, mỗi bước có thể dẫn tới một truy cập I/O khác. Một cấu trúc như **B-tree/B+tree** tận dụng **nhiều khóa trong một nút/trang** để giảm số tầng truy cập:

\[
O(\log_B N)
\]

lượt truyền khối trong một mô hình lý tưởng thích hợp, bỏ qua các hằng số và chi tiết kích thước nút. Với truy vấn trả nhiều kết quả liên tiếp, còn có chi phí đọc các trang chứa kết quả.

Trong mô hình bộ nhớ ngoài với `M` đủ lớn so với `B` và các giả định tiêu chuẩn, độ phức tạp I/O của sắp xếp so sánh tổng quát thường được biểu diễn:

\[
\Theta\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right)
\]

cho miền `N` lớn hơn bộ nhớ nhanh, cùng các điều kiện kỹ thuật của mô hình. Công thức cho thấy việc sắp xếp dữ liệu lớn phụ thuộc **số lần quét và trộn khối**, không chỉ số phép so sánh CPU `O(N\log N)`.

**Điểm cần nhớ:** số khối đọc/ghi là một *mô hình khác* của chi phí. Nó không phủ định phân tích CPU mà bổ sung một góc nhìn thích hợp khi **di chuyển dữ liệu đắt hơn xử lý dữ liệu**.

## 6. File I/O: số lần gọi và kích thước mỗi lần đọc

Giả sử cần xử lý một tệp 200 MB. Có hai hướng triển khai:

1. Đọc từng byte hoặc một số byte rất nhỏ, mỗi lần qua một API I/O.
2. Đọc theo khối lớn hơn rồi xử lý dữ liệu trong bộ nhớ.

Cả hai đều phải xét khoảng 200 MB dữ liệu nếu bài toán yêu cầu đọc toàn bộ tệp. Nhưng cách thứ nhất có thể tạo **rất nhiều lần gọi** và chi phí xử lý bộ đệm/điều phối hơn. Trong một số ngôn ngữ, hàm đọc theo byte đã có buffer nội bộ nên không nhất thiết tạo một syscall cho mỗi byte; cần phân biệt **lời gọi API mức cao** và **I/O thực sự xuống hệ điều hành**.

### Đọc theo khối

Ví dụ Python đọc tuần tự một tệp nhị phân, xử lý mỗi khối rồi không giữ toàn bộ dữ liệu cùng lúc:

```python
def count_zero_bytes(path: str, chunk_size: int = 1024 * 1024) -> int:
    if chunk_size <= 0:
        raise ValueError("chunk_size phải dương")

    total = 0
    with open(path, "rb") as file:
        while True:
            block = file.read(chunk_size)
            if not block:
                break
            total += block.count(b"\x00")
    return total
```

**Tính đúng:** mỗi byte của tệp được xét đúng một lần nếu nội dung tệp được giữ ổn định trong suốt quá trình đọc và `read` đáp ứng ngữ nghĩa thông thường của file object. Kết quả là số byte có giá trị 0 trong tệp.

**Chi phí CPU:** xét mỗi byte, khoảng `O(S)` với `S` là kích thước tệp tính bằng byte.

**Bộ nhớ phụ:** khoảng `O(C)` byte cho khối đọc có kích thước `C`, không phải `O(S)`.

**Số lần đọc ở mức API:** khoảng `\lceil S/C\rceil+1`, tính cả lần đọc cuối phát hiện EOF nếu tệp không đổi và mỗi lần đọc thông thường lấy đủ khối, trừ khối cuối.

**Chi phí lưu trữ thực:** phụ thuộc cache, hệ thống tệp, thiết bị, độ phân mảnh và chiến lược đọc trước (*readahead*). Không thể lấy số lần gọi `read` nhân với độ trễ ổ đĩa để suy ra thời gian chính xác.

### Cân bằng kích thước khối

Kích thước `C` quá nhỏ có thể tăng chi phí gọi hàm và điều phối; `C` quá lớn có thể làm tăng bộ nhớ đỉnh, độ trễ trước khi xử lý khối đầu tiên hoặc số dữ liệu phải đọc thừa khi chỉ cần một phần nhỏ. Lựa chọn còn phụ thuộc vào yêu cầu parser, tính liên tục của dữ liệu, bộ đệm bên dưới và giới hạn tài nguyên.

Đối với tệp văn bản UTF-8, **không thể tự ý cắt chuỗi theo byte rồi giải mã từng khối độc lập** nếu ranh giới khối nằm giữa một ký tự nhiều byte. Khi xử lý văn bản theo khối, cần giải mã tăng dần (*incremental decoder*) hoặc dùng file object văn bản với xử lý mã hóa phù hợp.

### Ghi dữ liệu, flush và độ bền

Một lệnh ghi có thể kết thúc khi dữ liệu mới được chép vào **bộ đệm ứng dụng hoặc page cache**, chứ chưa chắc đã được ghi bền vững xuống thiết bị lưu trữ. Các bước như `flush` và đồng bộ với lưu trữ (*fsync* hoặc cơ chế tương ứng) có ý nghĩa khác nhau:

- **Flush bộ đệm ứng dụng** thường đẩy dữ liệu xuống tầng bên dưới, không đồng nghĩa hoàn tất ghi vật lý.
- **Đồng bộ bền vững** yêu cầu cơ chế có hỗ trợ từ hệ điều hành, hệ thống tệp và thiết bị; tính bảo đảm phụ thuộc nền tảng và phạm vi đồng bộ.
- **Transaction của cơ sở dữ liệu** còn liên quan thứ tự nhật ký, cam kết và khả năng khôi phục sau lỗi.

Do đó “thời gian ghi” cần được đặc tả: đo tới lúc `write` trả về, tới lúc `flush` xong, hay tới lúc dữ liệu được bảo đảm bền vững theo hợp đồng? Các mốc này không giống nhau.

## 7. Cơ sở dữ liệu: một truy vấn đắt đến đâu?

Xét nhu cầu hiển thị 1.000 bài viết cùng tên tác giả. Hai cách phổ biến:

**Cách A — N+1 query:**

1. Lấy danh sách 1.000 bài viết bằng một truy vấn.
2. Với từng bài, gửi thêm một truy vấn lấy thông tin tác giả.

Tổng cộng có thể là **1.001 truy vấn**, nhiều truy vấn phải đợi kết quả truy vấn trước hoặc chạy qua một pool giới hạn.

**Cách B — ghép dữ liệu một lần:**

```sql
SELECT p.id, p.title, a.name AS author_name
FROM posts AS p
JOIN authors AS a ON a.id = p.author_id
WHERE p.published = TRUE;
```

Một truy vấn `JOIN` có thể cho cơ sở dữ liệu tối ưu kế hoạch đọc và trả kết quả theo lô. Tuy nhiên, không phải mọi phép `JOIN` đều rẻ hơn mọi chiến lược truy vấn khác: cardinality, chỉ mục, bộ nhớ và kích thước kết quả quyết định chi phí thực.

### Mô hình chi phí N+1 đơn giản

Giả sử mỗi lượt trao đổi với cơ sở dữ liệu mất trung bình **4 ms overhead** trước khi tính chi phí chuyển dữ liệu và xử lý truy vấn, và các lượt phải chờ tuần tự:

\[
1\,001\times4\ \mathrm{ms}=4{,}004\ \mathrm{s}.
\]

Riêng phần overhead đã vào khoảng **4 giây**. Đây là số giả định để thấy hiệu ứng nhân lên, không phải độ trễ mặc định của mọi cơ sở dữ liệu.

Nếu dùng một truy vấn duy nhất, số lượt trao đổi ứng dụng–database có thể giảm mạnh; tuy nhiên lượng byte kết quả, chi phí thực thi `JOIN`, tạo đối tượng ở ứng dụng và khả năng bộ nhớ vẫn phải được đo.

### Nhiều byte ít request hay ít byte nhiều request?

Một truy vấn trả mọi cột của mọi bản ghi có thể giảm số round trip nhưng truyền rất nhiều dữ liệu không cần thiết. Một truy vấn chọn chính xác vài cột có thể tốt hơn:

```sql
-- Chỉ lấy những cột phục vụ màn hình:
SELECT id, title, created_at
FROM posts
WHERE published = TRUE
ORDER BY created_at DESC
LIMIT 50;
```

**Projection** (chỉ lấy cột cần dùng) và **selection/filter pushdown** (lọc dữ liệu gần nơi lưu trữ) có thể giảm lượng dữ liệu di chuyển. Nhưng độ hiệu quả còn phụ thuộc chỉ mục, kế hoạch truy vấn và kiểu lưu trữ (theo hàng, theo cột, ...).

### Chi phí truy vấn khác chi phí truyền kết quả

Thời gian của truy vấn có thể bao gồm:

| Thành phần | Ví dụ |
| --- | --- |
| Phân tích và lập kế hoạch | Parse SQL, chọn kế hoạch thực thi |
| Đọc dữ liệu | Truy cập trang chỉ mục/trang bảng, cache miss |
| Tính toán | Lọc, ghép, sắp xếp, tổng hợp |
| Khóa và cạnh tranh | Đợi transaction khác hoặc tài nguyên của máy chủ |
| Chuyển dữ liệu | Mã hóa dòng kết quả và truyền qua mạng |
| Ứng dụng xử lý | Giải mã, tạo đối tượng, kiểm tra và hiển thị |

Nếu công cụ giám sát cho thấy truy vấn chạy 20 ms trên database nhưng HTTP API mất 400 ms, không thể chỉ tối ưu điều kiện `WHERE` rồi kết luận đã giải quyết độ trễ toàn hệ thống.

### Phân trang: giảm kích thước mỗi lần trả kết quả

Với danh sách rất lớn, không nên tải toàn bộ vào bộ nhớ chỉ để hiển thị 50 dòng đầu. Phân trang `LIMIT/OFFSET` và phân trang theo khóa (*keyset pagination*) có đánh đổi khác nhau:

- `OFFSET` lớn có thể khiến cơ sở dữ liệu phải đi qua hoặc bỏ nhiều dòng trước khi trả trang cần thiết, tùy kế hoạch.
- Phân trang theo khóa sử dụng thứ tự ổn định và giá trị khóa cuối trang trước để tiếp tục, thường phù hợp cho duyệt tuần tự nhiều trang.
- Dữ liệu thay đổi đồng thời có thể làm phát sinh dòng mới, dòng trùng hoặc dòng bị bỏ qua nếu không có quy ước nhất quán về ảnh chụp dữ liệu và thứ tự.

Phân trang giảm **dữ liệu mỗi lượt** nhưng không tự làm giảm tổng lượng dữ liệu nếu yêu cầu cuối cùng vẫn là xử lý mọi dòng.

## 8. Mạng: round trip, payload và thời gian đầu–cuối

Trên mạng, cần phân biệt:

- **RTT (round-trip time):** thời gian cho một lượt đi–về trong điều kiện và cách đo xác định.
- **Payload:** số byte nội dung có ích mà ứng dụng gửi/nhận.
- **Protocol overhead:** header, bắt tay, mã hóa, xác thực, kiểm tra lỗi và điều khiển truyền.
- **Throughput hữu ích:** tốc độ chuyển payload tới đích.
- **Server processing / queueing:** thời gian dịch vụ nhận và xử lý yêu cầu, có thể bao gồm hàng đợi.

Với một API đơn giản gọi tuần tự, thời gian phản hồi có thể được mô hình hóa sơ bộ:

\[
T_{\mathrm{response}}\approx
T_{\mathrm{network}}+
T_{\mathrm{server}}+
T_{\mathrm{serialization}}+
T_{\mathrm{client}}.
\]

Trong đó `T_{\mathrm{network}}` có thể chịu ảnh hưởng của RTT, kết nối, số round trip và băng thông. Đây không phải tổng cố định cho mọi giao thức; một số công đoạn có thể chồng lấp hoặc được giữ lại qua kết nối tái sử dụng.

### Ví dụ: nhiều yêu cầu nhỏ

Giả sử có 10.000 yêu cầu nối tiếp, mỗi yêu cầu chờ khoảng 30 ms cho một lượt trao đổi trước khi xét công việc khác:

\[
10\,000\times0{,}03=300\ \text{giây}.
\]

Tổng là **5 phút** chỉ vì chờ lần lượt. Nếu API cho phép xử lý theo lô 100 mục mỗi yêu cầu, số lượt giảm còn 100. Với cùng overhead giả định:

\[
100\times0{,}03=3\ \text{giây}.
\]

Con số này **chưa tính payload, xử lý server, giới hạn kích thước request và retry**. Nó minh họa lợi ích của việc giảm số round trip; không hứa thời gian thực luôn giảm đúng 100 lần.

### Ví dụ: ít request nhưng payload rất lớn

Giả sử gửi 10 MB dữ liệu thập phân qua đường truyền có tốc độ hữu ích 20 MB/s, không tính overhead và nút cổ chai khác:

\[
T_{\mathrm{bytes}}\approx\frac{10}{20}=0{,}5\ \text{giây}.
\]

Gộp tất cả thành một request có thể tiết kiệm overhead nhưng vẫn cần khoảng **nửa giây để chuyển payload** theo giả định. Nếu dữ liệu tăng lên 1 GB trên cùng đường truyền, thời gian truyền chiếm ưu thế; lúc này tối ưu số round trip không thể thay thế việc giảm byte hoặc tăng tốc truyền.

### Băng thông–độ trễ (bandwidth–delay product)

Đường truyền có tốc độ cao nhưng RTT lớn có thể cần **nhiều dữ liệu đang trên đường truyền** để dùng hết băng thông. Tích:

\[
\mathrm{BDP}=R\times RTT
\]

ước lượng lượng dữ liệu đang truyền cần thiết trong một cửa sổ có độ dài RTT, với các giả định thích hợp.

Ví dụ `R=100` MB/s (thập phân) và RTT = 40 ms:

\[
\mathrm{BDP}=100\times0{,}04=4\ \mathrm{MB}.
\]

Đây không phải “4 MB phải nằm trong RAM” theo một quy định bất biến. Nó là chỉ báo về **lượng dữ liệu đang in flight** để lấp đầy đường truyền trong mô hình đơn giản, chịu ảnh hưởng của cơ chế điều khiển luồng, tắc nghẽn, giao thức và hệ điều hành.

### Song song có thể che độ trễ, nhưng không xóa chi phí

Gửi một số yêu cầu độc lập đồng thời có thể giảm **wall-clock time** so với chờ từng yêu cầu. Nhưng:

- tổng byte vẫn phải được truyền;
- tổng công việc ở server không tự giảm;
- giới hạn kết nối, rate limit và pool có thể tạo hàng đợi;
- tăng đồng thời quá mức có thể gây nghẽn, tăng lỗi và retry.

Một hệ thống tốt lựa chọn **mức đồng thời có giới hạn**, batching phù hợp và cơ chế backpressure thay vì tạo vô hạn tác vụ.

## 9. Tuần tự hóa, nén và chi phí di chuyển dữ liệu

Khi ứng dụng chuyển dữ liệu qua mạng hoặc lưu vào tệp, dữ liệu thường phải đi qua:

```mermaid
flowchart LR
    A["Đối tượng trong bộ nhớ"] --> B["Tuần tự hóa / mã hóa"]
    B --> C["Nén nếu phù hợp"]
    C --> D["Truyền hoặc lưu trữ"]
    D --> E["Giải nén"]
    E --> F["Giải mã thành dữ liệu sử dụng"]
```

Mỗi bước có chi phí và ảnh hưởng tới tính đúng.

**Tuần tự hóa (serialization)** chuyển cấu trúc nội bộ thành định dạng như JSON, Protobuf hoặc bản ghi nhị phân. JSON dễ đọc và phổ biến nhưng có thể chứa nhiều byte để biểu diễn tên trường, chữ số thập phân và ký tự điều khiển. Định dạng nhị phân có thể gọn hơn trong một số bài toán, nhưng vẫn cần schema, tương thích phiên bản và xử lý dữ liệu sai.

**Nén (compression)** giảm số byte truyền hoặc lưu nếu dữ liệu có cấu trúc dễ nén. Nhưng nén tốn CPU, đôi khi bộ nhớ, và có thể thêm độ trễ trước khi khối dữ liệu sẵn sàng gửi.

### Khi nào nén đáng giá?

Giả sử payload gốc kích thước `S` byte, nén còn tỉ lệ `rS` (với `0<r<1`), thời gian nén `T_c`, giải nén `T_d` và băng thông hữu ích `R`.

Nếu các bước tuần tự trong mô hình đơn giản:

\[
T_{\mathrm{plain}}\approx\frac{S}{R},
\]

\[
T_{\mathrm{compressed}}\approx
T_c+\frac{rS}{R}+T_d.
\]

Nén có lợi về thời gian khi:

\[
\boxed{T_c+T_d<\frac{(1-r)S}{R}}.
\]

Ví dụ truyền 100 MB qua kết nối 10 MB/s, dữ liệu có thể nén còn 25 MB:

- Không nén: 10 giây để chuyển payload.
- Nén: 2,5 giây truyền payload cộng thời gian nén/giải nén.

Nếu tổng công việc nén/giải nén là 1 giây, tổng lý tưởng khoảng 3,5 giây. Nhưng nếu đã truyền trên kết nối 1 GB/s, chi phí nén có thể không còn đáng giá. Trong pipeline hoặc khi máy gửi/nhận có năng lực CPU khác nhau, cần mô hình theo **critical path và công đoạn nghẽn**, không chỉ lấy tổng đơn giản.

### Những trường hợp nén ít hữu ích

Dữ liệu đã nén tốt (ảnh JPEG, nhiều tệp ZIP, luồng mã hóa có đặc tính gần ngẫu nhiên) thường không giảm thêm nhiều với nén thông thường. Cố nén có thể tăng CPU và kích thước vì header mà không giảm tổng thời gian.

Ngoài thời gian, còn cần xét **chi phí lưu trữ, băng thông tính phí, bộ đệm và độ phức tạp vận hành**. Một lựa chọn nén có thể tiết kiệm chi phí mạng dù không giảm nhiều độ trễ, hoặc ngược lại.

### Chỉ chuyển những gì cần thiết

Nếu API trả 100 trường nhưng giao diện chỉ dùng 5 trường, lọc và chỉ gửi đúng dữ liệu cần có thể giảm cả byte truyền lẫn chi phí giải mã. Tuy nhiên cần giữ các trường cần cho **tính nhất quán, phân trang, quyền truy cập và kiểm chứng kết quả**; giảm payload không được làm mất nghĩa vụ của hợp đồng dữ liệu.

## 10. Bài toán nghẽn bộ nhớ: nhiều CPU không tự giải quyết

Một số chương trình xử lý khoa học, phân tích dữ liệu hoặc xử lý vector liên tục đọc lượng lớn dữ liệu nhưng làm rất ít phép toán trên mỗi byte.

**Arithmetic intensity (cường độ tính toán)** thường được định nghĩa:

\[
I=\frac{\text{số phép toán dấu phẩy động (FLOP)}}
{\text{số byte di chuyển giữa hai tầng bộ nhớ đang xét}}.
\]

Đơn vị là **FLOP/byte**. Phải xác định **tầng truyền dữ liệu**: giữa RAM và CPU hay giữa lưu trữ và RAM; một công thức roofline cho băng thông bộ nhớ không thể tự thay cho phân tích đọc tệp hoặc mạng.

Trong mô hình *roofline* giản lược:

\[
P_{\mathrm{achievable}}\le
\min(P_{\mathrm{peak}},\,I\times R_{\mathrm{memory}}),
\]

trong đó `P_{\mathrm{peak}}` là công suất tính toán đỉnh (FLOP/s), `R_{\mathrm{memory}}` là băng thông bộ nhớ đang xét (byte/s), còn `P_{\mathrm{achievable}}` là tốc độ tính toán có thể đạt theo mô hình.

Ví dụ một phép xử lý có `I=0{,}2` FLOP/byte và băng thông RAM hữu ích tối đa 100 GB/s. Trần do băng thông là:

\[
0{,}2\times100=20\ \mathrm{GFLOP/s}.
\]

Nếu bộ xử lý có công suất đỉnh 1 TFLOP/s nhưng thuật toán vẫn cần chuyển dữ liệu theo cường độ đã cho, việc chỉ nâng công suất tính toán đỉnh không tự làm nó vượt qua giới hạn 20 GFLOP/s của mô hình băng thông này.

**Giới hạn của mô hình:** Roofline là một cận trên lý tưởng hóa; hiệu suất thực còn chịu tác động của truy cập không đều, cache miss, phụ thuộc giữa các chỉ thị, khả năng vector hóa, đồng bộ và nhiều yếu tố phần cứng.

Đây là lý do trong một số tải lớn, thay đổi **cách đặt dữ liệu, dùng cấu trúc liên tiếp, tái sử dụng dữ liệu đã tải, gom phép toán hoặc giảm copy** có thể hữu ích hơn việc chỉ giảm vài phép cộng CPU.

## 11. Nút cổ chai: tối ưu phần nhanh chưa chắc làm hệ thống nhanh

Một hệ thống có thể bao gồm nhiều công đoạn nối tiếp: đọc dữ liệu, giải mã, xử lý và lưu kết quả. Nếu một công đoạn chiếm phần lớn thời gian, tối ưu những công đoạn nhỏ còn lại sẽ có tác động hạn chế.

**Định luật Amdahl (Amdahl's law)** là cách đơn giản để diễn đạt giới hạn này. Nếu một phần công việc chiếm tỷ lệ thời gian `p` và được tăng tốc `s` lần, trong mô hình không đổi những phần còn lại:

\[
\boxed{\mathrm{Speedup}=
\frac{1}{(1-p)+p/s}}.
\]

Giả sử một tác vụ gồm:

- **20% thời gian xử lý CPU**;
- **80% thời gian chờ và xử lý I/O** không bị thay đổi bởi tối ưu CPU.

Nếu chỉ làm phần CPU nhanh **10 lần**:

\[
\mathrm{Speedup}=
\frac{1}{0{,}8+0{,}2/10}
=\frac{1}{0{,}82}
\approx1{,}22.
\]

Toàn bộ chương trình chỉ nhanh hơn khoảng **22%**, không phải nhanh hơn 10 lần. Đây là minh họa với hai phần không chồng lấp và tỷ lệ đã biết; với hệ thống nhiều luồng, tài nguyên dùng chung hoặc pipeline, mô hình cần điều chỉnh.

### Tối ưu đúng nơi nghẽn

| Triệu chứng đã đo được | Hướng điều tra ưu tiên |
| --- | --- |
| CPU cao, ít chờ I/O | Cấu trúc dữ liệu, thuật toán, vector hóa, phân bổ bộ nhớ |
| CPU thấp, nhiều thời gian chờ I/O tệp | Kích thước lô, đọc tuần tự, cache, thiết bị lưu trữ |
| Nhiều request nhỏ nối tiếp | Batching, connection reuse, giảm round trip |
| Database có nhiều truy vấn ngắn lặp lại | N+1, JOIN, batch lookup, chỉ mục và cấu trúc query |
| Dung lượng truyền cao, ít request | Chọn trường, lọc tại nguồn, nén, định dạng dữ liệu |
| Trễ tăng mạnh khi tải tăng | Hàng đợi, pool, giới hạn đồng thời, backpressure |
| Băng thông RAM gần giới hạn, CPU tính toán chưa bận hết | Cục bộ dữ liệu, giảm copy, tăng tái sử dụng cache |

Đây là **gợi ý điều tra**, không phải chẩn đoán chắc chắn. Ví dụ CPU thấp có thể vì chương trình chờ khóa chứ không phải chờ ổ đĩa; CPU cao có thể do giải mã dữ liệu nhận từ mạng thay vì do thuật toán nghiệp vụ.

### Thông lượng và độ trễ có thể xung đột

Tăng kích thước batch thường giúp **giảm chi phí trên mỗi phần tử** và cải thiện thông lượng, nhưng có thể làm phần tử đầu tiên phải đợi đủ batch mới được xử lý. Đối với ứng dụng tương tác thời gian thực, độ trễ của **một yêu cầu** có thể quan trọng hơn thông lượng tổng.

Tương tự, dùng nhiều worker có thể tăng số yêu cầu hoàn tất mỗi giây, nhưng khi gần giới hạn công suất, hàng đợi có thể dài hơn và độ trễ ở các phần trăm cao (*tail latency*) tăng đáng kể.

Chọn cấu hình phải cân bằng **latency, throughput, bộ nhớ, chi phí và giới hạn dịch vụ**, không chỉ tối đa hóa một con số.

## 12. Case study: hai cách xử lý một tập dữ liệu sự kiện

Giả sử một ứng dụng cần lấy thông tin mở rộng cho **2.000 sự kiện** từ một dịch vụ bên ngoài, rồi tính thống kê. Để làm rõ tác động của round trip, giả sử:

- mỗi lượt request có **10 ms overhead** cho một trao đổi tuần tự;
- xử lý CPU tổng cộng là **100 ms**, không phụ thuộc cách chia lô;
- trước mắt bỏ qua thời gian chuyển byte payload, giới hạn server, queue và lỗi.

Đây là **mô hình giả định**, không phải phép đo hệ thống thật.

### Phương án A: gọi riêng từng sự kiện

```python
results = []
for event_id in event_ids:
    details = fetch_one(event_id)
    results.append(details)
```

Nếu mỗi `fetch_one` chờ kết quả trước khi tiếp tục, chi phí overhead xấp xỉ:

\[
2\,000\times10\ \mathrm{ms}=20\ \mathrm{s}.
\]

Cộng 100 ms CPU, tổng mô hình khoảng **20,1 giây**, chưa có payload và các chi phí khác.

### Phương án B: lấy theo lô 100 sự kiện

```python
batch_size = 100
results = []

for start in range(0, len(event_ids), batch_size):
    batch_ids = event_ids[start:start + batch_size]
    details = fetch_many(batch_ids)
    results.extend(details)
```

Giả sử API `fetch_many` hỗ trợ một request chứa tối đa 100 khóa. Cần:

\[
\left\lceil\frac{2\,000}{100}\right\rceil=20
\]

request, nên overhead xấp xỉ:

\[
20\times10\ \mathrm{ms}=0{,}2\ \mathrm{s}.
\]

Cộng 100 ms CPU, tổng mô hình khoảng **0,3 giây**, chưa tính payload và khả năng `fetch_many` có chi phí xử lý khác `fetch_one`.

| Thành phần giả định | Gọi từng mục | Batch 100 |
| --- | ---: | ---: |
| Số sự kiện cần lấy | 2.000 | 2.000 |
| Số request | 2.000 | 20 |
| Overhead 10 ms/request, nối tiếp | 20 s | 0,2 s |
| Tổng CPU giả định | 0,1 s | 0,1 s |
| Tổng mô hình đơn giản | **20,1 s** | **0,3 s** |

Hai cách đều có số sự kiện xử lý `\Theta(n)`. Phân tích chỉ đếm “mỗi sự kiện một lượt” không đủ để thấy khác biệt lớn giữa **2.000 round trip** và **20 round trip**.

### Có phải cứ batch càng lớn càng tốt?

Không. Batch lớn có thể:

- vượt giới hạn payload hoặc số khóa/request;
- khiến server phải giữ nhiều bộ nhớ;
- tăng độ trễ phản hồi đầu tiên;
- làm retry đắt hơn vì một lỗi khiến phải gửi lại nhiều mục;
- tạo kết quả quá lớn, buộc ứng dụng phải giữ nhiều dữ liệu trong RAM.

Hợp đồng `fetch_many` còn phải cho biết kết quả có được **trả theo thứ tự đầu vào** không, các khóa thiếu có xuất hiện trong kết quả không, và lỗi từng phần được diễn giải thế nào. Không nên dùng `results.extend(details)` rồi mặc định thứ tự tương ứng nếu API không cam kết.

**Cách đánh giá đúng:** xác định mục tiêu (độ trễ một mục, thông lượng, RAM hay chi phí), đo với nhiều kích thước batch và chọn điểm phù hợp. Không tối ưu một công thức trong điều kiện giả định rồi bỏ qua tác dụng thực tế.

## 13. Hàng đợi, backpressure và sự khác biệt giữa nhanh và ổn định

Một dịch vụ có thể xử lý trung bình 500 yêu cầu/giây. Nếu liên tục nhận 600 yêu cầu/giây, phần vượt quá không biến mất: nó tạo hàng đợi, bị từ chối hoặc mất đi tùy thiết kế. Thêm nhiều yêu cầu đồng thời không thể khiến một nút cổ chai cố định xử lý vô hạn công việc.

### Little's Law trong hệ ổn định

Trong điều kiện hệ thống ổn định theo trung bình dài hạn và định nghĩa nhất quán về tập công việc:

\[
\boxed{L=\lambda W},
\]

với:

- `L`: số yêu cầu trung bình trong hệ thống;
- `\lambda`: tốc độ đến/hoàn tất trung bình trong trạng thái ổn định (yêu cầu/giây);
- `W`: thời gian trung bình một yêu cầu ở trong hệ thống (giây).

Ví dụ một dịch vụ hoàn tất ổn định 200 yêu cầu/giây, thời gian trung bình từ lúc đến đến lúc rời hệ thống là 0,1 giây:

\[
L=200\times0{,}1=20\ \text{yêu cầu}.
\]

Điều này giúp liên hệ **độ trễ** với **lượng công việc đang chờ hoặc đang xử lý**. Nhưng nó không có nghĩa chỉ cần tăng số request đang bay lên 20 là hệ thống sẽ tự đạt 200 request/giây; công suất xử lý và điều kiện ổn định là giả định riêng.

### Backpressure

**Backpressure** là cơ chế thông báo hoặc áp đặt việc bên gửi phải giảm tốc khi bên nhận không theo kịp. Những lựa chọn thường gặp:

- Giới hạn số yêu cầu đồng thời bằng semaphore hoặc connection pool.
- Sử dụng hàng đợi với dung lượng hữu hạn và quy tắc chờ/từ chối.
- Dừng đọc từ nguồn trong lúc bộ đệm đầy nếu giao thức cho phép.
- Xử lý theo batch hoặc kiểm soát tốc độ gửi.
- Thiết kế retry có giới hạn, trì hoãn và tránh tạo bão request.

Một vòng lặp gửi request nhanh hơn hệ thống nhận có thể gây **tăng RAM và độ trễ** ngay cả khi chi phí CPU cho mỗi vòng rất nhỏ. Vì vậy, phân tích hiệu năng phải bao gồm cả **số phần tử đang chờ**, không chỉ `O(n)` của vòng lặp.

### Quan sát đuôi phân bố, không chỉ số trung bình

Với dịch vụ tương tác, người dùng quan tâm các yêu cầu chậm nhất trong trải nghiệm thực tế. Nên đo không chỉ `p50` hoặc trung bình mà cả `p95`, `p99` theo bộ mẫu và phương pháp thống kê được công bố.

Ví dụ, 99 yêu cầu mất 10 ms nhưng một yêu cầu mất 2 giây có thể vẫn tạo trải nghiệm tệ cho người gặp yêu cầu cuối, dù trung bình không quá cao. Việc tối ưu băng thông có thể không giảm độ trễ đuôi nếu nguyên nhân là hàng đợi, khóa hoặc retry hiếm gặp.

## 14. Đo hiệu năng có phương pháp

Trước khi tối ưu, hãy hỏi: **chi phí thực tế nằm ở đâu?** Không nên suy luận chỉ từ cấu trúc vòng lặp hoặc tên thiết bị.

### Những chỉ số nên thu thập

| Nhóm | Chỉ số | Vai trò |
| --- | --- | --- |
| Thời gian đầu–cuối | Wall time, latency p50/p95/p99 | Trải nghiệm và thời gian hoàn tất |
| Xử lý | CPU time, CPU utilization | Có đang tốn chủ yếu vào tính toán không? |
| I/O tệp | Byte đọc/ghi, tốc độ, số thao tác, thời gian chờ | Xác định tải lưu trữ |
| Bộ nhớ | RSS/peak memory, page fault, cache miss khi có thể | Đánh giá cục bộ và áp lực RAM |
| Database | Số truy vấn, thời gian từng truy vấn, rows scanned/returned | Phát hiện N+1, scan thừa và chuyển dữ liệu lớn |
| Mạng | Số request, RTT, byte truyền, lỗi/retry, thời gian server | Phân biệt overhead và tải payload |
| Đồng thời | Độ dài hàng đợi, pool saturation, số yêu cầu đang chạy | Tìm nút cổ chai khi tải tăng |

### Đo wall-clock và CPU time trong Python

```python
from time import perf_counter, process_time


def measure_work(work):
    wall_start = perf_counter()
    cpu_start = process_time()

    result = work()

    cpu_seconds = process_time() - cpu_start
    wall_seconds = perf_counter() - wall_start
    return result, wall_seconds, cpu_seconds
```

Hàm `perf_counter` dùng đồng hồ thích hợp cho đo khoảng thời gian, còn `process_time` tính thời gian CPU của tiến trình và không cộng thời gian chờ ngủ. Trong chương trình đa luồng hoặc nhiều tiến trình, cách hiểu CPU time cần xét rõ **phạm vi tiến trình và các worker phụ**.

Nếu `wall_seconds` lớn hơn nhiều so với `cpu_seconds`, có thể có chờ I/O, khóa, ngủ, lập lịch hoặc nhiều nguyên nhân khác. Đây là **tín hiệu cần điều tra**, không phải chứng cứ duy nhất rằng ổ đĩa bị nghẽn.

### Phép đo dễ gây kết luận sai

1. **Đọc lần đầu và lần hai khác nhau:** dữ liệu có thể đã nằm trong page cache khi đo lần sau.
2. **Tệp đầu vào khác kích thước hoặc phân bố:** kết quả không còn so sánh trực tiếp.
3. **Chạy trên máy đang tải:** nhiễu từ tiến trình khác làm biến động kết quả.
4. **Đo một lần:** khó phân biệt độ trễ điển hình với sự kiện hiếm.
5. **Chỉ đo hàm CPU:** bỏ qua mở kết nối, đọc dữ liệu, tuần tự hóa và nhận phản hồi.
6. **Đọc từng dòng log khi đang benchmark:** chính phép ghi log thêm overhead và I/O.
7. **Không giữ nguyên kết quả:** bản “tối ưu” có thể nhanh hơn chỉ vì bỏ qua một phần công việc.

Một benchmark đáng tin nên mô tả **đầu vào, môi trường, trạng thái cache, mức đồng thời, thời điểm đo, số lần lặp, phân bố kết quả và tiêu chí đúng**.

### Profiling và tracing khác nhau

- **Profiling** giúp biết CPU được dùng ở hàm, dòng mã hoặc loại thao tác nào, đôi khi có thông tin bộ nhớ.
- **Tracing** theo dõi đường đi của một yêu cầu qua các công đoạn/dịch vụ: kết nối, chờ, truy vấn, RPC, xử lý và trả kết quả.
- **Metrics** giúp quan sát mức độ tải, tốc độ, lỗi, hàng đợi theo thời gian.

Với một API chậm, kết hợp tracing và metrics thường giúp biết vấn đề ở CPU ứng dụng, database hay dịch vụ phụ thuộc, thay vì tối ưu một vòng lặp không đóng góp bao nhiêu vào tổng độ trễ.

## 15. Ra quyết định thiết kế từ mô hình chi phí đầy đủ

Khi lựa chọn thuật toán hoặc kiến trúc, một quy trình đơn giản là **ước lượng trước — đo thật — so sánh kết quả và tính đúng**.

### Bước 1: xác định tải và kết quả cần giữ

Ví dụ ứng dụng phân tích 5 triệu bản ghi mỗi ngày. Hãy làm rõ:

- Mỗi bản ghi có kích thước trung bình và kích thước cực đại bao nhiêu?
- Cần xử lý toàn bộ hay chỉ những bản ghi thỏa điều kiện?
- Dữ liệu đã nằm cùng máy hay phải gọi dịch vụ khác?
- Có cần trả kết quả tức thì, xử lý định kỳ hay cập nhật theo luồng?
- Có được nén, bỏ trường hoặc tổng hợp dữ liệu mà không làm sai ý nghĩa?

**Không được tối ưu bằng cách âm thầm thay đổi đầu ra.** Nếu bài toán yêu cầu trả mọi bản ghi, việc chỉ trả 100 bản ghi đầu sẽ nhanh hơn nhưng sai đặc tả. Nếu bài toán chỉ cần tổng theo ngày, có thể tổng hợp tại nguồn để giảm dữ liệu truyền mà vẫn giữ đúng kết quả mong muốn.

### Bước 2: dựng mô hình chi phí có đơn vị

Một bản dự toán thô có thể gồm:

| Thành phần | Công thức gợi ý | Đơn vị |
| --- | --- | --- |
| Lượng dữ liệu cần chuyển | Số bản ghi × byte mỗi bản ghi | Byte |
| Thời gian chuyển payload | Byte / byte mỗi giây | Giây |
| Chi phí nhiều round trip tuần tự | Số request × overhead/request | Giây |
| Số khối quét | `\lceil N/B\rceil` | Lượt I/O khối |
| Số phép xử lý | Từ phân tích thuật toán | Bước hoặc phép toán |
| Bộ nhớ đỉnh | Batch đang giữ + cấu trúc trung gian | Byte |
| Chi phí trực tiếp | CPU, lưu trữ, request, truyền dữ liệu theo chính sách dịch vụ | Theo đơn vị tính phí phù hợp |

Đối với CPU, nếu đo hoặc ước lượng được tốc độ xử lý trung bình `q` phần tử/giây trong điều kiện thích hợp, thời gian tính toán sơ bộ `n/q` giây. Không thể lấy `O(n)` rồi suy ra ngay số giây nếu chưa có tốc độ hoặc dữ liệu đo.

### Bước 3: xác định công đoạn nghẽn và khả năng chồng lấp

Nếu đọc, xử lý, ghi diễn ra nối tiếp hoàn toàn, có thể cộng thời gian. Nếu chạy pipeline, phải xem **đường phụ thuộc dài nhất (critical path)**, số công đoạn đang chạy đồng thời và nút cổ chai thông lượng.

Đặc biệt chú ý **shared resources**: hai luồng truyền cùng một mạng hoặc nhiều truy vấn trên cùng database không độc lập về công suất. Tăng số luồng có thể giảm wall time ở vùng tải thấp nhưng tạo thêm hàng đợi ở vùng tải cao.

### Bước 4: kiểm tra đánh đổi

| Thay đổi | Có thể cải thiện | Có thể làm xấu đi |
| --- | --- | --- |
| Đọc/ghi theo khối lớn hơn | Giảm overhead mỗi request, tăng thông lượng | Tăng RAM, tăng thời gian tới kết quả đầu |
| Gộp request | Giảm round trip | Payload lớn, retry đắt, lỗi từng phần |
| Nén trước truyền | Giảm byte và chi phí mạng | Tăng CPU, độ trễ nén, dùng thêm bộ nhớ |
| Cache dữ liệu | Giảm đọc/truy vấn lặp | RAM, dữ liệu cũ, logic vô hiệu hóa cache |
| Chỉ lấy cột cần thiết | Giảm byte và xử lý phía client | Cần thiết kế truy vấn/schema sát nhu cầu |
| Dùng chỉ mục database | Giảm trang phải đọc ở truy vấn chọn lọc | Chi phí ghi/cập nhật chỉ mục, không luôn tối ưu cho quét lớn |
| Xử lý song song | Che latency và tăng throughput khi có tài nguyên | Tranh chấp, hàng đợi, khó tái lập thứ tự |
| Streaming thay tải toàn bộ | Giảm peak RAM, có kết quả dần | Cần xử lý backpressure, trạng thái và trường hợp lỗi |

### Bước 5: kiểm thử đúng và đo trên tải đại diện

So sánh không chỉ tổng thời gian mà cả **giá trị kết quả, số bản ghi, dữ liệu lỗi/trùng, tài nguyên đỉnh và độ trễ đuôi**. Một phương án có p50 tốt hơn nhưng p99 rất xấu có thể không phù hợp cho một API người dùng đang chờ trực tiếp.

## 16. Các nhầm lẫn phổ biến

### “Cùng `O(n)` nghĩa là tốc độ tương tự”

Không. Mô hình `O(n)` chưa nói thời gian mỗi phần tử, số lần truy vấn, hiệu quả cache hay tổng byte. Hai thuật toán cùng tuyến tính có thể khác rất lớn về thời gian đo được.

### “CPU đang rảnh, cứ thêm nhiều worker là tốt”

CPU thấp có thể do chờ cơ sở dữ liệu, khóa hoặc mạng. Thêm worker khi dịch vụ phụ thuộc đã bão hòa có thể khiến hàng đợi dài hơn và tăng lỗi.

### “Ít request luôn tốt hơn”

Gộp request giảm overhead, nhưng payload có thể quá lớn, tăng RAM và làm một lỗi khiến phải retry nhiều mục. Cần cân bằng số request và kích thước mỗi request.

### “Một lần gọi `read` luôn bằng một lần đọc SSD”

Không. Page cache, bộ đệm ngôn ngữ, readahead và filesystem có thể hợp nhất hoặc tránh I/O vật lý. Phải xác định chỉ số đang đo ở **tầng nào**.

### “Dữ liệu nén nhỏ hơn thì chương trình chắc chắn nhanh hơn”

Không. Nén tốn CPU và có thể thêm độ trễ; dữ liệu khó nén có thể không giảm đủ byte để bù chi phí.

### “Có chỉ mục nghĩa là truy vấn sẽ nhanh”

Một chỉ mục hữu ích với truy vấn và tính chọn lọc phù hợp. Nếu phải trả phần lớn các dòng, một kế hoạch quét tuần tự có thể tốt hơn nhiều lần truy cập ngẫu nhiên. Cần kiểm tra execution plan và dữ liệu thật.

### “Tăng băng thông mạng sẽ giảm mọi độ trễ”

Nếu thời gian chủ yếu là round trip, xử lý server hoặc chờ hàng đợi, tăng băng thông không nhất thiết làm cải thiện lớn. Băng thông xử lý vấn đề **lượng byte theo thời gian**, không xóa được thời gian khởi động và xử lý.

### “Một phép tính cực nhanh có nghĩa hệ thống đã tối ưu”

Một hàm xử lý 1.000.000 phần tử trong 20 ms vẫn có thể chỉ là 1% tổng thời gian nếu dữ liệu được lấy qua nhiều query chậm. Cần đo **đường đi đầu–cuối**.

### “Thời gian CPU + thời gian I/O luôn bằng thời gian thực”

Khi có pipeline và nhiều hoạt động chồng lấp, cộng tất cả thời gian tài nguyên sẽ đếm trùng những khoảng chạy đồng thời. Cần phân biệt **resource time** và **elapsed time**.

### “Không cần xét tính đúng khi tối ưu I/O”

Giảm số byte, batching, caching hoặc phân trang có thể làm thay đổi tính nhất quán, thứ tự hoặc xử lý lỗi. Chương trình nhanh nhưng làm mất bản ghi hay đọc dữ liệu cũ trái hợp đồng vẫn là chương trình sai.

## 17. Bài tập tự đánh giá

Trong từng bài, hãy **ghi đơn vị** và nêu rõ đang dùng mô hình giả định nào. Khi tính thời gian, chỉ tính những thành phần được đề bài cung cấp, không tự cộng thêm chi phí thiết bị không biết.

**Bài 1 — Round trip.** Một ứng dụng gọi tuần tự 12.000 request, mỗi request chịu 8 ms overhead, bỏ qua byte truyền và xử lý server. Tổng overhead là bao nhiêu giây? Nếu gộp 100 mục/request với cùng overhead, phần overhead còn bao nhiêu?

**Bài 2 — Độ trễ và băng thông.** Cần truyền 120 MB (thập phân) qua kênh có tốc độ hữu ích 30 MB/s. Giả sử có thêm đúng 50 ms overhead cố định và không có bottleneck khác. Tính thời gian lý tưởng.

**Bài 3 — I/O khối.** Có 3.000.000 bản ghi, mỗi bản ghi 64 byte; mỗi khối dữ liệu chứa đúng 4.096 byte hữu ích và bản ghi được xếp liên tiếp. Một lượt quét cần ít nhất bao nhiêu khối nếu dữ liệu chưa có sẵn trong cache?

**Bài 4 — N+1 query.** Có 750 bản ghi sau truy vấn đầu tiên và ứng dụng gọi thêm một truy vấn cho từng bản ghi. Giả sử mỗi lượt có overhead 6 ms và tất cả nối tiếp. Tính tổng overhead (bao gồm truy vấn đầu tiên). Vì sao dùng batch hoặc `JOIN` có thể giúp?

**Bài 5 — Đọc theo khối.** Tệp có đúng 1 GiB (=1.073.741.824 byte), đọc bằng các khối 256 KiB. Trong điều kiện mỗi lần đọc trả đủ khối cho đến EOF, có bao nhiêu lần đọc nhận dữ liệu và bao nhiêu lần đọc thêm để phát hiện EOF?

**Bài 6 — Bandwidth-delay product.** Đường truyền hữu ích 80 MB/s và RTT = 25 ms. Tính BDP theo MB thập phân và giải thích đó là lượng gì.

**Bài 7 — Amdahl.** Một công việc có 25% wall time dùng cho phần CPU có thể tăng tốc 4 lần; 75% thời gian còn lại không đổi. Theo mô hình Amdahl, speedup toàn bộ khoảng bao nhiêu?

**Bài 8 — Nén dữ liệu.** Truyền 200 MB qua kênh 20 MB/s. Nén còn 30% kích thước, mất 0,6 giây để nén và 0,4 giây để giải nén; các công đoạn nối tiếp. Tính thời gian không nén và nén, bỏ qua overhead khác.

**Bài 9 — Pipeline.** Một pipeline lý tưởng có tốc độ đọc 100 MB/s, xử lý 70 MB/s và ghi 90 MB/s. Trần thông lượng ổn định theo mô hình là bao nhiêu? Có thể đạt đúng trần trong mọi điều kiện không?

**Bài 10 — Little's Law.** Trong một hệ ổn định, tốc độ hoàn tất 150 request/giây và thời gian trung bình mỗi request trong hệ thống là 0,2 giây. Số request trung bình trong hệ thống là bao nhiêu?

**Bài 11 — Tối ưu đúng nơi.** Một API mất trung bình 400 ms, trong đó CPU ứng dụng chỉ 20 ms, thời gian chờ database và mạng khoảng 380 ms theo phép đo nối tiếp được cung cấp. Tăng tốc mã CPU gấp đôi tối đa giảm khoảng bao nhiêu ms nếu phần khác không đổi? Nên điều tra thêm thành phần nào?

**Bài 12 — Nhận diện mô hình.** Hai thuật toán đều xử lý 1.000.000 phần tử: A duyệt mảng liên tiếp trong RAM; B gọi một RPC tuần tự cho mỗi phần tử. Phân tích Big O theo số phần tử có phân biệt được chi phí thực không? Đề xuất tối thiểu ba chỉ số đo phù hợp.

**Bài 13 — Chi phí và tính đúng.** Một chương trình rút gọn dữ liệu API bằng cách chỉ giữ 5 trong số 100 trường và lưu cache kết quả trong 60 giây. Hãy nêu hai điều kiện cần xác định để bảo đảm tối ưu này không làm sai kết quả.

**Bài 14 — Cold vs warm cache.** Cùng một tệp được đọc hai lần, lần thứ hai nhanh hơn đáng kể. Có thể kết luận thuật toán đã được tối ưu hay SSD vừa tăng tốc không? Những yếu tố nào cần kiểm soát khi đo?

### Gợi ý và đáp án

**Bài 1.** `12\,000\times0{,}008=96` giây. Batch 100 mục làm số request thành `12\,000/100=120`, overhead `120\times0{,}008=0{,}96` giây. Các con số không bao gồm xử lý server và byte truyền.

**Bài 2.** `120/30=4` giây cho payload; cộng 0,05 giây overhead cho tổng **4,05 giây**.

**Bài 3.** Mỗi khối chứa `4096/64=64` bản ghi, nên số khối `3\,000\,000/64=46\,875` khối. Đây là số khối dữ liệu hữu ích trong mô hình, không tính trang metadata hoặc phát sinh vật lý.

**Bài 4.** Có `1+750=751` truy vấn. Overhead `751\times0{,}006=4{,}506` giây. Batch hoặc `JOIN` có thể giảm số lần trao đổi, nhưng vẫn phải đo chi phí truy vấn và chuyển dữ liệu.

**Bài 5.** `1\mathrm{\ GiB}/256\mathrm{\ KiB}=4096` lần đọc có dữ liệu; nếu vòng lặp gọi `read` cho đến khi trả rỗng, có thêm **1 lần đọc** để phát hiện EOF, tổng 4097 lượt gọi mức API.

**Bài 6.** `80\times0{,}025=2` MB. Đây là lượng dữ liệu đang trên đường truyền để lấp đầy kết nối theo mô hình BDP, không phải một quy định cứng về bộ nhớ.

**Bài 7.** `1/(0{,}75+0{,}25/4)=1/0{,}8125\approx1{,}23` lần. Tối ưu CPU một phần không nhân toàn thời gian lên 4 lần.

**Bài 8.** Không nén: `200/20=10` giây. Nén còn 60 MB, truyền mất 3 giây; cộng `0{,}6+0{,}4` giây xử lý nén/giải nén, tổng **4 giây**. Trong mô hình này tiết kiệm **6 giây**.

**Bài 9.** Trần pipeline là `\min(100,70,90)=70` MB/s. Thực tế có thể thấp hơn do đồng bộ, overhead và giới hạn tài nguyên dùng chung.

**Bài 10.** `L=\lambda W=150\times0{,}2=30` request trung bình đang ở trong hệ thống.

**Bài 11.** CPU từ 20 ms xuống 10 ms: tổng lý tưởng giảm **10 ms**, từ 400 xuống 390 ms. Cần điều tra độ trễ network, số round trip, query plan, tải database và hàng đợi trước khi tối ưu sâu CPU.

**Bài 12.** Cả hai có thể được mô tả `\Theta(n)` ở mức số phần tử, nhưng chi phí RPC nối tiếp có thể chi phối B. Cần đo ít nhất **số request/round trip, wall time, byte truyền, thời gian server và CPU time**, tùy hệ thống.

**Bài 13.** Cần xác định 5 trường có đủ cho chức năng/kiểm tra quyền và giao diện hay không; dữ liệu cache được phép cũ tối đa bao lâu, cơ chế vô hiệu hóa khi cập nhật và cách tránh lộ dữ liệu giữa người dùng ra sao.

**Bài 14.** Chưa thể kết luận thuật toán hoặc SSD tốt lên. Dữ liệu có thể đã vào page cache, cache bộ điều khiển hoặc hệ thống lưu trữ. Cần kiểm soát kích thước tệp, tình trạng cache, tải nền, chế độ đọc, môi trường và lặp phép đo đủ lần.

## 18. Danh sách tự kiểm khi phân tích chi phí ngoài CPU

Trước khi tối ưu một thuật toán, chương trình xử lý dữ liệu hoặc dịch vụ, hãy trả lời:

1. **Đại lượng `n` là gì?** Số dòng, byte, khóa, request, trang lưu trữ hay số phần tử trong RAM?
2. **Đang đo thời gian nào?** CPU time, wall-clock, thời gian một request hay tổng thời gian xử lý một batch?
3. **Dữ liệu đang ở đâu?** Cache CPU, RAM, page cache, SSD, cơ sở dữ liệu hay dịch vụ qua mạng?
4. **Bao nhiêu byte phải được di chuyển?** Có thể chọn ít trường hơn, lọc ở nguồn, nén hoặc tổng hợp mà vẫn giữ đúng kết quả không?
5. **Có bao nhiêu thao tác riêng lẻ?** Có N+1 query, quá nhiều RPC nhỏ hoặc quá nhiều lần đọc/ghi không?
6. **Chi phí chủ yếu do latency hay bandwidth?** Đã nêu đơn vị và giả định khi ước lượng chưa?
7. **Truy cập tuần tự hay phân tán?** Cách tổ chức dữ liệu có tận dụng trang, khối, cache và đọc trước không?
8. **Có thể gom hoặc pipeline không?** Mức đồng thời, kích thước batch, bộ đệm và backpressure có hợp lý không?
9. **Thời gian các công đoạn có chồng lấp không?** Có đang cộng trùng thời gian chạy song song khi tính wall-clock không?
10. **Đâu là nút cổ chai đã đo?** CPU, RAM, I/O thiết bị, mạng, database, khóa, hàng đợi hay dịch vụ phụ thuộc?
11. **Chi phí thay đổi theo tải thế nào?** Có khác biệt giữa tải thấp, tải cao, dữ liệu cache nóng và cache lạnh không?
12. **Có yêu cầu độ trễ đuôi hoặc giới hạn RAM không?** Tối ưu throughput có làm trải nghiệm một yêu cầu hoặc độ ổn định xấu đi không?
13. **Tính đúng có được giữ không?** Batching, phân trang, cache, retry và xử lý song song có làm mất, lặp hoặc đảo thứ tự dữ liệu trái hợp đồng không?
14. **Phép đo có đáng tin không?** Có thống nhất đầu vào, môi trường, mức đồng thời, tình trạng cache, số lần đo và cách tính thống kê không?
15. **Chi phí vận hành đã được xét chưa?** Tiền lưu trữ, lưu lượng truyền, số request, thời gian CPU và dung lượng bộ đệm có thể ảnh hưởng quyết định cuối cùng.

### Tóm tắt các mô hình thường dùng

| Mô hình | Công thức hoặc chỉ số tiêu biểu | Khi hữu ích | Giới hạn chính |
| --- | --- | --- | --- |
| Đếm phép toán CPU | `O(n)`, `O(n\log n)` | So sánh mức tăng công việc tính toán | Ẩn I/O, hằng số, bộ nhớ và độ trễ |
| Độ trễ + truyền payload | `L+S/R` | Ước lượng một đợt truyền/đọc | Không tự mô tả tranh chấp, cache và pipeline |
| I/O theo khối | `N/B` lượt quét | Dữ liệu lớn hơn RAM, thuật toán lưu trữ | Không trực tiếp cho mili giây |
| Nhiều request nối tiếp | `qL` overhead | N+1 query, gọi API từng mục | Phải cộng thêm công việc server và payload |
| Pipeline | `\min(R_1,R_2,\ldots)` | Tìm trần thông lượng ổn định | Không tính thời gian khởi động và đồng bộ |
| Amdahl | `1/((1-p)+p/s)` | Ước lượng lợi ích tối đa từ một phần tối ưu | Giả định phân đoạn chi phí tương đối ổn định |
| Băng thông–độ trễ | `R\times RTT` | Đánh giá lượng dữ liệu đang trên đường truyền | Phụ thuộc điều khiển luồng và tắc nghẽn |
| Little's Law | `L=\lambda W` | Liên hệ throughput, latency và số yêu cầu trong hệ | Chỉ áp dụng đúng khi định nghĩa và điều kiện ổn định phù hợp |

**Phân tích chi phí đầy đủ** không thay thế Big O; nó đặt Big O vào đúng vị trí trong một mô hình hệ thống rộng hơn. Ta cần hỏi không chỉ **“thuật toán thực hiện bao nhiêu phép toán?”** mà còn **“bao nhiêu dữ liệu phải di chuyển, qua bao nhiêu lượt, ở khoảng cách tài nguyên nào, với khả năng chồng lấp ra sao?”**. Khi biết kết hợp lập luận độ phức tạp, mô hình I/O, độ trễ, băng thông, tính đúng và kết quả đo thực tế, ta mới có cơ sở lựa chọn giải pháp nhanh, ổn định và sử dụng tài nguyên hợp lý.
