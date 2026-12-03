# Mô hình máy ngăn xếp và máy thanh ghi

Khi một chương trình chạy, bộ thực thi phải biết **lấy toán hạng ở đâu, thực hiện phép toán nào và đặt kết quả vào đâu**. Có hai cách tổ chức phổ biến để mô tả việc này: **máy ngăn xếp** (*stack machine*) và **máy thanh ghi** (*register machine*). Chúng khác nhau chủ yếu ở cách các lệnh xác định nơi chứa những giá trị đang xử lý.

Trong module **RUNTIME_FUNDAMENTALS**, nội dung này thuộc phần **mô hình thực thi chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình. Cùng một phép tính có thể được biểu diễn bằng cả hai mô hình; chương trình có thể được thông dịch, biên dịch hoặc chuyển đổi giữa các dạng biểu diễn trước và trong thời gian chạy.

## 1. Mô hình thực thi trả lời câu hỏi gì?

Hãy xét một phép toán:

~~~text
result = (a + b) * (c - d)
~~~

Để thực hiện phép toán, một bộ thực thi cần làm rõ:

1. **Lệnh hiện tại là gì?** Bộ đếm lệnh hoặc con trỏ lệnh (*program counter*, PC) xác định vị trí xử lý kế tiếp.
2. **Giá trị đầu vào nằm ở đâu?** Có thể ở bộ nhớ, vùng lưu giá trị tạm, thanh ghi hoặc một nguồn khác.
3. **Lệnh xác định các toán hạng như thế nào?** Chúng được lấy ngầm từ đỉnh ngăn xếp, hoặc được chỉ rõ bằng tên/chỉ số thanh ghi.
4. **Kết quả đi về đâu?** Có thể được đẩy vào ngăn xếp, gán cho thanh ghi đích hoặc ghi ra bộ nhớ.
5. **Điều khiển chuyển tiếp thế nào?** Hệ thống thực hiện lệnh kế tiếp, rẽ nhánh, gọi hàm hoặc kết thúc.

Từ góc nhìn mô hình, có thể biểu diễn trạng thái khi chạy như sau:

~~~text
Máy ngăn xếp:  Trạng thái = (PC, ngăn_xếp_toán_hạng, bộ_nhớ, ...)
Máy thanh ghi: Trạng thái = (PC, tập_thanh_ghi,      bộ_nhớ, ...)
~~~

Dấu ba chấm nhắc rằng hệ thống thực tế còn có thông tin về lời gọi, ngoại lệ, quyền truy cập, thiết bị, v.v. **Stack machine** và **register machine** chỉ nhấn mạnh cách xử lý toán hạng; chúng không mô tả đầy đủ tất cả dịch vụ runtime.

Ở đây, từ *máy* có thể chỉ một **máy trừu tượng** được định nghĩa bằng tập lệnh, một **bộ thực thi bytecode** hoặc một kiểu thiết kế tập lệnh của phần cứng. Không nhất thiết phải tồn tại một máy vật lý riêng cho mỗi mô hình.

## 2. Máy ngăn xếp (stack machine)

### 2.1. Nguyên lý: toán hạng nằm trên đỉnh ngăn xếp

Máy ngăn xếp sử dụng một **ngăn xếp toán hạng** (*operand stack*) để lưu các giá trị tạm thời. Lệnh thường lấy giá trị từ đỉnh ngăn xếp và đưa kết quả trở lại đó. Ngăn xếp tuân theo nguyên tắc **vào sau, ra trước** (*last in, first out*, LIFO).

Các thao tác cơ bản:

| Thao tác | Ý nghĩa |
|---|---|
| **PUSH value** | Đưa một giá trị lên đỉnh ngăn xếp. |
| **POP** | Lấy và loại giá trị trên đỉnh ngăn xếp. |
| **DUP** | Sao chép giá trị trên đỉnh, thường không xóa bản gốc. |
| **ADD** | Lấy hai giá trị trên cùng, cộng chúng và đẩy kết quả lên. |
| **SUB** | Lấy hai giá trị trên cùng, trừ theo thứ tự quy định và đẩy kết quả lên. |

Ví dụ, khi ngăn xếp đang có hai giá trị:

~~~text
         TRƯỚC ADD               SAU ADD
       ┌────────────┐
Đỉnh → │ b          │       ┌────────────┐
       ├────────────┤       │ a + b      │ ← Đỉnh
       │ a          │       └────────────┘
       └────────────┘

ADD: lấy b trước, rồi a; đặt a + b lên ngăn xếp.
~~~

Các lệnh tính toán có thể **không cần ghi rõ toán hạng** trong mã lệnh vì vị trí của chúng được quy định ngầm bởi đỉnh ngăn xếp. Vì thế người ta thường gọi thiết kế này là mô hình lệnh **không địa chỉ** (*zero-address*) đối với các phép toán số học. Điều này không có nghĩa *mọi* lệnh đều thiếu toán hạng: lệnh tải một hằng số, đọc biến hoặc nhảy đến một vị trí vẫn cần tham số.

### 2.2. Thực hiện một biểu thức

Ta dùng một tập lệnh giả định:

- **LOAD x**: đọc giá trị của biến x từ bộ nhớ và đẩy lên ngăn xếp.
- **ADD**: lấy right, rồi left; đẩy left + right.
- **SUB**: lấy right, rồi left; đẩy left - right.
- **MUL**: lấy right, rồi left; đẩy left × right.
- **STORE x**: lấy giá trị trên đỉnh ngăn xếp và ghi vào biến x.

Đây là **tập lệnh minh họa**, không phải cú pháp bắt buộc của một CPU hay ngôn ngữ cụ thể:

~~~text
LOAD a
LOAD b
ADD
LOAD c
LOAD d
SUB
MUL
STORE result
~~~

Nếu biểu diễn ngăn xếp theo dạng **[đáy, ..., đỉnh]**, ta có vết thực thi:

| Bước | Lệnh | Ngăn xếp sau khi thực hiện |
|---:|---|---|
| 0 | Bắt đầu | [] |
| 1 | LOAD a | [a] |
| 2 | LOAD b | [a, b] |
| 3 | ADD | [a+b] |
| 4 | LOAD c | [a+b, c] |
| 5 | LOAD d | [a+b, c, d] |
| 6 | SUB | [a+b, c-d] |
| 7 | MUL | [(a+b)*(c-d)] |
| 8 | STORE result | []; result nhận kết quả |

Với a = 2, b = 3, c = 10, d = 4, phép tính là (2+3) × (10-4) = **30**. Bước SUB cần giữ đúng thứ tự: **toán hạng lấy ra đầu tiên là vế phải**, nên kết quả là c-d, không phải d-c.

Nhờ quy tắc thao tác trên đỉnh ngăn xếp, mã của các phép tính được viết khá gọn. Nhưng muốn biết giá trị một lệnh đang sử dụng, người đọc thường phải **theo dõi những lệnh trước đó và trạng thái ngăn xếp**.

### 2.3. Chiều sâu ngăn xếp và lỗi thường gặp

Giả sử mỗi lệnh có một **hiệu ứng ngăn xếp** (*stack effect*) được mô tả bằng số giá trị tiêu thụ và tạo ra:

| Lệnh | Số giá trị lấy ra | Số giá trị đẩy vào | Thay đổi độ sâu |
|---|---:|---:|---:|
| LOAD x | 0 | 1 | +1 |
| ADD, SUB, MUL | 2 | 1 | -1 |
| DUP | 1 | 2 | +1 |
| STORE x | 1 | 0 | -1 |

Máy phải tránh **stack underflow**: chẳng hạn, thực hiện ADD khi chỉ có một giá trị sẽ thiếu toán hạng. Một bộ thực thi có thể phát hiện lỗi lúc chạy; một hệ thống có bước xác minh mã lệnh (*verification*) cũng có thể phát hiện trước khi cho thực thi.

Khi rẽ nhánh rồi hội tụ ở cùng một vị trí lệnh, nhiều máy ngăn xếp yêu cầu các nhánh tạo ra trạng thái ngăn xếp **tương thích về độ sâu và kiểu giá trị**. Đây là điều quan trọng để lệnh tiếp theo biết sẽ lấy đúng loại toán hạng nào. Quy tắc chi tiết khác nhau giữa các máy.

### 2.4. Ngăn xếp toán hạng không phải mọi loại stack

Từ *stack* xuất hiện ở nhiều nơi:

| Khái niệm | Dùng để làm gì? | Có đồng nghĩa operand stack không? |
|---|---|---|
| **Operand stack** | Giữ giá trị trung gian cho các phép toán trong mô hình stack machine. | Đây chính là ngăn xếp đang xét. |
| **Call stack** | Theo dõi lời gọi, điểm trở về, biến cục bộ hoặc các khung gọi hàm. | Không; hai chức năng có thể tách biệt hoặc phối hợp. |
| **Stack memory của tiến trình/luồng** | Một vùng nhớ thường được hệ điều hành hoặc runtime dùng cho stack và dữ liệu tạm. | Không bắt buộc; operand stack có thể được mô phỏng bằng mảng hoặc cấu trúc khác. |
| **Cấu trúc dữ liệu stack** | Cấu trúc LIFO sử dụng trong thuật toán ứng dụng. | Cùng nguyên tắc LIFO nhưng phục vụ mục đích khác. |

Máy ngăn xếp **không bắt buộc phải đọc/ghi RAM sau từng lệnh**. Bộ thực thi có thể lưu một phần ngăn xếp trong thanh ghi CPU, dùng bộ nhớ đệm, hoặc tối ưu toàn bộ biểu thức thành các lệnh máy khác. *Stack* ở đây là mô hình ngữ nghĩa của toán hạng.

## 3. Máy thanh ghi (register machine)

### 3.1. Nguyên lý: toán hạng được chỉ rõ bằng thanh ghi

Máy thanh ghi chứa các giá trị tạm trong một tập vị trí có tên hoặc chỉ số, thường ký hiệu R0, R1, R2, ... Lệnh chỉ rõ **thanh ghi nguồn** và thường cả **thanh ghi đích**. Thứ tự lấy toán hạng không phụ thuộc vào việc giá trị nào được đẩy lên cuối cùng.

~~~text
Thanh ghi trước lệnh:

R1 = a         R2 = b         R3 = ?

Lệnh: ADD R3, R1, R2
      └─đích └nguồn 1 └nguồn 2

Thanh ghi sau lệnh:

R1 = a         R2 = b         R3 = a + b
~~~

Lệnh trên có dạng **ba toán hạng rõ ràng** (*three-operand instruction*). Nhiều máy khác dùng dạng hai toán hạng, ví dụ ADD R1, R2 có thể hiểu là R1 = R1 + R2. Có cả lệnh chỉ chứa một toán hạng hoặc dùng toán hạng ngầm. Vì vậy **register machine không bắt buộc mọi lệnh đều có ba địa chỉ**.

### 3.2. Biểu diễn cùng phép tính

Dùng các lệnh giả định:

- **LOAD Rd, x**: đọc biến x từ bộ nhớ vào thanh ghi Rd.
- **ADD Rd, Ra, Rb**: gán Rd = Ra + Rb.
- **SUB Rd, Ra, Rb**: gán Rd = Ra - Rb.
- **MUL Rd, Ra, Rb**: gán Rd = Ra × Rb.
- **STORE x, Rs**: ghi giá trị Rs vào biến x.

Phép tính result = (a+b)*(c-d) có thể viết:

~~~text
LOAD R1, a
LOAD R2, b
ADD R3, R1, R2

LOAD R4, c
LOAD R5, d
SUB R6, R4, R5

MUL R7, R3, R6
STORE result, R7
~~~

Các giá trị trung gian có vị trí rõ ràng:

| Bước | Lệnh | Kết quả quan trọng |
|---:|---|---|
| 1–2 | LOAD R1, a; LOAD R2, b | R1 = a; R2 = b |
| 3 | ADD R3, R1, R2 | R3 = a+b |
| 4–5 | LOAD R4, c; LOAD R5, d | R4 = c; R5 = d |
| 6 | SUB R6, R4, R5 | R6 = c-d |
| 7 | MUL R7, R3, R6 | R7 = (a+b)*(c-d) |
| 8 | STORE result, R7 | result nhận kết quả |

Trong ví dụ, cả mã stack và mã thanh ghi đều có **8 lệnh minh họa**. Con số này **không nói lên hiệu năng**: tập lệnh thực tế có thể khác về số lệnh, kích thước mã lệnh, thao tác bộ nhớ, bộ thông dịch và chi phí xử lý.

Điểm quan trọng là ở lệnh **MUL R7, R3, R6**, nguồn của phép nhân được ghi ngay trên lệnh. Để hiểu toán hạng nào đang dùng, người đọc không nhất thiết phải tái tạo toàn bộ trạng thái ngăn xếp. Tuy nhiên, vẫn cần biết **lệnh nào đã tạo ra giá trị của R3 và R6**.

### 3.3. Tái sử dụng và thời gian sống của giá trị

Nếu một giá trị cần được dùng nhiều lần, máy thanh ghi có thể tham chiếu đến cùng một thanh ghi nhiều lần khi giá trị đó còn nguyên:

~~~text
ADD R3, R1, R2    ; R3 = a+b
MUL R4, R3, R3    ; R4 = (a+b)*(a+b)
~~~

Máy ngăn xếp cũng có cơ chế tái sử dụng, chẳng hạn DUP:

~~~text
LOAD a
LOAD b
ADD
DUP
MUL
~~~

Điều đó cho thấy **không có mô hình nào độc quyền khả năng lưu giá trị trung gian**; sự khác biệt nằm ở cách thể hiện việc sử dụng lại.

Trong máy thanh ghi, mỗi giá trị có một **khoảng sống** (*live range*): từ khi giá trị được tạo đến lần sử dụng cuối cần giữ nó. Nếu số thanh ghi khả dụng có hạn, bộ biên dịch hoặc bộ thực thi có thể phải **tái sử dụng thanh ghi** hoặc **chuyển giá trị tạm ra bộ nhớ** (*spill*) rồi nạp lại khi cần.

Ví dụ:

~~~text
LOAD R1, a
LOAD R2, b
ADD R1, R1, R2    ; Ghi đè R1: không cần giữ giá trị a nữa
~~~

Việc ghi đè chỉ hợp lệ nếu giá trị cũ của R1 không còn cần đến. Ngược lại, ghi đè quá sớm sẽ làm sai kết quả.

### 3.4. Thanh ghi ảo và thanh ghi phần cứng

Một chỗ dễ nhầm là từ *register*:

- **Thanh ghi trong mô hình máy ảo** là các vị trí lưu giá trị do tập lệnh ảo quy định. Chúng có thể được triển khai bằng mảng, vùng nhớ trong khung thực thi hoặc những thanh ghi CPU được tối ưu hóa.
- **Thanh ghi phần cứng** là vị trí lưu trữ bên trong bộ xử lý, có số lượng và quy tắc sử dụng theo kiến trúc phần cứng.
- **Thanh ghi trong biểu diễn trung gian của trình biên dịch** có thể là tên logic của những giá trị tạm, đôi khi có số lượng lớn hơn thanh ghi vật lý.

Không nên giả định R1 của một máy thanh ghi trừu tượng nhất thiết tương ứng với một thanh ghi CPU có tên R1. Việc ánh xạ phụ thuộc bộ thông dịch, bộ biên dịch và nền tảng thực thi.

## 4. So sánh trực diện bằng trạng thái và lệnh

| Khía cạnh | Máy ngăn xếp | Máy thanh ghi |
|---|---|---|
| **Nơi giữ toán hạng tạm** | Operand stack theo thứ tự LIFO. | Tập thanh ghi có tên hoặc chỉ số. |
| **Xác định toán hạng** | Phần lớn phép tính lấy ngầm từ đỉnh stack. | Phép tính thường ghi rõ thanh ghi nguồn. |
| **Nơi chứa kết quả** | Thường đẩy lên đỉnh stack. | Thường ghi vào thanh ghi đích. |
| **Dạng lệnh số học** | Thường gọn, có thể không cần chỉ số toán hạng. | Thường mang nhiều chỉ số/định danh hơn. |
| **Theo dõi giá trị** | Cần theo dõi độ sâu và nội dung stack. | Cần theo dõi giá trị và thời gian sống của từng thanh ghi. |
| **Dùng lại giá trị** | Dùng DUP, hoán đổi, tải lại hoặc lưu tạm tùy tập lệnh. | Thường có thể chỉ lại cùng thanh ghi. |
| **Ràng buộc đúng đắn** | Tránh underflow, tương thích trạng thái stack ở điểm nối điều khiển. | Tránh đọc giá trị chưa khởi tạo, ghi đè giá trị còn dùng, dùng sai thanh ghi. |
| **Biểu diễn mã thực thi** | Có thể có lệnh ngắn nhưng cần thêm thao tác sắp xếp stack. | Có thể giảm vài thao tác trung gian nhưng mã lệnh có thể dài hơn vì chỉ số thanh ghi. |
| **Tối ưu hóa** | Bộ thực thi có thể suy luận và biến đổi luồng thao tác trên stack. | Phụ thuộc dữ liệu thường được thể hiện rõ qua tham chiếu thanh ghi. |
| **Môi trường sử dụng** | Máy trừu tượng, bytecode, một số thiết kế tập lệnh phần cứng. | Máy trừu tượng, bytecode, nhiều kiến trúc tập lệnh phần cứng. |

**Không thể suy ra mô hình nào luôn ít lệnh hơn, nhanh hơn hoặc tiêu tốn ít bộ nhớ hơn** chỉ từ bảng này. Kết quả thực tế còn phụ thuộc dạng chương trình, cách mã hóa lệnh, tổ chức bộ nhớ, bộ dịch/thông dịch và mức độ tối ưu.

## 5. Vì sao hai mô hình dẫn đến thiết kế bộ thực thi khác nhau?

### 5.1. Vòng lặp thực thi một lệnh

Một **bộ thông dịch máy ngăn xếp** có thể triển khai khái niệm SUB như sau:

~~~text
khi gặp lệnh SUB:
    right = operand_stack.pop()
    left  = operand_stack.pop()
    operand_stack.push(left - right)
    chuyển_đến_lệnh_tiếp_theo()
~~~

Với **bộ thông dịch máy thanh ghi**, lệnh mang chỉ số của các vị trí lưu giá trị:

~~~text
khi gặp lệnh SUB dest, src1, src2:
    registers[dest] = registers[src1] - registers[src2]
    chuyển_đến_lệnh_tiếp_theo()
~~~

Đây chỉ là **mã giả minh họa ngữ nghĩa**, không hàm ý bộ thực thi thực sự phải dùng các hàm pop() hoặc mảng registers[]. Trong triển khai tối ưu, nhiều thao tác có thể được gộp, thay thế, chuyển thành mã máy hoặc thực hiện trực tiếp trong CPU.

### 5.2. Giải mã lệnh, truy cập toán hạng và dispatch

Trong bộ thông dịch, mỗi lệnh thường cần được **đọc và giải mã**, sau đó bộ thực thi **chọn hành động tương ứng** (*dispatch*). Nếu biểu diễn stack dùng nhiều lệnh thao tác stack hơn, có thể tăng số lần dispatch. Nếu biểu diễn thanh ghi mã hóa nhiều chỉ số toán hạng, mỗi lệnh có thể cần thêm byte hoặc bước giải mã.

Đây là **đánh đổi có điều kiện**:

- Mã ngắn hơn có thể giúp mật độ lưu trữ và hiệu quả cache chỉ thị, nhưng không bảo đảm số lần thực thi lệnh ít hơn.
- Tham chiếu trực tiếp đến thanh ghi có thể giúp tránh thao tác sắp xếp stack ở một số chương trình, nhưng yêu cầu mã hóa tên/chỉ số và quản lý giá trị tạm.
- Một bytecode stack có thể được biên dịch thành mã máy dùng thanh ghi; một bytecode thanh ghi có thể được thông dịch bằng các cấu trúc dữ liệu trong RAM.
- Khả năng đo hiệu năng còn phụ thuộc cache, nhánh, dự đoán nhánh, triển khai bộ thông dịch, biên dịch trước hoặc đúng lúc chạy và đặc điểm tải.

Vì vậy, khi so sánh hiệu năng, cần **đo toàn bộ đường thực thi với cùng công việc**: kích thước chương trình, thời gian khởi động, thời gian chạy, bộ nhớ đỉnh, thông lượng hoặc độ trễ tùy mục tiêu.

### 5.3. Tính thuận tiện cho kiểm tra và tối ưu hóa

Máy ngăn xếp cho phép mô tả **tác động của mỗi lệnh lên độ sâu stack**. Một bộ xác minh có thể theo dõi trạng thái qua các nhánh để tìm lệnh tiêu thụ quá nhiều giá trị hoặc ghép nhánh có trạng thái không tương thích.

Máy thanh ghi giúp nhìn rõ các quan hệ **định nghĩa – sử dụng giá trị** (*def-use*). Công cụ tối ưu có thể phân tích thanh ghi nào còn sống, lệnh nào tạo giá trị không còn cần và nơi có thể tái sử dụng thanh ghi.

**Cả hai đều có thể được phân tích và tối ưu.** Trình biên dịch thường chuyển mã qua các dạng biểu diễn trung gian khác nhau, do đó hình thức tập lệnh ở đầu vào không bắt buộc quyết định hình thức mã máy sau cùng.

## 6. Điều khiển luồng, lời gọi và trạng thái chương trình

### 6.1. Rẽ nhánh

Xét quy tắc: nếu nhiệt độ vượt ngưỡng thì bật quạt.

Một mã stack giả định có thể thực hiện:

~~~text
LOAD temperature
LOAD limit
GT
JUMP_IF_FALSE end_if
TURN_FAN_ON
end_if:
~~~

Trong ví dụ này, GT lấy hai giá trị và đẩy một giá trị điều kiện; JUMP_IF_FALSE lấy điều kiện trên đỉnh stack để quyết định có nhảy hay không.

Máy thanh ghi có thể thể hiện điều kiện bằng một thanh ghi đích:

~~~text
LOAD R1, temperature
LOAD R2, limit
GT R3, R1, R2
JUMP_IF_FALSE R3, end_if
TURN_FAN_ON
end_if:
~~~

Hai đoạn mã có cùng mục đích. Các hệ thống thực tế còn có thể cung cấp lệnh **so sánh và rẽ nhánh kết hợp**, cờ điều kiện hoặc lệnh nhảy tiêu thụ toán hạng theo kiểu khác. Ví dụ trên chỉ minh họa cách chọn toán hạng.

Ở mô hình stack, bộ xác minh hoặc trình tạo mã cần quan tâm stack ở nhãn end_if có trạng thái hợp lệ khi đến từ bất kỳ nhánh nào. Với mô hình thanh ghi, cần quan tâm thanh ghi nào được khởi tạo và còn giá trị đúng trên từng đường đi.

### 6.2. Gọi hàm không biến stack machine thành call stack

Khi một chương trình gọi hàm, hệ thống cần lưu **điểm quay lại** và có thể cần tham số, biến cục bộ, thông tin xử lý lỗi. Cơ chế này thường liên quan đến **khung lời gọi** (*call frame*) và **call stack**.

Trong một stack VM, mỗi khung lời gọi có thể chứa operand stack riêng; trong một register VM, khung lời gọi có thể chứa tập thanh ghi ảo riêng. Cả hai đều có thể dùng call stack để theo dõi những lời gọi lồng nhau. Cách tổ chức lời gọi **là một chiều thiết kế khác** với việc dùng operand stack hay thanh ghi cho phép toán.

### 6.3. Trạng thái được lưu và khôi phục

Khi trình thực thi tạm dừng, chuyển tác vụ hoặc xử lý lỗi, trạng thái liên quan có thể bao gồm:

- Vị trí lệnh đang thực hiện hoặc sẽ thực hiện tiếp theo.
- Operand stack hoặc những thanh ghi đang giữ giá trị cần thiết.
- Thông tin khung gọi hàm, vùng nhớ và những tài nguyên đang sử dụng.
- Trạng thái xử lý ngoại lệ, đồng bộ hoặc các dữ liệu runtime khác nếu có.

Mức độ và cách lưu trạng thái phụ thuộc bộ thực thi. Không phải mỗi lệnh đều buộc phải sao lưu toàn bộ những thành phần trên; nhiều giá trị chỉ thay đổi hoặc được lưu khi thực sự cần.

## 7. Ví dụ về các mô hình xuất hiện ở đâu?

**Trong máy ảo và bytecode:** một tập lệnh trung gian có thể được thiết kế theo mô hình stack để các phép toán dùng toán hạng ngầm, hoặc theo mô hình register để từng lệnh ghi rõ các vị trí nguồn/đích. Chẳng hạn, bytecode của JVM và ngữ nghĩa lệnh của WebAssembly được mô tả theo *operand stack*; định dạng bytecode Dalvik là ví dụ về cách tổ chức dựa trên *virtual registers*. Đây là ví dụ về **thiết kế bộ thực thi và tập lệnh**, không có nghĩa các chương trình viết bằng một ngôn ngữ nhất định chỉ có thể sử dụng đúng một mô hình.

**Trong kiến trúc phần cứng:** nhiều CPU phổ biến có các thanh ghi kiến trúc và những lệnh sử dụng chúng. Tuy nhiên, một kiến trúc dựa vào thanh ghi vẫn có thể hỗ trợ lệnh dùng bộ nhớ hoặc ngăn xếp; một CPU cũng có stack phục vụ lời gọi mà không vì thế trở thành *stack machine* theo nghĩa tập lệnh số học chủ yếu lấy toán hạng từ operand stack.

**Trong trình biên dịch:** đầu vào có thể là biểu thức hoặc cây cú pháp; công cụ có thể sinh bytecode stack, một dạng biểu diễn trung gian với giá trị tạm, hoặc mã máy sử dụng thanh ghi. Một trình biên dịch tối ưu không bị ràng buộc phải giữ nguyên cấu trúc toán hạng của biểu diễn ban đầu.

**Trong chương trình chạy trên hệ điều hành hay trực tiếp phần cứng:** cả hai môi trường đều có thể sử dụng mô hình thực thi phù hợp. Chương trình chạy trực tiếp phần cứng có thể dùng CPU thiên về thanh ghi; chương trình chạy trên hệ điều hành có thể được thực thi bởi máy ảo dạng stack. Các trục phân loại **stack/register** và **bare-metal/OS-hosted** không phải cùng một câu hỏi.

## 8. Chọn mô hình và đánh giá thiết kế

Nếu đang thiết kế một bộ thực thi, câu hỏi nên bắt đầu từ nhu cầu thực tế:

| Yêu cầu | Điều cần cân nhắc |
|---|---|
| Mã lệnh trung gian cần gọn, dễ sinh từ biểu thức? | Mô hình stack thường tự nhiên cho đánh giá biểu thức; cần tính thêm thao tác sắp xếp stack. |
| Cần mô tả phụ thuộc dữ liệu rõ ràng? | Mô hình thanh ghi thể hiện rõ nguồn và đích của mỗi lệnh; cần quản lý thanh ghi sống và ghi đè. |
| Muốn xác minh mã lệnh trước khi chạy? | Cả hai làm được; stack cần kiểm tra độ sâu/kiểu qua luồng điều khiển, register cần kiểm tra tính hợp lệ/khởi tạo/tham chiếu giá trị. |
| Muốn thông dịch với chi phí thấp? | Phải đo chi phí dispatch, giải mã, đọc/ghi trạng thái và số lệnh với chương trình mục tiêu. |
| Muốn chuyển sang mã máy có tối ưu? | Khả năng phân tích dữ liệu, cấu trúc điều khiển và chất lượng pipeline biên dịch thường quan trọng hơn nhãn mô hình. |
| Có hạn mức bộ nhớ và tài nguyên chặt chẽ? | Cân đối dung lượng bytecode, cấu trúc trạng thái runtime, độ sâu stack tối đa, số thanh ghi ảo và tài nguyên thực tế. |

Đối với người học hoặc người gỡ lỗi, thay vì hỏi “mô hình nào tốt hơn?”, hãy hỏi:

1. **Lệnh này lấy toán hạng từ đâu?** Đỉnh stack hay thanh ghi có tên?
2. **Sau lệnh, trạng thái nào thay đổi?** Độ sâu stack, nội dung thanh ghi, bộ nhớ hay PC?
3. **Giá trị còn được sử dụng ở đâu?** Có cần sao chép, giữ lại hay tải lại?
4. **Có rẽ nhánh hoặc gọi hàm không?** Trạng thái phải hợp lệ trên mọi đường đi.
5. **Lệnh ở mức nào?** Mã giả, bytecode, biểu diễn trung gian hay lệnh CPU thật?

Năm câu hỏi này giúp đọc vết chạy mà không phụ thuộc một ngôn ngữ hoặc sản phẩm runtime cụ thể.

## 9. Bài luyện tập theo vết thực thi

### Bài 1 — Dự đoán ngăn xếp

Giả sử ban đầu stack rỗng. Thực hiện:

~~~text
PUSH 7
PUSH 2
SUB
PUSH 3
MUL
~~~

**Đáp án:** [7] → [7,2] → [5] → [5,3] → [15]. Giá trị đỉnh cuối cùng là **15**, không phải -15, vì SUB lấy right = 2 rồi left = 7.

### Bài 2 — Dự đoán thanh ghi

Ban đầu R1 = 7, R2 = 2; sau đó chạy:

~~~text
SUB R3, R1, R2
ADD R1, R3, R3
MUL R4, R1, R3
~~~

**Đáp án:** R3 = 5, R1 = 10, R4 = 50. Lệnh thứ hai ghi đè R1. Nếu lệnh sau vẫn cần giá trị ban đầu của R1 = 7 thì chương trình sẽ sai; đây là lý do cần phân tích thời gian sống giá trị.

### Bài 3 — Nhận diện lệnh lỗi

Một stack machine yêu cầu ADD phải có hai giá trị, nhưng chương trình chạy PUSH 10; ADD.

**Đáp án:** Phát sinh **stack underflow** nếu cho thực thi ADD khi chỉ có một toán hạng. Một bộ xác minh có thể chặn mã lệnh trước khi chạy nếu chứng minh được tình trạng này.

### Bài 4 — Phân biệt các tầng

Một ứng dụng chạy trên hệ điều hành, bên trong bộ thực thi bytecode dùng operand stack; bộ thực thi tối ưu bằng cách giữ giá trị đỉnh stack trong thanh ghi CPU.

**Đáp án:** Chương trình vẫn có **ngữ nghĩa stack machine ở mức bytecode**. Việc sử dụng thanh ghi CPU chỉ là lựa chọn triển khai, còn hệ điều hành là lớp quản lý tài nguyên khác.

### Bài 5 — Giải thích hiệu năng

Hai bộ thực thi dùng stack VM và register VM có cùng kết quả; một bên có bytecode ít byte hơn, bên kia thực hiện ít bước giải mã hơn. Có thể kết luận bên nào nhanh hơn không?

**Đáp án:** **Chưa thể.** Cần đo trên công việc và môi trường tương đương, gồm giải mã, dispatch, truy cập dữ liệu, cache, tối ưu mã và chi phí hệ thống khác.

## 10. Tóm lược khái niệm

**Máy ngăn xếp** biểu diễn tính toán bằng cách đặt giá trị trên một *operand stack*, rồi để phép toán lấy toán hạng ngầm ở đỉnh stack và đẩy kết quả trở lại. **Máy thanh ghi** biểu diễn tính toán bằng cách chỉ rõ những vị trí lưu giá trị nguồn và đích trong các lệnh. Cùng một phép tính và cùng một hành vi chương trình có thể được triển khai bằng một trong hai mô hình.

Ranh giới cần giữ rõ là: **mô hình máy trừu tượng**, **cách mã hóa và thực thi bytecode**, **thanh ghi/stack của phần cứng**, và **dịch vụ runtime của môi trường** là những khía cạnh liên quan nhưng không đồng nhất. Nhờ phân biệt chúng, ta có thể đọc, phân tích và so sánh các bộ thực thi của phần mềm nói chung mà không gắn khái niệm runtime với một ngôn ngữ lập trình cụ thể.
