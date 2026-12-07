# Nhân bản dữ liệu đến nhiều nhánh xử lý

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích phép **nhân bản dữ liệu đến nhiều nhánh** (*fan-out, broadcast, multicast*) trong mô hình lập trình dataflow, và phân biệt nó với phân phối mỗi phần tử cho đúng một worker.
- Phân biệt **nhân bản giá trị ở mức logic** với **sao chép vùng nhớ ở mức vật lý**; nêu được điều kiện để chia sẻ dữ liệu an toàn giữa các nhánh.
- Thiết kế đồ thị có nhiều consumer độc lập, xác định khi nào cần **fan-in/join** và khi nào các nhánh có thể hoàn thành riêng.
- Phân tích thứ tự phát, tính song song, tính xác định, xử lý lỗi, retry và tác dụng phụ khi một bản ghi được gửi đến nhiều nhánh.
- Giải thích sự ảnh hưởng của **nhánh tiêu thụ chậm** đến buffer, throughput, backpressure và khả năng phục hồi.
- Hiện thực ví dụ fan-out bằng Java `CompletableFuture` và dùng `Flow.Publisher`/`SubmissionPublisher` để minh họa multicast theo Reactive Streams.
- Đề xuất quy tắc correlation ID, quan sát hệ thống và kiểm thử khi fan-out vận hành trên nhiều thread hoặc nhiều máy.

Trong **Dataflow Programming**, một nút có thể tạo dữ liệu cho một hoặc nhiều nút kế tiếp. Khi cùng một phần tử cần đi qua nhiều phép xử lý, ta thiết kế **fan-out**: từ một luồng đầu vào, dữ liệu được chuyển tới các nhánh có mục đích khác nhau. Chẳng hạn, sự kiện tạo đơn hàng có thể vừa được kiểm tra gian lận, vừa tính giá, vừa tạo thống kê vận hành.

Nhân bản dữ liệu là một phép biến đổi về **hình dạng luồng và số nơi nhận**. Nó tác động đến cách lập lịch và điều phối. Nhưng điều này **không tự nói rằng chương trình phải sao chép từng byte**, chạy mỗi nhánh trên một thread, hay đảm bảo tất cả nhánh đã xử lý thành công. Những quyết định đó thuộc hợp đồng dữ liệu và mô hình thực thi.

## 1. Từ một đầu ra đến nhiều nhánh

Xét một sự kiện:

```json
{
  "eventId": "evt-801",
  "orderId": "O-801",
  "amountCents": 125000,
  "status": "CREATED"
}
```

Một hệ thống đơn hàng có thể dùng cùng sự kiện này ở ba nhánh:

```mermaid
flowchart LR
    SOURCE["Source: OrderCreated"] --> FAN["Fan-out"]
    FAN --> FRAUD["Đánh giá rủi ro"]
    FAN --> METRICS["Cập nhật thống kê"]
    FAN --> AUDIT["Ghi lịch sử kiểm toán"]
    FRAUD --> R["Kết quả rủi ro"]
    METRICS --> M["Kết quả thống kê"]
    AUDIT --> A["Xác nhận ghi lịch sử"]
```

Nhánh `Đánh giá rủi ro` đọc thông tin đơn hàng để xác định mức độ nghi ngờ; `Cập nhật thống kê` đếm các đơn mới; `Ghi lịch sử kiểm toán` lưu sự kiện. Cả ba được **cấp thông tin từ cùng một sự kiện nguồn**. Nhánh nào cần kết quả từ nhánh khác phải có cạnh phụ thuộc riêng; nếu không, chúng có thể xử lý độc lập theo khả năng của runtime.

Ở mức logic, phép fan-out có thể mô tả là:

\[
\operatorname{fanOut}(x) \rightarrow (x_A,x_B,\ldots,x_N)
\]

Trong một trường hợp broadcast thuần túy, mọi \(x_i\) mang **cùng giá trị logic** với \(x\); mỗi nhánh sau đó tự biến đổi giá trị ấy. Cạnh có thể mang token `(eventId, payload)` hoặc một tham chiếu đến payload, tùy cơ chế thực thi.

### 1.1. Ba kiểu thường dễ bị nhầm

| Mẫu xử lý | Quy tắc nơi nhận | Ví dụ | Có phải cùng một phần tử đến mọi nhánh? |
| --- | --- | --- | --- |
| **Broadcast / multicast** | Gửi tới mọi consumer trong tập đã chọn | Một sự kiện đến analytics, audit và risk | Có, theo phạm vi và quy tắc đăng ký/nhận của hệ thống |
| **Partition / load balancing** | Mỗi phần tử được giao cho một partition/worker trong nhóm | Chia đơn hàng theo `hash(orderId)` | Không, mỗi phần tử thường tới một đơn vị xử lý trong nhóm |
| **Conditional routing / demultiplex** | Chỉ gửi đến nhánh phù hợp điều kiện | Đơn bị từ chối vào nhánh lỗi, đơn hợp lệ đi tiếp | Không, có thể chỉ một nhánh |

**Ví dụ:** ba worker cùng một *consumer group* đọc một topic để chia tải không tương đương với ba nhóm consumer độc lập đều nhận một bản sự kiện theo mô hình fan-out. Trong một số hệ thống message broker, **mỗi nhóm có vị trí tiêu thụ riêng** và nhóm bên trong lại cân bằng phần việc. Cần xem hợp đồng và cấu hình cụ thể của broker, thay vì dựa vào số lượng worker đang chạy.

## 2. Fan-out trong đồ thị dataflow

Tại nút `F`, có một đầu vào và ba cạnh đi ra:

```mermaid
flowchart LR
    IN["Token (T, value)"] --> F{"Fan-out F"}
    F -->|"Giữ tag T"| A["Operator A"]
    F -->|"Giữ tag T"| B["Operator B"]
    F -->|"Giữ tag T"| C["Operator C"]
```

Nút `F` có **out-degree = 3**, tức ba cạnh đầu ra. Điều quan trọng không chỉ là số cạnh, mà còn là **ngữ nghĩa phát dữ liệu**:

1. **Ai được nhận?** Tập subscriber, các cổng được nối trong đồ thị hay danh sách nhánh được tính từ cấu hình?
2. **Nhận giá trị nào?** Toàn bộ payload gốc, một phần dữ liệu đã chiếu (*projection*), hoặc một bản sao?
3. **Khi nào xem là đã phát?** Đã đưa vào queue, đã gửi qua mạng, subscriber đã nhận, hay nhánh đã hoàn tất xử lý?
4. **Nhánh nào có quyền sửa?** Mọi nhánh chỉ đọc, một nhánh có ownership độc quyền hay phải sao chép để sửa?
5. **Nếu một nhánh lỗi thì sao?** Các nhánh khác tiếp tục, cùng thất bại, hoặc cần rollback/bù trừ?

Tính đúng đắn cần được xác định trên **từng cạnh đầu ra**. Mô hình dữ liệu thuần túy cho phép phát `(T, value)` đến các nhánh, nhưng việc các token có tới được tất cả nhánh và được xử lý đúng một lần hay không phụ thuộc vào cơ chế giao nhận và khả năng khôi phục.

### 2.1. Lượt tính toán và correlation

Giả sử hai đơn `O-801` và `O-802` đi qua các nhánh đồng thời. Nếu các nhánh có độ trễ khác nhau, kết quả có thể đến như sau:

```text
Risk:     (O-802, LOW)        (O-801, HIGH)
Price:    (O-801, 125000)     (O-802, 89000)
```

Nếu downstream cần ghép giá và rủi ro, phải dùng **khóa tương quan** như `(orderId, version)` hoặc `requestId` để xác định kết quả của **cùng một lượt tính**, thay vì ghép theo vị trí hay thời điểm đến. Khi một đơn có nhiều phiên bản, chỉ dùng `orderId` có thể ghép nhầm kết quả thuộc hai lần cập nhật.

```mermaid
flowchart LR
    SRC["Order (id, version)"] --> F["Fan-out: giữ tag"]
    F --> PRICE["Tính giá"]
    F --> RISK["Chấm điểm rủi ro"]
    PRICE --> JOIN["Join đúng tag"]
    RISK --> JOIN
    JOIN --> DECIDE["Quyết định"]
```

Nếu các nhánh xử lý độc lập hoàn toàn, **không cần join** ở cuối. Join chỉ cần khi một quyết định hoặc phép tính phía sau thực sự phụ thuộc vào kết quả từ nhiều nhánh.

## 3. Nhân bản logic không có nghĩa sao chép vật lý

Một sự kiện có thể được gửi đến ba nhánh bằng cách tạo **ba tham chiếu tới cùng một đối tượng bất biến** hoặc **ba bản sao riêng của nội dung**.

```mermaid
flowchart TB
    ORIG["Payload gốc"]
    ORIG --> SHARE["Share: ba nhánh đọc cùng snapshot"]
    ORIG --> COPY["Copy: mỗi nhánh có bản độc lập"]
    SHARE --> SA["Reader A"]
    SHARE --> SB["Reader B"]
    SHARE --> SC["Reader C"]
    COPY --> CA["Buffer A"]
    COPY --> CB["Buffer B"]
    COPY --> CC["Buffer C"]
```

| Chiến lược | Điều kiện phù hợp | Lợi ích | Rủi ro/chi phí |
| --- | --- | --- | --- |
| **Chia sẻ đối tượng bất biến** | Tất cả nhánh chỉ đọc, snapshot thực sự không thay đổi | Ít copy, tiết kiệm bộ nhớ | Giữ reference lâu; vẫn phải kiểm soát lifetime |
| **Defensive copy từng nhánh** | Nhánh sửa payload hoặc thư viện bên ngoài có thể sửa | Cô lập nhánh, dễ suy luận | CPU, băng thông bộ nhớ, cấp phát/GC |
| **Copy-on-write** | Nhiều nhánh chỉ đọc, số nhánh ghi ít | Chỉ copy khi cần sửa | Phải phát hiện chia sẻ và tách trước khi ghi |
| **Chuyển ownership** | Chỉ còn một nhánh được quyền dùng/sửa | Có thể xử lý in-place | Không còn khả năng các nhánh khác cùng dùng buffer gốc |
| **Buffer có reference count/lease** | Payload lớn, quản lý thủ công vòng đời | Giảm cấp phát, chia sẻ có kiểm soát | Leak, double-release, use-after-release |

### 3.1. Ví dụ aliasing trong Java

```java
byte[] bytes = {10, 20, 30};
byte[] branchA = bytes;
byte[] branchB = bytes;

branchA[0] = 99;
System.out.println(branchB[0]); // 99
```

Hai biến tham chiếu đến **cùng mảng**. Nếu nhánh A sửa `bytes` trong khi B đang đọc, B có thể thấy dữ liệu cũ hoặc mới tùy thứ tự thực thi và đồng bộ. Trong mô hình đa luồng, đó có thể là **data race**, làm kết quả khó dự đoán.

Giải pháp đơn giản khi một nhánh cần sửa:

```java
byte[] immutableInputSnapshot = bytes.clone();
byte[] writableForA = immutableInputSnapshot.clone();

// Nhánh B đọc snapshot và không ghi vào đó.
// Nhánh A chỉ được sửa writableForA.
```

Để được coi là snapshot bất biến, **không bên nào còn ghi** vào `immutableInputSnapshot` trong thời gian đọc. Nếu payload là cấu trúc lồng nhau, `clone()` hoặc `List.copyOf()` thường chỉ tạo bản sao **nông** và chưa chắc tách những phần tử mutable bên trong.

### 3.2. Bản ghi bất biến giúp fan-out đơn giản hơn

Với Java 17:

```java
import java.util.List;
import java.util.Objects;

record Order(String id, List<Long> itemPricesCents, int riskScore) {
    Order {
        Objects.requireNonNull(id);
        itemPricesCents = List.copyOf(itemPricesCents);
    }
}
```

`Order` chứa `String`, `int` và danh sách các `Long` bất biến; `List.copyOf` ngăn caller thêm/bớt phần tử qua danh sách đã giữ trong record và tạo snapshot của cấu trúc danh sách tại thời điểm xây dựng. Các nhánh có thể đọc cùng `Order` mà không phải tự tạo bản sao mỗi lần.

**Lưu ý:** `record` không tự làm các đối tượng tham chiếu bên trong bất biến. Nếu trường chứa `byte[]` hoặc `List<MutableItem>`, cần thiết kế lớp bao đóng, defensive copy hoặc read-only ownership contract riêng.

### 3.3. Ước tính chi phí sao chép

Giả sử nguồn tạo **1.000 frame/giây**, mỗi frame **16 KiB**. Nếu mỗi frame được sao chép ba lần để ba nhánh sở hữu ba payload mới, lưu lượng cấp phát do các bản sao là:

\[
1000 \times 3 \times 16\ \mathrm{KiB/s}
= 46{,}875\ \mathrm{MiB/s}
\]

Trong khi đó, payload gốc đi vào chỉ khoảng \(15{,}625\ \mathrm{MiB/s}\). Các con số chưa tính wrapper, metadata, overhead của allocator và truy cập bộ nhớ. Không thể kết luận ngay việc share luôn nhanh hơn copy: sharing có thể kéo dài thời gian giữ buffer, tăng tranh chấp cache hoặc buộc phải đồng bộ. **Hãy chọn theo hợp đồng tính đúng đắn trước, rồi đo hiệu năng trong tải thực tế.**

## 4. Lập lịch các nhánh và xử lý kết quả

Fan-out làm lộ những **phép tính độc lập**. Khi dữ liệu đầu vào đã sẵn sàng, các operator A/B/C có thể được runtime lập lịch trên những thread khác nhau hoặc chạy lần lượt trên một thread.

```mermaid
sequenceDiagram
    participant S as Source
    participant F as Fan-out
    participant A as Nhánh A
    participant B as Nhánh B
    participant C as Nhánh C
    S->>F: Event T
    par
        F->>A: (T, payload)
        A-->>F: Hoàn tất A
    and
        F->>B: (T, payload)
        B-->>F: Hoàn tất B
    and
        F->>C: (T, payload)
        C-->>F: Hoàn tất C
    end
```

Sơ đồ biểu diễn **khả năng chồng lấn thực thi**, không cam kết thứ tự hoàn tất. Nếu A mất 8 ms, B mất 20 ms, C mất 5 ms, thì thời gian lý tưởng từ lúc cả ba bắt đầu đến khi cả ba hoàn tất ít nhất là:

\[
\max(8,20,5)=20\ \mathrm{ms}
\]

Nếu chạy ba nhánh tuần tự và bỏ qua overhead, thời gian là \(8+20+5=33\ \mathrm{ms}\). Trong hệ thống thật, I/O, điều phối, queue, số worker và tài nguyên có thể làm chênh lệch khác đi.

### 4.1. Không phải nhánh nào cũng phải đợi nhau

Ví dụ, nghiệp vụ chỉ cần `Price` và `Risk` để chấp thuận đơn, trong khi `Analytics` có thể ghi nhận độc lập:

```mermaid
flowchart LR
    IN["Order"] --> F["Fan-out"]
    F --> P["Price"]
    F --> R["Risk"]
    F --> A["Analytics"]
    P --> J["Join bắt buộc"]
    R --> J
    J --> OUT["Decision"]
    A --> ASINK["Analytics sink độc lập"]
```

Có thể xác định hai **tiêu chí hoàn tất** khác nhau:

- **Hoàn tất quyết định nghiệp vụ:** khi `Price` và `Risk` cung cấp kết quả tương thích; không cần đợi analytics nếu hợp đồng cho phép.
- **Hoàn tất toàn bộ workflow:** khi cả nhánh quyết định lẫn nhánh analytics đã hoàn tất và các sink đã xác nhận theo mức bảo đảm được chọn.

Nếu analytics là yêu cầu kiểm toán bắt buộc, nó không nên bị coi là “không quan trọng” chỉ vì nằm ở nhánh phụ. Mức bắt buộc, timeout và chính sách lỗi phải xuất phát từ nghiệp vụ.

### 4.2. Các cách phối hợp phổ biến

| Cơ chế | Điều kiện hoàn tất | Phù hợp |
| --- | --- | --- |
| **Wait-all / join** | Mọi nhánh bắt buộc có kết quả | Quyết định cần đủ dữ liệu |
| **Wait-any / race** | Có một nhánh hoàn tất theo tiêu chí định trước | Nhiều nguồn dự phòng, chọn kết quả phù hợp |
| **Quorum** | Đủ một số lượng kết quả hợp lệ | Một số thuật toán hoặc hệ thống có bỏ phiếu |
| **Fire-and-observe** | Phát nhánh và theo dõi riêng | Telemetry không chặn đường nghiệp vụ |
| **Conditional merge** | Chỉ đợi nhánh đã được chọn | Phân tuyến theo điều kiện |

**Cẩn thận với race:** chọn giá trị của nhánh “xong trước” có thể khiến kết quả phụ thuộc lịch thực thi. Cũng không nên dùng join đòi **mọi nhánh** khi chỉ một nhánh của phép `if/else` được kích hoạt; nhánh còn lại sẽ không phát token.

### 4.3. Fan-in cần khóa ghép

Fan-out rồi fan-in không chỉ là nối các cạnh:

```text
Order O-801 -> Price(O-801, 125000)
Order O-802 -> Price(O-802, 89000)

Order O-802 -> Risk(O-802, LOW)
Order O-801 -> Risk(O-801, HIGH)
```

Một nút join phải ghép `Price(O-801)` với `Risk(O-801)`, kể cả khi kết quả `Risk(O-802)` đến trước. Có thể dùng tag `(requestId, iteration)` hoặc khóa nghiệp vụ `(orderId, version)`. Nếu một nhánh có thể phát **nhiều** token cho cùng tag, phải chỉ rõ quy tắc ghép thêm `elementIndex`, cửa sổ hoặc điều kiện hoàn tất.

## 5. Java 17: fan-out một đơn hàng bằng `CompletableFuture`

Ví dụ chạy được sau tạo ba nhánh đọc cùng một đối tượng `Order` bất biến: tính tổng tiền, đánh giá rủi ro và đếm số mặt hàng. Hai nhánh đầu được join để tạo quyết định; nhánh thống kê được giữ độc lập.

```java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FanOutFutureDemo {
    record Order(String orderId, List<Long> pricesCents, int riskScore) {
        Order {
            Objects.requireNonNull(orderId);
            pricesCents = List.copyOf(pricesCents);
        }
    }

    record Decision(String orderId, long subtotalCents, boolean approved) {}

    static long subtotal(Order order) {
        long result = 0;
        for (long cents : order.pricesCents()) {
            if (cents < 0) {
                throw new IllegalArgumentException("Negative price");
            }
            result = Math.addExact(result, cents);
        }
        return result;
    }

    static boolean acceptableRisk(Order order) {
        return order.riskScore() >= 0 && order.riskScore() < 50;
    }

    static int countItems(Order order) {
        return order.pricesCents().size();
    }

    public static void main(String[] args) {
        Order order = new Order("O-801", List.of(25_000L, 50_000L), 18);
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            // Cung mot Order duoc doc boi ba nhanh khong sua doi.
            CompletableFuture<Long> price = CompletableFuture.supplyAsync(
                () -> subtotal(order), executor
            );
            CompletableFuture<Boolean> risk = CompletableFuture.supplyAsync(
                () -> acceptableRisk(order), executor
            );
            CompletableFuture<Integer> stats = CompletableFuture.supplyAsync(
                () -> countItems(order), executor
            );

            CompletableFuture<Decision> decision = price.thenCombine(
                risk,
                (amount, safe) -> new Decision(order.orderId(), amount, safe)
            );

            // Doi hai ket qua logic o day chi de hien thi demo day du.
            CompletableFuture.allOf(decision, stats).join();
            System.out.println(decision.join());
            System.out.println("Item count = " + stats.join());
        } finally {
            executor.shutdown();
        }
    }
}
```

Lưu thành `FanOutFutureDemo.java` rồi chạy với JDK 17 trở lên:

```bash
javac FanOutFutureDemo.java
java FanOutFutureDemo
```

Kết quả mong đợi:

```text
Decision[orderId=O-801, subtotalCents=75000, approved=true]
Item count = 2
```

Giải thích:

1. `Order` là giá trị đầu vào dùng chung; mỗi `supplyAsync` khởi tạo một nhánh tính toán độc lập.
2. Các hàm xử lý là **thuần** và chỉ đọc `Order`, nên thứ tự chạy giữa ba nhánh không ảnh hưởng kết quả.
3. `price.thenCombine(risk, ...)` tạo đúng một quan hệ phụ thuộc **fan-in**. Nếu chỉ cần `Decision`, chương trình không cần đợi `stats`.
4. `CompletableFuture.allOf(...)` trong ví dụ chỉ gom thời điểm hoàn tất để in cả hai đầu ra; nó **không tự hủy các nhánh còn lại** khi có một nhánh lỗi.
5. Nếu một phép tính ném ngoại lệ, future tương ứng hoàn tất bất thường; nhánh phụ thuộc có thể thất bại theo. Trong hệ thống thực tế cần quy tắc timeout, retry hoặc trả lỗi theo yêu cầu nghiệp vụ.

**Giới hạn:** `CompletableFuture` đại diện cho kết quả bất đồng bộ của tác vụ, không tự cung cấp một publisher có backpressure cho vô hạn phần tử. Tạo future cho mỗi sự kiện mà không giới hạn số tác vụ đang xử lý có thể làm cạn thread, bộ nhớ hoặc tài nguyên I/O.

## 6. Reactive Streams: broadcast một chuỗi sự kiện

Với sự kiện đến liên tục, ta cần nghĩ đến **nhiều subscriber cùng nhận các phần tử theo thời gian**, thay vì một DAG future cố định cho từng request.

Trong giao thức Reactive Streams và các giao diện `java.util.concurrent.Flow`:

- `Publisher<T>` là nguồn phát phần tử.
- `Subscriber<T>` đăng ký để nhận phần tử.
- `Subscription` quản lý quan hệ đăng ký, cho phép subscriber `request(n)` và `cancel()`.
- `onNext` chuyển một phần tử; `onError`/`onComplete` báo kết thúc theo hợp đồng.

**Một `Publisher` không mặc nhiên có ngữ nghĩa broadcast.** Tùy implementation, dữ liệu có thể được gửi cho nhiều subscriber, chỉ một subscriber, hoặc subscriber mới chỉ thấy các phần tử phát sau khi đăng ký. Cần đọc hợp đồng của **publisher cụ thể**. Java `SubmissionPublisher` là một ví dụ hỗ trợ gửi phần tử bất đồng bộ đến **những subscriber đang đăng ký**, và có buffer nội bộ với cơ chế demand.

### 6.1. Ví dụ multicast với `SubmissionPublisher`

Ví dụ Java 17 sau đăng ký hai subscriber rồi phát hai sự kiện. Mỗi subscriber yêu cầu **một phần tử mỗi lượt**, xử lý xong mới yêu cầu tiếp. `CountDownLatch` giúp `main` chỉ kết thúc sau khi cả hai nhận tín hiệu kết thúc.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class BroadcastFlowDemo {
    record Event(String id, String type) {}

    static final class EventSubscriber implements Flow.Subscriber<Event> {
        private final String name;
        private final CountDownLatch done;
        private Flow.Subscription subscription;

        EventSubscriber(String name, CountDownLatch done) {
            this.name = name;
            this.done = done;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Event item) {
            System.out.println(name + " receives " + item.id());
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println(name + " error: " + error);
            done.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println(name + " completed");
            done.countDown();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch done = new CountDownLatch(2);

        try {
            try (SubmissionPublisher<Event> publisher =
                     new SubmissionPublisher<>(executor, 8)) {
                publisher.subscribe(new EventSubscriber("analytics", done));
                publisher.subscribe(new EventSubscriber("audit", done));

                publisher.submit(new Event("E-01", "CREATED"));
                publisher.submit(new Event("E-02", "PAID"));
            } // close(): phat tin hieu ket thuc, cho callback xu ly bat dong bo

            done.await();
        } finally {
            executor.shutdown();
        }
    }
}
```

Chạy:

```bash
javac BroadcastFlowDemo.java
java BroadcastFlowDemo
```

**Kết quả:** hai subscriber đều nhận `E-01` và `E-02` trong ví dụ này, sau đó mỗi subscriber báo hoàn tất. Các dòng in của `analytics` và `audit` có thể xen kẽ khác nhau vì callback chạy bất đồng bộ.

Một số chi tiết cần hiểu đúng:

- `submit(item)` phân phối phần tử tới các subscriber đang đăng ký theo cơ chế của `SubmissionPublisher`; nó **không có nghĩa toàn bộ `onNext` đã chạy xong** khi hàm trả về.
- Buffer có giới hạn; `submit` **có thể chặn** khi subscriber tiêu thụ quá chậm. `offer` cho phép chính sách riêng khi không đủ chỗ, bao gồm xử lý phần tử bị bỏ; lựa chọn đó phải phù hợp yêu cầu mất dữ liệu.
- `request(1)` giới hạn demand của từng subscriber. Publisher và các operator trung gian phải tuân thủ giao thức; việc gọi `request(1)` **không tự làm một sink ghi database trở nên lũy đẳng**.
- Một subscriber đăng ký sau không mặc nhiên nhận lịch sử đã phát. Muốn replay, cần một hệ thống có chức năng lưu/đọc lại phù hợp.
- Ví dụ hiển thị qua `System.out` để minh họa; khi nhánh thực hiện I/O thật, cần xử lý timeout, trạng thái lỗi và cách đóng tài nguyên.

### 6.2. Khi nào broadcast thành bottleneck?

Nếu mọi subscriber cần nhận đầy đủ dữ liệu và dữ liệu được giữ trong một buffer hữu hạn, **subscriber chậm nhất** có thể khiến buffer đầy, làm upstream giảm tốc hoặc chờ. Chỉ thêm subscriber không đồng nghĩa với tăng throughput của toàn pipeline.

```mermaid
flowchart LR
    SOURCE["1000 events/s"] --> FAN["Broadcast"]
    FAN --> FAST["A: 1200 events/s"]
    FAN --> SLOW["B: 600 events/s"]
    FAN --> MID["C: 900 events/s"]
    SLOW -.->|"Buffer đầy / demand thấp"| FAN
    FAN -.->|"Điều tiết upstream"| SOURCE
```

Giả sử source muốn phát **1.000 sự kiện/giây**, nhưng nhánh B chỉ hoàn tất **600 sự kiện/giây**, không có cơ chế điều tiết và không bỏ dữ liệu. Lượng tồn đọng riêng nhánh B tăng trung bình:

\[
(1000-600)\times30 = 12\,000
\]

thông điệp sau 30 giây, nếu các tốc độ giữ nguyên. Nếu mỗi sự kiện chiếm 2 KiB payload độc lập, riêng lượng payload tồn đọng ấy khoảng **23,4 MiB**, chưa tính cấu trúc queue và metadata.

Một hệ thống buffer hữu hạn không thể tiếp tục hấp thụ chênh lệch tốc độ này mãi. Nó phải chặn/điều tiết upstream, lưu bền phần tồn đọng, tăng năng lực nhánh chậm hoặc áp dụng một chính sách giảm/bỏ dữ liệu theo yêu cầu. Mỗi lựa chọn thay đổi cam kết về độ trễ và mất dữ liệu.

## 7. Thiết kế backpressure cho nhiều nhánh

Backpressure là cơ chế downstream thông báo năng lực tiếp nhận để upstream không phát quá mức. Với fan-out, có nhiều downstream nên phải xác định **quy tắc tổng hợp demand**.

| Chiến lược | Cách hoạt động | Hệ quả |
| --- | --- | --- |
| **Đợi nhánh chậm nhất** | Chỉ phát khi mọi nhánh bắt buộc có thể nhận | Giữ đầy đủ dữ liệu, nhưng nhánh chậm hạ throughput chung |
| **Queue riêng có giới hạn cho từng nhánh** | Nút phát đưa phần tử vào mỗi queue khi còn chỗ | Cô lập ngắn hạn; khi một queue đầy vẫn cần chính sách rõ |
| **Tách qua log/broker lưu bền** | Source ghi một lần vào log; consumer đọc độc lập | Nhánh chậm có thể tụt offset, nhưng hệ thống phải quản lý retention và lag |
| **Bỏ/coalesce ở nhánh được phép** | Bỏ phần tử cũ hoặc chỉ giữ snapshot mới nhất | Tăng khả năng chịu tải nhưng mất sự kiện; chỉ dùng khi hợp đồng cho phép |
| **Giới hạn concurrency** | Hạn chế số tác vụ in-flight tại từng nhánh | Kiểm soát tài nguyên, có thể tăng độ trễ chờ |

Ví dụ dữ liệu **giám sát nhiệt độ hiển thị** có thể chỉ cần giá trị mới nhất trong một số bối cảnh; nhánh **lưu lịch sử giao dịch** thường không được phép bỏ sự kiện như thế. Cần phân loại nhánh theo **tính bắt buộc**, độ trễ chấp nhận được và mức bảo đảm lưu giữ.

### 7.1. Fan-out với broker: tách nhịp xử lý

```mermaid
flowchart LR
    P["Producer"] --> LOG["Topic/log lưu bền"]
    LOG --> CGA["Consumer group A: analytics"]
    LOG --> CGB["Consumer group B: audit"]
    LOG --> CGC["Consumer group C: risk"]
```

Ở topology này, mỗi nhóm xử lý có thể đọc theo tiến độ riêng nếu hệ thống lưu trữ và cấu hình hỗ trợ. Một nhánh chậm có thể gây **consumer lag** mà không bắt producer chờ ngay; tuy nhiên backlog vẫn phải được lưu ở đâu đó, và thời hạn retention/dung lượng là hữu hạn.

Trong mỗi nhóm, nhiều worker thường chia phần việc cho nhau. Vì vậy cần phân biệt **nhân bản giữa nhóm** với **cân bằng tải trong nhóm**.

### 7.2. Ai giữ vùng nhớ khi nhánh chậm?

Nếu ba nhánh cùng đọc một buffer pooled, vùng nhớ gốc có thể phải tồn tại đến khi **cả ba hoàn tất**. Nhánh B chậm có thể làm kéo dài lifetime, khiến pool cạn dù A và C đã xử lý xong.

```mermaid
flowchart LR
    BUF["Buffer có ownership"] --> A["Nhánh A hoàn tất"]
    BUF --> B["Nhánh B còn xử lý"]
    BUF --> C["Nhánh C hoàn tất"]
    A -.-> RELEASE["Release khi mọi consumer hoàn tất"]
    B -.-> RELEASE
    C -.-> RELEASE
```

Có thể dùng reference counting/lease, copy riêng cho nhánh chậm hoặc chuyển sang lưu bền. **Không được hoàn trả buffer về pool sau khi chỉ một nhánh hoàn tất**, nếu nhánh khác vẫn có thể đọc vùng nhớ ấy. `CompletableFuture.allOf` chỉ bao quát những future được tham gia; nếu nhánh tạo công việc tách rời chưa được chờ, lifetime vẫn chưa chắc kết thúc.

## 8. Tác dụng phụ, lỗi từng nhánh và đảm bảo giao nhận

Fan-out thường dẫn tới các **sink khác nhau**. Nếu risk hoàn thành nhưng audit thất bại, hệ thống có thể ở trạng thái “đã duyệt đơn nhưng chưa ghi audit”. Cần định nghĩa **hợp đồng thành công** thay vì giả định một fan-out là thao tác nguyên tử.

### 8.1. Các chiến lược khi một nhánh thất bại

| Hợp đồng nghiệp vụ | Xử lý nhánh lỗi | Hệ quả |
| --- | --- | --- |
| **Tất cả bắt buộc** | Báo lỗi toàn workflow, retry/khôi phục theo từng nhánh | Cần tránh chạy lại tác dụng phụ đã thành công |
| **Nhánh chính bắt buộc, nhánh phụ best-effort** | Trả kết quả chính, ghi lỗi và theo dõi nhánh phụ | Có thể thiếu telemetry hoặc thông tin phụ |
| **Xử lý độc lập** | Mỗi nhánh có trạng thái và retry riêng | Không có một kết quả “thành công toàn đồ thị” đơn giản |
| **Bù trừ (saga)** | Thực hiện bước bù khi một tác dụng phụ không thể hoàn tất | Phức tạp; bù trừ không luôn khôi phục chính xác trạng thái cũ |

Nếu dữ liệu quan trọng, một cách đáng cân nhắc là ghi **sự kiện nguồn vào log/outbox tin cậy** rồi để các consumer độc lập xử lý. Khi một consumer lỗi, nó có thể đọc lại từ vị trí phù hợp. Điều này không tự cung cấp **exactly-once effect**; các sink vẫn cần khóa idempotency và hợp đồng replay.

### 8.2. Phát nhiều bản sao không phải thực thi nhiều lần an toàn

Giả sử một sự kiện `OrderApproved(eventId=EV-44)` được phát đến hai nhánh:

```text
Branch A: lưu trạng thái đơn
Branch B: gửi email xác nhận
```

Nếu hệ thống phát lại cùng sự kiện sau sự cố, mỗi nhánh có thể thấy `EV-44` lần nữa. Những chính sách thường gặp:

- **At-most-once:** không phát lại để bảo đảm nhận; có thể bỏ lỡ thông điệp.
- **At-least-once:** có thể phát/nhận lại để cải thiện khả năng xử lý; mỗi consumer phải xử lý bản sao.
- **Exactly-once effect trong phạm vi xác định:** yêu cầu kết hợp lưu trạng thái, giao dịch/checkpoint, idempotency key và hợp đồng sink; không thể suy ra chỉ từ fan-out.

Ví dụ, nhánh email có thể dùng khóa `(eventId, "confirmation-email")` để tránh gửi lặp theo chính sách của dịch vụ. Nhánh database có thể dùng unique constraint trên `eventId` hoặc phép cập nhật có điều kiện. **Hai nhánh độc lập có hai điểm xác nhận riêng**; muốn thống nhất trạng thái nghiệp vụ cần mô hình hóa rõ.

### 8.3. Thứ tự giao nhận và thứ tự hoàn tất

Ngay cả khi hai nhánh cùng nhận chuỗi `E1, E2`, chúng có thể hoàn thành theo thứ tự khác nhau:

```text
Nhánh A hoàn tất: E1, E2
Nhánh B hoàn tất: E2, E1
```

Điều này xảy ra nếu nhánh B thực thi song song nhiều phần tử, một lời gọi I/O cho `E1` chậm hoặc retry. Nếu nghiệp vụ cần đúng thứ tự theo `accountId` hay `orderId`, phải định nghĩa **partition theo khóa, sequence/epoch** và cơ chế tái sắp xếp hoặc tuần tự hóa theo khóa. Không nên coi thứ tự hoàn tất là thuộc tính tự nhiên của broadcast.

## 9. Lập lịch và tính xác định của phép nhân bản

Nếu mỗi nhánh dùng hàm thuần trên snapshot bất biến, ví dụ:

\[
A(x)=2x,\quad B(x)=x+5,\quad C(x)=x^2
\]

với `x=3`, ta luôn nhận ba giá trị logic `A=6`, `B=8`, `C=9`. Runtime có thể chạy C trước A, B trước C hoặc song song. **Tập kết quả** xác định, trong khi **thứ tự kết thúc** có thể không xác định.

Nếu downstream muốn nhận một danh sách kết quả đúng thứ tự `[A,B,C]`, phải **định nghĩa thứ tự đó** khi gom, thay vì nối các kết quả theo thời điểm callback hoàn thành.

Đối với các nhánh có trạng thái, tính xác định cần thêm điều kiện: trạng thái ban đầu, thứ tự sự kiện theo khóa, phiên bản quy tắc, xử lý dữ liệu trễ và chính sách replay. Một nhánh tổng hợp dùng phép cộng `double` trên nhiều worker cũng có thể cho sai khác nhỏ nếu đổi cách gom nhóm do làm tròn số thực.

### 9.1. Những gì fan-out không tự bảo đảm

- **Không mặc nhiên song song:** nhiều cạnh đầu ra không đồng nghĩa mỗi nhánh có thread riêng.
- **Không mặc nhiên sao chép sâu:** các nhánh có thể cùng tham chiếu object mutable.
- **Không mặc nhiên có broadcast bền vững:** người đăng ký muộn có thể không nhận phần tử trước đó.
- **Không mặc nhiên giữ thứ tự hoàn tất:** mỗi nhánh có tốc độ và lịch riêng.
- **Không mặc nhiên exactly-once:** retry/replay có thể tạo bản sao và tác dụng phụ lặp.
- **Không mặc nhiên giới hạn bộ nhớ:** branch chậm có thể làm tồn queue và giữ buffer rất lâu.

Tất cả các điều này phải xuất hiện trong thiết kế runtime, hợp đồng operator hoặc chính sách nghiệp vụ.

## 10. Thiết kế fan-out phân tán

Khi các nhánh chạy trên nhiều máy, mỗi sự kiện phải được truyền qua mạng hoặc một tầng lưu trữ/transport. Chi phí **serialization**, kích thước payload, nén, partition và số nơi nhận có thể quan trọng hơn chi phí tạo vài object trong JVM.

Một thiết kế có thể:

1. Đưa dữ liệu chung lớn vào kho object và truyền **định danh + version/hash** cho các nhánh; các consumer tải dữ liệu khi cần.
2. Ghi sự kiện vào **log lưu bền**, để nhiều nhóm consumer lấy dữ liệu độc lập.
3. Gửi trực tiếp payload nhỏ qua RPC/message bus cho mọi nhánh, nếu các nhánh cần độ trễ thấp và phạm vi giao nhận được định nghĩa rõ.
4. Chỉ gửi **projection** của sự kiện cho từng nhánh để tránh lan truyền trường không cần thiết hoặc dữ liệu nhạy cảm.

| Câu hỏi | Cách quyết định |
| --- | --- |
| Payload lớn đến mức nào? | Đo byte/s và lưu lượng copy/serialize trên mỗi fan-out |
| Các nhánh phải nhận đủ dữ liệu lịch sử? | Dùng cơ chế replay, retention hoặc durable log phù hợp |
| Các nhánh có cùng throughput? | Tách nhịp qua queue/log, theo dõi consumer lag |
| Dữ liệu có thay đổi theo version không? | Truyền `eventId`, `schemaVersion`, `entityVersion`, correlation key |
| Nhánh có thể chạy lại? | Thiết kế idempotency và checkpoint/retry theo từng sink |
| Quyền riêng tư/giới hạn truy cập ra sao? | Chỉ cấp các trường cần thiết cho từng nhánh và áp dụng quyền đọc |

**Một ranh giới quan trọng:** nếu source phát thành công cho A rồi lỗi trước khi phát cho B, hệ thống có thể bị **partial fan-out**. Gửi trực tiếp tuần tự qua các dịch vụ không tự mang tính nguyên tử. Cần log/outbox/giao dịch theo khả năng nền tảng hoặc workflow retry có trạng thái để xử lý trường hợp này.

## 11. Quan sát và kiểm thử fan-out

Vận hành tốt cần biết **sự kiện nào đang ở nhánh nào**. Có thể dùng `eventId`, `orderId`, `traceId`, `version` làm thông tin tương quan trong log/trace; với metrics, tránh gắn từng ID duy nhất thành label gây cardinality quá cao.

| Chỉ số/quan sát | Câu hỏi trả lời |
| --- | --- |
| `events_in_total` | Source đã tạo bao nhiêu sự kiện? |
| `events_dispatched_total{branch}` | Bao nhiêu lần phát đến từng nhánh? |
| `events_completed_total{branch,status}` | Mỗi nhánh đã hoàn tất thành công/thất bại bao nhiêu? |
| `in_flight{branch}` | Có bao nhiêu phần tử đang được xử lý/chờ? |
| `queue_depth{branch}` | Nhánh nào đang tích lũy backlog? |
| `processing_latency_seconds{branch}` | Độ trễ mỗi nhánh ra sao? |
| `consumer_lag{branch}` | Nhánh sử dụng log bền vững đã tụt bao xa? |
| `retries_total{branch}` | Có retry bất thường hoặc lỗi lặp kéo dài không? |

**Lưu ý về tên metric:** bảng trên là tên minh họa cho thiết kế; tên thực tế phải theo hệ thống instrumentation đang sử dụng. `events_dispatched_total` thường đo **đã đưa vào kênh giao nhận**, không thể dùng thay cho số lần sink **đã commit**; cần đo các mốc khác nhau rõ ràng.

### 11.1. Bộ kiểm thử có ý nghĩa

1. **Đủ nhánh:** một phần tử đầu vào tạo đúng những bản phát logic được quy định, kể cả khi nhánh chạy lệch thời điểm.
2. **Cô lập dữ liệu:** nhánh A không thể sửa payload làm thay đổi giá trị nhánh B đang đọc.
3. **Ghép theo tag:** khi kết quả đến đảo thứ tự, join vẫn ghép đúng request/version.
4. **Nhánh chậm:** buffer và số tác vụ in-flight không tăng vô hạn khi B xử lý chậm hơn source.
5. **Nhánh lỗi:** định nghĩa rõ có chặn kết quả nghiệp vụ hay chỉ ghi lỗi riêng; không làm mất trạng thái các nhánh đã thành công.
6. **Giao lại bản sao:** replay cùng `eventId` không tạo tác dụng phụ sai đối với sink cần idempotent.
7. **Khởi động lại:** token đang chờ và offset/checkpoint được khôi phục hoặc xử lý bù đúng chính sách.
8. **Hủy hoặc timeout:** nhánh đã hủy không giữ buffer/lease mãi; nhánh khác vẫn tuân theo hợp đồng.

## 12. Bài thực hành

### Bài 1: broadcast hay chia tải?

Một hệ thống nhận 600 đơn/giây. Các yêu cầu:

1. Mọi đơn đều cần được gửi tới **risk**, **analytics** và **audit**.
2. Mỗi nhánh có ba worker cùng chức năng để tăng throughput.

Hãy vẽ sơ đồ logic và xác định phần nào là **broadcast**, phần nào là **partition/load balancing**. Tại sao không thể chỉ đặt chín worker vào cùng một consumer group rồi cho rằng cả ba dịch vụ đều sẽ thấy mọi đơn?

### Bài 2: chia sẻ hay sao chép?

Nguồn gửi một `byte[]` 2 MiB cho hai nhánh. Nhánh A tính checksum, nhánh B chỉnh sửa ảnh trực tiếp. Hai nhánh có thể chạy đồng thời trên cùng `byte[]` không? Nêu hai cách thực hiện đúng, trong đó có một cách vẫn cho phép chạy đồng thời.

### Bài 3: ghép kết quả lệch thứ tự

Nút `Price` lần lượt phát:

```text
(O-11, 90000), (O-12, 50000)
```

Nút `Risk` phát:

```text
(O-12, OK), (O-11, REVIEW)
```

Nếu dùng join theo `orderId`, hãy viết hai kết quả. Nếu join theo **thứ tự đến**, có thể phát sinh sai sót nào?

### Bài 4: chênh lệch tốc độ và bộ nhớ

Nguồn broadcast **900 event/giây** cho hai nhánh; nhánh A xử lý được 1.100 event/giây, B chỉ xử lý 600 event/giây. Mỗi event có payload 4 KiB. Giả sử tốc độ giữ nguyên, nhánh B không bỏ sự kiện và không bị backpressure trong 20 giây:

1. Backlog của B tăng khoảng bao nhiêu phần tử?
2. Payload tồn đọng của B khoảng bao nhiêu MiB, chưa kể overhead?
3. Đưa ra ba phương án thiết kế để vận hành dài hạn và đánh đổi của từng phương án.

### Bài 5: lỗi một nhánh

Sự kiện `PaymentSettled` được broadcast đến nhánh A cập nhật database và nhánh B gửi email. A đã commit, B lỗi mạng. Hệ thống phát lại toàn bộ sự kiện.

1. Vì sao A có thể ghi trùng nếu không được bảo vệ?
2. Cần đặt idempotency key ở những điểm nào?
3. Nếu yêu cầu nghiệp vụ cho phép email trễ, có nhất thiết phải chặn việc xác nhận thanh toán cho tới khi email được gửi thành công không?

### Đáp án tham khảo

- **Bài 1:** Broadcast một sự kiện cho ba nhóm nghiệp vụ khác nhau; trong mỗi nhóm, ba worker chia tải theo partition/khóa. Nếu tất cả chín worker cùng một nhóm chia tải, mỗi thông điệp thường chỉ được một đơn vị trong nhóm xử lý, nên không đảm bảo từng nghiệp vụ đều nhận mọi sự kiện.
- **Bài 2:** Không nên cho nhánh B sửa mảng trong khi A đọc cùng dữ liệu. Có thể (a) sao chép payload cho B và giữ bản gốc để A đọc song song, hoặc (b) cho A hoàn tất rồi chuyển ownership độc quyền của buffer gốc cho B, chấp nhận lịch tuần tự cho hai thao tác này.
- **Bài 3:** Ghép đúng: `(O-11, 90000, REVIEW)` và `(O-12, 50000, OK)`. Ghép theo thứ tự đến có thể lấy `Price(O-11)` với `Risk(O-12)` và ngược lại, làm ra quyết định sai.
- **Bài 4:** B tồn thêm `(900-600)×20 = 6.000` phần tử, tương đương `6.000×4 KiB ≈ 23,44 MiB` payload. Có thể (a) điều tiết source theo B, giảm throughput chung; (b) tăng năng lực B, tốn tài nguyên; (c) dùng durable log tách nhịp, nhưng cần retention và xử lý consumer lag. Chỉ tăng buffer RAM không giải quyết chênh lệch tốc độ kéo dài.
- **Bài 5:** A có thể ghi lại cùng một tác động nếu dùng kiểu insert/cộng dồn không kiểm soát. Nên dùng khóa giao dịch/sự kiện ổn định cho A và khóa email theo `(eventId, notificationType)` cho B, bảo đảm xử lý lặp an toàn theo phạm vi từng sink. Nếu email được phép xử lý bất đồng bộ, có thể xác nhận thanh toán sau khi phần bắt buộc commit và ghi công việc gửi email bền vững, rồi retry B độc lập.

## Tổng kết

**Fan-out** đưa cùng một dữ liệu logic đến nhiều nhánh để các phép xử lý độc lập có thể sử dụng thông tin chung. Thiết kế đúng đòi hỏi phân biệt **broadcast với chia tải**, **nhân bản logic với copy vùng nhớ**, **các nhánh độc lập với các nhánh cần fan-in**, và **phát thông điệp với hoàn tất tác dụng phụ**. Khi mở rộng sang nhiều phần tử, nhiều subscriber hoặc nhiều máy, cần quy tắc tag/correlation, ownership, giới hạn queue, backpressure, khôi phục và idempotency. Những nguyên tắc này áp dụng được từ DAG `CompletableFuture` cho một lượt tính đến các pipeline Reactive Streams và hệ thống dataflow phân tán.
