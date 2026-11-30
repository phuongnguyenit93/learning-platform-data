# Chuyển tiếp dữ liệu, dừng pipeline và dự đoán rẽ nhánh

## Vì sao pipeline cần cơ chế xử lý hazard?

Pipeline chia quá trình thực thi chỉ thị thành các giai đoạn để nhiều chỉ thị có thể tiến hành đồng thời. Trong mô hình năm giai đoạn quen thuộc, một chỉ thị đi qua IF (lấy chỉ thị), ID (giải mã và đọc thanh ghi), EX (thực thi hoặc tính địa chỉ), MEM (truy cập bộ nhớ) và WB (ghi kết quả).

Lịch pipeline lý tưởng giả định các chỉ thị độc lập và mọi giai đoạn đều sẵn sàng. Chương trình thực tế thường có phụ thuộc dữ liệu và nhánh rẽ. Một chỉ thị có thể cần kết quả mà chỉ thị trước chưa tạo xong; CPU có thể chưa biết địa chỉ của chỉ thị tiếp theo; hoặc hai giai đoạn có thể tranh chấp cùng một tài nguyên. Những tình huống này được gọi chung là **hazard**.

Bài học tập trung vào ba cơ chế quan trọng để giữ pipeline hoạt động chính xác và hiệu quả:

- **Chuyển tiếp dữ liệu (forwarding/bypassing):** đưa kết quả vừa được tạo trực tiếp đến chỉ thị đang cần, không phải chờ ghi rồi đọc lại từ tập thanh ghi.
- **Dừng pipeline (stall) và chèn bubble:** trì hoãn chỉ thị phụ thuộc khi dữ liệu hoặc tài nguyên chưa sẵn sàng.
- **Dự đoán rẽ nhánh (branch prediction):** dự đoán luồng chỉ thị tiếp theo để CPU tiếp tục lấy và thực thi chỉ thị trong lúc chờ biết kết quả nhánh.

Các cơ chế này liên hệ trực tiếp với tổ chức bộ xử lý, đường dữ liệu, tập thanh ghi, bộ điều khiển, cache và hiệu năng chương trình. Chúng giải thích vì sao một CPU có thể có pipeline sâu và tần số cao nhưng vẫn mất chu kỳ khi chương trình có nhiều phụ thuộc hoặc nhánh khó dự đoán.

## Ôn lại pipeline năm giai đoạn

Bảng sau nhắc lại vai trò của từng giai đoạn trong mô hình đơn giản:

| Giai đoạn | Tên | Công việc chính |
|---|---|---|
| IF | Instruction Fetch | Lấy chỉ thị tại địa chỉ do PC chỉ ra |
| ID | Instruction Decode / Register Read | Giải mã, xác định thanh ghi nguồn và đọc toán hạng |
| EX | Execute / Address Calculation | Thực hiện ALU, tính địa chỉ hiệu dụng hoặc điều kiện nhánh |
| MEM | Memory Access | Đọc hoặc ghi dữ liệu qua hệ thống bộ nhớ |
| WB | Write Back | Ghi kết quả về thanh ghi đích |

Giữa các giai đoạn có các thanh ghi pipeline giữ dữ liệu và tín hiệu điều khiển. Ví dụ, thanh ghi EX/MEM giữ kết quả ALU hoặc địa chỉ đã tính; thanh ghi MEM/WB giữ dữ liệu sẽ được ghi về thanh ghi đích.

~~~mermaid
flowchart LR
    IF["IF<br/>Lấy chỉ thị"] --> ID["ID<br/>Giải mã / đọc thanh ghi"]
    ID --> EX["EX<br/>ALU / địa chỉ"]
    EX --> MEM["MEM<br/>Đọc / ghi dữ liệu"]
    MEM --> WB["WB<br/>Ghi thanh ghi"]
    IF -.-> R1[("IF/ID")]
    ID -.-> R2[("ID/EX")]
    EX -.-> R3[("EX/MEM")]
    MEM -.-> R4[("MEM/WB")]
~~~

Đây là mô hình giáo khoa để giải thích nguyên lý. CPU thực tế có thể có nhiều giai đoạn hơn, thực thi ngoài thứ tự, nhiều đơn vị thực thi hoặc các đường xử lý riêng. Vị trí chính xác của bộ so sánh nhánh, forwarding và điểm phát hiện hazard phụ thuộc kiến trúc.

### Lịch lý tưởng khi không có phụ thuộc

Giả sử ba chỉ thị độc lập I1, I2 và I3 đi qua pipeline năm giai đoạn. Không có stall, mỗi giai đoạn mất một chu kỳ:

| Chỉ thị / Chu kỳ | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| I1 | IF | ID | EX | MEM | WB |  |  |
| I2 |  | IF | ID | EX | MEM | WB |  |
| I3 |  |  | IF | ID | EX | MEM | WB |

Sau khi pipeline đầy, pipeline đơn phát hành lý tưởng có thể hoàn tất một chỉ thị mỗi chu kỳ. Nếu có hazard, một số vị trí sẽ phải chờ hoặc chứa bubble; nhịp hoàn tất thực tế sẽ thấp hơn.

## Phụ thuộc dữ liệu và data hazard

Một chỉ thị có thể đọc thanh ghi hoặc dữ liệu do chỉ thị trước tạo ra. Nếu chỉ thị tiêu thụ cần giá trị trước khi giá trị đó sẵn sàng, pipeline gặp **data hazard**.

Ví dụ:

~~~asm
ADD R1, R2, R3    ; R1 = R2 + R3
SUB R4, R1, R5    ; đọc R1 do ADD vừa tạo
~~~

SUB cần giá trị R1 mới. Trong pipeline năm giai đoạn, ADD tạo kết quả ALU ở cuối giai đoạn EX rồi ghi về tập thanh ghi ở giai đoạn WB. SUB đọc thanh ghi ở ID. Nếu chỉ đơn thuần đọc tập thanh ghi ở ID, SUB có thể đọc giá trị cũ trước khi ADD ghi giá trị mới.

### Ba loại phụ thuộc thường được nhắc đến

| Loại | Tên đầy đủ | Ý nghĩa | Có phải phụ thuộc dữ liệu thật? |
|---|---|---|---|
| RAW | Read After Write | Chỉ thị sau đọc một giá trị trước khi chỉ thị trước ghi giá trị mới | Có |
| WAR | Write After Read | Chỉ thị sau ghi đè vị trí trước khi chỉ thị trước đọc giá trị cũ | Không, là phụ thuộc tên |
| WAW | Write After Write | Hai chỉ thị ghi cùng vị trí và thứ tự ghi có thể làm sai kết quả cuối | Không, là phụ thuộc tên |

**RAW** là phụ thuộc dữ liệu thật: chỉ thị sau cần kết quả của chỉ thị trước. **WAR** và **WAW** thường được gọi là phụ thuộc tên (*name dependencies*), vì chúng phát sinh do nhiều chỉ thị dùng cùng tên thanh ghi hoặc vị trí lưu trữ.

Trong pipeline đơn giản phát hành theo thứ tự và đọc/ghi thanh ghi theo các giai đoạn cố định, WAR và WAW thường được tránh nhờ thứ tự thực thi. Trong CPU ngoài thứ tự, nhiều chỉ thị có thể hoàn tất nội bộ theo thứ tự khác; kỹ thuật **đổi tên thanh ghi (register renaming)** dùng các thanh ghi vật lý khác nhau để loại bỏ phụ thuộc tên WAR và WAW. RAW vẫn là phụ thuộc thật và cần được bảo đảm.

## Chuyển tiếp dữ liệu (forwarding / bypassing)

### Ý tưởng

Thay vì chờ ADD ghi R1 vào tập thanh ghi ở WB rồi SUB mới đọc lại, CPU có thể lấy kết quả ADD từ một thanh ghi pipeline và đưa thẳng đến đầu vào ALU của SUB. Đường dữ liệu này gọi là **forwarding** hoặc **bypassing**.

Trong ví dụ ADD rồi SUB, kết quả ADD có sẵn sau EX. Ở chu kỳ kế tiếp, khi SUB cần toán hạng tại EX, mạch forwarding có thể chuyển kết quả từ thanh ghi EX/MEM đến đầu vào ALU của SUB.

~~~mermaid
flowchart LR
    A["ADD<br/>Tạo kết quả R1 ở EX"] --> X[("EX/MEM")]
    X -->|"Forwarding"| M["MUX đầu vào ALU"]
    RF[("Tập thanh ghi")] -->|"Giá trị đọc thông thường"| M
    M --> B["SUB<br/>Dùng R1 ở EX"]
    A -.-> W[("MEM/WB")]
    W -.->|"Ghi kết quả"| RF
~~~

Forwarding giúp xử lý nhiều RAW hazard mà không phải dừng pipeline. Nó rút ngắn đường chờ của dữ liệu bằng cách chuyển giá trị từ nơi kết quả đang có đến nơi cần dùng.

### Các đường forwarding phổ biến

Trong pipeline năm giai đoạn, các đường thường gặp gồm:

- **EX/MEM → EX:** chuyển kết quả của chỉ thị ngay trước từ thanh ghi EX/MEM đến đầu vào ALU của chỉ thị hiện tại.
- **MEM/WB → EX:** chuyển kết quả đã đi xa hơn trong pipeline từ MEM/WB đến đầu vào ALU.
- **Đến bộ so sánh nhánh:** chuyển toán hạng mới đến logic so sánh nếu nhánh cần dùng kết quả vừa được tạo.
- **Đến dữ liệu store:** chuyển giá trị cần ghi vào bộ nhớ cho chỉ thị store, tùy cách pipeline bố trí đường dữ liệu.

Mạch điều khiển chọn đúng nguồn bằng các bộ chọn (*multiplexer – MUX*). Khi toán hạng trong ID/EX trùng với thanh ghi đích của chỉ thị đang ở EX/MEM hoặc MEM/WB và chỉ thị đó thực sự ghi thanh ghi, logic hazard có thể kích hoạt đường forwarding tương ứng.

Nếu cả EX/MEM và MEM/WB đều có kết quả ghi cùng thanh ghi nguồn, thường phải ưu tiên kết quả mới hơn từ EX/MEM. Điều này bảo đảm chỉ thị tiêu thụ nhận phiên bản giá trị gần nhất theo thứ tự chương trình. Các chi tiết so khớp thanh ghi và tín hiệu điều khiển phụ thuộc ISA và thiết kế; một số ISA có thanh ghi zero cố định thì không cần forward giá trị ghi vào thanh ghi zero đó.

### Ví dụ: forwarding giải quyết RAW mà không stall

Xét:

~~~asm
ADD R1, R2, R3
SUB R4, R1, R5
AND R6, R4, R7
~~~

Trong lịch sau, forwarding cung cấp kết quả ADD cho SUB và kết quả SUB cho AND. Giả sử các chỉ thị đều có độ trễ EX một chu kỳ và không có hazard khác:

| Chỉ thị / Chu kỳ | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| ADD | IF | ID | EX | MEM | WB |  |  |
| SUB |  | IF | ID | EX | MEM | WB |  |
| AND |  |  | IF | ID | EX | MEM | WB |

Ở chu kỳ 4, SUB thực hiện EX và nhận R1 qua đường forwarding từ kết quả ADD. Ở chu kỳ 5, AND thực hiện EX và nhận R4 từ kết quả SUB. Pipeline vẫn tiến triển mỗi chu kỳ mà không cần bubble.

Forwarding không thay đổi thứ tự logic của chương trình và không bỏ qua việc tạo kết quả. Nó chỉ đưa kết quả đã sẵn sàng đến nơi cần dùng sớm hơn thời điểm ghi về tập thanh ghi.

## Khi forwarding chưa đủ: load-use hazard

### Vì sao lệnh load đặc biệt?

Một chỉ thị ALU như ADD thường tạo kết quả ở cuối EX. Một chỉ thị LOAD phải tính địa chỉ trong EX rồi lấy dữ liệu ở MEM. Vì vậy, dữ liệu được tải thường chỉ sẵn sàng muộn hơn kết quả ALU.

Xét:

~~~asm
LOAD R1, 0(R2)    ; đọc dữ liệu từ địa chỉ R2
ADD  R3, R1, R4   ; dùng ngay R1 vừa tải
SUB  R5, R3, R6
~~~

ADD cần R1 ở đầu vào EX. Nhưng LOAD chỉ nhận được dữ liệu sau khi hoàn tất MEM. Nếu LOAD ở MEM trong chu kỳ 4, ADD không thể sử dụng dữ liệu đó ở EX ngay trong cùng chu kỳ theo đường forwarding EX/MEM thông thường, vì EX/MEM lúc này chứa địa chỉ hoặc thông tin của LOAD chứ chưa chứa dữ liệu đã tải ở đầu chu kỳ cần thiết.

Đây là **load-use hazard**. CPU cần trì hoãn chỉ thị tiêu thụ ít nhất một chu kỳ trong pipeline năm giai đoạn đơn giản, sau đó có thể chuyển dữ liệu từ MEM/WB đến EX.

### Lịch có một chu kỳ stall

| Chỉ thị / Chu kỳ | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---|---|---|---|---|---|---|---|
| LOAD | IF | ID | EX | MEM | WB |  |  |  |
| ADD phụ thuộc |  | IF | ID | ID (stall) | EX | MEM | WB |  |
| SUB |  |  | IF | IF (stall) | ID | EX | MEM | WB |

Ở chu kỳ 4, LOAD đang truy cập bộ nhớ. ADD được giữ ở ID và không tiến lên EX; việc lấy chỉ thị phía sau cũng được giữ lại. Bộ điều khiển chèn một bubble vào vị trí EX. Sang chu kỳ 5, ADD có thể thực hiện EX và nhận dữ liệu LOAD qua đường forwarding từ MEM/WB.

~~~mermaid
flowchart TD
    A["LOAD tính địa chỉ ở EX"] --> B["LOAD đọc dữ liệu ở MEM"]
    B --> C["Dữ liệu sẵn sàng"]
    C --> D["Forward đến EX của ADD"]
    E["ADD cần toán hạng R1"] --> F["Interlock giữ ADD một chu kỳ"]
    F --> D
~~~

Số chu kỳ stall không phải hằng số cho mọi CPU. Nó phụ thuộc số giai đoạn, thời điểm dữ liệu load sẵn sàng, vị trí forwarding, độ trễ cache và thiết kế bộ nhớ. Cache miss có thể làm thao tác load kéo dài nhiều chu kỳ; CPU hiện đại có thể tiếp tục thực thi các chỉ thị độc lập khác trong lúc chờ.

### Hazard detection unit và interlock

**Hazard detection unit** là logic phát hiện tình huống mà chỉ thị phía sau chưa thể sử dụng toán hạng. Trong mô hình năm giai đoạn, logic có thể kiểm tra:

- chỉ thị ở ID có cần một thanh ghi nguồn hay không;
- chỉ thị LOAD ở EX có ghi vào đúng thanh ghi nguồn đó hay không;
- dữ liệu LOAD có thể được forwarding đến giai đoạn tiêu thụ ở chu kỳ kế tiếp hay chưa.

Khi phát hiện load-use hazard, bộ điều khiển có thể:

1. giữ PC để không lấy chỉ thị mới;
2. giữ thanh ghi IF/ID để chỉ thị đang giải mã không bị thay thế;
3. chèn một bubble vào ID/EX bằng cách đặt các tín hiệu điều khiển của giai đoạn EX thành trạng thái không thực hiện thao tác ghi có tác động;
4. tiếp tục kiểm tra ở chu kỳ kế tiếp.

Cơ chế tự động giữ pipeline để đợi điều kiện dữ liệu được gọi là **interlock**. Interlock bảo đảm chương trình chạy đúng mà không cần lập trình viên tự chèn lệnh chờ cho mọi phụ thuộc.

### Compiler scheduling có thể giảm stall

Trình biên dịch có thể sắp xếp lại các chỉ thị độc lập để lấp khoảng trống giữa LOAD và chỉ thị sử dụng dữ liệu, nếu việc sắp xếp không làm thay đổi ngữ nghĩa chương trình.

Ví dụ ban đầu:

~~~asm
LOAD R1, 0(R2)
ADD  R3, R1, R4
MUL  R8, R9, R10
~~~

Nếu MUL độc lập với LOAD và ADD, trình biên dịch có thể sắp xếp:

~~~asm
LOAD R1, 0(R2)
MUL  R8, R9, R10
ADD  R3, R1, R4
~~~

Trong một pipeline phù hợp, chỉ thị MUL có thể sử dụng chu kỳ mà ADD phải chờ dữ liệu. Đây là **instruction scheduling**. Việc sắp xếp cần bảo toàn phụ thuộc dữ liệu, phụ thuộc bộ nhớ, ngoại lệ và thứ tự quan sát được của chương trình. Không thể tùy ý đổi vị trí các thao tác đọc/ghi có thể tương tác với nhau.

## Stall, bubble và flush khác nhau thế nào?

Ba khái niệm thường đi cùng nhau nhưng có ý nghĩa khác nhau:

- **Stall:** giữ một hoặc nhiều giai đoạn/đơn vị pipeline lại để chờ điều kiện cần thiết. Chỉ thị chưa được phép tiến lên.
- **Bubble:** một vị trí trống trong pipeline, tương đương một chu kỳ mà một giai đoạn không thực hiện chỉ thị hữu ích. Bubble có thể được chèn do stall.
- **Flush:** loại bỏ các chỉ thị đã được đưa vào pipeline nhưng không còn hợp lệ, thường vì dự đoán nhánh sai hoặc ngoại lệ làm thay đổi luồng thực thi.

Ví dụ load-use hazard thường cần stall front-end và chèn bubble ở EX. Dự đoán nhánh sai thường cần flush các chỉ thị trên đường sai, rồi nạp lại từ địa chỉ đúng.

| Cơ chế | Mục đích | Điều xảy ra với chỉ thị |
|---|---|---|
| Stall | Chờ dữ liệu hoặc tài nguyên | Giữ chỉ thị tại chỗ, chưa tiến lên |
| Bubble | Biểu diễn chu kỳ trống trong đường ống | Không có công việc hữu ích ở vị trí đó |
| Flush | Loại bỏ công việc không còn hợp lệ | Hủy các chỉ thị sai luồng hoặc không được phép hoàn tất |

Stall và bubble không phải lỗi chương trình. Chúng là cách phần cứng bảo đảm kết quả chính xác khi pipeline chưa thể tiến triển theo lịch lý tưởng.

## Control hazard: khi CPU chưa biết chỉ thị tiếp theo

### Nhánh làm thay đổi luồng thực thi

Một chỉ thị rẽ nhánh có thể thay đổi PC. Ví dụ:

~~~asm
CMP R1, R2
BEQ equal_label
ADD R3, R3, #1
equal_label:
SUB R4, R4, #1
~~~

Nếu điều kiện bằng đúng, CPU chuyển đến equal_label. Nếu không, CPU tiếp tục chỉ thị tuần tự ngay sau BEQ. Trong lúc chưa biết kết quả, CPU không chắc địa chỉ của chỉ thị tiếp theo.

Đây là **control hazard**. Nếu CPU đợi nhánh được giải quyết rồi mới lấy chỉ thị tiếp theo, các giai đoạn IF và có thể cả những giai đoạn khác sẽ bị nhàn rỗi. Với pipeline sâu, chi phí chờ có thể lớn. Vì vậy, CPU thường dự đoán hướng nhánh và/hoặc địa chỉ đích để tiếp tục lấy chỉ thị.

### Branch resolution và branch penalty

**Branch resolution** là thời điểm CPU xác định nhánh có được lấy hay không và địa chỉ đích chính xác. Vị trí giải quyết nhánh phụ thuộc thiết kế:

- giải quyết ở ID có thể giảm số chỉ thị sai luồng được lấy, nhưng cần đưa logic so sánh/địa chỉ vào giai đoạn sớm;
- giải quyết ở EX thường có thêm thời gian cho phép so sánh và tính đích, nhưng có thể làm nhiều chỉ thị phía sau đã vào pipeline;
- CPU hiện đại có thể dự đoán sớm và dùng nhiều cấu trúc chuyên dụng để giảm thời gian chờ.

**Branch penalty** là chi phí hiệu năng khi dự đoán sai hoặc phải chờ kết quả nhánh. CPU phải loại bỏ các chỉ thị trên đường sai, khôi phục luồng lấy chỉ thị đúng và nạp lại pipeline. Penalty phụ thuộc độ sâu pipeline, vị trí phát hiện sai, độ trễ lấy chỉ thị và kiến trúc front-end.

Ví dụ, trong một pipeline năm giai đoạn đơn giản giải quyết nhánh ở EX, nếu CPU tiếp tục lấy chỉ thị tuần tự mà không dự đoán, khi nhánh được xác định ở EX có thể đã có các chỉ thị trẻ hơn ở ID và IF. Nếu nhánh được lấy, các chỉ thị sai luồng đó phải bị flush. Số chu kỳ phạt cụ thể tùy cách xử lý nhánh và thời điểm cập nhật PC; không nên coi một con số cố định là đúng cho mọi CPU.

## Dự đoán rẽ nhánh (branch prediction)

### Dự đoán hướng và địa chỉ đích

Branch prediction cố gắng dự đoán trước:

1. **Hướng nhánh (direction):** nhánh sẽ được lấy (*taken*) hay không lấy (*not taken*)?
2. **Địa chỉ đích (target):** nếu taken, PC sẽ chuyển đến địa chỉ nào?

Dự đoán hướng đúng nhưng không có địa chỉ đích đúng vẫn có thể làm front-end chờ. Vì vậy, CPU thường kết hợp bộ dự đoán hướng với **Branch Target Buffer (BTB)** để lưu thông tin địa chỉ đích của các nhánh đã gặp.

Khi lấy một chỉ thị, front-end tra cứu PC trong cấu trúc dự đoán. Nếu nhận diện được nhánh và dự đoán taken, nó có thể lấy chỉ thị tại địa chỉ đích trước khi nhánh được thực thi. Nếu dự đoán not taken, nó tiếp tục lấy chỉ thị tuần tự.

### Dự đoán tĩnh (static prediction)

Dự đoán tĩnh dùng quy tắc cố định hoặc thông tin do trình biên dịch cung cấp, không cần cập nhật trạng thái dự đoán theo lịch sử chạy của nhánh.

Các chiến lược đơn giản:

- **Always not taken:** mặc định tiếp tục theo PC tuần tự. Dễ triển khai, có thể hiệu quả với nhánh ít được lấy.
- **Always taken:** mặc định nhảy đến địa chỉ đích. Có thể hữu ích với nhánh vòng lặp thường được lấy.
- **Backward taken, forward not taken (BTFNT):** dự đoán nhánh lùi (thường dùng làm cuối vòng lặp) là taken, nhánh tiến là not taken.
- **Compiler hint/profile:** trình biên dịch dùng cấu trúc chương trình hoặc dữ liệu profile để cung cấp gợi ý hướng nhánh.

Dự đoán tĩnh đơn giản nhưng không thích ứng tốt với hành vi thay đổi theo dữ liệu hoặc giai đoạn chạy.

### Dự đoán động (dynamic prediction)

Dự đoán động ghi nhớ lịch sử của nhánh và cập nhật dự đoán sau khi biết kết quả thật. Một cấu trúc phổ biến là **Branch History Table (BHT)**, có thể dùng các bộ đếm bão hòa để dự đoán hướng nhánh.

#### Bộ dự đoán 1-bit

Mỗi nhánh hoặc mục dự đoán lưu một bit ghi nhớ kết quả gần nhất:

- 1: lần trước nhánh taken, dự đoán taken;
- 0: lần trước nhánh not taken, dự đoán not taken.

Sau mỗi lần nhánh được giải quyết, bit được cập nhật bằng kết quả thật.

Bộ dự đoán 1-bit đơn giản nhưng có thể dự đoán sai hai lần quanh ranh giới của vòng lặp. Ví dụ, một vòng lặp thường taken nhiều lần rồi not taken một lần khi thoát. Kết quả thoát có thể đổi bit sang not taken; khi vòng lặp chạy lại, lần taken đầu tiên có thể bị dự đoán sai.

#### Bộ dự đoán 2-bit saturating counter

Bộ dự đoán 2-bit dùng bốn trạng thái để tránh đổi dự đoán chỉ vì một kết quả bất thường:

| Trạng thái | Dự đoán |
|---|---|
| Strongly not taken (00) | Not taken |
| Weakly not taken (01) | Not taken |
| Weakly taken (10) | Taken |
| Strongly taken (11) | Taken |

Khi nhánh thực tế taken, bộ đếm tăng một mức nhưng không vượt 11. Khi nhánh thực tế not taken, bộ đếm giảm một mức nhưng không thấp hơn 00. Dự đoán đổi hướng khi bộ đếm đi qua ranh giới giữa hai nhóm trạng thái.

~~~mermaid
stateDiagram-v2
    state "Strongly NT (00)" as SNT
    state "Weakly NT (01)" as WNT
    state "Weakly T (10)" as WT
    state "Strongly T (11)" as ST
    [*] --> SNT
    SNT --> SNT: not taken
    SNT --> WNT: taken
    WNT --> SNT: not taken
    WNT --> WT: taken
    WT --> WNT: not taken
    WT --> ST: taken
    ST --> WT: not taken
    ST --> ST: taken
~~~

Ví dụ, nếu bộ đếm đang ở Strongly Taken và một lần nhánh bất ngờ not taken, bộ đếm chỉ chuyển về Weakly Taken. Dự đoán tiếp theo vẫn là taken. Nhờ đó, một lần lệch nhịp không lập tức đảo dự đoán.

Bộ đếm 2-bit thường phù hợp với vòng lặp có nhiều lần taken và một lần not taken lúc thoát. Tuy nhiên, nó không dự đoán hoàn hảo mọi mẫu nhánh. Các mẫu luân phiên hoặc phụ thuộc vào lịch sử nhiều nhánh có thể cần bộ dự đoán phức tạp hơn.

### Lịch sử cục bộ và lịch sử toàn cục

Các bộ dự đoán hiện đại có thể khai thác nhiều loại lịch sử:

- **Local history:** ghi nhớ chuỗi kết quả gần đây của một nhánh cụ thể. Hữu ích khi mỗi nhánh có mẫu riêng, chẳng hạn một nhánh lặp theo chu kỳ.
- **Global history:** ghi nhớ kết quả của các nhánh gần đây trên toàn chương trình. Hữu ích khi kết quả một nhánh tương quan với các nhánh trước đó.
- **Hybrid/tournament predictor:** kết hợp nhiều bộ dự đoán và chọn bộ dự đoán có khả năng phù hợp hơn với nhánh hiện tại.

Các cấu trúc thường được dùng cùng nhau gồm BHT, bảng lịch sử nhánh, BTB và bộ đệm địa chỉ trả về. Chúng có thể chia sẻ hoặc băm chỉ số từ PC và lịch sử; va chạm giữa các nhánh có thể làm giảm độ chính xác.

### Branch Target Buffer (BTB)

BTB lưu thông tin về các nhánh đã gặp, thường gồm tag/địa chỉ nhận diện nhánh, địa chỉ đích và một phần trạng thái dự đoán. Khi PC hiện tại khớp mục trong BTB, front-end có thể lấy chỉ thị tại địa chỉ đích ngay.

BTB giúp giảm thời gian chờ tính địa chỉ nhánh. Nếu hướng dự đoán là not taken, CPU có thể tiếp tục theo địa chỉ tuần tự. Nếu hướng là taken và BTB có target phù hợp, CPU có thể chuyển PC đến target dự đoán.

BTB có dung lượng hữu hạn. Nếu một nhánh không có mục trong BTB, CPU có thể phải chờ giải mã/tính target hoặc dùng một cơ chế khác. Một target cũ hoặc mục bị thay thế cũng có thể gây dự đoán sai.

### Return Address Stack (RAS)

Lời gọi hàm thường có chỉ thị call và return. Địa chỉ quay về của return thường phụ thuộc vị trí sau call gần nhất chưa được return tương ứng. **Return Address Stack (RAS)** ghi nhớ các địa chỉ quay về dự kiến theo hành vi call/return lồng nhau.

Khi front-end nhận diện call, nó đẩy địa chỉ sau call vào RAS; khi gặp return, nó dự đoán địa chỉ đích bằng phần tử trên đỉnh stack. RAS cải thiện dự đoán return, đặc biệt khi chương trình có nhiều lời gọi hàm lồng nhau. Đệ quy sâu, luồng điều khiển bất thường hoặc giới hạn dung lượng RAS có thể làm dự đoán kém chính xác.

## Thực thi suy đoán và xử lý dự đoán sai

### Speculative execution

Khi dự đoán nhánh, CPU có thể tiếp tục lấy, giải mã và thực thi các chỉ thị trên đường dự đoán trước khi biết chắc nhánh sẽ đi theo hướng nào. Đây là **thực thi suy đoán (speculative execution)**.

Mục tiêu là giữ các đơn vị thực thi bận rộn và che giấu độ trễ giải quyết nhánh. Nếu dự đoán đúng, công việc trên đường đó có thể tiếp tục đến khi hoàn tất. Nếu dự đoán sai, các chỉ thị sai luồng phải bị hủy trước khi tạo ra trạng thái kiến trúc không hợp lệ.

CPU hiện đại thường dùng cấu trúc như reorder buffer để giữ kết quả tạm thời. Chỉ thị được commit/retire theo quy tắc bảo toàn thứ tự kiến trúc; các kết quả trên đường dự đoán sai bị loại bỏ. Điều này cho phép phần cứng thực thi nội bộ linh hoạt mà chương trình vẫn quan sát được kết quả đúng theo ngữ nghĩa ISA.

Việc không commit kết quả sai luồng không đồng nghĩa mọi tác động vi kiến trúc đều bị xóa hoàn toàn. Cache, TLB hoặc bộ dự đoán có thể đã bị ảnh hưởng. Một số tấn công kênh kề khai thác dấu vết vi kiến trúc của thực thi suy đoán; vì vậy CPU và hệ điều hành có thể cần các biện pháp giảm thiểu riêng. Đây là chủ đề bảo mật liên quan đến speculation.

### Misprediction và flush pipeline

Khi kết quả nhánh thật khác dự đoán:

1. CPU xác định nhánh bị dự đoán sai và biết hướng/địa chỉ đích đúng.
2. Các chỉ thị trẻ hơn trên đường sai bị đánh dấu không hợp lệ.
3. Kết quả tạm thời của các chỉ thị đó không được commit vào trạng thái kiến trúc.
4. Front-end cập nhật PC và bắt đầu lấy chỉ thị từ luồng đúng.
5. Pipeline dần được lấp đầy lại.

Quá trình loại bỏ các chỉ thị sai luồng gọi là **flush**. Nó làm mất công việc đã tiêu tốn tài nguyên nhưng không được dùng. Số chu kỳ bị mất là branch misprediction penalty.

~~~mermaid
flowchart TD
    A["Gặp chỉ thị branch"] --> B["Predictor dự đoán hướng và target"]
    B --> C["Lấy / thực thi suy đoán"]
    C --> D{"Kết quả thật khớp dự đoán?"}
    D -->|"Có"| E["Tiếp tục và commit theo thứ tự"]
    D -->|"Không"| F["Flush chỉ thị sai luồng"]
    F --> G["Khôi phục PC đúng"]
    G --> H["Nạp lại pipeline"]
~~~

### Ước lượng ảnh hưởng của nhánh dự đoán sai

Một mô hình gần đúng cho chi phí CPI do nhánh:

\[
CPI \approx CPI_{\text{base}} +
f_{\text{branch}} \times p_{\text{mispredict}} \times P_{\text{penalty}}
\]

Trong đó:

- \(CPI_{\text{base}}\) là CPI cơ sở nếu không có phạt nhánh;
- \(f_{\text{branch}}\) là tỷ lệ chỉ thị nhánh trong tổng số chỉ thị;
- \(p_{\text{mispredict}}\) là tỷ lệ nhánh bị dự đoán sai;
- \(P_{\text{penalty}}\) là số chu kỳ phạt trung bình cho mỗi lần dự đoán sai.

Ví dụ, giả sử 20% chỉ thị là nhánh, predictor sai 5% số nhánh và mỗi lần sai mất 10 chu kỳ. Phần CPI tăng xấp xỉ:

\[
0.20 \times 0.05 \times 10 = 0.10
\]

Nếu CPI cơ sở là 1, CPI ước lượng là 1.10 theo mô hình đơn giản. Đây chỉ là ước lượng: CPU thực tế có thể chồng lấp các stall, xử lý nhiều nhánh đồng thời, có nhiều loại penalty và các giới hạn khác.

## Ví dụ tổng hợp: loop và branch prediction

Xét vòng lặp:

~~~c
for (int i = 0; i < 100; i++) {
    total += values[i];
}
~~~

Ở mức mã máy, vòng lặp thường có một nhánh kiểm tra điều kiện lặp. Với cách biểu diễn dùng nhánh quay lại đầu vòng lặp, nhánh này được lấy ở mỗi vòng lặp còn tiếp tục và không được lấy ở lần kiểm tra cuối để thoát. Nếu trình biên dịch dùng nhánh điều kiện theo hướng ngược lại, taken/not taken sẽ đảo; điểm quan trọng là một hướng lặp lại nhiều lần, còn hướng kia xuất hiện khi thoát.

Một predictor đơn giản có thể học rằng nhánh thường taken. Với bộ đếm 2-bit, một lần thoát vòng lặp thường chỉ làm bộ đếm giảm một mức; khi vòng lặp chạy lại, predictor vẫn có thể dự đoán taken. Nếu số lần lặp thay đổi thường xuyên, lịch sử vẫn giúp dự đoán tốt hơn một quy tắc luôn not taken.

Trong thân vòng lặp, CPU cũng cần xử lý phụ thuộc dữ liệu. Nếu mỗi vòng lặp cần kết quả của vòng trước, forwarding có thể chuyển kết quả giữa các lần lặp; nếu có load-use hazard, interlock hoặc instruction scheduling có thể cần thêm chu kỳ. Branch prediction giải quyết luồng điều khiển, còn forwarding giải quyết việc cung cấp toán hạng. Hai cơ chế phối hợp nhưng xử lý hai nguyên nhân khác nhau.

## Tác động đến hiệu năng và cách tối ưu

### Vì sao pipeline sâu nhạy với nhánh?

Pipeline sâu có nhiều giai đoạn giữa lúc lấy nhánh và lúc xác định kết quả thật. Nếu dự đoán sai, nhiều chỉ thị có thể đã được lấy hoặc thực thi suy đoán và phải bị loại bỏ. Vì vậy, branch penalty có xu hướng tăng khi điểm giải quyết nhánh xa front-end, dù thiết kế thực tế có thể dùng nhiều kỹ thuật để giảm tác động.

### Vì sao forwarding có giới hạn?

Forwarding chỉ giúp khi kết quả đã sẵn sàng trước thời điểm toán hạng cần được tiêu thụ. Nó không thể chuyển một giá trị chưa được tạo ra. LOAD cần thời gian lấy dữ liệu; phép chia hoặc phép toán nhiều chu kỳ có thể cần lâu hơn; cache miss có thể làm dữ liệu đến muộn. Trong các trường hợp đó, CPU phải stall, thực thi chỉ thị độc lập khác hoặc dùng cơ chế lập lịch ngoài thứ tự.

### Trình biên dịch có thể giúp gì?

Trình biên dịch có thể:

- sắp xếp các chỉ thị độc lập để giảm khoảng trống do load-use;
- giữ các giá trị thường dùng trong thanh ghi;
- giảm số nhánh khó dự đoán khi có cách viết tương đương và hiệu quả;
- dùng thông tin profile để bố trí nhánh thường xảy ra thuận lợi hơn;
- vector hóa hoặc mở rộng vòng lặp khi phần cứng và ngữ nghĩa cho phép.

Tối ưu phải được đo trên workload thực tế. Viết mã ít nhánh hơn không tự động nhanh hơn: một phép toán chọn có thể làm tăng công việc, vectorization có thể thay đổi áp lực thanh ghi, còn sắp xếp lại thao tác bộ nhớ cần bảo toàn ngữ nghĩa.

### Đo lường

Khi phân tích hiệu năng, có thể quan sát các bộ đếm phần cứng như số chỉ thị, số chu kỳ, branch instructions, branch misses, cache misses và stall cycles nếu CPU/OS cung cấp. Các công cụ như perf trên Linux hoặc bộ profiler của nhà cung cấp CPU có thể giúp xác định chương trình mất thời gian do nhánh sai, phụ thuộc dữ liệu hay bộ nhớ.

Cần đo trên cùng workload và điều kiện tương đương. Một tỷ lệ branch miss thấp chưa chắc đồng nghĩa chương trình nhanh nếu số nhánh rất lớn hoặc mỗi lần miss có penalty cao. Ngược lại, tỷ lệ miss cao ở một đoạn hiếm khi chạy có thể không ảnh hưởng đáng kể đến tổng thời gian.

## Những hiểu lầm thường gặp

- **“Forwarding làm kết quả được tạo sớm hơn.”** Forwarding chỉ chuyển kết quả đã sẵn sàng đến nơi tiêu thụ; nó không rút ngắn độ trễ tạo ra kết quả.
- **“Có forwarding thì không còn data hazard.”** Load-use và các phép toán có độ trễ dài vẫn có thể cần stall.
- **“Stall và bubble là một.”** Stall là hành động giữ pipeline; bubble là khoảng trống được đưa vào pipeline do chờ hoặc điều khiển.
- **“Flush giống stall.”** Flush loại bỏ chỉ thị sai luồng; stall giữ chỉ thị hợp lệ lại để chờ.
- **“Dự đoán nhánh luôn đúng.”** Predictor dựa trên mẫu lịch sử hoặc quy tắc; dữ liệu và hành vi thay đổi có thể làm dự đoán sai.
- **“Dự đoán hướng đúng là đủ.”** CPU còn cần địa chỉ đích; BTB và RAS hỗ trợ cung cấp target sớm.
- **“Dự đoán sai làm thay đổi kết quả chương trình.”** Chỉ thị sai luồng bị loại khỏi trạng thái kiến trúc; chúng làm mất tài nguyên và chu kỳ, nhưng không được commit như kết quả đúng.
- **“CPU càng sâu thì luôn nhanh hơn.”** Pipeline sâu có thể tăng tần số nhưng làm tăng số giai đoạn, chi phí điều khiển và penalty khi nhánh sai.
- **“Trình biên dịch có thể sắp xếp mọi chỉ thị tùy ý.”** Mọi thay đổi thứ tự phải bảo toàn phụ thuộc dữ liệu, phụ thuộc bộ nhớ, ngoại lệ và hành vi quan sát được.

## Ghi nhớ

Forwarding chuyển kết quả đã sẵn sàng từ các thanh ghi pipeline đến giai đoạn cần toán hạng, giúp xử lý nhiều RAW hazard mà không phải chờ ghi rồi đọc lại tập thanh ghi. Khi dữ liệu chưa sẵn sàng, như phụ thuộc ngay sau LOAD, hazard detection và interlock giữ chỉ thị lại, chèn bubble để bảo đảm kết quả chính xác.

Nhánh rẽ tạo control hazard vì CPU chưa biết chắc địa chỉ chỉ thị tiếp theo. Branch prediction dự đoán hướng và target để front-end tiếp tục hoạt động; BHT có thể dùng bộ đếm 1-bit hoặc 2-bit, BTB lưu target và RAS dự đoán địa chỉ return. Nếu dự đoán sai, CPU flush các chỉ thị sai luồng, khôi phục PC đúng và chịu branch penalty. Hiểu cách forwarding, stall và branch prediction phối hợp giúp giải thích CPI, thông lượng và hiệu năng thực tế của pipeline.

