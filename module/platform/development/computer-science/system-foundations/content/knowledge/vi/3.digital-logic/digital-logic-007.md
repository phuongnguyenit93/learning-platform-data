# Máy trạng thái hữu hạn và điều khiển hoạt động của mạch

Một mạch số có thể thực hiện phép cộng, so sánh hoặc dịch bit bằng các cổng logic tổ hợp. Nhưng nhiều thiết bị cần nhớ mình đang ở bước nào của một quy trình: bộ điều khiển giao thông phải biết pha đèn hiện tại, bộ điều khiển giao tiếp phải biết đang chờ bit nào, và một datapath cần biết khi nào nạp toán hạng, khi nào thực hiện phép toán, khi nào ghi kết quả. Những mạch này cần **trạng thái**.

**Máy trạng thái hữu hạn (Finite State Machine – FSM)** là mô hình mô tả một mạch tuần tự bằng một tập hữu hạn trạng thái, các điều kiện chuyển trạng thái và đầu ra tương ứng. Mỗi trạng thái đại diện cho một chế độ hoạt động có ý nghĩa. Tại một cạnh clock, mạch cập nhật trạng thái theo đầu vào và trạng thái hiện tại; logic điều khiển dựa trên trạng thái để phát các tín hiệu bật/tắt thanh ghi, bộ đếm, ALU, bộ nhớ hoặc giao tiếp.

FSM thường được triển khai bằng ba phần: **state register** lưu trạng thái hiện tại, **next-state logic** tính trạng thái kế tiếp, và **output logic** tạo tín hiệu điều khiển. Cách tổ chức này giúp thiết kế có cấu trúc, kiểm tra được từng đường chuyển và giảm nguy cơ mạch vô tình giữ giá trị cũ hoặc phát nhiều tín hiệu xung đột.

Bài học trình bày FSM đồng bộ, state diagram và state table, mô hình Moore/Mealy, mã hóa trạng thái, reset và timing, cách viết RTL có thể tổng hợp, ví dụ bộ điều khiển datapath và bộ phát hiện chuỗi bit. Bài cũng đề cập các lỗi thực tế như latch ngoài ý muốn, glitch, metastability ở tín hiệu bất đồng bộ, trạng thái không hợp lệ và chuyển trạng thái không an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt mạch tổ hợp và mạch tuần tự, giải thích vì sao FSM cần phần tử nhớ.
2. Xác định trạng thái, đầu vào, đầu ra, điều kiện chuyển và trạng thái khởi đầu của một bài toán điều khiển.
3. Biểu diễn FSM bằng state diagram và state transition table.
4. Phân biệt máy Moore và máy Mealy, nhận biết ưu/nhược điểm của từng mô hình.
5. Giải thích vai trò của flip-flop, clock, reset và logic trạng thái kế tiếp.
6. So sánh mã hóa trạng thái binary, one-hot và Gray.
7. Viết FSM bằng SystemVerilog theo cấu trúc state register, next-state logic và output logic.
8. Phân tích cách FSM phát tín hiệu điều khiển cho datapath trong từng chu kỳ.
9. Nhận diện latch suy diễn, glitch, metastability và vấn đề clock-domain crossing.
10. Thiết kế reset, trạng thái mặc định và cơ chế phục hồi khi gặp trạng thái không hợp lệ.
11. Kiểm thử FSM bằng testbench, waveform, assertion và các tình huống biên.
12. Đọc sơ đồ trạng thái để suy luận hành vi và kiểm tra tính đầy đủ của thiết kế.

## 1. Mạch tổ hợp và mạch tuần tự

### 1.1. Mạch tổ hợp

Trong mạch tổ hợp, đầu ra tại thời điểm hiện tại chỉ phụ thuộc vào đầu vào hiện tại. Mạch không lưu lịch sử hoạt động.

Ví dụ:

- Cổng AND: đầu ra bằng 1 khi cả hai đầu vào bằng 1.
- Bộ cộng: đầu ra là tổng của hai toán hạng.
- Multiplexer: chọn một trong nhiều đầu vào theo tín hiệu select.
- Bộ giải mã: chuyển mã nhị phân thành một tập tín hiệu đầu ra.

Có thể mô tả mạch tổ hợp bằng hàm:

\[
Y = F(X)
\]

Trong đó X là vector đầu vào và Y là vector đầu ra.

### 1.2. Mạch tuần tự

Mạch tuần tự có phần tử nhớ. Đầu ra hoặc hành vi kế tiếp phụ thuộc vào cả đầu vào hiện tại lẫn trạng thái đã lưu:

\[
S_{next} = F(S_{current}, X)
\]

\[
Y = G(S_{current}, X)
\]

S là trạng thái; X là đầu vào; Y là đầu ra. Nếu đầu ra chỉ phụ thuộc trạng thái thì đây là dạng Moore; nếu phụ thuộc cả trạng thái và đầu vào thì đây là dạng Mealy.

Ví dụ, bộ điều khiển thang máy cần nhớ tầng hiện tại và hướng di chuyển. Chỉ nhìn nút bấm đang được nhấn không đủ để quyết định động cơ phải làm gì; quyết định còn phụ thuộc trạng thái trước đó.

### 1.3. Phần tử nhớ và feedback

Một FSM đồng bộ thường dùng flip-flop để lưu mã trạng thái. Logic tổ hợp đọc mã trạng thái hiện tại và các đầu vào, tính mã trạng thái kế tiếp. Mã này được nạp vào flip-flop ở cạnh clock được chọn.

~~~text
                 ┌──────────────────────┐
Inputs X ───────>│ Next-state logic     │──────┐
                 │ F(state, inputs)     │      │
                 └──────────────────────┘      ▼
                                         ┌─────────────┐
Clock ──────────────────────────────────>│ State       │
Reset ──────────────────────────────────>│ register    │
                                         └──────┬──────┘
                                                │ state
                         ┌──────────────────────┴────────┐
                         ▼                               ▼
                Next-state logic                  Output logic
                                                   G(state, X)
                                                        │
                                                        ▼
                                                Control outputs
~~~

Feedback từ state register làm mạch có khả năng ghi nhớ trạng thái. Không có phần tử nhớ, mạch không thể phân biệt hai lịch sử khác nhau nếu đầu vào hiện tại giống nhau.

### 1.4. Vì sao gọi là hữu hạn?

FSM có một tập trạng thái hữu hạn S. Nếu có N trạng thái, mã hóa binary tối thiểu cần:

\[
\lceil \log_2(N) \rceil
\]

bit để biểu diễn trạng thái. Mạch one-hot thường dùng N flip-flop, mỗi trạng thái có một bit riêng.

Tính hữu hạn giúp có thể liệt kê và kiểm tra mọi trạng thái, mọi chuyển tiếp. Dù hệ thống tổng thể có bộ đếm hoặc dữ liệu lớn, phần điều khiển vẫn có thể được mô hình hóa bằng FSM kết hợp với datapath.

## 2. Thành phần của một FSM

### 2.1. Tập trạng thái

Tập trạng thái liệt kê các chế độ hoạt động mà mạch có thể ở trong đó. Ví dụ bộ điều khiển đơn giản có:

- IDLE: chờ yêu cầu.
- LOAD: nạp dữ liệu.
- EXECUTE: thực hiện phép toán.
- WRITEBACK: ghi kết quả.
- DONE: báo hoàn tất.

Tên trạng thái nên thể hiện hành vi hoặc giai đoạn, tránh đặt tên chỉ dựa vào mã nhị phân như STATE_01 nếu không có lý do.

### 2.2. Đầu vào

Đầu vào quyết định chuyển trạng thái. Ví dụ:

- start: bắt đầu một thao tác.
- ready: dữ liệu hoặc tài nguyên đã sẵn sàng.
- valid: đầu vào chứa dữ liệu hợp lệ.
- timeout: bộ đếm thời gian đã hết.
- error: phát hiện điều kiện lỗi.
- reset: đưa FSM về trạng thái khởi đầu.

Với FSM đồng bộ, các đầu vào dùng trong logic chuyển trạng thái cần ổn định quanh cạnh clock lấy mẫu. Tín hiệu từ nút nhấn, cảm biến hoặc clock domain khác cần được đồng bộ và xử lý phù hợp trước khi dùng.

### 2.3. Đầu ra và tín hiệu điều khiển

Đầu ra có thể là:

- Tín hiệu enable cho thanh ghi.
- Tín hiệu chọn multiplexer.
- Lệnh đọc/ghi bộ nhớ.
- Tín hiệu bắt đầu ALU.
- Tín hiệu điều khiển motor hoặc đèn.
- Cờ busy, done, error.
- Tín hiệu handshake valid/ready.

Đầu ra phải có ý nghĩa rõ ở từng trạng thái. Nếu nhiều tín hiệu có thể cùng bật, cần xác định liệu điều đó hợp lệ hay tạo thao tác xung đột.

### 2.4. Hàm chuyển trạng thái

Hàm chuyển trạng thái xác định trạng thái kế tiếp từ trạng thái hiện tại và đầu vào:

\[
S_{next} = F(S, X)
\]

Ví dụ:

- IDLE và start = 0: giữ IDLE.
- IDLE và start = 1: chuyển LOAD.
- LOAD và data_valid = 0: giữ LOAD.
- LOAD và data_valid = 1: chuyển EXECUTE.

Mọi tổ hợp đầu vào có thể xảy ra nên có hành vi được xác định. Nếu một điều kiện không được liệt kê, cần xác định rõ mạch giữ trạng thái hay chuyển về trạng thái an toàn.

### 2.5. Trạng thái khởi đầu

FSM cần trạng thái bắt đầu sau reset, ví dụ IDLE. Reset phải đưa state register về một mã xác định để logic điều khiển không bắt đầu từ trạng thái ngẫu nhiên.

Trạng thái reset là một phần của đặc tả. Nếu hệ thống cần chờ thiết bị ổn định sau khi bật nguồn, có thể có thêm trạng thái INIT hoặc WAIT_READY trước khi chấp nhận lệnh.

## 3. State diagram và state transition table

### 3.1. Sơ đồ trạng thái

State diagram biểu diễn:

- Mỗi nút là một trạng thái.
- Mỗi mũi tên là một chuyển trạng thái.
- Nhãn trên mũi tên là điều kiện đầu vào.
- Trạng thái khởi đầu thường có mũi tên không xuất phát từ trạng thái nào.
- Với Moore, đầu ra có thể ghi trong nút; với Mealy, đầu ra thường ghi cùng điều kiện trên mũi tên.

Ví dụ FSM điều khiển một thao tác:

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> CAPTURE: start
    CAPTURE --> CAPTURE: not data_valid
    CAPTURE --> EXECUTE: data_valid
    EXECUTE --> WRITEBACK
    WRITEBACK --> DONE
    DONE --> DONE: start
    DONE --> IDLE: not start
~~~

Sơ đồ giả định reset đưa FSM về IDLE. Khi start được giữ ở mức 1, FSM ở DONE cho đến khi start được hạ xuống 0; điều này tránh khởi động lại liên tục khi một yêu cầu vẫn đang được giữ.

### 3.2. Bảng chuyển trạng thái

State transition table liệt kê trạng thái hiện tại, điều kiện đầu vào và trạng thái kế tiếp.

| Trạng thái hiện tại | Điều kiện | Trạng thái kế tiếp |
| --- | --- | --- |
| IDLE | start = 0 | IDLE |
| IDLE | start = 1 | CAPTURE |
| CAPTURE | data_valid = 0 | CAPTURE |
| CAPTURE | data_valid = 1 | EXECUTE |
| EXECUTE | mọi đầu vào | WRITEBACK |
| WRITEBACK | mọi đầu vào | DONE |
| DONE | start = 1 | DONE |
| DONE | start = 0 | IDLE |

Bảng giúp phát hiện trường hợp thiếu điều kiện. Nếu có hai điều kiện chồng lấn mà không có thứ tự ưu tiên rõ, thiết kế có thể trở nên khó dự đoán.

### 3.3. Ưu tiên điều kiện

Nếu một trạng thái có nhiều điều kiện chuyển, cần quy định ưu tiên. Ví dụ trong trạng thái RUN:

- Nếu reset được kích hoạt, reset luôn có ưu tiên cao nhất.
- Nếu error = 1, chuyển ERROR.
- Nếu stop = 1, chuyển STOP.
- Nếu không có điều kiện đặc biệt, tiếp tục RUN.

Ưu tiên trong RTL phải khớp với yêu cầu hệ thống. Không dựa vào thứ tự tình cờ của các phép gán ở nhiều khối always khác nhau.

### 3.4. Self-loop

Self-loop là chuyển tiếp từ một trạng thái về chính nó. Ví dụ CAPTURE ở lại CAPTURE khi data_valid chưa bật. Self-loop biểu diễn hành vi chờ một điều kiện mà không cần tạo thêm trạng thái WAIT riêng.

Tuy nhiên, nếu một trạng thái có nhiều công việc độc lập hoặc cần timeout, đôi khi nên tách thành các trạng thái riêng để sơ đồ và tín hiệu điều khiển dễ hiểu hơn.

## 4. Máy Moore và máy Mealy

### 4.1. Moore machine

Trong máy Moore, đầu ra chỉ phụ thuộc trạng thái hiện tại:

\[
Y = G(S)
\]

Ví dụ, trạng thái WRITEBACK bật tín hiệu write_enable; trạng thái DONE bật cờ done. Khi state register đổi ở cạnh clock, đầu ra Moore tương ứng thay đổi theo trạng thái mới.

Ưu điểm:

- Đầu ra ít phụ thuộc trực tiếp vào thay đổi tức thời của input.
- Dễ suy luận đầu ra theo từng trạng thái.
- Thường thuận lợi để tạo tín hiệu điều khiển ổn định theo chu kỳ.

Hạn chế:

- Có thể cần thêm trạng thái để biểu diễn một xung đầu ra.
- Phản hồi có thể trễ thêm một chu kỳ so với máy Mealy trong một số thiết kế.
- Số trạng thái có thể tăng nếu cần mã hóa nhiều tổ hợp đầu ra theo từng giai đoạn.

### 4.2. Mealy machine

Trong máy Mealy, đầu ra phụ thuộc cả trạng thái hiện tại và đầu vào:

\[
Y = G(S, X)
\]

Ví dụ, trong trạng thái WAIT, nếu input valid bật thì output accept có thể bật ngay trong chu kỳ đó mà không cần chờ FSM chuyển sang trạng thái khác.

Ưu điểm:

- Có thể phản hồi đầu vào ngay trong chu kỳ.
- Có thể dùng ít trạng thái hơn cho một số giao thức.
- Tín hiệu điều khiển có thể kết hợp trực tiếp với điều kiện chuyển.

Hạn chế:

- Đầu ra có thể thay đổi khi input thay đổi giữa hai cạnh clock.
- Glitch có thể xuất hiện nếu đường logic tổ hợp có độ trễ khác nhau.
- Cần kiểm soát timing và tránh dùng trực tiếp đầu ra Mealy không đồng bộ để điều khiển tín hiệu nhạy.

### 4.3. So sánh Moore và Mealy

| Tiêu chí | Moore | Mealy |
| --- | --- | --- |
| Hàm đầu ra | Chỉ phụ thuộc state | Phụ thuộc state và input |
| Thời điểm phản hồi | Thường theo trạng thái sau cạnh clock | Có thể phản hồi trong chu kỳ khi input đổi |
| Số trạng thái | Có thể nhiều hơn | Có thể ít hơn |
| Nguy cơ glitch do input | Thấp hơn ở đầu ra giải mã thuần Moore | Cao hơn nếu input đổi bất đồng bộ hoặc đường logic lệch |
| Phân tích | Đầu ra gắn với từng trạng thái | Đầu ra gắn với trạng thái và điều kiện chuyển |
| Ứng dụng | Tín hiệu điều khiển cần ổn định | Handshake hoặc phát hiện mẫu cần phản hồi nhanh |

Moore không tự động loại bỏ mọi glitch nếu đầu ra được giải mã từ nhiều bit state register không đồng thời đổi lý tưởng. Mealy cũng không luôn sai hoặc không an toàn; cần thiết kế timing và đăng ký đầu ra khi cần.

### 4.4. Ví dụ bộ phát hiện chuỗi 101 kiểu Mealy

Giả sử đầu vào nối tiếp từng bit và mạch cần phát hiện chuỗi 101, cho phép các lần phát hiện chồng lấp.

Định nghĩa trạng thái:

- S0: chưa khớp hậu tố nào hữu ích.
- S1: hậu tố hiện tại là 1.
- S10: hậu tố hiện tại là 10.

Bảng chuyển:

| State | Input bit | Next state | detect |
| --- | --- | --- | --- |
| S0 | 0 | S0 | 0 |
| S0 | 1 | S1 | 0 |
| S1 | 0 | S10 | 0 |
| S1 | 1 | S1 | 0 |
| S10 | 0 | S0 | 0 |
| S10 | 1 | S1 | 1 |

Khi đang ở S10 và nhận bit 1, chuỗi 101 hoàn tất nên detect = 1. Trạng thái kế tiếp là S1 vì bit cuối cùng vừa nhận là 1 và có thể là ký tự đầu của chuỗi tiếp theo. Cách này hỗ trợ overlap.

~~~mermaid
stateDiagram-v2
    [*] --> S0
    S0 --> S0: 0 / detect=0
    S0 --> S1: 1 / detect=0
    S1 --> S10: 0 / detect=0
    S1 --> S1: 1 / detect=0
    S10 --> S0: 0 / detect=0
    S10 --> S1: 1 / detect=1
~~~

Đây là Mealy machine vì detect phụ thuộc cả trạng thái S10 và bit đầu vào hiện tại.

## 5. Thiết kế FSM đồng bộ

### 5.1. Clock và cạnh lấy mẫu

Trong FSM đồng bộ, state register thường dùng flip-flop kích hoạt ở cạnh lên hoặc cạnh xuống của clock. Logic next-state phải ổn định đủ lâu trước cạnh lấy mẫu để thỏa setup time và tiếp tục ổn định sau cạnh để thỏa hold time.

Một chu kỳ khái quát:

~~~text
        cạnh lên             cạnh lên
           ▲                    ▲
CLK  ______|‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾|____
           │                    │
STATE  ----[ trạng thái S0 ]----[ S1 ]----
             logic tổ hợp tính S1
             từ S0 và input
~~~

State register không đổi liên tục theo mọi biến động đầu vào; nó cập nhật ở cạnh clock. Điều này làm hành vi FSM dễ đồng bộ với các thanh ghi datapath khác.

### 5.2. State register

State register thường là một hoặc nhiều flip-flop. Mã trạng thái hiện tại được giữ ổn định giữa hai cạnh clock, trừ reset bất đồng bộ nếu thiết kế dùng loại reset đó.

### 5.3. Next-state logic

Next-state logic là mạch tổ hợp tính state tiếp theo. Nó đọc state hiện tại và các input đã đồng bộ, rồi tạo giá trị next_state. Kết quả được chốt vào state register tại cạnh clock.

### 5.4. Output logic

Output logic giải mã trạng thái và có thể kết hợp input tùy Moore/Mealy. Đầu ra có thể điều khiển datapath trực tiếp hoặc được đăng ký thêm để giảm glitch và làm timing rõ hơn.

### 5.5. Vì sao tách ba khối?

Tách state register, next-state logic và output logic giúp:

- Nhìn rõ phần lưu trạng thái và phần tổ hợp.
- Đảm bảo state chỉ đổi tại cạnh clock.
- Dễ kiểm tra mọi chuyển tiếp.
- Tránh gán cùng một thanh ghi ở nhiều khối.
- Dễ viết testbench và assertion.
- Giảm nguy cơ suy diễn latch trong logic tổ hợp.

## 6. Mã hóa trạng thái

### 6.1. Binary encoding

Với N trạng thái, binary encoding dùng số bit tối thiểu:

\[
B = \lceil \log_2(N) \rceil
\]

Ví dụ 5 trạng thái cần 3 bit, vì 2 bit chỉ biểu diễn 4 mã.

Ưu điểm:

- Ít flip-flop hơn.
- Có thể giảm diện tích state register.
- Hữu ích khi số trạng thái lớn.

Hạn chế:

- Logic giải mã trạng thái có thể phức tạp hơn.
- Một số đường next-state có thể có độ sâu logic lớn hơn.
- Mã trạng thái đổi nhiều bit ở một số chuyển tiếp, cần chú ý glitch trong logic giải mã tổ hợp.

### 6.2. One-hot encoding

Với one-hot, mỗi trạng thái có một bit riêng; chỉ một bit được bật tại một thời điểm hợp lệ.

Ví dụ 5 trạng thái:

~~~text
IDLE       = 00001
CAPTURE    = 00010
EXECUTE    = 00100
WRITEBACK  = 01000
DONE       = 10000
~~~

Ưu điểm:

- Điều kiện nhận diện trạng thái thường đơn giản.
- Logic chuyển tiếp có thể nông và nhanh.
- Có thể thuận lợi trên FPGA có nhiều flip-flop.

Hạn chế:

- Cần nhiều flip-flop.
- Phải xử lý trường hợp không có hoặc nhiều bit cùng bật.
- Có thể tăng clock/reset distribution và tiêu thụ công suất do nhiều state bit.

### 6.3. Gray encoding

Gray encoding sắp mã sao cho các trạng thái liền kề trong một chuỗi chuyển đổi có thể khác nhau một bit. Ví dụ:

~~~text
00 → 01 → 11 → 10
~~~

Mỗi chuyển tiếp trong chuỗi trên chỉ đổi một bit. Điều này có thể giảm số bit chuyển đổi và switching activity trong một số mạch. Gray code đặc biệt hữu ích trong một số bộ đếm và giao tiếp qua clock domain, nhưng không phải mọi FSM đều có một chu trình chuyển đơn giản để tận dụng Gray.

### 6.4. So sánh encoding

| Mã hóa | Số flip-flop | Đặc điểm logic | Khi cân nhắc |
| --- | --- | --- | --- |
| Binary | Khoảng log2(N) | Nhiều giải mã hơn tùy FSM | Tiết kiệm thanh ghi, ASIC hoặc FSM nhiều trạng thái |
| One-hot | N | Giải mã đơn giản, có thể nhanh | FPGA hoặc FSM cần timing tốt |
| Gray | Thường gần binary | Chuyển tiếp liền kề đổi một bit | Giảm switching ở chuỗi chuyển có cấu trúc |

Công cụ tổng hợp có thể tự recode FSM dựa trên mục tiêu timing/area và target technology. Mã hóa tối ưu phụ thuộc FPGA/ASIC, thư viện cell, fan-out, clock frequency và cấu trúc chuyển trạng thái.

## 7. Reset và trạng thái an toàn

### 7.1. Reset đồng bộ

Synchronous reset chỉ được lấy mẫu tại cạnh clock. Ví dụ:

~~~systemverilog
always_ff @(posedge clk) begin
    if (rst) begin
        state <= IDLE;
    end else begin
        state <= next_state;
    end
end
~~~

Ưu điểm là reset tuân theo clock domain và dễ phân tích timing. Nếu reset bật rồi tắt giữa hai cạnh clock, state register có thể không thấy xung reset đó.

### 7.2. Reset bất đồng bộ

Asynchronous reset có thể đưa flip-flop về trạng thái reset mà không cần chờ cạnh clock. Nó hữu ích khi cần đưa phần cứng về trạng thái xác định ngay cả khi clock chưa ổn định.

Tuy nhiên, việc nhả reset bất đồng bộ gần cạnh clock có thể vi phạm recovery/removal timing và gây metastability. Một thiết kế thường có thể assert reset bất đồng bộ nhưng deassert đồng bộ với từng clock domain qua reset synchronizer. Cách triển khai cần theo thư viện cell và hướng dẫn FPGA/ASIC.

### 7.3. Chọn trạng thái reset

Trạng thái reset nên đưa hệ thống về chế độ an toàn, ví dụ:

- Motor tắt.
- Tín hiệu ghi bộ nhớ không hoạt động.
- Chip select ở mức không chọn.
- Output valid bằng 0.
- Bộ điều khiển chờ yêu cầu mới.

Không phải lúc nào IDLE cũng là trạng thái an toàn. Với hệ thống điều khiển vật lý, trạng thái reset phải được xác định theo hazard và yêu cầu an toàn của thiết bị.

### 7.4. Trạng thái không hợp lệ

Binary encoding có thể có mã không dùng; one-hot có thể xuất hiện mã zero-hot hoặc multi-hot do lỗi hoặc khởi tạo không đúng. Logic FSM cần quy định hành vi cho trạng thái không hợp lệ.

Ví dụ, nhánh default của next-state logic đưa state về IDLE hoặc SAFE. Với một số hệ thống safety-critical, cần phát cờ lỗi, ghi nhận nguyên nhân và chuyển đến trạng thái SAFE riêng thay vì âm thầm quay về IDLE.

### 7.5. Recovery và fault tolerance

Một FSM có thể được thiết kế để phát hiện trạng thái không hợp lệ:

- Binary: kiểm tra mã có thuộc tập mã hợp lệ.
- One-hot: kiểm tra one-hot property, tức đúng một bit được bật.
- Có thể dùng parity hoặc mã dư thừa để phát hiện lỗi bit.
- Watchdog hoặc timeout có thể đưa FSM về trạng thái phục hồi.

Việc tự phục hồi phải được cân nhắc với an toàn. Nếu trạng thái lỗi có thể khiến output nguy hiểm, cần bảo đảm output được đưa về giá trị an toàn ngay khi lỗi phát hiện.

## 8. Viết FSM bằng SystemVerilog

### 8.1. Mẫu ba khối

Một mẫu phổ biến:

~~~systemverilog
typedef enum logic [2:0] {
    IDLE,
    CAPTURE,
    EXECUTE,
    WRITEBACK,
    DONE
} state_t;

state_t state, next_state;

// 1. State register
always_ff @(posedge clk) begin
    if (rst) begin
        state <= IDLE;
    end else begin
        state <= next_state;
    end
end

// 2. Next-state logic
always_comb begin
    next_state = state;

    case (state)
        IDLE: begin
            if (start)
                next_state = CAPTURE;
        end

        CAPTURE: begin
            if (data_valid)
                next_state = EXECUTE;
        end

        EXECUTE: begin
            next_state = WRITEBACK;
        end

        WRITEBACK: begin
            next_state = DONE;
        end

        DONE: begin
            if (!start)
                next_state = IDLE;
        end

        default: begin
            next_state = IDLE;
        end
    endcase
end

// 3. Output logic: mostly Moore, with a Mealy handshake output
always_comb begin
    load_en  = 1'b0;
    alu_en   = 1'b0;
    write_en = 1'b0;
    busy     = 1'b0;
    done     = 1'b0;

    case (state)
        CAPTURE: begin
            load_en = data_valid;
            busy    = 1'b1;
        end

        EXECUTE: begin
            alu_en = 1'b1;
            busy   = 1'b1;
        end

        WRITEBACK: begin
            write_en = 1'b1;
            busy     = 1'b1;
        end

        DONE: begin
            done = 1'b1;
        end

        default: begin
            // IDLE hoặc mã không hợp lệ: output giữ giá trị mặc định an toàn
        end
    endcase
end
~~~

Đây là ví dụ RTL SystemVerilog tổng hợp được trong môi trường hỗ trợ enum, always_ff và always_comb. Các tín hiệu start, data_valid cần được đồng bộ với clk trước khi đưa vào FSM nếu đến từ nguồn bất đồng bộ.

Trong ví dụ này, alu_en, write_en, busy và done chỉ phụ thuộc state nên là các đầu ra Moore. load_en phụ thuộc thêm data_valid để chỉ chốt dữ liệu khi dữ liệu hợp lệ; riêng tín hiệu này có tính chất Mealy. Nếu yêu cầu mọi đầu ra đều thuần Moore, có thể tách CAPTURE thành WAIT_DATA và LOAD: WAIT_DATA chờ data_valid, sau đó FSM chuyển sang LOAD một chu kỳ để phát load_en chỉ theo state.

### 8.2. Vì sao cần giá trị mặc định?

Trong always_comb, gán giá trị mặc định cho next_state và mọi output trước case giúp mọi đường thực thi đều có phép gán. Nếu một output không được gán trong một nhánh, công cụ có thể suy diễn latch để giữ giá trị trước đó.

Latch không phải lúc nào cũng sai, nhưng trong FSM đồng bộ kiểu này, latch ngoài ý muốn thường là lỗi. Đặt default rõ ràng giúp mạch tổ hợp không cần nhớ giá trị cũ.

### 8.3. Blocking và nonblocking assignment

Trong SystemVerilog:

- Dùng nonblocking assignment <= cho state register và các thanh ghi tuần tự trong always_ff.
- Dùng blocking assignment = cho phép tính tổ hợp trong always_comb.
- Không gán cùng một state register từ nhiều always_ff/always block.
- Tránh dùng blocking assignment để cập nhật state register trong thiết kế đồng bộ thông thường.

Nonblocking assignment mô tả cập nhật thanh ghi tại thời điểm mô phỏng vùng NBA, giúp các thanh ghi cùng cạnh clock đọc giá trị cũ rồi cập nhật đồng thời theo mô hình phần cứng.

### 8.4. Output combinational và output registered

Output Moore giải mã từ state hiện tại có thể có glitch ngắn khi nhiều bit state thay đổi và đường giải mã có độ trễ khác nhau. Nếu tín hiệu điều khiển đi tới mạch nhạy hoặc ra chân ngoài, có thể đăng ký output hoặc dùng cách mã hóa/giải mã phù hợp để đáp ứng timing.

Đăng ký output thêm flip-flop và có thể thêm độ trễ một chu kỳ, nên cần xem xét giao thức. Một lựa chọn khác là thiết kế state encoding sao cho tín hiệu điều khiển quan trọng trực tiếp là state bit, như một số FSM one-hot.

### 8.5. Không suy diễn latch ngoài ý muốn

Ví dụ không tốt:

~~~systemverilog
always_comb begin
    case (state)
        IDLE:  load_en = 1'b0;
        CAPTURE: load_en = data_valid;
        // Thiếu gán ở các trạng thái khác
    endcase
end
~~~

load_en không được gán trong mọi nhánh. Mô phỏng có thể giữ giá trị cũ và tổng hợp có thể tạo latch.

Cách tốt:

~~~systemverilog
always_comb begin
    load_en = 1'b0;

    case (state)
        CAPTURE: load_en = data_valid;
        default: ;
    endcase
end
~~~

### 8.6. FSM hai khối và một khối

Có thể viết FSM bằng hai khối (state register + khối tổ hợp kết hợp next-state/output) hoặc một khối tuần tự. Mẫu ba khối thường dễ đọc và phân tách trách nhiệm rõ. Một khối có thể ngắn hơn với FSM nhỏ nhưng cần cẩn thận về nonblocking assignment, độ trễ output và cách viết testbench.

Không có mẫu duy nhất đúng cho mọi dự án; hãy theo coding standard của nhóm và xác minh RTL được tổng hợp như mong muốn.

## 9. Điều khiển datapath bằng FSM

### 9.1. Datapath và control unit

Một datapath chứa các phần tử xử lý dữ liệu như:

- Register file hoặc các thanh ghi dữ liệu.
- ALU.
- Multiplexer.
- Bộ đếm hoặc thanh ghi địa chỉ.
- Interface đọc/ghi bộ nhớ.

Control unit dùng FSM để điều phối thời điểm các phần tử này hoạt động. Ví dụ:

- CAPTURE: cho phép nạp toán hạng vào thanh ghi.
- EXECUTE: bật phép toán ALU và chọn toán hạng.
- WRITEBACK: ghi kết quả vào thanh ghi đích.
- DONE: phát tín hiệu hoàn tất.

~~~text
                 ┌───────────────────────┐
Inputs/handshake ─> FSM control unit      │
                 │ state + transition    │
                 └───────────┬───────────┘
                             │ control signals
           ┌─────────────────┼──────────────────┐
           ▼                 ▼                  ▼
      Register enable     ALU select       Memory control
           │                 │                  │
           └─────────────────┴──────────────────┘
                             ▼
                         Datapath
                             │ status/ready
                             └──────────────> FSM
~~~

Đường status/ready từ datapath về FSM tạo feedback điều khiển. Ví dụ, FSM chỉ chuyển từ CAPTURE sang EXECUTE khi dữ liệu đã hợp lệ.

### 9.2. Ví dụ chu kỳ điều khiển

Với FSM ở mục 8:

| Chu kỳ | State | Điều kiện/việc thực hiện | Tín hiệu chính |
| --- | --- | --- | --- |
| C0 | IDLE | Chờ start | busy=0 |
| C1 | CAPTURE | Chờ data_valid | busy=1 |
| C2 | EXECUTE | ALU thực hiện | alu_en=1 |
| C3 | WRITEBACK | Ghi kết quả | write_en=1 |
| C4 | DONE | Báo hoàn tất, chờ start hạ | done=1 |
| C5 | IDLE | Sẵn sàng yêu cầu tiếp theo | busy=0 |

Nếu data_valid chưa bật ở C1, FSM ở lại CAPTURE và chưa bật load_en. Khi data_valid được lấy mẫu ở cạnh clock, state chuyển EXECUTE; datapath có thể chốt dữ liệu tại cạnh đó theo giao thức đã định nghĩa.

### 9.3. Handshake valid/ready

Trong giao tiếp streaming, valid/ready thường biểu diễn một transfer khi cả hai cùng bằng 1 tại cạnh clock:

\[
transfer = valid \land ready
\]

FSM có thể chờ valid, phát ready khi có chỗ nhận, rồi chuyển trạng thái khi transfer xảy ra. Không được coi valid đơn lẻ là transfer nếu giao thức yêu cầu ready cùng bật.

Nếu ready được tạo từ FSM và valid từ một module khác, cần định nghĩa rõ timing và tránh đường combinational dài qua nhiều module. Một số giao thức yêu cầu không tạo vòng combinational giữa valid và ready.

### 9.4. Timeout và error state

Nếu datapath không bao giờ phát data_valid hoặc done, FSM có thể chờ vô hạn. Có thể thêm bộ đếm timeout:

- WAIT: chờ ready.
- Nếu ready: chuyển EXECUTE.
- Nếu timeout: chuyển ERROR.
- ERROR: phát lỗi, giữ output an toàn và chờ reset/acknowledge.

Bộ đếm thường nằm trong datapath hoặc khối timer; FSM điều khiển enable/reset và kiểm tra cờ timeout.

## 10. Ví dụ phát hiện chuỗi bit bằng FSM

### 10.1. Đặc tả

Đầu vào serial_in nhận một bit mỗi chu kỳ clock. Mạch phát detect khi chuỗi ba bit gần nhất là 101. Cho phép overlap, nghĩa là bit cuối của một lần phát hiện có thể là bit đầu của chuỗi tiếp theo.

### 10.2. Các trạng thái

- S0: chưa có hậu tố khớp.
- S1: đã thấy hậu tố 1.
- S10: đã thấy hậu tố 10.

Trạng thái thể hiện phần hậu tố dài nhất của dữ liệu đã nhận có thể là tiền tố của mẫu cần tìm.

### 10.3. RTL minh họa

~~~systemverilog
typedef enum logic [1:0] {
    S0,
    S1,
    S10
} detector_state_t;

detector_state_t state, next_state;
logic detect;

always_ff @(posedge clk) begin
    if (rst) begin
        state <= S0;
    end else begin
        state <= next_state;
    end
end

always_comb begin
    next_state = state;
    detect = 1'b0;

    case (state)
        S0: begin
            if (serial_in)
                next_state = S1;
            else
                next_state = S0;
        end

        S1: begin
            if (serial_in)
                next_state = S1;
            else
                next_state = S10;
        end

        S10: begin
            if (serial_in) begin
                detect = 1'b1;
                next_state = S1;
            end else begin
                next_state = S0;
            end
        end

        default: begin
            next_state = S0;
            detect = 1'b0;
        end
    endcase
end
~~~

Đây là Mealy detector: detect phụ thuộc state S10 và serial_in. Nếu detect phải điều khiển một output ngoài chip hoặc cần xung đồng bộ sạch, có thể đăng ký detect ở cạnh clock, đồng thời điều chỉnh latency của giao thức.

### 10.4. Kiểm tra overlap

Chuỗi đầu vào 10101 có hai lần xuất hiện 101:

- Ba bit đầu: 101.
- Ba bit cuối: 101.

Sau lần phát hiện đầu tiên, FSM về S1 vì bit cuối cùng của mẫu là 1. Hai bit tiếp theo là 0 rồi 1, nên FSM phát hiện lần thứ hai. Nếu chuyển về S0 sau lần phát hiện, mạch sẽ bỏ lỡ mẫu chồng lấp này.

## 11. Timing, glitch và metastability

### 11.1. Setup time và hold time

Flip-flop cần dữ liệu ổn định trong một khoảng trước cạnh clock (setup time) và sau cạnh clock (hold time). Nếu logic next-state quá sâu, tín hiệu có thể đến muộn và vi phạm setup. Nếu đường dữ liệu thay đổi quá sớm hoặc có độ trễ quá ngắn, có thể vi phạm hold.

Timing closure cần xét:

- Clock period và clock uncertainty.
- Clock-to-Q delay của flip-flop.
- Combinational logic delay.
- Routing/interconnect delay.
- Setup/hold requirement của flip-flop.
- Clock skew và clock domain.

### 11.2. Glitch trong logic tổ hợp

Khi nhiều tín hiệu đầu vào thay đổi gần nhau nhưng đường logic có độ trễ khác nhau, output tổ hợp có thể xuất hiện xung ngắn không mong muốn. Với Mealy output, input thay đổi giữa chu kỳ có thể làm output thay đổi ngay.

Biện pháp:

- Đăng ký output quan trọng.
- Dùng tín hiệu điều khiển đồng bộ.
- Thiết kế state encoding và decode phù hợp.
- Tránh dùng output có glitch làm clock hoặc asynchronous control.
- Kiểm tra timing và waveform.

Không phải mọi glitch đều gây lỗi; vấn đề là glitch có đi vào phần tử lấy mẫu hoặc thiết bị nhạy hay không.

### 11.3. Metastability

Nếu một tín hiệu bất đồng bộ thay đổi gần cạnh clock, flip-flop lấy mẫu có thể đi vào trạng thái metastable: đầu ra chưa ổn định về 0 hoặc 1 trong thời gian bình thường. Metastability có xác suất giảm theo thời gian chờ và chất lượng synchronizer, nhưng không thể loại bỏ tuyệt đối.

Một tín hiệu một bit đi vào clock domain thường dùng hai flip-flop đồng bộ nối tiếp:

~~~text
Async input
     │
     ▼
┌──────────┐   ┌──────────┐
│ Sync FF1 │──>│ Sync FF2 │──> Synchronized signal
└──────────┘   └──────────┘
       cùng clock domain
~~~

Hai flip-flop giúp giảm xác suất metastability lan tới logic downstream. Synchronizer phải được đặt đúng gần đầu vào và không chèn logic tổ hợp giữa hai tầng.

### 11.4. Clock-domain crossing

Nếu tín hiệu đến từ clock domain khác, không chỉ cần đồng bộ một bit. Với bus nhiều bit, các bit có thể được lấy mẫu ở những thời điểm khác nhau và tạo thành giá trị không nhất quán.

Các kỹ thuật thường dùng:

- Handshake request/acknowledge có đồng bộ.
- Asynchronous FIFO với Gray-coded pointers.
- Toggle synchronizer cho sự kiện.
- Pulse stretching hoặc event counter khi phù hợp.
- CDC constraint và static analysis.

Không đưa trực tiếp bus đa bit bất đồng bộ vào FSM chỉ vì mỗi bit đã đi qua một flip-flop riêng. Cần giao thức bảo đảm dữ liệu ổn định khi lấy mẫu.

### 11.5. Debounce nút nhấn

Nút nhấn cơ học có thể tạo nhiều lần chuyển mức trong một khoảng ngắn khi tiếp điểm rung. Nếu nối trực tiếp vào FSM, một lần nhấn có thể bị hiểu thành nhiều sự kiện.

Thông thường cần:

1. Synchronize tín hiệu nút nhấn vào clock domain.
2. Dùng counter hoặc bộ lọc số để yêu cầu mức ổn định đủ lâu.
3. Tạo một xung event duy nhất khi phát hiện cạnh hợp lệ.
4. Đưa event đã đồng bộ vào FSM.

Debounce xử lý rung tiếp điểm; synchronizer xử lý clock-domain/metastability. Hai việc liên quan nhưng không thay thế nhau.

## 12. Kiểm thử và xác minh FSM

### 12.1. Kiểm tra từng chuyển trạng thái

Với mỗi trạng thái, liệt kê mọi tổ hợp đầu vào liên quan và xác định next_state/output. Đảm bảo không thiếu nhánh, không có điều kiện chồng lấn ngoài ý muốn và reset luôn có hành vi rõ.

### 12.2. Testbench

Testbench cần tạo clock/reset và kích hoạt các đầu vào theo chu kỳ. Với controller ví dụ, cần thử:

- Reset khi FSM đang ở từng trạng thái.
- start không bao giờ bật.
- start bật một chu kỳ.
- start giữ ở mức 1 nhiều chu kỳ.
- data_valid đến ngay hoặc trễ nhiều chu kỳ.
- data_valid thay đổi quanh cạnh clock.
- State không hợp lệ nếu mô phỏng cho phép force state.
- Error/timeout nếu đặc tả có hỗ trợ.

### 12.3. Assertions và invariant

Có thể dùng assertion để kiểm tra thuộc tính:

- Không bao giờ bật đồng thời hai lệnh ghi xung đột.
- busy và done không cùng bật nếu đặc tả yêu cầu loại trừ.
- Khi state = IDLE, output điều khiển datapath phải ở giá trị an toàn.
- Sau reset, state phải là IDLE.
- Khi data_valid chưa bật, FSM ở CAPTURE.
- Mọi state hợp lệ phải có đường chuyển hoặc self-loop được định nghĩa.

Ví dụ assertion SystemVerilog:

~~~systemverilog
assert property (@(posedge clk) disable iff (rst)
    !(busy && done)
);

assert property (@(posedge clk) disable iff (rst)
    state == IDLE |-> !(load_en || alu_en || write_en)
);
~~~

Cú pháp assertion và khả năng hỗ trợ phụ thuộc simulator/synthesis flow. Một số assertion chỉ dùng trong verification, không được tổng hợp thành phần cứng.

### 12.4. Waveform

Waveform giúp quan sát:

- clk và rst.
- state/next_state.
- Input handshake.
- Output enable.
- Counter và status của datapath.

Khi waveform khác mong đợi, kiểm tra cạnh lấy mẫu, reset polarity, thứ tự nonblocking assignment và liệu input có được đồng bộ hay không.

### 12.5. Coverage

State coverage xác nhận mọi trạng thái đã được đi qua. Transition coverage xác nhận mọi mũi tên đã được kích hoạt. Condition coverage kiểm tra các điều kiện true/false. Với FSM quan trọng, cần thêm sequence coverage cho các chuỗi sự kiện và corner case.

Chỉ đạt state coverage chưa đủ: một trạng thái có thể được đi qua nhưng một nhánh chuyển quan trọng vẫn chưa được kiểm tra.

## 13. Những lỗi thiết kế FSM thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không định nghĩa reset state | Khởi động ở trạng thái không xác định | Quy định reset và trạng thái an toàn |
| Thiếu default trong always_comb | Suy diễn latch hoặc giữ giá trị ngoài ý muốn | Gán mặc định cho next_state và mọi output |
| Dùng cùng state register ở nhiều always block | Multiple drivers, mô phỏng khó hiểu | Một khối tuần tự duy nhất sở hữu state |
| Không đồng bộ input bất đồng bộ | Metastability hoặc chuyển trạng thái sai | Synchronizer/CDC protocol |
| Dùng Mealy output trực tiếp làm clock | Clock glitch, timing khó kiểm soát | Dùng clock thật và enable đồng bộ |
| Quên self-loop khi chờ | FSM có thể rời trạng thái sai | Xác định hành vi khi điều kiện chưa xảy ra |
| Không xử lý state code không hợp lệ | Mạch có thể kẹt hoặc phát output nguy hiểm | Default recovery và safe output |
| Không xử lý start giữ mức cao | Tự khởi động lặp ngoài ý muốn | Handshake, edge detect hoặc chờ start hạ |
| Không kiểm tra timeout | FSM chờ vô hạn | Counter timeout và ERROR state |
| Dùng nhiều điều kiện chồng lấn | Ưu tiên chuyển trạng thái không rõ | Định nghĩa ưu tiên tường minh |
| Giả định Moore output luôn không glitch | Decode nhiều bit vẫn có thể glitch | Register output hoặc kiểm tra timing |
| Chỉ kiểm tra state coverage | Bỏ sót nhánh chuyển | Transition/condition/sequence coverage |

## 14. Quy trình thiết kế FSM từ yêu cầu

Một quy trình có thể áp dụng:

1. **Mô tả hành vi:** viết quy trình bằng ngôn ngữ tự nhiên, nêu điều kiện bắt đầu và kết thúc.
2. **Liệt kê trạng thái:** mỗi trạng thái đại diện một chế độ điều khiển rõ ràng.
3. **Liệt kê input/output:** xác định nguồn, clock domain, polarity và ý nghĩa từng tín hiệu.
4. **Vẽ state diagram:** biểu diễn mọi chuyển tiếp và điều kiện.
5. **Lập state table:** kiểm tra tính đầy đủ và ưu tiên.
6. **Chọn Moore/Mealy:** quyết định output phụ thuộc state hay state + input.
7. **Chọn encoding:** binary, one-hot hoặc Gray theo mục tiêu công nghệ.
8. **Định nghĩa reset và safe state:** xác định output an toàn khi reset/lỗi.
9. **Viết RTL:** tách state register, next-state logic và output logic.
10. **Mô phỏng:** kiểm tra reset, normal flow, boundary và error cases.
11. **Kiểm tra tổng hợp/timing:** xem latch, state recoding, setup/hold và critical path.
12. **Xác minh trên phần cứng:** quan sát tín hiệu, clock-domain crossing và phản ứng thực tế.

## 15. Bài tập tự kiểm tra

### Bài 1: Tổ hợp hay tuần tự?

Một mạch đầu ra luôn bằng XOR của hai đầu vào hiện tại. Một mạch khác phát done sau ba chu kỳ kể từ khi nhận start. Mạch nào cần trạng thái?

**Gợi ý:** Mạch XOR là tổ hợp; bộ điều khiển phát done sau ba chu kỳ cần bộ đếm hoặc FSM để ghi nhớ tiến trình.

### Bài 2: Xác định thành phần FSM

Một bộ điều khiển có IDLE, WAIT, RUN, DONE; input start và ready; output busy và done. Hãy chỉ ra state, input và output.

**Gợi ý:** Bốn tên đầu là trạng thái; start/ready là đầu vào; busy/done là đầu ra. Cần định nghĩa điều kiện chuyển giữa từng trạng thái.

### Bài 3: Moore hay Mealy?

Một detector bật output ngay trong chu kỳ nhận bit cuối của mẫu, dựa trên state hiện tại và bit mới. Đây là dạng nào?

**Gợi ý:** Mealy vì output phụ thuộc state và input hiện tại.

### Bài 4: Binary encoding

Một FSM có 9 trạng thái. Cần tối thiểu bao nhiêu flip-flop cho binary encoding?

**Gợi ý:** ceil(log2(9)) = 4 bit.

### Bài 5: One-hot encoding

FSM có 6 trạng thái. One-hot cần bao nhiêu state flip-flop và mã hợp lệ có đặc điểm gì?

**Gợi ý:** 6 flip-flop; đúng một bit được bật tại một thời điểm.

### Bài 6: Latch ngoài ý muốn

Trong always_comb, tín hiệu write_en chỉ được gán ở state WRITEBACK. Vì sao cần gán write_en = 0 trước case?

**Gợi ý:** Để các trạng thái khác cũng có giá trị xác định; nếu thiếu phép gán, công cụ có thể suy diễn latch giữ giá trị cũ.

### Bài 7: Handshake

Một transfer chỉ xảy ra khi valid và ready cùng bằng 1 tại cạnh clock. Nếu valid=1 nhưng ready=0, FSM có nên coi dữ liệu đã được nhận không?

**Gợi ý:** Không. Producer cần giữ valid/data theo giao thức cho đến khi handshake hoàn tất.

### Bài 8: Metastability

Một nút nhấn nối trực tiếp vào input FSM chạy bằng clock 100 MHz. Vì sao nên có synchronizer?

**Gợi ý:** Nút nhấn không đồng bộ với clock; chuyển mức gần cạnh lấy mẫu có thể làm flip-flop metastable. Synchronizer giảm xác suất trạng thái đó lan vào logic.

### Bài 9: Overlap detector

Với detector 101, sau khi phát hiện mẫu, vì sao chuyển về S1 thay vì S0?

**Gợi ý:** Bit cuối của mẫu vừa nhận là 1, có thể đồng thời là bit đầu của mẫu tiếp theo; S1 giữ thông tin hậu tố để phát hiện overlap.

### Bài 10: State recovery

Một FSM one-hot có mã 00000 sau lỗi. Vì sao nhánh default cần xác định trạng thái và output an toàn?

**Gợi ý:** Mã zero-hot không phải trạng thái hợp lệ; nếu không xử lý, FSM có thể kẹt hoặc phát tín hiệu điều khiển sai.

## 16. Thuật ngữ cốt lõi

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Finite State Machine (FSM)** | Mô hình tuần tự với tập hữu hạn trạng thái và quy tắc chuyển |
| **State** | Chế độ hoạt động hiện tại của mạch |
| **State register** | Flip-flop lưu mã trạng thái hiện tại |
| **Next-state logic** | Logic tổ hợp tính trạng thái kế tiếp |
| **Output logic** | Logic tạo đầu ra từ state và có thể cả input |
| **State diagram** | Sơ đồ nút/trạng thái và mũi tên/chuyển tiếp |
| **State transition table** | Bảng trạng thái hiện tại, input và trạng thái kế tiếp |
| **Moore machine** | FSM có output chỉ phụ thuộc trạng thái |
| **Mealy machine** | FSM có output phụ thuộc trạng thái và input |
| **Binary encoding** | Mã hóa trạng thái bằng số bit nhị phân tối thiểu |
| **One-hot encoding** | Mỗi trạng thái có một bit riêng, một bit bật tại một thời điểm |
| **Gray encoding** | Mã mà các trạng thái liền kề trong chuỗi thiết kế đổi một bit |
| **Flip-flop** | Phần tử nhớ lấy mẫu dữ liệu theo cạnh clock |
| **Clock** | Tín hiệu định thời cho cập nhật tuần tự |
| **Reset** | Tín hiệu đưa state register về trạng thái xác định |
| **Setup time / hold time** | Khoảng ổn định dữ liệu trước/sau cạnh lấy mẫu |
| **Latch** | Phần tử nhớ nhạy mức; có thể bị suy diễn ngoài ý muốn trong RTL |
| **Glitch** | Xung ngắn không mong muốn do độ trễ đường logic khác nhau |
| **Metastability** | Trạng thái chưa ổn định của phần tử nhớ khi vi phạm timing lấy mẫu |
| **Synchronizer** | Mạch đồng bộ tín hiệu bất đồng bộ vào clock domain |
| **Clock-domain crossing (CDC)** | Trao đổi tín hiệu/dữ liệu giữa các miền clock khác nhau |
| **Handshake** | Cơ chế phối hợp producer/consumer, ví dụ valid/ready |
| **Datapath** | Các phần tử lưu trữ và xử lý dữ liệu của mạch |
| **Control unit** | Khối phát tín hiệu điều khiển datapath |
| **State recovery** | Cơ chế đưa FSM về trạng thái hợp lệ/an toàn sau lỗi |
| **Coverage** | Mức độ trạng thái, chuyển tiếp và điều kiện đã được kiểm thử |

FSM biến yêu cầu điều khiển thành một mô hình hữu hạn có thể vẽ, lập bảng, viết RTL và kiểm thử. State register ghi nhớ mạch đang ở bước nào; next-state logic quyết định bước kế tiếp; output logic điều khiển datapath hoặc thiết bị. Moore giúp đầu ra gắn với trạng thái, Mealy cho phép phản hồi theo đầu vào trong chu kỳ; binary, one-hot và Gray tạo các đánh đổi khác nhau về số flip-flop, độ sâu logic và switching. **Hãy đặc tả mọi trạng thái và điều kiện chuyển, xác định reset/safe state, đồng bộ đầu vào và kiểm tra timing**; một FSM đúng không chỉ đi đúng đường trong trường hợp bình thường mà còn phải có hành vi xác định khi chờ lâu, nhận tín hiệu lỗi hoặc gặp mã trạng thái không hợp lệ.
