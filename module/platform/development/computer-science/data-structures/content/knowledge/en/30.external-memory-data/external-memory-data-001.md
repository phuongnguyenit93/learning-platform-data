# Dữ liệu ngoài bộ nhớ

## Phân cấp thanh ghi, bộ nhớ đệm, RAM và thiết bị lưu trữ

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES (Cấu trúc dữ liệu)**, ta học cách tổ chức dữ liệu bằng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Mỗi cấu trúc có bất biến, thao tác và độ phức tạp riêng. Khi kích thước dữ liệu tăng, chi phí thực tế còn phụ thuộc vào nơi dữ liệu nằm: trong thanh ghi của CPU, bộ nhớ đệm, RAM hay thiết bị lưu trữ.

Một phép truy cập phần tử trong mảng có thể rất nhanh nếu phần tử đang nằm trong cache của CPU, chậm hơn nếu phải lấy từ RAM, và chậm hơn nhiều nếu hệ điều hành phải đọc dữ liệu từ SSD hoặc HDD. Vì vậy, hai thuật toán có cùng độ phức tạp tiệm cận vẫn có thể có thời gian chạy rất khác nhau. Hiểu phân cấp bộ nhớ giúp ta chọn cấu trúc dữ liệu, tổ chức truy cập và phân tích chi phí phù hợp với quy mô thực tế.

## 1. Vì sao máy tính cần phân cấp bộ nhớ?

Không có một loại bộ nhớ nào đồng thời có dung lượng rất lớn, tốc độ rất cao và giá thành thấp. Bộ nhớ càng gần CPU thường càng nhanh, nhưng dung lượng nhỏ và chi phí trên mỗi bit cao. Bộ nhớ dung lượng lớn như SSD hoặc HDD rẻ hơn trên mỗi bit, nhưng có độ trễ truy cập cao hơn nhiều.

Máy tính kết hợp nhiều tầng để phần dữ liệu CPU cần thường xuyên có cơ hội nằm ở tầng nhanh hơn. Hệ thống dựa vào hai dạng **tính cục bộ** (locality):

- **Cục bộ theo thời gian (temporal locality):** nếu vừa truy cập một dữ liệu, có khả năng chương trình sẽ truy cập lại dữ liệu đó trong thời gian gần. Ví dụ: biến đếm trong vòng lặp, nút gốc của cây hoặc một bảng tra cứu được dùng lặp lại.
- **Cục bộ theo không gian (spatial locality):** nếu vừa truy cập một địa chỉ, có khả năng chương trình sẽ truy cập các địa chỉ lân cận. Ví dụ: duyệt các phần tử liên tiếp trong mảng hoặc đọc tuần tự một tệp.

Phần cứng và hệ điều hành tận dụng các đặc tính này để đưa dữ liệu theo khối vào tầng nhanh hơn. Chương trình có thể chạy nhanh hơn nhiều nếu truy cập dữ liệu có trật tự và tái sử dụng dữ liệu đã được nạp.

```mermaid
flowchart TD
    A[Thanh ghi CPU] --> B[Cache L1]
    B --> C[Cache L2]
    C --> D[Cache L3 / LLC]
    D --> E[RAM - DRAM]
    E --> F[SSD / HDD]
    A --- G[Ít dung lượng, rất nhanh]
    F --- H[Nhiều dung lượng, độ trễ cao]
```

Sơ đồ là mô hình khái quát. Một số CPU không có L3, có nhiều cụm cache hoặc tổ chức cache khác nhau. RAM cũng được hệ điều hành dùng làm bộ đệm tệp (page cache), nhưng page cache là cách sử dụng RAM chứ không phải một loại chip bộ nhớ riêng.

## 2. Các tầng trong phân cấp bộ nhớ

| Tầng | Vai trò và đặc điểm | Đơn vị truy cập thường gặp |
|---|---|---|
| Thanh ghi CPU | Nằm trong lõi xử lý, chứa toán hạng và kết quả mà lệnh CPU đang thao tác; dung lượng rất nhỏ và tốc độ rất cao | Một hoặc vài thanh ghi theo lệnh máy |
| Cache L1 | Cache nhỏ, rất nhanh, thường tách cache lệnh và cache dữ liệu | Cache line, thường 64 byte trên nhiều CPU hiện đại |
| Cache L2 | Lớn hơn L1 và chậm hơn; thường riêng cho từng lõi hoặc cụm lõi | Cache line |
| Cache L3 / LLC | Tầng cache cuối, thường lớn hơn và có thể được nhiều lõi chia sẻ | Cache line |
| RAM (DRAM) | Bộ nhớ làm việc chính của chương trình; dung lượng lớn hơn cache và có độ trễ cao hơn | Địa chỉ byte, nhưng phần cứng truyền dữ liệu theo burst và hàng bộ nhớ |
| SSD | Lưu trữ không mất dữ liệu khi tắt nguồn; truy cập theo khối, không có bộ phận cơ khí chuyển động | Trang flash và khối xóa ở bên trong; hệ điều hành thường đọc/ghi theo khối hoặc vùng dữ liệu |
| HDD | Lưu trữ từ tính, dung lượng lớn; truy cập ngẫu nhiên chịu chi phí định vị cơ học | Sector và vùng liên tiếp trên đĩa |

Các con số về độ trễ thay đổi theo CPU, bộ nhớ, thiết bị, tải hệ thống và kiểu truy cập. Bảng sau chỉ mô tả bậc độ lớn thường gặp để hình dung khoảng cách giữa các tầng, không phải cam kết hiệu năng cho một máy cụ thể.

| Tầng | Độ trễ tham khảo, rất gần đúng |
|---|---:|
| L1 cache | Vài chu kỳ CPU, thường khoảng 1 ns |
| L2 cache | Vài đến hơn chục chu kỳ, thường vài ns |
| L3 / LLC | Hàng chục chu kỳ, thường khoảng 10–40 ns |
| Truy cập DRAM | Thường khoảng 50–120 ns |
| SSD | Thường từ vài đến hàng chục hoặc hơn 100 µs tùy loại và tải |
| HDD | Thường vài ms đến hơn 10 ms cho truy cập ngẫu nhiên |

Độ trễ là thời gian chờ một yêu cầu cụ thể; **băng thông** là lượng dữ liệu truyền được trong một đơn vị thời gian. Một thiết bị có thể có độ trễ cao nhưng băng thông tuần tự tốt khi truyền các khối lớn. Phân tích hiệu năng cần xem cả hai đại lượng.

## 3. Thanh ghi CPU

Thanh ghi là vùng lưu trữ nhỏ nằm ngay trong bộ xử lý. Lệnh máy thường đọc toán hạng từ thanh ghi, thực hiện phép toán rồi ghi kết quả trở lại thanh ghi. CPU có các nhóm thanh ghi như thanh ghi đa dụng, thanh ghi chỉ số, bộ đếm chương trình, thanh ghi trạng thái và thanh ghi vector dùng cho các phép toán trên nhiều giá trị cùng lúc.

Trình biên dịch cố gắng giữ các biến được dùng thường xuyên trong thanh ghi. Nếu một hàm cần nhiều biến sống cùng lúc hơn số thanh ghi có thể cấp phát, một số giá trị phải được đưa ra bộ nhớ trong quá trình gọi là **register spilling**. Vì vậy, cách viết chương trình ảnh hưởng đến khả năng tối ưu, nhưng không nên giả định mỗi biến trong mã nguồn tương ứng với một thanh ghi cố định.

Thanh ghi cũng không đồng nghĩa với stack của chương trình. Stack là một vùng bộ nhớ được dùng cho lời gọi hàm, biến cục bộ và dữ liệu tạm; một số giá trị trên stack có thể được tối ưu vào thanh ghi, còn nhiều giá trị khác vẫn nằm trong RAM hoặc cache.

## 4. Bộ nhớ đệm của CPU

### 4.1. Cache line, cache hit và cache miss

CPU thường không nạp một byte riêng lẻ từ RAM vào cache. Phần cứng chuyển một **cache line** chứa một vùng địa chỉ liên tiếp. Kích thước 64 byte phổ biến trên nhiều kiến trúc hiện đại, nhưng chương trình nên dựa vào đặc tính nền tảng thay vì coi đây là quy tắc phổ quát.

- **Cache hit:** dữ liệu cần dùng đã có trong tầng cache đang được kiểm tra, nên CPU lấy được dữ liệu mà không phải chờ tầng thấp hơn.
- **Cache miss:** dữ liệu chưa có ở tầng đó; hệ thống phải tìm ở tầng thấp hơn và có thể phải nạp cả cache line.
- **Miss penalty:** thời gian bổ sung do phải lấy dữ liệu từ tầng thấp hơn.

Một lần miss ở L1 chưa chắc phải đi đến RAM: dữ liệu có thể có trong L2 hoặc L3. Chỉ khi không tìm thấy ở các tầng cache thích hợp, yêu cầu mới phải đến DRAM. Tương tự, một cache miss không đồng nghĩa với một lần đọc SSD; thiết bị lưu trữ chỉ tham gia khi dữ liệu chưa có trong bộ nhớ chính và hệ điều hành cần nạp dữ liệu vào RAM.

### 4.2. Tổ chức và chính sách cache

Cache được chia thành các tập (set), mỗi tập có một số dòng (way). Một địa chỉ bộ nhớ ánh xạ đến một tập nhất định; nếu nhiều địa chỉ cạnh tranh cùng tập, cache phải chọn dòng để thay thế. Cache có thể dùng ánh xạ trực tiếp, liên kết tập hợp hoặc liên kết đầy đủ. Các CPU hiện đại thường sử dụng tổ chức liên kết tập hợp ở nhiều tầng.

Khi cần chỗ cho dòng mới, cache áp dụng chính sách thay thế. LRU (least recently used) là ý tưởng phổ biến, nhưng phần cứng thường dùng các biến thể hoặc xấp xỉ để giảm chi phí. Chương trình không nên dựa vào một chính sách thay thế cụ thể nếu kiến trúc không bảo đảm điều đó.

Cache cũng phải xử lý ghi dữ liệu. Với **write-through**, dữ liệu ghi được chuyển tiếp xuống tầng dưới theo chính sách của hệ thống. Với **write-back**, cache có thể giữ dòng đã sửa và chỉ ghi xuống tầng dưới khi dòng bị thay thế hoặc cần đồng bộ. Cơ chế write-back giảm lưu lượng ghi nhưng đòi hỏi theo dõi dòng bẩn (dirty line).

Trong hệ thống đa lõi, nhiều lõi có thể giữ bản sao cùng một dòng cache. Cơ chế **cache coherence** phối hợp các bản sao để các lõi quan sát được thứ tự ghi phù hợp với mô hình nhất quán của kiến trúc. Lập trình đồng thời vẫn cần đồng bộ đúng; cache coherence không thay thế mutex, atomic hay các quy tắc bộ nhớ của ngôn ngữ.

### 4.3. Ví dụ về tính cục bộ

Mảng thường có tính cục bộ không gian tốt vì các phần tử liên tiếp nằm gần nhau. Khi CPU nạp một cache line, nhiều phần tử kế tiếp có thể đã sẵn sàng cho vòng lặp.

```cpp
#include <cstdint>
#include <vector>

std::uint64_t sum(const std::vector<std::uint64_t>& values) {
    std::uint64_t total = 0;
    for (std::uint64_t value : values) {
        total += value;
    }
    return total;
}
```

Vòng lặp đọc các phần tử theo thứ tự liên tiếp. Ngược lại, danh sách liên kết thường lưu mỗi nút ở một vị trí riêng; muốn đến nút kế tiếp phải đọc con trỏ trong nút hiện tại. Các lần truy cập này có thể nằm ở những cache line khác nhau, khiến CPU phải chờ nhiều cache miss và khó dự đoán trước địa chỉ tiếp theo.

Điều đó không làm cho danh sách liên kết luôn kém hơn mảng. Danh sách có thể phù hợp khi cần chèn hoặc xóa nút đã có con trỏ tới nó và không cần truy cập theo chỉ số. Tuy nhiên, khi duyệt toàn bộ dữ liệu lớn, chi phí cấp phát nút, con trỏ và cache miss có thể lấn át lợi thế thao tác O(1) tại vị trí đã biết.

## 5. RAM: bộ nhớ chính

RAM (Random Access Memory) là vùng làm việc chính của chương trình. RAM phổ biến trong máy tính hiện nay dùng DRAM, lưu bit bằng trạng thái điện tích cần được làm tươi định kỳ. RAM có tính khả biến: khi mất nguồn, nội dung thông thường không được giữ lại.

CPU và bộ điều khiển bộ nhớ truy cập DRAM qua các kênh, rank và bank. DRAM tổ chức dữ liệu thành hàng và cột; nếu các lần truy cập khai thác tốt hàng đang mở, hệ thống có thể giảm một phần chi phí truy cập. Truy cập rải rác giữa nhiều vùng có thể làm tăng độ trễ. Do đó, cùng một lượng dữ liệu, cách bố trí và thứ tự truy cập vẫn ảnh hưởng đến hiệu năng.

RAM có băng thông lớn hơn nhiều so với thiết bị lưu trữ, nhưng độ trễ vẫn cao hơn cache CPU. Dung lượng RAM giới hạn lượng dữ liệu có thể được giữ thường trực trong bộ nhớ chính. Nếu tập dữ liệu đang hoạt động lớn hơn RAM khả dụng, hệ điều hành có thể phải di chuyển các trang bộ nhớ giữa RAM và thiết bị lưu trữ; khi đó độ trễ có thể tăng đột biến.

Ở máy nhiều socket hoặc hệ thống NUMA, thời gian truy cập RAM có thể phụ thuộc vào nút chứa bộ nhớ. Một lõi truy cập RAM gắn với socket khác có thể tốn thời gian hơn truy cập bộ nhớ cục bộ. Chương trình hiệu năng cao cần xem xét vị trí luồng và vị trí cấp phát bộ nhớ, nhưng ứng dụng thông thường có thể để hệ điều hành và runtime quản lý.

## 6. SSD, HDD và lưu trữ bền vững

### 6.1. SSD

SSD thường dùng bộ nhớ flash NAND. Dữ liệu được đọc và ghi theo trang, nhưng việc xóa diễn ra theo khối gồm nhiều trang. Bộ điều khiển SSD và lớp dịch địa chỉ flash (FTL) ánh xạ địa chỉ logic mà hệ điều hành nhìn thấy sang vị trí vật lý. Thiết bị còn quản lý cân bằng hao mòn, thu gom rác và sửa lỗi.

Vì trang flash không thể ghi đè tùy ý như một ô RAM, cập nhật nhỏ có thể kéo theo việc ghi dữ liệu mới và thu gom các khối cũ. Điều này tạo ra **write amplification**: lượng dữ liệu thực tế ghi vào flash có thể lớn hơn lượng ứng dụng yêu cầu. SSD có độ trễ truy cập ngẫu nhiên thấp hơn HDD rất nhiều, nhưng RAM vẫn nhanh hơn đáng kể.

### 6.2. HDD

HDD lưu dữ liệu trên đĩa từ quay. Đầu đọc/ghi phải di chuyển đến đúng track và chờ sector đi qua. Truy cập ngẫu nhiên chịu cả thời gian định vị (seek time) và độ trễ quay; vì vậy một chuỗi yêu cầu nhỏ rải rác có thể chậm hơn nhiều so với đọc tuần tự một vùng liên tiếp.

Đọc tuần tự khối lớn giúp HDD duy trì băng thông tốt hơn vì đầu đọc có thể tiếp tục qua các sector gần nhau. Với HDD, gom các thao tác nhỏ thành thao tác lớn và sắp xếp yêu cầu theo vị trí có thể cải thiện hiệu năng đáng kể.

### 6.3. Bộ nhớ bền vững và bộ đệm

SSD và HDD giữ dữ liệu sau khi tắt nguồn, nhưng dữ liệu ứng dụng có thể vẫn đang nằm trong cache của hệ điều hành hoặc cache ghi của thiết bị. Một lệnh ghi trả về thành công không phải lúc nào cũng có nghĩa dữ liệu đã được ghi bền vững xuống phương tiện lưu trữ. Khi yêu cầu độ bền sau sự cố, ứng dụng cần dùng API đồng bộ phù hợp như `fsync` hoặc cơ chế tương đương trên nền tảng, đồng thời tuân theo giao thức ghi của hệ thống tệp và thiết bị.

## 7. Bộ nhớ ảo, phân trang và page cache

### 7.1. Địa chỉ ảo và trang bộ nhớ

Tiến trình thường làm việc với **địa chỉ ảo**. Phần cứng quản lý bộ nhớ (MMU) và bảng trang ánh xạ địa chỉ ảo sang địa chỉ vật lý. Bộ nhớ được chia thành các trang; kích thước 4 KiB phổ biến trên nhiều hệ thống, nhưng có thể có trang lớn hơn và kích thước khác tùy kiến trúc hoặc cấu hình.

Khi tiến trình truy cập một trang chưa được ánh xạ hợp lệ hoặc chưa có trong RAM theo trạng thái hiện tại, CPU có thể phát sinh **page fault** để hệ điều hành xử lý. Page fault không nhất thiết đồng nghĩa với đọc đĩa: có trường hợp hệ điều hành chỉ cần cập nhật ánh xạ hoặc cấp phát trang mới. Nếu dữ liệu phải được nạp từ thiết bị lưu trữ, đó là page fault cần I/O và thường đắt hơn nhiều.

Nếu hệ thống thiếu RAM, các trang ít được dùng có thể bị đẩy ra vùng swap hoặc được giải phóng nếu có thể nạp lại từ tệp. Khi chương trình liên tục truy cập các trang bị đẩy ra rồi lại cần chúng, hệ thống có thể rơi vào **thrashing**: phần lớn thời gian dành cho việc chuyển trang thay vì thực hiện công việc hữu ích.

### 7.2. Page cache và I/O tệp

Hệ điều hành thường dùng một phần RAM làm **page cache** để giữ các trang nội dung tệp đã đọc hoặc ghi. Khi ứng dụng đọc lại cùng vùng tệp, hệ điều hành có thể phục vụ từ RAM mà không cần đọc SSD/HDD lần nữa. Việc ghi tệp cũng có thể được đệm trong RAM trước khi ghi xuống thiết bị.

Có hai cách phổ biến để làm việc với tệp:

- **Buffered I/O:** ứng dụng gọi API đọc/ghi; thư viện hoặc hệ điều hành có thể dùng bộ đệm để gom thao tác nhỏ thành thao tác lớn.
- **Memory-mapped I/O (`mmap` trên hệ Unix-like):** ánh xạ một vùng tệp vào không gian địa chỉ ảo. Ứng dụng đọc/ghi như thao tác trên bộ nhớ; hệ điều hành nạp trang khi cần và quản lý việc ghi lại theo quy tắc của nền tảng.

Memory mapping thuận tiện cho việc truy cập vùng dữ liệu và chia sẻ dữ liệu giữa tiến trình, nhưng không loại bỏ chi phí page fault, I/O, đồng bộ hoặc xử lý tệp bị cắt ngắn. Với dữ liệu lớn, chương trình vẫn phải kiểm soát cách duyệt, kích thước vùng làm việc và tính bền vững khi ghi.

## 8. Mô hình I/O ngoài bộ nhớ

Khi dữ liệu lớn hơn RAM, chỉ phân tích số phép so sánh hoặc phép tính CPU là chưa đủ. Ta cần tính số lần chuyển các khối dữ liệu giữa bộ nhớ chính và thiết bị lưu trữ. Mô hình I/O (còn gọi là external-memory model hoặc mô hình DAM) dùng hai tham số:

- `N`: số phần tử của tập dữ liệu.
- `M`: số phần tử có thể chứa trong RAM dành cho thuật toán.
- `B`: số phần tử được chuyển trong một khối I/O.

Một lần I/O đọc hoặc ghi một khối `B` phần tử. Giả định mô hình đơn giản hóa nhiều đặc điểm của thiết bị thật, nhưng hữu ích để so sánh thuật toán khi chi phí truyền khối lớn hơn nhiều chi phí tính toán trong RAM.

### 8.1. Quét tuần tự

Đọc toàn bộ `N` phần tử theo thứ tự cần khoảng:

\[
\Theta\left(\frac{N}{B}\right)
\]

lần I/O, bỏ qua chi phí làm tròn ở khối cuối. Đọc tuần tự khai thác tính cục bộ không gian và giúp thiết bị lưu trữ truyền dữ liệu theo khối lớn. Nếu mỗi phần tử được yêu cầu bằng một lần đọc ngẫu nhiên riêng, số I/O có thể tăng lên gần `N`.

### 8.2. Sắp xếp ngoài bộ nhớ

Nếu `N` phần tử không vừa RAM, thuật toán sắp xếp có thể chia dữ liệu thành các đoạn vừa bộ nhớ, sắp xếp từng đoạn rồi ghi ra tệp tạm. Sau đó, thuật toán trộn nhiều đoạn đã sắp xếp theo từng khối. Trong mô hình I/O chuẩn, số lần I/O của sắp xếp ngoài bộ nhớ có bậc:

\[
\Theta\left(\frac{N}{B}\log_{M/B}\frac{N}{B}\right)
\]

với giả định `M` và `B` đủ lớn để thực hiện các lượt trộn. Cách làm này giảm số lần truy cập ngẫu nhiên bằng cách tận dụng RAM làm bộ đệm cho các luồng đọc và ghi tuần tự.

### 8.3. Tìm kiếm và cây B

Một cây tìm kiếm nhị phân thông thường có thể có chiều cao `O(log N)`, nhưng nếu mỗi nút nằm ở một vị trí tách biệt trên đĩa, mỗi bước đi xuống có thể gây một I/O ngẫu nhiên. Cây B và cây B+ tăng số nhánh của mỗi nút để một nút chứa nhiều khóa và con trỏ, thường được bố trí vừa một khối trang hoặc một số khối.

Với hệ số nhánh xấp xỉ `B`, chiều cao cây có thể vào khoảng `O(log_B N)`, vì vậy tìm kiếm cần số lần đọc khối nhỏ hơn đáng kể so với cây nhị phân lưu rời rạc. Cây B+ thường giữ bản ghi hoặc con trỏ bản ghi ở lá và nối các nút lá theo thứ tự, hỗ trợ truy vấn khoảng hiệu quả.

## 9. Hệ quả đối với việc chọn cấu trúc dữ liệu

Không có cấu trúc nào tối ưu cho mọi tầng bộ nhớ. Cần xét dữ liệu có vừa RAM không, thao tác nào xuất hiện thường xuyên, có cần truy cập ngẫu nhiên không và dữ liệu được lưu theo khối như thế nào.

| Cấu trúc / cách bố trí | Khi làm việc chủ yếu trong RAM | Khi dữ liệu vượt RAM hoặc nằm trên đĩa |
|---|---|---|
| Mảng liên tục | Truy cập theo chỉ số O(1), duyệt tuần tự có locality tốt | Quét tuần tự hiệu quả; tìm kiếm nhị phân có thể gây nhiều lần đọc khối nếu không tổ chức chỉ mục phù hợp |
| Danh sách liên kết | Chèn/xóa O(1) khi đã có nút, nhưng duyệt có pointer chasing và locality kém | Mỗi bước có thể cần I/O riêng; thường không phù hợp làm cấu trúc chỉ mục chính trên đĩa |
| Bảng băm | Tra cứu trung bình O(1) theo mô hình RAM; truy cập có thể rải rác | Băm ngoài bộ nhớ cần gom bản ghi theo bucket hoặc dùng kỹ thuật phân vùng để giảm I/O ngẫu nhiên |
| Cây nhị phân tìm kiếm | Có thể hiệu quả nếu cân bằng và dữ liệu nằm trong RAM | Nút nhỏ, nhiều mức; có thể tốn nhiều I/O khi mỗi nút ở một trang riêng |
| Cây B / B+ | Có thể dùng cho chỉ mục lớn; nút có nhiều khóa | Phù hợp với trang lưu trữ, giảm chiều cao và số lần đọc khối; hỗ trợ truy vấn khoảng |
| Heap lưu bằng mảng | Duy trì hàng đợi ưu tiên với bố trí liên tục và locality tương đối tốt | Heap ngoài bộ nhớ cần bộ đệm hoặc cấu trúc chuyên dụng để giảm số lần đọc/ghi khối |
| Đồ thị dạng CSR | Danh sách kề được lưu liên tục, thuận lợi cho duyệt cạnh | Có thể quét theo vùng và nén ID kề; truy cập đỉnh rải rác vẫn cần tổ chức phân vùng hoặc chỉ mục |

Một số ví dụ cụ thể:

- **Tập dữ liệu vừa RAM:** mảng động hoặc vector thường là lựa chọn tốt cho dữ liệu tuần tự vì tiết kiệm bộ nhớ phụ và tận dụng cache. Hash table phù hợp nếu cần tra cứu khóa nhanh và chấp nhận bộ nhớ phụ.
- **Chỉ mục cơ sở dữ liệu:** cây B+ thường phù hợp vì mỗi nút chứa nhiều khóa, giảm số trang phải đọc; các lá liên tiếp giúp truy vấn khoảng.
- **Danh sách bài viết theo từ khóa:** ID bài viết có thể được sắp xếp và mã hóa chênh lệch để giảm dung lượng; các khối độc lập và điểm khôi phục giúp truy cập một đoạn mà không giải mã từ đầu.
- **Đồ thị lớn:** biểu diễn CSR gom các cạnh của một đỉnh thành vùng liên tiếp. Nếu cần duyệt toàn bộ cạnh, cách bố trí này thường tận dụng I/O tốt hơn danh sách liên kết gồm các nút rời rạc.
- **Dữ liệu lớn hơn RAM:** sắp xếp ngoài bộ nhớ hoặc xử lý theo luồng có thể tốt hơn việc nạp toàn bộ dữ liệu vào một cấu trúc trong RAM rồi để hệ điều hành phân trang liên tục.

## 10. Tối ưu truy cập theo khối

### 10.1. Xử lý theo lô

Nếu chương trình phải đọc nhiều bản ghi, hãy cân nhắc đọc một khối vào bộ đệm rồi xử lý trước khi lấy khối tiếp theo. Cách này giảm số lần gọi I/O nhỏ và tận dụng băng thông tuần tự. Kích thước khối cần cân bằng giữa dung lượng RAM, chi phí bộ đệm, kích thước trang và đặc điểm thiết bị.

### 10.2. Chia khối (blocking / tiling)

Với phép tính trên ma trận hoặc mảng nhiều chiều, duyệt toàn bộ một vùng lớn có thể khiến dữ liệu bị đẩy khỏi cache trước khi được dùng lại. Chia dữ liệu thành các khối vừa cache giúp tái sử dụng dữ liệu gần nhau nhiều lần trước khi chuyển sang khối khác.

Ví dụ, nhân ma trận theo từng tile có thể giữ một phần các hàng và cột trong cache để thực hiện nhiều phép nhân-cộng trước khi nạp dữ liệu mới. Kích thước tile tối ưu phụ thuộc vào kích thước cache, kiểu dữ liệu, số luồng và cách trình biên dịch vector hóa; không có một kích thước đúng cho mọi máy.

### 10.3. Tiền nạp và song song

CPU có thể dự đoán truy cập tiếp theo và tiền nạp cache line. Đọc tuần tự giúp phần cứng dự đoán tốt hơn; truy cập qua con trỏ phụ thuộc vào dữ liệu vừa đọc khiến việc tiền nạp khó hơn. Với I/O lưu trữ, hệ điều hành và thiết bị cũng có thể sắp xếp hoặc gom yêu cầu, nhưng song song quá nhiều yêu cầu ngẫu nhiên có thể làm tăng tranh chấp và tiêu thụ bộ nhớ.

## 11. Đo lường hiệu năng đúng cách

Khi so sánh hai cấu trúc dữ liệu, hãy đo đúng kiểu tải mà ứng dụng thực sự gặp:

1. Xác định dữ liệu nằm trong L1/L2/L3, RAM, page cache hay phải đọc từ thiết bị lưu trữ. Kích thước dữ liệu và cách chạy thử có thể làm thay đổi tầng được sử dụng.
2. Tách truy cập tuần tự và truy cập ngẫu nhiên. Hai mẫu truy cập có thể có băng thông và độ trễ rất khác nhau.
3. Đo cả lần chạy đầu và lần chạy lặp lại. Lần đầu có thể phải nạp dữ liệu; các lần sau có thể được phục vụ từ cache hoặc page cache.
4. Ghi nhận độ trễ, thông lượng, số cache miss, page fault và lượng I/O nếu công cụ trên nền tảng hỗ trợ.
5. Dùng tập dữ liệu đại diện, chạy nhiều lần và tránh để tác vụ nền hoặc trạng thái cache không kiểm soát làm sai kết luận.
6. Tính cả chi phí bộ nhớ phụ, cấp phát, phân mảnh và cập nhật; đừng chỉ đo thao tác tra cứu đơn lẻ.

Một benchmark chạy nhanh khi dữ liệu đã nằm trong RAM không chứng minh cấu trúc đó phù hợp với tập dữ liệu lớn hơn RAM. Ngược lại, một benchmark đọc đĩa lạnh không phản ánh trường hợp dữ liệu thường xuyên nằm trong page cache. Hãy mô phỏng đúng môi trường triển khai.

## 12. Những nhầm lẫn thường gặp

- **Cho rằng O(1) luôn nhanh:** O(1) mô tả tốc độ tăng theo kích thước đầu vào trong mô hình phân tích, không bảo đảm số lần cache miss hoặc I/O thấp. Một phép tra cứu O(1) vào bảng băm có thể gây truy cập ngẫu nhiên tốn kém.
- **Đồng nhất cache CPU với page cache:** cache CPU được phần cứng quản lý theo cache line; page cache do hệ điều hành quản lý trong RAM để đệm nội dung tệp.
- **Cho rằng cache miss luôn đọc RAM:** miss ở L1 có thể được đáp ứng từ L2 hoặc L3.
- **Cho rằng page fault luôn đọc đĩa:** nhiều page fault được xử lý mà không cần I/O lưu trữ.
- **Nhầm độ trễ với băng thông:** đọc một khối nhỏ ngẫu nhiên và đọc một vùng lớn tuần tự có đặc tính hiệu năng khác nhau.
- **Coi SSD nhanh như RAM:** SSD nhanh hơn HDD ở nhiều kiểu truy cập nhưng vẫn chậm hơn RAM nhiều bậc độ lớn và có quy tắc ghi riêng.
- **Chỉ đếm số phép toán:** với dữ liệu lớn hơn RAM, số lần chuyển khối có thể chi phối thời gian chạy.
- **Giả định mọi máy có cùng cache line hoặc thứ tự cache:** đặc điểm phần cứng thay đổi theo kiến trúc; hãy dùng thông tin nền tảng khi tối ưu chuyên sâu.

## 13. Quy trình lựa chọn cấu trúc và cách lưu

Khi thiết kế một cấu trúc dữ liệu cho tập dữ liệu lớn, hãy lần lượt trả lời:

1. Dữ liệu có vừa RAM khả dụng không? Nếu không, cần thiết kế xử lý ngoài bộ nhớ hoặc theo luồng.
2. Thao tác chủ đạo là duyệt tuần tự, tra cứu khóa, tìm theo khoảng, chèn/xóa hay cập nhật tại chỗ?
3. Dữ liệu có thể được đặt liên tục hoặc gom theo trang/khối để tận dụng locality không?
4. Truy cập ngẫu nhiên có thường xuyên không? Nếu có, cần chỉ mục, checkpoint, cây B hoặc phân vùng phù hợp.
5. Có cần dữ liệu bền vững sau khi tắt nguồn hoặc sự cố không? Nếu có, phải xác định rõ thời điểm đồng bộ xuống thiết bị.
6. Chi phí bộ nhớ phụ, số lần I/O và độ trễ có đáp ứng mục tiêu không? Hãy xác nhận bằng benchmark đại diện.

Phân cấp bộ nhớ giải thích vì sao cấu trúc dữ liệu không chỉ là tập hợp thao tác trừu tượng. Cách bố trí phần tử quyết định tính cục bộ; tính cục bộ ảnh hưởng đến cache hit và số lần I/O; còn số lần I/O có thể quyết định khả năng mở rộng khi dữ liệu vượt RAM. Một thiết kế tốt cần giữ bất biến của cấu trúc, đồng thời tổ chức truy cập phù hợp với tầng bộ nhớ mà dữ liệu thực sự sử dụng.
