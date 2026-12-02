# Thông báo đẩy chứa dữ liệu cá nhân

Thông báo đẩy (*push notification*) giúp ứng dụng di động báo cho người dùng về tin nhắn, đơn hàng, lịch hẹn, giao dịch hoặc sự kiện bảo mật ngay cả khi ứng dụng chưa mở. Tuy nhiên, thông báo có thể xuất hiện trên **màn hình khóa**, đồng hồ thông minh, màn hình ô tô, lịch sử thông báo và thiết bị dùng chung. Nếu tiêu đề hoặc nội dung chứa thông tin cá nhân, một người không được phép vẫn có thể đọc được mà không cần mở khóa ứng dụng.

Trong chương **Ứng dụng di động và thiết bị** của học phần **Bảo vệ dữ liệu và quyền riêng tư** (`SECURITY_DATA_PROTECTION_PRIVACY`), bài này áp dụng tư duy **Privacy by Design** cho toàn bộ vòng đời thông báo: xác định mục đích gửi, giảm dữ liệu trong payload, kiểm soát hiển thị, tôn trọng lựa chọn của người dùng, quản lý định danh thiết bị, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

Sau khi học, bạn có thể:

1. Nhận diện những đường rò rỉ dữ liệu cá nhân qua thông báo đẩy và thiết bị nhận.
2. Thiết kế payload tối thiểu, cơ chế mở nội dung sau xác thực và chính sách hiển thị theo độ nhạy cảm.
3. Quản lý quyền thông báo, lựa chọn riêng tư, push token, thiết bị và tài khoản trong các tình huống thay đổi.
4. Xây dựng các ca kiểm thử phát hiện việc lộ dữ liệu khi khóa máy, đăng xuất, đổi tài khoản hoặc sử dụng thiết bị phụ.

## 1. Vì sao thông báo đẩy là một bề mặt rủi ro riêng tư?

Một API có thể yêu cầu đăng nhập trước khi trả dữ liệu cá nhân; nhưng **nội dung đẩy đã được truyền tới hệ điều hành trước khi ứng dụng xác minh người đang nhìn màn hình**. Điểm này khác với giao diện chỉ hiển thị sau khi người dùng mở khóa và xác thực.

Ví dụ:

- Ứng dụng khám sức khỏe gửi: “Kết quả xét nghiệm [tên xét nghiệm] của bạn đã có”. Tên xét nghiệm có thể tiết lộ một thông tin rất nhạy cảm dù không kèm kết quả.
- Ứng dụng tài chính hiển thị: “Tài khoản vừa nhận 25.000.000 đồng từ [tên người gửi]”. Người đứng cạnh có thể thấy thông tin tài chính và quan hệ giao dịch.
- Ứng dụng hỗ trợ khách hàng gửi: “Khiếu nại của Nguyễn A về [vấn đề riêng tư] đã được duyệt”. Nội dung có thể xuất hiện trên thiết bị của nhân viên đang dùng chung.
- Một thiết bị được đăng nhập lần lượt bằng hai tài khoản. Push token còn gắn với tài khoản cũ, khiến thông báo của người trước xuất hiện cho người sau.

Để an toàn hơn, ứng dụng có thể hiển thị thông báo chung như “Bạn có cập nhật mới trong ứng dụng”, sau đó chỉ tải chi tiết khi người dùng mở ứng dụng với phiên hợp lệ và có quyền trên đúng đối tượng.

### Những điểm mà nội dung có thể xuất hiện

| Bề mặt | Điều gì có thể bị lộ? | Hệ quả đối với thiết kế |
|---|---|---|
| **Màn hình khóa** | Tiêu đề, nội dung xem trước, tên ứng dụng, người gửi, thời điểm. | Không đưa dữ liệu nhạy cảm vào tiêu đề, body hoặc đoạn preview mặc định. |
| **Thiết bị đeo/ô tô** | Nội dung có thể được chuyển tiếp, đọc to hoặc hiển thị trên thiết bị phụ. | Không giả định chỉ người cầm điện thoại mới nhìn thấy. |
| **Trung tâm/lịch sử thông báo** | Thông báo vẫn còn sau khi sự kiện nghiệp vụ thay đổi hoặc sau khi đăng xuất. | Có cơ chế dọn thông báo khi có thể; không xem xóa thông báo là bảo đảm thu hồi dữ liệu đã hiển thị. |
| **Máy dùng chung / chuyển tài khoản** | Push của tài khoản cũ tới người dùng hiện tại. | Gắn token với phiên bản liên kết tài khoản, gỡ token khi đăng xuất/đổi tài khoản. |
| **Hạ tầng gửi push** | Payload đi qua backend, nhà cung cấp push và lớp vận hành. | Giảm trường dữ liệu, hạn chế log và truy cập, kiểm soát nhà cung cấp. |
| **Thử nghiệm và debug** | Nội dung push bị lưu trong log, analytics, báo lỗi hoặc ảnh chụp. | Dùng dữ liệu giả lập; che hoặc loại bỏ payload chứa dữ liệu cá nhân. |

**Không có dữ liệu nhận dạng trực tiếp không đồng nghĩa vô hại.** Một tên ứng dụng, nội dung “Có thông báo từ phòng khám”, kiểu sự kiện hay thời điểm gửi đôi khi đủ để suy đoán thông tin cá nhân. Mức hiển thị phù hợp phải dựa trên **độ nhạy cảm của ngữ cảnh**, không chỉ vào việc payload có họ tên hay số điện thoại hay không.

## 2. Hiểu luồng dữ liệu của push notification

Một hệ thống điển hình gồm ứng dụng di động, backend nghiệp vụ, dịch vụ điều phối thông báo, nhà cung cấp push (ví dụ APNs trên hệ sinh thái Apple, FCM trên hệ sinh thái Google) và hệ điều hành/thiết bị của người nhận.

```mermaid
flowchart LR
    A[Business Service] -->|Sự kiện nghiệp vụ| B[Notification Orchestrator]
    C[Preference / Policy Store] -->|Mục đích, lựa chọn, độ nhạy| B
    D[Device Registry] -->|Liên kết token và tài khoản hợp lệ| B
    B -->|Payload tối thiểu| E[Push Provider]
    E -->|Vận chuyển thông báo| F[Hệ điều hành / Thiết bị]
    F -->|Thông báo chung| G[Người dùng]
    G -->|Mở ứng dụng| H[Ứng dụng đã xác thực]
    H -->|API có phân quyền| A
```

Trong luồng này cần phân biệt ba loại dữ liệu:

1. **Dữ liệu định tuyến:** push token, định danh ứng dụng/thiết bị và thông tin đăng ký gửi. Token không nhất thiết chứa tên người dùng nhưng có thể là dữ liệu cá nhân nếu được liên kết với tài khoản hoặc thiết bị có thể nhận dạng; phải bảo vệ theo ngữ cảnh.
2. **Dữ liệu điều phối:** loại sự kiện, mã thông báo nội bộ, thời gian hết hạn, độ ưu tiên, lựa chọn kênh. Ngay cả metadata cũng có thể tiết lộ hành vi hoặc trạng thái của một cá nhân.
3. **Dữ liệu hiển thị:** tiêu đề, body, hình ảnh, tên người gửi và nội dung preview. Đây là phần dễ lộ nhất khi màn hình đang khóa.

**HTTPS/TLS không giải quyết toàn bộ vấn đề.** Mã hóa đường truyền bảo vệ thông điệp trên đường đi nhưng không ngăn thông báo hợp lệ hiển thị cho người đang nhìn màn hình, được hệ điều hành lưu vào lịch sử hoặc được chuyển tiếp tới thiết bị phụ. Không mặc định coi các dịch vụ push là kênh mã hóa đầu cuối cho dữ liệu cá nhân của ứng dụng.

## 3. Phân loại thông báo theo rủi ro trước khi thiết kế

Không phải thông báo nào cũng cần cùng một cách hiển thị. Hãy phân loại **nội dung thực sự bị tiết lộ** và mức độ ảnh hưởng nếu người lạ nhìn thấy nó.

| Nhóm minh họa | Ví dụ | Hướng xử lý khuyến nghị |
|---|---|---|
| **Thông tin chung, ít nhạy cảm** | “Phiên bản ứng dụng mới đã sẵn sàng”. | Có thể hiển thị nội dung chung nếu phục vụ mục đích hợp lệ. |
| **Sự kiện gắn với cá nhân** | Đơn hàng được giao, lịch hẹn đã thay đổi. | Mặc định dùng lời nhắc trung tính; chỉ cho xem chi tiết theo lựa chọn phù hợp và chính sách rủi ro. |
| **Dữ liệu riêng tư hoặc nhạy cảm** | Nội dung hồ sơ sức khỏe, số dư, số định danh, nội dung tin nhắn, vấn đề pháp lý. | Không nhúng chi tiết vào push mặc định; mở ứng dụng và xác thực để xem. Có thể cần không gửi push nếu chỉ tên ứng dụng/sự kiện cũng tiết lộ thông tin. |
| **Thông tin bảo mật** | Cảnh báo đăng nhập lạ, yêu cầu xác nhận giao dịch. | Dùng thông báo rõ nhưng tối thiểu; mở luồng xác thực riêng. Không đưa mật khẩu, mã OTP hay bí mật phục hồi vào thông báo xem trước. |

Độ nhạy cảm phải được đánh giá cùng **ngữ cảnh xã hội và thiết bị**. “Cuộc hẹn của bạn vào ngày mai” có thể tương đối ít nhạy cảm trong ứng dụng lịch cá nhân nhưng lại nhạy cảm trong ứng dụng chuyên khoa. Tùy chọn cho phép hiển thị nội dung chi tiết nên được giải thích rõ, và không nên vô tình vượt qua chính sách an toàn bắt buộc của sản phẩm.

## 4. Thiết kế payload theo nguyên tắc ít dữ liệu nhất

### 4.1. Ví dụ cần tránh

Một payload gửi lên hạ tầng push như dưới đây đặt dữ liệu cá nhân vào nơi dễ được hiển thị và sao chép:

```json
{
  "notification": {
    "title": "Lịch khám của Nguyễn Văn A",
    "body": "Khám chuyên khoa X lúc 09:00 ngày 03/12 tại phòng 12"
  },
  "data": {
    "fullName": "Nguyễn Văn A",
    "appointmentType": "chuyên khoa X",
    "patientCode": "PAT-000123",
    "phoneNumber": "0900000000"
  }
}
```

Ví dụ dùng **dữ liệu giả lập**. Vấn đề không chỉ nằm ở trường `notification` được hiển thị: các trường `data` cũng đã đến thiết bị, có thể đi vào bộ nhớ, nhật ký, tiện ích mở rộng hoặc mã ứng dụng khác. Thông báo “ẩn nội dung” ở giao diện không làm biến mất dữ liệu vốn đã được đưa vào payload.

### 4.2. Ví dụ giảm dữ liệu

Một thông điệp tối thiểu có thể chứa lời nhắc trung tính và một mã tham chiếu không tiết lộ nội dung:

```json
{
  "notification": {
    "title": "Bạn có cập nhật mới",
    "body": "Mở ứng dụng để xem thông tin."
  },
  "data": {
    "eventType": "secure_inbox_update",
    "notificationRef": "n_8d4f3a1c"
  }
}
```

`notificationRef` là mã tham chiếu ngẫu nhiên, khó đoán và có vòng đời phù hợp, **không phải bằng chứng cấp quyền**. Ứng dụng chỉ dùng mã đó để điều hướng/tìm bản ghi tương ứng; backend bắt buộc kiểm tra token xác thực, quyền trên đối tượng, tài khoản hiện hành và mục đích truy cập trước khi trả chi tiết. Nếu kẻ khác sao chép được mã tham chiếu, chỉ có mã đó không được phép mang lại quyền đọc.

Ví dụ chỉ thể hiện **cấu trúc logic**; tên trường, cách gửi notification/data và việc hiển thị có thể khác giữa nền tảng, SDK và trạng thái ứng dụng. Không dựa vào khả năng ứng dụng tự xử lý payload trước khi hệ điều hành hiển thị thông báo: đôi khi thông báo được OS trình bày ngay khi ứng dụng đang ở nền hoặc không chạy.

### 4.3. Lựa chọn giữa notification hiển thị và data-only

- **Push có nội dung hiển thị:** phù hợp với lời nhắc trung tính, có thể cần mở ứng dụng để lấy chi tiết. Nội dung vẫn có thể lộ rằng người dùng đang sử dụng ứng dụng.
- **Data-only/silent push:** có thể dùng để báo ứng dụng đồng bộ trạng thái, nhưng không phải kênh bí mật để chuyển dữ liệu nhạy cảm. Nền tảng có thể giới hạn, trì hoãn hoặc không đánh thức ứng dụng tùy cấu hình, năng lượng và trạng thái hệ thống.
- **Thông báo được tạo cục bộ sau khi lấy dữ liệu:** vẫn có nguy cơ xuất hiện trên màn hình khóa hoặc thiết bị phụ. Cần áp dụng cùng quy tắc giảm nội dung và cấu hình hiển thị.
- **Không gửi push:** là lựa chọn hợp lý nếu ngay cả sự tồn tại của thông báo cũng có thể gây hại cho quyền riêng tư hoặc người dùng đã tắt kênh này.

Đối với dữ liệu nhạy cảm, mẫu đáng tin cậy là **thông báo trung tính → người dùng chủ động mở ứng dụng → xác thực/phân quyền → truy xuất chi tiết từ server**, thay vì đẩy toàn bộ nội dung xuống thiết bị rồi tìm cách che đi.

## 5. Chính sách hiển thị: màn hình khóa, preview và thiết bị phụ

Hệ điều hành cung cấp các lựa chọn như cho phép thông báo, hiển thị trên màn hình khóa, tóm tắt, che nội dung xem trước hoặc gửi sang thiết bị đeo. Tuy nhiên, tên và phạm vi tùy chọn khác nhau theo phiên bản nền tảng và cấu hình của người dùng.

Do đó, thiết kế ứng dụng nên:

1. **Mặc định an toàn:** nội dung dành cho màn hình khóa phải trung tính; dữ liệu nhạy cảm chỉ hiển thị trong màn hình ứng dụng đã có quyền truy cập.
2. **Giải thích tùy chọn:** nếu sản phẩm cho xem nội dung preview, mô tả rõ nguy cơ người khác nhìn thấy; giới hạn lựa chọn này theo chính sách dữ liệu và mức nhạy cảm.
3. **Không phụ thuộc vào trạng thái khóa:** backend thường không thể biết chắc ai đang nhìn một thiết bị tại thời điểm push được hiển thị. Không suy đoán rằng máy đang “an toàn” vì đã đăng ký sinh trắc học.
4. **Quan tâm thiết bị liên kết:** thử nghiệm với đồng hồ, thiết bị rảnh tay, màn hình ô tô và các chế độ đồng bộ thông báo nếu sản phẩm/nền tảng hỗ trợ.
5. **Chú ý thông báo gộp:** số lượng và nhãn nhóm, ảnh, âm thanh, biểu tượng hoặc tên sender đôi khi cũng tạo ra suy luận riêng tư; giảm lộ ngữ cảnh khi cần.
6. **Đánh giá nút hành động:** không đặt hành động nhạy cảm như “Xác nhận chuyển tiền”, “Xem hồ sơ” hoặc “Chấp thuận chia sẻ dữ liệu” chỉ dựa trên thao tác từ thông báo khi chưa có kiểm tra danh tính và điều kiện xử lý.

Ví dụ: một ứng dụng có thể cho phép nút “Mở ứng dụng” ở thông báo về giao dịch nhưng việc xác nhận hoặc sửa giao dịch phải diễn ra trong luồng được xác thực và có kiểm tra quyền. **Một lần chạm vào thông báo không phải sự đồng ý có giá trị cho mọi xử lý dữ liệu tiếp theo.**

## 6. Quyền thông báo, lựa chọn người dùng và căn cứ xử lý

Cần tách bạch ba khái niệm:

- **Quyền thông báo ở hệ điều hành:** cho phép ứng dụng hiển thị thông báo trên thiết bị theo cơ chế của nền tảng.
- **Tùy chọn trong ứng dụng:** người dùng chọn loại thông báo (nhắc lịch, cập nhật giao dịch, tiếp thị...), kênh nhận và mức xem trước phù hợp.
- **Căn cứ/điều kiện xử lý dữ liệu cá nhân:** được xác định theo mục đích và quy định áp dụng; có thể bao gồm sự đồng ý khi cần, cùng các yêu cầu về thông báo minh bạch và quyền của chủ thể dữ liệu.

Việc người dùng nhấn “Cho phép thông báo” **không tự động có nghĩa** họ đồng ý dùng dữ liệu cho quảng cáo, phân tích hồ sơ hoặc chia sẻ với bên thứ ba. Ngược lại, bật tùy chọn trong ứng dụng cũng không bảo đảm hệ điều hành cho phép hiển thị. Chỉ gửi khi các điều kiện áp dụng được đáp ứng và kênh có khả năng nhận.

Một thiết kế rõ ràng nên cung cấp:

| Tùy chọn | Mục đích | Yêu cầu thiết kế |
|---|---|---|
| Thông báo cần thiết cho dịch vụ | Báo trạng thái xử lý yêu cầu, giao dịch, nhắc tác vụ. | Nội dung tối thiểu; phân loại rõ; cân nhắc kênh thay thế nếu không gửi push. |
| Thông báo tiếp thị | Khuyến mãi hoặc nội dung cá nhân hóa. | Tách khỏi các nhóm khác; kiểm tra điều kiện sử dụng và lựa chọn trước mỗi đợt gửi. |
| Nội dung xem trước | Cho phép chi tiết hơn trong thông báo nếu chính sách cho phép. | Mặc định an toàn và giải thích rủi ro ở màn hình khóa/thiết bị phụ. |
| Quản lý thiết bị nhận | Xem hoặc ngừng gửi đến thiết bị đã đăng ký. | Có thể gỡ liên kết thiết bị và cập nhật trạng thái đủ sớm. |

Nếu điều kiện xử lý thay đổi, ví dụ người dùng rút sự đồng ý khi sự đồng ý là căn cứ áp dụng, hệ thống cần thực thi theo chính sách hiệu lực: cập nhật sở thích phía server, dừng các công việc chưa gửi khi cần và xử lý các tác vụ trong queue. **Không gắn nhãn “giao dịch” cho thông báo tiếp thị để vượt lựa chọn của người dùng.**

## 7. Push token, đa thiết bị và thay đổi tài khoản

Push token là địa chỉ gửi do nhà cung cấp/hệ điều hành cấp cho một đăng ký ứng dụng trên thiết bị. Token có thể thay đổi; không nên dùng nó làm định danh người dùng vĩnh viễn hoặc chìa khóa chứng thực. Khi hệ thống ánh xạ token tới tài khoản, token và mối liên kết đó cần được bảo vệ như dữ liệu có thể liên hệ đến cá nhân.

### Vòng đời đăng ký thiết bị

```mermaid
stateDiagram-v2
    [*] --> Unregistered
    Unregistered --> Registered: Đăng nhập và đăng ký hợp lệ
    Registered --> Rotated: Nền tảng cấp token mới
    Rotated --> Registered: Cập nhật liên kết, vô hiệu token cũ
    Registered --> Paused: Tắt loại thông báo / thu hồi điều kiện
    Paused --> Registered: Bật lại theo điều kiện hợp lệ
    Registered --> Revoked: Đăng xuất / gỡ thiết bị / đổi tài khoản
    Paused --> Revoked: Gỡ thiết bị
    Revoked --> Unregistered: Ngừng định tuyến và dọn liên kết
```

Tối thiểu, mỗi liên kết cần có mã tài khoản, định danh cài đặt ứng dụng, token, trạng thái, thời gian đăng ký/cập nhật và phiên bản liên kết hoặc khóa kiểm soát tương đương. Tránh lưu thông tin nhận dạng thiết bị không cần thiết hoặc dùng dấu vân tay thiết bị để theo dõi ngoài mục đích.

**Khi đăng nhập:** chỉ liên kết token với tài khoản sau khi backend xác thực phiên và kiểm tra chính sách đăng ký. Không cho client tự tuyên bố token “thuộc tài khoản B” chỉ bằng một `accountId` không được xác minh.

**Khi token thay đổi:** cập nhật ánh xạ, hủy liên kết token cũ và xử lý kết quả trả về của nhà cung cấp khi token không còn hợp lệ. Không mặc định gửi tới mọi token đã từng gắn với tài khoản.

**Khi đăng xuất hoặc đổi tài khoản:** thu hồi liên kết tài khoản cũ **trước khi** cho tài khoản mới sử dụng đăng ký hiện tại; dừng lập lịch gửi tiếp, xóa bộ đệm liên quan trong ứng dụng và yêu cầu xóa thông báo cục bộ nơi nền tảng cho phép. Trong trường hợp offline, server phải có cơ chế phát hiện phiên bản liên kết/tài khoản không còn hiệu lực.

**Khi mất hoặc đổi thiết bị:** người dùng nên có đường quản lý thiết bị nhận đang đăng ký. Quy trình thu hồi phải cập nhật backend và ngừng gửi về token tương ứng.

**Giới hạn quan trọng:** token bị thu hồi giúp ngừng các lần gửi tương lai sau khi thay đổi được xử lý; không thể bảo đảm thu hồi thông báo đã được nhà cung cấp tiếp nhận, đã đến thiết bị hoặc đã bị người khác đọc. Vì vậy, **thiết kế payload an toàn ngay từ đầu** là kiểm soát bắt buộc, không thể thay thế hoàn toàn bằng cơ chế xóa sau sự cố.

### Chống gửi nhầm do công việc chạy chậm

Một tác vụ được tạo khi tài khoản A còn đăng nhập có thể được worker xử lý sau khi thiết bị đã chuyển sang tài khoản B. Nếu queue mang sẵn token cũ, việc gửi trễ sẽ tạo ra rò rỉ.

Giải pháp gồm:

1. Khi tạo công việc, lưu **tài khoản đích, loại sự kiện, mục đích, mã tham chiếu**; tránh lưu payload có dữ liệu cá nhân hoặc một token được xem là vĩnh viễn.
2. Ngay trước khi gửi, kiểm tra lại lựa chọn, điều kiện xử lý, trạng thái tài khoản và liên kết token **hiện hành**.
3. Với mỗi lần gửi, sử dụng phiên bản liên kết để nhận ra token đã đổi chủ; không tiếp tục gửi nếu điều kiện không còn khớp.
4. Cấu hình thời hạn hiệu lực phù hợp cho thông báo; tránh phát thông tin đã cũ sau nhiều ngày offline. Cơ chế TTL, gộp và hủy phụ thuộc nền tảng/nhà cung cấp, không thay thế kiểm soát phía ứng dụng.
5. Kiểm tra thời điểm mở thông báo: phiên hiện tại vẫn có quyền xem bản ghi hay không, bản ghi có còn tồn tại và mục đích sử dụng có hợp lệ không.

## 8. Thiết kế dịch vụ gửi theo Privacy by Design

Mỗi nhóm thông báo nên có một **hợp đồng riêng tư** (*privacy contract*) nêu rõ mục đích, độ nhạy, trường được phép gửi, người nhận, kênh, mức preview, điều kiện gửi và trách nhiệm lưu giữ/xóa. Các dịch vụ nghiệp vụ gửi mã loại thông báo và tham chiếu nghiệp vụ cho hệ thống điều phối, thay vì chủ động ghép nội dung cá nhân vào payload.

Ví dụ hợp đồng minh họa:

```yaml
notification_type: secure_document_ready
purpose: notify_user_of_requested_document
recipient: authenticated_document_owner
sensitivity: high
allowed_push_fields:
  - generic_title
  - generic_body
  - opaque_notification_ref
disallowed_push_fields:
  - full_name
  - document_title
  - document_contents
  - identification_number
default_preview: generic
requires_current_device_binding: true
requires_pre_send_preference_check: true
detail_access: authenticated_api_with_object_authorization
audit_mode: metadata_only
retention_policy_ref: NOTIFY-RETENTION-01
owner: notification-platform-team
```

Các khóa trong ví dụ là **quy ước thiết kế**, không phải schema tiêu chuẩn của APNs/FCM. `NOTIFY-RETENTION-01` là mã minh họa, cần trỏ đến chính sách lưu giữ đã được duyệt của tổ chức.

### Luồng xử lý gửi an toàn

```mermaid
sequenceDiagram
    participant S as Nghiệp vụ
    participant N as Notification Service
    participant P as Privacy / Preference Policy
    participant R as Device Registry
    participant X as Push Provider
    participant A as Ứng dụng
    S->>N: Event type + đối tượng + người nhận
    N->>P: Kiểm tra mục đích, quyền, độ nhạy, lựa chọn
    P-->>N: Quyết định và mẫu nội dung được phép
    N->>R: Tra cứu liên kết token còn hiệu lực
    R-->>N: Token + phiên bản liên kết
    N->>N: Kiểm tra lại điều kiện ngay trước gửi
    N->>X: Payload trung tính + tham chiếu
    X-->>A: Hiển thị thông báo chung
    A->>S: Người dùng mở app, xác thực và truy cập đối tượng
    S-->>A: Chi tiết sau kiểm tra quyền
```

Ví dụ mã giả ở phía server:

```text
function sendPush(event):
    contract = catalog.get(event.type)
    assert contract is approved

    recipient = resolveAuthorizedRecipient(event, contract)
    if recipient is none:
        return SKIPPED

    for each binding in deviceRegistry.activeBindings(recipient):
        decision = privacyPolicy.evaluate(
            recipient, event, contract, currentPreferences(recipient)
        )
        if decision != ALLOW:
            continue

        if not deviceRegistry.isCurrent(binding, recipient):
            continue

        payload = renderGenericPayload(contract, createOpaqueReference(event))
        assert payload.fields subset_of contract.allowed_push_fields
        sendToProvider(binding.token, payload, safeExpiry(contract))
        auditMetadata(event.type, recipient, binding.id, contract.version)
```

Mã giả trên mô tả ý tưởng, chưa xử lý mọi trường hợp đồng thời, lỗi mạng hay khác biệt nhà cung cấp. Triển khai thực tế cần thiết kế **trạng thái và hủy phiên bản an toàn khi có cạnh tranh** giữa thao tác đăng xuất, đổi tùy chọn và worker gửi thông báo. Không log token đầy đủ hoặc thông tin nhạy cảm trong thông điệp lỗi/trace; sử dụng định danh nội bộ được bảo vệ cho quan sát và điều tra.

## 9. Nhật ký, nhà cung cấp push và thời hạn lưu giữ

Ngoài dữ liệu hiển thị trên thiết bị, cần xem xét dữ liệu được ghi lại tại backend, broker, queue, kho token, hệ thống quan sát và nhà cung cấp bên ngoài.

| Vị trí | Nên thu thập tối thiểu | Không nên mặc định lưu |
|---|---|---|
| **Notification Service** | Mã sự kiện, loại thông báo, trạng thái gửi, phiên bản chính sách, thời gian, mã tương quan. | Body có tên/địa chỉ/chi tiết sự kiện, payload thô trong log. |
| **Device Registry** | Token phục vụ định tuyến dưới hình thức được bảo vệ, liên kết tài khoản cần thiết, trạng thái, thời gian cập nhật. | Dấu vân tay thiết bị chi tiết không cần thiết cho mục đích gửi. |
| **Queue/DLQ** | Tham chiếu sự kiện và dữ liệu tối thiểu để retry an toàn, thời gian hết hạn. | Bản sao toàn bộ hồ sơ khách hàng hoặc nội dung nhạy cảm lưu vô hạn. |
| **Metrics/Analytics** | Tổng số gửi, thất bại, độ trễ, xu hướng theo loại thông báo đã tổng hợp. | Thông tin nhận dạng gắn với mỗi lượt xem/click khi không thực sự cần thiết. |
| **Nhà cung cấp push** | Payload/định tuyến tối thiểu theo khả năng nền tảng. | Dữ liệu cá nhân chi tiết mà dịch vụ không cần để phát thông báo. |

Trong đánh giá nhà cung cấp push, xác định vai trò xử lý dữ liệu, thông tin có thể truy cập, phạm vi chuyển dữ liệu, biện pháp bảo vệ, lưu giữ, nhật ký và quy trình đáp ứng yêu cầu/sự cố theo thỏa thuận và pháp luật áp dụng. **Không khẳng định nhà cung cấp sẽ tự xóa ngay mọi bản sao** nếu chưa có căn cứ từ đặc tả dịch vụ và thỏa thuận cụ thể.

Thời hạn lưu giữ khác nhau giữa token đang hoạt động, tác vụ chờ, log vận hành, báo cáo tổng hợp và bằng chứng sự cố. Chính sách cần mô tả thời điểm bắt đầu/kết thúc, quyền truy cập, cơ chế xóa hoặc ẩn và ngoại lệ hợp lệ; không đặt cùng một TTL tùy tiện cho mọi loại dữ liệu.

## 10. Tình huống thực tế: đổi tài khoản trên điện thoại gia đình

**Bối cảnh:** điện thoại được hai thành viên gia đình sử dụng luân phiên. Tài khoản A từng đăng nhập ứng dụng sức khỏe. Sau khi A đăng xuất, B đăng nhập. Một tác vụ thông báo “Kết quả xét nghiệm đã có” được tạo trước đó nhưng đến nay mới gửi. Cần bảo đảm B không thấy nội dung của A.

**Phân tích nguy cơ:**

1. Nếu tác vụ queue giữ token gắn với A mà không kiểm tra lại, thông báo có thể xuất hiện khi B đang dùng máy.
2. Nếu body chứa tên bệnh, xét nghiệm hoặc nội dung hồ sơ, chỉ một lần hiển thị trên màn hình khóa đã là một tình huống lộ dữ liệu đáng kể.
3. Kể cả body trung tính, tên ứng dụng và tần suất thông báo đôi khi vẫn có thể khiến người quan sát suy đoán hoạt động của A.

**Phương án thiết kế:**

- Khi A đăng xuất, server thu hồi liên kết token của A; khi B đăng nhập, liên kết mới được xác minh với B.
- Worker chỉ tra cứu token còn hiệu lực **tại thời điểm gửi**, đối chiếu chủ tài khoản và phiên bản liên kết.
- Thông báo mặc định mang lời nhắc chung; trường hợp đặc biệt nhạy cảm có thể không gửi push theo tùy chọn/chính sách.
- Khi B chạm vào một thông báo cũ còn trong lịch sử, ứng dụng kiểm tra quyền theo tài khoản B và không tải dữ liệu của A.
- Dọn thông báo cục bộ khi chuyển tài khoản nếu nền tảng hỗ trợ, đồng thời chấp nhận rằng thông báo đã hiển thị trước đó không thể được “thu hồi” khỏi ký ức hoặc ảnh chụp của người xem.

**Kết quả mong muốn:** A không còn nhận push trên liên kết thiết bị đã thu hồi; B không thể dùng thông báo cũ để mở dữ liệu của A; các lần gửi muộn được phát hiện và loại bỏ. Trường hợp thiết bị đã offline trước khi thu hồi cần được kiểm thử riêng, vì delivery có thể xảy ra sau khi yêu cầu gửi đã rời server.

## 11. Kiểm thử riêng tư cho thông báo đẩy

Không thể chỉ kiểm tra rằng thông báo xuất hiện đúng lúc. Cần thử **các trạng thái thiết bị, tài khoản, quyền, mạng và dữ liệu**.

| Kịch bản thử | Điều cần xác minh |
|---|---|
| Màn hình khóa, máy đang mở, ứng dụng ở nền/đã đóng | Không có trường nhạy cảm trong title, body, preview, âm thanh, ảnh và nội dung hiển thị. |
| Đồng hồ/ô tô/thiết bị liên kết (nếu có) | Không tiết lộ thêm thông tin so với chính sách hiển thị của ứng dụng. |
| Tắt quyền thông báo ở hệ điều hành | Ứng dụng xử lý trạng thái phù hợp, không tuyên bố chắc chắn rằng thông báo đã được nhìn thấy. |
| Tắt thông báo tiếp thị trong ứng dụng | Không còn tác vụ gửi thuộc loại tiếp thị sau khi lựa chọn có hiệu lực; các tác vụ chờ được xử lý phù hợp. |
| Đăng xuất A, đăng nhập B trên cùng thiết bị | Không gửi tiếp push của A vào liên kết hiện tại; nhấn thông báo cũ không truy cập được dữ liệu A. |
| Token được làm mới hoặc bị nhà cung cấp báo không hợp lệ | Registry cập nhật/hủy định tuyến đúng và không tạo bản sao liên kết sai. |
| Máy offline, worker retry, TTL hết hạn | Không gửi dữ liệu sai thời điểm; tránh trùng lặp quá mức và không khôi phục thông tin cũ trái chính sách. |
| Đổi lựa chọn hoặc thu hồi điều kiện xử lý trước khi gửi | Kiểm tra lại ngay trước gửi; không tin vào quyết định cũ trong queue. |
| Cố đoán mã tham chiếu hoặc dùng phiên người khác | API không trả chi tiết khi thiếu quyền dù có mã từ thông báo. |
| Có lỗi mạng/SDK, bật debug và tạo crash report | Token, payload và dữ liệu cá nhân không bị sao chép vào log/báo cáo lỗi. |
| Dữ liệu đã bị sửa/xóa sau khi lên lịch gửi | Push không tái đưa nội dung cũ; mở ứng dụng thấy trạng thái hiện hành theo quyền. |

Đối với tự động hóa kiểm thử, dùng tài khoản và dữ liệu giả lập, thiết lập bộ lọc phát hiện trường cấm (ví dụ mã định danh, email, điện thoại) trong payload. Việc kiểm tra regex chỉ phát hiện một phần vấn đề: “Hồ sơ chuyên khoa của bạn” vẫn có thể gây lộ ngữ cảnh dù không chứa mẫu số điện thoại/email.

### Chỉ số vận hành hữu ích

- **Tỷ lệ thông báo vi phạm schema:** số payload chứa trường ngoài allowlist trên tổng số payload được kiểm tra.
- **Tỷ lệ gửi sau thu hồi:** số lần có bằng chứng gửi đến liên kết token không còn hiệu lực, cần điều tra và mục tiêu kiểm soát rất thấp.
- **Độ trễ cập nhật tùy chọn:** thời gian từ khi người dùng thay đổi lựa chọn đến khi tác vụ gửi phản ánh trạng thái mới.
- **Tỷ lệ tác vụ lỗi thời được loại bỏ:** số sự kiện quá TTL hoặc sai trạng thái chủ tài khoản được bỏ trước khi gửi.
- **Độ bao phủ kiểm thử bề mặt hiển thị:** màn hình khóa, đa tài khoản, thiết bị phụ, offline, notification history và chế độ nền.

Các chỉ số chỉ có giá trị nếu không tạo một hệ thống theo dõi hành vi người dùng quá mức cần thiết. Nên ưu tiên số liệu tổng hợp và chỉ lưu chi tiết phục vụ điều tra có thẩm quyền.

## 12. Checklist thực hành trước khi phát hành

- [ ] Mỗi loại thông báo có mục đích, chủ sở hữu, mức độ nhạy cảm và chính sách hiển thị được xác định.
- [ ] Payload không chứa họ tên, số điện thoại, địa chỉ, dữ liệu tài chính/sức khỏe hay nội dung riêng tư khi không thực sự cần.
- [ ] Trường `data` cũng được xem xét như trường `notification`; không coi data-only là tự động an toàn.
- [ ] Thông báo chỉ chứa tham chiếu tối thiểu; API đích xác thực và kiểm tra quyền theo từng đối tượng ở thời điểm mở.
- [ ] Phân biệt quyền hiển thị do hệ điều hành cấp với lựa chọn trong ứng dụng và điều kiện xử lý dữ liệu.
- [ ] Có cơ chế xử lý đăng xuất, đổi tài khoản, đổi token, mất thiết bị và thu hồi tùy chọn.
- [ ] Tác vụ chờ/retry xác minh lại liên kết tài khoản, quyền và thời hạn hiệu lực trước khi gửi.
- [ ] Đã đánh giá màn hình khóa, lịch sử thông báo, thiết bị đeo và cách hiển thị khi ứng dụng không chạy.
- [ ] Token, payload, log, queue và bản sao của nhà cung cấp được bảo vệ, phân quyền và quản lý thời hạn lưu giữ.
- [ ] Có kịch bản kiểm thử trường hợp bị gửi nhầm hoặc lộ thông báo, cùng quy trình điều tra và khắc phục.

### Câu hỏi tự kiểm tra

1. Người dùng cho phép thông báo ở hệ điều hành có đồng nghĩa với việc họ đồng ý nhận thông báo tiếp thị cá nhân hóa không? Vì sao?
2. Tại sao chỉ ẩn nội dung trên màn hình khóa không đủ nếu payload vẫn chứa dữ liệu nhạy cảm trong phần `data`?
3. Khi tài khoản A đăng xuất và B đăng nhập trên cùng máy, worker gửi push cần kiểm tra điều gì ngay trước khi gửi?
4. Vì sao một mã tham chiếu trong push không được coi là bằng chứng cho phép truy cập dữ liệu?
5. Những thông tin nào vẫn có thể làm lộ ngữ cảnh riêng tư dù thông báo không hiển thị tên hoặc số điện thoại?

Thông báo đẩy là một điểm chạm tiện lợi nhưng nằm ngoài phạm vi kiểm soát hoàn toàn của màn hình ứng dụng. Vì vậy, bảo vệ quyền riêng tư hiệu quả cần bắt đầu **trước khi gửi**: chọn đúng mục đích, giảm dữ liệu trong payload, kiểm tra liên kết thiết bị và quyền người nhận; sau đó bảo đảm chi tiết chỉ được xem qua luồng ứng dụng đã xác thực và phân quyền.
