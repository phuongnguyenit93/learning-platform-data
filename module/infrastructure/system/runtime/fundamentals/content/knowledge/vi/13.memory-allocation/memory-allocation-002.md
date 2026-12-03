# Hợp đồng giữa yêu cầu cấp phát và vùng nhớ được trả về

Khi một thành phần phần mềm yêu cầu cấp phát bộ nhớ, nó đang đề nghị môi trường thực thi cung cấp một vùng có thể dùng cho một mục đích nhất định. Vùng nhớ được trả về phải đáp ứng những điều kiện mà bên gọi dựa vào: có đủ dung lượng, căn chỉnh phù hợp, có thời gian tồn tại được xác định, và có quy tắc rõ ràng về quyền sở hữu cũng như cách giải phóng.

Những điều kiện đó tạo thành **hợp đồng cấp phát bộ nhớ (memory allocation contract)** giữa bên yêu cầu và allocator hoặc runtime quản lý bộ nhớ. Nếu bên gọi giả định nhiều hơn những gì hợp đồng bảo đảm, chương trình có thể đọc/ghi ngoài phạm vi, giải phóng sai vùng, dùng dữ liệu chưa khởi tạo hoặc truy cập vùng nhớ sau khi vòng đời của nó kết thúc.

Bài học thuộc chương **Cấp phát bộ nhớ** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ mô tả những bảo đảm thường gặp trong hệ thống cấp phát động; API cụ thể có thể khác nhau về xử lý lỗi, căn chỉnh, khởi tạo dữ liệu, kích thước thực tế và cơ chế thu hồi.

## 1. Cấp phát bộ nhớ là một yêu cầu có điều kiện

**Memory allocation (cấp phát bộ nhớ)** là quá trình yêu cầu một vùng nhớ để lưu dữ liệu hoặc phục vụ một công việc trong thời gian xác định. Bên yêu cầu có thể là ứng dụng, thư viện, runtime, allocator hoặc thành phần hệ thống khác.

Một yêu cầu cấp phát thường cần mô tả ít nhất:

- **Kích thước (size):** cần bao nhiêu byte hoặc phần tử.
- **Căn chỉnh (alignment):** địa chỉ bắt đầu cần đáp ứng ranh giới nào.
- **Mục đích và cách sử dụng:** đọc, ghi, lưu đối tượng, buffer I/O, cấu trúc dữ liệu hoặc dữ liệu dùng chung.
- **Thời gian tồn tại dự kiến:** dùng trong một thao tác ngắn, trong một phiên làm việc hay suốt vòng đời tiến trình.
- **Yêu cầu khởi tạo:** cần vùng nhớ được đặt về 0, khởi tạo theo mẫu hay chỉ cần vùng có thể ghi.
- **Quy tắc sở hữu:** thành phần nào chịu trách nhiệm giải phóng hoặc trả vùng nhớ về pool.

Không phải API nào cũng nhận tất cả thông tin này dưới dạng tham số. Một phần có thể được xác định bởi kiểu dữ liệu, allocator, pool, arena hoặc hợp đồng của thành phần gọi.

Ví dụ mã giả:

~~~text
request:
    size = 256 bytes
    alignment = 16 bytes
    initialization = uninitialized
    lifetime = until request processing completes

region = allocator.allocate(request)

if region is available:
    use region within its guaranteed capacity
    release region according to allocator contract
else:
    handle allocation failure
~~~

Đây là mô hình khái niệm. Một API đơn giản có thể chỉ nhận size và trả về con trỏ; những yêu cầu còn lại phải được suy ra từ API, kiểu dữ liệu hoặc quy ước quản lý bộ nhớ.

## 2. Vùng nhớ được trả về phải đáp ứng điều gì?

Hợp đồng cấp phát có thể được phân tích thành một số thuộc tính độc lập:

| Thuộc tính | Điều bên gọi cần biết |
| --- | --- |
| **Dung lượng (capacity/size)** | Có thể sử dụng bao nhiêu byte mà không vượt phạm vi? |
| **Địa chỉ bắt đầu (base address)** | Vùng được xác định từ đâu? |
| **Alignment** | Địa chỉ có đáp ứng yêu cầu căn chỉnh không? |
| **Tính hợp lệ** | Vùng có được cấp phát thành công và đang còn hiệu lực không? |
| **Trạng thái ban đầu** | Nội dung đã được khởi tạo hay chưa? |
| **Quyền truy cập** | Được đọc/ghi theo hợp đồng nào? |
| **Lifetime** | Vùng còn hợp lệ đến thời điểm nào hoặc sự kiện nào? |
| **Ownership** | Ai có quyền và trách nhiệm giải phóng? |
| **Cách thu hồi** | Phải dùng API/allocator/pool nào để trả vùng nhớ? |

Không nên suy ra một thuộc tính từ thuộc tính khác. Ví dụ, vùng có đủ 256 byte không tự chứng minh rằng dữ liệu bên trong đã được đặt về 0; vùng có địa chỉ căn chỉnh đúng cũng không chứng minh rằng nó còn sống hoặc bên gọi sở hữu quyền giải phóng.

~~~mermaid
flowchart TD
    A["Bên gọi mô tả yêu cầu<br/>size, alignment, lifetime"] --> B["Allocator kiểm tra và xử lý yêu cầu"]
    B --> C{"Cấp phát thành công?"}
    C -- "Không" --> D["Báo thất bại theo API"]
    C -- "Có" --> E["Trả vùng nhớ theo hợp đồng"]
    E --> F["Bên gọi kiểm tra kết quả và khởi tạo dữ liệu"]
    F --> G["Sử dụng trong phạm vi và lifetime hợp lệ"]
    G --> H["Release qua đúng allocator khi hết quyền sử dụng"]
~~~

Sơ đồ thể hiện vòng trao đổi cơ bản. Một số API gộp kiểm tra và khởi tạo vào một thao tác; một số runtime quản lý lifetime tự động. Dù triển khai ra sao, bên gọi vẫn cần hiểu điều kiện thành công, giới hạn sử dụng và trách nhiệm thu hồi.

## 3. Dung lượng yêu cầu và dung lượng được phép sử dụng

### 3.1. Kích thước yêu cầu là giới hạn sử dụng tối thiểu

Nếu bên gọi yêu cầu N byte và API cấp phát thành công với bảo đảm thông thường, bên gọi được phép sử dụng phạm vi N byte theo hợp đồng. Phạm vi này thường được mô tả bằng khoảng nửa mở:

~~~text
[base, base + requested_size)
~~~

Địa chỉ base thuộc vùng; địa chỉ ngay sau byte cuối cùng không thuộc vùng. Nếu yêu cầu 100 byte, các offset từ 0 đến 99 nằm trong phạm vi yêu cầu.

Không nên đọc/ghi thêm chỉ vì allocator nội bộ có thể đã làm tròn kích thước lên một lớp kích thước hoặc cấp cả một block lớn hơn. **Dung lượng nội bộ allocator quản lý** và **dung lượng mà API bảo đảm bên gọi được sử dụng** có thể khác nhau.

### 3.2. Kích thước thực tế có thể lớn hơn yêu cầu

Allocator thường quản lý bộ nhớ theo block, lớp kích thước hoặc đơn vị phù hợp với alignment. Vì vậy, một yêu cầu 100 byte có thể được phục vụ bằng block nội bộ lớn hơn 100 byte.

Phần dư có thể được dùng cho metadata, padding, căn chỉnh hoặc được giữ để tái sử dụng. Nếu API không công bố dung lượng có thể sử dụng lớn hơn, bên gọi chỉ nên dựa vào kích thước đã yêu cầu và được bảo đảm.

### 3.3. Kích thước bằng không

Yêu cầu cấp phát 0 byte là trường hợp cần xem tài liệu API. Các hệ thống có thể:

- Trả về một giá trị đặc biệt hoặc kết quả không thành công.
- Trả về một giá trị khác null nhưng không đại diện cho vùng có thể ghi byte nào.
- Quy định hành vi riêng khi giải phóng kết quả đó.

Không nên giả định rằng một vùng được trả về cho yêu cầu 0 byte có thể chứa ít nhất một byte. Nếu ứng dụng cần vùng để thao tác, hãy xác định rõ chính sách với size bằng 0 trước khi gọi allocator.

## 4. Căn chỉnh địa chỉ (alignment)

### 4.1. Alignment là gì?

**Alignment** là yêu cầu địa chỉ bắt đầu của dữ liệu phải nằm trên một ranh giới nhất định. Ví dụ, alignment 16 byte thường có nghĩa địa chỉ bắt đầu chia hết cho 16 theo cách biểu diễn địa chỉ của nền tảng.

Một số kiểu dữ liệu, lệnh CPU hoặc giao diện thiết bị có yêu cầu căn chỉnh. Truy cập không căn chỉnh có thể:

- Được phần cứng hỗ trợ nhưng chậm hơn.
- Bị hạn chế với một số lệnh hoặc kiểu truy cập.
- Gây exception hoặc lỗi trên nền tảng nhất định.
- Vi phạm ABI hoặc hợp đồng của API dù một CPU cụ thể vẫn thực hiện được.

### 4.2. Allocator phải đáp ứng alignment của yêu cầu

Nếu API cho phép yêu cầu alignment cụ thể và trả về thành công, địa chỉ vùng phải đáp ứng điều kiện đó. Ví dụ:

~~~text
requested alignment = 16 bytes
returned base address = 0x...A0

0x...A0 is divisible by 16
therefore the address satisfies this alignment
~~~

Ví dụ chỉ minh họa phép kiểm tra. Giá trị alignment hợp lệ, giới hạn tối đa và cách yêu cầu căn chỉnh phụ thuộc API và nền tảng.

### 4.3. Alignment khác với kích thước

Yêu cầu 64 byte với alignment 16 byte có nghĩa cần đủ 64 byte sử dụng được và địa chỉ bắt đầu đáp ứng căn chỉnh 16 byte. Alignment không phải số byte được cấp; kích thước cũng không tự bảo đảm căn chỉnh.

### 4.4. Padding và chi phí bộ nhớ

Để đáp ứng alignment, allocator có thể cần chèn padding giữa các block hoặc cấp phát block nội bộ lớn hơn. Điều này có thể làm tăng lượng bộ nhớ thực tế được giữ so với tổng kích thước dữ liệu hữu ích.

Padding không phải lúc nào cũng là lãng phí: nó có thể giúp CPU truy cập dữ liệu phù hợp hơn hoặc đáp ứng yêu cầu ABI. Tuy nhiên, khi có nhiều đối tượng nhỏ, chi phí alignment và metadata có thể đáng kể.

## 5. Trạng thái khởi tạo của vùng nhớ

Một vùng nhớ được cấp phát thành công không mặc định chứa dữ liệu có ý nghĩa.

### 5.1. Uninitialized allocation

Một số API trả về vùng nhớ chưa được khởi tạo. Các byte có thể chứa dữ liệu còn sót lại từ lần sử dụng trước của allocator hoặc trạng thái không xác định theo hợp đồng.

Vì vậy, bên gọi phải ghi dữ liệu cần thiết trước khi đọc. Đọc vùng chưa khởi tạo có thể dẫn đến kết quả không xác định, rò rỉ thông tin hoặc hành vi không hợp lệ theo mô hình thực thi.

### 5.2. Zero-initialized allocation

Một số API hoặc tùy chọn cấp phát bảo đảm vùng được đặt về 0 trước khi bên gọi sử dụng. Điều này hữu ích khi cấu trúc dữ liệu cần trạng thái ban đầu bằng không hoặc cần tránh lộ dữ liệu cũ.

Tuy nhiên, byte bằng 0 không nhất thiết tương đương với trạng thái hợp lệ của mọi kiểu dữ liệu hoặc mọi đối tượng. Ứng dụng vẫn cần khởi tạo theo quy tắc của cấu trúc/kiểu và hợp đồng nghiệp vụ.

### 5.3. Khởi tạo theo mẫu hoặc theo cấu trúc

Allocator thông thường chỉ quản lý vùng byte, không nhất thiết biết cấu trúc logic của dữ liệu. Một lớp cao hơn có thể tạo đối tượng, đặt trường mặc định, thiết lập invariant hoặc gọi routine khởi tạo.

Nên phân biệt:

1. **Cấp phát vùng byte:** có không gian lưu trữ.
2. **Khởi tạo dữ liệu:** ghi giá trị ban đầu.
3. **Thiết lập đối tượng:** bảo đảm các điều kiện bất biến và quan hệ giữa các trường.
4. **Sẵn sàng sử dụng:** đối tượng đáp ứng hợp đồng để các thành phần khác truy cập.

Một vùng nhớ có thể đã được cấp phát nhưng đối tượng chứa trong đó chưa sẵn sàng.

## 6. Lifetime: vùng nhớ còn hợp lệ trong khoảng nào?

**Lifetime (vòng đời)** của một vùng nhớ là khoảng thời gian mà bên gọi được phép sử dụng vùng đó theo hợp đồng. Vòng đời có thể gắn với:

- Một lời gọi hàm hoặc stack frame.
- Một đối tượng hoặc cấu trúc dữ liệu.
- Một tác vụ/yêu cầu xử lý.
- Một phiên làm việc.
- Một tiến trình.
- Một pool/arena hoặc vùng nhớ do hệ thống quản lý.

Khi vòng đời kết thúc, vùng nhớ có thể được trả về allocator, tái sử dụng hoặc thu hồi theo cơ chế của môi trường. Địa chỉ cũ vẫn có thể còn trong biến con trỏ, nhưng điều đó không có nghĩa vùng nhớ còn thuộc về đối tượng ban đầu.

### 6.1. Lifetime khác với thời gian tồn tại vật lý của byte

Allocator có thể giữ một block trong heap sau khi đối tượng đã được giải phóng để tái sử dụng cho yêu cầu khác. Trang bộ nhớ vẫn có thể được ánh xạ và có quyền đọc/ghi.

Nhưng theo hợp đồng của bên gọi, đối tượng cũ đã hết lifetime. Truy cập qua con trỏ cũ có thể đọc dữ liệu của đối tượng mới hoặc làm hỏng allocator.

### 6.2. Lifetime cần phù hợp với nơi lưu tham chiếu

Nếu một tác vụ giữ con trỏ tới buffer, buffer phải tồn tại ít nhất đến khi tác vụ không còn dùng nó. Nếu callback được đăng ký để chạy sau, dữ liệu mà callback tham chiếu phải còn hợp lệ tại thời điểm callback được gọi.

Ví dụ:

~~~text
function handle_request():
    buffer = allocate(1024)
    schedule_async_task(process, buffer)
    release(buffer)
~~~

Đoạn mã giả có lỗi nếu tác vụ bất đồng bộ có thể chạy sau khi buffer bị giải phóng. Bên gọi cần chuyển quyền sở hữu cho tác vụ, giữ buffer đến khi hoàn tất hoặc dùng cơ chế quản lý lifetime phù hợp.

## 7. Ownership: ai chịu trách nhiệm giải phóng?

**Ownership (quyền sở hữu)** mô tả thành phần nào chịu trách nhiệm quản lý vòng đời và giải phóng vùng nhớ. Hợp đồng cần trả lời:

- Ai nhận quyền sử dụng ban đầu?
- Có thể chia sẻ vùng nhớ cho nhiều thành phần không?
- Bên nhận có được giữ tham chiếu sau khi hàm trả về không?
- Ai chịu trách nhiệm gọi thao tác giải phóng?
- Có được chuyển quyền sở hữu cho thành phần khác không?
- Sau khi giải phóng, những tham chiếu còn lại phải được xử lý thế nào?

### 7.1. Ownership duy nhất

Một thành phần sở hữu vùng nhớ và chịu trách nhiệm giải phóng khi không còn cần. Thành phần khác có thể mượn quyền truy cập trong một khoảng thời gian, nhưng không được tự ý giải phóng nếu hợp đồng không trao quyền.

### 7.2. Chia sẻ quyền truy cập

Nhiều thành phần có thể cùng đọc hoặc thao tác trên một vùng nhớ. Khi đó cần quy tắc lifetime, đồng bộ và quyền ghi. Chia sẻ con trỏ không đồng nghĩa chia sẻ quyền giải phóng.

### 7.3. Chuyển quyền sở hữu

Một hàm có thể trả vùng nhớ cho caller và chuyển trách nhiệm quản lý sang caller. Từ thời điểm chuyển quyền, bên tạo không được tiếp tục giải phóng vùng đó nếu hợp đồng đã chuyển quyền hoàn toàn.

### 7.4. Borrowing / mượn quyền truy cập

Một thành phần có thể mượn vùng nhớ để đọc/ghi trong thời hạn xác định mà không sở hữu nó. Bên sở hữu phải bảo đảm vùng nhớ còn sống trong suốt thời gian mượn; bên mượn không được giữ tham chiếu vượt thời hạn hoặc giải phóng vùng nếu không có quyền.

Ownership là một hợp đồng về trách nhiệm và lifetime. Một địa chỉ hoặc con trỏ không tự mã hóa đầy đủ quyền sở hữu đó.

~~~mermaid
sequenceDiagram
    participant A as Allocator
    participant O as Thành phần tạo
    participant C as Thành phần nhận
    A-->>O: Trả vùng nhớ hợp lệ
    O->>O: Khởi tạo và kiểm tra dữ liệu
    O->>C: Chuyển quyền sở hữu hoặc cho mượn
    C->>C: Sử dụng trong lifetime được phép
    C->>A: Release nếu đã nhận ownership
    A-->>C: Thu hồi / tái sử dụng theo cơ chế allocator
~~~

Nếu chỉ cho mượn vùng nhớ, bên nhận không gọi release; bên sở hữu ban đầu phải bảo đảm vùng còn sống cho đến khi việc mượn kết thúc. Nếu ownership được chuyển, bên nhận chịu trách nhiệm release theo hợp đồng.

## 8. Giải phóng phải khớp với cơ chế cấp phát

Vùng nhớ cần được trả lại đúng allocator hoặc pool đã cấp nó, theo quy tắc của API. Không nên dùng tùy tiện một thao tác giải phóng khác chỉ vì giá trị địa chỉ trông giống nhau.

Các lỗi thường gặp:

- Giải phóng một địa chỉ không phải điểm bắt đầu hợp lệ của allocation.
- Giải phóng cùng vùng nhiều lần.
- Dùng allocator A để giải phóng vùng do allocator B cấp.
- Giải phóng vùng không thuộc quyền sở hữu của caller.
- Tiếp tục sử dụng con trỏ sau khi giải phóng.
- Không giải phóng vùng đã hết lifetime, gây rò rỉ bộ nhớ.

Ví dụ hợp đồng:

~~~text
region = allocator_A.allocate(size)

if region is valid:
    use region
    allocator_A.release(region)
~~~

Việc dùng đúng allocator là quan trọng vì các allocator có thể có metadata, pool và cách quản lý block khác nhau. Một API cấp phát có thể yêu cầu giải phóng qua hàm tương ứng, handle hoặc object quản lý chứ không phải một hàm giải phóng chung.

### 8.1. Double free

Nếu cùng một vùng bị giải phóng hai lần, allocator có thể bị hỏng metadata, trả block cho nhiều lần cấp phát hoặc phát hiện lỗi và dừng chương trình. Hành vi cụ thể phụ thuộc allocator.

Một biện pháp là cập nhật trạng thái sở hữu sau khi release và tránh giữ nhiều bản sao tham chiếu có thể bị dùng nhầm. Tuy nhiên, đặt con trỏ về null ở một biến không làm các bản sao con trỏ khác tự mất hiệu lực.

### 8.2. Use-after-free

Sau khi vùng nhớ được giải phóng, allocator có thể tái sử dụng cùng địa chỉ cho đối tượng khác. Con trỏ cũ vẫn có giá trị số nhưng không còn đại diện cho đối tượng ban đầu.

Truy cập qua con trỏ cũ là use-after-free. Lỗi có thể biểu hiện thành dữ liệu sai, crash, hỏng cấu trúc allocator hoặc lỗ hổng bảo mật; không nhất thiết xuất hiện ngay ở lệnh truy cập đầu tiên.

## 9. Kết quả cấp phát có thể thất bại

Không có hợp đồng thực tế nào bảo đảm mọi yêu cầu cấp phát đều thành công trong mọi hoàn cảnh. Yêu cầu có thể thất bại vì:

- Không đủ bộ nhớ hoặc giới hạn quota.
- Kích thước vượt giới hạn API hoặc không thể biểu diễn.
- Không thể đáp ứng alignment yêu cầu.
- Pool/arena đã hết dung lượng.
- Hệ thống không thể cấp thêm tài nguyên hoặc ánh xạ.
- Chính sách bảo mật hoặc môi trường từ chối yêu cầu.

API có thể báo thất bại bằng null, mã trạng thái, exception, error object hoặc cơ chế riêng. Bên gọi phải kiểm tra theo hợp đồng thay vì giả định luôn có vùng hợp lệ.

### 9.1. Xử lý thất bại

Khi cấp phát thất bại, ứng dụng có thể:

- Báo lỗi và kết thúc tác vụ hiện tại.
- Giảm kích thước yêu cầu hoặc xử lý theo từng phần.
- Thu hồi cache hoặc tài nguyên không cần thiết rồi thử lại có giới hạn.
- Dùng pool dự phòng nếu thiết kế cho phép.
- Từ chối nhận thêm công việc để tránh cạn tài nguyên.

Thử lại vô hạn thường không giải quyết được tình trạng thiếu bộ nhớ và có thể làm hệ thống tệ hơn. Cần có giới hạn, quan sát và chính sách rõ ràng.

### 9.2. Tính toán kích thước trước khi cấp phát

Một lỗi phổ biến là tính số byte từ số phần tử và kích thước mỗi phần tử:

~~~text
bytes = element_count * element_size
region = allocate(bytes)
~~~

Nếu phép nhân bị tràn số nguyên, bytes có thể nhỏ hơn yêu cầu thực tế. Chương trình sau đó ghi số phần tử nhiều hơn sức chứa của vùng đã cấp.

Nên kiểm tra trước phép nhân:

~~~text
if element_count > MAX_SIZE / element_size:
    reject_request
else:
    bytes = element_count * element_size
    region = allocate(bytes)
~~~

Ví dụ giả định element_size dương và MAX_SIZE là giới hạn biểu diễn/giới hạn API. Cần xử lý riêng trường hợp element_size bằng 0 nếu hệ thống cho phép.

## 10. Cấp phát lại (reallocation)

Một số API cho phép yêu cầu thay đổi kích thước của vùng đã cấp phát. Kết quả có thể:

- Giữ nguyên địa chỉ nếu block hiện tại có thể mở rộng/thu nhỏ phù hợp.
- Cấp một vùng mới, sao chép dữ liệu cũ trong phạm vi được bảo đảm, rồi trả vùng cũ theo hợp đồng.
- Thất bại và để vùng cũ còn nguyên hoặc xử lý theo quy tắc cụ thể của API.

Không nên giả định địa chỉ luôn giữ nguyên sau reallocation. Nếu API có thể chuyển vùng, mọi con trỏ dẫn tới vị trí cũ cần được cập nhật.

Mã giả an toàn về mặt cấu trúc:

~~~text
new_region = allocator.resize(old_region, new_size)

if resize succeeded:
    old_region_reference = new_region
else:
    handle failure according to API contract
~~~

Đối với một số API, thất bại giữ vùng cũ còn nguyên; đối với API khác, semantics có thể khác. Cần đọc hợp đồng cụ thể trước khi viết logic giải phóng hoặc cập nhật tham chiếu.

## 11. Allocator và bộ nhớ ảo là hai lớp khác nhau

Allocator thường quản lý các vùng nhớ mà chương trình yêu cầu ở cấp ứng dụng hoặc runtime. Hệ điều hành và cơ chế bộ nhớ ảo quản lý ánh xạ trang, quyền và tài nguyên vật lý/ảo ở lớp thấp hơn.

Một lần cấp phát có thể được phục vụ từ:

- Một block đã có trong heap/pool.
- Một arena hoặc vùng lớn được allocator quản lý trước.
- Một vùng mới được yêu cầu từ hệ điều hành.
- Một vùng ánh xạ hoặc cơ chế riêng của runtime.

Vì vậy, một yêu cầu cấp phát nhỏ không nhất thiết tạo một lần system call; allocator có thể chia nhỏ vùng lớn đã nhận trước đó. Ngược lại, một yêu cầu lớn có thể khiến allocator xin thêm vùng từ hệ điều hành.

**Vùng nhớ được allocator trả về** là hợp đồng ở cấp bên gọi. **Trang ảo/khung trang** là cơ chế quản lý ở lớp hệ thống. Hai lớp có quan hệ nhưng kích thước, ranh giới và lifetime không nhất thiết trùng nhau.

## 12. Các chiến lược cấp phát thường gặp

| Chiến lược | Cách hoạt động khái quát | Phù hợp khi |
| --- | --- | --- |
| **General-purpose heap allocator** | Quản lý nhiều block có kích thước/lifetime khác nhau. | Ứng dụng tổng quát với nhiều yêu cầu động. |
| **Pool allocator** | Chia sẵn vùng thành các block hoặc lớp kích thước, tái sử dụng nhanh. | Nhiều đối tượng cùng kích thước hoặc cùng loại. |
| **Arena / region allocator** | Cấp nhiều đối tượng từ một vùng lớn và thu hồi cả vùng theo mốc. | Nhiều đối tượng có lifetime gần giống nhau. |
| **Stack-like allocator** | Cấp phát theo thứ tự và thu hồi theo thứ tự ngược hoặc reset mốc. | Công việc có lifetime lồng nhau, ngắn hạn. |
| **Fixed-size allocator** | Cấp block kích thước cố định. | Hệ thống nhúng hoặc tác vụ có giới hạn rõ. |
| **Shared-memory allocator** | Quản lý vùng có thể được nhiều tiến trình/ngữ cảnh cùng ánh xạ. | Giao tiếp hoặc xử lý dữ liệu dùng chung. |

Không có chiến lược nào tốt nhất cho mọi workload. Việc chọn phụ thuộc phân bố kích thước, thời gian tồn tại, mức đồng thời, giới hạn bộ nhớ và chi phí cần dự đoán.

### 12.1. Arena và lifetime theo nhóm

Arena phù hợp khi nhiều đối tượng được tạo trong cùng một giai đoạn và có thể được thu hồi cùng lúc. Thay vì giải phóng từng đối tượng, ứng dụng reset hoặc giải phóng toàn bộ arena khi công việc kết thúc.

Ưu điểm là giảm chi phí quản lý từng allocation và đơn giản hóa thu hồi. Đánh đổi là đối tượng còn cần dùng không được sống lâu hơn arena; giữ một tham chiếu sau khi reset sẽ dẫn tới truy cập vùng đã hết lifetime.

### 12.2. Pool và tái sử dụng block

Pool có thể giữ sẵn block để cấp phát/thu hồi nhanh. Khi một đối tượng được trả về, block có thể được tái sử dụng cho đối tượng cùng loại.

Tái sử dụng làm cho địa chỉ cũ có thể nhanh chóng chứa dữ liệu mới. Điều này càng nhấn mạnh rằng giá trị con trỏ cũ không chứng minh đối tượng cũ còn tồn tại.

## 13. Phân mảnh bộ nhớ và chi phí allocator

### 13.1. External fragmentation

**Phân mảnh ngoài (external fragmentation)** xảy ra khi tổng dung lượng trống có thể đủ cho yêu cầu nhưng bị chia thành nhiều khoảng nhỏ rời rạc, không có khoảng phù hợp theo điều kiện cấp phát.

Ví dụ, có ba khoảng trống 32, 48 và 64 byte. Tổng là 144 byte, nhưng yêu cầu một vùng liên tục 100 byte có thể không được đáp ứng nếu allocator cần một block liền mạch và không thể di chuyển dữ liệu.

### 13.2. Internal fragmentation

**Phân mảnh trong (internal fragmentation)** là phần dung lượng đã được cấp cho block nhưng không được bên gọi sử dụng, chẳng hạn do làm tròn kích thước, alignment hoặc metadata/padding.

Nếu ứng dụng yêu cầu 70 byte nhưng allocator cấp block lớp 96 byte, phần chênh lệch có thể là chi phí nội bộ. Con số thực tế tùy allocator.

### 13.3. Metadata và chi phí quản lý

Allocator cần lưu thông tin để theo dõi block, kích thước, trạng thái, danh sách trống hoặc cấu trúc pool. Metadata giúp quản lý nhưng cũng tiêu tốn bộ nhớ và có thể ảnh hưởng hiệu năng.

Vì thế, lượng RAM tiến trình sử dụng có thể lớn hơn tổng kích thước payload mà ứng dụng yêu cầu. Khi đo bộ nhớ, cần phân biệt:

- Tổng byte hữu ích của đối tượng.
- Dung lượng block allocator quản lý.
- Vùng heap/arena đã giữ từ hệ điều hành.
- Bộ nhớ resident hiện có trong RAM.
- Bộ nhớ ảo đã ánh xạ hoặc đã reserve/commit theo mô hình nền tảng.

## 14. Cấp phát đồng thời và an toàn luồng

Một allocator có thể được gọi từ nhiều luồng. Nó cần bảo vệ metadata và cấu trúc quản lý để các yêu cầu cấp phát/giải phóng không làm hỏng trạng thái chung.

Tuy nhiên, **thread-safe allocator không làm cho dữ liệu được cấp phát tự động thread-safe**. Hai luồng có thể cấp phát riêng an toàn nhưng vẫn gây race khi cùng truy cập một đối tượng sau đó.

Một số allocator dùng lock chung; một số dùng cache theo luồng, arena riêng hoặc cơ chế phân vùng để giảm contention. Những kỹ thuật đó ảnh hưởng hiệu năng và cách bộ nhớ được tái sử dụng.

Khi nhiều luồng cùng cấp phát:

- Cần xác định vùng nào thuộc luồng nào hoặc được chia sẻ.
- Nếu chuyển vùng sang luồng khác, phải tuân thủ hợp đồng release của allocator.
- Không giải phóng khi luồng khác còn truy cập.
- Dùng đồng bộ hoặc ownership rõ ràng để phối hợp lifetime.

## 15. Hợp đồng với API: những câu hỏi cần đọc trong tài liệu

Trước khi dùng một allocator hoặc API cấp phát, hãy xác định:

| Câu hỏi | Tại sao quan trọng? |
| --- | --- |
| Kích thước tối thiểu và tối đa là bao nhiêu? | Tránh yêu cầu vượt giới hạn hoặc tràn phép tính. |
| Alignment mặc định và alignment tùy chọn là gì? | Bảo đảm địa chỉ phù hợp với dữ liệu/lệnh. |
| Kết quả thất bại được biểu diễn thế nào? | Tránh dùng kết quả không hợp lệ. |
| Vùng có được zero-initialize không? | Tránh đọc dữ liệu chưa khởi tạo hoặc dựa vào giả định sai. |
| Có bảo đảm kích thước sử dụng lớn hơn yêu cầu không? | Không đọc/ghi vượt phạm vi được bảo đảm. |
| Lifetime bắt đầu và kết thúc ở đâu? | Tránh use-after-free hoặc rò rỉ. |
| Ai sở hữu vùng sau khi hàm trả về? | Xác định ai phải giải phóng. |
| Phải dùng API nào để release? | Tránh allocator mismatch và invalid free. |
| Reallocation xử lý thất bại ra sao? | Bảo toàn tham chiếu và vùng cũ đúng cách. |
| Có thread-safe không? | Hiểu phạm vi bảo vệ của allocator. |
| Có thể dùng chung giữa tiến trình không? | Phân biệt heap riêng với shared memory. |

Không nên suy diễn những bảo đảm không được tài liệu công bố. Ví dụ, một allocator thread-safe không nhất thiết bảo đảm con trỏ có thể được giải phóng từ bất kỳ tiến trình hoặc pool nào.

## 16. Ví dụ xuyên suốt: cấp phát buffer để nhận dữ liệu

Giả sử một thành phần mạng cần buffer để nhận tối đa 4.096 byte:

~~~text
MAX_PACKET_SIZE = 4096
alignment = required_alignment_for_io

buffer = allocator.allocate(
    size = MAX_PACKET_SIZE,
    alignment = alignment
)

if allocation_failed(buffer):
    report_resource_error()
    return FAILURE

bytes_received = receive_into(buffer, MAX_PACKET_SIZE)

if bytes_received < 0:
    allocator.release(buffer)
    return IO_ERROR

if bytes_received > MAX_PACKET_SIZE:
    allocator.release(buffer)
    return INVALID_LENGTH

process(buffer, bytes_received)
allocator.release(buffer)
return SUCCESS
~~~

Đây là mã giả. Hợp đồng cần xác định:

- Buffer có ít nhất 4.096 byte sử dụng được.
- Địa chỉ đáp ứng alignment mà API I/O yêu cầu.
- Buffer có thể được ghi bởi thao tác nhận dữ liệu.
- Số byte thực nhận không vượt sức chứa.
- Buffer còn sống trong toàn bộ thời gian thao tác I/O và xử lý.
- Thành phần hiện tại sở hữu quyền giải phóng.
- Mọi nhánh kết thúc đều trả buffer về đúng allocator.

Nếu thao tác nhận dữ liệu bất đồng bộ, không được release ngay sau khi gửi yêu cầu nhận; buffer phải còn sống đến khi hệ thống xác nhận thao tác hoàn tất hoặc bị hủy theo hợp đồng.

## 17. Ví dụ: chuyển quyền sở hữu vùng nhớ

Một hàm tạo buffer có thể chuyển quyền sở hữu cho bên gọi:

~~~text
function create_message():
    region = allocator.allocate(message_size)
    if allocation_failed(region):
        return error(OUT_OF_MEMORY)

    initialize_message(region)
    return success(owned_region(region))

result = create_message()

if result is success:
    message = result.value
    send_message(message)
    release_owned_region(message)
~~~

Trong mô hình này, hàm tạo cấp phát và khởi tạo; khi trả thành công, caller nhận quyền sở hữu và chịu trách nhiệm release. Nếu hàm tạo thất bại sau khi đã cấp phát một phần tài nguyên, chính nó phải dọn phần đã tạo trước khi trả lỗi.

Một hợp đồng khác có thể chỉ trả **borrowed view**: caller được đọc dữ liệu trong thời hạn nhưng không được release. Vì vậy tài liệu giao diện cần nói rõ ownership được chuyển hay chỉ cho mượn.

## 18. Chẩn đoán lỗi liên quan đến hợp đồng cấp phát

| Triệu chứng | Hợp đồng có thể bị vi phạm | Hướng kiểm tra |
| --- | --- | --- |
| Ghi vượt buffer | Dung lượng sử dụng bị giả định lớn hơn yêu cầu | Đối chiếu size yêu cầu và mọi offset/length. |
| Địa chỉ không phù hợp | Alignment không được yêu cầu hoặc không được đáp ứng | Kiểm tra alignment API và kiểu dữ liệu. |
| Dữ liệu rác ở lần đầu đọc | Vùng chưa được khởi tạo | Xác định API có zero-init không; khởi tạo trước khi đọc. |
| Crash sau khi release | Lifetime đã kết thúc nhưng tham chiếu còn dùng | Tìm nơi giữ con trỏ/handle và thứ tự release. |
| Hỏng allocator | Double free, invalid free hoặc allocator mismatch | Theo dõi nơi cấp phát, nơi release và ownership. |
| RAM tăng liên tục | Vùng đã hết dùng nhưng không được thu hồi | Kiểm tra ownership, cache, pool và đường lỗi. |
| Lỗi khi kích thước lớn | Tràn phép tính size hoặc hết tài nguyên | Kiểm tra nhân/cộng kích thước và giới hạn API. |
| Lỗi chỉ khi chạy nhiều luồng | Release khi còn truy cập hoặc race trên dữ liệu | Kiểm tra lifetime, đồng bộ và chuyển quyền sở hữu. |
| Cấp phát lại làm crash | Dùng địa chỉ cũ sau khi vùng đã di chuyển | Cập nhật tất cả tham chiếu theo kết quả resize. |

Khi điều tra, nên ghi lại ID allocation, kích thước, allocator/pool, điểm cấp phát, điểm release và chủ sở hữu hiện tại nếu hệ thống cho phép. Không nên chỉ dựa vào giá trị địa chỉ vì allocator có thể tái sử dụng cùng địa chỉ cho nhiều allocation theo thời gian.

## 19. Những ngộ nhận thường gặp

**“Yêu cầu 100 byte thì allocator chỉ giữ đúng 100 byte.”** Không nhất thiết. Allocator có thể quản lý block lớn hơn vì alignment, lớp kích thước hoặc metadata; bên gọi chỉ được dùng phạm vi mà API bảo đảm.

**“Vùng cấp phát thành công luôn chứa số 0.”** Không. Chỉ API hoặc tùy chọn có bảo đảm khởi tạo bằng 0 mới cho phép giả định đó.

**“Con trỏ khác null chứng minh vùng nhớ dùng được.”** Không. Cần kiểm tra kết quả API, kích thước, lifetime, quyền và hợp đồng ownership.

**“Trang vẫn được ánh xạ thì đối tượng vẫn còn sống.”** Không. Allocator có thể giữ trang sau khi đối tượng đã được release.

**“Ai có con trỏ cũng có quyền giải phóng.”** Không. Ownership và allocator tương ứng quyết định trách nhiệm release.

**“Allocator thread-safe làm dữ liệu chia sẻ an toàn.”** Không. Thread safety của allocator chỉ bảo vệ cơ chế cấp phát/thu hồi; dữ liệu ứng dụng vẫn cần đồng bộ.

**“Cấp phát thất bại thì có thể thử lại liên tục.”** Không nên. Cần giới hạn retry, xử lý thiếu tài nguyên và tránh làm hệ thống quá tải thêm.

**“Reallocation luôn giữ nguyên địa chỉ.”** Không. Vùng có thể được chuyển sang địa chỉ khác; mọi tham chiếu phải được cập nhật theo hợp đồng API.

## 20. Câu hỏi tự kiểm tra

**Tình huống 1.** Chương trình yêu cầu 80 byte và allocator nội bộ giữ block 96 byte. Bên gọi có thể ghi 90 byte không?

Không, trừ khi API công bố rõ 96 byte là dung lượng sử dụng được. Nếu hợp đồng chỉ bảo đảm 80 byte, bên gọi phải giới hạn truy cập trong 80 byte.

**Tình huống 2.** Một API cấp phát trả về vùng nhớ chưa khởi tạo. Có thể đọc ngay để kiểm tra giá trị cũ không?

Không. Nội dung chưa được bảo đảm; cần ghi/khởi tạo dữ liệu trước khi đọc theo hợp đồng.

**Tình huống 3.** Hàm A cấp phát buffer và truyền con trỏ cho tác vụ bất đồng bộ, sau đó giải phóng ngay. Lỗi nằm ở đâu?

Lifetime của buffer ngắn hơn thời gian tác vụ có thể sử dụng nó. Cần chuyển ownership, giữ vùng đến khi tác vụ hoàn tất hoặc dùng cơ chế lifetime phù hợp.

**Tình huống 4.** Hai allocator khác nhau đều trả về địa chỉ hợp lệ. Có thể dùng allocator thứ nhất để giải phóng vùng do allocator thứ hai cấp không?

Không, trừ khi hợp đồng của chúng quy định rõ có thể tương thích. Thông thường phải release qua đúng allocator/pool đã cấp.

**Tình huống 5.** Một phép tính số byte bị tràn khiến allocator nhận kích thước nhỏ hơn dự kiến. Vì sao có thể dẫn tới lỗi ghi vượt vùng?

Vì ứng dụng vẫn có thể ghi theo số phần tử ban đầu, trong khi vùng thực tế chỉ đủ cho kích thước đã bị tràn. Cần kiểm tra overflow trước phép nhân/cộng kích thước.

## Tổng kết

Hợp đồng cấp phát xác định **vùng nhớ nào được trả về và bên gọi được phép làm gì với nó**. Những điều kiện cốt lõi gồm dung lượng sử dụng, địa chỉ bắt đầu, alignment, trạng thái khởi tạo, quyền truy cập, lifetime, ownership và cách release. Cấp phát có thể thất bại; reallocation có thể đổi địa chỉ; allocator có thể giữ block lớn hơn yêu cầu hoặc tái sử dụng vùng sau khi đối tượng cũ hết vòng đời.

Để dùng bộ nhớ đúng, bên gọi cần dựa vào các bảo đảm được API công bố, kiểm tra kích thước và overflow, khởi tạo trước khi đọc, giữ vùng sống trong suốt thời gian sử dụng và giải phóng bằng đúng cơ chế khi quyền sở hữu cho phép. **Một địa chỉ được trả về không phải lời bảo đảm vô điều kiện rằng mọi thao tác trên vùng đó đều hợp lệ**; tính hợp lệ luôn phụ thuộc vào phạm vi, quyền, lifetime và hợp đồng cấp phát cụ thể.
