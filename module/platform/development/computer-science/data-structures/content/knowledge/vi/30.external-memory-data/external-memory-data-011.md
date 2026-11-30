# Ánh xạ tệp vào bộ nhớ và những chi phí không tự biến mất

Ánh xạ tệp vào bộ nhớ (memory-mapped file, thường gọi là mmap) cho phép chương trình truy cập nội dung tệp qua một vùng địa chỉ ảo như thể dữ liệu nằm trong bộ nhớ. Cách này giúp làm việc với tệp lớn bằng thao tác đọc và ghi trên con trỏ hoặc lát cắt, đồng thời cho phép nhiều tiến trình chia sẻ các trang dữ liệu của cùng một tệp.

Tuy nhiên, ánh xạ tệp không biến ổ đĩa thành RAM và cũng không làm chi phí I/O biến mất. Khi chương trình chạm tới một trang chưa có trong RAM, hệ điều hành có thể phải xử lý page fault, đọc trang từ thiết bị lưu trữ và cập nhật page table. Khi ghi, dữ liệu bẩn còn cần được ghi ngược về tệp theo chính sách của hệ điều hành. Hiệu năng vẫn phụ thuộc vào mẫu truy cập, page cache, bộ nhớ khả dụng, thiết bị lưu trữ và cách đồng bộ.

Bài học thuộc module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị, đồng thời rèn cách đọc bất biến và đánh giá độ phức tạp thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp. Memory mapping mở rộng cách nhìn đó sang dữ liệu ngoài bộ nhớ: cấu trúc có thể được truy cập bằng địa chỉ, nhưng chi phí trang, I/O và tính nhất quán vẫn phải được tính trong thiết kế.

## 1. Memory mapping hoạt động như thế nào?

Thông thường, để đọc một tệp, chương trình gọi API đọc dữ liệu vào buffer do chương trình quản lý. Với memory mapping, chương trình yêu cầu hệ điều hành ánh xạ một vùng của tệp vào không gian địa chỉ ảo của tiến trình. Sau đó, chương trình đọc hoặc ghi các địa chỉ trong vùng này.

Luồng khái quát:

~~~text
Tệp trên thiết bị lưu trữ
          |
          v
      Page cache
          |
          v
Ánh xạ trang vào địa chỉ ảo của tiến trình
          |
          v
Load / store qua con trỏ hoặc lát cắt
~~~

Ánh xạ thường được thiết lập theo vùng địa chỉ ảo trước khi toàn bộ nội dung tệp được đưa vào RAM. Hệ điều hành nạp các trang theo nhu cầu hoặc theo cơ chế đọc trước. Vì vậy, một vùng tệp rất lớn có thể được ánh xạ mà không cần nạp tất cả các byte ngay lúc gọi hàm mapping.

### 1.1. Địa chỉ ảo không phải địa chỉ vật lý

Con trỏ mà chương trình nhận được là địa chỉ ảo. Page table của hệ điều hành và phần cứng MMU ánh xạ các trang ảo sang trang vật lý hoặc xác định rằng trang chưa hiện diện trong RAM.

Khi truy cập một địa chỉ:

1. CPU tra TLB để tìm ánh xạ trang gần đây.
2. Nếu không có ánh xạ trong TLB, phần cứng hoặc hệ điều hành tra page table.
3. Nếu trang đã hiện diện và quyền truy cập hợp lệ, thao tác tiếp tục.
4. Nếu trang chưa hiện diện, CPU phát sinh page fault để hệ điều hành xử lý.

Page fault không phải lúc nào cũng có nghĩa phải đọc đĩa. Trang có thể đã nằm trong page cache hoặc có thể được tạo bằng thao tác ánh xạ bộ nhớ khác. Nhưng với trang tệp chưa có trong RAM, hệ điều hành thường phải khởi động I/O để lấy dữ liệu từ tệp.

### 1.2. Demand paging

Với demand paging, trang được nạp khi có truy cập đầu tiên. Một chương trình chỉ đọc một phần nhỏ của tệp có thể chỉ khiến một phần trang tương ứng được đưa vào RAM. Nếu chương trình quét toàn bộ tệp, cuối cùng hầu hết các trang có thể được đọc.

Demand paging giúp tránh nạp dữ liệu không dùng tới, nhưng lần chạm đầu tiên vào một trang có thể chậm hơn nhiều so với lần truy cập sau khi trang đã ở trong RAM. Độ trễ này phụ thuộc page cache, thiết bị lưu trữ, tải hệ thống và việc hệ điều hành có thể thực hiện I/O bất đồng bộ hay không.

## 2. Page fault và các chi phí phát sinh

Một page fault xảy ra khi CPU truy cập trang mà ánh xạ hiện tại không đáp ứng được thao tác. Hệ điều hành kiểm tra nguyên nhân rồi xử lý hoặc báo lỗi. Với tệp được ánh xạ, có thể phân biệt:

- **Minor fault:** cần xử lý ánh xạ hoặc cấp phát trang nhưng không phải đọc dữ liệu từ thiết bị lưu trữ. Ví dụ, trang đã có trong page cache nhưng chưa được ánh xạ vào page table của tiến trình.
- **Major fault:** cần chờ I/O để lấy nội dung trang từ thiết bị lưu trữ.
- **Fault do truy cập không hợp lệ:** địa chỉ nằm ngoài vùng ánh xạ hoặc thao tác vi phạm quyền; tiến trình có thể nhận tín hiệu hoặc ngoại lệ như SIGSEGV.

Tên gọi và bộ đếm chi tiết có thể khác nhau theo hệ điều hành. Điều quan trọng là không gộp mọi page fault thành một loại chi phí duy nhất.

### 2.1. Chi phí của lần truy cập đầu tiên

Giả sử một tệp có 10 GiB nhưng chương trình chỉ đọc một vùng nhỏ. Mapping vùng tệp có thể nhanh vì hệ điều hành chủ yếu thiết lập metadata ánh xạ. Khi chương trình chạm vào trang đầu tiên, có thể phát sinh fault và I/O. Các trang tiếp theo có thể được đọc trước theo cơ chế readahead.

Do đó, thời gian của thao tác mapping không phản ánh thời gian thực sự để đọc dữ liệu. Một benchmark chỉ đo thời gian gọi hàm mapping có thể cho kết quả rất thấp nhưng bỏ qua toàn bộ chi phí phát sinh khi chạm vào trang.

### 2.2. Chi phí khi RAM chịu áp lực

Page cache sử dụng RAM để giữ các trang tệp đã đọc. Khi bộ nhớ bị áp lực, hệ điều hành có thể thu hồi các trang sạch vì có thể đọc lại từ tệp. Trang bẩn cần được ghi ra trước khi có thể tái sử dụng an toàn.

Nếu chương trình truy cập một tập trang lớn hơn bộ nhớ khả dụng và liên tục quay lại các trang đã bị thu hồi, nó có thể tạo ra nhiều major fault và I/O lặp lại. Hiện tượng này có thể làm hiệu năng giảm mạnh dù chương trình chỉ dùng cú pháp đọc mảng thông thường.

### 2.3. TLB và page table

Ngoài I/O, mapping còn có chi phí dịch địa chỉ. Truy cập nhiều trang có thể gây TLB miss; hệ điều hành phải duy trì page table và metadata cho vùng ánh xạ. Với dữ liệu lớn, số trang và số ánh xạ có thể đáng kể.

Huge pages có thể giảm số mục page table và TLB miss trong một số workload, nhưng yêu cầu căn chỉnh, cấp phát và chính sách hệ điều hành phù hợp. Không nên giả định huge pages luôn có lợi: chúng có thể tăng lãng phí bộ nhớ hoặc làm giảm tính linh hoạt khi chỉ truy cập các vùng nhỏ.

## 3. Ánh xạ tệp không đồng nghĩa với nạp toàn bộ tệp

Một điểm dễ nhầm là nghĩ rằng gọi mmap sẽ đọc toàn bộ tệp vào RAM. Thực tế, hệ điều hành thường tạo vùng ánh xạ trước, còn việc nạp trang diễn ra khi trang được truy cập hoặc được đọc trước.

| Giai đoạn | Việc có thể xảy ra | Chi phí cần tính |
|---|---|---|
| Mở tệp | Kiểm tra quyền, metadata và handle | System call, tra cứu filesystem |
| Tạo mapping | Tạo vùng địa chỉ ảo và metadata ánh xạ | System call, page table metadata |
| Truy cập trang lần đầu | Page fault, tra page cache hoặc đọc thiết bị | CPU, I/O, độ trễ fault |
| Truy cập lại | Dùng trang còn trong RAM, có thể có TLB hit | Truy cập bộ nhớ và cache |
| Ghi vào trang | Đánh dấu trang bẩn, copy-on-write tùy chế độ | RAM, fault, ghi lại sau đó |
| Đồng bộ / đóng mapping | Có thể yêu cầu ghi dữ liệu và giải phóng ánh xạ | I/O, chờ ghi, cập nhật metadata |

Mapping giúp thay đổi cách chương trình tiếp cận dữ liệu. Nó không loại bỏ việc hệ điều hành phải quản lý trang và thiết bị lưu trữ.

## 4. Mẫu truy cập quyết định hiệu năng

Hai chương trình ánh xạ cùng một tệp có thể có hiệu năng rất khác nhau vì cách truy cập trang khác nhau.

### 4.1. Quét tuần tự

Nếu chương trình đọc các byte hoặc bản ghi theo thứ tự tăng dần, hệ điều hành có thể nhận ra mẫu truy cập tuần tự và đọc trước các trang tiếp theo. Mỗi trang được sử dụng nhiều trước khi chuyển sang trang khác, nên số fault và I/O thường dễ dự đoán hơn.

Ví dụ, quét mảng số nguyên trong vùng ánh xạ:

~~~text
for i from 0 to count - 1:
    process(mapped_array[i])
~~~

Nếu bản ghi liên tiếp và thao tác xử lý tận dụng locality, mapping có thể phù hợp với kiểu quét này. Tuy nhiên, nếu mỗi phần tử dẫn tới một truy cập ngẫu nhiên ở nơi khác, lợi ích của quét tuần tự có thể giảm.

### 4.2. Truy cập ngẫu nhiên

Nếu chương trình đọc một phần tử ngẫu nhiên ở mỗi bước, mỗi truy cập có thể chạm một trang mới. Khi tập trang làm việc lớn hơn RAM, trang bị thu hồi có thể phải đọc lại khi được truy cập lần sau.

Ví dụ, tìm kiếm nhị phân trên một tệp rất lớn đã sắp xếp có số lần truy cập theo O(log n), nhưng mỗi bước có thể chạm một trang khác nhau. Số phép so sánh nhỏ không đồng nghĩa số I/O nhỏ. Với dữ liệu ngoài bộ nhớ, cây B-tree hoặc cấu trúc phân cấp theo block có thể giảm số lần truy cập trang/khối.

### 4.3. Stride lớn

Truy cập cách nhau một khoảng lớn có thể khiến mỗi lần chỉ sử dụng một phần nhỏ của trang đã nạp. Nếu stride khiến truy cập rơi vào các trang khác nhau, băng thông đọc được sử dụng kém hiệu quả và số fault có thể tăng.

### 4.4. Readahead và gợi ý mẫu truy cập

Một số hệ điều hành cho phép chương trình gợi ý rằng vùng ánh xạ sẽ được đọc tuần tự, ngẫu nhiên hoặc sẽ được dùng trong thời gian gần. Gợi ý có thể giúp điều chỉnh readahead hoặc chính sách giữ trang, nhưng thường không phải cam kết bắt buộc của hệ điều hành.

Chỉ nên dùng gợi ý sau khi đo workload. Gợi ý sai có thể khiến hệ thống đọc trước quá nhiều dữ liệu hoặc thu hồi trang có ích.

## 5. Mô hình I/O ngoài bộ nhớ

Khi dữ liệu lớn hơn RAM, phân tích độ phức tạp chỉ theo số phép toán CPU là chưa đủ. Mô hình I/O thường giả định:

- RAM chứa được M phần tử hoặc một số block.
- Thiết bị lưu trữ chuyển dữ liệu theo block có B phần tử.
- Một lần chuyển block giữa thiết bị và RAM được tính là một I/O.

Trong mô hình này, quét N phần tử liên tiếp cần khoảng:

~~~text
O(N / B) I/O
~~~

Đọc từng phần tử rải rác có thể cần tới O(N) I/O nếu mỗi phần tử nằm ở một block khác nhau. Vì vậy, cấu trúc dữ liệu ngoài bộ nhớ cố gắng tận dụng mỗi block đọc được càng nhiều dữ liệu hữu ích càng tốt.

### 5.1. Tìm kiếm nhị phân và B-tree

Tìm kiếm nhị phân trên mảng đã sắp xếp cần O(log N) lần truy cập phần tử theo mô hình RAM. Nhưng khi mảng nằm trên đĩa, mỗi bước có thể gây một lần đọc block; số I/O có thể là O(log N).

B-tree tăng hệ số phân nhánh để một nút vừa với một block hoặc trang lưu trữ. Mỗi lần đọc một nút có thể loại bỏ một phần lớn miền khóa. Chiều cao xấp xỉ O(log_B N), nên tìm kiếm cần O(log_B N) I/O trong mô hình phù hợp.

Mapping một tệp chứa các nút B-tree giúp chương trình truy cập nút bằng con trỏ hoặc offset, nhưng việc chạm vào một nút chưa ở RAM vẫn có thể gây page fault và I/O. Lợi ích của B-tree đến từ việc tổ chức dữ liệu theo block, không phải chỉ từ việc dùng mmap.

### 5.2. Quét và truy vấn theo block

Nếu workload chủ yếu quét toàn bộ dữ liệu, bố trí các bản ghi liên tiếp và đọc theo block thường hiệu quả. Nếu workload tìm khóa hoặc cập nhật một phần nhỏ, chỉ mục nhiều tầng giúp tránh đọc các block không liên quan.

Mô hình I/O giúp so sánh các cấu trúc theo số lần chuyển block, trong khi độ phức tạp RAM mô tả số phép toán khi dữ liệu đã nằm trong bộ nhớ. Cả hai góc nhìn đều cần thiết.

## 6. Đọc và ghi qua vùng ánh xạ

Các hệ điều hành cung cấp API khác nhau, nhưng quy trình phổ biến gồm:

1. Mở tệp với quyền đọc hoặc ghi thích hợp.
2. Xác định kích thước và kiểm tra tệp có đủ dài cho vùng cần ánh xạ.
3. Tạo mapping cho offset và độ dài mong muốn.
4. Truy cập dữ liệu qua địa chỉ trong vùng ánh xạ.
5. Nếu có ghi, đồng bộ theo yêu cầu và chính sách lưu trữ.
6. Bỏ mapping và đóng handle khi không còn dùng.

Pseudocode khái quát:

~~~text
file = open(path, READ_ONLY)
size = file_size(file)
mapping = map_file(file, offset=0, length=size, READ_ONLY)

for record in records(mapping):
    process(record)

unmap(mapping)
close(file)
~~~

Đây là luồng khái niệm, không phải API dùng chung cho mọi hệ điều hành. Trên POSIX có mmap, munmap và msync; trên Windows có CreateFileMapping, MapViewOfFile, UnmapViewOfFile và các API flush tương ứng. Cần kiểm tra giá trị trả về, lỗi hệ thống và quy tắc căn chỉnh của nền tảng.

### 6.1. Offset phải căn theo trang

API mapping thường yêu cầu offset bắt đầu phải là bội số của granularity hoặc kích thước trang quy định. Nếu ứng dụng muốn ánh xạ dữ liệu bắt đầu tại offset O không căn chỉnh, có thể:

1. Tính offset nền đã căn xuống.
2. Tính độ lệch bên trong vùng ánh xạ.
3. Ánh xạ độ dài đủ bao phủ phần dữ liệu cần đọc.
4. Cộng độ lệch vào con trỏ trả về để lấy địa chỉ logic.

~~~text
aligned_offset = floor(O / page_granularity) * page_granularity
delta = O - aligned_offset
mapping_length = delta + requested_length
logical_pointer = mapping_base + delta
~~~

Không được giả định mọi hệ điều hành đều dùng cùng kích thước trang hoặc cùng granularity cho offset mapping. Lấy giá trị từ API nền tảng và kiểm tra phép tính độ dài không tràn.

### 6.2. Ánh xạ một phần tệp

Với tệp rất lớn, có thể ánh xạ từng cửa sổ (window) thay vì ánh xạ toàn bộ. Ứng dụng giữ một vùng nhỏ, xử lý dữ liệu trong vùng đó, bỏ mapping rồi chuyển sang cửa sổ tiếp theo.

Cách này giúp giới hạn không gian địa chỉ ảo và vùng làm việc, đặc biệt hữu ích trong tiến trình có giới hạn địa chỉ. Đổi lại, chương trình phải quản lý ranh giới block, bản ghi nằm qua hai cửa sổ và thời điểm bỏ mapping. Không được giữ con trỏ tới vùng đã unmap.

## 7. Ghi, dirty pages và tính bền vững

Khi mapping cho phép ghi, thao tác store thường cập nhật trang trong bộ nhớ và đánh dấu trang bẩn. Hệ điều hành có thể ghi trang đó ra tệp sau, theo chính sách writeback. Vì vậy, lệnh ghi vào con trỏ không nhất thiết có nghĩa dữ liệu đã nằm an toàn trên thiết bị lưu trữ.

### 7.1. Shared mapping và private mapping

Trên các API kiểu POSIX, có hai chế độ phổ biến:

- **Shared mapping:** thay đổi có thể được chia sẻ với các mapping khác của cùng tệp và được ghi ra tệp theo chính sách hệ thống.
- **Private mapping:** thay đổi của tiến trình thường dùng cơ chế copy-on-write và không được ghi ngược vào tệp gốc.

Tên gọi và hành vi chi tiết tùy API. Không được dùng private mapping nếu mục tiêu là cập nhật tệp dùng chung, và không được giả định shared mapping tự động cung cấp giao dịch nguyên tử.

### 7.2. Flush không đồng nghĩa với giao dịch

Một API đồng bộ mapping có thể yêu cầu hệ điều hành đẩy các trang bẩn xuống tầng lưu trữ. Tuy nhiên, điều đó không tự động bảo đảm:

- Nhiều trường được ghi như một giao dịch nguyên tử.
- Metadata filesystem và nội dung tệp được ghi theo thứ tự ứng dụng mong muốn.
- Dữ liệu sống sót qua mọi kiểu mất điện hoặc lỗi phần cứng.
- Tiến trình khác không nhìn thấy trạng thái cập nhật dở dang.

Nếu cần độ bền sau sự cố, phải thiết kế thứ tự ghi, flush, journal hoặc write-ahead log, kiểm tra bảo đảm của filesystem và thiết bị. Nếu cần cập nhật nguyên tử, có thể dùng bản ghi có version/checksum, ghi vào vùng mới rồi công bố con trỏ hoặc dùng cơ chế giao dịch phù hợp.

### 7.3. Cạnh tranh khi ghi

Hai tiến trình cùng ghi một vùng ánh xạ có thể ghi đè dữ liệu của nhau. Nếu cập nhật nhiều trường phụ thuộc nhau, một tiến trình đọc giữa chừng có thể thấy trạng thái không nhất quán. Cần khóa, atomic operation, giao thức versioning hoặc phân vùng quyền ghi.

Atomic operation trên một từ máy không tự làm cho một cấu trúc nhiều trường trở thành giao dịch nguyên tử. Cần xác định đơn vị cập nhật và bất biến phải được giữ.

## 8. Các rủi ro về kích thước và vòng đời tệp

### 8.1. Tệp bị thu ngắn trong khi đang ánh xạ

Nếu một tiến trình khác thu ngắn tệp trong khi vùng của tiến trình hiện tại vẫn được ánh xạ, truy cập tới các trang nằm sau kích thước mới có thể gây lỗi. Trên một số hệ thống POSIX, truy cập vùng trang tương ứng có thể phát sinh SIGBUS. Hành vi cụ thể phụ thuộc hệ điều hành và filesystem.

Vì vậy, cần giao thức phối hợp giữa tiến trình đọc và tiến trình thay đổi kích thước. Một cách an toàn là ghi dữ liệu vào tệp mới rồi đổi tên hoặc công bố phiên bản mới theo cơ chế phù hợp, thay vì thu ngắn tệp đang được người khác ánh xạ.

### 8.2. Tệp bị thay thế hoặc thay đổi đồng thời

Mapping thường gắn với đối tượng tệp đã mở, nhưng hành vi khi tệp bị đổi tên, thay thế hoặc sửa từ tiến trình khác có khác biệt theo hệ điều hành và filesystem. Không nên dựa vào đường dẫn hiện tại để suy ra mapping đang trỏ tới phiên bản nội dung nào.

Nếu ứng dụng cần snapshot nhất quán, nên dùng định danh phiên bản, khóa hoặc cơ chế publish file bất biến; tiến trình đọc giữ handle tới phiên bản đã mở.

### 8.3. Tệp rỗng và kích thước không hợp lệ

Tệp có kích thước 0 thường không thể được ánh xạ với độ dài 0 theo cách giống một vùng dữ liệu thông thường trên mọi API. Cần xử lý riêng trường hợp tệp rỗng, kiểm tra offset + length không vượt kích thước tệp và tránh tràn số khi tính vùng ánh xạ.

### 8.4. Con trỏ không được sống lâu hơn mapping

Sau khi bỏ mapping, mọi con trỏ, slice hoặc tham chiếu tới dữ liệu trong vùng đó đều không còn hợp lệ. Không lưu chúng vào cấu trúc khác để dùng sau khi unmap. Nếu cần giữ dữ liệu, sao chép phần cần thiết sang vùng có vòng đời dài hơn.

## 9. Định dạng dữ liệu và tính di động

Memory mapping cho phép đọc byte của tệp như vùng nhớ, nhưng không tự biến byte thành cấu trúc dữ liệu có định dạng ổn định.

### 9.1. Endianness

Một số nguyên nhiều byte có thứ tự byte khác nhau giữa các kiến trúc. Nếu tệp được tạo trên máy little-endian và đọc trên máy big-endian, diễn giải trực tiếp có thể sai. Định dạng tệp nên quy định byte order rõ ràng và chuyển đổi khi cần.

### 9.2. Padding và alignment của struct

Không nên mặc định layout struct trong RAM trùng với layout trong tệp. Trình biên dịch có thể chèn padding, thay đổi alignment hoặc sắp xếp trường theo ABI. Định dạng bền vững nên mô tả offset, độ rộng và cách mã hóa từng trường, thay vì ghi thẳng một struct native không có quy ước.

### 9.3. Con trỏ không phải offset tệp

Địa chỉ ảo của một tiến trình không có ý nghĩa khi tệp được ánh xạ tại địa chỉ khác trong tiến trình khác hoặc lần chạy khác. Không lưu con trỏ native vào tệp để tham chiếu dữ liệu khác trong cùng tệp.

Thay vào đó, lưu offset tương đối từ đầu vùng hoặc từ một cấu trúc gốc:

~~~text
record_offset = 4096
field_address = mapping_base + record_offset
~~~

Offset vẫn có ý nghĩa khi mapping được đặt ở địa chỉ ảo khác, miễn là định dạng và kích thước tệp không đổi. Cần kiểm tra offset nằm trong giới hạn trước khi cộng vào base để tránh truy cập ngoài vùng.

### 9.4. Versioning định dạng

Tệp có thể tồn tại lâu hơn phiên bản chương trình tạo ra nó. Nên có magic number, version, kích thước header, byte order và quy tắc xử lý trường không biết. Khi thay đổi layout, chương trình cần phát hiện phiên bản không tương thích thay vì diễn giải nhầm byte.

## 10. So sánh mmap với buffered I/O

Không có phương án nào luôn nhanh hơn. Hai cách có chi phí khác nhau:

| Tiêu chí | Memory mapping | Buffered I/O |
|---|---|---|
| Cách truy cập | Load/store qua địa chỉ ảo | Gọi read/write trên buffer |
| Nạp dữ liệu | Thường theo trang khi chạm tới | Theo yêu cầu đọc vào buffer |
| Chi phí lần đầu | Có thể phát sinh page fault | Có system call và I/O trong read |
| Truy cập ngẫu nhiên | Thuận tiện qua offset/pointer, nhưng vẫn chịu page fault | Cần seek/pread hoặc lớp cache |
| Quét tuần tự | Có thể tận dụng readahead và page cache | Có thể dùng buffer lớn và đọc trước |
| Quản lý vòng đời | Phải quản lý mapping và con trỏ | Quản lý buffer do ứng dụng cấp |
| Ghi dữ liệu | Dirty pages và writeback | Buffering, write và flush |
| Xử lý lỗi | Fault có thể xuất hiện khi chạm trang | Lỗi thường được trả về từ lời gọi I/O |
| Không gian địa chỉ | Cần vùng địa chỉ ảo đủ lớn | Có thể xử lý bằng buffer nhỏ |

Memory mapping có thể giảm số lần sao chép dữ liệu giữa kernel và buffer ứng dụng trong một số đường đi, nhưng không phải mọi truy cập đều zero-copy theo nghĩa tuyệt đối. CPU vẫn phải đọc dữ liệu qua cache hierarchy; trang có thể cần được nạp; dữ liệu có thể phải chuyển đổi hoặc sao chép cho định dạng ứng dụng.

Buffered I/O cho phép kiểm soát kích thước buffer, xử lý lỗi đọc theo từng lời gọi và giới hạn lượng dữ liệu giữ trong RAM. Với workload tuần tự, đọc theo block lớn có thể rất hiệu quả. Với workload ngẫu nhiên, mmap thuận tiện về API nhưng không loại bỏ độ trễ I/O.

## 11. Khi nào nên dùng memory mapping?

Memory mapping đáng cân nhắc khi:

- Tệp có cấu trúc truy cập theo offset và có thể ánh xạ thành vùng địa chỉ.
- Có nhiều truy vấn ngẫu nhiên hoặc nhiều lần đọc lại cùng vùng, tận dụng page cache.
- Cần chia sẻ vùng dữ liệu đọc giữa nhiều tiến trình.
- Dữ liệu lớn và ứng dụng chỉ chạm vào một phần tệp trong mỗi lần chạy.
- Có thể quản lý rõ vòng đời mapping, kích thước tệp và quyền truy cập.

Buffered I/O có thể phù hợp hơn khi:

- Ứng dụng quét tuần tự và muốn kiểm soát rõ kích thước buffer.
- Cần xử lý tệp lớn trên không gian địa chỉ hạn chế.
- Tệp thường xuyên bị thay đổi kích thước hoặc thay thế.
- Cần xử lý lỗi I/O theo từng thao tác thay vì xử lý fault tại điểm truy cập bộ nhớ.
- Định dạng cần giải mã theo luồng và không có truy cập theo offset thuận tiện.

Một ứng dụng có thể kết hợp cả hai: dùng mmap cho chỉ mục hoặc vùng dữ liệu truy cập ngẫu nhiên, dùng buffered I/O cho luồng tuần tự hoặc ghi log.

## 12. Đo hiệu năng đúng cách

Benchmark memory mapping cần tách các trạng thái:

1. **Cold cache:** dữ liệu chưa có trong page cache; đo được nhiều chi phí I/O hơn.
2. **Warm cache:** dữ liệu đã được đọc gần đây và còn trong RAM; kết quả chủ yếu phản ánh truy cập bộ nhớ, TLB và CPU.
3. **First touch:** đo riêng thời gian chạm trang lần đầu sau mapping.
4. **Steady state:** đo sau khi mapping và dữ liệu đã được truy cập theo workload đại diện.
5. **Writeback:** nếu có ghi, đo cả thời gian ghi và thời gian flush/sync, không chỉ thời gian store vào vùng nhớ.

Các chỉ số nên theo dõi:

- Thời gian tạo mapping.
- Số minor fault và major fault.
- Byte đọc/ghi từ thiết bị.
- Page cache và RSS của tiến trình.
- TLB miss, cache miss nếu công cụ hỗ trợ.
- Thông lượng và độ trễ p50, p95, p99.
- Thời gian flush và độ trễ công bố phiên bản mới.

Không nên xóa page cache trên máy dùng chung hoặc môi trường production chỉ để tạo benchmark cold-cache. Dùng dữ liệu, máy thử nghiệm và phương pháp cô lập phù hợp; ghi rõ cache state để người khác có thể diễn giải kết quả.

## 13. Các lỗi triển khai thường gặp

### Cho rằng mapping đã nạp toàn bộ tệp

Mapping thường chỉ thiết lập vùng địa chỉ và metadata. Dữ liệu có thể được nạp khi chạm trang. Hãy đo first-touch và page fault thay vì chỉ đo thời gian gọi API mapping.

### Cho rằng truy cập con trỏ luôn là RAM access

Một load có thể gây page fault và I/O nếu trang chưa hiện diện. Số phép toán CPU thấp không đồng nghĩa số I/O thấp.

### Dùng mẫu truy cập ngẫu nhiên trên dữ liệu lớn mà không đo

Truy cập ngẫu nhiên có thể làm page cache hoạt động kém và gây fault liên tục. Hãy đo số trang, working set, locality và so sánh với B-tree hoặc chỉ mục theo block.

### Không kiểm tra kích thước tệp

Offset hoặc length sai có thể tạo mapping không hợp lệ. Tệp bị thu ngắn trong lúc mapping còn sống có thể gây lỗi khi truy cập. Hãy kiểm tra kích thước, đồng bộ vòng đời và không giả định nội dung luôn ổn định.

### Ghi nhưng không đồng bộ theo yêu cầu

Store vào mapping không đồng nghĩa dữ liệu đã bền vững. Nếu cần bảo đảm sau sự cố, phải thiết kế flush, thứ tự ghi và giao thức phục hồi.

### Lưu con trỏ native trong tệp

Con trỏ chỉ có ý nghĩa trong không gian địa chỉ của một tiến trình tại một thời điểm. Dùng offset tương đối và kiểm tra phạm vi để dữ liệu có thể được ánh xạ ở địa chỉ khác.

### Dùng mapping sau khi đã unmap

Con trỏ tới vùng đã bỏ mapping không còn hợp lệ. Cần kiểm soát ownership và vòng đời để không có luồng nào tiếp tục đọc hoặc ghi vùng đó.

### Bỏ qua định dạng và byte order

Ánh xạ không tự xử lý endianness, padding hoặc versioning. Định dạng tệp phải được định nghĩa độc lập với layout native của chương trình.

## 14. Quy trình thiết kế hệ thống dùng tệp ánh xạ

1. **Xác định workload:** quét tuần tự, truy cập ngẫu nhiên, đọc lặp, ghi hay chia sẻ nhiều tiến trình?
2. **Thiết kế layout tệp:** bản ghi cố định, offset, index, byte order và version.
3. **Chọn đơn vị mapping:** toàn tệp hay cửa sổ; kiểm tra page alignment và không gian địa chỉ.
4. **Chọn chính sách truy cập:** đọc-only, shared writable hay private copy-on-write.
5. **Xác định bất biến:** ranh giới bản ghi, offset hợp lệ, version và trạng thái dữ liệu.
6. **Thiết kế đồng bộ:** khóa, atomic operation, publish phiên bản, flush và phục hồi.
7. **Quản lý vòng đời:** mở, map, truy cập, unmap, đóng tệp; không để con trỏ sống quá mapping.
8. **Phân tích I/O:** số trang, số block, locality, readahead và working set.
9. **Benchmark:** cold/warm cache, first-touch, steady-state và writeback trên dữ liệu đại diện.
10. **So sánh phương án:** mmap, buffered I/O và cấu trúc ngoài bộ nhớ như B-tree/CSR tùy truy vấn.

## 15. Ghi nhớ

Memory mapping cho phép truy cập nội dung tệp qua địa chỉ ảo và thường nạp trang theo nhu cầu. Nó làm API truy cập giống thao tác trên mảng, nhưng không biến thiết bị lưu trữ thành RAM: page fault, I/O, page cache, page table, TLB và writeback vẫn tồn tại. Mẫu truy cập tuần tự, ngẫu nhiên và stride lớn tạo ra chi phí rất khác nhau.

Khi dùng mmap, cần quản lý page alignment, kích thước tệp, cửa sổ mapping, vòng đời con trỏ, quyền ghi, đồng bộ và định dạng byte độc lập với địa chỉ tiến trình. Với dữ liệu ngoài bộ nhớ, hãy phân tích cả số phép toán CPU lẫn số lần chuyển block; B-tree hoặc cấu trúc theo block có thể giảm I/O tốt hơn chỉ thay buffered I/O bằng mmap. Chọn cách truy cập bằng benchmark có phân biệt cold cache, warm cache và writeback để không nhầm chi phí được trì hoãn với chi phí đã biến mất.
