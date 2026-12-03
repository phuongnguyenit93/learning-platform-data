# Mở, tạo, đọc, ghi, đổi tên và đóng tệp

> **Chương:** Hệ thống tệp
> **Phạm vi:** Runtime của chương trình và phần mềm nói chung, độc lập với ngôn ngữ lập trình. Bài học mô tả cách chương trình làm việc với tệp thông qua hệ điều hành và runtime: từ đường dẫn, mở hoặc tạo, nhận handle, đọc/ghi dữ liệu, đổi tên và kết thúc sử dụng. Tên API cụ thể khác nhau giữa nền tảng, nhưng các khái niệm về tài nguyên, trạng thái, lỗi và tính bền vững có thể áp dụng rộng rãi.

## 1. Vì sao chương trình cần thao tác với tệp?

Tệp là một cách lưu dữ liệu có tên trên hệ thống lưu trữ để chương trình có thể sử dụng qua nhiều lần chạy hoặc chia sẻ với tiến trình khác. Chương trình có thể đọc cấu hình, tải tài liệu, ghi log, lưu kết quả, tạo cache hoặc cập nhật dữ liệu nghiệp vụ.

Một thao tác tệp thường đi qua nhiều lớp:

- Chương trình xác định tên hoặc đường dẫn của tệp.
- Runtime kiểm tra tham số và gọi API của hệ điều hành.
- Hệ điều hành phân giải đường dẫn, kiểm tra quyền và tạo hoặc tìm đối tượng tệp.
- Hệ điều hành trả về một handle hoặc descriptor để chương trình thao tác.
- Các lần đọc/ghi sử dụng handle đó.
- Chương trình flush dữ liệu khi cần, rồi đóng handle.

Đổi tên thường là thao tác trên namespace của hệ thống tệp: nó thay đổi tên liên kết đến đối tượng tệp, không nhất thiết mở nội dung tệp rồi ghi lại toàn bộ dữ liệu.

Sau bài học, bạn cần có khả năng:

1. Phân biệt đường dẫn, đối tượng tệp và handle/descriptor.
2. Chọn cách mở hoặc tạo tệp phù hợp với mục đích.
3. Hiểu read/write có thể hoàn tất một phần và cần lặp lại.
4. Phân biệt buffer của chương trình, buffer của hệ điều hành và tính bền vững trên thiết bị.
5. Giải thích đổi tên, thay thế tệp và giới hạn của tính nguyên tử.
6. Đóng tài nguyên đúng cách và xử lý lỗi trong toàn bộ vòng đời.
7. Nhận diện rủi ro khi nhiều tiến trình cùng thao tác hoặc khi đường dẫn không đáng tin cậy.

## 2. Các khái niệm cơ bản của hệ thống tệp

**Hệ thống tệp (file system)** tổ chức dữ liệu lưu trữ thành các đối tượng và namespace để chương trình có thể tìm, tạo, đọc, ghi, đổi tên hoặc xóa chúng. Một tệp thông thường có nội dung, metadata và một hoặc nhiều tên liên kết tùy hệ thống.

Các khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Path / đường dẫn | Tên dùng để tìm một đối tượng trong namespace |
| File object / đối tượng tệp | Đối tượng mà hệ điều hành quản lý, có nội dung và metadata |
| Handle / descriptor | Tham chiếu đang mở mà tiến trình dùng để thao tác |
| Offset / vị trí | Vị trí hiện tại hoặc vị trí chỉ định trong nội dung tệp |
| Metadata | Kích thước, quyền, thời gian, loại, định danh và thuộc tính khác |
| Directory / thư mục | Namespace chứa các mục được đặt tên |

Path và handle không giống nhau. Path là cách tìm đối tượng; handle là quyền truy cập đang mở tới đối tượng đã được hệ điều hành phân giải. Sau khi mở, một số thay đổi tên hoặc thư mục có thể không làm handle đang mở mất hiệu lực.

## 3. Path, file object và handle

Giả sử chương trình mở một tệp bằng đường dẫn:

~~~text
path = "/data/report.bin"
handle = open(path, READ)
~~~

Hệ điều hành phân giải path trong namespace hiện tại, kiểm tra quyền và trả handle nếu thành công. Các lần đọc sau đó thường dùng handle, không cần phân giải lại path cho từng lần đọc.

### 3.1. Một đối tượng có thể có nhiều đường dẫn

Trên một số hệ thống, nhiều tên có thể liên kết đến cùng một đối tượng tệp, ví dụ hard link. Symbolic link lại là một mục tên trỏ đến đường dẫn khác. Vì vậy, hai path khác nhau có thể dẫn đến cùng đối tượng; và một path có thể thay đổi ý nghĩa khi namespace thay đổi.

### 3.2. Handle là tài nguyên có vòng đời

Handle thường gắn với tài nguyên của tiến trình hoặc runtime. Nó có thể tiêu thụ descriptor slot, kernel object, bộ nhớ đệm và trạng thái truy cập. Nếu chương trình mở tệp nhưng không đóng, tài nguyên có thể tích lũy và cuối cùng làm cạn giới hạn handle.

### 3.3. Đóng handle không nhất thiết xóa tệp

Close kết thúc một phiên truy cập đang mở. Nó không đồng nghĩa xóa nội dung hoặc bỏ tên tệp khỏi thư mục. Tệp thường vẫn tồn tại sau khi handle được đóng, trừ khi chương trình thực hiện thao tác xóa riêng hoặc hệ thống có semantics đặc thù.

## 4. Vòng đời thao tác tệp

Một vòng đời thường gặp:

~~~mermaid
stateDiagram-v2
    [*] --> PathKnown
    PathKnown --> Opening
    Opening --> Open: Thành công
    Opening --> Failed: Lỗi
    Open --> Reading
    Open --> Writing
    Reading --> Open: Đọc xong / tiếp tục
    Writing --> Open: Ghi xong / tiếp tục
    Open --> Flushing: Cần đồng bộ dữ liệu
    Flushing --> Open: Hoàn tất
    Open --> Closing
    Closing --> Closed
    Failed --> Closed: Dọn tài nguyên nếu có
    Closed --> [*]
~~~

Đây là mô hình khái niệm. Một chương trình có thể mở ở chế độ chỉ đọc, chỉ ghi hoặc đọc/ghi; có thể flush nhiều lần; và một số thao tác có thể thất bại trước khi handle được tạo.

### 4.1. Các bước và trách nhiệm

| Bước | Trách nhiệm của chương trình | Trách nhiệm của hệ điều hành/runtime |
|---|---|---|
| Chuẩn bị path | Xác định tệp dự kiến | Cung cấp namespace và quy tắc phân giải |
| Open/create | Chọn quyền và chế độ | Kiểm tra quyền, chia sẻ và tạo handle |
| Read/write | Cấp buffer và xử lý kết quả | Thực hiện truy cập theo API |
| Flush/sync | Chọn mức bền vững cần thiết | Đẩy dữ liệu theo semantics nền tảng |
| Rename | Chọn tên đích và xử lý xung đột | Cập nhật namespace theo quy tắc hệ thống |
| Close | Kết thúc sử dụng và kiểm tra lỗi | Giải phóng trạng thái handle |

## 5. Mở tệp (open)

Open yêu cầu hệ điều hành mở một đối tượng tệp theo path và các quyền/chế độ truy cập. Khi thành công, chương trình nhận handle hoặc descriptor để dùng cho những thao tác tiếp theo.

Các lựa chọn thường gặp:

- Read: chỉ đọc nội dung.
- Write: chỉ ghi nội dung.
- Read-write: cho phép cả đọc và ghi.
- Append: ghi ở cuối tệp theo semantics của API.
- Shared hoặc exclusive access: quy định khả năng chia sẻ handle với tiến trình khác.
- Synchronous hoặc asynchronous mode: ảnh hưởng cách thao tác chờ hoàn tất.

Tên và tổ hợp mode phụ thuộc nền tảng. Một API có thể tách quyền truy cập khỏi creation disposition; API khác gộp chúng trong một tham số.

### 5.1. Open không nhất thiết tạo tệp

Một thao tác open có thể chỉ mở tệp đã tồn tại. Nếu tệp không tồn tại, nó có thể thất bại. Muốn tạo tệp, chương trình phải chọn creation mode hoặc gọi thao tác create phù hợp.

### 5.2. Quyền truy cập và quyền chia sẻ

Quyền truy cập mô tả chương trình muốn đọc, ghi hoặc thao tác metadata. Quyền chia sẻ mô tả liệu tiến trình khác có thể mở cùng tệp trong lúc handle hiện tại đang tồn tại hay không. Hai khái niệm này khác nhau.

Một hệ thống có thể cho phép nhiều reader, giới hạn writer hoặc dùng cơ chế lock riêng. Không nên giả định rằng mở được tệp đồng nghĩa chương trình có quyền ghi độc quyền.

### 5.3. Vị trí đọc/ghi ban đầu

Khi mở tệp, vị trí hiện tại thường bắt đầu ở đầu tệp, nhưng append mode hoặc API đặc thù có thể thay đổi hành vi. Một số API cho phép đọc/ghi theo offset tường minh, không dùng một file position dùng chung.

## 6. Tạo tệp (create) và các chế độ tạo

Tạo tệp là thao tác tạo một mục mới trong namespace và khởi tạo đối tượng lưu trữ tương ứng. Một số API thực hiện create qua open với creation disposition; một số cung cấp thao tác riêng.

Các chế độ thường gặp:

| Chế độ | Hành vi khái quát | Khi nào dùng |
|---|---|---|
| Create new / exclusive create | Chỉ tạo nếu tên chưa tồn tại; nếu đã tồn tại thì báo lỗi | Tạo file mới mà không ghi đè dữ liệu cũ |
| Create or open | Mở nếu đã có, tạo nếu chưa có | Tệp trạng thái hoặc cấu hình cần tồn tại |
| Truncate or create | Tạo nếu chưa có; nếu đã có thì làm rỗng nội dung | Ghi lại toàn bộ nội dung từ đầu |
| Open existing | Chỉ mở đối tượng đã có | Đọc hoặc cập nhật tệp đã tồn tại |
| Append or create | Mở để thêm ở cuối hoặc tạo mới | Log hoặc dữ liệu dạng append |

Các tên trên mô tả ý tưởng chung. Hãy xem tài liệu API để biết chính xác hành vi khi đích đã tồn tại, khi symbolic link xuất hiện và khi nhiều tiến trình tạo cùng lúc.

### 6.1. Exclusive create giúp tránh ghi đè ngoài ý muốn

Nếu chương trình cần tên mới duy nhất, thao tác kiểm tra path chưa tồn tại rồi mới tạo bằng hai bước riêng có race condition: tiến trình khác có thể tạo tệp giữa hai bước. Exclusive create yêu cầu hệ điều hành kiểm tra và tạo như một thao tác phối hợp, giúp tránh tình huống đó theo semantics nền tảng.

### 6.2. Truncate là thao tác phá hủy nội dung hiện có

Truncate đưa kích thước tệp về 0 hoặc một kích thước được chỉ định. Nếu chương trình mở tệp với chế độ truncate trước khi chắc chắn dữ liệu mới đã sẵn sàng, một lỗi về sau có thể khiến nội dung cũ đã mất mà nội dung mới chưa được ghi hoàn chỉnh.

Với dữ liệu quan trọng, nên cân nhắc ghi ra tệp tạm rồi thay thế bằng rename theo quy trình phù hợp.

## 7. Đọc tệp (read)

Read lấy một lượng dữ liệu từ tệp vào buffer do chương trình cung cấp hoặc buffer do runtime quản lý. API thường nhận handle, buffer, số byte muốn đọc và có thể cả offset.

Ví dụ khái niệm:

~~~text
handle = open(path, READ)
buffer = allocate_buffer(4096)
count = read(handle, buffer, 4096)
process(buffer[0:count])
close(handle)
~~~

Kết quả read thường cho biết số byte thực sự đã đọc. Không nên mặc định một lần gọi luôn lấp đầy buffer.

### 7.1. Đọc một phần (partial read)

Một lần đọc có thể trả ít byte hơn số byte yêu cầu vì dữ liệu hiện có, giới hạn API, trạng thái thiết bị hoặc đặc điểm của loại handle. Với tệp thông thường, việc đọc có thể cần nhiều lần gọi để lấy đủ dữ liệu mong muốn.

Nếu chương trình cần đọc chính xác N byte, nó phải lặp cho đến khi đủ N byte hoặc gặp EOF/lỗi:

~~~text
total = 0
while total < N:
    count = read(handle, buffer[total:N])
    if count == 0:
        xử_lý_EOF_hoặc_kết_thúc_sớm()
    total = total + count
~~~

Đây là pseudocode. Một API có thể báo EOF bằng số byte 0, mã trạng thái riêng hoặc exception; cần tuân theo hợp đồng cụ thể.

### 7.2. End of file (EOF)

EOF biểu thị không còn byte nào để đọc tại vị trí hiện tại theo trạng thái tệp/stream. EOF không nhất thiết là lỗi. Một lần đọc trả dữ liệu cuối cùng chưa chắc đã đồng thời báo EOF; lần đọc kế tiếp mới có thể xác nhận đã đến cuối.

### 7.3. Tệp có thể thay đổi trong lúc đọc

Nếu tiến trình khác ghi, truncate hoặc thay thế tệp trong lúc chương trình đọc, kết quả phụ thuộc cơ chế chia sẻ, khóa và semantics hệ thống. Không nên giả định một lượt đọc dài tự động nhận được snapshot nhất quán nếu không có bảo đảm tương ứng.

## 8. Ghi tệp (write)

Write chuyển dữ liệu từ buffer của chương trình hoặc runtime vào tệp thông qua handle. API thường trả số byte đã chấp nhận hoặc mã trạng thái.

~~~text
handle = open(path, WRITE)
count = write(handle, data, data_length)
close(handle)
~~~

Một lần write thành công không nhất thiết có nghĩa dữ liệu đã bền vững trên thiết bị lưu trữ. Nó có thể chỉ được sao chép vào buffer của runtime hoặc cache của hệ điều hành.

### 8.1. Ghi một phần (partial write)

Một lần write có thể chấp nhận ít byte hơn số byte được yêu cầu. Chương trình cần kiểm tra số byte trả về và tiếp tục từ phần chưa ghi nếu hợp đồng API yêu cầu.

~~~text
total = 0
while total < data_length:
    count = write(handle, data[total:data_length])
    if count <= 0:
        xử_lý_lỗi_hoặc_không_tiến_triển()
    total = total + count
~~~

Không được lặp vô hạn nếu write liên tục trả 0 hoặc lỗi tạm thời. Cần phân biệt lỗi có thể thử lại, trạng thái chờ và lỗi không thể phục hồi.

### 8.2. Append và nhiều writer

Append mode thường yêu cầu ghi ở cuối tệp theo semantics của hệ thống. Tuy vậy, không nên suy ra mọi chuỗi ghi lớn từ nhiều tiến trình sẽ tự động trở thành một record không bị xen kẽ. Mức atomicity phụ thuộc loại tệp, API, kích thước ghi và hệ điều hành.

Nếu nhiều writer cần tạo record nhất quán, có thể cần lock, một writer chuyên trách, định dạng record có length/checksum hoặc giao thức append được thiết kế cho nền tảng.

## 9. File offset và truy cập ngẫu nhiên

File offset là vị trí mà thao tác đọc/ghi kế tiếp sử dụng. Một số API duy trì offset hiện tại trên handle; API khác cho phép chỉ định offset tường minh cho từng thao tác.

Ví dụ:

~~~text
seek(handle, 1024)
count = read(handle, buffer, 256)
~~~

Thao tác seek thay đổi vị trí hiện tại trong mô hình dùng offset chung. Đọc/ghi theo offset tường minh có thể hữu ích khi nhiều worker truy cập các vùng khác nhau mà không tranh chấp một vị trí dùng chung.

### 9.1. Offset dùng chung có thể gây race

Nếu nhiều luồng dùng cùng một handle có file position chung, một luồng có thể thay đổi offset giữa lúc luồng khác chuẩn bị đọc. Kết quả phụ thuộc semantics API và đồng bộ. Cách xử lý gồm dùng handle riêng, thao tác positioned I/O, hoặc khóa quanh cặp seek/read.

### 9.2. Kích thước tệp và offset

Ghi ở offset vượt quá cuối tệp có thể tạo khoảng trống (sparse region) hoặc được xử lý theo quy tắc riêng. Truncate thay đổi kích thước tệp nhưng không nhất thiết thay đổi mọi handle đang mở theo cùng cách ở mọi hệ thống. Cần xác minh hành vi cụ thể nếu nhiều tiến trình cùng truy cập.

## 10. Tệp là byte; encoding là quy ước ở lớp dữ liệu

Ở tầng hệ thống, nội dung tệp thường được đọc/ghi như chuỗi byte. Văn bản là cách diễn giải các byte theo encoding như UTF-8 hoặc một encoding khác.

Ví dụ, khi ghi văn bản:

1. Chuyển ký tự thành byte theo encoding đã chọn.
2. Ghi toàn bộ byte, xử lý partial write.
3. Khi đọc, thu thập byte và giải mã theo cùng encoding.

Không nên giả định một lần read tương ứng một ký tự hoặc một dòng. Một ký tự mã hóa có thể gồm nhiều byte; một lần đọc có thể kết thúc giữa một ký tự hoặc giữa một record.

### 10.1. Text mode và binary mode

Một số runtime phân biệt text mode và binary mode. Text mode có thể chuyển đổi newline hoặc encoding theo nền tảng; binary mode giữ byte theo cách ít biến đổi hơn. API cụ thể có thể cung cấp lớp text reader/writer ở phía trên byte stream.

Khi cần định dạng nhị phân, hash, checksum hoặc giao thức chính xác từng byte, phải kiểm soát các phép chuyển đổi và dùng chế độ phù hợp.

## 11. Buffering, flush và durability

Dữ liệu có thể đi qua nhiều lớp trước khi thực sự bền vững:

~~~mermaid
flowchart TD
    A[Buffer của ứng dụng] --> B[Buffer của runtime hoặc thư viện]
    B --> C[Page cache của hệ điều hành]
    C --> D[Controller / thiết bị lưu trữ]
    D --> E[Phương tiện lưu trữ bền vững]
~~~

Các lớp này giúp gom nhiều lần ghi nhỏ thành thao tác hiệu quả hơn. Nhưng chúng cũng có nghĩa write hoàn tất chưa chắc dữ liệu đã được lưu bền vững.

### 11.1. Flush

Flush thường yêu cầu lớp buffer phía ứng dụng hoặc runtime đẩy dữ liệu đang giữ xuống lớp thấp hơn. Flush có thể làm dữ liệu tới hệ điều hành nhưng không nhất thiết bảo đảm dữ liệu đã nằm an toàn trên phương tiện lưu trữ.

### 11.2. Sync hoặc durable flush

Một số hệ thống cung cấp thao tác đồng bộ dữ liệu và metadata xuống thiết bị lưu trữ theo mức bảo đảm cụ thể. Có thể cần đồng bộ nội dung, kích thước, metadata và cả thư mục chứa mục tên sau khi tạo hoặc rename.

Tên API và bảo đảm khác nhau theo hệ điều hành, filesystem, driver và thiết bị. Thiết bị có thể có cache ghi riêng; vì vậy phải xem tài liệu nền tảng và yêu cầu durability thực tế.

### 11.3. Flush không thay thế close

Flush đẩy dữ liệu qua một ranh giới buffer theo hợp đồng. Close kết thúc handle và có thể tự flush một số buffer, nhưng không nên dựa vào close để thay thế mọi yêu cầu durability. Nếu dữ liệu quan trọng, hãy gọi đúng thao tác sync cần thiết và kiểm tra lỗi.

## 12. Đổi tên tệp (rename)

Rename thay đổi một mục tên trong namespace của hệ thống tệp. Thao tác thường nhận path nguồn và path đích, sau đó yêu cầu hệ điều hành đổi tên hoặc di chuyển mục đó theo quy tắc nền tảng.

~~~text
rename("/data/report.tmp", "/data/report.bin")
~~~

Rename thường không cần đọc toàn bộ nội dung tệp rồi ghi lại. Trong cùng filesystem, hệ điều hành có thể cập nhật metadata của namespace để tên mới trỏ đến đối tượng hiện có.

### 12.1. Đích đã tồn tại

Hành vi khi path đích đã tồn tại phụ thuộc API và hệ điều hành:

- Có API từ chối và trả lỗi.
- Có API cho phép thay thế mục đích.
- Có API cung cấp cờ riêng để kiểm soát replace.
- Một số loại đối tượng hoặc kiểu filesystem có giới hạn đặc biệt.

Chương trình phải quyết định rõ có cho phép ghi đè hay không. Không nên giả định mọi rename đều thay thế đích hoặc mọi rename đều thất bại nếu đích tồn tại.

### 12.2. Rename trong cùng filesystem và khác filesystem

Đổi tên trong cùng filesystem thường có thể được thực hiện như một thay đổi namespace nhanh. Nếu nguồn và đích nằm trên filesystem hoặc volume khác nhau, API có thể từ chối vì không thể thực hiện rename nguyên bản xuyên ranh giới đó.

Một số thư viện cung cấp thao tác move cấp cao: nếu rename không thực hiện được, chúng có thể sao chép dữ liệu sang đích rồi xóa nguồn. Khi đó thao tác không còn có cùng đặc tính nguyên tử, thời gian hay khả năng phục hồi như rename trong cùng filesystem.

### 12.3. Handle đang mở và tên tệp

Trên một số hệ thống, handle đang mở tiếp tục truy cập đối tượng ngay cả khi tên của nó được đổi. Trên hệ thống khác, quy tắc chia sẻ hoặc xóa/đổi tên có thể ngăn thao tác khi còn handle đang mở. Cần xem semantics cụ thể thay vì suy ra từ một nền tảng.

## 13. Atomic rename và thay thế an toàn

Trong cùng filesystem, một rename được hỗ trợ như thao tác nguyên tử thường giúp observer thấy tên cũ hoặc tên mới, thay vì thấy một trạng thái trung gian mà tệp đích chỉ chứa một nửa nội dung. Đây là cơ sở của mẫu ghi tệp tạm rồi thay thế.

~~~mermaid
flowchart TD
    A[Ghi nội dung mới vào temp] --> B[Kiểm tra write hoàn tất]
    B --> C[Flush và sync temp nếu cần]
    C --> D[Rename temp sang tên chính]
    D --> E[Sync thư mục nếu yêu cầu durability]
    E --> F[Đóng handle và hoàn tất]
~~~

Quy trình khái niệm:

1. Tạo tệp tạm trong cùng filesystem với tệp đích.
2. Ghi đầy đủ nội dung mới và xử lý partial write.
3. Flush và sync nội dung nếu yêu cầu chịu được mất điện.
4. Đổi tên tệp tạm sang tên chính bằng API có semantics replace phù hợp.
5. Nếu cần bảo đảm sau crash, đồng bộ metadata thư mục theo yêu cầu nền tảng.
6. Đóng handle và xử lý mọi lỗi.

### 13.1. Atomic visibility không đồng nghĩa durability

Atomic rename có thể bảo vệ cách observer nhìn thấy thay đổi namespace, nhưng không tự bảo đảm nội dung mới đã bền vững sau mất điện. Độ bền vững cần đồng bộ dữ liệu và metadata theo hợp đồng filesystem/OS.

### 13.2. Tệp tạm phải ở đúng filesystem

Nếu tệp tạm nằm trên filesystem khác, rename có thể thất bại hoặc thư viện chuyển sang copy-and-delete. Muốn dùng tính nguyên tử của rename, hãy tạo tệp tạm trong cùng filesystem và kiểm tra API replace.

### 13.3. Rename không giải quyết xung đột logic

Hai tiến trình cùng cập nhật một tệp vẫn có thể ghi đè kết quả của nhau nếu không có lock, version check hoặc giao thức phối hợp. Atomic rename chỉ giải quyết một phần tính nhất quán của thao tác thay tên, không tự cung cấp transaction cho toàn bộ nghiệp vụ.

## 14. Đóng tệp (close)

Close kết thúc việc sử dụng handle và yêu cầu runtime/hệ điều hành giải phóng trạng thái tài nguyên tương ứng.

~~~text
handle = open(path, READ)
try:
    process(read_all(handle))
finally:
    close(handle)
~~~

Ví dụ dùng finally để thể hiện ý tưởng cleanup bất kể đường chạy thành công hay phát sinh lỗi. Nhiều runtime có cơ chế tương đương như scope guard, defer hoặc resource manager.

### 14.1. Close có thể báo lỗi

Một số lỗi ghi có thể chỉ được phát hiện khi buffer được flush hoặc khi close. Vì vậy, close của handle ghi có thể trả lỗi. Nếu dữ liệu quan trọng, chương trình phải kiểm tra kết quả close thay vì bỏ qua.

### 14.2. Không đóng hai lần hoặc dùng sau close

Sau khi close thành công, handle không còn hợp lệ theo hợp đồng. Dùng lại có thể gây lỗi; nếu hệ thống tái sử dụng số descriptor, một handle cũ còn sót có nguy cơ vô tình tham chiếu tài nguyên mới. Cần đặt handle về trạng thái không hợp lệ sau khi đóng và tránh double close.

### 14.3. Đóng không đồng nghĩa xóa

Close giải phóng phiên truy cập. Xóa tệp là thao tác namespace riêng. Trên một số hệ thống, xóa tên khi còn handle mở có thể được phép và nội dung chỉ thực sự được thu hồi khi không còn tham chiếu; hệ thống khác có quy tắc chia sẻ khác.

## 15. Xử lý lỗi trong vòng đời tệp

Thao tác tệp có thể thất bại ở nhiều giai đoạn:

| Giai đoạn | Ví dụ lỗi | Cách xử lý |
|---|---|---|
| Phân giải path | Không tồn tại, thành phần path sai | Kiểm tra đầu vào và báo lỗi phù hợp |
| Open/create | Không đủ quyền, xung đột chia sẻ, hết handle | Xác định nguyên nhân; thử lại chỉ khi lỗi tạm thời |
| Read | Lỗi thiết bị, file bị thay đổi, EOF | Phân biệt EOF với lỗi; quyết định có thể tiếp tục không |
| Write | Hết dung lượng, quota, lỗi thiết bị, partial write | Theo dõi số byte đã ghi; tránh lặp vô hạn |
| Flush/sync | Thiết bị hoặc filesystem báo lỗi | Không tuyên bố dữ liệu đã bền vững |
| Rename | Đích tồn tại, khác volume, quyền bị từ chối | Kiểm tra semantics và phục hồi |
| Close | Lỗi flush hoặc giải phóng | Ghi nhận lỗi, không bỏ qua khi dữ liệu quan trọng |

### 15.1. Lỗi sau khi đã ghi một phần

Nếu write thất bại sau khi một phần dữ liệu đã được chấp nhận, tệp có thể chứa nội dung dở dang. Chương trình cần biết số byte đã ghi, quyết định có thể tiếp tục, truncate, xóa tệp tạm hay phục hồi từ checkpoint.

### 15.2. Thử lại cần có điều kiện

Một lỗi tạm thời có thể cho phép retry sau backoff. Nhưng retry một thao tác không idempotent có thể ghi lặp dữ liệu hoặc tạo thêm tệp. Cần xác định thao tác có thể lặp an toàn không, có idempotency key hay có cách kiểm tra trạng thái sau lỗi không.

### 15.3. Giữ lỗi gốc khi cleanup

Cleanup cũng có thể thất bại. Nếu thao tác chính đã lỗi và close cũng lỗi, hệ thống cần chính sách giữ cả hai lỗi hoặc ưu tiên lỗi chính nhưng vẫn ghi nhận lỗi cleanup. Không nên để lỗi cleanup âm thầm che mất nguyên nhân ban đầu.

## 16. Nhiều luồng hoặc tiến trình cùng thao tác một tệp

Một tệp có thể được nhiều thread hoặc process mở cùng lúc. Việc mỗi bên có handle riêng không tự động tạo ra một giao thức nhất quán cho dữ liệu.

Các tình huống thường gặp:

- Hai writer cùng ghi vào một vùng hoặc cùng offset.
- Một reader đọc trong khi writer đang truncate hoặc thay nội dung.
- Hai tiến trình cùng tạo hoặc đổi tên một path.
- Một tiến trình đóng hoặc xóa tên trong khi tiến trình khác vẫn đang dùng handle.
- Nhiều worker cùng append record vào một log.

### 16.1. Lock và phạm vi bảo vệ

Lock có thể phối hợp các tiến trình hoặc luồng, nhưng phải xác định rõ phạm vi bảo vệ: toàn bộ tệp, một record, một vùng byte hay một bước cập nhật namespace. Một lock chỉ có tác dụng nếu tất cả bên liên quan cùng tuân theo giao thức.

Một số hệ thống cung cấp file lock hoặc byte-range lock; một số dùng lock bên ngoài như mutex, database transaction hay lock service. Semantics về advisory/mandatory, process/thread ownership và thời điểm giải phóng khác nhau.

### 16.2. Không giả định write lớn là một transaction

Write có thể bị partial, bị xen kẽ với writer khác hoặc thất bại sau một phần dữ liệu. Nếu cần một record không bị trộn, cần API có bảo đảm atomic phù hợp hoặc tự xây giao thức với lock, framing, checksum và phục hồi.

### 16.3. Handle riêng không nhất thiết có offset riêng

Một số API có thể chia sẻ trạng thái file position qua các handle được nhân bản hoặc thừa kế; API khác tạo open instance độc lập. Cần kiểm tra semantics khi fork, duplicate handle hoặc truyền descriptor sang process khác.

## 17. Quyền và thuộc tính bảo vệ tệp

Hệ điều hành có thể kiểm tra quyền theo user, group, access control list, capability, sandbox hoặc chính sách bảo mật khác. Quyền có thể áp dụng riêng cho thư mục cha và đối tượng tệp.

Các quyền thường cần xem xét:

- Đọc nội dung.
- Ghi hoặc truncate nội dung.
- Tạo mục mới trong thư mục.
- Đổi tên hoặc xóa mục trong thư mục.
- Đọc hoặc thay đổi metadata.
- Truy cập thư mục để phân giải các thành phần path.

### 17.1. Quyền trên tệp và quyền trên thư mục khác nhau

Có quyền ghi nội dung tệp không nhất thiết có quyền đổi tên hoặc xóa tên của nó. Rename thường phụ thuộc quyền trên thư mục chứa nguồn và đích, cùng chính sách hệ thống. Ngược lại, một số hệ thống cho phép thay đổi namespace dù nội dung tệp không mở để ghi.

### 17.2. Umask, ACL và kế thừa quyền

Quyền mặc định khi tạo tệp có thể bị điều chỉnh bởi umask, ACL kế thừa, thư mục cha hoặc chính sách bảo mật. Chương trình không nên giả định mode truyền vào API sẽ luôn là quyền cuối cùng được áp dụng.

Nếu tệp chứa dữ liệu nhạy cảm, hãy đặt quyền tối thiểu cần thiết và kiểm tra chính sách kế thừa trên thư mục đích.

## 18. Đường dẫn không đáng tin cậy, symlink và TOCTOU

Nếu path đến từ người dùng, request hoặc dữ liệu bên ngoài, chương trình phải coi nó là đầu vào cần kiểm tra. Một path có thể chứa thành phần đi lên thư mục cha, separator khác nền tảng, ký tự đặc biệt hoặc symbolic link dẫn ra ngoài thư mục dự kiến.

### 18.1. Path traversal

Path traversal xảy ra khi đầu vào được ghép vào thư mục gốc nhưng thành phần đường dẫn cho phép thoát khỏi vùng được phép.

~~~text
base = "/srv/uploads"
user_path = "../../private/secret"
target = join(base, user_path)
~~~

Chỉ ghép chuỗi path không bảo đảm target vẫn nằm trong base. Cần chuẩn hóa/phân giải theo semantics nền tảng, kiểm tra ranh giới path theo thành phần và tốt hơn là thao tác tương đối từ directory handle đã mở với các tùy chọn hạn chế symlink nếu hệ điều hành hỗ trợ.

### 18.2. Symbolic link có thể đổi đích

Một thành phần path có thể là symbolic link. Khi chương trình kiểm tra path rồi sau đó mở, tiến trình khác có thể thay symlink giữa hai bước. Path được kiểm tra ban đầu và đối tượng thực sự được mở có thể khác nhau.

### 18.3. TOCTOU

Time-of-check to time-of-use (TOCTOU) là lỗi xảy ra khi trạng thái được kiểm tra rồi thay đổi trước lúc sử dụng. Mẫu nguy hiểm:

~~~text
if path_exists(target):
    open(target, WRITE)
~~~

Giữa path_exists và open, một tiến trình khác có thể thay đổi namespace. Khi có thể, hãy dùng thao tác hệ điều hành kết hợp kiểm tra và hành động trong một bước, như exclusive create, open-relative từ directory handle hoặc cờ no-follow phù hợp.

### 18.4. Không tin metadata đã kiểm tra trước đó

Sau khi mở, hãy truy vấn metadata từ handle nếu cần xác nhận đối tượng thực sự được mở. Kiểm tra path trước khi open không đủ để xác nhận handle sau open vẫn trỏ đến cùng đối tượng.

## 19. Mẫu cập nhật tệp an toàn

Khi cần thay toàn bộ nội dung của một tệp quan trọng, ghi trực tiếp lên tệp cũ có thể để lại nội dung dở dang nếu tiến trình lỗi giữa chừng. Một mẫu phổ biến là ghi vào tệp tạm rồi thay thế tên chính.

~~~text
temp = create_exclusive(temp_path_in_same_directory)
try:
    write_all(temp, new_content)
    flush(temp)
    sync_file_if_required(temp)
    close_and_check(temp)
    atomic_replace(temp_path, target_path)
    sync_parent_directory_if_required()
catch error:
    close_if_open(temp)
    remove_temp_if_present(temp_path)
    report(error)
~~~

Đây là pseudocode. API thực tế có thể yêu cầu thứ tự close, sync và rename khác nhau; cần theo đúng hợp đồng nền tảng và filesystem.

### 19.1. Vì sao ghi vào tệp tạm?

- Tệp cũ vẫn còn nguyên trong khi nội dung mới đang được tạo.
- Reader có thể tiếp tục thấy phiên bản cũ cho đến khi thay tên.
- Nếu ghi mới thất bại trước rename, chương trình có thể xóa tệp tạm và giữ dữ liệu cũ.
- Rename trong cùng filesystem có thể cung cấp điểm chuyển đổi namespace nguyên tử.

### 19.2. Các điều kiện cần kiểm tra

- Tệp tạm được tạo độc quyền để tránh va chạm tên.
- Tệp tạm nằm cùng filesystem với tệp đích.
- Write loop xử lý partial write và lỗi.
- Quyền, owner và metadata của phiên bản mới được thiết lập phù hợp.
- API replace có đúng hành vi khi đích đã tồn tại.
- Durability được yêu cầu và thực hiện đúng mức.
- Cleanup tệp tạm không xóa nhầm một mục do tiến trình khác tạo.

### 19.3. Atomic replacement không phải transaction đa tệp

Nếu một nghiệp vụ cần cập nhật nhiều tệp và metadata liên quan, rename từng tệp không tự biến toàn bộ chuỗi thành một transaction. Crash giữa các bước vẫn có thể để lại trạng thái pha trộn. Có thể cần manifest, journal, versioned directory, database hoặc giao thức phục hồi riêng.

## 20. Tệp thông thường, stream và đối tượng đặc biệt

Không phải mọi handle có thể mở bằng API tệp đều đại diện cho tệp thông thường trên thiết bị lưu trữ.

Một số loại đối tượng có thể xuất hiện trong namespace:

- **Regular file:** có nội dung byte và thường hỗ trợ offset, seek, truncate.
- **Directory:** chứa các mục tên; thao tác nội dung khác với đọc byte thông thường.
- **Pipe/FIFO:** luồng byte giữa các tiến trình, thường không hỗ trợ seek.
- **Socket:** endpoint giao tiếp, có semantics gửi/nhận riêng.
- **Device file:** giao diện với thiết bị, có thể có hành vi và ioctl đặc thù.
- **Pseudo file:** biểu diễn trạng thái hệ thống hoặc tiến trình, nội dung có thể được tạo động.

Một API open/read/write có thể được dùng cho nhiều loại handle, nhưng không được suy ra mọi thao tác đều có cùng semantics. Ví dụ, seek trên pipe có thể không hợp lệ; read từ stream có thể trả ít byte dù chưa phải EOF.

### 20.1. Metadata và loại đối tượng

Sau khi mở hoặc trước khi thao tác, chương trình có thể cần truy vấn loại đối tượng, kích thước, quyền, owner hoặc định danh. Khi an toàn là quan trọng, metadata truy vấn từ handle thường đáng tin cậy hơn việc chỉ kiểm tra path trước khi open.

### 20.2. Thư mục và rename

Rename một mục thường thay đổi tên trong thư mục cha. Di chuyển giữa hai thư mục có thể cần quyền trên cả thư mục nguồn và đích. Rename directory có thêm ràng buộc về chu trình, thư mục không rỗng và quan hệ cha-con; không nên áp dụng giả định của regular file cho directory.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu phù hợp |
|---|---|
| Path và handle là một. | Path tìm đối tượng; handle là phiên truy cập đang mở. |
| Open luôn tạo tệp nếu chưa có. | Chỉ mode create phù hợp mới yêu cầu tạo; open-existing có thể thất bại. |
| Create luôn an toàn nếu đã kiểm tra path chưa tồn tại. | Kiểm tra rồi tạo riêng có TOCTOU; dùng exclusive create khi cần. |
| Một lần read luôn lấy đủ số byte yêu cầu. | Read có thể partial; kiểm tra số byte và EOF. |
| Một lần write luôn ghi toàn bộ buffer. | Write có thể partial; tiếp tục từ byte chưa ghi theo hợp đồng. |
| Write thành công nghĩa là dữ liệu đã bền vững. | Dữ liệu có thể còn trong buffer; cần flush/sync phù hợp. |
| Close luôn bảo đảm dữ liệu đã xuống thiết bị. | Close kết thúc handle; durability cần semantics sync rõ ràng. |
| Rename luôn atomic ở mọi tình huống. | Bảo đảm phụ thuộc filesystem, cùng volume, API và loại đối tượng. |
| Rename luôn ghi đè hoặc luôn từ chối khi đích tồn tại. | Hành vi phụ thuộc API và cờ replace. |
| Di chuyển khác volume giống rename. | Thư viện có thể copy rồi delete, không có cùng tính nguyên tử. |
| Handle mở sẽ mất hiệu lực khi path đổi tên. | Một số hệ thống vẫn giữ handle truy cập đối tượng; quy tắc khác nhau. |
| File lock tự bảo vệ mọi tiến trình. | Chỉ bên tuân theo cùng giao thức mới được phối hợp. |
| Có quyền ghi file là có quyền rename file. | Rename thường cần quyền trên thư mục nguồn và đích. |
| Chuỗi path đã chuẩn hóa là an toàn trước symlink. | Namespace có thể thay đổi; dùng handle-relative và thao tác chống symlink khi phù hợp. |
| Tệp nào cũng hỗ trợ seek. | Pipe, socket, device và pseudo file có semantics riêng. |

## 22. Tình huống thực tế: cập nhật tệp cấu hình

Một dịch vụ cần cập nhật tệp cấu hình đang được nhiều worker đọc. Nếu dịch vụ mở tệp chính với truncate rồi ghi trực tiếp, worker có thể đọc đúng lúc nội dung mới chỉ được ghi một phần. Nếu tiến trình crash, tệp có thể bị rỗng hoặc dở dang.

Một quy trình an toàn hơn:

1. Tạo tệp tạm độc quyền trong cùng thư mục.
2. Ghi toàn bộ cấu hình mới và kiểm tra số byte.
3. Kiểm tra cú pháp và tính hợp lệ của nội dung trước khi công bố.
4. Flush/sync tệp tạm nếu yêu cầu durability.
5. Đổi tên thay thế tệp chính bằng API có semantics phù hợp.
6. Đồng bộ thư mục nếu yêu cầu chịu được crash hoặc mất điện.
7. Đóng handle và ghi nhận lỗi cleanup.

### 22.1. Reader nhìn thấy phiên bản nào?

Nếu filesystem và API hỗ trợ atomic replacement cho trường hợp đó, reader mở path sau thời điểm đổi tên sẽ thấy phiên bản cũ hoặc phiên bản mới theo quy tắc namespace, thay vì đọc một tệp đích được ghi dở. Reader đã mở handle từ trước có thể tiếp tục truy cập đối tượng cũ trên một số hệ thống.

### 22.2. Nhiều writer cần phối hợp

Nếu hai tiến trình cùng tạo tệp tạm rồi thay thế tệp chính, tiến trình hoàn tất sau có thể ghi đè phiên bản của tiến trình trước. Nếu không muốn mất cập nhật, cần lock, kiểm tra version hoặc compare-and-swap ở cấp nghiệp vụ.

### 22.3. Khôi phục sau lỗi

Nếu write hoặc sync tệp tạm thất bại, giữ nguyên tệp chính và dọn tệp tạm khi an toàn. Nếu rename thành công nhưng bước sync thư mục thất bại, trạng thái đã được công bố trong phiên chạy hiện tại nhưng độ bền sau crash chưa được bảo đảm theo yêu cầu; cần báo lỗi đúng mức và có kế hoạch phục hồi.

## 23. Bài tập vận dụng

### Bài 1 — Chọn chế độ open/create

Một chương trình cần tạo tệp kết quả mới và tuyệt đối không ghi đè tệp cùng tên đã có. Hãy chọn chế độ mở/tạo phù hợp và giải thích vì sao kiểm tra tồn tại rồi gọi create riêng không đủ an toàn khi có nhiều tiến trình.

### Bài 2 — Đọc chính xác N byte

Một API read trả số byte thực tế đã đọc. Hãy viết pseudocode đọc đủ N byte hoặc báo EOF sớm. Giải thích vì sao không thể giả định một lần read luôn lấp đầy buffer.

### Bài 3 — Ghi dữ liệu lớn

Một lần write chỉ chấp nhận một phần buffer. Hãy nêu cách tiếp tục ghi phần còn lại, cách tránh vòng lặp không tiến triển và cách xử lý nếu lỗi xảy ra sau khi một phần nội dung đã được ghi.

### Bài 4 — Append từ nhiều tiến trình

Nhiều worker cùng ghi record vào một log. Hãy phân tích nguy cơ record bị xen kẽ hoặc thiếu một phần. Đề xuất một giao thức có lock, một writer chuyên trách hoặc định dạng record có khả năng phát hiện và phục hồi.

### Bài 5 — Flush, sync và close

Một ứng dụng ghi dữ liệu quan trọng, gọi flush rồi close. Hãy giải thích điều gì đã được bảo đảm và điều gì còn phụ thuộc hệ điều hành, filesystem và thiết bị. Nêu khi nào cần sync nội dung và metadata thư mục.

### Bài 6 — Thay thế tệp cấu hình

Thiết kế quy trình ghi tệp tạm và rename để reader không thấy nội dung ghi dở. Nêu điều kiện về filesystem, replace semantics, durability và cách xử lý lỗi ở từng bước.

### Bài 7 — Path traversal và TOCTOU

Một dịch vụ ghép tên tệp người dùng vào thư mục upload, kiểm tra path tồn tại rồi mở để ghi. Hãy chỉ ra các rủi ro path traversal, symbolic link và TOCTOU. Đề xuất cách tạo tệp an toàn bằng thao tác hệ điều hành phù hợp.

### Bài 8 — Close và lỗi cleanup

Một chương trình đang xử lý tệp thì phát sinh lỗi; thao tác close sau đó cũng thất bại. Hãy đề xuất cách giữ lại lỗi chính, ghi nhận lỗi cleanup và bảo đảm handle không bị dùng lại.

## 24. Checklist thiết kế và điều tra thao tác tệp

Khi thiết kế hoặc điều tra một luồng thao tác tệp, hãy hỏi:

1. **Path có đáng tin cậy không?** Có thể chứa traversal, symlink hoặc thành phần namespace bị thay đổi không?
2. **Đối tượng mong muốn là gì?** Regular file, directory, pipe, socket, device hay pseudo file?
3. **Open mode có đúng không?** Read, write, read-write, append, share và creation disposition đã được chọn rõ chưa?
4. **Có cần tạo mới độc quyền không?** Đã dùng thao tác create nguyên tử thay cho kiểm tra rồi tạo riêng chưa?
5. **Có nguy cơ truncate dữ liệu cũ không?** Có cần ghi tệp tạm trước khi thay thế?
6. **Quyền truy cập nào cần thiết?** Quyền trên nội dung, metadata và thư mục nguồn/đích đã được phân biệt chưa?
7. **Read có xử lý partial và EOF không?** Số byte thực tế đã được kiểm tra chưa?
8. **Write có xử lý partial và lỗi sau một phần không?** Có thể tiếp tục hoặc phục hồi an toàn không?
9. **Offset có được chia sẻ không?** Nhiều thread/process có thể tranh chấp file position không?
10. **Append có bảo đảm record cần thiết không?** Có cần lock hoặc writer chuyên trách không?
11. **Byte và encoding có được phân biệt không?** Text mode có chuyển đổi newline hoặc dữ liệu không?
12. **Buffer đang ở tầng nào?** Write, flush và sync đã được hiểu đúng theo semantics chưa?
13. **Yêu cầu durability là gì?** Có cần đồng bộ nội dung, metadata và thư mục không?
14. **Rename có cùng filesystem không?** API có replace semantics và atomic visibility cần thiết không?
15. **Có nhiều writer không?** Có lock, version check hoặc giao thức chống mất cập nhật không?
16. **Handle được đóng ở mọi đường chạy không?** Lỗi close có được quan sát và ghi nhận không?
17. **Retry có idempotent không?** Có nguy cơ ghi lặp hoặc tạo trùng tệp không?
18. **Tài nguyên có bị rò rỉ không?** Số handle mở và thời gian giữ handle có được theo dõi không?
19. **Có đường phục hồi sau crash không?** Tệp tạm, journal, checkpoint hoặc phiên bản cũ được xử lý thế nào?
20. **Có kiểm thử lỗi không?** Đã thử hết dung lượng, quyền bị từ chối, partial I/O, đích tồn tại và lỗi sync/close chưa?

Thao tác tệp là một vòng đời tài nguyên bắt đầu từ việc phân giải path, mở hoặc tạo đối tượng, đọc/ghi qua handle và kết thúc bằng close. Để dữ liệu đáng tin cậy, chương trình phải xử lý **partial I/O, buffering, durability, rename semantics, quyền truy cập, đồng thời và lỗi** theo đúng hợp đồng của runtime và hệ điều hành. Khi phân biệt path với handle, write với sync, và atomic rename với transaction, ta có thể thiết kế luồng lưu trữ an toàn hơn trên nhiều nền tảng.

