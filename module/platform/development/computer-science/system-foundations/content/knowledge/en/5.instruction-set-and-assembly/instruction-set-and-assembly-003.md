# Lệnh nạp, lưu và kiến trúc load-store

CPU thực hiện phép toán trên các giá trị nhị phân, nhưng dữ liệu của chương trình thường được lưu trong bộ nhớ chính hoặc các tầng cache. Vì vậy, tập lệnh của CPU cần có cách đưa dữ liệu từ bộ nhớ vào thanh ghi, giữ kết quả trong thanh ghi rồi ghi dữ liệu trở lại bộ nhớ. Hai nhóm lệnh thực hiện công việc này là **lệnh nạp** (*load*) và **lệnh lưu** (*store*).

Trong kiến trúc **load-store**, lệnh số học và logic chủ yếu thao tác trên các toán hạng nằm trong thanh ghi. Chỉ những lệnh load và store mới truy cập bộ nhớ dữ liệu thông thường. Cách tổ chức này làm rõ luồng dữ liệu giữa bộ nhớ, thanh ghi và đơn vị tính toán, đồng thời giúp thiết kế datapath và pipeline có cấu trúc tương đối đều đặn.

Bài học tập trung vào cách CPU xác định địa chỉ, đọc và ghi dữ liệu theo kích thước, cách dùng lệnh load/store trong hợp ngữ RISC-V, và sự khác nhau giữa kiến trúc load-store với kiến trúc cho phép lệnh số học thao tác trực tiếp trên toán hạng bộ nhớ.

## 1. Vì sao CPU cần lệnh load và store?

Chương trình thường có dữ liệu ở nhiều nơi:

- **Thanh ghi CPU:** rất nhanh và nằm gần các đơn vị thực thi, nhưng số lượng hạn chế.
- **Cache:** giữ bản sao của những vùng bộ nhớ được truy cập gần đây hoặc có khả năng được dùng lại.
- **RAM:** lưu mã lệnh và dữ liệu đang được chương trình sử dụng.
- **Bộ nhớ lưu trữ:** giữ dữ liệu lâu dài như tệp trên SSD hoặc HDD; dữ liệu thường phải được hệ điều hành và hệ thống vào/ra đưa vào RAM trước khi CPU dùng theo cách thông thường.

CPU thường thực hiện phép cộng, so sánh hoặc phép logic trên các giá trị trong thanh ghi. Nếu toán hạng nằm trong RAM, CPU cần nạp giá trị đó vào thanh ghi trước khi tính toán. Sau khi có kết quả, CPU có thể giữ kết quả trong thanh ghi để tiếp tục dùng hoặc lưu nó trở lại bộ nhớ.

Luồng dữ liệu khái quát:

    Bộ nhớ
       |
       | load
       v
    Thanh ghi nguồn
       |
       | phép toán trong ALU
       v
    Thanh ghi kết quả
       |
       | store
       v
    Bộ nhớ

Ví dụ, để cộng hai số nguyên được lưu ở hai địa chỉ khác nhau, CPU có thể:

1. Nạp số thứ nhất vào thanh ghi.
2. Nạp số thứ hai vào một thanh ghi khác.
3. Dùng lệnh cộng để tính tổng.
4. Lưu tổng vào một vị trí bộ nhớ nếu chương trình cần giữ kết quả ở đó.

Đó là lý do load và store là những thao tác cơ bản trong tập lệnh.

## 2. Lệnh load: đọc dữ liệu từ bộ nhớ vào thanh ghi

**Lệnh load** đọc một số byte từ địa chỉ bộ nhớ được chỉ định rồi đưa giá trị đọc được vào thanh ghi đích. Địa chỉ này thường được tính từ một thanh ghi cơ sở cộng với một độ dời (*offset*).

Mô hình tổng quát:

    effective_address = base_register + offset
    destination_register = Memory[effective_address]

Trong đó:

- **Thanh ghi cơ sở** (*base register*) chứa địa chỉ bắt đầu hoặc địa chỉ tham chiếu.
- **Offset** là độ dời cộng vào địa chỉ cơ sở, thường được mã hóa trực tiếp trong lệnh.
- **Địa chỉ hiệu dụng** (*effective address*) là địa chỉ bộ nhớ mà lệnh thực sự truy cập.
- **Thanh ghi đích** nhận dữ liệu sau khi đọc và mở rộng dấu hoặc thêm bit 0 theo loại lệnh.

Ví dụ trong RISC-V:

    lw t0, 8(a0)

Lệnh này đọc 4 byte từ địa chỉ bằng giá trị trong a0 cộng 8, rồi đưa giá trị 32 bit vào t0. Với cú pháp hợp ngữ RISC-V, toán hạng bộ nhớ được viết theo dạng offset(base).

### Các kích thước dữ liệu thường gặp

Tập lệnh thường cung cấp các biến thể để nạp byte, nửa từ hoặc từ dữ liệu. Trong RV32I, các lệnh load cơ bản gồm:

| Lệnh | Số byte đọc | Cách đưa vào thanh ghi 32 bit |
|---|---:|---|
| lb | 1 | Mở rộng dấu từ 8 lên 32 bit |
| lbu | 1 | Mở rộng bằng 0 từ 8 lên 32 bit |
| lh | 2 | Mở rộng dấu từ 16 lên 32 bit |
| lhu | 2 | Mở rộng bằng 0 từ 16 lên 32 bit |
| lw | 4 | Đọc đủ 32 bit |

**Mở rộng dấu** (*sign extension*) sao chép bit dấu của giá trị nhỏ hơn vào các bit cao. **Mở rộng bằng 0** (*zero extension*) đặt các bit cao thành 0.

Ví dụ, xét một byte có dạng nhị phân 1111 1110:

- Nếu dùng lb, byte được hiểu như số nguyên có dấu 8 bit là -2. Khi mở rộng lên 32 bit, kết quả là 1111...1110, tương ứng -2 trong biểu diễn bù hai.
- Nếu dùng lbu, byte được hiểu là số không dấu 254. Khi mở rộng lên 32 bit, kết quả là 0000...11111110.

Các bit được đọc từ bộ nhớ giống nhau; khác biệt nằm ở cách diễn giải và mở rộng giá trị vào thanh ghi.

Trong RV64I, ngoài các biến thể trên còn có lệnh ld để nạp 64 bit. Lệnh lw trong RV64I nạp 32 bit rồi mở rộng dấu lên 64 bit; lệnh lwu nạp 32 bit và mở rộng bằng 0. Vì vậy, cần xác định đang dùng RV32 hay RV64 khi đọc ví dụ hợp ngữ.

## 3. Lệnh store: ghi dữ liệu từ thanh ghi ra bộ nhớ

**Lệnh store** ghi các bit thấp của một thanh ghi vào địa chỉ bộ nhớ được chỉ định. Địa chỉ thường được tính theo dạng thanh ghi cơ sở cộng offset, tương tự lệnh load.

Mô hình tổng quát:

    effective_address = base_register + offset
    Memory[effective_address] = source_register

Ví dụ:

    sw t0, 8(a0)

Lệnh này ghi 4 byte thấp của t0 vào bộ nhớ bắt đầu tại địa chỉ a0 + 8.

Trong RV32I, các lệnh store cơ bản:

| Lệnh | Số byte ghi | Dữ liệu được ghi |
|---|---:|---|
| sb | 1 | 8 bit thấp của thanh ghi nguồn |
| sh | 2 | 16 bit thấp của thanh ghi nguồn |
| sw | 4 | 32 bit thấp của thanh ghi nguồn |

Trong RV64I có thêm sd để ghi 64 bit. Store không thực hiện mở rộng dấu hay mở rộng bằng 0 vì nó ghi một số bit thấp đã xác định vào bộ nhớ. Nếu ghi ít byte hơn độ rộng thanh ghi, các bit cao của thanh ghi không được ghi.

Ví dụ, nếu t0 chứa giá trị 0x12345678:

- sb t0, 0(a0) ghi byte 0x78.
- sh t0, 0(a0) ghi hai byte thấp 0x5678 theo thứ tự byte của hệ thống.
- sw t0, 0(a0) ghi toàn bộ 4 byte 0x12345678.

Thứ tự byte trong bộ nhớ phụ thuộc endianness của hệ thống; phần sau sẽ phân tích rõ hơn.

## 4. Cách dùng load và store trong RISC-V

RISC-V là một ví dụ rõ ràng về kiến trúc load-store. Các lệnh số học như add lấy toán hạng từ thanh ghi, còn dữ liệu trong bộ nhớ phải được đưa vào thanh ghi bằng load trước khi tính toán.

Ví dụ, giả sử a0 chứa địa chỉ của một số nguyên 32 bit, a1 chứa địa chỉ của số nguyên thứ hai, và a2 chứa địa chỉ dành cho kết quả:

    lw   t0, 0(a0)      # Nạp số thứ nhất
    lw   t1, 0(a1)      # Nạp số thứ hai
    add  t2, t0, t1     # Cộng hai giá trị trong thanh ghi
    sw   t2, 0(a2)      # Lưu kết quả về bộ nhớ

Các lệnh trên minh họa ba giai đoạn:

1. **Load:** đọc dữ liệu từ hai địa chỉ bộ nhớ.
2. **Execute:** ALU cộng hai giá trị đã có trong thanh ghi.
3. **Store:** ghi kết quả ra vùng nhớ đích.

Lệnh add không đọc trực tiếp toán hạng từ a0 hoặc a1. Nó chỉ sử dụng các thanh ghi t0 và t1.

### Tính địa chỉ cơ sở cộng offset

Giả sử a0 chứa địa chỉ đầu của một mảng số nguyên 32 bit. Mỗi phần tử chiếm 4 byte. Muốn đọc phần tử ở chỉ số i, địa chỉ phần tử là:

    address = base + i * 4

Một đoạn RISC-V có thể viết:

    slli t0, a1, 2      # t0 = i * 4
    add  t0, a0, t0     # t0 = base + i * 4
    lw   t1, 0(t0)      # Nạp array[i]

Ở đây:

- a0 chứa địa chỉ đầu mảng.
- a1 chứa chỉ số phần tử.
- slli dịch trái 2 bit, tương đương nhân với 4 đối với giá trị nguyên không tràn theo ngữ cảnh phép tính.
- add tính địa chỉ hiệu dụng.
- lw đọc phần tử 32 bit tại địa chỉ vừa tính.

Trong nhiều trường hợp, trình biên dịch có thể tạo chuỗi lệnh khác hoặc tận dụng phép tính địa chỉ trong các lệnh có sẵn. Ví dụ trên cho thấy rõ nguyên tắc tính địa chỉ trước khi nạp dữ liệu.

### Load/store với biến cục bộ trên stack

Stack là vùng nhớ được dùng để lưu dữ liệu tạm, biến cục bộ, địa chỉ trả về và thông tin phục vụ lời gọi hàm. Thanh ghi sp thường giữ địa chỉ stack pointer theo quy ước gọi hàm của kiến trúc và ABI.

Ví dụ minh họa:

    sw   t0, 0(sp)      # Lưu giá trị t0 vào stack
    lw   t1, 0(sp)      # Nạp lại giá trị từ stack

Đây chỉ là minh họa thao tác bộ nhớ. Trong chương trình thực, vị trí biến trên stack phải tuân theo cách cấp phát khung stack, căn chỉnh và quy ước gọi hàm của ABI. Không thể tùy ý ghi vào 0(sp) nếu vùng đó đang được dùng cho dữ liệu khác.

## 5. Kiến trúc load-store

Trong **kiến trúc load-store**, các phép toán số học và logic thông thường nhận toán hạng từ thanh ghi. Việc truy cập bộ nhớ dữ liệu được tách thành những lệnh load và store chuyên biệt.

Một phép cộng giữa hai giá trị trong RAM thường cần:

    lw   t0, 0(a0)
    lw   t1, 0(a1)
    add  t2, t0, t1
    sw   t2, 0(a2)

Đặc điểm của mô hình:

- Lệnh tính toán thường có cấu trúc đơn giản và kiểu toán hạng nhất quán.
- Đường đi dữ liệu giữa thanh ghi, ALU và bộ nhớ được thể hiện rõ.
- Bộ điều khiển và pipeline có thể phân loại thao tác tính toán với thao tác truy cập bộ nhớ.
- Trình biên dịch cần phân bổ thanh ghi và chèn lệnh load/store khi dữ liệu không nằm sẵn trong thanh ghi.

RISC-V và ARM AArch64 là những ví dụ phổ biến của kiến trúc load-store. Một số kiến trúc khác cũng có các nhóm lệnh tính toán trên thanh ghi và lệnh truy cập bộ nhớ tách biệt.

## 6. So sánh với kiến trúc register-memory

Một số kiến trúc tập lệnh cho phép lệnh số học sử dụng trực tiếp một toán hạng trong bộ nhớ. Kiểu tổ chức này thường được gọi là **register-memory**. Ví dụ trong x86, một lệnh có thể cộng giá trị trong thanh ghi với giá trị đọc từ bộ nhớ:

    add eax, DWORD PTR [rbx]

Về ý nghĩa khái quát, CPU đọc một giá trị 32 bit từ địa chỉ trong rbx, cộng với eax rồi ghi kết quả vào eax. Cú pháp và các dạng toán hạng hợp lệ phụ thuộc chế độ và tập lệnh x86 đang dùng.

So sánh khái quát:

| Tiêu chí | Load-store | Register-memory |
|---|---|---|
| Toán hạng của phép toán số học | Thường nằm trong thanh ghi | Có thể có toán hạng trong bộ nhớ |
| Truy cập dữ liệu | Qua lệnh load/store riêng | Một số lệnh tính toán có thể đọc hoặc ghi toán hạng bộ nhớ |
| Cấu trúc lệnh | Thường đều đặn hơn | Có thể đa dạng hơn về kiểu và vị trí toán hạng |
| Trách nhiệm trình biên dịch | Đưa dữ liệu vào thanh ghi trước khi tính | Có thêm lựa chọn dùng toán hạng bộ nhớ trực tiếp |
| Ví dụ | RISC-V, ARM AArch64 | Một số dạng lệnh x86 |

Không nên kết luận kiến trúc register-memory luôn cần ít lệnh hơn hoặc luôn chậm hơn. Số lệnh, độ trễ và hiệu năng phụ thuộc vi kiến trúc, bộ giải mã, pipeline, cache, cách trình biên dịch sinh mã và đặc điểm chương trình. Các CPU x86 hiện đại còn giải mã lệnh phức tạp thành các vi thao tác nội bộ, nên cách nhìn ở mức ISA không phản ánh toàn bộ datapath bên trong.

## 7. Load/store và pipeline CPU

Lệnh load/store có thể tạo phụ thuộc dữ liệu giữa các lệnh. Ví dụ:

    lw   t0, 0(a0)
    add  t1, t0, t2

Lệnh add cần giá trị t0 mà lệnh lw đang nạp. Nếu dữ liệu chưa sẵn sàng, pipeline có thể phải chờ hoặc dùng cơ chế forwarding nếu phần cứng hỗ trợ và thời điểm cho phép.

Một số tình huống:

- **Load-use dependency:** lệnh ngay sau load cần kết quả vừa nạp, có thể tạo khoảng trễ trong pipeline.
- **Cache hit:** dữ liệu có trong cache gần CPU, thường giảm đáng kể thời gian so với truy cập RAM.
- **Cache miss:** dữ liệu chưa có trong cache cần được lấy từ tầng bộ nhớ thấp hơn, làm lệnh load chậm hơn.
- **Store buffer:** một số CPU dùng bộ đệm ghi để giảm việc chờ khi lưu dữ liệu; thứ tự quan sát bộ nhớ vẫn phải tuân theo mô hình bộ nhớ của kiến trúc.

Vì vậy, dù lệnh load/store có cấu trúc rõ ràng, thời gian thực thi không nhất thiết cố định. Địa chỉ, trạng thái cache, phụ thuộc dữ liệu, tranh chấp bộ nhớ và chính sách pipeline đều ảnh hưởng đến độ trễ.

### Thanh ghi và spill

Số lượng thanh ghi kiến trúc có giới hạn. Khi chương trình cần nhiều giá trị đang sống hơn số thanh ghi mà trình biên dịch có thể sử dụng, một số giá trị phải được tạm lưu vào stack hoặc vùng nhớ khác. Việc đưa giá trị từ thanh ghi ra bộ nhớ và nạp lại sau đó thường được gọi là **spill** và **reload**.

Ví dụ, trình biên dịch có thể tạo:

    sw   t0, 12(sp)     # Spill giá trị t0 ra stack
    ...
    lw   t0, 12(sp)     # Reload giá trị khi cần dùng lại

Spill làm tăng số thao tác bộ nhớ và có thể giảm hiệu năng. Vì vậy, phân bổ thanh ghi là một bước quan trọng trong tối ưu hóa mã máy.

## 8. Căn chỉnh dữ liệu (alignment)

**Alignment** là yêu cầu hoặc khuyến nghị đặt dữ liệu tại địa chỉ phù hợp với kích thước hoặc đặc tính truy cập của nó. Ví dụ, một từ 32 bit thường được căn chỉnh tại địa chỉ chia hết cho 4; một giá trị 64 bit thường được căn chỉnh tại địa chỉ chia hết cho 8.

Địa chỉ được căn chỉnh có thể giúp phần cứng truy cập hiệu quả hơn, đơn giản hóa mạch bộ nhớ và tránh một số trường hợp truy cập phải chia thành nhiều lần.

Ví dụ:

| Địa chỉ | Truy cập 32 bit | Nhận xét |
|---:|---|---|
| 0x1000 | Căn chỉnh | Chia hết cho 4 |
| 0x1004 | Căn chỉnh | Chia hết cho 4 |
| 0x1002 | Không căn chỉnh theo 4 byte | Có thể cần xử lý đặc biệt |

Hành vi của truy cập không căn chỉnh phụ thuộc kiến trúc và môi trường thực thi. Một số CPU hỗ trợ trực tiếp, một số có thể xử lý chậm hơn, và một số trường hợp có thể gây exception. Với RISC-V, hành vi truy cập không căn chỉnh phụ thuộc Execution Environment Interface và khả năng triển khai; phần mềm portable nên tuân theo yêu cầu alignment của nền tảng thay vì giả định mọi load/store đều hỗ trợ mọi địa chỉ.

## 9. Endianness: thứ tự byte trong bộ nhớ

Một giá trị nhiều byte có thể được sắp xếp vào các địa chỉ liên tiếp theo hai quy ước phổ biến:

- **Little-endian:** byte có trọng số thấp nhất nằm ở địa chỉ thấp nhất.
- **Big-endian:** byte có trọng số cao nhất nằm ở địa chỉ thấp nhất.

Giả sử giá trị 32 bit là 0x12345678 được lưu bắt đầu tại địa chỉ 0x1000:

| Địa chỉ | Little-endian | Big-endian |
|---|---|---|
| 0x1000 | 0x78 | 0x12 |
| 0x1001 | 0x56 | 0x34 |
| 0x1002 | 0x34 | 0x56 |
| 0x1003 | 0x12 | 0x78 |

Endianness không làm thay đổi giá trị logic của số nguyên khi được đọc đúng theo cùng quy ước, nhưng ảnh hưởng cách diễn giải các byte khi trao đổi dữ liệu, đọc tệp nhị phân hoặc làm việc với giao thức mạng.

Không nên suy ra thứ tự byte chỉ từ tên lệnh load/store. ISA và môi trường thực thi xác định quy ước; nhiều hệ thống phổ biến hiện nay dùng little-endian, trong khi một số định dạng hoặc giao thức quy định thứ tự byte riêng. Khi đọc dữ liệu nhị phân, cần biết rõ quy tắc của nguồn dữ liệu.

## 10. Bảo vệ bộ nhớ và địa chỉ không hợp lệ

Lệnh load/store truy cập một địa chỉ bộ nhớ, nhưng bản thân lệnh không tự kiểm tra rằng địa chỉ đó thuộc một mảng hợp lệ hay biến của chương trình. Việc bảo vệ vùng nhớ được thực hiện bởi các cơ chế như MMU, bảng trang và quyền truy cập.

Một thao tác load/store có thể thất bại nếu:

- Địa chỉ không được ánh xạ vào không gian địa chỉ của tiến trình.
- Trang không có quyền đọc hoặc ghi phù hợp.
- Địa chỉ vi phạm yêu cầu alignment của kiến trúc hoặc môi trường thực thi.
- Địa chỉ trỏ đến vùng thiết bị hoặc vùng nhớ đặc biệt nhưng thao tác không phù hợp.

Hệ điều hành và phần cứng có thể báo exception hoặc fault, chẳng hạn page fault hoặc access fault, để kernel xử lý. Không phải mọi page fault đều là lỗi chương trình: có trường hợp trang hợp lệ chưa được nạp vào RAM và kernel có thể nạp trang rồi cho lệnh tiếp tục. Nếu địa chỉ hoặc quyền thực sự không hợp lệ, tiến trình có thể bị báo lỗi hoặc kết thúc theo chính sách hệ điều hành.

Ví dụ, nếu chương trình dùng chỉ số vượt ngoài phạm vi mảng để tính địa chỉ, lệnh load có thể đọc dữ liệu ngoài vùng dự kiến hoặc gây lỗi truy cập. ISA thông thường không tự biết ranh giới của mảng; kiểm tra chỉ số cần được thực hiện bởi chương trình, trình biên dịch, runtime hoặc cơ chế bảo vệ bổ sung.

## 11. Load/store và memory-mapped I/O

Một số thiết bị phần cứng được điều khiển thông qua các vùng địa chỉ được ánh xạ vào không gian địa chỉ. Cách tổ chức này gọi là **memory-mapped I/O (MMIO)**. CPU có thể dùng thao tác load/store để đọc trạng thái hoặc ghi lệnh điều khiển vào thanh ghi thiết bị.

Tuy nhiên, vùng MMIO không giống RAM thông thường:

- Một lần đọc có thể làm thiết bị thay đổi trạng thái hoặc xóa cờ.
- Một lần ghi có thể kích hoạt hành động phần cứng.
- Kích thước và alignment truy cập có thể bị giới hạn.
- Thứ tự truy cập có thể cần memory barrier hoặc lệnh đồng bộ phù hợp.
- Cacheability và thuộc tính vùng nhớ phải được cấu hình theo yêu cầu của nền tảng.

Do đó, phần mềm điều khiển thiết bị phải tuân thủ tài liệu phần cứng và API của hệ điều hành. Không nên dùng con trỏ thông thường để truy cập địa chỉ thiết bị nếu nền tảng yêu cầu hàm hoặc primitive MMIO chuyên biệt.

## 12. Ví dụ tổng hợp: cộng hai phần tử mảng và lưu kết quả

Giả sử mảng A chứa các số nguyên 32 bit, a0 giữ địa chỉ đầu mảng, a1 là chỉ số i, và a2 là địa chỉ biến kết quả. Muốn tính A[i] + A[i+1], một chuỗi lệnh minh họa:

    slli t0, a1, 2      # offset = i * 4
    add  t0, a0, t0     # địa chỉ A[i]
    lw   t1, 0(t0)      # t1 = A[i]
    lw   t2, 4(t0)      # t2 = A[i+1]
    add  t3, t1, t2     # t3 = A[i] + A[i+1]
    sw   t3, 0(a2)      # ghi kết quả vào địa chỉ a2

Phân tích:

1. Mỗi phần tử chiếm 4 byte nên chỉ số được nhân 4 để đổi thành độ dời byte.
2. Địa chỉ A[i] được tính bằng địa chỉ cơ sở cộng độ dời.
3. Hai lệnh lw đọc hai phần tử vào thanh ghi.
4. Lệnh add chỉ thao tác trên thanh ghi.
5. Lệnh sw ghi kết quả ra bộ nhớ.

Đoạn mã giả định chỉ số i và i+1 nằm trong phạm vi mảng, địa chỉ được căn chỉnh phù hợp, và a0/a2 chứa các địa chỉ hợp lệ. Trong chương trình thực tế, trình biên dịch có thể chọn thanh ghi và cách tính địa chỉ khác.

## 13. Những nhầm lẫn thường gặp

- **Load không phải là đọc dữ liệu từ SSD trực tiếp vào thanh ghi trong mọi trường hợp.** Lệnh load truy cập không gian địa chỉ mà CPU nhìn thấy; dữ liệu thường được phục vụ từ cache hoặc RAM, còn việc đọc tệp qua lưu trữ do hệ điều hành và hệ thống vào/ra quản lý.
- **Store không đồng nghĩa dữ liệu đã được ghi bền vững xuống SSD.** Store cập nhật trạng thái bộ nhớ theo mô hình bộ nhớ và cache của hệ thống; ghi bền vững cần cơ chế hệ điều hành, filesystem và thiết bị lưu trữ phù hợp.
- **Load và store không nhất thiết chỉ khác hướng dữ liệu.** Chúng còn xác định kích thước truy cập, cách mở rộng giá trị, alignment và loại vùng nhớ.
- **Trong kiến trúc load-store, lệnh cộng không đọc trực tiếp toán hạng RAM.** Dữ liệu cần được load vào thanh ghi trước.
- **Địa chỉ trong lệnh load/store thường là địa chỉ hiệu dụng.** Cần tính đúng base + offset và hiểu offset tính theo byte hay đơn vị khác theo ISA.
- **Endianness khác với thứ tự bit trong phép toán.** Nó quy định thứ tự byte của một giá trị nhiều byte trong bộ nhớ.
- **Lệnh load/store không tự kiểm tra ranh giới mảng.** Phần mềm và cơ chế bảo vệ bộ nhớ đảm nhiệm các kiểm tra liên quan.

## 14. Tự kiểm tra

1. Vì sao CPU thường cần nạp dữ liệu từ bộ nhớ vào thanh ghi trước khi thực hiện phép toán?
2. Lệnh lw t0, 8(a0) đọc dữ liệu từ địa chỉ nào và đưa bao nhiêu bit vào thanh ghi trong RV32I?
3. lb và lbu khác nhau ở cách mở rộng giá trị như thế nào?
4. Vì sao kiến trúc load-store yêu cầu lệnh load trước lệnh add khi toán hạng đang nằm trong RAM?
5. Với mảng số nguyên 32 bit, vì sao phần tử A[i] thường được truy cập bằng địa chỉ base + i * 4?
6. Alignment và endianness giải quyết hai vấn đề khác nhau nào?
7. Vì sao một lệnh store thành công không đồng nghĩa dữ liệu đã được ghi bền vững xuống thiết bị lưu trữ?
8. Điều gì có thể xảy ra nếu lệnh load truy cập địa chỉ không hợp lệ hoặc không có quyền đọc?
9. Trình biên dịch phải làm gì khi số giá trị đang sống vượt quá số thanh ghi có thể sử dụng?

Khi trả lời được các câu hỏi này, người học có thể giải thích vai trò của load/store, tính địa chỉ hiệu dụng, phân biệt cách nạp có dấu và không dấu, đọc được các đoạn hợp ngữ cơ bản và hiểu cách kiến trúc load-store tổ chức luồng dữ liệu giữa bộ nhớ, thanh ghi và ALU.
