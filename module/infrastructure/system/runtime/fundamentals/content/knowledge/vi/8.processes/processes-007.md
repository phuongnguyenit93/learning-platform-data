# Giao tiếp giữa tiến trình bằng kênh dữ liệu hoặc bộ nhớ chia sẻ

Khi một phần mềm được chia thành nhiều tiến trình, các tiến trình thường cần trao đổi dữ liệu và phối hợp công việc. Một tiến trình có thể gửi yêu cầu cho tiến trình khác, nhận kết quả, thông báo sự kiện hoặc cùng truy cập một vùng dữ liệu. Các cơ chế đó được gọi chung là **giao tiếp liên tiến trình (IPC — Inter-Process Communication)**.

Hai nhóm cách tổ chức phổ biến là **trao đổi dữ liệu qua kênh giao tiếp** và **chia sẻ một vùng bộ nhớ**. Kênh giao tiếp thường chuyển dữ liệu qua một giao diện gửi/nhận; bộ nhớ chia sẻ cho phép nhiều tiến trình truy cập cùng vùng dữ liệu, nhưng cần cơ chế đồng bộ để tránh đọc/ghi không nhất quán.

Bài học thuộc chương **Tiến trình** của **RUNTIME_FUNDAMENTALS**. Runtime trong bài là runtime của chương trình và phần mềm nói chung, không gắn riêng với một ngôn ngữ lập trình. Các API minh họa có thể khác nhau giữa hệ điều hành; điều cần hiểu là mô hình trao đổi, quyền sở hữu dữ liệu, đồng bộ và cách xử lý lỗi.

## 1. Vì sao các tiến trình cần giao tiếp?

Trên hệ điều hành có quản lý tiến trình, mỗi tiến trình thường có không gian địa chỉ ảo riêng. Cơ chế cô lập này giúp hạn chế việc một tiến trình đọc hoặc ghi trực tiếp bộ nhớ riêng của tiến trình khác. Đổi lại, nếu chúng cần phối hợp, hệ thống phải cung cấp một cách trao đổi có kiểm soát.

Các tình huống thường gặp:

- Một tiến trình giao diện gửi yêu cầu cho tiến trình xử lý nền.
- Một dịch vụ nhận dữ liệu rồi chuyển công việc tới worker.
- Nhiều thành phần cùng đọc một bộ nhớ đệm hoặc bảng trạng thái.
- Một tiến trình điều khiển khởi chạy tiến trình con và thu kết quả.
- Một chương trình tách phần xử lý nhạy cảm vào tiến trình riêng để giới hạn quyền.
- Các dịch vụ trên cùng máy hoặc trên những máy khác nhau trao đổi thông điệp.

IPC giúp các thành phần **tách biệt về vòng đời hoặc quyền thực thi** nhưng vẫn phối hợp được. Việc tách thành nhiều tiến trình cũng có chi phí: truyền dữ liệu, đồng bộ, quản lý kết nối, xử lý tiến trình chết và quan sát trạng thái phức tạp hơn.

## 2. Hai mô hình cơ bản: gửi dữ liệu qua kênh và chia sẻ bộ nhớ

### 2.1. Kênh dữ liệu (message/data channel)

Với mô hình kênh, một tiến trình ghi hoặc gửi dữ liệu vào một cơ chế giao tiếp; tiến trình khác đọc hoặc nhận dữ liệu từ cơ chế đó. Hệ thống có thể sao chép dữ liệu, quản lý buffer, lưu thông điệp trong hàng đợi hoặc chuyển dữ liệu qua socket.

Đặc điểm:

- Hai bên giao tiếp qua giao diện gửi/nhận hoặc đọc/ghi.
- Kênh có thể có một chiều hoặc hai chiều.
- Dữ liệu có thể được tổ chức thành luồng byte, bản ghi hoặc thông điệp riêng biệt.
- Cơ chế có thể nằm trong kernel, thư viện hệ thống, broker hoặc chương trình trung gian.
- Việc nhận dữ liệu thường tạo ra một bản sao hoặc vùng đệm riêng ở phía nhận, nhưng chi tiết phụ thuộc cơ chế.

### 2.2. Bộ nhớ chia sẻ (shared memory)

Với mô hình bộ nhớ chia sẻ, hệ điều hành hoặc nền tảng tạo một vùng nhớ có thể được ánh xạ vào không gian địa chỉ của nhiều tiến trình. Các tiến trình đọc và ghi vùng đó theo một giao thức chung.

Đặc điểm:

- Dữ liệu có thể được truy cập trực tiếp qua vùng nhớ đã ánh xạ, tránh phải gửi lại toàn bộ payload qua một kênh cho mỗi lần truy cập.
- Các tiến trình phải thống nhất bố cục dữ liệu, cách đánh dấu trạng thái và quy tắc quyền sở hữu.
- Cần đồng bộ để tránh đọc dữ liệu đang được ghi hoặc ghi đè trạng thái của nhau.
- Vòng đời vùng nhớ có thể độc lập với một tiến trình; phải xác định ai tạo, ai mở, ai đóng và khi nào hủy.

### 2.3. Sơ đồ so sánh

```mermaid
flowchart LR
    subgraph CH["Trao đổi qua kênh"]
        A1["Tiến trình A"] -->|"Gửi dữ liệu"| Q["Kênh / buffer / hàng đợi"]
        Q -->|"Nhận dữ liệu"| B1["Tiến trình B"]
    end
    subgraph SH["Bộ nhớ chia sẻ"]
        A2["Tiến trình A"] <-->|"Đọc / ghi theo giao thức"| M["Vùng nhớ dùng chung"]
        B2["Tiến trình B"] <-->|"Đọc / ghi theo giao thức"| M
        S["Cơ chế đồng bộ"] -.-> M
    end
```

Không có mô hình nào luôn tốt hơn. Kênh dữ liệu thường giúp đóng gói ranh giới giao tiếp rõ ràng; shared memory có thể hiệu quả với lượng dữ liệu lớn hoặc truy cập thường xuyên, nhưng đòi hỏi giao thức đồng bộ và quản lý vòng đời cẩn thận hơn.

## 3. Những loại kênh giao tiếp phổ biến

| Cơ chế | Mô hình dữ liệu | Phạm vi thường gặp | Điểm mạnh | Điều cần chú ý |
| --- | --- | --- | --- | --- |
| **Pipe vô danh** (*anonymous pipe*) | Luồng byte theo thứ tự | Thường giữa tiến trình có quan hệ cha/con hoặc được chuyển handle | Đơn giản, phù hợp pipeline | Thường có cấu trúc một chiều; cần tự định khung thông điệp nếu dữ liệu có bản ghi |
| **Named pipe / FIFO** | Luồng byte hoặc cơ chế pipe theo nền tảng | Có thể giữa các tiến trình không có quan hệ cha/con trên cùng máy | Có tên/điểm truy cập để các tiến trình độc lập kết nối | Quyền truy cập, cách mở và hành vi khi đầu kia đóng phụ thuộc OS |
| **Message queue** | Thông điệp có ranh giới | Thường trên cùng máy, một số hệ thống hỗ trợ phạm vi rộng hơn | Giữ ranh giới thông điệp, có thể hỗ trợ hàng đợi và ưu tiên | Giới hạn kích thước, dung lượng, thứ tự và chính sách đầy hàng đợi |
| **Local socket** | Luồng byte hoặc datagram | Giữa tiến trình trên cùng máy | Giao diện giao tiếp linh hoạt, có thể hỗ trợ hai chiều | Cần quản lý kết nối, quyền, timeout và giao thức dữ liệu |
| **Network socket** | Luồng byte hoặc datagram qua mạng | Cùng máy hoặc khác máy | Mở rộng sang hệ thống phân tán | Lỗi mạng, độ trễ, mất kết nối, xác thực và mã hóa |
| **Signal / notification** | Thông báo sự kiện nhỏ | Thường trong phạm vi OS hoặc tiến trình | Báo sự kiện hoặc yêu cầu điều khiển | Không phù hợp truyền payload lớn; cần xử lý tín hiệu đúng quy tắc |

### 3.1. Pipe và FIFO

Pipe thường cung cấp một luồng byte. Bên ghi đưa byte vào; bên đọc lấy byte ra theo thứ tự mà cơ chế đảm bảo. Pipe không nhất thiết biết dữ liệu đó là một thông điệp nghiệp vụ.

Ví dụ, tiến trình A gửi:

```text
ORDER 1001\n
ORDER 1002\n
```

Tiến trình B phải tự xác định ranh giới dòng hoặc định dạng bản ghi. Một lần đọc có thể nhận một phần thông điệp, một thông điệp hoặc nhiều thông điệp cùng lúc; chương trình không được giả định mỗi lần đọc tương ứng đúng một lần ghi.

Khi không còn đầu ghi, hành vi đầu đọc (ví dụ trả EOF) tùy loại pipe và nền tảng. Nếu một tiến trình giữ handle đầu ghi mở ngoài dự kiến, tiến trình đọc có thể chờ mãi mà không nhận được EOF. Do đó, **đóng các đầu pipe không dùng đến** là một phần quan trọng của quản lý vòng đời.

### 3.2. Message queue

Message queue giữ các đơn vị thông điệp riêng. Bên gửi đặt một thông điệp vào hàng đợi; bên nhận lấy một thông điệp theo chính sách của hệ thống.

Ưu điểm là ranh giới dữ liệu rõ ràng, có thể phân loại theo loại hoặc ưu tiên, và tách thời điểm gửi khỏi thời điểm nhận. Tuy nhiên, hàng đợi có giới hạn. Khi đầy, thao tác gửi có thể chặn, thất bại hoặc yêu cầu xử lý theo chính sách cụ thể.

Hàng đợi không tự giải quyết mọi vấn đề nghiệp vụ: thông điệp có thể được nhận nhưng tiến trình chết trước khi xử lý xong; nếu hệ thống hỗ trợ xác nhận và giao lại, ứng dụng vẫn cần thiết kế xử lý lặp an toàn.

### 3.3. Socket

Socket là điểm cuối giao tiếp được hệ điều hành hoặc môi trường cung cấp. Local socket có thể cho các tiến trình trên cùng máy trao đổi mà không đi qua mạng vật lý; network socket cho phép giao tiếp qua giao thức mạng.

Với socket kiểu stream, bên gửi và bên nhận thấy một luồng byte; ranh giới lần gửi không được bảo toàn như một thông điệp riêng. Ứng dụng cần giao thức framing, ví dụ độ dài payload, delimiter hoặc định dạng khung. Với datagram, mỗi gói có ranh giới riêng nhưng có thể có giới hạn kích thước và đặc tính mất/giao trùng tùy giao thức.

Giao tiếp qua socket cần xử lý các tình huống như kết nối bị từ chối, peer đóng kết nối, timeout, dữ liệu đến từng phần, lỗi gửi/nhận và xác thực đầu bên kia.

## 4. Shared memory: chia sẻ dữ liệu trực tiếp

Shared memory thường được dùng khi các tiến trình cần truy cập một vùng dữ liệu lớn hoặc cập nhật trạng thái thường xuyên. Thay vì chuyển từng payload qua message channel, cả hai ánh xạ cùng một vùng nhớ và sử dụng offset hoặc cấu trúc dữ liệu đã thống nhất.

### 4.1. Cách hoạt động khái quát

1. Một tiến trình hoặc thành phần quản lý tạo vùng nhớ dùng chung với kích thước và quyền phù hợp.
2. Các tiến trình được phép mở hoặc nhận handle tới vùng nhớ đó.
3. Mỗi tiến trình ánh xạ vùng nhớ vào không gian địa chỉ của mình; địa chỉ ảo có thể khác nhau giữa các tiến trình.
4. Các tiến trình truy cập dữ liệu qua offset tương đối hoặc cấu trúc tương thích.
5. Đồng bộ được dùng để công bố dữ liệu mới, bảo vệ vùng cập nhật và phối hợp quyền đọc/ghi.
6. Khi không còn cần thiết, vùng nhớ được tháo ánh xạ và hủy theo quy tắc sở hữu.

### 4.2. Cùng một vùng vật lý, địa chỉ ảo có thể khác

Giả sử vùng shared memory có offset dữ liệu là `0x100`. Tiến trình A ánh xạ vùng tại địa chỉ ảo `0x50000000`, còn tiến trình B ánh xạ cùng vùng tại `0x70000000`.

| Tiến trình | Base ánh xạ ảo | Offset | Địa chỉ ảo để truy cập |
| --- | --- | --- | --- |
| A | `0x50000000` | `0x100` | `0x50000100` |
| B | `0x70000000` | `0x100` | `0x70000100` |

Hai tiến trình truy cập **cùng vị trí logic trong vùng chia sẻ**, dù địa chỉ ảo khác nhau. Vì vậy, không nên lưu một con trỏ ảo tuyệt đối của tiến trình A vào shared memory rồi giả định tiến trình B có thể dùng nguyên giá trị đó. Thay vào đó, thường lưu offset tương đối từ đầu vùng và để mỗi tiến trình tính địa chỉ ảo của riêng mình.

Đây là nguyên tắc quan trọng trong thiết kế cấu trúc dữ liệu shared memory có thể ánh xạ tại các base khác nhau.

### 4.3. Bố cục dữ liệu phải có hợp đồng chung

Các tiến trình cùng truy cập một vùng nhớ phải thống nhất:

- Phiên bản và kích thước cấu trúc dữ liệu.
- Căn chỉnh và cách biểu diễn số nguyên, byte order nếu có trao đổi giữa kiến trúc khác nhau.
- Cách biểu diễn chuỗi và payload có độ dài thay đổi.
- Cách lưu offset thay vì con trỏ tiến trình nếu địa chỉ ánh xạ khác nhau.
- Trạng thái của slot/buffer: rỗng, đang ghi, sẵn sàng, đang đọc, đã tiêu thụ.
- Cách xử lý khi tiến trình chết trong lúc cập nhật.

Không nên giả định mọi kiểu dữ liệu hoặc đối tượng runtime đều có thể đặt trực tiếp vào shared memory. Một đối tượng chứa con trỏ tới heap riêng, handle nội bộ hoặc trạng thái khóa không tương thích có thể không dùng được từ tiến trình khác.

## 5. Đồng bộ: điều kiện để dữ liệu được nhìn thấy đúng

Kênh giao tiếp thường đóng gói việc gửi/nhận qua lời gọi hệ thống hoặc thư viện. Shared memory cho phép các tiến trình cùng đọc/ghi vùng nhớ, nhưng **việc cùng nhìn thấy một vùng dữ liệu không tự bảo đảm thao tác an toàn**.

### 5.1. Race condition

Giả sử A cập nhật hai trường:

```text
balance = 100
version = 8
```

Trong lúc A đang cập nhật, B đọc được `balance = 100` nhưng `version = 7`. B đã quan sát một trạng thái trung gian không hợp lệ theo giao thức của ứng dụng. Đây là một dạng race condition do thiếu quy tắc đồng bộ hoặc công bố dữ liệu.

### 5.2. Mutex và semaphore

- **Mutex** bảo vệ vùng tới hạn: tại một thời điểm chỉ chủ sở hữu khóa được vào vùng được bảo vệ, theo quy tắc của primitive.
- **Semaphore** biểu diễn số lượng quyền truy cập hoặc số lượng sự kiện/tài nguyên có sẵn; có thể dùng để đánh thức bên nhận khi có dữ liệu.
- **Condition variable / event** cho phép tiến trình chờ đến khi một điều kiện thay đổi, thường kết hợp mutex hoặc cơ chế đồng bộ phù hợp.
- **Atomic operation** cung cấp thao tác đọc/ghi/cập nhật không bị chia cắt theo bảo đảm của nền tảng; cần chọn memory ordering đúng khi dùng để đồng bộ dữ liệu.

Các primitive liên tiến trình phải được cấu hình và triển khai để dùng được giữa tiến trình, không phải mọi mutex thông thường đều mặc nhiên chia sẻ được giữa nhiều tiến trình. Một khóa chỉ tồn tại trong bộ nhớ riêng của một tiến trình không thể tự bảo vệ vùng nhớ chung cho tiến trình khác.

### 5.3. Ví dụ producer-consumer với shared memory

Một vùng nhớ có thể chứa ring buffer gồm nhiều slot. Producer ghi payload vào slot chưa dùng, rồi công bố slot ở trạng thái sẵn sàng. Consumer đợi tín hiệu, đọc slot đã công bố và đánh dấu slot đã tiêu thụ.

```mermaid
sequenceDiagram
    participant P as Producer (tiến trình A)
    participant M as Shared ring buffer
    participant C as Consumer (tiến trình B)
    P->>M: Kiểm tra slot trống theo khóa/atomic
    P->>M: Ghi payload vào slot
    P->>M: Công bố trạng thái READY
    P-->>C: Báo có dữ liệu (semaphore/event)
    C->>M: Chờ và kiểm tra slot READY
    C->>M: Đọc payload
    C->>M: Đánh dấu slot FREE
    C-->>P: Báo có chỗ trống
```

Thứ tự quan trọng là **ghi dữ liệu trước, sau đó mới công bố trạng thái sẵn sàng** theo cơ chế đồng bộ bảo đảm thứ tự nhìn thấy. Nếu consumer thấy cờ READY trước khi payload được công bố đầy đủ, nó có thể đọc dữ liệu cũ hoặc dở dang.

## 6. So sánh kênh dữ liệu và shared memory

| Tiêu chí | Kênh dữ liệu | Shared memory |
| --- | --- | --- |
| Mô hình | Gửi/nhận hoặc đọc/ghi qua điểm giao tiếp | Nhiều tiến trình truy cập cùng vùng nhớ |
| Ranh giới dữ liệu | Có thể là luồng byte hoặc thông điệp riêng, tùy cơ chế | Do cấu trúc và giao thức vùng nhớ định nghĩa |
| Sao chép dữ liệu | Thường có sao chép hoặc buffer trung gian; một số cơ chế tối ưu có thể giảm sao chép | Có thể tránh sao chép payload giữa tiến trình sau khi ánh xạ |
| Đồng bộ | Thường được tích hợp một phần trong send/receive, nhưng vẫn cần giao thức ứng dụng | Ứng dụng phải thiết kế đồng bộ rõ ràng |
| Hiệu năng | Phụ thuộc kích thước thông điệp, syscall, buffer và tải | Có thể hiệu quả với dữ liệu lớn/tần suất cao; đồng bộ và cache contention có thể tốn kém |
| Cô lập | Ranh giới gửi/nhận giúp đóng gói dữ liệu | Tiến trình có quyền truy cập có thể làm hỏng vùng dữ liệu chung |
| Khả năng quan sát | Dễ ghi nhận thông điệp, số lượng và lỗi gửi/nhận | Cần công cụ/metadata riêng để quan sát trạng thái buffer |
| Vòng đời | Có endpoint, kết nối, queue hoặc pipe cần quản lý | Có vùng nhớ, handle, mapping và khóa cần quản lý |
| Phù hợp | Giao tiếp theo yêu cầu/sự kiện, payload vừa phải, tách biệt thành phần | Chia sẻ khối dữ liệu lớn, truy cập lặp lại, yêu cầu độ trễ thấp |

Không nên chọn shared memory chỉ vì muốn “nhanh hơn”. Nếu giao thức dữ liệu phức tạp, ít trao đổi hoặc khó đồng bộ, chi phí phát triển và lỗi vận hành có thể lớn hơn lợi ích. Một message queue có giới hạn rõ ràng có thể dễ bảo trì hơn.

## 7. Giao thức thông điệp: định dạng, phiên bản và độ tin cậy

Ngay cả khi dùng pipe, socket hoặc message queue, hai bên vẫn cần một **giao thức dữ liệu**.

Một khung thông điệp có thể gồm:

```text
+----------------+----------------+--------------------+
| Version        | Message type   | Payload length     |
+----------------+----------------+--------------------+
| Correlation ID | Flags          | Payload bytes      |
+----------------+----------------+--------------------+
```

Các trường thường hữu ích:

- **Version:** cho biết phiên bản schema/protocol.
- **Message type:** loại yêu cầu, phản hồi hoặc sự kiện.
- **Length:** độ dài payload để bên nhận biết khi nào đã đọc đủ.
- **Correlation ID:** nối phản hồi với yêu cầu ban đầu.
- **Flags/status:** trạng thái, tùy chọn, lỗi hoặc mức ưu tiên.
- **Payload:** dữ liệu nghiệp vụ được mã hóa theo schema đã thống nhất.

### 7.1. Luồng byte không giữ ranh giới thông điệp

Với pipe hoặc stream socket, một lần gửi có thể được nhận thành nhiều lần đọc, hoặc nhiều lần gửi có thể được nhận trong một lần đọc. Bên nhận cần bộ đệm và bộ phân tích khung:

1. Đọc đủ phần header.
2. Kiểm tra độ dài nằm trong giới hạn.
3. Đọc đủ payload theo độ dài đã công bố.
4. Kiểm tra phiên bản, loại thông điệp và dữ liệu.
5. Chuyển thông điệp hoàn chỉnh tới bộ xử lý.

Không nên cấp phát bộ nhớ theo một trường length chưa được kiểm tra, vì đầu gửi lỗi hoặc độc hại có thể yêu cầu kích thước quá lớn.

### 7.2. Gửi thành công không đồng nghĩa xử lý thành công

Một lời gọi gửi dữ liệu thành công thường chỉ xác nhận dữ liệu đã được chấp nhận ở một lớp của kênh. Nó không tự chứng minh tiến trình nhận đã đọc, xử lý hoặc lưu dữ liệu bền vững.

Nếu nghiệp vụ cần xác nhận, giao thức nên có phản hồi rõ ràng, ví dụ:

- **Received:** bên nhận đã nhận thông điệp.
- **Accepted:** bên nhận chấp nhận trách nhiệm xử lý.
- **Completed:** công việc đã hoàn tất theo hợp đồng.
- **Failed:** công việc thất bại, kèm mã lỗi phù hợp.

Các mức xác nhận này có ý nghĩa khác nhau. Khi kết nối đứt sau khi bên nhận đã hoàn tất nhưng trước khi bên gửi nhận phản hồi, bên gửi không biết chắc công việc đã xảy ra hay chưa. Mã yêu cầu duy nhất và cơ chế idempotency giúp xử lý trường hợp gửi lại.

### 7.3. Thứ tự, giao trùng và mất thông điệp

Các bảo đảm phụ thuộc cơ chế:

- Pipe stream giữ thứ tự byte trong luồng theo quy tắc nền tảng, nhưng ứng dụng vẫn cần đóng khung.
- Message queue có thể bảo đảm thứ tự trong phạm vi nhất định; nhiều consumer hoặc nhiều partition có thể làm thứ tự toàn cục khác đi.
- Datagram có thể mất, trùng hoặc đến không theo thứ tự.
- Shared memory không có “giao nhận thông điệp” tự động; ứng dụng phải quản lý trạng thái slot và đồng bộ.

Không nên gọi chung mọi cơ chế là “exactly once”. Để có hiệu ứng nghiệp vụ gần với exactly-once, thường cần phối hợp định danh duy nhất, lưu trạng thái xử lý bền vững, giao dịch hoặc khử trùng lặp. Kênh truyền đơn lẻ không giải quyết toàn bộ bài toán.

## 8. Vòng đời, lỗi và phục hồi tiến trình

IPC cần tính đến trường hợp một bên kết thúc bất ngờ:

| Tình huống | Kênh dữ liệu | Shared memory |
| --- | --- | --- |
| Tiến trình gửi chết | Có thể đóng endpoint, EOF, lỗi ghi hoặc mất kết nối | Dữ liệu đã ghi có thể còn, nhưng trạng thái slot có thể dở dang |
| Tiến trình nhận chết | Kênh có thể đầy hoặc không còn bên đọc; gửi có thể thất bại | Producer có thể không biết slot đã được tiêu thụ chưa |
| Tiến trình chết khi đang ghi | Có thể để lại thông điệp không hoàn chỉnh tùy giao thức | Có thể để lại vùng dữ liệu và cờ trạng thái không nhất quán |
| Cả hai cùng khởi động lại | Cần quy tắc tạo lại endpoint và xác định dữ liệu tồn tại | Cần xác định vùng nhớ cũ, phiên bản và trạng thái cần khôi phục |

### 8.1. Quản lý vòng đời endpoint

Với pipe/socket/queue, cần xác định:

- Ai tạo endpoint và ai được phép kết nối.
- Khi nào endpoint được công bố cho tiến trình khác.
- Ai đóng đầu đọc/đầu ghi hoặc socket.
- Điều gì xảy ra khi peer đóng hoặc mất kết nối.
- Có cần reconnect, tạo lại queue hoặc xử lý thông điệp còn tồn không.

Không đóng endpoint đúng cách có thể khiến bên kia chờ mãi, không nhận được EOF hoặc giữ tài nguyên hệ điều hành ngoài dự kiến.

### 8.2. Phục hồi shared memory

Với shared memory, cần xác định:

- Tiến trình nào tạo và sở hữu vùng nhớ.
- Cách nhận diện phiên bản và kích thước vùng.
- Cách xử lý khi chủ sở hữu chết.
- Khóa liên tiến trình có hỗ trợ trạng thái owner-dead/robust recovery hay không.
- Cách phát hiện và sửa slot đang ở trạng thái ghi dở.
- Khi nào được phép xóa vùng nhớ và làm sao tránh xóa khi tiến trình khác vẫn đang dùng.

Một cơ chế khóa robust có thể giúp tiến trình tiếp theo phát hiện chủ sở hữu trước đó đã chết, nhưng ứng dụng vẫn phải khôi phục dữ liệu đang ở trạng thái nào. Khóa được mở lại không tự làm payload dở dang trở nên hợp lệ.

### 8.3. Timeout và hủy

Mọi thao tác IPC có thể cần timeout: kết nối, gửi, nhận, đợi khóa hoặc chờ sự kiện. Timeout không đồng nghĩa peer đã chết; nó chỉ nói thao tác chưa hoàn thành trong khoảng thời gian quy định. Cần có bước kiểm tra trạng thái hoặc chính sách retry phù hợp.

Nếu hủy một yêu cầu đang chờ, phải xác định thông điệp đã được gửi/chấp nhận chưa. Nếu không biết, bên gửi có thể cần truy vấn trạng thái bằng correlation ID trước khi gửi lại để tránh tác dụng phụ trùng.

## 9. Bảo mật và quyền truy cập

IPC tạo ra một bề mặt truy cập giữa các thành phần. Cần xem xét:

- **Xác thực peer:** tiến trình kết nối có đúng danh tính mong đợi không?
- **Ủy quyền:** peer được phép gửi loại yêu cầu hoặc đọc/ghi vùng nào?
- **Phân quyền endpoint:** file socket, named pipe, queue và shared memory có quyền phù hợp không?
- **Kiểm tra dữ liệu:** độ dài, schema, loại thông điệp và tham số phải được xác thực.
- **Giới hạn tài nguyên:** giới hạn kích thước payload, hàng đợi, số kết nối và tốc độ gửi.
- **Cô lập lỗi:** tránh để một peer có thể làm hỏng trạng thái của nhiều thành phần.

Với shared memory, tiến trình có quyền ghi vùng chung có thể làm hỏng dữ liệu mà các bên khác tin cậy. Nên phân chia quyền đọc/ghi nếu nền tảng hỗ trợ, xác định bên sở hữu từng trường và kiểm tra tính hợp lệ của trạng thái trước khi sử dụng.

Với socket hoặc pipe, không nên tin rằng dữ liệu đến từ tiến trình cùng máy là an toàn. Một người dùng hoặc tiến trình khác có thể cố kết nối tới endpoint nếu quyền truy cập không được giới hạn.

## 10. Ví dụ xuyên suốt: dịch vụ nhận đơn và worker xử lý

Giả sử một phần mềm được chia thành hai tiến trình:

- **API process:** nhận yêu cầu từ bên ngoài, xác thực và tạo công việc.
- **Worker process:** lấy công việc, kiểm tra và ghi đơn hàng vào kho dữ liệu.

### 10.1. Dùng message queue

API gửi thông điệp `CreateOrder` vào queue. Worker lấy thông điệp, xử lý và gửi kết quả hoặc ghi trạng thái hoàn thành vào một kênh phản hồi.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API process
    participant Q as Message queue
    participant W as Worker process
    participant D as Database
    C->>A: Gửi yêu cầu tạo đơn
    A->>A: Xác thực và kiểm tra đầu vào
    A->>Q: Đưa CreateOrder vào queue
    Q-->>A: Xác nhận theo hợp đồng queue
    A-->>C: Trả mã yêu cầu / trạng thái đã nhận
    W->>Q: Nhận công việc
    W->>D: Ghi đơn theo idempotency key
    D-->>W: Kết quả commit
    W->>Q: Xác nhận hoàn tất / cập nhật trạng thái
```

API có thể trả lời “đã nhận yêu cầu” trước khi đơn được ghi xong. Giao diện phải phân biệt trạng thái **accepted** với **completed**. Nếu worker chết sau khi ghi dữ liệu nhưng trước khi xác nhận queue, thông điệp có thể được giao lại; thao tác ghi cần idempotent hoặc có cơ chế phát hiện trùng.

### 10.2. Dùng shared memory cho dữ liệu trao đổi thường xuyên

Nếu hai tiến trình cùng máy cần xử lý một luồng dữ liệu lớn, họ có thể dùng ring buffer trong shared memory:

- API process ghi payload vào slot trống.
- Sau khi ghi xong, nó công bố slot và báo semaphore/event.
- Worker thức dậy, kiểm tra slot, đọc dữ liệu và đánh dấu slot đã tiêu thụ.
- Khi có chỗ trống, worker báo lại để producer tiếp tục.

Mô hình này có thể giảm chi phí sao chép payload, nhưng phải có giao thức slot, đồng bộ, phiên bản cấu trúc và phục hồi khi một tiến trình chết giữa thao tác.

### 10.3. Chọn mô hình nào?

| Điều kiện | Queue/kênh | Shared memory |
| --- | --- | --- |
| Công việc là thông điệp độc lập, payload vừa phải | Phù hợp tự nhiên | Có thể phức tạp quá mức |
| Cần lưu hàng đợi và giao lại sau khi worker lỗi | Queue bền vững phù hợp hơn nếu nền tảng hỗ trợ | Phải tự xây cơ chế lưu/khôi phục |
| Dữ liệu lớn, truy cập liên tục trên cùng máy | Có thể tốn sao chép | Có thể phù hợp nếu đồng bộ được thiết kế tốt |
| Cần cách ly thành phần và dễ quan sát | Giao thức message rõ ràng | Cần thêm công cụ quan sát trạng thái bộ nhớ |
| Cần giao tiếp giữa nhiều máy | Socket/broker | Shared memory không dùng trực tiếp giữa máy độc lập |

Không có lựa chọn chung cho mọi hệ thống. Có thể kết hợp: message queue dùng để điều phối công việc, còn shared memory dùng để trao đổi payload lớn trong cùng máy. Khi kết hợp, cần định nghĩa ai sở hữu payload và thời điểm vùng nhớ có thể được tái sử dụng.

## 11. Chẩn đoán lỗi IPC

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra |
| --- | --- | --- |
| Bên nhận không nhận dữ liệu | Sai endpoint, chưa kết nối, queue không có việc, bên gửi chưa flush/gửi | Kiểm tra trạng thái kết nối, số message, quyền và log gửi |
| Bên gửi bị chặn | Pipe/queue đầy, peer không đọc, socket nghẽn | Kiểm tra dung lượng buffer, tốc độ consumer, timeout và backpressure |
| Bên nhận đọc dữ liệu thiếu hoặc sai khung | Giả định một lần read bằng một thông điệp, lỗi framing | Kiểm tra bộ đệm, length, delimiter và trạng thái parser |
| Dữ liệu shared memory không nhất quán | Race condition, memory ordering, slot công bố sai thứ tự | Kiểm tra giao thức producer-consumer và primitive đồng bộ |
| Chờ khóa mãi | Deadlock hoặc owner chết | Theo dõi chủ sở hữu, thứ tự khóa, robust mutex và timeout |
| Công việc bị xử lý trùng | Retry sau khi mất phản hồi, xác nhận không rõ | Kiểm tra correlation/idempotency key và trạng thái commit |
| IPC lỗi sau khi một tiến trình restart | Endpoint hoặc shared state cũ, phiên bản không tương thích | Kiểm tra handshake, version, cleanup và khởi tạo lại |
| Tốn CPU khi không có việc | Polling quá dày hoặc busy waiting | Kiểm tra tần suất polling và chuyển sang cơ chế chờ phù hợp |

Quy trình chẩn đoán:

1. Xác định hai tiến trình nào giao tiếp, vai trò gửi/nhận và cơ chế IPC được dùng.
2. Kiểm tra endpoint, quyền, trạng thái kết nối và vòng đời handle.
3. Kiểm tra framing/schema hoặc bố cục shared memory và phiên bản.
4. Kiểm tra đồng bộ, thứ tự công bố dữ liệu, khóa và trạng thái owner.
5. Đo độ dài hàng đợi, thời gian chờ, tốc độ producer/consumer và timeout.
6. Tái hiện khi một bên bị dừng hoặc restart giữa lúc gửi, ghi, đọc và xác nhận.
7. Xác minh kết quả nghiệp vụ, không chỉ việc lời gọi IPC trả về thành công.

## 12. Các nhầm lẫn thường gặp

**“IPC chỉ là gửi thông điệp.”** Không đúng. IPC còn gồm shared memory, tín hiệu, đồng bộ, truyền handle và những cơ chế phối hợp khác.

**“Shared memory nhanh nên không cần khóa.”** Không đúng. Truy cập chung làm giảm một số chi phí sao chép, nhưng cần đồng bộ và quy tắc công bố dữ liệu để tránh race condition.

**“Mỗi lần write tương ứng một lần read.”** Không đúng với byte stream như pipe hoặc stream socket. Bên nhận phải tự xử lý framing và dữ liệu đến từng phần.

**“Gửi thành công nghĩa là xử lý xong.”** Không đúng. Gửi, nhận, chấp nhận và hoàn tất là những trạng thái khác nhau.

**“Địa chỉ con trỏ trong shared memory dùng giống nhau ở mọi tiến trình.”** Không đúng. Vùng nhớ có thể được ánh xạ tại các địa chỉ ảo khác nhau; offset tương đối thường phù hợp hơn con trỏ tuyệt đối.

**“Cùng máy thì không cần xác thực.”** Không đúng. Tiến trình khác hoặc người dùng khác trên cùng máy vẫn có thể truy cập endpoint nếu quyền không được giới hạn.

**“Queue đảm bảo exactly-once.”** Không thể kết luận như vậy. Bảo đảm giao nhận phụ thuộc hệ thống; hiệu ứng nghiệp vụ cần định danh duy nhất, xác nhận và xử lý lặp an toàn.

## 13. Tự kiểm tra

**Câu 1.** Hai tiến trình cần trao đổi một thông điệp nhỏ có cấu trúc và không cần chia sẻ trạng thái liên tục. Nên cân nhắc mô hình nào?

**Trả lời:** Pipe, message queue hoặc socket tùy yêu cầu về ranh giới thông điệp, phạm vi, độ bền và kết nối. Một kênh message thường làm giao thức rõ hơn shared memory cho trường hợp này.

**Câu 2.** Vì sao shared memory vẫn cần semaphore hoặc cơ chế đồng bộ khác?

**Trả lời:** Vì nhiều tiến trình có thể cùng đọc/ghi. Đồng bộ bảo đảm thứ tự công bố, quyền sở hữu vùng dữ liệu và tránh đọc trạng thái đang cập nhật.

**Câu 3.** Tiến trình A gửi 100 byte qua stream socket bằng một lần send. Tiến trình B có chắc nhận đủ 100 byte trong một lần read không?

**Trả lời:** Không. Stream không giữ ranh giới lần gửi; B phải đọc lặp cho đến khi đủ số byte theo giao thức hoặc phát hiện kết nối đóng/lỗi.

**Câu 4.** Hai tiến trình ánh xạ cùng shared memory ở hai địa chỉ ảo khác nhau. Chúng có thể cùng truy cập dữ liệu không?

**Trả lời:** Có, nếu dùng offset/bố cục chung và cơ chế ánh xạ đúng. Địa chỉ ảo khác nhau nhưng cùng tham chiếu tới vùng nhớ dùng chung.

**Câu 5.** Worker đã ghi đơn thành công nhưng chết trước khi xác nhận queue. Điều gì có thể xảy ra?

**Trả lời:** Queue có thể giao lại thông điệp, dẫn tới xử lý lặp. Cần idempotency key, giao dịch hoặc cơ chế phát hiện yêu cầu đã hoàn tất.

**Câu 6.** Một tiến trình giữ đầu ghi của pipe mở dù không gửi thêm dữ liệu. Vì sao tiến trình đọc có thể không nhận EOF?

**Trả lời:** Vì hệ thống vẫn thấy còn đầu ghi đang mở. EOF thường chỉ xuất hiện khi mọi đầu ghi liên quan đã đóng và dữ liệu còn lại đã được đọc hết.

**Ghi nhớ:** **Kênh dữ liệu** cho phép tiến trình gửi/nhận theo giao thức; **shared memory** cho phép nhiều tiến trình truy cập cùng vùng nhớ nhưng phải tự quản lý cấu trúc và đồng bộ. Cả hai đều cần hợp đồng về định dạng, quyền, vòng đời, timeout, lỗi và phục hồi. Chọn IPC dựa trên kích thước dữ liệu, tần suất trao đổi, mức cô lập, độ tin cậy và chi phí vận hành của phần mềm.
