# CPU, RAM, thiết bị lưu trữ và thiết bị vào ra

Khi người dùng mở một ứng dụng, hệ điều hành chuẩn bị tiến trình; **CPU** thực thi những lệnh cần thiết; **RAM** giữ mã và dữ liệu đang làm việc; **SSD/HDD** lưu tệp qua các lần khởi động; còn **thiết bị vào ra (I/O)** cho phép chương trình nhận yêu cầu, hiển thị kết quả, đọc đĩa và giao tiếp qua mạng. Các bộ phận phối hợp nhưng có vai trò và tính chất rất khác nhau.

Hiểu đúng các vai trò này giúp giải thích vì sao máy có CPU nhanh vẫn mở tệp chậm, vì sao nâng RAM đôi khi giảm tình trạng giật hơn nâng CPU, vì sao ổ SSD có lợi thế với nhiều lượt đọc nhỏ và vì sao thao tác ghi tệp trả thành công chưa chắc đồng nghĩa dữ liệu đã an toàn trước mọi sự cố.

Bài thuộc chương **Máy tính và thực thi** của **COMPUTER_SCIENCE_FUNDAMENTALS**, nhằm xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp. Nội dung kết nối các khái niệm này với hoạt động của hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Trình bày chức năng của **CPU, thanh ghi, cache, RAM, SSD/HDD và thiết bị I/O**.
2. Mô tả ở mức khái niệm chu trình **fetch – decode – execute** của một lệnh máy.
3. Phân biệt **ISA**, vi kiến trúc CPU, mã nguồn, mã máy, runtime và hệ điều hành.
4. Hiểu vì sao **xung nhịp, số lõi và số luồng phần cứng** không tự quyết định tốc độ ứng dụng.
5. Giải thích **phân cấp bộ nhớ**, cache hit/miss và tính cục bộ truy cập.
6. Phân biệt **RAM vật lý, không gian địa chỉ ảo, trang nhớ, TLB và page fault**.
7. Giải thích vì sao RAM thông dụng khác với thiết bị lưu trữ bền vững.
8. Mô tả vai trò của **filesystem, driver, bộ điều khiển, interrupt, DMA và bus**.
9. Vẽ đường đi dữ liệu trong trường hợp mở ứng dụng, đọc/ghi tệp và xử lý một yêu cầu web.
10. Phân biệt **latency, bandwidth, throughput, IOPS** và các đơn vị đo liên quan.
11. Xác định nút thắt **CPU-bound, memory-bound, I/O-bound** dựa trên dữ liệu đo.
12. Hiểu giới hạn của song song hóa, hàng đợi, bộ đệm và áp lực tài nguyên.
13. Viết ví dụ Python đọc tệp theo khối và đo thời lượng mà không đưa toàn bộ dữ liệu vào RAM.
14. Nhận biết các rủi ro về độ bền ghi, mất điện, sao lưu và an toàn truy cập tài nguyên.

## 2. Sơ đồ tổng thể máy tính

~~~mermaid
flowchart TD
    APP["Ứng dụng và người dùng"] --> OS["Hệ điều hành / runtime"]
    OS --> CPU["CPU: thực thi lệnh"]
    CPU <--> CACHE["Cache CPU"]
    CACHE <--> RAM["RAM: dữ liệu đang làm việc"]
    OS <--> DRIVER["Driver và hệ thống I/O"]
    DRIVER <--> DISK["SSD / HDD: lưu trữ"]
    DRIVER <--> NET["Mạng / bàn phím / màn hình"]
~~~

Sơ đồ mang tính **chức năng**, không phải bản vẽ chi tiết dây dẫn: dữ liệu từ SSD có thể được truyền bằng DMA vào RAM mà không cần CPU chép từng byte, và các thiết bị có bộ điều khiển riêng.

| Thành phần | Công việc chủ yếu | Ví dụ |
| --- | --- | --- |
| **CPU** | Thực hiện lệnh và tính toán | Cộng số, so sánh, rẽ nhánh |
| **Register** | Giữ một lượng nhỏ trạng thái/toán hạng gần đơn vị thực thi | Toán hạng của một lệnh |
| **Cache CPU** | Giữ dữ liệu/lệnh có tính cục bộ gần CPU | Cache line của một mảng |
| **RAM** | Giữ mã, trang nhớ và dữ liệu đang hoạt động | Bộ nhớ tiến trình |
| **Lưu trữ** | Giữ tệp lâu dài | File bài học trên SSD |
| **Thiết bị I/O** | Trao đổi dữ liệu với bên ngoài | NIC, ổ đĩa, màn hình |
| **Hệ điều hành** | Điều phối tài nguyên, bảo vệ tiến trình, cung cấp API | Scheduler, virtual memory, filesystem |

**CPU không phải RAM; RAM không phải ổ đĩa.** Chọn sai khái niệm dẫn đến chọn sai cách tối ưu.

## 3. Bit, byte và cách thông tin được biểu diễn

Máy tính điện tử số biểu diễn dữ liệu thông qua những trạng thái nhị phân:

- **Bit:** giá trị 0 hoặc 1.
- **Byte:** thường là 8 bit trong máy tính hiện đại.
- **Số nguyên:** dãy bit được diễn giải theo quy tắc có dấu hoặc không dấu.
- **Văn bản:** dãy byte theo bảng mã như UTF-8.
- **Hình ảnh/âm thanh:** giá trị số theo định dạng và quy tắc mã hóa.
- **Lệnh máy:** dãy bit có ý nghĩa theo một tập lệnh cụ thể.

Cùng một byte có giá trị 65 có thể được hiểu là số nguyên 65, ký tự A trong ASCII hoặc một phần của định dạng dữ liệu khác. **Bit tự nó không mang ý nghĩa đầy đủ nếu thiếu quy tắc giải mã**.

### 3.1. Mã nguồn và mã máy

Ví dụ:

~~~python
total = a + b
~~~

CPU không thực thi cú pháp Python này như một lệnh phần cứng nguyên thủy. Runtime Python và mã máy tương ứng thực hiện các thao tác cần thiết để thỏa ngữ nghĩa câu lệnh.

Trong C, mã nguồn thường được biên dịch thành mã máy cho một kiến trúc mục tiêu. Trong Java, mã có thể đi qua bytecode và JVM. Một dòng mã nguồn **không nhất thiết tương ứng đúng một lệnh máy**.

### 3.2. Lưu trữ tệp khác bộ nhớ trong thời gian chạy

Một tệp mã nguồn nằm trên ổ lưu trữ có thể được đọc, phân tích hoặc biên dịch. Khi thực thi, các trang mã và dữ liệu mà tiến trình cần có thể được ánh xạ vào bộ nhớ; hệ điều hành có thể **nạp theo nhu cầu**, không bắt buộc đọc toàn bộ tệp ngay.

## 4. CPU có những khối chức năng nào?

**Central Processing Unit (CPU)** thực thi các lệnh kiến trúc máy như:

- Phép toán số học và logic.
- Nạp/lưu dữ liệu.
- So sánh và rẽ nhánh.
- Điều khiển luồng lệnh.
- Các thao tác chuyên biệt tùy ISA.

Những thành phần thường được giới thiệu:

| Khối | Vai trò |
| --- | --- |
| **ALU** | Thực hiện số học và logic; CPU thực tế có thể có nhiều đơn vị chuyên dụng |
| **Thanh ghi** | Toán hạng và trạng thái gần bộ thực thi |
| **Program counter / instruction pointer** | Thông tin về luồng lệnh đang được thực hiện |
| **Control logic** | Giải mã và phối hợp thực thi |
| **Cache** | Lưu bản sao dữ liệu/lệnh để giảm truy cập RAM |
| **MMU/TLB** | Hỗ trợ dịch và kiểm soát địa chỉ bộ nhớ |

Một CPU hiện đại có thể có pipeline, dự đoán nhánh, xử lý ngoài thứ tự, vector unit và nhiều cấp cache. Mô hình nhập môn không nhằm liệt kê toàn bộ vi kiến trúc.

### 4.1. CPU không tự quản lý mọi thiết bị

CPU chạy mã hệ điều hành và driver để thiết lập I/O, nhưng **bộ điều khiển thiết bị** có thể thực hiện công việc riêng. Hệ điều hành có thể cho CPU chạy một tác vụ khác trong khi tệp đang được đọc.

## 5. Chu trình fetch – decode – execute

Một cách mô tả lệnh máy ở mức cơ bản:

1. **Fetch:** lấy lệnh từ hệ thống nhớ/cache.
2. **Decode:** giải mã loại lệnh và toán hạng.
3. **Execute:** thực hiện thao tác và cập nhật trạng thái/kết quả.

~~~mermaid
flowchart LR
    PC["Vị trí lệnh"] --> F["Fetch"]
    F --> D["Decode"]
    D --> E["Execute"]
    E --> S["Kết quả / cập nhật trạng thái"]
    S --> PC
~~~

Ví dụ một vòng lặp cộng mảng có những hành động:

~~~text
Lấy phần tử
Cộng vào tổng
Tăng chỉ số
So sánh điều kiện dừng
Lặp hoặc thoát
~~~

Đây là **mô tả thuật toán**, không khẳng định mỗi hành động luôn ứng với một lệnh máy.

### 5.1. Vì sao CPU thực tế phức tạp hơn?

CPU có thể thực hiện nhiều giai đoạn chồng lấn, giải mã nhiều lệnh, dự đoán nhánh hoặc thực thi ngoài thứ tự khi phụ thuộc dữ liệu cho phép. Vì vậy mô hình ba bước là **công cụ suy luận ban đầu**, không phải sơ đồ thời gian chính xác của mọi CPU.

## 6. ISA khác với vi kiến trúc và hệ điều hành

**Instruction Set Architecture (ISA)** mô tả giao diện lệnh máy mà phần mềm cấp thấp có thể dựa vào: lệnh, thanh ghi kiến trúc và những quy tắc liên quan.

Ví dụ các họ ISA gồm **x86-64** và **AArch64**. Hai CPU có cùng ISA vẫn có thể khác nhau về:

- Bộ nhớ đệm và đường truyền tới RAM.
- Độ sâu pipeline và dự đoán nhánh.
- Số lượng đơn vị thực thi.
- Mức tiêu thụ điện và nhiệt.
- Hiệu năng của từng workload.

### 6.1. Chương trình chạy được trên máy nào?

Mã máy x86-64 không tự động được CPU chỉ hỗ trợ AArch64 hiểu trực tiếp. Có thể cần biên dịch lại, giả lập hoặc một lớp dịch thực thi phù hợp, đồng thời bảo đảm tương thích với hệ điều hành và thư viện.

### 6.2. Hệ điều hành là tầng khác

**OS** cung cấp tiến trình, luồng, hệ thống tệp, socket, quyền và quản lý bộ nhớ. Hai máy có cùng ISA có thể dùng hai hệ điều hành khác nhau với giao diện lập trình khác nhau.

## 7. Thanh ghi và dữ liệu trung gian

**Register** giữ một lượng nhỏ dữ liệu/trạng thái mà CPU sử dụng để thực thi lệnh. Trong một số ISA, chương trình nạp dữ liệu từ RAM/cache vào thanh ghi trước khi tính toán.

~~~text
Đọc toán hạng
 -> thực hiện phép tính trên đơn vị thực thi
 -> dùng hoặc ghi kết quả
~~~

Thanh ghi có số lượng hữu hạn và không thể thay thế RAM cho các tập dữ liệu lớn.

### 7.1. Tên biến không bằng vị trí thanh ghi

Một biến **total** trong mã C được tối ưu có thể ở thanh ghi, vùng stack hoặc thậm chí không có một ô nhớ riêng nếu trình biên dịch loại bỏ trung gian. Trong Python, tên cục bộ thường là binding tới đối tượng do runtime quản lý.

**Tên trong ngôn ngữ lập trình là khái niệm logic; bố trí byte phụ thuộc cách thực thi.**

## 8. GHz, IPC và chi phí CPU

**Xung nhịp** đo chu kỳ trên giây, thường được công bố bằng GHz. Nhưng số lệnh và lượng công việc hoàn thành mỗi chu kỳ phụ thuộc thiết kế và workload.

Một mô hình gần đúng:

\[
T_{\text{CPU}}\approx
\frac{N_{\text{instructions}}\times CPI}{f}
=\frac{N_{\text{instructions}}}{IPC\times f},
\]

với CPI là chu kỳ trung bình trên mỗi lệnh, IPC là lệnh trung bình mỗi chu kỳ và f là tần số.

### 8.1. Ví dụ lý tưởng

Giả sử cần \(2\times10^9\) lệnh, IPC trung bình 2 và tần số 2 GHz:

\[
T\approx\frac{2\times10^9}{2\times2\times10^9}=0.5\text{ giây}.
\]

Đây là **bài toán công thức**, không phải một phép benchmark CPU. Trong thực tế, cache miss, nhánh, runtime, lập lịch và tần số thay đổi theo nhiệt/điện đều ảnh hưởng.

### 8.2. Vì sao GHz cao hơn chưa chắc nhanh hơn?

CPU có thể khác IPC, số lệnh thực thi, cache, đơn vị vector, khả năng song song và giới hạn năng lượng. Ngoài ra, nếu chương trình chủ yếu **chờ mạng**, tăng xung CPU có thể chỉ làm phần nhỏ của tổng thời gian nhanh hơn.

## 9. Lõi CPU và các loại luồng

**Core:** một đơn vị thực thi trong CPU, có thể xử lý một hoặc nhiều ngữ cảnh phần cứng tùy thiết kế.

**Hardware thread/logical processor:** một ngữ cảnh thực thi được CPU trình bày cho hệ điều hành; nhiều luồng logic có thể **chia sẻ tài nguyên của cùng lõi**.

**Software thread:** đơn vị thực thi/lập lịch của chương trình theo OS hoặc runtime.

Không nên đồng nhất:

- 16 logical processors với 16 lõi độc lập.
- 8 lõi với mọi chương trình nhanh gấp 8 lần.
- Nhiều thread với tất cả thread luôn chạy bằng CPU cùng lúc.

### 9.1. Ví dụ đa nhiệm

~~~text
Thread A: tính điểm trên CPU
Thread B: chờ đọc tệp
Thread C: chờ phản hồi mạng
~~~

Khi B hoặc C đang chờ, hệ điều hành có thể cho CPU chạy A hay tác vụ khác. Đây là một lý do sự đồng thời có thể cải thiện **mức sử dụng tài nguyên**, không chỉ tăng số phép toán CPU.

### 9.2. Giới hạn tăng tốc

Phần công việc bắt buộc tuần tự, tranh chấp cache/RAM và chi phí khóa làm tốc độ không tăng tuyến tính với số luồng.

## 10. RAM: bộ nhớ làm việc

**Random Access Memory (RAM)** chứa nhiều dữ liệu chương trình đang dùng, mã và trạng thái của tiến trình cũng như cache của hệ điều hành.

Đặc điểm điển hình của DRAM:

- Có thể truy cập theo địa chỉ một cách linh hoạt.
- Thường nhanh hơn I/O lưu trữ thứ cấp.
- Dung lượng lớn hơn nhiều so với thanh ghi/cache, nhưng vẫn hữu hạn.
- **Volatile:** mất nội dung khi mất nguồn bình thường.

RAM **không thực thi phép tính thay CPU**; nó là nơi lưu dữ liệu mà CPU và các thiết bị có thể sử dụng theo kiến trúc.

### 10.1. Vì sao tăng RAM có thể giúp?

Nếu các ứng dụng cần nhiều dữ liệu hơn RAM vật lý có thể cấp, OS có thể thu hồi trang, phải đọc lại hoặc dùng swap. Tăng RAM hoặc giảm tập dữ liệu đang hoạt động giúp tránh nhiều thao tác đắt.

Nếu máy đã đủ RAM và thuật toán CPU-bound, tăng RAM không tự biến chương trình thành nhanh gấp đôi.

## 11. Phân cấp bộ nhớ

~~~text
          Thường gần CPU, nhỏ và nhanh hơn
                    +-----------+
                    | Register  |
                    +-----------+
                   +-------------+
                   | Cache L1    |
                   +-------------+
                  +---------------+
                  | Cache L2/L3   |
                  +---------------+
                +-------------------+
                | RAM               |
                +-------------------+
              +-----------------------+
              | SSD / HDD             |
              +-----------------------+
          Thường dung lượng lớn hơn, trễ cao hơn
~~~

Đây là mô hình định tính, không phải thời gian truy cập cố định cho mọi CPU và mọi ổ đĩa.

| Tầng | Lợi thế | Hạn chế |
| --- | --- | --- |
| Register | Sát nơi thực thi lệnh | Rất ít |
| L1 | Độ trễ rất thấp theo thiết kế | Dung lượng nhỏ |
| L2/L3 | Giảm truy cập RAM | Trễ hơn L1 trong nhiều hệ thống |
| RAM | Chứa nhiều dữ liệu đang hoạt động | Dung lượng hữu hạn và volatile |
| SSD | Lưu tệp bền vững, truy cập ngẫu nhiên tốt trong nhiều workload | Chậm hơn RAM, có giới hạn flash |
| HDD | Dung lượng lớn và chi phí/byte thường có lợi | Truy cập ngẫu nhiên bị hạn chế bởi cơ học |

**Sở dĩ cần nhiều tầng** vì công nghệ nhanh, lớn, rẻ và ít tiêu thụ năng lượng không thể đồng thời tối ưu mọi đặc tính. Phần mềm thường tận dụng việc dữ liệu được truy cập **không đồng đều**.

## 12. Cache CPU, cache hit và cache miss

**Cache CPU** giữ bản sao của một phần dữ liệu hoặc lệnh được sử dụng gần đây hay có tính cục bộ.

- **Hit:** dữ liệu cần đã có ở cấp cache đang xét.
- **Miss:** phải tra cấp nhớ khác hoặc thực hiện cơ chế bổ sung.

Một miss quan trọng có thể làm CPU chờ dữ liệu; nhưng CPU hiện đại có thể che một phần độ trễ nhờ thực thi ngoài thứ tự, prefetch và nhiều yêu cầu bộ nhớ đồng thời.

### 12.1. Cache line

Cache thường trao đổi dữ liệu theo **khối (cache line)** thay vì từng byte riêng. Khi truy cập một phần tử, các byte lân cận có thể được mang vào cùng khối.

Kích thước cache line phụ thuộc kiến trúc. Không nên dùng một kích thước cụ thể như quy luật cho mọi CPU.

### 12.2. Cache coherence

CPU đa lõi có cơ chế quản lý bản sao dữ liệu giữa các cache theo mô hình bộ nhớ và phần cứng. Nhưng **cache coherence không thay thế đồng bộ ứng dụng** như lock, atomic operation hoặc hợp đồng về thứ tự truy cập giữa các thread.

## 13. Tính cục bộ và thứ tự truy cập dữ liệu

- **Temporal locality:** dữ liệu vừa dùng có khả năng sớm được dùng lại.
- **Spatial locality:** dữ liệu gần vị trí vừa truy cập có khả năng được dùng tiếp.

Ví dụ một ma trận được lưu **row-major**:

~~~python
# Lược đồ truy cập của một array hai chiều.
for row in range(rows):
    for col in range(cols):
        use(matrix[row, col])
~~~

Thường tận dụng cục bộ không gian tốt hơn cách duyệt từng cột:

~~~python
for col in range(cols):
    for row in range(rows):
        use(matrix[row, col])
~~~

Hai cách đều truy cập R×C phần tử: Θ(RC) số lượt trong mô hình đó. Nhưng độ trễ thực tế có thể khác do cache và bố cục dữ liệu.

**Lưu ý:** list of lists trong Python và mảng NumPy/C có bố cục vật lý khác nhau, nên ví dụ chỉ minh họa nguyên lý **bố cục row-major liên tục**.

### 13.1. Từ Big-O đến hệ thống

Độ phức tạp số phép toán không nói hết số cache miss và lượng dữ liệu truyền. Một thuật toán có Big-O tốt vẫn có thể chậm nếu truy cập bộ nhớ phân tán hoặc tạo quá nhiều đối tượng.

## 14. RAM vật lý và không gian địa chỉ ảo

Một tiến trình thường hoạt động trong **virtual address space** do OS và phần cứng hỗ trợ. Địa chỉ mà chương trình sử dụng không nhất thiết là địa chỉ vật lý trực tiếp trong DRAM.

~~~mermaid
flowchart LR
    APP["Tiến trình: địa chỉ ảo"] --> CPU["CPU / MMU"]
    CPU --> TLB["TLB / dịch địa chỉ"]
    TLB --> PAGE["Bảng trang khi cần"]
    PAGE --> RAM["Trang RAM vật lý"]
~~~

Trong thực tế, **TLB hit** có thể tránh việc tra bảng trang; TLB miss dẫn tới cơ chế dịch địa chỉ tùy thiết kế.

### 14.1. Tại sao bộ nhớ ảo quan trọng?

- Cách ly các tiến trình.
- Bảo vệ quyền đọc/ghi/thực thi.
- Cấp phát và ánh xạ bộ nhớ linh hoạt.
- Hỗ trợ file-backed mapping và nạp theo nhu cầu.
- Giảm phụ thuộc của chương trình vào địa chỉ RAM vật lý cố định.

### 14.2. Địa chỉ ảo lớn không đồng nghĩa dùng lượng RAM tương ứng

Một tiến trình có thể dự trữ không gian địa chỉ chưa được gán trang vật lý. **Virtual size, resident memory và lượng bộ nhớ đã commit** là những thước đo khác nhau.

## 15. Trang nhớ, TLB, page fault và swap

Bộ nhớ ảo thường được tổ chức theo **trang (page)**. Kích thước 4 KiB thường gặp nhưng không phải quy tắc duy nhất.

**TLB** cache thông tin dịch địa chỉ. TLB miss không có nghĩa máy phải truy cập SSD; phần cứng có thể tra bảng trang trong RAM.

**Page fault** có thể xuất hiện khi:

1. Cần cấp phát trang mới và điền dữ liệu ban đầu.
2. Một trang từ tệp cần được nạp theo nhu cầu.
3. Ghi lên trang dùng **copy-on-write**.
4. Truy cập vi phạm quyền bảo vệ.
5. Trang cần đọc lại từ swap hoặc cơ chế tương đương.

**Không phải mọi page fault đều đọc đĩa, và không phải mọi page fault là lỗi của chương trình.**

### 15.1. Áp lực bộ nhớ

Khi tập dữ liệu đang hoạt động quá lớn, OS có thể thu hồi cache, dùng swap hoặc áp dụng các chính sách khác. Nếu phần lớn thời gian dành để đổi trang thay vì làm việc hữu ích, hệ thống có thể rơi vào tình trạng **thrashing**.

Đó là lý do cần đo **áp lực bộ nhớ, page faults và swap activity**, không chỉ nhìn phần trăm RAM đang dùng.

## 16. Các vùng nhớ trong một tiến trình

Mô hình đơn giản:

~~~text
Không gian địa chỉ tiến trình (khái niệm)
+------------------------------------+
| Mã và thư viện được ánh xạ         |
+------------------------------------+
| Dữ liệu tĩnh, dữ liệu runtime       |
+------------------------------------+
| Cấp phát động / đối tượng          |
+------------------------------------+
| Các vùng ánh xạ khác               |
+------------------------------------+
| Stack thực thi của một thread      |
+------------------------------------+
~~~

Sơ đồ không mô tả thứ tự địa chỉ cố định; một tiến trình có thể có nhiều thread và vùng stack khác nhau.

### 16.1. Stack lời gọi và heap bộ nhớ động

**Call stack** giữ hoặc đại diện ngữ cảnh những lời gọi đang hoạt động. **Memory heap** liên quan tới cấp phát động và lifetime đối tượng; nó không phải cấu trúc heap dùng cho priority queue.

### 16.2. Dữ liệu local có thể sống lâu hơn lời gọi

~~~python
def create_scores():
    local_scores = [70, 80, 90]
    return local_scores

saved_scores = create_scores()
print(saved_scores)
~~~

Tên local hết phạm vi khi lần gọi kết thúc, nhưng đối tượng list có thể vẫn tồn tại vì caller giữ tham chiếu. Không nên nói **mọi dữ liệu tạo trong hàm đều bị xóa khi hàm trả**.

## 17. SSD và HDD: lưu trữ thứ cấp

**SSD/HDD** chủ yếu được dùng để lưu tệp và dữ liệu có khả năng tồn tại qua việc tắt ứng dụng/mất nguồn bình thường, khác với DRAM làm bộ nhớ làm việc.

### 17.1. HDD

HDD sử dụng **đĩa từ quay** và đầu đọc/ghi cơ học. Nó thường phù hợp nhu cầu dung lượng lớn nhưng truy cập ngẫu nhiên bị giới hạn bởi việc di chuyển đầu đọc/chờ quay.

### 17.2. SSD

SSD sử dụng **flash và bộ điều khiển**, không cần đầu đọc quay. Nó thường có độ trễ truy cập ngẫu nhiên thấp hơn HDD, nhưng đặc điểm hiệu năng còn phụ thuộc:

- Loại flash và bộ điều khiển.
- Giao diện truyền.
- Kích thước, kiểu đọc/ghi và độ sâu hàng đợi.
- Nhiệt độ, bộ nhớ đệm và dung lượng trống.
- Giới hạn độ bền ghi và quản lý hao mòn flash.

### 17.3. Bảng so sánh

| Yếu tố | HDD | SSD |
| --- | --- | --- |
| Cơ chế | Từ tính và cơ học | Flash/bộ điều khiển |
| Truy cập ngẫu nhiên | Thường chậm hơn | Thường tốt hơn đáng kể |
| I/O tuần tự | Có thể phù hợp lưu trữ lớn | Có thể có băng thông cao |
| Rung và tiếng ồn từ đĩa quay | Có | Không có đĩa quay |
| Độ bền | Có rủi ro cơ học/điện tử | Có hao mòn flash/lỗi điện tử |
| Chi phí/dung lượng | Thường có lợi cho kho lớn | Phụ thuộc loại và giá thị trường |

Không thể khẳng định **mọi SSD nhanh hơn mọi HDD ở mọi phép thử** khi không biết cấu hình.

## 18. SATA, PCIe, NVMe và M.2

Những thuật ngữ này nói về các khía cạnh khác nhau:

- **SATA:** giao diện kết nối lưu trữ phổ biến.
- **PCIe:** đường kết nối thiết bị tốc độ cao.
- **NVMe:** giao thức truy cập thiết bị lưu trữ không bay hơi, thường chạy trên PCIe.
- **M.2:** dạng/khe cắm vật lý; một số ổ M.2 có thể dùng SATA, một số dùng NVMe/PCIe.

Vì vậy **ổ M.2 không tự động nghĩa là ổ NVMe tốc độ cao**. Cần kiểm tra giao thức và khả năng của cả máy lẫn ổ.

### 18.1. Băng thông ổ không quyết định toàn bộ ứng dụng

Nếu CPU đang giải nén chậm, mạng là nút thắt hoặc dữ liệu đã nằm trong page cache, nâng ổ SSD có thông số băng thông lớn hơn có thể chỉ cải thiện rất ít.

## 19. Hệ thống tệp: từ tên tệp tới dữ liệu lưu trữ

**Filesystem** quản lý tệp, thư mục, metadata, quyền truy cập và cách dữ liệu được lưu trên thiết bị.

~~~python
from pathlib import Path

path = Path("scores.txt")
text = path.read_text(encoding="utf-8")
~~~

Ứng dụng dùng tên tệp và API, không tự điều khiển vị trí từng byte trên flash hoặc đĩa từ. OS, filesystem, driver và bộ điều khiển phối hợp thực hiện.

### 19.1. File không nhất thiết nằm liên tục vật lý

Hệ thống tệp có thể phân bố nội dung của một file trên nhiều khối/vùng, lưu metadata và ánh xạ vị trí logic sang vị trí thiết bị.

### 19.2. Đọc file không phải lúc nào cũng đụng SSD

Khi dữ liệu đã nằm trong **page cache**, một lời gọi đọc có thể được phục vụ từ RAM.

Vì vậy hai lần đọc cùng tệp có thể có thời gian khác nhau, dù không có thay đổi nào trong hiệu năng vật lý của SSD.

## 20. Cache CPU khác page cache OS

| Thuộc tính | Cache CPU | Page cache của OS |
| --- | --- | --- |
| Tầng | Phần cứng gần CPU | Hệ điều hành dùng RAM |
| Lưu gì? | Cache line chứa lệnh/dữ liệu | Trang nội dung tệp và dữ liệu liên quan |
| Giảm truy cập tới | RAM | Thiết bị lưu trữ |
| Quản lý chủ yếu bởi | Phần cứng, coherence | Kernel |
| Phép đo | Cache hits/misses | File cache và I/O thực |

### 20.1. Ví dụ cache nóng/lạnh

~~~text
Lần đầu:
Ứng dụng -> OS -> cache miss -> ổ lưu trữ -> RAM -> ứng dụng

Lần sau:
Ứng dụng -> OS -> page cache hit -> RAM -> ứng dụng
~~~

OS còn có read-ahead, mmap và những đường I/O khác, nên đây chỉ là **sơ đồ khái niệm**.

**Page cache và cache CPU là hai tầng khác nhau**, dù đều nhằm tiết kiệm truy cập tới tài nguyên chậm hơn.

## 21. Thiết bị vào ra gồm những gì?

**Input/Output (I/O)** là việc trao đổi dữ liệu giữa chương trình/hệ thống với các thành phần ngoài phần tính toán đang chạy.

Một số ví dụ:

- **Bàn phím, chuột:** gửi sự kiện nhập.
- **Màn hình, máy in:** tạo đầu ra.
- **Card mạng (NIC):** nhận và gửi khung/gói dữ liệu qua kết nối.
- **SSD/HDD:** đọc và ghi dữ liệu lưu trữ.
- **Camera/micro:** đưa ảnh và âm thanh vào hệ thống.
- **USB, cảm biến, thiết bị nhúng:** giao tiếp với môi trường ngoài.

### 21.1. Lưu trữ cũng là một dạng I/O

SSD là **thiết bị lưu trữ**, còn hành động đọc và ghi SSD là **I/O lưu trữ**. Hai khái niệm không loại trừ nhau.

### 21.2. Vì sao I/O cần một giao diện?

Phần mềm không nên phụ thuộc vào từng tín hiệu điện và chi tiết phần cứng của mọi ổ đĩa hoặc card mạng. Hệ điều hành và driver cung cấp các giao diện có **quy tắc truy cập, xử lý lỗi và quyền** phù hợp.

## 22. Driver, bộ điều khiển, interrupt và DMA

Đường tương tác thiết bị ở mức đơn giản:

~~~mermaid
flowchart LR
    APP["Ứng dụng"] --> SYS["API / system call"]
    SYS --> DRV["Kernel / driver"]
    DRV --> CTRL["Bộ điều khiển"]
    CTRL --> DEV["Thiết bị"]
    DEV --> CTRL
    CTRL --> DRV
~~~

### 22.1. Driver

**Driver** là thành phần phần mềm giúp OS làm việc với một loại thiết bị. Nó có thể cấu hình bộ điều khiển, gửi yêu cầu, nhận thông báo và xử lý lỗi.

### 22.2. Interrupt

**Interrupt (ngắt)** cho phép thiết bị hoặc thành phần hệ thống báo sự kiện cần CPU xử lý, ví dụ một yêu cầu I/O đã hoàn tất.

Không phải mỗi byte hay mỗi yêu cầu I/O luôn gây một ngắt riêng. Một thiết bị có thể dùng **polling**, gộp ngắt hoặc những cơ chế tối ưu khác.

### 22.3. DMA

**Direct Memory Access (DMA)** hỗ trợ chuyển dữ liệu giữa thiết bị/bộ điều khiển và RAM mà không buộc CPU tự thực hiện lệnh sao chép cho từng byte.

CPU và OS vẫn có trách nhiệm **thiết lập yêu cầu, quản lý địa chỉ/bộ đệm, quyền truy cập, đồng bộ và xử lý hoàn tất**. DMA không có nghĩa CPU hoàn toàn không tham gia.

### 22.4. Tại sao DMA hữu ích?

Một thiết bị đọc dữ liệu tốc độ cao có thể chuyển nhiều byte mà không phải đánh thức CPU để tự xử lý từng byte theo mã ứng dụng. Tuy nhiên, đường I/O vẫn có thể có các thao tác **sao chép dữ liệu giữa vùng kernel và user** tùy API.

## 23. Bus, PCIe và kết nối thiết bị

Các linh kiện giao tiếp bằng các **bus/interconnect và bộ điều khiển** có khả năng khác nhau:

- CPU với bộ nhớ DRAM.
- PCIe cho nhiều thiết bị tốc độ cao.
- SATA hoặc NVMe cho những hệ thống lưu trữ phù hợp.
- USB cho thiết bị ngoại vi.
- Ethernet/Wi-Fi để giao tiếp qua mạng.

### 23.1. Latency và bandwidth khác nhau

Một đường truyền có **băng thông tối đa lớn** không nhất thiết có độ trễ phản hồi thấp. Chuyển một gói tin nhỏ có thể bị chi phối bởi khởi tạo yêu cầu và round-trip; chuyển một tệp lớn thường nhạy hơn với tốc độ truyền duy trì.

### 23.2. Không tối ưu một bộ phận trong cô lập

Một pipeline:

~~~text
Đọc SSD -> giải nén -> phân tích JSON -> gửi mạng
~~~

có thể bị giới hạn bởi **CPU giải nén**, ngay cả khi SSD có khả năng đọc nhanh hơn nhiều.

Cần nhìn vào **đường đi toàn bộ công việc**.

## 24. Ví dụ: khởi chạy một ứng dụng

Khi người dùng mở ứng dụng, một chuỗi điển hình có thể gồm:

1. OS nhận yêu cầu khởi chạy và kiểm tra quyền.
2. Tạo tiến trình hoặc ngữ cảnh thực thi thích hợp.
3. Thiết lập không gian địa chỉ, stack và các cấu trúc quản lý.
4. Ánh xạ mã và dữ liệu cần dùng vào không gian địa chỉ.
5. Một số trang được phục vụ từ RAM/page cache, số khác có thể cần đọc từ lưu trữ.
6. CPU chạy mã khởi tạo và runtime cần thiết.
7. Ứng dụng khởi tạo giao diện, thư viện và các tài nguyên khác.

~~~mermaid
flowchart TD
    USER["Người dùng mở ứng dụng"] --> OS["OS tạo / chuẩn bị tiến trình"]
    OS --> MAP["Ánh xạ mã và dữ liệu"]
    MAP --> CACHE{"Trang đã ở RAM?"}
    CACHE -->|Có| READY["Có thể dùng"]
    CACHE -->|Chưa| DISK["Đọc phần cần từ lưu trữ"]
    DISK --> READY
    READY --> EXEC["CPU thực thi mã khởi tạo"]
    EXEC --> UI["Ứng dụng sẵn sàng nhận sự kiện"]
~~~

Đây là mô hình khái niệm: không phải mọi OS hay mọi ứng dụng thực hiện đúng từng bước theo một thứ tự cứng. Có thể có nhiều thread, dynamic loader, JIT và I/O bất đồng bộ.

### 24.1. Tại sao mở ứng dụng chậm dù CPU không đầy tải?

Nguyên nhân có thể là đọc nhiều tệp nhỏ, thiếu RAM, nạp thư viện, chờ mạng, truy vấn tài nguyên ngoài hoặc tranh chấp thiết bị. Cần đo **thời gian khởi động theo giai đoạn**, không đoán chỉ từ %CPU.

## 25. Ví dụ: chương trình đọc tệp

~~~python
with open("scores.txt", "r", encoding="utf-8") as stream:
    content = stream.read()
~~~

Luồng khái niệm:

~~~text
Ứng dụng gọi read
  -> Runtime / kernel
     -> Page cache có dữ liệu? 
        -> Có: phục vụ từ RAM
        -> Không: yêu cầu thiết bị đọc
           -> Driver / bộ điều khiển
           -> Dữ liệu được đưa tới RAM/buffer phù hợp
  -> Ứng dụng nhận dữ liệu
  -> CPU giải mã văn bản và thực hiện logic
~~~

### 25.1. Đọc tệp không đồng nghĩa chỉ đọc thiết bị

Sau khi lấy bytes, chương trình còn có thể:

- Giải mã UTF-8.
- Tách dòng và trường.
- Chuyển chuỗi thành số.
- Kiểm tra tính hợp lệ.
- Tính toán và tạo đối tượng trong RAM.

Nếu xử lý văn bản là phần chậm nhất, nâng SSD chưa chắc giúp nhiều.

### 25.2. Đọc hết vào RAM có rủi ro

**stream.read()** không đặt giới hạn có thể cấp phát một đối tượng lớn theo kích thước tệp. Với tệp hàng chục GB và RAM hữu hạn, thường nên xử lý theo **dòng hoặc chunk**.

## 26. Ví dụ: ghi tệp và độ bền dữ liệu

~~~python
with open("report.txt", "w", encoding="utf-8") as stream:
    stream.write("Bao cao da tao\n")
~~~

Đằng sau lời gọi ghi có thể có nhiều tầng:

~~~text
Ứng dụng
   -> Bộ đệm runtime
   -> Kernel/page cache
   -> Hàng đợi và driver
   -> Bộ điều khiển lưu trữ
   -> Flash/đĩa
~~~

**write trả thành công không tự bảo đảm dữ liệu đã tồn tại bền vững trên phương tiện**. OS và thiết bị có thể trì hoãn hoặc gom ghi để tăng hiệu năng.

### 26.1. flush và fsync khác nhau

- **flush():** thường đẩy dữ liệu từ bộ đệm của file object xuống tầng hệ điều hành.
- **os.fsync(fd):** yêu cầu hệ điều hành đồng bộ dữ liệu tệp và các metadata liên quan theo giao diện/nền tảng.
- **Backup:** giữ bản sao phục hồi trước các lỗi mà một lần đồng bộ tệp không xử lý.

Ví dụ Python minh họa:

~~~python
import os

def write_and_request_sync(path, text):
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(text)
        stream.flush()
        os.fsync(stream.fileno())
~~~

### 26.2. Giới hạn bảo đảm

Ngay cả fsync thành công cũng không phải lời hứa chống lại **mọi lỗi phần cứng, firmware, filesystem hoặc mất dữ liệu ở tầng ứng dụng**. Khi thay thế tệp bằng rename và yêu cầu bền vững khi mất điện, có thể cần đồng bộ metadata thư mục theo hệ điều hành.

### 26.3. Ghi database

Cơ sở dữ liệu thường dùng **transaction, nhật ký, checkpoint và đồng bộ lưu trữ**. Hợp đồng bền vững của COMMIT phụ thuộc DBMS và cấu hình; không thể coi một lời gọi ghi tệp bất kỳ là tương đương transaction.

## 27. Ví dụ: một yêu cầu mạng tới server

Một dịch vụ trả số bài học đã hoàn thành:

~~~text
Client
   -> Gói tin tới card mạng
   -> Kernel/network stack quản lý socket
   -> Web server nhận request
   -> CPU chạy xác thực và mã ứng dụng
   -> Database/cache cung cấp dữ liệu
   -> CPU tạo JSON response
   -> Kernel/card mạng gửi dữ liệu đi
~~~

Ở đây:

- **NIC** nhận/gửi dữ liệu mạng.
- **RAM** giữ các buffer, đối tượng request/response và cache.
- **CPU** thực thi ứng dụng và mã cần thiết của hệ thống.
- **SSD** có thể tham gia nếu database cần truy cập dữ liệu chưa nằm trong RAM hoặc thực hiện ghi log.
- **OS** quản lý socket, quyền và lịch chạy.

### 27.1. Không phải mọi request đều đọc đĩa

Một truy vấn có thể được phục vụ từ buffer cache của DB hoặc RAM. Đường đi thật phụ thuộc thiết kế dữ liệu và trạng thái cache.

### 27.2. Tổng thời gian có nhiều thành phần

Một cách phân tích gần đúng:

\[
T_{\text{request}}\approx
T_{\text{network}}+T_{\text{queue}}+T_{\text{app}}+
T_{\text{db}}+T_{\text{response}}.
\]

Các phần có thể chồng lấn trong hệ thống bất đồng bộ hoặc nhiều luồng, nên cần xem đây là **phân rã các chặng của đường đi tới hạn**, không phải phương trình luôn cộng đúng.

## 28. Latency, bandwidth, throughput và IOPS

| Đại lượng | Định nghĩa | Đơn vị ví dụ |
| --- | --- | --- |
| **Latency** | Thời gian từ bắt đầu một yêu cầu đến mốc hoàn tất đã xác định | ms |
| **Bandwidth** | Khả năng truyền một lượng dữ liệu mỗi đơn vị thời gian | MB/s, Gb/s |
| **Throughput** | Số lượng công việc hoàn thành mỗi đơn vị thời gian | requests/s |
| **IOPS** | Số thao tác I/O hoàn thành trong một giây | operations/s |
| **Utilization** | Tỷ lệ thời gian hoặc tài nguyên được sử dụng theo định nghĩa phép đo | % |

### 28.1. IOPS và lượng dữ liệu không giống nhau

Nếu ổ hoàn thành 50.000 lượt I/O/giây, mỗi lượt chuyển 4 KiB:

\[
50{,}000\times4=200{,}000\;\text{KiB/s}
\]

\[
=195.3125\;\text{MiB/s}.
\]

Nếu mỗi lần chuyển 1 MiB, throughput byte khác hẳn. IOPS cũng phụ thuộc đọc/ghi, tuần tự/ngẫu nhiên, độ sâu hàng đợi và thiết bị.

### 28.2. Latency thấp quan trọng với yêu cầu nhỏ

Một kết nối có băng thông lớn vẫn có thể mất nhiều thời gian round-trip. Một API gửi hàng trăm yêu cầu nối tiếp có thể chậm hơn API gom yêu cầu, ngay cả khi tổng byte giống nhau.

### 28.3. Đo benchmark có ngữ cảnh

Khi báo hiệu năng cần ghi:

- Kích thước dữ liệu và request.
- Số tác vụ đồng thời.
- Đọc hay ghi; ngẫu nhiên hay tuần tự.
- Cache nóng hay lạnh.
- Môi trường và cấu hình.
- Cách tính trung bình và phân phối độ trễ.

## 29. Đơn vị bit/byte, MB/MiB

Các đơn vị thường gặp:

| Đơn vị | Giá trị |
| --- | --- |
| 1 byte | 8 bit |
| 1 kB | 1.000 byte |
| 1 MB | 1.000.000 byte |
| 1 GB | 1.000.000.000 byte |
| 1 KiB | 1.024 byte |
| 1 MiB | 1.048.576 byte |
| 1 GiB | 1.073.741.824 byte |

Tiền tố **MB/GB** theo hệ thập phân, **MiB/GiB** theo hệ nhị phân. Giao diện của một số hệ thống có lịch sử sử dụng nhãn không thống nhất, nên cần kiểm tra quy ước cụ thể.

### 29.1. Ví dụ tốc độ mạng

100 Mb/s (megabit/s) tương đương tốc độ byte danh nghĩa:

\[
100{,}000{,}000/8=12{,}500{,}000\;\text{byte/s}
=12.5\;\text{MB/s}.
\]

Thời gian truyền thực còn có overhead giao thức, round-trip, giới hạn thiết bị và mạng.

### 29.2. Ví dụ dung lượng ổ

1 TB theo cách ghi thập phân là \(10^{12}\) byte, xấp xỉ **931.3 GiB**. Chênh lệch số hiển thị là do cách dùng đơn vị, ngoài ra còn có phân vùng, metadata và dung lượng hệ thống dành riêng.

## 30. CPU-bound, memory-bound và I/O-bound

### 30.1. CPU-bound

Chương trình dành phần lớn thời gian cho tính toán CPU, chẳng hạn xử lý số học nặng hoặc mã hóa/nén dữ liệu.

Hướng cải thiện có thể là thuật toán tốt hơn, thư viện tối ưu, vector hóa, song song hóa hoặc phần cứng phù hợp.

### 30.2. Memory-bound

Chương trình bị hạn chế bởi **độ trễ/băng thông của hệ thống bộ nhớ**. Một phép toán rất đơn giản trên lượng dữ liệu khổng lồ có thể phải chờ đọc/ghi nhiều byte hơn là chờ tính toán.

Cần quan tâm locality, bố cục dữ liệu, số lượt truy cập RAM và cache miss.

### 30.3. I/O-bound

Chương trình dành nhiều thời gian chờ thiết bị lưu trữ, mạng hoặc dịch vụ bên ngoài.

Có thể cải thiện bằng:

- Giảm round-trip.
- Batching hoặc streaming.
- Cache đúng chỗ.
- Truy vấn và chỉ mục database hiệu quả.
- Bất đồng bộ/concurrency có giới hạn.
- Thiết bị hoặc mạng phù hợp với workload.

### 30.4. Nút thắt có thể thay đổi

Khi một bước được tối ưu, bước khác có thể trở thành nút thắt mới. Vì vậy **không gán nhãn cố định CPU-bound cho mọi giai đoạn** mà cần đo lại sau thay đổi.

## 31. Song song hóa và định luật Amdahl

Giả sử phần không thể song song hóa chiếm tỷ lệ \(s\) tổng thời gian; phần còn lại được chia lý tưởng cho p bộ xử lý. Tăng tốc tối đa trong mô hình:

\[
S(p)=\frac{1}{s+(1-s)/p}.
\]

Với \(s=0.2\), \(p=4\):

\[
S(4)=\frac{1}{0.2+0.8/4}=2.5.
\]

Với số lõi tăng không giới hạn:

\[
\lim_{p\to\infty}S(p)=\frac{1}{s}=5.
\]

### 31.1. Vì sao thực tế thấp hơn?

Mô hình trên bỏ qua:

- Chi phí tạo và đồng bộ luồng.
- Tranh chấp cache và RAM.
- Chờ I/O.
- Khối lượng công việc không cân bằng.
- Chi phí quản lý hàng đợi, lock và truyền dữ liệu.

**Tăng lõi không tự sửa một bước tuần tự hoặc một dịch vụ mạng chậm.**

## 32. Buffering, hàng đợi và backpressure

~~~text
Producer tạo tác vụ
        |
        v
     Queue/buffer
        |
        v
 Consumer / thiết bị
        |
        v
      Hoàn tất
~~~

**Buffering** gom hoặc tạm giữ dữ liệu để phù hợp tốc độ giữa các thành phần. Nó có thể giảm số thao tác nhỏ nhưng cũng tiêu tốn RAM.

**Backpressure** là cách làm producer giảm tốc/tạm dừng khi consumer không theo kịp.

### 32.1. Khi tốc độ đến cao hơn tốc độ xử lý

Nếu producer đưa vào trung bình 130 task/s còn worker chỉ xử lý ổn định 100 task/s, hàng đợi có xu hướng tăng, trừ khi hệ thống có giới hạn, từ chối, lưu tạm hoặc thêm năng lực xử lý.

### 32.2. Little's Law

Trong trạng thái ổn định với giả định thích hợp:

\[
L=\lambda W,
\]

trong đó L là số tác vụ trung bình trong hệ thống, \(\lambda\) là throughput trung bình, W là thời gian một tác vụ nằm trong hệ thống.

Ví dụ throughput 100 request/s và thời gian trung bình 0.2 s tương ứng khoảng **20 request** trong hệ thống trung bình.

Đây là quan hệ trung bình, không có nghĩa mọi request mất đúng 0.2 giây.

## 33. Python: đọc tệp theo khối thay vì nạp hết RAM

Một ví dụ thực tế là tính **SHA-256** của tệp lớn:

~~~python
import hashlib
from pathlib import Path

def sha256_file(path: str | Path, chunk_bytes: int = 1024 * 1024) -> str:
    if type(chunk_bytes) is not int or chunk_bytes <= 0:
        raise ValueError("chunk_bytes phai la so nguyen duong")

    digest = hashlib.sha256()

    with open(path, "rb") as stream:
        while True:
            chunk = stream.read(chunk_bytes)
            if not chunk:
                break
            digest.update(chunk)

    return digest.hexdigest()
~~~

Cú pháp type **str | Path** cần phiên bản Python hỗ trợ union syntax (ví dụ Python 3.10+).

### 33.1. Phân tích đường đi

1. Runtime mở file và thiết lập file object.
2. Mỗi lần read yêu cầu một chunk.
3. OS có thể lấy từ page cache hoặc đọc thiết bị.
4. Dữ liệu tới một đối tượng bytes trong tiến trình.
5. CPU/thư viện tính toán cập nhật digest.
6. with đóng file khi hoàn tất hoặc có ngoại lệ.

### 33.2. Chi phí

Với tệp N byte và chunk tối đa C byte:

- Không phải giữ toàn bộ N byte trong một đối tượng Python.
- Bộ nhớ trực tiếp cho chunk có bậc O(C), ngoài trạng thái băm và những bộ đệm khác.
- Tổng dữ liệu cần đọc và xử lý là N byte, nên mô hình chi phí mỗi byte chặn trên cho thời gian O(N).

Không thể kết luận toàn bộ OS chỉ dùng O(C) RAM vì **page cache có thể giữ nhiều trang hơn**.

### 33.3. File thay đổi trong lúc đọc

Nếu một tiến trình khác sửa file khi đang đọc, hash phản ánh những byte thực sự nhận được chứ không tự bảo đảm đây là snapshot nguyên tử của một phiên bản cố định.

## 34. Đo thời gian: elapsed khác CPU time

~~~python
from time import perf_counter

start = perf_counter()
result = sum(range(1_000_000))
elapsed = perf_counter() - start

print("Ket qua:", result)
print("Thoi gian (giay):", elapsed)
~~~

**perf_counter** giúp đo khoảng thời gian trôi qua với độ phân giải thích hợp.

### 34.1. Đo nhiều lần

Kết quả một lần có thể bị tác động bởi scheduler, cache, tác vụ nền, CPU turbo và nhiệt độ. Khi so sánh hai cách, cần dùng cùng dữ liệu, cùng điều kiện và thực hiện nhiều lần theo phương pháp có kiểm soát.

### 34.2. Wall time và CPU time

- **Elapsed/wall-clock time:** thời gian thực trôi qua.
- **CPU time:** thời gian sử dụng CPU được công cụ đo tính cho tiến trình/luồng theo cách định nghĩa của nó.

Chờ mạng trong hai giây có thể làm wall time tăng hai giây trong khi CPU time tăng ít hơn nhiều.

### 34.3. Đừng suy hiệu năng SSD từ benchmark tính tổng số

Ví dụ Python ở trên không được thiết kế để đo tốc độ SSD hay I/O. Cần chọn benchmark phản ánh **workload mục tiêu**.

## 35. Chẩn đoán tài nguyên bằng nhiều chỉ số

| Triệu chứng | Chỉ số nên xem |
| --- | --- |
| CPU bận liên tục | Theo lõi, user/kernel time, khối lượng công việc |
| Máy giật khi chuyển ứng dụng | RAM khả dụng, swap, page faults, áp lực bộ nhớ |
| Đọc tệp chậm | Cache, latency thiết bị, queue depth, kích thước request |
| API chậm | Network RTT, thời gian xếp hàng, DB latency, app processing |
| Nhiều thread nhưng không nhanh | Amdahl, lock contention, cache/memory bandwidth |
| Ổ nhanh ban đầu nhưng giảm | Nhiệt, cache thiết bị, đặc điểm ghi duy trì |
| Database chậm | Query plan, index, round-trips, transaction, I/O |

### 35.1. Chỉ số cần diễn giải đúng

RAM đang dùng cao có thể do **page cache có thể thu hồi**. CPU utilization 100% có thể là dấu hiệu CPU đang xử lý tốt công việc, không tự là lỗi. Ngược lại, CPU thấp nhưng latency cao có thể do chờ mạng/đĩa.

### 35.2. Đo chặng chậm nhất

Nếu một request gồm 180 ms truy vấn DB và 2 ms xử lý Python, tối ưu Python từ 2 ms xuống 1 ms chỉ giảm tổng một phần nhỏ. Cần ưu tiên **đường đi tới hạn** và nguyên nhân chậm đã được đo.

## 36. Lưu trữ bền vững, mất điện và sao lưu

**Persistent storage** giúp giữ dữ liệu qua tắt máy bình thường, nhưng **không phải bảo đảm dữ liệu không bao giờ mất**.

Các rủi ro:

- Lỗi ổ đĩa, bộ điều khiển hoặc nguồn điện.
- Xóa nhầm, lỗi logic hoặc phần mềm độc hại.
- Ghi chưa được đồng bộ.
- Hỏng đồng thời nhiều thiết bị.
- Thiên tai hoặc sai sót vận hành.

### 36.1. RAM không phải backup

Tăng RAM không tạo bản sao dữ liệu tồn tại qua mất điện.

### 36.2. RAID không thay thế backup

RAID có thể giúp tăng tính sẵn sàng hoặc khả năng chịu lỗi phần cứng tùy cấu hình; nó không tự cứu dữ liệu khỏi xóa nhầm, lỗi logic hoặc mã độc.

### 36.3. Thiết kế cho dữ liệu quan trọng

Cần xét:

- Transaction và đồng bộ phù hợp.
- Sao lưu và **kiểm tra khôi phục**.
- Phân quyền, nhật ký và giám sát.
- Mục tiêu RPO/RTO nếu nghiệp vụ yêu cầu.

## 37. Bảo vệ bộ nhớ và thiết bị

Hệ điều hành phối hợp phần cứng để kiểm soát tài nguyên:

- **Chế độ đặc quyền:** phân biệt thực thi kernel và ứng dụng.
- **Quyền trang nhớ:** giới hạn đọc/ghi/thực thi.
- **Không gian địa chỉ tiến trình:** cách ly bộ nhớ giữa các ứng dụng.
- **Driver và IOMMU (nếu có):** hỗ trợ quản lý truy cập bộ nhớ từ thiết bị DMA.
- **Quyền filesystem:** kiểm soát người dùng/tiến trình được đọc hoặc ghi tệp.

Những cơ chế này không tự sửa lỗi phân quyền trong nghiệp vụ, lỗi SQL injection, race condition hoặc truy cập dữ liệu không đúng chính sách. **Phần mềm vẫn phải kiểm tra quyền tại những điểm quyết định và điểm ghi có thẩm quyền**.

## 38. Ca nghiên cứu: dịch vụ chấm bài bị chậm

Một dịch vụ chấm bài:

~~~mermaid
flowchart LR
    A["Nhận bài qua mạng"] --> B["Truy vấn metadata DB"]
    B --> C["Đọc bài từ storage"]
    C --> D["CPU chạy bộ chấm"]
    D --> E["Ghi kết quả DB"]
    E --> F["Thông báo"]
~~~

| Giai đoạn | Tài nguyên nổi bật có thể có | Cần kiểm tra |
| --- | --- | --- |
| Nhận bài | NIC, queue server | Thời gian nhận và chờ worker |
| Metadata | DB, RAM/cache | Query plan, số round-trip |
| Đọc bài | SSD, object storage, cache | I/O ngẫu nhiên, kích thước |
| Chạy bộ chấm | CPU, RAM, sandbox | CPU time, memory limits |
| Ghi kết quả | DB, log, SSD | Transaction/commit latency |
| Thông báo | Broker, mạng | Retry, timeout, idempotency |

### 38.1. Phương án tối ưu phải theo nút thắt

- Bộ chấm dùng CPU gần tối đa, có nhiều job độc lập → xem song song hóa/nâng CPU.
- Swap mạnh → tăng RAM hoặc giảm footprint.
- Đọc nhiều tệp nhỏ → cải thiện cách gom I/O, cache hoặc SSD.
- Query DB chậm → index, query plan, batch hoặc cấu trúc dữ liệu.
- Mạng chiếm thời gian → giảm round-trip hoặc thay đổi kiến trúc.

**Không có linh kiện nào giải quyết mọi chặng của hệ thống.**

## 39. Các hiểu nhầm thường gặp

| Hiểu nhầm | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| CPU lưu mọi dữ liệu | Cần RAM và lưu trữ cho tập dữ liệu lớn | CPU dùng register/cache và hệ thống nhớ |
| RAM là ổ đĩa nhanh | Khả năng lưu qua mất điện khác nhau | RAM volatile, SSD/HDD persistent |
| GHz cao luôn chạy nhanh | IPC, cache, workload, thuật toán khác | Đo kết quả thực |
| Nhiều lõi tăng tốc đúng số lõi | Phần tuần tự và overhead | Amdahl và đo song song |
| Cache CPU là page cache | Tầng quản lý khác nhau | Hardware cache và OS file cache |
| Page fault luôn đọc SSD | Có demand-zero, COW, protection | Xác định loại fault |
| RAM dùng nhiều là thiếu RAM | Có bộ đệm có thể thu hồi | Xem memory pressure |
| SSD nhanh làm API nhanh | Có thể chờ mạng/DB/CPU | Đo từng chặng |
| M.2 luôn là NVMe | Dạng/khe cắm khác giao thức | Kiểm tra đặc tả |
| write hoàn tất nghĩa an toàn tuyệt đối | Còn nhiều tầng đệm và rủi ro | Đồng bộ và backup theo hợp đồng |
| Bandwidth cao là latency thấp | Hai đại lượng khác | Đo cả hai |
| Đọc tệp luôn đọc ổ vật lý | Có page cache | Phân biệt cache nóng/lạnh |
| DMA nghĩa CPU không làm gì | CPU/OS quản lý yêu cầu | DMA giảm sao chép từng byte |
| Một I/O luôn một interrupt | Có polling và gộp ngắt | Phụ thuộc driver |
| Thread local luôn an toàn | Có thể tham chiếu dữ liệu chung | Cần đồng bộ |
| Nâng RAM nghĩa có backup | RAM mất dữ liệu khi tắt nguồn | Sao lưu bền vững |

## 40. Bài tập vận dụng

### Bài 1 — Vai trò bộ phận

Một chương trình đọc tệp điểm trên SSD, tính tổng rồi hiển thị. CPU, RAM, SSD và màn hình làm gì?

### Bài 2 — Lệnh máy

Mô tả fetch–decode–execute và giải thích vì sao một dòng Python không bằng một lệnh CPU.

### Bài 3 — Xung nhịp và IPC

Một khối xử lý 1,2 tỷ lệnh, IPC trung bình 1,5 và xung 2 GHz. Tính thời gian lý tưởng và nêu hai lý do thời gian thật khác.

### Bài 4 — ISA

Vì sao chương trình mã máy x86-64 không chạy trực tiếp trên CPU chỉ hỗ trợ AArch64? Nêu hai cách tiếp cận.

### Bài 5 — Cache locality

So sánh duyệt theo hàng và theo cột với mảng row-major. Có cùng Big-O không?

### Bài 6 — Áp lực RAM

Một laptop nhiều ứng dụng, swap liên tục. Khi nào tăng RAM có ích hơn thay CPU?

### Bài 7 — Page fault

Nêu ba tình huống page fault không nhất thiết đọc SSD/HDD.

### Bài 8 — Hai lần đọc file

Vì sao lần đọc thứ hai có thể nhanh hơn lần đầu mà không có thay đổi phần cứng?

### Bài 9 — SSD và HDD

Thiết bị nào thường phù hợp hơn cho nhiều truy cập ngẫu nhiên nhỏ, và thiết bị nào có thể phù hợp lưu archive rất lớn ít truy cập?

### Bài 10 — Đường đi I/O

Mô tả đường đi từ tệp lưu trữ qua RAM/CPU tới kết quả gửi trên mạng.

### Bài 11 — DMA

DMA làm gì? Vì sao CPU và OS vẫn cần tham gia?

### Bài 12 — Đơn vị tốc độ

80 Mb/s bằng bao nhiêu MB/s theo giới hạn số học? Tải 100 MB cần tối thiểu bao nhiêu giây trong mô hình đó?

### Bài 13 — IOPS

25.000 IOPS, mỗi request chuyển 8 KiB. Tính KiB/s và MiB/s.

### Bài 14 — Amdahl

Phần tuần tự s=0.25, có 4 lõi lý tưởng. Tính speedup và giới hạn khi có vô hạn lõi.

### Bài 15 — Ghi file

Phân biệt write, flush, fsync và backup. Tại sao một lần write không đủ bảo đảm bền vững tuyệt đối?

### Bài 16 — Streaming

Một tệp 15 GB cần tính SHA-256 nhưng RAM ứng dụng hạn chế. Vì sao đọc theo chunk giúp ích và RAM nào khác vẫn có thể được dùng?

### Bài 17 — CPU-bound hay I/O-bound

Một request dùng 5 ms CPU và chờ 200 ms dịch vụ mạng. Giai đoạn nào nổi bật và hai hướng cải thiện?

### Bài 18 — Hàng đợi

Worker xử lý 100 task/s, producer đưa 130 task/s liên tục. Hàng đợi diễn biến thế nào, nên làm gì?

### Bài 19 — Little's Law

Một hệ thống ổn định xử lý 250 request/s, thời gian trung bình trong hệ thống 0.12 s. Tính số request trung bình đang tồn tại.

### Bài 20 — Tính nhất quán

DB commit xong nhưng gửi email thất bại. Nâng CPU/SSD có đảm bảo sửa lỗi này không? Cần thiết kế gì?

## 41. Gợi ý lời giải

**Bài 1.** SSD chứa tệp; OS/driver đưa dữ liệu tới vùng nhớ phù hợp; RAM giữ dữ liệu đang xử lý; CPU thực hiện phép cộng; màn hình nhận dữ liệu hiển thị qua hệ thống đồ họa/driver.

**Bài 2.** Fetch lấy lệnh, decode giải mã, execute thực thi. Một dòng Python đi qua runtime và có thể cần nhiều lệnh máy/call thư viện.

**Bài 3.** \(T=1.2\times10^9/(1.5\times2\times10^9)=0.4\) giây. Cache miss, xung nhịp thay đổi, scheduler và IPC thực khác giả định.

**Bài 4.** Hai ISA có cách giải mã lệnh khác nhau. Có thể biên dịch lại cho AArch64 hoặc dùng môi trường giả lập/dịch nhị phân phù hợp.

**Bài 5.** Với row-major liên tục, duyệt theo hàng thường có cục bộ không gian tốt hơn. Cả hai duyệt R×C phần tử nên có cùng Θ(RC) số lượt.

**Bài 6.** Khi thiếu RAM khiến swap/đọc lại trang liên tục, tăng RAM hoặc giảm tập dữ liệu đang hoạt động có thể hiệu quả. Nếu CPU-bound thì nâng CPU phù hợp hơn; phải đo.

**Bài 7.** Demand-zero, copy-on-write và protection fault không nhất thiết đọc ổ. TLB miss cũng không đồng nghĩa phải đọc SSD.

**Bài 8.** OS có thể phục vụ lần hai từ page cache trong RAM. Cần thử có kiểm soát vì tác vụ nền và trạng thái hệ thống cũng ảnh hưởng.

**Bài 9.** SSD thường có lợi với nhiều I/O ngẫu nhiên nhỏ; HDD có thể có lợi về chi phí/dung lượng với archive lớn. Cần cân nhắc độ bền, phục hồi và workload.

**Bài 10.** Ứng dụng gọi đọc, OS/cache/driver cung cấp dữ liệu vào RAM, CPU xử lý/giải mã, rồi stack mạng và NIC chuyển phản hồi ra ngoài. Không nhất thiết CPU chép mọi byte qua mỗi thành phần.

**Bài 11.** DMA chuyển dữ liệu giữa thiết bị và RAM mà không cần lệnh CPU sao chép từng byte. CPU/OS vẫn thiết lập buffer, quyền, yêu cầu và xử lý hoàn tất.

**Bài 12.** 80 Mb/s = **10 MB/s**; 100 MB / 10 MB/s = **10 giây** lý tưởng, chưa trừ overhead.

**Bài 13.** 25.000×8=**200.000 KiB/s**, tương đương **195.3125 MiB/s**.

**Bài 14.** \(S(4)=1/(0.25+0.75/4)=1/0.4375\approx2.286\). Giới hạn là \(1/0.25=4\) lần.

**Bài 15.** write gửi dữ liệu tới cơ chế ghi; flush đẩy bộ đệm file object; fsync yêu cầu đồng bộ tệp theo OS; backup bảo vệ trước các loại mất dữ liệu khác. Các tầng cache và lỗi phần cứng khiến write không phải bảo đảm bền vững tuyệt đối.

**Bài 16.** Đọc chunk tránh cấp phát một đối tượng bytes 15 GB; RAM ứng dụng trực tiếp theo chunk O(C), nhưng runtime buffer và OS page cache còn dùng bộ nhớ.

**Bài 17.** Thời gian chờ mạng vượt trội. Có thể giảm round-trip/batching hoặc tối ưu dịch vụ đích và cách thực thi bất đồng bộ có giới hạn; tăng GHz chỉ ảnh hưởng phần CPU nhỏ.

**Bài 18.** Tốc độ đến cao hơn tốc độ xử lý nên queue tăng, cùng độ trễ và lượng RAM nếu không giới hạn. Cần thêm năng lực, backpressure, giới hạn hoặc chính sách điều phối.

**Bài 19.** \(L=\lambda W=250\times0.12=30\) request trung bình.

**Bài 20.** Không. Đây là tính nhất quán giữa tác dụng phụ; cần transaction, retry/idempotency và có thể dùng transactional outbox với worker gửi thông báo.

## 42. Checklist tự đánh giá

### Phần cứng

- [ ] Phân biệt CPU, thanh ghi, cache, RAM và ổ lưu trữ?
- [ ] Hiểu fetch–decode–execute và ISA?
- [ ] Không đồng nhất GHz với tốc độ ứng dụng?
- [ ] Phân biệt core, logical processor và software thread?
- [ ] Hiểu nguyên lý phân cấp bộ nhớ và locality?

### Bộ nhớ và lưu trữ

- [ ] Phân biệt địa chỉ ảo/vật lý, TLB/page fault?
- [ ] Phân biệt RAM volatile với SSD/HDD?
- [ ] Biết page cache khác cache CPU?
- [ ] Biết vì sao thiếu RAM có thể gây thrashing?
- [ ] Không đồng nhất write thành công với dữ liệu an toàn tuyệt đối?

### I/O và hiệu năng

- [ ] Mô tả được luồng đọc/ghi file và truyền mạng?
- [ ] Hiểu driver, interrupt, DMA và bus?
- [ ] Phân biệt latency, bandwidth, throughput và IOPS?
- [ ] Sử dụng đúng bit/byte, MB/MiB?
- [ ] Nhận diện CPU-bound, memory-bound và I/O-bound?
- [ ] Đo hiệu năng theo workload, cache và concurrency?
- [ ] Có giới hạn buffer, bộ nhớ và độ dài hàng đợi?

### Hệ thống thực tế

- [ ] Phân biệt tối ưu phần cứng với sửa lỗi nghiệp vụ?
- [ ] Biết transaction và backup xử lý vấn đề khác nhau?
- [ ] Hiểu quyền truy cập tiến trình và thiết bị?
- [ ] Có thể đề xuất phép đo xác nhận nút thắt trước khi nâng cấp?

## 43. Tổng kết

**CPU** thực thi lệnh và tính toán; **thanh ghi cùng cache** giữ dữ liệu/lệnh gần nơi thực thi; **RAM** lưu dữ liệu làm việc; **SSD/HDD** giữ tệp qua nhiều lần chạy; **driver, bộ điều khiển, thiết bị I/O và hệ điều hành** phối hợp trao đổi dữ liệu.

Hoạt động thật của máy tính không đơn giản là một đường **CPU → RAM → đĩa**. Có nhiều tầng cache, địa chỉ ảo, page cache, DMA, interrupt, buffer và hàng đợi. Vì thế khi một chương trình chậm, cần tách **chi phí tính toán CPU**, **truy cập bộ nhớ**, **I/O tới ổ đĩa** và **thời gian chờ mạng hoặc dịch vụ**.

Thuật toán, cấu trúc dữ liệu, sự song song, tính cục bộ và hợp đồng của hệ thống tệp ảnh hưởng mạnh tới kết quả. **Ổ SSD nhanh không tự sửa truy vấn SQL kém; nhiều lõi không xóa phần tuần tự; tăng RAM không tạo sao lưu.**

Câu hỏi cốt lõi là: **“Lệnh được thực thi ở đâu, dữ liệu đang nằm ở tầng nhớ nào, bước nào đang chờ I/O và tài nguyên nào thực sự giới hạn kết quả?”** Trả lời có bằng chứng giúp chọn giải pháp đúng cho chương trình và hệ thống thực tế.

