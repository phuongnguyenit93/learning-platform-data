# Pipeline và sự khác nhau giữa độ trễ với thông lượng

## Vì sao CPU cần pipeline?

CPU thực thi chương trình bằng cách lấy chỉ thị, giải mã, đọc toán hạng, thực hiện phép toán và ghi kết quả. Nếu một chỉ thị phải hoàn thành toàn bộ các bước rồi CPU mới bắt đầu chỉ thị tiếp theo, nhiều bộ phận của CPU sẽ phải chờ dù chúng có thể hoạt động độc lập ở những thời điểm khác nhau.

**Pipeline (đường ống xử lý)** là kỹ thuật chia quá trình thực thi thành nhiều giai đoạn. Mỗi giai đoạn đảm nhiệm một phần công việc; các giai đoạn khác nhau có thể xử lý những chỉ thị khác nhau cùng lúc. Khi một chỉ thị chuyển sang giai đoạn kế tiếp, giai đoạn trước có thể bắt đầu xử lý chỉ thị tiếp theo.

Pipeline khai thác sự chồng lấp theo thời gian (*temporal overlap*). Nó giúp CPU hoàn tất nhiều chỉ thị hơn trong một khoảng thời gian sau khi đường ống đã được lấp đầy. Tuy nhiên, mỗi chỉ thị vẫn phải đi qua các giai đoạn cần thiết. Vì thế, cần phân biệt hai thước đo:

- **Độ trễ (latency):** thời gian từ khi một công việc bắt đầu đến khi công việc đó hoàn tất.
- **Thông lượng (throughput):** số lượng công việc hoàn tất trong một đơn vị thời gian.

Một pipeline có thể tăng thông lượng rõ rệt mà không làm giảm đáng kể độ trễ của một chỉ thị riêng lẻ. Đây là điểm cốt lõi để hiểu các thiết kế CPU hiện đại và cách đánh giá hiệu năng của chúng.

Trong module COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS, chủ đề này kết nối tổ chức bộ xử lý với CPU, bộ nhớ, trình biên dịch và hệ điều hành. Trình biên dịch có thể sắp xếp chỉ thị để khai thác mức song song phù hợp; hệ thống bộ nhớ ảnh hưởng thời gian chờ của từng giai đoạn; còn hệ điều hành chia sẻ CPU giữa các luồng thực thi.

## Pipeline là gì?

Hãy hình dung một dây chuyền lắp ráp. Một sản phẩm cần trải qua các công đoạn cắt, lắp, kiểm tra và đóng gói. Nếu mỗi sản phẩm phải hoàn thành toàn bộ dây chuyền trước khi sản phẩm tiếp theo bắt đầu, phần lớn công đoạn sẽ có lúc nhàn rỗi. Nếu các công đoạn làm việc đồng thời trên những sản phẩm khác nhau, dây chuyền có thể hoàn tất sản phẩm đều đặn hơn.

Pipeline của CPU hoạt động theo ý tưởng tương tự. Một chỉ thị được chia thành các giai đoạn xử lý; tại một thời điểm, mỗi giai đoạn có thể đang xử lý một chỉ thị khác nhau. Các giá trị trung gian và tín hiệu điều khiển được lưu trong **thanh ghi pipeline** giữa các giai đoạn để giai đoạn sau tiếp tục công việc ở chu kỳ kế tiếp.

### Pipeline năm giai đoạn minh họa

Một mô hình giáo khoa phổ biến chia việc thực thi chỉ thị thành năm giai đoạn:

| Ký hiệu | Giai đoạn | Công việc chính |
|---|---|---|
| IF | Instruction Fetch | Lấy mã chỉ thị từ cache hoặc hệ thống bộ nhớ và cập nhật địa chỉ chỉ thị |
| ID | Instruction Decode / Register Read | Giải mã chỉ thị, xác định toán hạng và đọc thanh ghi |
| EX | Execute / Address Calculation | Thực hiện phép toán ALU, tính địa chỉ hiệu dụng hoặc đánh giá điều kiện rẽ nhánh |
| MEM | Memory Access | Đọc hoặc ghi dữ liệu qua hệ thống bộ nhớ nếu chỉ thị cần |
| WB | Write Back | Ghi kết quả về thanh ghi đích nếu chỉ thị tạo ra kết quả cần ghi |

~~~mermaid
flowchart LR
    IF["IF<br/>Lấy chỉ thị"] --> R1[("Thanh ghi pipeline")]
    R1 --> ID["ID<br/>Giải mã và đọc thanh ghi"]
    ID --> R2[("Thanh ghi pipeline")]
    R2 --> EX["EX<br/>ALU / Tính địa chỉ"]
    EX --> R3[("Thanh ghi pipeline")]
    R3 --> MEM["MEM<br/>Truy cập bộ nhớ"]
    MEM --> R4[("Thanh ghi pipeline")]
    R4 --> WB["WB<br/>Ghi kết quả"]
~~~

Đây là mô hình minh họa, không phải cấu trúc bắt buộc của mọi CPU. Bộ xử lý thực tế có thể có ít hoặc nhiều giai đoạn hơn, tách một giai đoạn thành nhiều phần, gộp một số công việc hoặc dùng các đường thực thi riêng cho số nguyên, dấu phẩy động, vector và truy cập bộ nhớ.

Không phải mọi chỉ thị đều sử dụng tất cả giai đoạn theo cùng cách. Ví dụ, một chỉ thị cộng hai thanh ghi có thể không cần đọc dữ liệu từ RAM ở giai đoạn MEM; một chỉ thị tải dữ liệu cần truy cập bộ nhớ; một chỉ thị rẽ nhánh có thể cần xác định địa chỉ đích và điều kiện nhảy. Tuy vậy, trong pipeline đơn giản, các chỉ thị vẫn đi qua các vị trí giai đoạn tương ứng, có thể với một số vị trí không thực hiện công việc hữu ích.

### Các chỉ thị chồng lấp như thế nào?

Giả sử có bốn chỉ thị độc lập và pipeline gồm năm giai đoạn. Bảng dưới đây biểu diễn một pipeline lý tưởng, mỗi giai đoạn mất một chu kỳ và không có xung đột hay thời gian chờ.

| Chỉ thị / Chu kỳ | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| I1 | IF | ID | EX | MEM | WB |  |  |  |
| I2 |  | IF | ID | EX | MEM | WB |  |  |
| I3 |  |  | IF | ID | EX | MEM | WB |  |
| I4 |  |  |  | IF | ID | EX | MEM | WB |

Ở chu kỳ thứ nhất, chỉ thị I1 ở giai đoạn IF. Sang chu kỳ thứ hai, I1 chuyển sang ID trong khi I2 bắt đầu IF. Từ chu kỳ thứ năm, pipeline đã có đủ chỉ thị ở các giai đoạn; mỗi chu kỳ tiếp theo có thể hoàn tất một chỉ thị và tiếp nhận chỉ thị mới.

Cần chú ý rằng tại chu kỳ thứ năm, CPU không hoàn tất năm chỉ thị. Nó hoàn tất chỉ thị đầu tiên, còn bốn chỉ thị khác vẫn đang ở những giai đoạn khác nhau. Sau khi pipeline đầy, nhịp hoàn tất lý tưởng là một chỉ thị mỗi chu kỳ đối với pipeline đơn phát hành (*single-issue*).

## Độ trễ và thông lượng: hai thước đo khác nhau

### Độ trễ (latency)

Độ trễ của một chỉ thị là khoảng thời gian từ khi chỉ thị bắt đầu được xử lý cho đến khi kết quả của nó hoàn tất theo điểm đo đã chọn. Trong pipeline năm giai đoạn, nếu mỗi giai đoạn cần một chu kỳ và không có stall, một chỉ thị cần đi qua năm chu kỳ để tới WB.

Nếu chu kỳ xung nhịp dài 1 ns, độ trễ pipeline của chỉ thị trong mô hình này xấp xỉ 5 ns. Độ trễ này không có nghĩa là CPU phải chờ 5 ns mới bắt đầu chỉ thị kế tiếp: chỉ thị sau có thể bắt đầu ở chu kỳ thứ hai.

Độ trễ có thể được đo theo nhiều phạm vi:

- **Độ trễ chỉ thị:** từ khi chỉ thị được đưa vào pipeline đến khi kết quả sẵn sàng.
- **Độ trễ phép toán:** thời gian từ lúc toán hạng đầu vào sẵn sàng đến lúc kết quả của phép toán sẵn sàng. Phép toán khác nhau có thể có độ trễ khác nhau.
- **Độ trễ phụ thuộc:** thời gian một chỉ thị tiêu thụ phải chờ kết quả của chỉ thị tạo ra dữ liệu.
- **Độ trễ chương trình hoặc yêu cầu:** thời gian từ khi một tác vụ bắt đầu đến khi hoàn tất toàn bộ công việc ở cấp ứng dụng.

Khi so sánh hai CPU, cần xác định đang nói về độ trễ nào. Độ trễ một phép cộng số nguyên không thể thay thế cho độ trễ truy cập RAM hoặc thời gian hoàn tất một yêu cầu mạng.

### Thông lượng (throughput)

Thông lượng đo số công việc hoàn tất trong một đơn vị thời gian. Với pipeline đơn phát hành lý tưởng, sau giai đoạn lấp đầy, CPU có thể hoàn tất một chỉ thị mỗi chu kỳ.

Nếu chu kỳ xung nhịp là 1 ns, thông lượng lý tưởng sau khi pipeline đầy là:

\[
\text{Throughput} = \frac{1\ \text{instruction}}{1\ \text{ns}}
= 10^9\ \text{instructions/second}
\]

Đây là thông lượng chỉ thị của mô hình giả định, không phải con số hiệu năng thực tế của một CPU cụ thể. CPU thực tế có thể bị giới hạn bởi phụ thuộc dữ liệu, cache miss, rẽ nhánh, tài nguyên thực thi và nhiều yếu tố khác.

Thông lượng có thể được đo ở nhiều cấp:

- chỉ thị hoàn tất mỗi giây;
- phép toán số học hoàn tất mỗi giây;
- byte truyền hoặc xử lý mỗi giây;
- yêu cầu ứng dụng hoàn tất mỗi giây.

Hai hệ thống có thể có cùng thông lượng nhưng độ trễ khác nhau. Ngược lại, một hệ thống có độ trễ cho từng tác vụ thấp vẫn có thể có thông lượng thấp nếu chỉ xử lý được ít tác vụ đồng thời.

### So sánh trực quan

~~~mermaid
flowchart TD
    subgraph LAT["Độ trễ của một chỉ thị"]
        A["Bắt đầu I1"] --> B["IF"] --> C["ID"] --> D["EX"] --> E["MEM"] --> F["WB"] --> G["I1 hoàn tất"]
    end
    subgraph THR["Thông lượng sau khi pipeline đầy"]
        H["Chu kỳ n: I1 hoàn tất"]
        I["Chu kỳ n+1: I2 hoàn tất"]
        J["Chu kỳ n+2: I3 hoàn tất"]
        H --> I --> J
    end
~~~

Độ trễ nhìn vào hành trình của một chỉ thị. Thông lượng nhìn vào nhịp hoàn tất của nhiều chỉ thị trong một khoảng thời gian. Pipeline chủ yếu tăng khả năng chồng lấp để cải thiện thông lượng.

## Tính toán hiệu năng của pipeline

Để định lượng, xét pipeline có \(k\) giai đoạn. Gọi \(t_i\) là thời gian xử lý của giai đoạn thứ \(i\), và \(t_r\) là phần thời gian phụ trội do thanh ghi pipeline, thiết lập, truyền tín hiệu và các ràng buộc định thời.

Chu kỳ xung nhịp pipeline phải đủ dài để giai đoạn chậm nhất hoàn tất:

\[
T_{\text{cycle}} \geq \max(t_1,t_2,\ldots,t_k) + t_r
\]

Trong mô hình lý tưởng, giả sử các giai đoạn cân bằng, mỗi giai đoạn cần một chu kỳ, không có stall và pipeline xử lý một chỉ thị mỗi chu kỳ sau khi đầy:

- Một chỉ thị cần khoảng \(k\) chu kỳ để đi hết pipeline.
- \(N\) chỉ thị cần \(k + N - 1\) chu kỳ để hoàn tất toàn bộ.
- Thông lượng ổn định tối đa là một chỉ thị mỗi chu kỳ.

Thời gian hoàn tất \(N\) chỉ thị:

\[
T_{\text{pipeline}} = (k + N - 1)T_{\text{cycle}}
\]

Nếu không pipeline và một chỉ thị phải đi qua toàn bộ \(k\) giai đoạn tuần tự, với cùng độ dài giai đoạn lý tưởng \(T_{\text{cycle}}\), thời gian cho \(N\) chỉ thị là:

\[
T_{\text{non-pipeline}} = N \cdot k \cdot T_{\text{cycle}}
\]

Hệ số tăng tốc lý tưởng:

\[
S = \frac{T_{\text{non-pipeline}}}{T_{\text{pipeline}}}
= \frac{Nk}{N+k-1}
\]

Khi \(N\) rất lớn, hệ số này tiến gần \(k\). Điều đó cho thấy pipeline \(k\) giai đoạn có thể tiến gần mức tăng thông lượng \(k\) lần so với xử lý tuần tự trong mô hình lý tưởng. Trong thực tế, phần phụ trội của thanh ghi pipeline, sự mất cân bằng giữa các giai đoạn và các lần stall làm mức tăng tốc thấp hơn.

### Ví dụ số: pipeline năm giai đoạn

Giả sử một bộ xử lý có năm giai đoạn IF, ID, EX, MEM và WB. Mỗi giai đoạn cần một chu kỳ 1 ns. Bỏ qua mọi stall và chi phí phụ trội:

- Độ trễ của một chỉ thị: \(5 \times 1 = 5\) ns.
- Thông lượng ổn định: \(1 / 1 = 1\) tỷ chỉ thị mỗi giây.
- Với 8 chỉ thị, pipeline cần \(5 + 8 - 1 = 12\) chu kỳ, tương đương 12 ns.
- Nếu xử lý tuần tự, 8 chỉ thị cần \(8 \times 5 = 40\) chu kỳ, tương đương 40 ns.

\[
S = \frac{40}{12} \approx 3.33
\]

Pipeline hoàn tất cả chuỗi tám chỉ thị nhanh hơn khoảng 3,33 lần trong ví dụ lý tưởng. Tuy nhiên, độ trễ của chỉ thị đầu tiên vẫn là năm chu kỳ. Pipeline tăng nhịp hoàn tất của cả chuỗi; nó không làm chỉ thị đầu tiên đi qua năm giai đoạn chỉ trong một chu kỳ.

### Pipeline không nhất thiết làm giảm độ trễ

Nếu một công việc cần lần lượt năm bước, pipeline vẫn phải đưa công việc đó qua năm giai đoạn. Việc chia các bước thành những chu kỳ ngắn hơn có thể cho phép tăng tần số xung nhịp, nhưng một chỉ thị có thể cần nhiều chu kỳ hơn để hoàn tất. Chi phí thanh ghi pipeline và việc truyền dữ liệu giữa các giai đoạn cũng có thể làm độ trễ thực tế tăng.

Có thể xảy ra các tình huống sau:

- **Thông lượng tăng, độ trễ gần như giữ nguyên:** trường hợp thường gặp khi chia một đường xử lý dài thành nhiều giai đoạn cân bằng.
- **Thông lượng tăng, độ trễ tăng:** pipeline sâu hơn cho phép chu kỳ ngắn hơn nhưng một chỉ thị phải đi qua nhiều giai đoạn và thanh ghi hơn.
- **Thông lượng giảm do stall:** pipeline không thể đưa chỉ thị mới vào mỗi chu kỳ hoặc không thể hoàn tất chỉ thị theo nhịp lý tưởng.
- **Độ trễ giảm nhưng thông lượng không tăng tương ứng:** có thể xảy ra khi một phép toán được tối ưu riêng nhưng tài nguyên tổng thể hoặc khả năng tiếp nhận công việc không đổi.

Không nên kết luận một CPU nhanh hơn chỉ vì tần số xung nhịp cao hơn hoặc pipeline có nhiều giai đoạn hơn. Cần xem xét cả độ trễ, thông lượng, tập chỉ thị, workload và hiệu quả sử dụng tài nguyên.

## Pipeline hazard: điều gì làm đường ống phải chờ?

Trong pipeline lý tưởng, mỗi giai đoạn có thể nhận công việc mới mỗi chu kỳ. Nhưng các chỉ thị trong chương trình có phụ thuộc và dùng chung tài nguyên. Một tình huống ngăn pipeline tiến triển theo lịch lý tưởng được gọi là **hazard**.

Có ba nhóm hazard thường được dạy: cấu trúc, dữ liệu và điều khiển.

### 1. Structural hazard — xung đột tài nguyên phần cứng

Structural hazard xảy ra khi hai giai đoạn cần cùng một tài nguyên phần cứng trong cùng thời điểm nhưng tài nguyên đó không thể phục vụ cả hai.

Ví dụ, nếu CPU dùng một bộ nhớ duy nhất cho cả lấy chỉ thị ở IF và đọc dữ liệu ở MEM, một chỉ thị tải dữ liệu có thể tranh chấp cổng truy cập với chỉ thị khác đang cần lấy mã. Một thiết kế dùng cache chỉ thị và cache dữ liệu tách biệt có thể giảm loại xung đột này ở tầng cache gần CPU.

Các biện pháp thường gặp:

- nhân đôi hoặc tách tài nguyên, ví dụ dùng đường truy cập chỉ thị và dữ liệu riêng;
- thiết kế bộ nhớ hoặc cache có nhiều cổng truy cập;
- sắp xếp lịch thực thi để tránh xung đột khi có thể;
- chèn chu kỳ chờ (stall) nếu không thể giải quyết bằng phần cứng hoặc lịch.

Nhân đôi tài nguyên có thể tăng diện tích chip, điện năng và độ phức tạp. Vì vậy, kiến trúc sư phải cân bằng lợi ích thông lượng với chi phí phần cứng.

### 2. Data hazard — phụ thuộc dữ liệu

Data hazard xuất hiện khi một chỉ thị cần dữ liệu do chỉ thị khác tạo ra nhưng dữ liệu chưa sẵn sàng ở thời điểm cần dùng.

Ví dụ:

~~~asm
ADD R1, R2, R3    ; R1 = R2 + R3
SUB R4, R1, R5    ; cần dùng giá trị R1 vừa được tạo
~~~

Chỉ thị SUB phụ thuộc kết quả của ADD. Nếu SUB đọc R1 trước khi ADD ghi kết quả về thanh ghi, nó có thể dùng giá trị cũ.

Một số dạng phụ thuộc:

- **RAW (Read After Write):** chỉ thị sau đọc một giá trị trước khi chỉ thị trước ghi giá trị mới. Đây là phụ thuộc dữ liệu thật.
- **WAR (Write After Read):** chỉ thị sau ghi vào một vị trí trước khi chỉ thị trước đọc giá trị cũ.
- **WAW (Write After Write):** hai chỉ thị ghi cùng vị trí và thứ tự ghi có thể làm thay đổi kết quả cuối.

Trong pipeline đơn giản, phát hành theo thứ tự và ghi kết quả theo thứ tự, RAW thường là hazard chính được quan sát; WAR và WAW thường được tránh bởi cách tổ chức pipeline đó. Trong CPU phát hành/hoàn tất ngoài thứ tự, WAR và WAW có thể xuất hiện như phụ thuộc tên thanh ghi và được xử lý bằng đổi tên thanh ghi (register renaming).

**Forwarding / bypassing** chuyển trực tiếp kết quả từ một giai đoạn sau về giai đoạn cần toán hạng, thay vì chờ kết quả được ghi rồi đọc lại từ tập thanh ghi. Nhờ đó, nhiều phụ thuộc RAW có thể được xử lý mà không cần dừng pipeline.

~~~mermaid
flowchart LR
    A["ADD<br/>Tạo kết quả R1"] --> B["Đường forwarding"]
    B --> C["SUB<br/>Dùng R1 ở đầu vào ALU"]
    A -. "ghi thanh ghi khi đến WB" .-> D[("Tập thanh ghi")]
~~~

Forwarding không giải quyết được mọi phụ thuộc. Một ví dụ kinh điển là phụ thuộc ngay sau lệnh tải:

~~~asm
LOAD R1, [R2]     ; giá trị chỉ sẵn sàng sau khi đọc bộ nhớ
ADD  R3, R1, R4   ; cần R1 ngay ở giai đoạn EX
~~~

Nếu dữ liệu LOAD chỉ có sau giai đoạn MEM, toán hạng của ADD có thể chưa sẵn sàng đúng chu kỳ cần thiết. CPU phải chèn một hoặc nhiều bubble (khoảng trống trong pipeline), hoặc trì hoãn chỉ thị phụ thuộc. Số chu kỳ chờ cụ thể tùy pipeline, vị trí forwarding và độ trễ bộ nhớ.

### 3. Control hazard — phụ thuộc luồng điều khiển

Control hazard xảy ra khi CPU chưa biết chắc chỉ thị tiếp theo cần lấy là chỉ thị tuần tự hay địa chỉ đích của một nhánh rẽ.

Ví dụ:

~~~asm
CMP R1, R2
BEQ equal_label
ADD R3, R3, #1
equal_label:
~~~

Khi gặp nhánh có điều kiện, CPU cần biết kết quả so sánh để xác định có chuyển đến equal_label hay tiếp tục chỉ thị kế tiếp. Nếu CPU đã lấy các chỉ thị phía sau nhánh theo dự đoán sai, những chỉ thị đó không thuộc luồng thực thi đúng và cần bị loại bỏ khỏi pipeline.

Các kỹ thuật giảm ảnh hưởng của control hazard:

- **Giải quyết nhánh sớm:** tính điều kiện hoặc địa chỉ nhánh ở giai đoạn sớm hơn khi thiết kế cho phép.
- **Dự đoán nhánh (branch prediction):** dự đoán nhánh sẽ được lấy hay không và dự đoán địa chỉ đích.
- **Thực thi suy đoán (speculative execution):** tiếp tục xử lý các chỉ thị trên đường dự đoán trước khi biết chắc kết quả nhánh.
- **Flush pipeline:** loại bỏ các chỉ thị đang ở pipeline nhưng không còn hợp lệ, chẳng hạn chỉ thị được lấy theo dự đoán nhánh sai hoặc chỉ thị sau một ngoại lệ.
- **Lập lịch chỉ thị:** trình biên dịch hoặc phần cứng sắp xếp các chỉ thị độc lập vào khoảng thời gian hữu ích nếu ngữ nghĩa chương trình cho phép.

Dự đoán đúng giúp pipeline tiếp tục hoạt động mà ít bị gián đoạn. Dự đoán sai gây phạt nhánh (branch misprediction penalty): CPU phải bỏ công việc sai và nạp lại luồng chỉ thị đúng. Pipeline càng sâu, số giai đoạn có thể phải làm lại càng lớn, tùy vị trí giải quyết nhánh.

## Stall, bubble và flush

Ba thuật ngữ này thường xuất hiện khi mô tả hazard:

- **Stall:** tạm dừng một phần hoặc toàn bộ pipeline để chờ điều kiện cần thiết. Chỉ thị phía sau có thể bị giữ lại, không tiến lên giai đoạn tiếp theo.
- **Bubble:** một vị trí trống được đưa vào pipeline, tương đương một chu kỳ không có chỉ thị hữu ích ở giai đoạn đó. Bubble thường là kết quả của stall.
- **Flush:** loại bỏ các chỉ thị đang ở pipeline nhưng không còn hợp lệ, chẳng hạn chỉ thị được lấy theo dự đoán nhánh sai hoặc chỉ thị sau một ngoại lệ.

Ví dụ minh họa một bubble trong pipeline:

| Chu kỳ | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| LOAD | IF | ID | EX | MEM | WB |  |  |
| ADD phụ thuộc |  | IF | ID | ID (stall) | EX | MEM | WB |
| Chỉ thị tiếp theo |  |  | IF | chờ | IF | ID | EX |

Bảng chỉ mô tả một cách bố trí minh họa. Pipeline thực tế có thể giữ PC, đóng băng một số thanh ghi pipeline và chèn bubble ở các vị trí khác nhau tùy thiết kế.

## Các chỉ số liên quan đến hiệu năng CPU

Độ trễ và thông lượng không phải hai chỉ số duy nhất. Khi đánh giá CPU, cần kết hợp nhiều đại lượng:

| Chỉ số | Ý nghĩa | Cách hiểu |
|---|---|---|
| Clock frequency (tần số xung nhịp) | Số chu kỳ mỗi giây | Tần số cao làm chu kỳ ngắn hơn, nhưng không tự bảo đảm hiệu năng cao hơn |
| Clock period (chu kỳ xung nhịp) | Thời gian của một chu kỳ | Thường là nghịch đảo của tần số |
| CPI (Cycles Per Instruction) | Số chu kỳ trung bình cho mỗi chỉ thị | Phụ thuộc workload, pipeline, cache và hazard |
| IPC (Instructions Per Cycle) | Số chỉ thị hoàn tất trung bình mỗi chu kỳ | Thông lượng chỉ thị tính theo chu kỳ |
| Latency | Thời gian để một công việc hoàn tất | Cần xác định rõ điểm bắt đầu và kết thúc |
| Throughput | Số công việc hoàn tất mỗi giây | Phản ánh khả năng xử lý liên tục hoặc đồng thời |

Với một bộ xử lý và workload xác định, thời gian CPU thực thi thường được mô hình hóa:

\[
T_{\text{CPU}} = I \times CPI \times T_{\text{cycle}}
\]

Trong đó:

- \(I\) là số chỉ thị được thực thi;
- \(CPI\) là số chu kỳ trung bình trên mỗi chỉ thị;
- \(T_{\text{cycle}}\) là thời gian một chu kỳ.

Vì \(f = 1/T_{\text{cycle}}\), thông lượng chỉ thị trung bình có thể viết:

\[
\text{Instruction throughput} = \frac{f}{CPI}
= IPC \times f
\]

Với pipeline đơn phát hành lý tưởng, CPI tiến gần 1 khi có đủ chỉ thị độc lập và không có stall. Với CPU đa phát hành (superscalar), IPC có thể lớn hơn 1 vì CPU có thể hoàn tất nhiều chỉ thị trong một chu kỳ. Nhưng IPC thực tế phụ thuộc vào mức song song của chương trình và các giới hạn của phần cứng.

Một cách ước lượng CPI trong mô hình đơn giản:

\[
CPI_{\text{actual}} = CPI_{\text{base}} + CPI_{\text{stall}}
\]

Ở đây, \(CPI_{\text{base}}\) là chi phí cơ sở nếu không có stall; \(CPI_{\text{stall}}\) là số chu kỳ chờ trung bình quy đổi trên mỗi chỉ thị. Mô hình này hữu ích để phân tích tác động của cache miss, phụ thuộc dữ liệu và nhánh dự đoán sai, nhưng không thể mô tả đầy đủ mọi CPU ngoài thứ tự hoặc đa phát hành.

## Pipeline sâu, superscalar và thực thi ngoài thứ tự

Pipeline là cách chia công việc thành giai đoạn và chồng lấp các chỉ thị. Nó cần được phân biệt với một số kỹ thuật khác thường cùng xuất hiện trong CPU hiện đại.

### Pipeline sâu (deep pipeline)

Một pipeline sâu chia quá trình thực thi thành nhiều giai đoạn nhỏ hơn. Giai đoạn ngắn hơn có thể cho phép chu kỳ xung nhịp ngắn hơn và tăng tần số. Tuy nhiên:

- mỗi chỉ thị phải đi qua nhiều giai đoạn hơn;
- thanh ghi pipeline tăng diện tích và tiêu thụ điện năng;
- chi phí đồng bộ và truyền tín hiệu giữa giai đoạn tăng;
- nhánh dự đoán sai có thể làm mất nhiều công việc hơn;
- phụ thuộc dữ liệu và cache miss vẫn có thể gây stall.

Vì vậy, tăng số giai đoạn không đồng nghĩa thông lượng thực tế tăng tuyến tính. Độ sâu phù hợp phụ thuộc công nghệ chế tạo, thiết kế mạch, workload và mục tiêu năng lượng.

### Superscalar — đa phát hành

CPU superscalar có thể phát hành hoặc hoàn tất nhiều chỉ thị trong một chu kỳ bằng nhiều đơn vị thực thi. Ví dụ, trong một chu kỳ, CPU có thể thực hiện một phép cộng số nguyên và một phép tải dữ liệu nếu các chỉ thị độc lập và tài nguyên phù hợp sẵn sàng.

Pipeline đơn phát hành lý tưởng có thể đạt một chỉ thị mỗi chu kỳ sau khi đầy. CPU đa phát hành có thể đạt nhiều hơn một chỉ thị mỗi chu kỳ. Tuy nhiên, điều đó phụ thuộc số lượng chỉ thị độc lập, băng thông lấy/giải mã chỉ thị, số đơn vị thực thi và các phụ thuộc dữ liệu.

### Thực thi ngoài thứ tự (out-of-order execution)

CPU ngoài thứ tự có thể thực thi một chỉ thị đã sẵn sàng trước một chỉ thị đứng trước đang chờ dữ liệu, miễn là kết quả kiến trúc cuối cùng vẫn tuân theo ngữ nghĩa chương trình. Cơ chế này giúp tận dụng các đơn vị thực thi trong khi chờ cache hoặc dữ liệu phụ thuộc.

Để duy trì kết quả đúng, CPU thường dùng các cấu trúc như hàng đợi chỉ thị, bảng đổi tên thanh ghi, bộ lập lịch và bộ đệm hoàn tất (reorder buffer). Nhiều thiết kế hoàn tất kiến trúc theo thứ tự (in-order retirement/commit) để xử lý ngoại lệ và duy trì trạng thái chương trình nhất quán.

### SMT — đa luồng đồng thời

SMT (Simultaneous Multithreading) cho phép một lõi CPU khai thác chỉ thị từ nhiều luồng phần mềm để sử dụng các tài nguyên đang nhàn rỗi. SMT có thể cải thiện thông lượng tổng thể khi một luồng không sử dụng hết tài nguyên của lõi. Tuy nhiên, các luồng có thể tranh chấp cache, cổng phát hành và đơn vị thực thi. SMT không làm độ trễ của từng chỉ thị tự động giảm.

## Pipeline và tính cục bộ của bộ nhớ

Một pipeline có thể bị đình trệ khi giai đoạn cần dữ liệu từ bộ nhớ nhưng dữ liệu chưa sẵn sàng. Vì tốc độ CPU và độ trễ RAM chênh lệch đáng kể, cache có vai trò quan trọng đối với khả năng duy trì nhịp pipeline.

Khi dữ liệu có trong cache, thao tác tải có thể hoàn tất nhanh hơn và ít gây stall hơn. Khi cache miss, CPU phải chờ dữ liệu từ tầng bộ nhớ thấp hơn, trừ khi có thể thực thi các chỉ thị độc lập khác để che giấu độ trễ.

Hai dạng tính cục bộ thường được khai thác:

- **Tính cục bộ thời gian (temporal locality):** dữ liệu hoặc chỉ thị vừa được dùng có khả năng được dùng lại trong thời gian gần.
- **Tính cục bộ không gian (spatial locality):** dữ liệu hoặc chỉ thị ở gần vị trí vừa truy cập có khả năng sớm được dùng.

Ví dụ, duyệt mảng tuần tự thường khai thác tính cục bộ không gian tốt hơn truy cập các phần tử ở vị trí rải rác. Trình biên dịch có thể tối ưu thứ tự truy cập và CPU có thể prefetch dữ liệu để giảm thời gian chờ. Tuy vậy, những kỹ thuật này không loại bỏ hoàn toàn độ trễ bộ nhớ.

## Tối ưu chương trình theo latency và throughput

Mục tiêu tối ưu phụ thuộc loại ứng dụng:

- Với ứng dụng tương tác, thời gian phản hồi của một yêu cầu thường quan trọng. Độ trễ thấp giúp giao diện phản hồi nhanh.
- Với xử lý hàng loạt, thông lượng tổng thể có thể quan trọng hơn thời gian hoàn tất của từng phần tử.
- Với hệ thống thời gian thực, cần quan tâm cả độ trễ trung bình, độ trễ đuôi (tail latency) và giới hạn thời gian hoàn tất.
- Với hệ thống phục vụ nhiều kết nối, thông lượng yêu cầu/giây và độ trễ ở mức tải cao đều quan trọng.

Một số cách cải thiện hiệu quả pipeline ở cấp chương trình:

1. **Giảm phụ thuộc dữ liệu không cần thiết:** sắp xếp phép tính để các chỉ thị độc lập có thể được thực thi chồng lấp.
2. **Tận dụng thanh ghi:** giữ dữ liệu thường dùng trong thanh ghi để giảm truy cập bộ nhớ.
3. **Tổ chức truy cập bộ nhớ tuần tự:** cải thiện cache hit và prefetch.
4. **Giảm nhánh khó dự đoán:** dùng cấu trúc điều khiển phù hợp với dữ liệu và workload, nhưng chỉ khi không làm thay đổi kết quả chương trình.
5. **Đo trên workload thực tế:** dùng profiler và bộ đo hiệu năng để tìm bottleneck thay vì suy luận chỉ từ số giai đoạn hoặc tần số CPU.

Tối ưu thông lượng có thể làm tăng mức sử dụng tài nguyên hoặc độ trễ của một tác vụ riêng lẻ. Ngược lại, ưu tiên độ trễ cho một yêu cầu có thể làm giảm khả năng gom nhóm hoặc xử lý đồng thời. Cần chọn mục tiêu đo lường theo yêu cầu của hệ thống.

## Những hiểu lầm thường gặp

- **“Pipeline làm một chỉ thị hoàn tất nhanh hơn theo số giai đoạn.”** Một chỉ thị vẫn phải đi qua các giai đoạn. Lợi ích chủ yếu là chồng lấp nhiều chỉ thị để tăng thông lượng.
- **“Pipeline năm giai đoạn hoàn tất năm chỉ thị mỗi chu kỳ.”** Trong pipeline đơn phát hành, mục tiêu lý tưởng là một chỉ thị mỗi chu kỳ sau khi đường ống đầy.
- **“Độ trễ và thông lượng là một đại lượng.”** Độ trễ đo thời gian hoàn tất một công việc; thông lượng đo số công việc hoàn tất trong một khoảng thời gian.
- **“Tăng tần số luôn làm chương trình nhanh hơn.”** CPI, stall, cache miss, nhánh và giới hạn năng lượng cũng ảnh hưởng thời gian thực thi.
- **“Forwarding loại bỏ mọi data hazard.”** Forwarding chỉ xử lý được những phụ thuộc mà kết quả đã sẵn sàng tại điểm có thể chuyển tiếp; phụ thuộc tải dữ liệu hoặc độ trễ dài vẫn có thể cần stall.
- **“CPU ngoài thứ tự làm thay đổi kết quả chương trình.”** CPU phải bảo toàn ngữ nghĩa kiến trúc, dù thứ tự thực thi nội bộ có thể khác thứ tự chương trình.
- **“Thông lượng cao luôn đồng nghĩa độ trễ thấp.”** Một hệ thống có thể xử lý nhiều yêu cầu mỗi giây nhưng từng yêu cầu vẫn phải chờ lâu, đặc biệt khi tải cao hoặc hàng đợi dài.

## Ghi nhớ

Pipeline chia quá trình thực thi chỉ thị thành nhiều giai đoạn và cho phép các giai đoạn xử lý những chỉ thị khác nhau cùng lúc. Trong pipeline đơn phát hành lý tưởng có \(k\) giai đoạn, một chỉ thị cần khoảng \(k\) chu kỳ để đi hết đường ống, nhưng sau khi pipeline đầy, CPU có thể hoàn tất một chỉ thị mỗi chu kỳ.

**Độ trễ** đo thời gian một công việc cần để hoàn tất; **thông lượng** đo số công việc hoàn tất trong một đơn vị thời gian. Pipeline chủ yếu cải thiện thông lượng nhờ chồng lấp công việc. Structural hazard, data hazard, control hazard, cache miss và các lần stall làm hiệu năng thực tế thấp hơn mô hình lý tưởng. Khi đánh giá CPU, cần kết hợp độ trễ, thông lượng, CPI, IPC, tần số xung nhịp và workload thực tế để hiểu hệ thống nhanh ở khía cạnh nào.
