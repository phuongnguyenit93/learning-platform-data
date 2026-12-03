# Dịch vụ hệ điều hành được runtime sử dụng và bao bọc

Một chương trình đang chạy cần nhiều khả năng mà bản thân các chỉ dẫn của nó không thể tự cung cấp: tạo luồng thực thi, cấp phát bộ nhớ, mở tệp, gửi dữ liệu qua mạng, xem giờ hoặc kiểm tra quyền truy cập. Trên hệ thống có hệ điều hành, các khả năng đó thường được cung cấp qua **dịch vụ hệ điều hành (operating system services)**. Các thành phần của **runtime** có thể sử dụng, tổ chức và bao bọc những dịch vụ này để chương trình làm việc thuận tiện, an toàn và nhất quán hơn.

Bài học thuộc phần **Các lớp môi trường** của **RUNTIME_FUNDAMENTALS**. Ở đây, *runtime* được hiểu theo nghĩa chung là những cơ chế, thành phần và điều kiện hỗ trợ chương trình hoặc phần mềm **trong khi thực thi**; không mặc định đó là runtime của một ngôn ngữ lập trình cụ thể.

## 1. Dịch vụ hệ điều hành nằm ở đâu trong môi trường thực thi?

**Dịch vụ hệ điều hành** là các khả năng do hệ điều hành tổ chức, quản lý hoặc cung cấp để chương trình sử dụng tài nguyên máy tính. Chúng bao gồm những cơ chế ở nhân hệ điều hành (*kernel*) và, tùy nền tảng, cả thư viện hệ thống hoặc dịch vụ chạy trong không gian người dùng (*user space*).

Chương trình thông thường không tự ý truy cập mọi tài nguyên phần cứng. Thay vào đó, nó sử dụng giao diện do hệ thống cho phép; hệ điều hành thực hiện kiểm soát truy cập, quản lý tài nguyên, lập lịch và phối hợp phần cứng hoặc các thành phần liên quan.

Trong một thiết kế phổ biến, có thể hình dung đường đi sau:

```mermaid
flowchart TD
    A["Chương trình / phần mềm đang thực thi"]
    R["Thành phần hỗ trợ runtime<br/>Thư viện, bộ quản lý tài nguyên,<br/>cơ chế I/O, bộ lập lịch tác vụ..."]
    U["Giao diện hệ thống<br/>API hệ điều hành, thư viện hệ thống,<br/>lời gọi hệ thống"]
    K["Dịch vụ hệ điều hành<br/>Tiến trình, bộ nhớ, tệp, mạng,<br/>đồng bộ, thời gian, bảo mật"]
    H["Phần cứng và tài nguyên bên ngoài"]
    A -->|"Yêu cầu thao tác"| R
    R -->|"Chuyển đổi và ủy quyền"| U
    A -.->|"Có thể gọi trực tiếp"| U
    U --> K
    K <--> H
    K -->|"Kết quả hoặc lỗi"| U
    U --> R
    R --> A
```

Sơ đồ là **mô hình khái niệm**, không phải cấu trúc bắt buộc của mọi hệ thống. Một số điểm cần hiểu đúng:

- **Kernel** quản lý các tài nguyên và cơ chế cần bảo vệ; chương trình ở user space thường tương tác với kernel thông qua **system call** hoặc API cấp cao được thư viện hệ thống triển khai.
- Không phải mọi API được gọi là “API hệ điều hành” đều đi vào kernel cho từng thao tác. Một số công việc, chẳng hạn định dạng dữ liệu, bộ nhớ đệm hoặc phân giải tên miền, có thể được thực hiện một phần ở user space hoặc nhờ dịch vụ khác.
- **Runtime không nhất thiết là một tầng độc lập, một tiến trình riêng hoặc một sản phẩm riêng.** Nó có thể là thư viện liên kết với chương trình, một chương trình chủ, một hệ thống thực thi được nhúng hoặc tập hợp các cơ chế trong chính ứng dụng.
- Chương trình cũng có thể gọi API của hệ điều hành **trực tiếp**, bỏ qua một lớp bao bọc riêng. Khi đó, các điều kiện của môi trường thực thi vẫn tồn tại.
- Hệ điều hành không thay thế logic nghiệp vụ. Nó quản lý khả năng và tài nguyên để chương trình có thể thực hiện logic đó.

## 2. “Sử dụng” khác với “bao bọc” như thế nào?

Khi một thành phần runtime **sử dụng** dịch vụ hệ điều hành, nó gọi tới khả năng do hệ điều hành cung cấp để thực hiện công việc: tạo luồng, mở tệp, đợi dữ liệu mạng hoặc đo thời gian.

Khi runtime **bao bọc** dịch vụ, nó bổ sung một giao diện hoặc chính sách ở phía chương trình. Lớp bao bọc có thể:

1. **Đơn giản hóa giao diện:** gom nhiều thao tác cấp thấp thành một thao tác cấp cao như “đọc toàn bộ tệp”.
2. **Chuẩn hóa cách dùng:** cung cấp một kiểu tài nguyên, cấu trúc lỗi hoặc mô hình xử lý dùng được trên nhiều nền tảng.
3. **Quản lý vòng đời tài nguyên:** cấp phát, tái sử dụng, theo dõi và giải phóng bộ nhớ, luồng, kết nối hoặc handle.
4. **Điều phối thực thi:** xếp hàng tác vụ, đợi I/O, đánh thức công việc đang chờ hoặc giới hạn số công việc chạy đồng thời.
5. **Áp dụng chính sách:** kiểm soát thời gian chờ, thử lại khi thích hợp, bộ nhớ đệm, giới hạn tài nguyên hoặc cách báo lỗi cho chương trình.

Ví dụ: thao tác “đọc nội dung một tệp” ở cấp ứng dụng có thể khiến lớp hỗ trợ runtime kiểm tra đầu vào, mở tệp qua API hệ điều hành, đọc dữ liệu thành từng phần, xử lý lỗi, đóng handle rồi trả kết quả. Hệ điều hành cung cấp quyền truy cập và cơ chế I/O; runtime cung cấp cách tổ chức thao tác.

**Bao bọc không đồng nghĩa sở hữu hay thay thế dịch vụ bên dưới.** Một lớp runtime có thể đặt tên và định dạng lỗi thống nhất, nhưng không tự tạo ra quyền mở tệp khi hệ điều hành đã từ chối quyền đó. Runtime cũng không thể bảo đảm mạng luôn kết nối hoặc tài nguyên luôn sẵn có.

## 3. Những nhóm dịch vụ hệ điều hành thường được sử dụng

| Nhóm dịch vụ | Hệ điều hành thường cung cấp hoặc phối hợp | Runtime có thể bao bọc để làm gì? | Rủi ro/lỗi điển hình |
| --- | --- | --- | --- |
| **Tiến trình và luồng** | Tạo/kết thúc tiến trình, quản lý luồng, lập lịch, chờ sự kiện | Khởi động công việc, quản lý nhóm luồng, đợi hoặc thu thập kết quả | Không tạo được luồng, tiến trình thoát, tác vụ bị kẹt |
| **Bộ nhớ** | Không gian địa chỉ, ánh xạ trang, bảo vệ vùng nhớ, cơ chế cấp phát vùng nhớ | Cấp phát đối tượng/vùng đệm, quản lý heap, tái sử dụng vùng nhớ | Hết bộ nhớ, vượt giới hạn, truy cập vùng nhớ không hợp lệ |
| **Tệp và lưu trữ** | Mở/đọc/ghi/đóng tệp, quyền truy cập, metadata, hệ thống tệp | API đọc/ghi cấp cao, buffering, giải phóng handle | Không tìm thấy đường dẫn, thiếu quyền, đầy đĩa |
| **Mạng** | Socket, truyền nhận dữ liệu, xử lý giao thức mạng ở các lớp thích hợp | Kết nối, đọc/ghi luồng dữ liệu, quản lý connection pool, timeout | Cổng bận, kết nối bị từ chối, mất mạng, timeout |
| **Đồng bộ và liên lạc** | Khóa, primitive chờ/đánh thức, cơ chế IPC tùy hệ điều hành | Mutex, hàng đợi tác vụ, giao tiếp giữa tiến trình, điều phối đồng thời | Deadlock, tranh chấp, nghẽn hàng đợi |
| **Thời gian và bộ định thời** | Đồng hồ hệ thống, đồng hồ đo khoảng thời gian, cơ chế chờ/hẹn giờ | Đo duration, lập lịch timeout, chạy công việc định kỳ | Sai lệch đồng hồ, timeout cấu hình sai |
| **Thiết bị và I/O** | Driver, giao diện thiết bị, thông báo hoàn tất I/O | Luồng dữ liệu, xử lý thiết bị qua giao diện chung, buffer | Thiết bị không có sẵn, I/O bị lỗi |
| **Danh tính và bảo mật** | Người dùng, quyền, ranh giới bảo vệ, cơ chế cô lập | Kiểm tra trước, chuyển lỗi, quản lý thông tin định danh, áp dụng giới hạn riêng | Bị từ chối quyền, không truy cập được tài nguyên |
| **Thông tin và sự kiện hệ thống** | Tham số tiến trình, tín hiệu/thông báo, thông tin trạng thái | Truy cập cấu hình runtime, ghi log, xử lý yêu cầu dừng | Cấu hình thiếu, xử lý tín hiệu không phù hợp |

Không phải nền tảng nào cũng cung cấp tất cả các nhóm trên với cùng tên API hoặc cùng mức bảo đảm. Chẳng hạn, một ứng dụng chạy trong sandbox có thể chỉ được dùng một tập con các chức năng vốn tồn tại trên hệ điều hành chủ.

## 4. Ba nhóm tương tác cần hiểu sâu

### 4.1. Tiến trình, luồng và lập lịch

Ở hệ điều hành đa nhiệm thông dụng, hệ điều hành chịu trách nhiệm quản lý tiến trình, luồng và việc phân phối thời gian CPU. Khi phần mềm cần thực hiện nhiều công việc, runtime có thể tổ chức các tác vụ rồi ánh xạ chúng lên những luồng do hệ điều hành quản lý.

Phải phân biệt ba khái niệm:

- **Tiến trình:** ranh giới quản lý tài nguyên và không gian địa chỉ của một lần chạy trên hệ điều hành có tiến trình.
- **Luồng hệ điều hành:** đơn vị được hệ điều hành lập lịch thực thi; nhiều luồng có thể cùng thuộc một tiến trình.
- **Tác vụ do runtime tổ chức:** đơn vị công việc cấp cao như job, coroutine hoặc callback; không nhất thiết ứng với một luồng hay một tiến trình riêng.

Ví dụ, một runtime có thể dùng vài luồng hệ điều hành để xử lý hàng nghìn tác vụ đang đợi I/O. Ngược lại, một chương trình có thể chỉ dùng một luồng nhưng vẫn xử lý nhiều kết nối bằng cơ chế nhận thông báo sẵn sàng I/O. **Số tác vụ không trực tiếp bằng số luồng, và số luồng không trực tiếp bằng số tiến trình.**

Khi một tác vụ phải đợi đĩa hoặc mạng, runtime có thể chọn cách **chờ chặn (blocking)** hoặc sử dụng khả năng **I/O không chặn, bất đồng bộ hoặc thông báo sự kiện** mà nền tảng hỗ trợ. “Bất đồng bộ” mô tả cách điều phối công việc; nó không tự chứng minh có thêm luồng CPU hay mọi thao tác đều diễn ra song song.

### 4.2. Bộ nhớ: tài nguyên do hệ điều hành cung cấp, chính sách do runtime tổ chức

Hệ điều hành hiện đại thường cung cấp không gian địa chỉ ảo và cơ chế bảo vệ, ánh xạ bộ nhớ cho tiến trình. Runtime hoặc thư viện cấp phát có thể nhận các vùng bộ nhớ từ hệ điều hành, sau đó chia nhỏ và phân phối cho những cấu trúc dữ liệu của chương trình.

Luồng khái niệm:

```text
Chương trình cần một vùng đệm
    -> bộ cấp phát/bộ quản lý bộ nhớ của runtime hoặc thư viện
    -> yêu cầu hoặc tái sử dụng vùng nhớ đã có
    -> khi cần, tương tác với cơ chế bộ nhớ của hệ điều hành
    -> trả về vùng nhớ dùng được cho chương trình
```

Điều này giải thích tại sao hai lần gọi “cấp phát bộ nhớ” của ứng dụng **không nhất thiết tạo hai lời gọi hệ thống**. Lớp quản lý bộ nhớ có thể tái sử dụng vùng nhớ sẵn có. Ngược lại, một tiến trình có thể gặp lỗi hoặc bị giới hạn bộ nhớ dù máy chủ nhìn chung còn RAM, do giới hạn tiến trình, container, vùng địa chỉ hoặc chính sách cấp phát.

**Heap của ứng dụng**, **bộ nhớ ảo của tiến trình**, **RAM vật lý** và **dung lượng lưu trữ** là các phạm trù khác nhau. Khi chẩn đoán, phải nêu rõ đang đo đại lượng nào. Cách thu hồi bộ nhớ cũng tùy runtime và thư viện: có thể bằng giải phóng tường minh, quản lý vòng đời, hoặc cơ chế thu gom tự động; không phải mọi chương trình đều có garbage collector.

### 4.3. Tệp, thiết bị và mạng: tài nguyên được mở, dùng và giải phóng

Các thao tác I/O thường có một **định danh tài nguyên đang mở**, như file descriptor hoặc handle, để hệ thống biết lần chạy đang sử dụng tài nguyên nào. Runtime có thể đặt một đối tượng hoặc giao diện dễ dùng lên trên định danh đó.

Ví dụ với thao tác đọc tệp:

| Bước | Điều chương trình mong muốn | Vai trò có thể có của runtime | Vai trò của hệ điều hành |
| --- | --- | --- | --- |
| 1. Mở | Truy cập tệp theo đường dẫn | Chuẩn hóa tham số, chuyển lựa chọn chế độ mở | Xác định đường dẫn theo ngữ cảnh, kiểm tra quyền, cấp handle nếu thành công |
| 2. Đọc | Nhận một lượng dữ liệu | Quản lý buffer, chuyển dữ liệu thành cấu trúc phù hợp | Thực hiện yêu cầu đọc dựa trên hệ thống tệp, cache và thiết bị |
| 3. Xử lý lỗi | Biết vì sao thao tác thất bại | Chuyển mã lỗi thành thông điệp/đối tượng lỗi hữu ích | Trả trạng thái như không có tệp, bị từ chối, lỗi I/O |
| 4. Đóng | Không còn giữ tài nguyên | Đảm bảo gọi hàm đóng hoặc cơ chế giải phóng tương ứng | Giải phóng tham chiếu/handle và cập nhật trạng thái liên quan |

Với mạng, ý tưởng tương tự: phần mềm yêu cầu mở socket, kết nối, lắng nghe hoặc truyền nhận dữ liệu. Runtime có thể quản lý timeout và các kết nối đã tạo, nhưng **kết nối thực tế** vẫn phụ thuộc vào mạng, chính sách hệ thống và máy đối tác.

Cần tránh ba nhầm lẫn phổ biến:

- **Ghi tệp thành công không mặc nhiên có nghĩa dữ liệu đã bền vững trên thiết bị lưu trữ.** Dữ liệu có thể còn trong buffer/cache; bảo đảm độ bền phụ thuộc giao thức ghi, cơ chế đồng bộ và hệ thống lưu trữ.
- **Gửi dữ liệu thành công không có nghĩa hệ thống phía nhận đã xử lý nghiệp vụ thành công.** Mức bảo đảm của thao tác socket và phản hồi từ ứng dụng phía bên kia là hai chuyện khác nhau.
- **Đóng tài nguyên do runtime quản lý không đồng nghĩa toàn bộ hoạt động bên ngoài đã hoàn tất.** Chẳng hạn, công việc phía máy chủ khác có thể vẫn tiếp tục sau khi tiến trình của ta ngắt kết nối.

## 5. Thời gian, đồng bộ, sự kiện và quyền truy cập

### 5.1. Đồng hồ và timeout

Môi trường thực thi thường cần hai kiểu thông tin thời gian:

- **Wall clock (đồng hồ lịch):** cho biết ngày giờ thực tế; có thể được điều chỉnh do đồng bộ thời gian hoặc cấu hình máy.
- **Monotonic clock (đồng hồ tăng đều theo nghĩa không lùi):** thích hợp để đo khoảng thời gian trôi qua và tính hạn timeout; chi tiết hành vi khi hệ thống ngủ/tạm dừng khác nhau giữa nền tảng.

Runtime có thể cung cấp API “lấy thời điểm hiện tại”, “đợi trong 500 ms” hoặc “hủy nếu quá hạn”, nhưng độ chính xác của việc đánh thức còn phụ thuộc độ phân giải đồng hồ, cơ chế lập lịch và tải hệ thống. Timeout thể hiện **giới hạn thời gian mong muốn**, không phải lời hứa rằng hệ điều hành sẽ dừng mọi công việc đúng từng mili giây.

### 5.2. Đồng bộ và liên lạc giữa các đơn vị thực thi

Khi nhiều luồng cùng truy cập trạng thái dùng chung, runtime có thể cung cấp khóa, hàng đợi hoặc cơ chế phối hợp, đôi khi dựa trên primitive đồng bộ của hệ điều hành. Khi các tiến trình cần trao đổi dữ liệu, chúng có thể sử dụng các cơ chế **IPC (inter-process communication)** như pipe, socket, shared memory hoặc message queue tùy hệ thống.

Một mutex có thể giúp tránh hai luồng cùng cập nhật dữ liệu trái quy tắc, nhưng **không ngăn deadlock nếu khóa sai thứ tự**. Tương tự, hàng đợi tác vụ có thể điều phối xử lý thuận tiện nhưng không tự đảm bảo mọi công việc hoàn thành; giới hạn tài nguyên, lỗi tiến trình hoặc quá tải vẫn có thể khiến công việc thất bại.

### 5.3. Quyền và ranh giới bảo vệ

Hệ điều hành quyết định một tiến trình hoặc ngữ cảnh bảo mật có được truy cập tệp, cổng mạng hay tài nguyên cụ thể hay không. Runtime có thể kiểm tra điều kiện sớm, biểu diễn lỗi rõ hơn hoặc bổ sung sandbox riêng, nhưng **không có quyền vượt qua kiểm soát của hệ điều hành** chỉ vì cung cấp API cấp cao.

Ví dụ, cùng một chương trình đọc đường dẫn `/data/orders` có thể thành công khi chạy dưới tài khoản được cấp quyền và thất bại khi chạy dưới tài khoản khác. Đây là khác biệt **môi trường thực thi/quyền truy cập**, chưa đủ căn cứ để kết luận thuật toán đọc dữ liệu bị sai.

## 6. Ví dụ xuyên suốt: một dịch vụ nhận yêu cầu và ghi đơn hàng

Giả sử phần mềm có một chương trình máy chủ `order-service`. Khi chạy, chương trình nhận yêu cầu từ mạng, kiểm tra thông tin và lưu dữ liệu. Ta xem dịch vụ hệ điều hành xuất hiện ở những đâu.

```mermaid
sequenceDiagram
    participant A as Chương trình order-service
    participant R as Cơ chế hỗ trợ runtime
    participant O as API / dịch vụ hệ điều hành
    participant X as Tài nguyên bên ngoài
    A->>R: Khởi tạo máy chủ trên một cổng
    R->>O: Tạo socket, bind, listen
    O-->>R: Handle hoặc lỗi
    R-->>A: Máy chủ sẵn sàng / lỗi khởi động
    X->>O: Yêu cầu qua mạng
    O-->>R: Dữ liệu / sự kiện socket
    R-->>A: Yêu cầu cần xử lý
    A->>R: Ghi đơn hàng
    R->>O: Mở/ghi tài nguyên lưu trữ
    O-->>R: Kết quả hoặc lỗi I/O
    R-->>A: Kết quả thao tác
    A->>R: Tạo phản hồi
    R->>O: Gửi dữ liệu
    O-->>X: Phản hồi qua mạng
```

Trong ví dụ này:

1. **Chương trình** quyết định khi nào nhận yêu cầu, kiểm tra dữ liệu nào và ghi thông tin gì.
2. **Runtime hoặc thư viện hỗ trợ** tổ chức socket, buffer, hàng đợi sự kiện, quản lý timeout và chuyển kết quả thành giao diện mà chương trình sử dụng.
3. **Hệ điều hành** kiểm soát socket, thời gian CPU, bộ nhớ, truy cập lưu trữ và các tài nguyên liên quan.
4. **Môi trường thực thi** quyết định cổng có khả dụng không, tiến trình có quyền ghi không, có đủ tài nguyên không và bên ngoài có kết nối được không.

Giả sử có hai lần chạy trên cùng máy. Lần A mở được cổng `8101`, lần B được cấu hình cũng mở cổng `8101` trong cùng không gian địa chỉ mạng và cùng điều kiện bind thông thường. Lần B có thể nhận lỗi **địa chỉ/cổng đã được sử dụng**. Hệ điều hành trả lỗi từ thao tác liên quan đến socket; runtime chuyển lỗi đó lên chương trình. Việc runtime cung cấp API `startServer(...)` tiện lợi không làm mất quy tắc sở hữu cổng của hệ điều hành. Một số tùy chọn socket và hệ điều hành cho phép mô hình chia sẻ cổng có kiểm soát, nên không nên coi “trùng cổng luôn thất bại” là quy tắc tuyệt đối.

Giả sử tiếp theo cổng đã mở thành công nhưng khi lưu đơn hàng thì chương trình gặp lỗi thiếu quyền ghi thư mục. Tiến trình vẫn có thể tồn tại và vẫn nhận kết nối, nhưng chức năng nghiệp vụ thất bại. Lỗi lúc này thuộc **dịch vụ lưu trữ/quyền của môi trường thực thi**, khác với lỗi bind cổng và khác với lỗi dữ liệu đơn hàng.

## 7. Lớp bao bọc mang lại tính di động đến mức nào?

Một lợi ích của runtime và các thư viện hỗ trợ là giảm số chỗ chương trình phải hiểu API đặc thù của từng hệ điều hành. Ví dụ, một giao diện `openFile(path)` có thể được triển khai bằng các cơ chế khác nhau trên các nền tảng nhưng vẫn trả kết quả có hình thức tương đối giống nhau.

Tuy nhiên, **giao diện giống nhau không đảm bảo hành vi hoàn toàn giống nhau**. Các hệ điều hành và môi trường có thể khác ở:

- Quy tắc đường dẫn, phân biệt chữ hoa/chữ thường, ký tự được phép và xử lý liên kết tệp.
- Kiểu và phạm vi quyền truy cập, cơ chế người dùng/nhóm, chính sách bảo vệ.
- Giới hạn số lượng handle, tiến trình, luồng, cổng và bộ nhớ.
- Tính năng I/O bất đồng bộ, thông báo sự kiện, độ phân giải đồng hồ và cách lập lịch.
- Tính chất hệ thống tệp và lưu trữ: tính nguyên tử của từng thao tác, cache và mức bảo đảm bền vững.
- Cơ chế tín hiệu, dừng tiến trình, giao tiếp tiến trình và phương thức cấu hình.

Do đó, runtime có thể **che giấu một phần sự khác biệt về giao diện**, trong khi chương trình vẫn cần kiểm tra những bảo đảm mà hệ thống thực tế cung cấp. Một lớp bao bọc tốt cũng cần giữ lại đủ thông tin lỗi để không làm mất nguyên nhân ở tầng dưới.

### Container, máy ảo và sandbox

- **Container** trên nhiều nền tảng chia sẻ kernel của máy chủ, đồng thời sử dụng cơ chế cô lập hoặc giới hạn tài nguyên. Các thao tác của chương trình vẫn chịu sự quản lý của kernel và chính sách của container; container không mặc nhiên có kernel riêng.
- **Máy ảo hệ thống** có thể chạy một hệ điều hành khách riêng. Chương trình trong máy ảo sử dụng dịch vụ hệ điều hành khách, rồi các yêu cầu đến phần cứng được hỗ trợ bởi lớp ảo hóa và hệ thống chủ theo kiến trúc cụ thể.
- **Sandbox hoặc chương trình chủ** có thể chỉ cho phép tập con API. Chương trình bên trong sử dụng những khả năng đã được chương trình chủ cho phép; không thể suy ra rằng nó truy cập trực tiếp được mọi dịch vụ OS.

Các lớp này bổ sung điều kiện runtime và ranh giới truy cập. Chúng không làm thay đổi nguyên tắc cơ bản: một thao tác cần có thành phần đủ quyền để phục vụ yêu cầu.

## 8. Khi không có hệ điều hành đa nhiệm phổ thông

Không phải mọi chương trình đều chạy trên một hệ điều hành với khái niệm tiến trình, thư viện hệ thống và lời gọi kernel như máy tính thông thường.

Trên hệ thống **bare metal**, chương trình có thể quản lý trực tiếp bộ nhớ, ngắt, bộ định thời và thiết bị thông qua cơ chế phần cứng hoặc thư viện hỗ trợ. Trên hệ điều hành thời gian thực (**RTOS**), các dịch vụ lập lịch, đồng bộ và I/O có thể được cung cấp qua API và mô hình tác vụ khác với OS máy chủ.

Vì vậy, các mục “kernel”, “tiến trình” và “system call” trong bài mô tả mô hình thường gặp, **không phải điều kiện bắt buộc để có runtime**. Câu hỏi tổng quát vẫn là: *Ai cung cấp khả năng thực thi, quản lý tài nguyên và kiểm soát việc truy cập?* Có thể là hệ điều hành phổ thông, RTOS, firmware, chương trình chủ hoặc phối hợp nhiều thành phần.

## 9. Chẩn đoán sự cố theo lớp dịch vụ

Khi một thao tác gặp lỗi, hãy lần theo chuỗi **yêu cầu của chương trình → lớp bao bọc → API/dịch vụ hệ điều hành → tài nguyên thực tế** để xác định lỗi nằm ở đâu.

| Triệu chứng | Nhóm cần kiểm tra trước | Câu hỏi chẩn đoán |
| --- | --- | --- |
| Không mở được tệp | Tệp, đường dẫn, quyền, namespace | Tệp có tồn tại trong môi trường tiến trình nhìn thấy không? Danh tính thực thi có đủ quyền không? |
| Không mở được cổng | Socket, namespace mạng, cấu hình | Cổng có bị sử dụng hoặc bị chính sách hạn chế không? Chương trình đang bind địa chỉ nào? |
| Tác vụ phản hồi chậm hoặc treo | Lập lịch, khóa, I/O, phụ thuộc | Có chờ khóa, chờ mạng, chờ đĩa hoặc thiếu tài nguyên CPU không? |
| Chương trình lỗi khi cấp phát | Bộ nhớ, giới hạn tài nguyên | Giới hạn của tiến trình/container là bao nhiêu? Bộ nhớ được dùng ở lớp nào? |
| Tài nguyên tăng dần không giảm | Vòng đời handle, socket, vùng nhớ, buffer | Có tệp/kết nối không đóng? Có hàng đợi giữ đối tượng không còn cần thiết? |
| Timeout bất thường | Bộ định thời, lịch CPU, tải hệ thống, mạng | Đang dùng đồng hồ nào? Timeout tính cho chờ đợi nào? Tác vụ có bị dồn hàng không? |
| Có tiến trình nhưng chức năng lỗi | Logic chương trình và dịch vụ phụ thuộc | Tiến trình có thực sự phục vụ yêu cầu không? Có lỗi I/O, quyền hoặc dịch vụ bên ngoài không? |

Một quy trình thực tế:

1. **Xác định thao tác cụ thể** bị lỗi: mở tệp, kết nối mạng, tạo luồng, cấp phát bộ nhớ hay xử lý nghiệp vụ.
2. **Ghi nhận ngữ cảnh thực thi:** phiên bản chương trình, nền tảng, tài khoản chạy, cấu hình, giới hạn tài nguyên và thời điểm lỗi.
3. **Tìm lỗi gốc từ API/tài nguyên:** giữ lại mã lỗi hoặc nguyên nhân gốc nếu có; thông điệp “khởi động thất bại” có thể chỉ là thông báo bao bọc.
4. **Kiểm tra lớp tương ứng:** mã nghiệp vụ, cơ chế runtime, quyền và giới hạn OS, hoặc trạng thái tài nguyên/dịch vụ bên ngoài.
5. **Xác minh sau khi khắc phục:** kiểm tra chức năng cụ thể và theo dõi vòng đời tài nguyên, không chỉ xác nhận tiến trình đã xuất hiện.

Nhật ký ứng dụng phản ánh điều chương trình và runtime quan sát; công cụ quan sát hệ điều hành có thể cho biết tiến trình, luồng, handle, socket và sử dụng tài nguyên. **Hai góc nhìn bổ sung cho nhau**: một lỗi được runtime báo lại có thể bắt nguồn từ chính sách OS hoặc tài nguyên bên ngoài, trong khi OS chỉ cho biết thao tác I/O thất bại mà không hiểu quy tắc nghiệp vụ.

## 10. Tự kiểm tra

**Câu 1.** Runtime cung cấp hàm đọc tệp thống nhất trên nhiều hệ điều hành. Điều đó có bảo đảm ứng dụng luôn đọc được mọi đường dẫn không?

**Trả lời:** Không. Runtime có thể thống nhất giao diện, nhưng sự tồn tại của tệp, quy tắc đường dẫn, quyền truy cập và trạng thái thiết bị vẫn phụ thuộc môi trường thực thi.

**Câu 2.** Một runtime quản lý 10.000 tác vụ chờ kết nối mạng. Có thể kết luận nó tạo 10.000 luồng hệ điều hành không?

**Trả lời:** Không. Nhiều tác vụ có thể được tổ chức trên số luồng nhỏ hơn, dùng cơ chế I/O chờ sự kiện hoặc các cách lập lịch khác. Cần biết mô hình thực thi của hệ thống.

**Câu 3.** Chương trình ghi dữ liệu thành công qua API cấp cao. Có thể khẳng định dữ liệu đã được lưu bền vững và hệ thống nhận đã xử lý xong không?

**Trả lời:** Không. Kết quả ghi cục bộ, độ bền của lưu trữ và kết quả xử lý ở bên nhận là các mức bảo đảm khác nhau.

**Câu 4.** Ứng dụng trong container có thể mặc nhiên bỏ qua giới hạn hoặc quyền của kernel máy chủ không?

**Trả lời:** Không. Với kiểu container chia sẻ kernel, tiến trình vẫn chịu kiểm soát của kernel và các chính sách cô lập/giới hạn liên quan.

**Câu 5.** Trên một thiết bị bare metal không có kernel đa nhiệm, khái niệm runtime có còn ý nghĩa không?

**Trả lời:** Có. Runtime vẫn là các điều kiện và cơ chế khi chương trình thực thi; nguồn cung cấp khả năng có thể là firmware, thư viện, phần cứng hoặc chương trình chủ thay vì dịch vụ OS phổ thông.

**Ghi nhớ:** Runtime của chương trình/phần mềm thường **sử dụng** dịch vụ hệ điều hành để truy cập tài nguyên và có thể **bao bọc** các dịch vụ đó thành giao diện, cơ chế điều phối hoặc chính sách cấp cao. Lớp bao bọc giúp lập trình và vận hành thuận tiện hơn, nhưng các quyền, giới hạn, lỗi và bảo đảm của hệ thống bên dưới vẫn cần được hiểu rõ.
