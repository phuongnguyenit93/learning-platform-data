# Mạch tổ hợp và mạch tuần tự: khác biệt về trạng thái

Một mạch số nhận các tín hiệu nhị phân ở đầu vào và tạo ra tín hiệu nhị phân ở đầu ra. Có mạch chỉ phản hồi theo những giá trị đầu vào đang xuất hiện; cũng có mạch phải ghi nhớ điều gì đã xảy ra trước đó để quyết định đầu ra tiếp theo. Sự khác biệt này tạo nên hai nhóm cơ bản của logic số: **mạch tổ hợp** (*combinational circuit*) và **mạch tuần tự** (*sequential circuit*).

Mạch tổ hợp là nền tảng của các phép tính và lựa chọn dữ liệu như cộng nhị phân, so sánh, mã hóa và chọn kênh. Mạch tuần tự bổ sung khả năng lưu trạng thái, nhờ đó có thể xây dựng thanh ghi, bộ đếm, bộ điều khiển và máy trạng thái hữu hạn. Hiểu được vai trò của trạng thái giúp người học kết nối cổng logic với cách CPU lưu dữ liệu và điều khiển quá trình thực thi.

## 1. Hai cách mạch số tạo ra đầu ra

### Mạch tổ hợp: đầu ra phụ thuộc đầu vào hiện tại

Trong mô hình logic lý tưởng, đầu ra của **mạch tổ hợp** chỉ phụ thuộc vào tổ hợp giá trị đầu vào tại thời điểm đang xét. Mạch không có phần tử lưu trạng thái để ghi nhớ các giá trị đầu vào trước đó.

Nếu ký hiệu vector đầu vào tại thời điểm t là X(t), vector đầu ra là Y(t), ta mô tả mạch tổ hợp bằng hàm logic:

    Y(t) = F(X(t))

Khi cùng một tổ hợp đầu vào được đưa vào, mạch sẽ cho cùng một kết quả logic, bất kể trước đó đầu vào đã đi qua những giá trị nào. Ví dụ, cổng AND có đầu ra bằng 1 chỉ khi cả hai đầu vào đều bằng 1.

Các khối mạch tổ hợp thường gặp:

- Cổng logic AND, OR, NOT, XOR, NAND, NOR.
- Bộ cộng, bộ trừ và bộ so sánh.
- Bộ chọn kênh (*multiplexer*), bộ giải mã (*decoder*) và bộ mã hóa (*encoder*).
- Mạch kiểm tra chẵn lẻ và tạo mã kiểm tra.
- Mạch tính toán địa chỉ hoặc kết quả logic trong datapath.

Mạch tổ hợp có thể gồm nhiều tầng cổng logic nối tiếp nhau. Tín hiệu cần thời gian lan truyền qua các cổng trước khi đầu ra ổn định. Vì vậy, “phụ thuộc đầu vào hiện tại” là mô hình chức năng sau khi tín hiệu đã ổn định; trong phần cứng thực, đầu ra có thể thay đổi trễ và xuất hiện xung chuyển tiếp ngắn.

### Mạch tuần tự: đầu ra phụ thuộc cả trạng thái đã lưu

**Mạch tuần tự** (*sequential circuit*) có khả năng lưu thông tin về quá khứ dưới dạng **trạng thái** (*state*). Đầu ra của nó có thể phụ thuộc vào đầu vào hiện tại và trạng thái đang lưu:

    Y(t) = G(X(t), S(t))

Trong đó S(t) là trạng thái hiện tại. Mạch cũng có quy tắc cập nhật trạng thái:

    S(t+1) = H(X(t), S(t))

Như vậy, mạch tuần tự vừa tính toán đầu ra, vừa quyết định trạng thái nào cần lưu để sử dụng ở bước tiếp theo. Hai lần đưa cùng đầu vào vào mạch có thể cho đầu ra khác nhau nếu trạng thái trước đó khác nhau.

Ví dụ, một bộ đếm nhị phân có đầu vào cho phép đếm. Khi cho phép đếm, giá trị đầu ra tăng thêm một; khi không cho phép, bộ đếm giữ nguyên giá trị. Kết quả phụ thuộc vào giá trị đã được lưu trước đó, nên đây là mạch tuần tự.

Các khối mạch tuần tự thường gặp:

- Chốt (*latch*) và flip-flop.
- Thanh ghi (*register*) và thanh ghi dịch (*shift register*).
- Bộ đếm (*counter*).
- Máy trạng thái hữu hạn (*finite-state machine – FSM*).
- Bộ điều khiển tuần tự và các mạch giao tiếp theo chu kỳ.

## 2. So sánh trực tiếp

| Tiêu chí | Mạch tổ hợp | Mạch tuần tự |
|---|---|---|
| Cơ sở tạo đầu ra | Đầu vào hiện tại | Đầu vào hiện tại và trạng thái đã lưu |
| Bộ nhớ trạng thái | Không có phần tử lưu trạng thái trong mô hình chức năng | Có phần tử lưu trạng thái |
| Lịch sử đầu vào | Không cần để xác định kết quả hiện tại | Có thể ảnh hưởng thông qua trạng thái |
| Mô hình | Y = F(X) | Y = G(X, S), S kế tiếp = H(X, S) |
| Thành phần thường dùng | Cổng logic, bộ cộng, MUX, decoder | Latch, flip-flop, thanh ghi, bộ đếm |
| Vai trò điển hình | Tính toán và biến đổi dữ liệu | Lưu dữ liệu, đếm sự kiện, điều khiển theo bước |

Một cách tự kiểm tra hữu ích là hỏi: nếu giữ nguyên đầu vào, mạch có cần nhớ giá trị đã lưu trước đó để xác định đầu ra hay không? Nếu có, mạch có hành vi tuần tự. Nếu đầu ra chỉ được xác định bởi tổ hợp đầu vào hiện tại sau khi tín hiệu ổn định, đó là hành vi tổ hợp.

## 3. Mạch tổ hợp hoạt động như thế nào?

Mạch tổ hợp được xây dựng từ các cổng logic. Mỗi cổng thực hiện một hàm Boolean; khi nối các cổng thành mạng, đầu ra của mạng là hàm Boolean của các đầu vào ban đầu.

### Ví dụ 1: Bộ cộng bán phần

Bộ cộng bán phần (*half adder*) cộng hai bit A và B, tạo ra bit tổng S và bit nhớ C:

    S = A XOR B
    C = A AND B

Bảng chân trị:

| A | B | S (tổng) | C (nhớ) |
|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 |
| 0 | 1 | 1 | 0 |
| 1 | 0 | 1 | 0 |
| 1 | 1 | 0 | 1 |

Đầu ra được xác định hoàn toàn bởi A và B. Bộ cộng bán phần không cần biết phép cộng trước đó đã tạo ra kết quả gì. Vì vậy, đây là mạch tổ hợp.

Để cộng các số nhị phân nhiều bit, có thể ghép các bộ cộng đầy đủ (*full adder*) để mỗi vị trí xử lý hai bit đầu vào và bit nhớ truyền từ vị trí thấp hơn. Bộ cộng đầy đủ vẫn là mạch tổ hợp: đầu ra tổng và bit nhớ chỉ phụ thuộc ba đầu vào A, B và carry-in.

### Ví dụ 2: Bộ chọn kênh

Bộ chọn hai ngõ vào (*2-to-1 multiplexer*, MUX) có hai dữ liệu D0, D1 và tín hiệu chọn S. Đầu ra Y được xác định như sau:

    Y = (NOT S AND D0) OR (S AND D1)

- Khi S = 0, Y = D0.
- Khi S = 1, Y = D1.

MUX không lưu lại dữ liệu đã chọn. Nếu D0, D1 hoặc S thay đổi, đầu ra sẽ thay đổi theo sau thời gian lan truyền của mạch. Vì thế MUX là một khối tổ hợp, dù nó thường được dùng ở đầu vào của thanh ghi trong mạch tuần tự.

### Độ trễ lan truyền và trạng thái chuyển tiếp

Cổng logic thực tế không đổi đầu ra tức thời. Sau khi đầu vào thay đổi, cần một khoảng thời gian để tín hiệu lan truyền qua transistor và các tầng logic. Khoảng thời gian này được gọi là **độ trễ lan truyền** (*propagation delay*).

Nếu một đường đi qua nhiều cổng nối tiếp, độ trễ tổng có thể lớn hơn độ trễ của một cổng đơn. Đường có độ trễ lớn nhất thường giới hạn tốc độ mà mạch tổ hợp có thể hoạt động ổn định.

Trong lúc các tín hiệu đầu vào thay đổi không đồng thời, một số đầu ra trung gian có thể tạm thời tạo ra giá trị không mong muốn. Xung ngắn như vậy thường được gọi là *glitch* hoặc hazard. Thiết kế phải xem xét hiện tượng này nếu đầu ra điều khiển một tín hiệu nhạy, được lấy mẫu hoặc được dùng làm xung clock.

## 4. Mạch tuần tự cần phần tử lưu trạng thái

Để ghi nhớ một bit, mạch tuần tự cần phần tử có thể duy trì giá trị sau khi đầu vào thay đổi. Hai thành phần cơ bản là **latch** và **flip-flop**.

### Latch: nhạy theo mức tín hiệu cho phép

Latch là phần tử lưu một bit, có thể thay đổi đầu ra trong khoảng thời gian tín hiệu cho phép đang ở mức kích hoạt. Với D latch có tín hiệu Enable:

- Khi Enable ở mức kích hoạt, đầu ra Q theo đầu vào D sau độ trễ của phần tử.
- Khi Enable không còn ở mức kích hoạt, latch giữ giá trị Q cuối cùng.

Do latch nhạy theo mức, nó còn được gọi là phần tử *level-sensitive*. Trong khoảng latch mở, thay đổi ở D có thể truyền đến Q. Khi latch đóng, dữ liệu được giữ lại.

### Flip-flop: lấy mẫu tại cạnh clock

Flip-flop thường lưu một bit và cập nhật đầu ra tại một cạnh xác định của tín hiệu clock. Với D flip-flop kích hoạt cạnh lên:

- Tại cạnh lên của clock, giá trị D được lấy mẫu và trở thành giá trị Q mới.
- Giữa các cạnh clock, Q giữ nguyên, miễn là không có tác động từ các tín hiệu điều khiển bất đồng bộ như reset.

Mô hình cập nhật:

    Tại cạnh clock kích hoạt: Q mới = D được lấy mẫu
    Giữa hai cạnh clock:      Q giữ giá trị trước đó

Sơ đồ khái niệm:

    D ─────────────┐
                   v
              ┌─────────┐
    Clock ───>│ D flip- │───> Q
              │  flop   │
              └─────────┘

Latch và flip-flop đều lưu trạng thái, nhưng cách chúng cho phép dữ liệu đi vào khác nhau. Latch nhạy theo mức Enable; flip-flop thường lấy mẫu ở cạnh clock. Hai loại phần tử này không thể thay thế tùy tiện cho nhau trong mọi thiết kế vì chúng có đặc tính thời gian và cách điều khiển khác nhau.

## 5. Clock và mạch tuần tự đồng bộ

Nhiều mạch tuần tự dùng một tín hiệu **clock** để xác định thời điểm trạng thái được cập nhật. Mạch như vậy được gọi là mạch tuần tự đồng bộ (*synchronous sequential circuit*).

Clock thường là tín hiệu tuần hoàn gồm các mức cao và thấp. Một cạnh clock là thời điểm chuyển mức, chẳng hạn từ 0 lên 1 (cạnh lên) hoặc từ 1 xuống 0 (cạnh xuống). Các flip-flop trong một miền clock thường lấy mẫu dữ liệu theo cùng cạnh, giúp các bước cập nhật trạng thái được phối hợp.

    Clock:  ___/‾‾‾\___/‾‾‾\___/‾‾‾\___
                ↑       ↑       ↑
             Cạnh lên Cạnh lên Cạnh lên

Giả sử một D flip-flop nhận D = 1 trước cạnh lên đầu tiên, D = 0 trước cạnh lên thứ hai và D = 1 trước cạnh lên thứ ba. Q sẽ lần lượt nhận 1, 0, 1 tại các cạnh tương ứng và giữ giá trị giữa các cạnh.

Clock tạo ra nhịp phối hợp, nhưng không tự làm cho mọi mạch trở nên đúng. Dữ liệu phải ổn định đủ lâu quanh thời điểm lấy mẫu. Thiết kế còn phải đáp ứng các ràng buộc thời gian như setup time và hold time.

### Setup time và hold time

- **Setup time** là khoảng thời gian tối thiểu mà dữ liệu ở đầu vào D phải ổn định trước cạnh clock kích hoạt.
- **Hold time** là khoảng thời gian tối thiểu mà dữ liệu phải tiếp tục ổn định sau cạnh clock đó.

Nếu dữ liệu thay đổi quá gần cạnh lấy mẫu, flip-flop có thể rơi vào trạng thái không xác định trong một khoảng thời gian gọi là **metastability**. Đầu ra có thể mất nhiều thời gian hơn bình thường để ổn định về 0 hoặc 1. Mạch đồng bộ thường dùng các tầng đồng bộ hóa để giảm xác suất trạng thái metastable truyền vào logic tiếp theo khi nhận tín hiệu từ miền clock khác hoặc từ thế giới bên ngoài.

### Mạch tuần tự bất đồng bộ

Không phải mọi mạch tuần tự đều dùng chung một clock. Mạch tuần tự bất đồng bộ (*asynchronous sequential circuit*) có thể cập nhật trạng thái khi đầu vào hoặc sự kiện thay đổi, không chờ cạnh clock toàn cục. Những mạch này có thể phản hồi nhanh, nhưng việc thiết kế và phân tích khó hơn do phụ thuộc độ trễ đường truyền, thứ tự sự kiện và nguy cơ race condition.

Ngoài ra, ngay cả mạch đồng bộ cũng có thể có tín hiệu reset hoặc set bất đồng bộ. Vì vậy, cần phân biệt cách cập nhật trạng thái bình thường với cách các tín hiệu điều khiển đặc biệt tác động lên phần tử lưu trữ.

## 6. Thanh ghi: lưu một từ nhị phân

Một **thanh ghi** (*register*) là nhóm các phần tử lưu bit được điều khiển để lưu một từ nhị phân. Ví dụ, thanh ghi 8 bit thường được tạo từ tám flip-flop, mỗi flip-flop lưu một bit.

    D[7:0] ──> [ 8 flip-flop dùng chung clock ] ──> Q[7:0]

Khi có cạnh clock kích hoạt, cả tám bit có thể được cập nhật đồng thời. Giữa các cạnh, thanh ghi giữ từ dữ liệu đã lưu. Thanh ghi có thể có tín hiệu enable để chỉ nạp dữ liệu khi được cho phép, hoặc tín hiệu reset để đưa về trạng thái xác định.

Thanh ghi là thành phần quan trọng trong CPU:

- Thanh ghi dữ liệu giữ toán hạng và kết quả trung gian.
- Thanh ghi lệnh giữ thông tin lệnh đang được xử lý.
- Bộ đếm chương trình (*program counter*) giữ địa chỉ lệnh tiếp theo.
- Thanh ghi trạng thái lưu các cờ hoặc thông tin điều khiển.

Các thanh ghi này giúp CPU lưu trạng thái giữa các chu kỳ thực thi. Những mạch tổ hợp như ALU có thể tính kết quả từ các giá trị đọc ra từ thanh ghi; kết quả sau đó được ghi trở lại thanh ghi tại cạnh clock phù hợp.

## 7. Bộ đếm: ví dụ điển hình của mạch tuần tự

Bộ đếm nhị phân lưu giá trị hiện tại và cập nhật giá trị đó theo mỗi sự kiện hoặc cạnh clock. Xét bộ đếm tăng 2 bit, bắt đầu từ 00:

| Số cạnh clock đã đếm | Q1 Q0 |
|---:|:---:|
| 0 | 00 |
| 1 | 01 |
| 2 | 10 |
| 3 | 11 |
| 4 | 00 |
| 5 | 01 |

Sau trạng thái 11, bộ đếm quay về 00 vì chỉ có hai bit. Đây là bộ đếm modulo 4.

Có thể xây dựng bộ đếm bằng hai D flip-flop. Nếu bộ đếm tăng một ở mỗi cạnh clock:

    D0 = NOT Q0
    D1 = Q1 XOR Q0

Trong đó Q1, Q0 là trạng thái hiện tại và D1, D0 là dữ liệu sẽ được nạp ở cạnh clock tiếp theo. Hai phương trình này là mạch tổ hợp tạo trạng thái kế tiếp; hai flip-flop lưu trạng thái. Sự kết hợp giữa logic tổ hợp và phần tử lưu trữ tạo thành mạch tuần tự.

Điều này cho thấy mạch tuần tự không phải chỉ gồm các phần tử nhớ. Nó thường gồm hai phần:

1. **Logic trạng thái kế tiếp:** tính giá trị sẽ được lưu từ trạng thái hiện tại và đầu vào.
2. **Phần tử lưu trạng thái:** giữ giá trị và cập nhật nó tại thời điểm quy định.

## 8. Máy trạng thái hữu hạn

**Máy trạng thái hữu hạn** (*finite-state machine – FSM*) mô hình hóa một hệ thống bằng tập trạng thái hữu hạn, điều kiện chuyển trạng thái và đầu ra. FSM thường được dùng để xây dựng bộ điều khiển, giao thức giao tiếp, bộ điều khiển thang máy hoặc chu trình đèn giao thông.

Một FSM có:

- Tập trạng thái có thể có.
- Trạng thái hiện tại.
- Tín hiệu đầu vào.
- Quy tắc chuyển sang trạng thái kế tiếp.
- Đầu ra tương ứng với trạng thái hoặc với cả trạng thái và đầu vào.

Ví dụ bộ điều khiển đèn giao thông đơn giản có ba trạng thái:

    RED ──hết thời gian──> GREEN
     ^                       |
     |                       | hết thời gian
     |                       v
    YELLOW <─────────────────
             hết thời gian

Bộ điều khiển dùng trạng thái hiện tại để biết đèn nào đang bật. Khi bộ định thời báo hết thời gian, logic chuyển trạng thái quyết định trạng thái kế tiếp. Các flip-flop lưu mã trạng thái; mạch tổ hợp giải mã trạng thái thành tín hiệu điều khiển đèn.

Hai cách mô tả đầu ra FSM thường gặp:

- **Moore:** đầu ra phụ thuộc trạng thái hiện tại, Y = G(S).
- **Mealy:** đầu ra phụ thuộc trạng thái hiện tại và đầu vào, Y = G(S, X).

Moore thường giúp đầu ra chỉ thay đổi khi trạng thái thay đổi; Mealy có thể phản hồi đầu vào ngay trong trạng thái hiện tại. Cách chọn phụ thuộc yêu cầu thời gian, độ ổn định đầu ra và độ phức tạp thiết kế.

## 9. Mạch tổ hợp và tuần tự phối hợp trong CPU

Một CPU không được tạo hoàn toàn từ mạch tổ hợp hoặc hoàn toàn từ mạch tuần tự. Hai loại mạch phối hợp để thực hiện chu trình xử lý:

    Thanh ghi nguồn
          |
          v
    Mạch tổ hợp (ALU / logic điều khiển)
          |
          v
    Thanh ghi đích
          |
          └── Trạng thái được dùng ở chu kỳ tiếp theo

Ví dụ, khi thực hiện phép cộng:

1. Các thanh ghi cung cấp hai toán hạng cho ALU.
2. Mạch tổ hợp trong ALU tính tổng và các cờ trạng thái.
3. Kết quả đi đến đầu vào của thanh ghi đích.
4. Tại cạnh clock phù hợp, thanh ghi nhận kết quả.
5. Ở chu kỳ sau, giá trị đã lưu có thể được dùng làm đầu vào cho phép tính tiếp theo.

Logic tổ hợp thực hiện phép tính trong chu kỳ; thanh ghi lưu kết quả để duy trì trạng thái giữa các chu kỳ. Bộ điều khiển tuần tự quyết định khi nào dữ liệu được nạp, phép toán nào được chọn và bước thực thi nào sẽ diễn ra tiếp theo.

## 10. Cách nhận diện một mạch qua sơ đồ

Khi đọc sơ đồ logic, có thể lần lượt đặt các câu hỏi:

1. Đầu ra có thể được biểu diễn chỉ bằng hàm Boolean của các đầu vào hiện tại hay không?
2. Có latch, flip-flop hoặc phần tử lưu trữ nào không?
3. Có đường hồi tiếp từ đầu ra hoặc trạng thái đã lưu quay lại logic đầu vào không?
4. Có tín hiệu clock, enable, reset hoặc sự kiện cập nhật trạng thái không?
5. Mạch có cần biết giá trị đã lưu từ chu kỳ trước để quyết định kết quả không?

Một đường hồi tiếp là dấu hiệu cần xem xét, nhưng không phải mọi đường hồi tiếp đều tự động chứng minh mạch là một hệ thống tuần tự có lưu trạng thái. Cần xác định có phần tử lưu trữ hoặc hành vi phụ thuộc lịch sử hay không. Ngược lại, một sơ đồ tuần tự có thể vẽ logic tính trạng thái kế tiếp và flip-flop thành các khối riêng, nên đường hồi tiếp có thể không được thể hiện theo cách trực quan.

## 11. Những nhầm lẫn thường gặp

- **Mạch tổ hợp không có nghĩa là đầu ra đổi tức thời.** Cổng thực có độ trễ lan truyền; mô hình tổ hợp chỉ mô tả quan hệ logic sau khi tín hiệu ổn định.
- **Mạch tuần tự không chỉ là mạch có clock.** Có mạch tuần tự bất đồng bộ; latch cũng là phần tử lưu trạng thái nhạy theo mức.
- **Clock không phải dữ liệu.** Clock quy định thời điểm cập nhật, còn dữ liệu là giá trị được lấy mẫu hoặc lưu.
- **Thanh ghi không phải một mạch tổ hợp.** Thanh ghi có phần tử lưu bit nên giữ trạng thái qua thời gian.
- **Logic tính trạng thái kế tiếp có thể là mạch tổ hợp.** Mạch tuần tự thường kết hợp logic tổ hợp với phần tử lưu trữ.
- **Cùng đầu vào không bảo đảm cùng đầu ra đối với mạch tuần tự.** Trạng thái hiện tại có thể khác nhau do lịch sử hoạt động khác nhau.
- **Reset không phải lúc nào cũng đồng bộ.** Reset có thể được thiết kế đồng bộ với clock hoặc bất đồng bộ tùy phần tử và yêu cầu hệ thống.

## 12. Tự kiểm tra

1. Nếu một mạch luôn cho cùng đầu ra khi nhận cùng tổ hợp đầu vào sau khi tín hiệu ổn định, mạch đó thuộc nhóm nào? Vì sao?
2. Vì sao bộ cộng bán phần là mạch tổ hợp dù nó tạo ra bit nhớ?
3. Một D flip-flop khác latch ở cách cập nhật đầu ra như thế nào?
4. Vai trò của clock trong mạch tuần tự đồng bộ là gì?
5. Vì sao bộ đếm 2 bit cần lưu trạng thái thay vì chỉ dùng một mạng cổng tổ hợp?
6. Trong bộ đếm 2 bit, phần nào tính trạng thái kế tiếp và phần nào lưu trạng thái?
7. Setup time và hold time giúp bảo đảm điều gì khi lấy mẫu dữ liệu?
8. CPU cần cả mạch tổ hợp lẫn mạch tuần tự để thực hiện một phép tính qua nhiều chu kỳ như thế nào?

Khi trả lời được các câu hỏi này, người học có thể phân biệt mạch dựa trên việc có lưu trạng thái hay không, mô tả được quan hệ giữa đầu vào, đầu ra và trạng thái, đồng thời giải thích vì sao latch, flip-flop, thanh ghi và bộ đếm là nền tảng của các hệ thống số có khả năng ghi nhớ và điều khiển.
