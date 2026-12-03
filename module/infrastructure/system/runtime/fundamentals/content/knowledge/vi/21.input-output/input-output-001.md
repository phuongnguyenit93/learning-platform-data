# Lời gọi hệ thống và ranh giới giữa ứng dụng với nhân

Một ứng dụng thường cần đọc tệp, ghi dữ liệu, tạo tiến trình, giao tiếp qua mạng, lấy thời gian hoặc yêu cầu hệ điều hành quản lý tài nguyên. Những thao tác này cần quyền truy cập và trạng thái mà ứng dụng thông thường không được tự ý điều khiển. Hệ điều hành cung cấp một giao diện để chương trình yêu cầu các dịch vụ đó: **system call (lời gọi hệ thống)**.

System call là một ranh giới quan trọng giữa **user space** (không gian người dùng) và **kernel space** (không gian nhân). Ứng dụng gửi yêu cầu qua một giao diện có quy ước; CPU chuyển sang chế độ đặc quyền; kernel kiểm tra tham số và quyền; sau đó thực hiện hoặc từ chối yêu cầu rồi trả kết quả về ứng dụng.

Bài học thuộc chương **Nhập xuất** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ mô tả kiến trúc hệ điều hành đa dụng; tên API, quy ước truyền tham số, mã lỗi, cơ chế chuyển chế độ và đường xử lý I/O cụ thể phụ thuộc hệ điều hành, CPU và thiết bị.

## 1. Vì sao ứng dụng cần lời gọi hệ thống?

Một tiến trình ứng dụng thường chạy với mức đặc quyền hạn chế. Nó có thể tính toán trên dữ liệu mà nó sở hữu, nhưng không được tự ý:

- Đọc hoặc ghi tùy tiện vào thiết bị lưu trữ.
- Điều khiển trực tiếp bộ điều khiển mạng hoặc thiết bị ngoại vi.
- Thay đổi bảng trang và cấu hình quản lý bộ nhớ toàn hệ thống.
- Tạo hoặc hủy tiến trình khác mà không qua chính sách hệ điều hành.
- Truy cập dữ liệu riêng của tiến trình khác.
- Thay đổi cấu hình scheduler hoặc trạng thái kernel.

Những thao tác này cần sự kiểm soát tập trung để bảo vệ hệ thống và phân chia tài nguyên. Kernel cung cấp dịch vụ thông qua các system call, chẳng hạn yêu cầu mở tệp, đọc/ghi dữ liệu, tạo tiến trình hoặc chờ một sự kiện.

Ví dụ ở mức khái niệm:

~~~text
Ứng dụng cần đọc dữ liệu từ một tệp
    -> yêu cầu hệ điều hành đọc
    -> kernel kiểm tra handle, quyền và buffer
    -> hệ thống thực hiện hoặc lên lịch I/O
    -> kết quả được trả về ứng dụng
~~~

Ứng dụng không cần biết bộ điều khiển lưu trữ hoạt động ra sao hoặc dữ liệu hiện nằm trong cache nào. Nó sử dụng hợp đồng của hệ điều hành; kernel và các thành phần bên dưới xử lý chi tiết.

## 2. User space và kernel space

Nhiều hệ điều hành hiện đại tách biệt mã ứng dụng và mã kernel bằng các mức đặc quyền của CPU cùng cơ chế bảo vệ bộ nhớ.

| Khái niệm | Ý nghĩa |
| --- | --- |
| **User space** | Không gian thực thi của ứng dụng và thư viện thông thường, với quyền hạn bị giới hạn. |
| **Kernel space** | Không gian thực thi của nhân hệ điều hành và các thành phần được chạy với đặc quyền cao. |
| **User mode** | Chế độ CPU dành cho mã không có quyền đặc quyền cao. |
| **Kernel mode / privileged mode** | Chế độ CPU cho phép thực hiện các thao tác đặc quyền theo kiến trúc. |
| **System call interface** | Giao diện mà ứng dụng dùng để yêu cầu dịch vụ từ kernel. |

User space và kernel space là cách phân chia quyền và không gian địa chỉ ở mức kiến trúc hệ thống. Cách ánh xạ cụ thể có thể khác giữa các CPU và hệ điều hành. Một số hệ thống nhúng hoặc firmware không có ranh giới user/kernel giống máy tính đa dụng.

### 2.1. Vì sao cần cách ly?

Nếu mọi ứng dụng đều có quyền kernel, một lỗi trong ứng dụng có thể ghi đè dữ liệu hệ thống, điều khiển thiết bị sai hoặc phá hỏng tiến trình khác. Cách ly giúp:

- Giới hạn thiệt hại khi ứng dụng gặp lỗi.
- Kiểm tra quyền trước khi truy cập tài nguyên.
- Giữ dữ liệu và trạng thái của các tiến trình tách biệt.
- Quản lý thiết bị và tài nguyên thông qua một điểm kiểm soát.
- Áp dụng chính sách bảo mật nhất quán.

Ranh giới này không làm ứng dụng hoàn toàn an toàn, nhưng giảm quyền mặc định và tạo nơi để hệ điều hành xác thực yêu cầu.

## 3. System call là gì?

**System call** là yêu cầu có cấu trúc từ chương trình tới kernel để thực hiện một dịch vụ do hệ điều hành cung cấp. Một lời gọi thường gồm:

- Mã định danh thao tác hoặc số system call.
- Các tham số cần thiết.
- Cách chỉ ra vùng dữ liệu đầu vào/đầu ra.
- Quy ước trả kết quả hoặc mã lỗi.

Ví dụ các nhóm dịch vụ:

| Nhóm | Yêu cầu thường gặp |
| --- | --- |
| **File I/O** | Mở, đọc, ghi, đóng hoặc thay đổi thuộc tính tệp. |
| **Process management** | Tạo tiến trình, kết thúc, chờ tiến trình khác. |
| **Memory management** | Ánh xạ hoặc bỏ ánh xạ vùng địa chỉ, thay đổi thuộc tính vùng nhớ. |
| **Networking** | Tạo socket, gửi/nhận dữ liệu, thiết lập kết nối. |
| **Synchronization** | Chờ event, futex hoặc primitive đồng bộ do hệ điều hành hỗ trợ. |
| **Time and scheduling** | Đọc đồng hồ, chờ đến thời điểm, cấu hình một số thuộc tính lập lịch. |
| **Device access** | Gửi lệnh hoặc trao đổi dữ liệu qua giao diện thiết bị được cấp quyền. |

Không phải mọi thao tác thư viện đều là system call. Một hàm có thể xử lý hoàn toàn trong user space, hoặc chỉ gọi kernel khi cần.

## 4. System call, API và hàm thư viện khác nhau thế nào?

Các khái niệm thường xuất hiện cùng nhau nhưng thuộc những lớp khác nhau:

| Lớp | Vai trò | Ví dụ khái niệm |
| --- | --- | --- |
| **Application API** | Giao diện ứng dụng sử dụng để yêu cầu một chức năng. | Hàm đọc dữ liệu của thư viện. |
| **Library/runtime wrapper** | Chuyển lời gọi cấp cao thành một hoặc nhiều thao tác cấp thấp hơn. | Kiểm tra tham số, quản lý buffer, gọi system call. |
| **System call ABI** | Quy ước nhị phân giữa mã user space và kernel. | Đặt số system call và tham số vào vị trí quy định. |
| **Kernel service** | Phần xử lý yêu cầu trong kernel. | Tìm đối tượng tệp, kiểm tra quyền, thực hiện I/O. |
| **Driver / device layer** | Giao tiếp với thiết bị hoặc bộ điều khiển. | Gửi yêu cầu đọc xuống thiết bị lưu trữ. |

Một API thư viện có thể không tạo system call nếu kết quả đã có trong bộ nhớ hoặc có thể xử lý ở user space. Một API cũng có thể cần nhiều system call để hoàn tất một thao tác cấp cao.

Ngược lại, một system call có thể được gọi trực tiếp qua wrapper rất mỏng hoặc qua giao diện runtime. Ứng dụng thông thường nên dùng API được hỗ trợ thay vì tự viết lệnh chuyển chế độ và tự mã hóa ABI.

### 4.1. Ví dụ: hàm đọc dữ liệu

Một hàm đọc ở cấp thư viện có thể:

1. Kiểm tra trạng thái stream.
2. Nếu buffer user-space còn dữ liệu, trả dữ liệu ngay mà không cần system call.
3. Nếu buffer rỗng, gọi system call để đọc thêm dữ liệu.
4. Lưu phần dữ liệu chưa dùng vào buffer.
5. Trả số byte hoặc trạng thái cho ứng dụng.

Do đó, một lần gọi hàm đọc ở cấp ứng dụng không nhất thiết tương ứng một system call. Số lần system call phụ thuộc buffering, kích thước yêu cầu và trạng thái dữ liệu.

## 5. CPU chuyển từ user mode sang kernel mode như thế nào?

Ứng dụng không thể chỉ nhảy tới một địa chỉ bất kỳ trong kernel rồi yêu cầu CPU thực hiện mã đặc quyền. CPU cung cấp một cơ chế chuyển quyền có kiểm soát, thường thông qua một lệnh system-call/trap được kiến trúc định nghĩa.

Luồng khái quát:

1. Ứng dụng chuẩn bị mã thao tác và các tham số theo system call ABI.
2. Ứng dụng thực hiện lệnh chuyển vào kernel.
3. CPU chuyển sang mức đặc quyền phù hợp và đi tới entry point do hệ thống cấu hình.
4. Kernel lưu hoặc thiết lập trạng thái thực thi cần thiết, chuyển sang stack kernel và xác định yêu cầu.
5. Kernel kiểm tra tham số, quyền và trạng thái tài nguyên.
6. Kernel thực hiện dịch vụ hoặc trả lỗi.
7. Kernel chuẩn bị kết quả và trạng thái trở về.
8. CPU chuyển lại user mode và tiếp tục ứng dụng.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng (User mode)
    participant C as CPU transition
    participant K as Kernel
    participant D as Driver / thiết bị
    A->>A: Chuẩn bị số system call và tham số
    A->>C: Thực hiện lệnh system-call/trap
    C->>K: Chuyển sang đặc quyền kernel
    K->>K: Lưu trạng thái, kiểm tra tham số và quyền
    K->>D: Thực hiện yêu cầu nếu cần
    D-->>K: Kết quả hoặc trạng thái
    K->>C: Chuẩn bị kết quả trở về
    C-->>A: Trở lại user mode
    A->>A: Kiểm tra kết quả và tiếp tục
~~~

Sơ đồ chỉ thể hiện đường đi chung. Một yêu cầu có thể được xử lý ngay trong kernel, chờ I/O, đánh thức sau đó hoặc kết thúc sớm. Chi tiết lưu trạng thái và lệnh chuyển chế độ phụ thuộc CPU.

### 5.1. Chuyển mode không nhất thiết là context switch

Khi system call diễn ra, CPU chuyển từ user mode sang kernel mode. Điều đó **không tự động có nghĩa tiến trình đã bị thay thế bởi tiến trình khác**.

Nếu kernel xử lý nhanh và không cần chờ tài nguyên, nó có thể trả về cùng luồng đang gọi. Nếu yêu cầu phải chờ I/O hoặc sự kiện, luồng có thể bị block và scheduler chọn luồng khác; khi đó mới có thể xảy ra context switch.

Vì vậy cần phân biệt:

- **Mode transition:** thay đổi mức đặc quyền CPU.
- **Context switch:** chuyển CPU từ luồng/tiến trình đang thực thi sang một luồng/tiến trình khác.
- **Blocking:** luồng hiện tại không thể tiếp tục cho đến khi một điều kiện xảy ra.

Một system call có thể gây mode transition mà không gây context switch; cũng có thể dẫn tới blocking và context switch.

## 6. System call ABI

**ABI (Application Binary Interface)** quy định cách các thành phần đã biên dịch tương tác ở mức nhị phân. System call ABI là quy ước giữa mã user space và kernel về cách biểu diễn yêu cầu.

ABI có thể xác định:

- Số hoặc mã định danh system call.
- Thanh ghi dùng để truyền số thao tác.
- Thanh ghi hoặc vùng stack dùng cho tham số.
- Cách truyền con trỏ tới buffer.
- Cách trả giá trị kết quả và mã lỗi.
- Quy tắc bảo toàn thanh ghi và trạng thái CPU.
- Cách xử lý kiểu dữ liệu, kích thước và alignment.

Các quy ước này phụ thuộc kiến trúc CPU, hệ điều hành và phiên bản ABI. Hai hệ điều hành chạy trên cùng CPU có thể dùng system call ABI khác nhau; cùng một hệ điều hành trên hai kiến trúc có thể có quy ước khác nhau.

### 6.1. Vì sao ứng dụng nên dùng wrapper?

Wrapper của thư viện hệ thống hoặc runtime thường chịu trách nhiệm:

- Đặt tham số đúng vị trí.
- Chọn số system call phù hợp.
- Thực hiện lệnh chuyển chế độ theo kiến trúc.
- Chuyển cách biểu diễn lỗi thành hợp đồng API dễ dùng.
- Bảo đảm tương thích với ABI được hỗ trợ.

Tự gọi system call bằng mã máy hoặc tự giả định vị trí thanh ghi dễ tạo lỗi tương thích và bảo mật. Chỉ những thành phần hệ thống hoặc trường hợp đặc biệt mới nên làm việc trực tiếp ở mức ABI.

## 7. Kernel tiếp nhận và kiểm tra yêu cầu

Sau khi nhận system call, kernel không nên tin rằng tham số từ ứng dụng là hợp lệ. Ứng dụng có thể gửi:

- Handle không tồn tại hoặc không thuộc tiến trình.
- Con trỏ null, con trỏ sai hoặc vùng nhớ không được phép truy cập.
- Kích thước vượt giới hạn hoặc phép tính kích thước bị tràn.
- Giá trị enum hoặc cờ không được hỗ trợ.
- Địa chỉ thuộc vùng kernel hoặc vùng không được ánh xạ cho user.
- Yêu cầu vượt quyền truy cập tài nguyên.

Kernel cần xác minh các điều kiện theo hợp đồng của system call trước khi thao tác.

### 7.1. Kiểm tra handle và quyền

Ví dụ, khi ứng dụng yêu cầu ghi vào một file handle, kernel có thể kiểm tra:

1. Handle có tồn tại trong bảng handle của tiến trình không?
2. Handle có trỏ tới đối tượng tài nguyên hợp lệ không?
3. Đối tượng có được mở với quyền ghi không?
4. Trạng thái đối tượng có cho phép thao tác không?
5. Kích thước và buffer có đáp ứng giới hạn không?

Handle thường là định danh được kernel tra cứu, không phải địa chỉ con trỏ trực tiếp tới cấu trúc nội bộ kernel.

### 7.2. Kiểm tra con trỏ user-space

Một system call có thể nhận con trỏ tới buffer trong user space. Kernel cần bảo đảm vùng nhớ có thể đọc hoặc ghi theo yêu cầu.

Tuy nhiên, chỉ kiểm tra một lần rồi dùng con trỏ tùy tiện là chưa đủ. Mapping hoặc quyền trang có thể thay đổi, và luồng khác trong cùng tiến trình có thể thay đổi dữ liệu trong buffer. Kernel thường dùng các cơ chế truy cập user memory an toàn, có thể xử lý lỗi trang hoặc lỗi truy cập trong lúc copy.

### 7.3. TOCTOU

**TOCTOU (time-of-check to time-of-use)** là lỗi khi trạng thái được kiểm tra ở một thời điểm nhưng thay đổi trước lúc sử dụng. Ví dụ, kernel kiểm tra một giá trị trong buffer rồi sau đó đọc lại buffer; một luồng ứng dụng có thể thay đổi nội dung giữa hai thời điểm.

Để tránh lỗi, kernel có thể copy dữ liệu đầu vào vào vùng nhớ kernel trước khi xác thực và sử dụng, hoặc dùng cơ chế đồng bộ/handle phù hợp. Cách xử lý tùy loại dữ liệu và system call.

## 8. Truyền dữ liệu qua ranh giới user/kernel

Một system call I/O thường phải trao đổi dữ liệu giữa buffer user-space và kernel hoặc thiết bị. Có hai hướng chính:

- **Copy from user:** kernel đọc dữ liệu đầu vào từ buffer user-space.
- **Copy to user:** kernel ghi dữ liệu kết quả vào buffer user-space.

Ví dụ, một yêu cầu ghi tệp cần dữ liệu từ ứng dụng; kernel có thể copy hoặc pin/map buffer theo cơ chế nền tảng trước khi chuyển yêu cầu xuống tầng I/O. Một yêu cầu đọc tệp cần đưa dữ liệu từ kernel/cache/thiết bị về vùng user-space.

~~~mermaid
flowchart TD
    A["Ứng dụng trong user space"] --> B["System call với con trỏ và kích thước"]
    B --> C["Kernel kiểm tra vùng user memory"]
    C --> D{"Hướng truyền dữ liệu?"}
    D -- "Ứng dụng -> Kernel" --> E["Copy from user / pin / map theo API"]
    D -- "Kernel -> Ứng dụng" --> F["Copy to user / map theo API"]
    E --> G["Kernel xử lý yêu cầu"]
    G --> F
    F --> H["Ứng dụng nhận dữ liệu"]
~~~

Sơ đồ đơn giản hóa. Một số đường I/O dùng copy, một số dùng ánh xạ hoặc DMA; không phải mọi yêu cầu đều tạo một bản sao đầy đủ theo cùng cách.

### 8.1. Vì sao không dùng trực tiếp con trỏ user-space?

Kernel có quyền cao hơn ứng dụng. Nếu kernel giải tham chiếu một con trỏ không an toàn, lỗi có thể làm hỏng trạng thái hệ thống hoặc tạo lỗ hổng đặc quyền.

Ngoài ra:

- Trang có thể không resident hoặc không được phép truy cập.
- Vùng nhớ có thể bị unmap trong lúc thao tác.
- Dữ liệu có thể thay đổi đồng thời.
- Kích thước có thể vượt vùng hợp lệ.
- Con trỏ có thể không được căn chỉnh theo yêu cầu.

Các routine truy cập user memory được thiết kế để xử lý lỗi và giới hạn quyền phù hợp.

## 9. Đường đi của một yêu cầu đọc/ghi tệp

Một system call đọc hoặc ghi tệp thường đi qua nhiều lớp:

1. Wrapper user-space chuẩn bị yêu cầu.
2. CPU chuyển sang kernel.
3. Kernel tra cứu file handle của tiến trình.
4. Lớp quản lý tệp xác định đối tượng và quyền.
5. Virtual File System (VFS) hoặc lớp trừu tượng tương đương định tuyến thao tác tới filesystem/đối tượng thích hợp.
6. Filesystem có thể dùng page cache hoặc tạo yêu cầu I/O.
7. Driver gửi lệnh tới thiết bị khi cần.
8. Thiết bị hoàn thành hoặc báo lỗi.
9. Kernel cập nhật trạng thái, đánh thức luồng nếu nó đang chờ và trả kết quả.

~~~mermaid
flowchart TD
    A["Ứng dụng"] --> B["Library wrapper"]
    B --> C["System call entry"]
    C --> D["Kernel: handle, quyền, tham số"]
    D --> E["VFS / I/O subsystem"]
    E --> F["Filesystem / page cache"]
    F --> G["Block layer / driver"]
    G --> H["Thiết bị lưu trữ"]
    H --> G
    G --> F
    F --> E
    E --> D
    D --> C
    C --> B
    B --> A
~~~

Không phải mỗi lần đọc/ghi đều đi tới thiết bị. Dữ liệu có thể đã có trong page cache; thao tác có thể được gom, trì hoãn hoặc hoàn tất ngay. Một tệp cũng có thể đại diện cho pipe, socket, thiết bị hoặc đối tượng ảo chứ không chỉ là vùng trên đĩa.

## 10. File descriptor và handle

Ứng dụng thường nhận một **file descriptor**, handle hoặc định danh tương tự sau khi mở một tài nguyên. Đây là giá trị dùng để tham chiếu tài nguyên trong những system call tiếp theo.

Handle có thể đại diện cho:

- Tệp thường.
- Thư mục.
- Socket mạng.
- Pipe hoặc channel.
- Thiết bị.
- Một số đối tượng kernel khác.

Kernel dùng handle để tra cứu đối tượng tương ứng trong ngữ cảnh tiến trình hoặc phiên làm việc. Giá trị handle không nên được xem là địa chỉ vật lý hay con trỏ tới cấu trúc kernel.

### 10.1. Vòng đời handle

Một chuỗi thao tác điển hình:

~~~text
handle = open_resource(path, access_mode)

if open_succeeded(handle):
    result = read_resource(handle, buffer, capacity)
    close_resource(handle)
~~~

Sau khi đóng, handle có thể được tái sử dụng cho tài nguyên khác. Vì vậy, giữ một bản sao số nguyên cũ rồi dùng sau khi close có thể dẫn tới truy cập nhầm tài nguyên nếu giá trị đã được cấp lại.

### 10.2. Handle và quyền truy cập

Quyền có thể được xác định tại thời điểm mở, theo đối tượng, credentials, capability hoặc chính sách khác. Một handle đang tồn tại không nhất thiết cho phép mọi thao tác; kernel vẫn có thể kiểm tra quyền cụ thể khi thực hiện yêu cầu.

## 11. I/O đồng bộ và blocking

Với **synchronous/blocking I/O**, luồng gọi thường chờ cho đến khi thao tác hoàn tất, thất bại hoặc đạt điều kiện trả về theo hợp đồng API.

Ví dụ:

~~~text
bytes_read = read(handle, buffer, requested_size)
process(buffer, bytes_read)
~~~

Nếu dữ liệu chưa sẵn sàng, luồng có thể bị block. Scheduler có thể chạy luồng khác trong khi luồng này chờ. Khi I/O hoàn tất, kernel đánh thức luồng để nó tiếp tục.

### 11.1. Blocking không đồng nghĩa CPU bận chờ

Một luồng block thường không liên tục chiếm CPU để kiểm tra trạng thái. Nó được chuyển sang trạng thái chờ và chỉ trở thành runnable khi điều kiện phù hợp xảy ra.

Điều này khác **busy waiting**, trong đó luồng liên tục kiểm tra một điều kiện và tiêu thụ CPU.

### 11.2. Một system call có thể trả về trước khi toàn bộ công việc vật lý kết thúc

Semantics phụ thuộc API. Một thao tác ghi có thể trả về sau khi dữ liệu đã được copy vào buffer kernel nhưng trước khi dữ liệu được ghi bền vững xuống thiết bị. Một thao tác gửi mạng có thể trả về khi dữ liệu đã được chấp nhận vào buffer gửi, không phải khi máy bên kia đã xử lý.

Cần phân biệt:

- Dữ liệu đã được ứng dụng cung cấp.
- Dữ liệu đã được kernel tiếp nhận.
- Dữ liệu đã được chuyển tới thiết bị hoặc mạng.
- Dữ liệu đã được xác nhận ở phía đích.
- Dữ liệu đã được ghi bền vững theo yêu cầu.

## 12. Non-blocking và asynchronous I/O

### 12.1. Non-blocking I/O

Với non-blocking I/O, thao tác không chờ vô hạn cho đến khi dữ liệu sẵn sàng. Nếu hiện tại chưa thể tiến hành, API có thể trả trạng thái cho biết cần thử lại hoặc chờ sự kiện.

Ứng dụng có thể kết hợp với cơ chế readiness notification để biết khi nào tài nguyên có khả năng đọc/ghi.

### 12.2. Asynchronous I/O

Với asynchronous I/O, ứng dụng gửi yêu cầu rồi tiếp tục làm việc khác. Khi thao tác hoàn tất, hệ thống cung cấp completion event, callback, completion queue hoặc cơ chế tương đương.

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant K as Kernel / I/O runtime
    participant D as Thiết bị / dịch vụ
    A->>K: Submit yêu cầu I/O
    K-->>A: Xác nhận đã nhận yêu cầu
    A->>A: Tiếp tục công việc khác
    K->>D: Thực hiện I/O
    D-->>K: Hoàn tất / lỗi
    K-->>A: Completion event
    A->>A: Thu nhận kết quả và xử lý
~~~

Asynchronous I/O không đồng nghĩa thao tác chắc chắn chạy trên một thread riêng. Kernel, driver hoặc runtime có thể dùng interrupt, queue, worker hoặc cơ chế khác để tiến hành.

### 12.3. Readiness và completion khác nhau

- **Readiness notification:** báo rằng thao tác có khả năng tiến hành mà không block; ứng dụng vẫn thực hiện read/write.
- **Completion notification:** báo rằng một yêu cầu I/O đã được thực hiện và có kết quả.

Hai mô hình có semantics khác nhau. Ứng dụng cần theo dõi trạng thái yêu cầu và buffer đúng thời hạn.

## 13. Partial I/O và xử lý kết quả

Một yêu cầu đọc 4.096 byte không bảo đảm luôn trả đủ 4.096 byte trong một lần gọi. API có thể trả số byte nhỏ hơn vì:

- Dữ liệu hiện có ít hơn yêu cầu.
- Stream/socket cung cấp dữ liệu theo từng phần.
- Thao tác bị ngắt hoặc cần kết thúc sớm.
- Tài nguyên có semantics đọc theo bản ghi hoặc ranh giới riêng.
- Điều kiện EOF hoặc trạng thái đặc biệt xảy ra.

Tương tự, một yêu cầu ghi có thể chỉ ghi được một phần dữ liệu. Ứng dụng cần đọc số byte thực tế đã xử lý và tiếp tục theo hợp đồng API nếu cần.

Ví dụ pseudocode:

~~~text
offset = 0

while offset < total_size:
    n = write(handle, data + offset, total_size - offset)

    if n indicates temporary interruption:
        continue_or_wait_according_to_API()
    else if n indicates error:
        handle_error()
        break
    else if n == 0:
        handle_no_progress()
        break
    else:
        offset = offset + n
~~~

Đây là pseudocode tổng quát, không phải quy tắc lỗi của một hệ điều hành cụ thể. Cần xử lý mã lỗi, retry, EOF và cancellation theo tài liệu API đang dùng; tránh vòng lặp retry vô hạn khi không có tiến triển.

## 14. Buffering và số lượng system call

System call có chi phí chuyển chế độ, kiểm tra tham số, tra cứu đối tượng và phối hợp kernel. Vì vậy, thư viện có thể buffer dữ liệu trong user space để giảm số lần gọi kernel.

Ví dụ:

- Ứng dụng ghi từng byte vào buffer thư viện.
- Khi buffer đầy hoặc được flush, thư viện gửi một khối lớn qua system call.
- Kernel có thể tiếp tục buffer hoặc gom yêu cầu trước khi chuyển xuống thiết bị.

Có thể có nhiều tầng buffering:

1. Buffer trong ứng dụng.
2. Buffer của thư viện/runtime.
3. Page cache hoặc buffer của kernel.
4. Queue/buffer của driver và thiết bị.

### 14.1. Buffering giảm syscall nhưng ảnh hưởng thời điểm dữ liệu được chuyển

Nếu dữ liệu còn nằm trong buffer user-space, kernel chưa nhận dữ liệu đó. Nếu dữ liệu đã vào page cache nhưng chưa được flush, thiết bị lưu trữ có thể chưa ghi bền vững.

Do đó, các khái niệm sau không đồng nghĩa:

- Flush buffer thư viện.
- Gửi dữ liệu qua system call.
- Đẩy dữ liệu từ cache kernel xuống thiết bị.
- Bảo đảm dữ liệu tồn tại sau khi mất điện.

API và hệ thống tệp quy định mức bảo đảm tương ứng. Khi cần durability, phải dùng cơ chế đồng bộ phù hợp và hiểu giới hạn của thiết bị/lưu trữ.

## 15. Memory-mapped I/O và mapped files

Thay vì gọi read/write cho từng phần dữ liệu, ứng dụng có thể ánh xạ một tệp hoặc vùng tài nguyên vào không gian địa chỉ. Sau khi mapping, ứng dụng truy cập dữ liệu qua load/store; page fault và cơ chế bộ nhớ ảo xử lý việc nạp trang khi cần.

Ưu điểm có thể gồm:

- Truy cập dữ liệu theo cấu trúc bộ nhớ.
- Có thể giảm số lần copy qua buffer trung gian.
- Nhiều tiến trình có thể chia sẻ một mapping theo chính sách.
- Có thể tận dụng page cache và demand paging.

Đánh đổi:

- Lần truy cập đầu có thể gây page fault và I/O.
- Truy cập lỗi hoặc vượt phạm vi mapping có thể gây exception.
- Đồng bộ thay đổi và durability cần hiểu rõ.
- Kích thước mapping, alignment và lifetime cần được quản lý.
- Không phải workload nào cũng nhanh hơn read/write.

Memory-mapped file không có nghĩa ứng dụng bỏ qua kernel. Việc mapping, quyền truy cập, page fault và đồng bộ vẫn do hệ điều hành quản lý.

## 16. Zero-copy và giảm data movement

**Zero-copy** là tên gọi chung cho các kỹ thuật giảm hoặc tránh sao chép dữ liệu không cần thiết giữa các buffer hoặc tầng hệ thống. Nó không nhất thiết có nghĩa tuyệt đối không có bất kỳ bản sao nào.

Ví dụ các hướng tiếp cận:

- Truyền tham chiếu tới buffer đã được pin hoặc đăng ký thay vì copy toàn bộ.
- Ánh xạ vùng dữ liệu để nhiều thành phần truy cập chung.
- Cho phép kernel/driver chuyển buffer theo cơ chế DMA.
- Dùng API gửi tệp hoặc buffer trực tiếp giữa các tầng.

Zero-copy có thể giảm CPU time và memory bandwidth, nhưng thường yêu cầu quản lý lifetime, ownership, alignment và quyền truy cập chặt chẽ hơn. Buffer có thể phải còn sống đến khi I/O hoàn tất; tái sử dụng quá sớm có thể làm dữ liệu bị thay đổi trong lúc thiết bị vẫn đang đọc.

Không phải mọi API hoặc thiết bị đều hỗ trợ cùng một cơ chế zero-copy. Cần đo lợi ích thực tế và xem chi phí đăng ký/pinning, page mapping cùng đồng bộ.

## 17. Interrupt, exception và system call

Ba khái niệm có thể đều dẫn tới kernel xử lý nhưng có nguồn phát sinh khác nhau:

| Khái niệm | Nguồn phát sinh | Ví dụ |
| --- | --- | --- |
| **System call** | Mã chương trình chủ động yêu cầu dịch vụ kernel qua giao diện được định nghĩa. | Yêu cầu đọc tệp. |
| **Interrupt** | Sự kiện phần cứng hoặc nguồn ngắt báo cần CPU xử lý. | Thiết bị báo hoàn tất I/O. |
| **Exception / fault** | CPU phát hiện điều kiện đặc biệt khi thực thi lệnh. | Page fault, lỗi chia cho 0 theo kiến trúc. |

System call thường được thực hiện qua lệnh trap/system-call chuyên dụng, có thể được kiến trúc phân loại như một dạng exception đồng bộ. Tuy nhiên, về mặt ý nghĩa hệ thống, system call là yêu cầu dịch vụ chủ động từ chương trình; interrupt thường là sự kiện bất đồng bộ từ bên ngoài luồng lệnh.

### 17.1. I/O hoàn tất thường cần cơ chế thông báo

Khi thiết bị hoàn tất I/O, nó có thể phát interrupt hoặc dùng cơ chế polling/queue khác. Kernel xử lý sự kiện, cập nhật trạng thái yêu cầu và có thể đánh thức luồng đang chờ hoặc công bố completion cho ứng dụng.

Ứng dụng không nhất thiết nhận interrupt trực tiếp. Kernel và driver thường xử lý sự kiện phần cứng rồi cung cấp kết quả qua API.

## 18. Quyền truy cập và bảo mật tại system call boundary

System call là một phần của bề mặt tấn công của kernel vì nó nhận dữ liệu từ các tiến trình có quyền thấp hơn. Kernel cần xem tham số như dữ liệu không đáng tin cậy.

Các lớp kiểm tra có thể gồm:

- **Identity/credentials:** tiến trình hoặc người dùng đang thực hiện yêu cầu là ai?
- **Object permissions:** tài nguyên cho phép thao tác nào?
- **Handle ownership:** handle có thuộc ngữ cảnh tiến trình và còn hợp lệ không?
- **Bounds checking:** buffer và kích thước có nằm trong phạm vi không?
- **Type/state validation:** loại đối tượng và trạng thái có phù hợp không?
- **Resource limits:** yêu cầu có vượt quota hoặc giới hạn không?
- **Isolation policy:** tiến trình có được phép truy cập tài nguyên đó không?

Một system call thành công không có nghĩa ứng dụng được quyền làm mọi thứ với tài nguyên; kết quả chỉ phản ánh thao tác cụ thể đã được chấp nhận theo chính sách tại thời điểm đó.

### 18.1. Least privilege

**Least privilege (đặc quyền tối thiểu)** là nguyên tắc chỉ cấp cho tiến trình những quyền cần thiết để thực hiện công việc. Ví dụ, dịch vụ chỉ cần đọc một thư mục không nên có quyền ghi toàn bộ hệ thống.

Hệ điều hành có thể hỗ trợ quyền theo user/group, capability, sandbox, namespace, syscall filter hoặc chính sách bảo mật khác. Tên gọi và phạm vi áp dụng phụ thuộc nền tảng.

### 18.2. Kiểm tra tham số không thay thế kiểm tra quyền

Một buffer hợp lệ về địa chỉ và kích thước không có nghĩa thao tác được phép. Kernel còn phải kiểm tra quyền với tài nguyên, trạng thái và chính sách. Ngược lại, có quyền đọc tệp cũng không làm một con trỏ buffer sai trở nên hợp lệ.

## 19. System call có chi phí gì?

Một system call có thể tốn thời gian ở nhiều giai đoạn:

- Chuẩn bị tham số và wrapper.
- Chuyển từ user mode sang kernel mode.
- Lưu/khôi phục trạng thái cần thiết.
- Tra cứu handle và kiểm tra quyền.
- Copy hoặc map dữ liệu.
- Thực hiện logic kernel.
- Chờ lock, I/O hoặc tài nguyên khác.
- Chuyển trở lại user mode.

Chi phí cố định của một system call nhỏ có thể đáng kể nếu ứng dụng gọi hàng triệu lần. Nhưng với I/O thiết bị chậm, thời gian chờ thiết bị thường lớn hơn chi phí chuyển chế độ.

### 19.1. Batch nhiều thao tác

Nếu API cho phép, gom nhiều thao tác nhỏ thành một yêu cầu lớn có thể giảm:

- Số lần mode transition.
- Số lần kiểm tra handle/metadata.
- Số lần dispatch xuống driver.
- Số lần wakeup và completion.

Đánh đổi là dữ liệu có thể được xử lý muộn hơn, buffer lớn hơn và lỗi cần được báo cáo theo từng phần.

### 19.2. Tránh system call không cần thiết

Một số thông tin có thể được runtime hoặc thư viện cache. Một số dịch vụ đơn giản có thể được cung cấp qua vùng dữ liệu dùng chung hoặc cơ chế user-space mà không cần system call mỗi lần. Tuy nhiên, cache cần xử lý tính nhất quán và thay đổi trạng thái.

Một ví dụ là một số hệ thống cung cấp dữ liệu thời gian hoặc thông tin tiến trình qua vùng bộ nhớ được ánh xạ để wrapper đọc nhanh. Cơ chế cụ thể phụ thuộc OS và kiến trúc.

### 19.3. Không nên tối ưu bằng cách bỏ qua hợp đồng

Tự truy cập thiết bị, ghi vào cấu trúc kernel hoặc gọi ABI không được hỗ trợ có thể gây lỗi tương thích và bảo mật. Tối ưu nên dựa trên API công khai, batching, buffering, asynchronous I/O và đo lường.

## 20. Blocking, cancellation và timeout

Một yêu cầu I/O có thể chờ lâu hơn dự kiến. Ứng dụng cần hiểu API có hỗ trợ:

- Timeout.
- Hủy yêu cầu đang chờ.
- Đóng handle để làm gián đoạn thao tác.
- Cancellation token hoặc cơ chế tương đương.
- Báo lỗi khi thiết bị/ngắt kết nối.

Hủy yêu cầu không nhất thiết có nghĩa mọi tác động đã được đảo ngược. Một phần dữ liệu có thể đã được ghi hoặc gửi trước khi cancellation được xử lý.

Với asynchronous I/O, cần phân biệt:

1. Yêu cầu đã được submit.
2. Yêu cầu đang được xử lý.
3. Yêu cầu đã được hủy hoặc hoàn tất.
4. Buffer và handle có thể được tái sử dụng hay chưa.

Nếu ứng dụng giải phóng buffer trước khi hệ thống xác nhận thao tác đã kết thúc, thiết bị hoặc kernel có thể vẫn truy cập vùng nhớ không còn hợp lệ theo hợp đồng.

## 21. Lỗi và mã trả về

System call có thể thành công, thất bại hoặc hoàn tất một phần. Quy ước trả kết quả có thể gồm:

- Giá trị trả về trực tiếp.
- Số byte hoặc số đối tượng đã xử lý.
- Mã lỗi riêng.
- Cờ trạng thái.
- Một đối tượng kết quả hoặc completion record.

Không nên giả định mọi API dùng null để báo lỗi hoặc mọi lỗi đều có thể retry. Cần phân loại:

| Loại kết quả | Cách xử lý khái quát |
| --- | --- |
| **Thành công đầy đủ** | Sử dụng kết quả theo hợp đồng. |
| **Thành công một phần** | Cập nhật offset/trạng thái và tiếp tục nếu cần. |
| **Tạm thời chưa sẵn sàng** | Chờ sự kiện hoặc retry có kiểm soát. |
| **Bị ngắt** | Xử lý theo quy tắc API; có thể tiếp tục nếu thao tác còn phù hợp. |
| **Không đủ quyền** | Báo lỗi hoặc thay đổi cấu hình/quyền theo chính sách. |
| **Handle không hợp lệ** | Kiểm tra vòng đời và nguồn gốc handle. |
| **Tài nguyên cạn** | Backpressure, giảm yêu cầu hoặc xử lý lỗi tài nguyên. |
| **Lỗi thiết bị/I/O** | Báo lỗi, phục hồi hoặc thử lại theo semantics của thao tác. |

Đặc biệt, retry một thao tác có side effect có thể thực hiện nó hai lần nếu không biết lần đầu đã hoàn tất đến đâu. Với thao tác ghi hoặc gửi dữ liệu, cần hiểu semantics và tính idempotent trước khi retry.

## 22. Ví dụ: ứng dụng đọc tệp theo từng phần

Một chương trình muốn đọc tệp lớn theo buffer cố định:

~~~text
handle = open_file(path, READ_ONLY)
if open_failed(handle):
    return OPEN_ERROR

while true:
    result = read_file(handle, buffer, buffer_capacity)

    if result is error:
        handle_read_error()
        break

    if result.bytes_read == 0:
        // EOF theo hợp đồng của API
        break

    process(buffer, result.bytes_read)

close_file(handle)
~~~

Ứng dụng dùng API để yêu cầu đọc; kernel kiểm tra handle, quyền và buffer; filesystem/page cache/driver xử lý dữ liệu. Mỗi lần đọc có thể trả ít byte hơn buffer capacity. Ứng dụng xử lý số byte thực tế và kết thúc khi nhận trạng thái EOF theo hợp đồng.

Trong thực tế cần xử lý đầy đủ lỗi mở, lỗi đọc, cancellation, close và đường thoát sớm để không rò rỉ handle.

## 23. Ví dụ: vì sao một lần gọi API có thể không tạo system call?

Giả sử thư viện cung cấp một stream có buffer 8 KB:

~~~text
application asks for 100 bytes

if stream buffer has at least 100 bytes:
    copy 100 bytes from user-space buffer
else:
    request more data from kernel
    refill stream buffer
    return requested bytes
~~~

Nếu buffer còn đủ dữ liệu, thao tác đọc được xử lý hoàn toàn trong user space. Khi buffer rỗng, thư viện mới gọi system call để lấy thêm dữ liệu.

Do đó:

- Số lần gọi API có thể lớn hơn số lần system call.
- Kích thước buffer ảnh hưởng tần suất chuyển chế độ.
- Buffer lớn có thể giảm syscall nhưng tăng bộ nhớ và có thể trì hoãn việc gửi/nhận dữ liệu.
- Flush hoặc close có thể kích hoạt thao tác ghi còn tồn trong buffer.

## 24. Chẩn đoán vấn đề ở system call boundary

Khi ứng dụng gặp lỗi hoặc chậm trong I/O, cần xác định vấn đề nằm ở wrapper, system call, kernel, driver, thiết bị hay cách ứng dụng dùng API.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Nhiều system call nhỏ liên tục | Buffer quá nhỏ hoặc API được gọi theo từng đơn vị rất nhỏ | Đo số syscall, batching và buffering. |
| System call trả lỗi quyền | Credentials, permission hoặc policy không phù hợp | Kiểm tra tài nguyên, handle và quyền hiệu lực. |
| Lỗi buffer/user pointer | Địa chỉ, kích thước hoặc lifetime không hợp lệ | Kiểm tra bounds, mapping và thời gian giữ buffer. |
| Đọc/ghi trả ít byte hơn yêu cầu | Partial I/O hoặc semantics của stream/device | Xử lý số byte thực tế và trạng thái EOF/error. |
| Luồng bị block lâu | Thiết bị, mạng, lock kernel hoặc tài nguyên downstream | Trace thời gian chờ và completion. |
| CPU cao với nhiều I/O nhỏ | Chi phí syscall, copy hoặc dispatch | Gom thao tác và đo lại. |
| Dữ liệu chưa bền vững sau khi ghi | Buffering hoặc thiếu bước durability phù hợp | Phân biệt flush, sync và xác nhận thiết bị. |
| Async I/O dùng buffer sai | Buffer/handle bị tái sử dụng trước completion | Theo dõi trạng thái yêu cầu và lifetime. |
| Lỗi chỉ xảy ra với native code | Tham chiếu hoặc buffer không tuân thủ ABI/API | Kiểm tra handle, pinning, alignment và registered memory. |
| Hành vi khác giữa các nền tảng | ABI hoặc semantics API khác nhau | Đối chiếu tài liệu OS/CPU và wrapper đang dùng. |

### 24.1. Quan sát system call

Hệ thống có thể cung cấp tracing hoặc profiling để ghi nhận:

- Tên/mã system call.
- Tham số đã được lọc hoặc chuẩn hóa.
- Thời gian bắt đầu và kết thúc.
- Giá trị trả về và lỗi.
- Thời gian chờ/blocking.
- Tiến trình và luồng gọi.

Tracing system call có thể tạo overhead và dữ liệu nhạy cảm. Khi bật quan sát, nên giới hạn phạm vi, tránh ghi nội dung bí mật của buffer và so sánh hiệu năng có/không có instrumentation.

## 25. Quy trình thiết kế I/O qua system call

Khi một thành phần cần giao tiếp với hệ điều hành, hãy xác định:

1. **API cấp cao là gì?** Nó có dùng buffer hoặc cache user-space không?
2. **System call nào thực sự được thực hiện?** Một API có thể gọi nhiều system call hoặc không gọi system call ở đường fast path.
3. **Handle thuộc ai và sống đến khi nào?** Tránh dùng handle sau close hoặc sau khi được tái sử dụng.
4. **Buffer có hợp lệ trong suốt thao tác không?** Đặc biệt với asynchronous I/O.
5. **Thao tác có thể partial hoặc blocking không?** Xử lý trạng thái theo hợp đồng.
6. **Quyền nào cần thiết?** Chỉ cấp quyền tối thiểu.
7. **Khi nào dữ liệu được xem là hoàn tất?** Đã vào kernel, đã gửi thiết bị, đã được xác nhận hay đã bền vững?
8. **Cancellation và timeout có semantics gì?** Không giả định side effect được đảo ngược.
9. **Có thể batch hoặc giảm copy không?** Đo lợi ích cùng chi phí bộ nhớ và lifetime.
10. **Có khác biệt ABI/nền tảng không?** Dùng wrapper/API được hỗ trợ.

## 26. Những ngộ nhận thường gặp

**“Mỗi lần gọi hàm thư viện đều là một system call.”** Không. Hàm có thể xử lý trong user space, dùng buffer hoặc gọi system call khi cần.

**“System call luôn tạo context switch sang tiến trình khác.”** Không. Nó chuyển mức đặc quyền; kernel có thể trả về cùng luồng nếu không cần block hoặc lập lịch lại.

**“Kernel có thể tin con trỏ do ứng dụng gửi.”** Không. Con trỏ và kích thước là dữ liệu đầu vào không đáng tin cậy; kernel cần kiểm tra và truy cập an toàn.

**“Có quyền mở tệp thì buffer nào cũng hợp lệ.”** Không. Quyền tài nguyên và tính hợp lệ của vùng nhớ là hai lớp kiểm tra riêng.

**“read/write luôn xử lý đủ số byte được yêu cầu.”** Không. API có thể trả partial result hoặc trạng thái cần xử lý tiếp.

**“System call ghi thành công nghĩa là dữ liệu đã nằm bền vững trên thiết bị.”** Không nhất thiết. Có thể dữ liệu mới được tiếp nhận vào buffer kernel hoặc cache.

**“Asynchronous I/O luôn chạy trên thread riêng.”** Không. Việc thực thi có thể dựa trên interrupt, driver queue, kernel worker hoặc cơ chế runtime khác.

**“Zero-copy nghĩa là không có bất kỳ lần copy nào.”** Không. Đây là nhóm kỹ thuật giảm data movement; có thể vẫn có copy ở một số tầng.

**“CPU chuyển sang kernel mode thì ứng dụng mất toàn bộ trạng thái.”** Không. Kernel lưu/khôi phục trạng thái cần thiết theo kiến trúc; system call có thể trở về cùng luồng.

**“Dùng trực tiếp system call ABI luôn nhanh và tốt hơn wrapper.”** Không. Wrapper có thể xử lý ABI, tương thích, buffering và lỗi; bỏ qua nó có thể làm tăng lỗi và chi phí bảo trì.

## 27. Câu hỏi tự kiểm tra

**Tình huống 1.** Ứng dụng gọi một hàm đọc dữ liệu. Vì sao không thể kết luận chắc chắn có một system call?

Hàm có thể trả dữ liệu từ buffer user-space mà không cần vào kernel. Chỉ khi cần refill hoặc thực hiện thao tác hệ thống khác, wrapper mới gọi system call.

**Tình huống 2.** CPU chuyển sang kernel mode khi thực hiện system call. Có chắc một tiến trình khác được chạy không?

Không. Mode transition chỉ thay đổi mức đặc quyền. Nếu kernel xử lý ngay và không block, nó có thể trả về cùng luồng.

**Tình huống 3.** Kernel nhận con trỏ buffer hợp lệ tại thời điểm kiểm tra. Vì sao vẫn cần cơ chế copy/access an toàn?

Mapping hoặc quyền có thể thay đổi; dữ liệu có thể bị luồng khác sửa; kích thước hoặc trạng thái có thể thay đổi giữa check và use. Kernel phải xử lý lỗi truy cập và tránh TOCTOU.

**Tình huống 4.** Một yêu cầu ghi 1.000 byte chỉ trả về đã ghi 400 byte. Ứng dụng nên làm gì?

Xử lý 400 byte đã hoàn tất và tiếp tục phần còn lại theo hợp đồng API, hoặc xử lý lỗi/trạng thái tạm thời. Không được giả định toàn bộ 1.000 byte đã được ghi.

**Tình huống 5.** Một thao tác ghi trả về thành công nhưng dữ liệu chưa chắc đã bền vững. Vì sao?

Kernel có thể mới nhận dữ liệu vào buffer hoặc page cache. Durability cần cơ chế đồng bộ/flush phù hợp và phụ thuộc filesystem, thiết bị cùng API.

**Tình huống 6.** Ứng dụng submit asynchronous I/O rồi giải phóng buffer ngay. Rủi ro là gì?

Kernel hoặc thiết bị có thể vẫn đang sử dụng buffer. Buffer phải còn hợp lệ đến khi completion/cancellation được xác nhận theo hợp đồng.

**Tình huống 7.** Vì sao system call boundary là ranh giới bảo mật quan trọng?

Kernel nhận yêu cầu từ tiến trình có quyền thấp hơn và có thể thao tác với tài nguyên toàn hệ thống. Nó phải xác minh handle, quyền, kích thước, con trỏ và chính sách trước khi thực hiện.

## Tổng kết

System call là giao diện có kiểm soát để ứng dụng yêu cầu dịch vụ từ kernel. CPU chuyển sang mức đặc quyền phù hợp, kernel xác thực tham số và quyền, thực hiện hoặc từ chối yêu cầu rồi trả kết quả. **Mode transition không đồng nghĩa context switch**; một system call có thể được xử lý ngay hoặc làm luồng block để chờ I/O.

Hiểu ranh giới user/kernel giúp phân biệt API, wrapper, ABI, kernel service và driver; hiểu vì sao kernel phải kiểm tra handle và user memory; cũng như cách dữ liệu đi qua buffering, filesystem, thiết bị và completion. Để sử dụng I/O đúng, ứng dụng cần xử lý partial result, lỗi, timeout, cancellation và lifetime của buffer/handle. **System call là một hợp đồng về quyền, tham số, trạng thái và kết quả**, không chỉ là một lệnh chuyển vào kernel.
