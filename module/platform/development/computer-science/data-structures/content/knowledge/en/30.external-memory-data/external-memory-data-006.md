# Cấu trúc LSM-tree: bộ đệm trong RAM và các tệp có thứ tự

Trong chương **Dữ liệu ngoài bộ nhớ** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta tìm hiểu cách tổ chức dữ liệu khi toàn bộ tập dữ liệu không thể nằm trong RAM. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời rèn cách phân tích bất biến, thao tác và độ phức tạp thời gian, bộ nhớ để chọn cấu trúc phù hợp với từng bài toán.

**LSM-tree** (*Log-Structured Merge-tree*) là một cấu trúc dữ liệu được thiết kế cho khối lượng ghi lớn. Thay vì cập nhật một vị trí tùy ý trên đĩa sau mỗi lần thay đổi, LSM-tree gom các thay đổi trong RAM, ghi chúng thành những tệp đã sắp xếp theo từng đợt, rồi hợp nhất các tệp ở nền. Cách làm này biến nhiều thao tác ghi ngẫu nhiên thành các lần ghi tuần tự lớn, phù hợp với thiết bị lưu trữ ngoài bộ nhớ.

## 1. Bài toán: dữ liệu lớn hơn RAM

Giả sử một dịch vụ lưu hàng trăm triệu cặp khóa–giá trị, chẳng hạn mã đơn hàng và trạng thái đơn hàng. Mỗi lần cập nhật, chương trình cần tìm khóa, thay giá trị cũ bằng giá trị mới và bảo đảm dữ liệu không mất sau khi máy bị tắt đột ngột.

Nếu toàn bộ dữ liệu nằm trong RAM, một cây tìm kiếm cân bằng hoặc bảng băm có thể xử lý tra cứu và cập nhật nhanh. Nhưng khi dữ liệu lớn hơn RAM, cấu trúc phải nằm trên SSD hoặc ổ đĩa. Khi đó, chi phí truy cập một khối dữ liệu từ thiết bị lưu trữ thường lớn hơn nhiều so với phép so sánh hoặc phép tính trong CPU.

Một cách tổ chức dữ liệu trên đĩa có thể tối ưu cho việc đọc một trang rồi sửa tại chỗ. Tuy nhiên, cập nhật rải rác có thể tạo ra nhiều lần ghi nhỏ ở các vị trí khác nhau. LSM-tree chọn một chiến lược khác:

1. Nhận thay đổi vào một cấu trúc có thứ tự trong RAM.
2. Ghi nhật ký thay đổi theo kiểu nối thêm (append) để có thể khôi phục sau sự cố.
3. Khi bộ đệm đầy, sắp xếp và ghi một tệp dữ liệu bất biến.
4. Hợp nhất các tệp đã sắp xếp theo từng đợt để giới hạn số nơi cần kiểm tra khi đọc.

Trong mô hình bộ nhớ ngoài, ta quan tâm đến số lần đọc hoặc ghi một khối dữ liệu giữa RAM và thiết bị lưu trữ. LSM-tree cố gắng tận dụng truy cập tuần tự và xử lý theo lô để giảm chi phí I/O ngẫu nhiên. Đổi lại, một bản ghi có thể được ghi xuống đĩa nhiều lần trong các giai đoạn hợp nhất.

## 2. Các thành phần chính

Một LSM-tree thường gồm một số thành phần phối hợp với nhau. Tên gọi và cách triển khai cụ thể có thể khác giữa các hệ thống, nhưng vai trò cơ bản tương tự.

### 2.1. Memtable: vùng dữ liệu đang thay đổi trong RAM

**Memtable** là cấu trúc dữ liệu trong bộ nhớ dùng để nhận các thao tác ghi mới nhất. Nó thường được triển khai bằng skip list hoặc cây tìm kiếm cân bằng. Điểm quan trọng là memtable duy trì thứ tự theo khóa để có thể tạo ra một luồng bản ghi đã sắp xếp khi cần ghi xuống đĩa.

Ví dụ, sau các thao tác ghi khóa theo thứ tự **m**, **a**, **t**, memtable có thể lưu và duyệt chúng theo thứ tự **a**, **m**, **t**. Việc sắp xếp này giúp bước tạo tệp trên đĩa ghi dữ liệu tuần tự.

Một số hệ thống có thể dùng nhiều memtable: một memtable đang nhận ghi và một hoặc nhiều memtable đã đóng băng, đang chờ ghi thành tệp. Memtable đã đóng băng không nhận cập nhật mới, vì vậy tiến trình flush có thể duyệt nó ổn định.

### 2.2. WAL: nhật ký ghi tuần tự

**WAL** (*Write-Ahead Log*) là nhật ký chỉ ghi nối tiếp. Trước khi xác nhận một thao tác ghi là bền vững, hệ thống thường ghi mô tả thao tác vào WAL. Khi khởi động lại sau sự cố, hệ thống đọc nhật ký và phát lại những thao tác chưa được phản ánh đầy đủ vào các tệp dữ liệu.

Một luồng ghi điển hình là:

1. Ghi bản ghi thay đổi vào WAL.
2. Cập nhật memtable trong RAM.
3. Xác nhận cho ứng dụng theo chính sách độ bền của hệ thống.

Chính sách xác nhận có thể yêu cầu đồng bộ WAL xuống thiết bị lưu trữ trước khi trả lời, hoặc gom nhiều bản ghi rồi đồng bộ theo lô. Lựa chọn này ảnh hưởng đến độ trễ và mức độ bảo vệ dữ liệu khi mất điện. Vì vậy, không nên giả định mọi LSM-tree đều đồng bộ đĩa theo cùng một cách.

WAL và memtable giải quyết hai việc khác nhau: WAL hỗ trợ khôi phục, còn memtable phục vụ tra cứu và cập nhật nhanh trong RAM.

### 2.3. SSTable: tệp bảng đã sắp xếp

Khi memtable đạt ngưỡng kích thước, hệ thống chuyển nó thành một **SSTable** (*Sorted String Table*). SSTable là tệp dữ liệu bất biến, chứa các bản ghi được sắp xếp theo khóa. Sau khi tạo xong, hệ thống không sửa trực tiếp một bản ghi bên trong tệp đó; một thay đổi mới được ghi vào memtable và về sau xuất hiện trong SSTable mới.

Một SSTable thường có:

- Các khối dữ liệu chứa cặp khóa–giá trị đã sắp xếp.
- Chỉ mục khối để định vị gần đúng nơi chứa một khóa.
- Thông tin khóa nhỏ nhất và lớn nhất của tệp.
- Có thể có Bloom filter để kiểm tra nhanh khả năng một khóa tồn tại.
- Metadata phục vụ kiểm tra tính toàn vẹn và quản lý tệp.

Vì các khóa đã có thứ tự, hệ thống có thể tìm một khóa bằng chỉ mục rồi đọc một số ít khối liên quan. Khi quét một khoảng khóa, nó cũng có thể đọc tuần tự các khối trong khoảng đó.

### 2.4. Các mức lưu trữ (levels)

Các SSTable thường được tổ chức thành nhiều mức, thường ký hiệu L0, L1, L2, ... Mỗi mức có quy tắc dung lượng và quy tắc chồng lấn khóa riêng.

- **L0** thường nhận các SSTable mới được flush từ memtable. Những tệp trong L0 có thể có vùng khóa chồng lấn nhau.
- **L1 trở xuống** trong cách tổ chức leveled thường được sắp xếp sao cho phạm vi khóa của các tệp trong cùng một mức không chồng lấn. Một khóa vì thế thường chỉ cần kiểm tra tối đa một tệp ứng viên ở mỗi mức.
- Các mức thấp hơn thường có tổng dung lượng mục tiêu lớn hơn mức phía trên theo một hệ số tăng trưởng.

Một LSM-tree không nhất thiết phải dùng đúng một sơ đồ levels. Một số hệ thống dùng cách tổ chức theo tầng có nhiều tệp chồng lấn ở cùng mức. Dù chọn sơ đồ nào, mục tiêu chung là cân bằng chi phí ghi, đọc và dung lượng phụ trội.

## 3. Những bất biến cần giữ

Để đọc đúng dữ liệu trong khi các tiến trình flush và compaction chạy nền, LSM-tree phải duy trì một số bất biến.

1. **Thứ tự trong từng SSTable:** các bản ghi trong một tệp được sắp theo khóa theo quy tắc so sánh nhất quán.
2. **Tệp đã tạo là bất biến:** một SSTable đã công bố không bị sửa tại chỗ. Thay đổi mới tạo ra bản ghi mới ở memtable và các tệp tương lai.
3. **Thứ tự phiên bản:** nếu một khóa được ghi nhiều lần, hệ thống cần biết phiên bản nào mới hơn. Thường mỗi thao tác được gắn sequence number hoặc timestamp có thứ tự xác định.
4. **Tính nhất quán của manifest:** metadata quản lý các SSTable đang có hiệu lực phải được cập nhật theo cách có thể khôi phục. Một tệp tạm chưa được công bố không được xem như dữ liệu chính thức.
5. **Xóa phải có dấu vết:** khi xóa khóa đã tồn tại trong tệp cũ, hệ thống cần ghi tombstone để che giá trị cũ cho đến khi compaction có thể loại bỏ an toàn cả dấu xóa lẫn những phiên bản cũ liên quan.

Bất biến về phiên bản đặc biệt quan trọng. Một khóa có thể đồng thời xuất hiện trong memtable, L0 và các mức thấp hơn. Khi đọc, hệ thống phải trả về phiên bản mới nhất còn hiệu lực, không phải bản ghi đầu tiên tìm thấy.

## 4. Đường đi của một thao tác ghi

Xét thao tác cập nhật khóa **order-42** thành trạng thái **shipped**.

### Bước 1: ghi WAL

Hệ thống nối một bản ghi mô tả thay đổi vào cuối WAL. Ghi nối tiếp thường thuận lợi cho thiết bị lưu trữ hơn việc tìm và sửa một vị trí rải rác.

### Bước 2: cập nhật memtable

Memtable thêm hoặc thay phiên bản hiện tại của khóa. Nếu memtable là skip list hoặc cây cân bằng, việc tìm vị trí và cập nhật thường có chi phí O(log M), trong đó M là số bản ghi đang có trong memtable. Cấu trúc cụ thể quyết định hệ số và đặc tính hiệu năng.

### Bước 3: đóng băng memtable đầy

Khi vượt ngưỡng, memtable hiện tại được chuyển sang trạng thái chỉ đọc. Một memtable mới được tạo để tiếp tục nhận ghi. Tiến trình nền duyệt memtable đã đóng băng theo thứ tự khóa và tạo SSTable mới.

### Bước 4: flush thành SSTable

Các bản ghi được ghi thành luồng đã sắp xếp. Tệp mới thường xuất hiện ở L0. Khi tệp và metadata liên quan đã được ghi nhận an toàn, WAL chứa các thao tác đã được bao phủ có thể được thu hồi theo quy tắc quản lý nhật ký của hệ thống.

### Bước 5: compaction

Một tiến trình nền chọn một số SSTable, đọc chúng theo thứ tự khóa, hợp nhất các luồng đã sắp xếp và ghi ra SSTable mới ở mức phù hợp. Sau khi tệp đầu ra được công bố an toàn, các tệp đầu vào cũ mới được loại khỏi manifest và thu hồi.

Luồng này có thể tóm tắt như sau:

~~~text
Ứng dụng
   |
   v
WAL (ghi nối tiếp) ---> Khôi phục sau sự cố
   |
   v
Memtable trong RAM
   |
   | đạt ngưỡng
   v
Memtable đóng băng
   |
   | flush theo thứ tự khóa
   v
SSTable mới ở L0
   |
   | compaction nền
   v
SSTable ở các mức thấp hơn
~~~

Điểm đáng chú ý: một lần cập nhật không cần tìm và ghi đè bản ghi cũ trên đĩa ngay lập tức. Bản ghi mới được thêm vào luồng dữ liệu mới; việc dọn các phiên bản cũ được thực hiện sau.

## 5. Đường đi của một thao tác đọc

Giả sử ứng dụng cần đọc khóa **order-42**. Giá trị mới nhất có thể nằm ở nhiều nơi, vì vậy hệ thống tìm theo thứ tự ưu tiên phiên bản mới.

Một quy trình đọc điển hình:

1. Kiểm tra memtable đang hoạt động.
2. Kiểm tra các memtable đã đóng băng nhưng chưa flush.
3. Kiểm tra các SSTable ở L0 theo thứ tự có khả năng chứa phiên bản mới nhất.
4. Kiểm tra các mức thấp hơn theo quy tắc tổ chức của chúng.
5. So sánh sequence number hoặc metadata phiên bản của các kết quả tìm được, rồi chọn phiên bản mới nhất còn hiệu lực.

Trong mỗi SSTable, hệ thống có thể dùng Bloom filter để bỏ qua tệp chắc chắn không chứa khóa. Nếu filter cho biết khóa có thể tồn tại, chỉ mục khối giúp định vị vùng dữ liệu cần đọc. Bloom filter có thể trả lời dương tính giả, nghĩa là báo “có thể có” dù khóa không tồn tại; nó không được phép báo âm tính giả nếu được xây dựng và sử dụng đúng.

Nếu phiên bản mới nhất là tombstone, kết quả đọc là khóa đã bị xóa. Hệ thống không được trả lại giá trị cũ chỉ vì tìm thấy nó trong một SSTable khác.

### Đọc một khoảng khóa

Với truy vấn như “đọc mọi khóa từ **order-100** đến **order-199**”, mỗi nguồn dữ liệu liên quan cung cấp một luồng đã sắp xếp. Hệ thống có thể mở các luồng đó rồi hợp nhất theo thứ tự khóa, tương tự thao tác merge trong merge sort. Nếu cùng một khóa xuất hiện ở nhiều luồng, chỉ phiên bản mới nhất được phát ra; tombstone sẽ loại khóa khỏi kết quả.

Chi phí của quét khoảng phụ thuộc số khối phải đọc, số luồng cần hợp nhất và số bản ghi kết quả. Vì vậy, LSM-tree hỗ trợ truy vấn theo khoảng nhờ thứ tự khóa, dù một truy vấn có thể phải kết hợp dữ liệu từ nhiều SSTable.

## 6. Compaction: hợp nhất các tệp đã sắp xếp

**Compaction** là quá trình chọn các SSTable đầu vào, hợp nhất chúng theo thứ tự khóa và ghi ra các SSTable đầu ra mới. Do mỗi đầu vào đã được sắp xếp, quá trình hợp nhất có thể dùng kỹ thuật tương tự merge của merge sort.

Ví dụ, giả sử hai tệp có nội dung:

~~~text
Tệp A: (a, 1), (c, 3), (f, 6)
Tệp B: (b, 2), (c, 30), (e, 5)
~~~

Khi hợp nhất, hệ thống tạo luồng theo thứ tự khóa:

~~~text
(a, 1), (b, 2), (c, 30), (e, 5), (f, 6)
~~~

Nếu phiên bản ở B mới hơn phiên bản ở A, bản ghi (c, 3) cũ bị loại khỏi đầu ra. Ví dụ này giả định không có snapshot cũ cần đọc phiên bản trước đó; hệ thống thực tế phải giữ lại các phiên bản còn cần thiết cho snapshot, giao dịch hoặc chính sách lưu lịch sử.

Compaction cũng xử lý tombstone. Một tombstone chỉ có thể bị loại bỏ khi hệ thống bảo đảm không còn bản ghi cũ nào có thể xuất hiện trong một lần đọc hợp lệ. Nếu loại tombstone quá sớm, giá trị cũ ở tệp khác có thể “sống lại”.

### Hai chiến lược thường gặp

| Chiến lược | Cách tổ chức | Đặc điểm |
|---|---|---|
| Tiered (theo tầng tệp) | Gom nhiều tệp có kích thước tương đương rồi hợp nhất thành một tệp lớn hơn | Giảm số lần ghi lại dữ liệu trong một số cấu hình, nhưng có thể phải kiểm tra nhiều tệp khi đọc |
| Leveled (theo mức) | Giữ các mức có dung lượng mục tiêu tăng dần; compaction đẩy dữ liệu sang mức kế tiếp và xử lý vùng khóa chồng lấn | Thường giảm số tệp ứng viên khi đọc, nhưng có thể ghi lại dữ liệu nhiều lần hơn |

Không có chiến lược nào tốt nhất cho mọi workload. Cấu hình thực tế phải cân nhắc tỷ lệ đọc/ghi, kích thước dữ liệu, độ trễ cho phép, dung lượng đĩa và khả năng chạy compaction nền.

## 7. Phân tích thời gian, I/O và bộ nhớ

Để tránh nhầm lẫn, cần tách chi phí CPU trong RAM khỏi chi phí I/O giữa RAM và đĩa. Gọi:

- N là tổng số bản ghi đang lưu.
- M là số bản ghi tối đa hoặc gần đúng trong một memtable.
- S là số bản ghi hoặc lượng dữ liệu của các tệp được compaction trong một đợt.
- B là số bản ghi trung bình trong một khối I/O.
- K là số bản ghi được trả về trong một truy vấn khoảng.

| Thao tác | Chi phí trong RAM / CPU | Chi phí I/O điển hình |
|---|---|---|
| Thêm hoặc cập nhật trong memtable dạng cây/skip list | Thường O(log M) | Ghi nối tiếp WAL; có thể được gom theo lô |
| Flush memtable | Duyệt và tạo luồng có thứ tự, thường O(M) nếu memtable đã có thứ tự | Ghi tuần tự lượng dữ liệu tương ứng với memtable |
| Tìm khóa trong một SSTable | Tìm chỉ mục và kiểm tra khối; thường phụ thuộc logarit vào số khối | Đọc một hoặc vài khối nếu đã định vị tốt và không có cache |
| Đọc khóa qua nhiều mức | Kiểm tra các nguồn ứng viên và so sánh phiên bản | Có thể phát sinh nhiều lần đọc khối, tùy số mức và filter/cache |
| Quét khoảng khóa | Hợp nhất các luồng đã sắp xếp; thường cần xử lý các bản ghi đã đọc | Đọc các khối thuộc khoảng truy vấn từ những tệp liên quan |
| Compaction | Hợp nhất các luồng đã sắp xếp, thường O(S) với số bản ghi đầu vào | Đọc đầu vào và ghi đầu ra theo lô; dữ liệu có thể được ghi lại nhiều lần trong vòng đời |

Các con số trong bảng là mô hình điển hình, không phải cam kết cho mọi triển khai. Cache, cấu trúc chỉ mục, kích thước khối, số mức và chiến lược compaction đều ảnh hưởng đến chi phí thực tế.

### Write amplification

**Write amplification** là tỷ lệ giữa lượng dữ liệu thực sự ghi xuống thiết bị lưu trữ và lượng dữ liệu ứng dụng yêu cầu ghi. Một bản ghi có thể được ghi vào WAL, được flush thành SSTable, rồi được đọc và ghi lại qua nhiều đợt compaction. Do đó, tổng byte ghi xuống đĩa có thể lớn hơn nhiều byte ứng dụng gửi vào.

### Read amplification

**Read amplification** mô tả lượng dữ liệu hoặc số tệp/khối phải kiểm tra để trả lời một truy vấn. Nếu một khóa có thể tồn tại trong nhiều SSTable, hệ thống có thể phải kiểm tra nhiều nguồn. Bloom filter, chỉ mục, cache và compaction giúp giảm chi phí này.

### Space amplification

**Space amplification** là lượng dung lượng vật lý cần dùng so với lượng dữ liệu logic hiện tại. Nhiều phiên bản của cùng khóa, tombstone và các tệp đầu vào/đầu ra cùng tồn tại tạm thời trong lúc compaction có thể làm tăng dung lượng. Sau khi compaction hoàn tất và tệp cũ được thu hồi, phần dung lượng dư có thể giảm.

### Bộ nhớ RAM

Bộ nhớ RAM thường dành cho:

- Memtable đang ghi và các memtable chờ flush.
- Bộ đệm khối và cache.
- Chỉ mục hoặc metadata của SSTable.
- Bloom filter.
- Cấu trúc điều phối compaction và các tác vụ nền.

Vì vậy, LSM-tree không loại bỏ nhu cầu RAM. Nó giới hạn lượng dữ liệu đang thay đổi trong RAM và dùng đĩa để chứa phần dữ liệu lớn hơn.

## 8. Vì sao Bloom filter và chỉ mục lại hữu ích?

Nếu một lần đọc phải mở mọi SSTable để tìm khóa, số lần I/O có thể tăng nhanh khi số tệp lớn. Hai cấu trúc phụ trợ thường giúp giảm việc đó.

**Bloom filter** là cấu trúc xác suất dùng bitvector và nhiều hàm băm. Khi kiểm tra khóa:

- Nếu filter trả lời “chắc chắn không có”, hệ thống có thể bỏ qua SSTable đó.
- Nếu filter trả lời “có thể có”, hệ thống tiếp tục kiểm tra chỉ mục và dữ liệu.
- Dương tính giả có thể xảy ra; âm tính giả không được phép xảy ra nếu filter được tạo và truy vấn đúng.

Bloom filter phù hợp để loại nhanh những tệp không chứa khóa, nhưng không thay thế dữ liệu gốc và cũng không trả về giá trị.

**Chỉ mục khối** lưu các mốc khóa hoặc vị trí của những khối dữ liệu. Thay vì quét toàn bộ SSTable, hệ thống tìm khối có thể chứa khóa rồi đọc khối đó. Một số triển khai dùng chỉ mục thưa: chỉ lưu mốc sau mỗi nhóm bản ghi, nhờ vậy tiết kiệm RAM và chấp nhận quét một đoạn ngắn bên trong khối.

Hai cấu trúc này minh họa cách kết hợp nhiều cấu trúc dữ liệu: bitvector và hàm băm cho Bloom filter, mảng hoặc cây cho chỉ mục, cùng các khối dữ liệu đã sắp xếp cho SSTable.

## 9. Ví dụ vòng đời của một khóa

Giả sử ban đầu khóa **user-7** có giá trị **basic**.

1. Ứng dụng ghi **user-7 = basic**. WAL nhận thao tác và memtable giữ phiên bản mới.
2. Memtable đầy và được flush. Một SSTable ở L0 chứa **user-7 = basic**.
3. Ứng dụng cập nhật **user-7 = premium**. Bản ghi mới vào WAL và memtable; SSTable cũ vẫn giữ **basic**.
4. Khi đọc **user-7**, hệ thống thấy phiên bản **premium** trong memtable và trả về phiên bản này vì nó mới hơn.
5. Memtable tiếp theo được flush thành một SSTable khác. Lúc này hai SSTable có thể cùng chứa **user-7**.
6. Compaction hợp nhất các tệp. Nếu không có snapshot cần phiên bản cũ, đầu ra chỉ cần giữ **premium**; tệp cũ sau đó được thu hồi.

Nếu bước 3 là thao tác xóa, memtable ghi một tombstone. Khi đọc, tombstone che giá trị **basic** trong SSTable cũ. Compaction chỉ xóa hẳn tombstone sau khi an toàn để kết luận không còn bản ghi cũ nào cần bị che.

Ví dụ cho thấy LSM-tree chấp nhận nhiều phiên bản cùng tồn tại trong một khoảng thời gian. Quy tắc phiên bản và quy trình compaction phối hợp để ứng dụng vẫn quan sát được trạng thái logic nhất quán.

## 10. Khi nào nên chọn LSM-tree?

LSM-tree thường phù hợp khi:

- Ứng dụng có tốc độ ghi cao và có thể gom ghi thành lô.
- Dữ liệu lớn hơn RAM và được lưu trên SSD hoặc thiết bị lưu trữ ngoài bộ nhớ.
- Truy vấn chủ yếu tra cứu khóa hoặc quét theo khoảng khóa có thứ tự.
- Ứng dụng chấp nhận tiến trình compaction nền và có thể dành tài nguyên I/O cho nó.
- Hệ thống có thể điều chỉnh trade-off giữa write amplification, read amplification và space amplification.

LSM-tree có thể kém phù hợp khi độ trễ đọc phải rất ổn định trong mọi thời điểm, compaction cạnh tranh I/O với workload chính, hoặc dữ liệu liên tục thay đổi theo cách đòi hỏi cập nhật tại chỗ. Cần đo workload thực tế thay vì chỉ dựa vào tên cấu trúc.

### So sánh khái quát với B-tree

| Tiêu chí | LSM-tree | B-tree/B+ tree trên đĩa |
|---|---|---|
| Ghi | Ghi vào WAL và memtable, sau đó flush/compaction theo lô | Có thể cập nhật trang chứa khóa và các trang liên quan |
| Đọc khóa | Có thể kiểm tra nhiều nguồn hoặc mức | Đi theo đường từ gốc đến lá |
| Quét khoảng | Hợp nhất các luồng đã sắp xếp | Duyệt tuần tự các lá liên kết hoặc các trang kế tiếp |
| Chi phí nền | Compaction có thể ghi lại dữ liệu | Cân bằng cây và ghi trang khi cập nhật |
| Điểm mạnh thường gặp | Workload ghi nhiều, ghi tuần tự theo lô | Đọc và cập nhật trang có cấu trúc, độ trễ truy vấn dễ dự đoán hơn trong nhiều thiết kế |

Bảng này là so sánh định hướng. B-tree cũng có biến thể tối ưu ghi, còn LSM-tree có nhiều chiến lược compaction khác nhau. Quyết định cuối cùng phụ thuộc vào workload, phần cứng và yêu cầu độ trễ.

## 11. Các lỗi thiết kế và cách suy luận

Khi triển khai hoặc sử dụng một LSM-tree, cần chú ý một số lỗi dễ gây sai dữ liệu hoặc hiệu năng kém:

- **Đọc phiên bản cũ:** tìm thấy khóa trong SSTable đầu tiên rồi trả về ngay mà không xét phiên bản mới hơn ở nguồn khác.
- **Xử lý tombstone sai:** loại bỏ dấu xóa trước khi các bản ghi cũ liên quan đã được hợp nhất an toàn.
- **Công bố tệp không an toàn:** xóa tệp đầu vào trước khi tệp đầu ra và metadata mới được ghi nhận bền vững.
- **Để compaction tụt lại quá xa:** số tệp và lượng dữ liệu chồng lấn tăng, khiến đọc tốn nhiều I/O hơn.
- **Chọn memtable không có thứ tự:** nếu memtable không hỗ trợ duyệt theo khóa, bước flush phải trả thêm chi phí sắp xếp.
- **Chỉ đo độ trễ ghi ở RAM:** thao tác ghi có thể nhanh lúc đầu nhưng tạo ra lượng compaction lớn về sau; cần đo cả độ trễ nền và tổng lượng byte ghi.

Một cách phân tích tốt là lần theo một khóa qua toàn bộ vòng đời: WAL, memtable, SSTable, lần đọc, compaction và thu hồi tệp. Với mỗi bước, hãy hỏi bất biến nào bảo vệ dữ liệu, dữ liệu có thể tồn tại ở bao nhiêu nơi, và thao tác đó tiêu tốn RAM hay I/O.

## 12. Tự kiểm tra

1. Vì sao LSM-tree ghi thay đổi vào memtable rồi flush thành SSTable thay vì sửa trực tiếp một bản ghi trên đĩa?
2. WAL và memtable có vai trò khác nhau như thế nào?
3. Vì sao SSTable cần được sắp xếp theo khóa?
4. Một khóa xuất hiện ở memtable và ba SSTable với các sequence number khác nhau. Hệ thống phải chọn phiên bản nào?
5. Tombstone ngăn giá trị cũ xuất hiện trở lại như thế nào?
6. Compaction có thể làm tăng write amplification và space amplification trong giai đoạn chạy ra sao?
7. Bloom filter trả lời “có thể có” thì hệ thống cần làm gì tiếp theo?
8. Với workload ghi nhiều và đọc khóa ngẫu nhiên, bạn sẽ theo dõi những chỉ số nào để đánh giá cấu hình LSM-tree?

Khi trả lời, hãy phân biệt chi phí CPU trong RAM với số lần I/O, đồng thời nêu rõ vai trò của thứ tự khóa, phiên bản và compaction. Đó là các yếu tố cốt lõi để hiểu vì sao LSM-tree có thể xử lý dữ liệu lớn với lượng ghi cao.
