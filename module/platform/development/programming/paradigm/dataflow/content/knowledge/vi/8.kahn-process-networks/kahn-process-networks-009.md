# Giới hạn phân tích tài nguyên và hành vi của mạng tổng quát

> **Ý chính:** Mạng tiến trình Kahn (Kahn Process Network – KPN) có ngữ nghĩa luồng dữ liệu xác định trong mô hình lý tưởng, nhưng điều đó **không đồng nghĩa** ta luôn dự đoán được thời gian chạy, dung lượng bộ đệm, khả năng kết thúc hoặc mức sử dụng tài nguyên. Với mạng tổng quát, tiến trình có thể thực hiện tính toán tùy ý và đọc dữ liệu theo điều kiện; nhiều câu hỏi về tài nguyên và tiến triển không thể giải quyết chính xác bằng một phép phân tích tĩnh tổng quát.

Bài học thuộc chương **Mạng tiến trình Kahn** của module **DATAFLOW_PROGRAMMING**. Nội dung tập trung vào giới hạn phân tích tài nguyên và hành vi khi KPN trở nên tổng quát: ngữ nghĩa FIFO, tính xác định, bộ đệm, deadlock, fairness, throughput, giới hạn bộ nhớ và cách thiết kế hệ thống có thể vận hành trên phần cứng hữu hạn.

## 1. Vì sao KPN tổng quát khó phân tích?

Một KPN gồm nhiều tiến trình chạy tuần tự, trao đổi dữ liệu qua các kênh FIFO có hướng. Mỗi tiến trình có thể đọc token từ một hoặc nhiều kênh, tính toán rồi ghi token ra các kênh khác.

~~~mermaid
flowchart LR
    I["Nguồn dữ liệu"] --> P["Process P"]
    P -->|"FIFO A"| Q["Process Q"]
    Q -->|"FIFO B"| R["Process R"]
    R --> O["Đầu ra"]
    Q --> S["Process S"]
    S -->|"FIFO C"| P
~~~

Sơ đồ cho thấy topology và luồng phụ thuộc, nhưng chưa cho biết:

- Mỗi tiến trình chạy bao lâu hoặc tiêu thụ bao nhiêu CPU.
- Một lần đọc lấy một token hay lặp đến khi gặp điều kiện dừng.
- Một tiến trình phát bao nhiêu token cho mỗi token đầu vào.
- Kênh FIFO cần giữ tối đa bao nhiêu token.
- Mạng có kết thúc hay tiếp tục chạy vô hạn.
- Một tiến trình có thể chờ mãi vì thiếu token hay không.
- Lịch chạy nào đạt throughput hoặc latency mong muốn.

Với mô hình có tỷ lệ tiêu thụ/phát cố định, ta có thể lập phương trình cân bằng token và tìm lịch trước khi chạy. Nhưng trong KPN tổng quát, số token được đọc hoặc phát có thể phụ thuộc vào **giá trị dữ liệu**, trạng thái nội bộ và kết quả của phép tính. Một đồ thị có hình dạng đơn giản vẫn có thể biểu diễn hành vi rất phức tạp.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt tính xác định của kết quả với khả năng dự đoán thời gian và tài nguyên.
2. Giải thích vì sao FIFO không giới hạn trong mô hình KPN lý tưởng không tương đương queue hữu hạn ngoài thực tế.
3. Nhận diện các câu hỏi về boundedness, termination, deadlock, liveness và throughput.
4. Hiểu vì sao một số bài toán phân tích tổng quát là không quyết định được.
5. Chọn giả định hoặc giới hạn thiết kế để phân tích, kiểm thử và vận hành KPN trên hệ thống hữu hạn.

## 2. Ngữ nghĩa cơ bản của Kahn Process Networks

### 2.1. Tiến trình và kênh FIFO

Một KPN chuẩn có các đặc điểm:

- **Process tuần tự:** mỗi tiến trình thực hiện một chuỗi lệnh xác định, duy trì trạng thái riêng.
- **Kênh có hướng:** dữ liệu đi từ đầu ra của process này tới đầu vào của process khác.
- **FIFO:** token được đọc theo thứ tự đã ghi vào kênh.
- **Blocking read:** nếu process muốn đọc một token từ kênh đang rỗng, nó phải chờ.
- **Ghi không chặn trong mô hình lý tưởng:** việc ghi token vào kênh không phải chờ chỗ trống, vì kênh lý thuyết có dung lượng không giới hạn.

Ví dụ giả mã:

~~~text
Process Producer:
    while hasMoreData():
        x = createNextToken()
        write(channel, x)

Process Consumer:
    while true:
        x = read(channel)       // chờ nếu channel rỗng
        process(x)
~~~

Nếu producer tạo dữ liệu nhanh hơn consumer, token chưa được đọc sẽ tích lũy trong kênh. Mô hình KPN lý tưởng vẫn cho phép producer tiếp tục ghi; máy tính thực tế thì không có bộ nhớ vô hạn.

**Phải giữ rõ ranh giới:** FIFO và blocking read là một phần ngữ nghĩa KPN. Kênh vô hạn là giả định của mô hình lý tưởng. Queue hữu hạn, blocking write, drop hoặc spill-to-disk là những quyết định bổ sung của implementation.

### 2.2. Góc nhìn hàm luồng và fixed point

Ở mức ngữ nghĩa, có thể xem mỗi process là một hàm biến các luồng đầu vào thành luồng đầu ra. Với process xác định và có tính **liên tục (continuous)** theo thứ tự tiền tố luồng, mạng có phản hồi có thể được diễn giải bằng **điểm bất động nhỏ nhất (least fixed point)** của các phương trình luồng.

Trực giác:

1. Ban đầu, ta chưa biết token đầu ra của các process.
2. Khi có thêm tiền tố dữ liệu đầu vào, mỗi process có thể xác định thêm một tiền tố đầu ra.
3. Những tiền tố mới lại trở thành dữ liệu đầu vào cho process khác.
4. Lặp quá trình này cho tới khi không còn tiền tố mới có thể suy ra, hoặc mạng tiếp tục tạo ra dữ liệu.

Cách nhìn này giải thích vì sao KPN chuẩn có thể có **kết quả luồng xác định**, dù scheduler chọn thứ tự chạy các process khác nhau. Nó không cung cấp sẵn một lịch thời gian, giới hạn bộ nhớ hay thời điểm hoàn tất.

### 2.3. Tính xác định không có nghĩa mọi thứ đều dự đoán được

Với các process xác định, kênh FIFO và ngữ nghĩa KPN chuẩn, các luồng đầu ra được xác định bởi luồng đầu vào và mạng. Thay đổi cách scheduler xen kẽ các bước thực thi không làm thay đổi kết quả luồng theo mô hình.

Điều đó **không bảo đảm**:

- Kết quả sẽ xuất hiện sau một thời hạn cụ thể.
- Mọi kênh có dung lượng tối đa hữu hạn.
- Mọi process chắc chắn kết thúc.
- Mạng luôn tiến triển nếu scheduler không công bằng.
- Mọi implementation dùng queue hữu hạn sẽ giữ nguyên ngữ nghĩa.
- Các side effect bên ngoài (ghi database, gửi HTTP, thời gian hệ thống) trở nên xác định.

Tính xác định nói về **giá trị và thứ tự token theo ngữ nghĩa mạng**; timing và tài nguyên là những thuộc tính khác.

## 3. Những thuộc tính cần phân tích

Không nên gom mọi vấn đề thành một khái niệm chung như “mạng chạy được”. Cần tách các câu hỏi:

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Termination** | Process hoặc toàn mạng có kết thúc không? | Job đọc hết file rồi dừng |
| **Deadlock** | Có trạng thái các process đều chờ nhau và không thể tiến triển không? | Hai process chờ token khởi tạo từ nhau |
| **Liveness** | Một công việc đang chờ có cuối cùng được phục vụ không? | Process có bị bỏ đói vì scheduler không? |
| **Boundedness** | Số token đang chờ trong mỗi kênh có giới hạn không? | Queue có tăng vô hạn khi producer nhanh hơn consumer? |
| **Internal memory** | Bộ nhớ riêng của process có giới hạn không? | Process giữ toàn bộ lịch sử sự kiện |
| **Throughput** | Mạng xử lý được bao nhiêu token trong một đơn vị thời gian? | Số đơn hàng/giây |
| **Latency** | Một token mất bao lâu từ nguồn tới đầu ra? | Thời gian từ nhận sự kiện đến phát cảnh báo |
| **Schedulability** | Có lịch chạy đáp ứng deadline/tài nguyên không? | Tác vụ điều khiển phải hoàn thành trước hạn |
| **Determinism** | Kết quả có phụ thuộc cách scheduler xen kẽ không? | Cùng input có cùng output stream không? |

Một mạng có thể **xác định nhưng không kết thúc**. Một mạng có thể không deadlock nhưng vẫn có queue tăng không giới hạn. Một mạng có thể bounded nhưng throughput quá thấp so với yêu cầu. Vì vậy, mỗi thuộc tính cần một tiêu chí riêng.

## 4. Giới hạn bộ đệm và bộ nhớ

### 4.1. Producer nhanh hơn consumer

Xét kênh FIFO nối producer với consumer:

~~~mermaid
flowchart LR
    P["Producer: 1.000 token/s"] --> Q["FIFO queue"]
    Q --> C["Consumer: 700 token/s"]
~~~

Giả sử tốc độ ổn định, không có burst và consumer liên tục làm việc. Tốc độ tích lũy gần bằng:

\[
r_{\text{backlog}} = r_p - r_c
\]

Với `r_p = 1000` token/s và `r_c = 700` token/s:

\[
r_{\text{backlog}} = 300\ \text{token/s}.
\]

Sau 10 giây, queue tăng khoảng 3.000 token nếu ban đầu rỗng. Đây chỉ là mô hình lưu lượng đơn giản; thực tế còn có burst, độ trễ, overhead và thời gian process nghỉ.

Nếu producer luôn nhanh hơn consumer trong thời gian dài, kênh KPN lý tưởng cần dung lượng tăng theo thời gian. KPN không giới hạn vẫn giữ ngữ nghĩa, nhưng implementation có bộ nhớ hữu hạn sẽ không thể chứa dữ liệu vô hạn.

### 4.2. Boundedness là gì?

Một kênh **bounded** nếu số token tồn đọng trên kênh có một giới hạn hữu hạn theo mọi lần thực thi được xét. Cần nói rõ giới hạn đó áp dụng cho:

- Một input cụ thể hay mọi input hợp lệ?
- Một khoảng thời gian hay toàn bộ vòng đời mạng?
- Một lịch chạy cụ thể hay mọi lịch công bằng?
- Queue trên kênh hay cả bộ nhớ nội bộ của process?

Một phép đo thấy queue chưa vượt 500 token trong một lần chạy **không chứng minh** queue luôn bounded. Nó chỉ là quan sát của workload và cấu hình đã thử.

### 4.3. Vì sao phân tích bộ nhớ tổng quát khó?

Trong KPN tổng quát, process có thể thực hiện tính toán tùy ý trước khi đọc hoặc ghi token. Số token phát ra có thể phụ thuộc vào một phép tính phức tạp trên toàn bộ input đã đọc.

Ví dụ, một process có thể:

~~~text
n = read(input)
if complexCondition(n):
    repeat manyTimes(n):
        write(output, token)
else:
    write(output, oneToken)
~~~

Nếu không có giới hạn cho n, số token đầu ra cũng có thể không có giới hạn tĩnh đơn giản. Trong trường hợp tổng quát, bài toán xác định chính xác mọi kênh có bị tăng không giới hạn hay không là **không quyết định được**; không tồn tại một thuật toán phân tích tĩnh tổng quát luôn trả lời đúng cho mọi mạng KPN tùy ý.

Điều này không có nghĩa mọi KPN đều không thể phân tích. Các mạng có cấu trúc hạn chế, tỷ lệ token cố định, trạng thái hữu hạn hoặc miền input bị giới hạn vẫn có thể phân tích bằng phương pháp phù hợp.

## 5. Kênh vô hạn và queue hữu hạn: hai ngữ nghĩa khác nhau

KPN lý thuyết giả định ghi vào kênh không bị chặn bởi dung lượng. Khi triển khai, queue hữu hạn thường được dùng để bảo vệ bộ nhớ.

~~~text
KPN lý tưởng:
    write(token) -> thêm token vào FIFO, không chờ chỗ trống

Queue hữu hạn:
    write(token) -> nếu đầy, có thể phải chờ,
                    từ chối, drop hoặc áp dụng chính sách khác
~~~

Các lựa chọn implementation có hệ quả khác nhau:

| Chính sách khi queue đầy | Hành vi | Ảnh hưởng ngữ nghĩa |
| --- | --- | --- |
| **Blocking write** | Process ghi phải chờ consumer giải phóng chỗ | Có thể tạo deadlock mới; lịch tiến triển thay đổi |
| **Drop newest** | Bỏ token mới đến | Mất dữ liệu đầu ra |
| **Drop oldest** | Bỏ token cũ để giữ dữ liệu mới | Thay đổi lịch sử được quan sát |
| **Fail fast** | Báo lỗi hoặc dừng process | Mạng kết thúc theo chính sách lỗi |
| **Spill-to-disk** | Chuyển phần tồn đọng ra lưu trữ ngoài | Giảm áp lực RAM nhưng tăng I/O và độ trễ |
| **Backpressure** | Điều tiết upstream khi có thể | Thay đổi tốc độ phát, cần nguồn hợp tác |

**Blocking write không thuộc ngữ nghĩa KPN lý tưởng chuẩn.** Nó thường xuất hiện khi biến kênh vô hạn thành queue hữu hạn trong implementation. Vì thế, một chương trình chạy đúng với KPN lý tưởng chưa chắc chạy được với mọi dung lượng queue hữu hạn.

### 5.1. Ví dụ deadlock do buffer hữu hạn

Giả sử hai kênh có dung lượng 1 và đều đang chứa một token. Hai process tiếp theo đều muốn ghi thêm vào kênh của mình trước khi đọc kênh còn lại:

~~~mermaid
flowchart LR
    P["Process P"] -->|"write A: đang đầy"| A["Channel A"]
    A --> Q["Process Q"]
    Q -->|"write B: đang đầy"| B["Channel B"]
    B --> P
~~~

Nếu cả hai thao tác ghi đều blocking, P chờ Q đọc A, còn Q chờ P đọc B. Nhưng cả hai process đang bị kẹt tại lệnh ghi và chưa thể thực hiện lệnh đọc. Không process nào giải phóng được chỗ trống.

Trong mô hình KPN không giới hạn, hai lệnh ghi không bị chặn bởi queue đầy; deadlock cụ thể này không xuất hiện vì lý do đó. Đây là ví dụ cho thấy **giới hạn buffer có thể làm thay đổi hành vi**, chứ không chỉ là một tối ưu bộ nhớ vô hại.

## 6. Deadlock, quiescence và tiến triển

### 6.1. Blocking read có thể làm process chờ

Một process KPN chặn tại lệnh đọc nếu kênh không có token. Ví dụ vòng phản hồi:

~~~mermaid
flowchart LR
    P["P: đọc B rồi ghi A"] -->|"A"| Q["Q: đọc A rồi ghi B"]
    Q -->|"B"| P
~~~

Nếu cả A và B ban đầu đều rỗng, P chờ B và Q chờ A. Không process nào có thể tạo token đầu tiên. Đây là deadlock do thiếu token khởi tạo.

Một cách sửa có thể là cấp token khởi tạo cho vòng phản hồi, hoặc thiết kế một process nguồn phát dữ liệu ban đầu. Token ban đầu phải có ý nghĩa trong mô hình nghiệp vụ; thêm token tùy tiện có thể làm sai kết quả.

### 6.2. Không phải mọi trạng thái chờ đều là deadlock

Phân biệt:

- **Quiescence hợp lệ:** nguồn đã kết thúc, không còn token cần xử lý và các process đã hoàn tất.
- **Chờ input:** process đang đợi một nguồn vẫn có thể phát token sau này.
- **Deadlock:** các process cần thiết không thể tiếp tục vì mỗi process đang chờ một điều kiện mà không có process nào còn khả năng tạo ra.
- **Starvation:** một process liên tục không được cấp CPU hoặc không được phục vụ dù hệ thống vẫn có hoạt động khác.

Một snapshot thấy nhiều process ở trạng thái blocked chưa đủ kết luận deadlock. Cần biết nguồn nào còn sống, điều kiện đọc/ghi, token tồn đọng và scheduler có còn công việc khả thi hay không.

### 6.3. Deadlock không giống termination

Một mạng có thể kết thúc đúng khi mọi process đã tiêu thụ hết dữ liệu và phát tín hiệu hoàn tất theo hợp đồng. Ngược lại, nếu process chờ token không bao giờ xuất hiện, mạng có thể dừng tiến triển nhưng chưa hoàn tất nghiệp vụ.

Khi thiết kế, nên xác định rõ tín hiệu kết thúc luồng, cách biểu diễn end-of-stream, và việc một process nhận hết dữ liệu có được phép kết thúc hay còn phải chờ các kênh khác.

## 7. Lịch chạy, fairness và tính xác định

Trong KPN chuẩn, các process có thể được scheduler xen kẽ theo nhiều cách. Nếu scheduler công bằng và các process đủ điều kiện cuối cùng được chạy, thứ tự xen kẽ không làm thay đổi ngữ nghĩa luồng đầu ra xác định.

Tuy nhiên, lịch chạy vẫn ảnh hưởng đến tài nguyên:

- Một process chạy lâu có thể làm process khác chậm được phục vụ.
- Producer chạy nhiều trước consumer có thể làm queue tăng cao hơn.
- Một lịch có thể tạo peak memory lớn hơn lịch khác dù kết quả token giống nhau.
- Scheduler không công bằng có thể bỏ đói process, khiến mạng không đạt tiến triển mong muốn.

**Fairness** thường được hiểu là tiến trình liên tục đủ điều kiện sẽ cuối cùng được cấp cơ hội chạy. Fairness không tự bảo đảm deadline hoặc latency tối đa; một process có thể cuối cùng được chạy nhưng phải chờ quá lâu đối với yêu cầu thời gian thực.

### 7.1. Ví dụ hai lịch cùng kết quả, khác bộ đệm cực đại

Giả sử A phát 2 token mỗi lần, B tiêu thụ 3 token mỗi lần; trạng thái đầu kênh là 0. Một chu kỳ cân bằng cần A chạy 3 lần và B chạy 2 lần.

Lịch 1:

~~~text
A → A → B → A → B
token trong queue: 2 → 4 → 1 → 3 → 0
peak = 4
~~~

Lịch 2:

~~~text
A → A → A → B → B
token trong queue: 2 → 4 → 6 → 3 → 0
peak = 6
~~~

Cả hai lịch đều tiêu thụ hết 6 token đã phát và có cùng tổng số lần kích hoạt. Nhưng lịch 2 cần bộ đệm lớn hơn. Đây là lý do phân tích tài nguyên cần xét **lịch thực thi**, không chỉ phương trình cân bằng token.

## 8. Vì sao nhiều câu hỏi tổng quát là không quyết định được?

KPN tổng quát cho phép process thực hiện phép tính tuần tự tùy ý và điều khiển việc đọc/ghi theo kết quả tính toán. Với khả năng này, một process có thể mô phỏng một chương trình tính toán tổng quát.

Nếu có một thuật toán luôn trả lời chính xác cho mọi KPN rằng “mạng này có kết thúc không?” hoặc “kênh này có giới hạn dung lượng cho mọi input không?”, ta có thể dùng nó để giải các bài toán quyết định tổng quát vốn không có thuật toán giải cho mọi chương trình, chẳng hạn bài toán dừng (halting problem).

Vì vậy, với **mạng tổng quát và không có giới hạn bổ sung**, không thể có một bộ phân tích tĩnh luôn chứng minh chính xác tất cả các thuộc tính như:

- Một process có bao giờ kết thúc không.
- Một kênh có bị tăng token không giới hạn không.
- Mạng có luôn tiến triển với mọi input hợp lệ không.
- Một giới hạn bộ nhớ cụ thể có đủ cho mọi lần chạy không.
- Một deadline có luôn được đáp ứng với mọi dữ liệu không.

Cần diễn đạt chính xác: **không quyết định được trong trường hợp tổng quát** không có nghĩa mọi instance đều khó. Nhiều instance cụ thể có thể được chứng minh bằng phân tích, giới hạn đầu vào hoặc kiểm thử. Một lớp con hạn chế có thể có thuật toán phân tích hiệu quả.

### 8.1. Giới hạn input và giới hạn hành vi

Nếu ứng dụng bảo đảm:

- Mỗi file có tối đa 1 triệu bản ghi.
- Mỗi bản ghi tạo tối đa 5 token.
- Process không giữ lịch sử ngoài cửa sổ 10 phút.
- Số process và số kênh cố định.

thì ta đã thu hẹp không gian phân tích. Có thể tính một giới hạn thô cho số token được tạo và bộ nhớ cần thiết, rồi kiểm chứng lịch xử lý và trạng thái nội bộ.

Nếu không giới hạn kích thước input hoặc số đầu ra trên một token, mọi ước lượng bộ nhớ dựa trên một workload nhỏ chỉ là **ước lượng vận hành**, không phải chứng minh boundedness.

## 9. Phân tích chính xác hơn bằng cách giới hạn mô hình

Không phải lúc nào cũng cần một KPN tổng quát. Nếu yêu cầu nghiệp vụ cho phép, có thể áp đặt các giới hạn giúp phân tích dễ hơn:

| Giới hạn thiết kế | Lợi ích phân tích |
| --- | --- |
| Tỷ lệ tiêu thụ/phát cố định trên mỗi firing | Có thể dùng phương trình cân bằng và repetition vector kiểu SDF |
| Tỷ lệ thay đổi theo chu kỳ đã biết | Có thể xem xét CSDF và phân tích theo pha |
| Số token đầu ra tối đa được chặn | Có thể ước lượng worst-case backlog theo input và lịch |
| Số trạng thái process hữu hạn | Có thể dùng mô hình trạng thái/model checking trong phạm vi phù hợp |
| Đồ thị không có chu trình | Loại bỏ một số deadlock do feedback, dù vẫn cần kiểm tra nguồn và kết thúc |
| Queue có capacity được định nghĩa | Có thể kiểm thử/kiểm chứng hành vi với chính sách đầy queue cụ thể |
| Kích thước input và thời gian xử lý bị giới hạn | Có cơ sở tính memory, throughput và deadline |

### 9.1. Phân tích SDF khi có tốc độ cố định

Với một cạnh nối A và B, nếu A phát `p` token mỗi lần chạy, B tiêu thụ `c` token mỗi lần chạy, vector kích hoạt `q_A, q_B` trong chu kỳ cân bằng phải thỏa:

\[
p q_A = c q_B.
\]

Ví dụ A phát 2, B nhận 3:

\[
2q_A = 3q_B
\]

nghiệm nguyên dương nhỏ nhất là `q_A=3` và `q_B=2`. Khi đã có lịch hợp lệ, có thể mô phỏng số token trên cạnh qua từng bước để tính peak buffer cho **lịch đó**.

Điều này hữu ích khi actor thật sự tuân theo tỷ lệ cố định. Nếu số token đầu ra phụ thuộc dữ liệu tùy ý, không thể lấy một repetition vector cố định rồi coi đó là chứng minh cho mọi lần chạy.

### 9.2. Phân tích worst-case thay vì dự đoán chính xác

Trong hệ thống có giới hạn input và tốc độ, đôi khi không cần biết chính xác từng lịch. Ta có thể tính **cận trên bảo thủ**:

- Tốc độ phát tối đa của producer.
- Tốc độ tiêu thụ tối thiểu của consumer.
- Kích thước burst tối đa.
- Thời gian consumer có thể bị gián đoạn.
- Số token tối đa mỗi process giữ nội bộ.

Một cận trên có thể lớn hơn nhu cầu thực tế, nhưng giúp chọn dung lượng an toàn. Nếu cận trên quá lớn, cần tối ưu thuật toán hoặc thay đổi cấu trúc đồ thị.

## 10. Thực thi trên tài nguyên hữu hạn

Khi chuyển KPN lý thuyết thành chương trình thực tế, cần quyết định cách ánh xạ mỗi kênh và process.

### 10.1. Giới hạn queue

Đặt capacity cho mỗi queue giúp kiểm soát RAM, nhưng cần xác định rõ khi queue đầy:

- Producer chờ consumer.
- Producer nhận lỗi.
- Token bị drop theo chính sách.
- Dữ liệu được chuyển sang lưu trữ ngoài.

Không được chỉ đặt một capacity nhỏ rồi giả định ngữ nghĩa KPN ban đầu không thay đổi. Cần kiểm tra chu trình và khả năng tiến triển khi có blocking write.

### 10.2. Backpressure và nguồn dữ liệu

Backpressure hữu ích nếu nguồn có thể hợp tác giảm tốc độ. Với một thiết bị hoặc hệ thống bên ngoài chỉ push dữ liệu, ứng dụng có thể không ngăn nguồn phát. Khi đó cần chọn buffer hữu hạn, queue bền vững, sampling, load shedding hoặc từ chối dữ liệu.

Trong Reactive Streams, `Subscription.request(n)` biểu diễn demand theo số phần tử subscriber sẵn sàng nhận thêm, không phải giới hạn tốc độ theo giây. Một queue FIFO trong KPN và một Publisher có demand không tự động có cùng ngữ nghĩa; adapter giữa hai mô hình phải định nghĩa rõ cách chuyển đổi.

### 10.3. Giới hạn trạng thái nội bộ

Ngay cả khi các kênh có capacity, process có thể giữ một collection không giới hạn trong bộ nhớ. Ví dụ process đọc tất cả token rồi mới xử lý:

~~~text
all = []
while token = read(input):
    all.add(token)

sort(all)
write(output, all)
~~~

Queue đầu vào có thể luôn nhỏ vì process đọc nhanh, nhưng danh sách all vẫn tăng theo kích thước input. Vì vậy, bounded channel không đồng nghĩa bounded memory toàn mạng.

Có thể chuyển sang xử lý theo batch/window, streaming aggregation hoặc giới hạn số phần tử được giữ. Cần xét xem thay đổi này có giữ đúng kết quả nghiệp vụ không.

## 11. Đo lường và kiểm thử hành vi tài nguyên

Phân tích tĩnh và đo lường runtime bổ sung cho nhau. Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa | Cảnh báo khi |
| --- | --- | --- |
| **Queue depth** | Số token đang chờ trên từng kênh | Tăng kéo dài hoặc chạm ngưỡng |
| **High-water mark** | Đỉnh queue đã quan sát | Gần capacity được cấp |
| **Producer/consumer rate** | Tốc độ phát và tiêu thụ | Producer vượt consumer lâu dài |
| **Process utilization** | CPU/I/O và thời gian blocked | Một process nghẽn hoặc bị đói |
| **End-to-end latency** | Thời gian token đi từ nguồn tới đích | Vượt SLA |
| **Blocked-read duration** | Thời gian process chờ input | Có thể do nguồn chậm hoặc thiếu token |
| **Blocked-write duration** | Thời gian chờ queue trống | Có thể do consumer chậm hoặc buffer quá nhỏ |
| **Memory per process** | Bộ nhớ trạng thái nội bộ | Tăng theo input hoặc không giải phóng |
| **Retry/error count** | Lỗi và số lần thực hiện lại | Có thể tạo token trùng hoặc backlog |

Các kịch bản kiểm thử nên bao gồm:

1. Input rỗng, input nhỏ và input lớn nhất được hỗ trợ.
2. Producer nhanh hơn consumer trong thời gian dài.
3. Burst lớn sau khoảng thời gian yên lặng.
4. Một process chậm, lỗi hoặc dừng đột ngột.
5. Queue đạt capacity trong mô hình triển khai hữu hạn.
6. Chu trình feedback không có token khởi tạo và chu trình có token khởi tạo.
7. Scheduler bị tải cao để quan sát starvation và latency.
8. Replay/retry tạo lại token để kiểm tra idempotency.

**Soak test** chạy lâu có ích để phát hiện backlog tăng chậm, rò rỉ trạng thái hoặc tài nguyên không được giải phóng. Tuy nhiên, một số giờ chạy ổn định không chứng minh boundedness cho mọi input; nó chỉ bổ sung bằng chứng thực nghiệm.

## 12. Ví dụ phân tích backlog và lựa chọn capacity

Một pipeline telemetry có producer phát tối đa 1.200 mẫu/s, consumer xử lý tối thiểu 900 mẫu/s trong điều kiện bình thường. Mỗi mẫu đã chuẩn hóa chiếm trung bình 200 byte trong queue. Giả sử burst kéo dài 5 giây và không có dữ liệu bị drop.

Chênh lệch tốc độ:

\[
1200 - 900 = 300\ \text{mẫu/s}.
\]

Backlog tăng thêm trong 5 giây:

\[
300 \times 5 = 1500\ \text{mẫu}.
\]

Dung lượng dữ liệu tương ứng:

\[
1500 \times 200 = 300\,000\ \text{byte}.
\]

Đây là **ước lượng phần backlog tăng thêm**, chưa tính object overhead, node queue, metadata, alignment, buffer downstream và biến động thời gian xử lý. Nếu hệ thống cần chịu burst dài hơn, capacity phải tính theo burst envelope và thời gian phục hồi backlog, không chỉ theo mức tăng trong 5 giây.

Nếu producer tiếp tục phát 1.200 mẫu/s và consumer chỉ xử lý 900 mẫu/s vô thời hạn, không có capacity hữu hạn nào đủ mãi. Khi đó phải:
- Làm consumer nhanh hơn hoặc mở rộng năng lực xử lý.
- Điều tiết producer nếu nguồn hỗ trợ.
- Chấp nhận drop/sample theo chính sách nghiệp vụ.
- Chuyển dữ liệu sang hàng đợi/lưu trữ có dung lượng và kế hoạch retention.
- Thay đổi kiến trúc hoặc hợp đồng tốc độ.

## 13. Quy trình đánh giá một KPN tổng quát

Có thể dùng quy trình sau khi review thiết kế:

1. **Liệt kê process và kênh.** Mỗi process đọc/ghi kênh nào? Có vòng feedback không?
2. **Ghi ngữ nghĩa mỗi process.** Điều kiện đọc, số token tiêu thụ/phát, trạng thái nội bộ và side effect.
3. **Định nghĩa input domain.** Kích thước tối đa, tốc độ, burst, dữ liệu lỗi và điều kiện kết thúc.
4. **Xác định câu hỏi cần chứng minh.** Boundedness, deadlock freedom, termination, throughput, latency hay deadline?
5. **Tìm cấu trúc có thể phân tích.** Tỷ lệ cố định, chu kỳ pha, trạng thái hữu hạn, DAG hoặc giới hạn token.
6. **Định nghĩa implementation resource.** Queue capacity, blocking/drop/spill policy, thread, memory và I/O.
7. **Phân tích chu trình và fairness.** Token khởi tạo, đường tiến triển, scheduler và nguy cơ starvation.
8. **Kiểm thử tải và quan sát runtime.** Burst, overload, slow consumer, failure, retry và soak test.
9. **Đặt ngưỡng vận hành.** Queue high-water, latency, timeout, cảnh báo và hành động khi vượt ngưỡng.

Kết quả review nên ghi rõ thuộc tính nào đã **chứng minh**, thuộc tính nào chỉ **ước lượng**, và thuộc tính nào mới chỉ **được kiểm thử trong workload cụ thể**.

## 14. Bài thực hành: producer không giới hạn và consumer hữu hạn

**Đề bài:** Một process P đọc từng sự kiện từ nguồn và ghi một token sang kênh K. Process C đọc K rồi gọi dịch vụ xử lý. Nguồn có thể phát 2.000 token/s; C xử lý trung bình 1.500 token/s.

Hãy trả lời:

1. Nếu dùng KPN lý tưởng với kênh vô hạn, điều gì xảy ra với backlog khi hai tốc độ giữ nguyên?
2. Nếu queue triển khai có capacity 5.000 token và producer không thể bị điều tiết, khoảng bao lâu queue có thể đầy từ trạng thái rỗng?
3. Nếu đổi sang blocking write, vì sao hành vi không còn giống kênh KPN lý tưởng?
4. Nếu C chậm do dịch vụ ngoài, hãy nêu ba biện pháp giảm rủi ro quá tải và đánh đổi của chúng.
5. Vì sao đo queue trong một lần chạy 10 phút không chứng minh kênh luôn bounded?

<details>
<summary>Gợi ý lời giải</summary>

Chênh lệch tốc độ là:

\[
2000 - 1500 = 500\ \text{token/s}.
\]

Với queue capacity 5.000 token, nếu tốc độ không đổi và ban đầu rỗng:

\[
t = \frac{5000}{500} = 10\ \text{giây}.
\]

Trong KPN lý tưởng, ghi không chặn vì kênh không giới hạn, nên backlog tiếp tục tăng. Queue hữu hạn với blocking write sẽ chặn producer khi đầy; nếu có chu trình, các blocking write có thể tạo deadlock. Các biện pháp khác gồm backpressure nếu nguồn hợp tác, bounded queue với chính sách overflow, spill-to-disk, sampling/drop, tăng năng lực consumer. Mỗi lựa chọn thay đổi latency, chi phí, độ đầy đủ hoặc ngữ nghĩa dữ liệu theo cách riêng.

Quan sát 10 phút chỉ cho biết hành vi của workload và lịch chạy đã thử; nó không chứng minh mọi input hoặc mọi lần chạy đều có giới hạn backlog hữu hạn.

</details>

### Câu hỏi tự kiểm tra

1. **KPN chuẩn có blocking write khi kênh đầy không?** Không; mô hình lý tưởng giả định kênh không giới hạn dung lượng.
2. **Tính xác định có chứng minh queue bounded không?** Không; kết quả luồng có thể xác định trong khi token tồn đọng tăng không giới hạn.
3. **Queue hữu hạn có thể tạo deadlock mới không?** Có, nếu blocking write khiến các process chờ chỗ trống mà không process nào có thể đọc để giải phóng.
4. **Fair scheduler bảo đảm deadline không?** Không; fairness không đặt cận thời gian chờ.
5. **Bounded queue có bảo đảm bounded memory toàn mạng không?** Không; process có thể giữ trạng thái nội bộ tăng không giới hạn.
6. **Khi nào phân tích SDF hữu ích?** Khi tỷ lệ token tiêu thụ/phát cố định và các giả định của mô hình được thỏa mãn.
7. **Kiểm thử tải có chứng minh boundedness tổng quát không?** Không; nó chỉ cung cấp bằng chứng cho workload và thời gian đã thử.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Kahn Process Network (KPN)** | Mạng process tuần tự giao tiếp qua kênh FIFO |
| **Blocking read** | Đọc phải chờ khi kênh chưa có token |
| **Unbounded FIFO** | Kênh lý tưởng không có giới hạn dung lượng |
| **Boundedness** | Thuộc tính số token/bộ nhớ có giới hạn hữu hạn |
| **Least fixed point** | Nghiệm điểm bất động nhỏ nhất mô tả các luồng trong mạng |
| **Determinism** | Kết quả luồng không phụ thuộc cách scheduler xen kẽ theo giả định KPN |
| **Termination** | Process hoặc mạng hoàn tất |
| **Deadlock** | Các process cần thiết không thể tiến triển do chờ lẫn nhau |
| **Liveness** | Tính chất hệ thống cuối cùng có tiến triển/sự kiện cần thiết xảy ra |
| **Fairness** | Chính sách không bỏ đói process liên tục đủ điều kiện |
| **Backlog** | Token đã phát nhưng chưa được tiêu thụ |
| **High-water mark** | Mức tồn đọng cao nhất được quan sát |
| **Backpressure** | Điều tiết phát dữ liệu theo khả năng tiếp nhận |
| **Worst-case bound** | Cận trên được chứng minh dưới một tập giả định xác định |

## 16. Kết luận

KPN tổng quát có thể biểu diễn các mạng process rất linh hoạt và cung cấp ngữ nghĩa luồng xác định dưới các giả định chuẩn. Tuy nhiên, **tính xác định không đồng nghĩa với bounded memory, termination, deadlock freedom, throughput hay deadline có thể dự đoán**. Kênh FIFO không giới hạn của mô hình lý tưởng cũng khác queue hữu hạn của implementation.

Muốn vận hành an toàn, cần xác định input domain, giới hạn tốc độ và số token, phân tích chu trình, lịch chạy, fairness, bộ đệm và trạng thái nội bộ. Với mạng tổng quát, một số thuộc tính tài nguyên không thể được quyết định bằng phân tích tĩnh cho mọi trường hợp; giải pháp thực tế là thu hẹp mô hình, chứng minh cận trong phạm vi giả định, kết hợp đo lường/kiểm thử và định nghĩa rõ chính sách khi tài nguyên chạm giới hạn.
