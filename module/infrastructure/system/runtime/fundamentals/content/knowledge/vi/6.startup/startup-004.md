# Thiết lập các kênh nhập, xuất và báo lỗi tiêu chuẩn

## 1. Vì sao chương trình cần các kênh I/O tiêu chuẩn?

Một chương trình thường cần nhận dữ liệu đầu vào, gửi kết quả ra bên ngoài và thông báo khi có vấn đề. Để các thao tác này không phải gắn cứng với một tệp, thiết bị hay giao diện cụ thể, nhiều môi trường thực thi cung cấp một bộ kênh I/O mặc định cho mỗi tiến trình:

- **Đầu vào tiêu chuẩn (standard input, stdin):** nguồn dữ liệu mà chương trình đọc.
- **Đầu ra tiêu chuẩn (standard output, stdout):** nơi chương trình gửi kết quả thông thường.
- **Đầu ra lỗi tiêu chuẩn (standard error, stderr):** nơi chương trình gửi thông báo lỗi và chẩn đoán.

Ba kênh này tạo thành một giao diện đơn giản giữa chương trình và môi trường chạy. Khi chạy trong terminal, chúng thường nối với bàn phím và màn hình. Khi chạy tự động, chúng có thể được nối với tệp, đường ống giữa các tiến trình, bộ thu log hoặc một cơ chế I/O do nền tảng cung cấp.

Trong module **RUNTIME_FUNDAMENTALS**, runtime là cơ chế phục vụ việc thực thi chương trình và phần mềm nói chung, **không thuộc riêng một ngôn ngữ lập trình nào**. Vì vậy, bài học tập trung vào khái niệm tiến trình, các kênh I/O và trách nhiệm giữa chương trình, runtime, hệ điều hành và môi trường vận hành. Tên gọi hoặc API cụ thể có thể khác nhau giữa các nền tảng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của stdin, stdout và stderr.
2. Mô tả cách các kênh được cung cấp hoặc kế thừa khi một chương trình bắt đầu chạy.
3. Phân biệt terminal, tệp chuyển hướng và pipe như các đích/nguồn I/O.
4. Giải thích EOF, buffering, encoding và các lỗi thường gặp khi đọc/ghi.
5. Thiết kế đầu ra phù hợp cho cả người dùng tương tác lẫn chương trình tự động.

## 2. Ba kênh tiêu chuẩn và hợp đồng sử dụng

| Kênh | Hướng dữ liệu | Mục đích điển hình | Ví dụ |
| --- | --- | --- | --- |
| **stdin** | Đi vào chương trình | Nhận lệnh, dữ liệu hoặc nội dung cần xử lý | Người dùng nhập, tệp đầu vào được chuyển hướng, dữ liệu từ tiến trình trước trong pipe. |
| **stdout** | Đi ra khỏi chương trình | Trả kết quả chính hoặc dữ liệu mà thành phần khác có thể tiêu thụ | Kết quả tính toán, bản ghi xuất, nội dung báo cáo. |
| **stderr** | Đi ra khỏi chương trình | Báo lỗi, cảnh báo, tiến trình và thông tin chẩn đoán | Tệp không đọc được, cấu hình sai, thông tin tiến trình xử lý. |

Một quy ước hữu ích là giữ stdout cho **kết quả chính** và stderr cho **thông tin phụ trợ hoặc chẩn đoán**. Nhờ đó, nếu stdout được chuyển vào một chương trình khác để xử lý, thông báo lỗi không làm hỏng định dạng dữ liệu.

Ví dụ, một công cụ xuất danh sách mã sản phẩm có thể ghi mỗi mã lên stdout. Nếu một dòng dữ liệu bị lỗi, công cụ ghi vị trí và nguyên nhân lên stderr. Tiến trình gọi có thể lưu danh sách hợp lệ trong một tệp, đồng thời thu riêng lỗi để kiểm tra.

**“Tiêu chuẩn” không có nghĩa là luôn tồn tại trong mọi loại hệ thống.** Mô hình tiến trình của nhiều hệ điều hành hỗ trợ ba kênh mặc định, nhưng firmware, môi trường nhúng hoặc bộ máy thực thi chuyên biệt có thể không có stdin/stdout/stderr theo nghĩa thông thường. Khi đó, chương trình có thể dùng UART, console thiết bị, callback, API nền tảng hoặc một giao diện I/O khác.

## 3. Kênh tiêu chuẩn được tạo và gắn vào tiến trình như thế nào?

Trong một hệ thống có khái niệm tiến trình, chương trình thường bắt đầu với một tập **handle**, **stream** hoặc **descriptor** đại diện cho các nguồn/đích I/O. Hệ điều hành, tiến trình cha, bộ khởi chạy hoặc runtime chủ có thể chuẩn bị các kênh này trước khi mã ứng dụng thực hiện công việc.

Mô hình khái niệm:

~~~text
Tiến trình cha / terminal / bộ khởi chạy
                 |
          cấu hình các kênh
                 |
                 v
          Tạo tiến trình con
                 |
        +--------+--------+
        |        |        |
        v        v        v
       stdin   stdout   stderr
        |        |        |
        v        v        v
      nguồn    đích     đích
      dữ liệu  kết quả  chẩn đoán
                 |
                 v
           Chương trình
~~~

Ứng dụng có thể nhận những kênh đã được nối sẵn từ tiến trình cha. Trong một số môi trường, runtime hoặc thư viện khởi tạo còn tạo đối tượng stream thuận tiện để chương trình đọc và ghi. Việc đó không có nghĩa runtime nhất thiết tự tạo thiết bị bàn phím hay màn hình; đích thực tế có thể do hệ điều hành hoặc bộ khởi chạy quyết định.

### 3.1. Descriptor, handle và stream

Các thuật ngữ này mô tả những lớp trừu tượng có liên quan nhưng không phải từ đồng nghĩa tuyệt đối:

- **File descriptor:** một định danh nhỏ mà một số hệ điều hành dùng để tham chiếu tài nguyên I/O đang mở.
- **Handle:** một tham chiếu tài nguyên do hệ điều hành hoặc nền tảng quản lý; hình thức và quy tắc sử dụng phụ thuộc hệ thống.
- **Stream:** giao diện đọc/ghi dữ liệu theo dòng byte hoặc ký tự, thường có thể bổ sung buffering và xử lý định dạng.

Trên các hệ thống tuân theo quy ước POSIX, ba descriptor thường dùng cho stdin, stdout và stderr lần lượt là **0, 1 và 2**. Đây là quy ước nền tảng phổ biến, không phải định luật áp dụng cho mọi hệ điều hành hoặc runtime. Nền tảng khác có thể biểu diễn chúng bằng handle hay đối tượng stream.

Điều quan trọng là chương trình sử dụng **vai trò của kênh** theo hợp đồng môi trường, không nên suy ra mọi chi tiết triển khai từ con số descriptor hoặc tên API.

### 3.2. Kế thừa kênh từ tiến trình cha

Khi một tiến trình cha khởi chạy chương trình con, nó có thể:

- Giữ nguyên các kênh hiện tại để chương trình con tương tác với cùng terminal.
- Nối stdin của chương trình con với đầu ra của một tiến trình khác.
- Chuyển stdout hoặc stderr vào tệp.
- Tạo các kênh riêng để đọc kết quả và thông báo từ chương trình con.

Nhờ cơ chế này, cùng một chương trình có thể được dùng thủ công, trong script, trong hệ thống build hoặc như một thành phần của pipeline mà không phải thay đổi logic nghiệp vụ.

## 4. Đầu vào tiêu chuẩn: nguồn dữ liệu và dấu kết thúc

stdin là nguồn dữ liệu mà chương trình đọc theo hợp đồng của nó. Nguồn đó có thể là terminal, tệp, pipe, thiết bị hoặc một đối tượng I/O khác mà môi trường gắn vào.

### 4.1. Đầu vào tương tác và đầu vào tự động

Khi stdin nối với terminal, chương trình có thể yêu cầu người dùng nhập dữ liệu. Khi stdin nối với tệp hoặc pipe, dữ liệu có thể đến tự động mà không có người dùng tương tác.

~~~text
function processInput(input):
    while true:
        item = readNextRecord(input)

        if item is END_OF_INPUT:
            break

        validate(item)
        process(item)
~~~

Đây là mã giả. Nó minh họa rằng chương trình đọc cho đến khi gặp trạng thái kết thúc đầu vào thay vì giả định luôn có một người đang gõ dữ liệu.

### 4.2. EOF không phải một ký tự dữ liệu thông thường

**EOF (end of file)** là tín hiệu cho biết nguồn hiện tại không còn dữ liệu để đọc theo cách đọc đang sử dụng. Nó không nhất thiết là một ký tự đặc biệt nằm ở cuối mọi tệp.

EOF có thể xuất hiện khi:

- Chương trình đọc đến cuối tệp.
- Đầu của pipe được đóng và mọi dữ liệu đã gửi được tiêu thụ.
- Người dùng kết thúc luồng nhập theo quy ước terminal của hệ thống.
- Thiết bị hoặc nguồn dữ liệu báo kết thúc theo giao diện tương ứng.

Đọc stdin trong một vòng lặp mà không xử lý EOF có thể khiến chương trình chờ mãi hoặc xử lý sai trạng thái kết thúc. Cũng cần phân biệt **EOF** với **lỗi đọc**: một nguồn có thể kết thúc bình thường hoặc báo lỗi I/O; chương trình nên phân loại hai trường hợp.

### 4.3. Dòng văn bản và dữ liệu nhị phân

Không phải mọi stdin đều là văn bản. Một chương trình có thể đọc:

- Văn bản theo dòng, chẳng hạn mỗi dòng là một bản ghi.
- Dữ liệu có cấu trúc như JSON, CSV hoặc một định dạng riêng.
- Byte nhị phân như ảnh, âm thanh, dữ liệu nén hoặc gói truyền.

Nếu chương trình mong đợi văn bản nhưng nguồn gửi byte nhị phân, việc giải mã có thể thất bại hoặc tạo nội dung không đúng. Hợp đồng đầu vào nên chỉ rõ **định dạng, encoding, cách phân tách bản ghi, giới hạn kích thước và cách xử lý dữ liệu không hợp lệ**.
## 5. Đầu ra tiêu chuẩn: kết quả dành cho người dùng hoặc tiến trình khác

stdout là kênh gửi kết quả chính. Đích của stdout có thể là màn hình terminal, tệp, pipe hoặc bộ thu do tiến trình cha cung cấp.

### 5.1. Đầu ra cần có hợp đồng rõ ràng

Một chương trình xuất dữ liệu nên quy định:

- Định dạng đầu ra: văn bản thường, CSV, JSON, dữ liệu nhị phân hay giao thức khác.
- Encoding và quy tắc xuống dòng nếu là văn bản.
- Cách biểu diễn giá trị thiếu, lỗi từng bản ghi và kết quả rỗng.
- Có bao gồm thông báo tiến trình hay chỉ có dữ liệu kết quả.
- Dữ liệu có được ghi thành từng phần hay chỉ xuất khi hoàn tất.

Nếu stdout được dùng làm đầu vào cho một công cụ khác, những dòng như “Đang xử lý...” hoặc banner chào mừng có thể phá vỡ hợp đồng dữ liệu. Các thông báo này nên đi vào stderr hoặc một kênh log riêng.

### 5.2. Xuất dữ liệu từng phần và hoàn tất

Với dữ liệu lớn, chương trình có thể ghi từng bản ghi ra stdout thay vì giữ toàn bộ kết quả trong bộ nhớ. Cách này giúp giảm bộ nhớ và cho phép tiến trình khác xử lý song song. Tuy nhiên, nếu chương trình thất bại giữa chừng, đầu ra có thể chỉ chứa **một phần kết quả**.

Vì vậy, bên tiêu thụ cần biết liệu dữ liệu đã hoàn tất hay chưa. Một cách thông dụng là dùng **mã kết thúc của tiến trình** để biểu thị thành công hoặc thất bại, đồng thời quy định định dạng đầu ra có thể phát hiện phần thiếu. Nếu yêu cầu tính nguyên tử, có thể ghi vào tệp tạm rồi công bố kết quả sau khi hoàn tất, thay vì xuất trực tiếp vào một luồng không thể thu hồi.
## 6. Đầu ra lỗi tiêu chuẩn: tách chẩn đoán khỏi kết quả

stderr dành cho thông tin lỗi và chẩn đoán. Kênh này thường được giữ tách khỏi stdout để chương trình gọi có thể xử lý kết quả mà không phải lọc bỏ thông báo.

Ví dụ đầu ra:

~~~text
stdout:
SKU-001,12
SKU-002,0
SKU-003,8

stderr:
warning: record 4 has an invalid quantity; skipped
error: output file could not be finalized
~~~

Trong ví dụ này, stdout giữ dữ liệu theo định dạng mà tiến trình sau có thể đọc; stderr ghi tình trạng xử lý. Chương trình vẫn cần quy định rõ việc có tiếp tục sau lỗi một bản ghi hay phải dừng toàn bộ.

### 6.1. Không phải mọi thứ “không phải kết quả” đều là lỗi nghiêm trọng

stderr có thể dùng cho:

- Cảnh báo về dữ liệu không chuẩn.
- Thông tin tiến trình hoặc thời gian xử lý.
- Chẩn đoán cấu hình và phụ thuộc.
- Thông báo lỗi có thể phục hồi hoặc lỗi khiến chương trình kết thúc.

Nếu cần phân biệt mức độ nghiêm trọng, nội dung thông báo nên có mức log hoặc mã lỗi rõ ràng. Việc một dòng được ghi ra stderr **không tự động chứng minh tiến trình thất bại**. Mã kết thúc và hợp đồng ứng dụng mới xác định kết quả tổng thể.

### 6.2. Bảo vệ thông tin nhạy cảm

Không nên ghi mật khẩu, token, khóa riêng, chuỗi kết nối có thông tin xác thực hoặc dữ liệu cá nhân không cần thiết vào stderr. Kênh này thường được thu thập bởi terminal, script, hệ thống CI hoặc nền tảng log; thông tin nhạy cảm có thể bị lưu lâu và chia sẻ rộng hơn dự kiến.

Thông báo tốt nêu **loại lỗi, thành phần liên quan và hành động khắc phục**, đồng thời che hoặc loại bỏ giá trị bí mật.
## 7. Chuyển hướng và kết nối các kênh

Một ưu điểm quan trọng của ba kênh tiêu chuẩn là có thể thay đổi nguồn hoặc đích mà không cần sửa chương trình.

### 7.1. Chuyển hướng vào/ra tệp

Trong nhiều shell, có thể biểu diễn các thao tác phổ biến như sau:

~~~sh
program < input.txt
program > result.txt
program 2> errors.txt
program < input.txt > result.txt 2> errors.txt
~~~

Các ví dụ trên là cú pháp thường gặp trong shell kiểu POSIX; cú pháp chi tiết và cách xử lý chuyển hướng có thể khác trong shell hoặc môi trường khác. Ý nghĩa khái niệm:

- **< input.txt**: dùng nội dung tệp làm stdin.
- **> result.txt**: chuyển stdout vào tệp kết quả.
- **2> errors.txt**: chuyển stderr vào tệp lỗi trên hệ thống dùng quy ước descriptor 2.
- Kết hợp các chuyển hướng để tách dữ liệu và chẩn đoán.

Nếu stdout được chuyển hướng, chương trình không nhất thiết biết rằng người dùng không còn nhìn thấy kết quả trên terminal. Nó chỉ ghi vào kênh được cung cấp.

### 7.2. Pipe: đầu ra của tiến trình trước thành đầu vào tiến trình sau

~~~text
Nguồn dữ liệu
     |
     v
 [producer]
  stdout
     |
     v
   PIPE
     |
     v
  stdin
 [consumer]
     |
     v
 Kết quả cuối
~~~

Ví dụ:

~~~sh
producer | consumer
~~~

Pipe cho phép ghép các chương trình nhỏ thành một quy trình xử lý. Producer ghi dữ liệu ra stdout; consumer đọc dữ liệu qua stdin. Trong nhiều shell, stderr của producer vẫn đi tới đích stderr riêng trừ khi người dùng chủ động chuyển hướng hoặc gộp nó.

### 7.3. Vì sao không nên gộp stderr vào stdout một cách tùy tiện?

Nếu consumer mong đợi dữ liệu CSV nhưng producer gộp thông báo lỗi vào cùng luồng, consumer có thể đọc dòng lỗi như một bản ghi. Gộp hai luồng có thể hữu ích khi cần lưu toàn bộ đầu ra để chẩn đoán, nhưng nên thực hiện có chủ đích và không phá vỡ hợp đồng của dữ liệu.

Thứ tự áp dụng các toán tử chuyển hướng có thể ảnh hưởng kết quả. Ví dụ, trên shell kiểu POSIX, việc gộp stderr vào nơi stdout đang trỏ tới khác với việc chuyển stdout đi nơi khác trước rồi mới gộp. Khi viết script, cần hiểu cú pháp của shell đang dùng thay vì coi mọi cách viết là tương đương.
## 8. Terminal và chương trình tự động không giống nhau

Một kênh tiêu chuẩn có thể nối với terminal hoặc với nguồn/đích không tương tác. Sự khác biệt này ảnh hưởng cách chương trình nên giao tiếp.

| Tình huống | Đặc điểm | Hành vi phù hợp |
| --- | --- | --- |
| **Terminal tương tác** | Có thể có người đọc thông báo và nhập dữ liệu | Có thể hiển thị lời nhắc, hướng dẫn và tiến trình. |
| **stdin từ tệp/pipe** | Dữ liệu được cung cấp tự động; không có người trả lời lời nhắc | Không chờ nhập tương tác ngoài hợp đồng; đọc đến EOF hoặc theo giao thức. |
| **stdout chuyển vào tệp/pipe** | Nội dung có thể được máy khác phân tích | Giữ đầu ra đúng định dạng, tránh banner hoặc thông báo phụ. |
| **stderr được thu vào hệ thống log** | Nội dung có thể được lưu và truy vấn sau | Thông báo có ngữ cảnh, mức độ và không lộ bí mật. |

Một chương trình có thể kiểm tra xem kênh có gắn với terminal hay không nếu nền tảng cung cấp API phù hợp. Khi stdin không phải terminal, chương trình nên cân nhắc không hỏi câu hỏi cần người dùng trả lời; thay vào đó, nó có thể yêu cầu tham số rõ ràng hoặc báo rằng thiếu dữ liệu đầu vào.

Không phải mọi terminal đều có cùng khả năng: một số hỗ trợ màu, điều khiển con trỏ hoặc tương tác nâng cao; một số chỉ cung cấp văn bản đơn giản. Chương trình nên có chế độ đầu ra cơ bản khi không thể xác định khả năng terminal.

## 9. Buffering, flush và thời điểm dữ liệu thực sự được gửi

Khi ghi ra stdout hoặc stderr, dữ liệu không nhất thiết được chuyển ngay tới đích ở mỗi thao tác. Runtime, thư viện I/O hoặc hệ điều hành có thể sử dụng **buffering** để gom nhiều lần ghi nhằm giảm chi phí.

### 9.1. Các kiểu buffering thường gặp

- **Unbuffered:** dữ liệu được chuyển tiếp gần như ngay sau thao tác ghi, nhưng vẫn có thể chịu buffering ở lớp thấp hơn.
- **Line-buffered:** dữ liệu thường được đẩy khi gặp ký tự xuống dòng hoặc khi có điều kiện flush khác.
- **Fully-buffered:** dữ liệu được giữ trong bộ đệm cho tới khi đầy, được flush rõ ràng hoặc stream đóng.

Đây là các kiểu phổ biến để giải thích hành vi, không phải quy tắc giống hệt trên mọi runtime. Một số môi trường chọn cách buffering dựa trên việc đích là terminal hay tệp; một số cho phép cấu hình.

### 9.2. Vì sao cần flush?

Hãy tưởng tượng chương trình ghi “Nhập lựa chọn:” nhưng không có ký tự xuống dòng, rồi chờ người dùng nhập. Nếu đầu ra đang được buffer và chưa flush, lời nhắc có thể chưa hiện ra. Người dùng nhìn thấy màn hình trống và tưởng chương trình bị treo.

Một trình tự phù hợp:

~~~text
write(stdout, "Enter choice: ")
flush(stdout)
choice = readLine(stdin)
~~~

Khi ghi log trước một thao tác dài hoặc trước khi chương trình có thể kết thúc bất thường, flush có thể giúp dữ liệu chẩn đoán được chuyển đi sớm hơn. Tuy nhiên, flush không đồng nghĩa dữ liệu đã được lưu bền vững vào ổ đĩa; nó thường chỉ đẩy dữ liệu khỏi bộ đệm của lớp stream sang lớp tiếp theo. Bảo đảm lưu bền vững cần cơ chế riêng của hệ thống lưu trữ.

### 9.3. Đóng kênh

Khi chương trình kết thúc bình thường, đóng stream thường cho phép lớp I/O xử lý phần dữ liệu còn trong bộ đệm và giải phóng tài nguyên liên quan. Nếu chương trình bị dừng đột ngột hoặc bị hệ thống kết thúc, các thao tác flush/đóng ở mức ứng dụng có thể không diễn ra.

Vì vậy:

- Không giữ dữ liệu quan trọng trong bộ đệm quá lâu.
- Kiểm tra lỗi ghi và lỗi khi đóng nếu API cung cấp kết quả.
- Không dựa vào việc “tiến trình sẽ tự kết thúc bình thường” để bảo đảm dữ liệu đã được gửi.

## 10. Encoding, ký tự xuống dòng và dữ liệu nhị phân

stdin/stdout/stderr có thể được xem như luồng byte ở lớp thấp. Khi chương trình làm việc với văn bản, một lớp giải mã/mã hóa chuyển giữa byte và ký tự.

### 10.1. Encoding cần được thống nhất

Ví dụ cùng một nội dung tiếng Việt có thể được biểu diễn bằng các chuỗi byte khác nhau tùy encoding. Nếu bên ghi và bên đọc giả định khác nhau, kết quả có thể bị lỗi dấu, ký tự thay thế hoặc không giải mã được.

Hợp đồng I/O nên xác định:

- Encoding được dùng, chẳng hạn UTF-8 khi môi trường và các bên tham gia hỗ trợ.
- Cách xử lý byte không hợp lệ: báo lỗi, thay thế hay bỏ qua.
- Quy tắc chuẩn hóa nếu việc so sánh hoặc định danh chuỗi yêu cầu.
- Cách biểu diễn xuống dòng khi dữ liệu được trao đổi giữa các nền tảng.

### 10.2. Xuống dòng không phải luôn cùng một byte

Các hệ thống có thể dùng quy ước xuống dòng khác nhau. Một số tệp dùng LF, một số dùng CRLF; terminal có thể xử lý chuyển đổi theo chế độ văn bản. Nếu dữ liệu cần định dạng chính xác từng byte, chương trình nên xác định rõ chế độ văn bản hay nhị phân.

### 10.3. Không giải mã dữ liệu nhị phân thành văn bản tùy tiện

Nếu stdin nhận ảnh, gói nén hoặc dữ liệu nhị phân, hãy đọc theo byte và áp dụng định dạng tương ứng. Coi byte bất kỳ là ký tự có thể làm thay đổi dữ liệu hoặc khiến bộ giải mã báo lỗi. Ngược lại, nếu stdout được consumer đọc như văn bản, cần giữ encoding và cấu trúc đã cam kết.
## 11. Lỗi khi đọc và ghi kênh tiêu chuẩn

Kênh I/O là tài nguyên bên ngoài tiến trình hoặc được chia sẻ qua tiến trình khác. Nó có thể bị đóng, đầy, mất kết nối hoặc từ chối thao tác.

| Tình huống | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| **stdin kết thúc bình thường** | Nhận EOF | Kết thúc đọc, hoàn tất dữ liệu đã nhận theo hợp đồng. |
| **Lỗi đọc** | API đọc trả lỗi | Ghi chẩn đoán vào stderr nếu còn dùng được; trả trạng thái thất bại phù hợp. |
| **Đích stdout không còn nhận** | Pipe bị đóng hoặc người nhận kết thúc | Xử lý lỗi ghi/broken pipe; dừng công việc nếu không còn nơi nhận kết quả. |
| **Đích stderr bị lỗi** | Không ghi được chẩn đoán | Không giả định thông báo lỗi chắc chắn đến được người dùng; có thể chỉ còn mã kết thúc hoặc log của nền tảng. |
| **Ghi bị chặn** | Đích chậm hoặc bộ đệm đầy | Thiết kế luồng xử lý có giới hạn; tránh giữ quá nhiều dữ liệu trong bộ nhớ. |
| **Đầu ra không hoàn chỉnh** | Chương trình dừng giữa chừng | Dùng mã kết thúc, định dạng có thể phát hiện phần thiếu hoặc cơ chế công bố kết quả sau khi hoàn tất. |

### 11.1. Broken pipe và backpressure

Trong một pipe, nếu tiến trình nhận kết thúc trước khi tiến trình gửi ghi xong, thao tác ghi có thể báo lỗi **broken pipe** hoặc một trạng thái tương đương của nền tảng. Chương trình gửi cần có cách kết thúc hợp lý, tránh tiếp tục tạo dữ liệu không còn ai tiêu thụ.

Ngược lại, nếu consumer đọc chậm, pipe có thể đầy và làm producer bị chặn. Đây là dạng **backpressure**: tốc độ bên nhận ảnh hưởng tới tốc độ bên gửi. Một pipeline có thể hoạt động tốt với dữ liệu nhỏ nhưng gặp vấn đề khi tải lớn nếu producer giữ toàn bộ kết quả trong bộ nhớ hoặc không xử lý việc ghi bị chặn.

### 11.2. stdout và stderr có thể không giữ thứ tự tổng thể

Hai kênh là hai luồng riêng. Nếu chương trình ghi một thông báo lên stderr rồi một kết quả lên stdout, nơi thu thập hai luồng có thể nhận hoặc hiển thị chúng theo thứ tự khác với thứ tự mong muốn, đặc biệt khi có buffering hoặc nhiều tiến trình cùng ghi.

Nếu thứ tự giữa thông tin chẩn đoán và sự kiện nghiệp vụ quan trọng, nên dùng một hệ thống log có timestamp/sequence hoặc một giao thức sự kiện thống nhất thay vì dựa vào việc ghép hai luồng độc lập.

### 11.3. Nhiều tác vụ cùng ghi

Khi nhiều luồng hoặc tác vụ ghi đồng thời vào cùng một stream, các đoạn dữ liệu có thể xen kẽ tùy cơ chế đồng bộ và kích thước thao tác. Không nên mặc định mỗi dòng luôn được ghi nguyên vẹn như một đơn vị nguyên tử. Nếu cần thông điệp không bị trộn, dùng khóa, hàng đợi log hoặc cơ chế ghi tập trung.

## 12. Mã kết thúc và ý nghĩa của đầu ra

stdout và stderr mang nội dung; **mã kết thúc (exit status/code)** thường mang kết quả tổng thể của tiến trình cho tiến trình cha hoặc hệ thống gọi.

Một quy ước phổ biến:

- Mã 0 biểu thị hoàn tất thành công.
- Mã khác 0 biểu thị một dạng thất bại hoặc kết quả đặc biệt.

Ý nghĩa chính xác của từng mã phải được chương trình công bố. Không phải mọi hệ thống đều dùng cùng độ rộng mã, quy tắc truyền mã hoặc cách biểu diễn lỗi.

Một chương trình có thể ghi cảnh báo lên stderr nhưng vẫn trả mã thành công nếu nó xử lý được các bản ghi hợp lệ và hợp đồng cho phép bỏ qua bản ghi lỗi. Ngược lại, chương trình có thể không in được thông báo nào nhưng vẫn trả mã thất bại vì stdout và stderr đã bị đóng.

**Đừng suy ra thành công chỉ từ việc có dữ liệu trên stdout hoặc thất bại chỉ từ việc có nội dung trên stderr.** Hãy xét nội dung, mã kết thúc và hợp đồng của chương trình cùng nhau.
## 13. Thiết kế chương trình dùng được trong cả tương tác và tự động

Một chương trình tốt nên có hành vi rõ ràng trong hai chế độ:

| Khía cạnh | Chế độ tương tác | Chế độ tự động |
| --- | --- | --- |
| Đầu vào | Có thể hỏi người dùng nếu stdin là terminal | Nhận tham số, tệp hoặc pipe; không chờ câu trả lời ngoài luồng dữ liệu |
| Đầu ra | Có thể trình bày dễ đọc, có tiến trình | stdout theo định dạng ổn định, phù hợp consumer |
| Chẩn đoán | Thông báo dễ hiểu, chỉ dẫn khắc phục | stderr có cấu trúc hoặc log dễ thu thập |
| Lỗi | Giải thích và có thể chờ người dùng xác nhận | Trả mã kết thúc rõ ràng, không chờ phím bất ngờ |
| Tiến trình | Có thể hiển thị thanh tiến độ nếu terminal hỗ trợ | Tránh ghi tiến trình vào stdout nếu làm hỏng dữ liệu |

### 13.1. Ví dụ thiết kế một công cụ lọc dữ liệu

Yêu cầu: đọc các dòng từ stdin, chỉ xuất những dòng hợp lệ ra stdout và ghi số dòng lỗi ra stderr.

~~~text
function run():
    validCount = 0
    invalidCount = 0

    while true:
        line = readLine(stdin)

        if line is END_OF_INPUT:
            break

        if not isValidRecord(line):
            invalidCount = invalidCount + 1
            writeLine(stderr, "invalid record at input line ...")
            continue

        writeLine(stdout, normalize(line))
        validCount = validCount + 1

    flush(stdout)
    flush(stderr)

    if invalidCount > 0:
        return PARTIAL_RESULT
    return SUCCESS
~~~

Mã giả giả định hệ thống có thể biểu diễn trạng thái kết thúc riêng cho kết quả một phần. Nếu nền tảng chỉ có quy ước mã kết thúc thành công/thất bại, chương trình cần ánh xạ trạng thái đó sang mã đã công bố.

Điểm quan trọng:

- Không in lời nhắc lên stdout khi stdin là pipe.
- Chỉ dữ liệu hợp lệ đi vào stdout theo định dạng đã định.
- Chẩn đoán đi vào stderr.
- Kết quả một phần được biểu thị rõ để tiến trình gọi không hiểu nhầm là hoàn tất đầy đủ.

## 14. Kiểm thử các kênh tiêu chuẩn

Để kiểm tra chương trình, không nên chỉ chạy một lần trong terminal. Hãy thử các kiểu nối kênh khác nhau:

1. **stdin từ bàn phím/terminal:** kiểm tra lời nhắc, EOF, dữ liệu rỗng và nhập sai.
2. **stdin từ tệp:** kiểm tra tệp rỗng, tệp lớn, encoding khác dự kiến và lỗi đọc.
3. **stdin từ pipe:** kiểm tra dữ liệu đến từng phần, consumer đóng sớm và nguồn kết thúc.
4. **stdout ra terminal:** kiểm tra định dạng, thông báo và buffering.
5. **stdout vào tệp/pipe:** xác nhận không có banner hoặc chẩn đoán ngoài hợp đồng.
6. **stderr tách riêng:** kiểm tra lỗi không trộn vào dữ liệu kết quả và không chứa bí mật.
7. **Đích ghi chậm hoặc bị đóng:** kiểm tra backpressure, broken pipe và lỗi flush/close.
8. **Dữ liệu Unicode và nhị phân:** xác nhận encoding, xuống dòng và chế độ đọc/ghi.
9. **Nhiều tác vụ ghi đồng thời:** kiểm tra thông điệp có bị xen kẽ hoặc mất thứ tự cần thiết không.
10. **Mã kết thúc:** xác nhận tiến trình gọi nhận được trạng thái đúng với thành công, cảnh báo, kết quả một phần và thất bại.

Một hợp đồng I/O rõ ràng nên ghi: **kênh nào mang dữ liệu gì, định dạng/encoding nào được dùng, cách kết thúc đầu vào, cách biểu thị lỗi và mã kết thúc nào tương ứng với từng kết quả**.

## 15. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “stdin luôn là bàn phím, stdout luôn là màn hình.”**  
Đó chỉ là cấu hình thường gặp khi chạy tương tác. Các kênh có thể nối với tệp, pipe, thiết bị hoặc bộ thu do môi trường cung cấp.

**Nhầm lẫn 2 — “stdout và stderr chỉ khác tên.”**  
Chúng có mục đích khác nhau để tách dữ liệu kết quả khỏi thông tin chẩn đoán, giúp tiến trình gọi chuyển hướng và xử lý độc lập.

**Nhầm lẫn 3 — “Ghi xong nghĩa là dữ liệu đã tới nơi.”**  
Buffering có thể giữ dữ liệu lại; ghi thành công ở một lớp chưa chắc đồng nghĩa dữ liệu đã bền vững. Cần hiểu hợp đồng flush, close và lưu trữ.

**Nhầm lẫn 4 — “EOF là ký tự cuối tệp.”**  
EOF là trạng thái/kết quả đọc biểu thị nguồn không còn dữ liệu theo giao diện đang dùng, không nhất thiết là một byte nằm trong nội dung.

**Nhầm lẫn 5 — “Có nội dung stderr nghĩa là chương trình thất bại.”**  
stderr có thể chứa cảnh báo hoặc thông tin tiến trình. Mã kết thúc và hợp đồng mới biểu thị kết quả tổng thể.

**Nhầm lẫn 6 — “Pipe sẽ luôn nhận hết dữ liệu.”**  
Consumer có thể đóng sớm hoặc đọc chậm. Producer phải xử lý broken pipe và backpressure.

**Nhầm lẫn 7 — “Hai kênh stdout/stderr khi gộp sẽ giữ đúng thứ tự ghi.”**  
Hai luồng có buffering và cơ chế thu thập riêng. Thứ tự hiển thị tổng thể không được bảo đảm nếu không có cơ chế đồng bộ.

**Nhầm lẫn 8 — “Mọi runtime đều có ba kênh tiêu chuẩn.”**  
Đây là mô hình phổ biến trong môi trường tiến trình tổng quát, nhưng hệ nhúng hoặc bộ máy thực thi chuyên biệt có thể dùng giao diện I/O khác.

## 16. Ghi nhớ cốt lõi

stdin, stdout và stderr là ba kênh I/O mặc định thường được dùng để nối chương trình với môi trường:

- **stdin** nhận dữ liệu.
- **stdout** chuyển kết quả chính.
- **stderr** chuyển lỗi và thông tin chẩn đoán.

Môi trường khởi chạy có thể cung cấp hoặc kế thừa các kênh này; chương trình sử dụng chúng theo hợp đồng mà không cần biết đích cuối cùng là terminal, tệp hay pipe. Để hoạt động đáng tin cậy, cần xác định định dạng, encoding, EOF, buffering, flush, lỗi ghi/đọc và mã kết thúc. Đồng thời phải giữ stdout sạch cho dữ liệu được tiêu thụ tự động, tách chẩn đoán sang stderr và bảo vệ thông tin nhạy cảm.

Các khái niệm này mô tả cách **chương trình và môi trường thực thi giao tiếp**, áp dụng rộng rãi cho phần mềm nói chung và **độc lập với ngôn ngữ lập trình**.
