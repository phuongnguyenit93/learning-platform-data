# Các giả thiết khác nhau về kênh, trạng thái và bộ lập lịch

Trong **dataflow programming**, một chương trình thường được mô tả bằng đồ thị: **nút** biểu diễn toán tử hoặc tác vụ; **cạnh** biểu diễn dữ liệu hay quan hệ phụ thuộc giữa các nút. Cùng một đồ thị trực quan `Source → Transform → Sink` có thể được thực thi theo nhiều cách rất khác nhau. Có hệ thống truyền từng phần tử qua hàng đợi FIFO, có hệ thống chỉ truyền một kết quả của `Future`, có hệ thống yêu cầu người nhận cấp tín hiệu nhu cầu và có hệ thống phát sự kiện rồi tự quản lý bộ đệm. Một số toán tử không giữ trạng thái; số khác phải duy trì bộ đếm, cửa sổ hoặc bảng tra cứu qua nhiều lần xử lý.

Vì vậy, khi nói đến **mô hình dataflow**, chỉ vẽ nút và cạnh là chưa đủ. Ta cần xác định ba nhóm giả thiết:

1. **Kênh (channel):** dữ liệu được truyền dưới dạng gì, theo thứ tự nào, có bộ đệm hay không, khi kênh đầy thì điều gì xảy ra, lỗi hoặc truyền trùng được xử lý thế nào?
2. **Trạng thái (state):** toán tử có nhớ dữ liệu trước đó hay không, trạng thái thuộc về khóa hay worker, được đồng bộ và khôi phục ra sao?
3. **Bộ lập lịch (scheduler):** khi nào nút đủ điều kiện chạy, ai quyết định thời điểm chạy, bao nhiêu nút có thể chạy đồng thời và một nút được kích hoạt mấy lần?

Ba nhóm giả thiết này quyết định cách thiết kế **pipeline, ghép luồng, backpressure, thực thi phân tán**, đồng thời giải thích sự khác biệt giữa các cách hiện thực bằng `CompletableFuture`, `Flow`/Reactive Streams, đồ thị batch và các engine streaming.

## 1. Cùng topology, nhiều ngữ nghĩa thực thi

Xét đồ thị giám sát giao dịch:

```mermaid
flowchart LR
    S["Giao dịch"] --> V["Validate"]
    V --> E["Enrich"]
    E --> G["GroupBy(customerId)"]
    G --> A["Aggregate"]
    A --> K["Ghi báo cáo"]
```

Đồ thị cho biết luồng phụ thuộc của bài toán, nhưng vẫn để ngỏ rất nhiều câu hỏi:

- `S` phát một **tập hữu hạn** hay một **chuỗi sự kiện không kết thúc**?
- `V` chỉ chạy khi đủ cả batch hay xử lý **mỗi phần tử ngay khi đến**?
- Cạnh `V → E` có **hàng đợi giới hạn** không? Nguồn có được phép phát khi `E` đang chậm?
- Các sự kiện cùng `customerId` có giữ **thứ tự** hay được chia song song tùy ý?
- `Aggregate` tính tổng của **toàn bộ tập**, **từng cửa sổ thời gian** hay **giá trị tăng dần**?
- Nếu worker hỏng sau khi ghi báo cáo nhưng trước khi xác nhận, hệ thống sẽ chạy lại thế nào?

Không có câu trả lời chung cho mọi framework. Hai hiện thực có cùng hình vẽ vẫn có thể khác nhau về kết quả cuối, thời điểm xuất kết quả, mức tiêu thụ bộ nhớ và hành vi khi lỗi.

**Nguyên tắc:** mọi giả thiết ảnh hưởng đến *đúng/sai của kết quả* phải là một phần hợp đồng xử lý; những lựa chọn về cách cấp phát tài nguyên cũng phải được làm rõ để đánh giá hiệu năng và khả năng vận hành.

## 2. Những giả thiết quan trọng về kênh truyền dữ liệu

**Kênh** là cơ chế kết nối một đầu ra của nút với một hay nhiều đầu vào của nút khác. Kênh có thể chỉ là một lời gọi hàm, một future hoàn tất một lần, một buffer trong RAM, một hàng đợi bền vững hoặc luồng qua mạng.

| Trục giả thiết | Các lựa chọn phổ biến | Điều cần làm rõ |
| --- | --- | --- |
| Đơn vị truyền | Một giá trị, một batch, một token, một dòng bản ghi | Nút được kích hoạt một hay nhiều lần? |
| Cách truyền | Đồng bộ, bất đồng bộ; push, pull, demand-driven | Producer có phải đợi consumer không? |
| Bộ đệm | Không có buffer, có giới hạn, phát triển không giới hạn | Khi downstream chậm thì chuyện gì xảy ra? |
| Thứ tự | FIFO từng kênh, thứ tự theo khóa, hoặc không bảo đảm thứ tự | `onNext`/join có thể nhận dữ liệu đảo thứ tự không? |
| Phân phối | Một-một, fan-out, broadcast, partition theo khóa | Bản ghi nào đến đúng worker cần nó? |
| Vòng đời | EOF, `onComplete`, `onError`, cancel, kết nối dài hạn | Phân biệt nguồn tạm rảnh và nguồn đã kết thúc |
| Độ tin cậy | Truyền có thể mất/trùng, có ACK, lưu bền hoặc phát lại | Bản ghi đã xử lý có thể xuất hiện lần nữa không? |
| Vị trí | Nội bộ một tiến trình hoặc qua mạng | Có chi phí serialize, network, timeout, partition? |

Những lựa chọn ở bảng này có liên quan, nhưng không hoàn toàn suy ra nhau. Ví dụ, **bất đồng bộ** không có nghĩa bộ đệm **vô hạn**; **FIFO** không có nghĩa không bao giờ mất bản ghi; **có ACK** không tự bảo đảm mỗi tác dụng phụ chỉ xảy ra đúng một lần.

### 2.1. Kênh đồng bộ và bất đồng bộ

Ở cơ chế đồng bộ kiểu lời gọi trực tiếp, producer có thể gọi `consumer.accept(value)` và chỉ tiếp tục sau khi hàm trả về. Khi consumer chậm, producer cũng chậm theo. Cách này giảm nhu cầu hàng đợi ở ranh giới đó nhưng có thể tạo chuỗi gọi hàm dài và lan truyền độ trễ.

Ở cơ chế bất đồng bộ, producer đưa dữ liệu vào một kênh rồi tiếp tục công việc khác. Consumer có thể chạy trên executor riêng. Điều này mở cơ hội chạy song song, nhưng cần quy định **dung lượng hàng đợi**, cơ chế đánh thức consumer, và hành vi khi queue đầy.

```text
Đồng bộ:
Producer -- gọi trực tiếp --> Consumer
Producer chỉ đi tiếp sau khi Consumer trả về

Bất đồng bộ:
Producer --> [buffer/queue] --> Consumer
            ^ giới hạn?    ^ lịch chạy?
```

Một future của Java như `CompletableFuture<T>` thường biểu diễn **một kết quả hoặc một lỗi cuối cùng**. Nó không tương đương với một kênh phát nhiều phần tử. Các chuỗi `thenApply`, `thenCombine`, `thenCompose` khai báo phụ thuộc giữa các kết quả hữu hạn; nếu muốn xử lý nguồn dài hạn, cần một cơ chế truyền và điều tiết nhiều phần tử.

### 2.2. Push, pull và demand

- **Push:** upstream chủ động chuyển phần tử đến downstream. Cần cơ chế để không phát vượt khả năng xử lý thực tế.
- **Pull:** downstream chủ động yêu cầu đọc phần tử tiếp theo, ví dụ `Iterator.next()` trong xử lý đồng bộ.
- **Demand-driven:** downstream thông báo trước lượng dữ liệu có thể nhận; trong Reactive Streams, `Subscription.request(n)` tăng nhu cầu đang tồn tại đối với tối đa `n` phần tử tiếp theo.

```mermaid
flowchart LR
    subgraph PUSH["Push"]
        P1["Producer"] -->|"data"| C1["Consumer"]
    end
    subgraph DEMAND["Theo nhu cầu"]
        C2["Subscriber"] -->|"request(n)"| P2["Publisher"]
        P2 -->|"onNext"| C2
    end
```

Trong một subscription Reactive Streams tuân thủ hợp đồng, publisher không được gửi nhiều `onNext` hơn lượng demand còn lại. Tuy nhiên, một thư viện có thể **đệm** phần tử tại nơi khác trước khi đến subscriber: điều tiết demand không đồng nghĩa mọi buffer ở mọi tầng đều có giới hạn tự động.

### 2.3. FIFO, thứ tự theo khóa và phép ghép

**FIFO trên một kênh** nghĩa là những phần tử đặt vào kênh theo thứ tự A, B, C sẽ được lấy ra theo đúng thứ tự đó, trong phạm vi bảo đảm của kênh. Điều đó **không tạo ra thứ tự toàn cục** khi có nhiều producer hoặc nhiều partition độc lập.

Chẳng hạn có hai kênh:

```text
orders:   O1 --> O2 --> O3
payments: P2 --> P1 --> P3
```

Nếu ghép đơn với thanh toán theo **vị trí đến**, hệ thống có thể ghép nhầm `O1` với `P2`. Một phép join theo nghiệp vụ phải định nghĩa **khóa tương quan**, ví dụ `orderId`, và nếu xử lý stream phải cân nhắc thêm timeout, dữ liệu muộn hoặc cửa sổ thời gian.

**Kết luận cho kênh:** cần nói rõ bảo đảm thứ tự áp dụng ở đâu: toàn luồng, từng partition, từng khóa, từng subscription hay không có bảo đảm.

## 3. Kênh có giới hạn và điều kiện sẵn sàng

Giả sử một nút `Join(A, B)` cần một giá trị từ mỗi đầu vào. Một mô hình có thể kích hoạt nút khi **cả hai token** đã sẵn sàng; mô hình khác ghép theo khóa và cần đợi nhiều sự kiện không đồng bộ, thậm chí đợi hết cửa sổ. Khả năng chạy của nút vì thế phụ thuộc vào cả **quy tắc kích hoạt** và trạng thái kênh.

```mermaid
flowchart TD
    A["Kênh A"] --> J{"Đã đủ input theo ngữ nghĩa join?"}
    B["Kênh B"] --> J
    J -->|"Chưa"| W["Lưu / đợi / timeout theo chính sách"]
    J -->|"Rồi"| R["Đưa tác vụ vào tập READY"]
    R --> X{"Executor còn tài nguyên?"}
    X -->|"Chưa"| Q["Chờ hàng đợi lập lịch"]
    X -->|"Có"| P["Chạy phép join"]
```

**Ready khác running:** nút có dữ liệu hợp lệ chưa chắc chạy ngay, vì còn phải chờ CPU, worker, kết nối hoặc quota.

**Backpressure khác starvation:** nếu downstream chậm và buffer đầy, upstream có thể bị chặn do backpressure; nếu kênh có dữ liệu nhưng scheduler mãi không cấp lượt cho một tác vụ, đó là vấn đề công bằng lập lịch. Hai triệu chứng đều làm chậm pipeline nhưng nguyên nhân khác nhau.

### Ví dụ định lượng về hàng đợi

Nguồn phát **1.200 sự kiện/giây**, sink xử lý ổn định **850 sự kiện/giây**. Nếu không điều tiết, backlog tăng trung bình:

\[
\Delta q / \Delta t = 1.200 - 850 = 350 \text{ sự kiện/giây}.
\]

Sau 60 giây tải không đổi, backlog tăng khoảng **21.000 sự kiện**. Nếu kênh có thể chứa tối đa 5.000 sự kiện và bắt đầu rỗng, nó chạm giới hạn sau khoảng **14,3 giây** trong mô hình đơn giản, khi tốc độ đầu vào/đầu ra không đổi.

Khi đến giới hạn, một hợp đồng kênh phải quy định rõ: **chờ**, **giảm tốc nguồn**, **từ chối**, **loại bỏ có kiểm soát** hoặc **ghi vào hàng đợi bền vững**. Không có giải pháp nào phù hợp mọi nghiệp vụ. Với giao dịch tài chính, tùy tiện loại bỏ sự kiện thường không chấp nhận được; với dữ liệu đo đạc có tính thay thế, một chính sách lấy mẫu có thể phù hợp nếu được chấp thuận.

## 4. Các giả thiết về trạng thái của toán tử

Một toán tử **stateless** chỉ cần phần tử đầu vào hiện tại để tạo kết quả. Một toán tử **stateful** phải ghi nhớ dữ liệu giữa nhiều lần kích hoạt.

| Kiểu trạng thái | Ví dụ | Hệ quả |
| --- | --- | --- |
| Không trạng thái | `map(x -> x * 2)`, `filter(valid)` | Dễ chia song song nếu không có side effect |
| Trạng thái cục bộ một task | Bộ đếm số phần tử task đã đọc | Khi thay đổi task có thể phải gộp hoặc chuyển state |
| Trạng thái theo khóa (keyed state) | Tổng tiền theo `customerId` | Cần định tuyến cùng khóa tới nơi giữ trạng thái tương ứng |
| Trạng thái cửa sổ | Số yêu cầu theo từng phút | Cần định nghĩa window, thời gian, dữ liệu đến muộn |
| Trạng thái dùng chung | Cache hoặc bảng chung cho nhiều worker | Cần đồng bộ, giao dịch hoặc quy tắc nhất quán |
| Trạng thái ngoài hệ thống | DB, broker, dịch vụ thanh toán | Retry/cancel có thể tạo tác dụng phụ ngoài pipeline |

Đối với một hàm không trạng thái và thuần túy, cùng đầu vào sẽ tạo cùng đầu ra; runtime có thể thử lại hoặc phân phối công việc linh hoạt hơn. Đối với toán tử có state, việc **chuyển worker** hay **chạy lại** phải đi kèm cách phục hồi hoặc chuyển trạng thái đúng.

### 4.1. State theo khóa và quy tắc sở hữu

Giả sử ta cần tính tổng tiền đã mua của từng khách hàng:

```text
events:
  (C1, 100), (C2, 50), (C1, 70), (C2, 20)

state:
  C1 -> 170
  C2 -> 70
```

Một cách phân phối thông dụng là đặt mọi sự kiện cùng khóa vào cùng một partition:

```text
partition(customerId) = hash(customerId) mod parallelism
```

Điều này tạo cơ sở cho việc tuần tự hóa các cập nhật của một khóa. Tuy nhiên, nó chỉ hoạt động nếu giao thức định tuyến, quản lý state và quyền sở hữu partition phù hợp; việc có cùng hash **không tự bảo đảm** update an toàn khi hai worker cùng ghi một state bên ngoài.

Khi tăng số partition, nhiều khóa có thể chuyển sang vị trí mới. Runtime phải giải quyết **state migration**, **rebalance** và sự liên tục của offset hoặc dữ liệu đang xử lý. Nếu một khóa nhận 80% lưu lượng, một partition có thể trở thành điểm nghẽn (**hot key**) dù tổng số worker rất nhiều.

### 4.2. Mutable state, thứ tự và tính xác định

Nếu nhiều tác vụ cùng cập nhật biến `count++` không đồng bộ, hệ thống có thể mất lần tăng do race condition. Cần một trong các cơ chế: chỉ một tác vụ sở hữu state, hàng đợi cập nhật tuần tự, đồng bộ/atomic hoặc giao dịch.

Ngay cả khi không có race, **thứ tự thực thi** vẫn có thể làm thay đổi kết quả với toán tử không giao hoán:

```text
state ban đầu: x = 10
event A: x = x * 2
event B: x = x + 3

A rồi B: 23
B rồi A: 26
```

Vì thế, lời hứa "xử lý song song" không đồng nghĩa kết quả bất biến theo thứ tự. Nếu nghiệp vụ yêu cầu thứ tự, hãy quy định thứ tự trong **hợp đồng logic** và triển khai cơ chế vật lý bảo đảm nó, thường ít nhất theo từng khóa.

### 4.3. Trạng thái của streaming theo thời gian

Trong streaming, state thường gắn với **window**: `[10:00, 10:01)`, `[10:01,10:02)`,...; dữ liệu có thể đến ngoài thứ tự theo timestamp. Cần phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra theo dữ liệu nguồn.
- **Processing time:** thời điểm runtime xử lý sự kiện.
- **Watermark:** tín hiệu tiến triển thời gian sự kiện theo ngữ nghĩa engine; giúp quyết định khi nào kích hoạt cửa sổ.
- **Late event policy:** bỏ qua, cập nhật kết quả, phát bản đính chính hoặc chờ thêm.

Watermark không phải lời bảo đảm tuyệt đối rằng không bao giờ còn dữ liệu cũ. Nếu watermark kích hoạt xuất kết quả nhưng hệ thống cho phép các sự kiện đến muộn, **phát kết quả đầu tiên**, **dừng nhận late events** và **xóa state** có thể là ba mốc khác nhau.

### 4.4. Trạng thái bền vững, checkpoint và khôi phục

Một task có state trong RAM nhưng không có checkpoint thường mất dữ liệu khi tiến trình chết. Runtime phân tán có thể lưu **checkpoint/snapshot** gồm trạng thái toán tử cùng vị trí tiến độ nguồn; khi restart, nó phục hồi và phát lại dữ liệu từ điểm nhất quán với snapshot đó.

```text
offset 100 -> 101 -> 102 -> [checkpoint K] -> 103 -> 104
                          |
                        restart
                          |
                 restore state(K) + replay theo hợp đồng
```

**Checkpoint không đồng nghĩa exactly-once của mọi hệ thống ngoài.** Một sink đã thực hiện chuyển tiền thành công nhưng crash trước khi nhận ACK có thể khiến cùng sự kiện được thực thi lại. Muốn tránh tác dụng phụ trùng cần phối hợp checkpoint/transaction, mã chống trùng (idempotency key) hoặc giao thức ghi thích hợp. Tính đúng đắn ở đây gắn với cả **state**, **kênh phát lại** và **scheduler retry**.

## 5. Những giả thiết về bộ lập lịch và thời điểm nút chạy

**Scheduler** chọn task đủ điều kiện; **executor/worker** thực sự chạy task. Việc một nút có dữ liệu sẵn sàng không có nghĩa nó lập tức được cấp tài nguyên.

Các mô hình phổ biến:

| Chính sách | Cách hoạt động | Phù hợp và giới hạn |
| --- | --- | --- |
| Static schedule | Lịch có thể tính trước khi chạy, đôi khi lặp tuần hoàn | Hiệu quả nếu số phần tử tiêu thụ/phát ra biết trước; ít linh hoạt khi dữ liệu động |
| Data-driven / demand-ready | Nút được kích hoạt khi đầu vào hợp lệ đã có | Hợp với DAG, event-driven pipeline; cần hàng đợi và quản lý đồng thời |
| Demand-driven / pull | Phía sau yêu cầu dữ liệu thì phía trước mới tính | Tiết kiệm phần việc không được yêu cầu; có thể tăng độ trễ khi cần dữ liệu |
| Eager / push | Tác vụ trước đẩy kết quả ngay khi có | Độ trễ tốt khi pipeline rảnh; cần backpressure |
| Priority / deadline | Chọn việc có độ ưu tiên cao hoặc thời hạn gần | Có nguy cơ khiến tác vụ ưu tiên thấp thiếu lượt |
| Work stealing | Worker rảnh lấy việc từ hàng đợi worker khác | Giúp cân bằng tải, cần chi phí phối hợp và chú ý locality/state |
| Placement-aware | Ưu tiên chạy nơi gần dữ liệu hoặc state | Giảm truyền mạng; đôi khi phải đổi lấy cân bằng tài nguyên |

**Static** và **dynamic** mô tả mức độ quyết định lịch trước hay trong khi chạy; **push** và **pull** mô tả cách yêu cầu dữ liệu; **priority** và **work stealing** là kỹ thuật lập lịch tài nguyên. Chúng là các trục có thể phối hợp, không phải một danh sách lựa chọn loại trừ nhau.

### 5.1. Lịch tĩnh và tốc độ token

Trong **Synchronous Dataflow (SDF)**, mỗi lần nút được kích hoạt có thể tiêu thụ và phát một số token **cố định, đã biết** trên các kênh. Điều này cho phép phân tích tỷ lệ sản xuất/tiêu thụ để tìm một lịch lặp ổn định.

Ví dụ:

```text
Producer P --(mỗi lần P phát 2 token)--> Consumer C
Consumer C: mỗi lần lấy 1 token

Lịch cân bằng: chạy P một lần, C hai lần.
```

Giả sử cạnh có sẵn dung lượng tương ứng và không có phụ thuộc khác, lịch trên bảo toàn số token qua một chu kỳ. Trong đồ thị SDF tổng quát, còn cần giải các phương trình cân bằng của tất cả cạnh, kiểm tra có lịch hợp lệ, deadlock và yêu cầu buffer. Đồ thị bất kỳ không nhất thiết tồn tại lịch tĩnh hữu hạn, nhất quán.

### 5.2. Lịch động và điều kiện nút sẵn sàng

Trong dataflow động, tốc độ phát/tiêu thụ và nhánh được thực hiện có thể phụ thuộc dữ liệu:

```text
Filter:
  vào một bản ghi
  ra 0 hoặc 1 bản ghi tùy điều kiện
```

Nếu số phần tử phát ra không cố định, ta không thể luôn tính trước toàn bộ lịch chỉ từ topology. Scheduler cần theo dõi token, phụ thuộc, kênh, trạng thái và khả năng xử lý thực tế.

Đối với nút có nhiều đầu vào, phải chọn rõ **điều kiện kích hoạt**: cần đủ một token từ mỗi cạnh, lấy bất kỳ đầu vào nào, ghép theo khóa, hay chờ dữ liệu của cả cửa sổ. Hai runtime khác nhau có thể đưa cùng một nút vào `READY` ở các thời điểm khác nhau nếu định nghĩa khác nhau.

### 5.3. Fairness, blocking và deadlock

Một scheduler chỉ ưu tiên việc mới có thể khiến nhánh ưu tiên thấp bị **starvation**. Hệ thống thực tế thường cần giới hạn ưu tiên, quota hoặc chính sách fairness.

Deadlock có thể xuất hiện nếu:

- Một vòng phụ thuộc chỉ có các nút chờ nhau mà không có token/trạng thái khởi đầu.
- Hai task giữ tài nguyên và chờ tài nguyên của nhau.
- Một worker trong pool nhỏ gọi `join()` hoặc `get()` để đợi một task khác đang xếp hàng trong **chính pool ấy**, trong khi không còn worker nào rảnh.
- Các kênh bounded tạo vòng chặn theo cách triển khai, nếu không có lịch hoặc quy tắc phát/nhận hợp lệ.

Trong vòng phản hồi, cần quy định **token ban đầu**, điều kiện lặp hoặc cơ chế tiến triển; scheduler không thể tự suy ra điểm khởi đầu chỉ từ hình vẽ.

## 6. Những mô hình dataflow thường gặp và các giả thiết tiêu biểu

Các mô hình sau không phải là những phiên bản thay thế hoàn toàn của nhau. Một framework có thể kết hợp nhiều khía cạnh, ví dụ lịch động, channel bounded và state theo khóa.

| Mô hình/cách tiếp cận | Kênh và dữ liệu | Trạng thái | Lập lịch và hoàn thành |
| --- | --- | --- | --- |
| **DAG tác vụ hữu hạn** | Cạnh phụ thuộc; mỗi task thường có một kết quả hữu hạn | Có thể không state, hoặc có state trong tác vụ | Task chạy sau khi các đầu vào bắt buộc sẵn sàng; job hoàn tất khi các đầu ra bắt buộc xong |
| **Synchronous Dataflow (SDF)** | Tỷ lệ tiêu thụ/phát token cố định, biết trước | Có thể lưu token/trạng thái giữa các lần kích hoạt | Có thể phân tích lịch lặp tĩnh khi đồ thị hợp lệ |
| **Kahn Process Networks (KPN)** | Kênh FIFO một người ghi/một người đọc theo mô hình chuẩn; đọc chặn, ghi không chặn, hàng đợi về mặt lý thuyết không giới hạn | Mỗi process có state cục bộ | Các process tiến triển khi đọc được dữ liệu; tính xác định trong những điều kiện của mô hình |
| **Dynamic/token-driven dataflow** | Số token phát ra có thể phụ thuộc dữ liệu | Có thể có state theo tác vụ hoặc khóa | Kích hoạt động khi điều kiện dữ liệu thỏa mãn |
| **Reactive Streams** | Luồng nhiều phần tử theo subscription; `request(n)` biểu diễn demand; terminal signals | Phụ thuộc toán tử/thư viện, không được giao thức định nghĩa toàn diện | Giao thức quy định tín hiệu và luồng demand; executor và parallelism do triển khai quyết định |
| **`CompletableFuture` trong Java** | Một kết quả hoàn tất (hoặc lỗi) cho mỗi future; nối bằng completion stage | State bên ngoài có thể tồn tại nhưng API future không quản lý checkpoint | Continuation kích hoạt khi phụ thuộc hoàn tất; biến thể `Async` có thể chọn executor |

### 6.1. Cẩn thận với mô hình KPN

**Kahn Process Networks** là mô hình lý thuyết trong đó các process xác định giao tiếp qua kênh FIFO, phép **đọc có thể chặn** cho đến khi có token, còn phép **ghi được giả thiết không chặn** với kênh có sức chứa không bị giới hạn trong mô hình.

Trong các điều kiện mô hình (process xác định, quy tắc đọc/ghi phù hợp), kết quả quan sát được có tính xác định, dù interleaving của scheduler khác nhau. Nhưng hàng đợi **không giới hạn** là giả thiết lý thuyết; máy thực tế phải dùng bộ nhớ hữu hạn. Việc giới hạn buffer có thể ảnh hưởng tiến triển và dẫn tới deadlock nếu thiết kế sai. Vì vậy không thể lấy trực tiếp tất cả bảo đảm lý thuyết của KPN để suy ra bảo đảm của một runtime dùng bounded queue.

### 6.2. Cẩn thận với mô hình Reactive Streams

Reactive Streams định nghĩa giao thức tín hiệu giữa **Publisher**, **Subscriber** và **Subscription**. Giao thức này có trật tự tín hiệu và cơ chế demand, nhưng **không tự xác định** số partition, vị trí worker, checkpoint hoặc tính đúng một lần khi ghi ra hệ thống ngoài. Các thư viện triển khai có thể cung cấp thêm toán tử và scheduler riêng.

`CompletableFuture` lại giải quyết bài toán khác: phụ thuộc giữa những kết quả bất đồng bộ hữu hạn. Một chuỗi futures có thể tạo DAG rất rõ ràng nhưng không tạo ra cơ chế `request(n)` cho hàng triệu sự kiện chỉ bằng việc nối `thenApply`.

## 7. Ghép luồng: quyết định sai về giả thiết gây sai kết quả

Xét hệ thống kết hợp hai nguồn:

```mermaid
flowchart LR
    O["Order events"] --> J["Join"]
    P["Payment events"] --> J
    J --> R["Emit paid order"]
```

Giả sử:

```text
Order:   (O1, 100), (O2, 200)
Payment: (O2, paid), (O1, paid)
```

Ghép theo **vị trí đến** sẽ sai. Ghép theo **`orderId`** sẽ đúng quan hệ nghiệp vụ nhưng cần quản lý state chờ đối ứng. Nếu sự kiện thanh toán của O1 đến muộn, runtime phải biết giữ bao lâu; nếu hai nguồn không kết thúc, không thể đợi vô hạn mọi đơn hàng mà không có chính sách timeout, cửa sổ hoặc TTL.

Các lựa chọn có tác động:

| Giả thiết | Lựa chọn sai gây ra điều gì? | Quy định nên có |
| --- | --- | --- |
| Kênh và thứ tự | Ghép O1 với thanh toán O2 | Join theo khóa nghiệp vụ, không dựa vào thời điểm đến |
| Trạng thái | Mất payment đang chờ khi restart | State bền vững/khôi phục và timeout/TTL |
| Lập lịch | Một nhánh nhanh làm đầy buffer của nhánh chậm | Bounded buffer, demand/backpressure và fairness |
| Delivery | Payment gửi lại sau retry tạo kết quả trùng | Deduplication hoặc idempotent sink |
| Thời gian | Payment đến muộn bị bỏ ngoài ý muốn | Window, watermark, late-event policy rõ ràng |

Từ ví dụ này thấy rõ: **kênh quyết định dữ liệu đi và được bảo đảm thế nào; state ghi nhớ những gì đã thấy; scheduler quyết định khi nào kết hợp và chạy phép toán**.

## 8. Ví dụ Java: kênh có demand và state của subscriber

Mã sau dùng `java.util.concurrent.Flow` và `SubmissionPublisher` trên Java 17+ để minh họa **một kênh bất đồng bộ có buffer giới hạn**, **request từng phần tử** và **trạng thái cục bộ của subscriber**. Nó không giả lập distributed streaming hay bảo đảm exactly-once.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class ChannelStateSchedulerDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch finished = new CountDownLatch(1);

        try {
            try (SubmissionPublisher<Integer> source =
                     new SubmissionPublisher<>(executor, 8)) {

                source.subscribe(new Flow.Subscriber<Integer>() {
                    private Flow.Subscription subscription;
                    private int sum;

                    @Override
                    public void onSubscribe(Flow.Subscription s) {
                        subscription = s;
                        subscription.request(1);
                    }

                    @Override
                    public void onNext(Integer value) {
                        sum += value; // State cục bộ của subscription.
                        System.out.println("received=" + value + ", sum=" + sum);
                        subscription.request(1);
                    }

                    @Override
                    public void onError(Throwable error) {
                        System.err.println("error=" + error);
                        finished.countDown();
                    }

                    @Override
                    public void onComplete() {
                        System.out.println("completed, total=" + sum);
                        finished.countDown();
                    }
                });

                for (int i = 1; i <= 10; i++) {
                    source.submit(i);
                }

                source.close(); // Phát terminal completion sau dữ liệu đã nhận.
                if (!finished.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Timed out");
                }
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Lưu tệp thành `ChannelStateSchedulerDemo.java`, biên dịch và chạy bằng JDK 17 trở lên:

```text
javac ChannelStateSchedulerDemo.java
java ChannelStateSchedulerDemo
```

Trong điều kiện bình thường, subscriber nhận các số từ 1 đến 10 theo thứ tự của **một publisher/một subscription** và in tổng cuối **55**.

Phân tích ba nhóm giả thiết của chương trình:

1. **Kênh:** `SubmissionPublisher` dùng cơ chế phát bất đồng bộ và bộ đệm cho subscriber. Đối số `8` là dung lượng đề nghị; dung lượng hiệu dụng có thể được làm tròn theo cách triển khai. Khi buffer bị chiếm và subscriber không theo kịp, `submit` có thể chờ, thay vì tích lũy dữ liệu vô hạn. Một ứng dụng thật vẫn phải quản lý tốc độ tạo dữ liệu ở tầng nguồn.
2. **State:** biến `sum` tồn tại trong instance subscriber và chỉ phục vụ phép tổng trong lần chạy này. Nó không tự bền vững qua restart, không được chia theo khóa và không có checkpoint.
3. **Lập lịch:** executor một luồng chạy các callback bất đồng bộ. `request(1)` giới hạn số phần tử đang được subscriber yêu cầu; nó không hứa hẹn mọi thành phần của ứng dụng đều chỉ chứa đúng một phần tử trong bộ nhớ.

`onComplete` báo nguồn đã hoàn tất bình thường cho subscription. Nếu subscriber gọi `cancel()`, đó là hành động dừng nhận phần tử, **không đồng nghĩa** với `onComplete`. Nếu một callback báo lỗi, phải kiểm tra đường đi `onError` hoặc cách thư viện xử lý lỗi; không nên mặc định mọi exception đều được phát đến sink theo cùng một cách.

### So sánh với `CompletableFuture`

Để xử lý **một lần tính tổng hữu hạn** theo phụ thuộc, có thể dùng:

```java
CompletableFuture<Integer> left = CompletableFuture.supplyAsync(() -> 20, executor);
CompletableFuture<Integer> right = CompletableFuture.supplyAsync(() -> 35, executor);
CompletableFuture<Integer> total = left.thenCombineAsync(
        right, Integer::sum, executor);
System.out.println(total.join()); // 55
```

Ở đây `left`, `right` là **hai kết quả một lần**, `thenCombineAsync` chờ cả hai hoàn tất thành công rồi gửi phép kết hợp đến executor. Không có buffer sự kiện dài hạn, không có `onNext`, và không có giao thức demand. Mã này là **đoạn minh họa** sử dụng một `executor` đã được khởi tạo; quản lý vòng đời executor vẫn cần được thực hiện ở chương trình chứa nó.

## 9. Thực thi phân tán làm giả thiết phức tạp hơn

Khi các nút chạy trên nhiều máy, một cạnh có thể biến thành kết nối mạng, hàng đợi và cơ chế lưu bền. Ba nhóm giả thiết phải được xét xuyên suốt mạng:

**Với kênh:** mạng có thể chậm, đứt, truyền trùng hoặc đổi thứ tự giữa các đường truyền; cần biết partition, ACK, retry và giới hạn dữ liệu in-flight.

**Với state:** cần biết state nằm trên worker nào, có được replication/checkpoint không, khả năng tái phân phối partition và quy trình khôi phục.

**Với scheduler:** phải phân công task gần dữ liệu khi có ích, cân đối tải, thử lại sau mất worker, duy trì fairness và tôn trọng nguồn/tác vụ không thể di chuyển tùy ý.

Ví dụ, tăng số worker từ 4 lên 8 có thể giúp xử lý stateless `map` nhanh hơn. Nhưng nếu 90% sự kiện nằm ở một `customerId`, state theo khóa của khách đó có thể vẫn ở một partition duy nhất; bottleneck không biến mất. Tách một khóa nóng thành nhiều phần chỉ hợp lệ khi phép tổng hợp **có thể gộp** mà vẫn bảo toàn ngữ nghĩa (chẳng hạn đếm trong cùng cửa sổ), và phải có cơ chế hợp nhất kết quả.

Đối với sink có tác dụng phụ, việc scheduler chạy lại một task sau lỗi mạng có thể khiến dữ liệu được ghi hai lần nếu thiếu idempotency. Không thể suy ra **exactly-once end-to-end** chỉ từ việc transport có ACK hoặc engine có checkpoint.

## 10. Ma trận lựa chọn giả thiết theo nhu cầu

| Nhu cầu hệ thống | Giả thiết nên thiết kế/kiểm tra | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| Batch hữu hạn xử lý một lần | Phụ thuộc DAG, nguồn có EOF, kết thúc sink, chính sách retry | Báo thành công khi còn công việc chưa ghi |
| Streaming tốc độ cao | Kênh bounded, demand/backpressure, concurrency giới hạn | OOM, backlog tăng, trễ ngày càng lớn |
| Tổng hợp theo khách hàng | Partition theo khóa, state nhất quán, xử lý hot key | Race hoặc mất/lặp dữ liệu trong state |
| Ghép hai luồng bất đồng bộ | Correlation key, buffering/TTL, window, late events | Ghép nhầm, mất sự kiện, state tăng vô hạn |
| Nguồn phát đúng nhịp cố định | Có thể dùng mô hình tỷ lệ token cố định để phân tích lịch | Lịch tĩnh sai nếu tốc độ đầu vào thực tế thay đổi |
| Workflow gọi API | Futures/async dependency, timeout, pool I/O, idempotency | Deadlock, cạn luồng hoặc gọi API trùng |
| Xử lý phân tán cần phục hồi | Checkpoint, offsets, retry, sink transaction/idempotency | Khôi phục sai state hoặc phát kết quả trùng |

Không có một cấu hình "mạnh nhất" cho mọi bài toán. Ví dụ, giữ thứ tự tuyệt đối thường hạn chế parallelism; giữ mọi sự kiện để không mất dữ liệu có thể cần durable queue; phát kết quả sớm có thể yêu cầu hỗ trợ cập nhật khi late events đến.

## 11. Cách đọc một framework dataflow trước khi sử dụng

Đọc tài liệu của runtime hoặc thư viện theo những câu hỏi sau:

1. **Đơn vị cạnh là gì?** Giá trị đơn, token, batch hay chuỗi sự kiện?
2. **Kênh có dung lượng bao nhiêu?** Bounded, unbounded hay phụ thuộc cấu hình?
3. **Thứ tự được bảo đảm ở phạm vi nào?** Subscription, source partition, key, task hay toàn hệ thống?
4. **Khi downstream chậm?** Producer chờ, tự điều tiết, tăng buffer, loại bỏ hay báo lỗi?
5. **Điểm kích hoạt là gì?** Đủ tất cả đầu vào, có một phần tử, demand, watermark hay timer?
6. **State thuộc về ai?** Task, partition, key, shared service; có đồng bộ và checkpoint không?
7. **Nếu job restart?** Dữ liệu được phát lại từ đâu, state được khôi phục khi nào?
8. **Lập lịch bằng gì?** Fixed pool, event loop, work stealing, placement-aware, có fairness không?
9. **Khi nào hoàn tất?** EOF, `onComplete`, tất cả futures xong hay sink commit thành công?
10. **Bảo đảm đầu ra ở mức nào?** At-most-once, at-least-once, hay exactly-once trong một phạm vi được nêu rõ?

Nên đo các chỉ số tương ứng: `input_rate`, `output_rate`, `queue_depth`, `backpressure_time`, `scheduler_wait`, `task_run_time`, `state_size`, `checkpoint_duration`, `retry_count`, `late_events` và `sink_errors` (tên cụ thể phụ thuộc framework).

## 12. Bài tập áp dụng

### Tình huống A — Hai pipeline cùng topology

Hai ứng dụng đều có `Source → Map → Sink`. Ứng dụng X dùng lời gọi đồng bộ, ứng dụng Y dùng queue giới hạn 1.000 phần tử và executor riêng cho sink. Khi sink giảm tốc còn một nửa, điều gì xảy ra?

**Gợi ý đáp án:** Với X, producer thường bị chậm theo đường gọi trực tiếp. Với Y, producer có thể tạm chạy nhanh và buffer tích lũy, nhưng khi queue đầy phải áp dụng chính sách đã chọn: chờ, loại bỏ, từ chối hoặc ghi bền. Việc có queue không tự làm tăng công suất sink.

### Tình huống B — Counter theo khóa

Hai worker cùng xử lý sự kiện `customerId=C1`, mỗi worker giữ một biến `count` cục bộ. Dashboard lấy count từ một worker bất kỳ.

**Gợi ý đáp án:** Kết quả không đại diện tổng C1. Cần định tuyến cùng khóa đến đúng chủ sở hữu state hoặc dùng phương án partial aggregation và bước hợp nhất được định nghĩa rõ, kèm xử lý retry/trùng.

### Tình huống C — Thực thi tĩnh

Nút A luôn phát **3 token/lần**, nút B tiêu thụ **2 token/lần**. Bao nhiêu lần chạy A và B sẽ cân bằng lượng token trên một cạnh, nếu không có phần tử ban đầu hoặc các phụ thuộc khác?

**Gợi ý đáp án:** Hai lần A phát 6 token, ba lần B tiêu thụ 6 token. Lịch cân bằng có vector lần chạy A:B là **2:3**; vẫn cần kiểm tra thứ tự cụ thể, buffer và mọi cạnh khác của đồ thị.

### Tình huống D — Retry sau crash

Một task đã gửi yêu cầu tạo hóa đơn thành công đến API nhưng crash trước khi ghi checkpoint. Scheduler chạy lại task khi khôi phục.

**Gợi ý đáp án:** Có thể phát sinh hóa đơn trùng. Cần idempotency key, transaction hoặc đối soát theo hợp đồng với API; checkpoint và retry riêng lẻ không đủ bảo đảm tác dụng phụ chỉ xảy ra một lần.

### Tình huống E — Stream đang rảnh

Một subscriber không nhận `onNext` nào trong 10 phút nhưng chưa nhận `onComplete`, `onError` hay bị hủy.

**Gợi ý đáp án:** Không thể coi nguồn đã kết thúc. Nó có thể tạm không có dữ liệu, bị backpressured hoặc đang chờ demand; phải kiểm tra subscription, nguồn, metrics, queue và trạng thái mạng.

## 13. Tổng kết

Một đồ thị dataflow chỉ mô tả một phần hành vi của chương trình. **Kênh** xác định dữ liệu đi giữa các nút và chịu giới hạn hay bảo đảm gì; **trạng thái** xác định thông tin được giữ qua nhiều lần xử lý và cách khôi phục; **scheduler** xác định nút nào được kích hoạt, chạy ở đâu và khi nào.

Khi thiết kế hoặc đánh giá một mô hình dataflow, hãy đặt ba nhóm giả thiết cạnh nhau. Ví dụ, để ghép hai luồng phân tán theo khóa, ta đồng thời cần kênh bảo đảm định tuyến phù hợp, state để giữ dữ liệu chờ, và scheduler biết kích hoạt khi điều kiện join thỏa mãn. Việc nói rõ các giả thiết này giúp chọn đúng giữa DAG hữu hạn, static dataflow, token-driven runtime, `CompletableFuture` và Reactive Streams, đồng thời tránh lỗi thứ tự, quá tải, mất trạng thái và trùng tác dụng phụ khi thực thi thực tế.
