# Phân nhánh rồi tổng hợp kết quả

## 1. Vì sao cần phân nhánh rồi tổng hợp?

Trong **Dataflow Programming**, một tác vụ nhận dữ liệu từ các tác vụ trước và phát kết quả cho các tác vụ sau. Có những công việc có thể chia thành nhiều nhánh độc lập: cùng một yêu cầu báo giá cần đọc giá sản phẩm, kiểm tra tồn kho, đánh giá rủi ro và tính thời gian giao hàng. Ta muốn các nhánh xử lý đồng thời để giảm thời gian chờ, sau đó tổng hợp kết quả thành một quyết định duy nhất.

Mẫu này thường được gọi là **fan-out/fan-in**, **fork-join** hoặc **scatter-gather**:

- **Fan-out:** đưa một yêu cầu hoặc tập dữ liệu đến nhiều nhánh xử lý.
- **Branch processing:** mỗi nhánh thực hiện một phép tính hoặc truy vấn có hợp đồng đầu vào/đầu ra riêng.
- **Fan-in:** thu thập và kết hợp kết quả để tạo đầu ra chung.

Fan-out và fan-in là cấu trúc quan hệ dữ liệu của đồ thị. Chúng không tự bảo đảm các nhánh chạy song song, không tự quyết định cách xử lý khi một nhánh lỗi và cũng không tự giới hạn lượng công việc đang chờ. Những hành vi này cần được xác định bằng scheduler, executor, chính sách lỗi và backpressure.

Bài học thuộc chương **Kết hợp luồng** của module **DATAFLOW_PROGRAMMING**. Ta sẽ đi từ cấu trúc đồ thị đến các chiến lược tổng hợp, khóa tương quan, xử lý lỗi và triển khai bằng Java **CompletableFuture**. Các ví dụ dùng hệ thống báo giá đơn hàng để làm rõ những quyết định thực tế.

Sau bài này, bạn cần có thể:

1. Nhận biết khi nào nên broadcast, khi nào nên routing hoặc partition dữ liệu sang một nhánh.
2. Thiết kế điểm fan-in với điều kiện all-of, any-of, first-success, quorum hoặc partial result.
3. Ghép đúng kết quả của cùng một request dù các nhánh hoàn tất không theo thứ tự khởi chạy.
4. Xác định timeout, lỗi, hủy và hành vi khi một nhánh không trả kết quả.
5. Giới hạn concurrency, queue và kích thước kết quả tổng hợp.
6. Viết một pipeline Java có thể kiểm thử, quan sát và xử lý lỗi tường minh.

## 2. Mô hình fan-out/fan-in

Giả sử API nhận yêu cầu báo giá có cấu trúc:

```text
QuoteRequest(orderId, sku, quantity, destination)
```

Để trả báo giá, hệ thống cần bốn kết quả độc lập sau khi xác thực:

- Giá hiện tại của SKU.
- Số lượng hàng có thể cung cấp.
- Kết quả kiểm tra rủi ro của đơn.
- Thời gian giao hàng ước tính.

Đồ thị logic:

```mermaid
flowchart TD
    A[QuoteRequest] --> B[Validate request]
    B --> C[Fetch price]
    B --> D[Check inventory]
    B --> E[Assess risk]
    B --> F[Estimate delivery]
    C --> G[Aggregate results]
    D --> G
    E --> G
    F --> G
    G --> H[Quote decision]
```

Bốn nhánh chỉ cùng phụ thuộc vào yêu cầu đã xác thực. Chúng không cần chờ kết quả của nhau. Khi đủ kết quả theo chính sách đã chọn, nút tổng hợp tạo quyết định. Nếu yêu cầu không hợp lệ, các nhánh phía sau không được khởi chạy.

### 2.1. Fan-out tạo ra các quan hệ phụ thuộc nào?

Một nút đầu vào có thể tạo ra nhiều cạnh đi ra:

```text
                  ┌──> Branch A
Input ── Validate ├──> Branch B
                  ├──> Branch C
                  └──> Branch D
```

Điều đó có thể biểu thị nhiều kiểu hành vi:

- Cùng một record được gửi đến **tất cả nhánh** để mỗi nhánh thực hiện một phép tính riêng.
- Record được **định tuyến tới một nhánh phù hợp** dựa trên loại dữ liệu hoặc điều kiện.
- Một batch được **chia thành các partition** để nhiều worker xử lý những phần khác nhau.
- Một yêu cầu được nhân thành các truy vấn độc lập, rồi kết quả được thu thập ở điểm fan-in.

Các kiểu này không thể thay thế cho nhau. Nếu cùng một giao dịch cần cả kiểm tra tồn kho và kiểm tra rủi ro, routing chỉ chọn một nhánh là sai. Ngược lại, nếu mỗi record chỉ thuộc một loại xử lý, broadcast toàn bộ sang mọi nhánh có thể gây công việc dư thừa hoặc side effect lặp.

### 2.2. Fan-in là một phép toán có hợp đồng

Kết quả của mỗi nhánh phải có cách nhận diện và kiểu dữ liệu đủ rõ để nút tổng hợp hiểu nó thuộc yêu cầu nào:

```text
BranchResult(
    requestId,
    branchName,
    outcome,
    value,
    error,
    completedAt
)
```

Một fan-in cần trả lời:

- Cần kết quả của **tất cả** nhánh hay chỉ một số nhánh?
- Một nhánh thất bại có làm toàn yêu cầu thất bại không?
- Có thể trả kết quả một phần không?
- Khi nào kết quả được coi là hết hạn?
- Kết quả đến muộn sau khi quyết định đã phát sẽ được bỏ, ghi nhận hay tạo phiên bản mới?
- Có cần giữ thứ tự nhánh trong kết quả hay chỉ cần tập kết quả theo tên?

Nếu không có hợp đồng, chương trình dễ ghép nhầm kết quả, chờ vô hạn hoặc đưa ra quyết định dựa trên dữ liệu thiếu.

## 3. Phân biệt broadcast, routing và partitioning

| Chiến lược | Cách hoạt động | Ví dụ | Câu hỏi cần giải quyết |
|---|---|---|---|
| Broadcast / multicast | Gửi cùng input đến nhiều nhánh | Giá, kho và rủi ro cùng đọc một đơn hàng | Nhánh nào có quyền thực hiện side effect? |
| Routing | Chọn nhánh dựa trên điều kiện | Đơn nội địa đi nhánh vận chuyển nội địa | Nếu không khớp nhánh nào thì sao? |
| Partitioning / sharding | Chia tập record thành các nhóm xử lý | Chia đơn theo **orderId** cho worker | Cùng khóa có giữ đúng thứ tự không? |
| Replication | Tạo bản sao phục vụ độ sẵn sàng hoặc nhiều consumer | Gửi event tới audit và analytics | Duplicate có được xử lý an toàn? |
| Speculative fan-out | Gửi nhiều yêu cầu tương đương, chọn kết quả phù hợp | Gọi hai replica, lấy phản hồi hợp lệ đầu tiên | Hủy request còn lại và xử lý side effect thế nào? |

### 3.1. Broadcast cùng dữ liệu không đồng nghĩa chia sẻ an toàn

Nếu nhiều nhánh nhận cùng một object mutable, một nhánh sửa object có thể ảnh hưởng nhánh khác. Ví dụ:

```java
Map<String, Object> payload = new HashMap<>();
// Branch A và Branch B cùng giữ tham chiếu payload.
```

Nếu Branch A thêm trường **riskScore** còn Branch B đồng thời đọc hoặc sửa **customerTier**, hành vi có thể phụ thuộc thứ tự thread và không còn xác định.

Các cách thiết kế an toàn hơn:

- Dùng record/value object bất biến.
- Mỗi nhánh nhận một DTO chỉ chứa dữ liệu cần thiết.
- Sao chép dữ liệu mutable ở ranh giới nhánh khi cần.
- Không cho nhánh đọc dữ liệu nhạy cảm hoặc thực hiện side effect ngoài quyền của nó.

Broadcast cũng làm tăng tổng công việc. Một request đi vào bốn nhánh tạo ít nhất bốn đơn vị công việc; nếu mỗi nhánh lại fan-out thêm, số task có thể tăng theo cấp số nhân nếu không giới hạn.

### 3.2. Routing và partitioning phải dùng khóa có ý nghĩa

Routing trả lời **record thuộc đường xử lý nào**; partitioning trả lời **record được phân phối tới worker/partition nào**. Có thể dùng region, eventType, tenantId hoặc accountId, nhưng cần đảm bảo:

- Giá trị khóa được chuẩn hóa thống nhất.
- Tập nhãn định tuyến được kiểm tra ở ingress.
- Không dùng dữ liệu không đáng tin để vượt qua kiểm soát truy cập.
- Khóa nóng không làm một worker quá tải.
- Thay đổi partition count có chiến lược chuyển giao state.

Nếu cần tổng hợp kết quả cho một request, requestId hoặc correlationId thường thích hợp để tương quan kết quả; nó không nhất thiết là khóa phân vùng tốt.

## 4. Các mẫu fan-in thường gặp

Fan-in không chỉ có một cách chờ. Chính sách tổng hợp phải khớp với ý nghĩa nghiệp vụ.

### 4.1. All-of: chờ mọi nhánh bắt buộc

All-of chỉ tạo quyết định khi mọi nhánh bắt buộc đã hoàn tất. Ví dụ báo giá cần giá, tồn kho và thời gian giao hàng đều hợp lệ.

```mermaid
flowchart LR
    A[Price] --> J{All required?}
    B[Stock] --> J
    C[Delivery] --> J
    J -->|Yes| O[Build quote]
    J -->|One failed| E[Failure policy]
```

Ưu điểm: kết quả đầy đủ và dễ diễn giải. Nhược điểm: độ trễ phụ thuộc nhánh chậm nhất; một nhánh treo có thể giữ cả yêu cầu tới khi timeout. Cần deadline chung và timeout từng dependency.

Trong Java, **CompletableFuture.allOf(...)** hoàn tất khi các future thành phần hoàn tất; nếu có future lỗi, future tổng hợp hoàn tất ngoại lệ. Nó không trả danh sách giá trị; sau khi barrier hoàn tất, cần đọc các future thành phần hoặc kết hợp kết quả theo cách khác.

### 4.2. Any-of: chấp nhận một kết quả đầu tiên

Any-of có thể dùng khi các nhánh là những nguồn thay thế, chẳng hạn truy vấn hai replica tương đương. Nhưng "đầu tiên hoàn tất" và "đầu tiên thành công" là hai chính sách khác nhau.

**CompletableFuture.anyOf(a, b, c)** hoàn tất theo **future đầu tiên hoàn tất**, dù nó thành công hay ngoại lệ. Nếu nhánh đầu tiên lỗi, anyOf không tự đợi nhánh tiếp theo thành công. Muốn first-success cần một cơ chế cạnh tranh riêng, thu nhận thành công đầu tiên, đếm số nhánh còn lại và chỉ thất bại khi không còn ứng viên.

### 4.3. First-success: lấy kết quả hợp lệ đầu tiên

Dùng khi nhiều replica có thể trả cùng loại kết quả và chỉ cần một câu trả lời thành công. Cần xác định:

- Kết quả nào được coi là thành công (không chỉ là HTTP 200; còn phải kiểm tra schema, version, chữ ký hoặc business rule).
- Có chờ nhánh khác nếu kết quả đầu tiên không hợp lệ không?
- Khi đã chọn một nhánh, các nhánh còn lại có được yêu cầu hủy không?
- Nếu hai kết quả hợp lệ nhưng khác nhau, có phát hiện sai lệch không?

First-success không phù hợp với các nhánh mang thông tin bổ sung độc lập như giá và tồn kho; chúng không phải bản sao thay thế.

### 4.4. Quorum: đủ một số phiếu hợp lệ

Quorum dùng khi nhiều nhánh/replica cùng đánh giá một nội dung và hệ thống cần tối thiểu q kết quả hợp lệ trên n nhánh. Ví dụ một hệ thống kiểm tra rủi ro có thể yêu cầu ít nhất 2 trong 3 bộ đánh giá đồng thuận.

Cần xác định quy tắc đồng thuận, xử lý kết quả mâu thuẫn, nhánh lỗi và thời hạn. Đạt quorum không tự đảm bảo đúng nếu các replica cùng dùng dữ liệu lỗi hoặc cùng phụ thuộc một nguồn lỗi.

### 4.5. Partial result: trả kết quả một phần

Một API dashboard có thể trả giá và tồn kho dù dịch vụ giao hàng đang chậm. Kết quả phải biểu diễn trạng thái từng nhánh:

| Nhánh | Trạng thái | Giá trị | Ý nghĩa |
|---|---|---|---|
| Price | SUCCESS | 120.000 | Có thể hiển thị giá |
| Stock | SUCCESS | 5 | Có thể hiển thị tồn kho |
| Delivery | TIMEOUT | — | Chưa có thời gian giao |
| Risk | SUCCESS | LOW | Đánh giá rủi ro hoàn tất |

Không nên thay timeout bằng giá trị mặc định mà không đánh dấu. Partial result phải có completeness, thời điểm kết quả và trạng thái nhánh để client biết quyết định có thể dùng cho thao tác nào.

### 4.6. Merge, zip và aggregate không giống nhau

| Phép ghép | Cách kết hợp | Khi nào phù hợp |
|---|---|---|
| Merge | Đưa phần tử từ nhiều nguồn vào một luồng chung | Gộp log từ nhiều nguồn |
| Zip | Ghép phần tử theo vị trí hoặc quy tắc tương ứng | Ghép hai luồng cùng nhịp/số thứ tự |
| Join by key | Ghép phần tử cùng khóa | Ghép giá và tồn kho theo order/SKU |
| All-of barrier | Đợi một tập tác vụ hữu hạn hoàn tất | Tổng hợp nhiều Future cho một request |
| Aggregate | Tính thống kê/tổng hợp từ tập kết quả | Tổng số, điểm trung bình, kết quả nhóm |
| Combine-latest | Kết hợp giá trị mới nhất của mỗi nguồn sau khi đủ giá trị ban đầu | Dashboard phản ánh trạng thái gần nhất |

**Không dùng zip chỉ vì hai luồng đều có cùng số lượng phần tử.** Nếu dữ liệu đến lệch thứ tự hoặc một luồng thiếu record, ghép theo vị trí có thể tạo kết quả sai. Khi record có khóa nghiệp vụ, join theo khóa thường an toàn hơn.

## 5. Tương quan kết quả của nhiều nhánh

Các nhánh có thể hoàn tất theo thứ tự bất kỳ. Nếu request A khởi chạy trước request B nhưng kết quả của B về trước, fan-in phải vẫn ghép đúng kết quả.

Ví dụ:

```text
Request A -> Price(A) ----------- 80 ms
          -> Stock(A) ------------------ 140 ms

Request B -> Price(B) -- 20 ms
          -> Stock(B) ------ 50 ms
```

Nếu chỉ ghép "kết quả giá thứ nhất" với "kết quả kho thứ nhất", hệ thống có thể nhầm request khi concurrency tăng. Hãy mang theo khóa tương quan trong mọi nhánh:

```java
record BranchResult<T>(
    String requestId,
    String branchName,
    T value
) {}
```

Điểm fan-in kiểm tra:

- requestId của các kết quả giống request đang tổng hợp.
- branchName là nhánh được mong đợi, không bị trùng ngoài ý muốn.
- Kết quả có schema/version hợp lệ.
- Kết quả chưa hết hạn theo deadline.
- Kết quả có nguồn đáng tin và được phép dùng cho quyết định.

### 5.1. Correlation ID khác business key

correlationId gắn với một lần xử lý hoặc trace của workflow; businessKey định danh thực thể nghiệp vụ. Một đơn hàng có thể được xử lý lại trong nhiều request khác nhau, nên correlation ID có thể khác nhưng business key giống nhau.

Cũng không nên dùng traceId làm idempotency key mặc định: retry cùng thao tác logic có thể tạo trace/span mới. Nếu cần chống side effect lặp, chọn idempotency key ổn định theo thao tác nghiệp vụ và version thích hợp.

### 5.2. Tránh kết quả đến muộn ghi đè quyết định mới

Giả sử dashboard đã nhận kết quả giao hàng cho phiên bản request v2, sau đó kết quả v1 đến muộn. Nếu chỉ cập nhật theo thứ tự callback, giao diện có thể hiển thị dữ liệu cũ. Hãy mang theo requestVersion, sequence hoặc deadline và chỉ chấp nhận kết quả thuộc phiên bản đang hoạt động.

Với event-time stream, timestamp đến không đảm bảo thứ tự nghiệp vụ; cần sequence/version theo khóa hoặc chính sách late event. Không dùng completedAt để thay thế version nghiệp vụ.

## 6. Thiết kế điểm tổng hợp

Một nút aggregate nên có ba phần:

1. **Input contract:** danh sách nhánh mong đợi, kiểu kết quả, correlation key, version và deadline.
2. **Completion policy:** all-of, first-success, quorum hoặc partial result; điều kiện terminal rõ ràng.
3. **Output contract:** kết quả chung, trạng thái từng nhánh, thời điểm tổng hợp, lý do thiếu và lineage tới các input.

Ví dụ output quyết định báo giá:

```json
{
  "requestId": "req-42",
  "requestVersion": 3,
  "status": "REVIEW",
  "branches": {
    "price": {"status": "SUCCESS", "value": 120000},
    "stock": {"status": "SUCCESS", "value": 5},
    "risk": {"status": "TIMEOUT"},
    "delivery": {"status": "SUCCESS", "value": "2 days"}
  },
  "completedAt": "2026-12-06T08:15:03Z",
  "missingRequired": ["risk"]
}
```

Đây là envelope minh họa. Nếu giá trị nhánh chứa dữ liệu nhạy cảm, output API cần lọc trường theo quyền truy cập. Nếu một nhánh optional timeout, status có thể vẫn là PARTIAL; nếu nhánh bắt buộc timeout, nghiệp vụ có thể chuyển REVIEW hoặc FAILED.

### 6.1. Định nghĩa nhánh bắt buộc và tùy chọn

| Nhánh | Bắt buộc? | Lỗi/timeout | Ví dụ chính sách |
|---|---|---|---|
| Price | Có | Không có giá thì không thể chốt báo giá | FAILED |
| Stock | Có | Không biết tồn kho thì không xác nhận số lượng | REVIEW |
| Risk | Có với đơn giá trị cao | Không đánh giá được thì cần người duyệt | REVIEW |
| Delivery estimate | Tùy loại sản phẩm | Có thể trả báo giá chưa có lịch giao | PARTIAL |
| Recommendation | Không | Bỏ qua khi dịch vụ gợi ý lỗi | SUCCESS_WITH_WARNINGS |

Đừng để tên optional che giấu phụ thuộc nghiệp vụ. Nếu nhánh tùy chọn thực tế quyết định có được phép bán hay không, nó phải được coi là bắt buộc cho quyết định đó.

## 7. Thứ tự và tính xác định của phép tổng hợp

Một hàm tổng hợp có thể nhận kết quả dưới dạng danh sách. Cần xác định thứ tự trong danh sách có ý nghĩa không:

- Nếu tổng hợp là phép cộng số nguyên trong miền không tràn, thứ tự có thể không ảnh hưởng kết quả.
- Nếu tổng hợp chọn kết quả đầu tiên, nối chuỗi hoặc ghi audit theo thứ tự, thứ tự đầu vào ảnh hưởng kết quả.
- Với số thực dấu phẩy động, phép cộng có thể khác do sai số làm tròn khi thứ tự thay đổi.
- Nếu kết quả chứa nhiều trạng thái, nên lưu theo branchName thay vì dựa vào vị trí trong mảng.

**Không dùng thứ tự hoàn tất của thread làm thứ tự nghiệp vụ.** Nếu cần output ổn định, có thể sắp xếp theo một danh sách branch cố định hoặc sequence nghiệp vụ trước khi tổng hợp.

### 7.1. Tổng hợp phải xác định hành vi với nhánh lỗi

Giả sử price thành công, stock lỗi, risk thành công. Có một số lựa chọn:

- **Fail-fast:** khi một nhánh bắt buộc lỗi, yêu cầu có thể kết thúc sớm và yêu cầu hủy các nhánh còn lại.
- **Wait-all then decide:** thu thập mọi trạng thái rồi quyết định; hữu ích khi cần chẩn đoán đầy đủ.
- **Partial result:** phát kết quả với trạng thái nhánh, không giả vờ đầy đủ.
- **Fallback:** gọi nguồn thay thế hoặc dùng dữ liệu cache nếu nghiệp vụ cho phép và ghi rõ nguồn.
- **Retry:** chỉ thử lại lỗi có khả năng tạm thời, trong deadline và giới hạn số lần.

Chọn một chính sách làm mặc định cho mỗi loại request; tránh để mỗi nhánh tự ý biến lỗi thành một giá trị có vẻ hợp lệ.

## 8. Ví dụ Java 17: fan-out và all-of aggregation

Ví dụ sau dùng CompletableFuture và JDK chuẩn. Một request được phân nhánh thành ba tác vụ độc lập: lấy giá, kiểm tra tồn kho và đánh giá rủi ro. Mỗi nhánh có timeout và được chuyển thành BranchResult, để nút tổng hợp nhận đủ trạng thái thành công hoặc lỗi thay vì bị mất thông tin do exceptional completion.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class FanOutFanInDemo {
    record Request(String requestId, String sku, int quantity) {}

    record BranchResult<T>(
        String branch,
        T value,
        Throwable error
    ) {
        boolean succeeded() {
            return error == null;
        }
    }

    record Decision(
        String requestId,
        String status,
        long total,
        List<String> details
    ) {}

    static Throwable rootCause(Throwable error) {
        while ((error instanceof CompletionException)
                && error.getCause() != null) {
            error = error.getCause();
        }
        return error;
    }

    static <T> CompletableFuture<BranchResult<T>> capture(
        String branch,
        CompletableFuture<T> stage
    ) {
        return stage.handle((value, error) ->
            new BranchResult<>(branch, value,
                error == null ? null : rootCause(error)));
    }

    static long fetchPrice(String sku) {
        return 120_000L;
    }

    static boolean checkStock(String sku, int quantity) {
        return quantity <= 5;
    }

    static String assessRisk(String requestId) {
        return "LOW";
    }

    static Decision aggregate(
        Request request,
        BranchResult<Long> price,
        BranchResult<Boolean> stock,
        BranchResult<String> risk
    ) {
        List<String> details = new ArrayList<>();

        if (!price.succeeded()) {
            details.add("price: " + price.error().getClass().getSimpleName());
        }
        if (!stock.succeeded()) {
            details.add("stock: " + stock.error().getClass().getSimpleName());
        }
        if (!risk.succeeded()) {
            details.add("risk: " + risk.error().getClass().getSimpleName());
        }

        // Một nhánh bắt buộc không thành công -> không chốt báo giá.
        if (!price.succeeded() || !stock.succeeded() || !risk.succeeded()) {
            return new Decision(request.requestId(), "REVIEW", 0, details);
        }

        if (!stock.value()) {
            details.add("insufficient stock");
            return new Decision(request.requestId(), "REJECTED", 0, details);
        }

        if (!"LOW".equals(risk.value())) {
            details.add("risk requires manual review");
            return new Decision(request.requestId(), "REVIEW", 0, details);
        }

        long total = Math.multiplyExact(price.value(), request.quantity());
        return new Decision(request.requestId(), "APPROVED", total, details);
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(3);

        try {
            Request request = new Request("req-42", "SKU-7", 2);

            // Fan-out: ba nhánh độc lập được khởi chạy.
            CompletableFuture<Long> priceStage =
                CompletableFuture.supplyAsync(
                    () -> fetchPrice(request.sku()), pool)
                    .orTimeout(2, TimeUnit.SECONDS);

            CompletableFuture<Boolean> stockStage =
                CompletableFuture.supplyAsync(
                    () -> checkStock(request.sku(), request.quantity()), pool)
                    .orTimeout(2, TimeUnit.SECONDS);

            CompletableFuture<String> riskStage =
                CompletableFuture.supplyAsync(
                    () -> assessRisk(request.requestId()), pool)
                    .orTimeout(2, TimeUnit.SECONDS);

            // Chuyển lỗi của từng nhánh thành dữ liệu có cấu trúc.
            CompletableFuture<BranchResult<Long>> price =
                capture("price", priceStage);
            CompletableFuture<BranchResult<Boolean>> stock =
                capture("stock", stockStage);
            CompletableFuture<BranchResult<String>> risk =
                capture("risk", riskStage);

            // All-of barrier: đợi mọi BranchResult hoàn tất.
            CompletableFuture<Void> barrier =
                CompletableFuture.allOf(price, stock, risk);

            CompletableFuture<Decision> decision = barrier.thenApply(
                ignored -> aggregate(
                    request, price.join(), stock.join(), risk.join()));

            System.out.println(decision.join());
            // Decision[requestId=req-42, status=APPROVED,
            //          total=240000, details=[]]
        } finally {
            pool.shutdown();
        }
    }
}
```

Lưu thành **FanOutFanInDemo.java**, biên dịch bằng **javac FanOutFanInDemo.java** và chạy **java FanOutFanInDemo** trên Java 17 trở lên.

### 8.1. Đọc chương trình theo đồ thị

- **supplyAsync** tạo ba nhánh độc lập trên executor. Việc gọi ba hàm liên tiếp không có nghĩa nhánh thứ hai phải chờ nhánh thứ nhất hoàn tất.
- **orTimeout** làm future tương ứng hoàn tất ngoại lệ nếu hết thời gian; nó không đảm bảo dừng lời gọi I/O bên dưới.
- **capture** dùng **handle** để biểu diễn cả thành công và lỗi thành một BranchResult. Nhờ đó, ba future kết quả có thể hoàn tất bình thường dù một nhánh nghiệp vụ lỗi.
- **allOf** là barrier đợi các BranchResult. Sau khi barrier hoàn tất, **join()** trên từng future đã được capture không cần chờ thêm.
- **aggregate** áp dụng chính sách: lỗi nhánh bắt buộc dẫn tới REVIEW; tồn kho không đủ dẫn tới REJECTED; chỉ khi mọi nhánh hợp lệ mới tạo APPROVED.

Ví dụ này chọn **wait-all then decide**, nên thời gian tổng hợp phụ thuộc nhánh hoàn tất chậm nhất hoặc timeout. Nếu muốn fail-fast, phải bổ sung cơ chế phát tín hiệu quyết định sớm và quản lý các nhánh còn lại.

### 8.2. Thử các tình huống lỗi

Có thể thay hàm **assessRisk** bằng:

```java
static String assessRisk(String requestId) {
    throw new IllegalStateException("Risk provider unavailable");
}
```

Kết quả tổng hợp sẽ là REVIEW và details ghi nhận lỗi nhánh risk. Các nhánh giá và kho vẫn có thể hoàn tất bình thường.

Thử đổi **checkStock** trả false: quyết định REJECTED. Thử cho **fetchPrice** chậm quá 2 giây: nhánh giá nhận timeout và kết quả tổng hợp là REVIEW.

**Giới hạn quan trọng:** **CompletableFuture.cancel()** hoặc **orTimeout()** không tự ngắt công việc **supplyAsync** đang chạy; muốn dừng HTTP/database request cần dùng timeout và cancellation của client tương ứng. **pool.shutdown()** ngăn nhận task mới và cho các task đã submit hoàn tất; nếu cần shutdown có deadline và xử lý cưỡng bức, cần quy trình quản lý executor riêng.

## 9. Kết hợp với các mẫu CompletableFuture khác

| API | Quan hệ | Dùng khi |
|---|---|---|
| thenCombine(other, fn) | Ghép hai kết quả thành một | Có đúng hai nhánh cần kết hợp |
| thenAcceptBoth(other, action) | Ghép hai kết quả nhưng không tạo giá trị mới | Cần side effect quan sát hai kết quả |
| thenCompose(fn) | Nối một tác vụ bất đồng bộ tiếp theo | Kết quả nhánh trước quyết định nhánh sau |
| allOf(futures...) | Barrier đợi mọi future hoàn tất | Có nhiều nhánh hữu hạn |
| anyOf(futures...) | Future đầu tiên hoàn tất | Cần kết quả hoàn tất đầu tiên, chấp nhận cả lỗi nếu nó đến trước |
| handle(fn) | Chuyển cả success/error thành kết quả | Thu thập trạng thái nhánh |
| exceptionally(fn) | Phục hồi khi exceptional completion | Fallback được nghiệp vụ cho phép |

### 9.1. Ghép hai nhánh bằng thenCombine

```java
CompletableFuture<Long> price = fetchPriceAsync();
CompletableFuture<Integer> stock = fetchStockAsync();

CompletableFuture<QuoteInput> combined =
    price.thenCombine(stock, QuoteInput::new);
```

**thenCombine** phù hợp cho fan-in hai đầu vào. Nếu một future lỗi, hàm kết hợp không được gọi để tạo QuoteInput thành công. Cần xác định ai quan sát lỗi và liệu nhánh còn lại có được hủy hay không.

### 9.2. allOf không tự trả collection kết quả

**CompletableFuture.allOf(a, b, c)** có kiểu **CompletableFuture<Void>**. Nó là barrier, không phải một List<Object>. Có thể giữ các future thành phần và đọc kết quả sau barrier; hoặc chuyển mỗi future thành một kiểu kết quả chung trước khi đợi.

Đặc biệt, allOf không tự chuyển lỗi thành partial result. Nếu cần trạng thái từng nhánh, hãy capture lỗi như ví dụ trước hoặc dùng kiểu Result<T> rõ ràng.

### 9.3. anyOf không đồng nghĩa first-success

Giả sử có ba replica:

```text
Replica A -> lỗi sau 10 ms
Replica B -> thành công sau 30 ms
Replica C -> thành công sau 50 ms
```

**anyOf(A, B, C)** có thể hoàn tất với lỗi A vì A là future hoàn tất đầu tiên. Nếu yêu cầu là **thành công đầu tiên**, cần một coordinator:

- Nhận các kết quả thành công hợp lệ và hoàn tất promise kết quả khi có thành công đầu tiên.
- Đếm lỗi/hoàn tất không thành công.
- Chỉ hoàn tất lỗi khi không còn nhánh nào có thể thành công.
- Có deadline toàn cục và chính sách hủy các nhánh thua cuộc.
- Xử lý race khi nhiều nhánh thành công gần như cùng lúc.

Không nên triển khai first-success bằng cách bắt lỗi thành một giá trị null rồi dùng anyOf; một nhánh lỗi đầu tiên có thể vẫn thắng cuộc đua.

## 10. Tổng hợp kết quả một phần và chính sách nghiệp vụ

Không phải nhánh nào cũng bắt buộc cho mọi loại yêu cầu. Một endpoint hiển thị thông tin có thể trả kết quả một phần, trong khi thao tác xác nhận đơn hàng phải chờ tất cả dependency quan trọng.

Hãy tách ba khái niệm:

- **Branch outcome:** SUCCESS, FAILED, TIMED_OUT, CANCELLED, SKIPPED.
- **Aggregation status:** COMPLETE, PARTIAL, REVIEW, FAILED.
- **Business decision:** APPROVED, REJECTED, PENDING_REVIEW.

Một nhánh optional bị timeout có thể tạo PARTIAL nhưng quyết định nghiệp vụ vẫn APPROVED nếu policy cho phép. Ngược lại, mọi nhánh đều thành công về mặt kỹ thuật nhưng kết quả tồn kho bằng 0 có thể dẫn tới REJECTED.

Không gộp lỗi kỹ thuật với quyết định nghiệp vụ thành một boolean duy nhất.

### 10.1. Bảng quyết định mẫu

| Price | Stock | Risk | Delivery | Aggregation | Quyết định ví dụ |
|---|---|---|---|---|---|
| Success | Success | Low | Success | COMPLETE | APPROVED |
| Success | Out of stock | Low | Success | COMPLETE | REJECTED |
| Success | Success | High | Success | COMPLETE | REVIEW |
| Success | Success | Timeout | Success | PARTIAL | REVIEW |
| Success | Success | Low | Timeout | PARTIAL | APPROVED_WITHOUT_DELIVERY |
| Timeout | Success | Low | Success | PARTIAL | REVIEW |
| Error | Error | Error | Error | FAILED | FAILED |

Đây là chính sách ví dụ; quy tắc thật phải do nghiệp vụ định nghĩa. Đặc biệt, Timeout không đồng nghĩa High risk, và Error không đồng nghĩa Out of stock.

## 11. Backpressure và giới hạn fan-out

Fan-out có thể khuếch đại tải. Nếu mỗi request tạo B nhánh và hệ thống nhận R request/giây, số task phát sinh xấp xỉ R × B task/giây, chưa tính retry hoặc fan-out lồng nhau.

Ví dụ 500 request/giây, mỗi request tạo 4 nhánh, tạo khoảng 2.000 task/giây. Nếu một dependency chỉ xử lý được 300 request/giây, queue ở nhánh đó có thể tăng không giới hạn nếu không có giới hạn in-flight và chính sách quá tải.

Các biện pháp:

- **Bounded concurrency:** giới hạn số lời gọi đồng thời tới từng dependency.
- **Bounded queue:** giới hạn số task đang chờ; khi đầy phải block/điều tiết, từ chối hoặc đưa vào hàng đợi bền vững theo hợp đồng.
- **Bulkhead:** tách executor/pool theo dependency để một nhánh chậm không chiếm hết worker của nhánh khác.
- **Timeout và deadline:** không giữ tài nguyên cho request đã hết hạn.
- **Batching:** gộp nhiều record nếu dependency hỗ trợ và latency cho phép.
- **Circuit breaker:** tạm ngừng gọi dependency đang lỗi để tránh khuếch đại sự cố.
- **Load shedding:** từ chối sớm công việc không thể xử lý trong ngân sách tài nguyên.

### 11.1. Giới hạn fan-out lồng nhau

Nếu một request tạo 4 nhánh, mỗi nhánh tạo 5 nhánh con, có thể tạo tới 20 tác vụ con cho một request. Nếu có thêm tầng nữa, lượng task tăng rất nhanh. Hãy đặt giới hạn tổng số in-flight theo request và toàn hệ thống, không chỉ giới hạn riêng từng executor.

Một semaphore toàn cục có thể giới hạn số lời gọi dependency; một semaphore theo request có thể ngăn một request chiếm toàn bộ capacity. Cần chọn công bằng theo tenant/priority nếu workload nhiều nhóm người dùng.

### 11.2. Backpressure trong stream fan-out

Trong Reactive Streams, subscriber dùng request(n) để thể hiện demand. Nhưng khi một nguồn được broadcast sang nhiều subscriber có tốc độ khác nhau, hệ thống phải quyết định:

- Chờ subscriber chậm nhất (có thể giảm throughput toàn luồng).
- Buffer riêng cho từng subscriber với giới hạn.
- Drop/sample cho nhánh được phép mất dữ liệu.
- Tách nhánh nhanh/chậm bằng queue hoặc broker.
- Hủy subscriber không còn khả năng xử lý nếu policy cho phép.

Không có một lựa chọn đúng cho mọi pipeline. Audit hoặc ledger thường không được drop; nhánh dashboard có thể chấp nhận latest-value hoặc sampling. Nếu một subscriber hủy, không mặc định dừng nguồn dùng chung khi các nhánh khác vẫn cần dữ liệu.

## 12. Thời hạn, lỗi, retry và hủy ở fan-in

Một fan-in cần phân biệt lỗi của từng nhánh với trạng thái của cả request.

| Sự kiện | Xử lý ở nhánh | Hành vi ở fan-in |
|---|---|---|
| Nhánh thành công | Lưu kết quả theo correlation key | Đếm là hoàn tất |
| Nhánh lỗi tạm thời | Retry có giới hạn/backoff | Chờ trong deadline |
| Nhánh lỗi vĩnh viễn | Ghi nguyên nhân | Fail, review hoặc partial theo policy |
| Nhánh timeout | Đánh dấu TIMED_OUT | Quyết định dựa trên required/optional |
| Request bị hủy | Gửi cancel tới các nhánh còn hoạt động | Ngừng chờ theo hợp đồng, cleanup |
| Kết quả đến muộn | Kiểm tra request version/deadline | Bỏ, audit hoặc xử lý như bản cập nhật mới |

### 12.1. Retry ở cấp nhánh hay toàn request?

Retry cả request có thể khởi chạy lại những nhánh đã thành công và tạo side effect trùng. Nếu các nhánh chỉ đọc dữ liệu, việc chạy lại có thể chấp nhận được nhưng vẫn tăng tải và có thể đọc snapshot mới khác nhau. Nếu nhánh ghi dữ liệu hoặc gửi thông báo, phải dùng idempotency key và ranh giới commit.

Ưu tiên retry **đúng nhánh lỗi** nếu hợp đồng dữ liệu và thời hạn cho phép. Tuy nhiên, nếu kết quả giữa các nhánh phải thuộc cùng snapshot/version, retry riêng một nhánh có thể tạo bộ kết quả không nhất quán; khi đó cần snapshot token hoặc khởi chạy lại cả nhóm theo cùng version.

### 12.2. Hủy nhánh còn lại khi đã đủ kết quả

Với first-success hoặc quorum, khi đã đạt điều kiện, có thể yêu cầu hủy các nhánh không còn cần. Nhưng cancellation là best-effort trong nhiều API; nhánh có thể đã thực hiện side effect hoặc đang ở đoạn không thể dừng. Các nhánh đọc thường dễ hủy hơn nhánh ghi. Hãy thiết kế nhánh fan-out chủ yếu là phép đọc/tính toán thuần khi có ý định bỏ các nhánh thua cuộc.

## 13. Observability cho đồ thị phân nhánh

Một log chỉ ghi “request failed” không đủ để xác định nhánh nào chậm hoặc lỗi. Mỗi branch nên mang:

- requestId/correlationId.
- branchName và branchAttempt.
- Thời điểm bắt đầu, kết thúc và timeout.
- Kết quả thành công/lỗi/cancel/skip.
- Dependency hoặc worker xử lý.
- Version dữ liệu và quy tắc nếu ảnh hưởng quyết định.

Các metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| fanout_requests_total | Số request được phân nhánh |
| fanout_branches_started_total{branch} | Số nhánh được khởi chạy |
| fanout_branch_duration_seconds{branch} | Độ trễ từng nhánh |
| fanout_branch_failures_total{branch,reason} | Lỗi theo nhánh và nhóm nguyên nhân |
| fanout_inflight{branch} | Số task đang chạy |
| fanin_wait_seconds | Thời gian chờ điểm tổng hợp |
| fanin_partial_total | Số kết quả một phần |
| fanin_timeout_total | Số request hết deadline khi chờ nhánh |
| fanin_late_results_total{branch} | Kết quả đến sau khi quyết định đã phát |

Không đưa requestId, orderId hoặc traceId làm metric label có cardinality cao. Dùng log/tracing có kiểm soát để truy vết một request cụ thể; metrics dùng nhãn hữu hạn như tên nhánh, trạng thái và nhóm lỗi.

Một chỉ số hữu ích là **độ trễ fan-in so với nhánh chậm nhất**. Nếu tổng hợp mất nhiều hơn đáng kể so với nhánh cuối cùng hoàn tất, có thể có queue, lock, serialization hoặc scheduler bottleneck ở điểm hợp.

## 14. Kiểm thử fan-out/fan-in

| Kịch bản | Cách tạo | Điều cần chứng minh |
|---|---|---|
| Nhánh độc lập | Cho các nhánh chạy với delay khác nhau | Không có phụ thuộc tuần tự vô ý |
| Hoàn tất đảo thứ tự | Nhánh C về trước A, B | Kết quả ghép đúng branch/request |
| Một nhánh lỗi | Một future ném exception | Policy lỗi được thực hiện đúng |
| Một nhánh timeout | Nhánh không hoàn tất trong deadline | Request không chờ vô hạn |
| Partial result | Nhánh optional timeout | Output đánh dấu thiếu dữ liệu |
| First-success | Replica A lỗi, B thành công | Không để lỗi đầu tiên thắng cuộc đua |
| Quorum | Một số nhánh lỗi hoặc bất đồng | Đạt/không đạt quorum đúng quy tắc |
| Kết quả cũ đến muộn | Request version mới đã hoàn tất | Không ghi đè kết quả mới bằng kết quả cũ |
| Duplicate branch result | Một branch gửi hai kết quả cùng ID | Không tổng hợp hai lần ngoài ý muốn |
| Fan-out quá lớn | Nhiều request đồng thời | In-flight và queue không vượt giới hạn |
| Cancel | Người gọi hủy request | Nhánh còn hoạt động được xử lý theo policy |
| Shutdown | Executor/publisher đóng khi còn task | Kết quả pending được drain hoặc báo rõ |

### 14.1. Kiểm tra tính xác định

Với cùng request, cùng snapshot đầu vào và cùng kết quả nhánh, kết quả aggregate nên ổn định bất kể thứ tự callback. Có thể test bằng cách thay đổi delay của từng nhánh qua nhiều lần chạy. Nếu output thay đổi theo thứ tự hoàn tất, có thể hàm aggregate đang phụ thuộc thứ tự arrival ngoài ý muốn.

## 15. Các lỗi thiết kế thường gặp

**Dùng allOf rồi nghĩ đã có list kết quả.** allOf trả Void; cần giữ future thành phần hoặc gom thành kiểu kết quả chung.

**Dùng anyOf để lấy thành công đầu tiên.** anyOf lấy lần hoàn tất đầu tiên, có thể là lỗi. First-success cần coordinator riêng.

**Ghép kết quả theo thứ tự hoàn tất.** Thứ tự callback không phải thứ tự request hoặc thứ tự nghiệp vụ. Mang correlation key và branch identity.

**Broadcast cùng mutable object.** Nhánh có thể sửa dữ liệu làm nhánh khác đọc trạng thái bất ngờ. Dùng immutable DTO hoặc ownership rõ ràng.

**Không đặt deadline toàn request.** Mỗi nhánh có timeout riêng nhưng tổng workflow vẫn có thể vượt thời hạn nếu retry và queue không được tính vào deadline chung.

**Không giới hạn fan-out.** Một request có thể tạo quá nhiều task, làm cạn thread, connection pool hoặc bộ nhớ.

**Hủy future rồi cho rằng side effect đã dừng.** Hủy không đảm bảo ngắt I/O hoặc rollback thao tác đã commit.

**Gộp lỗi kỹ thuật và kết quả nghiệp vụ.** Timeout không có nghĩa tồn kho bằng 0; provider lỗi không có nghĩa rủi ro cao.

**Cho kết quả đến muộn ghi đè.** Thiếu request version/sequence có thể làm trạng thái mới bị thay bởi dữ liệu cũ.

## 16. Bài thực hành: xây dựng dịch vụ báo giá phân nhánh

### Yêu cầu

Xây một pipeline nhận QuoteRequest, xác thực đầu vào, rồi chạy đồng thời bốn nhánh:

1. PriceLookup: lấy giá theo SKU.
2. InventoryCheck: kiểm tra số lượng.
3. RiskAssessment: đánh giá rủi ro.
4. DeliveryEstimate: ước tính thời gian giao.

Sau đó aggregate và trả QuoteDecision có trạng thái, giá tổng, trạng thái từng nhánh và danh sách lý do.

### Các bước triển khai

- Tạo record request và branch result có requestId, branchName, status, value, error.
- Dùng CompletableFuture.supplyAsync với executor được cấu hình.
- Đặt timeout cho từng dependency và deadline tổng.
- Chọn policy: price và stock bắt buộc; risk bắt buộc cho đơn vượt ngưỡng; delivery optional.
- Dùng handle để thu thập trạng thái nhánh và allOf làm barrier cho wait-all.
- Tạo aggregate function thuần, không gọi I/O hoặc ghi DB bên trong.
- Thêm idempotency cho bước persist và test retry.
- Đo thời gian từng nhánh, số task đang chạy và thời gian chờ fan-in.

### Tiêu chí nghiệm thu

- Nhánh độc lập được khởi chạy mà không chờ nhau.
- Kết quả luôn được gắn đúng requestId và branchName.
- Lỗi/timeout được phân biệt với giá trị nghiệp vụ hợp lệ.
- Optional branch có thể timeout mà output vẫn mô tả partial state chính xác.
- Nhánh bắt buộc lỗi không tạo quyết định approved.
- Không có queue hoặc concurrency không giới hạn.
- Kết quả đến muộn không ghi đè phiên bản request mới.
- Retry không tạo side effect lặp ngoài ý muốn.
- Có test cho hoàn tất đảo thứ tự, lỗi, timeout, cancel và quá tải.

## 17. Checklist trước khi đưa fan-out/fan-in vào production

1. **Mục đích fan-out:** broadcast, routing hay partition? Mỗi nhánh có lý do tồn tại và quyền side effect rõ chưa?
2. **Đầu vào:** payload bất biến hay có quy tắc sao chép/ownership? Mọi nhánh nhận đúng dữ liệu tối thiểu chưa?
3. **Tương quan:** mỗi kết quả mang request/correlation key, branch identity và version chưa?
4. **Completion policy:** all-of, first-success, quorum hay partial? Điều kiện terminal được mô tả chưa?
5. **Lỗi:** lỗi nhánh bắt buộc và optional được phân biệt? Fallback có được nghiệp vụ cho phép?
6. **Timeout:** có deadline từng nhánh và toàn request? Retry có nằm trong ngân sách thời gian?
7. **Cancellation:** có biết nhánh nào thực sự hỗ trợ hủy? Side effect đã commit được xử lý thế nào?
8. **Tải:** có giới hạn tổng fan-out, in-flight, queue, connection và buffer?
9. **Thứ tự:** aggregate có phụ thuộc arrival order? Có cần sequence/version để chống kết quả cũ?
10. **Quan sát:** có thể xác định nhánh chậm/lỗi và truy vết một request mà không tạo metric cardinality cao?
11. **Độ bền:** output và side effect có idempotency/transaction phù hợp?
12. **Kiểm thử:** đã thử lỗi đồng thời, hoàn tất đảo thứ tự, partial result, cancel và shutdown?

Phân nhánh rồi tổng hợp giúp biến một yêu cầu thành nhiều phép tính độc lập và thu lại một kết quả thống nhất. Thiết kế đúng cần xác định **cách phân phối input, cách tương quan output, điều kiện đủ kết quả và hành vi khi nhánh lỗi hoặc chậm**. Khi các hợp đồng đó rõ ràng, fan-out/fan-in mới mang lại lợi ích về độ trễ và khả năng mở rộng mà không làm sai dữ liệu hoặc vượt giới hạn tài nguyên.
