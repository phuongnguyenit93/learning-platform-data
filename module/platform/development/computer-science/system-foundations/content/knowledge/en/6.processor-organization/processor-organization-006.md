# Đổi tên thanh ghi, thực thi suy đoán và hoàn tất lệnh theo thứ tự

CPU hiện đại thường phải xử lý nhiều lệnh cùng lúc để tận dụng các đơn vị thực thi và giảm thời gian chờ. Một lệnh có thể phải đợi dữ liệu từ lệnh trước, trong khi những lệnh độc lập phía sau đã sẵn sàng chạy. Nếu CPU bắt buộc thực thi mọi lệnh đúng tuần tự, nhiều tài nguyên có thể bị bỏ trống.

Một kỹ thuật quan trọng là **thực thi ngoài thứ tự (out-of-order execution)**: CPU cho phép lệnh sẵn sàng chạy trước, dù nó đứng sau một lệnh đang chờ. Để vẫn giữ hành vi kiến trúc đúng như chương trình tuần tự, CPU kết hợp ba cơ chế:

- **Register renaming (đổi tên thanh ghi):** ánh xạ thanh ghi kiến trúc sang các thanh ghi vật lý để loại bỏ phụ thuộc giả do dùng lại cùng tên thanh ghi.
- **Speculative execution (thực thi suy đoán):** thực thi các lệnh dựa trên dự đoán, chẳng hạn dự đoán nhánh, trước khi biết chắc đường đi đúng.
- **In-order retirement/commit (hoàn tất theo thứ tự):** chỉ đưa kết quả của lệnh vào trạng thái kiến trúc theo thứ tự chương trình, dù các lệnh có thể hoàn thành thực thi theo thứ tự khác.

Các cơ chế này giúp tăng instruction-level parallelism (ILP) mà vẫn duy trì trạng thái kiến trúc nhất quán. Chúng cũng làm bộ xử lý phức tạp hơn, cần xử lý phục hồi khi dự đoán sai, ngoại lệ và các rủi ro bảo mật do trạng thái vi kiến trúc.

## 1. Trạng thái kiến trúc và trạng thái vi kiến trúc

**Instruction Set Architecture (ISA)** định nghĩa những gì phần mềm nhìn thấy: tập lệnh, thanh ghi kiến trúc, cách địa chỉ hóa, quy tắc bộ nhớ và các ngoại lệ. Ví dụ, một ISA có thể cung cấp các thanh ghi số nguyên `R0` đến `R31`.

**Microarchitecture (vi kiến trúc)** là cách một CPU cụ thể triển khai ISA đó. CPU có thể dùng pipeline, nhiều đơn vị thực thi, bộ dự đoán nhánh, physical register file, reorder buffer và hàng đợi lệnh. Hai CPU có vi kiến trúc rất khác nhau vẫn có thể thực thi cùng ISA.

Phân biệt hai loại trạng thái:

- **Architectural state:** trạng thái mà chương trình có thể quan sát theo ISA, như giá trị thanh ghi kiến trúc, bộ nhớ và trạng thái điều khiển được định nghĩa.
- **Microarchitectural state:** trạng thái nội bộ như physical registers, reorder buffer, reservation stations, predictor tables, cache và TLB.

CPU có thể thay đổi trạng thái vi kiến trúc khi thực thi suy đoán, nhưng phải bảo đảm trạng thái kiến trúc cuối cùng phù hợp với thứ tự thực thi được ISA cho phép. Trạng thái vi kiến trúc vẫn có thể để lại dấu vết về thời gian hoặc cache; đây là điểm quan trọng khi phân tích side-channel.

## 2. Vì sao CPU cần thực thi ngoài thứ tự?

Xét một đoạn lệnh giả định:

```asm
I1: R1 = R2 + R3       ; cần R2 và R3
I2: R4 = R5 * R6       ; độc lập với I1
I3: R7 = R1 + R8       ; cần kết quả I1
```

`I1` và `I2` độc lập, nhưng `I3` cần kết quả của `I1`. Nếu phép nhân của `I2` mất nhiều chu kỳ, CPU có thể thực thi `I2` trong lúc `I1` hoặc một lệnh khác đang chờ tài nguyên, miễn là không vi phạm phụ thuộc.

Một bộ xử lý **in-order** thường phát lệnh thực thi theo thứ tự chương trình. Khi lệnh đầu hàng đợi bị chặn bởi dữ liệu hoặc tài nguyên, những lệnh sau có thể phải chờ dù đã sẵn sàng.

Một bộ xử lý **out-of-order** theo dõi trạng thái phụ thuộc và chọn lệnh đã có đủ toán hạng, tài nguyên để chạy. Lệnh hoàn thành trước có thể ghi kết quả nội bộ trước lệnh đứng trước nó. Tuy nhiên, kết quả chỉ được retirement theo thứ tự chương trình để bảo toàn trạng thái kiến trúc.

```mermaid
flowchart TD
    A[Fetch instructions] --> B[Decode]
    B --> C[Rename registers]
    C --> D[Dispatch to queues / ROB]
    D --> E[Issue ready instructions]
    E --> F[Execute out of order]
    F --> G[Write result to physical register]
    G --> H[Retire in program order]
```

## 3. Phụ thuộc dữ liệu thật và phụ thuộc giả

CPU phải bảo toàn các phụ thuộc thật của chương trình. Ba tên thường dùng là RAW, WAR và WAW:

| Loại | Tên | Ý nghĩa | Có phải phụ thuộc dữ liệu thật? |
| --- | --- | --- | --- |
| RAW | Read After Write | Lệnh sau đọc giá trị do lệnh trước ghi | Có; còn gọi là true dependency |
| WAR | Write After Read | Lệnh sau ghi vào thanh ghi mà lệnh trước cần đọc | Không; là anti-dependency |
| WAW | Write After Write | Hai lệnh ghi cùng thanh ghi kiến trúc | Không; là output dependency |

### RAW: phụ thuộc thật

```asm
I1: R1 = R2 + R3
I2: R4 = R1 + R5
```

`I2` cần giá trị `R1` do `I1` tạo ra. `I2` không thể tính đúng trước khi kết quả của `I1` sẵn sàng. Đổi tên thanh ghi không loại bỏ phụ thuộc RAW; CPU phải chờ dữ liệu hoặc chuyển tiếp kết quả bằng forwarding/bypass.

### WAR: phụ thuộc giả do ghi đè trước khi đọc

```asm
I1: R4 = R1 + R2
I2: R1 = R5 + R6
```

Theo thứ tự chương trình, `I1` phải đọc giá trị cũ của `R1` trước khi `I2` ghi giá trị mới. Nếu `I2` chạy trước và ghi đè cùng thanh ghi vật lý, `I1` có thể đọc nhầm giá trị. Đây là WAR, còn gọi là anti-dependency.

### WAW: phụ thuộc giả giữa hai lần ghi

```asm
I1: R1 = R2 + R3
I2: R1 = R4 + R5
```

Theo thứ tự chương trình, kết quả của `I2` là giá trị cuối cùng của `R1`. Nếu hai lệnh ghi cùng một vị trí vật lý và hoàn thành sai thứ tự, kết quả cũ của `I1` có thể ghi đè kết quả mới của `I2`. Đây là WAW, còn gọi là output dependency.

RAW thể hiện luồng dữ liệu thực sự; WAR và WAW phát sinh vì nhiều lệnh dùng lại cùng tên thanh ghi kiến trúc. Register renaming loại bỏ WAR và WAW khỏi đường phụ thuộc thanh ghi bằng cách cấp các thanh ghi vật lý khác nhau.

## 4. Register renaming: thanh ghi kiến trúc và thanh ghi vật lý

ISA định nghĩa một số lượng hữu hạn **architectural registers**. Nếu CPU chỉ có đúng số vị trí vật lý tương ứng, nhiều lệnh độc lập có thể bị chặn bởi việc dùng lại tên thanh ghi.

CPU out-of-order thường có nhiều **physical registers** hơn số thanh ghi kiến trúc. Một bảng ánh xạ, thường gọi là **rename map** hoặc register alias table (RAT), ánh xạ mỗi thanh ghi kiến trúc sang physical register hiện đang chứa phiên bản giá trị mới nhất theo thứ tự chương trình đã rename.

Ví dụ, ISA có `R1`, `R2`, `R3`, còn CPU có các thanh ghi vật lý `P0` đến `P63`. Tại một thời điểm, ánh xạ có thể là:

| Thanh ghi kiến trúc | Thanh ghi vật lý hiện tại |
| --- | --- |
| R1 | P8 |
| R2 | P3 |
| R3 | P12 |

Khi một lệnh ghi `R1`, CPU cấp một physical register mới, ví dụ `P20`, rồi cập nhật rename map để `R1` ánh xạ tới `P20`. Các lệnh sau đọc `R1` sẽ lấy `P20`; các lệnh trước đã được rename vẫn giữ tham chiếu tới phiên bản cũ `P8`.

```mermaid
flowchart LR
    A[Architectural R1] --> M[Rename map]
    M --> P[Physical register P20]
    P --> V[Giá trị phiên bản hiện tại]
```

Nhờ vậy, nhiều phiên bản của cùng một thanh ghi kiến trúc có thể cùng tồn tại trong physical register file. Lệnh cũ đọc phiên bản cũ; lệnh mới ghi phiên bản mới.

## 5. Quy trình rename một lệnh

Với một lệnh có hai toán hạng nguồn và một toán hạng đích, quy trình khái quát là:

1. Đọc rename map để tìm physical register chứa các toán hạng nguồn.
2. Nếu lệnh ghi thanh ghi đích, lấy một physical register còn trống từ free list.
3. Ghi lại mapping cũ của thanh ghi đích để có thể phục hồi hoặc thu hồi đúng lúc.
4. Cập nhật rename map: thanh ghi kiến trúc đích ánh xạ sang physical register mới.
5. Tạo entry trong reorder buffer (ROB) và đưa thông tin lệnh tới hàng đợi thực thi phù hợp.

Một lệnh chỉ đọc thanh ghi không cần cấp physical register đích. Lệnh ghi nhiều đích hoặc thao tác đặc biệt có quy tắc rename riêng theo ISA/vi kiến trúc.

### Ví dụ loại bỏ WAR và WAW

Giả sử ban đầu:

```text
R1 -> P1
R2 -> P2
R3 -> P3
R4 -> P4
R5 -> P5
R6 -> P6
```

Chương trình:

```asm
I1: R1 = R2 + R3
I2: R2 = R4 + R5
I3: R1 = R1 + R6
```

CPU rename theo thứ tự chương trình:

| Lệnh | Nguồn sau rename | Đích vật lý mới | Mapping sau lệnh |
| --- | --- | --- | --- |
| I1 | P2, P3 | P7 | R1 → P7 |
| I2 | P4, P5 | P8 | R2 → P8 |
| I3 | P7, P6 | P9 | R1 → P9 |

Điểm cần chú ý:

- `I1` vẫn đọc phiên bản cũ của `R2` là `P2`, dù `I2` sau đó ghi `R2` vào `P8`. WAR giữa I1 và I2 không còn cản trở thực thi.
- `I1` ghi `P7`, còn `I3` ghi `P9`; WAW trên tên `R1` không còn là xung đột ghi cùng một physical register.
- `I3` đọc `P7`, là kết quả của `I1`; RAW vẫn tồn tại và `I3` phải chờ `P7` sẵn sàng.

Register renaming không làm biến mất mọi phụ thuộc. Nó loại bỏ phụ thuộc giả do tái sử dụng tên thanh ghi, còn luồng dữ liệu thật vẫn được bảo toàn.

## 6. Physical register file, free list và mapping cũ

**Physical register file (PRF)** lưu các phiên bản giá trị thực tế. **Free list** theo dõi các physical register có thể cấp cho lệnh ghi mới.

Khi một lệnh ghi thanh ghi kiến trúc, CPU cần biết cả mapping mới và mapping cũ:

- Mapping mới là physical register được cấp để nhận kết quả của lệnh.
- Mapping cũ là physical register đang giữ giá trị kiến trúc trước lệnh đó.

Mapping cũ không thể được tái sử dụng ngay khi rename, vì lệnh trước đó hoặc một nhánh suy đoán có thể vẫn cần phiên bản cũ. Trong thiết kế dùng ROB, thông tin mapping cũ thường được lưu trong entry tương ứng và physical register cũ chỉ được thu hồi khi lệnh ghi mới đã retirement an toàn, đồng thời không còn checkpoint hoặc tham chiếu đang sống cần nó.

Khi branch prediction sai, CPU có thể cần khôi phục rename map về checkpoint trước nhánh và thu hồi các physical register chỉ được cấp cho lệnh trên đường suy đoán sai. Cách quản lý cụ thể phụ thuộc vi kiến trúc; một số thiết kế lưu checkpoint map, một số dùng history buffer hoặc cơ chế tương đương.

## 7. Out-of-order execution: thực thi khi toán hạng đã sẵn sàng

Sau rename, lệnh có thể được đưa vào **issue queue**, **reservation station** hoặc cấu trúc tương tự. Các cấu trúc này theo dõi toán hạng nào đã sẵn sàng và đơn vị thực thi nào có thể nhận lệnh.

Một lệnh có thể issue khi:

- Tất cả toán hạng nguồn đã sẵn sàng hoặc có thể được forwarding.
- Đơn vị thực thi phù hợp đang có khả năng nhận lệnh.
- Không có ràng buộc phụ thuộc hoặc điều kiện kiến trúc nào ngăn lệnh chạy.

CPU chọn một hoặc nhiều lệnh ready trong mỗi chu kỳ tùy khả năng issue width và tài nguyên. Lệnh ở phía sau trong chương trình có thể thực thi trước lệnh phía trước nếu độc lập và đã sẵn sàng.

```mermaid
flowchart TD
    A[Rename theo thứ tự chương trình] --> B[Issue queue / reservation stations]
    B --> C{Toán hạng và đơn vị thực thi đã sẵn sàng?}
    C -->|Chưa| B
    C -->|Rồi| D[Issue lệnh]
    D --> E[ALU / multiplier / load-store unit]
    E --> F[Write-back kết quả]
    F --> G[Đánh dấu ROB entry hoàn tất]
```

Các đơn vị thực thi có độ trễ khác nhau. Phép cộng có thể hoàn thành nhanh, phép nhân hoặc load từ cache miss có thể mất nhiều chu kỳ. Khi một lệnh chậm đang chờ, CPU có thể thực thi lệnh độc lập khác.

### Ví dụ lịch thực thi

```asm
I1: R1 = LOAD [A]       ; cache miss, chờ dữ liệu
I2: R2 = R3 + R4        ; phép cộng độc lập
I3: R5 = R6 * R7        ; phép nhân độc lập
I4: R8 = R1 + R9        ; phụ thuộc I1
```

Giả sử I1 mất nhiều chu kỳ do cache miss:

| Lệnh | Có thể issue khi nào? | Lý do |
| --- | --- | --- |
| I1 | Khi load unit và địa chỉ sẵn sàng | Cần truy cập bộ nhớ |
| I2 | Có thể issue sớm | Không phụ thuộc I1 |
| I3 | Có thể issue sớm nếu multiplier rảnh | Không phụ thuộc I1 hoặc I2 |
| I4 | Sau khi I1 cung cấp `R1` | Có RAW dependency với I1 |

Thứ tự hoàn thành có thể là I2, I3, I1, I4 dù thứ tự chương trình là I1, I2, I3, I4. ROB vẫn giữ thứ tự chương trình để retirement đúng.

## 8. Reorder Buffer (ROB)

**Reorder Buffer (ROB)** là hàng đợi lưu trạng thái các lệnh theo thứ tự chương trình. Khi lệnh được rename/dispatch, một entry được cấp trong ROB. Entry thường chứa một số thông tin như:

- Lệnh hoặc thông tin nhận diện lệnh.
- Trạng thái đã thực thi/đã hoàn tất hay chưa.
- Kết quả hoặc thông tin physical destination.
- Mapping cũ cần thiết cho retirement/rollback.
- Trạng thái ngoại lệ hoặc lỗi nếu lệnh phát hiện exception.
- Thông tin nhánh và trạng thái phục hồi theo thiết kế.

ROB có hai đầu logic:

- **Head:** lệnh cũ nhất chưa retirement.
- **Tail:** vị trí cấp entry mới cho lệnh trẻ hơn.

Lệnh có thể hoàn thành ngoài thứ tự, nhưng ROB chỉ retirement từ head. Nếu entry ở head chưa hoàn tất, các entry trẻ hơn đã hoàn tất vẫn phải chờ để commit theo thứ tự.

```mermaid
flowchart LR
    A[Head: lệnh cũ nhất] --> B[ROB entry 1]
    B --> C[ROB entry 2]
    C --> D[ROB entry 3]
    D --> E[ROB entry mới hơn]
    E --> F[Tail: cấp entry mới]
```

ROB cho phép CPU tách thứ tự thực thi khỏi thứ tự cập nhật trạng thái kiến trúc. Nó cũng là nền tảng để xử lý ngoại lệ chính xác và loại bỏ lệnh suy đoán sai.

## 9. Hoàn tất theo thứ tự (in-order retirement/commit)

**Retirement** hoặc **commit** là giai đoạn CPU chấp nhận kết quả của một lệnh vào trạng thái kiến trúc theo thứ tự chương trình. Lệnh chỉ được retirement khi:

- Nó là lệnh cũ nhất đang chờ tại ROB head.
- Việc thực thi đã hoàn tất.
- Không có exception chưa xử lý hoặc điều kiện ngăn commit.
- Các điều kiện liên quan tới store, memory ordering và side effect đã đáp ứng quy tắc kiến trúc.

CPU có thể retirement nhiều lệnh trong một chu kỳ nếu vi kiến trúc hỗ trợ và các lệnh đầu hàng đợi đều đủ điều kiện. Dù vậy, thứ tự retirement vẫn là thứ tự chương trình.

Một điểm quan trọng: kết quả của phép tính có thể đã được ghi vào physical register trước retirement để các lệnh phụ thuộc dùng tiếp. Điều đó không có nghĩa trạng thái kiến trúc đã commit. Rename map và ROB quản lý việc kết quả nào được xem là phiên bản kiến trúc hợp lệ, còn các side effect như store cần được giữ trong cấu trúc đệm tới thời điểm an toàn.

### Ví dụ hoàn thành khác thứ tự nhưng retirement đúng thứ tự

Giả sử:

```asm
I1: LOAD R1, [A]       ; hoàn tất ở chu kỳ 8
I2: ADD  R2, R3, R4    ; hoàn tất ở chu kỳ 3
I3: XOR  R5, R6, R7    ; hoàn tất ở chu kỳ 4
```

| Chu kỳ | Sự kiện thực thi | ROB/retirement |
| ---: | --- | --- |
| 1 | I1, I2, I3 được đưa vào pipeline theo thứ tự | ROB: I1 → I2 → I3 |
| 3 | I2 hoàn tất | I1 chưa xong nên chưa retirement |
| 4 | I3 hoàn tất | I1 chưa xong nên I2 và I3 vẫn chờ |
| 8 | I1 hoàn tất | Có thể retirement I1, rồi I2, rồi I3 theo thứ tự |

CPU tận dụng thời gian chờ load để thực thi ADD và XOR, nhưng chương trình chỉ thấy các kết quả được retirement theo thứ tự I1, I2, I3.

## 10. Precise exceptions: trạng thái ngoại lệ chính xác

Một chương trình cần có cách quan sát ngoại lệ nhất quán. Ví dụ, nếu lệnh chia gây lỗi hoặc load gây page fault, hệ điều hành cần nhận trạng thái CPU phản ánh đúng điểm lỗi trong luồng lệnh.

**Precise exception** có nghĩa tại thời điểm CPU báo ngoại lệ:

- Mọi lệnh đứng trước lệnh gây lỗi trong thứ tự chương trình đã hoàn tất và trạng thái kiến trúc của chúng đã được cập nhật.
- Lệnh gây lỗi chưa tạo hiệu ứng kiến trúc không thể đảo ngược.
- Mọi lệnh đứng sau lệnh gây lỗi chưa được retirement và có thể bị hủy.

ROB hỗ trợ điều này vì exception được ghi nhận trong entry tương ứng, nhưng CPU chỉ xử lý khi entry đó tới ROB head. Khi đó, các lệnh cũ hơn đã retirement; CPU dừng luồng hiện tại, hủy các lệnh trẻ hơn, lưu trạng thái cần thiết và chuyển tới exception handler theo ISA.

### Ví dụ page fault

```asm
I1: R1 = R2 + R3
I2: R4 = LOAD [R5]     ; gây page fault
I3: R6 = R1 + R7
```

Nếu I3 đã thực thi suy đoán trước khi I2 phát hiện page fault, kết quả I3 vẫn chưa retirement vì I2 đứng trước nó trong ROB. Khi I2 tới head và exception được xử lý, CPU có thể hủy I3. Trạng thái kiến trúc quan sát được tương ứng với việc I1 đã hoàn tất và I2 gây lỗi.

Precise exception không có nghĩa mọi hoạt động vi kiến trúc của lệnh trẻ hơn đều bị xóa. Cache, predictor hoặc TLB có thể đã thay đổi; đây là một trong các lý do speculative execution có liên quan tới bảo mật.

## 11. Speculative execution và branch prediction

Một nhánh điều kiện tạo ra sự không chắc chắn về lệnh tiếp theo. CPU có thể chờ điều kiện nhánh được tính xong rồi mới fetch lệnh tiếp theo, nhưng khi đó pipeline có thể bị rỗng. Để giữ pipeline bận, CPU dùng **branch predictor** dự đoán nhánh sẽ taken hay not-taken và có thể dự đoán cả target.

CPU fetch, decode, rename và thực thi các lệnh trên đường dự đoán trước khi biết chắc nhánh đúng. Đây là **speculative execution**.

```mermaid
flowchart TD
    A[Gặp conditional branch] --> B[Branch predictor dự đoán]
    B --> C[Fetch và thực thi đường dự đoán]
    C --> D[Điều kiện nhánh được giải quyết]
    D --> E{Dự đoán đúng?}
    E -->|Đúng| F[Tiếp tục pipeline]
    E -->|Sai| G[Squash lệnh trẻ hơn trên đường sai]
    G --> H[Khôi phục rename state/checkpoint]
    H --> I[Fetch từ địa chỉ đúng]
```

### Khi dự đoán đúng

Các lệnh trên đường dự đoán có thể tiếp tục tới retirement khi đủ điều kiện. CPU không cần hủy công việc đã làm và tránh được phần lớn penalty của việc chờ nhánh.

### Khi dự đoán sai

CPU phát hiện misprediction khi điều kiện hoặc target thật được xác định. Nó hủy các lệnh trẻ hơn thuộc đường dự đoán sai, khôi phục trạng thái rename phù hợp và fetch từ địa chỉ đúng. Các lệnh cũ hơn nhánh vẫn có thể tiếp tục retirement theo thứ tự.

Chi phí misprediction phụ thuộc độ sâu pipeline, thời điểm nhánh được giải quyết, lượng công việc sai đã thực hiện và khả năng khôi phục của vi kiến trúc.

## 12. Checkpoint và phục hồi sau suy đoán sai

Khi gặp nhánh, CPU cần lưu đủ trạng thái để quay lại điểm trước các lệnh suy đoán. Trạng thái phục hồi có thể bao gồm:

- Rename map hoặc thông tin để khôi phục mapping.
- Vị trí ROB tại nhánh.
- Trạng thái free list hoặc history buffer.
- Thông tin dự đoán và địa chỉ lệnh đúng sau nhánh.

Nếu dự đoán đúng, checkpoint có thể được giải phóng khi không còn cần thiết. Nếu sai, các lệnh trẻ hơn nhánh bị loại khỏi pipeline và tài nguyên chỉ dùng cho chúng được thu hồi.

Một số thiết kế có nhiều checkpoint để theo dõi nhiều nhánh đang suy đoán. Số checkpoint, cách lưu mapping và cách thu hồi physical register là quyết định vi kiến trúc, không được ISA bắt buộc theo một cấu trúc duy nhất.

## 13. Speculation không chỉ áp dụng cho nhánh

CPU cũng có thể suy đoán về phụ thuộc bộ nhớ. Ví dụ, một load có thể được thực thi trước khi địa chỉ của các store cũ hơn đã được xác định hoàn toàn. Nếu sau đó phát hiện load đã đọc nhầm vì có một store cũ hơn ghi cùng địa chỉ, CPU cần replay load hoặc hủy các lệnh phụ thuộc và thực thi lại theo đúng thứ tự.

Một số kỹ thuật liên quan:

- **Store queue/buffer:** giữ các store chưa được phép trở nên kiến trúc/toàn cục trước retirement.
- **Load queue:** theo dõi các load đang thực thi và kiểm tra phụ thuộc với store cũ hơn.
- **Store-to-load forwarding:** nếu load cần dữ liệu từ store cũ hơn cùng địa chỉ, CPU có thể chuyển tiếp dữ liệu từ store buffer thay vì đợi ghi ra cache.
- **Memory dependence prediction:** dự đoán load có thể chạy trước store cũ hơn hay không.
- **Replay:** thực thi lại load hoặc các lệnh bị ảnh hưởng khi dự đoán phụ thuộc sai.

Không phải mọi lệnh đều được phép thực thi suy đoán tùy ý. Các thao tác I/O, memory-mapped device, lệnh đặc quyền hoặc thao tác có side effect không thể đảo ngược cần quy tắc xử lý đặc biệt để tránh tạo hiệu ứng sai trước retirement.

## 14. In-order retirement bảo vệ điều gì và không bảo vệ điều gì?

In-order retirement bảo đảm trạng thái kiến trúc được cập nhật theo thứ tự chương trình và hỗ trợ precise exception. Nó không có nghĩa mọi thao tác vật lý trong CPU diễn ra theo thứ tự đó.

| Hoạt động | Có thể ngoài thứ tự? | Ghi chú |
| --- | --- | --- |
| Fetch/decode/rename | Thường theo luồng chương trình, có thể theo đường suy đoán | Fetch có thể đi theo nhánh dự đoán |
| Issue/execute | Có | Lệnh ready có thể chạy trước lệnh cũ đang chờ |
| Write-back vào physical register | Có | Kết quả nội bộ có thể sẵn sàng trước retirement |
| Retirement/commit | Không; theo thứ tự chương trình | Giữ trạng thái kiến trúc và precise exception |
| Store trở nên quan sát được theo kiến trúc | Bị ràng buộc bởi retirement và memory model | Store thường chờ trong store buffer/queue trước khi được phát hành phù hợp |

Các CPU và ISA khác nhau có memory model khác nhau. In-order retirement không tự động làm mọi load/store quan sát toàn hệ thống theo đúng thứ tự chương trình; store buffer, cache coherence và memory ordering có thể cho phép quan sát khác nhau trong phạm vi ISA cho phép. Lệnh fence/barrier và cơ chế đồng bộ được dùng khi phần mềm cần ràng buộc thứ tự bộ nhớ.

## 15. Speculative execution và rủi ro bảo mật

Khi CPU thực thi một đường nhánh sai, các lệnh sai sẽ bị squash trước khi retirement. Tuy nhiên, chúng có thể đã tác động tới trạng thái vi kiến trúc như cache, TLB hoặc predictor. Một chương trình độc hại có thể tìm cách đo thời gian truy cập để suy luận dữ liệu mà đường suy đoán đã chạm tới.

Các cuộc tấn công thuộc họ **Spectre** khai thác hành vi suy đoán và side-channel để làm lộ thông tin qua trạng thái vi kiến trúc. Ý tưởng cốt lõi là một lệnh có thể không bao giờ commit về mặt kiến trúc nhưng vẫn làm thay đổi cache theo cách có thể đo được.

Biện pháp giảm thiểu phụ thuộc CPU, hệ điều hành, compiler và mô hình đe dọa, có thể gồm:

- Cập nhật microcode, firmware, hệ điều hành và thư viện theo hướng dẫn nhà cung cấp.
- Dùng compiler mitigation hoặc speculative load hardening ở những vị trí phù hợp.
- Dùng speculation barrier hoặc fence khi cần và khi ISA định nghĩa ngữ nghĩa phù hợp.
- Kiểm tra biên và quyền truy cập trước khi thực hiện truy cập dữ liệu nhạy cảm.
- Cô lập miền bảo mật, tránh để dữ liệu bí mật phụ thuộc vào trạng thái cache/predictor có thể quan sát từ miền khác.

Không có một fence duy nhất giải quyết mọi biến thể Spectre trên mọi CPU. Cần dùng hướng dẫn cụ thể của kiến trúc và nền tảng.

## 16. Hiệu năng: lợi ích và chi phí

Register renaming, out-of-order execution và speculation giúp CPU khai thác ILP:

- Giảm stall do WAR/WAW giả.
- Chạy lệnh độc lập trong khi một lệnh khác chờ cache hoặc đơn vị thực thi.
- Dùng dự đoán nhánh để giữ pipeline bận.
- Cho phép nhiều đơn vị thực thi hoạt động song song.

Đổi lại, CPU cần thêm phần cứng và năng lượng:

- Physical register file lớn và nhiều cổng đọc/ghi.
- Rename map, free list, checkpoint và logic phục hồi.
- ROB, issue queue, load/store queue và wakeup/select logic.
- Branch predictor và cấu trúc theo dõi suy đoán.
- Công suất động, diện tích chip và độ phức tạp kiểm chứng tăng.

Các giới hạn quan trọng:

- **True data dependency:** RAW vẫn giới hạn song song.
- **Branch misprediction:** hủy công việc suy đoán và làm pipeline mất chu kỳ.
- **Memory latency/bandwidth:** cache miss hoặc băng thông RAM có thể giới hạn tiến triển.
- **Finite window:** ROB/issue queue có dung lượng hữu hạn; khi đầy, front-end phải dừng cấp lệnh.
- **Execution resources:** nhiều lệnh cùng cần một đơn vị thực thi có thể phải chờ.
- **Power/thermal limits:** khai thác song song nhiều hơn có thể tăng công suất và nhiệt.

## 17. Một ví dụ tổng hợp từ rename tới commit

Xét chương trình giả định:

```asm
I1: R1 = LOAD [A]
I2: R2 = R3 + R4
I3: R1 = R5 + R6
I4: R7 = R1 + R8
I5: if (R2 == 0) goto L
I6: R9 = R10 * R11
L:  R12 = R7 + R9
```

CPU có thể xử lý như sau:

1. Fetch và decode các lệnh theo đường điều khiển hiện tại.
2. Rename các lệnh: I1 cấp physical register mới cho R1; I2 ghi R2 vào physical register khác; I3 cấp phiên bản R1 mới khác với I1; I4 đọc phiên bản R1 mới nhất theo thứ tự rename.
3. I1 thực hiện load nhưng bị cache miss.
4. I2 có thể chạy và hoàn thành vì độc lập với I1.
5. I3 có thể chạy độc lập với I1 nếu toán hạng R5/R6 sẵn sàng; nó tạo phiên bản R1 mới.
6. I4 phụ thuộc I3 vì đọc phiên bản R1 được I3 tạo ra, nên phải đợi I3.
7. I5 cần R2 từ I2; khi có kết quả, branch có thể được giải quyết hoặc dự đoán trước đó đã tạo đường suy đoán.
8. I6 có thể được thực thi suy đoán nếu nhánh dự đoán đi qua nó và toán hạng sẵn sàng.
9. Khi lệnh hoàn tất, kết quả được ghi vào physical register và ROB entry được đánh dấu hoàn tất.
10. ROB retirement từ I1 trở đi theo thứ tự chương trình. Nếu I1 gây page fault, các lệnh trẻ hơn chưa retirement sẽ bị squash.
11. Nếu nhánh I5 dự đoán sai, các lệnh trẻ hơn trên đường sai bị hủy, rename state được khôi phục và fetch lại từ target đúng.

Ví dụ này cho thấy ba cơ chế phối hợp: rename quản lý phiên bản thanh ghi, scheduler chọn lệnh sẵn sàng, còn ROB giữ thứ tự commit và hỗ trợ phục hồi.

## 18. Những hiểu nhầm thường gặp

- **“Out-of-order execution nghĩa là chương trình commit ngoài thứ tự.”** Lệnh có thể execute và hoàn thành ngoài thứ tự; retirement vẫn theo thứ tự chương trình.
- **“Register renaming loại bỏ mọi dependency.”** Nó loại bỏ WAR và WAW do tên thanh ghi; RAW vẫn tồn tại.
- **“Architectural register và physical register là một.”** ISA định nghĩa tên thanh ghi kiến trúc; vi kiến trúc ánh xạ chúng tới các vị trí vật lý.
- **“Lệnh hoàn tất là đã commit.”** Kết quả có thể nằm trong physical register và ROB entry trước khi được retirement.
- **“Mọi lệnh trên đường dự đoán sai đều chưa chạy.”** Chúng có thể đã thực thi và thay đổi trạng thái vi kiến trúc trước khi bị squash.
- **“Precise exception xóa mọi dấu vết của lệnh trẻ hơn.”** Nó bảo vệ trạng thái kiến trúc; cache và predictor có thể vẫn giữ dấu vết.
- **“Store có thể ghi ra bộ nhớ ngay khi execute.”** Store thường được giữ trong queue/buffer tới khi an toàn để phát hành theo quy tắc kiến trúc và memory model.
- **“Mọi CPU đều dùng cùng một ROB hoặc rename map.”** Đây là lựa chọn vi kiến trúc; ISA không bắt buộc cấu trúc nội bộ cụ thể.
- **“Một speculation barrier sửa được mọi side-channel.”** Biện pháp cần phù hợp với biến thể tấn công và kiến trúc CPU.

## 19. Quy trình lần theo một lệnh trong CPU out-of-order

Khi phân tích một đoạn lệnh, có thể làm theo trình tự:

1. Viết rõ thứ tự chương trình và các thanh ghi kiến trúc nguồn/đích.
2. Xác định RAW, WAR và WAW giữa các lệnh.
3. Theo dõi rename map trước và sau từng lệnh; ghi physical register nguồn/đích.
4. Đánh dấu lệnh nào đã có đủ toán hạng và đơn vị thực thi phù hợp.
5. Xác định thứ tự issue, execute và write-back có thể khác nhau ra sao.
6. Theo dõi entry ROB và chỉ retirement từ head.
7. Nếu có branch hoặc exception, xác định lệnh trẻ hơn nào bị squash và trạng thái nào cần phục hồi.
8. Phân biệt kết quả nội bộ trong physical register với trạng thái kiến trúc đã commit.

## Ghi nhớ

- Register renaming ánh xạ thanh ghi kiến trúc sang physical registers để cho phép nhiều phiên bản cùng tồn tại.
- Renaming loại bỏ WAR và WAW do tái sử dụng tên thanh ghi; RAW là phụ thuộc dữ liệu thật và vẫn cần chờ kết quả.
- Out-of-order execution cho phép lệnh ready chạy trước lệnh cũ đang chờ, khai thác instruction-level parallelism.
- ROB giữ lệnh theo thứ tự chương trình; lệnh có thể hoàn thành ngoài thứ tự nhưng chỉ retirement theo thứ tự.
- In-order retirement giúp duy trì trạng thái kiến trúc nhất quán và hỗ trợ precise exceptions.
- Branch prediction cho phép speculative execution; dự đoán sai khiến lệnh trẻ hơn bị squash và rename state được khôi phục.
- Load/store speculation cần theo dõi phụ thuộc bộ nhớ, store queue, load queue và replay khi cần.
- Precise exception không xóa mọi thay đổi vi kiến trúc; cache/predictor side-channel là một rủi ro bảo mật.
- Các cơ chế tăng ILP nhưng tiêu tốn diện tích, năng lượng và tài nguyên ROB/issue queue; hiệu quả phụ thuộc workload và độ chính xác dự đoán.
