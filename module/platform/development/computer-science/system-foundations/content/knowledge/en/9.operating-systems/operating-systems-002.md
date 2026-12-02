# Nhân hệ điều hành, không gian người dùng và không gian nhân

## 1. Vì sao hệ điều hành cần nhân và ranh giới đặc quyền?

Một máy tính có thể chạy nhiều chương trình cùng lúc. Trình duyệt cần đọc tệp, gửi dữ liệu qua mạng và cấp phát bộ nhớ; trình phát nhạc cần truy cập thiết bị âm thanh; dịch vụ nền cần quản lý tiến trình và lưu trữ. Nếu mọi chương trình đều có thể trực tiếp điều khiển phần cứng hoặc sửa mọi vùng nhớ, một lỗi nhỏ trong ứng dụng cũng có thể làm treo toàn hệ thống hoặc làm lộ dữ liệu của chương trình khác.

Hệ điều hành giải quyết vấn đề này bằng cách cung cấp dịch vụ dùng chung và kiểm soát quyền truy cập. Thành phần cốt lõi thực hiện nhiều nhiệm vụ quản lý tài nguyên, bảo vệ và điều phối phần cứng được gọi là **nhân hệ điều hành (kernel)**. Nhân phối hợp với phần cứng để lập lịch CPU, quản lý bộ nhớ, xử lý ngắt, cung cấp giao diện vào ra và thực hiện các lời gọi hệ thống.

Các chương trình thông thường chạy trong **không gian người dùng (user space)**. Mã nhân và những cấu trúc dữ liệu đặc quyền của hệ điều hành thuộc **không gian nhân (kernel space)**. CPU cung cấp các mức đặc quyền để giới hạn thao tác mà mã đang chạy được phép thực hiện. Nhờ ranh giới này, ứng dụng có thể yêu cầu dịch vụ của hệ điều hành mà không được tự ý chiếm quyền điều khiển máy tính.

Bài học tập trung vào ba khái niệm có liên hệ nhưng cần phân biệt:

- **Nhân hệ điều hành:** thành phần cốt lõi quản lý tài nguyên và cung cấp dịch vụ hệ thống.
- **Không gian người dùng và không gian nhân:** cách tổ chức, bảo vệ bộ nhớ và mã của ứng dụng so với mã nhân.
- **Chế độ người dùng và chế độ nhân (user mode, kernel mode):** mức đặc quyền mà CPU đang thực thi tại một thời điểm.

Không gian địa chỉ và chế độ đặc quyền liên quan chặt chẽ nhưng không phải cùng một khái niệm. Không gian nói về vùng địa chỉ và quyền truy cập bộ nhớ; chế độ nói về những lệnh và thao tác mà CPU cho phép mã đang chạy thực hiện.

## 2. Nhân hệ điều hành làm những công việc gì?

Nhân là phần cốt lõi đứng giữa chương trình và phần cứng. Các dịch vụ và thành phần cụ thể tùy hệ điều hành, nhưng thường có những nhóm nhiệm vụ sau.

### 2.1. Quản lý tiến trình, luồng và CPU

Nhân tạo, kết thúc và theo dõi tiến trình, luồng; lưu trạng thái thực thi; chọn luồng được sử dụng CPU; và thực hiện chuyển ngữ cảnh khi cần. Bộ lập lịch cân nhắc mức ưu tiên, độ công bằng, độ phản hồi và các mục tiêu khác của hệ thống.

Khi một luồng chờ dữ liệu từ đĩa hoặc mạng, nhân có thể chuyển CPU sang luồng khác. Khi dữ liệu sẵn sàng, luồng đang chờ được đánh thức và đưa về trạng thái có thể chạy. Nhờ đó, nhiều ứng dụng có thể cùng tiến triển mà không phải tự chia nhau từng lát CPU.

### 2.2. Quản lý bộ nhớ

Nhân theo dõi vùng nhớ vật lý, cấp phát và thu hồi trang, thiết lập ánh xạ địa chỉ ảo, đặt quyền đọc/ghi/thực thi và xử lý lỗi trang. Mỗi tiến trình thường có không gian địa chỉ riêng; phần cứng quản lý bộ nhớ (MMU) phối hợp với các bảng trang để kiểm tra và chuyển đổi địa chỉ.

Nhân cũng cần bảo vệ vùng nhớ của chính nó. Nếu mã người dùng có thể ghi tùy ý vào dữ liệu nhân, một ứng dụng có thể thay đổi bảng quản lý bộ nhớ, trạng thái tiến trình hoặc cấu trúc điều khiển thiết bị, từ đó chiếm quyền hoặc làm sập hệ thống.

### 2.3. Quản lý thiết bị và vào ra

Nhân cung cấp các giao diện chung cho việc đọc/ghi và điều khiển thiết bị. Trình điều khiển thiết bị (device driver) xử lý các chi tiết riêng của phần cứng. Nhân có thể xếp hàng yêu cầu, quản lý bộ đệm, phối hợp DMA và xử lý ngắt báo hiệu thiết bị hoàn tất công việc.

Không phải mọi trình điều khiển đều bắt buộc chạy trong kernel space. Một số hệ điều hành hỗ trợ trình điều khiển hoặc dịch vụ thiết bị ở user space nhằm giảm mã đặc quyền và cải thiện khả năng cô lập lỗi.

### 2.4. Hệ thống tệp, mạng và giao tiếp liên tiến trình

Nhân thường cung cấp hoặc điều phối các dịch vụ hệ thống tệp, socket mạng, IPC và đồng bộ. Ứng dụng có thể mở tệp, gửi dữ liệu qua socket hoặc trao đổi thông điệp với tiến trình khác qua các giao diện đã được kiểm soát.

Một số hệ điều hành đặt nhiều dịch vụ này trong nhân; kiến trúc khác chuyển một phần dịch vụ sang các tiến trình máy chủ ở user space. Ranh giới cụ thể phụ thuộc thiết kế nhân.

### 2.5. Bảo vệ và thực thi chính sách

Nhân kiểm tra quyền truy cập vào tài nguyên như tệp, bộ nhớ, thiết bị và đối tượng IPC. Nó áp dụng danh tính, quyền, giới hạn tài nguyên và chính sách bảo mật của hệ thống. Nhân cũng là nơi xử lý nhiều ngoại lệ và sự kiện phần cứng cần quyền đặc biệt.

Nhân không tự động làm cho mọi ứng dụng an toàn. Ứng dụng vẫn phải xác thực dữ liệu, quản lý thông tin bí mật và kiểm tra lỗi. Một lỗ hổng trong nhân hoặc trình điều khiển có thể ảnh hưởng đến toàn bộ hệ thống vì mã đó có đặc quyền cao.

## 3. Không gian người dùng và không gian nhân

**Không gian địa chỉ (address space)** là tập hợp các địa chỉ mà một tiến trình có thể tham chiếu theo mô hình bộ nhớ của hệ thống. Trong hệ điều hành có bảo vệ bộ nhớ, không gian địa chỉ của tiến trình thường được chia thành vùng dành cho mã và dữ liệu người dùng, cùng vùng dành cho nhân hoặc được quản lý riêng cho nhân.

### 3.1. Không gian người dùng

User space là môi trường nơi ứng dụng và phần lớn thư viện, runtime của ứng dụng chạy. Mỗi tiến trình thường có không gian địa chỉ ảo riêng, giúp tách mã và dữ liệu của nó khỏi tiến trình khác.

Đặc điểm thường gặp:

- Mã ứng dụng chạy với quyền hạn bị giới hạn.
- Không thể tùy ý thực hiện lệnh CPU đặc quyền hoặc truy cập trực tiếp thiết bị.
- Chỉ có thể yêu cầu dịch vụ của nhân qua các giao diện được cho phép, như system call.
- Một lỗi truy cập bộ nhớ thường chỉ làm tiến trình đó gặp lỗi, thay vì trực tiếp ghi đè bộ nhớ của tiến trình khác.
- Nhiều thư viện, framework và runtime chạy trong user space, dù chúng có thể cung cấp API trông giống dịch vụ hệ thống.

Ví dụ, trình duyệt có thể xử lý HTML, chạy JavaScript, giải mã hình ảnh và quản lý giao diện trong user space. Khi cần đọc tệp hoặc gửi gói dữ liệu, nó sử dụng thư viện và giao diện hệ điều hành để yêu cầu nhân thực hiện các thao tác tương ứng.

### 3.2. Không gian nhân

Kernel space chứa mã và dữ liệu được bảo vệ của nhân. Vùng này có thể bao gồm mã lập lịch, bảng quản lý bộ nhớ, cấu trúc tiến trình, bộ đệm mạng, hệ thống tệp và một số trình điều khiển.

Đặc điểm thường gặp:

- Mã nhân chạy với mức đặc quyền cao khi CPU ở kernel mode.
- Có thể thực hiện các thao tác đặc quyền mà mã user mode không được phép.
- Có quyền điều phối tài nguyên và truy cập các giao diện phần cứng cần thiết.
- Phải kiểm tra chặt chẽ tham số và con trỏ đến từ user space vì dữ liệu đó có thể không hợp lệ hoặc bị thay đổi.
- Lỗi nghiêm trọng trong nhân có thể gây kernel panic, bugcheck hoặc làm toàn hệ thống dừng hoạt động.

Kernel space không nhất thiết là một vùng RAM vật lý riêng biệt. Đó là phần của mô hình địa chỉ ảo và cơ chế bảo vệ. Các trang vật lý chứa mã hoặc dữ liệu nhân có thể được ánh xạ vào không gian địa chỉ theo thiết kế của hệ điều hành và kiến trúc CPU.

### 3.3. Minh họa ranh giới

Một mô hình khái quát:

```text
+------------------------------------------------------+
|                 KHÔNG GIAN NGƯỜI DÙNG                |
|                                                      |
|  Tiến trình A          Tiến trình B                  |
|  +----------------+    +----------------+            |
|  | Ứng dụng       |    | Dịch vụ         |            |
|  | Thư viện       |    | Runtime         |            |
|  | Heap / Stack   |    | Heap / Stack   |            |
|  +----------------+    +----------------+            |
|             | system call / IPC / API                |
+-------------|----------------------------------------+
              | điểm vào được kiểm soát
+-------------v----------------------------------------+
|                  KHÔNG GIAN NHÂN                     |
|                                                      |
|  System call | Scheduler | Bộ nhớ | Hệ thống tệp     |
|  Mạng        | IPC       | Driver | Quản lý ngắt     |
|                                                      |
+--------------------------|---------------------------+
                           |
                           v
                    PHẦN CỨNG MÁY TÍNH
              CPU / RAM / Đĩa / Card mạng
```

Sơ đồ mô tả ranh giới logic. Các tiến trình có không gian địa chỉ riêng; nhân quản lý các vùng bộ nhớ được bảo vệ. Việc ánh xạ chính xác, cách bố trí địa chỉ và mức chia sẻ giữa các tiến trình phụ thuộc hệ điều hành, CPU và cấu hình bảo mật.

## 4. Chế độ người dùng và chế độ nhân

CPU thường cung cấp các mức đặc quyền. Trên nhiều kiến trúc, một số mức được biểu diễn bằng vòng đặc quyền hoặc trường trạng thái; hệ điều hành sử dụng các mức phù hợp để tách mã người dùng khỏi mã nhân.

### 4.1. User mode

Khi CPU thực thi mã ứng dụng thông thường, nó chạy ở user mode. Ở chế độ này, CPU ngăn mã thực hiện một số lệnh đặc quyền, thay đổi cấu hình quản lý bộ nhớ hoặc truy cập vùng nhớ không được cấp quyền. Nếu chương trình cố thực hiện thao tác bị cấm, CPU phát sinh ngoại lệ để hệ điều hành xử lý.

User mode giới hạn thiệt hại do lỗi ứng dụng. Ví dụ, nếu trình soạn thảo cố ghi vào vùng nhớ chỉ dành cho nhân, cơ chế bảo vệ bộ nhớ sẽ từ chối truy cập thay vì để ứng dụng tùy ý sửa dữ liệu hệ thống.

### 4.2. Kernel mode

Khi nhân xử lý system call, ngắt hoặc ngoại lệ, CPU có thể chuyển sang kernel mode qua một cơ chế vào nhân được cấu hình trước. Mã nhân có thể thực hiện các thao tác đặc quyền cần thiết để quản lý tài nguyên.

Kernel mode không có nghĩa là mọi mã trong hệ thống đều được tin cậy tuyệt đối. Nhân vẫn cần kiểm tra đầu vào, giới hạn quyền và xử lý lỗi. Các hệ thống hiện đại còn dùng những cơ chế như phân tách quyền, module, sandbox và driver isolation để giảm phạm vi ảnh hưởng của lỗi.

### 4.3. Phân biệt chế độ với không gian

| Khái niệm | Ý nghĩa | Câu hỏi trả lời |
|---|---|---|
| User space | Vùng địa chỉ và môi trường bộ nhớ của ứng dụng | Mã và dữ liệu người dùng được đặt ở đâu, được phép truy cập vùng nào? |
| Kernel space | Vùng địa chỉ và cấu trúc bộ nhớ được bảo vệ của nhân | Mã và dữ liệu nhân nằm ở đâu, vùng nào chỉ nhân được truy cập? |
| User mode | Mức đặc quyền hạn chế của CPU | CPU cho phép mã thực hiện những lệnh nào? |
| Kernel mode | Mức đặc quyền cao của CPU | CPU cho phép mã nhân thực hiện những thao tác đặc quyền nào? |

Hai cặp khái niệm thường đi cùng nhau: mã ứng dụng thường chạy ở user mode và dùng user space; mã nhân thường chạy ở kernel mode và truy cập kernel space. Tuy nhiên, đây là cách diễn đạt khái quát. Một tiến trình có thể chuyển giữa user mode và kernel mode trong cùng một luồng thực thi khi gọi system call hoặc khi xử lý ngắt. Một số thiết kế còn có mã đặc quyền chạy trong vùng địa chỉ hoặc môi trường riêng.

## 5. Lời gọi hệ thống: cách ứng dụng yêu cầu dịch vụ của nhân

**Lời gọi hệ thống (system call)** là giao diện có kiểm soát để chương trình yêu cầu nhân thực hiện dịch vụ đặc quyền. Các dịch vụ phổ biến gồm tạo tiến trình, đọc/ghi tệp, cấp phát ánh xạ bộ nhớ, giao tiếp mạng và đồng bộ.

Ứng dụng thường gọi hàm thư viện hoặc API cấp cao. Thư viện chuẩn bị tham số rồi thực hiện system call phù hợp. Khi CPU nhận lệnh chuyển vào nhân, nó chuyển sang kernel mode và đến một điểm vào được thiết lập trước.

### 5.1. Luồng xử lý một system call

Ví dụ ứng dụng muốn đọc dữ liệu từ tệp:

1. Ứng dụng gọi API thư viện, chẳng hạn `read(fd, buffer, count)`.
2. Thư viện đặt mã system call và tham số theo quy ước của kiến trúc.
3. CPU thực hiện lệnh vào nhân, chuyển sang kernel mode và chuyển điều khiển đến trình xử lý system call.
4. Nhân xác minh file descriptor, quyền truy cập, kích thước và vùng đệm đích.
5. Nhân yêu cầu hệ thống tệp hoặc trình điều khiển lấy dữ liệu; dữ liệu có thể có sẵn trong page cache hoặc phải đọc từ thiết bị.
6. Nhân trả số byte đã đọc hoặc mã lỗi; CPU trở về user mode và ứng dụng tiếp tục chạy.

```text
Ứng dụng (user mode)
       |
       | gọi API read()
       v
Thư viện / wrapper system call
       |
       | lệnh vào nhân
       v
CPU chuyển sang kernel mode
       |
       v
Trình xử lý system call
       |
       | kiểm tra tham số và quyền
       v
Hệ thống tệp / cache / driver / thiết bị
       |
       | kết quả hoặc mã lỗi
       v
Nhân trả kết quả
       |
       v
Ứng dụng tiếp tục (user mode)
```

### 5.2. Kiểm tra tham số và con trỏ từ user space

Nhân không thể tin rằng mọi tham số do ứng dụng gửi đều hợp lệ. Một con trỏ có thể trỏ đến địa chỉ không được ánh xạ, vùng nhớ chỉ đọc hoặc dữ liệu đã thay đổi. Vì vậy, nhân phải kiểm tra địa chỉ và quyền, sao chép dữ liệu vào vùng an toàn khi cần, giới hạn kích thước và xử lý trường hợp tiến trình thay đổi dữ liệu đồng thời.

Nếu bỏ qua các kiểm tra này, lỗi có thể dẫn đến đọc/ghi ngoài vùng cho phép, rò rỉ dữ liệu hoặc thực thi mã với đặc quyền nhân. Các lỗi như vậy thường có mức độ nghiêm trọng cao hơn lỗi thông thường trong một ứng dụng.

### 5.3. API không đồng nghĩa với system call

API là giao diện mà một thành phần cung cấp cho thành phần khác. Một API thư viện có thể thực hiện toàn bộ công việc trong user space mà không gọi nhân. Ví dụ, thao tác cộng số nguyên hoặc chuyển đổi chuỗi có thể chỉ chạy bằng các lệnh CPU thông thường.

Ngược lại, khi cần đọc tệp, tạo tiến trình hoặc gửi dữ liệu qua socket, thư viện thường cần gọi system call. Vì thế, một lời gọi hàm không nhất thiết là một lần chuyển vào nhân; và một system call có thể được bọc sau nhiều lớp thư viện.

## 6. Ngắt, ngoại lệ và chuyển chế độ

System call là một cách chủ động để ứng dụng yêu cầu dịch vụ. Nhân còn phải xử lý những sự kiện không xuất phát từ lời gọi trực tiếp của ứng dụng.

### 6.1. Ngắt (interrupt)

Ngắt thường là sự kiện bất đồng bộ được phát sinh bởi phần cứng hoặc bộ điều khiển ngắt. Ví dụ, bộ điều khiển thiết bị báo rằng thao tác đọc đĩa đã hoàn tất, card mạng nhận được dữ liệu hoặc bộ định thời phát sinh tick.

CPU tạm dừng luồng đang chạy tại một ranh giới kiến trúc phù hợp, lưu trạng thái cần thiết và chuyển tới trình xử lý ngắt. Nhân xử lý sự kiện, xác nhận hoặc lên lịch xử lý phần việc còn lại, rồi cho phép luồng trước đó hoặc một luồng khác tiếp tục.

### 6.2. Ngoại lệ (exception)

Ngoại lệ là sự kiện đồng bộ gắn với việc thực thi một lệnh. Ví dụ, chia cho 0, thực thi lệnh không hợp lệ hoặc truy cập trang chưa được ánh xạ có thể tạo ngoại lệ. Nhân xác định nguyên nhân và quyết định xử lý, chẳng hạn nạp trang từ bộ nhớ phụ, gửi tín hiệu cho tiến trình hoặc kết thúc tiến trình.

### 6.3. Chuyển chế độ không đồng nghĩa chuyển ngữ cảnh

Khi một luồng gọi system call, CPU có thể chuyển từ user mode sang kernel mode rồi trở về user mode mà vẫn là cùng luồng và cùng tiến trình. Đây là **chuyển chế độ (mode switch)**.

**Chuyển ngữ cảnh (context switch)** xảy ra khi CPU ngừng thực thi một luồng và khôi phục trạng thái của luồng khác. Chuyển ngữ cảnh thường cần lưu/khôi phục thêm trạng thái lập lịch và có thể thay đổi không gian địa chỉ đang hoạt động.

Hai thao tác có thể xảy ra cùng nhau. Ví dụ, system call đọc tệp phải chờ thiết bị; nhân chặn luồng gọi và lập lịch luồng khác. Khi đó có cả chuyển chế độ vào nhân lẫn chuyển ngữ cảnh. Nhưng một system call hoàn tất nhanh có thể không cần chuyển sang luồng khác.

## 7. Các kiểu kiến trúc nhân

Các hệ điều hành khác nhau về cách phân chia dịch vụ giữa kernel space và user space. Hai nhóm kiến trúc thường dùng để so sánh là nhân nguyên khối và vi nhân; nhiều hệ thống thực tế kết hợp đặc điểm của nhiều kiểu.

### 7.1. Nhân nguyên khối (monolithic kernel)

Trong kiến trúc nhân nguyên khối, nhiều dịch vụ cốt lõi như lập lịch, quản lý bộ nhớ, hệ thống tệp, mạng và trình điều khiển chạy trong không gian nhân.

**Ưu điểm:**

- Các thành phần có thể gọi trực tiếp nhau, giảm chi phí giao tiếp giữa các tiến trình.
- Hiệu năng tốt cho nhiều đường đi vào ra và xử lý hệ thống.
- Có thể tối ưu sâu giữa hệ thống tệp, mạng, bộ nhớ và trình điều khiển.

**Đánh đổi:**

- Nhiều mã chạy với đặc quyền cao; lỗi trong một driver có thể làm ảnh hưởng toàn nhân.
- Cơ sở mã lớn và các phụ thuộc nội bộ phức tạp.
- Việc kiểm tra và giới hạn quyền của thành phần cần được thiết kế cẩn thận.

Một số nhân nguyên khối hỗ trợ module có thể nạp và gỡ trong lúc hệ thống hoạt động. Khả năng module hóa giúp linh hoạt triển khai, nhưng module chạy trong kernel mode vẫn có quyền cao.

### 7.2. Vi nhân (microkernel)

Vi nhân giữ phần cốt lõi ở mức tối thiểu, thường gồm lập lịch, giao tiếp thông điệp, quản lý địa chỉ và một số cơ chế nền. Nhiều dịch vụ như hệ thống tệp, mạng hoặc driver có thể chạy thành tiến trình máy chủ trong user space.

**Ưu điểm:**

- Giảm lượng mã chạy với đặc quyền cao.
- Dịch vụ có thể được cô lập; lỗi của một dịch vụ không nhất thiết làm sập toàn bộ nhân.
- Có thể thay thế hoặc khởi động lại một số dịch vụ độc lập.

**Đánh đổi:**

- Giao tiếp thông điệp và chuyển đổi giữa các tiến trình có thể tăng chi phí.
- Thiết kế IPC, đồng bộ và quản lý dịch vụ phức tạp.
- Cần tối ưu đường đi thường xuyên để giữ hiệu năng.

### 7.3. Nhân lai và thiết kế mô-đun

Một số hệ điều hành thường được mô tả là sử dụng kiến trúc lai (hybrid) hoặc nhân mô-đun. Chúng giữ nhiều dịch vụ trong kernel để đạt hiệu năng, đồng thời tổ chức các subsystem và module theo ranh giới tương đối rõ. Tên gọi “lai” không có một định nghĩa thống nhất tuyệt đối; cần xem thành phần nào chạy trong kernel, thành phần nào chạy ở user space và cách chúng giao tiếp.

| Tiêu chí | Nhân nguyên khối | Vi nhân |
|---|---|---|
| Dịch vụ trong kernel | Nhiều dịch vụ cốt lõi và thường cả driver | Chỉ giữ cơ chế nền tối thiểu |
| Giao tiếp giữa dịch vụ | Thường gọi trực tiếp trong kernel | Thường qua IPC giữa các tiến trình |
| Cô lập lỗi dịch vụ | Thấp hơn nếu dịch vụ chạy chung đặc quyền | Có thể tốt hơn khi dịch vụ chạy ở user space |
| Chi phí giao tiếp | Thường thấp hơn trên đường đi nội bộ | Có thể cao hơn do IPC và chuyển tiến trình |
| Độ phức tạp | Nhân lớn, phụ thuộc nội bộ nhiều | Phân tán dịch vụ, cần quản lý IPC và trạng thái |

Không có một kiểu kiến trúc luôn tốt nhất. Lựa chọn phụ thuộc yêu cầu hiệu năng, độ tin cậy, khả năng bảo trì, phạm vi thiết bị và mô hình đe dọa.

## 8. Ví dụ thực tế: ứng dụng phát nhạc và thiết bị âm thanh

Giả sử người dùng mở trình phát nhạc, chọn một tệp âm thanh và phát qua loa. Các lớp phối hợp như sau:

1. **User space:** ứng dụng mở giao diện, giải mã định dạng âm thanh và chuẩn bị các khối mẫu âm thanh.
2. **System call và API:** ứng dụng mở tệp, đọc dữ liệu và yêu cầu dịch vụ âm thanh qua API hệ điều hành hoặc dịch vụ âm thanh.
3. **Kernel space:** nhân kiểm tra quyền truy cập, quản lý bộ đệm và phối hợp driver thiết bị theo kiến trúc của hệ điều hành.
4. **Ngắt và DMA:** driver có thể cấu hình thiết bị hoặc DMA để truyền dữ liệu; thiết bị phát ngắt khi hoàn tất một phần công việc hoặc cần thêm dữ liệu.
5. **Lập lịch:** nếu ứng dụng bị chặn chờ đọc dữ liệu, nhân có thể chạy tiến trình khác; khi dữ liệu sẵn sàng, luồng phát nhạc được đánh thức.
6. **Phần cứng:** bộ điều khiển âm thanh chuyển dữ liệu thành tín hiệu để loa phát âm thanh.

Ứng dụng không cần trực tiếp điều khiển thanh ghi của thiết bị. Ranh giới user/kernel giúp nhân kiểm tra quyền và điều phối truy cập, còn driver xử lý đặc điểm phần cứng.

Nếu driver gặp lỗi nghiêm trọng, tác động phụ thuộc kiến trúc. Driver chạy trong kernel có thể làm hỏng trạng thái nhân; dịch vụ driver chạy trong user space có thể được cô lập tốt hơn, dù vẫn có thể làm thiết bị hoặc ứng dụng mất chức năng.

## 9. Vì sao ranh giới user/kernel quan trọng đối với bảo mật và độ tin cậy?

Ranh giới đặc quyền là một trong những cơ chế nền tảng để bảo vệ hệ thống:

- **Giảm quyền của ứng dụng:** mã thông thường không thể trực tiếp thay đổi bảng trang, cấu hình ngắt hoặc truy cập thiết bị tùy ý.
- **Cô lập tiến trình:** lỗi bộ nhớ của một tiến trình thường bị giới hạn trong không gian địa chỉ của tiến trình đó.
- **Kiểm soát truy cập:** nhân có thể kiểm tra quyền tệp, thiết bị, socket và các đối tượng hệ thống.
- **Giảm phạm vi lỗi:** dịch vụ ở user space có thể được khởi động lại hoặc cô lập khi gặp lỗi, tùy kiến trúc.
- **Ghi nhận và kiểm soát hoạt động:** hệ điều hành có thể áp dụng chính sách, giới hạn tài nguyên và ghi log các sự kiện liên quan.

Tuy vậy, ranh giới này không loại bỏ mọi rủi ro. Lỗ hổng trong system call, driver hoặc nhân có thể cho phép mã độc leo thang đặc quyền. Ứng dụng user space vẫn có thể bị khai thác để đánh cắp dữ liệu mà chính nó có quyền đọc. Một dịch vụ đặc quyền ở user space cũng cần được giới hạn quyền và xác thực yêu cầu.

Một nguyên tắc quan trọng là **giảm thiểu đặc quyền (least privilege)**: mỗi thành phần chỉ nên có quyền cần thiết. Nhân càng nhỏ và các dịch vụ càng được phân quyền rõ ràng thì phạm vi ảnh hưởng của lỗi có thể càng dễ kiểm soát, dù kết quả còn phụ thuộc cách triển khai.

## 10. Những nhầm lẫn thường gặp

**“Kernel space là một vùng RAM vật lý riêng.”** Không nhất thiết. Kernel space là vùng địa chỉ được bảo vệ trong mô hình bộ nhớ; các trang vật lý được ánh xạ theo cách hệ điều hành và kiến trúc quy định.

**“Mỗi lần gọi hàm đều chuyển sang kernel mode.”** Không. Hàm thư viện có thể chạy hoàn toàn trong user space. Chỉ các yêu cầu cần dịch vụ nhân mới cần system call hoặc cơ chế vào nhân khác.

**“System call luôn gây chuyển ngữ cảnh.”** Không. Chuyển sang kernel mode và quay lại có thể diễn ra trên cùng luồng. Chuyển ngữ cảnh chỉ xảy ra nếu nhân quyết định chạy luồng khác, chẳng hạn luồng hiện tại phải chờ.

**“Mọi driver đều chạy trong kernel.”** Nhiều driver chạy trong kernel, nhưng một số kiến trúc hỗ trợ driver hoặc dịch vụ thiết bị ở user space để tăng khả năng cô lập.

**“Kernel mode có nghĩa mã chạy chắc chắn an toàn.”** Kernel mode cho phép thao tác đặc quyền, nhưng lỗi trong mã nhân có thể gây hậu quả lớn. Mã nhân cần kiểm tra đầu vào và tuân thủ quy tắc đồng bộ, quản lý bộ nhớ.

**“Ứng dụng ở user space không thể gây ảnh hưởng đến hệ thống.”** Ứng dụng vẫn có thể tiêu thụ CPU, RAM, dung lượng đĩa, mở nhiều kết nối hoặc khai thác lỗ hổng. Hệ điều hành cần giới hạn và quản lý tài nguyên để kiểm soát ảnh hưởng.

## 11. Kết nối với các chủ đề nền tảng hệ thống máy tính

Nhân hệ điều hành là điểm kết nối giữa nhiều cơ chế phần cứng và phần mềm:

- **CPU và ISA:** chế độ đặc quyền, lệnh system call, ngoại lệ và ngắt dựa trên các cơ chế kiến trúc của bộ xử lý.
- **Bộ nhớ:** MMU, bảng trang, địa chỉ ảo và bit quyền hỗ trợ tách không gian người dùng với không gian nhân.
- **Biên dịch và runtime:** mã ứng dụng, thư viện và runtime thường chạy trong user space rồi yêu cầu dịch vụ qua API hoặc system call.
- **Lưu trữ:** hệ thống tệp và driver biến thao tác đọc/ghi của ứng dụng thành yêu cầu tới thiết bị.
- **Mạng:** socket và ngăn xếp giao thức cho phép ứng dụng truyền dữ liệu; nhân quản lý bộ đệm, thiết bị và trạng thái kết nối tùy thiết kế.
- **Ảo hóa và container:** hypervisor hoặc nhân host cung cấp ranh giới cô lập và phân chia tài nguyên; container thường dùng chung nhân host nhưng có namespace, cgroup và cơ chế bảo mật để giới hạn môi trường tiến trình.
- **Hệ phân tán:** dịch vụ trên nhiều máy vẫn dựa vào tiến trình, socket, quyền truy cập và xử lý lỗi của từng hệ điều hành.

Khi phân tích một sự cố, hãy hỏi mã đang chạy ở user mode hay kernel mode; dữ liệu nằm trong không gian địa chỉ nào; thao tác có đi qua system call không; driver và nhân chịu trách nhiệm phần nào; và lỗi có thể vượt qua ranh giới cô lập nào. Những câu hỏi này giúp xác định nguyên nhân thuộc ứng dụng, giao diện hệ điều hành, nhân hay phần cứng.

