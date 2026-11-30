# Mô hình chương trình lưu trong bộ nhớ và kiến trúc von Neumann

## Vì sao máy tính cần mô hình chương trình lưu trong bộ nhớ?

Máy tính là hệ thống thực thi các chỉ thị để biến đổi dữ liệu. Để làm được việc đó, phần cứng cần một cách biểu diễn chương trình, một nơi lưu chương trình và dữ liệu, cùng một cơ chế để bộ xử lý lấy từng chỉ thị và thực hiện chúng. **Mô hình chương trình lưu trong bộ nhớ** (*stored-program model*) giải quyết bài toán này bằng cách lưu các chỉ thị của chương trình trong bộ nhớ, dưới dạng những giá trị nhị phân giống như dữ liệu.

Ý tưởng này tạo nên nền tảng của kiến trúc von Neumann. Thay vì phải thiết kế mạch điện riêng cho từng chương trình, máy tính có thể nạp một chương trình khác vào bộ nhớ rồi dùng cùng một bộ xử lý để thực thi. Phần cứng cung cấp các thao tác cơ bản; chương trình quyết định tổ hợp thao tác nào sẽ được thực hiện và theo thứ tự nào.

Trong phạm vi kiến thức nền tảng về hệ thống máy tính, mô hình này giúp giải thích mối liên hệ giữa biểu diễn nhị phân, CPU, bộ nhớ, thiết bị vào/ra và cách hệ điều hành nạp cũng như quản lý chương trình. Đây cũng là điểm xuất phát để hiểu hiệu năng bộ nhớ, bộ nhớ đệm và những biến thể kiến trúc trong máy tính hiện đại.

## Mô hình chương trình lưu trong bộ nhớ

Trong mô hình chương trình lưu trong bộ nhớ, **chỉ thị và dữ liệu đều được biểu diễn bằng bit và được lưu trong hệ thống bộ nhớ**. CPU đọc chỉ thị từ bộ nhớ, giải mã ý nghĩa của chỉ thị, lấy các toán hạng cần thiết, thực hiện phép toán rồi ghi kết quả về thanh ghi hoặc bộ nhớ.

Một chương trình vì vậy không phải là một thực thể trừu tượng nằm ngoài máy tính khi chạy. Sau khi được nạp, chương trình có biểu diễn cụ thể trong bộ nhớ. CPU sử dụng một thanh ghi đặc biệt, thường gọi là **bộ đếm chương trình** (*Program Counter – PC*), để xác định địa chỉ của chỉ thị sẽ được lấy tiếp theo.

Các đặc điểm cốt lõi của mô hình gồm:

- **Chỉ thị được lưu trong bộ nhớ:** mã máy của chương trình chiếm các vị trí bộ nhớ có địa chỉ.
- **Dữ liệu cũng được lưu trong bộ nhớ:** hằng số, biến, vùng đệm và cấu trúc dữ liệu được biểu diễn bằng các bit trong bộ nhớ.
- **CPU thực thi theo chu trình:** CPU lấy chỉ thị, giải mã, thực hiện và chuyển sang chỉ thị tiếp theo, trừ khi có lệnh rẽ nhánh, gọi hàm, ngắt hoặc sự kiện làm thay đổi luồng điều khiển.
- **Chương trình có thể được thay thế mà không thay CPU:** nạp một chuỗi chỉ thị khác sẽ khiến cùng phần cứng thực hiện một công việc khác.
- **Địa chỉ cho phép truy cập có tổ chức:** CPU và các thành phần liên quan dùng địa chỉ để xác định vị trí chỉ thị hoặc dữ liệu cần đọc, ghi.

Việc chỉ thị và dữ liệu cùng được biểu diễn bằng bit không có nghĩa CPU nhầm lẫn chúng. CPU diễn giải một vùng bit là chỉ thị khi lấy nó qua đường thực thi chỉ thị; nó diễn giải bit là dữ liệu khi một chỉ thị yêu cầu đọc hoặc xử lý giá trị đó. Ngữ cảnh sử dụng và tập lệnh quyết định cách diễn giải.

## Các thành phần trong kiến trúc von Neumann

Kiến trúc von Neumann cổ điển mô tả một hệ thống gồm CPU, bộ nhớ, thiết bị vào/ra và hệ thống kết nối giữa chúng. Trong mô hình cơ bản, chỉ thị và dữ liệu cùng nằm trong một không gian bộ nhớ và dùng chung đường truyền để trao đổi với CPU.

~~~mermaid
flowchart LR
    CPU["CPU<br/>Bộ điều khiển · ALU · Thanh ghi"]
    MEM["Bộ nhớ<br/>Chỉ thị và dữ liệu"]
    IO["Thiết bị vào/ra<br/>Bàn phím · Màn hình · Lưu trữ"]
    BUS["Hệ thống kết nối<br/>Địa chỉ · Dữ liệu · Điều khiển"]
    CPU <--> BUS
    BUS <--> MEM
    BUS <--> IO
~~~

Sơ đồ trên là mô hình logic để hiểu luồng trao đổi. Máy tính thực tế có thể dùng nhiều bus, bộ điều khiển bộ nhớ, liên kết điểm-điểm hoặc mạng kết nối trên chip thay cho một bus vật lý duy nhất.

| Thành phần | Vai trò | Ví dụ hoặc chi tiết |
|---|---|---|
| CPU | Thực thi chỉ thị và điều phối hoạt động xử lý | Bộ điều khiển, ALU, các thanh ghi |
| Bộ điều khiển (Control Unit – CU) | Giải mã chỉ thị và phát tín hiệu điều khiển | Chọn phép toán, điều khiển đọc/ghi, điều phối các bước thực thi |
| Đơn vị số học và logic (ALU) | Thực hiện phép toán số học và logic | Cộng, trừ, AND, OR, so sánh, dịch bit |
| Thanh ghi (register) | Lưu tạm giá trị CPU cần truy cập nhanh | PC, IR, thanh ghi đa dụng, thanh ghi trạng thái |
| Bộ nhớ chính | Lưu chương trình và dữ liệu đang được sử dụng | RAM; nội dung thường mất khi mất điện |
| Thiết bị vào/ra (I/O) | Trao đổi dữ liệu với môi trường bên ngoài | Bàn phím, màn hình, ổ lưu trữ, card mạng |
| Hệ thống kết nối | Chuyển địa chỉ, dữ liệu và tín hiệu điều khiển | Bus hoặc các liên kết tốc độ cao |

### CPU: nơi chỉ thị được diễn giải và thực thi

CPU có thể được nhìn qua ba nhóm thành phần chính:

1. **Bộ điều khiển** đọc và giải mã mã lệnh, sau đó điều phối các thành phần cần thiết để thực hiện lệnh.
2. **ALU** xử lý các phép toán số học và logic. Một số CPU còn có các đơn vị chuyên dụng như đơn vị dấu phẩy động hoặc đơn vị vector.
3. **Các thanh ghi** giữ toán hạng, địa chỉ, kết quả trung gian và trạng thái thực thi. Truy cập thanh ghi thường nhanh hơn truy cập RAM.

Một số thanh ghi quan trọng trong mô hình giảng dạy:

- **PC (Program Counter):** chứa địa chỉ chỉ thị tiếp theo cần lấy. Tên và cách cập nhật PC phụ thuộc kiến trúc tập lệnh.
- **IR (Instruction Register):** biểu diễn chỉ thị đang được giải mã hoặc thực thi trong mô hình CPU cơ bản.
- **Thanh ghi đa dụng:** giữ toán hạng và kết quả trung gian để CPU xử lý.
- **Thanh ghi trạng thái (flags/status):** lưu các điều kiện như kết quả bằng không, phép toán có nhớ hoặc tràn số, tùy kiến trúc.
- **SP (Stack Pointer):** trỏ đến vị trí đỉnh ngăn xếp theo quy ước của kiến trúc.

Trong sơ đồ CPU cổ điển còn có thể gặp MAR (*Memory Address Register*) và MDR/MBR (*Memory Data Register/Memory Buffer Register*). MAR giữ địa chỉ đang truy cập; MDR giữ dữ liệu đang trao đổi với bộ nhớ. Đây là cách mô tả hữu ích cho nguyên lý hoạt động, nhưng không nhất thiết là tên các thanh ghi phần mềm có thể nhìn thấy trên CPU hiện đại.

### Bộ nhớ và hệ thống kết nối

Bộ nhớ được tổ chức thành các vị trí có địa chỉ. Với bộ nhớ định địa chỉ theo byte (*byte-addressable memory*), mỗi địa chỉ thường xác định một byte. Một giá trị nhiều byte chiếm nhiều địa chỉ liên tiếp; cách ghép các byte thành một số phụ thuộc quy ước thứ tự byte (*endianness*).

Trong mô hình bus truyền thống, có thể phân biệt ba nhóm tín hiệu:

- **Bus địa chỉ:** chỉ ra vị trí bộ nhớ hoặc thiết bị mà CPU muốn truy cập. Trong mô hình đơn giản, CPU phát địa chỉ ra ngoài.
- **Bus dữ liệu:** chuyển nội dung được đọc hoặc ghi; thường hỗ trợ trao đổi theo cả hai chiều.
- **Bus điều khiển:** truyền tín hiệu như đọc, ghi, xác nhận hoàn tất, yêu cầu ngắt hoặc trạng thái sẵn sàng.

Độ rộng bus địa chỉ ảnh hưởng đến số vị trí có thể đánh địa chỉ trong một không gian nhất định. Độ rộng bus dữ liệu ảnh hưởng đến lượng dữ liệu có thể truyền trong mỗi lần trao đổi. Tuy nhiên, dung lượng bộ nhớ thực tế còn phụ thuộc thiết kế địa chỉ, giới hạn của bộ điều khiển, cách ánh xạ và cấu hình phần cứng.

Thiết bị vào/ra có thể được truy cập theo cơ chế **memory-mapped I/O**: thanh ghi điều khiển thiết bị xuất hiện trong không gian địa chỉ mà CPU có thể đọc hoặc ghi bằng các thao tác bộ nhớ. Một số kiến trúc còn có không gian cổng I/O riêng. Vì thế, không nên giả định mọi thiết bị đều được truy cập bằng cùng một lệnh đọc/ghi RAM.

## Chu trình lấy – giải mã – thực thi

CPU thực thi chương trình qua chu trình thường gọi là **fetch–decode–execute** (lấy chỉ thị – giải mã – thực thi). Mô hình này giúp hình dung cách một chuỗi bit trong bộ nhớ trở thành hành động của phần cứng.

~~~mermaid
flowchart TD
    A["PC xác định địa chỉ chỉ thị"] --> B["Fetch: lấy chỉ thị từ bộ nhớ"]
    B --> C["Đưa chỉ thị vào đường giải mã"]
    C --> D["Decode: xác định phép toán và toán hạng"]
    D --> E["Lấy toán hạng nếu cần"]
    E --> F["Execute: thực hiện phép toán"]
    F --> G["Write-back: ghi kết quả nếu cần"]
    G --> H["Cập nhật PC hoặc xử lý luồng điều khiển"]
    H --> A
~~~

Một lần thực thi chỉ thị có thể được mô tả theo các bước sau:

1. **Lấy chỉ thị (fetch):** CPU dùng địa chỉ trong PC để yêu cầu bộ nhớ cung cấp nội dung chỉ thị. Chỉ thị được đưa vào phần giải mã hoặc thanh ghi chỉ thị trong mô hình đơn giản.
2. **Cập nhật PC:** CPU thường cập nhật PC để trỏ đến chỉ thị kế tiếp theo thứ tự. Với chỉ thị có độ dài cố định, việc cập nhật có thể là cộng một lượng cố định; với chỉ thị có độ dài thay đổi, CPU phải xác định độ dài phù hợp. Một lệnh rẽ nhánh có thể thay PC bằng địa chỉ đích.
3. **Giải mã (decode):** bộ điều khiển xác định mã thao tác (*opcode*), loại toán hạng và cách truy cập toán hạng.
4. **Lấy toán hạng:** nếu chỉ thị cần dữ liệu từ thanh ghi, bộ nhớ hoặc thiết bị, CPU thực hiện các thao tác tương ứng. Không phải chỉ thị nào cũng cần đọc RAM.
5. **Thực thi (execute):** ALU hoặc đơn vị chức năng phù hợp thực hiện phép toán, tính địa chỉ, kiểm tra điều kiện hoặc xử lý điều khiển.
6. **Ghi kết quả (write-back):** kết quả được ghi vào thanh ghi hoặc bộ nhớ theo quy định của chỉ thị.
7. **Chuyển sang bước tiếp theo:** CPU tiếp tục lấy chỉ thị tại PC mới. Nếu có ngắt hoặc ngoại lệ, CPU có thể chuyển sang trình xử lý tương ứng theo cơ chế của kiến trúc.

Đây là chu trình khái niệm. CPU hiện đại thường chia công việc thành nhiều giai đoạn và chồng lấp việc thực hiện các chỉ thị (*pipelining*). Một số CPU còn phát hành hoặc hoàn tất nhiều chỉ thị trong một chu kỳ, thực hiện suy đoán và đổi thứ tự thực thi nội bộ. Dù vậy, kết quả quan sát được vẫn phải tuân theo các quy tắc kiến trúc mà chương trình dựa vào.

### Ví dụ: tăng một giá trị trong bộ nhớ

Giả sử một CPU giả định có chỉ thị dài 4 byte và hỗ trợ các lệnh sau. Đây là mã giả theo một tập lệnh minh họa, không phải cú pháp của một bộ xử lý cụ thể.

~~~asm
0x1000: LOAD  R1, [0x2000]   ; đọc giá trị tại địa chỉ 0x2000 vào R1
0x1004: ADD   R1, R1, #1     ; tăng R1 lên 1
0x1008: STORE [0x2000], R1   ; ghi R1 trở lại địa chỉ 0x2000
0x100C: HALT                ; dừng chương trình minh họa
~~~

Giả sử ban đầu **PC = 0x1000**, ô nhớ **0x2000** chứa số **41** và các chỉ thị có độ dài cố định 4 byte. Diễn biến chính:

| Chỉ thị | Hành động | Trạng thái sau khi thực hiện |
|---|---|---|
| LOAD R1, [0x2000] | CPU đọc dữ liệu tại 0x2000 | R1 = 41, PC = 0x1004 |
| ADD R1, R1, #1 | ALU cộng 41 + 1 | R1 = 42, PC = 0x1008 |
| STORE [0x2000], R1 | CPU ghi giá trị trong R1 ra bộ nhớ | M[0x2000] = 42, PC = 0x100C |
| HALT | CPU dừng luồng thực thi minh họa | Chương trình kết thúc |

Ví dụ cho thấy CPU lấy chỉ thị ở vùng địa chỉ 0x1000 trở đi, còn dữ liệu được truy cập tại 0x2000. Cả hai đều là nội dung bộ nhớ được định địa chỉ. Chỉ thị LOAD và STORE mô tả cách chương trình yêu cầu CPU trao đổi dữ liệu; bản thân CPU vẫn dùng chu trình lấy và giải mã để biết phải làm gì.

## Địa chỉ, biểu diễn chỉ thị và dữ liệu

CPU không lưu chương trình dưới dạng câu lệnh tiếng Việt hay mã nguồn C. Trình biên dịch hoặc hợp dịch chuyển chương trình thành **mã máy** phù hợp với tập lệnh của kiến trúc đích. Mỗi chỉ thị mã máy có một cách mã hóa, thường gồm mã thao tác và thông tin về toán hạng hoặc cách định địa chỉ.

Ví dụ về các dạng thông tin mà một chỉ thị có thể mã hóa:

- phép toán cần thực hiện, chẳng hạn cộng hoặc tải dữ liệu;
- thanh ghi nguồn và thanh ghi đích;
- giá trị tức thời (*immediate value*);
- địa chỉ hoặc độ lệch tương đối;
- phương thức định địa chỉ, chẳng hạn trực tiếp, gián tiếp qua thanh ghi hoặc tương đối với PC.

Các kiến trúc khác nhau có thể dùng chỉ thị có độ dài cố định hoặc thay đổi, số lượng thanh ghi khác nhau và cách định địa chỉ khác nhau. Vì vậy, một tệp thực thi được biên dịch cho một kiến trúc CPU không mặc nhiên chạy trực tiếp trên kiến trúc khác. Cần có chương trình được biên dịch phù hợp, lớp tương thích hoặc cơ chế mô phỏng/chuyển dịch thích hợp.

### Không gian địa chỉ và thứ tự byte

Địa chỉ là tên số mà CPU dùng để xác định vị trí cần truy cập. Một địa chỉ không nhất thiết tương ứng với một ô RAM độc lập có thể nhìn thấy trực tiếp: trong hệ thống hiện đại, địa chỉ ảo có thể được ánh xạ qua đơn vị quản lý bộ nhớ (*Memory Management Unit – MMU*) sang địa chỉ vật lý.

Khi lưu số nhiều byte, hai quy ước thường gặp là:

- **Little-endian:** byte có trọng số thấp nhất được đặt tại địa chỉ nhỏ nhất.
- **Big-endian:** byte có trọng số cao nhất được đặt tại địa chỉ nhỏ nhất.

Ví dụ, xét số 32 bit **0x12345678** được lưu bắt đầu tại địa chỉ **0x1000**:

| Địa chỉ | Little-endian | Big-endian |
|---|---:|---:|
| 0x1000 | 0x78 | 0x12 |
| 0x1001 | 0x56 | 0x34 |
| 0x1002 | 0x34 | 0x56 |
| 0x1003 | 0x12 | 0x78 |

Thứ tự byte ảnh hưởng đến cách diễn giải dữ liệu nhiều byte khi trao đổi giữa các hệ thống hoặc đọc tệp nhị phân. Nó không thay đổi ý nghĩa của mô hình chương trình lưu trong bộ nhớ: cả chỉ thị lẫn dữ liệu vẫn được mã hóa thành bit, còn quy tắc của kiến trúc quyết định cách diễn giải các bit đó.

## Kiến trúc von Neumann và kiến trúc Harvard

Kiến trúc von Neumann và kiến trúc Harvard đều mô tả cách tổ chức bộ xử lý và bộ nhớ, nhưng khác nhau ở cách tổ chức bộ nhớ dành cho chỉ thị và dữ liệu.

| Tiêu chí | von Neumann | Harvard |
|---|---|---|
| Bộ nhớ chỉ thị và dữ liệu | Dùng chung không gian bộ nhớ theo mô hình cổ điển | Có không gian hoặc bộ nhớ chỉ thị và dữ liệu tách biệt |
| Đường truy cập | Chỉ thị và dữ liệu có thể tranh chấp đường truyền dùng chung | Có thể truy cập chỉ thị và dữ liệu đồng thời qua các đường riêng |
| Tổ chức địa chỉ | Có thể dùng chung không gian địa chỉ | Có thể có không gian địa chỉ và cách truy cập riêng |
| Ưu điểm tiêu biểu | Linh hoạt, mô hình lập trình và tổ chức bộ nhớ tương đối thống nhất | Tăng khả năng truy cập song song; có thể tối ưu riêng cho từng loại bộ nhớ |
| Đánh đổi tiêu biểu | Truy cập chỉ thị và dữ liệu có thể cạnh tranh tài nguyên | Phần cứng và mô hình truy cập có thể phức tạp hơn |

Trong kiến trúc Harvard thuần túy, chỉ thị và dữ liệu nằm ở các không gian riêng. Một số vi điều khiển dùng bộ nhớ chương trình và bộ nhớ dữ liệu tách biệt rõ ràng. Điều này hữu ích khi cần đọc chỉ thị và dữ liệu đồng thời hoặc khi hai loại bộ nhớ có đặc tính khác nhau.

Nhiều CPU hiện đại được mô tả chính xác hơn là **Harvard sửa đổi** (*modified Harvard*). Ở cấp mô hình lập trình, chương trình thường thấy một không gian địa chỉ thống nhất. Nhưng bên trong CPU, cache chỉ thị (I-cache) và cache dữ liệu (D-cache) ở tầng gần lõi có thể tách biệt để hỗ trợ truy cập song song. Các tầng cache thấp hơn hoặc bộ nhớ chính có thể được tổ chức dùng chung. Do đó, không nên kết luận rằng một CPU hiện đại phải có toàn bộ chỉ thị và dữ liệu nằm trên cùng một chip RAM, hoặc rằng việc tách I-cache và D-cache làm nó không còn dùng mô hình chương trình lưu trong bộ nhớ.

## Nút thắt von Neumann và ảnh hưởng đến hiệu năng

Trong mô hình cổ điển, CPU dùng chung đường trao đổi với bộ nhớ cho cả việc lấy chỉ thị và đọc/ghi dữ liệu. Nếu CPU có thể xử lý nhanh hơn tốc độ bộ nhớ cung cấp chỉ thị và dữ liệu, CPU phải chờ. Sự giới hạn này thường được gọi là **nút thắt von Neumann** (*von Neumann bottleneck*).

Nút thắt này không chỉ là vấn đề độ rộng bus. Hiệu năng còn phụ thuộc độ trễ truy cập, băng thông, khả năng song song của bộ nhớ, cách bố trí dữ liệu, tỷ lệ cache hit và mức độ CPU có thể che giấu thời gian chờ. Một chương trình có nhiều lần truy cập bộ nhớ ngẫu nhiên có thể chậm dù số phép tính số học không lớn.

Các kỹ thuật thường dùng để giảm thời gian CPU phải chờ gồm:

- **Phân cấp bộ nhớ:** đặt các tầng lưu trữ có tốc độ, dung lượng và chi phí khác nhau theo khoảng cách đến CPU, chẳng hạn thanh ghi, cache L1/L2/L3, RAM và lưu trữ thứ cấp.
- **Cache:** giữ bản sao của chỉ thị hoặc dữ liệu được dùng gần đây hoặc có khả năng sớm được dùng lại. Khi truy cập trúng cache (*cache hit*), CPU tránh được một lần truy cập xuống tầng bộ nhớ chậm hơn.
- **Tách I-cache và D-cache:** cho phép CPU lấy chỉ thị và truy cập dữ liệu đồng thời ở tầng cache gần lõi.
- **Prefetch:** dự đoán vùng dữ liệu hoặc chỉ thị sắp cần và nạp trước để giảm thời gian chờ.
- **Pipeline và thực thi song song:** chồng lấp các giai đoạn xử lý hoặc khai thác nhiều đơn vị thực thi để tăng số chỉ thị hoàn tất trong một khoảng thời gian.
- **Tổ chức truy cập dữ liệu hợp lý:** cải thiện tính cục bộ không gian và thời gian, ví dụ xử lý tuần tự các phần tử liên tiếp thay vì truy cập rời rạc không cần thiết.

Cache không làm RAM biến mất và cũng không bảo đảm mọi truy cập đều nhanh. Nếu dữ liệu cần thiết không có trong cache, CPU vẫn phải lấy dữ liệu từ tầng thấp hơn. Vì vậy, khi phân tích hiệu năng, cần xem xét cả lượng tính toán lẫn cách chương trình truy cập bộ nhớ.

~~~mermaid
flowchart TD
    R["Thanh ghi CPU<br/>Nhanh nhất · dung lượng nhỏ"] --> L1["Cache L1"]
    L1 --> L2["Cache L2"]
    L2 --> L3["Cache L3 nếu có"]
    L3 --> RAM["Bộ nhớ chính RAM"]
    RAM --> SSD["Lưu trữ thứ cấp<br/>SSD hoặc HDD"]
~~~

Sơ đồ biểu diễn một thứ tự phân cấp phổ biến, không phải cấu hình bắt buộc của mọi máy tính. Cache có thể được chia sẻ giữa các lõi hoặc được tổ chức theo những cách khác nhau.

## Mô hình này xuất hiện trong hệ điều hành như thế nào?

Khi người dùng khởi chạy một chương trình, hệ điều hành và bộ nạp chương trình (*loader*) chuẩn bị môi trường để CPU thực thi mã máy. Tùy hệ thống, các bước thường bao gồm:

1. Đọc thông tin tệp thực thi và kiểm tra định dạng, kiến trúc đích.
2. Tạo không gian địa chỉ cho tiến trình và ánh xạ các vùng mã, dữ liệu, heap, stack cùng thư viện cần thiết.
3. Nạp nội dung cần thiết từ tệp vào bộ nhớ vật lý hoặc thiết lập ánh xạ để nội dung được nạp khi truy cập.
4. Thiết lập trạng thái ban đầu, bao gồm điểm bắt đầu thực thi và ngăn xếp.
5. Chuyển quyền điều khiển cho CPU tại điểm vào của chương trình.

CPU tiếp tục làm việc theo các quy tắc của tập lệnh. Hệ điều hành có thể tạm dừng một tiến trình và chuyển sang tiến trình khác. Khi chuyển ngữ cảnh (*context switch*), hệ điều hành lưu trạng thái CPU cần thiết của tiến trình hiện tại, chẳng hạn PC, thanh ghi và thông tin quản lý, rồi khôi phục trạng thái của tiến trình tiếp theo. Nhờ vậy, nhiều tiến trình có thể luân phiên sử dụng CPU dù tại một thời điểm mỗi lõi chỉ thực thi một luồng lệnh theo cách nhìn kiến trúc thông thường.

Không gian địa chỉ ảo giúp các tiến trình có vùng địa chỉ riêng và hỗ trợ bảo vệ bộ nhớ. MMU cùng bảng trang chuyển địa chỉ ảo thành địa chỉ vật lý và áp dụng quyền truy cập. Chẳng hạn, vùng mã có thể được đặt quyền chỉ đọc và thực thi, trong khi vùng dữ liệu có quyền đọc/ghi. Cách tổ chức này hỗ trợ cô lập tiến trình và giảm nguy cơ một chương trình vô tình ghi đè bộ nhớ của chương trình khác.

Như vậy, mô hình chương trình lưu trong bộ nhớ giải thích cách CPU lấy và thực thi chỉ thị; hệ điều hành bổ sung cơ chế nạp chương trình, ánh xạ địa chỉ, bảo vệ bộ nhớ và chia sẻ thời gian CPU giữa các tiến trình.

## Những hiểu lầm thường gặp

- **“Chỉ thị và dữ liệu giống nhau trong mọi tình huống.”** Cả hai đều là bit trong bộ nhớ, nhưng CPU diễn giải chúng theo ngữ cảnh và quy tắc của tập lệnh. Một chuỗi bit không tự nói lên nó là mã lệnh hay dữ liệu.
- **“CPU luôn đọc RAM cho mỗi chỉ thị.”** CPU thường lấy dữ liệu qua các tầng cache. Nhiều toán hạng nằm sẵn trong thanh ghi; chỉ khi cần mới phải truy cập tầng bộ nhớ phù hợp.
- **“von Neumann nghĩa là chỉ có một chip bộ nhớ.”** Đây là mô hình tổ chức logic. Hệ thống thực tế có thể có nhiều mô-đun RAM, cache, bộ điều khiển và thiết bị lưu trữ.
- **“Mọi chỉ thị mất một chu kỳ CPU.”** Thời gian thực thi phụ thuộc chỉ thị, vi kiến trúc, cache, pipeline, phụ thuộc dữ liệu và nhiều yếu tố khác.
- **“Máy tính hiện đại đã bỏ kiến trúc von Neumann vì có I-cache và D-cache riêng.”** Nhiều hệ thống vẫn giữ mô hình lập trình với không gian địa chỉ thống nhất, đồng thời dùng cấu trúc Harvard sửa đổi bên trong CPU.
- **“PC luôn tăng đúng một đơn vị.”** PC được cập nhật theo độ dài chỉ thị và quy tắc của kiến trúc; lệnh rẽ nhánh, gọi hàm, ngắt hoặc ngoại lệ có thể thay đổi luồng điều khiển.

## Cách vận dụng khi phân tích một hệ thống

Khi cần giải thích một chương trình đang chạy, có thể lần lượt đặt các câu hỏi:

1. Mã máy của chương trình nằm ở vùng địa chỉ nào và được nạp bằng cách nào?
2. PC đang trỏ đến chỉ thị nào? Chỉ thị tiếp theo sẽ được xác định ra sao?
3. Chỉ thị cần toán hạng từ thanh ghi, cache, RAM hay thiết bị vào/ra?
4. CPU sẽ thực hiện phép toán nào và ghi kết quả ở đâu?
5. Truy cập bộ nhớ có thể bị giới hạn bởi độ trễ, băng thông hay cache miss không?
6. Hệ điều hành và MMU áp dụng quyền truy cập nào cho vùng nhớ đó?

Các câu hỏi này kết nối kiến trúc máy tính với những chủ đề rộng hơn của khoa học máy tính: trình biên dịch tạo mã máy, hệ điều hành nạp và lập lịch tiến trình, hệ thống bộ nhớ quyết định hiệu năng, còn thiết bị vào/ra đưa dữ liệu giữa máy tính và môi trường bên ngoài.

## Ghi nhớ

Mô hình chương trình lưu trong bộ nhớ đặt chương trình và dữ liệu vào bộ nhớ dưới dạng bit, để CPU có thể lấy chỉ thị, giải mã và thực thi chúng. Kiến trúc von Neumann mô tả cách tổ chức cổ điển trong đó chỉ thị và dữ liệu dùng chung hệ thống bộ nhớ và đường trao đổi. Mô hình này làm máy tính trở nên linh hoạt vì cùng một phần cứng có thể chạy nhiều chương trình khác nhau.

Khi CPU phát triển nhanh, việc cung cấp chỉ thị và dữ liệu trở thành một yếu tố giới hạn hiệu năng. Cache, phân cấp bộ nhớ, pipeline và các kỹ thuật dự đoán giúp giảm thời gian chờ. Máy tính hiện đại thường kết hợp mô hình lập trình von Neumann với những đặc điểm Harvard sửa đổi ở cấp vi kiến trúc. Nắm được sự phân biệt này giúp giải thích chính xác hơn cách một chương trình được lưu, thực thi và tối ưu trên hệ thống thực tế.

