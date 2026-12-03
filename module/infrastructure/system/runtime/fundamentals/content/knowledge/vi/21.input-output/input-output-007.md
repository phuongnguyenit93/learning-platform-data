# Sao chép dữ liệu, gom nhiều thao tác và giảm số lần gọi hệ thống

Một thao tác nhập xuất (I/O) thường đi qua nhiều lớp: ứng dụng, runtime hoặc thư viện I/O, kernel, driver và thiết bị lưu trữ hay mạng. Mỗi lần chuyển qua một lớp có thể phát sinh chi phí chuẩn bị tham số, kiểm tra quyền, chuyển chế độ thực thi, quản lý buffer, đồng bộ và chờ hoàn tất. Nếu chương trình gửi rất nhiều mẩu dữ liệu nhỏ bằng những thao tác riêng lẻ, chi phí điều phối có thể lớn so với lượng dữ liệu thực sự được chuyển.

Các kỹ thuật **buffering**, **batching**, **vectored I/O**, **copy avoidance** và một số hình thức **zero-copy** giúp giảm các chi phí này. Tuy nhiên, chúng có thể làm tăng bộ nhớ đệm, thời gian chờ gom dữ liệu, độ phức tạp của ownership và rủi ro tái sử dụng buffer quá sớm.

Bài học thuộc chương **Nhập xuất** của **RUNTIME_FUNDAMENTALS**: tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Trọng tâm là hiểu đường đi của dữ liệu và lựa chọn cách gom thao tác phù hợp với throughput, latency, tính toàn vẹn và giới hạn tài nguyên.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Mô tả các lớp tham gia vào một đường đi I/O từ ứng dụng tới kernel và thiết bị.
2. Phân biệt chi phí sao chép dữ liệu với chi phí gọi hệ thống, chuyển ngữ cảnh và chờ thiết bị.
3. Giải thích buffering và batching, cùng cách chúng giảm số lần thao tác nhỏ.
4. Phân biệt application buffer, runtime buffer, kernel buffer và buffer của thiết bị.
5. Mô tả vectored I/O, scatter-gather và copy avoidance.
6. Giải thích giới hạn của zero-copy và vì sao thuật ngữ này không bảo đảm tuyệt đối không có sao chép.
7. Xử lý partial read/write, flush, backpressure, timeout và lỗi trong pipeline I/O.
8. Đánh giá đánh đổi giữa batch size, throughput, latency và memory footprint.
9. Phân biệt dữ liệu đã vào buffer với dữ liệu đã bền vững trên thiết bị.
10. Đề xuất cách đo lường và kiểm thử để xác nhận batching thực sự cải thiện hệ thống.

## 1. Đường đi của dữ liệu trong I/O

Khi ứng dụng đọc hoặc ghi, yêu cầu thường đi qua nhiều lớp. Cấu trúc cụ thể phụ thuộc hệ điều hành, runtime, driver, thiết bị và API, nhưng mô hình khái quát là:

```mermaid
flowchart LR
    A["Ứng dụng"] --> B["Runtime / thư viện I/O"]
    B --> C["System call / kernel interface"]
    C --> D["Kernel và driver"]
    D --> E["Thiết bị / filesystem / network"]
    E --> D
    D --> C
    C --> B
    B --> A
```

Đường đi có thể bao gồm:
- Kiểm tra tham số và quyền truy cập.
- Chuyển từ user mode sang kernel mode.
- Tra cứu file descriptor, handle hoặc đối tượng I/O.
- Sao chép hoặc ánh xạ dữ liệu giữa các vùng nhớ.
- Đưa yêu cầu vào queue của kernel hoặc thiết bị.
- Chờ hoàn tất hoặc đăng ký callback.
- Cập nhật trạng thái và đánh thức tác vụ chờ.

Không phải API nào cũng thực hiện đủ các bước trên. I/O bất đồng bộ, memory mapping, direct I/O và thiết bị chuyên dụng có thể có đường đi khác.

### 1.1. Vì sao nhiều thao tác nhỏ có thể đắt?

Giả sử ứng dụng cần ghi 100.000 bản ghi nhỏ. Nếu mỗi bản ghi tạo một lời gọi I/O riêng, hệ thống lặp lại nhiều lần phần chi phí cố định: chuẩn bị tham số, đi qua API runtime, đi qua ranh giới kernel, cập nhật metadata, quản lý queue và xử lý completion.

Nếu gom nhiều bản ghi vào một buffer rồi ghi theo lô, phần chi phí cố định có thể được chia sẻ cho nhiều byte dữ liệu hơn.

| Cách ghi | Số thao tác ghi | Kích thước mỗi thao tác | Tổng payload |
| --- | ---: | ---: | ---: |
| Từng bản ghi | 100.000 | 64 byte | 6.400.000 byte |
| Gom 100 bản ghi | 1.000 | 6.400 byte | 6.400.000 byte |
| Gom 1.000 bản ghi | 100 | 64.000 byte | 6.400.000 byte |

Bảng chỉ minh họa số lần gọi. Batch tối ưu còn phụ thuộc thiết bị, giao thức, giới hạn API, latency budget và tải đồng thời.

### 1.2. Phân biệt các loại chi phí

| Loại chi phí | Điều gì xảy ra? | Kỹ thuật có thể giúp |
| --- | --- | --- |
| Call overhead | Chuẩn bị và thực hiện nhiều lời gọi API nhỏ. | Batching, vectored I/O. |
| System-call overhead | Nhiều lần đi qua ranh giới kernel. | Gom yêu cầu, async I/O, API batch. |
| Copy overhead | Byte được sao chép giữa nhiều buffer. | Buffer reuse, scatter-gather, copy avoidance. |
| Context-switch overhead | Thread bị block/đánh thức hoặc chuyển CPU. | Async I/O, queueing, batching phù hợp. |
| Device latency | Thiết bị cần thời gian xử lý. | Queueing, concurrency, pipeline; không loại bỏ latency vật lý. |
| Synchronization overhead | Nhiều worker tranh lock hoặc queue. | Partitioning, per-worker buffer, ownership rõ. |

Các chi phí có liên quan nhưng không giống nhau. Giảm số system call không tự động giảm số byte phải sao chép; zero-copy không tự động giảm độ trễ thiết bị; async I/O không tự động làm dữ liệu được ghi nhanh hơn.

## 2. Các lớp buffer

**Buffer** là vùng lưu tạm dữ liệu trong khi dữ liệu được tạo, gom, chuyển hoặc tiêu thụ. Buffer giúp tách nhịp producer và consumer, đồng thời cho phép xử lý theo khối.

### 2.1. Application buffer

Application buffer do ứng dụng hoặc thành phần cấp cao quản lý, ví dụ:
- Buffer chứa dữ liệu trước khi ghi.
- Buffer nhận dữ liệu sau khi đọc.
- Buffer gom nhiều bản ghi thành một message.
- Buffer chuyển dữ liệu giữa các worker.

Ứng dụng thường biết cấu trúc logic của dữ liệu trong vùng này, chẳng hạn header, payload, record hoặc delimiter.

### 2.2. Runtime/library buffer

Runtime hoặc thư viện I/O có thể duy trì buffer trung gian để:
- Gom nhiều lần ghi nhỏ thành một lần ghi lớn hơn.
- Giữ dữ liệu đọc trước khi ứng dụng yêu cầu.
- Chuyển đổi encoding hoặc định dạng.
- Quản lý dữ liệu chưa được flush.
- Tối ưu truy cập theo block.

Một API có buffering có thể trả về ngay khi dữ liệu đã được chép vào buffer runtime, dù kernel hoặc thiết bị chưa nhận dữ liệu.

### 2.3. Kernel buffer và device buffer

Kernel hoặc driver có thể dùng buffer/queue để quản lý dữ liệu đang chờ I/O. Thiết bị cũng có thể có bộ đệm hoặc queue riêng.

```mermaid
flowchart TB
    A["Application buffer"] --> B["Runtime buffer"]
    B --> C["Kernel buffer / queue"]
    C --> D["Driver / device queue"]
    D --> E["Thiết bị"]
    E --> D
    D --> C
    C --> B
    B --> A
```

Nhiều lớp buffer có thể tăng hiệu quả, nhưng cũng làm rõ hơn câu hỏi “dữ liệu đã đi tới đâu”. Khi có lỗi hoặc shutdown, cần biết buffer nào còn chứa dữ liệu chưa được chuyển tiếp.

### 2.4. Buffering không đồng nghĩa batching

- **Buffering:** giữ dữ liệu tạm trong một vùng để tách producer và consumer hoặc gom dữ liệu.
- **Batching:** xử lý nhiều phần tử hoặc nhiều yêu cầu trong một lượt.

Có thể buffer mà chưa batch, ví dụ stream reader đọc trước vài kilobyte để phục vụ các lần đọc nhỏ. Có thể batch bằng API nhận danh sách yêu cầu mà không cần một buffer payload lớn duy nhất.

### 2.5. Buffer reuse

Tạo và hủy buffer liên tục có thể gây chi phí cấp phát, áp lực GC hoặc phân mảnh. Reuse buffer có thể giảm chi phí:
- Cấp một nhóm buffer theo kích thước phổ biến.
- Trả buffer về pool sau khi I/O hoàn tất.
- Reset vị trí đọc/ghi trước khi dùng lại.
- Giới hạn tổng dung lượng pool.
- Không tái sử dụng buffer khi kernel, driver hoặc task bất đồng bộ vẫn còn truy cập.

Việc hàm gửi dữ liệu đã trả về không nhất thiết có nghĩa thiết bị đã đọc xong buffer. Cần dựa vào hợp đồng completion của API.

## 3. Buffering theo hướng đọc và ghi

### 3.1. Read buffering

Khi ứng dụng cần đọc từng byte hoặc record nhỏ, runtime có thể đọc một khối lớn vào buffer rồi trả dần các phần nhỏ cho caller.

```mermaid
flowchart LR
    A["Thiết bị / file"] -->|"Đọc một khối"| B["Read buffer"]
    B --> C["Record 1"]
    B --> D["Record 2"]
    B --> E["Record 3"]
    B --> F["Record tiếp theo"]
```

Lợi ích:
- Giảm số lần gọi read nhỏ.
- Tận dụng truy cập tuần tự.
- Giảm chi phí điều phối khi caller đọc từng record.
- Cho phép parser xử lý theo đơn vị logic.

Hạn chế:
- Có thể đọc trước dữ liệu chưa cần.
- Tốn bộ nhớ cho buffer.
- Dữ liệu có thể bị giữ trong buffer khi nguồn cần cập nhật.
- Với stream tương tác, chờ gom đủ dữ liệu có thể làm tăng latency.

### 3.2. Write buffering

Write buffer giữ dữ liệu do ứng dụng tạo ra rồi gửi theo khối khi:
- Buffer đạt ngưỡng dung lượng.
- Đủ số phần tử.
- Gặp delimiter hoặc ranh giới message.
- Ứng dụng gọi flush.
- Hết deadline hoặc tới timer.
- Thành phần đóng hoặc kết thúc phase.

```mermaid
flowchart TD
    A["Ứng dụng tạo dữ liệu"] --> B["Thêm vào write buffer"]
    B --> C{"Đạt ngưỡng hoặc tới điểm flush?"}
    C -->|Chưa| B
    C -->|Rồi| D["Gửi batch xuống lớp I/O"]
    D --> E["Theo dõi tiến độ / xử lý phần còn lại"]
    E --> F["Buffer sẵn sàng cho lượt tiếp"]
```

Write buffering giảm số thao tác nhỏ nhưng có thể giữ dữ liệu chưa được gửi. Nếu tiến trình crash trước khi flush, dữ liệu chỉ tồn tại trong buffer bộ nhớ có thể mất.

### 3.3. Chọn kích thước buffer

Buffer nhỏ:
- Ít dùng bộ nhớ.
- Dễ flush thường xuyên.
- Có thể tăng số lần I/O.
- Có thể giảm latency cho message nhỏ.

Buffer lớn:
- Gom được nhiều dữ liệu.
- Có thể cải thiện throughput.
- Tăng memory footprint.
- Có thể tăng thời gian chờ đủ dữ liệu.
- Tăng lượng dữ liệu có nguy cơ mất nếu chưa flush.

Kích thước nên dựa trên phân bố payload, tốc độ producer, tốc độ consumer, latency budget và giới hạn bộ nhớ.

## 4. Batching: gom nhiều thao tác thành một lượt

**Batching** là gom nhiều đơn vị công việc thành một nhóm để xử lý bằng một lượt điều phối hoặc một lời gọi API.

Ví dụ, thay vì gọi write cho từng record:
1. Thu thập nhiều record.
2. Mã hóa chúng vào batch buffer hoặc danh sách segment.
3. Gửi batch bằng một thao tác.
4. Theo dõi số byte đã được chấp nhận.
5. Tiếp tục xử lý phần chưa hoàn tất nếu cần.

### 4.1. Chia sẻ chi phí cố định

Nếu một thao tác có chi phí cố định C và chi phí theo byte là V, gửi N record riêng có thể tốn gần N lần C. Gom N record vào một batch có thể trả C ít lần hơn, dù chi phí xử lý payload vẫn còn.

\[
T_{\text{separate}} \approx N \cdot C + V_{\text{total}}
\]

\[
T_{\text{batch}} \approx C + V_{\text{total}} + B
\]

Trong đó B là chi phí gom batch, sao chép hoặc mã hóa thêm. Batching có lợi khi chi phí giảm được lớn hơn chi phí gom và chờ. Đây là mô hình khái niệm, không phải công thức dự đoán chính xác cho mọi API.

### 4.2. Các điều kiện flush

- **Theo kích thước:** gửi khi tổng payload đạt ngưỡng byte.
- **Theo số lượng:** gửi khi đủ N record.
- **Theo thời gian:** gửi theo chu kỳ hoặc deadline.
- **Theo sự kiện:** gửi khi có message cần chuyển ngay.
- **Theo vòng đời:** flush phần còn lại khi transaction hoặc thành phần chuẩn bị kết thúc.

Một chính sách thực tế thường flush khi điều kiện đầu tiên xảy ra.

```mermaid
flowchart TD
    A["Batch đang tích lũy"] --> B{"Đạt max bytes?"}
    B -->|Có| F["Flush batch"]
    B -->|Không| C{"Đạt max items?"}
    C -->|Có| F
    C -->|Không| D{"Hết thời gian chờ?"}
    D -->|Có| F
    D -->|Không| E{"Shutdown hoặc flush bắt buộc?"}
    E -->|Có| F
    E -->|Không| A
```

### 4.3. Batch và thứ tự

Gom nhiều thao tác không được làm thay đổi thứ tự nghiệp vụ nếu thứ tự là một phần của hợp đồng. Một batch có thể chứa:
- Các bản ghi độc lập có thể xử lý theo bất kỳ thứ tự nào.
- Các thao tác cần giữ thứ tự trong cùng một key.
- Một nhóm thao tác phải commit như transaction.
- Các message có quan hệ phụ thuộc.

Cần phân biệt thứ tự trong batch, giữa các batch và thứ tự hoàn tất ở tầng thiết bị hoặc dịch vụ từ xa.

## 5. Giảm số lần gọi hệ thống

**System call** là giao diện để chương trình yêu cầu kernel thực hiện thao tác được bảo vệ, như đọc/ghi file, gửi/nhận dữ liệu, tạo tài nguyên hoặc chờ sự kiện. System call thường có chi phí cố định và có thể dẫn tới chuyển chế độ thực thi.

### 5.1. Gom nhiều lần write

Thay vì ghi header, metadata, payload và delimiter bằng nhiều thao tác riêng, ứng dụng có thể:
- Tạo một buffer chứa cả message.
- Hoặc truyền nhiều segment qua vectored I/O nếu API hỗ trợ.

Hai cách có thể giảm số lần gọi write, nhưng khác nhau về sao chép và ownership của buffer.

### 5.2. Gộp thao tác ở API cấp cao

Một API batch có thể nhận nhiều lệnh trong một lần gọi, ví dụ:
- Đọc nhiều block.
- Gửi nhiều message.
- Ghi nhiều record database.
- Nộp nhiều I/O request vào queue.
- Lấy nhiều completion trong một lượt.

Batch API có thể giảm overhead gọi và quản lý, nhưng không nhất thiết gộp mọi thao tác thành một system call duy nhất; implementation có thể chia nhỏ hoặc xử lý nhiều lượt bên trong.

### 5.3. Async I/O và batching

Async I/O cho phép submit yêu cầu rồi nhận completion sau, giúp caller không phải block thread chờ từng thao tác. Một số API cho phép submit nhiều yêu cầu và lấy nhiều completion cùng lúc.

- Async giảm việc giữ thread trong lúc chờ.
- Batching giảm số lần submit/dispatch hoặc chi phí cố định cho nhiều thao tác.

Có thể dùng cả hai cùng lúc.

### 5.4. Giới hạn API

API hệ thống có thể giới hạn số segment, số request outstanding, kích thước transfer, alignment của buffer, số handle trong wait set hoặc kích thước queue. Ứng dụng cần chia batch theo giới hạn API và xử lý trường hợp một batch bị từ chối hoặc chỉ được chấp nhận một phần.

## 6. Vectored I/O và scatter-gather

**Vectored I/O** cho phép một thao tác đọc hoặc ghi làm việc với nhiều vùng buffer thay vì yêu cầu ứng dụng ghép tất cả dữ liệu vào một buffer liên tục. **Gather** gom nhiều segment thành luồng logic; **scatter** phân phối dữ liệu đọc được vào nhiều buffer.

```mermaid
flowchart LR
    A["Header buffer"] --> D["Gather write"]
    B["Metadata buffer"] --> D
    C["Payload buffer"] --> D
    D --> E["Một luồng dữ liệu đầu ra"]
```

Lợi ích:
- Không cần luôn ghép các segment thành buffer lớn.
- Có thể giảm một lần copy do ứng dụng tự thực hiện.
- Giữ cấu trúc dữ liệu ở các vùng riêng.
- Có thể giảm số lần gọi read/write.
- Hợp với protocol có header và payload tách biệt.

Cần kiểm tra:
- Giới hạn số segment.
- Thứ tự segment.
- Hỗ trợ partial read/write.
- Alignment và lifetime của từng segment.
- API có giữ tham chiếu buffer sau khi submit hay không.

Vectored I/O không tự bảo đảm kernel hoặc driver không sao chép dữ liệu. Nó chỉ cho phép mô tả nhiều vùng dữ liệu trong một yêu cầu; đường đi bên dưới phụ thuộc implementation.

## 7. Copy avoidance và zero-copy

### 7.1. Chi phí sao chép

Một lần copy có thể tiêu thụ băng thông bộ nhớ, chu kỳ CPU, cache capacity, năng lượng và thời gian giữ buffer nguồn/đích. Với payload lớn hoặc tốc độ dữ liệu cao, số lần copy có thể trở thành nút thắt. Với payload nhỏ, copy đơn giản đôi khi rẻ hơn quản lý một đường đi phức tạp.

### 7.2. Copy avoidance

**Copy avoidance** là thiết kế giảm các bản sao không cần thiết. Ví dụ:
- Ghi trực tiếp từ buffer ứng dụng nếu API cho phép.
- Dùng buffer pool để tránh tạo buffer mới.
- Dùng vectored I/O thay vì ghép segment.
- Truyền handle hoặc reference tới vùng dữ liệu được chia sẻ theo hợp đồng.
- Dùng memory mapping cho mẫu truy cập phù hợp.

Mục tiêu là loại bỏ bản sao trung gian mà vẫn giữ đúng ownership, isolation và tính toàn vẹn.

### 7.3. Zero-copy theo đường đi cụ thể

**Zero-copy** thường chỉ một đường truyền dữ liệu tránh một số lần copy giữa các vùng nhớ CPU mà cách làm thông thường sẽ thực hiện. Nó không có nghĩa mọi thành phần đều không sao chép byte trong mọi bước.

Một số cơ chế có thể dùng:
- Kernel tham chiếu tới page hoặc buffer đã pin.
- Chuyển quyền sở hữu buffer giữa các lớp.
- Memory mapping để ứng dụng truy cập vùng được ánh xạ.
- Thiết bị DMA đọc/ghi trực tiếp vùng phù hợp.
- Kernel chuyển page reference thay vì copy payload.

Vẫn có thể phát sinh copy khi chuyển đổi encoding/định dạng, buffer không đáp ứng alignment, dữ liệu cần mã hóa/nén, kernel phải gom dữ liệu hoặc driver không hỗ trợ đường đi mong muốn.

### 7.4. Đánh đổi

| Lợi ích tiềm năng | Chi phí hoặc rủi ro |
| --- | --- |
| Giảm CPU dùng cho copy. | Quản lý buffer và ownership phức tạp hơn. |
| Giảm băng thông bộ nhớ. | Có thể cần pin page, làm giảm khả năng di chuyển/thu hồi trang. |
| Giảm latency cho payload lớn. | Thiết lập đường đi có thể tốn chi phí với payload nhỏ. |
| Giảm buffer trung gian. | Cần giữ buffer lâu hơn tới completion. |
| Tăng throughput. | Tăng memory footprint nếu buffer bị giữ in-flight. |
| Giảm thao tác ghép dữ liệu. | Khó debug hơn khi dữ liệu được chia sẻ giữa nhiều lớp. |

### 7.5. Ví dụ truyền file qua socket

Một đường đi thông thường có thể đọc file vào buffer ứng dụng, copy sang buffer thư viện mạng rồi copy sang buffer kernel. Một API copy-avoidance có thể cho kernel hoặc subsystem truyền dữ liệu từ file tới socket mà không đưa toàn bộ payload qua buffer ứng dụng.

Mức độ tránh copy phụ thuộc hệ điều hành, filesystem, socket, driver, mã hóa và API. Cần đo trên đúng đường đi triển khai.

## 8. Buffer ownership và thời gian sống

Giảm copy thường làm các lớp chia sẻ buffer hoặc tham chiếu tới cùng vùng nhớ. Vì vậy, ownership và lifetime phải rõ ràng.

### 8.1. Khi nào được tái sử dụng buffer?

Buffer chỉ được tái sử dụng khi mọi bên có quyền truy cập đã hoàn tất theo hợp đồng. Với synchronous I/O, API có thể bảo đảm buffer không còn được sử dụng khi lời gọi trả về. Với asynchronous I/O, buffer có thể phải giữ nguyên tới khi nhận completion.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant R as Runtime / I/O
    participant D as Thiết bị
    A->>R: Submit buffer B
    R->>D: Bắt đầu I/O bất đồng bộ
    Note over A,D: B vẫn đang được sử dụng
    D-->>R: Completion
    R-->>A: Báo hoàn tất
    A->>A: Tái sử dụng hoặc trả B về pool
```

Không được sửa, giải phóng hoặc trả buffer về pool trước mốc completion nếu API yêu cầu giữ buffer ổn định. Làm vậy có thể khiến thiết bị đọc dữ liệu đã thay đổi hoặc ghi vào vùng nhớ đã được cấp cho đối tượng khác.

### 8.2. Ownership transfer

Một số API chuyển quyền sở hữu buffer khi submit; caller không được tiếp tục sửa buffer cho tới khi quyền được trả lại. API khác chỉ mượn buffer và yêu cầu caller giữ lifetime. Cần đọc rõ hợp đồng.

### 8.3. Shared buffer và race condition

Nếu producer tiếp tục ghi vào buffer trong lúc consumer hoặc thiết bị đang đọc, dữ liệu có thể bị trộn giữa hai phiên bản. Các cách kiểm soát:
- Một owner tại một thời điểm.
- Hai buffer luân phiên (double buffering).
- Ring buffer có chỉ số producer/consumer.
- Immutable buffer sau khi publish.
- Lock hoặc atomic protocol phù hợp.

### 8.4. Pool và giới hạn dung lượng

Pool giúp tái sử dụng nhưng có thể giữ nhiều bộ nhớ nhàn rỗi. Nên có max buffer count/bytes, lớp kích thước, chính sách trim, timeout cho buffer đang mượn và metrics về in-use/idle/pending. Cần xử lý rõ khi pool cạn.

## 9. Partial read và partial write

Một lời gọi read/write không phải lúc nào cũng xử lý hết số byte yêu cầu. API có thể trả về số byte đã chuyển, báo cần thử lại, báo EOF hoặc trả lỗi.

### 9.1. Partial write

Nếu yêu cầu ghi 10.000 byte nhưng API chỉ chấp nhận 4.000 byte, phần còn lại vẫn cần được xử lý. Ứng dụng phải cập nhật offset và tiếp tục theo hợp đồng.

```text
offset = 0

while offset < total_bytes:
    n = write(buffer[offset : total_bytes])

    if n > 0:
        offset = offset + n
    else if operation_would_block:
        wait_for_writable()
    else:
        handle_error()
```

Đây là giả mã khái niệm. API thực tế có thể dùng iovec, handle, completion queue hoặc trạng thái khác.

### 9.2. Partial read

Read có thể trả ít byte hơn số byte yêu cầu mà không phải lỗi. Với stream, một lần read không nhất thiết tương ứng một message hoàn chỉnh. Parser cần tích lũy dữ liệu tới khi đủ header/payload hoặc phát hiện EOF.

### 9.3. EOF khác với dữ liệu rỗng

EOF báo nguồn không còn byte tiếp theo theo ngữ nghĩa API. Nó khác với một lần đọc tạm thời không có dữ liệu trong chế độ nonblocking hoặc một message có payload length bằng 0. Cần phân biệt trạng thái trả về thay vì chỉ nhìn số byte.

### 9.4. Retry phải an toàn

Khi retry thao tác ghi hoặc gửi mạng, cần biết phần nào đã được chấp nhận. Gửi lại toàn bộ batch sau partial completion có thể tạo dữ liệu lặp. Cần theo dõi offset, sequence number hoặc idempotency theo giao thức.

## 10. Flush, close và durability

Các lớp buffer tạo ra nhiều mốc “đã ghi” khác nhau:

1. Dữ liệu được ứng dụng tạo.
2. Dữ liệu được chép vào buffer ứng dụng/runtime.
3. Runtime chuyển dữ liệu xuống kernel.
4. Kernel chấp nhận dữ liệu vào page cache hoặc queue.
5. Thiết bị nhận lệnh ghi.
6. Thiết bị xác nhận hoàn tất theo hợp đồng.
7. Dữ liệu đạt mức bền vững mà hệ thống yêu cầu.

Không phải mọi API flush đều bảo đảm dữ liệu đã nằm bền vững trên thiết bị. Flush ở tầng runtime có thể chỉ đẩy buffer runtime xuống kernel; durability có thể cần API sync hoặc cơ chế commit riêng.

### 10.1. Flush

Flush thường yêu cầu đẩy dữ liệu đang chờ ở một lớp buffer xuống lớp tiếp theo. Cần biết flush áp dụng cho buffer nào và bảo đảm gì.

### 10.2. Close

Close thường kết thúc handle hoặc stream và có thể flush phần dữ liệu còn lại theo hợp đồng API. Nhưng close không phải lúc nào cũng tương đương durability trên thiết bị.

### 10.3. Durability

**Durability** là yêu cầu dữ liệu vẫn tồn tại sau một sự cố thuộc phạm vi cam kết, ví dụ process crash, OS crash hoặc mất điện. Mức bảo đảm tùy filesystem, thiết bị, cache controller, API sync và transaction protocol.

Với dữ liệu quan trọng:
- Xác định sự cố nào cần chịu được.
- Dùng flush/sync/commit đúng tầng.
- Kiểm tra thứ tự ghi dữ liệu và metadata.
- Xử lý lỗi khi flush/close.
- Không báo thành công trước mốc mà hợp đồng yêu cầu.

### 10.4. Flush quá thường xuyên

Flush mỗi record có thể làm mất lợi ích batching và tăng latency. Flush quá ít có thể làm tăng lượng dữ liệu chưa được đẩy xuống tầng tiếp theo. Chính sách nên dựa trên độ quan trọng dữ liệu, khả năng chấp nhận mất dữ liệu, throughput, latency, buffer size và ranh giới transaction.

## 11. Backpressure và giới hạn hàng đợi

Nếu producer tạo dữ liệu nhanh hơn consumer hoặc thiết bị có thể xử lý, buffer và queue sẽ tăng. Không giới hạn có thể làm tăng memory footprint, latency và cuối cùng cạn bộ nhớ.

**Backpressure** là cơ chế điều chỉnh tốc độ producer dựa trên khả năng tiếp nhận của downstream.

```mermaid
flowchart LR
    P["Producer"] --> Q["Bounded buffer / queue"]
    Q --> C["Consumer / I/O device"]
    Q -.->|"đầy"| B["Backpressure"]
    B -.-> P
```

Khi queue đầy, hệ thống có thể:
- Chặn producer tới khi có chỗ.
- Trả lỗi hoặc từ chối dữ liệu.
- Giảm tốc độ producer.
- Gộp hoặc loại bỏ dữ liệu theo policy.
- Ghi dữ liệu tạm ra storage khác.
- Điều chỉnh số worker hoặc mức concurrency.

Chọn policy phải dựa trên semantics. Không phải dữ liệu nào cũng có thể bỏ; không phải producer nào cũng có thể block an toàn.

### 11.1. Bounded queue

Queue có giới hạn tạo ra giới hạn rõ cho bộ nhớ đang chờ. Nếu mỗi item có kích thước biến động, giới hạn số item có thể chưa đủ; cần thêm max bytes hoặc giới hạn payload.

### 11.2. Backpressure trong network

Nếu receiver chậm, sender cần điều chỉnh tốc độ gửi. TCP có flow control và congestion control ở tầng giao thức; ứng dụng vẫn có thể cần bounded buffer, giới hạn số request outstanding và policy khi downstream chậm.

Không nên nhầm flow control ở transport với backpressure hoàn chỉnh của pipeline ứng dụng. Một queue trong process có thể tiếp tục tích lũy dữ liệu dù socket có cơ chế điều tiết.

## 12. Đánh đổi giữa throughput và latency

Batching thường tăng throughput bằng cách giảm chi phí cố định trên mỗi đơn vị dữ liệu. Nhưng chờ đủ batch có thể làm tăng latency.

### 12.1. Batch nhỏ

- Bắt đầu gửi sớm.
- Latency thường thấp hơn khi tải thấp.
- Nhiều lần gọi hơn.
- Có thể giảm hiệu quả thiết bị hoặc tăng overhead.

### 12.2. Batch lớn

- Amortize chi phí gọi và dispatch tốt hơn.
- Có thể tăng throughput.
- Chờ lâu hơn để tích lũy dữ liệu.
- Tăng memory footprint và lượng dữ liệu in-flight.
- Một lỗi có thể ảnh hưởng nhiều phần tử cùng batch.

### 12.3. Batch size và thời gian chờ

Một chính sách có thể flush khi đạt kích thước hoặc hết thời gian chờ, tùy điều kiện nào tới trước.

```mermaid
flowchart TD
    A["Nhận item"] --> B["Thêm vào batch"]
    B --> C{"Đủ batch size?"}
    C -->|Có| F["Submit"]
    C -->|Không| D{"Đã hết max wait?"}
    D -->|Có| F
    D -->|Không| A
    F --> G["Xử lý completion"]
    G --> H["Bắt đầu batch mới"]
```

### 12.4. Không tối ưu chỉ theo throughput

Batch lớn có thể tăng throughput trung bình nhưng làm p95/p99 latency xấu đi. Cần đo:
- Throughput theo byte/record/request.
- Latency trung bình và phân vị cao.
- Queue wait time.
- Batch fill ratio.
- Số lần submit và completion.
- Memory footprint và số buffer in-flight.
- Tỷ lệ lỗi, retry và partial completion.

## 13. I/O đồng bộ và bất đồng bộ trong pipeline

### 13.1. Synchronous I/O

Trong synchronous I/O, caller thường chờ lời gọi hoàn tất hoặc trả về trạng thái theo API. Cách này đơn giản khi số thao tác ít hoặc latency được chấp nhận. Nhưng nếu nhiều thao tác chậm, thread có thể bị giữ trong lúc chờ.

### 13.2. Asynchronous I/O

Async I/O cho phép submit yêu cầu rồi tiếp tục công việc khác. Khi thao tác hoàn tất, runtime nhận completion hoặc callback.

```mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant R as Runtime
    participant D as Thiết bị
    A->>R: Submit read/write
    R->>D: Nộp yêu cầu
    R-->>A: Trả quyền thực thi
    Note over A: Làm công việc khác
    D-->>R: Completion
    R-->>A: Callback / continuation
```

Async I/O giúp tận dụng worker tốt hơn khi có nhiều thao tác chờ. Nó cũng làm phức tạp lifetime buffer, thứ tự completion, cancellation và error handling.

### 13.3. Pipeline

Pipeline chia công việc thành các stage:
1. Producer tạo dữ liệu.
2. Encoder/formatter chuẩn bị buffer.
3. I/O stage gửi hoặc ghi.
4. Completion stage xác nhận.
5. Consumer tiếp tục xử lý.

Mỗi stage có thể có queue và giới hạn riêng. Nếu một stage chậm, backpressure cần lan ngược để tránh queue tăng vô hạn.

### 13.4. Completion order khác submission order

Một số API có thể hoàn tất yêu cầu theo thứ tự khác thứ tự submit. Nếu ứng dụng cần giữ thứ tự logic, cần sequence number, reorder buffer hoặc giới hạn số yêu cầu outstanding phù hợp.

Không được giả định batch submit nhiều request sẽ được hoàn tất theo đúng thứ tự gửi, trừ khi API/protocol bảo đảm.

## 14. Thiết kế một đường I/O hiệu quả và an toàn

Trước khi tối ưu, hãy mô tả:
- Kích thước và phân bố payload.
- Số lượng thao tác mỗi giây.
- Tốc độ producer và consumer.
- Latency budget.
- Giới hạn memory và queue.
- Bảo đảm ordering và durability.
- Hành vi khi partial I/O hoặc lỗi.
- Lifetime buffer và ownership.
- Khả năng hỗ trợ của runtime, OS và thiết bị.

### 14.1. Quy trình thiết kế

1. Đo baseline với workload thực tế.
2. Xác định chi phí chủ yếu là call overhead, copy, waiting hay device latency.
3. Gom các thao tác nhỏ nếu chi phí cố định đáng kể.
4. Chọn buffer size và flush policy theo latency/memory budget.
5. Dùng vectored I/O nếu dữ liệu đã nằm ở nhiều segment.
6. Xem xét copy avoidance/zero-copy khi payload lớn và đường đi hỗ trợ.
7. Đặt bounded queue và backpressure.
8. Xử lý partial read/write và completion rõ ràng.
9. Xác định flush, close và durability semantics.
10. Đo lại dưới tải thấp, tải cao và lỗi để xác nhận lợi ích.

### 14.2. Bảng quyết định

| Tình huống | Kỹ thuật nên cân nhắc | Điều cần chú ý |
| --- | --- | --- |
| Nhiều write nhỏ liên tiếp | Write buffering và batching | Flush deadline và crash loss. |
| Nhiều segment tạo thành một message | Vectored/gather I/O | Segment limit và buffer lifetime. |
| Đọc stream theo record nhỏ | Read buffering | Read-ahead và message boundary. |
| Payload lớn, copy tốn CPU | Copy avoidance/zero-copy phù hợp | API/driver support và ownership. |
| Nhiều I/O đang chờ | Async I/O và bounded in-flight queue | Completion, cancellation và ordering. |
| Producer nhanh hơn consumer | Backpressure và bounded queue | Block, reject, drop hay persist. |
| Cần ghi dữ liệu bền vững | Flush/sync/transaction theo hợp đồng | Durability boundary và error handling. |
| Nhiều buffer cấp phát lặp lại | Buffer pool/reuse | Max bytes và không reuse sớm. |

## 15. Ví dụ tổng hợp: ghi log theo batch

Giả sử một service tạo nhiều log event nhỏ. Ghi từng event riêng lẻ làm tăng số lần gọi I/O và overhead.

### 15.1. Ghi từng event

```text
for each event:
    encoded = encode(event)
    write(file, encoded)
```

Cách này đơn giản nhưng có thể tạo nhiều thao tác nhỏ. Nếu mỗi write chỉ ghi một lượng byte nhỏ, overhead gọi và quản lý có thể chiếm tỷ lệ lớn.

### 15.2. Gom vào buffer

```text
buffer = acquire_buffer()

for each event:
    encoded = encode(event)
    append(buffer, encoded)

    if buffer.bytes >= max_bytes or deadline_reached():
        write_all_or_track_partial(file, buffer)
        wait_or_handle_completion()
        reset(buffer)

flush_remaining_data()
release_buffer_when_safe()
```

Cần xử lý thêm:
- Buffer đầy giữa một record: không cắt record nếu format yêu cầu tính toàn vẹn.
- Partial write: tiếp tục từ offset chưa ghi.
- Lỗi ghi: ghi nhận batch nào đã được chấp nhận.
- Shutdown: flush phần còn lại theo chính sách.
- Buffer pool: chỉ trả buffer khi I/O đã hoàn tất.
- Durability: flush của thư viện có thể chưa đủ nếu log cần tồn tại sau crash.

### 15.3. Batch có thể làm thay đổi ngữ nghĩa?

Nếu hệ thống chỉ cần log theo thứ tự trong một worker, batch thường có thể giữ thứ tự đó. Nhưng nhiều worker cùng ghi vào một file có thể tạo thứ tự xen kẽ. Nếu cần thứ tự toàn cục, có thể dùng một logging worker duy nhất, sequence number hoặc cơ chế serialization phù hợp.

Nếu log dùng để audit hoặc phục hồi, cần xác định mốc nào được coi là đã commit. Không nên báo sự kiện đã bền vững chỉ vì nó đã vào buffer ứng dụng.

## 16. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| "Mỗi lời gọi write tương ứng một lần ghi vật lý xuống thiết bị." | Lời gọi có thể chỉ đưa dữ liệu vào runtime/kernel buffer; thiết bị có thể ghi sau. |
| "Buffering và batching là cùng một việc." | Buffering giữ dữ liệu tạm; batching gom nhiều phần tử/yêu cầu thành một lượt xử lý. |
| "Ít system call hơn luôn nhanh hơn." | Batch quá lớn, copy thêm hoặc chờ lâu có thể làm latency và memory footprint xấu đi. |
| "Async I/O tự động giảm số lần copy." | Async chủ yếu thay đổi cách chờ và điều phối; copy path phụ thuộc API. |
| "Vectored I/O là zero-copy." | Vectored I/O mô tả nhiều segment trong một yêu cầu; kernel/driver vẫn có thể copy. |
| "Zero-copy nghĩa là không có byte nào được sao chép." | Thuật ngữ thường chỉ tránh một số copy trong đường đi cụ thể; chuyển đổi và thiết bị vẫn có thể copy. |
| "Buffer có thể reuse ngay sau submit." | Async I/O có thể tiếp tục truy cập buffer tới khi completion hoặc mốc API quy định. |
| "Một lần read luôn trả đủ số byte yêu cầu." | Read có thể trả partial data, EOF hoặc trạng thái would-block. |
| "Flush đồng nghĩa dữ liệu đã bền vững." | Flush có thể chỉ đẩy dữ liệu sang lớp kế tiếp; durability phụ thuộc API sync/commit. |
| "Close bảo đảm mọi dữ liệu đã xuống thiết bị." | Close semantics phụ thuộc API và không nhất thiết bảo đảm chống mất điện. |
| "Queue càng lớn càng tốt." | Queue lớn có thể che nghẽn, tăng latency và làm cạn bộ nhớ; cần bounded queue/backpressure. |
| "Batch lớn nhất luôn cho throughput cao nhất." | Thiết bị, cache, queue, latency và concurrency quyết định điểm tối ưu. |
| "Partial write là lỗi bất thường." | Partial completion là hành vi hợp lệ của nhiều API và phải được xử lý. |

## 17. Bài tập tự kiểm tra

### Bài 1. Nhiều write nhỏ

Một chương trình ghi 50.000 record, mỗi record 80 byte. Hãy so sánh ghi từng record với batch 100 record.

- Số lần gọi ghi thay đổi thế nào?
- Chi phí nào được giảm?
- Chi phí mới nào có thể xuất hiện?

**Gợi ý:** Số lần gọi lý tưởng giảm từ 50.000 xuống 500 nếu mỗi batch được ghi bằng một thao tác. Giảm call/system-call overhead; phát sinh chi phí gom, copy hoặc chờ batch.

### Bài 2. Chọn buffer size

Một dịch vụ gửi message nhỏ với tải thấp vào ban đêm và tải cao ban ngày.

- Vì sao chỉ flush khi buffer đầy có thể gây latency cao lúc tải thấp?
- Vì sao chỉ flush theo timer có thể làm tăng số lần gọi lúc tải cao?
- Hãy đề xuất policy kết hợp.

**Gợi ý:** Dùng max bytes/items cùng max wait time; flush khi điều kiện đầu tiên xảy ra. Đo p95/p99 latency và batch fill ratio để điều chỉnh.

### Bài 3. Vectored I/O

Một message gồm header, metadata và payload nằm ở ba vùng nhớ riêng.

- Vectored write giúp gì?
- Có cần ghép thành một buffer không?
- Những giới hạn nào cần kiểm tra?

**Gợi ý:** Có thể mô tả ba segment trong một yêu cầu, giảm bước ghép và có thể giảm số lần gọi. Kiểm tra segment limit, thứ tự, partial write và lifetime từng buffer.

### Bài 4. Async buffer lifetime

Ứng dụng submit một buffer cho I/O bất đồng bộ rồi lập tức trả buffer về pool.

- Lỗi nào có thể xảy ra?
- Mốc nào cho phép reuse?
- Ownership API cần quy định điều gì?

**Gợi ý:** Thiết bị/runtime có thể còn đọc buffer đã được cấp cho tác vụ khác. Chỉ reuse sau completion hoặc mốc API xác định; hợp đồng phải nói rõ caller giữ hay chuyển quyền sở hữu.

### Bài 5. Partial write

Một write yêu cầu 4.096 byte nhưng chỉ báo đã ghi 1.500 byte.

- Còn bao nhiêu byte cần xử lý?
- Vì sao gửi lại toàn bộ buffer có thể sai?
- Cần lưu trạng thái nào?

**Gợi ý:** Còn 2.596 byte. Gửi lại toàn bộ có thể tạo dữ liệu trùng; cần offset hoặc sequence state và xử lý lỗi/would-block.

### Bài 6. Flush và durability

Một ứng dụng ghi dữ liệu quan trọng, gọi flush trên writer rồi báo thành công.

- Flush có thể chỉ bảo đảm điều gì?
- Cần phân biệt những tầng xác nhận nào?
- Làm sao định nghĩa durability phù hợp?

**Gợi ý:** Flush có thể đẩy runtime buffer xuống kernel; cần biết có cần sync/commit để chống process/OS crash hay mất điện. Xác định failure model và dùng API tương ứng.

### Bài 7. Backpressure

Producer tạo 20 MB/s trong khi consumer chỉ xử lý 12 MB/s.

- Nếu queue không giới hạn, điều gì xảy ra theo thời gian?
- Bounded queue có thể phản ứng thế nào?
- Chọn drop hay reject dựa trên điều gì?

**Gợi ý:** Queue tăng trung bình 8 MB mỗi giây, làm memory và latency tăng. Có thể block, reject, giảm tốc, drop theo policy hoặc persist; quyết định phụ thuộc khả năng mất dữ liệu và semantics.

### Bài 8. Đánh giá zero-copy

Một API tuyên bố hỗ trợ zero-copy nhưng CPU usage vẫn cao.

- Những bước nào vẫn có thể tiêu thụ CPU?
- Có thể vẫn có copy ở đâu?
- Cần đo những gì để xác nhận lợi ích?

**Gợi ý:** Protocol processing, checksum, encryption, scheduling, queue management và driver vẫn dùng CPU; encoding hoặc alignment có thể tạo copy. Đo CPU cycles, memory bandwidth, bytes copied nếu có, throughput, latency và buffer residency.

## Ghi nhớ

- I/O đi qua nhiều lớp; chi phí có thể đến từ lời gọi, chuyển chế độ, chuyển ngữ cảnh, sao chép, đồng bộ và chờ thiết bị.
- **Buffering** giữ dữ liệu tạm; **batching** gom nhiều phần tử hoặc yêu cầu thành một lượt xử lý.
- Buffer có thể nằm ở ứng dụng, runtime, kernel, driver hoặc thiết bị; cần biết dữ liệu đang ở tầng nào.
- Batching giúp chia sẻ chi phí cố định nhưng có thể tăng latency, memory footprint và lượng dữ liệu chưa flush.
- Vectored I/O cho phép mô tả nhiều segment trong một yêu cầu; nó không tự bảo đảm zero-copy.
- Copy avoidance giảm các bản sao trung gian; zero-copy chỉ có ý nghĩa trong đường đi cụ thể và vẫn có thể còn copy ở lớp khác.
- Buffer chỉ được reuse khi mọi bên sử dụng đã hoàn tất theo hợp đồng; async I/O thường cần giữ buffer tới completion.
- Read/write có thể hoàn tất một phần; ứng dụng phải theo dõi offset, EOF, would-block và retry an toàn.
- Flush, close và durability là các mốc khác nhau; cần xác định mức bảo đảm dữ liệu trước khi báo thành công.
- Bounded queue và backpressure ngăn producer làm tăng bộ nhớ/latency vô hạn khi downstream chậm.
- Đánh giá tối ưu bằng throughput, tail latency, batch fill, queue depth, số lần gọi, copy cost và memory footprint.
- Các nguyên tắc này áp dụng cho **runtime của chương trình và phần mềm nói chung**, không gắn riêng với một ngôn ngữ lập trình.
