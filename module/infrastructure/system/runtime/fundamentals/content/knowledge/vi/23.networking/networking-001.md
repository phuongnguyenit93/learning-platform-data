# Socket như một tài nguyên được quản lý trong vòng đời chương trình

## 1. Socket là tài nguyên gì?

Một chương trình giao tiếp qua mạng thường cần một **socket**. Socket là điểm cuối giao tiếp do hệ điều hành hoặc môi trường thực thi cung cấp. Chương trình dùng socket để gửi và nhận dữ liệu, còn hệ điều hành quản lý trạng thái mạng, bộ đệm, hàng đợi, địa chỉ và các tài nguyên liên quan.

Socket thường được chương trình nhìn thấy thông qua một handle: có thể là file descriptor, socket handle hoặc một đối tượng trừu tượng do runtime cung cấp. Handle cho phép chương trình tham chiếu tới tài nguyên hệ thống; bản thân con số hoặc token đó không phải toàn bộ socket.

Vì socket tiêu thụ tài nguyên và có trạng thái thay đổi theo thời gian, nó cần được quản lý trong suốt vòng đời chương trình:

1. Tạo socket.
2. Cấu hình các tùy chọn cần thiết.
3. Gắn địa chỉ và cổng nếu vai trò yêu cầu.
4. Kết nối tới peer hoặc chuyển sang trạng thái lắng nghe.
5. Trao đổi dữ liệu.
6. Ngừng gửi/nhận hoặc hủy các thao tác đang chờ.
7. Đóng handle và giải phóng tài nguyên.

Nếu một nhánh xử lý quên đóng socket, giữ socket quá lâu hoặc đóng khi worker khác còn sử dụng, chương trình có thể rò rỉ tài nguyên, mất dữ liệu, gặp lỗi truy cập handle hoặc không thể nhận thêm kết nối.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ việc thực thi của **chương trình và phần mềm nói chung**, không thuộc riêng một ngôn ngữ lập trình nào. Bài này xem socket như tài nguyên hệ thống có ownership, trạng thái và quy tắc cleanup; chi tiết API phụ thuộc hệ điều hành và runtime.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích socket và handle được quản lý như thế nào trong tiến trình.
2. Phân biệt listening socket với socket kết nối đã được accept.
3. Mô tả các giai đoạn tạo, cấu hình, bind, listen, accept, connect và close.
4. Phân biệt shutdown một chiều với đóng socket.
5. Quản lý ownership khi socket được chia sẻ giữa nhiều luồng hoặc tác vụ.
6. Xử lý timeout, cancellation, I/O đang chờ và completion đến muộn.
7. Nhận diện socket leak, cạn descriptor và các lỗi vòng đời thường gặp.

## 2. Socket, handle và kết nối mạng

Ba khái niệm này liên quan nhưng không đồng nghĩa:

- **Socket:** điểm cuối giao tiếp do hệ thống cung cấp, có loại, giao thức, trạng thái và bộ đệm.
- **Handle:** tham chiếu mà tiến trình dùng để thao tác với socket. Trên một số hệ thống là số nguyên; trên hệ thống khác là giá trị hoặc đối tượng opaque.
- **Connection:** quan hệ giao tiếp giữa các peer theo một giao thức. Với TCP, một kết nối được nhận diện bởi các endpoint và trạng thái giao thức; một socket handle là cách tiến trình thao tác với một đầu của kết nối.

Một socket có thể chưa kết nối, đang kết nối, đang lắng nghe hoặc đã kết nối. Không phải socket nào cũng đại diện cho một kết nối TCP: socket datagram có thể gửi/nhận các gói độc lập và có ngữ nghĩa khác.

### 2.1. Handle không phải định danh vĩnh viễn

Một handle có thể được hệ điều hành tái sử dụng sau khi đóng. Ví dụ, một file descriptor vừa đóng có thể được cấp lại cho socket hoặc tệp mới. Vì vậy, không nên lưu một số handle lâu hơn vòng đời tài nguyên rồi giả định nó luôn tham chiếu tới cùng đối tượng.

Trong hệ thống bất đồng bộ, một sự kiện cũ có thể tới sau khi handle đã đóng và giá trị số đã được tái sử dụng. Có thể dùng operation ID hoặc generation token để xác định sự kiện thuộc lần sử dụng nào.

### 2.2. Socket là tài nguyên có giới hạn

Socket tiêu thụ tài nguyên ở nhiều lớp:

- Handle hoặc descriptor trong tiến trình.
- Cấu trúc dữ liệu và trạng thái giao thức trong kernel.
- Bộ đệm gửi và nhận.
- Bản ghi định tuyến, trạng thái kết nối và tài nguyên mạng.
- Bộ nhớ của runtime hoặc wrapper phía ứng dụng.

Vì vậy, tạo socket không giới hạn có thể làm tiến trình hoặc hệ thống cạn tài nguyên ngay cả khi mỗi socket chưa truyền nhiều dữ liệu.

## 3. Vòng đời tổng quát của socket

Một socket hướng kết nối phía máy chủ thường đi qua các trạng thái khái niệm sau:

~~~text
          CREATED
             |
             v
        CONFIGURED
             |
             v
          BOUND
             |
             v
         LISTENING
             |
        accept request
             |
             v
       CONNECTED SOCKET
             |
       send / receive
             |
             v
      HALF-CLOSED hoặc
       CLOSING / CLOSED
~~~

Socket phía client thường có đường đi khác:

~~~text
CREATED -> CONFIGURED -> CONNECTING -> CONNECTED
                                  \-> FAILED
CONNECTED -> SHUTDOWN -> CLOSING -> CLOSED
~~~

Đây là mô hình khái niệm, không phải một state machine bắt buộc của mọi API. Socket datagram, socket nội bộ máy, socket không kết nối và các giao thức khác có thể bỏ qua hoặc thay đổi một số trạng thái.

### 3.1. Trạng thái ứng dụng và trạng thái hệ thống

Ứng dụng có thể đánh dấu một kết nối là **CLOSING** ngay khi bắt đầu shutdown. Nhưng kernel có thể vẫn đang xử lý dữ liệu đã gửi, thông báo đóng kết nối hoặc thao tác I/O đang chờ. Trạng thái của wrapper phía ứng dụng và trạng thái thực tế của tài nguyên hệ thống cần được phối hợp.

### 3.2. Không phải mọi thao tác đều thành công

Bind có thể thất bại do địa chỉ hoặc cổng không dùng được. Connect có thể timeout hoặc bị từ chối. Accept có thể trả lỗi tạm thời. Read/write có thể partial hoặc báo peer đã đóng. Mỗi bước cần một đường xử lý lỗi và cleanup phù hợp.

## 4. Tạo socket và chọn loại giao tiếp

Khi tạo socket, chương trình thường chỉ định họ địa chỉ, loại socket và giao thức:

- **Address family:** loại địa chỉ, ví dụ IPv4, IPv6 hoặc họ địa chỉ nội bộ máy.
- **Socket type:** kiểu truyền dữ liệu, ví dụ stream hoặc datagram.
- **Protocol:** giao thức cụ thể hoặc lựa chọn mặc định phù hợp với type.

### 4.1. Stream socket

Stream socket cung cấp luồng byte có thứ tự. Với TCP, giao thức cung cấp kết nối, kiểm soát truyền và phát hiện một số tình trạng mất kết nối. Ứng dụng vẫn phải tự định nghĩa ranh giới thông điệp.

Một lần gửi một thông điệp ở phía ứng dụng không bảo đảm phía nhận nhận được đúng một lần đọc tương ứng. Dữ liệu có thể được chia thành nhiều lần đọc hoặc nhiều lần gửi được gộp vào một lần đọc.

### 4.2. Datagram socket

Datagram socket gửi và nhận các đơn vị dữ liệu riêng biệt. Với UDP, mỗi datagram có ranh giới riêng nhưng không có bảo đảm giao nhận, thứ tự hoặc chống trùng lặp như TCP. Ứng dụng cần tự xử lý các yêu cầu đó nếu nghiệp vụ cần.

### 4.3. Socket nội bộ máy và các loại khác

Một số hệ thống cung cấp socket giao tiếp giữa các tiến trình trên cùng máy, socket raw hoặc loại socket chuyên dụng. Khả năng, quyền truy cập và vòng đời của chúng phụ thuộc nền tảng.

### 4.4. Tạo socket chưa có nghĩa là đã có kết nối

Sau khi tạo, socket chỉ là một endpoint tài nguyên. Nó có thể chưa được bind, chưa kết nối và chưa sẵn sàng trao đổi dữ liệu. Ứng dụng cần đi qua các bước phù hợp với vai trò client, server hoặc datagram.

## 5. Cấu hình socket trước khi sử dụng

Sau khi tạo, chương trình có thể cấu hình các thuộc tính:

- Chế độ blocking hoặc non-blocking.
- Thời gian chờ hoặc timeout nếu API hỗ trợ.
- Kích thước bộ đệm gửi/nhận.
- Cho phép hoặc không cho phép tái sử dụng địa chỉ theo quy tắc nền tảng.
- Tắt/bật một số thuật toán hoặc tính năng của giao thức.
- Chế độ close-on-exec hoặc hành vi kế thừa handle.
- Các tùy chọn bảo mật và giao thức ở tầng cao hơn.

Không có một bộ tùy chọn tối ưu cho mọi socket. Cần chọn theo loại dịch vụ, tải, nền tảng và hợp đồng giao tiếp.

### 5.1. Blocking và non-blocking

Với blocking socket, thao tác có thể chờ cho tới khi có tiến triển, hoàn tất hoặc gặp lỗi theo hợp đồng API. Với non-blocking socket, thao tác trả về ngay nếu hiện tại không thể tiến hành thêm; chương trình nhận trạng thái như would-block và chờ sự kiện phù hợp.

Non-blocking thường hữu ích khi một event loop quản lý nhiều kết nối. Blocking có thể phù hợp với worker riêng hoặc chương trình đơn giản có số lượng kết nối nhỏ.

### 5.2. Cấu hình phải phù hợp với mô hình I/O

Nếu runtime dùng readiness poller, socket thường cần non-blocking để readiness không dẫn tới một thao tác chờ dài. Nếu dùng completion API, vòng đời buffer và operation context phải tuân thủ hợp đồng của API đó.

### 5.3. Không giả định tùy chọn có cùng ý nghĩa trên mọi hệ điều hành

Tên tùy chọn có thể giống nhau nhưng chi tiết về tái sử dụng địa chỉ, kế thừa non-blocking, timeout và linger có thể khác. Cần dựa trên tài liệu nền tảng thay vì suy rộng từ một hệ điều hành.

## 6. Bind: gắn socket với địa chỉ cục bộ

**Bind** gắn socket với một địa chỉ cục bộ, thường gồm địa chỉ IP và cổng. Máy chủ thường bind vào địa chỉ/cổng mà nó muốn nhận kết nối hoặc datagram.

~~~text
socket = createSocket(STREAM)
configure(socket)
bind(socket, localAddress, localPort)
~~~

### 6.1. Bind vào địa chỉ cụ thể

Máy chủ có thể bind vào một địa chỉ giao diện mạng cụ thể để chỉ nhận lưu lượng đi tới giao diện đó. Điều này hữu ích khi máy có nhiều card mạng hoặc cần tách mạng nội bộ và mạng công khai.

### 6.2. Bind vào địa chỉ wildcard

Một địa chỉ wildcard thường có nghĩa socket nhận trên các địa chỉ phù hợp của họ địa chỉ đó. Ý nghĩa chính xác phụ thuộc nền tảng và cấu hình IPv4/IPv6. Không nên giả định bind wildcard IPv6 luôn bao gồm IPv4 hoặc ngược lại.

### 6.3. Cổng đã được sử dụng

Bind có thể thất bại nếu địa chỉ/cổng xung đột với socket khác hoặc chính sách hệ thống không cho phép. Tùy chọn reuse có quy tắc riêng; không nên bật một cách máy móc để che lỗi quản lý vòng đời.

### 6.4. Client có cần bind không?

Client thường để hệ điều hành tự chọn địa chỉ và cổng cục bộ phù hợp khi connect. Tuy nhiên, client có thể bind trước nếu cần chọn giao diện, địa chỉ nguồn hoặc cổng nguồn cụ thể.

## 7. Listen và accept ở phía máy chủ

Với socket hướng kết nối, máy chủ thường chuyển socket đã bind sang trạng thái lắng nghe bằng thao tác listen. Socket này được gọi là **listening socket**.

~~~text
listener = createSocket(STREAM)
configure(listener)
bind(listener, serverAddress, serverPort)
listen(listener, backlog)

while serverRunning:
    connectionSocket = accept(listener)
    handleConnection(connectionSocket)
~~~

### 7.1. Listening socket và accepted socket là hai tài nguyên khác nhau

Listening socket nhận yêu cầu kết nối mới. Khi accept thành công, hệ thống trả về một socket mới đại diện cho kết nối với một client cụ thể.

Listening socket tiếp tục tồn tại để nhận các kết nối khác. Accepted socket được quản lý riêng và cần được đóng khi phiên giao tiếp tương ứng kết thúc.

Đóng accepted socket không có nghĩa là đóng listener; đóng listener cũng không tự động thay thế cleanup của mọi accepted socket mà ứng dụng đang giữ.

### 7.2. Backlog

Backlog thường liên quan tới lượng yêu cầu kết nối có thể chờ được accept, nhưng cách hệ điều hành diễn giải và giới hạn giá trị có thể khác nhau. Nó không phải giới hạn tổng số client đang được ứng dụng phục vụ.

Nếu ứng dụng accept chậm, hàng đợi kết nối có thể đầy hoặc hệ thống có thể từ chối/đánh rơi yêu cầu theo chính sách nền tảng.

### 7.3. Accept có thể blocking hoặc non-blocking

Trong mô hình blocking, accept chờ tới khi có kết nối hoặc lỗi. Trong mô hình readiness, listener báo readable khi có kết nối có thể accept; accept non-blocking vẫn phải xử lý trường hợp không còn kết nối sẵn sàng tại thời điểm gọi.

### 7.4. Cấu hình accepted socket

Không nên giả định mọi tùy chọn của listener đều được kế thừa giống nhau sang socket được accept. Tùy nền tảng, chế độ non-blocking hoặc close-on-exec có thể cần được thiết lập rõ trên accepted socket.

## 8. Connect ở phía client

Client thường tạo socket rồi gọi connect tới địa chỉ và cổng của server:

~~~text
clientSocket = createSocket(STREAM)
configure(clientSocket)
connect(clientSocket, serverAddress, serverPort)
~~~

Connect có thể thành công, bị từ chối, thất bại do định tuyến hoặc hết thời gian chờ. Với blocking connect, luồng có thể chờ trong thời gian thiết lập. Với non-blocking connect, thao tác có thể báo đang tiến hành; runtime cần chờ sự kiện phù hợp rồi kiểm tra kết quả cuối.

### 8.1. Writable không tự chứng minh connect thành công

Trong một số mô hình non-blocking, socket báo writable khi quá trình connect đã đi tới một kết quả cần kiểm tra. Ứng dụng phải truy vấn trạng thái lỗi hoặc dùng completion status theo API. Writable có thể tương ứng với thành công hoặc thất bại của connect.

### 8.2. Timeout và retry

Connect timeout không nhất thiết cho biết server chưa nhận bất kỳ gói tin nào. Trạng thái mạng có thể không rõ. Retry cần có giới hạn, backoff và xử lý việc tạo socket mới hoặc đóng socket cũ theo hợp đồng.

### 8.3. Mỗi lần connect cần một chính sách vòng đời

Nếu connect thất bại, ứng dụng phải quyết định socket có thể được tái sử dụng theo API hay cần đóng và tạo socket mới. Không nên giữ socket lỗi trong pool rồi giao cho request khác mà không xác nhận trạng thái.

## 9. Trao đổi dữ liệu qua socket

Sau khi kết nối hoặc thiết lập endpoint phù hợp, ứng dụng có thể đọc và ghi dữ liệu.

### 9.1. Stream là luồng byte

Với stream socket, ứng dụng phải định nghĩa framing, ví dụ:

- Tiền tố độ dài.
- Dấu phân cách.
- Header có trường độ dài.
- Khung dữ liệu cố định.
- Một định dạng thông điệp có quy tắc parse rõ.

Không nên giả định một lần send tương ứng một lần receive.

### 9.2. Datagram giữ ranh giới gói

Với datagram, một lần nhận thường trả về một datagram hoặc trạng thái liên quan. Nếu buffer nhận nhỏ hơn datagram, phần còn lại có thể bị cắt hoặc xử lý theo quy tắc API. Cần kiểm tra kích thước và trạng thái truncation nếu nền tảng cung cấp.

### 9.3. Partial read và partial write

Read hoặc write có thể chỉ xử lý một phần số byte yêu cầu. Ứng dụng cần lưu offset, phần dữ liệu còn lại và trạng thái parser. Không được bỏ phần chưa ghi hoặc gửi lại phần đã ghi.

### 9.4. EOF và đóng một chiều

Với stream socket, EOF ở chiều đọc thường cho biết peer đã kết thúc việc gửi dữ liệu. Điều đó không nhất thiết có nghĩa phía local không thể gửi thêm dữ liệu. Cần xem xét half-close và giao thức ứng dụng trước khi đóng toàn bộ socket.

## 10. Socket trong mô hình bất đồng bộ

Một socket có thể được đăng ký với poller để nhận readiness hoặc gắn với các thao tác completion đang chờ.

### 10.1. Readiness

Runtime đăng ký quan tâm readable/writable. Khi nhận readiness, ứng dụng thực hiện I/O non-blocking và kiểm tra kết quả thực tế. Socket và handle phải còn hợp lệ trong suốt thời gian poller có thể trả sự kiện.

### 10.2. Completion

Runtime submit một thao tác I/O. Buffer, operation context và socket phải còn hợp lệ theo hợp đồng cho tới khi completion hoặc trạng thái kết thúc tương ứng được nhận.

### 10.3. Unregister trước khi giải phóng

Khi đóng socket, runtime thường cần ngừng theo dõi handle và xử lý các sự kiện đã được poller trả về nhưng chưa dispatch. Unregister không nhất thiết xóa mọi sự kiện đã nằm trong batch. Handler cần kiểm tra trạng thái và generation trước khi truy cập socket.

### 10.4. Không để callback giữ socket vô thời hạn

Một callback hoặc tác vụ nền có thể vô tình giữ tham chiếu tới socket sau khi request đã hoàn tất. Cần xác định rõ ai giữ quyền sở hữu và khi nào tham chiếu phải được bỏ.

## 11. Shutdown một chiều và close toàn bộ socket

Đối với socket hướng kết nối, **shutdown** và **close** có mục đích khác nhau:

- **Shutdown:** tắt một hoặc cả hai hướng gửi/nhận theo ngữ nghĩa API và giao thức.
- **Close:** đóng handle của tiến trình và bắt đầu hoặc hoàn tất việc giải phóng tham chiếu tới tài nguyên socket theo quy tắc nền tảng.

### 11.1. Half-close

TCP hỗ trợ đóng một chiều. Ví dụ, phía client có thể báo rằng nó sẽ không gửi thêm dữ liệu nhưng vẫn tiếp tục nhận phản hồi. Phía server đọc được EOF ở chiều nhận từ client, xử lý dữ liệu đã nhận rồi gửi phản hồi qua chiều còn lại.

~~~text
Client                         Server
  |                               |
  | -------- request ------------>|
  |                               |
  | ---- shutdown send ---------->|
  |                               |
  | <------- response ------------|
  |                               |
  | -------- close -------------->|
~~~

Đây là sơ đồ khái niệm. Thứ tự và tín hiệu đóng cụ thể phụ thuộc giao thức ứng dụng.

### 11.2. Shutdown receive và shutdown send

Một API có thể cho phép tắt riêng chiều nhận hoặc chiều gửi. Sau khi shutdown send, dữ liệu đã xếp hàng có thể được xử lý theo quy tắc hệ thống rồi peer nhận tín hiệu kết thúc luồng. Sau khi shutdown receive, ứng dụng không tiếp tục nhận dữ liệu theo cách thông thường.

Không nên gọi shutdown chỉ vì một thao tác read tạm thời trả would-block.

### 11.3. Close không đồng nghĩa peer đã xử lý dữ liệu

Close handle local không phải xác nhận nghiệp vụ rằng peer đã nhận và xử lý mọi byte. Nếu cần xác nhận, giao thức ứng dụng phải có ACK hoặc phản hồi xác nhận riêng.

### 11.4. Linger và hành vi close

Một số nền tảng cung cấp tùy chọn ảnh hưởng tới việc close chờ dữ liệu gửi hoặc xử lý dữ liệu chưa được xác nhận. Hành vi này có thể thay đổi cách close trả về và cách kết nối kết thúc. Không nên dựa vào giả định rằng close luôn flush toàn bộ dữ liệu hoặc luôn trả về ngay.

## 12. Ownership: ai chịu trách nhiệm đóng socket?

Một socket cần có quy tắc ownership rõ ràng. Nếu nhiều thành phần cùng giữ handle, phải biết:

- Ai tạo socket?
- Ai được phép đọc và ghi?
- Ai có quyền shutdown?
- Ai chịu trách nhiệm close?
- Ai xử lý lỗi cuối cùng?
- Ai bảo đảm các thao tác đang chờ đã kết thúc?

### 12.1. Single owner

Một mô hình dễ suy luận là một thành phần sở hữu socket và chịu trách nhiệm đóng. Các thành phần khác gửi yêu cầu hoặc sử dụng giao diện do owner cung cấp thay vì tự ý close handle.

Ví dụ, event loop sở hữu socket kết nối; worker chỉ nhận dữ liệu đã sao chép hoặc buffer được chuyển quyền sở hữu, rồi trả kết quả về event loop.

### 12.2. Shared reference không đồng nghĩa shared close authority

Nhiều thành phần có thể giữ tham chiếu tới một đối tượng socket wrapper, nhưng điều đó không nhất thiết có nghĩa mọi thành phần đều được quyền đóng. Có thể dùng một owner duy nhất và các borrowed reference có thời hạn.

### 12.3. Duplicate handle

Một số hệ điều hành cho phép duplicate hoặc kế thừa handle. Các handle đó có thể cùng tham chiếu tới tài nguyên nền hoặc chia sẻ một số trạng thái. Đóng một handle chưa chắc đã giải phóng tài nguyên cuối cùng nếu còn tham chiếu khác.

Ngữ nghĩa duplicate khác nhau theo nền tảng. Cần quản lý từng bản sao và xác định khi nào tham chiếu cuối cùng được đóng.

### 12.4. Ownership chuyển giao

Nếu một thành phần chuyển socket cho worker hoặc thành phần khác, hợp đồng nên xác định rõ thời điểm chuyển:

1. Thành phần cũ ngừng truy cập.
2. Thành phần mới nhận quyền sở hữu.
3. Trạng thái và các thao tác đang chờ được chuyển hoặc hoàn tất.
4. Chỉ owner hiện tại được quyết định cleanup.

Chuyển ownership không rõ ràng có thể dẫn tới double-close hoặc use-after-close.

## 13. Socket được chia sẻ giữa nhiều luồng

Một socket có thể được nhiều luồng sử dụng, nhưng tính an toàn của từng API và thứ tự dữ liệu cần được xem xét riêng.

### 13.1. Nhiều reader

Nếu nhiều luồng cùng đọc một stream socket, byte có thể được phân chia giữa các lần đọc theo lịch thực thi. Một luồng có thể nhận phần đầu thông điệp, luồng khác nhận phần sau. Điều này làm parser khó quản lý nếu giao thức yêu cầu xử lý theo một chuỗi byte thống nhất.

Một thiết kế phổ biến là một reader sở hữu luồng đầu vào, parse thành thông điệp hoàn chỉnh rồi phân phối task cho worker.

### 13.2. Nhiều writer

Nếu nhiều luồng cùng ghi vào một stream, dữ liệu của các lần ghi có thể xen kẽ theo cách phụ thuộc API và kích thước thao tác. Không nên giả định mỗi thông điệp lớn luôn được gửi như một khối không thể chia cắt.

Có thể dùng một write queue và một writer duy nhất, hoặc khóa/giao thức đảm bảo thứ tự framing. Cần theo dõi partial write và offset cho từng thông điệp.

### 13.3. Close đồng thời với I/O

Một luồng có thể đang đọc trong khi luồng khác close socket. Hành vi kết quả phụ thuộc hệ điều hành và API; thao tác có thể thất bại, bị hủy hoặc gặp trạng thái không còn hợp lệ. Cần một giao thức dừng:

- Đánh dấu socket đang đóng.
- Ngừng nhận thao tác mới.
- Hủy hoặc chờ các thao tác đang chờ theo hợp đồng.
- Đợi worker không còn truy cập tài nguyên.
- Unregister khỏi poller.
- Close đúng một lần theo ownership.

### 13.4. Khóa không thay thế ownership

Khóa có thể bảo vệ thao tác đồng thời, nhưng không tự giải quyết ai có quyền đóng socket hoặc buffer còn sống bao lâu. Cần cả quy tắc ownership và đồng bộ.

## 14. Timeout, cancellation và thao tác đang chờ

Socket có thể tồn tại lâu hơn một request cụ thể. Một request timeout không nhất thiết có nghĩa socket cần đóng; một kết nối có thể được tái sử dụng cho request tiếp theo nếu giao thức cho phép.

### 14.1. Timeout connect

Connect có thể chưa hoàn tất khi deadline tới. Ứng dụng cần hủy hoặc đóng socket theo hợp đồng của API, giải phóng operation context và tránh để completion cũ được áp dụng vào một request mới.

### 14.2. Timeout read/write

Timeout một lần đọc có thể chỉ có nghĩa request hiện tại không thể tiếp tục chờ. Socket vẫn có thể hợp lệ và tiếp tục phục vụ request khác nếu giao thức hỗ trợ. Nhưng nếu một stream parser đã tiêu thụ một phần thông điệp, ứng dụng phải biết trạng thái byte đã nhận để không làm sai framing.

### 14.3. Cancellation không luôn dừng I/O tức thì

Một thao tác I/O đã submit có thể tiếp tục trong hệ thống sau khi ứng dụng yêu cầu hủy. Buffer và context không được giải phóng cho tới khi trạng thái cuối xác nhận thao tác không còn truy cập chúng.

### 14.4. Completion muộn

Nếu request đã timeout hoặc socket đã chuyển sang CLOSING, completion đến sau cần được kiểm tra bằng operation ID, generation và trạng thái. Kết quả cũ có thể cần được bỏ qua nhưng tài nguyên đi kèm vẫn phải được giải phóng đúng cách.

## 15. Socket leak và cạn tài nguyên

**Socket leak** xảy ra khi socket không còn cần thiết nhưng handle hoặc tham chiếu tới tài nguyên vẫn được giữ. Một ứng dụng có thể tạo socket liên tục mà chỉ đóng trên đường thành công; các nhánh lỗi, timeout hoặc cancellation bị bỏ sót sẽ tích lũy handle.

Dấu hiệu có thể gồm:

- Tiến trình không tạo được socket hoặc mở tệp mới.
- Lỗi accept/connect xuất hiện dù cấu hình mạng không đổi.
- Số handle/descriptor tăng theo thời gian.
- Bộ nhớ kernel hoặc bộ nhớ tiến trình tăng.
- Kết nối cũ vẫn tồn tại lâu hơn dự kiến.
- Shutdown mất nhiều thời gian do nhiều socket còn hoạt động.

### 15.1. Các nguyên nhân thường gặp

- Quên close khi connect thất bại.
- Không đóng accepted socket sau khi xử lý request.
- Không cleanup khi parser hoặc authentication lỗi.
- Timeout nhưng worker vẫn giữ socket.
- Callback hoặc closure giữ tham chiếu lâu hơn cần thiết.
- Duplicate hoặc inherited handle không được đóng ở mọi tiến trình.
- Pool giữ socket không giới hạn hoặc không loại bỏ kết nối hỏng.
- Unregister poller nhưng quên đóng handle, hoặc close nhưng vẫn giữ đăng ký/sự kiện stale.

### 15.2. Giới hạn descriptor

Hệ điều hành thường đặt giới hạn số descriptor hoặc handle mà tiến trình có thể mở. Khi chạm giới hạn, thao tác tạo socket hoặc accept có thể thất bại. Một số hệ thống còn có giới hạn tài nguyên ở cấp người dùng, container hoặc toàn máy.

Không nên xử lý lỗi cạn descriptor bằng cách retry vô hạn. Cần giảm tải, đóng tài nguyên không cần thiết, điều tra leak và có chính sách phục hồi.

### 15.3. Cổng tạm và trạng thái kết nối

Client thường dùng cổng nguồn tạm do hệ điều hành chọn. Tạo và đóng kết nối quá nhanh hoặc giữ nhiều kết nối trong trạng thái giao thức có thể làm cạn dải cổng hoặc tài nguyên mạng. Cần xem xét tái sử dụng kết nối, giới hạn đồng thời và hành vi timeout phù hợp.

## 16. Cleanup xác định và vòng đời wrapper

Một runtime có thể bọc socket handle trong một đối tượng quản lý. Khi wrapper bị hủy hoặc không còn tham chiếu, bộ nhớ của wrapper có thể được thu hồi, nhưng việc đóng socket hệ thống cần được thực hiện theo hợp đồng tài nguyên.

### 16.1. Close tường minh

Một cách an toàn là cung cấp thao tác close/dispose/shutdown tường minh và gọi nó ở mọi đường kết thúc:

~~~text
socket = createSocket()

try:
    configureAndUse(socket)
finally:
    closeSocket(socket)
~~~

Đây là mã giả. Cơ chế finally, scope guard, RAII hoặc API tương đương giúp đảm bảo cleanup khi hàm trả về hoặc phát sinh lỗi.

### 16.2. Không dựa vào garbage collection để đóng socket đúng thời điểm

Nếu wrapper chỉ được đóng khi GC thu hồi đối tượng, thời điểm đóng có thể không xác định. Socket có thể tiếp tục chiếm descriptor và tài nguyên mạng sau khi ứng dụng không còn cần.

Finalizer hoặc cleanup hook có thể là lớp dự phòng trong một số runtime, nhưng không nên thay thế close tường minh.

### 16.3. Idempotent close

API wrapper có thể thiết kế close an toàn khi được gọi nhiều lần: lần đầu chuyển trạng thái sang CLOSED và giải phóng; lần sau không thực hiện giải phóng lặp. Tuy nhiên, không nên giả định mọi API hệ thống cho phép close cùng handle nhiều lần an toàn, nhất là khi giá trị handle đã được tái sử dụng.

Một wrapper nên theo dõi trạng thái và bảo đảm chỉ owner thực hiện close thực tế một lần.

## 17. Graceful shutdown của máy chủ

Khi máy chủ dừng, đóng listener ngay lập tức chưa đủ nếu còn nhiều kết nối và request đang xử lý. Một quy trình graceful shutdown thường gồm:

1. Chuyển server sang trạng thái ngừng nhận request mới.
2. Ngừng accept hoặc unregister listener.
3. Thông báo cho các kết nối hiện tại về thời điểm dừng nếu giao thức hỗ trợ.
4. Cho request đang chạy một khoảng thời gian hoàn tất có giới hạn.
5. Ngừng nhận thêm dữ liệu hoặc từ chối request mới trên các kết nối đang drain.
6. Gửi phản hồi cuối và shutdown chiều gửi phù hợp.
7. Hủy hoặc chờ I/O đang chờ theo deadline.
8. Đóng accepted socket và listener.
9. Giải phóng poller registration, timer, buffer và worker context.

### 17.1. Draining

Draining là giai đoạn không nhận thêm công việc mới nhưng cho công việc đã nhận hoàn tất. Cần có deadline để shutdown không chờ vô hạn nếu client không gửi đủ dữ liệu hoặc worker bị chặn.

### 17.2. Force close

Nếu hết deadline, server có thể phải hủy request và đóng các socket còn lại. Khi đó, ứng dụng cần ghi nhận request bị gián đoạn và dựa vào giao thức để client có thể retry an toàn.

### 17.3. Không để worker sống lâu hơn owner

Nếu worker vẫn giữ socket hoặc buffer sau khi server đã giải phóng đối tượng quản lý, có thể xảy ra use-after-close hoặc rò rỉ. Shutdown cần đợi worker kết thúc hoặc chuyển ownership theo quy tắc rõ.

## 18. Bảo mật và cấu hình vòng đời socket

Quản lý socket cũng có khía cạnh bảo mật:

- Chỉ bind vào địa chỉ và giao diện mạng cần thiết.
- Giới hạn số kết nối và số request đồng thời.
- Đặt timeout cho handshake, đọc, ghi và request.
- Giới hạn kích thước thông điệp và buffer.
- Đóng socket khi xác thực hoặc giao thức thất bại.
- Không để socket nhạy cảm bị kế thừa ngoài ý muốn qua tiến trình con.
- Xác minh peer và dùng lớp bảo mật phù hợp khi giao tiếp qua mạng không tin cậy.

### 18.1. Socket không tự cung cấp mã hóa ứng dụng

Socket TCP chỉ cung cấp kênh truyền byte. Nếu cần bảo mật nội dung, xác thực peer và tính toàn vẹn, ứng dụng cần một giao thức bảo mật như TLS hoặc cơ chế phù hợp khác. Vòng đời của phiên bảo mật có thể có bước handshake và close notification riêng.

### 18.2. Đóng kết nối bảo mật

Với giao thức có thông điệp đóng phiên như TLS close notification, đóng socket bên dưới mà không thực hiện quy trình kết thúc phù hợp có thể khiến peer không phân biệt được kết thúc sạch với kết nối bị cắt. Cần tuân thủ giao thức và deadline shutdown của ứng dụng.

### 18.3. Kết nối không hoạt động

Socket mở nhưng không có lưu lượng có thể giữ tài nguyên lâu. Chính sách idle timeout, keepalive hoặc health check có thể giúp phát hiện kết nối chết, nhưng các cơ chế này có ngữ nghĩa và độ trễ khác nhau; không nên dùng thay thế lẫn nhau.

## 19. Quan sát và chẩn đoán vòng đời socket

Các chỉ số sau giúp hiểu socket đang được tạo, dùng và thu hồi ra sao:

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| **Open socket count** | Tiến trình đang giữ bao nhiêu socket? |
| **Accepted connections** | Có bao nhiêu kết nối được accept trong một khoảng thời gian? |
| **Active/idle connections** | Bao nhiêu kết nối đang xử lý hoặc chờ? |
| **Connect success/failure** | Connect thất bại vì timeout, từ chối hay lỗi tài nguyên? |
| **Accept errors** | Listener có bị quá tải hoặc gặp lỗi descriptor không? |
| **Socket age** | Socket nào tồn tại lâu hơn dự kiến? |
| **Close reason** | Socket đóng do hoàn tất, timeout, peer close hay lỗi? |
| **Outstanding I/O** | Còn bao nhiêu thao tác đọc/ghi đang chờ? |
| **Send/receive queue** | Bao nhiêu byte đang chờ gửi hoặc xử lý? |
| **Descriptor usage** | Mức dùng handle so với giới hạn tiến trình là bao nhiêu? |
| **Timeout/cancellation count** | Có bao nhiêu kết nối hoặc request hết hạn/bị hủy? |
| **Connection reuse** | Pool tái sử dụng được bao nhiêu kết nối và loại bỏ bao nhiêu? |

### 19.1. Gắn định danh và lý do đóng

Nên ghi connection ID hoặc generation, peer endpoint ở mức phù hợp, thời điểm tạo, trạng thái, request liên quan và lý do đóng. Không nên chỉ log số descriptor vì số đó có thể được tái sử dụng.

### 19.2. Phân biệt socket leak với kết nối idle hợp lệ

Một socket tồn tại lâu không nhất thiết là leak. Pool kết nối hoặc kết nối lâu dài có thể là thiết kế chủ đích. Cần so sánh tuổi socket với chính sách idle timeout, trạng thái owner, số request và việc có thể tái sử dụng hay không.

### 19.3. Quan sát cả phía tiến trình và hệ điều hành

Số socket mà ứng dụng wrapper báo có thể khác số handle kernel đang giữ nếu có duplicate, inheritance hoặc lỗi cleanup. Khi nghi ngờ leak, đối chiếu thống kê runtime với công cụ hệ điều hành.

## 20. Ví dụ tổng hợp: client quản lý một kết nối

Một client kết nối tới dịch vụ, gửi yêu cầu, nhận phản hồi rồi đóng kết nối:

~~~text
socket = createSocket(STREAM)

try:
    configureTimeouts(socket)
    configureNonBlockingIfNeeded(socket)

    connectWithDeadline(socket, serverAddress)
    sendAllWithDeadline(socket, requestBytes)
    response = receiveFramedResponse(socket, deadline)

    return parseResponse(response)

finally:
    unregisterFromPollerIfRegistered(socket)
    cancelOrResolveOutstandingOperations(socket)
    closeSocketOnce(socket)
~~~

### 20.1. Các trường hợp phải cleanup

- Tạo socket thành công nhưng cấu hình thất bại.
- Connect bị từ chối hoặc timeout.
- Gửi request chỉ được một phần rồi lỗi.
- Nhận phản hồi không đúng định dạng.
- Request bị hủy.
- Worker bị lỗi giữa lúc sử dụng socket.
- Completion tới sau khi request đã kết thúc.
- Shutdown xảy ra khi kết nối còn hoạt động.

Mọi nhánh cần đưa socket về trạng thái có thể xác định và giải phóng đúng quyền sở hữu.

## 21. Ví dụ tổng hợp: server quản lý listener và connection

Server thường có một listener sống trong suốt thời gian nhận kết nối, còn mỗi accepted socket có vòng đời riêng:

~~~text
listener = createSocket(STREAM)
configureListener(listener)
bind(listener, address, port)
listen(listener, backlog)

try:
    while serverAccepting:
        clientSocket = acceptNonBlocking(listener)

        if clientSocket.wouldBlock:
            waitForListenerReadiness()
            continue

        configureAcceptedSocket(clientSocket)
        connection = createConnectionOwner(clientSocket)
        registerConnection(connection)

    stopAccepting()
    drainActiveConnections(deadline)

finally:
    unregisterListenerIfNeeded(listener)
    closeSocketOnce(listener)
    closeRemainingConnectionsByOwner()
~~~

Đây là mã giả. Trong thực tế, accept loop có thể được điều khiển bởi event loop; việc drain và close từng kết nối do owner tương ứng thực hiện. Không nên để listener và accepted socket dùng chung một biến ownership khiến một nhánh cleanup đóng nhầm tài nguyên.

## 22. Những nhầm lẫn phổ biến

**Nhầm lẫn 1 — “Socket chính là kết nối.”**  
Socket là endpoint tài nguyên; nó có thể chưa kết nối, đang lắng nghe hoặc dùng cho datagram.

**Nhầm lẫn 2 — “Listening socket cũng là socket dùng để trao đổi dữ liệu với client.”**  
Listener nhận yêu cầu kết nối; accept tạo socket riêng cho phiên kết nối.

**Nhầm lẫn 3 — “Accept thành công nghĩa là listener không còn cần thiết.”**  
Listener tiếp tục nhận các kết nối mới cho tới khi server ngừng phục vụ.

**Nhầm lẫn 4 — “Writable sau non-blocking connect nghĩa là connect thành công.”**  
Cần kiểm tra trạng thái hoàn tất hoặc lỗi theo API.

**Nhầm lẫn 5 — “Một lần send tương ứng một lần receive.”**  
Stream là luồng byte; ứng dụng phải tự xử lý framing và partial I/O.

**Nhầm lẫn 6 — “Close bảo đảm peer đã nhận và xử lý dữ liệu.”**  
Close handle local không phải ACK nghiệp vụ. Nếu cần xác nhận, giao thức phải cung cấp.

**Nhầm lẫn 7 — “Shutdown và close là cùng một thao tác.”**  
Shutdown có thể tắt một hướng giao tiếp; close đóng handle local theo quy tắc nền tảng.

**Nhầm lẫn 8 — “Timeout request thì phải đóng mọi socket.”**  
Socket có thể được tái sử dụng nếu giao thức và trạng thái cho phép; cần phân biệt vòng đời request với vòng đời kết nối.

**Nhầm lẫn 9 — “Wrapper bị GC thu hồi thì socket chắc chắn được đóng ngay.”**  
GC không bảo đảm thời điểm thu hồi; cần close tường minh hoặc cleanup xác định.

**Nhầm lẫn 10 — “Nhiều luồng cùng dùng socket luôn an toàn.”**  
Cần xem xét thứ tự byte, parser, thao tác đồng thời, ownership và close coordination.

**Nhầm lẫn 11 — “Đóng một duplicate handle luôn giải phóng socket nền.”**  
Tài nguyên có thể còn sống khi handle khác vẫn tham chiếu; ngữ nghĩa phụ thuộc hệ điều hành.

**Nhầm lẫn 12 — “Số descriptor không tăng thì không thể có socket leak.”**  
Wrapper, connection pool, buffer hoặc trạng thái I/O có thể bị giữ dù cách đo descriptor không phản ánh đầy đủ.

## 23. Tự kiểm tra kiến thức

### Tình huống A: listener và accepted socket

Server accept một client thành công. Sau khi xử lý xong client, có nên đóng listener không?

**Gợi ý:** không nếu server vẫn cần nhận kết nối mới. Đóng accepted socket của client; giữ listener cho tới khi ngừng phục vụ.

### Tình huống B: connect non-blocking

Socket báo writable sau khi connect bất đồng bộ. Có thể gửi request ngay mà không kiểm tra trạng thái connect không?

**Gợi ý:** không. Writable có thể báo quá trình connect đã đi tới kết quả thành công hoặc lỗi. Phải kiểm tra completion/error theo API.

### Tình huống C: partial write

Ứng dụng cần gửi 1.000 byte nhưng lần write đầu chỉ gửi 300 byte. Bước tiếp theo là gì?

**Gợi ý:** lưu offset 300 và tiếp tục từ byte 300 khi có thể ghi; không gửi lại 1.000 byte từ đầu.

### Tình huống D: half-close

Client gửi xong request và shutdown chiều gửi nhưng vẫn cần nhận phản hồi. Server đọc được EOF. Có nhất thiết phải đóng ngay kết nối không?

**Gợi ý:** không. Server có thể xử lý dữ liệu đã nhận và gửi phản hồi qua chiều còn lại nếu giao thức cho phép.

### Tình huống E: timeout và completion muộn

Request timeout trong khi thao tác I/O vẫn đang chờ. Có thể giải phóng buffer ngay không?

**Gợi ý:** không cho tới khi API xác nhận thao tác không còn truy cập buffer. Completion muộn cần được ghép bằng operation ID/generation và xử lý theo trạng thái request.

### Tình huống F: socket leak

Số socket mở tăng dần sau mỗi lần client gặp lỗi xác thực. Nên kiểm tra điều gì?

**Gợi ý:** đường lỗi xác thực có đóng accepted/client socket không; callback, worker hoặc pool có còn giữ tham chiếu không; unregister và close có được thực hiện đúng owner không.

### Tình huống G: nhiều writer

Hai worker cùng ghi thông điệp dài lên một stream socket. Vì sao parser phía nhận có thể gặp dữ liệu xen kẽ?

**Gợi ý:** các lần ghi không mặc nhiên tạo ranh giới thông điệp. Dùng một write queue/owner hoặc cơ chế đồng bộ để giữ framing và thứ tự.

## 24. Ghi nhớ cốt lõi

**Socket là tài nguyên hệ thống có handle, trạng thái, ownership và vòng đời riêng.** Quản lý đúng socket đòi hỏi phối hợp trạng thái giao thức với trạng thái của ứng dụng và runtime.

- Tạo socket chỉ tạo endpoint tài nguyên; bind, listen, accept hoặc connect thực hiện các bước tiếp theo tùy vai trò.
- Listening socket và accepted socket là hai tài nguyên khác nhau.
- Readiness chỉ cho phép thử I/O; read/write có thể partial và cần xử lý EOF, would-block hoặc lỗi.
- Completion và cancellation cần operation context, buffer lifetime và trạng thái cuối rõ ràng.
- Shutdown có thể đóng một hướng giao tiếp; close đóng handle local theo hợp đồng nền tảng.
- Ownership phải xác định ai đọc, ghi, shutdown và close; duplicate handle cần được quản lý riêng.
- Socket leak và cạn descriptor thường bắt nguồn từ nhánh lỗi, timeout, callback hoặc worker không cleanup.
- Graceful shutdown cần ngừng nhận việc mới, drain request đang chạy và đóng socket theo đúng thứ tự.
- GC không thay thế close tường minh cho tài nguyên hệ thống.

Khi socket được xem như tài nguyên có vòng đời xác định, chương trình có thể tránh rò rỉ handle, xử lý lỗi mạng có kiểm soát và shutdown an toàn. Đây là nguyên tắc của **runtime chương trình và phần mềm nói chung**, độc lập với ngôn ngữ lập trình.
