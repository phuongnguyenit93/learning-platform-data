# Chi phí I/O, tính cục bộ và đánh đổi giữa khuếch đại đọc, ghi, dung lượng

## 1. Vì sao hiệu năng lưu trữ không chỉ phụ thuộc tốc độ thiết bị?

Một chương trình có thể yêu cầu đọc 2 KB dữ liệu nhưng hệ thống phải đọc cả một trang 16 KB, lần theo nhiều trang chỉ mục, hoặc kiểm tra nhiều vùng dữ liệu trước khi tìm được bản ghi cần thiết. Tương tự, một cập nhật logic 4 KB có thể khiến hệ quản trị dữ liệu ghi nhật ký, ghi trang dữ liệu và ghi lại các tệp dữ liệu trong quá trình hợp nhất. Lượng dữ liệu I/O thực tế vì thế có thể lớn hơn nhiều so với lượng dữ liệu ứng dụng yêu cầu.

**Chi phí I/O (I/O cost)** là tài nguyên và thời gian cần để di chuyển dữ liệu giữa các tầng lưu trữ và bộ nhớ. Chi phí này phụ thuộc vào số lần truy cập, kích thước dữ liệu, kiểu truy cập tuần tự hay ngẫu nhiên, độ trễ, băng thông, hàng đợi và khả năng tận dụng cache.

**Tính cục bộ (locality)** mô tả xu hướng chương trình truy cập lại dữ liệu gần đây hoặc dữ liệu nằm gần vùng vừa truy cập. Tính cục bộ tốt giúp cache hoạt động hiệu quả và giảm số lần phải đi xuống tầng lưu trữ chậm hơn.

Ba khái niệm khuếch đại thường dùng để đánh giá hệ thống lưu trữ là:

- **Read amplification (khuếch đại đọc):** lượng đọc vật lý hoặc số lần đọc nội bộ cần thiết để đáp ứng một lượng đọc logic.
- **Write amplification (khuếch đại ghi):** lượng ghi ở tầng dưới so với lượng dữ liệu ứng dụng thực sự thay đổi.
- **Space amplification (khuếch đại dung lượng):** dung lượng vật lý cần dùng so với dung lượng dữ liệu logic còn hiệu lực.

Ba đại lượng này có thể đánh đổi với nhau. Một thiết kế giảm số lần đọc có thể phải ghi thêm dữ liệu hoặc giữ thêm bản sao; một thiết kế ghi rất hiệu quả có thể cần nhiều lượt đọc hơn để tìm dữ liệu. Vì vậy, không có cấu trúc lưu trữ tối ưu cho mọi loại workload.

Trong môn **Computer Science System Foundations**, chủ đề này kết nối bộ nhớ, hệ thống tệp, thiết bị lưu trữ, cấu trúc dữ liệu và hệ quản trị cơ sở dữ liệu. Nó giúp giải thích vì sao thiết kế chỉ mục, bố trí dữ liệu, cache và cơ chế compaction ảnh hưởng trực tiếp đến hiệu năng cũng như chi phí vận hành.

## 2. Đường đi của một yêu cầu I/O

Một yêu cầu đọc hoặc ghi thường đi qua nhiều tầng. Tùy hệ điều hành, hệ quản trị dữ liệu và cấu hình, một số tầng có thể được bỏ qua hoặc kết hợp.

~~~mermaid
flowchart TD
    APP["Ứng dụng / truy vấn"]
    DB["Buffer pool hoặc page cache của DB"]
    OS["Page cache và filesystem"]
    BLK["Block layer và hàng đợi I/O"]
    CTRL["Bộ điều khiển / thiết bị"]
    MEDIA["SSD, HDD hoặc storage từ xa"]

    APP --> DB --> OS --> BLK --> CTRL --> MEDIA
    MEDIA --> CTRL --> BLK --> OS --> DB --> APP
~~~

Khi đọc, hệ thống có thể tìm thấy dữ liệu trong cache của ứng dụng, buffer pool của cơ sở dữ liệu hoặc page cache của hệ điều hành. Nếu cache miss, yêu cầu mới cần đi xuống tầng thấp hơn. Khi ghi, dữ liệu có thể được giữ tạm trong bộ nhớ, ghi vào write-ahead log (WAL), sau đó ghi xuống trang dữ liệu hoặc được hợp nhất vào các tệp lưu trữ.

Một lần gọi đọc ở tầng ứng dụng vì thế không nhất thiết tương ứng một lần đọc thiết bị. Một lần ghi logic cũng không nhất thiết tương ứng một lần ghi vật lý. Khi phân tích hiệu năng, cần xác định đang đo ở tầng nào.

Ví dụ, cơ sở dữ liệu báo đã đọc 100 trang từ buffer pool không có nghĩa ổ SSD đã đọc 100 trang. Một phần hoặc toàn bộ trang có thể đã nằm trong RAM. Ngược lại, bộ điều khiển SSD có thể thực hiện thêm thao tác nội bộ mà hệ điều hành không nhìn thấy trực tiếp.

## 3. Các thành phần của chi phí I/O

Có thể phân tích thời gian một yêu cầu I/O thành các thành phần khái quát:

\[
T_{\text{I/O}} =
T_{\text{queue}} + T_{\text{service}} + T_{\text{transfer}}
\]

Trong đó:

- \(T_{\text{queue}}\): thời gian yêu cầu chờ đến lượt được xử lý.
- \(T_{\text{service}}\): thời gian thiết bị hoặc tầng lưu trữ xử lý yêu cầu.
- \(T_{\text{transfer}}\): thời gian truyền dữ liệu, phụ thuộc kích thước và băng thông.

Đây là mô hình đơn giản để suy nghĩ về độ trễ. Hệ thống thật có thể có các giai đoạn xử lý chồng lấp, nhiều hàng đợi và nhiều tầng cache.

### 3.1. Độ trễ, IOPS và băng thông

Ba chỉ số thường được dùng:

| Chỉ số | Ý nghĩa | Phù hợp để quan sát |
|---|---|---|
| Latency | Thời gian hoàn tất một yêu cầu | Trải nghiệm của một truy vấn hoặc thao tác |
| IOPS | Số thao tác I/O mỗi giây | Workload nhiều yêu cầu nhỏ, thường ngẫu nhiên |
| Throughput | Lượng byte truyền mỗi giây | Workload đọc/ghi các khối lớn hoặc tuần tự |

Thiết bị có throughput cao chưa chắc xử lý tốt workload gồm nhiều yêu cầu nhỏ ngẫu nhiên. Tương tự, IOPS cao không đảm bảo độ trễ thấp khi hàng đợi quá sâu hoặc thiết bị bị quá tải.

Độ trễ nên được xem ở nhiều phân vị. p50 mô tả mức trung vị; p95 và p99 cho thấy trải nghiệm của nhóm yêu cầu chậm. Một hệ thống có p50 thấp nhưng p99 rất cao có thể gặp vấn đề hàng đợi, tranh chấp hoặc garbage collection.

### 3.2. Truy cập tuần tự và truy cập ngẫu nhiên

- **Tuần tự (sequential):** đọc hoặc ghi các vùng dữ liệu liền kề theo thứ tự. Thiết bị và hệ thống thường có thể gom thao tác và tận dụng băng thông.
- **Ngẫu nhiên (random):** truy cập các vị trí phân tán. Hệ thống có thể phải phát nhiều yêu cầu nhỏ và chịu chi phí định vị hoặc xử lý từng yêu cầu.

Trên HDD, truy cập ngẫu nhiên thường tốn kém do đầu đọc phải di chuyển đến vị trí khác và chờ đĩa quay đến đúng vùng. Trên SSD, không có đầu đọc cơ học nên truy cập ngẫu nhiên thường ít bất lợi hơn, nhưng vẫn chịu giới hạn IOPS, độ trễ controller, hàng đợi, ánh xạ flash và garbage collection.

Vì vậy, chuyển workload từ nhiều lần đọc ngẫu nhiên nhỏ sang đọc theo cụm hoặc tuần tự thường cải thiện hiệu năng, đặc biệt khi dữ liệu lớn hơn cache.

## 4. Tính cục bộ của dữ liệu

Tính cục bộ giúp hệ thống dự đoán dữ liệu nào có khả năng được dùng tiếp theo và giữ dữ liệu đó ở tầng nhanh hơn.

### 4.1. Tính cục bộ theo thời gian (temporal locality)

Một dữ liệu vừa được truy cập có khả năng được truy cập lại trong tương lai gần.

Ví dụ:

- Một bản ghi tài khoản được đọc nhiều lần trong một phiên làm việc.
- Trang chỉ mục gốc của B+ tree được dùng trong rất nhiều truy vấn.
- Một cấu hình hoặc bảng tra cứu nhỏ được nhiều luồng sử dụng.

Cache tận dụng temporal locality bằng cách giữ dữ liệu đã truy cập trong RAM. Nếu dữ liệu được dùng lại trước khi bị thay thế, hệ thống tránh được một lần đọc ở tầng chậm hơn.

### 4.2. Tính cục bộ theo không gian (spatial locality)

Khi một vị trí được truy cập, các vị trí gần nó cũng có khả năng được truy cập.

Ví dụ:

- Đọc một bản ghi thường cần thêm các trường nằm cùng trang.
- Quét một dải khóa thường truy cập các trang dữ liệu liên tiếp.
- Một luồng xử lý ảnh đọc các pixel cạnh nhau trong vùng nhớ liên tục.

Filesystem và thiết bị thường truyền dữ liệu theo block hoặc page có kích thước lớn hơn dữ liệu ứng dụng yêu cầu. Spatial locality giúp phần dữ liệu đọc thêm không bị lãng phí nếu chương trình sớm sử dụng các byte lân cận.

### 4.3. Tính cục bộ tuần tự

Sequential locality là dạng truy cập theo thứ tự ổn định, thường được xem như một trường hợp dễ tận dụng của spatial locality. Khi đọc các bản ghi theo thứ tự khóa hoặc ghi các segment tuần tự, hệ thống có thể gom nhiều thao tác thành các lần I/O lớn hơn.

### 4.4. Locality kém gây ra điều gì?

Nếu chương trình liên tục nhảy giữa các vùng dữ liệu lớn, cache có thể bị thay thế trước khi dữ liệu được dùng lại. Hệ thống phải đọc nhiều trang, phát sinh nhiều I/O nhỏ hoặc gây tranh chấp bộ nhớ.

Ví dụ, quét một bảng rất lớn theo thứ tự ngẫu nhiên có thể tạo nhiều cache miss. Nếu cùng truy vấn đó có thể đọc dữ liệu theo thứ tự khóa hoặc theo cụm trang, số lần truy cập vật lý có thể giảm đáng kể.

## 5. Đơn vị I/O: byte logic, page và block

Ứng dụng có thể yêu cầu một trường chỉ vài byte, nhưng cơ sở dữ liệu thường quản lý dữ liệu theo **page**. Hệ điều hành và thiết bị lưu trữ lại có thể dùng các đơn vị block hoặc sector khác nhau.

Ví dụ:

- Ứng dụng cần một trường dài 100 byte.
- Bản ghi nằm trong page cơ sở dữ liệu 16 KiB.
- Page chưa có trong buffer pool nên toàn bộ page được đọc từ tầng dưới.
- Một phần dữ liệu của page có thể được sử dụng bởi các truy vấn tiếp theo.

Đọc 16 KiB để trả về 100 byte không nhất thiết là lãng phí: nếu các bản ghi lân cận được truy cập tiếp, spatial locality giúp tận dụng phần dữ liệu đã đọc. Nhưng nếu chỉ dùng 100 byte rồi không bao giờ quay lại page đó, lượng đọc dư có thể làm tăng read amplification.

Kích thước page là một lựa chọn thiết kế:

- Page lớn giảm số lượng page và có thể giúp quét tuần tự.
- Page lớn có thể làm tăng lượng dữ liệu đọc/ghi dư khi truy cập ngẫu nhiên một bản ghi nhỏ.
- Page nhỏ giảm lượng dữ liệu không cần thiết cho một lần truy cập nhưng có thể tăng số page, metadata và chi phí quản lý chỉ mục.

Không có kích thước page tốt nhất cho mọi workload; cần xét kích thước bản ghi, độ rộng truy vấn, cache và kiểu truy cập.

## 6. Read amplification — khuếch đại đọc

Read amplification mô tả lượng công việc đọc ở tầng dưới cần thiết để phục vụ một lượng đọc logic ở tầng trên.

Một cách định nghĩa theo byte:

\[
RA = \frac{\text{Số byte đọc ở tầng đang đo}}
          {\text{Số byte dữ liệu logic được yêu cầu}}
\]

Có thể đo theo số lần đọc hoặc số page thay vì byte, nhưng phải nêu rõ đơn vị và ranh giới đo. Trong một số tài liệu về cấu trúc dữ liệu, read amplification còn được mô tả là số vị trí hoặc tệp cần kiểm tra cho một truy vấn. Những cách đo này liên quan nhưng không hoàn toàn đồng nhất.

Ví dụ, một truy vấn yêu cầu 2 KiB dữ liệu nhưng hệ thống phải đọc 4 page, mỗi page 16 KiB:

\[
RA = \frac{4 \times 16\text{ KiB}}{2\text{ KiB}} = 32
\]

Theo cách đo byte này, read amplification là 32 lần. Nếu các page đã nằm trong cache thì số byte đọc từ thiết bị có thể thấp hơn; khi đó cần phân biệt read amplification ở tầng cơ sở dữ liệu với lượng đọc vật lý ở thiết bị.

### 6.1. Nguồn tạo read amplification

- Page lớn hơn lượng dữ liệu thực sự cần.
- Truy vấn thiếu chỉ mục phù hợp và phải quét nhiều page.
- Chỉ mục cần lần theo nhiều tầng hoặc truy cập dữ liệu ở nhiều vị trí.
- Dữ liệu được chia thành nhiều segment, run hoặc partition phải kiểm tra.
- Bản ghi bị phân mảnh hoặc bố trí xa nhau.
- Cache miss khiến cùng dữ liệu phải được đọc lại từ tầng chậm.

### 6.2. Giảm read amplification

- Tạo chỉ mục phù hợp với điều kiện lọc và thứ tự truy vấn.
- Sắp xếp hoặc clustering dữ liệu theo khóa truy cập thường dùng.
- Dùng covering index khi có lợi để tránh đọc thêm page dữ liệu.
- Giữ dữ liệu nóng trong buffer pool hoặc cache.
- Gom truy vấn và đọc theo dải thay vì phát nhiều lần đọc ngẫu nhiên.
- Dùng Bloom filter hoặc metadata để loại bỏ nhanh các vùng chắc chắn không chứa khóa cần tìm.

Chỉ mục có thể giảm lượng dữ liệu phải đọc cho truy vấn nhưng làm tăng dung lượng và chi phí ghi. Covering index có thể tránh một lần truy cập bảng chính, nhưng mỗi lần cập nhật bản ghi có thể phải cập nhật thêm chỉ mục.

## 7. Write amplification — khuếch đại ghi

Write amplification là tỷ lệ giữa lượng byte được ghi ở một tầng lưu trữ và lượng byte logic mà ứng dụng thay đổi.

\[
WA = \frac{\text{Số byte ghi xuống tầng đang đo}}
          {\text{Số byte cập nhật logic}}
\]

Nếu ứng dụng thay đổi 10 MiB dữ liệu nhưng cơ sở dữ liệu phát ra 40 MiB ghi xuống block device, write amplification ở ranh giới đó là:

\[
WA_{\text{engine}} = \frac{40}{10}=4
\]

Tức hệ thống ghi 4 byte ở tầng block cho mỗi byte thay đổi logic.

### 7.1. Vì sao một cập nhật tạo ra nhiều lần ghi?

- **Write-ahead log (WAL):** ghi nhật ký để có thể phục hồi sau sự cố trước khi trang dữ liệu được ghi về vị trí chính.
- **Page write:** cập nhật một trường có thể khiến toàn bộ page chứa bản ghi phải được ghi lại.
- **Index maintenance:** thay đổi bản ghi có thể làm thay đổi một hoặc nhiều chỉ mục.
- **Page split:** trang chỉ mục đầy có thể phải tách, di chuyển hoặc ghi thêm trang.
- **Compaction:** các cấu trúc lưu trữ có thể ghi lại dữ liệu cũ và mới để tạo các vùng dữ liệu gọn hơn.
- **Garbage collection của SSD:** thiết bị có thể phải sao chép các trang flash còn hiệu lực trước khi xóa một erase block và tái sử dụng.

### 7.2. Ghi theo page và WAL

Trong một hệ quản trị dữ liệu dùng B+ tree, cập nhật một bản ghi có thể làm thay đổi page dữ liệu và page chỉ mục. WAL được ghi trước để đảm bảo khả năng phục hồi; các page dữ liệu có thể được ghi xuống sau theo cơ chế checkpoint.

WAL tăng lượng ghi nhưng đem lại độ bền và khả năng phục hồi. Tắt hoặc giảm cơ chế ghi bền vững có thể làm mất dữ liệu đã xác nhận khi mất điện hoặc hệ thống crash. Vì vậy, không nên giảm write amplification bằng cách bỏ qua cam kết durability nếu ứng dụng yêu cầu dữ liệu đã commit phải tồn tại sau sự cố.

### 7.3. Ghi và compaction trong LSM-tree

LSM-tree thường ghi dữ liệu mới vào memtable trong RAM, sau đó flush thành các tệp SSTable bất biến. Khi có nhiều SSTable, hệ thống hợp nhất chúng theo các tầng hoặc vùng.

Một bản ghi có thể được ghi nhiều lần trong các lượt compaction. Cơ chế này giúp gom dữ liệu thành các run có thứ tự, cải thiện ghi tuần tự và kiểm soát kích thước cấu trúc, nhưng làm tăng write amplification.

### 7.4. Write amplification ở tầng SSD

SSD lưu dữ liệu trong NAND flash. Flash thường ghi theo page nhưng xóa theo erase block lớn hơn. Khi một số page trong block bị thay thế, thiết bị có thể phải đọc và sao chép các page còn hiệu lực sang block khác rồi mới xóa block cũ.

Do đó, số byte NAND thực sự ghi có thể lớn hơn số byte host gửi tới SSD. Cần phân biệt:

- Write amplification của database engine: byte engine ghi xuống hệ điều hành hoặc block device so với byte logic.
- Write amplification của thiết bị: byte NAND ghi bên trong SSD so với byte host gửi tới thiết bị.

Nếu đo cùng một workload và ranh giới phù hợp, hai hệ số có thể nhân để ước lượng khuếch đại tổng thể. Không cộng lẫn các bộ đếm ở nhiều tầng nếu chúng đếm trùng cùng một thao tác.

## 8. Space amplification — khuếch đại dung lượng

Space amplification so sánh dung lượng vật lý mà hệ thống chiếm dụng với dung lượng dữ liệu logic còn hiệu lực.

\[
SA = \frac{\text{Dung lượng vật lý được sử dụng}}
          {\text{Dung lượng dữ liệu logic còn hiệu lực}}
\]

Nếu dữ liệu logic hiện có là 100 GiB nhưng các tệp dữ liệu, chỉ mục, metadata và vùng lưu trữ tạm chiếm 130 GiB:

\[
SA = \frac{130}{100}=1{,}3
\]

Hệ thống có space amplification 1,3 lần theo phạm vi đo đã chọn.

Trong thực tế, cần xác định rõ dung lượng vật lý có tính những thành phần nào. Một số phép đo chỉ tính dữ liệu của storage engine; phép đo khác có thể bao gồm chỉ mục, WAL, bản sao dự phòng, dữ liệu đã xóa nhưng chưa thu hồi và khoảng trống chưa dùng trong page.

### 8.1. Nguồn tạo space amplification

- Page hoặc block còn khoảng trống để dành chỗ cho cập nhật.
- Chỉ mục và metadata bổ sung.
- Bản ghi cũ hoặc phiên bản cũ chưa được dọn.
- SSTable chồng lấn trong các tầng của LSM-tree.
- Phân mảnh trong tệp hoặc hệ thống tệp.
- WAL, snapshot, checkpoint hoặc bản sao dữ liệu còn được giữ.
- Dữ liệu dự phòng hoặc replication.

Replication thường là chi phí dự phòng và tính sẵn sàng ở cấp hệ thống. Có thể đưa nó vào tỷ lệ dung lượng toàn hệ thống, nhưng nên tách khỏi space amplification nội bộ của một storage engine để so sánh công bằng.

### 8.2. Giảm space amplification

- Nén dữ liệu và chỉ mục.
- Xóa hoặc hết hạn dữ liệu theo chính sách retention.
- Compaction hoặc vacuum để thu hồi phiên bản cũ.
- Điều chỉnh fill factor hoặc kích thước page phù hợp.
- Giảm số chỉ mục ít được sử dụng.
- Loại bỏ snapshot hoặc bản sao hết thời hạn theo chính sách.

Nén có thể giảm dung lượng và byte I/O, nhưng tốn CPU khi nén/giải nén. Compaction thu hồi dữ liệu cũ nhưng có thể tiêu tốn I/O và làm tăng write amplification trong thời gian thực hiện.

## 9. Ba loại amplification và sự đánh đổi

Ba đại lượng cần được xem cùng nhau:

| Đại lượng | Câu hỏi | Nếu quá cao |
|---|---|---|
| Read amplification | Cần đọc bao nhiêu dữ liệu để trả lời một yêu cầu? | Truy vấn chậm, nhiều I/O, tốn băng thông và cache |
| Write amplification | Phải ghi bao nhiêu dữ liệu cho mỗi cập nhật logic? | Tăng độ trễ ghi, băng thông ghi và hao mòn SSD |
| Space amplification | Cần bao nhiêu dung lượng để giữ dữ liệu logic? | Tốn dung lượng, cache kém hiệu quả, tăng chi phí lưu trữ |

Giảm một đại lượng thường có thể làm tăng một hoặc hai đại lượng khác:

- Giữ thêm bản sao hoặc chỉ mục có thể giảm read amplification nhưng tăng space amplification và write amplification.
- Ghi dữ liệu theo dạng append-only có thể giảm chi phí ghi ngẫu nhiên, nhưng cần compaction và có thể tăng read/space amplification.
- Compaction mạnh có thể giảm số run cần đọc và thu hồi dung lượng, nhưng làm tăng lượng ghi.
- Nén giảm dung lượng và byte truyền, nhưng tăng CPU và đôi khi khiến việc truy cập ngẫu nhiên khó hơn.
- Page lớn có thể cải thiện quét tuần tự nhưng làm tăng lượng đọc dư cho truy vấn nhỏ.

Mục tiêu thiết kế không phải làm mọi hệ số bằng 1 trong mọi điều kiện. Mục tiêu là tối ưu tổng chi phí theo workload, yêu cầu độ trễ, độ bền, dung lượng và ngân sách phần cứng.

## 10. B+ tree và LSM-tree: hai cách đánh đổi điển hình

B+ tree và LSM-tree là hai cấu trúc phổ biến trong hệ quản trị dữ liệu. Chúng tổ chức dữ liệu và xử lý đọc/ghi theo cách khác nhau.

### 10.1. B+ tree

B+ tree giữ các khóa có thứ tự trong các page. Trang trong (internal page) dẫn đường tìm kiếm; trang lá chứa khóa và con trỏ hoặc dữ liệu. Các trang lá thường được liên kết để hỗ trợ range scan.

~~~mermaid
flowchart TD
    R["Root page"]
    A["Internal page"]
    B["Internal page"]
    L1["Leaf page 1"]
    L2["Leaf page 2"]
    L3["Leaf page 3"]
    R --> A
    R --> B
    A --> L1
    A --> L2
    B --> L3
~~~

Với cây cân bằng, truy vấn theo khóa cần đi qua một số mức page, thường tăng theo logarit số page. Buffer pool có thể giữ các trang gốc và trang trong thường xuyên dùng, nên số lần đọc thiết bị cho truy vấn nóng có thể thấp.

Cập nhật tại chỗ (in-place update) có thể ghi lại page chứa bản ghi. Khi page đầy, B+ tree có thể cần split và cập nhật các page liên quan. WAL thường được dùng để phục hồi thay đổi.

Đặc điểm điển hình:

- Đọc theo khóa và range scan có cấu trúc rõ.
- Có thể tận dụng cache cho các trang trên đường đi.
- Cập nhật có thể tạo ghi ngẫu nhiên và page split.
- Chỉ mục phụ làm tăng dung lượng và chi phí duy trì khi ghi.

### 10.2. LSM-tree

LSM-tree gom các thay đổi trong bộ nhớ rồi ghi thành các tệp SSTable bất biến, thường được sắp xếp theo khóa. Các tệp được tổ chức thành nhiều mức hoặc tầng và được hợp nhất bằng compaction.

~~~mermaid
flowchart TD
    W["Write request"]
    M["Memtable trong RAM"]
    L0["SSTable / Level 0"]
    L1["Level 1"]
    L2["Level 2"]
    W --> M -->|"flush"| L0
    L0 -->|"compaction"| L1
    L1 -->|"compaction"| L2
~~~

Ghi vào memtable nhanh và flush thành tệp tuần tự giúp tránh nhiều lần ghi ngẫu nhiên nhỏ. Tuy nhiên, một khóa có thể tồn tại trong nhiều run cho đến khi compaction hợp nhất chúng. Truy vấn có thể phải kiểm tra nhiều nơi, tạo read amplification.

Bloom filter có thể giúp xác định một SSTable chắc chắn không chứa khóa cần tìm, từ đó tránh một số lần đọc không cần thiết. Bloom filter có thể trả lời “có thể có” dù khóa không tồn tại (false positive), nhưng không được trả lời “không có” nếu khóa thực sự tồn tại (không có false negative trong điều kiện hoạt động đúng). Nhờ vậy, nó giảm các lần mở SSTable không chứa khóa; khi filter báo “có thể có”, engine vẫn phải kiểm tra dữ liệu thật.

### 10.3. So sánh tổng quát

| Khía cạnh | B+ tree | LSM-tree |
|---|---|---|
| Ghi | Cập nhật page, WAL, có thể split | Ghi vào memtable, flush và compaction |
| Đọc điểm | Đi theo đường page của cây | Có thể kiểm tra nhiều run/level |
| Range scan | Tốt khi leaf page có thứ tự | Tốt khi merge các run theo khóa, chi phí phụ thuộc số run |
| Read amplification | Thường ổn định theo chiều cao cây và cache | Có thể tăng theo số run/level |
| Write amplification | Page rewrite, index maintenance, WAL | Compaction có thể ghi lại dữ liệu nhiều lần |
| Space amplification | Khoảng trống page, chỉ mục, fragmentation | Phiên bản cũ và các run chờ compaction |
| Workload thường phù hợp | Đọc theo khóa, cập nhật và truy vấn hỗn hợp | Ghi nhiều, dữ liệu đến liên tục, chấp nhận compaction |

Đây là so sánh khái quát. Kết quả thực tế phụ thuộc implementation, kích thước dữ liệu, cấu hình cache, mức compaction, độ rộng bản ghi và tỷ lệ đọc/ghi.

## 11. Compaction: giảm đọc và dung lượng bằng cách ghi thêm

Compaction là quá trình hợp nhất hoặc sắp xếp lại các vùng dữ liệu. Trong LSM-tree, compaction thường đọc các SSTable đầu vào, loại bỏ phiên bản đã lỗi thời theo quy tắc MVCC/retention và ghi ra SSTable mới.

Compaction có thể:

- Giảm số run mà truy vấn phải kiểm tra, giảm read amplification.
- Loại bỏ bản ghi cũ hoặc tombstone đã đủ điều kiện thu hồi.
- Giảm space amplification.
- Tạo các tệp có thứ tự và vùng khóa rõ ràng hơn.

Nhưng compaction cũng cần đọc và ghi một lượng dữ liệu lớn. Nếu chạy đồng thời với workload ứng dụng, nó có thể tranh chấp băng thông, tăng queue depth và làm tăng tail latency.

### 11.1. Leveled và tiered compaction

Hai chiến lược phổ biến có xu hướng đánh đổi khác nhau:

- **Leveled compaction:** các tầng thường được tổ chức sao cho phạm vi khóa ở một tầng ít chồng lấn hơn. Truy vấn điểm có thể cần kiểm tra ít tệp hơn, nhưng dữ liệu có thể bị ghi lại qua nhiều lượt hợp nhất.
- **Tiered compaction:** giữ nhiều run ở cùng tầng và hợp nhất ít thường xuyên hơn. Nó có thể giảm lượng ghi do compaction, nhưng truy vấn có thể phải kiểm tra nhiều run hơn và cần thêm dung lượng tạm.

| Chiến lược | Xu hướng read amplification | Xu hướng write amplification | Xu hướng space amplification |
|---|---|---|---|
| Leveled | Thấp hơn | Cao hơn | Thường thấp hơn sau compaction |
| Tiered | Cao hơn do nhiều run | Thấp hơn | Có thể cao hơn trong thời gian giữ nhiều run |

Đây là xu hướng, không phải bảo đảm tuyệt đối cho mọi implementation. Các hệ thống có nhiều biến thể và chính sách compaction khác nhau.

### 11.2. Khi compaction không theo kịp

Nếu tốc độ ghi mới vượt khả năng compaction trong thời gian dài, số run và dữ liệu chờ hợp nhất có thể tăng. Hệ thống có thể:

- Tốn thêm dung lượng tạm.
- Phải kiểm tra nhiều SSTable hơn khi đọc.
- Tăng read amplification.
- Đạt ngưỡng write stall hoặc hạn chế ghi để bảo vệ hệ thống.
- Tăng độ trễ do compaction tranh chấp tài nguyên.

Do đó, cần theo dõi tốc độ tạo dữ liệu mới so với tốc độ compaction, không chỉ theo dõi dung lượng cuối cùng.

## 12. Cache và locality giúp giảm I/O vật lý

Cache lưu bản sao dữ liệu ở tầng nhanh hơn. Khi truy vấn cần dữ liệu đã có trong cache, hệ thống tránh được I/O ở tầng thấp hơn.

Một số tầng cache thường gặp:

- CPU cache: giữ cache line gần lõi CPU.
- Page cache của hệ điều hành: giữ các page của file trong RAM.
- Buffer pool của cơ sở dữ liệu: giữ page dữ liệu và chỉ mục.
- Cache ứng dụng: giữ kết quả hoặc đối tượng thường được truy cập.

Cache hiệu quả khi workload có temporal hoặc spatial locality. Nếu tập dữ liệu nóng vừa với cache, tỷ lệ cache hit có thể cao. Nếu tập dữ liệu truy cập ngẫu nhiên lớn hơn cache, cache miss tăng và hệ thống phải đọc từ storage thường xuyên hơn.

### 12.1. Cache không xóa read amplification ở mọi tầng

Một truy vấn có thể có read amplification cao trong storage engine nhưng không tạo nhiều I/O vật lý vì phần lớn dữ liệu đã nằm trong RAM. Ngược lại, cache miss có thể khiến các lần đọc nội bộ trở thành I/O thiết bị.

Vì vậy, cần phân biệt:

- Logical read amplification ở tầng engine.
- Cache hit/miss ở buffer pool hoặc page cache.
- Physical bytes và IOPS thực sự phát tới thiết bị.

Không thể kết luận cấu trúc dữ liệu có read amplification thấp chỉ từ việc ổ đĩa ít đọc trong một bài benchmark có cache nóng.

### 12.2. Tổ chức dữ liệu để tận dụng locality

- Sắp xếp dữ liệu theo khóa thường dùng cho range scan.
- Đặt các trường thường được đọc cùng nhau gần nhau.
- Dùng partitioning để giới hạn vùng dữ liệu cần quét.
- Tránh truy cập ngẫu nhiên quá nhiều khi có thể gom thành batch.
- Chọn kích thước page và batch phù hợp.
- Dùng cache theo working set thực tế, có chính sách loại bỏ phù hợp.

Row store thường thuận tiện khi truy vấn lấy nhiều cột của một số ít bản ghi. Column store có thể giảm lượng byte đọc khi phân tích chỉ cần một vài cột trên nhiều bản ghi. Tuy nhiên, bố trí theo cột có thể làm thao tác cập nhật một bản ghi phức tạp hơn hoặc cần tổ chức thêm dữ liệu; lựa chọn phụ thuộc workload.

## 13. Chỉ mục: giảm đọc nhưng làm tăng chi phí ghi và dung lượng

Chỉ mục là cấu trúc phụ giúp tìm dữ liệu mà không cần quét toàn bộ bảng. Một truy vấn lọc theo cột có chỉ mục phù hợp có thể đọc một số ít page thay vì hàng nghìn page.

Tuy nhiên, mỗi chỉ mục có chi phí:

- Dung lượng để lưu khóa và con trỏ hoặc dữ liệu kèm theo.
- I/O để tạo và cập nhật chỉ mục.
- Bộ nhớ cache để giữ các page chỉ mục nóng.
- Chi phí duy trì khi thêm, xóa hoặc sửa bản ghi.

Một chỉ mục phụ có thể giảm read amplification của truy vấn đọc nhưng tăng write amplification của workload cập nhật và space amplification của toàn cơ sở dữ liệu.

### 13.1. Covering index

Covering index chứa đủ các trường mà một truy vấn cần trả về. Khi đó, engine có thể lấy kết quả ngay từ chỉ mục mà không phải đọc page của bảng chính.

Ví dụ, truy vấn cần mã khách hàng và trạng thái đơn hàng có thể được phục vụ từ chỉ mục gồm hai trường đó. Đổi lại, chỉ mục lớn hơn và cần cập nhật khi các trường liên quan thay đổi.

### 13.2. Chọn chỉ mục theo workload

Không nên tạo chỉ mục chỉ vì một cột thỉnh thoảng xuất hiện trong điều kiện lọc. Hãy xem tần suất truy vấn, độ chọn lọc, kích thước dữ liệu, chi phí cập nhật và khả năng dùng chung một chỉ mục cho nhiều truy vấn.

Một chỉ mục ít được dùng có thể làm tăng dung lượng, cache pressure và write amplification mà không đem lại lợi ích đáng kể.

## 14. Ví dụ định lượng về ba loại amplification

Giả sử một dịch vụ xử lý một đợt cập nhật dữ liệu:

- Ứng dụng thay đổi 10 MiB dữ liệu logic.
- Storage engine phát 40 MiB ghi xuống block device.
- SSD báo 60 MiB dữ liệu NAND được ghi bên trong.
- Dữ liệu logic còn hiệu lực chiếm 100 GiB.
- Các page, chỉ mục, metadata và dữ liệu chờ thu hồi đang chiếm 130 GiB.

Ta có:

\[
WA_{\text{engine}} = \frac{40}{10}=4
\]

\[
WA_{\text{device}} = \frac{60}{40}=1{,}5
\]

Nếu hai phép đo cùng workload, cùng khoảng thời gian và ranh giới khớp nhau, hệ số ghi tổng hợp xấp xỉ:

\[
WA_{\text{total}} = 4 \times 1{,}5 = 6
\]

Tức 10 MiB cập nhật logic dẫn đến khoảng 60 MiB ghi NAND.

Space amplification là:

\[
SA = \frac{130}{100}=1{,}3
\]

Nếu một truy vấn yêu cầu 2 KiB nhưng storage engine đọc 64 KiB page từ tầng được đo, read amplification theo byte là:

\[
RA = \frac{64}{2}=32
\]

Các con số trên minh họa cách tính, không phải giá trị mặc định của một loại database hay SSD. Khi đo thực tế, phải thống nhất đơn vị, tầng đo, thời gian quan sát và cách tính dữ liệu logic.

## 15. Đánh giá theo loại workload

Một hệ thống có thể tối ưu khác nhau tùy ứng dụng đọc nhiều, ghi nhiều hay phân tích theo lô.

| Workload | Mục tiêu thường ưu tiên | Hướng thiết kế có thể cân nhắc |
|---|---|---|
| Đọc điểm nhiều, ít cập nhật | Read amplification và latency thấp | Chỉ mục phù hợp, cache, Bloom filter, bố trí dữ liệu theo khóa |
| Ghi liên tục, đọc theo khóa vừa phải | Write amplification và throughput ghi | Append/LSM, batch, group commit, compaction có kiểm soát |
| Quét phân tích khối lượng lớn | Throughput và sequential locality | Column store, partition pruning, scan theo block lớn |
| Dữ liệu nhỏ, truy cập lặp lại | Cache hit cao | Giữ working set trong RAM, giảm round trip |
| Dữ liệu lớn, ngân sách lưu trữ chặt | Space amplification thấp | Compression, retention, vacuum/compaction, rà soát chỉ mục |
| Giao dịch cần durability cao | Độ bền và latency commit ổn định | WAL, fsync phù hợp, group commit, thiết bị có bảo vệ mất điện nếu yêu cầu |

Một lựa chọn có thể phù hợp với workload này nhưng không phù hợp workload khác. Ví dụ, append-only và compaction phù hợp với luồng ghi lớn nhưng có thể không lý tưởng cho truy vấn điểm có yêu cầu độ trễ rất thấp nếu có quá nhiều run.

## 16. Cách đo và chẩn đoán

Để chẩn đoán amplification, trước tiên phải xác định ranh giới đo. So sánh số byte ứng dụng yêu cầu với byte engine đọc là một phép đo; so sánh byte engine ghi với byte host gửi tới SSD là phép đo khác.

Một quy trình thực tế:

1. **Mô tả workload:** tỷ lệ đọc/ghi, kích thước bản ghi, kích thước truy vấn, số thao tác mỗi giây và mức độ ngẫu nhiên.
2. **Xác định working set:** tổng dữ liệu thường xuyên được truy cập và dung lượng cache có thể dành cho nó.
3. **Đo ở nhiều tầng:** byte logic, page engine đọc/ghi, cache hit/miss, block I/O và bộ đếm thiết bị nếu có.
4. **Theo dõi độ trễ phân vị:** p50, p95, p99 của truy vấn và I/O; quan sát queue depth và thời gian chờ.
5. **Đo amplification:** dùng cùng đơn vị và cùng khoảng thời gian để tính RA, WA và SA.
6. **Tìm nguồn gây khuếch đại:** quét bảng, chỉ mục dư thừa, page split, compaction backlog, dữ liệu cũ hoặc fragmentation.
7. **Thay đổi từng yếu tố:** cấu hình cache, chỉ mục, batch, page, compaction hoặc compression.
8. **Chạy lại workload đại diện:** so sánh throughput, latency, dung lượng, CPU và amplification trước/sau.

Các chỉ số hữu ích gồm:

- Logical reads và physical reads.
- Buffer pool hit ratio và page cache hit ratio.
- Bytes read/written, IOPS và throughput thiết bị.
- Queue depth, await time và utilization.
- Số SSTable/run, compaction bytes và write stall nếu dùng LSM.
- WAL bytes, checkpoint và page flush nếu dùng B+ tree hoặc engine dựa trên page.
- Dung lượng dữ liệu sống, chỉ mục, tệp tạm và dữ liệu chờ thu hồi.
- CPU dùng cho compression, decompression và checksum.

Hit ratio cao không tự động có nghĩa hệ thống tốt: cache có thể lớn nhưng dữ liệu nóng vẫn không vừa, hoặc truy vấn có thể đọc quá nhiều page dù tất cả đều nằm trong RAM. Cần kết hợp tỷ lệ hit với latency, số byte đọc và thời gian CPU.

## 17. Các lỗi thiết kế thường gặp

- **Chỉ đo throughput:** bỏ qua tail latency và thời gian chờ hàng đợi.
- **Chỉ nhìn byte ứng dụng:** không đo lượng dữ liệu engine hoặc thiết bị thực sự đọc/ghi.
- **Đánh giá cache bằng một lần chạy nóng:** bỏ qua cold start và workload thực tế.
- **Tạo quá nhiều chỉ mục:** cải thiện một số truy vấn nhưng làm tăng dung lượng và chi phí cập nhật.
- **Compaction quá chậm:** số run và dữ liệu cũ tích tụ, làm tăng đọc và dung lượng.
- **Compaction quá mạnh:** tranh chấp I/O với workload chính, tăng write amplification và p99 latency.
- **Chọn page quá lớn hoặc quá nhỏ:** không phù hợp kích thước bản ghi và kiểu truy cập.
- **Giảm ghi bằng cách bỏ durability:** có thể vi phạm cam kết dữ liệu đã xác nhận.
- **So sánh số liệu khác tầng:** dễ cộng trùng WAL, page write và NAND write hoặc so sánh các khoảng thời gian khác nhau.

## 18. Ghi nhớ

- Chi phí I/O phụ thuộc số thao tác, kích thước dữ liệu, độ trễ, throughput, hàng đợi và kiểu truy cập.
- Temporal locality và spatial locality giúp cache và cơ chế đọc theo block giảm I/O ở tầng chậm.
- Read amplification là lượng đọc ở tầng đo so với dữ liệu logic được yêu cầu.
- Write amplification là lượng ghi ở tầng đo so với dữ liệu logic thay đổi.
- Space amplification là dung lượng vật lý sử dụng so với dữ liệu logic còn hiệu lực.
- B+ tree thường có đường đọc theo page rõ ràng nhưng cập nhật có thể ghi page ngẫu nhiên; LSM-tree gom ghi tuần tự nhưng cần compaction và có thể tăng read amplification.
- Compaction có thể giảm số run và thu hồi dung lượng nhưng tiêu tốn I/O và làm tăng ghi.
- Chỉ mục và cache có thể giảm đọc nhưng tăng dung lượng hoặc chi phí duy trì.
- Phải đo đúng tầng và đúng workload; không có một cấu trúc lưu trữ tốt nhất cho mọi hệ thống.

