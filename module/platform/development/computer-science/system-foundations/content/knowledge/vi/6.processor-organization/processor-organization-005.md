# Thực thi nhiều lệnh mỗi chu kỳ và thực thi ngoài thứ tự

Một bộ xử lý hiện đại có thể bắt đầu hoặc hoàn tất nhiều lệnh trong một chu kỳ, đồng thời thực thi một lệnh sau trước khi lệnh trước đó hoàn tất. Hai khả năng này giúp CPU khai thác **instruction-level parallelism (ILP)** — mức song song giữa các lệnh trong cùng một luồng chương trình. Tuy nhiên, CPU vẫn phải bảo toàn kết quả mà chương trình quan sát được theo ngữ nghĩa của tập lệnh.

Bài học thuộc chương **Tổ chức bộ xử lý** của module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**. Nội dung kết nối pipeline, hazard, thanh ghi, ALU, cache, trình biên dịch và hệ điều hành để giải thích cách CPU tăng thông lượng. Khi hiểu superscalar và out-of-order execution, bạn có thể đọc sơ đồ pipeline, phân biệt phụ thuộc thật với phụ thuộc tên, giải thích register renaming, reorder buffer và vì sao CPU có thể thực thi nội bộ ngoài thứ tự nhưng vẫn commit kết quả chính xác.

Sau bài này, bạn có thể:

- Phân biệt scalar, superscalar, multiple issue, out-of-order execution và SMT.
- Giải thích IPC, CPI, issue width và giới hạn thông lượng.
- Mô tả các giai đoạn front-end, rename, dispatch, issue, execute, writeback và retire.
- Phân tích RAW, WAR, WAW và cách register renaming loại bỏ phụ thuộc giả.
- Giải thích reservation station, scheduler, physical register file và reorder buffer.
- Mô tả cách CPU phát hiện phụ thuộc bộ nhớ và thực thi suy đoán.
- Giải thích vì sao retirement theo thứ tự hỗ trợ precise exception.
- Nhận diện các giới hạn về tài nguyên, cửa sổ lệnh, cache, nhánh và điện năng.

## 1. Từ pipeline tới multiple issue

Pipeline chia việc thực hiện một lệnh thành nhiều giai đoạn. Khi pipeline hoạt động ổn định, CPU có thể xử lý các phần khác nhau của nhiều lệnh trong cùng một thời điểm. Với pipeline scalar, mỗi chu kỳ thường phát hành tối đa một lệnh. Muốn tăng thông lượng hơn nữa, CPU có thể có nhiều đường xử lý và phát hành nhiều lệnh trong một chu kỳ.

### 1.1. Scalar pipeline

Trong pipeline scalar đơn giản, mỗi chu kỳ front-end đưa tối đa một lệnh mới vào pipeline:

```text
Chu kỳ:  1    2    3    4    5    6    7
I1:      IF   ID   EX   MEM  WB
I2:           IF   ID   EX   MEM  WB
I3:                IF   ID   EX   MEM  WB
I4:                     IF   ID   EX   MEM
```

Khi pipeline đầy và không có stall, mỗi chu kỳ có thể hoàn tất một lệnh. Một lệnh vẫn đi qua nhiều chu kỳ; thông lượng một lệnh/chu kỳ không có nghĩa latency của lệnh chỉ là một chu kỳ.

### 1.2. Superscalar và multiple issue

**Superscalar** là cách tổ chức CPU có khả năng phát hành nhiều lệnh từ một luồng lệnh trong cùng một chu kỳ tới nhiều đơn vị thực thi. CPU có độ rộng phát hành 2 (*2-wide*) có thể phát hành tối đa hai lệnh mỗi chu kỳ; CPU 4-wide có thể phát hành tối đa bốn lệnh trong điều kiện phù hợp.

```text
CPU scalar:
  mỗi chu kỳ -> tối đa 1 lệnh được issue

CPU 4-wide:
  mỗi chu kỳ -> tối đa 4 lệnh được issue
                   |       |       |       |
                  ALU     ALU     Load    Branch
```

Đây là giới hạn cực đại của front-end hoặc issue stage theo thiết kế. CPU không phải lúc nào cũng phát hành đủ số lệnh đó: luồng chương trình có thể thiếu lệnh độc lập, lệnh có thể chờ toán hạng, branch có thể chưa được dự đoán đúng hoặc các đơn vị thực thi có thể bận.

### 1.3. Multiple issue không đồng nghĩa nhiều core

Một core superscalar phát hành nhiều lệnh từ một luồng hoặc một ngữ cảnh phần cứng trong cùng chu kỳ. Multi-core có nhiều core độc lập, mỗi core có thể chạy một luồng hoặc nhiều luồng. Đây là hai cấp song song khác nhau:

| Cách tăng song song | Đơn vị song song | Ví dụ |
| --- | --- | --- |
| Instruction-level parallelism | Các lệnh trong một luồng | Một core issue 4 lệnh/chu kỳ |
| Thread-level parallelism | Các luồng thực thi | Nhiều core chạy nhiều thread |
| Data-level parallelism | Nhiều phần tử dữ liệu | SIMD/vector xử lý nhiều phần tử trong một lệnh |

Một bộ xử lý có thể kết hợp cả superscalar, SIMD, nhiều core và SMT.

## 2. IPC, CPI và độ rộng phát hành

Hai đại lượng thường dùng để mô tả thông lượng:

- **IPC (instructions per cycle):** số lệnh hoàn tất hoặc được ghi nhận trung bình trong một chu kỳ, tùy cách đo.
- **CPI (cycles per instruction):** số chu kỳ trung bình trên mỗi lệnh.

Khi cùng dùng một tập lệnh và cùng khoảng đo, nếu IPC và CPI được định nghĩa nhất quán thì chúng là nghịch đảo:

```text
IPC = Instructions / Cycles
CPI = Cycles / Instructions
IPC = 1 / CPI
```

CPU scalar có thể đạt IPC gần 1 trong một đoạn chạy lý tưởng. CPU superscalar có thể đạt IPC lớn hơn 1 vì hoàn tất nhiều lệnh trong một chu kỳ. IPC trung bình không nhất thiết bằng issue width; một CPU 4-wide có thể chỉ đạt IPC 1,2 trên workload nhiều phụ thuộc hoặc cache miss. Trong thực tế, IPC thường được đo theo số lệnh retire; issue width, decode width và retire width là các giới hạn riêng, dù nhiều thiết kế chọn các giá trị liên quan nhau.

### 2.1. Ví dụ tính IPC

Giả sử một đoạn chương trình hoàn tất 600 triệu lệnh trong 300 triệu chu kỳ:

```text
IPC = 600 / 300 = 2 instructions/cycle
CPI = 300 / 600 = 0,5 cycles/instruction
```

Kết quả này cho biết trung bình hai lệnh hoàn tất mỗi chu kỳ trong đoạn đo. Nó không có nghĩa mọi chu kỳ đều hoàn tất đúng hai lệnh; có chu kỳ có thể hoàn tất không lệnh nào và chu kỳ khác hoàn tất ba hoặc bốn lệnh.

### 2.2. Issue width chỉ là một giới hạn

Với CPU có issue width W, front-end không thể issue quá W lệnh trong một chu kỳ theo định nghĩa đó. Thông lượng lệnh retire còn phụ thuộc retire width và khả năng duy trì đủ lệnh đã hoàn tất trong ROB. Trong mô hình đơn giản có cùng giới hạn issue/retire là W, IPC trung bình không thể vượt W. Nhiều giới hạn khác có thể làm IPC thấp hơn:

- Front-end không lấy/giải mã đủ lệnh.
- Branch misprediction làm mất công việc đã suy đoán.
- Lệnh phụ thuộc RAW chưa có toán hạng.
- Đơn vị thực thi phù hợp đang bận.
- Load chờ cache hoặc bộ nhớ.
- Cửa sổ lệnh và reorder buffer đầy.
- Giới hạn số thanh ghi vật lý, cổng register file hoặc băng thông nội bộ.

Do đó, tăng issue width mà không cải thiện các nút thắt còn lại có thể đem lại ít lợi ích.

### 2.3. Latency và throughput

**Latency** là thời gian một thao tác cần để tạo kết quả; **throughput** là tốc độ một đơn vị phần cứng có thể nhận hoặc hoàn tất các thao tác liên tiếp. Ví dụ, một đơn vị nhân có latency 4 chu kỳ nhưng initiation interval 1 chu kỳ có thể bắt đầu một phép nhân mới mỗi chu kỳ dù mỗi phép nhân cần bốn chu kỳ mới có kết quả.

CPU superscalar khai thác song song bằng cách có nhiều thao tác đang ở các giai đoạn khác nhau, đồng thời phân phối chúng tới các execution unit phù hợp.

## 3. Hai chiều thiết kế: issue in-order và out-of-order

**Multiple issue** trả lời câu hỏi CPU có thể phát hành bao nhiêu lệnh mỗi chu kỳ. **Out-of-order execution (OoO)** trả lời câu hỏi CPU có được chọn thực thi lệnh sau trước lệnh trước khi lệnh trước đang chờ hay không. Đây là hai thuộc tính liên quan nhưng không đồng nhất.

| Thiết kế | Phát hành lệnh | Thực thi lệnh | Đặc điểm |
| --- | --- | --- | --- |
| Scalar in-order | Theo thứ tự, tối đa một lệnh | Theo thứ tự | Đơn giản, ít phần cứng lập lịch |
| Superscalar in-order | Nhiều lệnh theo thứ tự chương trình | Không lập lịch lệnh sau vượt qua lệnh trước đang chặn issue | Tận dụng song song nhưng có thể bị head-of-line blocking |
| Superscalar out-of-order | Nhiều lệnh được rename/dispatch theo thứ tự chương trình | Chọn lệnh sẵn sàng, có thể vượt qua lệnh đang chờ | Tăng khả năng khai thác ILP, phần cứng phức tạp hơn |

Một core OoO không nhất thiết phải là 4-wide; nó có thể là scalar hoặc multiple-issue. Trong các CPU hiệu năng cao hiện đại, superscalar và OoO thường được kết hợp.

### 3.1. Vấn đề head-of-line blocking

Xét chuỗi lệnh:

```text
I1: LOAD R1, [R2]       ; chờ dữ liệu từ cache/memory
I2: ADD  R3, R4, R5     ; độc lập với I1
I3: XOR  R6, R7, R8     ; độc lập với I1 và I2
```

Nếu I1 bị cache miss, pipeline in-order đơn giản có thể phải giữ các lệnh phía sau dù I2 và I3 đã có đủ toán hạng. Đây là dạng **head-of-line blocking**: lệnh đầu hàng đợi chặn tiến độ của lệnh độc lập phía sau.

CPU OoO có thể để I1 chờ dữ liệu, đồng thời chọn I2 và I3 thực thi khi tài nguyên phù hợp còn trống. Kết quả của I2/I3 được giữ trong cấu trúc nội bộ cho tới khi chúng được phép commit theo thứ tự chương trình.

## 4. Các giai đoạn của CPU out-of-order

Tên gọi và ranh giới giai đoạn thay đổi giữa các vi kiến trúc. Một mô hình khái quát thường gồm:

1. **Fetch:** lấy lệnh từ instruction cache hoặc bộ nhớ lệnh, thường dựa vào dự đoán nhánh.
2. **Decode:** giải mã opcode, loại toán hạng và tài nguyên cần dùng.
3. **Rename:** ánh xạ thanh ghi kiến trúc sang thanh ghi vật lý để loại phụ thuộc tên.
4. **Dispatch:** đưa vi thao tác/lệnh vào các hàng đợi, reservation station hoặc scheduler và cấp mục trong reorder buffer.
5. **Issue / Select:** chọn các lệnh đã có đủ toán hạng và tài nguyên thực thi.
6. **Execute:** thực hiện phép tính, truy cập địa chỉ, load/store hoặc đánh giá branch.
7. **Writeback / Complete:** ghi kết quả vào physical register hoặc cấu trúc kết quả, đánh thức lệnh phụ thuộc.
8. **Retire / Commit:** cập nhật trạng thái kiến trúc theo thứ tự chương trình khi lệnh đã hoàn tất và an toàn để commit.

```mermaid
flowchart LR
    A["Fetch"] --> B["Decode"]
    B --> C["Rename"]
    C --> D["Dispatch<br/>ROB + queues"]
    D --> E["Issue / Select<br/>operands ready"]
    E --> F["Execute"]
    F --> G["Writeback / Complete"]
    G --> H["Retire / Commit<br/>in program order"]
    G -. "wake dependents" .-> E
    F -. "branch/memory speculation" .-> D
```

Trong CPU thực tế, các giai đoạn có thể được chia nhỏ, lặp hoặc chạy song song. Một lệnh có thể được giải mã thành nhiều micro-ops; các micro-ops được lập lịch và thực thi, rồi trạng thái kiến trúc được cập nhật theo cơ chế của vi kiến trúc.

### 4.1. Front-end và back-end

**Front-end** cung cấp luồng lệnh: fetch, dự đoán nhánh, decode và có thể phân phối micro-ops từ cache lệnh đã giải mã. Nếu front-end không cung cấp đủ lệnh, các execution unit phía sau bị đói lệnh (*starvation*).

**Back-end** quản lý phụ thuộc, tài nguyên và thực thi: rename, dispatch, issue, execution, writeback và retirement. Back-end cần đủ lệnh độc lập trong cửa sổ để lấp đầy các đơn vị thực thi.

### 4.2. Dispatch và issue khác nhau

Dispatch thường là bước đưa lệnh đã giải mã/rename vào cấu trúc lập lịch và cấp tài nguyên cần thiết. Issue là thời điểm scheduler chọn lệnh sẵn sàng để gửi tới execution unit. Một số tài liệu hoặc kiến trúc dùng các thuật ngữ khác nhau; khi đọc sơ đồ CPU, cần xem định nghĩa cụ thể.

Một lệnh đã dispatch có thể nằm trong hàng đợi nhiều chu kỳ trước khi issue vì còn chờ toán hạng hoặc execution unit.

## 5. Phụ thuộc dữ liệu và register renaming

Để thực thi nhiều lệnh cùng lúc hoặc ngoài thứ tự, CPU phải phân biệt phụ thuộc thật với phụ thuộc chỉ phát sinh vì nhiều lệnh dùng cùng tên thanh ghi.

### 5.1. RAW — Read After Write

RAW là phụ thuộc dữ liệu thật: lệnh sau đọc giá trị do lệnh trước tạo ra.

```text
I1: ADD R1, R2, R3
I2: SUB R4, R1, R5
```

I2 cần kết quả R1 từ I1. Dù CPU đổi tên thanh ghi, I2 vẫn phải chờ kết quả đó. Đây là phụ thuộc không thể loại bỏ nếu muốn giữ đúng ngữ nghĩa.

### 5.2. WAR — Write After Read

WAR là phụ thuộc tên (*anti-dependency*): lệnh trước cần đọc giá trị cũ của thanh ghi trước khi lệnh sau ghi giá trị mới vào cùng tên thanh ghi.

```text
I1: ADD R4, R1, R5    ; đọc R1 cũ
I2: MUL R1, R2, R3    ; ghi R1 mới
```

Nếu thực thi và ghi I2 trước khi I1 đọc giá trị cũ, kết quả I1 có thể sai. Đây không phải phụ thuộc dữ liệu thật; nó phát sinh do hai phiên bản giá trị dùng chung tên R1.

### 5.3. WAW — Write After Write

WAW là phụ thuộc tên (*output dependency*): hai lệnh ghi cùng một thanh ghi và thứ tự ghi phải phù hợp thứ tự chương trình.

```text
I1: MUL R1, R2, R3    ; có độ trễ dài
I2: ADD R1, R4, R5    ; kết quả mới hơn theo thứ tự chương trình
```

Nếu I2 ghi R1 trước rồi I1 hoàn tất muộn và ghi đè, trạng thái cuối cùng sẽ sai. Register renaming giúp mỗi lần ghi có một đích vật lý riêng, nên không còn tranh chấp do cùng tên kiến trúc.

### 5.4. Đổi tên thanh ghi kiến trúc sang thanh ghi vật lý

CPU có một tập thanh ghi kiến trúc mà ISA cho chương trình nhìn thấy, ví dụ R1, R2. Bên trong CPU có thể có nhiều **physical register** hơn. Bộ đổi tên duy trì bảng ánh xạ từ tên kiến trúc sang phiên bản vật lý hiện tại.

Ví dụ:

```text
I1: ADD R1, R2, R3
I2: MUL R1, R4, R5
I3: SUB R6, R1, R7

Sau rename:
I1 ghi R1 -> P10
I2 ghi R1 -> P11
I3 đọc R1 -> P11
```

I1 và I2 ghi vào hai physical register khác nhau, loại bỏ WAW. I3 đọc phiên bản R1 mới nhất tại vị trí chương trình của nó, tức P11. Quan hệ RAW giữa I2 và I3 vẫn tồn tại.

### 5.5. Vì sao renaming loại WAR/WAW?

Mỗi lệnh ghi tạo một phiên bản vật lý mới. Lệnh đọc được gắn với phiên bản đang có hiệu lực tại thời điểm rename. Vì vậy:

- Lệnh đọc giá trị cũ giữ tham chiếu tới physical register cũ, dù lệnh sau tạo phiên bản mới.
- Hai lệnh ghi cùng tên kiến trúc không ghi đè cùng một physical register.
- Lệnh phụ thuộc thật vẫn tham chiếu đúng phiên bản mà nó cần.

Register renaming loại bỏ các phụ thuộc tên WAR/WAW; nó không xóa phụ thuộc dữ liệu RAW và không tự giải quyết phụ thuộc giữa các địa chỉ bộ nhớ.

## 6. Scheduler, reservation station và Tomasulo

CPU OoO cần theo dõi lệnh nào đã sẵn sàng, lệnh nào đang chờ kết quả và đơn vị thực thi nào có thể nhận công việc. Phần cứng lập lịch thực hiện việc này bằng các hàng đợi, reservation station hoặc cấu trúc scheduler tương đương.

### 6.1. Reservation station

**Reservation station** giữ thông tin về lệnh đã chờ issue, gồm loại phép toán, toán hạng đã sẵn sàng và thẻ nhận diện nguồn chưa sẵn sàng. Khi kết quả của lệnh trước được phát ra, các mục đang chờ có thể nhận biết và cập nhật trạng thái toán hạng.

Ví dụ:

```text
I1: ADD R1, R2, R3      ; đang chờ R2
I2: XOR R4, R5, R6      ; đủ toán hạng
I3: MUL R7, R1, R8      ; chờ kết quả R1 từ I1

Scheduler có thể issue I2 trước,
trong khi I1 và I3 còn chờ dữ liệu.
```

Khi I1 nhận đủ R2 và thực thi xong, kết quả R1 được ghi vào đích vật lý và thông tin sẵn sàng được truyền tới các lệnh phụ thuộc như I3.

### 6.2. Tomasulo algorithm

Thuật toán Tomasulo là một thiết kế kinh điển để khai thác OoO execution:

- Dùng reservation station để giữ lệnh chờ tài nguyên/toán hạng.
- Theo dõi nguồn chưa sẵn sàng bằng tag thay vì buộc lệnh chờ đọc thanh ghi ngay.
- Phát kết quả để các lệnh phụ thuộc nhận được giá trị khi sẵn sàng.
- Dùng register renaming để tránh một số phụ thuộc tên.

Mô tả kinh điển dùng **Common Data Bus (CDB)** để phát kết quả và tag tới các reservation station. CPU hiện đại thường dùng mạng bypass, wakeup/select và physical register file thay vì một bus chung duy nhất; ý tưởng cốt lõi vẫn là thông báo kết quả tới các lệnh đang chờ.

### 6.3. Wakeup và select

Scheduler thường có hai nhiệm vụ:

1. **Wakeup:** đánh dấu toán hạng đã sẵn sàng khi kết quả nguồn được phát.
2. **Select:** chọn một hoặc nhiều lệnh đã đủ toán hạng và có execution unit phù hợp.

Nếu nhiều lệnh cùng sẵn sàng nhưng số cổng thực thi có hạn, scheduler phải chọn lệnh theo chính sách ưu tiên, tuổi lệnh hoặc loại tài nguyên. Vì thế, “đủ toán hạng” chưa bảo đảm lệnh được issue ngay trong chu kỳ đó.

## 7. Reorder buffer và retirement theo thứ tự

Thực thi ngoài thứ tự có thể khiến lệnh sau hoàn tất trước lệnh trước. Nếu kết quả được ghi trực tiếp vào trạng thái kiến trúc ngay khi hoàn tất, một lệnh sai đường hoặc một lệnh gây exception có thể để lại trạng thái không thể khôi phục. CPU dùng cơ chế **in-order retirement/commit** để công bố kết quả theo thứ tự chương trình.

### 7.1. Reorder buffer (ROB)

**Reorder buffer** lưu trạng thái các lệnh đã được dispatch nhưng chưa retire. Mỗi mục thường theo dõi thông tin như:

- Lệnh hoặc micro-op tương ứng.
- Đích kết quả và trạng thái hoàn tất.
- Kết quả hoặc tham chiếu tới physical register.
- Trạng thái exception hoặc branch misprediction.
- Thông tin cần để commit hoặc hủy bỏ lệnh.

Lệnh có thể hoàn tất theo bất kỳ thứ tự nào được phép, nhưng ROB retire từ đầu hàng đợi theo thứ tự chương trình. Lệnh ở đầu ROB chỉ được retire khi đã hoàn tất và không có điều kiện khiến nó phải bị hủy.

### 7.2. Ví dụ hoàn tất ngoài thứ tự, commit theo thứ tự

```text
Thứ tự chương trình:
I1: LOAD R1, [address]   ; cache miss
I2: ADD  R2, R3, R4      ; nhanh
I3: XOR  R5, R6, R7      ; nhanh

Thứ tự hoàn tất:
I2 complete
I3 complete
I1 complete

Thứ tự retire:
I1 -> I2 -> I3
```

I2 và I3 có thể thực thi khi I1 chờ dữ liệu. Kết quả của chúng được giữ trong physical register/ROB. Nhưng trạng thái kiến trúc chỉ được cập nhật theo thứ tự I1, I2, I3. Nếu I1 phát sinh exception, CPU có thể dừng tại I1 và không công bố kết quả của I2/I3.

### 7.3. Commit và giải phóng tài nguyên

Khi lệnh retire:

- Kết quả trở thành trạng thái kiến trúc đã xác nhận theo quy tắc ISA.
- Bản đồ rename được cập nhật hoặc phiên bản cũ được đánh dấu có thể giải phóng theo thiết kế.
- Mục ROB được thu hồi.
- Store có thể được chuyển từ trạng thái speculative sang store buffer để chờ ghi ra cache/hệ thống bộ nhớ theo thứ tự được ISA cho phép.

Chi tiết cập nhật rename map và giải phóng physical register khác nhau theo vi kiến trúc; không nên giả định mọi CPU dùng một sơ đồ ROB/physical register giống nhau.

Retire một store không nhất thiết có nghĩa mọi core khác đã nhìn thấy dữ liệu mới ngay lập tức. Store buffer có thể giữ store sau khi lệnh đã retire; việc store trở nên quan sát được ở các core khác còn tuân theo memory model, coherence protocol và các ràng buộc thứ tự của kiến trúc.

### 7.4. Precise exception

**Precise exception** nghĩa là khi CPU báo exception, trạng thái kiến trúc có thể được nhìn như thể mọi lệnh trước lệnh gây exception đã hoàn tất, còn lệnh gây exception và các lệnh sau chưa commit. ROB hỗ trợ điều này vì CPU giữ kết quả tạm thời cho tới khi lệnh đến đầu hàng đợi và được retire.

Nếu một lệnh load gây page fault, CPU có thể hủy các kết quả suy đoán phía sau, lưu trạng thái cần thiết và chuyển điều khiển tới handler. Sau khi hệ điều hành xử lý fault, lệnh có thể được tiếp tục theo quy tắc kiến trúc.

## 8. Phụ thuộc bộ nhớ và load/store queue

Register renaming giải quyết phụ thuộc tên giữa các thanh ghi kiến trúc, nhưng không tự giải quyết phụ thuộc giữa các lần truy cập bộ nhớ. Hai lệnh có thể dùng các thanh ghi địa chỉ khác nhau nhưng cuối cùng truy cập cùng một vị trí bộ nhớ. CPU OoO cần bảo toàn thứ tự quan sát được của các thao tác load/store theo memory model của ISA.

### 8.1. Phụ thuộc giữa store và load

Xét:

```text
I1: STORE [R2], R1    ; ghi giá trị R1 vào địa chỉ R2
I2: LOAD  R3, [R4]    ; đọc dữ liệu từ địa chỉ R4
```

Nếu R2 và R4 trỏ tới cùng địa chỉ, I2 phải nhận giá trị được ghi bởi I1 nếu thứ tự bộ nhớ của chương trình yêu cầu I1 đứng trước I2. Nếu địa chỉ chưa được tính xong, CPU chưa chắc biết hai thao tác có phụ thuộc hay không.

Các loại quan hệ thường gặp:

- **Store-to-load dependency:** load sau đọc cùng địa chỉ mà store trước ghi.
- **Load-to-store dependency:** store sau ghi địa chỉ mà load trước đọc; việc đổi thứ tự có thể làm thay đổi dữ liệu mà load quan sát.
- **Store-to-store dependency:** hai store cùng địa chỉ cần giữ thứ tự ghi theo quy tắc bộ nhớ.

Địa chỉ có thể là một byte, word hoặc vùng nhiều byte; hai thao tác có thể chồng lấp một phần. Bộ xử lý cần xét kích thước và phạm vi truy cập, không chỉ so sánh địa chỉ bắt đầu.

### 8.2. Load queue và store queue

CPU OoO thường dùng cấu trúc như **load queue** và **store queue** để theo dõi các thao tác bộ nhớ chưa hoàn tất:

- Load queue giữ thông tin load đang chờ, như địa chỉ đã tính, kích thước, trạng thái thực thi và thứ tự chương trình.
- Store queue giữ địa chỉ và dữ liệu của store; store có thể chờ tới khi được phép ghi ra cache/bộ nhớ theo quy tắc commit.
- Logic kiểm tra phụ thuộc so sánh các địa chỉ đã biết để phát hiện load/store có thể xung đột.

Tên gọi và cách tổ chức khác nhau giữa các vi kiến trúc. Một số CPU gộp các cấu trúc hoặc dùng memory order buffer và cơ chế tương đương.

### 8.3. Store-to-load forwarding

Nếu một load cần đọc đúng địa chỉ mà store trước đó đã ghi nhưng dữ liệu store vẫn đang nằm trong store queue, CPU có thể chuyển tiếp dữ liệu trực tiếp từ store queue tới load. Cơ chế này gọi là **store-to-load forwarding**.

```text
I1: STORE [A], value
I2: LOAD  R1, [A]

Store queue:
  address = A
  data    = value

I2 có thể nhận value từ store queue
thay vì chờ dữ liệu được ghi xuống cache.
```

Forwarding chỉ áp dụng khi địa chỉ, kích thước và byte được truy cập khớp theo điều kiện của CPU. Nếu store và load chồng lấp một phần hoặc chưa đủ dữ liệu, CPU có thể phải chờ hoặc xử lý bằng cơ chế khác.

### 8.4. Memory disambiguation và replay

**Memory disambiguation** là quá trình dự đoán hoặc xác định liệu các load/store có truy cập vùng nhớ trùng nhau hay không. Một CPU có thể cho phép load thực thi trước khi biết chắc địa chỉ của mọi store trước đó để tăng song song.

Nếu sau đó phát hiện load đã đọc sai thứ tự so với một store trước, CPU phải khôi phục trạng thái suy đoán liên quan và thực thi lại load hoặc các lệnh phụ thuộc. Cơ chế này thường được gọi là **memory-order violation recovery** hoặc replay.

Việc thực thi sớm giúp tăng hiệu năng khi địa chỉ không trùng nhau; replay giữ đúng kết quả khi dự đoán ban đầu sai. Cách triển khai cụ thể phụ thuộc vi kiến trúc và memory model.

### 8.5. Memory ordering và memory fence

CPU và compiler có thể thay đổi thứ tự thực hiện hoặc phát hành một số thao tác bộ nhớ khi thứ tự mới vẫn được phép theo memory model của ISA và ngôn ngữ. Điều này giúp tăng hiệu năng nhưng khiến chương trình đa luồng không thể luôn suy ra thứ tự quan sát chỉ từ thứ tự dòng mã.

**Memory fence/barrier** đặt ràng buộc thứ tự giữa các thao tác bộ nhớ. Một fence không nhất thiết làm mọi cache ghi toàn bộ dữ liệu xuống DRAM; nó yêu cầu các thao tác liên quan được sắp xếp hoặc quan sát theo quy tắc mà ISA định nghĩa.

Ví dụ khái quát về publish dữ liệu:

```text
Thread A                         Thread B
data = 42                        wait until ready == 1
memory fence                     memory fence
ready = 1                        read data
```

Ý tưởng là dữ liệu cần được công bố trước cờ ready, và thread đọc cờ phải quan sát dữ liệu theo thứ tự mà giao thức đồng bộ yêu cầu. Đây chỉ là sơ đồ khái niệm; mã thực tế cần dùng atomic operation và memory order phù hợp của ngôn ngữ (ví dụ C/C++ acquire/release), không dựa vào một fence tùy tiện hoặc biến thường không đồng bộ.

Ví dụ C++ với một writer và một reader:

```cpp
#include <atomic>

int data = 0;
std::atomic<bool> ready{false};

// Writer thread
data = 42;
ready.store(true, std::memory_order_release);

// Reader thread
while (!ready.load(std::memory_order_acquire)) {
}
int observed = data;  // thấy giá trị 42 sau khi acquire đọc được true
```

Thao tác store-release và load-acquire tạo quan hệ đồng bộ khi load đọc giá trị được store phát hành. Vì vậy, thao tác ghi data trước release happens-before thao tác đọc data sau acquire. Ví dụ giả định data không bị truy cập ghi đồng thời theo cách khác; nếu có nhiều writer/reader hoặc vòng đời dữ liệu phức tạp, cần thiết kế đồng bộ đầy đủ.

Các ISA có memory model khác nhau. RISC-V cho phép một số thứ tự truy cập linh hoạt và cung cấp lệnh FENCE; x86 có mô hình tương đối mạnh hơn cho nhiều loại truy cập thông thường nhưng vẫn có các quy tắc cần hiểu rõ. Compiler memory barrier và hardware fence cũng là hai khái niệm liên quan nhưng không hoàn toàn thay thế nhau.

## 9. Thực thi suy đoán và dự đoán nhánh

Out-of-order execution thường kết hợp **speculative execution** (thực thi suy đoán). CPU thực hiện công việc trước khi biết chắc nó có thuộc đường thực thi cuối cùng hay không, sau đó giữ kết quả tạm cho tới khi điều kiện suy đoán được xác nhận.

### 9.1. Vì sao cần suy đoán?

Một lệnh branch có thể chưa có kết quả ngay khi front-end cần địa chỉ để fetch lệnh tiếp theo. Nếu CPU dừng hoàn toàn mỗi khi gặp branch, pipeline và các execution unit sẽ thường xuyên bị bỏ trống. Branch predictor dự đoán hướng đi và đích nhánh để front-end tiếp tục lấy lệnh.

```text
                 branch
                    |
             branch predictor
               /         \
          taken           not taken
            |                 |
       fetch target       fetch next
               \         /
             branch resolves
                    |
          dự đoán đúng hay sai?
```

Nếu dự đoán đúng, CPU có thể tiếp tục dùng công việc đã thực hiện. Nếu dự đoán sai, CPU loại bỏ các lệnh sai đường chưa commit, khôi phục trạng thái rename/scheduling phù hợp và fetch từ địa chỉ đúng.

### 9.2. Kết quả suy đoán chưa phải trạng thái kiến trúc

Các lệnh suy đoán có thể tạo kết quả trong physical register hoặc cấu trúc nội bộ, nhưng chưa được retire. Khi branch được xác nhận, các lệnh trên đường đúng tiếp tục tiến tới commit; các lệnh trên đường sai bị hủy.

ROB và checkpoint rename giúp CPU khôi phục trạng thái kiến trúc/ánh xạ thanh ghi khi cần. Không phải mọi thao tác vi kiến trúc đều được hoàn tác hoàn toàn: cache, predictor hoặc trạng thái nội bộ có thể đã bị ảnh hưởng. Đây là một phần lý do thực thi suy đoán có liên quan tới các vấn đề kênh kề bảo mật.

### 9.3. Speculation cũng áp dụng cho load

CPU có thể thực hiện load trước khi biết chắc mọi store trước đó có địa chỉ trùng hay không, hoặc thực hiện một số thao tác trước khi điều kiện nhánh được giải quyết. Nếu phát hiện dự đoán sai, CPU hủy các kết quả kiến trúc chưa commit và có thể phát lại thao tác.

Speculation tăng hiệu năng khi dự đoán đúng, nhưng tiêu tốn năng lượng và có chi phí phục hồi khi sai. Nó cũng đòi hỏi thiết kế cẩn thận để ngăn dữ liệu không được phép trở thành trạng thái kiến trúc quan sát được.

### 9.4. Precise state không đồng nghĩa không có tác động vi kiến trúc

In-order retirement bảo đảm trạng thái kiến trúc của chương trình tuân theo quy tắc ISA. Tuy nhiên, một lệnh sai đường có thể đã ảnh hưởng cache hoặc branch predictor trước khi bị hủy. Các kênh kề như Spectre khai thác khác biệt thời gian truy cập cache để suy ra thông tin qua tác động vi kiến trúc.

Biện pháp giảm thiểu phụ thuộc nền tảng và lỗ hổng cụ thể, có thể gồm rào cản speculation, giới hạn dự đoán, cô lập miền bảo mật, cập nhật microcode hoặc thay đổi phần mềm. Không có một lệnh barrier duy nhất giải quyết mọi biến thể.

## 10. Cửa sổ lệnh và giới hạn tài nguyên

CPU OoO chỉ có thể chọn lệnh trong phạm vi những lệnh đã fetch, decode và dispatch vào các cấu trúc nội bộ. Tập lệnh đang chờ và có thể được lập lịch thường được gọi là **instruction window**.

### 10.1. Vì sao cửa sổ lớn có ích?

Nếu một lệnh đang chờ cache miss, cửa sổ lớn hơn có thể chứa nhiều lệnh phía sau để scheduler tìm lệnh độc lập. Điều này tăng cơ hội giữ execution unit bận.

Nhưng cửa sổ lớn đòi hỏi:

- Nhiều mục ROB, reservation station và load/store queue hơn.
- Nhiều physical register và logic rename hơn.
- Mạch wakeup/select và so sánh phụ thuộc phức tạp hơn.
- Nhiều năng lượng và diện tích silicon hơn.
- Nhiều trạng thái phải khôi phục khi branch misprediction hoặc exception.

Tăng kích thước cửa sổ không làm mọi workload nhanh hơn. Nếu chương trình có chuỗi phụ thuộc RAW dài hoặc chờ dữ liệu mà không có lệnh độc lập, scheduler không thể tạo song song từ những công việc không tồn tại.

### 10.2. Các nút thắt thường gặp

| Nút thắt | Tác động | Ví dụ |
| --- | --- | --- |
| Front-end bandwidth | Không cấp đủ lệnh cho back-end | I-cache miss, decode width thấp, branch misprediction |
| Dependency chain | Lệnh sau phải chờ kết quả lệnh trước | Một chuỗi cộng nối tiếp trên cùng thanh ghi |
| Execution port | Nhiều lệnh tranh cùng loại đơn vị | Nhiều phép nhân nhưng ít multiplier |
| Register pressure | Thiếu physical register hoặc cần spill | Quá nhiều giá trị sống đồng thời |
| Memory latency/bandwidth | Load chờ cache/DRAM hoặc bão hòa băng thông | Truy cập ngẫu nhiên trên working set lớn |
| ROB/queue capacity | Không thể dispatch thêm lệnh | ROB đầy do lệnh đầu chưa retire |
| Branch behavior | Flush và nạp lại đường lệnh | Nhánh khó dự đoán trong vòng lặp |

### 10.3. Chuỗi phụ thuộc và giới hạn ILP

Không phải mọi phần của chương trình đều có thể chạy song song. Một chuỗi phụ thuộc dữ liệu tạo ra giới hạn dưới cho latency; nhánh và truy cập bộ nhớ làm giảm cơ hội tìm lệnh độc lập. Đây là một biểu hiện của giới hạn song song trong một luồng lệnh.

Ví dụ:

```text
R1 = R1 + 1
R1 = R1 + 1
R1 = R1 + 1
R1 = R1 + 1
```

Mỗi phép cộng cần giá trị R1 do phép cộng trước tạo ra. CPU không thể thực thi cả bốn phép cộng đồng thời mà vẫn giữ đúng phụ thuộc. Nếu các phép tính độc lập trên các thanh ghi khác nhau, CPU có thể phát hành nhiều phép toán cùng lúc hơn.

## 11. Superscalar, SMT và VLIW

Các kỹ thuật này đều tìm cách khai thác song song, nhưng phân công việc tìm lệnh độc lập cho phần cứng và phần mềm khác nhau.

### 11.1. Superscalar

Superscalar CPU tự phân tích luồng lệnh động, phát hiện phụ thuộc và chọn nhiều lệnh phù hợp để issue trong cùng chu kỳ. Phần cứng quyết định tại thời điểm chạy lệnh nào độc lập và tài nguyên nào sẵn sàng.

Ưu điểm là có thể chạy mã nhị phân tổng quát mà không cần compiler đóng gói lịch issue tĩnh cho từng chu kỳ. Đổi lại, phần cứng scheduler, rename, ROB và dependency checking phức tạp.

### 11.2. SMT — Simultaneous Multithreading

**SMT** cho phép một core vật lý duy trì trạng thái của nhiều hardware thread và chọn lệnh từ nhiều thread để issue trong cùng chu kỳ. Nếu một thread đang chờ cache miss hoặc thiếu lệnh sẵn sàng, thread khác có thể sử dụng một phần tài nguyên còn trống.

SMT khác multi-core:

- Multi-core có nhiều core vật lý với các pipeline riêng.
- SMT có nhiều ngữ cảnh thread chia sẻ một số tài nguyên trong cùng core.

```text
Core vật lý có execution units dùng chung
       /                  \
Thread 0 front-end     Thread 1 front-end
       \                  /
        scheduler / issue
               |
        ALU / Load-Store / SIMD
```

SMT có thể tăng throughput tổng thể nhưng không bảo đảm mỗi thread riêng lẻ chạy nhanh hơn. Các thread cạnh tranh cache, execution ports, bandwidth và bộ đệm; một workload có thể được lợi, workload khác có thể bị tranh chấp.

Sơ đồ chỉ minh họa hai luồng cùng đưa công việc vào một tập execution unit dùng chung. Tùy thiết kế, front-end, cache, scheduler, ROB, register file và các hàng đợi có thể được chia sẻ, phân vùng hoặc nhân đôi một phần; không phải CPU SMT nào cũng có một front-end hoàn toàn riêng cho từng thread.

### 11.3. VLIW — Very Long Instruction Word

VLIW đóng gói nhiều thao tác độc lập vào một instruction word dài hoặc một bundle. Compiler chịu trách nhiệm phân tích phụ thuộc và lập lịch các thao tác vào slot thực thi trước khi chương trình chạy.

Khác với superscalar động:

- VLIW dựa nhiều vào lịch tĩnh do compiler tạo.
- Phần cứng có thể đơn giản hơn ở khâu phát hiện phụ thuộc động.
- Compiler cần biết đặc điểm tài nguyên và latency của kiến trúc đích.
- Binary có thể phụ thuộc mạnh vào cấu hình vi kiến trúc; thay đổi tài nguyên hoặc lịch có thể cần biên dịch lại.

VLIW không có nghĩa một bundle luôn chứa nhiều lệnh độc lập bất kể dữ liệu. Compiler vẫn phải bảo đảm không vi phạm phụ thuộc và ràng buộc tài nguyên.

### 11.4. Bảng so sánh

| Kỹ thuật | Nơi tìm song song chính | Nguồn lệnh | Điểm cần nhớ |
| --- | --- | --- | --- |
| Superscalar | Phần cứng lúc chạy | Một luồng lệnh | Phát hiện ILP động |
| Out-of-order | Phần cứng lúc chạy | Một luồng lệnh đã rename/dispatch | Chạy lệnh sẵn sàng trước, commit theo thứ tự |
| SMT | Phần cứng lúc chạy giữa nhiều thread | Nhiều hardware thread | Chia sẻ tài nguyên trong một core |
| VLIW | Compiler trước khi chạy | Bundle chứa nhiều thao tác | Lịch issue được mã hóa tĩnh |
| SIMD/vector | Phần cứng trên nhiều phần tử dữ liệu | Lệnh vector | Song song dữ liệu, không phải nhiều lệnh scalar độc lập |

Một CPU có thể kết hợp superscalar, OoO, SMT và SIMD. VLIW là một lựa chọn thiết kế ISA/vi kiến trúc khác, trong đó compiler đảm nhận nhiều trách nhiệm lập lịch hơn.

## 12. Compiler và cách phần mềm bộc lộ ILP

Compiler có thể sắp xếp lệnh độc lập, unroll vòng lặp, vector hóa hoặc giữ giá trị trong thanh ghi để tạo thêm cơ hội song song. CPU OoO vẫn có thể lập lịch động, nhưng chất lượng mã máy ảnh hưởng số lệnh độc lập mà phần cứng nhìn thấy.

### 12.1. Hai chuỗi phụ thuộc và các phép tính độc lập

```text
Chuỗi phụ thuộc:
  r1 = r1 + 1
  r1 = r1 + 1
  r1 = r1 + 1

Công việc độc lập:
  r1 = r1 + 1
  r2 = r2 + 1
  r3 = r3 + 1
```

Ở ví dụ thứ hai, các phép tính có thể được thực thi song song nếu tài nguyên và kiến trúc cho phép. Đây là lý do compiler có thể dùng nhiều accumulator trong một vòng lặp để giảm độ dài chuỗi phụ thuộc, sau đó kết hợp kết quả.

### 12.2. Loop unrolling

Loop unrolling mở rộng thân vòng lặp để giảm số nhánh lặp và tạo thêm thao tác độc lập. Ví dụ:

```c
for (int i = 0; i < n; ++i) {
    sum += a[i];
}
```

Có thể được compiler biến đổi thành nhiều accumulator:

```c
for (int i = 0; i + 3 < n; i += 4) {
    s0 += a[i];
    s1 += a[i + 1];
    s2 += a[i + 2];
    s3 += a[i + 3];
}
sum += s0 + s1 + s2 + s3;
```

Ví dụ minh họa ý tưởng; compiler cần xử lý phần tử dư, overflow theo ngữ nghĩa kiểu, aliasing và các điều kiện vector hóa. Với số thực, thay đổi thứ tự phép cộng có thể làm thay đổi kết quả do tính không kết hợp của dấu phẩy động.

### 12.3. Tối ưu phải đo trên workload

Mã có nhiều lệnh độc lập có thể khai thác OoO tốt hơn, nhưng unrolling quá mức có thể làm tăng instruction footprint, áp lực thanh ghi và cache miss. Một tối ưu tốt trên một CPU có thể kém hơn trên CPU khác do issue width, execution ports, cache và branch predictor khác nhau.

Khi đo, cần dùng workload đại diện, compiler flags phù hợp, lặp đủ số lần và xem cả thời gian, IPC, cache miss, branch miss và mức tiêu thụ năng lượng nếu có công cụ hỗ trợ.

## 13. Ví dụ tổng hợp: một load chậm và các lệnh độc lập

Xét chuỗi:

```text
I1: LOAD R1, [R2]       ; cache miss dài
I2: ADD  R3, R4, R5     ; độc lập
I3: XOR  R6, R7, R8     ; độc lập
I4: MUL  R9, R10, R11   ; độc lập
I5: ADD  R12, R1, R13   ; phụ thuộc I1
```

Trong một CPU in-order đơn giản, I1 có thể chặn pipeline cho tới khi dữ liệu load về. CPU OoO có thể:

1. Dispatch các lệnh theo thứ tự chương trình.
2. Đánh dấu I1 đang chờ dữ liệu.
3. Issue I2, I3 và I4 khi toán hạng cùng execution unit sẵn sàng.
4. Giữ kết quả của I2–I4 trong physical register/ROB.
5. Khi I1 hoàn tất, đánh thức I5 và thực thi nó.
6. Retire I1, I2, I3, I4, I5 theo thứ tự chương trình.

```text
Thực thi có thể:
  I2 -> I3 -> I4 -> I1 -> I5

Retirement:
  I1 -> I2 -> I3 -> I4 -> I5
```

Thứ tự hoàn tất minh họa không cố định; latency và tài nguyên có thể làm I1 hoàn tất trước hoặc một số lệnh issue theo thứ tự khác. Điều quan trọng là lệnh độc lập có thể vượt qua lệnh đang chờ ở back-end, còn kết quả kiến trúc được commit đúng thứ tự.

## 14. Những nhầm lẫn thường gặp

| Nhận định dễ nhầm | Cách hiểu chính xác |
| --- | --- |
| “Superscalar và out-of-order là một khái niệm.” | Superscalar nói về khả năng issue nhiều lệnh; OoO nói về thực thi lệnh sẵn sàng vượt qua lệnh trước đang chờ. |
| “CPU 4-wide luôn hoàn tất bốn lệnh mỗi chu kỳ.” | Bốn là giới hạn cực đại theo thiết kế; phụ thuộc, nhánh, cache và tài nguyên có thể làm IPC thấp hơn. |
| “IPC lớn hơn 1 nghĩa là có nhiều core.” | Một core superscalar cũng có thể hoàn tất nhiều lệnh mỗi chu kỳ. |
| “Register renaming loại bỏ mọi phụ thuộc.” | Nó loại WAR/WAW do trùng tên thanh ghi; RAW và phụ thuộc bộ nhớ thật vẫn còn. |
| “Lệnh hoàn tất là trạng thái chương trình đã được cập nhật.” | Lệnh có thể complete ngoài thứ tự nhưng chỉ retire/commit theo thứ tự. |
| “ROB khiến mọi tác động của lệnh sai đường biến mất.” | ROB bảo vệ trạng thái kiến trúc; cache và một số trạng thái vi kiến trúc có thể vẫn bị ảnh hưởng. |
| “OoO có thể tự giải quyết mọi phụ thuộc load/store.” | CPU cần load/store queue, disambiguation, forwarding, stall hoặc replay để bảo toàn thứ tự bộ nhớ. |
| “SMT tương đương hai core.” | SMT chia sẻ nhiều tài nguyên trong một core; multi-core có nhiều core vật lý. |
| “VLIW là superscalar động.” | VLIW dựa nhiều vào lịch tĩnh do compiler mã hóa trong bundle; superscalar tự tìm ILP lúc chạy. |
| “Càng mở rộng cửa sổ lệnh thì CPU càng nhanh.” | Cửa sổ lớn tốn diện tích/năng lượng và không giúp nhiều khi chương trình thiếu ILP hoặc chờ dữ liệu. |

## 15. Câu hỏi tự kiểm tra

**Câu 1.** CPU superscalar 4-wide có thể issue tối đa bao nhiêu lệnh mỗi chu kỳ?

**Trả lời:** Tối đa bốn lệnh theo độ rộng issue trong mô hình đó; số thực tế phụ thuộc lệnh sẵn sàng và tài nguyên.

**Câu 2.** Multiple issue và out-of-order khác nhau ở điểm nào?

**Trả lời:** Multiple issue là phát hành nhiều lệnh trong một chu kỳ; OoO là chọn thực thi lệnh sau khi lệnh trước đang chờ, nếu phụ thuộc và tài nguyên cho phép.

**Câu 3.** Register renaming loại bỏ những phụ thuộc nào?

**Trả lời:** WAR và WAW do trùng tên thanh ghi. RAW thật vẫn phải được bảo toàn.

**Câu 4.** Vì sao CPU cần reorder buffer?

**Trả lời:** Để giữ kết quả lệnh đã thực thi ngoài thứ tự và retire/commit theo thứ tự chương trình, hỗ trợ precise exception và khôi phục khi suy đoán sai.

**Câu 5.** Store-to-load forwarding có tác dụng gì?

**Trả lời:** Chuyển dữ liệu từ store trước đang nằm trong store queue tới load sau cùng địa chỉ phù hợp, tránh phải chờ dữ liệu được ghi xuống cache.

**Câu 6.** Nếu branch predictor dự đoán sai, CPU cần làm gì?

**Trả lời:** Hủy các lệnh sai đường chưa commit, khôi phục trạng thái suy đoán phù hợp và fetch từ địa chỉ đúng. Tác động vi kiến trúc như cache có thể không được xóa hoàn toàn.

**Câu 7.** SMT khác multi-core như thế nào?

**Trả lời:** SMT cho nhiều hardware thread chia sẻ tài nguyên của một core; multi-core có nhiều core vật lý.

**Câu 8.** VLIW dựa vào phần cứng hay compiler để tìm lệnh độc lập?

**Trả lời:** Compiler lập lịch tĩnh và đóng gói các thao tác độc lập vào bundle; phần cứng thực hiện các slot theo kiến trúc.

## Ghi nhớ

**Superscalar** cho phép issue nhiều lệnh mỗi chu kỳ; **out-of-order execution** cho phép lệnh sẵn sàng thực thi khi lệnh trước đang chờ. Register renaming loại bỏ WAR/WAW do trùng tên thanh ghi, còn RAW và phụ thuộc bộ nhớ thật phải được bảo toàn. Reservation station/scheduler theo dõi toán hạng và tài nguyên; load/store queue theo dõi truy cập bộ nhớ; reorder buffer giữ kết quả để retirement theo thứ tự và hỗ trợ precise exception.

Branch prediction và memory speculation giúp CPU tiếp tục làm việc trước khi mọi điều kiện được xác định, nhưng dự đoán sai cần flush hoặc replay. Cửa sổ lệnh, front-end, execution ports, physical register, cache và băng thông giới hạn ILP thực tế. SMT chia sẻ tài nguyên một core giữa nhiều thread; VLIW chuyển nhiều trách nhiệm lập lịch sang compiler. Khi tối ưu, hãy tìm phụ thuộc và nút thắt thật, sau đó đo trên workload và kiến trúc đích.
