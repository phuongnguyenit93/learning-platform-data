# Tài nguyên hệ thống: năng lực xử lý, bộ nhớ, lưu trữ và kết nối

Một hệ thống máy tính có thể chạy chương trình, lưu dữ liệu và trao đổi thông tin nhờ nhiều loại tài nguyên phối hợp với nhau. Bộ xử lý thực hiện lệnh; bộ nhớ giữ dữ liệu và trạng thái đang được sử dụng; thiết bị lưu trữ giữ dữ liệu lâu dài; mạng và các giao diện kết nối đưa dữ liệu đến hoặc đi từ hệ thống. Mỗi tài nguyên có dung lượng và giới hạn riêng. Khi nhiều chương trình hoặc người dùng cùng hoạt động, hệ điều hành và phần cứng phải phân chia tài nguyên, điều phối yêu cầu và xử lý tình trạng tranh chấp.

Để hiểu hiệu năng của một máy tính hoặc máy chủ, chỉ nhìn vào một thông số như số lõi CPU, dung lượng RAM hay tốc độ mạng là chưa đủ. Cần xem đồng thời **năng lực**, **độ trễ**, **thông lượng**, **mức sử dụng**, **khả năng mở rộng** và **độ tin cậy** của từng tài nguyên. Một CPU còn rảnh có thể đang chờ dữ liệu từ ổ đĩa; một máy có nhiều RAM vẫn có thể chậm vì truy cập bộ nhớ từ xa; một liên kết mạng có tốc độ danh nghĩa cao vẫn có thể tạo thời gian phản hồi lớn do hàng đợi hoặc mất gói.

Trong phạm vi nền tảng hệ thống máy tính, tài nguyên xử lý, bộ nhớ, lưu trữ và kết nối tạo thành cơ sở để giải thích cách hệ điều hành lập lịch, quản lý bộ nhớ, tổ chức hệ thống tệp, điều khiển thiết bị và phục vụ giao tiếp mạng. Những nguyên lý này cũng là nền tảng khi thiết kế ứng dụng, trung tâm dữ liệu, máy ảo, container và hệ thống phân tán.

## 1. Tài nguyên hệ thống là gì?

**Tài nguyên hệ thống** (*system resources*) là các thành phần phần cứng hoặc năng lực logic mà chương trình cần sử dụng để thực hiện công việc. Một số tài nguyên có thể được chia sẻ theo thời gian; một số được phân vùng hoặc cấp phát theo dung lượng; một số khác được truy cập qua hàng đợi yêu cầu.

Các nhóm chính:

| Nhóm tài nguyên | Thành phần tiêu biểu | Chương trình dùng để |
|---|---|---|
| Xử lý (*compute*) | CPU, lõi xử lý, đơn vị thực thi, GPU, bộ tăng tốc | Thực hiện lệnh, tính toán và xử lý dữ liệu. |
| Bộ nhớ (*memory*) | Thanh ghi, cache, RAM, bộ nhớ GPU | Giữ lệnh, dữ liệu và trạng thái đang cần truy cập nhanh. |
| Lưu trữ (*storage*) | HDD, SSD, NVMe, hệ thống lưu trữ mạng, thiết bị sao lưu | Giữ chương trình và dữ liệu qua thời gian, kể cả khi mất điện. |
| Kết nối (*connectivity*) | Bus, PCIe, Ethernet, Wi-Fi, mạng quang, giao diện thiết bị | Trao đổi dữ liệu giữa CPU, thiết bị, máy tính và dịch vụ. |
| Tài nguyên hệ thống khác | Năng lượng, thiết bị ngoại vi, bộ định thời, bộ mô tả tệp, socket | Hỗ trợ vận hành và giao tiếp của tiến trình. |

Một tài nguyên có thể là vật lý hoặc logic. Ví dụ, một máy chủ có 16 lõi CPU vật lý nhưng hệ điều hành có thể hiển thị nhiều CPU logic do công nghệ đa luồng phần cứng. Một ổ SSD vật lý có thể được chia thành nhiều phân vùng hoặc volume. Một liên kết Ethernet có thể mang nhiều luồng mạng cùng lúc.

### Dung lượng không đồng nghĩa với hiệu năng

Khi đánh giá tài nguyên, cần phân biệt các thuộc tính:

- **Dung lượng (capacity):** lượng tài nguyên có thể lưu giữ hoặc cung cấp, ví dụ 32 GB RAM, ổ đĩa 2 TB hoặc 16 lõi CPU.
- **Thông lượng (throughput):** lượng công việc hoặc dữ liệu hoàn thành trong một đơn vị thời gian, ví dụ số yêu cầu mỗi giây hoặc MB/s.
- **Độ trễ (latency):** thời gian từ khi một yêu cầu được đưa ra đến khi nhận được kết quả hoặc dữ liệu.
- **Băng thông (bandwidth):** tốc độ truyền dữ liệu tối đa hoặc khả năng truyền dữ liệu của một đường kết nối trong một đơn vị thời gian.
- **Mức sử dụng (utilization):** tỷ lệ tài nguyên đang bận so với khả năng sẵn có trong khoảng thời gian đo.
- **Độ tin cậy và tính sẵn sàng:** khả năng hoạt động đúng và cung cấp dịch vụ khi cần.

Một ổ đĩa dung lượng lớn không nhất thiết có độ trễ thấp. Một CPU có xung nhịp cao không tự động xử lý mọi chương trình nhanh hơn CPU có xung nhịp thấp. Một mạng có băng thông cao không bảo đảm mọi gói đều đến nhanh nếu đường truyền đang tắc nghẽn.

## 2. Mô hình phối hợp giữa các tài nguyên

Một yêu cầu của ứng dụng thường sử dụng nhiều tài nguyên nối tiếp hoặc song song. Ví dụ, khi người dùng mở một tệp:

1. CPU thực thi mã của ứng dụng và hệ điều hành.
2. Hệ điều hành tra cứu đường dẫn và quyền truy cập trong hệ thống tệp.
3. Thiết bị lưu trữ đọc các khối dữ liệu cần thiết.
4. Dữ liệu được đưa vào RAM hoặc cache của hệ điều hành.
5. CPU xử lý dữ liệu trong bộ nhớ.
6. Nếu ứng dụng gửi kết quả qua mạng, dữ liệu tiếp tục đi qua stack mạng, bộ đệm và giao diện mạng.

~~~mermaid
flowchart LR
    APP["Ứng dụng / tiến trình"]
    CPU["CPU / bộ xử lý"]
    MEM["RAM / bộ nhớ"]
    STO["SSD / HDD / lưu trữ"]
    NET["Giao diện mạng"]
    EXT["Thiết bị hoặc dịch vụ bên ngoài"]
    APP <--> CPU
    CPU <--> MEM
    MEM <--> STO
    CPU <--> NET
    NET <--> EXT
~~~

Sơ đồ biểu diễn các nhóm tài nguyên chính, không phải mọi đường truyền dữ liệu vật lý. Trên một hệ thống thật, dữ liệu có thể đi qua cache CPU, bộ điều khiển bộ nhớ, bus, DMA, bộ đệm thiết bị và nhiều lớp phần mềm.

Các tài nguyên có quan hệ phụ thuộc. CPU có thể phải chờ RAM; RAM có thể phải nhận dữ liệu từ SSD; ứng dụng có thể chờ phản hồi mạng. Vì vậy, hiệu năng của toàn hệ thống thường bị giới hạn bởi một hoặc một số tài nguyên đang bận hoặc có độ trễ lớn.

## 3. Năng lực xử lý: CPU và bộ tăng tốc

CPU (*Central Processing Unit*) thực hiện các lệnh của chương trình và điều phối nhiều hoạt động trong hệ thống. CPU có các lõi xử lý, thanh ghi, đơn vị số học và logic, đơn vị điều khiển, cache và các cơ chế dự đoán hoặc thực thi lệnh. Tùy kiến trúc, CPU có thể thực thi nhiều lệnh song song bên trong một lõi hoặc nhiều luồng phần cứng trên cùng lõi.

### Lõi, luồng và xung nhịp

- **Lõi vật lý (core):** một đơn vị xử lý có khả năng thực thi luồng lệnh độc lập theo thiết kế của CPU.
- **Luồng phần cứng (hardware thread):** trạng thái thực thi mà hệ điều hành có thể lập lịch như một CPU logic. Công nghệ simultaneous multithreading (SMT) cho phép một lõi phục vụ nhiều luồng phần cứng bằng cách chia sẻ một số tài nguyên bên trong lõi.
- **Tần số đồng hồ (clock frequency):** số chu kỳ đồng hồ trong một giây, thường biểu diễn bằng GHz.

Tần số cho biết nhịp hoạt động, không trực tiếp cho biết số công việc hoàn thành. Hai CPU có cùng tần số có thể có hiệu năng khác nhau vì kiến trúc, số lệnh hoàn thành mỗi chu kỳ, cache, bộ nhớ, tập lệnh và giới hạn nhiệt hoặc điện năng khác nhau.

Một mô hình đơn giản cho thời gian xử lý một luồng là:

\[
T_{\text{CPU}} \approx
\frac{N_{\text{instructions}}}
{f \times IPC}
\]

Trong đó \(N_{\text{instructions}}\) là số lệnh máy cần thực thi, \(f\) là tần số đồng hồ và \(IPC\) là số lệnh hoàn thành trung bình trong mỗi chu kỳ. Đây là mô hình gần đúng; IPC thay đổi theo chương trình, phụ thuộc dữ liệu, cache miss, nhánh và vi kiến trúc. Với chương trình đa luồng, thời gian còn phụ thuộc mức song song hóa, đồng bộ và tranh chấp tài nguyên.

### CPU và GPU

CPU được thiết kế để xử lý nhiều loại công việc với luồng điều khiển phức tạp và độ trễ thấp cho từng luồng. GPU (*Graphics Processing Unit*) có nhiều đơn vị tính toán để xử lý số lượng lớn phép toán song song, đặc biệt với dữ liệu có cấu trúc lặp như đồ họa, ma trận và học máy.

GPU không thay thế CPU trong mọi trường hợp. Việc chuyển dữ liệu giữa RAM và bộ nhớ GPU có chi phí; tác vụ nhỏ hoặc phụ thuộc nhiều nhánh có thể không tận dụng tốt năng lực song song của GPU. Hệ thống có thể dùng thêm bộ tăng tốc chuyên dụng như NPU hoặc FPGA cho những loại công việc nhất định.

### Lập lịch CPU

Trong hệ thống đa nhiệm, nhiều tiến trình và luồng cùng cần CPU. Hệ điều hành dùng bộ lập lịch để quyết định luồng nào được chạy, trên CPU logic nào và trong khoảng thời gian nào. Bộ lập lịch có thể dựa trên độ ưu tiên, mức công bằng, thời hạn hoặc đặc điểm của loại tải.

Khi một luồng bị tạm dừng để nhường CPU cho luồng khác, hệ điều hành lưu trạng thái cần thiết và khôi phục trạng thái khi luồng được chạy lại. Việc chuyển đổi này gọi là **chuyển ngữ cảnh** (*context switch*). Chuyển ngữ cảnh là cần thiết cho đa nhiệm, nhưng cũng có chi phí do lưu/khôi phục trạng thái, thay đổi cache và ảnh hưởng đến dự đoán của CPU.

### Đo năng lực xử lý

Một số chỉ số thường dùng:

| Chỉ số | Ý nghĩa | Cần lưu ý |
|---|---|---|
| CPU utilization | Tỷ lệ thời gian CPU bận. | Mức sử dụng cao có thể là bình thường nếu công việc hoàn thành đúng hạn. |
| CPU time | Thời gian CPU thực sự chạy mã của tiến trình hoặc hệ thống. | Khác với thời gian thực tế người dùng chờ. |
| Instructions per second | Số lệnh thực hiện mỗi giây. | Không phản ánh trực tiếp lượng công việc hữu ích giữa các kiến trúc khác nhau. |
| IPC | Số lệnh hoàn thành trung bình mỗi chu kỳ. | Phụ thuộc loại chương trình và trạng thái hệ thống. |
| Load average | Mức tải trung bình theo quy ước của hệ điều hành. | Cách tính và ý nghĩa khác nhau giữa các hệ thống; không phải phần trăm CPU trực tiếp. |
| Queue length | Số luồng hoặc yêu cầu đang chờ CPU. | Cần xem cùng số CPU logic và thời gian chờ. |

CPU utilization 100% không nhất thiết là lỗi. Với một tác vụ tính toán cần hoàn thành nhanh, dùng hết CPU có thể là mục tiêu. Dấu hiệu đáng quan tâm là thời gian phản hồi tăng, hàng đợi kéo dài, công việc trễ hạn hoặc tài nguyên khác bị ảnh hưởng.

## 4. Bộ nhớ: giữ dữ liệu gần nơi xử lý

Bộ nhớ lưu lệnh, dữ liệu và trạng thái mà CPU hoặc thiết bị cần truy cập. Hệ thống dùng nhiều cấp bộ nhớ với dung lượng, tốc độ, chi phí và khoảng cách đến bộ xử lý khác nhau.

### Phân cấp bộ nhớ

~~~text
Nhanh hơn, dung lượng nhỏ hơn
        Thanh ghi CPU
        Cache L1
        Cache L2
        Cache L3 / LLC
        RAM
        SSD / NVMe
        HDD
        Lưu trữ từ xa / lưu trữ sao lưu
Chậm hơn, dung lượng lớn hơn
~~~

Đây là thứ tự khái quát. Công nghệ và cấu hình cụ thể có thể khác nhau; bộ nhớ từ xa có thể có độ trễ khác đáng kể so với thiết bị lưu trữ cục bộ.

| Cấp | Vai trò | Đặc điểm |
|---|---|---|
| Thanh ghi | Giữ toán hạng và trạng thái CPU đang xử lý. | Rất nhanh, dung lượng rất nhỏ. |
| Cache L1/L2/L3 | Giữ bản sao dữ liệu/lệnh thường được dùng. | Nhanh hơn RAM; dung lượng tăng dần qua các cấp thường gặp. |
| RAM | Giữ mã và dữ liệu của tiến trình đang hoạt động. | Dung lượng lớn hơn cache nhưng mất dữ liệu khi mất điện nếu không có cơ chế lưu riêng. |
| Bộ nhớ không biến đổi hoặc bộ nhớ bền | Giữ dữ liệu khi mất điện trong một số kiến trúc. | Cách truy cập và độ trễ phụ thuộc công nghệ. |
| Lưu trữ | Giữ dữ liệu lâu dài. | Dung lượng lớn, độ trễ cao hơn bộ nhớ chính. |

### Cache và tính cục bộ

Cache khai thác tính cục bộ của chương trình:

- **Cục bộ theo thời gian (temporal locality):** dữ liệu vừa được truy cập có khả năng được truy cập lại sớm.
- **Cục bộ theo không gian (spatial locality):** dữ liệu gần vị trí vừa truy cập có khả năng được dùng tiếp.

Khi CPU tìm thấy dữ liệu trong cache, đó là **cache hit**. Nếu dữ liệu không có trong cache, xảy ra **cache miss** và hệ thống phải lấy dữ liệu từ cấp thấp hơn. Cache miss có thể làm tăng thời gian chờ, đặc biệt khi cần truy cập RAM nhiều lần.

Cache giúp giảm độ trễ trung bình, nhưng không làm mọi truy cập có cùng thời gian. Một chương trình duyệt mảng liên tục thường khai thác cục bộ không gian tốt hơn chương trình truy cập các vị trí bộ nhớ ngẫu nhiên trên một vùng rất lớn.

### RAM, dung lượng và băng thông

RAM là nơi hệ điều hành và chương trình giữ dữ liệu đang hoạt động. Dung lượng RAM giới hạn tổng lượng dữ liệu có thể nằm trong bộ nhớ chính mà không cần đẩy bớt ra lưu trữ. Băng thông bộ nhớ cho biết tốc độ dữ liệu có thể được đọc/ghi giữa CPU và RAM; độ trễ bộ nhớ cho biết thời gian để một yêu cầu truy cập nhận được dữ liệu.

Dung lượng lớn không bảo đảm băng thông cao. Một hệ thống có thể có đủ RAM nhưng vẫn chậm nếu nhiều lõi cùng tranh chấp băng thông bộ nhớ hoặc nếu truy cập có độ trễ lớn.

### Bộ nhớ ảo và không gian địa chỉ

Hệ điều hành cung cấp cho mỗi tiến trình một **không gian địa chỉ ảo**. Địa chỉ mà chương trình sử dụng được dịch sang địa chỉ vật lý thông qua phần cứng quản lý bộ nhớ và các bảng trang do hệ điều hành quản lý.

Lợi ích của bộ nhớ ảo:

- Cách ly không gian địa chỉ giữa các tiến trình.
- Cấp phát không gian địa chỉ liên tục về mặt logic dù các trang vật lý không liền kề.
- Cho phép ánh xạ tệp và thư viện vào không gian địa chỉ.
- Hỗ trợ demand paging, copy-on-write và các cơ chế quản lý bộ nhớ khác.

Khi tiến trình truy cập một trang chưa có trong RAM hoặc vi phạm quyền truy cập, CPU phát sinh **page fault**. Page fault không phải lúc nào cũng là lỗi nghiêm trọng: hệ điều hành có thể nạp trang hợp lệ từ tệp hoặc cấp phát trang mới. Nếu trang cần được lấy từ vùng swap hoặc lưu trữ chậm, thời gian xử lý có thể lớn hơn nhiều.

### Thiếu RAM và swapping

Khi nhu cầu bộ nhớ vượt quá RAM khả dụng, hệ điều hành có thể thu hồi cache, nén bộ nhớ hoặc chuyển một số trang ít dùng sang vùng swap/page file tùy nền tảng. Khi chương trình cần lại các trang đó, hệ thống phải đọc chúng từ lưu trữ.

Nếu việc chuyển trang ra/vào diễn ra liên tục, hệ thống có thể rơi vào **thrashing**: phần lớn thời gian bị tiêu tốn cho hoạt động quản lý và trao đổi trang thay vì thực hiện công việc hữu ích. Dấu hiệu có thể gồm page fault tăng, hoạt động đọc/ghi swap cao, thời gian phản hồi kéo dài và CPU không đạt hiệu quả dù hệ thống rất bận.

## 5. Lưu trữ: giữ dữ liệu bền vững

Lưu trữ (*storage*) giữ hệ điều hành, chương trình, tệp người dùng, cơ sở dữ liệu, nhật ký và bản sao lưu. Khác với RAM thông thường, dữ liệu trên thiết bị lưu trữ vẫn tồn tại khi máy tắt nguồn, trong giới hạn độ bền và điều kiện bảo quản của thiết bị.

### HDD, SSD và NVMe

| Công nghệ | Cách hoạt động khái quát | Đặc điểm thường gặp |
|---|---|---|
| HDD | Đĩa từ quay và đầu đọc/ghi di chuyển đến vị trí dữ liệu. | Dung lượng lớn với chi phí mỗi GB thấp; truy cập ngẫu nhiên có độ trễ cơ học. |
| SSD SATA | Bộ nhớ flash, kết nối qua giao diện SATA. | Không có bộ phận chuyển động; truy cập ngẫu nhiên nhanh hơn HDD; bị giới hạn bởi giao diện SATA. |
| SSD NVMe | Bộ nhớ flash dùng giao thức NVMe qua PCIe. | Có thể hỗ trợ nhiều hàng đợi và thông lượng cao; hiệu năng phụ thuộc controller, flash, nhiệt độ và cấu hình. |
| Lưu trữ mạng | Dữ liệu nằm trên thiết bị hoặc cụm lưu trữ truy cập qua mạng. | Có thể chia sẻ và mở rộng; độ trễ phụ thuộc mạng, máy chủ lưu trữ và giao thức. |

Tên giao diện không tự quyết định hiệu năng. Hai SSD NVMe có thể khác nhau đáng kể về độ trễ, IOPS, tốc độ ghi bền vững, khả năng duy trì hiệu năng khi đầy hoặc nóng, và độ bền ghi.

### Các chỉ số lưu trữ

- **Capacity:** tổng dung lượng có thể lưu.
- **Throughput:** lượng dữ liệu đọc hoặc ghi trong một đơn vị thời gian, thường tính bằng MB/s hoặc GB/s.
- **IOPS (Input/Output Operations Per Second):** số thao tác đọc/ghi mỗi giây.
- **Latency:** thời gian hoàn thành một yêu cầu đọc/ghi.
- **Queue depth:** số yêu cầu đang chờ hoặc đang được xử lý.
- **Endurance:** khả năng chịu lượng ghi trong vòng đời, thường được mô tả bằng TBW hoặc DWPD với SSD doanh nghiệp.

IOPS và throughput liên quan nhưng không giống nhau. Một thiết bị có thể đạt IOPS cao với thao tác kích thước nhỏ và mức song song nhất định, nhưng throughput còn phụ thuộc kích thước khối và kiểu truy cập. Tải ngẫu nhiên gồm nhiều thao tác nhỏ thường nhạy với độ trễ và IOPS; tải tuần tự như sao chép tệp lớn thường quan tâm nhiều đến throughput.

### Hệ thống tệp và khối lưu trữ

Hệ thống tệp (*file system*) tổ chức dữ liệu thành tệp và thư mục, quản lý metadata như tên, kích thước, quyền, thời gian và vị trí các khối dữ liệu. Khi ứng dụng đọc một tệp, hệ điều hành có thể lấy dữ liệu từ page cache nếu đã có sẵn; nếu không, hệ thống phát yêu cầu đến thiết bị lưu trữ.

Việc ghi tệp cũng có thể đi qua cache. Một lệnh ghi thành công ở tầng ứng dụng chưa chắc có nghĩa dữ liệu đã được ghi bền vững lên thiết bị ngay lập tức. Hệ điều hành và thiết bị có thể dùng write-back cache; ứng dụng hoặc hệ thống cần cơ chế flush, đồng bộ và bảo đảm thứ tự ghi phù hợp khi yêu cầu độ bền dữ liệu.

### RAID, sao lưu và độ bền dữ liệu

RAID kết hợp nhiều thiết bị lưu trữ để tăng hiệu năng, khả năng chịu lỗi hoặc cả hai tùy cấp RAID. RAID không thay thế sao lưu. Lỗi người dùng, mã độc mã hóa dữ liệu, lỗi phần mềm hoặc xóa nhầm có thể được nhân bản sang các ổ khác trong cùng mảng.

Sao lưu tạo bản sao dữ liệu ở một miền lưu trữ khác để có thể phục hồi sau mất mát. Một chiến lược sao lưu cần xác định:

- Dữ liệu nào cần sao lưu và tần suất bao lâu?
- Bản sao được giữ trong bao lâu và có phiên bản không?
- Có bản sao ngoại tuyến hoặc bất biến để chống sửa/xóa trái phép không?
- Thời gian khôi phục mục tiêu (RTO) và điểm khôi phục mục tiêu (RPO) là bao nhiêu?
- Quy trình phục hồi đã được kiểm tra thực tế chưa?

**RTO** là khoảng thời gian mục tiêu để khôi phục dịch vụ sau sự cố. **RPO** là mức mất dữ liệu tối đa chấp nhận được, thường biểu diễn bằng khoảng thời gian giữa thời điểm sự cố và bản sao gần nhất có thể khôi phục.

## 6. Kết nối: trao đổi dữ liệu trong và ngoài hệ thống

Kết nối (*connectivity*) cho phép các thành phần trong máy và các hệ thống khác trao đổi dữ liệu. Kết nối có thể nằm bên trong máy tính, như bus bộ nhớ hoặc PCIe, hoặc giữa các thiết bị qua Ethernet, Wi-Fi, mạng di động và Internet.

### Bus và giao tiếp thiết bị

CPU, RAM và thiết bị ngoại vi trao đổi dữ liệu qua các liên kết và giao thức phần cứng. PCI Express (PCIe) kết nối CPU/chipset với GPU, SSD NVMe và các card mở rộng. USB kết nối nhiều loại thiết bị ngoại vi. Bộ điều khiển thiết bị và driver phối hợp để gửi lệnh, nhận trạng thái và truyền dữ liệu.

**DMA (Direct Memory Access)** cho phép thiết bị truyền dữ liệu trực tiếp đến hoặc từ vùng nhớ đã được hệ thống chuẩn bị, giảm việc CPU phải sao chép từng byte. CPU vẫn tham gia thiết lập và quản lý hoạt động DMA; cơ chế IOMMU có thể giới hạn vùng nhớ mà thiết bị được phép truy cập.

### Mạng và các chỉ số kết nối

| Chỉ số | Ý nghĩa | Ví dụ ảnh hưởng |
|---|---|---|
| Link speed | Tốc độ danh nghĩa của liên kết. | Ethernet 1 Gbit/s hoặc Wi-Fi theo chuẩn và điều kiện hoạt động. |
| Throughput | Tốc độ dữ liệu thực tế truyền thành công. | Thấp hơn link speed do overhead, chia sẻ, nhiễu hoặc giới hạn thiết bị. |
| Latency | Thời gian dữ liệu đi từ nguồn đến đích hoặc thời gian phản hồi. | Ảnh hưởng mạnh đến ứng dụng tương tác. |
| Jitter | Mức biến thiên độ trễ giữa các gói. | Có thể làm thoại và video thời gian thực không ổn định. |
| Packet loss | Tỷ lệ gói bị mất. | Có thể gây truyền lại, giảm thông lượng hoặc gián đoạn. |
| Error rate | Tỷ lệ lỗi bit hoặc khung truyền. | Có thể dẫn đến loại bỏ và truyền lại ở một số lớp. |

Tốc độ liên kết không đồng nghĩa với tốc độ ứng dụng. Một kết nối 1 Gbit/s có thể chỉ đạt goodput thấp hơn do header, giao thức, giới hạn máy chủ, lưu lượng cạnh tranh hoặc thiết bị trung gian. Với ứng dụng yêu cầu phản hồi nhanh, latency có thể quan trọng hơn throughput cực đại.

### Độ trễ mạng

Độ trễ mạng thường gồm thời gian xử lý, xếp hàng, truyền và lan truyền. Với một gói có \(L\) bit trên liên kết tốc độ \(R\) bit/s, độ trễ truyền gần đúng là:

\[
d_{\text{trans}} = \frac{L}{R}
\]

Độ trễ lan truyền phụ thuộc chiều dài đường truyền \(d\) và tốc độ lan truyền tín hiệu \(v\):

\[
d_{\text{prop}} = \frac{d}{v}
\]

Một gói nhỏ trên liên kết nhanh có thể có độ trễ truyền rất thấp nhưng vẫn phải chờ lâu trong hàng đợi hoặc đi qua một đường truyền vật lý dài. Vì vậy, nâng tốc độ liên kết chỉ giảm một thành phần của độ trễ.

### Chia sẻ kết nối

Nhiều tiến trình hoặc thiết bị có thể dùng chung một giao diện mạng. Hệ điều hành và thiết bị mạng duy trì bộ đệm, hàng đợi, bộ lập lịch và các chính sách phân loại lưu lượng. Nếu nhiều luồng gửi cùng lúc vượt quá dung lượng cổng ra, hàng đợi tăng và có thể đầy.

QoS (*Quality of Service*) cho phép phân loại, ưu tiên hoặc cấp trọng số cho một số loại lưu lượng. Ví dụ, gói thoại có thể được xếp vào hàng đợi có độ ưu tiên cao hơn tác vụ sao lưu nền. QoS phân phối dung lượng sẵn có; nó không tạo thêm băng thông vật lý.

## 7. Cách hệ điều hành quản lý và chia sẻ tài nguyên

Hệ điều hành là lớp điều phối giữa chương trình và phần cứng. Nó theo dõi tài nguyên, cấp phát khi có yêu cầu, thu hồi khi không còn cần và bảo vệ các tiến trình khỏi truy cập trái phép.

### Cấp phát và thu hồi

Một số tài nguyên được cấp phát theo đơn vị có thể đo được:

- CPU được cấp theo lát thời gian hoặc theo chính sách lập lịch.
- RAM được cấp thành trang hoặc vùng địa chỉ ảo.
- Lưu trữ được quản lý qua tệp, khối, volume và quota.
- Thiết bị được truy cập qua driver, hàng đợi lệnh và quyền thiết bị.
- Socket và kết nối mạng được tạo, theo dõi và đóng theo vòng đời giao tiếp.

Một số tài nguyên được chia sẻ đồng thời; một số cần khóa hoặc cơ chế đồng bộ để tránh hai tác vụ sửa cùng trạng thái không an toàn. Việc cấp phát cần cân bằng giữa hiệu năng, công bằng, độ ưu tiên và giới hạn bảo vệ.

### Chia sẻ theo thời gian và theo không gian

- **Chia sẻ theo thời gian:** nhiều tiến trình lần lượt dùng cùng một tài nguyên. CPU là ví dụ rõ ràng: bộ lập lịch chuyển CPU giữa các luồng.
- **Chia sẻ theo không gian:** tài nguyên được chia thành các vùng hoặc phần để nhiều đối tượng dùng cùng lúc. RAM có thể được chia thành các trang của nhiều tiến trình; dung lượng lưu trữ có thể được chia thành volume hoặc quota.

Một số tài nguyên kết hợp cả hai cách. Một ổ đĩa có thể chứa nhiều volume, mỗi volume phục vụ nhiều yêu cầu I/O theo thời gian thông qua hàng đợi thiết bị.

### Cách ly và giới hạn

Hệ điều hành và nền tảng ảo hóa có thể áp dụng:

- Quyền truy cập để giới hạn tiến trình được đọc, ghi hoặc thực thi tài nguyên nào.
- Quota để giới hạn dung lượng lưu trữ hoặc số lượng đối tượng.
- Giới hạn CPU và bộ nhớ cho nhóm tiến trình, dịch vụ hoặc container.
- Giới hạn số tiến trình, luồng, socket và file descriptor.
- Cgroup trên Linux hoặc cơ chế quản lý tài nguyên tương ứng trên hệ điều hành khác.
- Không gian tên và cơ chế cách ly để giới hạn góc nhìn tài nguyên của tiến trình.

Giới hạn tài nguyên giúp một tác vụ lỗi hoặc chiếm dụng quá mức không làm ảnh hưởng toàn bộ hệ thống. Tuy nhiên, giới hạn quá thấp có thể làm dịch vụ bị throttling, bị từ chối cấp phát hoặc thường xuyên phải chờ.

## 8. Tranh chấp tài nguyên và điểm nghẽn

**Tranh chấp tài nguyên** (*resource contention*) xảy ra khi nhiều tác vụ cùng cần một tài nguyên có giới hạn tại cùng thời điểm. Nếu khả năng phục vụ không đáp ứng tổng nhu cầu, một số tác vụ phải chờ hoặc bị từ chối.

**Điểm nghẽn** (*bottleneck*) là tài nguyên hoặc thành phần giới hạn hiệu năng tổng thể của một công việc. Điểm nghẽn có thể thay đổi theo loại tải và theo thời gian.

Ví dụ:

- CPU bão hòa khiến hàng đợi luồng tăng.
- Thiếu RAM gây page fault và swapping nhiều.
- Thiết bị lưu trữ có IOPS thấp làm truy vấn cơ sở dữ liệu chờ.
- Liên kết mạng bão hòa làm gói xếp hàng và tăng latency.
- Một khóa dùng chung khiến nhiều luồng chờ dù CPU còn rảnh.

### Mức sử dụng cao có luôn xấu không?

Không. Một tài nguyên được sử dụng cao có thể đang được khai thác hiệu quả. Vấn đề xuất hiện khi mức sử dụng cao đi kèm thời gian chờ tăng, thông lượng không tăng thêm, lỗi hoặc thời hạn công việc bị trễ.

Một hệ thống có CPU utilization 95% nhưng vẫn đáp ứng yêu cầu trong thời gian mục tiêu có thể hoạt động tốt. Ngược lại, CPU chỉ 30% nhưng ứng dụng vẫn chậm có thể do chờ lưu trữ, mạng, khóa hoặc một luồng đơn lẻ bị giới hạn.

### Hàng đợi và độ trễ

Khi yêu cầu đến nhanh hơn tốc độ xử lý, chúng tích lũy trong hàng đợi. Hàng đợi càng dài thì thời gian chờ có xu hướng tăng. Nếu bộ đệm hữu hạn đầy, yêu cầu mới có thể bị từ chối hoặc dữ liệu bị loại bỏ.

Mô hình đơn giản:

\[
\text{Tốc độ thay đổi hàng đợi}
= \text{Tốc độ đến} - \text{Tốc độ phục vụ}
\]

Nếu tốc độ đến trung bình lớn hơn tốc độ phục vụ trong thời gian dài, hàng đợi sẽ tăng cho đến khi tải giảm, hệ thống tăng năng lực hoặc bộ đệm đầy. Việc tăng bộ đệm có thể hấp thụ burst ngắn, nhưng không giải quyết được tình trạng quá tải kéo dài; nó có thể chỉ biến mất gói thành chờ lâu hơn.

### Điểm nghẽn có thể di chuyển

Giả sử một máy chủ ban đầu bị giới hạn bởi ổ đĩa chậm. Sau khi nâng cấp SSD, CPU có thể trở thành giới hạn tiếp theo. Khi tối ưu CPU, mạng hoặc cơ sở dữ liệu có thể trở thành điểm nghẽn. Vì vậy, cần đo lại hệ thống sau mỗi thay đổi thay vì mặc định một nâng cấp sẽ cải thiện toàn bộ ứng dụng.

## 9. Phối hợp tài nguyên: một ví dụ máy chủ web

Giả sử một máy chủ chạy ứng dụng web, phục vụ yêu cầu từ trình duyệt và đọc dữ liệu từ cơ sở dữ liệu. Mỗi yêu cầu có thể sử dụng cả bốn nhóm tài nguyên.

### Luồng xử lý một yêu cầu

1. Giao diện mạng nhận gói và chuyển dữ liệu vào bộ đệm của hệ điều hành.
2. Stack mạng xử lý giao thức và chuyển dữ liệu đến socket của tiến trình.
3. CPU thực thi mã ứng dụng, xác thực yêu cầu và xây dựng truy vấn.
4. Ứng dụng truy cập dữ liệu trong RAM hoặc yêu cầu đọc từ cơ sở dữ liệu trên lưu trữ.
5. Nếu dữ liệu đã có trong cache, hệ thống có thể trả kết quả nhanh hơn; nếu cache miss, thiết bị lưu trữ phải phục vụ yêu cầu.
6. CPU xử lý kết quả và tạo phản hồi.
7. Hệ điều hành đưa dữ liệu vào hàng đợi gửi; giao diện mạng truyền phản hồi đến máy khách.

### Nhận diện điểm nghẽn theo dấu hiệu

| Dấu hiệu quan sát | Tài nguyên có thể bị giới hạn | Chỉ số cần xem |
|---|---|---|
| CPU bận, hàng đợi luồng tăng, thời gian xử lý ứng dụng cao | CPU | CPU time, utilization theo lõi, run queue, thời gian chờ lập lịch. |
| RAM gần đầy, page fault và swap tăng | Bộ nhớ | Memory pressure, working set, page fault, swap-in/swap-out. |
| Truy vấn chờ lâu, độ trễ I/O cao | Lưu trữ | IOPS, throughput, I/O latency, queue depth, tỷ lệ cache hit. |
| Phản hồi mạng chậm, retransmission hoặc packet loss tăng | Kết nối | Throughput, RTT, jitter, loss, hàng đợi giao diện và lỗi liên kết. |
| CPU thấp nhưng yêu cầu vẫn chờ | Tài nguyên khác hoặc đồng bộ | Thời gian chờ I/O, lock contention, thread state, hàng đợi dịch vụ. |

### Ví dụ về các hướng xử lý

- Nếu CPU là điểm nghẽn, có thể tối ưu thuật toán, giảm công việc lặp, tăng song song hóa phù hợp hoặc nâng năng lực xử lý.
- Nếu thiếu RAM, có thể giảm working set, tối ưu cache, giới hạn số tiến trình đồng thời hoặc bổ sung bộ nhớ.
- Nếu lưu trữ là điểm nghẽn, có thể tối ưu truy vấn, giảm I/O ngẫu nhiên, dùng cache, cải thiện thiết bị hoặc phân phối tải.
- Nếu mạng là điểm nghẽn, có thể giảm lượng dữ liệu truyền, nén phù hợp, cải thiện đường truyền, dùng cache gần người dùng hoặc điều phối QoS.

Không nên áp dụng một biện pháp trước khi đo xác nhận. Ví dụ, tăng số luồng có thể cải thiện thông lượng khi CPU còn dư nhưng làm tình trạng tranh chấp bộ nhớ hoặc khóa nghiêm trọng hơn.

## 10. Đo lường hiệu năng và sức khỏe tài nguyên

Giám sát tài nguyên giúp phân biệt vấn đề do thiếu dung lượng, do độ trễ, do tranh chấp hay do lỗi thiết bị. Một chỉ số đơn lẻ thường không đủ; cần kết hợp số liệu theo thời gian và liên hệ với trải nghiệm ứng dụng.

### Các nhóm chỉ số nên theo dõi

| Tài nguyên | Chỉ số gợi ý | Câu hỏi cần trả lời |
|---|---|---|
| CPU | Utilization, run queue, CPU time, context switch, throttling | CPU có đủ năng lực và có bị giới hạn bởi nhiệt/điện năng không? |
| Bộ nhớ | Used/available, working set, page fault, swap, cache hit | Tiến trình có đủ RAM và truy cập dữ liệu có hiệu quả không? |
| Lưu trữ | IOPS, throughput, latency, queue depth, lỗi thiết bị | Yêu cầu đọc/ghi có được phục vụ đúng hạn không? |
| Mạng | Link utilization, throughput, RTT, jitter, packet loss, error | Đường truyền có đủ dung lượng và ổn định không? |
| Ứng dụng | Request rate, response time, error rate, queue length | Người dùng có nhận được dịch vụ đúng thời gian và đúng kết quả không? |

### Trung bình, phân vị và đỉnh tải

Giá trị trung bình có thể che giấu những khoảng thời gian rất chậm. Với dịch vụ tương tác, nên xem thêm các phân vị như p50, p95 và p99 của thời gian phản hồi:

- p50 là mốc mà 50% yêu cầu hoàn thành trong hoặc trước thời gian đó.
- p95 là mốc mà 95% yêu cầu hoàn thành trong hoặc trước thời gian đó.
- p99 là mốc mà 99% yêu cầu hoàn thành trong hoặc trước thời gian đó.

Nếu p50 tốt nhưng p99 rất cao, một nhóm nhỏ yêu cầu đang chịu độ trễ lớn. Nguyên nhân có thể là truy vấn chậm, cache miss, hàng đợi, garbage collection, tranh chấp khóa hoặc một nút mạng có vấn đề.

### Đo đúng nơi và đúng khoảng thời gian

Khi đo tài nguyên, cần ghi rõ:

- Phạm vi đo là toàn máy, một tiến trình, một container hay một thiết bị?
- Khoảng thời gian lấy mẫu dài bao lâu?
- Đơn vị và cách tính của công cụ là gì?
- Chỉ số là trung bình, cực đại hay phân vị?
- Có sự kiện triển khai, sao lưu, cập nhật hoặc thay đổi tải trong cùng thời điểm không?

Một máy có thể có CPU trung bình thấp cả ngày nhưng bão hòa trong vài phút cao điểm. Nếu chỉ lấy mẫu thưa, đợt bão hòa có thể bị bỏ qua.

## 11. Mở rộng năng lực và phân bổ tải

Khi nhu cầu tăng, hệ thống có thể mở rộng tài nguyên theo hai hướng chính:

- **Mở rộng theo chiều dọc (vertical scaling):** tăng năng lực của một máy, ví dụ thêm CPU, RAM, SSD nhanh hơn hoặc giao diện mạng có tốc độ cao hơn.
- **Mở rộng theo chiều ngang (horizontal scaling):** thêm máy hoặc instance để chia tải và tăng tổng năng lực phục vụ.

Mở rộng theo chiều dọc thường đơn giản hơn về mặt ứng dụng nhưng bị giới hạn bởi khả năng của một máy và có thể tạo điểm lỗi tập trung. Mở rộng theo chiều ngang tăng khả năng phân phối tải và dự phòng, nhưng cần xử lý định tuyến, đồng bộ dữ liệu, trạng thái phiên, cân bằng tải và lỗi giữa các nút.

### Cân bằng tải

Load balancer phân phối yêu cầu đến nhiều máy hoặc tiến trình. Chính sách có thể dựa trên vòng tròn, số kết nối đang mở, trọng số năng lực, độ trễ hoặc thông tin sức khỏe. Cân bằng tải hiệu quả cần tính đến năng lực thực tế và các phụ thuộc dùng chung như cơ sở dữ liệu, cache hoặc liên kết mạng.

Nếu thêm nhiều máy ứng dụng nhưng tất cả cùng truy cập một cơ sở dữ liệu đã bão hòa, điểm nghẽn chỉ chuyển đến cơ sở dữ liệu. Mở rộng một lớp không tự động mở rộng các lớp còn lại.

### Dự phòng và khả năng phục hồi

Một tài nguyên quan trọng có thể được dự phòng bằng nhiều thiết bị, đường mạng hoặc bản sao dữ liệu. Dự phòng giúp hệ thống tiếp tục hoạt động khi một thành phần hỏng, nhưng cần cơ chế phát hiện lỗi, chuyển đổi, đồng bộ và kiểm thử.

Hai bản sao dữ liệu không tự động bảo đảm tính nhất quán. Nếu cả hai cùng nhận ghi mà không có quy tắc đồng bộ, dữ liệu có thể xung đột. Tương tự, hai đường mạng không tăng khả năng sẵn sàng nếu chúng cùng đi qua một thiết bị hoặc tuyến vật lý duy nhất dễ hỏng.

## 12. Tài nguyên trong máy ảo và container

Máy ảo và container giúp chia sẻ hạ tầng vật lý giữa nhiều môi trường chạy độc lập ở mức logic.

### Máy ảo

Hypervisor phân chia CPU, bộ nhớ, thiết bị và lưu trữ vật lý cho các máy ảo. Mỗi máy ảo có hệ điều hành khách và nhìn thấy một tập phần cứng ảo. Nhiều máy ảo có thể cùng tranh chấp CPU, RAM, băng thông lưu trữ và mạng trên máy chủ vật lý.

Nếu tổng lượng RAM cấp phát vượt khả năng vật lý, nền tảng có thể cần ballooning, swapping hoặc từ chối cấp phát tùy cấu hình. Overcommit cho phép tổng tài nguyên logic được cấp lớn hơn tài nguyên vật lý với giả định các máy ảo không dùng cực đại cùng lúc; khi giả định sai, hiệu năng có thể giảm mạnh.

### Container

Container thường chia sẻ nhân hệ điều hành của máy chủ nhưng được cách ly bằng namespace, cgroup và các cơ chế khác. Cgroup có thể giới hạn CPU, bộ nhớ và I/O; quota giúp giới hạn số tài nguyên mà một container được sử dụng.

Giới hạn quá chặt có thể khiến container bị throttling CPU hoặc bị hệ thống kết thúc khi vượt ngưỡng bộ nhớ. Giới hạn quá rộng có thể để một container ảnh hưởng đến các dịch vụ khác trên cùng máy chủ.

### Đo tài nguyên ở đúng lớp

Khi một ứng dụng chạy trong container hoặc máy ảo, cần xem cả số liệu bên trong môi trường khách lẫn số liệu ở host/hypervisor. Một container có thể báo CPU usage thấp theo cách tính riêng nhưng bị giới hạn bởi quota; một máy ảo có thể thấy CPU logic sẵn có nhưng phải chờ lịch CPU vật lý. Số liệu cần được diễn giải theo lớp đo và chính sách cấp phát.

## 13. Nguyên tắc sử dụng tài nguyên hiệu quả

- **Đo trước khi tối ưu:** xác định điểm nghẽn bằng số liệu và thời gian phản hồi, tránh nâng cấp theo cảm tính.
- **Phân bổ vừa đủ:** cấp tài nguyên theo nhu cầu thực tế và dự phòng cho tải tăng, nhưng tránh cấp phát lãng phí.
- **Tách biệt tải:** giới hạn tác vụ nền, sao lưu và batch để chúng không làm suy giảm dịch vụ tương tác.
- **Dùng cache có chủ đích:** giữ dữ liệu thường dùng gần nơi xử lý, đồng thời quản lý tính nhất quán và thời hạn cache.
- **Giảm I/O không cần thiết:** gom thao tác, dùng truy cập tuần tự khi phù hợp, tối ưu truy vấn và tránh đọc/ghi lặp.
- **Giảm truyền dữ liệu:** chỉ gửi dữ liệu cần thiết, dùng nén khi lợi ích lớn hơn chi phí CPU và độ trễ.
- **Thiết kế cho tải đỉnh:** đánh giá burst, số yêu cầu đồng thời và giới hạn hàng đợi, không chỉ nhìn lưu lượng trung bình.
- **Giới hạn và cách ly:** đặt quota, timeout, concurrency limit và quyền tối thiểu để một thành phần không chiếm toàn bộ tài nguyên.
- **Theo dõi độ tin cậy:** giám sát lỗi phần cứng, nhiệt độ, nguồn điện, tình trạng thiết bị và kết quả sao lưu/khôi phục.
- **Kiểm thử sau thay đổi:** xác nhận hiệu năng và độ ổn định sau nâng cấp, triển khai hoặc thay đổi cấu hình.

## 14. Những nhầm lẫn thường gặp

- **Cho rằng CPU utilization cao luôn là xấu:** cần xem thời gian phản hồi, hàng đợi và mục tiêu dịch vụ. CPU bận có thể là dấu hiệu đang khai thác tốt năng lực.
- **Đồng nhất số lõi với hiệu năng:** hiệu năng còn phụ thuộc IPC, xung nhịp, cache, bộ nhớ, kiến trúc và mức song song hóa.
- **Cho rằng RAM và lưu trữ giống nhau:** RAM phục vụ dữ liệu đang hoạt động với độ trễ thấp hơn; lưu trữ giữ dữ liệu lâu dài và thường chậm hơn.
- **Cho rằng nhiều RAM luôn giải quyết được ứng dụng chậm:** ứng dụng có thể bị giới hạn bởi CPU, băng thông bộ nhớ, lưu trữ, mạng hoặc khóa đồng bộ.
- **Đồng nhất IOPS với MB/s:** IOPS đo số thao tác mỗi giây; throughput đo lượng dữ liệu mỗi giây. Kích thước và kiểu truy cập quyết định quan hệ giữa chúng.
- **Cho rằng tốc độ mạng danh nghĩa là tốc độ ứng dụng:** overhead, chia sẻ, hàng đợi, mất gói và giới hạn máy chủ làm giảm goodput.
- **Cho rằng tăng bộ đệm luôn tốt:** bộ đệm lớn hấp thụ burst nhưng có thể làm thời gian chờ kéo dài nếu tải vượt khả năng phục vụ lâu dài.
- **Cho rằng RAID là sao lưu:** RAID hỗ trợ khả năng chịu lỗi thiết bị theo cấp cấu hình; nó không bảo vệ đầy đủ trước xóa nhầm, mã độc hoặc lỗi logic.
- **Cho rằng thêm máy chủ luôn tăng thông lượng:** phụ thuộc dùng chung như cơ sở dữ liệu, lưu trữ và mạng có thể trở thành điểm nghẽn mới.

## 15. Tự kiểm tra mức độ hiểu

Hãy thử phân tích các tình huống sau:

1. Một máy chủ có CPU 16 lõi nhưng ứng dụng vẫn phản hồi chậm. Những tài nguyên hoặc chỉ số nào cần kiểm tra tiếp?
2. Vì sao cache giúp giảm thời gian truy cập trung bình nhưng không bảo đảm mọi lần truy cập đều nhanh như nhau?
3. Phân biệt dung lượng RAM, băng thông bộ nhớ và độ trễ bộ nhớ.
4. Một ổ SSD có IOPS cao nhưng throughput thấp trong một phép đo. Những đặc điểm của tải nào có thể giải thích kết quả?
5. Vì sao lệnh ghi tệp thành công chưa chắc đồng nghĩa dữ liệu đã bền vững trên thiết bị?
6. Phân biệt throughput và latency của một kết nối mạng bằng ví dụ tải tệp và truy vấn tương tác.
7. Nếu tốc độ yêu cầu đến một hàng đợi liên tục lớn hơn tốc độ phục vụ, điều gì sẽ xảy ra?
8. Điều khiển luồng khác điều khiển tắc nghẽn như thế nào khi một ứng dụng truyền dữ liệu qua mạng?
9. Vì sao thêm máy chủ ứng dụng có thể không cải thiện hệ thống nếu cơ sở dữ liệu đã bão hòa?
10. Một container bị throttling CPU dù host còn nhiều năng lực. Cần kiểm tra giới hạn nào?

Nếu có thể xác định tài nguyên mà một yêu cầu sử dụng, phân biệt dung lượng với hiệu năng, đọc được các chỉ số chính và giải thích điểm nghẽn, bạn đã có nền tảng để phân tích sức khỏe của một hệ thống máy tính.

## Kết luận

Năng lực xử lý, bộ nhớ, lưu trữ và kết nối là bốn nhóm tài nguyên nền tảng giúp hệ thống thực hiện chương trình, giữ dữ liệu và trao đổi thông tin. Mỗi nhóm có dung lượng, độ trễ, thông lượng và giới hạn riêng; hiệu năng của ứng dụng phụ thuộc cách các tài nguyên phối hợp và cách hệ điều hành phân chia chúng giữa các tác vụ.

Khi nhiều yêu cầu cùng tranh chấp tài nguyên, hàng đợi và độ trễ có thể tăng; nếu nhu cầu vượt khả năng phục vụ kéo dài, hệ thống có thể bão hòa hoặc từ chối công việc. Việc đo đúng chỉ số, nhận diện điểm nghẽn, phân bổ hợp lý, cách ly tải và dự phòng giúp hệ thống sử dụng tài nguyên hiệu quả, ổn định và có khả năng mở rộng.
