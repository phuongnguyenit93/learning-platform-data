# Vai trò của hệ điều hành: trừu tượng hóa, phân chia và bảo vệ tài nguyên

## 1. Hệ điều hành giải quyết vấn đề gì?

Một máy tính có nhiều tài nguyên phần cứng: bộ xử lý thực thi lệnh, RAM giữ dữ liệu đang được sử dụng, thiết bị lưu trữ giữ dữ liệu lâu dài, còn bàn phím, màn hình, card mạng và các thiết bị vào ra trao đổi dữ liệu với bên ngoài. Nhiều chương trình thường cần dùng các tài nguyên này cùng lúc. Nếu mỗi chương trình phải tự điều khiển từng loại phần cứng, phần mềm sẽ phụ thuộc chặt vào thiết bị cụ thể, khó phối hợp khi có nhiều chương trình chạy đồng thời và dễ làm hỏng dữ liệu hoặc ảnh hưởng lẫn nhau.

**Hệ điều hành (operating system, OS)** là phần mềm hệ thống quản lý tài nguyên máy tính và cung cấp môi trường để chương trình chạy. Phần lõi có quyền điều khiển phần cứng thường được gọi là **nhân hệ điều hành (kernel)**. Các tiện ích, dịch vụ nền và giao diện người dùng cũng thuộc môi trường hệ điều hành, nhưng không phải tất cả đều chạy trong nhân.

Có thể nhìn vai trò của hệ điều hành qua ba nhiệm vụ gắn bó với nhau:

1. **Trừu tượng hóa tài nguyên:** biến những chi tiết phần cứng phức tạp thành các khái niệm và giao diện dễ sử dụng, chẳng hạn tiến trình, không gian địa chỉ, tệp và socket.
2. **Phân chia tài nguyên:** quyết định chương trình nào được sử dụng CPU, bộ nhớ, thiết bị và dung lượng lưu trữ, vào thời điểm nào và với giới hạn nào.
3. **Bảo vệ tài nguyên:** kiểm soát quyền truy cập và cô lập các chương trình để lỗi hoặc hành vi trái phép ở một nơi ít ảnh hưởng đến nơi khác.

Ba nhiệm vụ này bổ trợ nhau. Trừu tượng hóa tạo ra cách sử dụng tài nguyên thống nhất; phân chia cho phép nhiều chương trình cùng hoạt động; bảo vệ đặt ra ranh giới để việc chia sẻ diễn ra an toàn.

## 2. Trừu tượng hóa: che giấu chi tiết phần cứng bằng giao diện thống nhất

Trừu tượng hóa không có nghĩa là phần cứng biến mất. Hệ điều hành cung cấp một mô hình dễ hiểu hơn, đồng thời chịu trách nhiệm chuyển yêu cầu của chương trình thành thao tác phù hợp với thiết bị thật.

| Tài nguyên vật lý | Trừu tượng do hệ điều hành cung cấp | Ý nghĩa với chương trình |
|---|---|---|
| CPU và trạng thái thực thi | Tiến trình và luồng (process, thread) | Chương trình có môi trường thực thi riêng; luồng là đơn vị được lập lịch chạy. |
| RAM và địa chỉ vật lý | Không gian địa chỉ ảo | Mỗi tiến trình làm việc với một không gian địa chỉ riêng, không cần tự chọn vị trí RAM vật lý. |
| Thiết bị lưu trữ và các khối dữ liệu | Tệp, thư mục và hệ thống tệp | Chương trình đọc, ghi dữ liệu bằng tên và đường dẫn thay vì tự quản lý từng khối đĩa. |
| Thiết bị vào ra khác nhau | Giao diện thiết bị, trình điều khiển và luồng vào ra | Nhiều thiết bị có thể được sử dụng qua các thao tác tương đối thống nhất. |
| Kết nối mạng và bộ đệm truyền nhận | Socket và giao diện mạng | Chương trình trao đổi dữ liệu qua các điểm cuối mạng mà không cần điều khiển trực tiếp card mạng. |

### 2.1. Tiến trình và luồng thay cho việc tự điều khiển CPU

CPU thực tế chỉ thực thi một số luồng lệnh tại mỗi lõi ở một thời điểm. Tuy nhiên, người dùng có thể mở trình duyệt, trình soạn thảo và trình phát nhạc rồi thấy chúng cùng hoạt động. Hệ điều hành tạo cảm giác đồng thời bằng cách lập lịch các luồng, chuyển CPU giữa chúng rất nhanh; trên máy nhiều lõi, một số luồng còn có thể thực thi song song thật sự.

**Tiến trình** là một môi trường thực thi đang chạy, thường có không gian địa chỉ và các tài nguyên được quản lý riêng. **Luồng** là một dòng thực thi bên trong tiến trình. Các luồng của cùng một tiến trình thường chia sẻ vùng nhớ và một số tài nguyên của tiến trình đó, trong khi các tiến trình khác nhau được cô lập bằng cơ chế bảo vệ bộ nhớ.

Nhờ trừu tượng này, chương trình có thể tạo luồng hoặc tiến trình theo giao diện hệ điều hành cung cấp mà không phải tự lưu và khôi phục toàn bộ trạng thái CPU.

### 2.2. Bộ nhớ ảo thay cho địa chỉ RAM vật lý

Chương trình thường sử dụng **địa chỉ ảo**. Phần cứng quản lý bộ nhớ (MMU), phối hợp với hệ điều hành và các bảng trang, ánh xạ địa chỉ ảo sang khung trang trong RAM. Vì mỗi tiến trình có không gian địa chỉ riêng, cùng một giá trị địa chỉ ảo ở hai tiến trình có thể trỏ đến hai vùng RAM vật lý khác nhau.

Cách làm này giúp chương trình không cần biết dữ liệu của mình nằm ở vị trí vật lý nào. Nó cũng hỗ trợ phân quyền đọc, ghi, thực thi cho từng vùng nhớ và cho phép hệ điều hành quản lý việc đưa trang dữ liệu vào RAM khi cần. Một số hệ thống có thể chuyển các trang ít được sử dụng sang vùng lưu trữ phụ; thao tác này có chi phí cao hơn truy cập RAM và không nên được xem là RAM có tốc độ tương đương.

### 2.3. Tệp và thư mục thay cho khối lưu trữ

Thiết bị lưu trữ thường đọc và ghi dữ liệu theo khối. Hệ thống tệp tổ chức các khối đó thành tệp và thư mục, quản lý tên, vị trí dữ liệu, siêu dữ liệu và quyền truy cập. Chương trình có thể yêu cầu mở, đọc, ghi hoặc đóng một tệp thông qua giao diện hệ điều hành.

Ví dụ, khi một ứng dụng mở **bao-cao.txt**, ứng dụng làm việc với tên tệp và một đối tượng định danh tệp do hệ điều hành trả về. Hệ thống tệp và trình điều khiển thiết bị xử lý các bước cần thiết để truy cập thiết bị lưu trữ. Ứng dụng không phải tự tìm khối vật lý chứa từng byte của tài liệu.

### 2.4. Trình điều khiển và giao diện vào ra

Mỗi thiết bị có thể có cách điều khiển riêng. **Trình điều khiển thiết bị (device driver)** chuyển các yêu cầu ở mức giao diện hệ điều hành thành thao tác phù hợp với phần cứng. Nhờ đó, ứng dụng thường làm việc với các giao diện chung thay vì chứa mã riêng cho mọi mẫu bàn phím, ổ đĩa hay card mạng.

Một yêu cầu vào ra có thể được xử lý đồng bộ hoặc bất đồng bộ. Với cách bất đồng bộ, chương trình có thể tiếp tục làm việc trong lúc thiết bị xử lý yêu cầu và nhận thông báo khi thao tác hoàn tất.

## 3. Phân chia tài nguyên: nhiều chương trình cùng sử dụng máy tính

Trên một máy tính đa nhiệm, nhiều tiến trình cùng cần CPU, RAM, lưu trữ và thiết bị. Hệ điều hành theo dõi trạng thái sử dụng, chọn cách cấp phát và thu hồi tài nguyên. Chính sách phân chia phải cân bằng các mục tiêu như độ phản hồi, thông lượng, công bằng, mức ưu tiên và giới hạn tài nguyên.

### 3.1. Phân chia thời gian CPU

Bộ lập lịch CPU (CPU scheduler) chọn một luồng đang sẵn sàng để chạy. Khi luồng bị chặn vì chờ vào ra, hết lát thời gian hoặc bị một luồng ưu tiên cao hơn thay thế, hệ điều hành có thể chuyển CPU sang luồng khác. Việc lưu trạng thái luồng hiện tại và khôi phục trạng thái luồng tiếp theo được gọi là **chuyển ngữ cảnh (context switch)**.

Ví dụ, trình phát nhạc cần được đánh thức định kỳ để xử lý âm thanh, trong khi một tác vụ sao lưu có thể chạy nền. Bộ lập lịch có thể phân phối thời gian CPU để giao diện vẫn phản hồi và tác vụ nền vẫn tiến triển. Cách phân phối cụ thể phụ thuộc chính sách lập lịch và cấu hình hệ thống; không có một chính sách tối ưu cho mọi loại tải công việc.

### 3.2. Phân chia bộ nhớ

Hệ điều hành cấp phát vùng nhớ cho tiến trình, theo dõi trang đang ở RAM và thiết lập ánh xạ địa chỉ. Khi RAM chịu áp lực, hệ thống có thể thu hồi bộ nhớ đệm, yêu cầu tiến trình giải phóng bộ nhớ hoặc chuyển một số trang ít dùng sang lưu trữ phụ, tùy thiết kế và cấu hình.

Ứng dụng cũng có thể đặt giới hạn bộ nhớ. Khi một tiến trình vượt giới hạn hoặc không thể cấp phát thêm, yêu cầu cấp phát có thể thất bại; hệ điều hành đôi khi phải kết thúc tiến trình để bảo vệ sự ổn định chung. Vì vậy, cấp phát bộ nhớ là một quyết định quản lý tài nguyên, không phải lời hứa rằng mọi yêu cầu của ứng dụng đều được đáp ứng.

### 3.3. Phân chia thiết bị và hoạt động vào ra

Nhiều tiến trình có thể cùng gửi yêu cầu đến một thiết bị. Hệ điều hành và trình điều khiển xếp hàng, điều phối thứ tự hoặc ghép các yêu cầu khi phù hợp. Chẳng hạn, nhiều ứng dụng có thể gửi tài liệu đến cùng một máy in; dịch vụ in quản lý hàng đợi để các lệnh không ghi đè lên nhau.

Với thiết bị lưu trữ, hệ điều hành còn quản lý bộ đệm và bộ nhớ đệm để giảm số lần truy cập thiết bị. Với mạng, hệ điều hành quản lý bộ đệm gửi và nhận, socket cùng các giới hạn tài nguyên liên quan.

### 3.4. Mục tiêu và đánh đổi khi cấp phát

| Mục tiêu | Câu hỏi hệ điều hành cần cân nhắc | Đánh đổi thường gặp |
|---|---|---|
| Công bằng | Các tiến trình có cơ hội sử dụng tài nguyên hợp lý không? | Chia đều có thể làm giảm ưu tiên của tác vụ quan trọng. |
| Độ phản hồi | Ứng dụng tương tác có phản hồi nhanh không? | Ưu tiên tác vụ tương tác có thể khiến tác vụ nền chờ lâu hơn. |
| Thông lượng | Có hoàn thành được nhiều công việc trong một khoảng thời gian không? | Tối đa hóa thông lượng đôi khi làm tăng thời gian chờ của một yêu cầu riêng lẻ. |
| Đáp ứng thời hạn | Tác vụ thời gian thực có hoàn thành trước hạn không? | Cần dành tài nguyên và kiểm soát tải để bảo đảm thời hạn. |
| Giới hạn sử dụng | Một tiến trình có chiếm quá nhiều tài nguyên không? | Giới hạn quá chặt có thể làm ứng dụng thiếu tài nguyên để hoạt động tốt. |

Do đó, phân chia tài nguyên luôn gắn với mục tiêu của hệ thống. Máy chủ xử lý nhiều yêu cầu, máy tính cá nhân và hệ thống điều khiển thời gian thực có thể cần những chính sách khác nhau.

## 4. Bảo vệ tài nguyên: giới hạn quyền và cô lập lỗi

Chia sẻ tài nguyên mà không có bảo vệ sẽ khiến một chương trình có thể đọc dữ liệu riêng tư, sửa mã của chương trình khác hoặc điều khiển thiết bị ngoài quyền hạn. Hệ điều hành thiết lập ranh giới quyền truy cập ở nhiều mức.

### 4.1. Chế độ người dùng và chế độ nhân

CPU thường hỗ trợ các mức đặc quyền. Ở **chế độ người dùng (user mode)**, chương trình thông thường chỉ được thực hiện những thao tác mà quyền hiện tại cho phép. Ở **chế độ nhân (kernel mode)**, mã nhân có quyền thực hiện các thao tác quản lý phần cứng và tài nguyên đặc quyền.

Khi ứng dụng cần dịch vụ được bảo vệ, nó gọi **lời gọi hệ thống (system call)**. CPU chuyển sang chế độ đặc quyền qua một điểm vào được kiểm soát; nhân kiểm tra tham số và quyền, thực hiện yêu cầu hoặc trả về lỗi, rồi chuyển kết quả cho chương trình. Lời gọi hệ thống là ranh giới quan trọng giữa ứng dụng và phần quản lý tài nguyên có đặc quyền.

    Ứng dụng ở user mode
            |
            | system call (ví dụ: mở tệp)
            v
    Nhân hệ điều hành ở kernel mode
            |
            | kiểm tra quyền, xử lý yêu cầu
            v
    Hệ thống tệp / trình điều khiển / thiết bị
            |
            | kết quả hoặc mã lỗi
            v
    Ứng dụng tiếp tục ở user mode

### 4.2. Cô lập bộ nhớ và tiến trình

Các ánh xạ bộ nhớ và bit quyền do phần cứng hỗ trợ giúp một tiến trình không thể tùy ý truy cập vùng nhớ của tiến trình khác. Nếu chương trình truy cập địa chỉ không hợp lệ hoặc thực hiện thao tác bị cấm, CPU phát sinh ngoại lệ để hệ điều hành xử lý, thường bằng cách báo lỗi hoặc kết thúc tiến trình vi phạm.

Cô lập tiến trình làm giảm phạm vi ảnh hưởng của lỗi. Ví dụ, một lỗi truy cập bộ nhớ trong trình phát nhạc thường không được phép ghi trực tiếp lên vùng nhớ riêng của trình soạn thảo văn bản. Tuy nhiên, các tiến trình vẫn có thể trao đổi dữ liệu qua những cơ chế liên lạc liên tiến trình (IPC) được hệ điều hành cung cấp và kiểm soát.

### 4.3. Quyền truy cập tệp và thiết bị

Hệ điều hành có thể gắn quyền đọc, ghi, thực thi hoặc các quyền chi tiết hơn với tệp và thư mục. Khi ứng dụng yêu cầu mở tệp, hệ điều hành kiểm tra danh tính và quyền hiệu lực của tiến trình. Quyền thiết bị cũng được kiểm soát để chương trình không thể tùy tiện truy cập phần cứng nhạy cảm.

Hai khái niệm cần phân biệt:

- **Xác thực (authentication):** xác định người dùng hoặc thành phần đang yêu cầu truy cập là ai.
- **Ủy quyền (authorization):** quyết định danh tính đó được phép thực hiện hành động nào trên tài nguyên cụ thể.

Đăng nhập thành công không đồng nghĩa người dùng có quyền đọc mọi tệp hoặc thay đổi mọi cấu hình. Hệ điều hành kết hợp tài khoản, nhóm, quyền tệp, chính sách bảo mật và các cơ chế khác để đưa ra quyết định truy cập.

### 4.4. Nguyên tắc đặc quyền tối thiểu

Một nguyên tắc thiết kế phổ biến là **đặc quyền tối thiểu (least privilege)**: mỗi tiến trình hoặc người dùng chỉ nên có những quyền cần thiết để hoàn thành nhiệm vụ. Nếu một ứng dụng chỉ cần đọc một tệp, không nên cấp cho nó quyền quản trị toàn hệ thống. Giới hạn quyền giúp giảm hậu quả khi ứng dụng có lỗi hoặc bị khai thác.

Bảo vệ của hệ điều hành là một lớp trong kiến trúc an toàn tổng thể. Cấu hình sai, lỗ hổng trong nhân hoặc trình điều khiển, mật khẩu yếu và phần mềm độc hại vẫn có thể làm suy giảm an toàn. Vì vậy, hệ điều hành cần được cập nhật và cấu hình phù hợp; ứng dụng cũng phải tự kiểm tra dữ liệu đầu vào và quản lý quyền của mình đúng cách.

## 5. Ba vai trò phối hợp trong một tình huống thực tế

Giả sử người dùng mở trình duyệt, soạn thảo tài liệu và chạy một tác vụ sao lưu trong nền. Các chương trình cùng hoạt động nhờ ba vai trò của hệ điều hành:

1. **Trừu tượng hóa:** mỗi ứng dụng chạy trong tiến trình riêng, dùng không gian địa chỉ ảo; tài liệu được truy cập qua tệp; trình duyệt trao đổi dữ liệu mạng qua socket.
2. **Phân chia:** bộ lập lịch phân phối thời gian CPU cho các luồng; hệ thống quản lý RAM cho từng tiến trình; yêu cầu đọc ghi được xếp hàng và điều phối trên thiết bị lưu trữ.
3. **Bảo vệ:** không gian địa chỉ hạn chế việc ứng dụng đọc hoặc sửa bộ nhớ của nhau; quyền tệp kiểm soát dữ liệu mà tiến trình được phép mở; chế độ người dùng ngăn ứng dụng thông thường trực tiếp thực hiện thao tác đặc quyền.

Nếu tác vụ sao lưu sử dụng quá nhiều CPU hoặc đọc ghi quá nhiều dữ liệu, hệ điều hành có thể điều chỉnh lịch chạy và hàng đợi để các ứng dụng tương tác tiếp tục hoạt động. Nếu trình duyệt gặp lỗi, cơ chế cô lập giúp hạn chế khả năng lỗi đó làm hỏng trực tiếp bộ nhớ của trình soạn thảo. Nếu trình duyệt yêu cầu đọc một tệp mà nó không có quyền, hệ điều hành có thể từ chối yêu cầu.

Tình huống này cho thấy ba vai trò diễn ra đồng thời trong mỗi hoạt động thường ngày, chứ không phải ba giai đoạn tách biệt.

## 6. Khi thiếu các vai trò này, điều gì xảy ra?

- **Thiếu trừu tượng hóa:** mỗi ứng dụng phải biết chi tiết từng thiết bị và tự xử lý khác biệt giữa các phần cứng. Phần mềm khó chuyển sang máy khác và chi phí phát triển tăng cao.
- **Thiếu phân chia:** các chương trình tranh chấp CPU, bộ nhớ và thiết bị. Một chương trình có thể chiếm dụng tài nguyên khiến những chương trình khác không thể tiến triển.
- **Thiếu bảo vệ:** một lỗi hoặc chương trình có hành vi xấu có thể truy cập dữ liệu, sửa trạng thái hay chiếm quyền điều khiển của chương trình khác và của hệ thống.

Trong thực tế, mức độ trừu tượng, chính sách phân chia và cơ chế bảo vệ khác nhau giữa các hệ điều hành. Hệ điều hành nhúng tối giản có thể cung cấp ít dịch vụ hơn hệ điều hành máy chủ đa người dùng, nhưng vẫn phải giải quyết những vấn đề phù hợp với thiết bị và mục đích sử dụng.

## 7. Những điểm cần phân biệt

| Khái niệm | Trả lời câu hỏi |
|---|---|
| Trừu tượng hóa | Chương trình nhìn thấy và sử dụng tài nguyên qua giao diện nào? |
| Phân chia tài nguyên | Ai được dùng tài nguyên, trong bao lâu hoặc với giới hạn nào? |
| Bảo vệ tài nguyên | Ai được phép truy cập hoặc thay đổi tài nguyên đó? |
| Nhân hệ điều hành | Thành phần đặc quyền cốt lõi thực hiện quản lý tài nguyên và cung cấp dịch vụ hệ thống là gì? |
| Giao diện người dùng | Người dùng tương tác với hệ thống qua cửa sổ, dòng lệnh hoặc phương thức nào? |

Giao diện đồ họa là phần người dùng dễ nhìn thấy, nhưng không đại diện cho toàn bộ hệ điều hành. Một hệ thống có thể không có giao diện đồ họa mà vẫn quản lý tiến trình, bộ nhớ, tệp, thiết bị và quyền truy cập đầy đủ.

Khi phân tích một vấn đề hệ thống, hãy thử đặt ba câu hỏi: chương trình đang sử dụng trừu tượng nào; tài nguyên được cấp phát và điều phối ra sao; cơ chế nào giới hạn quyền truy cập? Ba câu hỏi này giúp xác định vấn đề nằm ở giao diện sử dụng, tranh chấp tài nguyên hay ranh giới bảo vệ.

