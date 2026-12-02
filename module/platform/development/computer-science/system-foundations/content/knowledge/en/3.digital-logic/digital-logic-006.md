# Xung nhịp, độ trễ lan truyền và đường tới hạn

Mạch số đồng bộ dùng **xung nhịp (clock)** để phối hợp thời điểm các thanh ghi nhận dữ liệu. Giữa hai cạnh clock, tín hiệu đi qua các cổng logic và dây nối để tạo kết quả mới. Mỗi cổng và mỗi đoạn dây đều cần thời gian để tín hiệu ổn định. Nếu kết quả chưa tới kịp thanh ghi đích trước cạnh clock tiếp theo, mạch có thể ghi sai dữ liệu hoặc vi phạm yêu cầu timing.

Ba khái niệm liên quan chặt chẽ là:

- **Clock period:** khoảng thời gian giữa hai cạnh clock tương ứng liên tiếp; nghịch đảo của nó là tần số clock.
- **Propagation delay:** thời gian từ khi đầu vào của một phần tử thay đổi tới khi đầu ra phản ánh thay đổi đó.
- **Critical path (đường tới hạn):** đường truyền dữ liệu có độ trễ lớn nhất trong tập đường được kiểm tra; nó thường quyết định chu kỳ clock ngắn nhất mà thiết kế có thể đáp ứng.

Để hiểu giới hạn tốc độ của CPU và mạch tuần tự, cần xem cả độ trễ dữ liệu, thời gian thiết lập (setup), thời gian giữ (hold), độ lệch clock (skew), jitter và biến thiên vật lý của mạch.

## 1. Mạch tổ hợp, mạch tuần tự và vai trò của clock

**Mạch tổ hợp (combinational circuit)** tạo đầu ra từ giá trị đầu vào hiện tại. Ví dụ gồm AND, OR, XOR, MUX, bộ cộng và ALU. Mạch tổ hợp không tự lưu trạng thái giữa các lần thay đổi đầu vào.

**Mạch tuần tự (sequential circuit)** có phần tử lưu trữ như latch hoặc flip-flop. Đầu ra hoặc trạng thái kế tiếp phụ thuộc cả đầu vào hiện tại và trạng thái trước đó.

Trong thiết kế đồng bộ phổ biến, các flip-flop dùng chung một hệ thống clock. Một cạnh clock kích hoạt việc chốt dữ liệu ở đầu vào flip-flop. Giữa hai cạnh, dữ liệu truyền qua mạch tổ hợp để chuẩn bị cho lần chốt tiếp theo.

```mermaid
flowchart LR
    C[Clock] --> R1[Thanh ghi nguồn]
    R1 --> L[Mạch tổ hợp]
    L --> R2[Thanh ghi đích]
    C --> R2
    R2 --> N[Trạng thái ở chu kỳ kế tiếp]
```

Đường từ đầu ra thanh ghi nguồn, qua logic tổ hợp, tới đầu vào thanh ghi đích được gọi là **register-to-register path**. Đây là loại đường cơ bản để phân tích timing trong một datapath đồng bộ.

## 2. Clock period và clock frequency

**Clock period** ký hiệu \(T_{clk}\), là khoảng thời gian giữa hai cạnh kích hoạt liên tiếp của clock. **Clock frequency** ký hiệu \(f\), là số chu kỳ trong một giây:

\[
f = \frac{1}{T_{clk}}
\qquad\qquad
T_{clk} = \frac{1}{f}
\]

Nếu chu kỳ là 1 nanosecond (ns), tần số tương ứng là 1 gigahertz (GHz). Nếu chu kỳ giảm còn 0,5 ns, tần số tăng lên 2 GHz.

| Clock period | Clock frequency |
| ---: | ---: |
| 10 ns | 100 MHz |
| 2 ns | 500 MHz |
| 1 ns | 1 GHz |
| 0,5 ns | 2 GHz |
| 0,25 ns | 4 GHz |

Clock period không phải độ rộng mức cao của xung. Với clock duty cycle 50%, mức cao và mức thấp mỗi mức kéo dài khoảng một nửa chu kỳ. Đối với đường register-to-register kích hoạt ở cạnh lên, điều quan trọng thường là khoảng cách giữa các cạnh lên liên tiếp.

Tăng tần số đồng nghĩa giảm thời gian cho dữ liệu đi qua logic giữa hai cạnh. Vì vậy, không thể tùy ý tăng clock nếu mạch chưa đáp ứng timing.

## 3. Propagation delay là gì?

**Propagation delay** là thời gian cần để thay đổi ở đầu vào truyền tới đầu ra của một phần tử. Với một cổng logic, độ trễ phụ thuộc loại cổng, tải điện dung, độ dốc tín hiệu đầu vào, điện áp, nhiệt độ và công nghệ chế tạo.

Trong datasheet hoặc thư viện cell, thường gặp hai thông số:

- **\(t_{PLH}\):** độ trễ khi đầu ra chuyển từ mức thấp (Low) sang mức cao (High).
- **\(t_{PHL}\):** độ trễ khi đầu ra chuyển từ mức cao (High) sang mức thấp (Low).

Hai chiều chuyển mức có thể không có cùng độ trễ. Để phân tích timing, công cụ thường dùng giá trị min/max phù hợp với điều kiện và chuyển mức của đường tín hiệu.

### Độ trễ của một đường logic

Nếu tín hiệu đi qua nhiều phần tử nối tiếp, độ trễ đường đi gần bằng tổng độ trễ của các phần tử và dây nối trên đường đó:

\[
t_{path} \approx \sum_{i=1}^{k} t_{gate,i} +
\sum_{j=1}^{m} t_{wire,j}
\]

Đây là mô hình cộng độ trễ đơn giản. Trong mạch thật, thời gian còn phụ thuộc tải, slew, fanout, coupling, hiệu ứng vật lý và cách thư viện đặc trưng hóa cell.

Ví dụ, một đường đi qua cổng AND, MUX và cổng XOR có thể có độ trễ lớn hơn đường chỉ qua một MUX. Tuy nhiên, số lượng cổng không phải yếu tố duy nhất: một dây dài hoặc một cổng phải điều khiển nhiều tải cũng có thể làm đường chậm đáng kể.

### Contamination delay và minimum delay

Ngoài độ trễ lớn nhất, timing còn cần biết thời gian sớm nhất tín hiệu có thể bắt đầu thay đổi ở đầu ra. **Contamination delay** thường biểu diễn độ trễ tối thiểu từ khi đầu vào thay đổi tới khi đầu ra có thể bắt đầu thay đổi.

- Maximum propagation delay dùng để kiểm tra dữ liệu có đến đủ sớm cho setup hay không.
- Minimum/contamination delay dùng để kiểm tra dữ liệu mới có đến quá sớm, vi phạm hold hay không.

Một đường logic tốt cho setup chưa chắc tốt cho hold. Đường rất ngắn có thể giúp setup nhưng lại cần kiểm tra hold kỹ hơn.

## 4. Đường register-to-register và các thành phần thời gian

Xét một flip-flop nguồn truyền dữ liệu qua mạch tổ hợp tới flip-flop đích:

```mermaid
flowchart LR
    C1[Clock edge] --> F1[Flip-flop nguồn]
    F1 -->|Clock-to-Q delay| Q[Q output]
    Q --> G1[Cổng logic 1]
    G1 --> G2[MUX / cổng logic tiếp theo]
    G2 --> D[D input]
    D --> F2[Flip-flop đích]
    C2[Clock edge kế tiếp] --> F2
```

Các thành phần thời gian quan trọng:

- **Clock-to-Q delay (\(t_{CQ}\)):** thời gian từ cạnh clock tác động tại flip-flop nguồn tới khi đầu ra Q ổn định.
- **Combinational delay (\(t_{comb}\)):** thời gian dữ liệu truyền qua các cổng logic và dây nối.
- **Setup time (\(t_{setup}\)):** khoảng thời gian dữ liệu phải ổn định trước cạnh clock chốt ở flip-flop đích.
- **Hold time (\(t_{hold}\)):** khoảng thời gian dữ liệu phải tiếp tục ổn định sau cạnh clock chốt.
- **Clock skew:** chênh lệch thời điểm cạnh clock tới các phần tử khác nhau.
- **Clock uncertainty:** phần dự phòng cho jitter và các biến thiên thời gian clock theo mô hình timing.

Đối với kiểm tra setup, dùng độ trễ lớn nhất của đường dữ liệu. Đối với kiểm tra hold, dùng độ trễ nhỏ nhất.

## 5. Setup time và setup violation

Flip-flop đích cần đầu vào D ổn định một khoảng thời gian trước cạnh clock chốt. Khoảng thời gian đó là **setup time**. Nếu dữ liệu đến quá muộn, flip-flop có thể không chốt đúng giá trị hoặc có nguy cơ metastability.

Trong mô hình một đường register-to-register, cùng clock, không xét skew và uncertainty, điều kiện setup cơ bản là:

\[
t_{CQ,max} + t_{comb,max} + t_{setup} \leq T_{clk}
\]

Do đó chu kỳ clock phải đủ dài để bao phủ clock-to-Q, độ trễ logic lớn nhất và setup time của thanh ghi đích.

### Ví dụ setup đơn giản

Giả sử:

- \(t_{CQ,max} = 0,12\,ns\).
- \(t_{comb,max} = 0,48\,ns\).
- \(t_{setup} = 0,10\,ns\).

Khi chưa tính skew và uncertainty:

\[
T_{clk,min} = 0,12 + 0,48 + 0,10 = 0,70\,ns
\]

Tần số tối đa lý tưởng theo đường này xấp xỉ:

\[
f_{max} = \frac{1}{0,70\,ns} \approx 1,43\,GHz
\]

Đây là giới hạn lý tưởng của một đường theo các số giả định, chưa bao gồm các đường khác, clock uncertainty, skew, margin và giới hạn công nghệ.

## 6. Hold time và hold violation

Setup kiểm tra dữ liệu đến có đủ sớm trước cạnh clock kế tiếp hay không. **Hold** kiểm tra dữ liệu cũ có được giữ đủ lâu sau cạnh clock hiện tại hay không.

Sau cạnh clock chốt, flip-flop đích vẫn cần dữ liệu đầu vào ổn định trong khoảng \(t_{hold}\). Nếu dữ liệu mới từ flip-flop nguồn truyền tới quá nhanh và thay đổi đầu vào D trong khoảng này, có thể xảy ra **hold violation**.

Trong mô hình cùng clock, chưa xét skew và uncertainty, điều kiện hold cơ bản là:

\[
t_{CQ,min} + t_{comb,min} \geq t_{hold}
\]

Khác với setup, giảm clock frequency không trực tiếp sửa hold violation vì điều kiện hold liên quan tới cùng cạnh clock, không phải khoảng thời gian tới cạnh kế tiếp.

### Ví dụ hold đơn giản

Giả sử:

- \(t_{CQ,min} = 0,06\,ns\).
- \(t_{comb,min} = 0,04\,ns\).
- \(t_{hold} = 0,03\,ns\).

Thời gian dữ liệu mới sớm nhất tới đầu vào D là:

\[
0,06 + 0,04 = 0,10\,ns
\]

Vì \(0,10\,ns \geq 0,03\,ns\), đường này đáp ứng hold trong mô hình đơn giản. Nếu đường dữ liệu ngắn hơn tới mức tổng delay min nhỏ hơn hold time, thiết kế cần sửa đường min-delay.

### Cách sửa hold violation

Các công cụ triển khai vật lý có thể chèn buffer hoặc delay cell vào đường dữ liệu để tăng minimum delay. Việc thêm delay phải được kiểm tra lại setup vì nó cũng làm đường dữ liệu chậm hơn. Sửa hold vì thế cần xem đồng thời cả hai loại timing.

## 7. Clock skew và clock uncertainty

Clock tới các flip-flop không nhất thiết cùng một thời điểm. **Clock skew** là chênh lệch thời gian đến giữa clock của thanh ghi đích và thanh ghi nguồn.

Quy ước trong phần này:

\[
t_{skew} = t_{capture} - t_{launch}
\]

- **Positive skew:** clock tới thanh ghi đích muộn hơn thanh ghi nguồn.
- **Negative skew:** clock tới thanh ghi đích sớm hơn thanh ghi nguồn.

Positive skew thường cho thêm thời gian cho setup vì cạnh capture tới muộn hơn, nhưng làm điều kiện hold khó hơn. Negative skew thường làm setup khó hơn nhưng có thể giúp hold.

**Clock uncertainty** là phần dự phòng cho những biến động hoặc sai số của thời điểm clock, chẳng hạn jitter, sai số mô hình, biến thiên giữa các chu kỳ hoặc margin thiết kế. Công cụ STA có thể áp dụng uncertainty riêng cho setup và hold.

### Công thức timing có skew

Với quy ước skew ở trên, kiểm tra setup cho một đường cùng clock có thể viết:

\[
t_{CQ,max} + t_{comb,max} + t_{setup} +
t_{uncertainty,setup} \leq T_{clk} + t_{skew}
\]

Hay:

\[
T_{clk} \geq t_{CQ,max} + t_{comb,max} + t_{setup} +
t_{uncertainty,setup} - t_{skew}
\]

Kiểm tra hold tương ứng có dạng:

\[
t_{CQ,min} + t_{comb,min} \geq t_{hold} +
t_{uncertainty,hold} + t_{skew}
\]

Các công thức này là mô hình cơ bản cho đường register-to-register cùng clock. Thiết kế thật có thể có clock latency, generated clock, multicycle path, input/output delay, clock domain crossing và các ràng buộc khác; cần dùng đúng mô hình của công cụ STA.

### Ví dụ ảnh hưởng của skew

Nếu clock tới thanh ghi đích muộn hơn 0,05 ns, đường có thêm khoảng 0,05 ns cho setup theo mô hình trên. Nhưng hold cũng phải giữ dữ liệu cũ lâu hơn 0,05 ns. Do đó, không thể chỉ cố tình làm clock tới đích muộn để cải thiện setup mà bỏ qua hold.

## 8. Jitter và duty-cycle distortion

**Clock jitter** là biến thiên thời điểm cạnh clock so với vị trí lý tưởng. Jitter có thể đến từ nguồn clock, PLL, nhiễu nguồn, nhiễu xuyên âm hoặc các thành phần phân phối clock. Nó làm giảm khoảng thời gian timing có thể sử dụng và thường được tính vào clock uncertainty.

**Duty-cycle distortion** là sai lệch tỷ lệ thời gian clock ở mức cao và mức thấp so với mục tiêu. Với đường chỉ kích hoạt ở cạnh lên, duty cycle có thể ít ảnh hưởng tới setup chu kỳ đầy đủ, nhưng với mạch dùng cả cạnh lên và cạnh xuống hoặc mạch nhạy theo mức, độ rộng xung cao/thấp là yếu tố quan trọng.

Clock jitter và clock skew không giống nhau:

- Skew là chênh lệch thời điểm clock giữa các điểm nhận khác nhau.
- Jitter là biến thiên thời điểm cạnh clock theo thời gian so với vị trí lý tưởng.

Trong hệ thống thực, cả hai có thể cùng góp phần vào clock uncertainty.

## 9. Critical path là gì?

Trong một thiết kế đồng bộ, có nhiều đường dữ liệu từ thanh ghi nguồn tới thanh ghi đích. **Critical path** là đường có yêu cầu timing khắt khe nhất, thường là đường có tổng độ trễ dữ liệu lớn nhất sau khi xét clock, setup và các ràng buộc liên quan.

Ví dụ:

```mermaid
flowchart TD
    A[Register A] --> B[ALU: cộng]
    B --> C[MUX]
    C --> D[Register B]
    E[Register C] --> F[Logic đơn giản]
    F --> G[Register D]
    style A fill:#dbeafe,stroke:#2563eb
    style B fill:#fee2e2,stroke:#dc2626
    style C fill:#fee2e2,stroke:#dc2626
    style D fill:#dbeafe,stroke:#2563eb
```

Đường qua ALU và MUX có thể chậm hơn đường qua logic đơn giản. Nếu nó có slack nhỏ nhất hoặc âm, nó có thể là critical path cần tối ưu.

Critical path không nhất thiết là đường có nhiều cổng nhất. Một đường ít cổng nhưng có fanout lớn, tải điện dung cao hoặc dây nối dài có thể chậm hơn đường có nhiều cổng nhỏ.

### Critical path quyết định giới hạn clock

Trong mô hình đơn giản, chu kỳ clock phải đủ dài cho đường chậm nhất:

\[
T_{clk,min} \geq \max_{paths}(t_{CQ} + t_{comb} + t_{setup})
\]

Trong thiết kế thật, biểu thức còn phải tính skew, uncertainty, clock latency và các constraint khác. Nếu một đường yêu cầu 0,9 ns và đường khác chỉ yêu cầu 0,6 ns, chu kỳ clock phải đáp ứng đường 0,9 ns. Đường chậm nhất giới hạn tần số tối đa của miền clock đó.

## 10. Slack: còn dư hay đã vi phạm bao nhiêu?

**Slack** là chênh lệch giữa thời điểm yêu cầu và thời điểm dữ liệu thực tế đến. Slack dương nghĩa là đường đáp ứng yêu cầu với một khoảng dự phòng; slack bằng 0 là vừa sát giới hạn; slack âm nghĩa là timing violation.

Với setup:

\[
\text{Setup slack} = t_{required} - t_{arrival}
\]

Với hold:

\[
\text{Hold slack} = t_{arrival,min} - t_{required,min}
\]

Định nghĩa chi tiết `arrival` và `required` do công cụ STA tính từ clock path, data path và constraints. Cách nhìn chung vẫn là setup cần dữ liệu không đến quá muộn, hold cần dữ liệu không đến quá sớm.

Nếu setup slack âm, cần giảm độ trễ max của đường dữ liệu, tăng chu kỳ clock hoặc điều chỉnh kiến trúc/constraint nếu có cơ sở đúng. Nếu hold slack âm, cần tăng độ trễ min hoặc sửa clock skew và cấu trúc đường đi.

## 11. Những yếu tố làm đường dữ liệu chậm

### Số tầng logic

Mỗi tầng cổng thêm vào đường dữ liệu thường làm tăng tổng propagation delay. Một biểu thức có nhiều phép toán nối tiếp có thể tạo đường logic sâu.

### Fanout và tải điện dung

**Fanout** là số đầu vào hoặc tải mà một tín hiệu phải điều khiển. Fanout lớn thường làm tăng tải điện dung và có thể khiến cạnh tín hiệu chậm hơn. Công cụ tổng hợp hoặc triển khai vật lý có thể chèn buffer để phân phối tín hiệu.

### Độ dài dây nối và vị trí vật lý

Hai cell logic đặt xa nhau cần dây nối dài hơn. Điện trở và điện dung của dây tạo RC delay. Ở công nghệ hiện đại, wire delay có thể chiếm phần đáng kể, đôi khi lớn hơn độ trễ cổng.

### Slew và transition time

Slew mô tả tốc độ tín hiệu chuyển từ mức thấp sang mức cao hoặc ngược lại. Tín hiệu có cạnh chậm có thể làm tăng delay của cell tiếp theo và gây vấn đề về công suất hoặc độ tin cậy.

### Điện áp và nhiệt độ

Điện áp thấp hơn thường làm transistor chuyển mạch chậm hơn; nhiệt độ và biến thiên quy trình chế tạo cũng ảnh hưởng delay. Phân tích timing phải xét các corner PVT (Process, Voltage, Temperature) phù hợp.

## 12. Static Timing Analysis (STA)

**Static Timing Analysis (STA)** là phương pháp phân tích timing mà không cần mô phỏng mọi chuỗi vector đầu vào. Công cụ xây dựng timing graph từ netlist, thư viện cell, mô hình dây và constraints để tính arrival time, required time và slack cho các đường.

STA thường kiểm tra:

- Setup paths: dữ liệu có đến trước hạn hay không.
- Hold paths: dữ liệu có giữ đủ lâu sau cạnh capture hay không.
- Recovery/removal cho một số tín hiệu điều khiển bất đồng bộ.
- Pulse width và các kiểm tra clock liên quan khác.
- Các đường input-to-register, register-to-output và register-to-register theo constraint.

Các đầu vào quan trọng của STA:

- **Netlist:** kết nối logic sau tổng hợp hoặc triển khai.
- **Liberty timing library:** delay, setup/hold, transition và đặc tính cell theo điều kiện.
- **Parasitics:** điện trở/điện dung ước lượng hoặc trích xuất của dây nối.
- **Clock constraints:** clock period, waveform, latency, uncertainty và quan hệ giữa các clock.
- **I/O constraints:** thời điểm dữ liệu vào/ra so với clock ngoài.
- **Exceptions:** multicycle path, false path và các ngoại lệ có cơ sở thiết kế.

STA không tự biết ý định chức năng của mọi đường. Nếu constraint sai hoặc đánh dấu false path không đúng, báo cáo có thể trông sạch nhưng mạch vẫn hoạt động sai. Ràng buộc phải phản ánh đúng giao thức và kiến trúc thiết kế.

## 13. Pipelining để giảm độ trễ mỗi stage

Nếu một đường logic quá dài, có thể chia công việc thành nhiều **pipeline stage** và đặt thanh ghi giữa các stage. Mỗi stage chỉ cần hoàn thành một phần logic trong một chu kỳ.

```mermaid
flowchart LR
    I[Input] --> S1[Stage 1 logic]
    S1 --> R1[Pipeline register]
    R1 --> S2[Stage 2 logic]
    S2 --> R2[Pipeline register]
    R2 --> S3[Stage 3 logic]
    S3 --> O[Output]
    CLK[Clock] -.-> R1
    CLK -.-> R2
```

Pipelining có thể tăng throughput vì nhiều dữ liệu ở các stage khác nhau được xử lý đồng thời. Tuy nhiên, nó làm tăng số chu kỳ từ đầu vào tới đầu ra (latency theo chu kỳ), thêm diện tích thanh ghi, clock power và độ phức tạp điều khiển. Branch, hazard và forwarding trong CPU cũng cần được xử lý.

### Ví dụ chia một đường dài thành ba stage

Giả sử đường logic không pipeline có tổng độ trễ tổ hợp 1,2 ns. Nếu chia đều thành ba stage, mỗi stage có khoảng 0,4 ns logic. Chu kỳ mới không phải 0,4 ns chính xác vì còn clock-to-Q, setup, skew, uncertainty và overhead thanh ghi. Tuy vậy, đường dài ban đầu được chia thành các đường ngắn hơn, cho phép tăng clock frequency nếu các stage cân bằng.

Stage chậm nhất quyết định chu kỳ clock. Nếu delay stage lần lượt là 0,3 ns, 0,4 ns và 0,7 ns, chu kỳ vẫn phải đáp ứng stage 0,7 ns cộng overhead. Vì vậy, pipeline cần phân chia công việc tương đối cân bằng.

## 14. Clock domain crossing (CDC)

Hai khối logic có thể dùng hai clock khác tần số hoặc không có quan hệ pha xác định. Khi tín hiệu đi từ miền clock này sang miền clock khác, đó là **Clock Domain Crossing (CDC)**.

Nếu một tín hiệu bất đồng bộ thay đổi gần cạnh clock của miền nhận, flip-flop có thể rơi vào trạng thái **metastability**: đầu ra không nhanh chóng ổn định về 0 hoặc 1 theo thời gian dự kiến. Metastability không thể loại bỏ tuyệt đối trong phần cứng số; thiết kế chỉ có thể giảm xác suất nó lan tới logic tiếp theo.

Với một tín hiệu điều khiển đơn bit thay đổi chậm, có thể dùng synchronizer gồm hai flip-flop nối tiếp trong miền clock nhận. Flip-flop thứ nhất có thể metastable; flip-flop thứ hai cho thêm thời gian để tín hiệu ổn định trước khi logic sử dụng.

Với bus nhiều bit hoặc dữ liệu có thể thay đổi liên tục, không thể đơn giản đặt hai flip-flop độc lập cho từng bit rồi giả định toàn bộ bus được đồng bộ nhất quán. Có thể dùng handshake, asynchronous FIFO hoặc mã hóa Gray tùy loại tín hiệu.

CDC là vấn đề khác với setup/hold của một đường đồng bộ cùng clock, nhưng cũng liên quan tới thời điểm tín hiệu và khả năng chốt dữ liệu ổn định.

## 15. Phân biệt delay, latency và throughput

Ba khái niệm thường bị dùng lẫn:

- **Propagation delay:** thời gian tín hiệu truyền qua một phần tử hoặc một đường mạch.
- **Latency:** thời gian từ khi một thao tác/đầu vào bắt đầu tới khi kết quả tương ứng có thể được quan sát. Trong pipeline, latency có thể gồm nhiều chu kỳ.
- **Throughput:** số kết quả hoặc tác vụ hoàn thành trong một đơn vị thời gian.

Một pipeline sâu có thể có latency nhiều chu kỳ nhưng throughput cao: sau khi pipeline đầy, mỗi chu kỳ có thể đưa ra một kết quả. Ngược lại, một đơn vị thực thi không pipeline có latency thấp hơn nhưng chỉ nhận tác vụ mới sau khi tác vụ cũ hoàn tất.

Tăng clock frequency có thể giảm thời gian mỗi chu kỳ, nhưng không nhất thiết tăng throughput nếu pipeline bị stall thường xuyên hoặc tài nguyên thực thi không thể nhận dữ liệu mỗi chu kỳ.

## 16. Quy trình tìm và cải thiện critical path

Khi báo cáo timing cho thấy một đường có slack thấp hoặc âm, có thể làm theo quy trình:

1. Xác định clock domain, clock period và constraint đang áp dụng.
2. Đọc startpoint và endpoint của đường timing.
3. Xem các cell và net trên đường, bao gồm delay max/min, slew, fanout và tải.
4. Kiểm tra đường có bị ràng buộc sai, thiếu clock hoặc thiếu I/O delay hay không.
5. Xác định bottleneck là logic depth, fanout, wire delay, placement hay clock skew.
6. Cân nhắc tái cấu trúc logic, giảm tầng cổng, chia pipeline, nhân bản logic hoặc cải thiện placement/buffering.
7. Chạy lại setup và hold sau thay đổi; cải thiện một loại timing có thể làm loại còn lại xấu đi.
8. Kiểm tra lại công suất, diện tích, chức năng và các corner PVT cần hỗ trợ.

Không nên sửa timing bằng cách nới clock constraint hoặc khai báo false path nếu không có cơ sở kiến trúc. Điều đó chỉ che báo cáo chứ không làm mạch chạy đúng hơn.

## 17. Ví dụ tính chu kỳ tối thiểu có skew và uncertainty

Giả sử một đường register-to-register có:

- \(t_{CQ,max}=0,12\,ns\).
- \(t_{comb,max}=0,48\,ns\).
- \(t_{setup}=0,10\,ns\).
- Setup uncertainty \(=0,05\,ns\).
- Positive skew \(t_{skew}=0,02\,ns\) (clock tới capture muộn hơn launch).

Điều kiện setup:

\[
T_{clk} \geq 0,12 + 0,48 + 0,10 + 0,05 - 0,02
\]

\[
T_{clk,min} \geq 0,73\,ns
\]

Tần số tối đa lý tưởng theo đường này là:

\[
f_{max} \approx \frac{1}{0,73\,ns} \approx 1,37\,GHz
\]

Đây vẫn là ví dụ đơn giản. Thiết kế thật cần xét tất cả đường trong clock domain, clock tree, corner PVT, clock uncertainty, margin và các exception hợp lệ.

Với hold, giả sử \(t_{CQ,min}=0,06\,ns\), \(t_{comb,min}=0,04\,ns\), \(t_{hold}=0,03\,ns\), hold uncertainty \(=0,01\,ns\), skew \(=0,02\,ns\):

\[
0,06 + 0,04 = 0,10\,ns
\]

\[
0,03 + 0,01 + 0,02 = 0,06\,ns
\]

Hold slack trong mô hình này là \(0,10 - 0,06 = 0,04\,ns\), nên đường đáp ứng hold. Positive skew đã làm yêu cầu hold tăng thêm 0,02 ns.

## 18. Những hiểu nhầm thường gặp

- **“Clock càng nhanh thì CPU luôn chạy nhanh hơn.”** Tăng tần số chỉ có ích khi đường dữ liệu đáp ứng timing và kiến trúc không bị giới hạn bởi memory, branch, I/O hoặc các yếu tố khác.
- **“Critical path là đường có nhiều cổng nhất.”** Độ trễ còn phụ thuộc cell, fanout, dây nối, tải và clock constraint.
- **“Chỉ cần kiểm tra setup.”** Đường quá ngắn có thể vi phạm hold; cần kiểm tra cả max-delay và min-delay.
- **“Giảm clock frequency sẽ sửa mọi timing violation.”** Nó có thể giúp setup nhưng không trực tiếp sửa hold violation cùng cạnh.
- **“Skew luôn xấu.”** Skew có thể giúp setup hoặc hold tùy dấu, nhưng làm một phía tốt hơn có thể khiến phía kia khó hơn.
- **“Propagation delay chỉ do cổng logic.”** Dây nối, tải điện dung, slew, placement và điều kiện PVT cũng ảnh hưởng.
- **“Pipeline làm latency giảm.”** Pipeline thường giảm logic mỗi stage và tăng throughput; latency tính theo số stage có thể tăng.
- **“Hai miền clock khác nhau chỉ cần nối dây.”** CDC có nguy cơ metastability và cần synchronizer hoặc giao thức truyền dữ liệu phù hợp.

## Ghi nhớ

- Clock period là thời gian giữa hai cạnh clock tương ứng; clock frequency bằng nghịch đảo của period.
- Propagation delay là thời gian tín hiệu truyền qua cell và dây; timing cần xét cả maximum delay lẫn minimum delay.
- Setup yêu cầu dữ liệu đến đủ sớm trước cạnh capture; hold yêu cầu dữ liệu cũ được giữ đủ lâu sau cạnh capture.
- Clock skew là chênh lệch thời điểm clock tới launch và capture; positive capture skew thường giúp setup nhưng làm hold khó hơn.
- Jitter là biến thiên thời điểm cạnh clock theo thời gian và thường được tính vào clock uncertainty.
- Critical path là đường có timing khắt khe nhất và thường giới hạn clock period; slack âm biểu thị timing violation.
- Fanout, wire delay, logic depth, slew và corner PVT đều có thể làm đường dữ liệu chậm.
- STA dùng netlist, timing library, parasitics và constraints để kiểm tra setup/hold cùng các đường liên quan.
- Pipelining chia logic thành nhiều stage để tăng khả năng đạt clock và throughput; stage chậm nhất vẫn quyết định chu kỳ.
- CDC cần xử lý metastability bằng synchronizer, handshake, asynchronous FIFO hoặc kỹ thuật phù hợp với loại dữ liệu.
