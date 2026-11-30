# Đường dữ liệu và bộ điều khiển trong một bộ xử lý

Một bộ xử lý thực thi chương trình bằng cách lặp lại việc lấy lệnh, giải mã lệnh, thực hiện phép toán và cập nhật trạng thái của máy tính. Để chu trình đó diễn ra, các giá trị phải được chuyển đến đúng nơi, các phép tính phải được thực hiện đúng thời điểm và kết quả phải được ghi vào đúng thanh ghi hoặc vùng nhớ. Hai phần phối hợp để thực hiện công việc này là **đường dữ liệu** (*datapath*) và **bộ điều khiển** (*control unit*).

Đường dữ liệu chứa các phần tử lưu trữ, khối tính toán và đường kết nối để di chuyển hoặc biến đổi dữ liệu. Bộ điều khiển diễn giải lệnh đang thực thi rồi phát ra các tín hiệu điều khiển nhằm chọn nguồn dữ liệu, chọn phép toán và cho phép ghi kết quả. Có thể hình dung đường dữ liệu là nơi dữ liệu đi qua và được xử lý, còn bộ điều khiển quyết định dữ liệu cần đi theo đường nào và mỗi khối cần làm gì.

Hai thành phần này là nền tảng để hiểu cách một CPU hiện thực tập lệnh, vì sao các lệnh khác nhau cần những đường xử lý khác nhau, và vì sao thiết kế bộ xử lý phải cân bằng giữa tốc độ, độ phức tạp phần cứng và khả năng khai thác bộ nhớ. Trong kiến thức nền tảng về hệ thống máy tính, việc hiểu sự phối hợp này giúp kết nối kiến trúc CPU với logic số, bộ nhớ, biên dịch và hiệu năng chương trình.

## 1. Từ tập lệnh đến cách CPU thực thi

**Kiến trúc tập lệnh** (*Instruction Set Architecture — ISA*) quy định những gì phần mềm có thể quan sát: tập lệnh, cách mã hóa lệnh, số lượng và ý nghĩa thanh ghi, kiểu dữ liệu, chế độ định địa chỉ, hành vi của bộ nhớ và các ngoại lệ được kiến trúc định nghĩa. Chẳng hạn, một lệnh cộng có thể yêu cầu CPU cộng hai giá trị trong thanh ghi rồi ghi tổng vào một thanh ghi đích.

ISA không bắt buộc CPU phải dùng một sơ đồ mạch duy nhất. Nhiều bộ xử lý có thể thực hiện cùng một ISA bằng những **vi kiến trúc** (*microarchitecture*) khác nhau. Một thiết kế có thể thực hiện mỗi lệnh trong một chu kỳ dài; thiết kế khác có thể chia công việc thành nhiều chu kỳ; một thiết kế khác nữa có thể dùng đường ống, thực thi ngoài thứ tự hoặc nhiều đơn vị thực thi song song.

Đường dữ liệu và bộ điều khiển thuộc về cách hiện thực vi kiến trúc:

- Đường dữ liệu cung cấp các thao tác vật lý cần thiết để thực hiện lệnh: đọc thanh ghi, cộng địa chỉ, so sánh, truy cập bộ nhớ và ghi kết quả.
- Bộ điều khiển chuyển ý nghĩa của lệnh thành các tín hiệu chi phối những thao tác đó.
- Trạng thái của bộ xử lý, như bộ đếm chương trình và nội dung các thanh ghi, thay đổi theo kết quả thực thi và các điều kiện điều khiển.

Vì vậy, khi đọc một sơ đồ CPU, cần phân biệt **dữ liệu** với **tín hiệu điều khiển**. Dữ liệu có thể là toán hạng, địa chỉ hoặc kết quả. Tín hiệu điều khiển thường là các bit trạng thái dùng để chọn một đầu vào, kích hoạt ghi hoặc chỉ định phép toán. Một tín hiệu điều khiển không mang tổng của phép cộng; nó yêu cầu ALU thực hiện phép cộng trên các toán hạng đang được đưa đến ALU.

## 2. Những khối chính của đường dữ liệu

Một đường dữ liệu cơ bản thường có các khối sau. Tên và cách bố trí cụ thể thay đổi theo ISA và vi kiến trúc, nhưng vai trò khái niệm vẫn tương tự.

| Khối | Vai trò |
|---|---|
| Bộ đếm chương trình (PC) | Giữ địa chỉ lệnh sẽ được lấy tiếp theo. |
| Bộ nhớ lệnh hoặc bộ đệm lệnh | Cung cấp mã lệnh tại địa chỉ do PC chỉ ra. Trong CPU hiện đại, việc truy cập thường đi qua bộ nhớ đệm lệnh. |
| Bộ giải mã lệnh | Tách opcode, trường thanh ghi, trường hàm và trường tức thời từ mã lệnh. Việc giải mã có thể được phối hợp với bộ điều khiển. |
| Tệp thanh ghi (*register file*) | Lưu các giá trị mà lệnh có thể đọc và ghi trực tiếp. Tệp thanh ghi thường có nhiều cổng đọc và ít nhất một cổng ghi. |
| ALU | Thực hiện các phép toán số học và logic như cộng, trừ, AND, OR, XOR và so sánh. |
| Bộ tạo giá trị tức thời | Trích xuất, ghép và mở rộng dấu trường hằng số được mã hóa trong lệnh. |
| Bộ dịch hoặc khối so sánh | Thực hiện dịch bit hoặc hỗ trợ đánh giá điều kiện nhánh; một số chức năng có thể nằm ngay trong ALU. |
| Bộ chọn kênh (MUX) | Chọn một trong nhiều nguồn đầu vào dựa trên tín hiệu điều khiển. |
| Giao diện bộ nhớ dữ liệu | Gửi địa chỉ và yêu cầu đọc/ghi dữ liệu. Phía sau giao diện thường là cache và hệ thống bộ nhớ. |
| Thanh ghi trạng thái hoặc thanh ghi đường ống | Giữ trạng thái giữa các chu kỳ; trong CPU có đường ống, chúng lưu dữ liệu và tín hiệu điều khiển giữa các giai đoạn. |

### Bộ đếm chương trình và đường đi của lệnh

PC giữ địa chỉ của lệnh hiện tại hoặc lệnh sẽ được lấy, tùy cách mô tả ở từng giai đoạn của vi kiến trúc. Sau khi lấy một lệnh tuần tự, CPU thường chọn địa chỉ lệnh kế tiếp bằng cách cộng độ dài lệnh vào PC. Với lệnh có độ dài cố định 32 bit, địa chỉ kế tiếp thường là PC cộng 4 byte. ISA hỗ trợ lệnh có độ dài thay đổi hoặc lệnh nén có thể dùng độ dài khác.

Không phải lúc nào CPU cũng đi đến lệnh kế tiếp theo thứ tự địa chỉ. Lệnh nhánh, lệnh nhảy, lời gọi hàm, trở về từ hàm, ngắt hoặc ngoại lệ có thể yêu cầu nạp một địa chỉ khác vào PC. Vì vậy, đường dữ liệu thường có một bộ chọn để quyết định nguồn của PC tiếp theo: địa chỉ tuần tự, địa chỉ đích nhánh, địa chỉ nhảy hoặc địa chỉ xử lý ngoại lệ.

### Tệp thanh ghi

Tệp thanh ghi là nơi lưu các toán hạng thường xuyên được dùng. Đọc thanh ghi thường nhanh hơn truy cập bộ nhớ chính và có độ trễ dễ dự đoán hơn. Một lệnh cộng hai thanh ghi cần đọc hai toán hạng và ghi một kết quả, nên tệp thanh ghi thường được thiết kế với hai cổng đọc và một cổng ghi trong mô hình cơ bản.

Mỗi cổng đọc nhận số hiệu thanh ghi cần đọc và cung cấp giá trị tương ứng. Cổng ghi nhận số hiệu thanh ghi đích, dữ liệu cần ghi và tín hiệu cho phép ghi. Khi tín hiệu cho phép ghi không được kích hoạt, nội dung thanh ghi không đổi. Một số ISA quy định một thanh ghi luôn đọc ra giá trị 0; trong trường hợp đó, phần cứng có thể xử lý quy tắc này bằng cách bỏ qua việc ghi vào thanh ghi ấy.

### ALU và các phép toán

ALU (*Arithmetic Logic Unit*) nhận các toán hạng và mã phép toán, sau đó tạo kết quả. Với phép cộng, đầu ra là tổng; với phép AND, mỗi bit đầu ra là AND của hai bit đầu vào tương ứng. ALU cũng có thể cung cấp các điều kiện như kết quả bằng 0, âm hoặc có tràn theo quy ước kiến trúc.

Không phải mọi ISA đều biểu diễn cờ trạng thái giống nhau. Một số ISA có thanh ghi cờ được cập nhật bởi phép toán; một số ISA kiểm tra trực tiếp quan hệ giữa hai toán hạng hoặc dùng kết quả so sánh để quyết định nhánh. Vì thế, khi đọc sơ đồ, hãy xem tín hiệu cờ là một đầu ra phục vụ điều khiển nếu vi kiến trúc có sử dụng nó, thay vì giả định mọi CPU đều có cùng một tập cờ.

### Bộ chọn kênh và kết nối

Một khối tính toán có thể nhận dữ liệu từ nhiều nguồn. Ví dụ, đầu vào thứ hai của ALU có thể đến từ thanh ghi nguồn thứ hai hoặc từ giá trị tức thời được mở rộng dấu. MUX đặt tại điểm hội tụ của các đường dữ liệu để chọn nguồn phù hợp.

Đường nối trong sơ đồ thường được vẽ thành các mũi tên hoặc bus. Bus dữ liệu có thể rộng 32, 64 bit hoặc rộng khác tùy thiết kế. Đường điều khiển thường chỉ rộng một hoặc vài bit. Khi một sơ đồ có nhiều mũi tên giao nhau, không nên mặc định rằng mọi đường đều nối với nhau: cần dựa vào điểm nối, ký hiệu và hướng mũi tên của sơ đồ.

## 3. Sơ đồ khái quát về sự phối hợp

Sơ đồ dưới đây mô tả một đường dữ liệu đơn giản ở mức khái niệm. Nó không phải sơ đồ mạch hoàn chỉnh của một dòng CPU cụ thể. Các khối cache, xử lý ngoại lệ, dự đoán nhánh và đường ống có thể làm cấu trúc thực tế phức tạp hơn.

~~~mermaid
flowchart TB
    PC["Bộ đếm chương trình (PC)"] --> IM["Bộ nhớ / cache lệnh"]
    IM --> DEC["Giải mã lệnh"]
    DEC --> RF["Tệp thanh ghi"]
    RF -->|Toán hạng A, B| MUX["Các bộ chọn đầu vào"]
    IMM["Tạo giá trị tức thời"] --> MUX
    MUX --> ALU["ALU / khối so sánh"]
    ALU -->|Địa chỉ hiệu dụng| DM["Cache / giao diện bộ nhớ dữ liệu"]
    DM --> WB["Bộ chọn kết quả ghi"]
    ALU --> WB
    WB -->|Dữ liệu ghi| RF
    PC --> BT["Tính địa chỉ nhánh"]
    IMM --> BT
    BT --> NPC["Bộ chọn PC tiếp theo"]
    PC --> NPC
    ALU -->|Điều kiện nhánh| NPC
    NPC --> PC
    CU["Bộ điều khiển"] -.-> DEC
    DEC --> CU
    CU -.-> RF
    CU -.-> MUX
    CU -.-> ALU
    CU -.-> DM
    CU -.-> WB
    CU -.-> NPC
~~~

Các mũi tên liền biểu diễn đường dữ liệu chính. Các đường nét đứt biểu diễn tín hiệu điều khiển do bộ điều khiển phát ra. Bộ điều khiển nhận thông tin từ lệnh đã giải mã và, khi cần, từ các điều kiện do đường dữ liệu cung cấp. Nó không nhất thiết nằm thành một khối vật lý tách biệt trong mọi CPU; đây là cách chia chức năng để dễ hiểu và thiết kế.

## 4. Một lệnh đi qua đường dữ liệu như thế nào?

Để hiểu một lệnh, có thể lần theo các công việc logic sau. Một vi kiến trúc đơn giản có thể thực hiện chúng trong một chu kỳ hoặc nhiều chu kỳ; CPU có đường ống có thể thực hiện các phần của nhiều lệnh cùng lúc.

1. **Lấy lệnh (fetch):** PC cung cấp địa chỉ. Bộ nhớ hoặc cache lệnh trả về mã lệnh. Phần cứng cũng tính địa chỉ tuần tự có thể dùng cho lệnh kế tiếp.
2. **Giải mã (decode):** CPU xác định loại lệnh, các thanh ghi nguồn và đích, trường hàm, trường tức thời và những thuộc tính cần thiết khác. Bộ điều khiển bắt đầu xác định chuỗi thao tác cần thực hiện.
3. **Đọc toán hạng và chuẩn bị dữ liệu:** Tệp thanh ghi cung cấp các giá trị nguồn. Nếu lệnh chứa hằng số, bộ tạo giá trị tức thời tạo ra giá trị đúng độ rộng và đúng cách mở rộng.
4. **Thực thi (execute):** ALU thực hiện phép toán, tính địa chỉ hiệu dụng hoặc hỗ trợ kiểm tra điều kiện nhánh.
5. **Truy cập bộ nhớ (memory access):** Với lệnh tải hoặc lưu, CPU dùng địa chỉ hiệu dụng để đọc hoặc ghi dữ liệu. Lệnh số học chỉ trên thanh ghi thường không cần truy cập bộ nhớ dữ liệu.
6. **Ghi kết quả (write-back):** Kết quả từ ALU, dữ liệu đọc từ bộ nhớ hoặc một giá trị khác được chọn làm dữ liệu ghi vào thanh ghi đích nếu lệnh yêu cầu.

Đây là các **giai đoạn chức năng**, không phải cam kết rằng mỗi giai đoạn tương ứng đúng một chu kỳ. Một thiết kế có thể gộp nhiều giai đoạn trong một chu kỳ, chia một giai đoạn thành nhiều chu kỳ hoặc chồng lấp chúng bằng đường ống.

## 5. Bộ điều khiển biến lệnh thành tín hiệu

Bộ điều khiển (*control unit*) đọc thông tin đã giải mã để xác định thao tác nào được phép diễn ra. Trong một CPU đơn giản, bộ điều khiển có thể nhận opcode và trường hàm của lệnh, sau đó tạo ra các tín hiệu điều khiển cho tệp thanh ghi, MUX, ALU, giao diện bộ nhớ và bộ chọn PC.

Một số tín hiệu thường gặp trong mô hình giảng dạy:

| Tín hiệu hoặc nhóm tín hiệu | Ý nghĩa |
|---|---|
| RegWrite | Cho phép ghi vào tệp thanh ghi. |
| ALUSrc | Chọn toán hạng thứ hai của ALU từ thanh ghi hay từ giá trị tức thời. |
| ALUControl | Chỉ định ALU thực hiện cộng, trừ, logic, so sánh hoặc phép toán khác. |
| MemRead | Yêu cầu đọc dữ liệu từ giao diện bộ nhớ. |
| MemWrite | Yêu cầu ghi dữ liệu vào giao diện bộ nhớ. |
| WritebackSelect | Chọn nguồn dữ liệu ghi về thanh ghi, chẳng hạn kết quả ALU, dữ liệu tải hoặc địa chỉ trả về. |
| Branch / NextPCSelect | Cho phép nhánh và chọn nguồn địa chỉ PC tiếp theo. |
| Width / SignMode | Chọn kích thước truy cập và cách mở rộng dữ liệu tải nếu ISA yêu cầu. |

Tên tín hiệu chỉ là quy ước của sơ đồ. Một CPU thật có thể mã hóa nhiều lựa chọn thành các trường điều khiển khác, kết hợp logic vào một khối hoặc dùng tín hiệu nội bộ có tên khác. Điều cần nắm là **mỗi tín hiệu điều khiển có tác dụng cụ thể lên một phần của đường dữ liệu**.

### Bộ điều khiển nối dây cứng

Trong điều khiển nối dây cứng (*hardwired control*), các mạch logic tổ hợp và mạch trạng thái tạo tín hiệu điều khiển từ opcode, trường hàm, trạng thái hiện tại và các điều kiện đầu vào. Cách này có thể tạo đường điều khiển nhanh, phù hợp với các chuỗi thao tác được thiết kế trực tiếp. Khi tập lệnh hoặc trình tự điều khiển phức tạp hơn, logic có thể trở nên khó thiết kế và kiểm chứng.

### Bộ điều khiển vi chương trình

Trong điều khiển vi chương trình (*microprogrammed control*), một số thao tác điều khiển được mô tả bằng các vi lệnh lưu trong bộ nhớ điều khiển. Mỗi vi lệnh có thể chỉ định một nhóm thao tác nội bộ và cách chuyển đến vi lệnh tiếp theo. Cách này giúp mô tả các chuỗi thao tác phức tạp theo dạng có cấu trúc, nhưng việc truy cập và giải mã vi lệnh cũng có chi phí.

Hai cách trên là hai mô hình tổ chức điều khiển, không phải ranh giới tuyệt đối giữa các họ CPU. Một bộ xử lý hiện đại có thể kết hợp logic nối dây cứng với vi mã cho một số chức năng hoặc trường hợp đặc biệt. Không nên suy luận rằng mọi CPU thuộc một họ ISA đều dùng duy nhất một cách điều khiển.

## 6. Theo dấu bốn loại lệnh

Các ví dụ sau dùng cú pháp gần với RISC-V để minh họa luồng dữ liệu. Tên thanh ghi và cách mã hóa cụ thể phụ thuộc ISA; mục tiêu ở đây là nhận ra khối nào cung cấp dữ liệu và tín hiệu nào điều khiển thao tác.

### Lệnh cộng hai thanh ghi

~~~asm
add x5, x6, x7
~~~

Lệnh yêu cầu đọc giá trị trong x6 và x7, cộng chúng rồi ghi tổng vào x5.

| Bước | Hoạt động trên đường dữ liệu | Điều khiển tương ứng |
|---|---|---|
| Đọc toán hạng | Tệp thanh ghi cung cấp x6 và x7. | Chọn x6, x7 làm hai thanh ghi nguồn. |
| Thực thi | ALU cộng hai giá trị. | ALUControl chọn phép cộng; ALUSrc chọn đầu vào thứ hai từ thanh ghi. |
| Ghi kết quả | Tổng được đưa về cổng ghi của tệp thanh ghi. | RegWrite được bật; WritebackSelect chọn kết quả ALU; thanh ghi đích là x5. |

Lệnh này không cần đọc hoặc ghi bộ nhớ dữ liệu. Nếu bộ điều khiển bật MemRead hoặc MemWrite cho lệnh cộng thanh ghi trong mô hình đơn giản, đó là dấu hiệu cần kiểm tra lại việc giải mã lệnh.

### Lệnh tải dữ liệu từ bộ nhớ

~~~asm
lw x5, 12(x6)
~~~

Lệnh tải một từ dữ liệu từ địa chỉ bằng giá trị trong x6 cộng độ dời 12 byte, rồi ghi dữ liệu đọc được vào x5. Giá trị trong x6 là **địa chỉ cơ sở**; kết quả cộng là **địa chỉ hiệu dụng**.

1. Tệp thanh ghi đọc x6.
2. Bộ tạo giá trị tức thời tạo độ dời 12 theo quy tắc của ISA.
3. ALU cộng địa chỉ cơ sở với độ dời để tạo địa chỉ hiệu dụng.
4. Giao diện bộ nhớ gửi yêu cầu đọc tại địa chỉ đó. Cache có thể đáp ứng yêu cầu; nếu cache miss, CPU có thể phải chờ dữ liệu từ cấp bộ nhớ tiếp theo.
5. Bộ chọn kết quả ghi chọn dữ liệu đọc từ bộ nhớ và đưa về tệp thanh ghi.
6. Bộ điều khiển bật MemRead và RegWrite, đồng thời chọn giá trị tức thời làm toán hạng thứ hai của ALU và chọn dữ liệu bộ nhớ làm nguồn ghi về.

Địa chỉ hiệu dụng được tính trong ALU không phải là dữ liệu tải. Đây là hai giá trị khác nhau: địa chỉ dùng để xác định nơi đọc, còn dữ liệu trả về mới là giá trị được ghi vào x5.

### Lệnh lưu dữ liệu vào bộ nhớ

~~~asm
sw x5, 12(x6)
~~~

Lệnh lưu nội dung x5 vào địa chỉ bằng x6 cộng 12. Đường dữ liệu cần x6 để tính địa chỉ và x5 làm dữ liệu cần ghi. ALU tính địa chỉ hiệu dụng; giao diện bộ nhớ nhận địa chỉ cùng dữ liệu từ x5 rồi thực hiện ghi.

Với lệnh này, MemWrite được bật và MemRead tắt trong mô hình cơ bản. RegWrite tắt vì lệnh không cập nhật thanh ghi đích. Phân biệt địa chỉ hiệu dụng với dữ liệu lưu giúp tránh nhầm rằng giá trị tính từ x6 và 12 chính là dữ liệu được ghi.

### Lệnh nhánh có điều kiện

~~~asm
beq x5, x6, label
~~~

Lệnh yêu cầu chuyển điều khiển đến label nếu hai thanh ghi bằng nhau. Đường dữ liệu đọc x5 và x6, khối so sánh hoặc ALU kiểm tra điều kiện bằng nhau, còn phần tính địa chỉ tạo địa chỉ đích nhánh từ PC và độ dời của lệnh theo quy tắc ISA.

Bộ điều khiển kết hợp loại lệnh với kết quả so sánh. Nếu điều kiện đúng, bộ chọn PC tiếp theo lấy địa chỉ đích nhánh; nếu sai, CPU tiếp tục với địa chỉ tuần tự. Với lệnh nhánh, tín hiệu điều khiển PC phụ thuộc cả **loại lệnh** lẫn **kết quả điều kiện**. Chỉ giải mã opcode mà không xét điều kiện sẽ không đủ để quyết định có chuyển nhánh hay không.

## 7. Ba cách tổ chức đường dữ liệu phổ biến

Cùng một tập lệnh có thể được thực thi bằng các cách tổ chức khác nhau. Ba mô hình sau giúp thấy mối quan hệ giữa đường dữ liệu, bộ điều khiển và hiệu năng.

| Mô hình | Cách thực hiện | Ưu điểm và giới hạn |
|---|---|---|
| Đơn chu kỳ (*single-cycle*) | Mỗi lệnh hoàn thành trong một chu kỳ. Đường dữ liệu phải nối đủ các khối cần thiết cho lệnh dài nhất. | Dễ mô hình hóa vì một lệnh có một chu kỳ. Chu kỳ đồng hồ phải đủ dài cho đường xử lý chậm nhất, nên phần cứng có thể không được khai thác hiệu quả với lệnh đơn giản. |
| Đa chu kỳ (*multi-cycle*) | Một lệnh được chia thành nhiều bước ở các chu kỳ khác nhau. Một số khối phần cứng có thể được dùng lại ở các bước. | Chu kỳ đồng hồ có thể ngắn hơn và phần cứng được chia sẻ. Bộ điều khiển cần theo dõi trạng thái và trình tự bước; số chu kỳ mỗi lệnh có thể khác nhau. |
| Đường ống (*pipeline*) | Chia quá trình thực thi thành các giai đoạn và chồng lấp các lệnh khác nhau. | Tăng thông lượng khi đường ống hoạt động tốt. Cần xử lý phụ thuộc dữ liệu, xung đột tài nguyên và thay đổi luồng điều khiển. |

### Đường ống và tín hiệu điều khiển

Một đường ống minh họa có thể gồm các giai đoạn IF (lấy lệnh), ID (giải mã và đọc thanh ghi), EX (thực thi), MEM (truy cập bộ nhớ) và WB (ghi kết quả). Khi một lệnh ở EX, lệnh tiếp theo có thể ở ID và một lệnh khác có thể ở IF.

Các thanh ghi đường ống đặt giữa những giai đoạn để giữ dữ liệu và thông tin cần thiết cho chu kỳ sau. Những tín hiệu điều khiển được tạo ra khi giải mã phải đi cùng lệnh đến giai đoạn sử dụng chúng. Ví dụ, quyết định ghi thanh ghi có thể được xác định từ sớm nhưng chỉ được áp dụng ở giai đoạn WB. Nếu tín hiệu điều khiển bị gắn nhầm với lệnh kế tiếp, CPU có thể ghi sai thanh ghi hoặc thực hiện nhầm thao tác bộ nhớ.

Đường ống tạo ra một số tình huống cần điều phối:

- **Phụ thuộc dữ liệu (data hazard):** Một lệnh cần kết quả mà lệnh trước chưa ghi xong. CPU có thể chuyển tiếp kết quả trực tiếp từ giai đoạn sau về đầu vào đang cần, hoặc tạm dừng một hay nhiều giai đoạn (*stall*).
- **Xung đột cấu trúc (structural hazard):** Hai thao tác cùng cần một tài nguyên phần cứng tại cùng thời điểm. Thiết kế có thể nhân đôi tài nguyên, tách cổng truy cập hoặc chèn chu kỳ chờ.
- **Phụ thuộc điều khiển (control hazard):** CPU chưa biết chắc lệnh tiếp theo sau một nhánh. CPU có thể chờ quyết định, dự đoán hướng nhánh hoặc hủy các lệnh đã lấy theo đường dự đoán sai (*flush*).

Những cơ chế này cho thấy bộ điều khiển của CPU có đường ống phải quản lý trạng thái của nhiều lệnh cùng lúc. Nó cần phối hợp các tín hiệu dừng, chuyển tiếp, vô hiệu hóa và chọn PC, trong khi vẫn giữ đúng hành vi mà ISA quy định.

## 8. Đường dữ liệu và hiệu năng CPU

Hiệu năng thực thi không chỉ phụ thuộc vào tốc độ xung nhịp. Một cách phân tích cơ bản là:

$$
T_{\text{CPU}} = N_{\text{lệnh}} \times CPI \times T_{\text{chu kỳ}}
$$

Trong đó:

- \(T_{\text{CPU}}\) là thời gian CPU dùng để thực thi chương trình.
- \(N_{\text{lệnh}}\) là số lệnh được thực thi.
- \(CPI\) là số chu kỳ trung bình trên mỗi lệnh.
- \(T_{\text{chu kỳ}}\) là thời gian của một chu kỳ đồng hồ.

Đường dữ liệu ảnh hưởng đến những thao tác có thể hoàn thành trong một chu kỳ và những tài nguyên có thể hoạt động song song. Bộ điều khiển ảnh hưởng đến số chu kỳ cần dùng, việc dừng đường ống, cách xử lý nhánh và việc phân phối thao tác đến các đơn vị thực thi.

Ví dụ, trong thiết kế đơn chu kỳ, đường truyền từ PC qua bộ nhớ lệnh, giải mã, đọc thanh ghi, ALU, bộ nhớ dữ liệu và đường ghi kết quả có thể là đường tới hạn đối với lệnh tải. Nếu đường tới hạn quá dài, chu kỳ đồng hồ phải tăng theo. Trong thiết kế đa chu kỳ hoặc đường ống, công việc được chia nhỏ để giảm thời gian mỗi giai đoạn, nhưng đổi lại có chi phí cho thanh ghi trạng thái, điều khiển và các tình huống phụ thuộc.

Độ trễ bộ nhớ cũng ảnh hưởng trực tiếp đến hoạt động của đường dữ liệu. Khi một lần tải dữ liệu được cache đáp ứng, lệnh có thể tiếp tục nhanh hơn so với trường hợp cache miss phải truy cập cấp bộ nhớ chậm hơn. CPU hiện đại thường có cơ chế để che giấu một phần độ trễ này bằng thực thi song song, nhưng độ trễ và băng thông bộ nhớ vẫn là giới hạn quan trọng.

Khi đánh giá một thiết kế, cần xem đồng thời:

- Độ rộng đường dữ liệu và số lượng cổng đọc/ghi của các khối.
- Số lượng và loại đơn vị thực thi có thể hoạt động đồng thời.
- Độ trễ của các đường kết nối và MUX.
- Thời gian truy cập cache và bộ nhớ.
- Số chu kỳ chờ do phụ thuộc dữ liệu hoặc nhánh.
- Độ phức tạp của logic điều khiển và khả năng đạt tần số mục tiêu.

Một ALU nhanh hơn chưa chắc làm toàn bộ chương trình chạy nhanh hơn nếu phần lớn thời gian bị mất do chờ bộ nhớ hoặc do phụ thuộc dữ liệu. Tương tự, tăng tần số đồng hồ không tự động cải thiện hiệu năng nếu số chu kỳ trên mỗi lệnh tăng đủ nhiều.

## 9. Cách đọc sơ đồ hoặc lần vết một lệnh

Khi phân tích một sơ đồ đường dữ liệu, hãy bắt đầu từ yêu cầu của lệnh thay vì cố ghi nhớ hình dạng sơ đồ. Một trình tự thực hành hữu ích là:

1. Xác định lệnh cần làm gì: phép toán thanh ghi, tải, lưu, nhánh hay nhảy.
2. Liệt kê các giá trị phải đọc: thanh ghi nguồn, hằng số tức thời, PC hoặc dữ liệu từ bộ nhớ.
3. Xác định khối tạo ra từng giá trị: tệp thanh ghi, bộ tạo tức thời, bộ cộng địa chỉ hay bộ nhớ.
4. Theo dõi các MUX: mỗi MUX cần chọn nguồn nào để đưa dữ liệu đến khối tiếp theo?
5. Xác định thao tác ghi trạng thái: thanh ghi nào được ghi, bộ nhớ có được ghi không, PC tiếp theo lấy từ đâu?
6. Đối chiếu từng thao tác với tín hiệu điều khiển tương ứng.

Ví dụ, với lệnh tải, có thể lập một bản ghi ngắn như sau:

| Câu hỏi | Câu trả lời |
|---|---|
| Đọc gì? | Thanh ghi cơ sở và độ dời trong lệnh. |
| Tính gì? | Địa chỉ hiệu dụng bằng địa chỉ cơ sở cộng độ dời. |
| Truy cập ở đâu? | Giao diện bộ nhớ dữ liệu tại địa chỉ hiệu dụng. |
| Ghi gì? | Dữ liệu trả về được ghi vào thanh ghi đích. |
| Bộ điều khiển cần làm gì? | Chọn độ dời làm toán hạng ALU, yêu cầu đọc bộ nhớ, chọn dữ liệu bộ nhớ để ghi về và bật cho phép ghi thanh ghi. |

Cách lần vết này cũng hữu ích khi gỡ lỗi mô phỏng CPU. Nếu lệnh tải tạo đúng địa chỉ nhưng ghi sai giá trị, cần kiểm tra đường dữ liệu trả về và MUX ghi kết quả. Nếu lệnh lưu ghi đúng dữ liệu vào sai địa chỉ, cần kiểm tra việc đọc thanh ghi cơ sở, mở rộng độ dời và phép cộng địa chỉ. Nếu nhánh luôn được thực hiện, hãy kiểm tra cả phép so sánh lẫn logic kết hợp điều kiện với tín hiệu nhánh.

## 10. Những nhầm lẫn thường gặp

- **Cho rằng ALU chính là CPU:** ALU chỉ là một khối tính toán. CPU còn cần bộ điều khiển, thanh ghi, đường lấy lệnh, giao diện bộ nhớ và các cơ chế quản lý trạng thái.
- **Cho rằng bộ điều khiển trực tiếp mang dữ liệu:** Bộ điều khiển phát tín hiệu chọn và cho phép thao tác. Dữ liệu thực tế đi qua các bus và khối trong đường dữ liệu.
- **Cho rằng mọi lệnh đều dùng mọi khối:** Lệnh cộng thanh ghi không cần đọc bộ nhớ dữ liệu; lệnh lưu không cần ghi thanh ghi đích; lệnh nhánh có thể không tạo kết quả số học để ghi về.
- **Cho rằng mỗi giai đoạn chức năng là một chu kỳ:** Fetch, decode, execute, memory và write-back là cách chia công việc. Số chu kỳ thực tế phụ thuộc cách tổ chức vi kiến trúc.
- **Cho rằng đường ống làm một lệnh riêng lẻ luôn hoàn thành nhanh hơn:** Đường ống chủ yếu tăng thông lượng bằng cách chồng lấp nhiều lệnh. Độ trễ của một lệnh có thể vẫn trải qua nhiều giai đoạn.
- **Cho rằng tên tín hiệu trong mọi sơ đồ là giống nhau:** Tên và cách mã hóa tín hiệu thay đổi. Cần đọc ý nghĩa và điểm tác động của tín hiệu trong sơ đồ đang xét.

## 11. Tự kiểm tra mức độ hiểu

Hãy thử trả lời các câu hỏi sau bằng cách lần theo dữ liệu và tín hiệu điều khiển:

1. Với một lệnh cộng hai thanh ghi, vì sao bộ điều khiển cần chọn cả hai thanh ghi nguồn và bật cho phép ghi thanh ghi đích?
2. Với một lệnh tải, vì sao địa chỉ hiệu dụng và dữ liệu được tải là hai giá trị khác nhau?
3. Với một lệnh lưu, khối nào cung cấp địa chỉ, khối nào cung cấp dữ liệu cần ghi và vì sao không cần bật RegWrite?
4. Với một lệnh nhánh, vì sao quyết định chọn PC tiếp theo cần kết hợp opcode với kết quả so sánh?
5. Vì sao đường ống cần cơ chế chuyển tiếp hoặc dừng khi một lệnh phụ thuộc vào kết quả của lệnh trước?

Nếu có thể chỉ ra nguồn của từng toán hạng, đường đi qua các khối, thao tác cập nhật trạng thái và tín hiệu điều khiển tương ứng, bạn đã nắm được cách đọc một đường dữ liệu cơ bản.

## Kết luận

Đường dữ liệu cung cấp các khối và kết nối để CPU lưu trữ, di chuyển, tính toán và truy cập dữ liệu. Bộ điều khiển giải mã yêu cầu của lệnh rồi phối hợp những khối đó bằng các tín hiệu điều khiển. Sự phối hợp này quyết định cách lệnh được thực thi, cách trạng thái bộ xử lý thay đổi và cách CPU sử dụng tài nguyên trong từng chu kỳ.

Khi kết nối đường dữ liệu với bộ điều khiển, có thể giải thích được quá trình từ mã lệnh đến kết quả, hiểu sự khác nhau giữa thiết kế đơn chu kỳ, đa chu kỳ và đường ống, đồng thời nhận ra vì sao phụ thuộc dữ liệu và độ trễ bộ nhớ ảnh hưởng đến hiệu năng. Đây là nền tảng để tiếp tục nghiên cứu kiến trúc bộ xử lý, hệ thống bộ nhớ và các cơ chế thực thi của hệ điều hành.
