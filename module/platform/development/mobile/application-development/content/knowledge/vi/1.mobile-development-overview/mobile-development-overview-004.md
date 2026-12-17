# Ràng buộc về màn hình, kết nối mạng, pin và tài nguyên

Ứng dụng di động chạy trên một thiết bị mà kích thước hiển thị, chất lượng kết nối, dung lượng pin và năng lực xử lý đều có giới hạn và thay đổi theo hoàn cảnh. Một chức năng hoạt động tốt trên điện thoại cao cấp có Wi-Fi ổn định chưa chắc sử dụng được trên điện thoại nhỏ, sóng yếu, gần hết pin. Vì vậy, thiết kế ứng dụng Android và iOS cần bắt đầu từ những ràng buộc này, thay vì chỉ thu nhỏ giao diện của ứng dụng máy tính.

Bài học thuộc chương **Tổng quan di động**, tập trung vào cách các giới hạn vật lý và chính sách của hệ điều hành ảnh hưởng đến trải nghiệm, kiến trúc dữ liệu, tác vụ nền và kiểm thử. Đây là nền tảng để lựa chọn SDK gốc hoặc công nghệ đa nền tảng một cách có cơ sở.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao kích thước màn hình, mật độ điểm ảnh, vùng an toàn, hướng xoay và cỡ chữ hệ thống làm thay đổi bố cục và tương tác.
2. Thiết kế luồng dữ liệu có khả năng chịu mất mạng, độ trễ lớn, yêu cầu gửi lặp và xung đột khi đồng bộ.
3. Phân biệt công việc cần chạy ngay trước mắt người dùng với công việc có thể giao hệ điều hành lên lịch để tiết kiệm pin.
4. Nhận diện nguồn tiêu thụ CPU, RAM, GPU, lưu trữ và dữ liệu mạng; lựa chọn kỹ thuật giảm tải phù hợp.
5. Lập kế hoạch kiểm thử trên thiết bị và trong điều kiện bất lợi, đồng thời hiểu các giới hạn vẫn tồn tại khi dùng Flutter hoặc React Native.

## 2. Các ràng buộc tương tác với nhau như thế nào?

| Ràng buộc | Dấu hiệu trong thực tế | Hậu quả nếu bỏ qua | Hướng thiết kế |
|---|---|---|---|
| **Màn hình** | Điện thoại nhỏ, màn hình gập, tablet, xoay ngang, phóng to chữ | Chữ bị cắt, nút khuất sau bàn phím, thao tác khó, giao diện không tiếp cận được | Bố cục thích ứng, vùng an toàn, cuộn hợp lý, hỗ trợ trợ năng |
| **Mạng** | Mất sóng, chuyển Wi-Fi sang mạng di động, độ trễ cao, kết nối bị chặn | Mất dữ liệu nhập, gửi lặp đơn hàng, giao diện treo | Lưu cục bộ, trạng thái đồng bộ rõ ràng, retry có kiểm soát |
| **Pin** | Chế độ tiết kiệm pin, ứng dụng bị hạn chế chạy nền, thiết bị nóng | Tốn pin, tác vụ nền bị trì hoãn, tải lên dở dang | Gom công việc, ưu tiên sự kiện, dùng bộ lập lịch của hệ điều hành |
| **Tài nguyên** | RAM ít, bộ nhớ gần đầy, CPU/GPU yếu, thiết bị bị giảm xung vì nóng | Giật khung hình, tải ảnh gây văng ứng dụng, dữ liệu chưa lưu bị mất | Phân trang, giảm kích thước ảnh, giới hạn cache, lưu trạng thái bền vững |

Các ràng buộc không độc lập. Ví dụ, tải hàng loạt ảnh độ phân giải cao vừa tốn dữ liệu và pin, vừa làm tăng bộ nhớ sử dụng và thời gian giải mã ảnh. Nếu giao diện liên tục thử tải lại khi mất mạng, ứng dụng có thể tiêu hao thêm pin trong khi vẫn không phục vụ được người dùng.

Một quy tắc thiết kế hữu ích là: **mọi thao tác quan trọng phải có kết quả rõ ràng cho người dùng, ngay cả khi điều kiện mạng hoặc vòng đời ứng dụng thay đổi**. Kết quả đó có thể là “đã lưu trên máy, đang chờ đồng bộ”, chứ không nhất thiết là “máy chủ đã nhận”.

## 3. Màn hình: ít không gian, nhiều cấu hình, tương tác bằng chạm

### 3.1. Kích thước logic khác với số điểm ảnh vật lý

Điện thoại có màn hình độ phân giải cao không đồng nghĩa với việc có nhiều không gian bố cục. Hệ điều hành quy đổi điểm ảnh vật lý sang đơn vị logic để nội dung có kích thước tương đối ổn định trên các mật độ màn hình khác nhau:

- **Android:** dùng dp cho kích thước bố cục và sp cho chữ; sp chịu ảnh hưởng của thiết lập cỡ chữ người dùng.
- **iOS:** dùng point cho bố cục; kích thước chữ cần hỗ trợ Dynamic Type và cài đặt trợ năng.
- **Ảnh bitmap:** có kích thước theo pixel. Không nên giải mã một ảnh rất lớn chỉ để vẽ thành hình thu nhỏ trên màn hình.

Trong Android, quan hệ gần đúng là:

\[
\text{pixel vật lý} = \text{dp} \times \text{hệ số mật độ}
\]

Với iOS, số pixel vật lý của một chiều cũng liên quan đến kích thước theo point và hệ số hiển thị. Các công thức này giúp hiểu đơn vị đo, **không** phải lời khuyên tự đổi mọi kích thước thành pixel. Khi làm bố cục, hãy sử dụng đơn vị và API của framework.

### 3.2. Bố cục phải thích ứng theo không gian thực có

Cùng một màn hình “Danh sách công việc” có thể cần:

- **Điện thoại hẹp:** một cột danh sách; chạm vào một mục để mở màn hình chi tiết.
- **Màn hình rộng hoặc tablet:** danh sách bên trái, chi tiết ở bên phải; tận dụng không gian mà không kéo dòng chữ quá dài.
- **Màn hình gập hoặc nhiều cửa sổ:** bố cục cập nhật khi kích thước cửa sổ thay đổi, không mặc định kích thước luôn bằng toàn màn hình.
- **Xoay ngang hoặc bật bàn phím:** biểu mẫu vẫn cuộn tới được ô đang nhập và nút xác nhận.

Nên quyết định cách bố trí theo **không gian có sẵn cho nội dung**, không chỉ theo tên thiết bị. Một ngưỡng chiều rộng có thể giúp đổi từ một sang hai cột, nhưng ngưỡng cụ thể cần được thử với nội dung thật, chữ dài và cỡ chữ lớn.

Các yếu tố dễ bị bỏ sót:

| Tình huống | Cần làm gì? |
|---|---|
| Thanh trạng thái, vùng tai thỏ, khu vực điều hướng, cạnh bo tròn | Tôn trọng safe area/window insets; chỉ vẽ tràn vùng đó khi nội dung được thiết kế phù hợp |
| Bàn phím ảo xuất hiện | Tránh che ô nhập và hành động chính; hỗ trợ cuộn/điều chỉnh kích thước |
| Người dùng tăng cỡ chữ | Cho phép văn bản xuống dòng; tránh chiều cao cố định gây cắt chữ |
| Nội dung dài hoặc bản địa hóa | Kiểm tra nhãn tiếng Việt dài, nhiều dòng; không dựa vào chuỗi ngắn lúc thiết kế |
| Chế độ tối, độ tương phản, trình đọc màn hình | Dùng màu có độ tương phản đủ, nhãn truy cập, thứ tự điều hướng hợp lý |
| Vùng chạm nhỏ, cử chỉ khó phát hiện | Tạo mục tiêu chạm đủ lớn, khoảng cách hợp lý; có nhãn hoặc dấu hiệu tương tác rõ |

Các công cụ gốc hỗ trợ trực tiếp những nhu cầu này: **Jetpack Compose** và hệ thống window insets trên Android; **SwiftUI**, safe area và Dynamic Type trên iOS. Dù chọn nền tảng nào, cần thử bằng kích thước cửa sổ và cỡ chữ thực tế.

### 3.3. Phản hồi tương tác quan trọng hơn hiệu ứng trang trí

Khi người dùng nhấn “Lưu”, giao diện cần phản hồi ngay. Nếu tác vụ yêu cầu mạng, không nên khóa toàn bộ màn hình trong lúc chờ. Hãy tách ba trạng thái:

1. **Đang xử lý trên thiết bị:** ví dụ kiểm tra dữ liệu hoặc ghi xuống cơ sở dữ liệu cục bộ.
2. **Đã ghi cục bộ:** thao tác đã an toàn trên máy, nhưng chưa chắc có trên máy chủ.
3. **Đã xác nhận từ máy chủ:** quá trình gửi và đối chiếu thành công.

Không được hiển thị “Đã đồng bộ” chỉ vì người dùng bấm nút hoặc vì điện thoại đang kết nối Wi-Fi. Trạng thái phải phản ánh kết quả thực của hệ thống.

**Ví dụ:** người dùng chụp ảnh biên bản trong kho. Thay vì hiện biểu tượng tải vô hạn khi sóng yếu, ứng dụng lưu biểu mẫu và ảnh vào nơi lưu trữ bền vững, hiển thị “Chờ gửi: 1 biên bản”, đồng thời cho phép quay lại danh sách.

## 4. Mạng: luôn giả định rằng kết nối có thể gián đoạn

### 4.1. “Có mạng” không đồng nghĩa với “truy cập được API”

Trên thiết bị di động, kết nối có thể biến đổi giữa Wi-Fi, 4G/5G và mất mạng trong cùng một phiên sử dụng. Ngoài ra còn có DNS lỗi, trang đăng nhập Wi-Fi công cộng (captive portal), máy chủ quá tải, kết nối chậm, mạng tính phí theo dung lượng hoặc yêu cầu gửi bị ngắt sau khi máy chủ đã xử lý.

Do đó:

- Sự kiện thay đổi kết nối của hệ điều hành chỉ là **tín hiệu** để cân nhắc đồng bộ, không phải bằng chứng yêu cầu HTTP sẽ thành công.
- Mỗi yêu cầu mạng cần thời gian chờ hợp lý và khả năng thất bại độc lập.
- Tránh tự động gửi lại không giới hạn; ưu tiên retry cho lỗi tạm thời và giới hạn số lần/tần suất.
- Tối ưu số request, kích thước payload, nén phù hợp và dữ liệu tải theo trang; tránh gọi API liên tục khi người dùng không cần.

### 4.2. Thiết kế offline-first cho dữ liệu cần bảo toàn

Với một ứng dụng ghi công việc ngoài hiện trường, dữ liệu người dùng vừa nhập cần được lưu xuống **bộ nhớ bền vững cục bộ** trước khi xem việc ghi nhận là thành công. Luồng gợi ý:

~~~mermaid
flowchart LR
    A["Người dùng nhập và lưu"] --> B[("Cơ sở dữ liệu cục bộ")]
    B --> C["Hàng đợi thao tác cần gửi (outbox)"]
    C --> D["Bộ lập lịch đồng bộ"]
    D --> E{"Đủ điều kiện gửi?"}
    E -- "Chưa" --> C
    E -- "Có" --> F["API máy chủ"]
    F -- "Xác nhận" --> G["Đánh dấu đã đồng bộ"]
    F -- "Xung đột" --> H["Cần giải quyết xung đột"]
    F -- "Lỗi tạm thời" --> C
~~~

Ở đây, **offline-first** không có nghĩa là mọi thông tin đều phải tải về máy. Chỉ nên lưu cục bộ phần dữ liệu cần cho trải nghiệm ngoại tuyến và được phép lưu theo yêu cầu bảo mật. Danh mục lớn có thể dùng cache giới hạn; thông tin nhạy cảm cần chính sách lưu trữ, mã hóa và xóa phù hợp.

Phân biệt ba lớp dữ liệu:

- **Dữ liệu hiển thị:** bản sao hoặc cache để giao diện có thể mở nhanh.
- **Dữ liệu người dùng đã chỉnh sửa:** bản ghi cục bộ có giá trị nghiệp vụ, không được phụ thuộc vào cache có thể bị xóa bất cứ lúc nào.
- **Outbox:** danh sách thao tác chưa có xác nhận từ máy chủ, được lưu bền vững và gửi theo thứ tự/quan hệ phụ thuộc cần thiết.

Ví dụ giả mã khi người dùng lưu một biểu mẫu:

~~~text
khi_nguoi_dung_luu(bieu_mau):
    kiểm_tra_hợp_lệ(bieu_mau)
    giao_dich_cuc_bo:
        ghi_bieu_mau(bieu_mau, trang_thai="CHO_DONG_BO")
        them_outbox(
            event_id=UUID_moi(),
            record_id=bieu_mau.id,
            thao_tac="UPSERT",
            payload=du_lieu_can_gui
        )
    giao_dien_hien_thi("Đã lưu trên thiết bị")
    yeu_cau_dong_bo_khi_du_dieu_kien()
~~~

Việc ghi biểu mẫu và outbox trong **cùng một giao dịch** tránh tình huống bản ghi đã lưu nhưng thao tác gửi bị thất lạc. Tùy ứng dụng, Android có thể dùng Room/SQLite, iOS có thể dùng Core Data/SwiftData/SQLite; cần chọn cơ chế có giao dịch và lưu trữ đáp ứng yêu cầu thực tế.

### 4.3. Gửi lặp, retry và tính nhất quán

Giả sử ứng dụng gửi yêu cầu tạo phiếu, máy chủ tạo phiếu thành công nhưng phản hồi bị mất. Nếu ứng dụng gửi lại một yêu cầu tạo mới hoàn toàn, có thể xuất hiện **hai phiếu giống nhau**. Đây là lý do không thể chỉ “bắt lỗi rồi gửi lại”.

Một giao thức đồng bộ an toàn cần phối hợp phía ứng dụng **và** máy chủ:

1. Mỗi thao tác ghi có **ID bất biến** (chẳng hạn UUID) và khóa chống xử lý trùng (idempotency key); máy chủ lưu kết quả tương ứng để yêu cầu lặp nhận lại cùng kết quả.
2. Chỉ xóa mục outbox sau khi có xác nhận đáng tin cậy; việc đánh dấu thành công và cập nhật dữ liệu cục bộ cần nhất quán.
3. Với lỗi tạm thời như timeout, mất kết nối, HTTP 429 hoặc một số lỗi 5xx, retry có **exponential backoff**, giới hạn tối đa và jitter; tôn trọng Retry-After khi được máy chủ cung cấp.
4. Với lỗi dữ liệu không hợp lệ (thường là 4xx), không retry vô hạn. Với lỗi xác thực, xử lý lại phiên đăng nhập/token theo thiết kế bảo mật.
5. Khi dữ liệu đã thay đổi trên máy chủ, dùng phiên bản bản ghi, ETag/If-Match hoặc cơ chế tương đương để phát hiện **xung đột**. Giải quyết theo quy tắc nghiệp vụ đã thống nhất, thay vì mặc định thời gian từ đồng hồ điện thoại luôn chính xác.

Ví dụ nhịp retry có thể tính như sau, với các tham số do sản phẩm chọn:

\[
t_k = \min(t_{\max},\ t_0 \times 2^k) + \operatorname{jitter}_k
\]

Trong đó, \(t_0\) là khoảng chờ ban đầu, \(t_{\max}\) là mức giới hạn và jitter là thành phần ngẫu nhiên nhỏ giúp nhiều thiết bị không đồng loạt thử lại. Công thức là **một chiến lược tham khảo**, không phải lịch chạy chính xác mà hệ điều hành bảo đảm.

| Trạng thái | Cách ứng dụng nên xử lý |
|---|---|
| Mất mạng hoặc timeout | Giữ dữ liệu trong outbox; báo “Chờ đồng bộ”; gửi lại có kiểm soát |
| Máy chủ xác nhận đã nhận | Đánh dấu bản ghi đã đồng bộ và ghi nhận phiên bản/trạng thái máy chủ |
| Máy chủ trả về xung đột phiên bản | Giữ bản sửa cục bộ; tải dữ liệu liên quan để hợp nhất hoặc yêu cầu người dùng chọn |
| Dữ liệu bị từ chối vì sai quy tắc | Thông báo lỗi có thể sửa; không âm thầm thử vô hạn |
| Người dùng đăng xuất khi còn thao tác chờ | Có chính sách rõ ràng cho dữ liệu chưa gửi, tránh lộ dữ liệu giữa các tài khoản |

**Lưu ý bảo mật:** truyền qua HTTPS/TLS, lưu thông tin xác thực bằng kho bí mật phù hợp của hệ điều hành (Android Keystore, iOS Keychain theo thiết kế), không ghi token hoặc dữ liệu nhạy cảm vào log. Dữ liệu được lưu ngoại tuyến cũng cần chính sách bảo vệ khi mất thiết bị.

## 5. Pin và tác vụ nền: hệ điều hành kiểm soát thời điểm được chạy

### 5.1. Những hoạt động làm tăng tiêu thụ năng lượng

Các nguồn thường gặp gồm:

- Duy trì GPS/vị trí chính xác liên tục khi không cần.
- Quét hoặc gọi mạng quá thường xuyên, đặc biệt lúc sóng yếu.
- Thức CPU để xử lý công việc nhỏ lẻ thay vì gom thành đợt.
- Hiệu ứng vẽ lại liên tục, phát video hoặc xử lý ảnh nặng khi màn hình đang hoạt động.
- Tải đi tải lại cùng dữ liệu hoặc hình ảnh có thể cache.
- Giữ tác vụ sống trong nền chỉ để kiểm tra xem “đã có việc mới chưa”.

Để giảm tải, ưu tiên luồng dựa trên sự kiện, giới hạn tần suất cập nhật, kết hợp nhiều mục gửi trong một đợt khi phù hợp, chỉ yêu cầu vị trí/độ chính xác cần thiết, dừng tác vụ khi màn hình không còn sử dụng và tránh giữ thiết bị thức vô cớ.

### 5.2. Android và iOS không cho phép chạy nền tùy ý

Khi người dùng chuyển ứng dụng xuống nền hoặc khóa máy, hệ điều hành ưu tiên pin và tài nguyên chung của thiết bị. App có thể bị đình chỉ hoặc tiến trình bị kết thúc. Không được xây dựng yêu cầu nghiệp vụ dựa trên giả định “cứ mỗi vài phút mã của ứng dụng chắc chắn sẽ chạy”.

| Nhu cầu | Android | iOS |
|---|---|---|
| Đồng bộ hoãn được, cần mạng | WorkManager với điều kiện kết nối, retry và quản lý công việc bền vững | BGTaskScheduler cho công việc đủ điều kiện; cơ hội chạy phụ thuộc hệ thống |
| Tải lên/tải xuống lớn khi ứng dụng xuống nền | Chọn phương án truyền tải và công việc do hệ thống quản lý, xét ràng buộc từng phiên bản Android | Background URLSession phù hợp cho tác vụ truyền tệp dài; hệ thống quản lý tiến trình truyền |
| Hoạt động liên tục, người dùng biết rõ | Foreground service chỉ khi đúng loại tác vụ, có thông báo và đáp ứng quy định phiên bản Android | Không có cơ chế nền tổng quát tương đương cho mọi trường hợp; chỉ dùng background mode thuộc mục đích được phép |
| Đồng bộ khi người dùng mở lại ứng dụng | Kích hoạt kiểm tra outbox và yêu cầu đồng bộ | Tương tự; đây là cơ hội chủ động, nhưng vẫn cần xử lý lỗi mạng |

Cần hiểu hai điểm:

1. **Lập lịch không phải lời hứa về thời điểm.** Android Doze/App Standby, chế độ tiết kiệm pin và chính sách tác vụ nền của iOS có thể trì hoãn hoặc không cấp cơ hội chạy ngay.
2. **Tác vụ cần hoàn thành đúng hạn phải được thiết kế lại ở mức nghiệp vụ.** Chẳng hạn, nếu máy chủ phải nhận báo cáo trước 17 giờ dù người dùng đã tắt ứng dụng và mất mạng, ứng dụng không thể tự bảo đảm yêu cầu đó; phải có cơ chế thông báo, xác nhận, quy trình dự phòng hoặc thay đổi yêu cầu.

### 5.3. Chọn điều kiện chạy theo độ quan trọng của công việc

Ví dụ cách phân loại:

| Công việc | Mức ưu tiên | Điều kiện/thời điểm hợp lý |
|---|---|---|
| Lưu nội dung người dùng vừa nhập | Ngay | Ghi cục bộ, không đợi mạng hoặc sạc |
| Gửi biểu mẫu nhỏ còn chờ | Cao khi có kết nối | Thử khi ứng dụng đang mở; giao bộ lập lịch hệ điều hành nếu xuống nền |
| Tải ảnh chứng từ nhiều MB | Có thể hoãn tùy nghiệp vụ | Cho phép người dùng chủ động gửi; cân nhắc mạng không tính phí, pin còn đủ hoặc đang sạc |
| Làm mới danh mục có cache | Thấp | Khi mở màn hình hoặc theo thời điểm làm mới hợp lý; tránh polling thường xuyên |
| Vị trí trực tiếp trong một phiên dẫn đường | Cần thiết trong phiên | Sử dụng cơ chế vị trí và quyền phù hợp; dừng khi phiên kết thúc |

Đối với một số hoạt động tải lên khối lượng lớn, chỉ cho phép “Wi-Fi” có thể làm chậm công việc không cần thiết; cần cung cấp lựa chọn cho người dùng và giải thích chi phí dữ liệu. Mục tiêu là cân bằng tính kịp thời, năng lượng và độ tin cậy.

## 6. CPU, RAM, GPU, bộ nhớ lưu trữ và nhiệt độ

### 6.1. RAM: ảnh nén trên đĩa có thể rất lớn khi giải mã

Ảnh JPEG/HEIC có thể chỉ chiếm vài MB trên đĩa nhưng khi giải mã thành bitmap RGBA 4 byte/pixel, một ảnh 3.000 × 2.000 pixel xấp xỉ:

\[
3000 \times 2000 \times 4 = 24{,}000{,}000\ \text{byte} \approx 24\ \text{MB}
\]

Đây là con số minh họa cho dữ liệu pixel thô; bộ nhớ thực tế còn phụ thuộc định dạng và bộ đệm xử lý. Nếu cùng lúc giải mã năm ảnh như vậy, ứng dụng có thể cần thêm khoảng 120 MB chỉ cho phần pixel, chưa tính giao diện, cache và bộ nhớ của hệ điều hành.

Biện pháp:

- Giải mã ảnh theo **kích thước cần hiển thị**; tạo thumbnail trước khi vẽ trong danh sách.
- Dùng tải ảnh bất đồng bộ; hủy tải khi thành phần giao diện không còn cần ảnh.
- Áp dụng cache có giới hạn và chính sách loại bỏ mục cũ, không giữ vô hạn bitmap trong RAM.
- Dùng danh sách tải lười (lazy list) và phân trang; không dựng hàng nghìn phần tử cùng lúc.
- Theo dõi cảnh báo áp lực bộ nhớ và chủ động giải phóng cache có thể tái tạo.

### 6.2. CPU/GPU: giữ thao tác và cuộn mượt

Lọc hoặc sắp xếp dữ liệu lớn, mã hóa/giải mã ảnh, đọc tệp hoặc gọi mạng trên luồng giao diện có thể gây đứng ứng dụng. Vẽ lại thành phần không cần thiết, hiệu ứng phức tạp và ảnh quá lớn có thể gây giật.

Đối với màn hình 60 Hz, mỗi khung hình chỉ có khoảng **16,7 ms**; ở 120 Hz là khoảng **8,3 ms**. Đây là thời gian toàn bộ chu kỳ hiển thị, không phải ngân sách CPU dành riêng cho mã ứng dụng. Cần làm càng ít việc nặng trên luồng UI càng tốt.

Các hướng xử lý:

- Chuyển I/O và tính toán nặng sang cơ chế bất đồng bộ phù hợp; cập nhật UI qua luồng hoặc cơ chế trạng thái do framework hỗ trợ.
- Tránh tính toán lặp lại trong mỗi lần render; chia nhỏ công việc hoặc dùng bộ nhớ đệm khi hợp lý.
- Giảm số lần cập nhật vị trí, cảm biến và đồ họa đến mức người dùng thực sự cần.
- Dùng công cụ đo để tìm nguyên nhân trước khi tối ưu theo cảm tính.

### 6.3. Lưu trữ: vừa là cache, vừa là tài sản của người dùng

Lưu trữ trên điện thoại cũng có giới hạn. Cần phân biệt:

- **Cache có thể tải lại:** được phép xóa theo dung lượng, tuổi dữ liệu hoặc khi hệ điều hành dọn.
- **Dữ liệu người dùng chưa đồng bộ:** không được xóa theo chính sách cache thông thường.
- **Ảnh/tệp đính kèm:** cần theo dõi dung lượng, mức nén phù hợp và thời điểm dọn sau khi máy chủ xác nhận nhận tệp.
- **Thông tin nhạy cảm:** cần chọn nơi lưu, bảo vệ khóa, quyền truy cập và chính sách sao lưu phù hợp.

Nếu bộ nhớ đầy, việc ghi cơ sở dữ liệu hoặc ảnh có thể thất bại. Ứng dụng cần xử lý lỗi, giữ trạng thái rõ ràng và tránh báo “Đã lưu” khi thao tác ghi chưa hoàn tất.

### 6.4. Thiết bị có thể giảm hiệu năng khi nóng

Sau khi xử lý camera, bản đồ hoặc tác vụ đồ họa trong thời gian dài, CPU/GPU có thể bị giảm xung do nhiệt. Một phép đo nhanh trên máy mát không đủ để kết luận trải nghiệm tốt trong phiên dùng dài. Hãy kiểm thử cả thời gian sử dụng liên tục, pin yếu và thiết bị phổ thông.

### 6.5. Vòng đời và khả năng bị hệ điều hành kết thúc

Một ứng dụng di động cần dự liệu:

- Người dùng chuyển sang app khác, nhận cuộc gọi, khóa màn hình hoặc xoay máy.
- Hệ điều hành thu hồi bộ nhớ và kết thúc tiến trình; **không phải lúc nào cũng có callback trước khi bị kết thúc**.
- Khi mở lại, giao diện và dữ liệu cần khôi phục từ nguồn đã lưu, thay vì dựa vào biến chỉ tồn tại trong RAM.
- Tác vụ mạng đang chạy có thể bị hủy; trạng thái yêu cầu phải dựa trên xác nhận hoặc dữ liệu bền vững.

Android có cơ chế vòng đời Activity/Fragment, state restoration và SavedStateHandle; iOS có vòng đời Scene và cơ chế khôi phục trạng thái. Dù áp dụng API nào, nguyên tắc cốt lõi vẫn là **lưu dữ liệu nghiệp vụ trước khi cần khôi phục**, và coi bộ nhớ tiến trình là tạm thời.

## 7. Kết hợp các ràng buộc: ví dụ ứng dụng kiểm kê hiện trường

Giả sử nhân viên kiểm kê hàng hóa bằng điện thoại trong nhà kho. Họ nhập số lượng, ghi chú và chụp ảnh chứng từ. Thiết bị có màn hình hẹp, mạng chập chờn, đôi khi còn 10% pin. Yêu cầu nghiệp vụ là **không mất bản ghi đã lưu**, có thể xem lại phiếu khi ngoại tuyến và gửi đến máy chủ khi điều kiện cho phép.

### 7.1. Quyết định thiết kế

| Tình huống | Giải pháp | Vì sao? |
|---|---|---|
| Màn hình nhỏ, bàn phím chiếm nhiều diện tích | Biểu mẫu chia nhóm, cuộn đến trường đang nhập, nút lưu dễ tiếp cận | Giảm nhập sai và tránh thao tác bị che |
| Mạng yếu ngay sau khi bấm lưu | Ghi phiếu và outbox bằng một giao dịch cục bộ | Người dùng vẫn hoàn thành được công việc trước mắt |
| Gửi phiếu xong nhưng mất phản hồi | Dùng mã thao tác ổn định và idempotency key | Tránh tạo phiếu trùng khi retry |
| Phiếu bị sửa trên hai thiết bị | Lưu phiên bản từ máy chủ và xử lý xung đột | Tránh ghi đè âm thầm dữ liệu của người khác |
| Có nhiều ảnh độ phân giải cao | Tạo ảnh xem trước phù hợp; chỉ giải mã ảnh cần xem; truyền tệp có kiểm soát | Giảm RAM, dữ liệu di động và pin |
| Ứng dụng bị đóng trong lúc chờ gửi | Giữ outbox bền vững và lập lịch bằng API của hệ điều hành | Có thể tiếp tục sau khi mở lại hoặc khi hệ thống cấp thời gian chạy |
| Dung lượng lưu trữ gần đầy | Thông báo rõ nếu không lưu được ảnh; không báo lưu thành công | Tránh người dùng tưởng dữ liệu đã an toàn |

### 7.2. Mô hình trạng thái nên hiển thị

~~~text
NHÁP             : Đang chỉnh sửa, chưa xác nhận lưu.
CHỜ ĐỒNG BỘ      : Đã lưu trên máy, chưa có xác nhận từ máy chủ.
ĐANG ĐỒNG BỘ     : Có lượt gửi đang thực hiện.
ĐÃ ĐỒNG BỘ       : Máy chủ đã xác nhận xử lý thành công.
CẦN XỬ LÝ        : Dữ liệu bị từ chối hoặc xung đột phải giải quyết.
~~~

Trạng thái **ĐANG ĐỒNG BỘ** có thể quay về **CHỜ ĐỒNG BỘ** sau timeout. Không nên tự đổi sang **ĐÃ ĐỒNG BỘ** chỉ vì request đã được gửi. Sau khi đăng nhập lại hoặc khởi động lại ứng dụng, trạng thái được phục hồi từ cơ sở dữ liệu và kết quả đối chiếu với máy chủ.

### 7.3. Khi nào chọn native, khi nào chọn đa nền tảng?

Với Android, có thể dùng Jetpack Compose, Room và WorkManager. Với iOS, có thể dùng SwiftUI, một cơ chế lưu trữ cục bộ phù hợp và BGTaskScheduler hoặc background URLSession cho các loại công việc tương ứng. Các lựa chọn này tiếp cận trực tiếp API, công cụ đo và vòng đời của từng hệ điều hành.

Flutter và React Native giúp chia sẻ phần lớn UI và logic nghiệp vụ, nhưng **không làm mất** giới hạn về màn hình, quyền truy cập, thời gian chạy nền, RAM và pin. Tính năng camera, lưu trữ ngoại tuyến, đồng bộ nền hoặc xử lý tệp vẫn phải được kiểm tra trên từng hệ điều hành, từng phiên bản và có thể cần plugin hoặc mã native.

Tiêu chí lựa chọn là yêu cầu thật của sản phẩm: mức độ dùng API đặc thù, khả năng đội ngũ bảo trì hai nền tảng, hiệu năng cần đạt, chất lượng plugin và phạm vi kiểm thử. Không nên chọn công nghệ dựa trên giả định rằng một codebase chung sẽ bảo đảm hành vi giống hệt nhau trên Android và iOS.

## 8. Kế hoạch kiểm thử theo ràng buộc

Không thể đánh giá ứng dụng di động chỉ bằng một trình giả lập với Wi-Fi ổn định. Cần kết hợp kiểm thử tự động ở tầng logic với thiết bị thật, mô phỏng mạng bất lợi và đo hiệu năng.

| Kiểm thử | Cách thực hiện | Kết quả cần xác nhận |
|---|---|---|
| Màn hình hẹp và ngang | Chạy trên điện thoại nhỏ, xoay màn hình, bật bàn phím | Không cắt dữ liệu, trường nhập và nút chính vẫn thao tác được |
| Phóng to cỡ chữ và trợ năng | Tăng cỡ chữ hệ thống, dùng trình đọc màn hình | Chữ không chồng/cắt; nhãn, thứ tự đọc và mục tiêu chạm hợp lý |
| Mất mạng khi đang nhập | Bật chế độ máy bay ngay trước hoặc sau khi bấm lưu | Phiếu đã xác nhận lưu còn trên máy; hiển thị chờ đồng bộ |
| Mất phản hồi sau khi máy chủ xử lý | Mô phỏng timeout sau khi server đã ghi bản ghi | Thử lại không tạo bản ghi trùng |
| Mạng chập chờn hoặc API trả lỗi | Chuyển Wi-Fi/di động, tạo 429/5xx và xung đột 409 | Retry có giới hạn; xung đột được giữ để xử lý |
| Ứng dụng bị kết thúc | Đóng/khởi động lại sau khi lưu nhưng trước khi gửi | Dữ liệu và outbox được khôi phục; đồng bộ có thể được tiếp tục |
| Pin yếu và hạn chế chạy nền | Bật tiết kiệm pin; thử app ở nền lâu | UI không phụ thuộc vào việc tác vụ nền chạy đúng giờ |
| Danh sách lớn và ảnh nặng | Mở hàng trăm mục, cuộn nhanh, xem nhiều ảnh | Không tăng RAM vô hạn; cuộn và tương tác trong mức mục tiêu |
| Bộ nhớ lưu trữ gần đầy | Giới hạn dung lượng có thể ghi trong môi trường thử | Không báo lưu thành công nếu ghi thất bại; có hướng xử lý |
| Phiên sử dụng dài | Dùng liên tục, chụp ảnh và đồng bộ nhiều lượt | Không rò rỉ tài nguyên rõ rệt; đo được tác động nhiệt và pin |

### 8.1. Công cụ và số đo hữu ích

- **Android:** Android Studio Profiler, công cụ theo dõi bộ nhớ/CPU/network, Perfetto; đo trên thiết bị cấp thấp và thiết bị hỗ trợ tốc độ làm mới cao nếu đó là đối tượng sản phẩm.
- **iOS:** Xcode Instruments (ví dụ Allocations, Time Profiler, Energy Log), công cụ kiểm tra hiệu năng và báo cáo đo lường thích hợp.
- **Cả hai:** ghi nhận thời gian hiển thị, thời gian phản hồi thao tác, lưu lượng mạng, số request, tỉ lệ retry, dung lượng cache, lỗi lưu trữ, tỉ lệ xung đột và số bản ghi còn chờ đồng bộ.

Chỉ số cần có **mục tiêu do nhóm sản phẩm đặt ra** dựa trên người dùng và loại thiết bị hỗ trợ. Không có một mức RAM, dung lượng cache hay thời gian phản hồi duy nhất phù hợp cho mọi ứng dụng.

### 8.2. Kiểm thử tính đúng đắn của đồng bộ

Ngoài việc đo hiệu năng, cần kiểm thử các bất biến nghiệp vụ:

1. Một thao tác đã báo “Đã lưu trên thiết bị” vẫn tồn tại sau khi khởi động lại ứng dụng.
2. Cùng một mã thao tác được gửi nhiều lần vẫn chỉ tạo **một hiệu lực nghiệp vụ** trên máy chủ.
3. Bản ghi chỉ được đánh dấu đã đồng bộ sau khi có xác nhận phù hợp từ máy chủ.
4. Lỗi tạm thời không làm mất thao tác; lỗi vĩnh viễn không khiến ứng dụng retry vô hạn.
5. Tác vụ gửi được tiếp tục khi có cơ hội hợp lệ, nhưng chức năng nhập liệu không phụ thuộc vào lịch chạy nền.
6. Quy tắc xung đột không âm thầm làm mất chỉnh sửa của người dùng.

Các bất biến này có thể kiểm thử ở tầng repository/sync engine bằng server giả lập và cơ sở dữ liệu thử nghiệm; sau đó kiểm tra lại toàn bộ hành vi trên Android và iOS thật.

## 9. Những lựa chọn sai thường gặp

**“Ứng dụng kết nối Wi-Fi rồi nên lưu trực tiếp lên server là đủ.”** Wi-Fi có thể không có Internet, API có thể timeout và kết nối có thể bị cắt. Nếu cần nhập liệu ngoại tuyến, phải có lưu trữ cục bộ và trạng thái đồng bộ.

**“Gặp lỗi thì gửi lại ngay cho đến khi thành công.”** Cách này có thể tạo dữ liệu trùng, dồn tải vào server và tiêu hao pin. Cần phân loại lỗi, idempotency, backoff và giới hạn retry.

**“Đặt một timer để app đồng bộ đều đặn khi ở nền.”** Timer trong tiến trình không bảo đảm hoạt động sau khi app bị đình chỉ hoặc kết thúc. Dùng lịch nền do hệ điều hành hỗ trợ, đồng thời thiết kế trải nghiệm không phụ thuộc vào thời điểm được chạy.

**“Ảnh trên đĩa chỉ vài MB nên hiển thị bao nhiêu ảnh cũng được.”** Sau giải mã, ảnh có thể chiếm hàng chục MB RAM. Cần resize, thumbnail, lazy loading và cache có giới hạn.

**“Giao diện đẹp trên một điện thoại là xong phần responsive.”** Kích thước cửa sổ, bàn phím, phóng to chữ, trợ năng, vùng an toàn và xoay máy đều có thể thay đổi cách dùng.

**“Dùng framework đa nền tảng thì hệ điều hành không còn khác biệt.”** Những quy tắc của Android và iOS đối với vòng đời, quyền và năng lượng vẫn được áp dụng cho ứng dụng được đóng gói bằng bất kỳ framework nào.

## 10. Bài tập tự kiểm tra

**Tình huống:** một ứng dụng giao nhận cho phép tài xế tạo phiếu kèm hai ảnh. Khi tài xế bấm “Hoàn tất”, điện thoại mất sóng; sau đó hệ điều hành kết thúc ứng dụng vì thiếu bộ nhớ. Lần mở lại, tài xế thấy phiếu vẫn còn. Khi có mạng, yêu cầu gửi phiếu bị timeout nhưng thực tế máy chủ đã tạo phiếu.

Hãy trả lời trước khi xem gợi ý:

1. Cần lưu những dữ liệu và trạng thái nào trước khi hiển thị “Đã lưu trên thiết bị”?
2. Vì sao có mạng trở lại không đủ để bảo đảm phiếu được gửi thành công?
3. Cần thiết kế gì để timeout không tạo phiếu thứ hai?
4. Làm thế nào tránh tải cả hai ảnh độ phân giải gốc vào RAM khi chỉ hiện thumbnail?
5. Khi tài xế đóng app, có được hứa rằng phiếu chắc chắn sẽ được gửi sau đúng năm phút không?

**Gợi ý đối chiếu:**

1. Ghi bền vững phiếu, tham chiếu ảnh/tệp còn tồn tại và thao tác outbox bằng giao dịch hoặc cơ chế khôi phục nhất quán. Chỉ xác nhận “đã lưu” sau khi ghi thành công.
2. Kết nối chỉ là một điều kiện; API, xác thực, máy chủ hoặc đường truyền vẫn có thể lỗi. Phải dựa trên phản hồi và trạng thái thực.
3. Gán mã thao tác/idempotency key ổn định từ lần gửi đầu; server xử lý lặp theo cùng mã và trả kết quả nhất quán.
4. Tạo thumbnail và giải mã đúng kích thước hiển thị; giải phóng hoặc giới hạn cache ảnh.
5. Không. Android và iOS có quyền trì hoãn tác vụ nền; cần hiển thị trạng thái chờ, thử lại khi được phép và có quy trình nghiệp vụ nếu cần thời hạn tuyệt đối.

## 11. Ghi nhớ để áp dụng trong dự án

Một thiết kế di động đáng tin cậy trả lời được bốn câu hỏi xuyên suốt:

- **Màn hình:** người dùng còn đọc, nhập và hoàn thành thao tác khi màn hình nhỏ, bàn phím mở hoặc cỡ chữ tăng không?
- **Mạng:** nếu yêu cầu thất bại ở bất kỳ thời điểm nào, dữ liệu nào đã an toàn, trạng thái nào cần hiển thị và việc gửi lại có gây trùng không?
- **Pin:** công việc nào thực sự phải chạy ngay, công việc nào có thể gom/hoãn và điều gì xảy ra khi hệ điều hành không cấp thời gian chạy nền?
- **Tài nguyên:** dữ liệu, ảnh, CPU, GPU và lưu trữ được giới hạn/đo lường ra sao khi ứng dụng chạy lâu trên thiết bị phổ thông?

Bốn câu hỏi này nên được đặt ra ngay từ thiết kế chức năng, được phản ánh trong kiến trúc dữ liệu và trở thành tiêu chí chấp nhận trong kiểm thử Android/iOS, thay vì chỉ xuất hiện khi ứng dụng đã phát hành.
