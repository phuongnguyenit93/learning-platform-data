# Chọn mô hình dataflow theo yêu cầu phân tích và thực thi

> **Câu hỏi thiết kế:** Với một hệ thống xử lý theo đồ thị dữ liệu, ta cần biết **điều gì có thể kiểm chứng trước khi chạy** và **điều gì phải quyết định khi dữ liệu thực tế xuất hiện**. Mô hình dataflow phù hợp phụ thuộc vào nhịp phát/tiêu thụ dữ liệu, độ động của đồ thị, cách lập lịch, yêu cầu bộ nhớ, thứ tự, trạng thái và môi trường vận hành.

Bài học thuộc chương **Các mô hình dataflow** của module **DATAFLOW_PROGRAMMING**. Phạm vi của module bao gồm đồ thị phụ thuộc, pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và các cách hiện thực bằng Java `CompletableFuture` hoặc Reactive Streams. Ở đây, trọng tâm là **chọn mô hình** theo những thuộc tính hệ thống cần phân tích và bảo đảm, thay vì chỉ chọn API quen thuộc.

## 1. Từ đồ thị giống nhau đến các cách thực thi khác nhau

Xét một pipeline ba bước:

~~~mermaid
flowchart LR
    S["Nguồn dữ liệu"] --> A["Tiền xử lý"]
    A --> B["Biến đổi"]
    B --> C["Phát kết quả"]
~~~

Hình dạng đồ thị giống nhau nhưng yêu cầu thực thi có thể rất khác:

- Xử lý **tín hiệu âm thanh**: mỗi lần biến đổi nhận đúng 256 mẫu, tạo đúng 256 mẫu, lặp theo chu kỳ; cần tính trước bộ đệm và khả năng đáp ứng thời gian thực.
- Xử lý **ảnh đầu vào không đều**: có ảnh cần tách 0 đối tượng, có ảnh tách 15 đối tượng; số phần tử trên cạnh phụ thuộc nội dung ảnh.
- Xử lý **ETL hằng đêm**: mỗi nút là một job hữu hạn; nút sau chờ job trước thành công.
- Xử lý **sự kiện đơn hàng liên tục**: nguồn có thể phát nhanh hơn đích; cần backpressure, trạng thái theo khóa và chính sách dữ liệu đến muộn.

Cùng khái niệm **nút** và **cạnh** không đủ để xác định scheduler, bộ đệm, xử lý lỗi hay kết quả phân tích tĩnh. Ta cần biết **ngữ nghĩa của mô hình**.

Sau bài học, người học có thể:

1. Phân biệt các họ mô hình **Synchronous Dataflow (SDF)**, **Cyclo-Static Dataflow (CSDF)**, **Dynamic Dataflow (DDF)**, **Kahn Process Networks (KPN)**, **task DAG** và **reactive/streaming dataflow**.
2. Giải thích mô hình nào cho phép phân tích tĩnh số lần kích hoạt, nhu cầu bộ đệm hoặc thứ tự chạy, và trong điều kiện nào.
3. Lựa chọn mô hình theo đặc trưng bài toán: tốc độ cố định, phân nhánh phụ thuộc dữ liệu, workflow hữu hạn hay stream liên tục.
4. Đọc một ví dụ phương trình cân bằng token và lập lịch SDF hợp lệ.
5. Nhận diện phần bảo đảm của **mô hình**, phần trách nhiệm của **runtime** và phần phải tự thiết kế trong ứng dụng.

## 2. Sáu trục quyết định trước khi chọn mô hình

Thay vì bắt đầu bằng tên framework, hãy trả lời các câu hỏi:

| Trục quyết định | Câu hỏi cần trả lời | Tác động khi chọn mô hình |
| --- | --- | --- |
| **Tốc độ token** | Mỗi lần một nút chạy, nó tiêu thụ/phát số phần tử cố định, có chu kỳ hay phụ thuộc dữ liệu? | Ảnh hưởng trực tiếp khả năng lập lịch/phân tích bộ đệm trước khi chạy |
| **Cấu trúc đồ thị** | Nút/cạnh đã biết sẵn hay có thể thêm/bớt theo dữ liệu? | Quyết định khả năng phân tích tĩnh và chi phí điều phối |
| **Vòng đời** | Đồ thị chạy một lần đến kết thúc hay xử lý dữ liệu vô hạn? | Phân biệt task DAG hữu hạn với pipeline streaming |
| **Yêu cầu phân tích** | Cần chứng minh không deadlock, có bộ đệm hữu hạn, đáp ứng deadline? | Ưu tiên mô hình có đặc tính đủ đều đặn để phân tích |
| **Ngữ nghĩa kết quả** | Có yêu cầu tính xác định, thứ tự theo khóa, xử lý vòng phản hồi? | Ảnh hưởng quy tắc đọc kênh, state và scheduler |
| **Môi trường thực thi** | Một máy, nhiều thread, cluster; dữ liệu đến nhanh/chậm thế nào? | Cần xét demand, backpressure, checkpoint, phục hồi, truyền mạng |

**Hai lưu ý nền tảng:**

- **Mô hình tính toán** và **framework hiện thực** là hai tầng khác nhau. `CompletableFuture` giúp dựng đồ thị phụ thuộc tác vụ; Project Reactor giúp làm việc với luồng dữ liệu; cả hai không tự biến mọi chương trình thành SDF hay KPN.
- Các nhóm dưới đây được đặt cạnh nhau để **phục vụ quyết định thiết kế**; chúng **không tạo thành một hệ phân loại loại trừ nhau hoàn toàn**. Ví dụ một workflow DAG có thể chứa bên trong một nhánh xử lý streaming, hoặc một actor SDF có thể chạy trên scheduler phân tán.

## 3. Synchronous Dataflow (SDF): tốc độ cố định, thuận lợi cho phân tích tĩnh

### 3.1. Ngữ nghĩa của SDF

Trong **Synchronous Dataflow**, mỗi lần một actor (nút) kích hoạt, số lượng token nó **tiêu thụ trên từng cổng vào** và **sinh ra trên từng cổng ra** được khai báo là **cố định**. Từ các tỷ lệ này và cấu trúc đồ thị, ta có thể tính quan hệ cân bằng token và tìm lịch thực thi lặp lại.

Từ “synchronous” ở đây chỉ tính **đồng bộ theo tỷ lệ token/mô hình**, **không** có nghĩa mọi actor phải chạy cùng một thời điểm trên đồng hồ thực.

Ví dụ:

~~~mermaid
flowchart LR
    A["Actor A<br/>mỗi lần phát 2 token"] -->|"2 phát / 3 nhận"| B["Actor B<br/>mỗi lần nhận 3 token"]
~~~

Giả sử một cạnh duy nhất:

- Mỗi lần **A** chạy, A phát **2 token**.
- Mỗi lần **B** chạy, B tiêu thụ **3 token**.
- Cạnh ban đầu có **0 token**; B chỉ có thể chạy khi có đủ 3 token.
- Các actor có đủ dữ liệu nguồn/sink cần thiết để thực hiện các lần kích hoạt dự kiến.

Gọi `q_A`, `q_B` là số lần kích hoạt trong **một chu kỳ trạng thái ổn định**, ta cần cân bằng:

\[
2q_A=3q_B.
\]

Nghiệm nguyên dương nhỏ nhất là:

\[
q_A=3,\qquad q_B=2.
\]

Nghĩa là trong một chu kỳ cân bằng, **A chạy ba lần** và **B chạy hai lần**; tổng 6 token được phát và tiêu thụ. Đây gọi là **repetition vector**.

### 3.2. Lập lịch và bộ đệm từ tỷ lệ token

Một lịch tuần tự hợp lệ cho ví dụ trên là:

~~~text
A → A → B → A → B
~~~

Kiểm tra token trên cạnh:

| Bước | Actor chạy | Số token trước | Phát/tiêu thụ | Số token sau |
| --- | --- | ---: | ---: | ---: |
| 1 | A | 0 | +2 | 2 |
| 2 | A | 2 | +2 | 4 |
| 3 | B | 4 | −3 | 1 |
| 4 | A | 1 | +2 | 3 |
| 5 | B | 3 | −3 | 0 |

Trong **lịch tuần tự minh họa này**, bộ đệm kênh cần chứa tối đa **4 token**. Lịch `A → A → A → B → B` cũng hợp lệ nhưng đạt đỉnh **6 token**. Việc chọn lịch ảnh hưởng trực tiếp nhu cầu bộ nhớ ngay cả khi vector cân bằng như nhau.

Phân tích SDF có thể giúp:

- Tính số lần kích hoạt tương đối để không tích lũy token vô hạn theo mỗi chu kỳ.
- Tìm lịch tuần tự/chu kỳ khả thi dưới các điều kiện thích hợp.
- Ước lượng hoặc tối ưu dung lượng bộ đệm theo lịch.
- Phân tích throughput, tính nhịp và cơ hội song song khi biết chi phí actor.

**Giới hạn quan trọng:** Có nghiệm cân bằng token **chưa đủ** để kết luận một đồ thị bất kỳ chạy được mà không deadlock. Cần xét topology, chu trình phản hồi, token khởi tạo, điều kiện sẵn sàng và giả định về actor. Việc chứng minh có lịch hữu hạn và bộ đệm đủ phải kiểm tra toàn đồ thị theo mô hình cụ thể.

### 3.3. Khi nào nên chọn SDF?

SDF phù hợp với **xử lý tín hiệu số (DSP)**, bộ lọc ảnh, xử lý audio/video, pipeline phần cứng hoặc hệ thống nhúng, khi tỷ lệ dữ liệu giữa các actor **dự đoán được** và cần phân tích lịch/bộ nhớ trước khi chạy.

SDF kém phù hợp nếu một actor có thể sinh 0 hoặc 100 bản ghi chỉ vì dữ liệu đầu vào khác nhau mà không có cách mô hình hóa tỷ lệ cố định phù hợp.

## 4. Cyclo-Static Dataflow (CSDF): tỷ lệ thay đổi theo chu kỳ đã biết

**CSDF** mở rộng SDF bằng cách cho mỗi actor có **nhiều pha**, với tốc độ tiêu thụ/phát token có thể thay đổi qua các pha nhưng **mẫu thay đổi lặp lại theo chu kỳ cố định**.

Ví dụ một actor A có các pha:

~~~text
Pha 1: phát 1 token
Pha 2: phát 2 token
Lặp lại: 1, 2, 1, 2, ...
~~~

Actor B nhận **3 token** mỗi lần. Sau một chu kỳ gồm hai lần kích hoạt A, tổng token A phát là 3, đủ cho một lần B chạy:

~~~text
A(pha 1) → A(pha 2) → B → lặp lại
     +1         +2       −3
~~~

CSDF vẫn cung cấp cấu trúc định kỳ để tính số lần chạy, bộ đệm và lịch theo pha. So với SDF, mô hình diễn đạt tự nhiên hơn các thao tác có nhịp **đã biết theo mẫu**, chẳng hạn xử lý block có giai đoạn đầu/giữa/cuối được lặp theo khuôn.

**Phân biệt:** Nếu actor chọn pha theo giá trị bất kỳ của dữ liệu đầu vào, thứ tự pha không còn là một chu kỳ tĩnh dự đoán được thì không thể chỉ dựa vào CSDF để phân tích như ví dụ. Khi đó cần mô hình động hơn hoặc đặt thêm giả định giới hạn.

## 5. Dynamic Dataflow (DDF): tốc độ và nhánh phụ thuộc dữ liệu

### 5.1. Khi actor quyết định theo nội dung token

Trong **Dynamic Dataflow**, số token được tiêu thụ/phát hoặc nhánh hoạt động có thể phụ thuộc **giá trị dữ liệu hay trạng thái lúc chạy**. Việc actor có thể kích hoạt và phát ra bao nhiêu token không nhất thiết xác định bằng một tỷ lệ cố định trước khi thực thi.

Ví dụ một bộ phân loại sự kiện:

~~~mermaid
flowchart LR
    S["Sự kiện"] --> C{"Kiểu dữ liệu?"}
    C -->|"Hợp lệ"| V["Xử lý tiếp"]
    C -->|"Không hợp lệ"| E["Ghi lỗi"]
    V --> R["Kết quả"]
~~~

Mỗi sự kiện có thể đi qua một nhánh khác nhau; số kết quả trên từng cạnh phụ thuộc dữ liệu. Với mô hình tổng quát hơn, một actor có thể đọc nhiều token theo điều kiện để giải quyết một bản ghi.

**Ưu điểm:**

- Mô hình hóa điều kiện, vòng lặp phụ thuộc dữ liệu, các pipeline có số phần tử thay đổi.
- Diễn đạt phù hợp xử lý sự kiện, parser, quy trình lọc/định tuyến và các thuật toán có luồng điều khiển phụ thuộc dữ liệu.
- Runtime quyết định node nào sẵn sàng khi đủ dữ liệu thực tế.

**Đánh đổi:**

- Khó suy ra số lần kích hoạt và lượng bộ đệm tối đa chỉ từ đồ thị/tỷ lệ tĩnh.
- Phân tích deadlock, throughput, lịch chạy hoặc tính xác định có thể khó hơn; trong mô hình đủ tổng quát, một số câu hỏi không có thuật toán giải quyết cho mọi chương trình.
- Phải thiết kế giới hạn tài nguyên, fairness, backpressure, giám sát trạng thái và xử lý dữ liệu bất thường.

**Không nên kết luận** rằng mọi đồ thị DDF đều phi xác định. Kết quả có thể vẫn xác định nếu các actor, quy tắc lựa chọn và điều kiện đồng bộ được xác định chặt chẽ. **Độ động của tốc độ** khác với **tính phi xác định của kết quả**.

### 5.2. Tỷ lệ có giới hạn nhưng chưa biết chính xác

Một actor đọc một ảnh và sinh từ **0 đến 20 kết quả**. Ta có thể biết giới hạn số kết quả mỗi lần xử lý nhưng chưa có một tỷ lệ cố định. Các phân tích gần đúng theo **worst-case** vẫn hữu ích, song không thay cho lịch tĩnh SDF dựa trên tỷ lệ đúng cho mọi lần kích hoạt.

## 6. Kahn Process Networks (KPN): mạng tiến trình, kênh FIFO và tính xác định

**Kahn Process Networks** mô tả một mạng các **process tuần tự** giao tiếp qua các kênh **FIFO**. Trong mô hình lý thuyết điển hình:

- Mỗi kênh là FIFO và được coi là **không giới hạn dung lượng**.
- **Đọc chặn (blocking read)**: process cần token từ kênh rỗng phải đợi.
- Ghi lên kênh không bị chặn do dung lượng kênh trong mô hình lý tưởng.
- Mỗi process **deterministic** và không quan sát “kênh nào có dữ liệu trước” qua một phép chọn không xác định.

Với những điều kiện trên, KPN có đặc tính quan trọng: **dòng kết quả được xác định bởi dòng đầu vào**, không phụ thuộc cách scheduler xen kẽ các process. Điều này hữu ích khi cần tái lập kết quả dù các tiến trình có thể chạy đồng thời.

~~~mermaid
flowchart LR
    I["Dòng đầu vào"] --> P["Process P"]
    P -->|"FIFO"| Q["Process Q"]
    P -->|"FIFO"| R["Process R"]
    Q --> M["Process tổng hợp"]
    R --> M
~~~

**Điểm cần chú ý:** KPN lý thuyết cho phép FIFO không giới hạn nhằm giữ ngữ nghĩa. Máy thật có bộ nhớ hữu hạn. Khi thay bằng kênh có **buffer hữu hạn và blocking write**, hành vi chờ và nguy cơ deadlock có thể thay đổi; cần chứng minh/chọn giới hạn bộ đệm và chiến lược lập lịch phù hợp. Không thể chỉ nói “KPN luôn có bộ đệm hữu hạn” hay “mọi cấu hình hữu hạn đều giữ nguyên tính tiến triển”.

KPN hữu ích khi cần diễn đạt **mạng các process streaming ổn định** và quan tâm mạnh đến **tính xác định** dưới các quy tắc đọc FIFO. KPN **không** tự mang đến static schedule như SDF; lượng dữ liệu/chi phí xử lý từng process có thể phức tạp.

## 7. Task DAG và workflow: một đồ thị tác vụ hữu hạn

Không phải hệ thống nào cũng cần actor liên tục tiêu thụ token. Trong **task DAG**, mỗi nút biểu diễn một **tác vụ hữu hạn**, cạnh biểu diễn điều kiện phụ thuộc trước khi bắt đầu hoặc hoàn thành một tác vụ khác.

~~~mermaid
flowchart TD
    A["Nạp dữ liệu"] --> B["Kiểm tra schema"]
    B --> C["Tính báo cáo theo vùng"]
    B --> D["Tính báo cáo theo sản phẩm"]
    C --> E["Kết hợp kết quả"]
    D --> E
    E --> F["Xuất báo cáo"]
~~~

Với DAG trên:

- **C** và **D** phụ thuộc **B** nhưng không phụ thuộc lẫn nhau, nên có thể chạy đồng thời.
- **E** chỉ sẵn sàng khi C và D đã đạt trạng thái cần thiết.
- Scheduler chọn tác vụ đã sẵn sàng và có tài nguyên, có thể thực hiện retry hoặc phân phát lên worker khác theo quy tắc runtime.
- **Topological order** mô tả một thứ tự hợp lệ theo phụ thuộc; nó **không** buộc mọi tác vụ chạy tuần tự.

**Dùng khi:** job ETL/batch, xây dựng phần mềm, tính báo cáo, pipeline huấn luyện ML, API tổng hợp nhiều lời gọi, workflow xử lý hồ sơ hoặc nghiệp vụ có điểm kết thúc rõ ràng.

Task DAG không tự đưa ra tỷ lệ token cho mỗi cạnh và không tự chứng minh bộ đệm streaming. Việc chạy lại task, bảo toàn side effect, checkpoint/khôi phục hoặc exactly-once đều phụ thuộc hệ thống điều phối và thiết kế ứng dụng.

### 7.1. Liên hệ với Java CompletableFuture

`CompletableFuture` cho phép biểu diễn **một giá trị sẽ có trong tương lai** và các quan hệ phụ thuộc giữa tác vụ. Đó là cách hiện thực tự nhiên cho đồ thị hữu hạn quy mô nhỏ:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class BatchQuoteDAG {
    record Order(String id, int subtotal, boolean domestic) {}
    record Quote(String id, int total) {}

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        try {
            Order input = new Order("O-17", 500_000, true);

            // Nút nguồn: xác thực trước khi mở hai nhánh.
            CompletableFuture<Order> validated =
                CompletableFuture.supplyAsync(
                    () -> validate(input), executor);

            // Hai tác vụ độc lập cùng cần validated.
            CompletableFuture<Integer> discounted =
                validated.thenApplyAsync(
                    order -> order.subtotal() * 9 / 10, executor);

            CompletableFuture<Integer> shipping =
                validated.thenApplyAsync(
                    order -> order.domestic() ? 20_000 : 50_000,
                    executor);

            // Điểm hợp đợi đủ hai kết quả.
            CompletableFuture<Quote> quote =
                discounted.thenCombine(shipping,
                    (price, fee) -> new Quote(input.id(), price + fee));

            System.out.println(quote.join());
            // Quote[id=O-17, total=470000]
        } finally {
            executor.shutdown();
        }
    }

    static Order validate(Order order) {
        if (order.id().isBlank() || order.subtotal() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        return order;
    }
}
~~~

Từ đồ thị, ta biết `validated` phải thành công trước hai nhánh; `thenCombine` chờ hai nhánh. Ta **không** biết nhánh nào hoàn thành trước hoặc chúng có chạy đúng cùng lúc hay không. Ví dụ dùng `int` cho số tiền minh họa; hệ thống tiền tệ thật cần kiểu dữ liệu và quy tắc làm tròn thích hợp.

`CompletableFuture` không có giao thức demand/backpressure cho dòng nhiều phần tử. Nếu các tác vụ chạy trên I/O lâu, cần lựa chọn executor và giới hạn đồng thời để tránh quá tải.

## 8. Streaming / reactive dataflow: luồng liên tục và phản ứng theo nhu cầu

Trong streaming, nút xử lý **nhiều phần tử qua thời gian**, thường với các toán tử map, filter, flatMap, merge, zip, window, group hoặc join theo khóa. Đồ thị có thể tồn tại rất lâu và các nút chạy liên tục thay vì hoàn tất từng lần như task DAG.

~~~mermaid
flowchart LR
    S["Nguồn sự kiện liên tục"] --> F["Filter"]
    F --> G["Group theo customerId"]
    G --> W["Tổng hợp theo cửa sổ"]
    W --> O["Cảnh báo/Dashboard"]
~~~

**Đặc trưng cần thiết kế:**

- **Lưu lượng:** tốc độ nguồn có thể thay đổi; consumer có thể chậm hơn.
- **Backpressure:** nếu giao thức hỗ trợ, consumer báo số lượng phần tử muốn nhận thêm.
- **State:** window, join hoặc tổng hợp theo khóa cần lưu trạng thái, đôi khi phải checkpoint.
- **Thứ tự:** thứ tự mỗi partition và thứ tự hoàn thành nhiều tác vụ có thể khác nhau.
- **Thời gian:** event time, processing time, watermark và chính sách sự kiện đến muộn.
- **Khả năng phục hồi:** retry, replay, idempotency và lưu trữ trạng thái bền vững.

Trong **Reactive Streams**, `Publisher` phát tín hiệu tới `Subscriber` qua một `Subscription`. `Subscription.request(n)` biểu thị **n phần tử được phép nhận thêm theo demand**, **không** phải `n` phần tử mỗi giây. Mức kiểm soát tải thực tế còn phụ thuộc publisher, toán tử và nguồn bên ngoài.

### 8.1. Ví dụ Reactor minh họa mô hình

Ví dụ Java với thư viện **Project Reactor** (cần dependency `reactor-core`):

~~~java
import reactor.core.publisher.Flux;

Flux<Integer> source = Flux.range(1, 12);

Flux<Integer> pipeline = source
    .filter(n -> n % 2 == 0) // Số phần tử đầu ra phụ thuộc dữ liệu.
    .map(n -> n * 10);

pipeline.subscribe(System.out::println);
// In: 20, 40, 60, 80, 100, 120
~~~

Đây là ví dụ xử lý stream theo dạng reactive, nhưng nguồn `Flux.range` là **hữu hạn và đồng bộ**, chỉ để quan sát toán tử. Dùng `Flux.interval` hoặc nguồn sự kiện I/O mới minh họa luồng kéo dài. Chỉ viết DSL `Flux` cũng **không đủ** để tuyên bố pipeline có ngữ nghĩa DDF cổ điển hoặc những đặc tính chứng minh cụ thể của KPN.

Vì `filter` có thể phát 0 hoặc 1 kết quả cho mỗi phần tử theo dữ liệu, không thể xem cặp `filter → map` là một đồ thị SDF đơn giản với tỷ lệ phát cố định 1:1 trên mọi cạnh. Nếu cần phân tích tĩnh, phải chọn một mô hình biểu đạt điều kiện hoặc đưa ra giới hạn bổ sung.

### 8.2. Reactive Streams và phân tán không đồng nghĩa

Một pipeline Reactor có thể chạy hoàn toàn trong **một process**; một hệ thống streaming phân tán cần thêm partition, truyền dữ liệu qua mạng, trạng thái và checkpoint. Ngược lại, scheduler cluster không tự biến một DAG batch thành pipeline reactive. **Cơ chế thực thi** và **mô hình dữ liệu** phải được xem xét riêng.

## 9. Bảng so sánh khả năng phân tích và thực thi

Bảng này mô tả **đặc trưng thường gặp**, không phải lời hứa của mọi framework hay mọi cấu hình:

| Mô hình | Tỷ lệ token / vòng đời | Lập lịch | Khả năng phân tích trước khi chạy | Thách thức chính |
| --- | --- | --- | --- | --- |
| **SDF** | Số token cố định mỗi lần actor kích hoạt | Có thể lập lịch tĩnh/chu kỳ khi đồ thị khả thi | Cân bằng tốc độ, repetition vector, bộ đệm/lịch trong phạm vi giả định | Chu trình, token ban đầu, actor bị phụ thuộc dữ liệu |
| **CSDF** | Tốc độ thay đổi theo pha nhưng mẫu lặp biết trước | Có thể phân tích theo chu kỳ pha | Phân tích lịch/bộ đệm nhờ mẫu hữu hạn | Độ phức tạp trạng thái pha; không hợp nhánh tùy ý |
| **DDF** | Tốc độ/nhánh phụ thuộc dữ liệu | Thường quyết định sẵn sàng lúc chạy | Nhiều thuộc tính khó kiểm tra tổng quát bằng phân tích tĩnh | Buffer, deadlock, lịch động, dữ liệu bất thường |
| **KPN** | Process đọc/ghi FIFO nhiều phần tử | Lập lịch các process đang có thể tiến triển | Tính xác định đầu ra trong giả định KPN chuẩn | Kênh vô hạn là lý tưởng; chặn và bộ nhớ hữu hạn |
| **Task DAG** | Tác vụ hữu hạn có phụ thuộc | Topological readiness, chọn worker theo tài nguyên | Đường phụ thuộc/critical path; phân tích nếu biết thời lượng | Retry, side effect, state và tài nguyên |
| **Streaming/reactive** | Luồng nhiều phần tử, có thể vô hạn | Lập lịch theo sự kiện/demand/scheduler | Có thể phân tích một số giới hạn đã cấu hình; không mặc định có lịch tĩnh | Backpressure, trạng thái, thứ tự, window, phục hồi |

**Tính xác định (determinism)** cần được đánh giá cẩn thận. Một sơ đồ có thể được lập lịch tĩnh nhưng kết quả vẫn bị ảnh hưởng bởi các actor có side effect, dữ liệu đầu vào thay đổi hoặc lỗi hệ thống. KPN có đặc tính xác định trong những điều kiện mạnh; DDF hay streaming không tự động phi xác định. Đừng đồng nhất “chạy đồng thời” với “không xác định”.

## 10. Một quy trình chọn mô hình thực tế

~~~mermaid
flowchart TD
    A["Bài toán dataflow"] --> B{"Dữ liệu/tác vụ hữu hạn, có điểm kết thúc rõ?"}
    B -->|"Có; phụ thuộc tác vụ"| T["Task DAG / CompletableFuture"]
    B -->|"Không; cần xử lý stream"| C{"Tỷ lệ consume/produce đã biết cố định?"}
    C -->|"Có"| S["Ưu tiên xem xét SDF"]
    C -->|"Theo chu kỳ đã biết"| CS["Xem xét CSDF"]
    C -->|"Phụ thuộc dữ liệu"| D{"Cần ngữ nghĩa nào?"}
    D -->|"Quyết định bằng token/nhánh động"| DD["DDF / mô hình actor động"]
    D -->|"Mạng process + FIFO + blocking reads"| K["Xem xét KPN"]
    D -->|"Luồng sự kiện, nhu cầu, window, state"| R["Streaming / Reactive Streams"]
    T --> V["Kiểm tra tính đúng, tài nguyên và lỗi"]
    S --> V
    CS --> V
    DD --> V
    K --> V
    R --> V
~~~

Sơ đồ là **gợi ý phân loại ưu tiên**, không phải cây quyết định mang tính loại trừ. Ví dụ một hệ thống SDF cũng là streaming theo nghĩa xử lý chuỗi token; một mô hình actor động có thể dùng Reactive Streams làm runtime. Trước khi chốt, hãy xét bốn bước:

1. **Nêu rõ hợp đồng đầu ra.** Kết quả cần chính xác theo khóa, theo thứ tự, theo cửa sổ thời gian hay chỉ cần tổng hợp khi đủ nhánh?
2. **Ghi lại giới hạn nguồn dữ liệu.** Mỗi lần xử lý sinh bao nhiêu phần tử? Có lặp, mất dữ liệu, đến muộn hay thay đổi tải không?
3. **Đặt mục tiêu phân tích.** Cần chứng minh giới hạn bộ nhớ/deadlock trước khi triển khai hay chỉ cần giám sát/giới hạn lúc runtime?
4. **Chọn thực thi phù hợp.** Lịch tĩnh/chu kỳ, executor cho DAG, scheduler actor, streaming runtime; sau đó kiểm tra lỗi, timeout, backpressure và khả năng phục hồi.

### Ma trận chọn nhanh theo tình huống

| Tình huống | Hướng chọn ban đầu | Vì sao |
| --- | --- | --- |
| Chuỗi bộ lọc âm thanh có tỷ lệ mẫu cố định, RAM hạn chế | **SDF** | Phân tích repetition vector và bộ đệm theo lịch trước khi chạy |
| Encoder xử lý theo các pha cố định lặp lại | **CSDF** | Mẫu tốc độ thay đổi nhưng có chu kỳ biết trước |
| Parser đầu vào có thể phát 0–N token tùy nội dung | **DDF / mô hình dynamic** | Tỷ lệ token dữ liệu quyết định khi chạy |
| Nhiều process streaming deterministic với FIFO blocking read | **KPN**, nếu phù hợp giả định | Quan tâm kết quả không lệ thuộc xen kẽ lịch chạy |
| Tạo báo cáo đêm qua các job phụ thuộc, có kết thúc | **Task DAG** | Scheduler theo phụ thuộc tác vụ và trạng thái hoàn thành |
| API gọi song song 3 dịch vụ rồi tổng hợp kết quả | **Task DAG + CompletableFuture** | Một tập kết quả hữu hạn với fan-out/fan-in rõ |
| Sự kiện IoT liên tục, cần cảnh báo theo cửa sổ | **Streaming/reactive** | Backpressure, state, window, event time |
| Streaming phân tán, join theo `orderId`, có retry | **Streaming runtime + keyed state** | Cần correlation, timeout, state bền vững và chính sách replay |

## 11. Một bài toán, ba phương án và đánh đổi

Giả sử cần xử lý dữ liệu từ một thiết bị cảm biến với tần suất dự kiến 1.000 mẫu/giây, tính trung bình và phát cảnh báo.

**Phương án A: dữ liệu đều, khối cố định**

Nếu cứ đúng 100 mẫu đầu vào tạo một kết quả trung bình, quan hệ tiêu thụ/phát có thể được mô hình hóa bằng tỷ lệ cố định **100:1**. SDF là ứng viên tốt nếu nguồn, các actor và điều kiện realtime tuân theo hợp đồng cố định. Có thể phân tích lượng token, nhịp và buffer.

**Phương án B: báo lỗi thay đổi độ dài đầu ra**

Nếu cứ gặp mẫu bất thường thì actor có thể sinh thêm nhiều bản ghi chẩn đoán, tỷ lệ phát đầu ra của actor đó không còn cố định. Có thể tách thành **một nhánh xử lý cố định** cho đường dữ liệu chính và **một nhánh động** cho cảnh báo; tránh kéo toàn bộ pipeline vào mô hình khó phân tích khi không cần thiết.

**Phương án C: dữ liệu đến theo mạng, có trễ và đến muộn**

Nếu cảm biến truyền qua mạng với tần suất thất thường, việc tính trung bình theo **cửa sổ thời gian thực** cần lựa chọn timestamp, watermark, cách xử lý bản ghi đến muộn và chính sách quá tải. Một streaming runtime theo event time phù hợp hơn cách chỉ đếm đủ 100 phần tử nếu yêu cầu nghiệp vụ là “trung bình trong mỗi giây thực tế”.

Cách tổ chức **lai** là hợp lệ: nội bộ một operator có thể dùng thuật toán tính theo block cố định, trong khi toàn bộ hệ thống bao quanh dùng streaming cho dữ liệu không ổn định.

## 12. Các bẫy khi chọn mô hình

| Nhận định sai | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Đồ thị có cạnh là SDF” | SDF còn yêu cầu tỷ lệ token cố định trên từng cổng | Xác định consumption/production rate trước |
| “SDF luôn chạy được vì giải được phương trình cân bằng” | Chu trình, thiếu token khởi tạo hoặc deadlock vẫn có thể xảy ra | Kiểm tra lịch khả thi và trạng thái khởi tạo |
| “CSDF là DDF vì tốc độ thay đổi” | CSDF có mẫu thay đổi theo chu kỳ **biết trước** | Phân biệt pha định kỳ với nhánh quyết định bởi dữ liệu |
| “KPN bảo đảm RAM hữu hạn” | Kênh lý thuyết không giới hạn | Phân tích thực thi với giới hạn bộ đệm và khả năng chặn |
| “DDF luôn cho kết quả ngẫu nhiên” | Tốc độ động không tất yếu làm kết quả phi xác định | Xét actor, thứ tự và chính sách chọn input |
| “DAG nghĩa là không chạy song song” | Các nút không có quan hệ phụ thuộc có thể chạy đồng thời | Lập lịch theo tập tác vụ sẵn sàng |
| “Reactive Streams tự xử lý mọi quá tải” | Nguồn không tôn trọng demand vẫn có thể đẩy dữ liệu nhanh | Xem xét bounded buffer, drop, queue, overload policy |
| “Chạy phân tán tức là exactly-once” | Retry/replay có thể xử lý lặp hoặc tạo side effect lặp | Thiết kế idempotency, state/checkpoint và giao dịch |
| “Dùng một mô hình cho mọi node” | Các phần có yêu cầu phân tích khác nhau | Chia phần tĩnh/động và thiết kế ranh giới rõ |

### Tiêu chí đánh giá sau khi chọn

Dù mô hình nào được chọn, một bản thiết kế có thể kiểm chứng nên ghi được:

- **Mỗi actor/task** cần input nào, phát output gì, chạy khi nào.
- **Mỗi cạnh/kênh** có giới hạn bộ đệm, thứ tự, retry và trách nhiệm quản lý vòng đời ra sao.
- **Lịch chạy** do người thiết kế xác định trước hay runtime quyết định; độ song song bị giới hạn ở đâu.
- **Khi lỗi hoặc chậm** thì hệ thống retry, fallback, hủy, chặn upstream hay bỏ dữ liệu theo quy tắc nào.
- **Thuộc tính cần đo**: throughput, end-to-end latency, queue depth, memory, backlog, số lần retry, tính đúng theo khóa và yêu cầu deadline.

## 13. Bài tập thực hành: chọn mô hình và giải thích lựa chọn

Một nhóm đang xây dựng ba thành phần:

**Hệ thống X:** xử lý luồng ảnh từ camera. Mỗi 1 frame đầu vào sinh đúng 1 frame đã lọc; phần chuyển đổi màu của mỗi frame có số điểm ảnh và kích thước cố định, cần ước lượng RAM từ trước.

**Hệ thống Y:** phân tích văn bản. Mỗi đoạn có thể chứa 0–N thực thể; pipeline tiếp tục xử lý từng thực thể được nhận diện và trả danh sách kết quả.

**Hệ thống Z:** mỗi đêm chạy ba job: lấy dữ liệu CRM, lấy dữ liệu hóa đơn, ghép hai dataset thành báo cáo. Hai job đầu độc lập, job cuối cần cả hai.

**Yêu cầu:**

1. Chọn hướng mô hình ban đầu cho X, Y và Z, giải thích dựa trên tốc độ token và vòng đời.
2. Với X, nếu đổi bước lọc thành “chỉ phát frame khi phát hiện chuyển động”, điều gì xảy ra với giả định tỷ lệ cố định 1:1?
3. Với Z, nêu cách biểu diễn fan-out/fan-in và cách dùng `CompletableFuture` ở mức khái niệm.
4. Nếu Y chạy trên stream liên tục và nguồn phát nhanh hơn downstream, cần thêm những hợp đồng vận hành nào?

<details>
<summary>Gợi ý lời giải</summary>

- **X:** ứng viên **SDF** khi tỷ lệ phát/tiêu thụ cố định và mọi actor trong phần cần phân tích đều tuân theo các giả định. Việc tính RAM phải xét lịch thực thi, các buffer khác và trạng thái khởi tạo, không chỉ số frame.
- **Y:** ứng viên **DDF/mô hình xử lý động** vì số token đầu ra phụ thuộc nội dung. Nếu Y xử lý sự kiện liên tục, một streaming runtime có toán tử map/flatMap cũng có thể là lựa chọn phù hợp để triển khai.
- **Z:** **task DAG**. Hai nhánh tải CRM và hóa đơn có thể chạy độc lập, rồi dùng điểm hợp chờ cả hai. `CompletableFuture.thenCombine` hoặc `allOf` mô tả quan hệ chờ; cần thêm lỗi và timeout phù hợp.
- **Thay đổi X:** “phát khi có chuyển động” tạo tỷ lệ **0 hoặc 1** theo nội dung, không còn actor SDF 1:1 như ban đầu. Có thể tách đường phân tích cố định với nhánh sự kiện động.
- **Y stream nhanh:** cần demand/backpressure nếu nguồn hỗ trợ, giới hạn buffer/concurrency, timeout, chính sách quá tải, giám sát tồn đọng và nếu có window theo thời gian thì chính sách sự kiện trễ.

</details>

### Câu hỏi tự kiểm tra

1. **Mô hình nào có tỷ lệ token cố định trong mỗi lần actor chạy?** SDF.
2. **Mô hình nào cho phép tỷ lệ thay đổi theo một chu kỳ biết trước?** CSDF.
3. **Vì sao có nghiệm repetition vector không đồng nghĩa luôn không deadlock?** Vì còn phụ thuộc chu trình, token ban đầu, lịch khả thi và những điều kiện khác.
4. **KPN đạt tính xác định theo điều kiện nào?** Trong mô hình chuẩn có process deterministic, đọc FIFO chặn và không chọn dữ liệu theo khả dụng một cách không xác định.
5. **Sự kiện đến muộn và join theo khóa thường thuộc vấn đề của mô hình nào?** Streaming/reactive dataflow và xử lý dữ liệu có trạng thái theo thời gian.
6. **`CompletableFuture` có tự cung cấp backpressure cho stream vô hạn?** Không; nó biểu diễn một kết quả trong tương lai.

## 14. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Actor / firing** | Nút tính toán / một lần kích hoạt xử lý |
| **Token rate** | Số token tiêu thụ hoặc phát ra trên một cạnh trong một firing |
| **Repetition vector** | Số lần mỗi actor cần kích hoạt trong một chu kỳ cân bằng |
| **Static schedule** | Lịch thực thi có thể xác định trước |
| **SDF** | Dataflow với tỷ lệ token cố định |
| **CSDF** | Dataflow với tỷ lệ thay đổi theo pha có chu kỳ |
| **DDF** | Dataflow có hành vi/tỷ lệ phụ thuộc dữ liệu khi chạy |
| **KPN** | Mạng process giao tiếp qua FIFO với blocking reads theo mô hình chuẩn |
| **Task DAG** | Đồ thị tác vụ hữu hạn và phụ thuộc trước/sau |
| **Reactive Streams** | Giao thức publish/subscribe với demand |
| **Backpressure** | Điều phối số lượng dữ liệu đang truyền theo sức xử lý |
| **Deadlock** | Trạng thái các nút không thể tiến triển vì chờ điều kiện lẫn nhau |
| **Determinism** | Cùng đầu vào tạo cùng kết quả theo giả định đã xác định |

## 15. Tổng kết

Không có một mô hình dataflow tốt nhất cho mọi bài toán. **SDF** phù hợp khi tỷ lệ token cố định và cần phân tích lịch/bộ đệm; **CSDF** giữ được cấu trúc phân tích khi tỷ lệ biến đổi theo chu kỳ; **DDF** diễn đạt sự rẽ nhánh và số phần tử phụ thuộc dữ liệu; **KPN** nhấn mạnh mạng process FIFO với tính xác định dưới giả định chặt chẽ. **Task DAG** thích hợp cho các tác vụ hữu hạn có phụ thuộc, còn **streaming/reactive** phù hợp với luồng sự kiện kéo dài cần kiểm soát tải và trạng thái.

Một thiết kế chắc chắn bắt đầu bằng **hợp đồng tiêu thụ/phát dữ liệu, thứ tự và điều kiện kích hoạt**, tiếp theo là mục tiêu phân tích, lịch chạy và giới hạn tài nguyên. Khi những điều này rõ ràng, việc dùng `CompletableFuture`, Reactive Streams hay một runtime phân tán sẽ gắn với đúng yêu cầu thực thi thay vì chỉ theo thói quen lựa chọn công nghệ.
