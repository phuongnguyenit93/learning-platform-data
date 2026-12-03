# Giả định về hệ thống tệp, mạng, thiết bị và dịch vụ nền

## 1. Vì sao runtime phải quan tâm đến môi trường bên dưới?

Một chương trình không chạy trong khoảng trống. Khi được khởi động, nó cần một môi trường cho phép thực thi mã, sử dụng bộ nhớ và trao đổi thông tin với thế giới bên ngoài. Trong nhiều trường hợp, chương trình còn cần mở tệp, gửi yêu cầu qua mạng, đọc dữ liệu từ thiết bị hoặc dựa vào một dịch vụ đang hoạt động ở nền.

Trong module **RUNTIME_FUNDAMENTALS**, runtime được hiểu là các cơ chế và dịch vụ phục vụ **vòng đời thực thi của chương trình và phần mềm nói chung**. Bài này xem xét quan hệ của runtime với các lớp môi trường. Các nguyên tắc được bàn tới **không thuộc riêng bất kỳ ngôn ngữ lập trình nào**.

Xét một chương trình nhận lệnh “ghi báo cáo lên máy chủ”:

1. Chương trình cần đọc tệp cấu hình để biết địa chỉ máy chủ.
2. Nó cần hệ thống phân giải tên miền hoặc một địa chỉ đích hợp lệ.
3. Nó cần khả năng kết nối mạng và các quyền truy cập tương ứng.
4. Nó có thể ghi tệp tạm trong khi chuẩn bị dữ liệu.
5. Nó có thể cần chứng chỉ tin cậy, đồng hồ hệ thống hoặc dịch vụ quản lý thông tin xác thực.

Chương trình có thể chạy hoàn hảo về mặt tính toán nhưng vẫn thất bại vì một trong các điều kiện này không được đáp ứng. Vì vậy, khi mô tả runtime, cần phân biệt **runtime cung cấp khả năng gì** và **runtime đang giả định môi trường cung cấp điều gì**.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện các giả định về hệ thống tệp, mạng, thiết bị và dịch vụ nền mà một chương trình dựa vào.
- Chỉ ra lớp nào chịu trách nhiệm cung cấp một khả năng, từ ứng dụng và runtime đến hệ điều hành hoặc dịch vụ bên ngoài.
- Phân biệt việc một tài nguyên **tồn tại**, **truy cập được**, **hoạt động đúng ngữ nghĩa** và **sẵn sàng trong suốt vòng đời**.
- Thiết kế cách kiểm tra, xử lý lỗi và phương án dự phòng để chương trình hoạt động trong nhiều môi trường triển khai.

## 2. Giả định môi trường là gì?

**Giả định môi trường thực thi** là điều kiện mà chương trình dựa vào nhưng bản thân chương trình chưa chắc có khả năng tạo ra hoặc duy trì. Ví dụ: “Có thư mục để ghi báo cáo”, “Tên máy chủ phân giải được”, “Cảm biến vẫn được kết nối” hay “Dịch vụ lưu log đang nhận dữ liệu”.

Giả định có thể được viết rõ trong yêu cầu triển khai hoặc ẩn trong mã nguồn. Giả định ẩn dễ gây lỗi khi chuyển chương trình từ máy phát triển sang máy chủ, container, trình duyệt, hệ thống nhúng hoặc môi trường có quyền hạn hạn chế.

Một giả định cần được xem trên nhiều khía cạnh:

| Khía cạnh | Câu hỏi cần đặt ra | Ví dụ |
| --- | --- | --- |
| **Có tồn tại không?** | Tài nguyên hoặc chức năng có xuất hiện trong môi trường này? | Có thư mục dữ liệu, bộ điều hợp mạng, cổng giao tiếp? |
| **Có quyền sử dụng không?** | Tiến trình được phép thực hiện thao tác cần thiết? | Đọc được tệp nhưng không được ghi; nhìn thấy thiết bị nhưng không được mở. |
| **Ngữ nghĩa ra sao?** | Chức năng có hành xử đúng như chương trình mong đợi? | Phân biệt chữ hoa/thường trong tên tệp; bảo đảm thứ tự thông điệp. |
| **Giới hạn thế nào?** | Có giới hạn dung lượng, số lượng, thời gian, băng thông, tài nguyên? | Hết dung lượng đĩa; vượt giới hạn kết nối; thao tác I/O chậm. |
| **Tồn tại bao lâu?** | Điều kiện còn đúng sau khi khởi động không? | Mạng mất trong lúc chạy; USB bị rút; dịch vụ nền được khởi động lại. |
| **Hỏng như thế nào?** | Lỗi được thông báo, thao tác bị treo hay kết quả chỉ hoàn thành một phần? | Ghi tệp dở dang; yêu cầu mạng hết thời gian chờ nhưng phía nhận đã xử lý. |

**Phát hiện có một khả năng tại lúc khởi động không bảo đảm khả năng đó luôn sẵn sàng về sau.** Các thao tác với tài nguyên bên ngoài cần có cách xử lý lỗi tại thời điểm thực hiện.

## 3. Các lớp cùng tham gia cung cấp khả năng

Một mô hình khái niệm hữu ích:

~~~text
  ỨNG DỤNG
  - yêu cầu nghiệp vụ: lưu dữ liệu, gọi API, đọc cảm biến...
       |
       v
  RUNTIME / THƯ VIỆN / FRAMEWORK
  - giao diện thao tác, quản lý trạng thái, cấp phát, xử lý lỗi...
       |
       v
  GIAO DIỆN MÔI TRƯỜNG THỰC THI
  - lời gọi hệ thống, API nền tảng, sandbox, driver...
       |
       v
  HỆ ĐIỀU HÀNH / FIRMWARE / LỚP ẢO HÓA
       |
       v
  TÀI NGUYÊN THỰC TẾ
  - bộ nhớ, ổ lưu trữ, kết nối mạng, thiết bị...

  DỊCH VỤ NỀN / DỊCH VỤ BÊN NGOÀI
  - DNS, đồng bộ thời gian, cơ sở dữ liệu,
    bộ giám sát tiến trình, hệ thống ghi log...
  - có thể được gọi từ một hoặc nhiều lớp ở trên
~~~

Sơ đồ là **mô hình trách nhiệm**, không phải thứ tự gọi hàm bắt buộc:

- Một chương trình có thể gọi API hệ điều hành trực tiếp, thông qua thư viện hoặc qua runtime.
- Có môi trường không có hệ điều hành đầy đủ; firmware có thể cung cấp các thao tác tối thiểu.
- Một runtime có thể quản lý nhiều tài nguyên nhưng không nhất thiết cung cấp hệ thống tệp, mạng hay quyền truy cập thiết bị.
- Container, máy ảo và sandbox có thể thay đổi **phạm vi tài nguyên nhìn thấy** và **quyền được sử dụng**. Chúng không tự động tạo ra tất cả khả năng mà chương trình mong muốn.
- Một dịch vụ ngoài tiến trình vẫn là phụ thuộc của ứng dụng dù nó được cài trên cùng một máy.

Hai câu hỏi khác nhau phải được trả lời riêng:

**“Có API không?”** là câu hỏi về giao diện và khả năng lập trình. **“API đó thực hiện thành công trong môi trường này không?”** là câu hỏi về tài nguyên, chính sách, trạng thái và lỗi khi chạy.

## 4. Giả định về hệ thống tệp

Hệ thống tệp thường được dùng để đọc cấu hình, tải tài nguyên, ghi dữ liệu, lưu tệp tạm và xuất log. Nhưng **có giao diện đọc/ghi tệp không đồng nghĩa với có một ổ đĩa cục bộ, có thể ghi và bền vững**.

### 4.1. Những giả định dễ bị bỏ qua

| Giả định | Điều có thể xảy ra |
| --- | --- |
| Đường dẫn có cùng cú pháp ở mọi nơi | Dấu phân cách, ổ đĩa, quy ước tên và đường dẫn gốc có thể khác nhau. |
| Thư mục làm việc luôn là thư mục chương trình | Tiến trình có thể được chạy từ một thư mục bất kỳ hoặc bởi trình quản lý dịch vụ. |
| Tên tệp có cách so khớp giống nhau | Có nơi phân biệt chữ hoa/thường, có nơi không; quy tắc Unicode cũng có thể khác. |
| Tệp nhìn thấy thì sẽ đọc hoặc ghi được | Quyền truy cập, khóa tệp, sandbox hoặc chính sách hệ thống có thể cản trở. |
| Dung lượng lưu trữ luôn đủ | Dung lượng, quota, inode hoặc giới hạn số tệp có thể cạn. |
| Một tệp được ghi là dữ liệu đã bền vững | Dữ liệu có thể vẫn nằm trong bộ đệm; bảo đảm độ bền phụ thuộc hệ thống và thao tác đồng bộ. |
| Việc thay thế tệp diễn ra nguyên tử | Tính nguyên tử phụ thuộc thao tác, hệ thống tệp, nền tảng và vùng lưu trữ. |
| Nội dung thư mục không đổi giữa hai lần kiểm tra | Tiến trình khác có thể thay đổi tệp, quyền hoặc liên kết tượng trưng bất kỳ lúc nào. |
| Tệp tồn tại qua lần khởi động lại | Vùng lưu trữ có thể là tạm thời, chỉ đọc, từ xa hoặc bị thay thế khi triển khai lại. |

### 4.2. Phân loại dữ liệu theo yêu cầu lưu trữ

Trước khi chọn đường dẫn, nên xác định loại dữ liệu:

| Dữ liệu | Nhu cầu phổ biến | Quyết định thiết kế |
| --- | --- | --- |
| **Mã và tài nguyên đóng gói** | Đọc được, ít thay đổi lúc chạy | Không mặc định thư mục cài đặt có quyền ghi. |
| **Cấu hình** | Đọc đúng phiên bản, kiểm soát quyền | Có thể lấy từ tệp, biến môi trường hoặc dịch vụ cấu hình. |
| **Dữ liệu cần bền vững** | Không mất khi tiến trình kết thúc hoặc triển khai lại | Xác định kho lưu trữ, chính sách sao lưu và bảo đảm ghi. |
| **Bộ đệm và tệp tạm** | Dung lượng giới hạn, có thể dọn dẹp | Đặt tại vùng phù hợp; xử lý khi bị xóa bất ngờ. |
| **Nhật ký** | Có thể chẩn đoán lỗi | Có thể ghi ra luồng chuẩn để hệ thống vận hành thu thập; không mặc định có tệp log cục bộ. |

Một cách thiết kế đơn giản là để môi trường cung cấp các vị trí riêng cho **cấu hình**, **dữ liệu bền vững** và **tệp tạm**. Chương trình kiểm tra và sử dụng những vị trí đó theo chính sách đã định, thay vì gắn cứng một đường dẫn duy nhất.

### 4.3. Ví dụ: ghi báo cáo tránh để lại tệp hoàn chỉnh giả

Mã giả độc lập ngôn ngữ:

~~~text
function publishReport(dataDirectory, report):
    requireDirectoryWritable(dataDirectory)
    temp = createUniqueTemporaryFile(inDirectory = dataDirectory)

    try:
        writeAll(temp, serialize(report))
        flushAndClose(temp)

        # Chỉ sử dụng nếu nền tảng và hệ thống tệp
        # hỗ trợ cách thay thế phù hợp với yêu cầu.
        replaceDestination(temp, joinPath(dataDirectory, "report.dat"))
    catch error:
        removeTemporaryFileIfPresent(temp)
        reportFailure(error)
~~~

Ở ví dụ này, tệp tạm đặt trong cùng thư mục với tệp đích để **tăng khả năng** dùng cơ chế thay thế nguyên tử trên những hệ thống hỗ trợ. Tuy nhiên, **thay thế nguyên tử và ghi bền vững là hai bảo đảm khác nhau**. Nếu ứng dụng cần an toàn trước mất điện hoặc sự cố máy, phải nghiên cứu bảo đảm của thao tác, hệ thống tệp và cơ chế đồng bộ dữ liệu/metadata trên nền tảng cụ thể.

Ngay cả bước kiểm tra thư mục có thể ghi chỉ phản ánh trạng thái tại một thời điểm; thư mục có thể đổi quyền hoặc đầy ngay trước thao tác ghi. Cần xử lý lỗi trực tiếp khi ghi.

## 5. Giả định về mạng

Mạng cho phép chương trình trao đổi dữ liệu với tiến trình khác hoặc hệ thống bên ngoài. Một API kết nối mạng khả dụng **không bảo đảm** thiết bị có kết nối Internet, tên miền có thể phân giải, máy đích sẵn sàng hoặc yêu cầu được xử lý chính xác một lần.

### 5.1. Phân biệt các tầng của một lần gọi mạng

~~~text
Ứng dụng muốn gọi một dịch vụ
       |
       v
Xác định đích (tên miền / địa chỉ / cổng)
       |
       v
Phân giải tên nếu cần
       |
       v
Thiết lập kết nối hoặc gửi gói tin
       |
       v
Xác thực và bảo vệ kết nối nếu giao thức yêu cầu
       |
       v
Trao đổi dữ liệu theo giao thức ứng dụng
       |
       v
Diễn giải phản hồi / lỗi / hết thời gian chờ
~~~

Mỗi bước có điều kiện riêng. Ví dụ, tên miền phân giải thành công chỉ xác nhận có kết quả phân giải tại thời điểm đó; không chứng minh máy đích đang nhận kết nối. Thiết lập kết nối thành công cũng không bảo đảm yêu cầu nghiệp vụ sẽ hoàn thành.

### 5.2. Các giả định thường gặp

| Nhóm | Giả định | Cách nhìn đúng hơn |
| --- | --- | --- |
| **Hiện diện** | Máy có giao diện mạng thì truy cập được dịch vụ. | Mạng có thể bị cô lập, định tuyến không tới đích hoặc bị chặn theo chính sách. |
| **Tên và địa chỉ** | Tên miền luôn trả về một địa chỉ cố định. | Kết quả DNS có thể thay đổi, có nhiều địa chỉ và có thời hạn lưu bộ đệm. |
| **Kết nối** | Kết nối mở được sẽ luôn duy trì. | Kết nối có thể bị ngắt, chuyển tuyến, hết hạn hoặc chịu giới hạn tài nguyên. |
| **Bảo mật** | Có kết nối là đủ an toàn. | Giao thức có thể cần TLS, xác thực danh tính máy chủ và kiểm tra chứng chỉ. |
| **Thời gian** | Lệnh gửi/nhận sẽ sớm trả về. | Cần thời gian chờ và khả năng hủy; thao tác có thể chậm bất thường. |
| **Kết quả** | Hết thời gian chờ tức là bên nhận chưa xử lý. | Bên nhận có thể đã hoàn tất nhưng phản hồi bị mất trên đường về. |
| **Thử lại** | Gửi lại yêu cầu luôn an toàn. | Yêu cầu có tác dụng phụ có thể thực thi lặp nếu không có cơ chế chống trùng. |
| **Dung lượng** | Độ trễ và băng thông ổn định. | Có thể nghẽn mạng, mất gói, biến động độ trễ và giới hạn tốc độ. |

Trong một số môi trường, chương trình chỉ được giao tiếp qua **proxy**, API nền tảng hoặc giao diện được cho phép; việc mở socket trực tiếp có thể bị hạn chế. Cùng một ứng dụng có thể sử dụng mạng được trên máy chủ nhưng không có quyền tương ứng trong một sandbox.

### 5.3. Ví dụ: gọi dịch vụ với thời gian chờ và chính sách thử lại

~~~text
function fetchStatus(endpoint, deadline):
    attempts = 0

    while attempts < MAX_ATTEMPTS and timeRemaining(deadline) > 0:
        attempts = attempts + 1

        try:
            return sendReadOnlyRequest(
                endpoint,
                timeout = min(PER_ATTEMPT_TIMEOUT, timeRemaining(deadline))
            )
        catch transientNetworkError:
            if attempts == MAX_ATTEMPTS:
                break
            waitWithBackoffAndJitter(deadline)

    return UNAVAILABLE
~~~

Đây là mã giả, minh họa ý tưởng **giới hạn tổng thời gian, số lần thử và khoảng nghỉ giữa các lần thử**. Ví dụ sử dụng yêu cầu đọc, giả định việc gửi lại được phép. Với thao tác như tạo đơn hàng hoặc trừ tiền, cần thiết kế khóa chống trùng, mã định danh yêu cầu hoặc cơ chế tương đương theo hợp đồng của dịch vụ; không tự động thử lại tùy tiện.

Khi chương trình nhận lỗi, phải phân biệt **không kết nối được**, **lỗi xác thực**, **dịch vụ từ chối**, **phản hồi không hợp lệ** và **hết thời gian chờ**. Những lỗi này có nguyên nhân và cách khắc phục khác nhau.

## 6. Giả định về thiết bị

Thiết bị có thể là màn hình, bàn phím, camera, máy in, cảm biến, ổ lưu trữ, bộ điều khiển, thiết bị qua cổng nối tiếp hoặc thiết bị ảo. Chương trình thường tiếp cận chúng qua API nền tảng, hệ điều hành, driver hoặc một dịch vụ trung gian.

**Thiết bị hiện diện về vật lý không đồng nghĩa với việc tiến trình có thể sử dụng được.** Ngoài kết nối, chương trình còn phụ thuộc vào driver, quyền, giao thức, trạng thái sẵn sàng và khả năng thiết bị bị ngắt kết nối trong lúc chạy.

| Giả định | Tình huống phá vỡ giả định | Ứng xử phù hợp |
| --- | --- | --- |
| Có thiết bị cần thiết | Máy chạy không có camera hoặc cổng nối tiếp | Phát hiện khả năng; báo thiếu tính năng hoặc dùng mô phỏng nếu phù hợp. |
| Có đủ quyền | Trình duyệt yêu cầu người dùng cấp quyền; tiến trình bị giới hạn truy cập | Yêu cầu/quản lý quyền theo cơ chế nền tảng; xử lý tình huống bị từ chối. |
| Thiết bị tương thích | Phiên bản driver hoặc giao thức không khớp | Kiểm tra đặc tính và phiên bản hỗ trợ. |
| Thiết bị luôn gắn kết | USB hoặc thiết bị mạng bị rút; đầu cuối khởi động lại | Phát hiện mất kết nối và xác định lúc nào được kết nối lại. |
| I/O luôn tức thời | Máy in bận; thiết bị cảm biến phản hồi chậm | Dùng hàng đợi hoặc thời gian chờ khi phù hợp. |
| Kết quả luôn hợp lệ | Cảm biến gửi dữ liệu lỗi hoặc nằm ngoài khoảng đo | Kiểm tra định dạng, giới hạn và trạng thái chất lượng dữ liệu. |

### Ví dụ: ứng dụng theo dõi nhiệt độ

Một hệ thống theo dõi nhiệt độ có thể chạy trong nhiều hoàn cảnh:

- **Thiết bị nhúng:** đọc trực tiếp cảm biến qua driver hoặc bus phần cứng.
- **Máy tính điều hành:** lấy dữ liệu từ thiết bị qua USB, cổng nối tiếp hoặc mạng nội bộ.
- **Môi trường kiểm thử:** dùng nguồn dữ liệu giả lập, không cần cảm biến thật.

Từ góc độ thiết kế, nghiệp vụ có thể định nghĩa thao tác **readTemperature()** với hợp đồng rõ ràng: đơn vị đo, thời điểm đọc, khoảng giá trị hợp lệ, loại lỗi và thời gian chờ. Lớp tương tác thiết bị đảm nhận cách thu được dữ liệu theo từng môi trường.

~~~text
                 Ứng dụng cảnh báo nhiệt độ
                           |
                  readTemperature()
                           |
               +-----------+-----------+
               |                       |
         Adapter thiết bị        Adapter mô phỏng
               |                       |
       Driver / API nền tảng      Dữ liệu thử nghiệm
               |
         Cảm biến thực tế
~~~

Thiết kế này tách **quy tắc nghiệp vụ** khỏi **cách môi trường cung cấp dữ liệu**. Nó không làm biến mất lỗi thiết bị; thay vào đó giúp xác định rõ lỗi nào ứng dụng cần xử lý và có thể kiểm thử khi chưa có phần cứng.

Trong hệ thống có yêu cầu thời gian thực, còn phải xác định giới hạn độ trễ và cách thiết bị báo trạng thái; chỉ kiểm tra kết quả trung bình là chưa đủ.

## 7. Giả định về dịch vụ nền

**Dịch vụ nền** ở đây là thành phần hỗ trợ hoạt động của chương trình nhưng không nhất thiết thuộc cùng tiến trình. Nó có thể chạy trên cùng máy, trong môi trường hệ điều hành, trong một container khác hoặc trên máy chủ từ xa.

Các ví dụ thường gặp:

| Dịch vụ/khả năng | Ứng dụng có thể phụ thuộc vào | Điều không nên mặc định |
| --- | --- | --- |
| **Phân giải tên** | Bộ phân giải DNS hoặc dịch vụ định danh được cấu hình | Phải có một tiến trình DNS riêng chạy trên máy; thực tế cách cung cấp có thể khác nhau. |
| **Đồng hồ và đồng bộ thời gian** | Đồng hồ hệ thống có độ chính xác phù hợp | Giờ hệ thống luôn chính xác hoặc không bao giờ nhảy. |
| **Ghi log/giám sát** | Bộ thu log, metric, trace; giao diện ghi thông tin | Ghi ra tệp cục bộ là đã được thu thập và lưu bền vững. |
| **Quản lý tiến trình** | Bộ giám sát khởi động lại tiến trình khi cần | Runtime bên trong tiến trình có thể tự khởi động lại sau khi tiến trình đã chết. |
| **Quản lý thông tin xác thực** | Kho bí mật, dịch vụ cấp token, chứng chỉ, cơ chế danh tính | Bí mật và chứng chỉ luôn được cài sẵn trong tệp của ứng dụng. |
| **Lưu dữ liệu/nhắn tin** | Cơ sở dữ liệu, hàng đợi, bộ nhớ đệm dùng chung | Dịch vụ đã được cấu hình thì chắc chắn đang sẵn sàng xử lý. |
| **Công việc định kỳ** | Bộ lập lịch của ứng dụng, hệ điều hành hoặc nền tảng | Việc lên lịch và bảo đảm thực hiện đúng một lần là tương đương nhau. |

### 7.1. Phân biệt dịch vụ của runtime và dịch vụ bên ngoài

Runtime có thể có **hàng đợi công việc nội bộ**, **bộ lập lịch tác vụ**, **bộ quản lý bộ nhớ** hoặc **cơ chế xử lý lỗi**. Nhưng một **cơ sở dữ liệu ngoài tiến trình**, **hệ thống DNS**, **bộ điều phối triển khai** hay **dịch vụ giám sát tiến trình** không mặc nhiên là bộ phận của runtime.

Để mô tả chính xác, hãy nói rõ:

- Dịch vụ chạy **trong hay ngoài tiến trình**?
- Dịch vụ được **runtime**, **thư viện/framework**, **hệ điều hành** hay **hệ thống vận hành** cung cấp?
- Ai chịu trách nhiệm **khởi động, cấu hình, cấp quyền, giám sát và khôi phục** nó?

Ranh giới này quan trọng khi xử lý sự cố. Nếu một dịch vụ bên ngoài chưa hoạt động, sửa logic cấp phát bộ nhớ của runtime sẽ không giải quyết được nguyên nhân.

### 7.2. “Đã khởi động” khác “đã sẵn sàng”

Giả sử một dịch vụ xử lý yêu cầu cần cơ sở dữ liệu. Có thể xảy ra trình tự:

~~~text
Tiến trình ứng dụng được tạo
       |
       v
Runtime khởi tạo xong
       |
       v
Ứng dụng đọc cấu hình
       |
       v
Cơ sở dữ liệu chưa nhận kết nối
       |
       +--> Ứng dụng chưa sẵn sàng phục vụ
       |
       v
Kết nối được, kiểm tra yêu cầu tối thiểu
       |
       v
Ứng dụng báo sẵn sàng
~~~

Tùy kiến trúc, ứng dụng có thể chủ động chờ phụ thuộc tối quan trọng hoặc tạm phục vụ các chức năng không cần phụ thuộc đó. Phải quy định **thế nào là sẵn sàng** theo nhu cầu nghiệp vụ, tránh đánh đồng với việc tiến trình còn sống.

Khi dịch vụ nền mất kết nối sau thời điểm sẵn sàng, ứng dụng vẫn cần xử lý thất bại ngay tại thao tác. Đối với hệ thống phân tán, một số yêu cầu có thể hoàn tất một phần, bị trùng hoặc cần thực hiện lại theo quy tắc nghiệp vụ.

### 7.3. Trường hợp đồng hồ hệ thống

Đồng hồ cũng là một phụ thuộc môi trường dễ bị bỏ qua:

- **Thời gian lịch** phục vụ dấu thời gian, báo cáo, chứng chỉ và sự kiện theo ngày. Nó có thể được hiệu chỉnh bởi hệ thống.
- **Đồng hồ đơn điệu**, nếu nền tảng cung cấp với ngữ nghĩa phù hợp, thường thích hợp hơn để đo khoảng thời gian và thời hạn vì không nhảy theo việc chỉnh giờ lịch.

Không nên dùng chênh lệch thời gian lịch để suy ra một thao tác chắc chắn đã kéo dài bao lâu trong mọi môi trường. Cũng không nên mặc định đồng hồ trên hai máy luôn đồng bộ tuyệt đối.

## 8. Cùng một chương trình, giả định khác nhau theo môi trường

Những môi trường dưới đây chỉ là **mẫu hình thường gặp**, không phải quy luật tuyệt đối. Quyền và khả năng cụ thể phụ thuộc cách triển khai.

| Môi trường | Hệ thống tệp | Mạng | Thiết bị | Dịch vụ nền |
| --- | --- | --- | --- | --- |
| **Ứng dụng máy cá nhân** | Có thể có thư mục người dùng và vùng dữ liệu; quyền khác nhau theo người chạy | Có thể mất kết nối, chịu proxy hoặc tường lửa | Có thể truy cập thiết bị được hệ thống cho phép | Dùng dịch vụ OS hoặc ứng dụng cài riêng; không giả định luôn hoạt động |
| **Dịch vụ máy chủ** | Có thể có ổ bền vững và vùng tạm; cần xét quyền và quota | Phụ thuộc mạng nội bộ, DNS và dịch vụ khác | Thường không dựa vào thiết bị tương tác tại chỗ | Có thể do trình quản lý dịch vụ giám sát |
| **Container** | Thấy một hệ thống tệp theo cấu hình; dữ liệu có thể mất khi bản chạy bị thay thế nếu không có lưu trữ phù hợp | Mạng, DNS và cổng phụ thuộc cấu hình | Chỉ thấy thiết bị được cấp quyền | Dịch vụ khác có vòng đời và mức sẵn sàng riêng |
| **Trình duyệt/sandbox** | Thường qua API lưu trữ và cơ chế cấp quyền do nền tảng kiểm soát | Có chính sách truy cập và giới hạn API | Thường cần API và quyền rõ ràng | Hạn chế khả năng quản lý tiến trình/dịch vụ hệ thống |
| **Thiết bị nhúng** | Có thể không có hệ thống tệp đầy đủ | Có thể không có mạng hoặc chỉ dùng giao thức chuyên biệt | Thiết bị ngoại vi là thành phần chính | Một số cơ chế do firmware hoặc môi trường thời gian thực đảm nhiệm |

Ví dụ, một ứng dụng viết log vào đường dẫn tuyệt đối trên máy phát triển có thể thất bại khi chạy trong container chỉ có quyền ghi ở một vùng cụ thể. Chuyển chương trình vào container **không đồng nghĩa** tự có lưu trữ bền vững hoặc tự có dịch vụ DNS hoạt động theo đúng cấu hình cần thiết.

## 9. Chuyển giả định thành hợp đồng triển khai

Một **hợp đồng môi trường** mô tả rõ điều kiện để chương trình hoạt động đúng. Nó nên ghi cả nhu cầu bắt buộc, giới hạn và hành vi khi điều kiện không còn đúng.

Ví dụ cho một dịch vụ tạo báo cáo:

| Phụ thuộc | Yêu cầu cụ thể | Thời điểm kiểm tra | Khi thất bại |
| --- | --- | --- | --- |
| **Thư mục dữ liệu** | Ghi được, đủ dung lượng cho báo cáo tối đa theo cấu hình | Khi khởi tạo và mỗi lần ghi | Từ chối tạo báo cáo, giữ thông tin lỗi, tránh công bố tệp dở dang |
| **Dịch vụ dữ liệu** | Địa chỉ/cổng được cấu hình, xác thực hợp lệ | Lúc báo sẵn sàng và tại mỗi lần truy vấn | Trả lỗi phù hợp hoặc chuyển trạng thái suy giảm, không trả dữ liệu giả |
| **Mạng** | Truy cập được dịch vụ đích qua chính sách mạng hiện hành | Mỗi lần cần gửi | Áp dụng thời hạn, số lần thử phù hợp và ghi nhận nguyên nhân |
| **Kho thông tin xác thực** | Cấp được thông tin có quyền tối thiểu cần thiết | Khi cần lấy/cập nhật thông tin | Không ghi bí mật vào log; báo lỗi hoặc tạm ngừng chức năng phụ thuộc |
| **Bộ thu log** | Tiếp nhận được sự kiện theo chính sách hệ thống | Trong khi chạy | Có quy tắc rõ ràng về mất log, bộ đệm và giới hạn dung lượng |

Một cách kiểm tra có hệ thống:

1. **Liệt kê mọi điểm tương tác với môi trường:** mở tệp, ghi tệp, kết nối mạng, truy cập thiết bị, tra thông tin xác thực, dùng thời gian và gọi dịch vụ nền.
2. **Phân loại phụ thuộc bắt buộc hoặc tùy chọn:** thiếu phụ thuộc bắt buộc có thể khiến ứng dụng không nên nhận công việc; thiếu tính năng tùy chọn có thể cho phép hoạt động suy giảm.
3. **Xác định chủ sở hữu:** bên nào cung cấp, cấu hình, cấp quyền và vận hành phụ thuộc đó.
4. **Quy định hợp đồng sử dụng:** tên/đường dẫn, định dạng, quyền, giới hạn, thời hạn, thứ tự, tính nhất quán và yêu cầu bảo mật.
5. **Kiểm tra ở thời điểm thích hợp:** phát hiện lỗi cấu hình sớm, đồng thời xử lý lỗi tại từng thao tác vì trạng thái có thể thay đổi.
6. **Thiết kế phản ứng với lỗi:** báo rõ lỗi, đóng tài nguyên, dừng, thử lại có giới hạn, chuyển hướng hoặc dùng phương án dự phòng khi nghiệp vụ cho phép.
7. **Quan sát và kiểm thử:** log có ngữ cảnh, metric về thời gian chờ/lỗi, mô phỏng mất quyền, đứt mạng, hết dung lượng và ngắt thiết bị.

### 9.1. Mô hình kiểm tra khả năng ở ranh giới môi trường

~~~text
                     YÊU CẦU CHỨC NĂNG
                             |
                             v
                   Có khả năng cần thiết?
                        /          \
                     Không          Có
                       |             |
              Bắt buộc hay tùy chọn? |
                /          \         |
          Bắt buộc       Tùy chọn     |
             |              |        |
       Báo không sẵn    Chế độ suy    |
         sàng / lỗi     giảm phù hợp  |
                                     v
                         Thực hiện thao tác
                                     |
                          +----------+---------+
                          |                    |
                        Thành công          Thất bại
                          |                    |
                      Xử lý kết quả     Phân loại lỗi và
                                        áp dụng chính sách
~~~

Các kiểm tra này **không loại bỏ được** tình huống tài nguyên thay đổi giữa lúc kiểm tra và lúc sử dụng. Ví dụ: thăm dò một thiết bị thành công nhưng thiết bị có thể bị rút ngay sau đó. Thiết kế đúng luôn xử lý cả lỗi trong thao tác thực tế.

## 10. Tình huống tổng hợp: một chương trình chuyển từ máy cá nhân lên máy chủ

Một chương trình ban đầu chạy theo lệnh trên máy cá nhân:

~~~text
loadConfig("./settings.conf")
readRecords("./input.csv")
sendResults("report.example", port)
writeLog("./run.log")
~~~

*Đây là mã giả minh họa phụ thuộc môi trường, không phải cú pháp của một ngôn ngữ cụ thể.*

Trên máy cá nhân, chương trình chạy được vì thư mục làm việc có các tệp, mạng cho phép đi ra ngoài và thư mục hiện tại có quyền ghi. Khi chạy trong một môi trường triển khai khác, bốn giả định có thể hỏng độc lập:

- Đường dẫn **./settings.conf** và **./input.csv** phụ thuộc thư mục làm việc, nội dung tệp và cơ chế đóng gói.
- Tên **report.example** phụ thuộc phân giải tên, chính sách mạng, máy đích và giao thức kết nối.
- Đường dẫn **./run.log** phụ thuộc quyền ghi, dung lượng và chiến lược thu thập log.
- Nếu chương trình chạy theo lịch, còn có giả định về bộ lập lịch, quyền của tài khoản thực thi và việc xử lý một lần chạy thất bại.

Thiết kế thích nghi hơn là để môi trường cung cấp **đường dẫn đầu vào**, **địa chỉ dịch vụ**, **đích ghi log** và **chính sách chạy**, sau đó chương trình kiểm tra hợp lệ và xử lý lỗi theo từng phụ thuộc. Khi dùng dịch vụ nền bên ngoài, phải chỉ rõ ranh giới trách nhiệm và trạng thái sẵn sàng của chúng.

Sự thay đổi này **không bắt buộc thay đổi thuật toán xử lý bản ghi**. Phần cần thay đổi chủ yếu là cách mô tả và sử dụng các phụ thuộc môi trường.

## 11. Các hiểu lầm cần tránh

**“Có API hệ thống tệp nghĩa là có thể ghi bất kỳ đường dẫn nào.”**  
API chỉ cho phép *yêu cầu* thao tác. Kết quả chịu ảnh hưởng bởi quyền, quota, kiểu lưu trữ và trạng thái hiện tại.

**“Máy có mạng nghĩa là Internet hoạt động.”**  
Khả năng kết nối phụ thuộc phân giải tên, định tuyến, chính sách, máy đích và giao thức. Mạng có thể chỉ tồn tại trong một vùng giới hạn.

**“Đã thấy thiết bị lúc khởi động thì lúc nào cũng đọc được.”**  
Thiết bị có thể bị rút, mất nguồn, đổi trạng thái hoặc hết quyền. Lỗi cần được xử lý ở từng thao tác.

**“Dịch vụ nền chạy cùng máy thì thuộc runtime.”**  
Ranh giới tiến trình và quyền sở hữu quan trọng hơn vị trí vật lý. Dịch vụ do hệ điều hành hay nền tảng vận hành vẫn có vòng đời độc lập.

**“Tiến trình sống nghĩa là dịch vụ đã sẵn sàng.”**  
Ứng dụng có thể đã chạy nhưng thiếu cơ sở dữ liệu, mạng, dữ liệu cấu hình hoặc tài nguyên bắt buộc.

**“Phát hiện khả năng trước là đủ.”**  
Thăm dò trước giúp báo lỗi sớm, nhưng không thay thế được việc xử lý thất bại tại thời điểm sử dụng.

**“Mỗi lần mạng báo lỗi chỉ cần thử lại.”**  
Thử lại có thể gây trùng thao tác, tăng tải và làm quá hạn xử lý. Chỉ thử lại theo hợp đồng của thao tác, với thời gian và số lần giới hạn.

## 12. Ghi nhớ cốt lõi

Runtime của chương trình hoạt động **trên những lớp môi trường có ranh giới và giới hạn riêng**. Hệ thống tệp, mạng, thiết bị và dịch vụ nền không phải những khả năng luôn sẵn có chỉ vì chương trình đã bắt đầu chạy.

Để thiết kế phần mềm có thể triển khai và vận hành đáng tin cậy, hãy:

1. **Nêu rõ giả định** về sự tồn tại, quyền, ngữ nghĩa, giới hạn và vòng đời của từng tài nguyên.
2. **Xác định đúng lớp chịu trách nhiệm**: ứng dụng, runtime/thư viện, hệ điều hành/firmware, thiết bị hay dịch vụ ngoài tiến trình.
3. **Kiểm tra và xử lý lỗi trong suốt thời gian chạy**, kể cả khi việc kiểm tra ban đầu đã thành công.
4. **Đặt chính sách dự phòng và quan sát** theo nhu cầu nghiệp vụ, thay vì giả định mọi điều kiện sẽ luôn đúng.

Những nguyên tắc này áp dụng xuyên suốt từ công cụ chạy một lần, dịch vụ máy chủ và môi trường sandbox đến chương trình nhúng, **không phụ thuộc một ngôn ngữ lập trình riêng**.
