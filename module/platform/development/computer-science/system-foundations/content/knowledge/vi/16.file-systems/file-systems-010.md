# Khóa tệp, nhiều bên ghi và giới hạn bảo đảm của thao tác nối thêm

Trong module `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS`, người học tìm hiểu cách hệ điều hành quản lý tiến trình, bộ nhớ, thiết bị và dữ liệu lưu trữ. Bài này thuộc chương **Hệ thống tệp**, tập trung vào tình huống nhiều tiến trình cùng ghi một tệp: làm sao tránh ghi đè dữ liệu của nhau, khi nào cần khóa tệp, và thao tác nối thêm (append) thực sự bảo đảm điều gì?

Một tệp có thể được nhiều luồng hoặc tiến trình mở cùng lúc. Việc mỗi bên đều gọi `write()` không tự động tạo ra một giao dịch chung. Nếu các bên cùng thay đổi vị trí ghi, chia một bản ghi thành nhiều lần ghi hoặc gặp lỗi giữa chừng, dữ liệu có thể bị xen kẽ hay chỉ được ghi một phần. Khóa tệp và chế độ append giúp phối hợp, nhưng mỗi cơ chế có phạm vi bảo đảm riêng.

## 1. Vị trí ghi, thao tác ghi và bản ghi logic

Khi một tiến trình mở tệp, hệ điều hành cung cấp một định danh truy cập như file descriptor trên Unix hoặc handle trên Windows. Thông tin trạng thái của lần mở có thể gồm vị trí tệp hiện tại, cờ truy cập và chế độ đồng bộ. Nhiều tiến trình có thể mở cùng một tệp bằng các lần mở độc lập; một tiến trình cũng có thể tạo nhiều descriptor tham chiếu đến cùng một đối tượng mở.

Cần phân biệt ba khái niệm:

- **Thao tác ghi (write operation):** một yêu cầu ghi dữ liệu mà chương trình gửi cho hệ điều hành.
- **Vị trí ghi (file offset):** vị trí byte trong tệp mà thao tác sẽ ghi hoặc nơi hệ điều hành chọn khi dùng chế độ append.
- **Bản ghi logic (logical record):** đơn vị dữ liệu mà ứng dụng muốn lưu trọn vẹn, chẳng hạn một dòng log JSON, một sự kiện hoặc một giao dịch.

Một bản ghi logic có thể lớn hơn một lần ghi ở cấp hệ điều hành. Ví dụ, ứng dụng tạo một dòng log dài rồi ghi phần tiêu đề, nội dung và dấu xuống dòng bằng ba lời gọi `write()`. Các tiến trình khác có thể ghi xen vào giữa những lời gọi đó nếu không có giao thức phối hợp. Vì vậy, ranh giới của bản ghi logic không tự động trùng với ranh giới của thao tác ghi.

## 2. Vì sao nhiều bên ghi có thể làm hỏng dữ liệu?

### 2.1. Tranh chấp vị trí tệp

Giả sử hai tiến trình A và B cùng mở một tệp, cùng tìm vị trí cuối tệp bằng `lseek(fd, 0, SEEK_END)`, rồi ghi dữ liệu. Một lịch thực thi có thể xảy ra như sau:

1. A đọc kích thước tệp và nhận vị trí cuối là byte 100.
2. B cũng đọc vị trí cuối là byte 100.
3. A ghi 20 byte từ vị trí 100.
4. B ghi 30 byte cũng từ vị trí 100, ghi đè một phần dữ liệu A vừa ghi.

Lỗi nằm ở chỗ thao tác tìm cuối tệp và thao tác ghi là hai bước riêng. Giữa hai bước, tiến trình khác có thể thay đổi tệp. Đây là một dạng **race condition**.

### 2.2. Bản ghi bị xen kẽ

Ngay cả khi mỗi bên đã chọn được vị trí cuối phù hợp, một bản ghi gồm nhiều lời gọi ghi vẫn có thể bị xen kẽ:

```text
Tiến trình A: ghi "BEGIN A"
Tiến trình B: ghi "BEGIN B"
Tiến trình A: ghi "payload-A"
Tiến trình B: ghi "payload-B"
Tiến trình A: ghi "END A"
Tiến trình B: ghi "END B"
```

Tệp có thể chứa các đoạn dữ liệu đan xen, khiến chương trình đọc không thể tái dựng bản ghi ban đầu. Chế độ append giải quyết một phần vấn đề vị trí ghi, nhưng không tự động gom nhiều lời gọi ghi thành một thao tác logic duy nhất.

### 2.3. Ghi không đầy đủ

Một lời gọi `write()` có thể ghi ít byte hơn số byte được yêu cầu. Chương trình phải kiểm tra giá trị trả về và tiếp tục ghi phần còn lại khi thích hợp. Lời gọi cũng có thể bị gián đoạn hoặc thất bại do lỗi thiết bị, hết dung lượng, giới hạn hệ thống hoặc lỗi I/O.

Nếu ứng dụng giả định rằng một lời gọi ghi luôn lưu trọn bản ghi, phần dữ liệu còn thiếu có thể bị bỏ qua. Nếu tiến trình dừng giữa chừng, tệp có thể kết thúc bằng một bản ghi chưa hoàn chỉnh. Đây là vấn đề riêng với việc hai tiến trình tranh chấp vị trí ghi.

## 3. Khóa tệp dùng để phối hợp các bên ghi

**Khóa tệp (file lock)** là cơ chế đồng bộ cho phép một tiến trình yêu cầu quyền truy cập vào toàn bộ tệp hoặc một vùng byte. Khi một tiến trình giữ khóa độc quyền, các tiến trình tuân theo cùng giao thức phải chờ trước khi thực hiện vùng thao tác được bảo vệ.

### 3.1. Khóa chia sẻ và khóa độc quyền

- **Khóa chia sẻ (shared lock):** thường cho phép nhiều bên cùng giữ khóa để đọc, miễn là không có khóa độc quyền xung đột.
- **Khóa độc quyền (exclusive lock):** tại một thời điểm chỉ một bên được giữ khóa xung đột; thường dùng khi ghi hoặc thay đổi trạng thái.

Một giao thức đọc và cập nhật có thể gồm: lấy khóa độc quyền, đọc trạng thái hiện tại, tính dữ liệu mới, ghi đầy đủ dữ liệu, rồi nhả khóa. Nếu chỉ khóa riêng lệnh ghi mà bỏ qua bước đọc hoặc tính toán, hai tiến trình vẫn có thể cùng đọc một giá trị cũ rồi lần lượt ghi kết quả dựa trên giá trị cũ đó. Đây là lỗi **lost update**.

### 3.2. Khóa tư vấn và khóa bắt buộc

Trên nhiều hệ thống Unix, các cơ chế phổ biến như `flock()` và khóa vùng byte qua `fcntl()` thường hoạt động theo kiểu **khóa tư vấn (advisory locking)**. Hệ điều hành ghi nhận khóa và cho các tiến trình khác kiểm tra hoặc chờ khóa, nhưng thao tác đọc/ghi thông thường của một tiến trình không lấy khóa vẫn có thể tiếp tục.

Do đó, khóa tư vấn chỉ bảo vệ dữ liệu khi tất cả bên tham gia cùng tuân thủ giao thức. Nếu tiến trình A lấy khóa nhưng tiến trình B bỏ qua khóa và ghi trực tiếp, khóa không tự ngăn B sửa tệp. Một số nền tảng có hoặc từng có cơ chế khóa bắt buộc (mandatory locking), nhưng cách hỗ trợ và điều kiện kích hoạt khác nhau; ứng dụng đa nền tảng không nên giả định rằng mọi hệ thống tệp đều cưỡng chế khóa như nhau.

### 3.3. Khóa toàn tệp và khóa vùng byte

Khóa toàn tệp phù hợp khi mọi thao tác cần được tuần tự hóa trên một tệp. Khóa vùng byte cho phép các tiến trình bảo vệ những vùng khác nhau, nhờ đó có thể xử lý song song các bản ghi độc lập nếu ứng dụng quản lý vị trí và kích thước vùng một cách chính xác.

Khóa vùng byte phức tạp hơn: các bên phải thống nhất cách ánh xạ bản ghi sang vùng byte, xử lý mở rộng tệp và tránh khóa chồng lấn ngoài dự kiến. Ngữ nghĩa của khóa còn phụ thuộc API và hệ điều hành. Ví dụ, khóa bản ghi truyền thống qua `fcntl()` trên nhiều hệ Unix gắn với tiến trình; đóng một descriptor khác của cùng tệp có thể ảnh hưởng đến các khóa mà tiến trình đó giữ. Không nên suy rộng ngữ nghĩa của một API sang API khác.

Khóa tệp cũng không nhất thiết thay thế mutex trong nội bộ một tiến trình. Nếu nhiều luồng trong cùng tiến trình cùng cập nhật một cấu trúc dữ liệu hoặc dùng một file descriptor, hãy chọn thêm cơ chế đồng bộ trong tiến trình phù hợp với ngữ nghĩa của nền tảng.

### 3.4. Vòng đời và phạm vi của khóa

Khóa chỉ có tác dụng khi các bên khóa cùng một đối tượng tệp và cùng cách hiểu phạm vi khóa. Nếu một chương trình khóa một tệp qua đường dẫn, sau đó thay tệp bằng thao tác rename, tiến trình mới mở đường dẫn có thể nhận một đối tượng tệp khác và không xung đột với khóa đang giữ trên đối tượng cũ. Xóa rồi tạo lại tệp dùng làm tệp khóa cũng có thể tạo ra hai nhóm tiến trình khóa hai đối tượng khác nhau.

Với khóa do kernel quản lý, khóa thường được giải phóng khi đối tượng mở hoặc tiến trình kết thúc theo ngữ nghĩa của API. Điều này khác với việc tạo một tệp rỗng có tên `app.lock` rồi coi sự tồn tại của nó là khóa. Tệp đánh dấu có thể còn sót lại sau sự cố và cần giao thức phục hồi riêng. Không nên tùy tiện xóa tệp khóa đang được các tiến trình sử dụng.

Để tránh deadlock khi cần nhiều khóa, các tiến trình nên lấy khóa theo một thứ tự thống nhất. Nếu phải chờ khóa lâu, cân nhắc thời hạn chờ, thử lấy khóa không chặn (try-lock), ghi log trạng thái chờ và thiết kế đường xử lý khi không lấy được khóa.

## 4. Chế độ nối thêm O_APPEND bảo đảm điều gì?

Chế độ **append** yêu cầu hệ điều hành đặt vị trí ghi tại cuối tệp cho mỗi thao tác ghi. Trên hệ thống tuân thủ ngữ nghĩa POSIX đối với tệp thông thường, khi tệp được mở với `O_APPEND`, việc đặt offset về cuối tệp và thực hiện một lời gọi `write()` được phối hợp như một thao tác nguyên tử đối với cập nhật offset. Hai bên ghi không phải tự làm cặp thao tác `lseek()` rồi `write()` dễ xảy ra race condition.

Ví dụ trên hệ Unix:

```c
int fd = open("events.log",
              O_WRONLY | O_CREAT | O_APPEND | O_CLOEXEC,
              0640);
if (fd == -1) {
    /* xử lý lỗi mở tệp */
}

/* Mỗi write() được đặt tại cuối tệp theo chế độ O_APPEND. */
ssize_t n = write(fd, record, record_length);
if (n == -1) {
    /* xử lý lỗi */
} else if ((size_t)n < record_length) {
    /* write() chưa ghi hết; cần xử lý phần còn lại */
}

close(fd);
```

`O_APPEND` hữu ích khi nhiều tiến trình cùng nối dữ liệu vào một tệp và mỗi bản ghi có thể được gửi bằng một lời gọi ghi. Nó loại bỏ race giữa việc tự tìm EOF và ghi tại offset đã tìm.

Tuy nhiên, cần hiểu rõ giới hạn:

1. **Không bảo đảm một bản ghi logic gồm nhiều lời gọi ghi là nguyên tử.** Một tiến trình có thể ghi tiêu đề, tiến trình khác ghi dữ liệu, rồi tiến trình đầu ghi phần kết thúc.
2. **Không bảo đảm lời gọi ghi luôn ghi đủ số byte.** Nếu `write()` trả về số byte nhỏ hơn yêu cầu, lần ghi tiếp theo là một thao tác khác; nếu nhiều tiến trình cùng ghi, dữ liệu của chúng có thể nằm xen giữa hai phần.
3. **Không bảo đảm thứ tự nghiệp vụ.** Các tiến trình cạnh tranh có thể được hệ điều hành phục vụ theo thứ tự khác với thứ tự sự kiện xảy ra ở ứng dụng.
4. **Không bảo đảm dữ liệu đã bền vững trên thiết bị.** Ghi thành công thường chỉ cho biết hệ điều hành đã chấp nhận dữ liệu; dữ liệu có thể còn trong cache của hệ điều hành hoặc thiết bị.
5. **Không bảo đảm cùng một hành vi trên mọi hệ thống tệp.** Một số hệ thống tệp mạng, lớp tương thích hoặc dịch vụ lưu trữ có ngữ nghĩa append và khóa khác với tệp cục bộ.

Trên một số triển khai NFS, append có thể được mô phỏng bởi client thay vì được máy chủ thực hiện như một thao tác nguyên tử tương đương trên tệp cục bộ. Khi nhiều client cùng ghi, cần kiểm tra rõ phiên bản, cấu hình và bảo đảm của hệ thống tệp đang dùng.

### 4.1. Một lời gọi write không đồng nghĩa với một giao dịch

Trong POSIX, bảo đảm nguyên tử liên quan đến việc cập nhật offset khi dùng `O_APPEND`; điều đó không biến một bản ghi ứng dụng thành giao dịch có khả năng rollback. Lời gọi có thể trả về ngắn hoặc thất bại. Ngay cả khi một lần ghi nhỏ được đặt liền nhau trên tệp, hệ thống vẫn có thể gặp sự cố sau khi chỉ một phần dữ liệu được lưu bền vững.

Không nên nhầm bảo đảm của tệp thường với `PIPE_BUF` của pipe/FIFO. Với pipe hoặc FIFO, POSIX có quy tắc riêng về việc các lần ghi không vượt quá `PIPE_BUF` không bị xen kẽ với dữ liệu từ writer khác. Quy tắc này không tự động áp dụng cho tệp thông thường.

### 4.2. Khi nào cần dùng O_APPEND cùng khóa?

Nếu mỗi bản ghi được mã hóa thành một buffer hoàn chỉnh và gửi bằng một lời gọi `write()`, `O_APPEND` có thể đủ để tránh race về vị trí EOF trên hệ thống tệp có ngữ nghĩa phù hợp. Nếu bản ghi phải được ghi qua nhiều lời gọi, hoặc ứng dụng cần đọc rồi cập nhật một trạng thái chung, hãy dùng khóa bao quanh toàn bộ thao tác logic.

Kết hợp `O_APPEND` với khóa độc quyền có thể tạo giao thức rõ ràng: mở tệp ở chế độ append, lấy khóa, ghi hết bản ghi bằng vòng lặp xử lý ghi ngắn, tùy yêu cầu mà đồng bộ dữ liệu, rồi nhả khóa. Cách này chỉ phối hợp được với những writer cũng tuân thủ cùng khóa. Writer bên ngoài bỏ qua khóa vẫn có thể chen dữ liệu vào.

## 5. Tính nguyên tử, khả năng quan sát và độ bền là ba thuộc tính khác nhau

Khi nói một thao tác ghi “an toàn”, cần xác định đang nói đến thuộc tính nào:

| Thuộc tính | Câu hỏi cần trả lời | Cơ chế thường liên quan |
|---|---|---|
| Nguyên tử (atomicity) | Người đọc hoặc writer khác có thể thấy một phần thao tác logic hay dữ liệu bị xen kẽ không? | Khóa chung, thao tác thay thế nguyên tử, giao thức ghi một bản ghi phù hợp |
| Khả năng quan sát (visibility) | Khi nào tiến trình khác nhìn thấy dữ liệu vừa ghi? | Cache, bộ đệm, quy tắc đồng bộ và cơ chế đọc/ghi của hệ thống tệp |
| Độ bền (durability) | Sau khi báo thành công, dữ liệu có còn sau mất điện hoặc kernel crash không? | `fsync()`, `fdatasync()`, chế độ đồng bộ và bảo đảm của hệ thống lưu trữ |

### 5.1. Ghi thành công và đồng bộ dữ liệu

Hệ điều hành thường dùng page cache để gom và trì hoãn việc ghi dữ liệu xuống thiết bị. Vì vậy, `write()` trả về thành công không đồng nghĩa dữ liệu đã nằm bền vững trên thiết bị lưu trữ. Khi ứng dụng cần yêu cầu đồng bộ, có thể dùng `fsync(fd)` để yêu cầu đồng bộ dữ liệu và metadata cần thiết của tệp, hoặc `fdatasync(fd)` khi chỉ cần đồng bộ dữ liệu cùng metadata cần để đọc lại dữ liệu đó.

Các lời gọi đồng bộ có thể làm giảm thông lượng nếu thực hiện sau từng bản ghi. Hệ thống log có thể gom nhiều bản ghi rồi đồng bộ theo lô (group commit), cân bằng giữa hiệu năng và khoảng dữ liệu có thể mất khi sự cố xảy ra. `O_SYNC` hoặc `O_DSYNC` là các chế độ mở tệp có yêu cầu đồng bộ cho thao tác ghi, nhưng chi phí và chi tiết bảo đảm phụ thuộc nền tảng.

Nếu ứng dụng vừa tạo tệp mới hoặc thay thế tên tệp bằng `rename()`, chỉ đồng bộ nội dung tệp có thể chưa đủ để bảo đảm thay đổi tên tệp bền vững sau sự cố. Trên hệ thống hỗ trợ ngữ nghĩa POSIX, quy trình bền vững thường cần đồng bộ tệp rồi đồng bộ thư mục chứa tên tệp. Chi tiết phải được kiểm tra theo hệ điều hành và hệ thống tệp.

### 5.2. Bộ đệm ở thư viện

Thư viện I/O có bộ đệm như `stdio` có thể giữ dữ liệu trong bộ nhớ tiến trình trước khi gọi xuống hệ điều hành. `fflush()` đẩy dữ liệu từ bộ đệm thư viện sang lớp hệ điều hành; nó không thay thế `fsync()` để yêu cầu dữ liệu bền vững trên thiết bị. Với các API mức thấp như `write()`, ứng dụng làm việc trực tiếp hơn với file descriptor nhưng vẫn chịu ảnh hưởng của page cache.

Nếu một tiến trình ghi qua `FILE*` còn tiến trình khác đọc trực tiếp qua descriptor, cần chú ý đồng bộ và thời điểm flush. Trộn nhiều lớp I/O trên cùng tệp mà không có quy tắc rõ ràng có thể làm dữ liệu xuất hiện muộn hơn dự kiến hoặc gây lỗi do offset và bộ đệm không được phối hợp.

## 6. Thiết kế an toàn cho tệp có nhiều writer

Không có một mẫu duy nhất phù hợp với mọi workload. Hãy chọn mẫu dựa trên kích thước bản ghi, số writer, yêu cầu thứ tự và mức độ bền dữ liệu.

### 6.1. Một writer duy nhất

Các worker gửi sự kiện qua hàng đợi cho một tiến trình hoặc một luồng chuyên ghi. Writer duy nhất chịu trách nhiệm mã hóa bản ghi, nối vào tệp và đồng bộ theo chính sách. Cách này đơn giản hóa thứ tự, ranh giới bản ghi và xử lý lỗi. Đổi lại, hàng đợi và writer có thể trở thành điểm nghẽn; cần giới hạn hàng đợi và áp dụng backpressure khi tốc độ nhận cao hơn tốc độ ghi.

### 6.2. Nhiều writer với giao thức khóa

Mỗi writer lấy cùng một khóa độc quyền trước khi ghi một bản ghi hoàn chỉnh, xử lý mọi lần ghi ngắn, rồi nhả khóa. Reader cần dùng khóa tương thích nếu muốn đọc một trạng thái nhất quán trong khi writer có thể ghi nhiều bước. Mọi tiến trình phải dùng cùng đối tượng khóa và cùng thứ tự thao tác.

Không giữ khóa lâu hơn cần thiết. Tránh gọi mạng, chờ người dùng hoặc thực hiện công việc tốn thời gian khi đang giữ khóa. Nếu cần đồng bộ xuống thiết bị, quyết định rõ việc `fsync()` nằm trong hay ngoài vùng khóa: đặt ngoài khóa có thể tăng song song nhưng khiến thứ tự commit hoặc cam kết dữ liệu giữa các writer khó diễn giải hơn.

### 6.3. Ghi log theo bản ghi có thể phục hồi

Một định dạng log nên giúp reader nhận ra ranh giới và phát hiện bản ghi chưa hoàn chỉnh. Các lựa chọn gồm:

- Mỗi bản ghi là một dòng có delimiter rõ ràng; khi phục hồi, bỏ qua phần cuối không có delimiter kết thúc. Cần escape delimiter nếu nội dung có thể chứa ký tự đó.
- Dùng trường độ dài (length prefix) cùng loại bản ghi và checksum; reader kiểm tra đủ byte và checksum trước khi chấp nhận bản ghi.
- Gắn sequence number hoặc request ID để phát hiện trùng lặp, thiếu sự kiện và hỗ trợ thao tác idempotent khi chạy lại.

Khi khởi động lại, chương trình quét từ đầu hoặc từ checkpoint đã biết, xác định ranh giới hợp lệ cuối cùng và xử lý phần đuôi chưa hoàn chỉnh theo chính sách. Không nên âm thầm coi mọi byte cuối tệp là một bản ghi hoàn chỉnh.

### 6.4. Ghi tệp mới rồi thay thế

Nếu mục tiêu là cập nhật một tệp cấu hình hoặc snapshot mà reader luôn cần thấy phiên bản cũ hoặc phiên bản mới hoàn chỉnh, có thể ghi nội dung mới vào tệp tạm trong cùng hệ thống tệp, đồng bộ tệp tạm khi cần, rồi dùng `rename()` để thay thế tên đích. Trên các hệ thống hỗ trợ, rename trong cùng hệ thống tệp là nguyên tử đối với việc quan sát tên: reader mở tên tệp sẽ thấy phiên bản cũ hoặc phiên bản mới, thay vì một tệp bị ghi dở.

Mẫu này phù hợp với thay thế snapshot, không phải cách tự nhiên để nhiều writer nối từng sự kiện vào một log chung. Nếu có nhiều writer tạo snapshot, vẫn cần quy tắc chọn phiên bản hoặc khóa để tránh writer sau ghi đè kết quả của writer trước. Yêu cầu độ bền sau mất điện cũng cần đồng bộ tệp và thư mục theo ngữ nghĩa nền tảng.

### 6.5. Phân đoạn log

Với thông lượng cao, có thể chia log thành nhiều tệp theo writer, partition hoặc khoảng thời gian, rồi hợp nhất ở bước đọc hoặc xử lý sau. Phân đoạn giảm tranh chấp trên một tệp nóng và cho phép mở rộng song song. Đổi lại, việc xác định thứ tự toàn cục, xoay vòng tệp, dọn dữ liệu cũ và phục hồi nhiều phân đoạn phức tạp hơn.

## 7. Ví dụ: hai tiến trình cùng ghi nhật ký sự kiện

Giả sử dịch vụ có hai worker A và B cùng ghi sự kiện vào `events.log`. Mỗi sự kiện có dạng JSON một dòng. Nếu cả hai chỉ dùng `lseek(..., SEEK_END)` rồi `write()`, chúng có thể cùng chọn một offset. Nếu dùng `O_APPEND`, mỗi lời gọi ghi được đặt tại EOF theo ngữ nghĩa của hệ thống tệp, nhưng bản ghi vẫn có nguy cơ bị chia thành nhiều lần ghi hoặc bị ghi thiếu.

Một giao thức có thể áp dụng như sau:

1. Mã hóa toàn bộ sự kiện thành một buffer hoàn chỉnh, thêm delimiter kết thúc và kiểm tra kích thước.
2. Mở log với `O_APPEND` và lấy khóa độc quyền chung.
3. Gọi hàm `write_all()` để lặp đến khi ghi hết buffer hoặc gặp lỗi; xử lý `EINTR`, ghi ngắn và lỗi I/O.
4. Nếu yêu cầu độ bền cao, gọi `fsync()` theo chính sách commit đã chọn.
5. Nhả khóa và ghi nhận kết quả. Nếu có lỗi giữa bản ghi, đánh dấu lỗi để quy trình phục hồi có thể nhận ra phần đuôi không hoàn chỉnh.

Trong giao thức này, khóa bảo vệ toàn bộ chuỗi thao tác của các writer hợp tác; `O_APPEND` đặt mỗi lần ghi ở cuối tệp; vòng lặp `write_all()` xử lý ghi ngắn; `fsync()` yêu cầu đồng bộ dữ liệu. Bốn phần giải quyết bốn vấn đề khác nhau. Nếu một writer khác không lấy khóa, hoặc hệ thống tệp không cung cấp ngữ nghĩa append/khóa như giả định, bảo đảm của giao thức bị suy giảm.

## 8. Những câu hỏi cần kiểm tra khi triển khai

Trước khi đưa một thiết kế nhiều writer vào sử dụng, hãy trả lời các câu hỏi sau:

- Các writer là nhiều luồng trong một tiến trình, nhiều tiến trình trên một máy hay nhiều máy qua hệ thống tệp mạng?
- Tất cả bên ghi có dùng cùng một API khóa và cùng đối tượng tệp không?
- Một bản ghi logic được ghi bằng một lời gọi hay nhiều lời gọi? Chương trình xử lý ghi ngắn và lỗi giữa chừng ra sao?
- Reader có thể đọc trong lúc writer đang ghi không? Reader có khóa hoặc cách nhận diện bản ghi hoàn chỉnh không?
- Yêu cầu chỉ là không ghi đè, hay còn cần thứ tự, tính nguyên tử của bản ghi, và độ bền sau mất điện?
- Hệ thống tệp thực tế là ext4, XFS, NTFS, NFS, SMB hay một lớp lưu trữ khác? Ngữ nghĩa khóa, append, cache và đồng bộ của môi trường đó đã được xác minh chưa?
- Hàng đợi, thời gian chờ khóa, số lần thử lại, lỗi I/O và độ trễ đồng bộ có được quan sát để phát hiện nghẽn không?

## 9. Những điểm cần ghi nhớ

- `lseek(EOF)` rồi `write()` là hai thao tác riêng; nhiều writer có thể cùng chọn một offset và ghi đè dữ liệu.
- Khóa tệp phối hợp các tiến trình cùng tuân thủ giao thức. Khóa tư vấn không tự ngăn một writer bỏ qua khóa.
- `O_APPEND` xử lý việc chọn cuối tệp cho từng thao tác ghi theo ngữ nghĩa của hệ thống tệp; nó không biến nhiều lần ghi thành một bản ghi logic nguyên tử.
- Một lời gọi `write()` có thể ghi ngắn hoặc thất bại. Ứng dụng phải kiểm tra kết quả, xử lý phần còn lại và thiết kế cách phục hồi bản ghi chưa hoàn chỉnh.
- Ghi thành công, dữ liệu có thể được tiến trình khác quan sát và dữ liệu bền vững sau sự cố là ba bảo đảm khác nhau. `fflush()` không thay thế `fsync()`.
- Một writer duy nhất, giao thức khóa, log có thể phục hồi, thay thế snapshot bằng rename hoặc phân đoạn log là các lựa chọn thiết kế với chi phí khác nhau.

Khi đánh giá một tệp được nhiều bên cập nhật, hãy xác định rõ đơn vị nguyên tử mà ứng dụng cần bảo vệ, các bên nào tham gia giao thức, và mức bảo đảm cần có khi tiến trình hoặc máy gặp sự cố. Chỉ khi ba điều đó được làm rõ, việc chọn khóa, append và đồng bộ dữ liệu mới đáp ứng đúng yêu cầu của hệ thống.
