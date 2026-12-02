# Xung đột cấu trúc, dữ liệu, điều khiển và cách xử lý

Pipeline cho phép bộ xử lý chồng lấp các giai đoạn thực hiện của nhiều lệnh để tăng thông lượng. Khi một lệnh cần tài nguyên mà lệnh khác đang dùng, cần kết quả từ lệnh chưa hoàn tất hoặc làm thay đổi luồng thực thi, pipeline có thể không tiếp tục theo nhịp dự kiến. Những tình huống đó được gọi là **hazard** (xung đột/rủi ro pipeline).

Bài học thuộc chương **Tổ chức bộ xử lý** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Hiểu hazard giúp kết nối tập lệnh, thanh ghi, bộ nhớ, CPU và trình biên dịch với hiệu năng chương trình thực tế. Đây cũng là nền tảng để giải thích vì sao CPU cần forwarding, stall, branch prediction, thực thi ngoài thứ tự và vì sao mã nguồn ít lệnh hơn chưa chắc chạy nhanh hơn.

Sau bài này, bạn có thể:

- Giải thích pipeline hazard và phân biệt hazard với phụ thuộc dữ liệu thông thường.
- Nhận diện **structural hazard**, **data hazard** và **control hazard**.
- Phân biệt phụ thuộc RAW, WAR và WAW; hiểu vì sao pipeline in-order cơ bản thường gặp RAW trực tiếp.
- Mô tả forwarding/bypassing, stall/bubble, scheduling và register renaming.
- Giải thích branch prediction, flush và chi phí dự đoán sai.
- Ước lượng ảnh hưởng của stall và branch misprediction lên CPI.
- Đọc một chuỗi lệnh và đề xuất cách giảm hazard mà vẫn giữ nguyên kết quả chương trình.

## 1. Pipeline và ý nghĩa của hazard

Một bộ xử lý không pipeline thường hoàn thành các bước của một lệnh rồi mới bắt đầu lệnh tiếp theo. Pipeline chia công việc thành nhiều giai đoạn để các lệnh khác nhau có thể cùng tồn tại ở các giai đoạn khác nhau.

Ví dụ pipeline 5 giai đoạn thường dùng để nhập môn:

| Giai đoạn | Tên | Công việc khái quát |
| --- | --- | --- |
| IF | Instruction Fetch | Lấy lệnh từ bộ nhớ lệnh/cache |
| ID | Instruction Decode / Register Read | Giải mã và đọc thanh ghi nguồn |
| EX | Execute | Tính toán ALU, địa chỉ hoặc điều kiện nhánh |
| MEM | Memory Access | Đọc/ghi dữ liệu bộ nhớ nếu cần |
| WB | Write Back | Ghi kết quả về thanh ghi |

Trong mô hình lý tưởng, mỗi chu kỳ pipeline đưa một lệnh mới vào và sau khi pipeline đầy, một lệnh có thể hoàn tất mỗi chu kỳ. Điều đó không có nghĩa một lệnh hoàn thành trong một chu kỳ: một lệnh vẫn đi qua nhiều giai đoạn, và độ trễ của nó có thể xấp xỉ năm chu kỳ trong mô hình này.

```text
Chu kỳ:   1    2    3    4    5    6    7
Lệnh 1:  IF   ID   EX   MEM  WB
Lệnh 2:       IF   ID   EX   MEM  WB
Lệnh 3:            IF   ID   EX   MEM  WB
Lệnh 4:                 IF   ID   EX   MEM  WB
```

Đây là lịch lý tưởng, giả định mỗi giai đoạn mất một chu kỳ, không có cache miss, hazard, ngắt hoặc tranh chấp tài nguyên. Trong CPU thực tế, độ sâu pipeline và số đơn vị thực thi khác nhau; một số giai đoạn có thể được chia nhỏ hoặc lặp nhiều chu kỳ.

**Hazard** xuất hiện khi lệnh không thể đi tiếp đúng nhịp vì:

1. Tài nguyên phần cứng cần dùng đang bận hoặc không đủ số cổng.
2. Toán hạng cần thiết chưa sẵn sàng do lệnh trước tạo ra.
3. Chưa biết lệnh tiếp theo cần lấy vì luồng điều khiển có thể rẽ nhánh.

CPU có thể chèn chu kỳ chờ (*stall*), tạo khoảng trống (*bubble*), chuyển tiếp kết quả (*forwarding*), dự đoán hướng đi hoặc thay đổi thứ tự thực thi. Các biện pháp này nhằm giữ đúng ngữ nghĩa chương trình đồng thời giảm thời gian chờ.

### 1.1. Latency, throughput và CPI

Ba đại lượng cần phân biệt:

- **Latency (độ trễ):** thời gian từ khi một lệnh bắt đầu đến khi lệnh hoàn tất.
- **Throughput (thông lượng):** số lệnh hoàn tất trong một đơn vị thời gian.
- **CPI (cycles per instruction):** số chu kỳ trung bình trên mỗi lệnh trong một đoạn thực thi.

Pipeline có thể tăng throughput mà không làm giảm tương ứng latency của từng lệnh. Nếu hazard chèn thêm chu kỳ chờ, CPI thực tế tăng.

Trong mô hình đơn giản:

```text
CPU time = Instruction count × CPI × Clock cycle time

Effective CPI = Ideal CPI + Stall cycles / Instruction count
```

Với pipeline scalar lý tưởng có thể đạt gần 1 lệnh/chu kỳ ở trạng thái ổn định, ideal CPI thường lấy bằng 1. CPU thực tế có thể có CPI trung bình thấp hơn hoặc cao hơn 1 tùy kiến trúc, số lệnh hoàn tất mỗi chu kỳ, cache, vector và cách định nghĩa instruction count. Công thức trên là mô hình phân tích, không phải định luật rằng mọi CPU có ideal CPI = 1.

## 2. Ba nhóm pipeline hazard

| Nhóm | Nguyên nhân | Câu hỏi nhận diện | Ví dụ |
| --- | --- | --- | --- |
| **Structural hazard** | Nhiều thao tác cần cùng tài nguyên phần cứng trong cùng thời điểm | Hai giai đoạn có đòi cùng một đơn vị/phân cổng không? | IF và MEM cùng cần một cổng RAM đơn |
| **Data hazard** | Lệnh cần giá trị do lệnh khác tạo ra hoặc ghi vào cùng trạng thái | Kết quả nguồn đã sẵn sàng khi lệnh tiêu thụ cần chưa? | Lệnh sau dùng thanh ghi vừa được lệnh trước cập nhật |
| **Control hazard** | Lệnh kế tiếp phụ thuộc vào kết quả nhánh/nhảy chưa được xác định | CPU đã biết địa chỉ lệnh tiếp theo chưa? | Branch có điều kiện chưa tính xong |

Các nhóm có thể cùng xuất hiện. Ví dụ, một load có thể bị chậm do cache miss (kéo dài thời gian tài nguyên bộ nhớ bận), làm tăng data hazard cho lệnh phụ thuộc phía sau. Một nhánh phụ thuộc kết quả load vừa hoàn tất có thể đồng thời gây data hazard và control hazard.

## 3. Structural hazard — xung đột cấu trúc

**Structural hazard** xảy ra khi hai hoặc nhiều thao tác trong pipeline cần cùng một tài nguyên phần cứng nhưng tài nguyên đó không thể phục vụ tất cả đồng thời.

### 3.1. Ví dụ: một bộ nhớ dùng chung cho lệnh và dữ liệu

Giả sử CPU dùng một bộ nhớ đơn cổng cho cả instruction fetch và data access. Trong cùng chu kỳ:

- Lệnh thứ ba đang ở IF và cần lấy instruction tiếp theo.
- Lệnh trước đó đang ở MEM và cần đọc dữ liệu từ cùng bộ nhớ.

Nếu bộ nhớ chỉ thực hiện được một yêu cầu mỗi chu kỳ, hai thao tác tranh chấp cùng một cổng. Pipeline phải trì hoãn một thao tác.

```text
  Chu kỳ:       1    2    3    4    5    6    7    8
  Lệnh load:   IF   ID   EX   MEM  WB
  Lệnh 2:           IF   ID   EX   MEM  WB
  Lệnh 3:                IF   ID   EX   MEM  WB
  Lệnh 4:                     IF   ID   EX   MEM  WB

Ở chu kỳ 4:
  Lệnh load cần truy cập bộ nhớ dữ liệu (MEM)
  Lệnh kế tiếp cần lấy instruction (IF)
  -> xung đột nếu chỉ có một cổng bộ nhớ dùng chung
```

Trong sơ đồ minh họa, lịch IF/ID/EX có thể cần dịch lại khi stall; mục đích là cho thấy hai yêu cầu trùng thời điểm, không phải một lịch pipeline chính xác cho mọi bộ xử lý.

### 3.2. Ví dụ khác về tài nguyên dùng chung

- Một đơn vị nhân/chia duy nhất có độ trễ nhiều chu kỳ; một lệnh nhân chưa hoàn tất trong khi lệnh khác cũng muốn dùng đơn vị đó.
- Một cổng đọc thanh ghi không đủ phục vụ số toán hạng nguồn mà lệnh cần trong cùng chu kỳ.
- Một cổng ghi thanh ghi không đủ để ghi hai kết quả cùng lúc trong CPU phát hành nhiều lệnh.
- Một đơn vị truy cập bộ nhớ hoặc một cổng cache bị nhiều yêu cầu cạnh tranh.

Structural hazard không nhất thiết là lỗi thiết kế. Nhà thiết kế có thể chấp nhận một số xung đột vì thêm phần cứng làm tăng diện tích, điện năng và độ phức tạp. Câu hỏi là mức tranh chấp có ảnh hưởng đáng kể tới workload hay không.

### 3.3. Cách xử lý structural hazard

**Nhân đôi hoặc tách tài nguyên.** Dùng instruction cache riêng và data cache riêng (kiến trúc Harvard hoặc Harvard sửa đổi ở mức cache) giúp IF và data access diễn ra đồng thời. CPU superscalar có thể có nhiều cổng đọc/ghi thanh ghi, nhiều đơn vị ALU hoặc nhiều execution port.

**Dùng tài nguyên đa cổng hoặc pipeline hóa.** Bộ nhớ đa cổng, register file nhiều cổng hoặc đơn vị thực thi có khả năng nhận lệnh mới trước khi lệnh cũ hoàn tất giúp tăng khả năng phục vụ đồng thời, nhưng làm thiết kế phức tạp hơn.

**Lập lịch hoặc chờ.** Compiler có thể sắp xếp lệnh độc lập để tránh dồn yêu cầu vào cùng thời điểm nếu ISA và quy tắc phụ thuộc cho phép. Nếu không thể tránh, CPU chèn stall hoặc đưa thao tác vào hàng đợi.

| Biện pháp | Lợi ích | Chi phí/giới hạn |
| --- | --- | --- |
| Tách I-cache và D-cache | Giảm tranh chấp fetch với load/store | Tốn diện tích, cần xử lý nhất quán khi có vùng nhớ dùng chung |
| Nhiều cổng tài nguyên | Phục vụ nhiều yêu cầu đồng thời | Tăng diện tích, dây dẫn, điện năng |
| Nhiều đơn vị thực thi | Tăng khả năng song song | Có thể làm tăng độ phức tạp lập lịch và chuyển tiếp |
| Stall / hàng đợi | Giữ đúng kết quả khi tài nguyên bận | Giảm throughput, tăng CPI |
| Compiler scheduling | Tránh một số tranh chấp trước khi chạy | Phụ thuộc workload và kiến trúc đích |

## 4. Data hazard — xung đột dữ liệu

Data hazard xuất hiện khi thứ tự thực thi chồng lấp khiến một lệnh đọc hoặc ghi trạng thái có quan hệ phụ thuộc với lệnh khác. Để phân tích, hãy xem lệnh nào tạo dữ liệu, lệnh nào tiêu thụ dữ liệu và khi nào giá trị được đọc/ghi.

### 4.1. RAW — Read After Write (phụ thuộc thật)

**RAW** xảy ra khi lệnh sau cần đọc một giá trị mà lệnh trước phải ghi trước đó:

```text
I1: ADD R1, R2, R3    ; R1 = R2 + R3
I2: SUB R4, R1, R5    ; R4 = R1 - R5
```

I2 phụ thuộc vào kết quả của I1. Nếu I2 đọc R1 trước khi I1 tạo ra giá trị mới, nó sẽ dùng dữ liệu cũ. Đây là **true data dependency** (phụ thuộc dữ liệu thực), không thể xóa bằng cách đổi tên thanh ghi vì lệnh sau thực sự cần kết quả của lệnh trước.

Trong pipeline 5 giai đoạn đơn giản, lệnh số học thường tạo kết quả ở cuối EX và ghi về register file ở WB. Nếu I2 đọc thanh ghi ở ID trước khi giá trị được ghi, có thể phải chờ. **Forwarding** cho phép lấy kết quả từ đường nội bộ của pipeline chuyển trực tiếp tới đầu vào EX của lệnh phụ thuộc mà không đợi ghi rồi đọc lại register file.

### 4.2. Forwarding / bypassing

Ví dụ:

```text
I1: ADD R1, R2, R3
I2: SUB R4, R1, R5
```

Thay vì chờ I1 ghi R1 ở WB, CPU có thể chuyển kết quả vừa tạo ở EX/MEM hoặc MEM/WB tới đầu vào ALU của I2 khi I2 tới EX.

```text
Đường dữ liệu thông thường:
  I1: ALU tạo kết quả -> pipeline register -> WB -> Register file
                                                   |
                                                   v
  I2: đọc R1 ---------------------------------> ALU

Đường forwarding:
  I1: ALU tạo kết quả --------------------------+
                                                v
  I2: đầu vào ALU <----------------------- Forward mux
```

Forwarding giảm hoặc loại bỏ một số RAW stall, nhưng không giải quyết mọi phụ thuộc. Kết quả phải sẵn sàng trước thời điểm lệnh tiêu thụ cần nó; loại kết quả và đường bypass phải được phần cứng hỗ trợ.

### 4.3. Load-use hazard

Một trường hợp đặc biệt là lệnh sau dùng ngay dữ liệu vừa tải từ bộ nhớ:

```text
I1: LW  R1, 0(R2)     ; R1 = MEM[R2 + 0]
I2: ADD R3, R1, R4   ; cần R1 ngay ở EX
```

Trong pipeline 5 giai đoạn kinh điển, địa chỉ load được tính ở EX, dữ liệu thường chỉ có sau MEM. I2 cần R1 ở EX ngay chu kỳ kế tiếp, trước khi dữ liệu load có sẵn trên đường forwarding thông thường. CPU thường phải chèn một bubble (một chu kỳ trong mô hình chuẩn), sau đó chuyển tiếp dữ liệu load tới I2.

```text
Chu kỳ:  1    2    3    4      5    6    7
LW:      IF   ID   EX   MEM    WB
ADD:          IF   ID   STALL  EX   MEM  WB
                         ^
                    một bubble
```

Đây là mô hình pipeline 5 giai đoạn với forwarding và load latency một chu kỳ. Cache miss, pipeline sâu hơn hoặc kiến trúc khác có thể cần số chu kỳ chờ khác.

### 4.4. WAR — Write After Read (phụ thuộc chống)

**WAR** xảy ra khi một lệnh sau ghi vào một vị trí trước khi lệnh trước kịp đọc giá trị cũ từ vị trí đó:

```text
I1: SUB R4, R1, R5    ; cần đọc giá trị cũ của R1
I2: ADD R1, R2, R3    ; ghi giá trị mới vào R1
```

Nếu I2 ghi R1 trước khi I1 đọc R1, kết quả của I1 bị sai. WAR là **anti-dependency**: quan hệ do hai lệnh dùng cùng tên thanh ghi, không phải do I2 cần kết quả I1.

Trong pipeline in-order đơn giản có giai đoạn đọc thanh ghi trước giai đoạn ghi, lệnh trước thường đọc xong trước khi lệnh sau ghi, nên WAR không thường tạo hazard. Nhưng trong CPU thực thi ngoài thứ tự, lệnh sau có thể hoàn tất ghi trước lệnh trước đọc nếu không có cơ chế kiểm soát.

### 4.5. WAW — Write After Write (phụ thuộc đầu ra)

**WAW** xảy ra khi hai lệnh ghi cùng một thanh ghi/đích; kết quả cuối cùng phải phản ánh thứ tự chương trình:

```text
I1: MUL R1, R2, R3    ; ghi R1, có thể mất nhiều chu kỳ
I2: ADD R1, R4, R5    ; ghi R1 sau I1 theo thứ tự chương trình
```

Nếu I2 hoàn tất và ghi trước, rồi I1 hoàn tất muộn hơn và ghi đè, kết quả cuối cùng sẽ sai. WAW là **output dependency**. Trong pipeline in-order đơn giản với thứ tự ghi được bảo đảm, WAW thường không xuất hiện; nó quan trọng hơn khi nhiều lệnh có độ trễ khác nhau hoàn tất ngoài thứ tự.

### 4.6. So sánh RAW, WAR và WAW

| Loại | Quan hệ | Ý nghĩa | Có thể loại bỏ bằng register renaming? |
| --- | --- | --- | --- |
| RAW | Lệnh sau đọc giá trị do lệnh trước ghi | Phụ thuộc dữ liệu thật | Không |
| WAR | Lệnh sau ghi vị trí mà lệnh trước cần đọc | Phụ thuộc tên/anti-dependency | Có |
| WAW | Hai lệnh ghi cùng vị trí | Phụ thuộc tên/output dependency | Có |

Tên gọi được xác định bằng thứ tự thao tác: Read After Write, Write After Read, Write After Write. Đừng chỉ nhìn hai lệnh có cùng thanh ghi là kết luận RAW; cần kiểm tra lệnh trước đọc/ghi gì và lệnh sau đọc/ghi gì.

### 4.7. Register renaming

CPU thực thi ngoài thứ tự có thể đổi tên thanh ghi kiến trúc thành các **physical register** riêng. Nhờ vậy, hai lệnh dùng cùng tên thanh ghi trong mã máy nhưng thuộc các phiên bản giá trị khác nhau có thể lưu vào vị trí vật lý khác nhau.

Ví dụ:

```text
I1: ADD R1, R2, R3    ; phiên bản R1 thứ nhất
I2: MUL R1, R4, R5    ; phiên bản R1 mới
I3: SUB R6, R1, R7    ; cần phiên bản R1 do I2 tạo ra
```

Một bộ đổi tên có thể ánh xạ:

```text
I1 ghi R1 -> P10
I2 ghi R1 -> P11
I3 đọc R1 -> P11
```

I1 và I2 không còn tranh nhau cùng một thanh ghi vật lý, nên WAR/WAW giả có thể được loại bỏ. I3 vẫn phải chờ kết quả P11 của I2; RAW thật còn nguyên. Register renaming cho phép nhiều lệnh độc lập thực thi song song và hỗ trợ precise state/retirement theo thứ tự trên các thiết kế phù hợp.

### 4.8. Memory dependence hazard

Phụ thuộc dữ liệu không chỉ xảy ra giữa thanh ghi. Hai lệnh load/store có thể truy cập cùng địa chỉ:

```text
I1: STORE [R2], R1    ; ghi dữ liệu vào địa chỉ trong R2
I2: LOAD  R3, [R4]    ; đọc dữ liệu tại địa chỉ trong R4
```

Nếu R2 và R4 bằng nhau, I2 phải thấy giá trị do I1 ghi theo đúng thứ tự bộ nhớ của chương trình. Nếu địa chỉ chưa được biết, CPU có thể phải chờ, dự đoán phụ thuộc hoặc thực thi load trước rồi phát hiện xung đột và phát lại (replay). Cơ chế cụ thể phụ thuộc vi kiến trúc và memory model.

Đây là lý do tối ưu load/store trong CPU hiện đại cần **memory disambiguation**: dự đoán liệu hai truy cập có trùng vùng nhớ hay không, đồng thời vẫn bảo đảm kết quả quan sát được đúng.

## 5. Cách xử lý data hazard

### 5.1. Stall và bubble

**Stall** làm một hoặc nhiều giai đoạn giữ nguyên trạng thái trong một hay nhiều chu kỳ để chờ dữ liệu hoặc tài nguyên. **Bubble** là một vị trí trống trong pipeline, tương đương không có lệnh hữu ích thực hiện ở giai đoạn đó trong chu kỳ ấy.

Stall là cách xử lý đơn giản và đúng đắn khi không thể có dữ liệu đúng hạn, nhưng làm giảm throughput. Một bubble có thể được tạo ra bằng cách không phát hành lệnh mới vào giai đoạn tiếp theo hoặc chèn một thao tác NOP nội bộ.

### 5.2. Forwarding

Forwarding chuyển kết quả từ nơi nó vừa được tạo hoặc đang lưu trong pipeline tới nơi tiêu thụ, bỏ qua bước ghi về register file rồi đọc lại. Đây là cách phổ biến để giảm RAW hazard.

CPU cần phát hiện phụ thuộc, chọn đúng nguồn bypass và ưu tiên kết quả mới nhất nếu nhiều lệnh cùng ghi một thanh ghi. Nếu không có đường chuyển tiếp phù hợp, phải stall.

### 5.3. Compiler scheduling

Compiler có thể sắp xếp lại các lệnh độc lập để lấp khoảng chờ. Ví dụ:

```text
Trước:
I1: LW  R1, 0(R2)
I2: ADD R3, R1, R4
I3: XOR R7, R8, R9

Sau khi lập lịch (nếu không có phụ thuộc với I3):
I1: LW  R1, 0(R2)
I3: XOR R7, R8, R9
I2: ADD R3, R1, R4
```

Lệnh XOR độc lập được đưa vào giữa load và lệnh dùng kết quả load, có thể lấp một chu kỳ chờ trong pipeline phù hợp. Compiler phải bảo toàn phụ thuộc dữ liệu, phụ thuộc bộ nhớ, ngoại lệ và ngữ nghĩa chương trình; không thể tùy ý đổi thứ tự mọi lệnh.

### 5.4. Tối ưu mã nguồn không đồng nghĩa giảm số dòng

Một thuật toán hoặc biểu thức có thể được viết ngắn nhưng tạo chuỗi phụ thuộc dài. Ngược lại, thêm thao tác độc lập có thể giúp CPU khai thác song song. Tuy nhiên, chỉ đo trên workload thực và compiler/CPU đích mới biết tối ưu có lợi hay không.

Các kỹ thuật như loop unrolling, software pipelining và bố trí dữ liệu có thể tăng số thao tác độc lập, giảm chi phí điều khiển hoặc cải thiện locality. Chúng cũng có thể làm mã lớn, tăng áp lực register, tăng cache miss hoặc khiến compiler phải spill dữ liệu ra stack.

## 6. Control hazard — xung đột điều khiển

Control hazard xuất hiện khi CPU chưa biết chắc địa chỉ lệnh tiếp theo do luồng thực thi có thể thay đổi bởi branch, jump, call, return hoặc exception.

### 6.1. Vì sao branch làm pipeline khó tiếp tục?

Ví dụ:

```text
I1: BEQ R1, R2, TARGET
I2: ADD R3, R4, R5
I3: SUB R6, R7, R8
TARGET:
I4: AND R9, R10, R11
```

Khi CPU fetch I1, nó có thể chưa biết điều kiện R1 = R2 có đúng không và địa chỉ TARGET là gì. Nếu cứ fetch tuần tự I2, I3 mà nhánh sau đó được lấy, những lệnh đã fetch có thể không thuộc đường thực thi đúng.

### 6.2. Stall hoặc flush

Một cách đơn giản là dừng fetch cho tới khi nhánh được giải quyết. Cách này tránh fetch sai nhưng làm pipeline trống và giảm throughput.

Một cách khác là tiếp tục fetch theo một hướng dự đoán. Nếu dự đoán đúng, pipeline tránh được phần lớn chi phí chờ. Nếu dự đoán sai, CPU phải **flush** các lệnh sai đường đã đưa vào pipeline và bắt đầu fetch từ địa chỉ đúng.

```text
Đường dự đoán:
  Fetch branch -> Fetch lệnh kế tiếp theo dự đoán
                       |
                       v
                Giải quyết điều kiện
                 /             \
            đúng dự đoán      sai dự đoán
                |                 |
          tiếp tục chạy       flush lệnh sai
                                  |
                                  v
                           fetch địa chỉ đúng
```

Flush không có nghĩa các lệnh sai đường đã commit kết quả kiến trúc. CPU phải ngăn các thay đổi trạng thái không hợp lệ trở thành kết quả chương trình. Các thiết kế hiện đại thường thực thi suy đoán (*speculative execution*) nhưng chỉ retirement/commit theo quy tắc bảo đảm trạng thái chính xác.

### 6.3. Các cách dự đoán nhánh

| Cách dự đoán | Ý tưởng | Đặc điểm |
| --- | --- | --- |
| Predict not taken | Mặc định tiếp tục lệnh tuần tự | Đơn giản; hiệu quả tùy cấu trúc nhánh |
| Static prediction | Dựa vào quy tắc cố định hoặc gợi ý compiler | Chi phí phần cứng thấp |
| Dynamic prediction | Học hành vi nhánh đã xảy ra | Thích ứng theo lịch sử chạy |
| Branch Target Buffer (BTB) | Lưu đích của nhánh đã gặp | Giúp lấy lệnh ở đích sớm |
| Return Address Stack | Dự đoán địa chỉ trả về của call/return | Hữu ích với lời gọi hàm lồng nhau |

Bộ dự đoán động có thể dùng lịch sử nhánh, bộ đếm bão hòa, bảng dự đoán và thông tin tương quan giữa các nhánh. Thiết kế cụ thể khác nhau theo CPU. Dự đoán hướng (taken/not taken) và dự đoán đích là hai vấn đề liên quan nhưng không giống nhau.

### 6.4. Chi phí misprediction và ví dụ CPI

Một nhánh dự đoán sai làm mất các chu kỳ đã dùng để fetch/decode/thực thi suy đoán và nạp lại pipeline từ địa chỉ đúng. Penalty phụ thuộc độ sâu pipeline, thời điểm giải quyết nhánh, cache và thiết kế CPU.

Một ước lượng đơn giản:

```text
Branch penalty CPI
= Branch frequency × Misprediction rate × Misprediction penalty
```

Giả sử:

- 20% số lệnh là branch.
- Bộ dự đoán sai 5% số branch.
- Mỗi lần dự đoán sai mất 3 chu kỳ.

Khi đó:

```text
Extra CPI = 0,20 × 0,05 × 3 = 0,03
Nếu base CPI = 1, tổng CPI xấp xỉ 1,03
```

Đây là ước lượng cho penalty trung bình, giả định các yếu tố khác không đổi và branch penalty được tính độc lập. Cache miss, phụ thuộc dữ liệu hoặc nhiều nhánh liên tiếp có thể làm kết quả thực tế khác đi.

### 6.5. Delayed branch trong một số ISA cũ

Một số ISA đời trước dùng **branch delay slot**: lệnh ngay sau branch vẫn được thực thi dù nhánh được lấy hay không. Compiler hoặc lập trình viên phải đặt một lệnh an toàn vào slot đó hoặc dùng NOP. Đây là cách làm lộ một phần pipeline vào ISA.

Nhiều ISA hiện đại không dùng delay slot; CPU che giấu độ trễ điều khiển bằng dự đoán nhánh và thực thi suy đoán. Khi đọc hợp ngữ, cần biết ISA và phiên bản kiến trúc để hiểu chính xác lệnh sau branch có được thực hiện hay không.

## 7. Kết hợp hazard trong pipeline

Một đoạn lệnh có thể đồng thời có phụ thuộc dữ liệu và nhánh:

```text
I1: LW   R1, 0(R2)
I2: ADD  R3, R1, R4
I3: BEQ  R3, R0, TARGET
I4: XOR  R5, R6, R7
TARGET:
I5: OR   R8, R9, R10
```

- I2 dùng R1 do I1 tải: một load-use bubble theo giả định đề bài.
- I3 có RAW với I2 vì kiểm tra R3 vừa được tính.
- I3 tạo control hazard vì luồng có thể chuyển tới TARGET.
- Nếu load miss cache hoặc branch predictor sai, thời gian chờ tăng thêm.

CPU có thể forwarding kết quả load và ALU, stall khi dữ liệu chưa sẵn sàng, đồng thời dự đoán hướng nhánh. Thứ tự và số chu kỳ cụ thể tùy pipeline. Không nên cộng các penalty độc lập một cách máy móc nếu một stall đã che lấp một phần penalty khác.

### 7.1. Pipeline in-order và out-of-order

**In-order pipeline** phát hành/thực thi lệnh theo thứ tự chương trình ở mức được kiến trúc quy định. Nó đơn giản hơn nhưng lệnh đầu hàng đợi bị chờ có thể ngăn các lệnh sau tiến lên, dù chúng độc lập.

**Out-of-order execution** cho phép lệnh độc lập được thực thi khi toán hạng và tài nguyên sẵn sàng, ngay cả khi một lệnh trước đang chờ. Kết quả thường được giữ trong cấu trúc nội bộ và **retire/commit theo thứ tự** để duy trì trạng thái kiến trúc chính xác. Register renaming giúp loại WAR/WAW giả; RAW và phụ thuộc bộ nhớ thật vẫn phải được tôn trọng.

### 7.2. Precise exception và trạng thái kiến trúc

Khi lệnh được thực thi suy đoán, CPU phải tránh để một lệnh sai đường hoặc một lệnh sau gây ngoại lệ làm trạng thái kiến trúc trở nên không thể khôi phục. Thiết kế có **precise exceptions** bảo đảm trạng thái quan sát được tương đương như thể các lệnh trước ngoại lệ đã hoàn tất theo thứ tự và các lệnh sau chưa commit.

Reorder buffer hoặc cơ chế retirement tương đương giúp giữ kết quả tạm, xử lý branch misprediction và ngoại lệ. Đây là một lý do CPU có thể thực thi nội bộ ngoài thứ tự nhưng vẫn cung cấp ngữ nghĩa chương trình theo thứ tự xác định.

## 8. Bài tập phân tích hazard

Xét pipeline 5 giai đoạn IF-ID-EX-MEM-WB, có forwarding cho kết quả ALU và load, nhưng load-use cần một bubble. Giả sử branch được giải quyết ở EX, dự đoán not taken và penalty khi dự đoán sai là hai chu kỳ. Xét chuỗi:

```text
I1: LW   R1, 0(R2)
I2: ADD  R3, R1, R4
I3: SUB  R5, R6, R7
I4: BEQ  R3, R0, TARGET
I5: AND  R8, R9, R10
TARGET:
I6: OR   R11, R12, R13
```

Phân tích:

1. I2 dùng R1 do I1 tải: một load-use bubble theo giả định đề bài.
2. I3 độc lập với I1/I2, có thể thực hiện trong khoảng chờ nếu lịch và tài nguyên cho phép; trong pipeline scalar đơn giản, nó vẫn đi theo thứ tự phát hành.
3. I4 dùng R3 do I2 tạo. Forwarding ALU có thể chuyển kết quả tới logic so sánh nhánh nếu đường dữ liệu được hỗ trợ; nếu không, cần chờ.
4. Nếu branch taken nhưng dự đoán not taken, các lệnh sai đường như I5 có thể bị flush; penalty giả định là hai chu kỳ.
5. Nếu branch not taken, đường tuần tự tiếp tục và không cần flush do nhánh này.

Không thể tính tổng chu kỳ chỉ từ danh sách lệnh nếu chưa xác định thời điểm chính xác của bypass, nhánh, tài nguyên, cache và chính sách phát hành. Bài tập yêu cầu nhận diện nguyên nhân và giải thích cách xử lý, không áp đặt một sơ đồ timing cho mọi CPU.

### 8.1. Tự thử: phân loại phụ thuộc

Với mỗi cặp sau, xác định có RAW, WAR hay WAW theo tên thanh ghi:

| Cặp lệnh | Phân loại |
| --- | --- |
| I1: ADD R1, R2, R3; I2: SUB R4, R1, R5 | RAW: I2 đọc R1 do I1 ghi |
| I1: ADD R4, R1, R5; I2: MUL R1, R2, R3 | WAR: I1 cần đọc R1 trước khi I2 ghi |
| I1: MUL R1, R2, R3; I2: ADD R1, R4, R5 | WAW: cả hai cùng ghi R1 |
| I1: ADD R1, R2, R3; I2: XOR R4, R5, R6 | Không có phụ thuộc thanh ghi trong ví dụ |

Phân loại này chưa xét aliasing bộ nhớ, flags, vector state hoặc tài nguyên dùng chung. Khi đọc ISA thực tế, phải xem đầy đủ các trạng thái kiến trúc mà lệnh đọc và ghi.

## 9. Định lượng ảnh hưởng của stall

Giả sử một chương trình có 1.000 lệnh, ideal CPI bằng 1 và clock cycle time là 0,5 ns. Nếu pipeline phát sinh:

- 80 chu kỳ chờ do data hazard.
- 40 chu kỳ chờ do structural hazard.
- 30 chu kỳ penalty do branch misprediction.

Tổng số chu kỳ:

```text
Ideal cycles = 1.000 × 1 = 1.000
Stall/penalty cycles = 80 + 40 + 30 = 150
Total cycles = 1.150
Effective CPI = 1.150 / 1.000 = 1,15
CPU time = 1.150 × 0,5 ns = 575 ns
```

Trong khi không có stall, thời gian lý tưởng là 500 ns. Với các giả định đơn giản này, hazard làm tăng thời gian khoảng 15%. Trong CPU thực, các stall có thể chồng lấp; nếu đếm riêng từng nguyên nhân rồi cộng, cần tránh đếm trùng chu kỳ.

Một cách nhìn khác:

```text
Effective CPI
= Base CPI
 + Structural stall cycles / instruction
 + Data stall cycles / instruction
 + Control penalty cycles / instruction
```

Đây là mô hình phân rã để phân tích hiệu năng. Base CPI và từng nhóm stall phải được đo/định nghĩa nhất quán, đặc biệt trên CPU superscalar hoặc out-of-order.

## 10. Những hiểu nhầm phổ biến

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Pipeline có hazard nghĩa là CPU tính sai.” | Hazard là xung đột về tài nguyên, dữ liệu hoặc luồng điều khiển; CPU xử lý bằng stall, forwarding, dự đoán hoặc cơ chế khác để giữ đúng kết quả. |
| “RAW, WAR và WAW đều là phụ thuộc dữ liệu thật.” | RAW là phụ thuộc thật; WAR/WAW thường là phụ thuộc tên có thể loại bỏ bằng register renaming. |
| “Forwarding giải quyết mọi data hazard.” | Forwarding chỉ giúp khi kết quả đã sẵn sàng và có đường bypass phù hợp; load-use thường vẫn cần bubble trong pipeline kinh điển. |
| “Một branch luôn làm pipeline dừng.” | CPU có thể dự đoán và tiếp tục fetch; chỉ khi cần mới stall hoặc flush. |
| “Branch prediction sai làm kết quả chương trình sai.” | Lệnh sai đường phải bị loại trước khi commit trạng thái kiến trúc; dự đoán sai chủ yếu gây penalty hiệu năng. |
| “CPU out-of-order được phép trả kết quả sai thứ tự cho chương trình.” | Thực thi nội bộ có thể ngoài thứ tự nhưng retirement/commit bảo đảm trạng thái kiến trúc theo quy tắc chính xác. |
| “Thêm đơn vị phần cứng luôn làm chương trình nhanh hơn.” | Tài nguyên thêm có chi phí diện tích/điện năng và chỉ hữu ích nếu workload có đủ song song hoặc tranh chấp tương ứng. |
| “CPI luôn bằng 1 với pipeline.” | CPI lý tưởng của pipeline scalar có thể gần 1 trong trạng thái ổn định; hazard, cache miss, branch và đặc tính ISA làm CPI thực tế thay đổi. |

## 11. Câu hỏi tự kiểm tra

**Câu 1.** Hai giai đoạn IF và MEM cùng cần một bộ nhớ đơn cổng trong một chu kỳ. Đây là hazard nào?

**Trả lời:** Structural hazard, vì hai thao tác tranh chấp cùng tài nguyên phần cứng.

**Câu 2.** Lệnh sau dùng kết quả do lệnh trước vừa tạo. Đây là loại phụ thuộc nào?

**Trả lời:** RAW (Read After Write), phụ thuộc dữ liệu thật.

**Câu 3.** Forwarding giúp gì trong ví dụ ADD rồi SUB dùng kết quả ADD?

**Trả lời:** Chuyển kết quả ADD trực tiếp tới đầu vào thực thi của SUB, tránh đợi ghi về register file rồi mới đọc lại.

**Câu 4.** Vì sao load-use có thể cần một bubble dù CPU có forwarding?

**Trả lời:** Dữ liệu load thường chỉ có sau giai đoạn truy cập bộ nhớ, muộn hơn thời điểm lệnh kế tiếp cần toán hạng ở EX trong pipeline 5 giai đoạn kinh điển.

**Câu 5.** Register renaming loại bỏ loại phụ thuộc nào?

**Trả lời:** Có thể loại bỏ WAR và WAW do trùng tên thanh ghi; RAW thật vẫn tồn tại vì lệnh sau cần kết quả lệnh trước.

**Câu 6.** Nếu branch predictor đoán sai, CPU cần làm gì?

**Trả lời:** Flush các lệnh sai đường chưa commit, khôi phục trạng thái suy đoán cần thiết và fetch từ địa chỉ đúng. Chi phí là số chu kỳ penalty.

**Câu 7.** Một chương trình có 25% branch, predictor sai 4% số branch và penalty 5 chu kỳ. Extra CPI do nhánh là bao nhiêu theo mô hình đơn giản?

**Trả lời:** 0,25 × 0,04 × 5 = 0,05 chu kỳ/lệnh.

## Ghi nhớ

**Structural hazard** là thiếu hoặc tranh chấp tài nguyên; **data hazard** là lệnh cần dữ liệu chưa sẵn sàng hoặc xung đột thứ tự đọc/ghi; **control hazard** là chưa biết luồng lệnh tiếp theo. RAW là phụ thuộc thật, còn WAR và WAW thường là phụ thuộc tên có thể xử lý bằng register renaming trên CPU phù hợp.

Các kỹ thuật quan trọng gồm **stall/bubble** để chờ, **forwarding** để chuyển kết quả sớm, **compiler scheduling** để lấp khoảng trống, **register renaming** để loại phụ thuộc giả và **branch prediction/flush** để giảm chi phí rẽ nhánh. Khi phân tích hiệu năng, hãy xác định nguyên nhân stall, số chu kỳ bị mất và ảnh hưởng lên CPI; khi tối ưu, luôn giữ nguyên ngữ nghĩa và đo trên kiến trúc đích.
