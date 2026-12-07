# Mô hình dựa trên tác vụ và mô hình dựa trên token

Trong **dataflow programming**, đồ thị mô tả những đơn vị xử lý và cách dữ liệu hoặc quan hệ phụ thuộc đi giữa chúng. Hai cách nhìn thường gặp là **mô hình dựa trên tác vụ (task-based dataflow)** và **mô hình dựa trên token (token-based dataflow)**. Chúng cùng hướng tới việc chỉ cho công việc tiến hành khi các điều kiện cần đã sẵn sàng, nhưng khác nhau ở cách biểu diễn đơn vị thực thi, điều kiện kích hoạt và vòng đời của dữ liệu.

Bài thuộc chương **Các mô hình dataflow** của module **DATAFLOW_PROGRAMMING**. Trong phạm vi này, chúng ta dùng hai mô hình để thiết kế pipeline, ghép nhánh, lập lịch, kiểm soát backpressure và xử lý phân tán; các ví dụ Java vận dụng `CompletableFuture` và giao diện Reactive Streams `Flow`.

> **Cách phân biệt trọng tâm:** Trong mô hình dựa trên tác vụ, ta thường hỏi “**tác vụ nào đã đủ các phụ thuộc để chạy?**”. Trong mô hình dựa trên token, ta thường hỏi “**actor nào đã có đủ token trên các cổng vào để thực hiện lần chạy tiếp theo?**”. Đây là hai góc nhìn thiết kế, không phải hai chuẩn API loại trừ nhau: một runtime hoàn toàn có thể phối hợp cả hai.

## 1. Bài toán chung: xử lý đơn hàng bằng đồ thị

Giả sử mỗi đơn hàng cần được kiểm tra, tính số tiền, đánh giá rủi ro, sau đó ghép kết quả để quyết định lưu đơn.

```mermaid
flowchart LR
    S["Đơn hàng đầu vào"] --> V["Validate"]
    V --> P["Price"]
    V --> R["Risk"]
    P --> J["Join"]
    R --> J
    J --> W["Persist"]
```

- `Validate` đọc thông tin đơn và từ chối đơn không hợp lệ.
- `Price` tính tiền từ đơn đã kiểm tra.
- `Risk` kiểm tra rủi ro dựa trên cùng đơn.
- `Join` chờ kết quả hai nhánh tương ứng rồi kết hợp.
- `Persist` ghi kết quả vào nơi lưu trữ.

Đồ thị trên chưa nói một lần xử lý sẽ chứa **một đơn**, **một batch gồm 1.000 đơn** hay **luồng đơn hàng liên tục**. Nó cũng chưa nói một node chạy bao nhiêu lần, dữ liệu có được giữ ở kênh hay không, và một cạnh có thể mang nhiều giá trị cùng lúc không.

Chính các câu hỏi này dẫn đến hai cách mô hình hóa thực thi.

## 2. Mô hình dựa trên tác vụ (task-based dataflow)

### 2.1. Ý tưởng và đơn vị thực thi

Ở mô hình dựa trên tác vụ, **task** là đơn vị công việc có thể được bộ lập lịch đưa vào thực thi. Đồ thị thường được mô tả bằng:

- **Node:** một task hoặc một đơn vị công việc có kết quả, ví dụ tính giá đơn hàng A42.
- **Edge:** một quan hệ phụ thuộc, ví dụ `Join(A42)` phải đợi `Price(A42)` và `Risk(A42)`.
- **Kết quả task:** dữ liệu mà task đã hoàn tất có thể chuyển hoặc được truy cập bởi các task phụ thuộc.
- **Scheduler/executor:** thành phần quyết định task đủ điều kiện sẽ chạy trên thread hoặc worker nào.

Trong mô hình đơn giản có đồ thị có hướng không chu trình (*DAG*), task `t` sẵn sàng nếu tất cả task tiền nhiệm bắt buộc đã hoàn thành theo trạng thái mà hợp đồng yêu cầu, chẳng hạn **thành công**. Nếu `Pred(t)` là tập các tiền nhiệm bắt buộc, có thể viết:

\[
ready(t) \iff \forall p \in Pred(t),\; success(p)
\]

Đây là **quy tắc minh họa** cho các task đòi hỏi mọi đầu vào thành công, không phải định luật của mọi task runtime. Có hệ thống hỗ trợ nhánh OR, task xử lý lỗi, điều kiện, trigger bên ngoài hoặc tiếp tục khi một nhánh kết thúc thất bại.

### 2.2. Một task có những trạng thái gì?

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Ready: Đủ phụ thuộc
    Ready --> Running: Được lập lịch
    Running --> Succeeded: Hoàn tất
    Running --> Failed: Có lỗi
    Pending --> Cancelled: Hủy
    Ready --> Cancelled: Hủy
    Running --> Cancelled: Hủy / xác nhận hủy
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

Từ `Ready` đến `Running` có thể mất thời gian vì executor hết thread, CPU bận, giới hạn concurrency hoặc worker đang gặp sự cố. “Đủ phụ thuộc” **không đảm bảo** task sẽ chạy ngay, cũng không bảo đảm nó sẽ thành công.

Một số scheduler cho phép retry và tạo lần thực thi mới cho cùng công việc logic; sơ đồ trạng thái trên chỉ trình bày một vòng đời task điển hình.

### 2.3. Ví dụ DAG cho một đơn

```text
Validate(A42)
     |
     +--> Price(A42) ----+
     |                   +--> Join(A42) --> Persist(A42)
     +--> Risk(A42) -----+
```

Khi `Validate(A42)` thành công, hai task `Price(A42)` và `Risk(A42)` có thể sẵn sàng đồng thời. `Join(A42)` chỉ sẵn sàng sau khi kết quả **cả hai nhánh** đã có. Hành vi này rất tự nhiên với `CompletableFuture.thenCombine` hoặc `allOf` trong Java.

Ở đây “kết quả đã được tiêu thụ” thường chỉ là cách nói task kế tiếp **sử dụng** kết quả task trước. Ví dụ, cả `Price` và `Risk` có thể cùng đọc một đối tượng `Order` bất biến; kết quả của `Validate` không tự biến mất chỉ vì một nhánh đã đọc.

### 2.4. Độ hạt của task

Task có thể là:

| Độ hạt | Một task làm gì? | Hệ quả |
| --- | --- | --- |
| Rất nhỏ | Xử lý một phép tính đơn giản | Nhiều cơ hội song song nhưng overhead lập lịch lớn |
| Theo bản ghi | Kiểm tra một đơn hàng | Dễ phân tán, nhưng phải giới hạn lượng task in-flight |
| Theo batch | Kiểm tra 500 đơn cùng lúc | Giảm overhead, có thể tăng độ trễ với bản ghi đầu batch |
| Theo stage | Xử lý một phân đoạn pipeline | Tổ chức dễ, nhưng có thể giảm khả năng cân bằng tải |

**Mỗi task được kích hoạt một lần** là giả định phổ biến trong DAG cho một workflow cụ thể. Trong thực tế có thể xây dựng task mới động, tái thử task thất bại hoặc chạy lại cả DAG cho batch tiếp theo. Vì vậy **task-based không đồng nghĩa đồ thị luôn tĩnh**, cũng không đồng nghĩa chỉ dùng cho ứng dụng chạy một lần.

## 3. Mô hình dựa trên token (token-based dataflow)

### 3.1. Token là gì?

Trong mô hình dựa trên token, dữ liệu được biểu diễn bằng các **token** di chuyển hoặc xuất hiện trên các cạnh/kênh. Một node thường được gọi là **actor/operator**; mỗi lần actor thỏa điều kiện nhận token sẽ thực hiện một **firing**.

```mermaid
flowchart LR
    Q1["Queue vào: A, B, C"] -->|"token"| F["Filter"]
    F -->|"token hợp lệ"| Q2["Queue ra: A, C"]
```

Một token có thể mang cả **payload** và metadata như `orderId`, thời điểm sự kiện, khóa phân vùng hoặc dấu vết xử lý. Tùy mô hình, token cũng có thể đại diện cho tín hiệu điều khiển, tín hiệu cho phép chạy hay sự hiện diện của một giá trị.

Khác với DAG chỉ mô tả công việc đơn lẻ, cùng một actor trong token-based pipeline có thể chạy **nhiều lần**, mỗi lần xử lý một tập token mới. Đồ thị actor có thể giữ nguyên trong khi số token thay đổi liên tục.

### 3.2. Quy tắc kích hoạt (firing rule)

Actor chỉ được kích hoạt khi điều kiện của mô hình được đáp ứng. Những điều kiện thường gặp:

1. Có ít nhất `n` token hợp lệ trên mỗi input port bắt buộc.
2. Có các token có thể ghép được, chẳng hạn cùng `orderId`.
3. Điều kiện nghiệp vụ (*guard*) đúng, ví dụ đơn chưa bị hủy.
4. Đầu ra có đủ dung lượng hoặc có demand nếu runtime yêu cầu đặt chỗ trước khi xử lý.
5. Scheduler cấp quyền chạy và actor còn hoạt động.

Quy tắc **AND** (đợi đủ mọi cổng) và **OR** (nhận từ cổng bất kỳ) khác nhau căn bản.

```text
Price(A42) ----->+
                 +----> Join theo orderId ----> Decision(A42)
Risk(B51) ------>+

Chưa đủ để Join(A42) hay Join(B51) chạy:
có một token trên mỗi cổng nhưng khóa không khớp.
```

Nếu `Risk(A42)` đến sau, `Join(A42)` mới có đủ hai token phù hợp để tạo `Decision(A42)`. Các token chưa ghép cần được giữ trong trạng thái hoặc buffer và có chính sách timeout, hết hạn hoặc xử lý dữ liệu đến muộn.

### 3.3. Tiêu thụ token và tạo token mới

Giả sử actor `Normalize` có hợp đồng **1 vào → 1 ra**:

```text
Trước firing:
  input:  [RawOrder(A42), RawOrder(B51)]
  output: []

Sau firing thứ nhất:
  input:  [RawOrder(B51)]
  output: [Order(A42)]
```

Trong mô hình hàng đợi, token `RawOrder(A42)` đã được **lấy khỏi kênh đầu vào**, và token mới `Order(A42)` xuất hiện ở đầu ra. Với một actor `Filter` thì firing có thể nhận một token nhưng **không phát token nào**. Với một actor `ExpandLines`, một đơn có thể tạo nhiều token đại diện cho các dòng hàng.

Một firing không nhất thiết là một transaction nguyên tử trên mọi input và output ở runtime thật. Nếu node lấy token rồi crash trước khi ghi output, việc token được phát lại hay bị mất phụ thuộc vào cơ chế xác nhận, lưu trữ và khôi phục.

### 3.4. Tốc độ tiêu thụ/phát trong SDF

**Synchronous Dataflow (SDF)** là một biến thể token-based trong đó mỗi firing tiêu thụ và phát **số token cố định** tại các cổng.

Ví dụ:

- Actor `A`: mỗi firing phát 2 token.
- Actor `B`: mỗi firing nhận 4 token từ A và phát 1 token cho C.
- Actor `C`: mỗi firing nhận 1 token từ B.

```mermaid
flowchart LR
    A["A: +2 token"] --> E["Buffer A→B"]
    E --> B["B: -4, +1"]
    B --> F["Buffer B→C"]
    F --> C["C: -1"]
```

Để B chạy một lần từ buffer rỗng, A phải chạy **hai lần**. Sau đó C chạy một lần. Một chu kỳ cân bằng là `A, A, B, C`.

Với cạnh nguồn phát `p` token mỗi firing, đích tiêu thụ `c` token mỗi firing, số lần chạy `r_s` và `r_d` cân bằng khi:

\[
r_s p = r_d c
\]

Với ví dụ trên, `2 \times 2 = 1 \times 4` trên cạnh A→B. Đây là cơ sở để tìm lịch lặp (*static schedule*) và ước lượng dung lượng buffer trong SDF.

Không phải mọi token-based pipeline đều là SDF: với `filter`, `flatMap`, keyed join hoặc cửa sổ thời gian, lượng token phát có thể phụ thuộc dữ liệu và thay đổi giữa các firing. Không nên dùng công thức SDF để kết luận mọi luồng đều có tốc độ cố định.

## 4. Hai cách nhìn về cùng một hệ thống

Xét ba đơn `A42`, `B51`, `C63` đến không cùng thời điểm.

### 4.1. Theo task-based

Có thể tạo một DAG cho mỗi đơn hoặc mỗi batch. Khi đơn mới đến, hệ thống thêm các task:

```text
Validate(A42) --> Price(A42) --+
               \-> Risk(A42) --+--> Join(A42)

Validate(B51) --> Price(B51) --+
               \-> Risk(B51) --+--> Join(B51)

Validate(C63) --> Price(C63) --+
               \-> Risk(C63) --+--> Join(C63)
```

**Đơn vị theo dõi** là task và trạng thái hoàn thành. Scheduler trả lời: “`Risk(B51)` đã sẵn sàng chưa?”, “`Join(A42)` còn chờ phụ thuộc nào?”.

Cách này phù hợp với job có ranh giới rõ ràng, bước bất đồng bộ có kết quả một lần, xử lý batch hoặc workflow mà quan hệ phụ thuộc được biết khi tạo task.

### 4.2. Theo token-based

Có thể tạo **một bộ actor cố định** và cho các token của ba đơn đi qua:

```mermaid
flowchart LR
    S["Nguồn đơn hàng"] -->|"A42, B51, C63"| V["Validate"]
    V -->|"Order token"| P["Price"]
    V -->|"Order token"| R["Risk"]
    P -->|"Price token"| J["Join keyed"]
    R -->|"Risk token"| J
    J -->|"Decision token"| K["Sink"]
```

**Đơn vị theo dõi** là token, buffer và trạng thái từng actor. Scheduler hoặc runtime hỏi: “Cổng vào `Price` còn token nào?”, “Buffer đầu ra có đầy không?”, “`Join` đang chờ `Risk(A42)` ở đâu?”.

Cách này tự nhiên với luồng sự kiện dài hạn, processing theo khóa, xử lý cửa sổ và vận hành khi producer và consumer có tốc độ khác nhau.

### 4.3. Một ví dụ về thời gian xử lý

Giả sử `Price(A42)` mất 120 ms, `Risk(A42)` mất 300 ms.

| Sự kiện | Task-based | Token-based |
| --- | --- | --- |
| A42 xuất hiện | Tạo/cho chạy `Validate(A42)` | `Order(A42)` đi vào cổng `Validate` |
| Validate xong | Kích hoạt hai task phụ thuộc | Phát token A42 sang hai nhánh theo hợp đồng broadcast |
| Price xong sau 120 ms | `Price(A42)` hoàn thành và công bố kết quả | Token `Price(A42)` được phát tới kênh `Join` |
| Risk chưa xong | `Join(A42)` chưa đủ phụ thuộc | `Join` còn thiếu token `Risk(A42)` |
| Risk xong sau 300 ms | `Join(A42)` có thể chạy | `Join` có đủ cặp token A42 để firing |
| Nguồn tiếp tục phát B51 | Có thể tạo DAG/task mới đồng thời | Token B51 tiếp tục đi qua cùng actor |

Bảng giả sử hai nhánh được khởi động cùng thời điểm và bỏ qua overhead, thời gian queue; 120 ms và 300 ms là **ví dụ minh họa**. Cả hai mô hình đều có thể chạy song song và cho ra kết quả tương đương nếu hợp đồng đúng.

## 5. Bảng so sánh cốt lõi

| Khía cạnh | Dựa trên tác vụ | Dựa trên token |
| --- | --- | --- |
| Đơn vị được kích hoạt | Task hoặc đơn vị công việc | Actor firing khi đủ token |
| Điều kiện điển hình | Phụ thuộc task đã thỏa mãn | Token trên input port đáp ứng firing rule |
| Đối tượng được theo dõi | Task, dependency, future, trạng thái hoàn thành | Token, channel, buffer, actor state |
| Truyền giá trị | Task nhận kết quả của dependency; có thể qua future | Token được phát/nhận qua kênh hoặc trạng thái dữ liệu |
| Vòng đời | Task có trạng thái pending/running/completed | Actor thường sống qua nhiều firing; token đến theo thời gian |
| Đơn vị song song | Nhiều task sẵn sàng | Nhiều actor hoặc firing/partition |
| Mức độ lưu đệm | Thường quản lý qua task queue/kết quả/in-flight | Buffer/channel và trạng thái chờ token là thành phần thiết kế chính |
| Backpressure | Giới hạn task in-flight, executor, queue, semaphore | Demand/credit, bounded channel, block/drop theo hợp đồng |
| Lỗi | Task thất bại; dependent tasks xử lý theo chính sách | Firing/token lỗi; luồng lỗi, retry, dead-letter, terminal signal |
| Ghép nhiều nhánh | `allOf`, `thenCombine`, dependency barrier | `zip`, keyed join, window, firing đủ token |
| Ví dụ API | `CompletableFuture`, task DAG scheduler | Actor/channel, `Flow.Publisher/Subscriber`, streaming engines |
| Đặc biệt phù hợp | Batch jobs, workflow một kết quả, DAG phụ thuộc phức tạp | Event streaming, pipeline liên tục, data-driven actors |

**Hai điều cần tránh hiểu sai:** mô hình dựa trên tác vụ không bắt buộc chỉ chạy một lần cho cả đời ứng dụng; mô hình dựa trên token không bắt buộc phải chạy phân tán hoặc bất đồng bộ. Hai mô hình còn có thể được **lồng nhau**: một actor xử lý token tạo ra các task bất đồng bộ, rồi phát token khi task hoàn thành.

## 6. Lập lịch và mức song song

### 6.1. Task scheduler

Với DAG, scheduler có thể giữ tập task đủ điều kiện `Ready` và đưa chúng vào thread pool:

```text
Ready queue: [Price(A42), Risk(A42), Validate(B51)]
                       |
                       v
              Executor / workers
                       |
              hoàn thành / thất bại
                       |
              cập nhật task phụ thuộc
```

Nếu `Price(A42)` và `Risk(A42)` không phụ thuộc nhau, có thể chạy cùng lúc. Nếu executor chỉ có một thread, chúng vẫn phải chạy lần lượt dù **đồ thị cho phép song song**.

**Concurrency là tính chất kết hợp của đồ thị, tài nguyên và scheduler**. Sơ đồ có hai nhánh không tự làm tăng tốc nếu cả hai cùng tranh một khóa DB hoặc chạy trên một executor bị nghẽn.

Một số scheduler ưu tiên đường găng (*critical path*), một số tối ưu throughput, fairness hoặc gần dữ liệu trong môi trường phân tán. Việc chọn lịch có thể thay đổi thời gian hoàn thành mà vẫn giữ cùng quan hệ phụ thuộc.

### 6.2. Actor scheduler

Với token-based actor, scheduler có thể chọn các actor **enabled** (đủ token) rồi thực hiện một hoặc nhiều firing:

```text
Queue Validate→Price: [A42, B51]
Queue Validate→Risk:  [A42, B51]

Enabled actors: [Price, Risk]
    Price  nhận A42 -> phát Price(A42)
    Risk   nhận A42 -> phát Risk(A42)
    Join   nhận cặp A42 -> phát Decision(A42)
```

Nếu actor có trạng thái dùng chung, chạy hai firing song song phải xử lý an toàn truy cập state. Một lựa chọn là xử lý tuần tự theo cùng một khóa `orderId` và song song giữa các khóa khác nhau.

### 6.3. Tính công bằng, thứ tự và trạng thái

Cả hai mô hình đều cần quyết định:

- Có cần giữ thứ tự đến trên từng cổng, từng partition hoặc toàn hệ thống?
- Firing hoặc task có được thực thi đồng thời không?
- Tác vụ chậm có làm chặn bản ghi đến sau không?
- Có ưu tiên sự kiện quan trọng, giới hạn starvation hoặc thực thi theo deadline không?
- Trong trường hợp stateful, ai sở hữu state, ai có quyền cập nhật và khi nào kết quả có hiệu lực?

Ví dụ, hai token `UpdateBalance(A42, +100)` và `UpdateBalance(A42, -60)` cần được sắp theo quy tắc nghiệp vụ. Nếu cùng chạy vào một biến mutable không đồng bộ, cả hai mô hình đều có thể tạo race condition.

## 7. Bảo đảm đầu vào, đầu ra và ghép luồng

### 7.1. Mô tả điều kiện hoàn thành của một task

Một task có thể:

- Trả một kết quả thành công.
- Hoàn thành lỗi và làm dependent stage thất bại.
- Bị hủy hoặc hết hạn.
- Tạo ra thêm task nếu workflow cho phép động.
- Có side effect, ví dụ cập nhật database.

Kết quả task **không mặc nhiên bị loại bỏ** khi dependent task đọc; điều này đặc biệt rõ khi một `CompletableFuture<T>` có nhiều stage phụ thuộc.

### 7.2. Mô tả cardinality của token

Một actor có thể có quan hệ:

| Hợp đồng | Token nhận / phát | Ví dụ |
| --- | --- | --- |
| Map | `1 → 1` | Chuẩn hóa tên |
| Filter | `1 → 0 hoặc 1` | Lọc đơn không hợp lệ |
| Flat-map | `1 → 0..N` | Tách đơn hàng thành các item |
| Batch | `N → 1` | Gom N mẫu để tính trung bình |
| Fan-out | `1 → nhiều nhánh` | Chuyển cùng đơn sang Price và Risk |
| Sink | `1 → 0` | Ghi kết quả, gửi ack riêng nếu có |

Không được giả định một token đầu vào luôn tạo đúng một token đầu ra. Với các actor có lượng output thay đổi, buffer, thời gian chờ và chính sách kết thúc thường khó suy luận hơn mô hình SDF tĩnh.

### 7.3. Join theo khóa và cửa sổ

Một token có thể đến muộn hoặc không đến. Cổng vào `Join` cần biết:

- **Correlation key:** dùng `orderId` để ghép đúng đơn.
- **Join strategy:** chờ tất cả nhánh, đợi một nhánh, hay cập nhật theo giá trị mới nhất.
- **Timeout / window:** giữ các phần tử chưa đủ trong bao lâu?
- **Late events:** bỏ, cập nhật kết quả, hay gửi kênh xử lý riêng?
- **Duplicate events:** có phát lại quyết định, bỏ trùng, hay sửa trạng thái?

Ví dụ `Price(A42)` đến trước `Risk(A42)` 15 giây. Task-based model có thể đợi future rủi ro; token-based model có thể giữ `Price(A42)` trong keyed buffer. Cả hai phải có chính sách khi `Risk(A42)` không bao giờ xuất hiện.

## 8. Backpressure: nghẽn ở đâu?

Giả sử nguồn có tốc độ `\lambda = 400` đơn/giây, bước kiểm tra chỉ xử lý `\mu = 250` đơn/giây. Nếu tải ổn định, backlog tăng:

\[
\Delta Q = (\lambda - \mu)\, t
\]

Sau 20 giây, backlog lý thuyết tăng `(400 - 250) \times 20 = 3.000` đơn nếu không hãm nguồn, không drop và không mở rộng công suất.

### 8.1. Với task-based

Nếu cứ tạo một `CompletableFuture` và gửi một `Runnable` cho mỗi đơn mà không giới hạn, số task chờ và memory có thể tăng không kiểm soát. Những cơ chế thường dùng:

- **Bounded executor queue:** giới hạn công việc đang chờ; khi đầy cần cơ chế từ chối/chặn nguồn.
- **Semaphore / in-flight limit:** chỉ cho một số lượng đơn đang được xử lý cùng lúc.
- **Batching:** gom công việc khi phù hợp với độ trễ cho phép.
- **Admission control:** từ chối hoặc hoãn đầu vào khi hệ thống bão hòa.

Giới hạn số thread **không đồng nghĩa** queue công việc cũng được giới hạn. Cần xem thực tế executor đang dùng loại queue nào và ai chịu trách nhiệm hãm nguồn.

### 8.2. Với token-based

Token có thể tích ở buffer giữa hai actor, hoặc trong state chờ join. Những cơ chế thường dùng:

- **Demand/credit:** downstream yêu cầu bao nhiêu token thì upstream chỉ phát theo giới hạn đó.
- **Bounded buffer:** buffer có sức chứa xác định; khi đầy producer chờ hoặc áp dụng chính sách overflow.
- **Drop/coalesce/latest:** bỏ hoặc gộp sự kiện nếu chấp nhận mất trạng thái trung gian.
- **Partitioning:** phân token theo khóa để tăng thông lượng.
- **Broker bền vững:** lưu sự kiện qua hàng đợi, cần quy tắc ack, retry và dọn dữ liệu.

Một queue lớn chỉ hấp thụ đột biến ngắn hạn; nếu tốc độ đầu vào **lâu dài** lớn hơn tốc độ tiêu thụ, queue sẽ đầy.

### 8.3. Backpressure khác với báo hoàn thành nghiệp vụ

Trong Reactive Streams, `request(n)` thể hiện nhu cầu nhận thêm phần tử. Nó **không tự xác nhận** dữ liệu đã được lưu DB hay tác vụ nghiệp vụ đã commit. Trong hệ phân tán, tín hiệu đã nhận, đã xử lý, đã xác nhận và đã lưu bền vững là những mức khác nhau.

## 9. Ví dụ Java 17: task-based với `CompletableFuture`

Đoạn mã xây DAG xử lý **một đơn**. Hai nhánh tính giá và đánh giá rủi ro chạy độc lập sau khi kiểm tra; `thenCombine` ghép khi cả hai hoàn thành thành công.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class TaskBasedDataflow {
    record Order(String id, int quantity) {}
    record Price(String orderId, long amountInCents) {}
    record Risk(String orderId, boolean reviewRequired) {}
    record Decision(String orderId, long amountInCents,
                    boolean reviewRequired) {}

    public static void main(String[] args) {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        try {
            CompletableFuture<Order> validate =
                CompletableFuture.supplyAsync(() -> {
                    Order order = new Order("A42", 3);
                    if (order.quantity() <= 0) {
                        throw new IllegalArgumentException("Invalid quantity");
                    }
                    return order;
                }, pool);

            CompletableFuture<Price> price = validate.thenApplyAsync(
                order -> new Price(
                    order.id(),
                    order.quantity() * 1_500L
                ),
                pool
            );

            CompletableFuture<Risk> risk = validate.thenApplyAsync(
                order -> new Risk(
                    order.id(),
                    order.quantity() >= 10
                ),
                pool
            );

            CompletableFuture<Decision> joined =
                price.thenCombine(risk, (p, r) -> {
                    if (!p.orderId().equals(r.orderId())) {
                        throw new IllegalStateException("Order mismatch");
                    }
                    return new Decision(
                        p.orderId(),
                        p.amountInCents(),
                        r.reviewRequired()
                    );
                });

            Decision result = joined
                .orTimeout(5, TimeUnit.SECONDS)
                .join();

            System.out.println(result);
        } finally {
            pool.shutdown();
        }
    }
}
```

Kết quả dự kiến:

```text
Decision[orderId=A42, amountInCents=4500, reviewRequired=false]
```

**Đọc như task graph:**

1. `validate` là task đầu tiên, phát `Order` khi hoàn thành.
2. `price` và `risk` phụ thuộc vào `validate`, vì vậy không tính khi đơn chưa được kiểm tra.
3. `price` và `risk` có thể sẵn sàng đồng thời; executor quyết định thread chạy.
4. `joined` là task có hai phụ thuộc bắt buộc và chỉ tạo `Decision` khi cả hai future thành công.
5. Nếu `validate` thất bại, các stage xử lý thành công phụ thuộc nó không chạy; kết quả cuối có thể kết thúc lỗi.

`CompletableFuture` phù hợp ở đây vì mỗi task cần một **kết quả một lần**. Đây không phải giao thức stream dài hạn. `orTimeout` giới hạn thời gian chờ kết quả nhưng không tự hủy mọi I/O đã chạy trong thread nền. Nếu dùng cho nhiều đơn đồng thời, phải bổ sung admission control để giới hạn số future, task và kết nối đang hoạt động.

## 10. Ví dụ Java 17: token-based với Reactive Streams `Flow`

Java `Flow` có mô hình `Publisher<T>` (phát phần tử), `Subscriber<T>` (tiêu thụ) và `Subscription` (điều tiết). `Flow.Processor<T,R>` là thành phần vừa nhận vừa phát, phù hợp mô tả **actor biến đổi token**.

Ví dụ đơn giản sau tạo một nguồn token số nguyên và một actor `DoubleActor`. Mỗi lần nhận `onNext(n)`, actor phát `2 × n` qua publisher của nó. Bên nhận cuối yêu cầu từng phần tử bằng `request(1)`.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class TokenBasedDataflow {
    static final class DoubleActor extends SubmissionPublisher<Integer>
            implements Flow.Processor<Integer, Integer> {
        private Flow.Subscription upstream;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            upstream = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer token) {
            try {
                submit(Math.multiplyExact(token, 2));
                upstream.request(1);
            } catch (RuntimeException failure) {
                upstream.cancel();
                closeExceptionally(failure);
            }
        }

        @Override
        public void onError(Throwable error) {
            closeExceptionally(error);
        }

        @Override
        public void onComplete() {
            close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> source =
                    new SubmissionPublisher<>();
             DoubleActor actor = new DoubleActor()) {

            actor.subscribe(new Flow.Subscriber<Integer>() {
                private Flow.Subscription sub;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    sub = subscription;
                    subscription.request(1);
                }

                @Override
                public void onNext(Integer token) {
                    System.out.println("Received: " + token);
                    sub.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    done.countDown();
                }

                @Override
                public void onComplete() {
                    done.countDown();
                }
            });

            source.subscribe(actor);
            source.submit(1);
            source.submit(2);
            source.submit(3);
            source.close();

            if (!done.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Stream did not finish");
            }
        }
    }
}
```

Kết quả dự kiến:

```text
Received: 2
Received: 4
Received: 6
```

**Đọc như token graph:** cùng một `DoubleActor` xử lý liên tiếp token `1`, `2`, `3` và phát `2`, `4`, `6`. Nó không tạo một DAG task riêng cho từng token trong mã ứng dụng. Một lần `onNext` tương ứng với một bước xử lý token; actor có thể tồn tại trong suốt thời gian nguồn hoạt động.

**Giới hạn cần hiểu:** `SubmissionPublisher` có buffer hữu hạn và `submit` có thể chờ khi buffer đầy. Việc dùng `request(1)` minh họa demand, chứ không đảm bảo mỗi lần `submit` chỉ chạy sau khi subscriber **hoàn tất nghiệp vụ bền vững**. Ví dụ chạy trong một tiến trình, không cung cấp checkpoint, replay từ đĩa hay xử lý đúng một lần trên toàn hệ thống. Khi thực hiện ứng dụng thực, phải xem xét hủy, timeout, lỗi trong callback, quản lý buffer và vòng đời của các actor.

### Token-based có nhất thiết dùng `Flow` không?

Không. `Flow` là API Java hỗ trợ **giao thức truyền sự kiện có demand**. Token-based dataflow còn có thể được hiện thực bằng hàng đợi giữa actor, kênh truyền message, actor runtime hoặc stream processing engine. Ngược lại, engine token-based có thể dùng task scheduler bên trong để chạy từng firing. Sự khác nhau là **cách ta mô hình hóa điều kiện xử lý**, không phải tên thư viện.

## 11. Khi hệ thống có lỗi hoặc chạy phân tán

Bất kể chọn mô hình nào, nếu task hoặc actor thực hiện I/O, bạn cần phân biệt:

- **Đã nhận đầu vào:** task có tham số hoặc actor đã lấy token.
- **Đã xử lý logic:** phép biến đổi hoàn tất, có thể đã tạo output.
- **Đã ghi/commit:** trạng thái hoặc side effect được lưu bền vững.
- **Đã xác nhận:** upstream biết có thể bỏ công việc/dữ liệu khỏi vùng chờ theo hợp đồng.

Giả sử một worker ghi `Decision(A42)` thành công, nhưng crash trước khi gửi ack. Nếu nguồn phát lại A42, hệ thống có thể ghi trùng trừ khi có **idempotency key** hoặc cơ chế giao dịch phù hợp.

| Tình huống | Task-based thường xem xét | Token-based thường xem xét |
| --- | --- | --- |
| Task/firing lỗi | Failure của task và cách xử lý dependent tasks | Token lỗi đi đâu, có retry hoặc error channel không |
| Worker dừng giữa chừng | Reschedule task, lưu checkpoint công việc | Redelivery token, khôi phục buffer/actor state |
| Thất bại sau side effect | Retry task có an toàn không | Replay token có gây side effect trùng không |
| Chờ một nhánh mãi | Task timeout hoặc future không bao giờ hoàn thành | Token mắc trong keyed join/window |
| Hủy công việc | Hủy task, future, I/O có liên quan | Cancel subscription, đóng channel, dọn token/state |
| Nguồn quá nhanh | Bounded task queue, in-flight limit | Demand, channel capacity, token buffering |

**Đúng một lần (*exactly-once*)** chỉ nên được tuyên bố trong phạm vi mà nguồn, state, cơ chế commit và sink thực sự phối hợp bảo đảm. Một future hay một lần `onNext` tự nó không cung cấp bảo đảm exactly-once.

## 12. Mô hình lai: task và token phối hợp

Trong hệ thống thực tế, ranh giới có thể trông như sau:

```mermaid
flowchart LR
    S["Publisher: sự kiện"] --> A["Actor nhận token"]
    A -->|"tạo công việc"| T1["Task gọi API"]
    T1 --> T2["Task xử lý kết quả"]
    T2 -->|"phát token"| B["Publisher đầu ra"]
    B --> K["Subscriber / Sink"]
```

Ví dụ: actor nhận `OrderEvent(A42)`, mở một công việc bất đồng bộ truy vấn hồ sơ khách hàng qua `CompletableFuture`, rồi phát `EnrichedOrder(A42)` khi future hoàn tất.

Trong mô hình lai, cần có chính sách **giới hạn số tác vụ đang chạy**. Nếu mỗi token lập tức sinh một HTTP request mà không có hạn mức, yêu cầu từ upstream có thể làm nghẽn dịch vụ khác, kể cả khi token output đã có backpressure.

Một thiết kế có thể:

1. Subscriber chỉ yêu cầu thêm token khi còn slot công việc.
2. Mỗi token giữ một slot cho đến khi task bất đồng bộ hoàn thành.
3. Kết quả được phát xuống downstream theo demand hoặc buffer có giới hạn.
4. Khi xử lý lỗi, slot được giải phóng; token được báo lỗi, retry hoặc đưa vào kênh riêng.
5. Nếu phải giữ thứ tự theo `orderId`, kết quả hoàn thành lệch thứ tự được sắp lại theo chính sách.

Cách này kết hợp được **diễn đạt phụ thuộc bằng future** với **điều tiết nguồn theo token**, nhưng dễ sai nếu nhầm việc future hoàn tất với việc downstream đã commit kết quả.

## 13. Chọn mô hình nào cho bài toán?

Hãy bắt đầu từ tính chất đầu vào và đơn vị cần theo dõi:

| Tình huống | Điểm khởi đầu hợp lý | Vì sao |
| --- | --- | --- |
| Xử lý một file qua nhiều bước cố định | Task-based DAG | Phụ thuộc giữa công đoạn rõ ràng |
| Chạy CI/build: compile → test → package | Task-based DAG | Dễ xác định task đã xong và task chờ |
| Gọi hai API song song, ghép một kết quả | `CompletableFuture` / task graph | Hai kết quả một lần, join rõ ràng |
| Nhận sensor event liên tục | Token-based streaming | Actor xử lý nhiều event và cần điều tiết |
| ETL theo cửa sổ thời gian hoặc khóa | Token-based / stream engine | Cần keyed state, window, late event |
| Pipeline đơn hàng bất đồng bộ, nguồn liên tục | Mô hình lai | Streaming vào/ra, task I/O giữa chừng |
| Tính toán đồ thị quy mô lớn nhiều vòng lặp | Tùy runtime; task, token hoặc lai | Quan hệ phụ thuộc, vòng lặp và state quyết định lựa chọn |

Đây là **gợi ý thiết kế**, không phải ràng buộc cứng. Một hệ thống xử lý sensor vẫn có thể chạy task trên từng batch; một DAG công việc cũng có thể được tạo động từ sự kiện.

### Năm câu hỏi trước khi chọn

1. **Điều gì kích hoạt xử lý?** Một dependency hoàn thành hay một/bộ token đến cổng?
2. **Đơn vị cần theo dõi là gì?** Task hoàn thành một lần, bản ghi, batch, hay cửa sổ?
3. **Có trạng thái và thứ tự không?** Mỗi bản ghi độc lập hay phải ghép theo khóa?
4. **Điều gì xảy ra khi tải tăng?** Task queue hoặc token buffer được giới hạn ở đâu?
5. **Lỗi, retry và xác nhận được tính ở đâu?** Sau xử lý logic, sau phát output hay sau commit?

Trả lời được năm câu hỏi giúp chọn ranh giới phù hợp giữa task graph, token pipeline và cơ chế hỗn hợp.

## 14. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu chính xác |
| --- | --- |
| Task-based luôn tuần tự | Task không phụ thuộc có thể chạy song song |
| Token-based luôn nhanh hơn | Phụ thuộc runtime, độ hạt, tải, buffer và cách lập lịch |
| Task-based không dùng streaming được | Có thể tạo task theo sự kiện/batch hoặc kết hợp actor |
| Token-based bắt buộc mỗi token kích hoạt ngay một lần | Có thể đợi nhiều token, cửa sổ, guard hoặc tài nguyên |
| Có nhiều mũi tên ra tức token bị sao chép vật lý | Broadcast, partition và load balancing có ngữ nghĩa khác nhau |
| Cùng kiểu dữ liệu là có thể join | Còn cần cùng khóa tương quan, thời gian và quy tắc lỗi |
| `CompletableFuture` tự xử lý backpressure | Cần giới hạn số task/future in-flight |
| `Flow.request(n)` nghĩa là đã commit n event | Demand chỉ là khả năng nhận thêm theo subscription |
| Token mất khỏi queue nghĩa là nghiệp vụ đã thành công | Cần chính sách ack/commit/retry và khôi phục |
| Hai mô hình không thể kết hợp | Actor có thể tạo task, task hoàn tất có thể phát token |

## 15. Thực hành và tự kiểm tra

### Bài 1: Đọc DAG tác vụ

Có `FetchUser`, `FetchOrders` và `GenerateReport`. Hai task đầu độc lập; task báo cáo cần cả hai kết quả. Hãy mô tả điều kiện `GenerateReport` được chạy.

*Gợi ý:* `GenerateReport` chỉ sẵn sàng sau khi `FetchUser` và `FetchOrders` hoàn thành theo trạng thái hợp đồng yêu cầu (thường là thành công). Có thể dùng `thenCombine` hoặc `allOf` trong Java để biểu diễn phụ thuộc.

### Bài 2: Đếm token SDF

Actor A mỗi firing phát **3** token; actor B mỗi firing tiêu thụ **2** token từ A. Tìm số firing dương nhỏ nhất `r_A` và `r_B` làm cân bằng cạnh.

*Gợi ý:* Giải `3r_A = 2r_B`, được `r_A=2` và `r_B=3`. Trong chu kỳ này, A phát 6 token và B nhận 6 token.

### Bài 3: Token đến lệch thứ tự

`Price(A42)`, `Price(B51)`, `Risk(B51)`, `Risk(A42)` đến theo đúng thứ tự trên. Nếu `Join` chỉ lấy một token từ mỗi cổng theo thứ tự đến, điều gì có thể sai?

*Gợi ý:* Có thể ghép `Price(A42)` với `Risk(B51)`. Dùng keyed join theo `orderId` để chờ đúng cặp.

### Bài 4: Ước lượng backlog

Nguồn phát 600 event/giây; consumer xử lý 450 event/giây; bỏ qua dao động và không drop hay throttle. Sau 12 giây buffer tăng bao nhiêu?

*Gợi ý:* `(600 - 450) \times 12 = 1.800` event. Cần backpressure, tăng capacity xử lý hoặc giới hạn nhận đầu vào.

### Bài 5: Thiết kế mô hình lai

Một hệ thống nhận event liên tục. Với mỗi event, gọi API ngoài để lấy dữ liệu bổ sung rồi phát kết quả. API tối đa 20 request đồng thời. Nên chọn cơ chế nào?

*Gợi ý:* Dùng publisher/subscriber cho luồng event, task/future cho request bất đồng bộ, và semaphore hoặc bounded in-flight limit 20. Chỉ nhận event mới khi có tài nguyên hoặc dùng buffer hữu hạn; cần giải phóng slot ở cả nhánh thành công và lỗi.

### Bài 6: Đánh giá hệ thống có thể retry

Worker ghi một bản ghi vào database rồi crash trước khi ack. Event được phát lại. Mô hình dựa trên tác vụ hay token tự giải quyết ghi trùng?

*Gợi ý:* **Không mô hình nào tự bảo đảm điều đó.** Cần idempotency key, giao dịch hoặc cơ chế commit/đối soát phù hợp ở ranh giới side effect.

## Kết luận

**Task-based dataflow** nhấn mạnh quan hệ phụ thuộc và vòng đời **tác vụ**: một task được lập lịch khi các điều kiện tiền nhiệm thỏa mãn. **Token-based dataflow** nhấn mạnh luồng **phần tử dữ liệu**: một actor được kích hoạt khi đủ token và điều kiện, rồi tiêu thụ/phát token theo hợp đồng. Cả hai đều hỗ trợ song song; khác biệt thực tế nằm ở độ hạt công việc, cách biểu diễn trạng thái, điều tiết tải và cách xử lý lỗi. 

Khi xây dựng pipeline với `CompletableFuture` hoặc Reactive Streams, hãy xác định tường minh **điều kiện kích hoạt, lượng dữ liệu vào/ra, cách ghép nhánh, giới hạn tài nguyên, thứ tự và quy tắc xác nhận**. Những ràng buộc đó quyết định hệ thống vận hành đúng khi dữ liệu đến nhanh, chậm, không đều hoặc phải xử lý lại.
