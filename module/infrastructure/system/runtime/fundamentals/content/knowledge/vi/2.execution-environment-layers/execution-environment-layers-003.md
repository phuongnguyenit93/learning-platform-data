# Tập lệnh và kiến trúc máy ảnh hưởng đến khả năng thực thi

Một tệp chương trình có thể chạy trên máy này nhưng bị từ chối trên máy khác, dù cả hai đều có bộ xử lý, bộ nhớ và hệ điều hành. Một chương trình khác có thể khởi động được nhưng chỉ lỗi khi đi đến một đoạn mã nhất định; chương trình thứ ba lại chạy đúng nhưng chậm rõ rệt sau khi chuyển nền tảng. Để hiểu các tình huống đó, cần phân biệt **tập lệnh của bộ xử lý**, **kiến trúc máy**, **quy ước giao tiếp phần mềm** và **các lớp môi trường thực thi**.

Bài học thuộc chủ đề **Các lớp môi trường** của **RUNTIME_FUNDAMENTALS**. “Runtime” ở đây nói về hoạt động thực thi của **chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình. Một chương trình native, một trình thông dịch, một máy ảo ngôn ngữ và firmware nhúng có thể dựa trên các cơ chế khác nhau; không có một runtime dành riêng cho ngôn ngữ nào được lấy làm khuôn mẫu bắt buộc.

## 1. Tại sao kiến trúc máy là nền tảng của khả năng thực thi?

Phần mềm cuối cùng phải được một **bộ xử lý vật lý hoặc bộ xử lý được mô phỏng** thực hiện các thao tác tính toán. Bộ xử lý cần biết bit nào biểu diễn phép cộng, lệnh nào đọc bộ nhớ, điều kiện nào làm chương trình rẽ nhánh và cách cập nhật trạng thái sau mỗi lệnh.

**Instruction Set Architecture (ISA, kiến trúc tập lệnh)** định nghĩa giao diện mà mã máy dựa vào để điều khiển bộ xử lý: các lệnh và cách mã hóa lệnh, thanh ghi, hành vi quan sát được của lệnh, mô hình địa chỉ/bộ nhớ, cơ chế ngoại lệ và một số đặc tính thực thi liên quan. Các họ ISA thường gặp gồm **x86-64**, **AArch64 (ARM64)** và **RISC-V**.

Nếu mã máy được xây dựng cho một ISA nhưng CPU không hỗ trợ ISA đó, CPU **không thể thực thi trực tiếp** các lệnh ấy như mã native. Hệ thống phải có cơ chế dịch hoặc mô phỏng phù hợp, hoặc cần một bản chương trình được xây dựng cho ISA đích.

Tuy nhiên, **ISA tương thích chưa đủ bảo đảm chương trình chạy được**. Hệ điều hành, định dạng tệp thực thi, giao diện nhị phân, thư viện, quyền, tài nguyên và các tính năng CPU được chương trình yêu cầu cũng phải phù hợp.

## 2. Phân biệt ISA, vi kiến trúc và nền tảng thực thi

Ba khái niệm hay bị gọi chung là “kiến trúc” thực ra trả lời các câu hỏi khác nhau:

| Khái niệm | Nó mô tả điều gì? | Ví dụ / ý nghĩa |
| --- | --- | --- |
| **ISA** | Hợp đồng về những lệnh máy và trạng thái kiến trúc mà phần mềm có thể sử dụng. | Mã máy AArch64 không phải mã máy x86-64. |
| **Vi kiến trúc (microarchitecture)** | Cách một CPU cụ thể triển khai ISA bằng pipeline, cache, đơn vị thực thi, dự đoán nhánh… | Hai CPU cùng x86-64 có thể chạy cùng lệnh nhưng khác hiệu năng. |
| **Nền tảng thực thi (platform)** | Tổng thể phần cứng, hệ điều hành/môi trường chủ, ABI, định dạng tệp, thư viện và cấu hình. | Cùng x86-64 nhưng hai hệ điều hành có thể yêu cầu tệp thực thi khác nhau. |

ISA mô tả **hành vi mà phần mềm được phép trông đợi**; vi kiến trúc quyết định **cách phần cứng hiện thực hành vi đó**. CPU có thể thực hiện các lệnh theo nhiều bước nội bộ, nhưng phần mềm thông thường dựa vào kết quả theo quy định của ISA, không phụ thuộc trực tiếp vào sơ đồ pipeline.

Không nên đồng nhất ba cặp sau:

- **CPU và ISA:** CPU là bộ xử lý cụ thể; ISA là giao diện lệnh mà CPU hỗ trợ. Một CPU có thể hỗ trợ nhiều chế độ hoặc phần mở rộng lệnh.
- **ISA và ABI:** ISA xác định hành vi lệnh máy; ABI xác định cách các thành phần chương trình tương tác ở cấp nhị phân, ví dụ cách truyền tham số và bố trí dữ liệu.
- **ISA và hệ điều hành:** một ISA có thể được dùng với nhiều hệ điều hành hoặc môi trường bare-metal; cùng ISA không đồng nghĩa dùng chung mọi tệp thực thi.

## 3. Từ thuật toán đến chỉ thị mà bộ xử lý thực hiện

Hãy xét thao tác đơn giản:

```text
result = value_a + value_b
```

Đây là **mã giả**: nó mô tả phép cộng nhưng chưa quy định CPU nào hay cách biểu diễn thành lệnh. Để được thực thi, thao tác đó phải đi đến dạng mà môi trường có thể xử lý, chẳng hạn:

1. Chương trình đã được biên dịch thành mã máy cho ISA đích; CPU thực hiện chỉ thị tương ứng.
2. Bộ thông dịch đọc mô tả phép cộng, sau đó dùng mã máy của chính bộ thông dịch để thực hiện phép toán.
3. Máy ảo nhận mã trung gian và giải thích hoặc biên dịch JIT thành mã máy phù hợp với CPU hiện tại.
4. Một bộ mô phỏng/dịch mã chuyển hành vi của lệnh dành cho ISA nguồn sang lệnh hoặc thao tác phù hợp với ISA đích.

Luồng khái quát:

```mermaid
flowchart TD
    A["Logic / thuật toán của chương trình"]
    A --> B["Mã máy cho ISA đích"]
    A --> C["Mã nguồn hoặc mã trung gian"]
    B --> D["CPU hỗ trợ ISA đó"]
    C --> E["Bộ thông dịch / máy ảo / JIT"]
    E --> F["Mã máy cho CPU đang dùng"]
    F --> D
    D --> G["Thực thi: cập nhật thanh ghi, bộ nhớ, trạng thái"]
```

Sơ đồ cho thấy **những hướng thực thi phổ biến**, không phải một chuỗi bước bắt buộc. Mỗi đường đều cần một cơ chế thực hiện các thao tác cuối cùng, nhưng cách tổ chức runtime system có thể rất khác nhau.

### 3.1. Mã máy không phải văn bản thông thường

CPU đọc các chuỗi bit có ý nghĩa theo ISA và chế độ hoạt động hiện tại. Cùng một chuỗi byte có thể không phải lệnh hợp lệ, hoặc có nghĩa khác trong một ISA khác. Các cách ghi dễ đọc như `ADD`, `MOV` hay `LOAD` chỉ là **mnemonic** trong hợp ngữ; dạng nhị phân và ngữ nghĩa chính xác của chúng phụ thuộc ISA.

Vì vậy, đổi phần mở rộng tệp, đổi tên CPU đích trong cấu hình hoặc sao chép một bản mã máy sang hệ khác **không tự chuyển được ISA** của lệnh.

### 3.2. Thanh ghi, lệnh và trạng thái kiến trúc

ISA định nghĩa các tài nguyên logic mà phần mềm nhìn thấy, chẳng hạn:

- **Thanh ghi**: nơi chứa các giá trị hoặc địa chỉ mà lệnh sử dụng. Số lượng, độ rộng và tên thanh ghi khác nhau tùy ISA.
- **Bộ đếm lệnh / con trỏ lệnh**: xác định vị trí lệnh cần thực hiện theo cơ chế của kiến trúc.
- **Các kiểu lệnh**: tính toán số học, logic, tải/lưu dữ liệu, rẽ nhánh, gọi/trở về và các thao tác đặc biệt.
- **Cờ hoặc trạng thái điều kiện**: hỗ trợ quyết định kết quả so sánh và rẽ nhánh, nếu kiến trúc sử dụng chúng.
- **Ngoại lệ và chế độ đặc quyền**: định nghĩa một số hành vi khi lệnh không hợp lệ, vi phạm quyền hoặc cần chuyển quyền điều khiển.

Chương trình muốn chạy đúng phải tuân thủ ý nghĩa của các thành phần đó. Không thể giả định mọi ISA có cùng thanh ghi, cùng kích cỡ lệnh hay cùng cách biểu diễn điều kiện.

## 4. Kiến trúc máy ảnh hưởng đến bộ nhớ và dữ liệu

Tương thích tập lệnh chỉ là một phần. Chương trình còn dựa vào cách biểu diễn và truy cập dữ liệu.

### 4.1. Độ rộng xử lý, địa chỉ và con trỏ

Các cách nói “32-bit” hoặc “64-bit” thường đề cập đến một đặc tính kiến trúc hoặc môi trường phần mềm, nhưng **không có nghĩa tất cả dữ liệu đều có đúng 32 hoặc 64 bit**.

Các yếu tố có thể khác nhau:

- Độ rộng thanh ghi và các phép toán nguyên mà ISA cung cấp.
- Kích thước địa chỉ/con trỏ mà một ABI hoặc chế độ thực thi sử dụng.
- Khả năng và giới hạn của không gian địa chỉ ảo hoặc vật lý.
- Cách sắp xếp, căn chỉnh và cấp phát dữ liệu của hệ thống.

Chẳng hạn, một tiến trình 32-bit chạy dưới hệ điều hành 64-bit có thể được hỗ trợ qua chế độ tương thích, nhưng **không phải hệ điều hành và CPU 64-bit nào cũng hỗ trợ mọi chương trình 32-bit**. Kích thước con trỏ là đặc tính của ABI và chế độ chạy cụ thể, không thể suy ra cho mọi ngôn ngữ và kiểu dữ liệu chỉ từ nhãn “64-bit”.

### 4.2. Byte order (endianness)

Đối với một giá trị gồm nhiều byte, kiến trúc hoặc chế độ thực thi có thể chọn thứ tự lưu các byte trong bộ nhớ. Ví dụ giá trị 32-bit `0x12345678`:

```text
Địa chỉ tăng dần:       0     1     2     3
Little-endian:         78    56    34    12
Big-endian:            12    34    56    78
```

Ví dụ này chỉ xét thứ tự byte của một giá trị giả định; nó không mô tả toàn bộ định dạng tệp hay cấu trúc đối tượng. Khi dữ liệu được trao đổi giữa hệ thống, **định dạng truyền tải phải quy định rõ thứ tự byte**, thay vì ghi nguyên biểu diễn trong bộ nhớ rồi tin rằng mọi hệ thống giống nhau. Quy ước *network byte order* trong nhiều giao thức mạng là big-endian, còn từng định dạng/giao thức cụ thể vẫn phải được kiểm tra riêng.

### 4.3. Alignment (căn chỉnh địa chỉ)

Một số kiểu dữ liệu hoặc lệnh có yêu cầu/các giới hạn về việc địa chỉ phải chia hết cho một kích thước nhất định. Truy cập không căn chỉnh có thể:

- Được cho phép và chạy bình thường trên một số CPU/lệnh, có thể tốn thêm chi phí.
- Bị hạn chế, tạo lỗi hoặc yêu cầu cơ chế xử lý đặc biệt trên CPU/lệnh/môi trường khác.

Không nên suy ra rằng một chương trình chạy được trên nền tảng cho phép truy cập không căn chỉnh sẽ tự chạy đúng trên mọi kiến trúc. Cách bố trí trường dữ liệu trong cấu trúc cũng phụ thuộc quy tắc ABI và cách mã được xây dựng.

### 4.4. Memory ordering và thao tác nguyên tử

Trong phần mềm đồng thời, sự khác biệt về **mô hình nhất quán bộ nhớ**, thứ tự quan sát truy cập bộ nhớ và các lệnh nguyên tử có ảnh hưởng thực tế. CPU và trình biên dịch có thể cho phép một số thao tác được thực hiện hoặc quan sát theo thứ tự khác với suy nghĩ trực giác, trong phạm vi mô hình bộ nhớ cho phép.

Vì vậy, một thuật toán đồng bộ dùng chung bộ nhớ cần dựa trên **cơ chế đồng bộ hợp lệ của môi trường** (ví dụ khóa hoặc thao tác nguyên tử với quy tắc thứ tự thích hợp), thay vì chỉ dựa vào thứ tự các dòng mã giả. Cùng một lỗi tranh chấp dữ liệu có thể biểu hiện khác nhau trên hai kiến trúc hoặc hai vi kiến trúc.

## 5. ISA là một lớp trong chuỗi các điều kiện để chạy được chương trình

Một tệp nhị phân muốn chạy trực tiếp cần nhiều điều kiện cùng phù hợp. Hình sau mô tả các lớp liên quan theo hướng từ phần mềm xuống phần cứng:

```mermaid
flowchart TB
    A["Ứng dụng và logic chương trình"]
    B["Thư viện / runtime system / môi trường chủ nếu có"]
    C["ABI, định dạng tệp thực thi, API hệ điều hành"]
    D["Hệ điều hành, loader, kernel hoặc cơ chế nhúng"]
    E["ISA và các phần mở rộng CPU được sử dụng"]
    F["CPU / phần cứng / hệ thống mô phỏng"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

Đây là **bản đồ các trách nhiệm**, không phải khẳng định mọi lần thực thi đều đi tuần tự qua các hộp. Ở bare-metal có thể không có hệ điều hành; ở trình duyệt, một số lớp thuộc về host; trong ứng dụng native, mã máy của thư viện và ứng dụng cùng chạy trên CPU.

### 5.1. ABI: hợp đồng ở cấp nhị phân

**Application Binary Interface (ABI)** là tập quy tắc giúp mã đã dịch, thư viện và môi trường thực thi phối hợp ở cấp nhị phân. Tùy nền tảng, nó có thể quy định:

- Cách truyền đối số và trả kết quả khi gọi hàm (*calling convention*).
- Thanh ghi nào bên gọi/bên được gọi phải bảo toàn.
- Cách tổ chức stack và căn chỉnh dữ liệu.
- Kích cỡ, bố cục và căn chỉnh của các kiểu dữ liệu ở ranh giới nhị phân.
- Cách biểu diễn symbol, xử lý liên kết và một số quy ước tương tác với hệ điều hành.

Hai chương trình dùng **cùng ISA** vẫn có thể **khác ABI**. Khi một thư viện được biên dịch theo ABI không tương thích, có thể không liên kết được hoặc chạy sai dù CPU hiểu mọi chỉ thị máy. ISA cho biết **lệnh nào hợp lệ**; ABI còn cho biết **các khối mã phải thỏa thuận gì khi gọi nhau**.

### 5.2. Định dạng tệp thực thi và loader

Hệ điều hành hoặc môi trường chủ phải nhận diện được tệp chương trình, các đoạn mã/dữ liệu, điểm vào (*entry point*), thư viện phụ thuộc và thông tin cần thiết để nạp.

Một số định dạng phổ biến:

| Định dạng | Ngữ cảnh thường gặp | Điều nó không tự quyết định |
| --- | --- | --- |
| **ELF** | Nhiều hệ Unix-like và hệ nhúng. | Không bảo đảm chạy trên mọi hệ ELF hay mọi ISA. |
| **PE/COFF** | Các hệ Windows. | Không có nghĩa mọi tệp PE đều dùng cùng ISA hoặc ABI. |
| **Mach-O** | Hệ sinh thái Apple. | Không tự bảo đảm tương thích mọi CPU và phiên bản nền tảng. |
| **WebAssembly module** | Mô-đun dạng mã trung gian cho môi trường hỗ trợ WebAssembly. | Không phải tệp mã máy native chạy trực tiếp trên CPU thông thường. |

Định dạng tệp, **ISA mục tiêu**, hệ điều hành và ABI đều cần được xét. Một loader không thể biến mã dành cho ISA nguồn thành chỉ thị của ISA khác chỉ bằng việc nhận biết định dạng tệp.

### 5.3. API và system call của hệ điều hành

CPU có thể thực thi phép cộng và rẽ nhánh mà không cần hệ điều hành, nhưng chương trình thường cần mở tệp, tạo luồng, phân bổ bộ nhớ ảo, sử dụng socket hoặc gọi các dịch vụ khác. Những thao tác này dựa trên API, quy ước gọi và khả năng mà môi trường cung cấp.

Cùng là mã máy x86-64, một tệp thực thi được xây dựng để gọi dịch vụ của hệ điều hành A **không tự động** chạy được trên hệ điều hành B. Hệ điều hành B có thể không hiểu định dạng, không cung cấp các system call, ABI hoặc thư viện mà chương trình cần. Muốn chạy cần một bản build thích hợp hoặc lớp tương thích đáp ứng các yêu cầu liên quan.

## 6. Bảng tình huống tương thích

Giả sử có một chương trình native đã được biên dịch. Cần xét trường hợp nào CPU thực thi được mã, trường hợp nào còn rào cản:

| Chương trình đã xây dựng cho | Môi trường muốn chạy | Nhận định |
| --- | --- | --- |
| x86-64, Linux, ELF | CPU x86-64, Linux với ABI và thư viện phù hợp | **Có thể chạy native**, nếu các phụ thuộc và yêu cầu khác được đáp ứng. |
| x86-64, Linux, ELF | CPU AArch64, Linux thông thường | **Không chạy native trực tiếp** dưới dạng chỉ thị x86-64; cần bản build AArch64 hoặc cơ chế tương thích/dịch mã. |
| x86-64, Linux, ELF | CPU x86-64, Windows thông thường | ISA phù hợp, nhưng **định dạng và môi trường OS/ABI khác**; cần cách tương thích thích hợp hoặc bản build cho Windows. |
| AArch64, Linux, ELF | CPU AArch64, một hệ điều hành khác | ISA phù hợp chưa đủ; còn cần tương thích loader, ABI, API và thư viện. |
| x86-64, yêu cầu một phần mở rộng SIMD cụ thể | CPU x86-64 không hỗ trợ phần mở rộng đó | Mã cơ bản có thể tương thích nhưng **lệnh mở rộng không được hỗ trợ** nếu được thực thi; cần đường chạy dự phòng hoặc CPU phù hợp. |
| Mã trung gian được môi trường chủ hỗ trợ | CPU và OS khác nhưng có host tương thích | **Có thể chạy qua host**; host chịu trách nhiệm thực thi hoặc chuyển mã cho nền tảng đích. |

Những dòng trên nêu **điều kiện**, không phải bảo đảm mọi hệ thống ngoài đời triển khai đầy đủ một cơ chế tương thích. Ví dụ một máy có thể hỗ trợ dịch mã ISA nhưng thiếu thư viện, system call, quyền hoặc khả năng truy cập thiết bị mà ứng dụng yêu cầu.

## 7. Phần mở rộng tập lệnh và khả năng tương thích ngược

Một ISA có thể tiến hóa qua các thế hệ CPU. Trong cùng họ kiến trúc, CPU mới có thể cung cấp những **phần mở rộng** cho phép tính toán vector/SIMD, mật mã, thao tác bit hoặc hỗ trợ nguyên tử chuyên biệt.

Giả sử một hàm xử lý nhiều phần tử dữ liệu:

```text
function process(data, cpu_features):
    if cpu_features supports required_vector_extension:
        return optimized_vector_path(data)
    else:
        return portable_baseline_path(data)
```

Đây là **mã giả** minh họa cách chọn đường chạy theo tính năng CPU (*runtime dispatch*). Nếu phần chương trình chỉ dùng tập lệnh cơ bản, nó có thể tương thích với nhiều CPU cùng ISA hơn. Nếu build bắt buộc dùng một phần mở rộng mới ngay từ đầu, chương trình có thể không khởi động hoặc thất bại khi CPU đến lệnh chưa hỗ trợ.

Có ba cách xử lý thường gặp:

1. **Build theo baseline:** đặt tập lệnh tối thiểu phù hợp với nhóm CPU cần hỗ trợ.
2. **Nhiều đường mã:** chọn phiên bản tối ưu khi phát hiện tính năng CPU và sử dụng phiên bản dự phòng khi cần.
3. **Phân phối nhiều bản:** cung cấp các gói phù hợp với những ISA hoặc thế hệ CPU khác nhau.

Kiểm tra tính năng trước khi chạy lệnh mở rộng rất quan trọng; việc chỉ phát hiện “CPU này là x86-64” hoặc “CPU này là ARM64” chưa cho biết tất cả phần mở rộng cụ thể đang sẵn sàng. Trong một số môi trường, hệ điều hành còn cần bật hỗ trợ lưu/khôi phục trạng thái liên quan.

## 8. Các cách thực thi khi chương trình và phần cứng không khớp trực tiếp

### 8.1. Biên dịch cho nền tảng đích

Nếu có mã nguồn hoặc dạng trung gian hỗ trợ biên dịch lại, ta có thể tạo tệp phù hợp với ISA, ABI và hệ điều hành đích. Khi công cụ build chạy trên một máy nhưng tạo mã cho nền tảng khác, cách đó thường được gọi là **cross-compilation**.

Chỉ đổi lựa chọn ISA trong trình biên dịch chưa chắc đủ: toolchain còn có thể cần linker, thư viện, startup code và cấu hình hệ thống đích. Mục tiêu build thường phải mô tả ít nhất kiến trúc CPU, hệ điều hành và một số thuộc tính ABI/môi trường.

### 8.2. Thông dịch hoặc dùng máy ảo ngôn ngữ

Một bộ thông dịch hoặc máy ảo có thể cung cấp **giao diện thực thi trừu tượng** cho chương trình. Nếu bản host phù hợp có mặt trên cả hai nền tảng, cùng mã nguồn hoặc mã trung gian có thể được thực thi ở cả hai nơi.

Không nên hiểu điều đó là mọi chương trình thông dịch đều “chạy ở đâu cũng được”. Chúng vẫn phụ thuộc vào phiên bản môi trường chủ, API, thư viện native, kiến trúc của những thành phần mở rộng, quyền và tài nguyên có sẵn.

### 8.3. JIT: tạo mã máy trong lúc chạy

**Just-in-time compilation (JIT)** chuyển một phần chương trình từ dạng trung gian thành mã máy dành cho CPU đích trong lúc chạy. Nó có thể dựa vào thông tin về môi trường và đường thực thi để lựa chọn cách tối ưu, nhưng phải tuân thủ ISA và các ràng buộc của hệ điều hành.

JIT là cơ chế của một số môi trường thực thi, **không phải thành phần bắt buộc của mọi runtime** và cũng không tự giải quyết khác biệt về API hay quyền truy cập tài nguyên.

### 8.4. Mô phỏng và dịch nhị phân

- **Emulation (mô phỏng):** thực hiện hành vi của phần cứng/ISA nguồn bằng phần mềm hoặc cơ chế khác. Mức mô phỏng có thể từ CPU cho tới cả hệ thống.
- **Binary translation (dịch nhị phân):** chuyển các đoạn chỉ thị máy của ISA nguồn sang dạng có thể chạy trên nền tảng đích, thường tại thời gian chạy hoặc theo một giai đoạn chuẩn bị.

Cả hai đều nhằm **bắc cầu khác biệt** giữa mã nguồn và máy đích, nhưng khả năng tương thích phụ thuộc phạm vi triển khai. Một công cụ chỉ dịch chỉ thị CPU vẫn có thể cần xử lý riêng loader, ABI, system call và thư viện. Chi phí thực thi có thể tăng, giảm hoặc thay đổi theo công việc và cách tối ưu; không nên mặc định một tỷ lệ chậm cố định.

### 8.5. Ảo hóa máy và container

**Máy ảo hệ thống** thường cung cấp một máy được ảo hóa cùng hệ điều hành khách. Khi sử dụng ảo hóa hỗ trợ phần cứng thông thường, phần lớn lệnh của hệ điều hành khách chạy trên CPU có ISA tương thích; chạy khách có ISA khác thường cần thêm mô phỏng hoặc dịch mã.

**Container** chủ yếu đóng gói và cách ly môi trường tiến trình bằng các cơ chế của hệ điều hành chủ. Một image container có thể chứa mã máy dành cho một ISA cụ thể; việc đóng gói đó **không tự biến** lệnh x86-64 thành AArch64. Image đa kiến trúc thường cung cấp các biến thể khác nhau để hệ thống chọn bản phù hợp.

## 9. ISA và quyền thực thi: không phải lệnh nào cũng được phép dùng

ISA có thể định nghĩa nhiều **mức đặc quyền hoặc chế độ hoạt động**. Trong hệ điều hành có cách ly, phần lớn mã ứng dụng chạy ở mức quyền thấp; các thao tác quản lý bộ nhớ hệ thống, thiết bị hoặc trạng thái bảo vệ cần thông qua kernel hay cơ chế chủ quản.

Vì vậy, có sự khác biệt giữa:

- **CPU hiểu một lệnh:** lệnh thuộc ISA/chế độ được bộ xử lý hỗ trợ.
- **Chương trình được phép thực hiện lệnh:** quyền và trạng thái thực thi hiện tại cho phép thao tác đó.
- **Môi trường cung cấp dịch vụ cần thiết:** kernel, host hoặc firmware chấp nhận yêu cầu và có khả năng thực hiện nó.

Ví dụ, CPU hỗ trợ một lệnh đặc quyền không có nghĩa ứng dụng bình thường được thực hiện lệnh đó. Một lệnh không hợp lệ hoặc không được phép có thể dẫn đến ngoại lệ từ bộ xử lý rồi được môi trường xử lý, nhưng thông báo lỗi cụ thể phụ thuộc nền tảng.

## 10. Tính tương thích không đồng nghĩa hiệu năng giống nhau

Hai CPU cùng ISA có thể chạy cùng một tệp mã máy nhưng có hiệu năng khác nhau do:

| Đặc tính | Ảnh hưởng có thể có |
| --- | --- |
| Xung nhịp, số lõi và khả năng thực thi song song | Lượng công việc có thể hoàn thành trên một đơn vị thời gian. |
| Pipeline, dự đoán nhánh, thực thi ngoài thứ tự | Hiệu quả xử lý chuỗi lệnh và các nhánh điều kiện. |
| Cache, độ trễ bộ nhớ, băng thông | Chi phí đọc/ghi dữ liệu, nhất là khi dữ liệu lớn hoặc truy cập rời rạc. |
| Phần mở rộng SIMD / gia tốc phần cứng | Mức tăng tốc có thể đạt được nếu phần mềm thực sự dùng tính năng đó. |
| Chính sách năng lượng, nhiệt, bộ lập lịch OS | Tần suất và thời lượng CPU được phép hoạt động ở mức hiệu năng cao. |
| Các tầng runtime, thông dịch, JIT hay dịch mã | Chi phí khởi động và thực thi, cùng các cơ hội tối ưu khác nhau. |

Chẳng hạn một chương trình đếm phần tử trong mảng có thể bị giới hạn bởi **băng thông bộ nhớ** trên một máy và bởi **CPU** trên máy khác. Cùng ISA không bảo đảm số chu kỳ cho mỗi công việc là giống nhau. Ngược lại, hai ISA khác nhau không thể được xếp hạng hiệu năng chỉ từ tên kiến trúc; cần đo khối lượng công việc thực tế trong môi trường cụ thể.

## 11. Ví dụ xuyên suốt: chuyển một công cụ từ máy A sang máy B

Giả sử đội phát triển có một công cụ dòng lệnh đọc tệp dữ liệu và tạo báo cáo:

```text
Máy A:
  CPU: x86-64
  OS: Linux
  File: bản thực thi ELF x86-64
  Dependencies: thư viện runtime và I/O phù hợp

Máy B:
  CPU: AArch64
  OS: Linux
  File được sao chép từ máy A: bản ELF x86-64
```

Ở máy A, loader có thể nhận dạng tệp và CPU có thể thực thi chỉ thị x86-64. Sang máy B, **cùng tên hệ điều hành không xóa được khác biệt ISA**: loader hoặc cơ chế khởi chạy thông thường không thể cho CPU AArch64 thực hiện trực tiếp mã x86-64.

Để chuyển công cụ một cách có hệ thống:

1. **Xác định ISA của tệp** và ISA CPU đích, kể cả những phần mở rộng bắt buộc.
2. **Xác định định dạng thực thi và ABI** mà hệ điều hành đích hỗ trợ.
3. **Chọn cách tương thích:** tạo bản build AArch64 hoặc dùng công cụ dịch/mô phỏng đáp ứng yêu cầu.
4. **Kiểm tra phụ thuộc:** thư viện native, loader động, cấu hình, giao diện I/O, quyền đọc tệp và phiên bản hệ thống.
5. **Chạy thử hành vi và hiệu năng:** kết quả báo cáo có đúng không; có lỗi ở đoạn mã đặc biệt, truy cập dữ liệu không căn chỉnh hay hoạt động đồng thời không?

Nếu có mã nguồn và công cụ build phù hợp, tạo bản native cho máy B thường là hướng tự nhiên. Nếu chỉ có tệp x86-64, một lớp dịch/mô phỏng có thể là lựa chọn trong những môi trường hỗ trợ. Hai hướng đều cần kiểm tra các phụ thuộc của ứng dụng, không chỉ kiểm tra CPU.

### 11.1. Tại sao “mở được” vẫn chưa có nghĩa “chạy đúng”?

Ngay cả khi tệp được nạp thành công, vấn đề vẫn có thể xuất hiện sau đó:

- Một đoạn mã tối ưu gọi đến **lệnh mở rộng CPU** mà máy hiện tại không hỗ trợ.
- Một thư viện động có **ABI hoặc phiên bản không tương thích**.
- Phần mềm diễn giải dữ liệu nhị phân dựa trên **thứ tự byte hoặc cấu trúc bộ nhớ** không được bảo đảm.
- Một thuật toán đồng thời có **lỗi đồng bộ** chỉ lộ ra khi cách thực thi khác đi.
- Một thao tác I/O yêu cầu **quyền hoặc dịch vụ hệ thống** không có trong môi trường mới.

Do đó, **khả năng khởi động**, **khả năng hoàn thành tác vụ đúng** và **hiệu năng chấp nhận được** là ba mức kiểm tra khác nhau.

## 12. Quy trình chẩn đoán lỗi liên quan đến ISA và kiến trúc

Khi gặp sự cố thực thi, có thể khoanh vùng theo thời điểm lỗi:

| Hiện tượng | Nơi cần kiểm tra trước | Hướng tìm nguyên nhân |
| --- | --- | --- |
| Hệ thống báo không nhận dạng được tệp/chương trình | Loader, định dạng tệp, ISA đích | Tệp có đúng định dạng và kiến trúc cho môi trường hiện tại không? |
| Không nạp được thư viện | ABI, kiến trúc và phiên bản thư viện | Thư viện có được xây cho cùng nền tảng và đáp ứng phụ thuộc không? |
| Lỗi chỉ thị không hợp lệ khi đang chạy | ISA cơ bản, phần mở rộng CPU, JIT/dịch mã | Đường mã đang thực hiện có dùng lệnh mà CPU hoặc lớp dịch không hỗ trợ không? |
| Lỗi truy cập bộ nhớ | Địa chỉ, quyền, căn chỉnh, cấu trúc dữ liệu | Có truy cập ngoài phạm vi, sai quyền hoặc giả định bố trí dữ liệu không hợp lệ không? |
| Chỉ lỗi khi chuyển CPU hoặc tăng số luồng | Memory ordering, thao tác nguyên tử, đồng bộ | Có data race hay dựa vào thứ tự thực thi không được bảo đảm không? |
| Chạy được nhưng trả kết quả khác | Định dạng dữ liệu, kích thước kiểu, số học, phụ thuộc | Có giả định nền tảng không đúng hoặc hành vi không xác định ở tầng chương trình không? |
| Chạy đúng nhưng chậm | Cache, băng thông, SIMD, CPU, runtime/OS | Công việc bị giới hạn ở CPU, bộ nhớ, I/O hay chi phí dịch/thông dịch? |

Tên và thông điệp lỗi cụ thể khác nhau theo hệ điều hành và runtime. Chẳng hạn lỗi “illegal instruction” thường gợi ý chỉ thị không được hỗ trợ hoặc thao tác không hợp lệ trong ngữ cảnh, nhưng **chưa đủ để kết luận chỉ do khác họ ISA**; cần xác định lệnh và điều kiện thực sự.

## 13. Checklist khi đánh giá một chương trình có chạy trên máy đích không

Với một tệp thực thi hoặc một thành phần native, hãy hỏi theo thứ tự:

1. **Mã được biểu diễn như thế nào?** Mã máy native, mã nguồn, bytecode hay mô-đun cho host?
2. **ISA của mã là gì?** CPU đích có hỗ trợ ISA, chế độ chạy và các phần mở rộng bắt buộc không?
3. **Cách đưa mã vào thực thi là gì?** Loader, interpreter, VM, JIT hoặc bộ dịch mã nào sẽ xử lý nó?
4. **Định dạng tệp và ABI có phù hợp không?** Có đúng quy ước gọi, biểu diễn dữ liệu, thư viện và công cụ liên kết không?
5. **OS hoặc môi trường chủ có cung cấp API cần thiết không?** Các system call, tệp, mạng, quyền và tài nguyên đã sẵn sàng chưa?
6. **Có giả định kiến trúc ẩn không?** Thứ tự byte, căn chỉnh, độ rộng con trỏ, thao tác nguyên tử hoặc cách bố trí dữ liệu?
7. **Đã kiểm tra lúc chạy chưa?** Chương trình có chạy đúng toàn bộ đường mã và đạt hiệu năng thực tế mong muốn không?

Với chương trình hoàn toàn được môi trường chủ quản lý, checklist này áp dụng **cho cả chương trình và host**: host phải chạy được trên máy, đồng thời chương trình phải tương thích với quy tắc và khả năng mà host cung cấp.

## 14. Tự kiểm tra cách hiểu

**Tình huống A.** Hai máy đều dùng CPU x86-64. Một tệp native chạy trên hệ điều hành thứ nhất nhưng không mở được trên hệ điều hành thứ hai. Có thể kết luận CPU thứ hai không hiểu x86-64 không?

**Không.** ISA đã giống nhau theo giả thiết; trước hết cần kiểm tra định dạng thực thi, loader, hệ điều hành, ABI, thư viện và các ràng buộc khác.

**Tình huống B.** Một CPU cũ cùng họ ISA chạy được phần lớn ứng dụng, nhưng một phiên bản tối ưu mới báo lỗi ở lệnh vector. Vậy nguyên nhân có thể là gì?

Ứng dụng có thể sử dụng **phần mở rộng tập lệnh** không hiện diện hoặc không sẵn sàng trên CPU/môi trường này. Cần xác định lệnh, mức hỗ trợ và khả năng sử dụng đường mã dự phòng.

**Tình huống C.** Có máy ảo hoặc container, vậy mọi mã máy đều chạy được trên bất kỳ CPU nào?

**Không.** Cần phân biệt ảo hóa hệ thống với mô phỏng/dịch mã ISA; container thông thường không dịch chỉ thị của CPU. Cần xác định thành phần nào thật sự hỗ trợ sự khác biệt kiến trúc.

**Tình huống D.** Cùng một chương trình chạy đúng trên hai CPU cùng ISA nhưng thời gian xử lý khác nhau. Đây có nhất thiết là lỗi runtime không?

**Không.** Vi kiến trúc, xung nhịp, cache, băng thông bộ nhớ, OS và tải hệ thống có thể làm thay đổi hiệu năng mà không thay đổi tính đúng đắn.

## Tổng kết

**ISA định nghĩa tập hành vi máy mà mã native có thể yêu cầu CPU thực hiện.** **Vi kiến trúc** quyết định cách một bộ xử lý cụ thể triển khai ISA và góp phần quyết định hiệu năng. Để chương trình hoạt động, còn phải có **cơ chế khởi chạy, định dạng tệp và ABI phù hợp, các dịch vụ hệ điều hành hoặc môi trường chủ cần thiết, thư viện, tài nguyên và quyền truy cập**.

Một chương trình không tương thích ISA có thể cần **biên dịch lại, thông dịch, JIT, mô phỏng hoặc dịch nhị phân**, tùy dạng mã và nền tảng. Ngay cả khi ISA tương thích, vẫn cần kiểm tra phần mở rộng CPU, tổ chức bộ nhớ, ABI, phụ thuộc và hành vi thực tế lúc chạy.

Nhìn chương trình qua **các lớp môi trường thực thi** giúp giải thích vì sao có sự khác nhau giữa “CPU hiểu lệnh”, “loader nạp được chương trình”, “chương trình chạy đúng” và “chương trình chạy hiệu quả” — những điều kiện liên quan chặt chẽ nhưng không đồng nhất.
