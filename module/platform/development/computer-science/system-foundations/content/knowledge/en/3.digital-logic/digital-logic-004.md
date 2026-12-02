# Latch, flip-flop, thanh ghi và cách lưu một bit

Một mạch số không chỉ tính toán kết quả từ đầu vào hiện tại. Nhiều mạch còn phải ghi nhớ một giá trị để sử dụng ở thời điểm sau. Ví dụ, bộ đếm cần nhớ số lần đã đếm, CPU cần giữ toán hạng và địa chỉ lệnh, còn bộ điều khiển cần nhớ đang ở bước nào của quy trình. Khả năng ghi nhớ đó bắt đầu từ một phần tử rất nhỏ: mạch lưu được **một bit**.

Hai nhóm phần tử lưu trữ cơ bản là **latch** và **flip-flop**. Cả hai đều có thể giữ trạng thái nhị phân, nhưng khác nhau ở thời điểm cho phép dữ liệu đi vào. Latch nhạy theo mức tín hiệu điều khiển; flip-flop thường lấy mẫu dữ liệu tại một cạnh clock. Ghép nhiều phần tử một bit lại với nhau sẽ tạo thành **thanh ghi** (*register*) để lưu một từ nhị phân.

Bài học này đi từ nguyên lý lưu một bit, các loại latch và flip-flop, bảng hoạt động, yêu cầu thời gian đến cách xây dựng thanh ghi và ứng dụng trong CPU.

## 1. Lưu một bit nghĩa là gì?

Một bit chỉ có hai giá trị logic: 0 hoặc 1. Để lưu bit, mạch phải duy trì được một trong hai trạng thái ngay cả khi tín hiệu đầu vào thay đổi hoặc không còn tác động.

Một mạch tổ hợp như AND hay XOR không tự ghi nhớ đầu vào cũ. Khi đầu vào thay đổi, đầu ra thay đổi theo hàm logic của đầu vào hiện tại. Muốn lưu trạng thái, mạch cần một cơ chế hồi tiếp và một phần tử có hai trạng thái ổn định.

### Mạch hai trạng thái ổn định

Một cách hình dung là nối chéo hai cổng đảo để đầu ra của mỗi cổng tác động ngược lại đầu vào của cổng kia. Cấu trúc hồi tiếp dương này có thể duy trì một trong hai trạng thái:

- Q = 1 và Q̅ = 0.
- Q = 0 và Q̅ = 1.

Khi mạch đã ổn định, Q và Q̅ là hai giá trị bù nhau. Tác động điều khiển thích hợp có thể chuyển mạch từ trạng thái này sang trạng thái kia. Sau khi tác động kết thúc, hồi tiếp giữ trạng thái mới.

Đây là nguyên lý nền tảng của các mạch chốt hai trạng thái (*bistable circuits*). Latch và flip-flop là những phần tử lưu trữ được xây dựng từ các cấu trúc như vậy cùng với logic điều khiển.

### Vì sao mạch cần hồi tiếp?

Nếu không có hồi tiếp lưu trạng thái, đầu ra chỉ phản ánh đầu vào hiện tại. Hồi tiếp cho phép kết quả trước đó tiếp tục ảnh hưởng đến đầu ra sau khi đầu vào điều khiển đã thay đổi. Chính đặc điểm này tạo ra bộ nhớ.

Trong mạch tích hợp, các phần tử lưu trữ được tạo từ transistor. Ví dụ, một ô SRAM 6 transistor dùng hai inverter mắc hồi tiếp chéo cùng các transistor truy cập để lưu một bit khi còn được cấp nguồn. Đây là một ứng dụng của nguyên lý hai trạng thái ổn định, dù cấu trúc ô SRAM và latch logic không hoàn toàn giống nhau.

## 2. SR latch: phần tử lưu trữ cơ bản

**SR latch** có hai đầu vào điều khiển:

- **S (Set):** yêu cầu đặt trạng thái Q thành 1.
- **R (Reset):** yêu cầu đặt trạng thái Q thành 0.

Đầu ra thường gồm Q và Q̅. Một SR latch có thể được tạo bằng hai cổng NOR mắc hồi tiếp chéo hoặc hai cổng NAND với đầu vào điều khiển tích cực mức thấp.

### 2.1. SR latch dùng cổng NOR

Với cấu trúc NOR, S và R tích cực mức cao. Bảng hoạt động:

| S | R | Q kế tiếp | Ý nghĩa |
|---:|---:|---|---|
| 0 | 0 | Giữ Q trước đó | Hold |
| 1 | 0 | 1 | Set |
| 0 | 1 | 0 | Reset |
| 1 | 1 | Không hợp lệ | Cả hai đầu ra bị ép về 0 trong lúc tác động |

Khi S = 0 và R = 0, hai cổng NOR duy trì trạng thái qua hồi tiếp. Khi S = 1, latch được đặt; khi R = 1, latch được xóa.

Trường hợp S = R = 1 không hợp lệ vì Q và Q̅ cùng bị ép xuống 0, không còn là hai giá trị bù nhau. Khi cả hai đầu vào trở lại 0, trạng thái cuối có thể phụ thuộc vào độ trễ thực tế của hai cổng. Vì vậy, thiết kế không được chủ động sử dụng tổ hợp đầu vào này.

### 2.2. SR latch dùng cổng NAND

Một SR latch khác dùng hai cổng NAND. Trong cấu trúc này, đầu vào thường được ký hiệu S̅ và R̅ để nhấn mạnh chúng **tích cực mức thấp**:

| S̅ | R̅ | Q kế tiếp | Ý nghĩa |
|---:|---:|---|---|
| 0 | 0 | Không hợp lệ | Cả hai đầu ra bị ép lên 1 trong lúc tác động |
| 0 | 1 | 1 | Set |
| 1 | 0 | 0 | Reset |
| 1 | 1 | Giữ Q trước đó | Hold |

Hai phiên bản NOR và NAND có bảng đầu vào khác nhau vì mức kích hoạt khác nhau. Khi đọc sơ đồ hoặc datasheet, cần kiểm tra đầu vào tích cực mức cao hay thấp; không nên chỉ nhìn tên S và R rồi giả định cùng một quy ước.

### 2.3. Ưu điểm và giới hạn của SR latch

SR latch có cấu trúc đơn giản và minh họa rõ cách một mạch hồi tiếp lưu trạng thái. Tuy nhiên:

- Hai đầu vào có thể tạo ra tổ hợp không hợp lệ.
- Không có tín hiệu clock để phối hợp thời điểm cập nhật với các phần tử khác.
- Nếu đầu vào thay đổi không đúng trình tự, trạng thái sau cùng có thể khó dự đoán.

Vì vậy, các thiết kế số đồng bộ thường dùng latch có điều khiển hoặc flip-flop để quản lý thời điểm dữ liệu được chấp nhận.

## 3. D latch: lưu dữ liệu theo mức Enable

**D latch** có đầu vào dữ liệu D và tín hiệu cho phép E (Enable). Nó loại bỏ tổ hợp Set/Reset không hợp lệ của SR latch bằng cách dùng một đầu vào dữ liệu duy nhất cùng logic điều khiển.

Với D latch tích cực mức cao:

- Khi E = 1, latch **mở** (*transparent*): Q theo D sau độ trễ lan truyền.
- Khi E = 0, latch **đóng**: Q giữ giá trị đã có ngay trước khi latch đóng.

Bảng hoạt động:

| E | D | Q kế tiếp | Ý nghĩa |
|---:|---:|---|---|
| 0 | X | Giữ Q trước đó | Đóng, không nhận dữ liệu |
| 1 | 0 | 0 | Theo dữ liệu |
| 1 | 1 | 1 | Theo dữ liệu |

Ký hiệu X nghĩa là giá trị D không ảnh hưởng đến Q trong hàng đó.

### Minh họa theo thời gian

    Enable:  ____/‾‾‾‾‾‾‾\________
    D:       __0___1___0___1______
    Q:       __0___1___0___1______
                      giữ giá trị cuối

Khi Enable ở mức 1, mọi thay đổi hợp lệ của D có thể truyền ra Q. Khi Enable chuyển về 0, Q giữ giá trị cuối cùng. Do đó, latch nhạy theo **mức** Enable, không chỉ tại cạnh chuyển mức.

### D latch được dùng khi nào?

D latch phù hợp với các mạch cần lưu dữ liệu trong một khoảng điều khiển. Một số thiết kế dùng latch hai pha hoặc latch có xung điều khiển để tổ chức datapath. Tuy nhiên, phải phân tích cẩn thận thời gian mở, đóng và khả năng dữ liệu truyền qua nhiều tầng latch.

Nếu một thiết kế vô tình để Enable luôn ở mức kích hoạt, latch không còn giữ dữ liệu theo mong muốn mà Q tiếp tục theo D. Đây là lỗi thường gặp khi tín hiệu điều khiển hoặc logic tạo Enable bị cấu hình sai.

## 4. Flip-flop: lấy mẫu tại cạnh clock

**Flip-flop** là phần tử lưu trạng thái thường cập nhật đầu ra tại một cạnh xác định của tín hiệu clock. Với D flip-flop kích hoạt cạnh lên:

- Tại cạnh lên của clock, phần tử lấy mẫu D.
- Sau độ trễ clock-to-Q, đầu ra Q chuyển sang giá trị đã lấy mẫu.
- Giữa hai cạnh lên, Q giữ nguyên, trừ khi có tín hiệu điều khiển bất đồng bộ tác động.

Mô hình hoạt động:

    Tại cạnh clock kích hoạt: Q mới = D được lấy mẫu
    Giữa các cạnh clock:      Q giữ giá trị trước đó

### 4.1. D flip-flop

D flip-flop là loại phổ biến vì hành vi đơn giản: giá trị D tại cạnh clock kích hoạt trở thành trạng thái Q tiếp theo.

| D tại cạnh clock | Q sau cạnh clock |
|---:|---:|
| 0 | 0 |
| 1 | 1 |

Khác với D latch, D flip-flop không cho D truyền liên tục đến Q trong toàn bộ khoảng clock ở một mức. Nó chỉ lấy mẫu tại cạnh được quy định.

### 4.2. Cạnh lên và cạnh xuống

Flip-flop có thể được kích hoạt bởi:

- **Cạnh lên (positive/rising edge):** clock chuyển từ 0 lên 1.
- **Cạnh xuống (negative/falling edge):** clock chuyển từ 1 xuống 0.

Ký hiệu cạnh kích hoạt thường được thể hiện bằng dấu tam giác ở chân clock của ký hiệu flip-flop; một vòng tròn nhỏ có thể biểu thị cực tính đảo hoặc kích hoạt cạnh xuống tùy ký hiệu chuẩn được dùng.

### 4.3. Tạo flip-flop từ latch

Một cách triển khai khái niệm là ghép hai latch nhạy theo hai pha clock ngược nhau, gọi là cấu trúc **master-slave**. Master nhận dữ liệu trong một pha, slave nhận trạng thái từ master ở pha còn lại. Nhờ vậy, đầu ra chỉ thay đổi tại một cạnh clock theo thiết kế.

Đây là mô hình giải thích nguyên lý. Flip-flop trong mạch tích hợp thực tế có thể dùng nhiều cấu trúc transistor khác nhau, không nhất thiết được triển khai đúng bằng hai khối latch rời như sơ đồ khái niệm.

## 5. Các loại flip-flop thường gặp

Ngoài D flip-flop, giáo trình logic số thường giới thiệu SR, JK và T flip-flop. Chúng khác nhau ở cách đầu vào điều khiển trạng thái kế tiếp.

### 5.1. SR flip-flop

SR flip-flop lấy mẫu đầu vào S và R tại cạnh clock kích hoạt. Với quy ước S và R tích cực mức cao:

| S | R | Q kế tiếp | Ý nghĩa |
|---:|---:|---|---|
| 0 | 0 | Q | Giữ |
| 0 | 1 | 0 | Reset |
| 1 | 0 | 1 | Set |
| 1 | 1 | Không hợp lệ | Trạng thái cấm theo loại SR cơ bản |

Tổ hợp S = R = 1 vẫn là trạng thái không hợp lệ của SR flip-flop cơ bản.

### 5.2. JK flip-flop

JK flip-flop cải thiện SR flip-flop bằng cách quy định trường hợp cả hai đầu vào đều bằng 1 là đảo trạng thái:

| J | K | Q kế tiếp | Ý nghĩa |
|---:|---:|---|---|
| 0 | 0 | Q | Giữ |
| 0 | 1 | 0 | Reset |
| 1 | 0 | 1 | Set |
| 1 | 1 | Q̅ | Toggle |

Khi J = K = 1, mỗi cạnh clock kích hoạt làm Q đảo từ 0 sang 1 hoặc từ 1 sang 0. JK flip-flop có thể dùng trong thiết kế bộ đếm và các mạch điều khiển.

### 5.3. T flip-flop

T flip-flop có một đầu vào T:

| T | Q kế tiếp | Ý nghĩa |
|---:|---|---|
| 0 | Q | Giữ |
| 1 | Q̅ | Đảo trạng thái |

T flip-flop thường được dùng để xây dựng bộ đếm. Nếu T luôn bằng 1, Q đổi trạng thái sau mỗi cạnh clock kích hoạt.

### 5.4. Phương trình đặc trưng

Các phương trình sau mô tả trạng thái kế tiếp của những flip-flop cơ bản:

| Loại | Phương trình đặc trưng |
|---|---|
| D | Q(next) = D |
| T | Q(next) = Q XOR T |
| JK | Q(next) = (J AND NOT Q) OR (NOT K AND Q) |
| SR | Q(next) = S OR ((NOT R) AND Q), với S = R = 1 bị cấm |

Phương trình SR chỉ áp dụng cho các tổ hợp hợp lệ theo quy ước S/R tích cực mức cao. Các biến thể tích cực mức thấp cần đổi phương trình hoặc bảng đầu vào tương ứng.

## 6. Latch và flip-flop khác nhau ở đâu?

| Tiêu chí | Latch | Flip-flop |
|---|---|---|
| Cách điều khiển | Nhạy theo mức Enable | Thường nhạy theo cạnh clock |
| Khi tín hiệu điều khiển đang kích hoạt | Dữ liệu có thể truyền qua latch | Đầu ra thường không theo D liên tục |
| Thời điểm cập nhật | Trong khoảng latch mở | Tại cạnh clock được chọn |
| Độ phức tạp thời gian | Phải quản lý cửa sổ trong suốt và thời gian đóng/mở | Phải đáp ứng setup/hold quanh cạnh clock |
| Ứng dụng | Mạch chốt dữ liệu, thiết kế latch-based và một số giao tiếp | Thanh ghi đồng bộ, bộ đếm, pipeline và bộ điều khiển |

Không nên nói latch không có clock trong mọi trường hợp. Latch có thể được điều khiển bằng một pha clock hoặc tín hiệu Enable sinh từ clock; điểm phân biệt là nó nhạy theo mức trong cửa sổ kích hoạt. Flip-flop thường được xem là phần tử nhạy cạnh.

## 7. Các yêu cầu thời gian của flip-flop

Flip-flop chỉ có thể lấy mẫu dữ liệu tin cậy nếu dữ liệu ổn định quanh cạnh clock. Hai yêu cầu cơ bản là **setup time** và **hold time**.

- **Setup time (t_setup):** khoảng thời gian tối thiểu dữ liệu D phải ổn định trước cạnh clock kích hoạt.
- **Hold time (t_hold):** khoảng thời gian tối thiểu dữ liệu D phải tiếp tục ổn định sau cạnh clock kích hoạt.
- **Clock-to-Q delay (t_cq):** khoảng thời gian từ cạnh clock đến khi Q phản ánh giá trị mới.

    Clock:  ______/‾‾‾‾‾‾‾
                  ↑ cạnh lấy mẫu
    D:      ======== ổn định ========
             <setup>  ^  <hold>
                      |
                 cạnh clock

Nếu D thay đổi quá gần cạnh lấy mẫu, flip-flop có thể không xác định ngay được trạng thái 0 hay 1. Nó có thể rơi vào **metastability**: đầu ra tạm thời nằm ngoài mức logic hợp lệ và cần thời gian để ổn định.

Metastability không thể bị loại bỏ hoàn toàn bằng cách tăng setup/hold trên giấy hoặc chỉ chọn một giá trị timeout. Trong thiết kế đồng bộ, cần phân tích đường truyền dữ liệu và clock. Khi đưa tín hiệu bất đồng bộ vào một miền clock, thường dùng mạch đồng bộ hóa, chẳng hạn hai D flip-flop nối tiếp, để giảm xác suất trạng thái metastable lan đến logic sử dụng.

### Đồng bộ tín hiệu bất đồng bộ

Một nút nhấn, tín hiệu từ thiết bị ngoài hoặc tín hiệu từ miền clock khác có thể thay đổi không theo cạnh clock của mạch nhận. Một bộ đồng bộ hai tầng thường có dạng:

    Tín hiệu ngoài
         |
         v
    [D flip-flop 1] ---> [D flip-flop 2] ---> Logic sử dụng
          ^                    ^
          |                    |
        Clock chung của miền nhận

Tầng đầu có thể gặp metastability khi lấy mẫu. Tầng thứ hai lấy mẫu muộn hơn, tạo thêm thời gian để đầu ra tầng đầu ổn định. Cách này giảm xác suất lỗi lan truyền xuống mức rất thấp trong điều kiện thiết kế phù hợp, nhưng không tạo ra bảo đảm xác suất bằng 0.

## 8. Reset và Enable

Nhiều latch và flip-flop có thêm đầu vào điều khiển để đưa trạng thái về giá trị xác định hoặc quyết định có nạp dữ liệu mới hay không.

### Reset đồng bộ

Reset đồng bộ chỉ được lấy mẫu tại cạnh clock kích hoạt. Khi reset đang được khẳng định tại cạnh đó, flip-flop chuyển về trạng thái reset. Nếu reset thay đổi giữa hai cạnh, trạng thái Q thường chưa thay đổi cho đến cạnh clock tiếp theo.

### Reset bất đồng bộ

Reset bất đồng bộ có thể tác động lên trạng thái mà không cần chờ cạnh clock. Cách này hữu ích khi cần đưa mạch về trạng thái an toàn ngay cả khi clock chưa chạy. Tuy nhiên, việc nhả reset cần được thiết kế cẩn thận để tránh vi phạm yêu cầu thời gian hoặc làm các flip-flop rời reset không đồng bộ với nhau.

### Enable

Enable cho phép thanh ghi hoặc flip-flop nhận dữ liệu mới khi được kích hoạt. Khi Enable không kích hoạt, phần tử giữ trạng thái cũ.

Với D flip-flop có enable đồng bộ:

| Enable | D | Q kế tiếp |
|---:|---:|---|
| 0 | X | Q |
| 1 | 0 | 0 |
| 1 | 1 | 1 |

Enable giúp tránh ghi lại dữ liệu khi không cần thiết và có thể hỗ trợ giảm hoạt động chuyển mạch trong mạch. Nó không giống reset: Enable quyết định có nạp dữ liệu mới hay giữ giá trị, còn reset đưa trạng thái về giá trị đã quy định.

## 9. Thanh ghi: ghép nhiều phần tử lưu một bit

**Thanh ghi** (*register*) là nhóm phần tử lưu trữ dùng để giữ một từ nhị phân. Một thanh ghi 8 bit có thể được tạo từ tám D flip-flop, một thanh ghi 32 bit từ 32 D flip-flop.

Các flip-flop trong một thanh ghi thường dùng chung clock và có thể có chung tín hiệu enable hoặc reset. Mỗi flip-flop lưu một bit riêng.

    D[7:0] ──> ┌────────────────────────────┐ ──> Q[7:0]
              │ 8 D flip-flop dùng chung   │
    Clock ───>│ clock và tín hiệu điều khiển│
    Reset ───>│                            │
              └────────────────────────────┘

Khi cạnh clock kích hoạt xuất hiện và Enable = 1, cả tám bit được lấy mẫu và lưu đồng thời. Khi Enable = 0, toàn bộ thanh ghi giữ từ dữ liệu cũ.

### 9.1. Thanh ghi song song

Thanh ghi song song nạp tất cả bit cùng lúc. Ví dụ, thanh ghi 4 bit có thể nạp 1011 tại một cạnh clock. Sau cạnh đó, đầu ra Q[3:0] giữ 1011 cho đến khi có lần nạp hoặc reset tiếp theo.

Thanh ghi song song thường dùng để giữ:

- Toán hạng của ALU.
- Kết quả trung gian.
- Địa chỉ bộ nhớ.
- Lệnh đang thực thi.
- Trạng thái điều khiển.

### 9.2. Thanh ghi dịch

**Thanh ghi dịch** (*shift register*) chuyển dữ liệu giữa các vị trí bit theo mỗi cạnh clock. Dữ liệu có thể dịch sang trái hoặc phải, đồng thời nhận bit mới ở một đầu.

Các kiểu giao tiếp thường gặp:

| Kiểu | Ý nghĩa |
|---|---|
| SISO | Serial-In, Serial-Out: nạp nối tiếp, xuất nối tiếp |
| SIPO | Serial-In, Parallel-Out: nạp nối tiếp, xuất song song |
| PISO | Parallel-In, Serial-Out: nạp song song, xuất nối tiếp |
| PIPO | Parallel-In, Parallel-Out: nạp và xuất song song |

Thanh ghi dịch có thể dùng để chuyển đổi nối tiếp/song song, tạo độ trễ theo chu kỳ hoặc dịch bit trong thuật toán. Cách dịch và vị trí bit mới phụ thuộc sơ đồ mạch và quy ước đánh số bit.

## 10. Thanh ghi trong CPU

CPU sử dụng nhiều thanh ghi để giữ dữ liệu và trạng thái cần thiết cho quá trình thực thi. Một số ví dụ:

- **General-purpose registers:** giữ toán hạng và kết quả trung gian.
- **Program Counter (PC):** giữ địa chỉ lệnh tiếp theo hoặc địa chỉ lệnh theo quy ước của kiến trúc.
- **Instruction Register:** trong một số mô hình CPU, giữ lệnh đang được giải mã hoặc thực thi.
- **Status/Flag Register:** lưu các cờ như zero, carry, sign hoặc trạng thái điều khiển.
- **Control registers:** lưu các thiết lập phục vụ quản lý CPU, bộ nhớ hoặc đặc quyền.

Trong một chu kỳ thực thi đơn giản:

1. CPU đọc giá trị từ các thanh ghi nguồn.
2. Mạch tổ hợp như ALU thực hiện phép tính.
3. Kết quả được đưa đến đầu vào thanh ghi đích.
4. Tại cạnh clock thích hợp, thanh ghi nhận giá trị mới.
5. Trạng thái mới được dùng trong chu kỳ tiếp theo.

Như vậy, latch và flip-flop là phần tử lưu bit ở mức mạch; thanh ghi là nhóm phần tử lưu bit; còn kiến trúc CPU quy định vai trò và cách chương trình sử dụng các thanh ghi.

## 11. Ví dụ HDL: mô tả D flip-flop và thanh ghi

Ngôn ngữ mô tả phần cứng như SystemVerilog cho phép mô tả hành vi phần tử lưu trữ. Ví dụ D flip-flop với reset đồng bộ tích cực mức thấp:

    module dff_sync_reset (
        input  logic clk,
        input  logic rst_n,
        input  logic d,
        output logic q
    );
        always_ff @(posedge clk) begin
            if (!rst_n)
                q <= 1'b0;
            else
                q <= d;
        end
    endmodule

Reset trong ví dụ chỉ được kiểm tra tại cạnh lên của clock nên đây là reset đồng bộ. Toán tử gán không chặn <= thường được dùng trong khối tuần tự của SystemVerilog để mô tả cập nhật trạng thái.

Ví dụ thanh ghi 8 bit có enable và reset đồng bộ:

    module register8 (
        input  logic       clk,
        input  logic       rst_n,
        input  logic       en,
        input  logic [7:0] d,
        output logic [7:0] q
    );
        always_ff @(posedge clk) begin
            if (!rst_n)
                q <= 8'b0;
            else if (en)
                q <= d;
        end
    endmodule

Khi reset được kích hoạt tại cạnh clock, thanh ghi về 0. Nếu reset không kích hoạt và en = 1, thanh ghi nạp d. Nếu en = 0, không có phép gán mới nên q giữ giá trị trước đó.

Reset bất đồng bộ sẽ cần đưa tín hiệu reset vào danh sách sự kiện, ví dụ always_ff @(posedge clk or negedge rst_n). Khi mô tả phần cứng thực, cần tuân theo quy tắc tổng hợp và thư viện cell của công nghệ mục tiêu.

## 12. Latch trong thiết kế và lỗi suy luận latch

Trong HDL, một khối logic được mô tả thiếu phép gán cho một số nhánh có thể khiến công cụ tổng hợp suy luận latch để giữ giá trị cũ. Ví dụ:

    always_comb begin
        if (enable)
            q = d;
    end

Khi enable = 0, q không được gán giá trị mới. Để giữ hành vi đã mô tả, công cụ có thể suy luận phần tử lưu trữ thay vì mạch tổ hợp thuần. Điều này thường là lỗi nếu người viết dự định tạo logic tổ hợp.

Với logic tổ hợp, cần gán đầu ra trong mọi nhánh, thường bằng cách đặt giá trị mặc định trước câu lệnh điều kiện. Với logic tuần tự, nên mô tả rõ latch hoặc flip-flop theo cấu trúc và quy ước của ngôn ngữ HDL.

Không phải mọi latch đều xấu. Latch có thể được dùng có chủ đích trong thiết kế latch-based, mạch tiết kiệm công suất hoặc giao tiếp theo mức. Điều cần tránh là latch được suy luận ngoài ý muốn và làm thay đổi thời điểm dữ liệu được cập nhật.

## 13. Những nhầm lẫn thường gặp

- **Latch và flip-flop đều lưu trạng thái nhưng không cập nhật giống nhau.** Latch nhạy theo mức Enable; flip-flop thường nhạy theo cạnh clock.
- **D latch không phải D flip-flop.** Khi Enable mở, D latch có thể cho dữ liệu truyền đến Q; D flip-flop chỉ lấy mẫu tại cạnh kích hoạt.
- **Q̅ không phải lúc nào cũng bảo đảm là NOT Q trong trạng thái bất hợp lệ.** Với SR latch khi cả hai đầu vào cùng được kích hoạt, quan hệ bù có thể bị phá vỡ.
- **SR latch NAND và SR latch NOR có cực tính đầu vào khác nhau.** Cần đọc ký hiệu gạch trên đầu vào hoặc bảng chân trị.
- **Clock không phải tín hiệu dữ liệu.** Clock quy định thời điểm cập nhật trạng thái; D là giá trị được lấy mẫu.
- **Metastability không thể bị loại bỏ tuyệt đối.** Mạch đồng bộ hóa chỉ giảm xác suất trạng thái không ổn định lan đến logic tiếp theo.
- **Enable khác reset.** Enable quyết định có nạp dữ liệu hay giữ giá trị; reset đưa phần tử về trạng thái xác định.
- **Thanh ghi không phải một ô nhớ duy nhất.** Nó thường là tập hợp nhiều phần tử lưu bit có điều khiển chung.
- **Không phải mọi latch đều là lỗi thiết kế.** Latch có thể được dùng có chủ đích, nhưng latch suy luận ngoài ý muốn cần được kiểm tra.

## 14. Tự kiểm tra

1. Vì sao mạch hồi tiếp chéo có thể duy trì một bit sau khi đầu vào điều khiển thay đổi?
2. SR latch dùng NOR có tổ hợp đầu vào nào không hợp lệ? Vì sao?
3. SR latch dùng NAND khác SR latch dùng NOR ở cực tính đầu vào như thế nào?
4. D latch hoạt động ra sao khi Enable = 1 và khi Enable = 0?
5. D flip-flop lấy mẫu dữ liệu tại thời điểm nào?
6. JK flip-flop xử lý trường hợp J = K = 1 như thế nào?
7. Setup time, hold time và clock-to-Q delay mô tả những khoảng thời gian nào?
8. Vì sao hai flip-flop nối tiếp thường được dùng để đồng bộ tín hiệu bất đồng bộ?
9. Một thanh ghi 32 bit cần tối thiểu bao nhiêu phần tử lưu một bit nếu được xây dựng từ D flip-flop?
10. Vì sao một khối always_comb thiếu phép gán ở một nhánh có thể làm công cụ tổng hợp suy luận latch?

Khi trả lời được các câu hỏi này, người học có thể giải thích nguyên lý lưu một bit, phân biệt latch với flip-flop, đọc bảng hoạt động của các phần tử lưu trữ, hiểu các ràng buộc thời gian và mô tả cách ghép nhiều bit thành thanh ghi dùng trong mạch số và CPU.
