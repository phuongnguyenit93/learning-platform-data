# Kiến trúc tập lệnh và vi kiến trúc: cùng giao diện, khác cách thực hiện

Trong module **Computer Science System Foundations**, kiến trúc máy tính giải thích cách phần cứng thực thi chương trình và cung cấp nền tảng cho hệ điều hành, trình biên dịch và phần mềm hệ thống. Một khái niệm quan trọng là sự khác nhau giữa **kiến trúc tập lệnh** (*Instruction Set Architecture – ISA*) và **vi kiến trúc** (*microarchitecture*). ISA mô tả giao diện mà phần mềm nhìn thấy và dựa vào; vi kiến trúc mô tả cách một bộ xử lý cụ thể hiện thực giao diện đó bằng các mạch và cơ chế bên trong.

Hai CPU có thể dùng cùng ISA nên chạy được cùng một chương trình máy, nhưng có pipeline, cache, số lõi, bộ dự đoán nhánh và hiệu năng rất khác nhau. Ngược lại, hai CPU có thiết kế vi kiến trúc tương tự vẫn có thể không chạy cùng mã nhị phân nếu chúng triển khai các ISA khác nhau. Phân biệt hai lớp này giúp hiểu tính tương thích phần mềm, cách trình biên dịch tạo mã và vì sao tốc độ chương trình không chỉ phụ thuộc vào xung nhịp CPU.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Định nghĩa ISA và mô tả những gì ISA quy định cho phần mềm.
- Phân biệt ISA với ABI, vi kiến trúc và cách triển khai mạch điện tử.
- Nhận diện các thành phần ISA như tập lệnh, thanh ghi kiến trúc, kiểu dữ liệu, chế độ địa chỉ và mô hình bộ nhớ.
- Giải thích vì sao các bộ xử lý có cùng ISA có thể có vi kiến trúc và hiệu năng khác nhau.
- Mô tả vai trò của pipeline, thực thi ngoài thứ tự, dự đoán nhánh và cache.
- Phân biệt hazard dữ liệu, hazard điều khiển và hazard cấu trúc ở mức khái quát.
- Giải thích mối liên hệ giữa ISA, trình biên dịch, mã máy và hiệu năng chương trình.
- Đọc một ví dụ đơn giản để xác định phần nào thuộc giao diện ISA và phần nào thuộc cách CPU thực thi.

## 1. Hai lớp mô tả của một bộ xử lý

Khi viết chương trình, lập trình viên thường làm việc với ngôn ngữ cấp cao như C, C++, Rust hoặc Java. Trình biên dịch và runtime cuối cùng phải tạo ra hoặc thực thi các thao tác mà CPU hiểu được. CPU cung cấp một tập quy tắc để phần mềm yêu cầu phép toán, truy cập thanh ghi, đọc/ghi bộ nhớ và điều khiển luồng thực thi. Tập quy tắc này là ISA.

Khi một nhà sản xuất thiết kế CPU, họ phải chọn cách tổ chức các đơn vị xử lý để thực hiện những quy tắc đó. Họ có thể dùng pipeline ngắn hoặc dài, một hay nhiều đơn vị thực thi, bộ dự đoán nhánh đơn giản hoặc phức tạp, cache lớn hoặc nhỏ, thực thi theo thứ tự hoặc ngoài thứ tự. Những lựa chọn đó thuộc vi kiến trúc.

Có thể hình dung mối quan hệ như sau:

```mermaid
flowchart TB
    SW[Phần mềm và mã máy] --> ISA[ISA: giao diện kiến trúc]
    ISA --> U1[Vi kiến trúc CPU A]
    ISA --> U2[Vi kiến trúc CPU B]
    ISA --> U3[Vi kiến trúc CPU C]
    U1 --> HW1[Mạch và transistor của CPU A]
    U2 --> HW2[Mạch và transistor của CPU B]
    U3 --> HW3[Mạch và transistor của CPU C]
```

Phần mềm dựa trên ISA để biết một lệnh có ý nghĩa gì và trạng thái kiến trúc sẽ thay đổi ra sao. Vi kiến trúc quyết định lệnh đó được giải mã, chia nhỏ, lập lịch và thực thi bằng phần cứng như thế nào.

## 2. ISA là gì?

**Instruction Set Architecture (ISA)** là đặc tả giao diện giữa phần mềm và bộ xử lý. ISA định nghĩa tập thao tác mà CPU phải hỗ trợ và trạng thái kiến trúc mà chương trình có thể quan sát. Một ISA thường quy định những nhóm nội dung sau.

### Tập lệnh và ngữ nghĩa lệnh

ISA định nghĩa các lệnh có thể thực thi, chẳng hạn:

- Lệnh số học: cộng, trừ, nhân, chia.
- Lệnh logic và bit: AND, OR, XOR, dịch bit.
- Lệnh tải và lưu: đọc dữ liệu từ bộ nhớ vào thanh ghi, ghi dữ liệu từ thanh ghi ra bộ nhớ.
- Lệnh điều khiển luồng: nhảy, rẽ nhánh có điều kiện, gọi hàm và quay về.
- Lệnh đặc quyền hoặc hệ thống: thao tác trạng thái hệ thống, quản lý bộ nhớ hoặc xử lý sự kiện đặc biệt, tùy ISA.

Không chỉ tên lệnh, ISA còn định nghĩa **ngữ nghĩa** của từng lệnh. Ví dụ, lệnh cộng lấy toán hạng từ đâu, ghi kết quả vào đâu, có cập nhật cờ trạng thái hay không, và hành vi ra sao khi xảy ra tràn số theo quy tắc của ISA.

### Thanh ghi kiến trúc

ISA định nghĩa các thanh ghi mà mã máy có thể truy cập trực tiếp, chẳng hạn thanh ghi số nguyên, thanh ghi dấu phẩy động, thanh ghi vector, bộ đếm chương trình hoặc thanh ghi trạng thái. Số lượng, độ rộng và vai trò của các thanh ghi này ảnh hưởng đến cách trình biên dịch phân bổ biến và sinh lệnh.

Vi kiến trúc có thể chứa thêm nhiều thanh ghi vật lý hơn số thanh ghi kiến trúc. Ví dụ, một CPU thực thi ngoài thứ tự có thể đổi tên các thanh ghi kiến trúc sang tập thanh ghi vật lý lớn hơn để nhiều lệnh độc lập chạy song song. Sự đổi tên này không làm thay đổi số thanh ghi mà chương trình nhìn thấy theo ISA.

### Kiểu dữ liệu và kích thước toán hạng

ISA quy định các độ rộng dữ liệu và cách lệnh diễn giải chúng, ví dụ số nguyên 8, 16, 32 hoặc 64 bit, số dấu phẩy động, dữ liệu vector và các kiểu dữ liệu đặc thù khác. ISA cũng xác định cách mở rộng dấu, cắt bớt kết quả, xử lý căn chỉnh hoặc biểu diễn địa chỉ trong các ngữ cảnh được hỗ trợ.

### Chế độ địa chỉ và truy cập bộ nhớ

Lệnh cần xác định toán hạng nằm trong thanh ghi, là hằng số trong mã lệnh hay ở địa chỉ bộ nhớ. ISA quy định các chế độ địa chỉ, ví dụ địa chỉ trực tiếp, địa chỉ cơ sở cộng độ lệch hoặc địa chỉ tính từ thanh ghi chỉ số.

ISA cũng định nghĩa các quy tắc kiến trúc liên quan đến truy cập bộ nhớ: kích thước thao tác, yêu cầu căn chỉnh, thứ tự quan sát đọc/ghi giữa các luồng và các quy tắc liên quan đến bộ nhớ ảo. Những quy tắc này tạo hợp đồng để trình biên dịch và hệ điều hành có thể dựa vào.

### Ngoại lệ, ngắt và mức đặc quyền

ISA thường mô tả cách CPU phản ứng khi có điều kiện đặc biệt như lệnh không hợp lệ, chia cho 0, lỗi trang nhớ hoặc ngắt phần cứng. Nó cũng có thể định nghĩa các mức đặc quyền và những lệnh chỉ được thực thi ở chế độ phù hợp. Các chi tiết này cho phép hệ điều hành quản lý tiến trình, bảo vệ bộ nhớ và điều khiển thiết bị.

### Mã hóa lệnh

ISA xác định cách lệnh được biểu diễn trong mã máy: trường opcode, thanh ghi nguồn/đích, hằng số và các trường khác. Một ISA có thể dùng mã lệnh có độ dài cố định hoặc biến đổi. Cách mã hóa ảnh hưởng đến độ phức tạp giải mã và mật độ mã, nhưng không tự quyết định toàn bộ hiệu năng của CPU.

## 3. Vi kiến trúc là gì?

**Vi kiến trúc** là cách một nhà thiết kế tổ chức phần cứng để hiện thực ISA. Nó mô tả các khối chức năng, đường dữ liệu, pipeline, cache, bộ dự đoán, bộ lập lịch lệnh, bộ đệm và cách chúng phối hợp.

Hai bộ xử lý cùng ISA có thể khác nhau ở:

- Số lõi CPU và khả năng chạy nhiều luồng phần cứng.
- Độ rộng pipeline và số lệnh có thể giải mã hoặc phát đi trong một chu kỳ.
- Số lượng, loại và độ trễ của các đơn vị thực thi.
- Dung lượng, độ kết hợp và độ trễ của cache L1, L2, L3.
- Bộ dự đoán nhánh và khả năng thực thi suy đoán.
- Cơ chế thực thi ngoài thứ tự và kích thước reorder buffer.
- Băng thông truy cập RAM, bộ điều khiển bộ nhớ và liên kết nội bộ.
- Mức tiêu thụ điện, giới hạn nhiệt và chiến lược điều chỉnh xung nhịp.

Các khác biệt này không nhất thiết thay đổi kết quả kiến trúc mà chương trình quan sát. Chúng chủ yếu thay đổi số chu kỳ cần thiết, thông lượng lệnh, năng lượng tiêu thụ và đặc tính hiệu năng.

## 4. Ví dụ: cùng một lệnh, nhiều cách thực hiện

Giả sử ISA có lệnh cộng hai thanh ghi và ghi kết quả vào thanh ghi đích:

```asm
ADD R3, R1, R2   ; R3 = R1 + R2
```

ISA quy định rằng lệnh lấy giá trị từ `R1` và `R2`, thực hiện phép cộng theo độ rộng đã xác định và ghi kết quả vào `R3`. Chương trình không cần biết phép cộng được thực hiện bởi một ALU duy nhất hay một cụm mạch phức tạp.

Một vi kiến trúc đơn giản có thể thực hiện lệnh theo các bước tuần tự:

```text
Lấy lệnh -> Giải mã -> Đọc thanh ghi -> ALU cộng -> Ghi kết quả
```

Một vi kiến trúc rộng hơn có thể giải mã nhiều lệnh trong một chu kỳ, đưa phép cộng vào một đơn vị số học đang rảnh và ghi kết quả khi lệnh hoàn tất. Một CPU thực thi ngoài thứ tự có thể thực hiện phép cộng trước một lệnh cũ đang chờ dữ liệu bộ nhớ, miễn là vẫn bảo toàn các phụ thuộc và kết quả kiến trúc theo quy tắc ISA.

Với phần mềm, cả hai CPU đều thực hiện cùng ngữ nghĩa của `ADD`. Khác biệt nằm ở cách phần cứng đạt đến kết quả đó và mất bao lâu.

## 5. Pipeline: chia việc thực thi thành các giai đoạn

**Pipeline** chia quá trình xử lý lệnh thành nhiều giai đoạn để các lệnh khác nhau có thể được xử lý chồng lấp. Một mô hình nhập môn thường dùng năm giai đoạn:

1. **IF (Instruction Fetch):** lấy lệnh từ cache hoặc bộ nhớ.
2. **ID (Instruction Decode):** giải mã lệnh và đọc thanh ghi nguồn.
3. **EX (Execute):** thực hiện phép toán hoặc tính địa chỉ.
4. **MEM (Memory Access):** truy cập bộ nhớ dữ liệu nếu lệnh cần.
5. **WB (Write Back):** ghi kết quả về thanh ghi kiến trúc.

Nếu mỗi giai đoạn mất một chu kỳ và không có phụ thuộc hay dừng pipeline, nhiều lệnh có thể được xử lý đồng thời ở các giai đoạn khác nhau:

```text
Chu kỳ       1    2    3    4    5    6    7
Lệnh 1      IF   ID   EX   MEM  WB
Lệnh 2           IF   ID   EX   MEM  WB
Lệnh 3                IF   ID   EX   MEM  WB
Lệnh 4                     IF   ID   EX   MEM  WB
```

Pipeline không làm một lệnh đơn lẻ nhất thiết hoàn tất nhanh hơn theo số chu kỳ từ đầu đến cuối; lợi ích chính là tăng thông lượng lệnh khi pipeline được lấp đầy. Độ trễ của một lệnh và thông lượng toàn pipeline là hai đại lượng khác nhau.

Các CPU hiện đại có thể dùng pipeline sâu hơn hoặc nhiều đường xử lý song song. Sơ đồ năm giai đoạn chỉ là mô hình khái niệm, không mô tả chính xác mọi vi kiến trúc.

### Các loại hazard

Pipeline có thể gặp những tình huống khiến lệnh sau chưa thể tiếp tục:

- **Data hazard:** lệnh sau cần kết quả mà lệnh trước chưa tạo ra hoặc chưa công bố.
- **Control hazard:** CPU chưa biết nhánh điều khiển sẽ đi theo hướng nào.
- **Structural hazard:** nhiều lệnh cần cùng một tài nguyên phần cứng tại thời điểm không thể phục vụ đồng thời.

CPU có thể xử lý bằng forwarding, stall, dự đoán nhánh, nhân bản tài nguyên hoặc các cơ chế lập lịch khác. Những cơ chế này thuộc vi kiến trúc vì chúng quyết định cách thực hiện để tuân thủ ngữ nghĩa ISA.

## 6. Thực thi ngoài thứ tự và đổi tên thanh ghi

Trong một chương trình, một số lệnh phụ thuộc kết quả của lệnh trước, nhưng nhiều lệnh khác độc lập. **Out-of-order execution** cho phép CPU thực hiện một lệnh độc lập trước khi một lệnh cũ hơn hoàn tất, nhằm tận dụng các đơn vị thực thi đang rảnh.

Ví dụ:

```asm
LOAD R1, [A]       ; có thể phải chờ dữ liệu từ cache/RAM
ADD  R2, R3, R4    ; độc lập với LOAD
MUL  R5, R6, R7    ; độc lập với hai lệnh trên
ADD  R8, R1, R9    ; phụ thuộc kết quả LOAD
```

Nếu lệnh `LOAD` bị chờ do cache miss, CPU có thể thực hiện `ADD R2, R3, R4` và `MUL R5, R6, R7` trước. Lệnh cuối vẫn phải chờ `R1` có dữ liệu. Nhờ vậy, CPU khai thác được phần công việc độc lập thay vì để mọi đơn vị thực thi nhàn rỗi.

### Đổi tên thanh ghi (register renaming)

Mã máy nhìn thấy một tập thanh ghi kiến trúc hữu hạn. Nhưng nếu nhiều lệnh ghi cùng một thanh ghi đích ở các thời điểm khác nhau, có thể xuất hiện phụ thuộc giả do tên thanh ghi được tái sử dụng.

CPU ngoài thứ tự có thể ánh xạ thanh ghi kiến trúc sang các thanh ghi vật lý. Việc đổi tên giúp tách những lần ghi độc lập và giảm một số phụ thuộc giả, trong khi vẫn bảo toàn giá trị mà chương trình nhìn thấy theo ISA.

### Retirement và trạng thái kiến trúc

Một CPU ngoài thứ tự có thể thực thi lệnh theo thứ tự khác mã nguồn, nhưng cần bảo đảm trạng thái kiến trúc cuối cùng phù hợp với thứ tự được ISA cho phép. Nhiều thiết kế dùng **reorder buffer** hoặc cơ chế tương tự để hoàn tất (*retire/commit*) kết quả theo thứ tự chương trình đối với các lệnh cần bảo đảm trạng thái chính xác.

Điều này cũng hỗ trợ xử lý ngoại lệ chính xác (*precise exceptions*): khi một lệnh gây ngoại lệ, CPU có thể trình bày trạng thái kiến trúc như thể các lệnh trước đã hoàn tất và các lệnh sau chưa có hiệu lực kiến trúc. Chi tiết triển khai tùy vi kiến trúc.

## 7. Dự đoán nhánh và thực thi suy đoán

Lệnh rẽ nhánh làm thay đổi địa chỉ lệnh kế tiếp. Nếu CPU chờ đến khi biết chắc nhánh có được lấy hay không mới lấy lệnh tiếp theo, pipeline có thể bị dừng. **Branch predictor** dự đoán hướng nhánh hoặc đích nhánh để CPU tiếp tục lấy và thực thi lệnh.

Nếu dự đoán đúng, CPU tránh được một phần thời gian chờ. Nếu dự đoán sai, các lệnh đã thực thi trên đường dự đoán có thể bị loại bỏ khỏi trạng thái kiến trúc và CPU phải chuyển sang đường đúng. Công việc đã làm có thể tiêu tốn tài nguyên dù kết quả không được commit.

**Speculative execution** cho phép CPU thực hiện công việc trước khi mọi điều kiện điều khiển được xác nhận. Cơ chế này tăng khả năng tận dụng phần cứng nhưng phải giữ trạng thái kiến trúc đúng theo ISA. Các lỗ hổng side-channel như họ Spectre cho thấy tác động vi kiến trúc của thực thi suy đoán đôi khi có thể để lại dấu vết gián tiếp qua cache dù kết quả suy đoán bị hủy. Đây là ví dụ cho thấy phần mềm có thể quan sát một số tác động vi kiến trúc thông qua thời gian, dù ISA không coi chúng là kết quả kiến trúc thông thường.

## 8. Cache và hệ thống phân cấp bộ nhớ

CPU thường nhanh hơn RAM rất nhiều. Nếu mỗi lệnh tải dữ liệu đều phải chờ truy cập RAM, hiệu năng sẽ bị giới hạn nghiêm trọng. **Cache** giữ bản sao của các lệnh và dữ liệu được truy cập thường xuyên hoặc gần đây để giảm độ trễ.

Một hệ thống phổ biến có nhiều cấp cache:

- **L1:** nhỏ và rất nhanh, thường tách instruction cache và data cache.
- **L2:** lớn hơn L1 và thường riêng cho từng lõi hoặc cụm lõi.
- **L3/LLC:** cache cấp cuối, thường được nhiều lõi chia sẻ.
- **RAM:** dung lượng lớn hơn nhưng độ trễ cao hơn cache.

Khi CPU cần dữ liệu, nó tìm theo hệ thống phân cấp. Nếu dữ liệu có trong cache, đó là **cache hit**. Nếu không có, đó là **cache miss** và CPU phải lấy dữ liệu từ cấp thấp hơn. Cache miss có thể làm pipeline phải chờ hoặc tìm công việc khác để thực thi.

Vi kiến trúc quyết định dung lượng cache, associativity, chính sách thay thế, prefetcher và cách nhiều lõi chia sẻ cache. ISA thường không quy định chương trình phải có cache L1 bao nhiêu KB hoặc cache hit mất bao nhiêu chu kỳ. Vì vậy, hai CPU cùng ISA có thể có hiệu năng khác nhau rõ rệt với workload phụ thuộc bộ nhớ.

### Cache coherence trên hệ thống nhiều lõi

Khi nhiều lõi có cache riêng, một lõi có thể giữ bản sao của dòng cache mà lõi khác cũng đang đọc hoặc ghi. Hệ thống cần cơ chế **cache coherence** để duy trì các quy tắc nhất quán cho dữ liệu chia sẻ. Các giao thức như MESI hoặc biến thể của nó là ví dụ ở mức vi kiến trúc.

ISA và mô hình bộ nhớ xác định những gì phần mềm được phép giả định về thứ tự và khả năng quan sát giữa các luồng. Vi kiến trúc dùng coherence protocol, interconnect và các cơ chế khác để thực hiện các bảo đảm đó. Không nên đồng nhất cache coherence với toàn bộ memory consistency: coherence chủ yếu nói về thứ tự cập nhật của một vị trí nhớ, còn consistency quy định quan hệ thứ tự quan sát giữa nhiều thao tác bộ nhớ.

## 9. Cùng ISA không có nghĩa cùng hiệu năng

Một ISA có thể được hiện thực bởi nhiều dòng CPU với mục tiêu khác nhau: tiết kiệm điện cho thiết bị di động, hiệu năng cao cho máy chủ, chi phí thấp cho thiết bị nhúng hoặc thông lượng lớn cho máy tính cá nhân.

Ví dụ, các bộ xử lý cùng hỗ trợ một ISA có thể khác nhau ở:

| Thành phần vi kiến trúc | Thiết kế A | Thiết kế B | Ảnh hưởng có thể thấy |
|---|---|---|---|
| Số lõi | Ít lõi | Nhiều lõi | B ảnh hưởng tốt hơn với workload song song đủ lớn |
| Độ rộng phát lệnh | Hẹp | Rộng | B có thể phát nhiều lệnh mỗi chu kỳ nếu có đủ lệnh độc lập |
| Cache | Dung lượng nhỏ | Dung lượng lớn hơn | B có thể giảm cache miss cho một số workload |
| Branch predictor | Đơn giản | Phức tạp | B có thể giảm penalty của nhánh khó dự đoán |
| Out-of-order window | Nhỏ | Lớn | B có thể tìm nhiều lệnh độc lập hơn khi có độ trễ |
| Công suất/điện năng | Ưu tiên tiết kiệm điện | Ưu tiên hiệu năng đỉnh | Đánh đổi giữa tốc độ, nhiệt và pin |

Những đặc điểm này là ví dụ định tính. Thiết kế lớn hơn không luôn nhanh hơn với mọi chương trình; hiệu quả phụ thuộc workload, compiler, bộ nhớ và giới hạn năng lượng.

## 10. ISA khác nhau không nhất thiết chạy cùng mã nhị phân

Một chương trình máy được mã hóa cho một ISA thường không thể chạy trực tiếp trên CPU chỉ hỗ trợ ISA khác. Ví dụ, mã máy x86-64 không tự động chạy trên CPU chỉ hỗ trợ AArch64, vì mã hóa lệnh, thanh ghi, quy tắc gọi hàm và ngữ nghĩa kiến trúc khác nhau.

Muốn chạy phần mềm trên ISA khác, thường cần một trong các cách:

- Biên dịch lại mã nguồn cho ISA đích.
- Dùng runtime hoặc trình thông dịch hỗ trợ ISA đích.
- Dùng giả lập hoặc binary translation để chuyển lệnh từ ISA nguồn sang ISA đích.
- Dùng môi trường ảo hóa phù hợp khi phần cứng và hypervisor hỗ trợ kiến trúc tương ứng; ảo hóa thông thường không tự biến một ISA thành ISA khác.

Khả năng tương thích còn phụ thuộc phiên bản và phần mở rộng ISA. Hai CPU cùng họ ISA có thể khác nhau về extension được hỗ trợ. Một binary dùng lệnh mở rộng chỉ chạy được nếu CPU đích hỗ trợ extension đó hoặc phần mềm có đường thay thế phù hợp.

## 11. Ví dụ về các họ ISA

Một số họ ISA phổ biến:

- **x86-64:** ISA 64-bit phát triển từ họ x86, phổ biến trên máy tính cá nhân và máy chủ. Mã lệnh có độ dài biến đổi và có nhiều lệnh phức tạp; CPU có thể giải mã chúng thành các micro-op nội bộ.
- **AArch64:** trạng thái thực thi 64-bit của kiến trúc Arm A-profile, phổ biến trong thiết bị di động, máy chủ và máy tính cá nhân. Tập lệnh A64 dùng mã lệnh 32-bit có độ dài cố định.
- **RISC-V:** ISA mở, có thiết kế mô-đun với tập lệnh cơ sở và các extension tùy chọn như integer, multiply/divide, atomic và vector.

Đây là các ISA, không phải tên của một vi kiến trúc duy nhất. Mỗi họ có nhiều CPU với pipeline, cache, số lõi và mục tiêu thiết kế khác nhau. Ví dụ, hai bộ xử lý AArch64 có thể được xây dựng bởi hai nhà sản xuất khác nhau và có vi kiến trúc rất khác nhau nhưng vẫn chạy mã máy AArch64 phù hợp.

### RISC và CISC

Các thuật ngữ **RISC** (*Reduced Instruction Set Computer*) và **CISC** (*Complex Instruction Set Computer*) thường mô tả xu hướng thiết kế ISA:

- RISC thường hướng tới tập lệnh có cấu trúc tương đối đơn giản, định dạng dễ giải mã và mô hình load/store rõ ràng.
- CISC thường có nhiều dạng lệnh và chế độ địa chỉ phong phú, một lệnh có thể mô tả thao tác phức tạp hơn.

Đây là phân loại lịch sử và xu hướng thiết kế, không phải ranh giới tuyệt đối. CPU x86-64 hiện đại có thể giải mã lệnh CISC thành micro-op gần với thao tác RISC nội bộ; CPU dựa trên ISA RISC vẫn có pipeline, thực thi ngoài thứ tự và cơ chế phức tạp. Không thể suy ra vi kiến trúc đơn giản chỉ từ nhãn RISC hay CISC.

## 12. ISA, ABI và hợp đồng với phần mềm

ISA thường bị nhầm với **ABI** (*Application Binary Interface*). Hai khái niệm có liên quan nhưng khác phạm vi:

| Khái niệm | Mô tả | Ví dụ |
|---|---|---|
| ISA | Quy tắc mã máy và trạng thái kiến trúc mà CPU thực thi | Lệnh, thanh ghi kiến trúc, mô hình bộ nhớ |
| ABI | Quy tắc nhị phân để các thành phần phần mềm tương tác | Calling convention, cách truyền tham số, bố cục kiểu dữ liệu, quy tắc liên kết |
| Microarchitecture | Cách phần cứng hiện thực ISA | Pipeline, cache, scheduler, branch predictor |

Ví dụ, ISA quy định có những thanh ghi nào và lệnh gọi/nhảy hoạt động ra sao. ABI quy định tham số hàm được đặt trong những thanh ghi nào, thanh ghi nào caller-saved hoặc callee-saved, cách trả kết quả và cách tổ chức stack. Trình biên dịch cần tuân thủ cả ISA lẫn ABI để tạo chương trình có thể chạy và liên kết đúng trên nền tảng.

Một CPU hỗ trợ đúng ISA vẫn có thể không chạy được một chương trình nhị phân nếu hệ điều hành, ABI, thư viện hoặc định dạng executable không tương thích. Vì vậy, tương thích phần mềm không chỉ phụ thuộc ISA.

## 13. Mô hình hiệu năng: từ lệnh ISA đến chu kỳ CPU

Một cách phân tích hiệu năng cơ bản dùng ba đại lượng:

- **Instruction count (IC):** số lệnh mà chương trình thực thi.
- **CPI (Cycles Per Instruction):** số chu kỳ trung bình cho mỗi lệnh.
- **Clock rate:** số chu kỳ CPU trong một giây.

Thời gian CPU có thể được xấp xỉ bằng:

\[
T_{CPU} = IC \times CPI \times T_{cycle}
\]

Trong đó \(T_{cycle}\) là thời gian một chu kỳ; vì \(T_{cycle} = 1 / f\), ta cũng có:

\[
T_{CPU} = \frac{IC \times CPI}{f}
\]

ISA ảnh hưởng đến tập lệnh và số lệnh mà trình biên dịch cần tạo ra. Vi kiến trúc ảnh hưởng mạnh đến CPI, khả năng chồng lấp lệnh, cache miss, dự đoán nhánh và tần số hoạt động. Trình biên dịch cũng có thể thay đổi instruction count bằng tối ưu hóa, vectorization hoặc lựa chọn lệnh ISA mở rộng.

Ví dụ, chương trình A thực thi 1 tỷ lệnh với CPI trung bình 1,5 trên CPU 3 GHz:

\[
T_A = \frac{1 \times 10^9 \times 1{,}5}{3 \times 10^9} = 0{,}5\ \text{s}
\]

Nếu CPU B cùng ISA thực thi workload đó với CPI 1,0 và xung nhịp 2,5 GHz:

\[
T_B = \frac{1 \times 10^9 \times 1{,}0}{2{,}5 \times 10^9} = 0{,}4\ \text{s}
\]

Trong ví dụ, CPU B có xung nhịp thấp hơn nhưng hoàn thành nhanh hơn nhờ CPI thấp hơn. Đây là minh họa đơn giản; trong thực tế IC có thể khác do compiler và extension, còn CPI thay đổi theo dữ liệu, cache, nhánh và mức song song.

### IPC và thông lượng lệnh

**IPC** (*Instructions Per Cycle*) là số lệnh hoàn tất hoặc được tính theo một quy ước đo trong mỗi chu kỳ. Trong mô hình đơn giản, IPC xấp xỉ nghịch đảo CPI. Với CPU superscalar, IPC có thể lớn hơn 1 vì CPU có thể hoàn tất nhiều lệnh trong một chu kỳ. Tuy nhiên, IPC phụ thuộc workload và cách đo; một CPU có IPC cao trong một chương trình không nhất thiết có hiệu năng tổng thể cao hơn ở chương trình khác.

Không nên so sánh CPU chỉ bằng GHz hoặc IPC. Hãy đo thời gian hoàn tất workload đại diện, đồng thời xem mức tiêu thụ năng lượng, throughput và giới hạn nhiệt.

## 14. Phần cứng phải giữ đúng ngữ nghĩa ISA

Vi kiến trúc được tự do chọn cách thực thi, nhưng phải tạo ra kết quả kiến trúc phù hợp với ISA. Điều này đặt ra một số yêu cầu:

- Lệnh phải cập nhật thanh ghi và bộ nhớ theo ngữ nghĩa được định nghĩa.
- Các ngoại lệ phải được báo theo quy tắc kiến trúc.
- Thực thi ngoài thứ tự không được làm phần mềm quan sát trạng thái kiến trúc sai.
- Dự đoán nhánh sai phải được phục hồi trạng thái kiến trúc.
- Cache và hệ thống nhiều lõi phải đáp ứng mô hình bộ nhớ của ISA.
- Các mức đặc quyền và cơ chế bảo vệ phải được thực thi đúng.

Nhờ hợp đồng này, nhà sản xuất có thể cải tiến vi kiến trúc qua nhiều thế hệ mà không yêu cầu lập trình viên viết lại mọi chương trình. Một chương trình biên dịch cho cùng ISA và ABI có thể chạy trên nhiều CPU tương thích, dù tốc độ và mức tiêu thụ điện khác nhau.

## 15. Quy trình phân tích một CPU hoặc chương trình

Khi đọc tài liệu CPU hoặc điều tra hiệu năng, hãy phân tách câu hỏi theo lớp:

1. **ISA nào được hỗ trợ?** Xác định họ kiến trúc, độ rộng, extension và chế độ thực thi.
2. **Phần mềm cần ABI nào?** Kiểm tra calling convention, hệ điều hành, định dạng executable và thư viện.
3. **Vi kiến trúc được tổ chức ra sao?** Xem số lõi, pipeline, độ rộng phát lệnh, cache, branch predictor và khả năng out-of-order.
4. **Workload thực hiện loại lệnh nào?** Xác định tính toán số học, truy cập bộ nhớ, nhánh, vectorization và mức song song.
5. **Nút thắt nằm ở đâu?** Phân biệt giới hạn thực thi, cache miss, băng thông RAM, branch misprediction, I/O hoặc giới hạn điện/nhiệt.
6. **Đo trên workload đại diện:** so sánh thời gian hoàn tất, throughput, latency và năng lượng trong điều kiện tương đương.

Khi so sánh hai CPU, trước tiên xác nhận chúng chạy cùng mã và cùng điều kiện phần mềm. Sau đó mới phân tích khác biệt vi kiến trúc để giải thích kết quả. Khi chuyển phần mềm sang ISA khác, cần kiểm tra khả năng biên dịch lại, runtime hoặc binary translation thay vì giả định cùng tên hệ điều hành đồng nghĩa cùng mã nhị phân.

## Ghi nhớ

ISA là giao diện kiến trúc mà phần mềm nhìn thấy: nó quy định tập lệnh, thanh ghi kiến trúc, kiểu dữ liệu, chế độ địa chỉ, mô hình bộ nhớ, ngoại lệ và mức đặc quyền. Vi kiến trúc là cách một CPU cụ thể thực hiện giao diện đó bằng pipeline, cache, bộ dự đoán nhánh, thực thi ngoài thứ tự và các đơn vị xử lý. Nhiều CPU có thể dùng cùng ISA nhưng có hiệu năng và mức tiêu thụ điện rất khác nhau. ISA khác nhau thường cần biên dịch hoặc chuyển đổi mã để chạy chéo nền tảng; ABI còn quy định cách các thành phần phần mềm tương tác ở mức nhị phân. Khi phân tích hiệu năng, cần xem cả số lệnh, CPI/IPC, xung nhịp, hệ thống bộ nhớ và đặc điểm workload.
