# Nút nguồn, nút biến đổi và nút đầu ra trong đồ thị dataflow

## Mục tiêu bài học

Trong **Dataflow Programming**, chương trình được mô tả bằng một đồ thị các tác vụ và quan hệ phụ thuộc dữ liệu. Tác vụ có thể chạy khi dữ liệu đầu vào cần thiết đã sẵn sàng, thay vì nhất thiết chạy theo thứ tự các câu lệnh trong mã nguồn. Ba loại nút cơ bản của đồ thị là **nút nguồn (source)**, **nút biến đổi (transform/operator)** và **nút đầu ra (sink)**.

Sau bài này, người học có thể:

- Phân biệt trách nhiệm, dữ liệu vào/ra và điều kiện kích hoạt của từng loại nút.
- Vẽ một pipeline có nhánh (fan-out), điểm hợp nhất (fan-in) và xác định phụ thuộc thực thi.
- Chọn phép biến đổi thích hợp cho bản ghi riêng lẻ, tập dữ liệu hoặc luồng sự kiện.
- Giải thích vì sao tốc độ nguồn, nút xử lý và đích phải được điều phối bằng hàng đợi, nhu cầu nhận dữ liệu (demand) hoặc backpressure.
- Hiện thực một đồ thị đơn giản bằng Java CompletableFuture; nhận biết khi nào cần dùng mô hình Reactive Streams cho luồng liên tục.
- Thiết kế đường lỗi, quy tắc chống ghi trùng và cơ chế quan sát cho từng nút.

## 1. Ba vai trò tạo nên một đồ thị dữ liệu

Một **đồ thị dataflow** gồm tập nút (vertices) và các cạnh có hướng (directed edges). Nút biểu diễn một phép tính hoặc một tác vụ I/O; cạnh thể hiện dữ liệu được chuyển từ đầu ra của nút này đến đầu vào của nút khác. Khi dữ liệu trên một cạnh chưa sẵn sàng, nút phụ thuộc vào cạnh đó chưa thể thực hiện phần công việc tương ứng.

| Loại nút | Đầu vào từ đồ thị | Công việc chính | Đầu ra vào đồ thị | Ví dụ |
|---|---|---|---|---|
| **Source** (nguồn) | Thường không có | Đọc, nhận hoặc tạo dữ liệu | Một hay nhiều luồng/tập dữ liệu | Đọc CSV, truy vấn database, nhận message |
| **Transform** (biến đổi) | Một hoặc nhiều | Chuyển dạng, lọc, kết hợp, tổng hợp | Không, một hoặc nhiều luồng/tập dữ liệu tùy toán tử | map, filter, join, aggregate |
| **Sink** (đầu ra/đích) | Một hoặc nhiều | Tiêu thụ dữ liệu, tạo kết quả hoặc tác động bên ngoài | Thường không có đầu ra dữ liệu của pipeline | Ghi database, đẩy API, gửi cảnh báo |

Sơ đồ đơn giản:

~~~mermaid
flowchart LR
    S["Source: đọc đơn hàng"] --> V["Transform: kiểm tra dữ liệu"]
    V --> N["Transform: chuẩn hóa"]
    N --> A["Transform: tính doanh thu"]
    A --> K["Sink: ghi bảng tổng hợp"]
    N --> L["Sink: lưu bản ghi hợp lệ"]
~~~

Ở đây, nút chuẩn hóa có **hai cạnh đầu ra**: một nhánh tính doanh thu và một nhánh lưu bản ghi. Hai nhánh chỉ cần đợi kết quả chuẩn hóa; chúng không nhất thiết phải đợi nhau. Trình lập lịch có thể xử lý chúng đồng thời nếu có tài nguyên và ngữ nghĩa thực thi cho phép.

Lưu ý:

- **Nút** là đơn vị logic trong đồ thị, không đồng nghĩa một luồng hệ điều hành, một máy chủ hay một lần gọi hàm. Hệ thống có thể chạy nhiều bản sao của cùng một nút hoặc gộp nhiều nút vào một tác vụ vật lý.
- **Cạnh** có thể mang một giá trị đơn, một batch, một future, một stream hoặc một thông báo điều khiển. Đồ thị phải xác định rõ loại dữ liệu và thời điểm dữ liệu được coi là sẵn sàng.
- Cùng một nguồn có thể phát nhiều phần tử. Cùng một transform có thể được kích hoạt nhiều lần, ví dụ mỗi bản ghi, mỗi batch hoặc mỗi cửa sổ thời gian.
- Với đồ thị không chu trình (**DAG**), các phụ thuộc có thể được xếp theo thứ tự tô-pô. Một số hệ dataflow cho phép vòng lặp/feedback, nhưng phải có quy tắc rõ ràng để tránh chờ nhau vô hạn.

### Phụ thuộc dữ liệu khác với thứ tự câu lệnh

Giả sử hai phép tính độc lập cùng nhận từ một nguồn:

~~~mermaid
flowchart LR
    S["Source: danh sách giao dịch"] --> C["Transform: đếm giao dịch"]
    S --> T["Transform: tính tổng tiền"]
    C --> M["Transform: ghép thống kê"]
    T --> M
    M --> O["Sink: xuất báo cáo"]
~~~

Nút ghép thống kê cần **cả số lượng và tổng tiền**, nên phải đợi cả hai cạnh đầu vào. Ngược lại, hai nút đếm và tính tổng có thể sẵn sàng cùng lúc. Đó là cách đồ thị biểu diễn quan hệ phụ thuộc một cách tường minh.

## 2. Nút nguồn (source): dữ liệu đi vào từ đâu?

**Nút nguồn** nằm ở ranh giới đầu vào của pipeline. Nó khởi tạo dữ liệu cho các cạnh phía sau từ hệ thống bên ngoài, trạng thái lưu trữ hoặc bộ tạo dữ liệu. Source thường không có cạnh dữ liệu đầu vào, nhưng có thể phụ thuộc vào cấu hình, lịch chạy, tín hiệu kích hoạt hoặc cơ chế kiểm soát nhu cầu của downstream.

### Các kiểu source thường gặp

| Phân loại | Đặc điểm | Ví dụ | Điều cần thiết kế |
|---|---|---|---|
| **Hữu hạn (bounded)** | Có điểm kết thúc xác định | File CSV, một truy vấn SQL, danh sách đơn hàng | Chỉ dấu kết thúc, batch size, lỗi đọc |
| **Không hữu hạn (unbounded)** | Có thể tiếp tục phát sự kiện | Kafka topic, WebSocket, cảm biến | Tốc độ, offset, watermark, dừng và khôi phục |
| **Pull** | Downstream chủ động yêu cầu dữ liệu | Đọc iterator, phân trang API | Kích thước lần đọc, giới hạn tốc độ |
| **Push** | Producer chủ động đưa dữ liệu đến | Webhook, sự kiện mạng | Bộ đệm, giới hạn tải, áp lực ngược |

Thuật ngữ **hot/cold** cũng thường xuất hiện trong hệ reactive: nguồn *cold* thường khởi tạo lại quá trình phát dữ liệu khi có subscription mới; nguồn *hot* có thể phát độc lập với từng subscriber. Đây là hành vi của **cách tổ chức nguồn**, không phải thuộc tính bắt buộc của mọi source.

### Hợp đồng (contract) của source

Khi thiết kế source, trả lời được các câu hỏi sau:

1. **Kiểu dữ liệu:** mỗi phần tử có schema nào, field nào bắt buộc, đơn vị đo nào? Ví dụ amountCents là số nguyên tiền xu nhỏ nhất, thay vì số thực dễ phát sinh sai số.
2. **Định danh:** mỗi bản ghi có orderId/eventId duy nhất để downstream truy vết và khử trùng lặp không?
3. **Thời gian:** sự kiện mang event time (thời điểm phát sinh) hay chỉ processing/ingestion time (thời điểm hệ thống nhận/xử lý)?
4. **Thứ tự:** nguồn có giữ thứ tự toàn cục hay chỉ trong một partition? Khi song song hóa, thứ tự có còn được đảm bảo?
5. **Lỗi và hồi phục:** có thể retry đọc dữ liệu không; có offset/checkpoint để đọc tiếp từ vị trí trước đó không; liệu retry có phát lại bản ghi?
6. **Áp lực:** source có thể tạm dừng, giảm nhịp hoặc chỉ phát khi có demand không?

Ví dụ, source đọc file orders.csv cần làm rõ UTF-8, delimiter, xử lý dòng sai định dạng, kích thước file và khi nào phát tín hiệu hoàn tất. Source nhận sự kiện từ broker cần thêm thông tin partition, offset và thời điểm xác nhận đã xử lý (acknowledgment).

> **Nguyên tắc:** source chịu trách nhiệm đưa dữ liệu vào đồ thị với hợp đồng rõ ràng. Kiểm tra hợp lệ theo nghiệp vụ thường được tách thành transform riêng để dễ quan sát, tái sử dụng và kiểm thử.

## 3. Nút biến đổi (transform): dữ liệu được xử lý thế nào?

**Transform** đọc dữ liệu từ upstream và sinh dữ liệu cho downstream. Transform có thể thay đổi giá trị, số lượng, cấu trúc hoặc cách nhóm phần tử. Trong triển khai pipeline thực tế, đây thường là nơi chứa phần lớn logic nghiệp vụ.

### Phân loại theo ảnh hưởng lên phần tử

| Toán tử | Quan hệ đầu vào → đầu ra | Công dụng | Ví dụ |
|---|---|---|---|
| **map** | 1 → 1 | Biến đổi mỗi phần tử | Đổi số tiền từ đồng sang đơn vị nhỏ nhất |
| **filter** | 1 → 0 hoặc 1 | Giữ/bỏ phần tử theo điều kiện | Giữ đơn hàng đã thanh toán |
| **flatMap** | 1 → 0..n | Mở rộng một phần tử thành nhiều phần tử | Một hóa đơn thành các dòng hàng |
| **reduce/aggregate** | n → 1 (theo nhóm/cửa sổ) | Tổng hợp | Tính tổng doanh thu theo ngày |
| **groupBy/keyBy** | n → các nhóm có khóa | Phân vùng luồng để xử lý trạng thái theo khóa | Gom theo storeId |
| **join** | Nhiều đầu vào → kết quả kết hợp | Liên kết các tập/luồng | Ghép order với thông tin khách hàng |
| **merge/union** | Nhiều đầu vào → một luồng | Hợp nhất luồng | Gộp sự kiện hai vùng |
| **window** | Luồng vô hạn → các nhóm hữu hạn | Tổng hợp theo thời gian hoặc số lượng | Doanh thu mỗi 5 phút |

Số phần tử thay đổi theo toán tử; ví dụ filter bỏ bản ghi không hợp lệ, flatMap tạo nhiều dòng, aggregate xuất một kết quả trên mỗi nhóm. **Không mặc định mỗi input đều sinh đúng một output.**

### Transform không trạng thái và có trạng thái

**Stateless transform** tính kết quả từ bản ghi hiện tại và cấu hình bất biến. Ví dụ: chuẩn hóa email, đổi kiểu dữ liệu, nhân giá trị, kiểm tra định dạng. Loại này dễ phân phối vì các bản ghi có thể được xử lý độc lập.

**Stateful transform** cần nhớ dữ liệu đã đến: đếm số lượng, khử trùng lặp theo eventId, join, cửa sổ thời gian hoặc phát hiện bất thường theo chuỗi. State có thể đặt trong bộ nhớ hoặc kho lưu trữ; cần xác định:

- **Khóa phân vùng (key):** trạng thái của khách hàng A có độc lập với khách hàng B không?
- **Vòng đời trạng thái:** khi nào xóa dữ liệu cũ, hết hạn cửa sổ hoặc hết TTL?
- **Khôi phục:** có cần checkpoint/snapshot và replay từ nguồn sau khi crash không?
- **Phân phối:** nếu một khóa phải được xử lý tuần tự, làm sao tránh cập nhật song song gây sai lệch?

Ví dụ với sự kiện thanh toán:

~~~text
Input:
  {eventId: "e1", storeId: "HN", amount: 120000, paid: true}
  {eventId: "e2", storeId: "HN", amount:  50000, paid: false}
  {eventId: "e3", storeId: "HCM", amount: 80000, paid: true}

filter(paid == true)          -> e1, e3
keyBy(storeId)               -> nhóm HN và HCM
sum(amount) theo từng nhóm   -> {HN: 120000, HCM: 80000}
~~~

Nếu luồng tiếp tục vô hạn, phép sum theo khóa cũng tiếp tục cập nhật; muốn kết quả "mỗi ngày" cần xác định **window** và quy tắc xử lý sự kiện đến muộn, không thể chỉ dùng sum chung chung.

### Transform thuần và tác dụng phụ

Một transform **thuần** (pure) có cùng đầu vào sẽ cho cùng đầu ra và không tự ghi database, gửi email hoặc thay đổi tài nguyên bên ngoài. Đặc tính này giúp replay, retry và kiểm thử dễ hơn. Ngược lại, transform gọi API bên ngoài có thể tạo tác dụng phụ, độ trễ và lỗi độc lập với nội dung dữ liệu.

Không phải mọi transform đều có thể thuần: tra cứu hồ sơ, enrich dữ liệu từ dịch vụ khác hoặc cập nhật state có thể phải dùng I/O. Khi đó cần ghi rõ điểm side effect, timeout, retry, cache và cách tránh thao tác trùng. Nếu chỉ có thể tách tác dụng phụ ra sink thì ranh giới giữa logic xử lý và I/O sẽ dễ kiểm soát hơn.

### Khi có nhiều đầu vào

Đối với transform hai đầu vào, điều kiện kích hoạt phụ thuộc **ngữ nghĩa toán tử**, không phải mọi nút nhiều đầu vào đều chờ toàn bộ stream kết thúc:

- **zip:** ghép phần tử tương ứng từ mỗi nguồn, thường phải chờ một phần tử ở mỗi phía.
- **combineLatest:** phát kết quả từ các giá trị mới nhất khi các phía đã có giá trị cần thiết.
- **join theo khóa/thời gian:** chờ bản ghi tương ứng trong phạm vi khóa và khoảng thời gian xác định; có thể giữ state để chờ.
- **merge:** có thể phát bản ghi ngay khi bất kỳ upstream nào đưa dữ liệu tới.
- **thenCombine của CompletableFuture:** chờ **cả hai future** hoàn tất thành công rồi kết hợp kết quả.

Chọn nhầm toán tử có thể làm đồ thị bị giữ dữ liệu quá lâu, tăng bộ nhớ, thay đổi thứ tự hoặc thiếu kết quả.

## 4. Nút đầu ra (sink): kết quả đi đến đâu?

**Sink** là ranh giới mà pipeline tiêu thụ kết quả. Sink thường không phát thêm phần tử cho downstream của đồ thị hiện tại, nhưng vẫn có thể trả về **trạng thái hoàn tất, acknowledgment, số bản ghi ghi được hoặc lỗi**. Không nên nhầm trạng thái hoàn tất đó với cạnh dữ liệu nghiệp vụ.

Các sink phổ biến gồm ghi vào bảng cơ sở dữ liệu, object storage, search index, message broker khác, hệ thống cảnh báo, file kết quả hay màn hình giám sát. Trong demo, in ra console cũng là một sink, nhưng console **không có tính bền vững** để đảm bảo lưu trữ.

### Thiết kế sink đáng tin cậy

| Câu hỏi | Vì sao quan trọng | Cách tiếp cận |
|---|---|---|
| Sink có ghi theo từng bản ghi hay batch? | Quyết định throughput và độ trễ | Batch có kích thước/thời gian giới hạn |
| Nếu ghi thất bại, bản ghi có được phát lại? | Retry có thể gây trùng | Idempotency key, upsert, unique constraint |
| Khi nào xác nhận dữ liệu đã xử lý? | Ack sớm có thể làm mất dữ liệu khi crash | Chỉ ack sau khi thỏa điều kiện lưu bền cần thiết |
| Nếu đích chậm/không phản hồi? | Bộ nhớ upstream có thể tăng vô hạn | Timeout, giới hạn concurrency, backpressure |
| Nếu ghi thành công nhưng phản hồi thất lạc? | Producer không biết giao dịch đã ghi hay chưa | Retry an toàn bằng key, kiểm tra trạng thái |
| Nhiều đích cần cùng thành công? | Dễ sinh trạng thái lệch | Định nghĩa ranh giới giao dịch, outbox hoặc bù trừ |

**Idempotency** nghĩa là xử lý lại cùng một thao tác với cùng định danh không tạo thêm tác dụng ngoài ý muốn. Ví dụ, ghi doanh thu cho reportDate bằng thao tác upsert theo khóa (storeId, reportDate) có thể an toàn hơn cộng dồn không kiểm soát sau mỗi lần retry. Tuy vậy, phép upsert vẫn cần kiểm soát dữ liệu đến muộn và cập nhật đồng thời.

Phân biệt bảo đảm xử lý:

- **At-most-once:** không chủ động phát lại; có thể mất bản ghi khi lỗi.
- **At-least-once:** phát lại để giảm mất bản ghi; **có thể xuất hiện bản sao**.
- **Exactly-once effect:** kết quả cuối quan sát được tương đương mỗi sự kiện được áp dụng đúng một lần. Cần phối hợp source offset/checkpoint, trạng thái transform và cơ chế ghi sink; một toán tử hay một tên API riêng lẻ không tự bảo đảm điều này cho toàn hệ thống.

## 5. Thiết kế một pipeline có đủ ba loại nút

Xét yêu cầu: mỗi đợt nhận các đơn hàng, chỉ tính đơn đã thanh toán, tổng hợp doanh thu và lưu thêm danh sách đơn hợp lệ.

~~~mermaid
flowchart TD
    S["S1 · Source: đọc đơn hàng"] --> V["T1 · Transform: kiểm tra schema"]
    V -->|hợp lệ| F["T2 · Transform: lọc paid"]
    V -->|không hợp lệ| E["K1 · Sink: lưu bản ghi lỗi"]
    F --> C["T3 · Transform: chuẩn hóa tiền/khóa"]
    C --> A["T4 · Transform: aggregate theo cửa hàng"]
    C --> D["K2 · Sink: lưu đơn hợp lệ"]
    A --> R["K3 · Sink: ghi báo cáo doanh thu"]
~~~

Mỗi cạnh nên có hợp đồng rõ:

| Cạnh | Kiểu dữ liệu dự kiến | Quy tắc |
|---|---|---|
| S1 → T1 | RawOrder | Dữ liệu gốc có eventId, storeId, amount, paid |
| T1 → T2 | ValidatedOrder | Đã parse và kiểm tra field bắt buộc |
| T1 → K1 | RejectedOrder | Có eventId, nguyên nhân lỗi và dữ liệu phù hợp để điều tra |
| T2 → T3 | PaidOrder | Chỉ còn đơn đã thanh toán |
| T3 → T4 / K2 | NormalizedOrder | Tiền là số nguyên theo đơn vị thống nhất |
| T4 → K3 | RevenueSummary | Có khóa cửa hàng, kỳ tổng hợp và tổng tiền |

Một vài quyết định kỹ thuật cần chốt trước khi hiện thực:

1. **Định nghĩa đơn hợp lệ:** amount phải dương? storeId được phép rỗng? Bản ghi lặp eventId xử lý ở đâu?
2. **Định nghĩa doanh thu:** chỉ tính đơn paid, xử lý hoàn tiền thế nào, theo ngày đặt hàng hay ngày thanh toán?
3. **Đầu ra sai lệch:** bản ghi lỗi đi vào dead-letter sink, log hay bị loại bỏ? Có dữ liệu nhạy cảm cần che khi log không?
4. **Điều kiện hoàn tất:** với batch, chỉ kết thúc khi các sink cần thiết xác nhận. Với stream, có thể không có điểm kết thúc tự nhiên.
5. **Thứ tự:** nếu cần số dư tài khoản theo đúng thứ tự sự kiện, phải giữ thứ tự trong cùng khóa; nếu chỉ tính tổng theo giao hoán, có thể song song hóa nhiều hơn.

**Fan-out** tại T3 giúp tái sử dụng một kết quả chuẩn hóa cho hai mục đích. **Fan-in** có thể được thêm nếu báo cáo cần kết hợp tổng doanh thu và số đơn; nút fan-in phải đợi đúng những kết quả mà nó cần. Nhánh lỗi tại T1 có vai trò quan sát và xử lý dữ liệu sai, không nên âm thầm làm mất thông tin.

## 6. Hiện thực đồ thị bằng CompletableFuture (Java 17+)

Ví dụ sau dùng một batch dữ liệu trong bộ nhớ để tập trung vào **quan hệ phụ thuộc**. Nó có source lấy dữ liệu, transform lọc/chuẩn hóa, hai transform tính toán độc lập, transform kết hợp kết quả và một sink xuất thống kê.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class DataflowNodesDemo {
    record RawOrder(String id, long amountCents, boolean paid) {}
    record PaidOrder(String id, long amountCents) {}
    record Summary(long paidCount, long totalCents) {}

    // Source: cung cấp batch đầu vào.
    static List<RawOrder> readOrders() {
        return List.of(
            new RawOrder("o-01", 120_000, true),
            new RawOrder("o-02",  50_000, false),
            new RawOrder("o-03",  80_000, true)
        );
    }

    // Transform: lọc theo nghiệp vụ và chuyển sang kiểu có ý nghĩa hơn.
    static List<PaidOrder> keepPaidOrders(List<RawOrder> orders) {
        return orders.stream()
            .filter(order -> order.paid() && order.amountCents() > 0)
            .map(order -> new PaidOrder(order.id(), order.amountCents()))
            .toList();
    }

    // Sink: demo bằng console; production sẽ thay bằng thao tác ghi bền.
    static CompletableFuture<Void> writeSummary(
            Summary summary, ExecutorService ioPool) {
        return CompletableFuture.runAsync(
            () -> System.out.printf(
                "Paid orders: %d, total cents: %d%n",
                summary.paidCount(), summary.totalCents()),
            ioPool
        );
    }

    public static void main(String[] args) {
        ExecutorService ioPool = Executors.newFixedThreadPool(2);
        ExecutorService cpuPool = Executors.newFixedThreadPool(2);

        try {
            CompletableFuture<List<RawOrder>> source =
                CompletableFuture.supplyAsync(
                    DataflowNodesDemo::readOrders, ioPool);

            CompletableFuture<List<PaidOrder>> valid =
                source.thenApplyAsync(
                    DataflowNodesDemo::keepPaidOrders, cpuPool);

            // Fan-out: hai tác vụ đọc cùng kết quả của nút valid.
            CompletableFuture<Long> count =
                valid.thenApplyAsync(orders -> (long) orders.size(), cpuPool);
            CompletableFuture<Long> total =
                valid.thenApplyAsync(
                    orders -> orders.stream()
                        .mapToLong(PaidOrder::amountCents).sum(),
                    cpuPool);

            // Fan-in: chỉ có Summary khi count và total đều hoàn tất.
            CompletableFuture<Summary> summary =
                count.thenCombine(total, Summary::new);

            // thenCompose nối một tác vụ async mà không tạo future lồng nhau.
            CompletableFuture<Void> sink =
                summary.thenCompose(result -> writeSummary(result, ioPool));

            sink.join(); // Chờ sink hoàn tất; lỗi được báo bằng CompletionException.
        } finally {
            ioPool.shutdown();
            cpuPool.shutdown();
        }
    }
}
~~~

Kết quả mong đợi:

~~~text
Paid orders: 2, total cents: 200000
~~~

Ánh xạ mã nguồn sang đồ thị:

~~~mermaid
flowchart LR
    A["supplyAsync · source"] --> B["thenApplyAsync · filter/map"]
    B --> C["thenApplyAsync · count"]
    B --> D["thenApplyAsync · sum"]
    C --> E["thenCombine · summary"]
    D --> E
    E --> F["thenCompose · sink"]
~~~

**Điểm cần quan sát trong ví dụ:**

- Source hoàn tất thì transform valid mới có dữ liệu. Hai nhánh count và total có thể được lên lịch độc lập; kết quả của chúng phải có trước summary.
- thenCombine biểu diễn chính xác quan hệ **chờ hai kết quả**. thenCompose được dùng vì sink trả về CompletableFuture; dùng thenApply tại đây sẽ tạo CompletableFuture<CompletableFuture<Void>> và việc chờ tầng ngoài không nhất thiết đồng nghĩa sink đã xong.
- Executor tách biệt hỗ trợ phân bổ tác vụ I/O và CPU. Ví dụ chưa tối ưu hiệu năng; công việc map/filter rất nhỏ nên chi phí chuyển thread có thể lớn hơn lợi ích.
- CompletableFuture truyền trạng thái hoàn tất/lỗi qua chuỗi phụ thuộc. Nếu source hoặc transform thất bại, sink thành công ở cuối chuỗi sẽ không được gọi. Trong ứng dụng thật, cần xác định chính sách ghi log, retry có giới hạn và cách thông báo lỗi.
- Ở đây **mỗi future mang một batch**, nên dù các nhánh count/total có thể chạy đồng thời, mã chưa phải bộ xử lý stream vô hạn theo từng bản ghi và **chưa có backpressure tự động**.

Nếu muốn xác thực lỗi, có thể thử để readOrders ném RuntimeException và quan sát sink.join() báo thất bại; tránh catch rồi trả kết quả giả trừ khi đó là chính sách fallback đã được xác định rõ.

## 7. Khi dữ liệu đến liên tục: Reactive Streams và backpressure

Trong pipeline chạy liên tục, vấn đề không chỉ là nút nào hoàn thành trước. Nếu source phát 10.000 sự kiện/giây nhưng sink chỉ ghi được 1.000 sự kiện/giây, lượng dữ liệu chưa xử lý sẽ tích tụ. Nếu không giới hạn, bộ đệm có thể cạn bộ nhớ; nếu bỏ dữ liệu tùy tiện, kết quả sẽ sai.

**Backpressure** là cơ chế để bên nhận truyền tín hiệu về khả năng tiêu thụ cho bên phát. Trong đặc tả Reactive Streams, subscriber gọi request(n) để yêu cầu tối đa n phần tử từ subscription (nhu cầu còn lại được tích lũy theo quy tắc của giao thức). Publisher tuân thủ giao thức chỉ phát trong phạm vi demand đã nhận.

~~~mermaid
flowchart LR
    S["Publisher / Source"] -->|"onNext(data)"| T["Processor / Transform"]
    T -->|"onNext(result)"| K["Subscriber / Sink"]
    K -.->|"request(n)"| T
    T -.->|"request(n)"| S
~~~

Ở API Java Flow chuẩn (java.util.concurrent.Flow), ba giao diện chính là Publisher, Processor và Subscriber. Chúng tương ứng khá gần với source, transform và sink, nhưng **vai trò đồ thị là khái niệm thiết kế**, còn các giao diện là hợp đồng giao tiếp. Publisher thường phát dữ liệu khi có demand; Processor đồng thời tiêu thụ upstream và phát downstream; Subscriber xử lý đầu cuối.

Ví dụ dùng thư viện Project Reactor (cần có phụ thuộc reactor-core trong dự án):

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

public class ReactiveDataflowDemo {
    public static void main(String[] args) {
        Flux<Integer> source = Flux.range(1, 5); // Source

        Flux<Integer> transformed = source
            .filter(n -> n % 2 != 0) // Transform: chỉ lấy số lẻ
            .map(n -> n * 10);        // Transform: nhân 10

        transformed.subscribe(new BaseSubscriber<Integer>() {
            @Override
            protected void hookOnSubscribe(Subscription subscription) {
                request(1); // Sink yêu cầu một phần tử đầu tiên.
            }

            @Override
            protected void hookOnNext(Integer value) {
                System.out.println("Stored: " + value);
                request(1); // Xử lý xong mới yêu cầu phần tử tiếp.
            }

            @Override
            protected void hookOnError(Throwable error) {
                System.err.println("Pipeline failed: " + error);
            }
        });
    }
}
~~~

Kết quả: ba dòng Stored: 10, Stored: 30, Stored: 50. Ví dụ chỉ minh họa cơ chế request theo từng phần tử; một sink ghi database thực sự phải xử lý **ghi bất đồng bộ và xác nhận hoàn tất**, không được request phần tử tiếp theo sớm nếu bộ đệm hoặc concurrency không được kiểm soát. Đặc biệt, việc gọi subscribe() với callback mặc định thường tương đương yêu cầu rất nhiều phần tử, nên không thể coi mọi đoạn mã Reactor tự động giới hạn tốc độ theo ý muốn.

### Chọn cách phối hợp tốc độ

| Biện pháp | Khi phù hợp | Rủi ro hoặc giới hạn |
|---|---|---|
| **Demand/backpressure** | Publisher và các stage hỗ trợ giao thức | Nguồn push bên ngoài có thể không dừng được |
| **Hàng đợi có giới hạn** | Tách tốc độ producer/consumer | Phải quy định hành vi khi hàng đợi đầy |
| **Batching** | Sink ghi tốt hơn theo lô | Tăng độ trễ và cần giới hạn lô |
| **Giới hạn số tác vụ đồng thời** | Gọi API hoặc ghi database | Cần điều chỉnh theo năng lực downstream |
| **Buffer + tràn có chính sách** | Chấp nhận tích lũy ngắn hạn | Drop có thể không chấp nhận được với dữ liệu nghiệp vụ |
| **Lưu bền trung gian** | Cần chịu tải đột biến và khôi phục | Tăng độ phức tạp vận hành, độ trễ và chi phí |

Các toán tử như buffer, window, throttle và debounce có ngữ nghĩa khác nhau. Chẳng hạn debounce chỉ giữ sự kiện sau một khoảng yên lặng, có thể **làm mất các cập nhật trung gian một cách có chủ đích**; không nên dùng để xử lý dữ liệu tài chính khi mọi giao dịch đều cần được lưu.

## 8. Lỗi, hủy, phát lại và quan sát theo từng nút

Một đồ thị đúng về kiểu dữ liệu vẫn có thể sai khi vận hành. Nên định nghĩa đường lỗi cùng lúc với đường dữ liệu:

| Vị trí lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| Source | API timeout, file không đọc được, broker mất kết nối | Retry có giới hạn, checkpoint/offset, báo lỗi hệ thống |
| Transform | Parse sai, rule validation không đạt | Phân biệt dữ liệu không hợp lệ với lỗi kỹ thuật; có thể tách nhánh rejected |
| Stateful transform | Mất state, lỗi checkpoint, phân vùng thay đổi | Khôi phục state và replay theo cơ chế nhất quán |
| Sink | Database timeout, ghi trùng, quota đầy | Retry an toàn, idempotency, hạn chế concurrency, dead-letter khi cần |

Ba loại kết quả cần phân biệt: **thành công**, **dữ liệu nghiệp vụ bị từ chối** (ví dụ amount âm) và **lỗi xử lý** (ví dụ không kết nối được database). Không nên dùng một catch chung nuốt hết ngoại lệ rồi báo thành công. Với stream, lỗi thường có thể chấm dứt subscription; nếu muốn tiếp tục xử lý từng bản ghi lỗi, phải thiết kế toán tử hoặc nhánh lỗi phù hợp.

Ngoài ra:

- **Hủy (cancellation):** khi downstream không còn cần kết quả, upstream nên dừng tác vụ có thể hủy để tránh tiêu tốn tài nguyên.
- **Timeout:** áp dụng cho I/O và tác vụ chờ kết quả; không chỉ chờ vô hạn tại điểm fan-in.
- **Retry:** đặt tại ranh giới phù hợp, có số lần/độ trễ tối đa, tránh retry chồng nhiều tầng gây bão yêu cầu.
- **Metrics:** theo dõi tốc độ vào/ra mỗi nút, error rate, latency, queue depth, backlog/lag, số retry và thời gian chờ sink.
- **Tracing:** gắn correlationId/eventId qua các nút để truy một bản ghi từ source đến sink; cẩn trọng với dữ liệu nhạy cảm trong log.
- **Đường kết thúc:** batch cần tín hiệu hoàn tất; stream cần cách shutdown và flush các bản ghi đang xử lý.

Trong nhánh song song, một sink báo thành công **không chứng minh toàn bộ pipeline thành công**. Nếu yêu cầu cả sink báo cáo và sink lưu dữ liệu gốc đều hoàn tất, cần một điểm tổng hợp trạng thái của cả hai. Trên CompletableFuture có thể dùng allOf(...) để chờ nhiều future; khi cần atomicity giữa nhiều hệ thống độc lập thì allOf chỉ là **cơ chế chờ**, không phải giao dịch phân tán.

## 9. Những nhầm lẫn thường gặp

1. **Xem source là toàn bộ pipeline:** nguồn chỉ cung cấp dữ liệu; việc làm sạch, chuẩn hóa và áp dụng nghiệp vụ nên có ranh giới rõ để kiểm thử từng bước.
2. **Cho rằng mọi transform đều chạy song song:** chỉ những phần việc không vướng phụ thuộc và được scheduler cấp tài nguyên mới có thể song song. Một khóa stateful đôi khi phải xử lý tuần tự.
3. **Lẫn fan-out với sao chép dữ liệu đã lưu:** hai nhánh dùng chung dữ liệu logic không bảo đảm mỗi bên đã ghi bền; phải kiểm tra ack của từng sink.
4. **Nhầm dataflow với một DAG chỉ chạy một lần:** DAG rất hữu ích, nhưng một graph có thể xử lý nhiều event, batch và cửa sổ; một số hệ còn hỗ trợ feedback có điều kiện.
5. **Dùng merge khi cần join:** merge chỉ hợp luồng; join cần logic đối sánh theo khóa/thời gian và thường giữ state.
6. **Cho rằng CompletableFuture đã có backpressure:** future mô hình hóa hoàn tất của tác vụ; nếu tạo vô hạn future mà không giới hạn concurrency và bộ đệm, bộ nhớ vẫn tăng.
7. **Tự nhận "exactly once" vì có retry:** retry thường làm tăng khả năng phát lại; hiệu ứng đúng một lần cần phối hợp từ nguồn đến đích.
8. **Bỏ qua nhu cầu kiểm toán:** không có eventId, metric và đường lỗi thì rất khó giải thích một bản ghi đã bị loại ở đâu.

## 10. Bài tập vận dụng

**Bài 1 — Nhận diện nút.** Một ứng dụng lấy nhiệt độ từ cảm biến mỗi giây, đổi °C sang °F, bỏ số đo ngoài ngưỡng, tính trung bình mỗi phút rồi lưu vào cơ sở dữ liệu. Hãy phân loại các nút, nêu toán tử cần dùng và xác định nút nào cần trạng thái. Gợi ý: source nhận cảm biến; map đổi đơn vị; filter loại giá trị; window + average giữ trạng thái; sink lưu kết quả.

**Bài 2 — Vẽ fan-out/fan-in.** Một source phát đơn hàng. Sau bước validate, pipeline cần (a) đếm số đơn hợp lệ, (b) tính tổng tiền và (c) ghi riêng đơn sai định dạng. Hãy vẽ đồ thị và đánh dấu nút chỉ có thể chạy sau khi hai kết quả (a), (b) đều có. Gợi ý: hai transform độc lập đi vào một nút kết hợp; nhánh lỗi dẫn đến sink khác.

**Bài 3 — Đưa lỗi vào thiết kế.** Sink ghi database có thể timeout sau khi giao dịch thực tế đã được commit. Nếu retry toàn bộ batch, kết quả nào có thể bị trùng? Đề xuất idempotency key, thao tác upsert/unique constraint phù hợp và thời điểm ack cho source.

**Bài 4 — Kiểm soát tải.** Source nhận 5.000 sự kiện/giây, sink xử lý tối đa 800 sự kiện/giây trong 30 giây. Nếu không giới hạn hoặc loại bỏ, backlog tăng thêm khoảng **126.000 sự kiện** (chênh lệch 4.200 × 30). Hãy đề xuất giải pháp giới hạn tải và mô tả điều gì xảy ra khi nguồn bên ngoài không thể tạm dừng.

### Tự kiểm tra thiết kế

Trước khi hiện thực một đồ thị mới, hãy tự trả lời: dữ liệu xuất phát từ đâu; schema và định danh là gì; mỗi transform thay đổi số lượng phần tử thế nào; node nào chờ node nào; node nào giữ state; khi đầu ra chậm thì dữ liệu tích ở đâu; dữ liệu sai và lỗi kỹ thuật đi theo đường nào; khi retry liệu sink có ghi trùng; khi nào toàn bộ công việc được coi là hoàn tất?

Nếu các câu trả lời đều rõ, việc chuyển thiết kế sang pipeline chạy bằng CompletableFuture, Reactive Streams hoặc một hệ xử lý phân tán sẽ dễ kiểm tra và vận hành hơn đáng kể.
