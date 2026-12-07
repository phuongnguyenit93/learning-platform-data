# Đánh đổi tính linh hoạt với khả năng dự đoán

> **Ý chính:** Luồng dữ liệu động (*Dynamic Dataflow – DDF*) cho phép số token tiêu thụ, số token phát ra và nhánh xử lý phụ thuộc vào dữ liệu thực tế. Sự linh hoạt này giúp mô hình hóa parser, bộ định tuyến, pipeline mở rộng dữ liệu và xử lý sự kiện đa dạng. Đổi lại, runtime thường phải quyết định lịch chạy khi dữ liệu đến, còn việc dự đoán trước bộ nhớ, throughput, latency và thời điểm hoàn tất trở nên khó hơn. Có thể giảm độ bất định bằng cách đặt **giới hạn rõ ràng cho đầu vào, số đầu ra, trạng thái, concurrency và thời gian chờ**.

Bài học thuộc chương **Luồng động** của module **DATAFLOW_PROGRAMMING**. Nội dung liên hệ DDF với thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng Java hoặc Reactive Streams. Trọng tâm là hiểu **đánh đổi giữa khả năng biểu đạt và khả năng dự đoán**, đồng thời biết cách giữ sự linh hoạt trong phạm vi tài nguyên có thể kiểm soát.

## 1. Cùng một đồ thị, mức độ dự đoán khác nhau

Xét pipeline đọc tài liệu, tách đoạn, tạo embedding rồi ghi vào chỉ mục:

~~~mermaid
flowchart LR
    I["Document"] --> P["Parse"]
    P --> S["Split"]
    S --> E["Embed"]
    E --> W["Write index"]
~~~

Nếu mỗi tài liệu luôn có đúng 10 đoạn, mỗi đoạn có kích thước cố định và mỗi bước có chi phí xử lý đã được chặn, ta có thể ước lượng khá rõ lượng token và tài nguyên cần thiết.

Nhưng nếu tài liệu có độ dài tùy ý, parser có thể bỏ qua phần không hợp lệ, bước split sinh từ 0 đến hàng nghìn đoạn, còn embedding có thời gian phụ thuộc kích thước đoạn, thì cùng đồ thị đó có nhiều hành vi:

- Tài liệu rỗng có thể không tạo đoạn nào.
- Tài liệu ngắn tạo ít đoạn và hoàn tất nhanh.
- Tài liệu lớn tạo nhiều đoạn, chiếm nhiều bộ nhớ và thời gian.
- Tài liệu bất thường có thể tạo burst hoặc khiến parser phải chờ thêm dữ liệu.
- Một đầu vào lớn có thể mở nhiều tác vụ embedding, làm cạn connection hoặc worker nếu không giới hạn.

**Đồ thị mô tả phụ thuộc dữ liệu, nhưng không tự đưa ra cận trên cho lượng dữ liệu hay thời gian chạy.** Muốn dự đoán được tài nguyên, phải bổ sung hợp đồng cho từng actor và cho toàn pipeline.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao rate phụ thuộc dữ liệu làm tăng tính linh hoạt nhưng gây khó cho lập lịch tĩnh và ước lượng tài nguyên.
2. Phân biệt tính xác định của kết quả với khả năng dự đoán thời gian, bộ nhớ và throughput.
3. Phân biệt **cận trên được bảo đảm** với **giá trị trung bình hoặc percentile thống kê**.
4. Thiết kế giới hạn đầu vào, production/consumption rate, trạng thái, concurrency và thời gian xử lý.
5. Chọn mô hình tĩnh, động hoặc lai theo yêu cầu thực tế.
6. Dùng Java và Reactive Streams để hiện thực luồng động có giới hạn và chính sách quá tải rõ ràng.

## 2. Hai mục tiêu thường kéo theo những quyết định khác nhau

**Tính linh hoạt** là khả năng để chương trình thích ứng với dữ liệu và trạng thái lúc chạy:

- Một đầu vào có thể tạo 0..N đầu ra.
- Actor chọn nhánh dựa trên header hoặc nội dung.
- Số token cần đọc chỉ biết sau khi đọc token trước.
- Pipeline có thể thêm công việc con, định tuyến theo khóa hoặc bỏ qua dữ liệu không phù hợp.

**Khả năng dự đoán** là khả năng trả lời trước hoặc với độ tin cậy đã xác định các câu hỏi như:

- Mỗi lần kích hoạt tiêu thụ/phát tối đa bao nhiêu token?
- Queue lớn nhất cần bao nhiêu bộ nhớ?
- Có bao nhiêu tác vụ đồng thời?
- Một đầu vào có thể mất tối đa bao lâu?
- Hệ thống có đáp ứng deadline dưới workload đã cam kết không?
- Khi quá tải, hệ thống sẽ chờ, từ chối, drop hay ghi ra lưu trữ?

Hai mục tiêu không hoàn toàn đối lập. Một hệ thống có thể giữ lựa chọn nhánh động nhưng vẫn đặt cận cho kích thước đầu vào và số đầu ra. Vấn đề xuất hiện khi **tính linh hoạt không có giới hạn**, khiến không còn cơ sở để chứng minh tài nguyên tối đa.

| Quyết định thiết kế | Tăng linh hoạt | Tăng khả năng dự đoán |
| --- | --- | --- |
| Số token đầu ra | Cho phép 0..N tùy nội dung, N lớn | Khai báo N tối đa cho mỗi firing |
| Kích thước đầu vào | Chấp nhận payload tùy ý | Giới hạn byte, số bản ghi hoặc độ sâu |
| Nhánh xử lý | Guard và route tùy dữ liệu | Tập nhánh hữu hạn, điều kiện rõ |
| Concurrency | Mở nhiều nhánh ngay khi có dữ liệu | Giới hạn số tác vụ đồng thời |
| Queue | Tăng buffer để hấp thụ burst | Buffer hữu hạn và chính sách khi đầy |
| Thời gian chờ | Chờ đủ dữ liệu tùy lúc | Timeout và quy tắc end-of-stream |
| Trạng thái | Giữ nhiều lịch sử/khóa | TTL, quota và giới hạn số trạng thái |

## 3. Rate cố định, rate theo chu kỳ và rate phụ thuộc dữ liệu

Ba mô hình thường được đặt cạnh nhau:

| Mô hình | Rate mỗi firing | Thông tin biết trước | Hệ quả |
| --- | --- | --- | --- |
| **SDF** | Cố định trên từng cổng | Production/consumption rate | Có thể lập repetition vector và phân tích lịch/buffer theo giả định |
| **CSDF** | Thay đổi theo pha trong chu kỳ đã biết | Mẫu rate và thứ tự pha | Có thể phân tích theo chu kỳ pha |
| **DDF** | Phụ thuộc token, trạng thái hoặc rule được chọn | Có thể chỉ biết một phần; rate thực tế xác định khi chạy | Runtime cần đánh giá guard và điều kiện dữ liệu |

Ví dụ:

- SDF: mỗi firing nhận 4 mẫu và phát 4 mẫu.
- CSDF: pha A phát 1 token, pha B phát 3 token, rồi lặp A-B.
- DDF: đọc trường `count` từ token; giá trị 2 thì phát 2 kết quả, giá trị 500 thì phát 500 kết quả.

**DDF không mặc định là không thể dự đoán.** Nếu `count` luôn nằm trong khoảng từ 0 đến 500, ta có thể dùng 500 làm cận trên cho số đầu ra của một firing. Cận này có thể chưa đủ để dự đoán thời gian chính xác, nhưng đã giúp giới hạn bộ nhớ và concurrency.

Ngược lại, một actor có rate trung bình nhỏ nhưng không có cận trên vẫn có thể tạo một đầu vào cực lớn và làm hệ thống quá tải.

## 4. Tính xác định khác với khả năng dự đoán

Cần tách ít nhất bốn thuộc tính:

1. **Determinism – tính xác định:** cùng dữ liệu đầu vào và cùng giả định tạo ra cùng kết quả theo ngữ nghĩa đã định.
2. **Resource boundedness – giới hạn tài nguyên:** số token, bộ nhớ, tác vụ hoặc connection có cận hữu hạn.
3. **Timing predictability – khả năng dự đoán thời gian:** có thể xác định cận latency hoặc deadline dưới các giả định.
4. **Statistical predictability – khả năng dự đoán thống kê:** có phân phối, trung bình hoặc percentile dựa trên workload quan sát.

Một actor có thể xác định nhưng phát số token rất lớn tùy đầu vào. Một pipeline có thể có buffer hữu hạn nhưng không bảo đảm deadline vì thời gian gọi dịch vụ ngoài không có cận. Một hệ thống có p99 latency thấp trong đo đạc vẫn có thể có một trường hợp cực đoan chậm hơn rất nhiều.

Ví dụ parser luôn xử lý đúng một payload theo nội dung, nhưng payload có thể lớn tới 2 GB. Kết quả vẫn xác định; nhu cầu bộ nhớ và thời gian lại không phù hợp với một máy có RAM giới hạn nếu không stream hoặc giới hạn kích thước.

**Tính xác định không phải bằng chứng cho boundedness hay timing.** Cần phân tích từng thuộc tính riêng.

## 5. Tại sao rate phụ thuộc dữ liệu làm khó lập lịch?

Trong đồ thị SDF, scheduler có thể dùng rate cố định để xác định firing nào cần chạy và cân bằng token giữa các cạnh.

Trong DDF, runtime thường phải:

1. Nhận một phần dữ liệu đủ để đánh giá guard.
2. Chọn rule/firing dựa trên giá trị hoặc trạng thái.
3. Xác định các cổng cần đọc và số token cần thiết.
4. Chờ đến khi đủ dữ liệu.
5. Thực thi actor, tiêu thụ token và phát số token thực tế.
6. Cập nhật trạng thái và đánh giá các actor khác.

~~~mermaid
flowchart TD
    I["Token đến"] --> G["Đánh giá guard"]
    G --> R{"Rule nào phù hợp?"}
    R -->|"R1"| A["Kiểm tra dữ liệu A"]
    R -->|"R2"| B["Kiểm tra dữ liệu B"]
    A --> W{"Đủ token?"}
    B --> W
    W -->|"Chưa"| H["Chờ thêm dữ liệu"]
    H --> W
    W -->|"Đủ"| F["Thực thi firing"]
    F --> U["Cập nhật queue và trạng thái"]
    U --> I
~~~

Nếu số token cần đọc chỉ được biết sau khi đọc header, runtime không thể lập lịch toàn bộ lần kích hoạt trước khi header xuất hiện. Nếu actor có thể phát nhiều tác vụ con, scheduler còn phải chọn số tác vụ nào được phép chạy cùng lúc.

Chi phí điều phối cũng là một phần của hệ thống. Nhiều actor nhỏ, guard phức tạp hoặc queue riêng lẻ có thể tạo overhead lớn so với công việc thực tế.

## 6. Dự đoán tài nguyên: cận trên quan trọng hơn trung bình

### 6.1. Số đầu ra trên mỗi đầu vào

Giả sử nguồn phát `N` tài liệu. Tài liệu thứ `i` sinh `k_i` đoạn. Tổng số đoạn:

\[
M = \sum_{i=1}^{N} k_i.
\]

Nếu biết `0 \le k_i \le K_{\max}`, ta có cận:

\[
M \le N K_{\max}.
\]

Ví dụ 1.000 tài liệu, mỗi tài liệu tối đa 80 đoạn:

\[
M \le 1.000 \times 80 = 80.000\ \text{đoạn}.
\]

Đây là cận cho tổng số đoạn trong batch giả định, chưa phải cận cho RAM cùng lúc. Nếu pipeline phát và tiêu thụ dần, số token tồn đọng có thể nhỏ hơn nhiều. Nếu giữ tất cả kết quả trước khi xử lý, bộ nhớ có thể tỷ lệ với toàn bộ 80.000 đoạn.

### 6.2. Backlog trên một cạnh

Gọi:

- `A(t,\Delta)` là số token đến queue trong khoảng thời gian.
- `C(t,\Delta)` là số token được consumer lấy đi.
- `Q(t)` là backlog ban đầu.

Trong trường hợp không drop và queue không bị giới hạn:

\[
Q(t+\Delta) = \max(0,\ Q(t) + A(t,\Delta) - C(t,\Delta)).
\]

Nếu producer phát 2.000 token/s và consumer xử lý 1.500 token/s, backlog tăng khoảng 500 token/s khi các tốc độ ổn định.

Nếu chênh lệch này kéo dài vô hạn, không có buffer hữu hạn nào đủ mãi. Hệ thống phải tăng năng lực consumer, điều tiết nguồn, giới hạn admission, drop theo chính sách hoặc thay đổi hợp đồng tốc độ.

### 6.3. Cận burst và thời gian phục hồi

Trung bình không mô tả đầy đủ burst. Ví dụ producer trung bình chỉ 500 token/s nhưng có thể phát 5.000 token trong 1 giây. Consumer xử lý 1.000 token/s vẫn cần buffer đủ lớn để hấp thụ burst hoặc cơ chế điều tiết.

Khi chọn buffer, cần biết:

- Burst tối đa trong một khoảng thời gian.
- Consumer có thể ngừng hoạt động bao lâu.
- Thời gian cần để xử lý hết backlog sau burst.
- Kích thước thực tế mỗi token, kể cả object overhead.
- Các queue khác và trạng thái nội bộ của actor.

Cận trên có thể bảo thủ, nhưng giúp thiết kế dung lượng có cơ sở.

## 7. Giới hạn hóa actor để giữ sự linh hoạt

Không nhất thiết phải biến toàn bộ pipeline thành SDF. Có thể giữ nhánh động nhưng đặt hợp đồng cho từng actor.

Một hợp đồng actor nên ghi:

| Thành phần | Ví dụ hợp đồng |
| --- | --- |
| Input size | Payload tối đa 2 MiB |
| Consumption | Đọc 1 header, sau đó 0..65.536 byte |
| Production | Phát tối đa 100 chunk cho mỗi document |
| Fan-out | Tối đa 8 tác vụ con cho một đầu vào |
| State | Tối đa 10.000 khóa hoạt động, TTL 15 phút |
| Concurrency | Tối đa 32 firing đồng thời |
| Time limit | Timeout 3 giây cho lời gọi dịch vụ |
| Queue | Tối đa 2.000 token, khi đầy áp dụng backpressure hoặc báo quá tải |
| Error | Payload sai phát lỗi có cấu trúc, không chờ vô hạn |

Các giới hạn này không tự bảo đảm toàn hệ thống bounded. Cần cộng thêm memory của queue, task đang chạy, buffer downstream, trạng thái actor và dữ liệu được giữ trong closure/future.

### 7.1. Giới hạn payload và expansion

Nếu một tài liệu có thể sinh số chunk không giới hạn, hãy đặt `MAX_CHUNKS_PER_DOCUMENT` hoặc giới hạn theo byte/độ dài. Nếu vượt giới hạn, cần chọn một hành vi nghiệp vụ:

- Từ chối tài liệu.
- Chia thành batch và xử lý dần.
- Phát kết quả từng phần.
- Đưa vào hàng đợi xử lý đặc biệt.
- Cắt bớt theo chính sách đã công bố.

Không nên âm thầm cắt dữ liệu nếu kết quả cần đầy đủ.

### 7.2. Giới hạn trạng thái

Actor có thể giữ dữ liệu theo `customerId`, `orderId` hoặc session. Số khóa tăng không giới hạn sẽ làm bộ nhớ tăng dù queue luôn thấp.

Cần xác định:
- Số khóa tối đa.
- TTL/eviction.
- Điều kiện hoàn tất nhóm.
- Cách khôi phục trạng thái sau lỗi.
- Hành vi với sự kiện đến muộn hoặc trùng.

## 8. Giữ cấu trúc lai: phần tĩnh và phần động

Một thiết kế thực tế thường kết hợp các vùng có đặc tính khác nhau:

~~~mermaid
flowchart LR
    I["Input"] --> S["SDF: giải mã block cố định"]
    S --> D["DDF: phân loại nội dung"]
    D -->|"nhánh A"| A["Xử lý động A"]
    D -->|"nhánh B"| B["Xử lý động B"]
    A --> N["Chuẩn hóa output"]
    B --> N
    N --> T["SDF: batch output cố định"]
~~~

Ví dụ:

- Giải mã header và kiểm tra block có cấu trúc cố định.
- Phân loại nội dung bằng guard động.
- Mở rộng nội dung thành 0..N sự kiện.
- Chuẩn hóa sự kiện thành batch có kích thước giới hạn.
- Đưa qua bước tổng hợp có tỷ lệ và cửa sổ đã xác định.

Cách làm này giữ tính linh hoạt ở nơi dữ liệu thực sự cần quyết định, đồng thời tạo ranh giới có thể kiểm soát trước/sau vùng động.

Một số nguyên tắc:

1. Dùng SDF/CSDF cho phần có rate ổn định và cần lập lịch/buffer rõ.
2. Dùng DDF cho nhánh hoặc expansion phụ thuộc dữ liệu.
3. Chuẩn hóa đầu ra động thành schema và batch có giới hạn.
4. Giữ correlation key để ghép dữ liệu chính xác.
5. Đặt quota và timeout ở ranh giới giữa các vùng.
6. Đo queue và rate để điều chỉnh capacity theo workload thực tế.

## 9. Lựa chọn theo mức bảo đảm cần có

Không phải hệ thống nào cũng cần cùng một mức dự đoán:

| Yêu cầu | Cách tiếp cận phù hợp |
| --- | --- |
| Throughput trung bình đủ cho dashboard | Theo dõi trung bình và percentile, thêm buffer phù hợp |
| Không vượt giới hạn RAM | Cần cận trên cho queue, payload, state và concurrency |
| Không mất dữ liệu khi quá tải | Backpressure nếu nguồn hỗ trợ, hoặc durable queue và chính sách retry |
| Deadline cứng | Cần WCET/cận thời gian, scheduler phù hợp và giới hạn tài nguyên; percentile không đủ |
| Đầu vào có kích thước bất kỳ | Streaming từng phần, quota, giới hạn thời gian và xử lý quá khổ |
| Nhánh phụ thuộc dữ liệu | Dynamic scheduling, guard rõ và giới hạn fan-out |
| Kết quả xác định, dễ kiểm thử | Actor thuần, thứ tự input rõ, tránh side effect phụ thuộc lịch |
| Phân tích tĩnh trước khi chạy | Giới hạn mô hình về SDF/CSDF hoặc một lớp con có thể kiểm chứng |

### 9.1. Hard bound và thống kê

Cần phân biệt:

- **Hard bound:** cận được bảo đảm nếu các giả định đã nêu đúng.
- **Average:** trung bình quan sát trên tập dữ liệu.
- **Percentile:** ví dụ p99 nghĩa là 99% mẫu đo nằm dưới ngưỡng trong tập quan sát.
- **Forecast:** dự báo từ lịch sử, có sai số và phụ thuộc workload.

Nếu SLA yêu cầu không bao giờ vượt 100 ms, p99 = 80 ms không chứng minh yêu cầu đó. Nếu yêu cầu dashboard thường phản hồi nhanh, p95/p99 có thể là chỉ số vận hành hữu ích.

## 10. Java: flatMap có giới hạn expansion và concurrency

Ví dụ Java 17 dùng `Stream.flatMap` để mở rộng mỗi tài liệu thành các chunk. Mã giới hạn số chunk trước khi đưa vào stream kết quả:

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class BoundedExpansion {
    record Document(String id, String text) {}
    record Chunk(String documentId, int index, String text) {}

    static final int MAX_CHUNKS = 100;
    static final int CHUNK_SIZE = 1_000;

    static List<Chunk> split(Document document) {
        String text = document.text();
        int count = (text.length() + CHUNK_SIZE - 1) / CHUNK_SIZE;

        if (count > MAX_CHUNKS) {
            throw new IllegalArgumentException("Document is too large");
        }

        return IntStream.range(0, count)
            .mapToObj(i -> {
                int start = i * CHUNK_SIZE;
                int end = Math.min(start + CHUNK_SIZE, text.length());
                return new Chunk(
                    document.id(), i, text.substring(start, end));
            })
            .toList();
    }

    public static void main(String[] args) {
        List<Document> documents = List.of(
            new Document("D1", "A".repeat(2_500)),
            new Document("D2", ""),
            new Document("D3", "B".repeat(4_100))
        );

        List<Chunk> chunks = documents.stream()
            .flatMap(document -> split(document).stream())
            .toList();

        chunks.forEach(System.out::println);
    }
}
~~~

Hợp đồng của ví dụ:

- Mỗi chunk tối đa 1.000 ký tự.
- Mỗi document phát tối đa 100 chunk.
- Document rỗng phát 0 chunk.
- Document vượt giới hạn bị từ chối.

Đây là stream hữu hạn và tuần tự; nó minh họa cách giới hạn expansion, không phải scheduler DDF tổng quát. Ngoài ra, `split` tạo danh sách con trước khi làm phẳng, nên vẫn có bộ nhớ tạm tỷ lệ với số chunk của một document. Nếu muốn xử lý tài liệu lớn theo kiểu streaming, cần phát từng chunk dần thay vì materialize toàn bộ danh sách.

## 11. Reactive Streams: giới hạn concurrency và demand

Trong Project Reactor, có thể giới hạn số inner Publisher được xử lý đồng thời bằng overload của `flatMap`:

~~~java
import reactor.core.publisher.Flux;

record Document(String id, String text) {}
record Chunk(String documentId, int index, String text) {}

Flux<Document> documents = obtainDocuments();

Flux<Chunk> chunks = documents.flatMap(
    document -> splitAsFlux(document),
    8,   // tối đa số inner Publisher được đăng ký đồng thời
    16   // prefetch cho mỗi inner theo hợp đồng Reactor
);
~~~

`obtainDocuments` và `splitAsFlux` là các hàm do ứng dụng định nghĩa. Ví dụ cho thấy hai loại giới hạn:

- **Concurrency = 8:** giới hạn số inner Publisher hoạt động đồng thời qua toán tử này.
- **Prefetch = 16:** điều chỉnh nhu cầu lấy trước từ mỗi inner theo implementation Reactor.

Hai con số này không tự giới hạn tổng số chunk của một document. `splitAsFlux` vẫn cần kiểm tra kích thước đầu vào, giới hạn số chunk hoặc phát dần có kiểm soát.

Trong Reactive Streams, `Subscription.request(n)` thể hiện demand theo **số phần tử**, không phải tốc độ phần tử/giây. Nếu nguồn ngoài là push-only, adapter cần buffer hữu hạn, sampling, drop, lưu hàng đợi bền vững hoặc báo quá tải khi nguồn không thể giảm tốc.

## 12. Xử lý quá tải mà vẫn giữ hợp đồng dữ liệu

Khi queue đạt capacity, hệ thống phải có hành vi đã định nghĩa. Không có lựa chọn nào đúng cho mọi nghiệp vụ.

| Chính sách | Phù hợp khi | Đánh đổi |
| --- | --- | --- |
| Backpressure | Nguồn có thể giảm tốc | Tăng latency upstream |
| Reject/admission control | Có thể từ chối yêu cầu mới | Client phải retry hoặc báo lỗi |
| Drop newest | Dữ liệu mới không bắt buộc | Mất phần tử mới |
| Drop oldest | Chỉ cần trạng thái gần nhất | Mất lịch sử |
| Sampling | Telemetry/dashboard chấp nhận giảm mẫu | Không còn mọi sự kiện |
| Durable queue | Cần giữ dữ liệu khi consumer chậm | Tăng I/O, dung lượng và vận hành |
| Spill-to-disk | Burst lớn, cần giữ dữ liệu | Độ trễ và chi phí storage |
| Scale out | Công việc có thể chia độc lập | Tăng chi phí, coordination và network |

Chính sách phải được ghi trong hợp đồng hệ thống. Ví dụ, dashboard có thể dùng drop-oldest để luôn hiển thị trạng thái gần nhất; xử lý thanh toán thường không được tự ý drop giao dịch.

## 13. Quan sát để kiểm chứng dự đoán

Phân tích trước khi chạy cần được đối chiếu với dữ liệu runtime. Những chỉ số quan trọng:

- **Expansion factor:** số token đầu ra chia cho số token đầu vào.
- **Rate theo từng cạnh:** số token đến và được tiêu thụ mỗi giây.
- **Queue depth/high-water mark:** backlog hiện tại và đỉnh đã quan sát.
- **Active firing/concurrency:** số actor hoặc inner task đang chạy.
- **Payload size distribution:** kích thước trung bình, p95, p99 và cực đại.
- **Processing latency:** thời gian từng actor và end-to-end.
- **Blocked time:** thời gian chờ input, queue hoặc tài nguyên.
- **Drop/reject/retry:** lượng dữ liệu bị bỏ, từ chối hoặc chạy lại.
- **State cardinality:** số khóa và kích thước trạng thái đang giữ.

Không nên chỉ xem trung bình. Một pipeline có expansion trung bình 3 nhưng p99 là 200 có thể gặp burst lớn khi nhận một nhóm tài liệu đặc biệt.

Kiểm thử nên bao gồm input nhỏ, lớn nhất được hỗ trợ, payload bất thường, burst, consumer chậm, queue đầy, timeout và retry. Soak test giúp phát hiện backlog hoặc state tăng dần, nhưng không chứng minh mọi input đều nằm trong cận.

## 14. Quy trình chọn mức linh hoạt phù hợp

1. **Mô tả biến động dữ liệu:** nhánh nào thay đổi, số token nào phụ thuộc nội dung, có thể tạo burst ra sao?
2. **Đặt miền đầu vào:** giới hạn byte, số bản ghi, độ sâu, số khóa và thời gian xử lý.
3. **Đặt cận cho mỗi actor:** min/max consumption, production, fan-out và state.
4. **Chọn mô hình thực thi:** SDF/CSDF cho vùng cố định; DDF cho vùng động; task DAG cho công việc hữu hạn; streaming/reactive cho luồng liên tục.
5. **Chọn scheduler và concurrency:** xác định fairness, ưu tiên, deadline và giới hạn worker.
6. **Tính queue/buffer:** dùng burst envelope, tốc độ consumer tối thiểu và thời gian gián đoạn.
7. **Định nghĩa quá tải và lỗi:** backpressure, reject, drop, retry, timeout, cancellation.
8. **Đo và cập nhật:** so sánh cận thiết kế với p95/p99, high-water mark và workload thật.

Mỗi kết luận nên ghi rõ là **đã chứng minh theo giả định**, **ước lượng theo thống kê** hay **được quan sát trong kiểm thử**. Ba mức bằng chứng này không thay thế cho nhau.

## 15. Bài thực hành: chọn hợp đồng cho pipeline phân tích tài liệu

**Đề bài:** Một hệ thống nhận tối đa 300 tài liệu/phút. Mỗi tài liệu có thể sinh từ 0 đến 200 chunk. Mỗi chunk gọi dịch vụ embedding bên ngoài. Dịch vụ embedding xử lý ổn định 400 chunk/giây nhưng có thể ngừng phục vụ tối đa 2 giây khi bảo trì ngắn. Hệ thống có giới hạn 2 GiB RAM cho pipeline này.

Hãy thiết kế:

1. Giới hạn kích thước tài liệu và số chunk trên mỗi tài liệu.
2. Giới hạn concurrency cho các lời gọi embedding.
3. Cách tính backlog tối đa trong khoảng dịch vụ ngừng 2 giây.
4. Chính sách khi queue đầy.
5. Cách phân biệt yêu cầu hard bound với dự báo thống kê.
6. Các chỉ số runtime cần theo dõi.

<details>
<summary>Gợi ý lời giải</summary>

Tốc độ đầu vào tối đa theo số tài liệu là 5 tài liệu/giây. Nếu mỗi tài liệu đạt cận 200 chunk, tốc độ mở rộng cực đại theo hợp đồng là:

\[
5 \times 200 = 1000\ \text{chunk/s}.
\]

Trong 2 giây dịch vụ dừng, nếu nguồn vẫn tiếp tục phát ở cận này, backlog có thể tăng thêm tối đa:

\[
1000 \times 2 = 2000\ \text{chunk}.
\]

Con số này chỉ là cận theo các giả định tốc độ và thời gian dừng đã nêu; cần cộng queue hiện có, các task đang chạy, kích thước chunk, metadata và buffer ở các tầng khác. Khi dịch vụ phục hồi ở 400 chunk/s nhưng nguồn tiếp tục đưa 1.000 chunk/s, backlog vẫn tăng thêm 600 chunk/s. Do đó, chỉ buffer lớn hơn không giải quyết được tình trạng dài hạn.

Thiết kế cần giới hạn payload và expansion, concurrency theo connection/CPU/RAM, bounded queue và chính sách admission/backpressure hoặc durable queue. Nếu không thể điều tiết nguồn, phải từ chối hoặc lưu bền vững theo hợp đồng. Hard bound phải dựa trên cận đầu vào và thời gian ngừng tối đa được cam kết; p95/p99 từ lịch sử chỉ là số liệu thống kê.

Theo dõi expansion factor, incoming/outgoing rate, queue high-water, active requests, latency, lỗi, reject/retry, memory và thời gian phục hồi backlog.

</details>

### Câu hỏi tự kiểm tra

1. **Rate phụ thuộc dữ liệu có luôn khiến kết quả phi xác định không?** Không; actor vẫn có thể xác định nếu quy tắc và đầu vào xác định.
2. **Rate trung bình có đủ để chứng minh RAM không vượt giới hạn?** Không; cần cận burst, payload, queue và state.
3. **DDF có thể có cận trên production rate không?** Có, nếu hợp đồng giới hạn số đầu ra cho mỗi firing.
4. **Concurrency limit có giới hạn tổng expansion của một đầu vào không?** Không; cần thêm giới hạn số đầu ra hoặc kích thước input.
5. **p99 latency có phải hard deadline guarantee không?** Không; đó là percentile trên tập quan sát.
6. **Khi nào nên dùng mô hình lai?** Khi phần lớn pipeline có rate ổn định nhưng một vài bước cần nhánh hoặc expansion phụ thuộc dữ liệu.

## 16. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Dynamic Dataflow (DDF)** | Mô hình có rate hoặc nhánh xử lý phụ thuộc dữ liệu/trạng thái lúc chạy |
| **Flexibility** | Khả năng biểu đạt nhánh và số lượng token biến đổi |
| **Predictability** | Khả năng dự đoán hoặc chứng minh hành vi trong một phạm vi giả định |
| **Hard bound** | Cận được bảo đảm dưới các giả định xác định |
| **Statistical percentile** | Ngưỡng thống kê như p95/p99 trên tập quan sát |
| **Production/consumption rate** | Số token phát/tiêu thụ trong một firing |
| **Burst envelope** | Cận mô tả lượng dữ liệu có thể đến trong một khoảng |
| **Boundedness** | Tính chất số token hoặc tài nguyên có giới hạn |
| **Concurrency limit** | Giới hạn số tác vụ/nhánh hoạt động đồng thời |
| **Backpressure** | Điều tiết lượng dữ liệu gửi theo demand |
| **Admission control** | Chấp nhận, trì hoãn hoặc từ chối đầu vào theo năng lực |
| **Hybrid dataflow** | Kết hợp vùng xử lý tĩnh và động trong cùng pipeline |

## 17. Kết luận

DDF tăng khả năng mô hình hóa dữ liệu biến đổi bằng cách cho phép số token tiêu thụ, số token phát ra và nhánh xử lý phụ thuộc vào dữ liệu thực tế. Đổi lại, runtime phải lập lịch động và người thiết kế khó dự đoán tài nguyên nếu không có giới hạn cho input, expansion, state, queue và thời gian xử lý.

**Linh hoạt không bắt buộc phải đồng nghĩa với không kiểm soát.** Có thể giữ nhánh động nhưng đặt cận trên, giới hạn concurrency, quản lý buffer, timeout và chính sách quá tải; cũng có thể kết hợp vùng SDF/CSDF với vùng DDF. Hãy phân biệt cận được chứng minh với số liệu thống kê, rồi chọn mức bảo đảm phù hợp với RAM, throughput, latency và deadline của hệ thống.
