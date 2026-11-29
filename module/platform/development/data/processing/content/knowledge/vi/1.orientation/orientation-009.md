# Quan hệ giữa tính đúng đắn, độ trễ, thông lượng và tài nguyên

> **Chương:** Định hướng  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Hiểu cách đánh giá một pipeline xử lý dữ liệu khi hệ thống phải vừa tạo kết quả đúng, vừa đáp ứng yêu cầu tốc độ và giới hạn tài nguyên.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích và đo bốn khía cạnh: **tính đúng đắn (correctness)**, **độ trễ (latency)**, **thông lượng (throughput)** và **tài nguyên (resources)**.
2. Phân biệt độ trễ của từng bản ghi với thời gian hoàn thành cả lô; phân biệt thông lượng xử lý đầu vào với lượng kết quả đầu ra.
3. Nhận ra mối quan hệ giữa tốc độ dữ liệu đến, năng lực xử lý, hàng đợi và độ trễ khi tải tăng.
4. Phân tích những đánh đổi khi thay đổi kích thước lô, số tác vụ song song, bộ đệm, chiến lược lưu trạng thái hoặc cơ chế thử lại sau lỗi.
5. Thiết lập kiểm chứng kết quả cùng chỉ số vận hành cho pipeline sử dụng Java Collections và Stream API, rồi mở rộng tư duy sang batch, streaming và xử lý phân tán.

## 1. Vì sao cần xem xét cả bốn khía cạnh?

Giả sử một hệ thống bán hàng nhận sự kiện tạo đơn, thanh toán và hủy đơn. Mục tiêu là tổng hợp doanh thu theo sản phẩm để hiển thị trên dashboard. Chỉ nói pipeline “chạy nhanh” là chưa đủ:

- Nếu cộng trùng một sự kiện thanh toán được gửi lại, **doanh thu sai** dù chương trình chạy rất nhanh.
- Nếu tính đúng nhưng cập nhật dashboard sau 20 phút, hệ thống có thể **quá chậm** cho một cảnh báo cần phản hồi trong vài giây.
- Nếu một máy chỉ xử lý được 500 sự kiện/giây trong khi nguồn gửi 800 sự kiện/giây, **hàng đợi tăng dần**, khiến độ trễ ngày càng lớn.
- Nếu tăng số tiến trình hoặc giữ quá nhiều bản ghi trong bộ nhớ để tăng tốc, hệ thống có thể **tốn CPU, RAM, ổ đĩa, băng thông và chi phí** vượt ngân sách.

Trong module **DATA_PROCESSING**, mỗi pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, **join** và tổng hợp bằng **Java Collections và Stream API** cần được xem xét dưới bốn góc nhìn này. Khi chuyển sang **batch, streaming và xử lý phân tán**, các vấn đề về **trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả** càng làm sự phụ thuộc giữa chúng rõ hơn.

~~~mermaid
flowchart TD
    A["Dữ liệu đầu vào + quy tắc nghiệp vụ"] --> B["Pipeline xử lý"]
    B --> C["Kết quả đúng theo hợp đồng dữ liệu?"]
    B --> D["Độ trễ có đáp ứng yêu cầu?"]
    B --> E["Thông lượng có theo kịp đầu vào?"]
    B --> F["CPU, RAM, I/O, mạng và chi phí?"]
    C --> G["Quyết định thiết kế và vận hành"]
    D --> G
    E --> G
    F --> G
~~~

**Tư duy quan trọng:** Tính đúng đắn xác định **kết quả nào được phép chấp nhận**; độ trễ và thông lượng mô tả **kết quả được tạo nhanh đến đâu và với tốc độ bao nhiêu**; tài nguyên thể hiện **cái giá phải trả để đạt yêu cầu đó**. Chúng cần được đo cùng nhau trên một phạm vi dữ liệu và một điều kiện tải đã định.

## 2. Bốn khái niệm và cách đo

| Khía cạnh | Câu hỏi | Chỉ số hoặc bằng chứng | Ví dụ |
| --- | --- | --- | --- |
| **Tính đúng đắn (correctness)** | Kết quả có tuân thủ quy tắc, đầy đủ và nhất quán không? | Đối soát số bản ghi, kiểm tra khóa, phép tính, bất biến nghiệp vụ, kiểm thử dữ liệu biên | Một `eventId` thanh toán chỉ được tính một lần |
| **Độ trễ (latency)** | Một bản ghi hoặc yêu cầu mất bao lâu từ điểm bắt đầu đến điểm kết thúc đã chọn? | Miligiây/giây; p50, p95, p99; độ trễ từ sự kiện đến kết quả | 95% sự kiện hợp lệ xuất hiện trên dashboard trong 2 giây |
| **Thông lượng (throughput)** | Hệ thống hoàn thành bao nhiêu đơn vị công việc trên một đơn vị thời gian? | Bản ghi/giây, sự kiện/giây, byte/giây, lô/phút | Xử lý bền vững 1.200 sự kiện/giây |
| **Tài nguyên (resources)** | Hệ thống tiêu thụ bao nhiêu năng lực và chi phí? | CPU, heap/RAM, GC, I/O đĩa, network, dung lượng trạng thái, số nút, chi phí | RAM dưới 2 GiB khi tải cao |

### 2.1. Tính đúng đắn: cần xác định rõ “đúng” nghĩa là gì

Tính đúng đắn phụ thuộc vào **hợp đồng dữ liệu** và **quy tắc nghiệp vụ**, không chỉ vào việc chương trình không ném exception. Trong một pipeline doanh thu, các điều kiện có thể gồm:

1. **Định dạng và tính hợp lệ:** mã sự kiện không rỗng, số lượng lớn hơn 0, đơn giá đúng đơn vị tiền, trường bắt buộc có mặt.
2. **Tính duy nhất:** cùng một sự kiện thanh toán được phát lại không làm doanh thu tăng thêm; hai sự kiện khác nhau không bị loại nhầm.
3. **Quy tắc join:** mã sản phẩm phải ghép đúng với thông tin tham chiếu; nếu bảng giá thay đổi, cần dùng giá có hiệu lực tại thời điểm giao dịch hoặc giá đã ghi trong giao dịch.
4. **Ngữ nghĩa tổng hợp:** xác định doanh thu gộp hay thuần, có hay không thuế, chiết khấu, hoàn tiền; dùng phép tính và kiểu số phù hợp.
5. **Tính đầy đủ theo thời gian:** báo cáo theo ngày cần biết dữ liệu đến muộn được tính vào ngày nào, thời điểm nào được chốt hoặc tính lại.
6. **Khả năng tái xử lý:** chạy lại batch hoặc phát lại sự kiện không làm kết quả cuối cùng sai.

Trong ứng dụng thực, kết quả tổng hợp có thể **đúng tại một thời điểm với dữ liệu đã nhận** nhưng vẫn chưa **đầy đủ theo sự kiện thực tế**. Cần công bố mức độ hoàn tất hoặc độ mới của dữ liệu, đặc biệt trong streaming.

Đừng đánh đồng **loại bỏ bản ghi** với **sửa được dữ liệu sai**. Bản ghi không hợp lệ, không join được hoặc bị nghi trùng cần có số lượng và lý do riêng để đối soát; không nên âm thầm mất dữ liệu.

### 2.2. Độ trễ: đo rõ từ đâu đến đâu

Với một bản ghi, ta có thể định nghĩa:

\[
L_i = t_{\text{hoàn thành},i} - t_{\text{bắt đầu},i}
\]

Nhưng phải công bố **điểm bắt đầu và điểm kết thúc**, vì cùng một hệ thống có nhiều loại độ trễ:

| Loại | Phạm vi đo | Ý nghĩa |
| --- | --- | --- |
| **Độ trễ xử lý (processing latency)** | Khi công đoạn bắt đầu đến khi xử lý xong | Chi phí xử lý, không nhất thiết bao gồm chờ |
| **Độ trễ trong hàng đợi** | Khi vào hàng đợi đến khi được xử lý | Mức chờ do tải và điều phối |
| **Độ trễ đầu cuối (end-to-end latency)** | Từ mốc nguồn được chọn đến khi kết quả thực sự sẵn sàng ở sink | Thứ người dùng/hệ thống nhận thấy |
| **Thời gian hoàn thành lô (batch duration)** | Từ lúc bắt đầu xử lý cả lô đến khi lô hoàn tất | Quan trọng với báo cáo theo lịch |
| **Độ mới dữ liệu (freshness / lag)** | Kết quả hiện tại phản ánh dữ liệu đến mốc thời gian nào | Quan trọng khi dashboard cần cập nhật |

**p50, p95, p99** là các phân vị của phân phối độ trễ, chẳng hạn p95 là ngưỡng mà khoảng 95% quan sát có độ trễ không vượt quá ngưỡng đó. Trung bình 100 ms không bảo đảm mọi bản ghi đều dưới 100 ms; một số bản ghi có thể chậm nhiều giây.

Khi đo streaming, cần phân biệt **event time** (lúc sự kiện xảy ra), **ingestion time** (lúc được nhận) và **processing time** (lúc xử lý). Nếu hệ thống đo đầu cuối theo event time, độ trễ mạng và dữ liệu đến muộn cũng ảnh hưởng đến chỉ số.

### 2.3. Thông lượng: lượng công việc hoàn thành theo thời gian

Trong một khoảng thời gian quan sát \(\Delta t\):

\[
X = \frac{N_{\text{hoàn thành}}}{\Delta t}
\]

Ví dụ, pipeline đã **hoàn tất xử lý 12.000 bản ghi đầu vào trong 10 giây** thì thông lượng xử lý theo bản ghi đầu vào là **1.200 bản ghi/giây**. Nếu sau lọc và loại trùng chỉ còn 10.000 bản ghi kết quả, thì thông lượng bản ghi đầu ra là **1.000 bản ghi/giây** trong cùng khoảng đó. Cả hai phép đo đều hữu ích nhưng **không được gắn cùng một nhãn**.

Thông lượng còn phụ thuộc **kích thước bản ghi, tính phức tạp của công việc, tỷ lệ bản ghi bị lọc, phân bố khóa và tài nguyên**. Hai pipeline cùng đạt 1.000 bản ghi/giây chưa chắc có hiệu năng tương đương nếu một pipeline chỉ kiểm tra điều kiện, còn pipeline kia thực hiện join và tổng hợp nhiều trường.

Phân biệt thêm:

- **Tốc độ đến (arrival rate, \(\lambda\))**: số bản ghi đi vào mỗi giây.
- **Tốc độ hoàn thành (throughput, \(X\))**: số bản ghi đã xử lý xong mỗi giây.
- **Năng lực phục vụ (service capacity, \(\mu\))**: mức xử lý tối đa khả thi trong điều kiện đã định.

Để hệ thống duy trì trạng thái ổn định về lâu dài, **năng lực xử lý hiệu dụng cần đáp ứng tốc độ đến trong điều kiện vận hành thực tế**. Không thể dựa vào tốc độ thử nghiệm trong một vài giây để kết luận chịu được tải liên tục.

### 2.4. Tài nguyên: chi phí của mỗi công đoạn

Tài nguyên không chỉ là lượng RAM hoặc số lõi CPU:

| Tài nguyên | Dấu hiệu trở thành nút thắt | Công đoạn hay gặp |
| --- | --- | --- |
| **CPU** | CPU bận kéo dài, hàng đợi tác vụ tăng | Parse, chuẩn hóa, biến đổi, mã hóa, tổng hợp |
| **RAM / heap** | Heap tăng, GC nhiều, OutOfMemoryError | Gom nhóm nhiều khóa, giữ trạng thái, batch lớn |
| **Đĩa / I/O** | Đọc ghi chậm, queue đĩa dài | Đọc tệp batch, checkpoint, spill, ghi kết quả |
| **Mạng** | Băng thông hoặc độ trễ mạng cao | Join từ xa, trao đổi dữ liệu giữa nút |
| **Nguồn bên ngoài** | Cơ sở dữ liệu/API bị giới hạn kết nối, quota | Join tra cứu, sink ghi báo cáo |
| **Chi phí và năng lượng** | Cần thêm máy/tài nguyên để giữ mục tiêu | Mọi pipeline được mở rộng |

Hiệu năng cuối cùng thường bị chi phối bởi **công đoạn chậm nhất hoặc tài nguyên nghẽn nhất**. Thêm luồng CPU không giúp nhiều nếu phần lớn thời gian đang chờ truy vấn cơ sở dữ liệu; tăng RAM cũng không khắc phục được sink chỉ ghi được 300 bản ghi/giây.

## 3. Mối quan hệ giữa tốc độ đến, hàng đợi, độ trễ và thông lượng

Hãy giả sử:

- Nguồn phát ra \(\lambda = 800\) sự kiện/giây.
- Một worker cần trung bình 2 ms thời gian phục vụ cho mỗi sự kiện, xử lý **tuần tự**; năng lực lý tưởng gần \(\mu = 500\) sự kiện/giây.
- Hàng đợi ban đầu rỗng; không giới hạn nguồn, không bỏ dữ liệu và năng lực không thay đổi.

Khi nguồn gửi nhanh hơn khả năng hoàn thành, backlog tăng xấp xỉ:

\[
\Delta Q \approx (\lambda - \mu)\Delta t
\]

Sau **60 giây**:

\[
\Delta Q \approx (800 - 500) \times 60 = 18.000\ \text{sự kiện}
\]

Kết quả rất quan trọng: mặc dù worker vẫn xử lý được khoảng **500 sự kiện/giây**, các sự kiện mới phải chờ ngày càng lâu. Với 18.000 sự kiện đang đợi, chỉ riêng thời gian để phục vụ số sự kiện trước nó, ở mức 500 sự kiện/giây, đã xấp xỉ **36 giây**. Đây là minh họa lý tưởng hóa, chưa tính ưu tiên hàng đợi, biến động chi phí xử lý và overhead.

~~~mermaid
flowchart LR
    A["Nguồn: 800 sự kiện/giây"] --> B["Hàng đợi"]
    B --> C["Worker: ~500 sự kiện/giây"]
    C --> D["Sink"]
    B -.->|Backlog tăng ~300/giây| E["Độ trễ chờ tăng"]
~~~

### 3.1. Vì sao độ trễ có thể tăng mạnh gần ngưỡng tải?

Khi mức sử dụng tài nguyên tiến sát năng lực tối đa, một dao động nhỏ trong số lượng sự kiện đến hoặc thời gian xử lý có thể tạo ra hàng đợi. **Thông lượng có thể gần như không tăng thêm, trong khi độ trễ tăng nhanh.** Đó là lý do cần đo p95/p99 và backlog ở nhiều mức tải, không chỉ đo thông lượng đỉnh.

Nếu mở rộng từ một worker thành bốn worker độc lập, mức năng lực lý tưởng có thể gần 2.000 sự kiện/giây (4 × 500), nhưng thực tế còn overhead điều phối, tranh chấp tài nguyên, phân bố khóa và giới hạn sink. **Không được nhân tuyến tính số worker rồi coi đó là năng lực chắc chắn**.

### 3.2. Định luật Little: liên hệ số lượng đang chờ và thời gian

Với một hệ thống **ổn định**, trong khoảng quan sát đủ dài và với cùng ranh giới đo:

\[
N \approx \lambda W
\]

Trong đó:

- \(N\): số công việc trung bình đang nằm **trong hệ thống** (chờ + đang xử lý);
- \(\lambda\): tốc độ hoàn thành trung bình, bằng tốc độ đến trung bình khi hệ thống ổn định;
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ hệ thống ổn định ở mức **600 bản ghi/giây** với thời gian trung bình từ khi vào đến khi ra là **0,15 giây**:

\[
N \approx 600 \times 0{,}15 = 90\ \text{bản ghi}
\]

**Đừng áp dụng công thức ổn định trực tiếp cho ví dụ backlog tăng không ngừng** ở trên. Cũng đừng thay độ trễ trung bình \(W\) bằng p95: định luật Little dùng các **giá trị trung bình** trong cùng phạm vi đo.

## 4. Các đánh đổi điển hình khi tối ưu pipeline

Không có một nút bấm duy nhất giúp mọi chỉ số đều tốt hơn. Quyết định cần xuất phát từ **yêu cầu nghiệp vụ, hình dạng dữ liệu và nút thắt đã đo được**.

| Thay đổi | Lợi ích có thể có | Đánh đổi hoặc rủi ro | Cần đo lại |
| --- | --- | --- | --- |
| **Tăng kích thước batch** | Giảm overhead theo lần gọi/ghi, tăng thông lượng | Bản ghi đầu lô chờ lâu hơn, dùng nhiều RAM hơn; lỗi có thể ảnh hưởng lô lớn | Batch duration, p95 latency, RAM |
| **Tăng số worker/parallelism** | Tăng năng lực phục vụ nếu tác vụ độc lập | CPU/RAM, contention, chuyển dữ liệu, thứ tự và khóa trạng thái | Throughput, CPU, GC, độ trễ, độ chính xác |
| **Dùng cache cho join** | Giảm truy cập DB/API và độ trễ mạng | Tốn RAM, có nguy cơ dữ liệu tham chiếu cũ | Cache hit, phiên bản dữ liệu, lỗi join |
| **Giữ trạng thái loại trùng lâu hơn** | Hạn chế đếm trùng khi retry đến muộn | Tăng kích thước trạng thái và chi phí checkpoint | Tỷ lệ trùng, dung lượng, thời gian khôi phục |
| **Rút ngắn cửa sổ/tần suất phát kết quả** | Cập nhật sớm hơn | Nhiều lần ghi/cập nhật, tăng overhead; kết quả có thể còn tạm thời | Freshness, I/O, tỷ lệ cập nhật lại |
| **Checkpoint thường xuyên hơn** | Giới hạn phần công việc có thể phải làm lại sau lỗi | Tăng I/O, tốn thời gian đồng bộ | Recovery time, checkpoint duration, throughput |
| **Retry khi lỗi tạm thời** | Tăng khả năng hoàn thành | Tăng tải và độ trễ; có nguy cơ lặp tác động | Retry count, queue depth, tính idempotent |
| **Nén và truyền theo lô** | Giảm băng thông/số lượt truyền | Tốn CPU, có thể thêm thời gian chờ | CPU, network throughput, p95 |

**Điểm giới hạn cần tôn trọng:** Không được “tăng tốc” bằng cách âm thầm bỏ các bản ghi hợp lệ, bỏ bước kiểm tra bắt buộc hoặc tính gần đúng khi hợp đồng dữ liệu yêu cầu kết quả chính xác. Nếu nghiệp vụ **cho phép** lấy mẫu, ước lượng hoặc bỏ sự kiện ít quan trọng, phải công bố rõ mức sai số, quy tắc chọn mẫu và chính sách mất dữ liệu.

### Ví dụ: batch tăng thông lượng nhưng có thể tăng độ trễ

Giả sử chi phí mỗi lần khởi tạo thao tác ghi là **8 ms**, cộng thêm **0,3 ms** cho mỗi bản ghi; số liệu chỉ dùng để minh họa:

| Chiến lược | Thời gian phục vụ một lô | Thông lượng lý tưởng khi liên tục có dữ liệu |
| --- | ---: | ---: |
| Ghi riêng từng bản ghi | 8 + 0,3 = **8,3 ms** | ~120 bản ghi/giây |
| Ghi theo lô 100 bản ghi | 8 + 100 × 0,3 = **38 ms** | ~2.632 bản ghi/giây |

Lô lớn làm giảm overhead tính trên mỗi bản ghi. Nhưng khi dữ liệu đến ở tốc độ **800 bản ghi/giây**, riêng thời gian chờ gom đủ 100 bản ghi có thể lên đến khoảng **0,124 giây đối với bản ghi đầu lô** (99 bản ghi tiếp theo, mỗi bản ghi cách nhau xấp xỉ 1/800 giây), chưa tính 38 ms ghi lô và thời gian trong những hàng đợi khác.

Do đó, nên chọn kích thước batch dựa trên **thông lượng mục tiêu và yêu cầu độ trễ**, thường kèm **giới hạn kích thước hoặc thời gian chờ tối đa** để tránh chờ quá lâu khi lưu lượng thấp.

## 5. Giữ kết quả đúng khi có state, window, backpressure và lỗi

### 5.1. State và kiểm soát tài nguyên

Pipeline loại trùng thường cần nhớ **những `eventId` đã xử lý**; pipeline tổng hợp cần lưu tổng, số lượng hoặc các giá trị theo khóa. Trong streaming, số khóa hoặc sự kiện có thể tăng lâu dài.

Các câu hỏi cần trả lời:

- State nằm trong RAM, đĩa hay kho lưu bền vững?
- Dữ liệu được giữ bao lâu? Xóa trạng thái cũ có khiến sự kiện được retry rất muộn bị đếm lại không?
- Nếu worker bị khởi động lại, checkpoint và sink có cho phép khôi phục mà không tính sai không?
- Khi phân tán, dữ liệu cùng khóa được phân vùng và cập nhật nhất quán như thế nào?

Ví dụ, rút thời hạn lưu `eventId` từ **24 giờ xuống 1 giờ** có thể giảm RAM, nhưng nếu một sự kiện được phát lại sau 3 giờ, pipeline có nguy cơ tính trùng. Thời gian lưu hợp lý phải theo **hợp đồng phát lại dữ liệu và cơ chế bảo đảm kết quả**.

### 5.2. Window và tính đúng theo thời gian

Yêu cầu *“tổng số giao dịch theo mỗi cửa sổ 5 phút”* phải nói rõ dùng **event time** hay **processing time**. Một sự kiện xảy ra lúc 10:04 nhưng đến lúc 10:08 thuộc cửa sổ 10:00–10:05 nếu tính theo event time.

Nếu cửa sổ được công bố quá sớm, kết quả có thể **nhanh nhưng chưa đầy đủ**. Nếu đợi lâu để nhận sự kiện đến muộn, kết quả có thể **đầy đủ hơn nhưng chậm hơn**. Các hệ thống streaming thường dùng watermark, thời gian cho phép đến muộn và chính sách cập nhật/chốt kết quả để quản lý đánh đổi này.

### 5.3. Backpressure và giới hạn bộ đệm

Nếu nguồn liên tục nhanh hơn sink, việc tăng hàng đợi trong RAM chỉ **trì hoãn** vấn đề. Hàng đợi có giới hạn giúp bảo vệ bộ nhớ, nhưng sau khi đầy phải có chính sách rõ ràng: điều tiết nguồn, chờ, ghi dữ liệu bền vững, mở rộng đúng nút thắt hoặc xử lý theo độ ưu tiên đã được nghiệp vụ cho phép. Đối với giao dịch cần đầy đủ, **không được mặc nhiên làm rơi bản ghi**.

### 5.4. Retry và ngữ nghĩa giao nhận

Một bản ghi có thể được xử lý lại khi công đoạn gặp lỗi hoặc không biết sink đã ghi thành công hay chưa:

- **At-most-once:** có thể mất sự kiện nhưng không phát lại theo cơ chế giao nhận được chọn.
- **At-least-once:** sự kiện có thể được phát lại nên cần chống tác động trùng.
- **Exactly-once:** ngữ nghĩa hiệu ứng xử lý đúng một lần phụ thuộc **toàn bộ quy trình, trạng thái và sink**, không chỉ một operator.

Ví dụ, ghi doanh thu vào cơ sở dữ liệu rồi worker chết trước khi xác nhận đã xử lý là một tình huống dễ dẫn tới retry và cộng hai lần. Cần thiết kế **idempotency**, khóa nghiệp vụ, giao dịch hoặc quy trình ghi có thể khôi phục tùy yêu cầu.

**Tính đúng đắn** và **khả năng phục hồi** phải được thiết kế đồng thời với mục tiêu độ trễ/thông lượng; hệ thống chạy nhanh trong điều kiện bình thường nhưng cho kết quả sai sau một lần retry vẫn không đạt yêu cầu.

## 6. Java Collections và Stream API: đo hiệu năng cùng kiểm chứng kết quả

Ví dụ Java 17 sau mô phỏng **batch trong bộ nhớ**: nhận sáu bản ghi bán hàng, chuẩn hóa mã, lọc bản ghi không hợp lệ, loại bản ghi phát lại, join với danh mục đơn giá và tổng hợp doanh thu theo mặt hàng.

| Sự kiện | Mặt hàng | Số lượng | Kết quả |
| --- | --- | ---: | --- |
| E-01 | ` pen ` | 2 | Hợp lệ, mã chuẩn hóa thành PEN |
| E-02 | BOOK | 1 | Hợp lệ |
| E-02 | BOOK | 1 | Gửi lại, loại theo `eventId` |
| E-03 | PEN | -1 | Không hợp lệ |
| E-04 | UNKNOWN | 1 | Thiếu mã trong bảng giá |
| E-05 | PEN | 1 | Hợp lệ |

**Đơn giá:** PEN = 5.000 VND; BOOK = 20.000 VND. Kết quả mong đợi: **3 sự kiện hợp lệ duy nhất**, **2 bản ghi không hợp lệ**, **1 bản ghi gửi lại**, tổng doanh thu **35.000 VND**.

Lưu thành tệp **ProcessingMetricsDemo.java**:

~~~java
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Function;
import java.util.stream.Collectors;

public class ProcessingMetricsDemo {
    record Event(String eventId, String sku, long quantity) {}

    public static void main(String[] args) {
        Map<String, BigDecimal> priceBySku = Map.of(
            "PEN", new BigDecimal("5000"),
            "BOOK", new BigDecimal("20000")
        );

        List<Event> input = List.of(
            new Event("E-01", " pen ", 2),
            new Event("E-02", "BOOK", 1),
            new Event("E-02", "BOOK", 1),
            new Event("E-03", "PEN", -1),
            new Event("E-04", "UNKNOWN", 1),
            new Event("E-05", "PEN", 1)
        );

        long startNs = System.nanoTime();

        // Normalize + filter. Gia dinh chuoi dau vao khong null.
        List<Event> valid = input.stream()
            .map(e -> new Event(
                e.eventId().trim().toUpperCase(Locale.ROOT),
                e.sku().trim().toUpperCase(Locale.ROOT),
                e.quantity()
            ))
            .filter(e -> !e.eventId().isBlank()
                && e.quantity() > 0
                && priceBySku.containsKey(e.sku()))
            .toList();

        // Deduplicate: chi giu ban ghi dau tien cho moi eventId.
        Map<String, Event> uniqueById = valid.stream()
            .collect(Collectors.toMap(
                Event::eventId,
                Function.identity(),
                (first, repeated) -> first,
                LinkedHashMap::new
            ));

        // Join bang gia, nhom theo ma hang, cong doanh thu.
        Map<String, BigDecimal> revenueBySku = uniqueById.values().stream()
            .collect(Collectors.groupingBy(
                Event::sku,
                TreeMap::new,
                Collectors.mapping(
                    e -> priceBySku.get(e.sku())
                        .multiply(BigDecimal.valueOf(e.quantity())),
                    Collectors.reducing(BigDecimal.ZERO, BigDecimal::add)
                )
            ));

        BigDecimal total = revenueBySku.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        long elapsedNs = System.nanoTime() - startNs;

        long rejected = input.size() - valid.size();
        long replayed = valid.size() - uniqueById.size();

        // Correctness: bat bien doi soat va ket qua da biet.
        if (uniqueById.size() != 3 || rejected != 2 || replayed != 1
                || total.compareTo(new BigDecimal("35000")) != 0
                || input.size() != uniqueById.size() + rejected + replayed) {
            throw new IllegalStateException("Ket qua pipeline khong khop!");
        }

        revenueBySku.forEach((sku, revenue) ->
            System.out.printf("%s = %s VND%n",
                sku, revenue.toPlainString()));

        // Metric ben duoi chi do thoi gian xu ly batch trong bo nho.
        double elapsedSec = elapsedNs / 1_000_000_000.0;
        double throughput = input.size() / elapsedSec;
        System.out.printf(Locale.ROOT,
            "input=%d, accepted=%d, rejected=%d, replayed=%d%n",
            input.size(), uniqueById.size(), rejected, replayed);
        System.out.printf(Locale.ROOT,
            "elapsedMs=%.3f, throughputInput=%.1f records/s%n",
            elapsedNs / 1_000_000.0, throughput);
    }
}
~~~

Chạy:

~~~bash
javac ProcessingMetricsDemo.java
java ProcessingMetricsDemo
~~~

Các dòng kết quả **ổn định theo dữ liệu**:

~~~text
BOOK = 20000 VND
PEN = 15000 VND
input=6, accepted=3, rejected=2, replayed=1
~~~

Chương trình còn in `elapsedMs` và `throughputInput`; **giá trị đo thay đổi theo máy và lần chạy**. Đây chỉ là thao tác đo trong phạm vi xử lý batch nhỏ, **không phải một phép benchmark đáng tin cậy**: chỉ có sáu bản ghi, JVM có chi phí khởi động/làm nóng, độ phân giải đồng hồ và tác động của hệ điều hành. Khi đánh giá hiệu năng thực, cần tải đủ lớn, làm nóng JVM, chạy nhiều lần, xem phân bố kết quả và đo CPU/heap/I/O; với benchmark Java vi mô có thể cân nhắc JMH.

Đoạn mã **không đo độ trễ đầu cuối của từng sự kiện** vì đầu vào đã nằm trong `List` và không ghi đến sink bên ngoài. Muốn đo end-to-end latency, phải ghi lại mốc nhận sự kiện và mốc kết quả sẵn sàng tại sink cho từng sự kiện, rồi tính p50/p95/p99. Ngoài ra, ví dụ giả định `eventId`/`sku` không null, giá không đổi và giữ bản ghi đầu khi trùng khóa; hệ thống thật cần quy tắc cho null, xung đột khóa, phiên bản giá, dữ liệu lỗi và trạng thái loại trùng bền vững.

## 7. Thiết kế chỉ số giám sát và quy trình đánh giá

Một dashboard hiệu năng cho pipeline nên thể hiện **cả kết quả đúng lẫn hoạt động hệ thống**:

| Nhóm | Chỉ số cần quan sát | Vì sao |
| --- | --- | --- |
| **Chất lượng / đúng đắn** | Số nhận, số hợp lệ duy nhất, số bị loại, số trùng, số thiếu tham chiếu, tổng đối soát | Phát hiện sai lệch do dữ liệu và quy tắc |
| **Độ trễ** | End-to-end p50/p95/p99, độ trễ từng stage, thời gian chờ, freshness | Phát hiện người dùng hoặc downstream phải chờ |
| **Thông lượng / tải** | Arrival rate, completed rate, batch duration, queue depth, consumer lag | Phát hiện pipeline không theo kịp đầu vào |
| **Tài nguyên** | CPU, heap, GC pause, dung lượng state, disk/network I/O, chi phí | Xác định nút thắt và giới hạn ngân sách |
| **Khả năng phục hồi** | Lỗi, retry, checkpoint, thời gian khôi phục, sự kiện phát lại | Chứng minh hệ thống vẫn đúng khi gặp sự cố |

### Ví dụ hợp đồng yêu cầu (SLO)

Giả sử nghiệp vụ đề xuất:

- **Correctness:** tổng doanh thu phản ánh mỗi thanh toán hợp lệ đúng một lần theo quy tắc đối soát đã thống nhất.
- **Throughput:** xử lý ổn định ít nhất **1.000 sự kiện đầu vào/giây** với kích thước và tỷ lệ sự kiện hợp lệ đã định.
- **Latency:** **p95 độ trễ đầu cuối dưới 2 giây** trong mức tải mục tiêu, với cách xác định rõ điểm bắt đầu và điểm kết thúc.
- **Resources:** CPU và RAM nằm trong ngân sách đã chọn; không tăng backlog kéo dài khi tải đúng thiết kế.

Những con số trên là **ví dụ yêu cầu giả định**, không phải chuẩn chung của mọi pipeline. Để kiểm chứng, cần một bộ dữ liệu và kịch bản tải mô tả rõ phân bố kích thước bản ghi, tỷ lệ trùng/lỗi, số khóa, tình huống dữ liệu đến muộn, giới hạn tài nguyên và hành vi khi retry.

Một trình tự đánh giá thực tế:

1. **Cố định quy tắc đúng đắn:** schema, khóa, điều kiện lọc, join, thời gian, công thức tổng hợp, đối soát và xử lý lỗi.
2. **Đặt yêu cầu đo được:** mục tiêu thông lượng, p95/p99, độ mới dữ liệu, tài nguyên và thời gian khôi phục.
3. **Đo hiện trạng bằng tải đại diện:** đo riêng các stage, queue, sink, CPU, RAM và độ trễ đầu cuối.
4. **Tìm nút thắt:** xác định CPU, I/O, mạng, state, skew theo khóa, sink hoặc giới hạn hệ thống ngoài.
5. **Thay đổi một yếu tố có chủ đích:** kích thước batch, số worker, cách join, cấu trúc dữ liệu hoặc thời gian checkpoint.
6. **Kiểm tra lại cả bốn khía cạnh:** cải thiện throughput không đủ nếu p95 vượt mục tiêu, bộ nhớ tăng quá mức hoặc số liệu đối soát sai.

### Gợi ý theo từng mô hình

- **Batch:** theo dõi thời gian hoàn tất lô, số bản ghi/giây, đỉnh RAM, trạng thái checkpoint và khả năng tái chạy đúng.
- **Streaming:** theo dõi độ trễ đầu cuối, consumer lag, backlog, watermarks, cửa sổ đến muộn, state size và backpressure.
- **Phân tán:** theo dõi độ lệch tải giữa các partition, chi phí trao đổi qua mạng, thời gian đồng bộ/checkpoint và sự nhất quán kết quả sau khôi phục.

## 8. Những hiểu nhầm thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Thông lượng gấp đôi thì độ trễ giảm một nửa.” | Không có quan hệ nghịch đảo chung; hàng đợi, batch, concurrency và tải quyết định độ trễ. |
| “CPU thấp nghĩa là pipeline còn dư năng lực.” | Pipeline có thể nghẽn ở đĩa, mạng, DB hoặc giới hạn đồng bộ. |
| “Nhiều worker chắc chắn nhanh gấp nhiều lần.” | Có overhead, giới hạn chia nhỏ công việc, skew và bottleneck chung. |
| “Thời gian xử lý một bản ghi chính là end-to-end latency.” | End-to-end còn có thời gian chờ, vận chuyển, ghi kết quả và các stage khác. |
| “Chạy thành công thì dữ liệu đúng.” | Cần kiểm tra bất biến nghiệp vụ, số lượng, join, trạng thái và sự kiện trễ. |
| “Tăng buffer giải quyết quá tải.” | Buffer chỉ chứa tải dồn; nếu tốc độ đến vượt năng lực lâu dài, backlog vẫn tăng. |
| “Exactly-once của một operator bảo đảm báo cáo đúng.” | Ngữ nghĩa đúng một lần cần xét toàn đường dữ liệu đến sink và quy tắc nghiệp vụ. |
| “Độ trễ trung bình thấp thì mọi sự kiện đều nhanh.” | Cần xem phân vị p95/p99, max và các tình huống đuôi dài. |
| “Có thể so sánh hai số records/s mà không cần biết dữ liệu.” | Cần cùng định nghĩa đơn vị hoàn thành, khối lượng công việc, điều kiện tải và tài nguyên. |

## 9. Tự kiểm tra

### Câu hỏi

1. Một worker xử lý được **700 sự kiện/giây** nhưng nguồn gửi **900 sự kiện/giây** liên tục. Sau 30 giây, backlog tăng khoảng bao nhiêu nếu ban đầu rỗng và chưa có cơ chế điều tiết?
2. Một pipeline ổn định hoàn thành trung bình **600 bản ghi/giây**, thời gian đầu cuối trung bình **150 ms**. Theo định luật Little, có trung bình bao nhiêu bản ghi trong hệ thống?
3. Khi tăng batch từ 1 lên 100 bản ghi, throughput tăng rõ rệt nhưng p95 end-to-end latency tăng. Giải thích một nguyên nhân có thể xảy ra.
4. Một sự kiện thanh toán được gửi lại sau timeout, pipeline cộng doanh thu lần hai. Đây là vấn đề của khía cạnh nào? Retry có thể ảnh hưởng thêm những khía cạnh nào?
5. Sau khi thêm bốn worker, CPU tăng nhưng completed throughput không đổi. Nên đo những thành phần nào trước khi tiếp tục tăng số worker?
6. Tại sao phép đo `System.nanoTime()` quanh một thao tác `List.stream()` chưa cho biết p95 độ trễ từ sự kiện đến dashboard?

### Đáp án gợi ý

1. Backlog tăng khoảng **(900 − 700) × 30 = 6.000 sự kiện**. Đây là giả định lý tưởng, khi công suất và tốc độ đến ổn định.
2. **600 × 0,15 = 90 bản ghi** trung bình trong hệ thống, với giả định ổn định và cùng phạm vi đo.
3. Bản ghi đầu lô phải **chờ gom đủ dữ liệu hoặc hết thời gian chờ batch** trước khi bắt đầu ghi, làm tăng độ trễ dù giảm overhead.
4. Đây là lỗi **tính đúng đắn** do tác động trùng. Retry còn làm tăng tải, chi phí tài nguyên, hàng đợi và độ trễ; cần thiết kế idempotency và khôi phục phù hợp.
5. Đo **sink/DB**, disk/network I/O, lock/contention, độ lệch phân vùng theo khóa, thời gian từng stage và backlog. CPU tăng không chứng minh phần công việc hữu ích hoàn thành nhanh hơn.
6. Nó chỉ đo **thời gian của đoạn mã trong bộ nhớ**, không gồm nguồn sự kiện, hàng đợi, truyền qua mạng, các stage khác, sink hoặc phân phối độ trễ của nhiều sự kiện.

## Ghi nhớ

- **Tính đúng đắn** xác định kết quả chấp nhận được; mọi tối ưu phải tiếp tục giữ các bất biến đã cam kết.
- **Độ trễ** đo thời gian hoàn tất theo ranh giới rõ ràng; cần quan sát cả phân vị và thời gian chờ.
- **Thông lượng** đo tốc độ hoàn thành; phải phân biệt đầu vào, đầu ra, tốc độ đến và năng lực phục vụ.
- **Tài nguyên** đặt giới hạn thực tế cho mọi mục tiêu hiệu năng: CPU, RAM, I/O, mạng, trạng thái và chi phí.
- Khi **tốc độ đến vượt tốc độ xử lý kéo dài**, backlog và độ trễ tăng; tăng buffer không tạo thêm năng lực.
- Mọi quyết định về **batch size, parallelism, state, window, backpressure, retry hoặc phân tán** đều cần được kiểm tra lại bằng **chỉ số hiệu năng và bằng chứng đúng đắn**.

Đối với **DATA_PROCESSING**, mục tiêu không chỉ là xây dựng pipeline chạy được với **Java Collections và Stream API**, mà còn là hiểu pipeline tạo kết quả đúng đến đâu, mất bao lâu, xử lý được bao nhiêu dữ liệu và tiêu tốn bao nhiêu tài nguyên trong điều kiện vận hành đã xác định.
