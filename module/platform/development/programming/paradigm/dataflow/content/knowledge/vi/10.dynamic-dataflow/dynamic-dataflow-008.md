# Ảnh hưởng đến phân tích lịch và giới hạn bộ đệm

## 1. Vì sao dataflow động làm bài toán lập lịch khó hơn?

Trong **DATAFLOW_PROGRAMMING**, chương trình được mô hình hóa bằng các tác vụ và quan hệ phụ thuộc dữ liệu. Một tác vụ chỉ được thực hiện khi đầu vào cần thiết đã sẵn sàng. Với dataflow tĩnh như Synchronous Dataflow (SDF), số token mỗi lần kích hoạt có thể được xác định trước; nhờ vậy ta có thể tính repetition vector, xây dựng lịch tuần hoàn và phân tích mức sử dụng bộ đệm.

Trong **dataflow động**, số tác vụ, nhánh được chọn hoặc số token phát ra có thể phụ thuộc vào giá trị dữ liệu và trạng thái lúc chạy. Ví dụ, một pipeline nhận ảnh có thể bỏ qua bước nhận diện nếu ảnh không đạt chất lượng; một bộ lọc sự kiện có thể phát 0 hoặc 1 bản ghi cho mỗi đầu vào; một tác vụ gọi dịch vụ ngoài chỉ tạo bước tiếp theo sau khi nhận kết quả. Khi đó, lịch thực thi cụ thể chỉ được biết dần trong lúc hệ thống chạy.

Điều này ảnh hưởng trực tiếp tới hai vấn đề vận hành:

- **Phân tích lịch (scheduling analysis):** khó xác định trước chính xác tác vụ nào chạy, thứ tự nào hợp lệ và thời gian hoàn tất là bao lâu.
- **Giới hạn bộ đệm (buffer bounds):** lượng dữ liệu chờ giữa producer và consumer thay đổi theo nhánh, tốc độ đến, thời gian xử lý và trạng thái ghép luồng.

```mermaid
flowchart LR
    S["Nguồn sự kiện"] --> F["Filter"]
    F -->|"đạt điều kiện"| A["Tác vụ A"]
    F -->|"không đạt"| D["Bỏ qua / ghi nhận"]
    A --> J["Join / Sink"]
    D --> J
```

Bài học thuộc chương **Luồng động** trong module **DATAFLOW_PROGRAMMING**. Ta sẽ phân tích điều gì còn có thể biết trước, cách scheduler lựa chọn tác vụ sẵn sàng, cách tính backlog và chọn capacity, cùng các rủi ro khi triển khai bằng queue hữu hạn, `CompletableFuture` hoặc Reactive Streams.

Sau bài học, bạn có thể:

- Giải thích vì sao lịch tuần hoàn tĩnh thường không mô tả đầy đủ một luồng có nhánh và tốc độ token thay đổi.
- Phân biệt phụ thuộc dữ liệu, điều kiện kích hoạt và giới hạn tài nguyên của scheduler.
- Dùng phương trình occupancy để tính lượng token đang chờ trên một cạnh.
- Ước lượng thời gian queue đầy khi tốc độ đến vượt tốc độ xử lý.
- Chọn cách xử lý khi buffer đầy: chặn, backpressure, spill, từ chối hoặc loại dữ liệu.
- Nhận diện deadlock, starvation và tăng bộ nhớ không giới hạn trong mạng có chu trình hoặc join.

## 2. Dataflow động thay đổi lịch như thế nào?

Trong một đồ thị cố định, ta có thể biết trước tập nút và cạnh nhưng chưa chắc biết **nút nào sẽ được kích hoạt**. Với đồ thị có thể mở rộng động, ngay cả các nút và cạnh tiếp theo cũng chỉ xuất hiện sau một kết quả runtime.

| Nguồn biến động | Ví dụ | Ảnh hưởng tới lịch |
|---|---|---|
| Nhánh điều kiện | `if (riskScore > threshold)` tạo tác vụ xác minh | Chỉ một số đường đi được thực hiện |
| Số token đầu ra biến đổi | `filter` phát 0 hoặc 1 phần tử; `flatMap` phát nhiều | Tần suất kích hoạt downstream thay đổi |
| Vòng lặp phụ thuộc dữ liệu | Retry đến khi thành công hoặc đạt giới hạn | Số firing chưa biết chính xác trước khi chạy |
| Độ trễ I/O | Gọi API, đọc file hoặc chờ message | Thời điểm nút sẵn sàng thay đổi |
| Join theo khóa | Chờ đủ dữ liệu cùng `requestId` | Tác vụ có thể chờ trong khi state tích lũy |
| Tạo tác vụ động | Một node sinh thêm các node con sau khi xử lý | Đồ thị thực thi được mở rộng trong runtime |

Với SDF, nếu actor `A` luôn tạo 2 token và `B` luôn tiêu thụ 3 token mỗi firing, phương trình cân bằng `2qA = 3qB` cho phép tìm tỷ lệ chạy. Nhưng nếu `A` chỉ tạo 0, 1 hoặc 2 token tùy dữ liệu, không còn một repetition vector cố định mô tả mọi lần chạy.

Điều đó **không có nghĩa mọi phân tích tĩnh đều vô dụng**. Ta vẫn có thể phân tích:

- Các phụ thuộc luôn tồn tại trong mọi nhánh.
- Các giới hạn số vòng lặp hoặc số token nếu nghiệp vụ quy định.
- Thời gian chạy tối đa của từng loại tác vụ nếu có WCET đáng tin cậy.
- Các đoạn con có rate cố định để lập lịch trước.
- Cận trên của bộ đệm khi đầu vào, burst và tốc độ phục vụ được giới hạn.

Điểm thay đổi là kết quả phân tích thường là **tập lịch có điều kiện, khoảng giá trị hoặc cận trên**, thay vì một lịch tuần hoàn duy nhất đúng cho mọi lần thực thi.

## 3. Từ lịch tĩnh sang scheduler tại runtime

Một scheduler động thường duy trì tập tác vụ **ready**. Khi token hoặc sự kiện mới đến, runtime cập nhật trạng thái phụ thuộc; nếu một invocation đã đủ dữ liệu và thỏa điều kiện kích hoạt, nó được đưa vào hàng đợi chờ worker.

```mermaid
flowchart TD
    E["Token / sự kiện đến"] --> U["Cập nhật inbox và state"]
    U --> R{"Đủ đầu vào và guard đúng?"}
    R -->|"Chưa"| W["Chờ dữ liệu / timer"]
    R -->|"Rồi"| Q["Ready queue"]
    Q --> C{"Có worker và capacity?"}
    C -->|"Chưa"| Q
    C -->|"Có"| X["Chạy tác vụ"]
    X --> O["Phát kết quả / lỗi"]
    O --> U
```

Một quy trình phổ biến:

1. Nhận token và xác định `nodeId`, cổng đầu vào, khóa tương quan và invocation.
2. Lưu token vào inbox hoặc state phù hợp.
3. Kiểm tra firing rule: đợi tất cả, đợi một nguồn, đủ batch, guard hoặc cửa sổ đã đóng.
4. Đặt chỗ token cho một invocation, tránh cùng token bị hai worker sử dụng ngoài ý muốn.
5. Đưa invocation vào ready queue.
6. Scheduler chọn tác vụ theo chính sách ưu tiên và tài nguyên; worker thực thi.
7. Khi hoàn tất, phát token đầu ra, cập nhật state và đánh thức các invocation tiếp theo.

**Ready không đồng nghĩa đang chạy.** Tác vụ có thể đủ dữ liệu nhưng chờ worker, giới hạn số tác vụ in-flight hoặc demand từ downstream. Ngược lại, worker rảnh không làm một tác vụ thiếu token trở nên hợp lệ.

### 3.1. Chính sách chọn tác vụ

Scheduler có thể chọn invocation theo nhiều chính sách:

| Chính sách | Ưu điểm | Rủi ro/giới hạn |
|---|---|---|
| FIFO ready queue | Đơn giản, dễ quan sát | Tác vụ dài có thể làm tăng độ trễ của tác vụ ngắn phía sau |
| Ưu tiên (priority) | Đáp ứng công việc quan trọng | Tác vụ ưu tiên thấp có thể starvation |
| Earliest deadline first | Phù hợp khi mỗi công việc có deadline | Cần deadline và ước lượng thời gian còn lại đáng tin cậy |
| Work stealing | Phân phối tải giữa worker | Có overhead, thứ tự hoàn tất khó dự đoán |
| Fair scheduling theo tenant/key | Hạn chế một nguồn chiếm toàn bộ worker | Cần định nghĩa quota và trọng số |

Không có chính sách nào luôn tối ưu. Hãy chọn dựa trên mục tiêu throughput, latency, fairness, deadline và mức độ cô lập giữa các nguồn dữ liệu.

### 3.2. Tác vụ động và invocation identity

Một node có thể được kích hoạt nhiều lần cho nhiều bản ghi. Ví dụ cùng node `CalculateRisk` xử lý `requestId=R-1` và `requestId=R-2`. Trạng thái ready, token đã đặt chỗ và kết quả phải gắn với **invocation identity** để không ghép dữ liệu của hai yêu cầu. Một định danh có thể gồm `(nodeId, requestId, iteration)` hoặc khóa tương đương.

Nếu một tác vụ sinh thêm tác vụ con, runtime phải đăng ký quan hệ phụ thuộc mới trước khi cho phép bước hợp nhất cuối cùng kết luận đã hoàn tất. Nếu không, sink có thể phát kết quả quá sớm trong khi một nhánh động chưa được tạo hoặc chưa được tính vào số tác vụ còn lại.

## 4. Giới hạn của phân tích lịch tĩnh

Với đồ thị DAG cố định và thời gian chạy từng node đã biết, có thể tính đường găng (*critical path*) và một cận dưới cho thời gian hoàn tất. Trong dataflow động, đường đi và số lần kích hoạt có thể phụ thuộc dữ liệu, nên thời gian thực tế là biến theo từng invocation.

### 4.1. Phân tích phần chắc chắn và phần phụ thuộc dữ liệu

Giả sử pipeline xử lý một yêu cầu:

```mermaid
flowchart LR
    A["Parse: 2 ms"] --> B["Validate: 1 ms"]
    B --> C{"Có rủi ro?"}
    C -->|"Không"| E["Publish: 2 ms"]
    C -->|"Có"| D["Risk check: 8 ms"]
    D --> E
```

Nếu không có bước rủi ro, thời gian xử lý tuần tự theo đường đi là khoảng `2 + 1 + 2 = 5 ms`. Nếu có, đường đi là `2 + 1 + 8 + 2 = 13 ms`, chưa tính queueing, I/O và overhead. Nếu xác suất nhánh rủi ro là `p`, thời gian trung bình đơn giản theo mô hình này là:

\[
E[T]=(1-p)\cdot5+p\cdot13\text{ ms}.
\]

Với `p=0,1`, ta có `E[T]=5,8 ms`. Nhưng **5,8 ms là giá trị trung bình theo giả định**, không phải giới hạn latency. Nếu hệ thống có deadline 10 ms, nhánh 13 ms vẫn vi phạm deadline dù xác suất chỉ 10%.

### 4.2. Các mức phân tích

| Phương pháp | Có thể trả lời | Không tự bảo đảm |
|---|---|---|
| Lịch tĩnh cho đoạn con | Thứ tự hợp lệ và số token của vùng rate cố định | Hành vi của nhánh động ngoài vùng đó |
| Worst-case execution time (WCET) | Cận thời gian xử lý của tác vụ trong giả định phần cứng/môi trường | Thời gian chờ queue hoặc dịch vụ ngoài nếu chưa được chặn |
| Branch/loop bounds | Số nhánh hoặc vòng lặp tối đa | Cận hữu ích nếu đầu vào không có giới hạn |
| Critical path theo từng đường đi | Cận độ trễ tính toán của đường đã chọn | Thời gian queueing và tranh chấp tài nguyên |
| Profiling/percentile | Phân bố latency quan sát trong tải thử | Bảo đảm hard real-time cho mọi đầu vào |

Để có cận worst-case, cần giới hạn đầu vào, số vòng lặp, số nhánh được tạo, thời gian chạy, độ trễ dịch vụ và khả năng lập lịch. Nếu vòng lặp có thể lặp vô hạn hoặc nguồn có thể phát không giới hạn, không thể chứng minh một lịch hữu hạn hay một buffer hữu hạn chỉ từ sơ đồ.

### 4.3. Phân tích lai

Một cách thực tế là chia đồ thị thành các **vùng tĩnh** và **điểm quyết định động**. Vùng tĩnh có thể được tối ưu trước; tại điểm rẽ nhánh, runtime chọn vùng tiếp theo và tiếp tục lịch phù hợp. Ví dụ pipeline giải mã ảnh có thể có các bước cố định, nhưng nhánh OCR chỉ được tạo khi metadata cho biết ảnh chứa văn bản.

Phân tích lai giúp giữ được một phần lợi ích của SDF/static scheduling mà không giả định toàn bộ workload luôn đi qua cùng một đường.

## 5. Phương trình occupancy của một buffer

Để phân tích giới hạn bộ đệm, xét một cạnh có producer và consumer. Gọi:

- \(B(t)\): số token đang chờ trong buffer tại thời điểm `t`;
- \(B(0)\): số token ban đầu;
- \(A(t)\): tổng số token được producer ghi vào đến thời điểm `t`;
- \(D(t)\): tổng số token consumer đã lấy ra đến thời điểm `t`.

Nếu không mất token và mỗi lần ghi/đọc được tính đúng một lần:

\[
B(t)=B(0)+A(t)-D(t).
\]

Với buffer hữu hạn capacity \(K\), trạng thái hợp lệ phải thỏa:

\[
0\le B(t)\le K.
\]

Khi `B(t)=K`, hành vi tiếp theo phụ thuộc hợp đồng queue: producer bị chặn, thao tác ghi thất bại, token bị loại hoặc dữ liệu được chuyển sang lưu trữ khác. Không có một hành vi mặc định chung cho mọi runtime.

### 5.1. Ví dụ tốc độ trung bình

Giả sử producer phát trung bình \(\lambda=1.200\) token/giây, consumer xử lý \(\mu=1.000\) token/giây, buffer ban đầu rỗng. Trong khoảng ổn định mà hai tốc độ giữ nguyên:

\[
\frac{dB}{dt}\approx\lambda-\mu=200\text{ token/giây}.
\]

Nếu capacity là 5.000 token, thời gian xấp xỉ để buffer đầy:

\[
t_{full}=\frac{5.000}{1.200-1.000}=25\text{ giây}.
\]

Đây là phép ước lượng theo tốc độ trung bình, bỏ qua burst, scheduling jitter và thời gian dừng consumer. Nếu producer có thể tăng tốc hoặc consumer có thể ngừng lâu hơn, buffer có thể đầy sớm hơn.

| Thời gian | Token đã ghi | Token đã đọc | Backlog ước lượng |
|---:|---:|---:|---:|
| 0 s | 0 | 0 | 0 |
| 5 s | 6.000 | 5.000 | 1.000 |
| 10 s | 12.000 | 10.000 | 2.000 |
| 25 s | 30.000 | 25.000 | 5.000 (đầy) |

### 5.2. Khi consumer nhanh hơn producer

Nếu \(\lambda<\mu\) trong thời gian dài, backlog có xu hướng giảm sau burst. Nhưng điều đó không có nghĩa capacity nhỏ tùy ý là an toàn: producer có thể phát một burst lớn trong khoảng ngắn trước khi consumer kịp lấy dữ liệu. Cần phân tích **tốc độ tức thời và burst**, không chỉ so sánh trung bình dài hạn.

Nếu \(\lambda=\mu\), backlog có thể ổn định khi tốc độ đều nhưng không có dư địa để xử lý burst hoặc thời gian dừng. Trong hệ thống thực tế, thường cần headroom và giới hạn tải đầu vào.

## 6. Tính capacity khi biết giới hạn burst và tốc độ phục vụ

Nếu có một giới hạn đầu vào rõ ràng, có thể ước lượng buffer chặt chẽ hơn. Giả sử lượng dữ liệu đến trong bất kỳ khoảng thời gian \(\tau\) bị chặn bởi:

\[
\alpha(\tau)=\sigma+\rho\tau,
\]

trong đó \(\sigma\) là burst tối đa và \(\rho\) là tốc độ đến dài hạn. Giả sử consumer có đảm bảo phục vụ dạng rate-latency:

\[
\beta(\tau)=R\max(0,\tau-T),
\]

trong đó `R` là tốc độ phục vụ sau thời gian trễ ban đầu `T`. Với mô hình một queue đơn giản và \(R\ge\rho\), cận backlog fluid thường dùng là:

\[
B_{max}\le\sigma+\rho T.
\]

Ví dụ: burst tối đa 400 token, tốc độ đến 800 token/giây, consumer bảo đảm phục vụ ít nhất 1.200 token/giây sau độ trễ 0,25 giây:

\[
B_{max}\le400+800\cdot0,25=600\text{ token}.
\]

Do đó capacity cần ít nhất 600 token theo mô hình lý tưởng này; khi triển khai nên cộng thêm phần dự phòng cho packetization, biến động thực thi và overhead. Công thức này **chỉ đúng khi các giả định arrival/service bound thực sự được bảo đảm**; không thể lấy tốc độ trung bình đo được rồi coi đó là một giới hạn chắc chắn.

Nếu không có giới hạn burst hoặc không có mức phục vụ tối thiểu, không thể chứng minh buffer hữu hạn luôn đủ. Khi đó phải áp dụng admission control, giới hạn nguồn, backpressure, spill hoặc chính sách overflow.

## 7. Buffer hữu hạn làm thay đổi hành vi thực thi

KPN lý tưởng có kênh không giới hạn, nên writer không bị chặn do queue đầy. Máy thật có RAM hữu hạn; queue hữu hạn thường làm thay đổi điều kiện tiếp tục chạy của producer.

| Chính sách khi đầy | Hành vi | Tác động dữ liệu và lịch |
|---|---|---|
| **Block** | Producer chờ tới khi có chỗ | Tạo backpressure; có thể làm chậm toàn upstream |
| **Reject / fail** | Ghi trả lỗi hoặc từ chối token | Tác vụ phải retry hoặc chuyển lỗi; có thể làm thay đổi kết quả nếu bỏ qua |
| **Drop newest** | Loại token mới đến | Giữ dữ liệu cũ, mất dữ liệu mới |
| **Drop oldest** | Loại token cũ nhất | Ưu tiên dữ liệu mới, không phù hợp nếu cần lịch sử đầy đủ |
| **Latest/coalesce** | Gộp nhiều cập nhật thành trạng thái mới nhất | Phù hợp telemetry trạng thái, không phù hợp sự kiện cần lưu từng lần |
| **Spill-to-disk** | Chuyển backlog ra lưu trữ ngoài RAM | Tăng sức chứa nhưng thêm I/O, độ trễ và quản lý retention |

Chọn chính sách phải dựa vào ý nghĩa dữ liệu. Với giao dịch tài chính, drop token thường không chấp nhận được. Với telemetry cập nhật nhiệt độ mỗi mili giây, giữ giá trị mới nhất có thể phù hợp hơn việc lưu mọi mẫu, nếu nghiệp vụ cho phép.

### 7.1. Backpressure

Backpressure cho phép hạ nguồn báo khả năng tiếp nhận để thượng nguồn điều tiết tốc độ. Trong Reactive Streams, `Subscriber` yêu cầu số phần tử qua `Subscription.request(n)`; publisher phải tôn trọng demand theo giao thức. Khi buffer hoặc số tác vụ in-flight đạt giới hạn, hệ thống có thể giảm hoặc tạm dừng phát dữ liệu.

Backpressure giúp giới hạn lượng dữ liệu đang bay trong pipeline, nhưng không tự giải quyết mọi vấn đề:

- Không tự làm một consumer chậm xử lý nhanh hơn.
- Không tự giới hạn state mà một keyed join phải giữ để chờ đối tác.
- Không bảo đảm không deadlock nếu có chu trình phụ thuộc và buffer hữu hạn.
- Không thay thế chính sách khi nguồn bên ngoài không thể bị làm chậm, ví dụ thiết bị phát tín hiệu liên tục.

Nếu nguồn không thể dừng, cần chọn một hành vi cụ thể: lưu bền vững, drop/sample, giới hạn tốc độ ở biên nguồn hoặc từ chối dữ liệu. Backpressure chỉ hiệu quả khi tín hiệu điều tiết có thể truyền tới nơi kiểm soát được tốc độ phát.

## 8. Buffer trong join, fan-out và nhiều nhánh

Một cạnh đơn giản có một producer và một consumer. Trong mạng thực tế, join và fan-out tạo thêm state cần được tính vào bộ nhớ.

### 8.1. Join giữ dữ liệu chờ đối tác

Giả sử nhánh A phát `TaxResult(orderId)`, nhánh B phát `ShippingResult(orderId)`. Nếu A nhanh hơn B, runtime phải giữ kết quả A theo khóa cho tới khi B gửi đối tác. Dung lượng state phụ thuộc:

- số khóa đang mở;
- số bản ghi trung bình/tối đa trên mỗi khóa;
- thời gian chờ đối tác;
- cardinality 1:1, 1:N hay N:M;
- kích thước payload và metadata.

Nếu một nhánh không bao giờ phát đối tác, state có thể tăng mãi. Cần window, TTL, timeout hoặc giới hạn số bản ghi chờ trên mỗi khóa. Tuy nhiên, TTL ngắn hơn độ trễ hợp lệ có thể loại nhầm bản ghi đến muộn.

### 8.2. Fan-out và nhánh chậm

Khi một token được phát sang hai nhánh, mỗi nhánh có thể có backlog riêng. Nhánh nhanh có thể tiêu thụ đều trong khi nhánh chậm tích lũy dữ liệu. Nếu dữ liệu được copy, bộ nhớ có thể tăng theo số nhánh; nếu dùng tham chiếu immutable, chi phí payload có thể thấp hơn nhưng vẫn cần metadata và vòng đời tham chiếu.

Một chính sách `broadcast` phải định nghĩa điều gì xảy ra khi một nhánh không nhận kịp: chặn tất cả nhánh, bỏ dữ liệu riêng nhánh đó, lưu riêng backlog hay hủy subscription. Không có một lựa chọn đúng cho mọi pipeline.

### 8.3. Tổng bộ nhớ của pipeline

Ước lượng bộ nhớ cần tính cả queue, state, tác vụ đang chạy và dữ liệu tạm:

\[
M_{total}\approx\sum_e K_e\cdot S_e + M_{state}+M_{inflight}+M_{overhead},
\]

trong đó `K_e` là số token tối đa của cạnh `e`, `S_e` là kích thước trung bình hoặc cận trên của một token. Đây là ước lượng dung lượng; object header, allocator fragmentation, bản sao serialization, batch và index có thể làm chi phí thực tế cao hơn.

## 9. Deadlock và starvation khi buffer hữu hạn

Trong mạng có chu trình, các thao tác ghi chặn do queue đầy có thể tạo vòng chờ. Ví dụ:

```mermaid
flowchart LR
    A["Process A"] -->|"buffer AB đầy"| B["Process B"]
    B -->|"buffer BA đầy"| A
```

Nếu A cần ghi vào `AB` nhưng `AB` đầy, còn B cần ghi vào `BA` nhưng `BA` cũng đầy, cả hai có thể chờ mãi nếu không có tiến trình nào đọc để giải phóng chỗ. Đây là deadlock do **buffer hữu hạn và thứ tự đọc/ghi**. Kênh không giới hạn của KPN lý tưởng không có kiểu chặn ghi này, dù vẫn có thể deadlock do thiếu token đầu vào.

| Vấn đề | Dấu hiệu | Cách phân tích |
|---|---|---|
| Deadlock do thiếu token | Mọi tiến trình liên quan chờ đọc, không ai có thể tạo token cần thiết | Kiểm tra token khởi tạo và chu trình phụ thuộc |
| Deadlock do buffer đầy | Các tiến trình chờ ghi vào buffer đầy trong chu trình | Kiểm tra capacity, thứ tự thao tác và đường tiêu thụ |
| Starvation | Một tác vụ ready lâu nhưng không được scheduler chọn | Kiểm tra priority, fairness và quota |
| Executor starvation | Worker đều bị block, tác vụ giải phóng buffer không có worker chạy | Tránh block trên cùng pool hoặc dành worker cho consumer |
| Resource exhaustion | Queue/state/task tăng đến khi cạn RAM hoặc thread | Đặt quota, admission control và cảnh báo |

Một ví dụ thực tế là dùng một fixed thread pool cho cả producer và consumer. Nếu mọi worker đang chạy producer bị block ở `put()` vì queue đầy, consumer cần worker trong chính pool đó sẽ không được chạy để lấy token. Hệ thống trông như deadlock dù queue có consumer trong graph. Có thể dùng executor riêng, async/non-blocking handoff hoặc cấu hình worker đủ để đảm bảo đường giải phóng tài nguyên luôn có cơ hội chạy.

## 10. Ví dụ Java: pipeline động với queue hữu hạn

Ví dụ Java 17 dưới đây có ba giai đoạn:

1. Producer phát số từ 1 đến 12.
2. Filter chỉ chuyển số chẵn sang downstream, nên mỗi đầu vào có thể tạo 0 hoặc 1 đầu ra.
3. Sink gom mỗi 3 số chẵn thành một batch.

Hai queue có capacity hữu hạn. Khi queue đầy, `put()` chặn producer cho tới khi consumer lấy bớt dữ liệu. Đây là ví dụ đơn giản về **lịch động và backpressure bằng blocking queue**.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class DynamicBufferDemo {
    private static final int END = -1; // Dữ liệu đầu vào chỉ là số dương.

    static void produce(BlockingQueue<Integer> raw) throws InterruptedException {
        for (int value = 1; value <= 12; value++) {
            raw.put(value);
        }
        raw.put(END);
    }

    static void filterEven(BlockingQueue<Integer> raw,
                           BlockingQueue<Integer> filtered)
            throws InterruptedException {
        while (true) {
            int value = raw.take();
            if (value == END) {
                filtered.put(END);
                return;
            }
            if (value % 2 == 0) {
                filtered.put(value);
            }
        }
    }

    static void consumeBatches(BlockingQueue<Integer> filtered)
            throws InterruptedException {
        List<Integer> batch = new ArrayList<>(3);
        while (true) {
            int value = filtered.take();
            if (value == END) {
                if (!batch.isEmpty()) {
                    System.out.println("Final partial batch: " + batch);
                }
                return;
            }
            batch.add(value);
            if (batch.size() == 3) {
                System.out.println("Batch: " + batch);
                batch.clear();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> raw = new ArrayBlockingQueue<>(4);
        BlockingQueue<Integer> filtered = new ArrayBlockingQueue<>(3);

        Thread producer = new Thread(() -> runStage(() -> produce(raw)));
        Thread filter = new Thread(() -> runStage(() -> filterEven(raw, filtered)));
        Thread sink = new Thread(() -> runStage(() -> consumeBatches(filtered)));

        producer.start();
        filter.start();
        sink.start();

        producer.join();
        filter.join();
        sink.join();
    }

    @FunctionalInterface
    interface InterruptibleStage {
        void run() throws InterruptedException;
    }

    static void runStage(InterruptibleStage stage) {
        try {
            stage.run();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        }
    }
}
```

Lưu thành `DynamicBufferDemo.java`, sau đó chạy:

```bash
javac DynamicBufferDemo.java
java DynamicBufferDemo
```

Kết quả mong đợi:

```text
Batch: [2, 4, 6]
Batch: [8, 10, 12]
```

Ý nghĩa của ví dụ:

- Producer phát 12 token dữ liệu.
- Filter chỉ phát 6 token, nên số token đầu ra phụ thuộc giá trị đầu vào.
- Sink tiêu thụ theo nhóm 3 token; với dữ liệu này nó chạy hai lần.
- `raw` chỉ chứa tối đa 4 token, `filtered` tối đa 3 token.
- `put()` tạo backpressure bằng cách chặn khi queue đầy; `take()` chờ khi queue rỗng.
- `END` là token điều khiển kết thúc được dành riêng ngoài miền dữ liệu dương; hợp đồng của một hệ thống thực cần định nghĩa tín hiệu kết thúc rõ ràng.

Đây là ví dụ minh họa, không phải một triển khai production hoàn chỉnh: xử lý lỗi giữa các thread, hủy pipeline, timeout và phục hồi sau lỗi cần được bổ sung. Trong hệ thống Reactive Streams, demand thường được truyền bằng `request(n)` thay vì block thread ở `put()`.

## 11. Quy trình chọn và xác minh giới hạn buffer

Khi thiết kế một pipeline động, có thể làm theo các bước:

1. **Xác định đơn vị buffer:** token, record, byte hay batch. Nếu kích thước token biến đổi, đếm token thôi chưa đủ.
2. **Đo/giới hạn tốc độ đến:** xác định tốc độ trung bình, burst cực đại và giới hạn nguồn.
3. **Đo/giới hạn tốc độ phục vụ:** gồm thời gian xử lý, độ trễ I/O, thời gian scheduler và khả năng scale worker.
4. **Mô tả các nhánh:** nhánh nào tạo thêm tác vụ, nhánh nào lọc bỏ, số vòng lặp tối đa và cardinality join.
5. **Tính backlog theo cạnh:** dùng trace, mô hình arrival/service bound hoặc mô phỏng workload để tìm peak occupancy.
6. **Cộng state và in-flight:** gồm join state, batch, dữ liệu đang được worker giữ và network buffer.
7. **Chọn hành vi khi đầy:** block/backpressure, spill, reject, drop hoặc coalesce theo ý nghĩa nghiệp vụ.
8. **Kiểm tra deadlock/liveness:** đặc biệt với chu trình, nhiều output và executor dùng chung.
9. **Đặt cảnh báo và kiểm thử quá tải:** kiểm tra cả trường hợp burst, consumer dừng, nguồn lỗi và restart.

### 11.1. Các chỉ số nên quan sát

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Queue depth | Số token đang chờ | Tăng liên tục hoặc chạm capacity |
| Queue bytes | Dung lượng thực dùng | Token lớn khiến bộ nhớ vượt dự kiến |
| Oldest item age | Tuổi token chờ lâu nhất | Latency tăng dù throughput còn ổn |
| Arrival/service rate | Tốc độ producer và consumer | Arrival duy trì cao hơn service |
| Blocked time | Thời gian chờ `put`, `take` hoặc demand | Producer bị chặn kéo dài hoặc consumer thiếu dữ liệu |
| In-flight tasks | Tác vụ đã nhận nhưng chưa hoàn tất | Tăng không giới hạn, executor quá tải |
| Join state size | Số key/bản ghi chờ đối tác | Khóa không hoàn tất hoặc TTL không hiệu quả |
| Drop/reject/spill count | Dữ liệu bị loại, từ chối hoặc chuyển lưu trữ | Vượt ngưỡng nghiệp vụ |

Queue depth thấp không luôn có nghĩa hệ thống khỏe: consumer có thể đang xử lý một tác vụ rất lâu và giữ payload lớn ngoài queue. Cần quan sát cả tuổi dữ liệu, in-flight và thời gian xử lý.

## 12. Bài tập tự thực hành

**Bài 1 — Tính thời gian đầy buffer.** Producer phát trung bình 900 token/giây, consumer xử lý 750 token/giây. Buffer đang có 300 token và capacity là 3.000 token. Giả sử tốc độ giữ nguyên, còn bao lâu tới lúc đầy?

**Bài 2 — Phân tích nhánh động.** Một pipeline nhận 10.000 sự kiện/giây. 20% sự kiện đi qua nhánh kiểm tra bổ sung; mỗi sự kiện ở nhánh này tạo trung bình 3 tác vụ con. Hãy tính tốc độ tác vụ con được tạo. Vì sao chỉ dùng tốc độ sự kiện đầu vào để sizing queue tác vụ con là không đủ?

**Bài 3 — Tính backlog có burst.** Một nguồn có burst tối đa 250 token, tốc độ dài hạn 500 token/giây. Consumer bảo đảm phục vụ 800 token/giây sau độ trễ ban đầu 0,2 giây. Theo mô hình arrival/service bound trong bài, cận backlog là bao nhiêu token?

**Bài 4 — Chọn chính sách overflow.** Một pipeline lưu giao dịch thanh toán và một pipeline nhận telemetry nhiệt độ mới nhất. Với mỗi hệ thống, hãy đánh giá block/backpressure, spill-to-disk, drop oldest và coalesce; giải thích lựa chọn nào có thể chấp nhận về mặt nghiệp vụ.

**Bài 5 — Phân biệt deadlock.** Hai actor A và B cùng dùng queue hữu hạn trong một chu trình. A bị block khi ghi vào queue AB đầy; B bị block khi ghi vào queue BA đầy. Vì sao đây là deadlock khác với tình huống cả hai cùng chờ đọc từ hai queue rỗng?

**Bài 6 — Phân tích lịch.** Một yêu cầu có nhánh nhanh 5 ms và nhánh chậm 30 ms; sink cần cả hai kết quả. Nếu hai nhánh chạy song song, thời gian tính toán tối thiểu trước sink là bao nhiêu? Nếu scheduler chỉ có một worker, cận tuần tự là bao nhiêu (bỏ qua overhead)?

### Gợi ý đáp án

- **Bài 1:** Tốc độ tăng backlog là `900 - 750 = 150` token/giây. Chỗ còn trống là `3.000 - 300 = 2.700` token; thời gian đầy xấp xỉ `2.700 / 150 = 18 giây`.
- **Bài 2:** `10.000 × 0,2 × 3 = 6.000` tác vụ con/giây. Cần xét burst, thời gian hoàn thành mỗi task, số worker và khả năng downstream; tốc độ task có thể cao hơn nhiều số sự kiện gốc.
- **Bài 3:** `Bmax ≤ σ + ρT = 250 + 500 × 0,2 = 350` token, theo các giả định arrival/service bound đã nêu.
- **Bài 4:** Giao dịch thanh toán thường cần bảo toàn nên ưu tiên backpressure, lưu bền vững hoặc từ chối có kiểm soát; drop/coalesce thường không phù hợp. Telemetry trạng thái mới nhất có thể coalesce hoặc drop oldest nếu nghiệp vụ chỉ cần giá trị hiện tại; cần công bố rõ dữ liệu lịch sử bị mất.
- **Bài 5:** Deadlock do buffer đầy xảy ra khi mỗi actor không thể ghi vì queue đầu ra đầy; deadlock do thiếu token xảy ra khi các actor chờ đọc queue rỗng. Nguyên nhân và hướng khắc phục khác nhau: tăng/đổi capacity và thứ tự ghi so với bổ sung token khởi tạo hoặc sửa phụ thuộc.
- **Bài 6:** Với đủ hai worker, hai nhánh chạy song song nên sink sớm nhất sau `max(5,30)=30 ms`. Với một worker, hai nhánh phải chạy tuần tự nên khoảng `5+30=35 ms`, chưa tính chi phí điều phối.

## 13. Tổng kết

Dataflow động khiến lịch thực thi và lượng token phát ra phụ thuộc dữ liệu, nhánh được chọn, vòng lặp và độ trễ runtime. Vì vậy, một lịch tuần hoàn cố định thường không mô tả đủ mọi lần chạy; scheduler phải cập nhật tập tác vụ ready và chọn invocation theo phụ thuộc, tài nguyên và chính sách ưu tiên. Phân tích vẫn có thể thực hiện trên các vùng tĩnh, các cận số vòng lặp, thời gian tác vụ và giới hạn tải đã được chứng minh.

Giới hạn buffer phải dựa trên phương trình occupancy \(B(t)=B(0)+A(t)-D(t)\), tốc độ đến/phục vụ, burst, thời gian chờ và lượng state trong join/fan-out. Queue hữu hạn giúp kiểm soát bộ nhớ nhưng có thể tạo backpressure, block, mất dữ liệu hoặc deadlock tùy chính sách. Khi xây dựng **DATAFLOW_PROGRAMMING**, hãy xác định rõ hành vi khi đầy, bảo đảm đường tiêu thụ có thể tiếp tục chạy, quan sát backlog/in-flight và kiểm thử quá tải để giữ pipeline đúng và có khả năng tiến triển.
