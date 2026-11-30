# Phân biệt hiệu quả thuật toán với hiệu năng của toàn hệ thống

Trong chương **Hiệu năng và tin cậy**, cần phân biệt hai câu hỏi tưởng giống nhau:

- **Thuật toán có hiệu quả không?** Với quy mô đầu vào tăng lên, cách giải tiêu thụ bao nhiêu phép tính, bộ nhớ và tài nguyên trong một mô hình đã chọn?
- **Toàn hệ thống có đáp ứng tốt không?** Trong điều kiện phần cứng, dữ liệu, số người dùng, mạng, cơ sở dữ liệu và tải thực tế, người dùng nhận kết quả nhanh, ổn định và đúng cam kết đến mức nào?

Một thuật toán có độ phức tạp thời gian tốt chưa chắc tạo ra ứng dụng có độ trễ thấp. Ngược lại, một ứng dụng có thể phản hồi nhanh ở quy mô nhỏ dù đang sử dụng thuật toán tăng chi phí rất mạnh khi dữ liệu lớn lên. Để đánh giá đúng, phải nối **tư duy thuật toán, cấu trúc dữ liệu và biểu diễn thông tin** với cách chương trình chạy trên **CPU, bộ nhớ, hệ điều hành, mạng, cơ sở dữ liệu và hạ tầng triển khai**.

## 1. Hai cấp độ đánh giá: thuật toán và hệ thống

**Hiệu quả thuật toán (algorithmic efficiency)** thường được nghiên cứu bằng cách biểu diễn lượng công việc theo kích thước đầu vào `n`, ví dụ:

- Thời gian: số phép so sánh, số lần truy cập phần tử hoặc bước xử lý.
- Không gian: lượng bộ nhớ bổ sung và cách lượng bộ nhớ đó tăng theo `n`.
- Số thao tác I/O hoặc truy cập ngoài bộ nhớ trong khi mô hình có xét đến chúng.
- Chi phí trung bình, trường hợp xấu nhất hoặc chi phí khấu hao, tùy giả định.

**Hiệu năng hệ thống (system performance)** đo hành vi của dịch vụ trong một bối cảnh vận hành:

- **Latency (độ trễ):** một yêu cầu mất bao lâu để hoàn thành.
- **Throughput (thông lượng):** bao nhiêu yêu cầu hoặc đơn vị công việc hoàn thành trong một đơn vị thời gian.
- **Resource utilization (mức sử dụng tài nguyên):** CPU, RAM, I/O đĩa, băng thông mạng, kết nối và các hàng đợi.
- **Tail latency:** độ trễ ở các phân vị cao, chẳng hạn p95 hoặc p99, phản ánh nhóm yêu cầu chậm.
- **Khả năng mở rộng và độ ổn định:** hành vi khi số yêu cầu hoặc kích thước dữ liệu tăng, cũng như khả năng giữ cam kết trong lúc có lỗi hoặc quá tải.

| Tiêu chí | Hiệu quả thuật toán | Hiệu năng toàn hệ thống |
| --- | --- | --- |
| Đối tượng | Thuật toán, cấu trúc dữ liệu, thao tác cụ thể | Luồng yêu cầu đi qua nhiều thành phần |
| Đầu vào chính | `n`, phân bố dữ liệu, mô hình chi phí | Khối lượng công việc, môi trường, tải đồng thời, dữ liệu thực |
| Chỉ số thường dùng | `O(n)`, `O(n log n)`, bộ nhớ `O(n)` | ms/yêu cầu, requests/s, p95, CPU %, RAM, IOPS |
| Cách kiểm chứng | Phân tích, chứng minh, benchmark vi mô | Profiling, tracing, kiểm thử tải, số liệu vận hành |
| Câu hỏi điển hình | “Khi `n` gấp đôi, công việc tăng ra sao?” | “Khi 500 người cùng dùng, API có giữ p95 theo mục tiêu không?” |
| Điểm dễ bỏ sót | Hệ số hằng, locality, phân bổ bộ nhớ và I/O | Nguyên nhân thuật toán làm chi phí tăng khi dữ liệu lớn |

Một đánh giá đầy đủ thường cần **cả hai góc nhìn**. Big-O định hướng lựa chọn cách giải và dự báo tăng trưởng; đo đạc hệ thống cho biết điều gì thực sự giới hạn dịch vụ trong môi trường vận hành.

## 2. Độ phức tạp thuật toán nói lên điều gì?

Ký hiệu Big-O mô tả **cận trên tiệm cận** của một hàm chi phí trong những giả định đã nêu. Khi nói “thuật toán có thời gian `O(n)`”, ý là với `n` đủ lớn, số bước được chặn trên bởi một hằng số nhân với `n`. Big-O không phải một phép đo thời gian chạy bằng mili giây, cũng không tự mô tả trường hợp trung bình hay xấu nhất nếu người viết không nói rõ.

Các ký hiệu thường gặp:

| Ký hiệu | Ví dụ điển hình | Ý nghĩa trong mô hình thông thường |
| --- | --- | --- |
| `O(1)` | Truy cập phần tử mảng theo chỉ số hợp lệ | Số thao tác không tăng theo `n` |
| `O(log n)` | Tìm nhị phân trên dãy đã sắp xếp | Số bước tăng rất chậm theo quy mô |
| `O(n)` | Duyệt toàn bộ `n` phần tử | Số bước tăng tuyến tính |
| `O(n log n)` | Một số thuật toán sắp xếp so sánh | Tăng nhanh hơn tuyến tính nhưng chậm hơn bậc hai |
| `O(n²)` | So sánh từng cặp phần tử bằng hai vòng lặp | Số phép so sánh có thể tăng theo bình phương |
| `O(2^n)` | Duyệt toàn bộ tập con của `n` phần tử | Tăng rất nhanh khi `n` lớn |

Ngoài `O` còn có `Ω` (cận dưới tiệm cận) và `Θ` (cận chặt tiệm cận). Ví dụ, thuật toán duyệt toàn bộ `n` phần tử một lần có thể có `Θ(n)` thao tác trong một mô hình đếm bước phù hợp. Khi phân tích phải nói rõ đơn vị đo, loại đầu vào và điều kiện thực thi.

### 2.1. Big-O bỏ qua hệ số hằng nhưng máy tính thì không

Giả sử hai cách xử lý có chi phí mô hình:

```text
A(n) = 100n
B(n) = n²
```

Với `n = 10`, ta có `A(10) = 1.000` và `B(10) = 100`: cách `B` cần ít bước hơn theo mô hình. Với `n = 1.000`, `A(1000) = 100.000`, còn `B(1000) = 1.000.000`: cách tuyến tính bắt đầu có lợi rõ rệt. Đây chỉ là số bước minh họa, không quy đổi trực tiếp thành thời gian.

Điều này dẫn đến hai bài học:

1. **Dữ liệu nhỏ và dữ liệu lớn có thể có lựa chọn tối ưu khác nhau.** Chi phí khởi tạo cấu trúc, cấp phát bộ nhớ hoặc gọi thư viện có thể lấn át chi phí vòng lặp.
2. **Không được bỏ qua hằng số khi benchmark thực tế.** Một phép so sánh số nguyên và một truy cập đĩa đều có thể được tính là một “bước” trong mô hình quá đơn giản, nhưng chi phí thời gian thực rất khác nhau.

### 2.2. Đánh đổi giữa thời gian và bộ nhớ

Ví dụ kiểm tra xem nhiều khóa có nằm trong tập dữ liệu:

```python
items = list(range(10_000))
queries = [9_999, -1, 2_500, 99_999]

# Không cần cấu trúc phụ; mỗi phép membership có thể duyệt O(n).
results_list = [q in items for q in queries]

# Xây dựng set tốn O(n) thời gian và O(n) bộ nhớ bổ sung
# trung bình trong trường hợp thông thường.
lookup = set(items)
results_set = [q in lookup for q in queries]
```

Với danh sách Python, phép kiểm tra `q in items` tốn thời gian `O(n)` trong trường hợp xấu nhất. Với `set`, phép tra cứu thường có chi phí trung bình `O(1)` nhưng không bảo đảm `O(1)` cho mọi trường hợp, đồng thời phải trả chi phí xây dựng và bộ nhớ. Với **một lần tra cứu**, việc tạo `set` có thể không đáng. Với **hàng nghìn lần tra cứu trên cùng dữ liệu**, chi phí chuẩn bị có thể được bù lại.

Một bảng quyết định đơn giản:

| Tình huống | Cân nhắc phù hợp |
| --- | --- |
| Một lần tra cứu trên vài phần tử | Danh sách đơn giản có thể đủ tốt |
| Tra cứu lặp lại rất nhiều lần | Dành bộ nhớ cho `set` hoặc `dict` có thể đáng giá |
| Dữ liệu đã sắp xếp, ít thay đổi | Tìm nhị phân có thể có lợi mà không cần `set` bổ sung |
| Bộ nhớ hạn chế, dữ liệu rất lớn | Tính thêm chi phí bộ nhớ, cache, lưu trữ hoặc thuật toán luồng |
| Dữ liệu phải lấy từ dịch vụ khác | Thời gian mạng có thể lớn hơn khác biệt giữa các cấu trúc dữ liệu |

**Hiệu quả thuật toán không chỉ là thời gian.** Cấp phát quá nhiều bộ nhớ có thể làm tăng áp lực thu gom rác, giảm hiệu quả cache, thậm chí gây hoán trang hoặc hết bộ nhớ. Khi đó, tối ưu thời gian bằng cách dùng thêm bộ nhớ có thể làm hiệu năng tổng thể xấu đi.

## 3. Vì sao thuật toán tốt vẫn có thể tạo ra API chậm?

Một yêu cầu HTTP có thể đi qua nhiều thành phần. Thời gian CPU chạy một hàm chỉ là một phần của tổng thời gian phản hồi:

```mermaid
flowchart LR
    U[Người dùng] --> N[Internet / mạng]
    N --> G[Gateway / cân bằng tải]
    G --> A[Ứng dụng]
    A --> DB[(Cơ sở dữ liệu)]
    A --> X[Dịch vụ bên ngoài]
    A --> C[(Cache)]
    DB --> A
    X --> A
    C --> A
    A --> G
    G --> U
```

Các thành phần có thể thực hiện tuần tự hoặc song song. Với đường đi hoàn toàn tuần tự, độ trễ yêu cầu xấp xỉ tổng thời gian của từng bước, bao gồm cả thời gian chờ:

```text
T_request ≈ T_network + T_queue + T_application
          + T_database + T_external_services + T_serialization
```

Đây là **mô hình diễn giải**, không phải công thức áp dụng máy móc cho mọi hệ thống. Các bước chồng lấp hoặc chạy song song sẽ ảnh hưởng thời gian tổng. Khi đo, cần xác định các mốc bắt đầu/kết thúc và tránh cộng trùng những khoảng thời gian đã lồng nhau.

| Nguồn độ trễ | Ví dụ | Vì sao Big-O của một hàm chưa đủ? |
| --- | --- | --- |
| CPU | Parse dữ liệu, tính toán, mã hóa | Thực thi còn phụ thuộc tập lệnh, ngôn ngữ, JIT và hằng số |
| Bộ nhớ | Cấp phát, copy, cache miss, garbage collection | Truy cập ngẫu nhiên có thể chậm hơn truy cập liên tiếp |
| Đĩa và hệ điều hành | Đọc/ghi tệp, đồng bộ, context switch | Phụ thuộc I/O, lịch CPU và hệ thống tệp |
| Mạng | Round trip, DNS, TLS, gói tin, packet loss | Chờ mạng không nằm trong số phép toán của hàm |
| Cơ sở dữ liệu | Scan, join, index, lock, transaction | Truy vấn và tranh chấp phụ thuộc kế hoạch thực thi, dữ liệu |
| Hàng đợi | Chờ worker hoặc kết nối rảnh | Độ trễ tăng theo mức tải và dung lượng phục vụ |
| Dịch vụ ngoài | API thanh toán, xác thực, gửi tin | Bị giới hạn bởi dịch vụ khác và timeout |
| Bộ nhớ đệm | Cache hit/miss và làm mới | Thời gian khác biệt theo trạng thái cache và độ mới dữ liệu |

Một hàm có độ phức tạp `O(1)` vẫn có thể mất hàng trăm mili giây nếu mỗi lần gọi phải chờ mạng. Ngược lại, một vòng lặp `O(n)` trên vài trăm phần tử trong RAM có thể hoàn thành rất nhanh.

### 3.1. Truy vấn N+1: lỗi hiệu năng ở ranh giới dữ liệu

Giả sử cần hiển thị danh sách 50 đơn hàng cùng tên khách. Triển khai đầu tiên có một truy vấn lấy danh sách đơn, rồi mỗi đơn lại gọi một truy vấn lấy khách:

```python
# Mã giả: 1 truy vấn lấy danh sách đơn và N truy vấn lấy khách
orders = db.fetch_orders(limit=50)
for order in orders:
    order.customer = db.fetch_customer(order.customer_id)
```

Đây là mẫu **N+1 query**. Dù vòng lặp xử lý mỗi đơn khá đơn giản, phần lớn thời gian có thể nằm ở các lần đi đến cơ sở dữ liệu và chờ kết quả. Phương án thay thế có thể là join hoặc lấy các khách cần thiết theo lô:

```python
# Mã giả: phụ thuộc tính năng của lớp truy cập dữ liệu và schema.
orders = db.fetch_orders(limit=50)
ids = {order.customer_id for order in orders}
customers = db.fetch_customers_by_ids(ids)
for order in orders:
    order.customer = customers[order.customer_id]
```

Phương án theo lô vẫn cần xem xét kích thước truy vấn, giới hạn tham số, dữ liệu thiếu, phân trang và chi phí dựng kết quả. Tối ưu số lượng round trip thường hữu ích, nhưng muốn kết luận tốc độ cải thiện bao nhiêu phải đo trên dữ liệu đại diện.

### 3.2. Locality và chi phí truy cập bộ nhớ

Hai thuật toán có cùng Big-O có thể khác đáng kể về thời gian do cách truy cập dữ liệu. Duyệt mảng liên tục thường tận dụng locality và cache CPU tốt hơn duyệt cấu trúc liên kết rải rác trong bộ nhớ. Một thuật toán thực hiện ít phép so sánh nhưng cấp phát rất nhiều đối tượng có thể chậm hơn thuật toán có nhiều bước tính toán liên tục.

Do đó, khi xử lý dữ liệu lớn, cần quan tâm tới:

- **Data layout:** dữ liệu nằm liên tiếp hay phân tán; kích thước đối tượng và cấu trúc dữ liệu.
- **Cache:** tỷ lệ dữ liệu được phục vụ từ cache CPU, RAM, cache ứng dụng hay phải truy cập ngoài.
- **Allocation:** số lần cấp phát/giải phóng và áp lực thu gom rác.
- **Vectorization và song song:** thao tác có thể tận dụng SIMD, nhiều lõi hoặc GPU không?
- **I/O:** dữ liệu đang ở RAM, đĩa hay phải truyền qua mạng?

Một mô hình Big-O càng đơn giản càng cần ghi rõ giới hạn của nó khi giải thích kết quả thực nghiệm.

## 4. Tốc độ cục bộ và mức cải thiện toàn hệ thống: định luật Amdahl

Tăng tốc một thành phần không làm toàn bộ chương trình nhanh lên cùng tỷ lệ. Nếu phần cần tối ưu chỉ chiếm tỷ lệ `p` của thời gian ban đầu, và thành phần đó được tăng tốc `s` lần, với các phần khác giữ nguyên, **định luật Amdahl** cho tốc độ tăng tổng thể:

```text
Speedup_total = 1 / ((1 - p) + p / s)
```

Ví dụ, một request mất 400 ms, gồm:

- 120 ms xử lý CPU có thể tối ưu, tức `p = 120/400 = 0,30`.
- 280 ms còn lại dành cho I/O, hàng đợi và các bước không thay đổi.
- Nếu tăng tốc phần CPU **4 lần**, thời gian CPU mới còn 30 ms.

Khi đó thời gian tổng dự kiến là `30 + 280 = 310 ms`; tỷ lệ tăng tốc chỉ khoảng `400/310 ≈ 1,29` lần, dù đoạn xử lý CPU đã nhanh gấp 4. Nếu tăng tốc CPU vô hạn trong cùng giả định, giới hạn tốc độ tăng tổng thể chỉ là `1/(1 - 0,30) ≈ 1,43` lần.

| Phần xử lý | Trước | Sau tối ưu CPU 4 lần |
| --- | ---: | ---: |
| CPU thuộc phạm vi tối ưu | 120 ms | 30 ms |
| Các phần còn lại | 280 ms | 280 ms |
| **Tổng** | **400 ms** | **310 ms** |

Giả định cốt lõi là phần chưa tối ưu **không thay đổi** và các bước không bị chồng lấp khác trước. Trong thực tế, việc giảm CPU có thể làm thay đổi tranh chấp tài nguyên hoặc mô hình tải, nên cần đo lại.

**Quy tắc thực hành:** Trước khi tối ưu một hàm vì thấy thuật toán “xấu”, hãy đo xem nó chiếm bao nhiêu phần trong thời gian hoặc tài nguyên của toàn bộ luồng công việc. Đây là lý do profiling và distributed tracing quan trọng.

## 5. Độ trễ, thông lượng và hàng đợi là những khái niệm khác nhau

**Latency** là thời gian một đơn vị công việc chờ và được xử lý từ mốc bắt đầu đến mốc kết thúc đã chọn. **Throughput** là số đơn vị hoàn thành trong một khoảng thời gian. Hệ thống có thể có throughput cao nhưng một số người dùng vẫn chờ rất lâu.

Ví dụ, dịch vụ xử lý 1.000 yêu cầu/giây nhưng có p99 bằng 4 giây có thể gây trải nghiệm không tốt cho 1% yêu cầu chậm nhất, tùy loại sản phẩm. Ngược lại, một thao tác đòi hỏi nhiều tính toán có thể có latency cao nhưng throughput phù hợp với mục tiêu nghiệp vụ.

### 5.1. P50, p95, p99 và giá trị trung bình

Nếu lấy thời gian của các yêu cầu đã hoàn thành trong một cửa sổ đo:

- **p50** là phân vị 50, đại diện trung vị của tập đo.
- **p95** là phân vị 95, khoảng 95% giá trị không vượt quá ngưỡng này theo cách tính phân vị đã chọn.
- **p99** mô tả phần đuôi chậm hơn của phân bố.
- **Mean** là trung bình cộng, có thể tăng mạnh bởi một số lần chờ cực lâu.

Không có một chỉ số nào đầy đủ mọi góc nhìn. Cần xem tỷ lệ lỗi, timeout, lưu lượng, độ trễ theo phân đoạn và cỡ mẫu. Đặc biệt, các request bị timeout hoặc bị từ chối không nên biến mất khỏi báo cáo chỉ vì chúng không có thời gian hoàn tất thành công.

Ví dụ minh họa: một dịch vụ có phần lớn request khoảng 60 ms, nhưng cứ một số ít request phải chờ hàng giây do truy vấn khóa bảng. Giá trị trung bình có thể che bớt trải nghiệm của nhóm người dùng chậm; các phân vị cao và truy vết theo yêu cầu sẽ giúp thấy vấn đề.

### 5.2. Hàng đợi và tải tăng

Khi tốc độ yêu cầu đến gần khả năng phục vụ, hàng đợi dễ tích lũy và thời gian chờ tăng mạnh, dù chi phí thuật toán cho **một request đơn lẻ** không đổi.

Trong một hệ thống ổn định, định luật Little biểu diễn mối quan hệ:

```text
L = λ × W

L: số đơn vị công việc trung bình trong hệ thống
λ: tốc độ đến/hoàn tất trung bình khi ổn định (đơn vị/giây)
W: thời gian trung bình một đơn vị ở trong hệ thống (giây)
```

Nếu `λ = 100 yêu cầu/giây` và `W = 0,2 giây`, thì `L = 20 yêu cầu` trung bình đang ở trong phạm vi hệ thống được đo (có thể gồm cả đang chờ và đang xử lý). Con số 20 **không đồng nghĩa** cần đúng 20 CPU hoặc worker; loại công việc và cách chờ mới quyết định tài nguyên.

Khi lưu lượng tăng quá khả năng phục vụ trong thời gian dài, không thể giả định một trạng thái ổn định với hàng đợi hữu hạn. Khi đó cần giảm tải, giới hạn đồng thời, mở rộng công suất, áp dụng backpressure hoặc điều chỉnh tính năng thay vì chỉ tối ưu một vòng lặp.

### 5.3. Tăng số worker có luôn tốt?

Không. Thêm worker có thể tăng throughput khi còn tài nguyên dư và công việc cho phép chạy song song. Nhưng thêm quá nhiều worker có thể làm tăng:

- Tranh chấp kết nối cơ sở dữ liệu, khóa dữ liệu và cache.
- Context switching hoặc cạnh tranh CPU.
- Bộ nhớ dùng cho mỗi request và áp lực thu gom rác.
- Số lần retry, timeout và lưu lượng phụ do quá tải dây chuyền.

Cần tìm vùng tải phù hợp qua thử nghiệm, đồng thời quan sát cả latency lẫn throughput. Nếu cơ sở dữ liệu là nút thắt, tăng số worker ứng dụng có thể chỉ đưa nhiều yêu cầu hơn vào hàng đợi của cơ sở dữ liệu.

## 6. Ví dụ tính toán: chọn tối ưu theo nút thắt thực tế

Một API trả danh sách đơn hàng. Nhóm đo một request đại diện trong điều kiện tải thử nghiệm ổn định và nhận được thời gian **giả định minh họa**:

| Bước tuần tự | Thời gian ban đầu |
| --- | ---: |
| Xử lý thuật toán ở ứng dụng | 2 ms |
| 10 truy vấn DB tuần tự, mỗi truy vấn ~15 ms | 150 ms |
| Gọi dịch vụ ngoài | 35 ms |
| Tuần tự hóa và trả kết quả | 8 ms |
| **Tổng** | **195 ms** |

Hai phương án được đề xuất:

**Phương án A — Tối ưu thuật toán ứng dụng:** giảm 2 ms xuống 1 ms, trong khi các thành phần khác không đổi. Tổng dự kiến `194 ms`, chỉ tốt hơn khoảng 0,5%.

**Phương án B — Tối ưu đường truy cập cơ sở dữ liệu:** gom các truy vấn hợp lý thành một truy vấn mất khoảng 25 ms trong điều kiện thử nghiệm, các phần khác giữ nguyên. Tổng dự kiến `2 + 25 + 35 + 8 = 70 ms`, giảm khoảng 64% so với ban đầu.

Hai con số sau tối ưu chỉ có ý nghĩa dưới **giả định đo được**. Việc gom truy vấn có thể đổi tải CPU/DB, bộ nhớ, phân trang hoặc kế hoạch thực thi; cần chạy benchmark và kiểm thử tính đúng đắn trước khi kết luận.

Ví dụ này làm rõ sự khác biệt giữa:

- **Tối ưu một thuật toán:** chọn cách tính ít bước hơn hoặc ít bộ nhớ hơn.
- **Tối ưu hệ thống:** giảm chi phí trên đường đi người dùng thật sự phải chờ, kể cả khi cách tính trong ứng dụng giữ nguyên.
- **Tối ưu theo tải:** xử lý nút thắt xuất hiện ở lưu lượng và dữ liệu thực, có thể khác lúc thử một request riêng lẻ.

## 7. Đo lường đúng để tránh tối ưu theo cảm giác

Tối ưu hiệu năng nên theo một vòng lặp có bằng chứng:

```mermaid
flowchart TD
    A[Xác định mục tiêu và workload] --> B[Đo baseline]
    B --> C[Phân tích profile / trace / metric]
    C --> D[Giả thuyết về nút thắt]
    D --> E[Thay đổi có kiểm soát]
    E --> F[Đo lại và kiểm thử tính đúng]
    F --> G{Đạt mục tiêu mà không làm xấu chỉ số khác?}
    G -- Chưa --> C
    G -- Có --> H[Ghi nhận kết quả và giám sát]
```

### 7.1. Mô tả workload trước khi đo

Một phép đo đáng tin phải nêu rõ:

1. **Dữ liệu:** kích thước, phân bố, độ lệch (skew), tỷ lệ bản ghi trùng và trạng thái cache.
2. **Lưu lượng:** yêu cầu/giây, tỷ lệ người dùng đồng thời, thời gian chạy và các đợt tăng tải.
3. **Loại thao tác:** đọc/ghi, tìm kiếm/sắp xếp, request đơn giản và request tốn tài nguyên.
4. **Môi trường:** cấu hình CPU/RAM, vùng mạng, phiên bản runtime, DB, số replica, chế độ debug hay production.
5. **Mục tiêu:** ví dụ “p95 dưới 300 ms khi lưu lượng đạt 200 request/s và tỷ lệ lỗi nhỏ hơn 0,1%”, nếu đây là cam kết nhóm đã chọn.
6. **Phạm vi đo:** từ điểm nhận request ở gateway đến khi trả phản hồi, hay chỉ thời gian một hàm?

Không nên so hai phiên bản khi một bên dùng cache nóng và bên kia cache lạnh, hoặc dùng dữ liệu nhỏ cho bản mới còn dữ liệu lớn cho bản cũ. Nếu phần mềm có nhiều trạng thái vận hành thì nên đo riêng các trạng thái đó.

### 7.2. Benchmark vi mô bằng Python

Đo vi mô hữu ích khi muốn so sánh hai cách làm cùng một tác vụ, nhưng nó không thay thế phép đo end-to-end. Ví dụ sau so thời gian tra cứu trên `list` và `set` trong một tình huống truy vấn lặp:

```python
from timeit import repeat

items = list(range(10_000))
queries = [9_999, -1] * 100
lookup = set(items)

def search_list():
    return sum(value in items for value in queries)

def search_set():
    return sum(value in lookup for value in queries)

list_times = repeat(search_list, number=1, repeat=5)
set_times = repeat(search_set, number=1, repeat=5)

assert search_list() == search_set()
print("list (best s):", min(list_times))
print("set  (best s):", min(set_times))
```

Cần đọc kết quả đúng ngữ cảnh:

- `set` đã được tạo **trước khi đo**, nên thời gian `search_set` chưa gồm chi phí xây dựng và bộ nhớ phụ. Muốn đánh giá một lần tra cứu duy nhất phải đo cả phần chuẩn bị.
- `min` của các lần chạy là một cách xem thời gian tốt nhất trong mẫu nhỏ, không phải khoảng tin cậy hay đảm bảo sản xuất. Nên xem phân bố nhiều lần chạy khi cần kết luận nghiêm túc.
- Kết quả phụ thuộc Python/runtime, CPU, trạng thái máy và kiểu dữ liệu; không nên tuyên bố một tốc độ cố định cho mọi máy.
- Với chương trình I/O, benchmark vi mô không đo mạng, DB, hàng đợi hay hành vi dưới tải đồng thời.

Để đo một dịch vụ, cần công cụ tạo tải và thu thập metrics/tracing phù hợp. Không nên lấy thời gian chạy một vòng lặp trong Python làm đại diện cho thời gian phản hồi của API.

### 7.3. Profiling, tracing và metrics dùng khi nào?

| Công cụ | Trả lời câu hỏi | Ví dụ tín hiệu |
| --- | --- | --- |
| **Profiler** | Thời gian CPU hoặc tài nguyên tập trung ở hàm/đường gọi nào? | Hàm parse chiếm tỷ lệ CPU lớn |
| **Distributed tracing** | Request chờ ở bước hoặc dịch vụ nào? | 12 span DB nhỏ nhưng nối tiếp nhau |
| **Metrics/time series** | Hành vi hệ thống biến đổi thế nào theo thời gian và tải? | p99 tăng cùng mức kết nối DB |
| **DB query plan** | Truy vấn dùng index/scan/join ra sao? | Scan bảng lớn hoặc sort tốn chi phí |
| **Load test** | Latency, throughput, lỗi và tài nguyên theo tải thực nghiệm? | Đến một mức tải, hàng đợi tăng nhanh |
| **Benchmark vi mô** | Một cách cài đặt cục bộ khác cách kia thế nào? | Tra cứu `set` so với `list` trong mẫu đã chọn |

Cần phân biệt **CPU time** với **wall-clock time**. Chương trình chờ mạng 100 ms có thể dùng rất ít CPU nhưng người dùng vẫn phải đợi 100 ms. Một profiler thiên về CPU có thể không cho thấy toàn bộ thời gian chờ I/O; tracing và đo thời gian kết thúc–bắt đầu ở ranh giới phù hợp có ích hơn.

### 7.4. So sánh trước và sau có kiểm soát

Một báo cáo thay đổi hiệu năng tốt nên có:

```text
Mục tiêu:
Workload + bộ dữ liệu:
Môi trường và phiên bản:
Baseline: latency p50/p95/p99, throughput, lỗi, CPU/RAM/DB
Giả thuyết nút thắt:
Thay đổi:
Sau thay đổi: cùng chỉ số, cùng điều kiện đo
Chênh lệch và độ biến động:
Kiểm thử đúng đắn và tính tương thích:
Rủi ro/tác động phụ:
Kết luận phạm vi áp dụng:
```

Nếu kết quả cải thiện chỉ rất nhỏ so với độ biến động tự nhiên, không nên kết luận bản mới tốt hơn. Có thể tăng số lần đo, cố định điều kiện hoặc thử lại bằng một workload khác để phân biệt tín hiệu với nhiễu.

## 8. Quan hệ giữa hiệu năng và độ tin cậy

**Hiệu năng** và **độ tin cậy (reliability)** liên quan nhưng không đồng nghĩa. Độ tin cậy thường nói đến khả năng cung cấp hành vi đúng và đáp ứng cam kết trong một khoảng thời gian, bao gồm cả lỗi, gián đoạn và phục hồi. Một dịch vụ rất nhanh khi hoạt động nhưng thường xuyên trả lỗi hoặc mất dữ liệu không được xem là đáng tin cậy.

Một số tối ưu có lợi ích và mặt trái cần kiểm chứng:

| Biện pháp | Lợi ích kỳ vọng | Rủi ro / điều kiện cần xem |
| --- | --- | --- |
| Cache | Giảm số lần tính hoặc truy vấn DB | Dữ liệu cũ, hết bộ nhớ, chính sách làm mới |
| Retry sau timeout | Tăng khả năng thành công khi lỗi thoáng qua | Tăng tải, thực hiện lặp tác dụng phụ nếu không idempotent |
| Chạy song song | Rút ngắn đường găng nếu công việc độc lập | Tranh chấp tài nguyên, race condition, chi phí điều phối |
| Batch/bulk request | Giảm số round trip | Tăng kích thước lô, độ trễ chờ đủ lô, sai lệch xử lý lỗi từng phần |
| Nén dữ liệu | Giảm băng thông mạng | Tăng CPU và bộ nhớ giải nén |
| Giới hạn tải (rate limit) | Bảo vệ hệ thống khỏi quá tải dây chuyền | Một số yêu cầu bị từ chối theo chính sách |
| Timeout | Giới hạn thời gian chờ vô hạn | Quá ngắn gây lỗi giả, quá dài giữ tài nguyên lâu |
| Mở rộng replica | Tăng năng lực phục vụ nếu nút thắt phù hợp | Đồng bộ trạng thái, DB chung, chi phí điều phối |

Ví dụ, tăng số lần retry có thể làm tỷ lệ thành công tăng khi lỗi mạng ngắn hạn, nhưng khi cơ sở dữ liệu đang quá tải, retry liên tục có thể khuếch đại sự cố. Vì vậy thường cần timeout hợp lý, giới hạn retry, backoff có jitter, kiểm soát ngân sách thử lại và thao tác có tính lặp an toàn theo hợp đồng.

### 8.1. SLO kết hợp độ trễ và kết quả đúng

**Service level objective (SLO)** là mục tiêu đo được mà đội vận hành chọn cho chất lượng dịch vụ. Ví dụ minh họa:

- Trong cửa sổ 30 ngày, ít nhất 99,9% request hợp lệ hoàn tất thành công theo định nghĩa của sản phẩm.
- Với một loại thao tác cụ thể ở tải mục tiêu, p95 độ trễ dưới 300 ms.
- Dữ liệu đã xác nhận ghi thành công không bị mất sau khởi động lại theo hợp đồng lưu trữ.

Đây là mục tiêu ví dụ, không phải ngưỡng chung cho mọi ứng dụng. Cần định nghĩa rõ request nào được tính, lỗi nào thuộc trách nhiệm dịch vụ, cửa sổ thời gian, nguồn đo, và xử lý request timeout. Cải thiện p50 trong khi tỷ lệ lỗi tăng hoặc p99 xấu đi có thể là một đánh đổi không chấp nhận được.

### 8.2. Khi tối ưu thay đổi tính đúng đắn

Tối ưu thường là phép biến đổi được kỳ vọng **bảo toàn hành vi**. Một cấu trúc dữ liệu mới có thể đổi thứ tự phần tử; batch query có thể làm mất tương ứng giữa bản ghi; cache có thể trả trạng thái cũ; xử lý đồng thời có thể gây race condition. Do đó, cần kiểm thử hồi quy và kiểm thử tích hợp để chứng minh kết quả vẫn đúng, ngoài việc đo tốc độ.

Đặc biệt, với hệ thống tài chính hoặc quyền truy cập, không nên đánh đổi tính toàn vẹn hoặc kiểm soát truy cập chỉ để đạt thông số latency tốt hơn.

## 9. Quy trình quyết định ưu tiên tối ưu

Một cách tiếp cận thực hành gồm các bước sau:

1. **Xác định hành vi mong muốn:** người dùng cần gì, giới hạn độ trễ/throughput nào, mức lỗi cho phép và tải mục tiêu.
2. **Đo baseline:** ghi p50, p95, p99, throughput, lỗi, CPU, RAM, DB, mạng; xác định cửa sổ và phương pháp lấy mẫu.
3. **Tìm điểm chi phối:** dùng profile, trace, query plan và số liệu hàng đợi để biết CPU, dữ liệu, I/O hay dịch vụ ngoài đang giới hạn.
4. **Xét thuật toán tại nút thắt:** nếu CPU/tính toán là vấn đề, cân nhắc Big-O, cấu trúc dữ liệu, số cấp phát, locality và thuật toán thích hợp.
5. **Xét kiến trúc/đường đi nếu nút thắt ở bên ngoài:** số round trip, batching, cache, index, giao thức, timeout, song song có kiểm soát, giới hạn tải.
6. **Chỉ thay đổi một số yếu tố có thể phân biệt tác động:** giúp dễ biết cải thiện đến từ đâu, theo dõi thay đổi khác về hành vi.
7. **Đo lại cùng điều kiện, kiểm thử đúng đắn và rủi ro:** tránh kết luận từ số đo đơn lẻ; xem tail latency, tỷ lệ lỗi và sử dụng tài nguyên.
8. **Giám sát sau triển khai:** theo dõi dữ liệu thực tế, phát hiện hồi quy và chuẩn bị phương án quay lại nếu không đạt mục tiêu.

Không có “thuật toán nhanh nhất” cho mọi workload, cũng không có “kiến trúc nhanh nhất” cho mọi sản phẩm. Lựa chọn hợp lý xuất phát từ ràng buộc và bằng chứng cụ thể.

## 10. Các ngộ nhận thường gặp

| Ngộ nhận | Vì sao chưa đúng | Cách đánh giá tốt hơn |
| --- | --- | --- |
| “`O(1)` chắc chắn nhanh hơn `O(n)`” | Hệ số hằng, khởi tạo và dữ liệu nhỏ có thể đảo thứ tự | Xét `n`, chi phí chuẩn bị và benchmark phù hợp |
| “Tối ưu thuật toán 10 lần thì API nhanh 10 lần” | Thuật toán có thể chỉ chiếm phần nhỏ thời gian request | Dùng profile, trace và định luật Amdahl |
| “CPU thấp nghĩa là ứng dụng nhanh” | CPU có thể rảnh trong lúc chờ DB, mạng hoặc hàng đợi | Đo wall time, I/O, độ trễ và chờ |
| “Trung bình tốt nghĩa là mọi người đều tốt” | Đuôi phân bố có thể rất chậm | Đo p95/p99 và tỷ lệ timeout |
| “Thêm worker luôn tăng throughput” | Có thể chạm nút thắt DB, lock hoặc tài nguyên chung | Load test với đồng thời tăng dần |
| “Index sẽ làm mọi truy vấn nhanh” | Index có chi phí cập nhật và không phù hợp mọi câu truy vấn | Xem query plan, chọn lọc dữ liệu và đo |
| “Cache luôn giúp nhanh mà không đổi hành vi” | Dữ liệu có thể cũ và khó đồng bộ | Kiểm tra chính sách nhất quán, TTL và invalidation |
| “Benchmark một lần là đủ” | Nhiễu từ CPU, cache, GC và môi trường | Lặp đo, ghi phân bố và kiểm soát điều kiện |
| “Test chức năng xanh là tối ưu thành công” | Chưa xác nhận độ trễ, tải, memory hoặc tỷ lệ lỗi | Kết hợp kiểm thử đúng đắn với đo hiệu năng |
| “Độ phức tạp tốt nghĩa là hệ thống sẽ mở rộng tốt” | Có thể bị giới hạn bởi mạng, DB, khóa và dịch vụ ngoài | Đánh giá toàn đường đi tại tải mục tiêu |

## 11. Bài tập thực hành

### Bài tập A — Thuật toán nào phù hợp?

Bạn cần kiểm tra 10.000 mã sản phẩm, mỗi ngày có khoảng 100.000 lần tra cứu, dữ liệu mã ít thay đổi. So sánh việc duyệt danh sách và xây dựng `set` để tra cứu. Hãy phân tích:

1. Chi phí xây dựng dữ liệu và thời gian cho mỗi truy vấn.
2. Tổng chi phí khi chỉ tra cứu một lần so với rất nhiều lần.
3. Bộ nhớ bổ sung và ảnh hưởng tới giới hạn RAM.
4. Cách thiết kế benchmark để có quyết định thực tế.

### Bài tập B — Áp dụng Amdahl

Một request mất 500 ms; trong đó 100 ms là tính toán có thể tối ưu và 400 ms còn lại giữ nguyên. Nếu tăng tốc phần tính toán 5 lần, hãy tính thời gian request mới và hệ số tăng tốc toàn phần. Sau đó giải thích vì sao kết quả không đạt 5 lần.

*Đáp án đối chiếu:* `100/5 + 400 = 420 ms`, hệ số tăng tốc `500/420 ≈ 1,19` lần. Chỉ 20% thời gian ban đầu nằm trong phần được cải thiện.

### Bài tập C — Tìm nút thắt trong API

Một API có p50 90 ms, p99 2.000 ms khi lưu lượng tăng. CPU của dịch vụ luôn dưới 30%, nhưng số kết nối DB chờ tăng mạnh. Hãy nêu ít nhất ba giả thuyết cần kiểm chứng, ví dụ chờ pool kết nối, khóa truy vấn hoặc truy vấn không hiệu quả. Đề xuất metric, span và phép thử giúp phân biệt từng giả thuyết. Giải thích vì sao tối ưu thuật toán xử lý JSON không phải ưu tiên đầu tiên trong trường hợp này.

### Bài tập D — Mối quan hệ giữa tải và thời gian chờ

Hệ thống ổn định hoàn thành trung bình 200 yêu cầu/giây với thời gian trung bình mỗi yêu cầu 0,15 giây (tính từ khi vào ranh giới đo đến khi ra). Dùng định luật Little để tính số yêu cầu trung bình hiện diện trong phạm vi này. Phân biệt số lượng đang trong hệ thống với số worker đang xử lý.

*Đáp án đối chiếu:* `L = 200 × 0,15 = 30` yêu cầu trung bình. Đây là số yêu cầu trong hệ thống theo ranh giới đo, không trực tiếp xác định số worker.

### Bài tập E — Tốc độ và độ tin cậy

Nhóm áp dụng cache để giảm p95 từ 320 ms xuống 140 ms. Sau triển khai, một số người dùng nhìn thấy tồn kho cũ và đặt được hàng đã hết. Hãy xác định hợp đồng dữ liệu đã bị vi phạm, nêu các rủi ro của cache, và đề xuất phép kiểm hồi quy hoặc cơ chế nhất quán phù hợp. Không kết luận tối ưu đã thành công chỉ từ con số p95.

### Bài tập F — Viết kế hoạch đo

Chọn một ứng dụng quen thuộc (tìm kiếm sản phẩm, tra cứu điểm, hoặc quản lý thư viện). Mô tả:

- Một workflow cụ thể và mục tiêu latency/throughput có đơn vị.
- Dữ liệu và phân bố tải đại diện.
- Hai giả thuyết về nút thắt: một liên quan thuật toán, một liên quan hạ tầng/I/O.
- Công cụ hoặc tín hiệu giúp kiểm chứng từng giả thuyết.
- Các kiểm thử bảo vệ tính đúng đắn khi thực hiện tối ưu.
- Tiêu chí chấp nhận, gồm cả hiệu năng và tỷ lệ lỗi.

**Tiêu chí tự đánh giá:** Có thể giải thích bằng con số vì sao tối ưu cục bộ có thể ít ảnh hưởng đến độ trễ tổng thể; biết phân biệt chi phí tiệm cận với thời gian thực; biết lựa chọn phép đo theo nút thắt và không đánh đổi hành vi đúng để lấy tốc độ.

## 12. Ghi nhớ

**Hiệu quả thuật toán** cho ta một mô hình về cách chi phí tính toán hoặc bộ nhớ tăng theo kích thước bài toán. **Hiệu năng hệ thống** là kết quả của thuật toán cùng phần cứng, runtime, bộ nhớ, I/O, mạng, cơ sở dữ liệu, mức tải, hàng đợi và các dịch vụ liên quan. Vì thế một giải pháp tốt cần vừa có cách tính hợp lý, vừa được kiểm chứng trên workload và ranh giới người dùng quan tâm.

Khi gặp hệ thống chậm, hãy bắt đầu bằng **mục tiêu và số đo**, xác định phần thực sự chi phối, rồi mới chọn tối ưu thuật toán, cấu trúc dữ liệu, truy vấn hoặc kiến trúc. Sau thay đổi, đo lại cả độ trễ, thông lượng, tài nguyên, tỷ lệ lỗi và kiểm thử đúng đắn. Đó là cách kết nối tư duy khoa học máy tính với cải thiện hiệu năng bền vững trong hệ thống thực tế.
